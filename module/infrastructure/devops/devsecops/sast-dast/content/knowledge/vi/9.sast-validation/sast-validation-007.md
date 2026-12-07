# Tạo ví dụ tái hiện tối thiểu và kiểm thử có kiểm soát

Một cảnh báo SAST thường bắt đầu bằng một **giả thuyết**: “Dữ liệu không tin cậy có thể đến một thao tác nguy hiểm” hoặc “Đường xử lý này có thể thiếu kiểm tra quyền”. Muốn quyết định sửa mã, loại cảnh báo sai hay nâng mức ưu tiên, người kiểm thử cần **tái hiện điều kiện được cảnh báo** và quan sát bằng chứng.

Trong chương **Kiểm chứng SAST** của module **DEVSECOPS_SAST_DAST**, bài học này hướng dẫn xây **ví dụ tái hiện tối thiểu** (*minimal reproducible example*, MRE), kiểm thử trong môi trường cô lập, đối chiếu findings của Semgrep/CodeQL với hành vi thực tế và xác minh bản sửa. Các ví dụ tập trung vào SQL injection, phân quyền theo đối tượng (BOLA/IDOR), cùng những nguyên tắc có thể áp dụng cho XSS, SSRF và lỗi xử lý file. OWASP ZAP được đặt đúng vai trò: kiểm tra hành vi của **ứng dụng đang chạy**, không thay thế việc hiểu đường dữ liệu trong mã.

Mục tiêu của bài không phải tìm cách khai thác hệ thống ngoài phạm vi. Chúng ta chỉ thao tác với **mã do mình kiểm soát, database trong bộ nhớ, dữ liệu giả và staging được cấp phép**.

Sau khi học, bạn có thể:

- Biến một finding SAST thành giả thuyết có thể kiểm chứng: **đầu vào → đường xử lý → điểm lỗi → kết quả quan sát được**.
- Tạo MRE vừa đủ nhỏ để cô lập nguyên nhân, nhưng giữ lại điều kiện bảo mật quan trọng như principal, quyền, sanitizer và framework.
- Viết cả **positive test** (xác nhận hành vi đúng) lẫn **negative test** (chứng minh hành vi bị cấm phải bị chặn).
- Tách **demo chứng minh mã có lỗi** khỏi **regression test xác minh mã đã sửa**.
- Dùng log, đường dữ liệu, test report và metadata phiên bản làm bằng chứng triage mà không đưa secret/PII vào báo cáo.
- Nhận diện trường hợp không tái hiện được do thiếu quyền, thiếu dữ liệu, rule sai phạm vi hoặc phiên bản quét không trùng bản triển khai.
- Tích hợp bước xác minh với SAST, unit/integration test và DAST có kiểm soát trong CI/CD.

## 1. “Tái hiện được” nghĩa là gì?

Một cảnh báo có thể được xem xét qua bốn mức bằng chứng khác nhau:

| Mức | Ví dụ bằng chứng | Kết luận hợp lý | Điều chưa chứng minh |
| --- | --- | --- | --- |
| **Rule match** | Semgrep báo phép nối chuỗi trong câu SQL | Cấu trúc mã khớp điều kiện rule | Dữ liệu có thực sự không tin cậy hay không |
| **Static flow** | CodeQL chỉ đường từ tham số request đến `execute` | Có đường dữ liệu bị nghi ngờ trong mô hình phân tích | Đường chạy có thể xảy ra trên bản triển khai không |
| **Controlled reproduction** | Test trên SQLite in-memory cho thấy input đổi ngữ nghĩa truy vấn | Lỗi có thể được chứng minh trong mô hình thử nghiệm | Ảnh hưởng với mọi driver, quyền và môi trường production |
| **Validated application behavior** | Staging, đúng commit, tài khoản test và route cho kết quả không đúng policy | Lỗi được xác nhận trong phạm vi bản triển khai và kịch bản đã thử | Mọi biến thể/role/endpoint khác đều đã được kiểm |

Một MRE tốt phải **trả lời được câu hỏi đang cần kiểm chứng**. Nếu câu hỏi là “hàm ghép dữ liệu không tin cậy vào SQL có rủi ro không?”, lab SQLite cô lập đã có thể cho bằng chứng mạnh. Nếu câu hỏi là “Alice có xem được đơn của Bob trong Spring API production không?”, cần thêm **authentication, authorization, routing và dữ liệu đúng chủ sở hữu**; một hàm Python rút gọn không đủ để kết luận về hệ thống thực.

### 1.1. Các thành phần của một MRE

Một MRE thường có:

1. **Điều kiện đầu vào:** phiên bản mã, ngôn ngữ, thư viện, cấu hình và giả định.
2. **Dữ liệu ban đầu:** tập dữ liệu rất nhỏ, hoàn toàn giả, có trạng thái đủ để lộ lỗi.
3. **Thao tác kiểm thử:** lời gọi hàm, request hoặc sự kiện tối thiểu kích hoạt đường đang xét.
4. **Quan sát thực tế:** giá trị trả về, trạng thái HTTP, hiệu ứng được ghi nhận, đường log đã làm sạch.
5. **Kỳ vọng an toàn:** hành vi nên xảy ra theo policy, không chỉ theo code hiện tại.
6. **Phép đối chứng:** thay một yếu tố để thấy nguyên nhân, ví dụ dùng query có tham số hoặc kiểm tra owner.
7. **Khả năng chạy lại:** lệnh thực thi, dependency, test và kết quả có thể được người khác xác nhận.

**“Tối thiểu” không đồng nghĩa “bỏ mọi ngữ cảnh”.** Nếu lỗ hổng phụ thuộc vào vai trò, tenant, transaction, reverse proxy hoặc sanitizer, phải giữ yếu tố đó trong MRE.

## 2. Giới hạn an toàn trước khi tái hiện

Trước khi tạo bất cứ phép thử nào, hãy ghi phạm vi và điều kiện dừng.

| Thành phần | Thiết lập khuyến nghị | Tránh |
| --- | --- | --- |
| **Nguồn mã** | Repository/lab được phép, bản sao nhỏ chỉ chứa logic cần xét | Sao chép khóa, token hoặc dữ liệu nội bộ vào mã thử |
| **Cơ sở dữ liệu** | SQLite `:memory:` hoặc DB staging với dữ liệu giả | Chạy kiểm thử phá hoại trên DB khách hàng |
| **Ứng dụng đang chạy** | Localhost hoặc staging được chủ sở hữu cho phép | Gửi probe tới production/host ngoài scope |
| **Tài khoản** | User A/B, admin test với quyền đúng kịch bản | Dùng tài khoản người thật hoặc chia sẻ token admin |
| **HTTP request** | Method, endpoint, tốc độ và thao tác đã phê duyệt | Tự ý fuzz/active scan trên chức năng có tác dụng phụ |
| **Bằng chứng** | Giá trị giả, credential đã che, test log tối thiểu | Lưu cookie, bearer token, response chứa PII vào artifact |
| **Thời gian** | Cửa sổ quét, timeout và cơ chế dừng | Để scanner thử vô hạn hoặc vượt thời gian được phép |

