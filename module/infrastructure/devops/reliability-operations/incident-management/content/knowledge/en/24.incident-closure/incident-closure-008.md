# Xác định điều kiện mở lại hoặc tạo sự cố liên quan

Một incident đã được đánh dấu đóng không có nghĩa hệ thống sẽ không bao giờ gặp lại triệu chứng tương tự. Có thể sau vài giờ, một nhóm khách hàng tiếp tục thấy checkout timeout; một callback thanh toán đến muộn cho thấy giao dịch tưởng đã thất bại thực ra đã được ghi nhận; một worker bị pause từ incident trước vẫn chưa được mở lại; hoặc một dịch vụ phụ thuộc gặp lỗi mới và làm ảnh hưởng lan sang cùng hành trình người dùng. Lúc này, đội cần quyết định **mở lại incident cũ, tạo incident mới hay tạo incident liên quan**.

Quyết định này ảnh hưởng đến nhiều thứ: ai giữ vai trò Incident Commander, mức SEV nào đang áp dụng, mốc tác động và thời gian phục hồi được tính ra sao, các nhóm nào phải được thông báo, postmortem cũ có cần sửa, và liệu hai sự kiện có bị gộp khiến số liệu vận hành sai lệch hay không. Nếu mở lại tùy tiện, hồ sơ lịch sử mất ý nghĩa; nếu tạo incident mới cho một tác động chưa hề kết thúc, đội có thể vô tình chia đôi trách nhiệm và che khuất thời lượng gián đoạn.

**Xác định điều kiện mở lại hoặc tạo sự cố liên quan** là năng lực đánh giá tính liên tục của tác động, mối quan hệ nhân quả và nhu cầu ứng cứu hiện tại dựa trên bằng chứng. Mục tiêu là giữ được **một lịch sử trung thực**, một đầu mối điều phối rõ ràng và các liên kết đủ để học tập từ cả sự cố ban đầu lẫn những diễn biến tiếp theo.

Bài học thuộc chương **Đóng sự cố** của module `DEVOPS_INCIDENT_MANAGEMENT`. Năng lực của module bao gồm phát hiện, phân cấp mức ảnh hưởng, tổ chức Incident Command, điều tra, giảm thiểu, xác nhận khôi phục, truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó. Nội dung này tập trung vào **quyết định vòng đời incident sau closure**, không thay thế quy trình xử lý kỹ thuật khi sự cố đang gây hại.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **reopen incident**, **new incident**, **related incident**, **amendment** và **follow-up action**.
2. Dùng tác động người dùng, tính liên tục của sự kiện, bằng chứng nguyên nhân, phạm vi và nhu cầu điều phối để chọn cách ghi nhận phù hợp.
3. Xác định ai có quyền mở lại hoặc tạo incident, cách phân cấp SEV mới và cách chuyển giao vai trò IC/on-call.
4. Bảo toàn timeline, snapshot closure, metric và postmortem cũ trong khi ghi nhận thông tin mới có kiểm soát.
5. Liên kết các incident theo quan hệ như tái diễn, phụ thuộc, cùng change, cùng nguyên nhân hoặc tác động lan truyền mà không gộp nhầm các sự kiện độc lập.
6. Cập nhật thông báo, residual risk, action tracker và kế hoạch review khi có tác động mới hoặc bằng chứng muộn.
7. Dùng decision tree, runbook và checklist để xử lý tình huống sau closure nhất quán theo policy.

## 1. Ba quyết định khác nhau thường bị nhầm

### 1.1. Mở lại incident cũ (reopen)

**Reopen** phù hợp khi có bằng chứng cho thấy incident trước **chưa thực sự kết thúc theo điều kiện closure**, hoặc một phần tác động được cho là đã giải quyết vẫn đang tiếp diễn trong cùng một episode. Ví dụ:

- Luồng checkout chỉ ổn định trong một cửa sổ ngắn; sau đó cùng nhóm request tiếp tục timeout vì mitigation chưa có hiệu lực đầy đủ.
- Một vùng/tenant bị bỏ sót trong phạm vi đo, và hóa ra tác động từ episode ban đầu chưa chấm dứt.
- Job đã nhận trong incident trước vẫn đang bị kẹt, nguy cơ mất dữ liệu/vi phạm retention chưa được giải quyết và closure gate đã bị đánh giá sai.
- Bằng chứng mới cho thấy biện pháp được ghi là đã khôi phục thực tế chưa hoạt động hoặc chưa được xác minh.

Reopen có nghĩa **tiếp tục quản lý episode ban đầu**, với lịch sử closure trước đó được giữ lại và một sự kiện reopen được ghi rõ. Nó không có nghĩa sửa/xóa dấu vết cũ.

### 1.2. Tạo incident mới (new incident)

**New incident** phù hợp khi có một episode tác động mới, có thời điểm bắt đầu và nhu cầu ứng cứu độc lập, dù cùng service, cùng triệu chứng hoặc có thể cùng một nguyên nhân kỹ thuật. Ví dụ:

- Checkout đã phục hồi ổn định, mitigation được gỡ theo đúng điều kiện, rồi một release khác gây timeout vào ngày hôm sau.
- Database đã khỏe, một lỗi mạng độc lập làm kết nối mất trong một vùng khác.
- Một dịch vụ khác phát sinh sự cố mới, làm ảnh hưởng cùng hành trình nhưng cần IC, SEV và timeline riêng.

Tạo incident mới giúp đo **sự kiện mới** chính xác, phân công IC và action riêng, nhưng có thể liên kết với incident trước nếu có quan hệ kỹ thuật hoặc vận hành.

### 1.3. Tạo incident liên quan (related incident)

“Related” mô tả **quan hệ giữa các hồ sơ**, không phải một trạng thái thay thế cho reopen/new. Thường sẽ có một incident mới hoặc một incident đang mở, sau đó liên kết với incident cũ bằng quan hệ có ý nghĩa:

- **recurrence-of:** tái diễn cùng kiểu tác động sau khi episode trước đã kết thúc.
- **reopened-from:** record được mở lại vì episode cũ chưa thực sự kết thúc.
- **caused-by / triggered-by:** có bằng chứng sự kiện này phát sinh do thay đổi hoặc điều kiện được ghi ở incident kia.
- **dependency-impact:** lỗi của một dịch vụ phụ thuộc gây tác động cho dịch vụ khác.
- **follow-on:** tác động/hệ quả tiếp theo cần được quản lý riêng.
- **same-change / same-pattern:** cùng change hoặc pattern, nhưng quan hệ nhân quả còn là giả thuyết.
- **duplicate-of:** hai record mô tả cùng một episode do mở trùng; cần hợp nhất theo policy và giữ audit.
- **supersedes:** record mới thay thế record sai/không phù hợp theo quy trình.

### 1.4. Amendment và follow-up không phải reopen

- **Amendment:** bổ sung hoặc đính chính hồ sơ đã đóng khi phát hiện dữ kiện lịch sử mới, nhưng không nhất thiết có tác động đang cần ứng cứu. Ví dụ cập nhật số lượng giao dịch sau khi đối soát hoàn tất.
- **Follow-up action:** công việc khắc phục/phòng ngừa sau sự cố, có DRI, hạn và nghiệm thu. Một bản sửa chưa xong không tự động khiến incident phải mở lại.

Nếu phát hiện hại đang tiếp diễn, hãy **kích hoạt ứng cứu trước**, rồi phân loại hồ sơ. Không trì hoãn containment để tranh luận tên loại ticket.

## 2. Câu hỏi đầu tiên: có tác động đang diễn ra hoặc nguy cơ cần ứng cứu không?

Trước khi quyết định reopen hay new, hãy xác định tình trạng thực tế:

1. Người dùng hiện có còn bị ảnh hưởng không?
2. Có dữ liệu sai, giao dịch không rõ, truy cập trái quyền hoặc công việc nền có nguy cơ mất không?
3. Mitigation nào còn hoạt động? Có bị gỡ, hết hạn hoặc mất hiệu lực không?
4. Hệ thống đã thực sự ổn định qua cửa sổ phù hợp hay chỉ vừa có vài phút xanh?
5. Có một episode mới độc lập hay tác động cũ chưa từng chấm dứt?
6. Cần IC, phân cấp SEV, on-call, bridge và truyền thông ngay không?

**Không chờ phân loại hồ sơ mới hành động.** Nếu có dấu hiệu mất dữ liệu, thu tiền trùng, lộ thông tin hoặc luồng cốt lõi đang lỗi, gọi on-call/IC theo quy trình hiện hành và bắt đầu containment.

### Ma trận quyết định nhanh

