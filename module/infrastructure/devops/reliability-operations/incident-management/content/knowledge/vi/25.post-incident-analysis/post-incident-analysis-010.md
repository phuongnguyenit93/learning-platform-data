# Ghi nhận điều đã làm tốt, điều cản trở và yếu tố may mắn

> **Chương:** Phân tích sau sự cố  
> **Module:** DEVOPS_INCIDENT_MANAGEMENT  
> **Mục tiêu:** Thực hiện một buổi learning review sau incident để hiểu vì sao phản ứng có kết quả như đã thấy. Nhóm xem xét ba góc nhìn song song: **điều đã làm tốt**, **điều cản trở**, và **yếu tố may mắn hoặc near miss**. Mỗi nhận định phải gắn với bằng chứng, bối cảnh và hệ quả; mỗi bài học quan trọng cần dẫn tới thay đổi có owner và tiêu chí kiểm chứng.

Bài thực hành dùng tình huống giả định của **Northstar Tickets**. Mọi dịch vụ, số liệu, vai trò và mốc thời gian đều là dữ liệu đào tạo. Mục tiêu là học hỏi về hệ thống và điều kiện làm việc, không tìm người để quy trách nhiệm cá nhân.

## 1. Kết quả cần đạt

Sau bài thực hành, bạn có thể:

1. Chuẩn bị một learning review dựa trên timeline, decision log, telemetry và lời kể của người tham gia.
2. Ghi nhận chính xác điều đã giúp nhóm phát hiện, điều phối, giảm thiểu và phục hồi.
3. Tìm những yếu tố cản trở như thiếu tín hiệu, quyền hạn không rõ, runbook lỗi thời, công cụ khó dùng hoặc phụ thuộc ngoài tầm kiểm soát.
4. Nhận diện yếu tố may mắn và near miss có thể đã làm kết quả tốt hơn hoặc xấu hơn.
5. Phân biệt năng lực hệ thống đã được thiết kế với kết quả thuận lợi do ngẫu nhiên.
6. Dùng counterfactual để hiểu nếu một điều kiện khác đi thì hậu quả có thể ra sao.
7. Phân tích các điều kiện hệ thống, tương tác giữa con người, quy trình, công nghệ và tổ chức.
8. Viết findings không đổ lỗi, tránh hindsight bias và đơn giản hóa nguyên nhân.
9. Chuyển findings thành action items cụ thể, có owner, deadline và acceptance criteria.
10. Đánh giá chất lượng cải tiến sau incident mà không thưởng/phạt theo số lượng action items.

## 2. Learning review khác gì buổi tìm lỗi?

Learning review tìm hiểu cách hệ thống thực sự vận hành trong điều kiện áp lực, thiếu thông tin và nhiều ràng buộc. Nhóm muốn biết:

- Những điều kiện nào giúp người tham gia đưa ra quyết định đúng lúc?
- Thông tin nào có sẵn tại thời điểm quyết định, và thông tin nào chỉ xuất hiện sau đó?
- Điều gì khiến công việc khó hơn dự kiến?
- Hàng rào nào đã ngăn hậu quả xấu?
- Kết quả nào thuận lợi nhờ thời điểm, môi trường hoặc sự kiện ngẫu nhiên?
- Tổ chức có thể thay đổi điều gì để lần sau ít phụ thuộc vào may mắn hơn?

Một review tốt không giả định rằng mọi sự cố đều có một nguyên nhân đơn lẻ hoặc một cá nhân đã mắc lỗi. Kết quả incident thường hình thành từ nhiều điều kiện tương tác: kiến trúc, quy trình, telemetry, quyền truy cập, tải công việc, vendor, lịch trực, thiết kế sản phẩm và cách tổ chức phân bổ nguồn lực.

## 3. Ba góc nhìn của bài review

| Góc nhìn | Câu hỏi trọng tâm | Ví dụ |
| --- | --- | --- |
| **Điều đã làm tốt** | Điều gì giúp nhóm nhận biết, phối hợp hoặc giảm tác động? | Synthetic alert phát hiện checkout thất bại trước khi support nhận nhiều ticket |
| **Điều cản trở** | Điều gì làm chậm, gây nhầm lẫn hoặc tăng rủi ro? | Dashboard không phân biệt payment timeout với booking commit failure |
| **Yếu tố may mắn / near miss** | Kết quả nào phụ thuộc vào tình huống thuận lợi hoặc suýt gây hậu quả lớn hơn? | Sự cố xảy ra trước giờ cao điểm; nếu kéo dài thêm, queue có thể vượt khả năng xử lý |

Ba góc nhìn không phải ba danh sách để chấm điểm cá nhân. Chúng giúp nhóm nhìn đủ các mặt của cùng một hệ thống. Một yếu tố có thể vừa giúp vừa cản trở: ví dụ, manual fallback cho phép tiếp tục giao dịch nhưng làm tăng workload và rủi ro nhập liệu.

## 4. Tình huống giả định Northstar Tickets

Northstar Tickets cung cấp các hành trình tìm sự kiện, đăng nhập, giữ chỗ, thanh toán và gửi xác nhận. Trong một đợt cao điểm vừa phải, Payment Adapter tăng timeout khi gọi external payment provider. Booking API nhận được kết quả không nhất quán: một số request timeout trước khi biết provider đã xử lý hay chưa.

Tóm tắt incident:

- Synthetic checkout probe báo lỗi đầu tiên.
- Primary on-call ACK nhanh và mở bridge.
- Incident Commander được chỉ định trong vài phút.
- Dashboard tổng hợp cho thấy checkout completion giảm ở region-a.
- Payment Adapter có timeout tăng; provider status page chưa cập nhật.
- Một phần transaction có trạng thái unknown cần đối soát.
- Team pause promotion một release đang chờ.
- Idempotency key và transaction lookup giúp tránh tạo booking trùng trong các lần retry được xác minh.
- Manual fallback chỉ phục vụ được một phần cohort.
- Queue notification tăng nhưng không mất event.
- Checkout phục hồi sau khi traffic được chuyển sang route đã được phê duyệt và provider latency giảm.
- Data Owner hoàn tất reconciliation sau khi service path đã ổn định.

Nhóm review không bắt đầu từ câu hỏi “ai gây ra sự cố?”. Nhóm bắt đầu từ câu hỏi “mọi người đã thấy gì, hiểu gì, làm gì và những điều kiện nào định hình kết quả?”.

## 5. Timeline bằng chứng cho bài tập

