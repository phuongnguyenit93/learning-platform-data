# Trình bày hồ sơ Data Engineer bằng số liệu chi phí, độ trễ và kết quả phục hồi có thể tái hiện

Một hồ sơ Data Engineer có sức thuyết phục không chỉ ghi “biết Spark, dbt, lakehouse”. Nó cho người đọc thấy một vấn đề dữ liệu, quyết định thiết kế, kết quả đo và cách kiểm tra lại kết quả đó. Nếu bạn nói luồng xử lý chịu được phát lại, người xem phải có thể tạo sự cố, chạy lại và xác nhận báo cáo không đổi.

Bài thực hành tổng hợp này dùng tình huống **từ CSV đến Parquet và đối soát tiền thực nhận**. Phạm vi đủ nhỏ để chạy trên máy cá nhân với Python, PyArrow và DuckDB, nhưng vẫn thể hiện các năng lực cốt lõi của Data Engineering: hợp đồng dữ liệu, thu thập theo lô, công bố dữ liệu an toàn, kiểm tra chất lượng, truy vết, phục hồi và đo hiệu quả vận hành. Không cần thêm Spark hay một bộ điều phối chỉ để làm danh sách công nghệ dài hơn.

## 1. Đầu ra cần chứng minh

Sau bài này, bạn cần có khả năng:

- Biến yêu cầu kinh doanh thành các bất biến có thể kiểm thử.
- Tách kết quả tính đúng khỏi các số liệu hiệu năng phải đo trên môi trường thật.
- Trình bày chi phí, thời gian xử lý, lượng dữ liệu và phục hồi với phạm vi đo rõ ràng.
- Tổ chức mã nguồn và bằng chứng để người khác dựng lại kết quả từ một đầu vào xác định.
- Viết một trang giới thiệu dự án cùng một bản mô tả ngắn cho hồ sơ ứng tuyển, không thổi phồng quy mô hay kết quả.

Ba tầng bằng chứng nên đi cùng nhau:

| Tầng | Câu hỏi của người đánh giá | Bằng chứng nên có |
|---|---|---|
| Nghiệp vụ | Báo cáo tiền có đúng không? | Công thức, truy vấn, đối soát từng khóa và ba khoản tiền |
| Hệ thống | Phát lại hoặc dừng giữa chừng thì sao? | Điểm chèn lỗi, nhật ký, danh sách tệp được công bố, kiểm thử chạy lại |
| Hiệu quả | Kết quả mất bao lâu và tốn gì? | Phạm vi đo, môi trường, số lần chạy, số byte, mô hình chi phí và giới hạn |

**Không dùng một tầng để thay thế tầng khác.** Truy vấn chạy nhanh nhưng cộng trùng tiền vẫn sai. Tổng tiền khớp cũng chưa chứng minh không thiếu và thừa những dòng bù trừ nhau.

## 2. Đề thực hành: xây một hồ sơ có thể kiểm toán

### 2.1. Hợp đồng dữ liệu

Đầu vào là lịch sử thử thanh toán, không phải bảng “mỗi đơn một dòng”.

| Cột | Ý nghĩa | Điều kiện |
|---|---|---|
| `order_id` | Mã đơn | Số nguyên dương |
| `attempt` | Lần thử trong đơn | Số nguyên dương |
| `captured` | Số tiền đã thu của lượt | Số nguyên không âm |
| `refunded` | Số tiền hoàn của lượt | Số nguyên không âm, không vượt `captured` |
| `fee` | Phí của lượt | Số nguyên không âm |

Tất cả khoản tiền dùng **cùng một đơn vị số nguyên**. Không tự gắn đơn vị đồng, đô la hay chuyển sang số thực. Có thể có phí khi không thu được tiền, nên thực nhận của một lượt có thể âm. Không tự thêm quy tắc `fee <= captured`.

Khóa nghiệp vụ là `(order_id, attempt)`:

- Cùng khóa và cùng ba khoản tiền: bản phát lại, không cộng thêm.
- Cùng khóa nhưng khác một khoản tiền: xung đột phải được báo để đối soát.
- Khác lần thử của cùng đơn: hai sự kiện hợp lệ, không được loại chỉ vì cùng `order_id`.

Các chỉ tiêu nghiệp vụ:

```text
Thực nhận = SUM(captured) - SUM(refunded) - SUM(fee)
Đơn = COUNT(DISTINCT order_id)
Đơn đã thu = số order_id có ít nhất một lượt captured > 0
```

Đơn đã hoàn tiền vẫn thuộc “đơn đã thu” theo định nghĩa của bài. Đây không phải số đơn còn doanh thu dương và cũng không phải số lượt thanh toán thành công.

### 2.2. Dữ liệu và API giả

Dùng `12-payments.csv` trong kho học liệu tại `temp-module/data-analyst-checks/data/12-payments.csv`. Để người xem hồ sơ không phụ thuộc kho nội bộ, gói nộp cần có bản dữ liệu mẫu được phép chia sẻ hoặc một bộ sinh tái tạo chính xác.

Bộ sinh sau tạo đúng dữ liệu tình huống theo đúng thứ tự chia trang. Lưu thành `make_fixture.py`, chạy trong thư mục thử nghiệm mới:

