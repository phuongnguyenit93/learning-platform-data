# Bàn giao pipeline thanh toán với sơ đồ từ nguồn đến đích, lệnh chạy lại và bảng kiểm soát từng lô

## 1. Mục tiêu bàn giao

Một pipeline chạy đúng một lần chưa đủ để giao cho người khác vận hành. Người nhận cần biết dữ liệu nào được công bố, trạng thái nào có thể chạy lại, cách phát hiện thiếu một lượt thanh toán và bằng chứng rằng sửa lỗi không làm tăng doanh thu giả.

Bài thực hành thuộc **DATA_ENGINEERING**, dùng tình huống `doi-soat-thanh-toan`: Python kiểm tra dữ liệu, PyArrow ghi Parquet và DuckDB đối soát. Đây là một pipeline theo lô trên máy cục bộ. Cách tổ chức vùng dữ liệu, công bố tập tệp và kiểm soát chất lượng cũng là nền tảng cho kho dữ liệu hoặc lakehouse. Không cần triển khai dịch vụ đám mây, Spark hay dbt để hoàn thành bài; khi mở rộng, chúng vẫn phải giữ nguyên hợp đồng dữ liệu và phép kiểm soát này.

Sau bài học, người học cần bàn giao được:

- Sơ đồ nguồn đến đích có cả đường lỗi, vùng chưa công bố và trạng thái chạy lại.
- Lệnh vận hành mà người khác thực hiện được từ một thư mục sạch.
- Danh sách tệp đã công bố, mã lô, tập khóa và tổng ba cột tiền của từng lô.
- Bằng chứng phát lại B, dựng lại toàn bộ và phục hồi khóa bị mất không thay đổi kết quả đúng.
- Báo cáo sai lệch, thời gian xử lý và dung lượng đầu vào với cách đo rõ ràng.

Đây là **đề bài và mẫu hồ sơ bàn giao**, không phải thông báo rằng một chương trình `payments.py` đã có sẵn trong kho. Các giao diện lệnh ở phần 6 là giao diện đề xuất để người học triển khai và nộp kèm mã nguồn.

## 2. Hợp đồng nguồn và định nghĩa chỉ tiêu

Lưu đầu vào thành `12-payments.csv`, gồm đúng năm cột:

```text
order_id,attempt,captured,refunded,fee
```

Tất cả giá trị là số nguyên. `order_id > 0`, `attempt > 0`; ba khoản tiền không âm và `refunded <= captured` trên **từng lượt**. Không tự thêm điều kiện `fee <= captured`: lượt chưa thu vẫn có phí bằng 1 trong bộ dữ liệu này. Một lượt có thể có tiền thực nhận âm.

Khóa nghiệp vụ là `(order_id, attempt)`, không phải chỉ `order_id` và cũng không phải vị trí dòng. Hai dòng cùng khóa, cùng cả ba khoản tiền là cùng một lượt bị gửi lại. Hai dòng cùng khóa nhưng khác bất kỳ khoản tiền nào là **xung đột cần đối soát**; không lấy dòng cuối cùng để che mất xung đột.

Định nghĩa báo cáo:

```text
lượt duy nhất = số khóa (order_id, attempt) khác nhau
số đơn        = số order_id khác nhau
đơn đã thu    = số order_id có ít nhất một lượt captured > 0
thực nhận     = SUM(captured) - SUM(refunded) - SUM(fee)
```

Đơn đã hoàn toàn bộ vẫn là đơn đã thu. Vì vậy hai đơn 1 và 2 không bị loại khỏi số đơn thành công. Các khoản tiền dùng **cùng một đơn vị của đề**, không tự gán VND, USD hay quy đổi. Số `8.290` trong bảng tiếng Việt nghĩa là số nguyên 8290, không phải số thập phân 8,29.

### 2.1. Dữ liệu đủ để tự dựng nguồn

Có thể dùng tệp mẫu `temp-module/data-analyst-checks/data/12-payments.csv` trong kho học liệu. Nếu không có tệp đó, đoạn mã sau tái tạo đúng 110 dòng dữ liệu, đúng thứ tự chia trang. Không đọc tệp từ mạng.

```python
# make_source.py
import csv
from pathlib import Path

rows = []
for order_id in range(1, 81):
    rows.append((order_id, 1, 100, 100 if order_id <= 2 else 0, 1))
for order_id in range(81, 91):
    rows.append((order_id, 1, 0, 0, 1))
    rows.append((order_id, 2, 100 if order_id <= 86 else 0, 0, 1))
for order_id in range(91, 101):
    rows.append((order_id, 1, 0, 0, 1))
assert len(rows) == 110
with Path("12-payments.csv").open("w", newline="", encoding="utf-8") as f:
    writer = csv.writer(f)
    writer.writerow(["order_id", "attempt", "captured", "refunded", "fee"])
    writer.writerows(rows)
```

