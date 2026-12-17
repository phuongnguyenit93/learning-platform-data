# Chuẩn bị bộ giao dịch theo ngày trong Cloud Storage với schema, manifest và tổng kiểm soát cho bài thực hành

## Mục tiêu học tập

Một pipeline trên Google Cloud có thể đọc được file CSV từ Cloud Storage nhưng vẫn tạo báo cáo sai: một ngày bị thiếu file, giao dịch bị tải hai lần, số tiền bị hiểu nhầm là USD thay vì cents, hoặc một object đã bị thay thế sau khi job bắt đầu. Để thực hành Data Engineering có thể tái lập, **dữ liệu mẫu phải đi kèm hợp đồng schema, chứng cứ file nào thuộc lần phát hành nào và các tổng kiểm soát để đối chiếu trước–sau xử lý**.

Bài này thuộc chương **Pipeline trên Google Cloud** của module **DATA_ENGINEERING**. Người học sẽ chuẩn bị một dataset nhỏ có thể dùng làm nguồn cho Cloud Storage → Dataflow/Dataproc Spark → BigQuery/dbt hoặc một luồng điều phối tương đương. Phương pháp cũng áp dụng cho batch/lakehouse: chốt partition, kiểu dữ liệu, phiên bản, lineage, quality gates và cách publish một lần tải lên an toàn.

Sau bài học, người học có thể:

1. Thiết kế **schema và grain** cho giao dịch, quy ước đơn vị tiền, timestamp UTC và phân vùng theo ngày.
2. Chuẩn bị file CSV minh họa cho hai ngày, tính số giao dịch, tổng tiền mua, tổng hoàn và tiền ròng bằng số nguyên.
3. Thiết kế **manifest** ghi schema version, run ID, URI, object generation, checksum và tổng kiểm soát cho mỗi partition.
4. Tải dữ liệu lên Cloud Storage theo thứ tự **data → manifest → dataset manifest**, không để consumer dùng dữ liệu tải dở.
5. Xác minh lại từ Cloud Storage trước khi cho Spark/BigQuery sử dụng; phát hiện thiếu file, sai kiểu, trùng khóa và sai tổng.
6. Xây bài thực hành có khả năng chạy lại, theo dõi lineage, phân quyền, xử lý sửa/backfill và chi phí của lần phát hành.

## 1. Tình huống: bộ giao dịch dùng chung cho nhiều bài pipeline

Giả sử cần dựng nguồn `daily_transactions` cho một bài thực hành tính doanh thu theo ngày. Các giả định nghiệp vụ được **chốt riêng cho ví dụ này**:

- Dùng **UTC** để xác định ngày nghiệp vụ. `business_date` là phần ngày của `event_at` sau khi chuẩn hóa UTC.
- Tiền tệ duy nhất là **USD**; `amount_cents` lưu **số nguyên dương** theo cents. Không tính toán bằng `float` và không giả định số cents là số USD.
- `transaction_type=PURCHASE` tăng doanh thu; `transaction_type=REFUND` giảm doanh thu. Cả hai đều ghi `amount_cents > 0`; dấu âm chỉ được áp dụng khi **tính tiền ròng**.
- Refund ghi vào **ngày phát sinh hoàn tiền**, không sửa lại tổng của ngày mua ban đầu. Đó là một chính sách minh họa; báo cáo tài chính thực tế có thể cần định nghĩa khác.
- Mỗi `transaction_id` chỉ xuất hiện **một lần trong toàn bộ dataset của một lần phát hành**. Mỗi refund phải tham chiếu một giao dịch purchase có thật qua `original_transaction_id`.
- `customer_token` là định danh giả lập, không phải email/số điện thoại. Trong dữ liệu thật, token có thể vẫn được xem là dữ liệu liên kết cá nhân và cần quản lý quyền.

Để giữ bài học tự chứa, ta dùng hai ngày **18 và 19/11/2026** với đúng bảy giao dịch. Dữ liệu hoàn toàn giả lập, không chứa giao dịch thật và **không có PRACTICE_CONTEXT riêng** cho lần giao bài này.

```mermaid
flowchart LR
    A["Giao dịch giả lập<br/>7 dòng / 2 ngày"] --> B["Validate schema + rules"]
    B --> C["CSV theo business_date"]
    C --> D["Cloud Storage<br/>object thế hệ bất biến"]
    D --> E["Manifest mỗi ngày"]
    E --> F["Dataset manifest<br/>commit cuối"]
    F --> G["Spark / Dataflow / BigQuery"]
    G --> H["Data tests + tổng kiểm soát"]
    H --> I["Mart / dashboard"]
```

**Khái niệm quan trọng:** Cloud Storage là object storage. Chuỗi `dt=2026-11-18/` trong URI là **tiền tố tên object**, không tự tạo ra một partition database có ràng buộc. Engine đọc dữ liệu có thể sử dụng tiền tố đó để suy ra partition khi được cấu hình, nhưng quy tắc ngày, tính đầy đủ và schema phải được kiểm tra độc lập.

## 2. Thiết kế schema trước khi tạo file

### 2.1. Hợp đồng cột và grain

Một dòng trong file tương ứng **một sự kiện giao dịch**; không phải một đơn hàng tổng hợp, không phải snapshot toàn trạng thái của khách hàng.

| Thứ tự | Cột | Kiểu logic | Null? | Quy tắc |
| ---: | --- | --- | --- | --- |
| 1 | `transaction_id` | STRING | Không | Khóa duy nhất trên toàn dataset; không tự ép thành số |
| 2 | `customer_token` | STRING | Không | Định danh giả lập để liên kết, không dùng thông tin cá nhân thật |
| 3 | `event_at` | TIMESTAMP | Không | Chuỗi RFC 3339 UTC, ví dụ `2026-11-18T08:05:00Z` |
| 4 | `business_date` | DATE | Không | Ngày `YYYY-MM-DD`, bằng ngày UTC của `event_at` |
| 5 | `transaction_type` | STRING/ENUM | Không | Chỉ `PURCHASE` hoặc `REFUND` |
| 6 | `amount_cents` | INT64 | Không | Số nguyên dương, không phải chuỗi tiền có dấu phẩy |
| 7 | `currency` | STRING | Không | `USD` trong bài này |
| 8 | `original_transaction_id` | STRING | Có | Trống khi PURCHASE, bắt buộc tham chiếu purchase khi REFUND |

**CSV không có schema nhúng:** tất cả giá trị đều là text trên đĩa, vì vậy metadata phải nói rõ `INT64`, `DATE`, `TIMESTAMP`, các cột bắt buộc và cách biểu diễn NULL. Ví dụ dùng **ô trống** cho giá trị NULL của `original_transaction_id`; consumer phải khai báo cách diễn giải ô trống thay vì tùy tiện biến thành chuỗi rỗng.

