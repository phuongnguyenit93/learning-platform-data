# Undocumented parameter

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Giải thích undocumented parameter trong API là gì và vì sao chúng xuất hiện.
- Phân biệt tham số được tài liệu hóa, tham số nội bộ, tham số lỗi thời và tham số chưa xác minh.
- Tìm dấu vết tham số từ OpenAPI, mã nguồn, SDK, log, cấu hình gateway và lưu lượng được phép quan sát.
- Xác minh hành vi tham số trong môi trường và phạm vi đã được phê duyệt.
- Đánh giá rủi ro về phân quyền, lộ dữ liệu, thay đổi trạng thái, lạm dụng tài nguyên và tương thích.
- Lập danh mục tham số có owner, kiểu dữ liệu, quyền sử dụng, mặc định và bằng chứng.
- Đề xuất biện pháp kiểm soát để giảm hành vi ẩn, tham số thừa và sai lệch giữa tài liệu với triển khai.

## 1. Undocumented parameter là gì?

**Undocumented parameter (tham số không được tài liệu hóa)** là tham số mà một API hoặc dịch vụ có thể nhận, xử lý hoặc phản hồi theo một cách nhất định nhưng không được mô tả đầy đủ trong tài liệu API chính thức đang áp dụng.

Tham số có thể nằm trong:

- Query string của URL.
- Path parameter trong đường dẫn.
- Header của HTTP.
- Cookie hoặc thông tin phiên.
- Body của request, thường ở dạng JSON, form hoặc multipart.
- Thông điệp gửi qua webhook, queue hoặc giao thức tích hợp.

Ví dụ, tài liệu API chỉ mô tả endpoint tìm kiếm với tham số **q** và **page**, nhưng triển khai còn nhận **sort**, **includeArchived** hoặc **debug**. Những tham số bổ sung này có thể là chức năng hợp lệ chưa được cập nhật tài liệu, tùy chọn nội bộ, phần còn sót từ phiên bản cũ hoặc một lỗi thiết kế.

Việc API chấp nhận một tham số chưa được ghi trong tài liệu không tự động chứng minh có lỗ hổng. Cần xác định tham số có thực sự ảnh hưởng tới xử lý hay chỉ bị bỏ qua, ai được phép sử dụng, tác động của nó và liệu hành vi đó có được chủ sở hữu chấp thuận hay không.

## 2. Vì sao tham số không được tài liệu hóa xuất hiện?

### 2.1. Tài liệu và triển khai không đồng bộ

API có thể được cập nhật nhiều lần nhưng OpenAPI specification, tài liệu dành cho nhà phát triển hoặc cổng developer portal không được cập nhật cùng lúc. Một tham số mới được thêm để hỗ trợ tính năng có thể tồn tại trong production mà không xuất hiện trong tài liệu.

### 2.2. Tham số phục vụ nội bộ

Nhóm phát triển có thể thêm tham số cho mục đích kiểm thử, vận hành hoặc hỗ trợ, ví dụ bật thông tin chẩn đoán, chọn tenant, điều chỉnh mức log hoặc chuyển sang chế độ thử nghiệm.

Nếu tham số nội bộ vẫn có thể được gọi từ client công khai, tổ chức cần đánh giá lại ranh giới tin cậy và cơ chế kiểm soát. Không nên dựa vào việc người dùng không biết tên tham số để bảo vệ chức năng nhạy cảm.

### 2.3. Tương thích ngược và tham số lỗi thời

Một API có thể tiếp tục hỗ trợ tham số của phiên bản cũ để tránh làm hỏng client hiện hữu. Tham số này có thể không còn được tài liệu mới nhắc tới nhưng vẫn tác động tới logic xử lý.

Tham số lỗi thời cần có owner, thời hạn ngừng hỗ trợ và kế hoạch chuyển đổi. Nếu không, tổ chức khó biết client nào còn phụ thuộc và khó loại bỏ hành vi cũ an toàn.

### 2.4. Khác biệt giữa các client

Web frontend, mobile app, SDK, ứng dụng đối tác và tác vụ nội bộ có thể gửi các bộ tham số khác nhau. Tài liệu công khai thường chỉ mô tả một luồng chính, trong khi client nội bộ dùng thêm trường hoặc header phục vụ chức năng riêng.

Cần phân biệt tham số do client gửi với giá trị được gateway hoặc backend thêm vào. Một header nội bộ chỉ đáng tin khi được tạo hoặc xác thực qua ranh giới tin cậy phù hợp.

### 2.5. Framework và thư viện tự động xử lý trường

Một số framework có cơ chế binding dữ liệu, filter, pagination, sort hoặc serialization tự động. Trường chưa được mô tả có thể vẫn được nhận vào object hoặc ảnh hưởng tới truy vấn nếu cấu hình quá rộng.

Cần hiểu hành vi của framework và kiểm soát rõ trường nào được phép nhận từ client.

