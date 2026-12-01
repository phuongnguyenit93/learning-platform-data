# Lưu quyết định thiết kế cùng rủi ro chưa được loại bỏ

Trong quá trình thiết kế và chuẩn bị đưa một dịch vụ vào production, nhóm thường phải lựa chọn giữa nhiều phương án kiến trúc. Mỗi lựa chọn đều có lý do, giả định, lợi ích và hệ quả: dùng một database hay phân tách dữ liệu, gọi đồng bộ hay xử lý qua hàng đợi, triển khai một vùng hay nhiều vùng, tự vận hành một thành phần hay dùng dịch vụ bên ngoài. Một số rủi ro có thể được giảm thiểu bằng kiểm soát kỹ thuật; một số khác vẫn tồn tại vì chi phí loại bỏ quá cao hoặc vì tổ chức chủ động chấp nhận đánh đổi.

**Lưu quyết định thiết kế cùng rủi ro chưa được loại bỏ** giúp đội ngũ hiểu vì sao hệ thống có cấu trúc hiện tại, những giả định nào đang được sử dụng và ai chịu trách nhiệm với rủi ro còn lại. Trong phạm vi **DevOps Reliability Operations – Operational Readiness**, các thông tin này là đầu vào quan trọng cho Operational Readiness Review (ORR), capacity planning, quản lý thay đổi, ứng phó sự cố và bàn giao cho đội ngũ vận hành.

Một sơ đồ kiến trúc chỉ mô tả các thành phần và kết nối. Nó không nhất thiết giải thích vì sao nhóm chọn phương án đó, phương án nào đã bị loại bỏ, giới hạn nào được chấp nhận hoặc điều gì sẽ khiến quyết định cần được xem xét lại. Tương tự, một danh sách rủi ro chỉ có tên vấn đề mà không liên kết với quyết định, biện pháp kiểm soát và người chấp nhận thì khó giúp đội trực hành động. Cần duy trì cả hai phần thông tin và liên kết chúng với bằng chứng thực tế.

## Vì sao cần ghi lại quyết định kiến trúc?

Quyết định kiến trúc ảnh hưởng đến cách dịch vụ vận hành trong thời gian dài. Nếu lý do chỉ nằm trong trí nhớ của người thiết kế, đội ngũ mới có thể hiểu sai một giới hạn có chủ đích thành lỗi cấu hình, hoặc thay đổi một thành phần mà không biết hệ thống đang dựa vào giả định nào.

Ghi lại quyết định giúp:

- **Giữ lại bối cảnh:** người đọc biết vấn đề nào cần giải quyết, yêu cầu nào quan trọng và những ràng buộc nào tồn tại tại thời điểm quyết định.
- **Giải thích lựa chọn:** lý do chọn một phương án và vì sao các phương án khác không phù hợp được ghi lại để tránh lặp lại tranh luận.
- **Làm rõ đánh đổi:** nhóm hiểu lợi ích nhận được, chi phí phát sinh, giới hạn kỹ thuật và tác động đối với độ tin cậy.
- **Hỗ trợ vận hành:** người trực có thể biết thành phần nào là điểm lỗi đơn, dependency nào có giới hạn, chế độ suy giảm nào được hỗ trợ và khi nào cần escalation.
- **Theo dõi rủi ro:** rủi ro còn lại có owner, biện pháp xử lý, điều kiện chấp nhận và thời hạn xem xét.
- **Hỗ trợ thay đổi:** khi tải, kiến trúc, nhà cung cấp hoặc yêu cầu nghiệp vụ thay đổi, nhóm có thể xác định quyết định nào cần đánh giá lại.

Một quyết định được ghi lại không có nghĩa là quyết định đó vĩnh viễn đúng. Hồ sơ cần thể hiện trạng thái và thời điểm áp dụng để người đọc không coi một lựa chọn cũ là quy tắc bất biến.

## Architecture Decision Record (ADR) là gì?

Architecture Decision Record (ADR) là một bản ghi ngắn gọn mô tả một quyết định kiến trúc quan trọng. ADR thường tập trung vào một quyết định có phạm vi rõ ràng, thay vì cố gắng mô tả toàn bộ hệ thống. Nhiều ADR có thể liên kết với nhau để giải thích cách kiến trúc phát triển theo thời gian.

