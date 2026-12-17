# Truy vấn có tham số và phòng tránh SQL injection

> **Trọng tâm bài học:** Tách mẫu SQL do ứng dụng kiểm soát khỏi mọi giá trị lấy từ CLI, API, tệp và tác vụ nền bằng cơ chế bind của driver. **Nguyên tắc cốt lõi:** Bind giá trị, giới hạn cấu trúc động bằng mẫu cố định hoặc allowlist đóng, đồng thời kiểm tra quyền truy cập và ngữ nghĩa của thao tác.

## Mục tiêu học tập

- Truyền giá trị bằng tham số thay vì đưa dữ liệu trực tiếp vào chuỗi SQL.
- Phân biệt giá trị được bind với tên bảng, tên cột và từ khóa SQL.
- Xử lý bộ lọc tùy chọn, danh sách `IN`, sắp xếp và tìm kiếm văn bản bằng cấu trúc truy vấn có kiểm soát.
- Kiểm chứng mã truy cập dữ liệu trong ứng dụng Python và phối hợp tham số hóa với phân quyền, kiểm tra đầu vào, quản lý giao dịch.

## 1. Ranh giới giữa câu lệnh và dữ liệu

Trong ứng dụng Python, câu lệnh SQL thường có hai nguồn thông tin rất khác nhau: cấu trúc truy vấn do lập trình viên thiết kế và dữ liệu đến từ người dùng, tệp nhập, hàng đợi hoặc dịch vụ khác. Giữ hai phần này tách biệt là nguyên tắc quan trọng khi kết nối cơ sở dữ liệu từ công cụ dòng lệnh, API web hay tác vụ nền.

Bài này dùng thư viện chuẩn `sqlite3` và cơ sở dữ liệu SQLite trong bộ nhớ. Các bảng và bản ghi đều là dữ liệu học tập cục bộ. Ví dụ chỉ minh họa cách triển khai phòng vệ; không cần máy chủ cơ sở dữ liệu, tài khoản thật hoặc dữ liệu sản xuất.

SQL injection là lỗi xảy ra khi dữ liệu không đáng tin bị diễn giải thành một phần cấu trúc của câu lệnh SQL. Về mặt thiết kế, vấn đề không nằm ở việc tên người dùng có ký tự nào, mà ở việc chương trình có trộn dữ liệu đó vào văn bản câu lệnh hay không.

Các cách tạo SQL bằng nối chuỗi, f-string, nội suy `%` hoặc `.format()` với dữ liệu đầu vào làm mờ ranh giới này. Không dùng các cách đó để chèn giá trị vào SQL. Tự thêm dấu nháy hoặc tự thay một số ký tự cũng không thay thế được tham số hóa: quy tắc biểu diễn chuỗi, kiểu dữ liệu và cú pháp phụ thuộc hệ quản trị và driver.

Với truy vấn có tham số, chương trình cung cấp riêng:

1. **Mẫu SQL:** cấu trúc truy vấn cố định hoặc được ghép từ các mảnh cú pháp do chương trình kiểm soát.
2. **Bộ tham số:** các giá trị mà driver sẽ bind vào vị trí tương ứng.

```mermaid
flowchart TD
    A["Dữ liệu từ CLI, API hoặc tác vụ nền"] --> B["Kiểm tra kiểu, phạm vi và quyền"]
    B --> C{"Đầu vào hợp lệ?"}
    C -->|Không| D["Trả lỗi có kiểm soát"]
    C -->|Có| E["Tạo bộ tham số giá trị"]
    F["Mẫu SQL và allowlist do ứng dụng sở hữu"] --> G["Driver nhận mẫu SQL và bộ tham số riêng"]
    E --> G
    G --> H["Cơ sở dữ liệu thực thi truy vấn"]
    H --> I["Kiểm tra kết quả và số bản ghi ảnh hưởng"]
```

Driver chịu trách nhiệm biểu diễn giá trị đúng theo giao thức và quy tắc của nó. Cách triển khai bên trong có thể khác nhau giữa các driver; điều cần giữ ở phía ứng dụng là hợp đồng API: mẫu câu lệnh và giá trị luôn được truyền tách biệt. Không phải mọi driver đều dùng cùng một cơ chế prepared statement phía máy chủ.

Dữ liệu đọc từ cơ sở dữ liệu cũng không tự trở thành đáng tin để ghép vào SQL về sau. Một tên khách hàng đã lưu từ trước vẫn phải được bind nếu tác vụ nền dùng nó làm giá trị truy vấn.

## 2. Bind giá trị với `sqlite3`

### 2.1. Placeholder theo vị trí

SQLite qua `sqlite3` hỗ trợ placeholder `?`. Truyền một sequence làm đối số thứ hai của `execute()`:

```python
row = conn.execute(
    "SELECT id, name FROM customers WHERE name = ?",
    (customer_name,),
).fetchone()
```

Ở đây:

- `?` là placeholder, không phải giá trị văn bản.
- `(customer_name,)` là tuple một phần tử. Dấu phẩy là bắt buộc để tạo tuple.
- Thứ tự phần tử phải trùng thứ tự placeholder.
- Không đặt placeholder trong dấu nháy SQL. Driver sẽ xử lý cách biểu diễn giá trị, kể cả chuỗi và số.

Một chuỗi đơn lẻ không phải bộ tham số một phần tử phù hợp: nó là sequence các ký tự. Dùng tuple hoặc list có cấu trúc rõ ràng.

### 2.2. Placeholder theo tên

Với truy vấn có nhiều tham số, tên có thể giúp mã dễ đọc:

```python
rows = conn.execute(
    """
    SELECT id, name, city
    FROM customers
    WHERE city = :city AND id >= :minimum_id
    ORDER BY id
    """,
    {"city": "Huế", "minimum_id": 1},
).fetchall()
```

Trong SQL dùng `:city`; trong dictionary dùng khóa `"city"`, không có dấu hai chấm. Chọn một phong cách nhất quán cho mỗi câu lệnh, tránh trộn các kiểu placeholder.

Tham số hóa áp dụng cho mọi giá trị của `SELECT`, `INSERT`, `UPDATE` và `DELETE`, không chỉ cho ô tìm kiếm trên giao diện. Các giá trị lấy từ biến môi trường, đối số CLI, webhook hay công việc nền cũng cần cùng cách xử lý.

## 3. Ví dụ hoàn chỉnh: danh bạ khách hàng cục bộ

Đoạn mã sau chỉ tạo SQLite trong bộ nhớ, thêm ba bản ghi bình thường, tra cứu và cập nhật một bản ghi đã xác định. Khi kết nối đóng, dữ liệu của ví dụ không còn tồn tại.

```python
import sqlite3


def main() -> None:
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row

    try:
        # Cấu trúc bảng là SQL cố định do ứng dụng sở hữu.
        conn.execute(
            """
            CREATE TABLE customers (
                id INTEGER PRIMARY KEY,
                name TEXT NOT NULL,
                city TEXT NOT NULL
            )
            """
        )

        records = [
            (1, "Mai", "Huế"),
            (2, "O'Neil", "Đà Nẵng"),
            (3, "Lan", "Huế"),
        ]
        with conn:
            conn.executemany(
                "INSERT INTO customers (id, name, city) VALUES (?, ?, ?)",
                records,
            )

        # Dấu nháy đơn là một phần bình thường của tên, không phải cú pháp SQL.
        target_name = "O'Neil"
        customer = conn.execute(
            "SELECT id, name, city FROM customers WHERE name = ?",
            (target_name,),
        ).fetchone()

        if customer is None:
            print("Không tìm thấy khách hàng")
            return

        print(dict(customer))

        with conn:
            cursor = conn.execute(
                "UPDATE customers SET city = ? WHERE id = ?",
                ("Hội An", customer["id"]),
            )
            if cursor.rowcount != 1:
                raise RuntimeError("Số bản ghi cập nhật không như dự kiến")

        updated = conn.execute(
            "SELECT id, name, city FROM customers WHERE id = ?",
            (customer["id"],),
        ).fetchone()
        print(dict(updated))
    finally:
        conn.close()


if __name__ == "__main__":
    main()
```

Kết quả mong đợi:

```text
{'id': 2, 'name': "O'Neil", 'city': 'Đà Nẵng'}
{'id': 2, 'name': "O'Neil", 'city': 'Hội An'}
```

Điểm cần nhận ra không phải là thao tác sửa chuỗi tên. Chương trình **không sửa tên trước khi lưu hoặc tra cứu**. Nó giữ nguyên dữ liệu và truyền dữ liệu qua kênh tham số.

Trong ví dụ, `with conn:` dùng cơ chế giao dịch mặc định của kết nối `sqlite3`: commit giao dịch đang mở nếu khối thành công, rollback nếu có ngoại lệ. Khối này không tự đóng kết nối nên vẫn có `finally: conn.close()`. Khi ứng dụng cấu hình chế độ giao dịch khác, cần kiểm tra lại ý nghĩa của context manager theo cấu hình đó. Giao dịch giúp duy trì tính nhất quán, không thay thế tham số hóa.

Trong dịch vụ web hoặc tác vụ nền, đặt cách thực thi truy vấn an toàn tại lớp truy cập dữ liệu để mọi đường gọi dùng chung. Không chỉ sửa ở lớp nhận HTTP rồi để mã nhập CSV hoặc job định kỳ tự tạo SQL theo cách khác.

### Phân tích thiết kế và trường hợp biên

1. **Tách dữ liệu khỏi mẫu ở mọi thao tác:** `executemany()`, truy vấn theo tên và lệnh cập nhật đều nhận giá trị riêng. Tên `O'Neil` là dữ liệu bình thường được giữ nguyên, không cần tự thêm hoặc xóa dấu nháy.
2. **Dùng mã bản ghi sau khi tra cứu:** Lệnh cập nhật dùng `id` khóa chính thay vì tên hiển thị có thể trùng. Nếu nghiệp vụ cho phép nhiều khách hàng trùng tên, cần yêu cầu chọn một mã cụ thể hoặc liệt kê các kết quả trước khi cập nhật; `fetchone()` không giải quyết tính duy nhất của tên.
3. **Kiểm soát giao dịch và tài nguyên riêng:** `with conn:` quản lý commit/rollback theo chế độ giao dịch đã mô tả, còn `finally` đóng kết nối kể cả khi lỗi. `rowcount` phải bằng `1` theo hợp đồng cập nhật một khách hàng; trường hợp khác phát sinh lỗi và rollback thay vì báo thành công.
4. **Cô lập ví dụ:** SQLite `:memory:` giúp sản phẩm mẫu tự chứa, không có cấu hình kết nối bên ngoài và không để lại dữ liệu sau khi đóng. Khi đưa vào ứng dụng thật, giữ nguyên hợp đồng bind nhưng cấu hình kết nối, giao dịch và quyền theo driver được chọn.

**Nhánh không tìm thấy:** Với đầu vào tên bình thường `"Bình"`, `fetchone()` trả `None`; chương trình in `Không tìm thấy khách hàng`, không thực hiện cập nhật và vẫn đóng kết nối qua `finally`. Nhánh này khác lỗi dữ liệu hoặc lỗi giao dịch và cần có kết quả rõ ràng cho bên gọi.