Các quy ước vật lý:

- Encoding: UTF-8 **không BOM**; dòng kết thúc bằng **LF**.
- CSV có đúng một dòng header, dấu phân cách là dấu phẩy, quy tắc quote chuẩn CSV; không thêm dòng tổng ở cuối.
- Tên cột và thứ tự cột cố định theo schema v1.
- File được **sắp theo `event_at`, rồi `transaction_id`** để tái lập output; thứ tự bản ghi không thay thế quy tắc uniqueness.
- Mỗi file thuộc **một `business_date`**; cấm dòng ngày khác lọt vào prefix ngày đó.

### 2.2. Schema metadata có phiên bản

Ví dụ một **contract JSON do bài thực hành định nghĩa**, không tự nhận là JSON Schema chuẩn hay định dạng nạp trực tiếp của BigQuery:

```json
{
  "dataset": "daily_transactions",
  "schema_version": "1",
  "format": {
    "name": "CSV",
    "encoding": "UTF-8",
    "header": true,
    "delimiter": ",",
    "line_ending": "LF",
    "null_representation": "empty field for original_transaction_id"
  },
  "business_timezone": "UTC",
  "partition_column": "business_date",
  "primary_key": ["transaction_id"],
  "fields": [
    {"name": "transaction_id", "type": "STRING", "required": true},
    {"name": "customer_token", "type": "STRING", "required": true},
    {"name": "event_at", "type": "TIMESTAMP", "required": true},
    {"name": "business_date", "type": "DATE", "required": true},
    {"name": "transaction_type", "type": "STRING", "required": true},
    {"name": "amount_cents", "type": "INT64", "required": true},
    {"name": "currency", "type": "STRING", "required": true},
    {"name": "original_transaction_id", "type": "STRING", "required": false}
  ],
  "allowed_transaction_types": ["PURCHASE", "REFUND"],
  "allowed_currencies": ["USD"]
}
```

Đối với BigQuery, các tên kiểu như `STRING`, `DATE`, `TIMESTAMP` và `INT64` tương ứng các kiểu có thể khai báo khi load. Đối với Spark, consumer cần ánh xạ chúng thành `StringType`, `DateType`, `TimestampType` và `LongType`. **Không dùng tự động suy diễn schema từ vài dòng CSV** làm hợp đồng chuẩn: một partition ngẫu nhiên không có refund chẳng hạn không cho biết `original_transaction_id` có thể NULL.

Nếu thêm cột hoặc đổi nghĩa tiền, nâng `schema_version`/contract theo chính sách tương thích và kiểm tra downstream. Đổi `amount_cents` thành USD nhưng giữ cùng tên/kiểu là **thay đổi ngữ nghĩa breaking**, dù parser vẫn đọc được.

## 3. Bộ dữ liệu mẫu gồm hai partition ngày

### 3.1. File ngày 18/11/2026

Đích dự kiến:

```text
gs://<BUCKET>/labs/daily_transactions/v1/run_id=lab-001/
  dt=2026-11-18/data.csv
```

Nội dung dữ liệu, không có khoảng trắng hoặc dòng chú thích trong file CSV thực tế:

```csv
transaction_id,customer_token,event_at,business_date,transaction_type,amount_cents,currency,original_transaction_id
TX-1001,C-01,2026-11-18T08:05:00Z,2026-11-18,PURCHASE,12500,USD,
TX-1002,C-02,2026-11-18T09:10:00Z,2026-11-18,PURCHASE,3400,USD,
TX-1003,C-01,2026-11-18T10:20:00Z,2026-11-18,REFUND,2000,USD,TX-1001
TX-1004,C-03,2026-11-18T15:00:00Z,2026-11-18,PURCHASE,5000,USD,
```

**Tổng kiểm soát ngày 18/11:**

- Số dòng: **4**; số khóa `transaction_id` khác nhau: **4**.
- PURCHASE: **3** dòng, tổng **20.900 cents**.
- REFUND: **1** dòng, tổng **2.000 cents**.
- Tiền ròng: **20.900 − 2.000 = 18.900 cents = 189,00 USD**.
- `event_at` đầu/cuối: `2026-11-18T08:05:00Z` / `2026-11-18T15:00:00Z`.

### 3.2. File ngày 19/11/2026

```text
gs://<BUCKET>/labs/daily_transactions/v1/run_id=lab-001/
  dt=2026-11-19/data.csv
```

```csv
transaction_id,customer_token,event_at,business_date,transaction_type,amount_cents,currency,original_transaction_id
TX-1005,C-01,2026-11-19T07:30:00Z,2026-11-19,PURCHASE,7800,USD,
TX-1006,C-02,2026-11-19T12:40:00Z,2026-11-19,REFUND,1000,USD,TX-1002
TX-1007,C-04,2026-11-19T22:15:00Z,2026-11-19,PURCHASE,2200,USD,
```

**Tổng kiểm soát ngày 19/11:**

- Số dòng: **3**; số khóa khác nhau: **3**.
- PURCHASE: **2** dòng, tổng **10.000 cents**.
- REFUND: **1** dòng, tổng **1.000 cents**.
- Tiền ròng: **10.000 − 1.000 = 9.000 cents = 90,00 USD**.
- `event_at` đầu/cuối: `2026-11-19T07:30:00Z` / `2026-11-19T22:15:00Z`.

Refund `TX-1006` tham chiếu giao dịch mua `TX-1002` ở **ngày hôm trước**. Vì thế, nếu chỉ kiểm tra khóa tham chiếu trong **cùng file ngày**, bạn sẽ từ chối nhầm một refund hợp lệ. Quy tắc tham chiếu phải kiểm tra trên **phạm vi lịch sử nguồn được chốt** hoặc catalog giao dịch chuẩn, không chỉ trên partition hiện tại.

### 3.3. Tổng kiểm soát toàn dataset

| Chỉ số | 18/11 | 19/11 | Cả hai ngày |
| --- | ---: | ---: | ---: |
| Số dòng | 4 | 3 | **7** |
| PURCHASE | 3 | 2 | **5** |
| REFUND | 1 | 1 | **2** |
| Tổng PURCHASE (cents) | 20.900 | 10.000 | **30.900** |
| Tổng REFUND (cents) | 2.000 | 1.000 | **3.000** |
| Tiền ròng (cents) | 18.900 | 9.000 | **27.900** |
| Tiền ròng (USD) | 189,00 | 90,00 | **279,00** |

Kiểm tra bất biến:

\[
\text{net\_cents}
= \text{gross\_purchase\_cents} - \text{refund\_cents}
= 30\,900 - 3\,000 = 27\,900.
\]

