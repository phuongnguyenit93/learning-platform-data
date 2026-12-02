# Xác định sản phẩm đầu ra và trách nhiệm ở từng giai đoạn

Khi checkout production không thể thanh toán, một đội phát hiện lỗi, một đội kiểm tra cổng thanh toán, một người rollback cấu hình, một người cập nhật khách hàng và một người chuẩn bị báo cáo hậu kiểm. Nếu không xác định **mỗi giai đoạn phải tạo ra kết quả gì và ai có quyền xác nhận**, các câu hỏi quan trọng sẽ không có lời đáp: “Ai thực sự nhận trách nhiệm điều phối?”, “Bằng chứng nào cho phép chuyển sang theo dõi?”, “Ai thông báo phục hồi?”, “Sau khi đóng, ai sửa runbook?”.

Ngược lại, nếu biến mỗi giai đoạn thành một biểu mẫu dài bắt buộc điền xong mới được ứng phó, đội trực có thể mất thời gian trong khi ảnh hưởng lan rộng. Thiết kế tốt phải cân bằng **đầu ra tối thiểu để ra quyết định an toàn** với **hồ sơ đầy đủ để học hỏi và bàn giao về sau**.

Trong module **DEVOPS_INCIDENT_MANAGEMENT**, bài học thuộc chương **Vòng đời sự cố** và tập trung vào việc biến từng giai đoạn từ phát hiện, phân cấp mức độ ảnh hưởng, tổ chức Incident Command, điều tra, giảm thiểu, xác nhận khôi phục, truyền thông khẩn cấp đến postmortem không đổ lỗi, cải tiến runbook và diễn tập thành **các sản phẩm đầu ra (deliverables), tiêu chí chấp nhận và trách nhiệm rõ ràng**.

**Sau bài học, bạn có thể:**

1. Phân biệt **sản phẩm đầu ra**, **bằng chứng**, **quyết định**, **hành động** và **trạng thái** trong incident.
2. Gắn từng giai đoạn với đầu ra tối thiểu, người thực hiện, người chịu trách nhiệm phê duyệt và người nhận bàn giao.
3. Thiết kế ma trận **RACI** đủ rõ cho các vai trò Incident Commander, Technical Lead, Communications Lead, Scribe, on-call, service owner và người phụ trách hậu kiểm.
4. Xác định **điều kiện hoàn tất giai đoạn (exit criteria/definition of done)** dựa trên tác động, không chỉ dựa trên việc đã thao tác công cụ.
5. Duy trì một bộ hồ sơ có thể kiểm toán, tránh thất lạc việc tồn và cải tiến quy trình qua diễn tập.

## 1. Đầu ra là gì, và khác gì với hoạt động hay bằng chứng?

Trong quản lý incident, người trực thường nhắc “đang làm”, “đã xong” nhưng không nói rõ **xong việc gì và xong theo tiêu chuẩn nào**. Trước khi phân vai, cần phân biệt năm đối tượng:

| Khái niệm | Câu hỏi | Ví dụ với sự cố thanh toán |
|---|---|---|
| **Hoạt động (activity)** | Chúng ta đang làm gì? | Kiểm tra trace, chạy synthetic checkout, rollback feature flag. |
| **Bằng chứng (evidence)** | Điều gì chứng minh hiện trạng/kết quả? | Biểu đồ tỷ lệ giao dịch thành công, log timeout, kết quả đối soát. |
| **Quyết định (decision)** | Ai chọn hướng xử lý và dựa vào lý do gì? | IC quyết định SEV2 và phê duyệt chuyển sang Monitoring. |
| **Đầu ra (deliverable)** | Sau một chặng, người tiếp theo nhận được thứ gì hữu ích? | Bản mô tả phạm vi sự cố, kế hoạch giảm thiểu, hồ sơ phục hồi có bằng chứng. |
| **Trạng thái (state)** | Quy trình đang ở điểm kiểm soát nào? | DECLARED, RESPONDING, MONITORING, RESOLVED, CLOSED. |

**Đã thực hiện một hoạt động không đồng nghĩa đã đạt đầu ra.** Chạy rollback thành công là một hành động; đầu ra của chặng giảm thiểu là **tác động đã giảm được chứng minh** hoặc một quyết định rõ rằng biện pháp chưa hiệu quả và cần đổi hướng.

**Một tài liệu chỉ hữu dụng khi có người nhận và tiêu chí dùng được.** “Đã tạo ticket incident” chưa đủ nếu ticket không có ID, owner, phạm vi ảnh hưởng, trạng thái và bước tiếp theo. “Đã viết postmortem” chưa đủ nếu không có hành động có người phụ trách hoặc kết luận không dựa trên dữ liệu.

### Các lớp đầu ra nên tách biệt

- **Đầu ra tức thời:** đủ để IC và người trực **hành động ở phút tiếp theo**; thường chỉ vài trường quan trọng.
- **Đầu ra chuyển giao:** đủ để **người nhận ca hoặc nhóm khác** tiếp tục mà không hỏi lại toàn bộ.
- **Đầu ra hậu kiểm:** đủ để **giải thích, học hỏi, thay đổi hệ thống và kiểm chứng hiệu quả**.

Không cần đợi đầu ra hậu kiểm mới được chuyển từ điều tra sang giảm thiểu. Ngược lại, không thể dùng một câu chat ngắn thay cho bằng chứng phục hồi nếu chưa kiểm tra tác động người dùng.

## 2. Bản đồ vòng đời và đầu ra chính

Một workflow tham khảo có thể được biểu diễn như sau. Trong thực tế các nhánh điều tra, giảm thiểu và truyền thông thường chạy **song song**, và có thể quay lại khi phát hiện thông tin mới hoặc lỗi tái phát.

~~~mermaid
flowchart TD
    A["Phát hiện tín hiệu<br/>Bản ghi alert và tác động ban đầu"] --> B["Triage, phân cấp<br/>Phạm vi + severity tạm thời"]
    B --> C{"Đủ điều kiện declare?"}
    C -->|"Không"| X["Event được theo dõi<br/>Lý do và owner"]
    C -->|"Có"| D["Declare & Incident Command<br/>ID + IC + kênh + nhịp cập nhật"]
    D --> E["Điều tra<br/>Giả thuyết + evidence + quyết định"]
    E --> F["Giảm thiểu<br/>Kế hoạch + hành động + kết quả đo"]
    F --> G["Monitoring<br/>Kế hoạch kiểm tra + cửa sổ ổn định"]
    G -->|"Tái phát / chưa đạt"| E
    G -->|"Đạt recovery criteria"| H["Xác nhận phục hồi<br/>Bằng chứng + quyết định IC"]
    H --> I["Đóng điều phối<br/>Truyền thông + handoff + owner"]
    I --> J["Postmortem không đổ lỗi<br/>Phân tích + action items"]
    J --> K["Cải tiến & diễn tập<br/>Thay đổi + kết quả kiểm chứng"]
    K --> A
~~~

### Ma trận sản phẩm đầu ra theo giai đoạn

| Giai đoạn | Sản phẩm đầu ra tối thiểu | Ai chịu trách nhiệm quyết định/chấp nhận? | Ai tạo hoặc cung cấp bằng chứng? |
|---|---|---|---|
| **0. Phát hiện** | Alert/event hoặc báo cáo được xác nhận có dấu hiệu tác động, có nguồn và timestamp. | On-call phụ trách tiếp nhận. | Monitoring, support, người báo lỗi, đội quan sát. |
| **1. Triage & phân cấp** | Phạm vi đã biết/chưa biết, ước lượng impact start, severity tạm thời, quyết định escalate/declare. | On-call có thẩm quyền theo runbook; IC khi đã nhận vai trò. | On-call, service owner, SME, support. |
| **2. Declare & thiết lập chỉ huy** | Incident ID, IC, kênh điều phối, phân vai, mục tiêu, nhịp và mốc cập nhật. | IC. | On-call, điều phối viên, Scribe, Communications Lead. |
| **3. Điều tra** | Danh sách giả thuyết có mức chắc chắn, evidence, câu hỏi mở và hướng kiểm tra tiếp. | Technical Lead về kỹ thuật; IC về ưu tiên xử lý. | SME, kỹ sư, observability, dependency owner. |
| **4. Giảm thiểu** | Kế hoạch thay đổi an toàn, owner, đường lui, tiêu chí hiệu quả và kết quả sau can thiệp. | IC điều phối quyết định, người có thẩm quyền thay đổi phê duyệt theo chính sách. | Technical Lead, người thực hiện, service owner. |
| **5. Monitoring** | Kế hoạch xác minh phục hồi: SLI, luồng nghiệp vụ, phân đoạn, dữ liệu, cửa sổ, owner. | IC xác nhận vào Monitoring; Technical Lead xác minh điều kiện kỹ thuật. | On-call, SME, chủ sở hữu dữ liệu/nghiệp vụ. |
| **6. Recovery/Resolved** | Quyết định phục hồi có timestamp, phạm vi, bằng chứng và tồn đọng đã đánh giá. | IC hoặc người được ủy quyền. | Technical Lead, business/data owner, người theo dõi. |
| **7. Closed/handoff** | Timeline, thông báo, rủi ro còn lại, ticket follow-up, người nhận và mốc hẹn. | IC/người được ủy quyền đóng. | Scribe, Communications Lead, các owner công việc. |
| **8. Postmortem** | Báo cáo không đổ lỗi: tác động, timeline kiểm chứng, cơ chế, yếu tố góp phần, action items. | Postmortem owner/facilitator và bên phê duyệt theo policy. | IC, Tech Lead, Scribe, Communications, service owner. |
| **9. Cải tiến & diễn tập** | Thay đổi đã triển khai, kiểm thử xác nhận và cập nhật runbook/monitoring. | Chủ sở hữu hành động hoặc service owner; người giám sát chương trình cải tiến theo dõi. | Kỹ sư phụ trách, SRE, QA, người điều phối diễn tập. |