**Quy tắc dừng:** nếu request vượt host được cấp phép, làm thay đổi dữ liệu ngoài kịch bản, gây lỗi hàng loạt hoặc cần quyền không được phê duyệt, dừng bài thử và ghi phần chưa xác minh. Không mở rộng thử nghiệm chỉ để “làm cho lỗi xuất hiện”.

### 2.1. SAST và DAST cần môi trường khác nhau

SAST có thể phân tích một file mà **không cần chạy API**. DAST phải có ứng dụng đang chạy, định tuyến được và tài khoản/test data phù hợp. Vì vậy:

- **MRE cho SAST:** có thể là một file Java/Python/TypeScript và rule cụ thể.
- **MRE cho lỗi hành vi:** có thể cần API test hoặc Spring application context.
- **MRE cho cấu hình runtime:** có thể cần reverse proxy, cookie, gateway hoặc service phụ.
- **MRE cho quyền đối tượng:** cần ít nhất **hai danh tính và hai đối tượng** được sở hữu khác nhau.

Một kết quả **không tái hiện được** trong mô hình quá đơn giản chưa đủ để đóng finding là false positive.

## 3. Quy trình thu nhỏ từ finding thật

Đọc finding theo thứ tự:

```mermaid
flowchart TD
    A["Finding SAST: rule, location, code flow"] --> B["Xác nhận đúng commit / rule / ngôn ngữ"]
    B --> C["Xác định source, sink hoặc permission check"]
    C --> D["Liệt kê điều kiện cần để đường lỗi xảy ra"]
    D --> E["Tạo lab với dữ liệu giả và quyền tối thiểu"]
    E --> F["Chạy test tái hiện + đối chứng"]
    F --> G{"Quan sát phù hợp giả thuyết?"}
    G -- "Có" --> H["Sửa nguyên nhân + regression test"]
    G -- "Không" --> I["Kiểm tra giả định, phạm vi, dataflow và lỗi test"]
    H --> J["Quét lại + xác minh trên bản triển khai nếu cần"]
    I --> K["Triage: chưa xác minh / false positive có căn cứ / coverage gap"]
```

### 3.1. Mẫu thu nhỏ từng bước

Giả sử CodeQL báo `request parameter → formatSQL() → database.execute()`:

1. **Giữ lại** hàm nhận input, hàm tạo SQL, lời gọi database và điều kiện chi phối chúng.
2. **Bỏ bớt** giao diện, log không liên quan, email, cache và phần hạ tầng không ảnh hưởng đường lỗi.
3. **Thay** DB thật bằng SQLite trong bộ nhớ nếu hành vi cần kiểm tương đương; ghi rõ giới hạn khi SQL dialect khác.
4. **Dùng** hai hoặc ba bản ghi giả, không sao chép dữ liệu thật.
5. **Chọn** input tối thiểu để phân biệt “chuỗi là dữ liệu” với “chuỗi bị diễn giải thành cú pháp”.
6. **Thêm** một biến thể sửa đúng cơ chế để làm đối chứng.
7. **Lưu** lệnh và kết quả chạy: Python version, commit hoặc phiên bản MRE, rule ID và kết quả test.

### 3.2. Không loại bỏ nhầm điều kiện gây lỗi

| Nếu nghi ngờ… | Phải giữ lại trong MRE… | Nếu loại bỏ sẽ gặp… |
| --- | --- | --- |
| SQL injection qua hàm wrapper | Hàm tạo câu query, nguồn input và database sink | Không còn đường source–sink |
| BOLA/IDOR | ID object, principal A/B, owner/tenant và policy | Test một user không chứng minh được truy cập chéo |
| XSS khi render | Ngữ cảnh HTML/attribute/DOM sink | Chỉ nhìn JSON thô nên không thấy trình duyệt diễn giải |
| SSRF qua redirect | Chính sách URL, redirect và mạng thử nghiệm cô lập | Không phản ánh đường đích thực |
| Lỗi Spring `@PreAuthorize` | Spring context, proxy, cách gọi method | Gọi trực tiếp một Java object bỏ qua interceptor |
| Lỗi transaction | Thứ tự nhiều bước ghi, trạng thái DB và rollback | Không có tác dụng phụ cần kiểm |

**Nguyên tắc bảo toàn:** sau mỗi lần bỏ thành phần, chạy lại một phép thử nhỏ. Nếu hiện tượng mất đi, thành phần vừa bỏ có thể là điều kiện quan trọng hoặc việc thu nhỏ đã thay đổi bản chất lỗi.

## 4. Lab chạy hoàn toàn trong bộ nhớ: SQL injection và BOLA

Ta sẽ tạo một file `lab_orders.py` dùng **chỉ Python standard library** (`sqlite3` và `unittest`). Không có server, network, database bên ngoài hoặc credential. Lab minh họa ba hàm:

- `find_order_unsafe`: dùng phép nối chuỗi vào SQL — ví dụ có chủ ý không an toàn.
- `find_order_parameterized_only`: SQL đã có tham số nhưng không kiểm tra owner — giúp phân biệt injection và authorization.
- `find_order_authorized`: SQL có tham số và ràng buộc owner từ danh tính đã xác minh — hành vi kỳ vọng của use case “chỉ xem đơn của mình”.

### 4.1. Toàn bộ file mẫu

```python
# lab_orders.py -- CHỈ DÙNG TRONG LAB CÔ LẬP
import sqlite3
import unittest


def make_db():
    """Database trong bộ nhớ, hoàn toàn dùng dữ liệu giả."""
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    conn.executescript("""
        CREATE TABLE orders (
            id TEXT PRIMARY KEY,
            owner_id TEXT NOT NULL,
            total_cents INTEGER NOT NULL
        );
        INSERT INTO orders VALUES ('A1', 'alice', 120000);
        INSERT INTO orders VALUES ('B2', 'bob',   180000);
    """)
    return conn


def to_dict(row):
    return dict(row) if row is not None else None


def find_order_unsafe(conn, order_id):
    """Ví dụ cố ý không an toàn: nối input vào SQL."""
    sql = (
        "SELECT id, owner_id, total_cents "
        "FROM orders WHERE id = '" + order_id + "'"
    )
    return to_dict(conn.execute(sql).fetchone())


def find_order_parameterized_only(conn, order_id):
    """Không ghép SQL, nhưng chưa kiểm tra quyền sở hữu."""
    row = conn.execute(
        "SELECT id, owner_id, total_cents FROM orders WHERE id = ?",
        (order_id,),
    ).fetchone()
    return to_dict(row)


def find_order_authorized(conn, order_id, verified_user_id):
    """
    Giả định verified_user_id lấy từ auth context của server,
    không lấy tùy ý từ query/body của client.
    """
    row = conn.execute(
        "SELECT id, owner_id, total_cents FROM orders "
        "WHERE id = ? AND owner_id = ?",
        (order_id, verified_user_id),
    ).fetchone()
    return to_dict(row)


class ControlledReproductionTests(unittest.TestCase):
    def setUp(self):
        self.conn = make_db()

    def tearDown(self):
        self.conn.close()

    def test_01_unsafe_sql_interprets_input_as_query_syntax(self):
        # Chỉ là probe vô hại với DB trong bộ nhớ.
        probe = "' OR '1'='1"
        observed = find_order_unsafe(self.conn, probe)
        # Hàm lẽ ra không tìm thấy ID đúng bằng probe.
        # Việc lấy được một hàng minh họa điều kiện SQL đã đổi.
        self.assertIsNotNone(observed)

    def test_02_safe_sql_does_not_interpret_probe(self):
        probe = "' OR '1'='1"
        observed = find_order_authorized(
            self.conn, probe, "alice"
        )
        self.assertIsNone(observed)

    def test_03_parameterization_alone_does_not_enforce_owner(self):
        # Giả sử Alice có thể gọi hàm này với ID của Bob.
        observed = find_order_parameterized_only(
            self.conn, "B2"
        )
        self.assertEqual(observed["owner_id"], "bob")

    def test_04_alice_cannot_read_bobs_order(self):
        observed = find_order_authorized(
            self.conn, "B2", "alice"
        )
        self.assertIsNone(observed)

    def test_05_alice_can_read_own_order(self):
        observed = find_order_authorized(
            self.conn, "A1", "alice"
        )
        self.assertEqual(observed["id"], "A1")
        self.assertEqual(observed["owner_id"], "alice")


if __name__ == "__main__":
    unittest.main()
```