```python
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
assert len({row[:2] for row in rows}) == 110
path = Path("12-payments.csv")
if path.exists():
    raise SystemExit("Không ghi đè đầu vào đã tồn tại.")
with path.open("w", newline="", encoding="utf-8") as file:
    writer = csv.writer(file, lineterminator="\n")
    writer.writerow(("order_id", "attempt", "captured", "refunded", "fee"))
    writer.writerows(rows)
```

API giả trả lần lượt:

1. Trang A: 80 dòng dữ liệu đầu.
2. Trang B: 30 dòng còn lại.
3. Trang B lần nữa, không thay đổi dữ liệu.

Không tính tiêu đề CSV vào số dòng. Thứ tự tệp chỉ phục vụ chia trang, không phải quy tắc chọn “lượt mới nhất”. Bài này phải giữ cả lượt thất bại lẫn lượt thành công.

### 2.3. Nhiệm vụ trước khi xem đáp án

Xây một chương trình có khả năng:

1. Kiểm tra hợp đồng, phát hiện dòng sai và xung đột khóa.
2. Ghi mỗi phần dữ liệu hợp lệ mới thành Parquet có schema rõ ràng.
3. Công bố danh sách tệp đọc được, kèm mã lô, số dòng, tập khóa, tổng từng cột tiền và thông tin truy vết.
4. Mô phỏng dừng **sau khi công bố B nhưng trước khi lưu con trỏ**; khi chạy lại, API tiếp tục đưa B.
5. So sánh kết quả tính bằng Python với truy vấn DuckDB chỉ đọc tệp đã công bố.
6. Dựng lại toàn bộ vào thư mục thử khác và so dữ liệu ở hai chiều.
7. Thử riêng `101,1,100,120,1`, nêu lý do loại và chứng minh đầu ra hợp lệ không đổi.
8. Diễn tập thiếu `(81, 2)`, phát hiện từ bảng kiểm soát, sửa rồi đối chiếu lại.

Không sửa dữ liệu đầu vào chuẩn để tạo sự cố. Mỗi thí nghiệm có thư mục riêng và ghi rõ lần chạy nào tạo ra kết quả nào.

## 3. Thiết kế hệ thống để câu chuyện hồ sơ có bằng chứng

### 3.1. Luồng từ nguồn tới báo cáo

```mermaid
flowchart LR
    S["CSV cố định + mã băm"] --> A["API giả: A, B, B"]
    A --> V["Kiểm tra hợp đồng và khóa"]
    V --> Q["Cách ly dòng sai / báo xung đột"]
    V --> P["Parquet tạm của dữ liệu mới"]
    P --> C["Công bố manifest nguyên tử"]
    C --> K["Lưu con trỏ API"]
    C --> D["DuckDB đọc danh sách tệp công bố"]
    D --> R["Báo cáo đối soát và số liệu đo"]
    C --> T["Bảng kiểm soát khóa và tổng tiền"]
    T --> R
```

Trong sơ đồ, manifest là **danh sách dữ liệu đã được chấp nhận để đọc**, không chỉ là một tệp mô tả cho đẹp. Tệp Parquet có trên đĩa nhưng không nằm trong manifest chưa thuộc đầu ra chính thức.

Ở quy mô lớn hơn, các bước này có thể chạy dưới một công cụ điều phối; mô hình tổng hợp có thể đưa vào dbt và kiểm thử chất lượng; Spark có thể xử lý phần biến đổi khi dữ liệu thực sự cần phân tán. Tuy nhiên, hồ sơ phải phân biệt rõ phần đã triển khai, phần mới đề xuất và phần chưa đo.

### 3.2. Quy tắc công bố và phát lại

Giới hạn hợp lý cho dự án này là **một tiến trình ghi, một máy và hệ thống tệp cục bộ**. Nêu giới hạn đó trong hồ sơ. Không suy rộng thao tác đổi tên tệp cục bộ thành một giao dịch an toàn trên mọi object storage.

Giao thức tối thiểu:

```text
Đọc một trang
  → kiểm tra kiểu, miền giá trị và các khóa trong trang
  → đối chiếu khóa với dữ liệu đã công bố
  → nếu có xung đột: ghi báo cáo lỗi, không công bố phần mới của trang
  → bỏ bản sao giống hệt; lấy các khóa mới
  → ghi Parquet vào tên tạm; kiểm tra số dòng và schema
  → đổi sang tên tệp bất biến
  → tạo manifest mới gồm manifest cũ + lô mới
  → thay manifest hiện hành bằng thao tác nguyên tử
  → sau cùng mới lưu con trỏ
```

Điểm cam kết là lúc manifest được công bố thành công. Nếu dừng sau điểm đó nhưng con trỏ chưa cập nhật, lần đọc lại B phải nhận ra các khóa đã có với đúng giá trị và không thêm tệp công bố mới.

Nếu dừng trước khi công bố manifest, có thể còn tệp mồ côi. Truy vấn không đọc chúng. Lần chạy sau có thể xác minh để tái sử dụng hoặc dọn chúng trong một bước riêng, nhưng không được tự động quét mọi `*.parquet` rồi coi tất cả là dữ liệu hợp lệ.

