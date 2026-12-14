# Given–When–Then và diễn đạt tình huống theo hành vi

## 1. Một tình huống tốt mô tả hành vi, không kể lại thao tác

Một nhân viên đặt phòng họp ROOM-A từ 09:00 đến 10:00. Sau đó, một nhân viên khác yêu cầu đặt cùng phòng từ 09:30 đến 10:30. Hệ thống phải từ chối yêu cầu thứ hai vì hai khoảng thời gian chồng lấn. Khi mô tả tình huống này, nhóm cần thống nhất ba điều: trạng thái ban đầu của phòng, hành động của người dùng và kết quả nghiệp vụ có thể quan sát.

Nếu test chỉ ghi “mở màn hình, nhấn nút, nhập dữ liệu, nhấn Lưu”, người đọc biết tester đã thao tác gì nhưng chưa hiểu hành vi nào cần được bảo vệ. Nếu chỉ ghi “hệ thống xử lý overlap đúng”, câu mô tả lại quá mơ hồ để thực thi và đánh giá.

**Given–When–Then (GWT)** là cách cấu trúc tình huống kiểm thử theo ba phần:

- **Given:** bối cảnh và điều kiện ban đầu có liên quan.
- **When:** hành động hoặc sự kiện kích hoạt hành vi.
- **Then:** kết quả quan sát được mà hệ thống phải tạo ra.

GWT thường được dùng để diễn đạt acceptance criteria, scenario và ví dụ kiểm thử bằng ngôn ngữ gần với nghiệp vụ. Nó giúp Product Owner, developer, tester và người liên quan thảo luận cùng một hành vi mà không cần bắt đầu từ chi tiết triển khai.

GWT không tự tạo ra yêu cầu đúng và cũng không thay thế test oracle. Chất lượng của scenario vẫn phụ thuộc vào test basis, điều kiện rõ ràng, expected có thể quan sát và dữ liệu phù hợp.

Trong chương **Cấu trúc phép kiểm thử** của module **VALIDATION_TESTING_FUNDAMENTALS**, bài học này giúp bạn chuyển yêu cầu thành tình huống theo hành vi, viết Given–When–Then rõ ràng và dùng scenario để hỗ trợ kiểm thử thủ công hoặc tự động.

Sau bài học, bạn có thể:

1. Giải thích vai trò của Given, When và Then trong một scenario.
2. Chuyển yêu cầu nghiệp vụ thành tình huống có điều kiện, hành động và kết quả quan sát được.
3. Phân biệt scenario theo hành vi với kịch bản chỉ liệt kê thao tác UI.
4. Viết Given đủ ngữ cảnh nhưng không nhồi chi tiết không liên quan.
5. Viết When tập trung vào hành động hoặc trigger chính.
6. Viết Then cụ thể, có thể quan sát và đối chiếu với oracle.
7. Dùng Scenario Outline và Examples cho các trường hợp cùng cấu trúc.
8. Nhận diện scenario mơ hồ, trùng lặp, phụ thuộc lẫn nhau hoặc chứa quá nhiều hành vi.
9. Tổ chức Background, data table và nhiều assertion một cách có chủ đích.
10. Liên kết scenario với requirement, risk, test data và evidence.

**Tình huống xuyên suốt (giả định học tập):** hệ thống đặt phòng họp có web UI, Booking API, database và Notification Service. Các quy tắc và dữ liệu trong bài là ví dụ giảng dạy; dự án thực tế phải dùng yêu cầu và acceptance criteria đã được phê duyệt.

## 2. GWT là cấu trúc diễn đạt hành vi

### 2.1. Given — bối cảnh ban đầu

Given mô tả những điều đã đúng trước khi hành động chính xảy ra. Có thể bao gồm:

- Người dùng và quyền của họ.
- Trạng thái hiện tại của đối tượng.
- Dữ liệu đã tồn tại.
- Cấu hình hoặc điều kiện môi trường có liên quan.
- Thời điểm hoặc điều kiện thời gian.
- Trạng thái của dependency nếu thuộc phạm vi scenario.

Ví dụ:

> Given phòng ROOM-A có một booking Confirmed từ 09:00 đến 10:00

Bối cảnh này đủ để hiểu vì sao một booking tiếp theo có thể bị xung đột. Không cần đưa vào Given những chi tiết không ảnh hưởng đến hành vi, chẳng hạn màu nền trang hoặc phiên bản trình duyệt nếu scenario không kiểm tra giao diện.

### 2.2. When — hành động hoặc sự kiện kích hoạt

When mô tả hành động chính làm hệ thống chuyển từ trạng thái ban đầu sang trạng thái cần kiểm tra.

Ví dụ:

> When một Employee gửi yêu cầu đặt ROOM-A từ 09:30 đến 10:30

When nên tập trung vào một trigger có ý nghĩa. Nếu scenario chứa nhiều hành động độc lập, người đọc khó biết hành động nào tạo ra kết quả trong Then.

Một When có thể là:

- Người dùng thực hiện một hành động.
- Client gửi một request.
- Một event được nhận.
- Một thời điểm hoặc điều kiện thời gian xảy ra.
- Một job hoặc worker xử lý dữ liệu.
- Một thay đổi trạng thái từ hệ thống bên ngoài.

### 2.3. Then — kết quả quan sát được