API giả lấy **80 dòng dữ liệu đầu** làm trang A và 30 dòng còn lại làm trang B. Tiêu đề không được tính. Kịch bản giao dữ liệu là `A, B, B`; thứ tự tệp chỉ phục vụ chia trang, không mang nghĩa mới nhất hay ưu tiên cập nhật.

Sau khi đã kiểm tra nguồn, lưu bản chụp bất biến và mã SHA-256 của tệp nguồn. Từ bản chụp đó lập bảng kiểm soát kỳ vọng cho A và B, bao gồm **toàn bộ tập khóa và giá trị tiền**. Không dùng tệp Parquet đang bị kiểm tra làm nguồn duy nhất để tự tạo lại số liệu kỳ vọng.

## 3. Sơ đồ nguồn đến đích và trách nhiệm từng vùng

```mermaid
flowchart TD
    S[12-payments.csv: bản chụp nguồn] --> E[Bảng kỳ vọng: khóa và ba khoản tiền]
    S --> API[API giả: A, B, phát lại B]
    API --> V[Kiểm tra kiểu, miền giá trị và xung đột khóa]
    V -->|Sai hoặc xung đột| Q[rejects: dòng gốc và lý do]
    V -->|Hợp lệ| ST[staging: Parquet chưa công bố]
    ST --> C[Đọc lại, tính SHA-256 và bảng kiểm soát thực tế]
    C --> P[Công bố bằng thay thế manifest nguyên tử]
    P --> F[Danh sách Parquet đang có hiệu lực]
    P --> CUR[Lưu con trỏ sau công bố]
    F --> D[DuckDB: báo cáo và kế hoạch truy vấn]
    E --> R[Đối soát hai chiều]
    F --> R
    R --> H[Hồ sơ bàn giao và báo cáo sai lệch]
```

Cấu trúc bàn giao gợi ý:

```text
submission/
  make_source.py
  payments.py
  requirements.lock.txt
  README-runbook.md
  input/12-payments.csv
  baseline/
    staging/
    data/
    manifests/current.json
    controls/expected-rows.csv
    controls/expected-batches.json
    checkpoints/cursor.json
    rejects/
    reports/
  rebuild/
  incident/
```

- `staging/`: tệp đang ghi hoặc chưa được chấp thuận. DuckDB không đọc vùng này.
- `data/`: có thể có cả tệp đã công bố và tệp mồ côi do tiến trình dừng. Có tệp ở đây **không đồng nghĩa đã công bố**.
- `manifests/current.json`: nguồn sự thật về **tập tệp có hiệu lực**. Mỗi báo cáo lấy một ảnh chụp manifest rồi đọc đúng danh sách đó, không quét `data/*.parquet`.
- `controls/expected-*`: kỳ vọng lấy từ nguồn đã kiểm tra; tách khỏi bảng thực tế lấy từ Parquet.
- `checkpoints/`: tối ưu việc tiếp tục đọc nguồn, không phải bằng chứng rằng tiền đã được công bố.
- `rejects/`: giữ dòng gốc, mã lô, lý do, thời điểm phát hiện; không sửa dòng sai thành đúng mà không để lại dấu vết.

Bản thực hành dùng **một tiến trình ghi**. Việc thay manifest bằng tệp tạm rồi đổi tên cần thực hiện trên cùng hệ thống tệp hỗ trợ thay thế nguyên tử. Không coi thao tác này là giao dịch phân tán hay cam kết bền vững trước mọi lỗi mất điện. Nếu có nhiều người ghi hoặc dùng object storage, cần cơ chế phiên bản và kiểm soát ghi đồng thời tương ứng, không sao chép nguyên giả định của bài này.

## 4. Hợp đồng chạy lại và cửa sổ sự cố

### 4.1. Nhận diện lô và nhận diện lượt là hai lớp khác nhau

Dùng mã lô ổn định cho một nội dung trang: chuẩn hóa các số nguyên, sắp theo `(order_id, attempt)`, tuần tự hóa có quy tắc cố định rồi băm. Ghi rõ quy tắc trong hồ sơ, chẳng hạn JSON UTF-8 dạng mảng, không có khoảng trắng dư. Mã nội dung này khác với SHA-256 của tệp Parquet; cùng dữ liệu có thể tạo byte Parquet khác khi đổi phiên bản thư viện.