Mã lô nên dựa trên định danh nguồn và nội dung chuẩn hóa, không dựa riêng vào thời gian chạy. Chẳng hạn, sắp theo khóa và băm biểu diễn chuẩn của toàn bộ trang hợp lệ. Dù dùng mã lô ổn định, vẫn cần kiểm tra xung đột khóa trên các lô khác nhau; “mã trang khác” không có nghĩa dữ liệu không chồng lặp.

**Điều đã chứng minh:** tác động của phát lại lên đầu ra là bất biến trong phạm vi giao thức trên. Không gọi đó là bảo đảm “exactly-once toàn hệ thống” khi chưa xử lý nhiều tiến trình ghi, lỗi lưu trữ và giao dịch với các đích khác.

### 3.3. Manifest cần lưu gì?

Ví dụ cấu trúc một mục; dấu `<...>` là chỗ phải điền bằng giá trị thật, không phải kết quả đã đo:

```json
{
  "source_page": "B",
  "batch_id": "<content-derived-id>",
  "file": "data/<batch_id>.parquet",
  "row_count": 30,
  "keys": [[81, 1], [81, 2]],
  "keys_complete": false,
  "sums": {"captured": 600, "refunded": 0, "fee": 30},
  "source_sha256": "<sha256-of-input-file>",
  "file_sha256": "<sha256-of-parquet-file>",
  "schema_version": 1,
  "code_revision": "<commit-id>"
}
```

Đây chỉ là trích đoạn minh họa: `keys_complete: false` cảnh báo hai khóa hiển thị không phải toàn bộ 30 khóa. **Manifest sử dụng để kiểm soát trong bài phải chứa đầy đủ tập khóa**, hoặc tham chiếu đến một bảng kiểm soát đầy đủ kèm mã băm. Không dùng trích đoạn trên làm manifest thật.

Giữ một bản bảng kiểm soát kỳ vọng từ nguồn đã kiểm tra, tách khỏi dữ liệu đích bị thử lỗi. Nếu xóa `(81, 2)` khỏi đích rồi tạo lại “kỳ vọng” từ chính đích đó, phép đối soát sẽ mất khả năng phát hiện lỗi.

## 4. Gói tái hiện: người khác phải chạy được mà không hỏi bạn

Một cấu trúc đủ dùng:

```text
payment-portfolio/
  README.md
  make_fixture.py
  pipeline.py
  requirements.lock.txt
  tests/
  evidence/
    environment.txt
    commands.txt
    source.sha256
    run-log.jsonl
    reconciliation.json
    recovery.json
    query-plan.txt
    measurements.csv
  runs/
    replay/
    rebuild/
    missing-attempt/
    invalid-row/
```

Đây là cấu trúc gợi ý cho **sản phẩm người học cần triển khai**, không phải cam kết rằng các tệp đó đã được cung cấp sẵn. Chương trình của bạn có thể có tên khác; lệnh trong README phải khớp chính xác tên và tham số thật.

Mỗi lần chạy nên ghi:

- Mã phiên chạy và thư mục đầu ra.
- Mã băm đầu vào; cách chuẩn hóa dữ liệu nếu có.
- Phiên bản Python, DuckDB, PyArrow, hệ điều hành, CPU, RAM, số luồng và loại ổ lưu trữ.
- Mã phiên bản mã nguồn, trạng thái thay đổi chưa commit nếu có.
- Điểm bắt đầu/kết thúc, phạm vi đồng hồ đo và trạng thái thành công/thất bại.
- Danh sách tệp thực sự được đọc, số dòng và báo cáo sai lệch.

Ví dụ chuẩn bị môi trường bằng PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install pyarrow duckdb
python -m pip freeze > requirements.lock.txt
python --version
python make_fixture.py
Get-FileHash -Algorithm SHA256 .\12-payments.csv
```

Lần đầu cài xong phải lưu phiên bản đã kiểm tra. Máy khác dùng `python -m pip install -r requirements.lock.txt`, không chỉ cài “bản mới nhất”. Không đưa đường dẫn cá nhân, token, thông tin khách hàng hay dữ liệu thanh toán thật vào hồ sơ công khai.

README cần có nguyên văn các lệnh mà bạn đã chạy cho:

1. Tạo đầu vào và kiểm tra mã băm.
2. Chạy A rồi B với điểm dừng đã định.
3. Khởi động lại, nhận B và ghi nhận việc bỏ bản phát lại.
4. Dựng lại vào thư mục khác.
5. Thử dòng sai, xung đột khóa và sự cố mất lượt.
6. Chạy đối soát, xuất kế hoạch truy vấn, xuất số liệu đo.

Nếu hỗ trợ cờ chèn lỗi như `--crash-after-publish B`, ghi rõ lần đầu thoát khác 0 là kết quả mong đợi, không phải bước hướng dẫn bị hỏng. Bộ kiểm thử tổng phải xác nhận đúng điểm lỗi, rồi xác nhận lần chạy lại hoàn thành.

## 5. Kiểm chứng tính đúng trước khi đo nhanh chậm

### 5.1. Tính độc lập bằng Python

Sau khi đã kiểm tra hợp đồng, có thể giữ bảng khóa trong bộ nhớ cho dữ liệu nhỏ này:

```python
def accept_rows(rows, known):
    # Không thay đổi known nếu trang có một xung đột.
    staged = {}
    for row in rows:
        order_id, attempt, captured, refunded, fee = row
        key = (order_id, attempt)
        money = (captured, refunded, fee)
        previous = staged.get(key, known.get(key))
        if previous is not None and previous != money:
            raise ValueError(f"CONFLICT: {key}: {previous} != {money}")
        if key not in known:
            staged[key] = money
    known.update(staged)
    return staged