Mốc sau là timeline giả định để học cách đối chiếu. Trong buổi review thật, thay bằng timestamp từ incident record và evidence sources.

| Thời gian UTC | Sự kiện | Nguồn |
| --- | --- | --- |
| 09:02 | Synthetic checkout đầu tiên thất bại | Synthetic monitor |
| 09:04 | Alert checkout completion chuyển firing | Alert history |
| 09:05 | Primary on-call ACK | Paging audit |
| 09:07 | Incident Commander nhận vai | Incident record |
| 09:09 | Checkout completion region-a giảm còn 91% baseline | Business dashboard |
| 09:12 | Payment Adapter timeout ratio tăng | Service dashboard |
| 09:15 | Bridge xác nhận 240 transaction đang unknown | Data/Payment workstream |
| 09:18 | Promotion release tiếp theo bị pause | Decision D-02 |
| 09:23 | Approved alternate route được bật cho cohort giới hạn | Change record |
| 09:31 | Checkout completion bắt đầu tăng | Business dashboard |
| 09:38 | Synthetic checkout ổn định qua nhiều lần kiểm tra | Synthetic monitor |
| 09:45 | Service chuyển sang monitoring | Incident record |
| 10:12 | Data Owner hoàn tất phân loại transaction pending | Reconciliation record |
| 10:25 | Incident service workstream được resolve | Closure note |

Không giả định rằng các mốc trên tự giải thích nguyên nhân. Ví dụ, alert xuất hiện trước khi support báo khách hàng không chứng minh support không quan trọng; nó chỉ cho thấy synthetic monitoring là một nguồn phát hiện sớm trong incident này.

## 6. Chuẩn bị learning review

### 6.1. Người tham gia

| Vai trò | Đóng góp |
| --- | --- |
| **Facilitator** | Tạo không gian an toàn, giữ câu hỏi trung lập và bảo đảm mọi tiếng nói được nghe |
| **Scribe** | Ghi findings, evidence, uncertainties và action candidates |
| **Incident Commander** | Mô tả quyết định, mục tiêu điều phối và thông tin có tại thời điểm đó |
| **Primary/Secondary On-call** | Chia sẻ trải nghiệm nhận alert, triage, handoff và tải công việc |
| **Service/Technical Owner** | Giải thích kiến trúc, dependency, capacity và change context |
| **Data/Payment Owner** | Mô tả transaction state, reconciliation và integrity controls |
| **Security/Privacy** | Đánh giá access, evidence handling và các rủi ro thuộc domain |
| **Communications/Support** | Mô tả audience, thông điệp, phản hồi khách hàng và thông tin cần thiết |

Mời những người trực tiếp tham gia và những người sở hữu hệ thống liên quan. Không yêu cầu mọi người tham dự toàn bộ phiên nếu phần nội dung không liên quan đến vai trò của họ.

### 6.2. Tài liệu cần chuẩn bị

- Incident summary và severity history.
- Timeline có timestamp và source.
- Decision log và action register.
- Alert history, dashboard snapshots và synthetic results.
- Change/release records.
- Runbook được dùng tại thời điểm incident.
- Handoff notes và communication updates.
- Data reconciliation summary ở dạng aggregate.
- Danh sách unknowns hoặc evidence gaps.
- Các action đã hoàn thành sau incident nếu có.

Chỉ chia sẻ dữ liệu theo quyền truy cập. Dùng evidence references thay vì copy raw logs hoặc customer payload vào tài liệu review.

## 7. Quy tắc tạo không gian học hỏi an toàn

Facilitator cần thống nhất các nguyên tắc ngay đầu phiên:

1. Tập trung vào điều kiện, quyết định và tương tác của hệ thống.
2. Không suy đoán động cơ hoặc năng lực của cá nhân.
3. Phân biệt điều người tham gia biết lúc đó với điều nhóm biết sau incident.
4. Cho phép bất đồng và ghi nhận góc nhìn khác nhau.
5. Không dùng kết quả cuối cùng để giả định trước đó phải hiển nhiên.
6. Không ép người tham gia tiết lộ thông tin nhạy cảm hoặc vượt phạm vi được phép.
7. Tôn trọng giới hạn thời gian và tải cảm xúc của người tham gia.
8. Tách learning review khỏi quy trình xử lý hành vi hoặc điều tra tuân thủ nếu có yêu cầu riêng.
9. Không hứa bảo mật tuyệt đối nếu tổ chức có nghĩa vụ lưu trữ hoặc báo cáo.
10. Mọi finding phải có ngữ cảnh và mức độ tin cậy.

“Blameless” không có nghĩa là bỏ qua accountability. Nó có nghĩa là tìm hiểu hành vi trong bối cảnh làm việc và thiết kế hệ thống để giảm khả năng lặp lại, thay vì dừng ở việc quy lỗi cho một cá nhân.

## 8. Phân biệt facts, interpretations và questions

| Loại | Ý nghĩa | Cách ghi |
| --- | --- | --- |
| **Fact** | Điều có nguồn kiểm chứng | “Checkout completion giảm 9% so với baseline trong region-a, 09:05–09:15 UTC” |
| **Interpretation** | Cách giải thích một hoặc nhiều facts | “Payment timeout có thể góp phần làm checkout không hoàn tất” |
| **Question** | Điều chưa biết cần kiểm tra | “Bao nhiêu transaction đã được provider capture nhưng chưa có response?” |
| **Counterfactual** | Kịch bản giả định để kiểm tra phụ thuộc và rủi ro | “Nếu sự cố kéo dài tới peak traffic, queue sẽ tăng tới mức nào?” |

Không đưa interpretation vào phần verified facts. Một câu hỏi chưa có câu trả lời vẫn là một finding quan trọng nếu nó chỉ ra thiếu telemetry hoặc thiếu quyền truy cập.

## 9. Góc nhìn thứ nhất — Điều đã làm tốt

Không chỉ ghi “team phản ứng nhanh”. Hãy xác định hành động cụ thể, điều kiện hỗ trợ hành động đó và tác động có thể quan sát.

### 9.1. Các nhóm yếu tố tích cực