| Tình trạng quan sát | Cách ghi nhận thường phù hợp | Điều kiện cần kiểm tra |
|---|---|---|
| Tác động ban đầu chưa bao giờ chấm dứt; chỉ số xanh giả do traffic bị chặn | Reopen incident cũ | Tính liên tục của episode và closure gate trước |
| Tác động cũ đã hết; một đợt lỗi mới bắt đầu sau khoảng ổn định | New incident, liên kết recurrence nếu phù hợp | Onset mới, phạm vi, change và IC/SEV riêng |
| Incident khác ở dependency đang làm service cũ bị ảnh hưởng | New incident cho episode mới, link dependency-impact | Service nào chịu trách nhiệm ứng cứu và impact từng bên |
| Chỉ phát hiện thêm hậu quả lịch sử, hiện không có tác động đang diễn ra | Amendment và follow-up; cân nhắc review chuyên môn | Có cần thông báo/đối soát/authority mới không |
| Hai người mở hai record cho cùng một sự kiện | Chọn canonical incident, link duplicate-of theo policy | Giữ timeline, người tạo, quyết định và lịch sử của cả hai |
| Fix dài hạn chưa xong nhưng workaround an toàn, được theo dõi | Giữ incident đóng, tiếp tục follow-up | Residual risk có owner, guardrail, hạn và phê duyệt |
| Mitigation bị gỡ, cùng tác động tái xuất hiện ngay trong cùng episode | Reopen hoặc kích hoạt incident mới theo continuity policy | Episode có thực sự đã kết thúc chưa, có khoảng ổn định được xác minh không |
| Chỉ có một cảnh báo lặp nhưng chưa có user impact hay rủi ro cần ứng cứu | Alert/event/ticket theo policy; chưa tự tạo SEV incident | Ngưỡng alert, trend và trigger near miss |

Đây là khung tư duy, không phải quy định áp dụng giống nhau cho mọi tổ chức. **Incident policy cần định nghĩa trạng thái, quyền mở lại, quan hệ hồ sơ và cách xử lý duplicate.**

## 3. Xác định tính liên tục của một episode

Một câu hỏi quan trọng là: **sự cố cũ đã thực sự kết thúc chưa, hay đội chỉ ngừng điều phối khi tác động tạm thời giảm?**

### 3.1. Các yếu tố đánh giá

| Yếu tố | Gợi ý nghiêng về reopen | Gợi ý nghiêng về new incident |
|---|---|---|
| **Tính liên tục tác động** | Cùng cohort/request/job vẫn chịu ảnh hưởng, chưa từng đạt recovery gate | Tác động cũ chấm dứt và một onset mới được quan sát |
| **Khoảng ổn định** | Cửa sổ ổn định trước quá ngắn hoặc không đại diện tải | Có cửa sổ ổn định đủ theo policy/SLI rồi mới phát sinh episode mới |
| **Mitigation** | Mitigation ban đầu không hiệu lực, chưa gỡ hoặc vẫn giữ cùng điều kiện | Mitigation đã được gỡ an toàn, trạng thái baseline đã được xác minh |
| **Nguyên nhân** | Cùng điều kiện gây lỗi chưa được xử lý, lỗi chỉ tạm ẩn | Trigger/change/dependency mới, có thể cùng pattern nhưng episode khác |
| **Phạm vi** | Nhóm người dùng/region bị bỏ sót từ đầu | Nhóm hoặc vùng mới bị ảnh hưởng ở thời điểm mới |
| **Nhu cầu điều phối** | Cần tiếp tục cùng mục tiêu, cùng incident context và IC handoff | Cần IC, SEV, timeline, bridge và quyết định riêng |
| **Dữ liệu** | Hậu quả từ episode cũ vẫn chưa được containment/đối soát theo closure gate | Một tập giao dịch hoặc dataset mới bị ảnh hưởng bởi episode mới |

Không có một “cửa sổ 30 phút” hay “24 giờ” phổ quát để xác định tính liên tục. Một dịch vụ batch chạy theo ngày có thể cần cửa sổ dài hơn dịch vụ API có lưu lượng liên tục. Policy nên chọn **stability window theo loại SLI, chu kỳ workload và mức rủi ro**, đồng thời cho phép IC đánh giá ngoại lệ có ghi lý do.

### 3.2. Dấu hiệu “xanh giả”

Một dashboard có thể xanh dù tác động vẫn còn:

- Load shedding từ chối request trước khi vào application nên lỗi backend giảm nhưng người dùng không được phục vụ.
- Traffic shift bỏ hẳn một region/tenant khỏi mẫu đo.
- Circuit breaker OPEN khiến downstream không còn timeout, nhưng chức năng vẫn bị vô hiệu.
- Worker bị pause làm queue không tăng thêm trong một số metric, trong khi oldest age và TTL tiếp tục xấu.
- Client request không tới edge nên không xuất hiện trong dashboard.
- Chỉ đo request thành công, bỏ pending/unknown hoặc giao dịch đã commit nhưng response thất lạc.

Vì vậy, trước khi reopen hoặc kết luận recurrence, hãy xem **business outcome, mẫu số nhu cầu gốc, phạm vi bị loại trừ, dữ liệu và trạng thái workaround**. Đừng chỉ nhìn một đường latency.

### 3.3. Khoảng ổn định phải có bằng chứng

Một recovery gate có thể yêu cầu:

- SLI hành trình người dùng đạt ngưỡng qua số chu kỳ tải đại diện.
- Error/retry/timeout không tăng bất thường.
- Downstream có headroom và không bị quá tải do traffic chuyển vùng.
- Queue age, DLQ, retention và dữ liệu được đối soát trong phạm vi cần thiết.
- Các chức năng bị tắt/giảm tải được mô tả rõ; không gọi là fully restored nếu vẫn suy giảm.
- Monitoring và on-call route hoạt động, không bị silence ngoài dự kiến.

**Khoảng ổn định chỉ có giá trị với phạm vi đã đo.** Nếu peak traffic chưa xuất hiện, ghi rõ điều kiện chưa thử và residual risk.

## 4. Khi nào nên reopen incident cũ?

### 4.1. Các điều kiện thường ủng hộ reopen

1. **Closure gate bị chứng minh là chưa đạt:** user outcome chưa phục hồi, dữ liệu chưa an toàn hoặc rủi ro nghiêm trọng đã bị bỏ sót.
2. **Episode chưa chấm dứt:** tác động tiếp diễn hoặc giảm tạm thời do một biện pháp đang giữ, nhưng vẫn là cùng episode theo định nghĩa của tổ chức.
3. **Mitigation thất bại:** biện pháp được ghi nhận là hiệu quả thực tế không có tác dụng hoặc tạo ra một phần tác động cũ.
4. **Phạm vi ảnh hưởng ban đầu bị đánh giá thiếu:** cohort/region/client đã chịu tác động từ cùng onset nhưng chỉ được phát hiện sau closure.
5. **Một hành động được cho là hoàn tất nhưng thực tế chưa hoàn tất**, khiến mục tiêu phục hồi ban đầu không đạt.
6. **Người có thẩm quyền yêu cầu tiếp tục cùng incident** theo policy, chẳng hạn phát hiện mới cho thấy cùng một rủi ro đang diễn tiến.

### 4.2. Ví dụ

Incident checkout được đóng lúc 10:20 sau khi rollback về v1. Lúc 10:45, một số session dài vẫn gửi request tới v2 và tiếp tục gây lỗi; nhóm người dùng này thuộc cùng cohort bị ảnh hưởng từ 09:02. Nếu recovery gate ban đầu không bao phủ session dài và tác động chưa từng kết thúc đối với cohort đó, **reopen incident cũ** có thể phù hợp. Timeline cần ghi phát hiện muộn và điều chỉnh impact; không thay mốc onset để làm cho thời lượng ngắn đi.

Một ví dụ khác: worker báo cáo bị pause, dashboard queue depth ổn định nên IC tưởng đã phục hồi. Sau closure phát hiện oldest message age vượt retention, một phần job đã hết hạn. Nếu đây là hậu quả của cùng episode và closure gate data safety chưa đạt, phải đánh giá reopen/incident response chuyên biệt ngay, đồng thời giữ snapshot closure cũ.

### 4.3. Reopen không phải xóa dấu vết closure

Record nên giữ:

- Thời điểm và người phê duyệt closure lần đầu.
- Trạng thái, evidence và residual risk tại thời điểm closure.
- Thời điểm phát hiện điều kiện reopen, nguồn và người báo.
- Lý do: tác động liên tục, recovery gate không đạt, impact bị bỏ sót hay mitigation thất bại.
- Người có thẩm quyền quyết định reopen và IC mới/được tái chỉ định.
- SEV hiện tại, scope mới, action log và communication updates.
- Thời điểm đóng lần tiếp theo và snapshot mới, nếu sau đó đủ điều kiện.

