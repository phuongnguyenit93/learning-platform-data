# Vai trò của đánh giá sẵn sàng vận hành (Operational Readiness Review)

Operational Readiness Review (ORR) là hoạt động đánh giá có cấu trúc để xác định một dịch vụ đã đủ khả năng đi vào production và được đội ngũ vận hành hỗ trợ hay chưa. ORR xem xét bằng chứng về quyền sở hữu, độ tin cậy, năng lực hệ thống, khả năng quan sát, quy trình vận hành và ứng phó sự cố. Kết quả của nó giúp nhóm đưa ra quyết định triển khai có căn cứ, đồng thời làm rõ những rủi ro còn tồn tại và người chịu trách nhiệm xử lý.

Trong phạm vi **DevOps Reliability Operations – Operational Readiness**, ORR nối công việc phát triển với trách nhiệm vận hành lâu dài. Một dịch vụ chỉ thực sự sẵn sàng khi đội ngũ có thể hiểu nó phụ thuộc vào đâu, nhận biết khi nó gặp vấn đề, phản ứng đúng lúc và khôi phục dịch vụ theo mục tiêu đã thống nhất. Việc ứng dụng được chạy thành công trong môi trường kiểm thử là điều kiện cần, nhưng chưa đủ để chứng minh các khả năng đó.

## ORR là gì và giữ vai trò nào?

ORR là cuộc rà soát trước khi đưa dịch vụ vào production, hoặc trước một thay đổi lớn làm thay đổi đáng kể rủi ro vận hành. Nhóm phát triển và các bên liên quan cùng kiểm tra xem mô hình hỗ trợ, mục tiêu độ tin cậy, hệ thống giám sát, quy trình xử lý và năng lực phục hồi đã được chuẩn bị hay chưa.

ORR có ba vai trò chính:

1. **Xác nhận khả năng vận hành:** kiểm tra xem có đội ngũ chịu trách nhiệm, có tín hiệu để phát hiện vấn đề, có hướng dẫn để xử lý và có phương án khôi phục hay không.
2. **Làm lộ rủi ro trước khi chúng ảnh hưởng người dùng:** tìm những khoảng trống như chưa kiểm thử khôi phục dữ liệu, cảnh báo không đến đúng người, phụ thuộc bên ngoài chưa có phương án dự phòng hoặc chưa xác định được giới hạn tải.
3. **Tạo cơ sở cho quyết định triển khai:** ghi nhận bằng chứng, mức độ ảnh hưởng, biện pháp giảm thiểu và người chấp nhận rủi ro. Nhờ đó, quyết định Go, Conditional Go hoặc No-Go có thể được giải thích và truy lại.

ORR không phải một buổi ký xác nhận hình thức hay một danh sách checkbox để hoàn thành cho đủ. Một mục được đánh dấu “đã có” chỉ có ý nghĩa khi nhóm đưa ra được bằng chứng phù hợp và bằng chứng đó phản ánh trạng thái hiện tại của dịch vụ. ORR cũng không thay thế kiểm thử phần mềm, đánh giá bảo mật, phê duyệt thay đổi hoặc kiểm thử hiệu năng chuyên sâu. Nó kiểm tra xem kết quả của các hoạt động đó đã tạo ra năng lực vận hành cần thiết hay chưa.

## Những câu hỏi ORR cần trả lời

Phạm vi cụ thể phụ thuộc vào mức độ quan trọng, kiến trúc và rủi ro của từng dịch vụ. Tuy vậy, một cuộc ORR hữu ích thường trả lời được các nhóm câu hỏi sau.

