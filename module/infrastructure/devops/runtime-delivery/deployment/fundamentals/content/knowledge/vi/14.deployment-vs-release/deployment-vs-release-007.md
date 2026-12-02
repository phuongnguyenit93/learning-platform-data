# Phân quyền, ghi nhận và kiểm thử thay đổi cờ

Feature flag (cờ tính năng) cho phép thay đổi hành vi ứng dụng bằng cấu hình trong khi không cần triển khai lại mã nguồn cho mỗi lần bật hoặc tắt tính năng. Cơ chế này giúp tách thời điểm đưa code vào môi trường khỏi thời điểm cung cấp tính năng cho người dùng. Tuy nhiên, một thay đổi cờ có thể ảnh hưởng ngay đến luồng nghiệp vụ, dữ liệu, chi phí hoặc quyền truy cập. Vì vậy, thay đổi cờ cần có người chịu trách nhiệm, quyền hạn phù hợp, dấu vết kiểm toán và kiểm thử trước/sau khi áp dụng.

Trong module **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, quản trị feature flag là một phần của việc tách deployment khỏi release. Mã mới có thể đã được triển khai nhưng vẫn ở trạng thái tắt; khi cờ được bật cho một nhóm người dùng, tính năng mới mới thực sự được phát hành đến nhóm đó. Đội vận hành cần kiểm soát ai có thể thay đổi trạng thái, thay đổi ở môi trường nào, điều kiện rollout ra sao và cách phản ứng khi chỉ số bất thường.

## 1. Phân biệt deployment, release và feature flag

Ba khái niệm có liên quan nhưng mô tả các hành động khác nhau:

- **Deployment:** đưa artifact hoặc phiên bản ứng dụng đến môi trường thực thi.
- **Release:** quyết định cung cấp một chức năng hoặc thay đổi cho người dùng hay nhóm người dùng.
- **Feature flag:** một điều kiện cấu hình để bật, tắt hoặc chọn hành vi của ứng dụng tại thời điểm chạy.

Ví dụ, phiên bản mới của orders API đã được triển khai lên production nhưng cờ checkout-v2 vẫn tắt. Ứng dụng tiếp tục phục vụ luồng checkout cũ. Sau khi kiểm thử và được phê duyệt, nhóm phát hành bật cờ cho nhân viên nội bộ, sau đó cho 5% người dùng, rồi mở rộng dần.

~~~mermaid
flowchart TD
    A["Build artifact có code mới"] --> B["Deploy lên production"]
    B --> C["Feature flag vẫn OFF"]
    C --> D["Kiểm tra kỹ thuật và vận hành"]
    D --> E["Phê duyệt release"]
    E --> F["Bật flag cho nhóm nhỏ"]
    F --> G["Theo dõi chỉ số và phản hồi"]
    G --> H{"Điều kiện đạt?"}
    H -- "Có" --> I["Mở rộng đối tượng"]
    H -- "Không" --> J["Tắt flag / dừng rollout"]
~~~

Tách deployment và release giúp giảm phạm vi thay đổi tại một thời điểm. Tuy nhiên, flag không tự làm cho tính năng an toàn. Code mới vẫn có thể gây lỗi khi khởi tạo, truy cập dữ liệu hoặc thực thi tác vụ nền dù cờ đang tắt. Cần kiểm thử cả trạng thái flag OFF và ON.

## 2. Các loại feature flag và mức độ rủi ro

Không phải mọi cờ đều có cùng mục đích hoặc vòng đời. Phân loại giúp xác định quyền, thời gian tồn tại và cách kiểm thử phù hợp.