def summarize(known):
    captured = sum(value[0] for value in known.values())
    refunded = sum(value[1] for value in known.values())
    fee = sum(value[2] for value in known.values())
    return {
        "attempts": len(known),
        "orders": len({key[0] for key in known}),
        "captured_orders": len({
            key[0] for key, value in known.items() if value[0] > 0
        }),
        "captured": captured,
        "refunded": refunded,
        "fee": fee,
        "net": captured - refunded - fee,
    }
```

Đây là logic khóa và tổng hợp, không thay thế phần kiểm tra kiểu hay giao thức công bố. Với luồng thật, chỉ cập nhật trạng thái đã cam kết sau khi công bố thành công; khi khởi động lại, dựng trạng thái từ manifest đã cam kết.

Đừng dùng `int(1.5)` để “kiểm tra số nguyên”, vì nó âm thầm làm mất phần thập phân. Khi đọc CSV, yêu cầu từng trường biểu diễn số nguyên hợp lệ rồi kiểm tra miền giá trị, số cột và giá trị thiếu. Khi ghi Parquet, dùng schema năm cột số nguyên nhất quán; có thể dùng `int64` cho bộ dữ liệu này.

### 5.2. DuckDB chỉ đọc tệp đã công bố

Trước hết, lấy đường dẫn tệp từ manifest đã xác minh và kiểm tra chúng nằm trong thư mục chạy. Không nối chuỗi SQL từ dữ liệu nguồn và không dùng wildcard bao gồm tệp tạm.

Ví dụ phần đọc và tổng hợp:

```python
from pathlib import Path
import duckdb

# published_files được nạp từ manifest đã cam kết.
# Ví dụ: [Path("runs/replay/data/A.parquet"), ...]
files = [str(Path(path)) for path in published_files]
if not files:
    raise ValueError("Không có tệp công bố.")
con = duckdb.connect()
con.read_parquet(files).create_view("payments")

result = con.execute("""
    SELECT
        COUNT(*) AS attempts,
        COUNT(DISTINCT order_id) AS orders,
        COUNT(DISTINCT CASE WHEN captured > 0 THEN order_id END)
            AS captured_orders,
        SUM(captured) AS captured,
        SUM(refunded) AS refunded,
        SUM(fee) AS fee,
        SUM(captured - refunded - fee) AS net
    FROM payments
""").fetchone()
print(result)
```

Đặt phép tổng hợp sau các kiểm tra về khóa, không dùng `SELECT DISTINCT` để che một lỗi nạp trùng. Ít nhất cần kiểm tra:

```sql
SELECT order_id, attempt, COUNT(*) AS n
FROM payments
GROUP BY order_id, attempt
HAVING COUNT(*) <> 1;
```

Kết quả phải rỗng. Nếu truy vấn có dòng, báo cáo nghiệp vụ chưa được chấp nhận dù một vài tổng tình cờ khớp.

### 5.3. Đối soát hai chiều, không chỉ so tổng

Nạp đầu ra replay thành `replay_payments`, đầu ra dựng lại thành `rebuild_payments`. Sau khi kiểm tra không có khóa trùng ở cả hai phía, so cả năm cột:

```sql
SELECT 'replay_only_or_changed' AS difference, *
FROM (
    SELECT order_id, attempt, captured, refunded, fee
    FROM replay_payments
    EXCEPT
    SELECT order_id, attempt, captured, refunded, fee
    FROM rebuild_payments
)
UNION ALL
SELECT 'rebuild_only_or_changed' AS difference, *
FROM (
    SELECT order_id, attempt, captured, refunded, fee
    FROM rebuild_payments
    EXCEPT
    SELECT order_id, attempt, captured, refunded, fee
    FROM replay_payments
);
```

Kết quả kỳ vọng là rỗng. Một khóa có giá trị tiền thay đổi sẽ xuất hiện ở cả hai chiều. Vì `EXCEPT` loại trùng theo tập, kiểm tra số lần xuất hiện của khóa là điều kiện bắt buộc trước phép so này.

Bản dựng lại cũng phải được đối chiếu với bảng kiểm soát nguồn. Hai lần chạy có thể cùng mắc một lỗi nên chỉ so chúng với nhau chưa đủ.

## 6. Đo thời gian, dữ liệu đọc và chi phí mà không đánh tráo khái niệm

### 6.1. Chốt định nghĩa trước khi chạy

| Chỉ số | Định nghĩa dùng trong dự án | Không được gọi nhầm thành |
|---|---|---|
| Thời gian xử lý lô | Từ lúc bắt đầu đọc trang tới lúc công bố manifest | Độ trễ dữ liệu từ hệ thống thanh toán thật |
| Thời gian truy vấn | Thời gian thực thi và lấy hết kết quả truy vấn | Toàn bộ thời gian nhập, biến đổi và ghi dữ liệu |
| Thời gian dựng lại | Từ đầu vào cố định tới đầu ra được đối soát thành công | Thời gian chỉ tạo tệp Parquet |
| Thời gian phục hồi thực nghiệm | Từ mốc sự cố đã ghi đến mốc đầu ra được khôi phục và kiểm tra | Cam kết RTO sản xuất |
| Tổng kích thước tệp đầu vào truy vấn | Tổng byte của các tệp được chọn từ manifest | Số byte vật lý thực đọc từ ổ đĩa |
| Byte đọc theo bộ máy truy vấn | Chỉ số đọc do profiler cung cấp, kèm phạm vi và phiên bản | Byte mạng hoặc I/O vật lý hệ điều hành |
| Chi phí ước tính | Tài nguyên đo được nhân đơn giá có nguồn và ngày | Hóa đơn thanh toán thực tế |

Bộ dữ liệu không có thời điểm phát sinh thanh toán. Vì thế **không thể tính độ trễ nguồn đến báo cáo thực tế**. Bạn có thể đo thời gian từ lúc API giả trả trang tới lúc trang xuất hiện trong truy vấn, nhưng phải dùng đúng tên đó.

### 6.2. Đo bằng đồng hồ đơn điệu

```python
from time import perf_counter_ns
from pathlib import Path

