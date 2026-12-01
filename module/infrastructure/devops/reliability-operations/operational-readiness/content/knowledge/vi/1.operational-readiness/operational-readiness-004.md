# Phân biệt sẵn sàng phát hành, sẵn sàng đưa vào sản xuất và sẵn sàng vận hành

Trước khi một dịch vụ đi vào production, nhóm cần trả lời ba câu hỏi khác nhau:

- **Sẵn sàng phát hành (release readiness):** phiên bản hoặc thay đổi sắp phát hành đã đủ chất lượng và có thể được triển khai theo kế hoạch chưa?
- **Sẵn sàng đưa vào sản xuất (production readiness):** môi trường production và cấu hình chạy thực tế đã đáp ứng yêu cầu để tiếp nhận dịch vụ hoặc phiên bản này chưa?
- **Sẵn sàng vận hành (operational readiness):** đội ngũ có thể theo dõi, hỗ trợ, xử lý sự cố và duy trì dịch vụ an toàn sau khi triển khai chưa?

Ba trạng thái có liên quan nhưng không thay thế cho nhau. Một bản phát hành có thể vượt qua kiểm thử nhưng môi trường production chưa đủ năng lực. Môi trường có thể được chuẩn bị đầy đủ nhưng chưa có người trực, cảnh báo hoặc runbook để xử lý sự cố. Vì vậy, quyết định đưa dịch vụ vào production cần xem xét cả thay đổi, nền tảng chạy và năng lực vận hành.

Trong bài này, ba thuật ngữ được tách theo phạm vi trên để việc đánh giá rõ ràng. Một số tổ chức dùng *production readiness* theo nghĩa rộng, bao gồm cả năng lực vận hành. Khi áp dụng, nhóm cần thống nhất định nghĩa và tiêu chí nội bộ để tránh bỏ sót hoặc kiểm tra trùng lặp.

## 1. Sẵn sàng phát hành: phiên bản có thể được phát hành an toàn

Sẵn sàng phát hành tập trung vào **một phiên bản, một thay đổi hoặc một đợt rollout cụ thể**. Câu hỏi chính là liệu nội dung sắp phát hành có đáp ứng yêu cầu chức năng, chất lượng và quy trình thay đổi hay không.

Các nội dung thường được kiểm tra gồm:

- **Phạm vi và tiêu chí chấp nhận:** thay đổi đã được mô tả rõ; yêu cầu, tiêu chí hoàn thành và các giới hạn đã được xác nhận.
- **Chất lượng:** kiểm thử phù hợp với rủi ro đã hoàn tất; lỗi nghiêm trọng đã được xử lý hoặc có quyết định chấp nhận rủi ro được ghi nhận.
- **Tính toàn vẹn của bản phát hành:** artifact được tạo từ đúng commit và pipeline; phiên bản, checksum hoặc nguồn gốc build có thể truy vết; cấu hình phát hành được kiểm soát.
- **Tương thích:** thay đổi tương thích với API, schema dữ liệu, client và các dịch vụ phụ thuộc trong phạm vi ảnh hưởng.
- **Bảo mật và tuân thủ:** các kiểm tra bắt buộc đã hoàn tất; lỗ hổng hoặc ngoại lệ được đánh giá theo chính sách của tổ chức.
- **Kế hoạch triển khai:** thứ tự rollout, feature flag, điều kiện dừng, bước xác minh và phương án quay lui đã được xác định.
- **Truyền thông thay đổi:** release note, nhóm bị ảnh hưởng và thời điểm phát hành đã được thông báo theo quy trình.

Bằng chứng có thể là kết quả CI/CD, báo cáo kiểm thử, kết quả quét bảo mật, biên bản phê duyệt thay đổi, thông tin artifact, release note và kế hoạch rollout. Trạng thái pipeline màu xanh là một tín hiệu hữu ích, nhưng chỉ chứng minh các bước đã được cấu hình trong pipeline chạy thành công; nó không tự chứng minh mọi tiêu chí phát hành đều đạt.