Đây là **mẫu trách nhiệm gợi ý**, không phải tổ chức bắt buộc của mọi doanh nghiệp. Đội nhỏ có thể một người kiêm nhiều vai trò; đội lớn có thể phân người duyệt thay đổi, owner dữ liệu và nhóm truyền thông riêng. Tuy nhiên, **mỗi quyết định phải có một đầu mối chịu trách nhiệm rõ tại thời điểm thực hiện**.

## 3. Giai đoạn phát hiện: đầu ra là tín hiệu có thể triage

### Đầu vào

- Alert từ SLI/SLO, ứng dụng, infrastructure hoặc dependency.
- Synthetic test thất bại, phản ánh khách hàng, ticket support, báo cáo business owner.
- Dữ liệu log/trace, số lượng giao dịch hoặc sai lệch dữ liệu được phát hiện qua đối soát.

### Sản phẩm đầu ra tối thiểu

**Phiếu tín hiệu có thể hành động**, ngay cả khi chưa declare incident, cần gồm:

1. **Dịch vụ/luồng nghiệp vụ** có khả năng bị ảnh hưởng.
2. **Điều được quan sát** (ví dụ checkout success rate thấp); khác với giả thuyết nguyên nhân.
3. **Thời điểm tín hiệu đầu tiên**, nguồn, link và múi giờ.
4. **Phạm vi sơ bộ:** môi trường, vùng, tenant, loại giao dịch hoặc nhóm khách hàng.
5. **Người nhận trách nhiệm triage**, thời hạn đánh giá lại hoặc escalation.

### Ai chịu trách nhiệm?

Monitoring tạo alert; **on-call** hoặc người trực tiếp nhận chịu trách nhiệm xác minh/định tuyến tín hiệu. Nếu alert ảnh hưởng nhiều dịch vụ, có thể cần chỉ định người triage tạm thời trước khi IC được công bố.

### Tiêu chí kết thúc giai đoạn

- Có người nhận nhiệm vụ và nhận diện được tín hiệu cần đánh giá **hoặc** ghi lý do đó là nhiễu/false positive theo chính sách.
- Có nguồn để truy ngược, không chỉ câu “monitoring đỏ”.
- Đã định thời điểm và người thực hiện triage bước tiếp.

**Không chờ xác nhận root cause mới bắt đầu triage.** Dữ liệu có thể chỉ ra rủi ro nghiêm trọng trước khi người dùng phản ánh; runbook phải quy định ngưỡng để xử lý trường hợp phòng ngừa.

### Lỗi thường gặp

Alert không có môi trường hoặc vùng, gửi sai người, link dashboard đã hết hạn hoặc chỉ đưa một giá trị CPU mà không có tác động nghiệp vụ. Sản phẩm đầu ra thiếu thông tin này khiến đội trực mất phút tìm hiểu thay vì đánh giá ảnh hưởng.

## 4. Giai đoạn triage và phân cấp: đầu ra là quyết định có căn cứ

### Cần xác định

Triage trả lời: **“Có incident cần kích hoạt không? Ai đang bị ảnh hưởng? Cần mức ứng phó nào?”**. Đội không phải giải thích hoàn toàn vì sao lỗi xảy ra mới được trả lời các câu hỏi này.

### Sản phẩm đầu ra

| Thành phần | Ví dụ |
|---|---|
| **Impact statement** | “Khoảng 18% checkout tại vùng A thất bại; API lỗi tăng từ khoảng 09:02.” |
| **Scope và uncertainty** | “Đã xác nhận vùng A; chưa rõ vùng B có ảnh hưởng không.” |
| **Risk assessment** | “Có nguy cơ giao dịch bị treo; chưa có bằng chứng mất dữ liệu.” |
| **Severity tạm thời** | “SEV2 theo tiêu chí ảnh hưởng của tổ chức, sẽ đánh giá lại khi có dữ liệu.” |
| **Decision** | “Declare incident” hoặc “tiếp tục quan sát và đánh giá lại trong 5 phút”. |
| **Handoff** | Tên người tiếp nhận IC hoặc escalation tới người có quyền declare. |

Mốc ảnh hưởng bắt đầu (**impact_started_at**) có thể là ước lượng; mốc phát hiện (**detected_at**) và quyết định công bố (**declared_at**) phải được lưu riêng khi có. Đừng lấy giờ tạo ticket làm thay thế cho giờ người dùng bắt đầu bị ảnh hưởng.

### Người chịu trách nhiệm

**On-call có thẩm quyền triage/declare** đưa quyết định ban đầu theo runbook; nếu đã có IC, IC chịu trách nhiệm cập nhật severity và phạm vi. **Technical Lead/SME** cung cấp xác minh, **support/business owner** có thể bổ sung tác động của người dùng.

### Exit criteria

- Có **quyết định rõ**: declare/escalate, giữ event đang theo dõi hoặc loại false positive.
- Có **người sở hữu quyết định**, timestamp, lý do và bước kế tiếp.
- Nếu tác động nghiêm trọng, không trì hoãn kích hoạt Incident Command chỉ vì thiếu RCA.

Triage có thể lặp khi thông tin mới đến; severity là **đánh giá động**, không phải lựa chọn bất biến lúc đầu.

## 5. Giai đoạn công bố và Incident Command: đầu ra là cơ chế phối hợp hoạt động được

“Đã tạo incident” chỉ có giá trị khi những người cần phối hợp biết **ai quyết, ai làm và cập nhật ở đâu**.

### Bộ đầu ra tối thiểu khi declare

- **Incident ID** và thời điểm công bố có múi giờ.
- **Tác động và severity tạm thời**; phân biệt điều đã xác minh và chưa biết.
- **Incident Commander (IC)** hoặc on-call tạm nhận vai trò, kèm đường escalation nếu không liên lạc được.
- **Kênh điều phối chính** (incident bridge, chat channel hoặc công cụ tương đương).
- **Technical Lead/owner kỹ thuật**, người xử lý luồng tác động chính.
- **Communications Lead và Scribe** khi mức độ/nhân sự cho phép; đội nhỏ có thể ghi rõ ai kiêm nhiệm.
- **Mục tiêu ưu tiên** (ví dụ giảm checkout failure, bảo vệ tính toàn vẹn giao dịch).
- **Giờ cập nhật tiếp theo** cho đội và stakeholder; nguyên tắc gửi thông báo ban đầu.

### “Definition of ready” cho ứng phó

Ứng phó đã sẵn sàng khi có **một đầu mối điều phối**, người trực chủ chốt được nhận nhiệm vụ và những quyết định quan trọng có nơi ghi lại. Không đòi tất cả vai trò, giả thuyết và công cụ được hoàn thiện như một checklist hành chính trước khi bắt đầu giảm thiểu.

**IC có trách nhiệm điều phối, không phải tự sửa mọi dịch vụ.** Technical Lead chịu chất lượng phương án kỹ thuật; người có quyền thay đổi production chịu phê duyệt theo chính sách; Communications Lead chịu việc đưa thông tin tới đúng đối tượng.

### Mẫu “command card” đầu incident

~~~yaml
incident_id: INC-2026-081
title: 'Checkout thất bại tại vùng A'
service: checkout
severity: SEV2
workflow_state: RESPONDING
declared_at: '2026-12-01T09:12:00+07:00'
incident_commander: 'IC ca truc'
technical_lead: 'Checkout TL'
communications_owner: 'Comms ca truc'
scribe: 'Timeline keeper'
impact: 'Khoảng 18% giao dịch checkout lỗi; ảnh hưởng từ 09:02 (ước lượng)'
known_unknowns:
  - 'Chưa biết tác động tới tenant ít lưu lượng'
  - 'Chưa xác nhận root cause'
next_internal_update_at: '2026-12-01T09:20:00+07:00'
next_stakeholder_update_at: '2026-12-01T09:25:00+07:00'
bridge: 'Kênh điều phối INC-2026-081'
~~~

Đây là **schema minh họa**, không phải định dạng chuẩn của sản phẩm quản lý incident nào. Trong hệ thống thật, không nên dùng tên cá nhân, đường dẫn và token nhạy cảm trong bản chia sẻ ngoài phạm vi được phép.

## 6. Giai đoạn điều tra: đầu ra là tri thức có mức chắc chắn và kế hoạch kiểm chứng

Điều tra diễn ra trước, trong và sau giảm thiểu. **Sản phẩm đầu ra của điều tra trực tiếp không nhất thiết là root cause hoàn chỉnh.**

### Đầu ra bắt buộc về mặt vận hành

1. **Danh sách giả thuyết ưu tiên**, có mức chắc chắn: nghi ngờ, đã khoanh vùng hoặc xác nhận.
2. **Bằng chứng ủng hộ/phản bác**: log, trace, metric, thay đổi gần đây, kết quả kiểm thử.
3. **Các câu hỏi chưa biết**, ai kiểm tra, khi nào báo lại.
4. **Mô hình phạm vi tác động**: lỗi chỉ một vùng, một dependency, một phiên bản hay nhiều luồng.
5. **Khuyến nghị phương án giảm thiểu an toàn**, dự kiến cách đo hiệu quả.
6. **Sự kiện timeline** về nhận định và khi nhận định bị bác bỏ.

