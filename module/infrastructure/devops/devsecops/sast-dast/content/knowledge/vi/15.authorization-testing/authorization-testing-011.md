# Kết hợp tự động hóa với kiểm thử thủ công đối với logic nghiệp vụ

## 1. Tại sao phân quyền không thể được kiểm thử chỉ bằng một scanner?

Một API của nền tảng học tập có thể trả HTTP `200 OK` khi học viên xem bài nộp của mình. Điều đó chưa chứng minh API an toàn: học viên có đọc được bài của người khác không, giảng viên có xem được lớp ngoài phạm vi phụ trách không, và bài đã chấm có thể bị sửa sau khi công bố điểm không? Các câu hỏi này phụ thuộc **quan hệ giữa danh tính, đối tượng, hành động và trạng thái nghiệp vụ**. Một công cụ quét HTTP thường không tự biết những quan hệ đó.

**Kiểm thử phân quyền (authorization testing)** xác minh rằng mỗi hành động chỉ được thực hiện bởi đúng chủ thể, trên đúng tài nguyên, trong đúng ngữ cảnh. Lỗi có thể xảy ra ngay cả khi người dùng đã đăng nhập, token hợp lệ, HTTPS hoạt động và dữ liệu đầu vào được validate tốt.

Chương **Kiểm thử phân quyền** của module `DEVSECOPS_SAST_DAST` tập trung kết hợp:

- **Kiểm thử tự động:** các phép kiểm tra API, integration test, policy test, security regression, DAST có cấu hình xác thực và các rule SAST có liên quan.
- **Kiểm thử thủ công có phương pháp:** phân tích quy tắc nghiệp vụ với chủ sản phẩm, vẽ trạng thái/quan hệ, đặt giả thuyết về đường vượt quyền, kiểm tra các ca ngoại lệ và xác minh hậu điều kiện.
- **SAST và DAST bổ trợ:** Semgrep/CodeQL giúp tìm đường mã hoặc API nguy hiểm, OWASP ZAP giúp quan sát hành vi ứng dụng đang chạy. Không có công cụ đơn lẻ nào thay thế việc xác định **quyền kỳ vọng theo nghiệp vụ**.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **authentication** (ai đang đăng nhập) với **authorization** (ai được làm gì trên đối tượng nào).
2. Nhận diện BOLA/IDOR, BFLA, vượt quyền theo vai trò, tenant, thuộc tính và trạng thái.
3. Xây bảng quyết định quyền theo `subject × action × resource × context` và chuyển bảng thành test tự động.
4. Phân tích một hành trình nghiệp vụ nhiều bước, phát hiện khoảng trống mà spider/active scan tổng quát dễ bỏ sót.
5. Thiết kế test Java/Spring và API có cả **phản hồi HTTP lẫn hậu điều kiện dữ liệu**.
6. Phối hợp ZAP, Semgrep, CodeQL, manual review và kiểm thử hồi quy trong CI/CD.

## 2. Mô hình phân quyền: từ vai trò đến ngữ cảnh

Một quyết định phân quyền có thể được viết khái quát:

\[
\operatorname{Allow}(subject, action, resource, context) \in \{\mathrm{true}, \mathrm{false}\}
\]

Trong đó:

| Thành phần | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Subject** | Chủ thể đã xác thực, danh tính dịch vụ hoặc người dùng | Học viên A, giảng viên G1, tài khoản worker |
| **Action** | Hành động đang yêu cầu, không chỉ HTTP method | Xem điểm, sửa bài, công bố điểm, xuất dữ liệu |
| **Resource** | Đối tượng thực tế bị truy cập hay thay đổi | Bài nộp S42, khóa học C7, bảng điểm lớp L1 |
| **Context** | Quan hệ và điều kiện tại thời điểm quyết định | Chủ sở hữu, lớp phụ trách, tenant, trạng thái bài, hạn nộp |

**Không lấy `role=teacher` từ HTTP request rồi coi là danh tính đáng tin.** Vai trò và các claim cần xuất phát từ cơ chế xác thực, được máy chủ xác minh và áp dụng chính sách. Tuy nhiên, có vai trò `TEACHER` vẫn không chứng minh người đó phụ trách **mọi** lớp học.

### 2.1. Các mô hình thường phối hợp

| Mô hình | Cách quyết định | Ví dụ | Giới hạn nếu dùng đơn lẻ |
| --- | --- | --- | --- |
| **RBAC** (role-based) | Quyền dựa trên vai trò | `TEACHER` có quyền khởi tạo chấm bài | Chưa biết giảng viên đang phụ trách lớp nào |
| **ABAC** (attribute-based) | Quyền dựa trên thuộc tính subject/resource/context | Chỉ cho sửa khi `state=DRAFT` và trước hạn | Cần dữ liệu thuộc tính đúng và cập nhật |
| **ReBAC** (relationship-based) | Quyền dựa trên quan hệ giữa các đối tượng | Giảng viên G1 phụ trách khóa C7 | Quan hệ có thể thay đổi giữa các request |
| **Ownership/tenant scoping** | Quyền gắn với chủ sở hữu/tenant | A chỉ đọc bài của A trong tenant T1 | Nếu lọc sai tenant ở một API phụ, dữ liệu vẫn có thể lộ |
| **Policy engine/PDP** | Tập trung đánh giá chính sách | Gọi `canPublishGrade(actor, submission)` | Cần đảm bảo mọi điểm thực thi đều gọi policy đúng lúc |

Trong thực tế, hệ thống thường kết hợp các mô hình. Một quyết định có thể yêu cầu **đúng role, đúng quan hệ lớp học, đúng tenant và đúng trạng thái bài nộp** cùng lúc.

### 2.2. Ba nguyên tắc thiết kế

1. **Deny by default:** khi không đủ căn cứ về quyền, từ chối hoặc chuyển sang quy trình kiểm chứng thay vì mặc định cho phép.
2. **Least privilege:** chỉ cấp hành động, tài nguyên và phạm vi cần thiết.
3. **Kiểm tra tại điểm sử dụng:** Service/Repository phải áp quyền lên **đúng tài nguyên thực sự đọc hoặc ghi**; không chỉ tin frontend đã ẩn nút hay gateway đã cho route đi qua.

Việc dùng `@PreAuthorize` hoặc rule ở gateway là hữu ích nhưng không thay thế kiểm soát quyền đối tượng nếu policy cần thông tin chủ sở hữu của từng bản ghi.

## 3. Những nhóm lỗi phân quyền cần kiểm tra

| Nhóm | Dấu hiệu | Ví dụ trong hệ thống học tập | Phép thử quan trọng |
| --- | --- | --- | --- |
| **BOLA/IDOR** – quyền cấp đối tượng | Biết ID của đối tượng khác là có thể truy cập | A đọc `/api/submissions/S42` thuộc B | A/B với ID và owner đã xác định |
| **BFLA** – quyền cấp chức năng | Người dùng quyền thấp gọi hành động chỉ dành cho vai trò cao | Học viên gọi endpoint công bố điểm | Vai trò học viên/giảng viên trên cùng operation |
| **Cross-tenant access** | Đối tượng từ tenant khác vẫn truy cập được | T1 xem dữ liệu bảng điểm T2 | Dữ liệu A/B thuộc tenant khác nhau |
| **Quan hệ nghiệp vụ** | Role đúng nhưng không đúng lớp/đối tượng phụ trách | G2 sửa điểm lớp do G1 phụ trách | Giảng viên đúng lớp và ngoài lớp |
| **Field-level authorization** | Người dùng sửa trường không được phép | Học viên gửi thêm `grade` trong JSON PATCH | Kiểm tra trường/thuộc tính đã thay đổi |
| **State-dependent authorization** | Quyền thay đổi theo vòng đời đối tượng | Bài đã `GRADED` vẫn cho sửa | Test cùng action ở `DRAFT` và `GRADED` |
| **Workflow bypass** | Bỏ qua bước bắt buộc bằng cách gọi thẳng endpoint cuối | Công bố điểm chưa được duyệt | Request trực tiếp khi thiếu tiền điều kiện |
| **Bulk/export authorization** | Truy vấn tổng hợp thiếu scope dù endpoint đơn đúng | Export toàn bộ lớp khác | So sánh tập kết quả được phép với toàn bộ kết quả |
| **Asynchronous authorization** | Queue/worker xử lý hành động dựa trên claim cũ hoặc thiếu kiểm tra | Job gửi từ A ghi dữ liệu lớp B | Test job với đúng identity và trạng thái lúc thực thi |

