# Lưu người phụ trách, mục đích và điều kiện áp dụng của test

Một test chỉ hữu ích lâu dài khi nhóm hiểu ai chịu trách nhiệm duy trì nó, test được tạo ra để xác minh điều gì và trong điều kiện nào test cần được chạy. Nếu thiếu những thông tin này, test có thể bị bỏ quên khi người viết rời nhóm, bị chạy sai môi trường, bị bỏ qua mà không có lý do hoặc tiếp tục tồn tại dù hành vi sản phẩm đã thay đổi.

Trong quá trình tổ chức và vận hành kiểm thử, mỗi test case hoặc nhóm test cần lưu ba thuộc tính có liên hệ với nhau: **người phụ trách (owner), mục đích (purpose) và điều kiện áp dụng (applicability conditions)**. Owner chịu trách nhiệm về tính đúng đắn và khả năng bảo trì; purpose giải thích giá trị kiểm tra; điều kiện áp dụng xác định khi nào, ở đâu và với dữ liệu hoặc cấu hình nào test có ý nghĩa. Ba thuộc tính này giúp nhóm chọn test, phân tích kết quả, quản lý thay đổi và truy vết trong CI/CD.

## 1. Vì sao cần lưu ba thuộc tính này?

Test suite thường tồn tại lâu hơn một sprint và có thể được nhiều người hoặc pipeline sử dụng. Người viết test ban đầu có thể chuyển nhóm, kiến trúc có thể thay đổi, feature flag được bật ở một số môi trường hoặc một test chỉ áp dụng cho một loại tài khoản. Nếu những ngữ cảnh này chỉ nằm trong trí nhớ hoặc trao đổi miệng, người vận hành khó biết nên chạy test, sửa test hay xử lý khi test thất bại.

Ba thuộc tính trả lời ba câu hỏi vận hành:

| Thuộc tính | Câu hỏi | Giá trị mang lại |
| --- | --- | --- |
| Người phụ trách | Ai hoặc nhóm nào chịu trách nhiệm khi test cần sửa, thất bại hoặc lỗi thời? | Có đầu mối rõ ràng để bảo trì và xử lý defect của test |
| Mục đích | Test đang bảo vệ yêu cầu, quy tắc hoặc rủi ro nào? | Giúp hiểu ý nghĩa test, đánh giá độ bao phủ và quyết định có thể sửa hoặc loại bỏ hay không |
| Điều kiện áp dụng | Khi nào, trong môi trường và cấu hình nào test cần được chạy? | Giúp chọn đúng phạm vi chạy, chuẩn bị dữ liệu và giải thích test bị bỏ qua hoặc bị chặn |

Các thuộc tính này bổ sung cho test steps, dữ liệu đầu vào, kết quả mong đợi và mức ưu tiên. Chúng không thay thế nội dung test case. Một test có thể có bước thực hiện rất rõ nhưng vẫn khó bảo trì nếu không ai sở hữu hoặc không biết nó áp dụng cho phiên bản nào.

## 2. Xác định người phụ trách (owner)

Owner là cá nhân hoặc nhóm chịu trách nhiệm giữ cho test luôn phù hợp với yêu cầu, component và cách vận hành hiện tại. Owner không nhất thiết là người trực tiếp chạy test trong mỗi pipeline và cũng không nhất thiết là tác giả ban đầu.

Trách nhiệm của owner thường gồm:

- Hiểu hành vi hoặc rủi ro mà test đang bảo vệ.
- Rà soát thay đổi yêu cầu, API, schema, dữ liệu và cấu hình có ảnh hưởng tới test.
- Điều tra khi test thất bại để phân biệt defect sản phẩm, defect test, lỗi môi trường và flaky test.
- Sửa test, fixture hoặc điều kiện chạy khi có thay đổi phù hợp.
- Đánh giá test có còn cần thiết, có bị trùng lặp hoặc có thể loại bỏ an toàn không.
- Phối hợp với nhóm phụ thuộc khi test kiểm tra luồng xuyên nhiều thành phần.
- Giữ metadata và tài liệu của test chính xác, bao gồm cả thông tin chuyển giao ownership.

