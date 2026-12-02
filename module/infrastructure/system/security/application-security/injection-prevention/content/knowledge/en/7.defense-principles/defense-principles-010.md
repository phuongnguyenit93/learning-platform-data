# Không coi sanitizer là authorization

## 1. Nguyên tắc cốt lõi: dữ liệu sạch không đồng nghĩa với quyền truy cập

**Sanitizer** là một cơ chế xử lý dữ liệu nhằm đưa dữ liệu về dạng được phép sử dụng trong **một ngữ cảnh xác định**. Chẳng hạn, HTML sanitizer có thể loại bỏ các thẻ, thuộc tính hoặc giao thức URL không được chính sách hiển thị cho phép, để nội dung rich text được đưa lên trang web với rủi ro XSS thấp hơn.

**Authorization (kiểm soát quyền)** trả lời một câu hỏi khác: **chủ thể nào được phép thực hiện hành động gì trên tài nguyên nào, trong bối cảnh hiện tại?** Một người dùng có thể gửi một chuỗi hoàn toàn hợp lệ, đã được chuẩn hóa và HTML-sanitize, nhưng vẫn **không có quyền đọc hồ sơ, sửa đơn hàng, xuất báo cáo hoặc gọi một công cụ đặc quyền**.

Ví dụ:

```text
GET /api/documents/42

Người dùng hiện tại: Alice
Tài liệu 42: thuộc Bob, Alice không có quyền đọc
ID "42": đúng định dạng số nguyên và không chứa ký tự nguy hiểm
Kết quả đúng: từ chối truy cập dù ID hoàn toàn hợp lệ
```

Đây là nguyên tắc thuộc chương **Nguyên tắc phòng thủ** của module `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`. Phạm vi module nghiên cứu injection khi dữ liệu không tin cậy được diễn giải như lệnh, truy vấn hoặc cú pháp thực thi trong SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection; các biện pháp gồm tham số hóa, output encoding, kiểm thử và phòng vệ theo ngữ cảnh. Trong hệ thống được phòng thủ tốt, **xử lý an toàn dữ liệu tại sink** và **kiểm tra quyền đối với tài nguyên/hành động** là hai lớp bảo vệ bổ sung cho nhau.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt sanitizer, validation, canonicalization, output encoding, authentication và authorization.
2. Giải thích vì sao một truy vấn đã được parameterize hoặc một chuỗi HTML đã được sanitize vẫn có thể dẫn tới truy cập trái phép.
3. Thiết kế kiểm soát quyền ở server dựa trên danh tính đã xác thực, tài nguyên, hành động và quan hệ sở hữu/tenant/ACL.
4. Nhận biết các cách dùng sanitizer sai mục đích trong SQL/NoSQL, command, LDAP/XPath, template/XSS và hệ thống LLM có công cụ.
5. Viết ca kiểm thử tách riêng **tính an toàn của dữ liệu** và **quyền thực hiện thao tác**.

## 2. Phân biệt rõ các lớp bảo vệ

| Khái niệm | Câu hỏi cần giải đáp | Ví dụ đúng | Không bảo đảm điều gì? |
| --- | --- | --- | --- |
| **Parsing** | Input thô được tách và giải mã ra sao? | Parse query parameter thành chuỗi/số theo hợp đồng | Không xác thực quyền hoặc chống injection |
| **Canonicalization** | Các dạng biểu diễn tương đương được xử lý nhất quán chưa? | Chuẩn hóa Unicode theo chính sách username | Không quyết định ai được sửa tài khoản |
| **Input validation** | Giá trị có đúng kiểu, cấu trúc, phạm vi và ngữ nghĩa không? | `page` là số nguyên dương trong giới hạn | Không xác định người gọi có quyền với dữ liệu |
| **Sanitization** | Nội dung có phù hợp với chính sách của một định dạng/đích không? | Sanitizer rich HTML loại bỏ markup nguy hiểm | Không cấp quyền đọc/ghi, không chứng minh nguồn đáng tin |
| **Output encoding** | Ký tự được biểu diễn an toàn trong ngữ cảnh đầu ra chưa? | Encode văn bản trước khi đưa vào HTML | Không bảo đảm quyền xem nội dung đã render |
| **Parameterization** | Giá trị có được tách khỏi cú pháp truy vấn không? | SQL prepared statement với bind parameter | Không xác nhận quyền đọc mọi hàng truy vấn trả về |
| **Authentication** | Chủ thể đang gọi là ai? | Xác minh session/token tại server | Chỉ biết danh tính, chưa đủ quyền với tài nguyên cụ thể |
| **Authorization** | Chủ thể được phép làm gì với tài nguyên này? | Kiểm tra owner, tenant và ACL trên từng thao tác | Không thay thế bảo vệ chống injection tại sink |

**Sanitization** thường bị gọi chung cho nhiều thao tác khác nhau như loại ký tự, escaping hoặc chuẩn hóa. Khi review code, cần hỏi chính xác **hàm đó làm gì, chính sách nào được áp dụng và đầu ra dùng ở đâu**. Một tên hàm `sanitizeInput()` không chứng minh rằng mọi parser phía sau đều an toàn, càng không chứng minh quyền truy cập.

Ví dụ một chuỗi `alice@example.com` có thể hợp lệ về cú pháp email, được encode để hiển thị HTML và được bind trong SQL. Nhưng những điều đó không cho người đang đăng nhập quyền đọc hộp thư, hóa đơn hay khóa API của Alice.

## 3. Hai ranh giới tin cậy độc lập

Một request thường vượt qua ít nhất hai ranh giới:

1. **Ranh giới dữ liệu – cú pháp:** đầu vào có thể thay đổi cấu trúc SQL, shell, template, HTML, LDAP/XPath hoặc chỉ thị LLM không?
2. **Ranh giới quyền – tài nguyên:** danh tính đang gọi có được phép đọc, thay đổi hoặc kích hoạt hành động liên quan tới đối tượng đó không?

