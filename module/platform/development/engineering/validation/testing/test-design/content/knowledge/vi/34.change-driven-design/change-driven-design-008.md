# Duy trì đặc tả bằng ví dụ khi nhiều nhóm cùng phát triển

Khi một sản phẩm được phát triển bởi nhiều nhóm, mỗi nhóm thường sở hữu một phần chức năng, một dịch vụ hoặc một lớp kỹ thuật. Nhóm Enrollment có thể phụ trách ghi danh, nhóm Payment xử lý giao dịch, nhóm Notification gửi thông báo và nhóm Learning Catalog quản lý khóa học. Các thành phần này trao đổi qua API, event, message hoặc dữ liệu dùng chung. Một thay đổi ở một nhóm có thể làm thay đổi giả định của nhóm khác dù mã nguồn của họ không đổi.

Nếu quy tắc chỉ nằm trong tài liệu rời rạc, hội thoại hoặc hiểu biết của một vài người, các nhóm dễ triển khai những cách hiểu khác nhau. Một nhóm có thể cho rằng event EnrollmentConfirmed chỉ phát sau khi thanh toán hoàn tất; nhóm khác lại phát event ngay sau khi giữ chỗ. Cả hai implementation có thể vượt qua test cục bộ nhưng hệ thống tổng thể vẫn sai.

**Đặc tả bằng ví dụ (specification by example)** mô tả quy tắc và hành vi thông qua những ví dụ cụ thể, có đầu vào, điều kiện và kết quả mong đợi. Khi nhiều nhóm cùng phát triển, các ví dụ cần được duy trì như một hợp đồng chung: có nguồn chính thức, người sở hữu, lịch sử thay đổi, quy trình review, phiên bản và cách xác minh. Ví dụ có thể được chuyển thành test tự động hoặc contract test để phát hiện khi implementation đi lệch khỏi thỏa thuận.

Mục tiêu không phải tạo thật nhiều kịch bản Gherkin. Mục tiêu là giữ cho các nhóm cùng hiểu một hành vi, nhận biết thay đổi ảnh hưởng đến ai, thống nhất cách chuyển đổi và có bằng chứng rằng các bên vẫn tương thích. Bài học này trình bày cách tổ chức đặc tả sống bằng ví dụ trong môi trường nhiều nhóm: xác định quyền sở hữu, phân định phạm vi hợp đồng, quản lý thay đổi, versioning, kiểm tra tương thích, cập nhật ví dụ và ngăn tài liệu bị lỗi thời.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Giải thích vai trò của specification by example trong phối hợp nhiều nhóm.
- Phân biệt ví dụ minh họa, ví dụ chuẩn tắc và ví dụ được thực thi tự động.
- Xác định nguồn chính thức và chủ sở hữu của từng quy tắc hoặc hợp đồng.
- Tổ chức đặc tả theo ranh giới nghiệp vụ và trách nhiệm của nhóm.
- Dùng ví dụ để làm rõ request, response, event, trạng thái và tác dụng phụ.
- Thiết lập quy trình đề xuất, review, phê duyệt và phát hành thay đổi.
- Quản lý phiên bản và khả năng tương thích giữa producer và consumer.
- Phối hợp cập nhật đặc tả khi nhiều nhóm triển khai song song.
- Dùng contract test, consumer-driven contract và CI để phát hiện lệch hợp đồng.
- Phân biệt thay đổi tương thích, thay đổi phá vỡ và thay đổi ngữ nghĩa.
- Xử lý ví dụ lỗi thời, mâu thuẫn hoặc không có owner.
- Truy vết quyết định, ví dụ, test, phiên bản và release.
- Thiết kế quy trình chuyển đổi khi hợp đồng thay đổi.

## 1. Đặc tả bằng ví dụ trong phát triển nhiều nhóm

Specification by example dùng ví dụ cụ thể để diễn đạt quy tắc thay vì chỉ mô tả bằng câu chữ khái quát. Ví dụ làm rõ điều kiện, hành động và kết quả, giúp người hiểu nghiệp vụ, người thiết kế test và người triển khai kiểm tra cùng một cách hiểu.

Ví dụ, câu “người học được ghi danh khi khóa học còn chỗ” chưa làm rõ reservation đang chờ có chiếm chỗ hay không. Một ví dụ cụ thể:

~~~gherkin
Scenario: Từ chối ghi danh khi chỗ cuối đã được giữ
  Given khóa học COURSE-10 có sức chứa 30
  And có 29 ghi danh đã xác nhận
  And một reservation còn hiệu lực đang giữ chỗ cuối
  When người học LEARNER-17 yêu cầu ghi danh
  Then hệ thống từ chối với mã COURSE_FULL
  And không tạo enrollment mới
~~~

Ví dụ này buộc các bên xác định reservation có được tính vào sức chứa hay không. Khi quy tắc đã được xác nhận, nó có thể trở thành ví dụ chuẩn tắc và là cơ sở cho test.

### 1.1. Ba dạng ví dụ

| Dạng | Mục đích | Cách sử dụng |
|---|---|---|
| Ví dụ minh họa | Giúp giải thích một khái niệm hoặc quy tắc | Có thể đơn giản hóa, không nhất thiết bao phủ đầy đủ |
| Ví dụ chuẩn tắc | Xác định hành vi được các bên thống nhất | Là căn cứ khi triển khai và review |
| Ví dụ thực thi | Được tự động hóa để kiểm tra implementation | Chạy trong CI hoặc test suite phù hợp |

Một ví dụ có thể vừa chuẩn tắc vừa thực thi. Nhưng cần phân biệt rõ nếu ví dụ chỉ nhằm minh họa; không nên dùng một ví dụ chưa được xác nhận làm tiêu chí PASS/FAIL.

### 1.2. Vì sao nhiều nhóm cần đặc tả chung?

Khi các nhóm có vòng đời và nhịp phát hành khác nhau:

- Producer có thể thay đổi payload trước khi consumer sẵn sàng.
- Consumer có thể dựa vào một trường mà producer cho là tùy chọn.
- Nhóm nghiệp vụ có thể thay đổi ý nghĩa trạng thái nhưng API vẫn giữ nguyên cấu trúc.
- Nhóm vận hành có thể cần thông tin mới để xử lý sự cố.
- Nhóm dữ liệu có thể thay đổi schema hoặc quy tắc lưu trữ.

Đặc tả chung giúp các thay đổi được nhìn thấy trước khi gây lỗi tích hợp.

### 1.3. Đặc tả chung không có nghĩa một nhóm quyết định mọi thứ

Mỗi nhóm có thể sở hữu một bounded context hoặc một dịch vụ. Nhóm sở hữu chịu trách nhiệm về tính đúng đắn bên trong phạm vi của mình. Hợp đồng giữa các nhóm cần có owner rõ ràng và cơ chế quyết định khi có thay đổi ảnh hưởng nhiều bên.

## 2. Định nghĩa nguồn chính thức

Khi nhiều bản tài liệu cùng mô tả một quy tắc, nhóm sẽ không biết bản nào có hiệu lực. Trước khi duy trì đặc tả, cần xác định nguồn chính thức cho từng loại thông tin.

### 2.1. Nguồn chính thức theo loại nội dung

| Nội dung | Nguồn chính thức gợi ý | Owner |
|---|---|---|
| Quy tắc nghiệp vụ | Business rule hoặc domain specification | Domain owner / product |
| API request/response | API contract và schema | API provider |
| Event/message | Event contract và schema registry | Event producer hoặc domain owner theo governance |
| Hành vi người dùng | Acceptance criteria và executable examples | Product/domain owner |
| Hành vi persistence | Data contract và migration specification | Data/service owner |
| Chính sách vận hành | SLO, runbook và operational contract | Operations/SRE |
| Security requirements | Security policy và threat/control requirements | Security owner |

Không phải mọi tổ chức cần cùng một công cụ hoặc một kho lưu trữ. Điều quan trọng là mỗi loại nội dung có một nguồn được chỉ định và các bản sao có liên kết đến nguồn đó.

### 2.2. Tránh nhiều nguồn có thẩm quyền ngang nhau

Một quy tắc có thể xuất hiện trong wiki, API documentation, README, ticket, slide thiết kế, test case và code comment. Nếu tất cả đều được coi là nguồn chính thức, thay đổi rất dễ chỉ cập nhật một nơi. Hãy chỉ định một nguồn chuẩn và coi những nơi khác là bản tham chiếu hoặc bản sinh tự động.

### 2.3. Lưu nguồn cùng phiên bản

Một ví dụ cần chỉ ra:

- ID đặc tả.
- Phiên bản hoặc revision.
- Ngày có hiệu lực.
- Owner.
- Phạm vi dịch vụ hoặc consumer.
- Trạng thái: draft, approved, deprecated hoặc retired.

Khi test thất bại, nhóm cần biết nó chạy theo phiên bản đặc tả nào.

### 2.4. Không dùng code làm nguồn duy nhất của quy tắc

Implementation có thể là hiện trạng nhưng không tự động là chính sách. Nếu test được tạo trực tiếp từ hành vi code mà không đối chiếu yêu cầu, defect có thể bị hợp thức hóa. Quy tắc cần được xác nhận bởi người có thẩm quyền, sau đó ví dụ và implementation cùng tuân theo.

## 3. Phân định ranh giới và quyền sở hữu

Nhiều nhóm cần biết ai có quyền thay đổi nội dung nào, ai phải được thông báo và ai cần xác nhận tương thích.

### 3.1. Bounded context và trách nhiệm

Ví dụ trong nền tảng học tập:

- Learning Catalog sở hữu thông tin khóa học và trạng thái mở đăng ký.
- Enrollment sở hữu reservation, enrollment và quy tắc sức chứa.
- Payment sở hữu giao dịch và trạng thái thanh toán.
- Notification sở hữu việc gửi thông báo.
- Identity sở hữu danh tính, vai trò và trạng thái tài khoản.

Ranh giới này giúp tránh để nhiều nhóm cùng định nghĩa một trạng thái theo những nghĩa khác nhau.

### 3.2. Ma trận trách nhiệm

| Artifact / quyết định | Responsible | Consulted | Informed |
|---|---|---|---|
| Quy tắc reservation | Enrollment | Product, Payment | Notification, Operations |
| Payment result contract | Payment | Enrollment, Finance | Notification |
| Enrollment event schema | Enrollment | Consumer teams, Architecture | Operations |
| Email notification behavior | Notification | Product, Enrollment | Support |
| API version lifecycle | API provider | Consumers, Architecture | Release management |

Ma trận thực tế cần chỉ rõ người hoặc vai trò có quyền phê duyệt. Không dùng RACI như một bảng trang trí; phải biết ai có quyền chốt khi ý kiến khác nhau.

### 3.3. Producer và consumer

Với mỗi hợp đồng:

- Producer chịu trách nhiệm cung cấp hành vi và schema đã công bố.
- Consumer chịu trách nhiệm sử dụng hợp đồng theo phiên bản được hỗ trợ.
- Contract owner điều phối thay đổi có ảnh hưởng nhiều bên.
- Product/domain owner quyết định ngữ nghĩa nghiệp vụ.
- Operations xác nhận tác động vận hành khi liên quan.

Một nhóm có thể đồng thời là producer và consumer của các hợp đồng khác nhau.

### 3.4. Không chia sẻ implementation detail không cần thiết

Consumer thường cần biết trường nào có nghĩa gì, khi nào event được phát, trạng thái nào có thể xuất hiện, retry và delivery semantics, cách xử lý trường chưa biết, version và compatibility policy. Consumer thường không cần biết tên class nội bộ, cấu trúc bảng private hoặc cách producer chia module bên trong. Đặc tả nên công bố hợp đồng ổn định, tránh khóa consumer vào implementation detail.