**Không ghi đè `closed_at` cũ bằng thời gian mới.** Lưu lịch sử closure/reopen như các sự kiện riêng để báo cáo và postmortem có thể tái dựng.

## 5. Khi nào nên tạo incident mới?

Tạo record mới khi có **một episode tác động mới cần điều phối độc lập**. Những chỉ dấu thường gặp:

- Tác động cũ đã kết thúc theo recovery criteria và có khoảng ổn định phù hợp.
- Có onset mới được xác định bằng metric, audit, phản ánh khách hàng hoặc dữ liệu nghiệp vụ.
- Có change, dependency failure, điều kiện tải hoặc trigger mới.
- Phạm vi/SEV/đội phụ trách khác đủ để cần IC, timeline và quyết định riêng.
- Việc gộp với incident cũ sẽ làm sai thời lượng, số lượng người dùng hoặc ownership.

### Ví dụ

Checkout v2 đã được cô lập; v1 phục vụ ổn định qua các chu kỳ tải đại diện, payment reconciliation hoàn tất trong phạm vi và các mitigation được gỡ an toàn. Ngày hôm sau, một certificate rotation mới làm Inventory không thể kết nối, khiến Checkout timeout. Đây là **episode mới**. Có thể liên kết `recurrence-of` hoặc `same-service-pattern` với incident trước nếu có giá trị học tập, nhưng không kéo `closed_at` của incident cũ sang ngày hôm sau.

### Cùng nguyên nhân không nhất thiết là cùng incident

Một lỗi thiết kế retry có thể tái phát ở hai thời điểm cách nhau nhiều ngày. Nếu lần đầu đã kết thúc, lần hai có onset, impact và IC response riêng, hãy tạo incident mới, link tới finding/fix chưa hoàn thành. Điều này giúp:

- Đo số lần tái diễn và mức độ nghiêm trọng của từng episode.
- Thấy rõ action item trước chưa được thực thi/kiểm chứng.
- Tách timeline và truyền thông của lần mới.
- Phân tích vì sao kiểm soát trước đó không ngăn được lần tái phát.

Không gộp hai incident chỉ để giảm số record hoặc che một fix quá hạn.

## 6. Incident liên quan: thiết kế quan hệ thay vì gộp mọi thứ

### 6.1. Các quan hệ hữu ích

| Relationship | Ý nghĩa | Ví dụ |
|---|---|---|
| `recurrence-of` | Episode mới có pattern giống hoặc tái diễn từ incident trước | Retry storm lặp lại sau một tuần |
| `reopened-from` | Record được mở lại vì episode cũ chưa thực sự kết thúc | Session cũ tiếp tục lỗi sau closure |
| `caused-by` | Có bằng chứng sự kiện này do sự kiện/điều kiện kia gây ra | Một thay đổi cụ thể gây lỗi dependency |
| `triggered-by` | Có bằng chứng trigger từ thay đổi/sự kiện khác | Certificate rotation kích hoạt lỗi kết nối |
| `dependency-impact` | Một incident ở dependency gây tác động cho service khác | Inventory outage làm Checkout chậm |
| `follow-on` | Tác động tiếp nối cần quản lý riêng | Backlog mất dữ liệu phát hiện sau incident API |
| `same-change` | Hai incident liên quan cùng deployment/change nhưng chưa kết luận nhân quả | Cùng release window ở hai service |
| `same-pattern` | Có triệu chứng/điều kiện tương tự, nguyên nhân chưa rõ | Nhiều timeout khi connection pool cao |
| `duplicate-of` | Record khác mô tả cùng episode và cần canonical record | Hai đội cùng mở incident cho một outage |
| `supersedes` | Record mới thay thế record sai/không phù hợp theo quy trình | Duplicate được xử lý bằng record canonical |

Các tên quan hệ chỉ là **mô hình gợi ý**. Công cụ thật có thể dùng loại link khác; điều quan trọng là không gán `caused-by` khi mới có tương quan thời gian.

### 6.2. Parent/child hay peer link?

Không phải incident liên quan nào cũng cần parent/child:

- **Parent/child** hữu ích khi một sự kiện lớn được tách thành các luồng ứng cứu/impact có owner khác nhau, nhưng cần một incident tổng hợp để điều phối và truyền thông.
- **Peer/related** hữu ích khi hai episode độc lập cần IC và timeline riêng nhưng có chung change, dependency hoặc pattern.
- **Duplicate/canonical** hữu ích khi nhiều record trùng cùng một episode; một record được chỉ định canonical, các record khác giữ liên kết và lịch sử.

Tránh tạo một “parent incident” làm nơi chứa tất cả mà không có owner, severity và tiêu chí riêng. Parent cần có mục tiêu tổng hợp và người điều phối rõ; child vẫn cần timeline, impact, IC và quyết định theo phạm vi của nó.

### 6.3. Sơ đồ liên kết ví dụ

```mermaid
flowchart TD
    P["INC-100: Checkout outage, 20/11"] -->|follow-up| A["FIX-RETRY-01: Retry budget"]
    P -->|reopened-from nếu cùng episode| R["INC-100 reopened: session cũ tiếp tục lỗi"]
    P -->|recurrence-of nếu episode đã kết thúc| N["INC-117: Checkout timeout ngày sau"]
    D["INC-116: Inventory dependency outage"] -->|dependency-impact| N
    N -->|same-pattern, chưa kết luận cause| A
    X["INC-118: duplicate record"] -->|duplicate-of| N
```

Trong ví dụ, chỉ **một nhánh thực tế** được chọn sau khi phân tích: `R` hoặc `N`, không mặc định tạo cả hai. `INC-116` có thể là incident của dependency, còn `INC-117` là incident ảnh hưởng Checkout; mối quan hệ được ghi rõ để hai IC phối hợp.

## 7. Cây quyết định: reopen, new hay related?

```mermaid
flowchart TD
    A["Có tín hiệu hoặc bằng chứng mới sau closure"] --> B["Đánh giá an toàn và tác động ngay"]
    B --> C{"Có hại đang diễn ra / cần ứng cứu?"}
    C -->|Có| D["Kích hoạt on-call/IC, containment và phân cấp hiện tại"]
    C -->|Chưa rõ| E["Xác minh khẩn cấp; giữ guardrail phù hợp"]
    C -->|Không| F["Xác định loại thông tin mới"]
    D --> G{"Episode cũ có thực sự đã kết thúc?"}
    E --> G
    F --> H{"Chỉ là thông tin lịch sử/đính chính?"}
    H -->|Có| I["Amendment + follow-up; review nghĩa vụ thông báo"]
    H -->|Không| G
    G -->|Không, tác động liên tục/closure gate sai| J["Reopen incident cũ theo authority"]
    G -->|Có, episode mới có onset riêng| K["Tạo incident mới với ID/SEV/IC riêng"]
    G -->|Không có incident mới, chỉ action chưa xong| L["Giữ follow-up/risk tracker; không reopen tự động"]
    K --> M{"Có quan hệ với incident cũ?"}
    M -->|Có| N["Liên kết recurrence/caused-by/dependency/follow-on"]
    M -->|Không| O["Quản lý incident độc lập"]
    J --> P["Giữ snapshot cũ, ghi reopen event và thông báo"]
    N --> Q["Đồng bộ owner, timeline và communications"]
    O --> Q
    I --> Q
    L --> Q
    P --> Q
```

### Cách dùng cây quyết định

1. **An toàn trước:** nếu đang có hại, mở đường ứng cứu theo quy trình trước khi phân loại hồ sơ.
2. **Tính liên tục:** kiểm tra impact có từng đạt recovery criteria và có khoảng ổn định đủ đại diện không.
3. **Mục đích của thông tin mới:** dữ kiện lịch sử, tác động chưa kết thúc, hay episode mới?
4. **Mối liên hệ:** chỉ gắn quan hệ nhân quả khi có bằng chứng; nếu chưa, dùng `same-pattern`/`suspected-related` hoặc ghi giả thuyết.
5. **Lịch sử:** không xóa snapshot, ID hoặc thời điểm closure ban đầu.

## 8. Phân cấp SEV và vai trò IC khi reopen hoặc tạo mới

### 8.1. Không tự kế thừa SEV cũ

Khi mở lại hoặc tạo incident mới, **đánh giá mức nghiêm trọng theo impact hiện tại và policy**. Không mặc định:

- Reopen thì giữ nguyên SEV cũ.
- New incident cùng service thì phải cùng SEV.
- Một incident có parent SEV cao thì mọi child tự động cùng mức.
- Severity thấp nghĩa là không cần incident record.

Impact có thể đã tăng hoặc giảm: số tenant, region, user journey, tính đúng đắn dữ liệu, khả năng phục hồi, nghĩa vụ và độ kéo dài đều cần xem xét. Nếu policy quy định **mức tối thiểu theo loại rủi ro** (security/data/payment), tuân thủ điều đó kể cả số request nhỏ.