Không dùng `SUM(amount_cents)` trên cả PURCHASE lẫn REFUND để tính doanh thu ròng: trong schema này refund lưu cents **dương**. Phải áp dấu theo `transaction_type` hoặc tính riêng hai tổng rồi trừ.

## 4. Tổ chức object trong Cloud Storage

### 4.1. Một lần phát hành dữ liệu là một run bất biến

Đề xuất prefix cho bài thực hành:

```text
gs://<BUCKET>/labs/daily_transactions/v1/
  run_id=lab-001/
    schema.json
    dt=2026-11-18/
      data.csv
      manifest.json
    dt=2026-11-19/
      data.csv
      manifest.json
    dataset_manifest.json
```

Đây là **cấu trúc key của object**, không phải yêu cầu tạo thư mục vật lý. Mỗi `run_id` đại diện một bộ dữ liệu đã chốt. Nếu sửa dữ liệu, backfill hoặc đổi schema, xuất bản sang **run ID mới**; không ghi đè im lặng file trong một run đã được consumer sử dụng.

Hai mức manifest giúp phục vụ hai cách đọc:

- **Manifest theo ngày**: xác định đúng file của ngày, generation, SHA-256 và tổng kiểm soát.
- **Dataset manifest**: danh sách manifest ngày được đưa vào lần phát hành; consumer chỉ chấp nhận run khi object này đã có và xác minh thành công.

Nếu chỉ cần một ngày, vẫn có thể giữ cách tổ chức giống nhau, với một phần tử trong danh sách ngày.

### 4.2. Vì sao cần object generation, checksum và manifest?

| Thành phần | Vai trò | Ngăn lỗi gì? |
| --- | --- | --- |
| `gs://bucket/key` | Địa chỉ object | Cho biết nơi đọc, **chưa đủ** để xác định byte đã chốt |
| **Generation** | Phiên bản object do Cloud Storage cấp khi ghi | Phát hiện key đã bị thay bằng object khác |
| **SHA-256** của bytes | Digest do producer tính và ghi vào manifest | Phát hiện nội dung tải về khác với payload đã công bố |
| **Byte length** | Số byte đúng của file, gồm header và LF | Kiểm tra sai lệch tải lên hoặc serialization |
| **Schema version** | Contract diễn giải bytes | Ngăn consumer đoán kiểu/tên cột |
| **Control totals** | Chỉ số nghiệp vụ tính trước từ các dòng hợp lệ | Phát hiện thiếu/trùng/sai phép biến đổi |
| **Publish marker** | Manifest chỉ xuất hiện sau khi mọi thành phần sẵn sàng | Tránh đọc run chưa hoàn tất |

Cloud Storage có kiểm tra toàn vẹn như CRC32C ở tầng object, nhưng bài này lưu thêm **SHA-256 ứng dụng** trong manifest để consumer xác nhận payload và provenance theo hợp đồng. **Hash không tự xác thực tác giả manifest**: cần IAM, giới hạn quyền ghi và chính sách bảo vệ manifest; nếu tác nhân có quyền sửa cả data lẫn manifest, họ có thể thay cả hash.

Cloud Storage hỗ trợ thao tác có điều kiện theo generation **trên từng object**. Không suy ra có transaction nguyên tử bao trùm **nhiều object** hay có rename thư mục kiểu hệ thống file. Vì vậy thứ tự tải lên và cơ chế publish marker là một phần của thiết kế dữ liệu.

## 5. Manifest ghi những gì?

### 5.1. Manifest của một partition

Mẫu rút gọn cho ngày **18/11**:

```json
{
  "manifest_version": "1",
  "dataset": "daily_transactions",
  "run_id": "lab-001",
  "business_date": "2026-11-18",
  "schema_version": "1",
  "schema_object": {
    "uri": "gs://<BUCKET>/labs/daily_transactions/v1/run_id=lab-001/schema.json",
    "generation": "<generation-từ-GCS>",
    "sha256": "<sha256-schema-thực-tế>",
    "bytes": "<byte-length-thực-tế>"
  },
  "data_object": {
    "uri": "gs://<BUCKET>/labs/daily_transactions/v1/run_id=lab-001/dt=2026-11-18/data.csv",
    "generation": "<generation-từ-GCS>",
    "sha256": "<sha256-data-thực-tế>",
    "bytes": "<byte-length-thực-tế>"
  },
  "controls": {
    "row_count": 4,
    "distinct_transaction_count": 4,
    "purchase_count": 3,
    "refund_count": 1,
    "gross_purchase_cents": 20900,
    "refund_cents": 2000,
    "net_cents": 18900
  },
  "published_at": "<UTC-timestamp-khi-phát-hành>"
}
```

**Các giá trị trong dấu `<...>` là placeholder của tài liệu, không phải manifest đã xuất bản.** Chỉ ghi manifest vào Cloud Storage sau khi đã lấy được generation, hash và byte length **thực**. Chương trình producer ở mục 6 tự điền chúng. Khi dùng manifest thật, các trường `bytes` phải có kiểu số, `generation` có thể được lưu dưới dạng chuỗi để tránh mất độ chính xác khi đi qua hệ thống JSON/JavaScript.

Ngày 19/11 có cùng schema và tên trường, nhưng controls phải là `row_count=3`, `purchase_count=2`, `refund_count=1`, `gross_purchase_cents=10000`, `refund_cents=1000` và `net_cents=9000`.

### 5.2. Dataset manifest là ranh giới công bố

Sau khi cả hai manifest ngày được tải lên và xác minh, producer tạo `dataset_manifest.json` chứa:

- `run_id`, định danh dataset và schema version.
- Danh sách **chính xác hai manifest ngày**, mỗi manifest có URI, object generation, SHA-256 và byte length.
- Tổng kiểm soát toàn run: 7 dòng, 5 PURCHASE, 2 REFUND, gross 30.900 cents, refunds 3.000 cents, net 27.900 cents.
- Thời điểm phát hành UTC và thông tin lineage như nguồn seed/version hoặc mã job/commit khi có.

**Consumer không được đọc bằng cách liệt kê mọi `data.csv` tìm thấy trong bucket.** Một run mới có thể đã tải data ngày đầu nhưng chưa có ngày thứ hai. Cần bắt đầu từ dataset manifest đã công bố rồi lần theo đúng các object được liệt kê.

## 6. Thực hành tạo và upload từ Python

Ví dụ dưới đây tạo **đúng bảy dòng của mục 3**, chuẩn hóa CSV thành LF/UTF-8, tính hash và controls, sau đó tải lên Cloud Storage bằng thư viện `google-cloud-storage`. Đây là **mã mẫu để chạy trong môi trường thực hành được cấp quyền**, không phải lệnh đã được thực thi trên Google Cloud trong bài viết.