### Ví dụ bảng giả thuyết

| Giả thuyết | Dữ liệu hiện có | Điều cần kiểm chứng | Owner | Tình trạng |
|---|---|---|---|---|
| Routing v2 gây timeout. | Lỗi tăng sau khi bật flag; trace nhiều timeout ở nhánh mới. | So sánh canary/routing cũ, kiểm tra lỗi các nhóm traffic. | TL checkout | **Suspected**, ưu tiên cao. |
| Database bão hòa gây lỗi. | CPU DB tăng lúc lưu lượng cao. | Đối chiếu wait time, pool, đường request lỗi. | DB SME | **Chưa đủ bằng chứng**. |
| Nhà cung cấp thanh toán gián đoạn. | Gateway trả timeout một số request. | Kiểm tra endpoint, status vendor và request trace. | Payment SME | Đang xác minh. |

Nếu có bằng chứng mới bác bỏ giả thuyết, cập nhật trạng thái và **giữ lịch sử quyết định**; không viết lại nhận định cũ thành một kết luận mà người trực lúc đó chưa thể biết.

### Phân vai

**Technical Lead** chịu trách nhiệm phối hợp điều tra kỹ thuật và đưa khuyến nghị đủ kiểm chứng; **IC** quyết định ưu tiên giữa điều tra và giảm tác động; **SME** kiểm tra các thành phần; **Scribe** ghi nhận các mốc quan trọng.

### Exit criteria

Không có yêu cầu phải “xác định root cause” trước khi chuyển sang giảm thiểu. Exit hợp lệ khi có **một hành động an toàn với điều kiện kiểm chứng rõ**, hoặc khi đã có thông tin đủ để tiếp tục theo một nhánh khác. Nếu chưa biết gì đáng tin cậy, đội vẫn phải nêu điều chưa biết và bước khám phá tiếp theo.

## 7. Giai đoạn giảm thiểu: đầu ra là tác động giảm được xác minh

Một kế hoạch có thể hợp lý nhưng hành động thất bại. Vì vậy đầu ra gồm **hai tầng**: **kế hoạch thực thi an toàn** và **bằng chứng kết quả sau thực thi**.

### 7.1. “Mitigation action card”

| Trường | Câu hỏi phải trả lời |
|---|---|
| **Hypothesis & goal** | Biện pháp giảm tác động nào, vì sao kỳ vọng hiệu quả? |
| **Actor/approver** | Ai thực thi, ai phê duyệt theo quyền, IC có được thông báo? |
| **Scope & risk** | Thay đổi vùng/tenant nào, có thể gây mất dữ liệu hay lỗi thứ cấp không? |
| **Rollback/reversal** | Nếu tình hình xấu đi, đảo ngược bằng cách nào? |
| **Success criteria** | SLI và nghiệp vụ nào chứng minh tác động giảm? |
| **Verification owner & deadline** | Ai đo, vào thời điểm nào, kết quả được gửi ở đâu? |
| **Fallback** | Nếu biện pháp thất bại, thử phương án nào hoặc escalate tới ai? |

### 7.2. Ví dụ hoàn chỉnh

~~~text
09:23 | ACTION_START
Biện pháp: Tắt feature flag checkout-routing-v2 tại vùng A
Owner thực hiện: On-call checkout
Người điều phối quyết định: Incident Commander
Giả thuyết: Nhánh v2 tăng timeout tới cổng thanh toán
Rủi ro: Giao dịch đang xử lý dở có thể cần retry/đối soát
Đường lui: Hoàn nguyên flag theo policy khi biện pháp gây lỗi thứ cấp
Kỳ vọng: Error rate và timeout giảm; queue không tiếp tục tăng
Kiểm chứng: Checkout TL tại 09:28, so success rate + E2E + queue lag

09:28 | ACTION_RESULT
Flag đã tắt; tỷ lệ lỗi giảm nhưng queue vẫn còn tăng
Kết luận: Chưa đủ điều kiện Monitoring; tiếp tục giảm tác động queue
~~~

**Phân biệt rõ “action completed” và “impact mitigated”.** Flag đã tắt là bằng chứng thực thi; tỷ lệ lỗi người dùng được cải thiện là bằng chứng hiệu quả; backlog còn tăng là bằng chứng cần tiếp tục xử lý.

### Người chịu trách nhiệm và điều kiện ra

- **Technical Lead** chịu chất lượng biện pháp và chứng minh kết quả kỹ thuật.
- **IC** quyết định có tiếp tục phương án, đổi hướng, escalate hoặc chuyển sang Monitoring; rủi ro cao cần phê duyệt chuyên trách theo policy.
- **Scribe** lưu cả quyết định và kết quả; **Communications Lead** điều chỉnh thông điệp khi ảnh hưởng đổi.

Được chuyển sang Monitoring khi **ảnh hưởng chính đã được kiểm soát bằng bằng chứng**, rủi ro tức thời không còn lan rộng mất kiểm soát và có kế hoạch kiểm tra phục hồi đầy đủ. Nếu vẫn có tác động nghiêm trọng dù một metric đã xanh, **chưa được coi là kết thúc giảm thiểu**.

## 8. Giai đoạn Monitoring: đầu ra là kế hoạch xác nhận phục hồi có người sở hữu

Monitoring không phải “ngừng làm việc sau rollback”. Nó là **giai đoạn kiểm chứng** xem tác động có thực sự kết thúc bền vững không, đặc biệt khi triệu chứng có thể tái phát và các tác vụ nền hoạt động chậm.

### Bộ đầu ra bắt buộc

| Nhóm | Sản phẩm cần có | Ví dụ |
|---|---|---|
| **Tiêu chí SLI** | Ngưỡng lỗi, thành công, latency, phạm vi kiểm tra. | Success rate ổn định theo phương thức thanh toán và vùng. |
| **Luồng người dùng** | Kết quả end-to-end và synthetic, không chỉ health check. | Hoàn tất checkout, đơn được xác nhận đúng. |
| **Hậu quả bất đồng bộ** | Queue, retry, dead-letter, backlog có số liệu và đánh giá. | Order-worker lag giảm, không còn đơn treo ngoài ngưỡng. |
| **Tính toàn vẹn dữ liệu** | Kết quả đối soát, kiểm tra ghi trùng/mất dữ liệu. | Giao dịch được đối chiếu với đơn hàng. |
| **Cửa sổ ổn định** | Khi nào bắt đầu, kéo dài bao lâu, tiêu chí reset khi tái phát. | Ví dụ 20 phút liên tục sau khi đủ điều kiện vào Monitoring. |
| **Owner và nhịp kiểm tra** | Ai theo dõi, mốc cập nhật, khi nào gọi lại IC. | TL checkout kiểm tra 09:42, 09:52. |
| **Kịch bản thất bại** | Khi tín hiệu xấu đi phải làm gì. | Quay RESPONDING, page đúng người, xét lại severity. |

**Thời gian theo dõi là chính sách của dịch vụ**, không có ngưỡng chung “15 phút xanh là đủ”. Một hệ thống batch chạy theo giờ có thể cần quan sát qua một chu kỳ đại diện; hệ thống ít request cần synthetic test để tránh kết luận dựa trên mẫu quá nhỏ.

### Ai xác nhận?

**IC** chịu trách nhiệm quyết định vào/ra Monitoring. **Technical Lead và người theo dõi được chỉ định** chịu kiểm tra từng tiêu chí; **business/data owner** xác nhận các hệ quả nghiệp vụ quan trọng theo chính sách.

Nếu một nhóm khách hàng ít traffic vẫn lỗi, trung bình toàn hệ thống xanh **không cho phép kết luận phục hồi**. Người theo dõi cần ghi rõ những phân đoạn đã/ chưa kiểm tra.

### Exit criteria

- **MONITORING → RESOLVED:** đạt mọi tiêu chí phục hồi có liên quan, có bằng chứng và xác nhận của người được phân quyền.
- **MONITORING → RESPONDING:** lỗi tái phát hoặc tác động còn đáng kể; ghi mốc, tăng cường điều phối và bắt đầu lại cửa sổ ổn định khi thích hợp.
- **Tiếp tục MONITORING:** chưa đủ mẫu/cửa sổ; phải có owner và mốc kiểm tra tiếp, không để trạng thái treo không thời hạn.

## 9. Giai đoạn xác nhận phục hồi: đầu ra là quyết định có bằng chứng và phạm vi

Đây là một **cổng kiểm soát quan trọng**, vì sau khi đánh RESOLVED các hệ thống có thể giảm paging, trạng thái công khai chuyển “đã phục hồi” và các nhóm chuẩn bị đóng điều phối.

### Gói bằng chứng phục hồi (recovery evidence pack)

