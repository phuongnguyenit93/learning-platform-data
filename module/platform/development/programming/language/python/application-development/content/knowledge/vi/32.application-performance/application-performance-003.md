# Tối ưu truy vấn, chỉ mục và số lần gọi cơ sở dữ liệu

> **Trọng tâm bài học:** phân biệt chi phí của từng truy vấn với số lần Python gọi cơ sở dữ liệu, rồi chọn tổng hợp, tải theo lô hoặc chỉ mục theo đầu ra cần dùng. **Nguyên tắc cốt lõi:** mọi thay đổi phải giữ nguyên kết quả nghiệp vụ; giảm số lời gọi hoặc thấy tên chỉ mục trong kế hoạch chưa chứng minh thời gian xử lý đã tốt hơn.

## Mục tiêu học tập

- Phân biệt giảm số câu truy vấn với giảm chi phí của một truy vấn.
- Phát hiện mẫu N+1 từ luồng xử lý Python.
- Chọn giữa truy vấn tổng hợp, phép nối và tải dữ liệu theo lô.
- Đề xuất chỉ mục dựa trên điều kiện lọc, phép nối và thứ tự kết quả.
- Đọc tín hiệu cơ bản trong kế hoạch truy vấn mà không xem tên chỉ mục là bằng chứng đủ về hiệu năng.
- Đặt kiểm tra kết quả và ngân sách số truy vấn cho một chức năng nhỏ.

Một màn hình quản trị viết bằng Python có thể phản hồi chậm dù mỗi câu SQL trông khá đơn giản. Nguyên nhân có thể nằm ở số lần truy cập cơ sở dữ liệu, số dòng phải xử lý trong mỗi truy vấn, dữ liệu truyền về không cần thiết hoặc thời gian chờ giao dịch. Muốn tối ưu đúng, cần phân biệt các nguồn chi phí này và giữ nguyên kết quả nghiệp vụ.

Bài học thuộc chương **Hiệu năng ứng dụng** của nội dung xây dựng và phát hành ứng dụng Python. Các nguyên tắc áp dụng cho công cụ dòng lệnh, API, dịch vụ web và tác vụ nền. Ví dụ chỉ dùng một cơ sở dữ liệu SQLite trong bộ nhớ do chương trình tự tạo, gồm ba khách hàng và năm đơn hàng giả lập. Không cần tài khoản, máy chủ hay dữ liệu thật.

## 1. Bối cảnh và điều kiện trước khi học

Bạn cần biết hàm Python, tuple, danh sách và SQL cơ bản: `SELECT`, `WHERE`, `JOIN`, `GROUP BY`.

