# Phân biệt nhật ký xử lý trực tiếp với báo cáo sau sự cố

Trong lúc dịch vụ thanh toán đang lỗi, một kỹ sư ghi: “09:17 – nghi vấn do cấu hình retry mới; đang so sánh trace và chuẩn bị rollback”. Sau khi hệ thống đã khôi phục, đội điều tra mới xác minh rằng chính tổ hợp **retry không giới hạn và timeout ở dependency** làm gia tăng tải, kéo theo hàng đợi xử lý đơn. Hai câu này có thể cùng đúng **ở hai thời điểm hiểu biết khác nhau**. Nếu sửa câu ghi lúc 09:17 thành “đã xác định nguyên nhân” sau khi có kết luận, hồ sơ sẽ mất dấu điều mà đội thực sự biết và quyết định trong lúc ứng phó.

Đây là sự khác biệt nền tảng giữa **nhật ký xử lý trực tiếp (live incident log, incident timeline/scribe log)** và **báo cáo sau sự cố (postmortem, incident review)**:

- **Nhật ký xử lý trực tiếp** ghi các sự kiện, quan sát, giả thuyết, quyết định và hành động **theo thời gian trong khi incident còn diễn ra**. Nó phục vụ điều phối, chuyển ca, truyền thông và truy vết.
- **Báo cáo sau sự cố** dùng dữ liệu đã thu thập và kiểm chứng **sau khi dịch vụ ổn định** để giải thích tác động, diễn biến, các yếu tố góp phần gây lỗi, điều đã giúp hoặc cản trở ứng phó, và kế hoạch cải tiến có thể đo được.

Trong module **DEVOPS_INCIDENT_MANAGEMENT**, phân biệt hai tài liệu giúp đội vận hành đi từ phát hiện và phân cấp mức ảnh hưởng qua Incident Command, điều tra, giảm thiểu, xác nhận khôi phục đến truyền thông và học hỏi sau sự cố. Nhật ký tốt giúp viết **postmortem không đổ lỗi**; postmortem tốt biến bằng chứng thành cải tiến runbook, cảnh báo, triển khai và nội dung diễn tập ứng phó.

**Mục tiêu học tập:** Sau bài này, bạn có thể lựa chọn thông tin phù hợp với từng tài liệu; ghi timeline có thời gian, nguồn, mức chắc chắn và trách nhiệm; phân biệt nhận định trong thời điểm ứng phó với kết luận hậu kiểm; xây dựng postmortem trung thực, không quy lỗi cá nhân; và kết nối các phát hiện với hành động cải tiến có owner, thời hạn và cách xác minh.

## 1. So sánh hai loại tài liệu theo mục đích

| Tiêu chí | Nhật ký xử lý trực tiếp | Báo cáo sau sự cố |
|---|---|---|
| **Câu hỏi chính** | “Vừa xảy ra chuyện gì, đội biết gì, đã làm gì, tiếp theo ai làm gì?” | “Sự cố ảnh hưởng thế nào, vì sao diễn biến như vậy và hệ thống cần được cải thiện ở đâu?” |
| **Thời điểm soạn** | **Trong quá trình ứng phó**, cập nhật liên tục qua mỗi sự kiện/nhịp điều phối. | **Sau khi tác động được kiểm soát và có thời gian phân tích**, có thể còn cập nhật khi bằng chứng mới xuất hiện. |
| **Dữ liệu chủ đạo** | Tín hiệu đang quan sát, alert, nhận định tạm thời, quyết định, owner, hành động và kết quả sơ bộ. | Timeline được đối chiếu, tác động được lượng hóa, phân tích cơ chế, yếu tố góp phần và action item. |
| **Mức chắc chắn** | Có nhiều thông tin chưa biết, giả thuyết có thể sai; phải gắn nhãn rõ. | Kết luận cần dựa trên bằng chứng, vẫn phải ghi điểm chưa xác định và giới hạn điều tra. |
| **Người sử dụng ngay** | Incident Commander (IC), Technical Lead, người giữ timeline, nhóm trực, Communications Lead. | Nhóm kỹ thuật, SRE/DevOps, lãnh đạo liên quan, owner hệ thống, đội kiểm soát và người phụ trách cải tiến. |
| **Tốc độ và độ hoàn chỉnh** | Ưu tiên **kịp thời, rõ người hành động, không cản trở giảm thiểu**. | Ưu tiên **cấu trúc, đối chiếu nguồn, giải thích và hành động bền vững**. |
| **Cách sửa** | Ghi bổ sung/hiệu chỉnh có lịch sử; không xóa suy nghĩ đã có ở thời điểm cũ. | Có thể biên tập, phản biện, bổ sung bằng chứng; lưu phiên bản và nguồn thay đổi. |
| **Kết quả mong đợi** | Một dòng thời gian đáng tin cậy giúp phản ứng nhanh và chuyển ca an toàn. | Một bản học hỏi có mục tiêu để phòng ngừa, phát hiện và ứng phó tốt hơn. |
| **Không phải** | Bản kết luận cuối về root cause hay bài viết công khai hoàn chỉnh. | Bản sao nguyên văn chat, bảng quy trách nhiệm hoặc danh sách mọi lệnh đã gõ. |

**Một nhật ký tốt không tự động là một postmortem tốt.** Nhật ký có thể gồm hàng trăm sự kiện; người viết hậu kiểm vẫn phải phân tích quan hệ giữa các sự kiện, tác động và nguyên nhân, nêu bất định và chọn hành động cải tiến.

**Một postmortem tốt không được thay thế nhật ký gốc.** Tường thuật hậu kiểm thường mạch lạc hơn, nhưng nếu chỉ giữ bản kể lại cuối cùng, tổ chức khó hiểu tại sao những quyết định trước đó được đưa ra dựa trên dữ liệu còn thiếu.

## 2. Hai tài liệu nằm ở đâu trong vòng đời sự cố?

~~~mermaid
flowchart TD
    A["Phát hiện và triage"] --> B["Declare / Incident Command"]
    B --> C["Điều tra và giảm thiểu"]
    C --> D["Theo dõi, xác nhận phục hồi"]
    D --> E["Đóng điều phối và bàn giao"]
    E --> F["Postmortem: phân tích bằng chứng"]
    F --> G["Action items, runbook, diễn tập"]
    G --> H["Theo dõi hiệu quả và cải tiến liên tục"]
    L["Live incident log: bắt đầu từ tín hiệu đầu tiên"] -.-> A
    L -.-> B
    L -.-> C
    L -.-> D
    L -.-> E
    L --> F
~~~

Khi alert xuất hiện, đội có thể tạo **bản ghi sự kiện ban đầu** ngay cả trước khi declare. Khi incident được công bố, người giữ timeline tiếp tục ghi liên tục các quyết định cho đến phục hồi và bàn giao. Sau đó, postmortem dùng các bản ghi này cùng log kỹ thuật, metrics, dữ liệu nghiệp vụ và phản ánh khách hàng để kiểm chứng lại.

Thời điểm bắt đầu viết postmortem có thể là lúc hệ thống đã ổn định, **không bắt buộc phải chờ mọi action item hoàn tất**. Việc đóng điều phối khẩn cấp cũng không đồng nghĩa báo cáo hậu kiểm hay sửa chữa dài hạn đã xong.

### Hai lớp dữ liệu, hai thời điểm hiểu biết

Cần phân biệt:

1. **Sự kiện thực tế**: chẳng hạn checkout bắt đầu lỗi lúc 09:03.
2. **Lúc đội phát hiện/quan sát**: alert phát lúc 09:07, kỹ sư đọc lúc 09:09.
3. **Lúc quyết định được đưa ra**: IC tuyên bố incident lúc 09:12.
4. **Lúc có bằng chứng xác minh hậu kiểm**: ngày hôm sau, đối soát trace xác định tác động thật sự bắt đầu lúc 09:03 thay vì ước lượng 09:04.

Live log cần giữ lại cả bốn loại thông tin khi có; postmortem giải thích **sự khác biệt giữa chúng**. Đừng gộp thời điểm sự kiện với thời điểm ghi nhật ký hoặc thời điểm một kỹ sư tìm thấy chứng cứ.

## 3. Nhật ký xử lý trực tiếp: cần ghi gì để hỗ trợ ứng phó?

Nhật ký trực tiếp là **dòng các sự kiện có dấu thời gian**, với cấu trúc đủ ngắn để ghi khi áp lực cao. Nó cần hỗ trợ người mới vào kênh trả lời nhanh:

- Incident đang có tác động gì, mức severity nào và trạng thái nào?
- IC, Technical Lead, Communications Lead và người ghi timeline là ai?
- Đã quan sát được gì, thông tin nào là giả thuyết?
- Quyết định nào đã được đưa ra, do ai, dựa trên bằng chứng gì?
- Hành động đang chạy ở đâu, ai sở hữu, khi nào sẽ biết kết quả?
- Có thay đổi production nào đáng chú ý, rủi ro và cách đảo ngược ra sao?
- Khi nào cập nhật tiếp, ai cần được thông báo?

### 3.1. Những loại dòng nên có

| Loại sự kiện | Thông tin cần ghi | Ví dụ ngắn |
|---|---|---|
| **DETECTION** | Nguồn cảnh báo, mốc và dấu hiệu tác động. | 09:07 alert checkout success rate giảm. |
| **IMPACT** | Phạm vi, mức tác động, nguồn và mức tin cậy. | 09:09 xác nhận lỗi thanh toán vùng A khoảng 18%. |
| **DECLARATION / SEVERITY** | Incident ID, người công bố, severity tạm thời, kênh điều phối. | 09:12 IC declare SEV2. |
| **HYPOTHESIS** | Giả thuyết, căn cứ và thông tin cần kiểm tra; không ghi như kết luận. | 09:17 nghi ngờ policy retry sau deploy. |
| **DECISION** | Quyết định, người phê duyệt, lý do, rủi ro được xét. | 09:21 quyết định rollback cấu hình retry. |
| **ACTION** | Người thực hiện, mốc bắt đầu, trạng thái và cách hoàn nguyên. | 09:23 on-call bắt đầu rollback. |
| **OBSERVATION / RESULT** | Số liệu sau hành động, kể cả tác động không mong muốn. | 09:27 5xx giảm nhưng queue còn tồn. |
| **STATE TRANSITION** | Trạng thái trước/sau, điều kiện chuyển, IC xác nhận. | 09:31 chuyển Monitoring và mở kiểm tra. |
| **COMMUNICATION** | Đối tượng, nội dung tóm tắt, mốc gửi và kỳ cập nhật sau. | 09:15 status page ghi đang điều tra. |
| **RECOVERY** | Bằng chứng SLI, giao dịch, backlog/dữ liệu, cửa sổ ổn định và người xác nhận. | 09:46 IC xác nhận phục hồi. |
| **HANDOFF / CLOSURE** | Ai nhận trách nhiệm tiếp, tồn đọng, rủi ro, đường liên hệ. | 10:01 đóng điều phối, giao điều tra hậu kiểm. |

**Nhật ký không phải transcript đầy đủ của mọi lời nói.** Một câu nói lặp, nhận xét cá nhân hoặc chi tiết không làm thay đổi quyết định có thể không cần đưa vào timeline chính. Ngược lại, một quyết định rollback ảnh hưởng production phải được ghi, dù diễn ra chỉ trong cuộc gọi và chưa có ticket.

### 3.2. Mẫu một dòng có tính hành động

~~~text
<thời điểm có offset> | <LOẠI> | <sự kiện / bằng chứng>
| owner / người quyết định | trạng thái / kết quả | next check / link
~~~

Ví dụ:

~~~text
2026-12-01T09:21:00+07:00 | DECISION |
IC phê duyệt rollback cấu hình retry do checkout thất bại 18%
| Owner: on-call payment | Chờ xác minh tác động
| Kiểm tra success rate, timeout và queue lúc 09:28
~~~

Tại thời điểm đó không nên ghi “rollback chắc chắn sẽ sửa lỗi”. Việc can thiệp là quyết định **dựa trên giả thuyết và cân nhắc rủi ro**; hiệu quả sẽ được đo bằng sự kiện kết quả sau đó.

### 3.3. Ưu tiên thông tin thiết yếu trong SEV cao

Khi SEV1 hoặc nhiều nhóm cùng ứng phó, người giữ timeline ưu tiên ghi **mốc quan trọng và quyết định có hệ quả** trước: declare, severity, impact, thay đổi production, sự kiện tái phát, chuyển trạng thái và thông báo. Có thể bổ sung link và chi tiết kỹ thuật sau nếu đánh dấu rõ **thời điểm sự kiện thực tế** và **thời điểm ghi bù**.

Không nên yêu cầu người trực dừng xử lý để nhập một form dài. Nếu công cụ quản lý incident lỗi, IC sử dụng kênh dự phòng có kiểm soát, sau đó đồng bộ nhật ký và ghi nguồn gốc bổ sung.

## 4. Ai ghi, ai quyết định và ai công bố?

| Vai trò | Trách nhiệm với live log | Trách nhiệm với postmortem |
|---|---|---|
| **Incident Commander (IC)** | Quyết định mức độ, trạng thái, ưu tiên, phân công và nhịp cập nhật; xác nhận các mốc quan trọng. | Xác minh câu chuyện điều phối, tham gia phân tích quyết định và bảo đảm action item có owner. |
| **Scribe / Timeline keeper** | Ghi sự kiện, thời điểm, owner, liên kết và lý do; yêu cầu làm rõ khi cuộc họp có nhiều lệnh trái nhau. | Cung cấp lịch sử gốc, giải thích nguồn và đánh dấu chỗ thiếu hoặc bất đồng timestamp. |
| **Technical Lead / SME** | Cung cấp kết quả kiểm tra, giả thuyết, thay đổi, rủi ro và bằng chứng giảm thiểu/phục hồi. | Phân tích cơ chế lỗi, dữ liệu kỹ thuật, yếu tố góp phần và biện pháp phòng ngừa. |
| **Communications Lead** | Ghi thời điểm thông báo nội bộ/khách hàng và nội dung cam kết kỳ cập nhật. | Đánh giá chất lượng, độ kịp thời và tính nhất quán của thông điệp theo sự thật lúc đó. |
| **Service owner / SRE / facilitator** | Hỗ trợ quyền truy cập dashboard/runbook và bàn giao. | Điều phối phiên học hỏi, chủ trì phản biện không đổ lỗi, theo dõi tính khả thi của hành động. |

Trong nhóm nhỏ, một người có thể kiêm nhiệm; tuy nhiên phải có **người chịu trách nhiệm ghi** và **người chịu trách nhiệm ra quyết định** rõ ràng. Scribe không tự biến một giả thuyết của kỹ sư thành kết luận chính thức. IC cũng không phải tự xác minh mọi chỉ số kỹ thuật: quyết định phục hồi cần người có chuyên môn cung cấp bằng chứng.