### Chọn cá nhân hay nhóm làm owner

Với test gắn chặt với một component, nhóm sở hữu component thường là owner phù hợp. Với test bảo vệ quy tắc nghiệp vụ xuyên nhiều component, nhóm sản phẩm hoặc nhóm capability có thể làm owner điều phối, còn các nhóm component chịu trách nhiệm với phần giao diện của mình.

| Loại test | Owner phù hợp | Ví dụ trách nhiệm |
| --- | --- | --- |
| Unit test của module | Nhóm sở hữu module | Cập nhật test khi logic nội bộ thay đổi |
| Component/API test | Nhóm sở hữu service hoặc API | Duy trì fixture, assertion và hợp đồng API |
| Contract test | Nhóm cung cấp contract; phối hợp với nhóm tiêu thụ | Xác minh schema và khả năng tương thích |
| Integration test nhiều service | Nhóm tích hợp hoặc nhóm điều phối capability | Quản lý môi trường và phối hợp các dependency |
| End-to-end test của hành trình | Nhóm sản phẩm hoặc nhóm QA chịu trách nhiệm hành trình | Giữ kịch bản phản ánh quy trình người dùng quan trọng |

Ưu tiên dùng tên nhóm hoặc alias ổn định làm owner trong metadata. Nếu lưu tên cá nhân, cần có cơ chế chuyển giao khi người đó đổi vai trò hoặc rời dự án. Có thể lưu thêm `maintainer` hoặc `contact` nếu quy trình cần đầu mối kỹ thuật cụ thể, nhưng không nên biến danh sách người tham gia thành một trường owner không rõ trách nhiệm.

### Phân biệt owner, author và reviewer

Ba vai trò này không đồng nghĩa:

- **Author** là người tạo test hoặc thay đổi test gần nhất.
- **Reviewer** là người xem xét một thay đổi cụ thể trước khi tích hợp.
- **Owner** là người hoặc nhóm chịu trách nhiệm lâu dài với test.

Thông tin author/reviewer thường thuộc lịch sử phiên bản hoặc pull request. Owner nên được lưu trong catalog hoặc metadata của test để có thể tìm thấy ngay cả khi lịch sử thay đổi không còn thuận tiện tra cứu.

## 3. Viết mục đích (purpose) đủ rõ để giải thích lý do tồn tại

Purpose mô tả điều test cần chứng minh và vì sao điều đó quan trọng. Một mục đích tốt nêu hành vi, quy tắc hoặc rủi ro cần xác minh, đồng thời chỉ rõ phạm vi mà test bao phủ.

Ví dụ mục đích chưa đủ rõ:

> Kiểm tra thanh toán.

Ví dụ mục đích rõ hơn:

> Xác minh Payment service chỉ ghi nhận một giao dịch và chỉ cập nhật đơn hàng một lần khi nhận lại callback thành công có cùng event ID, nhằm bảo vệ tính idempotent của xử lý thanh toán.

Mục đích nên gắn với một hoặc nhiều nguồn có thể truy vết:

- ID yêu cầu hoặc tiêu chí chấp nhận.
- Quy tắc nghiệp vụ hoặc invariant của domain.
- Rủi ro đã được xác định trong phân tích sản phẩm.
- Contract hoặc hành vi công khai của component.
- Defect đã từng xảy ra và cần có regression test.
- Thuộc tính chất lượng như bảo mật, hiệu năng, khả năng phục hồi hoặc tương thích.

Một test có thể bảo vệ nhiều điều kiện liên quan, nhưng nếu purpose chứa quá nhiều mục tiêu độc lập thì khi test thất bại sẽ khó biết điều gì bị vi phạm. Nên tách test khi các mục tiêu có thể thay đổi, được ưu tiên hoặc được đánh giá độc lập. Ngược lại, không cần tách test chỉ vì có nhiều assertion nếu tất cả cùng chứng minh một quy tắc thống nhất.

### Phân biệt mục đích với bước thực hiện và kết quả mong đợi