### 6.1. Chuẩn bị môi trường

Cần:

1. Một Google Cloud project và bucket riêng cho phòng lab, đã bật kiểm soát truy cập phù hợp; chọn vùng lưu trữ theo chính sách/chi phí.
2. Python 3, thư viện `google-cloud-storage` và Application Default Credentials (ADC) hoặc danh tính workload được cấp quyền trên bucket.
3. Danh tính chạy producer có quyền **tạo object và đọc lại metadata/object để xác minh**, không cần quyền xóa toàn bộ bucket. Consumer có quyền đọc những object được cấp phép.
4. Một `RUN_ID` **mới, duy nhất** nếu chạy một lần xuất bản mới; ví dụ `lab-001` dành cho lần chạy đầu.

Ví dụ thiết lập biến môi trường trong **PowerShell** ở máy thực hành:

```powershell
$env:GCS_BUCKET = "YOUR_LAB_BUCKET"
$env:RUN_ID = "lab-001"
python -m pip install google-cloud-storage
# Sau khi lưu mã bên dưới thành publish_daily_transactions.py:
python .\publish_daily_transactions.py
```

Cách lấy ADC phụ thuộc môi trường (máy cá nhân, CI, Cloud Run hoặc Dataproc); **không nhúng khóa dịch vụ hoặc token vào script, commit hay file manifest**. Với CI/production, ưu tiên workload identity/service account do nền tảng quản lý và quyền tối thiểu.

### 6.2. Mã producer tạo schema, CSV và manifest

```python
import csv
import hashlib
import io
import json
import os
import re
from collections import defaultdict
from datetime import datetime, timezone

from google.cloud import storage


COLUMNS = [
    "transaction_id",
    "customer_token",
    "event_at",
    "business_date",
    "transaction_type",
    "amount_cents",
    "currency",
    "original_transaction_id",
]

ROWS = [
    ("TX-1001", "C-01", "2026-11-18T08:05:00Z", "2026-11-18",
     "PURCHASE", 12500, "USD", ""),
    ("TX-1002", "C-02", "2026-11-18T09:10:00Z", "2026-11-18",
     "PURCHASE", 3400, "USD", ""),
    ("TX-1003", "C-01", "2026-11-18T10:20:00Z", "2026-11-18",
     "REFUND", 2000, "USD", "TX-1001"),
    ("TX-1004", "C-03", "2026-11-18T15:00:00Z", "2026-11-18",
     "PURCHASE", 5000, "USD", ""),
    ("TX-1005", "C-01", "2026-11-19T07:30:00Z", "2026-11-19",
     "PURCHASE", 7800, "USD", ""),
    ("TX-1006", "C-02", "2026-11-19T12:40:00Z", "2026-11-19",
     "REFUND", 1000, "USD", "TX-1002"),
    ("TX-1007", "C-04", "2026-11-19T22:15:00Z", "2026-11-19",
     "PURCHASE", 2200, "USD", ""),
]

SCHEMA = {
    "dataset": "daily_transactions",
    "schema_version": "1",
    "format": {
        "name": "CSV", "encoding": "UTF-8",
        "header": True, "delimiter": ",", "line_ending": "LF",
        "null_representation": "empty field for original_transaction_id",
    },
    "business_timezone": "UTC",
    "partition_column": "business_date",
    "primary_key": ["transaction_id"],
    "fields": [
        {"name": "transaction_id", "type": "STRING", "required": True},
        {"name": "customer_token", "type": "STRING", "required": True},
        {"name": "event_at", "type": "TIMESTAMP", "required": True},
        {"name": "business_date", "type": "DATE", "required": True},
        {"name": "transaction_type", "type": "STRING", "required": True},
        {"name": "amount_cents", "type": "INT64", "required": True},
        {"name": "currency", "type": "STRING", "required": True},
        {"name": "original_transaction_id", "type": "STRING", "required": False},
    ],
    "allowed_transaction_types": ["PURCHASE", "REFUND"],
    "allowed_currencies": ["USD"],
}


def digest(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def json_bytes(doc: dict) -> bytes:
    return (
        json.dumps(doc, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    ).encode("utf-8")


def csv_bytes(rows: list[tuple]) -> bytes:
    buffer = io.StringIO(newline="")
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(COLUMNS)
    writer.writerows(rows)
    return buffer.getvalue().encode("utf-8")


def validate_all(rows: list[tuple]) -> None:
    ids = [r[0] for r in rows]
    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate transaction_id across dates")

    purchases = {
        r[0]: r for r in rows if r[4] == "PURCHASE"
    }
    refunded_by_purchase: dict[str, int] = defaultdict(int)

    for r in rows:
        tx_id, customer, event_at, day, kind, cents, currency, original = r
        if not tx_id or not customer or kind not in {"PURCHASE", "REFUND"}:
            raise ValueError(f"Invalid identifiers/type: {tx_id}")
        if type(cents) is not int or cents <= 0 or currency != "USD":
            raise ValueError(f"Invalid amount/currency: {tx_id}")
        if not event_at.endswith("Z"):
            raise ValueError(f"Non-UTC timestamp representation: {tx_id}")

        event_dt = datetime.fromisoformat(event_at.replace("Z", "+00:00"))
        if event_dt.utcoffset().total_seconds() != 0:
            raise ValueError(f"Event timezone not UTC: {tx_id}")
        if event_dt.date().isoformat() != day:
            raise ValueError(f"Wrong business_date: {tx_id}")

        if kind == "PURCHASE":
            if original:
                raise ValueError(f"Purchase has refund reference: {tx_id}")
        else:
            parent = purchases.get(original)
            if parent is None or parent[1] != customer or parent[6] != currency:
                raise ValueError(f"Unknown/mismatched parent purchase: {tx_id}")
            if parent[2] > event_at:
                raise ValueError(f"Refund precedes purchase: {tx_id}")
            refunded_by_purchase[original] += cents

    for original, total in refunded_by_purchase.items():
        if total > purchases[original][5]:
            raise ValueError(f"Refunds exceed purchase: {original}")


def controls(rows: list[tuple]) -> dict:
    purchases = [r for r in rows if r[4] == "PURCHASE"]
    refunds = [r for r in rows if r[4] == "REFUND"]
    gross = sum(r[5] for r in purchases)
    refund_cents = sum(r[5] for r in refunds)
    return {
        "row_count": len(rows),
        "distinct_transaction_count": len({r[0] for r in rows}),
        "purchase_count": len(purchases),
        "refund_count": len(refunds),
        "gross_purchase_cents": gross,
        "refund_cents": refund_cents,
        "net_cents": gross - refund_cents,
    }


def main() -> None:
    bucket_name = os.environ["GCS_BUCKET"]
    run_id = os.environ["RUN_ID"]
    if not re.fullmatch(r"[A-Za-z0-9_-]+", run_id):
        raise ValueError("RUN_ID must contain only letters, digits, _ or -")

    validate_all(ROWS)
    bucket = storage.Client().bucket(bucket_name)
    root = f"labs/daily_transactions/v1/run_id={run_id}"

    def upload(name: str, payload: bytes, content_type: str) -> dict:
        blob = bucket.blob(f"{root}/{name}")
        # Chỉ tạo mới: không ghi đè object đang tồn tại.
        blob.upload_from_string(
            payload,
            content_type=content_type,
            if_generation_match=0,
        )
        blob.reload()
        return {
            "uri": f"gs://{bucket_name}/{blob.name}",
            "generation": str(blob.generation),
            "sha256": digest(payload),
            "bytes": len(payload),
        }

    schema_ref = upload(
        "schema.json", json_bytes(SCHEMA), "application/json"
    )
    by_day: dict[str, list[tuple]] = defaultdict(list)
    for row in ROWS:
        by_day[row[3]].append(row)

    daily_manifests = []
    for day, records in sorted(by_day.items()):
        ordered = sorted(records, key=lambda r: (r[2], r[0]))
        payload = csv_bytes(ordered)
        data_ref = upload(
            f"dt={day}/data.csv", payload, "text/csv; charset=utf-8"
        )
        day_manifest = {
            "manifest_version": "1",
            "dataset": "daily_transactions",
            "run_id": run_id,
            "business_date": day,
            "schema_version": "1",
            "schema_object": schema_ref,
            "data_object": data_ref,
            "controls": controls(ordered),
            "published_at": datetime.now(timezone.utc).isoformat(),
        }
        manifest_ref = upload(
            f"dt={day}/manifest.json",
            json_bytes(day_manifest),
            "application/json",
        )
        daily_manifests.append({
            "business_date": day,
            "manifest_object": manifest_ref,
        })
        print(day, day_manifest["controls"])

    # Công bố toàn run sau cùng: consumer bắt đầu từ object này.
    dataset_manifest = {
        "manifest_version": "1",
        "dataset": "daily_transactions",
        "run_id": run_id,
        "source_version": "synthetic-seed-v1",
        "schema_version": "1",
        "schema_object": schema_ref,
        "daily_manifests": daily_manifests,
        "controls": controls(ROWS),
        "published_at": datetime.now(timezone.utc).isoformat(),
    }
    ref = upload(
        "dataset_manifest.json",
        json_bytes(dataset_manifest),
        "application/json",
    )
    print("PUBLISHED:", ref["uri"], "generation:", ref["generation"])


if __name__ == "__main__":
    main()
```