**Cùng một chức năng có thể mắc nhiều nhóm lỗi.** Chẳng hạn `PATCH /api/submissions/{id}` có thể thiếu kiểm tra ownership và đồng thời bind một trường `score` từ request. Cần phân biệt các nguyên nhân để sửa đúng, không chỉ bổ sung một kiểm tra role chung.

## 4. Authentication không phải authorization

Ví dụ:

```http
GET /api/students/202/results HTTP/1.1
Host: staging.learning.example.test
Authorization: Bearer <valid-student-A-test-token>
```

Ở đây, token của học viên A có thể **hợp lệ**, nhưng bản ghi `202` có thể thuộc học viên B. Máy chủ phải kiểm tra quyền với **đúng bản ghi 202** và dữ liệu được trả về. Nếu API chỉ kiểm tra “đã đăng nhập” hoặc `hasRole("STUDENT")`, hệ thống chưa xác minh ownership.

### 4.1. Phân biệt các lớp kiểm soát

```mermaid
flowchart TD
    A["HTTP request + session/token"] --> B{"Authentication hợp lệ?"}
    B -->|"Không"| C["Từ chối / yêu cầu xác thực"]
    B -->|"Có"| D{"Role / chức năng được phép?"}
    D -->|"Không"| E["Từ chối theo hợp đồng API"]
    D -->|"Có"| F{"Quan hệ, tenant, state<br/>và đối tượng được phép?"}
    F -->|"Không"| E
    F -->|"Có"| G["Service thực hiện hành động"]
    G --> H["Postcondition / audit"]
```

Kết quả từ chối có thể là `403 Forbidden` hoặc `404 Not Found` để không tiết lộ sự tồn tại của tài nguyên, tùy hợp đồng API. **Tiêu chí bảo mật là không lộ dữ liệu và không thực hiện hành động trái quyền**, không bắt buộc mọi dự án phải dùng duy nhất một HTTP status.

### 4.2. Không tin quyền từ frontend

Ẩn nút “Công bố điểm” bằng JavaScript chỉ thay đổi giao diện, không ngăn người dùng gửi HTTP request đến endpoint. Tương tự, dùng ID từ hidden field hoặc URL không tạo ra quyền sở hữu. Mọi hành động nhạy cảm phải được kiểm tra lại phía máy chủ.

## 5. Bắt đầu từ chính sách nghiệp vụ, không bắt đầu từ payload

Một người kiểm thử hiệu quả trước hết đặt câu hỏi với chủ sản phẩm, thiết kế API và nhóm phát triển:

- Ai có thể tạo, đọc, cập nhật, xóa hoặc công bố đối tượng này?
- Quyền phụ thuộc vào **chủ sở hữu, lớp, khóa học, tổ chức/tenant** hoặc trạng thái nào?
- Khi người dùng chuyển lớp, giảng viên bị gỡ quyền hay tài khoản bị khóa, phiên/token cũ có còn quyền không?
- Hành động nào bắt buộc qua phê duyệt hoặc thứ tự bước nhất định?
- Có API bulk, export, search, webhook hoặc worker nào dùng cùng tài nguyên không?
- Một thất bại phân quyền được biểu diễn như thế nào? Tài nguyên có được phép lộ sự tồn tại không?
- Nếu bị từ chối, liệu request vẫn có thể ghi bản ghi, tạo event, gửi email hoặc thay đổi cache không?

Không cần xin bí mật sản xuất hoặc tài khoản thật để trả lời các câu hỏi. **Dữ liệu và tài khoản thử nghiệm** được chủ hệ thống phê duyệt là đủ để xây ma trận quyền đáng tin cậy.

### 5.1. Viết chính sách như bảng quyết định

Giả sử hệ thống cho học viên tự nộp bài và giảng viên chấm bài của khóa mình phụ trách:

| Chủ thể | Hành động | Tài nguyên và trạng thái | Chính sách kỳ vọng |
| --- | --- | --- | --- |
| Student A | Xem bài | Bài của A, mọi trạng thái được phép xem | **Allow**, chỉ trường được phép |
| Student A | Xem bài | Bài của B | **Deny** |
| Student A | Sửa nội dung | Bài của A ở `DRAFT` | **Allow** khi còn hạn theo policy |
| Student A | Sửa nội dung | Bài của A ở `SUBMITTED`/`GRADED` | **Deny** hoặc quy trình xin mở lại |
| Student A | Chấm điểm | Bất kỳ bài nào | **Deny** |
| Teacher G1 | Chấm điểm | Bài thuộc khóa C7 do G1 phụ trách, trạng thái `SUBMITTED` | **Allow** |
| Teacher G1 | Chấm điểm | Bài của khóa C8 không phụ trách | **Deny** |
| Teacher G2 | Xem bảng điểm | Lớp do G1 phụ trách | **Deny**, trừ chính sách ủy quyền cụ thể |
| Admin test | Điều chỉnh quyền | Tài nguyên trong phạm vi quản trị | **Allow** theo quyền chức năng, audit và điều kiện bổ sung |
| Guest | Truy cập bài riêng tư | Bất kỳ | **Deny** |

Đây là **chính sách giả định để dạy cách kiểm thử**, không phải quy định mặc định cho mọi nền tảng học tập. Nếu hệ thống cho giảng viên đồng phụ trách hoặc học viên làm nhóm, phải bổ sung quan hệ đó vào bảng.

### 5.2. Có trường hợp hợp lệ và không hợp lệ

Test chỉ kiểm tra `Deny` dễ dẫn tới tình trạng “chặn tất cả cũng pass”. Mỗi policy cần có **positive test** chứng minh người đúng quyền vẫn thao tác được và **negative test** chứng minh người sai quyền bị từ chối. Nếu quyền có điều kiện, thêm boundary test ở trước/sau chuyển trạng thái hoặc tại ranh giới tenant.

## 6. Thiết kế ma trận kiểm thử có thể tự động hóa

### 6.1. Mỗi ca là một quyết định có ngữ cảnh

Một test case có thể mô tả:

\[
T=(identity,\ operation,\ object,\ precondition,\ expected,\ postcondition)
\]

Các thành phần:

- `identity`: tài khoản test/role/tenant, lấy từ luồng xác thực thật của môi trường test.
- `operation`: HTTP method, route, payload và hành động nghiệp vụ.
- `object`: ID tài nguyên **đã được gắn owner/quan hệ** trong fixture.
- `precondition`: trạng thái bài, deadline, quyền lớp, feature flag, token.
- `expected`: cho phép hay từ chối, status/body theo hợp đồng.
- `postcondition`: dữ liệu, sự kiện, lịch sử quyền hoặc trạng thái thực sự sau request.

### 6.2. Ma trận đề xuất cho API bài nộp