## 4. Giá trị không phải tên cột hoặc từ khóa

Placeholder đại diện cho **giá trị**, không phải cho một đoạn cú pháp SQL tùy ý.

| Thành phần cần thay đổi | Cách xử lý phù hợp |
| --- | --- |
| Tên khách hàng, mã bản ghi, ngày, trạng thái | Bind bằng placeholder |
| Giá trị giới hạn số dòng, nếu driver/hệ quản trị hỗ trợ vị trí đó | Kiểm tra phạm vi rồi bind |
| Tên bảng hoặc tên cột | Ưu tiên mẫu cố định hoặc ánh xạ từ allowlist do ứng dụng sở hữu |
| Chiều sắp xếp `ASC`/`DESC` | Chọn từ các hằng số đã định nghĩa |
| Toán tử hoặc cả mệnh đề `WHERE` | Chọn một mẫu truy vấn hợp lệ; không nhận SQL thô từ người dùng |

Không thể dùng placeholder để “chọn cột sắp xếp” theo nghĩa thay đổi định danh. Ở vị trí mà hệ quản trị chấp nhận một biểu thức giá trị, nó có thể chỉ trở thành giá trị hằng và không sắp xếp theo cột mong muốn.

### Sắp xếp bằng ánh xạ đóng

Hàm dưới đây dùng bảng `customers` của ví dụ trước. Bên gọi chỉ được chọn khóa của hai dictionary. Văn bản thực sự đưa vào cấu trúc SQL luôn lấy từ các hằng số bên trong ứng dụng.

```python
SORT_COLUMNS = {
    "name": "name",
    "city": "city",
}
SORT_DIRECTIONS = {
    "ascending": "ASC",
    "descending": "DESC",
}


def list_customers(conn, city, sort_key="name", direction="ascending"):
    if sort_key not in SORT_COLUMNS:
        raise ValueError("Tiêu chí sắp xếp không được hỗ trợ")
    if direction not in SORT_DIRECTIONS:
        raise ValueError("Chiều sắp xếp không được hỗ trợ")

    column_sql = SORT_COLUMNS[sort_key]
    direction_sql = SORT_DIRECTIONS[direction]
    sql = (
        "SELECT id, name, city FROM customers WHERE city = ? "
        f"ORDER BY {column_sql} {direction_sql}, id ASC"
    )
    return conn.execute(sql, (city,)).fetchall()
```

f-string trong ví dụ chỉ ghép **định danh và từ khóa từ allowlist cố định**, không ghép dữ liệu của `city` hay văn bản tùy ý từ bên gọi. Cách an toàn này khác với nội suy dữ liệu vào SQL. Nếu dictionary được xây từ dữ liệu người dùng, ranh giới tin cậy đã mất.

Với số lựa chọn nhỏ, có thể ánh xạ trực tiếp mỗi lựa chọn sang toàn bộ mẫu SQL để giảm lượng ghép chuỗi. Với yêu cầu định danh phức tạp, dùng API dành riêng cho định danh của driver hoặc biểu thức của query builder, đồng thời vẫn giới hạn lựa chọn theo quyền của ứng dụng.

## 5. Bộ lọc linh hoạt nhưng cấu trúc vẫn có kiểm soát

### 5.1. Ghép các mảnh điều kiện cố định

Một API có thể hỗ trợ lọc theo thành phố, tên hoặc cả hai. Không cần nhận cả mệnh đề SQL từ client. Chương trình tự chọn các mảnh SQL cố định và tích lũy tham số theo đúng thứ tự:

```python

def find_customers(conn, *, city=None, name=None, limit=20):
    if type(limit) is not int or not 1 <= limit <= 100:
        raise ValueError("limit phải là số nguyên từ 1 đến 100")

    conditions = []
    parameters = []

    if city is not None:
        conditions.append("city = ?")
        parameters.append(city)
    if name is not None:
        conditions.append("name = ?")
        parameters.append(name)

    sql = "SELECT id, name, city FROM customers"
    if conditions:
        sql += " WHERE " + " AND ".join(conditions)
    sql += " ORDER BY id LIMIT ?"
    parameters.append(limit)

    return conn.execute(sql, parameters).fetchall()
```

`conditions` chỉ chứa những mảnh cú pháp viết sẵn. Kiểm tra giới hạn số dòng giúp kiểm soát tài nguyên và hành vi API, còn bind bảo đảm giá trị không trở thành cú pháp. Đây là hai trách nhiệm bổ sung cho nhau.

Hàm trên coi `None` là “không áp dụng bộ lọc”. Nếu API cần phân biệt “không có bộ lọc” với “lọc bản ghi có giá trị SQL NULL”, hãy biểu diễn hai ý định riêng biệt, chẳng hạn bằng một cờ lọc đã kiểm tra.

### 5.2. Một danh sách không phải một giá trị vô hướng

Với `sqlite3`, một placeholder không tự mở rộng thành nhiều phần tử của `IN`. Truyền chuỗi các mã phân cách bằng dấu phẩy cũng không tạo ra một danh sách SQL.

Có thể tạo số lượng placeholder dựa trên độ dài danh sách, rồi bind từng phần tử. Chỉ dấu `?` được tạo ra trong cấu trúc; các mã vẫn nằm trong bộ tham số:

```python

def get_customers_by_ids(conn, ids):
    # Hàm nhận list/tuple hữu hạn để kiểm tra trước khi dựng truy vấn.
    if not isinstance(ids, (list, tuple)):
        raise ValueError("ids phải là list hoặc tuple")
    if len(ids) > 50:
        raise ValueError("Chỉ tra cứu tối đa 50 mã mỗi lần")
    if any(type(value) is not int or value <= 0 for value in ids):
        raise ValueError("Mã khách hàng phải là số nguyên dương")
    if not ids:
        return []

    placeholders = ", ".join("?" for _ in ids)
    sql = (
        "SELECT id, name, city FROM customers "
        f"WHERE id IN ({placeholders}) ORDER BY id"
    )
    return conn.execute(sql, tuple(ids)).fetchall()
```

Hành vi danh sách rỗng được quyết định trước khi gọi cơ sở dữ liệu. Giới hạn 50 là quy tắc của ví dụ, giúp tránh tạo câu lệnh quá lớn; hệ quản trị còn có giới hạn riêng về số tham số. Với khối lượng lớn hơn, chọn thiết kế xử lý theo lô hoặc khả năng chuyên biệt của driver thay vì tăng không giới hạn.

## 6. Những trường hợp bind đúng nhưng vẫn cần hiểu ngữ nghĩa

### 6.1. `NULL` khác giá trị thông thường

`None` được `sqlite3` chuyển thành SQL `NULL`. Tuy nhiên, điều kiện so sánh bằng với `NULL` không hoạt động như so sánh bằng hai chuỗi. Để lọc giá trị thiếu, dùng mảnh SQL cố định `IS NULL`; để lọc theo một giá trị cụ thể, dùng `= ?` và bind giá trị đó.

Tương tự, bind không biến kiểu dữ liệu không hợp lệ thành dữ liệu hợp lệ. API vẫn cần kiểm tra số lượng, phạm vi số, độ dài văn bản, định dạng ngày và các quy tắc nghiệp vụ trước khi ghi dữ liệu.

### 6.2. Tìm kiếm `LIKE` có ký tự đại diện

Bind một chuỗi vào `LIKE` giữ chuỗi đó ở vị trí giá trị. Nhưng `%` và `_` vẫn có ý nghĩa ký tự đại diện **bên trong mẫu `LIKE`**. Đây là vấn đề ngữ nghĩa tìm kiếm, không phải lý do bỏ tham số hóa.

Nếu yêu cầu là tìm chuỗi con theo nghĩa đen, hãy xử lý ký tự đại diện rồi bind cả mẫu. Ví dụ dưới đây dành cho SQLite và dùng `!` làm ký tự escape:

```python

def literal_contains_pattern(text):
    escaped = text.replace("!", "!!")
    escaped = escaped.replace("%", "!%").replace("_", "!_")
    return "%" + escaped + "%"


def search_customer_names(conn, term):
    if not isinstance(term, str) or not 1 <= len(term) <= 80:
        raise ValueError("Từ tìm kiếm phải dài từ 1 đến 80 ký tự")
    return conn.execute(
        """
        SELECT id, name, city
        FROM customers
        WHERE name LIKE ? ESCAPE '!'
        ORDER BY id
        LIMIT 20
        """,
        (literal_contains_pattern(term),),
    ).fetchall()
```

Phải escape chính `!` trước, sau đó mới escape `%` và `_`. Việc nối `%` ở đây chỉ tạo **giá trị của mẫu tìm kiếm**, không tạo SQL. Cách xử lý Unicode, hoa/thường và chỉ mục của `LIKE` còn phụ thuộc cơ sở dữ liệu; cần xác định yêu cầu tìm kiếm tiếng Việt riêng thay vì mặc định mọi hệ quản trị giống nhau.

### 6.3. Ràng buộc truy cập không xuất hiện tự động

Một truy vấn có tham số vẫn có thể lấy nhầm bản ghi nếu thiếu điều kiện phân quyền. Trong hệ thống nhiều tổ chức, mẫu truy vấn phải chứa cả mã tổ chức được xác định từ danh tính đã xác thực và mã bản ghi. Cả hai đều được bind; mã tổ chức không được tin chỉ vì client đã gửi lên.

Tương tự, tham số hóa không ngăn một lệnh cập nhật hợp lệ nhưng thiếu điều kiện chọn bản ghi. Với thao tác ghi, cần kiểm tra phạm vi `WHERE`, quyền người gọi, giao dịch và số bản ghi ảnh hưởng theo quy tắc nghiệp vụ.

## 7. Chuyển sang driver khác và ORM

### 7.1. Không sao chép placeholder giữa các driver

Ký hiệu placeholder thuộc API của driver, không phải quy ước chung của Python.

| Công cụ | Mẫu bind thường dùng | Điều cần giữ |
| --- | --- | --- |
| `sqlite3` | `?` với sequence, hoặc `:name` với mapping | Giá trị truyền ở đối số thứ hai |
| Psycopg cho PostgreSQL | `%s` với sequence, hoặc `%(name)s` với mapping | Không tự áp dụng phép `%` của Python lên mẫu SQL |
| SQLAlchemy Core với `text()` | `:name` và dictionary tham số | Không nội suy dữ liệu vào chuỗi trước khi tạo `text()` |

Đọc tài liệu đúng driver đang sử dụng, kể cả driver bất đồng bộ. Không thay placeholder bằng thao tác thay chuỗi thủ công khi chuyển từ SQLite sang PostgreSQL hoặc MySQL.

Ví dụ dưới đây giả định `pg_conn` là kết nối Psycopg do ứng dụng đã tạo; bản thân đoạn mã không cấu hình hoặc mở kết nối tới máy chủ:

```python
with pg_conn.cursor() as cursor:
    cursor.execute(
        "SELECT id, name FROM customers WHERE city = %s AND id >= %s",
        ("Huế", 1),
    )
    rows = cursor.fetchall()
```