1. **Mốc thời gian phục hồi** và quy ước gán mốc, kèm múi giờ.
2. **Phạm vi đã được xác minh**: vùng, tenant, phiên bản, user journey và những giới hạn nếu có.
3. **SLI/SLO thực tế** trong cửa sổ quan sát, có link và độ phân giải.
4. **Kết quả nghiệp vụ đầu-cuối** và trạng thái dữ liệu/queue.
5. **Xác nhận của Technical Lead** và bên nghiệp vụ/dữ liệu khi cần.
6. **Quyết định của IC** với timestamp, người ra quyết định và rủi ro còn lại.
7. **Tác động tồn đọng được đánh giá**: nếu còn việc khôi phục nào không cần điều phối khẩn cấp, phải có owner và lý do có thể bàn giao; không dùng “có ticket follow-up” để hợp thức hóa tác động nghiêm trọng vẫn tiếp diễn.

### Mẫu quyết định phục hồi

~~~yaml
incident_id: INC-2026-081
transition:
  from_state: MONITORING
  to_state: RESOLVED
  effective_at: '2026-12-01T09:52:00+07:00'
  decided_by: 'Incident Commander'
  technical_confirmation_by: 'Checkout Technical Lead'
  impact_scope: 'Checkout vùng A, các phương thức thanh toán từng lỗi'
  evidence:
    - 'Checkout success rate và p95 ổn định qua cửa sổ quan sát'
    - 'Synthetic checkout E2E thành công'
    - 'Backlog giảm và dữ liệu đã đối soát đạt tiêu chí'
  known_residual_risks:
    - 'Root cause chi tiết sẽ được hoàn thiện trong postmortem'
  next_step: 'Gửi thông báo phục hồi và bàn giao follow-up'
~~~

Đây là **schema minh họa**, cần điều chỉnh theo quy trình thực tế. Không được dùng trạng thái “Resolved” để ám chỉ **root cause đã được sửa hoàn toàn** nếu chỉ có biện pháp giảm thiểu tạm thời được kiểm soát.

### Khi phục hồi thất bại

Nếu một nhóm khách hàng lại lỗi trước khi Closed, IC phải quay lại ứng phó theo policy, ghi lần tái phát và bằng chứng, đánh giá lại severity, cập nhật khách hàng nếu đã thông báo phục hồi. Một lần đã RESOLVED **không cho phép xóa dấu mốc phục hồi cũ**; event log cần phản ánh cả các lần hiệu chỉnh và mở lại.

## 10. Giai đoạn truyền thông: một workstream xuyên suốt, không phải bước cuối

Truyền thông không chỉ xảy ra khi Closed. Nó là **đầu ra liên tục** từ khi xác nhận tác động đến khi phục hồi, và đôi khi còn sau khi đã đóng.

| Mốc | Đầu ra truyền thông | Trách nhiệm chính | Điều cần tránh |
|---|---|---|---|
| **Declare** | Thông báo ban đầu: điều đã biết, ảnh hưởng, đang điều tra, khi nào cập nhật tiếp. | Communications Lead; IC xác nhận thông tin trong phạm vi policy. | Chờ có root cause mới báo hoặc khẳng định nguyên nhân khi chưa chắc. |
| **Đổi severity/phạm vi** | Cập nhật đối tượng bị ảnh hưởng, hướng dẫn workaround và nhịp cập nhật. | Communications Lead, phối hợp IC và support. | Giữ thông báo cũ dù tác động lan rộng. |
| **Mitigating** | Nêu hành động giảm tác động và kết quả đã quan sát được, tách với phần chưa xác minh. | Communications Lead dựa trên bằng chứng Tech Lead. | Nói “đã sửa xong” vì thao tác rollback hoàn tất. |
| **Monitoring** | Nêu chỉ số đã cải thiện và đang xác minh độ ổn định/dữ liệu. | Communications Lead. | Nói “sự cố kết thúc” trước khi đạt recovery criteria. |
| **Resolved** | Thông báo đã xác nhận phục hồi, thời điểm, phạm vi và lưu ý tồn đọng nếu có. | Communications Lead; IC xác nhận quyết định phục hồi. | Nhầm thời điểm gửi thông báo với thời điểm người dùng phục hồi. |
| **Tái phát** | Sửa thông tin trước, nêu ảnh hưởng mới, hành động và mốc cập nhật kế tiếp. | Communications Lead theo chỉ đạo IC. | Giấu tình trạng xấu đi để giữ hình ảnh “đã phục hồi”. |
| **Closed / hậu kiểm** | Thông báo đóng hoặc cập nhật kế hoạch hậu kiểm nếu chính sách yêu cầu. | IC/Comms/service owner. | Sao chép nguyên văn log nhạy cảm ra bên ngoài. |

### Sản phẩm đầu ra của một lần cập nhật

Một mẫu ngắn:

> **09:32 – Đang theo dõi.** Tỷ lệ checkout lỗi tại vùng A đã giảm sau khi tắt tuyến định tuyến mới. Chúng tôi đang xác minh giao dịch đầu-cuối, queue và đối soát trước khi xác nhận phục hồi hoàn toàn. Cập nhật tiếp lúc 09:50.

Tài liệu cần lưu **ai đã duyệt, ai đã gửi, thời điểm gửi, kênh/nhóm nhận và phiên bản thông điệp**. Những mốc này khác với timestamp thay đổi trạng thái kỹ thuật.

Các bên nhận có thể gồm người dùng, support, đối tác, điều hành và nhóm phụ thuộc; **không phải tất cả cần cùng mức chi tiết**. Liên kết dữ liệu nhạy cảm chỉ nên đặt trong hệ thống có quyền truy cập phù hợp.

## 11. Giai đoạn Closed và bàn giao: đầu ra là trách nhiệm không bị rơi

Đóng điều phối có nghĩa **không còn cần cơ chế ứng phó khẩn cấp đang hoạt động**, không phải mọi công việc sửa lỗi dài hạn đã hoàn thành.

### Checklist đóng điều phối

- Quyết định RESOLVED đã có **bằng chứng và người duyệt**; không còn ảnh hưởng đáng kể chưa được quản lý.
- Đã phát **thông báo phục hồi** tới những đối tượng đã nhận thông báo sự cố theo chính sách.
- Timeline chứa mốc phát hiện, declare, hành động, hiệu quả, Monitoring và recovered.
- Hành động giảm thiểu tạm thời, **rủi ro còn lại** và kế hoạch bỏ workaround đã được ghi rõ.
- Mỗi việc tồn được chuyển thành **ticket hoặc bản ghi follow-up** có owner, mức ưu tiên, hạn và cách xác minh.
- Có **người nhận trách nhiệm sau đóng**: ví dụ service owner theo dõi rủi ro và postmortem owner chủ trì review.
- Có **kênh tái kích hoạt** nếu lỗi quay lại, tiêu chí reopen incident cũ hoặc tạo incident mới có liên kết theo policy.
- Hồ sơ đã được kiểm tra quyền truy cập, tránh lộ dữ liệu khách hàng.

### Handoff contract: người giao và người nhận phải biết gì?

| Trường | Mẫu điền có giá trị |
|---|---|
| **Người giao / người nhận** | IC ca ngày → on-call ca tối và service owner. |
| **Trạng thái hiện tại** | RESOLVED từ 09:52; CLOSED lúc 10:03. |
| **Tác động đã kết thúc** | Checkout vùng A đã đạt tiêu chí sau 20 phút ổn định. |
| **Workaround còn tồn** | Routing v2 tiếp tục tắt; không bật lại trước khi hoàn thành test. |
| **Rủi ro / dấu hiệu tái phát** | Timeout tăng hoặc queue lag tăng trên phương thức card. |
| **Owner và việc tiếp** | Payment owner rà soát retry, SRE bổ sung alert, postmortem owner tổ chức review. |
| **Mốc kiểm tra lại** | Ca sau xem dashboard theo runbook; action tickets có deadline riêng. |
| **Đường liên hệ** | Nhóm trực checkout/payment và cơ chế paging nếu tái phát. |

Người nhận nên **xác nhận đã nhận**. Một tin nhắn “xong rồi nhé” không đủ để xác định ai giữ rủi ro và ai sẽ nhận alert sau khi cầu họp đóng.

## 12. Giai đoạn postmortem: đầu ra là hiểu biết có thể kiểm chứng

Postmortem không đổ lỗi trả lời không chỉ **“đã làm gì?”** mà còn **“điều kiện nào khiến tác động xảy ra và lan rộng; cần thay đổi hệ thống ra sao?”**.

### Sản phẩm đầu ra cần có

| Phần | Nội dung chấp nhận được |
|---|---|
| **Tóm tắt và tác động** | Dịch vụ, người dùng, khoảng thời gian, mức ảnh hưởng, giới hạn đo lường. |
| **Timeline đối chiếu** | Bằng chứng event time, thời điểm phát hiện/công bố, hành động, giảm thiểu, phục hồi; giải thích hiệu chỉnh. |
| **Cơ chế và yếu tố góp phần** | Trigger, đường lỗi, dependency, retry, change guard, quan sát, phối hợp; phân biệt điều xác nhận và giả thuyết. |
| **Đánh giá ứng phó** | Điều làm tốt, điểm gây chậm, quyết định dựa trên thông tin có lúc đó, hiệu quả mitigation. |
| **Truyền thông và bàn giao** | Đúng nhịp, đúng phạm vi, nơi thiếu thông tin hoặc nhầm trạng thái. |
| **Action items** | Biện pháp cụ thể có owner, ưu tiên, deadline và tiêu chí kiểm chứng. |
| **Vấn đề chưa biết** | Nguồn còn thiếu, giới hạn telemetry, kết luận cần xác minh tiếp. |
| **Review/phê duyệt** | Ai tham gia phản biện, ai duyệt phát hành, ai theo dõi tiến độ hành động. |