Ví dụ: phiên bản `2.3.0` của API đơn hàng đã qua kiểm thử hồi quy, kiểm thử hợp đồng và quét bảo mật. Artifact được gắn phiên bản, có release note và kế hoạch rollout theo từng nhóm người dùng. Nhóm có thể kết luận phiên bản **sẵn sàng phát hành** nếu các tiêu chí bắt buộc khác cũng đạt.

## 2. Sẵn sàng đưa vào sản xuất: production có thể tiếp nhận tải thực tế

Sẵn sàng đưa vào sản xuất tập trung vào **đích triển khai và điều kiện chạy thực tế**. Câu hỏi chính là hạ tầng, cấu hình, dữ liệu, kết nối và các giới hạn của production đã sẵn sàng để chạy dịch vụ với tải và điều kiện dự kiến chưa.

Các nội dung thường được đánh giá gồm:

- **Hạ tầng và cấu hình:** tài nguyên compute, storage, network, DNS, load balancer, container hoặc nền tảng chạy đã được cấp phát đúng thiết kế; cấu hình production tách biệt với môi trường khác.
- **Quản lý bí mật và quyền truy cập:** secret, certificate, service account và quyền truy cập được cấp qua cơ chế kiểm soát; không phụ thuộc vào thông tin xác thực cá nhân hoặc giá trị mẫu.
- **Kết nối và phụ thuộc:** database, message broker, cache, dịch vụ bên ngoài và các endpoint cần thiết có thể truy cập từ production; timeout, retry, connection pool và giới hạn kết nối được cấu hình phù hợp.
- **Dữ liệu và migration:** schema, dữ liệu khởi tạo, migration và khả năng tương thích ngược đã được diễn tập ở môi trường tương đương; có phương án xử lý khi migration thất bại.
- **Năng lực hệ thống:** kiểm thử tải hoặc kiểm thử năng lực phản ánh được lưu lượng dự kiến, đỉnh tải và hành vi khi phụ thuộc chậm hoặc không khả dụng; giới hạn tài nguyên có khoảng dự phòng phù hợp.
- **An toàn triển khai:** pipeline có thể triển khai vào đúng môi trường; health check, smoke test, rollout và rollback đã được xác minh; thay đổi trạng thái dữ liệu có phương án khôi phục tương ứng.
- **Điều kiện nền tảng:** network policy, firewall, certificate, mã hóa, logging và các cấu hình bảo vệ bắt buộc đã được áp dụng.

Bằng chứng có thể gồm cấu hình hạ tầng đã triển khai, kết quả kiểm thử tải, biên bản diễn tập migration, kết quả smoke test, xác nhận kết nối, kiểm tra quyền và kết quả thử rollback. Nếu chỉ kiểm tra trên staging có cấu hình hoặc năng lực khác xa production, bằng chứng đó có thể chưa đủ để kết luận production đã sẵn sàng.

Ví dụ: API đơn hàng đã sẵn sàng phát hành, nhưng database production chưa được kiểm tra giới hạn connection, migration chưa được diễn tập với dữ liệu đại diện và quota của cụm chưa đủ cho tải cao điểm. Khi đó, phiên bản có thể đạt release readiness nhưng **chưa đạt production readiness**.

## 3. Sẵn sàng vận hành: đội ngũ có thể duy trì dịch vụ sau triển khai

Sẵn sàng vận hành tập trung vào **dịch vụ trong suốt thời gian hoạt động và đội ngũ chịu trách nhiệm**. Câu hỏi chính là khi dịch vụ chậm, lỗi, quá tải hoặc phụ thuộc gặp sự cố, người chịu trách nhiệm có nhận biết được, hiểu mức độ ảnh hưởng và có thể hành động theo quy trình đã thống nhất hay không.

Đây là năng lực kết hợp giữa con người, quy trình và công cụ. Một dịch vụ có thể khởi động thành công trong production nhưng vẫn chưa sẵn sàng vận hành nếu không ai chịu trách nhiệm, không có cảnh báo hữu ích hoặc không thể khôi phục dữ liệu.

### Quyền sở hữu và hỗ trợ