Ví dụ, một dịch vụ có thể có các ADR riêng về:

- Cách giao tiếp giữa API và worker xử lý nền.
- Cơ sở dữ liệu dùng cho giao dịch và chiến lược sao lưu.
- Cách xác thực service-to-service.
- Cơ chế triển khai canary và rollback.
- Chính sách timeout, retry và circuit breaker khi gọi nhà cung cấp bên ngoài.
- Mô hình triển khai đa vùng hoặc quy trình khôi phục sau thảm họa.

ADR nên ghi lại quyết định và lý do tại thời điểm quyết định. Khi phương án thay đổi, tạo ADR mới tham chiếu ADR cũ và đánh dấu bản ghi cũ là Superseded hoặc Deprecated theo quy ước. Không nên sửa lịch sử để làm như quyết định mới đã luôn tồn tại.

## Nội dung cần có trong một ADR

Không có mẫu ADR duy nhất bắt buộc cho mọi tổ chức. Một bản ghi hữu ích thường có các phần sau:

| Thành phần | Nội dung cần ghi |
|---|---|
| Mã và tiêu đề | Mã định danh duy nhất, tiêu đề thể hiện quyết định |
| Trạng thái | Proposed, Accepted, Rejected, Deprecated hoặc Superseded |
| Ngày và phạm vi | Thời điểm, dịch vụ, môi trường, phiên bản và thành phần chịu ảnh hưởng |
| Người tham gia và owner | Người đề xuất, người rà soát, người phê duyệt và người duy trì |
| Bối cảnh | Vấn đề cần giải quyết, mục tiêu, ràng buộc và điều kiện hiện tại |
| Các yếu tố chi phối | Yêu cầu về độ trễ, khả dụng, bảo mật, dữ liệu, chi phí, kỹ năng và thời hạn |
| Các phương án | Những lựa chọn đã xem xét cùng ưu và nhược điểm |
| Quyết định | Phương án được chọn và phạm vi áp dụng |
| Lý do | Vì sao phương án được chọn phù hợp hơn trong bối cảnh hiện tại |
| Hệ quả | Lợi ích, đánh đổi, giới hạn, công việc vận hành và tác động dài hạn |
| Rủi ro và giả định | Rủi ro còn lại, giả định cần kiểm chứng và điều kiện có thể làm quyết định mất hiệu lực |
| Bằng chứng | Link đến thử nghiệm, sơ đồ, benchmark, threat model, tài liệu nhà cung cấp hoặc kết quả diễn tập |
| Liên kết | ADR liên quan, ticket xử lý rủi ro, runbook, service profile và hồ sơ ORR |

Một ADR tốt có thể ngắn, nhưng phải đủ thông tin để người không tham gia cuộc họp hiểu được vấn đề, lựa chọn và hệ quả. Tránh ghi các câu chung chung như “đã thống nhất dùng công nghệ X vì phù hợp”. Hãy nêu yêu cầu nào khiến X phù hợp, điều kiện nào được giả định và giới hạn nào nhóm chấp nhận.

### Trạng thái của quyết định

Trạng thái cho biết quyết định đang ở giai đoạn nào:

- **Proposed:** đang được xem xét; chưa phải cơ sở để coi là cấu hình cuối cùng.
- **Accepted:** đã được người có thẩm quyền chấp nhận và là phương án áp dụng trong phạm vi ghi rõ.
- **Rejected:** đã xem xét nhưng không chọn; lý do có thể hữu ích nếu bối cảnh tương tự xuất hiện lại.
- **Deprecated:** không còn khuyến nghị áp dụng, nhưng có thể vẫn tồn tại trong hệ thống cũ.
- **Superseded:** đã được thay thế bởi một quyết định mới; cần liên kết đến ADR thay thế.

Trạng thái cần phản ánh thực tế. Một ADR Proposed không nên được dùng như bằng chứng rằng kiểm soát đã triển khai. Nếu quyết định Accepted nhưng điều kiện triển khai chưa hoàn tất, phải ghi rõ điều kiện đó và liên kết với công việc còn mở.