| Loại cờ | Mục đích | Ví dụ | Cách quản trị |
| --- | --- | --- | --- |
| Release flag | Phát hành tính năng theo từng giai đoạn | checkout-v2 | Có owner, rollout plan và ngày dọn cờ |
| Experiment flag | Chạy thử nghiệm hoặc A/B test | new-search-ranking | Ghi rõ giả thuyết, nhóm đối chứng và thời gian thử |
| Operational flag | Điều chỉnh hành vi vận hành hoặc giảm tải | disable-recommendations | Có runbook, người trực và điều kiện bật/tắt khẩn cấp |
| Permission flag | Kiểm soát khả năng hiển thị hoặc sử dụng tính năng theo quyền nghiệp vụ | bulk-export-enabled | Kết hợp với authorization phía server; không dùng cờ thay cho kiểm tra quyền |
| Kill switch | Tắt nhanh một chức năng có thể gây sự cố | payment-provider-fallback | Quyền khẩn cấp rõ ràng, có audit và diễn tập |

Một flag có thể thuộc nhiều nhóm, nhưng nên xác định mục đích chính và rủi ro lớn nhất. Cờ điều khiển thanh toán, xuất dữ liệu hoặc migration thường có tác động cao hơn cờ thay đổi giao diện nhỏ.

### Cờ không phải là cơ chế phân quyền bảo mật

Một feature flag có thể quyết định có hiển thị nút hoặc cung cấp một luồng chức năng hay không. Nó không thay thế xác thực danh tính và authorization trên server.

Ví dụ, ẩn nút xuất dữ liệu trên giao diện không ngăn người dùng gọi trực tiếp API xuất dữ liệu. Backend vẫn phải kiểm tra danh tính, vai trò, phạm vi dữ liệu và quyền của từng yêu cầu. Nếu dùng permission flag để bật chức năng cho một nhóm, kiểm tra quyền truy cập tài nguyên vẫn phải được thực hiện độc lập.

## 3. Mô hình quyền thay đổi cờ

Quyền thay đổi feature flag nên được cấp theo nhiệm vụ, môi trường và mức độ ảnh hưởng. Một người có quyền sửa code không mặc nhiên cần quyền bật flag trên production.

Các vai trò thường gặp:

- **Flag owner:** chịu trách nhiệm về mục đích, hành vi, nhóm người dùng, tiêu chí rollout và ngày hết hạn của flag.
- **Developer:** tạo flag và kiểm thử trong môi trường phát triển; có thể đề xuất thay đổi trạng thái.
- **Release operator:** thực hiện rollout đã được phê duyệt và theo dõi kết quả.
- **Approver:** xem xét rủi ro và phê duyệt thay đổi production theo quy trình.
- **On-call operator:** có thể dùng quyền khẩn cấp đã giới hạn để tắt flag khi có sự cố.
- **Auditor:** đọc lịch sử thay đổi và bằng chứng phê duyệt, không cần quyền sửa trạng thái.

Một ma trận quyền minh họa:

| Vai trò | Development | Staging | Production | Audit |
| --- | --- | --- | --- | --- |
| Developer | Tạo và sửa flag | Đề xuất hoặc thử nghiệm | Không mặc định có quyền bật | Đọc thay đổi liên quan |
| Flag owner | Quản lý metadata và điều kiện | Đề xuất rollout | Yêu cầu phê duyệt hoặc quyền giới hạn theo chính sách | Xem lịch sử flag của mình |
| Release operator | Thực hiện | Thực hiện rollout thử | Thay đổi sau phê duyệt | Ghi nhận kết quả |
| Approver | Không cần quyền sửa | Phê duyệt khi cần | Phê duyệt thay đổi rủi ro | Đọc đầy đủ bằng chứng |
| On-call operator | Theo chính sách | Theo chính sách | Tắt kill switch hoặc rollback khẩn cấp | Ghi lại lý do và incident |
| Auditor | Đọc | Đọc | Đọc | Đọc, xuất báo cáo theo quyền |

Ma trận thực tế phụ thuộc quy mô tổ chức. Nhóm nhỏ có thể kiêm nhiệm vai trò, nhưng các thay đổi rủi ro cao nên có review độc lập hoặc cơ chế hậu kiểm. Quyền khẩn cấp cần được giới hạn vào hành động cần thiết, có thời hạn và được ghi nhận.

### Least privilege và phạm vi quyền

Khi cấp quyền, nên giới hạn theo:

- **Flag:** chỉ những cờ mà người dùng hoặc service account chịu trách nhiệm.
- **Environment:** development, staging hoặc production.
- **Action:** tạo, sửa metadata, thay đổi targeting, bật/tắt, xóa hoặc xem audit.
- **Project/service:** chỉ dự án hoặc dịch vụ liên quan.
- **Time:** quyền tạm thời cho release window hoặc incident.

Không nên dùng một tài khoản quản trị chung cho mọi pipeline và mọi môi trường. Dùng danh tính riêng, credential ngắn hạn và audit giúp xác định ai hoặc quy trình nào đã thay đổi cờ.

## 4. Quy trình thay đổi cờ có kiểm soát

Một thay đổi cờ nên đi qua các bước tương tự thay đổi cấu hình production:

1. **Đề xuất:** nêu flag, trạng thái hiện tại, trạng thái mong muốn, môi trường và đối tượng chịu ảnh hưởng.
2. **Giải thích mục đích:** ghi lý do nghiệp vụ hoặc vận hành, release/ticket liên quan và kết quả mong đợi.
3. **Đánh giá rủi ro:** xác định ảnh hưởng đến dữ liệu, bảo mật, hiệu năng, chi phí và dependency.
4. **Xác định targeting:** chọn nhóm người dùng, tenant, region hoặc tỷ lệ phần trăm; mô tả cách chọn nhóm ổn định.
5. **Kiểm thử:** xác minh trạng thái ON/OFF, các nhóm mục tiêu và nhóm không được chọn.
6. **Review và phê duyệt:** áp dụng mức phê duyệt tương ứng với môi trường và rủi ro.
7. **Thực hiện:** cập nhật flag bằng danh tính được cấp quyền.
8. **Theo dõi:** so sánh metric và hành vi trước/sau thay đổi.
9. **Quyết định:** tiếp tục mở rộng, giữ nguyên, tắt cờ hoặc thực hiện khôi phục.
10. **Đóng thay đổi:** lưu kết quả, cập nhật trạng thái release và lên lịch dọn cờ khi không còn cần thiết.

~~~mermaid
flowchart TD
    A["Đề xuất thay đổi flag"] --> B["Đánh giá rủi ro và targeting"]
    B --> C["Kiểm thử ON/OFF và nhóm người dùng"]
    C --> D{"Review đạt?"}
    D -- "Không" --> E["Sửa đề xuất hoặc từ chối"]
    D -- "Có" --> F["Phê duyệt theo môi trường"]
    F --> G["Operator cập nhật flag"]
    G --> H["Audit event được ghi"]
    H --> I["Theo dõi metric và nghiệp vụ"]
    I --> J{"Kết quả đạt?"}
    J -- "Có" --> K["Mở rộng hoặc hoàn tất release"]
    J -- "Không" --> L["Tắt flag / dừng rollout"]
    K --> M["Review vòng đời và cleanup"]
    L --> M
~~~

Không phải mọi thay đổi đều cần cùng một quy trình nặng. Bật cờ giao diện nội bộ có thể dùng quy trình đơn giản; bật chức năng thanh toán, thay đổi thuật toán tính giá hoặc mở quyền xuất dữ liệu production cần review kỹ hơn.

## 5. Ghi nhận audit cho mỗi lần thay đổi

Audit trail phải giúp trả lời: ai đã thay đổi gì, ở đâu, khi nào, vì lý do gì, thay đổi được phê duyệt bởi ai và kết quả ra sao.

Một audit event nên có các trường:

| Trường | Nội dung |
| --- | --- |
| Event ID | Định danh duy nhất của sự kiện |
| Timestamp | Thời điểm thay đổi, kèm múi giờ |
| Actor | User, service account hoặc pipeline identity |
| Action | Tạo, bật, tắt, sửa targeting, thay đổi rule hoặc xóa flag |
| Flag key | Định danh ổn định của flag |
| Environment | Môi trường chịu tác động |
| Before/after | Trạng thái hoặc rule trước và sau thay đổi |
| Targeting | Nhóm, tỷ lệ, tenant hoặc điều kiện được áp dụng |
| Reason | Lý do, ticket, release hoặc incident liên quan |
| Approval | Người phê duyệt hoặc approval ID |
| Result | Thành công/thất bại và mã lỗi không nhạy cảm |
| Correlation | Request ID, pipeline run hoặc change ID |