| Lĩnh vực | Câu hỏi cần trả lời | Ví dụ bằng chứng |
|---|---|---|
| Quyền sở hữu và hỗ trợ | Đội ngũ nào sở hữu dịch vụ? Ai trực, ai tiếp nhận và ai có quyền quyết định khi xảy ra sự cố? | Service catalog, owner, lịch on-call, danh sách liên hệ và tuyến escalation đã được xác nhận |
| SLI, SLO và tác động người dùng | Điều gì thể hiện dịch vụ đang hoạt động tốt? Mức chất lượng nào đã cam kết? | SLI đo được, SLO có phạm vi và cửa sổ thời gian rõ ràng, dashboard theo hành trình người dùng, chính sách error budget |
| Khả năng quan sát và cảnh báo | Nhóm có phát hiện được lỗi, độ trễ, suy giảm và cạn tài nguyên trước khi ảnh hưởng lan rộng không? | Metrics, logs, traces, dashboard, định nghĩa alert, kết quả kiểm thử tuyến gửi cảnh báo |
| Năng lực và khả năng chịu lỗi | Dịch vụ đáp ứng tải dự kiến và xử lý được sự cố ở dependency hoặc hạ tầng như thế nào? | Kết quả load test, giới hạn tài nguyên, sơ đồ dependency, kiểm thử failover, kế hoạch capacity |
| Sao lưu và khôi phục | Có thể khôi phục dữ liệu và dịch vụ trong thời gian chấp nhận được không? | Chính sách backup, kết quả restore test, RTO và RPO được thống nhất, quy trình disaster recovery |
| Triển khai và thay đổi | Có thể phát hành an toàn, phát hiện lỗi sau phát hành và quay lui khi cần không? | Release plan, canary hoặc progressive delivery, feature flag, rollback/roll-forward procedure, kết quả diễn tập |
| Runbook và công việc thường ngày | Người trực có thể thực hiện các thao tác thường gặp mà không phải dựa vào trí nhớ của tác giả hệ thống không? | Runbook, hướng dẫn bảo trì, xử lý job lỗi, quản lý dung lượng và quy trình thao tác có rủi ro |
| Ứng phó sự cố | Khi có sự cố, ai điều phối, ai xử lý kỹ thuật và ai truyền thông tình hình? | Incident response plan, severity definition, escalation path, mẫu thông báo và kết quả tabletop exercise |
| Bảo mật và dữ liệu | Quyền truy cập, bí mật, dữ liệu nhạy cảm và yêu cầu kiểm toán có được kiểm soát trong vận hành không? | Access review, secret management, audit log, chính sách lưu giữ và quy trình xử lý dữ liệu |
| Phụ thuộc bên ngoài | Dịch vụ phụ thuộc vào hệ thống, nhà cung cấp hoặc nhóm nào? Khi họ gián đoạn thì điều gì xảy ra? | Dependency map, SLA hoặc cam kết hỗ trợ, giới hạn quota, thông tin liên hệ và phương án degraded mode |

Không phải mọi dịch vụ đều cần cùng một mức kiểm soát. Một dịch vụ nội bộ ít quan trọng có thể có yêu cầu phục hồi đơn giản hơn một dịch vụ xử lý giao dịch cốt lõi. Nhóm cần điều chỉnh phạm vi theo mức độ ảnh hưởng, nghĩa vụ dữ liệu, kiến trúc và kỳ vọng của người dùng; các rủi ro nghiêm trọng vẫn phải được xử lý dù dịch vụ có quy mô nhỏ.

## Bằng chứng quyết định chất lượng của ORR

ORR phải dựa trên bằng chứng có thể kiểm tra, có nguồn gốc và còn hiệu lực. Tài liệu thiết kế cho biết hệ thống được dự định hoạt động như thế nào; kết quả kiểm thử, dashboard và diễn tập cho biết hệ thống cùng đội ngũ thực sự hoạt động ra sao.

Ví dụ, câu trả lời “đã cấu hình cảnh báo” chưa chứng minh người trực sẽ nhận được thông tin khi dịch vụ hỏng. Bằng chứng tốt hơn là định nghĩa cảnh báo, điều kiện kích hoạt, đích nhận, người chịu trách nhiệm và kết quả của một lần kiểm thử gửi cảnh báo. Tương tự, có lịch backup không chứng minh dữ liệu có thể khôi phục; nhóm cần kết quả restore test và thời gian thực tế để đối chiếu với RTO/RPO.

Một bằng chứng hữu ích thường có các đặc điểm:

- **Liên quan trực tiếp:** chứng minh một yêu cầu vận hành cụ thể, thay vì chỉ cho thấy nhóm đã tạo ra một tài liệu.
- **Có thể xác minh:** người rà soát có thể mở dashboard, xem kết quả kiểm thử, kiểm tra cấu hình hoặc quan sát một lần diễn tập.
- **Cập nhật:** phản ánh phiên bản, môi trường và cấu hình sắp triển khai. Bằng chứng cũ cần được đánh giá lại khi hệ thống đã thay đổi.
- **Có ngữ cảnh:** nêu phạm vi, điều kiện thử nghiệm, kết quả và giới hạn. Một bài kiểm thử tải không có thông tin về mức tải hoặc cấu hình không đủ để kết luận về capacity.
- **Có người sở hữu:** xác định ai duy trì bằng chứng và ai chịu trách nhiệm khi nó không còn đúng.

Khi chưa có bằng chứng, trạng thái phù hợp là “chưa xác minh” hoặc “còn thiếu”, không phải mặc định đạt. Nhóm có thể chấp nhận một rủi ro còn lại trong một số trường hợp, nhưng cần ghi rõ tác động, biện pháp giảm thiểu, thời hạn và người có thẩm quyền chấp nhận.

## Thời điểm tổ chức ORR

Nên xem xét khả năng vận hành từ giai đoạn thiết kế, thay vì chờ đến sát ngày phát hành mới phát hiện thiếu runbook hoặc chưa có đội ngũ on-call. Các yêu cầu về SLI/SLO, logging, phân quyền, backup và rollback thường ảnh hưởng đến kiến trúc; xử lý chúng sớm sẽ ít tốn kém hơn.

Một cuộc rà soát chính thức thường diễn ra trước lần triển khai production đầu tiên. Nhóm cũng nên đánh giá lại khi có thay đổi làm tăng hoặc thay đổi đáng kể rủi ro, chẳng hạn:

- Chuyển nền tảng, thay đổi kiến trúc hoặc thay một dependency quan trọng.
- Tăng mạnh lưu lượng, mở rộng phạm vi người dùng hoặc đưa vào một luồng nghiệp vụ trọng yếu.
- Thay đổi cách lưu trữ, xử lý hoặc khôi phục dữ liệu.
- Thay đổi mô hình trực, quyền sở hữu, tuyến hỗ trợ hoặc nhà cung cấp vận hành.
- Sau một sự cố nghiêm trọng cho thấy giả định về khả năng phát hiện, phản ứng hoặc phục hồi không còn đúng.

ORR không nhất thiết phải là một cuộc họp lớn cho mọi lần phát hành. Với thay đổi nhỏ, nhóm có thể dùng quy trình rà soát nhẹ hơn nếu rủi ro thấp và bằng chứng hiện có vẫn phù hợp. Điều quan trọng là có lý do rõ ràng cho mức độ rà soát được chọn.

## Quy trình tổ chức một cuộc ORR

### 1. Xác định phạm vi và mức độ quan trọng

Làm rõ dịch vụ nào được đánh giá, phiên bản hoặc thay đổi nào sắp triển khai, người dùng và dữ liệu nào bị ảnh hưởng, cùng các dependency quan trọng. Thống nhất mức độ quan trọng của dịch vụ và mục tiêu vận hành liên quan. Nếu ranh giới dịch vụ hoặc chủ sở hữu chưa rõ, đó đã là một phát hiện cần xử lý.

### 2. Thu thập bằng chứng trước buổi rà soát

Service owner phối hợp với các nhóm phát triển, nền tảng, SRE/operations và bảo mật để tập hợp tài liệu và kết quả kiểm chứng. Nên cung cấp đường dẫn trực tiếp đến dashboard, runbook, kết quả kiểm thử và cấu hình liên quan. Người tham gia cần có thời gian xem trước để buổi ORR tập trung vào các câu hỏi, điểm thiếu và rủi ro thay vì đọc tài liệu lần đầu.

### 3. Đánh giá theo kịch bản vận hành

Không chỉ hỏi “đã có chưa”, hãy đặt câu hỏi “điều gì xảy ra nếu…”. Ví dụ:

- Nếu tỷ lệ lỗi tăng đột ngột sau phát hành, ai nhận cảnh báo và dashboard nào giúp khoanh vùng?
- Nếu database hết kết nối, dịch vụ suy giảm như thế nào và nhóm có thể giảm tác động ra sao?
- Nếu một dependency bên ngoài ngừng hoạt động, có timeout, retry, circuit breaker hoặc degraded mode phù hợp không?
- Nếu cần quay lui phiên bản, thay đổi schema dữ liệu có tương thích với phiên bản cũ không?
- Nếu vùng triển khai chính gặp sự cố, quy trình khôi phục có đáp ứng RTO/RPO đã thống nhất không?