**Lưu ý về đoạn mã:**

- Mã dùng kiểu annotation của Python 3.9+ và Google Cloud Storage Python client có hỗ trợ `if_generation_match`. Cần cài phiên bản thư viện tương thích môi trường thực hành.
- `blob.reload()` đọc lại metadata để lấy **generation thật**. Producer cần quyền đọc metadata; không được chỉ cấp quyền tạo object rồi mặc định có thể reload.
- `if_generation_match=0` khiến upload không ghi đè object đang tồn tại. Nếu chạy lại cùng `RUN_ID`, có thể nhận lỗi precondition: **đây là cơ chế bảo vệ**, không phải lỗi nên bỏ qua bằng cách overwrite.
- Nếu công việc chết sau khi tải file nhưng trước khi tải dataset manifest, run đó **chưa được công bố**. Dùng run ID mới hoặc thực hiện cơ chế resume/đối soát có kiểm soát, không tự động bỏ precondition.
- Mã giả định bucket đã tồn tại, dịch vụ được cấp quyền và không có đối tượng khác cùng tên; **không** tự tạo bucket hay thay chính sách IAM.
- Đây là producer đơn giản cho bài lab. Với nhiều worker hoặc hàng nghìn file, cần transaction/publish catalog ở mức dữ liệu, lineage, concurrency và chiến lược dọn staging được thiết kế riêng.

### 6.3. Kiểm tra nhanh đối tượng đã tạo

Lệnh minh họa khi đã đăng nhập và có quyền đọc bucket:

```powershell
gcloud storage ls "gs://YOUR_LAB_BUCKET/labs/daily_transactions/v1/run_id=lab-001/**"
gcloud storage cat "gs://YOUR_LAB_BUCKET/labs/daily_transactions/v1/run_id=lab-001/dataset_manifest.json"
gcloud storage cat "gs://YOUR_LAB_BUCKET/labs/daily_transactions/v1/run_id=lab-001/dt=2026-11-18/manifest.json"
```

Đường dẫn `YOUR_LAB_BUCKET` phải được thay bằng bucket thật. Cú pháp liệt kê và cách mở rộng wildcard nên được kiểm tra trên phiên bản CLI đang dùng; nếu không hỗ trợ mẫu liệt kê, dùng prefix cụ thể cho từng ngày. **Việc nhìn thấy file bằng lệnh `ls` không tự xác nhận hash, generation hay tổng nghiệp vụ.**

## 7. Consumer xác minh manifest trước khi đọc dữ liệu

Một consumer đúng không chỉ tin vào `dataset_manifest.json` vì object đó tồn tại. Quy trình xác minh đề xuất:

1. Lấy đúng **URI + generation** của dataset manifest đã được công bố (từ orchestrator/catalog hoặc tham số job). Nếu dùng đường dẫn tên cố định, kiểm tra cơ chế chọn run và tránh race khi đổi pointer.
2. Parse JSON, kiểm tra version hợp lệ, run ID và danh sách ngày **không trùng, đúng số lượng**.
3. Lấy schema đúng object generation; tính SHA-256 của bytes thực tế và so với hash ở manifest. Kiểm tra contract/version được consumer hỗ trợ.
4. Với từng manifest ngày, đọc theo object generation được chỉ định, kiểm tra hash và kích thước.
5. Với mỗi file data, tải **đúng generation**, so byte length và SHA-256; parse CSV theo schema, không dựa vào autodetect.
6. Kiểm tra header, số cột, kiểu, NULL, UTC/ngày, khóa và tham chiếu refund.
7. Tính lại `row_count`, `purchase_count`, `refund_count` và các tổng cents từ dữ liệu đã parse; so với manifest ngày rồi với dataset manifest.
8. Nếu mọi check đạt, publish trạng thái `VALIDATED` và chuyển danh sách object đã chốt cho Spark/Dataflow/BigQuery. Nếu bất kỳ bước nào lỗi, **fail pipeline hoặc quarantine**; không báo thành công một phần.