Then mô tả điều phải đúng sau hành động:

> Then hệ thống từ chối yêu cầu với mã ROOM_TIME_CONFLICT và không tạo booking Confirmed mới.

Then nên mô tả outcome, state hoặc side effect quan trọng. Tránh viết “hệ thống hoạt động đúng”, “hiển thị hợp lý” hoặc “xử lý thành công” nếu không có tiêu chí cụ thể.

Kết quả có thể gồm:

- Response theo API contract.
- Trạng thái cuối của entity.
- Dữ liệu được tạo, cập nhật hoặc không thay đổi.
- Event được phát hoặc không được phát.
- Thông báo người dùng nhìn thấy.
- Quyền truy cập được cho phép hoặc từ chối.
- Metric hoặc giới hạn chất lượng.
- Một invariant phải được giữ.

### 2.4. Một scenario tối thiểu

~~~gherkin
Scenario: Từ chối booking chồng lấn cùng phòng
  Given phòng "ROOM-A" có booking Confirmed từ "09:00" đến "10:00"
  When Employee yêu cầu đặt "ROOM-A" từ "09:30" đến "10:30"
  Then yêu cầu bị từ chối với mã "ROOM_TIME_CONFLICT"
  And không có booking Confirmed mới được tạo
~~~

Scenario trên diễn đạt một hành vi nghiệp vụ. Cách thao tác UI hay API được chọn trong bước triển khai test, tùy cấp độ kiểm thử.

## 3. Bắt đầu từ hành vi và test basis

### 3.1. Không viết GWT bằng suy đoán

Trước khi viết scenario, hãy xác định căn cứ:

- Requirement ID.
- Acceptance criteria.
- Business rule.
- API contract hoặc event contract.
- State model.
- Approved example.
- Quy định chất lượng hoặc security policy liên quan.

Nếu yêu cầu chưa rõ, ghi câu hỏi làm rõ. GWT không phải cách hợp thức hóa một giả định cá nhân thành expected result.

Ví dụ, quy tắc “booking phải được hủy trước giờ họp ít nhất 120 phút” cần xác định mốc đúng 120 phút có được phép hay không. Không tự chọn dấu nhỏ hơn hoặc nhỏ hơn/bằng khi nguồn chưa nói rõ.

### 3.2. Tách yêu cầu thành điều kiện và kết quả

Một yêu cầu có thể chứa nhiều hành vi:

> Owner được hủy booking khi còn ít nhất 120 phút; booking chuyển sang Cancelled; slot được giải phóng; hệ thống ghi audit.

Có thể phân tách thành các scenario:

- Owner hủy booking khi còn hơn 120 phút.
- Owner hủy booking đúng mốc 120 phút.
- Owner hủy booking khi còn ít hơn 120 phút.
- Người không phải owner thử hủy booking.
- Booking chuyển trạng thái và slot được giải phóng.
- Audit ghi nhận hành động theo policy.

Không nhất thiết mỗi dòng trong requirement trở thành một scenario. Hãy nhóm theo hành vi có cùng điều kiện và cùng mục tiêu kiểm tra.

### 3.3. Dùng một scenario để trả lời một câu hỏi chính

Một scenario tốt thường trả lời một câu hỏi có thể diễn đạt thành một câu:

- Booking chồng lấn có bị từ chối không?
- Viewer có bị ngăn truy cập booking của tenant khác không?
- Retry cùng idempotency key có tạo duplicate không?
- Owner có hủy được booking đúng mốc giới hạn không?

Nếu scenario vừa kiểm tra quyền, vừa kiểm tra hiệu năng, vừa kiểm tra notification và migration, hãy tách để kết quả dễ hiểu và failure dễ định vị.

## 4. Viết Given rõ nhưng không thừa

### 4.1. Chỉ đưa điều kiện ảnh hưởng đến hành vi

Given nên chứa precondition cần thiết để scenario có ý nghĩa:

- Booking hiện có và trạng thái của nó.
- Role/tenant của người thực hiện.
- Phòng và khoảng thời gian.
- Feature flag nếu nó thay đổi hành vi.
- Trạng thái dependency nếu scenario kiểm tra xử lý lỗi tích hợp.

Không đưa toàn bộ dữ liệu fixture vào câu Given nếu chỉ vài thuộc tính quan trọng. Chi tiết kỹ thuật có thể nằm trong data table hoặc fixture.

### 4.2. Tránh Given phụ thuộc vào một test khác

Scenario không nên nói:

> Given scenario “Tạo booking thành công” đã chạy

Cách viết này làm scenario phụ thuộc vào thứ tự thực thi và kết quả của một scenario khác. Thay vào đó, mô tả trạng thái cần có:

> Given booking BK-TEST-01 tồn tại ở trạng thái Confirmed

Mỗi scenario nên tự chuẩn bị hoặc khai báo rõ precondition của nó.

### 4.3. Dùng trạng thái nghiệp vụ thay cho thao tác chuẩn bị

Thay vì:

> Given tester mở trang đặt phòng, nhấn nút Tạo, nhập tên phòng và nhấn Lưu

Có thể viết:

> Given Employee có quyền đặt phòng và ROOM-A đang trống trong khoảng 09:00–10:00