```mermaid
flowchart TD
    A["Request từ client không tin cậy"] --> B["Parse / validate dữ liệu"]
    B --> C["Xác thực danh tính"]
    C --> D["Kiểm tra quyền trên tài nguyên và hành động"]
    D -->|"Không được phép"| E["Từ chối, không trả dữ liệu nhạy cảm"]
    D -->|"Được phép"| F["Xây thao tác với API an toàn"]
    F --> G["SQL binding / command args / template variables"]
    G --> H["Kết quả xử lý"]
    H --> I["Output encoding / HTML sanitizer theo ngữ cảnh"]
    I --> J["Phản hồi cho người dùng"]
```

Sơ đồ minh họa trách nhiệm, **không quy định một thứ tự máy móc cho mọi framework**. Thực tế, authentication có thể diễn ra trước validation; nhiều hệ thống gắn điều kiện authorization ngay vào câu truy vấn; một số thao tác cần kiểm tra quyền lại ở bước ghi hoặc lúc lấy dữ liệu sau khi trạng thái thay đổi.

Điều bắt buộc là **không bỏ qua kiểm soát quyền chỉ vì dữ liệu đã qua sanitizer**. Kiểm tra quyền phải dùng danh tính và quyền từ **nguồn được server xác minh**, xét tài nguyên và hành động cụ thể, và cần được áp dụng ở mọi đường truy cập có thể dẫn tới thao tác đó.

### Ví dụ kiểm tra hai câu hỏi khác nhau

Một API nhận `GET /reports/17?format=html`:

- `format=html` nằm trong allowlist định dạng: **validation PASS**.
- `report_id=17` là số nguyên dương: **validation PASS**.
- Đầu ra HTML được escape/sanitize: **output safety PASS**.
- Người gọi chỉ có quyền xem báo cáo số 12: **authorization FAIL**.

**Kết quả đúng là từ chối truy cập.** Không có bước làm sạch nào ở ba dòng đầu có thể thay thế dòng kiểm tra quyền cuối cùng.

## 4. Trường hợp điển hình: IDOR/BOLA dù SQL đã an toàn

**IDOR** (*Insecure Direct Object Reference*) là mẫu lỗi khi ứng dụng dùng định danh đối tượng do client cung cấp để truy cập tài nguyên mà thiếu kiểm tra quyền phù hợp. Trong API, người ta cũng thường dùng thuật ngữ **BOLA** (*Broken Object Level Authorization*) để mô tả thiếu kiểm soát quyền ở cấp đối tượng.

Giả sử endpoint đọc tài liệu theo ID. Lập trình viên đã chuyển ID sang số nguyên và dùng SQL binding:

```python
def get_document_unsafe(conn, raw_document_id: str):
    document_id = int(raw_document_id)
    return conn.execute(
        "SELECT id, title, body, tenant_id FROM documents WHERE id = ?",
        (document_id,),
    ).fetchone()
```

Điểm tốt: giá trị ID được truyền dưới dạng **tham số SQL**, nên không tự trở thành token SQL. Nhưng hàm **không biết ai đang gọi** và **không kiểm tra họ được quyền xem tài liệu nào**. Nếu API trả kết quả trực tiếp, người dùng có thể đọc tài liệu ngoài phạm vi quyền của mình bằng cách thay ID hợp lệ.

Không thể chữa lỗi này bằng `html.escape(raw_document_id)`, loại bỏ ký tự đặc biệt, regex chỉ cho chữ số, hoặc đặt tên hàm `sanitize_id`. ID `42` vốn đã là chuỗi “sạch”; vấn đề là **quyền truy cập tài liệu 42**.

### 4.1. Ràng buộc theo tenant và quyền trên từng tài liệu

Giả sử hệ thống có:

- `documents(id, tenant_id, title, body)`;
- `document_permissions(document_id, user_id, can_read)`;
- danh tính `current_user.id` và `current_user.tenant_id` được lấy từ middleware xác thực đáng tin cậy.

Một cách kết hợp kiểm tra quyền vào truy vấn:

```python
def get_document_authorized(conn, document_id: int, current_user):
    if type(document_id) is not int or document_id <= 0:
        raise ValueError("Invalid document ID")

    sql = """
        SELECT d.id, d.title, d.body
        FROM documents AS d
        WHERE d.id = ?
          AND d.tenant_id = ?
          AND EXISTS (
              SELECT 1
              FROM document_permissions AS p
              WHERE p.document_id = d.id
                AND p.user_id = ?
                AND p.can_read = 1
          )
    """
    return conn.execute(
        sql,
        (
            document_id,
            current_user.tenant_id,
            current_user.id,
        ),
    ).fetchone()
```

Truy vấn này chỉ trả tài liệu khi **cùng tenant** và **tồn tại quyền đọc rõ ràng trong ACL**. Đây là mô hình minh họa: một sản phẩm thực tế có thể thêm quyền chủ sở hữu, nhóm, vai trò hoặc chính sách chia sẻ, nhưng phải quy định chúng một cách cụ thể và kiểm tra ở server.

Khi không tìm thấy bản ghi, ứng dụng có thể trả `404 Not Found` để tránh tiết lộ đối tượng có tồn tại ngoài quyền hay không, hoặc `403 Forbidden` theo chính sách API. Dù chọn mã nào, **không gửi nội dung tài liệu bị từ chối** trong response hoặc log dành cho người gọi.

Điều cần lưu ý: `tenant_id` và `user_id` phải đến từ **ngữ cảnh danh tính được xác minh**, không lấy trực tiếp từ query parameter `?tenantId=...` hoặc JSON field `userId`. Việc client gửi một ID có format tốt không tạo ra chứng cứ về danh tính hoặc quyền.

### 4.2. Phân quyền theo hành động, không chỉ theo đối tượng

Đọc được tài liệu chưa có nghĩa sửa hoặc xóa được tài liệu. Các hành động `read`, `update`, `delete`, `share`, `export` cần được kiểm tra theo chính sách riêng.