Ví dụ audit record:

~~~json
{
  "eventId": "flag-change-5821",
  "timestamp": "2026-12-02T09:30:00Z",
  "actor": "release-pipeline-prod",
  "action": "update_targeting",
  "flagKey": "checkout-v2",
  "environment": "production",
  "before": {
    "enabled": true,
    "percentage": 5
  },
  "after": {
    "enabled": true,
    "percentage": 10
  },
  "reason": "Expand canary after verification",
  "approvalId": "change-5821",
  "result": "success",
  "pipelineRun": "release-9032"
}
~~~

Record trên chỉ minh họa metadata. Không ghi token, password, cookie, dữ liệu cá nhân hoặc nội dung request chứa thông tin nhạy cảm vào audit event.

### Bảo vệ tính toàn vẹn của audit

Audit log nên được lưu ở nơi mà người thực hiện thay đổi không thể tùy tiện sửa hoặc xóa dấu vết của chính mình. Có thể dùng quyền ghi append-only, lưu trữ tập trung, retention policy, đồng bộ thời gian và cảnh báo khi log ngừng được gửi.

Nếu hệ thống flag provider có audit log tích hợp, cần xác định thời gian lưu, khả năng export, quyền đọc và cách liên kết với ticket/approval của tổ chức. Không nên chỉ dựa vào lịch sử hiển thị trên giao diện nếu dữ liệu đó có thể bị xóa hoặc hết hạn.

## 6. Targeting và phân phối theo nhóm

Feature flag có thể được áp dụng cho tất cả người dùng hoặc một nhóm xác định:

- Theo user ID hoặc account ID.
- Theo tenant hoặc tổ chức.
- Theo region hoặc cell.
- Theo nhóm nội bộ/beta.
- Theo phần trăm lưu lượng.
- Theo thuộc tính hoặc segment được định nghĩa.

Targeting cần có thứ tự ưu tiên rõ ràng. Ví dụ, một rule cho nhóm nhân viên nội bộ có thể được đánh giá trước rule phần trăm toàn hệ thống. Nếu nhiều rule cùng khớp mà thứ tự không được định nghĩa, kết quả có thể khó dự đoán.

### Phân nhóm ổn định

Với rollout theo phần trăm, hệ thống thường dùng hashing trên một định danh ổn định để chọn nhóm. Cùng một người dùng nên tiếp tục nhận cùng kết quả trong một khoảng thời gian, tránh việc họ liên tục chuyển giữa phiên bản cũ và mới ở mỗi request.

Nên chọn khóa phù hợp với mục tiêu:

- User ID nếu muốn trải nghiệm nhất quán theo người dùng.
- Tenant ID nếu tính năng được phát hành theo tổ chức.
- Account ID nếu dữ liệu hoặc billing được quản lý theo tài khoản.

Không nên dùng địa chỉ IP làm định danh duy nhất nếu người dùng thường thay đổi mạng hoặc nhiều người dùng chia sẻ một IP. Không đưa dữ liệu cá nhân trực tiếp vào audit log; ưu tiên ID nội bộ hoặc mã tham chiếu được kiểm soát.

### Kiểm tra nhóm ngoài mục tiêu

Kiểm thử không chỉ xác nhận người được chọn thấy tính năng mới. Cần xác minh người không thuộc nhóm mục tiêu vẫn nhận hành vi cũ, đặc biệt khi targeting dựa trên tenant, region, role hoặc thuộc tính có thể thiếu.

Nếu thuộc tính targeting không có hoặc không hợp lệ, cần quy định hành vi mặc định an toàn. Ví dụ, nếu không xác định được tenant, không nên tự động mở tính năng rủi ro cao.

## 7. Thiết kế trạng thái mặc định và hành vi khi lỗi

