# Cờ tính năng (feature flag) trong việc kiểm soát phát hành

Trong module **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, triển khai (deployment) đưa một phiên bản ứng dụng và cấu hình vào môi trường đích; phát hành (release) quyết định khi nào một thay đổi hoặc tính năng trở nên khả dụng với người dùng. Hai hoạt động có thể diễn ra cùng lúc, nhưng không bắt buộc phải trùng thời điểm. Feature flag là một cơ chế giúp tách thời điểm triển khai mã khỏi thời điểm bật tính năng.

Một ứng dụng có thể được triển khai lên production với mã nguồn của tính năng mới nhưng flag vẫn tắt. Sau khi xác minh phiên bản ổn định, nhóm có thể bật tính năng cho nhân viên nội bộ, một nhóm người dùng nhỏ hoặc một tỷ lệ traffic giới hạn. Nếu có dấu hiệu lỗi, nhóm có thể tắt flag để giảm ảnh hưởng mà không cần chờ build và triển khai lại toàn bộ ứng dụng, miễn là đường xử lý khi flag tắt vẫn an toàn.

Feature flag cũng tạo ra một lớp cấu hình runtime cần được quản lý như một phần của release. Flag phải có owner, mục đích, quy tắc targeting, giá trị mặc định, thời hạn và cách quan sát. Nếu để flag tồn tại vô thời hạn hoặc bật tắt không kiểm soát, hệ thống sẽ tích lũy nhiều nhánh logic và trạng thái khó kiểm thử.

Sau bài học này, người học có thể:

- Giải thích cách feature flag tách deployment khỏi release.
- Phân biệt release flag, operational flag, experiment flag và permission flag.
- Thiết kế targeting theo người dùng, nhóm, vùng hoặc tỷ lệ traffic một cách ổn định.
- Tổ chức rollout theo từng giai đoạn và xác định điều kiện tăng, giữ hoặc giảm mức phát hành.
- Dùng kill switch để vô hiệu hóa tính năng khi có sự cố.
- Quản lý vòng đời flag, kiểm thử các trạng thái và theo dõi kết quả theo cohort.
- Nhận diện giới hạn của feature flag và tránh dùng flag thay thế cơ chế bảo mật hoặc quy trình triển khai.

## 1. Tách thời điểm triển khai khỏi thời điểm phát hành

Deployment trả lời câu hỏi: phiên bản ứng dụng nào đang được cài đặt hoặc chạy trong môi trường? Release trả lời câu hỏi: thay đổi nào đang được cung cấp cho người dùng, nhóm người dùng nào và từ thời điểm nào?

| Khái niệm | Quyết định | Ví dụ |
|---|---|---|
| Deployment | Đưa artifact và cấu hình runtime vào môi trường | Triển khai checkout-api 3.8.0 lên production |
| Release | Làm cho chức năng trở nên khả dụng | Bật thanh toán bằng ví điện tử cho 5% người dùng |
| Feature flag | Điều khiển nhánh chức năng theo trạng thái hoặc rule | WALLET_PAYMENT_ENABLED=false hoặc rule chỉ áp dụng cho cohort canary |
| Rollback deployment | Đưa workload về artifact hoặc cấu hình phiên bản trước | Chạy lại image digest 3.7.4 |
| Disable feature | Tắt một chức năng trong runtime | Tắt luồng thanh toán ví trong khi checkout cơ bản vẫn hoạt động |

Ví dụ, phiên bản 3.8.0 chứa cả checkout hiện tại và luồng thanh toán ví mới. Nhóm triển khai phiên bản này lên production với flag tắt. Sau khi kiểm tra readiness, log và các luồng hiện tại, nhóm bật flag cho nhân viên nội bộ. Nếu mọi thứ ổn định, nhóm mở rộng theo tỷ lệ traffic.

Tách hai thời điểm giúp nhóm chuẩn bị mã nguồn và hạ tầng trước, sau đó quyết định thời điểm người dùng thực sự tiếp cận tính năng. Tuy nhiên, flag không tự thay thế kiểm thử, phê duyệt hoặc xác minh sau phát hành. Mã mới vẫn được triển khai và chạy trong production nên cần đáp ứng yêu cầu chất lượng, bảo mật và tương thích như các mã khác.

## 2. Các loại feature flag và mục đích sử dụng

Không phải mọi flag đều phục vụ cùng một mục tiêu. Phân loại giúp xác định ai được thay đổi, cần theo dõi điều gì và khi nào phải xóa flag.