Pseudocode cho kiểm tra file theo generation:

```python
import hashlib
from google.cloud import storage


def get_verified_bytes(bucket_name, object_name, generation, expected_sha):
    bucket = storage.Client().bucket(bucket_name)
    blob = bucket.blob(object_name, generation=int(generation))
    payload = blob.download_as_bytes()
    actual_sha = hashlib.sha256(payload).hexdigest()
    if actual_sha != expected_sha:
        raise ValueError("SHA256 mismatch: file changed or corrupted")
    return payload
```

**Pseudocode chỉ kiểm tra SHA-256, chưa kiểm tra byte length, IAM hay các total ở cấp dataset.** Một phiên bản object cụ thể có thể không còn đọc được nếu bị thay và bucket không giữ phiên bản cũ; khi đó consumer phải thất bại thay vì âm thầm đọc generation mới. Nếu cần lưu nhiều phiên bản, phải thiết kế object versioning/retention và chi phí tương ứng.

### 7.1. Đối soát bằng SQL sau khi nạp vào bảng staging

Giả định producer đã được kiểm chứng, rồi load dữ liệu thành bảng `lab.stg_transactions` với kiểu `amount_cents INT64`, `business_date DATE`, `event_at TIMESTAMP` và các cột STRING. Cú pháp dưới đây phù hợp phong cách **BigQuery Standard SQL**:

```sql
SELECT
  business_date,
  COUNT(*) AS row_count,
  COUNT(DISTINCT transaction_id) AS distinct_transaction_count,
  COUNTIF(transaction_type = 'PURCHASE') AS purchase_count,
  COUNTIF(transaction_type = 'REFUND') AS refund_count,
  SUM(IF(transaction_type = 'PURCHASE', amount_cents, 0))
    AS gross_purchase_cents,
  SUM(IF(transaction_type = 'REFUND', amount_cents, 0))
    AS refund_cents,
  SUM(
    CASE transaction_type
      WHEN 'PURCHASE' THEN amount_cents
      WHEN 'REFUND' THEN -amount_cents
      ELSE 0
    END
  ) AS net_cents
FROM `lab.stg_transactions`
WHERE business_date IN (DATE '2026-11-18', DATE '2026-11-19')
GROUP BY business_date
ORDER BY business_date;
```

Trong file Markdown, cặp dấu backtick quanh tên bảng ở câu SQL trên là cú pháp **identifier quoting** của BigQuery; khi chuyển câu lệnh vào môi trường SQL, thay `lab.stg_transactions` bằng project/dataset/table thực tế và dùng quoting đúng.

Kết quả kỳ vọng:

| business_date | row_count | distinct_transaction_count | purchase_count | refund_count | gross_purchase_cents | refund_cents | net_cents |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 2026-11-18 | 4 | 4 | 3 | 1 | 20900 | 2000 | 18900 |
| 2026-11-19 | 3 | 3 | 2 | 1 | 10000 | 1000 | 9000 |

Các tổng bằng nhau **chưa đủ** để chứng minh dataset không bị thay đổi: ví dụ mất một giao dịch +5.000 cents và thêm một giao dịch giả +5.000 cents vẫn cho cùng tiền ròng. Do đó phải kết hợp **distinct key, tập ID, checksums, manifest object generation và schema contract**. Với các bài cần tính đúng ở mức từng giao dịch, đối soát thêm tập khóa/hàm băm bản ghi.

### 7.2. Các kiểm tra chất lượng bắt buộc

| Tầng | Rule | Kỳ vọng với mẫu |
| --- | --- | --- |
| Object | Schema/data/manifest có đúng generation và hash | PASS |
| Schema | Header đúng 8 cột, amount parse `INT64` | PASS |
| Partition | `business_date` trùng prefix `dt=...` và ngày UTC của event | PASS |
| Khóa | `transaction_id` không trùng trong từng file và toàn run | 7/7 unique |
| Loại giao dịch | Chỉ PURCHASE/REFUND, cents dương | 5 PURCHASE + 2 REFUND |
| Refund | Có `original_transaction_id` hợp lệ, không vượt giá trị mua theo giả định | TX-1003→TX-1001, TX-1006→TX-1002 |
| Control totals | Tổng ngày 18/19 khớp manifest | 18900 / 9000 net cents |
| Dataset | Tổng toàn run khớp | 7 dòng, net 27900 cents |
| Hoàn tất | Chỉ chạy consumer khi dataset manifest hợp lệ | Không đọc run dang dở |

Mỗi rule nên có mã test, severity, owner và bằng chứng. Nếu fail, ghi rõ **file, ngày, run ID, vị trí dòng/transaction ID** sau khi đã tuân thủ quy tắc bảo vệ dữ liệu; không đưa toàn bộ payload nhạy cảm vào log.

## 8. Tổ chức nạp BigQuery, xử lý Spark và điều phối

### 8.1. Cách dùng với BigQuery

Sau khi đã kiểm chứng dataset manifest, một job load có thể nạp **đúng hai URI data được manifest liệt kê** vào bảng staging, với schema tường minh và số header rows phù hợp. Cần chọn phương án ghi an toàn:

- Tạo staging theo `run_id` hoặc thêm cột lineage `ingest_run_id`.
- Chặn tự động load lại cùng run ID làm nhân bản giao dịch.
- Sau khi load, đối soát các controls từ staging với manifest.
- Chỉ publish bảng/mart phục vụ báo cáo sau khi test đạt; có thể dùng thao tác thay partition theo khả năng engine và chính sách an toàn dữ liệu.

Nếu chọn **external table** tham chiếu Cloud Storage, không nên đưa một wildcard trên toàn bucket vào nguồn production mà bỏ qua manifest: wildcard có thể đọc cả file chưa công bố hoặc run cũ. Consumer phải lấy danh sách object đã chốt hoặc xây view/catalog chỉ trỏ đến các run đã xác minh.

### 8.2. Cách dùng với Spark/Dataproc

Với Spark, có thể chỉ ra schema rõ ràng:

```python
from pyspark.sql.types import (
    StructType, StructField, StringType,
    TimestampType, DateType, LongType,
)

transaction_schema = StructType([
    StructField("transaction_id", StringType(), False),
    StructField("customer_token", StringType(), False),
    StructField("event_at", TimestampType(), False),
    StructField("business_date", DateType(), False),
    StructField("transaction_type", StringType(), False),
    StructField("amount_cents", LongType(), False),
    StructField("currency", StringType(), False),
    StructField("original_transaction_id", StringType(), True),
])

# data_uris phải được lấy từ manifest ĐÃ XÁC MINH,
# không glob toàn bộ bucket hoặc đoán prefix ngày.
df = (
    spark.read
    .schema(transaction_schema)
    .option("header", "true")
    .option("timestampFormat", "yyyy-MM-dd'T'HH:mm:ssX")
    .csv(data_uris)
)
```