Mỗi dịch vụ cần có chủ sở hữu kỹ thuật và nhóm chịu trách nhiệm vận hành được xác định rõ. Thông tin bàn giao nên chỉ ra:

- Tên dịch vụ, phạm vi trách nhiệm, mức độ quan trọng và các phụ thuộc chính.
- Nhóm sở hữu, người liên hệ, lịch trực và kênh escalation.
- Ranh giới giữa trách nhiệm của nhóm dịch vụ, nhóm nền tảng, nhà cung cấp và bộ phận hỗ trợ.
- Quy trình tiếp nhận yêu cầu, phân loại sự cố và chuyển giao khi sự cố vượt quá quyền xử lý của nhóm trực.

Ghi tên một cá nhân trong tài liệu chưa đủ để chứng minh quyền sở hữu. Người và nhóm được chỉ định cần biết trách nhiệm của mình, có quyền truy cập cần thiết và có khả năng tiếp nhận cảnh báo hoặc yêu cầu hỗ trợ.

### SLI, SLO và mục tiêu dịch vụ

Nhóm cần xác định các tín hiệu phản ánh trải nghiệm người dùng và mục tiêu dịch vụ tương ứng:

- **SLI (Service Level Indicator)** là chỉ số đo lường một khía cạnh của dịch vụ, chẳng hạn tỷ lệ request thành công, độ trễ hoặc tính sẵn sàng.
- **SLO (Service Level Objective)** là mục tiêu cần đạt của SLI trong một khoảng thời gian xác định.
- **Error budget** là phần sai lệch cho phép khi dịch vụ chưa đạt SLO trong cửa sổ đánh giá; nó giúp nhóm cân bằng tốc độ thay đổi với độ tin cậy.

SLI cần có định nghĩa đo lường rõ ràng, nguồn dữ liệu và cách tính nhất quán. SLO nên phản ánh mức dịch vụ người dùng cần và mức rủi ro mà tổ chức chấp nhận. Một con số SLO được ghi trong tài liệu nhưng không có dữ liệu đo đáng tin cậy chưa tạo thành cơ sở vận hành.

### Giám sát và cảnh báo

Dashboard giúp nhóm quan sát xu hướng và điều tra. Alert giúp thu hút sự chú ý khi cần hành động. Hai chức năng này có liên quan nhưng khác nhau.

Một bộ giám sát vận hành nên thể hiện ít nhất các tín hiệu quan trọng như lưu lượng, lỗi, độ trễ và mức sử dụng tài nguyên, đồng thời quan sát các phụ thuộc có thể làm gián đoạn dịch vụ. Cảnh báo cần:

- Gắn với triệu chứng hoặc rủi ro có ý nghĩa đối với người dùng hay SLO.
- Có ngưỡng, cửa sổ đánh giá và mức độ ưu tiên phù hợp.
- Được gửi đến đúng nhóm hoặc ca trực, có cơ chế escalation khi không được tiếp nhận.
- Có hướng dẫn xử lý hoặc liên kết đến runbook.
- Đã được thử để xác nhận tín hiệu được phát hiện, định tuyến và tiếp nhận đúng cách.

Quá nhiều cảnh báo nhiễu khiến người trực bỏ qua cảnh báo quan trọng. Ngược lại, chỉ có dashboard mà không có cảnh báo cho các triệu chứng nghiêm trọng có thể khiến sự cố kéo dài trước khi được phát hiện.

### Runbook và ứng phó sự cố

Runbook mô tả cách xử lý một tình huống vận hành cụ thể. Nội dung nên giúp người trực xác định triệu chứng, đánh giá ảnh hưởng, thu thập thông tin, thực hiện hành động an toàn, xác minh kết quả và escalation khi cần.

Một runbook hữu ích thường có:

1. Triệu chứng hoặc cảnh báo dẫn đến việc sử dụng runbook.
2. Phạm vi ảnh hưởng và các kiểm tra ban đầu.
3. Lệnh, dashboard, log hoặc truy vấn cần dùng, kèm quyền truy cập cần thiết.
4. Hành động khắc phục, điều kiện dừng và rủi ro của từng hành động.
5. Cách xác minh dịch vụ đã phục hồi.
6. Người hoặc nhóm cần liên hệ nếu tình huống vượt quá hướng dẫn.