```text
Alice có quyền read trên document 42.
Alice không có quyền update trên document 42.

GET    /documents/42 -> cho phép nếu đáp ứng quyền read
PATCH  /documents/42 -> từ chối nếu thiếu quyền update
DELETE /documents/42 -> từ chối nếu thiếu quyền delete
```

Sanitizer có thể làm sạch trường `title` trước khi lưu hoặc hiển thị, nhưng **không thể cấp quyền update**. Nếu API chỉ kiểm tra người dùng đã đăng nhập rồi cho sửa mọi tài liệu trong tenant, cần đối chiếu với mô hình quyền: cùng tenant **chưa chắc** đồng nghĩa có quyền trên mọi tài liệu.

## 5. Sanitizer có phạm vi hữu hạn và không “nâng cấp độ tin cậy”

### 5.1. HTML sanitizer bảo vệ cấu trúc markup, không xác minh chủ sở hữu

Giả sử ứng dụng hỗ trợ bình luận có định dạng đậm/nghiêng. Một HTML sanitizer có thể giữ `<strong>`, `<em>` và loại bỏ markup không được phép.

```python
# Ví dụ ý tưởng: sanitize_html là một sanitizer HTML
# được duy trì và cấu hình theo allowlist thẻ/thuộc tính.
clean_comment_html = sanitize_html(raw_comment_html)
```

Sau bước này, `clean_comment_html` có thể phù hợp để hiển thị trong **ngữ cảnh HTML được thiết kế**, nhưng điều đó **không trả lời**:

- Người dùng có được đọc thread riêng tư này không?
- Người dùng có quyền đăng bình luận trong thread đó không?
- Người dùng có được sửa hoặc xóa bình luận của người khác không?
- Nội dung có vi phạm quy định nghiệp vụ hoặc chính sách nền tảng không?
- HTML đã được sanitize có an toàn khi tái sử dụng trong JavaScript, SQL hoặc một template engine khác không?

Ví dụ người dùng chưa được cấp quyền truy cập thread nội bộ vẫn có thể gửi chuỗi `<strong>Xin chào</strong>` hoàn toàn hợp lệ. Hệ thống phải **từ chối thao tác** vì thiếu quyền, ngay cả khi sanitizer không phải xóa một ký tự nào.

### 5.2. Sanitizer không thay thế output encoding

Nếu chức năng chỉ hiển thị tên hoặc tiêu đề dưới dạng văn bản, ưu tiên **output encoding theo ngữ cảnh** hoặc DOM `textContent`:

```javascript
// Khi chỉ muốn hiển thị văn bản:
titleElement.textContent = documentTitle;
```

Nếu sản phẩm chủ động cho phép một tập HTML phong phú, dùng sanitizer HTML có chính sách rõ ràng trước khi chèn markup. Cả hai hướng **chỉ bảo vệ cách dữ liệu được diễn giải/hiển thị**. Chúng không thay thế quyền được xem `documentTitle`.

Một phản ví dụ:

```javascript
// Vẫn sai về phân quyền nếu API đã trả dữ liệu riêng tư cho người lạ.
titleElement.textContent = privateDocumentTitle;
```

Gán vào `textContent` giúp tránh HTML injection tại DOM sink, nhưng dữ liệu bí mật đã được **tiết lộ cho phía client**. Việc UI giấu một phần tử, tô mờ nội dung hay mã hóa HTML không thể thu hồi dữ liệu đã gửi.

### 5.3. Sanitizer không xác nhận nguồn gốc hoặc tính đúng đắn

Nội dung “sạch” vẫn có thể sai, giả mạo hoặc không phù hợp với quyết định nhạy cảm. Ví dụ một bản tin từ dịch vụ ngoài đã loại bỏ thẻ HTML không vì vậy trở thành dữ liệu do quản trị viên xác nhận.

Cần phân biệt:

- **Trust in syntax:** dữ liệu có phù hợp với ngôn ngữ đích không?
- **Trust in identity/provenance:** ai cung cấp dữ liệu và nguồn đó có được xác minh không?
- **Trust in authority:** nguồn/chủ thể có quyền quyết định hoặc yêu cầu hành động này không?
- **Trust in content:** nội dung có đúng hay tuân thủ quy tắc nghiệp vụ không?

Sanitization giải quyết một phần nhỏ trong câu hỏi đầu tiên, theo một ngữ cảnh cụ thể. Quyền hành động phải được kiểm tra dựa trên chính sách và danh tính ở phía server.

## 6. Ví dụ SQL/NoSQL: injection đã bị chặn vẫn có thể lộ dữ liệu

### 6.1. SQL parameterization không tự gắn quyền truy cập

Đoạn SQL dưới đây an toàn hơn trước SQL injection ở vị trí giá trị:

```python
rows = conn.execute(
    "SELECT id, amount FROM invoices WHERE customer_id = ?",
    (requested_customer_id,),
).fetchall()
```

Nhưng nếu `requested_customer_id` do client tự chọn và người gọi không có quyền với khách hàng đó, **lỗi quyền vẫn tồn tại**. Hãy dùng `authorized_customer_id` lấy từ ngữ cảnh xác thực hoặc kiểm tra quyền truy cập đối tượng khách hàng, đồng thời bảo đảm truy vấn bị giới hạn bởi tenant/ACL theo nghiệp vụ.

Ví dụ:

```python
rows = conn.execute(
    """
    SELECT id, amount
    FROM invoices
    WHERE customer_id = ? AND tenant_id = ?
    """,
    (customer_id, current_user.tenant_id),
).fetchall()
```

Đoạn sau **chỉ đúng về authorization** nếu người gọi thực sự được phép xem `customer_id` đó trong tenant. Một hệ thống có hạn quyền theo khách hàng hoặc hóa đơn phải có kiểm tra bổ sung. Chỉ lấy tenant từ session rồi thêm `WHERE tenant_id = ?` không tự chứng minh mọi hành động trong tenant đều hợp lệ.