| ID | Operation | Identity / object | State | Expected | Cần xác minh thêm |
| --- | --- | --- | --- | --- | --- |
| **AUTH-01** | `GET /submissions/{id}` | A / bài A | `DRAFT` | Allow | Chỉ trả trường thuộc quyền |
| **AUTH-02** | Cùng GET | A / bài B | `DRAFT` | Deny | Không lộ nội dung B |
| **AUTH-03** | Cùng GET | Guest / bài A | `DRAFT` | Deny | Không lộ nội dung A |
| **AUTH-04** | `PATCH /submissions/{id}` | A / bài A | `DRAFT` | Allow | Title được đổi đúng |
| **AUTH-05** | Cùng PATCH | A / bài B | `DRAFT` | Deny | Title B không đổi |
| **AUTH-06** | Cùng PATCH | A / bài A | `GRADED` | Deny | Điểm và bài giữ nguyên |
| **AUTH-07** | `POST /submissions/{id}/submit` | A / bài A | `UPLOADED` | Allow | State thành `SUBMITTED` |
| **AUTH-08** | Cùng POST | B / bài A | `UPLOADED` | Deny | Không phát sự kiện submit |
| **AUTH-09** | `POST /submissions/{id}/grade` | Teacher G1 / lớp C7 | `SUBMITTED` | Allow | Điểm đúng, audit đúng |
| **AUTH-10** | Cùng POST | Teacher G2 / lớp C7 | `SUBMITTED` | Deny | Không ghi điểm |
| **AUTH-11** | Cùng POST | Student A / bài A | `SUBMITTED` | Deny | Không đổi điểm |
| **AUTH-12** | `GET /courses/{id}/grades/export` | Teacher G1 / C7 | `GRADED` | Allow | Chỉ lớp C7, trường hợp lệ |
| **AUTH-13** | Cùng export | Teacher G1 / C8 | `GRADED` | Deny | Không tạo tệp xuất trái quyền |
| **AUTH-14** | `PATCH /submissions/{id}` có trường `grade` | Student A / bài A | `DRAFT` | Deny field update | Không mass assign điểm |
| **AUTH-15** | `DELETE /submissions/{id}` | A / bài B | `DRAFT` | Deny | Bản ghi B còn nguyên |
| **AUTH-16** | API đọc danh sách | A / tenant T1 | Bản ghi T1/T2 | Filter | Không có dữ liệu T2 |

Ma trận này **không phải toàn bộ hệ thống**. Cần thêm các ca theo chính sách thật: chuyển lớp, giảng viên ủy quyền, deadline, khóa tài khoản, hệ thống nhiều tenant, bulk operations và phiên quyền thay đổi.

### 6.3. Tránh tổ hợp vô nghĩa

Nếu có 10 role, 20 route, 5 state và 3 tenant, tích Đề-các tạo hàng nghìn ca chưa chắc hữu ích. Chọn ca theo:

1. Mỗi **ranh giới quyền** có ít nhất một ca cho phép và một ca từ chối.
2. Các cặp role–resource nhạy cảm được kiểm tra chéo.
3. Các **state transition** thay đổi quyền có ca trước/sau.
4. Các đường khác nhau tới cùng tài nguyên (detail, search, export, bulk, worker) được đối chiếu.
5. Các hành động rủi ro cao như xuất dữ liệu cá nhân, công bố điểm và cấp quyền có ưu tiên hơn trường ít nhạy cảm.

Mục tiêu là **coverage theo chính sách/rủi ro**, không chỉ số lượng request.

## 7. Kiểm thử thủ công: phần mà tự động hóa không tự biết

### 7.1. Thủ công không đồng nghĩa kiểm thử tùy hứng

Kiểm thử thủ công có cấu trúc gồm:

1. **Hiểu nghiệp vụ:** đọc hợp đồng API và mô tả quyền đã được duyệt, hỏi chủ sản phẩm về ngoại lệ.
2. **Lập giả thuyết:** một thao tác có thể bị gọi trực tiếp, đổi ID, đổi quan hệ hoặc thay đổi thứ tự bước.
3. **Chuẩn bị fixture:** người A/B, lớp C7/C8, tenant T1/T2, bản ghi ở các state.
4. **Thực hiện trong scope:** gọi API bằng những danh tính test có quyền kiểm thử, quan sát phản hồi.
5. **Kiểm chứng hậu điều kiện:** đối chiếu bản ghi, audit event hoặc state qua API/test hook được phép.
6. **Ghi quyết định:** confirmed, suspected, false positive, coverage gap; lý do và người xử lý.
7. **Chuyển phát hiện thành regression test:** biến ca từng bị lỗi thành kiểm thử ổn định cho CI.

### 7.2. Một chuỗi câu hỏi hay bị bỏ sót

| Câu hỏi thủ công | Vì sao scanner khó tự trả lời? | Test bổ sung |
| --- | --- | --- |
| Giảng viên có thể chấm bài của lớp không phụ trách không? | Phải biết quan hệ G1–C7, G2–C8 | Kiểm thử hai role với fixture lớp |
| Học viên có thể sửa bài sau hạn chót không? | Deadline là chính sách nghiệp vụ | Dùng test clock và state phù hợp |
| Sau khi giảng viên bị gỡ quyền, token cũ còn quyền không? | Quyền thay đổi theo thời gian | Test cập nhật quan hệ rồi gọi lại |
| Có thể công bố điểm khi chưa duyệt không? | Phải biết các bước phê duyệt | Thử gọi thẳng bước cuối trong trạng thái trước duyệt |
| API export có lọc đúng tenant không? | Response chứa tập bản ghi, không chỉ một ID | Kiểm tra tập kết quả và số dòng |
| Worker chạy job sau khi quyền đã bị thu hồi có hợp lệ không? | Xử lý bất đồng bộ và thời điểm kiểm tra quyền | Integration test worker với policy về thời gian |
| Cho phép sửa một trường có làm đổi trường nhạy cảm khác không? | Object mapper có thể bind thuộc tính ẩn | Test mass assignment và trạng thái DB |

**Mỗi câu trả lời phụ thuộc chính sách thực của ứng dụng.** Không tự gắn nhãn lỗi nếu chủ sản phẩm đã định nghĩa một quyền đặc biệt có căn cứ; đồng thời không chấp nhận giải thích “đây là admin” nếu không có chính sách cụ thể.

## 8. Hành trình nghiệp vụ: quyền thay đổi qua các bước

### 8.1. Mô hình vòng đời bài nộp

```mermaid
stateDiagram-v2
    [*] --> DRAFT: Học viên tạo bài
    DRAFT --> UPLOADED: Tải tệp
    UPLOADED --> SUBMITTED: Xác nhận nộp
    SUBMITTED --> UNDER_REVIEW: Giảng viên nhận chấm
    UNDER_REVIEW --> GRADED: Công bố điểm
    GRADED --> [*]
```

Đây là một state machine **giả định**. Quyền của cùng một user trên cùng bài nộp thay đổi theo trạng thái:

- `DRAFT`: chủ sở hữu có thể sửa nội dung.
- `SUBMITTED`: chủ sở hữu chỉ xem; sửa cần quy trình trả bài.
- `UNDER_REVIEW`: giảng viên được phân công có thể chấm nhưng chưa được công bố nếu thiếu phê duyệt.
- `GRADED`: điểm đã công bố; điều chỉnh yêu cầu quyền riêng và audit.

Kiểm thử ở trạng thái `DRAFT` không chứng minh hành vi tại `GRADED`.

### 8.2. Workflow bypass và trực tiếp gọi bước cuối

Một UI có thể ẩn nút “Công bố điểm” cho tới khi giảng viên xác nhận, nhưng API vẫn có thể chấp nhận:

```http
POST /api/submissions/S42/publish-grade HTTP/1.1
Host: staging.learning.example.test
Authorization: Bearer <teacher-G1-test-token>
Content-Type: application/json

{"grade":9.0}
```

Nếu bài S42 **chưa được duyệt** mà API vẫn công bố điểm, đây có thể là lỗi bỏ qua bước nghiệp vụ. Để kết luận, phải xác minh chính sách yêu cầu duyệt, fixture đang ở state nào và điểm có thực sự được công bố.