Mã lô giúp nhận ra B được giao lại. Khóa nghiệp vụ vẫn cần để phát hiện một lượt xuất hiện trong **hai lô khác nhau**. Không thể chỉ đổi tên tệp theo ngày giờ rồi cho rằng đã chống trùng.

Đối với bộ nguồn này, A và B không chồng khóa. Hợp đồng tham khảo cho bài nộp:

1. Chuẩn hóa và kiểm tra toàn bộ trang trước khi công bố.
2. Gộp dòng trùng hoàn toàn trong trang; ghi số lượng trùng vào nhật ký.
3. Nếu cùng khóa có giá trị tiền khác nhau, chặn công bố trang đó và ghi bằng chứng xung đột.
4. Nếu mã nội dung lô đã được công bố, kiểm tra tệp, hash, khóa và số kiểm soát còn đúng, rồi bỏ qua việc ghi thêm.
5. Nếu một trang mới chồng khóa với lô khác, chặn để đối soát trong phạm vi bài này. Không âm thầm công bố chồng rồi dùng `DISTINCT` để làm đẹp báo cáo.

Việc dừng vì xung đột khác với loại một dòng vi phạm hợp đồng. Với phép thử dòng sai độc lập, ghi dòng bị loại và không thay đổi tập tệp hợp lệ đang có hiệu lực.

### 4.2. Thứ tự công bố

```text
FETCH -> VALIDATE -> WRITE staging -> VERIFY
      -> MOVE tệp hoàn chỉnh -> COMMIT manifest -> SAVE cursor
```

Một lần commit manifest phải công bố đồng thời: đường dẫn tệp, mã lô, hash tệp, số dòng, tập khóa và tổng tiền. Không ghi danh sách tệp và sổ kiểm soát bằng hai lần cập nhật độc lập rồi coi cả hai đã nhất quán.

| Điểm dừng | Trạng thái có thể thấy | Hành vi khi chạy lại |
|---|---|---|
| Đang ghi staging | Tệp chưa hoàn chỉnh, không có trong manifest | Bỏ qua khi truy vấn; tạo lại lô |
| Tệp hoàn chỉnh nhưng chưa commit manifest | Tệp mồ côi | Không tính tiền từ tệp đó; xác minh rồi tái sử dụng hoặc tạo lại theo quy tắc đã nộp |
| Sau commit B, trước lưu con trỏ | Manifest có A và B, con trỏ còn ở sau A | Nguồn giao lại B; xác minh B đã công bố, không thêm tệp hoặc dòng |
| Sau lưu con trỏ | Manifest và con trỏ nhất quán | Tiếp tục từ vị trí đã lưu |
| Manifest có B nhưng hash hoặc kiểm soát sai | Dữ liệu công bố không còn đáng tin | Báo lỗi, không coi là phát lại an toàn; chuyển sang quy trình sửa |

**Cửa sổ phải diễn tập** là dòng thứ ba. Trước khi bật điểm dừng, lưu thông tin nguồn, manifest và con trỏ. Sau lần chạy bị dừng, chứng minh manifest đã có B nhưng con trỏ chưa được lưu cho B. Sau khởi động lại, chứng minh nguồn thực sự giao lại B và số lần công bố B vẫn bằng một.

Đây là xử lý giao lại theo kiểu ít nhất một lần với tác dụng công bố lặp an toàn trong các giả định đã nêu, không phải lời hứa “exactly-once” cho mọi nguồn, mọi lỗi và mọi hệ thống.

## 5. Bảng kiểm soát từng lô

Mỗi mục manifest cần tối thiểu các trường sau. Dùng số nguyên trong máy; dấu chấm phân cách hàng nghìn chỉ dùng trong báo cáo hiển thị.

| Trường | Ý nghĩa / điều kiện kiểm tra |
|---|---|
| `source_snapshot_sha256` | Liên kết tới đúng bản chụp CSV |
| `batch_id`, `source_page` | Mã nội dung ổn định và nhãn A/B để giải thích |
| `file_path`, `file_sha256` | Tệp có hiệu lực và băm byte tệp thực tế |
| `schema_version` | Phiên bản hợp đồng năm cột số nguyên |
| `row_count`, `key_count` | Sau khử trùng hợp lệ; hai số bằng nhau |
| `keys` | Mảng đầy đủ các cặp `[order_id, attempt]`, không ghi dấu `...` |
| `sum_captured`, `sum_refunded`, `sum_fee` | Tổng tiền đọc lại từ Parquet trước công bố |
| `committed_at`, `run_id` | Dấu vết lần công bố, không dùng làm khóa chống trùng |