| Loại flag | Mục đích | Vòng đời thường gặp | Ví dụ |
|---|---|---|---|
| Release flag | Giữ tính năng mới ở trạng thái tắt cho đến khi sẵn sàng phát hành | Ngắn hạn, nên xóa sau khi rollout hoàn tất | Bật giao diện thanh toán mới |
| Operational flag | Điều khiển hành vi vận hành hoặc giảm tải | Có thể dài hạn nếu có owner và policy | Tắt tạo thumbnail để giảm tải CPU |
| Experiment flag | Phân nhóm người dùng để so sánh trải nghiệm | Có thời hạn theo experiment | So sánh hai cách sắp xếp trang checkout |
| Permission flag | Kiểm soát quyền sử dụng theo entitlement hoặc gói dịch vụ | Có thể dài hạn | Cho phép tenant dùng tính năng nâng cao |

Release flag thường tạo ra nhánh code tạm thời trong thời gian triển khai tính năng. Operational flag có thể là công tắc bảo vệ dịch vụ, ví dụ tắt một tác vụ nền khi dependency quá tải. Experiment flag cần thiết kế phân nhóm và phân tích thống kê. Permission flag liên quan đến entitlement, nhưng không nên là cơ chế authorization duy nhất cho tài nguyên nhạy cảm.

Một flag có thể bị dùng sai mục đích nếu tên và owner không rõ. Ví dụ, dùng một release flag làm cổng phân quyền có thể khiến người dùng truy cập dữ liệu khi flag bị cấu hình nhầm. Quyền truy cập vẫn phải được xác minh ở backend bằng danh tính và policy phù hợp.

## 3. Cấu trúc và thành phần của một feature flag

Một flag không chỉ là biến boolean. Trong hệ thống thực tế, nó có thể bao gồm định danh, trạng thái mặc định, quy tắc targeting, môi trường áp dụng, phiên bản cấu hình và metadata quản trị.

| Thuộc tính | Vai trò | Ví dụ |
|---|---|---|
| Key | Định danh ổn định trong code và hệ thống quản lý | checkout.wallet-payment |
| Type | Kiểu giá trị | boolean, string, number hoặc structured variant |
| Default value | Hành vi khi không lấy được cấu hình | false |
| Targeting rules | Điều kiện chọn người dùng hoặc request | tenant, user cohort, region |
| Environment | Phạm vi cấu hình | staging, production |
| Owner | Nhóm chịu trách nhiệm | team-checkout |
| Purpose | Lý do tồn tại | rollout wallet payment |
| Created/expiry date | Thời điểm tạo và hạn review | 2026-12-15 |
| Fallback behavior | Hành vi khi provider lỗi | giữ giá trị an toàn đã định nghĩa |
| Audit history | Ai thay đổi trạng thái và khi nào | change event và approval |

Ví dụ cấu hình minh họa:

~~~yaml
flags:
  checkout.wallet-payment:
    type: boolean
    default: false
    enabled: true
    owner: team-checkout
    purpose: gradual rollout of wallet payment
    environments:
      staging:
        enabled: true
        targeting:
          - cohort: internal-testers
      production:
        enabled: false
        targeting:
          - cohort: internal-testers
            enabled: true
    review_date: 2026-12-15
~~~

Cấu trúc thực tế phụ thuộc feature management platform. Điều quan trọng là trạng thái và rule có thể được truy vết, kiểm tra và thay đổi có kiểm soát. Không đưa secret, private key hoặc thông tin xác thực vào flag metadata.

## 4. Cách đánh giá flag và targeting người dùng

Khi ứng dụng nhận request, SDK hoặc lớp cấu hình đánh giá flag dựa trên key, context và rule. Context có thể gồm user ID, tenant ID, region, application version hoặc thuộc tính đã được cho phép sử dụng.

Ví dụ:

- Chỉ bật cho tài khoản nhân viên nội bộ.
- Bật cho tenant đã đăng ký beta.
- Bật cho một region sau khi xác minh dependency tại region đó.
- Bật cho 5% người dùng production.
- Bật cho nhóm khách hàng có entitlement phù hợp.

