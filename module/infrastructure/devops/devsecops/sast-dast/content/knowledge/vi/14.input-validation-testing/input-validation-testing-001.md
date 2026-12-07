# SQL injection và điều kiện kiểm chứng trong môi trường thử nghiệm

Một bộ phân tích tĩnh (SAST) báo rằng dữ liệu từ tham số HTTP được nối vào câu SQL. Có phải ứng dụng chắc chắn bị SQL injection không? Chưa hẳn: cần xác định **đầu vào có thực sự do người gọi điều khiển, câu SQL có được thực thi trên đường đi đó, driver có tham số hóa hay không, và điều kiện chạy của môi trường nào đang được đánh giá**. Ngược lại, một lượt quét động (DAST) không có cảnh báo cũng không chứng minh code an toàn nếu scanner không tới được endpoint, thiếu đăng nhập hoặc không kích hoạt đúng trường dữ liệu.

Trong chương **Kiểm thử đầu vào** của module **DEVSECOPS_SAST_DAST**, bài học này hướng dẫn hiểu **SQL injection (SQLi)**, xây dựng phép kiểm chứng có bằng chứng và giới hạn an toàn trong môi trường thử nghiệm, đọc cảnh báo **Semgrep/CodeQL**, phối hợp kiểm thử bằng **OWASP ZAP**, phân biệt cảnh báo sai và đưa các phép kiểm tra vào **CI/CD**.

**Sau bài này, bạn có thể:**

- Nhận diện đường dữ liệu **source → biến đổi → SQL sink** và phân biệt dữ liệu SQL với cú pháp SQL.
- Giải thích các điều kiện làm SQLi có khả năng xảy ra: input không tin cậy, truy vấn dựng động, ngữ cảnh SQL và thực thi trong driver/database.
- Kiểm chứng bằng dữ liệu giả, truy vấn chỉ đọc, database tách biệt và các **oracle** quan sát được mà không ảnh hưởng production.
- Sửa code bằng **prepared statements/parameter binding**, allowlist identifier và kiểm tra quyền riêng biệt.
- Phân loại kết quả SAST/DAST thành đã xác minh, chưa đủ chứng cứ, false positive, ngoài phạm vi hoặc đã khắc phục.
- Thiết lập test hồi quy và quality gate phù hợp để không lặp lại lỗi.

> **Phạm vi:** Chỉ thực hiện thử nghiệm trên hệ thống và tài khoản được cấp quyền; ưu tiên database **in-memory** hoặc staging cô lập chứa dữ liệu giả. Ví dụ minh họa chỉ kiểm tra thay đổi kết quả truy vấn đọc, **không** thực hiện ghi/xóa dữ liệu, truy cập hệ thống khác hoặc tìm cách trích xuất thông tin ngoài phạm vi.

## 1. SQL injection xảy ra ở ranh giới nào?

**SQL injection** xảy ra khi dữ liệu không tin cậy được ứng dụng đưa vào **cấu trúc câu lệnh SQL** theo cách khiến database diễn giải một phần dữ liệu đó như **cú pháp hoặc logic truy vấn**, thay vì như một giá trị dữ liệu thuần túy.

Xét ví dụ tìm kiếm sản phẩm:

```python
# Ví dụ cố ý không an toàn.
keyword = request.args.get("q", "")
sql = "SELECT id, title FROM products WHERE title = '" + keyword + "'"
rows = connection.execute(sql).fetchall()
```

Nếu `keyword` chứa dấu nháy đơn, ký tự đó có thể đóng literal trong câu SQL đang dựng. Khi input được nối vào chuỗi SQL, người gọi có thể ảnh hưởng đến cách SQL được phân tích. Điều kiện lỗi nằm ở **việc nội suy input vào câu SQL**, không nằm ở việc app có sử dụng HTTP, Python hay SQLite.

Dạng an toàn hơn:

```python
keyword = request.args.get("q", "")
rows = connection.execute(
    "SELECT id, title FROM products WHERE title = ?",
    (keyword,),
).fetchall()
```

Ở đây `?` là **placeholder cho giá trị** theo SQLite DB-API; driver nhận câu SQL và dữ liệu riêng biệt, nên dấu nháy trong `keyword` không được dùng làm cú pháp SQL. Mỗi driver có cách viết placeholder khác nhau (`?`, `%s`, `$1`, tham số đặt tên…), nên phải dùng đúng API của thư viện cụ thể.

### Luồng dữ liệu cần chứng minh

```mermaid
flowchart LR
    A["HTTP q / file import / message"] --> B["Controller"]
    B --> C["Service / validator"]
    C --> D["Query builder / repository"]
    D --> E{"Xử lý input"}
    E -->|"Ghép vào SQL text"| F["SQL parser diễn giải cú pháp"]
    E -->|"Bind như value"| G["Database xử lý dữ liệu riêng"]
    F --> H["Có thể thay đổi logic truy vấn"]
    G --> I["Giá trị không đổi cú pháp SQL"]
```

Để xác minh một finding, phải biết:

1. **Source:** ai có thể kiểm soát giá trị? HTTP query, body, header, cookie, tên file, message queue, dữ liệu lưu từ trước?
2. **Đường đi:** input đi qua controller, helper, builder, ORM và các nhánh nào?
3. **Sink:** API nào gửi SQL tới database? Tham số nào chứa **SQL text** và tham số nào chứa **bound values**?
4. **Điều kiện thực thi:** route/feature flag/role/tenant/branch có thực sự đi đến sink không?
5. **Cơ chế kiểm soát:** giá trị có được bind, hoặc identifier có được chọn từ allowlist đáng tin không?
6. **Hành vi được quan sát:** việc thay input có làm thay đổi logic SQL hoặc tiết lộ dữ liệu ngoài dự kiến không?

**Lưu ý:** Một pattern SAST chỉ chỉ ra vị trí nghi vấn; tìm thấy `execute(sql)` một mình chưa chứng minh dữ liệu của attacker đến được nó. Tuy nhiên, nếu code có nối input không tin cậy vào SQL raw, đó là nguyên nhân cần sửa ngay cả khi hiện đang có feature flag tắt.

## 2. Những ngữ cảnh SQLi mà kiểm thử phải phân biệt

Không phải mọi ký tự trong request đều được dùng ở cùng vị trí. Cách phòng ngừa phụ thuộc **ngữ cảnh dùng giá trị**.