Nếu tách tập khóa sang tệp ledger, manifest phải chỉ tới đúng phiên bản ledger và băm của nó. Người nhận phải truy xuất được **toàn bộ** tập khóa của từng lô, không chỉ số lượng hoặc băm tập khóa.

Bảng tóm tắt cho người vận hành:

| Lô logic | Tập khóa, viết gọn để đọc | Dòng / khóa | Đơn | Đơn đã thu | Thu | Hoàn | Phí | Thực nhận |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| A | `(1,1)` đến `(80,1)` | 80 | 80 | 80 | 8.000 | 200 | 80 | 7.720 |
| B | Đơn 81–90: lượt 1,2; đơn 91–100: lượt 1 | 30 | 20 | 6 | 600 | 0 | 30 | 570 |
| A + B | Hợp của hai tập, không chồng khóa | 110 | 100 | 86 | 8.600 | 200 | 110 | 8.290 |
| Giao lại B | Không tạo mục công bố thứ ba | 110 | 100 | 86 | 8.600 | 200 | 110 | 8.290 |

Không cộng số đơn đã thu giữa các lô một cách tổng quát: cùng đơn có thể có lượt ở nhiều lô. Với dữ liệu này, tập đơn của A và B rời nhau nên phép cộng tình cờ đúng. Báo cáo cuối phải đếm phân biệt từ dữ liệu công bố.

Các tổng chỉ phát hiện được một số sai lệch. Hai giá trị bị thay đổi có thể bù trừ nhau và giữ nguyên tổng; vì vậy bàn giao phải có đối soát từng khóa cùng cả ba khoản tiền.

## 6. Lệnh chạy được bàn giao như một giao diện rõ ràng

Người học triển khai `payments.py` và ghi hướng dẫn sử dụng tương ứng. Có thể chọn tên lệnh khác, nhưng phải nộp **lệnh thật đã kiểm tra**, mã thoát mong đợi, thư mục đầu ra và điều kiện chạy trước đó. Không đưa vào runbook một lệnh chưa có trong chương trình.

Các ví dụ dưới đây là đặc tả giao diện tham khảo. `--root` là thư mục trạng thái; mỗi nhánh dùng thư mục riêng để không ghi đè bằng chứng.

```powershell
# Trong thư mục submission; tạo và kích hoạt môi trường Python riêng.
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install pyarrow duckdb
python -m pip freeze > requirements.lock.txt

# make_source.py ghi ở thư mục hiện hành; sau đó đặt tệp vào input/.
python make_source.py
New-Item -ItemType Directory -Force input | Out-Null
Move-Item -LiteralPath 12-payments.csv -Destination input/12-payments.csv

# Lần chạy sạch trên thư mục baseline chưa tồn tại.
python payments.py init --source input/12-payments.csv --root baseline
python payments.py run --root baseline --stop-after-commit B

# Lệnh trên phải cố ý dừng khác 0: kiểm tra trước khi chạy tiếp.
python payments.py inspect --root baseline
python payments.py run --root baseline --resume
python payments.py replay --root baseline --page B
python payments.py verify --root baseline
python payments.py report --root baseline

# Dựng mới, không sao chép Parquet hoặc manifest từ baseline.
python payments.py init --source input/12-payments.csv --root rebuild
python payments.py run --root rebuild
python payments.py compare --left baseline --right rebuild

# Nhánh sự cố riêng; fault chỉ được dùng trên root thử nghiệm này.
python payments.py init --source input/12-payments.csv --root incident
python payments.py run --root incident
python payments.py fault-drop --root incident --order-id 81 --attempt 2
python payments.py verify --root incident
python payments.py repair --root incident --page B
python payments.py verify --root incident
python payments.py compare --left baseline --right incident
```

Quy định mã thoát gợi ý để người nhận không nhầm:

- `0`: thao tác hoàn tất, mọi kiểm tra được yêu cầu đều đạt.
- `2`: có dòng bị loại hoặc xung đột chất lượng; báo cáo chỉ rõ dòng nào và có/không công bố dữ liệu nào.
- `3`: sai lệch đối soát hoặc tệp công bố hỏng/thiếu.
- `10`: điểm dừng mô phỏng đã kích hoạt, không phải thành công toàn bộ.

Lệnh `init` phải từ chối tái khởi tạo thư mục đã có trạng thái, trừ khi có quy trình riêng do người vận hành chủ động lựa chọn. `--resume` không được xóa thư mục để tạo cảm giác chạy lại thành công. Cấu hình điểm dừng phải được tắt khi resume hoặc chỉ kích hoạt một lần.