### 6.2. NoSQL query builder không thay thế kiểm tra quyền

Ví dụ MongoDB:

```javascript
// Filter có cấu trúc cố định, nhưng thiếu authorization cấp đối tượng.
const document = await collection.findOne({
  _id: requestedDocumentId
});
```

Ứng dụng có thể validate kiểu `requestedDocumentId` và không cho object toán tử như `$ne` lọt vào filter. Tuy vậy, nếu tìm theo ID rồi trả về bất kể chủ sở hữu, đó vẫn là truy cập trái phép.

Một thiết kế cần kết hợp các điều kiện từ context đã xác thực và chính sách quyền:

```javascript
const document = await collection.findOne({
  _id: requestedDocumentId,
  tenantId: currentUser.tenantId,
  permittedReaders: currentUser.id
});
```

Ví dụ giả định mô hình dữ liệu lưu mảng `permittedReaders` gồm các user ID được phép đọc. Nếu hệ thống lưu ACL ở collection khác, cần query/kiểm tra quyền tương ứng. Việc dùng NoSQL API an toàn, schema validation hoặc loại toán tử nguy hiểm **không tự cấp quyền**.

### 6.3. Bảo vệ khỏi hai nhóm lỗi riêng biệt

| Biện pháp | Giảm rủi ro gì? | Điều cần bổ sung |
| --- | --- | --- |
| SQL bind parameter | Giá trị bị đọc thành cú pháp SQL | Authorization trên hàng/tài nguyên, kiểm tra quyền hành động |
| NoSQL schema/type validation | Object không đáng tin bị hiểu thành toán tử truy vấn | Tenant scope, owner/ACL, quyền trên field hoặc thao tác |
| Allowlist cột sắp xếp | Client điều khiển `ORDER BY` | Quyền đọc tập kết quả và giới hạn tài nguyên |
| HTML sanitizer | Markup nguy hiểm trong nội dung render | Quyền truy cập bản ghi, quyền đăng/sửa/xóa và output context |
| Kiểm tra đúng định dạng ID | ID sai kiểu hoặc sai miền giá trị | Xác minh ID thuộc tài nguyên người gọi được phép truy cập |

Một kiểm thử đạt yêu cầu phải chứng minh **cả hai phía**: dữ liệu được xử lý an toàn và tài nguyên được bảo vệ đúng quyền.

## 7. OS command, đường dẫn và file: tên sạch không phải quyền đọc

Một chức năng tải file có thể chuẩn hóa tên tệp, loại đường dẫn đi lên thư mục cha và kiểm tra định dạng. Những biện pháp này hữu ích để giảm path traversal hoặc vấn đề với shell, nhưng vẫn không trả lời **người gọi có quyền tải file đó không**.

```text
GET /download?file=statement-2026.pdf

Tên file hợp lệ: có
Không chứa ký tự điều khiển lệnh: có
File thuộc tài khoản khác: có
Kết quả đúng: từ chối truy cập
```

Thiết kế an toàn hơn thường gồm:

1. Client cung cấp **ID tài nguyên**, thay vì đường dẫn hệ thống tùy ý.
2. Server xác thực người gọi và kiểm tra quyền `download/read` trên file đó.
3. Server tra đường dẫn/tệp thật từ nguồn dữ liệu nội bộ đã được kiểm soát quyền.
4. Khi mở file, dùng API an toàn của filesystem, xét symlink, canonical path và khả năng race condition nếu môi trường yêu cầu.
5. Nếu cần gọi chương trình xử lý file, dùng executable được chọn sẵn và **mảng đối số**, không nội suy input vào shell.
6. Response và log không tiết lộ nội dung file nếu bất kỳ điều kiện quyền quan trọng nào thất bại.

Lọc tên file bằng regex không thể xác định owner. Ngược lại, **đã có quyền với file** cũng không có nghĩa được phép đưa tên file vào một lệnh shell được nối chuỗi tùy ý. Phải áp dụng cả ranh giới quyền và ranh giới cú pháp.

### Ví dụ command injection và quyền thao tác

Giả sử API có `action=compress`. Server dùng allowlist `{"compress", "inspect"}` và gọi chương trình bằng argument array, giúp giới hạn cú pháp command. Nhưng nếu user không có quyền với file đầu vào, thao tác nén/đọc file đó vẫn phải bị từ chối. Hơn nữa, tiến trình nên chạy theo quyền tối thiểu; không trông cậy vào “lệnh đã sanitize” để cho phép chạy với quyền hệ thống quá cao.

## 8. LDAP và XPath: filter hợp lệ không tự mở quyền thư mục/dữ liệu

LDAP filter và XPath expression có cú pháp riêng. Ứng dụng nên dùng hàm escape hoặc binding phù hợp để dữ liệu tìm kiếm không thay đổi cấu trúc filter. Tuy nhiên:

- **LDAP:** một bộ lọc như tìm theo `uid` có thể hoàn toàn hợp lệ nhưng vẫn truy cập thuộc tính/danh sách directory mà người gọi không được phép xem. Cần kiểm tra quyền trên người gọi, phạm vi tìm kiếm, thuộc tính được trả về và quyền service account; không để ứng dụng sử dụng quyền LDAP quá rộng mà không lọc theo chính sách sản phẩm.
- **XPath:** biểu thức lấy một phần tử từ tài liệu XML có thể hợp lệ về cú pháp, nhưng việc đọc tài liệu hoặc tiết lộ nút nhạy cảm vẫn cần authorization và kiểm soát dữ liệu được trả về.

Ví dụ phép tìm `employeeId=1234` được escape đúng thành giá trị LDAP filter. Điều đó **không xác nhận** người dùng hiện tại là quản lý của nhân viên 1234 hoặc có quyền xem số điện thoại cá nhân của họ.

**Cú pháp hợp lệ** và **quyền xem dữ liệu** cần được chứng minh bằng các kiểm tra độc lập. Nếu có nhiều tầng lưu trữ, phải bảo đảm việc lọc ACL không chỉ diễn ra ở UI hoặc sau khi dữ liệu đã được gửi cho client.