Không đặt `%s` trong dấu nháy, và không dùng f-string để thay nó bằng dữ liệu. Không giả định kiểu Python nào cũng có adapter sẵn; kiểu phức tạp cần được driver hỗ trợ hoặc chuyển đổi theo cơ chế chính thức.

### 7.2. ORM hỗ trợ bind nhưng SQL thô vẫn cần được chăm sóc

Các API biểu thức của ORM thường tạo bind parameter cho giá trị. Tuy nhiên, ORM không bảo vệ một chuỗi SQL đã bị trộn dữ liệu trước khi truyền vào nó.

Ví dụ SQLAlchemy theo kiểu API 2.x, với `engine` đã được ứng dụng cấu hình:

```python
from sqlalchemy import text

statement = text(
    "SELECT id, name FROM customers WHERE city = :city ORDER BY id"
)
with engine.connect() as connection:
    rows = connection.execute(statement, {"city": "Huế"}).mappings().all()
```

`text()` không phải bộ lọc biến một chuỗi SQL bất kỳ thành an toàn. Sự an toàn ở đây đến từ mẫu cố định và dictionary tham số riêng. Với tên cột động hoặc danh sách động, ưu tiên API biểu thức có hỗ trợ cấu trúc đó; không giả định dictionary giá trị có thể thay thế định danh.

Các hàm chạy kịch bản SQL nhiều lệnh, chẳng hạn `sqlite3.executescript()`, không phải chỗ để đưa dữ liệu người dùng vào. Dùng chúng cho kịch bản cố định do ứng dụng sở hữu; dùng `execute()` hoặc `executemany()` với tham số cho dữ liệu.

## 8. Đưa nguyên tắc vào quá trình phát triển

### Kiểm tra mã truy cập dữ liệu

Khi rà soát một hàm repository hoặc service, lần theo nguồn của cả mẫu SQL lẫn tham số:

- Mọi giá trị có đi qua cơ chế bind của driver không?
- Có đoạn SQL nào được tạo từ đầu vào của CLI, HTTP, tệp hoặc dữ liệu đã lưu không?
- Các mảnh cú pháp động có xuất phát hoàn toàn từ allowlist do mã nguồn sở hữu không?
- Bộ lọc phân quyền và điều kiện ghi dữ liệu có đầy đủ không?
- Danh sách rỗng, giá trị thiếu và số lượng tham số có hành vi rõ ràng không?
- Có đường gọi SQL thô nào bỏ qua quy ước của lớp truy cập dữ liệu không?

Không chỉ tìm từ khóa trong controller. Một giá trị có thể đi qua nhiều lớp trước khi tới driver, hoặc được đọc lại bởi worker nền sau khi API đã lưu nó.

### Các lớp phòng vệ bổ sung

| Lớp | Vai trò | Không thay thế được |
| --- | --- | --- |
| Bind tham số | Giữ giá trị tách khỏi cấu trúc SQL | Phân quyền và quy tắc nghiệp vụ |
| Kiểm tra đầu vào | Bảo đảm kiểu, phạm vi, kích thước phù hợp | Bind tham số |
| Allowlist cấu trúc | Giới hạn tên cột, chiều sắp xếp, chế độ truy vấn | Bind các giá trị đi kèm |
| Quyền cơ sở dữ liệu tối thiểu | Thu hẹp những thao tác tài khoản ứng dụng được làm | Thiết kế truy vấn đúng |
| Giao dịch và ràng buộc dữ liệu | Bảo đảm tính nhất quán, uniqueness, khóa ngoại | Ranh giới câu lệnh/dữ liệu |
| Giới hạn kết quả và thời gian | Kiểm soát chi phí tài nguyên | Kiểm tra quyền đọc |

Ứng dụng web không nên hiển thị nguyên văn lỗi SQL, chuỗi kết nối hoặc giá trị nhạy cảm cho client. Trả thông báo phù hợp và lưu thông tin chẩn đoán cần thiết ở nơi được kiểm soát. Khi ghi log, có thể ghi mã truy vấn và thời gian xử lý; không ghép tham số vào SQL chỉ để tạo một chuỗi log “giống câu lệnh thật”, và tránh lưu dữ liệu cá nhân không cần thiết.

### Kiểm thử bằng dữ liệu bình thường

Dùng fixture SQLite cục bộ như phần 3, chỉ với bản ghi học tập:

| Tình huống | Kết quả cần xác nhận |
| --- | --- |
| Tra cứu tên `Mai` | Trả đúng bản ghi có tên đó |
| Tra cứu tên `O'Neil` | Tên được giữ nguyên và so khớp đúng |
| Tra cứu một tên bình thường chưa có | Kết quả rỗng, không có lỗi biểu diễn chuỗi |
| Lọc thành phố `Huế` | Chỉ trả các bản ghi thuộc thành phố này |
| Tra cứu danh sách `[1, 3]` | Trả hai bản ghi tương ứng, thứ tự theo `id` |
| Danh sách mã rỗng | Trả `[]` theo hợp đồng hàm |
| `limit` bằng `0` hoặc quá `100` | Bị từ chối trước khi thực thi truy vấn |
| Chọn khóa sắp xếp ngoài allowlist | Bị từ chối, không đưa khóa đó vào cấu trúc SQL |