Đây là minh họa cho môi trường Spark có kết nối `gs://` được cài và cấp quyền; không giả định mọi máy Spark tự đọc Cloud Storage. Cần cấu hình Spark session timezone UTC, kiểm tra cách parse trường timestamp và chế độ xử lý corrupt records. **Schema đưa cho Spark không tự loại bỏ dữ liệu sai kiểu**: tùy chế độ parser, giá trị lỗi có thể thành NULL; vì vậy phải chạy quality checks sau nạp.

### 8.3. Điều phối bằng Workflows/Composer hoặc công cụ tương đương

Một DAG khái niệm:

```mermaid
flowchart TD
    A["Sinh dữ liệu / ingest"] --> B["Validate schema + business rules"]
    B --> C["Upload schema + data objects"]
    C --> D["Verify hash/generation + controls"]
    D --> E["Upload day manifests"]
    E --> F["Upload dataset manifest"]
    F --> G["Load Spark/BigQuery staging"]
    G --> H["Recalculate totals + data tests"]
    H --> I{"Đối soát đạt?"}
    I -- Không --> Q["Quarantine / incident / không publish"]
    I -- Có --> J["Publish gold + lineage"]
```

Nếu dùng Cloud Composer (Airflow), Workflows hoặc một orchestrator khác, đích vẫn như nhau: **đầu vào và đầu ra có định danh, retry idempotent, kiểm tra điều kiện trước bước publish và cảnh báo khi đối soát thất bại**. Không đồng nhất “task đã upload file thành công” với “toàn dataset đã sẵn sàng”.

## 9. Failure modes cần thử trong bài lab

| Tình huống đưa vào test | Dấu hiệu kỳ vọng | Hành động |
| --- | --- | --- |
| Thiếu `dt=2026-11-19/data.csv` | Không tải được object theo manifest | FAIL, không publish consumer |
| Một dòng ngày 18 bị sửa `12500→1250` | SHA-256 khác, controls mismatch nếu manifest chưa đổi | FAIL, điều tra data tampering |
| Tạo hai dòng cùng `transaction_id` | `distinct_transaction_count < row_count` | Quarantine |
| `amount_cents` chứa `12.50` | Không parse INT64 đúng contract | Reject, không tự làm tròn |
| Ngày trong dòng không khớp `dt=...` | Partition contract violation | Reject hoặc route lại qua job rõ ràng |
| Refund thiếu parent ở lịch sử | Vi phạm tham chiếu trong phạm vi đã chốt | Reject/quarantine; phân biệt parent đến trễ theo chính sách |
| Bỏ dấu trừ khi tính REFUND | Net sai: cộng refund thay vì trừ | Data test phát hiện |
| Job upload chết trước dataset manifest | Một số object có mặt nhưng run chưa commit | Consumer bỏ qua run |
| Producer chạy lại với cùng run ID | Generation precondition báo object tồn tại | Không overwrite; chọn run mới hoặc resume có đối soát |
| Một object key bị ghi đè ngoài luồng | Generation/hash không khớp bản manifest | FAIL, điều tra IAM |
| Nạp staging hai lần | Số dòng tăng 7→14 nếu append cả run | Chặn bằng run ID + uniqueness/idempotency |
| Dataset ngày hoàn toàn không có giao dịch | Có thể bị hiểu nhầm là mất partition | Có manifest `row_count=0` theo chính sách, hoặc trạng thái ngày rỗng rõ ràng |

**Ngày trống:** nếu hợp đồng cần đại diện mọi ngày lịch, hãy xuất bản một file CSV chỉ có header và manifest có các tổng bằng 0, hoặc một loại manifest “empty partition” được consumer hỗ trợ. Không tự coi một ngày không có object là ngày có 0 giao dịch: có thể pipeline ingest đã lỗi.

## 10. Bảo mật, quản trị vòng đời và chi phí

### 10.1. IAM và dữ liệu giao dịch

- Sử dụng bucket dành riêng cho môi trường học, tránh đưa dữ liệu thật hoặc khóa tài khoản thật vào tài liệu thực hành.
- Bật/chọn mô hình phân quyền bucket nhất quán, chẳng hạn **uniform bucket-level access** theo chính sách nền tảng.
- Producer chỉ có quyền phù hợp để tạo object và xác minh metadata; consumer chỉ đọc đúng bucket/prefix cần thiết. Cân nhắc tách quyền phát hành manifest khỏi quyền đọc phân tích cho môi trường có yêu cầu cao.
- Không tạo public object; không nhúng credential, token hoặc signed URL dài hạn vào mã, manifest hay log.
- Mã hóa, audit, retention, khu vực dữ liệu và chính sách xóa theo mức độ nhạy cảm. Token hóa ID khách hàng **không đồng nghĩa ẩn danh**.
- Với phiên bản dữ liệu cũ, xác định vòng đời lưu trữ, quyền restore và chính sách loại bỏ phù hợp trước khi dọn.

### 10.2. Chi phí và cách thử nghiệm tiết kiệm

Cloud Storage phát sinh chi phí theo dung lượng, thao tác object, vùng lưu trữ và có thể có retrieval/egress. Một bài lab nhỏ không nên tạo quá nhiều object không cần thiết; ngược lại, ở production cần cân bằng kích thước file và khả năng song song đọc.

Chi phí phát sinh còn có ở Dataflow/Dataproc compute, BigQuery load/query/scan, log, scheduler và thử lại. Có thể đặt budget/alert ở project lab theo quy trình tổ chức, dọn các run test không cần giữ sau thời gian nghiệm thu. **Không xóa một run đang được consumer dùng** chỉ vì muốn giảm chi phí.

## 11. Bài tập thực hành: tự chuẩn bị và xác minh dataset

### 11.1. Đề bài

Dùng đúng **bảy giao dịch** của mục 3, cùng hai ngày UTC và quy ước cents/USD đã nêu. Trên một bucket thực hành được cấp quyền:

1. Tạo schema v1 với đầy đủ tám cột, kiểu logic, nullability, grain và quy tắc refund.
2. Sinh đúng một file CSV có header cho mỗi ngày, đặt dưới prefix `dt=2026-11-18` và `dt=2026-11-19` của cùng `run_id`.
3. Tính các tổng kiểm soát từ dòng dữ liệu trước khi upload: số dòng, số PURCHASE/REFUND, tổng purchase, tổng refund và net cents của mỗi ngày.
4. Upload file, lấy object generation, hash SHA-256 và số byte thực, rồi sinh manifest cho từng ngày.
5. Công bố dataset manifest **sau cùng**. Đọc lại các object theo generation để xác minh.
6. Nạp staging bằng Spark hoặc BigQuery với schema tường minh; tính lại controls và so sánh.
7. Mô phỏng một lỗi trong mục 9 trên **run test riêng**, xác nhận pipeline phát hiện và không publish bảng gold.
8. Ghi lại run ID, schema version, dataset manifest URI, kiểm tra PASS/FAIL và chi phí/tài nguyên nếu công cụ có báo.