### 2.6. Thiếu quản trị vòng đời API

API có thể được triển khai nhanh, sao chép từ service khác hoặc mở endpoint thử nghiệm rồi quên loại bỏ. Thiếu quy trình review schema, versioning và kiểm thử contract khiến tham số ẩn tồn tại lâu dài.

## 3. Phân loại tham số và trạng thái xác minh

Không nên gộp mọi tham số chưa có trong tài liệu thành một nhóm. Hãy phân loại theo nguồn gốc, hành vi và trạng thái quản lý.

| Loại | Ý nghĩa | Cách xử lý |
|---|---|---|
| Documented parameter | Được mô tả trong schema hoặc tài liệu hiện hành | Kiểm tra kiểu, quyền, giới hạn và hành vi |
| Undocumented but supported | Triển khai có hỗ trợ nhưng tài liệu chưa cập nhật | Xác nhận owner, mục đích và bổ sung tài liệu |
| Internal parameter | Chỉ dành cho service hoặc client nội bộ được xác thực | Kiểm tra ranh giới tin cậy và quyền gọi |
| Deprecated parameter | Đang được duy trì để tương thích nhưng có kế hoạch loại bỏ | Ghi thời hạn và theo dõi client còn sử dụng |
| Ignored parameter | Request có trường nhưng hệ thống bỏ qua | Ghi nhận để tránh hiểu nhầm; cân nhắc từ chối trường lạ |
| Unknown parameter | Chưa rõ hệ thống xử lý hay ai sở hữu | Giữ trạng thái pending, xác minh có kiểm soát |
| Unsafe parameter | Có hành vi gây tác động ngoài thiết kế hoặc vượt quyền | Xử lý theo quy trình phát hiện và khắc phục |

Một tham số có thể chuyển trạng thái theo thời gian. Ví dụ, một tham số chưa xác minh có thể được xác nhận là chức năng nội bộ hợp lệ; sau đó được công bố trong schema hoặc loại bỏ.

## 4. Tham số có thể xuất hiện ở đâu?

### 4.1. Query parameter

Query parameter nằm sau dấu hỏi trong URL và thường dùng cho tìm kiếm, lọc, phân trang hoặc tùy chọn hiển thị.

Ví dụ minh họa:

~~~http
GET /v1/orders?q=invoice&page=2 HTTP/1.1
Host: api.example.test
~~~

Một endpoint có thể nhận thêm các tùy chọn như sort, fields hoặc include. Cần kiểm tra danh sách cho phép, kiểu dữ liệu, giới hạn và quyền truy cập trên dữ liệu trả về.

### 4.2. Path parameter

Path parameter xác định tài nguyên hoặc đối tượng trong đường dẫn.

~~~http
GET /v1/accounts/12345/orders HTTP/1.1
Host: api.example.test
~~~

Cần phân biệt ID tài nguyên với quyền truy cập. Biết hoặc thay đổi một định danh không được phép làm người dùng truy cập dữ liệu của tenant khác.

### 4.3. Header parameter

Header có thể mang thông tin phiên bản, định dạng, ngôn ngữ, tenant hoặc request tracing. Một số header được gateway thêm vào khi chuyển request tới backend.

Ví dụ header như **X-Request-ID** phục vụ theo dõi yêu cầu. Header mang tenant hoặc danh tính nội bộ phải được tạo, ghi đè hoặc xác minh ở ranh giới tin cậy; không được tin trực tiếp giá trị do client không tin cậy gửi lên.

### 4.4. Body parameter

JSON body hoặc form data có thể chứa nhiều trường hơn schema công khai.

~~~http
POST /v1/profile HTTP/1.1
Host: api.example.test
Content-Type: application/json

{
  "displayName": "An",
  "locale": "vi-VN"
}
~~~

Các trường bổ sung có thể bị bỏ qua, được binding tự động hoặc làm thay đổi thuộc tính của object. Đặc biệt cần chú ý các trường liên quan tới role, owner, tenant, trạng thái tài khoản, giá, quyền và metadata nội bộ.

### 4.5. Cookie và session metadata

Cookie thường được dùng cho session, tùy chọn giao diện hoặc trạng thái client. Không nên dùng cookie do client kiểm soát làm căn cứ cấp quyền nếu không có chữ ký hoặc cơ chế xác minh thích hợp.

### 4.6. Tham số trong webhook và thông điệp tích hợp

Webhook, message queue và event payload cũng có thể chứa trường chưa được tài liệu hóa. Các trường này có thể ảnh hưởng tới consumer, workflow hoặc hệ thống phía sau. Cần kiểm soát schema và xác thực nguồn gửi.

## 5. Tại sao undocumented parameter quan trọng với API attack surface?

### 5.1. Mở rộng hành vi có thể gọi