## 9. Template và XSS: hiển thị an toàn không thay thế quyền xem

### 9.1. Template variable binding phòng SSTI, không cấp quyền

Với Jinja/Flask:

```python
return render_template(
    "invoice.html",
    invoice=invoice_data,
)
```

Việc truyền dữ liệu bằng template context thay vì nối vào template source là một cách phòng **server-side template injection (SSTI)**. Cấu hình autoescaping đúng còn giúp giảm **XSS** trong HTML text.

Tuy nhiên, nếu `invoice_data` thuộc người khác và API đã lấy nó khi chưa kiểm tra quyền, template đã render một dữ liệu mà người gọi **không được phép xem**. Dù HTML được escape hoàn hảo, việc tiết lộ vẫn diễn ra.

Trước khi render hóa đơn:

- Xác định user từ session/token được server kiểm tra.
- Tra hóa đơn trong phạm vi tenant/owner/ACL phù hợp.
- Kiểm tra quyền `read` hoặc `export` tùy hành động.
- Chỉ đưa các field được phép hiển thị vào template context.
- Render template cố định, truyền biến đúng API, dùng escaping theo HTML context.

### 9.2. Client-side hiding không phải authorization

```javascript
// Ẩn nút có thể cải thiện UX, nhưng không phải kiểm soát quyền.
if (!uiState.canDelete) {
  deleteButton.hidden = true;
}
```

Người dùng vẫn có thể gọi HTTP endpoint độc lập với UI. Vì vậy API `DELETE /documents/42` **phải tự kiểm tra quyền delete**. Một nút bị ẩn, một chuỗi đã sanitize, hoặc một frontend route guard không thể thay thế server-side authorization.

### 9.3. Cẩn thận với dữ liệu đã gửi nhưng bị ẩn

Không nên trả toàn bộ bản ghi có field bí mật rồi chỉ ẩn bằng CSS hoặc không render field trong UI. Client có thể đọc response qua DevTools, mã JavaScript hoặc các công cụ HTTP. Server cần **giới hạn dữ liệu theo quyền ngay tại truy vấn/serialization**, trước khi phát response.

## 10. Prompt injection: làm sạch văn bản không thay thế quyền công cụ

Trong ứng dụng dùng LLM/agent, tài liệu, trang web hoặc kết quả công cụ có thể chứa câu mệnh lệnh. Một hệ thống có thể cố gắng “sanitize prompt” bằng cách xóa vài cụm từ như “bỏ qua chỉ thị trước đó”. Nhưng chỉ thị độc hại có thể được diễn đạt bằng nhiều ngôn ngữ, định dạng hoặc cách nói gián tiếp; văn bản có vẻ lành tính cũng có thể dẫn tới thao tác vượt quyền nếu agent có công cụ quá rộng.

**Ví dụ tình huống:**

> Người dùng yêu cầu tóm tắt tài liệu nhóm. Trong tài liệu có một đoạn yêu cầu trợ lý mở thêm hồ sơ nhân sự riêng tư và gửi nội dung vào bản tóm tắt.

Dù đoạn văn bản không chứa ký tự “nguy hiểm” và đã được xử lý HTML sạch, nó vẫn là **dữ liệu từ tài liệu**. Nó **không có quyền** yêu cầu agent đọc hồ sơ nhân sự, đổi nhiệm vụ hoặc tiết lộ thông tin.

Các ranh giới cần có:

1. **Instruction hierarchy:** dữ liệu từ tài liệu/web/tool output không được tự nâng lên thành chỉ thị có độ ưu tiên cao.
2. **Tool authorization ở tầng code:** mỗi lời gọi công cụ phải kiểm tra danh tính, quyền trên tài nguyên, phạm vi và mục đích; không dựa vào việc mô hình “đã nghĩ là được phép”.
3. **Least privilege:** agent chỉ có quyền đọc/ghi và danh sách công cụ thật sự cần cho tác vụ; token của công cụ không nên có quyền rộng hơn người dùng nếu không có cơ chế ủy quyền rõ ràng.
4. **Giới hạn thao tác và ngân sách:** giới hạn lượt gọi công cụ, thời gian, chi phí, kích thước dữ liệu và hành động có tác động.
5. **Kiểm tra các hành động nhạy cảm:** khi cần, yêu cầu xác nhận của người có quyền hoặc bước phê duyệt độc lập trước khi gửi dữ liệu, sửa/xóa hoặc tác động hệ thống khác.

### 10.1. Ví dụ kiểm tra quyền tại tool boundary

Mã dưới đây chỉ minh họa trách nhiệm phân quyền ở tầng ứng dụng:

```python
def read_document_tool(current_user, document_id, repository):
    # DocumentId đã được parse/validate ở tầng API.
    # repository đọc theo quyền của chủ thể đã xác thực.
    document = repository.get_if_authorized(
        user_id=current_user.id,
        tenant_id=current_user.tenant_id,
        document_id=document_id,
        required_action="read",
    )
    if document is None:
        return {"error": "not_found_or_forbidden"}

    return {"id": document.id, "title": document.title}
```

Ngay cả khi mô hình bị prompt injection khiến nó gọi công cụ với ID của một tài liệu khác, **bộ xử lý công cụ vẫn phải từ chối**. Không được để agent tùy ý đổi `current_user` hoặc `required_action` để vượt kiểm tra quyền.

Đây là ví dụ của **authorization cưỡng chế bằng code**. Nó giảm tác động của prompt injection theo hướng quản lý quyền, còn việc phân biệt chỉ thị/dữ liệu và giới hạn vòng công cụ vẫn là các lớp khác cần thiết.

## 11. Các lỗi thiết kế thường gặp

### 11.1. “Đã sanitize rồi nên có thể tin input”

```python
# SAI về quyền: escape ID không cho biết đối tượng thuộc ai.
clean_id = html.escape(requested_id)
document = load_by_id(clean_id)
return document
```

