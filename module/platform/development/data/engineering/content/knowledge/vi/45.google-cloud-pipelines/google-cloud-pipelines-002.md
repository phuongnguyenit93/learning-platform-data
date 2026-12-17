# Nạp tệp Cloud Storage vào BigQuery staging bằng load job, kiểm tra kiểu dữ liệu và cách ly tệp không hợp lệ

Một đối tác tải tệp CSV đơn hàng lên **Google Cloud Storage (Cloud Storage/GCS)** mỗi ngày. Nhóm Data Engineering cần đưa tệp vào **BigQuery staging** để dbt, warehouse và các báo cáo dùng tiếp. Nếu một tệp có ngày không tồn tại, số tiền là chuỗi chữ hoặc header bị đảo thứ tự, nạp toàn bộ rồi bỏ qua lỗi có thể khiến bảng staging thiếu dữ liệu mà không ai biết. Nhưng dừng cả nghìn tệp vì một tệp hỏng cũng làm chậm các nguồn hợp lệ.

Giải pháp là quy trình **GCS → BigQuery load job theo tệp → bảng tạm có kiểu → kiểm tra chất lượng → staging chính thức hoặc quarantine**, có manifest và cơ chế chống xử lý trùng. Bài thuộc chương **Pipeline trên Google Cloud** trong module **DATA_ENGINEERING**, áp dụng cho kho dữ liệu/lakehouse, pipeline theo lô, SQL/dbt, orchestration và DataOps. Các tên project, tệp, ngày, số tiền và ngưỡng trong bài đều là **dữ liệu giả định để học**.

## 1. Mục tiêu và tiêu chí thành công

Sau bài này, người học có thể:

1. Chọn **BigQuery load job từ GCS** cho bài toán nhận tệp theo lô; phân biệt với external table và streaming ingestion.
2. Định nghĩa schema CSV, vùng incoming/processed/quarantine và bảng staging có metadata nguồn.
3. Tạo load job kiểm tra **DATE, NUMERIC, STRING** với schema explicit, không bỏ qua dòng lỗi.
4. Phân biệt **lỗi header/format**, **lỗi kiểu dữ liệu** và **lỗi quy tắc nghiệp vụ**.
5. Cách ly **toàn bộ tệp lỗi** nhưng vẫn tiếp nhận các tệp khác đã đạt kiểm tra.
6. Bảo vệ dữ liệu trước duplicate notification, retry, cùng tên object có generation mới và worker crash.
7. Thiết kế test, metrics, IAM, đối soát và xử lý tệp đã sửa.

**Load job SUCCESS không đồng nghĩa một tệp đã được chấp nhận.** Thành công cuối cùng cần: preflight PASS, load SUCCESS, quality gate PASS, promotion có kiểm chứng, manifest đúng và xử lý object theo chính sách.

## 2. Kiến trúc nạp tệp và ranh giới trách nhiệm

| Cách đọc dữ liệu | Phù hợp khi | Giới hạn cần biết |
| --- | --- | --- |
| **BigQuery load job** | GCS đã có tệp, muốn vật lý hóa thành bảng BigQuery theo lô. | Job bất đồng bộ, cần đợi trạng thái cuối; không tự thực thi business rules. |
| **External table** | Muốn truy vấn tệp GCS trực tiếp hoặc thăm dò lake. | Chưa tương đương việc nạp và quản lý trạng thái trong staging nội bộ. |
| **Streaming write** | Sự kiện cần đưa vào BigQuery gần thời gian thực. | Semantics, vận hành và cách kiểm soát lỗi khác với load job theo tệp. |
| **Dataflow/Spark trước BigQuery** | CSV phức tạp, muốn quarantine từng dòng hoặc biến đổi lớn. | Thêm tầng xử lý và kiểm soát chất lượng riêng; vẫn cần lineage. |

~~~mermaid
flowchart TD
    A["Cloud Storage incoming: object + generation"] --> B["Manifest: claim, preflight CSV"]
    B --> C{"Header/format đúng?"}
    C -- "Không" --> Q["Quarantine: tệp và lý do"]
    C -- "Có" --> D["BigQuery LOAD: một object -> bảng temp"]
    D --> E{"Job SUCCESS?"}
    E -- "Dữ liệu lỗi" --> Q
    E -- "Lỗi tạm thời" --> R["Retry giới hạn và cùng job identity"]
    R --> D
    E -- "Có" --> F["SQL quality gate: giá trị, khóa, rule"]
    F --> G{"Quality PASS?"}
    G -- "Không" --> Q
    G -- "Có" --> H["MERGE idempotent -> staging"]
    H --> I["Manifest ACCEPTED, route processed"]
    I --> J["dbt / báo cáo / data product"]
    K["Observability + audit + lineage"] -.-> B
    K -.-> D
    K -.-> F
    K -.-> H
~~~