Kiểm thử kết quả bằng dữ liệu bình thường là cần thiết nhưng chưa đủ để chứng minh cách tạo truy vấn đúng. Trong unit test của lớp truy cập dữ liệu, có thể dùng đối tượng giả ghi nhận lời gọi để xác nhận `execute()` nhận hai thành phần tách biệt: mẫu có placeholder và bộ tham số đúng thứ tự. Với danh sách `IN`, xác nhận số placeholder bằng số phần tử sau kiểm tra đầu vào.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Chèn giá trị đầu vào vào chuỗi SQL bằng nội suy hoặc tự sửa dấu nháy | Trộn ranh giới dữ liệu và cú pháp; cách xử lý chuỗi phụ thuộc driver và không bảo đảm truy vấn đúng | Giữ mẫu SQL riêng, truyền mọi giá trị qua đối số tham số của `execute()` hoặc `executemany()`; không tự escape giá trị SQL |
| Truyền chuỗi trực tiếp khi chỉ có một placeholder | Chuỗi là sequence ký tự, dễ gây lỗi số lượng tham số thay vì một giá trị | Dùng tuple một phần tử `(customer_name,)` hoặc list `[customer_name]` |
| Đặt placeholder trong dấu nháy SQL hoặc chép placeholder của driver khác | Placeholder có thể bị coi là văn bản hoặc không khớp API, dẫn tới lỗi bind | Dùng đúng `?` hoặc `:name` của `sqlite3`, không bọc nháy; khi đổi driver, đối chiếu quy ước bind chính thức |
| Dùng tham số giá trị để chọn tên cột hoặc chiều sắp xếp | Tham số không thay thế định danh; kết quả có thể không theo thứ tự mong muốn hoặc câu lệnh không hợp lệ | Ánh xạ khóa công khai sang cột và chiều cố định như phần 4; từ chối khóa không được hỗ trợ trước khi thực thi |
| Truyền một list vào một placeholder của `IN`, hoặc không định nghĩa danh sách rỗng | Driver không tự mở rộng list thành các giá trị riêng; có thể lỗi kiểu hoặc sai hợp đồng hàm | Kiểm tra loại và số phần tử, trả `[]` cho danh sách rỗng, tạo đúng số dấu `?` rồi bind từng phần tử như phần 5.2 |
| Dùng so sánh bằng để tìm giá trị SQL `NULL` | So sánh với `NULL` không cho kết quả đúng như so sánh hai chuỗi, nên lọc thiếu dữ liệu | Tách ý định không lọc và lọc giá trị thiếu; chọn mảnh cố định `IS NULL` cho ý định thứ hai |
| Bind `LIKE` rồi mặc định `%` và `_` được tìm như ký tự thường | Bind bảo vệ vị trí giá trị, không thay đổi quy tắc ký tự đại diện của `LIKE`; kết quả có thể rộng hơn yêu cầu | Với tìm kiếm nghĩa đen, escape ký tự escape trước, tiếp đến `%` và `_`, sau đó bind mẫu với `ESCAPE '!'` như phần 6.2 |
| Truy vấn đã bind nhưng thiếu phạm vi tổ chức hoặc bỏ qua số dòng cập nhật | Tham số hóa không tự phân quyền và không bảo đảm thao tác chỉ ảnh hưởng bản ghi dự kiến | Lấy tổ chức từ ngữ cảnh xác thực, bind cùng mã bản ghi; kiểm tra quyền, điều kiện `WHERE`, giao dịch và số dòng theo hợp đồng |

## Bài thực hành

Mỗi bài độc lập, chỉ dùng dữ liệu học tập trong SQLite `:memory:` hoặc đối tượng giả; không dùng dịch vụ hay tài khoản bên ngoài. Với bài 1–3, tạo lại riêng bảng `customers(id INTEGER PRIMARY KEY, name TEXT NOT NULL, city TEXT NOT NULL)`, đặt `row_factory=sqlite3.Row` và nạp ba bản ghi ban đầu của phần 3: `(1, "Mai", "Huế")`, `(2, "O'Neil", "Đà Nẵng")`, `(3, "Lan", "Huế")`. Không áp dụng lần cập nhật thành phố của sản phẩm mẫu vào fixture của bài tập.

1. **Tra cứu cơ bản có kiểm tra kiểu.** Viết `find_customer_by_id(conn, customer_id)` bằng mẫu SQL cố định. Đầu vào `2` phải trả bản ghi `id=2`, `9` trả `None`; `0` và `True` đều gây `ValueError` trước khi truy vấn. Đầu ra nộp gồm hàm và bảng kết quả của bốn đầu vào này.
2. **Lọc bằng tham số theo tên.** Viết `find_customers_by_city_and_name(conn, city, name)` để lọc đồng thời hai trường bằng mapping tham số, sắp xếp theo `id`. Với `("Huế", "Lan")` chỉ có `id=3`; với `("Huế", "Mai")` chỉ có `id=1`; với `("Huế", "Bình")` trả list rỗng. Nộp hàm và danh sách mã của ba kết quả, không sửa fixture.
3. **Mở rộng sắp xếp có kiểm soát.** Dựa trên hợp đồng `list_customers()` ở phần 4, tạo phiên bản độc lập nhận thêm khóa sắp xếp `"id"`, giữ hai khóa cũ và hai chiều cũ. Với `city="Huế"`, `sort_key="id"`, `direction="descending"`, danh sách mã phải là `[3, 1]`. Khóa bình thường nhưng không được hỗ trợ `"birthday"` hoặc chiều `"reverse"` phải gây `ValueError`; nộp hàm với allowlist đầy đủ và ba kết quả tương ứng.
4. **Kiểm chứng hợp đồng của lớp truy cập dữ liệu.** Dùng `find_customers()` ở phần 5.1 cùng một đối tượng kết nối giả ghi nhận lời gọi, không mở cơ sở dữ liệu. Với `city="Huế"`, `name="Lan"`, `limit=10`, xác nhận SQL chứa hai điều kiện cố định và `LIMIT ?`, còn tham số là `("Huế", "Lan", 10)` theo đúng thứ tự. Thêm hai ca: không có bộ lọc với `limit=5` phải chỉ bind `(5,)`; `limit=0` phải gây `ValueError` và không có lời gọi `execute()`. Nộp lớp giả, các assertion và giải thích giới hạn của phép kiểm tra này.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