Sau khi đã chốt môi trường, người nhận dựng lại bằng `python -m pip install -r requirements.lock.txt`. Ghi thêm phiên bản Python, hệ điều hành và kiến trúc máy; không khẳng định tệp `pip freeze` là bảo đảm tái lập trên mọi hệ điều hành.

### 6.1. Phép thử dòng sai độc lập

Tạo một tệp riêng, giữ nguyên đầu vào hợp lệ:

```csv
order_id,attempt,captured,refunded,fee
101,1,100,120,1
```

Giao diện kiểm tra có thể là:

```powershell
python payments.py ingest --root baseline --source invalid-payment.csv --page invalid-test
python payments.py report --root baseline
```

Kết quả bắt buộc: có lý do `refunded > captured`, không công bố dòng đó, số lượt hợp lệ vẫn 110 và thực nhận vẫn 8290. Không chấp nhận chỉ bắt lỗi đọc CSV: dòng này có kiểu số nguyên hợp lệ nhưng vi phạm điều kiện nghiệp vụ.

Kiểm thử thêm một cặp cùng khóa nhưng khác tiền trên bản thử riêng, ví dụ đưa lại `(81,2)` với `captured=99`. Kết quả phải là báo xung đột với giá trị gốc, không tự cập nhật và không làm thay đổi baseline.

## 7. Truy vấn đối soát và kế hoạch đọc

### 7.1. Chỉ đọc danh sách tệp được công bố

Chương trình phải mở manifest một lần cho mỗi báo cáo, tạo danh sách đường dẫn có hiệu lực và kiểm tra danh sách không rỗng. Ví dụ khi manifest chứa trực tiếp mảng `batches`:

```python
import json
from pathlib import Path
import duckdb

root = Path("baseline")
manifest = json.loads((root / "manifests/current.json").read_text(encoding="utf-8"))
files = [str(root / b["file_path"]) for b in manifest["batches"]]
if not files:
    raise RuntimeError("Chưa có tệp được công bố")
con = duckdb.connect()
con.read_parquet(files).create_view("published")
```

Quy ước `file_path` tương đối với `root` và chỉ được trỏ vào vùng dữ liệu của root. Không nhận đường dẫn tùy ý từ một tệp nguồn. Trong bài nộp, ghi lại mã phiên bản hoặc SHA-256 của manifest đã dùng cho truy vấn để báo cáo truy vết được đúng ảnh chụp.

### 7.2. Kiểm tra trùng trước khi tổng hợp

```sql
SELECT order_id, attempt, COUNT(*) AS n
FROM published
GROUP BY order_id, attempt
HAVING COUNT(*) <> 1;
```

Kỳ vọng không có dòng. Không dùng `COUNT(DISTINCT ...)` để che việc dữ liệu thực tế đang có hai bản của B.

```sql
SELECT
    COUNT(*) AS unique_attempts,
    COUNT(DISTINCT order_id) AS orders,
    COUNT(DISTINCT CASE WHEN captured > 0 THEN order_id END) AS captured_orders,
    SUM(captured) AS captured,
    SUM(refunded) AS refunded,
    SUM(fee) AS fee,
    SUM(captured - refunded - fee) AS net_received
FROM published;
```

Với bộ dữ liệu nhỏ, số nguyên 64 bit đủ lưu từng giá trị và từng tổng. Khi mở rộng dữ liệu thực tế, phải kiểm tra miền giá trị, kiểu tích lũy và nguy cơ tràn số; không chuyển tiền sang số thực để thuận tiện.

Tính cùng bảy chỉ tiêu bằng Python từ các dòng hợp lệ duy nhất của nguồn rồi so với DuckDB. Cả hai phải độc lập ở bước đọc: không lấy kết quả DuckDB để điền vào biến “kỳ vọng Python”.

### 7.3. Xem kế hoạch thay vì đoán

```sql
EXPLAIN
SELECT order_id
FROM published
WHERE captured > 0;
```

Lưu bản kế hoạch thực tế và giải thích:

- Truy vấn chỉ trả `order_id`, nhưng `captured` vẫn cần cho điều kiện lọc.
- Bộ đọc có thể đẩy phép chiếu cột và điều kiện xuống bước quét Parquet. Kiểm tra phần chiếu và bộ lọc trong kế hoạch; không yêu cầu chuỗi văn bản kế hoạch giống nhau giữa mọi phiên bản DuckDB.
- `refunded` và `fee` không cần cho truy vấn này. Điều đó không có nghĩa bộ đọc không đụng tới metadata tệp.
- Đẩy điều kiện xuống không bảo đảm bỏ qua được row group: điều đó phụ thuộc thống kê và cách phân bố dữ liệu. Bộ mẫu rất nhỏ không đủ để kết luận về hiệu năng trên hàng tỷ dòng.

