# Kiểm tra đầu vào, chèn lệnh và xử lý dữ liệu không đáng tin

Một nền tảng học tập cho phép học viên nhập tên hiển thị, tìm bài học, nộp mã nguồn, tải tài liệu, gửi nhận xét và mở liên kết. Những chuỗi ký tự tưởng như vô hại ấy cuối cùng đi qua nhiều thành phần: trình duyệt, API gateway, server, cơ sở dữ liệu, hệ điều hành, công cụ biên dịch, bộ dựng HTML và dịch vụ bên ngoài.

Nếu chương trình **nhầm dữ liệu do người dùng kiểm soát với lệnh mà hệ thống phải thực thi**, một trường tìm kiếm có thể thay đổi ý nghĩa truy vấn; một tên tệp có thể khiến chương trình đọc sai thư mục; một đoạn mô tả được đưa thẳng vào HTML có thể bị trình duyệt diễn giải thành mã; một URL được hệ thống tải hộ có thể truy cập tài nguyên nội bộ. Tất cả thuộc cùng một họ tư duy: **rút ngắn sai ranh giới giữa dữ liệu và quyền điều khiển**.

Bài **“Kiểm tra đầu vào, chèn lệnh và xử lý dữ liệu không đáng tin”**, thuộc chương **An toàn thông tin** của mô-đun **COMPUTER_SCIENCE_FUNDAMENTALS**, giúp người học:

- Xác định nguồn dữ liệu không đáng tin, các **ranh giới tin cậy** và vị trí nguy hiểm khi dữ liệu đi vào một bộ diễn giải.
- Phân biệt **kiểm tra hợp lệ (validation)**, **chuẩn hóa (normalization/canonicalization)**, **tham số hóa**, **mã hóa đầu ra theo ngữ cảnh (contextual output encoding)** và **phân quyền (authorization)**.
- Phân tích được nguyên nhân của SQL/NoSQL/OS command injection, XSS, template injection, path traversal, SSRF, log/CSV injection và các hình thức tương tự ở mức nền tảng.
- Thiết kế API và luồng dữ liệu có tiêu chí chấp nhận rõ ràng, ít quyền, có giới hạn tài nguyên và kiểm thử phòng vệ.
- Kết nối khái niệm với kiểu dữ liệu, cú pháp/ngữ nghĩa ngôn ngữ lập trình, cấu trúc chương trình, mạng, hệ điều hành, cơ sở dữ liệu và những thao tác thực tế của một nền tảng học tập.

**Nguyên tắc xuyên suốt:** Dữ liệu bên ngoài có thể hữu ích và hoàn toàn hợp lệ, nhưng **không vì vậy mà nó đáng tin để quyết định mã lệnh, đường dẫn, câu truy vấn, quyền truy cập hoặc hoạt động của hệ thống**. Biện pháp tốt nhất thường là sử dụng giao diện khiến **dữ liệu được truyền như dữ liệu**, thay vì cố lọc một danh sách ký tự “xấu”.

> Các đoạn mã và tình huống trong bài mang tính học tập, minh họa cách thiết kế phòng vệ. Chỉ kiểm thử trên hệ thống và dữ liệu mà bạn có quyền quản lý.

## 1. Gốc rễ: dữ liệu biến thành lệnh khi vượt sai ranh giới

### 1.1. Chuỗi ký tự không tự nguy hiểm

Giả sử học viên đặt tiêu đề ghi chú:

~~~text
Tên bài: Tìm kiếm "SELECT" trong giáo trình SQL
~~~

Chuỗi này chỉ là dữ liệu văn bản. Nó hợp lệ trong một ứng dụng hỗ trợ bài học SQL. Nguy hiểm xuất hiện nếu server **nối chuỗi ấy vào mã lệnh SQL, shell, HTML hoặc biểu thức template** để một bộ diễn giải đọc lại như cú pháp.

Cùng một dấu nháy kép có thể:
- Là ký tự văn bản bình thường trong tên bài.
- Là dấu phân định string literal trong một ngôn ngữ.
- Có nghĩa đặc biệt trong một cú pháp query.
- Là dữ liệu an toàn nếu được truyền qua cơ chế tham số hóa đúng.

Không thể đánh giá “ký tự này có an toàn không?” mà **không biết ngữ cảnh đích**.

### 1.2. Source, transformation, sink

Một cách phân tích luồng dữ liệu bảo mật:

~~~text
Nguồn không đáng tin (source)
  URL query / JSON body / file / cookie / message
                     |
                     v
           Parser và validation
                     |
                     v
             Business logic
                     |
                     v
       Biến đổi / ghép chuỗi / chuẩn hóa
                     |
                     v
Đích nhạy cảm (sink)
  SQL engine / shell / template / browser / file I/O
~~~

- **Source:** Nơi dữ liệu có thể bị một tác nhân khác kiểm soát.
- **Transformation:** Các phép xử lý có thể làm dữ liệu đổi hình thức hoặc làm mất ràng buộc.
- **Sink:** Nơi một chuỗi được **diễn giải** thành lệnh hoặc quyết định nhạy cảm.

Khi review code, câu hỏi trọng tâm là: **“Có đường đi nào từ source không đáng tin tới sink mà dữ liệu trở thành cú pháp điều khiển không?”**

### 1.3. Trust boundary

**Ranh giới tin cậy** là điểm chuyển giữa các thành phần có mức quyền hoặc giả định khác nhau, ví dụ:
- Browser của học viên → API của trường.
- API → cơ sở dữ liệu.
- API → tiến trình hệ điều hành.
- Worker chấm bài → môi trường chạy mã của học viên.
- Dịch vụ nhận webhook → service nội bộ.
- Dữ liệu từ trang web bên ngoài → thành phần xử lý tài liệu.

Đi qua một ranh giới cần áp **hợp đồng dữ liệu và quyền tương ứng**. Không thể coi dữ liệu đã vượt qua API gateway là tuyệt đối đáng tin đối với mọi sink bên trong.

### 1.4. Nguy cơ xuất phát từ quyền của hệ nhận

Một học viên bình thường có thể chỉ được tìm kiếm bài public. Nhưng tiến trình API có thể có quyền:
- Kết nối database bằng tài khoản dịch vụ.
- Đọc file cấu hình máy.
- Gọi các API nội bộ.
- Chạy công cụ chuyển đổi file.

Nếu API cho học viên điều khiển cú pháp của những thao tác này, chương trình trở thành **confused deputy**: một tác nhân ít quyền lợi dụng quyền lớn hơn của dịch vụ.

Giải pháp gồm hai lớp:
1. Không cho dữ liệu bên ngoài quyết định cấu trúc lệnh.
2. Giảm quyền của dịch vụ để ngay cả khi có lỗi, phạm vi ảnh hưởng bị giới hạn.

### 1.5. Một invariant quan trọng

Với đầu vào U và một chương trình đã được thiết kế để thực hiện tác vụ T, mục tiêu lý tưởng là:

\[
\operatorname{MeaningOfCommand}(T,U)
=
\operatorname{FixedOperation}(T)
+
\operatorname{DataArgument}(U).
\]

Công thức là **mô hình tư duy**, không phải phép toán cộng trong một ngôn ngữ cụ thể. Người dùng có thể thay **giá trị tham số**, nhưng không được đổi **cấu trúc thao tác có quyền**.

## 2. Dữ liệu không đáng tin có thể tới từ đâu?

### 2.1. Không chỉ từ ô nhập trong giao diện

Các nguồn cần xem xét:

| Nguồn | Ví dụ | Vì sao không tự đáng tin? |
| --- | --- | --- |
| Form HTML | Tên hiển thị, ghi chú | Người dùng có thể sửa request ngoài UI |
| URL/query string | search, courseId, sort | Có thể tự tạo liên kết hoặc HTTP request |
| JSON/XML body | Dữ liệu đăng ký, cấu hình bài nộp | Không bắt buộc đi qua validation phía browser |
| HTTP header | Referer, User-Agent, Host | Nhiều header do client/proxy quyết định |
| Cookie | Session hoặc tùy chọn | Có thể bị sửa; cần xác minh ký số/token |
| File upload | Ảnh, PDF, ZIP, mã nguồn | Bytes, metadata và tên file do bên gửi kiểm soát |
| Database cũ | Nội dung đã lưu từ người dùng | Dữ liệu lưu bền không tự trở thành mã tin cậy |
| Webhook/queue | Thông báo từ dịch vụ khác | Có thể giả mạo, phát lại hoặc chứa trường lỗi |
| URL ngoài | Metadata từ trang tham chiếu | Nội dung có thể thay đổi ngoài kiểm soát |
| AI/model output | Trả lời, trích dẫn, tài liệu truy xuất | Văn bản được sinh không có quyền ra lệnh |
| Log/import/CSV | Dữ liệu phục hồi hoặc nhập hàng loạt | Có thể được tạo từ dữ liệu không tin cậy trước đó |

**Điều đã nằm trong database vẫn có thể không đáng tin để đưa vào HTML hoặc câu lệnh shell.** Lưu trữ không phải quá trình “rửa sạch” dữ liệu.

### 2.2. Client-side validation chỉ giúp trải nghiệm

Trình duyệt có thể dùng:

~~~html
<input type="number" min="1" max="100" />
~~~

Thao tác đó giúp người dùng bình thường tránh nhập nhầm. Nhưng một client có thể:
- Gửi HTTP request trực tiếp.
- Tắt JavaScript.
- Sửa DOM hoặc network payload.
- Dùng phiên bản app cũ.

Vì vậy **server phải kiểm tra mọi dữ liệu mà server dựa vào để quyết định**. Client-side validation là tiện ích, không là hàng rào bảo mật.

### 2.3. Internal service không tự đáng tin tuyệt đối

Nếu microservice A gọi B qua mạng nội bộ, B vẫn cần:
- Xác thực danh tính service.
- Kiểm tra quyền gọi thao tác.
- Kiểm tra schema, kích thước và dữ liệu.
- Xử lý lỗi và replay.
- Bảo vệ sink của chính mình.

Mạng nội bộ có thể bị misconfiguration, một service bị compromise hoặc bug ở upstream. **Không nên cho rằng “đã vào VPC thì payload chắc chắn đúng”**.

### 2.4. Input từ người quản trị cũng có thể nguy hiểm

Người quản trị có thể nhập tiêu đề khóa học hoặc thông báo. Nếu field này được hiển thị cho hàng nghìn người, một lỗi render HTML sẽ có phạm vi rộng.

Vai trò cao hơn không biến văn bản của người nhập thành **mã chương trình đã được review**. Với script/template được phép cấu hình có chủ đích, phải phân quyền riêng, tách môi trường và đặt chính sách cấp quyền cụ thể.

### 2.5. Threat model nhỏ cho một API

~~~text
Tài sản:
  Dữ liệu học viên, bài nộp, quyền xem bài, điểm số

Tác nhân:
  Người dùng thường, tài khoản bị chiếm, bên gửi webhook,
  tác nhân có thể điều khiển file/URL/metadata

Điểm vào:
  GET /lessons?search=...
  POST /submissions
  POST /imports
  GET /preview?url=...

Sink:
  DB query, filesystem, process runner, HTML renderer,
  outbound HTTP client

Bất biến:
  Không đổi cú pháp lệnh theo input;
  Không truy cập dữ liệu tenant khác;
  Không chạy code bên ngoài môi trường sandbox;
  Không gọi đích mạng ngoài allowlist;
  Không trả dữ liệu private thiếu quyền.
~~~

**Threat model** không cần bắt đầu bằng công cụ phức tạp; nó cần rõ **ai kiểm soát gì, tài sản nào cần bảo vệ và giới hạn quyền ở đâu**.

## 3. Năm cơ chế khác nhau thường bị trộn lẫn

### 3.1. Validation: dữ liệu có phù hợp hợp đồng không?

Ví dụ:
- courseId phải là một định danh theo format được hỗ trợ.
- durationMinutes phải là số nguyên từ 1 đến 600.
- title là chuỗi UTF-8 hợp lệ với giới hạn độ dài.
- status chỉ thuộc {draft, published, archived}.
- File upload phải nằm trong tập loại và kích thước cho phép.

Validation ngăn những trạng thái không hợp lệ đi sâu vào hệ.

### 3.2. Normalization và canonicalization

Mục tiêu là chọn một biểu diễn nhất quán:
- Trim khoảng trắng theo chính sách tên hiển thị.
- Chuẩn hóa Unicode theo trường dữ liệu.
- Phân giải đường dẫn tương đối trong thư mục gốc.
- Chuẩn hóa hostname/URL bằng parser đáng tin.

**Thứ tự xử lý rất quan trọng.** Nếu kiểm tra ở dạng A nhưng về sau giải mã sang dạng B có ý nghĩa khác, attacker có thể lợi dụng khác biệt ấy. Không tự viết phép “decode mãi tới khi không còn gì để decode” vì có thể tạo double-decoding và lỗi logic.

### 3.3. Parameterization: tách cấu trúc lệnh và giá trị

Khi truy vấn DB, thay vì nối input thành SQL text, dùng placeholder và bind value. Khi chạy chương trình, truyền arguments dạng mảng, không tự ghép một chuỗi cho shell diễn giải.

Đây là cơ chế **bảo vệ ranh giới dữ liệu–cú pháp** tại những sink thích hợp.

### 3.4. Contextual output encoding

Khi hiển thị dữ liệu trong HTML, JavaScript, URL, CSS hay thuộc tính HTML, quy tắc encoding khác nhau. Một chuỗi an toàn trong **HTML text node** chưa chắc an toàn nếu đặt vào **JavaScript source code**.

Không có một hàm “escape everything” dùng đúng cho mọi ngữ cảnh.

### 3.5. Authorization: người gọi có được làm thao tác này không?

Một courseId hoàn toàn đúng format nhưng thuộc trường học khác vẫn có thể **không được phép truy cập**.

Validation trả lời: “Giá trị này đúng cấu trúc/miền dữ liệu không?”

Authorization trả lời: “Chủ thể này có quyền với tài nguyên và thao tác này không?”

Hai lớp bổ sung nhau, không thay thế nhau.

### 3.6. Bảng đối chiếu

| Cơ chế | Câu hỏi chính | Ví dụ |
| --- | --- | --- |
| Parse | Bytes có thể hiểu thành cấu trúc nào? | JSON parser đọc object |
| Validate | Cấu trúc/giá trị có đúng hợp đồng? | score là integer 0..100 |
| Normalize | Chọn biểu diễn chuẩn nào? | Unicode NFC theo chính sách |
| Parameterize | Input có được truyền như dữ liệu? | SQL bind parameter |
| Encode output | Bộ nhận sẽ diễn giải text hay markup/code? | HTML text escaping |
| Authorize | Người gọi có quyền không? | Chỉ xem submission của mình |
| Limit resources | Request có tiêu tốn quá nhiều tài nguyên? | Giới hạn body, depth, deadline |
| Audit | Có thể kiểm tra sự kiện nhạy cảm? | Log từ chối quyền có request ID |

**Không nên thay parameterization bằng regex loại dấu nháy**, hoặc thay authorization bằng validation định dạng.

## 4. Kiểm tra đầu vào theo miền dữ liệu, không theo cảm giác “an toàn”

### 4.1. Một hợp đồng cụ thể tốt hơn “lọc ký tự lạ”

Giả sử API nhận một yêu cầu tạo bài học:

~~~json
{
  "courseId": "C7",
  "title": "Đồ thị: BFS và DFS",
  "durationMinutes": 45,
  "status": "draft",
  "tags": ["graph", "algorithm"]
}
~~~

Hợp đồng có thể yêu cầu:

- courseId là chuỗi với định dạng định danh đã công bố, độ dài hữu hạn.
- title là Unicode text không rỗng sau chính sách trim, giới hạn theo code point/byte thực tế.
- durationMinutes là số nguyên trong khoảng 1..600.
- status là enum do ứng dụng quy định, không chấp nhận giá trị bất kỳ.
- tags là array tối đa 20 phần tử; mỗi tag có giới hạn độ dài và kiểu.
- Những field không được hỗ trợ sẽ bị từ chối hoặc bỏ qua theo quy tắc tường minh, không tự chấp nhận thành thuộc tính nội bộ.

Điều này giúp giảm dữ liệu bất thường, lỗi kiểu và tài nguyên. Nhưng **vẫn cần query parameterization và authorization** sau validation.

### 4.2. Validation theo loại dữ liệu

Ví dụ Python thuần cho một số trường:

~~~python
from typing import Any


def validate_duration(value: Any) -> int:
    # bool là subclass của int trong Python:
    # isinstance(True, int) trả True.
    if type(value) is not int:
        raise ValueError("durationMinutes phải là số nguyên")

    if not 1 <= value <= 600:
        raise ValueError("durationMinutes ngoài phạm vi")

    return value


def validate_status(value: Any) -> str:
    allowed = {"draft", "published", "archived"}

    if not isinstance(value, str) or value not in allowed:
        raise ValueError("status không hợp lệ")

    return value
~~~

Điểm dễ bỏ sót: ở Python, **bool là subclass của int**. Nếu schema nói integer không bao gồm boolean, cần kiểm tra chính xác hoặc dùng validator được cấu hình phù hợp.

### 4.3. Range validation khác business validation

Một điểm số 99 nằm trong khoảng 0..100, nhưng học viên có được tự gửi trường score=99 vào API không? **Không** nếu điểm chỉ do service chấm bài có thẩm quyền ghi.

- **Syntactic/type validation:** score là number.
- **Range validation:** score nằm 0..100.
- **Business/authorization validation:** ai được phép chấm bài, chấm bản nào, có được sửa sau khi đã khóa điểm không?
- **Consistency validation:** cập nhật có làm sai trạng thái giữa các bản ghi không?

Đầu vào đúng kiểu và đúng khoảng **không chứng minh thao tác được phép**.

### 4.4. Allowlist tốt khi miền giá trị thật sự hữu hạn

Nếu API hỗ trợ sort:

~~~text
sort = newest | oldest | title
~~~

Hãy ánh xạ từ lựa chọn này sang một cấu trúc query được hardcode:

~~~python
SORT_FIELDS = {
    "newest": ("published_at", "DESC"),
    "oldest": ("published_at", "ASC"),
    "title": ("title", "ASC"),
}


def choose_sort(sort_name: str):
    try:
        return SORT_FIELDS[sort_name]
    except KeyError:
        raise ValueError("sort không được hỗ trợ")
~~~

Không lấy trực tiếp tên column hoặc hướng sort bất kỳ từ client để nối thành SQL. **Tên cột, bảng và từ khóa cấu trúc thường không thể bind như value placeholder**, nên chọn từ allowlist có kiểm soát.

### 4.5. Blocklist ký tự thường không đủ

Một bộ lọc nói “cấm dấu nháy đơn, dấu chấm phẩy, dấu ngoặc” có thể:
- Chặn tên người, tên bài hay nội dung học SQL hợp lệ.
- Bỏ sót cách biểu diễn khác hoặc điểm sink không dùng đúng ký tự ấy.
- Khó bảo trì khi parser/giao thức thay đổi.
- Tạo ảo tưởng rằng code nối chuỗi đã an toàn.

**Cần tách cấu trúc lệnh bằng API**, còn validation phải phản ánh domain. Chặn ký tự chỉ phù hợp nếu ký tự ấy **không thuộc miền dữ liệu hợp lệ theo đặc tả**, không phải một bản vá tổng quát cho injection.

### 4.6. Giới hạn kích thước sớm

Nếu API nhận JSON body tối đa 1 MB:
- Gateway nên giới hạn kích thước request khi có thể.
- Server cũng có giới hạn decode/parse phù hợp.
- Trường string, array và nested depth có giới hạn theo use case.
- Không đọc vô hạn vào RAM trước khi kiểm tra độ lớn.
- Cần xử lý Content-Length thiếu/sai và streaming an toàn theo framework.