Mỗi flag cần có trạng thái mặc định rõ ràng. Khi flag provider không truy cập được, cache hết hạn hoặc ứng dụng chưa tải được rule, ứng dụng cần có fallback phù hợp.

Ví dụ:

- Release flag mới: mặc định OFF nếu chưa có quyết định phát hành.
- Kill switch: fallback phải giữ được hành vi an toàn đã xác định; với chức năng có nguy cơ gây mất dữ liệu hoặc chi phí, có thể cần tắt tính năng.
- Operational flag: chọn fallback dựa trên tác động khi không đọc được cấu hình.
- Permission flag: không được coi lỗi đánh giá flag là cấp quyền; authorization phía server vẫn phải từ chối nếu không xác minh được quyền.

Không có một giá trị fallback đúng cho mọi flag. Owner cần mô tả rõ điều gì xảy ra khi flag service không sẵn sàng, rule không hợp lệ hoặc cache quá cũ.

### Snapshot và tính nhất quán

Nếu một request đọc flag nhiều lần trong quá trình xử lý, rule có thể thay đổi giữa các lần đọc. Với luồng nghiệp vụ quan trọng, nên đánh giá flag một lần ở ranh giới request hoặc transaction rồi dùng cùng quyết định trong suốt luồng đó.

Với thay đổi ảnh hưởng nhiều service, cần hiểu cơ chế propagation và độ trễ đồng bộ của flag provider. Một số instance có thể nhận rule mới sớm hơn instance khác. Nếu yêu cầu nhất quán cao, cần có version/config revision và cơ chế xác minh trạng thái đã lan truyền.

## 8. Kiểm thử thay đổi cờ

Kiểm thử feature flag cần bao phủ cả hai trạng thái và cách trạng thái được chọn. Chỉ kiểm thử đường code mới khi flag ON là chưa đủ.

### Kiểm thử trạng thái cơ bản

Với mỗi flag, kiểm tra ít nhất:

1. Flag OFF: ứng dụng giữ hành vi hiện tại và không vô tình thực thi code mới.
2. Flag ON: hành vi mới hoạt động theo hợp đồng đã định.
3. Flag không tồn tại: ứng dụng dùng fallback đã thiết kế.
4. Flag service lỗi hoặc timeout: ứng dụng xử lý theo chính sách fail-safe/fail-closed đã xác định.
5. Targeting không khớp: người dùng ngoài nhóm không nhận tính năng.
6. Targeting khớp: người dùng trong nhóm nhận đúng tính năng.
7. Giá trị hoặc rule sai schema: ứng dụng từ chối hoặc fallback an toàn.

### Kiểm thử chuyển trạng thái

Một số lỗi chỉ xuất hiện khi flag thay đổi trong lúc ứng dụng đang chạy:

- OFF chuyển ON khi có request đang xử lý.
- ON chuyển OFF trong lúc có phiên hoặc job kéo dài.
- Tỷ lệ rollout tăng từ 5% lên 10%.
- Alias hoặc segment thay đổi.
- Flag provider mất kết nối rồi phục hồi.
- Instance khởi động mới trong lúc rule đang được cập nhật.

Với thao tác có side effect, cần bảo đảm chuyển trạng thái không tạo giao dịch lặp, mất cập nhật hoặc chạy đồng thời hai luồng không tương thích.

## 9. Kiểm thử tổ hợp flag

Một ứng dụng có nhiều flag có thể tạo ra rất nhiều tổ hợp trạng thái. Với n flag độc lập, số tổ hợp ON/OFF tối đa là:

\[
2^n
\]

Ví dụ:

| Số flag | Số tổ hợp ON/OFF |
| ---: | ---: |
| 2 | 4 |
| 3 | 8 |
| 5 | 32 |
| 8 | 256 |
| 10 | 1.024 |

Không phải mọi tổ hợp đều cần kiểm thử đầy đủ. Cần xác định những flag tương tác với nhau hoặc thay đổi cùng một luồng dữ liệu, sau đó ưu tiên:

- Các tổ hợp có rủi ro cao.
- Các tổ hợp được dùng trong production targeting.
- Trạng thái mặc định và trạng thái fallback.
- Pairwise testing để mỗi cặp giá trị của các flag quan trọng được bao phủ.
- Các tổ hợp không hợp lệ phải bị chặn hoặc xử lý rõ ràng.

Nếu hai flag điều khiển hai cách ghi dữ liệu khác nhau, cần kiểm tra trường hợp cả hai cùng ON hoặc một flag ON trong khi flag còn lại OFF. Tránh giả định các cờ độc lập nếu chúng cùng tác động một schema, API hoặc quy trình nghiệp vụ.

### Ma trận kiểm thử ví dụ

Giả sử có hai flag: checkout-v2 và new-tax-engine.

| checkout-v2 | new-tax-engine | Kiểm tra chính |
| --- | --- | --- |
| OFF | OFF | Luồng checkout hiện tại và cách tính thuế cũ |
| ON | OFF | Checkout mới tương thích với kết quả thuế cũ |
| OFF | ON | Checkout cũ tương thích với tax engine mới |
| ON | ON | Hai thay đổi phối hợp đúng, dữ liệu và tổng tiền nhất quán |

Nếu tổ hợp ON/ON chưa được hỗ trợ, cần có rule ngăn bật đồng thời và test xác nhận rule đó hoạt động.

## 10. Kiểm thử theo tầng

Một chiến lược kiểm thử tốt kết hợp nhiều tầng:

| Tầng | Nội dung | Mục tiêu |
| --- | --- | --- |
| Unit test | Logic đánh giá flag và hai nhánh hành vi | Xác nhận điều kiện và fallback |
| Integration test | Flag provider, cache, database và dependency | Xác nhận tương tác thực tế |
| Contract test | API hoặc event giữa phiên bản cũ/mới | Xác nhận tương thích khi cùng tồn tại |
| End-to-end test | Luồng người dùng qua hệ thống | Xác nhận trải nghiệm và kết quả nghiệp vụ |
| Security test | Targeting, quyền và endpoint phía server | Đảm bảo flag không bypass authorization |
| Operational test | Kill switch, mất kết nối flag service, propagation | Xác nhận khả năng ứng phó sự cố |

Test nên đặt tên theo hành vi và flag state, không chỉ theo tên cờ. Ví dụ, “người dùng không thuộc nhóm canary tiếp tục tạo đơn hàng theo luồng hiện tại” mô tả kết quả rõ hơn một test chung chung như “checkout-v2 false”.

## 11. Rollout thay đổi cờ theo giai đoạn

Một thay đổi cờ có thể được phát hành dần:

1. **Internal:** bật cho nhân viên hoặc tài khoản kiểm thử.
2. **Small cohort:** bật cho nhóm người dùng nhỏ hoặc một tenant thử nghiệm.
3. **Canary percentage:** tăng tỷ lệ nhỏ, ví dụ 1% hoặc 5%, nếu cách chọn nhóm phù hợp.
4. **Progressive expansion:** tăng dần theo các mốc đã định và kiểm tra metric sau mỗi mốc.
5. **General availability:** bật cho toàn bộ đối tượng được phép.
6. **Cleanup:** xóa nhánh code cũ và flag khi không còn cần rollback qua cờ.

Ở mỗi giai đoạn, cần xác định thời gian quan sát và tiêu chí quyết định. Không nên tăng tỷ lệ chỉ vì không thấy lỗi trong vài request đầu tiên.

### Guardrail và điều kiện dừng

Các chỉ số cần theo dõi tùy tính năng:

- Error rate và tỷ lệ request thất bại.
- Latency p95/p99.
- Tỷ lệ giao dịch thành công.
- Số lượng giao dịch trùng, sai tổng tiền hoặc dữ liệu không nhất quán.
- CPU, memory, connection pool và queue backlog.
- Tỷ lệ retry, timeout và lỗi dependency.
- Chi phí hoặc mức tiêu thụ tài nguyên tăng bất thường.
- Khiếu nại hoặc phản hồi người dùng.