| Thành phần test case | Nội dung cần trả lời | Ví dụ |
| --- | --- | --- |
| Purpose | Vì sao cần test và điều gì cần được bảo vệ? | Bảo vệ xử lý callback thanh toán không tạo giao dịch trùng |
| Preconditions | Cần có trạng thái nào trước khi chạy? | Đơn hàng đang chờ thanh toán, chưa có giao dịch thành công |
| Steps | Cần thực hiện thao tác nào? | Gửi cùng callback thành công hai lần với một event ID |
| Expected result | Điều gì phải quan sát được? | Chỉ có một giao dịch, đơn hàng ở trạng thái `PAID` |
| Evidence | Lưu thông tin nào để chứng minh? | Response, payment record, order state và correlation ID |

Purpose không nên chỉ lặp lại tên test hoặc chép toàn bộ steps. Nó cần giúp một người chưa biết lịch sử test hiểu tại sao test tồn tại và tác động của việc bỏ test.

## 4. Xác định điều kiện áp dụng (applicability conditions)

Điều kiện áp dụng mô tả phạm vi mà test có ý nghĩa hoặc cần được thực thi. Điều kiện có thể phụ thuộc vào môi trường, nền tảng, phiên bản, cấu hình, feature flag, vai trò người dùng, dữ liệu, trạng thái hệ thống hoặc dependency bên ngoài.

Một số nhóm điều kiện thường gặp:

| Nhóm điều kiện | Ví dụ | Cách biểu diễn |
| --- | --- | --- |
| Môi trường | Chỉ chạy trong staging có payment sandbox | `environments: [staging]` |
| Nền tảng/runtime | Chỉ áp dụng cho phiên bản Android hoặc trình duyệt nhất định | `platforms`, `browser_versions` |
| Phiên bản sản phẩm | API v2 trở lên có endpoint cần kiểm tra | `min_app_version`, `api_version` |
| Feature flag | Chỉ chạy khi luồng checkout mới được bật | `required_flags` |
| Vai trò/quyền | Test thao tác quản trị cần tài khoản admin | `required_roles` |
| Dữ liệu và trạng thái | Cần đơn hàng `PENDING` và tồn kho dương | `data_profile`, `preconditions` |
| Dependency | Cần database, message broker hoặc gateway sandbox | `dependencies` |
| Khu vực hoặc tenant | Chỉ áp dụng cho tenant/khu vực có bật chức năng | `tenants`, `regions` |
| Thời gian hoặc lịch | Chỉ kiểm tra cửa sổ xử lý batch hoặc ngày nghiệp vụ cụ thể | `schedule`, `time_window` |

Điều kiện cần đủ cụ thể để người hoặc công cụ có thể đánh giá. “Chạy khi cần” hay “chạy trên môi trường phù hợp” không giúp lựa chọn test. Nên nêu rõ môi trường, flag, profile dữ liệu hoặc dependency nào phải tồn tại.

### Phân biệt điều kiện áp dụng với tiền điều kiện

Hai khái niệm liên quan nhưng có mục đích khác nhau:

- **Applicability** trả lời test có thuộc phạm vi cần chạy trong bối cảnh hiện tại hay không. Ví dụ test luồng thanh toán bằng ví điện tử chỉ áp dụng khi phương thức ví được bật cho tenant đang kiểm thử.
- **Precondition** mô tả trạng thái cần chuẩn bị để thực hiện một lần chạy cụ thể. Ví dụ tài khoản đã đăng nhập, giỏ hàng có một sản phẩm và đơn hàng đang ở trạng thái `PENDING`.

Applicability giúp chọn test. Preconditions giúp chuẩn bị test sau khi test đã được chọn. Nếu trộn hai khái niệm, pipeline có thể bỏ qua test do dữ liệu chưa được tạo, trong khi đúng ra phải chuẩn bị dữ liệu đó.

### Xử lý điều kiện không thỏa mãn

Khi một điều kiện không được đáp ứng, cần phân biệt:

- **Not applicable:** test thực sự nằm ngoài phạm vi của môi trường hoặc sản phẩm hiện tại theo quy tắc đã khai báo.
- **Blocked:** test thuộc phạm vi cần chạy nhưng thiếu môi trường, quyền, dữ liệu hoặc dependency.
- **Skipped by policy:** test bị loại khỏi lần chạy theo một quyết định có chủ đích, ví dụ suite nightly không chạy test hiệu năng dài.
- **Configuration error:** metadata hoặc cấu hình mâu thuẫn, không đủ thông tin để quyết định.

Không nên đánh dấu `PASS` khi test bị bỏ qua. Báo cáo cần lưu lý do, điều kiện đã đánh giá và chính sách tạo ra trạng thái đó. Nếu điều kiện quan trọng không xác định được, ưu tiên báo lỗi cấu hình hoặc `BLOCKED` thay vì tự suy đoán test không áp dụng.

## 5. Thiết kế metadata cho owner, purpose và applicability

Metadata cần nhất quán, có thể đọc bằng máy và dễ bảo trì. Có thể lưu cùng test case, trong file manifest riêng hoặc trong test management system. Dù chọn nơi nào, cần có một nguồn dữ liệu chính để tránh metadata trong code, catalog và dashboard mâu thuẫn nhau.

Một cấu trúc minh họa:

```yaml
id: PAY-CALLBACK-DUPLICATE-001
title: Reject duplicate successful payment callback
owner: payments-team
purpose: >-
  Verify that processing the same successful callback twice records one
  payment and transitions the order only once.
references:
  requirements:
    - PAY-REQ-014
  risks:
    - PAY-RISK-003
applicability:
  environments:
    - integration
    - staging
  required_flags:
    - payment-callback-v2
  required_roles:
    - service-account
  dependencies:
    - payment-test-database
    - callback-simulator
  data_profile: pending-order
preconditions:
  - order.status == PENDING
  - order.successful_payment_count == 0
expected:
  - successful_payment_count == 1
  - order.status == PAID
```

Đây là ví dụ thiết kế, không phải schema bắt buộc của mọi framework. Tên field và kiểu dữ liệu cần được chuẩn hóa theo hệ thống quản lý test đang dùng. Một số trường như `required_flags`, `regions` hoặc `min_app_version` chỉ cần xuất hiện khi sản phẩm thực sự có điều kiện tương ứng.

### Quy tắc chất lượng metadata

- `id` phải duy nhất và ổn định qua các lần đổi tên file.
- `owner` phải trỏ tới nhóm hoặc alias có thể liên hệ được; tránh dùng người đã rời dự án.
- `purpose` phải nêu hành vi hoặc rủi ro được bảo vệ, không chỉ ghi tên tính năng.
- `references` phải dẫn tới nguồn có thật và còn hiệu lực.
- `applicability` phải mô tả điều kiện có thể đánh giá, không dùng câu chữ mơ hồ.
- Các giá trị như môi trường, level, priority, role và flag cần theo danh mục chuẩn.
- Nếu điều kiện không giới hạn, có thể ghi rõ `all_supported` hoặc dùng mặc định đã được tài liệu hóa; không để người đọc đoán ý nghĩa của field bị bỏ trống.

Không nên đưa bí mật, token, mật khẩu hoặc dữ liệu cá nhân vào metadata. Chỉ lưu tên tham chiếu tới secret hoặc fixture được quản lý trong hệ thống phù hợp.

## 6. Xác định ownership cho test ở nhiều phạm vi

Ownership cần phản ánh nơi có thể sửa nguyên nhân và nơi có trách nhiệm giữ mục tiêu kiểm thử. Với test component, owner thường là nhóm phát triển component. Với test hành trình xuyên service, một nhóm điều phối cần nhận trách nhiệm đầu cuối, trong khi các nhóm component hỗ trợ điều tra phần của họ.