Một tham số không được công bố có thể kích hoạt chức năng chưa được tính đến trong threat model hoặc kiểm thử contract. Nếu chức năng đó nhạy cảm, nó tạo thêm bề mặt tương tác cần được quản lý.

### 5.2. Sai lệch giữa kỳ vọng và thực thi

Client, tester và owner có thể dựa vào tài liệu để hiểu API. Nếu backend xử lý thêm trường ngoài schema, hành vi thực tế khác với hợp đồng đã công bố. Sai lệch này gây khó khăn cho review, giám sát và ứng phó sự cố.

### 5.3. Nguy cơ phân quyền không đầy đủ

Một trường như **ownerId**, **tenantId**, **role** hoặc **isPrivileged** có thể bị binding vào object mà không có kiểm tra quyền thích hợp. Đây là dạng rủi ro thường liên quan tới mass assignment hoặc broken object property level authorization.

### 5.4. Lộ dữ liệu ngoài dự kiến

Tham số như **include**, **fields**, **expand** hoặc tùy chọn debug có thể khiến response trả thêm dữ liệu nội bộ, metadata hoặc thuộc tính không cần thiết. Cần kiểm soát quyền ở cấp trường và dữ liệu.

### 5.5. Lạm dụng tài nguyên

Tham số điều khiển page size, depth, số lượng bản ghi, sort, filter hoặc mức mở rộng dữ liệu có thể làm truy vấn tốn tài nguyên. Giá trị mặc định và giới hạn tối đa cần được xác định rõ.

### 5.6. Tương thích và vận hành khó kiểm soát

Tham số ẩn có thể được client cũ sử dụng mà đội API không biết. Xóa hoặc thay đổi nó đột ngột có thể gây lỗi tích hợp; giữ nó mãi có thể duy trì hành vi không an toàn.

## 6. Nguồn phát hiện undocumented parameter

Discovery nên kết hợp tài liệu, mã nguồn, cấu hình, client và dữ liệu vận hành được phép truy cập.

| Nguồn | Có thể tìm thấy | Giới hạn |
|---|---|---|
| OpenAPI/Swagger | Schema, query, path, header và body fields | Có thể cũ hoặc thiếu endpoint |
| API gateway configuration | Route, policy, rewrite và header | Có thể chỉ phản ánh lớp gateway |
| Source code và DTO | Trường được binding, validation và xử lý | Cần xác định đúng phiên bản triển khai |
| SDK và client library | Tham số client thực sự gửi | Có thể chứa tham số của phiên bản cũ |
| Web/mobile application | Request do ứng dụng chính thức tạo | Chỉ phản ánh các luồng đã quan sát |
| Test và contract suite | Payload, edge case và kỳ vọng | Có thể không bao phủ mọi chức năng |
| Application logs | Tham số xuất hiện trong request | Cần bảo vệ dữ liệu nhạy cảm và quyền truy cập log |
| API analytics/APM | Tần suất, client và endpoint | Có thể lược bỏ hoặc che giá trị |
| Webhook/event schema | Trường trong thông điệp tích hợp | Cần kiểm tra từng producer và consumer |
| Ticket và change history | Lý do thêm tham số và owner | Thông tin có thể không đầy đủ |

Không có nguồn đơn lẻ nào bảo đảm danh sách hoàn chỉnh. Hãy đối chiếu schema, code ở phiên bản đang chạy và request thực tế được phép quan sát.

## 7. Quy trình khám phá có kiểm soát

### Bước 1: Xác nhận phạm vi và phiên bản

Ghi rõ API, hostname, môi trường, version, tenant kiểm thử, tài khoản, nguồn request và phương pháp được phê duyệt.

Không suy rộng quyền kiểm thử từ một endpoint sang toàn bộ hostname, API gateway hoặc hệ thống phía sau.

### Bước 2: Thu thập schema hiện hành

Lấy OpenAPI specification, API catalog, tài liệu endpoint và version đang triển khai. Ghi lại thời điểm, nguồn và commit hoặc release liên quan.

### Bước 3: Thu thập tham số từ client chính thức

Rà soát SDK, frontend, mobile app, integration client và test suite. Với traffic, chỉ sử dụng dữ liệu được phép truy cập và đã được xử lý phù hợp với chính sách riêng tư.

### Bước 4: Đối chiếu với triển khai

Kiểm tra route handler, DTO, validation, serializer, query builder, middleware và gateway policy trong phiên bản tương ứng. Xác định trường nào được nhận, trường nào được sử dụng và trường nào bị bỏ qua.

### Bước 5: Tạo danh sách tham số ứng viên

Với mỗi tham số, ghi vị trí, kiểu, nguồn phát hiện, endpoint, phiên bản, mục đích dự kiến và mức độ tin cậy. Không gọi tham số là lỗ hổng chỉ vì nó không có trong tài liệu.

### Bước 6: Xác minh hành vi an toàn