**Tại sao load một tệp/job?** Nếu một load job nhận ba URI mà một URI sai kiểu, cả job có thể fail; thông tin lỗi không luôn đủ để phân loại từng tệp. Tách job và bảng temp giúp biết chính xác nguồn nào thành công, nguồn nào bị từ chối. Với khối lượng rất lớn gồm nhiều tệp nhỏ, cần cân bằng overhead/quota của mỗi job và có thể validate trước rồi gom các tệp đã đạt điều kiện.

## 3. Contract CSV và ba tệp thực hành

Giả sử dữ liệu đơn hàng có header **đúng thứ tự**:

| Vị trí | Trường | BigQuery type | Quy tắc |
| ---: | --- | --- | --- |
| 1 | **order_id** | STRING | Không rỗng và duy nhất trong tệp. |
| 2 | **order_date** | DATE | Ngày ISO **YYYY-MM-DD** hợp lệ. |
| 3 | **amount_vnd** | NUMERIC | Số thập phân không âm; đơn vị VND; không dùng dấu phân cách hàng nghìn. |
| 4 | **status** | STRING | Một trong **PAID**, **CANCELLED**. |

Ba tệp độc lập tại GCS, mỗi tệp có một header:

**Tệp A — hợp lệ:**

~~~csv
order_id,order_date,amount_vnd,status
O101,2026-12-15,150000.00,PAID
O102,2026-12-15,250000.00,CANCELLED
~~~

**Tệp B — sai kiểu NUMERIC:**

~~~csv
order_id,order_date,amount_vnd,status
O103,2026-12-15,not_a_number,PAID
~~~

**Tệp C — kiểu hợp lệ nhưng trái quy tắc:**

~~~csv
order_id,order_date,amount_vnd,status
O104,2026-12-15,-100.00,PAID
~~~

Chính sách của bài tập là **all-or-nothing theo tệp**: tệp nào có bất cứ lỗi định dạng, kiểu hoặc business rule thì **không có dòng nào của tệp ấy được promote**. Tệp A cần vào staging với **2 dòng**; B và C vào quarantine với lý do **khác nhau**. Trạng thái CANCELLED của O102 là nghiệp vụ hợp lệ; việc loại CANCELLED khỏi báo cáo doanh thu là bước sau, **không phải lỗi ingestion**.

### 3.1. Phân loại lỗi đúng tầng

| Dữ kiện | Kết quả kỹ thuật | Phân loại |
| --- | --- | --- |
| amount_vnd = not_a_number | Không chuyển được sang NUMERIC khi load typed. | TYPE_ERROR, tệp B. |
| order_date = 2026-02-30 | Không phải ngày hợp lệ. | TYPE_ERROR. |
| amount_vnd = -100.00 | NUMERIC hợp lệ; thất bại vì điều kiện amount_vnd >= 0. | BUSINESS_RULE_ERROR, tệp C. |
| Thứ tự order_id và status bị hoán đổi | Có thể vẫn lọt typed load vì đều là STRING. | HEADER_MISMATCH ở preflight. |
| Hai dòng cùng order_id | Có thể load typed thành công. | DUPLICATE_IN_FILE ở SQL quality. |
| Dòng có ít/nhiều cột hoặc quote sai | File CSV không đúng cấu trúc. | FORMAT_ERROR ở preflight/load. |

**Đừng chỉ dùng autodetect.** Nếu hôm nay cột chứa toàn giá trị dạng số nhưng ngày mai xuất hiện chuỗi, schema suy diễn có thể thay đổi giữa các ngày. Một contract rõ ràng giúp kiểm soát tương thích và phát hiện lỗi ngay tại biên.

## 4. Tổ chức Cloud Storage và danh tính phiên bản tệp

~~~text
gs://de-orders-example/
  incoming/orders/2026-12-15/file-a.csv
  incoming/orders/2026-12-15/file-b.csv
  incoming/orders/2026-12-15/file-c.csv
  processed/orders/2026-12-15/...
  quarantine/orders/2026-12-15/...
~~~

**incoming** nhận tệp mới; **processed** chứa tệp đã được chấp nhận; **quarantine** chứa tệp bị từ chối để điều tra. Consumer không được đọc trực tiếp incoming/quarantine. Một phiên bản tệp phải có work key:

~~~text
(bucket, object_name, object_generation, schema_version)
~~~

Cloud Storage **generation** phân biệt các lần ghi nội dung khác nhau cùng tên. Nhưng một BigQuery load job được gọi bằng **gs://bucket/name** không tự bảo đảm đã đọc đúng generation vừa quan sát nếu object bị ghi đè đúng lúc job chạy. Nên áp dụng **quy tắc không overwrite incoming** hoặc copy object theo generation precondition vào tên bất biến trước khi load, rồi mới gắn generation vào manifest.

### 4.1. Manifest tối thiểu