Các bước UI thuộc implementation của test. GWT nên tập trung vào trạng thái và hành vi, trừ khi mục tiêu chính là kiểm tra trải nghiệm giao diện.

### 4.4. Given không được giấu hành động chính

Nếu Given nói “booking đã bị hủy” và When lại “người dùng hủy booking”, scenario có thể đã thiết lập trước kết quả cần kiểm tra. Hãy đảm bảo precondition và trigger tách biệt.

### 4.5. Ví dụ Given tốt và chưa tốt

| Chưa tốt | Vấn đề | Tốt hơn |
| --- | --- | --- |
| Given hệ thống sẵn sàng | Không xác định điều kiện nào quan trọng | Given Booking API đang nhận request trên build X và ROOM-A tồn tại |
| Given dữ liệu hợp lệ | Không biết hợp lệ theo quy tắc nào | Given Employee có quyền và khoảng thời gian nằm trong miền cho phép |
| Given đã chạy test tạo booking | Phụ thuộc scenario khác | Given booking BK-TEST-01 đang Confirmed |
| Given tester mở Chrome và click menu | Chi tiết thao tác không phải precondition nghiệp vụ | Given người dùng đã đăng nhập với role Employee |

## 5. Viết When tập trung vào trigger

### 5.1. Một hành động chính

When nên mô tả trigger làm phát sinh hành vi:

> When Employee gửi yêu cầu hủy booking BK-TEST-01

Không nên nhồi toàn bộ chuỗi chuẩn bị, đăng nhập, mở trang, nhập từng trường và xác nhận vào When. Những bước đó có thể nằm trong automation implementation hoặc Given nếu trạng thái đăng nhập là điều kiện cần.

### 5.2. Khi có nhiều hành động

Một số hành vi chỉ xuất hiện qua chuỗi tương tác. Có thể dùng nhiều bước When hoặc And khi chúng là một quy trình liên tục và cần thiết.

Ví dụ:

~~~gherkin
Scenario: Xác nhận booking sau khi chọn phòng
  Given Employee có quyền đặt phòng
  When Employee chọn ROOM-A
  And Employee chọn khoảng 09:00 đến 10:00
  And Employee xác nhận yêu cầu
  Then booking được tạo ở trạng thái Confirmed
~~~

Nếu mỗi hành động kiểm tra một outcome độc lập, cân nhắc tách scenario để tránh một scenario quá dài.

### 5.3. Event và thời gian cũng có thể là When

Không phải mọi trigger đều là thao tác của con người:

~~~gherkin
Scenario: Đánh dấu booking hết hạn sau thời điểm giữ chỗ
  Given booking BK-TEST-02 đang ở trạng thái Pending
  And thời hạn giữ chỗ kết thúc lúc 10:00
  When expiry worker xử lý booking sau mốc 10:00
  Then booking chuyển sang trạng thái Expired
~~~

Expected phải theo quy tắc expiry và semantics của worker. Nếu xử lý bất đồng bộ, cần định nghĩa thời hạn quan sát và điểm kiểm tra.

## 6. Viết Then cụ thể và quan sát được

### 6.1. Tránh kết quả mơ hồ

Các câu Then yếu:

- Then hệ thống xử lý đúng.
- Then booking được lưu thành công.
- Then người dùng thấy thông báo phù hợp.
- Then không có vấn đề xảy ra.
- Then hệ thống hoạt động ổn định.

Hãy thay bằng kết quả quan sát được:

- Then response có status 201 và booking ID.
- Then booking tồn tại ở trạng thái Confirmed.
- Then thông báo hiển thị mã ROOM_TIME_CONFLICT.
- Then không có booking Confirmed mới cho khoảng bị xung đột.
- Then request hoàn tất trong giới hạn được xác định bởi requirement.

### 6.2. Then cần chỉ rõ điểm quan sát khi có nhiều lớp

Ví dụ “booking được lưu” có thể chỉ việc API trả 201 hoặc record thực sự tồn tại trong database. Nếu claim bao gồm persistence, Then nên nói rõ:

> Then một booking có ID được trả về tồn tại trong kho dữ liệu ở trạng thái Confirmed.

Nếu claim chỉ kiểm tra API response, không mở rộng Then thành persistence.

### 6.3. Kiểm tra cả điều phải xảy ra và điều không được xảy ra

Với request bị từ chối, có thể cần xác minh:

- Error code đúng.
- Không tạo record mới.
- Không phát event Confirmed.
- Không gửi notification thành công.
- Trạng thái cũ không thay đổi.

Không cần liệt kê mọi side effect trong mọi scenario. Chọn những điều thuộc test basis và rủi ro của hành vi.

### 6.4. Nhiều Then có thể thuộc cùng một outcome

Một hành vi có thể tạo ra nhiều quan sát liên quan:

~~~gherkin
Scenario: Hủy booking thành công
  Given booking BK-TEST-03 đang Confirmed và người yêu cầu là owner
  When owner hủy booking trước mốc giới hạn
  Then booking chuyển sang Cancelled
  And slot phòng được giải phóng
  And audit record ghi actor và booking ID
~~~

Ba kết quả này là các phần của cùng một nghiệp vụ hủy. Nếu notification hoặc Calendar sync có vòng đời bất đồng bộ riêng, có thể cần scenario riêng.

## 7. Diễn đạt theo ngôn ngữ nghiệp vụ