Ưu tiên môi trường test hoặc staging có dữ liệu giả lập. Dùng giá trị hợp lệ, vô hại và tài khoản được cấp. Kiểm tra phản hồi, log và trạng thái trước/sau mà không truy cập dữ liệu của người khác hoặc gây thay đổi không được phép.

### Bước 7: Xác nhận với owner

Đội phát triển hoặc owner API xác nhận mục đích, quyền sử dụng, client phụ thuộc và kế hoạch tài liệu hóa hoặc loại bỏ.

### Bước 8: Ghi kết quả và giao xử lý

Phân loại tham số, đánh giá rủi ro, chỉ định owner, thời hạn và cách xác minh sau khắc phục.

## 8. Xác minh tham số mà không gây tác động không cần thiết

Việc xác minh phải trả lời được: tham số có được nhận không, có ảnh hưởng tới xử lý không, ai được dùng và tác động có đúng thiết kế không?

### 8.1. So sánh với request cơ sở

Trong môi trường được phê duyệt, tạo một request cơ sở chỉ dùng tham số được tài liệu hóa. Ghi lại response code, schema response, thời gian xử lý và trạng thái dữ liệu thử nghiệm.

Sau đó thay đổi từng tham số ứng viên một cách độc lập. Cách này giúp xác định tham số nào tạo khác biệt và tránh nhầm lẫn khi nhiều biến thay đổi cùng lúc.

### 8.2. Dùng giá trị vô hại

Ưu tiên giá trị hợp lệ, giới hạn và không chứa dữ liệu nhạy cảm. Không dùng payload gây lỗi, lệnh hệ thống, biểu thức truy cập dữ liệu hoặc giá trị có thể làm thay đổi quyền trong môi trường production.

Nếu cần xác minh trường nhạy cảm như role hoặc tenant, dùng fixture và tài khoản thử nghiệm do owner chuẩn bị.

### 8.3. Kiểm tra hành vi và side effect

Quan sát:

- API có chấp nhận hay từ chối trường?
- Response có thay đổi theo cách được dự kiến không?
- Trường có xuất hiện trong object hoặc dữ liệu lưu trữ không?
- Có tạo side effect hoặc tác vụ nền không?
- Có log hoặc audit event tương ứng không?
- Có kiểm tra quyền ở server side không?

Không kết luận một trường được hỗ trợ chỉ dựa vào HTTP 200. Cần xem response, trạng thái và hành vi thực tế.

### 8.4. Tránh dò đoán hàng loạt

Không brute force tên tham số hoặc gửi payload hàng loạt tới production. Phương pháp này có thể gây tải, tạo log nhiễu, kích hoạt chức năng không mong muốn hoặc ảnh hưởng dữ liệu.

Nếu cần kiểm tra độ bao phủ, dùng schema, source code, test suite và dữ liệu quan sát đã được phê duyệt; thiết kế thử nghiệm giới hạn trong môi trường an toàn.

## 9. Các dấu hiệu cần chú ý

Một tham số cần được xem xét kỹ khi nó có một hoặc nhiều đặc điểm sau:

- Không có trong schema hiện hành nhưng được backend xử lý.
- Chỉ xuất hiện trong client nội bộ hoặc một phiên bản cũ.
- Có tên gợi ý quyền, tenant, owner, role hoặc trạng thái đặc quyền.
- Làm thay đổi tập dữ liệu, trường trả về hoặc phạm vi bản ghi.
- Bật debug, verbose output hoặc chế độ thử nghiệm.
- Điều khiển URL, host, callback hoặc nguồn dữ liệu bên ngoài.
- Tăng giới hạn truy vấn, độ sâu hoặc số lượng bản ghi.
- Có thể ghi đè giá trị do server quản lý.
- Không có validation, audit hoặc owner rõ ràng.
- Hoạt động khác nhau giữa gateway và backend.

Tên tham số chỉ là manh mối. Phải xác minh hành vi thực tế và quyền sử dụng trước khi phân loại.

## 10. Rủi ro bảo mật thường liên quan

### 10.1. Mass assignment

Mass assignment xảy ra khi ứng dụng gán trực tiếp nhiều trường từ request vào object hoặc model mà không giới hạn danh sách trường được phép.

Ví dụ, endpoint cập nhật hồ sơ chỉ cần nhận **displayName**, nhưng object binding rộng có thể nhận thêm trường quản trị như **accountStatus** hoặc **role**. Nếu backend không kiểm soát trường có thể thay đổi, người dùng có thể tác động tới thuộc tính ngoài nhiệm vụ.

Biện pháp kiểm soát:

- Dùng DTO riêng cho từng thao tác.
- Allowlist trường được phép ghi.
- Tách trường do client quản lý khỏi trường do server quản lý.
- Kiểm tra quyền theo đối tượng và thuộc tính.
- Có test xác nhận trường không được phép bị từ chối hoặc bỏ qua an toàn.