started = perf_counter_ns()
rows = con.execute("""
    SELECT order_id FROM payments WHERE captured > 0
""").fetchall()
query_ms = (perf_counter_ns() - started) / 1_000_000

selected_file_bytes = sum(Path(path).stat().st_size for path in files)
print({
    "query_ms": query_ms,
    "result_rows": len(rows),
    "selected_file_bytes": selected_file_bytes,
})
```

Lấy hết kết quả trong khoảng đo để không chỉ đo thời gian gửi truy vấn. Ghi rõ việc kết nối, tạo view, kiểm tra manifest và khởi động Python có nằm trong phạm vi đo không.

Tổng `stat().st_size` ở trên **chỉ đo kích thước các tệp được chọn**. Khi nộp “dung lượng đã đọc”, cần thêm profiler của DuckDB hoặc công cụ quan sát I/O phù hợp và lưu đầu ra thô. Nếu chưa có phép đo đó, ghi “chưa đo byte đọc thực tế”, không điền kích thước tệp vào cột mang tên I/O thực đọc.

Không cộng byte profiler của nhiều lần truy vấn rồi so với kích thước duy nhất của CSV mà không giải thích số lần chạy. Nếu dữ liệu đã vào cache, truy vấn có thể ít hoặc không tạo I/O vật lý mới dù vẫn phải xử lý dữ liệu.

### 6.3. Xem kế hoạch truy vấn

Lưu kế hoạch của đúng truy vấn sau:

```python
plan_rows = con.execute("""
    EXPLAIN ANALYZE
    SELECT order_id
    FROM payments
    WHERE captured > 0
""").fetchall()
Path("evidence/query-plan.txt").write_text(
    "\n".join(str(row) for row in plan_rows),
    encoding="utf-8",
)
```

Người đọc cần thấy phép quét Parquet, cột đầu ra `order_id`, điều kiện `captured > 0` và thông tin thực thi nếu phiên bản bộ máy cung cấp. Chỉ chọn một cột đầu ra không có nghĩa chỉ đọc đúng một cột: `captured` còn cần để đánh giá điều kiện.

Phân biệt ba điều:

- **Projection pushdown:** hạn chế các cột cần đọc.
- **Filter pushdown:** đưa điều kiện xuống phép quét.
- **Bỏ qua row group:** chỉ xảy ra khi thống kê và dữ liệu cho phép loại cả nhóm.

Có điều kiện trong kế hoạch không chứng minh mọi dòng không đạt đều không được đọc. Với bộ dữ liệu nhỏ, một row group có thể chứa cả dòng thu được tiền và không thu được tiền.

Truy vấn trên trả một dòng cho mỗi **lượt đã thu**, không khử trùng theo đơn. Nếu muốn danh sách đơn đã thu, dùng `SELECT DISTINCT order_id` và ghi đó là một truy vấn khác.

### 6.4. Thí nghiệm hiệu năng công bằng

Đừng viết “Parquet nhanh hơn CSV 10 lần” chỉ từ một lần chạy trên 110 dòng. Ở kích thước này, chi phí khởi động và nhiễu hệ thống có thể lớn hơn công việc thực tế.

Nếu so CSV với Parquet:

1. Dùng cùng dữ liệu logic, cùng schema và cùng truy vấn.
2. Kiểm tra kết quả trước khi chấp nhận số liệu hiệu năng.
3. Công bố codec nén, số tệp, kích thước row group và số luồng.
4. Tách lần khởi động khỏi các lần đo lặp; ví dụ đo 30 lần và lưu từng giá trị.
5. Luân phiên thứ tự chạy các phương án để giảm thiên lệch do cache.
6. Báo trung vị, p95 và số mẫu; ghi rõ cách tính phân vị.
7. Nêu rõ trạng thái cache. Mở lại tiến trình không bảo đảm cache hệ điều hành đã lạnh.

Dữ liệu 110 dòng thích hợp chứng minh tính đúng và điểm lỗi, không đủ để suy ra khả năng xử lý hàng terabyte. Nếu tạo bộ mở rộng, đó là thí nghiệm riêng: định nghĩa cách mở rộng khóa để không vô tình tạo hàng triệu bản trùng, nêu phân phối dữ liệu và không gộp kết quả đó vào bảng chuẩn 110 lượt.

### 6.5. Chi phí phải có ranh giới

Trên máy cá nhân, có thể báo:

- Thời gian chạy và, nếu đo được, thời gian CPU.
- Dung lượng CSV, tổng Parquet công bố, metadata, tệp tạm và bản sao thử nghiệm.
- Số lượt đọc/ghi logic trong từng kịch bản.
- Chi phí tiền mặt: “không phát sinh hóa đơn dịch vụ đám mây trong thí nghiệm này”, nếu thực sự đúng.

Không suy từ việc không trả tiền dịch vụ sang “chi phí bằng 0”. Máy, điện, công sức triển khai và vận hành vẫn là nguồn lực.

Nếu ước tính lên đám mây, trình bày thành một mô hình riêng:

```text
Chi phí ước tính của kỳ
  = giờ máy có tính phí × đơn giá máy
  + GB-tháng lưu trữ × đơn giá lưu trữ
  + số thao tác đọc/ghi × đơn giá thao tác
  + GB truyền dữ liệu có tính phí × đơn giá truyền
  + các dịch vụ liên quan có dùng
