# Phân tích tĩnh bằng công cụ và giới hạn của quy tắc tự động

Một đoạn mã có thể chưa từng được chạy nhưng vẫn chứa dấu hiệu sai rõ ràng: biến được khai báo rồi không dùng, nhánh điều kiện không thể tới, giá trị có thể là null nhưng bị truy cập trực tiếp, truy vấn SQL được ghép từ dữ liệu người dùng, hoặc một secret bị commit vào repository. Những vấn đề này có thể được phát hiện bằng cách **phân tích sản phẩm công việc mà không cần thực thi ứng dụng**. Đây là nền tảng của kiểm thử tĩnh và phân tích tĩnh bằng công cụ.

Các công cụ như linter, type checker, static application security testing (SAST), dependency scanner và secret scanner giúp phát hiện những mẫu rủi ro sớm, nhất quán và có thể tích hợp vào quy trình phát triển. Tuy nhiên, một cảnh báo tự động không tự động chứng minh rằng sản phẩm có defect; ngược lại, không có cảnh báo cũng không chứng minh mã nguồn an toàn hoặc đúng nghiệp vụ. **Quy tắc tự động chỉ kiểm tra được những điều nó được thiết kế, cấu hình và có đủ ngữ cảnh để nhận diện.**

Bài học thuộc chương **Kiểm thử tĩnh và động** của module **VALIDATION_TESTING_FUNDAMENTALS**. Nội dung kết nối các kiến thức về error, defect, failure; verification và validation; test condition/case/procedure; cấp độ và loại kiểm thử; dữ liệu, môi trường; lựa chọn thủ công/tự động; ghi nhận lỗi và bao phủ theo rủi ro. Trọng tâm là hiểu công cụ phân tích tĩnh hoạt động thế nào, cách đọc và xử lý kết quả, cách đưa chúng vào CI, và giới hạn cần bù bằng review, kiểm thử động, kiểm thử bảo mật và đánh giá nghiệp vụ.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích phân tích tĩnh là gì, phân biệt nó với kiểm thử động và review thủ công.
2. Nhận diện các nhóm công cụ: lint, type checking, static analysis, SAST, SCA, secret scanning, IaC scanning và kiểm tra chất lượng cấu hình.
3. Mô tả ở mức khái niệm cách công cụ dùng cú pháp, cấu trúc chương trình, kiểu, luồng điều khiển, luồng dữ liệu và quy tắc để phát hiện vấn đề.
4. Phân biệt **false positive**, **false negative**, cảnh báo có thể tái hiện, vi phạm quy ước và defect đã xác minh.
5. Đánh giá mức độ nghiêm trọng và ưu tiên cảnh báo dựa trên khả năng khai thác, tác động, phạm vi, ngữ cảnh và khả năng giảm thiểu.
6. Cấu hình quality gate, baseline, suppression và quy trình xử lý cảnh báo mà không làm mất tín hiệu quan trọng.
7. Giải thích vì sao kết quả phân tích tĩnh không thay thế unit, integration, system, security testing, validation hoặc review có chuyên môn.
8. Xây dựng vòng phản hồi từ cảnh báo tới sửa mã, xác minh, regression và cải tiến quy tắc.

## 1. Phân tích tĩnh là gì?

**Phân tích tĩnh (static analysis)** là việc kiểm tra mã nguồn hoặc sản phẩm công việc liên quan mà không cần chạy chương trình theo hành vi thực tế đang được kiểm tra. Công cụ có thể phân tích source code, bytecode, cấu hình, dependency manifest, file build, script triển khai, schema hoặc tài liệu có cấu trúc.

Phân tích tĩnh có thể tìm:

- Cú pháp hoặc cấu trúc sai.
- Biến/hàm không dùng, import thừa, nhánh khó hiểu.
- Lỗi kiểu dữ liệu và cách dùng API không phù hợp.
- Giá trị null/undefined có thể được truy cập không an toàn.
- Đường đi dữ liệu có nguy cơ đưa input không tin cậy tới thao tác nhạy cảm.
- Mật khẩu, token hoặc private key bị đưa vào source.
- Dependency có lỗ hổng đã biết hoặc phiên bản không còn được hỗ trợ.
- Cấu hình hạ tầng có quyền quá rộng hoặc thiếu thiết lập bảo vệ.
- Vi phạm quy ước kiến trúc, chuẩn code hoặc chính sách dự án.

Các công cụ có thể chạy trên mỗi lần lưu file, trong IDE, pre-commit, pull request, CI hoặc theo lịch. Kết quả thường là danh sách **diagnostic/finding** có vị trí, quy tắc, mức độ, mô tả và gợi ý sửa.

### 1.1. Phân biệt phân tích tĩnh, kiểm thử động và review

| Hoạt động | Đối tượng và cách thực hiện | Ví dụ phát hiện | Giới hạn chính |
| --- | --- | --- | --- |
| **Phân tích tĩnh** | Đọc/phân tích mã, cấu trúc, kiểu, luồng hoặc cấu hình mà không thực thi ứng dụng theo ca kiểm thử | Biến chưa dùng, luồng dữ liệu có nguy cơ SQL injection | Không quan sát đầy đủ hành vi runtime và bối cảnh người dùng |
| **Kiểm thử động** | Chạy phần mềm với dữ liệu/trạng thái cụ thể, so actual với expected | API trả sai tổng tiền khi áp mã giảm giá | Chỉ kiểm tra những đường đi và điều kiện đã thực thi |
| **Review thủ công** | Con người đọc và đánh giá yêu cầu, thiết kế, mã hoặc kết quả | Quy tắc nghiệp vụ mâu thuẫn, abstraction khó bảo trì | Phụ thuộc kiến thức, thời gian và chất lượng trao đổi |
| **Kiểm thử tĩnh tài liệu** | Đọc/review yêu cầu, thiết kế, test case hoặc tài liệu mà chưa chạy sản phẩm | Tiêu chí chấp nhận thiếu quy tắc biên | Không chứng minh hệ thống thực thi đúng |

Các hoạt động bổ sung cho nhau. Một linter có thể nhận ra biến không dùng; reviewer có thể nhận ra đoạn code dùng sai khái niệm nghiệp vụ; unit test có thể chứng minh một phép tính cụ thể sai; validation có thể phát hiện người dùng không hiểu kết quả. Không có một kỹ thuật nào bao phủ toàn bộ các câu hỏi chất lượng.

### 1.2. Phân tích tĩnh không nhất thiết chỉ là tìm lỗi trong source code

Một số công cụ kiểm tra:

- File cấu hình container, pipeline và hạ tầng dưới dạng mã.
- Manifest dependency và lockfile.
- SQL migration, schema và chính sách quyền.
- File định nghĩa API hoặc schema dữ liệu.
- Template triển khai, policy và rule bảo mật.

Những sản phẩm công việc này có thể chứa defect dù chương trình chưa chạy. Phạm vi công cụ cần được ghi rõ: một SAST chỉ quét thư mục source được cấu hình không có nghĩa mọi script triển khai và dependency đều đã được kiểm tra.

## 2. Công cụ phân tích nhìn chương trình theo cách nào?

Các công cụ khác nhau dùng kỹ thuật và mức độ phân tích khác nhau. Hiểu khái niệm giúp người học đọc cảnh báo và nhận biết khi nào công cụ có thể bỏ sót hoặc báo nhầm.

### 2.1. Từ văn bản tới cấu trúc cú pháp