### 10.2. Broken object property level authorization

API có thể cho phép người dùng đọc hoặc sửa một thuộc tính mà họ không được phép truy cập, dù họ có quyền gọi endpoint nói chung.

Cần kiểm tra quyền ở cấp trường và đối tượng, bao gồm response serialization và update operation. Không chỉ kiểm tra quyền truy cập endpoint.

### 10.3. Excessive data exposure

Một tham số mở rộng dữ liệu hoặc chọn trường có thể làm lộ thuộc tính nội bộ. Backend cần tạo response theo schema và quyền của caller thay vì trả toàn bộ object rồi dựa vào frontend ẩn trường.

### 10.4. Broken function level authorization

Tham số hoặc route chưa được công bố có thể kích hoạt chức năng quản trị. Mỗi chức năng phải có kiểm tra quyền server side; không dựa vào việc client chính thức không hiển thị nút hoặc không gửi trường.

### 10.5. Server-side request forgery và URL fetching

Một tham số nhận URL hoặc hostname để backend truy xuất tài nguyên cần được kiểm soát nghiêm ngặt. Chỉ cho phép đích hợp lệ theo nghiệp vụ, kiểm tra DNS và địa chỉ sau phân giải, hạn chế redirect, chặn mạng nội bộ và cloud metadata theo kiến trúc, đồng thời đặt giới hạn thời gian và kích thước phản hồi.

Không dùng một tham số URL chưa xác minh để thử truy cập hệ thống nội bộ. Việc đánh giá cần được thực hiện bằng fixture và đích kiểm thử do owner cung cấp.

### 10.6. Resource exhaustion

Tham số page size, depth, filter, sort hoặc export có thể làm truy vấn tốn tài nguyên. Cần có giá trị mặc định, giới hạn tối đa, timeout, quota và giám sát.

### 10.7. Parameter pollution và cách diễn giải không nhất quán

Nếu cùng một tham số xuất hiện nhiều lần hoặc được biểu diễn ở nhiều vị trí, gateway và backend có thể chọn giá trị khác nhau. Điều này có thể dẫn tới sai lệch xác thực, cache hoặc phân quyền.

Cần định nghĩa rõ hành vi với tham số trùng, kiểu dữ liệu không hợp lệ và trường xuất hiện đồng thời trong query và body. Nếu không có nhu cầu hỗ trợ, nên từ chối trường hợp mơ hồ.

## 11. Kiểm soát tham số ở thiết kế API

### 11.1. Schema rõ ràng và có phiên bản

Mỗi endpoint nên có schema mô tả:

- Tên và vị trí tham số.
- Kiểu dữ liệu và định dạng.
- Bắt buộc hay tùy chọn.
- Giá trị mặc định.
- Tập giá trị được phép hoặc giới hạn.
- Ý nghĩa nghiệp vụ.
- Vai trò hoặc scope được phép sử dụng.
- Tác động đọc, ghi hoặc side effect.
- Trạng thái hiện hành, deprecated hoặc nội bộ.

Schema phải tương ứng với phiên bản đang chạy và được review cùng thay đổi mã nguồn.

### 11.2. Allowlist thay vì nhận mọi trường

Backend chỉ nên chấp nhận các trường cần thiết cho thao tác. Trường không được định nghĩa nên bị từ chối hoặc bỏ qua theo chính sách nhất quán; với endpoint nhạy cảm, từ chối rõ ràng thường giúp phát hiện client sai schema sớm hơn.

### 11.3. Validation ở server side

Kiểm tra kiểu, độ dài, định dạng, miền giá trị, số lượng phần tử và quan hệ giữa các trường. Validation ở frontend chỉ cải thiện trải nghiệm; backend vẫn phải kiểm tra độc lập.

### 11.4. Tách dữ liệu đầu vào khỏi thuộc tính nội bộ

Không bind trực tiếp request vào entity hoặc model có trường nhạy cảm. Dùng DTO và mapping rõ ràng để xác định client được phép thay đổi gì.

### 11.5. Kiểm soát quyền theo trường

Quyền cần áp dụng ở cả đọc và ghi. Một người có thể được xem tên và trạng thái tài khoản nhưng không được xem thông tin xác thực, dữ liệu tài chính hoặc thuộc tính quản trị.

### 11.6. Giới hạn tài nguyên

Đặt page size mặc định và tối đa, giới hạn độ sâu, số filter, độ dài chuỗi, số trường expand, thời gian xử lý và quota theo caller.

### 11.7. Không tin header nội bộ từ client

Gateway nên xóa hoặc ghi đè header nội bộ do client gửi trước khi thêm giá trị đã xác minh. Backend cần chỉ tin header từ proxy hoặc service identity được xác thực theo thiết kế.

## 12. Quản lý tham số nội bộ và tham số lỗi thời

### 12.1. Tham số nội bộ