Truy vấn này không có `DISTINCT`, nên trả 86 lượt có thu trong bộ mẫu. Con số bằng 86 đơn đã thu chỉ vì mỗi đơn thành công ở đây có đúng một lượt `captured > 0`. Không tổng quát hóa điều này cho mọi nguồn thanh toán.

## 8. Dựng lại toàn bộ và so sánh hai chiều

Dựng `rebuild/` từ cùng bản chụp CSV đã xác nhận, không đọc dữ liệu từ `baseline/data/`. Kiểm tra hash nguồn hai nhánh giống nhau, sau đó so sánh dữ liệu, không so byte Parquet để quyết định tương đương nghiệp vụ.

Sau khi mở hai danh sách manifest thành view `left_rows` và `right_rows`, kiểm tra tính duy nhất của khóa trên **cả hai**. Nếu cả hai đạt, dùng:

```sql
-- Có ở baseline nhưng thiếu hoặc khác tiền ở rebuild.
SELECT order_id, attempt, captured, refunded, fee FROM left_rows
EXCEPT
SELECT order_id, attempt, captured, refunded, fee FROM right_rows;

-- Có ở rebuild nhưng thiếu hoặc khác tiền ở baseline.
SELECT order_id, attempt, captured, refunded, fee FROM right_rows
EXCEPT
SELECT order_id, attempt, captured, refunded, fee FROM left_rows;
```

Hai kết quả đều phải rỗng. `EXCEPT` xử lý theo tập và có thể che bản sao giống hệt nhau, nên bước kiểm tra trùng trước đó là bắt buộc. Có thể thay bằng `EXCEPT ALL` để bổ sung kiểm tra số lần xuất hiện, nhưng vẫn cần báo riêng vi phạm khóa.

Nếu một khóa có tiền khác nhau, hai phép trừ sẽ trả hai dòng tương ứng. Báo cáo cuối nên ghép theo khóa và chỉ rõ cột nào khác, không chỉ ghi “tổng tiền không khớp”. Bằng nhau về bảy tổng là điều kiện cần trong bài, chưa đủ thay cho đối soát năm cột ở hai chiều.

## 9. Diễn tập mất lượt thứ hai của đơn 81

### 9.1. Tạo sự cố mà không phá bằng chứng gốc

Thực hiện trên `incident/`, không sửa `baseline/` hoặc bảng kỳ vọng. Trong nhánh thử, tạo một phiên bản tệp B thiếu `(81,2)` và chuyển danh sách tệp của nhánh thử sang bản lỗi. Giữ nguyên ledger kỳ vọng được tạo từ nguồn đúng. Tên lệnh `fault-drop` phải làm rõ đây là chức năng thử nghiệm, không phải công cụ xóa dữ liệu sản xuất.

Có hai lớp phát hiện:

1. Nếu tệp bị thay tại cùng đường dẫn mà manifest cũ không đổi, hash tệp và số kiểm soát thực tế phải lệch manifest.
2. Nếu nhánh thử đã công bố một phiên bản B lỗi với hash và số kiểm soát tự nhất quán, đối soát với **nguồn kỳ vọng độc lập** vẫn phải phát hiện khóa bị mất.

Bài nộp cần ghi rõ đã dùng cách nào. Không gọi một nhánh “đúng” chỉ vì đã cập nhật cả tệp lẫn bảng thực tế cho cùng một lỗi.

### 9.2. Điều tra bằng bảng kiểm soát

Ví dụ bảng kỳ vọng được nạp thành `expected_rows`, có cùng năm cột:

```sql
SELECT e.*
FROM expected_rows e
LEFT JOIN published p
  ON e.order_id = p.order_id AND e.attempt = p.attempt
WHERE p.order_id IS NULL;
```

Kết quả cần tìm là:

```text
order_id=81, attempt=2, captured=100, refunded=0, fee=1
```

Kiểm tra ngược lại để phát hiện dòng thừa, rồi so ba khoản tiền trên các khóa có ở cả hai phía. Không dừng ở việc biết thiếu một dòng.

Báo cáo sai lệch cần có ít nhất:

| Phạm vi | Kỳ vọng | Thực tế lỗi | Sai lệch thực tế − kỳ vọng |
|---|---:|---:|---:|
| B: số lượt | 30 | 29 | -1 |
| B: thu | 600 | 500 | -100 |
| B: hoàn | 0 | 0 | 0 |
| B: phí | 30 | 29 | -1 |
| B: thực nhận | 570 | 471 | -99 |
| Toàn bộ: số lượt | 110 | 109 | -1 |
| Toàn bộ: số đơn | 100 | 100 | 0 |
| Toàn bộ: đơn đã thu | 86 | 85 | -1 |
| Toàn bộ: thực nhận | 8.290 | 8.191 | -99 |

Số đơn vẫn là 100 vì `(81,1)` còn tồn tại dù chưa thu. Đơn 81 không còn lượt có `captured > 0`, nên số đơn đã thu giảm một. Mất lượt `(81,2)` làm mất 100 tiền thu **và** 1 tiền phí: thực nhận giảm 99, không phải 100.

### 9.3. Sửa và công bố lại an toàn

- Xác định B bằng ledger kỳ vọng; lấy lại B từ bản chụp nguồn đúng.
- Dựng tệp sửa trong staging, kiểm tra đủ 30 khóa và ba tổng `600, 0, 30`.
- Công bố một ảnh chụp manifest mới **thay thế** mục B lỗi bằng B đúng. Không để B lỗi và B sửa cùng có hiệu lực.
- Không thay đổi phần A và không ghi lại con trỏ để che sự cố.
- Kiểm tra manifest mới có đúng A và B, khóa duy nhất, đối soát hai chiều rỗng, kết quả trở lại 110 lượt, 100 đơn, 86 đơn đã thu, thực nhận 8290.
- Phát lại B thêm lần nữa sau sửa; kết quả vẫn giữ nguyên. Lưu manifest trước/sau sửa và nhật ký lý do thay thế.

Nếu chính B đã bị sửa tại chỗ và hash không còn đúng, đường chạy bình thường phải báo lỗi thay vì chỉ thấy `batch_id` quen thuộc rồi bỏ qua. Khôi phục là một thao tác rõ ràng, không phải tác dụng phụ của cơ chế bỏ qua lô trùng.

## 10. Đo thời gian và dung lượng có thể giải thích được

Dùng đồng hồ đơn điệu như `time.perf_counter()` để đo từng bước. Ghi rõ lần chạy lạnh/ấm và số lần lặp nếu so sánh hiệu năng. Không tự đặt số đo để khớp một kết luận mong muốn.

```python
from time import perf_counter
from pathlib import Path

start = perf_counter()
# Thực hiện đúng truy vấn hoặc bước xử lý cần đo tại đây.
elapsed_ms = (perf_counter() - start) * 1000
published_file_bytes = sum(Path(p).stat().st_size for p in files)
```

`published_file_bytes` là tổng kích thước tệp có hiệu lực, **không phải số byte đĩa vật lý thực sự đọc**. Với truy vấn chọn cột, engine có thể chỉ đọc một phần tệp hoặc dùng bộ nhớ đệm.

Báo cáo ít nhất ba số khác nhau:

- `source_csv_bytes`: kích thước tệp CSV nguồn của lần chạy.
- `published_parquet_bytes`: tổng kích thước các Parquet được manifest chọn, không tính tệp mồ côi.
- `query_bytes_read`: lấy từ hồ sơ truy vấn nếu phiên bản DuckDB đang dùng cung cấp chỉ số phù hợp. Lưu hồ sơ gốc và nêu tên chỉ số. Nếu không có, ghi “không đo được”, không dùng kích thước tệp để giả làm số byte thực đọc.

Có thể thu hồ sơ cho một truy vấn riêng bằng các lệnh sau trên kết nối DuckDB đang có view `published`:

```sql
PRAGMA enable_profiling = 'json';
PRAGMA profiling_output = 'reports/order-scan-profile.json';
SELECT order_id FROM published WHERE captured > 0;
PRAGMA disable_profiling;
```

Tạo thư mục `reports/` trước, tiêu thụ hết kết quả truy vấn và kiểm tra hồ sơ đã được ghi. Các trường đo phụ thuộc phiên bản và bộ nhớ đệm; lưu phiên bản thực tế thay vì hứa một trường luôn bằng số byte đĩa đã đọc.

Mẫu nhật ký bàn giao, điền bằng số **đã đo**, không phải số ước lượng:

| Run ID | Kịch bản | Thời gian xử lý ms | Thời gian truy vấn ms | CSV byte | Parquet byte có hiệu lực | Byte đọc truy vấn / trạng thái đo | Kết quả |
|---|---|---:|---:|---:|---:|---|---|
| `<run-id>` | Sau A | `<đo>` | `<đo>` | `<đo>` | `<đo>` | `<đo hoặc không có>` | 80 lượt, thực nhận 7720 |
| `<run-id>` | B đã commit, chưa lưu cursor | `<đo>` | `<đo>` | `<đo>` | `<đo>` | `<đo hoặc không có>` | Manifest có 110 lượt |
| `<run-id>` | Resume và phát lại B | `<đo>` | `<đo>` | `<đo>` | `<đo>` | `<đo hoặc không có>` | Không thêm tệp có hiệu lực |
| `<run-id>` | Nhánh sự cố | `<đo>` | `<đo>` | `<đo>` | `<đo>` | `<đo hoặc không có>` | Phát hiện thiếu `(81,2)` |
| `<run-id>` | Sau sửa | `<đo>` | `<đo>` | `<đo>` | `<đo>` | `<đo hoặc không có>` | Đối soát hai chiều rỗng |

Dung lượng của bộ dữ liệu nhỏ có thể tăng sau chuyển sang Parquet vì metadata. Mục tiêu ở đây là bàn giao cách đo và tính đúng, không ép Parquet phải nhỏ hơn CSV trong mọi trường hợp.

## 11. Checklist nghiệm thu cho người nhận

Người nhận nên chạy lại từ một thư mục sạch bằng hướng dẫn đã nộp, thay vì chỉ xem ảnh chụp kết quả của người viết.

- [ ] Có mã nguồn, hướng dẫn môi trường, phiên bản và tệp phụ thuộc đã chốt.
- [ ] Có nguồn 110 dòng dữ liệu, hash nguồn, quy tắc chia A/B và định nghĩa khóa.
- [ ] Có sơ đồ cả luồng hợp lệ, luồng loại lỗi, manifest và con trỏ.
- [ ] Có tập khóa đầy đủ và tổng tiền cho từng lô; dữ liệu kỳ vọng độc lập với tệp thực tế.
- [ ] Sau A: 80 lượt, 80 đơn đã thu, thực nhận 7720.
- [ ] Sau A+B: 110 lượt, 100 đơn, 86 đơn đã thu, thực nhận 8290.
- [ ] Dừng đúng sau công bố B trước con trỏ; resume giao lại B mà không cộng lại.
- [ ] DuckDB chỉ đọc tệp được công bố; kiểm tra khóa duy nhất đạt trước tổng hợp.
- [ ] Python và DuckDB khớp chỉ tiêu; có kế hoạch truy vấn `order_id` với `captured > 0` và giải thích đúng giới hạn.
- [ ] Nhánh rebuild được dựng từ nguồn, hai phép so sánh năm cột đều rỗng.
- [ ] Dòng `101,1,100,120,1` bị loại đúng lý do, báo cáo hợp lệ không đổi.
- [ ] Khóa trùng khác tiền bị báo xung đột, không được cập nhật âm thầm.
- [ ] Sự cố thiếu `(81,2)` cho ra 109 lượt, 85 đơn đã thu, thực nhận 8191, vẫn 100 đơn.
- [ ] Sau sửa, B đúng thay B lỗi trong manifest; đối soát trở lại rỗng và phát lại vẫn an toàn.
- [ ] Có báo cáo sai lệch, log từng lần chạy, thời gian và dung lượng với tên phép đo rõ ràng.

## 12. Tự đối chiếu

**Vì sao không dùng con trỏ làm căn cứ chống trùng?** Con trỏ có thể chưa được lưu khi dữ liệu đã công bố. Chạy lại từ con trỏ cũ phải nhận ra lô đã commit bằng manifest và xác minh tính toàn vẹn của nó.

**Vì sao không quét toàn bộ thư mục Parquet?** Tệp chưa commit, tệp mồ côi và phiên bản B lỗi có thể vẫn còn trên đĩa. Tập tệp của ảnh chụp manifest mới xác định dữ liệu có hiệu lực.

**Vì sao cần cả tổng tiền và tập khóa?** Tổng giúp khoanh vùng sai lệch nhanh; tập khóa và giá trị từng dòng mới chỉ ra lượt bị mất hoặc tiền bị thay đổi. Một bảng tổng tự nhất quán không chứng minh nguồn đã được nạp đầy đủ.

**Bàn giao hoàn tất khi nào?** Khi người nhận tự chạy được kịch bản sạch, sự cố và phục hồi bằng hồ sơ đã nộp, rồi thu được các điều kiện nghiệm thu. Một lần chạy thành công hoặc một ảnh chụp số 8290 chưa đủ.