## 4. Mô hình hóa hợp đồng bằng ví dụ

Ví dụ cần phản ánh chính xác điều mà các nhóm trao đổi qua ranh giới.

### 4.1. Ví dụ cho API

~~~http
POST /v1/enrollments
Content-Type: application/json
Idempotency-Key: enroll-req-901

{
  "learnerId": "LEARNER-17",
  "courseId": "COURSE-10"
}
~~~

Response thành công:

~~~http
HTTP/1.1 201 Created
Content-Type: application/json

{
  "enrollmentId": "ENR-501",
  "status": "CONFIRMED",
  "courseId": "COURSE-10"
}
~~~

Ví dụ cần làm rõ:

- Trường bắt buộc và tùy chọn.
- Kiểu dữ liệu, định dạng và giới hạn.
- Mã lỗi và semantics.
- Tính idempotent của request.
- Thời điểm trạng thái được xem là đã xác nhận.
- Tác dụng phụ được bảo đảm.

### 4.2. Ví dụ cho event

~~~json
{
  "eventId": "evt-7001",
  "eventType": "EnrollmentConfirmed",
  "schemaVersion": 2,
  "occurredAt": "2026-12-10T09:30:00Z",
  "enrollmentId": "ENR-501",
  "learnerId": "LEARNER-17",
  "courseId": "COURSE-10"
}
~~~

Đặc tả phải nói rõ:

- Event được phát khi nào.
- Event có thể phát lặp không.
- Consumer cần deduplicate bằng trường nào.
- Thứ tự event có được bảo đảm không.
- Timestamp biểu diễn thời điểm nào.
- Consumer có thể bỏ qua trường chưa biết không.
- Schema version được quản lý ra sao.

### 4.3. Ví dụ không chỉ là payload

Một JSON mẫu không giải thích đầy đủ hợp đồng. Cần có ví dụ cho hành vi thành công, lỗi validation, không có quyền, conflict hoặc hết tài nguyên, retry và duplicate, trạng thái đang xử lý, trường tùy chọn bị thiếu, enum hoặc version chưa biết.

### 4.4. Ví dụ theo Given-When-Then

~~~gherkin
Feature: Xác nhận ghi danh

  Scenario: Phát event sau khi ghi danh được commit
    Given một người học đủ điều kiện
    And khóa học còn chỗ
    When yêu cầu ghi danh được xử lý thành công
    Then enrollment có trạng thái CONFIRMED
    And event EnrollmentConfirmed được phát theo hợp đồng
    And event chứa cùng enrollmentId đã được lưu
~~~

Câu “đúng một lần” cần được định nghĩa theo ranh giới quan sát. Nếu broker có semantics at-least-once, hợp đồng có thể bảo đảm event logic có ID ổn định và consumer xử lý idempotent, thay vì hứa delivery vật lý exactly-once.

## 5. Ví dụ phải được phân loại và có mục đích

Một tập ví dụ không nên là danh sách payload tùy ý. Mỗi ví dụ cần cho biết nó xác minh điều gì.

### 5.1. Các nhóm ví dụ

- Happy path: hành vi thành công thông thường.
- Negative: điều kiện từ chối.
- Boundary: giá trị hoặc thời điểm biên.
- State transition: thay đổi trạng thái.
- Interaction: tương tác giữa nhiều điều kiện.
- Compatibility: hành vi với phiên bản hoặc trường cũ/mới.
- Failure and recovery: timeout, retry, duplicate hoặc dependency failure.
- Security: quyền, xác thực và dữ liệu nhạy cảm.

### 5.2. Mỗi ví dụ nên có metadata

| Trường | Ý nghĩa |
|---|---|
| Example ID | Định danh ổn định |
| Name | Tên tình huống |
| Rule / requirement | Quy tắc nguồn |
| Owner | Nhóm chịu trách nhiệm |
| Producer / consumer | Các bên liên quan |
| Preconditions | Trạng thái ban đầu |
| Input / event | Dữ liệu kích hoạt |
| Expected behavior | Kết quả và tác dụng phụ |
| Version | Phiên bản hợp đồng |
| Status | Draft, approved, executable, deprecated |

Không cần lặp metadata trong từng file nếu hệ thống quản lý có thể liên kết; nhưng người review phải tìm được các thông tin đó.

### 5.3. Không biến ví dụ thành bản sao của code

Ví dụ nên mô tả hành vi quan sát được. Nếu ví dụ chứa tên class, tên method hoặc cấu trúc bảng nội bộ, nó có thể thay đổi theo refactor dù hợp đồng không đổi. Chỉ đưa implementation detail vào khi nó thực sự là một phần hợp đồng cần xác minh.

## 6. Quy trình thay đổi đặc tả giữa nhiều nhóm

Một thay đổi nhỏ ở producer có thể ảnh hưởng nhiều consumer. Cần một quy trình chung để đề xuất, đánh giá, quyết định và triển khai.

### 6.1. Các bước thay đổi

1. Tạo change proposal với mục đích và ví dụ trước/sau.
2. Xác định hợp đồng, rule và consumer bị ảnh hưởng.
3. Phân loại thay đổi: tương thích, phá vỡ hoặc ngữ nghĩa.
4. Đánh giá tác động kỹ thuật, nghiệp vụ, dữ liệu và vận hành.
5. Gửi đến owner và các nhóm liên quan để review.
6. Chốt quyết định, phiên bản và ngày hiệu lực.
7. Cập nhật ví dụ chuẩn tắc và schema.
8. Cập nhật contract test và consumer/provider verification.
9. Triển khai theo chiến lược tương thích.
10. Theo dõi rollout, deprecation và loại bỏ phiên bản cũ.

### 6.2. Change proposal

Một đề xuất cần có:

~~~text
Change ID:
Contract / rule ID:
Current version:
Proposed version:
Reason and business outcome:
Current example:
Proposed example:
Behavioral differences:
Affected producers:
Affected consumers:
Compatibility classification:
Migration plan:
Test and evidence plan:
Owner and approvers:
Target release / effective date:
Rollback or fallback:
~~~

### 6.3. Ví dụ trước và sau

Hiện tại event ghi danh chỉ chứa:

~~~json
{
  "eventType": "EnrollmentConfirmed",
  "enrollmentId": "ENR-501",
  "courseId": "COURSE-10"
}
~~~

Đề xuất thêm learnerId để Notification không phải gọi ngược Enrollment API:

~~~json
{
  "eventType": "EnrollmentConfirmed",
  "schemaVersion": 2,
  "enrollmentId": "ENR-501",
  "courseId": "COURSE-10",
  "learnerId": "LEARNER-17"
}
~~~

Thêm trường có thể tương thích ở cấp schema nếu consumer cũ bỏ qua trường chưa biết. Nhưng thay đổi có thể không tương thích với consumer sinh code từ schema đóng hoặc validator từ chối trường dư. Cần xác minh consumer thực tế trước khi kết luận.

### 6.4. Không triển khai trước khi chốt ngữ nghĩa

Nếu các nhóm chưa thống nhất event được phát khi payment authorized hay payment captured, việc đổi schema chưa giải quyết được khác biệt. Phải chốt ý nghĩa nghiệp vụ trước, rồi mới xác định payload và test.

## 7. Phân loại thay đổi và khả năng tương thích

Thay đổi cần được đánh giá theo cả cấu trúc và ngữ nghĩa.

### 7.1. Thay đổi thường có khả năng tương thích

Tùy hợp đồng:

- Thêm trường tùy chọn có default hợp lệ.
- Thêm metadata không làm thay đổi ý nghĩa trường cũ.
- Thêm endpoint mới mà không thay endpoint hiện có.
- Bổ sung enum mới nếu consumer được yêu cầu xử lý giá trị chưa biết an toàn.

Những thay đổi này vẫn cần kiểm tra consumer thực tế và schema validation.

### 7.2. Thay đổi có nguy cơ phá vỡ

- Xóa trường đang được consumer sử dụng.
- Đổi tên trường.
- Đổi kiểu dữ liệu.
- Làm trường tùy chọn thành bắt buộc.
- Thay đổi đơn vị hoặc semantics.
- Xóa enum value.
- Đổi mã lỗi hoặc status code.
- Thay đổi thứ tự hoặc semantics của state transition.
- Thay đổi điều kiện phát event.

### 7.3. Thay đổi cấu trúc nhưng giữ schema có thể vẫn phá vỡ ngữ nghĩa

Ví dụ, occurredAt trước đây có nghĩa thời điểm enrollment được commit, nhưng nay được đổi thành thời điểm request được nhận. Schema không đổi nhưng consumer tính thời hạn thông báo có thể hoạt động sai.

Mọi change review cần hỏi:

- Payload có thay đổi không?
- Ý nghĩa trường có thay đổi không?
- Thời điểm và thứ tự có thay đổi không?
- Lỗi và retry có thay đổi không?
- Tác dụng phụ có thay đổi không?
- Consumer có dựa vào hành vi ngầm nào không?

## 8. Versioning và vòng đời hợp đồng

Version giúp các nhóm biết họ đang tuân theo bộ quy tắc nào. Nó không tự giải quyết tương thích.

### 8.1. Version ở cấp nào?

Có thể version:

- API path hoặc header.
- Event schema.
- Message envelope.
- Domain specification.
- Consumer contract.
- Bộ executable examples.

Không nhất thiết mọi thứ tăng version cùng lúc. Cần xác định quan hệ giữa version API, schema và semantics.

### 8.2. Quy tắc version

Một chính sách có thể quy định:

- Patch: sửa lỗi tài liệu hoặc ví dụ không đổi semantics.
- Minor: mở rộng tương thích theo quy tắc đã công bố.
- Major: thay đổi không tương thích cần migration.

SemVer chỉ phù hợp khi hợp đồng và cách dùng version tuân thủ đúng ý nghĩa. Nếu version schema dùng quy ước khác, ghi rõ thay vì áp dụng tên gọi một cách hình thức.

### 8.3. Deprecation

Khi cần bỏ hợp đồng cũ:

1. Đánh dấu deprecated.
2. Công bố phiên bản thay thế.
3. Gửi thông báo đến consumer.
4. Cung cấp migration guide và ví dụ.
5. Theo dõi consumer còn dùng phiên bản cũ.
6. Đặt mốc kết thúc hỗ trợ.
7. Xác minh không còn consumer quan trọng trước khi retire.

Không xóa ví dụ phiên bản cũ khỏi lịch sử. Chúng có thể cần cho dữ liệu cũ, replay message hoặc điều tra sự cố.

### 8.4. Một version cần có trạng thái

Ví dụ:

- Draft.
- Proposed.
- Approved.
- Active.
- Deprecated.
- Retired.

Trạng thái cần gắn với ngày hiệu lực và nhóm consumer được hỗ trợ.

## 9. Phối hợp producer và consumer

Nhiều nhóm có thể triển khai song song. Hợp đồng cần giúp consumer chuẩn bị trước khi producer phát hành thay đổi.

### 9.1. Consumer-driven contract

Consumer-driven contract ghi lại phần hợp đồng mà consumer thực sự phụ thuộc:

- Endpoint hoặc event được dùng.
- Trường cần đọc.
- Response hoặc event được mong đợi.
- Hành vi với lỗi.
- Điều kiện và version.

Consumer tạo contract test hoặc contract artifact; provider xác minh implementation đáp ứng những contract được chấp nhận.

### 9.2. Provider verification

Provider cần xác minh:

- Schema và semantics response/event.
- Các trạng thái thành công và lỗi.
- Trường bắt buộc, tùy chọn và null.
- Header, authentication và version.
- Các contract của consumer đang được hỗ trợ.