| Phạm vi test | Owner chính | Nhóm phối hợp |
| --- | --- | --- |
| Unit của domain module | Nhóm sở hữu module | Nhóm nghiệp vụ khi quy tắc thay đổi |
| Component/API của service | Nhóm sở hữu service | Nhóm tiêu thụ API hoặc nền tảng |
| Contract giữa provider và consumer | Nhóm cung cấp contract hoặc nhóm contract được chỉ định | Nhóm consumer |
| Integration nhiều service | Nhóm sở hữu luồng tích hợp | Các component team và nhóm môi trường |
| End-to-end của capability | Nhóm sản phẩm/QA sở hữu hành trình | Các nhóm component liên quan |
| Test dùng chung như auth hoặc schema | Nhóm sở hữu shared component | Các capability tiêu thụ |

Với test xuyên nhiều nhóm, nên có một owner chính duy nhất và khai báo các nhóm phụ thuộc. Tránh ghi một danh sách dài các team vào cùng một trường owner vì không rõ ai phải hành động khi test hỏng. Có thể bổ sung `support_teams` hoặc `stakeholders` nếu hệ thống cần thông tin phối hợp.

Owner cần có quyền truy cập vào nơi lưu test, báo cáo và artifact; đồng thời có quy trình tiếp nhận khi test thất bại. Nếu một nhóm giải thể hoặc đổi tên, cần chuyển ownership và cập nhật alias trong catalog. Một owner không còn tồn tại khiến test trở thành tài sản không có người bảo trì.

## 7. Dùng applicability để lựa chọn test trong CI/CD

Khi pipeline tạo một lần chạy, nó có thể đánh giá applicability dựa trên context của lần chạy, ví dụ:

- Môi trường đích và phiên bản ứng dụng.
- Các feature flag đang bật.
- Nền tảng, trình duyệt hoặc runtime.
- Tenant, region hoặc loại tài khoản.
- Thành phần thay đổi và dependency bị ảnh hưởng.
- Loại pipeline: pull request, nightly, regression hoặc release.

Một bộ chọn test có thể áp dụng logic khái quát:

```text
select test when:
  environment is in applicability.environments
  AND required_flags are enabled
  AND required_dependencies are available
  AND changed_components affect test scope
```

Điều kiện `changed_components` là quy tắc chọn theo tác động thay đổi; nó có thể được kết hợp với applicability nhưng không nên ghi đè phạm vi test bắt buộc theo chính sách release. Ví dụ test smoke quan trọng có thể luôn chạy trong release pipeline dù file trực tiếp của component không thay đổi.

Pipeline cần lưu context được dùng để chọn test và danh sách test thực tế đã chọn. Nhờ đó, nhóm có thể giải thích vì sao một test được chạy hoặc bị bỏ qua. Nếu một test đáng lẽ áp dụng nhưng dependency không sẵn sàng, kết quả nên là `BLOCKED` hoặc lỗi môi trường; không được đổi thành `NOT APPLICABLE` chỉ để pipeline xanh.

### Ví dụ đánh giá applicability

Giả sử test `PAY-CALLBACK-DUPLICATE-001` yêu cầu môi trường integration, flag `payment-callback-v2`, database test và callback simulator.

| Context của lần chạy | Đánh giá | Trạng thái phù hợp |
| --- | --- | --- |
| Integration, flag bật, đủ database và simulator | Đủ điều kiện | Chạy test |
| Production-like environment không bật phương thức callback v2 theo phạm vi test đã khai báo | Ngoài phạm vi đã xác định | `NOT APPLICABLE` nếu chính sách cho phép |
| Integration, flag bật nhưng database test không sẵn sàng | Test vẫn thuộc phạm vi nhưng thiếu dependency | `BLOCKED` |
| Metadata yêu cầu flag không tồn tại trong catalog cấu hình | Không thể đánh giá điều kiện | `CONFIGURATION ERROR` |

## 8. Quản lý thay đổi đối với owner, purpose và applicability

Ba thuộc tính này cần được rà soát khi có thay đổi ở sản phẩm, kiến trúc, đội ngũ hoặc môi trường. Không nên chỉ cập nhật khi test thất bại vì khi đó metadata sai có thể đã làm pipeline chọn sai phạm vi từ trước.

Những sự kiện cần kích hoạt rà soát:

- Yêu cầu hoặc tiêu chí chấp nhận được sửa, loại bỏ hoặc thay thế.
- Component được tách, gộp, đổi API hoặc chuyển quyền sở hữu.
- Feature flag được đổi tên, bật mặc định hoặc ngừng hỗ trợ.
- Môi trường, nền tảng, trình duyệt hoặc phiên bản runtime thay đổi.
- Một dependency được thay thế hoặc không còn được dùng.
- Test được chuyển từ manual sang automated hoặc ngược lại.
- Team owner đổi tên, hợp nhất hoặc không còn phụ trách hệ thống.
- Test bị quarantine, flaky kéo dài hoặc không còn được chạy.

Một thay đổi metadata nên đi qua review giống thay đổi test code. Reviewer cần kiểm tra purpose có còn đúng, applicability có quá hẹp hoặc quá rộng, owner có thực sự nhận trách nhiệm và các bộ lọc CI có thay đổi ngoài dự kiến không.

Nếu test được đánh dấu deprecated, lưu lý do, người phê duyệt, thời điểm ngừng sử dụng và test thay thế nếu có. Không xóa ngay metadata lịch sử nếu nó cần cho việc đọc các báo cáo cũ.

## 9. Theo dõi test thiếu owner, purpose hoặc điều kiện rõ ràng

Định kỳ quét catalog để tìm test thiếu một trong ba thuộc tính. Có thể áp dụng các quy tắc kiểm tra tự động:

- Owner phải tồn tại trong danh sách team hoặc alias đang hoạt động.
- Purpose không được để trống và phải có nội dung mô tả hành vi hoặc rủi ro.
- Applicability phải có mặc định rõ hoặc khai báo điều kiện có thể đánh giá.
- Mọi dependency phải được nhận diện và có hướng dẫn chuẩn bị.
- Reference tới requirement hoặc defect không được trỏ tới ID không tồn tại.
- Test deprecated hoặc quarantined phải có lý do và ngày xem xét lại.

Một dashboard có thể tổng hợp các chỉ số:

| Chỉ số | Ý nghĩa vận hành |
| --- | --- |
| Tỷ lệ test có owner hợp lệ | Đo mức độ có người chịu trách nhiệm bảo trì |
| Tỷ lệ test có purpose truy vết được | Cho biết test có lý do tồn tại và nguồn yêu cầu/rủi ro |
| Tỷ lệ test có applicability rõ | Hỗ trợ lựa chọn test và giải thích trạng thái skip/block |
| Số owner không còn hoạt động | Phát hiện tài sản test chưa được chuyển giao |
| Số test không được chạy trong thời gian dài | Gợi ý điều tra test lỗi thời hoặc pipeline bỏ sót |
| Số test bị quarantine quá hạn | Phát hiện nợ kỹ thuật trong test suite |

Các tỷ lệ cần tính trên phạm vi test phù hợp và nêu rõ mẫu số. Một test dùng chung không nhất thiết phải có applicability giống test end-to-end; mục tiêu là điều kiện đủ rõ cho mục đích của từng test.

## 10. Ví dụ hoàn chỉnh: test callback thanh toán lặp

Giả sử yêu cầu quy định mỗi callback thành công chỉ được ghi nhận một lần. Nhóm tạo test với các thông tin sau:

| Thuộc tính | Giá trị |
| --- | --- |
| Test ID | `PAY-CALLBACK-DUPLICATE-001` |
| Owner | `payments-team` |
| Purpose | Xác minh callback thành công lặp cùng event ID không tạo giao dịch thứ hai và không cập nhật đơn hàng nhiều lần |
| Requirement | `PAY-REQ-014` |
| Risk | `PAY-RISK-003` — ghi nhận thanh toán trùng |
| Applicability | Môi trường integration hoặc staging có callback v2 và payment sandbox |
| Dependencies | Payment test database, callback simulator, Order service test endpoint |
| Preconditions | Đơn hàng `PENDING`, chưa có giao dịch thành công |
| Expected result | Một payment record, đơn hàng `PAID`, không phát sinh lần trừ tồn kho thứ hai |

