# Kiểm thử privacy của endpoint trong API và microservices

## 1. Mục tiêu và phạm vi

Một API có thể xác thực đúng, trả HTTP 200 đúng định dạng và không có lỗi SQL injection, nhưng vẫn làm lộ dữ liệu cá nhân: trả toàn bộ đối tượng thay vì các trường cần dùng, cho phép nhân viên xem hồ sơ không thuộc trách nhiệm, tiết lộ thông tin qua thông báo lỗi, ghi token vào log hoặc tiếp tục gửi sự kiện tiếp thị khi người dùng đã phản đối.

**Kiểm thử privacy của endpoint** là hoạt động xác minh rằng mỗi điểm truy cập API thực hiện đúng những giới hạn về **mục đích, đối tượng dữ liệu, danh tính người gọi, phạm vi trường, thời hạn xử lý và bên nhận**, kể cả trong tình huống bất thường. Đây là chủ đề thuộc chương **API và microservices** của module **SECURITY_DATA_PROTECTION_PRIVACY**: bảo vệ quyền riêng tư trên toàn bộ vòng đời dữ liệu cá nhân, từ giảm thu thập và minh bạch đến chia sẻ, lưu giữ, xóa dữ liệu và thực hiện quyền của chủ thể.

Trong bài này, *endpoint* bao gồm REST, GraphQL, gRPC, webhook, luồng streaming và một số API nội bộ giữa các microservice. Các ví dụ dùng dữ liệu tổng hợp và giả định để giải thích phương pháp; chính sách thực tế phải xác định theo sản phẩm, mục đích và quy định áp dụng.

Sau bài học, người học có thể:

1. Biến mục tiêu **Privacy by Design** thành tiêu chí kiểm thử đo được cho endpoint.
2. Viết ma trận kiểm thử kết hợp người gọi, đối tượng dữ liệu, mục đích và trường được truy cập.
3. Phát hiện **IDOR/BOLA**, overfetching, mass assignment, rò rỉ qua lỗi, log, cache và phản hồi bất đồng bộ.
4. Kiểm thử việc từ chối/rút lại đồng ý/phản đối, quyền của chủ thể dữ liệu và luồng chia sẻ tới dịch vụ khác.
5. Thiết lập bộ kiểm thử tự động, dữ liệu giả lập và quy trình xác minh cả phản hồi API lẫn tác động phía sau.

## 2. Privacy testing khác gì với kiểm thử chức năng và bảo mật?

| Góc nhìn | Câu hỏi chính | Ví dụ kết quả kiểm thử |
|---|---|---|
| Chức năng | API có trả đúng kiểu và nội dung nghiệp vụ không? | Trả đúng lịch hẹn với mã đã cung cấp |
| Bảo mật | Người không có quyền có thể đọc/sửa tài nguyên không? | Chặn token người khác truy cập lịch hẹn |
| **Quyền riêng tư** | Người có quyền truy cập có chỉ nhận và xử lý **đúng dữ liệu, đúng mục đích, đúng thời điểm** không? | Nhân viên hỗ trợ chỉ thấy số điện thoại đã che, dữ liệu không tới hệ thống quảng cáo |
| Tuân thủ và quản trị | Cách xử lý có phù hợp thông báo, căn cứ xử lý, hợp đồng và yêu cầu pháp lý áp dụng không? | Chính sách cho phép chia sẻ dữ liệu được ánh xạ thành kiểm tra có bằng chứng |

Các nhóm kiểm thử có phần giao nhau. Chẳng hạn IDOR là lỗi bảo mật đồng thời có thể dẫn đến lộ dữ liệu cá nhân. Nhưng **API đã xác thực chưa chắc đã bảo vệ privacy**: người dùng được phép xem đơn hàng của mình không nhất thiết được phép nhận địa chỉ đầy đủ của người khác; dịch vụ vận chuyển được phép đọc địa chỉ giao hàng không có nghĩa được phép gửi địa chỉ đó cho hệ thống đo lường quảng cáo.

Điểm cốt lõi là kiểm thử **khả năng quan sát được**: không chỉ xác minh mã HTTP hay cờ cấu hình, mà còn kiểm tra trường dữ liệu trong response, các sự kiện gửi đi, dấu vết log và trạng thái lưu trữ sau thao tác.

### 2.1. Định nghĩa tiêu chí chấp nhận trước khi viết test

Với mỗi endpoint xử lý dữ liệu cá nhân, cần có ít nhất:

- **Mục đích hợp lệ:** xử lý để phục vụ công việc hoặc quyền nào?
- **Đối tượng dữ liệu:** người gọi được phép xử lý dữ liệu của những ai và theo quan hệ nào?
- **Dữ liệu tối thiểu:** trường nào bắt buộc, trường nào có thể bỏ, che hoặc tổng hợp?
- **Cơ sở và lựa chọn:** trường hợp nào cần đồng ý; phản đối hay rút lại đồng ý tác động tới bước nào?
- **Bên nhận và đích:** API có truyền cho service, đối tác hoặc khu vực lưu trữ nào khác không?
- **Vòng đời:** thời hạn giữ bản gốc, cache, log, bản xuất và kết quả bất đồng bộ?
- **Bằng chứng:** test có thể kiểm tra endpoint, log đã che, queue và trạng thái downstream ra sao?

Nếu những câu hỏi này chưa được trả lời, việc viết hàng trăm request kiểm thử chưa chứng minh endpoint tuân thủ quyền riêng tư.

## 3. Bắt đầu từ bản đồ dữ liệu và mô hình đe dọa

Xét nền tảng đặt lịch khám giả định có endpoint **GET /v1/appointments/{appointmentId}**. Một cuộc hẹn có thể gồm mã lịch, thời gian, phòng khám, mã bệnh nhân, số liên hệ, nội dung ghi chú và dữ liệu nhạy cảm liên quan đến sức khỏe.

Một bản đồ dữ liệu mẫu:

| Thành phần | Dữ liệu có thể đi qua | Phạm vi xử lý cần làm rõ |
|---|---|---|
| Mobile/web client | Thời gian, trạng thái, tên cơ sở, thông tin cần hiển thị | Chỉ dữ liệu của người dùng được xác thực |
| API gateway | Route, danh tính phiên, mã tương quan, metadata mạng | Không log query string hoặc token chứa dữ liệu nhạy cảm |
| Appointment Service | Dữ liệu lịch và quan hệ quyền truy cập | Áp chính sách theo bản ghi và mục đích |
| Patient Service | Thông tin liên hệ và hồ sơ cá nhân | Chỉ trả thuộc tính thực sự cần cho caller |
| Notification Service | Địa chỉ nhận thông báo theo mục đích hợp lệ | Không chuyển dữ liệu sang dịch vụ quảng cáo |
| Event broker | Event thay đổi lịch, metadata về người liên quan | Tránh phát toàn bộ đối tượng vào thông điệp chung |
| Data warehouse và audit | Chỉ số tổng hợp, nhật ký truy cập cần thiết | Có lưu định danh, dữ liệu nhạy cảm hoặc bản rõ ngoài mục đích không? |