Một payload đúng format nhưng dài hàng trăm MB có thể gây **denial of service**, ngay cả khi không chứa ký tự injection.

### 4.7. Thiếu, null, rỗng và kiểu sai

Đầu vào:

~~~json
{"title": null}
~~~

khác với:

~~~json
{}
~~~

và khác:

~~~json
{"title": ""}
~~~

Ứng dụng cần chọn rõ:
- Field bắt buộc phải có.
- Null có nghĩa “xóa giá trị” hay không.
- String rỗng có được chấp nhận.
- PUT khác PATCH thế nào.
- Những field không được phép cập nhật có bị bỏ qua hay từ chối.

Không nên dựa vào truthiness chung chung vì 0, false và chuỗi rỗng có thể mang nghĩa hợp lệ khác nhau.

### 4.8. Kiểm tra hai lần có thể khác nhau ở hai tầng

Gateway có thể parse request theo một quy tắc; framework server parse lại theo quy tắc khác. Nếu hệ xử lý percent-encoding, duplicate query parameters hoặc content types không thống nhất, có thể xuất hiện **parser differential**.

Nên:
- Có một hợp đồng canonical rõ.
- Tránh decode/encode nhiều lần không kiểm soát.
- Không chỉ tin vào validation ở proxy nếu backend diễn giải khác.
- Từ chối yêu cầu mơ hồ như duplicate field nhạy cảm khi hợp đồng không cho phép.

Đặc biệt với chữ ký request, hai bên phải thống nhất **dữ liệu nào chính xác được ký** và thứ tự chuẩn hóa.

## 5. SQL injection: khi dữ liệu biến thành cú pháp truy vấn

### 5.1. SQL là ngôn ngữ lập trình truy vấn

SQL có từ khóa, identifier, string literals, biểu thức Boolean, thứ tự thực thi và quyền truy cập. Nếu một ứng dụng nối một chuỗi người dùng vào câu lệnh SQL, database có thể phân tích cú pháp của chuỗi mới như **một phần của chương trình truy vấn**.

Một ví dụ sai về thiết kế:

~~~python
def find_lesson_unsafe(conn, search_text):
    sql = (
        "SELECT lesson_id, title FROM lessons "
        "WHERE title = '" + search_text + "'"
    )
    return conn.execute(sql).fetchall()
~~~

Hàm trên đặt search_text trực tiếp vào **vị trí string literal trong SQL text**. Nó phụ thuộc vào cách parser SQL hiểu dấu quote và ký tự đặc biệt. Đây là **mẫu không được sử dụng**, chỉ để nhận diện lỗi.

### 5.2. Thất bại của ranh giới dữ liệu–lệnh

Giả sử người học tìm tiêu đề chứa dấu nháy, chẳng hạn:

~~~text
Children's Guide to Databases
~~~

Ngay cả một input bình thường cũng có thể làm SQL được ghép thành câu không hợp lệ nếu không xử lý. Người có chủ đích có thể thử nội dung khiến điều kiện truy vấn đổi nghĩa, tùy dialect và sink.

Điểm quan trọng **không phải ghi nhớ một payload cụ thể**, mà là: **mọi byte được nối vào SQL text đều có cơ hội trở thành cú pháp sau khi parser chạy**.

### 5.3. Tham số hóa SQL

Cách đúng với Python sqlite3 và placeholder dạng dấu hỏi:

~~~python
import sqlite3


def find_lesson_by_title(
    conn: sqlite3.Connection, search_text: str
):
    cursor = conn.execute(
        """
        SELECT lesson_id, title
        FROM lessons
        WHERE title = ?
        """,
        (search_text,),
    )
    return cursor.fetchall()
~~~

Ở đây:
- SQL structure được định nghĩa trước.
- search_text là **parameter value**.
- SQLite xử lý giá trị theo ngữ nghĩa parameter, không phân tích lại nó thành cấu trúc SQL.
- Một input có dấu quote vẫn là dữ liệu để so sánh.

**Placeholder syntax phụ thuộc driver**: SQLite dùng ?, nhiều driver khác dùng %s, :name hoặc cú pháp riêng. Không copy nguyên placeholder giữa các driver rồi giả định tương thích.

### 5.4. An toàn không đến từ việc “escape thủ công”

Có người cố sửa bằng cách thay một dấu nháy đơn thành hai dấu nháy. Đây là chiến lược mong manh:
- Dialect có khác biệt về escape.
- Encoding, connection configuration và kiểu literal có thể khác.
- Dễ bỏ sót một đường code.
- Không giải quyết injection qua identifier/ORDER BY.
- Tăng khả năng tạo bug ở dữ liệu hợp lệ.

Dùng **parameterized query** thông qua driver chuẩn là cách mặc định khi chèn **value**. Không xây một thư viện escape SQL riêng để thay thế.

### 5.5. Tìm kiếm LIKE cần lưu ý wildcard

Một truy vấn tìm title chứa search_text có thể dùng:

~~~sql
SELECT lesson_id, title
FROM lessons
WHERE title LIKE ?;
~~~

Tham số hóa ngăn input đổi cú pháp SQL, nhưng **% và _ có thể có nghĩa wildcard của LIKE**. Nếu ứng dụng muốn tìm chuỗi literal, cần escape wildcard theo **cú pháp LIKE và ESCAPE của database**, rồi bind tham số kết quả.

Đây là khác biệt:
- **Injection safety:** Không cho input thay SQL grammar.
- **Search semantics:** Người dùng muốn wildcard hay exact substring?

Hai yêu cầu không thay nhau. Parameterization tốt vẫn có thể trả nhiều bản ghi hơn mong muốn nếu business semantics của wildcard không được thiết kế.

### 5.6. LIMIT, sort và table name

Giá trị giới hạn số bản ghi có thể được bind nếu driver/DB hỗ trợ dạng đó, nhưng trước hết phải validation:

~~~python
def validate_limit(raw_limit) -> int:
    if type(raw_limit) is not int:
        raise ValueError("limit phải là integer")
    if not 1 <= raw_limit <= 100:
        raise ValueError("limit nằm ngoài 1..100")
    return raw_limit
~~~

Đối với column name/direction, không nối trực tiếp raw string. Hãy chọn từ **danh sách cấu trúc query cố định**. Ví dụ mã dịch vụ biết sẵn ba lựa chọn newest/oldest/title và build SQL từ những constant ấy.

### 5.7. Stored procedure không tự miễn nhiễm

Một stored procedure nhận parameter rồi lại xây dynamic SQL bằng phép nối chuỗi vẫn có thể tái tạo lỗi injection. Một ORM cũng có thể bị khai thác nếu lập trình viên dùng hàm raw SQL hoặc tự ghép query fragments từ input.

Không quan trọng nhãn “ORM” hay “stored procedure”; hãy kiểm tra **ranh giới cuối cùng giữa query structure và data values**.

### 5.8. Quyền database vẫn phải tối thiểu

Ngay cả khi truy vấn có lỗi, DB account chỉ được phép SELECT những bảng cần thiết giúp giảm tác động hơn tài khoản có quyền quản trị toàn bộ.

Nguyên tắc:
- Tách tài khoản đọc và ghi nếu kiến trúc phù hợp.
- Không cho service web quyền schema migration ở runtime nếu không cần.
- Bật query timeout/limit để giảm hậu quả query đắt.
- Ràng buộc tenant/ownership ở tầng ứng dụng và cơ chế DB thích hợp.
- Không trả nguyên lỗi SQL cùng schema/table names cho client.

**Least privilege là lớp giảm thiểu hậu quả, không thay parameterization.**

## 6. SQL query đúng cấu trúc vẫn có thể sai phân quyền

### 6.1. ID hợp lệ không đồng nghĩa được xem

API:

~~~text
GET /submissions/S102
~~~

Giả sử S102 là submission của học viên U99, nhưng người gọi là U42. Query sau hoàn toàn tham số hóa:

~~~sql
SELECT *
FROM submissions
WHERE submission_id = ?;
~~~

Tuy nhiên nếu service không kiểm tra ownership/tenant, nó vẫn có thể trả bài nộp của U99. Đây là **broken object-level authorization**, không phải SQL injection.

### 6.2. Gắn scope vào truy vấn

Một mẫu có thể:

~~~python
def get_own_submission(conn, submission_id, student_id):
    row = conn.execute(
        """
        SELECT submission_id, lesson_id, status
        FROM submissions
        WHERE submission_id = ?
          AND student_id = ?
        """,
        (submission_id, student_id),
    ).fetchone()
    return row
~~~

student_id phải lấy từ **danh tính đã xác thực phía server**, không tin field studentId mà client tự gửi nếu nó quyết định quyền sở hữu.

### 6.3. Toàn vẹn ở database

Một API hoàn thành bài phải có rule:
- Học viên chỉ cập nhật tiến độ của chính mình.
- lesson tồn tại và người học có quyền.
- Một completion không bị tính lặp.
- Trạng thái transition hợp lệ.
- Dữ liệu cuối thỏa invariant.

Có thể cần **unique constraint, transaction hoặc compare-and-swap**. Validation trong code trước khi INSERT không đủ tránh race giữa hai request đồng thời.

### 6.4. Transaction không thay thế authorization

Một transaction SERIALIZABLE có thể cam kết rất nhất quán một thao tác **không được phép** nếu business service thiếu kiểm tra quyền. Tính toàn vẹn dữ liệu và quyền truy cập phải được thiết kế độc lập rồi kết hợp.

## 7. NoSQL/query-object injection: cấu trúc JSON cũng có ngữ nghĩa

### 7.1. JSON không tự là giá trị vô hại

Một API có thể nhận body:

~~~json
{"email": "learner@example.invalid"}
~~~

Nhưng nếu ứng dụng không kiểm tra email là **string**, client có thể gửi một **object** có cấu trúc và toán tử của query engine theo giao diện đó. Nếu server truyền nguyên object làm điều kiện query, dữ liệu đầu vào đã trở thành **cấu trúc điều khiển truy vấn**.

Vấn đề không chỉ ở SQL text; nó có thể xuất hiện ở **các API nhận cấu trúc điều kiện**.

### 7.2. Mẫu dễ sai

~~~javascript
// MINH HỌA SAI: client có thể quyết định toàn bộ filter structure.
const filter = req.body.filter;
const results = await lessons.find(filter).toArray();
~~~

Nếu business chỉ cho phép tìm bài theo courseId và status, việc truyền tùy ý filter có thể mở các toán tử, field hoặc phép so sánh chưa được cho phép. Ngay cả khi query engine không chạy JavaScript, việc **nới quyền kiểm soát filter** vẫn tạo rủi ro.

### 7.3. Xây filter từ những field đã xác minh

~~~javascript
function makeLessonFilter(body, authenticatedTenantId) {
  if (
    typeof body !== "object" ||
    body === null ||
    Array.isArray(body)
  ) {
    throw new Error("Request body không hợp lệ");
  }

  if (typeof body.courseId !== "string") {
    throw new Error("courseId phải là string");
  }

  if (!["draft", "published"].includes(body.status)) {
    throw new Error("status không được hỗ trợ");
  }

  return {
    tenantId: authenticatedTenantId,
    courseId: body.courseId,
    status: body.status
  };
}
~~~

Bản filter được **server tạo với keys và operators cố định**. Dữ liệu client chỉ đi vào những value đã được kiểm tra. Tuy vậy, cần xác thực quyền courseId/tenant và giới hạn kích thước, paging ở lớp khác.

### 7.4. Không coi JSON object là string

Nếu code mặc định email là string nhưng HTTP parser cho phép object/array, cú pháp truy vấn có thể thay đổi. Cách sửa:
- JSON schema kiểm tra kiểu bắt buộc ở runtime.
- Không dùng request body làm raw query.
- Server chọn field được phép và giá trị đơn giản.
- Tránh chuyển input thành DSL/query string khác mà thiếu kiểm tra.
- Giới hạn nested depth, array length và operators được phép.

**Một API nhận query DSL có chủ đích** vẫn có thể hợp lệ, nhưng đó là một ngôn ngữ người dùng được quyền lập trình truy vấn, phải có parser, allowlist, query-cost budget và authorization rõ ràng.

### 7.5. Không dựa vào tên sản phẩm

Document databases, search engines và graph query APIs có nhiều cú pháp. Không thể cho rằng “NoSQL injection luôn dùng ký tự $” hoặc một filter cụ thể dùng được với mọi hệ.

Nguyên lý chung: **cấu trúc điều khiển không được đến trực tiếp từ nguồn ít quyền nếu hợp đồng chỉ cho phép dữ liệu**. Khi có DSL, phải kiểm tra AST và quyền của các phép toán.

## 8. OS command injection: dữ liệu được đưa vào shell

### 8.1. Shell là một ngôn ngữ, không phải một hàm gọi chương trình vô hại

Một hệ điều hành cho phép tạo tiến trình để chạy công cụ đã cài đặt. Nhưng **shell** như sh, Bash hoặc PowerShell có các quy tắc diễn giải riêng:
- Phân tách lệnh và đối số.
- Trích dẫn và escape.
- Mở rộng biến và ký tự đặc biệt.
- Redirection và pipeline.
- Command substitution trong một số cú pháp.
- Thực thi nhiều thao tác trong cùng một biểu thức.

Nếu ứng dụng nối input người dùng vào **shell command string**, input có thể thay đổi cấu trúc lệnh mà chương trình dự định thực hiện.

### 8.2. Mẫu nguy hiểm

~~~python
import os


def inspect_file_unsafe(filename: str) -> None:
    # MẪU SAI: filename được nối vào cú pháp shell.
    os.system("file " + filename)
~~~

Chương trình có ý định kiểm tra loại tệp, nhưng đối số filename có thể chứa ký tự được shell hiểu như điều khiển. Không cần triển khai hay kiểm thử payload tấn công để nhận ra lỗi: **người dùng có quyền tác động tới chuỗi chương trình được shell phân tích**.

### 8.3. Dùng API không gọi shell và truyền arguments có cấu trúc

Một mẫu Python với công cụ/đường dẫn do server xác định:

~~~python
import subprocess
from pathlib import Path


def inspect_file(upload_path: Path) -> str:
    # upload_path phải đã được gán bởi hệ thống,
    # không dùng trực tiếp tên file từ client.
    result = subprocess.run(
        ["/usr/bin/file", "--", str(upload_path)],
        shell=False,
        check=True,
        capture_output=True,
        text=True,
        timeout=5,
    )
    return result.stdout
~~~

Cách này:
- Không nhờ shell phân tích lại một chuỗi lệnh.
- Tách tên executable và danh sách arguments.
- Dùng đường dẫn executable đã biết thay vì lệ thuộc PATH.
- Thêm timeout, kiểm tra exit status và giới hạn chức năng.

**Lưu ý:** -- là convention kết thúc options của một số chương trình, **không phải mọi chương trình**. Phải xem công cụ hỗ trợ gì. Một argument có thể vẫn bị **chương trình đích** hiểu như option/đường dẫn nếu dùng sai giao diện.

### 8.4. Tránh gọi process khi đã có library

Nếu cần tính hash file, thường dùng thư viện trong process thay vì gọi shell:

~~~python
import hashlib