## Phân biệt quyết định, giả định, vấn đề và rủi ro

Các khái niệm này liên quan nhưng không thể dùng thay thế nhau:

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Quyết định (decision) | Lựa chọn đã được thực hiện hoặc đang được đề xuất giữa các phương án. | Chọn xử lý thông báo qua message queue. |
| Giả định (assumption) | Điều được coi là đúng để tiếp tục thiết kế nhưng chưa được xác minh đầy đủ. | Nhà cung cấp có thể duy trì quota tối thiểu 500 request/giây. |
| Vấn đề (issue) | Sự kiện hoặc thiếu sót đã xảy ra và cần xử lý. | Queue consumer hiện không thể xử lý message có payload vượt giới hạn. |
| Rủi ro (risk) | Sự kiện chưa chắc chắn có thể xảy ra và gây ảnh hưởng trong tương lai. | Nếu quota bị giảm, backlog có thể tăng và làm chậm thông báo. |
| Dependency | Thành phần, nhóm hoặc nhà cung cấp mà dịch vụ cần để thực hiện một chức năng. | Dịch vụ định danh, database, DNS hoặc API thanh toán. |

Một giả định chưa được kiểm chứng có thể tạo ra rủi ro. Một issue đã xảy ra có thể làm thay đổi xác suất hoặc mức độ tác động của rủi ro khác. Khi một rủi ro đã xảy ra, cần chuyển nó thành issue hoặc incident và ghi nhận hành động xử lý; không tiếp tục theo dõi như một khả năng tương lai chưa xảy ra.

## Ghi nhận rủi ro còn lại

Rủi ro là khả năng một sự kiện xảy ra và ảnh hưởng đến mục tiêu. Để mô tả rõ, có thể dùng cấu trúc:

**Do [nguyên nhân hoặc điều kiện], [sự kiện không mong muốn] có thể xảy ra, dẫn đến [tác động đối với người dùng, dữ liệu, vận hành hoặc tổ chức].**

Ví dụ: “Do dịch vụ báo cáo và giao dịch dùng chung cụm database, khi báo cáo chạy truy vấn lớn vào cuối tháng, tài nguyên I/O có thể bị cạnh tranh, làm tăng độ trễ tạo đơn và gây vi phạm SLO.”

Cách viết này cụ thể hơn một nhãn như “database quá tải” vì nó thể hiện nguyên nhân, sự kiện và hậu quả có thể xảy ra. Một bản ghi rủi ro nên bao gồm:

- Mã rủi ro và mô tả nguyên nhân – sự kiện – tác động.
- Thành phần, luồng nghiệp vụ và người dùng bị ảnh hưởng.
- Điều kiện kích hoạt hoặc dấu hiệu sớm có thể quan sát.
- Khả năng xảy ra và mức độ tác động theo thang phân loại của tổ chức.
- Biện pháp kiểm soát hiện có và bằng chứng cho thấy chúng hoạt động.
- Rủi ro còn lại sau khi áp dụng kiểm soát.
- Phương án xử lý tiếp theo, owner, thời hạn và trạng thái.
- Người có thẩm quyền chấp nhận nếu tổ chức quyết định giữ lại rủi ro.
- Ngày xem xét lại hoặc điều kiện khiến rủi ro cần được đánh giá lại.

### Rủi ro ban đầu và rủi ro còn lại

**Rủi ro ban đầu (inherent risk)** là mức rủi ro trước khi tính đến các biện pháp kiểm soát. **Rủi ro còn lại (residual risk)** là mức rủi ro vẫn tồn tại sau khi các biện pháp kiểm soát được triển khai và đánh giá.

Ví dụ, việc gọi API thanh toán đồng bộ có rủi ro request bị treo khi nhà cung cấp chậm. Nhóm có thể triển khai timeout, circuit breaker, giới hạn concurrency và cơ chế truy vấn trạng thái giao dịch. Những biện pháp này giảm xác suất hoặc tác động của sự cố, nhưng không loại bỏ hoàn toàn khả năng nhà cung cấp ngừng hoạt động hoặc trạng thái giao dịch không rõ trong một khoảng thời gian. Rủi ro còn lại cần được ghi nhận cùng quy trình đối soát và hướng dẫn hỗ trợ khách hàng.