### Khi IC đổi ca

Live log là tài liệu chính để bàn giao: tác động hiện tại, các biện pháp đang chạy, việc nào chờ kiểm tra, rủi ro và mốc cập nhật. Ghi cả sự kiện **commander_changed** với người giao/nhận và xác nhận. Postmortem sau này có thể xem liệu handoff có làm mất bối cảnh hoặc trì hoãn phản ứng, nhưng không biến việc bàn giao thành “lỗi của người ca sau”.

## 5. Ví dụ nhật ký xử lý trực tiếp: checkout vùng A

Giả định hệ thống checkout có payment-gateway và order-worker. Một thay đổi retry khiến một phần giao dịch gặp timeout. Các thời điểm, ngưỡng và tên dịch vụ dưới đây là **dữ liệu minh họa** cho việc ghi nhận, không phải sự kiện thực của doanh nghiệp.

### 5.1. Bản live log trong lúc incident diễn ra

| Thời gian UTC+07:00 | Sự kiện được ghi tại thời điểm đó | Trạng thái hiểu biết / hành động |
|---|---|---|
| **09:00** | Có deploy cấu hình retry cho payment-gateway theo kế hoạch. | Change event; **chưa** xác nhận deploy là nguyên nhân. |
| **09:04** | Dashboard 1 phút cho thấy checkout success rate giảm; thời điểm ảnh hưởng **ước lượng từ 09:04**. | IMPACT, mức chắc chắn **estimated**. |
| **09:07** | Alert tỷ lệ thành công kích hoạt, chứa link dashboard. | DETECTION theo quy ước “tín hiệu giám sát đủ hành động”. |
| **09:09** | On-call acknowledge, xác nhận tỷ lệ lỗi khoảng 18% ở vùng A. | IMPACT đã thấy rõ; kiểm tra các phân đoạn. |
| **09:12** | IC declare **INC-2026-071**, SEV2 tạm thời, mở kênh ứng phó. | DECLARED; phân vai kỹ thuật, truyền thông, scribe. |
| **09:15** | Thông báo “đang điều tra ảnh hưởng checkout vùng A”, cập nhật tiếp 09:30. | COMMUNICATION; **chưa** tuyên bố nguyên nhân. |
| **09:17** | Log/traces cho thấy nhiều timeout; đội **nghi ngờ** retry policy mới. | HYPOTHESIS, cần so sánh trước/sau deploy. |
| **09:21** | IC duyệt rollback retry policy; đã kiểm tra nguy cơ đối với giao dịch dở dang. | DECISION, có owner và tiêu chí đo sau thay đổi. |
| **09:23** | On-call payment bắt đầu rollback có kiểm soát. | ACTION in progress. |
| **09:27** | Rollback hoàn tất; tỷ lệ lỗi giảm, nhưng một phần giao dịch còn trong hàng đợi. | OBSERVATION; **chưa** nói đã phục hồi. |
| **09:31** | Queue bắt đầu giảm, synthetic checkout thành công; IC chuyển **MONITORING** với cửa sổ quan sát 15 phút. | Có bằng chứng giảm tác động và kế hoạch xác minh. |
| **09:39** | Kiểm tra các vùng/tenant, queue tiếp tục giảm; chưa thấy lỗi tái phát. | MONITORING, next check 09:46. |
| **09:46** | Đủ cửa sổ 15 phút, checkout E2E thành công, queue và đối soát đạt tiêu chí; IC xác nhận phục hồi. | RECOVERED/RESOLVED. |
| **09:50** | Communications Lead gửi thông báo phục hồi theo phạm vi đã xác minh. | PUBLIC UPDATE, tách khỏi mốc phục hồi. |
| **10:01** | IC ghi rủi ro còn lại, giao owner postmortem/runbook, đóng điều phối khẩn cấp. | CLOSED; follow-up vẫn có thể đang mở. |

**Điều live log cho biết ngay khi ứng phó:** Tại 09:17 chỉ có nghi vấn; tại 09:27 rollback đã giảm tỷ lệ lỗi nhưng chưa xử lý toàn bộ hậu quả; tại 09:46 IC dựa trên bộ tiêu chí phục hồi để ra quyết định. Điều này quan trọng hơn một câu tóm tắt sau này “đội rollback và mọi thứ được sửa”.

**Điều live log chưa thể kết luận:** Có thật retry policy gây ra toàn bộ lỗi không, vì sao cơ chế kiểm tra trước deploy không phát hiện được, liệu có những nhóm ít traffic bị bỏ sót và action item nào ngăn tái phát? Đó là câu hỏi cho phân tích sau sự cố, không bắt buộc phải có đáp án ở 09:17.

### 5.2. Cách ghi nhận ngôn ngữ chưa chắc chắn

| Câu dễ gây hiểu nhầm | Cách ghi phù hợp với bằng chứng lúc đó |
|---|---|
| “09:17 — root cause là retry policy.” | “09:17 — nghi vấn retry policy mới; đang so sánh trace và cấu hình.” |
| “09:23 — đã sửa.” | “09:23 — bắt đầu rollback; hiệu quả chưa được xác minh.” |
| “09:27 — hết sự cố vì 5xx xanh.” | “09:27 — 5xx giảm; queue chưa được xử lý hết, tiếp tục kiểm tra.” |
| “09:31 — hoàn thành khôi phục.” | “09:31 — vào Monitoring; cần đủ 15 phút ổn định và đối soát.” |
| “09:46 — nguyên nhân đã được biết.” | “09:46 — dịch vụ đạt tiêu chí phục hồi; RCA vẫn đang được điều tra.” |

Một nguồn dữ liệu có thể đổi ý nghĩa sau đối soát. **Giữ nguyên điều từng được tin với nhãn phù hợp** mới giúp postmortem phân tích đúng điều kiện ra quyết định.

## 6. Timestamp, nguồn bằng chứng và hiệu chỉnh không làm mất lịch sử

### 6.1. Bốn thời điểm không được dùng thay cho nhau

| Field gợi ý | Ý nghĩa | Ví dụ |
|---|---|---|
| **event_at** | Sự kiện thực sự xảy ra theo nguồn. | Request checkout bắt đầu lỗi 09:03:20. |
| **observed_at** | Con người hoặc hệ thống quan sát/nhận ra. | Alert được phát lúc 09:07. |
| **recorded_at** | Người ghi hoặc công cụ lưu dòng timeline. | Scribe nhập bù sự kiện lúc 09:12:30. |
| **effective_at** | Quyết định vận hành có hiệu lực. | IC quyết định rollback lúc 09:21. |

Ví dụ một dòng timeline được bổ sung sau cuộc gọi: **event_at=09:21**, **recorded_at=09:24**. Nếu chỉ lưu giờ 09:24, postmortem dễ kết luận sai rằng IC mất ba phút nữa mới quyết định.

Nên dùng **ISO 8601 kèm offset hoặc UTC** cho mọi timestamp. Khi nguồn thuộc nhiều vùng, quy đổi để so sánh trên một trục thời gian, đồng thời lưu timezone của nguồn. Đồng bộ đồng hồ rất quan trọng: nếu máy chủ lệch hai phút, thứ tự log giữa dịch vụ có thể sai dù timestamp đều trông hợp lệ.

### 6.2. Độ phân giải và mức tin cậy

Metric dạng bucket 5 phút không chứng minh lỗi bắt đầu chính xác đến giây. Nếu chỉ biết request thất bại xảy ra trong khoảng 09:00–09:05, nên ghi **impact_started_at ước lượng trong khoảng này**, không bịa ra 09:02:00 như một sự thật chắc chắn.