### 8.2. Ai được mở lại?

Policy có thể cho phép on-call/IC reopen trực tiếp, hoặc yêu cầu người giữ vai trò incident manager. Cần xác định:

- Ai được **declare/reopen** khẩn cấp?
- Ai được thay đổi SEV?
- Ai chỉ có quyền tạo ticket nhưng phải gọi IC?
- Ai được đóng lần nữa?
- Khi IC cũ vắng, ai là IC mới/acting IC?
- Ai được phép xác nhận risk acceptance và closure?

Không chờ người IC cũ quay lại nếu đang có tác động nguy hiểm. Ghi rõ **IC được chỉ định hiện tại**, thời điểm nhận vai trò và handoff từ record cũ.

### 8.3. IC cũ không mặc nhiên sở hữu incident mới

Một incident mới cần người chỉ huy theo quy trình trực hiện tại. IC cũ có thể cung cấp bối cảnh hoặc tham gia với vai trò technical advisor, nhưng không nên tự tiếp tục điều phối một episode mới khi đã kết thúc nhiệm vụ. Ngược lại, khi reopen cùng episode, policy có thể chỉ định IC mới để duy trì continuity mà không phụ thuộc người cũ có mặt.

### 8.4. Nhiều incident đồng thời

Nếu một dependency incident và một service incident cùng hoạt động:

- Mỗi record có IC/SEV/impact và mục tiêu riêng.
- Chỉ định **liaison/integration owner** nếu cần phối hợp.
- Đồng bộ các thay đổi chung, traffic shifts, data consistency và thông báo.
- Ghi rõ service nào đang làm nguồn lỗi, service nào đang chịu tác động; tránh đổ lỗi.
- Một incident không được tự đóng chỉ vì incident dependency đã được đóng; cần xác minh outcome ở phía người dùng của nó.

## 9. Xử lý bằng chứng mới sau closure

Không phải mọi bằng chứng mới đều yêu cầu reopen. Hãy phân loại:

| Bằng chứng mới | Hiện trạng tác động | Xử lý hồ sơ thường phù hợp |
|---|---|---|
| Callback thanh toán xác nhận giao dịch đã thành công muộn; không còn nguy cơ đang diễn ra | Tác động lịch sử đã được xử lý | Amendment/snapshot đối soát; follow-up nếu có ngoại lệ |
| Callback cho thấy có giao dịch trùng và việc thu tiền tiếp tục xảy ra | Hại dữ liệu/tài chính đang diễn ra | Kích hoạt ứng cứu; reopen/new theo continuity, data/payment escalation |
| Client log cho thấy cohort đã bị bỏ sót từ onset ban đầu | Tác động episode cũ bị đánh giá thiếu | Amendment impact và cân nhắc reopen/review theo closure policy |
| Một release mới gây lỗi cùng triệu chứng sau thời gian ổn định | Episode mới | New incident; link recurrence/same-pattern |
| Fix ticket chưa xong nhưng workaround vẫn an toàn, monitoring tốt | Chưa có impact mới | Tiếp tục follow-up, không reopen chỉ vì ticket mở |
| Một alert lặp nhưng không có user impact và không vượt near-miss trigger | Chưa đủ điều kiện incident | Event/alert/trend record theo policy |
| Postmortem phát hiện giả thuyết nguyên nhân cũ sai, nhưng hệ thống ổn định | Không có tác động đang diễn ra | Amendment postmortem, mở technical investigation/action |
| Alert/monitor bị silence ngoài ý muốn, chưa có outage | Rủi ro phát hiện tăng | Khôi phục monitor, risk/action; incident nếu trigger policy yêu cầu |

### 9.1. Hậu quả lịch sử so với tác động đang tiếp diễn

Ví dụ 100 report jobs đã hết TTL hôm qua, hiện không còn job nào có thể phục hồi. Đây là hậu quả nghiêm trọng cần điều tra, thông báo và hành động khắc phục; **không nhất thiết phải reopen chỉ vì phát hiện muộn** nếu episode đã kết thúc và không còn ứng cứu đang diễn ra. Nhưng nếu queue hiện vẫn đang mất job hoặc các giao dịch mới tiếp tục bị sai, cần ứng cứu ngay.

Phân biệt **tình trạng hiện tại** và **mức nghiêm trọng lịch sử**. Đừng hạ nhẹ hậu quả đã xảy ra chỉ vì hiện hệ thống xanh.

### 9.2. Cập nhật impact count có phiên bản

Giữ snapshot cũ và bổ sung snapshot mới:

| Snapshot | As-of | Completed | Failed | Pending/unknown | Ý nghĩa |
|---|---|---:|---:|---:|---|
| Impact v1 | 09:24 UTC | 1.590 | 510 | 300 | Kết quả tại lúc core recovery |
| Reconciliation v2 | 10:05 UTC | 1.870 | 530 | 0 | Kết quả sau khi xử lý 300 pending |
| Late evidence v3 | Ngày sau | Theo kết quả xác minh mới | Theo kết quả xác minh mới | Theo kết quả xác minh mới | Không ghi đè v1/v2 |

Các số trên chỉ minh họa. Mỗi snapshot cần cùng **định nghĩa logical operation**, nguồn, query/ledger, phạm vi cohort, timezone và người xác nhận. Nếu đổi phương pháp tính, nêu rõ vì sao các phiên bản không so sánh trực tiếp.

## 10. Tránh tạo incident trùng lặp

Hai đội có thể đồng thời nhận alert và mở hai incident cho cùng một outage. Không nên xóa một record mà không lưu lịch sử.

### 10.1. Quy trình canonical record

1. Xác minh hai record có cùng onset/impact/episode hay không.
2. Chọn một record làm **canonical** theo policy — thường là record được IC/incident program chỉ định.
3. Record còn lại chuyển sang trạng thái duplicate/superseded theo khả năng công cụ.
4. Gắn `duplicate-of` với canonical ID; giữ creator, timestamps, notes, links và hành động đã ghi.
5. Di chuyển/liên kết evidence và decisions còn giá trị, tránh mất các thông tin chỉ có ở record duplicate.
6. Thông báo hai nhóm, on-call và các kênh đã được cập nhật để tránh status khác nhau.
7. Nếu một record đã có IC/SEV riêng hoặc impact riêng, xác minh kỹ trước khi gộp; có thể đó là incident liên quan chứ không phải duplicate.

### 10.2. Dấu hiệu hai record thực sự trùng

- Cùng sự kiện gây tác động, cùng khoảng onset và phạm vi.
- Một record chỉ lặp lại nội dung/alert của record kia, không có episode mới.
- Hai nhóm đang xử lý cùng một mục tiêu phục hồi và cùng tập user impact.
- Không có bằng chứng cho thấy một service/region có incident độc lập.

**Cùng symptom không đủ để kết luận duplicate.** Một outage chung có thể tạo nhiều incident service riêng nếu từng bên có ownership, impact và quy trình ứng cứu khác nhau. Trong trường hợp ấy, dùng parent/related links thay vì gộp.

## 11. Trạng thái sau closure và điều kiện monitoring

Incident đóng có thể còn **follow-up, workaround hoặc residual risk**. Cần xác định một trong các trạng thái quản lý:

- **Closed with monitored residual risk:** incident đã đóng theo policy, risk có owner/monitor/expiration.
- **Closed with follow-up actions:** công việc phòng ngừa tiếp tục ở tracker, không có hại đang diễn ra.
- **Reopened:** episode cũ tiếp tục hoặc closure gate bị chứng minh sai.
- **New incident linked:** episode mới cần response riêng.
- **Amended record:** cập nhật lịch sử hoặc impact mà không cần mở lại ứng cứu.

Không sử dụng nhãn `Closed` để che một workaround không có owner, monitor bị tắt hoặc rủi ro dữ liệu chưa được containment. Nếu residual risk vượt giới hạn chấp nhận hoặc bắt đầu gây hại, escalate/reopen/new theo policy.

### Monitoring cần trả lời

| Loại residual | Tín hiệu theo dõi | Trigger xem xét mở incident |
|---|---|---|
| Feature flag OFF | User journey bị suy giảm, dependency health, staged enable result | Bật lại gây lỗi cốt lõi hoặc tác động vượt giới hạn |
| Worker concurrency thấp | Oldest age, DLQ, retention, accepted/completed | Nguy cơ mất job/vi phạm SLA đang diễn ra |
| Traffic ở region dự phòng | Writer ownership, replication lag, capacity, error theo vùng | Mất data safety, split-brain hoặc vùng đích mất khả năng phục vụ |
| Retry fix chưa production | Retry ratio, downstream saturation, canary | Tác động tái diễn vượt trigger incident |
| Payment reconciliation | Unknown transactions, duplicate detector, vendor callbacks | Giao dịch sai hoặc thu tiền trùng đang tiếp tục |
| Alert bị thay đổi | Rule health, notification route, synthetic/business SLI | Mất khả năng phát hiện rủi ro quan trọng theo policy |