### 7.1. Viết cho người hiểu nghiệp vụ

Scenario nên ưu tiên từ vựng mà người dùng, Product Owner và nhóm phát triển hiểu thống nhất:

- “Owner hủy booking” thay vì “gọi method cancel()”.
- “Phòng đang được giữ” thay vì “record có flag hold=true”.
- “Người dùng không thuộc tenant” thay vì “tenantId mismatch ở middleware”.
- “Lịch đã đồng bộ” thay vì “consumer ack message”.

Chi tiết implementation có thể xuất hiện trong bước automation hoặc evidence, nhưng không nên chi phối mô tả hành vi nếu không phải mục tiêu kiểm thử.

### 7.2. Tránh ngôn ngữ chủ quan

Các từ như “nhanh”, “đẹp”, “hợp lý”, “dễ dùng”, “an toàn” cần được chuyển thành tiêu chí cụ thể hoặc rubric.

Ví dụ:

- “Nhanh” → p95 dưới ngưỡng đã duyệt trong workload được xác định.
- “Thông báo dễ hiểu” → nội dung nêu nguyên nhân và hành động tiếp theo theo rubric.
- “An toàn” → role không được phép không thể đọc resource qua UI/API/export.
- “Không trùng lịch” → không tồn tại hai booking Confirmed overlap theo quy tắc khoảng thời gian.

### 7.3. Glossary và từ vựng thống nhất

Nếu nhóm dùng các thuật ngữ Pending, Confirmed, Cancelled, Expired, hãy định nghĩa chính xác. Không dùng “đã đặt”, “đang giữ”, “đã xác nhận” thay nhau nếu chúng biểu thị state khác nhau.

GWT có ích khi cùng một từ mang cùng một ý nghĩa trong requirement, UI, API và test report.

## 8. Scenario, Scenario Outline và Examples

### 8.1. Scenario cho một trường hợp cụ thể

Dùng Scenario khi một bộ điều kiện và kết quả có ý nghĩa riêng:

~~~gherkin
Scenario: Từ chối hủy booking quá sát giờ họp
  Given booking BK-TEST-04 bắt đầu lúc 10:00
  And hiện tại là 08:01
  And người yêu cầu là owner
  When owner gửi yêu cầu hủy
  Then yêu cầu bị từ chối với mã CANCELLATION_WINDOW_CLOSED
  And booking vẫn ở trạng thái Confirmed
~~~

### 8.2. Scenario Outline cho cùng một quy tắc với nhiều dữ liệu

Nếu nhiều trường hợp có cùng cấu trúc hành vi và chỉ khác input, dùng Scenario Outline:

~~~gherkin
Scenario Outline: Kiểm tra giới hạn thời gian hủy
  Given booking bắt đầu lúc "10:00"
  And hiện tại còn "<minutes_before>" phút
  And người yêu cầu là owner
  When owner gửi yêu cầu hủy
  Then kết quả là "<expected_result>"

  Examples:
    | minutes_before | expected_result |
    | 121            | Allowed         |
    | 120            | Allowed         |
    | 119            | Rejected        |
~~~

Ví dụ giả định quy tắc cho phép hủy khi còn ít nhất 120 phút. Chỉ dùng bảng này khi test basis xác nhận mốc bằng được chấp nhận.

### 8.3. Khi nào không nên dùng Scenario Outline?

Không gom các trường hợp nếu:

- Expected khác nhau về bản chất.
- Các bước thực hiện khác đáng kể.
- Mỗi dòng cần setup hoặc cleanup riêng phức tạp.
- Một số trường hợp có risk hoặc owner khác nhau.
- Bảng Examples quá lớn và khó đọc.
- Người review không thể hiểu từng dòng mà không tra cứu nhiều nơi.

Scenario Outline nên làm rõ một quy tắc, không biến thành bảng dữ liệu khó kiểm soát.

### 8.4. Chọn tập Examples có ý nghĩa

Với giới hạn tối thiểu 120 phút, các giá trị đại diện thường gồm:

- Ngay trên boundary.
- Đúng boundary.
- Ngay dưới boundary.

Nếu quy tắc có timezone, ngày lễ hoặc quyền khác nhau, đó có thể là scenario riêng hoặc một chiều dữ liệu bổ sung nếu cấu trúc vẫn dễ hiểu.

## 9. Dùng And, But và Background

### 9.1. And và But

And nối thêm điều kiện hoặc kết quả cùng vai trò với bước trước. But nhấn mạnh một ngoại lệ hoặc điều ngược kỳ vọng.

~~~gherkin
Scenario: Viewer không được hủy booking
  Given booking BK-TEST-05 đang Confirmed
  And người dùng đăng nhập với role Viewer
  When Viewer gửi yêu cầu hủy booking
  Then yêu cầu bị từ chối
  But trạng thái booking vẫn là Confirmed
~~~

Không lạm dụng And để biến scenario thành danh sách dài không có cấu trúc. Nếu một bước có ý nghĩa độc lập, cân nhắc scenario riêng.

### 9.2. Background

Background mô tả bối cảnh chung được áp dụng cho các scenario trong cùng một Feature hoặc nhóm scenario theo cú pháp được công cụ hỗ trợ.