Không nên tự động đánh giá rủi ro còn lại là thấp chỉ vì đã có nhiều kiểm soát trên giấy. Cần có bằng chứng như cấu hình đang chạy, kết quả kiểm thử, log của diễn tập hoặc xác nhận từ nhà cung cấp. Nếu kiểm soát chưa được triển khai hoặc chưa kiểm chứng, phải ghi rõ.

## Đánh giá mức độ rủi ro

Tổ chức có thể sử dụng thang định tính, ma trận xác suất – tác động hoặc mô hình định lượng. Điều quan trọng là định nghĩa nhất quán và áp dụng theo bối cảnh.

| Mức | Khả năng xảy ra (ví dụ) | Tác động (ví dụ) |
|---|---|---|
| Low | Hiếm gặp, có điều kiện kích hoạt khó xảy ra | Ảnh hưởng nhỏ, có workaround đơn giản và không ảnh hưởng dữ liệu quan trọng |
| Medium | Có thể xảy ra trong điều kiện đã biết | Một nhóm người dùng bị ảnh hưởng hoặc cần can thiệp vận hành đáng kể |
| High | Có khả năng xảy ra hoặc đã xuất hiện nhiều lần | Gián đoạn luồng nghiệp vụ quan trọng, vi phạm SLO hoặc cần khôi phục khẩn cấp |
| Critical | Có thể xảy ra thường xuyên trong điều kiện hiện tại hoặc có dấu hiệu gần xảy ra | Mất dữ liệu, ảnh hưởng an toàn/bảo mật, giao dịch sai nghiêm trọng hoặc gián đoạn diện rộng |

Đây chỉ là ví dụ về cách phân loại; ngưỡng cụ thể phải theo chính sách quản trị rủi ro của tổ chức. Khi đánh giá tác động, cần xét đến phạm vi người dùng, thời gian gián đoạn, khả năng phục hồi, nghĩa vụ pháp lý, tính toàn vẹn dữ liệu và ảnh hưởng dây chuyền.

Điểm số không thay thế phán đoán. Một rủi ro xác suất thấp nhưng có thể gây mất dữ liệu không thể khôi phục vẫn có thể cần biện pháp mạnh hoặc quyết định No-Go. Nếu ma trận gộp nhiều loại tác động vào một điểm, hãy bổ sung mô tả định tính để người phê duyệt hiểu bản chất rủi ro.

## Chọn cách xử lý rủi ro

Các phương án xử lý thường gồm:

- **Tránh (avoid):** thay đổi thiết kế hoặc phạm vi để loại bỏ hoạt động tạo ra rủi ro. Ví dụ, không đưa một tính năng chưa có cơ chế bảo vệ dữ liệu vào đợt triển khai.
- **Giảm thiểu (mitigate):** giảm xác suất hoặc tác động bằng kiểm soát kỹ thuật và vận hành. Ví dụ, thêm timeout, bulkhead, backup, kiểm tra quyền truy cập hoặc giới hạn tốc độ.
- **Chuyển giao hoặc chia sẻ (transfer/share):** phân bổ một phần trách nhiệm hoặc tổn thất thông qua hợp đồng, bảo hiểm hay thỏa thuận với nhà cung cấp. Cách này không loại bỏ trách nhiệm của service owner đối với người dùng.
- **Chấp nhận (accept):** giữ rủi ro còn lại trong giới hạn đã được người có thẩm quyền phê duyệt, kèm điều kiện theo dõi và phương án ứng phó.

Không phải rủi ro nào cũng cần loại bỏ hoàn toàn. Một số lựa chọn có chi phí cao hơn lợi ích giảm rủi ro; tổ chức có thể chấp nhận rủi ro còn lại nếu hiểu rõ tác động và có quyền quyết định phù hợp. Việc chấp nhận phải có phạm vi, thời hạn hoặc điều kiện xem xét lại. “Chấp nhận” không đồng nghĩa với bỏ qua hoặc chuyển trách nhiệm cho đội trực.

## Ai có quyền chấp nhận rủi ro?