### Bài 1

```python
def find_customer_by_id(conn, customer_id):
    if type(customer_id) is not int or customer_id <= 0:
        raise ValueError("Mã khách hàng phải là số nguyên dương")
    return conn.execute(
        "SELECT id, name, city FROM customers WHERE id = ?",
        (customer_id,),
    ).fetchone()
```

| Đầu vào | Kết quả mong đợi |
| --- | --- |
| `2` | Bản ghi `{'id': 2, 'name': "O'Neil", 'city': 'Đà Nẵng'}` khi đổi Row sang dict |
| `9` | `None`, vì không có mã tương ứng |
| `0` | `ValueError`, vì không phải mã dương |
| `True` | `ValueError`, vì hợp đồng yêu cầu đúng kiểu `int`, không nhận `bool` |

Tuple có dấu phẩy bảo đảm mã được truyền như một giá trị. Dùng `type(value) is int` ở đây là lựa chọn có chủ đích vì `bool` là lớp con của `int` trong Python.

### Bài 2

```python
def find_customers_by_city_and_name(conn, city, name):
    return conn.execute(
        """
        SELECT id, name, city
        FROM customers
        WHERE city = :city AND name = :name
        ORDER BY id
        """,
        {"city": city, "name": name},
    ).fetchall()
```

Ba danh sách mã lần lượt là `[3]`, `[1]`, `[]`. Tên trong mapping khớp placeholder nhưng không chứa dấu hai chấm; hai giá trị đều được bind, không tham gia tạo cấu trúc SQL.

### Bài 3

```python
SORT_COLUMNS = {"name": "name", "city": "city", "id": "id"}
SORT_DIRECTIONS = {"ascending": "ASC", "descending": "DESC"}


def list_customers(conn, city, sort_key="name", direction="ascending"):
    if sort_key not in SORT_COLUMNS:
        raise ValueError("Tiêu chí sắp xếp không được hỗ trợ")
    if direction not in SORT_DIRECTIONS:
        raise ValueError("Chiều sắp xếp không được hỗ trợ")

    column_sql = SORT_COLUMNS[sort_key]
    direction_sql = SORT_DIRECTIONS[direction]
    sql = (
        "SELECT id, name, city FROM customers WHERE city = ? "
        f"ORDER BY {column_sql} {direction_sql}, id ASC"
    )
    return conn.execute(sql, (city,)).fetchall()
```

Ca hợp lệ trả mã `[3, 1]`; hai ca không được hỗ trợ đều gây `ValueError` trước `execute()`. Chỉ thêm ánh xạ `"id": "id"` do chương trình sở hữu, không mở đường cho tên cột tùy ý. Các chuỗi được ghép vào cấu trúc đều lấy từ hai dictionary cố định, còn `city` vẫn được bind.

### Bài 4

Đoạn sau dùng hàm `find_customers()` đã định nghĩa ở phần 5.1; đối tượng giả chỉ ghi nhận hợp đồng gọi hàm và trả list rỗng.

```python
class RecordingConnection:
    def __init__(self):
        self.calls = []

    def execute(self, sql, parameters):
        self.calls.append((sql, tuple(parameters)))
        return self

    def fetchall(self):
        return []


recording = RecordingConnection()
assert find_customers(recording, city="Huế", name="Lan", limit=10) == []
assert recording.calls == [
    (
        "SELECT id, name, city FROM customers "
        "WHERE city = ? AND name = ? ORDER BY id LIMIT ?",
        ("Huế", "Lan", 10),
    )
]

unfiltered = RecordingConnection()
find_customers(unfiltered, limit=5)
assert unfiltered.calls == [
    ("SELECT id, name, city FROM customers ORDER BY id LIMIT ?", (5,))
]

invalid = RecordingConnection()
try:
    find_customers(invalid, limit=0)
except ValueError:
    pass
else:
    raise AssertionError("limit=0 phải bị từ chối")
assert invalid.calls == []
```

Đối chiếu cả mẫu và tuple giúp phát hiện sai thứ tự hoặc gộp dữ liệu vào mẫu mà không cần dùng dữ liệu bất thường. Đối tượng giả không xác nhận SQL được driver thật chấp nhận, kết quả truy vấn đúng hay phân quyền đầy đủ; vẫn cần các ca tích hợp SQLite cục bộ bằng fixture bình thường như phần 8 và rà soát thiết kế truy vấn.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao tên `O'Neil` không cần sửa trước khi bind, còn chọn cột sắp xếp không thể giải quyết bằng một tham số giá trị?
2. Khi đọc một bản ghi trong API nhiều tổ chức, cần hai điều kiện truy cập nào và lấy mã tổ chức từ đâu?
3. Vì sao `(customer_name,)` và `(customer_name)` có ý nghĩa khác nhau khi truyền tham số vào `sqlite3`?
4. Nếu API dùng `None` để báo không có bộ lọc, làm sao diễn đạt riêng yêu cầu chỉ lấy các bản ghi có giá trị SQL `NULL`?
5. Bind một mẫu `LIKE` đã bảo đảm tìm `%` hoặc `_` theo nghĩa đen chưa? Vì sao phải xử lý ký tự escape trước?
6. Vì sao dùng ORM hoặc `text()` không đủ để kết luận mọi câu lệnh SQL của ứng dụng đã an toàn?
7. `with conn:` có tự đóng kết nối không, và giao dịch có thay thế bind tham số không?

<details>
<summary>Đáp án gợi ý cho 7 câu hỏi tự kiểm tra</summary>