~~~gherkin
Feature: Quản lý booking

  Background:
    Given tenant "TENANT-A" đang hoạt động
    And phòng "ROOM-A" tồn tại

  Scenario: Tạo booking hợp lệ
    Given ROOM-A còn trống từ 09:00 đến 10:00
    When Employee tạo booking
    Then booking được xác nhận

  Scenario: Từ chối booking chồng lấn
    Given ROOM-A có booking Confirmed từ 09:00 đến 10:00
    When Employee đặt ROOM-A từ 09:30 đến 10:30
    Then yêu cầu bị từ chối
~~~

Background nên ngắn và thực sự chung. Nếu chứa quá nhiều điều kiện, người đọc phải ghi nhớ một lượng lớn ngữ cảnh ẩn trước khi hiểu từng scenario.

### 9.3. Tránh Background làm mất tính tự chứa

Nếu một scenario chỉ dễ hiểu khi đọc nhiều đoạn Background, có thể đưa điều kiện quan trọng vào scenario hoặc liên kết tới fixture có tên rõ. Mục tiêu là người đọc có thể hiểu scenario độc lập mà không phải lần theo quá nhiều setup ẩn.

## 10. Dùng data table và doc string

### 10.1. Data table

Data table phù hợp khi một bước cần nhiều bản ghi hoặc nhiều thuộc tính có cấu trúc:

~~~gherkin
Given các booking sau tồn tại:
  | booking_id | room_id | start | end   | status    |
  | BK-101     | ROOM-A  | 09:00 | 10:00 | Confirmed |
  | BK-102     | ROOM-B  | 09:00 | 10:00 | Confirmed |
~~~

Bảng cần có cột rõ nghĩa và dữ liệu đủ để hiểu trạng thái. Không nhồi dữ liệu không liên quan.

### 10.2. Doc string

Doc string có thể chứa nội dung nhiều dòng như payload hoặc văn bản:

~~~gherkin
When client gửi yêu cầu tạo booking:
  """
  {
    "roomId": "ROOM-A",
    "start": "2026-05-10T09:00:00Z",
    "end": "2026-05-10T10:00:00Z"
  }
  """
Then response tuân thủ API contract
~~~

Nếu payload chỉ là chi tiết triển khai của API test, cần cân nhắc tách scenario hành vi và data fixture. Không để GWT trở thành tài liệu API đầy đủ nếu mục tiêu là diễn đạt hành vi nghiệp vụ.

## 11. Scenario cho nhiều cấp độ kiểm thử

### 11.1. Acceptance và system testing

GWT đặc biệt hữu ích để diễn đạt hành vi từ góc nhìn người dùng hoặc nghiệp vụ:

~~~gherkin
Scenario: Employee đặt được phòng còn trống
  Given Employee có quyền đặt phòng
  And ROOM-A còn trống từ 09:00 đến 10:00
  When Employee xác nhận đặt ROOM-A trong khoảng đó
  Then booking được xác nhận
  And lịch của Employee hiển thị booking
~~~

Automation có thể thao tác UI hoặc API tùy mục tiêu. Scenario không nên ép buộc một cách triển khai duy nhất nếu nhiều cách kiểm tra đều hợp lệ.

### 11.2. API testing

GWT có thể mô tả request và response:

~~~gherkin
Scenario: API từ chối request thiếu roomId
  Given client có token với scope booking:create
  When client gửi request tạo booking không có roomId
  Then API trả lỗi validation theo contract
  And không có booking nào được tạo
~~~

Ở API test, Then thường kiểm tra status, error schema và state cuối theo contract.

### 11.3. Integration testing

Khi kiểm tra tích hợp, Given có thể thiết lập trạng thái dependency và When kích hoạt luồng:

~~~gherkin
Scenario: Calendar Provider timeout sau khi booking được commit
  Given Booking API và database hoạt động
  And Calendar Provider sandbox trả timeout
  When Employee tạo booking hợp lệ
  Then booking nội bộ vẫn ở trạng thái theo transaction contract
  And trạng thái đồng bộ được ghi nhận để retry
~~~

Expected phải căn cứ vào contract tích hợp. Không giả định booking phải rollback hoặc giữ Confirmed nếu quy tắc chưa được chốt.

### 11.4. Security testing

~~~gherkin
Scenario: User không thuộc tenant không đọc được booking
  Given booking BK-TEST-06 thuộc TENANT-A
  And người dùng thuộc TENANT-B
  When người dùng yêu cầu đọc BK-TEST-06
  Then API từ chối truy cập theo authorization contract
  And không trả nội dung booking
~~~

Không ghi token thật hoặc dữ liệu nhạy cảm vào scenario. Dùng test identity và ID tổng hợp.

### 11.5. Performance testing

GWT có thể diễn đạt điều kiện tải và kết quả đo:

~~~gherkin
Scenario: Tìm phòng đáp ứng mục tiêu độ trễ
  Given hệ thống dùng workload profile đã được phê duyệt với 50 virtual users
  When workload tìm phòng chạy trong cửa sổ đo quy định
  Then p95 latency không vượt ngưỡng của performance requirement
  And error rate nằm trong giới hạn được duyệt
~~~

Scenario cần tham chiếu workload, thời gian warm-up, duration, môi trường và cách tính metric. “Hệ thống phản hồi nhanh” không phải expected có thể đo.

