# Exception có owner, thời hạn và bằng chứng

Trong thực tế, một endpoint hoặc hệ thống đôi khi chưa thể đáp ứng ngay một kiểm soát input/output đã được quy định. Ví dụ, một tích hợp cũ chưa hỗ trợ schema mới, một luồng tải tệp chưa thể chuyển sang vùng lưu trữ cách ly, hoặc một client quan trọng cần thêm thời gian để bỏ trường request không còn được phép. Nếu tổ chức cho phép tiếp tục hoạt động trong thời gian khắc phục, quyết định đó phải được quản lý như một **exception** có phạm vi, người chịu trách nhiệm, thời hạn và bằng chứng rõ ràng.

Exception là sự chấp thuận có giới hạn để tạm thời sai khác khỏi một yêu cầu kiểm soát đã xác định. Nó không biến cấu hình yếu thành cấu hình an toàn, không tự miễn trừ nghĩa vụ pháp lý/hợp đồng và không thay thế việc sửa nguyên nhân gốc. Mục đích của quy trình là làm cho rủi ro còn lại được nhìn thấy, được người có thẩm quyền chấp nhận trong một khoảng thời gian cụ thể, có biện pháp giảm thiểu và có kế hoạch kết thúc.

Một exception không có owner sẽ không có ai chịu trách nhiệm đưa nó về trạng thái tuân thủ. Không có ngày hết hạn, ngoại lệ tạm thời dễ trở thành vĩnh viễn. Không có bằng chứng, người phê duyệt và auditor không thể xác minh rằng phạm vi, kiểm soát bù và việc khắc phục đúng như đã cam kết. Vì vậy, ba thành phần **owner, thời hạn và bằng chứng** là điều kiện cốt lõi của hồ sơ exception.

## 1. Khi nào cần tạo exception?

Tạo exception khi một yêu cầu kiểm soát đã được phê duyệt không thể được đáp ứng trong phạm vi hoặc thời gian dự kiến, và tổ chức cần đưa ra quyết định có chủ đích về rủi ro còn lại. Ví dụ trong bảo mật input/output:

- Một endpoint legacy vẫn nhận trường `role` do client gửi trong khi kế hoạch loại bỏ mass assignment đang chờ một đợt phát hành.
- Một consumer chưa thể từ chối schema version cũ vì producer đối tác cần thời gian nâng cấp.
- Một tích hợp cần tạm chấp nhận một content type cũ trong khi client chuyển sang định dạng chuẩn.
- Một pipeline tải tệp chưa hoàn thành tích hợp quét malware đồng bộ; trong thời gian chuyển tiếp, file phải ở vùng cách ly và không được phục vụ cho người dùng.
- Một hệ thống cũ chưa thể thay việc ghép lệnh bằng API truyền argument tách biệt, nên cần cô lập tiến trình và hạn chế quyền trong thời gian khắc phục.
- Một luồng log tạm thời cần giữ một trường dữ liệu nhạy cảm đã được phê duyệt cho mục đích điều tra cụ thể, với thời hạn lưu và quyền truy cập giới hạn.

Không cần tạo exception cho mọi lỗi triển khai hoặc mọi request sai. Nếu một request không hợp lệ bị từ chối đúng chính sách, đó là hoạt động bình thường. Nếu một bug chưa được đánh giá hoặc một kiểm soát bị tắt ngoài quy trình, cần xử lý như sự cố hoặc vi phạm quy trình trước; không dùng exception hồi tố để hợp thức hóa hành động chưa được phê duyệt.

Exception chỉ phù hợp khi có lý do kinh doanh hoặc kỹ thuật cụ thể, có thể giới hạn phạm vi và có biện pháp giảm thiểu đủ để người có thẩm quyền đánh giá. Nếu rủi ro không thể chấp nhận hoặc không thể giảm xuống mức cho phép, phải dừng luồng, từ chối tích hợp hoặc chọn phương án khác. Một deadline dự án không tự nó chứng minh rủi ro có thể chấp nhận.

## 2. Hồ sơ exception phải có những trường nào?

Mỗi exception nên có một ID duy nhất và lưu tối thiểu các thông tin sau:

| Trường | Nội dung cần ghi |
|---|---|
| ID và trạng thái | Mã exception; Draft, Pending Approval, Approved, Rejected, Expired, Closed hoặc Revoked |
| Yêu cầu kiểm soát | Mã policy/control, phiên bản và điều khoản cụ thể đang được sai khác |
| Phạm vi | Module, endpoint, môi trường, tenant, loại dữ liệu, producer/consumer và phiên bản bị ảnh hưởng |
| Mô tả sai khác | Kiểm soát hiện tại, hành vi thực tế, hành vi cần đạt và phần chưa đáp ứng |
| Lý do | Nguyên nhân kỹ thuật/kinh doanh, phụ thuộc bên ngoài và vì sao chưa thể sửa ngay |
| Owner | Một cá nhân chịu trách nhiệm theo dõi, triển khai biện pháp giảm thiểu và đóng exception |
| Người yêu cầu và người phê duyệt | Người đề xuất, vai trò phê duyệt và bằng chứng chấp thuận |
| Đánh giá rủi ro | Tài sản, threat scenario, khả năng xảy ra, tác động và rủi ro còn lại |
| Kiểm soát bù | Biện pháp tạm thời, owner thực hiện, ngày hoàn thành và cách kiểm tra hiệu lực |
| Thời hạn | Ngày bắt đầu, ngày hết hạn, mốc review và điều kiện kết thúc sớm |
| Kế hoạch khắc phục | Công việc, người phụ trách, milestone, dependency và ngày dự kiến hoàn thành |
| Bằng chứng | Tài liệu, ticket, kết quả test, cấu hình, log/audit hoặc phê duyệt có thể kiểm chứng |
| Lịch sử | Thay đổi phạm vi, gia hạn, review, phê duyệt, thu hồi và đóng hồ sơ |

Hồ sơ cần đủ chi tiết để người không tham gia cuộc trao đổi ban đầu vẫn hiểu exception cho phép điều gì, trong môi trường nào, tới ngày nào và ai chịu trách nhiệm. Tránh ghi lý do chung như “đang chờ nâng cấp” mà không nêu thành phần phụ thuộc, mốc thực hiện và tác động nếu chậm.

## 3. Owner chịu trách nhiệm điều gì?

Owner phải là một cá nhân được chỉ định rõ, có đủ quyền điều phối công việc và hiểu hệ thống hoặc có thể huy động đúng nhóm kỹ thuật. Có thể ghi thêm team, manager và backup contact, nhưng tên nhóm không thay thế một người chịu trách nhiệm chính. Owner không nhất thiết là người phê duyệt; việc tách vai trò giúp tránh để người đề xuất tự chấp thuận rủi ro của chính mình.

Owner có trách nhiệm:

1. Xác nhận phạm vi chính xác của sai khác và các endpoint, dữ liệu, tenant, môi trường liên quan.
2. Duy trì đánh giá rủi ro và thông báo khi có thay đổi làm tăng tác động hoặc khả năng khai thác.
3. Triển khai kiểm soát bù đúng hạn và lưu bằng chứng cho thấy chúng đang hoạt động.
4. Theo dõi kế hoạch khắc phục, cập nhật tiến độ và xử lý dependency.
5. Yêu cầu review/gia hạn trước ngày hết hạn nếu thực sự cần thiết, kèm lý do và bằng chứng mới.
6. Đóng exception khi kiểm soát chuẩn đã được triển khai và xác minh, hoặc kích hoạt dừng/thu hồi khi không còn chấp nhận được.

Nếu owner rời tổ chức hoặc chuyển trách nhiệm, phải chỉ định owner mới và ghi nhận việc bàn giao. Không để exception ở trạng thái Approved nhưng không còn người theo dõi. Nếu chưa có người nhận trách nhiệm, exception cần được escalated và có thể phải tạm dừng hoạt động liên quan.

## 4. Đánh giá rủi ro và kiểm soát bù

Đánh giá rủi ro cần mô tả threat scenario cụ thể, không chỉ gắn nhãn “High” hoặc “Medium”. Với một endpoint vẫn nhận trường quyền từ client, ví dụ cần xác định attacker có thể gửi request bằng tài khoản nào, trường nào bị bind, tài nguyên/tenant nào có thể bị ảnh hưởng và có thể phát sinh tác dụng phụ gì. Với parser không giới hạn kích thước, cần mô tả khả năng cạn CPU/bộ nhớ, phạm vi dịch vụ và khả năng làm nghẽn hàng đợi.

Đánh giá nên xem xét:

- **Tài sản và dữ liệu:** dữ liệu cá nhân, bí mật, tài chính, tài khoản, file, log, tài nguyên tenant hoặc hệ thống downstream.
- **Đường tấn công:** endpoint công khai hay nội bộ, mức xác thực, nguồn producer, khả năng truy cập mạng và điều kiện khai thác.
- **Khả năng:** mức độ dễ khai thác, độ phổ biến của endpoint, số lượng caller và khả năng tự động hóa.
- **Tác động:** đọc/sửa dữ liệu, nâng quyền, injection, XSS, rò rỉ, từ chối dịch vụ, thực thi lệnh hoặc vi phạm nghĩa vụ.
- **Phạm vi ảnh hưởng:** môi trường, tenant, người dùng, hệ thống tích hợp và khả năng lan truyền qua event/API.
- **Rủi ro còn lại:** mức rủi ro sau khi áp dụng kiểm soát bù, cùng giả định và giới hạn của các biện pháp đó.

Kiểm soát bù phải giảm đúng threat scenario. Ví dụ:

| Sai khác | Kiểm soát bù có thể xem xét |
|---|---|
| Endpoint legacy chưa loại bỏ trường nhạy cảm | Chặn trường đó tại gateway hoặc binder, allowlist field theo route, kiểm tra quyền trong service, giám sát request bất thường |
| Chưa thể từ chối schema version cũ | Chỉ cho phép version cụ thể, giới hạn thời gian, validate bằng schema cũ đã kiểm soát, cô lập producer và theo dõi tỷ lệ message cũ |
| Chưa có quét file hoàn chỉnh | Lưu trong quarantine, không cho truy cập công khai, giới hạn loại/kích thước, quét thủ công hoặc bằng dịch vụ thay thế trước khi phát hành |
| Chưa thay được shell invocation legacy | Chạy bằng tài khoản ít quyền, không có shell trung gian nếu có thể, allowlist executable/argument, cô lập filesystem và network, ghi audit |
| Chưa thể loại bỏ trường nhạy cảm khỏi log | Che/mã hóa trường, giới hạn người truy cập, giảm thời gian lưu, tắt export bên ngoài và theo dõi truy cập log |

Không phải biện pháp bù nào cũng đủ. Ví dụ, chỉ giám sát log không ngăn được mass assignment; chỉ rate limit không giải quyết XSS; chỉ xác thực caller không làm cho parser nhận payload lớn trở nên an toàn. Nếu không có kiểm soát bù làm giảm rủi ro đáng kể, exception không nên được phê duyệt.

## 5. Phê duyệt phải độc lập và có thẩm quyền

Người phê duyệt phải có thẩm quyền chấp nhận loại rủi ro và phạm vi ảnh hưởng tương ứng. Owner hoặc người yêu cầu cung cấp dữ kiện và phương án; approver quyết định có chấp nhận rủi ro còn lại hay không. Với exception ảnh hưởng dữ liệu nhạy cảm, quyền quản trị, môi trường production hoặc nghĩa vụ hợp đồng, cần có vai trò security, privacy, compliance, legal hoặc business risk phù hợp theo chính sách tổ chức.

Quy trình phê duyệt nên xác nhận rõ:

- Sai khác và phạm vi đã được hiểu đúng.
- Đánh giá rủi ro có căn cứ, gồm tác động và rủi ro còn lại.
- Kiểm soát bù có người triển khai, thời hạn và cách xác minh.
- Owner và kế hoạch khắc phục đã được chỉ định.
- Ngày hết hạn và điều kiện dừng đã được đặt.
- Không có yêu cầu pháp lý, hợp đồng hoặc chính sách bắt buộc bị miễn trừ trái thẩm quyền.

Không dùng một checkbox “đã đồng ý” không có danh tính, thời điểm và nội dung được chấp thuận. Lưu phê duyệt có thể truy vết, bao gồm người phê duyệt, vai trò, thời gian, phiên bản hồ sơ và phạm vi đã chấp thuận. Nếu phạm vi hoặc rủi ro thay đổi đáng kể, cần phê duyệt lại; phê duyệt cũ không tự mở rộng sang endpoint, tenant hoặc loại dữ liệu mới.

## 6. Thời hạn, review và gia hạn

Exception phải có ngày bắt đầu và ngày hết hạn cụ thể. Thời hạn phản ánh thời gian cần thiết để khắc phục, không phải thời gian tối đa mà nhóm có thể trì hoãn. Chọn thời hạn ngắn nhất khả thi theo mức rủi ro và dependency; exception có rủi ro cao hoặc kiểm soát bù yếu cần review thường xuyên hơn.