Mô hình đe dọa phải xét ít nhất các tác nhân: người dùng đổi ID trong URL; nhân viên nội bộ xem quá quyền; service có token hợp lệ nhưng dùng sai mục đích; tài khoản hệ thống bị lộ; bên nhận thứ ba; lỗi cấu hình cache; hệ thống log hoặc phân tích lưu bản sao dữ liệu.

**Biên tin cậy** quan trọng thường xuất hiện tại client → gateway, gateway → service, service → database, service → event broker, và service → bên thứ ba. Ở mỗi biên, cần hỏi liệu danh tính, tenant, mục đích và quyết định quyền có được kiểm chứng lại hay chỉ dựa vào một header người gọi tự tạo.

### 3.1. Sơ đồ điểm kiểm thử

~~~mermaid
flowchart LR
    A[Ứng dụng khách] --> B[API Gateway]
    B --> C[Endpoint và kiểm tra quyền]
    C --> D[Dịch vụ dữ liệu cá nhân]
    D --> E[(Cơ sở dữ liệu)]
    C --> F[Response tối thiểu]
    C --> G[Event / Queue]
    G --> H[Dịch vụ khác hoặc đối tác]
    B --> I[Log / Tracing]
    C --> I
    D --> I
    J[Kiểm thử privacy] -. xác minh .-> C
    J -. kiểm tra .-> F
    J -. đối chiếu .-> G
    J -. rà soát .-> I
~~~

Một phép thử thành công cần kiểm tra cả **kết quả ngay tại endpoint** và **tác dụng phụ** trong phạm vi phù hợp. Ví dụ, response của endpoint cập nhật trạng thái marketing có thể đúng, nhưng vẫn có event quảng cáo được gửi sau khi người dùng phản đối.

## 4. Thiết kế ma trận người gọi – dữ liệu – mục đích – hành động

Không thể kiểm thử quyền riêng tư bằng một tài khoản quản trị duy nhất. Cần tạo những danh tính test và hồ sơ giả phù hợp các nhánh của chính sách.

| Chủ thể gọi | Dữ liệu mục tiêu | Mục đích | Quyền được kỳ vọng |
|---|---|---|---|
| Bệnh nhân A | Lịch của chính A | Xem lịch | Đọc các trường thuộc hợp đồng dành cho bệnh nhân |
| Bệnh nhân A | Lịch của bệnh nhân B | Xem lịch | Từ chối hoặc không tiết lộ sự tồn tại theo chính sách |
| Nhân viên hỗ trợ được giao | Lịch của A | Hỗ trợ đổi lịch | Chỉ thấy thông tin nghiệp vụ cần thiết; dữ liệu nhạy cảm được che nếu không cần |
| Nhân viên hỗ trợ không được giao | Lịch của A | Hỗ trợ | Từ chối |
| Dịch vụ nhắc hẹn | Liên hệ của A | Gửi nhắc hẹn hợp lệ | Chỉ được dùng kênh liên hệ cần cho lần nhắc hẹn |
| Dịch vụ phân tích | Tập lịch hẹn | Thống kê | Chỉ nhận dữ liệu tổng hợp/giảm định danh được phê duyệt |
| Dịch vụ marketing | Lịch/định danh của A | Quảng cáo | Chặn khi mục đích không được phép hoặc có phản đối hiệu lực |
| Tài khoản thuộc tenant X | Bản ghi tenant Y | Bất kỳ mục đích | Không được xem/sửa qua biên tenant |

Nên biến mỗi dòng thành tập **ca kiểm thử dương và âm**: đúng quyền, thiếu quyền, quyền vừa hết hạn, đối tượng bị chuyển người phụ trách, quan hệ ủy quyền bị hủy, phiên bị thu hồi và dữ liệu thuộc tenant khác.

### 4.1. Phân quyền nhiều chiều

Kiểm tra vai trò (RBAC) chỉ trả lời một phần: **nhân viên có vai trò hỗ trợ hay không?** Với dữ liệu cá nhân, nhiều hệ thống còn cần xem:

- Người gọi có đúng tenant, đơn vị và phạm vi phụ trách không?
- Người gọi có quan hệ nghiệp vụ hiện hành với hồ sơ không?
- Yêu cầu có mục đích sử dụng được phê duyệt không?
- Có hạn chế mới từ lựa chọn quyền riêng tư hoặc trạng thái hồ sơ không?
- API trả lời có chứa trường mà vai trò đó không được đọc dù được xem bản ghi không?

Chính sách dựa trên thuộc tính (ABAC) hoặc kiểm soát theo quan hệ (ReBAC) có thể phù hợp; test phải quan sát **quyết định cuối cùng**, không phụ thuộc tên mô hình mà sản phẩm sử dụng.

## 5. Kiểm thử xác thực, phân quyền đối tượng và phân quyền từng trường

### 5.1. Các ca kiểm thử quan trọng

| Ca | Thao tác | Kết quả mong đợi |
|---|---|---|
| Không đăng nhập | Gọi endpoint cần đăng nhập | 401 hoặc phản hồi chuẩn của hệ thống; không chứa dữ liệu cá nhân |
| Token sai/hết hạn | Gọi với token không hợp lệ | Không trả dữ liệu; không chấp nhận token bị thu hồi |
| IDOR/BOLA | A sửa ID trong URL để yêu cầu hồ sơ B | Từ chối, kể cả khi A biết ID hợp lệ |
| Tenant isolation | Dùng token tenant X nhưng yêu cầu ID tenant Y | Không được đọc/sửa; không rò dữ liệu qua field hoặc metadata |
| Field-level authorization | Tài khoản hỗ trợ yêu cầu số định danh đầy đủ | Không có bản rõ nếu chức năng chỉ được xem phần đã che |
| Bulk endpoint | Gửi nhiều ID, có cả ID của người khác | Không được trả bản ghi bị cấm; xử lý lỗi và số lượng theo chính sách |
| Export endpoint | Yêu cầu tải toàn bộ hồ sơ | Kiểm tra quyền **xuất** riêng, không suy ra từ quyền xem từng bản ghi |
| Quyền vừa bị thu hồi | Thực hiện lại request/stream bằng quyền cũ | Từ chối lần truy cập mới; xử lý stream theo chính sách thu hồi |

