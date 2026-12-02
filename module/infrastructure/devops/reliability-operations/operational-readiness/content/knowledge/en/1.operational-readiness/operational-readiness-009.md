# Bản đồ thuật ngữ và lộ trình học theo vòng đời dịch vụ

Operational Readiness là năng lực chuẩn bị cho một dịch vụ được triển khai, tiếp nhận và vận hành an toàn trong môi trường production. Một dịch vụ có thể chạy đúng chức năng trong môi trường kiểm thử nhưng vẫn chưa sẵn sàng vận hành nếu chưa rõ ai chịu trách nhiệm, chưa biết thế nào là hoạt động bình thường, không phát hiện được suy giảm, không có hướng dẫn xử lý sự cố hoặc không đủ năng lực đáp ứng tải thực tế.

Trong module **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, các khái niệm về quyền sở hữu, mục tiêu độ tin cậy, năng lực hệ thống, quan sát, cảnh báo, runbook và ứng phó sự cố được kết nối thành một quy trình xuyên suốt vòng đời dịch vụ. Bài học này cung cấp bản đồ thuật ngữ và thứ tự học để người học biết mỗi khái niệm giải quyết câu hỏi nào, cần bằng chứng gì và liên hệ ra sao với quyết định đưa dịch vụ vào production.

## 1. Operational Readiness nằm ở đâu trong vòng đời dịch vụ?

Vòng đời dịch vụ bắt đầu từ lúc xác định nhu cầu và người sở hữu, đi qua thiết kế, xây dựng, kiểm thử, chuẩn bị phát hành, vận hành, cải tiến và cuối cùng là ngừng dịch vụ. Operational Readiness không phải một công việc chỉ làm vào ngày triển khai. Các quyết định vận hành cần được đưa vào từ giai đoạn thiết kế, được kiểm chứng trước production và được cập nhật khi dịch vụ thay đổi.

```mermaid
flowchart LR
    A[Khởi tạo dịch vụ] --> B[Thiết kế và xác định SLO]
    B --> C[Xây dựng và tích hợp quan sát]
    C --> D[Kiểm thử tải, lỗi và khôi phục]
    D --> E[Operational Readiness Review]
    E -->|Đủ bằng chứng| F[Triển khai và bàn giao]
    E -->|Thiếu kiểm soát trọng yếu| D
    F --> G[Vận hành và ứng phó sự cố]
    G --> H[Đánh giá, cải tiến và thay đổi]
    H --> B
    H --> I[Ngừng dịch vụ có kiểm soát]
```

Ở giai đoạn đầu, nhóm phải xác định dịch vụ làm gì, phục vụ ai, mức độ ảnh hưởng khi gián đoạn và ai chịu trách nhiệm. Khi thiết kế, nhóm chuyển kỳ vọng của người dùng thành các chỉ số và mục tiêu có thể đo lường. Trong lúc xây dựng, nhóm bổ sung telemetry, dashboard, cảnh báo, cơ chế phục hồi và hướng dẫn thao tác. Trước khi phát hành, Operational Readiness Review (ORR) kiểm tra các bằng chứng đó và làm rõ những rủi ro còn lại. Sau triển khai, dữ liệu thực tế và sự cố tiếp tục phản hồi vào thiết kế, SLO và quy trình vận hành.

### Operational Readiness và ORR

**Operational Readiness** là trạng thái mà dịch vụ và đội ngũ liên quan có đủ năng lực để vận hành dịch vụ trong điều kiện dự kiến, nhận biết khi dịch vụ suy giảm, xử lý sự cố và phục hồi theo mức độ dịch vụ đã cam kết.

**Operational Readiness Review (ORR)** là hoạt động đánh giá có cấu trúc để kiểm tra trạng thái đó. ORR tập trung vào bằng chứng: chủ sở hữu đã được xác định chưa, chỉ số có đo được không, cảnh báo có dẫn đến hành động cụ thể không, runbook có thể thực hiện được không, tải và kịch bản lỗi đã được kiểm chứng chưa. ORR có thể là một phần của Production Readiness Review (PRR); tên gọi và phạm vi của các buổi review thay đổi theo tổ chức.

ORR không tự động đồng nghĩa với quyết định phát hành. Người có thẩm quyền triển khai vẫn cần cân nhắc mức độ rủi ro, tác động kinh doanh, các phụ thuộc và những ngoại lệ đã được chấp nhận. Một kết quả review tốt phải ghi rõ bằng chứng, kết luận, người chịu trách nhiệm cho hành động còn mở và điều kiện để tiếp tục.

## 2. Bản đồ thuật ngữ theo nhóm năng lực

Các thuật ngữ dưới đây được nhóm theo câu hỏi vận hành mà chúng trả lời. Một số tổ chức có thể dùng tên gọi hoặc ngưỡng khác nhau; điều cần giữ nhất quán là định nghĩa, cách đo, người chịu trách nhiệm và hành động tương ứng.

### 2.1. Danh tính dịch vụ và quyền sở hữu