### Watch period không phải một con số chung

Chọn thời gian theo **chu kỳ tải, batch schedule, độ trễ callback, retention, rủi ro và SLO**. Một API có thể quan sát qua nhiều chu kỳ traffic trong ngày; một báo cáo chạy ban đêm cần đợi batch kế tiếp; payment callback có thể đến chậm theo hợp đồng. Ghi:

- Bắt đầu/kết thúc cửa sổ theo timezone.
- Điều kiện đại diện đã quan sát và điều kiện chưa xuất hiện.
- Ai theo dõi và ai thay thế khi đổi ca.
- Dashboard/alert và ngưỡng escalation.
- Khi nào kết thúc monitoring hoặc chuyển sang BAU.

Không tự kết luận “đã watch 30 phút nên an toàn” nếu tải cao điểm hoặc batch chưa chạy.

## 12. Tình huống xuyên suốt: checkout phục hồi rồi lỗi tái xuất hiện

**Bối cảnh giả định:** Incident `INC-100` xảy ra ngày 20/11. Checkout v2 retry quá mức khi Inventory chậm. IC rollback về v1, giảm worker concurrency; checkout phục hồi, status page cập nhật và incident được đóng sau khi closure gates đạt theo policy. Fix retry dài hạn vẫn nằm trong follow-up `FIX-RETRY-01`.

### Trường hợp A — Cùng episode, chưa thực sự kết thúc

Sau 20 phút, request từ session cũ vẫn đi vào v2 do connection lâu dài chưa drain; cùng nhóm người dùng tiếp tục timeout. Dashboard tổng hợp traffic mới chỉ thấy v1 nên hiển thị xanh.

**Phân loại:** Reopen `INC-100` có thể phù hợp vì recovery gate đã bỏ sót session cũ và tác động của episode ban đầu chưa chấm dứt.

Việc cần làm:

1. Kích hoạt IC/on-call theo policy, giữ/khôi phục biện pháp an toàn.
2. Ghi `reopened_at`, nguồn bằng chứng session và phạm vi bị bỏ sót.
3. Giữ `closed_at` ban đầu và snapshot closure v1.
4. Đánh giá SEV theo impact hiện tại; không tự kế thừa SEV cũ.
5. Cập nhật communications/status page nếu người dùng tiếp tục bị ảnh hưởng.
6. Kiểm tra vì sao monitor không bao phủ session dài và tạo action riêng.

### Trường hợp B — Episode mới sau khi đã ổn định

Checkout đã chạy v1 qua các chu kỳ tải, session v2 đã drain, payment reconciliation hoàn tất trong phạm vi, report backlog đã an toàn. Ngày 22/11, certificate rotation mới làm Inventory mất kết nối và checkout timeout.

**Phân loại:** Tạo `INC-117` mới, liên kết `recurrence-of` hoặc `same-service-pattern` với `INC-100` nếu có cơ sở. Không thay `closed_at` của `INC-100`.

Việc cần làm:

1. Tạo incident ID mới, timeline, scope và SEV riêng.
2. Chỉ định IC/on-call hiện tại; ghi service dependency và change liên quan.
3. Liên kết `INC-100` và `FIX-RETRY-01` để xem fix cũ có liên quan hay không.
4. Không kết luận retry fix gây lỗi mới khi trigger quan sát ban đầu là certificate rotation.
5. Cập nhật status/communications cho episode mới.
6. Postmortem có thể review cả hai episode theo quan hệ pattern, nhưng giữ dữ liệu và quyết định riêng.

### Trường hợp C — Chỉ có dữ kiện muộn

Ngày 23/11, vendor xác nhận 12 giao dịch pending từ `INC-100` thực ra đã thất bại; không còn thao tác mới và tất cả trường hợp đã được xử lý theo quy trình.

**Phân loại:** Amendment snapshot và cập nhật reconciliation/follow-up. Không cần reopen chỉ vì con số lịch sử thay đổi, nếu không có tác động cần ứng cứu và policy không yêu cầu.

Nếu vendor đồng thời phát hiện 3 giao dịch bị thu trùng và việc retry tiếp tục xảy ra, phải đánh giá hại hiện tại và kích hoạt incident response ngay.

## 13. Tình huống: một dependency incident và một service incident

Inventory gặp outage độc lập. Checkout timeout theo, nhưng payment và order service vẫn hoạt động. Hai đội cùng điều phối:

- `INC-INV-20`: incident của Inventory, owner và IC ở đội Inventory.
- `INC-CHK-31`: incident của Checkout, owner và IC ở đội Checkout, link `dependency-impact` tới `INC-INV-20`.

**Không nhất thiết chỉ một record cho toàn bộ hệ thống.** Mỗi bên có thể cần:

| Nội dung | Inventory incident | Checkout incident |
|---|---|---|
| User/system impact | API Inventory không sẵn sàng | Người dùng không hoàn tất checkout |
| IC | Inventory IC | Checkout IC |
| SEV | Theo impact và policy của Inventory | Theo impact người dùng Checkout |
| Mitigation | Failover/cache/quota ở Inventory | Fallback/disable optional path/load shedding |
| Recovery gate | Inventory correctness/latency/capacity | Valid checkout completions và payment correctness |
| Communication | Dependency/service status liên quan | Trạng thái hành trình checkout |
| Closure | Theo điều kiện Inventory | Chỉ khi Checkout tự xác minh phục hồi |

Khi Inventory đóng, Checkout không tự động đóng. Cần đo **kết quả ở phía người dùng cuối** và đảm bảo mitigation ở Checkout được gỡ/giữ có kiểm soát.

## 14. Tình huống: dữ liệu thanh toán phát hiện sau closure

Một payment timeout đã được coi là resolved vì không thấy lỗi ứng dụng. Hai ngày sau, ledger và provider báo có giao dịch trùng. Đội cần:

1. **Xác định nguy cơ hiện tại:** có giao dịch mới bị thu trùng, retry chưa dừng hay chỉ phát hiện hậu quả cũ?
2. **Bảo vệ người dùng:** chặn cơ chế gây trùng nếu đang hoạt động, kiểm soát retries và action bù theo domain authority.
3. **Kích hoạt quy trình chuyên môn:** Payment/Data/Security/Finance/Support theo policy, không đưa chi tiết giao dịch ra kênh rộng.
4. **Chọn reopen hay new:** cùng episode bị bỏ sót hoặc closure gate sai thì reopen; episode mới có onset riêng thì new; hậu quả lịch sử đã dừng thì amendment/follow-up có thể phù hợp.
5. **Giữ evidence:** snapshot ledger/vendor, as-of, query, idempotency keys, audit và người xác minh.
6. **Đánh giá SEV/communications:** không kế thừa mức cũ nếu impact hiện tại khác; thông báo theo nghĩa vụ và hướng dẫn khách hàng chính xác.
7. **Cập nhật postmortem/action:** vì sao closure trước đó tin rằng không có duplicate, nguồn nào chưa được quan sát, và guardrail nào cần bổ sung.

Không ghi “đã reopen” chỉ để ticket được chú ý nếu sự kiện thực tế là một episode mới. **Tên hồ sơ không thay thế quy trình bảo vệ dữ liệu và quyền lợi khách hàng.**

## 15. Mẫu runbook YAML: quyết định reopen/new/related

Mẫu sau là **khung ghi quyết định minh họa**, không phải schema bắt buộc hoặc công cụ tự mở incident. Cần ánh xạ trạng thái, quyền và relationship sang hệ thống được tổ chức phê duyệt. Các trường `PENDING` phải được xác nhận bằng dữ liệu thực.