Một công cụ đơn giản có thể tìm chuỗi hoặc mẫu văn bản. Ví dụ, nó tìm lời gọi eval hoặc một chuỗi trông giống token. Cách này nhanh nhưng dễ bỏ sót cách viết tương đương, đồng thời có thể cảnh báo ở nơi an toàn.

Một parser hiểu ngôn ngữ có thể chuyển mã thành **Abstract Syntax Tree (AST – cây cú pháp trừu tượng)**. AST thể hiện cấu trúc như khai báo hàm, lời gọi, điều kiện, vòng lặp và biểu thức. Quy tắc có thể kiểm tra rằng một API nhạy cảm được gọi từ vị trí không phù hợp hoặc một biến được khai báo nhưng không dùng.

Ví dụ:

~~~javascript
function calculateTotal(price, quantity) {
  const debugLabel = "checkout";
  return price * quantity;
}
~~~

Một linter có thể cảnh báo debugLabel không được sử dụng. Đây là vấn đề về mã thừa hoặc quy ước, nhưng **không nhất thiết là defect gây sai kết quả**. Người phát triển cần xem mục đích, chính sách và ngữ cảnh trước khi xử lý.

### 2.2. Luồng điều khiển và luồng dữ liệu

**Control-flow analysis** xem chương trình có thể đi qua những nhánh nào: điều kiện, vòng lặp, return, exception và các đường thực thi. Nó có thể phát hiện code không tới được, nhánh thiếu xử lý hoặc một biến được dùng trước khi có giá trị hợp lệ.

**Data-flow analysis** theo dõi dữ liệu được tạo, biến đổi và sử dụng qua các hàm hoặc thành phần. Trong bảo mật, một kỹ thuật quan trọng là **taint analysis**:

- **Source:** nơi dữ liệu không tin cậy đi vào, ví dụ query parameter, request body hoặc file upload.
- **Propagation:** dữ liệu được truyền qua biến, hàm và cấu trúc.
- **Sink:** nơi dữ liệu được dùng trong thao tác nhạy cảm, ví dụ truy vấn SQL, lệnh hệ điều hành, HTML hoặc đường dẫn file.
- **Sanitizer/validator:** bước kiểm tra hoặc mã hóa đúng theo ngữ cảnh có thể làm giảm rủi ro.

Nếu dữ liệu từ source đi tới sink mà không có biện pháp phù hợp, SAST có thể báo một đường đi có nguy cơ. Kết quả phụ thuộc vào việc công cụ hiểu source, sink, framework và sanitizer tới đâu.

### 2.3. Kiểm tra kiểu và suy luận kiểu

Type checker xem một giá trị có được dùng phù hợp với kiểu dữ liệu đã khai báo hoặc suy luận không. Ví dụ truyền chuỗi vào hàm yêu cầu số, truy cập thuộc tính không tồn tại hoặc bỏ qua khả năng giá trị là null.

~~~typescript
type User = {
  id: string;
  email: string;
};

function welcome(user: User | null): string {
  return "Xin chào " + user.email;
}
~~~

Type checker có thể cảnh báo user có thể là null trước khi đọc email. Một cách xử lý là kiểm tra trạng thái:

~~~typescript
function welcome(user: User | null): string {
  if (user === null) {
    return "Xin chào";
  }
  return "Xin chào " + user.email;
}
~~~

Type safety giúp phát hiện một số lỗi trước runtime, nhưng không chứng minh dữ liệu từ database luôn đúng, quyền người dùng hợp lệ hoặc nội dung nghiệp vụ chính xác. Một kiểu number vẫn có thể biểu diễn số tiền âm nếu quy tắc không cấm ở type/model.

### 2.4. Quy tắc đơn giản và phân tích liên thủ tục

Một số rule chỉ kiểm tra một dòng hoặc một file. Rule phức tạp hơn có thể theo luồng dữ liệu qua nhiều hàm, module hoặc framework. Phạm vi phân tích càng rộng thường cần nhiều tài nguyên và cấu hình chính xác hơn.

Ví dụ, cảnh báo về dữ liệu request đi tới SQL query có thể cần theo dõi:

~~~text
HTTP request -> controller -> service -> repository -> database driver
~~~

Nếu framework có dependency injection, wrapper tùy chỉnh hoặc generated code, công cụ cần cấu hình để hiểu đường đi. Nếu không, nó có thể:

- Bỏ sót luồng vì không nhận ra một wrapper là source/sink.
- Báo nhầm vì không biết hàm đã kiểm tra/encode dữ liệu.
- Dừng phân tích tại ranh giới module hoặc dependency.

### 2.5. Phân tích mã nguồn và phân tích khi build

Một số kiểm tra chạy trực tiếp trên source; một số cần parse cấu hình build, resolve dependency, tạo intermediate representation hoặc compile trước. Điều này không làm chúng trở thành kiểm thử động: ứng dụng vẫn chưa được chạy theo test case nghiệp vụ.

Tuy nhiên, nếu build không thành công hoặc dependency không được resolve, kết quả phân tích có thể không đầy đủ. Báo cáo phải nêu **phần nào đã được quét, phần nào bị bỏ qua và lý do**.

## 3. Các nhóm công cụ phân tích tĩnh phổ biến

Tên gọi sản phẩm và phạm vi tính năng thay đổi theo nhà cung cấp. Điều quan trọng là hiểu loại câu hỏi mỗi nhóm công cụ có thể trả lời.

| Nhóm | Mục tiêu | Ví dụ phát hiện |
| --- | --- | --- |
| **Linter** | Quy ước, cấu trúc, mẫu code đáng ngờ | Biến không dùng, import thừa, so sánh dễ gây lỗi |
| **Formatter/style checker** | Định dạng và quy ước trình bày | Khoảng trắng, thứ tự import, độ dài dòng |
| **Type checker/compiler diagnostics** | Kiểu và tính hợp lệ tĩnh của chương trình | Truyền sai kiểu, nullability, API không tồn tại |
| **General static analyzer** | Mẫu lỗi, luồng điều khiển/dữ liệu, độ phức tạp | Null dereference có thể xảy ra, resource không được giải phóng |
| **SAST** | Mẫu lỗ hổng trong source/bytecode | SQL injection, command injection, path traversal, XSS |
| **SCA (Software Composition Analysis)** | Thành phần bên thứ ba, phiên bản, license và lỗ hổng đã biết | Dependency có CVE hoặc license không phù hợp chính sách |
| **Secret scanner** | Bí mật có khả năng bị commit | API key, token, private key, credential |
| **IaC/config scanner** | Hạ tầng và cấu hình triển khai | Storage public ngoài ý muốn, quyền quá rộng, encryption thiếu |
| **Container/image scanner** | Package và cấu hình trong image | OS package có lỗ hổng, image dùng quyền không cần thiết |
| **API/schema/policy checker** | Tính nhất quán hợp đồng và chính sách | Schema không hợp lệ, breaking change, policy vi phạm |

Một nền tảng có thể gộp nhiều loại vào cùng dashboard. Không nên suy từ tên sản phẩm rằng mọi nhóm đã được bật. Cần kiểm tra **rule set, thư mục/phạm vi, phiên bản, cấu hình và trạng thái hoàn tất**.

### 3.1. Linter và formatter

Linter tìm các mẫu có thể gây lỗi hoặc vi phạm quy ước. Formatter chuẩn hóa cách trình bày mã. Hai loại này thường tạo phản hồi nhanh trong IDE hoặc pre-commit.

Ví dụ:

~~~python
def get_discount(price, rate):
    discount = price * rate
    unused_label = "promotion"
    return discount
~~~

Linter có thể báo unused_label không được sử dụng; formatter có thể chuẩn hóa khoảng trắng hoặc dấu nháy. Người học cần phân biệt:

- **Style finding:** chủ yếu liên quan tính nhất quán/khả năng đọc.
- **Code smell:** dấu hiệu cấu trúc có thể làm tăng nguy cơ lỗi hoặc chi phí bảo trì.
- **Potential bug:** mẫu có khả năng gây hành vi sai.

Không phải mọi style warning đều cần chặn merge. Đội nên có quy ước thống nhất để tránh biến việc định dạng thành tranh luận cá nhân.

### 3.2. Type checker và compiler diagnostics

Type checking có thể phát hiện lỗi trước khi chạy, nhất là khi ngôn ngữ có hệ kiểu tĩnh hoặc dự án bật kiểm tra chặt. Nhưng type checker chỉ kiểm tra các ràng buộc đã mô hình hóa.

Ví dụ một hàm nhận amount kiểu number vẫn có thể nhận -100, NaN hoặc một giá trị vượt miền nghiệp vụ nếu type/model không thể hiện các ràng buộc đó. Cần thêm validation và test theo quy tắc.

### 3.3. SAST: tìm rủi ro bảo mật trong mã

SAST có thể kiểm tra các luồng dữ liệu, API nhạy cảm, xử lý xác thực, mã hóa và cách sử dụng framework. Một ví dụ SQL injection:

~~~python
# Ví dụ không an toàn: ghép trực tiếp input vào câu SQL
def find_user(cursor, user_name):
    query = "SELECT * FROM users WHERE name = '" + user_name + "'"
    cursor.execute(query)
~~~

Một cách an toàn hơn là dùng parameterized query:

~~~python
def find_user(cursor, user_name):
    cursor.execute(
        "SELECT * FROM users WHERE name = ?",
        (user_name,)
    )
~~~

SAST có thể nhận ra mẫu ghép chuỗi và cảnh báo. Tuy nhiên, việc dùng parameterized query phải phù hợp driver và cách tạo truy vấn; không phải mọi vị trí SQL đều có thể parameterize như nhau (ví dụ tên bảng/cột thường cần allowlist riêng). Cũng không nên xem một đoạn code sửa mẫu là bằng chứng duy nhất; cần review, test và đánh giá luồng dữ liệu thật.

### 3.4. SCA: phân tích dependency

Phần mềm hiện đại sử dụng thư viện, framework, package, container base image và thành phần build từ bên thứ ba. SCA đối chiếu danh sách thành phần hoặc dependency graph với cơ sở dữ liệu lỗ hổng và chính sách.

Kết quả có thể bao gồm:

- Package và phiên bản có advisory/CVE đã biết.
- Dependency bắc cầu (transitive dependency) đưa thành phần rủi ro vào dự án.
- Phiên bản đã hết hỗ trợ hoặc có license không phù hợp chính sách.
- Một bản sửa hoặc phiên bản thay thế có sẵn.

Một CVE trong dependency **không tự động có nghĩa ứng dụng đang khai thác được lỗ hổng**. Cần xem phiên bản thực tế, cấu hình, đường code có sử dụng thành phần bị ảnh hưởng, điều kiện khai thác và mức độ phơi lộ. Ngược lại, không thấy CVE không có nghĩa package không có lỗi chưa được công bố.

### 3.5. Secret scanning

Secret scanner tìm mẫu có khả năng là credential hoặc khóa bí mật trong source, lịch sử commit và đôi khi cả artifact. Khi phát hiện secret:

1. Không sao chép giá trị secret vào issue/chat/log.
2. Xác minh qua quy trình an toàn rằng finding là secret thật hay dữ liệu giả.
3. Nếu secret thật đã bị lộ, xử lý như một sự kiện bảo mật: thu hồi/rotate theo quy trình, đánh giá phạm vi truy cập và lịch sử sử dụng.
4. Loại bỏ secret khỏi source và chuyển sang cơ chế quản lý bí mật được phê duyệt.
5. Bổ sung rule/pre-commit/CI để giảm khả năng tái diễn.

Xóa secret khỏi commit mới chưa chắc đã loại khỏi lịch sử Git, artifact hoặc bản sao. Cần xử lý phạm vi lộ theo quy trình, không chỉ đóng cảnh báo.

### 3.6. IaC và cấu hình triển khai

Infrastructure as Code (IaC) mô tả tài nguyên và cấu hình bằng file. Công cụ có thể tìm:

- Bucket hoặc storage mở công khai ngoài ý muốn.
- Firewall/network rule quá rộng.
- Quyền IAM không theo nguyên tắc least privilege.
- Mã hóa hoặc logging thiếu ở tài nguyên nhạy cảm.
- Container chạy với quyền cao hơn cần thiết.

Một finding có thể là **rủi ro cấu hình**, không nhất thiết là lỗi code. Cần đánh giá môi trường, tài sản, đường truy cập và ngoại lệ đã được phê duyệt.

## 4. Quy tắc tự động hoạt động như thế nào?

Một rule thường gồm:

1. **Phạm vi:** file, ngôn ngữ, framework, package hoặc loại tài nguyên cần kiểm tra.
2. **Điều kiện nhận diện:** chuỗi, AST pattern, kiểu, luồng điều khiển, luồng dữ liệu hoặc metadata.
3. **Ngữ cảnh:** source/sink, trust boundary, sanitizer, dependency graph, config hoặc annotation.
4. **Kết luận:** diagnostic, severity, vị trí, mô tả và có thể có gợi ý sửa.
5. **Ngoại lệ:** trường hợp được loại trừ hoặc đánh dấu đã xem xét theo chính sách.

Ví dụ một rule đơn giản:

~~~text
Rule: NO-UNPARAMETERIZED-SQL
Scope: Source code của dịch vụ truy vấn người dùng
Pattern: SQL statement được tạo bằng nối chuỗi với input không tin cậy
Finding: Potential SQL injection
Severity mặc định: High
Remediation: Dùng parameterized query hoặc allowlist phù hợp
~~~

Đây là mô tả quy tắc minh họa, không phải cú pháp của công cụ cụ thể. Rule có thể chỉ bắt được một số pattern; nếu ứng dụng dùng query builder hoặc wrapper tùy chỉnh, cần cấu hình và kiểm chứng rule.

### 4.1. Rule-based không đồng nghĩa hiểu toàn bộ ý nghĩa chương trình

Máy có thể kiểm tra một điều kiện hình thức như “biến này có thể null” hoặc “đầu vào không tin cậy đi tới sink”. Nhưng câu hỏi “người dùng này có thực sự được phép xem bài này theo hợp đồng nghiệp vụ không?” có thể cần hiểu quan hệ lớp học, quyền sở hữu, vai trò, thời điểm và chính sách sản phẩm.

Một rule chỉ biết controller gọi getSubmission(id) có thể không biết repository đã lọc theo tenant hay chưa nếu lớp lọc nằm trong abstraction mà công cụ không hiểu. Tương tự, một rule về giới hạn số lượng có thể không biết trạng thái PENDING có chiếm chỗ theo nghiệp vụ hay không.

### 4.2. Phân tích sâu hơn vẫn có giới hạn

Static analyzer nâng cao có thể theo luồng liên hàm, mô hình hóa framework, dùng symbolic execution hoặc kiểm tra nhiều trạng thái. Điều này giúp phát hiện mẫu phức tạp hơn nhưng vẫn gặp:

- Đường đi quá lớn hoặc vòng lặp không giới hạn.
- Reflection, dynamic dispatch, metaprogramming và code sinh tự động.
- Phụ thuộc runtime, cấu hình từ xa hoặc dữ liệu chỉ có trong production.
- Native code, binary hoặc package không có metadata phù hợp.
- Giới hạn thời gian, bộ nhớ và phạm vi quét.

Vì vậy, công cụ có thể bỏ qua một số đường đi để hoàn tất phân tích. Báo cáo “scan completed” cần được đọc cùng thông tin **coverage, skipped files, unsupported language, timeout và exclusions**.

## 5. Giới hạn của quy tắc tự động: false positive và false negative

### 5.1. False positive – cảnh báo nhầm

**False positive** là finding được công cụ báo nhưng sau khi xem xét trong ngữ cảnh, điều kiện bị cảnh báo không thực sự tồn tại hoặc không tạo ra rủi ro như rule giả định.

Ví dụ:

- Scanner thấy chuỗi giống API key nhưng thực tế là giá trị giả đã công khai.
- SAST báo input có thể tới SQL sink nhưng một lớp wrapper đã parameterize đúng và công cụ không hiểu.
- Linter báo biến không dùng nhưng framework truy cập qua reflection hoặc decorator.
- IaC scanner báo storage public trong một tài nguyên chỉ chứa dữ liệu công khai đã được phê duyệt.

False positive không nên được giải quyết bằng cách tắt cả rule hoặc bỏ qua mọi finding cùng loại. Hãy ghi **vì sao finding không áp dụng**, phạm vi và bằng chứng.

### 5.2. False negative – bỏ sót vấn đề

**False negative** là vấn đề thực sự tồn tại nhưng công cụ không báo.

Ví dụ:

- SQL injection đi qua một wrapper tự viết mà scanner không nhận ra.
- Quyền truy cập sai do cấu hình runtime lấy từ hệ thống bên ngoài.
- Secret được mã hóa/ghép theo cách không khớp pattern scanner.
- Dependency bị khai thác trong một cấu hình hoặc đường code mà công cụ không mô hình hóa.
- Lỗi nghiệp vụ “trả success trước khi lưu xong” không có rule tĩnh tổng quát đủ ngữ cảnh để nhận diện.

Không có finding **không phải chứng minh không có defect**. Cần bổ sung review, test động, security test, kiểm tra cấu hình runtime, threat modeling và validation theo rủi ro.

### 5.3. Bảng phân biệt

| Kết quả | Ý nghĩa | Hành động |
| --- | --- | --- |
| True positive | Finding phản ánh vấn đề thực tế | Ưu tiên xử lý, xác minh sửa và regression |
| False positive | Rule báo nhưng ngữ cảnh chứng minh không áp dụng | Ghi lý do, cân nhắc tinh chỉnh rule hoặc suppression có kiểm soát |
| False negative | Vấn đề có thật nhưng không được công cụ phát hiện | Bổ sung kỹ thuật khác, mở rộng rule/phạm vi và cải tiến test |
| Không có finding | Công cụ không báo trong phạm vi/phân tích đã chạy | Kiểm tra coverage và giới hạn; không kết luận an toàn tuyệt đối |
| Incomplete scan | Quét thiếu file/ngôn ngữ/dependency hoặc bị lỗi | Không dùng kết quả như scan đầy đủ; khắc phục và chạy lại |

### 5.4. Vì sao false positive và false negative xuất hiện?

| Nguyên nhân | Có thể dẫn đến |
| --- | --- |
| Rule quá rộng hoặc chỉ tìm chuỗi | False positive |
| Rule không hiểu framework/wrapper | Cả false positive và false negative |
| Không quét đủ file, ngôn ngữ hoặc dependency | False negative/coverage gap |
| Cấu hình source/sink/sanitizer thiếu hoặc sai | Cả hai |
| Generated code hoặc dynamic behavior | Bỏ sót hoặc báo nhầm |
| Rule set cũ, database advisory cũ | Bỏ sót thông tin mới |
| Suppression quá rộng | False negative về mặt quy trình |
| Build/scan bị timeout nhưng báo cáo không rõ | Kết luận sai rằng đã quét đầy đủ |

Chất lượng công cụ phụ thuộc **rule set, cấu hình, phiên bản, phạm vi, dữ liệu đầu vào và cách con người xử lý kết quả**.

## 6. Đọc finding và ưu tiên xử lý theo rủi ro

Không nên xử lý cảnh báo chỉ theo màu hoặc severity mặc định. Một finding cần được đánh giá trong bối cảnh sản phẩm.

### 6.1. Những yếu tố cần xem

- **Tính khai thác (exploitability):** có thể kích hoạt từ xa không, cần quyền gì, có điều kiện đặc biệt không?
- **Tác động (impact):** có thể làm lộ dữ liệu, thay đổi dữ liệu, thực thi lệnh, gián đoạn hay chỉ ảnh hưởng style?
- **Phơi lộ (exposure):** code có được gọi từ đường truy cập công khai hay chỉ trong tool nội bộ?
- **Reachability:** thành phần bị cảnh báo có thực sự được dùng trong bản build/đường thực thi không?
- **Trust boundary:** dữ liệu đến từ người dùng, đối tác, nội bộ hay nguồn đã xác thực?
- **Biện pháp giảm thiểu:** validation, encoding, permission hoặc sandbox có phù hợp và được kiểm chứng không?
- **Độ chắc chắn:** finding dựa trên đường dữ liệu cụ thể hay pattern có tính suy đoán?
- **Phạm vi:** bao nhiêu service, tenant, phiên bản hoặc loại dữ liệu bị ảnh hưởng?

Severity do công cụ gán là **đầu vào triage**, không phải kết luận cuối. Không được hạ mức một lỗ hổng nghiêm trọng chỉ vì chưa có incident; cũng không nên xem mọi finding Medium là có cùng mức ưu tiên.

### 6.2. Ví dụ ưu tiên dependency có lỗ hổng

Scanner báo một dependency có CVE mức nghiêm trọng. Nhóm cần kiểm tra:

1. Phiên bản nào thực sự được đóng gói trong artifact?
2. Dependency là direct hay transitive?
3. Phiên bản đó có nằm trong dải bị ảnh hưởng theo advisory không?
4. Thành phần vulnerable có được sử dụng trong ứng dụng không?
5. Điều kiện khai thác có tồn tại trong cấu hình và đường gọi thực tế không?
6. Có phiên bản vá hoặc workaround an toàn không?
7. Việc nâng cấp có breaking change cần regression test nào?

Nếu package không nằm trong artifact phát hành, finding có thể không ảnh hưởng release hiện tại nhưng vẫn cần xử lý ở repository hoặc pipeline. Nếu package có thể bị khai thác từ endpoint công khai, mức ưu tiên có thể rất cao. **Không chỉ dựa vào điểm CVSS**; cần kết hợp ngữ cảnh triển khai và chính sách tổ chức.

### 6.3. Phân biệt severity và priority

- **Severity** mô tả mức độ nghiêm trọng của hậu quả khi vấn đề xảy ra.
- **Priority** mô tả thứ tự và thời điểm xử lý theo bối cảnh, nguồn lực và cam kết.

Một lỗi style có severity thấp nhưng có thể được ưu tiên sớm vì sửa rất rẻ trong thay đổi đang mở. Một lỗ hổng nghiêm trọng có thể cần hành động khẩn cấp dù việc sửa phức tạp. Quy tắc phân loại cần được thống nhất trong dự án.