1. **Tên là giá trị, cột là cấu trúc.** Driver biểu diễn nguyên vẹn giá trị tên thông qua bind, kể cả dấu nháy bình thường trong tên. Tên cột không thuộc kênh giá trị nên ứng dụng phải chọn bằng mẫu cố định, allowlist đóng hoặc API định danh phù hợp.
2. **Ràng buộc cả mã bản ghi và phạm vi tổ chức.** Mã tổ chức phải lấy từ ngữ cảnh danh tính đã xác thực và quyền của người gọi, không chỉ từ dữ liệu yêu cầu. Cả hai được bind vào truy vấn có kiểm tra quyền, vì bind không tự bổ sung phạm vi truy cập.
3. **Dấu phẩy tạo tuple một phần tử.** Không có dấu phẩy, biểu thức chỉ là chuỗi trong ngoặc; driver có thể thấy sequence ký tự thay vì một giá trị. Tuple hoặc list một phần tử thể hiện đúng hợp đồng API.
4. **Biểu diễn hai ý định riêng.** Dùng một cờ hoặc chế độ lọc có kiểm tra để chọn mảnh SQL cố định `IS NULL`; giữ `None` hiện tại cho ý định bỏ qua bộ lọc. Bind `None` vào điều kiện so sánh bằng không biến điều kiện đó thành phép kiểm tra `NULL`.
5. **Chưa.** Bind giữ mẫu ở vị trí dữ liệu nhưng `%` và `_` vẫn là ký tự đại diện của `LIKE`. Với hợp đồng tìm nghĩa đen của SQLite ở phần 6.2, escape `!` trước để không xử lý lại các dấu `!` mới thêm khi escape `%` và `_`, rồi bind toàn bộ mẫu với mệnh đề `ESCAPE` cố định.
6. **Cần kiểm tra nguồn tạo câu lệnh.** ORM và `text()` hỗ trợ bind khi dùng đúng API, nhưng không sửa được việc ứng dụng đã trộn dữ liệu vào chuỗi SQL trước đó. Cần rà cả đường SQL thô, cấu trúc động và quyền truy cập, không chỉ sự hiện diện của thư viện.
7. **Không tự đóng và không thay thế bind.** Trong cấu hình giao dịch của ví dụ, context manager commit khi thành công hoặc rollback khi lỗi nhưng kết nối vẫn cần được đóng. Giao dịch bảo vệ tính nhất quán, còn bind bảo vệ ranh giới câu lệnh và giá trị; chúng giải quyết hai trách nhiệm khác nhau.

</details>

## Checklist trước khi xuất bản

- [ ] Mỗi lời gọi `execute()` có giá trị biến đều truyền chúng qua bộ tham số riêng, không nội suy dữ liệu vào SQL.
- [ ] Placeholder khớp driver, không có dấu nháy bao ngoài và số lượng hoặc tên khớp bộ tham số.
- [ ] Tham số đơn dùng tuple/list một phần tử đúng cấu trúc; thứ tự tham số được kiểm tra trong unit test.
- [ ] Tên cột, chiều sắp xếp và các mảnh điều kiện chỉ được chọn từ hằng số hoặc allowlist do ứng dụng sở hữu; khóa không hỗ trợ bị từ chối.
- [ ] Danh sách `IN` có kiểm tra kiểu, kích thước tối đa và kết quả được xác định cho danh sách rỗng.
- [ ] API phân biệt rõ bỏ qua bộ lọc với lọc `NULL`, và phân biệt tìm `LIKE` nghĩa đen với tìm có ký tự đại diện.
- [ ] Truy vấn đọc/ghi có đủ điều kiện phân quyền; mã tổ chức được lấy từ ngữ cảnh xác thực thay vì tin trực tiếp client.
- [ ] Thao tác cập nhật có phạm vi `WHERE`, kiểm tra số bản ghi ảnh hưởng và hành vi rollback theo hợp đồng.
- [ ] Các fixture bình thường đã phủ tên có dấu nháy, không tìm thấy bản ghi, giới hạn ngoài phạm vi và lựa chọn sắp xếp không hỗ trợ.
- [ ] Kết nối được đóng cả khi lỗi; thông báo và log không lộ chuỗi kết nối hoặc tham số nhạy cảm.

## Tổng kết

Nguyên tắc mang theo: **bind mọi giá trị, chỉ dựng cấu trúc từ những lựa chọn do ứng dụng kiểm soát, rồi kiểm tra quyền và ngữ nghĩa của thao tác**. Ba việc này cần đi cùng nhau trong CLI, API và tác vụ nền.

## Tài liệu tham khảo

- [Python Standard Library: sqlite3](https://docs.python.org/3/library/sqlite3.html): Tra cứu SQL placeholders, `execute()`, `executemany()`, chuyển đổi kiểu Python và context manager của kết nối theo chế độ giao dịch.
- [PEP 249: Python Database API Specification v2.0](https://peps.python.org/pep-0249/): Tra cứu `paramstyle`, hợp đồng cursor và cách phân loại lỗi của driver DB-API; dùng để phân biệt quy ước API với cú pháp SQL.
- [Psycopg 3: tài liệu chính thức](https://www.psycopg.org/psycopg3/docs/): Xem mục Basic module usage, phần Passing parameters to SQL queries và SQL string composition để tra bind giá trị cùng API cấu trúc SQL của PostgreSQL driver.
- [SQLAlchemy: tài liệu dòng 2.0](https://docs.sqlalchemy.org/en/20/): Xem Unified Tutorial, phần Working with Transactions and the DBAPI và Selecting Rows with Core or ORM để tra `text()`, dictionary tham số và biểu thức truy vấn.