| Nhóm | Câu hỏi | Ví dụ finding |
| --- | --- | --- |
| **Detection** | Tín hiệu nào phát hiện sớm và đủ tin cậy? | Synthetic probe kiểm tra checkout end-to-end, phát hiện trước support reports |
| **Triage** | Nhóm xác định scope và hypothesis ra sao? | Primary responder đối chiếu alert với business dashboard và change timeline |
| **Coordination** | Vai trò, bridge và cadence có rõ không? | IC chỉ định Data Owner ngay khi transaction unknown xuất hiện |
| **Technical resilience** | Hàng rào nào ngăn lỗi lan rộng? | Idempotency và transaction lookup hỗ trợ retry an toàn |
| **Containment** | Nhóm giới hạn blast radius bằng cách nào? | Release promotion được pause trước khi region khác nhận bản phát hành |
| **Communication** | Thông tin có đúng audience và có nhịp không? | Support nhận hướng dẫn đã xác minh và mốc update tiếp theo |
| **Recovery** | Nhóm xác nhận phục hồi bằng gì? | Synthetic và business SLI cùng cải thiện trước khi chuyển monitoring |
| **Learning** | Evidence nào được giữ để review? | Scribe duy trì timeline và decision IDs trong incident record |

### 9.2. Viết finding tích cực có chiều sâu

Finding yếu:

- “On-call làm tốt.”
- “Dashboard hữu ích.”
- “Nhóm phối hợp tốt.”

Finding tốt hơn:

- “Synthetic checkout kiểm tra cả bước tạo booking và đọc lại trạng thái, vì vậy phát hiện hành trình thất bại lúc 09:02 UTC trước khi có nhiều support reports. Alert có link tới dashboard và runbook nên primary responder bắt đầu triage mà không cần tìm nguồn thủ công. Nhóm nên giữ synthetic journey này và mở rộng coverage cho payment outcome unknown.”

Một finding có giá trị nên có:

- Hành động hoặc điều kiện cụ thể.
- Bối cảnh lúc đó.
- Evidence/source.
- Tác động tích cực.
- Cách giữ hoặc mở rộng năng lực đó.

## 10. Góc nhìn thứ hai — Điều cản trở

Điều cản trở không nhất thiết là lỗi. Nó có thể là một điều kiện hợp lý trong vận hành bình thường nhưng trở nên khó khăn dưới áp lực.

### 10.1. Các nhóm friction

| Nhóm | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Detection gap** | Tín hiệu nào đến muộn hoặc không có? | Dashboard không tách transaction unknown khỏi failed |
| **Context gap** | Người trực thiếu thông tin nào? | Alert không ghi release version hoặc dependency owner |
| **Ownership gap** | Ai có quyền quyết định chưa rõ ở đâu? | Payment và Booking chờ nhau xác nhận ai được bật fallback |
| **Tooling friction** | Công cụ làm việc khó hoặc chậm thế nào? | Scribe phải tổng hợp metric từ ba dashboard khác nhau |
| **Runbook gap** | Hướng dẫn có thiếu hoặc lỗi thời không? | Runbook không nêu cách đối soát transaction unknown |
| **Dependency friction** | Vendor hoặc upstream phản hồi thế nào? | Provider status page cập nhật chậm hơn telemetry nội bộ |
| **Capacity constraint** | Nhân lực/tài nguyên có đủ không? | Manual fallback chỉ xử lý được một phần cohort |
| **Communication friction** | Thông tin bị lệch hoặc trùng ở đâu? | Chat nói rollback hoàn tất trong khi bridge mới bắt đầu |
| **Access friction** | Quyền truy cập có làm chậm việc xác minh? | Data Owner phải xin quyền đọc reconciliation dashboard |
| **Cognitive load** | Người tham gia phải giữ quá nhiều việc cùng lúc? | Primary vừa triage vừa viết status và điều phối vendor |

### 10.2. Tìm điều kiện phía sau friction

Thay vì hỏi “tại sao người trực không biết?”, hỏi:

- Runbook nằm ở đâu và có thể tìm thấy từ alert không?
- Ai chịu trách nhiệm cập nhật runbook khi payment flow đổi?
- Người trực có quyền truy cập cần thiết trước khi sự cố xảy ra không?
- Alert có cung cấp đủ context để chọn dashboard đúng không?
- Quy trình có yêu cầu một người kiêm quá nhiều vai trò không?
- Thông tin vendor có thể truy cập khi SSO gặp sự cố không?
- Có xung đột giữa mục tiêu response time và approval policy không?

Mục tiêu là tìm điều kiện có thể thay đổi. “Cần chú ý hơn” hiếm khi là một biện pháp đủ mạnh nếu hệ thống vẫn tạo ra cùng sự mơ hồ.

## 11. Góc nhìn thứ ba — Yếu tố may mắn và near miss

May mắn là một điều kiện thuận lợi không được bảo đảm bởi thiết kế hoặc kiểm soát mà tổ chức có thể tin cậy. Near miss là tình huống đã tiến gần một hậu quả xấu nhưng hậu quả đó không xảy ra hoặc được ngăn lại kịp thời.

Góc nhìn này quan trọng vì kết quả cuối cùng có thể trông tốt hơn mức độ rủi ro thực tế. Nếu nhóm chỉ nhìn vào việc “không có thiệt hại”, tổ chức có thể bỏ lỡ một điểm yếu nguy hiểm.

### 11.1. Các dạng may mắn

| Dạng | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Timing luck** | Sự cố xảy ra vào thời điểm nào? | Traffic đang thấp hơn peak nên một replica còn lại đủ phục vụ |
| **Exposure luck** | Cohort hoặc region nào bị ảnh hưởng? | Region khác chưa nhận release nên không bị ảnh hưởng |
| **Dependency luck** | Thành phần nào tình cờ vẫn hoạt động? | Một đường mạng hoặc provider endpoint phụ vẫn phản hồi |
| **Human availability luck** | Người có chuyên môn có tình cờ sẵn sàng? | Payment specialist đang online dù lịch trực không yêu cầu |
| **Outcome luck** | Một hành động có thể gây hậu quả nhưng tình cờ không gây ra? | Retry không tạo double charge vì provider chưa xử lý request đầu |
| **Detection luck** | Một người tình cờ nhìn thấy tín hiệu? | Kỹ sư đang xem dashboard và phát hiện lỗi trước alert |

### 11.2. Phân biệt may mắn với resilience có chủ đích