Với các kịch bản quan trọng, nhóm nên diễn tập hoặc kiểm thử trong môi trường phù hợp. Tabletop exercise giúp xác minh vai trò và luồng phối hợp; thử nghiệm kỹ thuật giúp kiểm chứng hành vi thực tế của hệ thống. Một buổi thảo luận không thể thay thế các kiểm thử cần thiết.

### 4. Ghi nhận phát hiện và kế hoạch xử lý

Mỗi phát hiện nên mô tả điều kiện quan sát được, rủi ro đối với người dùng hoặc hoạt động vận hành, mức độ nghiêm trọng, biện pháp khắc phục, người phụ trách và thời hạn. Phân biệt lỗi chặn triển khai với vấn đề có thể chấp nhận tạm thời. Nếu có biện pháp giảm thiểu, cần nêu cách kiểm tra biện pháp đó có hiệu quả.

Một bản ghi phát hiện ngắn gọn có thể theo mẫu:

| Trường | Nội dung cần ghi |
|---|---|
| Phát hiện | Điều gì chưa đạt hoặc chưa được xác minh? |
| Bằng chứng | Liên kết, kết quả kiểm thử hoặc quan sát hỗ trợ nhận định |
| Tác động | Người dùng, dữ liệu hoặc hoạt động nào có thể bị ảnh hưởng? |
| Mức độ | Critical, High, Medium hoặc Low theo thang phân loại của tổ chức |
| Hành động | Khắc phục hoặc biện pháp giảm thiểu cụ thể |
| Chủ sở hữu và hạn xử lý | Một người/đội chịu trách nhiệm và thời điểm cần hoàn tất |
| Trạng thái quyết định | Chặn triển khai, chấp nhận có điều kiện hoặc đã đóng |

### 5. Đưa ra quyết định và theo dõi sau quyết định

Người có thẩm quyền cùng service owner xem xét bằng chứng và các rủi ro còn lại để quyết định. Quyết định cần được ghi lại cùng phạm vi, phiên bản, người tham gia, điều kiện và các ngoại lệ đã chấp nhận. Những điều kiện được chấp nhận phải có cơ chế theo dõi để không bị quên sau khi phát hành.

## Vai trò của các bên tham gia

ORR là trách nhiệm phối hợp. Một cá nhân hoặc một nhóm có thể điều phối cuộc rà soát, nhưng không thể thay mọi bên xác nhận các năng lực thuộc phạm vi của họ.

| Vai trò | Trách nhiệm trong ORR |
|---|---|
| Service owner | Chịu trách nhiệm tổng thể về mức sẵn sàng, phạm vi dịch vụ, rủi ro còn lại và kế hoạch xử lý |
| Nhóm phát triển | Cung cấp hiểu biết về thiết kế, dependency, hành vi lỗi, kiểm thử, phát hành và rollback |
| SRE / Platform / Operations | Rà soát SLI/SLO, observability, capacity, độ bền, cảnh báo, runbook và khả năng hỗ trợ |
| On-call / Incident responder | Xác nhận tuyến nhận cảnh báo, quyền truy cập, quy trình escalation và khả năng thực thi hướng dẫn khi có sự cố |
| Security / Privacy | Xem xét các kiểm soát bảo mật, quyền truy cập, bí mật và yêu cầu bảo vệ dữ liệu thuộc phạm vi liên quan |
| Product / Business owner | Làm rõ mức ảnh hưởng đến người dùng, ưu tiên nghiệp vụ và mức rủi ro có thể chấp nhận |
| Người phê duyệt triển khai | Đưa ra quyết định theo thẩm quyền và xác nhận việc chấp nhận rủi ro nếu có |

Ở đội ngũ nhỏ, một người có thể đảm nhiệm nhiều vai trò. Dù vậy, trách nhiệm phải được nêu rõ để khi xảy ra sự cố không có khoảng trống giữa “người xây dựng” và “người vận hành”.

## Ba kết quả quyết định thường gặp