## 7. Ví dụ xuyên suốt: phân tích tĩnh cho tính năng nộp bài

Giả sử nền tảng học trực tuyến có API nhận bài nộp. Hệ thống nhận assignmentId, studentId từ ngữ cảnh xác thực và file metadata; sau đó kiểm tra quyền, ghi bản nộp và trả trạng thái.

### 7.1. Mã giả có nhiều điểm cần kiểm tra

~~~python
def get_submission(db, request, submission_id):
    student_id = request.query["student_id"]
    sql = (
        "SELECT * FROM submissions WHERE id = '"
        + submission_id
        + "' AND student_id = '"
        + student_id
        + "'"
    )
    return db.execute(sql).fetchone()

def submit_file(storage, db, file):
    storage.upload(file)
    db.insert_submission(file.name, status="SUBMITTED")
    return {"status": "SUBMITTED"}
~~~

Đây là ví dụ minh họa rút gọn, không phải code của một dự án thật. Có thể nhận ra một số câu hỏi:

- submission_id và student_id được lấy từ đâu, có tin cậy không?
- Query có ghép input trực tiếp không?
- Quyền xem bài có được kiểm tra phía server theo danh tính đã xác thực không?
- storage.upload có thể thất bại hoặc trả trạng thái chưa hoàn tất không?
- Nếu storage lưu xong nhưng database insert thất bại, hệ thống xử lý tệp mồ côi thế nào?
- Nếu database insert thành công nhưng response mất, retry có tạo bản ghi trùng không?

Một SAST có thể nhận ra nguy cơ SQL injection trong chuỗi query. Một linter/type checker có thể tìm vấn đề kiểu hoặc exception chưa xử lý nếu rule phù hợp. Nhưng các câu hỏi về transaction, quyền nghiệp vụ và trạng thái nhất quán cần thêm review thiết kế và kiểm thử động.

### 7.2. Ví dụ sửa một phần có kiểm soát

~~~python
def get_submission(db, authenticated_student_id, submission_id):
    query = (
        "SELECT * FROM submissions "
        "WHERE id = ? AND student_id = ?"
    )
    return db.execute(
        query,
        (submission_id, authenticated_student_id)
    ).fetchone()
~~~

Đoạn mã minh họa dùng tham số truy vấn và lấy danh tính từ ngữ cảnh xác thực do hệ thống cung cấp. Trong ứng dụng thật cần xác minh:

- authenticated_student_id thực sự được thiết lập từ principal đã xác thực, không phải từ query/body do client tự chọn.
- Driver hỗ trợ placeholder theo đúng cú pháp.
- Nếu giảng viên được xem bài theo lớp, policy tương ứng được kiểm tra rõ.
- Không trả nội dung khi bản ghi không thuộc phạm vi quyền.

Đoạn sửa giảm một nguy cơ, nhưng chưa phải bằng chứng toàn diện rằng endpoint an toàn.

### 7.3. Ma trận finding và phương pháp xác minh

| Phát hiện/câu hỏi | Công cụ có thể hỗ trợ | Kiểm tra bổ sung |
| --- | --- | --- |
| SQL query ghép input | SAST/data-flow rule | Review query, test payload an toàn trong môi trường thử |
| Danh tính lấy từ request | SAST có thể không hiểu trust boundary | Security review và API negative test với hai tài khoản |
| Trả SUBMITTED sau upload | Rule tổng quát có thể không phát hiện | Review trạng thái, integration test storage failure |
| Retry tạo bản nộp trùng | Khó phát hiện bằng lint đơn giản | Test idempotency sau response mất và kiểm tra DB |
| Dependency storage SDK có CVE | SCA | Xác minh artifact, version, reachability và nâng cấp |
| Token sandbox bị commit | Secret scanner | Xác minh/rotate theo quy trình và kiểm tra lịch sử |

### 7.4. Bằng chứng cần có sau khi sửa

Một finding được đánh dấu fixed khi:

1. Mã/cấu hình đã được sửa trong commit xác định.
2. Rule liên quan không còn báo hoặc finding được giải thích theo quy trình nếu vẫn xuất hiện.
3. Review xác nhận giải pháp phù hợp với trust boundary và hợp đồng.
4. Test động liên quan đã chạy với dữ liệu/điều kiện thích hợp.
5. Regression test được bổ sung khi rủi ro có khả năng tái diễn.
6. Báo cáo ghi build, test run và evidence.

Không nên chỉ nhấn Dismiss trong dashboard hoặc xóa dòng cảnh báo khỏi báo cáo.

## 8. Tích hợp phân tích tĩnh vào quy trình phát triển

Phản hồi càng gần thời điểm viết mã càng dễ hiểu và sửa. Tuy nhiên, nếu tất cả công cụ chạy sâu trên mỗi lần lưu file, thời gian phản hồi có thể quá dài. Nên chia tầng theo độ nhanh, chi phí và rủi ro.

### 8.1. Các điểm tích hợp

~~~mermaid
flowchart TD
    A["IDE / lúc viết code"] --> B["Lint, format, type check nhanh"]
    B --> C["Pre-commit / local checks"]
    C --> D["Pull request / CI"]
    D --> E["SAST, SCA, secret, IaC, policy scan"]
    E --> F["Triage finding và quality gate"]
    F --> G["Build artifact / release candidate"]
    G --> H["Kiểm thử động và kiểm tra môi trường"]
    H --> I["Release decision"]
~~~

Một số scan sâu có thể chạy theo lịch hoặc trên artifact trước phát hành. Điều quan trọng là **kết quả gắn với đúng commit, build và dependency graph**; scan trên nhánh khác không đủ làm bằng chứng cho release hiện tại.

### 8.2. Chia quality gate theo mức độ

Ví dụ chính sách minh họa:

| Giai đoạn | Kiểm tra | Phản hồi/điều kiện |
| --- | --- | --- |
| IDE | Format, lint, type | Hiển thị ngay cho người viết |
| Pre-commit | Rule nhanh, secret scan | Chặn lỗi dễ phát hiện trước commit nếu phù hợp |
| Pull request | Lint, type, unit, SAST/SCA theo phạm vi thay đổi | Chặn merge với finding mới nghiêm trọng theo policy |
| Main branch/nightly | Scan sâu hơn, dependency toàn graph, IaC | Tạo backlog và cảnh báo owner |
| Release candidate | Full scan theo phạm vi, artifact/image scan, kiểm tra ngoại lệ | Không phát hành khi điều kiện bắt buộc chưa đạt hoặc chưa có phê duyệt |

Không phải mọi cảnh báo đều nên chặn PR. Một policy có thể:

- Chặn finding Critical/High mới có độ tin cậy cao.
- Cho phép warning style nhưng yêu cầu xử lý theo backlog.
- Không cho phép secret thật trong repository.
- Yêu cầu owner và thời hạn cho suppression.
- Kiểm tra finding mới thay vì bắt đội sửa toàn bộ nợ cũ ngay trong một PR không liên quan.

Chính sách cần rõ để tránh hai cực: chặn mọi thay đổi vì hàng nghìn cảnh báo cũ, hoặc cho qua mọi finding vì pipeline quá nhiều nhiễu.

### 8.3. Baseline: quản lý nợ cũ mà không che lỗi mới

Một repository lâu năm có thể có nhiều finding đã tồn tại. **Baseline** ghi nhận trạng thái hiện tại để nhóm tập trung không tạo thêm vấn đề và xử lý nợ theo kế hoạch.