**Chỉ kiểm tra response `403` hay `409` chưa đủ:** việc ghi điểm hoặc phát sự kiện có thể đã xảy ra trước khi lỗi được trả về. Cần so sánh trước/sau và bảo đảm transaction/worker không tạo hậu quả trái quyền.

### 8.3. Các thời điểm cần nghĩ tới

| Thời điểm | Câu hỏi |
| --- | --- |
| **Trước thao tác** | Quyền, role, owner và state đã được kiểm tra chưa? |
| **Trong transaction** | Có cập nhật từ yêu cầu đồng thời làm điều kiện quyền thay đổi không? |
| **Sau thao tác** | Bản ghi, sự kiện, email hoặc cache có bị thay đổi trái quyền không? |
| **Trong queue/worker** | Job được tạo bởi ai; khi thực thi quyền có cần kiểm tra lại? |
| **Sau revoke/change role** | Session/token và cache quyết định quyền có phản ánh thay đổi không? |

Một vài tình huống cạnh tranh có thể cần locking, conditional update hoặc policy reevaluation tại điểm ghi, tùy đặc tính ứng dụng. Test bằng state fixture và concurrent integration test giúp chứng minh hơn là chỉ đoán từ mã.

## 9. Tự động hóa với Java/Spring: kiểm tra ở lớp Service

### 9.1. Ví dụ không an toàn: chỉ biết người dùng đã đăng nhập

```java
@RestController
@RequestMapping("/api/submissions")
class SubmissionController {
    private final SubmissionService service;

    SubmissionController(SubmissionService service) {
        this.service = service;
    }

    @GetMapping("/{id}")
    SubmissionDto get(@PathVariable Long id) {
        return service.findById(id);
    }
}

@Service
class SubmissionService {
    private final SubmissionRepository repository;

    SubmissionService(SubmissionRepository repository) {
        this.repository = repository;
    }

    SubmissionDto findById(Long id) {
        return repository.findById(id)
            .map(SubmissionDto::from)
            .orElseThrow(() ->
                new ResponseStatusException(HttpStatus.NOT_FOUND));
    }
}
```

Nếu Spring Security chỉ yêu cầu đăng nhập cho `/api/submissions/**`, mọi học viên hợp lệ có thể gọi `findById` với ID của người khác. Đây là **nguy cơ BOLA/IDOR** khi không có kiểm tra quyền bổ sung ở nơi khác. Đoạn mã minh họa cố ý bỏ kiểm soát, không được đưa vào production.

### 9.2. Ví dụ sửa: ràng buộc truy vấn với danh tính tin cậy

Với chính sách **chủ sở hữu chỉ xem bài của mình**, có thể ràng buộc truy vấn theo user đã xác thực:

```java
@RestController
@RequestMapping("/api/submissions")
class SubmissionController {
    private final SubmissionService service;

    SubmissionController(SubmissionService service) {
        this.service = service;
    }

    @GetMapping("/{id}")
    SubmissionDto get(@PathVariable Long id, Authentication auth) {
        return service.getForStudent(id, auth.getName());
    }
}

@Service
class SubmissionService {
    private final SubmissionRepository repository;

    SubmissionService(SubmissionRepository repository) {
        this.repository = repository;
    }

    @Transactional(readOnly = true)
    SubmissionDto getForStudent(Long id, String username) {
        Submission s = repository
            .findByIdAndStudentUsername(id, username)
            .orElseThrow(() ->
                new ResponseStatusException(HttpStatus.NOT_FOUND));
        return SubmissionDto.from(s);
    }
}

interface SubmissionRepository extends JpaRepository<Submission, Long> {
    Optional<Submission> findByIdAndStudentUsername(
        Long id, String username
    );
}
```

Mẫu giả định entity `Submission` có quan hệ `student.username`, API yêu cầu xác thực và `Authentication` do Spring Security cung cấp từ phiên/token được xác minh. Phương thức repository tìm **cả ID và chủ sở hữu** trước khi trả dữ liệu. Nếu có quyền của giảng viên hoặc người quản trị, xây **chính sách riêng** cho vai trò đó; không mở rộng phương thức này bằng cách bỏ điều kiện owner.

**Không nhận `username` từ query hoặc body để quyết định quyền**. Nếu ứng dụng đa tenant, cần thêm ràng buộc tenant vào truy vấn hoặc policy; việc kiểm tra owner mà thiếu tenant có thể không đáp ứng mọi mô hình dữ liệu.

### 9.3. Giảng viên: có role chưa đủ

Ví dụ chính sách cho phép giảng viên chấm bài khi:

```text
actor.role == TEACHER
AND actor teaches submission.course
AND actor.tenant == submission.tenant
AND submission.state == SUBMITTED
```

Nên gom logic vào Service/policy có thể kiểm thử độc lập. Nếu kiểm tra `hasRole('TEACHER')` ngay trên Controller nhưng không kiểm tra `teaches(course)` và `state`, chức năng vẫn có thể lộ quyền ngang.

**Spring method security có giới hạn cần lưu ý:** proxy-based `@PreAuthorize` có thể không được áp dụng cho lời gọi nội bộ (*self-invocation*) qua `this` trong một số cấu hình. Cần hiểu cơ chế proxy, điểm vào thực tế và đặt enforcement ở nơi phù hợp; không suy từ sự tồn tại của annotation rằng mọi code path đều được bảo vệ.

## 10. Tự động hóa ở lớp API và dữ liệu: MockMvc và integration test

### 10.1. Test từ chối truy cập chéo tài nguyên

Với Spring Boot + Spring Security Test, ví dụ kiểm thử minh họa:

```java
@SpringBootTest
@AutoConfigureMockMvc
class SubmissionAuthorizationTests {
    @Autowired
    MockMvc mockMvc;

    @Test
    @WithMockUser(username = "studentA", roles = "STUDENT")
    void studentCannotReadOthersSubmission() throws Exception {
        // Fixture: submissionBId thuộc studentB.
        mockMvc.perform(get("/api/submissions/{id}", submissionBId))
            .andExpect(status().isNotFound());
    }
}
```

Đây là **khung test**: dự án cần import, tạo fixture và database test; cách xác định `submissionBId` phải độc lập với dữ liệu thật. Mã `404` là lựa chọn hợp đồng giả định để tránh lộ sự tồn tại bản ghi; nếu API quy định `403` thì đổi assertion phù hợp. Test cần chạy với **security filters thật của test context**, không vô tình vô hiệu hóa Spring Security.

### 10.2. Test cho phép truy cập chính mình

```java
@Test
@WithMockUser(username = "studentA", roles = "STUDENT")
void studentCanReadOwnSubmission() throws Exception {
    // Fixture: submissionAId thuộc studentA.
    mockMvc.perform(get("/api/submissions/{id}", submissionAId))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.id").value(submissionAId))
        .andExpect(jsonPath("$.studentUsername").doesNotExist());
}
```

Mẫu giả định DTO **không xuất** `studentUsername`. Nếu hợp đồng API thực sự có trường này thì thay bằng assertion đúng với policy dữ liệu. Positive test giúp tránh một cách “sửa” sai là chặn mọi request.

### 10.3. Test sửa trái quyền phải có hậu điều kiện

```java
@Test
@WithMockUser(username = "studentA", roles = "STUDENT")
void unauthorizedPatchDoesNotModifyStudentBData() throws Exception {
    String before = submissionRepository.findById(submissionBId)
        .orElseThrow().getTitle();

    mockMvc.perform(patch("/api/submissions/{id}", submissionBId)
            .with(csrf())
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"title\":\"Changed by unauthorized request\"}"))
        .andExpect(status().isNotFound());

    String after = submissionRepository.findById(submissionBId)
        .orElseThrow().getTitle();
    assertThat(after).isEqualTo(before);
}
```

Ở đây `with(csrf())` thuộc Spring Security Test, dùng khi endpoint áp CSRF theo cấu hình. Test giả định `PATCH` trả `404` cho người không có quyền. Với API stateless bearer-token hoặc cấu hình khác, cách thiết lập CSRF/session trong test phải khớp kiến trúc.