Mức tin cậy có thể dùng:

- **Confirmed** — có nguồn và kiểm chứng đủ để khẳng định trong phạm vi.
- **Estimated** — ước lượng theo bucket, sampling hoặc báo cáo chưa đầy đủ.
- **Hypothesis** — giải thích đang kiểm tra, chưa được xác minh.
- **Unknown** — không đủ bằng chứng, cần tiếp tục điều tra hoặc ghi hạn chế quan sát.

Postmortem phải nói rõ các phần không xác định; nó **không có nghĩa vụ tạo một nguyên nhân chắc chắn** khi dữ liệu còn thiếu.

### 6.3. Ví dụ hiệu chỉnh mốc bắt đầu sau incident

Trong live log, lúc 09:04 đội ước lượng ảnh hưởng vừa bắt đầu vì đó là bucket đầu tiên được dashboard tổng hiển thị. Khi phân tích ngày 02/12, transaction trace có đồng hồ đáng tin cậy cho thấy một chuỗi giao dịch thất bại bắt đầu từ **09:03**. Postmortem có thể sử dụng 09:03 làm mốc đã kiểm chứng, kèm giải thích và nguồn.

Không nên xóa dòng live log 09:04. Thay vào đó ghi sự kiện bổ sung:

~~~text
2026-12-02T14:10:00+07:00 | TIMELINE_CORRECTION
Trước đây: impact_started_at = 2026-12-01T09:04:00+07:00 (estimated)
Sau đối chiếu: impact_started_at = 2026-12-01T09:03:00+07:00 (confirmed)
Nguồn: transaction traces và đối soát kết quả checkout
Lý do: bucket dashboard ban đầu không chứa thời điểm request đầu tiên
Người xác minh: Technical Lead; người duyệt: owner incident review
~~~

Theo mốc ban đầu, ảnh hưởng 09:04–09:46 kéo dài **42 phút**; sau hiệu chỉnh, 09:03–09:46 là **43 phút**. Detection delay từ 09:03 đến 09:07 là **4 phút**, declaration delay từ 09:07 đến 09:12 là **5 phút**. Đây là các khoảng cho **một incident**, chưa phải chỉ số trung bình MTTD hay MTTR.

Việc nêu rõ lịch sử hiệu chỉnh không làm giảm độ tin cậy; ngược lại, nó cho biết vì sao các phiên bản báo cáo có số liệu khác nhau.

### 6.4. Mẫu sự kiện có cấu trúc

~~~yaml
incident_id: INC-2026-071
event_id: evt-017
event_type: mitigation_decision
event_at: '2026-12-01T09:21:00+07:00'
recorded_at: '2026-12-01T09:21:30+07:00'
actor: 'Incident Commander'
decision: 'Rollback cấu hình retry ở payment-gateway vùng A'
reason_at_the_time: 'Checkout lỗi 18%; nghi ngờ thay đổi retry'
certainty: hypothesis
owner: 'On-call payment'
expected_signal:
  - 'Tỷ lệ giao dịch checkout thành công cải thiện'
  - 'Timeout giảm; backlog không tiếp tục tăng'
verification_due_at: '2026-12-01T09:28:00+07:00'
evidence:
  - 'Dashboard checkout SLI'
  - 'Trace các request timeout'
~~~

Các trường là **schema minh họa**, không phải cấu hình mặc định của một công cụ incident cụ thể. Link đến log/trace cần có kiểm soát truy cập; không chép dữ liệu khách hàng hoặc bí mật vào tài liệu phổ biến rộng.

## 7. Báo cáo sau sự cố: cấu trúc cho hiểu biết và cải tiến

Postmortem không phải “bản làm đẹp” của nhật ký. Nó được viết **sau khi có thể đối chiếu nhiều nguồn** và phải trả lời:

1. Sự cố ảnh hưởng người dùng và hệ thống kinh doanh **như thế nào, trong bao lâu**?
2. Các mốc phát hiện, công bố, giảm thiểu và phục hồi **được xác minh ra sao**?
3. Hệ thống đã thay đổi hoặc ở trong điều kiện nào khiến lỗi có thể xảy ra?
4. Các yếu tố kỹ thuật và tổ chức nào **góp phần** vào phát sinh, lan truyền, phát hiện chậm hoặc khôi phục chậm?
5. Hành động nào đã giúp giảm tác động; hành động nào không hiệu quả và vì sao?
6. Điều gì làm tốt và điều gì gây khó khăn trong điều phối, truyền thông và chuyển ca?
7. Cần thay đổi công cụ, thiết kế, runbook, cảnh báo và cách diễn tập gì? Ai chịu trách nhiệm, khi nào kiểm chứng?

### 7.1. Khung nội dung đề xuất

| Phần báo cáo | Nội dung cần thiết | Bẫy thường gặp |
|---|---|---|
| **Thông tin sự cố** | ID, dịch vụ, ngày, severity, owner, trạng thái đóng và các link tham chiếu. | Không có bản ghi chuẩn hoặc nhầm nhiều ticket duplicate. |
| **Tóm tắt điều hành** | Điều gì bị gián đoạn, phạm vi, thời lượng và cách phục hồi, không cần đọc cả timeline. | Chỉ nói “có lỗi kỹ thuật”, bỏ qua ảnh hưởng người dùng. |
| **Tác động và phạm vi** | Tỷ lệ/số giao dịch lỗi, vùng/tenant, SLO/SLI, dữ liệu, khách hàng, hạn chế đo lường. | Coi số alert hoặc HTTP 200 là đại diện đầy đủ cho tác động. |
| **Timeline đã kiểm chứng** | Mốc chính, nguồn, trạng thái chứng cứ và các hiệu chỉnh so với live log. | Ghi lại chat nguyên văn không có chọn lọc. |
| **Cơ chế lỗi / yếu tố góp phần** | Điều kiện kích hoạt, đường lan truyền, guard bị thiếu, ảnh hưởng phụ thuộc, độ tin cậy. | Chỉ quy về một cá nhân hoặc nói “root cause = human error”. |
| **Điều phối và truyền thông** | Dữ liệu người trực có lúc đó, quyết định, nhịp cập nhật, bàn giao, tác động đến phản ứng. | Đánh giá quyết định quá khứ bằng thông tin chỉ biết sau này. |
| **Điều làm tốt và chưa tốt** | Tín hiệu phát hiện kịp thời, rollback hữu hiệu, điểm mù quan sát, công cụ gặp trở ngại. | Viết phần “điều làm tốt” cho có hoặc chỉ liệt kê lỗi. |
| **Action items** | Thay đổi cụ thể, owner, ưu tiên, thời hạn, tiêu chí hoàn thành và cách kiểm chứng. | “Cẩn thận hơn lần sau” hoặc “đào tạo lại người trực” mà không sửa điều kiện hệ thống. |
| **Phần chưa xác minh và phụ lục** | Giả thuyết còn mở, link evidence, hạn chế dữ liệu, bản sửa và quyền truy cập. | Tạo câu chuyện chắc chắn giả để báo cáo dễ đọc. |

### 7.2. “Root cause” có thể không phải một điểm duy nhất