Chạy trên máy lab có Python 3 và không cần cài package ngoài:

```bash
python -m unittest -v lab_orders
```

**Kỳ vọng:** năm test pass khi ví dụ và môi trường đúng như đã viết. Điều này **không có nghĩa mã `find_order_unsafe` an toàn**. Test 01 cố tình kiểm chứng rằng hành vi dễ bị tấn công *có tồn tại* trong hàm không an toàn. Test 03 cố tình chứng minh thiếu owner check khi gọi hàm chỉ tham số hóa SQL.

### 4.2. Đọc đúng ý nghĩa từng test

| Test | Điều kiện | Bằng chứng | Diễn giải |
| --- | --- | --- | --- |
| 01 | Probe chỉ trên DB in-memory gọi hàm không an toàn | Kết quả khác với tìm đúng ID | Minh họa SQL bị ảnh hưởng bởi input |
| 02 | Cùng probe với query có tham số và owner scope | Không tìm thấy hàng | Bản sửa không diễn giải chuỗi probe thành cú pháp |
| 03 | Gọi hàm chỉ lọc ID với đơn của Bob | Trả bản ghi owner Bob | Parameterization **không thay thế authorization** |
| 04 | Alice yêu cầu đơn Bob qua hàm có owner scope | Không có dữ liệu | Đường truy vấn đã ngăn truy cập chéo trong mô hình test |
| 05 | Alice yêu cầu đơn Alice | Có bản ghi hợp lệ | Fix không chặn chức năng đúng quyền |

Một **test tái hiện lỗ hổng** có thể PASS khi nó quan sát được hành vi nguy hiểm. Trong khi đó, một **security regression test dùng để gate CI** phải PASS khi hệ thống **ngăn được hành vi nguy hiểm**. Đừng đưa nguyên test 01/03 làm tiêu chí “ứng dụng an toàn” cho sản phẩm; chúng thuộc nhóm test minh họa các phiên bản lỗi, còn test 02/04/05 kiểm tra chính sách mong muốn trên phiên bản đã sửa.

### 4.3. Vì sao probe tối thiểu có tác dụng?

Ở hàm không an toàn, input được nối thành:

```sql
SELECT id, owner_id, total_cents
FROM orders
WHERE id = '' OR '1'='1'
```

Biểu thức `OR '1'='1'` làm thay đổi điều kiện lọc. Trong lab, việc truy vấn trả về bản ghi chứng tỏ input đã đi vào **cú pháp SQL**, không còn được xem là một giá trị ID.

Trong hàm an toàn:

```sql
SELECT id, owner_id, total_cents
FROM orders
WHERE id = ? AND owner_id = ?
```

Driver truyền input như **giá trị tham số**, vì thế chuỗi probe không trở thành cấu trúc SQL. Điều kiện `owner_id = ?` giải quyết một vấn đề khác: giới hạn kết quả theo principal server đã xác minh.

Ví dụ này **không cần** payload phá hoại, quyền admin, truy vấn hệ thống hoặc dữ liệu thật. Hành vi của driver, SQL dialect và cơ chế thực thi có thể khác với DB của ứng dụng; đó là giới hạn cần ghi trong báo cáo MRE.

## 5. Biến kết quả tái hiện thành regression test

Một quy trình sửa đúng không dừng ở “đã cho thấy lỗi”. Cần đảm bảo các điều kiện bị cấm bị từ chối **sau mỗi lần thay đổi mã**.

### 5.1. Kiểm thử bất biến bảo mật

Với use case đọc đơn hàng, đặt các bất biến:

1. **Đầu vào là dữ liệu, không là cú pháp SQL.** Một chuỗi ID bất kỳ không được thay đổi cấu trúc truy vấn.
2. **Người dùng chỉ xem đối tượng trong phạm vi được phép.** Đơn của Bob không được trả cho Alice.
3. **Trường hợp hợp lệ vẫn hoạt động.** Alice xem được đơn của mình.
4. **Trạng thái lỗi không tiết lộ bí mật.** Với API thật, body không chứa câu SQL hoặc stack trace nhạy cảm.
5. **Tài nguyên phụ không thay đổi.** Một request đọc không được tạo tác dụng phụ ngoài thiết kế.

Các bất biến này có thể trở thành unit/integration tests. Khi có thêm vai trò admin, support hoặc tenant, phải mở rộng ma trận thay vì mặc định điều kiện owner áp dụng mọi use case.

### 5.2. “Red → Green” cho bản sửa

| Bước | Hành động | Kết quả mong đợi |
| --- | --- | --- |
| **Red** | Viết test khẳng định Alice không được xem đơn Bob trên code hiện tại | Test **thất bại** nếu code chưa có owner check |
| **Fix** | Chuyển truy vấn sang parameterized query + quyền object phù hợp | Nguyên nhân lỗi được loại bỏ |
| **Green** | Chạy lại test negative/positive | Test từ chối truy cập chéo và test đọc hợp lệ đều pass |
| **Rescan** | Quét SAST cùng rule, trên commit sửa | Finding được giải quyết hoặc có giải thích nếu rule còn báo |
| **Runtime verify** | Kiểm thử API staging đã triển khai commit sửa, trong phạm vi được phép | Hành vi HTTP và dữ liệu tuân theo policy |

Một test chỉ assert lỗi được báo ra dưới dạng `500` **không phải** test khắc phục SQL injection. Nó có thể chứng minh ứng dụng bị crash khi nhận input; cần assert hành vi an toàn ở đúng tầng.

### 5.3. Test phải phân biệt lỗi injection và lỗi authorization

Một cách sửa sai thường gặp: dùng parameterized query nhưng vẫn thực hiện `findById(id)` mà không kiểm tra caller. Phần injection đã được xử lý, nhưng BOLA vẫn tồn tại. Ngược lại, thêm `owner_id` vào SQL ghép chuỗi vẫn có thể để lộ SQL injection.

Vì vậy luôn giữ **hai tập test độc lập**:
- **SQL boundary:** input không can thiệp cấu trúc câu SQL.
- **Authorization boundary:** principal không thể thao tác ngoài owner/tenant/permission được giao.

## 6. MRE tĩnh và kết quả scanner: tái hiện cái gì?