| Thuật ngữ | Ý nghĩa | Câu hỏi cần trả lời hoặc bằng chứng thường gặp |
|---|---|---|
| **Service / dịch vụ** | Một năng lực phần mềm được cung cấp cho người dùng hoặc dịch vụ khác, có ranh giới và hành vi vận hành xác định. | Dịch vụ làm gì, giao diện nào được cung cấp, phụ thuộc vào hệ thống nào? |
| **Service owner** | Cá nhân hoặc vai trò chịu trách nhiệm cuối cùng về sức khỏe, ưu tiên và vòng đời của dịch vụ. | Có tên người/nhóm chịu trách nhiệm, kênh liên hệ và người thay thế không? |
| **Operational owner** | Nhóm hoặc vai trò điều phối công việc vận hành hằng ngày; có thể trùng hoặc khác service owner. | Ai theo dõi dashboard, xử lý cảnh báo và duy trì tài liệu? |
| **On-call** | Cơ chế phân công người trực để tiếp nhận và phản hồi cảnh báo ngoài giờ hoặc theo lịch trực. | Lịch trực có hiệu lực, có người dự phòng và cách bàn giao ca không? |
| **Service catalog** | Danh mục ghi nhận dịch vụ, chủ sở hữu, mức độ quan trọng, giao diện và thông tin vận hành. | Thông tin dịch vụ có thể tìm thấy và cập nhật tại một nơi được thống nhất không? |
| **Dependency map** | Bản đồ các thành phần, dịch vụ, nhà cung cấp hoặc dữ liệu mà dịch vụ phụ thuộc. | Khi một phụ thuộc lỗi, tác động lan truyền đến chức năng nào? |
| **Service criticality** | Mức độ quan trọng của dịch vụ dựa trên ảnh hưởng đến người dùng, doanh thu, hoạt động hoặc nghĩa vụ của tổ chức. | Mức độ ưu tiên ứng phó, yêu cầu phục hồi và quy trình phê duyệt có tương xứng với tác động không? |

Quyền sở hữu phải có ý nghĩa thực tế. Một trường `owner` trong danh mục không đủ nếu người được ghi tên không có quyền điều phối, không có kênh liên hệ hoặc không biết mình phải quyết định điều gì. Với dịch vụ có nhiều nhóm cùng tham gia, cần phân định trách nhiệm giữa nhóm phát triển, nhóm nền tảng, nhóm vận hành và bên cung cấp phụ thuộc.

### 2.2. Đo lường độ tin cậy và cam kết dịch vụ

| Thuật ngữ | Ý nghĩa | Cách phân biệt |
|---|---|---|
| **SLI (Service Level Indicator)** | Chỉ số đo một khía cạnh chất lượng dịch vụ mà người dùng cảm nhận được. | Là phép đo, ví dụ tỷ lệ yêu cầu hợp lệ thành công hoặc phân vị độ trễ. |
| **SLO (Service Level Objective)** | Mục tiêu nội bộ cho một SLI trong một khoảng thời gian xác định. | Là mục tiêu, ví dụ 99,9% yêu cầu hợp lệ thành công trong cửa sổ 30 ngày. |
| **SLA (Service Level Agreement)** | Thỏa thuận dịch vụ với khách hàng hoặc bên liên quan, có thể kèm nghĩa vụ và hệ quả khi không đạt. | Là cam kết/thỏa thuận; không nên xem SLA và SLO là hai tên gọi cho cùng một thứ. |
| **Error budget** | Phần sai lỗi được phép theo SLO trong một cửa sổ đo. | Nếu SLO khả dụng là 99,9%, ngân sách sai lỗi lý thuyết là 0,1% số cơ hội đo trong cửa sổ đó. |
| **Availability** | Mức độ dịch vụ có thể thực hiện chức năng cần thiết khi được yêu cầu. | Phải định nghĩa yêu cầu nào được tính, thế nào là thành công và cửa sổ đo. |
| **Latency** | Thời gian xử lý hoặc phản hồi yêu cầu. | Nên xem phân bố và các phân vị như p50, p95, p99 thay vì chỉ nhìn trung bình. |
| **Traffic** | Lượng yêu cầu hoặc khối lượng công việc đi qua dịch vụ. | Giúp hiểu tải hiện tại, đỉnh tải và xu hướng tăng trưởng. |
| **Errors** | Yêu cầu hoặc tác vụ thất bại theo định nghĩa của dịch vụ. | Cần phân biệt lỗi người dùng, lỗi phụ thuộc và lỗi nội bộ để chọn hành động phù hợp. |
| **Saturation** | Mức độ tài nguyên hoặc hàng đợi tiến gần giới hạn phục vụ. | Có thể thể hiện qua CPU, bộ nhớ, kết nối, thread pool, dung lượng hàng đợi hoặc giới hạn dịch vụ phụ thuộc. |

SLI tốt phản ánh điều người dùng quan tâm. Ví dụ, số tiến trình còn sống không chứng minh rằng người dùng có thể hoàn tất thanh toán. Một SLI hữu ích có thể đo tỷ lệ giao dịch thanh toán hợp lệ hoàn tất thành công trong một khoảng thời gian. SLO biến phép đo đó thành mục tiêu có thể quản lý. SLA có thể sử dụng cùng một loại chỉ số nhưng thuộc thỏa thuận với khách hàng và có phạm vi, cách tính, ngoại lệ riêng.

Error budget giúp nhóm cân bằng tốc độ thay đổi và độ tin cậy. Khi ngân sách còn dồi dào, nhóm có thể tiếp tục thử nghiệm trong giới hạn đã thống nhất. Khi ngân sách cạn hoặc tốc độ tiêu thụ tăng bất thường, nhóm có thể giảm rủi ro phát hành và ưu tiên khắc phục độ tin cậy. Quy tắc sử dụng ngân sách phải được tổ chức thống nhất; không có một chính sách duy nhất phù hợp với mọi dịch vụ.