Nguyên tắc:

1. Ghi snapshot finding, phiên bản công cụ và rule set.
2. Xác định finding mới so với baseline.
3. Không tự động coi finding cũ là an toàn; chúng vẫn có owner/risk nếu cần.
4. Cập nhật baseline có review, không chỉ xóa finding để làm số liệu đẹp.
5. Đặt mục tiêu giảm nợ theo nhóm rủi ro và thời hạn.

Baseline giúp triển khai dần, nhưng không nên biến thành danh sách miễn trừ vĩnh viễn.

## 9. Xử lý finding, suppression và ngoại lệ

### 9.1. Quy trình triage một finding

1. **Xác định:** rule, file, dòng, component, phiên bản và đường đi dữ liệu được báo.
2. **Tái hiện/kiểm tra:** đọc code xung quanh, cấu hình, framework và dependency liên quan.
3. **Đánh giá:** true/false positive, mức độ, khả năng khai thác và tác động.
4. **Quyết định:** sửa ngay, tạo issue, chấp nhận ngoại lệ có kiểm soát, hoặc yêu cầu thêm phân tích.
5. **Sửa và xác minh:** review, chạy scan lại, test động và regression.
6. **Ghi nhận:** owner, thời hạn, evidence, phiên bản và trạng thái cuối.

### 9.2. Khi nào được suppression?

Suppression là cách đánh dấu một finding không cần xử lý theo quy tắc thông thường trong một ngữ cảnh đã giải thích. Nó có thể cần thiết cho false positive hoặc ngoại lệ đã được đánh giá, nhưng phải kiểm soát:

- Lý do cụ thể, không dùng “ignore” hoặc “tool sai” chung chung.
- Phạm vi hẹp: rule, file, dòng hoặc thành phần cần thiết.
- Người phê duyệt/owner theo chính sách.
- Ngày xem xét hoặc thời hạn hết hiệu lực nếu phù hợp.
- Bằng chứng hỗ trợ nhận định.
- Không làm tắt rule cho toàn repository khi chỉ một trường hợp được ngoại lệ.

Ví dụ ghi chú suppression:

~~~text
Finding: SAST-1234
Rule: Untrusted input reaches HTML output
Disposition: Reviewed exception
Reason: Giá trị đã được encode theo ngữ cảnh bởi helper được cấu hình trong rule model;
        test bảo mật và review helper liên kết tại issue nội bộ.
Scope: Chỉ dòng gọi helper đã xác định
Owner: Nhóm thành phần giao diện
Review date: Theo lịch đánh giá chính sách
~~~

Đây là mẫu nội dung, không phải cấu hình suppression của công cụ cụ thể. Không đưa URL nội bộ, dữ liệu nhạy cảm hoặc bí mật vào chú thích nếu kênh không phù hợp.

### 9.3. Suppression không phải sửa lỗi

Khi finding bị suppress:

- Công cụ có thể không báo lại ở vị trí đó.
- Rủi ro có thể vẫn tồn tại.
- Báo cáo cần giữ thông tin ngoại lệ.
- Khi code hoặc framework thay đổi, lý do cũ có thể không còn đúng.

Vì vậy suppression phải được xem xét lại khi có thay đổi lớn hoặc tới hạn review. Với secret thật đã bị lộ, suppression không thay thế thu hồi/rotate credential.

### 9.4. Khi công cụ không thể phân tích

Nếu scanner bỏ qua file, không hỗ trợ ngôn ngữ hoặc timeout, không được ghi “0 finding” như thể đã kiểm tra đầy đủ. Báo cáo cần phân biệt:

- Scan thành công và không có finding.
- Scan thành công có finding.
- Scan một phần hoặc bỏ qua phạm vi.
- Scan thất bại.

Phần bị bỏ qua cần được đánh giá rủi ro và có kế hoạch bổ sung phương pháp khác.

## 10. Giới hạn theo loại vấn đề

Không phải mọi defect đều có biểu hiện tĩnh dễ nhận diện.

| Loại vấn đề | Phân tích tĩnh có thể làm gì? | Cần bổ sung gì? |
| --- | --- | --- |
| Cú pháp/kiểu | Phát hiện lỗi cấu trúc hoặc type mismatch | Build và test theo môi trường |
| Null/undefined | Phân tích khả năng truy cập không an toàn | Unit test và dữ liệu runtime |
| SQL/command injection | Theo luồng source-to-sink, nhận diện pattern nguy hiểm | Security test, review và kiểm tra framework |
| Quyền nghiệp vụ | Tìm một số pattern thiếu auth check nếu được mô hình hóa | Threat modeling, API negative test, review policy |
| Race condition | Một số analyzer có thể tìm mẫu đồng bộ nguy hiểm | Concurrency test, stress/fault test và review thiết kế |
| Hiệu năng | Tìm code smell hoặc độ phức tạp đáng ngờ | Profiling, load test và đo production |
| Sai kết quả nghiệp vụ | Hiếm khi hiểu đủ ý nghĩa để kết luận | Oracle độc lập, unit/integration và validation |
| Sai cấu hình runtime | Quét IaC/config tĩnh trong phạm vi file | Kiểm tra cấu hình hiệu lực, deployment và observability |
| Trải nghiệm khó hiểu | Hầu như không thể suy ra từ code pattern đơn thuần | Usability test và phản hồi người dùng |
| Dependency vulnerability | Đối chiếu package/version với advisory | Kiểm tra artifact, reachability, config và test sau nâng cấp |

### 10.1. Race condition và trạng thái đồng thời

Một rule có thể phát hiện một số cách dùng lock sai hoặc thao tác không an toàn, nhưng nhiều race condition chỉ xuất hiện theo một lịch xen kẽ cụ thể giữa thread, request hoặc dịch vụ. Static analysis không thể luôn mô phỏng đầy đủ lịch thực thi và trạng thái phân tán.

Với chức năng giữ chỗ lớp học, cần kiểm tra:

- Bất biến sức chứa.
- Cơ chế transaction/locking/atomic update.
- Test hai yêu cầu tranh chỗ cuối.
- Kiểm tra trạng thái cuối trong database.
- Khả năng retry và phục hồi khi timeout.

### 10.2. Logic nghiệp vụ và oracle

Giả sử code có:

~~~python
if submitted_at <= deadline:
    accept_submission()
~~~

Static analyzer có thể xác nhận cú pháp và kiểu, nhưng không biết:

- submitted_at là thời điểm client hay server ghi nhận?
- deadline ở timezone nào?
- Đúng mốc deadline có được chấp nhận không?
- Đồng hồ có đồng bộ không?
- Người dùng thuộc nhóm được gia hạn không?

Những câu hỏi cần yêu cầu, review và test với oracle đã được phê duyệt. Code hoàn toàn hợp lệ về mặt cú pháp vẫn có thể sai nghiệp vụ.

## 11. Chọn công cụ và cấu hình quy tắc phù hợp

### 11.1. Đánh giá trước khi đưa công cụ vào dự án

Hãy hỏi:

- Công cụ hỗ trợ ngôn ngữ, framework, build system và phiên bản nào?
- Nó phân tích source, bytecode, dependency, image hay IaC?
- Rule set bao gồm loại lỗi nào; có thể tùy chỉnh source/sink/sanitizer không?
- Có thể chạy trong IDE/CI và trả kết quả theo commit không?
- Cách tính severity/confidence và xử lý false positive ra sao?
- Có dữ liệu nào được gửi ra dịch vụ bên ngoài? Có yêu cầu bảo mật nào?
- Thời gian chạy, chi phí, license và bảo trì thế nào?
- Có thể xuất report machine-readable và liên kết issue không?