Trong hệ thống phân tán, sự cố thường cần **nhiều điều kiện cùng tồn tại**: thay đổi cấu hình retry, timeout của dependency, thiếu giới hạn tổng số request, thiếu SLI theo phân đoạn và guard rollback chưa kiểm tra queue. Postmortem nên mô tả **chuỗi cơ chế và các yếu tố góp phần**, thay vì ép mọi trách nhiệm vào một hàng “nguyên nhân: kỹ sư deploy sai”.

Phân biệt:

- **Trigger:** sự kiện kích hoạt, ví dụ bật retry policy lúc 09:00.
- **Mechanism:** request retry làm tải tới dependency tăng, timeout lan thành checkout thất bại.
- **Contributing factors:** giới hạn retry thiếu, canary không bao phủ một luồng thanh toán, alert chỉ dựa trên tổng tỷ lệ.
- **Detection/response factors:** alert phát 09:07, on-call acknowledge 09:09, IC declare 09:12, rollback có thể thực hiện lúc 09:23.
- **Recovery condition:** queue và dữ liệu nghiệp vụ được xác minh tới 09:46.

Một biến cố được gọi là “trigger” không có nghĩa chỉ nó gây ra hậu quả; cần bằng chứng về cơ chế và điều kiện khiến hệ thống dễ bị tác động.

## 8. Chuyển live log thành postmortem: quy trình kiểm chứng từng bước

### Bước 1 — Cố định nguồn dữ liệu để có thể truy vết

Giữ bản gốc của live log, quyết định Incident Command, trang trạng thái và các nguồn dữ liệu cần thiết. Tạo bản sao hoặc mốc phiên bản phục vụ phân tích. Nếu cần sửa vì thiếu thông tin, dùng **bản hiệu chỉnh có lịch sử**; không làm biến mất bản ghi nguyên thủy.

### Bước 2 — Lập timeline thực tế và timeline nhận biết

Đối với mỗi mốc quan trọng, hỏi:

- **Event time:** Sự kiện thực sự xảy ra lúc nào?
- **Observation time:** Khi nào người/hệ thống nhận ra?
- **Record time:** Khi nào thông tin được đưa vào kênh chính?
- **Confidence:** Đây là dữ kiện đã xác minh, ước lượng hay giả thuyết?
- **Source:** Metric bucket, log, trace, ticket, change audit, cuộc gọi hay quyết định IC?

Timeline hậu kiểm có thể dài hơn, chính xác hơn bản trực tiếp, nhưng cần giải thích những hiệu chỉnh có ý nghĩa.

### Bước 3 — Lượng hóa tác động

Đối chiếu **kết quả nghiệp vụ** (ví dụ giao dịch hoàn tất, số đơn treo, đối soát) với SLI (availability, tỷ lệ lỗi, latency). Nếu chỉ một vùng hoặc loại khách hàng chịu ảnh hưởng, phải tránh dùng số bình quân toàn hệ thống che mất nhóm đó.

Chú ý phân biệt **khoảng ảnh hưởng thật**, **thời gian từ khai báo đến phục hồi**, **thời gian Monitoring** và **thời gian tới Closed**. Các chỉ số không được dùng lẫn: thời điểm IC đóng incident không tự động là lúc người dùng được phục hồi.

### Bước 4 — Xây dựng giải thích cơ chế từ bằng chứng

Từ các log và trace, mô tả chuỗi: thay đổi nào làm trạng thái hệ thống khác đi, request đi qua đâu, dependency phản hồi thế nào, vì sao retry dẫn đến tăng tải và ảnh hưởng chuyển sang queue. Phân biệt **bằng chứng hỗ trợ** với **giả thuyết chưa loại trừ**.

Nếu kết luận chỉ là “rollback giúp phục hồi”, điều đó mới cho thấy biện pháp có ích; chưa tự chứng minh cấu hình rollback chính là root cause. Cần đối chiếu thêm trace, cấu hình, thời điểm thay đổi và dữ liệu thực tế.

### Bước 5 — Đánh giá quyết định theo dữ liệu có tại thời điểm đó

Xem lại những thông tin IC và Technical Lead **thực sự nhìn thấy** ở 09:17 và 09:21: alert nào, metric nào, hạn chế quyền can thiệp nào, nguy cơ rollback nào? Không dùng kết luận ngày hôm sau để bảo rằng họ “đáng lẽ đã biết ngay” nguyên nhân chắc chắn lúc 09:17.

### Bước 6 — Biến phát hiện thành thay đổi có thể kiểm chứng

Mỗi action item nên nêu:

- **Rủi ro hoặc khoảng trống cần giải quyết.**
- **Thay đổi cụ thể** trong code/config, giám sát, rollback guard, vận hành hay tài liệu.
- **Người/nhóm chịu trách nhiệm** và thời hạn.
- **Điều kiện chấp nhận** và cách kiểm tra sau khi triển khai.
- **Mức ưu tiên**, rủi ro còn lại và phụ thuộc nếu có.

### Bước 7 — Review, xuất bản và theo dõi

Nhờ người liên quan phản biện về dữ liệu kỹ thuật, tác động nghiệp vụ và khả năng thực thi action item. Chỉ công bố bản phù hợp với quyền truy cập, không lộ token, thông tin khách hàng hoặc nội dung nhạy cảm. Sau khi postmortem được duyệt, **theo dõi action item đến khi kiểm chứng**, không coi việc đăng báo cáo là kết thúc cải tiến.

## 9. Ví dụ tóm tắt postmortem từ cùng sự cố checkout

Đây là **bản rút gọn minh họa**, được viết giả định vào ngày 02/12 sau khi đối chiếu dữ liệu; nó không thay thế bản log trực tiếp ở mục 5.

### 9.1. Tóm tắt

**Incident:** INC-2026-071 – Checkout vùng A giảm tỷ lệ thành công ngày 01/12/2026.  
**Severity:** SEV2 trong giai đoạn ứng phó, theo đánh giá tác động giả định.  
**Tác động:** Một phần giao dịch checkout vùng A thất bại hoặc chậm; tỷ lệ lỗi tăng tới khoảng 18% trong giai đoạn cao điểm; hàng đợi đơn chịu tác động sau khi API bắt đầu cải thiện.  
**Mốc ảnh hưởng đã đối chiếu:** 09:03–09:46 (UTC+07:00) = **43 phút**.  
**Phát hiện:** Alert có thể hành động lúc 09:07 (trễ 4 phút so với tác động bắt đầu đã kiểm chứng).  
**Công bố:** IC declare lúc 09:12; **phục hồi được xác nhận** lúc 09:46; thông báo khách hàng lúc 09:50; đóng điều phối lúc 10:01.

Ở live log, thời điểm bắt đầu được **ước lượng 09:04** từ dashboard. Trong hậu kiểm, trace cho thấy **09:03** và hiệu chỉnh có ghi lý do. Không sửa hoặc loại bỏ con số cũ khỏi hồ sơ lịch sử.

### 9.2. Timeline hậu kiểm đã đối chiếu

| Mốc | Bằng chứng đã kiểm tra | Ý nghĩa |
|---|---|---|
| **09:00** | Lịch sử thay đổi cấu hình. | Retry policy mới được kích hoạt; đây là trigger nghi vấn ban đầu. |
| **09:03** | Transaction trace và đối soát checkout. | Mốc ảnh hưởng thực tế đầu tiên được xác minh; hiệu chỉnh 09:04 ban đầu. |
| **09:07** | Lịch sử rule giám sát. | Tín hiệu alert đầu tiên đủ hành động. |
| **09:12** | Bản ghi công bố và phân vai. | IC declare SEV2, khởi động Incident Command. |
| **09:17** | Live log và traces lúc đó. | Đội **nghi ngờ** policy retry; không thể ghi thành kết luận đã có lúc này. |
| **09:21–09:27** | Audit quyết định/rollback và dashboard sau thay đổi. | Biện pháp rollback được phê duyệt và thực hiện; tỷ lệ lỗi giảm. |
| **09:31–09:46** | Checklist monitoring, kết quả E2E và đối soát queue. | 15 phút xác minh ổn định và xử lý hậu quả, kết thúc bằng recovered. |
| **09:50–10:01** | Status update và bản ghi đóng. | Truyền thông phục hồi và bàn giao follow-up; không phải mốc impact end. |