### 2.3. Quan sát và cảnh báo

| Thuật ngữ | Ý nghĩa | Vai trò trong vận hành |
|---|---|---|
| **Observability / khả năng quan sát** | Khả năng suy luận trạng thái nội bộ của hệ thống từ dữ liệu mà hệ thống phát ra. | Giúp đội vận hành trả lời điều gì đang xảy ra và vì sao. |
| **Telemetry** | Dữ liệu được phát ra để quan sát, thường gồm metrics, logs và traces. | Cung cấp bằng chứng cho dashboard, cảnh báo và điều tra sự cố. |
| **Metrics** | Các phép đo dạng số theo thời gian. | Theo dõi xu hướng, tỷ lệ lỗi, độ trễ và mức sử dụng tài nguyên. |
| **Logs** | Bản ghi sự kiện hoặc thông điệp có ngữ cảnh. | Giúp tìm hiểu một yêu cầu hoặc thành phần đã làm gì. |
| **Traces** | Dấu vết của một yêu cầu đi qua nhiều thành phần. | Giúp xác định chặng gây chậm hoặc lỗi trong luồng phân tán. |
| **Dashboard** | Màn hình tập hợp các chỉ số và trạng thái quan trọng. | Cung cấp góc nhìn nhanh cho người trực và người ra quyết định. |
| **Alert** | Thông báo khi một điều kiện hoặc triệu chứng cần được chú ý. | Phải chỉ rõ mức độ, người nhận, ý nghĩa và bước xử lý tiếp theo. |
| **Alert fatigue** | Tình trạng người trực bị quá tải bởi cảnh báo nhiễu, lặp lại hoặc không cần hành động. | Là dấu hiệu cần điều chỉnh ngưỡng, nhóm cảnh báo hoặc cơ chế định tuyến. |

Metrics, logs và traces bổ sung cho nhau. Metrics thường giúp phát hiện xu hướng hoặc triệu chứng; logs cung cấp chi tiết sự kiện; traces cho thấy đường đi của một yêu cầu qua các thành phần. Không cần thu thập mọi dữ liệu ở mức tối đa: cần chọn dữ liệu có ích cho mục tiêu độ tin cậy, điều tra sự cố và kiểm soát chi phí, đồng thời tránh ghi dữ liệu nhạy cảm không cần thiết.

Một cảnh báo tốt thường hướng đến triệu chứng có tác động hoặc nguy cơ sắp tác động đến người dùng, có người nhận rõ ràng và có hành động tiếp theo. Cảnh báo “CPU trên 80%” có thể hữu ích trong một số tình huống, nhưng tự nó chưa nói rõ người dùng đang bị ảnh hưởng hay người trực cần làm gì. Ngưỡng cảnh báo cần được kiểm chứng với tải và hành vi thực tế của dịch vụ.

### 2.4. Năng lực, khả năng chịu lỗi và phục hồi

| Thuật ngữ | Ý nghĩa | Bằng chứng cần xem xét |
|---|---|---|
| **Capacity planning** | Dự báo tài nguyên cần thiết theo tải hiện tại, tăng trưởng và các kịch bản đỉnh. | Dự báo tải, giới hạn tài nguyên, headroom và kế hoạch mở rộng. |
| **Headroom** | Phần năng lực dự phòng trước khi chạm giới hạn phục vụ. | Mức dự phòng dưới tải thường ngày và tải đỉnh đã dự kiến. |
| **Load test** | Kiểm tra hệ thống ở mức tải dự kiến hoặc tải mục tiêu. | Thông lượng, độ trễ, lỗi và tài nguyên ở các mức tải đã thử. |
| **Stress test** | Đẩy hệ thống vượt mức tải dự kiến để tìm giới hạn và cách suy giảm. | Điểm bão hòa, hành vi khi quá tải và khả năng phục hồi sau thử nghiệm. |
| **Soak test** | Duy trì tải trong thời gian dài để phát hiện vấn đề tích lũy. | Rò rỉ bộ nhớ, suy giảm hiệu năng, hàng đợi tăng hoặc cạn tài nguyên. |
| **Autoscaling** | Tự động điều chỉnh số lượng hoặc kích thước tài nguyên theo tín hiệu tải. | Ngưỡng kích hoạt, thời gian mở rộng, giới hạn tối đa và hành vi khi tải giảm. |
| **Graceful degradation** | Duy trì chức năng cốt lõi khi một phần hệ thống hoặc phụ thuộc suy giảm. | Chức năng nào được ưu tiên, chức năng nào có thể tạm tắt hoặc giảm chất lượng. |
| **Failover** | Chuyển hoạt động sang thành phần hoặc vùng dự phòng khi thành phần chính gặp lỗi. | Kịch bản chuyển đổi, thời gian gián đoạn, tính nhất quán và kết quả diễn tập. |
| **Backup / restore** | Sao lưu dữ liệu và khôi phục dữ liệu từ bản sao lưu. | Bằng chứng khôi phục thử, phạm vi dữ liệu, thời gian và điểm dữ liệu có thể mất. |
| **RTO (Recovery Time Objective)** | Mục tiêu thời gian tối đa để khôi phục dịch vụ sau gián đoạn. | Thời gian phục hồi đã thống nhất và kết quả diễn tập. |
| **RPO (Recovery Point Objective)** | Mức mất dữ liệu tối đa có thể chấp nhận, thể hiện bằng khoảng thời gian dữ liệu. | Tần suất sao lưu/nhân bản và điểm khôi phục đạt được trong thử nghiệm. |