| Quan sát | Phân loại phù hợp | Lý do |
| --- | --- | --- |
| Idempotency key được thiết kế và kiểm thử, ngăn duplicate booking | **Engineered resilience** | Hàng rào có chủ đích, có thể kiểm chứng và duy trì |
| Không có double charge vì provider tình cờ chưa capture request đầu | **Outcome luck** | Kết quả phụ thuộc trạng thái ngẫu nhiên bên ngoài |
| Một replica còn lại đủ capacity theo load test đã xác minh | **Engineered resilience** | Capacity được thiết kế và kiểm tra |
| Một replica còn lại tình cờ chịu được traffic vì đang ngoài giờ cao điểm | **Timing luck** | Không chứng minh capacity peak an toàn |
| Secondary on-call nhận page theo schedule và test page định kỳ | **Engineered response coverage** | Quy trình đã được thiết kế và kiểm tra |
| Chuyên gia tình cờ đọc được chat dù không nằm trong escalation path | **Human availability luck** | Không thể dựa vào sự có mặt ngẫu nhiên |
| Release chỉ ảnh hưởng một region vì rollout policy giới hạn region | **Engineered blast-radius control** | Phạm vi được kiểm soát bằng thiết kế |
| Region khác chưa được promote chỉ vì lịch deploy chậm hơn dự kiến | **Exposure luck** | Có thể không lặp lại trong lần phát hành sau |

Không gọi mọi kết quả tốt là may mắn. Nếu một hàng rào được thiết kế, vận hành và kiểm chứng, hãy ghi nhận năng lực đó. Ngược lại, không gọi may mắn là resilience chỉ vì hậu quả xấu chưa xảy ra.

### 11.3. Near miss cần được ghi nhận

Ví dụ:

- 240 transaction có trạng thái unknown; nếu retry không idempotent, có thể tạo duplicate charge.
- Manual fallback yêu cầu thao tác nhiều bước; một sai sót nhập liệu có thể tạo booking không khớp payment.
- Chỉ một replica Ready còn lại; nếu có node failure đồng thời, service có thể mất toàn bộ endpoints.
- Provider response đến muộn sau timeout; nếu hệ thống coi timeout là thất bại chắc chắn, có thể retry sai.
- Security audit source bị trễ; nếu có truy cập trái phép, nhóm có thể chưa nhận ra trong incident window.

Near miss không phải bằng chứng chắc chắn rằng hậu quả sẽ xảy ra. Ghi rõ kịch bản, điều kiện cần thiết và mức tin cậy.

## 12. Counterfactual: nếu một điều kiện khác đi thì sao?

Counterfactual giúp đánh giá mức độ phụ thuộc vào một điều kiện thuận lợi. Dùng câu hỏi có phạm vi, không kể một câu chuyện giả định quá xa bằng chứng.

| Counterfactual | Điều cần kiểm tra |
| --- | --- |
| Nếu sự cố xảy ra trong peak traffic thì một replica còn lại có đủ capacity? | Load test, saturation, queueing và headroom |
| Nếu secondary on-call không tình cờ online thì escalation có gọi đúng backup? | Schedule, delivery audit và no-ACK test |
| Nếu provider capture payment nhưng response timeout thì reconciliation có phát hiện? | Idempotency, provider transaction lookup, ledger |
| Nếu region thứ hai đã nhận release thì blast radius ra sao? | Progressive delivery, rollout gates và region isolation |
| Nếu Scribe không tham gia thì decision nào có thể bị mất? | Role coverage, record process và handoff |
| Nếu queue notification không giữ event thì customer communication có workaround? | Durability, retry/DLQ và reconciliation |
| Nếu dashboard không refresh trong 10 phút thì nhóm dùng nguồn nào? | Independent telemetry và fallback evidence |

Câu hỏi counterfactual tốt nêu một thay đổi cụ thể và một cơ chế có thể kiểm tra. Tránh câu “nếu mọi thứ tệ hơn thì sao?” vì không giúp xác định cải tiến.

## 13. Timeline reconstruction và decision context

Trong review, mỗi quyết định quan trọng cần được đọc trong bối cảnh người ra quyết định có tại thời điểm đó.

Mẫu:

| Mốc | Người/role | Thông tin có lúc đó | Quyết định/hành động | Kết quả quan sát |
| --- | --- | --- | --- | --- |
| 09:05 | Primary On-call | Synthetic failure; business dashboard chưa tải xong | ACK và mở triage | Nhóm bắt đầu điều tra |
| 09:07 | IC | Checkout degraded, scope còn chưa rõ | Chỉ định workstream owners | Trách nhiệm rõ hơn |
| 09:15 | Data Owner | 240 transaction unknown | Giữ retry rộng, bắt đầu reconciliation | Tránh quyết định dựa trên trạng thái chưa rõ |
| 09:18 | IC/Release Owner | Release promotion đang chờ | Pause promotion | Không mở rộng blast radius |
| 09:23 | Payment Owner | Alternate route đã được kiểm tra cho cohort giới hạn | Bật fallback có kiểm soát | Completion tăng dần |

Khi đánh giá một quyết định, không dùng thông tin chỉ xuất hiện sau đó để kết luận người ra quyết định đã sai. Hãy hỏi: với facts, uncertainty, time pressure và authority tại thời điểm đó, lựa chọn có hợp lý không? Có tín hiệu nào hệ thống nên cung cấp sớm hơn không?

## 14. Từ observation đến finding

Một finding có cấu trúc:

1. **Observation:** điều đã xảy ra.
2. **Context:** điều kiện và ràng buộc tại thời điểm đó.
3. **Evidence:** nguồn và độ tin cậy.
4. **Effect:** điều gì được hỗ trợ, cản trở hoặc suýt xảy ra.
5. **Interpretation:** điều nhóm học được.
6. **Follow-up:** thay đổi hoặc phép kiểm tra cần làm.

Ví dụ:

**Observation:** Scribe mất 6 phút để ghép số transaction unknown từ hai dashboard.

**Context:** Dashboard payment và booking dùng time window khác nhau; không có shared transaction state view.

**Evidence:** Dashboard query links và timeline entries 09:12–09:18 UTC.

**Effect:** Data Owner chưa thể đưa ra reconciliation estimate trong checkpoint đầu tiên.

**Interpretation:** Incident response phụ thuộc vào việc đối chiếu thủ công giữa hai nguồn dữ liệu không đồng bộ.

**Follow-up:** Xây một view aggregate có cùng cohort/time window và kiểm tra bằng tabletop.

## 15. Facilitator guide: buổi review 75 phút

| Thời gian | Hoạt động | Kết quả |
| --- | --- | --- |
| 0–5 phút | Mục tiêu, nguyên tắc an toàn và vai trò | Shared expectations |
| 5–15 phút | Incident narrative và timeline | Cùng hiểu bối cảnh |
| 15–30 phút | Điều đã làm tốt | Positive capabilities và evidence |
| 30–45 phút | Điều cản trở | Friction và system conditions |
| 45–55 phút | May mắn và near miss | Hidden risk và counterfactual |
| 55–65 phút | Findings và action candidates | Learning statements |
| 65–72 phút | Ưu tiên, owner và acceptance | Action register |
| 72–75 phút | Đọc lại bài học và next review | Shared commitment |