| Quyết định | Ý nghĩa | Điều kiện đi kèm |
|---|---|---|
| **Go** | Bằng chứng cho thấy các yêu cầu vận hành quan trọng đã được đáp ứng; có thể triển khai trong phạm vi đã rà soát. | Các phát hiện quan trọng đã đóng hoặc được xử lý theo quy trình chấp nhận rủi ro của tổ chức. |
| **Conditional Go** | Có thể triển khai khi một số điều kiện và biện pháp giảm thiểu cụ thể được đáp ứng. | Mỗi điều kiện có chủ sở hữu, thời hạn, cách xác minh, phương án giảm thiểu và người chấp nhận rủi ro. Cần nêu rõ điều kiện nào phải hoàn tất trước triển khai và điều kiện nào được theo dõi sau triển khai. |
| **No-Go** | Rủi ro hiện tại vượt mức có thể chấp nhận hoặc thiếu năng lực thiết yếu để vận hành an toàn. | Dừng triển khai cho đến khi các vấn đề chặn được khắc phục và đánh giá lại bằng chứng. |

Các dấu hiệu thường dẫn đến No-Go gồm chưa xác định được chủ sở hữu hoặc tuyến trực, không có cách phát hiện sự cố ảnh hưởng nghiêm trọng đến người dùng, không thể quay lui một thay đổi nguy hiểm, chưa chứng minh được khả năng khôi phục dữ liệu quan trọng, hoặc còn rủi ro bảo mật nghiêm trọng chưa được xử lý. Ngưỡng quyết định cụ thể phải theo chính sách và mức độ quan trọng của tổ chức.

Conditional Go không nên trở thành cách hợp thức hóa mọi thiếu sót. Chỉ dùng khi rủi ro được hiểu rõ, có biện pháp giảm thiểu thực tế và người có thẩm quyền chấp nhận. Nếu điều kiện không có chủ sở hữu, không có hạn xử lý hoặc không thể xác minh, quyết định đó không tạo ra sự kiểm soát có ý nghĩa.

Không nên gộp mọi tiêu chí thành một điểm số duy nhất rồi coi điểm cao là đủ điều kiện triển khai. Một số thiếu sót có thể là rủi ro chặn tuyệt đối dù phần còn lại đạt tốt. Cần xem xét tính chất và tác động của từng phát hiện, đặc biệt với dữ liệu, bảo mật, khả năng phát hiện và phục hồi.

## Ví dụ: rà soát một dịch vụ xử lý đơn hàng

Giả sử nhóm chuẩn bị đưa dịch vụ xử lý đơn hàng vào production. Nhóm không chỉ xác nhận API trả về kết quả đúng trong kiểm thử chức năng mà còn cần chứng minh cách dịch vụ được hỗ trợ khi lưu lượng tăng hoặc dependency gặp lỗi.

Trong ORR, nhóm có thể đưa ra các bằng chứng sau:

- **Quyền sở hữu:** service catalog ghi rõ đội ngũ phụ trách; lịch on-call và tuyến escalation đã được kiểm tra.
- **Độ tin cậy:** SLI theo dõi tỷ lệ tạo đơn thành công và độ trễ của luồng xử lý; SLO được thống nhất với product owner.
- **Quan sát:** dashboard hiển thị request rate, error rate, latency, saturation và lỗi từ các dependency quan trọng.
- **Cảnh báo:** nhóm kích hoạt thử một điều kiện cảnh báo để xác nhận thông báo đến đúng kênh và người trực có thể tiếp nhận.
- **Năng lực:** kết quả load test thể hiện hành vi ở mức tải dự kiến; giới hạn kết nối và tài nguyên của database đã được xem xét.
- **Phục hồi:** nhóm thực hiện restore test và ghi nhận thời gian; quy trình failover hoặc khôi phục được kiểm tra theo mục tiêu đã thống nhất.
- **Thay đổi:** nhóm thử quy trình rollback, bao gồm tính tương thích giữa phiên bản ứng dụng và schema dữ liệu.
- **Ứng phó sự cố:** runbook mô tả cách xử lý khi database không nhận kết nối và cách chuyển cấp khi lỗi kéo dài.