Targeting cần có quy tắc xác định rõ và tránh dùng dữ liệu cá nhân không cần thiết. Nếu phân nhóm theo tỷ lệ, nên dùng phép hash ổn định trên một định danh phù hợp để cùng một người dùng nhận cùng kết quả trong suốt experiment hoặc rollout. Nếu chọn ngẫu nhiên lại ở mỗi request, người dùng có thể liên tục chuyển giữa hai trải nghiệm, làm dữ liệu phân tích sai lệch và tạo hành vi không nhất quán.

Một số nguyên tắc:

1. Dùng định danh ổn định và có phạm vi phù hợp, ví dụ tenant ID hoặc user ID nội bộ.
2. Ưu tiên cohort có thể giải thích và tái tạo khi điều tra.
3. Xác định rõ thứ tự ưu tiên giữa allowlist, denylist, rule theo tenant và tỷ lệ phần trăm.
4. Tránh targeting dựa trên thuộc tính nhạy cảm nếu không có cơ sở và kiểm soát phù hợp.
5. Không ghi dữ liệu định danh cá nhân thô vào log flag evaluation.
6. Đảm bảo rule có kết quả xác định khi context thiếu hoặc không hợp lệ.

Nếu flag được đánh giá ở client, không được coi trạng thái flag là bằng chứng phân quyền. Người dùng có thể sửa client hoặc gửi request trực tiếp. Backend phải tự xác thực quyền và kiểm tra entitlement trước khi thực hiện thao tác nhạy cảm.

## 5. Rollout theo từng giai đoạn

Gradual rollout mở rộng khả năng sử dụng tính năng theo các bước nhỏ. Mỗi bước có cửa sổ quan sát và điều kiện quyết định tiếp tục, giữ nguyên hoặc dừng.

Một kế hoạch ví dụ:

| Giai đoạn | Phạm vi bật | Mục tiêu xác minh |
|---|---|---|
| Local/CI | Developer và test automation | Kiểm tra nhánh code và contract |
| Staging | Tester và stakeholder | Kiểm tra tích hợp, luồng nghiệp vụ và cấu hình |
| Internal production | Nhân viên nội bộ | Xác minh trên hạ tầng production với phạm vi nhỏ |
| Canary | 1–5% traffic hoặc một cohort xác định | So sánh lỗi, latency và chỉ số nghiệp vụ |
| Limited rollout | 10–25% | Kiểm tra khả năng mở rộng và tác động dependency |
| Broad rollout | 50–100% | Xác nhận ổn định ở tải lớn hơn |
| Completed | Tất cả đối tượng đủ điều kiện | Ghi nhận release và lên kế hoạch xóa release flag |

Các tỷ lệ trên là ví dụ, không phải ngưỡng chung cho mọi hệ thống. Với dịch vụ ít traffic, phần trăm nhỏ có thể tạo ra quá ít request để kết luận. Với hệ thống có giao dịch tài chính hoặc tác động lớn, nhóm có thể cần rollout theo tenant hoặc region thay vì chọn ngẫu nhiên.

Trước mỗi lần tăng tỷ lệ, cần kiểm tra:

- Error rate và latency của phiên bản mới so với baseline.
- Tỷ lệ hoàn thành nghiệp vụ quan trọng.
- Tải database, queue và dependency.
- Số lần retry, timeout và circuit breaker.
- Phản hồi người dùng hoặc support ticket.
- Chất lượng metric và số lượng mẫu đủ để đánh giá.

Không tăng rollout chỉ vì ứng dụng vẫn trả HTTP 200. Cần xem kết quả nghiệp vụ và các tín hiệu phụ thuộc.

## 6. Điều kiện tiếp tục, giữ hoặc dừng rollout

Feature flag cho phép thay đổi phạm vi phát hành nhanh, nhưng quyết định cần dựa trên điều kiện được xác định trước.

| Quyết định | Điều kiện ví dụ | Hành động |
|---|---|---|
| Continue | Error rate, latency và business metric nằm trong ngưỡng | Tăng cohort hoặc tỷ lệ theo kế hoạch |
| Hold | Metric chưa đủ mẫu, có dao động hoặc dependency đang bất ổn | Giữ tỷ lệ hiện tại và kéo dài cửa sổ quan sát |
| Reduce | Phiên bản mới xấu hơn baseline nhưng chưa gây tác động nghiêm trọng | Giảm tỷ lệ hoặc thu hẹp cohort |
| Disable | Có lỗi nghiêm trọng, dữ liệu sai hoặc rủi ro bảo mật | Tắt flag và xác minh traffic ngừng vào nhánh mới |
| Rollback deployment | Lỗi nằm trong code hoặc runtime mà flag không cô lập được | Dừng rollout và triển khai artifact ổn định |