Facilitator có thể kéo dài phiên nếu có nhiều workstream. Không ép kết thúc chỉ để khớp lịch; có thể chia review thành nhiều phiên, nhưng giữ một record chuẩn và facilitator chịu trách nhiệm nối findings.

### 15.1. Câu hỏi mở đầu

- Điều gì khiến bạn bất ngờ nhất khi incident diễn ra?
- Khoảnh khắc nào bạn có đủ thông tin để hành động?
- Lúc nào bạn phải đoán hoặc chờ người khác?
- Điều gì đã giúp công việc dễ hơn?
- Điều gì làm công việc khó hơn?
- Có kết quả tốt nào mà chúng ta không nên mặc định sẽ lặp lại?

### 15.2. Câu hỏi cho ba góc nhìn

**Điều đã làm tốt**

- Tín hiệu nào đến đúng lúc?
- Hành động nào giảm uncertainty hoặc blast radius?
- Hàng rào nào đã hoạt động đúng như thiết kế?
- Điều gì nên được giữ, mở rộng hoặc chia sẻ sang service khác?

**Điều cản trở**

- Bạn đã phải tìm thông tin ở đâu?
- Có quyền truy cập hoặc approval nào đến muộn?
- Handoff nào thiếu owner hoặc context?
- Công cụ nào tạo thêm thao tác hoặc chuyển đổi ngữ cảnh?
- Có workstream nào không rõ authority?

**May mắn và near miss**

- Điều kiện thuận lợi nào đã giúp kết quả?
- Nếu điều kiện đó không tồn tại, điều gì có thể xảy ra?
- Có near miss nào chưa được ghi trong incident timeline?
- Chúng ta đang dựa vào một người, một vendor hoặc một node duy nhất ở đâu?
- Hàng rào nào có thể biến may mắn thành khả năng phục hồi có thể kiểm chứng?

## 16. Cách xử lý bất đồng trong review

Người tham gia có thể nhớ khác nhau hoặc đánh giá khác nhau. Facilitator:

1. Ghi từng góc nhìn với vai trò và thời điểm.
2. Tách ký ức cá nhân khỏi evidence system.
3. Kiểm tra timeline, logs và decision records.
4. Ghi rõ phần nào đã xác minh, phần nào còn bất đồng.
5. Không ép một câu chuyện duy nhất khi evidence không đủ.
6. Chuyển bất đồng có ý nghĩa thành câu hỏi kiểm tra hoặc action.
7. Cho phép người tham gia xem lại finding trước khi phát hành.

Nếu một finding có thể ảnh hưởng đánh giá cá nhân hoặc nghĩa vụ pháp lý, xử lý theo policy thích hợp; không biến learning review thành diễn đàn kết luận thay quy trình chuyên trách.

## 17. Từ findings đến system conditions

Một incident thường không có một nguyên nhân đơn. Nhóm có thể lập bản đồ các điều kiện tương tác:

| Lớp hệ thống | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Product/design | Hành vi người dùng và trạng thái nghiệp vụ được thiết kế thế nào? | Timeout không phân biệt provider unknown với definitive failure |
| Application | Retry, idempotency và state transitions hoạt động ra sao? | Retry policy không hiển thị trạng thái transaction pending |
| Infrastructure | Capacity, region, queue và network có điều kiện gì? | Một replica còn lại thiếu headroom ở peak |
| Observability | Có tín hiệu nào, độ trễ và độ phủ ra sao? | Dashboard tách booking success khỏi payment outcome |
| Process | Approval, runbook, handoff và escalation có rõ? | Fallback approval owner không được ghi trong runbook |
| People/work | Tải công việc, context switching và quyền truy cập ra sao? | Primary vừa điều phối vừa tổng hợp dữ liệu |
| Organization | Ownership, vendor contract và đầu tư năng lực thế nào? | Vendor escalation path chỉ hoạt động business hours |

Không dùng 5 Whys như cách ép mọi finding về một nguyên nhân gốc. Nếu chuỗi “why” dừng ở cá nhân, hãy tiếp tục xem xét thiết kế công việc, công cụ, thông tin và quyền hạn.

## 18. Phân biệt control, adaptation và luck

Ba khái niệm giúp action item đúng trọng tâm:

- **Control:** Hàng rào được thiết kế để ngăn hoặc phát hiện một failure mode, có owner và cách kiểm tra.
- **Adaptation:** Cách người tham gia điều chỉnh trong tình huống cụ thể để đạt mục tiêu dưới các ràng buộc.
- **Luck:** Điều kiện ngẫu nhiên hoặc thuận lợi mà tổ chức không thể bảo đảm.

Ví dụ:

| Điều xảy ra | Loại | Bài học |
| --- | --- | --- |
| Synthetic probe chạy mỗi phút và phát hiện checkout failure | Control | Giữ coverage và kiểm tra false negative |
| Primary đổi thứ tự điều tra để xác minh transaction unknown trước retry | Adaptation | Ghi lại điều kiện hỗ trợ judgment và bổ sung runbook |
| Traffic thấp nên một replica còn lại không quá tải | Luck | Test capacity ở peak và đặt rollout gate |
| Idempotency ngăn tạo booking trùng | Control | Xác minh key scope, retention và failure cases |
| Chuyên gia provider tình cờ tham gia bridge sớm | Luck nếu không có schedule | Thiết kế escalation và specialist backup |

Một adaptation hiệu quả có thể được chuyển thành runbook hoặc tooling nếu phù hợp. Không biến mọi hành động linh hoạt thành quy trình cứng; giữ chỗ cho judgment khi bối cảnh thay đổi.

## 19. Chấm mức độ tin cậy của finding

| Mức | Tiêu chí | Cách trình bày |
| --- | --- | --- |
| **High** | Nhiều nguồn độc lập hoặc source of truth trực tiếp, timestamp nhất quán | Có thể dùng làm verified finding |
| **Medium** | Có một nguồn đáng tin nhưng còn gap hoặc chưa corroborate | Ghi rõ giới hạn và phép xác minh |
| **Low** | Chủ yếu dựa trên hồi tưởng hoặc dữ liệu không đầy đủ | Ghi là hypothesis/question, không coi là fact |