Đội ngũ cũng cần có quy trình ứng phó sự cố: phân loại mức độ nghiêm trọng, chỉ định incident commander khi phù hợp, phối hợp kỹ thuật, cập nhật cho các bên liên quan, ghi nhận dòng thời gian và thực hiện review sau sự cố. Runbook chưa từng được thử hoặc phụ thuộc vào quyền truy cập mà ca trực không có là bằng chứng yếu về mức sẵn sàng.

### Khôi phục, năng lực và tính liên tục

Sẵn sàng vận hành còn bao gồm khả năng phục hồi khi sự cố xảy ra:

- Backup được thực hiện, giám sát và có chính sách lưu giữ rõ ràng.
- Restore đã được thử; nhóm biết thời gian khôi phục thực tế và giới hạn mất dữ liệu.
- RTO (Recovery Time Objective) và RPO (Recovery Point Objective) được xác định theo nhu cầu dịch vụ và có bằng chứng diễn tập phù hợp.
- Kịch bản mất vùng, mất phụ thuộc hoặc hỏng dữ liệu được đánh giá theo mức độ quan trọng của dịch vụ.
- Dung lượng, xu hướng tăng trưởng, quota và ngưỡng cạn tài nguyên được theo dõi; có cách xử lý khi gần chạm giới hạn.
- Hỗ trợ, bảo trì, quản lý thay đổi và chi phí vận hành có chủ sở hữu.

Tài liệu backup không chứng minh dữ liệu có thể khôi phục. Một lần restore thành công trong môi trường thử nghiệm, với dữ liệu và cấu hình tương đương, cung cấp bằng chứng đáng tin cậy hơn.

## 4. Ba loại readiness liên hệ với nhau như thế nào?

| Khía cạnh | Sẵn sàng phát hành | Sẵn sàng đưa vào production | Sẵn sàng vận hành |
|---|---|---|---|
| Đối tượng đánh giá | Phiên bản hoặc thay đổi | Môi trường và điều kiện chạy production | Dịch vụ, đội ngũ và quy trình vận hành |
| Câu hỏi chính | Có thể phát hành thay đổi này không? | Production có thể tiếp nhận tải thực tế không? | Có thể duy trì và khôi phục dịch vụ không? |
| Trọng tâm | Chất lượng, kiểm thử, artifact, phê duyệt, rollout | Hạ tầng, cấu hình, dữ liệu, kết nối, năng lực, triển khai | Ownership, SLI/SLO, cảnh báo, runbook, on-call, incident, recovery |
| Bằng chứng tiêu biểu | CI/CD, test report, scan, release plan | Load test, cấu hình, migration rehearsal, smoke test | Dashboard, alert test, lịch trực, runbook test, restore drill |
| Phạm vi thời gian | Một lần phát hành hoặc rollout | Một đích triển khai hoặc cấu hình production | Vòng đời vận hành và các thay đổi ảnh hưởng đến nó |

Ba loại readiness có thể được chuẩn bị song song và cần cùng đạt các tiêu chí bắt buộc trước khi quyết định go-live. Một số bằng chứng phục vụ nhiều cổng: ví dụ, kế hoạch rollback liên quan đến phát hành và triển khai; cảnh báo sức khỏe hệ thống liên quan đến điều kiện production và năng lực vận hành. Nhóm nên dùng chung bằng chứng khi phù hợp, nhưng phải nêu rõ bằng chứng đó trả lời câu hỏi nào.

```mermaid
flowchart TD
    A[Phiên bản hoặc thay đổi] --> B{Sẵn sàng phát hành?}
    C[Môi trường và cấu hình production] --> D{Sẵn sàng đưa vào production?}
    E[Đội ngũ và năng lực vận hành] --> F{Sẵn sàng vận hành?}
    B --> G[Quyết định go-live]
    D --> G
    F --> G
    G -->|Đạt các điều kiện bắt buộc| H[Triển khai và rollout]
    G -->|Còn blocker| I[Khắc phục và đánh giá lại]
    I --> B
    I --> D
    I --> F
    H --> J[Smoke test và theo dõi sau triển khai]
    J --> K[Bàn giao và vận hành theo SLI/SLO]
```