Cần xác định ai có quyền ra quyết định. Một số operational flag có thể được automation tắt khi vượt ngưỡng; release flag production có thể yêu cầu người trực hoặc incident commander xác nhận. Những thay đổi có ảnh hưởng đến dữ liệu hoặc quyền truy cập cần quy trình riêng.

Khi tắt flag, phải xác minh hành vi thực tế đã chuyển về đường xử lý an toàn. Nếu ứng dụng cache flag trong thời gian dài hoặc một số instance chưa nhận cấu hình mới, một phần traffic vẫn có thể chạy code path lỗi. Cần quan sát revision đã áp dụng và kết quả evaluation.

## 7. Kill switch và giới hạn của việc tắt flag

Kill switch là một flag hoặc cơ chế điều khiển cho phép vô hiệu hóa nhanh một tính năng hoặc hoạt động có nguy cơ gây sự cố. Ví dụ, tắt việc tạo hóa đơn PDF khi dịch vụ render quá tải hoặc tắt một phương thức thanh toán khi nhà cung cấp trả lỗi.

Một kill switch tốt cần:

- Có hành vi tắt an toàn đã được kiểm tra.
- Có thể thay đổi nhanh nhưng chỉ người hoặc automation được ủy quyền mới thực hiện.
- Có giá trị fallback xác định khi flag service không truy cập được.
- Có log/audit cho từng lần bật tắt.
- Có dashboard để xác nhận trạng thái đã áp dụng trên các instance.
- Có owner và runbook cho trường hợp cần kích hoạt.

Không phải mọi tính năng đều có thể tắt ngay lập tức. Nếu code mới đã ghi dữ liệu theo schema không tương thích, tắt flag có thể không phục hồi dữ liệu. Nếu lỗi nằm trong code khởi tạo trước khi flag được đánh giá, kill switch ở tầng ứng dụng có thể không giúp tiến trình khởi động. Nếu flag service bị lỗi, ứng dụng phải dùng fallback đã được thiết kế trước.

Kill switch cũng không thay thế rollback. Nó hữu ích khi lỗi nằm trong một nhánh chức năng có thể cô lập; nếu artifact mới làm hỏng toàn bộ process, memory usage hoặc protocol, cần rollback hoặc roll-forward.

## 8. Nguồn cấu hình, cache và nhất quán flag

Flag có thể được phân phối qua control plane của feature management platform, SDK local evaluation, file cấu hình hoặc service nội bộ. Nhiều SDK cache rule để giảm latency và tiếp tục hoạt động khi mất kết nối.

Điều đó tạo ra một số vấn đề:

- Các instance có thể nhận config revision khác nhau trong một khoảng thời gian.
- Cache TTL làm flag tắt nhưng một số instance chưa cập nhật ngay.
- Flag provider mất kết nối có thể khiến SDK dùng giá trị mặc định hoặc giá trị cache.
- Client và backend có thể đánh giá cùng flag theo context khác nhau.
- Một flag được đổi nhưng metric chưa đủ để xác nhận tất cả instance đã áp dụng.

Cần xác định:

1. Nguồn cấu hình chuẩn và ai được phép thay đổi.
2. Cơ chế phân phối và thời gian cache tối đa.
3. Hành vi fallback khi provider không khả dụng.
4. Cách theo dõi revision đã nhận trên từng instance.
5. Cách xác minh tỷ lệ traffic thực tế sau thay đổi.
6. Quy trình khôi phục config revision trước.

Với flag điều khiển hoạt động nhạy cảm, fallback phải được chọn theo rủi ro. Ví dụ, nếu không đọc được flag thanh toán mới, dùng giá trị false có thể an toàn hơn; nhưng nếu flag điều khiển một chức năng thiết yếu, tắt toàn bộ có thể làm dịch vụ gián đoạn. Quyết định phải được ghi trong thiết kế, không để SDK tự chọn mặc định ngoài ý muốn.

## 9. Feature flag không thay thế authorization hoặc security policy

Feature flag chủ yếu điều khiển khả năng hiển thị hoặc thực thi một tính năng. Authorization xác định một danh tính có được phép thực hiện hành động trên tài nguyên hay không. Hai lớp này cần phối hợp nhưng không thể thay thế nhau.