RTO và RPO trả lời hai câu hỏi khác nhau: cần khôi phục nhanh đến mức nào và có thể chấp nhận mất bao nhiêu dữ liệu. Có bản sao lưu chưa chứng minh được khả năng phục hồi; cần thực hiện khôi phục thử và đo kết quả. Tương tự, có cấu hình autoscaling chưa chứng minh hệ thống mở rộng đủ nhanh hoặc phụ thuộc bên dưới còn đủ năng lực.

### 2.5. Vận hành và ứng phó sự cố

| Thuật ngữ | Ý nghĩa | Cách sử dụng |
|---|---|---|
| **Runbook** | Hướng dẫn thao tác cho một tình huống vận hành hoặc một tác vụ lặp lại. | Nêu điều kiện bắt đầu, bước kiểm tra, lệnh/thao tác, kết quả mong đợi và cách quay lui. |
| **Playbook** | Hướng dẫn điều phối một quy trình hoặc tình huống rộng hơn, thường gồm vai trò và quyết định. | Hữu ích cho ứng phó sự cố, diễn tập hoặc phối hợp nhiều nhóm. |
| **Escalation** | Chuyển vấn đề đến cấp hỗ trợ hoặc nhóm có thẩm quyền/chuyên môn phù hợp. | Phải có điều kiện kích hoạt, kênh liên hệ và người tiếp nhận. |
| **Incident** | Sự kiện làm suy giảm hoặc đe dọa chất lượng dịch vụ cần được điều phối xử lý. | Ghi nhận tác động, thời điểm, người điều phối, hành động và trạng thái phục hồi. |
| **Severity** | Mức độ nghiêm trọng của sự cố dựa trên tác động và phạm vi. | Quyết định mức ưu tiên, nhịp cập nhật và mức huy động nguồn lực. |
| **MTTD** | Thời gian trung bình để phát hiện sự cố. | Cho biết hệ thống và quy trình nhận biết vấn đề nhanh đến đâu. |
| **MTTR** | Thời gian trung bình để khôi phục hoặc giải quyết sự cố; cách định nghĩa chữ R cần được thống nhất. | Dùng để theo dõi xu hướng phục hồi, không thay thế việc phân tích từng sự cố. |
| **Postmortem** | Phân tích sau sự cố nhằm hiểu nguyên nhân, yếu tố góp phần và cơ hội cải thiện. | Tập trung vào học hỏi, hành động có chủ sở hữu và theo dõi hoàn tất. |
| **Toil** | Công việc vận hành lặp lại, thủ công, có thể giảm bằng tự động hóa hoặc cải tiến hệ thống. | Theo dõi để giảm tải cho đội vận hành và hạn chế lỗi do thao tác. |
| **Rollback** | Đưa phiên bản hoặc cấu hình về trạng thái trước đó khi thay đổi gây vấn đề. | Cần biết điều kiện kích hoạt, cách thực hiện và giới hạn an toàn của việc quay lui. |

Runbook thường trả lời “thực hiện thao tác này như thế nào?”, còn playbook thường trả lời “điều phối tình huống này ra sao?”. Hai tài liệu có thể liên kết với nhau. Một playbook xử lý sự cố thanh toán có thể chỉ định incident commander, kênh liên lạc và điều kiện nâng severity, đồng thời liên kết đến runbook kiểm tra hàng đợi hoặc chuyển sang nhà cung cấp dự phòng.

### 2.6. Đánh giá mức sẵn sàng và bàn giao

| Thuật ngữ | Ý nghĩa | Ý nghĩa trong ORR |
|---|---|---|
| **Readiness criteria** | Các điều kiện phải đạt trước khi chuyển sang giai đoạn tiếp theo. | Tạo tiêu chí đánh giá rõ ràng, có thể kiểm chứng. |
| **Evidence** | Tài liệu, kết quả đo, bản ghi thử nghiệm hoặc quan sát chứng minh một tiêu chí. | Giúp reviewer đánh giá dựa trên dữ kiện thay vì lời khẳng định. |
| **Gap / finding** | Khoảng trống hoặc phát hiện chưa đáp ứng tiêu chí. | Phải ghi tác động, mức độ, người xử lý và hạn hoàn thành. |
| **Risk acceptance** | Quyết định có thẩm quyền chấp nhận một rủi ro còn tồn tại trong điều kiện xác định. | Cần ghi rõ người chấp nhận, lý do, phạm vi, biện pháp giảm thiểu và thời hạn xem xét. |
| **Go / no-go** | Quyết định tiếp tục hoặc dừng một lần triển khai. | Dựa trên tiêu chí, bằng chứng, rủi ro và thẩm quyền đã thống nhất. |
| **Handover** | Bàn giao trách nhiệm, thông tin và quyền truy cập cần thiết cho đội tiếp nhận. | Xác nhận đội vận hành biết cách theo dõi, xử lý và liên hệ hỗ trợ. |
| **Hypercare** | Giai đoạn hỗ trợ tăng cường sau khi phát hành. | Theo dõi sát các chỉ số, phản hồi và vấn đề mới phát sinh trong khoảng thời gian đã định. |