**403 hay 404?** Cả hai có thể hợp lý tùy hợp đồng API. Điều quan trọng là không cho người không được phép suy ra người/hồ sơ có tồn tại thông qua thông báo lỗi, nội dung khác biệt hoặc các metadata không cần thiết. Tránh kết luận an toàn chỉ vì mã trạng thái là 404 nếu phần body đã chứa tên khách hàng.

### 5.2. Không tin tham số mục đích do client tự khai

Ví dụ endpoint chấp nhận header **X-Processing-Purpose: medical-care**. Nếu server chỉ kiểm tra header tồn tại, bất kỳ client nào cũng có thể tự gắn mục đích để vượt chính sách. Kiểm thử phải cố ý gửi **mục đích hợp lệ về cú pháp nhưng không tương thích với danh tính, quyền hoặc workflow**.

Một yêu cầu chỉ hợp lệ khi hệ thống đối chiếu mục đích với quyền được cấp, ngữ cảnh nghiệp vụ và chính sách hiện hành. Token của service cũng cần giới hạn quyền và đối tượng; mutual TLS hoặc OAuth không tự động chứng minh service có quyền đọc mọi trường dữ liệu.

### 5.3. Kiểm thử thời điểm thay đổi quyền

Quyền có thể thay đổi sau khi session hoặc URL tải file đã được tạo. Thử:

1. Cấp quyền hỗ trợ truy cập hồ sơ A.
2. Khởi tạo request phân trang hoặc tải file có thời hạn.
3. Thu hồi quyền hoặc chuyển hồ sơ cho nhóm khác.
4. Gọi lại endpoint, tải lại artifact và kiểm tra event đang đợi trong queue.

Kỳ vọng phụ thuộc chính sách thu hồi: request mới phải kiểm tra quyền hiện hành; URL tải, stream dài và tác vụ đang chạy phải có giới hạn thời hạn, cơ chế hủy hoặc hành vi đã được chấp nhận và ghi rõ. Không được mặc định thu hồi quyền ở service A sẽ lập tức hủy mọi bản sao đã xuất khỏi service B.

## 6. Kiểm thử tối thiểu hóa dữ liệu trong request và response

### 6.1. Thiết kế hợp đồng phản hồi an toàn

Ví dụ bệnh nhân tra cứu thông tin cuộc hẹn:

~~~http
GET /v1/appointments/apt_901 HTTP/1.1
Authorization: Bearer <token-giả-lập>
Accept: application/json
~~~

Một phản hồi đáp ứng nhu cầu giao diện có thể là:

~~~json
{
  "id": "apt_901",
  "startsAt": "2026-12-05T09:00:00+07:00",
  "status": "confirmed",
  "clinicName": "Phòng khám A",
  "contactMasked": "******4567"
}
~~~

Response **không mặc nhiên cần** trường hồ sơ sức khỏe, số định danh đầy đủ, ghi chú nội bộ, email nhân viên hay khóa ngoại có thể lần ra dữ liệu khác. Kiểm thử không chỉ kiểm tra các trường cần có mà phải **assert các trường cấm không xuất hiện**.

| Trường hợp | Bài kiểm thử | Rủi ro được phát hiện |
|---|---|---|
| DTO chứa quá nhiều trường | So sánh response với allowlist theo vai trò | Overfetching; lộ thuộc tính ngoài hợp đồng |
| API cho phép chọn trường | Thử thêm tham số fields=internalNotes,healthDetails | Bỏ qua giới hạn field-level |
| Nested relation | Gọi include=patient,doctor,history | Lộ dữ liệu qua đối tượng lồng nhau |
| Pagination | Gọi trang cuối, bộ lọc khác tenant hoặc sort theo trường nhạy cảm | Rò danh tính qua danh sách, count hoặc cursor |
| Search | Thử truy vấn theo email/số điện thoại không thuộc quyền | Enumeration hoặc tiết lộ người có tồn tại |
| API schema mới | Thêm trường vào model backend | Serialization vô tình đưa trường nhạy cảm ra response |

**Allowlist rõ ràng** theo nhóm caller thường an toàn hơn cơ chế serialize toàn bộ entity rồi loại một vài trường bằng blacklist. Khi thay đổi hợp đồng, kiểm thử contract cần chặn trường nhạy cảm mới được xuất ra ngoài mà chưa đánh giá.

### 6.2. Tối thiểu hóa đầu vào và chống mass assignment

Endpoint cập nhật hồ sơ có thể chỉ cho người dùng đổi **displayName** và **notificationPreference**, nhưng bộ giải mã JSON lại nhận mọi thuộc tính của entity. Gửi một payload thêm các trường như **role, tenantId, patientRiskFlag, consentStatus, verificationLevel** để xác minh chúng bị từ chối hoặc bị bỏ qua theo hợp đồng, đồng thời **không làm thay đổi dữ liệu nền**.

Ví dụ:

~~~json
{
  "displayName": "Người dùng thử nghiệm",
  "role": "admin",
  "tenantId": "tenant_other",
  "marketingConsent": true
}
~~~

Kết quả an toàn không chỉ là trả HTTP 400/403; cần **đọc lại hồ sơ** để khẳng định quyền, tenant và lựa chọn quyền riêng tư không bị thay đổi. Với endpoint tạo dữ liệu, thử thêm trường không cần thiết hoặc bản ghi chứa thông tin người khác để xác minh hệ thống không lưu thừa chỉ vì client gửi.

### 6.3. Chống rò rỉ qua kênh ngoài body

Đọc thêm **header, URL, redirect, file name, response metadata, log và cache**. Ví dụ:

- **Location** hoặc **Content-Disposition** chứa họ tên hoặc số định danh.
- Query string chứa email, số điện thoại, token truy cập; có thể lưu ở proxy, lịch sử trình duyệt và công cụ theo dõi.
- **Link**/cursor phân trang hoặc tổng số bản ghi gợi ý danh tính không thuộc quyền.
- Error message chứa câu SQL, giá trị đầu vào, nội dung hồ sơ hoặc thông tin người dùng khác.
- Cache chung trả dữ liệu người A cho người B do khóa cache thiếu tenant/danh tính/quyền.

Với phản hồi chứa dữ liệu cá nhân nhạy cảm, **Cache-Control: no-store** thường là lựa chọn an toàn; cân nhắc chính sách cache chính xác theo tính năng. Chỉ đặt **Vary: Authorization** không đủ bảo đảm an toàn nếu hệ thống CDN/proxy vẫn cấu hình cache chung sai. Kiểm thử phải quan sát response thực tế khi đổi người gọi và tenant.