Confidence không phải mức độ tự tin của người nói. Nó phản ánh chất lượng và độ đầy đủ của bằng chứng.

## 20. Finding register mẫu

```yaml
review_id: "PIR-2026-041"
incident_id: "INC-2026-041"
finding_id: "F-03"
lens: "hindered"
title: "Transaction state required manual correlation"
observation: "Responders compared payment and booking dashboards manually"
context: "The two views used different time windows and identifiers"
evidence:
  - "dashboard/payment-adapter/query-4"
  - "dashboard/booking-api/query-2"
  - "incident-timeline/09:12-09:18-UTC"
confidence: "high"
effect: "Initial reconciliation estimate was delayed"
system_conditions:
  - "No shared transaction-state view"
  - "Runbook did not define the unknown-outcome workflow"
counterfactual: "A shared view could have reduced manual correlation during the first checkpoint"
learning: "Responders need a consistent transaction state and a documented path for unknown outcomes"
action_candidates:
  - "Create a shared aggregate transaction-state dashboard"
  - "Add an unknown-outcome decision tree to the runbook"
owner_role: "payment-service-owner"
review_due: "2027-01-15"
```

Giữ một finding cho một bài học chính. Nếu một finding có nhiều vấn đề độc lập, tách thành các finding liên quan để action và owner không bị mơ hồ.

## 21. Action items có chất lượng

Action item cần thay đổi điều kiện hệ thống hoặc kiểm tra xem thay đổi có hiệu quả không.

| Thành phần | Câu hỏi |
| --- | --- |
| **Problem addressed** | Finding nào khiến action cần thiết? |
| **Change** | Cần thay đổi hệ thống, quy trình, công cụ hoặc quyền gì? |
| **Owner** | Role/team nào accountable và ai thực hiện? |
| **Due date** | Khi nào cần hoàn thành hoặc có checkpoint? |
| **Acceptance** | Bằng chứng nào chứng minh action đạt? |
| **Effectiveness review** | Sau bao lâu hoặc qua scenario nào kiểm tra hiệu quả? |
| **Dependencies** | Có approval, vendor, budget hoặc team khác không? |

### 21.1. Ví dụ action tốt

| Finding | Action | Acceptance criteria |
| --- | --- | --- |
| Transaction unknown cần đối chiếu thủ công | Tạo aggregate view dùng chung transaction reference và time window | Tabletop cho thấy Data Owner phân loại 95% trạng thái trong 5 phút mà không truy cập PII |
| Manual fallback chỉ đủ cho một cohort nhỏ | Kiểm tra capacity và giới hạn cohort của fallback | Runbook nêu throughput, cutoff, owner và stop condition; drill xác minh |
| Alert không gắn change ID | Bổ sung deployment annotation vào alert context | Test alert hiển thị release/change reference cho service |
| Provider escalation chậm | Tạo partner escalation matrix và backup contact role | Diễn tập ngoài business hours thành công |
| Nhóm phụ thuộc chuyên gia tình cờ online | Thiết lập secondary specialist rota | Test page ngoài giờ được ACK trong policy window |

### 21.2. Action yếu cần viết lại

| Action yếu | Vì sao yếu | Viết lại |
| --- | --- | --- |
| “Nhắc mọi người cẩn thận hơn” | Không đổi điều kiện công việc | Thêm automated validation và runbook check có owner |
| “Cải thiện monitoring” | Không có tín hiệu, ngưỡng hoặc acceptance | Tạo alert cho transaction unknown age với test scenario |
| “Đào tạo lại team” | Không chỉ ra năng lực cần kiểm tra | Drill no-ACK/fallback và đo time-to-engage |
| “Liên hệ vendor nhanh hơn” | Không có route hoặc backup | Thiết lập escalation role, portal, after-hours route và test |
| “Viết lại tài liệu” | Không xác định người dùng và outcome | Cập nhật decision tree, thử với responder chưa tham gia incident |

Training có thể hữu ích, nhưng không thay thế sửa lỗi thiết kế, quyền truy cập, capacity hoặc tooling.

## 22. Ưu tiên action theo rủi ro và khả năng giảm phụ thuộc may mắn

Một cách xếp thứ tự đơn giản:

- **Impact reduction:** nếu action thành công, hậu quả nào được giảm?
- **Likelihood reduction:** failure mode có ít khả năng tái diễn hơn không?
- **Detection improvement:** nhóm có nhận ra sớm hơn không?
- **Recovery improvement:** nhóm có phục hồi an toàn hơn không?
- **Luck dependency reduction:** kết quả có ít phụ thuộc vào timing hoặc người tình cờ sẵn sàng hơn không?
- **Effort/dependency:** cần bao nhiêu thời gian, quyền và team?
- **Verification:** có thể kiểm thử trong drill hoặc production-safe test không?

Không cộng điểm cơ học để tạo cảm giác chính xác giả. Ghi lý do ưu tiên, risk còn lại và người chấp nhận trade-off.

## 23. Đo xem tổ chức đã học được gì

Đo hiệu quả cải tiến qua thay đổi trong hệ thống và khả năng ứng phó, không chỉ đếm số action đã đóng.

| Chỉ số | Cách xem | Ý nghĩa |
| --- | --- | --- |
| Repeat failure mode | Số incident cùng failure mode theo thời gian | Action có giảm tái diễn không |
| Detection lead time | Thời gian từ impact bắt đầu đến detection | Synthetic/alert có phát hiện sớm hơn không |
| Time to establish scope | Từ declare đến cohort/impact estimate đáng tin | Telemetry và record có tốt hơn không |
| Time to identify transaction state | Thời gian phân loại unknown/committed/failed | Data tooling có hỗ trợ response không |
| Manual step count | Số thao tác thủ công trong critical path | Automation có giảm tải không |
| Coverage confidence | Tỷ lệ critical roles có primary/backup được test | Response có bớt phụ thuộc người tình cờ online không |
| Runbook usability | Responder mới hoàn thành task trong drill | Tài liệu có dùng được không |
| Near-miss closure quality | Near miss có owner, control và verification | Rủi ro tiềm ẩn có được xử lý không |
| Action effectiveness | Acceptance test và follow-up outcome | Action có tạo thay đổi thật không |

Không dùng MTTR đơn lẻ để đánh giá chất lượng learning review. Thời gian phục hồi có thể giảm trong khi data integrity, customer communication hoặc residual risk vẫn chưa được giải quyết.

## 24. Bài thực hành A — Tạo ba danh sách bằng evidence