Điều kiện dừng phải được xác định trước khi rollout. Ví dụ, nếu tỷ lệ lỗi thanh toán tăng vượt ngưỡng trong cửa sổ quan sát, dừng tăng phần trăm và tắt flag theo runbook. Cần phân biệt lỗi nền vốn đã tồn tại với lỗi tăng thêm do release.

## 12. Kill switch và xử lý sự cố

Kill switch là một flag cho phép tắt nhanh chức năng có thể gây tác động lớn. Nó hữu ích khi:

- Một dependency bên ngoài gặp sự cố.
- Một tính năng làm tăng lỗi hoặc độ trễ.
- Tác vụ nền gây quá tải hoặc tạo backlog.
- Một luồng mới gây sai lệch dữ liệu.
- Một tích hợp có nguy cơ phát sinh chi phí hoặc giao dịch ngoài dự kiến.

Kill switch cần:

- Có owner và người trực biết vị trí, ý nghĩa của cờ.
- Có quyền khẩn cấp được giới hạn và audit.
- Có fallback an toàn đã được kiểm thử.
- Không phụ thuộc vào chính thành phần đang gặp sự cố nếu có thể tránh.
- Có runbook mô tả cách xác minh sau khi tắt.

Tắt flag không phải lúc nào cũng đảo ngược được side effect đã xảy ra. Nếu code mới đã ghi dữ liệu theo schema khác, phát message hoặc thực hiện giao dịch, cần xử lý dữ liệu và dependency riêng. Kill switch ngăn các hành động mới tiếp tục xảy ra; nó không tự hoàn tác các hành động trước đó.

## 13. Vòng đời và dọn dẹp flag

Flag tồn tại quá lâu làm tăng độ phức tạp của code và số trạng thái cần kiểm thử. Mỗi flag nên có metadata:

- Key ổn định và mô tả mục đích.
- Owner hoặc team chịu trách nhiệm.
- Loại flag và mức rủi ro.
- Ngày tạo, ngày review và ngày hết hạn dự kiến.
- Môi trường và nhóm người dùng áp dụng.
- Trạng thái mặc định và fallback khi provider lỗi.
- Release/ticket liên quan.
- Điều kiện xóa hoặc chuyển thành cấu hình cố định.

Khi tính năng đã được phát hành hoàn toàn và không còn cần rollback qua flag, nhóm nên:

1. Xác nhận không còn targeting hoặc experiment cần giữ.
2. Chọn hành vi mặc định cuối cùng.
3. Xóa nhánh code không còn dùng và các test chỉ phục vụ flag cũ.
4. Xóa flag khỏi provider sau khi code đã được phát hành an toàn.
5. Giữ audit history theo chính sách lưu trữ.
6. Cập nhật inventory và đóng ticket.

Không xóa flag trước khi code không còn tham chiếu đến nó. Nếu xóa cấu hình trước, ứng dụng có thể dùng fallback không mong muốn hoặc tạo trạng thái không nhất quán giữa các instance.

## 14. Ví dụ: phát hành checkout-v2

Nhóm phát triển đã deploy code checkout-v2 lên production. Cờ được tạo với trạng thái OFF mặc định và có owner là nhóm Checkout. Mục tiêu là chuyển dần luồng thanh toán sang phiên bản mới mà vẫn có thể quay lại luồng cũ.

Quy trình:

1. Developer kiểm thử cả OFF và ON trong development.
2. QA kiểm thử các tổ hợp với cờ tax-engine và xác minh tổng tiền, thuế, phí không sai lệch.
3. Flag owner ghi rollout plan, tiêu chí dừng và thời hạn cleanup.
4. Approver xem xét thay đổi production; release operator được cấp quyền thay đổi riêng flag checkout-v2.
5. Bật cho nhân viên nội bộ và một tenant thử nghiệm.
6. Theo dõi tỷ lệ thanh toán thành công, p95, lỗi gateway và số giao dịch trùng.
7. Mở rộng lên 5%, sau đó 20% nếu guardrail đạt.
8. Nếu lỗi vượt ngưỡng, on-call operator tắt flag và xác minh request mới quay lại luồng cũ.
9. Khi đạt 100% và ổn định, nhóm lên kế hoạch loại bỏ code cũ và flag.