Tham số nội bộ cần có mục đích, caller được phép, ranh giới mạng hoặc service identity, logging và owner. Nếu có thể bị gọi từ Internet, phải có xác thực và phân quyền tương ứng.

Không dùng tên khó đoán hoặc tài liệu bí mật làm cơ chế bảo vệ.

### 12.2. Tham số deprecated

Với tham số lỗi thời:

1. Ghi rõ phiên bản bắt đầu deprecated.
2. Xác định client và owner còn sử dụng.
3. Thông báo thời điểm ngừng hỗ trợ.
4. Theo dõi tần suất request theo client mà không lưu dữ liệu nhạy cảm không cần thiết.
5. Cung cấp phương án thay thế.
6. Tắt trong môi trường thử nghiệm trước.
7. Xác minh không còn phụ thuộc rồi loại bỏ.
8. Cập nhật schema, tài liệu và changelog.

### 12.3. Tham số bị bỏ qua

Nếu API bỏ qua trường không được định nghĩa, cần tài liệu hóa hành vi và cân nhắc trả lỗi validation rõ ràng. Hành vi im lặng có thể khiến client tin rằng yêu cầu đã được áp dụng dù server không xử lý trường đó.

## 13. Kiểm thử contract và tự động hóa

### 13.1. Contract test

Contract test so sánh request/response thực tế với schema đã công bố. Kiểm thử cần bao gồm trường bắt buộc, trường tùy chọn, kiểu sai, giá trị ngoài giới hạn, trường lạ và hành vi lỗi.

### 13.2. Schema drift detection

Trong pipeline, so sánh OpenAPI hoặc schema đã review với route và DTO của phiên bản build. Phát hiện tham số mới, bị xóa hoặc thay đổi kiểu trước khi triển khai.

### 13.3. Negative test

Dùng test fixture để xác nhận:

- Trường không được phép không làm thay đổi thuộc tính nội bộ.
- Caller thiếu quyền không thể đọc hoặc ghi trường nhạy cảm.
- Tham số ngoài giới hạn bị từ chối.
- Tham số trùng được xử lý nhất quán.
- Giá trị URL hoặc filter không thể mở rộng phạm vi truy cập ngoài thiết kế.
- Response không chứa thuộc tính không được phép.

### 13.4. Kiểm thử theo phiên bản

API version mới có thể giữ lại hành vi cũ. Cần kiểm thử cả phiên bản đang vận hành và phiên bản chuẩn bị phát hành, đặc biệt khi deprecate hoặc thay đổi tham số.

## 14. Log và giám sát việc sử dụng tham số

Log có thể giúp phát hiện client gửi tham số không được tài liệu hóa hoặc hành vi thay đổi bất thường. Tuy nhiên, log request đầy đủ có thể chứa dữ liệu cá nhân, token hoặc bí mật.

Nên ghi metadata tối thiểu:

- Endpoint và API version.
- Tên tham số hoặc schema field.
- Client/application ID đã xác minh.
- Kết quả validation.
- Số lượng trường lạ hoặc loại trường.
- Request ID, thời điểm và kết quả xử lý.
- Owner và môi trường liên quan khi có thể xác định.

Không ghi giá trị secret, token, mật khẩu hoặc dữ liệu nhạy cảm đầy đủ. Áp dụng masking, sampling và quyền truy cập log phù hợp.

Các cảnh báo có thể gồm:

- Tham số nội bộ xuất hiện từ client không được phép.
- Trường nhạy cảm được gửi trong request thông thường.
- Tần suất trường lạ tăng đột biến sau một lần triển khai.
- Client cũ tiếp tục gọi tham số deprecated.
- Request có tham số lặp hoặc kiểu dữ liệu bất thường.
- Tham số điều khiển dữ liệu hoặc tài nguyên vượt ngưỡng.

Một request có trường lạ không tự động là tấn công. Có thể là client cũ, lỗi tích hợp hoặc thay đổi chưa cập nhật tài liệu. Cần phân tích theo caller, phiên bản và ngữ cảnh.

## 15. Quản lý danh mục undocumented parameter

Một bản ghi nên giúp owner và reviewer hiểu tham số làm gì, ai được dùng và cách xác minh.

| Trường | Nội dung |
|---|---|
| Parameter ID | Mã định danh |
| API endpoint | Endpoint và version liên quan |
| Tên/vị trí | Tên tham số, query/path/header/body/cookie |
| Kiểu dữ liệu | String, integer, boolean, array hoặc object |
| Mục đích | Chức năng nghiệp vụ hoặc vận hành |
| Nguồn phát hiện | Schema, code, SDK, log hoặc client |
| Trạng thái | Documented, internal, deprecated, ignored, unknown |
| Caller được phép | Client, service identity hoặc role |
| Default/constraints | Giá trị mặc định và giới hạn |
| Data sensitivity | Mức nhạy cảm nếu tham số liên quan dữ liệu |
| Side effect | Đọc, ghi, tác vụ nền hoặc thay đổi trạng thái |
| Owner | Nhóm chịu trách nhiệm |
| Evidence | Request ID, commit, test hoặc tài liệu tham chiếu |
| Review date | Ngày rà soát |
| Remediation | Tài liệu hóa, giới hạn, deprecate hoặc loại bỏ |