Người phát hiện rủi ro không mặc nhiên có quyền chấp nhận nó. Cần phân biệt người sở hữu hành động xử lý, người sở hữu dịch vụ và người có thẩm quyền chấp nhận rủi ro.

| Vai trò | Trách nhiệm |
|---|---|
| Người phát hiện | Mô tả tình huống, bằng chứng và tác động tiềm tàng |
| Risk owner | Theo dõi rủi ro, điều phối biện pháp xử lý và cập nhật trạng thái |
| Control owner | Triển khai, duy trì và cung cấp bằng chứng cho biện pháp kiểm soát |
| Service owner | Chịu trách nhiệm về mức sẵn sàng tổng thể và phối hợp các dependency |
| Business/risk approver | Chấp nhận rủi ro trong phạm vi thẩm quyền và xác nhận đánh đổi nghiệp vụ |
| SRE/Operations | Đánh giá khả năng phát hiện, phản ứng, phục hồi và tác động đến SLO |
| Security/Privacy hoặc nhóm chuyên môn | Đánh giá rủi ro thuộc lĩnh vực chuyên môn và yêu cầu kiểm soát liên quan |

Với rủi ro ảnh hưởng đến dữ liệu, bảo mật, nghĩa vụ hợp đồng hoặc an toàn, người phê duyệt phải theo đúng chính sách phân quyền của tổ chức. Service owner không thể tự chấp nhận mọi loại rủi ro nếu chính sách yêu cầu phê duyệt từ một vai trò khác.

Một quyết định chấp nhận nên ghi rõ người phê duyệt, vai trò, ngày, phạm vi, lý do, điều kiện, thời hạn và dấu hiệu buộc phải xem xét lại. Nếu rủi ro vượt ngưỡng thẩm quyền, phải chuyển cấp đến người có quyền quyết định.

## Liên kết ADR, risk register và bằng chứng vận hành

ADR và risk register phục vụ hai mục đích khác nhau nhưng cần liên kết với nhau. ADR trả lời “nhóm đã quyết định điều gì và vì sao”; risk register trả lời “điều gì vẫn có thể xảy ra, ảnh hưởng ra sao và ai quản lý”. Bằng chứng vận hành trả lời “kiểm soát có thực sự tồn tại và hoạt động không”.

Một liên kết có thể đi theo chuỗi:

~~~text
Yêu cầu nghiệp vụ
      |
      v
Architecture Decision Record (ADR)
      |
      +----> Các lựa chọn và hệ quả
      |
      v
Rủi ro liên quan trong Risk Register
      |
      +----> Biện pháp kiểm soát và residual risk
      |
      v
Bằng chứng: test, dashboard, cấu hình, diễn tập
      |
      v
Operational Readiness Review (ORR)
      |
      +----> Go / Conditional Go / No-Go
      |
      v
Runbook, owner và lịch xem xét lại
~~~

Ví dụ, ADR chọn một database duy nhất cho giao dịch và báo cáo để giảm chi phí vận hành. ADR cần ghi rõ đây là lựa chọn trong phạm vi tải hiện tại. Risk register liên kết rủi ro truy vấn báo cáo gây ảnh hưởng giao dịch; các kiểm soát có thể gồm read replica, giới hạn truy vấn, lịch batch, resource governance và cảnh báo saturation. Bằng chứng có thể là load test khi chạy đồng thời giao dịch và báo cáo, dashboard I/O, kết quả thử nghiệm replica lag và runbook xử lý backlog.

Nếu bằng chứng cho thấy biện pháp kiểm soát không đạt, rủi ro phải được đánh giá lại. ADR Accepted không làm cho rủi ro tự động được chấp nhận. Hai trạng thái cần được theo dõi riêng: quyết định kiến trúc đã được phê duyệt và rủi ro còn lại đã được người có thẩm quyền chấp nhận hay chưa.

## Mẫu ghi quyết định kiến trúc

Ví dụ dưới đây minh họa cấu trúc ADR. Tên dịch vụ, lựa chọn và dữ liệu là giả định để học cách ghi hồ sơ.

~~~markdown
# ADR-014: Tách xử lý thông báo sang message queue