| Trường | Mục đích |
| --- | --- |
| **source_uri, generation, schema_version** | Định danh đúng tệp và hợp đồng. |
| **file_size, checksum/CRC32C** | Đối chiếu tính toàn vẹn khi copy/routing theo metadata khả dụng. |
| **run_id, job_id, temp_table** | Liên kết orchestrator với BigQuery job và bảng temp. |
| **status, error_code, error_message_ref** | Hiểu trạng thái và nguyên nhân; không log payload nhạy cảm. |
| **rows_loaded, rows_promoted** | Kiểm chứng số hàng khi ingest. |
| **received_at, started_at, finished_at** | Giám sát trễ và vận hành. |
| **processed_uri, quarantine_uri** | Vị trí sau routing; còn pending thì không báo xong. |
| **owner, schema_definition_version** | Theo dõi ai cần xử lý và contract nào đã dùng. |

Manifest phải có cơ chế **claim/lease** để hai worker nhận cùng một thông báo không đồng thời chạy promotion. Kết quả của một job và thao tác copy object nằm ở hai dịch vụ riêng; **không có giao dịch nguyên tử tự động giữa BigQuery và Cloud Storage**, nên cần trạng thái trung gian và bước reconciliation.

## 5. Bảng staging typed và bảng tạm theo tệp

Thiết kế hai lớp:

1. **Bảng tạm theo tệp**, ví dụ **demo_de.staging.orders_file_r001**, có chính xác bốn trường CSV và schema được xác định trước. Tệp lỗi có thể để lại bảng temp để điều tra rồi xóa theo TTL.
2. **Bảng staging chính thức**, ví dụ **demo_de.staging.orders**, chỉ nhận dữ liệu qua cổng chất lượng, thêm metadata nguồn và version; consumer được cấp quyền đọc khi phù hợp.

Ví dụ DDL BigQuery Standard SQL cho staging chính thức:

~~~sql
CREATE TABLE IF NOT EXISTS demo_de.staging.orders (
  order_id STRING NOT NULL,
  order_date DATE NOT NULL,
  amount_vnd NUMERIC NOT NULL,
  status STRING NOT NULL,
  source_uri STRING NOT NULL,
  source_generation INT64 NOT NULL,
  ingest_run_id STRING NOT NULL,
  loaded_at TIMESTAMP NOT NULL
)
PARTITION BY order_date
CLUSTER BY order_id;
~~~

Lệnh trên giả định project **demo_de** và dataset **staging** đã tồn tại. Trong production, tên bảng/dataset phải được quản lý theo môi trường; không tạo/tẩy bảng test trong production một cách tùy tiện. Metadata **source_uri, generation, ingest_run_id** được bổ sung ở **bước promotion**, không được giả định CSV nguồn đã có sẵn.

**WRITE_TRUNCATE chỉ nên dùng cho bảng tạm riêng thuộc tệp đang kiểm tra.** Không dùng WRITE_TRUNCATE cho bảng staging chung mỗi khi có tệp mới, vì sẽ xóa dữ liệu các tệp đã nhập.

### 5.1. Location và quyền dữ liệu

Chọn **BigQuery dataset location, job location và Cloud Storage bucket location** tương thích theo các quy tắc load job hiện hành. Trong ví dụ dùng **US** chỉ làm placeholder; hệ thống thật cần kiểm tra region/multi-region của cả hai bên và yêu cầu lưu trú dữ liệu. Một tổ hợp địa lý không tương thích sẽ làm job fail hoặc buộc phải thiết kế luồng sao chép hợp lệ, có thể có chi phí truyền dữ liệu.

## 6. Python tạo BigQuery load job với schema explicit

Ví dụ sau dành cho **một URI bất biến**. Ứng dụng chạy phải được cấu hình danh tính, BigQuery dataset và quyền đọc GCS; các tên suffix/job ID do orchestrator tạo dựa trên manifest và kiểm tra ký tự hợp lệ. Package Python sử dụng **google-cloud-bigquery**.

~~~python
from google.cloud import bigquery

PROJECT = "demo_de"
DATASET = "staging"
LOCATION = "US"  # Thay bằng location thật của dataset.

CSV_SCHEMA = [
    bigquery.SchemaField("order_id", "STRING", mode="REQUIRED"),
    bigquery.SchemaField("order_date", "DATE", mode="REQUIRED"),
    bigquery.SchemaField("amount_vnd", "NUMERIC", mode="REQUIRED"),
    bigquery.SchemaField("status", "STRING", mode="REQUIRED"),
]