**Không đổ lỗi** không có nghĩa không truy trách nhiệm công việc. Cần phân biệt rõ: **người chịu trách nhiệm hoàn thành hành động cải tiến** là owner cần thiết; **quy kết rằng một cá nhân đáng trách vì hậu quả phức tạp** thường làm bỏ qua yếu tố hệ thống như guard triển khai thiếu, alert kém, runbook mơ hồ hoặc quyền phê duyệt không rõ.

### Điều kiện hoàn thành

Một bản báo cáo hậu kiểm được xem là đủ ở bước phát hành khi phạm vi và timeline có nguồn, phần bất định được công khai, kết luận không vượt bằng chứng và **mỗi thay đổi cần làm có owner và tiêu chí chấp nhận**. Không cần đợi toàn bộ action items hoàn thành để phát hành postmortem; cần có cơ chế theo dõi sau phát hành.

## 13. Giai đoạn cải tiến runbook và diễn tập: đầu ra là thay đổi đã được kiểm chứng

Nếu postmortem chỉ kết luận “cần cải thiện monitoring”, tổ chức vẫn thiếu một sản phẩm có thể bàn giao. Hành động có giá trị phải xác định **thay đổi cụ thể, người phụ trách và bằng chứng hoàn tất**.

| Khoảng trống phát hiện | Đầu ra cải tiến | Owner minh họa | Tiêu chí nghiệm thu |
|---|---|---|---|
| Alert phát quá muộn so với ảnh hưởng. | SLI hướng người dùng, alert mới và test dữ liệu đầu vào. | SRE/observability | Diễn tập checkout lỗi, alert tới on-call trong ngưỡng đã chọn. |
| Người trực không biết ai được declare SEV2. | Runbook về ngưỡng declare, quyền IC và đường escalation. | Incident process owner | Game day on-call mới declare đúng, không phải chờ quản trị viên. |
| Rollback hoàn tất nhưng queue vẫn tăng. | Checklist Monitoring có queue lag, retry và đối soát. | Service owner + data owner | Test API khỏe nhưng backlog xấu: không cho Resolved. |
| Hai đội cùng tạo incident duplicate. | Màn hình tìm incident đang mở theo user journey và quy tắc merge. | Incident tooling owner | Diễn tập hai on-call, chỉ một canonical ID và IC. |
| Status page báo phục hồi trước khi được IC xác nhận. | Workflow phê duyệt thông điệp phục hồi gắn event recovery. | Communications owner | Bài test không thể gửi “Resolved” khi thiếu bằng chứng/duyệt theo policy. |
| Lỗi tái phát trong Monitoring. | Runbook reset cửa sổ, reopen và re-escalate. | Service owner | Diễn tập tái phát giữa cửa sổ; quay RESPONDING và cập nhật đúng đối tượng. |
| Chuyển ca làm mất workaround quan trọng. | Mẫu handoff và nhắc người nhận xác nhận. | On-call program owner | Game day bàn giao, người nhận nêu đúng rủi ro và điểm liên hệ. |

### Mẫu action item có điều kiện nghiệm thu

~~~yaml
action_id: ACT-081-03
source_incident: INC-2026-081
problem: 'Monitoring không kiểm tra backlog đủ rõ'
deliverable: 'Bổ sung queue lag và đối soát vào recovery runbook'
owner_team: 'Checkout SRE'
priority: high
due_at: '2026-12-15'
acceptance_criteria:
  - 'Checklist chứa nguồn dữ liệu và ngưỡng theo service policy'
  - 'Game day API xanh nhưng backlog tăng phải chặn RESOLVED'
verification_owner: 'Service owner'
status: planned
~~~

Đây là ví dụ thiết kế action item. Các ngày và vai trò là **minh họa**, không phải cam kết của một đội đang vận hành.

### Theo dõi hiệu quả sau khi đóng task

“Đã sửa rule” chưa đủ: cần kiểm thử rule bắt đúng triệu chứng, không quá nhiễu, gửi đúng người và không suppress ảnh hưởng mới. “Đã cập nhật runbook” chưa đủ: trong diễn tập, người trực thực sự phải **tìm được và làm đúng** hướng dẫn khi thời gian gấp.

**Sản phẩm cuối của chặng cải tiến là một thay đổi đã được kiểm chứng**, không chỉ tài liệu đánh dấu Done.

## 14. Ma trận RACI: phân vai đúng mà không tạo hai người cùng “quyết định”

RACI là cách mô tả trách nhiệm:

- **R – Responsible:** trực tiếp thực hiện/cung cấp công việc.
- **A – Accountable:** người chịu trách nhiệm cuối cùng cho việc chấp thuận kết quả/quyết định.
- **C – Consulted:** cung cấp ý kiến/bằng chứng hai chiều trước quyết định.
- **I – Informed:** cần nhận thông tin một chiều sau cập nhật.

**Một hoạt động nên có một A rõ ràng**; có thể có nhiều R nếu cần. Đây là quy ước thiết kế công việc, **không đồng nghĩa phân trách nhiệm đạo đức khi lỗi xảy ra**. Cơ cấu công ty có thể yêu cầu nhiều cấp duyệt một thao tác nhạy cảm; khi đó cần mô tả **các quyết định khác nhau** (IC điều phối, change approver duyệt thay đổi, data owner duyệt rủi ro dữ liệu) thay vì gộp tất cả vào một ô A mơ hồ.

### Ví dụ RACI theo quyết định/sản phẩm

| Hoạt động/đầu ra | On-call | IC | Technical Lead/SME | Communications | Scribe | Service / data owner | Postmortem owner |
|---|---|---|---|---|---|---|---|
| **Tiếp nhận và xác minh alert** | **A/R** | I | C | I | I | C | — |
| **Triage/đề xuất severity** | **R** | **A** khi đã nhận vai trò; trước đó on-call A | C | I | I | C | — |
| **Declare incident** | R | **A** (hoặc on-call tạm nhận IC) | C | I | R: ghi mốc | I | — |
| **Thiết lập kênh, phân vai và nhịp cập nhật** | R | **A** | C | R cho nhịp truyền thông | R | I | — |
| **Điều tra kỹ thuật và giả thuyết** | R | C | **A/R** | I | R: ghi kết quả | C | — |
| **Quyết định hướng giảm thiểu** | R | **A** về điều phối | **R** về phương án và bằng chứng | I | R: ghi quyết định | C/duyệt thay đổi theo policy | — |
| **Thực hiện thay đổi production** | R nếu được phân quyền | I/điều phối | R | I | R: ghi thao tác | **A về phê duyệt thay đổi** theo policy | — |
| **Đề xuất và chứng minh vào Monitoring** | R | **A** quyết định state | **R** xác nhận kỹ thuật | I | R: ghi state | C về dữ liệu/nghiệp vụ | — |
| **Xác nhận Resolved** | R: kiểm tra | **A** | **R**: evidence | R: chuẩn bị thông báo | R: ghi quyết định | C/xác nhận phạm vi nghiệp vụ | — |
| **Cập nhật khách hàng/stakeholder** | I | C/duyệt thông tin theo policy | C | **A/R** trong phạm vi ủy quyền | R: ghi mốc gửi | C/I | — |
| **Closed và handoff** | R | **A** | C | R về thông báo | **R** về timeline | R: nhận follow-up | I |
| **Postmortem được phát hành** | C | C | **R** về kỹ thuật | C | R về nguồn timeline | C | **A/R** |
| **Hoàn thành action item** | C | I | R nếu là owner | C nếu liên quan | I | **A** theo owner action | R: theo dõi tiến độ |

Đây là bảng **minh họa các trách nhiệm có điều kiện**, không phải cấu trúc tổ chức áp đặt. Đặc biệt, dòng “tiếp nhận alert” có A là on-call trước khi IC tồn tại; dòng “triage severity” đổi sang A là IC **sau khi có người nhận vai trò**. Để triển khai RACI trong phần mềm, nên tách **hai giai đoạn trước/sau declare** thành hai dòng cụ thể để không có ô A có điều kiện gây nhầm.

### Quy tắc phân vai dưới áp lực

1. **Phân người bằng tên vai trò và người/nhóm thực tế:** “Technical Lead checkout: đội X” rõ hơn “ai đó kiểm tra”.
2. **Quyết định không được vô chủ**: nếu IC mất kết nối, runbook xác định ai tiếp nhận quyền tạm thời.
3. **Có quyền từ chối thay đổi không an toàn**: người phụ trách chuyên môn hoặc change approver phải nói rõ khi guard dữ liệu chưa đạt.
4. **Một người có thể kiêm nhiều vai trò** trong đội nhỏ, nhưng phải nêu rõ đang quyết định với tư cách nào.
5. **Bàn giao vai trò là event độc lập** với trạng thái incident; không tạo nhãn workflow chỉ để phản ánh ca làm việc.

## 15. Bảo đảm handoff giữa các chặng: không chuyển “trạng thái trống”

Từ giai đoạn này sang giai đoạn khác, người nhận cần đủ thông tin để **tiếp tục mà không điều tra lại từ đầu**. Một mẫu “handoff contract” có thể dùng chung:

~~~text
Chặng hiện tại → chặng tiếp theo:
1. State hiện tại / state đề xuất:
2. Impact hiện tại và phạm vi đã xác minh:
3. Bằng chứng đính kèm (kèm mốc thời gian):
4. Điều chưa biết và rủi ro còn tồn:
5. Quyết định / người duyệt / thời điểm có hiệu lực:
6. Người nhận nhiệm vụ tiếp theo:
7. Điều kiện để biết bước tiếp theo đã thành công:
8. Hạn kiểm tra và kênh cập nhật:
9. Phương án khi điều kiện thất bại:
~~~

### Ví dụ handoff giữa Mitigating và Monitoring

> **09:32 — RESPONDING → MONITORING.** Rollback route v2 đã giảm checkout failure từ 18% về dưới ngưỡng của service policy. Order-worker queue bắt đầu giảm; chưa xác minh đầy đủ phân đoạn ít lưu lượng. IC phê duyệt vào Monitoring. Technical Lead checkout kiểm tra giao dịch E2E và queue mỗi 10 phút, data owner đối soát lúc 09:50. Nếu lỗi tăng lại hoặc queue tiếp tục phát triển, quay RESPONDING và page IC. Quyết định Resolved chỉ được xem xét sau cửa sổ ổn định đủ 20 phút cùng tất cả kiểm tra đã đạt.

Đây là một sản phẩm chuyển giao hữu ích vì nói rõ **người nhận, việc đang chờ, điều kiện pass/fail và đường quay lại**, không chỉ là câu “chúng ta đã Monitoring”.

### “Definition of done” nên gắn với ảnh hưởng

Không đặt:

> “Mitigating xong khi mọi lệnh đã chạy.”

Nên đặt:

> “Mitigating đủ để chuyển Monitoring khi biện pháp đã làm giảm ảnh hưởng theo chỉ số hướng người dùng, hậu quả tồn đọng không còn mất kiểm soát, và kế hoạch xác minh tiếp theo có owner.”

Tương tự, “Monitoring xong” phải dựa trên **phục hồi được chứng minh**, không dựa trên việc đã trôi qua một khoảng thời gian bất kể dữ liệu.

## 16. Tình huống xuyên suốt: xác định ai giao cái gì cho ai

Giả định checkout vùng A gặp lỗi sau khi bật một đường định tuyến mới; mức lỗi cao nhất khoảng 18%. Đội đặt tiêu chí Monitoring **20 phút liên tục** và kiểm tra luồng thanh toán, queue cùng đối soát dữ liệu. Thời điểm và ngưỡng là **ví dụ học tập**, không phải policy phổ quát.

| Thời điểm (UTC+07:00) | Điều xảy ra | Đầu ra và người nhận |
|---|---|---|
| **09:02** | Checkout bắt đầu suy giảm theo truy vấn giao dịch sau điều tra. | **Impact marker** tạm ước lượng từ metrics; scribe cập nhật nguồn. |
| **09:07** | Alert tỷ lệ checkout thành công phát. | Monitoring → **on-call:** alert ID, service, vùng, link và mốc phát. |
| **09:09** | On-call xác minh khoảng 18% checkout lỗi và ảnh hưởng vùng A. | On-call → **IC tạm thời:** impact statement và đề xuất SEV2. |
| **09:12** | IC declare incident, mở bridge và phân vai. | **Command card:** INC-2026-081, IC, TL, Comms, Scribe, next update. |
| **09:17** | TL xem trace, nghi routing v2 gây timeout. | TL → **IC:** giả thuyết + nguồn + mức chắc chắn, không gán root cause sớm. |
| **09:23** | IC duyệt tắt flag, on-call thực hiện có đường lui. | **Mitigation action card** với owner và điều kiện kiểm chứng. |
| **09:28** | Tỷ lệ lỗi giảm nhưng queue còn tăng. | TL → **IC:** action result, **chưa đủ điều kiện chuyển**; team tiếp tục xử lý queue. |
| **09:32** | Queue bắt đầu giảm; E2E checkout đạt, lỗi dưới ngưỡng. | IC → **Monitoring owner:** checklist, mốc bắt đầu và cửa sổ 20 phút. |
| **09:42** | Kiểm tra giữa cửa sổ, chỉ số vẫn tốt; data owner tiếp tục đối soát. | Monitoring owner → **IC:** dữ liệu hiện tại và điều còn chờ. |
| **09:52** | Đủ 20 phút ổn định, các phân đoạn, dữ liệu và queue đạt. | TL/data owner → **IC:** recovery evidence pack; IC xác nhận RESOLVED. |
| **09:55** | Thông báo khách hàng đã xác nhận phục hồi. | IC → **Communications Lead:** nội dung phê duyệt, thời điểm và phạm vi. |
| **10:03** | Đóng điều phối; flag v2 vẫn tắt đến khi kiểm thử. | IC → **service owner & postmortem owner:** handoff, rủi ro, action tickets. |
| **Ngày làm việc tiếp theo** | Phân tích trace, hành vi retry và độ phủ canary. | **Postmortem owner:** bản review có nguồn và action items, không viết lại live log. |
| **Sau cải tiến** | Cập nhật alert, thử lỗi dependency và runbook rollback. | **Action owners:** change/test evidence; service owner xác minh hiệu quả. |

### Kiểm tra các mốc

Theo tình huống minh họa:

- **Detection delay:** 09:07 − 09:02 = **5 phút**.
- **Declaration delay từ lúc phát hiện:** 09:12 − 09:07 = **5 phút**.
- **Thời gian từ bắt đầu ảnh hưởng đến phục hồi xác nhận:** 09:52 − 09:02 = **50 phút**.
- **Thời gian từ vào Monitoring tới Resolved:** 09:52 − 09:32 = **20 phút liên tục**.
- **Thời gian từ Resolved tới Closed:** 10:03 − 09:52 = **11 phút**; **không tính thành downtime** nếu người dùng đã phục hồi đúng tại 09:52.

Một incident có thể còn action item mở nhiều ngày sau khi Closed. Thời gian xử lý follow-up **không cộng vào thời lượng ảnh hưởng người dùng** nếu dịch vụ đã ổn định theo bằng chứng.

### Điều gì nếu lỗi quay lại lúc 09:45?

Vì 09:45 nằm **trong cửa sổ Monitoring**, người theo dõi phải phát hiện, báo IC và chuyển lại ứng phó khi đủ tiêu chí; cửa sổ 09:32–09:52 **không còn hợp lệ**. Sản phẩm chuyển giao giai đoạn Monitoring phải nêu trước quy tắc reset và người gọi lại ứng phó. Nếu đã Resolved rồi mới tái phát, quy tắc reopen hoặc incident mới có liên kết phải được thực hiện theo policy, giữ toàn bộ event cũ.

## 17. Hồ sơ tối thiểu để kiểm toán quyết định và sản phẩm đầu ra

Thay vì nhiều bảng tính và tin nhắn rời rạc, tổ chức có thể duy trì **một hồ sơ incident chuẩn** và các event liên quan. Các trường dưới đây là **mẫu tự thiết kế**, không phải schema có sẵn của phần mềm cụ thể.

~~~yaml
incident_id: INC-2026-081
service: checkout
severity: SEV2
workflow_state: RESOLVED
impact:
  started_at: '2026-12-01T09:02:00+07:00'
  confidence: estimated
  scope: 'Checkout vùng A, khoảng 18% giao dịch lỗi khi cao điểm'
detect:
  at: '2026-12-01T09:07:00+07:00'
  source: 'Alert checkout success rate'
declaration:
  at: '2026-12-01T09:12:00+07:00'
  by: 'Incident Commander'
roles:
  incident_commander: 'IC ca truc'
  technical_lead: 'Checkout TL'
  communications: 'Comms ca truc'
  scribe: 'Timeline keeper'
deliverables:
  triage:
    owner: 'On-call checkout'
    status: accepted
    evidence: 'Dashboard impact và phân cấp SEV2'
  mitigation:
    owner: 'Checkout TL'
    status: verified_partial
    evidence: 'Rollback flag; tỷ lệ lỗi đã giảm'
  recovery:
    owner: 'Incident Commander'
    status: accepted
    effective_at: '2026-12-01T09:52:00+07:00'
    evidence:
      - 'SLI checkout và synthetic E2E đạt ngưỡng'
      - 'Queue lag và đối soát dữ liệu đạt tiêu chí'
  communications:
    owner: 'Communications Lead'
    status: pending_or_sent_per_actual_record
  postmortem:
    owner: 'Incident review owner'
    status: planned
    due_at: '2026-12-03'
~~~

Ví dụ phân biệt **đầu ra của mitigation đã được kiểm chứng một phần**, **đầu ra recovery được IC chấp thuận** và **đầu ra postmortem mới có owner/hạn**, dù cùng một incident đã được xác nhận phục hồi. Trong hệ thống thật nên dùng các trạng thái rõ enum, không trộn nhãn diễn giải tự do với trường máy tự động.

### Mẫu event quyết định/bàn giao

~~~yaml
event_id: evt-081-52
incident_id: INC-2026-081
event_type: stage_deliverable_accepted
stage: recovery
from_state: MONITORING
to_state: RESOLVED
effective_at: '2026-12-01T09:52:00+07:00'
recorded_at: '2026-12-01T09:52:07+07:00'
decided_by: 'Incident Commander'
evidence_owner: 'Checkout Technical Lead'
reason: 'Đã đạt tiêu chí SLI, E2E, queue, đối soát và cửa sổ ổn định'
next_receiver: 'Communications Lead'
next_deliverable: 'Thông báo phục hồi theo phạm vi đã xác minh'
~~~