| Ngữ cảnh | Ví dụ nguy hiểm | Cách xử lý phù hợp |
|---|---|---|
| Giá trị trong `WHERE` | `"... WHERE name = '" + name + "'"` | Bind `name` như parameter của prepared statement |
| Giá trị trong `INSERT/UPDATE` | Ghép input vào SQL text | Bind tất cả dữ liệu đầu vào; kiểm tra quyền sửa riêng |
| Tham số `LIKE` | Ghép `q` vào SQL text | Bind pattern; escape ký tự wildcard khi nghiệp vụ cần tìm literal |
| Danh sách `IN (...)` | Nối trực tiếp một chuỗi ID vào query | Dùng placeholders cho từng phần tử hoặc cơ chế mảng/TVP được driver hỗ trợ |
| `ORDER BY` / tên cột | `"ORDER BY " + sort` | Map lựa chọn của user sang **allowlist identifier** tin cậy |
| Tên bảng/schema | `"FROM " + tableName` | Không bind identifier như value; chọn từ mapping cố định đáng tin |
| Giới hạn `LIMIT/OFFSET` | Ghép số được gửi mà không validate | Parse thành số, kiểm tra biên, bind nếu driver hỗ trợ |
| Query builder / ORM raw SQL | `whereRaw(fragment)`, `createNativeQuery(sql)` | Tránh raw interpolation; dùng query API an toàn và bind đúng vị trí |
| Stored procedure / dynamic SQL | Procedure ghép SQL từ input | Parameterize bên trong procedure; gọi procedure không tự động an toàn |
| Dữ liệu đọc từ database | Dữ liệu do user từng lưu rồi được dựng SQL ở job nền | Vẫn coi là không tin cậy nếu có thể do attacker điều khiển (*second-order*) |

### Prepared statement không giải quyết mọi trường hợp

Prepared statement bảo vệ **vị trí dữ liệu** được tham số hóa đúng cách, chứ không tự động bảo vệ phần câu SQL đã được dựng động trước khi bind. Ví dụ:

```python
# KHÔNG AN TOÀN: tên bảng được ghép thành cú pháp.
table = request.args["table"]
sql = "SELECT COUNT(*) FROM " + table
rows = connection.execute(sql).fetchall()
```

Hướng xử lý là ánh xạ một giá trị bên ngoài sang tên bảng do server tự định nghĩa:

```python
ALLOWED_TABLES = {
    "products": "products",
    "orders": "orders",
}

table_key = request.args.get("table", "")
if table_key not in ALLOWED_TABLES:
    raise ValueError("Unsupported resource")

trusted_table = ALLOWED_TABLES[table_key]
sql = "SELECT COUNT(*) FROM " + trusted_table
rows = connection.execute(sql).fetchall()
```

Ở đây **chỉ giá trị từ allowlist cố định trong code** đi vào cấu trúc SQL. Đối với production, còn phải kiểm tra **quyền truy cập bảng/resource** theo role và tenant; allowlist tên bảng không phải authorization.

### Đừng dựa vào escaping tùy ý

Thay `'` bằng `''` hoặc xóa ký tự “đáng ngờ” không nên là phương án phòng ngừa chính. Ngữ nghĩa escaping thay đổi theo SQL dialect, driver, encoding và vị trí cú pháp. Input như tên `O'Reilly` hoàn toàn hợp lệ; hệ thống nên xử lý đúng bằng **binding**, thay vì chặn dấu nháy đơn và làm hỏng chức năng.

Bước validate vẫn cần thiết để kiểm soát **schema, độ dài, kiểu dữ liệu, khoảng giá trị** và quy tắc nghiệp vụ, nhưng **validation không thay cho prepared statements**.

## 3. Điều kiện tối thiểu để kiểm chứng trong môi trường thử nghiệm

Trước khi gửi bất kỳ input kiểm thử nào, lập **hợp đồng thử nghiệm**.

| Thành phần | Nội dung cần xác minh | Vì sao quan trọng |
|---|---|---|
| Quyền và phạm vi | Host, đường dẫn, API, thời gian và kỹ thuật thử đã được chấp thuận | Không quét nhầm production, hệ thống đối tác hoặc đường ghi dữ liệu |
| Môi trường | Database in-memory/staging, network isolation, nguồn dữ liệu giả | Giảm tác động và tránh truy cập dữ liệu thật |
| Artifact | Commit SHA, image/build digest, phiên bản app/database/driver | Kết luận áp dụng đúng mã đã chạy |
| Source input | Trường nào do client điều khiển, content type và bước parse | Tránh kiểm thử sai trường hoặc nhầm giá trị mặc định |
| Điểm thực thi | Route, authentication, role, feature flag, nhánh nghiệp vụ | Không có route reachability thì DAST có thể âm tính giả |
| Quyền DB | User DB ít quyền, không có quyền schema/admin ngoài nhu cầu | Giới hạn hậu quả nếu kiểm thử gặp lỗi |
| Fixture | Bản ghi giả có giá trị dễ phân biệt, owner/tenant khác nhau khi cần | Biết kết quả đúng/sai mà không dựa vào dữ liệu nhạy cảm |
| Oracle | Kết quả mong đợi, status, số bản ghi, log SQL/query plan an toàn | Phân biệt thay đổi do SQLi với thay đổi chức năng bình thường |
| Tải và giới hạn | Request budget, concurrency, timeout, rollback/reset | Tránh quét kéo dài hoặc gây quá tải |
| Quan sát | Log được giảm dữ liệu nhạy cảm, trace ID, response metadata | Tái hiện finding mà không lộ secret |
| Điều kiện dừng | Lỗi DB, 429/503, dữ liệu bị thay đổi, ra ngoài scope | Bảo vệ hệ thống test và bằng chứng |

**Quan trọng:** SQL injection **không phải** lúc nào cũng có thể xác minh bằng vài chuỗi thử rồi chờ lỗi. Ứng dụng có thể xử lý exception thành một HTTP 500 giống lỗi khác, database có thể hạn chế thông báo, query có thể chỉ chạy trong background job hoặc response có cache. Cần xây phép kiểm tra có đối chứng thay vì đánh giá tùy ý.

### Cô lập môi trường

Lựa chọn tốt nhất cho bài học là **SQLite trong bộ nhớ**, không network, dữ liệu giả và chỉ thực thi `SELECT`. Khi chuyển sang Spring/JDBC hoặc staging, yêu cầu tương tự: database test, không chứa PII, tài khoản DB quyền tối thiểu, endpoint chỉ đọc hoặc có rollback rõ ràng, hạn mức request và logging an toàn.

Đừng thử injection lên hệ thống có dữ liệu thật chỉ để “chứng minh cảnh báo”; có thể xác minh logic ở **unit/integration test**, sau đó dùng DAST staging để chứng thực đường HTTP dẫn tới cùng handler.

## 4. Thí nghiệm an toàn: SQLite trong bộ nhớ

Ví dụ này tạo cơ sở dữ liệu giả hoàn toàn trong RAM, **không kết nối mạng và không sửa file/database bên ngoài**. Nó cho thấy cùng input có thể làm thay đổi logic của truy vấn ghép chuỗi nhưng không làm thay đổi logic của truy vấn có parameter binding.