Không phải mọi cảnh báo SAST cần chạy một ứng dụng web đầy đủ để kiểm chứng. Với một rule cấu trúc, có thể tạo **code mẫu nhỏ** rồi chạy chính rule đó.

Ví dụ nguồn giả:

```python
# unsafe_case.py
def query_bad(conn, raw_id):
    sql = "SELECT id FROM orders WHERE id = '" + raw_id + "'"
    return conn.execute(sql).fetchall()
```

Ví dụ sửa:

```python
# safe_case.py
def query_safe(conn, raw_id):
    return conn.execute(
        "SELECT id FROM orders WHERE id = ?",
        (raw_id,),
    ).fetchall()
```

Một bộ test rule tốt kiểm tra:
- Scanner **phát hiện** case không an toàn nếu rule hứa hẹn bắt hình dạng đó.
- Scanner **không báo** case an toàn vì có parameterization.
- Rule không chỉ khớp comment, string literal trong tài liệu hoặc tên method không liên quan.
- Nếu rule hứa hẹn taint/dataflow, có test dữ liệu qua biến trung gian và hàm wrapper.
- Nếu scanner không hỗ trợ dạng cú pháp/framework, phạm vi chưa được kiểm phải được ghi rõ.

**Đừng đánh giá một rule là đúng chỉ vì nó khớp một file viết riêng để “vừa mẫu”**. Cần các case âm để đo chất lượng rule và tránh false positive.

### 6.1. Gắn giả thuyết với một rule cụ thể

Bảng triage:

| Trường | Ví dụ | Cần xác minh |
| --- | --- | --- |
| Rule ID | `python.sql-string-concat` | Rule có đang bật và nạp đúng không |
| CWE | `CWE-89` | Có đúng cơ chế injection không |
| Location | `repository.py:42` | File/dòng thuộc commit nào |
| Source | HTTP query/body hoặc tham số hàm | Có do người gọi kiểm soát không |
| Sink | `cursor.execute` | Có thật là API thực thi SQL không |
| Propagation | Nối chuỗi/format/qua helper | Công cụ theo được những bước nào |
| Sanitizer/control | Prepared statement, allowlist | Bảo vệ có phù hợp sink không |
| Reproducer | `lab_orders.py`, test 01/02 | MRE có giữ điều kiện gây lỗi không |
| Outcome | Confirmed / FP / inconclusive | Kết luận có đủ bằng chứng chưa |

Nếu một rule gắn CWE-89 cho mọi lời gọi `execute`, nó có thể báo sai cả truy vấn hằng hoặc câu query đã tham số hóa. Cần phân tích metadata, rule implementation và đường dữ liệu trước khi xác nhận.

## 7. Thực hành với Semgrep trong một repository thử nghiệm

Giả định đã cài Semgrep và file `lab_orders.py` nằm trong thư mục thử nghiệm được phép. Một lệnh quét source là:

```bash
semgrep scan --config auto --json \
  --output semgrep-lab.json lab_orders.py
```

**Đọc lệnh đúng nghĩa:**
- `--config auto` chọn rule phù hợp theo cơ chế của phiên bản/nền tảng đang dùng; **không bảo đảm** phát hiện được mọi mẫu SQL injection.
- `lab_orders.py` giới hạn input quét; không phải toàn repository.
- `--json --output` ghi báo cáo; người review vẫn phải đọc cả log/warnings về parser, rule và số file đã phân tích.
- Nếu có kết quả **0 findings**, hãy kiểm tra rule thực sự có mẫu tương ứng và code đã được quét chưa. Không kết luận MRE an toàn chỉ từ con số 0.

### 7.1. Khi rule không phát hiện MRE

Đi theo thứ tự:

1. Lệnh scanner có chạy thành công không? Có lỗi cấu hình/parser không?
2. Rule thuộc nhóm CWE-89 có được nạp không?
3. Rule chỉ xét cú pháp cục bộ hay có dataflow?
4. Code dùng nối chuỗi, f-string, ORM, prepared statement hay wrapper khác mẫu rule?
5. Source có bị ignore/exclude không?
6. Rule đòi ngôn ngữ/framework hoặc option mà môi trường đang không có không?

Nếu scanner bỏ sót một lỗ hổng đã được chứng minh trong lab, đó là **giới hạn phát hiện của rule/cấu hình đang xét**, không tự có nghĩa toàn bộ SAST vô dụng. Hãy mở rộng test rule, bổ sung query hoặc dùng phương pháp khác, đồng thời ghi phần chưa bao phủ.

### 7.2. Dương tính giả cần đối chứng an toàn

Ví dụ có truy vấn tạo từ một tập hằng:

```python
SORT_COLUMNS = {
    "newest": "created_at",
    "amount": "total_cents",
}

def list_orders(conn, sort_key):
    column = SORT_COLUMNS.get(sort_key)
    if column is None:
        raise ValueError("Unsupported sort key")

    # Tên cột là hằng được chọn từ allowlist đóng.
    sql = "SELECT id FROM orders ORDER BY " + column
    return conn.execute(sql).fetchall()
```

Một rule chỉ tìm phép nối chuỗi gần `execute` có thể báo CWE-89. Khi triage, phải kiểm tra **mọi đường gán** đến `column` để chứng minh nó chỉ nhận một trong các tên cột hằng do ứng dụng định nghĩa. Đây có thể là false positive của rule quá rộng; không nên vội tắt rule cho toàn repository.

Điểm quan trọng: tham số hóa SQL dùng cho **giá trị dữ liệu**, không thay thế bằng placeholder cho tên cột/identifier ở mọi driver; allowlist đóng là cách phù hợp với phần cấu trúc SQL phải được chọn.

## 8. Thực hành với CodeQL: giữ đúng môi trường phân tích

CodeQL tạo **database mã** rồi chạy query. Một bài tái hiện liên hàm cần database chứa đủ code, dependency, phiên bản ngôn ngữ và query phù hợp.

Ví dụ CLI minh họa trên dự án Python, nếu đã có CodeQL CLI và query pack tương ứng:

```bash
codeql database create ./codeql-db \
  --language=python --source-root=.

codeql database analyze ./codeql-db codeql/python-queries \
  --format=sarif-latest --output=codeql-lab.sarif
```

Một finding có code flow có thể giúp lần:

```text
Input from request
    → parseOrderId(...)
    → service.lookup(...)
    → buildQuery(...)
    → cursor.execute(...)
```

**Điểm kiểm tra:**

- Database được trích xuất từ đúng **revision** và source root chưa?
- Có lỗi extraction, language parser, dependency hoặc module bị bỏ qua không?
- Query suite nào được chạy, có rule cho loại sink đang xét không?
- Code flow có xuyên qua hàm sanitize/allowlist hoặc authorization không?
- SARIF trỏ tới đúng file/dòng source, không phải bản checkout khác?
- Finding biến mất sau fix là vì **logic sửa** hay rule/analysis scope đã đổi?

Kết quả SARIF rỗng không chứng minh ứng dụng không có lỗ hổng khi query hoặc tập source chưa phù hợp.

### 8.1. Tạo MRE cho dataflow liên hàm

Nếu finding thực tế đi qua ba lớp controller → service → repository, **không thu nhỏ thành một phép nối chuỗi duy nhất** rồi tuyên bố đã xác minh engine liên hàm. Đối với năng lực phân tích đó, hãy giữ ít nhất:

- Hàm tạo source hoặc entrypoint.
- Các hàm truyền, trả về hoặc biến đổi dữ liệu.
- Sink cần tìm.
- Sanitizer/guard nếu có.
- Lời gọi và kiểu đủ để công cụ giải quyết quan hệ liên hàm.

Có thể tạo một phiên bản rút gọn thứ nhất **để xác minh lỗ hổng** và một phiên bản thứ hai **để kiểm tra khả năng phát hiện của rule liên hàm**. Hai câu hỏi khác nhau không nhất thiết dùng cùng một MRE.

## 9. Lỗi phân quyền: tái hiện ở mức service và ở mức HTTP

Với BOLA/IDOR, một MRE đơn vị chứng minh rằng một hàm đọc object theo ID mà thiếu owner scope. Nhưng để xác nhận lỗi ứng dụng, cần xem **người dùng thật sự có thể gọi đường đó không**, có policy ở middleware, database RLS hay tầng khác không.

### 9.1. Ma trận tối thiểu hai người dùng

Giả sử database test có:
- Đơn `A1` thuộc `alice`.
- Đơn `B2` thuộc `bob`.
- Principal `alice` và `bob` được xác thực trong test, không do caller tự khai tên.

| Người gọi | Đối tượng | Kỳ vọng | Điều kiện lỗi |
| --- | --- | --- | --- |
| Alice | A1 | Cho phép | Nếu bị từ chối, chính sách hoặc test setup cần xem |
| Alice | B2 | Không trả dữ liệu Bob | Nếu trả dữ liệu B2, có dấu hiệu BOLA |
| Bob | B2 | Cho phép | Bản vá không được phá trường hợp hợp lệ |
| Bob | A1 | Không trả dữ liệu Alice | Đảm bảo kiểm soát hai chiều |
| Anonymous | A1/B2 | Bị chặn theo auth policy | Phân biệt lỗi xác thực và lỗi quyền object |
| Admin test | A1/B2 | Theo quy tắc quản trị được khai báo | Không mặc định admin luôn có quyền mọi dữ liệu |

Với nhiều tenant, thêm các bản ghi và tài khoản của **tenant khác**; với update/delete, thêm kiểm tra **không có thay đổi dữ liệu** sau request bị từ chối.

### 9.2. MRE Spring Security cần giữ application context khi kiểm annotation

Ví dụ cảnh báo về lời gọi nội bộ:

```java
@Service
class OrderService {
    public OrderDto readOrder(long id) {
        return this.readRestricted(id);
    }

    @PreAuthorize("hasAuthority('ORDER_READ')")
    public OrderDto readRestricted(long id) {
        // Query hoặc đọc object minh họa.
        throw new UnsupportedOperationException();
    }
}
```

Với cấu hình method security **dựa trên Spring AOP proxy**, lời gọi `this.readRestricted(id)` có thể không đi qua interceptor bảo mật. Để kiểm chứng đúng vấn đề:

1. Chạy test trong Spring application context với method security được bật.
2. Gọi method **qua bean/proxy** cho trường hợp được bảo vệ.
3. Gọi entrypoint chứa `this.readRestricted(...)` và kiểm hành vi.
4. Dùng principal có/không có `ORDER_READ`; giữ kết quả response hoặc exception.
5. Sửa bằng đưa quyền vào entrypoint được gọi hoặc cấu trúc bean phù hợp; test lại.

Một unit test chỉ dùng `new OrderService()` có thể bỏ qua proxy và làm mất điều kiện cần kiểm. Ngược lại, chỉ đọc annotation cũng không chứng minh check có hiệu lực.

### 9.3. Khi nào có thể loại false positive BOLA?

Chỉ khi có bằng chứng rằng chính sách quyền **thực sự được thực thi**, chẳng hạn:
- Query repository giới hạn theo owner/tenant từ principal server đã xác minh.
- Authorization policy ở service luôn được gọi trước khi trả/ghi object.
- DB Row-Level Security hoạt động đúng trên connection/role của ứng dụng và không bị bypass.
- Integration test với hai danh tính xác nhận truy cập chéo bị chặn.

Nói “controller có `@PreAuthorize`” là chưa đủ nếu annotation chỉ kiểm một role chung hoặc có đường gọi bỏ qua interceptor.

## 10. Kiểm thử động có kiểm soát và vai trò của ZAP

SAST chứng minh giả thuyết dựa trên source/IR. DAST gửi request tới **bản triển khai thực tế** để xác minh hành vi. Một lượt baseline/passive ZAP có thể giúp kiểm tra một số phản hồi, header và cấu hình, nhưng **không tự kiểm tra đầy đủ SQL injection hay BOLA**.

Nếu dự án cho phép kiểm thử động, quy trình hợp lý:

1. Chọn staging/local sandbox, ghi deployment ID hoặc image digest và commit.
2. Xác nhận host, route, HTTP method và kiểu scan được cho phép.
3. Seed dữ liệu giả; tạo tài khoản Alice/Bob và role cần thiết.
4. Kiểm tra đăng nhập bằng endpoint an toàn hoặc dấu hiệu phiên đáng tin; tránh nhầm response `401` với kết quả bảo mật.
5. Gửi **kịch bản kiểm thử cụ thể** theo API contract với input đã định trước.
6. So sánh response và tác dụng phụ với bảng kỳ vọng; không chỉ xem status.
7. Thu hồi secret/session, dọn dữ liệu và lưu bằng chứng đã lọc.

### 10.1. Ví dụ request dạng khái niệm

```http
GET /api/orders/B2 HTTP/1.1
Host: staging.example.test
Accept: application/json
Cookie: session=<redacted-alice-test-session>
```

Kỳ vọng khi Alice không có quyền xem B2: API không trả dữ liệu của Bob; status có thể là `403` hoặc `404` tùy contract. Điều phải xác minh là **không rò nội dung, không có side effect và phiên thực sự thuộc Alice**.

`staging.example.test` là host giả định. Không sao chép cookie thật vào issue. Không thử request lên hệ thống không thuộc phạm vi được cấp phép.

### 10.2. Khi dùng ZAP

Ví dụ baseline thụ động trong staging đã được cho phép:

```bash
zap-baseline.py -t https://staging.example.test -J zap-baseline.json
```

Kết quả này **không đủ** để đóng finding SQL injection hoặc BOLA nếu chưa có kịch bản/đường truy cập phù hợp. Với quét xác thực, cần cấu hình authentication, context, users, session handling và route/API schema theo ứng dụng. Active scan chỉ chạy khi có scope và biện pháp kiểm soát tác dụng phụ rõ ràng.

**Không lấy việc scanner trả “0 alerts” làm chứng minh âm tính** nếu nó không đăng nhập thành công, không crawl đúng endpoint hoặc không kích hoạt trạng thái nghiệp vụ cần thiết.

## 11. Dương tính giả: làm sao chứng minh có căn cứ?

Một false positive là **finding không phản ánh lỗi thực trong ngữ cảnh đã xác minh**, không đơn giản là cảnh báo khó tái hiện.

### 11.1. Ví dụ rule thấy phép nối SQL nhưng đầu vào chỉ từ allowlist