**Một bản ghi state hiện hành không thay thế được event log.** Nếu có tái phát, chuyển IC, sửa severity hoặc điều chỉnh mốc ảnh hưởng sau postmortem, cần giữ event trước/sau, actor, nguồn và lý do, không sửa lặng lẽ dữ liệu lịch sử.

### Phân biệt thời điểm nghiệp vụ và thời điểm ghi công cụ

Một IC có thể quyết định chuyển trạng thái lúc 09:52 trong cuộc gọi nhưng bot ghi vào ticket lúc 09:52:07. **effective_at** mô tả lúc quyết định có hiệu lực, **recorded_at** mô tả lúc lưu; **impact_started_at** và **detected_at** là các mốc khác. Mọi timestamp nên có ngày, múi giờ và độ chính xác phù hợp nguồn.

## 18. Ngoại lệ: không để quy trình sản phẩm đầu ra làm chậm ứng phó

### 18.1. False positive hoặc near miss

Nếu alert không phản ánh incident cần declare, đầu ra triage vẫn phải có **kết luận và lý do**, người xác minh và hành động cải thiện alert nếu cần; không tạo postmortem dài giả tạo. Với near miss đáng học hỏi, có thể làm review ngắn và action item phòng ngừa theo policy.

### 18.2. Sự cố nghiêm trọng cần declare trước khi đủ dữ liệu

On-call có thể chỉ biết “nhiều giao dịch thất bại, nguy cơ sai dữ liệu” mà chưa có tỷ lệ chính xác. **Declare được phép với thông tin chưa đầy đủ**, ghi unknown/estimated và cập nhật sau; sản phẩm tối thiểu là người chịu trách nhiệm, phạm vi biết được, severity tạm thời và bước ứng phó tiếp.

### 18.3. Một người trực kiêm nhiều vai trò

Nếu đội nhỏ chỉ có một on-call, RACI vẫn phải cho thấy **người đó đang kiêm IC, Technical Lead, Scribe và đầu mối truyền thông** hoặc khi nào cần escalate để tách nhiệm vụ. Hãy dùng template nhỏ, tự động hóa ghi timestamp; không bắt một người vừa thao tác khẩn cấp vừa điền biên bản nhiều trang.

### 18.4. Nhiều incident liên quan và secondary impact

Một lỗi thanh toán có thể kéo theo biên nhận không được phát hành. Nếu đây chỉ là cùng một đợt cần điều phối chung, dùng **workstream có owner** trong một incident. Nếu hậu quả có phạm vi, severity hoặc cách khôi phục riêng, có thể tạo **secondary incident có liên kết**. Mỗi incident cần **bằng chứng phục hồi và quyết định đóng riêng** theo phạm vi; không tự đóng secondary khi primary đã khỏe.

### 18.5. Công cụ quản lý incident không khả dụng

Nếu hệ thống ticket/status page lỗi, IC vẫn điều phối qua kênh dự phòng được quy định. Scribe hoặc người được chỉ định ghi **event time, quyết định và owner** vào nơi an toàn; khi công cụ phục hồi, đồng bộ có kiểm toán, phân biệt thời điểm quyết định thực và thời điểm cập nhật hệ thống.

### 18.6. Mất telemetry hoặc dữ liệu không chắc chắn

Một dashboard không có tín hiệu **không chứng minh dịch vụ khỏe**. Đầu ra Monitoring có thể là kết luận **chưa đủ bằng chứng**, cùng kế hoạch dùng synthetic check, log dependency hoặc xác minh nghiệp vụ độc lập. Không ép trạng thái RESOLVED chỉ để hoàn tất checklist.

### 18.7. Quy trình đặc biệt về bảo mật, dữ liệu hoặc an toàn

Sự cố có nguy cơ lộ dữ liệu, gian lận thanh toán hoặc an toàn có thể cần thêm đầu ra pháp lý/forensics và người duyệt chuyên trách. Tuy vậy, các đầu ra nhạy cảm cần **phân quyền**, không đưa đầy đủ vào kênh công khai hay cản trở hành động bảo vệ người dùng ngay lập tức.

## 19. Đo chất lượng đầu ra và trách nhiệm

**Không nên lấy số lượng tài liệu đã tạo làm thước đo thành công của incident management.** Mục tiêu là quyết định nhanh, đúng, có bằng chứng và được bàn giao mà không mất thông tin.

| Chỉ số hoặc tín hiệu | Cần quan sát | Cảnh báo khi diễn giải |
|---|---|---|
| **Time to owner assigned** | Mất bao lâu để alert có người nhận triage và incident có IC? | Tính từ mốc nào cần quy ước rõ; không đánh giá cá nhân nếu paging gặp lỗi. |
| **Declaration readiness** | Bao nhiêu incident có ID, IC, severity tạm, scope và nhịp cập nhật đúng lúc? | Không đòi điền đủ RCA trước khi declare. |
| **Evidence-backed transitions** | Tỷ lệ chuyển Monitoring/Resolved có link SLI, nghiệp vụ và xác nhận. | “Có link dashboard” chưa chắc dữ liệu đại diện đúng tác động. |
| **Open actions without owner** | Số hành động/hậu quả tồn thiếu chủ trách nhiệm. | Theo dõi cả owner dự phòng và deadline, không chỉ đếm task. |
| **Communication timeliness** | Thời điểm gửi so với quyết định và chính sách nhịp cập nhật. | Không đánh đồng thông báo khách hàng với mốc ảnh hưởng kết thúc. |
| **Handoff completeness** | Người nhận có trạng thái, rủi ro, owner và mốc kiểm tra lại? | Đếm số lần “handoff done” không chứng minh nội dung hữu ích. |
| **Action item verified completion** | Bao nhiêu sửa đổi đã vượt test/diễn tập chấp nhận? | Done trên tracker không đồng nghĩa đã giảm rủi ro thật. |
| **Repeat/regression incidents** | Sự cố cùng cơ chế có tái phát sau action item? | Cần phân nhóm theo phạm vi và bằng chứng; không gộp trùng mọi alert. |

KPI như **MTTD, time to declare, time to mitigate, time to restore** chỉ có ý nghĩa khi các mốc và bộ mẫu được định nghĩa rõ. Đừng tự động gắn thời gian chậm cho một cá nhân: thiếu SLI, quyền hạn không rõ, runbook lỗi hoặc công cụ paging thất bại đều là những yếu tố hệ thống cần phân tích.

## 20. Những sai lầm thường gặp và cách khắc phục

| Sai lầm | Hậu quả | Cách thiết kế lại đầu ra |
|---|---|---|
| Giai đoạn phát hiện chỉ có thông báo “có alert đỏ”. | Không biết tác động, nguồn và người tiếp nhận. | Ghi alert ID, dịch vụ/vùng, timestamp, dấu hiệu tác động và on-call owner. |
| Triage chờ có RCA mới declare. | Mất thời gian quý giá khi người dùng đang bị ảnh hưởng. | Quy định output tối thiểu và severity tạm; cho phép unknown. |
| Có ticket nhưng không ai nhận vai trò IC. | Nhiều nhóm làm việc không thống nhất. | Command card có IC/đường fallback và next update. |
| Điều tra chỉ ghi “đã xác định nguyên nhân” không có nguồn. | Dễ kết luận sai và khó thay giả thuyết. | Hypothesis board có confidence, evidence và owner kiểm tra. |
| Xem hoàn thành rollback là hoàn thành mitigation. | Người dùng hoặc dữ liệu còn bị ảnh hưởng. | Đầu ra mitigation gồm **kết quả đo tác động**, không chỉ audit thao tác. |
| Monitoring không có owner và cửa sổ. | Trạng thái treo, không ai phát hiện tái phát. | Monitoring plan có người theo dõi, ngưỡng, thời gian và cơ chế quay lại. |
| IC đánh Resolved chỉ dựa vào một alert hết firing. | Bỏ sót queue, tenant ít traffic hoặc lỗi nghiệp vụ. | Recovery evidence pack đủ phạm vi, E2E và dữ liệu. |
| Đóng khi chưa gửi thông báo phục hồi. | Stakeholder vẫn tưởng dịch vụ đang lỗi. | Checklist Closed kiểm tra phiên bản/thời điểm thông báo. |
| Postmortem không có action owner. | Học hỏi chỉ nằm trên giấy, lỗi lặp lại. | Action item có owner, deadline, tiêu chí chấp nhận và verification. |
| Một người vừa R vừa A nhưng không ghi ai duyệt. | Không tái dựng được trách nhiệm ra quyết định. | Ghi vai trò kiêm nhiệm, quyền hạn theo thời điểm và event duyệt. |
| Mọi biểu mẫu phải hoàn thiện trước khi hành động. | Quan liêu, phản ứng chậm. | Phân loại đầu ra tức thời vs hậu kiểm; bổ sung sau có audit. |
| Coi mọi đầu ra đã “Done” là hiệu quả. | Không phát hiện rule mới vẫn sai hoặc runbook không dùng được. | Kiểm thử có điều kiện nghiệm thu, game day và đo tác động thật. |

## 21. Checklist áp dụng cho một incident thực tế

### Trước và ngay sau khi declare

- [ ] Alert có **nguồn, thời điểm, phạm vi, tác động và người nhận**.
- [ ] Triage ghi **severity tạm thời, điều chưa biết, quyết định và lý do**.
- [ ] Incident có **ID, IC, kênh điều phối, phân vai và next update**.
- [ ] Có người giữ **live timeline** và nơi lưu bằng chứng có quyền truy cập phù hợp.