```yaml
assessment:
  id: "POST-CLOSURE-REVIEW-001"
  observed_at: "2026-11-22T09:15:00Z"
  source_incident:
    id: "INC-100"
    original_closed_at: "2026-11-20T10:20:00Z"
    closure_snapshot: "INC-100-closure-v1"
    original_severity: "Theo policy tại thời điểm đó"
  signal:
    summary: "Checkout timeout xuất hiện lại sau closure"
    source_links:
      - "Link SLI có absolute time range"
      - "Link alert/event"
      - "Link support report nếu có"
    current_user_impact: "PENDING_VALIDATION"
    data_safety: "PENDING_DOMAIN_CHECK"
    active_mitigation: "Kiểm tra flag, route, worker và retry policy"

decision:
  classification: "PENDING"
  allowed_values:
    - "REOPEN_SAME_EPISODE"
    - "CREATE_NEW_INCIDENT"
    - "AMENDMENT_ONLY"
    - "FOLLOW_UP_ONLY"
    - "EVENT_OR_ALERT_ONLY"
    - "DUPLICATE_LINK"
  rationale: "Ghi bằng chứng về continuity, onset và scope"
  approved_by: "IC/Incident Manager theo policy"
  approved_at: "PENDING"
  policy_reference: "Incident lifecycle policy/version"

reopen:
  source_incident_id: "INC-100"
  reopened_at: "PENDING"
  reason: "PENDING"
  evidence:
    - "Bằng chứng tác động chưa từng kết thúc hoặc closure gate sai"
  current_severity: "Đánh giá lại theo impact hiện tại"
  incident_commander: "IC mới/được tái chỉ định"
  original_closed_at_preserved: true
  closure_snapshot_preserved: true

new_incident:
  id: "INC-117"
  declared_at: "PENDING"
  impact_onset: "PENDING"
  current_severity: "Theo policy và impact episode mới"
  incident_commander: "IC hiện tại"
  parent_or_peer_relation: "PEER_OR_CHILD_AS_JUSTIFIED"
  related_to:
    - id: "INC-100"
      relationship: "RECURRENCE_OF_OR_SAME_PATTERN"
      confidence: "CONFIRMED_OR_HYPOTHESIS"
    - id: "INC-INV-20"
      relationship: "DEPENDENCY_IMPACT"
      confidence: "EVIDENCE_BASED"

amendment:
  required: false
  source_snapshot: "INC-100-closure-v1"
  new_version: "PENDING"
  reason: "PENDING"
  changed_fields: []
  evidence_links: []
  approver: "Theo policy"

coordination:
  incident_owner: "IC được chỉ định"
  technical_owner: "Service owner"
  data_owner: "Khi có ảnh hưởng dữ liệu"
  communications_owner: "Theo ma trận incident"
  current_watch:
    - "Business SLI theo cohort/region"
    - "Retry/error và downstream saturation"
    - "Queue age/DLQ/retention nếu có"
    - "Payment reconciliation nếu có"
  escalation_trigger: "Ngưỡng đã được policy/owner xác nhận"

links:
  previous_incident: "INC-100"
  evidence_manifest: "Link có phân quyền"
  mitigation_register: "Link FIX/MIT/RISK tracker"
  postmortem: "Link review liên quan"
  communications: "Link message version theo audience"

audit:
  decision_recorded_by: "Người ghi nhận"
  decision_timestamp: "PENDING"
  previous_state_preserved: true
  next_review_at: "Theo risk/policy"
  handoff_acknowledged: false
```

**Lưu ý:** không điền đồng thời cả `reopen` và `new_incident` như hai quyết định đã thực hiện. Mẫu chứa nhiều nhánh để minh họa lựa chọn; bản ghi thực phải ghi rõ nhánh được phê duyệt, giữ các nhánh khác ở trạng thái không áp dụng.

## 16. Mã giả hỗ trợ phân loại

Đoạn Python dưới đây chỉ giúp chuẩn hóa các câu hỏi cần đánh giá. Nó **không tự động quyết định SEV, mở incident hoặc thay quyền IC**.

```python
def classify_post_closure_signal(signal):
    """
    signal fields are evidence-backed assessments, not raw alert guesses.
    Returns a recommendation for human review only.
    """
    if signal.get("active_harm") is True:
        if signal.get("same_episode_continuity") is True:
            recommendation = "REOPEN_SAME_EPISODE"
        elif signal.get("new_onset_confirmed") is True:
            recommendation = "CREATE_NEW_INCIDENT"
        else:
            recommendation = "DECLARE_OR_ESCALATE_PENDING_CLASSIFICATION"

    elif signal.get("historical_fact_only") is True:
        recommendation = "AMENDMENT_OR_FOLLOW_UP"

    elif signal.get("duplicate_record_confirmed") is True:
        recommendation = "LINK_TO_CANONICAL_INCIDENT"

    elif signal.get("risk_triggered") is True:
        recommendation = "ASSESS_INCIDENT_TRIGGER_AND_OWNER"

    else:
        recommendation = "MONITOR_OR_TRACK_AS_EVENT"

    return {
        "recommendation": recommendation,
        "requires_human_authority": True,
        "evidence_to_review": signal.get("evidence_ids", []),
        "uncertainties": signal.get("unknowns", []),
    }


# Example only: a continuing impact from the original episode.
example = {
    "active_harm": True,
    "same_episode_continuity": True,
    "new_onset_confirmed": False,
    "evidence_ids": ["EVD-ROUTE-SESSION-01", "EVD-CHECKOUT-02"],
    "unknowns": ["Long-lived client sessions not fully sampled"],
}
print(classify_post_closure_signal(example))
```

### Những điều không nên tự động hóa chỉ bằng logic trên

- Xác định nguyên nhân nhân quả từ hai alert cùng thời điểm.
- Quyết định risk acceptance, severity hoặc quyền phê duyệt.
- Đánh dấu data safety khi ledger chưa được domain owner xác minh.
- Gộp incident có nhiều service/IC chỉ vì tên symptom giống nhau.
- Tự đóng incident khi metric xanh trong một cửa sổ ngắn.

Máy có thể nhắc **cần xem xét**, nhưng IC và owner chuyên môn phải đánh giá bằng chứng, policy và tác động.

## 17. Truyền thông khi mở lại hoặc tạo incident mới

Khi trạng thái sau closure thay đổi, những người từng nhận thông báo có thể tiếp tục tin rằng sự cố đã kết thúc. Cần **cập nhật đúng audience, đúng nội dung và đúng mốc**, không chỉ tạo record nội bộ.

### 17.1. Khi reopen

Thông điệp nội bộ có thể nói:

> “INC-100 được mở lại lúc [timestamp + timezone] sau khi phát hiện [tác động/closure gate chưa đạt] trong phạm vi [cohort/region]. Snapshot closure ban đầu vẫn được giữ; đội đang xác minh tính liên tục của episode và cập nhật SEV theo impact hiện tại. On-call/IC đã nhận điều phối; các biện pháp bảo vệ [đã xác minh] được giữ cho đến khi có quyết định mới.”

Thông báo khách hàng nên nói **tác động hiện tại và hành động họ cần thực hiện**, không buộc người dùng hiểu thuật ngữ “reopen”.

### 17.2. Khi tạo incident mới

Thông điệp nên có ID mới và nêu nếu cần rằng đây là một sự kiện mới:

> “Chúng tôi đang xử lý một sự cố mới ảnh hưởng đến [hành trình/phạm vi] từ khoảng [mốc]. Sự kiện này được theo dõi riêng với incident trước để cập nhật phạm vi và tiến độ chính xác. [Chức năng] hiện [trạng thái], và chúng tôi sẽ cung cấp thông tin tiếp theo qua [kênh].”

Không nói “cùng nguyên nhân” cho tới khi có bằng chứng. Có thể nói “có triệu chứng tương tự và đang được điều tra mối liên hệ” nếu đúng.

### 17.3. Khi chỉ amendment

Thông điệp đính chính nên nêu **điều chỉnh nào, vì sao và có thay đổi hướng dẫn người dùng hay không**. Nếu chỉ cập nhật một con số lịch sử không tác động khách hàng, có thể chỉ sửa hồ sơ nội bộ theo policy. Không gửi thông báo rộng gây hoang mang nếu không cần, nhưng cũng không giữ thông tin sai ở nơi người dùng vẫn dựa vào.

### 17.4. Đồng bộ các kênh

Kiểm tra:

- Incident channel và on-call handoff có IC/SEV/ID mới hoặc trạng thái reopen chính xác.
- Status page giữ lịch sử incident cũ và đăng update/incident mới theo policy.
- Support macro/FAQ phân biệt giao dịch cũ đang đối soát với yêu cầu mới.
- Leadership/Product/Business nhận được quan hệ giữa incident và rủi ro follow-up.
- Vendor case được mở lại hoặc tạo case mới với internal owner nếu cần.
- Postmortem/tracker có link hai chiều và không xóa snapshot cũ.

**Không sửa status page của incident cũ thành “ongoing” chỉ để dùng lại URL** nếu sự kiện mới cần record/status entry riêng theo policy. Ngược lại, nếu incident cũ được reopen, giữ lịch sử các lần update và ghi rõ thời điểm mở lại.

## 18. Bảo toàn chỉ số vận hành khi reopen/new

### 18.1. MTTR và thời lượng tác động

Nếu reopen cùng episode, có thể cần tính thời gian tác động **liên tục hoặc tổng thời gian** theo định nghĩa nội bộ. Nếu tạo incident mới, đo thời lượng episode mới riêng và liên kết pattern. Không có một cách tính MTTR phổ quát:

- Một tổ chức tính từ impact onset đến recovery.
- Một tổ chức tính từ declared đến resolved.
- Có tổ chức tách time-to-detect, time-to-mitigate và time-to-restore.

Phải ghi rõ metric definition và các lần reopen/recovery; không đổi timestamp để làm chỉ số đẹp.

### 18.2. Reopen có thể làm thay đổi snapshot báo cáo

Incident ban đầu đóng ngày 20/11 rồi mở lại ngày 20/11 lúc 11:00 vì session cũ còn lỗi. Báo cáo có thể:

- Ghi **một episode liên tục** với hai mốc closure/reopen, nếu policy định nghĩa như vậy.
- Ghi **hai khoảng impact** trong cùng incident nếu tác động đã gián đoạn nhưng chưa hoàn tất closure.

Điều quan trọng là policy và hồ sơ phải cho thấy cách tính. Không chỉ lấy `closed_at` cuối rồi xóa mốc đóng đầu; nếu cần một metric “thời gian đến lần phục hồi đầu tiên” và một metric “thời gian tới closure cuối”, phải tách.

### 18.3. New incident liên quan không được gộp mẫu số

Nếu incident mới có 500 logical operations bị ảnh hưởng, đừng cộng vào incident trước rồi báo cáo như một episode duy nhất khi hai onset khác nhau. Có thể có một trend dashboard tổng hợp pattern, nhưng **dữ liệu gốc từng incident vẫn độc lập**.

### 18.4. Severity thay đổi

Lưu:

- Severity lúc declare.
- Mỗi lần nâng/hạ, timestamp và người phê duyệt.
- Evidence và lý do thay đổi.
- Severity tại closure.
- Severity/review requirement mới nếu reopen hoặc new.

Không sửa nhãn cũ để phản ánh mức cuối cùng mà mất lịch sử quyết định ban đầu.

## 19. Cập nhật postmortem và action items khi incident tái diễn

### 19.1. Khi reopen cùng incident

Postmortem chưa được phê duyệt có thể cần bổ sung timeline, scope và decision mới trước khi hoàn tất. Nếu postmortem đã được phê duyệt:

- Giữ version cũ và ghi amendment.
- Xem xét findings/actions nào bị chứng minh chưa đủ hoặc chưa hiệu quả.
- Không quy kết người viết postmortem trước; phân tích bằng chứng có ở thời điểm đó.
- Tạo follow-up/action mới hoặc mở lại action nếu acceptance không đạt.

### 19.2. Khi tạo incident mới có cùng pattern

Liên kết incident mới với:

- Postmortem cũ và finding liên quan.
- Fix ticket cũ, trạng thái triển khai và acceptance evidence.
- MIT/risk còn tồn.
- Các lần diễn tập/runbook có kết quả.

Review cần hỏi **vì sao kiểm soát được thiết kế sau lần trước không ngăn được lần mới**:

1. Fix chưa triển khai, triển khai chưa đủ scope hay đã được kiểm chứng sai?
2. Mitigation đã bị gỡ trước điều kiện hay có tác dụng phụ?
3. Test/alert không bao phủ tải, tenant, region, client hay dependency mới?
4. Owner/hạn/authority có bị mơ hồ hoặc thiếu nguồn lực?
5. Có một failure mode mới cùng biểu hiện bề ngoài nhưng khác nguyên nhân?

### 19.3. Không chỉ tạo lại cùng action

Nếu action `FIX-RETRY-01` vẫn mở, incident mới phải liên kết tới action đó, đánh giá lý do chưa xong và risk của việc chậm. Đừng tạo `FIX-RETRY-02` giống hệt rồi để cả hai cùng mở mà không ai chốt. Nếu phạm vi mới khác, tạo item riêng có relationship rõ.

## 20. Mẫu ghi nhận reopen/new trong incident log

### Mẫu sự kiện reopen

> **Incident:** INC-100. **Event:** Reopened. **At:** [timestamp có timezone]. **Authorized by:** [IC/role theo policy]. **Reason:** [bằng chứng tác động cùng episode chưa kết thúc hoặc closure gate chưa đạt]. **New evidence:** [EVD IDs, scope, source, confidence]. **Impact now:** [cohort, operation, region, data safety]. **SEV now:** [đánh giá theo policy]. **IC:** [người nhận điều phối]. **Original closure snapshot:** [ID/version, giữ nguyên]. **Communications:** [kênh cần cập nhật và owner]. **Next review:** [mốc, DRI].

### Mẫu incident mới liên quan

> **New incident:** INC-117. **Declared at:** [timestamp]. **Impact onset:** [mốc/khoảng ước tính]. **SEV:** [theo policy]. **IC:** [người được chỉ định]. **Related to:** INC-100 (`recurrence-of`/`same-pattern`/`dependency-impact` — chọn quan hệ có evidence). **Reason for separate record:** [episode mới, onset riêng, owner/impact/response riêng]. **Shared evidence/change:** [IDs]. **Independent recovery criteria:** [SLI/data/guardrails]. **Communication:** [kênh và owner].

### Mẫu amendment

> **Record:** INC-100. **Version:** v2. **Amended at:** [timestamp]. **New evidence:** [source/EVD ID]. **Fields changed:** [impact count, scope, timeline, confidence]. **Previous snapshot:** [v1]. **Reason:** [đối soát muộn/phát hiện cohort bị bỏ sót]. **Does this require active response?** [yes/no + rationale]. **Approved by:** [role]. **Communication/action:** [nếu cần].

## 21. Những lỗi thường gặp

| Sai lầm | Hậu quả | Cách làm tốt hơn |
|---|---|---|
| Reopen mọi lần alert lặp | Lịch sử episode và MTTR bị méo | Xác minh continuity, recovery window và impact |
| Tạo incident mới cho tác động chưa hề kết thúc | Chia đôi một episode, không rõ ai giữ IC | Reopen theo policy và giữ snapshot closure |
| Reopen để xử lý một fix còn mở | Incident response bị dùng như backlog | Giữ follow-up có DRI/DoD, chỉ reopen khi có trigger/impact |
| Cùng symptom thì gộp duplicate | Mất incident độc lập hoặc impact riêng | So sánh onset, scope, change và ownership |
| Cùng root cause thì bắt buộc reopen | Mất khả năng đo recurrence | Tạo incident mới nếu episode trước đã kết thúc |
| Gộp nhiều service vào một record không owner | Không rõ IC, SEV và recovery criteria từng bên | Dùng parent/child hoặc peer links có mục tiêu |
| Sửa `closed_at` cũ khi reopen | Mất lịch sử closure và thời lượng đầu tiên | Ghi `reopened_at`, giữ snapshot và event log |
| Kế thừa SEV cũ tự động | Không phản ánh impact hiện tại | Đánh giá lại theo policy và bằng chứng |
| Gọi metric xanh là recovery | Load shedding/flag OFF che lỗi người dùng | Đo logical operations, data, downstream và scope |
| Đánh dấu `caused-by` chỉ vì cùng release window | Kết luận nhân quả sai | Dùng same-change/suspected-related đến khi kiểm chứng |
| Bỏ qua incident dependency khi service đã xanh | Tác động người dùng có thể còn ở service downstream | Xác minh outcome riêng của từng service |
| Coi hậu quả lịch sử là incident đang hoạt động | Gây nhiễu response và số liệu | Amendment/follow-up khi không còn hại cần ứng cứu |
| Không tạo incident khi dữ liệu đang sai vì API 200 | Bỏ sót sự cố correctness nghiêm trọng | Dựa vào data invariants và risk triggers |
| Xóa record duplicate | Mất audit, notes và evidence duy nhất | Canonical + duplicate-of, giữ lịch sử |
| Không cập nhật Support/status page khi reopen | Người dùng tiếp tục dựa vào thông tin cũ | Communications owner và message version |
| Reopen mà không chỉ định IC hiện tại | Trách nhiệm điều phối trôi | Handoff/acting IC theo roster |
| Đóng incident mới khi dependency đóng | Không xác minh user journey đầu cuối | Recovery gate của service bị ảnh hưởng |
| Postmortem không xem fix cũ | Cùng lỗi tái diễn mà không học được gì | Liên kết action và đánh giá effectiveness |

## 22. Bài tập tình huống

**Tình huống A — Dashboard xanh do circuit breaker OPEN.** Checkout 5xx giảm gần về 0 sau khi breaker mở. Người dùng vẫn không thể dùng chức năng gợi ý và một số luồng đặt hàng bị fallback. Incident đã được đóng.