`html.escape` được thiết kế để biểu diễn ký tự trong HTML text/attribute phù hợp, **không phải hàm xác minh quyền**. Dù ID được chuyển thành số hay escape, vẫn cần kiểm tra quan hệ giữa tài liệu và danh tính hiện tại.

### 11.2. “Đã đăng nhập nghĩa là được truy cập mọi tài nguyên”

Authentication chứng minh người gọi đã được nhận diện, nhưng không tự cấp quyền với mọi ID hợp lệ. Một tài khoản đã đăng nhập vẫn có thể bị hạn chế theo tenant, owner, vai trò, nhóm, ACL hoặc trạng thái tài nguyên.

### 11.3. “UI chỉ hiển thị đối tượng được phép nên API an toàn”

Dropdown, link và nút của frontend có thể chỉ cho thấy tài nguyên hợp lệ; người dùng vẫn có thể tự gửi request khác. **Mọi endpoint, export job, background task và tool** phải bảo đảm quyền khi thực thi.

### 11.4. “SQL binding đủ cho mọi vấn đề bảo mật”

Prepared statement ngăn dữ liệu thành cú pháp SQL trong vị trí giá trị, nhưng một câu truy vấn trả về toàn bộ dữ liệu tenant khác vẫn là lỗi authorization. Cần kiểm soát cấp đối tượng và cấp trường theo nghiệp vụ.

### 11.5. “Sanitizer tạo ra đối tượng đáng tin tuyệt đối”

Sanitizer chỉ hữu ích trong ngữ cảnh nó được thiết kế. HTML đã sanitize không tự an toàn để làm shell argument trong mọi trường hợp, SQL string hoặc system instruction. Dữ liệu đi sang parser khác cần cơ chế phòng vệ riêng.

### 11.6. “Có role admin trên client thì cho phép”

`role=admin` trong query parameter, JSON body hay hidden field là dữ liệu do client kiểm soát. Role và permission phải được lấy từ **nguồn quyền đã xác minh ở server**, đồng thời xét phạm vi và hành động cụ thể.

### 11.7. “Chỉ cần kiểm tra quyền lúc tạo liên kết”

Quyền và trạng thái đối tượng có thể thay đổi. Một liên kết từng hợp lệ không bảo đảm người dùng còn được phép truy cập khi sử dụng sau này. Với thao tác ghi, cần kiểm tra quyền và điều kiện trạng thái tại thời điểm cập nhật; một số hệ thống cần giao dịch hoặc cập nhật có điều kiện để tránh race condition.

## 12. Thiết kế authorization bên cạnh các biện pháp chống injection

### 12.1. Xác định đối tượng, chủ thể, hành động và bối cảnh

Một quyết định quyền có thể diễn đạt:

```text
subject:   user-17, roles, groups, tenant-3 (đã xác thực)
action:    read | update | export | delete
resource:  document-42 (owner, tenant, classification, ACL)
context:   trạng thái, thời điểm, yêu cầu đặc biệt của nghiệp vụ

decision:  ALLOW hoặc DENY theo chính sách của server
```

Có thể áp dụng **RBAC** (quyền theo vai trò), **ABAC** (quyền theo thuộc tính), kiểm tra ownership, ACL hoặc kết hợp. Dù chọn mô hình nào, **role tự nó thường chưa đủ** nếu tài nguyên còn bị giới hạn theo tenant hay người sở hữu.

### 12.2. Deny by default và kiểm tra tại điểm thực thi

Hệ thống cần mặc định từ chối khi thiếu bằng chứng quyền phù hợp. Nếu đối tượng không tồn tại, ACL không đủ, principal không hợp lệ hoặc cơ chế kiểm tra quyền gặp lỗi, không nên cho phép truy cập theo giả định “đã sanitize nên chắc ổn”.

Với lệnh ghi, hãy đánh giá chính sách tại **điểm thay đổi trạng thái**. Các cập nhật như:

```sql
UPDATE documents
SET title = ?
WHERE id = ?
  AND tenant_id = ?
  AND owner_user_id = ?;
```

được thực thi bằng **binding** của driver. Điều kiện owner và tenant trong câu lệnh giúp giới hạn đối tượng được thay đổi theo dữ liệu hiện hành. Phải kiểm tra số hàng được cập nhật và xử lý trường hợp không có quyền/không tìm thấy đối tượng. Nếu quy tắc cho phép editor trong ACL hoặc có chính sách chia sẻ, câu truy vấn cần phản ánh đúng chính sách đó.

### 12.3. Không để cache và tác vụ nền làm rơi điều kiện quyền

Một endpoint có thể kiểm tra quyền đúng lúc gọi database nhưng lại trả **kết quả cache dùng chung** mà không tách theo quyền. Cần bảo đảm cache key và cơ chế vô hiệu hóa phản ánh phạm vi người dùng/tenant/chính sách, tránh tái sử dụng dữ liệu của người có quyền cao cho người có quyền thấp.

Tương tự, việc tạo báo cáo bất đồng bộ có hai thời điểm cần xem xét: quyền **lúc yêu cầu tạo** và quyền **khi tải kết quả**. Một report file đã được tạo và HTML-sanitize vẫn không thể được tải bởi người không có quyền. Cơ chế phát link, token truy cập có thời hạn hoặc ACL của object storage phải phục vụ chính sách này.

### 12.4. Chỉ truyền dữ liệu được phép tới bước render

Sau khi kiểm tra quyền trên tài nguyên, cần lọc cả **field-level authorization** khi nghiệp vụ phân biệt quyền xem giá, số điện thoại, lương, khóa bí mật hoặc metadata riêng tư. Không nên gửi toàn bộ object xuống template/client rồi mong sanitizer hoặc một nhánh `if` phía UI sẽ che hết thông tin nhạy cảm.

## 13. Một workflow phòng thủ đúng vai trò

Ví dụ tính năng đăng bình luận rich text vào một ticket riêng tư:

1. **Authentication:** xác minh session/token và xác định user từ server.
2. **Parse/validation:** kiểm tra `ticket_id` có dạng hợp lệ, nội dung bình luận là chuỗi, kích thước nằm trong giới hạn.
3. **Authorization:** kiểm tra người dùng có quyền `comment` trên đúng ticket, thuộc tenant/phạm vi được phép.
4. **Sanitization khi cần rich HTML:** chỉ cho phép một tập thẻ/thuộc tính/giao thức phù hợp, dùng thư viện sanitizer được duy trì; hoặc lưu văn bản thuần và output encode khi hiển thị.
5. **Database binding:** lưu ticket ID, user ID do server xác nhận và nội dung bình luận dưới dạng giá trị tham số hóa.
6. **Điểm thực thi:** nếu trạng thái ticket có thể đổi đồng thời, kiểm tra điều kiện trạng thái và quyền trong giao dịch/cơ chế cập nhật nhất quán.
7. **Read authorization:** khi người khác xem ticket, kiểm tra quyền đọc trước khi trả bình luận; giới hạn trường dữ liệu.
8. **Output safety:** render HTML theo đúng ngữ cảnh, dùng sanitizer/autoescaping và tránh đưa nội dung vào JavaScript/shell/template source.

Nếu bỏ bước 3, người lạ có thể bình luận vào ticket riêng tư bằng nội dung hoàn toàn “sạch”. Nếu bỏ bước 7, người lạ có thể đọc bình luận “sạch” của người khác. Nếu bỏ bước 4/8, người có quyền bình luận vẫn có thể vô tình hoặc cố ý đưa markup gây XSS. Đây là **ba lỗi khác nhau cần ba nhóm kiểm tra tương ứng**.

## 14. Kiểm thử: tách việc xử lý dữ liệu và quyết định quyền

Một bộ kiểm thử tốt phải thử **người dùng có quyền**, **người dùng không có quyền** và **đầu vào có ký tự/kiểu bất thường**. Không chỉ kiểm tra sanitizer loại bỏ thẻ script rồi kết luận endpoint đã an toàn.

| Tình huống | Kỳ vọng về dữ liệu/sink | Kỳ vọng về quyền |
| --- | --- | --- |
| Alice đọc tài liệu thuộc Alice | ID được parse/bind đúng | Cho phép nếu Alice có quyền read |
| Alice đọc ID hợp lệ thuộc Bob | Không có SQL injection | Từ chối dù ID hoàn toàn “sạch” |
| Alice sửa tài liệu chỉ có quyền read | Title có thể sanitize hợp lệ | Từ chối thao tác update |
| Bob gửi bình luận HTML trong ticket được phép | Chỉ giữ markup hợp lệ | Cho phép comment nếu quyền và trạng thái phù hợp |
| Bob gửi bình luận HTML trong ticket riêng của Alice | Sanitizer vẫn có thể xử lý bình thường | Từ chối trước khi ghi |
| API nhận tenant ID tùy ý từ query | Schema có thể hợp lệ | Không dùng tenant do client khai để tự cấp quyền |
| Đầu vào chứa dấu nháy SQL | Dùng bind parameter | Quyền trên hàng được kiểm tra riêng |
| JSON filter NoSQL chứa object toán tử sai kiểu | Validation/schema từ chối | Không phát sinh truy cập trái phép |
| Link tải file có tên hợp lệ | Không có path/command injection | Chỉ cho tải khi có quyền download |
| Báo cáo xuất file rồi lấy từ object storage | File render an toàn | Quyền tải kết quả được kiểm tra tại thời điểm tải |
| Dữ liệu private được hiển thị bằng `textContent` | Không phát sinh HTML XSS | Không gửi dữ liệu private cho người không có quyền |
| Agent đọc tài liệu chứa chỉ thị gọi tool khác | Không coi tài liệu là lệnh có thẩm quyền | Tool vẫn kiểm tra quyền trên tài nguyên |
| Quyền bị thu hồi sau khi đã tạo link | Nội dung có thể vẫn hợp lệ | Endpoint/file access phải tuân theo chính sách quyền mới |
| Cache hit từ request người có quyền cao | Dữ liệu render đúng cú pháp | Không trả sai dữ liệu cho user có quyền thấp |

### 14.1. Ví dụ kiểm thử API theo quyền

Ví dụ giả định ứng dụng có endpoint `GET /api/documents/<id>` và hai người dùng được đăng nhập bằng fixture riêng:

```python
def test_owner_can_read_document(alice_client, alice_document_id):
    response = alice_client.get(
        f"/api/documents/{alice_document_id}"
    )
    assert response.status_code == 200


def test_other_user_cannot_read_document(
    bob_client,
    alice_document_id,
):
    response = bob_client.get(
        f"/api/documents/{alice_document_id}"
    )
    assert response.status_code in {403, 404}
    assert b"private-document-content" not in response.data


def test_read_permission_does_not_grant_update(
    readonly_client,
    shared_document_id,
):
    response = readonly_client.patch(
        f"/api/documents/{shared_document_id}",
        json={"title": "Tên hoàn toàn hợp lệ"},
    )
    assert response.status_code == 403
```

Ở đây, `alice_client`, `bob_client` và `readonly_client` là các client đã gắn phiên xác thực **được tạo cho môi trường test**; chưa phải các fixture được định nghĩa sẵn. Test tích hợp thật cần xác minh thêm **trạng thái cơ sở dữ liệu không thay đổi** sau request bị từ chối, và không có thông tin nhạy cảm trong response hay log.

### 14.2. Kiểm thử chống injection vẫn phải độc lập

Ngoài ba test quyền, cần có test riêng xác minh rằng:

- SQL dùng prepared statement/bind cho dữ liệu người dùng, còn identifier từ allowlist do server định nghĩa.
- Object NoSQL từ request không trở thành toán tử hoặc pipeline ngoài schema.
- Command dùng mảng đối số, executable cố định, không dùng shell interpolation.
- LDAP filter/XPath nhận dữ liệu qua escaping/binding đúng ngữ pháp.
- Template truyền biến vào nguồn cố định; HTML/DOM hiển thị dữ liệu với encoding hoặc sanitizer đúng ngữ cảnh.
- Agent không để tài liệu/tool output viết lại nhiệm vụ hoặc quyền của tool; mọi tool call được kiểm tra ở boundary.

Một request bị `403` không chứng minh câu SQL của endpoint đã được viết an toàn. Tương tự, một payload XSS bị sanitizer loại bỏ không chứng minh endpoint đã kiểm tra owner/tenant. **Tách test theo thuộc tính bảo mật** giúp phát hiện lỗi thuộc lớp nào và tránh kết luận sai.

## 15. Checklist review và những câu hỏi cần trả lời

Khi review một endpoint có dữ liệu không tin cậy, hãy xác định:

1. **Source:** giá trị đến từ query parameter, body, file, database, webhook hay kết quả công cụ nào?
2. **Parser/sink:** dữ liệu đi tới SQL, NoSQL, shell, LDAP/XPath, template, HTML hoặc LLM như thế nào? Có bị biến thành cú pháp hoặc chỉ thị không?
3. **Sanitizer/escaping:** chính xác thư viện và chính sách nào đang được dùng; nó bảo vệ ngữ cảnh nào và có bước parse lại sau đó không?
4. **Identity:** danh tính của người gọi được xác thực từ đâu? Có ai cho client tự khai user/tenant/role không?
5. **Resource:** tài nguyên đích là gì, có owner, tenant, ACL, nhóm hoặc nhãn nhạy cảm không?
6. **Action:** đây là read, update, delete, export, share, gọi công cụ hay thao tác khác? Chính sách quyền tương ứng là gì?
7. **Enforcement:** kiểm tra quyền nằm ở server, gần nơi thực hiện thao tác và có áp dụng trên mọi đường đi không?
8. **Data minimization:** response, template context, cache và log có chỉ chứa trường được phép không?
9. **Race/caching:** quyền có thể thay đổi sau lúc tạo link hoặc trong khi task chạy không? Cache/job có giữ đúng phạm vi quyền không?
10. **Tests:** có test cả người dùng có quyền, không có quyền, input “sạch”, input bất thường và sink đặc biệt không?

Một mẫu đánh giá ngắn có thể dùng khi code review:

```text
Input được parse/validate:           Có / Không
Chống injection tại sink:           Có / Không
Nguồn danh tính đã xác thực:        Có / Không
Authorization trên resource/action: Có / Không
Response chỉ trả dữ liệu được phép: Có / Không
Test vượt quyền cấp đối tượng:      Có / Không
```

Nếu ba dòng đầu đạt nhưng dòng authorization không đạt, **không thể tuyên bố endpoint an toàn** chỉ vì có sanitizer.

## 16. Tình huống tổng hợp: trang báo cáo nội bộ

Một nền tảng quản lý cho phép mở báo cáo theo URL:

```text
GET /reports/731?format=html
```

Backend đang làm những việc sau:

- Kiểm tra `report_id` là số nguyên.
- Dùng SQL binding để tìm báo cáo.
- Dùng HTML sanitizer với nội dung rich text trong báo cáo.
- Chỉ hiển thị nút tải báo cáo nếu `user.isAdmin` trong frontend.

Những lớp này đều có vai trò, nhưng **chưa chứng minh quyền truy cập báo cáo**. Một user đã đăng nhập có thể tự gọi URL với ID khác. Nếu server tra báo cáo theo ID và trả về cho bất kỳ tài khoản nào, đó là lỗi cấp quyền đối tượng.

Thiết kế cần bổ sung:

1. Server xác thực user và lấy tenant, role, group từ nguồn có thẩm quyền.
2. Khi truy vấn báo cáo, giới hạn theo tenant và quyền `read/export` dựa trên owner/ACL hoặc chính sách báo cáo.
3. Phân biệt **xem báo cáo** và **xuất file** nếu chính sách hạn chế export.
4. Nếu báo cáo tạo bất đồng bộ, kiểm tra quyền khi nhận yêu cầu và khi lấy kết quả; bảo vệ file kết quả tại storage.
5. Áp dụng SQL binding, template variable binding và HTML escaping/sanitizer tương ứng ở từng sink.
6. Test người dùng hợp lệ có quyền, hợp lệ nhưng không có quyền, khác tenant và người chỉ có quyền read; xác minh cả status code lẫn việc không lộ nội dung.

Một báo cáo có nội dung hoàn toàn “sạch” vẫn là dữ liệu nội bộ. **An toàn hiển thị** không đồng nghĩa **được phép tiết lộ**.

## 17. Ghi nhớ

**Sanitizer xử lý một đặc tính của dữ liệu trong một ngữ cảnh xác định; authorization quyết định chủ thể có được thực hiện một hành động trên một tài nguyên hay không.** Hai cơ chế giải quyết hai loại rủi ro khác nhau và phải cùng tồn tại trong thiết kế bảo mật.

Đối với injection, dùng parameterization, API có cấu trúc, allowlist, template variable binding, output encoding và sanitizer đúng ngữ cảnh để giữ dữ liệu không tin cậy khỏi trở thành cú pháp thực thi. Đối với vượt quyền, dùng danh tính đã xác thực và chính sách server-side để kiểm tra **subject + action + resource + context**, giới hạn cả đối tượng lẫn trường dữ liệu, và thực thi kiểm tra ở mọi đường đi.

Khi gặp lời giải thích “input đã sanitize nên người dùng có thể truy cập”, hãy hỏi lại: **“Sanitizer chứng minh được điều gì về quyền của người dùng với chính tài nguyên và hành động này?”** Câu trả lời là: **không có gì**. Quyền phải được chứng minh bằng một cơ chế authorization riêng, có thể kiểm thử và được áp dụng tại nơi thực hiện thao tác.