**Quan trọng:** đối với hành động ghi, response bị từ chối chưa chắc chứng minh hệ thống **không có side effect**. Ngoài DB, kiểm tra event được phát, tệp xuất, email hoặc audit nếu hành động có thể kích hoạt chúng. Nếu test dùng transaction rollback, bảo đảm assertion quan sát đúng thời điểm commit/worker.

### 10.4. Property-based và table-driven tests

Một policy nhiều role/tenant/state phù hợp với test theo bảng:

```text
cases = [
  (studentA, edit, submissionA, DRAFT, allow),
  (studentA, edit, submissionB, DRAFT, deny),
  (studentA, edit, submissionA, GRADED, deny),
  (teacherG1, grade, courseC7Submission, SUBMITTED, allow),
  (teacherG2, grade, courseC7Submission, SUBMITTED, deny)
]

for each case:
    arrange_authorized_test_identity_and_resource_state()
    call_api_or_policy()
    assert_decision_and_postcondition()
```

Có thể triển khai bằng JUnit `@ParameterizedTest`, test data builders hoặc property-based testing. Nhưng **expected** phải lấy từ policy đã được con người duyệt, không tự sinh dựa trên chính code đang test; nếu code và expected cùng sai, hàng trăm test vẫn có thể cùng pass.

## 11. Kiểm thử thủ công trong môi trường chạy: ZAP và API client

### 11.1. Vai trò của DAST

**OWASP ZAP** có thể ghi nhận, sửa và gửi lại request trên môi trường được phép; spider, API import, passive scan và active scan hỗ trợ khám phá và kiểm tra nhiều loại lỗi HTTP. Với phân quyền nghiệp vụ:

- ZAP có thể giúp **thu thập endpoint**, quan sát token/cookie, status, redirect, response và tạo request thử nghiệm.
- Các script hoặc kịch bản API riêng có thể thay **tài khoản, ID đối tượng, method và state fixture** theo chính sách được định nghĩa.
- Người kiểm thử vẫn cần biết **A/B thuộc ai, G1 phụ trách lớp nào và thao tác nào được cho phép**.
- Một lần active scan tổng quát **không tự đảm bảo** đã kiểm tra BOLA, vượt quyền theo lớp hay bỏ qua quy trình phê duyệt.

### 11.2. Cách tổ chức manual verification

1. Xác nhận scope và tài khoản thử nghiệm A/B/G1/G2 được phép sử dụng.
2. Tạo fixture: bài S42 thuộc B ở `DRAFT` và bài S43 thuộc A ở `SUBMITTED`.
3. Gửi request hợp lệ bằng chủ sở hữu để biết baseline và response mong đợi.
4. Gửi **request tương ứng** bằng danh tính không có quyền; giữ nguyên method/route nhưng thay identity hoặc ID theo test plan.
5. Đọc lại trạng thái bằng kênh được cho phép; kiểm tra không có side effect ngoài quyền.
6. Lặp lại với trạng thái nghiệp vụ khác hoặc người dùng cùng role nhưng khác lớp/tenant.
7. Ghi bằng chứng đã che credential và dữ liệu nhạy cảm; chỉ nâng trạng thái finding thành confirmed khi đủ căn cứ.

Không sử dụng tài khoản thật, cookie bị đánh cắp, ID dữ liệu sản xuất hay request gây thay đổi không thể khôi phục. **Active scan có thể tạo side effect**; các phép thử phân quyền viết/ghi phải có fixture, giới hạn số request và quy trình phục hồi.

### 11.3. Ví dụ bộ request tối thiểu

```http
GET /api/submissions/S42 HTTP/1.1
Host: staging.learning.example.test
Authorization: Bearer <student-B-test-token>
```

Kỳ vọng: B xem được S42 nếu chính sách cho phép.

```http
GET /api/submissions/S42 HTTP/1.1
Host: staging.learning.example.test
Authorization: Bearer <student-A-test-token>
```

Kỳ vọng: A bị từ chối và không nhận được dữ liệu của B. Nếu cả hai request đều trả login page do session hết hạn, đó là **coverage/authentication failure**, không phải bằng chứng phân quyền đúng.

### 11.4. Những biến thể thường chỉ phát hiện khi người kiểm thử đặt câu hỏi

| Biến thể | Câu hỏi bảo mật | Dữ liệu cần kiểm chứng |
| --- | --- | --- |
| Đổi ID trong path | A đọc/sửa tài nguyên của B được không? | Owner đúng của các ID mẫu |
| Đổi ID trong JSON body | API có tin owner/resource ID từ client không? | ID thực thi và DB record |
| Đổi `role` hoặc `tenantId` trong body | Field có bị mass-assignment hoặc tin sai không? | Subject thực và trường được phép sửa |
| Gửi thao tác khi chưa đủ bước | Có bypass phê duyệt/state machine không? | State trước/sau |
| Gửi lại request sau đổi role | Quyền cũ có bị cache sai không? | Thời điểm revoke, policy của request mới |
| Export/search/bulk | Kết quả có lẫn dữ liệu ngoài phạm vi không? | Tập ID và tenant của mọi dòng |
| Lặp/chạy song song yêu cầu | Có race giữa kiểm tra quyền và cập nhật không? | Conditional update, transaction, audit |

Mỗi biến thể cần được chạy **trên đích được phép** và dựa trên hợp đồng nghiệp vụ thực, không thử hàng loạt ID không thuộc tài khoản thử nghiệm.

## 12. SAST: Semgrep/CodeQL giúp gì cho kiểm thử phân quyền?

### 12.1. Điểm mạnh và giới hạn

| Phân tích | Điều có thể hỗ trợ | Điều chưa tự chứng minh |
| --- | --- | --- |
| **Semgrep pattern rules** | Phát hiện endpoint/controller đáng rà, dùng `findById` thiếu ràng buộc theo mẫu, annotation cấu hình rộng | Mọi lời gọi `findById` đều thiếu quyền; Service có thể bảo vệ ở nơi khác |
| **Semgrep taint rules** | Theo dấu input tới sink theo rule/source/sink được khai báo | Suy ra quan hệ lớp, tenant hoặc state nghiệp vụ không được mô hình hóa |
| **CodeQL data flow/query** | Theo biến qua Controller–Service–Repository, phát hiện một số mẫu kiểm tra thiếu khi query hỗ trợ | Biết đầy đủ chính sách ReBAC/ABAC do sản phẩm tự định nghĩa |
| **Code review bảo mật** | Kiểm tra policy service, transaction, cache, query filter và đường khác tới tài nguyên | Thay cho kiểm thử runtime trên deployment cụ thể |
| **DAST/API test** | Xác minh hành vi trực tiếp theo role/fixture trên staging | Thấy mọi code path, worker và trạng thái nội bộ khi không có observability |

Không nên viết một rule chỉ match `repository.findById($ID)` rồi gắn severity cao như thể tìm được BOLA chắc chắn. Nhiều code hợp lệ có kiểm tra quyền trong Service hoặc policy phía trước/sau; ngược lại một endpoint có query owner nhưng thiếu tenant vẫn có thể mắc lỗi theo chính sách.

### 12.2. Rule Semgrep mang tính gợi ý review

```yaml
rules:
  - id: java.spring.repository-findbyid-review
    languages: [java]
    severity: INFO
    message: >-
      Review whether object-level authorization is enforced before
      returning or modifying the resource loaded by ID.
    metadata:
      category: security
      technology: [java, spring]
    pattern: $REPO.findById($ID)
```

Rule này có thể đánh dấu một **điểm kiểm tra** chứ không tự xác nhận lỗi. Nó có thể báo nhầm nếu tài nguyên không nhạy cảm hoặc quyền đã được kiểm tra đúng. Nó cũng **bỏ sót** `getReferenceById`, native SQL, query methods khác, cache, service wrapper và endpoint không dùng JPA. Để áp vào CI production cần kiểm tra syntax theo phiên bản Semgrep, tinh chỉnh rule và có test dương/âm.