Dùng timeline ở phần 5 và tình huống ở phần 4.

### 24.1. Điều đã làm tốt

Tạo ít nhất năm findings, mỗi finding có:

- Observation.
- Context.
- Evidence reference.
- Positive effect.
- Capability cần giữ/mở rộng.

Gợi ý các vùng: synthetic detection, incident role assignment, pause promotion, idempotency, reconciliation, status cadence, recovery validation.

### 24.2. Điều cản trở

Tạo ít nhất năm findings:

- Điều gì mất thời gian?
- Thông tin hoặc quyền nào thiếu?
- Công cụ nào buộc responder chuyển ngữ cảnh?
- Runbook có bao phủ transaction unknown không?
- Workaround có capacity/stop condition rõ không?
- Ai phải làm nhiều vai trò cùng lúc?

Mỗi finding phải chỉ ra một system condition có thể kiểm tra.

### 24.3. May mắn và near miss

Tạo ít nhất bốn findings:

- Traffic thấp hơn peak.
- Chỉ một region nhận release.
- Provider chưa capture một số transaction khi timeout.
- Specialist tình cờ online.
- Một replica còn lại vẫn phục vụ.
- Queue giữ event dù consumer chậm.

Với mỗi finding, ghi rõ đó là luck, engineered control hay adaptation. Nếu là luck, đề xuất cách giảm phụ thuộc vào nó.

## 25. Bài thực hành B — Counterfactual workshop

Chọn ba yếu tố thuận lợi và trả lời:

1. Nếu yếu tố đó không tồn tại, hậu quả có thể là gì?
2. Cơ chế nào làm hậu quả tăng hoặc giảm?
3. Có bằng chứng nào hỗ trợ counterfactual?
4. Đây là rủi ro đã biết hay chỉ là giả định?
5. Hệ thống có thể kiểm soát hoặc phát hiện sớm hơn thế nào?
6. Cần test nào để xác nhận cải tiến?

Không yêu cầu chứng minh một tương lai giả định chắc chắn xảy ra. Mục tiêu là xác định điều kiện mà hệ thống đang phụ thuộc.

## 26. Bài thực hành C — Facilitate một learning review 75 phút

Một học viên làm Facilitator, một người làm Scribe, những người còn lại đại diện các workstream.

Yêu cầu:

- Mở đầu bằng nguyên tắc learning review.
- Dựng timeline dựa trên evidence.
- Mỗi người nêu một điều đã giúp, một điều cản trở và một điều thuận lợi do may mắn.
- Facilitator hỏi counterfactual cho ít nhất hai near misses.
- Phân biệt facts, interpretations và unknowns.
- Ghi ít nhất sáu findings có confidence.
- Tạo tối thiểu bốn action candidates có acceptance criteria.
- Chốt owner, due date và effectiveness review.
- Đọc lại findings để người tham gia sửa sai hoặc bổ sung ngữ cảnh.

## 27. Bài thực hành D — Review một action yếu

Action cũ: “Đào tạo on-call về payment incident.”

Finding liên quan: “Nhóm mất 6 phút để xác định transaction unknown vì dashboard và runbook không có chung transaction reference.”

Hãy viết lại action theo ba lựa chọn:

- **Tooling:** dashboard hoặc query hỗ trợ xác định transaction state.
- **Process:** decision tree và owner cho unknown outcome.
- **Exercise:** drill kiểm tra responder có thể phân loại giao dịch trong thời gian mục tiêu.

Chọn một action chính, ghi owner, acceptance và cách kiểm tra hiệu quả. Có thể giữ các action bổ trợ nhưng không biến “training” thành cách giải quyết duy nhất.

## 28. Mẫu learning review report

```yaml
review_id: "PIR-2026-041"
incident_id: "INC-2026-041"
service: "booking-api"
review_date: "2026-12-08"
facilitator_role: "reliability-learning-facilitator"
participants:
  - "incident-commander"
  - "booking-oncall"
  - "payment-service-owner"
  - "data-owner"
  - "communications-lead"
incident_summary: "Checkout degradation caused by elevated payment adapter timeouts"
impact_summary:
  affected_journey: "checkout"
  cohort: "region-a"
  duration: "09:02-09:38 UTC degraded; reconciliation continued until 10:12 UTC"
  transaction_state: "240 unknown outcomes reviewed and reconciled"
what_went_well:
  - finding_id: "F-01"
    summary: "Synthetic checkout detected the failure before support volume increased"
    evidence_ref: "synthetic/checkout-window"
what_hindered:
  - finding_id: "F-03"
    summary: "Transaction state required manual correlation across dashboards"
    evidence_ref: "dashboard/payment-and-booking"
luck_and_near_misses:
  - finding_id: "F-05"
    summary: "Traffic was below peak, so one remaining replica carried the load"
    classification: "timing_luck"
systemic_learnings:
  - "Unknown transaction outcomes need a shared view and documented workflow"
actions:
  - action_id: "PIR-A-01"
    owner_role: "payment-service-owner"
    due_date: "2027-01-15"
    acceptance: "Drill classifies unknown transaction states within the agreed target"
confidence_and_gaps:
  - "Provider-side event timeline remains incomplete"
next_review_date: "2027-01-22"
```

Không điền danh tính cá nhân hoặc dữ liệu khách hàng vào report đào tạo. Dùng role references và evidence refs có quyền truy cập.

## 29. Cách trình bày findings cho lãnh đạo

Executive summary không cần toàn bộ transcript. Nêu:

- Tác động và thời gian.
- Điều đã giúp giảm hậu quả.
- Friction lớn nhất.
- Near miss hoặc yếu tố may mắn cho thấy rủi ro còn tồn tại.
- Ba thay đổi ưu tiên.
- Owner, deadline và cách kiểm chứng.
- Residual risk cần chấp nhận hoặc đầu tư.

Ví dụ:

“Incident được phát hiện sớm nhờ synthetic checkout và được giới hạn phạm vi nhờ pause promotion. Reconciliation hoàn tất sau khi service phục hồi. Tuy nhiên, nhóm mất thời gian xác định transaction unknown vì thiếu một view dùng chung. Một replica còn lại đủ phục vụ do traffic thấp hơn peak; đây là điều kiện thuận lợi, chưa chứng minh capacity dự phòng đạt yêu cầu. Ưu tiên tiếp theo là cải thiện transaction-state visibility, kiểm thử peak capacity và diễn tập provider escalation.”

## 30. Anti-pattern trong post-incident analysis