## 12. Diễn đạt hành vi bất đồng bộ

### 12.1. Phân biệt trigger và thời điểm quan sát

Với queue hoặc worker, When có thể là event được publish, còn Then là trạng thái cuối sau khi consumer xử lý.

Ví dụ:

~~~gherkin
Scenario: Worker gửi notification sau khi booking được xác nhận
  Given booking BK-TEST-07 vừa chuyển sang Confirmed
  When Notification Worker xử lý event BookingConfirmed
  Then một notification được tạo cho người tổ chức
~~~

Nếu hệ thống eventual consistency, cần xác định điều kiện quan sát và timeout từ contract. Không dùng một câu Then không giới hạn như “notification cuối cùng sẽ xuất hiện”.

### 12.2. Polling có giới hạn trong automation

Implementation của Then có thể chờ điều kiện với timeout:

~~~typescript
await waitUntil(
  () => notificationRepository.existsForBooking(bookingId),
  { timeoutMs: 5000, intervalMs: 100 }
);
expect(await notificationRepository.countForBooking(bookingId)).toBe(1);
~~~

Đây là chi tiết automation, không nhất thiết phải đưa toàn bộ vào GWT. Timeout cần dựa trên SLA hoặc quy ước test environment; polling không được che một failure đã vượt ngưỡng.

### 12.3. Tránh Then chỉ nói “sau một lúc”

Hãy xác định:

- Điều kiện kết thúc chờ.
- Thời hạn tối đa.
- Điểm quan sát.
- Trạng thái cuối kỳ vọng.
- Hành vi khi timeout.

Điều này giúp test phân biệt eventual consistency hợp lệ với xử lý bị treo.

## 13. Chất lượng scenario và anti-pattern

### 13.1. Scenario quá dài

Nếu một scenario chứa đăng nhập, tạo booking, chỉnh sửa, hủy, export, notification và báo cáo, khi Fail sẽ khó biết hành vi nào sai.

Tách theo hành vi chính và dùng fixture/background để tránh lặp setup hợp lý.

### 13.2. Scenario kiểm tra implementation thay vì hành vi

Ví dụ:

> When BookingService gọi repository.save() và gọi mapper.toEntity()

Đây là mô tả chi tiết nội bộ. Chỉ dùng khi test objective là contract của component hoặc interaction nội bộ có ý nghĩa. Với acceptance scenario, hãy mô tả hành vi người dùng hoặc hệ thống quan sát được.

### 13.3. Given quá nhiều chi tiết

Một Given dài liệt kê mọi cột database làm người đọc khó nhận ra điều kiện quan trọng. Chỉ nêu các thuộc tính ảnh hưởng đến scenario; phần data chi tiết đặt trong table/fixture.

### 13.4. When chứa nhiều trigger không liên quan

Nếu scenario có nhiều hành động độc lập và nhiều kết quả, tách thành scenario riêng hoặc dùng chuỗi hành động có quan hệ rõ.

### 13.5. Then không đo được

“Then hệ thống xử lý thành công” không chỉ ra success nghĩa là gì. Xác định response, state, event hoặc metric cụ thể.

### 13.6. Then mô tả quá nhiều chi tiết nội bộ

Kiểm tra thứ tự gọi private method hoặc tên bảng database có thể làm scenario dễ vỡ khi refactor. Chỉ kiểm tra chi tiết đó khi nó thuộc contract hoặc test objective.

### 13.7. Scenario trùng lặp

Nhiều scenario khác tên nhưng cùng điều kiện và expected gây chi phí bảo trì. Dùng Scenario Outline khi cùng một quy tắc được kiểm tra trên các giá trị khác nhau; nếu mục tiêu khác nhau, giữ scenario riêng.

### 13.8. Expected tự mâu thuẫn

Nếu Then yêu cầu API từ chối nhưng cũng yêu cầu booking được tạo, scenario cần làm rõ phần nào bị từ chối và trạng thái nào được phép thay đổi. Kiểm tra tính nhất quán giữa response, state và side effect.

### 13.9. Bảng anti-pattern

| Anti-pattern | Vấn đề | Cách cải thiện |
| --- | --- | --- |
| Given hệ thống sẵn sàng | Không rõ precondition | Nêu trạng thái và quyền liên quan |
| When nhấn nhiều nút không có mục tiêu | Kể thao tác thay vì trigger | Nêu hành động nghiệp vụ chính |
| Then xử lý đúng | Không có oracle | Nêu outcome có thể quan sát |
| Scenario phụ thuộc scenario trước | Không độc lập | Khai báo precondition riêng |
| Scenario quá dài | Khó định vị failure | Tách theo hành vi |
| Background quá lớn | Ngữ cảnh ẩn | Chỉ giữ điều kiện chung thực sự |
| Outline quá nhiều cột | Khó review | Chia nhóm theo quy tắc |
| Then kiểm tra private method | Khóa implementation | Kiểm tra contract/hành vi |
| Expected lấy từ actual | Oracle không độc lập | Dựa trên test basis |
| GWT chỉ chứa chi tiết UI | Khó dùng lại ở API/component | Tập trung vào hành vi, để automation chọn cách thực thi |

## 14. Từ GWT tới automation và test execution

### 14.1. GWT là đặc tả, step definition là cách thực thi