```python
ALLOWED_ORDER = {
    "latest": "created_at DESC",
    "oldest": "created_at ASC",
}

def order_by_sql(key):
    clause = ALLOWED_ORDER.get(key)
    if clause is None:
        raise ValueError("Unknown ordering")
    return "ORDER BY " + clause
```

Có phép nối chuỗi, nhưng `clause` chỉ từ tập hằng do ứng dụng định nghĩa, giả định không có đường gán khác. Một rule quá rộng có thể báo SQL injection.

Để kết luận false positive:

1. Xác nhận mọi cách gọi `order_by_sql` và đầu vào của `key`.
2. Kiểm tra dictionary thực sự là tập được kiểm soát, không nhận phần tử động từ user.
3. Kiểm tra kết quả không bị nối thêm dữ liệu khác trước sink.
4. Tạo negative test với input không thuộc key cho phép.
5. Ghi bằng chứng và quy tắc/khoảng thời gian xem xét lại.

Không nên loại finding chỉ vì hàm tên `sanitize` hoặc vì test với một input không gây lỗi.

### 11.2. Những tình huống “chưa tái hiện” khác false positive

| Trạng thái | Bằng chứng | Kết luận nên ghi |
| --- | --- | --- |
| Không chạy được MRE vì thiếu dependency | Build/extraction lỗi | **Blocked / incomplete**, không phải FP |
| Có đường code nhưng feature flag tắt trên staging | Config staging | **Not reproduced in this deployment**, cần xét môi trường khác |
| SAST báo source→sink, test chưa có user đúng quyền | Thiếu session hoặc test data | **Inconclusive**, thiếu điều kiện |
| Rule báo chuỗi chỉ xuất phát từ allowlist hằng, đã chứng minh mọi đường | Code và tests xác nhận | **False positive có căn cứ** |
| Rule báo lỗi thật trong code nhưng route chỉ được admin nội bộ dùng | Đường truy cập bị giới hạn | **Finding cần đánh giá rủi ro**, không tự là FP |
| Finding biến mất sau thay đổi rule/exclude | Scan metadata khác nhau | **Coverage/config changed**, chưa chứng minh đã sửa |

### 11.3. Tránh suppress quá rộng

Nếu cần suppress finding đã chứng minh sai:
- Chỉ suppress vị trí/rule cụ thể, không tắt toàn CWE hoặc toàn module.
- Ghi owner, lý do, bằng chứng kiểm tra và điều kiện xem lại.
- Thêm test rule tránh lặp false positive nếu có thể.
- Giữ khả năng thấy findings mới cùng loại ở nơi khác.
- Nếu code hoặc framework thay đổi, xem lại suppress.

## 12. Âm tính giả: khi lab có lỗi nhưng scanner không báo

Đây là cơ hội cải thiện **coverage của rule**, không phải lý do bỏ qua lab.

Một số nguyên nhân:

- Mã nguồn không nằm trong scanner scope.
- Rule không bật, config load lỗi hoặc ngôn ngữ không được hỗ trợ.
- Scanner chỉ bắt phép nối trực tiếp trong `execute`, không theo biến trung gian.
- Dữ liệu đi qua wrapper, reflection, callback hoặc async mà engine không mô hình hóa.
- Sink thực tế là API của thư viện riêng, chưa được nhận diện.
- Code build từ nhánh/profiles khác, hoặc database CodeQL thiếu module.
- Rule có giả định sanitizer/validation không phù hợp với ứng dụng.

Để điều tra, hãy giữ **một cặp test**:

```text
P1: Input không tin cậy -> SQL concat -> execute   (mong đợi rule báo)
N1: Input không tin cậy -> placeholder -> execute  (mong đợi rule không báo)
```

Sau đó mở rộng:
- P2: dữ liệu đi qua một hàm wrapper.
- P3: dữ liệu đi qua biến/field trung gian.
- N2: tên cột chỉ được chọn qua allowlist hằng.
- N3: mã nằm trong comment hoặc chuỗi demo, không phải lời gọi runtime.

Nếu scanner bỏ P2/P3, cần mô tả rõ **giới hạn hiện tại** thay vì phóng đại rule có dataflow liên hàm đầy đủ.

## 13. Dấu vết bằng chứng: tái hiện được mà không lộ bí mật

Một người khác phải có thể đọc issue và lặp lại kết quả **trong môi trường được phép**, nhưng không cần có secret thật.

### 13.1. Mẫu hồ sơ tái hiện

```yaml
# Biểu mẫu báo cáo minh họa, không phải schema của scanner.
reproduction:
  finding_id: "SAST-EXAMPLE-007"
  rule_id: "example/sql-concat-to-execute"
  cwe: "CWE-89"
  conclusion: "confirmed-in-isolated-lab"
  source_revision: "commit-sha-of-code-being-reviewed"
  scanner:
    name: "Semgrep-or-CodeQL"
    version: "record-actual-version"
    ruleset: "record-actual-ruleset-and-version"
  scope:
    source_file: "lab_orders.py"
    test_environment: "local-sqlite-memory"
    real_services_contacted: false
  hypothesis: >
    Dữ liệu ID nối vào câu SQL có thể thay đổi cấu trúc truy vấn.
  setup: "Python 3; only standard library; fake rows A1/B2"
  command: "python -m unittest -v lab_orders"
  observed:
    vulnerable_variant: "Returns a row for a non-existent ID probe"
    corrected_variant: "No row for same probe"
  expected_security_behavior: >
    ID chỉ được xử lý như giá trị; user không xem được object ngoài quyền.
  limitations:
    - "SQLite in-memory, không phải database production"
    - "Chưa kiểm tra endpoint HTTP hoặc session thật"
  verification:
    - "unit-and-negative-tests-passed"
    - "sast-rescan-on-fix-commit-pending"
  owner: "backend-team"
```

Tất cả giá trị đều là minh họa. Với finding thật, thay bằng thông tin đo được. Nếu ghi `confirmed-in-isolated-lab` thì **không** tự nâng thành “confirmed production exploit”.

### 13.2. Những gì nên và không nên đính kèm

**Nên lưu:**
- Commit SHA, module, phiên bản scanner/rule, error/warning liên quan.
- MRE chỉ dùng dữ liệu giả, file test và lệnh chạy.
- Expected vs actual, assertions, status code hoặc giá trị đã được làm sạch.
- Điều kiện tiên quyết: role, feature flag, loại DB, routing, cấu hình cần có.
- Bản vá, regression test, kết quả quét lại và các khoảng trống còn lại.

**Không nên lưu:**
- Cookie, bearer token, mật khẩu, khóa private hoặc chuỗi kết nối DB.
- Dữ liệu người dùng thật/PII trong HTTP response và ảnh chụp.
- Toàn bộ proxy history nếu chứa credential.
- Payload hoặc truy vấn làm thay đổi/xóa dữ liệu ngoài lab.
- Kết luận “mọi môi trường đã an toàn” khi chỉ chạy test cục bộ.

## 14. Phân loại kết quả và quyết định tiếp theo