Khi pipeline chạy trong integration và đủ dependency, test được thực thi. Nếu chạy ở môi trường không hỗ trợ callback v2 và policy đã loại môi trường đó khỏi phạm vi, test có thể được ghi `NOT APPLICABLE` kèm lý do. Nếu môi trường integration được chọn nhưng database không sẵn sàng, test phải được ghi `BLOCKED`. Khi test thất bại do có hai payment record, `payments-team` nhận thông báo và điều tra theo test ID, correlation ID và artifact.

Khi callback v2 được thay thế bằng phiên bản mới, owner rà soát purpose và applicability. Nếu quy tắc idempotency vẫn tồn tại nhưng giao diện callback thay đổi, cập nhật steps, dependencies và flag. Nếu quy tắc bị loại bỏ hoặc được chuyển sang component khác, owner đánh giá test thay thế và cập nhật catalog có kiểm soát.

## 11. Những lỗi thường gặp và cách phòng tránh

| Lỗi | Hệ quả | Cách phòng tránh |
| --- | --- | --- |
| Owner là người viết test nhưng không còn làm ở dự án | Không ai nhận xử lý khi test hỏng | Dùng team alias làm owner và có quy trình chuyển giao |
| Ghi owner là nhiều nhóm cùng lúc | Trách nhiệm bị phân tán | Chỉ định một owner chính, liệt kê nhóm hỗ trợ riêng |
| Purpose chỉ ghi tên tính năng | Không biết test đang bảo vệ quy tắc nào | Nêu hành vi, rủi ro và nguồn yêu cầu |
| Purpose chép lại toàn bộ steps | Khó hiểu giá trị kiểm tra | Tách mục đích, tiền điều kiện, steps và expected result |
| Applicability ghi chung chung | Pipeline chọn sai hoặc người chạy tự suy đoán | Khai báo môi trường, flag, phiên bản và dependency cụ thể |
| Dùng applicability thay cho precondition | Test bị bỏ qua khi dữ liệu chưa được chuẩn bị | Dùng applicability để chọn test, precondition để chuẩn bị test |
| Thiếu lý do khi skip | Báo cáo không giải thích được phạm vi | Lưu điều kiện được đánh giá và lý do skip/not applicable |
| Metadata không được cập nhật khi feature flag đổi | Test có thể không bao giờ được chạy hoặc chạy sai môi trường | Rà soát metadata cùng thay đổi cấu hình và release |

## 12. Checklist khi tạo hoặc bảo trì test

Trước khi đưa test vào suite hoặc thay đổi metadata, hãy xác nhận:

- [ ] Test có ID ổn định và tên mô tả hành vi.
- [ ] Có một owner chính đang hoạt động và hiểu trách nhiệm bảo trì.
- [ ] Purpose giải thích quy tắc, yêu cầu hoặc rủi ro cần bảo vệ.
- [ ] Có liên kết tới requirement, acceptance criteria, risk hoặc defect khi phù hợp.
- [ ] Applicability nêu rõ môi trường, phiên bản, flag, role, data profile và dependency cần thiết.
- [ ] Preconditions được tách khỏi điều kiện chọn test.
- [ ] Trạng thái skip, blocked và not applicable có ý nghĩa riêng và có lý do lưu lại.
- [ ] Pipeline lưu context và danh sách test thực tế đã chọn.
- [ ] Owner được thông báo khi test thất bại hoặc metadata không còn hợp lệ.
- [ ] Metadata được rà soát khi yêu cầu, component, môi trường hoặc ownership thay đổi.

Khi owner, purpose và applicability được lưu rõ ràng, test suite trở thành tài sản có thể quản lý thay vì tập hợp script khó hiểu. Nhóm biết ai cần hành động, test đang bảo vệ điều gì và khi nào cần chạy. Điều đó giúp chuẩn bị môi trường đúng, lựa chọn phạm vi CI/CD chính xác, giải thích kết quả bị bỏ qua và duy trì khả năng tái lập, truy vết qua nhiều phiên bản sản phẩm.