```python
import sqlite3

def prepare_fixture():
    con = sqlite3.connect(":memory:")
    con.execute("""
        CREATE TABLE reports (
            id INTEGER PRIMARY KEY,
            title TEXT NOT NULL
        )
    """)
    con.executemany(
        "INSERT INTO reports (id, title) VALUES (?, ?)",
        [
            (1, "Monthly"),
            (2, "Quarterly"),
            (3, "Annual"),
        ],
    )
    return con

def search_unsafe(con, term):
    # Đường lỗi: nội suy dữ liệu vào SQL text.
    sql = "SELECT id, title FROM reports WHERE title = '" + term + "'"
    return con.execute(sql).fetchall()

def search_safe(con, term):
    # Đường đúng: term là dữ liệu được binding.
    sql = "SELECT id, title FROM reports WHERE title = ?"
    return con.execute(sql, (term,)).fetchall()

def demo():
    con = prepare_fixture()
    try:
        # Control: một giá trị hợp lệ cho cả hai cách gọi.
        assert search_unsafe(con, "Monthly") == [(1, "Monthly")]
        assert search_safe(con, "Monthly") == [(1, "Monthly")]

        # Input chỉ dùng trong cơ sở dữ liệu giả, không thực hiện ghi/xóa.
        probe = "' OR '1'='1"
        vulnerable_rows = search_unsafe(con, probe)
        safe_rows = search_safe(con, probe)

        assert len(vulnerable_rows) == 3
        assert safe_rows == []
        print("unsafe_count=", len(vulnerable_rows))
        print("safe_count=", len(safe_rows))
    finally:
        con.close()

if __name__ == "__main__":
    demo()
```

**Giải thích:**

- Ở `search_unsafe`, việc ghép chuỗi khiến `probe` tham gia **cấu trúc biểu thức WHERE**, nên có thể làm điều kiện đúng với cả ba bản ghi **giả**.
- Ở `search_safe`, toàn bộ chuỗi `probe` chỉ là **một giá trị title**; vì fixture không có title như vậy, kết quả rỗng.
- Sự khác biệt được chứng minh bằng **hai oracle đối chứng** trên cùng dữ liệu và cùng SQL logic mong muốn.
- Ví dụ không dùng tính năng đa câu lệnh, sleep, network call, file access hoặc thay đổi dữ liệu. Không mở rộng sang payload ghi/xóa hay exfiltration trên hệ thống khác.
- Trong ứng dụng thật, truy vấn còn cần **authorization** theo owner/tenant. Prepared statements ngăn đổi cú pháp SQL, nhưng không thay thế kiểm tra quyền đọc từng bản ghi.

### Một kiểm thử khác: dữ liệu hợp lệ chứa dấu nháy

```python
con = prepare_fixture()
try:
    # Với query dùng parameter binding, tên có dấu nháy vẫn được xử lý
    # như dữ liệu, không trở thành cú pháp.
    assert search_safe(con, "O'Reilly") == []
finally:
    con.close()
```

Kết quả rỗng vì không có bản ghi như vậy trong fixture. Mục tiêu là minh họa **parser không bị phá hỏng**; với dữ liệu thật có tên `O'Reilly`, query được bind có thể tìm đúng bản ghi. Không dùng bộ lọc “cấm dấu nháy” để thay thế binding.

### Kết quả không khớp mong đợi thì sao?

Nếu kết quả khác:

1. Kiểm tra fixture có đúng ba bản ghi và `SELECT` không có thêm filter hay trigger lạ.
2. Ghi input test **vô hại** và hàm được gọi; không kết luận khi chạy nhầm phiên bản code.
3. Xác nhận DB API đã dùng placeholder/parameter binding đúng driver.
4. Xem có normalize/case-fold/collation hoặc wrapper làm khác logic không.
5. Phân biệt **lỗi test setup** với false positive trong finding ban đầu.

Ví dụ tự chứa này phục vụ chứng minh **nguyên lý**, không phải bằng chứng ứng dụng Spring production có cùng lỗi.

## 5. Java/Spring: tìm điểm dựng SQL và sửa tại sink

Trong ứng dụng Spring, cùng loại lỗi có thể nằm ở `JdbcTemplate`, JPA native query, repository tự viết hoặc helper của thư viện.

### Cách gọi JdbcTemplate cần rà soát

```java
import org.springframework.jdbc.core.JdbcTemplate;
import java.util.List;
import java.util.Map;

class ReportRepository {
    private final JdbcTemplate jdbc;

    ReportRepository(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    // Không an toàn: caller có thể điều khiển một phần SQL text.
    List<Map<String, Object>> findUnsafe(String keyword) {
        String sql =
            "SELECT id, title FROM reports WHERE title = '" + keyword + "'";
        return jdbc.queryForList(sql);
    }

    // An toàn hơn: parameter binding cho keyword.
    List<Map<String, Object>> findSafe(String keyword) {
        String sql =
            "SELECT id, title FROM reports WHERE title = ?";
        return jdbc.queryForList(sql, keyword);
    }
}
```

**Kiểm tra đúng overload**: `queryForList(sql)` nhận câu SQL đã dựng; `queryForList(sql, keyword)` có thể bind giá trị theo hợp đồng của `JdbcTemplate` và driver. Nếu code trước đó ghép `keyword` vào `sql` rồi mới gọi overload có tham số, phần **SQL text đã ghép** vẫn có thể nguy hiểm. Câu “có PreparedStatement ở đâu đó” chưa đủ; phải xem **tham số user đi vào vị trí nào**.

### Sort và dynamic identifier

```java
import java.util.Map;

class SafeSort {
    private static final Map<String, String> COLUMNS = Map.of(
        "date", "created_at",
        "name", "title"
    );

    static String orderBy(String requested) {
        String column = COLUMNS.get(requested);
        if (column == null) {
            throw new IllegalArgumentException("Unsupported sort field");
        }
        return " ORDER BY " + column;
    }
}
```

Chỉ chuỗi **được chọn từ mapping cố định** được đưa vào cấu trúc SQL. Nếu cần hướng sắp xếp, tạo allowlist riêng `ASC` hoặc `DESC`; không ghép trực tiếp `request.getParameter("direction")`. Với JPA/Hibernate và ORM khác, API typed query cũng chỉ an toàn khi không chèn raw SQL fragment do user điều khiển.

### Một sự khác biệt dễ nhầm: `LIKE` và wildcard

Khi dùng `LIKE`, parameter binding ngăn thay cú pháp SQL, nhưng ký tự `%` và `_` trong giá trị có thể vẫn là wildcard theo ngữ nghĩa của SQL `LIKE`. Nếu nghiệp vụ muốn **tìm nguyên văn** ký tự này, cần escaping wildcard đúng dialect và khai báo `ESCAPE` nếu phù hợp. Đây là câu hỏi **hợp đồng tìm kiếm**, không phải lý do bỏ parameter binding.