```mermaid
flowchart TD
    A["Đã chạy MRE / test?"] --> B{"Môi trường và tiền điều kiện đầy đủ?"}
    B -- "Không" --> C["Inconclusive / blocked: ghi thiếu gì"]
    B -- "Có" --> D{"Có tái hiện hành vi trái policy?"}
    D -- "Có" --> E["Confirmed trong scope; sửa + regression test"]
    D -- "Không" --> F{"Có chứng minh đường code an toàn?"}
    F -- "Có" --> G["False positive có bằng chứng"]
    F -- "Không" --> H["Not reproduced; mở rộng điều kiện/kiểm thử"]
    E --> I["SAST rescan + test trên bản triển khai"]
    G --> J["Suppress hẹp / cải thiện rule"]
```

### 14.1. Quy tắc ra quyết định

| Kết quả | Hành động phù hợp |
| --- | --- |
| **Confirmed** | Ưu tiên theo tác động, sửa đúng cơ chế, thêm regression test, quét và kiểm thử lại |
| **False positive** | Ghi rõ kiểm soát và bằng chứng; điều chỉnh rule/suppress hẹp |
| **Inconclusive** | Nêu điều kiện thiếu, người phụ trách, cách thu thập bằng chứng tiếp theo |
| **Not reproducible in tested environment** | Không suy rộng; đối chiếu feature flag, principal, config, revision và dữ liệu |
| **Scanner did not detect known lab issue** | Điều tra rule/scope/engine; bổ sung test rule hoặc phân tích thủ công |
| **Fixed in code but not deployed** | Xác minh build/artifact/release đã nhận patch trước khi đóng trạng thái runtime |

### 14.2. Mức nghiêm trọng không lấy từ độ “ấn tượng” của probe

Một probe tạo kết quả bất ngờ là bằng chứng kỹ thuật, nhưng việc ưu tiên phải xét:

- Đường truy cập được từ Internet, nội bộ hoặc chỉ tác vụ nền.
- Có cần đăng nhập, quyền cụ thể và dữ liệu/feature flag không.
- Tác động tới bí mật, tính toàn vẹn hoặc khả dụng.
- Quyền của database/service và kiểm soát mạng.
- Khả năng kẻ tấn công điều khiển input, mức độ thực tế của đường khai thác.
- Quyền và dữ liệu bị ảnh hưởng ở phiên bản ứng dụng đang vận hành.

Không dùng điểm severity trong rule làm kết luận cuối cùng về CVSS hoặc mức tác động.

## 15. Những lỗi thường gặp khi viết MRE

| Sai lầm | Vì sao gây sai kết luận | Cách sửa |
| --- | --- | --- |
| MRE quá tối giản, bỏ hết auth | Không còn điều kiện phát sinh BOLA | Giữ hai principal, dữ liệu khác owner và policy |
| Chỉ viết test thành công | Không kiểm được hành vi bị cấm | Thêm negative tests, cross-user và cross-tenant |
| Tạo test chỉ để scanner “thấy đỏ” | Bị phụ thuộc hình dạng rule, không đo tính đúng | Kiểm cả hành vi độc lập với scanner |
| Test dùng tài khoản admin duy nhất | Admin có thể xem mọi object đúng policy | Dùng buyer A/B, admin và dữ liệu tương ứng |
| Unit test gọi `new Service()` rồi kết luận Spring annotation không chạy | Không có proxy/application context | Thêm integration test qua Spring-managed bean |
| Scanner không báo nên gọi code an toàn | Rule hoặc scope có thể thiếu | Kiểm scanner health và capability; giữ lab đã chứng minh lỗi |
| MRE dùng DB thật | Tạo tác dụng phụ và lộ dữ liệu | SQLite in-memory hoặc DB test cô lập |
| Dùng lỗi `500` làm bằng chứng chắc chắn có injection | 500 có thể do nhiều nguyên nhân | Xem source→sink và kiểm chứng thay đổi ngữ nghĩa |
| Finding biến mất nên đóng ngay | Có thể file/rule bị loại khỏi scan | So sánh scope/rules và test regression |
| Đưa toàn bộ response và cookie vào ticket | Rò dữ liệu, tăng phạm vi sự cố | Redaction tại nguồn, artifact tối thiểu |
| Chỉ thử đường đi qua giao diện | Client-side validation có thể che lỗi server | Unit/API test trực tiếp trong phạm vi cho phép |
| Sao chép payload demo sang production | Ngoài phạm vi an toàn, rủi ro dịch vụ | Giữ thử nghiệm trong lab/staging đã phê duyệt |

## 16. Đưa bước tái hiện và xác minh vào CI/CD

Mục tiêu CI/CD là biến một lần kiểm chứng thủ công thành **bài test có thể lặp lại, nhỏ và đáng tin**, đồng thời giữ SAST/DAST đúng phạm vi.

### 16.1. Quy trình đề xuất

```mermaid
flowchart LR
    A["PR / commit"] --> B["SAST: Semgrep/CodeQL"]
    B --> C["Triage finding và tạo MRE cô lập"]
    C --> D["Viết negative/positive regression tests"]
    D --> E["Sửa code và chạy unit/integration"]
    E --> F["SAST quét lại đúng revision"]
    F --> G["Deploy staging cô lập"]
    G --> H["DAST/API scenario có kiểm soát"]
    H --> I["Báo cáo bằng chứng, coverage và quyết định release"]
```

**Không cần DAST trên từng finding.** Với lỗ hổng chỉ biểu hiện trong code local hoặc message worker, unit/integration test phù hợp có thể cung cấp bằng chứng tốt hơn. Với lỗi phụ thuộc gateway/session/header hoặc chính sách quyền nhiều vai trò, cần kiểm tra đường runtime thực.

### 16.2. Phân tách ba loại failure

| Nhóm | Ví dụ | Ý nghĩa với gate |
| --- | --- | --- |
| **Scanner failure** | Semgrep không nạp rule; CodeQL extractor lỗi hoặc source root rỗng | Analysis incomplete; không được xem là 0 findings |
| **Security test failure** | Alice đọc được đơn Bob sau fix; query không còn tham số hóa | Regression bảo mật; cần sửa |
| **Environment/test fixture failure** | DB test không khởi tạo; token staging hết hạn | Không đủ bằng chứng; sửa fixture/session và chạy lại |

Một job kết thúc exit code 0 nhưng scanner bỏ qua toàn bộ tệp quan trọng vẫn là vấn đề **coverage**. Ngược lại, một test demo cố ý quan sát hành vi lỗi có thể pass mà không nói lên trạng thái sản phẩm.

### 16.3. Pseudocode pipeline

```yaml
# Pseudocode chính sách; không phải cấu hình thực thi của CI cụ thể.
security_validation:
  pr:
    run:
      - sast_scan_exact_commit
      - unit_security_regression_tests
      - relevant_integration_tests
    require:
      - scanner_completed_with_expected_scope
      - security_invariants_pass
    store:
      - tool_and_rule_versions
      - file_and_module_coverage
      - findings_with_redacted_evidence

  staging:
    preconditions:
      - approved_target_and_time_window
      - isolated_test_data
      - scoped_test_accounts
      - deployment_matches_fix_commit
    run:
      - targeted_api_authorization_tests
      - approved_dast_checks
    always:
      - redact_reports
      - revoke_test_credentials_if_applicable
      - clean_test_data

  triage:
    statuses:
      - confirmed
      - false_positive_with_evidence
      - inconclusive
      - not_reproduced_in_scope
    require_owner_and_rationale: true
```