Provider verification không có nghĩa provider phải chấp nhận mọi giả định riêng của từng consumer. Contract cần được review và thống nhất với owner.

### 9.3. Contract không thay thế test end-to-end

Contract test chứng minh một ranh giới giao tiếp đáp ứng ví dụ đã định nghĩa. Nó không chứng minh toàn bộ quy trình xuyên nhiều dịch vụ, dữ liệu production, quyền vận hành hoặc hành vi phục hồi. Cần bổ sung integration và end-to-end test cho các rủi ro tương ứng.

### 9.4. Ma trận consumer

| Consumer | Contract version | Trường phụ thuộc | Trạng thái xác minh | Owner |
|---|---|---|---|---|
| Notification | v1 | enrollmentId, courseId | PASS | Notification |
| Learning Analytics | v1 | enrollmentId, occurredAt | PASS | Analytics |
| Student Portal | v2 | enrollmentId, learnerId, status | Pending | Portal |

Ma trận giúp xác định consumer nào cần migration khi producer thay đổi.

## 10. Thay đổi tương thích bằng chiến lược Expand-Contract

Với hệ thống triển khai độc lập, producer và consumer có thể không phát hành cùng lúc. Chiến lược Expand-Contract giảm rủi ro khi chuyển đổi.

### 10.1. Expand

- Mở rộng schema hoặc API để hỗ trợ cả cách cũ và mới.
- Consumer mới có thể đọc trường mới.
- Producer tiếp tục cung cấp trường cũ trong thời gian chuyển đổi.
- Ví dụ chuẩn tắc bao phủ cả trạng thái chuyển tiếp.

### 10.2. Migrate

- Cập nhật từng consumer.
- Chạy contract verification.
- Theo dõi tỷ lệ consumer dùng version mới.
- Kiểm tra dữ liệu và event trong giai đoạn hỗn hợp.

### 10.3. Contract

- Chỉ bỏ trường hoặc endpoint cũ sau khi consumer đã chuyển.
- Kiểm tra telemetry hoặc registry để xác nhận không còn consumer đang dùng.
- Cập nhật đặc tả, ví dụ và migration record.
- Giữ lịch sử phiên bản cũ.

### 10.4. Ví dụ đổi tên trường

Giả sử learnerId cần thay bằng studentId.

1. Producer phát cả hai trường với cùng giá trị.
2. Consumer chuyển sang đọc studentId.
3. Contract test xác minh cả hai phiên bản trong giai đoạn chuyển tiếp.
4. Telemetry xác nhận không còn consumer đọc learnerId.
5. Producer bỏ learnerId theo mốc đã công bố.

Nếu đổi tên trực tiếp, consumer cũ có thể ngừng hoạt động ngay khi producer deploy.

## 11. Quản lý ví dụ khi nhiều nhóm thay đổi song song

Nhiều change proposal có thể chạm cùng một contract. Cần tránh merge các thay đổi riêng lẻ tạo ra một trạng thái không nhất quán.

### 11.1. Một thay đổi có thể có nhiều owner liên quan

Ví dụ Payment đổi trạng thái từ AUTHORIZED sang CAPTURED trước khi Enrollment phát event. Thay đổi này ảnh hưởng:

- Payment: trạng thái và thời điểm capture.
- Enrollment: điều kiện xác nhận ghi danh.
- Notification: nội dung thông báo.
- Finance: đối soát giao dịch.
- Operations: metric và alert.

Mỗi nhóm cần xác nhận phần tác động thuộc trách nhiệm của mình.

### 11.2. Change coordination

Khi có nhiều thay đổi đồng thời:

- Dùng change ID riêng.
- Liên kết các proposal phụ thuộc.
- Xác định thứ tự rollout.
- Ghi version đích.
- Chốt owner của contract.
- Tránh để hai PR sửa cùng một ví dụ chuẩn tắc theo hai nghĩa khác nhau.

### 11.3. Conflict trong tài liệu

Nếu hai nhóm sửa cùng một ví dụ:

1. So sánh thay đổi theo ý nghĩa, không chỉ diff văn bản.
2. Xác định quy tắc nguồn.
3. Xác định nhóm chịu trách nhiệm.
4. Yêu cầu owner quyết định nếu ngữ nghĩa thay đổi.
5. Cập nhật ví dụ và test sau quyết định.
6. Ghi lại lý do giải quyết conflict.

Không chọn phiên bản mới nhất theo timestamp nếu nội dung chưa được phê duyệt.

### 11.4. Đồng bộ không có nghĩa khóa mọi nhóm

Không cần mọi nhóm chờ nhau trong mọi thay đổi. Nếu contract ổn định và thay đổi nằm trong implementation detail của một context, nhóm có thể tự phát hành. Chỉ phối hợp khi thay đổi chạm hợp đồng, dữ liệu dùng chung, ngữ nghĩa hoặc rủi ro liên nhóm.

## 12. Ví dụ chuẩn tắc và executable examples

Executable examples giúp giảm khoảng cách giữa tài liệu và implementation. Nhưng chỉ những ví dụ được chọn đúng và có oracle rõ mới tạo ra bằng chứng hữu ích.

### 12.1. Gherkin

~~~gherkin
Feature: Xử lý callback thanh toán

  Scenario: Callback thành công được gửi lặp
    Given payment PAY-900 đã được capture
    And callback event evt-pay-900 đã được xử lý
    When provider gửi lại callback evt-pay-900
    Then trạng thái payment vẫn là CAPTURED
    And chỉ có một payment record cho giao dịch
    And không phát thêm event nghiệp vụ trùng
~~~

Ví dụ này làm rõ idempotency ở cấp nghiệp vụ. Cần xác định event ID hoặc idempotency key nào được dùng để nhận diện bản gửi lặp.

### 12.2. Data table

~~~gherkin
Scenario Outline: Từ chối ghi danh theo trạng thái khóa học
  Given khóa học có trạng thái "<courseStatus>"
  And số chỗ còn lại là <seats>
  When người học yêu cầu ghi danh
  Then kết quả là "<outcome>"