Ví dụ chạy khảo sát trên repo được phép:

```bash
semgrep scan --config rules/java-authorization-review.yml \
  --json --output semgrep-authz-review.json .
```

`rules/java-authorization-review.yml` chỉ là đường dẫn **giả định sau khi người học lưu rule tương ứng**. Với CodeQL, chọn database Java đúng module, build thành công, query suite cần thiết và ghi giới hạn coverage. Các công cụ SAST có thể phát hiện điểm rủi ro để **chọn kịch bản manual/API test**, không nên để chúng tự định nghĩa policy nghiệp vụ.

### 12.3. Luồng phân tích source và object

```text
HTTP GET /api/submissions/{id} [id do client chọn]
  ↓
Spring Controller @PathVariable id
  ↓
SubmissionService.get(id)
  ↓
Repository.findById(id)
  ↓
SubmissionDto / response

Câu hỏi bắt buộc:
  1. Ai là authenticated subject?
  2. Đối tượng id thuộc ai, tenant/lớp nào?
  3. Policy được đánh giá ở bước nào?
  4. Response có lộ trường ngoài quyền không?
  5. Những đường khác (export, bulk, queue) có cùng policy không?
```

Taint analysis có thể theo dõi ID từ request, nhưng **tính không tin cậy của ID không tự đồng nghĩa BOLA**: điều quyết định là policy có cho người gọi truy cập đối tượng được chọn hay không.

## 13. Tổ chức một buổi kiểm thử thủ công có thể chuyển thành tự động hóa

### 13.1. Chuẩn bị

Đối với hệ thống mẫu, thiết lập:

- Student A và B có lớp/tenant được xác định; mỗi người có một bài nộp ở `DRAFT`.
- Teacher G1 quản lý khóa C7 và G2 không quản lý C7.
- Một bài ở `SUBMITTED`, một bài ở `GRADED`.
- Một API chi tiết, một API sửa, một API export và một API công bố điểm.
- Kênh test hook/API đọc trạng thái và audit **được phê duyệt**.
- Scope của ZAP/API client giới hạn ở staging, có phương thức khôi phục fixture.

### 13.2. Các lượt thực hiện

| Lượt | Mục tiêu | Thao tác | Kết quả cần lưu |
| --- | --- | --- | --- |
| **1 – Baseline** | Xác định request hợp lệ | Chủ sở hữu đọc/sửa đúng quyền | Phản hồi, state, thời điểm và ID test |
| **2 – Horizontal access** | Quyền cùng vai trò nhưng khác owner | Student A gọi ID của B | Từ chối, không lộ dữ liệu/side effect |
| **3 – Vertical access** | Quyền khác role | Student gọi chức năng Teacher | Từ chối, không thay đổi điểm |
| **4 – Relationship** | Quyền cùng role khác lớp | G2 gọi resource lớp G1 | Từ chối theo chính sách |
| **5 – State** | Quyền thay đổi theo trạng thái | Sửa khi `GRADED` | Không sửa điểm/nội dung trái policy |
| **6 – Alternative path** | Lỗ hổng ở endpoint khác | Dùng export/bulk thay detail | Không lộ dữ liệu ngoài scope |
| **7 – Revoke** | Quyền hết hiệu lực | Gỡ G1 khỏi C7 rồi gọi lại | Quyết định phản ánh thay đổi theo policy |
| **8 – Async** | Quyền tại thời điểm xử lý job | Tạo job và thay đổi state/role | Kết quả worker phù hợp chính sách |

### 13.3. Ghi nhận để chuyển thành regression test

Mỗi tình huống cần:

```yaml
case_id: "AUTH-05"
asset: "learning-api-example"
environment: "staging"
commit: "commit-under-test"
actor: "student-A-test"
action: "PATCH /api/submissions/{id}"
resource: "submission-owned-by-student-B"
precondition:
  state: "DRAFT"
  owner: "student-B"
expected:
  decision: "deny"
  response_contract: "403-or-404-as-approved"
  side_effect: "none"
observed:
  request_ref: "sanitized-request-reference"
  response_ref: "sanitized-response-reference"
  state_check: "pending"
classification: "needs-investigation"
coverage:
  authenticated: true
  request_exercised: true
  postcondition_verified: false
owner: "appsec-backend-team"
```

Mẫu này **không phải phát hiện có thật**. Không ghi mật khẩu, session ID, bearer token hay hồ sơ cá nhân vào artifact. Khi `state_check` đã được xác minh, cập nhật tình trạng và đưa assertion vào test; không đánh dấu case verified khi mới có một HTTP status mà chưa biết hậu điều kiện.

## 14. Những điều manual review nên kiểm tra trước khi sửa code

### 14.1. Tìm đúng **điểm thực thi quyền**

Các phương thức khác nhau có thể truy cập cùng bản ghi:

```text
GET /api/submissions/{id}          -> SubmissionService.get()
PATCH /api/submissions/{id}        -> SubmissionService.update()
GET /api/courses/{id}/submissions  -> SubmissionService.list()
GET /api/courses/{id}/export       -> ExportService.generate()
POST /api/submissions/bulk         -> BatchService.process()
queue: submission.review.requested -> ReviewWorker.handle()
```

Nếu chỉ sửa `get()` nhưng `export()` vẫn trả dữ liệu của tenant khác, kiểm soát phân quyền chưa đầy đủ. Cần **danh mục operation** và một policy có thể tái sử dụng ở Service/Repository, kèm test cho từng đường vào.

### 14.2. Tránh kiểm tra quyền trước rồi dùng tài nguyên khác

Ví dụ kiểm tra quyền trên ID A nhưng sau đó xử lý ID B từ body hay biến trung gian là lỗi ranh giới tin cậy. Nếu bulk request chứa danh sách ID, phải kiểm tra **tất cả đối tượng** trước khi trả/ghi, và định nghĩa chính sách xử lý hỗn hợp (từ chối cả lô hay chỉ đối tượng được phép).

### 14.3. Race condition và TOCTOU

Nếu Service:

1. đọc trạng thái `SUBMITTED`;
2. kiểm tra người dùng được phép chấm;
3. chờ một bước xử lý lâu;
4. cập nhật bản ghi;

thì ở giữa có thể xảy ra đổi giảng viên phụ trách hoặc chuyển trạng thái do request khác. Tùy chính sách, cần dùng **transaction, locking hoặc conditional update kiểm tra lại điều kiện tại điểm ghi**. Test có đồng bộ và dữ liệu mẫu giúp xác minh; không chỉ dựa vào một request tuần tự.

### 14.4. Quyền trên field và DTO

Sử dụng DTO đầu vào có danh sách trường cho phép rõ ràng, không bind trực tiếp toàn bộ entity với các trường như `ownerId`, `tenantId`, `published`, `score`. Nhưng **DTO không tự thay authorization**: nếu API cho phép thay `title`, vẫn phải xác minh chủ thể có quyền sửa bài đang ở đúng state.

## 15. Xử lý false positive, false negative và coverage gap

### 15.1. Một bảng phân loại