```

Ghi nhà cung cấp, khu vực, ngày lấy giá, đơn vị GB/GiB, thời gian giữ dữ liệu và các khoản chưa tính. Không đưa một con số ước lượng vào hồ sơ như hóa đơn đã tiết kiệm được.

Mức giảm chi phí chỉ hợp lệ khi hai phương án cho cùng kết quả và cùng phạm vi:

```text
Tỷ lệ giảm = (chi phí cơ sở - chi phí mới) / chi phí cơ sở × 100%
```

Nếu chi phí cơ sở bằng 0 hoặc không được đo, không báo phần trăm tiết kiệm.

## 7. Phần tự đối chiếu: kết quả nghiệp vụ đúng

Chỉ dùng bảng dưới để kiểm tra sau khi triển khai. Dấu chấm là dấu phân cách hàng nghìn, không phải phần thập phân.

| Trạng thái | Lượt duy nhất | Đơn | Đơn đã thu | Thu | Hoàn | Phí | Thực nhận |
|---|---:|---:|---:|---:|---:|---:|---:|
| A | 80 | 80 | 80 | 8.000 | 200 | 80 | 7.720 |
| Riêng B | 30 | 20 | 6 | 600 | 0 | 30 | 570 |
| A và B | 110 | 100 | 86 | 8.600 | 200 | 110 | 8.290 |
| Sau khi phát lại B | 110 | 100 | 86 | 8.600 | 200 | 110 | 8.290 |

Riêng B có 20 đơn vì các đơn 81–90 có hai lượt, còn 91–100 có một lượt. Chỉ các lượt thứ hai của đơn 81–86 thu được tiền.

Một báo cáo sai lệch tốt không chỉ ghi “PASS”:

```text
Kiểm tra: replay B sau sự cố công bố
Kỳ vọng từ nguồn: 110 khóa duy nhất
Thực tế được công bố: 110 khóa duy nhất
Khóa trùng: 0
Khóa thiếu so với kiểm soát nguồn: 0
Khóa thừa so với kiểm soát nguồn: 0
Khóa có khác biệt captured/refunded/fee: 0
Thu/hoàn/phí/thực nhận: 8600/200/110/8290
Tệp và mã phiên chạy: lấy từ lần chạy thật
Thời gian và số byte đọc: đính kèm số đo thật, không lấy từ bảng kỳ vọng
```

### 7.1. Dòng không hợp lệ

Thử riêng:

```csv
order_id,attempt,captured,refunded,fee
101,1,100,120,1
```

Lý do loại là `refunded > captured`. Ghi giá trị, quy tắc vi phạm và quyết định cách ly; không tự sửa 120 thành 100. So đầu ra trước/sau thử lỗi theo khóa và tiền, đồng thời kiểm tra số tệp công bố và các tổng không đổi.

Nên thêm một phép thử xung đột độc lập: phát lại khóa `(81, 2)` với `captured=101`, `refunded=0`, `fee=1`. Dòng này không vi phạm miền tiền nhưng khác giá trị đã công bố. Kỳ vọng là báo xung đột, không âm thầm lấy bản cuối. Không đưa dòng xung đột vào tập dữ liệu chuẩn hay cộng dồn với thử nghiệm dòng hoàn sai.

### 7.2. Sự cố thiếu lượt thứ hai của đơn 81

Tạo bản sao thử nghiệm và làm mất riêng `(81, 2)`. Đừng sửa bảng kiểm soát kỳ vọng.

| Chỉ tiêu | Đúng | Sau khi thiếu | Chênh lệch |
|---|---:|---:|---:|
| Lượt duy nhất | 110 | 109 | -1 |
| Đơn | 100 | 100 | 0 |
| Đơn đã thu | 86 | 85 | -1 |
| Thu | 8.600 | 8.500 | -100 |
| Hoàn | 200 | 200 | 0 |
| Phí | 110 | 109 | -1 |
| Thực nhận | 8.290 | 8.191 | -99 |

Số đơn vẫn là 100 vì lượt `(81, 1)` còn tồn tại. Lượt bị mất đóng góp `100 - 0 - 1 = 99` thực nhận nên chênh lệch không phải 100.

Để tìm khóa mất từ bảng kiểm soát:

```sql
SELECT expected.order_id, expected.attempt
FROM expected_keys AS expected
ANTI JOIN incident_payments AS actual
USING (order_id, attempt);
```

Kết quả phải có đúng `(81, 2)`. Đối soát cả ba khoản tiền sau khi sửa, không chỉ kiểm tra rằng khóa đã xuất hiện.

Một tệp Parquet bị thay đổi còn có thể làm mã băm không khớp. Đó là tín hiệu phát hiện tính toàn vẹn, không phải lý do bỏ kiểm tra theo khóa. Nếu bài diễn tập cố ý tạo lại một tệp hợp lệ nhưng thiếu dòng, bảng kiểm soát nguồn mới là bằng chứng tìm được khóa bị mất.

Quy trình phục hồi có thể là dựng lại lô B từ nguồn chuẩn và công bố một phiên bản manifest thay thế an toàn. Không cộng thêm toàn bộ B vào phiên bản đang thiếu nếu việc đó tạo trùng 29 lượt còn lại. Giữ lịch sử manifest trước/sau để giải thích thao tác sửa.

## 8. Báo cáo phục hồi: phân biệt cơ chế và mục tiêu vận hành

Nên có hai kịch bản riêng:

| Kịch bản | Điểm lỗi | Điều cần chứng minh |
|---|---|---|
| Dừng sau công bố B, trước con trỏ | Trạng thái tiến trình và con trỏ chưa đồng bộ | Chạy lại không làm tăng số lượt hay tiền |
| Đầu ra thiếu `(81, 2)` | Dữ liệu đích không đủ so với nguồn | Phát hiện khóa thiếu, dựng lại, công bố và đối soát thành công |

Ghi các mốc thời gian bằng cùng một cơ chế đo:

```text
t0: bắt đầu chèn sự cố
t1: phép kiểm tra phát hiện sai lệch
t2: bắt đầu thao tác khôi phục
t3: bản sửa được công bố
t4: kiểm tra độc lập xác nhận dữ liệu đúng
```

Có thể báo thời gian phát hiện `t1 - t0`, thời gian sửa và xác minh `t4 - t2`, cùng tổng thời gian từ sự cố tới đúng trở lại `t4 - t0`. Công bố việc chờ con người có nằm trong khoảng đo hay không.

RTO là mục tiêu thời gian khôi phục. RPO là mức mất dữ liệu chấp nhận được tính theo mốc phục hồi. Một lần diễn tập không tự tạo thành cam kết RTO/RPO cho sản xuất. Trong bài này, có thể báo “không mất lượt hợp lệ so với snapshot nguồn sau phục hồi”; không đổi câu đó thành “RPO bằng 0 cho hệ thống thanh toán trực tiếp”.

Hồ sơ phục hồi nên có:

- Điểm chèn lỗi và cách xác nhận lỗi thực sự xảy ra.
- Đầu ra trước, trong và sau sự cố.
- Khóa thiếu/thừa/đổi giá trị, không chỉ tổng số dòng.
- Cách khôi phục và lý do không gây trùng.
- Các mốc thời gian thực đo.
- Điều còn chưa kiểm chứng: nhiều tiến trình ghi, mất ổ đĩa, lỗi mạng, thay đổi nguồn, v.v.

## 9. Viết trang giới thiệu dự án và câu mô tả hồ sơ

### 9.1. Bố cục một trang

**Vấn đề.** API có thể trả lại trang cuối khi tiến trình dừng sau công bố dữ liệu nhưng trước cập nhật con trỏ. Cộng dồn theo trang sẽ làm sai báo cáo thanh toán.

**Quyết định.** Dùng khóa `(order_id, attempt)`, đối chiếu giá trị, tệp Parquet bất biến và manifest làm ranh giới công bố. Con trỏ chỉ điều khiển vị trí đọc, không quyết định một sự kiện đã được tính hay chưa.

**Kết quả tính đúng.** Đối soát snapshot 110 lượt của 100 đơn; 86 đơn đã thu; thực nhận 8.290 đơn vị. Phát lại B sau sự cố không đổi dữ liệu và chỉ tiêu. Kết quả này phải kèm kiểm thử từ lần chạy của bạn.

**Hiệu năng và chi phí.** Điền số liệu đo, phạm vi, số mẫu và đường dẫn bằng chứng. Chưa đo thì ghi chưa đo.

**Phục hồi.** Nêu lỗi thiếu `(81, 2)`, cách phát hiện, số liệu trong sự cố, cách sửa và thời gian thực đo.

**Giới hạn.** Nguồn giả, dữ liệu nhỏ, một tiến trình ghi, chưa thử giao dịch phân tán. Giải thích điều gì cần thay đổi khi mở rộng.

**Cách tái hiện.** Liên kết mã nguồn, phiên bản môi trường, lệnh và báo cáo kiểm thử.

### 9.2. Câu mô tả có thể dùng sau khi xác minh

Ví dụ chỉ dùng số liệu nghiệp vụ đã biết, không giả vờ có kết quả hiệu năng:

> Xây dựng luồng Python–PyArrow–DuckDB cho lịch sử thử thanh toán, đối soát 110 lượt của 100 đơn; kiểm thử phát lại trang cuối sau điểm lỗi công bố để giữ nguyên thực nhận 8.290 đơn vị, đồng thời phát hiện và sửa lượt thiếu bằng đối soát khóa và tiền hai chiều.

Câu này chỉ nên đưa vào hồ sơ sau khi bạn thực hiện và lưu được bằng chứng. Dữ kiện đề bài không tự trở thành thành tích đã hoàn thành.

Mẫu có số liệu hiệu năng, **chưa phải kết quả để sao chép**:

```text
Trên [môi trường], xử lý [quy mô] trong [trung vị] ms, p95 [giá trị] ms
qua [N] lần đo với [trạng thái cache và phạm vi đo].
Kịch bản [điểm lỗi] khôi phục và xác minh trong [thời gian],
không còn khác biệt khóa hoặc tiền so với snapshot nguồn.
Chi phí [đã trả / ước tính] là [giá trị] theo [phạm vi và đơn giá].
```

Đừng điền các số “đẹp” vào chỗ trống. Nếu dữ liệu quá nhỏ để đo khác biệt đáng tin cậy, nói thẳng rằng dự án ưu tiên chứng minh tính đúng và khả năng phục hồi.

### 9.3. Chuẩn bị phần hỏi đáp kỹ thuật

Người đánh giá có thể hỏi:

- **Tại sao không khử trùng theo mã đơn?** Vì một đơn có nhiều lần thử hợp lệ; bỏ lần thử có thể mất khoản thu.
- **Tại sao tổng tiền khớp chưa đủ?** Vì sai lệch các dòng có thể bù nhau; cần khóa và giá trị từng khoản tiền.
- **Tại sao không dùng con trỏ làm bằng chứng đã xử lý?** Vì điểm dừng có thể xảy ra giữa công bố và lưu con trỏ.
- **Manifest có thay một bảng lakehouse hỗ trợ giao dịch không?** Không. Nó minh họa ranh giới công bố trong phạm vi nhỏ; chưa cung cấp đầy đủ quản lý đồng thời, lịch sử và bảo đảm lưu trữ của một hệ thống bảng giao dịch.
- **Nếu kết quả đo không cho thấy Parquet nhanh hơn thì sao?** Giữ số đo, giải thích quy mô và chi phí khởi động; lợi ích về schema, bố trí cột và khả năng mở rộng cần bằng chứng đúng phạm vi.
- **Đã thực sự dùng Spark, dbt hay điều phối tác vụ chưa?** Trả lời đúng phần đã làm. Có thể trình bày thiết kế mở rộng riêng, không ghi thành tính năng triển khai.

## 10. Tiêu chí hoàn thành

Trước khi công khai hồ sơ, kiểm tra:

- [ ] Hợp đồng năm cột, khóa và định nghĩa đơn đã thu được ghi rõ.
- [ ] Nguồn cố định có thể tái tạo; mã băm và phiên bản mã nguồn được lưu.
- [ ] A, B, B và điểm dừng sau công bố B được tái hiện bằng lệnh.
- [ ] Truy vấn chỉ đọc danh sách tệp đã công bố.
- [ ] Mỗi lô có số dòng, tập khóa đầy đủ, tổng thu/hoàn/phí và truy vết nguồn.
- [ ] Không có khóa trùng, xung đột bị che giấu hoặc tệp tạm lọt vào báo cáo.
- [ ] Python và DuckDB cho cùng kết quả nghiệp vụ.
- [ ] Bản dựng lại khớp cả hai chiều và khớp bảng kiểm soát nguồn.
- [ ] Dòng hoàn 120 trên khoản thu 100 bị loại, không đổi kết quả hợp lệ.
- [ ] Sự cố thiếu `(81, 2)` cho đúng 109 lượt, 100 đơn, 85 đơn đã thu và 8.191 thực nhận, sau đó được sửa.
- [ ] Có kế hoạch truy vấn cho `order_id` với điều kiện `captured > 0`.
- [ ] Thời gian, dung lượng đọc và chi phí có định nghĩa, số đo hoặc nhãn chưa đo rõ ràng.
- [ ] Không biến mục tiêu RTO/RPO, dự báo chi phí hay thiết kế mở rộng thành kết quả đã đạt.
- [ ] Một người khác có thể chạy lại từ README mà không cần tài khoản cá nhân của bạn.

Một hồ sơ tốt không cần làm mọi thứ ở quy mô lớn. Nó cần cho thấy bạn biết **đo đúng thứ, xử lý sai lệch đến cùng và để lại đủ bằng chứng để người khác kiểm chứng**.