Khi chuyển thành workflow thật, chọn CI phù hợp, cấu hình secret store, giới hạn thời gian chạy, quyền trên artifact và logic dọn dẹp khi job thất bại hoặc bị hủy. Không đưa credential vào source hoặc test fixture.

## 17. Bài tập tự luyện

### Bài A — Scanner báo SQL injection nhưng test không thấy gì

**Đề:** CodeQL có đường input → `execute`. Test SQLite local không tái hiện vì database của sản phẩm dùng API có placeholder khác.

**Cách phân tích:** xác định điểm khác nhau giữa lab và runtime (driver, SQL dialect, placeholder, wrapper, query builder). MRE SQLite chỉ xác minh một cơ chế tương đương, không thay thế kiểm tra cách driver của sản phẩm thực sự gọi SQL. Điều chỉnh môi trường thử nghiệm cho phù hợp hoặc bổ sung integration test trên DB test được phép. Không tự đóng false positive.

### Bài B — Đã có query có tham số, nhưng user vẫn đọc chéo

**Đề:** API gọi `findById(id)` với JPA; không còn chuỗi SQL ghép nhưng Alice có thể xem đơn Bob.

**Cách phân tích:** đây là lỗi **phân quyền theo đối tượng**, không phải bằng chứng SQL injection. Cần kiểm tra owner/tenant từ principal đã xác minh, test A→B và B→A, kèm chức năng hợp lệ A→A/B→B.

### Bài C — Rule có false positive do allowlist

**Đề:** Semgrep báo đoạn `ORDER BY` ghép chuỗi nhưng tên cột chỉ được chọn từ mapping hằng.

**Cách phân tích:** truy tìm mọi đường tạo giá trị, bảo đảm không có thay đổi động của mapping, viết test input lạ bị từ chối. Nếu chứng minh đủ, ghi false positive với bằng chứng và cải thiện rule/ngoại lệ hẹp.

### Bài D — MRE bỏ middleware

**Đề:** Developer sao chép một phương thức Spring vào unit test, gọi bằng `new` và chứng minh `@PreAuthorize` không hoạt động.

**Cách phân tích:** test đó không giữ Spring-managed proxy. Tạo integration test với application context và method security đúng cấu hình, thử đường gọi qua bean và self-invocation để xác định thực sự có bypass hay không.

### Bài E — DAST báo 0 alerts vì hết phiên

**Đề:** ZAP quét staging trong 40 phút, token test hết hạn sau 15 phút; nhiều route trả `401`.

**Cách phân tích:** không thể kết luận các route riêng tư an toàn. Ghi coverage gap, bổ sung session healthcheck/renewal có kiểm soát hoặc chia lượt scan và chạy lại trong phạm vi được phê duyệt.

### Bài F — Bản vá đã merge nhưng staging vẫn còn lỗi

**Đề:** Regression test ở commit mới pass, nhưng staging trả dữ liệu sai.

**Cách phân tích:** kiểm tra image digest, commit build, cache, feature flag, deployment rollout và route tới service; có thể staging còn chạy artifact cũ. Không suy từ test của commit mới sang bản triển khai chưa cập nhật.

### Bài G — Test bị flaky do trạng thái dùng chung

**Đề:** Bài test cross-user lúc pass, lúc fail vì các test cùng ghi vào một DB staging chia sẻ.

**Cách phân tích:** cô lập fixture, reset dữ liệu và định danh bản ghi, tránh phụ thuộc thứ tự chạy; nếu không thể cô lập, đánh dấu test inconclusive và sửa môi trường. Không sử dụng kết quả flaky để khẳng định không có lỗ hổng.

### Bài H — Một cảnh báo không thể tái hiện trong staging

**Đề:** Finding SAST thuộc code bị feature flag tắt trên staging; trên branch phát hành flag có thể bật.

**Cách phân tích:** ghi “not reproduced in tested staging configuration”, không tự xóa finding. Xem môi trường, thời điểm và rủi ro nếu flag thay đổi; review code và test khi có môi trường phù hợp.

## 18. Checklist thực hành

### Trước khi tái hiện

- [ ] Đã ghi đúng rule ID, CWE dự kiến, file/dòng, commit và công cụ quét.
- [ ] Đã hiểu source, sink, sanitizer/permission check và điều kiện nhánh.
- [ ] Có quyền kiểm thử, host và thời gian được phê duyệt.
- [ ] MRE dùng dữ liệu giả, quyền tối thiểu, không chứa token thật.
- [ ] Chỉ giữ các thành phần đủ để phản ánh nguyên nhân; không bỏ nhầm auth, tenant hoặc framework interceptor.
- [ ] Đã xác định **expected security behavior** trước khi chạy.

### Trong khi tái hiện

- [ ] Có test thể hiện hành vi lỗi và test đối chứng an toàn.
- [ ] Phân biệt test demo có chủ ý pass khi thấy lỗi với security regression test.
- [ ] Có negative tests cho hành vi bị cấm và positive tests cho chức năng hợp lệ.
- [ ] Ghi kết quả thực, command, môi trường và giới hạn phạm vi.
- [ ] Không xem `401`/`403`/`500` đơn lẻ là bằng chứng đủ về cơ chế lỗi.
- [ ] Nếu điều kiện không đáp ứng hoặc gây tác dụng phụ ngoài ý muốn, đã dừng và ghi lý do.

### Sau khi sửa

- [ ] Fix đúng nguyên nhân: parameterization, authorization, encoding hoặc kiểm soát khác.
- [ ] Chạy lại regression tests trên commit mới.
- [ ] Quét lại SAST cùng scope/rules phù hợp; kiểm tra errors và skipped files.
- [ ] Nếu cần, xác minh trên staging đúng artifact với tài khoản test hợp lệ.
- [ ] Ghi trạng thái confirmed / false positive / inconclusive / not reproduced và chứng cứ.
- [ ] Không để credential, PII, payload nhạy cảm hoặc dữ liệu thật trong issue/report.
- [ ] Bản vá đã được đối chiếu với phiên bản ứng dụng thực sự triển khai.

### Ghi nhớ

- **MRE là công cụ kiểm chứng giả thuyết**, không phải bản sao toàn bộ ứng dụng. Nó phải nhỏ nhưng giữ điều kiện gây lỗi.
- **Một demo test có thể PASS khi chứng minh code dễ bị tấn công**; còn regression test bảo mật chỉ nên PASS khi hành vi bị cấm đã được chặn.
- **SQL injection** và **BOLA/IDOR** khác nhau: query có tham số không tự đảm bảo quyền theo object.
- **Semgrep/CodeQL** cho bằng chứng từ mã; nếu rule không phát hiện một lỗi đã được chứng minh, phải kiểm tra rule, source scope và khả năng phân tích.
- **ZAP/DAST** cần môi trường đang chạy, đúng quyền và dữ liệu; kết quả passive/anonymous không thay thế kịch bản xác thực đa người dùng.
- **Không tái hiện được chưa chắc là false positive**. Chỉ đóng finding khi đã có bằng chứng phù hợp với phạm vi kết luận.
- **Kiểm thử có kiểm soát** cần dữ liệu giả, quyền hạn rõ, thời gian giới hạn, chứng cứ được làm sạch và đường khôi phục sau khi thử.