Ví dụ, flag có thể quyết định giao diện có hiển thị nút hoàn tiền hay không. Khi nhận request hoàn tiền, backend vẫn phải kiểm tra danh tính, vai trò, quyền trên đơn hàng, giới hạn nghiệp vụ và policy chống gian lận. Ẩn nút ở frontend không ngăn được request giả mạo.

Các nguyên tắc:

- Backend luôn kiểm tra authorization cho thao tác nhạy cảm.
- Không dùng flag như secret hoặc cơ chế xác thực.
- Không đặt token hay credential trong flag value hoặc metadata.
- Giới hạn quyền ai được sửa flag production.
- Audit các thay đổi flag có tác động đến quyền hoặc dữ liệu.
- Kiểm tra default/fallback không vô tình mở chức năng nhạy cảm.
- Không để client tự quyết định entitlement chỉ dựa trên flag nhận từ server.

Permission flag có thể biểu diễn entitlement của tenant hoặc gói dịch vụ, nhưng quyền thực tế cần được xác minh từ nguồn dữ liệu đáng tin cậy ở backend.

## 10. Kiểm thử khi có nhiều trạng thái flag

Feature flag tạo thêm các nhánh hành vi. Một tính năng có thể có trạng thái off, on, targeted, percentage rollout và fallback khi provider lỗi. Nếu nhiều flag tương tác, số tổ hợp có thể tăng nhanh.

Cần có chiến lược kiểm thử:

- **Default/off path:** xác minh ứng dụng hoạt động đúng khi flag tắt.
- **Enabled path:** kiểm tra chức năng mới khi flag bật.
- **Targeting path:** kiểm tra đúng cohort được bật và cohort ngoài phạm vi vẫn tắt.
- **Fallback path:** kiểm tra khi flag provider timeout hoặc không có cấu hình.
- **Transition path:** kiểm tra khi flag đổi từ off sang on và ngược lại.
- **Compatibility path:** kiểm tra nhiều phiên bản ứng dụng cùng nhận flag trong rollout.
- **Authorization path:** xác minh backend vẫn từ chối request không có quyền dù flag bật.
- **Interaction path:** kiểm tra các flag phụ thuộc hoặc loại trừ lẫn nhau.

Không nhất thiết phải kiểm tra mọi tổ hợp của mọi flag. Nên ưu tiên tổ hợp có ảnh hưởng lớn đến luồng nghiệp vụ, dữ liệu, bảo mật và khả năng phục hồi. Các flag có quan hệ phụ thuộc cần được ghi rõ trong schema hoặc tài liệu cấu hình.

Một quy tắc hữu ích là mỗi release flag phải có test cho trạng thái mặc định an toàn và test cho nhánh mới. Sau khi release hoàn tất và flag được loại bỏ, cần xóa các nhánh code cũ và cập nhật test để giảm số trạng thái phải duy trì.

## 11. Quan sát kết quả phát hành theo cohort và phiên bản

Nếu chỉ nhìn metric tổng của service, lỗi ở cohort nhỏ có thể bị hòa lẫn vào lưu lượng còn lại. Do đó cần gắn thông tin phiên bản và trạng thái flag vào telemetry theo cách không làm lộ dữ liệu cá nhân.

Các tín hiệu nên theo dõi:

| Nhóm | Metric hoặc event | Mục tiêu |
|---|---|---|
| Flag evaluation | Key, variant, config revision, environment | Biết instance đánh giá flag theo rule nào |
| Exposure | Cohort hoặc nhóm rollout | Xác định đối tượng thực sự nhận tính năng |
| Reliability | Error rate, timeout, retry, crash | So sánh nhánh mới với baseline |
| Performance | p50/p95/p99 latency, CPU, memory | Phát hiện suy giảm hiệu năng |
| Business | Checkout success, payment authorization, conversion | Đo kết quả nghiệp vụ |
| Dependency | DB connection, queue lag, provider error | Phát hiện tác động dây chuyền |
| Operations | Flag change event, actor, timestamp | Truy vết ai đã thay đổi trạng thái |

Không nên dùng user ID hoặc email thô làm metric label vì cardinality cao và có thể làm lộ thông tin cá nhân. Có thể dùng cohort ID, tenant class hoặc một định danh đã được kiểm soát.