- Status: Accepted
- Date: 2026-12-01
- Service: order-processing
- Decision owner: Platform Architecture
- Service owner: Order Service Team
- Scope: gửi email và thông báo trạng thái đơn

## Context

Lưu lượng thông báo tăng theo các đợt tạo đơn. Gửi thông báo
đồng bộ làm tăng latency của luồng tạo đơn và phụ thuộc trực tiếp
vào khả năng đáp ứng của nhà cung cấp email.

## Options considered

1. Gọi nhà cung cấp đồng bộ trong request tạo đơn.
2. Đưa thông báo vào message queue và xử lý bằng worker.
3. Ghi sự kiện vào transactional outbox, sau đó phát vào queue.

## Decision

Chọn transactional outbox kết hợp message queue để tách luồng
thông báo khỏi request tạo đơn và giảm nguy cơ mất sự kiện
khi database commit thành công nhưng publish message thất bại.

## Consequences

- Request tạo đơn không phải chờ nhà cung cấp gửi email.
- Cần vận hành queue, worker, retry và dead-letter queue.
- Thông báo có thể đến trễ; thứ tự xử lý cần được xác định.
- Phải có cơ chế idempotency để tránh gửi trùng.

## Residual risks

- Nhà cung cấp email có thể giới hạn quota hoặc ngừng hoạt động.
- Queue có thể tăng backlog trong đợt cao điểm.
- Message lỗi có thể nằm trong dead-letter queue nếu không được xử lý.

## Controls and evidence

- Theo dõi queue depth, message age và delivery success rate.
- Kiểm thử retry, duplicate delivery và replay.
- Runbook: xử lý backlog và dead-letter messages.
- Evidence: load-test report, dashboard và diễn tập khôi phục.

## Review triggers

- Thay đổi nhà cung cấp hoặc quota.
- Peak traffic vượt giả định hiện tại.
- Thay đổi yêu cầu về thời gian gửi thông báo.
~~~

Trong hồ sơ thực tế, nên thay các tên vai trò ví dụ bằng cá nhân hoặc nhóm cụ thể, thêm liên kết đến hệ thống quản lý ADR và risk register, cùng mã của các bài kiểm thử. Không để các mục “Controls and evidence” chỉ là kế hoạch tương lai nhưng được hiểu nhầm là đã triển khai.

## Mẫu ghi rủi ro còn lại

Một risk register có thể lưu mỗi rủi ro thành một bản ghi độc lập:

~~~yaml
id: RISK-021
title: Queue backlog delays customer notifications
service: order-processing
related_decisions:
  - ADR-014
statement:
  cause: "Email provider quota is lower than forecast peak"
  event: "Queue backlog grows during a campaign"
  impact: "Customers receive order notifications late"
inherent:
  likelihood: High
  impact: Medium
controls:
  - "Queue depth and oldest-message-age alerts"
  - "Provider quota monitoring"
  - "Retry with exponential backoff and jitter"
  - "Dead-letter queue with replay procedure"
residual:
  likelihood: Medium
  impact: Medium
  evidence:
    - "Peak load test report"
    - "Alert delivery exercise"
    - "Notification backlog runbook"
treatment: Mitigate
risk_owner: "Messaging Operations"
control_owner: "Order Service Team"
acceptance:
  status: Pending
  approver: null
  accepted_at: null
review:
  due_date: "2027-01-15"
  triggers:
    - "Provider quota changes"
    - "Campaign peak exceeds forecast"
~~~

Các giá trị mức độ rủi ro, tên người sở hữu và ngày trong ví dụ chỉ minh họa. Khi áp dụng, dùng taxonomy và định dạng ngày của tổ chức. Nếu chưa có phê duyệt, trạng thái acceptance phải thể hiện Pending hoặc tương đương; không điền tên người phê duyệt giả định.

## Ví dụ: quyết định chấp nhận một rủi ro về dependency

Giả sử dịch vụ xử lý đơn hàng gọi API của nhà cung cấp thanh toán để xác nhận giao dịch. Nhóm quyết định dùng API đồng bộ vì nghiệp vụ cần biết kết quả xác nhận trước khi chuyển đơn sang trạng thái đã thanh toán.