Thiết lập lịch nhắc trước ngày hết hạn, ví dụ 30 ngày và 7 ngày, tùy chu kỳ thay đổi. Owner phải trình bày trạng thái khắc phục, bằng chứng kiểm soát bù còn hiệu lực và lý do nếu chưa thể đóng. Gia hạn là một quyết định mới, không phải thao tác tự động. Mỗi lần gia hạn cần:

- Nêu lý do chưa hoàn thành và nguyên nhân trễ so với kế hoạch trước.
- Cập nhật đánh giá rủi ro, phạm vi, dependency và kiểm soát bù.
- Đính kèm bằng chứng mới cho thấy biện pháp giảm thiểu vẫn hoạt động.
- Có ngày hết hạn mới, milestone cụ thể và phê duyệt lại đúng thẩm quyền.
- Ghi số lần gia hạn để phát hiện ngoại lệ kéo dài bất thường.

Không gia hạn vô hạn theo chu kỳ mà không có quyết định cấp cao hơn. Nếu exception đã hết hạn mà kiểm soát chưa được khôi phục, hệ thống phải chuyển sang trạng thái quá hạn và kích hoạt quy trình escalation hoặc biện pháp dừng đã định trước. Không âm thầm tiếp tục hoạt động như thể phê duyệt còn hiệu lực.

Review sớm hơn lịch khi có sự kiện làm thay đổi rủi ro: phát hiện lỗ hổng mới, thay đổi endpoint/schema, thêm producer, mở rộng tenant, thay đổi dữ liệu xử lý, chuyển môi trường, thay đổi pháp luật/hợp đồng, sự cố bảo mật hoặc kiểm soát bù thất bại.

## 7. Bằng chứng phải kiểm chứng được

Bằng chứng là tài liệu hoặc dữ liệu đủ để người review xác nhận exception đúng phạm vi, kiểm soát bù đang hoạt động và kế hoạch khắc phục có tiến triển. Mỗi bằng chứng cần có nguồn, thời điểm, người tạo hoặc hệ thống tạo, phiên bản liên quan và liên kết tới exception. Không chỉ ghi “đã kiểm tra” hoặc “đã cấu hình” mà không có artifact hoặc kết quả có thể xem lại.

Ví dụ bằng chứng phù hợp:

- Pull request, ticket và commit thể hiện kế hoạch loại bỏ trường request không được phép.
- OpenAPI/JSON Schema đã phê duyệt, phiên bản validator và kết quả contract test.
- Cấu hình gateway/middleware đã triển khai, kèm môi trường, thời điểm và xác nhận route đang áp dụng.
- Kết quả kiểm thử chứng minh trường nhạy cảm bị từ chối hoặc file được giữ trong quarantine.
- Dashboard/alert hoặc truy vấn log đã che dữ liệu nhạy cảm, chứng minh có giám sát trong thời gian exception.
- Biên bản review rủi ro, quyết định phê duyệt, xác nhận của control owner và lịch sử gia hạn.
- Kết quả triển khai chuẩn cuối cùng, regression test và xác nhận đã tắt kiểm soát bù tạm thời khi đóng.

Ảnh chụp màn hình đơn lẻ có thể hữu ích nhưng thường không đủ nếu không có ngữ cảnh, thời gian và nguồn. Ưu tiên artifact có thể truy vết như commit, pipeline run, policy version, test report hoặc audit event. Bằng chứng cần được lưu ở nơi có quyền truy cập, tính toàn vẹn và thời hạn lưu phù hợp. Không đính kèm raw request, token, password, file nhạy cảm hoặc dữ liệu cá nhân không cần thiết vào hồ sơ exception.

## 8. Vòng đời exception và các trạng thái

Một quy trình đơn giản có thể dùng các trạng thái sau:

```mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> PendingApproval
    PendingApproval --> Approved
    PendingApproval --> Rejected
    Approved --> UnderReview
    UnderReview --> Approved: tiếp tục trong hạn
    UnderReview --> Closed: kiểm soát chuẩn đã xác minh
    Approved --> Expired: hết hạn
    Approved --> Revoked: rủi ro tăng hoặc kiểm soát bù lỗi
    Expired --> PendingApproval: xin gia hạn có phê duyệt
    Expired --> Revoked: không được tiếp tục
    Rejected --> [*]
    Closed --> [*]
    Revoked --> [*]
```

Các trạng thái cần có ý nghĩa vận hành:

- **Draft:** đang thu thập thông tin; chưa được phép triển khai sai khác.
- **Pending Approval:** đã có owner, phạm vi, đánh giá và bằng chứng ban đầu; đang chờ người có thẩm quyền.
- **Approved:** được phép hoạt động trong đúng phạm vi và thời hạn ghi nhận, với điều kiện kiểm soát bù.
- **Under Review:** đang kiểm tra định kỳ hoặc đánh giá sự kiện mới; trạng thái có thể giữ hiệu lực trong thời gian review nếu chưa hết hạn và không có điều kiện dừng.
- **Rejected:** không được chấp nhận; phải sửa hoặc dừng luồng liên quan.
- **Expired:** đã qua ngày hết hạn; không còn quyền tiếp tục dựa trên phê duyệt cũ.
- **Revoked:** bị thu hồi trước hạn vì rủi ro, phạm vi hoặc kiểm soát bù thay đổi.
- **Closed:** kiểm soát chuẩn đã được triển khai, xác minh và exception không còn cần thiết.

Trạng thái phải được quản lý trong một register có thể tìm kiếm và báo cáo. Không xóa hồ sơ đã đóng; giữ lịch sử để audit, phân tích xu hướng và tránh lặp lại cùng một ngoại lệ. Có thể lưu ngày đóng, người xác minh, bằng chứng cuối cùng và liên kết tới thay đổi đã khắc phục.

## 9. Ví dụ hồ sơ exception cho endpoint legacy

Giả sử endpoint `PATCH /accounts/{id}` của một dịch vụ cũ vẫn bind một trường `role` từ request. Nhóm đã xác định đây là rủi ro mass assignment nhưng cần một khoảng chuyển tiếp để nâng cấp client và phát hành DTO mới. Hồ sơ có thể được ghi như sau:

```yaml
exceptionId: EXC-IO-2026-014
control: API-INPUT-ALLOWLIST-01
title: Tạm thời duy trì endpoint cập nhật tài khoản legacy
status: PendingApproval
scope:
  service: account-api
  endpoint: PATCH /accounts/{id}
  environment: production
  tenants: [tenant-group-a]
  fields: [role]
deviation:
  expected: Client chỉ cập nhật displayName và email qua endpoint hồ sơ.
  actual: Legacy binder vẫn nhận role; service cần thêm kiểm soát chuyển tiếp.
risk:
  scenario: Caller có quyền cập nhật hồ sơ cố thay đổi role qua request.
  impact: Nâng quyền tài khoản nếu kiểm tra service không chặn.
  residual: Được giảm bởi gateway deny rule và kiểm tra role tại service.
owner:
  name: Nguyen Example
  team: Account Platform
  remediationTicket: SEC-4821
validity:
  start: 2026-12-15
  expires: 2027-01-31
  reviewOn: 2027-01-07
compensatingControls:
  - deny role field at gateway
  - enforce role immutability in profile service
  - alert on rejected role update attempts
evidence:
  - gateway-policy-version: account-api-policy-18
  - test-report: SEC-4821-contract-test-42
  - approval-record: pending
```

Đây là ví dụ cấu trúc, không phải hồ sơ đã được phê duyệt. Trước khi chuyển sang `Approved`, nhóm cần đính kèm kết quả triển khai kiểm soát bù, đánh giá rủi ro đầy đủ, phê duyệt đúng thẩm quyền và xác nhận ngày hết hạn. Nếu gateway deny rule không áp dụng cho mọi đường truy cập hoặc service vẫn có đường ghi role khác, rủi ro còn lại phải được đánh giá lại.

Khi DTO mới được triển khai, test xác nhận trường `role` không thể được cập nhật qua endpoint hồ sơ và telemetry cho thấy client cũ đã chuyển đổi, owner có thể đề nghị đóng exception. Người xác minh cần xem bằng chứng cuối cùng, xác nhận đường đi legacy đã bị loại bỏ hoặc bị khóa, rồi mới chuyển trạng thái `Closed`.

## 10. Theo dõi register và chỉ số quản trị

Exception register nên hỗ trợ lọc theo owner, control, hệ thống, mức rủi ro, trạng thái và ngày hết hạn. Nhóm quản trị có thể theo dõi:

- Số exception đang Approved, Pending Approval, Expired và Revoked.
- Số exception quá hạn hoặc không có owner hợp lệ.
- Số lần gia hạn trung bình và các exception được gia hạn nhiều lần.
- Tuổi của exception, thời gian từ lúc tạo tới lúc đóng và tỷ lệ đóng đúng hạn.
- Exception theo control family, endpoint, dữ liệu và môi trường.
- Tỷ lệ kiểm soát bù có bằng chứng cập nhật và tỷ lệ hoàn thành milestone.