Khi so sánh cohort, cần xem xét sự khác nhau về traffic, thiết bị, vùng và hành vi. Một nhóm nhỏ có thể không đại diện cho toàn bộ người dùng. Experiment cần thiết kế phân nhóm và phương pháp phân tích phù hợp; release canary cần đánh giá rủi ro vận hành trước khi mở rộng.

## 12. Quản lý vòng đời và nợ kỹ thuật của flag

Flag có vòng đời tương tự một cấu hình phát hành:

1. **Created:** được khai báo, có key, owner, purpose và default.
2. **Tested:** được kiểm tra trong CI/staging với các trạng thái cần thiết.
3. **Deployed disabled:** code đã lên môi trường nhưng flag chưa mở rộng.
4. **Targeted:** bật cho nhóm nhỏ hoặc cohort thử nghiệm.
5. **Rolling out:** mở rộng dần theo kế hoạch và release gate.
6. **Fully released:** tính năng đã khả dụng cho đối tượng mục tiêu.
7. **Cleanup:** xóa flag và nhánh code không còn cần thiết.
8. **Archived:** lưu lịch sử thay đổi theo policy.

Release flag thường nên được xóa sau khi rollout hoàn tất và đã qua thời gian xác minh. Nếu giữ lâu, mỗi lần thay đổi code có thể phải duy trì cả nhánh cũ lẫn nhánh mới. Nhiều flag tương tác tạo ra tổ hợp khó kiểm thử và làm tăng nguy cơ logic không được sử dụng.

Metadata tối thiểu nên có:

- Owner hoặc team chịu trách nhiệm.
- Mục đích và loại flag.
- Ngày tạo và ngày review/expiry.
- Default theo môi trường.
- Các rule targeting.
- Hệ thống hoặc luồng nghiệp vụ bị ảnh hưởng.
- Người có quyền thay đổi production.
- Điều kiện cleanup và ticket liên quan nếu cần.

Có thể tự động cảnh báo flag quá hạn, không có owner hoặc đã bật 100% quá lâu nhưng vẫn còn nhánh code cũ.

## 13. Ví dụ: phát hành phương thức thanh toán ví điện tử

Một nhóm phát triển phương thức thanh toán ví điện tử cho checkout. Phiên bản 3.8.0 chứa code path mới, nhưng tính năng được kiểm soát bằng flag checkout.wallet-payment.

**Chuẩn bị:** Nhóm tạo flag với default false ở production, owner là team-checkout và ngày review. Backend có kiểm tra authorization, entitlement và trạng thái giao dịch độc lập với flag. CI kiểm tra cả nhánh flag off và on.

**Deployment:** Pipeline triển khai cùng artifact 3.8.0 lên staging và production. Ở production, flag vẫn tắt nên người dùng tiếp tục dùng phương thức thanh toán hiện tại. Nhóm xác minh readiness, error rate, database migration và cấu hình endpoint.

**Internal release:** Nhóm bật flag cho nhân viên nội bộ và tài khoản test được cho phép. Hệ thống ghi nhận config revision và metric theo cohort. Nhóm kiểm tra tạo payment intent, xử lý callback, timeout và idempotency.

**Canary:** Flag được bật cho một nhóm nhỏ hoặc tỷ lệ 5% người dùng đủ điều kiện. Dashboard tách payment success rate, provider error, latency và duplicate transaction theo cohort. Nếu các chỉ số đạt ngưỡng, nhóm mở rộng lên 20%, 50% rồi 100% theo cửa sổ quan sát.

**Sự cố:** Nếu provider trả lỗi hoặc tỷ lệ thanh toán thất bại vượt ngưỡng, người trực tắt flag. Hệ thống xác minh các instance đã nhận config revision mới và request mới không còn đi vào nhánh ví điện tử. Các giao dịch đã tạo cần được đối soát theo transaction ID; tắt flag không tự hủy hoặc hoàn tác payment intent đã gửi.

**Hoàn tất:** Sau thời gian ổn định, nhóm đánh dấu release hoàn tất, xóa nhánh code tạm thời nếu không còn cần, xóa flag khỏi cấu hình và giữ audit record. Nếu có lỗi trong artifact hoặc code path chung, nhóm thực hiện rollback/roll-forward deployment theo runbook.

Ví dụ cho thấy feature flag giúp điều khiển phạm vi sử dụng và giảm thời gian phản ứng. Nó không thay thế quản lý dữ liệu giao dịch, kiểm tra quyền, quan sát hay phương án phục hồi ở cấp deployment.