Examples:
  | courseStatus | seats | outcome   |
  | OPEN         | 2     | CONFIRMED |
  | OPEN         | 0     | REJECTED  |
  | CLOSED       | 2     | REJECTED  |
~~~

Mỗi hàng cần có tên hoặc cách nhận diện rõ trong báo cáo tự động. Nếu mỗi hàng có tác dụng phụ khác nhau, bổ sung cột expected effects hoặc tách scenario.

### 12.3. Không để Gherkin trở thành ngôn ngữ lập trình

Tránh:

- Nhiều bước kỹ thuật như gọi SQL update.
- Tên class hoặc method nội bộ.
- Biến số khó hiểu không có ý nghĩa nghiệp vụ.
- Một scenario có quá nhiều nhánh điều kiện.
- Step definition tổng quát che giấu hành vi thực.

Gherkin nên diễn đạt hành vi quan sát được. Các chi tiết thiết lập kỹ thuật nên nằm trong helper hoặc fixture, có thể truy vết và review riêng.

### 12.4. Ví dụ thực thi cần chạy trong môi trường phù hợp

Một ví dụ dùng fake Payment Provider có thể xác minh logic Enrollment khi nhận callback. Nó không chứng minh provider thật phát callback theo cùng semantics. Cần contract hoặc integration test với môi trường phù hợp cho ranh giới đó.

## 13. CI và kiểm soát chất lượng đặc tả

Đặc tả sống cần có kiểm tra tự động để phát hiện sai lệch sớm.

### 13.1. Các kiểm tra có thể chạy trong CI

- Kiểm tra schema hoặc OpenAPI hợp lệ.
- Kiểm tra ví dụ JSON/XML khớp schema.
- Chạy executable examples.
- Chạy consumer contract tests.
- Chạy provider verification.
- Phát hiện breaking change.
- Kiểm tra ID ví dụ trùng.
- Kiểm tra liên kết đến requirement hoặc owner bị thiếu.
- Kiểm tra ví dụ deprecated còn được tham chiếu.
- Sinh tài liệu từ nguồn chuẩn.

### 13.2. Gate theo loại thay đổi

| Thay đổi | Gate gợi ý |
|---|---|
| Sửa câu chữ không đổi semantics | Review owner và link validation |
| Thêm ví dụ chuẩn tắc | Domain review và test/example validation |
| Thêm trường optional | Schema compatibility và consumer verification |
| Đổi kiểu hoặc xóa trường | Breaking-change review, migration approval |
| Đổi semantics event | Domain approval và consumer impact review |
| Bỏ version cũ | Consumer inventory và deprecation gate |

Không nên yêu cầu toàn bộ end-to-end suite cho một thay đổi câu chữ không ảnh hưởng hành vi. Gate cần tương xứng với loại thay đổi và rủi ro.

### 13.3. Chặn thay đổi phá vỡ chưa được phê duyệt

CI có thể so sánh schema mới với version đã phát hành. Nhưng công cụ không hiểu đầy đủ ngữ nghĩa nghiệp vụ. Một schema diff không phát hiện được việc occurredAt đổi ý nghĩa. Cần kết hợp kiểm tra tự động với review domain.

### 13.4. Lưu bằng chứng CI

Mỗi lần xác minh nên ghi:

- Commit hoặc artifact version.
- Contract version.
- Consumer/provider version.
- Kết quả và thời gian.
- Môi trường.
- Báo cáo test.
- Danh sách consumer được xác minh.

Nhờ đó nhóm biết chính xác hợp đồng nào đã được kiểm tra với implementation nào.

## 14. Ngăn đặc tả bị lỗi thời

Một đặc tả có thể chính xác khi viết nhưng dần mất giá trị nếu không cập nhật theo thay đổi sản phẩm.

### 14.1. Dấu hiệu drift

- Test tự động phải sửa step để vượt qua nhưng ví dụ nguồn không đổi.
- Code có trường hoặc trạng thái không xuất hiện trong schema.
- Consumer dùng một trường không có trong contract.
- README mô tả version cũ.
- Có hai ví dụ mâu thuẫn cho cùng một quy tắc.
- Test bị skip lâu ngày nhưng vẫn được tính là coverage.
- Không ai nhận ownership của một contract.

### 14.2. Kiểm tra drift định kỳ

Theo chu kỳ hoặc khi release:

- Đối chiếu schema với implementation.
- Chạy executable examples.
- Kiểm tra contract registry và consumer inventory.
- Tìm test không chạy hoặc bị quarantine.
- Rà soát version deprecated.
- Xác nhận owner và ngày review.

### 14.3. Không sửa ví dụ để hợp thức hóa implementation sai

Khi test thất bại:

1. Xác định test đang phản ánh hợp đồng version nào.
2. Kiểm tra yêu cầu và quyết định đã phê duyệt.
3. Xác định implementation hay đặc tả sai.
4. Nếu hợp đồng đúng, sửa implementation.
5. Nếu nghiệp vụ thật sự thay đổi, tạo change proposal và cập nhật ví dụ có phê duyệt.

Không đổi expected result chỉ để làm CI xanh.

### 14.4. Ví dụ lỗi thời cần được retire có kiểm soát

Không xóa lịch sử ví dụ cũ nếu chúng có giá trị cho consumer còn dùng version cũ, replay event lịch sử, migration, điều tra sự cố hoặc kiểm tra backward compatibility. Đánh dấu deprecated hoặc retired và chỉ rõ thay thế bằng gì.

## 15. Thay đổi ngữ nghĩa và từ vựng chung

Nhiều lỗi tích hợp bắt nguồn từ việc cùng một từ có ý nghĩa khác nhau giữa các nhóm.

### 15.1. Glossary

Một glossary chung có thể định nghĩa:

| Thuật ngữ | Định nghĩa cần thống nhất |
|---|---|
| Reservation | Chỗ được giữ tạm thời hay một ghi danh đã xác nhận? |
| Enrollment | Bản ghi ghi danh ở trạng thái nào? |
| Payment authorized | Provider cho phép giao dịch nhưng đã capture chưa? |
| Payment captured | Tiền đã được thu theo semantics nào? |
| Confirmed | Đã commit dữ liệu, đã gửi event hay đã thông báo người dùng? |
| Cancelled | Hủy yêu cầu, reservation, enrollment hay payment? |

Glossary cần có owner và liên kết đến các contract sử dụng thuật ngữ.

### 15.2. Ví dụ phải dùng cùng ngôn ngữ

Nếu Enrollment dùng CONFIRMED khi transaction đã commit, còn Notification hiểu CONFIRMED là email đã gửi, các nhóm sẽ suy luận khác nhau. Hãy tách trạng thái nghiệp vụ và trạng thái giao nhận thông báo.

### 15.3. Đổi nghĩa cần được xem là change

Không coi việc đổi định nghĩa từ ngữ là chỉnh sửa tài liệu nhỏ. Nếu consumer dựa vào semantics cũ, thay đổi có thể phá vỡ hành vi dù schema không đổi.

## 16. Quản lý dữ liệu ví dụ và bảo mật

Ví dụ thường chứa ID người dùng, email, dữ liệu học tập hoặc thông tin giao dịch. Cần dùng dữ liệu an toàn và nhất quán.

### 16.1. Dữ liệu giả lập

Ưu tiên:

- ID giả có quy ước rõ.
- Email thuộc domain dành cho test.
- Số tiền và dữ liệu giao dịch không đại diện tài khoản thật.
- Nội dung bài nộp tổng hợp hoặc synthetic.
- Timestamp cố định khi cần xác minh logic thời gian.

### 16.2. Không đưa secret vào ví dụ

Không commit API key, access token, mật khẩu, private key, thông tin thanh toán thật hoặc dữ liệu cá nhân không có căn cứ sử dụng. Nếu ví dụ cần header Authorization, dùng placeholder rõ ràng và cấu hình secret bên ngoài.

### 16.3. Giữ tính tái lập

Dữ liệu ví dụ nên có giá trị cố định, không phụ thuộc thời gian hiện tại hoặc dữ liệu môi trường. Nếu cần dữ liệu sinh động, dùng fixture factory có seed và lưu kết quả khi thất bại.

## 17. Ví dụ xuyên suốt: thay đổi event ghi danh khi nhiều nhóm cùng phát triển

Giả sử Enrollment phát event EnrollmentConfirmed. Notification muốn có learnerId để gửi email mà không gọi ngược Enrollment API.

### 17.1. Hiện trạng

- Enrollment phát event sau khi ghi danh được commit.
- Payload có enrollmentId, courseId, occurredAt.
- Notification đọc enrollmentId và gọi Enrollment API để lấy người học.
- Analytics dùng courseId và occurredAt.

### 17.2. Đề xuất

Thêm learnerId vào event để Notification giảm một lần gọi API.

### 17.3. Các câu hỏi cần giải quyết

**Nghiệp vụ**

- learnerId có phải định danh ổn định không?
- Event có được phát khi ghi danh đang ở trạng thái pending không?
- occurredAt là lúc commit hay lúc phát event?
- Nếu ghi danh bị hủy ngay sau đó, event cũ được xử lý thế nào?

**Kỹ thuật**

- Consumer cũ có bỏ qua trường mới không?
- Schema registry có cho phép field optional không?
- Có cần default khi đọc event cũ không?
- Event replay có thể chứa version 1 không?
- Notification có còn cần gọi Enrollment API không?

**Vận hành**

- Có thể theo dõi consumer đang đọc version nào không?
- Rollback producer có ảnh hưởng consumer mới không?
- Có thể phát đồng thời hai version không?

### 17.4. Quyết định hợp đồng

Sau khi owner xác nhận, nhóm thống nhất:

- learnerId là trường bắt buộc từ schema v2.
- Schema v1 vẫn được hỗ trợ trong giai đoạn chuyển tiếp.
- Consumer phải xử lý event v1 bằng cách lấy learner ID từ API hoặc dùng fallback đã được chấp thuận.
- occurredAt giữ nguyên nghĩa là thời điểm enrollment được commit.
- Event có eventId ổn định để consumer deduplicate.

### 17.5. Ví dụ chuẩn tắc

~~~gherkin
Scenario: Notification xử lý event ghi danh phiên bản 2
  Given enrollment ENR-501 đã được commit
  And event v2 chứa learnerId LEARNER-17
  When Notification nhận EnrollmentConfirmed
  Then thông báo được gửi đến người học LEARNER-17
  And Notification không cần truy vấn Enrollment API để tìm learnerId
  And eventId được ghi nhận để chống xử lý trùng
~~~

~~~gherkin
Scenario: Notification xử lý event phiên bản 1 trong thời gian chuyển tiếp
  Given event v1 không có learnerId
  And event chứa enrollmentId ENR-501
  When Notification nhận event
  Then Notification dùng fallback đã được phê duyệt để lấy learnerId
  And xử lý event theo cùng quy tắc nghiệp vụ
~~~

### 17.6. Kế hoạch rollout

1. Enrollment mở rộng schema và phát learnerId theo v2 hoặc dạng tương thích đã thống nhất.
2. Notification triển khai hỗ trợ cả v1 và v2.
3. Contract tests chạy với cả hai payload.
4. Provider verification xác nhận event mới đúng schema và semantics.
5. Theo dõi số event v1/v2 và lỗi consumer.
6. Khi mọi consumer đã chuyển, đánh dấu v1 deprecated.
7. Sau thời hạn và xác minh consumer inventory, retire v1.

### 17.7. Bằng chứng cần lưu