Giả sử buổi rà soát phát hiện cảnh báo lỗi tạo đơn đã có nhưng chưa được thử nghiệm đầu-cuối. Nhóm cần xác minh điều kiện kích hoạt, tuyến gửi và khả năng người trực nhận biết mức độ ảnh hưởng. Nếu đây là tín hiệu thiết yếu để phát hiện gián đoạn luồng nghiệp vụ, phát hiện này có thể chặn triển khai cho đến khi được kiểm chứng. Sau khi nhóm hoàn tất kiểm thử và cập nhật bằng chứng, người phê duyệt có thể xem xét lại quyết định.

Ví dụ này cho thấy ORR đánh giá khả năng vận hành thực tế của toàn bộ dịch vụ và đội ngũ hỗ trợ. Nó không chỉ đánh giá một thành phần riêng lẻ hay sự tồn tại của tài liệu.

## Những sai lầm thường gặp

- **Biến ORR thành thủ tục checkbox:** các mục được đánh dấu hoàn thành mà không kiểm tra kết quả hoặc tính hiệu lực của bằng chứng.
- **Tổ chức quá muộn:** những vấn đề kiến trúc như thiếu telemetry, không có khả năng rollback hoặc chưa thiết kế backup chỉ được phát hiện sát ngày phát hành.
- **Không có người chịu trách nhiệm:** phát hiện được ghi lại nhưng không có owner hoặc hạn xử lý, khiến chúng biến mất sau cuộc họp.
- **Nhầm lẫn giữa có tài liệu và có năng lực:** runbook chưa từng được thực hiện, backup chưa từng restore, cảnh báo chưa từng được kiểm tra.
- **Bỏ qua dependency:** chỉ đánh giá ứng dụng chính mà không xem xét database, hàng đợi, dịch vụ định danh, nhà cung cấp hoặc quota.
- **Dùng một điểm số tổng hợp để che rủi ro nghiêm trọng:** nhiều tiêu chí tốt không bù được một thiếu sót có thể gây mất dữ liệu hoặc không thể khôi phục.
- **Không xem xét lại sau thay đổi:** bằng chứng từng đúng nhưng kiến trúc, lưu lượng, quyền sở hữu hoặc quy trình hỗ trợ đã thay đổi.

## Duy trì giá trị của ORR sau khi triển khai

Quyết định Go chỉ xác nhận mức sẵn sàng trong phạm vi và thời điểm đã đánh giá. Sau triển khai, nhóm vẫn cần theo dõi các SLI/SLO, kiểm tra cảnh báo, quan sát lỗi và xác minh các điều kiện Conditional Go đã được đóng. Các đợt phát hành lớn, thay đổi dependency và sự cố thực tế có thể làm thay đổi kết luận trước đó.

Tổ chức có thể đánh giá hiệu quả của ORR bằng những tín hiệu như tỷ lệ dịch vụ quan trọng có owner và tuyến trực rõ ràng, tỷ lệ phát hiện nghiêm trọng được đóng đúng hạn, tỷ lệ cảnh báo thiết yếu đã được kiểm thử, kết quả restore/rollback exercise và các sự cố sau triển khai có nguyên nhân từ thiếu chuẩn bị vận hành. Các chỉ số này giúp cải thiện quy trình, nhưng không nên trở thành mục tiêu hình thức để chạy theo số lượng cuộc rà soát.

Một hồ sơ ORR tối thiểu nên lưu lại tên dịch vụ và phiên bản được đánh giá, phạm vi, ngày rà soát, người tham gia, liên kết bằng chứng, các phát hiện, quyết định, người chấp nhận rủi ro và thời hạn xử lý. Hồ sơ cần được cập nhật khi điều kiện đã thay đổi để đội ngũ vận hành có thể dựa vào đó trong các lần phát hành và điều tra sự cố tiếp theo.

ORR có giá trị khi nó giúp tổ chức trả lời bằng bằng chứng rằng dịch vụ đã có người chịu trách nhiệm, có mục tiêu độ tin cậy rõ ràng, có thể phát hiện và ứng phó với vấn đề, đồng thời có phương án phục hồi phù hợp với tác động đối với người dùng. Khi những năng lực đó được xác minh và rủi ro còn lại được quản lý minh bạch, quyết định đưa dịch vụ vào production sẽ có cơ sở vững chắc hơn.