| Anti-pattern | Vì sao gây hại | Cách sửa |
| --- | --- | --- |
| Chỉ liệt kê lỗi | Bỏ qua năng lực đã giúp hệ thống phục hồi | Ghi cả success, friction và luck |
| “Ai đã làm sai?” | Tạo phòng thủ và giảm chia sẻ | Hỏi điều kiện, thông tin và áp lực tại thời điểm đó |
| Hindsight bias | Dùng kiến thức sau incident để đánh giá quyết định trước đó | Reconstruct decision context |
| Root cause duy nhất | Đơn giản hóa hệ thống nhiều yếu tố | Ghi contributing conditions và interactions |
| Gọi control là luck | Không nhận diện năng lực cần giữ | Xác định control có thiết kế/test/owner không |
| Gọi luck là resilience | Để tổ chức tiếp tục phụ thuộc vào ngẫu nhiên | Counterfactual và action giảm dependency |
| Action “cẩn thận hơn” | Không thay đổi hệ thống | Action có control, owner và acceptance |
| Đếm action items để đo thành công | Khuyến khích tạo task nhỏ, ít tác động | Đo effectiveness và repeat failure |
| Chỉ mời quản lý | Thiếu góc nhìn người trực tiếp làm việc | Mời responder và domain owners |
| Bỏ qua unknowns | Tạo câu chuyện chắc chắn giả | Ghi confidence và evidence gaps |
| Review thành buổi điều tra cá nhân | Làm mất mục tiêu học hỏi | Tách quy trình chuyên trách khi cần |
| Đóng action khi merge code | Không chứng minh hiệu quả vận hành | Chạy drill hoặc effectiveness review |

## 31. Checklist trước khi kết thúc learning review

- [ ] Timeline có source và timestamp.
- [ ] Facts, interpretations và unknowns được tách.
- [ ] Có findings về điều đã làm tốt.
- [ ] Có findings về điều cản trở.
- [ ] Có findings về may mắn và near miss.
- [ ] Engineered controls được phân biệt với luck.
- [ ] Counterfactual có cơ chế và phạm vi cụ thể.
- [ ] Người tham gia có cơ hội bổ sung hoặc phản biện.
- [ ] Findings có evidence và confidence.
- [ ] Action items thay đổi system conditions.
- [ ] Mỗi action có owner, due date và acceptance.
- [ ] Có effectiveness review.
- [ ] Residual risks và evidence gaps được ghi.
- [ ] Report được review theo access/retention policy.

## 32. Bài nộp và rubric

### 32.1. Artifact cần nộp

1. Incident timeline đã xác minh.
2. Ít nhất năm findings về điều đã làm tốt.
3. Ít nhất năm findings về điều cản trở.
4. Ít nhất bốn findings về may mắn/near miss.
5. Bảng phân biệt control, adaptation và luck.
6. Ba counterfactual có bằng chứng và cơ chế.
7. Learning review report.
8. Action register với owner, deadline và acceptance.
9. Kế hoạch effectiveness review.
10. Executive summary nêu ba ưu tiên cải tiến.

### 32.2. Rubric

| Năng lực | Trọng số | Đạt khi |
| --- | ---: | --- |
| Evidence and timeline | 15% | Mốc, source, context và confidence rõ |
| What went well | 15% | Findings cụ thể, giải thích năng lực cần giữ |
| What hindered | 15% | Tìm system conditions, không dừng ở lỗi cá nhân |
| Luck and near misses | 20% | Phân biệt luck với control/adaptation và nêu counterfactual |
| Learning quality | 15% | Có interactions, uncertainty và decision context |
| Actions and verification | 20% | Action có owner, acceptance và effectiveness review |

Điều kiện bắt buộc: không quy lỗi cá nhân thay cho phân tích hệ thống; không gọi may mắn là kiểm soát; không coi action hoàn thành là bằng chứng đã giảm rủi ro.

## 33. Troubleshooting

| Vấn đề | Nguyên nhân có thể | Hành động |
| --- | --- | --- |
| Người tham gia im lặng | Lo ngại bị đánh giá hoặc phiên review thiếu an toàn | Nhắc mục tiêu, cho phép viết trước, hỏi theo role/context |
| Chỉ có một câu chuyện nguyên nhân | Facilitator chốt quá sớm | Tách facts, hypotheses và alternate explanations |
| Không tìm được evidence | Retention hoặc observability gap | Ghi gap thành finding và cải thiện evidence capture |
| Finding quá chung | Thiếu context hoặc effect | Thêm observation, context, evidence, effect và follow-up |
| Mọi kết quả tốt bị gọi là luck | Chưa xác định control | Kiểm tra thiết kế, owner, test và khả năng lặp lại |
| Không ai nhận action | Action quá rộng hoặc thiếu authority | Chia scope, chỉ định accountable role và dependency |
| Action chỉ là training | System condition chưa được xử lý | Xem tooling, workflow, access và automation |
| Review kéo dài | Không có scope/timebox | Tách incident narrative, findings và action prioritization |
| Bất đồng về ký ức | Evidence không đầy đủ hoặc clock khác nhau | Ghi nhiều perspectives, đối chiếu nguồn và confidence |
| Report lộ dữ liệu | Copy raw logs/customer data | Redact và dùng restricted evidence references |
| Action đóng nhưng lỗi lặp lại | Acceptance chỉ kiểm tra code/change | Thêm operational drill và effectiveness review |

## 34. Ghi nhớ

Một learning review đầy đủ cần ghi nhận điều đã giúp hệ thống phản ứng tốt, điều làm công việc khó hơn và những kết quả thuận lợi do may mắn hoặc near miss. Bằng chứng và bối cảnh quan trọng hơn câu chuyện đơn giản về một nguyên nhân. Hãy phân biệt control được thiết kế với adaptation của người tham gia và luck không thể bảo đảm. Dùng counterfactual để tìm nơi hệ thống đang phụ thuộc vào thời điểm thuận lợi, một chuyên gia tình cờ online hoặc một dependency chưa được kiểm chứng. Viết findings không đổ lỗi nhưng vẫn rõ trách nhiệm cải tiến. Chuyển bài học thành action thay đổi điều kiện hệ thống, có owner, acceptance và effectiveness review. Mục tiêu cuối cùng không phải là chứng minh incident đã kết thúc tốt; đó là làm cho lần ứng phó tiếp theo ít phụ thuộc vào may mắn hơn và có khả năng học từ cả thành công lẫn khó khăn.