Ví dụ bản ghi minh họa:

~~~yaml
parameter_id: API-PARAM-017
endpoint: /v2/orders
location: query
name: includeArchived
type: boolean
purpose: "Cho phép hiển thị đơn hàng đã lưu trữ trong báo cáo"
discovery_source:
  - backend_request_dto
  - approved_test_client
status: undocumented_supported
allowed_callers:
  - reporting-service
constraints:
  default: false
  authorization: reporting_scope_required
side_effect: read_only
owner: order-platform
evidence:
  reference: contract-test-184
  observed_at: "2026-11-20"
review_date: "2027-02-20"
remediation: update_openapi_and_public_docs
~~~

Dữ liệu trong ví dụ chỉ để minh họa. Tên owner, caller và tham chiếu bằng chứng thực tế phải lấy từ hệ thống quản lý của tổ chức.

## 16. Ví dụ thực tế: trường không được tài liệu hóa trong API cập nhật hồ sơ

Một API cập nhật hồ sơ người dùng được tài liệu hóa với các trường **displayName** và **locale**. Trong quá trình rà soát code và contract test, nhóm phát hiện DTO cũ còn chứa trường **accountStatus**. Trường này được binding vào model nhưng không xuất hiện trong OpenAPI hiện hành.

Quy trình xử lý:

1. **Ghi nhận:** tạo finding với endpoint, vị trí body, tên trường, phiên bản API và nguồn phát hiện.
2. **Xác minh owner:** nhóm API xác nhận trường được giữ lại từ một chức năng quản trị cũ.
3. **Kiểm tra hành vi:** dùng fixture và tài khoản thử nghiệm trong staging để xác định trường có được ghi vào model hay không.
4. **Đánh giá quyền:** kiểm tra caller thông thường có thể thay đổi trạng thái tài khoản hay chỉ vai trò quản trị mới được phép.
5. **Khắc phục:** tách DTO cho thao tác cập nhật hồ sơ, allowlist **displayName** và **locale**, đồng thời kiểm tra quyền ở backend.
6. **Kiểm thử:** thêm negative test xác nhận trường **accountStatus** không thể thay đổi qua endpoint hồ sơ thông thường.
7. **Cập nhật tài liệu:** cập nhật OpenAPI, changelog và danh mục tham số.
8. **Theo dõi:** giám sát request từ client cũ và loại bỏ mapping không còn cần thiết theo kế hoạch.

Ví dụ này cho thấy một trường chưa được công bố có thể chỉ là phần dư của thiết kế cũ, nhưng nếu được binding và ghi vào model thì nó cần được kiểm soát như một phần của bề mặt API.

## 17. Quy trình khắc phục phát hiện

Khi một tham số chưa được tài liệu hóa được xác nhận, lựa chọn xử lý tùy thuộc vào mục đích và rủi ro:

- **Tài liệu hóa:** nếu tham số hợp lệ, cần được hỗ trợ và có quyền rõ ràng.
- **Giới hạn caller:** nếu chỉ dành cho client hoặc service nội bộ.
- **Thêm validation:** nếu kiểu, miền giá trị hoặc giới hạn chưa rõ.
- **Tách DTO và allowlist:** nếu tham số có thể tác động trường nội bộ.
- **Thêm authorization:** nếu tham số điều khiển dữ liệu hoặc chức năng nhạy cảm.
- **Giảm dữ liệu response:** nếu tham số mở rộng trường trả về ngoài quyền.
- **Giới hạn tài nguyên:** nếu tham số ảnh hưởng truy vấn, depth hoặc export.
- **Deprecate và loại bỏ:** nếu không còn mục đích hoặc client phụ thuộc.
- **Xử lý sự cố:** nếu có bằng chứng tham số đã bị lạm dụng hoặc dữ liệu bị truy cập trái phép.

Mỗi thay đổi cần có owner, ticket, phiên bản, kế hoạch kiểm thử, cách rollback và bằng chứng xác minh sau triển khai.

## 18. Checklist rà soát undocumented parameter