Thử công cụ trên một tập mã đại diện, bao gồm ví dụ có vấn đề đã biết và ví dụ an toàn tương ứng. Đánh giá **precision** (trong các finding được báo, bao nhiêu thực sự có ích) và **recall** (trong các vấn đề đã biết, bao nhiêu được phát hiện) nếu có bộ dữ liệu phù hợp. Không nên chỉ dựa vào số lượng finding.

### 11.2. Chọn rule theo rủi ro và khả năng hành động

Một rule có giá trị khi:

- Nhắm tới defect hoặc rủi ro có ý nghĩa.
- Có độ chính xác đủ để người nhận xử lý.
- Có hướng sửa hoặc bước điều tra rõ.
- Phù hợp ngôn ngữ/framework của dự án.
- Có thể áp dụng nhất quán.

Rule style có thể là warning; rule secret thật hoặc nguy cơ injection có thể chặn merge theo policy. Tuy nhiên, severity phải được thống nhất và có cơ chế xử lý ngoại lệ.

### 11.3. Rule tùy chỉnh và quy ước nội bộ

Nhóm có thể tạo rule để kiểm tra:

- Không gọi trực tiếp một API đã deprecated.
- Các endpoint ghi dữ liệu phải kiểm tra quyền ở lớp phù hợp.
- Không dùng logger ghi payload chứa trường nhạy cảm.
- Các thao tác tiền tệ phải dùng kiểu/utility đã chuẩn hóa.
- Module giao diện không truy cập trực tiếp database.

Rule nội bộ cần có tài liệu:

1. Vấn đề/rủi ro mà rule nhằm giảm.
2. Phạm vi và pattern được kiểm tra.
3. Ví dụ hợp lệ và không hợp lệ.
4. False positive đã biết và ngoại lệ được phép.
5. Severity, remediation và owner.
6. Test cho chính rule để tránh rule thay đổi gây cảnh báo sai.

Một rule nghiệp vụ quá rộng có thể tạo false positive lớn nếu không hiểu kiến trúc. Nên bắt đầu bằng phạm vi hẹp, thử trên code đại diện và mở rộng có kiểm soát.

## 12. Đo chất lượng của hoạt động phân tích tĩnh

Số finding tăng không nhất thiết nghĩa code xấu hơn; có thể rule set mới phát hiện tốt hơn. Số finding giảm không nhất thiết nghĩa chất lượng tăng; có thể phạm vi scan bị thu hẹp hoặc suppression tăng.

| Chỉ số | Ý nghĩa | Cẩn trọng |
| --- | --- | --- |
| **Scan coverage** | Tỷ lệ file/ngôn ngữ/component thuộc phạm vi đã được phân tích | Cần định nghĩa mẫu số và phần bị bỏ qua |
| **New findings** | Finding mới so với baseline | Phải phân biệt rule mới và lỗi mới |
| **Confirmed true positive** | Finding được xác nhận là vấn đề thực tế | Cần quy trình phân loại nhất quán |
| **False positive rate** | Tỷ lệ finding bị xác định là cảnh báo nhầm trong mẫu đã review | Phụ thuộc cách lấy mẫu và định nghĩa |
| **Time to remediate** | Thời gian từ phát hiện tới xác minh sửa | Không khuyến khích đóng issue mà chưa kiểm chứng |
| **Suppression count/age** | Số và tuổi ngoại lệ | Tăng nhanh có thể cho thấy rule hoặc quy trình có vấn đề |
| **Rule failure/scan failure** | Công cụ không chạy hoặc không hoàn tất | Không được xem là scan sạch |
| **Recurrence rate** | Vấn đề cùng loại tái xuất hiện sau sửa | Cho thấy thiếu regression hoặc rule chưa hiệu quả |

### 12.1. Ví dụ báo cáo có ngữ cảnh

Yếu:

> “Scan có 0 critical, 3 high, 50 low.”

Tốt hơn:

> “Commit X được quét bằng phiên bản scanner Y và rule set Z. Source và dependency trong phạm vi đã phân tích; thư mục generated A bị loại theo cấu hình. Có 3 finding High mới: 1 đã xác minh, 1 đang điều tra reachability, 1 được đánh giá false positive với suppression giới hạn và owner. Không có scan error; các test động về quyền và luồng lưu dữ liệu vẫn được yêu cầu trong kế hoạch.”

Báo cáo thứ hai giúp người ra quyết định hiểu phạm vi, trạng thái và phần bằng chứng còn thiếu.

## 13. Quy trình xử lý finding từ phát hiện tới đóng

### Bước 1 – Nhận và xác định phạm vi

Ghi tool/version, rule ID, file, dòng, commit, component và phạm vi scan. Kiểm tra finding có thuộc code/artifact đang phát hành không.

### Bước 2 – Đọc ngữ cảnh

Xem code trước/sau, call graph hoặc data flow nếu có; đọc hợp đồng, framework và cấu hình. Xác minh input có tin cậy không, sink có thực sự nhạy cảm không, sanitizer/authorization có tồn tại và được áp dụng đúng không.

### Bước 3 – Phân loại và ưu tiên

Xác định true/false positive, độ chắc chắn, khả năng khai thác, tác động và phạm vi. Nếu chưa đủ bằng chứng, giữ trạng thái investigating thay vì gán kết luận.

### Bước 4 – Quyết định hành động

- Sửa ngay nếu rủi ro cao và có cách khắc phục rõ.
- Tạo issue có owner và hạn nếu cần thay đổi lớn.
- Tinh chỉnh rule nếu pattern tạo cảnh báo sai có hệ thống.
- Suppress hẹp nếu có căn cứ và phê duyệt.
- Mở rộng kiểm tra động hoặc review chuyên sâu nếu công cụ không đủ.

### Bước 5 – Xác minh sau sửa

Chạy lại đúng scanner/rule trên commit sửa; review diff; chạy test liên quan; kiểm tra dependency/artifact nếu có; xác nhận không tạo regression.

### Bước 6 – Đóng và học hỏi

Ghi trạng thái, evidence, người xác nhận, phiên bản và lý do. Nếu lỗi có khả năng tái diễn, thêm test, rule hoặc checklist ở vị trí phù hợp.

~~~mermaid
flowchart TD
    A["Static scan finding"] --> B["Kiểm tra phạm vi và ngữ cảnh"]
    B --> C{"Vấn đề có thật?"}
    C -- "Có" --> D["Đánh giá rủi ro và ưu tiên"]
    D --> E["Sửa / tạo issue / giảm thiểu"]
    E --> F["Scan lại + review + test động"]
    F --> G{"Đã xác minh?"}
    G -- "Chưa" --> E
    G -- "Rồi" --> H["Đóng finding và cập nhật regression"]
    C -- "Không / chưa đủ bằng chứng" --> I["Điều tra thêm hoặc suppression có kiểm soát"]
    I --> J["Ghi lý do, phạm vi, owner, thời hạn"]
~~~

## 14. Bài tập thực hành: đánh giá kết quả scan của API nộp bài

Một nhóm phát triển API nộp bài nhận báo cáo scan:

| ID | Finding | Thông tin ban đầu |
| --- | --- | --- |
| F-01 | Potential SQL injection | Query ghép submissionId từ request vào SQL |
| F-02 | Possible hardcoded secret | Một chuỗi trong test fixture giống token |
| F-03 | Dependency advisory | Package X có phiên bản nằm trong dải bị ảnh hưởng theo advisory |
| F-04 | Potential missing authorization | Công cụ không thấy kiểm tra quyền trước khi gọi repository |
| F-05 | Unused variable | Biến debugLabel được khai báo nhưng không dùng |
| F-06 | Scan incomplete | Thư mục adapter được viết bằng ngôn ngữ chưa được scanner hỗ trợ |

Sau khi review ban đầu:

- F-01 xác nhận query có ghép chuỗi và input không được parameterize.
- F-02 là token giả trong fixture, không có quyền truy cập thật.
- F-03 package có trong artifact nhưng nhóm chưa xác định code path có gọi phần bị ảnh hưởng hay không.
- F-04 quyền được kiểm tra trong middleware tùy chỉnh mà scanner chưa được cấu hình để nhận diện.
- F-05 biến thực sự không dùng.
- F-06 chứa adapter xử lý callback lưu trữ, có rủi ro ảnh hưởng trạng thái bản nộp.

### Câu hỏi

1. Phân loại từng finding: true positive, false positive, cần điều tra thêm hay coverage gap.
2. Finding nào cần ưu tiên xử lý trước? Giải thích theo tác động và khả năng khai thác.
3. Có thể đóng F-04 là false positive ngay không? Cần bằng chứng gì?
4. F-06 ảnh hưởng thế nào tới kết luận “scan sạch”?
5. Đề xuất test động hoặc review bổ sung cho F-01, F-04 và F-06.
6. Nếu F-02 là token giả, nhóm nên xử lý finding ra sao? Nếu token thật đã bị commit thì sao?

### Lời giải định hướng

**1. Phân loại:**

| ID | Phân loại | Lý do |
| --- | --- | --- |
| F-01 | True positive | Input không tin cậy đi vào SQL bằng ghép chuỗi; cần sửa và kiểm tra lại |
| F-02 | False positive theo thông tin hiện có | Chuỗi là token giả; cần ghi bằng chứng và suppression hẹp nếu công cụ tiếp tục báo |
| F-03 | Cần điều tra thêm | Package nằm trong artifact và phiên bản bị ảnh hưởng, nhưng reachability và điều kiện khai thác chưa rõ |
| F-04 | Chưa đủ bằng chứng để kết luận | Middleware có thể thực thi quyền, nhưng cần xác minh đúng route, thứ tự middleware và mọi đường truy cập |
| F-05 | Finding hợp lệ về style/maintainability | Có thể dọn biến; mức ưu tiên thường thấp hơn rủi ro bảo mật |
| F-06 | Coverage gap/scan incomplete | Adapter quan trọng không được phân tích; không thể gọi kết quả là scan đầy đủ |

**2. Ưu tiên:** F-01 cần sửa sớm vì có đường dữ liệu tới SQL. F-03 cần triage theo mức advisory, artifact, reachability, exposure và phương án nâng cấp. F-04 cần xác minh quyền vì có thể ảnh hưởng dữ liệu học viên. F-06 cần bổ sung phương pháp kiểm tra adapter, nhất là vì nó xử lý callback trạng thái bản nộp. F-05 thường thấp hơn. Thứ tự chính xác phụ thuộc thang severity và chính sách của tổ chức.

**3. F-04 chưa thể đóng chỉ vì có middleware.** Cần kiểm tra middleware được gắn cho mọi route liên quan, thứ tự chạy trước repository, danh tính được lấy từ principal đã xác thực, kiểm tra ownership/role đúng và không có đường gọi khác bỏ qua middleware. Bổ sung API negative test với hai học viên và vai trò giảng viên khác lớp.

**4. F-06:** scan không bao phủ adapter có nghĩa phạm vi phân tích thiếu. Báo cáo phải ghi incomplete/unsupported language; không được kết luận “không có vấn đề”. Cần review thủ công, contract/integration test và có thể dùng công cụ phù hợp ngôn ngữ đó.

**5. Kiểm tra bổ sung:**

- F-01: parameterized query, test input đặc biệt trong môi trường thử, xác minh không thay đổi cấu trúc truy vấn ngoài ý muốn.
- F-04: test truy cập trái quyền, test ownership, review middleware và đường gọi trực tiếp.
- F-06: mô phỏng callback thành công/thất bại/timeout/đến trễ; xác minh trạng thái và bản ghi cuối; review xử lý chữ ký/xác thực callback nếu có.

**6. F-02:** nếu token giả, ghi rõ nguồn fixture, giá trị không có quyền và suppression đúng phạm vi; cân nhắc đổi mẫu fixture để scanner không nhầm. Nếu token thật đã commit, không chỉ xóa khỏi file: cần xử lý như secret exposure, thu hồi/rotate theo quy trình, đánh giá phạm vi truy cập và kiểm tra lịch sử/artifact.

## 15. Checklist sử dụng phân tích tĩnh có trách nhiệm

### Phạm vi và cấu hình

- [ ] Scanner hỗ trợ ngôn ngữ, framework, build và phiên bản dự án?
- [ ] Source, dependency, IaC, container và file quan trọng nằm trong phạm vi?
- [ ] Rule set và cấu hình source/sink/sanitizer được version?
- [ ] Báo cáo nêu file bị bỏ qua, ngôn ngữ không hỗ trợ, timeout và lỗi scan?
- [ ] Kết quả gắn với commit, build và artifact cụ thể?

### Triage finding

- [ ] Đã đọc code/config và ngữ cảnh xung quanh finding?
- [ ] Đã phân biệt finding thật, false positive, false negative risk và coverage gap?
- [ ] Severity được xem cùng khả năng khai thác, impact, exposure và reachability?
- [ ] Finding có owner, quyết định và thời hạn xử lý?
- [ ] Suppression có lý do, phạm vi hẹp, bằng chứng và ngày xem xét?

### Xác minh

- [ ] Finding quan trọng đã được sửa và scan lại?
- [ ] Có review và test động phù hợp để xác minh hành vi?
- [ ] Dependency/artifact thực tế đã được kiểm tra?
- [ ] Secret thật đã được thu hồi/rotate theo quy trình, không chỉ xóa khỏi file?
- [ ] Regression hoặc rule mới được bổ sung khi cần?

### Chất lượng quy trình

- [ ] Quality gate chặn đúng loại rủi ro, không chặn tùy tiện mọi warning?
- [ ] Baseline không biến finding cũ thành miễn trừ vĩnh viễn?
- [ ] Rule tùy chỉnh có ví dụ hợp lệ/không hợp lệ và được kiểm thử?
- [ ] Báo cáo nêu giới hạn scan và phần bằng chứng còn thiếu?
- [ ] Nhóm định kỳ xem false positive, finding tái diễn và suppression quá hạn?

**Ghi nhớ:** phân tích tĩnh giúp phát hiện sớm những mẫu sai và rủi ro có thể nhận diện từ mã, dependency và cấu hình trước khi ứng dụng chạy. Giá trị của nó phụ thuộc vào **phạm vi scan, rule set, cấu hình, chất lượng finding và cách con người xử lý**. Một finding cần được điều tra trong ngữ cảnh; một scan không có finding vẫn có thể bỏ sót vấn đề. Hãy kết hợp công cụ với review, kiểm thử động, kiểm thử bảo mật, validation và quan sát vận hành để tạo bằng chứng chất lượng đáng tin.