Không nên xem ba trạng thái là một phép cộng điểm đơn giản. Một blocker nghiêm trọng ở bất kỳ cổng nào cũng có thể khiến quyết định triển khai không an toàn, dù hai cổng còn lại đã đạt.

## 5. Tổ chức Operational Readiness Review (ORR)

Operational Readiness Review là buổi hoặc quy trình đánh giá có cấu trúc để xác định dịch vụ đã có đủ điều kiện vận hành hay chưa. ORR dựa trên bằng chứng có thể kiểm tra, người chịu trách nhiệm và quyết định được ghi lại. Cuộc họp chỉ có giá trị khi người tham gia xem xét được dữ liệu và xác minh các tiêu chí; việc trình bày slide hoặc đánh dấu checklist mà không có bằng chứng không đủ để chứng minh readiness.

### Khi nào cần ORR?

ORR thường phù hợp trước khi:

- Đưa một dịch vụ mới hoặc một năng lực quan trọng vào production.
- Chuyển dịch vụ sang nhóm vận hành hoặc thay đổi quyền sở hữu.
- Thay đổi kiến trúc, phụ thuộc, vùng triển khai hoặc mức độ quan trọng làm thay đổi rủi ro vận hành.
- Mở rộng đáng kể lưu lượng, khách hàng hoặc phạm vi hỗ trợ.
- Đưa vào một thay đổi có thể ảnh hưởng đến khả năng giám sát, ứng phó hoặc khôi phục.
- Đánh giá lại sau sự cố nghiêm trọng hoặc sau khi phát hiện khoảng trống vận hành.

Mức độ sâu của ORR nên tương ứng với mức độ quan trọng và rủi ro của dịch vụ. Dịch vụ nội bộ ít ảnh hưởng có thể dùng quy trình gọn hơn dịch vụ hướng người dùng có yêu cầu sẵn sàng cao.

### Chuẩn bị bằng chứng

Chủ sở hữu dịch vụ tập hợp một bộ thông tin có thể truy vết, tối thiểu gồm:

| Nhóm bằng chứng | Nội dung cần xem | Câu hỏi đánh giá |
|---|---|---|
| Tổng quan và ownership | Mục đích, kiến trúc, phụ thuộc, phân loại dịch vụ, owner, nhóm trực | Ai chịu trách nhiệm và phạm vi trách nhiệm là gì? |
| SLI/SLO | Định nghĩa chỉ số, mục tiêu, cửa sổ đo, dashboard và nguồn dữ liệu | Nhóm biết dịch vụ đang đáp ứng nhu cầu người dùng đến mức nào không? |
| Giám sát và alert | Dashboard, ngưỡng cảnh báo, routing, escalation, kết quả thử alert | Sự cố quan trọng có được phát hiện và chuyển đến đúng người không? |
| Runbook và incident | Hướng dẫn xử lý, kênh liên hệ, quy trình phân cấp, kết quả diễn tập | Người trực có thể hành động an toàn khi xảy ra sự cố không? |
| Năng lực và phụ thuộc | Kết quả load test, quota, giới hạn, hành vi khi phụ thuộc lỗi | Dịch vụ có chịu được tải dự kiến và suy giảm có kiểm soát không? |
| Backup và recovery | Chính sách backup, kết quả restore, RTO/RPO, kế hoạch DR | Dịch vụ và dữ liệu có thể phục hồi trong giới hạn đã cam kết không? |
| Bảo mật và truy cập | Quyền vận hành, secret, audit, lỗ hổng, yêu cầu tuân thủ | Người vận hành có quyền phù hợp và dịch vụ có kiểm soát rủi ro bảo mật không? |
| Hỗ trợ và bàn giao | Kênh hỗ trợ, tài liệu, lịch bảo trì, nhà cung cấp, chi phí | Các nhóm liên quan có thể hỗ trợ dịch vụ trong thực tế không? |