Một finding không nên chỉ có trạng thái “open”. Nó cần mô tả vấn đề, ảnh hưởng nếu không xử lý, hành động khắc phục, người chịu trách nhiệm, hạn hoàn thành và điều kiện đóng. Nếu một rủi ro được chấp nhận để tiếp tục, quyết định đó cần có thẩm quyền phù hợp và được ghi nhận để xem xét lại.

## 3. Cách các khái niệm kết nối thành một chuỗi kiểm soát

Các thuật ngữ chỉ có giá trị khi tạo thành một chuỗi có thể vận hành. Ví dụ, SLO không hữu ích nếu không có SLI đo được; SLI không hữu ích nếu telemetry thiếu hoặc sai; cảnh báo không hữu ích nếu không có người nhận và runbook; runbook không hữu ích nếu chưa được kiểm tra hoặc người trực không có quyền thực hiện.

| Mắt xích | Câu hỏi kiểm soát | Bằng chứng có thể kiểm tra |
|---|---|---|
| Quyền sở hữu | Ai chịu trách nhiệm khi dịch vụ suy giảm? | Service catalog, owner, lịch on-call, kênh escalation. |
| Tác động và mục tiêu | Dịch vụ cần duy trì điều gì cho người dùng? | Phân tích tác động, SLI, SLO và định nghĩa cửa sổ đo. |
| Khả năng quan sát | Nhóm biết trạng thái dịch vụ bằng cách nào? | Metrics, logs, traces, dashboard và kiểm tra chất lượng dữ liệu. |
| Phát hiện | Ai được thông báo khi mục tiêu có nguy cơ bị vi phạm? | Quy tắc alert, kiểm thử định tuyến và lịch sử cảnh báo. |
| Chẩn đoán và xử lý | Người trực cần làm gì khi cảnh báo xảy ra? | Runbook/playbook đã thử, quyền truy cập và đường escalation. |
| Năng lực và phục hồi | Dịch vụ chịu được tải và lỗi dự kiến không? | Kết quả load/stress/soak test, diễn tập failover và restore. |
| Bàn giao | Đội tiếp nhận có thể tự vận hành không? | Biên bản bàn giao, xác nhận trách nhiệm, quyền truy cập và lịch hỗ trợ. |
| Học hỏi | Làm sao ngăn vấn đề lặp lại? | Postmortem, danh sách cải tiến, người phụ trách và trạng thái hành động. |

Khi một mắt xích thiếu, reviewer cần đánh giá ảnh hưởng của khoảng trống. Thiếu dashboard cho một chỉ số quan trọng có thể khiến nhóm không phát hiện được vi phạm SLO. Có cảnh báo nhưng không có người trực có thể khiến phát hiện không dẫn đến phản hồi. Có runbook nhưng chưa diễn tập có thể khiến hướng dẫn thất bại trong tình huống áp lực. ORR cần nhìn toàn chuỗi để xác định mức sẵn sàng thực tế.

## 4. Lộ trình học theo vòng đời dịch vụ

Thứ tự dưới đây giúp người học xây dựng kiến thức theo phụ thuộc tự nhiên giữa các năng lực. Có thể điều chỉnh độ sâu theo mức độ quan trọng và kiến trúc của từng dịch vụ.

### Chặng 1: Xác định dịch vụ, ranh giới và người chịu trách nhiệm

**Mục tiêu học:** hiểu dịch vụ cung cấp giá trị gì, phục vụ nhóm người dùng nào, phụ thuộc vào đâu và ai chịu trách nhiệm trong suốt vòng đời.

**Việc cần thực hành:** mô tả chức năng chính, giao diện, luồng dữ liệu, phụ thuộc quan trọng, mức độ ảnh hưởng khi gián đoạn; xác định service owner, operational owner, nhóm on-call và kênh escalation.

**Đầu ra:** hồ sơ dịch vụ trong service catalog, sơ đồ phụ thuộc, phân công trách nhiệm và thông tin liên hệ có thể sử dụng.

**Điều kiện chuyển chặng:** một người ngoài nhóm phát triển có thể xác định đúng chủ sở hữu và biết liên hệ ai khi dịch vụ gặp vấn đề.

### Chặng 2: Xác định chất lượng cần bảo vệ và mục tiêu đo lường

**Mục tiêu học:** chuyển yêu cầu của người dùng thành SLI và SLO có định nghĩa rõ ràng.

**Việc cần thực hành:** chọn các hành trình người dùng quan trọng; xác định thế nào là thành công, lỗi và độ trễ; chọn cửa sổ đo; đặt SLO có cơ sở; làm rõ SLA hoặc cam kết bên ngoài nếu có; xác định cách theo dõi error budget.

**Đầu ra:** danh sách SLI/SLO, công thức đo, nguồn dữ liệu, cửa sổ đánh giá, chủ sở hữu chỉ số và quy tắc hành động khi ngân sách sai lỗi giảm nhanh.

**Điều kiện chuyển chặng:** hai người độc lập có thể tính cùng một SLI từ cùng định nghĩa và hiểu kết quả đạt hay không đạt SLO.

### Chặng 3: Xây dựng khả năng quan sát và phát hiện vấn đề

**Mục tiêu học:** bảo đảm trạng thái dịch vụ có thể được theo dõi và vấn đề quan trọng có thể được phát hiện kịp thời.

**Việc cần thực hành:** chọn metrics, logs và traces phục vụ SLI/SLO; tạo dashboard cho người trực; thiết kế cảnh báo dựa trên triệu chứng và mức tác động; thử đường đi từ cảnh báo đến đúng người nhận; kiểm tra chất lượng dữ liệu và tránh đưa thông tin nhạy cảm không cần thiết vào log.