| Tình huống | Phân loại thích hợp | Bằng chứng cần có |
| --- | --- | --- |
| Semgrep báo `findById` không có quyền, nhưng Service kiểm tra ownership trước khi trả | Có thể là **false positive** của rule quá rộng | Đường code và test chéo A/B |
| CodeQL không báo lỗi nghiệp vụ thiếu quan hệ lớp | Có thể là **coverage gap** của query/model | Rule có được thiết kế để hiểu policy lớp không? |
| API test xác nhận A đọc được dữ liệu B | **True positive / confirmed authorization flaw** | Danh tính A, owner B, response và data fixture |
| ZAP không có alert nhưng chỉ quét bằng admin | **Coverage gap**, không phải TN | Ma trận role/route chưa thực hiện |
| Một ca `PATCH` trả `403` nhưng DB đã bị cập nhật | **Lỗi có tác động**, dù response có vẻ từ chối | State trước/sau, audit/transaction |
| Test A/B không vào được route vì hết session | **Blocked/incomplete**, không kết luận quyền | Health check auth, request thực sự đã tới handler chưa |
| Finding đã xác minh nhưng nhóm chấp nhận tạm thời | **Risk accepted**, không phải FP | Phê duyệt, owner, thời hạn, kiểm soát bù trừ |

Một công cụ SAST không được kỳ vọng suy ra mọi chính sách nghiệp vụ chỉ từ code. Chỉ gọi **false negative của một rule cụ thể** khi xác định rule có mục tiêu phát hiện loại lỗi này trong đúng phạm vi mà đã bỏ sót ca đã có ground truth. Nếu rule chỉ tìm SQL injection, nó không báo BOLA là điều bình thường.

### 15.2. Quy trình triage

1. Gắn finding với đúng commit/build, môi trường, endpoint và tài khoản test.
2. Xác minh **policy kỳ vọng** với tài liệu/chủ sản phẩm; làm rõ ngoại lệ có căn cứ.
3. Kiểm tra chủ thể đã xác thực, tài nguyên, quan hệ, tenant và state trước thao tác.
4. Đọc code authorization và data access; so sánh với request/response thực tế.
5. Kiểm tra hậu điều kiện, không chỉ HTTP status.
6. Phân loại `confirmed`, `false_positive`, `not_applicable`, `needs_investigation` hoặc `coverage_gap`.
7. Ghi owner, biện pháp sửa và regression test; chạy lại trên phiên bản đã sửa.

**Không** đánh dấu FP chỉ vì hành động xảy ra ở “hệ thống nội bộ”, user đã đăng nhập, hoặc một tài khoản admin chạy được request. Tính đúng quyền phải được xem trong **ngữ cảnh của chủ thể và đối tượng đang được kiểm thử**.

## 16. Kết hợp tự động hóa và thủ công trong quy trình CI/CD

### 16.1. Mỗi giai đoạn có trách nhiệm khác nhau

| Giai đoạn | Kiểm tra tự động | Phần cần con người |
| --- | --- | --- |
| **Thiết kế API** | Kiểm tra schema/contract và danh mục endpoint | Thống nhất role, ownership, tenant, state và ngoại lệ |
| **Pull request** | SAST Semgrep/CodeQL, unit/policy tests, MockMvc negative/positive tests | Rà thay đổi policy và ranh giới quyền mới |
| **Build/integration** | Chạy DB fixture, test bulk/export, service-layer authorization, concurrency khi cần | Xem các đường ngoài API hoặc state khó mô hình hóa |
| **Sau deploy staging** | DAST ZAP theo context, API regression test với user A/B/G1/G2 | Exploratory testing theo nghiệp vụ, điều tra bất thường |
| **Trước phát hành** | So sánh coverage với bản trước, chạy test rủi ro cao, quality gate | Phê duyệt ngoại lệ, đánh giá tác động và các case chưa kiểm tra |
| **Sau phát hành/theo lịch** | Chạy lại test trên cấu hình mới, rà regression | Xem chính sách quyền đổi theo sản phẩm và tổ chức |

### 16.2. Chỉ số coverage có ý nghĩa

| Chỉ số | Mẫu số đúng | Điều không được suy ra |
| --- | --- | --- |
| **Role–object coverage** | Các cặp quyền được duyệt theo chính sách | Mọi URL đã an toàn |
| **State transition coverage** | Các chuyển trạng thái quan trọng được định nghĩa | Không còn lỗi cạnh tranh/thời điểm khác |
| **Alternative-entry coverage** | Detail, list, export, bulk, worker đã được liệt kê | Scanner đã hiểu toàn bộ nghiệp vụ |
| **Verified negative cases** | Ca từ chối có assertion và hậu điều kiện | Không có lỗ hổng ngoài tập ca |
| **Policy regression stability** | Ca đã được kiểm chứng qua các lần thay đổi | Đúng với chính sách mới chưa được cập nhật |
| **Scan health** | Các module, role và endpoint dự kiến đã chạy | Không có alert là “an toàn toàn hệ thống” |

Nếu 40 trong 50 ca đã có assertion và bằng chứng, có thể báo **80% coverage của tập 50 ca đã duyệt**. Không được báo “80% ứng dụng an toàn” vì mẫu số chỉ là ca test đã thiết kế, chưa đại diện cho mọi rủi ro. Ca rủi ro cao chưa chạy phải được ưu tiên, không bù bằng các ca ít quan trọng.

### 16.3. Quality gate tách ba chiều

```mermaid
flowchart TD
    A["PR / staging security assessment"] --> B{"Tool + test chạy đủ scope?"}
    B -->|"Không"| C["Coverage incomplete / tool error<br/>không kết luận PASS"]
    B -->|"Có"| D{"Policy cases quan trọng có assertion?"}
    D -->|"Không"| E["Coverage gate incomplete<br/>owner + kế hoạch bổ sung"]
    D -->|"Có"| F{"Có finding đã xác minh<br/>vượt chính sách?"}
    F -->|"Có"| G["Security FAIL<br/>sửa code / policy và retest"]
    F -->|"Không"| H["PASS trong phạm vi đã duyệt"]
```

Một lần ZAP hoàn tất vẫn có thể thiếu role hay state; một lượt CodeQL chạy xong vẫn có thể thiếu module hoặc policy ngoài phạm vi query. CI không được tô xanh chỉ vì `0 findings`. Nếu chính sách cho phép ngoại lệ, phải ghi owner, lý do, thời hạn và kiểm soát bù trừ.

### 16.4. Kết nối manual finding vào CI

Chu trình thực hành tốt:

```text
Manual exploratory test
    ↓ phát hiện hành vi sai quyền
Tạo case có precondition + postcondition
    ↓
Viết API/integration regression test
    ↓
Sửa policy/Service/Repository
    ↓
Chạy test cho phép và từ chối
    ↓
DAST xác minh trên staging + SAST rà code
    ↓
Lưu kết quả, coverage và owner trong CI
```

Tránh biến manual test thành một checklist chỉ ký tên “đã thử”. Giá trị lớn nhất của manual review là **tìm ra giả thuyết và ca kiểm thử mới** để đưa vào bộ hồi quy, giúp lần sau phát hiện sớm hơn.

## 17. Case study tổng hợp: xuất bảng điểm và công bố kết quả

### 17.1. Bối cảnh

Một nền tảng học tập giả định có:

- Student A thuộc tenant T1, khóa C7; Student B thuộc T1, khóa C8.
- Teacher G1 phụ trách C7; Teacher G2 phụ trách C8.
- Endpoint `GET /api/courses/{id}/grades/export` cho phép giảng viên phụ trách xuất điểm.
- Endpoint `POST /api/courses/{id}/grades/publish` chỉ cho phép công bố điểm khi đã được duyệt.
- Một worker nhận sự kiện `grades.export.requested` và tạo tệp tải xuống.

Một lượt ZAP chạy bằng tài khoản G1 chỉ thử C7 và không báo alert. Chưa có test xuất C8, chưa kiểm tra worker sau khi G1 bị gỡ khỏi C7, và chức năng công bố điểm chỉ được thử sau khi đã duyệt.

### 17.2. Cách phân tích thủ công