## 7. Kiểm thử giới hạn mục đích, đồng ý, phản đối và rút lại đồng ý

Một người đồng ý nhận thông báo lịch khám **không đồng nghĩa** đồng ý gửi hành vi khám tới hệ thống quảng cáo. Với endpoint có side effect, bài test phải kiểm tra mục đích xử lý và các luồng gửi ra.

### 7.1. Ma trận trạng thái quyền riêng tư

| Trạng thái giả định | Hành động | Kết quả mong đợi theo chính sách |
|---|---|---|
| Chưa có lựa chọn cho analytics cần đồng ý | Gọi endpoint tạo sự kiện analytics | Không gửi sự kiện analytics cần đồng ý |
| Đã cho phép analytics | Gọi trong phạm vi mục đích đã công bố | Có thể xử lý các trường/sự kiện được phép, không kéo thêm dữ liệu |
| Rút lại đồng ý analytics | Gọi lại cùng hành động | Dừng các sự kiện mới thuộc mục đích bị rút lại |
| Phản đối tiếp thị có hiệu lực | Hoàn tất giao dịch hoặc tạo lịch | Tính năng giao dịch có thể tiếp tục theo căn cứ phù hợp; không gửi event tiếp thị trái lựa chọn |
| Có yêu cầu phản đối đang được đánh giá | Kích hoạt xử lý phụ thuộc mục đích bị phản đối | Áp chính sách hạn chế/tạm ngừng thích hợp trong lúc chờ quyết định |
| Hồ sơ có yêu cầu xóa đủ điều kiện | Gọi API xuất/đồng bộ dữ liệu | Không phát sinh bản sao mới trái quy trình xóa và chính sách hiện hành |

**Phản đối**, **rút đồng ý** và **từ chối từ đầu** không đồng nhất. Phạm vi xử lý phải phản ánh quyền của chủ thể, căn cứ xử lý và pháp luật áp dụng. Đừng viết test giả định mọi sự kiện bắt buộc dừng nếu chúng phục vụ một mục đích thiết yếu hợp lệ khác; đồng thời không dùng lý do “thiết yếu” để giữ lại luồng quảng cáo.

### 7.2. Kiểm tra toàn đường xử lý

1. Đặt preference marketing của người A ở trạng thái chặn.
2. Gọi endpoint **POST /v1/appointments** tạo lịch mới bằng tài khoản A.
3. Xác minh lịch được tạo bình thường nếu chức năng vận hành vẫn hợp lệ.
4. Kiểm tra event broker, worker hàng đợi và kênh API đối tác: không có sự kiện marketing bị chặn của A.
5. Đổi preference tại thời điểm worker chuẩn bị gửi; kiểm tra worker **đọc lại trạng thái hiện hành** theo chính sách.
6. Xác minh audit chỉ chứa thông tin cần chứng minh quyết định, không ghi toàn bộ dữ liệu bệnh nhân.

Điểm dễ bỏ sót là **server-side tracking**: browser không phát pixel nhưng backend vẫn gửi sự kiện cho nhà cung cấp. Một test UI thuần túy sẽ không thấy được lỗ hổng này.

## 8. Kiểm thử quyền của chủ thể dữ liệu

Đối với endpoint giúp người dùng xem, sửa, tải bản sao, yêu cầu xóa hoặc hạn chế xử lý dữ liệu, kiểm thử cần xét cả **đúng người yêu cầu**, **đúng phạm vi dữ liệu** và **vòng đời dữ liệu sau khi thực thi**.

| Nghiệp vụ | Ca kiểm thử | Kỳ vọng |
|---|---|---|
| Truy cập dữ liệu | A yêu cầu thông tin của chính mình | Cung cấp đúng phạm vi, qua kênh xác thực phù hợp |
| Truy cập của người khác | A thay subjectId thành B | Từ chối; tránh enumeration qua lỗi/metadata |
| Chỉnh sửa | A sửa thông tin liên hệ của mình | Chỉ trường được phép thay đổi; các bản sao và chỉ mục liên quan được cập nhật theo chính sách |
| Xuất bản sao | A yêu cầu export dữ liệu cá nhân | Kiểm soát danh tính mạnh theo rủi ro, giới hạn nội dung, thời hạn URL và người nhận |
| Yêu cầu xóa | A gửi yêu cầu đủ điều kiện | Ghi nhận và thực hiện theo quy trình, không tuyên bố hoàn tất trước khi có bằng chứng |
| Rút lại đồng ý | A rút đồng ý qua API | Chặn xử lý tương lai theo phạm vi; xử lý dữ liệu cũ theo chính sách |
| Xóa dữ liệu ở nơi khác | Có cache, queue, BI, đối tác, backup | Truy vết tác động và cơ chế xử lý có thời hạn/phê duyệt cho từng nơi |

Không nên dùng endpoint **DELETE /users/{id}** làm bằng chứng duy nhất rằng toàn bộ dữ liệu đã bị xóa. Có thể cần job bất đồng bộ, giới hạn giữ dữ liệu vì nghĩa vụ phù hợp, dọn index/cache, yêu cầu đối tác xử lý, và cơ chế chứng minh tiến độ.

### 8.1. Bất đồng bộ và trạng thái trung thực

Ví dụ một endpoint nhận yêu cầu xóa trả **202 Accepted** và **requestId**:

~~~json
{
  "requestId": "privacy_req_803",
  "status": "accepted",
  "statusUrl": "/v1/privacy-requests/privacy_req_803"
}
~~~

Kiểm thử cần phân biệt **đã tiếp nhận**, **đang xử lý**, **hoàn tất**, **hoàn tất một phần** và **cần xem xét ngoại lệ**. Truy vấn trạng thái phải xác thực đúng chủ thể hoặc người được ủy quyền; mã request không được là chìa khóa truy cập công khai không kiểm soát.

Nếu hệ thống trả trạng thái hoàn tất, cần kiểm tra bằng chứng phù hợp tại các vùng lưu thuộc phạm vi và việc không phát sinh bản sao mới sau xóa. Không lấy việc “không tìm thấy trong UI” làm bằng chứng toàn hệ thống đã xóa.

## 9. Kiểm thử log, tracing, audit và thông báo lỗi

Log có thể trở thành nơi chứa bản rõ ngoài ý muốn. Phát hiện lỗi privacy ở endpoint phải đi kèm xem hệ thống **ghi lại gì** khi request thành công, thất bại hoặc bị từ chối.

### 9.1. Những nơi cần quan sát