### Khi câu SQL do stored procedure tạo

Gọi procedure bằng tham số **không bảo đảm bên trong procedure an toàn** nếu procedure lại ghép input vào dynamic SQL. Cần review code SQL server-side, quyền thực thi của database user và driver API thực tế. Tương tự, việc đưa input qua serializer, helper `sanitize` hoặc base64 không tự biến dữ liệu thành an toàn cho SQL.

## 6. Thiết kế oracle kiểm chứng thay vì chỉ quan sát lỗi HTTP

**Oracle kiểm thử** là dấu hiệu đủ rõ để quyết định kết quả thực tế khớp hay không khớp với hành vi bảo mật mong đợi.

| Oracle | Tín hiệu | Giới hạn |
|---|---|---|
| **Functional differential** | Cùng dữ liệu giả, input bình thường và input biến thể cho kết quả khác nhau ngoài hợp đồng | Cache/sort/filter bình thường cũng gây khác biệt |
| **Data set assertion** | Trả đúng ID/count của fixture, không lẫn bản ghi không đủ quyền | Phải xác nhận dữ liệu, role và tenant được seed đúng |
| **SQL structure assertion** | Query text cố định, dữ liệu được bind riêng, không có input trong raw SQL text | Log SQL phải được che dữ liệu; nhìn một log chưa chắc thấy mọi path |
| **Exception handling** | Dữ liệu sai định dạng trả lỗi có kiểm soát, không lộ DB errors | Không có lỗi không chứng minh miễn nhiễm SQLi |
| **Behavioral test** | Endpoint giữ chính sách authorization và không có side effect | Test role phải tách khỏi test injection |
| **Security scan finding** | ZAP hoặc SAST nhận diện đường đi đáng ngờ | Scanner có false positive và false negative |
| **Timing** | Thời gian phản hồi có khác biệt | Nhiễu mạng/cache cao; **không** cần payload gây delay trên môi trường chia sẻ |

Không dùng một HTTP 500 là bằng chứng duy nhất: nó có thể do app validation, auth, timeout hay lỗi kết nối. Không dùng HTTP 200 là bằng chứng an toàn: response có thể chứa dữ liệu ngoài dự kiến. Cần xác minh **nguyên nhân và phạm vi** của sự khác biệt.

### Mẫu cặp thử nghiệm

Giả sử endpoint tìm báo cáo trên staging có cơ sở dữ liệu giả:

| ID | Input | Kỳ vọng | Chứng cứ |
|---|---|---|---|
| `SQL-CTRL-01` | `Monthly` | Trả đúng bản ghi “Monthly” | ID/count, status |
| `SQL-CTRL-02` | `MissingValue` | Trả rỗng | ID/count, status |
| `SQL-BOUND-01` | `O'Reilly` | Được xử lý như dữ liệu, không làm thay đổi SQL structure | Status, bound parameters ở mức test |
| `SQL-BOUND-02` | Chuỗi thử nghiệm chỉ đọc từ `demo()` | Với đường an toàn, không thay đổi logic và không trả dữ liệu ngoài điều kiện | Count/IDs trên fixture giả |
| `SQL-LIMIT-01` | Giá trị input dài hơn giới hạn hợp đồng | Bị từ chối hoặc xử lý đúng giới hạn | Status và tài nguyên sử dụng |
| `SQL-AUTH-01` | Buyer A tìm kiếm trong tenant A | Không có bản ghi tenant B | IDs và quyền |
| `SQL-AUTH-02` | Buyer B yêu cầu ID thuộc A | DENY theo policy | Response/không có side effect |

Kịch bản `SQL-AUTH` kiểm thử **authorization**, không đồng nhất với SQLi. Một ứng dụng có parameter binding tốt vẫn có thể bị BOLA/IDOR; ngược lại một lỗi SQLi có thể xảy ra ở route chỉ dành cho admin.

### Kiểm chứng theo HTTP và database không đồng nhất

Ở unit test, có thể kiểm tra trực tiếp repository/DB không qua HTTP. Ở integration test, xác nhận Controller → Service → Repository dùng cùng method và giá trị. Ở DAST, cần chứng minh request thực tới được nhánh code trong artifact deploy, auth/session hợp lệ và dữ liệu fixture khớp. Thiếu một tầng làm mức độ chắc chắn của kết luận giảm xuống.

## 7. Tiến trình DAST có kiểm soát với OWASP ZAP

ZAP hữu ích cho khám phá request, quan sát traffic và hỗ trợ kiểm thử SQLi trong phạm vi được phép. Tuy nhiên, **active scan có thể gửi nhiều request với payload gây tác động**; đối với bài học này phải ưu tiên staging cô lập, tài khoản ít quyền, dữ liệu giả và giới hạn cường độ.

### Bước 1 — Xác minh scope và dữ liệu

Chuẩn bị staging riêng hoặc bản local, chỉ có host/API origins được phê duyệt; tách khỏi production. Đảm bảo DB test chỉ có fixture giả và tài khoản DB không có quyền ghi/schema nếu chức năng cần kiểm tra chỉ đọc. Đặt giới hạn thời gian, request/concurrency, timeout và điều kiện dừng.

### Bước 2 — Bắt request bình thường

Sử dụng browser/proxy hoặc API client được phép để gửi một request hợp lệ tới endpoint tìm kiếm. Kiểm tra request đã xuất hiện trong ZAP History/Sites cùng method, URL, parameter, header và response mong đợi. Nếu ZAP không nhìn thấy request vì proxy/TLS/subdomain config, chưa thể kết luận đã quét endpoint.

### Bước 3 — Thiết lập authentication và trạng thái

Một endpoint có thể yêu cầu session cookie, bearer token, CSRF token hoặc dữ liệu nghiệp vụ cụ thể. Dùng **tài khoản staging**, tách session theo role và xác nhận dấu hiệu đã login thành công. Nếu toàn bộ request trả `401`/trang login, scanner chưa đạt đường code cần kiểm tra.

### Bước 4 — Chọn input cần thử theo contract

Đọc từ UI/request những trường như `q`, `sort`, `page`, JSON property hoặc form body. Lập danh sách nguồn input liên quan tới SQL sink theo SAST; không quét bừa mọi tham số của ứng dụng. Với chuỗi thử nghiệm, ưu tiên **differential test không phá hoại** trên DB test, kèm oracle đã thiết kế.

### Bước 5 — Phân biệt passive, manual và active scan

- **Passive scan** phân tích request/response đã quan sát; không tự gửi một chuỗi các payload chủ động chỉ vì bật passive scanning.
- **Manual verification** gửi vài request thử nghiệm trong test scope, so kết quả với fixture; không chạy kịch bản làm thay đổi dữ liệu.
- **Active scan** có thể tạo request mới nhằm tìm SQLi và lỗi khác. Chỉ bật nếu được cấp phép cho đúng endpoint/staging và đã có giới hạn/giám sát; không mặc định mọi add-on/policy là an toàn cho dữ liệu.