### 9.3. Cơ chế và yếu tố góp phần (minh họa)

Đối chiếu cấu hình, trace và số liệu cho thấy **retry policy mới cho phép quá nhiều retry liên tiếp khi payment-gateway timeout**. Khi dependency chậm, các request giữ tài nguyên lâu hơn, retry làm tăng áp lực và đẩy tỷ lệ checkout lỗi lên. Một phần giao dịch phải xử lý lại qua order-worker khiến queue tiếp tục tồn tại sau khi timeout giảm.

Những yếu tố góp phần giả định được kiểm chứng trong ví dụ:

1. Canary trước rollout chưa chạy đủ các kiểu timeout của cổng thanh toán, nên không mô phỏng được bão retry.
2. Giới hạn retry và timeout tổng thể chưa tạo thành một ngân sách thời gian rõ ràng cho toàn bộ user journey.
3. Dashboard tổng quan chú trọng HTTP 5xx hơn **kết quả thanh toán và queue hậu quả**, khiến điều kiện phục hồi cần thêm kiểm chứng.
4. Runbook có hướng rollback nhưng chưa yêu cầu người thực hiện soát tính tương thích với các giao dịch đang chờ xử lý.

**Không phải lỗi của một cá nhân.** Một kỹ sư làm thay đổi trong quy trình cho phép, hệ thống kiểm thử và guard chưa bao phủ đủ điều kiện rủi ro, và đội ứng phó quyết định bằng thông tin đang có. Báo cáo phải chỉ ra cách **thiết kế điều kiện an toàn tốt hơn**, không đơn giản kết luận “người deploy đã bất cẩn”.

### 9.4. Điều làm tốt và điều cần cải thiện

**Điều làm tốt:** Alert hướng người dùng phát sau khoảng 4 phút; IC được chỉ định rõ; rollback có người phê duyệt và kiểm tra hiệu quả; đội chưa vội tuyên bố recovered khi queue vẫn còn; truyền thông có mốc cập nhật.

**Điều cần cải thiện:** Canaries thiếu kịch bản dependency timeout; chưa có giới hạn retry rõ; dashboard có độ trễ/độ phân giải khiến impact start ban đầu ước lượng; checklist xác minh phục hồi cần tiêu chí dữ liệu được tài liệu hóa tốt hơn.

### 9.5. Action items có kiểm chứng

| Phát hiện | Hành động cụ thể | Owner minh họa | Hạn minh họa | Tiêu chí hoàn thành |
|---|---|---|---|---|
| Retry có thể khuếch đại timeout. | Đặt giới hạn số lần retry, ngân sách timeout tổng và cơ chế backoff/jitter phù hợp. | Đội payment-platform | 10/12/2026 | Kiểm thử lỗi dependency chứng minh không tạo retry storm và user journey suy giảm có kiểm soát. |
| Canary thiếu tình huống lỗi phụ thuộc. | Thêm kịch bản timeout, failover và partial response vào bài kiểm tra trước rollout. | Đội checkout | 12/12/2026 | Pipeline chặn bản cấu hình tái hiện lỗi, có bằng chứng run thử. |
| Bỏ sót tín hiệu queue và giao dịch. | Bổ sung dashboard SLI nghiệp vụ, queue age và đối soát vào runbook phục hồi. | Đội SRE | 15/12/2026 | Diễn tập API xanh nhưng queue chưa ổn: không được xác nhận recovered. |
| Impact start được ước lượng từ bucket thô. | Cải thiện nguồn event timestamp và dashboard theo vùng, ghi độ phân giải/độ trễ pipeline. | Đội observability | 18/12/2026 | Truy vết được thời điểm giao dịch lỗi đầu tiên và phân biệt event time/ingestion time. |
| Nguy cơ rollback với giao dịch tồn đọng. | Bổ sung guard dữ liệu và cách rollback an toàn vào runbook. | Chủ sở hữu dịch vụ checkout | 20/12/2026 | Game day rollback có giao dịch pending, dữ liệu không thất lạc hoặc ghi trùng. |

Các ngày và owner chỉ là **ví dụ cho cách thiết kế hành động**, không phải cam kết của một đội thực tế. Trong báo cáo thật, owner phải đồng ý, hành động có ticket theo dõi và phải được đánh giá hiệu quả sau khi hoàn thành.

## 10. Cách giữ hai tài liệu nhất quán mà không làm chúng giống hệt nhau

### 10.1. Liên kết nguồn, không sao chép toàn bộ

Mỗi dòng quan trọng trong postmortem nên trỏ về một hoặc nhiều nguồn: live log, trace, dashboard, audit deploy, status page, ticket khách hàng. Có thể có bảng ánh xạ:

| Nội dung hậu kiểm | Dữ liệu nguồn từ live log | Bằng chứng bổ sung cần đối chiếu |
|---|---|---|
| Tác động bắt đầu lúc 09:03 | Dòng 09:04 ghi ước lượng ban đầu. | Transaction trace và đối soát; correction event. |
| Đội detect lúc 09:07 | Dòng alert 09:07. | Lịch sử alert phát và pipeline paging. |
| IC declare lúc 09:12 | Dòng decision/declare 09:12. | Ticket incident, kênh điều phối. |
| Rollback làm tỷ lệ lỗi giảm | Dòng 09:21, 09:23, 09:27. | Audit config và SLI trước/sau, xét biến gây nhiễu. |
| Đã phục hồi lúc 09:46 | Dòng monitoring và recovered. | E2E, phân đoạn vùng A, queue/đối soát, cửa sổ ổn định. |
| Retry policy làm khuếch đại timeout | Dòng 09:17 chỉ là nghi vấn. | Phân tích trace, cấu hình và kiểm thử xác minh sau incident. |
| Hành động cần cải tiến | Có thể live log chứa rủi ro/ý tưởng. | Review kỹ thuật, mức ưu tiên, owner và tiêu chí kiểm chứng. |

Không phải mọi dòng live log đều trở thành một dòng postmortem. Người viết chọn mốc **có ý nghĩa nhân quả, ảnh hưởng đến quyết định hoặc thay đổi kết quả**. Nhưng điều đã chọn phải có thể truy ngược.

### 10.2. Khi nào được sửa tài liệu nào?

- **Live log:** cập nhật sự kiện mới và bổ sung ghi chú; các thay đổi sau nên là **correction/addendum có thời điểm, nguồn và lý do**. Không viết lại toàn bộ ngày hôm trước theo kiến thức sau này.
- **Draft postmortem:** có thể sửa nội dung, kết luận và cấu trúc trong quá trình review, nhưng phải giữ nguồn và lịch sử phiên bản khi thay đổi mốc/ảnh hưởng quan trọng.
- **Published postmortem:** nếu phát hiện dữ kiện mới, phát hành bản cập nhật có changelog hoặc phần đính chính, thông báo người cần biết khi kết luận tác động lớn đổi.
- **Action item tracker:** cập nhật trạng thái công việc thường xuyên mà **không cần reopen incident** chỉ vì việc sửa dài hạn chưa xong.