Chỉ số không nên trở thành mục tiêu khiến nhóm đóng hồ sơ trên giấy. Ví dụ, giảm số exception bằng cách đổi trạng thái sang Closed mà không xác minh kiểm soát chuẩn sẽ làm mất độ tin cậy của governance. Cần kiểm tra mẫu hồ sơ, bằng chứng và trạng thái thực tế của endpoint để bảo đảm dữ liệu register phản ánh hệ thống.

Tự động hóa có thể nhắc owner trước hạn, escalates hồ sơ quá hạn, chặn pipeline hoặc deployment khi exception bắt buộc đã hết hạn, và tạo báo cáo định kỳ. Tự động hóa chỉ có hiệu lực khi dữ liệu owner, thời hạn, trạng thái và phạm vi được duy trì chính xác. Không cho phép một pipeline tự gia hạn hoặc tự phê duyệt exception chỉ vì ticket remediation còn mở.

## 11. Khi nào phải thu hồi hoặc dừng ngay?

Exception phải được xem xét thu hồi trước hạn nếu giả định ban đầu không còn đúng hoặc kiểm soát bù thất bại. Ví dụ: phát hiện lỗ hổng có thể khai thác rộng hơn dự kiến, endpoint được mở ra Internet, dữ liệu nhạy cảm mới đi qua luồng, một tenant mới được thêm, gateway policy bị gỡ, cảnh báo không hoạt động hoặc owner không còn khả năng thực hiện cam kết.

Quy trình cần nêu trước hành động khi hết hạn hoặc thu hồi: chặn endpoint, tắt tính năng, chuyển file về quarantine, từ chối schema cũ, giới hạn tenant, quay lại phiên bản an toàn hoặc yêu cầu phê duyệt khẩn cấp theo quy trình sự cố. Không để người vận hành tự quyết định tiếp tục vô thời hạn vì sợ ảnh hưởng dịch vụ. Nếu dừng ngay gây tác động đáng kể, escalation phải diễn ra theo cơ chế khẩn cấp đã định nghĩa, vẫn ghi lại người ra quyết định và thời điểm.

Exception không phải cơ chế xử lý sự cố. Nếu đã xảy ra truy cập trái phép, rò rỉ, injection hoặc thực thi lệnh, cần kích hoạt incident response và bảo toàn bằng chứng. Hồ sơ exception có thể là dữ kiện đầu vào cho điều tra nhưng không thay thế quy trình báo cáo và ứng phó sự cố.

## Checklist trước khi phê duyệt và đóng exception

- [ ] Có ID, control bị sai khác và mô tả cụ thể hành vi thực tế so với yêu cầu.
- [ ] Phạm vi endpoint, môi trường, tenant, dữ liệu và caller được giới hạn rõ.
- [ ] Có một owner cá nhân, team hỗ trợ và người phê duyệt đúng thẩm quyền.
- [ ] Threat scenario, tác động và rủi ro còn lại được đánh giá bằng căn cứ.
- [ ] Kiểm soát bù giảm đúng rủi ro, có người thực hiện và có cách kiểm tra.
- [ ] Có ngày bắt đầu, ngày hết hạn, lịch review và điều kiện thu hồi.
- [ ] Có ticket/milestone khắc phục với owner và ngày dự kiến hoàn thành.
- [ ] Bằng chứng có nguồn, thời điểm, phiên bản và liên kết có thể truy vết.
- [ ] Gia hạn được đánh giá và phê duyệt lại; không tự động kéo dài.
- [ ] Khi đóng, kiểm soát chuẩn đã triển khai và có test/bằng chứng xác minh.
- [ ] Khi hết hạn, quá hạn hoặc kiểm soát bù thất bại, có hành động escalation/dừng rõ ràng.
- [ ] Hồ sơ, lịch sử phê duyệt và bằng chứng được lưu theo chính sách audit và retention.

Exception có owner, thời hạn và bằng chứng biến một sai khác tạm thời thành quyết định rủi ro có thể kiểm soát. Owner giữ trách nhiệm thực hiện và đóng hồ sơ; thời hạn ngăn ngoại lệ kéo dài vô hạn; bằng chứng giúp xác minh kiểm soát bù, quyết định phê duyệt và việc khắc phục. Khi thiếu một trong ba yếu tố này, tổ chức không thể chứng minh rằng ngoại lệ đang được quản lý đúng cách.