### Bước 6 — Thu thập bằng chứng tối thiểu

Lưu rule/alert ID, URL đã chuyển thành **route template**, method, tên tham số, response status, dạng sai lệch và request ID test. Nếu cần lưu request/response thô, phải che cookie, bearer token, PII và chỉ lưu trong kho có quyền truy cập riêng. **Không in nguyên dữ liệu bảng** hoặc credential vào ticket.

### Bước 7 — Tái hiện và xử lý finding

Tái hiện trên đúng artifact/fixture, đối chiếu code path từ SAST, xác định có SQL text interpolation và nguồn giá trị không tin cậy hay không. Ghi trạng thái triage theo bằng chứng; sau khi sửa, chạy lại **unit + integration + DAST**.

**Tình huống chưa có alert ZAP:** Không kết luận an toàn nếu scanner chỉ tới trang login, thiếu API route, application có feature flag tắt, query không phản ánh kết quả ra HTTP, hoặc scanner bị chặn bởi rate limit. Đánh dấu giới hạn coverage tương ứng.

## 8. Phân tích tĩnh với Semgrep: source → SQL sink

Đối với mã Java/Spring, mục tiêu là tìm dữ liệu từ request đi vào **SQL text** của API truy vấn thô, không đánh dấu nhầm các giá trị đã được bound.

Ví dụ rule Semgrep taint cơ bản:

```yaml
rules:
  - id: java-http-input-to-raw-jdbc-query
    languages: [java]
    mode: taint
    severity: ERROR
    message: Dữ liệu HTTP có thể đi vào raw SQL text; dùng binding.
    metadata:
      category: security
      cwe: "CWE-89"
    pattern-sources:
      - pattern: $REQUEST.getParameter(...)
    pattern-sinks:
      - pattern: $JDBC.queryForList($QUERY)
```

Ví dụ rule nhằm nhận diện **đường đi** `request.getParameter()` → `JdbcTemplate.queryForList(sql)` khi query được dựng từ dữ liệu input. Nó **không phải** bộ phát hiện SQLi hoàn chỉnh và cần chạy test trên đúng phiên bản Semgrep:

- Rule mẫu nhận một dạng JDBC call; không bao phủ tất cả overload, `PreparedStatement`, JPA/Hibernate native query hay stored procedure.
- Không mặc định engine theo được mọi luồng giữa file, builder, field, callback hoặc thư viện; có thể cần **model source/sink/propagator** bổ sung.
- Pattern sink hiện cố gắng khớp lời gọi một tham số, không phải cơ sở để tuyên bố mọi lời gọi dùng varargs đều an toàn. Phải đọc semantics thực tế.
- Không nên thêm `pattern-sanitizers` cho một helper tên `sanitize` nếu chưa xác minh nó bảo đảm an toàn cho **SQL text**.
- Một binding đúng ở cuối không khử lỗi nếu **SQL text trước đó đã ghép** dữ liệu không tin cậy.

Ví dụ file fixture cần được bao phủ:

```java
class Reports {
    private final org.springframework.jdbc.core.JdbcTemplate jdbc;

    Reports(org.springframework.jdbc.core.JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    Object vulnerable(jakarta.servlet.http.HttpServletRequest request) {
        String term = request.getParameter("q");
        String sql = "SELECT id FROM reports WHERE title = '" + term + "'";
        // ruleid: java-http-input-to-raw-jdbc-query
        return jdbc.queryForList(sql);
    }

    Object bound(jakarta.servlet.http.HttpServletRequest request) {
        String term = request.getParameter("q");
        // ok: java-http-input-to-raw-jdbc-query
        return jdbc.queryForList(
            "SELECT id FROM reports WHERE title = ?", term);
    }
}
```

Khi rule và fixture đã được lưu **trong repository test được phép**, chạy:

```bash
semgrep scan --config rules/sql-injection.yml .
semgrep --test --config rules/sql-injection.yml tests/rules/
```

Các lệnh minh họa; cấu trúc fixture và tùy chọn test có thể thay đổi theo phiên bản CLI. **Chỉ khi TP/TN test thực đạt** mới có căn cứ nói rule hoạt động cho đường code dự kiến. Không thay thế chất lượng rule bằng việc quét toàn repository rồi đếm số alert.

### Hạn chế của pattern matching

Đường `request.getParameter` không phải source duy nhất: `@RequestParam`, `@RequestBody`, message payload, tệp upload, webhook và dữ liệu từ DB do user từng lưu cũng có thể truyền vào sink. Với repository lớn, cần inventory các wrapper như `SqlHelper.rawQuery`, `ReportRepository.runText` hoặc `QueryBuilder.whereRaw` để mở rộng model.

Một rule quá rộng có thể tạo nhiều **false positive** ở những đoạn dùng prepared statement thật. Một rule quá hẹp tạo **false negative** khi dataflow đi qua lớp bao, gọi API khác hoặc tham số không có tên quen thuộc.

## 9. Đọc CodeQL finding và kiểm chứng code flow

CodeQL có thể cung cấp các kết quả theo đường dữ liệu/taint tracking của Java/Kotlin, tùy query suite và phiên bản. Việc review không chỉ nhìn dòng được tô sáng:

1. **Source:** đường dữ liệu có bắt đầu từ input không tin cậy không, hay từ constant/enum tin cậy?
2. **Flow:** dữ liệu có được biến đổi ở controller, service, converter hay query builder không? Taint có bị mất do thư viện không được model?
3. **Sink:** API thực thi chuỗi SQL hay API có binding? Xác định **argument position** chứa SQL text.
4. **Sanitizer/guard:** có allowlist thật sự giới hạn trường sort/identifier không? Một hàm đổi chữ hoa/thường không làm input an toàn cho SQL.
5. **Reachability:** đoạn code có trong build/module đã deploy, bean/route được bật và role có thể gọi không?
6. **Runtime:** driver, SQL dialect và schema có khớp với giả định của finding không?
7. **Bằng chứng:** có unit/integration test tái hiện việc thay đổi logic hoặc chứng minh binding đúng không?

### Ví dụ mô hình dữ liệu

```text
SOURCE:
  HTTP request parameter "q"
  JSON field "filter"
  message/file payload từ nguồn không tin cậy

PROPAGATION:
  controller -> service -> query builder -> repository

SINK:
  SQL text argument của raw execute/query method

BARRIER:
  parameter binding đúng vị trí dữ liệu;
  mapping identifier sang allowlist cố định, khi phù hợp

NOT A BARRIER:
  trim(), lowercase(), base64(), generic string escape,
  authentication hoặc authorization một mình
```