ADR ghi rõ các lựa chọn đã cân nhắc: gọi đồng bộ, xử lý bất đồng bộ hoặc dùng cơ chế tiếp nhận trước rồi truy vấn trạng thái. Phương án đồng bộ được chọn vì yêu cầu nghiệp vụ cần kết quả xác nhận trong luồng hiện tại. Hệ quả là latency và availability của thao tác thanh toán phụ thuộc vào nhà cung cấp.

Nhóm triển khai timeout, circuit breaker, giới hạn concurrency, idempotency key và cơ chế truy vấn trạng thái sau timeout. Các kiểm soát được kiểm thử bằng cách mô phỏng nhà cung cấp chậm, trả lỗi, ngắt kết nối sau khi đã nhận giao dịch và trả kết quả trễ. Runbook mô tả cách xác định giao dịch chưa rõ trạng thái và cách đối soát trước khi thử lại.

Sau kiểm soát, vẫn còn rủi ro nhà cung cấp ngừng hoạt động hoặc không trả kết quả trong thời gian dài. Người dùng có thể không hoàn tất thanh toán trong thời điểm đó. Risk register ghi rõ tác động, biện pháp thay thế, owner, dấu hiệu kích hoạt và người có thẩm quyền chấp nhận. Nếu rủi ro được chấp nhận, quyết định cần có thời hạn xem xét lại và điều kiện chuyển sang phương án dự phòng khi quota hoặc availability của nhà cung cấp thay đổi.

Trong ORR, nhóm trình bày ADR, risk register, kết quả kiểm thử, dashboard dependency, runbook và bằng chứng diễn tập. Người rà soát có thể kết luận Conditional Go nếu cơ chế đối soát và escalation đã hoạt động nhưng còn một điều kiện cần hoàn tất trước đợt triển khai; hoặc No-Go nếu không có cách xác định giao dịch đã được nhà cung cấp xử lý sau timeout. Quyết định phải dựa trên bằng chứng và mức chấp nhận rủi ro của tổ chức.

## Khi nào cần xem xét lại quyết định và rủi ro?

ADR và risk register phải được cập nhật khi điều kiện nền thay đổi. Các tín hiệu thường gặp gồm:

- Lưu lượng, workload mix hoặc chu kỳ nghiệp vụ vượt giả định ban đầu.
- SLO, yêu cầu bảo mật, quyền riêng tư hoặc nghĩa vụ hợp đồng thay đổi.
- Dependency được thay thế, nâng phiên bản, thay quota, thay SLA hoặc thay đổi khu vực triển khai.
- Một kiểm thử, diễn tập hoặc incident cho thấy hệ thống không hoạt động như ADR dự đoán.
- Biện pháp kiểm soát bị vô hiệu hóa, không còn người duy trì hoặc không còn bằng chứng hiệu lực.
- Chi phí, năng lực đội ngũ hoặc công nghệ nền tảng làm phương án hiện tại không còn phù hợp.
- Rủi ro còn lại vượt ngưỡng hoặc điều kiện chấp nhận đã hết hạn.

Khi xem xét lại, không nên chỉ đổi trạng thái ADR. Hãy kiểm tra các rủi ro liên quan, runbook, dashboard, dependency map và điều kiện ORR. Nếu chọn phương án mới, tạo ADR thay thế và liên kết đến quyết định cũ để giữ lịch sử. Nếu rủi ro được giảm thêm, cập nhật bằng chứng và đánh giá lại mức residual risk.

## Những sai lầm thường gặp