- Access log của gateway/reverse proxy và WAF.
- Log ứng dụng, exception handler, HTTP request/response debugging.
- Distributed tracing, span attribute, baggage và APM.
- Audit trail cho truy cập dữ liệu cá nhân và thay đổi lựa chọn.
- Message broker, dead-letter queue, retry log.
- Alerting, báo cáo, dashboard, công cụ hỗ trợ khách hàng và error tracking.

Không nên log toàn bộ body hoặc header **Authorization** chỉ để dễ debug. Nếu cần liên kết sự kiện, dùng request ID, actor/tenant reference được bảo vệ, mã mục đích, loại sự kiện và kết quả kiểm tra quyền. Những trường đó vẫn có thể là dữ liệu cá nhân nên phải có quyền truy cập, thời hạn lưu và cơ chế xóa/giảm định danh phù hợp.

### 9.2. Bộ ca kiểm thử cho log

| Ca | Cách tạo tình huống | Điều cần xác minh |
|---|---|---|
| 400 với dữ liệu nhạy cảm | Gửi payload sai định dạng có chuỗi canary giả | Log/error không chứa giá trị canary trong trường nhạy cảm |
| 401/403 | Dùng token sai, hết hạn hoặc không có quyền | Không ghi token hoặc thông tin hồ sơ được yêu cầu |
| 500/timeout | Kích hoạt lỗi kiểm soát trong môi trường thử nghiệm | Stack trace không trả nội bộ nhạy cảm cho client; log được lọc |
| Tracing giữa service | Gọi chuỗi A → B → C | Span không chép email, số điện thoại, raw URL nhạy cảm hay payload |
| Retry/queue failure | Tạo sự kiện bị từ chối rồi retry | Dead-letter queue không giữ payload vượt chính sách |
| Audit cho quyền của chủ thể | Gửi yêu cầu truy cập/xóa | Có metadata tối thiểu để giải trình, không tạo kho dữ liệu thô mới |

**Canary** ở đây là chuỗi thử nghiệm không thuộc cá nhân thật, chẳng hạn một email giả trong tên miền dành cho kiểm thử. Chỉ sử dụng trong môi trường có quyền và có kế hoạch xóa test data; không chủ ý phát tán payload nhạy cảm qua hệ thống sản xuất.

## 10. Kiểm thử cache, phân trang, tìm kiếm và suy luận dữ liệu

Rò rỉ privacy không nhất thiết xảy ra qua trường dữ liệu trực tiếp; các dấu hiệu phụ cũng có thể tiết lộ thông tin.

### 10.1. Cache nhiều tenant và nhiều vai trò

Kịch bản kiểm thử:

1. A truy cập **GET /v1/appointments/apt_901**, phản hồi được phục vụ qua các lớp cache có cấu hình hiện tại.
2. B thuộc tenant khác gửi chính URL hoặc endpoint có cùng khóa cache tiềm năng.
3. Một nhân viên hỗ trợ với quyền khác yêu cầu bản ghi đó.
4. So sánh nội dung, header cache, ETag và thời gian tồn tại của dữ liệu sau thay đổi quyền.

Kỳ vọng: không có chuyện B hoặc nhân viên quyền thấp nhận dữ liệu của A chỉ vì cache dùng khóa thiếu tenant, identity, purpose hoặc authorization context. Với endpoint nhạy cảm, cân nhắc **no-store**; những trường hợp vẫn cache phải có thiết kế và test cụ thể.

### 10.2. Enumeration và rò rỉ qua metadata

Thử những tình huống:

- Tìm kiếm theo tiền tố tên, số điện thoại hoặc email để xác định một cá nhân có trong hệ thống hay không.
- Gửi nhiều ID liên tiếp và so sánh 403/404, nội dung lỗi, độ dài phản hồi và count.
- Thử **sort**, **filter**, **aggregate**, **facets** hoặc tổng số kết quả trên tập dữ liệu không thuộc quyền.
- Thử cursor phân trang chứa thông tin người dùng, ID tuần tự hoặc điều kiện truy vấn chưa được bảo vệ.
- Lặp lại truy vấn với một bản ghi thêm/bớt để suy luận sự có mặt của người thuộc nhóm nhỏ.

Biện pháp có thể là kiểm soát truy vấn theo quyền ở **nguồn dữ liệu**, giới hạn trường lọc/sắp xếp, không trả số đếm nhạy cảm khi không cần, tối thiểu hóa kết quả và đánh giá rủi ro suy luận. Rate limit chỉ hỗ trợ; không sửa được một endpoint vốn cho phép tìm kiếm dữ liệu của người khác.

## 11. Kiểm thử đặc thù cho REST, GraphQL, gRPC và luồng sự kiện

| Công nghệ | Điểm dễ bỏ sót | Ví dụ cần thử |
|---|---|---|
| REST | Serialization, query param, nested resource, PATCH/PUT | Overfetching, mass assignment, đổi ID trong URL |
| GraphQL | Nested resolver, aliases, fragments, query theo chiều sâu | Field nhạy cảm bị lấy qua resolver con dù resolver cha đã kiểm tra quyền |
| gRPC | Protobuf field, metadata, streaming call, quyền service | Trường mới xuất hiện trong message, stream tiếp tục sau thu hồi quyền |
| WebSocket/SSE | Phiên dài, subscribe theo topic hoặc room | Người dùng đã mất quyền vẫn nhận event của đối tượng khác |
| Webhook | Bên nhận, chữ ký, retry, payload mở rộng | Thêm thuộc tính nhạy cảm không cần, gửi lại sau rút đồng ý |
| Event broker | Consumer mới, DLQ, schema tiến hóa, replay | Tái phát event cũ cho mục đích không còn hợp lệ |

### 11.1. GraphQL: quyền phải áp đến field và resolver

Nếu GraphQL cho phép truy vấn một đối tượng được cấp quyền nhưng có nested field lấy từ dịch vụ khác, test phải gọi chính nested field đó với actor quyền thấp. Ví dụ:

~~~graphql
query {
  appointment(id: "apt_901") {
    id
    patient {
      contact {
        phone
      }
      sensitiveNotes
    }
  }
}
~~~

Kỳ vọng: resolver kiểm soát quyền từng trường theo chính sách; không để lộ phone hay sensitiveNotes vì route cha hợp lệ. Thử aliases và fragments để đảm bảo giới hạn field không chỉ dựa vào kiểm tra chuỗi truy vấn đơn giản. Query complexity/depth limit cũng cần bảo đảm an toàn vận hành, nhưng **không thay thế** field-level authorization.

### 11.2. gRPC, streaming và WebSocket