- [ ] API, version, endpoint và môi trường nằm trong phạm vi được phép.
- [ ] OpenAPI/schema hiện hành đã được thu thập.
- [ ] Tham số từ code, DTO, SDK, client và log được đối chiếu.
- [ ] Vị trí query, path, header, cookie và body được phân biệt.
- [ ] Tham số ứng viên có nguồn, thời điểm và độ tin cậy.
- [ ] Chức năng và owner được xác nhận.
- [ ] Tham số nội bộ có caller và service identity được phép.
- [ ] Kiểu dữ liệu, mặc định, miền giá trị và giới hạn được xác định.
- [ ] Quyền đọc/ghi được kiểm tra ở cấp chức năng, đối tượng và trường.
- [ ] Mass assignment và excessive data exposure được xem xét.
- [ ] Tham số URL, filter, sort và pagination có giới hạn phù hợp.
- [ ] Tham số trùng và cách diễn giải giữa gateway/backend được xác định.
- [ ] Xác minh dùng tài khoản, dữ liệu và môi trường được phê duyệt.
- [ ] Không có thao tác phá hủy hoặc truy cập dữ liệu ngoài phạm vi.
- [ ] Contract test và negative test bao phủ trường lạ.
- [ ] Log không lưu secret hoặc dữ liệu nhạy cảm đầy đủ.
- [ ] Tham số deprecated có owner và thời hạn loại bỏ.
- [ ] Tài liệu và schema được cập nhật cùng phiên bản triển khai.
- [ ] Có xác minh sau khắc phục và theo dõi client còn phụ thuộc.

## 19. Những sai lầm thường gặp

**Coi mọi tham số lạ là lỗ hổng:** tham số có thể hợp lệ nhưng tài liệu chưa cập nhật. Cần xác minh hành vi và mục đích.

**Chỉ kiểm tra OpenAPI:** schema có thể không khớp code hoặc phiên bản production. Cần đối chiếu triển khai và client được phép quan sát.

**Tin rằng frontend ẩn trường là đủ:** request có thể được gửi trực tiếp. Backend phải kiểm tra trường và quyền độc lập.

**Bind toàn bộ request vào entity:** cách này dễ cho phép trường nội bộ bị thay đổi ngoài ý muốn. Hãy dùng DTO và allowlist.

**Dùng HTTP 200 làm bằng chứng:** response thành công không chứng minh tham số có tác dụng hoặc hành vi được phép.

**Dò tên tham số hàng loạt trên production:** có thể gây tải, side effect và log nhiễu. Dùng schema, code, test và môi trường được phê duyệt.

**Bỏ qua tham số nội bộ:** chức năng nội bộ có thể bị lộ qua API công khai nếu thiếu xác thực và phân quyền.

**Không theo dõi client cũ:** xóa tham số có thể phá tích hợp. Cần đo lường phụ thuộc và có kế hoạch deprecation.

**Ghi log toàn bộ request:** có thể làm lộ token, dữ liệu cá nhân hoặc bí mật. Chỉ ghi metadata cần thiết và masking giá trị.

**Không gắn owner:** tham số không có người chịu trách nhiệm sẽ tiếp tục tồn tại mà không có quyết định rõ ràng.

## 20. Kết luận

Undocumented parameter là một phần dễ bị bỏ sót trong API attack surface vì hành vi thực tế có thể khác với schema và tài liệu đã công bố. Tham số ẩn có thể là chức năng hợp lệ, phần tương thích cũ hoặc một điểm yếu về phân quyền, dữ liệu và giới hạn tài nguyên.

Quản lý hiệu quả cần đối chiếu schema, code, SDK, client và log; xác minh trong phạm vi được phép; phân loại theo mục đích và caller; rồi tài liệu hóa, giới hạn, kiểm soát hoặc loại bỏ. Contract test, allowlist, DTO rõ ràng, authorization ở server side và giám sát thay đổi giúp giữ cho hợp đồng API phản ánh đúng hành vi triển khai.

## Thuật ngữ cần nhớ

- **Undocumented parameter:** tham số được API nhận hoặc xử lý nhưng chưa được mô tả đầy đủ trong tài liệu hiện hành.
- **API contract:** hợp đồng mô tả endpoint, request, response, kiểu dữ liệu và hành vi được hỗ trợ.
- **OpenAPI:** đặc tả máy đọc được để mô tả API HTTP.
- **Mass assignment:** gán trường request vào object/model mà không giới hạn trường được phép.
- **DTO:** đối tượng truyền dữ liệu dùng để xác định cấu trúc request hoặc response.
- **Authorization:** kiểm tra người gọi được phép thực hiện hành động nào trên tài nguyên nào.
- **Schema drift:** sai lệch giữa schema/tài liệu và triển khai thực tế.
- **Contract test:** kiểm thử xác nhận request/response tuân thủ hợp đồng API.
- **Deprecation:** trạng thái thông báo một tham số hoặc chức năng sẽ ngừng hỗ trợ.
- **Parameter pollution:** tình huống tham số lặp hoặc xuất hiện ở nhiều vị trí khiến các lớp xử lý diễn giải khác nhau.
- **Excessive data exposure:** API trả về nhiều dữ liệu hơn caller được phép hoặc cần thiết.
- **Least privilege:** chỉ cấp quyền tối thiểu cần thiết cho nhiệm vụ.