Trong BDD framework, câu Given/When/Then được ánh xạ tới step definition hoặc binding code. Step definition thực hiện setup, hành động và assertion.

Ví dụ khái niệm:

~~~typescript
Given("phòng {string} có booking Confirmed từ {string} đến {string}",
  async (roomId, start, end) => {
    await fixtures.createConfirmedBooking({ roomId, start, end });
  }
);

When("Employee yêu cầu đặt {string} từ {string} đến {string}",
  async (roomId, start, end) => {
    response = await bookingApi.create({
      roomId, start, end, actor: employee
    });
  }
);

Then("yêu cầu bị từ chối với mã {string}",
  async (errorCode) => {
    expect(response.status).toBe(409);
    expect(response.body.code).toBe(errorCode);
  }
);
~~~

GWT mô tả ý nghĩa. Step definition là implementation có thể thay đổi mà không làm đổi hành vi nghiệp vụ nếu contract giữ nguyên.

### 14.2. Tránh step definition quá tổng quát

Một step như When user does action có thể nhận hàng chục tham số và chứa nhiều nhánh. Nó khó đọc và khó bảo trì.

Tạo step theo ý nghĩa nghiệp vụ ổn định, không tạo step cho mọi click nhỏ.

### 14.3. Tránh step definition trùng nghĩa

Hai step khác câu chữ nhưng thực hiện cùng hành động có thể làm suite khó thống nhất. Xây glossary và thư viện step có quy ước đặt tên.

### 14.4. Scenario không phải là script automation hoàn chỉnh

Scenario không cần chứa selector, endpoint URL, SQL hoặc wait implementation trừ khi đó là chi tiết cần thiết để hiểu test objective. Các chi tiết này nên ở code, fixture hoặc test configuration.

## 15. Review scenario trước khi đưa vào suite

### 15.1. Checklist review

- [ ] Scenario liên kết với requirement, rule hoặc risk có ID.
- [ ] Có một mục tiêu hành vi rõ.
- [ ] Given mô tả trạng thái ban đầu cần thiết.
- [ ] When mô tả trigger chính.
- [ ] Then mô tả outcome quan sát được.
- [ ] Expected có oracle độc lập.
- [ ] Dữ liệu có thể chuẩn bị và tái tạo.
- [ ] Không phụ thuộc thứ tự scenario khác.
- [ ] Không có chi tiết implementation không cần thiết.
- [ ] Negative behavior và side effect quan trọng được xét.
- [ ] Scenario có phạm vi và giới hạn rõ.
- [ ] Có thể thực thi manual hoặc ánh xạ sang automation phù hợp.

### 15.2. Review cùng người nghiệp vụ

Đọc scenario với Product Owner hoặc người hiểu nghiệp vụ:

- Có đúng thuật ngữ không?
- Có thiếu điều kiện hoặc ngoại lệ không?
- Expected có đúng policy không?
- Mốc biên đã rõ chưa?
- Kết quả có phản ánh nhu cầu người dùng không?
- Có outcome nào vô tình tạo ra giả định mới không?

Một scenario dễ đọc không tự động đúng nghiệp vụ. Review là cơ hội để phát hiện yêu cầu mơ hồ trước khi biến nó thành test.

### 15.3. Review cùng developer

Cùng developer xác định:

- Có thể quan sát outcome ở đâu?
- Dữ liệu setup có khả thi?
- Contract nào cần kiểm tra?
- Async behavior có timeout hoặc event condition nào?
- Có dependency nào nên stub/mock ở cấp test phù hợp?
- Test có phụ thuộc chi tiết implementation quá mức không?

Mục tiêu là làm scenario khả thi mà vẫn giữ trọng tâm hành vi.

## 16. Traceability và quản lý thay đổi scenario

### 16.1. Liên kết scenario với nguồn

Mỗi scenario quan trọng nên có liên kết tới:

- Requirement/acceptance criteria.
- Business rule.
- Risk ID.
- Test data/fixture.
- Automation test hoặc manual session.
- Result/evidence.
- Defect nếu có.

Ví dụ:

| Scenario ID | Test basis | Risk | Test data | Automation | Evidence |
| --- | --- | --- | --- | --- | --- |
| SC-BOOK-OVERLAP-01 | BR-BOOK-01 | R-BOOK-02 | ROOM-A overlapping | API test | Run R-101 |
| SC-CANCEL-BOUNDARY-01 | AC-CANCEL-04 | R-CANCEL-01 | 119/120/121 phút | API test | Run R-102 |
| SC-TENANT-ACCESS-01 | SEC-TENANT-03 | R-SEC-04 | Tenant A/B | API/security test | Run R-103 |

### 16.2. Khi requirement thay đổi

Nếu business rule đổi:

1. Xác định requirement version mới.
2. Tìm scenario liên kết.
3. Review Given, When, Then và Examples.
4. Cập nhật test basis và expected.
5. Đánh giá automation step definition có cần đổi không.
6. Chạy lại test phù hợp.
7. Ghi lịch sử thay đổi và kết quả.

Không âm thầm thay expected chỉ để scenario Pass trên build mới.

### 16.3. Scenario lỗi thời

Scenario có thể cần retire khi:

- Requirement bị loại bỏ.
- Hành vi được thay thế.
- Test basis không còn hiệu lực.
- Scenario trùng lặp.
- Test không còn cung cấp bằng chứng có giá trị.

Khi retire, ghi lý do và liên kết thay thế nếu có. Không xóa traceability lịch sử cần cho audit hoặc giải thích release cũ.

## 17. Bài thực hành: chuyển yêu cầu đặt phòng thành GWT

### 17.1. Tình huống

Yêu cầu giả định:

- Employee có quyền đặt phòng.
- Phòng không được có hai booking Confirmed chồng lấn.
- Khoảng thời gian dùng quy ước [start, end), nghĩa là booking chạm biên được phép.
- Owner được hủy booking khi còn ít nhất 120 phút trước giờ bắt đầu.
- Viewer không được tạo hoặc hủy booking.
- Khi booking bị từ chối, hệ thống không tạo record Confirmed mới.

**Nhiệm vụ:**

1. Viết scenario GWT cho booking hợp lệ.
2. Viết scenario GWT cho booking chồng lấn.
3. Viết scenario cho hai booking chạm biên.
4. Viết Scenario Outline cho 121, 120 và 119 phút trước giờ bắt đầu.
5. Viết scenario Viewer không có quyền tạo booking.
6. Viết scenario xác minh request bị từ chối không tạo record.
7. Tách scenario nào nên kiểm tra API, UI, database hoặc interaction.
8. Nêu test basis và oracle cho từng scenario.
9. Xác định một điều kiện chưa rõ cần hỏi Product Owner trước khi viết expected.

### 17.2. Gợi ý scenario

~~~gherkin
Scenario: Cho phép hai booking chạm biên
  Given ROOM-A có booking Confirmed từ 09:00 đến 10:00
  When Employee đặt ROOM-A từ 10:00 đến 11:00
  Then booking mới được xác nhận
  And cả hai booking vẫn có ID riêng
  And không có khoảng thời gian chồng lấn
~~~

~~~gherkin
Scenario Outline: Quyết định hủy theo thời gian còn lại
  Given booking bắt đầu lúc 10:00
  And hiện tại còn "<minutes>" phút
  And người yêu cầu là owner
  When owner gửi yêu cầu hủy
  Then kết quả hủy là "<result>"

  Examples:
    | minutes | result   |
    | 121     | Allowed  |
    | 120     | Allowed  |
    | 119     | Rejected |
~~~

### 17.3. Tiêu chí tự đánh giá

Bài làm tốt khi:

- Given mô tả precondition có liên quan.
- When chỉ rõ trigger.
- Then có outcome quan sát được.
- Expected dựa trên quy tắc đã cho.
- Boundary và negative behavior được bao phủ.
- Scenario không phụ thuộc lẫn nhau.
- Dữ liệu và điểm quan sát được xác định.
- Câu hỏi chưa rõ được ghi thay vì tự suy đoán.

## 18. Mẫu hồ sơ sử dụng trong dự án

### 18.1. Behavior scenario record

~~~text
Scenario ID:
Title:
Requirement / acceptance criteria:
Business rule / risk:
Given (initial context):
When (trigger):
Then (observable outcome):
Oracle / expected source:
Test data / fixture:
Observation points:
Automation / manual method:
Known limitations:
Owner / review date:
~~~

### 18.2. Scenario Outline record

~~~text
Outline ID:
Behavior / rule:
Shared Given:
Shared When:
Shared Then:
Parameters:
Examples:
Boundary values:
Expected for each row:
Data setup / cleanup:
Review status:
~~~

### 18.3. Scenario review checklist

~~~text
Is the behavior clear to a business reader?
Is Given limited to relevant initial conditions?
Does When express the main trigger?
Are Then outcomes observable and testable?
Is the oracle independent and approved?
Are important negative outcomes included?
Is the scenario independent from execution order?
Are data and environment reproducible?
Are UI/implementation details necessary?
Can the scenario be mapped to manual or automated execution?
Does it trace to requirement and risk?
~~~

## 19. Tổng kết: GWT biến yêu cầu thành tình huống có thể kiểm chứng

Given–When–Then giúp diễn đạt một hành vi bằng ba thành phần dễ thảo luận: trạng thái ban đầu, hành động kích hoạt và kết quả kỳ vọng. Cấu trúc này làm rõ điều kiện và outcome, hỗ trợ review yêu cầu, thiết kế test và trao đổi giữa nghiệp vụ với kỹ thuật.

Hãy giữ sáu nguyên tắc:

1. **Bắt đầu từ test basis:** không biến giả định thành expected.
2. **Given nêu bối cảnh cần thiết:** trạng thái, role, dữ liệu và điều kiện liên quan.
3. **When nêu trigger chính:** hành động hoặc sự kiện tạo ra hành vi.
4. **Then nêu outcome quan sát được:** response, state, event, invariant hoặc metric.
5. **Giữ scenario tập trung:** một mục tiêu chính, dữ liệu rõ và không phụ thuộc scenario khác.
6. **Duy trì traceability:** liên kết scenario với requirement, risk, test data, execution và evidence.

Một scenario GWT tốt không chỉ cho biết tester sẽ làm gì. Nó cho biết **trong điều kiện nào hành vi được kích hoạt, hệ thống phải phản hồi ra sao và bằng chứng nào đủ để kết luận**.