Audit record ghi actor, environment, tỷ lệ trước/sau, approval ID, ticket, thời điểm và kết quả. Không có dữ liệu thẻ, token thanh toán hoặc thông tin xác thực trong audit log.

Ví dụ này cho thấy một thay đổi flag là một hành động phát hành có thể tác động production. Nó cần quy trình quyền và kiểm thử tương xứng với rủi ro, dù không tạo ra deployment mới.

## 15. Những lỗi thường gặp

**Mọi developer đều có quyền bật cờ production:** quyền code và quyền phát hành là hai phạm vi khác nhau. Nên phân tách vai trò và giới hạn quyền theo flag/environment.

**Chỉ ghi trạng thái cuối cùng:** nếu không lưu trạng thái trước/sau, actor và lý do, rất khó điều tra vì sao tính năng được bật. Cần audit trail đầy đủ.

**Dùng flag để thay authorization:** ẩn giao diện không bảo vệ API. Backend vẫn phải kiểm tra quyền trên từng yêu cầu.

**Chỉ test flag ON:** nhánh OFF, fallback và chuyển trạng thái cũng có thể lỗi. Bao phủ cả hai trạng thái và tình huống provider không sẵn sàng.

**Bật đồng thời các flag tương tác mà không kiểm thử:** có thể tạo tổ hợp code chưa được hỗ trợ. Cần ma trận tổ hợp và rule chặn.

**Targeting không ổn định:** người dùng có thể liên tục đổi nhóm hoặc nhận trải nghiệm không nhất quán. Dùng định danh ổn định và quy tắc bucketing rõ ràng.

**Không có kill switch hoặc chưa diễn tập:** khi sự cố xảy ra, đội trực có thể không biết cờ nào cần tắt hoặc không đủ quyền để hành động.

**Tắt flag rồi cho rằng dữ liệu đã được khôi phục:** side effect trước đó có thể vẫn tồn tại. Cần đánh giá dữ liệu, queue và giao dịch riêng.

**Để flag tồn tại vô thời hạn:** cờ cũ làm tăng số nhánh và chi phí kiểm thử. Cần owner, ngày review và cleanup.

## 16. Checklist quản trị thay đổi feature flag

- [ ] Mỗi flag có mục đích, loại, owner và ngày review.
- [ ] Trạng thái mặc định và hành vi khi flag provider lỗi được xác định.
- [ ] Quyền tạo, sửa, bật/tắt và xóa được giới hạn theo vai trò, flag và môi trường.
- [ ] Thay đổi production có lý do, ticket/release và phê duyệt phù hợp.
- [ ] Targeting và nhóm người dùng được mô tả rõ, có cách chọn ổn định.
- [ ] Audit ghi actor, thời điểm, môi trường, before/after, reason và kết quả.
- [ ] Audit log được bảo vệ khỏi sửa/xóa trái phép và không chứa secret/PII không cần thiết.
- [ ] Backend vẫn kiểm tra authorization độc lập với feature flag.
- [ ] Test bao phủ OFF, ON, missing flag, provider failure và targeting mismatch.
- [ ] Tổ hợp flag quan trọng và các chuyển trạng thái đã được kiểm thử.
- [ ] Rollout có các mốc, thời gian quan sát và guardrail rõ ràng.
- [ ] Kill switch có owner, quyền khẩn cấp và runbook đã được diễn tập.
- [ ] Sau release, flag được review và dọn khi không còn cần thiết.

## Kết luận

Thay đổi feature flag là một hành động phát hành có thể tác động trực tiếp đến người dùng dù không triển khai artifact mới. Quản trị an toàn cần phân quyền theo vai trò và môi trường, ghi audit trước/sau cùng lý do, kiểm thử cả trạng thái và tổ hợp cờ, rồi rollout theo các mốc có guardrail. Khi mỗi flag có owner, fallback, kill switch và thời hạn cleanup, tổ chức có thể tách deployment khỏi release mà vẫn duy trì khả năng kiểm soát và truy vết.