Mỗi bằng chứng nên có nguồn, thời điểm cập nhật, phạm vi môi trường và người xác nhận. Kết quả kiểm thử từ nhiều tháng trước hoặc từ một cấu hình khác có thể không còn đại diện cho trạng thái hiện tại. Khi chưa có bằng chứng, ghi rõ khoảng trống và rủi ro; không tự chuyển trạng thái thành đạt.

### Thực hiện review

Thành phần tham gia tùy theo dịch vụ, thường gồm chủ sở hữu dịch vụ, kỹ sư phát triển, SRE hoặc Operations, Platform, Security, Support và người chịu trách nhiệm quyết định thay đổi. Trong review:

1. Xác nhận phạm vi, mức độ quan trọng, người sở hữu và các thay đổi đang được đánh giá.
2. Kiểm tra từng tiêu chí bằng bằng chứng cụ thể; hỏi cách kiểm chứng kết quả trong production.
3. Xem xét các tình huống lỗi có khả năng xảy ra, mức độ ảnh hưởng, cách phát hiện, xử lý và phục hồi.
4. Phân loại khoảng trống theo mức độ rủi ro, xác định blocker và biện pháp kiểm soát tạm thời nếu có.
5. Ghi quyết định, người chấp nhận rủi ro, hành động tiếp theo và điều kiện cần hoàn thành.

Review nên đặt câu hỏi theo tình huống thực tế: nếu độ trễ tăng đột ngột, ai nhận cảnh báo? Nếu database không khả dụng, nhóm có thể xác định ảnh hưởng và phục hồi như thế nào? Nếu rollout làm tăng tỷ lệ lỗi, điều kiện nào kích hoạt dừng hoặc rollback? Nếu người trực không xử lý được, escalation đi đâu?

### Ghi nhận quyết định

Một ORR có thể kết thúc với một trong ba loại quyết định:

- **Ready / Go:** các tiêu chí bắt buộc đạt; bằng chứng đủ tin cậy; owner và quy trình vận hành đã được xác nhận.
- **Ready with actions / Conditional go:** chỉ còn khoảng trống có rủi ro chấp nhận được, có biện pháp giảm thiểu, người chịu trách nhiệm, thời hạn và người có thẩm quyền chấp nhận rủi ro. Điều kiện phải được ghi rõ và theo dõi đến khi đóng.
- **Not ready / No-go:** còn blocker có thể gây ảnh hưởng không chấp nhận được, thiếu chủ sở hữu hoặc bằng chứng quan trọng, hoặc chưa có cách phát hiện và xử lý tình huống nghiêm trọng.

Không nên dùng conditional go để bỏ qua các điều kiện nền tảng như không có nhóm chịu trách nhiệm, không có đường nhận cảnh báo cho sự cố nghiêm trọng, không có phương án phục hồi dữ liệu quan trọng hoặc tồn tại rủi ro bảo mật không được chấp nhận. Tiêu chí blocker cụ thể cần được xác định theo mức độ quan trọng, chính sách và khẩu vị rủi ro của tổ chức.

Biên bản quyết định nên ghi ngày review, phạm vi, người tham gia, bằng chứng đã xem, kết quả từng tiêu chí, các rủi ro được chấp nhận, hành động còn mở, owner, hạn hoàn thành và điều kiện phải review lại. Quyết định cần có thời hạn phù hợp: thay đổi lớn về kiến trúc, lưu lượng, phụ thuộc hoặc quyền sở hữu có thể làm mất hiệu lực của đánh giá trước đó.

## 6. Ví dụ: đưa API đơn hàng vào production

Một nhóm chuẩn bị phát hành phiên bản mới của API đơn hàng. Nhóm đánh giá theo ba góc nhìn:

| Cổng | Bằng chứng ban đầu | Kết quả ban đầu |
|---|---|---|
| Release readiness | Kiểm thử hồi quy và hợp đồng đạt; artifact có phiên bản; kế hoạch rollout và rollback đã được duyệt | Đạt |
| Production readiness | Cấu hình production đã có, nhưng chưa diễn tập migration với dữ liệu đại diện và chưa kiểm tra giới hạn kết nối ở tải cao điểm | Chưa đạt |
| Operational readiness | Có dashboard cơ bản, nhưng alert chưa được thử; chưa xác nhận lịch trực và runbook xử lý lỗi database | Chưa đạt |