- **Ghi quyết định quá ngắn:** chỉ nêu công nghệ được chọn mà không có bối cảnh, lựa chọn thay thế hoặc lý do.
- **Ghi mọi chi tiết triển khai thành ADR:** làm bản ghi quá dài và khó tìm quyết định quan trọng. Các chi tiết vận hành thường ngày nên ở runbook hoặc tài liệu phù hợp, sau đó liên kết từ ADR.
- **Sửa lịch sử quyết định:** thay nội dung ADR cũ khi phương án đã thay đổi khiến người đọc không hiểu được quá trình tiến hóa kiến trúc.
- **Gộp mọi rủi ro vào một mục chung:** làm mất owner, tác động và biện pháp xử lý riêng của từng rủi ro.
- **Nhầm kiểm soát dự kiến với kiểm soát đã hoạt động:** kế hoạch hoặc ticket chưa đóng không phải bằng chứng triển khai.
- **Chấp nhận rủi ro không có thẩm quyền:** người thực hiện tự ghi “accepted” mà không có người phê duyệt phù hợp.
- **Không đặt ngày xem xét lại:** rủi ro tồn tại vô thời hạn dù quota, tải hoặc nhà cung cấp đã thay đổi.
- **Không liên kết với ORR và runbook:** người vận hành không tìm được thông tin khi cần xử lý sự cố.
- **Chỉ dùng điểm số:** một điểm tổng hợp thấp có thể che giấu rủi ro mất dữ liệu hoặc gián đoạn luồng critical.

## Checklist cho ORR

Trước khi quyết định triển khai, người rà soát có thể xác minh các điểm sau:

- ADR của các quyết định kiến trúc quan trọng có trạng thái, phạm vi, owner và lý do rõ ràng.
- Các lựa chọn thay thế và hệ quả vận hành đã được ghi lại.
- Dependency quan trọng và giả định về quota, SLA, latency, hỗ trợ và failure mode đã được xác nhận.
- Rủi ro liên quan được liên kết với ADR và có mô tả nguyên nhân – sự kiện – tác động.
- Rủi ro ban đầu, kiểm soát hiện có và residual risk được phân biệt.
- Biện pháp kiểm soát có bằng chứng từ cấu hình, kiểm thử, dashboard hoặc diễn tập.
- Mỗi rủi ro có risk owner, control owner, hành động, thời hạn và điều kiện xem xét lại.
- Rủi ro được chấp nhận có người phê duyệt đúng thẩm quyền, phạm vi và thời hạn.
- Runbook chỉ ra cách phát hiện, giảm tác động, khôi phục và chuyển cấp khi rủi ro xảy ra.
- Quyết định Go, Conditional Go hoặc No-Go ghi rõ các phát hiện còn mở và điều kiện triển khai.

Nếu thiếu ADR cho một lựa chọn ảnh hưởng lớn đến độ tin cậy, nhóm cần làm rõ bối cảnh và hệ quả trước khi bàn giao. Nếu rủi ro nghiêm trọng chưa có owner hoặc chưa được người có thẩm quyền chấp nhận, đó là khoảng trống trong quyết định triển khai. Nếu kiểm soát chưa được kiểm chứng, cần ghi rõ trạng thái và xác định liệu nó có phải điều kiện chặn hay không.

## Duy trì hồ sơ sau khi bàn giao

Service owner chịu trách nhiệm bảo đảm các quyết định và rủi ro liên quan đến dịch vụ có người duy trì. Risk owner cập nhật trạng thái và điều phối hành động; control owner cung cấp bằng chứng; SRE/operations cập nhật runbook và tín hiệu giám sát; các vai trò phê duyệt xem xét lại rủi ro theo thời hạn hoặc điều kiện đã ghi.

Hồ sơ cần nằm ở nơi đội ngũ phát triển và vận hành có thể truy cập, được quản lý phiên bản và liên kết từ service catalog hoặc trang tài liệu dịch vụ. Khi có thay đổi production, người thực hiện nên kiểm tra xem thay đổi đó có làm mất hiệu lực giả định hay kiểm soát trong ADR hiện tại không. Sau incident, các phát hiện từ post-incident review có thể dẫn đến ADR mới, cập nhật risk register hoặc thay đổi mức chấp nhận rủi ro.

Ghi lại quyết định thiết kế cùng rủi ro chưa được loại bỏ giúp tổ chức giữ được bối cảnh, nhìn thấy giới hạn còn tồn tại và xác định ai chịu trách nhiệm khi điều kiện thay đổi. Khi ADR, risk register, bằng chứng kiểm soát và runbook được liên kết, ORR có thể đánh giá mức sẵn sàng dựa trên thông tin có thể kiểm chứng, và đội ngũ tiếp nhận dịch vụ có cơ sở rõ ràng để vận hành an toàn.