### Trong điều tra và giảm thiểu

- [ ] Giả thuyết có **bằng chứng, mức chắc chắn, owner kiểm tra và bước kế tiếp**.
- [ ] Hành động production có **người thực hiện, quyền duyệt, phạm vi, rủi ro, đường lui**.
- [ ] Kết quả được đo theo **tác động hướng người dùng và nghiệp vụ**, không chỉ thao tác thành công.
- [ ] Khi đổi severity/state, đã ghi **ai quyết định, khi nào, dựa trên dữ liệu nào**.
- [ ] Truyền thông cập nhật đúng **ảnh hưởng, điều đã biết/chưa biết và mốc tiếp theo**.

### Monitoring và phục hồi

- [ ] Có **monitoring plan** và owner, kiểm tra đủ các phân đoạn từng bị ảnh hưởng.
- [ ] Đã kiểm tra **SLI, E2E, queue, dữ liệu và cửa sổ ổn định** theo runbook.
- [ ] Có **recovery evidence pack** và quyết định IC, không tuyên bố sớm.
- [ ] Có **đường quay lại ứng phó** nếu lỗi tái phát.

### Đóng và học hỏi

- [ ] Thông báo phục hồi đã gửi theo policy; timestamp gửi được lưu riêng.
- [ ] Timeline, rủi ro còn lại và workaround đã bàn giao cho **người nhận xác nhận**.
- [ ] Follow-up và postmortem có **owner, hạn và tiêu chí kiểm chứng**.
- [ ] Các hành động được đo hiệu quả qua test/diễn tập, không chỉ đổi trạng thái Done.

## 22. Bài tập tự luyện có đáp án

### Bài 1 — Tài liệu có rồi, nhưng thiếu đầu ra

Đội on-call tạo ticket “checkout lỗi” lúc 10:05 và đánh SEV2. Ticket không ghi IC, phạm vi, kênh hoặc thời điểm cập nhật. Đã hoàn thành đầu ra declare chưa?

**Đáp án:** **Chưa.** Có ID và severity nhưng thiếu cơ chế chỉ huy: người nhận IC, impact statement, nơi điều phối, người trực kỹ thuật và nhịp truyền thông. Cần bổ sung **command card tối thiểu** mà không dừng ứng phó để làm biểu mẫu dài.

### Bài 2 — Ai chịu trách nhiệm khi giả thuyết còn chưa chắc?

Technical Lead nhận định “retry policy có thể gây timeout” dựa trên trace. IC đồng ý rollback sau khi xét rủi ro. Ai chịu trách nhiệm về giả thuyết kỹ thuật và ai chịu trách nhiệm quyết định điều phối?

**Đáp án:** **Technical Lead/SME** chịu việc phân tích, nêu evidence và độ tin cậy; **IC** chịu điều phối lựa chọn hướng phản ứng, với phê duyệt thay đổi production chuyên trách nếu policy yêu cầu. Scribe ghi lại cả giả thuyết và quyết định. Không biến nhận định “có thể” thành RCA chắc chắn.

### Bài 3 — Hành động hoàn tất nhưng chưa đạt đầu ra

Rollback feature flag hoàn tất lúc 14:10; 5xx giảm nhưng queue giao dịch tăng, nhiều đơn chưa xác nhận. Có thể chuyển sang Monitoring và ghi mitigation hoàn thành?

**Đáp án:** Không thể chỉ dựa vào lệnh rollback thành công. Cần đo **tác động thực tế**, phân tích queue và luồng nghiệp vụ. Nếu hậu quả còn mất kiểm soát, phải tiếp tục giảm thiểu. Chỉ khi các guard của Monitoring đạt và có người theo dõi/tiêu chí phục hồi, IC mới quyết định chuyển.

### Bài 4 — Hai mốc “xong” khác nhau

IC xác nhận Resolved lúc 11:00, Communications Lead gửi thông báo phục hồi lúc 11:04 và Closed lúc 11:15. Nên dùng mốc nào khi tính thời gian ảnh hưởng nếu bằng chứng cho thấy người dùng đã phục hồi lúc 11:00?

**Đáp án:** **11:00** là mốc recovery/impact end theo quy ước tình huống. **11:04** là mốc truyền thông; **11:15** là mốc đóng điều phối. Không cộng khoảng 11:00–11:15 vào downtime chỉ vì ticket vẫn mở.

### Bài 5 — Postmortem có nhiều nhận xét, nhưng không owner

Báo cáo hậu kiểm viết “cần có alert tốt hơn, runbook rõ hơn và đào tạo lại” nhưng không có người chịu trách nhiệm, thời hạn hay cách kiểm chứng. Đầu ra postmortem đủ chưa?

**Đáp án:** **Chưa đủ để tạo cải tiến có thể quản lý.** Cần chuyển nhận xét thành hành động cụ thể, ví dụ “thêm alert checkout success rate theo tenant, owner SRE, deadline…, game day phải phát hiện lỗi tenant trong ngưỡng định nghĩa”. Cũng cần nêu cơ chế và bằng chứng làm phát sinh hành động.

### Bài 6 — RACI bị lẫn giữa điều phối và phê duyệt kỹ thuật

IC muốn rollback một database migration rủi ro cao. Chỉ cần IC tự duyệt và bắt DBA thực hiện vì IC là người Accountable cho incident?

**Đáp án:** **Không.** IC Accountable cho **điều phối incident**, nhưng thay đổi rủi ro cao có thể có **người phê duyệt chuyên trách** theo chính sách database/data safety. Cần tách quyết định lựa chọn hướng ứng phó và quyết định cho phép thực hiện thay đổi; cả hai có actor, bằng chứng, phạm vi và kế hoạch hoàn nguyên.

### Bài 7 — Monitoring không có người nhận

Technical Lead rời cuộc gọi sau khi biểu đồ xanh; incident vẫn MONITORING nhưng không chỉ định ai xem queue hay khi nào xác nhận. Có thể coi giai đoạn đã được bàn giao không?

**Đáp án:** **Không.** Handoff cần monitoring owner, dữ liệu phải xem, cửa sổ, mốc cập nhật và điều kiện quay lại ứng phó. Một dashboard xanh không tự nhận trách nhiệm.

### Bài 8 — Chuyển ca trong khi công cụ incident lỗi

Kênh ticket ngừng hoạt động lúc 16:00, IC quyết định tắt flag lúc 16:05 qua cuộc gọi; công cụ chỉ ghi sau khi hồi phục lúc 16:12. Nên lưu thời điểm nào?

**Đáp án:** Lưu **effective_at=16:05** cho quyết định có hiệu lực và **recorded_at=16:12** cho thời điểm đồng bộ công cụ, kèm nguồn xác minh cuộc gọi/kênh dự phòng và người ghi. Người nhận ca cần được bàn giao rủi ro, trạng thái thay đổi và bước kiểm chứng.

### Bài 9 — Parent đã khỏe, secondary vẫn lỗi

Checkout và fulfillment có incident liên kết. Checkout Resolved nhưng biên nhận của những đơn đã thanh toán vẫn chưa phát hành. Có thể đóng cả hai chỉ vì parent checkout đã đạt tiêu chí?

**Đáp án:** **Không.** Secondary incident hoặc workstream còn ảnh hưởng có tiêu chí phục hồi và owner riêng. Phải xác minh phần fulfillment, đối soát dữ liệu và truyền thông đúng phạm vi; không tự inherit trạng thái Resolved từ parent.

### Bài 10 — Tài liệu “Done” nhưng chưa thử hiệu quả

Đội SRE thêm runbook cho sự cố queue nhưng chưa diễn tập; on-call mới không biết nơi tìm và cách áp dụng. Action item nên được coi hoàn thành chưa?

**Đáp án:** Nếu tiêu chí nghiệm thu yêu cầu on-call tìm và thực hiện được, **chưa**. Cần diễn tập tình huống đại diện, ghi kết quả, chỉnh hướng dẫn và có người xác minh. Mục tiêu của đầu ra là giảm rủi ro vận hành, không chỉ có một tệp Markdown mới.

## 23. Kết luận

**Mỗi giai đoạn của vòng đời sự cố cần kết thúc bằng một kết quả có thể dùng để quyết định hoặc bàn giao, không phải chỉ bằng một trạng thái trên bảng.** Phát hiện tạo tín hiệu có nguồn; triage tạo đánh giá tác động và quyết định; Incident Command tạo cơ chế chỉ huy; điều tra tạo giả thuyết có bằng chứng; giảm thiểu tạo hành động an toàn với kết quả đo; Monitoring tạo bộ tiêu chí xác minh; Recovery tạo quyết định phục hồi; Closed tạo bàn giao rõ người nhận; postmortem tạo hiểu biết và action items; cải tiến tạo thay đổi đã được kiểm chứng.

Ở mọi chặng, hãy hỏi bốn câu: **“Đầu ra nào?”, “Bằng chứng nào?”, “Ai chịu trách nhiệm quyết định?”, “Ai nhận và kiểm tra bước tiếp theo?”**. Khi bốn câu có câu trả lời ngắn, kiểm tra được và không làm chậm hành động khẩn cấp, đội vận hành sẽ điều phối tốt hơn, truyền thông chính xác hơn, phục hồi an toàn hơn và biến mỗi sự cố thành cơ hội cải tiến hệ thống.