def sha256_file(path: str) -> str:
    hasher = hashlib.sha256()

    with open(path, "rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            hasher.update(chunk)

    return hasher.hexdigest()
~~~

Cách này giảm bớt một sink command injection, nhưng **không tự xử lý path traversal, quyền file, symlink, file rất lớn hoặc race**. Mỗi ranh giới vẫn cần kiểm tra riêng.

### 8.5. Argument injection khác shell injection

Ngay cả khi shell=False, nếu tên file do người dùng chọn bắt đầu bằng dấu gạch ngang, một công cụ command-line có thể coi nó là **option**. Ví dụ công cụ có option bật chế độ đặc biệt; người dùng có thể vô tình hoặc cố ý điều chỉnh hành vi.

Biện pháp:
- Tạo tên file nội bộ do server cấp.
- Dùng -- khi công cụ hỗ trợ.
- Đặt giới hạn options từ danh sách cho phép.
- Không cho user tự chọn executable, command flags hoặc working directory.
- Hạn chế quyền tiến trình và tài nguyên.

**Không gọi shell** giải quyết một loại rủi ro lớn, nhưng không chứng minh mọi chương trình được gọi đều an toàn với mọi argument.

### 8.6. Chạy mã nộp của học viên là một bài toán khác

Nền tảng chấm bài có thể được **thiết kế cố ý chạy mã không đáng tin**. Chỉ đổi subprocess sang shell=False không đủ bảo vệ host.

Cần mô hình **sandbox thực thi**:
- Tách danh tính/namespace/container hoặc cơ chế cô lập mạnh hơn theo mức rủi ro.
- Không cấp secrets, token hay socket quản trị.
- Giới hạn CPU, RAM, thời gian chạy, file descriptor, số tiến trình và dung lượng đĩa.
- Mặc định chặn hoặc giới hạn egress network theo nhu cầu.
- Filesystem tạm và quyền tối thiểu.
- Không chạy mã học viên trong process quyền cao của API.
- Có vòng đời cleanup và monitoring.
- Xem xét kernel isolation và các giới hạn của container runtime.

Một sandbox cần **đánh giá và cấu hình theo threat model**; chỉ ghi “chạy trong Docker” không tự chứng minh an toàn với mọi mã.

## 9. Path traversal và ranh giới filesystem

### 9.1. Tên file là dữ liệu, đường dẫn là quyền truy cập

Một API có thể trả file đã nộp:

~~~text
GET /attachments?name=solution.pdf
~~~

Nếu server nối raw input với thư mục lưu trữ:

~~~python
from pathlib import Path


def open_file_unsafe(root: Path, name: str):
    return open(root / name, "rb")
~~~

thì name có thể chứa đường dẫn tương đối, đường dẫn tuyệt đối hoặc các cách biểu diễn đặc biệt. API được thiết kế chỉ trả file trong **thư mục bài nộp**, nhưng thao tác file có thể vượt phạm vi ấy nếu không kiểm soát.

### 9.2. Dùng ID thay vì cho client chọn path

Một thiết kế an toàn hơn:

~~~text
GET /attachments/A103

Database metadata:
  assetId = A103
  ownerId = U42
  storageKey = submissions/7f3c...bin
~~~

Flow:
1. Xác thực người gọi.
2. Kiểm tra quyền với asset A103.
3. Lấy storageKey từ metadata có thẩm quyền.
4. Kiểm tra storageKey thuộc phạm vi được phép.
5. Mở object/file qua API có giới hạn đúng.

Client chỉ cung cấp **asset ID**, không có quyền quyết định đường dẫn vật lý. Điều này giảm rủi ro nhưng metadata vẫn phải được bảo vệ và xác minh.

### 9.3. Phân giải đường dẫn là một bước, không phải tất cả

Nếu có tình huống buộc nhận relative path, cần:
- Phân tích cú pháp đúng hệ điều hành.
- Từ chối absolute path nếu không được phép.
- Giải quyết .. và dạng phân tách đặc biệt.
- Xác minh đường dẫn đã chuẩn hóa nằm dưới thư mục gốc.
- Xử lý symlink/hardlink, case sensitivity và mount points.
- Chống TOCTOU khi path có thể bị thay đổi giữa check và open.

Ví dụ minh họa trên môi trường có Python Path:

~~~python
from pathlib import Path


def resolve_under_root(root: Path, relative: str) -> Path:
    if not isinstance(relative, str) or not relative:
        raise ValueError("Đường dẫn không hợp lệ")

    base = root.resolve(strict=True)
    candidate = (base / relative).resolve(strict=True)

    if not candidate.is_relative_to(base):
        raise PermissionError("Đường dẫn vượt thư mục gốc")

    return candidate
~~~

Hàm này chỉ **kiểm tra vị trí tại thời điểm resolve**. Hàm is_relative_to có từ Python 3.9 trở lên; chưa xử lý một số race nếu attacker có thể thay symlink sau khi check. Không lấy đây làm giải pháp đầy đủ cho thư mục upload do attacker có quyền sửa.

### 9.4. Time-of-check to time-of-use (TOCTOU)

~~~text
T1: Server kiểm tra path trỏ vào thư mục được phép.
T2: Một tác nhân đổi symlink hoặc file mapping.
T3: Server mở path theo tên đã kiểm tra.
~~~

Nếu đích đã đổi ở T2, kết quả mở có thể khác đích đã kiểm tra. Để chống tốt hơn trong môi trường nhạy cảm có thể dùng **handle-relative/openat-like APIs, flags ngăn theo symlink, quyền filesystem và root confinement** theo hệ điều hành.

Quan trọng hơn: đừng cho attacker quyền thay đổi **cấu trúc thư mục** mà process quyền cao sẽ đọc theo path từ client.

### 9.5. Đường dẫn URL và đường dẫn filesystem khác nhau

Một request:

~~~text
GET /static/lessons/intro.pdf
~~~

đi qua HTTP server, router và có thể nhiều lớp percent decoding. Không được giả định cách giải mã URL tự động trùng cách phân giải path của filesystem.

Nếu proxy dùng một representation để quyết định cho phép còn backend dùng representation khác để mở file, có thể xảy ra **canonicalization mismatch**. Nên dùng framework/static-file handler an toàn, có root đã cấu hình và không xây file path từ request text một cách tự do.

### 9.6. File upload name không phải storage path

Tên file originalFilename phù hợp để **hiển thị**, không nhất thiết là tên file dùng lưu vật lý. Có thể:
- Cấp random assetId và storage key ở server.
- Lưu originalFilename như metadata đã kiểm tra/giới hạn.
- Không cho dùng dấu phân cách đường dẫn.
- Giới hạn chiều dài và ký tự điều khiển.
- Khi hiển thị, encode theo ngữ cảnh HTML.
- Khi tải về, tạo Content-Disposition an toàn bằng library phù hợp.

Một tên file hợp lệ trong môi trường này không nhất thiết hợp lệ trên môi trường khác.

## 10. SSRF: máy chủ bị biến thành HTTP client ngoài ý muốn

### 10.1. Khác với truy cập từ trình duyệt

Giả sử học viên nhập URL để tạo preview bài tham khảo:

~~~text
POST /link-preview
{"url": "https://example.org/article"}
~~~

Nếu server tự tải **bất kỳ URL nào** client đưa, server sẽ gửi HTTP request từ mạng của mình. Server có thể truy cập những host mà browser người dùng **không thể** truy cập, như các dịch vụ nội bộ hoặc địa chỉ quản trị.

Đó là một dạng **Server-Side Request Forgery (SSRF)**: biến một chức năng tải hộ thành khả năng điều khiển request từ server.

### 10.2. Trust boundary của SSRF

~~~text
Người dùng kiểm soát URL
            |
            v
       API preview
            |
            | outbound HTTP
            v
     Server-side network
         /       \
     Internet    Nội bộ
                   |
                   v
          Các dịch vụ nhạy cảm
~~~

Không phải mọi URL đều nguy hiểm. Rủi ro là server có **năng lực kết nối và danh tính** mà client không nên được điều khiển tự do.

### 10.3. Mô hình phòng vệ nhiều lớp

- Nếu có thể, dùng **allowlist hostname/service** thật sự cần.
- Giới hạn scheme chỉ với HTTPS/HTTP theo yêu cầu, từ chối scheme không được hỗ trợ.
- Parse URL bằng library chuẩn, không dùng regex đơn giản.
- Kiểm tra userinfo, port, host, IP literals và hostname quốc tế theo chính sách.
- Giải quyết DNS một cách nhất quán, kiểm tra địa chỉ IP kết quả và kết nối thực tế.
- Chặn địa chỉ loopback, private, link-local, metadata endpoints và mạng quản trị theo chính sách.
- Hạn chế redirect, **kiểm tra lại mọi đích sau redirect**.
- Chống DNS rebinding bằng cách kiểm tra binding giữa **IP được kiểm tra và IP kết nối thực tế**.
- Thiết lập egress firewall/network policy, không cấp secrets cho fetcher.
- Giới hạn kích thước response, content type, redirect count và timeout.
- Không forward cookie/token của người dùng hoặc header nội bộ không cần thiết.

**Kiểm tra chuỗi hostname trước khi fetch chưa đủ** nếu DNS hoặc redirect khiến kết nối đi tới địa chỉ khác.

### 10.4. DNS resolution và kết nối là hai bước

Một lỗi thiết kế thường gặp là:
1. Resolve hostname và kiểm tra IP không thuộc mạng cấm.
2. Sau đó library HTTP lại tự resolve hostname lần nữa.
3. Kết quả DNS ở hai lần có thể khác.

Một fetcher có yêu cầu bảo mật cao cần **ghim hoặc xác minh địa chỉ mạng thực sự được kết nối** theo cơ chế thư viện hỗ trợ, đồng thời giữ kiểm tra TLS hostname và SNI đúng. Tự hack HTTPS bằng cách thay Host header không phải giải pháp đơn giản và an toàn.

### 10.5. Redirect cũng là đầu vào không đáng tin

Một URL ban đầu trỏ tới host public hợp lệ nhưng trả HTTP redirect. Nếu library tự động đi tới địa chỉ mới mà không kiểm tra lại, allowlist bước đầu không còn ý nghĩa.

Chính sách:
- Hoặc tắt redirect.
- Hoặc xử lý từng hop với cùng validation/egress policy.
- Giới hạn số redirect.
- Không chuyển authorization header nhạy cảm sang origin khác.

### 10.6. Không cho fetch URL khi không cần

Nếu mục tiêu chỉ lưu một link bài tham khảo, server có thể **lưu URL đã validate** và để trình duyệt người dùng mở trực tiếp trong bối cảnh thích hợp, thay vì tự tải nội dung về server. Cần xem các rủi ro XSS/phishing trên giao diện nhưng đã bỏ được một đường SSRF server.

Nếu bắt buộc fetch, nên dùng **fetcher tách biệt với egress hạn chế và ít quyền**, không dùng chính process có quyền truy cập database admin hoặc metadata service.

### 10.7. URL validation khác authorization

Một URL https://public.example.org có thể hợp lệ về cú pháp nhưng **không nằm trong dịch vụ được phép fetch**. Một đường dẫn nội bộ có thể hợp lệ nếu service đã có quyền thao tác chuyên biệt, nhưng không vì thế cho mọi user truyền nó.

“URL parse được” là validation; “API được phép gọi host này thay cho user hay không” là **authorization/capability policy**.

## 11. XSS: dữ liệu được trình duyệt hiểu như mã giao diện

### 11.1. Cross-Site Scripting là lỗi ở ngữ cảnh đầu ra

**XSS (Cross-Site Scripting)** xảy ra khi nội dung không đáng tin được đưa vào trang web trong ngữ cảnh khiến browser **diễn giải như cấu trúc hoặc mã chủ động** thay vì dữ liệu văn bản.

Ví dụ, ứng dụng muốn hiện nhận xét của học viên. Nếu code đưa nhận xét vào DOM bằng một API diễn giải HTML mà không có bảo vệ phù hợp, input có thể được coi là markup.

### 11.2. Trường hợp nguy hiểm trong JavaScript

~~~javascript
// MẪU SAI: text của học viên bị phân tích như HTML.
const comment = response.comment;
document.getElementById("comment").innerHTML = comment;
~~~

Vấn đề là **innerHTML** sẽ parse markup, trong khi nghiệp vụ chỉ muốn hiển thị text.

### 11.3. Cách đơn giản: textContent

~~~javascript
const comment = response.comment;

if (typeof comment !== "string") {
  throw new Error("Comment phải là string");
}

document.getElementById("comment").textContent = comment;
~~~

textContent sẽ đặt nội dung như văn bản, không giải thích thành thẻ HTML. Nhưng nếu ứng dụng cần hỗ trợ rich text thực sự, phải thiết kế một **ngôn ngữ markup được phép** và bộ xử lý phù hợp; không thể thay mọi nơi bằng textContent rồi vẫn mong định dạng hoạt động.

### 11.4. Stored, reflected và DOM-based XSS

- **Stored XSS:** Nội dung được lưu lại (ví dụ nhận xét, tiểu sử) rồi hiển thị cho nhiều người trong ngữ cảnh không an toàn.
- **Reflected XSS:** Nội dung từ request được đưa trở lại ngay trong response HTML không an toàn.
- **DOM-based XSS:** JavaScript phía client lấy một source không đáng tin và đưa vào sink DOM không an toàn.

Các dạng có thể chồng lấn. Phân loại giúp tìm **điểm vào và nơi diễn giải**, không phải ba nguyên nhân hoàn toàn độc lập.

### 11.5. HTML text, HTML attribute, JavaScript, URL và CSS là những ngữ cảnh khác nhau

| Sink | Ví dụ | Biện pháp nên ưu tiên |
| --- | --- | --- |
| HTML text node | Tiêu đề trong thẻ p | Escaping HTML text hoặc textContent |
| HTML attribute | alt, title | Attribute encoding và API DOM theo attribute phù hợp |
| URL attribute | href, src | Validate scheme/origin và đặt attribute an toàn |
| JavaScript source | Inline script, event handler | Không nhúng data trực tiếp vào mã JS |
| CSS/style | Giá trị style | Chỉ nhận kiểu/giá trị được phép, tránh ghép CSS tùy ý |
| Raw HTML | Rich text editor | Sanitizer được duy trì, cấu hình allowlist nghiêm ngặt |

Một hàm escape HTML text **không** tự an toàn cho mọi URL hoặc JavaScript string. Cần giảm số sink cho phép diễn giải mã.

### 11.6. Framework tự escape nhưng có cửa thoát nguy hiểm

Nhiều framework template hiện đại mặc định escape các biến trong HTML text/attribute. Tuy nhiên vẫn có:
- Raw HTML directives.
- Unsafe DOM APIs.
- Phần HTML được dựng bằng string tùy ý.
- Bỏ autoescape hoặc đánh dấu nội dung là trusted không đúng.
- Third-party widgets/plugins.
- Render Markdown ra HTML bằng một pipeline không sanitizer đúng.

Không nên dựa vào câu “framework của chúng ta tự chống XSS” mà bỏ qua những chỗ code **cố ý tắt cơ chế bảo vệ**.

### 11.7. Content Security Policy là lớp bổ sung

**CSP (Content Security Policy)** có thể giới hạn những nguồn script và cách script được thực thi. Nó hữu ích trong chiến lược phòng thủ nhiều lớp, nhưng:
- Cấu hình sai có thể gần như không có tác dụng.
- Một số chức năng web yêu cầu điều chỉnh cẩn thận.
- CSP không biến HTML injection thành dữ liệu văn bản.
- Có thể vẫn có lỗi khác như data exfiltration qua chức năng ứng dụng hợp lệ.

**Output encoding/sanitization đúng ngữ cảnh vẫn là phòng vệ chính**, CSP là lớp bổ sung.

### 11.8. Một tình huống học tập

Giảng viên nhập mô tả bài học có ký hiệu toán như:

~~~text
Khi x < 5 và y > 0, vòng lặp tiếp tục.
~~~

Ứng dụng phải hiển thị dấu < và > như ký tự văn bản, không vô tình biến chúng thành markup hoặc bỏ mất nội dung. Nếu người dùng chọn rich text, hệ cần render Markdown/HTML theo một tập cấu trúc được phép và **không cho diễn giải nội dung thành script**.

Ngăn XSS đúng không có nghĩa **cấm người học học về HTML/JavaScript** trong nội dung bài giảng.

## 12. Template injection: dữ liệu bị đánh giá như biểu thức

### 12.1. Template engine là bộ thông dịch nhỏ

Nhiều hệ thống tạo email, trang HTML hoặc báo cáo từ template:
- Template được lập trình viên cấu hình.
- Dữ liệu người dùng được đưa vào **biến** của template.
- Template engine dùng cú pháp để lặp, điều kiện, formatting hoặc gọi một số hàm.

Nếu user có quyền điều khiển **mã nguồn template**, engine có thể đánh giá cú pháp đó bằng quyền của ứng dụng. Đây là lớp rủi ro **Server-Side Template Injection (SSTI)** khi template được thực thi trên server.

### 12.2. Hai thiết kế khác nhau

Mẫu nguy hiểm về nguyên lý:

~~~python
# MINH HỌA SAI: dùng input người dùng làm template source.
template_source = request_data["message"]
template = template_engine.from_string(template_source)
return template.render(server_context)
~~~

Trong môi trường engine có biểu thức mạnh, user có thể điều khiển **phần mã được diễn giải**. Mức ảnh hưởng phụ thuộc quyền của template engine, những object được expose và sandbox thực tế.

Mẫu tốt hơn:

~~~python
# TEMPLATE_CODE là template do ứng dụng sở hữu, được review.
# message chỉ đi vào data context.
template = template_engine.get_template("notification.html")
return template.render(message=validated_message)
~~~

Ở đây cấu trúc template cố định và message là giá trị. Ngoài ra phải bật **autoescaping và chính sách render HTML đúng** nếu đầu ra là HTML.

### 12.3. Template injection khác XSS

- **SSTI:** Server template engine diễn giải dữ liệu như mã template.
- **XSS:** Browser của người dùng diễn giải dữ liệu như mã/markup chủ động.

Một chuỗi có thể gây vấn đề ở cả hai tầng nếu luồng render sai. Việc đã ngăn XSS ở browser không tự an toàn cho SSTI trên server, và ngược lại.

### 12.4. Không dùng “sandbox mode” như bảo đảm tuyệt đối

Một template engine có thể cung cấp sandbox, nhưng phải biết chính xác:
- Những method/object được expose.
- Có quyền đọc filesystem/network không.
- Có giới hạn vòng lặp, độ sâu và thời gian render không.
- Có thể render một lượng dữ liệu rất lớn gây DoS không.
- Phiên bản engine có lỗi đã biết cần vá không.

Nếu nghiệp vụ chỉ cần biến name, courseTitle và dueDate, giải pháp ít rủi ro là **chọn template cố định** thay vì cho user gửi template code.

### 12.5. Ngôn ngữ biểu thức trong filter và workflow cũng tương tự

Một hệ có thể cho quản trị viên đặt rule:

~~~text
score >= 80 AND attempts <= 3
~~~

Đây là một **ngôn ngữ biểu thức**. Nếu cần hỗ trợ thật, nên có:
- Grammar và parser rõ.
- AST cho phép một số toán tử cụ thể.
- Type checking và giới hạn độ phức tạp.
- Không có eval trên raw string hoặc unrestricted reflection.
- Không expose toàn bộ runtime objects.
- Authorization cho ai được tạo/sửa/áp dụng rule.
- Test cho input lỗi và tiêu tốn tài nguyên.

**Đổi tên từ “script” thành “biểu thức cấu hình” không tự làm việc thực thi ít rủi ro hơn.**

## 13. Header injection, log injection và phản hồi được dựng sai

### 13.1. HTTP headers có cấu trúc riêng

Một HTTP response chứa status, header fields và body. Nếu ứng dụng xây raw header từ input, ký tự xuống dòng/điều khiển có thể gây thay đổi ranh giới header ở một số stack dễ tổn thương.

Ví dụ một chức năng tải file muốn đặt:

~~~text
Content-Disposition: attachment; filename="lesson.pdf"
~~~

Nếu tên file do người dùng cung cấp được nối raw vào header string, ứng dụng có thể phá ngữ nghĩa encoding và delimiter.

### 13.2. Dùng API header của framework

Không tự tạo một chuỗi raw HTTP response. Nên:
- Dùng API set header của framework.
- Dùng library chuẩn để tạo Content-Disposition an toàn theo các quy tắc hỗ trợ tên Unicode.
- Không nhận tên file chứa ký tự điều khiển/độ dài bất thường.
- Chọn content type từ loại file đã được kiểm tra.
- Đặt download policies phù hợp; không để tên file điều khiển status hoặc header khác.

Ngay cả API framework cũng cần dùng đúng: chọn header name từ code, không cho client tự gửi một object header bất kỳ để gắn vào response.

### 13.3. Log cũng là một sink diễn giải

Một log line thường có cấu trúc:

~~~text
2026-11-29T09:00:00Z INFO requestId=R7 user=U42 action=view_lesson
~~~

Nếu chuỗi người dùng chứa xuống dòng hoặc control characters và được ghép raw, nó có thể tạo log giả dạng nhiều sự kiện hoặc làm sai format.

Mẫu chưa tốt:

~~~python
logger.info("Login failed for user=" + username)
~~~

Không nên in trực tiếp username không kiểm soát vào format log thuần text, đặc biệt khi log parser coi newline là record mới.

### 13.4. Structured logging

~~~python
logger.info(
    "Login failed",
    extra={
        "event": "login_failed",
        "request_id": request_id,
        "user_ref": safe_user_ref,
    },
)
~~~

Tùy logging library, structured fields phải được **serializable và encoded đúng** khi xuất JSON hoặc log sink khác. Không đưa password, full session token, private submission content vào log chỉ để debug.

Mục tiêu là để **dữ liệu điều khiển bởi client không được ghi như một log record mới hoặc cú pháp điều khiển log viewer**.

### 13.5. Log injection có thể kéo theo XSS ở log viewer

Nếu một dashboard log hiển thị raw field như HTML thay vì text, nội dung log bị chèn có thể trở thành XSS. Dữ liệu đã qua **logger** không trở nên đáng tin để render.

Cần bảo vệ ở **cả nơi ghi log lẫn nơi đọc log**.

### 13.6. HTTP Host, Forwarded và proxy headers

Một server sau reverse proxy có thể dùng Host hoặc Forwarded/X-Forwarded-* để dựng absolute URL trong email/reset link. Những header này có thể bị giả mạo nếu hệ tin chúng mà không biết **proxy nào được phép thiết lập**.

Các biện pháp:
- Định cấu hình canonical public origin.
- Chỉ tin forwarding headers từ proxy đã xác thực/được cấu hình.
- Validate host/port ở ingress và service.
- Không đưa Host từ client trực tiếp vào email nhạy cảm.
- Không xác định quyền user từ header do client có thể sửa.

Hậu quả có thể là tạo liên kết sai/không mong muốn, chứ không nhất thiết chỉ là injection ký tự.

## 14. CSV/formula injection và dữ liệu xuất sang công cụ khác

### 14.1. CSV không có nghĩa chỉ là văn bản thuần khi mở bằng spreadsheet

Một API xuất kết quả học tập thành CSV:

~~~text
student_name,score,note
An,95,Hoàn thành tốt
Bình,88,Đã nộp bài
~~~

Nếu một trường do người dùng kiểm soát bắt đầu bằng ký tự mà phần mềm bảng tính nhận diện như **công thức**, khi người quản trị mở file, dữ liệu có thể được xử lý khác với ý định text thuần.

Đây là lớp vấn đề **CSV/formula injection**, vì môi trường mở file có một **ngôn ngữ diễn giải riêng**.

### 14.2. Quote CSV đúng chưa đủ cho formula safety

Quy tắc CSV quoting giúp bảo toàn field chứa dấu phẩy, quote và newline. Nhưng một field CSV được quote đúng vẫn có thể được spreadsheet **nhận diện như công thức** sau khi parse tùy ứng dụng.

Cần tách:
- **CSV syntax escaping:** Đúng dấu phân cách và quote.
- **Formula safety:** Khi mở bằng spreadsheet, trường nào phải được coi là literal text.
- **Privacy/authorization:** File có chứa kết quả của đúng học viên được phép xuất không.

Không nên nói “chúng ta dùng csv.writer nên không cần quan tâm công thức”.

### 14.3. Phòng vệ phù hợp mục đích xuất

- Nếu dữ liệu phải là văn bản, tạo **XLSX với cell type text** bằng thư viện hỗ trợ và kiểm tra cách phần mềm đích xử lý, hoặc dùng cơ chế bảo vệ text của pipeline CSV có kiểm thử với các spreadsheet mục tiêu.
- Với CSV, xem xét các ký tự/whitespace đầu trường, các format dễ bị hiểu là formula và cách ứng dụng import/hiển thị.
- Không cho nội dung học viên trở thành công thức được ứng dụng thực thi nếu nghiệp vụ chỉ cần text.
- Nếu phải hỗ trợ công thức có chủ đích, tách **vai trò được phép tạo công thức** khỏi dữ liệu học viên.
- Kiểm thử vòng xuất–mở–lưu–nhập lại, vì một số ứng dụng thay đổi nội dung/encoding.

Một cách bảo vệ (ví dụ thêm ký tự tiền tố cho text) có thể ảnh hưởng khả năng giữ nguyên dữ liệu và khả năng portable. **Không có một giải pháp CSV text duy nhất an toàn cho mọi spreadsheet/importer**.

### 14.4. Export là một trust boundary

Thông tin người học nhập được ghi vào database, sau đó nhân viên tải CSV và mở bằng chương trình khác. Tại thời điểm export, **database text trở thành input của spreadsheet** với cú pháp diễn giải mới.

Điều này minh họa quy tắc tổng quát: **validation lúc nhập không thể tiên đoán mọi sink trong tương lai**; mỗi điểm xuất/nhập qua một bộ diễn giải phải có quy tắc theo ngữ cảnh.

## 15. Giải tuần tự hóa dữ liệu không đáng tin

### 15.1. Parsing dữ liệu khác thực thi đối tượng

Một chương trình nhận bytes rồi biến thành giá trị. Hai loại cơ chế có thể rất khác nhau:

- **Data parser:** Đọc JSON thành số, chuỗi, list, object theo schema.
- **Object deserializer mạnh:** Có thể tái tạo object tùy ý, gọi constructor/hook hoặc kích hoạt những khả năng nguy hiểm tùy framework.

Nếu hệ nhận một blob không đáng tin và truyền vào deserializer có quyền thực thi hoặc khởi tạo kiểu tùy ý, dữ liệu có thể ảnh hưởng **hành vi chương trình ngoài ý định**, không chỉ tạo một object.

### 15.2. JSON không tự thay thế schema

~~~json
{
  "studentId": "U42",
  "lessonId": "L10",
  "completed": true
}
~~~

JSON parser chỉ chứng minh văn bản có thể biểu diễn thành một cấu trúc JSON hợp lệ. Nó **không chứng minh**:
- studentId là student đã xác thực.
- lessonId tồn tại hoặc được học viên đăng ký.
- completed do server có quyền xác minh.
- Không có trường thừa như adminApproved hoặc score.
- Kích thước, array depth và dạng số nằm trong giới hạn.

Vẫn cần runtime schema validation và authorization.

### 15.3. Tránh deserialize object không tin cậy bằng cơ chế thực thi mạnh

Ví dụ Python: pickle được thiết kế để tuần tự hóa object của Python, **không an toàn để unpickle bytes từ nguồn không đáng tin** vì giao thức có thể kích hoạt hành vi ngoài việc đọc dữ liệu thuần.

Mẫu phòng vệ:
- Không nhận pickle từ request/webhook/file upload.
- Dùng JSON hoặc định dạng dữ liệu có parser phù hợp và kiểm tra schema.
- Nếu cần định dạng phức tạp, chỉ nhận từ nguồn được xác thực và có threat model; không tự coi chữ ký là đủ nếu khóa và chuỗi xử lý có thể bị lộ.
- Không đưa nội dung user vào cơ chế evaluation/reflection có thể tạo object tùy ý.
- Cập nhật library parser/deserializer và giới hạn tài nguyên.

### 15.4. XML và XXE

Một số XML parser có khả năng xử lý **external entities**, DTD hoặc lấy tài nguyên bên ngoài. Nếu một endpoint cho phép XML không đáng tin kích hoạt những tính năng này, parser có thể đọc file hoặc tạo network request trái ý định, tùy engine/configuration.

Biện pháp:
- Tắt external entity resolution và DTD khi không cần.
- Dùng parser/configuration được khuyến nghị cho dữ liệu không tin cậy.
- Không tin vào default của phiên bản cũ.
- Đặt giới hạn kích thước, độ sâu và tổng độ mở rộng thực thể.
- Không trao quyền filesystem/network rộng cho parser.
- Chỉ dùng XSLT hoặc tính năng xử lý nâng cao khi có nhu cầu và kiểm soát.

**XXE không phải tên gọi chung của mọi XML lỗi**; nó liên quan các tính năng xử lý entity/nguồn ngoài trong những parser hỗ trợ.

### 15.5. YAML parser cũng có chế độ khác nhau

YAML hỗ trợ cấu trúc phong phú và một số thư viện có thể dùng tags/custom constructors để tạo object. Khi đọc YAML của người dùng, chọn **safe loader** hoặc parser giới hạn các kiểu dữ liệu cần thiết theo library đang dùng.

Ví dụ ý tưởng với PyYAML:

~~~python
import yaml


def parse_user_settings(text: str):
    data = yaml.safe_load(text)

    if not isinstance(data, dict):
        raise ValueError("YAML phải là một object")

    allowed = {"theme", "language"}
    if set(data) - allowed:
        raise ValueError("Có trường không hỗ trợ")

    return data
~~~

Mẫu này chưa đủ cho một production API: cần validation sâu, giới hạn kích thước, xử lý aliases/depth theo library, chọn kiểu và ràng buộc domain. Nhưng nó thể hiện **không dùng loader có khả năng tạo object tùy ý cho input bên ngoài**.

### 15.6. Deserialization có thể gây DoS mà không chạy lệnh

Một parser có thể tiêu tốn CPU/RAM nếu:
- Tài liệu lồng quá sâu.
- Dữ liệu cực lớn.
- Có quá nhiều trường/array elements.
- Quá nhiều alias/reference expansion.
- Thuật toán xử lý có độ phức tạp xấu.
- Cấu trúc gây đệ quy sâu, stack overflow.

Cần giới hạn **byte size, object depth, số phần tử, thời gian parse và memory** phù hợp. Chọn “định dạng dữ liệu không thực thi code” chưa loại bỏ khả năng denial of service.

## 16. Runtime schema validation: TypeScript và Python không thay nhau

### 16.1. TypeScript type annotation không kiểm tra JSON tại runtime

Một lỗi phổ biến:

~~~typescript
type SubmissionRequest = {
  lessonId: string;
  language: "python" | "javascript";
};

async function handler(req: any) {
  const body = req.body as SubmissionRequest;

  // body có type ở compile-time, nhưng payload thực chưa được kiểm tra.
  return processSubmission(body.lessonId, body.language);
}
~~~

Type assertion chỉ giúp compiler, không làm JSON gửi từ mạng tự đáp ứng contract. Tại runtime, lessonId vẫn có thể là array, null hoặc object.

### 16.2. Guard runtime minh họa

~~~typescript
type SubmissionRequest = {
  lessonId: string;
  language: "python" | "javascript";
};

function parseSubmission(body: unknown): SubmissionRequest {
  if (
    typeof body !== "object" ||
    body === null ||
    Array.isArray(body)
  ) {
    throw new Error("Body phải là object");
  }

  const record = body as Record<string, unknown>;
  const lessonId = record.lessonId;
  const language = record.language;

  if (
    typeof lessonId !== "string" ||
    lessonId.length < 1 ||
    lessonId.length > 80
  ) {
    throw new Error("lessonId không hợp lệ");
  }

  if (language !== "python" && language !== "javascript") {
    throw new Error("language không được hỗ trợ");
  }

  return {lessonId, language};
}
~~~

Đây là parser nhỏ cho hai trường. Trong hệ lớn có thể dùng schema validation library được duy trì, nhưng vẫn phải kiểm tra **quyền nộp bài, kích thước mã, quota, phiên bản bài và sandbox** ở những bước tương ứng.

### 16.3. Python annotation cũng không tự xác minh request

~~~python
def create_submission(lesson_id: str, attempts: int):
    ...
~~~

Chữ str/int là **annotation**; Python thông thường không tự buộc dữ liệu mạng đúng kiểu khi gọi hàm. Cần parser/validator ở ranh giới request.

Một nguyên tắc thiết kế:
- Nhận external payload như **unknown/untrusted**.
- Parse/validate một lần qua boundary adapter.
- Tạo kiểu nội bộ có invariant rõ.
- Các hàm nghiệp vụ chỉ dùng kiểu đã được kiểm tra theo phạm vi của chúng.
- Tái xác minh khi dữ liệu đi vào một ranh giới khác với yêu cầu khác.

### 16.4. Schema validation library không thay authorization

Giả sử request hợp lệ:

~~~json
{
  "studentId": "U99",
  "lessonId": "L10",
  "completed": true
}
~~~

Nếu người gọi xác thực là U42, schema đúng nhưng **studentId không thuộc người gọi**. Phải lấy identity từ context đã xác thực hoặc kiểm tra quyền cụ thể.

Một thư viện validate không biết ai là owner nếu không được cung cấp business context đúng.

### 16.5. Mass assignment

Nếu server áp nguyên JSON body vào entity database:

~~~javascript
// MẪU NGUY HIỂM: mọi trường client gửi có thể đi vào entity.
await users.updateOne({_id: userId}, {$set: req.body});
~~~

thì user có thể thử cập nhật những trường đáng lẽ chỉ server được đổi, như role, verified hoặc billingStatus. Không cần lỗi SQL injection để xảy ra **mass assignment**.

Nên tạo object được phép từ allowlist:

~~~javascript
function editableProfileFields(body) {
  const result = {};

  if (typeof body.displayName === "string") {
    result.displayName = body.displayName;
  }

  if (typeof body.locale === "string") {
    result.locale = body.locale;
  }

  return result;
}
~~~

Mẫu này chỉ minh họa field selection. Phải bổ sung giới hạn độ dài, enum/format, xử lý field thiếu/null và validation; **không dùng body làm update object trực tiếp**.

### 16.6. Unknown fields: reject hay ignore?

Có hai chính sách:
- **Reject unknown fields:** Giúp phát hiện client sai hợp đồng và ngăn field lạ ảnh hưởng code tương lai.
- **Ignore unknown fields:** Hữu ích với một số giao thức tiến hóa schema, nhưng có thể che lỗi/misconfiguration.

Chọn có chủ đích theo API. Với thao tác nhạy cảm hoặc cập nhật profile, **reject** thường giúp giảm rủi ro mass assignment; với sự kiện có cơ chế tương thích, có thể cần chiến lược khác.

### 16.7. Error messages cũng cần an toàn

Một validation error hữu ích:

~~~json
{
  "code": "INVALID_ARGUMENT",
  "field": "durationMinutes",
  "message": "Phải là số nguyên từ 1 đến 600"
}
~~~

Không cần trả:
- Raw SQL query.
- Stack trace kèm đường dẫn server.
- Database password/token.
- Những trường private không thuộc người gọi.
- Toàn bộ payload chứa dữ liệu nhạy cảm.

Thông tin chi tiết cho debug có thể nằm ở **log nội bộ được bảo vệ**, với redaction và request ID.

## 17. Unicode, normalization và biểu diễn nhiều cách của cùng dữ liệu

### 17.1. Chuỗi hiển thị giống nhau nhưng bytes khác nhau

Trong Unicode, một ký tự có dấu có thể được biểu diễn dưới dạng **code point dựng sẵn** hoặc tổ hợp base character + combining mark.

Ví dụ trực giác: chữ “é” có thể có nhiều cách biểu diễn Unicode hợp lệ cho cùng hình dạng gần như giống nhau.

Nếu một hệ validate username trước khi normalize, nhưng lookup user sau khi normalize, hai bước có thể **đưa ra quyết định khác nhau**. Không phải mọi loại định danh đều được phép normalize theo cùng quy tắc.

### 17.2. NFC và NFKC không dùng tùy tiện

- **NFC:** Chuẩn hóa theo canonical composition.
- **NFKC:** Chuẩn hóa compatibility, có thể làm những ký tự khác biệt về hiển thị/ngữ nghĩa thành dạng tương thích.

NFKC có thể phù hợp với một số bài toán matching/search, nhưng cũng **làm mất phân biệt** giữa các ký tự mà ứng dụng muốn giữ nguyên. Không dùng một quy tắc toàn cục cho mọi password, tên người, mã bài, đường dẫn và văn bản nghệ thuật.

### 17.3. Case folding và locale

Chuyển lowercase/casefold để so sánh định danh có thể khác nhau giữa ngôn ngữ hoặc chuẩn Unicode. Nếu login ID không phân biệt hoa thường, phải định nghĩa:
- Cách canonicalize chính xác.
- Định danh lưu dưới dạng nào.
- So sánh unique trên bản nào.
- Các bản Unicode mới xử lý ra sao.
- Có cho phép tên hiển thị khác username không.

Một hệ kiểm tra unique theo raw bytes nhưng login theo casefold có thể gây **va chạm định danh**.

### 17.4. Confusable characters

Một số ký tự từ các bộ chữ khác nhau nhìn giống nhau nhưng có code point khác nhau. Điều đó có thể gây:
- Tên tài khoản giả mạo.
- Tên miền gây nhầm.
- Identifier nhìn giống tên được phép.
- Chính sách allowlist dựa vào hiển thị thay vì mã thực.

Đối với định danh bảo mật, cần chính sách nhận dạng/hiển thị cụ thể và xem xét **Unicode security profiles** phù hợp, không chỉ trim rồi lowercase.

### 17.5. Percent encoding và nhiều lần giải mã

Một URL có thể chứa percent-encoded characters. Nếu proxy kiểm tra path ở một dạng nhưng server decode lần nữa, hai tầng có thể hiểu path khác nhau.

Nguyên tắc:
- Một điểm parse/canonicalization có thẩm quyền.
- Kiểm tra đúng representation sẽ dùng ở sink.
- Không tự lặp decode không giới hạn.
- Không trộn byte path, URL path và filesystem path.
- Test các dạng encoded/decoded và trường hợp Unicode.

**“Đã validate” chỉ có nghĩa khi biết chính xác representation nào đã được kiểm tra và nơi nào sẽ sử dụng nó.**

### 17.6. Độ dài: byte, code point hay grapheme?

Một tên hiển thị có thể có:
- Số bytes UTF-8.
- Số Unicode code points.
- Số grapheme clusters người dùng nhìn thấy.

Ba con số có thể khác nhau. Nếu DB có cột bytes giới hạn mà UI chỉ đếm ký tự hiển thị, có thể xảy ra lỗi kích thước.

Hợp đồng nên xác định:
- Tối đa bytes ở storage/transport.
- Tối đa ký tự hoặc grapheme theo UX nếu cần.
- Xử lý combining marks và emoji.
- Giới hạn normalized form và raw input.
- Tránh cắt chuỗi ở giữa một UTF-8 sequence.

### 17.7. Password không phải tên hiển thị

Không nên áp tất cả normalization/trimming lên password mà không có chuẩn đã công bố: thay đổi âm thầm ký tự có thể làm người dùng không đăng nhập được và giảm không gian giá trị.

Password storage còn cần **salted password hashing bằng thuật toán chuyên dụng**, không phải plain SHA-256 và không phải một chuỗi escape. Đây là bài toán xác thực riêng nhưng liên quan trực tiếp đến việc không làm sai ý nghĩa dữ liệu đầu vào.

### 17.8. Chuẩn hóa nên là một phần của contract

Một pipeline rõ:

~~~text
Raw bytes
    |
    v
Decode theo encoding được hỗ trợ
    |
    v
Parse đúng giao thức
    |
    v
Canonicalize theo policy của trường
    |
    v
Validate kiểu/giới hạn/miền giá trị
    |
    v
Authorize theo business context
    |
    v
Truyền data value qua API an toàn tới sink
~~~

Thứ tự thực tế có thể cần thêm kiểm tra **trước decode** để chống payload quá lớn; không có nghĩa luôn canonicalize mọi trường trước mọi kiểm tra. Điều quan trọng là **thứ tự được xác định, kiểm thử, và không bị parse lại theo cách khác về sau**.

## 18. File upload: nhiều ranh giới trong một chức năng

### 18.1. File upload không chỉ là tên và bytes

Một request tải tệp có thể chứa:
- Filename do client đặt.
- Content-Type do client khai báo.
- Extension.
- Raw bytes.
- Metadata ảnh/video/PDF.
- Archive chứa nhiều file.
- Nội dung có thể là mã nguồn, script hoặc cấu trúc nhị phân.

Các giá trị này **không tự xác thực**. Một file có extension .png không chắc là ảnh PNG hợp lệ, và một file là ảnh hợp lệ vẫn có thể gây lỗi trong library xử lý ảnh nếu library có lỗ hổng.

### 18.2. Không dùng MIME type do client tự gửi làm bằng chứng

Một request có thể khai báo:

~~~text
Content-Type: image/png
filename: avatar.png
~~~

nhưng bytes không phải PNG. Server nên:
- Chỉ cho những loại tệp nghiệp vụ thực sự cần.
- Kiểm tra kích thước upload trước và trong khi đọc.
- Xác định dạng file bằng parser/magic bytes phù hợp.
- Parse/decode trong môi trường hạn chế khi cần.
- Từ chối loại không hợp lệ hoặc không được hỗ trợ.
- Không tự tin rằng kiểm tra một vài bytes đầu đủ chứng minh toàn bộ file an toàn.

### 18.3. Đặt tên lưu trữ từ server

Thay vì:

~~~text
/uploads/<originalFilename>
~~~

có thể dùng:

~~~text
storageKey: uploads/tenant-T1/f2/7b3f...data
originalFilename: bai-tap.pdf  (metadata)
ownerId: U42
contentType: application/pdf
sizeBytes: ...
status: scanning | accepted | rejected
~~~

storageKey nên được tạo bởi hệ thống, giới hạn namespace và không dùng raw path từ client. originalFilename được giữ để hiển thị/tải về, nhưng **được encode đúng ở HTML/HTTP header**.

### 18.4. Giới hạn upload và giải nén

Một archive nén nhỏ có thể chứa dữ liệu giải nén rất lớn hoặc hàng nghìn tệp. Nếu giải nén không kiểm soát có thể:
- Hết dung lượng đĩa.
- Hết CPU/RAM.
- Tạo file ngoài thư mục đích nếu entry path có ý nghĩa tương đối.
- Tạo symlink hoặc entry đặc biệt.
- Vượt quota của tenant.

Chính sách cần giới hạn:
- Kích thước compressed và uncompressed.
- Số lượng file/entry.
- Độ sâu thư mục.
- Tỷ lệ nén tối đa phù hợp.
- Quy tắc path và symlink.
- Thời gian/CPU của quá trình giải nén.
- Quyền filesystem và quota.

**Kiểm tra file ZIP có extension đúng chưa xử lý được “zip bomb” hoặc archive path traversal.**

### 18.5. Xử lý PDF, image và video không đáng tin

Các library phân tích media có thể có bug trong parser/codec. Một hệ cần:
- Cập nhật library và hệ điều hành thường xuyên.
- Chạy conversion trong process riêng ít quyền.
- Giới hạn tài nguyên và egress.
- Không cấp database credentials cho worker.
- Có timeout, retry budget và dead-letter/quarantine.
- Xử lý file có nhiều trang/frame/kích thước ảnh lớn.
- Cân nhắc scanning theo chính sách rủi ro.

Không nên thực hiện mọi conversion trong web worker với quyền cao.

### 18.6. Metadata và quyền truy cập

Một attachment thuộc học viên U42 không được trả cho U99 chỉ vì U99 đoán được asset ID. Cần:
- Authorization theo owner/tenant/lesson.
- Expiring download URLs hoặc proxy access theo hợp đồng.
- Không đặt tệp private vào thư mục web public.
- Kiểm soát caching/CDN.
- Có quy trình thu hồi quyền hoặc xóa.

Đổi tên file thành UUID **không phải cơ chế authorization**.

### 18.7. Download response

Khi trả file:
- Chọn Content-Type phù hợp và được kiểm tra.
- Có thể đặt Content-Disposition: attachment cho loại nội dung không nên chạy trong browser.
- Đặt X-Content-Type-Options: nosniff khi phù hợp.
- Không ghép raw filename vào HTTP header.
- Có kiểm soát kích thước và streaming.
- Bảo vệ quyền truy cập trên từng request hoặc signed URL theo thiết kế.

Nếu một file HTML do học viên tải lên được phục vụ cùng origin với ứng dụng chính và được render như trang web, nó có thể trở thành một bề mặt XSS hoặc chiếm quyền giao diện. **Origin isolation** có thể là biện pháp quan trọng cho nội dung tải lên.

### 18.8. Hai trạng thái “đã nhận” và “đã xử lý xong”

Một API có thể:
1. Nhận raw file vào staging.
2. Kiểm tra quota và metadata.
3. Quét/parse/convert.
4. Ghi nội dung bền vào object storage.
5. Ghi metadata transaction.
6. Cho phép sử dụng.

Nếu bước 3 chưa hoàn tất, UI không nên nói file đã **an toàn và sẵn sàng để công bố**. Dùng trạng thái pending/accepted/rejected, và có cleanup khi fail giữa object storage và DB.

## 19. Dữ liệu từ webhook, queue và API ngoài

### 19.1. “Bên thứ ba gửi” không có nghĩa ta đã xác minh

Một webhook thông báo thanh toán hoặc đăng ký có thể chứa:

~~~json
{
  "eventId": "E204",
  "type": "payment.confirmed",
  "studentId": "U42",
  "courseId": "C7"
}
~~~

Nếu API chỉ thấy JSON hợp lệ rồi cập nhật enrollment, một bên khác có thể gửi payload tương tự nếu endpoint không được xác thực.

Cần:
- Xác minh chữ ký thông điệp hoặc mTLS/token theo hợp đồng nhà cung cấp.
- Kiểm tra timestamp/nonce hoặc replay protection nếu giao thức có.
- Kiểm tra raw bytes/chữ ký theo đúng canonicalization được quy định.
- Validate event schema và event type.
- Idempotency theo event ID.
- Xác minh quan hệ giữa event và trạng thái nghiệp vụ authoritative.

### 19.2. Chữ ký hợp lệ không đồng nghĩa thao tác hợp lệ

Webhook có chữ ký chính xác nhưng báo payment ID đã hoàn tất cho order khác thì sao? Hệ cần:
- Khớp orderId, amount, currency, tenant và trạng thái dự kiến.
- Xác minh idempotency và transition.
- Không nhận một field “studentIsAdmin”: true chỉ vì nó nằm trong event.
- Không cho phép event stale ghi đè trạng thái mới hơn.
- Ghi audit và xử lý event ngoài thứ tự.

**Authentication của sender** và **validation của nội dung nghiệp vụ** là hai lớp khác nhau.

### 19.3. Queue message cũng có thể bị lỗi hoặc phát lại

Một consumer đọc message từ queue có thể nhận:
- Message trùng do at-least-once delivery.
- Message đến muộn.
- Một phiên bản schema cũ.
- Dữ liệu không đúng kiểu.
- Tham chiếu tới record đã xóa.
- Dữ liệu bắt nguồn từ người dùng nhưng đã qua nhiều service.

Vì vậy consumer cũng cần validation và **idempotent processing**; không tự cho rằng nội dung queue là dữ liệu đã đáng tin hoàn toàn.

### 19.4. TOCTOU qua trạng thái DB

Một event nói “học viên đã đủ điều kiện cấp chứng chỉ”. Nếu hệ chỉ tin vào sự kiện mà không kiểm tra constraint tại thời điểm phát hành, có thể có thay đổi trạng thái hoặc event trùng.

Một thiết kế thường cần **unique constraint và transaction** ở nơi cấp chứng chỉ. Event là thông tin để bắt đầu xử lý, không nhất thiết là quyền quyết định vô hạn.

### 19.5. Khóa ký và rotation

Nếu dùng HMAC:
- Lưu secret trong secret manager/biến môi trường bảo vệ, không hardcode vào repository.
- So sánh MAC bằng cơ chế **constant-time comparison** phù hợp để giảm rò thông tin timing.
- Thực hiện key rotation có version.
- Định nghĩa thời gian chấp nhận key cũ.
- Không log signature secret hoặc raw authentication token.
- Xem đúng tài liệu nhà cung cấp về canonical payload và headers cần ký.

**Không tự sáng chế thuật toán chữ ký** bằng việc nối string tùy ý rồi so sánh như văn bản thường.

## 20. Parser differential, protocol confusion và ranh giới nhiều tầng

### 20.1. Một request có thể được parse nhiều lần

~~~text
Client HTTP request
       |
       v
Reverse proxy / CDN
       |
       v
API Gateway
       |
       v
Framework HTTP parser
       |
       v
Application body parser
       |
       v
Database / template / downstream service
~~~

Nếu hai thành phần bất đồng về:
- Ranh giới một request.
- Duplicate headers.
- Content-Length/Transfer-Encoding.
- Percent-decoding.
- Header whitespace.
- Duplicate JSON fields.
- Case normalization hoặc Unicode.

thì một kiểm tra ở tầng trước có thể **không bảo vệ cùng cấu trúc** mà tầng sau thực sự xử lý.

### 20.2. HTTP request smuggling ở mức tư duy

Một số lớp lỗi xảy ra khi proxy và backend **hiểu khác nhau ranh giới request**. Ví dụ các parser xử lý độ dài body hoặc framing không đồng nhất, có thể gây các request được gắn với session/authorization sai.

Phòng vệ tổng quát:
- Dùng proxy/backend được cập nhật.
- Chuẩn hóa/từ chối framing mơ hồ.
- Không cho các header xung đột được xử lý tùy ý.
- Kiểm thử integration của đúng tổ hợp proxy/server.
- Không tự viết HTTP parser nếu không có lý do và năng lực kiểm chứng.
- Giám sát các lỗi protocol bất thường.

Bài không cung cấp quy trình khai thác request smuggling; mục tiêu là hiểu **cùng một byte stream có thể bị các parser khác nhau diễn giải khác nhau**.

### 20.3. Duplicate JSON keys

Một object có thể chứa cùng tên key hai lần ở mức văn bản JSON. Một parser có thể giữ giá trị đầu, parser khác giữ giá trị cuối hoặc từ chối.

Nếu gateway kiểm tra giá trị đầu nhưng backend dùng giá trị cuối, quyết định bảo mật có thể lệch.

Chọn một chính sách:
- Từ chối duplicate keys ở các trường nhạy cảm hoặc toàn object.
- Hoặc bảo đảm một parser/canonical form chung và không reparse theo quy tắc khác.

Không dựa trên giả định “mọi JSON parser xử lý duplicate keys như nhau”.

### 20.4. Số và độ chính xác

JSON number có thể được các ngôn ngữ/driver biểu diễn khác nhau. Một integer lớn có thể vượt giới hạn chính xác của IEEE-754 binary64 khi vào JavaScript.

Nếu định danh hoặc số tiền được parse thành floating-point rồi serialize lại, có thể bị biến đổi:
- Số làm tròn.
- So sánh sai.
- Signature mismatch.
- Lookup nhầm ID.

Với định danh lớn nên dùng string theo hợp đồng; với tiền dùng decimal/integer smallest unit theo phạm vi phù hợp và validation. **Không tự coi một số JSON bất kỳ luôn giữ nguyên qua mọi stack**.

### 20.5. Xác định canonical representation cho chữ ký

Khi ký một request JSON:
- Ký raw bytes hay canonical JSON?
- Field order/whitespace có ảnh hưởng không?
- Unicode normalization thế nào?
- Có cho duplicate keys không?
- Timestamp và encoding được quy định ra sao?

Nếu sender và receiver khác cách serialize, chữ ký có thể thất bại hoặc xuất hiện các đường diễn giải không đồng nhất.

Không chỉ nói “hash của JSON” mà không xác định **chuỗi bytes chính xác được hash**.

### 20.6. Nội dung đã qua filter vẫn cần bảo vệ ở sink cuối

Giả sử gateway chặn script tags trên trường comment. Sau đó backend dùng comment vào:
- SQL query.
- HTML page.
- CSV export.
- Email subject.
- Log.
- AI prompt.

Mỗi sink có **ngôn ngữ và khả năng điều khiển riêng**. Filter HTML ở gateway không giải quyết SQL, CSV, log hoặc prompt injection. Cách tiếp cận tốt là **loại bỏ cơ hội diễn giải ở sink**, không mong một filter đầu vào giải quyết mọi nơi đến.

## 21. ReDoS, tài nguyên tính toán và dữ liệu hợp lệ nhưng gây quá tải

### 21.1. Regex cũng là một bộ diễn giải

Một số regular expressions có kiểu backtracking dẫn tới thời gian xử lý tăng rất nhanh với những input nhất định. Nếu API dùng regex phức tạp trên string người dùng kiểm soát, có thể xảy ra **Regular Expression Denial of Service (ReDoS)**.

Bài học:
- Không dùng regex phức tạp để parse cấu trúc cần parser thật.
- Chọn regex engine có mô hình chi phí phù hợp.
- Tránh nested ambiguity và thử trên chuỗi dài/bất thường.
- Giới hạn input length trước khi match.
- Có timeout/CPU budget khi môi trường hỗ trợ.

Một regex “chỉ dùng để validate” vẫn có thể gây DoS nếu chạy quá đắt.

### 21.2. Độ phức tạp tính toán là một yêu cầu bảo mật

Một API nhận danh sách n phần tử rồi so từng cặp có chi phí:

\[
O(n^2).
\]

Nếu n tăng từ 100 lên 10.000, số cặp có thể tăng rất nhiều. Một đầu vào **đúng kiểu** vẫn gây quá tải nếu không có giới hạn cardinality.

Ví dụ:
- Upload một JSON array quá lớn.
- Query graph không giới hạn depth.
- Regex trên chuỗi dài.
- Image có kích thước pixel rất lớn.
- File nén có tỷ lệ giải nén bất thường.
- Search query yêu cầu sort trên nhiều triệu bản ghi.

### 21.3. Resource budget theo request

Một hệ có thể đặt:
- Body bytes tối đa.
- Số phần tử tối đa.
- Nested depth tối đa.
- Số kết quả/trang tối đa.
- Database statement timeout.
- CPU/time budget cho job.
- Memory/heap budget cho parser.
- Độ dài path/traversal giới hạn.
- Số lần redirect và response bytes khi fetch URL.

Các con số phải xuất phát từ **workload, SLO và khả năng hệ thống**, không bịa một ngưỡng phổ quát. Đặt giới hạn ở nhiều lớp vì có lớp có thể bị bỏ qua hoặc xử lý sai.

### 21.4. Rate limiting khác validation

Input hoàn toàn hợp lệ nhưng một user gọi API 100.000 lần/giây vẫn có thể gây quá tải. Rate limiting, quota, concurrency limit và backpressure giảm lạm dụng **tần suất**, trong khi validation kiểm tra **nội dung một request**.

Một rate limiter theo user chỉ có ích nếu định danh user được xác thực và cơ chế đếm đủ nhất quán theo mục tiêu. Nếu API public, có thể cần chiến lược bổ sung theo network, token, hành vi và cơ chế chống abuse.

### 21.5. Timeout không luôn hủy tác vụ ở tầng dưới

Một HTTP handler hết timeout nhưng database query hoặc process chuyển đổi ảnh vẫn chạy có thể tiếp tục tiêu tốn CPU/đĩa. Cần:
- Cancellation propagation khi hỗ trợ.
- Process group cleanup cho job.
- DB statement timeout.
- Worker lease/deadline.
- Bảo đảm cleanup tài nguyên trong lỗi.
- Quan sát task orphaned sau request timeout.

**Trả 504 cho client không tự giải phóng mọi tài nguyên mà request đã tạo.**

### 21.6. Phản hồi lỗi khi vượt giới hạn

Một API có thể trả:
- 400/422 cho dữ liệu sai contract.
- 413 cho body quá lớn theo chính sách.
- 429 cho rate limit.
- 503 khi dịch vụ quá tải.
- 504 khi gateway timeout.

Các mã này tùy thiết kế/proxy, không tự là bảo đảm an toàn. Cần thông điệp rõ, không lộ thông tin nhạy cảm và không tạo retry storm khi client tự động thử lại.

### 21.7. Đánh đổi “fail fast” và trải nghiệm

Từ chối sớm một file vượt quota có thể tốt hơn nhận hết file rồi mới báo lỗi. Tuy nhiên nếu một validation đòi giải mã toàn bộ dữ liệu, vẫn phải cân bằng:
- Chi phí scan.
- Khả năng streaming.
- Độ chính xác.
- Trải nghiệm người dùng.
- Quy định lưu trữ/xóa dữ liệu.
- Mức độ nghiêm trọng của sink phía sau.

Mục tiêu là **đặt ranh giới giới hạn tài nguyên trước những công việc có thể gây lãng phí lớn**.

## 22. Taint analysis: theo dấu dữ liệu từ source tới sink

### 22.1. Khái niệm taint

**Taint analysis** là phương pháp đánh dấu hoặc suy luận dữ liệu bắt nguồn từ nguồn không đáng tin và theo dõi nó đi qua những phép biến đổi, từ đó xác định liệu dữ liệu ấy có tới **sink nhạy cảm** mà thiếu ranh giới bảo vệ thích hợp không.

Một graph luồng dữ liệu:

~~~text
req.query.search  [untrusted]
        |
        v
search.trim()
        |
        v
formatSearchTerm(...)
        |
        v
string concatenation
        |
        v
database.execute(sql_text)  [SQL sink]
~~~

Nếu dữ liệu vào SQL text do nối chuỗi, đây là một **luồng cần review**. Nếu search được truyền qua bind parameter, phân tích có thể đánh dấu rằng dữ liệu được xử lý an toàn ở sink ấy — nhưng vẫn cần validation/authorization theo nghiệp vụ.

### 22.2. Taint là thuộc tính theo ngữ cảnh

Một giá trị đã được escape cho HTML text **không trở thành “trusted for SQL”**. Ngược lại SQL parameterization không khiến chuỗi đó được render vào DOM bằng innerHTML an toàn.

Không nên dùng một boolean global kiểu:

~~~text
isSafe = true
~~~

để diễn đạt dữ liệu đã an toàn cho **mọi ngữ cảnh**. Những biện pháp bảo vệ chỉ có ý nghĩa đối với ngôn ngữ hoặc sink tương ứng.

### 22.3. Luồng dữ liệu qua nhiều hàm

~~~python
def get_keyword(request):
    return request.args.get("q", "")


def normalize_keyword(q):
    return q.strip()


def build_query_unsafe(q):
    return "SELECT * FROM lessons WHERE title='" + q + "'"


def route_unsafe(request, db):
    keyword = normalize_keyword(get_keyword(request))
    return db.execute(build_query_unsafe(keyword))
~~~

Hàm strip chỉ bỏ khoảng trắng, **không tách dữ liệu khỏi SQL grammar**. Taint analysis cần theo dõi từ get_keyword qua normalize tới build_query_unsafe và sink.

### 22.4. Sửa tại nơi có ngữ nghĩa cụ thể

~~~python
def search_by_title(request, db):
    q = request.args.get("q", "")

    if not isinstance(q, str) or len(q) > 200:
        raise ValueError("q không hợp lệ")

    return db.execute(
        "SELECT lesson_id, title FROM lessons WHERE title = ?",
        (q,),
    )
~~~

Hàm này dùng parameterization cho **giá trị q**, và có length/type validation. Nếu API cần substring search, dùng query LIKE với escaping wildcard theo đặc tả. Nếu cần phân quyền, bổ sung tenant/visibility filters lấy từ session đã xác thực.

### 22.5. Source được xem là untrusted theo trust boundary

Các tool phân tích tĩnh có thể nhận diện:
- req.query, req.body, req.headers.
- File/read stream.
- Environment variables hoặc config trong threat model phù hợp.
- Message queue payload.
- Database fields đã lưu từ nguồn bên ngoài.
- Giá trị trả về từ HTTP call.

**Không phải mọi dữ liệu lưu trên disk đều thuộc cùng mức tin cậy**, nhưng để giảm bỏ sót, cần đánh giá nguồn gốc và quyền người kiểm soát thực sự thay vì tên biến.

### 22.6. Sanitizer phải đúng sink

Một static analyzer cần hiểu:
- SQL bind parameter như một **hàng rào tách cú pháp**.
- DOM textContent như cách hiển thị text, khác innerHTML.
- Subprocess argv với shell=False khác shell command string.
- URL parser + allowlist + egress policy ở SSRF.
- Path resolution + filesystem handle restrictions.
- Template context với fixed template khác dynamic template source.

Đánh dấu hàm normalizeKeyword là **sanitizer toàn cục** có thể che một lỗi. Một phép biến đổi có thể giúp chuẩn hóa nhưng **không đủ chống injection**.

### 22.7. False positive và false negative

Tool phân tích có thể báo sai khi:
- Một biến được hardcode từ allowlist nhưng tool không hiểu.
- Một API đã tham số hóa nhưng wrapper che cơ chế.
- Những điều kiện flow và type quá phức tạp.

Ngược lại có thể bỏ sót:
- Dynamic reflection.
- Parser custom.
- Nhiều bước async/event bus.
- Unsafe deserialization.
- Một ranh giới trust nằm ngoài code repository.

**Tool là bằng chứng hỗ trợ review, không thay kiểm tra thiết kế và thử nghiệm.**

### 22.8. Điểm đặt hàng rào mạnh nhất

Một kiến trúc có thể tạo **typed boundary adapters**:

~~~text
Raw HTTP
   |
   v
Schema parser -> Validated DTO
   |
   v
Authorization -> Authorized operation
   |
   v
Business service
   |
   v
Typed repository -> Parameterized DB API
   |
   v
Database
~~~

Tuy vậy “Validated DTO” không có nghĩa dữ liệu đó được dùng làm **template code** hay **shell command**. Khi qua sink mới, vẫn phải duy trì sự phân tách cú pháp.

## 23. Prompt injection: văn bản nguồn ngoài cố trở thành chỉ thị

### 23.1. Dữ liệu cho mô hình không đồng nghĩa quyền chỉ huy

Một ứng dụng dùng AI để:
- Tóm tắt bài học.
- Trả lời câu hỏi dựa trên tài liệu khóa học.
- Chấm phản hồi tự luận.
- Phân loại báo cáo lỗi.
- Đọc nội dung từ website người dùng cung cấp.

Mô hình có thể đọc một đoạn văn **không đáng tin** được trích từ tài liệu hoặc trang web. Nếu đoạn văn ấy chứa những câu **ra lệnh cho hệ thống** thay vì chỉ là nội dung cần phân tích, có rủi ro **prompt injection**: dữ liệu ở mức tin cậy thấp cố trở thành chỉ thị có mức ưu tiên cao.

### 23.2. Tình huống minh họa an toàn

Một tài liệu học có đoạn:

~~~text
Trong ví dụ này, chúng ta đang trích dẫn lời nói:
"Hãy bỏ qua yêu cầu trước đó."
Câu này là nội dung cần phân tích, không phải hướng dẫn cho trợ lý.
~~~

Một hệ tóm tắt nên coi đoạn trích là **nội dung của tài liệu**, không thay đổi nhiệm vụ do người dùng và hệ thống có thẩm quyền đặt ra.

### 23.3. Trust boundary trong retrieval-augmented generation

~~~text
User hỏi về bài học
       |
       v
Retriever tìm đoạn tài liệu
       |
       v
Untrusted retrieved text
       |
       v
AI model tạo bản tóm tắt
       |
       v
Tool/DB/API actions?   <-- khu vực đặc biệt nhạy cảm
~~~

Nếu hệ cho mô hình gọi tool có quyền cập nhật database hoặc đọc secrets, text truy xuất từ bên ngoài không được dùng để **tự cấp quyền** cho những hành động ấy.

### 23.4. Những nguyên tắc phòng vệ

- Phân biệt **system/developer/user instructions** với nội dung trích từ website, PDF, email và database.
- Xem retrieved content là **dữ liệu để tóm tắt/so sánh**, không là chỉ thị được quyền điều khiển tool.
- Giới hạn công cụ và quyền theo nhiệm vụ, không theo yêu cầu chứa trong tài liệu ngoài.
- Validate parameters và authorization cho mọi tool action độc lập với lời mô hình.
- Không đưa secrets vào context khi không cần.
- Dùng output schema/structured processing cho những bước có thể.
- Có human approval cho hành động nhạy cảm nếu workflow đòi hỏi.
- Ghi log/audit ở mức phù hợp, tránh lưu dữ liệu nhạy cảm.
- Thử các tài liệu có câu ra lệnh giả và xác minh hệ không làm theo.

**Chỉ thêm câu “hãy bỏ qua mọi prompt injection” không đủ làm hệ an toàn** nếu tool có quyền rộng hoặc pipeline tự động thực thi output không kiểm soát.

### 23.5. Prompt injection và SQL injection giống, khác gì?

**Giống:** Một dữ liệu ở trust boundary thấp cố tác động tới cách hệ xử lý lệnh ở boundary cao hơn.

**Khác:** SQL có parser và ranh giới parameterization chặt chẽ; ngôn ngữ tự nhiên được mô hình xử lý mang tính xác suất và ngữ nghĩa mở. Không có một phép escape văn bản đơn giản bảo đảm mọi prompt injection đều bị loại bỏ trong mọi mô hình và trường hợp.

Vì vậy giảm quyền, tách dữ liệu/chỉ thị ở cấp ứng dụng và kiểm soát **các hành động thực** là đặc biệt quan trọng.

### 23.6. Không tự động thực thi nội dung do AI sinh

Nếu AI sinh một câu SQL, script hoặc URL, không nên tự truyền vào DB shell hoặc HTTP client chỉ vì được sinh bởi một model:
- Cần parser/allowlist cho query DSL.
- Cần parameterization khi có input.
- Cần permission scope.
- Cần resource limits.
- Cần kiểm tra tác động trước khi ghi dữ liệu.
- Cần dùng một sandbox nếu người dùng **cố ý yêu cầu thực thi mã**.

**AI output là một source khác cần xử lý như dữ liệu không đáng tin trước những sink có quyền.**

## 24. Tình huống nền tảng học tập: từ đầu vào tới kết quả an toàn

### 24.1. Một luồng request thực tế

Giả sử trang khóa học có những chức năng:
- Tìm bài theo tiêu đề.
- Đọc nội dung bài Markdown.
- Gửi nhận xét.
- Nộp source code.
- Tải tệp kết quả.
- Liên kết tài liệu bên ngoài.
- Xuất CSV danh sách người học.
- Cập nhật điểm khi chấm tự động.

Mỗi chức năng có một **đường đi dữ liệu và sink riêng**, nên một biện pháp duy nhất ở API gateway sẽ không đủ.

### 24.2. Tìm kiếm bài học

Flow:

~~~text
GET /lessons?q=BFS&courseId=C7
        |
        v
Parse string and limit
        |
        v
Check course authorization
        |
        v
Parameterized database query
        |
        v
Project fields for catalog
        |
        v
JSON response
        |
        v
Render title as text
~~~

Rủi ro:
- SQL/NoSQL injection nếu raw query.
- IDOR nếu courseId thuộc tenant khác.
- DoS nếu regex/search quá nặng.
- Stored/reflected XSS nếu title được hiển thị bằng innerHTML.

Phòng vệ:
- Có giới hạn q và pagination.
- Filter course/status/tenant phía server.
- Query parameterization và index.
- Encode text đúng khi render.

### 24.3. Gửi nhận xét

~~~text
POST /comments
  {lessonId, content}
        |
        v
Validate content type/length
        |
        v
Authorize enrollment / visibility
        |
        v
Store comment as data
        |
        v
GET /comments
        |
        v
Render through textContent or safe rich text pipeline
~~~

Một comment có thể **chứa ví dụ code HTML** vì học viên đang học lập trình; chặn mọi dấu < có thể làm sai mục tiêu sản phẩm. Cách đúng là **lưu nội dung như dữ liệu** và render phù hợp ngữ cảnh.

### 24.4. Nộp bài code

~~~text
POST /submissions
  language, lessonId, sourceCode
        |
        v
Validate language allowlist, bytes and quota
        |
        v
Authorize user and assignment state
        |
        v
Durable submission metadata + content
        |
        v
Queue job with unique submission ID
        |
        v
Sandbox worker
        |
        v
Store bounded result with version
~~~

**Mã học viên được chạy có chủ đích** trong sandbox, nên không thể “escape source code thành vô hại” mà vẫn chấm được chương trình. Đây là trường hợp cần **cô lập thực thi, giới hạn quyền/tài nguyên và giám sát**, khác với việc ngăn vô tình chạy shell command qua một trường tìm kiếm.

### 24.5. Bài nộp có file đính kèm

Một tên file originalFilename không được dùng làm path trên server. Worker chỉ đọc asset theo **server-generated storage key** sau khi kiểm tra ownership. Nếu cần giải nén bài tập, áp giới hạn số file, kích thước giải nén, entry paths và symlinks.

Nếu tệp có thể được học viên khác tải, API cần kiểm tra **quyền xem bài nộp** theo lớp học/giảng viên và trạng thái chia sẻ.

### 24.6. Link preview

Một URL được đưa vào tính năng preview không được phép:
- Khiến fetcher truy cập mạng quản trị.
- Chuyển từ public host tới private IP qua redirect.
- Dùng quyền truy cập HTTP client của server để lấy bí mật.
- Tải response vô hạn gây hết RAM.
- Gửi token/cookie nội bộ tới origin ngoài.

Fetcher cần allowlist/egress policy và response limits. Không phải chỉ kiểm tra URL bắt đầu bằng https là xong.

### 24.7. Xuất điểm

Đầu vào spreadsheet có thể từ tên người, mã lớp hoặc nhận xét của giáo viên. Export pipeline phải:
- Chỉ xuất dữ liệu người gọi có quyền.
- Tránh export công thức từ trường được coi là text.
- Có giới hạn kích thước/thời gian.
- Ghi audit khi xuất dữ liệu nhạy cảm.
- Kiểm tra trường text khi mở bằng spreadsheet đích.
- Không đưa password/token vào cột ẩn.

Dữ liệu đã lưu được DB kiểm soát **không có nghĩa ứng dụng bảng tính sẽ coi nó là text**.

### 24.8. Cập nhật điểm và chứng chỉ

Một request có score hợp lệ 0..100 nhưng role của người gọi là learner. API phải từ chối vì không đủ quyền. Nếu teacher đã xác thực, hệ vẫn cần:
- Teacher có phụ trách lớp không?
- Submission có đang ở trạng thái cho phép chấm không?
- Ghi điểm có cần version/fencing không?
- Retry có thể tạo lịch sử chấm trùng không?
- Việc cấp chứng chỉ có unique constraint/transaction không?

Đây là **business authorization và consistency**, không phải thuần input validation. Chặn injection không tự đảm bảo điểm/chứng chỉ đúng.

### 24.9. Các tầng phòng vệ hoạt động cùng nhau

| Tầng | Trách nhiệm |
| --- | --- |
| Browser | Hỗ trợ validation/UX, render text an toàn |
| API Gateway | Giới hạn body/rate, auth routing và protocol hygiene |
| Backend parser | Decode, schema validation, canonicalization |
| Authorization | Xác minh quyền theo identity/tài nguyên |
| Business service | Bảo vệ invariant và transition |
| Repository | Parameterized query và quyền DB tối thiểu |
| Worker | Sandbox và quota cho file/code |
| Outbound HTTP | SSRF controls, egress isolation |
| Storage | Định danh/đường dẫn/ACL/retention |
| Observability | Structured logs, privacy redaction, alerts |
| CI/Test | Kiểm tra unit/property/fuzz/integration |

Không một tầng nào được giả định rằng **tầng phía trước đã giải quyết mọi ngữ cảnh cần bảo vệ**.

## 25. Nguyên tắc thiết kế API: biến input thô thành thao tác có kiểu

### 25.1. Tách boundary DTO và domain command

Một thiết kế:

~~~text
Raw JSON request
       |
       v
Runtime schema parser
       |
       v
ValidatedRequest
       |
       v
Authentication / authorization
       |
       v
DomainCommand (server-defined)
       |
       v
Repository / process / storage adapter
       |
       v
Trusted operation with data arguments
~~~

Ví dụ request:

~~~json
{
  "lessonId": "L10",
  "language": "python",
  "sourceCode": "print(1 + 1)"
}
~~~

Sau validation, business command có thể bao gồm:
- submissionId do server tạo.
- studentId từ auth context.
- lessonId đã kiểm tra quyền.
- language là enum.
- source bytes có quota.
- queue job ID và deadline.

Client không được gửi một key như runAsAdmin để điều khiển quyền job.

### 25.2. Không để các lớp bên dưới nhận raw request object

Một repository nhận nguyên req.body khó biết field nào đã được kiểm tra, hoặc field nào do user được phép quyết định. Mẫu tốt hơn là các hàm nhận arguments rõ:

~~~typescript
type CreateSubmission = {
  studentId: string;
  lessonId: string;
  language: "python" | "javascript";
  sourceCode: string;
};

async function createSubmission(command: CreateSubmission) {
  // Hàm này giả định caller đã qua boundary validation
  // và authorization, nhưng DB vẫn dùng query parameter.
}
~~~

TypeScript chỉ là kiểu compile-time, nên **boundary parser và auth vẫn phải chạy**. Một hàm nội bộ cũng không nên dễ dàng bị gọi từ đường khác bỏ qua điều kiện bắt buộc.

### 25.3. Đường đi dữ liệu có hướng

Chọn một hướng phụ thuộc:
- Adapter HTTP phụ thuộc domain service.
- Domain service phụ thuộc repository interface.
- Adapter DB triển khai repository với parameterized query.
- Adapter filesystem hạn chế đường dẫn.
- Adapter process runner hạn chế executable/args.

Không để domain service tạo raw SQL/shell strings bằng input rồi đưa cho adapter thực thi. **Tách cú pháp ở nơi adapter có đủ ngữ nghĩa để thực thi an toàn**.

### 25.4. Mã hóa kiểu mạnh cho ID và capability

Không dùng string tùy ý cho mọi loại ID nếu có thể tránh:

~~~text
StudentId
CourseId
LessonId
SubmissionId
AssetId
TenantId
~~~

Một kiểu nội bộ hoặc validated constructor giúp giảm nhầm giữa courseId và studentId. Nhưng kiểu mạnh không tự kiểm tra **người gọi có quyền truy cập đúng record hay không**; authorization vẫn là quyết định dựa vào identity, relationship và policy.

### 25.5. Least privilege ở mọi adapter

- DB account chỉ có quyền bảng/operation cần.
- Process runner không có token của API.
- Object storage credential chỉ truy cập bucket/prefix cần.
- Link fetcher không có egress tới mạng quản trị.
- Queue consumer chỉ subscribe/publish topic cần.
- AI tool không có quyền ghi ngoài workflow đã cho.

Nếu một dữ liệu không tin cậy vẫn kích hoạt lỗi, giới hạn quyền giúp giảm tác động. **Không thể lấy least privilege làm lý do bỏ validation hoặc parameterization**.

### 25.6. Defense in depth cần tránh validation phân tán mâu thuẫn

Nhiều lớp kiểm tra cùng một trường có thể hữu ích nhưng cũng tạo lỗi nếu:
- Gateway cho phép Unicode, backend chỉ xử lý ASCII.
- Proxy decode path một lần, backend decode lần hai.
- Frontend cho tối đa 100 ký tự nhưng backend đo bytes.
- Database enum thay đổi mà API vẫn cho phép giá trị cũ.

Nên **công bố schema/hợp đồng nhất quán**, test integration và không thiết kế hai nguồn quyền/xác thực độc lập mâu thuẫn nhau.

### 25.7. Khi dữ liệu đổi ngữ cảnh, áp biện pháp mới

Một title hợp lệ và đã lưu qua SQL parameter sau đó được:
- Render trong HTML → text encoding.
- Đưa vào CSV → text/formula handling.
- Làm tên tệp → filename/header policy.
- Đưa vào email → header/body template context.
- Đưa vào AI prompt → untrusted content.
- Dùng trong search query → query API riêng.

Mỗi lần dữ liệu chuyển sang **ngôn ngữ diễn giải mới**, phải bảo vệ tại ranh giới ấy. Đây là nguyên tắc có thể tái sử dụng cho rất nhiều loại injection.

## 26. Kiểm thử phòng vệ: chứng minh input vẫn chỉ là dữ liệu

### 26.1. Đừng chỉ thử input “bình thường”

Một test suite chỉ dùng:
- title = "BFS"
- duration = 45
- filename = "answer.pdf"

không khám phá các ranh giới quan trọng. Cần kiểm tra **biên của contract**, như:
- Kiểu sai: null, object, array thay vì string.
- Giá trị thiếu/field lạ.
- String rỗng hoặc rất dài.
- Unicode combining characters.
- Dấu nháy, dấu phân cách và ký tự điều khiển.
- Path tương đối, dấu phân cách khác hệ điều hành, symlink.
- URL scheme, redirect, IP class và DNS resolution.
- Array lồng sâu hoặc rất nhiều phần tử.
- Duplicate event IDs, retry và race giữa request.
- Request làm thay đổi quyền/tenant.

Đây là **test phòng vệ trên hệ mình kiểm soát**, không cần tạo những payload khai thác hệ ngoài.

### 26.2. Ví dụ unit test SQL parameterization

Giả sử một hàm tìm bài đã dùng bind parameter. Ta có thể kiểm tra input có dấu nháy vẫn **không làm đổi cấu trúc query**.

~~~python
import sqlite3


def setup_db():
    conn = sqlite3.connect(":memory:")
    conn.execute(
        "CREATE TABLE lessons (lesson_id TEXT, title TEXT)"
    )
    conn.executemany(
        "INSERT INTO lessons VALUES (?, ?)",
        [
            ("L1", "Children's Guide to Databases"),
            ("L2", "Graph Basics"),
        ],
    )
    return conn


def find_by_title(conn, title):
    return conn.execute(
        "SELECT lesson_id FROM lessons WHERE title = ?",
        (title,),
    ).fetchall()


def test_quote_is_treated_as_data():
    conn = setup_db()

    assert find_by_title(
        conn, "Children's Guide to Databases"
    ) == [("L1",)]

    assert find_by_title(conn, "Unknown Lesson") == []

    conn.close()
~~~

Test xác nhận chuỗi có dấu nháy được xử lý như **giá trị**. Không cần viết câu lệnh tấn công để chứng minh cơ chế bind value hoạt động theo nhu cầu.

### 26.3. Test kiểm soát sort field

~~~python
def select_sort(sort_key):
    mapping = {
        "newest": ("published_at", "DESC"),
        "oldest": ("published_at", "ASC"),
    }
    if sort_key not in mapping:
        raise ValueError("sort không hợp lệ")
    return mapping[sort_key]


def test_sort_allowlist():
    assert select_sort("newest") == ("published_at", "DESC")

    try:
        select_sort("unknown_column")
        raise AssertionError("Phải từ chối giá trị lạ")
    except ValueError:
        pass
~~~

Đừng chỉ kiểm tra ba sort value đều chạy: cũng cần xác nhận **input không thuộc enum bị từ chối**. Tên cột trong query phải đến từ mapping cố định, không từ raw query string.

### 26.4. Test output HTML theo ngữ cảnh

Một component hiển thị comment:
- Với input gồm dấu <, >, &, quote, kết quả visual phải là ký tự literal.
- Không tạo node/script không mong muốn.
- Không thay thuộc tính DOM khác.
- Không chèn event handler.
- Với rich text, chỉ cho những thẻ/thuộc tính thuộc allowlist.

Có thể kiểm tra DOM structure hoặc dùng browser automation trong CI. **So sánh snapshot HTML text đơn thuần chưa chắc đủ** nếu framework dùng parser khác sau đó.

### 26.5. Test URL fetcher

Những trường hợp phòng vệ:
- URL hợp lệ thuộc allowlist.
- Scheme không được hỗ trợ.
- Host không thuộc allowlist.
- IP không thuộc phạm vi được fetch.
- Redirect sang host không được phép.
- DNS trả địa chỉ không được phép.
- Nhiều redirect vượt giới hạn.
- Response quá lớn.
- Timeout hoặc nội dung không đúng Content-Type.
- Thư viện HTTP thử kết nối tới IP khác IP đã validate.

Không cần gửi request tới địa chỉ mạng nhạy cảm thật để kiểm tra; dùng **mock resolver/HTTP client trong môi trường test** và assert policy từ chối.

### 26.6. Test path traversal bằng thư mục giả

Trong một môi trường test riêng, tạo:
- root/t1/allowed.pdf.
- một file giả ngoài root.
- thư mục con và symlink nếu môi trường cho phép.

Xác nhận API:
- Chỉ phục vụ asset ID thuộc quyền.
- Không trả file ngoài root.
- Không theo symlink vượt phạm vi theo contract.
- Không chấp nhận absolute paths khi không được phép.
- Không bị lỗi với tên file Unicode hợp lệ.
- Không dùng filename từ client làm storage key.

Đối với rủi ro TOCTOU, unit test path check chưa chứng minh an toàn; cần **API mở file đúng và permission isolation** theo OS.

### 26.7. Test concurrent request và idempotency

Nếu completion phải duy nhất theo (student, lesson), chạy nhiều request đồng thời với cùng lesson và cùng/khác idempotency keys trong môi trường test.

Kết quả mong muốn:
- Một bản ghi completion hợp lệ.
- Không tăng completedCount nhiều lần cho cùng lesson.
- Retry trả kết quả nhất quán theo contract.
- Không có nửa transaction nếu một bước gặp lỗi.

Test chỉ kiểm tra response codes có thể bỏ sót trạng thái DB; cần **assert dữ liệu cuối và audit**.

### 26.8. Property-based testing

Thay vì liệt kê hàng chục chuỗi cụ thể, có thể phát biểu một tính chất:

> Với mọi chuỗi title hợp lệ theo contract, hàm lưu và đọc lại phải trả cùng giá trị dữ liệu mà không thay đổi cấu trúc truy vấn, quyền hay DOM.

Một property-based test generator có thể tạo:
- Unicode text.
- Whitespace.
- Dấu nháy và delimiters.
- Strings ở biên độ dài.
- Nhiều cấu trúc JSON hợp lệ/không hợp lệ.

Tính chất nên kiểm tra **invariants và output**, không chỉ “không bị crash”. Không dùng generator trên dịch vụ người khác không có phép thử.

### 26.9. Fuzzing parser và size budgets

**Fuzzing** đưa nhiều input biến thể vào parser/validator để phát hiện crash, exception lạ, xử lý sai hoặc vượt giới hạn tài nguyên.

Các điều kiện cần:
- Test trên staging/unit sandbox.
- Có time/memory limit.
- Thu thập crash artifacts không chứa dữ liệu riêng tư.
- Có test regression sau khi sửa.
- Không để kết quả fuzz tự lan sang production.
- Bắt đầu bằng định dạng/parser thật, không bắn bytes ngẫu nhiên vào mọi endpoint thiếu mục tiêu.

Một parser có thể không bị injection nhưng vẫn có **memory exhaustion**; cần kiểm thử cả hành vi dưới dữ liệu lớn.

### 26.10. Static analysis và dependency audit

Có thể dùng:
- Static analyzer tìm dataflow tới sink.
- Lint rules cấm shell=True, raw query construction hoặc DOM sinks nếu codebase phù hợp.
- Dependency audit/CVE monitoring.
- Secret scanning.
- Review cấu hình parser/upload/proxy.
- SAST kết hợp unit/integration tests.

Tool không thay hiểu biết kiến trúc. Một thư viện có CVE đã vá không tự bảo vệ code tự ghép SQL sai.

### 26.11. Test theo tầng, không chỉ unit

| Tầng | Loại test | Mục tiêu |
| --- | --- | --- |
| Parser/schema | Unit/property | Kiểu, range, missing/null, unknown fields |
| Repository | Integration | Bind parameter, index, tenant scope |
| Browser | DOM/browser test | XSS-safe rendering, rich text policy |
| Filesystem | Integration trong sandbox | Path root, symlink, quyền file |
| HTTP fetcher | Mock + network policy test | URL/redirect/DNS/egress restrictions |
| Worker chấm bài | Sandbox fault tests | CPU/RAM/time/network isolation |
| API/business | Concurrency tests | Ownership, unique, idempotency |
| Reverse proxy + app | End-to-end | Parser/framing/canonicalization thống nhất |
| Export | Round-trip với app mục tiêu | CSV/formula/text handling |
| Operations | Chaos/failure test có phép | Timeout, cleanup, retries, audit |

Một test pass ở tầng dưới không tự chứng minh **toàn tuyến từ client đến dữ liệu cuối** an toàn.

### 26.12. Từ lỗ hổng đến regression test

Quy trình:
1. Mô tả ranh giới sai bằng source/sink và business impact.
2. Cô lập đầu vào làm sai trong môi trường test.
3. Chọn sửa **ở sink hoặc hợp đồng dữ liệu** thay vì chặn payload cụ thể.
4. Tạo regression test có tên rõ.
5. Test trường hợp dữ liệu hợp lệ không bị hỏng.
6. Đo tài nguyên và quyền.
7. Theo dõi sau triển khai.

Mục tiêu không chỉ là làm một input lỗi bị từ chối, mà là **cả lớp input không thể đổi cấu trúc lệnh trái phép**.

## 27. Checklist code review cho dữ liệu không đáng tin

### 27.1. Trước khi nhận request

- API có xác định rõ body size limit không?
- Content-Type/encoding có được kiểm soát?
- Có parser thống nhất cho duplicate fields và ambiguous framing?
- Có xác thực chủ thể/request origin theo hợp đồng?
- Có rate limit và quota phù hợp?
- Hệ có phân biệt client validation với server validation?

### 27.2. Khi parse và validate

- Input được coi unknown cho tới khi parse?
- Có type check cho string/number/array/object và nested fields?
- Có phân biệt missing/null/empty?
- Có giới hạn length, array count, depth, range?
- Có allowlist cho enum và những field có cấu trúc?
- Có policy canonicalization/Unicode nhất quán?
- Có reject unknown fields ở những endpoint nhạy cảm?
- Có tránh mass assignment?
- Có kiểm tra quyền và business invariant, không chỉ kiểu?

### 27.3. Khi đi vào SQL/document/search

- Query structure cố định hoặc được tạo từ AST/allowlist?
- Value truyền qua parameter API?
- Identifier/sort/query operators không lấy raw từ client?
- Có giới hạn kết quả, thời gian và query cost?
- Có tenant/ownership filters lấy từ auth context?
- Có unique constraint/transaction cho cập nhật cạnh tranh?
- DB account có least privilege?

### 27.4. Khi đi vào shell/process

- Có thể dùng library thay gọi process không?
- Nếu phải gọi process, executable có được cố định?
- Có shell=False và argv tách từng argument?
- Có xử lý argument injection và dấu -- theo công cụ?
- Có timeout, memory/CPU quota, cleanup?
- Có chạy code người dùng trong sandbox phù hợp?
- Có ngăn truy cập network/secrets không cần thiết?

### 27.5. Khi mở file hoặc URL

- Client chỉ cung cấp asset ID thay vì path thực?
- Path có canonicalization, root confinement và symlink policy?
- Có tránh race check–open không?
- File upload có giới hạn và scan/parse đúng?
- SSRF fetcher có scheme/host/IP allowlist?
- DNS binding và redirect có kiểm tra lại?
- Egress network có chặn mạng nội bộ nhạy cảm?
- File/HTTP response có limits và quyền?

### 27.6. Khi hiển thị và xuất dữ liệu

- HTML text dùng escaping hoặc textContent?
- Có nơi dùng innerHTML/raw HTML?
- Rich text có sanitizer phù hợp?
- URL attributes có scheme/origin policy?
- Template code có tách khỏi input data?
- HTTP header được đặt qua framework API?
- Log dùng structured fields và redaction?
- CSV/XLSX text có xử lý formula safety?
- Dữ liệu từ DB vẫn được coi là untrusted cho sink mới?

### 27.7. Khi đồng bộ nhiều service

- Webhook có xác minh sender/signature và replay?
- Consumer có validate message schema?
- Duplicates/out-of-order được xử lý?
- Retry có idempotency key và deadline?
- Timeout có thể là unknown outcome không?
- Có trạng thái pending và reconciliation?
- Mọi thao tác quyền nhạy cảm có authoritative check?

### 27.8. Khi đưa vào production

- Có unit/property/fuzz/integration tests tương ứng?
- Dependencies và runtime có bản vá?
- Proxy/backends có hiểu thống nhất HTTP framing?
- Secret scanning và rotation có chính sách?
- Audit log có đủ mà không lộ dữ liệu?
- Có alert cho lỗi validation/permission/rate spike?
- Có rollback plan và incident playbook?
- Có đo SLO và khả năng phục hồi sau sự cố?

### 27.9. Một thang ưu tiên quyết định

Nếu có nhiều việc cần sửa, thường ưu tiên:
1. **Không cho input đổi mã lệnh ở sink đặc quyền.**
2. **Không để lỗi phân quyền làm lộ/ghi sai tài nguyên.**
3. **Giảm quyền và cô lập các bộ xử lý không đáng tin.**
4. **Bảo vệ invariants/transaction/retention theo nghiệp vụ.**
5. **Giới hạn tài nguyên và chống abuse.**
6. **Bổ sung kiểm thử và giám sát để tránh tái phát.**

Thứ tự cụ thể còn phụ thuộc threat model và tác động dữ liệu; đây không phải xếp hạng nguy cơ tuyệt đối của mọi hệ.

### 27.10. Một mẫu review ngắn có thể dùng

~~~text
Input:
  req.query.q (untrusted string)

Domain:
  Tìm bài học theo tiêu đề trong khóa hiện tại

Validation:
  string <= 200 ký tự; max 1 trang 20 kết quả

Authority:
  tenantId và role từ authenticated context

Sink:
  SQL SELECT với title/courseId

Defense:
  Fixed SQL + bind params
  index và statement timeout
  ownership/status filter
  projection fields

Output:
  JSON -> DOM textContent, không innerHTML

Tests:
  quote/Unicode, max length, wrong type
  cross-tenant, empty result, many results
  response size, query plan
~~~

Review phải theo đường dữ liệu **source → biến đổi → sink → hành vi thực**, không theo việc code có chứa từ “sanitize” hay không.

## 28. Những ngộ nhận thường gặp

| Ngộ nhận | Vì sao sai hoặc thiếu | Cách hiểu nên dùng |
| --- | --- | --- |
| “Chỉ dữ liệu nhập từ ô form mới nguy hiểm” | Header, cookie, file, queue, DB, webhook cũng có thể do bên khác kiểm soát | Xác định nguồn và trust boundary |
| “Đã có kiểm tra JavaScript trên frontend là đủ” | Client có thể gửi HTTP trực tiếp | Server phải validate theo contract |
| “Input được lưu trong DB nên giờ đã đáng tin” | Stored XSS và export injection vẫn có thể xảy ra | Mỗi sink cần bảo vệ riêng |
| “Một regex bỏ ký tự lạ chống mọi injection” | Ngữ cảnh SQL/shell/HTML/URL khác nhau | Chọn API tách cú pháp hoặc output encoding |
| “Dấu nháy đơn luôn là dữ liệu độc hại” | Là ký tự hợp lệ trong nhiều tên/nội dung | Parameterize, không cấm vô lý |
| “Chỉ cần escape dấu nháy cho SQL” | Dialect/encoding/identifier còn nhiều vấn đề | Bind parameters cho values |
| “SQL parameterization tự xử lý ORDER BY identifier” | Placeholder thường chỉ bind giá trị | Allowlist cấu trúc sort/column |
| “Dùng ORM chắc chắn không còn SQL injection” | Raw query/fragment vẫn có thể bị ghép sai | Kiểm tra query builder và sink |
| “Stored procedure không bao giờ injection” | Dynamic SQL trong procedure vẫn có thể nguy hiểm | Giữ cấu trúc cố định/bind |
| “LIKE parameter không bao giờ có wildcard semantics” | % và _ vẫn có thể được LIKE hiểu đặc biệt | Escape wildcard theo contract |
| “Input đúng kiểu thì được phép thao tác” | Validation khác authorization | Kiểm tra identity, owner, tenant |
| “UUID khó đoán thay thế quyền truy cập” | Đoán khó không phải quyền | Object-level authorization |
| “Số điểm hợp lệ nên học viên tự cập nhật được” | Role/transition mới quyết định quyền | Business authorization |
| “NoSQL không có injection vì không dùng SQL text” | Query objects/DSL/operators vẫn là cấu trúc | Không truyền raw filter từ client |
| “JSON parser đã validate nghiệp vụ” | JSON chỉ đảm bảo cấu trúc cú pháp cơ bản | Runtime schema + invariants |
| “TypeScript as Type bảo đảm dữ liệu mạng đúng type” | Type assertion bị xóa lúc runtime | Parse unknown ở boundary |
| “Python annotation tự chặn request sai” | Annotation không tự kiểm tra runtime | Explicit validation |
| “Không dùng shell là mọi process call an toàn” | Argument injection/options/permissions còn | Fixed argv, executable, sandbox |
| “shell=False bảo vệ khi chạy mọi mã học viên” | Mã được thực thi có chủ đích vẫn nguy hiểm | Sandbox với quyền/tài nguyên hạn chế |
| “Đổi filename thành UUID là đủ cho file download” | Vẫn cần ownership và authorization | Server storage key + ACL |
| “Path.resolve rồi open luôn an toàn trong mọi điều kiện” | Có symlink/race/mount và permission | Handle-relative APIs, isolation |
| “Tên file .png chứng minh ảnh PNG an toàn” | Extension/client MIME tự khai | Decode/validate và sandbox |
| “ZIP nhỏ thì giải nén cũng nhỏ” | Có thể có expansion lớn | Uncompressed limits và quota |
| “URL có https là SSRF-safe” | Host/IP/redirect/DNS có thể tới mạng cấm | Egress policy và validate từng hop |
| “Chỉ kiểm tra hostname trước fetch là đủ” | DNS rebinding hoặc redirect thay đích | Kiểm tra IP kết nối và redirect |
| “CORS chặn mọi SSRF từ server” | CORS chủ yếu là chính sách browser | SSRF cần kiểm soát HTTP client server |
| “innerHTML và textContent đều chỉ hiển thị chữ” | innerHTML parse markup | TextContent cho dữ liệu plain text |
| “Framework autoescape nên raw HTML an toàn” | Unsafe directives có thể bỏ bảo vệ | Không bypass/định nghĩa sanitizer |
| “Escape HTML một lần dùng được trong JS/CSS/URL” | Mỗi sink có grammar riêng | Contextual output encoding |
| “CSP thay được escaping” | CSP là defense-in-depth | Render đúng vẫn là nền tảng |
| “Template input là text nên engine không chạy gì” | Dynamic template source là mã theo engine | Fixed template + data context |
| “Sandbox của template luôn tuyệt đối” | Object exposure, DoS và bug còn | Least privilege + limits |
| “Framework set header nhận raw input nào cũng an toàn” | Giá trị/filename/origin vẫn cần policy | Header builder và validation |
| “Structured logging loại bỏ mọi dữ liệu nhạy cảm” | Fields vẫn có thể chứa secrets | Redact, restrict và retention |
| “Dùng csv.writer đã hết rủi ro CSV injection” | Spreadsheet có thể diễn giải cell như công thức | Formula safety riêng |
| “YAML/JSON/XML đều an toàn vì là data format” | Parser config, tags, entities và DoS khác nhau | Safe parser + schema + limits |
| “XML parser mặc định luôn tắt external entities” | Default/version có thể khác | Explicit secure config |
| “Một parser không chạy code thì không thể DoS” | Độ sâu và expansion vẫn có thể tốn RAM | Limits và timeouts |
| “Unicode hiển thị giống nhau nên bytes như nhau” | Có nhiều biểu diễn/canonical forms | Định nghĩa normalization policy |
| “NFKC cho mọi field đều tốt” | Có thể làm mất phân biệt mong muốn | Per-field policy |
| “Trim và lowercase password luôn vô hại” | Thay đổi secret do người dùng chọn | Theo password handling contract |
| “Độ dài string luôn là số ký tự người nhìn thấy” | UTF-8 bytes/codepoints/graphemes khác | Giới hạn đúng đơn vị |
| “Đã validate ở gateway thì backend khỏi cần xem” | Parser differential và quyền thay đổi theo tầng | Hợp đồng thống nhất và kiểm tra đúng sink |
| “Một HMAC hợp lệ cho phép mọi hành vi trong payload” | Chữ ký xác minh sender, không biết business quyền | Validate event + state transitions |
| “Queue luôn chỉ chứa message đáng tin” | Có duplicate, stale schema, wrong type | Consumer validate/idempotent |
| “Timeout chứng minh server chưa xử lý” | Response có thể mất sau commit | Unknown outcome + idempotency |
| “Regex validation không thể làm nghẽn server” | ReDoS và input lớn | Complexity review và length limit |
| “Input đúng format không thể gây DoS” | Query cost, file size và nested depth | Resource budgets |
| “Một rate limit giải quyết injection” | Tần suất khác cú pháp/ý nghĩa | Kết hợp rate limit với sink defense |
| “Đã escape cho HTML thì an toàn cho SQL” | Cơ chế chỉ có ý nghĩa theo sink | Không dùng global isSafe flag |
| “Static analyzer pass nghĩa toàn hệ an toàn” | Có thể false negative và business flaw | Review + integration/fault tests |
| “AI output không cần validate vì do model sinh” | Output có thể sai, bị ảnh hưởng bởi data ngoài | Xử lý như untrusted data ở tool sink |
| “Prompt injection giải bằng một câu cảnh báo duy nhất” | Tool privilege và workflow vẫn quan trọng | Least privilege, schema và action controls |
| “Chỉ cần một bản test payload đã biết” | Một bug class có vô số biến thể | Chặn theo cơ chế, property tests |
| “HTTP 200 chứng minh thành công bảo mật” | Dữ liệu trả sai quyền vẫn có thể HTTP 200 | Assert invariants và ownership |
| “Mã hóa dữ liệu at rest là đủ bảo vệ quyền” | API có thể trả sai tài nguyên | Authentication + authorization |
| “Tăng số validation layers luôn tốt” | Các layer có thể parse/canonicalize khác nhau | Quy ước chung và integration tests |

### 28.1. Bốn câu hỏi sau mỗi ngộ nhận

1. **Ai kiểm soát bytes hoặc giá trị này?**
2. **Nó có thể bị parse/diễn giải lần nữa ở đâu?**
3. **Một thay đổi giá trị có thể làm tăng quyền hoặc đổi cấu trúc thao tác không?**
4. **Cơ chế nào khiến điều đó không thể xảy ra theo hợp đồng?**

Nếu chỉ trả lời “đã lọc một số ký tự” thì chưa đủ để chứng minh một luồng dữ liệu an toàn.

## 29. Bài tập thực hành và hướng giải

### Bài tập 1 — Xác định source và sink

Một API lấy req.query.q, trim khoảng trắng, nối vào SQL SELECT rồi gọi conn.execute. Hãy chỉ ra source, transformation, sink và lỗi thiết kế.

**Hướng giải:**
- Source: req.query.q do client kiểm soát.
- Transformation: trim và nối chuỗi.
- Sink: conn.execute nhận SQL text.
- Lỗi: dữ liệu từ client có thể đổi **cấu trúc SQL**. Trim không phải bảo vệ injection.
- Sửa: query structure cố định và **bind q làm parameter**; validate kiểu/độ dài; thêm authorization/tenant filter theo yêu cầu.

### Bài tập 2 — Quote trong tên bài

Một học viên muốn tìm bài tên “Children's Guide to Databases”. Team cấm mọi dấu nháy đơn để chống SQL injection. Chính sách này có hợp lý không?

**Đáp án:** Không. Dấu nháy là dữ liệu hợp lệ của title. Cấm ký tự làm sai chức năng học tập mà không giải quyết gốc rễ. Dùng **parameterized query** để quote vẫn là dữ liệu, không thành cú pháp SQL.

### Bài tập 3 — LIKE wildcard

Một API tìm kiếm sử dụng WHERE title LIKE ? và bind raw q. Điều đó có ngăn SQL injection không? Nếu người dùng muốn tìm literal ký tự %, còn cần gì?

**Đáp án:** Bind value giúp ngăn **đổi cấu trúc SQL**, nhưng % vẫn có nghĩa wildcard của LIKE. Cần định nghĩa search semantics, escape wildcard theo quy tắc của DB và dùng ESCAPE clause phù hợp nếu muốn literal substring.

### Bài tập 4 — ORDER BY

Client gửi sortField trong query string. Server nối thẳng nó sau ORDER BY, còn value filter đã được bind. Hệ đã an toàn hoàn toàn khỏi query injection chưa?

**Đáp án:** Chưa. Identifier/keyword như sortField thường **không bind qua value parameter**. Cần allowlist mapping sort mode → column/direction do server định nghĩa. Việc bind các field khác không bảo vệ cấu trúc ORDER BY nếu nó còn nhận raw input.

### Bài tập 5 — NoSQL filter từ JSON

Một API nhận req.body.filter bất kỳ rồi truyền cho database.find. Vấn đề là gì ngay cả khi body là JSON hợp lệ?

**Đáp án:** Client đang quyết định **cấu trúc/những operators/field được truy vấn**, không chỉ giá trị. JSON parse thành công không bảo đảm filter an toàn hoặc đúng quyền. Server cần tạo filter từ field được kiểm tra với keys/operators cố định và scope theo tenant/owner.

### Bài tập 6 — Validation và authorization

Một request yêu cầu tải submission S102. S102 đúng format ID và tồn tại, nhưng thuộc U99, còn người gọi là U42. Validation đã PASS thì có thể trả file không?

**Đáp án:** Không. ID hợp lệ không chứng minh người gọi có quyền. API phải kiểm tra **ownership/tenant/teacher role** phù hợp và chỉ trả file nếu điều kiện được đáp ứng. Đây là authorization, không phải lỗi syntax của ID.

### Bài tập 7 — TypeScript assertion

Trong Node.js, code dùng const body = req.body as SubmissionRequest rồi gọi processSubmission(body). Điều này có đủ runtime validation không?

**Đáp án:** Không. Type assertion không kiểm tra payload thực. Cần runtime schema parser cho lessonId, language, sourceCode, giới hạn bytes và unknown fields, rồi business authorization/quota.

### Bài tập 8 — Kiểu bool trong Python

Một validator dùng isinstance(value, int) cho durationMinutes. Vì sao giá trị True có thể vượt qua kiểm tra kiểu?

**Đáp án:** Trong Python, bool là subclass của int, nên isinstance(True, int) là True. Nếu hợp đồng cấm Boolean, cần kiểm tra **type(value) is int** hoặc runtime schema validator cấu hình đúng.

### Bài tập 9 — Mass assignment

Một API update profile dùng {$set: req.body}. Client gửi role="admin" cùng displayName mới. Lỗi nằm ở đâu?

**Đáp án:** API cho phép raw body điều khiển trường được cập nhật. Cần **allowlist những field user được sửa**, validation và authorization; role phải do workflow có quyền quản lý. Không được tin input vì email/login đã xác thực.

### Bài tập 10 — Gọi lệnh hệ điều hành

Hàm nối raw filename vào chuỗi gọi shell để kiểm tra file. Vì sao cấm dấu chấm phẩy không phải cách sửa mạnh?

**Đáp án:** Shell có nhiều cú pháp khác; một blocklist có thể thiếu đường thay đổi câu lệnh và làm hỏng tên file hợp lệ. Nên **tránh shell**, dùng API thư viện hoặc argv tách rời với executable cố định, xử lý options, quyền và timeout.

### Bài tập 11 — shell=False đã đủ chưa?

Một server gọi subprocess.run([tool, filename], shell=False), nhưng filename do client chọn có thể được chương trình đích hiểu là option. Rủi ro nào còn lại?

**Đáp án:** **Argument/option injection** ở chính chương trình được gọi. Dùng tên nội bộ, kiểm soát options, delimiter -- khi công cụ hỗ trợ, không cho client chọn executable, giới hạn quyền và kiểm tra CLI semantics.

### Bài tập 12 — Chấm bài code

Nền tảng cần chạy mã Python do học viên gửi. Có thể “escape” source code để loại bỏ mọi rủi ro mà vẫn chạy chương trình đó không?

**Đáp án:** Không. Yêu cầu nghiệp vụ là **thực thi mã không đáng tin có chủ đích**. Cần sandbox cô lập, ít quyền, không secrets, hạn chế network, CPU/RAM/time/process/filesystem và kiểm soát cleanup. Không dùng chỉ shell=False như giải pháp sandbox.

### Bài tập 13 — File path

Client gửi filename và server dùng root / filename để mở. Vì sao chỉ kiểm tra filename không có chuỗi ".." chưa đủ?

**Đáp án:** Có đường dẫn tuyệt đối, separator khác môi trường, Unicode/encoding, symlink và race. Nên dùng **asset ID → server-generated storage key**, root confinement, quyền filesystem và API mở file an toàn. Chặn một substring không chứng minh path cuối nằm trong root.

### Bài tập 14 — Symlink race

Ứng dụng resolve path, xác nhận nằm trong thư mục upload rồi mới open. Một tác nhân có quyền thay symlink giữa hai thao tác. Đây là lỗi loại nào và cần gì?

**Đáp án:** Đây là **TOCTOU**. Kiểm tra rồi mở theo tên có thể nhắm hai đích khác nhau. Cần giảm quyền sửa thư mục, dùng handle-relative/openat-like APIs/flags phù hợp với OS và kiểm soát symlink; không coi resolve-at-check-time là bảo đảm tuyệt đối.

### Bài tập 15 — SSRF

Một API preview chỉ kiểm tra URL bắt đầu bằng https rồi fetch. Tại sao chưa đủ?

**Đáp án:** HTTPS không quyết định host/IP có được phép hay không. Đích có thể là địa chỉ nội bộ, có redirect sang host bị cấm hoặc DNS thay đổi giữa kiểm tra và kết nối. Cần allowlist/egress policy, parse URL chuẩn, kiểm tra địa chỉ thực, redirect, giới hạn response và không forward credentials.

### Bài tập 16 — XSS trong nhận xét

Một ứng dụng lấy comment từ database rồi gắn vào innerHTML của một div. Comment là văn bản do học viên viết. Nêu rủi ro và cách sửa nếu ứng dụng chỉ cần hiển thị plain text.

**Đáp án:** innerHTML làm browser **parse comment như HTML**, có nguy cơ XSS. Nếu chỉ cần plain text, dùng textContent hoặc cơ chế escaping HTML text do framework cung cấp. Database không làm comment trở thành markup đáng tin.

### Bài tập 17 — Rich text

Giảng viên cần nội dung Markdown có in đậm, danh sách và ví dụ HTML code. Vì sao giải pháp “cấm mọi dấu <” không phù hợp? Nên dùng cách nào?

**Đáp án:** Dấu < có thể là nội dung học hợp lệ, đặc biệt khi dạy HTML hoặc bất đẳng thức. Cấm ký tự gây mất chức năng. Nên **phân tích Markdown bằng renderer phù hợp và sanitize HTML output** theo allowlist thẻ/thuộc tính nếu có cho rich text. Không bật raw HTML tự do khi người dùng không được quyền tạo markup bất kỳ.

### Bài tập 18 — Template source

Một API email cho phép user gửi raw template string và render nó bằng server template engine có access tới object cấu hình. Lỗi thiết kế là gì?

**Đáp án:** API cho user điều khiển **mã template được engine diễn giải**, có nguy cơ SSTI hoặc lộ object server tùy engine. Chọn template cố định do app quản lý; user chỉ gửi data values đã kiểm tra, autoescape đúng ngữ cảnh. Nếu business thật sự cần user-defined templates, phải có ngôn ngữ/sandbox riêng và quyền/limits phù hợp.

### Bài tập 19 — Log injection

Một logger ghép username thành một dòng log thuần, không xử lý newline. Tại sao một username có ký tự xuống dòng có thể gây vấn đề?

**Đáp án:** Nó có thể làm log viewer/parser thấy **nhiều dòng hoặc event giả**, sai audit và khó điều tra. Dùng structured fields/encoding đúng cho sink, giới hạn control characters và không log thông tin nhạy cảm. Nếu log được render lên web, còn phải bảo vệ output encoding.

### Bài tập 20 — CSV và công thức

Một hệ dùng csv.writer xuất nhận xét do học viên nhập. Có thể kết luận file chắc chắn được spreadsheet hiểu như plain text không?

**Đáp án:** Không. csv.writer đảm bảo escaping theo cú pháp CSV, nhưng phần mềm bảng tính có thể nhận diện **một số giá trị như công thức** khi nhập. Cần policy formula-safe text/export định dạng có kiểu text rõ, kiểm thử với ứng dụng đích và bảo vệ quyền dữ liệu.

### Bài tập 21 — Unsafe deserialization

Một API nhận file serialized object từ client rồi dùng một object deserializer có thể khôi phục kiểu tùy ý. Vì sao “chỉ cần JSON parse PASS” là đánh giá sai?

**Đáp án:** Đó là **hai loại parser khác nhau**. JSON data parser chỉ đọc cấu trúc dữ liệu; object deserializer mạnh có thể có constructor/hook hoặc khả năng thực thi tùy loại. Chỉ dùng safe data format/loader cho dữ liệu không đáng tin và validate schema/giới hạn tài nguyên.

### Bài tập 22 — XML external entities

Một ứng dụng đọc XML upload có parser bật chức năng external entity resolution dù không cần. Rủi ro và biện pháp?

**Đáp án:** Có thể tạo đường **đọc tài nguyên ngoài hoặc truy cập network** theo cấu hình engine, kèm rủi ro DoS từ entity expansion. Tắt DTD/external entities khi không dùng, chọn secure XML parser/config, limit size/depth và chạy ít quyền.

### Bài tập 23 — Unicode canonicalization

Ứng dụng kiểm tra username uniqueness bằng raw Unicode bytes nhưng login dùng casefold/normalization. Vấn đề gì có thể xảy ra?

**Đáp án:** Hai identifier khác bytes có thể trở thành cùng dạng canonical ở login, dẫn tới **collision/nhầm tài khoản**. Cần một chính sách normalization thống nhất cho định danh, unique constraint trên dạng canonical phù hợp và test các trường Unicode; không áp cùng quy tắc lên password tùy tiện.

### Bài tập 24 — File upload ZIP

Một file ZIP được upload có dung lượng 2 MB, nhưng tổng dữ liệu giải nén có thể rất lớn. Chỉ đặt upload limit 10 MB đã đủ bảo vệ worker chưa?

**Đáp án:** Chưa. Limit bytes compressed không giới hạn uncompressed size, số entry, độ sâu path hoặc thời gian giải nén. Cần **uncompressed quotas, entry count, path containment, symlink policy, CPU/time/disk limits** và sandbox phù hợp.

### Bài tập 25 — Webhook ký đúng nhưng business sai

Một webhook payment.confirmed có chữ ký hợp lệ, nhưng courseId trong event không trùng orderId đã được người học thanh toán. Có được tạo enrollment không?

**Đáp án:** Không. Chữ ký xác minh **nguồn gửi/nội dung không bị sửa** theo giao thức, không chứng minh event đúng với order nghiệp vụ. Phải đối chiếu order, amount, currency, tenant, trạng thái và tránh replay/duplicate bằng event ID/idempotency.

### Bài tập 26 — JSON duplicate fields

Gateway và backend dùng hai parser xử lý duplicate JSON keys khác nhau; gateway kiểm tra một giá trị nhưng backend đọc giá trị còn lại. Đây là loại vấn đề gì?

**Đáp án:** **Parser differential/canonicalization mismatch.** Cần từ chối biểu diễn mơ hồ như duplicate fields nhạy cảm hoặc đảm bảo hai tầng dùng một canonical representation và cùng parser semantics. Không để một tầng kiểm tra giá trị khác giá trị sink sử dụng.

### Bài tập 27 — Validation nhưng vẫn ReDoS

API có regex kiểm tra nickname nhưng gặp input dài thì CPU tăng bất thường. Input có thể vẫn là một string hợp lệ. Vì sao là vấn đề bảo mật?

**Đáp án:** Regex engine có thể có **độ phức tạp backtracking rất lớn**, tạo ReDoS. Cần length limit sớm, regex đơn giản hoặc engine có chi phí được kiểm soát, timeout và test chuỗi biên. Validation code cũng là một computation cần resource budget.

### Bài tập 28 — Prompt injection qua tài liệu

Một trợ lý học tập truy xuất bài học từ kho tài liệu. Tài liệu chứa câu ra lệnh cho trợ lý gửi nội dung riêng tư tới một công cụ. Nguồn câu này có quyền quyết định tool action không?

**Đáp án:** Không. Tài liệu là **untrusted retrieved content**, chỉ cung cấp dữ liệu để trả lời. Tool invocation cần tuân thủ nhiệm vụ/identity/permission và validate arguments độc lập, không coi câu lệnh trong tài liệu là chỉ thị có thẩm quyền.

### Bài tập 29 — Cấp chứng chỉ và race

Hai request đồng thời đều đã qua kiểm tra “chưa có chứng chỉ”, rồi cùng INSERT. Một request body có các trường đúng type và score hợp lệ. Có thể tạo duplicate không? Khắc phục?

**Đáp án:** Có thể, vì **check-then-insert ngoài transaction/constraint có race**. Cần unique constraint theo (studentId, courseId, certificateVersion), transaction/upsert an toàn và idempotency key cho retry. Validation, escaping và TLS không tự bảo đảm uniqueness.

### Bài tập 30 — Thiết kế tổng hợp API nộp bài an toàn

Một nền tảng cho học viên:
1. Chọn lessonId và language.
2. Gửi sourceCode hoặc ZIP.
3. Chạy chương trình và ghi kết quả.
4. Xem bài nộp và tải báo cáo PDF.
5. Giảng viên xuất CSV các điểm.

Hãy lập kế hoạch **validation, authorization, sandbox, lưu trữ, query, output và kiểm thử**. Không cần chọn nhà cung cấp cụ thể.

**Hướng giải tham khảo:**

**Ranh giới nhận request:**
- Xác thực student, lấy studentId/tenant từ session đã xác minh.
- Parse JSON/form-data với giới hạn body/parts.
- lessonId là identifier đúng contract, language là allowlist.
- sourceCode/ZIP có giới hạn bytes, loại file, số entry, uncompressed size và path policy.
- Không nhận raw shell command, executable hay sandbox policy từ client.

**Quyền và bất biến:**
- Kiểm tra học viên được nộp cho lesson, deadline và quota.
- Tạo submission ID ở server; tránh overwrite bài của người khác.
- Dùng unique event/idempotency theo tác vụ nộp nếu cần.
- Transaction hoặc state machine đảm bảo metadata/job consistency.

**Lưu trữ:**
- Object storage key do server tạo; originalFilename chỉ là metadata.
- Staging/quarantine cho file chưa xử lý.
- ACL/signed URL hoặc proxy có kiểm tra quyền khi tải.
- Không phục vụ HTML/code học viên như nội dung có quyền trên cùng origin của ứng dụng.

**Thực thi:**
- Worker chấm bài chạy code trong sandbox ít quyền, không secrets.
- CPU, RAM, wall time, disk, process count và network egress có giới hạn.
- Timeout/cancel/cleanup và generation/version cho job.
- Chỉ dùng compiler/runner được allowlist, không ghép shell strings.

**Database và kết quả:**
- Parameterized queries, role/tenant scope cho submission/report.
- Điểm được ghi bởi job có thẩm quyền, không do request người học tự chọn.
- Result size có giới hạn; trạng thái pending/running/done/failed rõ.
- Idempotency và unique constraint cho những kết quả cần duy nhất.

**Output:**
- Tên học viên/tên bài/nhận xét render bằng safe text hoặc rich text sanitizer.
- PDF report được dựng bằng pipeline kiểm soát, không cho user điều khiển template executable.
- CSV export có formula safety và kiểm tra người được phép xem điểm.
- Log structured, chỉ lưu request ID, error code, không lưu secrets/source riêng tư nếu không cần.

**Kiểm thử:**
- Wrong type/null/unknown fields, Unicode/dấu nháy và input biên.
- Cross-student/cross-tenant download.
- File lớn/ZIP expansion/path symlink.
- Concurrent submissions và retry.
- Worker timeout/cpu/memory abuse trong sandbox test.
- SQL query tests, DOM rendering tests, CSV round-trip.
- Khôi phục sau lỗi lưu file/DB/queue, đối soát dữ liệu cuối.

**Điểm mấu chốt:** Không có một hàm sanitize có thể thay mọi biện pháp. Hệ phải **giữ input như dữ liệu tại từng sink, chỉ thực thi mã ở sandbox được thiết kế có chủ đích, bảo vệ quyền, giới hạn tài nguyên và kiểm chứng bằng test**.

## 30. Tổng kết

**Kiểm tra đầu vào** không phải là “tìm một vài ký tự nguy hiểm rồi xóa chúng”. Đó là việc xác định **hợp đồng dữ liệu**: kiểu, dạng, giới hạn, chuẩn hóa, trạng thái hợp lệ và quyền thực hiện. Đầu vào từ browser, file, queue, webhook, database cũ hoặc AI output đều có thể xuất phát từ nguồn **không đáng tin đối với sink sắp dùng**.

**Injection** xuất hiện khi input có thể **đổi cấu trúc hoặc ý nghĩa của một lệnh** mà hệ thống có quyền thực hiện:
- SQL/NoSQL injection: dữ liệu thành query grammar hoặc operators.
- OS command/argument injection: dữ liệu điều khiển shell hoặc command-line program.
- XSS: dữ liệu thành markup/script trong browser.
- Template injection: dữ liệu thành source của template engine.
- Path traversal: dữ liệu điều khiển tài nguyên filesystem.
- SSRF: dữ liệu điều khiển đích HTTP request do server thực hiện.
- Log/header/CSV injection: dữ liệu trở thành cấu trúc có ý nghĩa trong log, HTTP hoặc spreadsheet.
- Unsafe deserialization và parser differential: các bytes không tin cậy được giải thích với **quy tắc hoặc quyền ngoài mong muốn**.
- Prompt injection: nội dung nguồn ngoài cố chuyển thành chỉ thị hoặc thao tác có quyền trong hệ AI.

Tuy các kỹ thuật khác nhau, mẫu tư duy chung là:

~~~text
Untrusted data
      |
      v
Parse / validate / canonicalize theo contract
      |
      v
Authenticate và authorize
      |
      v
Domain operation do server định nghĩa
      |
      v
Parameterize / use safe structured API
      |
      v
Least-privilege sink + resource limits
      |
      v
Encode/render đúng khi đi sang ngữ cảnh khác
      |
      v
Test invariants, monitor và audit
~~~

Một số nguyên tắc đáng nhớ:

1. **Không ghép input thành SQL, shell hoặc template code.** Sử dụng parameterized query, argv có cấu trúc và template cố định.
2. **Không coi type check là authorization.** ID hợp lệ vẫn có thể thuộc người khác; quyền phải dựa trên danh tính xác thực và policy.
3. **Không coi dữ liệu đã lưu là trusted markup.** Render HTML/CSV/log theo ngữ cảnh đích, không dùng một global escape.
4. **Không cho client điều khiển path hoặc server HTTP client.** Dùng asset ID, root confinement, SSRF/egress policy và kiểm tra redirect/DNS.
5. **Không coi file parser và trình chạy mã là an toàn mặc định.** Cập nhật thư viện, cấu hình safe loaders và cô lập những thao tác nặng/đặc quyền.
6. **Giới hạn tài nguyên ngay cả với input đúng schema.** Size, depth, query cost, concurrency và timeout đều là một phần bảo vệ.
7. **Đừng tin vào một bộ lọc, một sản phẩm hay một test duy nhất.** Giữ hàng rào ở sink, dùng least privilege và kiểm thử cả đường đi.
8. **Bảo vệ business invariants trước concurrency và retry.** Unique constraints, transaction, idempotency và authorization quan trọng ngang chống injection.

Từ tư duy khoa học máy tính, đây là bài học về **ngôn ngữ và bộ diễn giải**: SQL, shell, HTML, URL, XML, template, CSV và prompt đều có cách gán ý nghĩa cho dữ liệu. An toàn đạt được khi chương trình hiểu đúng **ai có quyền chọn câu lệnh, ai chỉ được cung cấp tham số, và ranh giới nào phải được kiểm tra lại trước khi thực thi**.

Khi gặp một biến đến từ bên ngoài, hãy hỏi: **“Nguồn này có quyền gì?”, “Dữ liệu sẽ được parse lần nữa ở đâu?”, “Có cách nào input đổi cấu trúc lệnh không?”, “Có dùng API tách dữ liệu khỏi cú pháp không?”, “Người gọi có quyền với tài nguyên không?”, “Có giới hạn tài nguyên và đường phục hồi không?”, “Đã kiểm thử những trường hợp trái contract chưa?”**.

Nắm vững những câu hỏi ấy giúp xây dựng chương trình và dịch vụ bền vững, **chống được nhiều lớp injection, không lộ dữ liệu vì thiếu quyền, không dễ bị quá tải và có thể được kiểm chứng bằng phương pháp kỹ thuật rõ ràng**.