def load_single_csv(
    client: bigquery.Client,
    uri: str,
    suffix: str,
    job_id: str,
) -> tuple[str, int]:
    target = f"{PROJECT}.{DATASET}.orders_file_{suffix}"
    config = bigquery.LoadJobConfig(
        source_format=bigquery.SourceFormat.CSV,
        schema=CSV_SCHEMA,
        autodetect=False,
        skip_leading_rows=1,
        field_delimiter=",",
        max_bad_records=0,
        ignore_unknown_values=False,
        allow_jagged_rows=False,
        write_disposition=bigquery.WriteDisposition.WRITE_TRUNCATE,
        create_disposition=bigquery.CreateDisposition.CREATE_IF_NEEDED,
    )
    job = client.load_table_from_uri(
        uri,
        target,
        job_config=config,
        job_id=job_id,
        location=LOCATION,
    )
    job.result()  # Chờ job kết thúc; sẽ báo lỗi nếu load thất bại.
    table = client.get_table(target)
    return target, table.num_rows
~~~

**Các quyết định kỹ thuật:**

- **schema** khai báo đủ cột và kiểu; **autodetect=False** không đổi schema theo mẫu dữ liệu.
- **skip_leading_rows=1** chỉ bỏ một hàng header đã được xác nhận. Nó **không kiểm chứng tên và thứ tự header**.
- **max_bad_records=0** không cho phép cố ý bỏ qua các bản ghi lỗi khi load typed.
- **ignore_unknown_values=False**, **allow_jagged_rows=False** hạn chế việc âm thầm bỏ cột hoặc chấp nhận dòng thiếu cột.
- **WRITE_TRUNCATE** ở đây chỉ an toàn vì bảng temp thuộc riêng một work_key và được bảo vệ bởi quyền sở hữu.
- **job.result()** cần được đợi; chỉ nhận object Job sau lệnh nộp job chưa chứng minh load đã thành công.

Ví dụ là **hàm load**, chưa phải ứng dụng production end-to-end. Nếu worker chết sau khi job được nộp, hãy dùng **job_id có tính xác định** theo work_key để truy vấn job đã tồn tại; không nộp một job mới với ID ngẫu nhiên chỉ vì mất phản hồi. Cần kiểm tra cả **job.errors và trạng thái cuối**, phân biệt lỗi hạ tầng có thể retry với lỗi dữ liệu phải quarantine.

### 6.1. Preflight CSV header trước khi load

Vì cột **order_id** và **status** đều STRING, CSV có thể bị đảo cột nhưng vẫn qua typed load. Preflight nên kiểm tra header đúng từng vị trí:

~~~python
import csv

EXPECTED_HEADER = ["order_id", "order_date", "amount_vnd", "status"]


def validate_header(stream):
    # stream: text stream UTF-8 của object generation đã khóa.
    reader = csv.reader(stream)
    actual = next(reader, None)
    if actual != EXPECTED_HEADER:
        raise ValueError(
            f"HEADER_MISMATCH expected={EXPECTED_HEADER} actual={actual}"
        )
~~~

Ứng dụng phải mở GCS stream đúng generation, xử lý encoding/BOM, quy ước delimiter/quotes và nếu cho phép newline trong chuỗi trích dẫn thì dùng parser hỗ trợ. Đọc một dòng header đơn giản **không thay thế hoàn toàn parse CSV**: tệp có thể hỏng ở dòng sau. Khi không đảm bảo CSV hợp lệ, load job vẫn phải kiểm tra định dạng và loại tệp thất bại.

## 7. Cổng chất lượng sau load: typed chưa đủ

Với tệp C, BigQuery hoàn toàn có thể chuyển **-100.00** sang NUMERIC. Nếu chỉ dựa trên thành công của load job, một bản ghi vi phạm quy tắc sẽ lọt vào staging.

Giả sử bảng temp của tệp C là **demo_de.staging.orders_file_r003**:

~~~sql
SELECT
  COUNT(*) AS total_rows,
  COUNTIF(
       order_id IS NULL
    OR TRIM(order_id) = ''
    OR order_date IS NULL
    OR amount_vnd IS NULL
    OR amount_vnd < 0
    OR status IS NULL
    OR status NOT IN ('PAID', 'CANCELLED')
  ) AS invalid_rows,
  COUNT(*) - COUNT(DISTINCT order_id) AS duplicate_order_ids
FROM demo_de.staging.orders_file_r003;
~~~

Với **tệp C**: **total_rows=1, invalid_rows=1, duplicate_order_ids=0**. Tệp **bị từ chối toàn bộ**. Với A: **total_rows=2, invalid_rows=0, duplicate_order_ids=0**. Tệp A đạt các rule trong bài.

Ở hệ thống thật cần kiểm tra thêm kỳ dữ liệu, quan hệ tham chiếu, định dạng tiền tệ, sự tương thích schema, tổng đối soát nguồn, bản ghi sửa và giới hạn khối lượng bất thường. Một file có thể có schema đúng nhưng **nội dung sai về mặt nghiệp vụ**.

### 7.1. Nếu cần quarantine từng bản ghi: raw landing + SAFE_CAST

Nếu yêu cầu là **giữ các dòng hợp lệ trong một tệp có vài dòng lỗi**, thiết kế khác là nạp các cột vào **raw landing dạng STRING** khi CSV vẫn parse được, rồi dùng **SAFE_CAST** để phân loại:

~~~sql
-- Ví dụ raw landing; bảng này có đủ bốn cột kiểu STRING.
SELECT
  order_id,
  order_date AS raw_order_date,
  amount_vnd AS raw_amount,
  SAFE_CAST(order_date AS DATE) AS parsed_date,
  SAFE_CAST(amount_vnd AS NUMERIC) AS parsed_amount,
  CASE
    WHEN SAFE_CAST(order_date AS DATE) IS NULL THEN 'INVALID_DATE'
    WHEN SAFE_CAST(amount_vnd AS NUMERIC) IS NULL THEN 'INVALID_AMOUNT'
    WHEN SAFE_CAST(amount_vnd AS NUMERIC) < 0 THEN 'NEGATIVE_AMOUNT'
    WHEN status NOT IN ('PAID', 'CANCELLED') THEN 'INVALID_STATUS'
    ELSE 'VALID'
  END AS validation_status
FROM demo_de.raw_landing.orders_string_rows;
~~~

**SAFE_CAST** trả NULL khi giá trị không đổi được kiểu, hỗ trợ kiểm soát lỗi ở mức dòng. Tuy nhiên cách này **không xử lý được mọi CSV hỏng cú pháp**, cũng không được áp dụng lẫn với chính sách all-or-nothing của bài tập mà không có phê duyệt. Một hệ thống chỉ có file-level quarantine không nên báo đã hỗ trợ row-level quarantine.

## 8. Promotion từ bảng temp vào staging chính thức

Khi load và quality đều đạt, thực hiện **MERGE** theo khóa source version để một bản thông báo trùng không thêm lại dữ liệu:

~~~sql
-- Giá trị generation là số minh họa, không phải metadata thật.
MERGE demo_de.staging.orders AS target
USING (
  SELECT
    order_id,
    order_date,
    amount_vnd,
    status,
    'gs://de-orders-example/incoming/orders/2026-12-15/file-a.csv'
      AS source_uri,
    1700000000000001 AS source_generation,
    'load-r001' AS ingest_run_id,
    CURRENT_TIMESTAMP() AS loaded_at
  FROM demo_de.staging.orders_file_r001
) AS source
ON target.source_uri = source.source_uri
   AND target.source_generation = source.source_generation
   AND target.order_id = source.order_id
WHEN NOT MATCHED THEN
  INSERT (
    order_id, order_date, amount_vnd, status,
    source_uri, source_generation, ingest_run_id, loaded_at
  )
  VALUES (
    source.order_id, source.order_date, source.amount_vnd,
    source.status, source.source_uri, source.source_generation,
    source.ingest_run_id, source.loaded_at
  );
~~~

**Đúng phạm vi của bảo vệ này:** cùng **source_uri + generation + order_id** sẽ không được thêm hai lần khi đã có trong bảng. Một file **generation khác** chứa cùng order_id có thể xuất hiện như một bản ghi mới; chính sách correction/CDC/upsert và **business key** phải được xử lý riêng. Trước MERGE phải kiểm tra **order_id duy nhất trong source file**; không nên trông cậy vào MERGE để tự gỡ trùng input.

**MERGE không tự giải quyết mọi race condition.** Hai worker cùng xử lý một work_key chưa tồn tại cần cơ chế claim/lease, writer ownership và kiểm tra kết quả sau retry. Trạng thái ACCEPTED chỉ được cập nhật sau khi xác minh promotion thành công, và việc chuyển object qua processed được ghi riêng.

### 8.1. Kết quả thực hành sau promotion

- Tệp A: BigQuery load temp **2** dòng; quality PASS; lần promotion đầu thêm **2** dòng.
- Tệp B: load job **FAILED**, không promote; chuyển sang quarantine với lý do TYPE_ERROR.
- Tệp C: load temp **1** dòng, quality FAIL; không promote; chuyển sang quarantine với lý do BUSINESS_RULE_ERROR.
- Nếu có thông báo lặp cho A **cùng generation**, không thêm dòng nào vào staging; manifest cho biết file đã được xử lý.

Kết quả staging ban đầu rỗng sẽ gồm hai bản ghi **O101/150000.00/PAID** và **O102/250000.00/CANCELLED**. Trong bài này O102 vẫn hợp lệ; mô hình doanh thu downstream có thể quyết định chỉ cộng PAID.

## 9. Quarantine tệp lỗi và state machine

Quarantine cần **giữ tệp bị từ chối cùng lý do**, không phải chỉ xóa tệp để dashboard hết báo đỏ. Cần bảo vệ nội dung lỗi vì đó vẫn có thể là dữ liệu cá nhân hoặc dữ liệu nhạy cảm.