Khi hai tài liệu có số liệu khác nhau, cần ghi **số liệu nào là ước lượng ban đầu, số liệu nào đã kiểm chứng và vì sao**; không chỉ chọn số đẹp hơn.

## 11. Live log, chat điều phối, status page và postmortem không đồng nhất

Một incident thường để lại nhiều dấu vết:

| Nguồn | Mục đích | Giới hạn |
|---|---|---|
| **Kênh chat / bridge call** | Trao đổi nhanh, phân công và hỏi đáp. | Nhiễu, mất ngữ cảnh, khó phân biệt quyết định với nhận xét; cuộc gọi có thể không lưu đầy đủ. |
| **Live incident log** | Tóm lược có cấu trúc các mốc, quyết định, hành động, trạng thái và owner. | Có thông tin chưa chắc chắn và không đủ để xác định toàn bộ nguyên nhân. |
| **Status page / customer update** | Truyền đạt tác động, trạng thái phục hồi và thời điểm cập nhật cho đối tượng phù hợp. | Không nên chứa toàn bộ log kỹ thuật, PII, bí mật vận hành hoặc giả thuyết chưa được xác nhận. |
| **Technical telemetry** | Metrics, traces, logs, audit change và dữ liệu nghiệp vụ. | Có sampling, độ trễ, sai giờ, mất dữ liệu hoặc thiếu bối cảnh quyết định. |
| **Postmortem** | Tường thuật có kiểm chứng, phân tích hệ thống và kế hoạch cải tiến. | Không thay thế bằng chứng gốc và không phải nhật ký chi tiết mọi thao tác. |

**Một transcript chat không tự động là live log.** Khi IC nói “đã đồng ý rollback” rồi ba người thảo luận hướng khác, scribe cần xác nhận quyết định cuối cùng và ghi ai chịu trách nhiệm. Nếu chỉ tìm kiếm từ khóa “rollback” trong chat, người đọc sau này có thể nhầm một đề xuất thành hành động đã thực hiện.

**Một status page cũng không phải timeline điều tra.** Nó có thể nói “đang xác minh phục hồi” trong khi nội bộ vừa chạy nhiều lệnh kiểm tra queue và sửa failover. Người dùng cần biết **tác động và kế hoạch cập nhật**, không nhất thiết mọi chi tiết kỹ thuật.

## 12. Bảo mật, dữ liệu cá nhân và chia sẻ thông tin

Cả live log lẫn postmortem có thể chứa thông tin nhạy cảm như mã giao dịch, ID khách hàng, URL nội bộ, IP, token, log kèm dữ liệu thanh toán hoặc đánh giá rủi ro chưa công khai. Quy tắc gợi ý:

1. **Không chép secret, token, password** hoặc payload thanh toán vào nhật ký/biên bản; dùng tham chiếu có kiểm soát.
2. **Giảm tối đa PII:** thay bằng số liệu tổng hợp, ID đã ẩn danh hoặc link vào hệ thống phân quyền khi cần điều tra.
3. **Tách tài liệu nội bộ và bản dành cho khách hàng:** không công bố giả thuyết bảo mật, chi tiết khai thác hay log chứa dữ liệu của bên thứ ba.
4. **Giữ quyền truy cập phù hợp theo vai trò:** scribe, IC, kỹ sư, support và bên pháp chế có thể cần phạm vi khác nhau.
5. **Lưu vết truy cập/chỉnh sửa khi cần**, nhất là với sự cố dữ liệu hoặc có yêu cầu tuân thủ.
6. **Tuân thủ quy định lưu giữ** của tổ chức và nghĩa vụ pháp lý có liên quan; không tự xóa chứng cứ phục vụ điều tra.

Một postmortem không đổ lỗi vẫn phải **trung thực về rủi ro và quyết định**, nhưng không nhất thiết phải nêu danh tính người thao tác trong bản phổ biến rộng nếu thông tin đó không phục vụ phân tích hệ thống.

## 13. Những lỗi thường gặp khi làm hai tài liệu

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| Đợi hết incident mới bắt đầu ghi timeline. | Mất mốc quyết định, ghi nhớ sai thứ tự và thời gian. | Bắt đầu log từ phát hiện/declare, giao scribe và có kênh dự phòng. |
| Ghi toàn bộ chat làm “nhật ký”. | Quá nhiễu, không biết quyết định nào có hiệu lực. | Tóm lược event/action/owner/evidence, giữ link transcript nguồn. |
| Ghi giả thuyết thành root cause trong lúc ứng phó. | Truyền thông sai, bó hẹp điều tra và postmortem sai. | Gắn nhãn suspected/estimated/confirmed, ghi điều còn cần kiểm chứng. |
| Sửa log cũ sau khi có RCA cho “nhất quán”. | Mất khả năng kiểm tra đội đã biết gì khi ra quyết định. | Ghi correction event và dùng timeline đã xác minh trong postmortem. |
| Dùng mốc đóng làm mốc kết thúc ảnh hưởng. | Báo cáo downtime dài sai hoặc ngắn sai. | Phân biệt impact end, recovered, public announcement và closed. |
| Viết postmortem chỉ liệt kê từng phút. | Không giải thích vì sao lỗi xảy ra hoặc cần cải tiến gì. | Có phần tác động, cơ chế, yếu tố góp phần, hạn chế quan sát, action items. |
| Viết “nguyên nhân do kỹ sư bất cẩn”. | Đổ lỗi cá nhân, bỏ qua hệ thống tạo điều kiện lỗi. | Phân tích guard, công cụ, thiết kế, thay đổi, áp lực và dữ liệu lúc đó. |
| Action item kiểu “nâng cao ý thức”. | Không đo được hiệu quả, lỗi lặp lại. | Đổi thành thay đổi cụ thể với owner, deadline và tiêu chí kiểm thử. |
| Không xem lại postmortem sau khi viết. | Kết luận thiếu bằng chứng và action item không khả thi. | Review liên chức năng, link nguồn và theo dõi đến khi kiểm chứng. |
| Lộ dữ liệu nhạy cảm trong log hoặc bài hậu kiểm. | Rủi ro bảo mật và quyền riêng tư. | Dùng tài liệu phân quyền, ẩn danh, redaction và link nguồn phù hợp. |

## 14. Checklist nhanh cho người trực và người viết postmortem

### 14.1. Trong lúc incident đang diễn ra — live log

- [ ] Đã ghi **incident ID, severity, IC, người giữ timeline, kênh và trạng thái**?
- [ ] Đã tách **impact started**, **detected**, **declared**, **mitigated**, **recovered**, **closed**?
- [ ] Mỗi sự kiện quan trọng có **timestamp, múi giờ, nguồn và mức chắc chắn**?
- [ ] Giả thuyết được gắn nhãn rõ, không bị trình bày như nguyên nhân đã xác nhận?
- [ ] Mọi quyết định thay đổi production có **người phê duyệt, người thực hiện, lý do, rủi ro và cách đo hiệu quả**?
- [ ] Có **next update time**, owner đang hành động và trạng thái từng bước không?
- [ ] Đã ghi kết quả sau biện pháp, kể cả **queue, dữ liệu và luồng nghiệp vụ**, không chỉ dashboard xanh?
- [ ] Việc chuyển Monitoring/Resolved có evidence và người xác nhận?
- [ ] Những bổ sung nhập muộn có ghi rõ **event time và recorded time**?
- [ ] Đã bàn giao tồn đọng và đường liên lạc trước khi đóng?