Kết quả này cho thấy việc phát hành phiên bản đã sẵn sàng về mặt chất lượng thay đổi, nhưng quyết định go-live vẫn cần chờ. Nhóm thực hiện diễn tập migration, kiểm thử tải với giới hạn kết nối thực tế, xác nhận quota và thử quy trình rollback. Đồng thời, nhóm hoàn thiện lịch trực, định tuyến alert đến đúng ca trực, chạy thử cảnh báo và diễn tập runbook xử lý database.

Trong ORR tiếp theo, nhóm đưa ra kết quả kiểm thử và bằng chứng diễn tập để review. Nếu các tiêu chí bắt buộc đạt, nhóm ghi nhận quyết định Go cùng người chịu trách nhiệm, triển khai theo từng bước, chạy smoke test và theo dõi các SLI/SLO sau triển khai. Nếu một điều kiện quan trọng vẫn chưa đạt, quyết định cần giữ ở No-go hoặc chỉ xem xét Conditional go khi có biện pháp giảm thiểu được người có thẩm quyền chấp nhận.

## 7. Những nhầm lẫn thường gặp

- **Pipeline thành công nghĩa là dịch vụ đã sẵn sàng:** pipeline chỉ chứng minh các bước đã chạy đạt; nó không xác nhận môi trường production, ownership hoặc quy trình ứng phó.
- **Dịch vụ trả HTTP 200 nghĩa là production-ready:** một health check đơn giản không chứng minh năng lực dưới tải, tính đúng đắn của dữ liệu hay khả năng phục hồi.
- **Có dashboard nghĩa là đã có observability:** dashboard không thay thế alert có thể hành động, routing, escalation và runbook.
- **Có runbook nghĩa là có thể xử lý sự cố:** hướng dẫn cần cập nhật, truy cập được và được thử bởi người sẽ trực tiếp sử dụng.
- **Có backup nghĩa là có thể khôi phục:** chỉ kết quả restore mới chứng minh được dữ liệu và quy trình phục hồi hoạt động trong điều kiện đã thử.
- **Đã từng qua ORR thì không cần review lại:** readiness thay đổi khi kiến trúc, tải, phụ thuộc, quyền sở hữu hoặc mức độ rủi ro thay đổi.
- **Mọi dịch vụ phải có cùng một checklist:** tiêu chí cần tương ứng với mức độ quan trọng, tác động người dùng, yêu cầu tuân thủ và khả năng phục hồi của từng dịch vụ.

## 8. Câu hỏi tự kiểm tra trước quyết định go-live

Trước khi đề xuất triển khai, nhóm có thể dùng các câu hỏi sau để kiểm tra nhanh:

1. Phiên bản này đã có kết quả kiểm thử, artifact, phê duyệt và kế hoạch rollout/rollback có thể truy vết chưa?
2. Production đã có đủ tài nguyên, cấu hình, quyền, kết nối và dữ liệu cần thiết; các giới hạn quan trọng đã được kiểm chứng chưa?
3. Ai là owner của dịch vụ, ai trực, và cảnh báo sẽ đến đúng người bằng cách nào?
4. Nhóm có SLI/SLO đo được, dashboard, alert đã thử và runbook cho các tình huống nghiêm trọng chưa?
5. Nhóm đã chứng minh khả năng backup/restore, phục hồi và xử lý khi phụ thuộc gặp lỗi chưa?
6. Những rủi ro còn lại là gì, ai chấp nhận chúng, biện pháp giảm thiểu và thời hạn đóng là gì?

Nếu chưa thể trả lời một câu hỏi quan trọng bằng bằng chứng, đó là một khoảng trống cần được làm rõ trong review. Quyết định triển khai nên phản ánh mức độ rủi ro thực tế và khả năng của đội ngũ trong việc phát hiện, xử lý và phục hồi khi dịch vụ gặp vấn đề.