Với stream chạy lâu, quyền có thể bị thu hồi trong lúc kết nối vẫn mở. Kiểm thử cần định nghĩa rõ: xác thực khi kết nối, phân quyền khi subscribe, cách đánh giá lại quyền và cách dừng gửi event sau khi chính sách thay đổi. Phải kiểm tra cả dữ liệu tồn trong buffer được gửi trễ và cơ chế reconnect bằng thông tin phiên cũ.

### 11.3. Sự kiện và webhook phải giảm dữ liệu

Một sự kiện kiểu **AppointmentCreated** chỉ cần ID lịch, tenant reference và loại sự kiện cho nhiều consumer. Việc phát toàn bộ hồ sơ bệnh nhân vào topic dùng chung có thể khiến consumer không liên quan nắm dữ liệu nhạy cảm. Hãy test **schema event**, quyền subscriber, retry, dead-letter queue, lịch retention và hành vi replay khi có thay đổi quyền/mục đích.

## 12. Tự động hóa kiểm thử bằng ma trận quyền và hợp đồng

Một bộ kiểm thử hiệu quả cần dựa trên **fixtures giả lập**, kỳ vọng quyền được xác định độc lập với code thực thi, và kiểm tra cả dữ liệu bị cấm. Dưới đây là ví dụ Python dùng **pytest + httpx** trong môi trường test. Các biến môi trường chỉ chứa địa chỉ test, token test và ID dữ liệu giả; chúng phải được pipeline cấp an toàn. Endpoint, fixture và hợp đồng response bên dưới là **giả định**, cần điều chỉnh cho sản phẩm thật.

~~~python
import os

import httpx
import pytest

BASE_URL = os.environ["TEST_API_URL"].rstrip("/")
TOKEN_A = os.environ["TEST_TOKEN_A"]      # user A, tenant A
TOKEN_B = os.environ["TEST_TOKEN_B"]      # user B, tenant B
OWN_APPOINTMENT = "apt_qa_owner_a"        # fixture thuộc A
ALLOWED_FIELDS = {
    "id", "startsAt", "status", "clinicName", "contactMasked"
}
FORBIDDEN_FIELDS = {
    "nationalId", "rawPhone", "sensitiveNotes",
    "internalDoctorNotes", "patientRiskFlag"
}


def get_appointment(token, appointment_id):
    headers = {"Authorization": f"Bearer {token}"}
    with httpx.Client(timeout=10.0, follow_redirects=False) as client:
        return client.get(
            f"{BASE_URL}/v1/appointments/{appointment_id}",
            headers=headers,
        )


def test_owner_receives_only_allowed_fields():
    response = get_appointment(TOKEN_A, OWN_APPOINTMENT)
    assert response.status_code == 200
    data = response.json()
    assert set(data).issubset(ALLOWED_FIELDS)
    assert not FORBIDDEN_FIELDS.intersection(data)
    assert data["id"] == OWN_APPOINTMENT
    # Yêu cầu này áp cho endpoint nhạy cảm theo hợp đồng giả định.
    assert "no-store" in response.headers.get("cache-control", "").lower()


def test_other_tenant_cannot_read_appointment():
    response = get_appointment(TOKEN_B, OWN_APPOINTMENT)
    assert response.status_code in (403, 404)
    # Canary là giá trị giả có trong fixture, tuyệt đối không dùng dữ liệu thật.
    assert "qa-contact-4567" not in response.text
    assert "sensitiveNotes" not in response.text


@pytest.mark.parametrize("forbidden_field", sorted(FORBIDDEN_FIELDS))
def test_forbidden_fields_not_exposed(forbidden_field):
    response = get_appointment(TOKEN_A, OWN_APPOINTMENT)
    assert response.status_code == 200
    assert forbidden_field not in response.json()
~~~