~~~mermaid
stateDiagram-v2
  [*] --> RECEIVED
  RECEIVED --> PREFLIGHT
  PREFLIGHT --> LOADING: Header PASS
  PREFLIGHT --> REJECTED: Header/format lỗi
  LOADING --> QUALITY_CHECK: Job SUCCESS
  LOADING --> RETRY_PENDING: Lỗi tạm thời
  LOADING --> REJECTED: Dữ liệu lỗi
  RETRY_PENDING --> LOADING: Retry có giới hạn
  QUALITY_CHECK --> PROMOTING: Business rules PASS
  QUALITY_CHECK --> REJECTED: Business rules FAIL
  PROMOTING --> ACCEPTED: Promotion đã xác minh
  PROMOTING --> RETRY_PENDING: Lỗi tạm thời
  REJECTED --> QUARANTINE_ROUTING
  QUARANTINE_ROUTING --> QUARANTINED: Copy đã xác minh
  ACCEPTED --> PROCESSED_ROUTING
  PROCESSED_ROUTING --> DONE: Copy đã xác minh
~~~

Không tự gộp **QUARANTINE_ROUTING** với **QUARANTINED**: copy object có thể thất bại. Tương tự, nếu BigQuery đã nhận dữ liệu và worker chết trước bước processed, hãy retry **routing/manifest** thay vì ingest một lần nữa.

### 9.1. Copy an toàn và tái gửi tệp đã sửa

Chuyển tệp qua prefix/bucket thường là **copy/rewrite + kiểm tra + xóa nguồn nếu chính sách cho phép**; không phải giao dịch atomically commit chung với BigQuery. Vì thế:

1. Đối chiếu **bucket/name/generation** của object cần copy.
2. Sử dụng **generation precondition** khi copy/xóa để không ghi đè hoặc xóa nhầm phiên bản khác.
3. Xác minh đối tượng đích (metadata/size/checksum khi có) và cập nhật manifest.
4. Chỉ xóa nguồn khi đã xác minh bản sao, không vướng retention/hold.
5. Quarantine có quyền riêng và retention/lifecycle theo chính sách, không để consumer tự đọc dữ liệu lỗi.

Khi nguồn sửa B, cần nhận **một object generation mới hoặc tên tệp version mới**, không thay đổi lịch sử bản lỗi. Retry lỗi hạ tầng của cùng generation khác với **đánh giá lại bytes đã được sửa**.

## 10. Retry, duplicate notifications và đối soát sau sự cố

Hệ thống nhận sự kiện từ GCS qua Pub/Sub/Eventarc/điều phối có thể gặp thông báo lặp và tới không đúng thứ tự. Không được coi **một thông báo = một tệp duy nhất chưa từng xử lý**.

~~~text
work_key = bucket + object_name + generation + schema_version
job_id   = tên xác định được xây từ work_key và phiên bản job
~~~

| Tình trạng manifest | Hành động khi nhận thêm message |
| --- | --- |
| **DONE/ACCEPTED** | Không nạp lại; ghi metric duplicate/deduplicated. |
| **QUARANTINED** | Không retry dữ liệu lỗi như lỗi mạng; chờ tệp sửa generation mới. |
| **LOADING/PROMOTING** | Kiểm tra lease/owner, tra BigQuery job và target trước khi làm lại. |
| **RETRY_PENDING** | Retry có giới hạn, exponential backoff/jitter, giữ work_key. |
| **RECEIVED** | Claim công việc nếu chưa có worker sở hữu hợp lệ. |

Phân loại lỗi:

- **Permanent data error:** header sai, NUMERIC/DATE sai, amount âm, khóa trùng → quarantine.
- **Potentially transient:** lỗi mạng, rate limit/quota tạm thời, backend timeout → retry có giới hạn, cảnh báo nếu quá hạn.
- **Unknown/ambiguous:** client mất phản hồi sau job submit hoặc MERGE → **tra bằng chứng trước khi chạy lại**.

Nếu mất mạng sau MERGE, job có thể đã thành công. Retry một INSERT không có khóa sẽ tạo bản ghi trùng. Nếu job load đã tồn tại với cùng job ID, cần **query existing job** để biết trạng thái. Thiết kế reconciliation định kỳ giữa **manifest, BigQuery staging, temp table và vị trí object** để tìm kết quả nửa chừng.

## 11. IAM, chi phí, quan sát và SLO

### 11.1. IAM theo trách nhiệm

| Identity | Quyền cần thiết | Không nên có mặc định |
| --- | --- | --- |
| **Loader service account** | Đọc object đã cho phép, tạo BigQuery job, ghi bảng temp trong dataset CI/staging. | Editor trên toàn project hoặc quyền xóa mọi bucket. |
| **Promoter/validator** | Truy vấn temp, chạy quality, ghi bảng staging, cập nhật manifest. | Quyền tùy ý sửa các dataset production khác. |
| **Quarantine router** | Copy vào quarantine/processed, xóa incoming khi chính sách yêu cầu. | Quyền chia sẻ dữ liệu lỗi cho consumer. |
| **Consumer/dbt** | Chỉ đọc staging đã được kiểm soát hoặc mart. | Quyền xem tệp incoming/quarantine. |
| **Operator/auditor** | Xem metadata lỗi/job ID và trạng thái có phân quyền. | Truy cập mọi raw payload/secret qua logs. |