**Đầu ra:** dashboard, quy tắc cảnh báo, cấu hình định tuyến và ví dụ kiểm chứng cảnh báo hoạt động.

**Điều kiện chuyển chặng:** nhóm có thể tái hiện một tình huống suy giảm và xác nhận cảnh báo đến đúng người, với đủ ngữ cảnh để bắt đầu điều tra.

### Chặng 4: Kiểm chứng năng lực và khả năng phục hồi

**Mục tiêu học:** hiểu giới hạn của dịch vụ và cách hệ thống phản ứng khi tải tăng, phụ thuộc lỗi hoặc dữ liệu cần khôi phục.

**Việc cần thực hành:** dự báo tải, xác định headroom và giới hạn; chạy load test phù hợp; kiểm tra hành vi quá tải và thời gian phục hồi; xác minh autoscaling, rate limiting hoặc graceful degradation nếu có; thử failover, backup và restore theo yêu cầu RTO/RPO.

**Đầu ra:** kết quả thử nghiệm có bối cảnh và giới hạn rõ ràng, kế hoạch năng lực, các kịch bản lỗi đã diễn tập và hành động xử lý điểm yếu.

**Điều kiện chuyển chặng:** nhóm biết hệ thống chịu được tải nào, suy giảm ra sao khi vượt giới hạn và có thể khôi phục trong mục tiêu đã thống nhất hay không.

### Chặng 5: Chuẩn bị ứng phó và thực hiện ORR

**Mục tiêu học:** biến kiến thức về dịch vụ thành năng lực xử lý tình huống thực tế và bộ bằng chứng để đánh giá trước production.

**Việc cần thực hành:** viết và thử runbook; xác định severity, incident commander hoặc vai trò điều phối phù hợp; thiết lập playbook và escalation; diễn tập một số tình huống quan trọng; tập hợp bằng chứng theo readiness criteria; ghi finding, chủ sở hữu và hạn xử lý.

**Đầu ra:** bộ hồ sơ ORR, runbook/playbook, lịch on-call, biên bản diễn tập, danh sách rủi ro và quyết định review có thể truy vết.

**Điều kiện chuyển chặng:** reviewer có thể kiểm tra bằng chứng, hiểu rủi ro còn lại và xác định ai có thẩm quyền quyết định triển khai.

### Chặng 6: Triển khai, bàn giao và hỗ trợ tăng cường

**Mục tiêu học:** đưa dịch vụ vào production với trách nhiệm và phương án phản hồi đã được thống nhất.

**Việc cần thực hành:** xác nhận go/no-go; kiểm tra kế hoạch phát hành và rollback; bàn giao quyền truy cập, dashboard, cảnh báo, runbook và phụ thuộc; xác nhận đội vận hành tiếp nhận; theo dõi chỉ số và phản hồi trong giai đoạn hypercare.

**Đầu ra:** bản ghi quyết định phát hành, biên bản bàn giao, kế hoạch rollback, người trực và tiêu chí kết thúc hypercare.

**Điều kiện chuyển chặng:** đội tiếp nhận có thể theo dõi và xử lý các tình huống đã dự kiến, còn các vấn đề mới được ghi nhận và điều phối rõ ràng.

### Chặng 7: Vận hành, học từ sự cố và cải tiến

**Mục tiêu học:** duy trì mức sẵn sàng khi tải, kiến trúc, đội ngũ và phụ thuộc thay đổi.

**Việc cần thực hành:** theo dõi SLI/SLO và error budget; rà soát cảnh báo nhiễu; cập nhật runbook khi quy trình thay đổi; phân tích sự cố; theo dõi hành động postmortem; đánh giá capacity và diễn tập phục hồi định kỳ.

**Đầu ra:** báo cáo sức khỏe dịch vụ, backlog cải tiến có ưu tiên, tài liệu vận hành cập nhật và bằng chứng diễn tập mới nhất.

**Điều kiện duy trì:** thay đổi đáng kể về kiến trúc, tải, phụ thuộc, mức độ quan trọng hoặc quyền sở hữu phải kích hoạt việc xem xét lại các tiêu chí readiness liên quan.

### Chặng 8: Ngừng dịch vụ có kiểm soát

**Mục tiêu học:** kết thúc dịch vụ mà không làm mất dữ liệu, gây gián đoạn phụ thuộc hoặc để lại trách nhiệm vận hành mơ hồ.

**Việc cần thực hành:** xác định người dùng và hệ thống phụ thuộc cần di chuyển; lập kế hoạch lưu trữ hoặc xóa dữ liệu theo chính sách; thu hồi quyền và tài nguyên; tắt cảnh báo, lịch trực và hạ tầng liên quan sau khi xác nhận không còn lưu lượng; cập nhật service catalog.

**Đầu ra:** kế hoạch ngừng dịch vụ, xác nhận di chuyển/phụ thuộc, hồ sơ dữ liệu, biên bản thu hồi tài nguyên và trạng thái dịch vụ đã đóng.

**Điều kiện hoàn tất:** không còn người dùng hoặc phụ thuộc chưa được xử lý, dữ liệu được quản lý theo yêu cầu và trách nhiệm vận hành đã được kết thúc rõ ràng.

## 5. Ví dụ xuyên suốt: dịch vụ thanh toán trong hệ thống thương mại điện tử