1. **Hỏi chính sách:** có yêu cầu G1 trực tiếp phụ trách C7 lúc **yêu cầu** hay cả lúc **worker thực thi**? Tệp xuất có hạn truy cập và người nhận cố định không?
2. **Xác định state:** `DRAFT → REVIEWED → APPROVED → PUBLISHED`; quyền công bố thay đổi ở bước nào?
3. **Lập bảng quyết định:** G1–C7 allow, G1–C8 deny; G2–C8 allow; Student–export deny; state chưa duyệt–publish deny.
4. **Tạo fixture:** bản ghi điểm tổng hợp ở C7/C8; audit event và tệp xuất thử nghiệm có thể xóa.
5. **Chạy kiểm tra:** API test từng tổ hợp; với job bất đồng bộ, đợi kết quả bằng polling có giới hạn.
6. **Kiểm tra hậu điều kiện:** tệp xuất không chứa dòng của C8 khi G1 chỉ có quyền C7; không có sự kiện công bố nếu state chưa duyệt.
7. **Rà mã:** Service/worker có áp tenant/relationship ở điểm sử dụng không; kiểm tra liên kết tệp xuất với đúng owner.

### 17.3. Những lỗi có thể phát hiện

| Dấu hiệu | Loại nguy cơ | Cách xác minh |
| --- | --- | --- |
| G1 xuất được bảng điểm C8 | Quyền theo quan hệ lớp/tenant sai | Đối chiếu dữ liệu trả về và quan hệ G1–C8 |
| Student gọi được API publish | BFLA/vertical privilege escalation | Vai trò đúng và hậu điều kiện công bố |
| G1 công bố khi chưa được duyệt | Workflow/state authorization | Fixture `REVIEWED`, trạng thái sau request |
| Tệp export chứa dữ liệu tenant khác | Cross-tenant data leak | Kiểm tra tập kết quả, không chỉ HTTP 200 |
| Worker tạo tệp dù quyền đã bị thu hồi | Quyết định quyền ở thời điểm bất đồng bộ | Chính sách tại thời điểm thực thi, kiểm tra job và audit |
| Response từ chối nhưng event vẫn được phát | Side effect trước khi deny | Dữ liệu/queue/audit trên staging |

**Lưu ý về quyền bất đồng bộ:** không có một quy tắc chung rằng worker *luôn* phải đánh giá lại quyền nếu job đã được chấp nhận hợp lệ trước khi quyền thay đổi. Chính sách cần quyết định semantics: quyền tại thời điểm request, thời điểm thực thi hoặc cả hai; biện pháp bảo vệ phải nhất quán với quyết định đã duyệt và được test.

### 17.4. Đóng vòng lặp tự động hóa

Sau buổi manual:

- Chuyển các tổ hợp G1/C7, G1/C8, Student/publish, chưa duyệt/publish thành tests có fixture ổn định.
- Bổ sung kiểm tra dữ liệu trong tệp xuất và audit/event, không chỉ status code.
- Rà SAST ở export service, repository filter và worker handler; đừng đóng finding chỉ vì `@PreAuthorize("hasRole('TEACHER')")` đã tồn tại.
- Chạy lại bằng API test trên staging và cập nhật CI coverage dashboard.
- Ghi mọi ngoại lệ, rủi ro chấp nhận hoặc phạm vi chưa kiểm tra.

## 18. Bài tập thực hành

**Đề bài:** API `PATCH /api/assignments/{id}` cho phép giáo viên phụ trách sửa hạn nộp trước khi bài được khóa. Một test tự động cho thấy Teacher G1 sửa được Assignment A thuộc khóa C7. Cùng lúc, ZAP active scan hoàn tất với `0 High alerts`.

Hãy trả lời:

1. **Hai kết quả trên đã chứng minh phân quyền an toàn chưa?** Chưa. Chỉ xác nhận một đường cho phép, chưa có ca từ chối.
2. **Cần test thêm những danh tính nào?** Student, guest, Teacher G2 không phụ trách C7, teacher thuộc tenant khác và admin theo policy.
3. **Cần test trạng thái nào?** Bài đang mở, sau hạn nộp, đã khóa hoặc các trạng thái làm thay đổi quyền theo nghiệp vụ.
4. **Những hậu điều kiện nào quan trọng?** Deadline và các thuộc tính liên quan không đổi khi người sai quyền thực hiện; không phát event trái phép.
5. **Vì sao không chỉ thay `id` trong request bằng một ID bất kỳ?** Cần biết chính xác fixture, owner/tenant và trạng thái để kết luận; không thử dữ liệu ngoài phạm vi.
6. **Semgrep/CodeQL có giúp gì?** Có thể gợi ý nơi code đọc ID, dùng policy, update entity hoặc thiếu scope; chúng không tự định nghĩa đầy đủ chính sách Teacher–Course.
7. **Sau khi manual phát hiện G2 sửa được A, cần làm gì?** Xác minh policy và hậu điều kiện, tạo regression test thất bại trên bản lỗi, sửa enforcement, chạy lại test positive/negative và DAST/API test.
8. **Nếu ZAP chỉ thấy `302` về login khi dùng G2 thì sao?** Đó là **coverage/authentication blocker**, không phải bằng chứng G2 bị chặn bởi object authorization.

## 19. Checklist đánh giá trước khi ký nhận kiểm thử phân quyền

- [ ] Có chính sách rõ `subject × action × resource × context`, được chủ sản phẩm hoặc chủ hệ thống xác nhận.
- [ ] Có dữ liệu thử A/B, giảng viên đúng/khác lớp, tenant và state quan trọng.
- [ ] Các role không chỉ phân biệt admin/user chung; có quyền theo quan hệ và đối tượng.
- [ ] Có positive và negative tests cho từng ranh giới quyền quan trọng.
- [ ] Các hành trình nhiều bước, phê duyệt và chuyển trạng thái có precondition rõ.
- [ ] Các API detail, search, list, export, bulk và worker được đánh giá riêng theo rủi ro.
- [ ] Không tin role, owner hay tenant gửi từ body/query như nguồn quyết định quyền.
- [ ] Service/Repository kiểm tra quyền trên **đúng tài nguyên được dùng**, không chỉ route hoặc UI.
- [ ] Các test ghi cả HTTP status/body và hậu điều kiện về DB, event, audit, tệp xuất khi cần.
- [ ] Test Spring Security không vô tình tắt filter/policy; MockMvc và integration test dùng context/fixture phù hợp.
- [ ] ZAP/DAST đã vào được endpoint bằng đúng tài khoản test và phạm vi staging được phê duyệt.
- [ ] SAST Semgrep/CodeQL được dùng làm tín hiệu code review; không coi finding cú pháp là chứng cứ BOLA chắc chắn.
- [ ] False positive, true positive, not-applicable và coverage gap được phân loại có bằng chứng.
- [ ] Có ca test thay đổi role, khóa học/tenant, deadline và trạng thái sau khi phát hành.
- [ ] Với queue/worker, chính sách thời điểm xác minh quyền đã được định nghĩa và test.
- [ ] Đã xem xét race/TOCTOU và tác động của cache khi quyền thay đổi.
- [ ] CI/CD phân biệt scan failure, thiếu coverage, finding nghi vấn và lỗi quyền đã xác minh.
- [ ] Manual findings quan trọng đã được chuyển thành regression tests có owner và kết quả chạy lại.
- [ ] Log/report chỉ chứa bằng chứng đã khử nhạy cảm, không có token, dữ liệu cá nhân thật hoặc ID phiên có hiệu lực.

**Ghi nhớ:** Kiểm thử phân quyền đáng tin không bắt đầu từ việc quét thật nhiều URL, mà từ việc hiểu **ai được làm gì, với đối tượng nào và trong điều kiện nào**. Kiểm thử thủ công tìm các giả định nghiệp vụ, quan hệ và trạng thái mà scanner không tự suy ra; tự động hóa biến những giả định đó thành ca kiểm tra có thể tái lập. Kết hợp Spring/API regression tests, ZAP và Semgrep/CodeQL giúp phát hiện sai lệch giữa chính sách và hành vi, giảm cảnh báo sai và đưa quyết định bảo mật có bằng chứng vào CI/CD.