Ưu tiên service account/workload identity và secret manager theo khả năng nền tảng; không hardcode key trong mã. Kiểm tra mã hóa, phân loại dữ liệu, khu vực lưu, retention và xóa dữ liệu lỗi đúng chính sách. **Quarantine không phải kho vô thời hạn.**

### 11.2. Metrics nên có

| Metric | Ý nghĩa |
| --- | --- |
| **files_received_total** | Số phiên bản object xuất hiện trong incoming. |
| **files_load_success_total** | Số file load typed SUCCESS, chưa chắc quality PASS. |
| **files_promoted_total** | Số file thực sự được chấp nhận vào staging. |
| **files_quarantined_total** | Số file lỗi đã được cách ly có bằng chứng. |
| **quarantine_routing_pending** | Số file cần cách ly nhưng chưa hoàn thành copy. |
| **rows_loaded / rows_promoted** | Số hàng qua từng cổng, giúp phát hiện thiếu/nhân dòng. |
| **ingest_latency_seconds** | Từ object finalize đến khi staging được công bố. |
| **duplicate_event_count** | Số thông báo lặp được nhận diện và không tạo dữ liệu trùng. |

Ví dụ SLO giả định: **ít nhất 99% file hợp lệ được chấp nhận vào staging trong vòng 30 phút kể từ khi tải lên GCS hoàn tất**. Phải định nghĩa file hợp lệ, thời điểm bắt đầu, cửa sổ đo và các ngoại lệ. **Tệp sai schema không được tính là giao hàng thành công** chỉ vì job đã trả response.

Alert nên phát hiện: file không đến theo lịch; tăng đột biến TYPE_ERROR/QUALITY_ERROR; retry quá nhiều; pending routing lâu; staging không có dữ liệu nhưng có job SUCCESS; số dòng lệch dự kiến; ingestion latency gần deadline. Liên kết từng alert với **source_uri, generation, job_id, owner, runbook** trong log/manifest có phân quyền.

Chi phí cần đo: số BigQuery load jobs, query validation/MERGE, bytes lưu trên BigQuery/temp, lưu trữ/nhân bản quarantine, copy object, số lần retry và thời gian vận hành. Chiến lược **một file/job** dễ khoanh lỗi nhưng có thể gây overhead/quota với nhiều file rất nhỏ; khi gom file để tối ưu phải bảo toàn đường truy vết và cơ chế cách ly lỗi tương đương.

## 12. Ma trận kiểm thử trước production

| Test | Đầu vào | Kết quả cần chứng minh |
| --- | --- | --- |
| **GCS-01** | A: 2 bản ghi đúng contract. | Load PASS, quality PASS, 2 dòng được promote. |
| **GCS-02** | B: amount = not_a_number. | TYPE_ERROR, quarantine; không tạo dòng staging. |
| **GCS-03** | C: amount = -100.00. | Load PASS, quality FAIL, quarantine. |
| **GCS-04** | Đảo header của hai cột STRING. | Preflight từ chối dù kiểu vẫn có thể parse. |
| **GCS-05** | Hai dòng cùng order_id. | Quality fail, không promote. |
| **GCS-06** | Lặp thông báo cùng generation của A. | Không tăng số dòng staging. |
| **GCS-07** | Sửa tệp cùng tên tạo generation mới. | Công việc mới/phiên bản mới, không nhầm retry. |
| **GCS-08** | Worker chết sau khi tạo load job. | Tra job_id, đối soát trạng thái; không nộp vô hạn job mới. |
| **GCS-09** | Copy quarantine bị lỗi. | Routing pending và alert, không báo cách ly thành công. |
| **GCS-10** | File đúng kiểu nhưng đến sau hạn. | Ingest hợp lệ nhưng ghi vi phạm freshness SLO. |

Kiểm thử dùng **bucket và dataset riêng**, dữ liệu tổng hợp, quyền CI tối thiểu; không thử xóa/tạo bảng production. Khi kết quả fail, ghi rõ lỗi dữ liệu, lỗi quyền hoặc lỗi hạ tầng; không “fix” bằng cách tăng max_bad_records để bỏ mất dữ liệu.

## 13. Bài thực hành: quyết định chấp nhận và cách ly ba tệp

### Đề bài

Một pipeline nhận ba tệp **A, B, C ở mục 3** trong cùng kỳ. Bảng staging ban đầu rỗng, mỗi tệp có object generation riêng, **không bỏ qua bản ghi lỗi**, và chỉ promote tệp khi **header + typed load + quality rule đều đạt**. Contract gồm bốn cột theo thứ tự đã cho; **amount_vnd ≥ 0**, **status thuộc PAID/CANCELLED**, **order_id duy nhất trong tệp**.