### 14.2. Sau khi phục hồi — postmortem

- [ ] Có tóm tắt **tác động người dùng, phạm vi, thời lượng và hạn chế dữ liệu**?
- [ ] Timeline đã đối chiếu từ log/trace/metrics và có link tới bằng chứng?
- [ ] Khác biệt với ước lượng trong live log đã được giải thích bằng **correction có lịch sử**?
- [ ] Phân biệt trigger, cơ chế lỗi, yếu tố góp phần và điểm mù phát hiện/ứng phó?
- [ ] Đã đánh giá quyết định **theo thông tin đội có lúc đó**, không dùng hindsight để quy trách nhiệm?
- [ ] Đã ghi điều làm tốt, điểm cần cải thiện và **những điều chưa biết**?
- [ ] Action items có thay đổi cụ thể, owner, hạn, độ ưu tiên và cách kiểm chứng?
- [ ] Đã review với các nhóm liên quan, kiểm tra quyền truy cập và dữ liệu nhạy cảm?
- [ ] Có kế hoạch theo dõi **việc cải tiến sau khi postmortem được công bố**?

## 15. Bài tập tự kiểm tra có đáp án

### Bài 1 — Câu nào thuộc live log?

Kỹ sư viết lúc 11:14: “Nghi ngờ lỗi trong cache invalidation, đang so sánh các cache key”. Ngày hôm sau, postmortem xác minh một điều kiện race trong đường cache đã góp phần gây lỗi. Có nên sửa dòng 11:14 thành “đã xác định race condition”?

**Đáp án:** **Không.** Dòng 11:14 là giả thuyết vào thời điểm ứng phó. Giữ nguyên hoặc thêm sự kiện hiệu chỉnh/liên kết tài liệu sau điều tra; trong postmortem mô tả kết luận đã xác minh, nguồn và quá trình hình thành hiểu biết. Không làm sai lệch dữ liệu quyết định theo thời điểm.

### Bài 2 — 5xx giảm nhưng queue còn tồn

Lúc 15:20 rollback hoàn tất và 5xx về mức nền. Hàng đợi đơn vẫn tăng đến 15:35; đến 15:50 đội mới xác minh toàn bộ giao dịch đầu-cuối và dữ liệu ổn. Live log nên ghi những mốc nào và có được đặt recovered_at=15:20 không?

**Đáp án:** Ghi **ACTION/RESULT 15:20**, tiếp tục **IMPACT/OBSERVATION 15:35** và **RECOVERY 15:50** khi điều kiện phục hồi đã đạt. Không đặt recovered_at=15:20 nếu hậu quả nghiệp vụ còn vi phạm tiêu chí; postmortem cũng phải phân biệt hoàn tất rollback với kết thúc ảnh hưởng.

### Bài 3 — Tính lại thời lượng sau hiệu chỉnh

Live log ghi ảnh hưởng bắt đầu 08:10 (ước lượng), detected 08:14, declare 08:19, recovered 08:40. Postmortem tìm được event time 08:08 từ trace đáng tin cậy. Thời lượng ảnh hưởng và detection delay đã kiểm chứng là bao nhiêu? Có cần xóa mốc cũ?

**Đáp án:** Thời lượng ảnh hưởng **08:08–08:40 = 32 phút**, detection delay **08:08–08:14 = 6 phút**. Declaration delay từ detect đến declare là **5 phút**. Ghi correction 08:10 → 08:08 có lý do và bằng chứng, **không xóa** ước lượng ban đầu.

### Bài 4 — Bản ghi nào chứa giải pháp dài hạn?

Một incident đã recovered nhưng postmortem đề xuất thêm synthetic test, giới hạn retry và kiểm tra dữ liệu sau rollback. Ba việc đó nên nằm ở live log hay postmortem?

**Đáp án:** Trong **postmortem/action-item tracker**, ghi mỗi hành động cùng owner, hạn và cách xác minh. Live log có thể đã ghi các ý tưởng/rủi ro ban đầu, nhưng không phải nơi duy nhất theo dõi sửa chữa dài hạn. Không reopen incident chỉ vì các action item chưa hoàn thành.

### Bài 5 — Hindsight bias và phản hồi không đổ lỗi

Trong postmortem có câu: “On-call lẽ ra phải biết ngay lỗi do retry vì deploy vừa xong”. Phân tích này có vấn đề gì?

**Đáp án:** Đây là **hindsight bias** và dễ đổ lỗi. Tại thời điểm ứng phó, tương quan deploy–lỗi chỉ là giả thuyết; cần xem on-call có dữ liệu gì, rule nào đã phát, guard và quyền rollback ra sao. Viết lại theo cơ chế: “Tín hiệu thời điểm gợi ý retry policy, nhưng thiếu test dependency timeout và tracing nên chưa thể xác nhận ngay; bổ sung canary/trace để rút ngắn thời gian nhận biết”.

### Bài 6 — Chọn thông tin cho khách hàng

Một live log ghi một URL dashboard nội bộ, ID giao dịch cụ thể và giả thuyết về một dependency nhạy cảm. Communications Lead muốn đưa nguyên văn lên status page. Có phù hợp không?

**Đáp án:** **Không.** Status page cần mô tả tác động đã biết, việc đang thực hiện và mốc cập nhật phù hợp, không sao chép dữ liệu nhạy cảm, URL nội bộ hoặc giả thuyết kỹ thuật chưa xác minh. Giữ bằng chứng chi tiết trong hồ sơ có phân quyền.

### Bài 7 — Postmortem chỉ có timeline

Một báo cáo gồm 30 dòng mốc thời gian và kết luận “đã rollback, sự cố kết thúc”; không có tác động định lượng, phân tích yếu tố góp phần hoặc action item. Đã đủ chưa?

**Đáp án:** **Chưa.** Báo cáo mới là bản tóm timeline. Cần bổ sung phạm vi/ảnh hưởng, bằng chứng, cơ chế lỗi, các điều kiện hệ thống góp phần, quyết định trong bối cảnh, điểm mạnh/yếu của ứng phó và hành động cải tiến có owner, thời hạn, tiêu chí xác minh.

## 16. Tóm tắt nguyên tắc vận dụng

**Live incident log** trả lời: **“Trong lúc sự cố diễn ra, đội biết gì, quyết định gì và làm gì tiếp theo?”**. Nó phải kịp thời, có dấu thời gian, ghi sự thật và giả thuyết tách biệt, có người chịu trách nhiệm, và bảo toàn lịch sử khi điều tra sau này phát hiện sai số.

**Postmortem** trả lời: **“Sau khi đối chiếu bằng chứng, hệ thống đã thất bại theo cơ chế nào, điều gì giúp/cản trở ứng phó, và thay đổi nào sẽ làm nó tốt hơn?”**. Nó phải giải thích tác động và nguyên nhân theo mức chứng cứ, không đổ lỗi cá nhân, có action item đo được và được theo dõi sau khi báo cáo xuất bản.

Hai tài liệu cần **liên kết chặt chẽ nhưng không viết thay nhau**. Nhật ký trung thực bảo vệ khả năng tái dựng quyết định trong Incident Command; postmortem trung thực bảo vệ khả năng học hỏi và cải tiến. Khi kết hợp đúng, tổ chức có thể giảm thời gian phát hiện, giảm tác động, xác nhận phục hồi đáng tin hơn, viết runbook tốt hơn và diễn tập những điểm yếu thực sự của hệ thống.