Giả sử một hệ thống thương mại điện tử có dịch vụ `checkout` tiếp nhận đơn hàng và phối hợp với dịch vụ thanh toán, kho hàng và cơ sở dữ liệu đơn hàng. Một lần triển khai có thể chạy qua kiểm thử chức năng nhưng vẫn chưa đủ điều kiện production nếu chưa xác định được ai xử lý lỗi thanh toán hoặc hệ thống không biết giao dịch nào đã được ghi nhận.

| Năng lực | Cách áp dụng cho `checkout` | Bằng chứng có thể đưa vào ORR |
|---|---|---|
| Ownership | Nhóm Commerce chịu trách nhiệm dịch vụ; nhóm Payments sở hữu cổng thanh toán; có lịch trực và escalation liên nhóm. | Hồ sơ dịch vụ, sơ đồ phụ thuộc, lịch on-call và danh bạ escalation. |
| SLI/SLO | Đo tỷ lệ yêu cầu checkout hợp lệ hoàn tất thành công và độ trễ của hành trình checkout. | Định nghĩa truy vấn, nguồn metrics, cửa sổ đo và mục tiêu đã được phê duyệt. |
| Observability | Theo dõi số checkout, tỷ lệ lỗi, p95 latency, lỗi từ nhà cung cấp và trạng thái hàng đợi. | Dashboard, mẫu trace xuyên dịch vụ và kiểm tra dữ liệu. |
| Alerting | Cảnh báo khi tỷ lệ checkout thất bại hoặc độ trễ vượt điều kiện đã xác định; gửi đến người trực phù hợp. | Cấu hình cảnh báo, thử nghiệm định tuyến và hướng dẫn xử lý. |
| Capacity | Kiểm thử tải ở các đợt cao điểm dự kiến; xác minh giới hạn kết nối đến cơ sở dữ liệu và nhà cung cấp. | Kết quả load test, mức headroom, giới hạn và kế hoạch mở rộng. |
| Resilience | Xác định cách xử lý khi nhà cung cấp thanh toán chậm hoặc không phản hồi; tránh tạo đơn/giao dịch trùng khi retry. | Kịch bản lỗi, kết quả thử nghiệm retry/idempotency và hướng dẫn phục hồi. |
| Incident response | Có playbook cho sự cố thanh toán diện rộng và runbook kiểm tra giao dịch bị treo. | Biên bản diễn tập, runbook đã thử và phân công vai trò. |
| Handover | Nhóm vận hành biết xem dashboard, xác định tác động và gọi đúng nhóm phụ thuộc. | Biên bản bàn giao, quyền truy cập và xác nhận của đội tiếp nhận. |

Các mục tiêu số trong một ORR phải được lấy từ yêu cầu và dữ liệu của dịch vụ. Ví dụ minh họa, nhóm có thể đặt SLO 99,9% cho tỷ lệ yêu cầu checkout hợp lệ thành công trong 30 ngày và một mục tiêu p95 latency phù hợp với hành trình người dùng. Đây không phải ngưỡng mặc định cho mọi hệ thống. Nhóm phải định nghĩa cách loại trừ yêu cầu không hợp lệ, cách xử lý timeout từ nhà cung cấp và cách tránh tính một giao dịch retry thành nhiều giao dịch độc lập.

Nếu thử nghiệm cho thấy checkout đạt SLO trong tải thông thường nhưng hàng đợi tăng không giới hạn khi nhà cung cấp thanh toán chậm, ORR cần ghi nhận đây là rủi ro về khả năng chịu lỗi. Nhóm có thể cần giới hạn hàng đợi, đặt timeout, kiểm soát retry, cung cấp trạng thái giao dịch rõ ràng hoặc bổ sung phương án xử lý thủ công. Việc có tiếp tục triển khai hay không phụ thuộc vào mức độ ảnh hưởng, biện pháp giảm thiểu, người chấp nhận rủi ro và tiêu chí go/no-go đã thống nhất.

## 6. Bộ bằng chứng tối thiểu để chuẩn bị ORR

ORR nên dùng một bộ tiêu chí phù hợp với mức độ quan trọng và kiến trúc của dịch vụ. Bảng sau là khung tham khảo để tổ chức review; mỗi dòng cần được điều chỉnh thành câu hỏi có thể kiểm chứng và gắn với bằng chứng cụ thể.

| Nhóm kiểm tra | Câu hỏi review | Ví dụ bằng chứng |
|---|---|---|
| Danh tính và ownership | Có owner, nhóm vận hành, kênh liên hệ và ranh giới dịch vụ rõ ràng không? | Service catalog, sơ đồ phụ thuộc, lịch trực. |
| Mục tiêu dịch vụ | SLI/SLO có phản ánh hành trình quan trọng và có thể đo được không? | Định nghĩa chỉ số, dashboard, lịch sử đo hoặc kết quả thử. |
| Quan sát và cảnh báo | Người trực có nhận biết được triệu chứng ảnh hưởng người dùng không? | Metrics/logs/traces, dashboard, alert test và định tuyến. |
| Năng lực | Tải dự kiến, đỉnh tải và giới hạn phụ thuộc đã được kiểm tra chưa? | Kết quả load test, capacity estimate, headroom và giới hạn. |
| Khả năng phục hồi | Các kịch bản lỗi và khôi phục quan trọng đã được thử chưa? | Kết quả failover, restore test, RTO/RPO và hành động còn mở. |
| Ứng phó sự cố | Người trực có thể phân loại, điều phối và xử lý tình huống không? | Severity model, playbook, runbook, diễn tập và escalation. |
| Phát hành và rollback | Có thể phát hành có kiểm soát và quay lui khi cần không? | Kế hoạch release, tiêu chí dừng, rollback test hoặc bằng chứng tương đương. |
| Bàn giao | Đội nhận có đủ quyền, kiến thức và hỗ trợ để tiếp quản không? | Biên bản bàn giao, xác nhận owner/on-call và danh sách quyền truy cập. |
| Rủi ro còn lại | Finding có mức độ, người phụ trách, thời hạn và quyết định chấp nhận phù hợp không? | Risk register, biên bản review và quyết định có thẩm quyền. |