1. Điền kết quả preflight, load job, quality gate và routing cho từng tệp A/B/C.
2. Tính tổng số bản ghi **đã promote** và ghi **order_id, amount_vnd, status** của chúng.
3. Giải thích vì sao chỉ dùng schema NUMERIC sẽ không phát hiện tệp C; viết điều kiện SQL cần bổ sung.
4. A đã promote nhưng worker nhận lại message cho **cùng generation**. Cần xử lý thế nào để không có dòng trùng?
5. Nếu đối tác sửa B và tải lại, làm thế nào phân biệt tệp đã sửa với retry tệp cũ?
6. Vì sao không nên nạp cả A/B/C thành **một load job nhiều URI** khi yêu cầu cách ly tệp lỗi rõ ràng?

<details>
<summary>Đáp án tự đối chiếu</summary>

**Câu 1.** A: header PASS → load SUCCESS → quality PASS → promote và route processed. B: header PASS → load FAILED do not_a_number không chuyển được NUMERIC → quarantine với TYPE_ERROR. C: header PASS → load SUCCESS → quality FAIL do amount_vnd âm → quarantine với BUSINESS_RULE_ERROR. Không có dữ liệu của B/C được promote.

**Câu 2.** **2 dòng**: **O101, 150000.00, PAID** và **O102, 250000.00, CANCELLED**. O102 là trạng thái hợp lệ trong staging dù downstream có thể loại khỏi phép tính doanh thu.

**Câu 3.** **-100.00** vẫn là NUMERIC hợp lệ. Bổ sung quality rule **amount_vnd < 0** trong COUNTIF/WHERE; nếu có ít nhất một bản ghi vi phạm thì reject cả tệp.

**Câu 4.** Dùng **bucket + object_name + generation + schema_version** làm work_key; manifest ACCEPTED/DONE chặn xử lý lại. MERGE dựa trên **source_uri + generation + order_id** là lớp bảo vệ bổ sung, cùng lock/lease chống race condition.

**Câu 5.** Tệp sửa được gửi bằng **generation mới** (hoặc URI version mới), tạo work_key và kết quả mới, giữ dấu vết của bản quarantine cũ. Retry lỗi hạ tầng cho cùng generation không làm thay nội dung nguồn.

**Câu 6.** Một job gồm nhiều URI có thể fail toàn bộ khi B sai kiểu, làm A không được nạp dù hợp lệ; thông báo lỗi không luôn liệt kê đầy đủ mọi tệp/dòng lỗi. **Một job/một tệp + bảng temp riêng** cho phép cô lập A, B, C và xử lý lỗi theo tầng. Nếu tải quá lớn, cần thêm pre-validation theo tệp trước khi gom batch.

</details>

## 14. Checklist triển khai DataOps

- [ ] Contract có schema, thứ tự header, delimiter, encoding, owner và schema version.
- [ ] Object incoming là bất biến hoặc đã được copy sang URI bất biến với generation precondition.
- [ ] Manifest có **work_key, run_id, load_job_id, trạng thái, lỗi, số hàng, generation và checksum**.
- [ ] Preflight kiểm tra header, không coi skip_leading_rows là kiểm tra tên cột.
- [ ] Load job có schema explicit, không bỏ qua bản ghi lỗi và ghi **bảng temp riêng cho file**.
- [ ] Đã phân biệt load FAILURE với quality FAILURE sau typed load.
- [ ] Chỉ dữ liệu đạt toàn bộ rule mới được MERGE/INSERT vào staging; không overwrite bảng chung.
- [ ] Promotion có idempotency, claim/lease và reconciliation khi retry hoặc crash.
- [ ] File sai được quarantine có reason code; bước copy/routing được kiểm chứng.
- [ ] File sửa được quản lý qua generation mới; giữ audit của file cũ.
- [ ] IAM theo least privilege; bảo vệ quarantine, logs và tệp nhạy cảm.
- [ ] Location/quota/chi phí job được giám sát; cân bằng file-level isolation với overhead.
- [ ] Alert đo cả file thiếu, ingest latency, type/quality error, pending routing và duplicate event.
- [ ] CI có test positive, negative, lỗi quyền, load job lỗi, retry, generation mới và partial routing.

**Ghi nhớ:** load job từ Cloud Storage tới BigQuery chỉ là một bước trong chuỗi kiểm soát dữ liệu. Để staging đáng tin cậy, phải kết hợp **schema tường minh, kiểm tra giá trị theo nghiệp vụ, quarantine theo tệp, ghi nhận trạng thái có phiên bản, idempotency và giám sát**. Nhờ vậy, một tệp không hợp lệ không làm hỏng cả lô, dữ liệu chưa đạt chuẩn không lọt vào warehouse và mỗi quyết định chấp nhận/từ chối đều có bằng chứng.