### 11.2. Gợi ý tự đối chiếu

**Tổng kiểm soát đúng:**

| Ngày | Rows | Purchases | Refunds | Gross cents | Refund cents | Net cents |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 2026-11-18 | **4** | **3** | **1** | **20900** | **2000** | **18900** |
| 2026-11-19 | **3** | **2** | **1** | **10000** | **1000** | **9000** |
| **Tổng** | **7** | **5** | **2** | **30900** | **3000** | **27900** |

**Khóa:** bảy `transaction_id` khác nhau; `TX-1003` tham chiếu `TX-1001`, còn `TX-1006` tham chiếu `TX-1002` của ngày 18.

**Manifest:** số `generation`, hash SHA-256 và byte length **phụ thuộc object thực sự được upload**, vì thế phải lấy chúng từ chương trình/hạ tầng, không dùng số giả định trong đáp án. File đã được upload và kiểm tra tốt chưa đủ; chỉ công bố khi dataset manifest tồn tại và khớp cả hai ngày.

**Tiêu chí lỗi:** nếu dòng có amount không thể parse, hash không trùng hoặc một ngày bị thiếu, ghi **FAILED/QUARANTINED**, không bỏ dòng lỗi để làm các tổng còn lại “khớp”. Việc sửa phải tạo run mới có lineage hoặc thủ tục resume đã kiểm soát.

## 12. Những lỗi triển khai thường gặp

| Sai lầm | Vì sao nguy hiểm | Cách xử lý |
| --- | --- | --- |
| Đọc GCS bằng glob thay vì manifest | Có thể lấy cả run cũ/chưa hoàn tất | Chọn object từ dataset manifest được kiểm chứng |
| Chỉ nhìn file tồn tại | Không biết byte/generation và data quality | Kiểm hash, byte length, contract và totals |
| Chỉ tính `SUM(amount_cents)` | Refund dương bị cộng thêm | Tính gross/refund riêng hoặc dùng CASE |
| Coi `customer_token` là ID cá nhân vô hại | Có thể liên kết tới một người | Phân quyền và quản trị retention |
| Tự parse `amount_cents` thành float | Rủi ro làm tròn, mất chuẩn cents | INT64 cho cents, DECIMAL khi cần tiền chính |
| Không xác định timezone cho ngày | Partition lệch ngày theo môi trường chạy | Chốt UTC và kiểm tra ngày từ timestamp |
| Dedup chỉ theo ngày | Một giao dịch có thể xuất hiện hai partition | Unique key trên cả dataset/run |
| Refund phải tham chiếu purchase cùng ngày | Từ chối nhầm refund hợp lệ hôm sau | Validate trên nguồn/lịch sử được chốt |
| Ghi đè object cùng URI khi chạy lại | Manifest cũ có thể trỏ bytes mới | Run ID mới, generation preconditions |
| Tạo manifest trước khi upload xong | Consumer đọc thiếu ngày/file | Manifest publish cuối và xác minh từ đầu |
| Chỉ so gross/net, không so khóa | Bản ghi có thể bị thay nhưng tổng vẫn giống | So checksums, uniqueness và ID set |
| Tính checksum trên chuỗi không phải bytes thực | Hash không khớp sau thay newline/encoding | Chốt UTF-8/LF và hash chính xác bytes upload |
| Quên kiểm tra quyền GCS ở CI | Job không đọc được dù dữ liệu hợp lệ | Cấp IAM tối thiểu, test theo service account thật |
| Sửa schema nhưng không bump version | Consumer diễn giải sai dữ liệu cũ | Schema version + compatibility review |

## 13. Checklist nghiệm thu trước khi dùng cho bài tiếp theo

- [ ] Bộ dữ liệu có định nghĩa grain, UTC business date và money unit chính xác.
- [ ] Có 7 giao dịch minh họa, chia 4 dòng ngày 18 và 3 dòng ngày 19.
- [ ] Schema chứa đúng 8 cột, trường refund nullable, amount_cents kiểu INT64.
- [ ] CSV UTF-8/LF, header và thứ tự cột nhất quán; không có ghi chú trộn vào file.
- [ ] Khóa transaction duy nhất trên toàn run, refund tham chiếu giao dịch mua hợp lệ.
- [ ] Mỗi file có generation, SHA-256 và byte length thật trong manifest ngày.
- [ ] Hai manifest ngày lưu controls đúng và khớp với dữ liệu đã parse.
- [ ] Dataset manifest xuất bản cuối và liệt kê đúng hai ngày cùng một run ID.
- [ ] Consumer tải theo generation, so SHA-256, parse schema, kiểm ngày và tính lại totals.
- [ ] Đối soát nhận được 7 giao dịch, 30.900 cents mua, 3.000 cents hoàn, 27.900 cents ròng.
- [ ] Run cũ không bị ghi đè; thay đổi/backfill dùng run ID mới và có lineage.
- [ ] Có test fail khi thiếu ngày, trùng ID, sai hash, sai tiền và nạp lặp.
- [ ] Có quyền IAM tối thiểu, không public object, không ghi credential hay dữ liệu cá nhân thật.
- [ ] Có owner, điều kiện publish, run log, trạng thái VALIDATED/FAILED và chính sách cleanup.

## Kết luận

Chuẩn bị dữ liệu giao dịch cho một pipeline Google Cloud không chỉ là đặt vài file CSV lên Cloud Storage. Một bộ dữ liệu có thể thực hành và tái lập phải có **schema rõ ràng, ngày nghiệp vụ nhất quán, quy tắc tiền và refund chính xác, object generation, checksum, manifest xuất bản sau cùng và tổng kiểm soát có thể tính lại**.

Với ví dụ hai ngày, dataset đúng có **7 giao dịch**, gross **30.900 cents**, refund **3.000 cents** và net **27.900 cents (279,00 USD)**. Khi consumer chỉ đọc các object trong manifest đã kiểm chứng, pipeline Spark/BigQuery/dbt phía sau có thể đối soát kết quả, phát hiện dữ liệu thiếu/sai và vận hành theo nguyên tắc DataOps thay vì dựa vào giả định “file có mặt thì dữ liệu đã sẵn sàng”.