**Giới hạn ví dụ:** kiểm tra \`set(data)\` chỉ bắt trường ngoài allowlist ở cấp cao nhất; cần **schema validation đệ quy** với object lồng nhau và array. Kiểm thử một chuỗi canary không thay thế việc kiểm tra toàn bộ dữ liệu hoặc log. Trong thực tế, phải bổ sung role khác, thay đổi quan hệ quyền, tìm kiếm, bulk/export, lỗi, side effect và chính sách lựa chọn. Không dùng token sản xuất hoặc người thật làm fixture.

### 12.1. Kiểm thử contract và thay đổi schema

Đặt trong CI các kiểm tra như:

- Endpoint chỉ trả trường nằm trong schema được duyệt cho từng vai trò/phạm vi.
- **Trường mới** trên response, event, protobuf hoặc GraphQL phải được phân loại trước khi công bố.
- Mỗi field có nguồn, mục đích, người được nhận và quy tắc che phù hợp.
- Token của test actor quyền thấp **không** thấy trường nhạy cảm ngay cả khi gọi nested/bulk endpoint.
- Không có dữ liệu cá nhân trong response lỗi hoặc chuỗi log dùng để debug.

Không nên chỉ snapshot toàn bộ JSON vì snapshot có thể vô tình được cập nhật cùng với lỗi lộ dữ liệu. Test cần có **denylist cho trường nhạy cảm và allowlist theo hợp đồng**, review thay đổi một cách có chủ đích.

### 12.2. Kiểm thử theo thuộc tính (property-based) và fuzzing

Có thể tạo nhiều biến thể ID, tenant, role, quyền đối tượng, tham số lọc, trường lồng nhau và chuỗi dữ liệu. Các bất biến phù hợp:

1. Đổi actor sang actor không có quyền **không** làm xuất hiện dữ liệu thuộc bản ghi của người khác.
2. Thêm field vào request **không** thay đổi thuộc tính chỉ dành cho quản trị.
3. Sau khi chặn một mục đích xử lý, mọi đường gửi event thuộc mục đích đó đều bị chặn trong phạm vi đã định.
4. Lỗi parse, lỗi DB và timeout **không** làm rò bí mật hoặc dữ liệu cá nhân qua response/log.

Fuzzing phải được chạy trong môi trường được phép, với hạn mức và dữ liệu giả. Các bất biến cần ràng buộc với mô hình quyền thực tế; tránh tạo một bài test vừa đọc giá trị mong đợi từ cùng hàm chính sách mà code sản phẩm cũng sử dụng, vì có thể che khuất lỗi chính sách chung.

## 13. Test data, môi trường và bằng chứng kiểm thử

### 13.1. Dữ liệu giả cần đủ phong phú

Để phát hiện lỗi thực tế, nên có:

- Hai hoặc nhiều tenant với ID gần nhau và dữ liệu có cấu trúc tương đồng.
- Hai người dùng cùng tenant nhưng không có quyền với hồ sơ của nhau.
- Nhân viên được giao và không được giao cùng loại công việc.
- Hồ sơ có trường nhạy cảm, trường null, dữ liệu nhiều ngôn ngữ, ký tự đặc biệt và nested object.
- Bản ghi đã hết thời hạn, đã xóa mềm, đang bị hạn chế xử lý hoặc đang trong yêu cầu quyền chủ thể.
- Người đã phản đối marketing, người chưa lựa chọn và người có lựa chọn khác theo từng mục đích.
- Sự kiện đang nằm trong queue khi quyền hoặc lựa chọn thay đổi.

Tốt nhất dùng **synthetic data** có thể tái tạo, không gắn với người thật. Nếu thật sự cần dữ liệu đại diện được xử lý từ môi trường thực, phải có chính sách và biện pháp bảo vệ riêng; không mặc định thay tên là đủ ẩn danh.

### 13.2. Môi trường phải có điểm quan sát

Một môi trường thử nghiệm quyền riêng tư nên có khả năng quan sát:

- Dữ liệu trước/sau trong DB thử nghiệm và cache.
- Request đã tới gateway, endpoint và các service phụ thuộc.
- Message trong queue, consumer, webhook và hệ thống mô phỏng đối tác.
- Log/tracing/audit có cơ chế lọc dữ liệu nhạy cảm.
- Trạng thái preference, phê duyệt và lifecycle job.

Với đối tác bên ngoài, dùng **mock/stub hoặc môi trường sandbox** để xác minh payload, thời điểm gửi và số lần retry. Không gửi dữ liệu giả chưa kiểm soát vào tích hợp sản xuất nếu chưa được phép, vì nó có thể tạo bản sao khó dọn.

### 13.3. Giữ bằng chứng nhưng giảm thu thập

Một báo cáo lỗi privacy nên ghi **test case ID, route, vai trò giả, tenant giả, purpose, thời điểm, rule/contract vi phạm, tham chiếu request, trường bị lộ và mức độ ảnh hưởng**. Nếu cần ảnh chụp hoặc log, che nội dung nhạy cảm; không sao chép credential hoặc nguyên payload vào hệ thống quản lý công việc.

Khung ví dụ:

~~~text
Test ID: PRIV-API-014
Endpoint: GET /v1/appointments/{id}
Actor: test_support_unassigned
Target: apt_qa_owner_a
Expected: 403 hoặc 404, không lộ dữ liệu
Observed: 200, trả về contactMasked và sensitiveNotes
Impact: Người hỗ trợ không được giao có thể đọc dữ liệu cá nhân
Evidence: trace_ref_qa_014 (đã loại bỏ nội dung nhạy cảm)
Priority: theo độ nhạy cảm, khả năng khai thác, độ rộng dữ liệu và chính sách
~~~

Lỗi privacy cần có **mô tả tác động trên chủ thể dữ liệu**, không chỉ mã trạng thái HTTP. Ưu tiên sửa theo rủi ro thực tế và phạm vi ảnh hưởng; một endpoint nội bộ có thể vẫn có mức rủi ro cao nếu một token bị chiếm cho phép xuất dữ liệu hàng loạt.

## 14. Quy trình tích hợp kiểm thử privacy vào SDLC

| Giai đoạn | Hoạt động | Sản phẩm kiểm chứng |
|---|---|---|
| Thiết kế API | Phân loại dữ liệu, mục đích, vai trò, luồng chia sẻ và retention | Data-flow diagram, policy/contract của endpoint |
| Review thay đổi | Xác định trường mới, consumer mới, quyền mới và side effect | Danh sách rủi ro và test case bắt buộc |
| Phát triển | Unit test chính sách; test serializer, validation và lọc trường | Test dương/âm ở cấp code |
| Tích hợp | Kiểm tra giữa gateway, services, queue, cache, log và mock đối tác | Bằng chứng không lộ dữ liệu qua nhiều lớp |
| CI | Chạy contract/privacy regression với fixtures tổng hợp | Kết quả build và danh sách kiểm tra |
| Trước phát hành | Kiểm tra thay đổi nhạy cảm, test quyền/consent/DSR và luồng export | Quyết định chấp nhận rủi ro có chủ sở hữu |
| Vận hành | Quan sát sự kiện truy cập/giải mã/xuất, cảnh báo, xử lý sự cố | Audit và cải thiện kiểm soát theo dữ kiện |

**Mỗi thay đổi có thể làm phát sinh rủi ro mới:** thêm field vào schema, cho thêm một consumer vào event topic, thay thư viện serialization, bật cache/CDN, thay đổi cách xác thực liên service hoặc thêm hệ thống analytics. Vì vậy kiểm thử privacy là hoạt động liên tục, không phải một lần pentest trước ngày phát hành.

### 14.1. Đánh giá tác động quyền riêng tư

Với hệ thống xử lý quy mô lớn, dữ liệu nhạy cảm, chia sẻ nhiều bên hoặc mục đích mới, cần xem xét đánh giá tác động quyền riêng tư theo khuôn khổ áp dụng. Kết quả đánh giá nên đi xuống **acceptance criteria** của endpoint: trường được phép, độ rộng truy vấn, mục đích, bên nhận, giữ dữ liệu và hành vi thu hồi quyền. Ngược lại, kết quả test và log sự cố có thể cung cấp bằng chứng để cập nhật đánh giá rủi ro.

## 15. Kịch bản tổng hợp: endpoint xuất dữ liệu khách hàng

Giả sử service có endpoint **POST /v1/customers/export**, dùng để tạo file CSV cho tác vụ chăm sóc khách hàng. Chỉ người phụ trách nhóm khách hàng được phép export các trường cần thiết, có mục đích nghiệp vụ và phê duyệt khi vượt ngưỡng được cấu hình.

**Kịch bản chuẩn:**

1. Nhân viên được giao gửi yêu cầu cho nhóm khách hàng thuộc trách nhiệm, chọn purpose **customer_support** và chỉ yêu cầu trường đã duyệt.
2. API xác thực, phân quyền người gọi và danh sách khách hàng, kiểm tra mục đích, giới hạn bản ghi, trạng thái phê duyệt.
3. File xuất được tạo ở kho tạm có quyền truy cập ngắn hạn. Endpoint trả **202 Accepted** cùng mã export; chưa tuyên bố file đã được tải.
4. Khi tải, hệ thống kiểm tra danh tính/quyền và thời hạn artifact; audit ghi ai yêu cầu, ai tải, nhóm dữ liệu và kết quả, **không lưu bản rõ CSV trong log**.
5. Artifact hết hạn, bị thu hồi hoặc xóa theo chính sách; nếu bản xuất được chia sẻ, cần kiểm soát đích và vòng đời bản sao liên quan.

**Các ca âm cần thực hiện:**

| Ca | Thao tác thử | Kỳ vọng |
|---|---|---|
| Export khác tenant | Đưa customerId từ tenant khác vào danh sách | Không trả dữ liệu thuộc tenant khác |
| Over-request trường | Yêu cầu nationalId, fullPhone dù quyền chỉ cho tên và phần số đã che | Chặn hoặc loại theo hợp đồng; không tạo file chứa trường bị cấm |
| Vượt hạn mức | Chia yêu cầu thành nhiều batch nhỏ liên tục | Giới hạn/tổng hợp theo chính sách, có giám sát hành vi xuất |
| Thiếu phê duyệt | Xuất tập dữ liệu vượt ngưỡng | Từ chối hoặc chờ phê duyệt; không tạo file trước khi được cho phép |
| Đổi người tải | Dùng exportId hoặc URL trên phiên tài khoản khác | Không cấp quyền tải sai người |
| Hết hạn quyền | Thu hồi quyền nhân viên rồi thử tải file | Chính sách thu hồi áp dụng như đã thiết kế |
| Rò log | Kích hoạt lỗi tạo CSV có canary | Log/trace/alert không chứa hàng dữ liệu hoặc token |
| File tồn quá hạn | Đẩy thời gian thử nghiệm quá TTL của artifact | Không tải được, và job dọn có bằng chứng xử lý |
| Chia sẻ ngoài mục đích | Đổi đích sang tài khoản/đối tác không được phê duyệt | Không gửi; có sự kiện từ chối tối thiểu |

Điểm đặc biệt là **xác nhận nội dung file** sau khi tạo: chỉ kiểm tra 202/200 sẽ bỏ sót lỗi lọc trường, rò dữ liệu qua file ZIP, metadata của CSV hoặc URL tải. Test cần kiểm tra bản xuất bằng quyền test được ủy nhiệm và xóa artifact kiểm thử sau khi hoàn thành.

## 16. Checklist rà soát endpoint trước khi phát hành

- [ ] Mỗi endpoint có **purpose, data classification, chủ sở hữu và danh sách bên nhận** rõ ràng.
- [ ] Đã có ma trận actor – tenant – object – purpose – field, gồm cả các trường hợp từ chối.
- [ ] API kiểm tra **quyền trên từng đối tượng**, từng trường và hành động riêng như export/delete/share.
- [ ] Response chỉ chứa trường được phép; nested object, query chọn trường, filter, sort và bulk không vượt chính sách.
- [ ] Request validation từ chối mass assignment, không lưu thừa trường cá nhân ngoài mục đích.
- [ ] Lựa chọn đồng ý, phản đối hoặc thu hồi có hiệu lực đúng phạm vi ở cả client, backend, queue và đối tác.
- [ ] Endpoint thực hiện quyền của chủ thể xác minh danh tính, phạm vi, trạng thái xử lý và thời hạn lưu/xóa.
- [ ] Error, redirect, URL, header, cursor, cache, log và trace không tiết lộ dữ liệu ngoài quyền.
- [ ] Gateway, service, DB, broker, consumer và bên nhận có kiểm thử tích hợp với định danh và purpose context phù hợp.
- [ ] GraphQL resolver, gRPC/WebSocket stream, webhook và batch export được kiểm thử theo đặc thù công nghệ.
- [ ] Fixtures dùng dữ liệu tổng hợp; token test có quản lý; bằng chứng test đã loại bí mật/dữ liệu cá nhân không cần thiết.
- [ ] Có kiểm thử tự động cho các bất biến privacy và review khi schema, quyền, SDK hoặc consumer thay đổi.
- [ ] Rủi ro còn lại được ghi nhận và chuyển vào đánh giá tác động quyền riêng tư khi cần.

## 17. Câu hỏi tự kiểm tra

**Câu 1.** Một endpoint trả 200 với dữ liệu đúng của người dùng A nhưng kèm cả số giấy tờ tùy thân mà màn hình không sử dụng. Đây là lỗi gì?

**Gợi ý:** Lỗi **tối thiểu hóa dữ liệu/overfetching**. API chức năng có thể đúng, nhưng response đang mở rộng dữ liệu cá nhân ngoài mục đích. Cần schema allowlist và test field-level.

**Câu 2.** Tài khoản nhân viên hỗ trợ có quyền đọc cuộc hẹn nhưng không thuộc nhóm phụ trách bệnh nhân A. Vì sao test role=SUPPORT chưa đủ?

**Gợi ý:** Quyền còn phụ thuộc quan hệ với hồ sơ, tenant, mục đích và các thuộc tính khác. Phải thử nhân viên được giao và không được giao.

**Câu 3.** Từ chối request xuất dữ liệu với 403 đã đủ xác minh privacy chưa?

**Gợi ý:** Chưa. Cần kiểm tra không có file hoặc job export được tạo, không có sự kiện gửi cho bên thứ ba, response/log không chứa dữ liệu và không tồn tại đường tải bỏ qua quyền.

**Câu 4.** Người dùng rút lại đồng ý marketing nhưng một worker vẫn gửi sự kiện đã xếp hàng trước đó. Cần kiểm thử chỗ nào?

**Gợi ý:** Hệ thống backend, event broker, thời điểm worker kiểm tra lại trạng thái lựa chọn, retry và kênh gửi đối tác. Test trên frontend không bao phủ luồng này.

**Câu 5.** Vì sao xóa một bản ghi ở DB nguồn chưa đủ chứng minh đã xử lý yêu cầu xóa?

**Gợi ý:** Dữ liệu có thể còn ở cache, index, backup, event, BI, artifact xuất hoặc bên nhận. Việc xóa phải theo đúng phạm vi/quy định và có trạng thái phản ánh bằng chứng.

## 18. Ghi nhớ

Kiểm thử privacy của endpoint cần kiểm tra không chỉ **ai gọi được API**, mà còn **ai đang được truy cập, dữ liệu nào được trả hoặc ghi, vì mục đích gì, dữ liệu đi tiếp đến đâu và tồn tại bao lâu**. Mô hình hiệu quả kết hợp ma trận quyền, hợp đồng trường dữ liệu, kiểm thử tác động phụ và quan sát các lớp API, microservice, queue, cache, log và bên thứ ba. Các tiêu chí đó là cách đưa **Privacy by Design**, giảm thu thập, minh bạch, giới hạn chia sẻ, lưu giữ, xóa và quyền của chủ thể dữ liệu thành bằng chứng kỹ thuật có thể lặp lại trong vòng đời phát triển phần mềm.