Các ví dụ Python dùng **Python 3.12 trở lên**, với `sqlite3.connect(..., autocommit=False)` được chỉ định rõ. Tham số `autocommit` có từ Python 3.12; không suy đoán cách quản lý giao dịch từ giá trị mặc định. Ví dụ phân trang bằng cặp giá trị ở mục 9 cần SQLite **3.15.0 trở lên**. Phiên bản thư viện SQLite đang được Python dùng được cung cấp qua `sqlite3.sqlite_version`, không đồng nhất với phiên bản Python. Xem [tài liệu sqlite3 của Python](https://docs.python.org/3.12/library/sqlite3.html) và [khả năng tương thích row values của SQLite](https://www.sqlite.org/rowvalue.html#backwards_compatibility).

> Các kết quả bên dưới là kết quả kỳ vọng suy ra từ dữ liệu cố định, không phải số đo thực nghiệm. Bài không đưa ra tỷ lệ tăng tốc hoặc thời gian tính bằng mili giây từ bộ dữ liệu nhỏ này.

## 2. Tách bài toán thành ba lớp chi phí

Một mô hình tư duy cho đường đọc dữ liệu:

```text
Thời gian xử lý liên quan đến DB
≈ chờ kết nối
+ tổng thời gian gửi yêu cầu và nhận kết quả
+ tổng công việc thực thi trong DB
+ giải mã và dựng đối tượng Python
```

Đây là cách phân rã để điều tra, không phải công thức dự đoán chính xác. Với SQLite trong cùng tiến trình không có lượt đi qua mạng đến máy chủ DB; vẫn có chi phí thực thi và chuyển dữ liệu giữa thư viện với Python.

| Câu hỏi | Dấu hiệu cần tìm | Hướng cải thiện |
|---|---|---|
| Một chức năng gọi DB bao nhiêu lần? | Truy vấn cùng mẫu lặp theo từng bản ghi | Gộp tổng hợp, tải theo lô |
| Mỗi truy vấn xử lý bao nhiêu dữ liệu? | Quét rộng, sắp xếp nhiều dòng trước khi lấy ít dòng | Lọc đúng, chỉ mục phù hợp, phân trang |
| Bao nhiêu dữ liệu thực sự được dùng? | Lấy mọi cột hoặc dựng nhiều đối tượng rồi bỏ đi | Chọn cột, tổng hợp trong DB |
| Thời gian mất ở đâu ngoài SQL? | Chờ kết nối hoặc giữ giao dịch trong khi làm việc khác | Xem lại vòng đời kết nối và giao dịch |

Ví dụ, giảm từ bốn truy vấn xuống một là một thay đổi về **số lần gọi**. Thêm chỉ mục để phục vụ điều kiện lọc là thay đổi về **đường truy cập**. Hai thay đổi có thể bổ trợ nhau, nhưng không thay thế nhau. Một câu SQL duy nhất vẫn có thể làm nhiều công việc hơn nhiều câu SQL nhỏ.

Trước khi sửa, viết rõ hợp đồng đầu ra: cần những khách hàng nào, có giữ khách chưa có đơn hay không, đếm loại đơn nào, thứ tự hiển thị ra sao và trang chứa bao nhiêu khách. Nếu hợp đồng thay đổi, hai cách triển khai không còn là hai phương án tối ưu của cùng một chức năng.

Sơ đồ sau tách bước kiểm chứng tính đúng khỏi việc đánh giá chi phí:

```mermaid
flowchart TD
    A["Chốt tập khách, bộ lọc và thứ tự đầu ra"] --> B["Lần theo lời gọi đọc trong Python"]
    B --> C{"Đầu ra cần gì?"}
    C -->|"Số đếm hoặc tổng"| D["Tổng hợp trong SQL"]
    C -->|"Từng bản ghi con"| E["Lấy trang cha rồi tải con theo lô"]
    D --> F["Đối chiếu kết quả cố định và trường hợp rỗng"]
    E --> F
    F --> G{"Giữ đúng hợp đồng?"}
    G -->|"Không"| C
    G -->|"Có"| H["Đề xuất chỉ mục và đọc kế hoạch"]
    H --> I["Ghi ngân sách lời gọi và giới hạn kết luận hiệu năng"]
```

## 3. Bộ dữ liệu minh họa tự chứa

### 3.1. Dữ kiện

Đơn vị `amount_vnd` là đồng Việt Nam, lưu bằng số nguyên trong ví dụ. Mọi thời điểm đều là chuỗi UTC có cùng định dạng `YYYY-MM-DDTHH:MM:SSZ`. Các dữ kiện này cố định để việc so sánh chuỗi thời gian trong bài có ý nghĩa rõ ràng.

| Khách hàng | Tên |
|---|---|
| 1 | An |
| 2 | Bình |
| 3 | Chi |

| Đơn | Khách | Trạng thái | Thời điểm UTC | Số tiền |
|---|---|---|---|---:|
| 101 | 1 | paid | 2025-01-01T09:00:00Z | 100000 |
| 102 | 1 | pending | 2025-01-02T09:00:00Z | 50000 |
| 103 | 1 | paid | 2025-01-03T09:00:00Z | 200000 |
| 104 | 2 | paid | 2025-01-02T09:00:00Z | 150000 |
| 105 | 2 | cancelled | 2025-01-03T09:00:00Z | 80000 |

### 3.2. Mã tạo fixture

Các khối mã tiếp theo dùng cùng biến `con` sau đoạn này. Schema được rút gọn cho bài học, không phải bản thiết kế đầy đủ về ràng buộc dữ liệu của một hệ thống bán hàng.

```python
import sqlite3

con = sqlite3.connect(":memory:", autocommit=False)

con.execute("""
    CREATE TABLE customers (
        id INTEGER PRIMARY KEY,
        name TEXT NOT NULL
    )
""")
con.execute("""
    CREATE TABLE orders (
        id INTEGER PRIMARY KEY,
        customer_id INTEGER NOT NULL,
        status TEXT NOT NULL,
        created_at TEXT NOT NULL,
        amount_vnd INTEGER NOT NULL
    )
""")

con.executemany(
    "INSERT INTO customers (id, name) VALUES (?, ?)",
    [(1, "An"), (2, "Bình"), (3, "Chi")],
)
con.executemany(
    """
    INSERT INTO orders
        (id, customer_id, status, created_at, amount_vnd)
    VALUES (?, ?, ?, ?, ?)
    """,
    [
        (101, 1, "paid", "2025-01-01T09:00:00Z", 100000),
        (102, 1, "pending", "2025-01-02T09:00:00Z", 50000),
        (103, 1, "paid", "2025-01-03T09:00:00Z", 200000),
        (104, 2, "paid", "2025-01-02T09:00:00Z", 150000),
        (105, 2, "cancelled", "2025-01-03T09:00:00Z", 80000),
    ],
)
con.commit()
```

Giá trị dữ liệu được truyền bằng tham số `?`, không được chèn vào chuỗi SQL. Các tên bảng, tên cột và câu lệnh tạo schema là hằng số của ví dụ.

SQLite có thể lưu thời gian bằng nhiều cách; khai báo `TEXT` không tự chuẩn hóa múi giờ hoặc định dạng. Quy ước UTC đồng nhất ở đây là lựa chọn của fixture. Không trộn chuỗi giờ địa phương, chuỗi có offset khác nhau và dấu phân cách khác nhau rồi giả định thứ tự từ điển luôn là thứ tự thời gian. Xem [kiểu dữ liệu thời gian trong SQLite](https://www.sqlite.org/datatype3.html#date_and_time_datatype).

## 4. Sản phẩm mẫu: loại bỏ N+1 mà không đổi kết quả

**Kịch bản đầu-cuối:** màn hình quản trị cần báo cáo số đơn đã thanh toán của An, Bình và Chi từ đúng ba khách, năm đơn ở mục 3. Đầu vào là kết nối fixture trong bộ nhớ; sản phẩm là hàm truy cập dữ liệu trả danh sách có thứ tự cùng kiểm tra kết quả và ngân sách lời gọi đọc. Mục 3.2 tạo dữ liệu, mục 4.1–4.3 định nghĩa hai cách đọc và kiểm tra, mục 4.4 chốt cách ghép thành một ví dụ hoàn chỉnh; không cần dữ liệu hay dịch vụ bên ngoài.

### 4.1. Hợp đồng của chức năng

Chức năng cần trả danh sách `(customer_id, name, paid_count)`:

- Có cả ba khách hàng, kể cả người không có đơn.
- Chỉ đếm đơn mang trạng thái `paid`.
- Sắp xếp khách theo `id` tăng dần.

Kết quả kỳ vọng:

```python
EXPECTED_COUNTS = [
    (1, "An", 2),
    (2, "Bình", 1),
    (3, "Chi", 0),
]
```

Để đếm lời gọi đọc do chức năng phát ra, dùng một lớp bọc rất nhỏ:

```python
class ReadDB:
    def __init__(self, connection):
        self.connection = connection
        self.calls = 0

    def all(self, sql, params=()):
        self.calls += 1
        return self.connection.execute(sql, params).fetchall()
```

`calls` chỉ đếm số lần đi qua `ReadDB.all`. Nó không đếm khởi tạo fixture, giao dịch ngầm, lệnh tạo chỉ mục, câu lệnh chẩn đoán hoặc công việc bên trong engine. Không gọi nó là tổng số thao tác I/O hay số dòng đã quét.

### 4.2. Cách viết N+1

```python
def paid_counts_naive(db):
    customers = db.all(
        "SELECT id, name FROM customers ORDER BY id"
    )
    result = []
    for customer_id, name in customers:
        count = db.all(
            """
            SELECT COUNT(*)
            FROM orders
            WHERE customer_id = ? AND status = ?
            """,
            (customer_id, "paid"),
        )[0][0]
        result.append((customer_id, name, count))
    return result
```

Một truy vấn lấy khách, sau đó mỗi khách thêm một truy vấn đếm đơn. Với `N` khách, số truy vấn đọc là `Q(N) = 1 + N`. Fixture có ba khách nên cần bốn lần gọi.

Không nên sửa mẫu này bằng cách cho ba truy vấn con chạy đồng thời. Cách đó vẫn giữ nguyên số công việc được yêu cầu và làm luồng xử lý phức tạp hơn. Trước hết hãy xem liệu dữ liệu cần thiết có thể được mô tả bằng một truy vấn tổng hợp hay không.

### 4.3. Cách viết tổng hợp bằng LEFT JOIN

```python
def paid_counts_joined(db):
    return db.all(
        """
        SELECT c.id, c.name, COUNT(o.id) AS paid_count
        FROM customers AS c
        LEFT JOIN orders AS o
          ON o.customer_id = c.id
         AND o.status = ?
        GROUP BY c.id, c.name
        ORDER BY c.id
        """,
        ("paid",),
    )
```

Ba chi tiết giữ đúng hợp đồng:

1. `LEFT JOIN` giữ lại Chi dù không có đơn phù hợp.
2. Điều kiện `o.status = ?` nằm trong `ON`. Nếu đưa điều kiện này xuống `WHERE`, dòng không có đơn tương ứng sẽ bị loại.
3. `COUNT(o.id)` không đếm giá trị `NULL` của dòng nối thiếu. `COUNT(*)` ở truy vấn nối này sẽ cho Chi bằng một, không phải không.

Đây là khác biệt ngữ nghĩa của [xử lý LEFT JOIN và WHERE](https://www.sqlite.org/lang_select.html#whereclause) cùng [COUNT(X) và COUNT(*)](https://www.sqlite.org/lang_aggfunc.html#count), không phải một mẹo riêng của Python.

Có thể diễn đạt bộ kiểm tra kỳ vọng như sau:

```python
db_before = ReadDB(con)
before = paid_counts_naive(db_before)

db_after = ReadDB(con)
after = paid_counts_joined(db_after)

assert before == EXPECTED_COUNTS
assert after == EXPECTED_COUNTS
assert db_before.calls == 4
assert db_after.calls == 1
```

| Đại lượng trong fixture | N+1 | Tổng hợp |
|---|---:|---:|
| Lời gọi đọc của chức năng | 4 | 1 |
| Tổng số dòng kết quả các lần đọc trả cho Python | 6 | 3 |
| Dòng trong kết quả nghiệp vụ cuối cùng | 3 | 3 |

Sáu dòng ở cột N+1 gồm ba dòng khách và ba dòng kết quả đếm. Con số này **không** phải số dòng engine đã kiểm tra. Việc giảm số lần gọi được suy ra trực tiếp từ mã; tốc độ thực tế vẫn chưa được đo.

Nếu mở rộng sang tổng tiền, `SUM` trên tập không có giá trị có thể trả `NULL`; hãy quyết định rõ có dùng `COALESCE(SUM(o.amount_vnd), 0)` theo hợp đồng hay không. Không tự thay mọi giá trị thiếu bằng không khi nghiệp vụ phân biệt hai trường hợp này.

### 4.4. Hoàn thiện sản phẩm và phân tích thiết kế

Để có một file ví dụ đầy đủ, đặt nguyên khối tạo fixture ở mục 3.2, `EXPECTED_COUNTS` và `ReadDB` ở mục 4.1, hai hàm ở mục 4.2–4.3, rồi khối assertion ở mục 4.3 theo thứ tự đó. Đoạn kết dưới đây dùng chính các biến `before`, `after`, `db_before`, `db_after` mà khối assertion đã tạo:

```python
print("before:", before)
print("after:", after)
print("read_calls:", db_before.calls, db_after.calls)
con.close()
```

Đây là bản ví dụ độc lập dừng ở mục 4: đóng kết nối sau khi in, không ghép thêm các ví dụ mục 5–10 vào sau lệnh đóng này. Nếu đọc toàn bộ bài với một kết nối dùng chung thì bỏ đoạn kết trên và dùng bước dọn tài nguyên ở mục 10. Không có yêu cầu thực thi trong bài; đầu ra tĩnh để đối chiếu là:

```text
before: [(1, 'An', 2), (2, 'Bình', 1), (3, 'Chi', 0)]
after: [(1, 'An', 2), (2, 'Bình', 1), (3, 'Chi', 0)]
read_calls: 4 1
```

Ngoài ba chi tiết ngữ nghĩa của `LEFT JOIN` ở trên, ba quyết định thiết kế cần giữ là:

1. **Đếm trong DB, không nạp từng đơn:** hợp đồng chỉ yêu cầu số đếm nên không dựng danh sách đơn trong Python rồi bỏ đi. Việc này giảm dữ liệu trả về mà không bỏ khách khỏi báo cáo.
2. **Đặt bộ đếm tại ranh giới truy cập:** mỗi phiên bản có một `ReadDB` riêng nên ngân sách đọc không lẫn với khởi tạo fixture hoặc lời gọi của phiên bản còn lại. Bộ đếm không được diễn giải thành số dòng quét hay thời gian.
3. **Bind giá trị và kiểm tra kết quả trước:** trạng thái là tham số, còn SQL là cấu trúc cố định; cả hai kết quả phải khớp danh sách kỳ vọng trước khi so sánh bốn với một lời gọi. Tối ưu không được làm biến dạng hợp đồng.

**Nhánh biên:** Chi không có đơn nhưng vẫn phải xuất hiện với số đếm `0`; đây là kiểm tra bắt buộc ngay trong sản phẩm. Nếu xét trường hợp độc lập bảng khách rỗng, hai hàm đều trả `[]` và đều có một lời gọi đọc: bản N+1 không vào vòng lặp, bản tổng hợp vẫn phát một câu SQL. Đây là suy luận từ mã, không phải chỉ dẫn xóa dữ liệu của fixture hay một phép đo tốc độ.

## 5. Tối ưu hình dạng truy vấn trước khi thêm chỉ mục

### 5.1. Chỉ lấy phần cần dùng

Nếu API chỉ trả số đơn, không tải từng đơn rồi dùng `len` trong Python. Nếu màn hình chỉ hiển thị mã và thời điểm, không cần `SELECT *` kèm các cột tiền, mô tả hoặc dữ liệu lớn khác.

Quyết định này còn giúp giao diện dữ liệu ổn định: thêm một cột vào bảng không tự làm thay đổi toàn bộ dữ liệu được lấy về. Tuy nhiên, chọn ít cột không đồng nghĩa engine luôn đọc ít trang hơn; đó còn phụ thuộc kế hoạch truy cập.

### 5.2. Chỉ cần biết tồn tại thì diễn đạt bằng EXISTS

Câu hỏi “khách có ít nhất một đơn đã thanh toán không?” khác với “khách có bao nhiêu đơn đã thanh toán?”. Với câu hỏi tồn tại:

```python
has_paid = con.execute(
    """
    SELECT EXISTS (
        SELECT 1
        FROM orders
        WHERE customer_id = ? AND status = ?
    )
    """,
    (1, "paid"),
).fetchone()[0]
# Giá trị kỳ vọng: 1.
```

Thay `customer_id` bằng `3` thì giá trị kỳ vọng là `0`. `EXISTS` diễn đạt kiểm tra sự có mặt của dòng; không cần lấy danh sách đầy đủ về Python. Không dùng nó để thay một kết quả đếm mà người dùng vẫn cần hiển thị. Xem [toán tử EXISTS](https://www.sqlite.org/lang_expr.html#the_exists_operator).

### 5.3. Lọc thời gian bằng khoảng rõ ràng

Ví dụ lấy đơn đã thanh toán của An từ đầu ngày 1 đến trước ngày 4 tháng 1:

```python
SQL_DETAIL = """
    SELECT id, created_at, amount_vnd
    FROM orders
    WHERE customer_id = ?
      AND status = ?
      AND created_at >= ?
      AND created_at < ?
    ORDER BY created_at, id
"""
DETAIL_PARAMS = (
    1,
    "paid",
    "2025-01-01T00:00:00Z",
    "2025-01-04T00:00:00Z",
)
```

Kết quả kỳ vọng của `con.execute(SQL_DETAIL, DETAIL_PARAMS).fetchall()`:

```python
[
    (101, "2025-01-01T09:00:00Z", 100000),
    (103, "2025-01-03T09:00:00Z", 200000),
]
```

Khoảng nửa mở `[start, end)` tránh phải đoán “giây cuối cùng” của ngày. Hai khoảng liên tiếp cùng một mốc nối không trùng biên.

Một điều kiện dạng `date(created_at) = ?` đặt hàm lên cột. Không mặc định rằng chỉ mục thông thường trên `created_at` phục vụ được việc tìm theo biểu thức đó. Nếu nghiệp vụ thực sự cần lọc theo biểu thức, chỉ mục biểu thức là một lựa chọn riêng; SQLite yêu cầu biểu thức truy vấn khớp biểu thức chỉ mục theo quy tắc của engine. Trong ví dụ này, khoảng thời gian trên cột gốc đã đủ rõ. Xem [Indexes On Expressions](https://www.sqlite.org/expridx.html).

## 6. Thiết kế chỉ mục theo truy vấn cụ thể

### 6.1. Một chỉ mục ứng viên

Với `SQL_DETAIL`, có thể đề xuất:

```python
con.execute("""
    CREATE INDEX idx_orders_customer_status_created_id
    ON orders (customer_id, status, created_at, id)
""")
con.commit()
```

Cú pháp tạo chỉ mục là DDL cố định, không chứa dữ liệu nhập từ bên ngoài. [CREATE INDEX](https://www.sqlite.org/lang_createindex.html) khai báo thứ tự các khóa, nhưng không buộc mọi truy vấn phải dùng chỉ mục đó.

Lý do đề xuất trong chính truy vấn này:

- `customer_id` xác định khách đang xem.
- `status` được cố định trong phạm vi khách ấy.
- `created_at` cung cấp khoảng lọc và thứ tự thời gian.
- `id` làm khóa phân xử khi nhiều đơn có cùng thời điểm.

Đây là giả thuyết thiết kế để kiểm tra bằng kế hoạch, không phải kết luận rằng chỉ mục này luôn tốt nhất. Trong bảng SQLite kiểu rowid của fixture, `INTEGER PRIMARY KEY` gắn với rowid; ghi `id` tường minh ở đây làm rõ thứ tự kết quả, không nhằm khẳng định luôn phải thêm khóa chính vào mọi chỉ mục.

### 6.2. Hiểu tiền tố bên trái, không học thuộc tuyệt đối

Với chỉ mục ghép `(customer_id, status, created_at, id)`, các điều kiện bằng ở đầu phù hợp với cách tổ chức khóa. Một điều kiện khoảng ở cột sau thường kết thúc phần dùng để xác định miền tìm kiếm liên tục; các cột xa hơn vẫn có thể phục vụ mục đích khác, chẳng hạn thứ tự hoặc đọc từ chỉ mục.

Truy vấn chỉ lọc `status` trên toàn bộ khách không có cùng mẫu truy cập với `SQL_DETAIL`. Không mặc định chỉ mục trên sẽ thay thế một chỉ mục phục vụ danh sách đơn toàn hệ thống. SQLite có các trường hợp ngoại lệ như skip-scan, vì thế “không có cột đầu thì tuyệt đối không dùng được” cũng quá mạnh. Xem [phân tích điều kiện và skip-scan](https://www.sqlite.org/optoverview.html).

Tương tự, hai chỉ mục riêng trên `customer_id` và `status` không tự mang lại cùng tính chất với một chỉ mục ghép đúng thứ tự. Cũng không có quy tắc duy nhất “cột phân biệt nhất luôn đặt đầu” đủ để giải quyết mọi truy vấn có lọc và sắp xếp.

### 6.3. Chỉ mục phủ và chi phí phải trả

**Chỉ mục phủ** chứa đủ các cột mà truy vấn cần, giúp engine có khả năng trả lời từ chỉ mục mà không tra thêm dòng bảng. `SQL_DETAIL` còn lấy `amount_vnd`, nên chỉ mục ứng viên ở trên chưa phủ toàn bộ truy vấn.

Một phương án để cân nhắc là mở rộng khóa bằng `amount_vnd` ở cuối. Đổi lại, mỗi bản ghi chỉ mục rộng hơn và các thay đổi cột liên quan phải cập nhật thêm cấu trúc này. Không tạo cả phiên bản ngắn lẫn phiên bản dài chỉ để thử thật nhiều chỉ mục cùng lúc. Xem [chỉ mục nhiều cột và chỉ mục phủ](https://www.sqlite.org/queryplanner.html).

Cần cân nhắc cả khối lượng ghi, dung lượng và những truy vấn khác. Chỉ mục trùng hoặc có tiền tố chồng lấn là ứng viên rà soát, không phải lý do xóa hàng loạt mà không xem ràng buộc duy nhất và mục đích sử dụng.

**Chỉ mục một phần** chỉ chứa các dòng thỏa điều kiện định trước, có thể phù hợp nếu tập cần tra cứu là một phần nhỏ của bảng. Tuy nhiên, điều kiện truy vấn phải đáp ứng quy tắc để planner chứng minh có thể dùng nó. Không giả định một bộ lọc trạng thái truyền qua tham số sẽ luôn được ghép với bất kỳ chỉ mục một phần nào. Bài không cần bổ sung loại chỉ mục này vào fixture. Xem [Partial Indexes](https://www.sqlite.org/partialindex.html).

## 7. Đọc kế hoạch truy vấn đúng mức

Để khảo sát `SQL_DETAIL`, mã chẩn đoán tương ứng là:

```python
plan = con.execute(
    "EXPLAIN QUERY PLAN " + SQL_DETAIL,
    DETAIL_PARAMS,
).fetchall()

for row in plan:
    print(row)
```

Ở đây phép nối chuỗi chỉ thêm tiền tố vào `SQL_DETAIL` do chương trình định nghĩa; các giá trị lọc vẫn được bind. Không ghép dữ liệu người dùng thành SQL để đọc kế hoạch.

Các tín hiệu thường gặp:

| Tín hiệu | Cách đọc |
|---|---|
| `SCAN` | Duyệt bảng hoặc chỉ mục; không tự kết luận là lỗi |
| `SEARCH ... USING INDEX` | Dùng chỉ mục để tìm một tập con |
| `USING COVERING INDEX` | Chỉ mục cung cấp đủ dữ liệu cho phần truy cập đó |
| `USE TEMP B-TREE FOR ORDER BY` | Cần cấu trúc tạm để sắp xếp |

`EXPLAIN QUERY PLAN` mô tả chiến lược, không cung cấp thời gian thực thi hay số dòng thực tế đã đọc. SQLite cảnh báo định dạng đầu ra có thể đổi giữa phiên bản. Không đưa nguyên chuỗi kế hoạch vào một assertion phải đúng trên mọi máy. Với năm dòng, lựa chọn quét có thể hợp lý; không ép dùng chỉ mục chỉ để đầu ra trông đẹp. Xem [tài liệu EXPLAIN QUERY PLAN](https://www.sqlite.org/eqp.html).

Quy trình đọc hợp lý:

1. Đối chiếu truy vấn, tham số và chỉ mục đang xét.
2. Xem điều kiện nào thực sự tham gia tìm kiếm.
3. Kiểm tra sắp xếp còn cần bước riêng không.
4. Quay lại hợp đồng đầu ra trước khi đánh giá cải thiện.

Thống kê phân bố dữ liệu cũng ảnh hưởng quyết định của planner. `ANALYZE` thu thập thống kê cho mục đích này; thời điểm và cách duy trì thống kê cần theo phiên bản và vận hành của hệ quản trị. Không cần chạy công việc bảo trì để chứng minh bài toán N+1 trên fixture nhỏ. Xem [ANALYZE](https://www.sqlite.org/lang_analyze.html).

## 8. Khi cần danh sách con: tải theo lô thay vì nối bằng mọi giá

Truy vấn tổng hợp phù hợp khi đầu ra là số đếm. Nếu cần từng đơn của các khách trong một trang, hãy cân nhắc hai bước:

1. Lấy đúng trang khách.
2. Lấy đơn cho những khách trong trang ấy, rồi nhóm trong Python.

Ví dụ chỉ lấy hai khách đầu và mã các đơn đã thanh toán của họ:

```python
def first_two_customers_with_paid_order_ids(db):
    parents = db.all(
        "SELECT id, name FROM customers ORDER BY id LIMIT ?",
        (2,),
    )
    if not parents:
        return []

    ids = [customer_id for customer_id, _ in parents]
    placeholders = ", ".join("?" for _ in ids)

    children = db.all(
        f"""
        SELECT customer_id, id
        FROM orders
        WHERE customer_id IN ({placeholders}) AND status = ?
        ORDER BY customer_id, id
        """,
        (*ids, "paid"),
    )

    grouped = {customer_id: [] for customer_id in ids}
    for customer_id, order_id in children:
        grouped[customer_id].append(order_id)

    return [
        (customer_id, name, grouped[customer_id])
        for customer_id, name in parents
    ]
```

Kết quả kỳ vọng:

```python
[
    (1, "An", [101, 103]),
    (2, "Bình", [104]),
]
```

Trong fixture, hàm có hai lời gọi đọc. Phần chuỗi được tạo động chỉ gồm dấu `?` và dấu phẩy; tất cả ID cùng trạng thái vẫn được truyền riêng. Nhánh rỗng không tạo truy vấn thứ hai.

Các giới hạn cần nhớ:

- Giới hạn số khách không tự giới hạn số đơn của từng khách. Khi quan hệ con lớn, cần hợp đồng phân trang con hoặc chỉ trả số tổng hợp.
- Một `JOIN` có thể lặp lại thông tin khách theo từng đơn. Nối hai quan hệ một-nhiều độc lập còn có thể nhân số dòng và làm sai tổng hợp.
- `LIMIT` đặt trực tiếp sau phép nối giới hạn số dòng nối, không nhất thiết giới hạn số khách. Vì vậy ví dụ lấy trang khách trước.
- `IN` không bảo đảm thứ tự theo danh sách ID đầu vào. Kết quả cuối ở đây theo `parents`, còn đơn theo `ORDER BY`.
- Nhiều câu đọc không mặc nhiên nhìn cùng trạng thái dữ liệu khi ứng dụng có cập nhật đồng thời. Cần xác định yêu cầu nhất quán và giao dịch tương ứng với backend.

Nếu tổng quát hóa tải theo lô, giới hạn số ID mỗi lô và tổng số tham số theo driver, engine và hợp đồng API. Không hard-code một con số giới hạn SQLite để dùng cho mọi bản dựng: giới hạn có thể thay đổi theo cấu hình và phiên bản. Xem [giới hạn tham số SQLite](https://www.sqlite.org/limits.html#max_variable_number).

Việc chọn một phép nối hay hai truy vấn theo lô nên dựa vào đầu ra cần dùng, số dòng trung gian và mức nhất quán cần thiết, không dựa vào mục tiêu máy móc “mọi endpoint phải đúng một SQL”.

## 9. Phân trang phải có thứ tự ổn định

Với danh sách dài, `LIMIT` giúp giới hạn số dòng trả về nhưng không bảo đảm toàn bộ công việc phía trước đều nhỏ. `OFFSET` còn phải bỏ qua các dòng trước trang cần lấy.

Khi duyệt tiếp theo một thứ tự cố định, có thể dùng **keyset pagination**: giữ khóa cuối trang trước và tìm các dòng nằm sau khóa đó. Ví dụ đã xem đơn 101 của An:

```python
next_paid_orders = con.execute(
    """
    SELECT id, created_at
    FROM orders
    WHERE customer_id = ?
      AND status = ?
      AND (created_at, id) > (?, ?)
    ORDER BY created_at, id
    LIMIT ?
    """,
    (1, "paid", "2025-01-01T09:00:00Z", 101, 2),
).fetchall()
# Kết quả kỳ vọng: [(103, "2025-01-03T09:00:00Z")]
```

Cặp `(created_at, id)` xử lý trường hợp trùng thời điểm, với hai cột đều không `NULL` trong fixture. Mốc trang kế tiếp phải lấy từ **dòng cuối thực sự trả về**, không cộng thời gian hoặc đoán ID kế tiếp.

Keyset cần chỉ mục thích hợp và không thuận tiện để nhảy trực tiếp đến một số trang tùy ý. Nó cũng không đóng băng dữ liệu giữa các lần người dùng gọi API; thay đổi khóa sắp xếp hoặc bộ lọc có thể làm thay đổi hành trình duyệt. Xem [ví dụ scrolling window của SQLite](https://www.sqlite.org/rowvalue.html#scrolling_window_queries).

## 10. Ghi theo lô và ranh giới giao dịch

Đoạn tạo fixture dùng `executemany` để biểu đạt nhiều lần chèn cùng mẫu. Điều đó không có nghĩa engine chỉ thực thi một câu chèn, cũng không phải một cam kết về số lượt trao đổi mạng trên các driver khác.

Khi cải thiện đường ghi, cần xét riêng:

- Số dòng trong một lô, bộ nhớ giữ lô và giới hạn driver.
- Chi phí duy trì các chỉ mục liên quan.
- Ranh giới giao dịch: thao tác nào bắt buộc cùng thành công hoặc cùng thất bại.
- Thời gian giữ giao dịch, không chỉ số câu SQL.

Không commit sau từng dòng chỉ để đơn giản hóa vòng lặp nếu toàn bộ nhóm là một đơn vị nghiệp vụ. Ngược lại, cũng không gom mọi tác vụ độc lập vào một giao dịch kéo dài không giới hạn. Với API Python dùng trong bài, commit và rollback được gọi tường minh khi `autocommit=False`. Tham khảo [executemany và quản lý giao dịch](https://docs.python.org/3.12/library/sqlite3.html#transaction-control).

Khi đã đọc xong toàn bộ các ví dụ dùng chung kết nối, việc dọn tài nguyên là:

```python
con.close()
```

Không dùng lại `con` sau bước này. Dữ liệu chỉ nằm trong cơ sở dữ liệu bộ nhớ của kết nối minh họa.

## 11. Đưa kết quả tối ưu vào ứng dụng Python

### 11.1. Ranh giới tầng truy cập dữ liệu

Hàm truy cập dữ liệu nên công bố rõ nó trả scalar, tuple, bản ghi hay đối tượng đã nạp quan hệ. Tránh để vòng lặp dựng phản hồi API hoặc render giao diện tự phát sinh truy vấn mà nơi gọi không nhận biết.

Trong ứng dụng dùng ORM, cần quan sát SQL thực tế khi truy cập thuộc tính quan hệ. Tải quan hệ bằng phép nối và tải quan hệ theo lô tương ứng với hai chiến lược đã học, nhưng cú pháp, thời điểm phát SQL và số câu cụ thể phụ thuộc ORM cùng phiên bản. Không suy ra “một lời gọi Python là một SQL”.

WSGI hay ASGI không tự sửa N+1. Đổi sang driver bất đồng bộ cũng không giảm số lần gọi được viết trong luồng xử lý. Sửa hình dạng truy cập dữ liệu trước, rồi mới xem xét các vấn đề điều phối tác vụ hoặc kết nối.

### 11.2. Kiểm tra đúng trước, ngân sách truy vấn sau

Với chức năng đếm đơn trong bài, một tiêu chí hồi quy gọn là:

- Kết quả đúng hoàn toàn với `EXPECTED_COUNTS`.
- Không mất khách không có đơn.
- Không đếm đơn chưa thanh toán hoặc đã hủy.
- Thứ tự theo `customer_id` được giữ.
- Số truy vấn đọc không tăng tuyến tính theo số khách.

Có thể đặt ngân sách cụ thể một truy vấn cho phiên bản tổng hợp. Với chiến lược tải theo lô, ngân sách phải tính cả truy vấn trang cha và số lô thực tế. Tách kiểm tra số câu truy vấn khỏi kiểm tra kế hoạch, bởi thay đổi cách thực thi hợp lệ trong engine không nhất thiết làm tăng số lời gọi ứng dụng.

Fixture nhỏ kiểm tra được tính đúng và cấu trúc lời gọi. Nó không đủ để kết luận hiệu quả về thời gian, phân bố dữ liệu, chi phí ghi hoặc sử dụng bộ nhớ trên một hệ thống lớn hơn. Không suy diễn một lần chạy nhanh của bộ dữ liệu này thành cam kết hiệu năng cho dịch vụ web.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Đưa `o.status = ?` xuống `WHERE` sau `LEFT JOIN` rồi thấy Chi biến mất | Dòng không có đơn mang các cột phải là `NULL`; bộ lọc sau nối loại dòng ấy, trái hợp đồng giữ mọi khách | Đặt bộ lọc đơn trong `ON` như mục 4.3; đối chiếu đủ ba khách và Chi có số đếm `0` |
| Dùng `COUNT(*)` trên phép nối và báo Chi có một đơn | Đếm dòng kết quả nối thay vì đếm khóa đơn không `NULL` | Dùng `COUNT(o.id)` trong báo cáo nối; giữ `COUNT(*)` khi thực sự đếm dòng của truy vấn trực tiếp trên `orders` |
| Thêm chỉ mục nhưng để nguyên một truy vấn con cho mỗi khách | Chỉ mục có thể đổi đường truy cập, không xóa cấu trúc `1 + N` lời gọi ở Python | Dùng tổng hợp cho số đếm hoặc tải theo lô cho danh sách con; kiểm tra riêng ngân sách lời gọi của chức năng |
| Đặt `LIMIT 2` ngay sau nối rồi cho rằng đã lấy đủ hai khách | Một khách có nhiều đơn có thể chiếm nhiều dòng nối; giới hạn dòng nối không phải giới hạn khách | Lấy trang cha trước như mục 8, rồi truy vấn con bằng ID đã bind; dựng đầu ra theo thứ tự trang cha |
| Ghép trực tiếp ID hoặc trạng thái vào SQL để tạo truy vấn lô | Dữ liệu lẫn vào cấu trúc câu lệnh, khó kiểm tra kiểu và không còn ranh giới tham số rõ ràng | Chỉ tạo chuỗi dấu `?` theo số ID; truyền `(*ids, "paid")` riêng; nếu không có cha thì trả `[]` trước bước lấy con |
| Khẳng định nhanh hơn vì thấy `USING INDEX`, hoặc assertion nguyên chuỗi kế hoạch | Kế hoạch không phải số đo thời gian; định dạng còn có thể đổi theo phiên bản, gây kiểm tra hồi quy mong manh | Kiểm tra kết quả và số lời gọi bằng dữ liệu kỳ vọng; dùng kế hoạch để giải thích đường truy cập, không gán tỷ lệ tăng tốc từ fixture năm đơn |

## Bài thực hành

Mỗi bài là một tình huống độc lập dựa trên fixture mục 3, không sửa dữ liệu cho bài sau. Hãy viết câu SQL, tham số và kết quả trên giấy hoặc trong bản nháp; không cần thực thi chương trình hay kết nối hệ thống khác. Khi tính lời gọi, chỉ tính các lần qua `ReadDB.all`, không tính tạo fixture.

1. **Cơ bản: truy vấn chi tiết vừa đủ.** Với `customer_id=2`, `status="paid"`, cần danh sách `(id, amount_vnd)` theo `id` tăng dần và tổng tiền tính từ danh sách ấy. Viết một câu SQL chỉ lấy hai cột cần dùng, tuple tham số, danh sách kết quả và tổng tiền đồng Việt Nam. Ngân sách là một lời gọi đọc.
2. **Biên: có khách nhưng không có đơn phù hợp.** Với `customer_id=3`, cần hai đầu ra độc lập: một scalar số đơn `paid` và một danh sách mã đơn `paid`. Viết hai câu SQL có tham số, nêu hình dạng kết quả `fetchall()` của từng câu và tổng số lời gọi nếu mỗi câu đi qua `ReadDB.all` một lần. Giải thích vì sao không có đơn không đồng nghĩa cả hai kết quả đều là `[]`.
3. **Tải theo lô ở trang cuối và trang rỗng.** Trang cha lấy `id > last_id`, theo `id`, tối đa hai khách; đầu ra mỗi khách là `(id, name, danh_sách_mã_đơn_paid)`. Với `last_id=2`, thiết kế hai bước đọc có nhánh dừng khi không có cha, nêu SQL/params, kết quả cuối và ngân sách lời gọi. Xét riêng `last_id=3`: kết quả và số lời gọi phải đổi ra sao? Không phát truy vấn con nếu trang cha rỗng.
4. **Tổng hợp: báo cáo có cả số đơn và tổng tiền.** Vẫn ba khách, năm đơn ban đầu, cần danh sách `(id, name, paid_count, paid_total_vnd)` theo `id`, giữ khách không có đơn và quy ước tổng tiền của khách ấy bằng `0`. Viết một truy vấn có tham số với ngân sách một lời gọi, liệt kê kết quả đầy đủ và ba tiêu chí nghiệm thu. Nêu liệu chỉ mục ở mục 6 có thay đổi ngân sách lời gọi này không và vì sao.

<details>
<summary>Đáp án gợi ý: 4 bài thực hành</summary>

### Bài 1

```python
sql = """
    SELECT id, amount_vnd
    FROM orders
    WHERE customer_id = ? AND status = ?
    ORDER BY id
"""
params = (2, "paid")
expected_rows = [(104, 150000)]
expected_total_vnd = 150000
```

Một lời gọi trả một dòng cần dùng. Đơn `105` của Bình mang trạng thái `cancelled` nên không tham gia; tổng có thể tính từ danh sách chi tiết vốn đã cần cho đầu ra, không cần thêm một lần đọc chỉ để cộng lại.

### Bài 2

```python
sql_count = """
    SELECT COUNT(*) FROM orders
    WHERE customer_id = ? AND status = ?
"""
sql_ids = """
    SELECT id FROM orders
    WHERE customer_id = ? AND status = ?
    ORDER BY id
"""
params = (3, "paid")
expected_count_rows = [(0,)]
expected_id_rows = []
```

Tổng cộng hai lời gọi theo đề bài. `COUNT(*)` không có `GROUP BY` tạo một dòng tổng hợp chứa `0` dù không tìm thấy đơn; truy vấn chi tiết thì không có dòng để trả. Scalar cần dùng là phần tử `[0][0]` của kết quả đếm, không phải độ dài danh sách kết quả đếm.

### Bài 3

Một hàm hoàn chỉnh cho luồng đọc này, dùng lớp `ReadDB` đã cho:

```python
def page_with_paid_ids(db, last_id):
    parents = db.all(
        "SELECT id, name FROM customers WHERE id > ? ORDER BY id LIMIT ?",
        (last_id, 2),
    )
    if not parents:
        return []
    ids = [customer_id for customer_id, _ in parents]
    placeholders = ", ".join("?" for _ in ids)
    children = db.all(
        f"""
        SELECT customer_id, id FROM orders
        WHERE customer_id IN ({placeholders}) AND status = ?
        ORDER BY customer_id, id
        """,
        (*ids, "paid"),
    )
    grouped = {customer_id: [] for customer_id in ids}
    for customer_id, order_id in children:
        grouped[customer_id].append(order_id)
    return [
        (customer_id, name, grouped[customer_id])
        for customer_id, name in parents
    ]
```

Với `last_id=2`, tham số trang cha là `(2, 2)`, con là `(3, "paid")`; kết quả `[(3, "Chi", [])]`, hai lời gọi. Trang có cha dù không có con nên vẫn phải đọc con để xác định danh sách. Với `last_id=3`, tham số cha là `(3, 2)`, kết quả `[]`, một lời gọi vì nhánh dừng chạy trước khi dựng truy vấn con. Không suy đoán trang cha rỗng chỉ vì kết quả con rỗng.

### Bài 4

```python
sql = """
    SELECT c.id, c.name,
           COUNT(o.id) AS paid_count,
           COALESCE(SUM(o.amount_vnd), 0) AS paid_total_vnd
    FROM customers AS c
    LEFT JOIN orders AS o
      ON o.customer_id = c.id AND o.status = ?
    GROUP BY c.id, c.name
    ORDER BY c.id
"""
params = ("paid",)
expected_rows = [
    (1, "An", 2, 300000),
    (2, "Bình", 1, 150000),
    (3, "Chi", 0, 0),
]
```

Ba tiêu chí: đủ ba khách theo đúng thứ tự; chỉ cộng và đếm đơn `paid` với Chi bằng `(0, 0)`; chỉ một lời gọi `ReadDB.all`. `LEFT JOIN` giữ khách, `COUNT(o.id)` bỏ giá trị nối thiếu và `COALESCE` thực hiện đúng quy ước tổng rỗng của đề. Chỉ mục có thể ảnh hưởng công việc bên trong engine nhưng không đổi một lời gọi do mã Python phát ra, nên ngân sách vẫn là một.

</details>

## Câu hỏi tự kiểm tra

Chỉ dùng dữ kiện của fixture, có thể giải bằng đọc mã và tính tay, không cần chạy câu lệnh.

1. Tính số lời gọi đọc của `paid_counts_naive` khi có ba khách và khi không có khách.
2. Nếu đưa `o.status = ?` trong truy vấn tổng hợp từ `ON` xuống `WHERE`, khách nào bị mất?
3. Nếu thay `COUNT(o.id)` bằng `COUNT(*)` ở truy vấn tổng hợp ban đầu, kết quả của Chi là bao nhiêu? Giải thích.
4. Viết kết quả danh sách mã đơn của An khi lọc `created_at >= 2025-01-02T00:00:00Z` và `created_at < 2025-01-04T00:00:00Z`, vẫn chỉ lấy `paid`.
5. Một màn hình chỉ cần biết có đơn đã thanh toán hay chưa. Chọn lấy mọi đơn, `COUNT(*)` hay `EXISTS`? Nêu lý do theo hợp đồng đầu ra.
6. Vì sao giới hạn hai khách trong chiến lược tải theo lô chưa đủ để cam kết bộ nhớ luôn nhỏ?
7. Có được dùng số dòng kết quả trả về Python làm số dòng DB đã quét không?
8. Chỉ mục được tạo thành công có chứng minh tốc độ đã cải thiện không? Cần thêm loại bằng chứng nào?

<details>
<summary>Đáp án gợi ý: 8 câu hỏi tự kiểm tra</summary>

1. Có ba khách: bốn lần gọi. Không có khách: một lần lấy danh sách rỗng, không có truy vấn con.
2. Chi bị mất vì không có dòng đơn thỏa điều kiện ở `WHERE`.
3. Một, vì phép nối vẫn giữ một dòng bên trái và `COUNT(*)` đếm dòng ấy.
4. Chỉ đơn `103`; đơn `102` nằm trong khoảng nhưng chưa thanh toán.
5. `EXISTS` diễn đạt đúng một giá trị có/không và không yêu cầu lấy dữ liệu chi tiết.
6. Một khách có thể có nhiều đơn; giới hạn cha không giới hạn tổng số con.
7. Không. Hai đại lượng mô tả hai việc khác nhau; truy vấn tổng hợp là ví dụ rõ nhất.
8. Chưa. Cần đối chiếu kết quả, xem kế hoạch và đánh giá chi phí thực tế trong bối cảnh phù hợp; không có số đo tốc độ trong bài này.

</details>

## Checklist trước khi xuất bản

- [ ] Ghi rõ tập khách, trạng thái được tính, cách xử lý khách không có đơn và thứ tự đầu ra trước khi đổi SQL.
- [ ] Giữ nguyên fixture ba khách, năm đơn và phân biệt kết quả kỳ vọng tĩnh với số đo thực nghiệm.
- [ ] Đối chiếu đủ `[(1, "An", 2), (2, "Bình", 1), (3, "Chi", 0)]` cho cả hai phiên bản đếm.
- [ ] Kiểm tra bộ lọc đơn nằm trong `ON` và dùng `COUNT(o.id)` khi báo cáo cần giữ khách không có đơn.
- [ ] Ghi riêng ngân sách bốn với một lời gọi của `ReadDB.all`; không ghi chúng là số I/O hoặc số dòng quét.
- [ ] Bind toàn bộ giá trị lọc và ID; chuỗi động của truy vấn lô chỉ chứa các placeholder do chương trình tạo.
- [ ] Chọn trang cha trước khi lấy con và dừng trước truy vấn con khi trang cha rỗng.
- [ ] Đảm bảo thứ tự keyset có khóa phân xử `id`, khoảng thời gian dùng cùng UTC và biên `[start, end)`.
- [ ] Giải thích chỉ mục ứng viên bằng điều kiện lọc/thứ tự; ghi nhận chi phí ghi và cột chưa được phủ thay vì tạo thêm chỉ mục vô điều kiện.
- [ ] Không assertion nguyên văn kế hoạch hoặc tuyên bố tỷ lệ tăng tốc từ fixture nhỏ; tách tính đúng, số lời gọi và đường truy cập.
- [ ] Chọn một luồng ví dụ độc lập hoặc luồng dùng chung kết nối; đóng kết nối đúng một lần ở cuối luồng đã chọn và không dùng lại sau đó.

## 12. Tổng kết

Một thứ tự xử lý thực dụng là:

```text
Chốt đầu ra đúng
→ nhận diện số lần gọi
→ giảm dữ liệu không cần
→ gộp tổng hợp hoặc tải theo lô
→ đề xuất chỉ mục theo truy vấn
→ đọc kế hoạch
→ giữ kiểm tra hồi quy
```

Trong fixture, cùng kết quả đếm đơn đã thanh toán được diễn đạt từ bốn lời gọi đọc thành một. Chỉ mục ghép giải quyết một câu hỏi khác: engine có đường truy cập phù hợp cho bộ lọc và thứ tự hay không. Kết hợp hai góc nhìn này giúp mã Python truy cập dữ liệu rõ ràng hơn, tránh tối ưu nhầm và tạo cơ sở để đánh giá hiệu năng có bằng chứng.

## Tài liệu tham khảo

1. [Python 3.12 — sqlite3: DB-API 2.0 interface for SQLite databases](https://docs.python.org/3.12/library/sqlite3.html). Tra cứu placeholder, `execute`, `executemany`, `fetchall`, đóng kết nối và quản lý giao dịch với `autocommit`.
2. [SQLite — SELECT](https://www.sqlite.org/lang_select.html). Tra cứu thứ tự xử lý phép nối, bộ lọc `WHERE`, tổng hợp, `ORDER BY` và giới hạn dòng bằng `LIMIT`.
3. [SQLite — Built-in Aggregate Functions](https://www.sqlite.org/lang_aggfunc.html). Đối chiếu `COUNT(X)`, `COUNT(*)` và kết quả `SUM` khi không có giá trị đầu vào.
4. [SQLite — Query Planning](https://www.sqlite.org/queryplanner.html). Tra cứu chỉ mục nhiều cột, chỉ mục phủ và quan hệ giữa tìm kiếm với sắp xếp.
5. [SQLite — EXPLAIN QUERY PLAN](https://www.sqlite.org/eqp.html). Đọc `SCAN`, `SEARCH`, chỉ mục phủ, bước sắp xếp tạm và cảnh báo định dạng đầu ra không ổn định.