*Gợi ý:* Xác minh user journey và scope. Nếu closure gate đã coi đây là fully restored trong khi chức năng thuộc phạm vi vẫn suy giảm, xem xét reopen/đính chính theo policy. Nếu trạng thái suy giảm đã được chấp thuận và theo dõi, chưa cần reopen chỉ vì breaker vẫn OPEN.

**Tình huống B — Lỗi tái xuất hiện sau một ngày ổn định.** Checkout v1 chạy tốt qua peak, mitigation được gỡ an toàn. Một certificate rotation mới làm Inventory timeout.

*Gợi ý:* New incident với onset/SEV/IC riêng; link same-pattern hoặc caused-by khi evidence đủ. Không sửa closure timestamp của incident trước.

**Tình huống C — Session cũ tiếp tục gửi request lỗi.** Traffic mới đã về v1, nhưng một nhóm session chưa drain tiếp tục gọi v2 ngay sau closure.

*Gợi ý:* Có thể reopen cùng episode vì impact ban đầu chưa chấm dứt; giữ snapshot closure và ghi scope bị bỏ sót.

**Tình huống D — Fix ticket vẫn mở nhưng hệ thống an toàn.** Retry fix chưa rollout, rollback đang được giữ, alert/monitor và owner hoạt động, residual risk đã được chấp thuận theo authority.

*Gợi ý:* Tiếp tục follow-up; không reopen chỉ vì bản sửa dài hạn chưa xong. Theo dõi điều kiện gỡ workaround và trigger tái phát.

**Tình huống E — Payment callback phát hiện giao dịch cũ thành công.** Một callback đến sau closure xác nhận một operation pending đã được capture; không có retry mới.

*Gợi ý:* Amendment/reconciliation snapshot và xử lý thông báo/ledger nếu cần. Không nhất thiết reopen nếu không có hại đang tiếp diễn và closure gate không bị vi phạm theo policy.

**Tình huống F — Payment callback phát hiện thu trùng.** Provider xác nhận một transaction bị capture hai lần và các retry khác vẫn đang chạy.

*Gợi ý:* Containment và domain escalation ngay; xác định cùng episode hay episode mới, reopen/new theo evidence. Không chỉ tạo action item thông thường.

**Tình huống G — Hai team tạo record cùng outage.** Edge team và Checkout team cùng mở incident trong một phút, cùng onset và cùng cohort.

*Gợi ý:* Xác minh duplicate hay service-level incident riêng. Nếu cùng episode, chỉ định canonical và liên kết duplicate-of; nếu mỗi service có response/impact độc lập, giữ hai record và link.

**Tình huống H — Dependency đã đóng nhưng downstream còn lỗi.** Inventory đã phục hồi, nhưng Checkout worker giữ connection pool cũ và chưa thể xử lý request.

*Gợi ý:* Checkout incident tiếp tục cho tới khi user journey của Checkout đạt recovery gate. Dependency closed không tự đóng incident downstream; có thể giữ relation dependency-impact.

**Tình huống I — Near miss không có 5xx.** Fencing chặn được hai database writer cùng hoạt động, nhưng chỉ sau một thao tác manual ngoài runbook.

*Gợi ý:* Đánh giá trigger near miss và data integrity theo policy. Có thể cần incident/review mới dù không có user-facing error; lưu audit và phân công action an toàn.

**Tình huống J — Phát hiện cohort bị bỏ sót.** Sau closure, client telemetry cho thấy 5% tenant ở region B đã bị ảnh hưởng từ onset cũ, không phải một đợt mới.

*Gợi ý:* Amendment impact và cân nhắc reopen nếu closure gate/scope ban đầu không đạt hoặc response vẫn cần tiếp tục. Giữ mốc onset cũ, không ghi thành onset mới.

**Tình huống K — Severity mới cao hơn.** Incident ban đầu SEV thấp; hai ngày sau phát hiện dữ liệu cá nhân đã bị truy cập trái quyền trong cùng episode.

*Gợi ý:* Kích hoạt Security/Privacy/Legal process và đánh giá severity/incident record theo policy. Không để nhãn cũ giới hạn phản ứng; giữ kênh evidence có phân quyền.

**Tình huống L — Alert lặp nhưng không có impact.** Một cảnh báo CPU cao xuất hiện ba lần, mỗi lần tự hồi phục, không có SLO breach hay trigger near miss.

*Gợi ý:* Có thể theo dõi event/trend và tạo action capacity, không tự tạo incident SEV chỉ để gom alert. Nếu recurrence chạm trigger policy thì mở review/incident phù hợp.

**Tình huống M — Incident duplicate đã có quyết định riêng.** Một record được tạo bởi đội khác, có một mitigation độc lập và phát thông báo riêng, sau đó xác định cùng outage.

*Gợi ý:* Không xóa record hoặc mất quyết định đã thực hiện. Chọn canonical theo policy, link duplicate-of, chuyển evidence/action còn giá trị, thông báo và giữ audit trail.

**Tình huống N — Postmortem đã phát hành rồi có bằng chứng mới.** Bằng chứng audit chứng minh một giả thuyết nguyên nhân cũ không đúng; dịch vụ hiện không bị ảnh hưởng.

*Gợi ý:* Amendment/version mới cho postmortem, cập nhật finding và action nếu cần. Không nhất thiết reopen incident nếu không có tác động cần ứng cứu.

## 23. Checklist quyết định và cập nhật sau closure

**An toàn và impact**

- [ ] Đã kiểm tra có hại đang diễn ra, data/security issue, giao dịch unknown hoặc risk trigger chưa.
- [ ] Đã xác minh user/business outcome, mẫu số, cohort, region và các đường bị loại khỏi metric.
- [ ] Đã xem trạng thái mitigation, workaround, alert silence, queue/DLQ và điều kiện gỡ.
- [ ] Nếu có hại đang diễn ra, on-call/IC/containment đã được kích hoạt ngay, không chờ phân loại hồ sơ.

**Chọn loại hồ sơ**

- [ ] Episode cũ đã thực sự kết thúc theo recovery gate và stability window phù hợp chưa?
- [ ] Có onset mới và nhu cầu điều phối độc lập không?
- [ ] Thông tin mới chỉ là hậu quả lịch sử/amendment hay cần ứng cứu?
- [ ] Đã chọn rõ reopen, new, related, amendment, follow-up hoặc event?
- [ ] Nếu có nhiều record, đã kiểm tra duplicate/canonical hay các service incident riêng?

**Authority, SEV và lịch sử**

- [ ] Người có quyền declare/reopen/create/close được xác định theo policy.
- [ ] IC hiện tại, SEV hiện tại và service owners đã được chỉ định/acknowledge.
- [ ] Không kế thừa severity cũ tự động; mọi thay đổi có timestamp, evidence và approver.
- [ ] Giữ original `closed_at`, closure snapshot, incident ID và audit trail.
- [ ] Relationship giữa incident có ý nghĩa, không gán nhân quả khi chỉ có tương quan.

**Bằng chứng, communications và follow-up**

- [ ] Timeline và impact snapshots mới có as-of, source, timezone và confidence.
- [ ] Evidence manifest/links, quyền truy cập và dữ liệu nhạy cảm được kiểm soát.
- [ ] Status page, Support, on-call, leadership và vendor được cập nhật theo scope.
- [ ] FIX/MIT/RISK/Postmortem/action items được liên kết hai chiều và có DRI/DoD.
- [ ] Incident liên quan có recovery criteria và closure riêng; dependency closed không tự đóng downstream.
- [ ] Có monitoring/watch window, trigger và owner sau closure theo policy.
- [ ] Amendment và postmortem version được lưu nếu dữ kiện lịch sử thay đổi.

## Ghi nhớ

**Mở lại incident cũ khi episode ban đầu chưa thực sự kết thúc hoặc closure gate bị chứng minh sai; tạo incident mới khi có một episode mới cần điều phối và đo lường độc lập; liên kết các hồ sơ khi chúng có quan hệ kỹ thuật/vận hành đáng ghi nhận.** Chỉ phát hiện thêm dữ kiện lịch sử có thể cần amendment, còn một bản sửa chưa hoàn thành thường chỉ cần follow-up — miễn là không có hại đang tiếp diễn và rủi ro được kiểm soát.

Trong mọi trường hợp, **bảo vệ người dùng trước, phân loại hồ sơ sau**. Giữ mốc closure ban đầu, đánh giá lại impact/SEV theo bằng chứng, chỉ định IC và owner hiện tại, liên kết quan hệ đúng ý nghĩa, cập nhật thông báo và tiếp tục postmortem không đổ lỗi. Cách làm này giúp tổ chức vừa phản ứng nhanh khi sự cố quay lại, vừa giữ được dữ liệu vận hành trung thực để cải tiến runbook, bản sửa và diễn tập cho những lần tiếp theo.