Một cách tổ chức kết quả review là phân loại theo ba trạng thái:

- **Ready:** các tiêu chí trọng yếu có bằng chứng đạt; trách nhiệm và phương án vận hành đã rõ.
- **Ready with actions:** còn hành động có giới hạn, đã có người chịu trách nhiệm, hạn hoàn thành, biện pháp giảm thiểu và người có thẩm quyền chấp nhận việc tiếp tục.
- **Not ready:** còn khoảng trống trọng yếu có thể khiến dịch vụ không được phát hiện, không được xử lý hoặc không thể phục hồi theo yêu cầu.

Tên trạng thái có thể khác nhau giữa các tổ chức. Điều quan trọng là tiêu chí phân loại phải được thống nhất trước review. Không nên biến một số lượng finding nhỏ thành lý do tự động cho phép triển khai: một finding duy nhất về mất dữ liệu hoặc không có người trực có thể nghiêm trọng hơn nhiều finding tài liệu nhỏ.

## 7. Những nhầm lẫn thường gặp

**Có health check nghĩa là dịch vụ đã sẵn sàng.** Health check chỉ cho biết một số điều kiện kỹ thuật tại thời điểm kiểm tra. Nó không chứng minh hành trình người dùng hoạt động, phụ thuộc đáp ứng, tải đủ năng lực hoặc đội vận hành có thể xử lý sự cố.

**Có dashboard nghĩa là đã có observability.** Dashboard có thể hiển thị dữ liệu sai, thiếu ngữ cảnh hoặc không gắn với mục tiêu người dùng. Cần kiểm tra chất lượng telemetry, khả năng truy vết và việc người trực có thể dùng dữ liệu để quyết định.

**Có cảnh báo nghĩa là sẽ phát hiện mọi sự cố.** Cảnh báo có thể không bao phủ triệu chứng quan trọng, gửi sai người hoặc tạo quá nhiều nhiễu. Cần thử cảnh báo từ đầu đến cuối và xem xét tác động của nó đến người trực.

**Có runbook nghĩa là sự cố sẽ được xử lý.** Tài liệu lỗi thời, thiếu quyền truy cập hoặc chưa được diễn tập có thể không sử dụng được khi xảy ra sự cố. Runbook cần có owner, ngày rà soát và kết quả kiểm tra.

**Có backup nghĩa là có thể khôi phục.** Chỉ thử restore mới cho biết dữ liệu có thể đọc được và thời gian khôi phục có đạt mục tiêu hay không.

**ORR là một buổi ký duyệt hình thức.** ORR cần tạo ra quyết định có thể giải thích bằng bằng chứng. Nếu tiêu chí mơ hồ, finding không có owner hoặc rủi ro không có người chấp nhận, kết quả review không đủ để hỗ trợ quyết định phát hành.

**SLO và SLA là một.** SLO là mục tiêu vận hành cho chỉ số; SLA là thỏa thuận với khách hàng hoặc bên liên quan, có thể có hệ quả khi vi phạm. Hai khái niệm có thể liên quan nhưng có mục đích và phạm vi khác nhau.

## 8. Cách sử dụng bản đồ và lộ trình khi học hoặc review

Khi học một thuật ngữ, hãy gắn nó với bốn điều: câu hỏi vận hành mà nó trả lời, dữ liệu hoặc tài liệu cần có, người chịu trách nhiệm và hành động khi kết quả không đạt. Cách học này tránh việc chỉ ghi nhớ định nghĩa mà không biết áp dụng.

Khi chuẩn bị một dịch vụ cụ thể, đi theo các chặng của vòng đời và tạo đầu ra tương ứng. Có thể dùng bảng thuật ngữ để thống nhất cách gọi giữa nhóm phát triển và nhóm vận hành, dùng chuỗi kiểm soát để tìm mắt xích còn thiếu, rồi dùng bộ bằng chứng ORR để tổ chức review. Nếu dịch vụ đã chạy production, vẫn có thể áp dụng lộ trình bằng cách đánh giá hiện trạng, ghi khoảng trống và ưu tiên cải thiện theo mức độ rủi ro.

Khi kiến trúc hoặc điều kiện vận hành thay đổi, hãy xem lại các bằng chứng bị ảnh hưởng. Thay đổi nhà cung cấp thanh toán có thể tác động đến dependency map, timeout, SLI, cảnh báo và runbook. Tăng gấp nhiều lần tải dự kiến có thể yêu cầu kiểm thử capacity, điều chỉnh SLO hoặc thay đổi kế hoạch phục hồi. Thay đổi đội sở hữu có thể yêu cầu cập nhật lịch trực, escalation và bàn giao. Readiness vì vậy là năng lực được duy trì liên tục, không phải một dấu kiểm chỉ thực hiện một lần trước ngày phát hành.