Đây là đặc tả **khái niệm**, không phải CodeQL QL chạy được. Query và model extension phải theo API cụ thể của ngôn ngữ/phiên bản. Một code flow chỉ là bằng chứng đường dữ liệu đáng ngờ, không chứng minh khai thác thành công; và **không có code flow** không chứng minh thiếu rủi ro nếu database extraction hoặc library model chưa đủ.

### Khi hai công cụ không đồng ý

| Quan sát | Giả thuyết cần kiểm tra |
|---|---|
| Semgrep báo, CodeQL im lặng | Rule heuristic quá rộng, CodeQL model thiếu source/sink, khác target/bản build |
| CodeQL báo, Semgrep im lặng | Flow qua nhiều lớp hoặc API khác pattern Semgrep |
| Cả hai báo, DAST không có alert | Endpoint chưa tới được, auth sai, không có oracle HTTP, feature tắt, scanner coverage thiếu |
| DAST tái hiện sai khác nhưng SAST im lặng | SQL sinh từ ORM/raw dynamic call, stored procedure, thư viện ngoài, code chưa được extract |
| Cả ba không báo | Chưa phát hiện trong phạm vi đã kiểm; không phải chứng nhận an toàn toàn hệ thống |

Không coi sự đồng thuận số lượng công cụ là “bỏ phiếu” xác định thật/sai. **Code, driver, dữ liệu thử nghiệm, đường chạy và kết quả có đối chứng** quyết định kết luận.

## 10. Phân biệt finding thật, false positive và rủi ro tiềm ẩn

| Phân loại | Ví dụ | Hành động |
|---|---|---|
| **Confirmed SQLi** | Input HTTP làm thay đổi logic truy vấn raw trong database test, có bằng chứng source-to-sink | Sửa nguyên nhân, ưu tiên theo tác động thực tế, regression test |
| **Potential / Needs verification** | SAST chỉ ra chuỗi SQL động nhưng chưa xác minh source/route/driver | Tiếp tục review và kiểm thử có kiểm soát |
| **False positive** | Rule nhầm một giá trị đã được driver bind vào SQL text | Ghi bằng chứng implementation/overload, chỉnh rule hoặc suppression hẹp |
| **Conditionally unreachable** | Nhánh lỗi chỉ bật khi feature flag ở artifact khác | Ghi môi trường/phiên bản, latent risk và điều kiện bật lại |
| **Mitigated by compensating controls** | Endpoint chỉ có trên mạng test hoặc WAF đang hạn chế một số input | Không coi như sửa tận gốc; ghi residual risk và bảo đảm owner |
| **Fixed** | Đã chuyển sang binding/allowlist, test thất bại trước fix và đạt sau fix | Xác minh artifact mới được deploy, đóng finding theo quy trình |
| **Accepted risk** | Có lỗi thật nhưng tổ chức chấp nhận có hạn theo policy | Có phê duyệt, owner, thời hạn và biện pháp bù; không đổi thành false positive |

**Tại sao authenticated API vẫn có thể bị SQLi?** Tài khoản bình thường vẫn có thể nhập chuỗi tùy ý. Authentication giới hạn người có thể gửi request, không ngăn dữ liệu đầu vào trở thành SQL syntax. Authorization cũng cần test riêng: parameterized query không tự ngăn một user đọc bản ghi user khác nếu điều kiện tenant/owner bị bỏ qua.

**Tại sao feature flag tắt chưa đủ đóng finding?** Flag có thể khác giữa staging/production, role/tenant, instance hoặc được bật lại. Mã ghép SQL vẫn tồn tại; kết luận phải gắn với **artifact và cấu hình hiệu lực** cụ thể.

## 11. Những trường hợp SQLi khó phát hiện

### Input không nằm trực tiếp ở HTTP

**Second-order SQLi:** một trường được nhận từ client hôm nay, lưu vào database như text, rồi được job báo cáo dùng để ghép SQL ngày mai. DAST tại endpoint nhận input có thể không quan sát được lỗi ngay, còn SAST có thể mất dataflow qua storage. Cần test luồng đầy đủ bằng dữ liệu giả và review logic sử dụng dữ liệu ở bước sau.

### ORM có escape nhưng vẫn có raw SQL

Các ORM thường hỗ trợ query API an toàn, nhưng nhiều thư viện có hàm raw fragment, native query, literal SQL hoặc interpolation. Tên `Repository`, `QueryBuilder` hay `Prepared` không đủ chứng minh an toàn. Hãy tìm nơi SQL text thực sự được dựng và tham số được bind.

### Sự khác biệt theo SQL dialect

Cú pháp quote, comment, kiểu dữ liệu, identifier, placeholder và khả năng chạy nhiều câu lệnh phụ thuộc database/driver. Một ví dụ SQLite không thể được dùng để tuyên bố PostgreSQL, SQL Server hay MySQL có hành vi giống hệt. Vì vậy, **unit demo chứng minh nguyên lý**, còn regression test trên database engine/driver thực của dự án kiểm chứng implementation.

### Blind/inference behavior

Ứng dụng có thể không trả dữ liệu query trực tiếp; phản hồi chỉ chứa thành công/thất bại hoặc thông tin gián tiếp. Việc xác minh lúc đó khó hơn và dễ nhầm với cache, authorization, rate limit hoặc lỗi mạng. Với môi trường chia sẻ, **không dùng payload gây chậm kéo dài hay tạo tải cao** để dò đường đi. Ưu tiên code review, log/query assertions đã kiểm soát, fixture cho thấy khác biệt hợp đồng và test ở database cô lập.

### Connection string và SQL privileges

Ngay cả khi chưa biết mức khai thác, DB account có nhiều quyền hơn cần thiết sẽ làm tăng tác động. Dùng **least privilege**: endpoint chỉ đọc cần tài khoản đọc phù hợp khi kiến trúc cho phép; migration/schema/admin dùng danh tính khác. Tuy vậy, giảm quyền không sửa lỗi nội suy SQL và không tự bảo vệ dữ liệu mà account vẫn được phép đọc.

### Không nhầm lỗi SQLi với lỗi input validation

`page=-1`, `limit` quá lớn, dữ liệu Unicode lạ hoặc ký tự `'` có thể gây lỗi hợp đồng mà **không** đồng nghĩa SQLi. Một ứng dụng còn cần giới hạn độ dài, schema, phân trang và chống DoS dù đã parameterize. Xác minh **câu SQL có thay đổi cấu trúc do input hay không**, không chỉ “input bất thường cho kết quả khác”.

## 12. Viết regression tests cho nguyên nhân gốc

Test có giá trị hơn khi gắn với **bảo đảm cần duy trì**:

1. Input hợp lệ tìm đúng dữ liệu.
2. Input chứa dấu nháy được xử lý như text, không làm hỏng parser.
3. Chuỗi kiểm thử SQLi chỉ đọc không thay đổi logic của query đã bind.
4. Tham số sort/identifier ngoài allowlist bị từ chối.
5. Bất kỳ API nào đọc danh sách đều lọc theo owner/tenant đúng policy.
6. Các nhánh raw SQL đặc biệt của export/report/batch job cũng được rà soát.
7. Test chạy trên bản driver/database engine mà dịch vụ dùng, không chỉ mock.
8. Khi rule SAST thay đổi, có ca TP/TN để phát hiện regression của chính rule.

### Bảng test hồi quy mẫu

| Test | Đầu vào | Điều khẳng định |
|---|---|---|
| `REPO-01` | `Monthly` | Chỉ record Monthly được trả |
| `REPO-02` | `O'Reilly` | Không xảy ra lỗi cú pháp do ký tự trong dữ liệu |
| `REPO-03` | Chuỗi thử nghiệm chỉ đọc | Không đổi cấu trúc hoặc điều kiện logic của câu SQL |
| `REPO-04` | `sort=date` | Map sang cột hợp lệ |
| `REPO-05` | `sort=unknown` | Trả lỗi validation, không đưa raw value vào SQL |
| `API-01` | Buyer A đọc report A | Trả dữ liệu thuộc A |
| `API-02` | Buyer B đọc report A | Bị từ chối, không có dữ liệu rò |
| `CI-01` | Rule Semgrep trên fixture dễ bị SQLi | Có finding mong đợi |
| `CI-02` | Rule Semgrep trên truy vấn đã bind | Không có finding loại đã định nghĩa |

Tránh test chỉ đếm `200`/`500` mà không kiểm tra **dữ liệu và SQL semantics**. Nếu app trả một HTTP `200` chứa error JSON, assertion status đơn độc vẫn có thể đánh dấu sai.

### Các tiêu chí để gọi bản sửa là hoàn tất

- **Code:** input không được nội suy vào SQL text, hoặc phần identifier được chọn từ mapping tin cậy và kiểm tra quyền.
- **Test:** ca trước đây tái hiện vấn đề nay thất bại theo cách an toàn; ca chức năng hợp lệ vẫn đạt.
- **Database:** binding được xác minh với driver/engine thực và query không có quyền vượt mức cần thiết.
- **Runtime:** artifact mới đúng commit đã deploy tới môi trường cần xử lý.
- **Evidence:** báo cáo SAST/DAST được cập nhật, có owner và các giới hạn chưa kiểm chứng.

## 13. Đưa kiểm chứng SQLi vào CI/CD

Một pipeline có thể phân tầng thay vì thực hiện active scan nặng ở mọi pull request:

```mermaid
flowchart LR
    A["Pull request"] --> B["Semgrep / CodeQL + rule tests"]
    B --> C["Build + unit/integration DB tests"]
    C --> D["Deploy staging + seed fixture"]
    D --> E["API journey + ZAP discovery"]
    E --> F["Security tests / active scan có phép"]
    F --> G{"Coverage + finding gate đạt?"}
    G -->|Không| H["Sửa code, config hoặc test"]
    H --> B
    G -->|Có| I["Promote release"]
```

### Tầng PR: phát hiện lỗi sớm

- SAST chạy trên source, ưu tiên rule taint nguồn HTTP/job → query execution sink.
- Test rule Semgrep/CodeQL tự viết bằng fixture dương tính và âm tính.
- Unit test repository với query đã bind và allowlist sort/identifier.
- Theo dõi việc thêm API raw SQL, query builder hoặc thư viện DB mới.

### Tầng integration: chứng minh semantics

- Database container/in-memory của test, dùng dữ liệu giả và quyền tối thiểu.
- Kiểm tra kết quả truy vấn, đường điều khiển, transaction rollback khi cần.
- Dùng bản database/driver thực của ứng dụng cho các ca cần ngữ nghĩa chính xác.
- Test authorization tách riêng và không dựa vào cùng một tài khoản.

### Tầng staging: kiểm chứng request thực

- Deploy đúng artifact, seed fixture theo role và tenant.
- ZAP khám phá endpoint/scope; kiểm tra auth health và request test thật tới controller.
- Chỉ active scan khi được phê duyệt; đặt rate limit, budget, exclude action ghi và điều kiện dừng.
- Tái hiện finding có bằng chứng, ghi ngoại lệ có hạn nếu cần.

### Quality gate không chỉ là “0 alert”

| Tình huống | Cách xử lý |
|---|---|
| SQLi đã xác minh trên endpoint có thể tới | Chặn promote theo policy, sửa nguyên nhân gốc |
| SAST tìm raw SQL nhưng chưa có khả năng tái hiện | `NEEDS_VERIFICATION`, ghi owner và kế hoạch điều tra |
| SAST false positive có bằng chứng prepared binding | Chỉnh rule/suppression hẹp, giữ fixture TN |
| ZAP không đăng nhập được, request chỉ trả `401` | `SCAN_INCOMPLETE`; không coi là quét sạch |
| Scanner lỗi hoặc database CodeQL thiếu module | `SCAN_FAILED`/coverage gap, không trả về 0 finding |
| DB staging có dữ liệu production hoặc không có rollback | Dừng kiểm thử, sửa môi trường trước khi tiếp tục |
| Query đã sửa, tests đạt, artifact đã deploy | Có thể đánh dấu `FIXED` sau readback evidence |

**Bảo mật artifacts:** ZAP request history có thể chứa cookie/token; Semgrep/CodeQL reports có thể chứa code snippet và literal nhạy cảm. Giới hạn quyền xem, che dữ liệu, không lưu payload/request body hoặc bản ghi database thật vào ticket, và đặt hạn lưu phù hợp.

## 14. Bài thực hành tổng hợp: API tìm kiếm báo cáo

**Bối cảnh giả định:** Dịch vụ Spring cung cấp `GET /api/reports?q=...&sort=...` cho buyer và admin. Bảng `reports` chứa dữ liệu của hai tenant trong database staging. SAST phát hiện `ReportRepository.findUnsafe` dùng string concatenation, nhưng ZAP chưa có SQLi alert. Người phát triển nói “đã dùng JdbcTemplate nên an toàn”.

### Nhiệm vụ 1 — Lập threat model và scope

Ghi rõ nguồn `q`/`sort`, repository sink, role có thể gọi, feature flag, artifact, database engine và tài khoản DB. Chỉ dùng fixture staging: buyer A, buyer B, tenant A/B và ba bản ghi giả. Nêu phạm vi loại trừ (production, thao tác ghi, API đối tác).

### Nhiệm vụ 2 — Xem code trước khi test