## 14. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách cải thiện |
|---|---|---|
| Coi deployment đồng nghĩa với release | Người dùng có thể thấy tính năng ngay khi code được triển khai | Giữ flag tắt cho đến khi release gate đạt |
| Dùng flag thay authorization | Request trực tiếp có thể vượt qua kiểm soát UI | Backend kiểm tra quyền độc lập |
| Không có default rõ ràng | Provider lỗi có thể tạo hành vi bất định | Định nghĩa fallback theo rủi ro |
| Chọn cohort ngẫu nhiên mỗi request | Người dùng chuyển trạng thái liên tục và metric sai lệch | Dùng targeting ổn định |
| Chỉ theo dõi metric tổng | Lỗi cohort nhỏ bị che khuất | Phân tách theo version, variant và cohort |
| Bật 100% mà không xóa flag | Tích lũy nhánh code và nợ kỹ thuật | Có expiry và cleanup task |
| Cho quá nhiều người sửa flag production | Thay đổi không kiểm soát và khó truy vết | RBAC, approval và audit |
| Dùng kill switch cho mọi loại lỗi | Không xử lý được lỗi ở startup, dữ liệu hoặc code chung | Xác định phạm vi flag và runbook rollback |
| Không kiểm tra cache propagation | Một số instance vẫn dùng rule cũ | Theo dõi config revision và cache TTL |
| Tạo quá nhiều flag phụ thuộc | Tổ hợp trạng thái tăng nhanh | Quản lý dependency và kiểm thử theo rủi ro |
| Ghi user ID vào metric label | Cardinality cao và rủi ro riêng tư | Dùng cohort/aggregate dimension |
| Không có owner hoặc review date | Flag tồn tại vô thời hạn | Bắt buộc metadata và lifecycle policy |

## 15. Checklist trước khi phát hành bằng feature flag

### Thiết kế và quản trị

- [ ] Flag có key ổn định, loại, owner và mục đích rõ ràng.
- [ ] Default và fallback được xác định cho từng môi trường.
- [ ] Rule targeting có thứ tự ưu tiên và kết quả xác định.
- [ ] Có ngày review/expiry và kế hoạch cleanup.
- [ ] Quyền thay đổi flag production được giới hạn và audit.

### Kỹ thuật và bảo mật

- [ ] Code path off và on đều được kiểm thử.
- [ ] Backend authorization không phụ thuộc vào flag phía client.
- [ ] Không lưu secret hoặc dữ liệu nhạy cảm trong flag metadata.
- [ ] Cache TTL và config propagation được hiểu rõ.
- [ ] Có fallback khi flag provider mất kết nối.
- [ ] Thay đổi flag có thể được truy vết theo revision.

### Rollout và quan sát

- [ ] Có cohort nội bộ hoặc canary phù hợp.
- [ ] Có tỷ lệ, cửa sổ quan sát và điều kiện continue/hold/disable.
- [ ] Metric được tách theo version, variant và cohort.
- [ ] Theo dõi cả reliability, performance và business outcome.
- [ ] Kill switch đã được thử và có runbook.
- [ ] Có kiểm tra giao dịch đang dở khi tắt tính năng.

### Sau phát hành

- [ ] Đã xác minh tính năng ở phạm vi 100% mục tiêu.
- [ ] Release record ghi config revision, thời điểm và người phê duyệt.
- [ ] Release flag tạm thời được lên lịch xóa.
- [ ] Nhánh code cũ và test không còn cần thiết được dọn dẹp.
- [ ] Audit history được lưu theo retention policy.

## 16. Kết luận

Feature flag tách việc triển khai mã khỏi việc cung cấp tính năng cho người dùng. Nhờ đó, nhóm có thể đưa artifact lên môi trường trước, kiểm tra trên production với phạm vi nhỏ, mở rộng dần và tắt nhanh một nhánh chức năng khi có sự cố. Cách làm này hiệu quả khi flag có default an toàn, targeting ổn định, owner rõ ràng, quyền thay đổi được kiểm soát và metric đủ để đánh giá từng cohort.

Feature flag không thay thế authorization, kiểm thử, quản lý dữ liệu hay rollback deployment. Nó là một công cụ điều khiển release ở runtime. Khi được quản lý theo vòng đời từ tạo, thử nghiệm, rollout đến cleanup, feature flag giúp phát hành linh hoạt hơn mà vẫn giữ khả năng truy vết và kiểm soát rủi ro.