- Change proposal ID.
- Quyết định của domain owner.
- Schema v1 và v2.
- Ví dụ chuẩn tắc.
- Consumer contract.
- Provider verification report.
- CI run và release version.
- Telemetry xác nhận consumer migration.
- Deprecation và retirement decision.

Ví dụ cho thấy thay đổi một trường có thể ảnh hưởng nhiều nhóm, và việc duy trì đặc tả cần bao gồm cả schema, ngữ nghĩa, consumer, rollout và bằng chứng.

## 18. Các sai lầm thường gặp

| Sai lầm | Hậu quả | Cách cải thiện |
|---|---|---|
| Mỗi nhóm giữ một bản đặc tả riêng | Quy tắc mâu thuẫn | Chỉ định nguồn chính thức và liên kết |
| Không có owner của contract | Không ai chốt thay đổi | Gán owner và decision authority |
| Chỉ chia sẻ payload mẫu | Bỏ qua semantics, retry và thứ tự | Bổ sung điều kiện, trạng thái và tác dụng phụ |
| Coi thêm field luôn tương thích | Consumer cũ có thể từ chối | Kiểm tra consumer và schema policy |
| Chỉ kiểm tra schema | Bỏ sót thay đổi ngữ nghĩa | Review domain examples |
| Consumer tự đoán nghĩa trường | Các nhóm diễn giải khác nhau | Duy trì glossary và ví dụ chuẩn tắc |
| Thay đổi producer trước khi báo consumer | Consumer có thể ngừng hoạt động | Change proposal và migration plan |
| Cập nhật code nhưng quên ví dụ | Đặc tả drift | CI và review artifact đồng bộ |
| Sửa expected để làm CI xanh | Hợp thức hóa defect | Đối chiếu nguồn và phê duyệt change |
| Bỏ version cũ ngay | Replay hoặc consumer cũ hỏng | Expand-contract và deprecation |
| Chỉ kiểm tra happy path | Lỗi ở duplicate, timeout và trạng thái chuyển tiếp | Thêm ví dụ failure/recovery |
| Không lưu quyết định | Không biết vì sao hợp đồng đổi | Ghi change ID, owner và revision |
| Dùng dữ liệu thật trong ví dụ | Rò rỉ thông tin | Synthetic data và secret ngoài repo |
| Bắt mọi nhóm review mọi thay đổi | Quy trình chậm và nhiễu | Chỉ mời nhóm bị ảnh hưởng theo impact |

## 19. Quy trình duy trì đặc tả bằng ví dụ

1. Xác định quy tắc hoặc hợp đồng và nguồn chính thức.
2. Gán owner, producer, consumer và người có quyền quyết định.
3. Viết ví dụ chuẩn tắc cho thành công, từ chối, biên và lỗi quan trọng.
4. Gắn ID, version, trạng thái và liên kết yêu cầu.
5. Đánh giá thay đổi theo cấu trúc, ngữ nghĩa và tác động consumer.
6. Tạo change proposal với ví dụ trước/sau.
7. Review với các nhóm chịu ảnh hưởng và owner nghiệp vụ.
8. Chốt compatibility policy, version và migration plan.
9. Cập nhật schema, executable examples và contract tests.
10. Chạy CI, consumer contract và provider verification.
11. Triển khai theo chiến lược tương thích.
12. Theo dõi consumer và hành vi trong rollout.
13. Deprecate và retire version cũ theo quyết định.
14. Kiểm tra drift và cập nhật truy vết sau mỗi release.

## 20. Checklist cho nhiều nhóm cùng phát triển

- [ ] Mỗi quy tắc và hợp đồng có nguồn chính thức.
- [ ] Owner và quyền quyết định được xác định.
- [ ] Producer và consumer liên quan được liệt kê.
- [ ] Ví dụ phân biệt minh họa, chuẩn tắc và thực thi.
- [ ] Mỗi ví dụ có ID, mục đích, version và trạng thái.
- [ ] Ví dụ bao gồm thành công, từ chối, biên và failure/recovery phù hợp.
- [ ] API/event payload đi kèm semantics, thời điểm và tác dụng phụ.
- [ ] Glossary thống nhất thuật ngữ giữa các nhóm.
- [ ] Change proposal có ví dụ trước/sau và impact analysis.
- [ ] Thay đổi được phân loại về cấu trúc và ngữ nghĩa.
- [ ] Consumer được thông báo và có thời gian migration.
- [ ] Versioning và deprecation policy rõ ràng.
- [ ] Expand-contract được dùng khi producer/consumer rollout lệch thời điểm.
- [ ] Consumer contract và provider verification được chạy.
- [ ] CI kiểm tra schema, examples, compatibility và traceability phù hợp.
- [ ] Không dùng CI schema diff để thay thế review ngữ nghĩa.
- [ ] Test thất bại được đối chiếu với nguồn trước khi đổi expected.
- [ ] Ví dụ cũ được đánh dấu deprecated hoặc retired, không xóa lịch sử cần thiết.
- [ ] Dữ liệu ví dụ không chứa secret hoặc thông tin cá nhân thật.
- [ ] Evidence gắn với version, commit, môi trường và test run.
- [ ] Có kiểm tra định kỳ để phát hiện specification drift.

## Kết luận

Khi nhiều nhóm cùng phát triển, đặc tả bằng ví dụ cần được duy trì như một hợp đồng có owner, nguồn chính thức, version và quy trình thay đổi. Ví dụ phải làm rõ điều kiện, payload, ngữ nghĩa, trạng thái và kết quả; các nhóm liên quan cần review trước khi thay đổi có hiệu lực. Consumer contract, provider verification và CI giúp phát hiện sai lệch, còn expand-contract và deprecation giúp rollout an toàn khi các nhóm phát hành khác thời điểm. Hãy lưu change proposal, quyết định, bằng chứng và lịch sử version để mọi nhóm biết đang dựa vào thỏa thuận nào. Một đặc tả sống có giá trị khi ví dụ, implementation và cách dùng thực tế tiếp tục nhất quán qua các lần thay đổi.