Xác minh `q` được ghép vào raw SQL hay bind; `sort` được chọn từ allowlist hay ghép trực tiếp. Kiểm tra wrapper `ReportRepository` và overload `JdbcTemplate` đang gọi. Nếu có JPA query native, xem vị trí SQL text và bound parameter.

### Nhiệm vụ 3 — Tạo oracle

Lập control cho tìm một title có sẵn, một title không có, và một title chứa dấu nháy. Dùng demo SQLite ở mục 4 để hiểu sự khác biệt giữa raw và bound query. Với staging, chỉ chạy kịch bản không phá hoại được owner phê duyệt, ghi ID/count của fixture giả.

### Nhiệm vụ 4 — Chạy SAST/DAST đúng phạm vi

- Chạy Semgrep rule tìm HTTP input → raw JDBC call; xác nhận TP/TN bằng fixture.
- Đọc CodeQL code flow nếu query suite có finding; kiểm tra extracted modules.
- Dùng ZAP proxy xác nhận request tìm kiếm đi vào ứng dụng sau login; nếu scan không có alert, phân tích coverage và endpoint reachability trước khi kết luận.
- Không gửi dữ liệu thật hoặc mật khẩu vào report; chỉ lưu route template, rule ID, kết quả và bằng chứng giảm thiểu.

### Nhiệm vụ 5 — Sửa và hồi quy

Tham số hóa `q`, allowlist `sort`/direction, bảo đảm tenant filtering được thực hiện phía server. Chạy unit/integration tests với DB driver thực, API tests ALLOW/DENY và quét lại SAST/DAST theo điều kiện đã phê duyệt. Ghi kết quả trước/sau trên cùng loại fixture.

### Nhiệm vụ 6 — Viết phiếu kiểm chứng

| Trường | Ghi gì? |
|---|---|
| Finding ID | Rule/query ID, CWE-89, file/dòng |
| Input source | HTTP `q` hoặc `sort`, role và content type |
| SQL sink | Method/argument chứa SQL text, driver, ORM |
| Artifact | Commit + image/build digest |
| Reachability | Route, flag, auth, role/tenant đã xác minh |
| Control | Binding, identifier allowlist, DB least privilege |
| Oracle | Test ID, fixture count, kỳ vọng và kết quả |
| DAST evidence | Method + route template, status, request correlation ID |
| Kết luận | Confirmed / Needs verification / False positive / Fixed |
| Giới hạn | Điều chưa kiểm, môi trường khác, dependency khác |
| Owner | Người chịu trách nhiệm sửa và test lại |

### Câu hỏi tự kiểm tra

1. **Đưa input vào `PreparedStatement` đã tự động an toàn chưa?** Chỉ với dữ liệu được **bind đúng vị trí**; SQL text dựng bằng nối chuỗi từ trước vẫn nguy hiểm.
2. **Cấm dấu nháy đơn có thể thay binding không?** Không. Đây là biện pháp dễ sai và phá hỏng dữ liệu hợp lệ.
3. **SQLi chỉ có ở form đăng nhập?** Không. Search, sort, export, batch jobs, message handlers và dữ liệu second-order đều có thể chứa sink.
4. **ZAP không báo SQLi nghĩa là CodeQL false positive?** Không. Cần xác nhận scanner có đi đúng endpoint/auth/nhánh và có oracle phù hợp không.
5. **Dùng ORM là miễn nhiễm SQLi?** Không. ORM có thể có raw/native query và interpolation không an toàn.
6. **Một `sort` là tên cột, có thể bind như value?** Thông thường không; dùng allowlist identifier và mapping tin cậy.
7. **SQLi đã sửa nhưng buyer B vẫn đọc được report A. Bài test đã đạt hết chưa?** Chưa. Đó là vấn đề authorization độc lập, cần ALLOW/DENY test và sửa.
8. **Vì sao cần test database engine thật?** SQL dialect, driver, placeholder và hành vi parser có thể khác với demo SQLite.
9. **HTTP 500 khi gửi input lạ là bằng chứng SQLi?** Không. Có thể do validation hoặc exception khác; cần chứng minh query semantics.
10. **Có nên dùng active scan lên production để có bằng chứng cuối cùng?** Không mặc định. Chỉ khi được cấp phép và đánh giá tác động riêng; bài học dùng môi trường cô lập và kiểm thử không phá hoại.

## 15. Checklist xác nhận trước khi đóng finding SQLi

- [ ] Đã xác định source không tin cậy, đường dataflow và SQL sink cụ thể.
- [ ] Đã phân biệt SQL text với bound values, identifier, sort/filter và stored procedure.
- [ ] Có phép thử trên database giả/in-memory hoặc staging cô lập, đúng phạm vi và quyền được cấp.
- [ ] Có control case hợp lệ, case không có dữ liệu và case biên; oracle không chỉ dựa vào HTTP status.
- [ ] Không thực hiện ghi/xóa dữ liệu, kéo dài truy vấn có chủ đích hoặc thu thập thông tin ngoài phạm vi.
- [ ] Đã kiểm tra role, tenant, feature flag, code artifact và quyền DB để đánh giá reachability/tác động.
- [ ] SQL parameter binding thực sự được driver áp dụng ở đúng vị trí dữ liệu.
- [ ] Identifier và sort/direction từ input có allowlist; validation không được nhầm với sanitizer phổ quát.
- [ ] Có regression tests với driver/database phù hợp, không chỉ SQLite demo.
- [ ] Semgrep/CodeQL rules/queries có fixture TP/TN và không bỏ qua wrappers/raw SQL API.
- [ ] ZAP có bằng chứng đã truy cập endpoint với auth hợp lệ; scan thất bại được ghi riêng.
- [ ] Báo cáo không chứa token, cookie, dữ liệu thật hoặc payload ngoài phạm vi; lưu đúng quyền/retention.
- [ ] False positive, Needs verification, Conditionally unreachable, Accepted risk và Fixed được phân loại theo bằng chứng.
- [ ] CI/CD có quality gate cho scanner health, test coverage, lỗi đã xác minh và ngoại lệ có hạn.

**Kết luận:** SQL injection không phải vấn đề “input chứa ký tự lạ”, mà là vấn đề **dữ liệu bị diễn giải thành cú pháp SQL**. SAST bằng Semgrep/CodeQL giúp tìm source-to-sink và code path đáng ngờ; DAST với ZAP hoặc API tests giúp xác minh hành vi trên ứng dụng đang chạy, với điều kiện auth, fixture và scanner coverage được thiết lập đúng. Một phép kiểm chứng đáng tin luôn có **môi trường cô lập, oracle đối chứng, bằng chứng về query/binding, giới hạn an toàn và test hồi quy**. Khi sửa nguyên nhân ở sink và đưa test vào CI/CD, nhóm có thể giảm cả rủi ro SQLi lẫn cảnh báo sai mà không cần thử nghiệm gây hại trên hệ thống thật.
