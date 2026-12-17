# Xác định đối tượng sử dụng và quyết định dashboard cần hỗ trợ

## Mục tiêu học tập

Một dashboard có thể rất đẹp, cập nhật mỗi phút và chứa hàng chục biểu đồ nhưng vẫn **không giúp ai ra quyết định**. Người quản lý tăng trưởng muốn biết có nên điều tra việc giảm tỷ lệ hoàn tất thanh toán trước khi chi thêm ngân sách; trưởng nhóm vận hành muốn biết đội cần xử lý vấn đề hủy đặt thuê hay backlog hỗ trợ nào trước; lãnh đạo muốn quyết định nên tăng tốc mở rộng hay ổn định chất lượng dịch vụ. Nếu cả ba người nhận cùng một màn hình với cùng một bộ số liệu, rất có thể dashboard không đáp ứng tốt bất kỳ ai.

Bài học thuộc chương **Dashboard phân tích** của **DATA_ANALYTICS**: chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc, dự báo và đưa ra khuyến nghị có căn cứ. Chủ đề trọng tâm là **xác định chính xác người dùng dashboard và những quyết định dashboard phải giúp họ đưa ra**. Bài không chỉ dạy chọn biểu đồ hoặc trang trí báo cáo: nó dạy cách viết *decision contract*, xác lập nguồn số liệu và kiểm tra xem dashboard có thực sự tạo hành động tốt hơn hay không.

Sau bài này, người học có thể:

1. Phân biệt **người xem, người ra quyết định, người thực thi, người chịu trách nhiệm KPI và người sở hữu dữ liệu**.
2. Phỏng vấn stakeholder để xác định **quyết định, tần suất, quyền hạn, rủi ro, hạn chót, hành động khả dụng** trước khi đề xuất chỉ số hoặc biểu đồ.
3. Chuyển yêu cầu mơ hồ “làm dashboard tăng trưởng” thành câu hỏi có thể kiểm định và một **decision card** có ngưỡng, mẫu số, segment, độ trễ, owner, hành động và quy tắc escalation.
4. Chọn **leading indicators, outcome metrics và guardrails** theo nhu cầu của từng nhóm sử dụng.
5. Tự tính một tình huống giả định **4 tuần × 2 kênh = 8 hàng** với sessions, checkout starts, confirmed bookings, cancellations và support SLA.
6. Phân tích đúng các tỷ lệ: **booking/checkout start, booking/session, cancellation/confirmed và overdue/support ticket**; không lấy trung bình tỷ lệ của các nhóm thay cho weighted aggregation.
7. Phân biệt dữ liệu **theo thời điểm phát sinh** và **nhãn hoàn thiện sau kỳ**, cách dùng snapshot/as-of và tuần còn thiếu dữ liệu.
8. Phác thảo dashboard ba cấp **Executive, Growth và Operations** mà không ép mọi người dùng xem cùng trang.
9. Dùng SQL PostgreSQL, Python/pandas và R base tái tạo các số đo, alert flags và biểu mẫu kiểm toán; không cần dữ liệu doanh nghiệp thật.
10. Đánh giá dashboard bằng **chất lượng, thời gian và tính nhất quán của quyết định**, không chỉ số lượt xem hay số biểu đồ.

**Toàn bộ ca, các tuần, chỉ tiêu, ngưỡng và con số dưới đây đều là dữ liệu giả định phục vụ học tập.** Chúng không đại diện cho tình hình thực tế của doanh nghiệp nào. Không có `PRACTICE_CONTEXT` bổ sung; mọi chính sách hành động được nêu là **minh họa**, cần chủ sở hữu nghiệp vụ phê duyệt trước khi sử dụng thật.

## 1. Dashboard là công cụ quyết định, không phải kho biểu đồ

### 1.1. Định nghĩa định hướng hành động

Một dashboard phân tích phục vụ công việc là **giao diện hiển thị một tập dữ liệu và chỉ số được định nghĩa nhất quán, có ngữ cảnh và độ tươi phù hợp, để một đối tượng cụ thể nhận ra tình huống, chọn hành động hoặc quyết định chưa hành động, rồi theo dõi kết quả**.

Chuỗi giá trị:

```mermaid
flowchart LR
    A["Business question"] --> B["Decision owner + quyền quyết"]
    B --> C["Decision trigger + deadline"]
    C --> D["Trusted metric + segments + context"]
    D --> E["Dashboard interpretation"]
    E --> F{"Decision / escalation?"}
    F --> G["Action + owner + timestamp"]
    G --> H["Outcome + learning loop"]
```

**Nếu không xác định được `F` và `G`, một biểu đồ dù đúng cũng có thể chỉ là nội dung để xem.** Quyết định “không thay đổi gì vì dữ liệu chưa đủ trưởng thành” vẫn có thể là một quyết định tốt nếu được lý giải và ghi rõ điều kiện xem lại.

### 1.2. Câu hỏi khởi đầu không phải “Anh muốn biểu đồ gì?”

Thay vì:

> “Anh muốn dashboard có cột, đường hay bản đồ?”

hãy bắt đầu:

> “Trong tháng tới, có quyết định nào anh cần đưa ra lặp lại mà hiện tại phải chờ dữ liệu, tranh luận số liệu hoặc hỏi analyst? Khi thấy chỉ số vượt ngưỡng, anh có quyền làm gì và phải quyết trước khi nào?”

Những câu hỏi tiếp theo cần xác định: **ai ra quyết định, ai thực hiện, lựa chọn nào hợp lệ, tổn thất nếu quyết sai, điều kiện cần thêm phân tích, độ trễ chấp nhận được**. Chọn biểu đồ là một bước **sau** đó.

### 1.3. Dashboard khác báo cáo, cảnh báo và điều tra ad hoc

| Hình thức | Phù hợp khi | Không nên dùng để |
|---|---|---|
| **Dashboard** | Theo dõi và quyết định lặp lại, có dữ liệu/owner ổn định | Nhồi mọi câu hỏi chưa được chuẩn hóa |
| **Báo cáo định kỳ** | Kết luận có giải thích, khuyến nghị và phân phối theo lịch | Giả lập giám sát thời gian thực |
| **Alert/notification** | Một ngưỡng hoặc ngoại lệ cần người nhận hành động | Gửi toàn bộ số liệu không có trigger |
| **Phân tích ad hoc** | Điều tra nguyên nhân mới, câu hỏi mở, so giả thuyết | Hứa có thể giải mọi vấn đề bằng một filter |
| **Decision log** | Ghi ai quyết gì, bằng chứng, thời điểm và kết quả | Thay thế số liệu gốc |

Dashboard có thể **dẫn người dùng sang báo cáo hoặc trang điều tra**, nhưng không nhất thiết chứa mọi phép thống kê ở màn hình đầu. Đội ngũ chỉ nên tự động gửi alert khi đã có người nhận, quy tắc kiểm soát false alerts và đường đi xử lý.

### 1.4. Dấu hiệu của dashboard không có nhiệm vụ rõ

- Có hàng chục KPI nhưng không thể chỉ ra **ai ra quyết định dựa vào từng chỉ số**.
- Cùng thuật ngữ “conversion” xuất hiện ở ba trang với ba mẫu số khác nhau.
- Người dùng thường hỏi analyst: “Con số đó nghĩa là gì?” hoặc “Tôi phải làm gì?”
- Chỉ số giảm nhưng không có **threshold, owner, action hoặc escalation path**.
- Trang rất nhiều lượt xem vì tổ chức bắt mọi người mở, nhưng các quyết định vẫn nằm trong file khác.
- Một dashboard ưu tiên thời gian thực dù mọi nhãn hữu ích chỉ hoàn thiện sau bảy ngày.
- Người dùng phải tự ghép nhiều trang, đổi mốc thời gian và tính tay để trả lời một câu hỏi thường xuyên.

**Không giải quyết các dấu hiệu này bằng cách thêm biểu đồ**. Trước tiên phải tái xác định decision workflow.

## 2. Phân loại đối tượng sử dụng và quyền quyết định

### 2.1. Người xem không đồng nghĩa người ra quyết định

Cùng một chỉ số có thể được nhiều vai trò quan sát:

- **Decision owner (D):** người có thẩm quyền chọn một trong các hành động.
- **Action owner (A):** người thực hiện hành động đã được chọn.
- **Metric owner (M):** người thống nhất định nghĩa metric và giải quyết sai khác.
- **Data steward/engineering (S):** người đảm bảo nguồn, freshness, pipeline và chất lượng.
- **Consulted (C):** người cung cấp ngữ cảnh, ước lượng rủi ro.
- **Informed (I):** người cần biết quyết định nhưng không trực tiếp quyết.

Đây là một mô hình phân vai **minh họa**, không phải RACI chuẩn chính thức của bất kỳ tổ chức nào. Một người có thể kiêm hai vai trò trong nhóm nhỏ; nhiệm vụ vẫn cần **một người chịu trách nhiệm cuối** cho mỗi quyết định.

### 2.2. Ba nhóm người dùng tiêu biểu

| Nhóm | Câu hỏi thường trực | Cadence | Quyền và hành động thường có |
|---|---|---|---|
| **Executive / trưởng bộ phận** | Chất lượng tăng trưởng có tốt không? Có nên ưu tiên ổn định vận hành thay vì mở rộng? | Tuần/tháng | Phân bổ ưu tiên, yêu cầu điều tra, quyết định về nguồn lực sau khi có bằng chứng |
| **Growth / Product Manager** | Bước nào của funnel giảm? Kênh nào cần kiểm tra trải nghiệm? | Ngày/tuần | Lập giả thuyết, đề xuất A/B test, yêu cầu QA payment flow, thay đổi kế hoạch có phê duyệt |
| **Operations / Support Lead** | Cancellation, ticket SLA và backlog nào cần xử lý trước? | Theo ca/ngày/tuần | Phân tuyến công việc, tăng giám sát, escalation, yêu cầu hỗ trợ khi vượt năng lực |

Một **analyst** có thể là người xây metric, hướng dẫn diễn giải và kiểm tra chất lượng, nhưng không tự được coi là người có quyền **dừng chiến dịch, khóa tài khoản hoặc điều chuyển nguồn lực**. Ranh giới hành động cần ghi trong decision contract.

### 2.3. Persona phải là hành vi công việc, không chỉ chức danh

Không nên viết persona quá chung:

> “Nguyễn, 35 tuổi, thích biểu đồ màu xanh.”

Thông tin hữu ích hơn:

> “Người điều phối hỗ trợ xem dashboard vào 8 giờ mỗi ngày, có 15 phút trước giao ca. Khi tỷ lệ ticket quá SLA tăng và queue vượt năng lực, người đó có thể điều chỉnh phân công trong ca, nhưng mọi bổ sung biên chế hoặc thay đổi chính sách phải được trưởng bộ phận phê duyệt.”

Các yếu tố quan trọng:

- **Context of use:** điện thoại khi giao ca hay laptop khi họp tuần?
- **Attention budget:** 30 giây, 5 phút hay 30 phút?
- **Quyền hạn:** được tự xử lý, chỉ đề xuất hay chỉ quan sát?
- **Tần suất:** mỗi ca, hằng ngày, mỗi tuần, theo chiến dịch?
- **Độ tin cậy yêu cầu:** số liệu có thể chênh nhẹ tạm thời hay cần snapshot đã khóa?
- **Giá trị của thông tin:** xem sớm có giúp thay đổi hành động không?
- **Trình độ dữ liệu:** cần định nghĩa dễ hiểu hay hỗ trợ drill-down chi tiết?

**Không thu thập đặc điểm cá nhân không cần thiết** để làm persona; tập trung vào nhu cầu, năng lực và ràng buộc công việc.

### 2.4. Ma trận stakeholder theo “decision rights”

| Tình huống giả định | Decision owner | Người thực thi | Người hỗ trợ dữ liệu | Người được thông báo |
|---|---|---|---|---|
| Điều tra giảm checkout completion trên web | Growth/Product Lead | QA/Engineering và Analyst | Analytics, Payments owner | Operations |
| Phân công xử lý ticket quá hạn | Operations Lead | Support supervisors | Analytics/Data steward | Customer experience lead |
| Thảo luận tăng hay giữ ngân sách tăng trưởng | Business/Executive Lead | Growth + Finance theo phê duyệt | Analytics, Finance data owner | Operations |
| Chốt định nghĩa “booking đã xác nhận” | Metric/business owner được chỉ định | Data engineering | Product/Ops/Finance | Người dùng dashboard |
| Thay quy tắc cảnh báo hủy booking | Operations/Policy owner | Analyst + Engineering | Risk/Compliance khi cần | Growth, Support |

**Bảng trên chỉ là ví dụ cách phân vai**, không xác nhận cơ cấu hoặc phân quyền ở một doanh nghiệp thật.

### 2.5. Một dashboard nhiều người dùng: chung nguồn, khác lớp thông tin

Trường hợp tốt không nhất thiết là **ba hệ thống dữ liệu khác nhau**. Có thể dùng một **semantic/metric layer** thống nhất với ba trang được thiết kế theo nhu cầu:

```mermaid
flowchart TD
    A["Canonical events + orders + support snapshots"] --> B["Quality rules + semantic metric layer"]
    B --> C["Executive: kết quả + guardrails + quyết định"]
    B --> D["Growth: funnel + channel + experiment path"]
    B --> E["Operations: SLA + cancellation + work queue"]
    C --> F["Decision log + owners + follow-up"]
    D --> F
    E --> F
```

**Chung metric definition nhưng khác câu hỏi và quyền truy cập.** Executive thường không cần danh sách ticket có thông tin cá nhân; Ops có thể cần truy cập case-level qua hệ thống được phân quyền, không xuất PII vào dashboard toàn công ty.

## 3. Phỏng vấn stakeholder và viết decision contract

### 3.1. Bảy nhóm câu hỏi cần có trong cuộc phỏng vấn

**(1) Decision:** “Quyết định cụ thể nào sẽ khác đi nếu anh/chị có thông tin từ dashboard?”

**(2) Choices:** “Các phương án hợp lệ là giữ nguyên, điều tra, hoãn, chuyển nguồn lực, thí nghiệm hay escalte? Ai phê duyệt?”

**(3) Trigger:** “Điều kiện nào làm anh/chị cân nhắc đổi phương án? Có baseline, ngưỡng nghiệp vụ hoặc khoảng sai số nào?”

**(4) Timing:** “Cần thông tin lúc nào? Nhãn cần hoàn thiện mấy ngày? Nếu dữ liệu muộn 24 giờ, quyết định có bị ảnh hưởng không?”

**(5) Context:** “Cần phân rã theo kênh, phiên bản, khu vực, loại khách hay cohort nào? Có cần hiểu mẫu số và source coverage không?”

**(6) Risk:** “Nếu quyết định sai, điều gì tệ nhất? Chỉ số chất lượng nào phải giữ ổn định?”

**(7) Workflow:** “Sau khi thấy alert, ai nhận task, ghi nhận quyết định, xử lý và xác minh hiệu quả?”

**Cần ghi câu trả lời theo hành vi thực tế**, không chỉ trả lời “chúng tôi muốn xem tất cả”. Nếu stakeholder chưa có quyết định lặp lại, cân nhắc báo cáo ad hoc trước dashboard.

### 3.2. Mẫu decision card

| Trường | Nội dung cần xác định |
|---|---|
| **Decision ID / name** | Tên quyết định, không chỉ tên biểu đồ |
| **Audience / owner** | Vai trò xem, người chịu trách nhiệm và quyền quyết |
| **Cadence / deadline** | Ngày/giờ ra quyết định, múi giờ |
| **Situation / alternatives** | Khi nào cần xem, có những lựa chọn nào |
| **Primary metric** | Công thức, entity grain, mẫu số, nguồn và phiên bản |
| **Supporting diagnostic** | Phân rã bắt buộc giúp giải thích |
| **Guardrails** | Chỉ số không được xấu đi, ngưỡng dừng/escalation |
| **Threshold + evidence** | Tiêu chí kích hoạt và ai chấp thuận |
| **Freshness + maturity** | Độ trễ dữ liệu/nhãn và cảnh báo provisional |
| **Available action** | Hành động được phép; owner thực thi |
| **Review / success** | Khi nào kiểm kết quả và thế nào là quyết định có ích |
| **Access / privacy** | Ai được xem số tổng hợp, ai được xem từng case |

Một decision card tốt đủ rõ để **người khác thay người thiết kế dashboard vẫn biết điều gì phải xảy ra sau khi thấy số liệu**.

### 3.3. Bài kiểm tra “nếu… thì…”

Đối với mỗi KPI trên màn hình, hãy thử hoàn thành:

> “**Nếu** [chỉ số theo đúng mẫu số và khoảng thời gian] [vượt điều kiện đã duyệt] **và** [dữ liệu đạt quality gate], **thì** [vai trò] sẽ [hành động hợp lệ] **trước** [deadline], **sau đó** kiểm [outcome/guardrail] vào [thời điểm].”

Ví dụ minh họa:

> “Nếu completion rate web tuần đã khóa dưới 45% với ít nhất 100 checkout starts, Growth Lead tạo ticket QA kiểm payment flow trong một ngày làm việc; không tự kết luận nguyên nhân hoặc tự dừng toàn bộ chiến dịch.”

**Threshold 45% và 100 starts là ví dụ policy để luyện tập**, không phải ngưỡng ngành hoặc ngưỡng được phê duyệt thực tế. Nếu chưa biết ngưỡng nghiệp vụ, hiển thị baseline kèm cảnh báo “need threshold approval”, không dựng alert sai quyền.

### 3.4. Tách “what happened?” và “what should we do?”

Đặt hai lớp:

1. **Evidence:** số quan sát, đường xu hướng, phân rã, so sánh baseline, định nghĩa và chất lượng dữ liệu.
2. **Decision support:** giả thuyết, ràng buộc, ngưỡng, đề xuất **kiểm tra hoặc hành động có điều kiện**, trade-offs, owner, thời gian xem lại.

Ví dụ “web completion rate giảm” là **mô tả**. “Kiểm version payment gateway, source event coverage và phương thức thanh toán, rồi quyết định rollout” là **kế hoạch xác minh**, không phải kết luận causal từ biểu đồ.

### 3.5. Những yêu cầu stakeholder mâu thuẫn

Một người muốn số realtime, người khác muốn số đúng 100% sau 7 ngày; một người muốn mọi customer-level details, người khác yêu cầu dữ liệu chỉ được tổng hợp. **Không chọn ngầm một yêu cầu rồi gọi là hoàn thành tất cả.** Giải quyết bằng:

- Hai trạng thái rõ: **provisional** và **mature/final**.
- Drill-down được phân quyền thay vì công khai PII.
- Một định nghĩa metric có các **as-of snapshots** khác nhau, ghi thời điểm.
- Quy tắc so sánh theo cùng độ trưởng thành dữ liệu.
- Chỉ định metric owner có quyền xử lý tranh chấp.

## 4. Bộ dữ liệu giả định để thiết kế dashboard cho từng người dùng

### 4.1. Bối cảnh và cách đọc dữ liệu

Một nền tảng đặt thuê **giả định** có hai kênh `app` và `web`, theo dõi bốn tuần:

- **W1:** bắt đầu ngày 07/09/2026.
- **W2:** bắt đầu ngày 14/09/2026.
- **W3:** bắt đầu ngày 21/09/2026.
- **W4:** bắt đầu ngày 28/09/2026.

Mỗi tuần là **thứ Hai 00:00 đến thứ Hai kế tiếp 00:00** tại `Asia/Ho_Chi_Minh`. Snapshot báo cáo được khóa tại **12/10/2026 00:00+07**, đủ thời gian cho nhãn hủy trong **7 ngày sau khi xác nhận** của các booking được tạo đến hết W4 (kết thúc 04/10/2026). Tất cả số đo trong toy giả định đã được hoàn thiện theo định nghĩa và cùng snapshot; production có thể khác.

**Đơn vị từng cột:**

- `sessions`: số phiên đủ điều kiện theo kênh/tuần; một người có thể có nhiều phiên.
- `checkout_starts`: số phiên bắt đầu checkout, giả định **tối đa một checkout start/phiên** trong toy.
- `confirmed_bookings`: số phiên tạo đúng một booking được xác nhận, giả định là tập con của checkout starts và quy về tuần phiên/checkout tương ứng.
- `cancelled_7d`: số booking thuộc `confirmed_bookings` bị hủy trong **7 ngày** sau xác nhận, đo khi nhãn đã mature.
- `support_tickets`: phiếu hỗ trợ mới đủ điều kiện của kênh/tuần, một hàng một ticket.
- `late_tickets_24h`: số phiếu trong `support_tickets` **không có phản hồi đầu tiên hợp lệ trong 24 giờ kể từ khi tạo**, được đánh giá sau khi đủ tuổi.

**Không xem `support_tickets` là tập con của `sessions` hoặc `confirmed_bookings`**; chúng có grain khác và có thể do khách chưa đặt thuê gửi. Không lấy `late_tickets_24h/confirmed_bookings` để gọi là tỷ lệ trễ phản hồi.

### 4.2. Tám hàng dữ liệu gốc

| Tuần | Kênh | Sessions | Checkout starts | Confirmed bookings | Cancelled ≤7d | Support tickets | Late >24h |
|---|---|---:|---:|---:|---:|---:|---:|
| **W1** | app | **1.000** | **200** | **100** | **10** | **40** | **4** |
| **W1** | web | **800** | **120** | **60** | **6** | **30** | **3** |
| **W2** | app | **1.100** | **220** | **110** | **11** | **45** | **5** |
| **W2** | web | **900** | **135** | **63** | **9** | **35** | **4** |
| **W3** | app | **1.200** | **240** | **108** | **18** | **50** | **12** |
| **W3** | web | **1.000** | **150** | **70** | **14** | **40** | **8** |
| **W4** | app | **1.400** | **280** | **126** | **28** | **65** | **20** |
| **W4** | web | **1.200** | **180** | **66** | **18** | **55** | **16** |

Tám hàng tạo thành bộ dữ liệu **đủ để tính mọi KPI dưới đây**. Các số bằng chứng của bài được suy từ bảng này; không dùng số liệu thực hoặc giả định giao dịch bên ngoài.

### 4.3. Các bất biến kiểm tra dữ liệu

Với mỗi hàng:

\[
0\le\text{confirmed}
\le\text{checkout starts}
\le\text{sessions},
\]

\[
0\le\text{cancelled within 7d}
\le\text{confirmed},
\]

\[
0\le\text{late 24h tickets}
\le\text{support tickets}.
\]

Đây là các ràng buộc hợp lệ **trong mô hình toy với tối đa một booking/phiên**. Trong dữ liệu thật, một phiên có thể nhiều checkout attempts/bookings; **đừng áp nguyên ràng buộc này nếu grain khác**. Đặc biệt, “booking conversion” của người dùng duy nhất khác “booking/session”.

### 4.4. Tạo bảng tổng hợp theo tuần

Cộng hai kênh trong cùng tuần, chỉ sau đó mới tính tỷ lệ:

| Tuần | Sessions | Starts | Confirmed | Cancelled 7d | Retained after 7d | Support | Late 24h |
|---|---:|---:|---:|---:|---:|---:|---:|
| **W1** | **1.800** | **320** | **160** | **16** | **144** | **70** | **7** |
| **W2** | **2.000** | **355** | **173** | **20** | **153** | **80** | **9** |
| **W3** | **2.200** | **390** | **178** | **32** | **146** | **90** | **20** |
| **W4** | **2.600** | **460** | **192** | **46** | **146** | **120** | **36** |
| **Tổng** | **8.600** | **1.525** | **703** | **114** | **589** | **360** | **72** |

`\text{Retained after 7d}=\text{confirmed}-\text{cancelled 7d}`. Trong toy giả định **không có các trạng thái khác như refund/chargeback**, nên retained sau bảy ngày là một proxy trạng thái booking, **không phải doanh thu thuần, lợi nhuận hay LTV**.

Kiểm tổng:

\[
1.800+2.000+2.200+2.600=\boxed{8.600}
\]

\[
160+173+178+192=\boxed{703}
\]

\[
16+20+32+46=\boxed{114},\quad
703-114=\boxed{589}.
\]

### 4.5. Metric contract từ cùng dữ liệu

| Metric | Công thức trong toy | Đơn vị và ý nghĩa |
|---|---|---|
| **Checkout start rate** | `starts/sessions` | % phiên bắt đầu checkout |
| **Checkout completion rate** | `confirmed/starts` | % phiên đã bắt đầu checkout có booking xác nhận |
| **Confirmed booking/session** | `confirmed/sessions` | Booking xác nhận trên phiên đủ điều kiện, trong toy tối đa một/phiên |
| **7-day cancellation rate** | `cancelled_7d/confirmed` | % booking xác nhận bị hủy trong 7 ngày |
| **Retained booking/session** | `(confirmed-cancelled_7d)/sessions` | Booking không bị hủy 7 ngày trên phiên |
| **First-response overdue rate** | `late_tickets_24h/support_tickets` | % phiếu không phản hồi hợp lệ trước 24h |
| **Alert volume** | `COUNT(group-week vượt policy threshold)` | Số ngoại lệ cần triage, không phải số sự cố đã xác nhận |

Tất cả các chỉ số chia tỷ lệ phải dùng **đúng cohort/numerator-denominator contract**. Khi `denominator=0`, tỷ lệ **không xác định**, không điền 0% để dashboard trông đủ ô.

### 4.6. Tính W1 và W4 theo đúng mẫu số

**W1:**

\[
\operatorname{CheckoutCompletion}_{W1}
=160/320=\boxed{50\%}.
\]

\[
\operatorname{Cancelled7d}_{W1}
=16/160=\boxed{10\%}.
\]

\[
\operatorname{Overdue24h}_{W1}
=7/70=\boxed{10\%}.
\]

\[
\operatorname{ConfirmedPerSession}_{W1}
=160/1.800\approx\boxed{8{,}89\%}.
\]

**W4:**

\[
\operatorname{CheckoutCompletion}_{W4}
=192/460\approx\boxed{41{,}74\%}.
\]

\[
\operatorname{Cancelled7d}_{W4}
=46/192\approx\boxed{23{,}96\%}.
\]

\[
\operatorname{Overdue24h}_{W4}
=36/120=\boxed{30\%}.
\]

\[
\operatorname{ConfirmedPerSession}_{W4}
=192/2.600\approx\boxed{7{,}38\%}.
\]

**Từ W1 đến W4:** completion giảm khoảng **8,26 điểm phần trăm (pp)**, cancellation tăng **13,96 pp** và overdue tăng **20 pp**. Đây là chênh **tỷ lệ quan sát**, không phải kết luận release gây ra thay đổi.

### 4.7. Bức tranh dễ bị hiểu nhầm

Các con số W1→W4:

- Sessions tăng `(2.600-1.800)/1.800≈\boxed{44{,}44\%}`.
- Confirmed bookings tăng `(192-160)/160=\boxed{20\%}`.
- **Retained after 7d** chỉ tăng `(146-144)/144≈\boxed{1{,}39\%}`.
- Hủy 7 ngày tăng `16→46`, nhiều hơn gần ba lần về count, nhưng cần so thêm cancellation **rate**.
- Late tickets tăng `7→36`, còn support tickets tăng `70→120`.

Nếu Executive chỉ xem sessions và gross confirmed bookings, có thể cho rằng tăng trưởng đang tốt. Nếu xem thêm **retained outcomes, cancellation và overdue guardrails**, câu hỏi quyết định chuyển thành: **“Có nên ổn định chất lượng funnel/vận hành trước khi mở rộng thêm?”**

**Không kết luận thật rằng cần cắt ngân sách**, bởi toy không có marketing spend, CAC, margin, cohort hoặc cost of delay. Dashboard phải nêu dữ liệu còn thiếu trước khi hỗ trợ quyết định tài chính.

## 5. Decision card cho Growth: phát hiện chỗ đứt trong funnel

### 5.1. Quyết định, không chỉ metric

**Người xem chính:** Growth/Product Lead; analyst và QA là cộng tác viên.

**Quyết định phải hỗ trợ:** Có cần ưu tiên một đợt **điều tra checkout flow theo kênh và phiên bản** trước khi đề xuất mở rộng hoạt động thu hút thêm phiên không?

**Các lựa chọn hợp lệ trong toy:**

1. Giữ monitoring vì chỉ số vẫn nằm trong dải bình thường và data quality đạt.
2. Mở ticket điều tra, so payment error logs, source events và trải nghiệm checkout.
3. Đề xuất thí nghiệm/sửa lỗi khi có bằng chứng, có owner phê duyệt.
4. Escalate nếu ảnh hưởng rộng hoặc các guardrails xác nhận sự cố nghiêm trọng.

**Không được suy trực tiếp “giảm completion → dừng campaign”**. Dashboard chưa có ngân sách marketing, chất lượng traffic, doanh thu, phân bổ ngẫu nhiên hoặc mối quan hệ nhân quả.

### 5.2. Lớp chỉ số mà Growth cần

<text weight="medium">Metric chính</text>: **Checkout completion rate = confirmed/checkout starts** (theo kênh-tuần, nhãn xác nhận theo cùng cohort).

**Metrics ngữ cảnh:** sessions, checkout starts, confirmed bookings, checkout start rate, confirmed/session, payment method, app/web version, event coverage; các dimensions sau chỉ sử dụng khi có dữ liệu và quyền truy cập thật. **Guardrails:** cancellation trong 7 ngày, customer support overdue, duplicate/missing events.

**Tại sao không chỉ xem checkout starts?** W4 starts=460 cao hơn W1=320, nhưng completion giảm từ 50% xuống khoảng 41,74%. Một biểu đồ chỉ vẽ starts có thể tạo cảm giác thành công dù hiệu suất phần cuối funnel xấu đi.

### 5.3. So theo kênh để tìm vị trí điều tra

| Tuần | App completion | Web completion | Tổng có trọng số |
|---|---:|---:|---:|
| **W1** | 100/200 = **50%** | 60/120 = **50%** | **50%** |
| **W2** | 110/220 = **50%** | 63/135 ≈ **46,67%** | 173/355 ≈ **48,73%** |
| **W3** | 108/240 = **45%** | 70/150 ≈ **46,67%** | 178/390 ≈ **45,64%** |
| **W4** | 126/280 = **45%** | 66/180 ≈ **36,67%** | 192/460 ≈ **41,74%** |

So W1→W4:

- **App**: từ **50% xuống 45%** (**−5 pp**).
- **Web**: từ **50% xuống ~36,67%** (**−13,33 pp**).
- Khoảng cách app − web W4 là **8,33 pp**.

Kết luận mô tả hợp lý: **web checkout completion tuần W4 giảm mạnh hơn app** trên bộ toy. Hướng điều tra ưu tiên có thể là web payment flow; chưa chứng minh nguồn gốc của biến động.

### 5.4. Decision rule minh họa

Giả sử owner phê duyệt **quy tắc học tập**:

> Flag kênh-tuần khi checkout completion **dưới 45%** (dấu `<` nghiêm ngặt), **checkout starts ≥100**, tuần dữ liệu đã trưởng thành và nguồn sự kiện đạt quality gate.

Áp vào bảng:

- W3 app = **45%**, **không flag** vì điều kiện là **dưới** 45%.
- W4 app = **45%**, **không flag**.
- W4 web = **66/180≈36,67%**, **flag**.
- Các ô khác đều không dưới 45%.

Vậy có **một flag Growth (W4/web)**. Đây không phải ngưỡng ngành; nó nhằm dạy cách **đặt rõ điều kiện và hướng hành động**. Với tổ chức thật, ngưỡng cần được xác nhận bằng baseline mùa vụ, độ bất định, chi phí sai báo và năng lực điều tra.

### 5.5. Card hành động Growth hoàn chỉnh

| Trường | Cấu hình minh họa |
|---|---|
| Decision ID | `G-01-checkout-diagnostics` |
| Owner | Growth/Product Lead |
| Nhịp xem | Tuần đã khóa; xem vào ngày nhận snapshot |
| Signal | Completion W4/web = **36,67%**, starts **180** |
| Rule | `completion<0.45` và `starts≥100` và `quality_status=PASS` |
| Comparison | W1/web **50%**; W4/app **45%** |
| Guardrail | Cancellation 7 ngày, payment logging coverage |
| Action | Tạo investigation ticket; phân tích các bước/payment methods/version |
| Deadline | Trong một ngày làm việc sau khi nhận số liệu |
| Escalation | Khi tìm thấy sự cố xác nhận hoặc dữ liệu không đáng tin |
| Không được suy | Không tuyên bố nguyên nhân/cắt ngân sách tự động |
| Review outcome | Lặp theo snapshot tuần tiếp và đối chiếu lỗi/QA evidence |

### 5.6. Mockup từ góc nhìn người cần quyết

```text
GROWTH / WEEKLY DECISION VIEW

[W4 web: completion 36.67%]  [Flag: investigate]
[66 confirmed / 180 checkout starts]
[Comparison: web W1 50.00%; app W4 45.00%]
[Guardrail: cancellations and event coverage]

Checkout completion trends by channel
W1    app 50.00%    web 50.00%
W2    app 50.00%    web 46.67%
W3    app 45.00%    web 46.67%
W4    app 45.00%    web 36.67%

Decision: [Create investigation] [Record no-action reason]
Owner: Growth/Product Lead
Data as-of: 2026-10-12 00:00+07 [FINAL]
```

**Các ô trên chỉ là wireframe bằng văn bản**, không phải giao diện sản phẩm đã tồn tại. Quan trọng là **flag có mẫu số, so sánh, thời gian và lối đi hành động**, chứ không phải màu đỏ/đường biểu diễn.

### 5.7. Các câu hỏi drill-down thích hợp

Khi flag W4/web xuất hiện, dashboard nên cho người dùng kiểm:

- Completion của các tuần trước và các phiên bản web.
- Mẫu số checkout starts có tăng do tracking thay đổi?
- Error codes và coverage của payment_attempt/payment_success logs.
- Phương thức thanh toán, loại thiết bị, vùng, loại đặt thuê — nếu có đủ sample và quyền.
- Số lượng confirmed booking thực để tránh tỷ lệ chênh do mẫu nhỏ.
- Maturity và timezone của cohort.

**Drill-down không được biến thành “đào cho tới khi thấy p-value nhỏ”**. Các kết quả khám phá cần được xác minh ngoài mẫu hoặc bằng điều tra kỹ thuật/causal design khi đánh giá nguyên nhân.

## 6. Decision card cho Operations: quản lý chất lượng và năng lực xử lý

### 6.1. Quyết định của Ops khác Growth

**Người xem chính:** Operations/Support Lead.

**Quyết định cần hỗ trợ:** Trong kỳ/ca tiếp theo, có cần **ưu tiên điều tra cancellation**, tăng giám sát backlog và phân công xử lý các phiếu đã chậm phản hồi không?

Ops thường không cần xem sessions ở màn hình đầu. Họ cần **số lượng case thực, tỷ lệ vi phạm, mức độ nghiêm trọng, độ tuổi backlog, trạng thái queue và người/nhóm xử lý**. Trong toy chỉ có thống kê tuần; **chưa có thời gian xử lý trung bình hay danh sách case**, nên dashboard minh họa chỉ hỗ trợ **triage và escalation**, không tự tạo lịch phân ca tối ưu.

### 6.2. Hai nhóm rủi ro Ops

**Cancellation 7 ngày:**

\[
\operatorname{Cancel7dRate}
=\frac{\text{cancelled within 7d}}
{\text{confirmed bookings}}.
\]

**First-response overdue 24 giờ:**

\[
\operatorname{Overdue24hRate}
=\frac{\text{support tickets vượt 24h}}
{\text{support tickets eligible}}.
\]

Hai tỷ lệ có **khác mẫu số, grain và thời gian trưởng thành**, không cộng hoặc lấy trung bình chúng để tạo “operations failure rate” không có ý nghĩa.

### 6.3. So cancellation theo kênh

| Tuần | App cancellation 7d | Web cancellation 7d | Tổng |
|---|---:|---:|---:|
| W1 | 10/100 = **10%** | 6/60 = **10%** | **10%** |
| W2 | 11/110 = **10%** | 9/63 ≈ **14,29%** | 20/173 ≈ **11,56%** |
| W3 | 18/108 ≈ **16,67%** | 14/70 = **20%** | 32/178 ≈ **17,98%** |
| **W4** | 28/126 ≈ **22,22%** | 18/66 ≈ **27,27%** | 46/192 ≈ **23,96%** |

Điểm khác Growth: ngay cả khi gross bookings tăng, **cancellation rate** tăng tạo thêm công việc hoàn/điều chỉnh booking và ảnh hưởng trải nghiệm. Vẫn cần phân biệt **hủy chủ động hợp lệ** và **hủy do lỗi/supply**, không quy mọi cancellation là lỗi kỹ thuật.

### 6.4. So overdue ticket theo kênh

| Tuần | App overdue 24h | Web overdue 24h | Tổng |
|---|---:|---:|---:|
| W1 | 4/40 = **10%** | 3/30 = **10%** | **10%** |
| W2 | 5/45 ≈ **11,11%** | 4/35 ≈ **11,43%** | 9/80 = **11,25%** |
| W3 | 12/50 = **24%** | 8/40 = **20%** | 20/90 ≈ **22,22%** |
| **W4** | 20/65 ≈ **30,77%** | 16/55 ≈ **29,09%** | 36/120 = **30%** |

Ở W4, **36 ticket** trễ phản hồi đầu tiên, không có nghĩa có đúng 36 ticket **đang nằm trong backlog hiện tại** tại snapshot: một số có thể được trả lời muộn rồi đóng. Đây là khác biệt quan trọng giữa **SLA breach trong cohort** và **open overdue backlog**.

### 6.5. Hai rule Ops minh họa, có điều kiện đủ dữ liệu

**Rule O-01 (hủy):** Flag nếu cancellation rate **trên 20%** và **confirmed bookings ≥50** ở cùng kênh-tuần, nhãn 7 ngày đã mature.

**Rule O-02 (SLA):** Flag nếu overdue rate **trên 25%**, **support tickets ≥30**, nhãn 24 giờ mature.

Trên bộ toy:

- **W4/app**: cancel **22,22%** → O-01; overdue **30,77%** → O-02.
- **W4/web**: cancel **27,27%** → O-01; overdue **29,09%** → O-02.
- **W3/web**: cancel **20%** không thỏa `>20\%`; W3/app overdue **24%** không thỏa `>25\%`.
- Các tuần-kênh khác không vượt ngưỡng.

Kết quả: **hai flags hủy** và **hai flags SLA** tại W4 (mỗi kênh một cặp). Một kênh có thể xuất hiện ở cả hai cảnh báo; **không nói có bốn sự cố độc lập**. Cần điều tra quan hệ giữa nguyên nhân và quy tắc gộp alert để tránh nhân công việc.

### 6.6. Card Ops từ tín hiệu tới hành động

| Trường | O-01: Cancellation | O-02: Overdue response |
|---|---|---|
| Primary metric | Cancelled 7d/confirmed | Late first response/support |
| Decision owner | Operations Lead | Support Lead |
| Cadence | Theo tuần đã mature | Báo cáo cohort tuần + queue thực tế theo ca |
| W4 tổng | 46/192 ≈ **23,96%** | 36/120 = **30%** |
| Condition | >20%, confirmed≥50 theo kênh | >25%, tickets≥30 theo kênh |
| Action | Triage nguyên nhân hủy, kiểm phân loại và ưu tiên case | Xem queue trực tiếp, phân lại case/giám sát SLA |
| Guardrail | Chính sách hủy hợp lệ, chất lượng dữ liệu | Thời gian phục vụ, mức độ ưu tiên và tải reviewer |
| Caveat | Hủy trong 7 ngày không đo lỗi nguyên nhân | Late cohort ≠ backlog đang mở |
| Success check | Tỷ lệ/khối lượng hủy ở cohort mature kế tiếp | Tuổi backlog và tỷ lệ phản hồi đúng hạn ở kỳ mới |

**Một tỷ lệ 30% ticket quá hạn không tự nói cần tuyển thêm nhân viên**, vì còn thiếu review minutes, staffing shifts, mức độ phức tạp, nguồn phát sinh tickets và khả năng tự phục vụ. Dashboard cần chỉ ra **dữ liệu còn thiếu để quyết định nguồn lực**.

### 6.7. Wireframe Ops tập trung vào hàng đợi và trách nhiệm

```text
OPERATIONS / SERVICE QUALITY VIEW

W4 (final)       App             Web             All
Cancellation    22.22% [!]      27.27% [!]       23.96%
7d cohort       28 / 126        18 / 66         46 / 192

Overdue SLA     30.77% [!]      29.09% [!]       30.00%
24h cohort      20 / 65         16 / 55         36 / 120

Open queue right now: [REQUIRES SEPARATE SOURCE]
Staffing capacity today: [REQUIRES SEPARATE SOURCE]

Action: [Review cases in authorized support tool]
        [Escalate investigation]
Owner: Operations Lead
Data as-of: 2026-10-12 00:00+07 [FINAL]
```

**Không biến 36 late cohort tickets thành “36 case cần xử lý ngay”**. Để ưu tiên queue hiện tại phải có riêng `ticket_state`, `first_response_at`, `now_at`, assignment và SLA policy, được cập nhật theo ca.

## 7. Decision card cho Executive: bảo vệ chất lượng tăng trưởng

### 7.1. Một trang chỉ nên trả lời vài quyết định cấp cao

**Người xem chính:** lãnh đạo phụ trách doanh nghiệp/sản phẩm, có thẩm quyền phân bổ ưu tiên.

**Quyết định minh họa:** Trong tuần tới, ưu tiên nguồn lực cho **điều tra chất lượng booking và hỗ trợ** hay tiếp tục đề xuất mở rộng tăng trưởng như thường lệ? Có cần yêu cầu Growth/Ops cung cấp bằng chứng bổ sung trước quyết định tài chính?

**Lãnh đạo không cần nhìn 8 hàng raw liên tục** nếu câu hỏi chính là:

1. Kết quả thật có tiến triển không?
2. Chất lượng đầu ra và dịch vụ có xấu đi không?
3. Nhóm nào sở hữu điều tra và khi nào có câu trả lời?

### 7.2. Metric tree cho câu hỏi “quality-adjusted growth”

```mermaid
flowchart TD
    A["Sessions (quy mô đầu vào)"] --> B["Checkout starts"]
    B --> C["Confirmed bookings"]
    C --> D["Retained bookings after 7d"]
    C --> E["Cancelled within 7d"]
    F["Support tickets"] --> G["First response on time"]
    F --> H["Late first response >24h"]
    D --> I["Outcome quality (proxy, not revenue)"]
    E --> I
    H --> I
```

**Không có công thức doanh thu được suy ra từ số booking ở đây**. Nếu Executive cần quyết ngân sách, semantic layer phải nối thêm **net revenue/margin, CAC, spend và cohort economics** với contract riêng. Không suy lợi nhuận từ `retained_after_7d`.

### 7.3. So outcome sau 7 ngày với chỉ tiêu trên funnel

W1:

\[
\operatorname{RetainedBookings}_{W1}
=160-16=\boxed{144}.
\]

W4:

\[
\operatorname{RetainedBookings}_{W4}
=192-46=\boxed{146}.
\]

Khi tăng sessions từ **1.800 lên 2.600** và confirmed từ **160 lên 192**, lượng booking giữ được sau 7 ngày từ **144 lên 146**. Tốc độ tăng retained:

\[
\frac{146-144}{144}
\approx\boxed{1{,}39\%}.
\]

Tỷ lệ retained booking/session:

\[
\operatorname{W1}=\frac{144}{1.800}=\boxed{8\%},
\]

\[
\operatorname{W4}=\frac{146}{2.600}
\approx\boxed{5{,}62\%}.
\]

**Giảm khoảng 2,38 pp** trong toy. Đây là bằng chứng mô tả rằng chất lượng đầu ra không tăng cùng tốc độ sessions, không tự định lượng doanh thu mất đi hay kết luận có tác động từ một yếu tố cụ thể.

### 7.4. Executive scorecard ngắn

| Thước đo | W1 | W4 | Cách đọc phục vụ quyết định |
|---|---:|---:|---|
| Sessions | **1.800** | **2.600** | Đầu vào +44,44% |
| Confirmed bookings | **160** | **192** | Gross outcomes +20% |
| Retained after 7d | **144** | **146** | Outcome proxy chỉ +1,39% |
| Retained/session | **8,00%** | **5,62%** | Hiệu quả cuối giảm ~2,38 pp |
| Cancellation 7d | **10%** | **23,96%** | Guardrail xấu đi ~13,96 pp |
| Overdue first response | **10%** | **30%** | Guardrail xấu đi 20 pp |
| Khu vực cần điều tra | Chưa xác định | **Web checkout; cả hai kênh cancellations/SLA** | Cần chủ sở hữu và hạn phản hồi |

**Nên hiển thị ít KPI nhưng trả đúng câu hỏi hơn là 25 KPI không có quyết định.** Các con số phải có khoảng thời gian so sánh, trạng thái final và chú thích metric contract.

### 7.5. Decision rule Executive minh họa

Thay vì một threshold đơn lẻ về doanh thu không có dữ liệu, ví dụ có thể dùng **hai điều kiện bảo vệ**:

> “Nếu trong báo cáo hai kỳ trưởng thành, **retained bookings gần như không tăng dù sessions tăng mạnh**, đồng thời **cancellation** và **overdue support** vượt giới hạn guardrail được phê duyệt, yêu cầu Growth và Ops trình nguyên nhân, ước lượng tác động và phương án trong cuộc họp tuần. Không tự động cắt/duyệt ngân sách khi chưa có economics.”

Trong toy, quan sát W1→W4 hỗ trợ **quyết định yêu cầu điều tra**, không đủ để kết luận “phải dừng tăng trưởng”. Nếu policy muốn định lượng “gần như không tăng”, cần owner chốt threshold bằng dữ liệu lịch sử và business risk, không tự chọn vì bộ toy trông đẹp.

### 7.6. Executive wireframe và đường xuống chi tiết

```text
EXECUTIVE / WEEKLY QUALITY-ADJUSTED GROWTH

[Sessions W4: 2,600 | +44.44% vs W1]
[Confirmed W4: 192 | +20.00% vs W1]
[Retained after 7d W4: 146 | +1.39% vs W1]

Guardrails:
  Cancellation 7d: 23.96% (W1: 10.00%)
  Support overdue: 30.00% (W1: 10.00%)

Decision:
  [Request root-cause analysis from Growth/Ops]
  [Review economics before spend/scale choice]

Ownership:
  Growth -> W4 web checkout diagnostics
  Ops    -> W4 cancellation & SLA triage
  Next review date -> configured in decision log

Source: canonical weekly cohort, as-of 2026-10-12 +07
```

Lãnh đạo có thể click từ đây sang **trang phân tích Growth/Ops** để hiểu nguyên nhân; trang Executive không cần liệt kê khách hoặc ticket IDs.

### 7.7. Mỗi nhóm nên tránh quyết định nào chỉ từ dashboard

| Người dùng | Quyết định dashboard hỗ trợ | Quyết định **chưa** đủ bằng chứng |
|---|---|---|
| Growth | Ưu tiên kiểm tra web funnel | Khẳng định payment provider gây lỗi hay tự dừng marketing |
| Ops | Triage hủy booking và SLA response | Kết luận số nhân sự cần tuyển khi chưa có workload theo ca |
| Executive | Yêu cầu điều tra chất lượng tăng trưởng | Phê duyệt/cắt ngân sách dựa chỉ trên sessions và retained count |
| Analyst | Kiểm contract, tìm segment, chuẩn bị phân tích | Tự thay metric/business policy ngoài thẩm quyền |

**Tốt hơn một dashboard dám ghi “chưa đủ dữ liệu để quyết”** là một dashboard đưa ra khuyến nghị quá tự tin và khó kiểm soát.

## 8. Thiết kế hierarchy và trải nghiệm theo nhiệm vụ

### 8.1. Bố cục ba tầng

- **Tier 1 — Decision overview:** trạng thái KPI chính, chênh baseline, sample size, quality/maturity và một hành động/owner.
- **Tier 2 — Diagnostic:** phân rã theo channel, phiên bản, cohort, segment phù hợp; so mẫu số và guardrails.
- **Tier 3 — Evidence / authorized workbench:** case-level details hoặc query exports theo phân quyền, link tới hệ thống điều tra và decision log.

**Không đặt Tier 3 trước Tier 1** nếu người xem cần quyết định trong 30 giây. Không che định nghĩa metric và data-as-of ở Tier 3 đến mức người xem Tier 1 tưởng là dữ liệu thời gian thực.

### 8.2. Thiết kế màn hình từ “information scent”

Người dùng nên thấy:

1. **Tên câu hỏi quyết định** thay cho “Analytics Overview 3”.
2. **Kỳ dữ liệu và trạng thái:** W4 final, as-of.
3. **Giá trị và mẫu số:** 66/180, không chỉ “36,67%”.
4. **Comparison phù hợp:** W1/web và W4/app, không so một tuần chưa mature với tuần đã khóa.
5. **Trigger có lời giải thích:** vì sao flag (dưới 45% và đủ sample).
6. **Có thể làm gì:** liên kết điều tra/tạo ticket hoặc ghi quyết định không hành động.
7. **Đường dẫn về nguồn và metric dictionary** khi cần kiểm số.

**Mỗi biểu đồ không cần chứa mọi thông tin**, nhưng phần tổng quan phải cung cấp đủ căn cứ để quyết định có cần điều tra hay không.

### 8.3. Chọn hình trực quan theo tác vụ

| Tác vụ | Kiểu hiển thị phù hợp | Tránh |
|---|---|---|
| So completion qua tuần | Line chart với kênh rõ, sample sizes | Cắt trục/đổi scale gây phóng đại |
| So hai kênh cùng tuần | Dot plot hoặc bảng tỷ lệ kèm numerator | Chỉ dùng màu, không có con số |
| Tìm tỷ lệ hủy vượt ngưỡng | Bảng có rule threshold và tính trạng thái | Gọi màu đỏ là “nguyên nhân” |
| Theo dõi trend SLA | Line + số late/total + maturity | Trộn closed-late với open backlog |
| Executive outcome story | KPI cards có guardrails và decision owner | 12 biểu đồ nhỏ dày đặc |
| Điều tra case | Authorized table với search/filter | Xuất PII cho toàn bộ người dùng dashboard |

Không có chart type nào “luôn đúng”: cần xét **câu hỏi nhận thức, độ dài chuỗi, số nhóm và khả năng tiếp cận**. Bảng số có thể tốt hơn line chart khi mỗi nhóm chỉ có bốn điểm và quyết định phụ thuộc ngưỡng chính xác.

### 8.4. Sắp xếp thứ tự theo hành động và rủi ro

Trên một trang hỗ trợ quyết định:

1. **Việc cần chú ý hoặc không**.
2. **Căn cứ đủ tin?** số mẫu, freshness, công thức, baseline.
3. **Tình huống diễn ra ở đâu?** kênh, phiên bản, nhóm.
4. **Có hành động hợp lệ nào?** owner và deadline.
5. **Kiểm tác dụng ra sao?** follow-up metric và decision log.

**Đừng sắp xếp thứ tự chỉ theo KPI dễ lấy nhất từ warehouse**. Metric quan trọng nhưng đến muộn có thể xuất hiện với trạng thái **mature-only**, còn leading indicator nhanh hơn đặt ở vị trí hỗ trợ tương ứng.

### 8.5. Bộ lọc có thể tạo hiểu nhầm nếu thay mẫu số

Nếu người xem lọc `channel=web`, KPI `checkout_completion` phải tự động chuyển:

\[
\frac{\text{confirmed bookings của web}}
{\text{checkout starts của web}},
\]

không lấy numerator web chia cho **starts toàn hệ thống**. Khi lọc tuần, lọc cả numerator và denominator theo cùng tập cohort.

**Không dùng AVG(percentage)** khi số phiên khác nhau. Phần 9 sẽ minh họa phép tổng trọng số, sai lầm khi tính trung bình tỷ lệ, và cách kiểm bằng SQL/Python/R.

### 8.6. Khả năng tiếp cận và thiết bị

Một dashboard ra quyết định nên:

- Dùng nhãn văn bản, biểu tượng có chú thích thay vì chỉ màu đỏ/xanh.
- Có contrast, focus states và khả năng dùng bàn phím phù hợp.
- Không phóng đại biến động vì trục Y bị cắt không rõ.
- Dùng format số **thống nhất đơn vị** và không che nhãn khi mobile.
- Ghi **“Kỳ chưa hoàn chỉnh”** hoặc **“Dữ liệu muộn”** bằng chữ, không chỉ một chấm màu.
- Với báo cáo cấp cao, cho phép tải bản tổng hợp có metadata và access control.

Khả năng tiếp cận là **một yêu cầu nghiệp vụ**: nếu người trực ca không đọc được trạng thái khẩn cấp trên màn hình của họ, dashboard không hoàn thành nhiệm vụ.

## 9. Metric layer: giữ con số nhất quán giữa các đối tượng

### 9.1. Tại sao ba dashboard phải chia sẻ một định nghĩa metric?

Nếu Executive xem “tỷ lệ hoàn tất checkout = 42%” nhưng Growth xem “45%” cho cùng kỳ/kênh chỉ vì:

- Một trang tính trung bình tỷ lệ các kênh.
- Một trang lấy tổng confirmed / tổng starts.
- Một trang loại phiếu hủy, trang kia không loại.
- Một trang dùng event timestamp, trang kia dùng ingestion timestamp.
- Một trang có snapshot mới hơn.

thì cuộc họp sẽ chuyển từ **ra quyết định** sang **tranh luận số liệu**. Vì vậy cần **semantic layer** hoặc metric dictionary có version, grain và kiểm thử dùng chung.

### 9.2. Tính weighted aggregation đúng bằng tỷ lệ tổng

Ở W4:

\[
\operatorname{AppCompletion}_{W4}=\frac{126}{280}=\boxed{45\%},
\]

\[
\operatorname{WebCompletion}_{W4}=\frac{66}{180}\approx\boxed{36{,}67\%}.
\]

Nếu lấy trung bình đơn giản hai tỷ lệ:

\[
\frac{45\%+36{,}67\%}{2}
\approx\boxed{40{,}83\%},
\]

**sai** so với completion toàn hệ thống:

\[
\frac{126+66}{280+180}
=\frac{192}{460}
\approx\boxed{41{,}74\%}.
\]

Chênh khoảng **0,91 pp** vì app và web có **số checkout starts khác nhau**. Công thức đúng:

\[
\boxed{
p_{\mathrm{overall}}
=\frac{\sum_g x_g}{\sum_g n_g}
=\sum_g\left(\frac{n_g}{\sum_j n_j}\right)
\left(\frac{x_g}{n_g}\right)
}.
\]

Trong đó `n_g` là số checkout starts từng kênh, `x_g` là confirmed bookings. **Không dùng AVG(rounded_percentages)** để tổng hợp KPI bất kể làm tròn.

### 9.3. Cùng vấn đề với cancellation

Ở W4:

\[
\operatorname{AppCancel}=\frac{28}{126}
\approx22{,}22\%,
\]

\[
\operatorname{WebCancel}=\frac{18}{66}
\approx27{,}27\%.
\]

Trung bình không trọng số:

\[
\frac{22{,}22\%+27{,}27\%}{2}
\approx24{,}75\%,
\]

trong khi cancellation toàn hệ thống:

\[
\boxed{
\frac{28+18}{126+66}
=\frac{46}{192}
\approx23{,}96\%.
}
\]

Khi nhóm có size khác, **trung bình tỷ lệ không phản ánh KPI tổng**. Quy tắc này cũng áp dụng cho retention, SLA và conversion nếu mục tiêu là rate của tập đơn vị gộp.

### 9.4. KPI dictionary có đủ trường

| Trường trong dictionary | Ví dụ completion rate |
|---|---|
| `metric_id` | `checkout_completion_rate_v1` |
| Business meaning | Tỷ lệ checkout starts có booking xác nhận |
| Numerator | Số confirmed bookings thuộc cùng checkout cohort |
| Denominator | Checkout starts đủ điều kiện |
| Grain | Kênh × tuần checkout, có thể drill đến session ID |
| Event time | `checkout_started_at` trong `Asia/Ho_Chi_Minh` |
| Final label | Booking confirmed theo as-of policy |
| Attribution | Booking gắn duy nhất với một checkout eligible |
| Filters | Không tự loại cancelled booking khi đo **gross confirmation** |
| Snapshot/maturity | Báo ngày snapshot, tình trạng final/provisional |
| Null handling | Denominator 0 → null / “không đủ dữ liệu” |
| Aggregation | `SUM(confirmed)/SUM(starts)`, không AVG(row rates) |
| Metric owner | Vai trò nghiệp vụ chịu trách nhiệm phê duyệt |
| Version/test | Công thức, data lineage, reconciliation, change log |

Mỗi KPI khác cần dictionary tương tự. **“Retained after 7d” không được tráo thành “Revenue”**; “Late ticket cohort” không được tráo thành “Open backlog”. Tên metric phải giúp người xem không suy quá dữ liệu.

### 9.5. Leading, outcome và guardrail không hoán đổi

| Nhóm | Ví dụ | Dùng cho |
|---|---|---|
| **Leading signals** | Sessions, starts, payment error events | Phát hiện sớm và chẩn đoán |
| **Outcome metrics** | Confirmed, retained after 7d | Đo kết quả đã hoàn thành theo cohort |
| **Quality guardrails** | Cancellation 7d, overdue response | Chặn diễn giải tăng trưởng một chiều |
| **Capacity/context** | Support tickets, workload minutes (nếu có) | Hiểu giới hạn hành động |
| **Data-quality diagnostics** | Completeness, duplicate rate, freshness | Biết có nên tin số không |

Tín hiệu nhanh có thể **đến sớm nhưng chưa chắc**; outcome có thể **đúng hơn nhưng đến muộn**. Cần hiển thị trạng thái của cả hai, không ép mọi metric vào “realtime” nếu định nghĩa yêu cầu maturity.

### 9.6. Cắt cohort và nhãn chưa hoàn thiện

Với cancellation trong 7 ngày, booking xác nhận vào cuối W4 có thể bị hủy đến bảy ngày sau. Nếu báo hôm sau tuần kết thúc, nhiều booking **chưa đủ thời gian được quan sát**; lấy những booking chưa bị hủy *tính đến hôm nay* làm retained cuối có thể tạo tỷ lệ đẹp giả.

Cách xử lý:

1. Lưu **confirmation cohort week** và cancellation outcomes thuộc cohort đó.
2. Chỉ đánh dấu **FINAL** khi mọi booking trong cohort đã vượt qua maturity window, hoặc có mô hình nowcast riêng được ghi rõ.
3. Ghi `snapshot_as_of`; khi backfill, không âm thầm thay số đã xuất bản mà không có version.
4. Nếu còn provisional, cảnh báo rõ và không so một tuần chưa mature với một tuần đã final mà không điều chỉnh.

Trong ca toy snapshot **12/10/2026 00:00+07** được giả định đủ trưởng thành cho W4. Thực tế phải xem time of last confirmation và logic deadline một cách chính xác.

### 9.7. Độ trễ khác nhau cho các quyết định khác nhau

| Người dùng | Dữ liệu nhanh cần để | Dữ liệu chậm cần để |
|---|---|---|
| Growth | Theo dõi số checkout attempts và sự cố hiện hành | Xác nhận conversion/completion theo cohort |
| Ops | Xem ticket queue đang mở để phân công ca | Kiểm cohort SLA và cancellation 7d đã mature |
| Executive | Theo dõi early warnings | So retained outcomes và guardrails đáng tin |

Một hệ thống nên có cả **live queue operational** (theo quyền) và **weekly finalized dashboard**, nhưng hai trạng thái không được mập mờ. Chọn refresh cadence dựa vào **tác động lên quyết định**, không dựa vào khả năng pipeline chạy được bao nhanh.

## 10. SQL PostgreSQL: cùng một nguồn số cho ba dashboard

### 10.1. Tạo bảng toy và ràng buộc dữ liệu

Các truy vấn dưới đây dùng **PostgreSQL và TEMP TABLE**, không truy cập bảng thật. Chạy 10.1 → 10.2 → 10.3 trong cùng một session. Các cột và ngưỡng là dữ liệu học tập minh họa, không được coi là schema production được xác nhận.

```sql
CREATE TEMP TABLE toy_dashboard_weekly (
    week_code TEXT NOT NULL,
    week_start DATE NOT NULL,
    channel TEXT NOT NULL
      CHECK (channel IN ('app','web')),
    sessions INTEGER NOT NULL CHECK (sessions>=0),
    checkout_starts INTEGER NOT NULL
      CHECK (checkout_starts>=0),
    confirmed_bookings INTEGER NOT NULL
      CHECK (confirmed_bookings>=0),
    cancelled_7d INTEGER NOT NULL
      CHECK (cancelled_7d>=0),
    support_tickets INTEGER NOT NULL
      CHECK (support_tickets>=0),
    late_tickets_24h INTEGER NOT NULL
      CHECK (late_tickets_24h>=0),
    PRIMARY KEY (week_start,channel),
    CHECK (confirmed_bookings<=checkout_starts),
    CHECK (checkout_starts<=sessions),
    CHECK (cancelled_7d<=confirmed_bookings),
    CHECK (late_tickets_24h<=support_tickets)
);

INSERT INTO toy_dashboard_weekly VALUES
 ('W1',DATE '2026-09-07','app',1000,200,100,10,40,4),
 ('W1',DATE '2026-09-07','web', 800,120, 60, 6,30,3),
 ('W2',DATE '2026-09-14','app',1100,220,110,11,45,5),
 ('W2',DATE '2026-09-14','web', 900,135, 63, 9,35,4),
 ('W3',DATE '2026-09-21','app',1200,240,108,18,50,12),
 ('W3',DATE '2026-09-21','web',1000,150, 70,14,40, 8),
 ('W4',DATE '2026-09-28','app',1400,280,126,28,65,20),
 ('W4',DATE '2026-09-28','web',1200,180, 66,18,55,16);

SELECT
  COUNT(*) AS n_rows,
  COUNT(DISTINCT week_start) AS n_weeks,
  COUNT(DISTINCT channel) AS n_channels,
  SUM(sessions) AS n_sessions,
  SUM(checkout_starts) AS n_starts,
  SUM(confirmed_bookings) AS n_confirmed,
  SUM(cancelled_7d) AS n_cancelled,
  SUM(support_tickets) AS n_support,
  SUM(late_tickets_24h) AS n_late
FROM toy_dashboard_weekly;
-- Kỳ vọng: 8 rows, 4 weeks, 2 channels,
-- 8600 sessions, 1525 starts, 703 confirmed,
-- 114 cancelled, 360 support tickets, 72 late.
```

**Lưu ý:** Các CHECKs chỉ minh họa giả định **một booking tối đa trong một phiên** của toy. Nếu production có nhiều checkout/booking trên một session, phải thay grain và valid constraints theo data contract thật.

### 10.2. Bảng tổng hợp tuần dùng SUM trước khi chia

```sql
CREATE TEMP VIEW toy_dashboard_weeks AS
SELECT
    week_code,
    week_start,
    SUM(sessions) AS sessions,
    SUM(checkout_starts) AS checkout_starts,
    SUM(confirmed_bookings) AS confirmed_bookings,
    SUM(cancelled_7d) AS cancelled_7d,
    SUM(confirmed_bookings)-SUM(cancelled_7d)
      AS retained_7d,
    SUM(support_tickets) AS support_tickets,
    SUM(late_tickets_24h) AS late_tickets_24h
FROM toy_dashboard_weekly
GROUP BY week_code,week_start;

SELECT *
FROM toy_dashboard_weeks
ORDER BY week_start;
-- W1 1800,320,160,16,144,70,7
-- W2 2000,355,173,20,153,80,9
-- W3 2200,390,178,32,146,90,20
-- W4 2600,460,192,46,146,120,36
```

Tính các tỷ lệ **sau** aggregation:

```sql
SELECT
    week_code,
    ROUND(
      100.0*confirmed_bookings/
      NULLIF(checkout_starts,0),2
    ) AS checkout_completion_pct,
    ROUND(
      100.0*confirmed_bookings/
      NULLIF(sessions,0),2
    ) AS confirmed_per_session_pct,
    ROUND(
      100.0*cancelled_7d/
      NULLIF(confirmed_bookings,0),2
    ) AS cancelled_7d_pct,
    ROUND(
      100.0*late_tickets_24h/
      NULLIF(support_tickets,0),2
    ) AS overdue_response_pct,
    ROUND(
      100.0*retained_7d/
      NULLIF(sessions,0),2
    ) AS retained_per_session_pct
FROM toy_dashboard_weeks
ORDER BY week_start;
-- W1: 50.00, 8.89, 10.00, 10.00, 8.00
-- W4: 41.74, 7.38, 23.96, 30.00, 5.62
```

**`NULLIF(denominator,0)` trả NULL**, không ép 0% khi không có cơ hội quan sát. Dashboard nên hiển thị “Không xác định (n=0)” và không dùng số đó như một điểm nối đường trend.

### 10.3. Các tỷ lệ theo channel-week với guardrails

```sql
CREATE TEMP VIEW toy_dashboard_decision_metrics AS
SELECT
    week_code,
    week_start,
    channel,
    sessions,
    checkout_starts,
    confirmed_bookings,
    cancelled_7d,
    support_tickets,
    late_tickets_24h,
    confirmed_bookings::numeric/
      NULLIF(checkout_starts,0) AS checkout_completion,
    cancelled_7d::numeric/
      NULLIF(confirmed_bookings,0) AS cancellation_rate,
    late_tickets_24h::numeric/
      NULLIF(support_tickets,0) AS overdue_rate
FROM toy_dashboard_weekly;

SELECT
    week_code,channel,
    checkout_starts,confirmed_bookings,
    ROUND(100*checkout_completion,2) AS completion_pct,
    cancelled_7d,
    ROUND(100*cancellation_rate,2) AS cancel_pct,
    late_tickets_24h,
    ROUND(100*overdue_rate,2) AS overdue_pct
FROM toy_dashboard_decision_metrics
ORDER BY week_start,channel;
```

### 10.4. Áp ba policy flags minh họa

```sql
CREATE TEMP VIEW toy_dashboard_flags AS
SELECT
    week_code,
    week_start,
    channel,
    CASE
      WHEN checkout_starts>=100
       AND checkout_completion<0.45 THEN 1
      ELSE 0
    END AS growth_flag,
    CASE
      WHEN confirmed_bookings>=50
       AND cancellation_rate>0.20 THEN 1
      ELSE 0
    END AS cancel_flag,
    CASE
      WHEN support_tickets>=30
       AND overdue_rate>0.25 THEN 1
      ELSE 0
    END AS sla_flag
FROM toy_dashboard_decision_metrics;

SELECT *
FROM toy_dashboard_flags
ORDER BY week_start,channel;
-- Growth: chỉ W4 web =1.
-- Cancel: W4 app và W4 web =1.
-- SLA: W4 app và W4 web =1.
```

Kiểm đếm:

```sql
SELECT
    SUM(growth_flag) AS n_growth_flags,
    SUM(cancel_flag) AS n_cancel_flags,
    SUM(sla_flag) AS n_sla_flags,
    COUNT(*) FILTER (
      WHERE growth_flag+cancel_flag+sla_flag>0
    ) AS n_distinct_channel_weeks_with_any_flag
FROM toy_dashboard_flags;
-- Kỳ vọng: 1,2,2,2 (2 channel-weeks: W4 app, W4 web).
```

**Đừng cộng 1+2+2 rồi báo “5 sự cố”**. Đó là **5 rule matches** trên **2 channel-week rows**; sự cố thực tế còn cần điều tra nguồn và nguyên nhân. Các rule chính là ví dụ để dạy decision mapping, không được tự động áp cho công ty thật.

### 10.5. Kiểm tra AVG(rate) sai và rate-of-sums đúng

```sql
SELECT
    week_code,
    ROUND(100*AVG(checkout_completion),2)
      AS unweighted_average_pct,
    ROUND(
      100.0*SUM(confirmed_bookings)/
      NULLIF(SUM(checkout_starts),0),2
    ) AS correct_completion_pct
FROM toy_dashboard_decision_metrics
GROUP BY week_code
ORDER BY week_code;
-- W4: unweighted 40.83%,
--      correct 41.74%.
```

**Không thể đảm bảo tỷ lệ gộp bằng trung bình các tỷ lệ** trừ khi mẫu số nhóm bằng nhau hoặc cấu hình toán học đặc biệt. Hãy dùng tổng numerator/tổng denominator từ cùng grain.

### 10.6. SQL audit cấu trúc và maturity flags

```sql
SELECT
    week_code,
    channel,
    CASE
      WHEN confirmed_bookings>checkout_starts
        OR checkout_starts>sessions
        OR cancelled_7d>confirmed_bookings
        OR late_tickets_24h>support_tickets
      THEN 'FAIL'
      ELSE 'PASS'
    END AS consistency_check
FROM toy_dashboard_weekly
ORDER BY week_start,channel;
-- Kỳ vọng: PASS cho cả 8 hàng.
```

Nếu production có dữ liệu late-arriving, **một bảng weekly aggregate không tự chứng minh labels đã mature**. Cần khóa theo nguồn và kiểm:

- `cohort_week_end + maturity_duration≤snapshot_as_of`.
- `metric_definition_version`, event coverage và ingestion watermark.
- Đúng một snapshot được chọn cho mỗi business key và kỳ.
- Cancellation thuộc **booking confirmed của cohort**, không thuộc tuần cancellation event tùy tiện.
- Ticket late 24h chỉ được xét khi đủ thời gian quan sát và định nghĩa first response rõ.

### 10.7. Hình thức source contract trong production (chỉ minh họa)

```sql
-- Khung logic, KHÔNG phải bảng thật đã được xác nhận.
WITH eligible_checkout AS (
    SELECT
        checkout_id,
        channel,
        DATE_TRUNC(
          'week',
          checkout_started_at
            AT TIME ZONE 'Asia/Ho_Chi_Minh'
        )::date AS checkout_week,
        booking_id,
        confirmed_at
    FROM canonical_checkout_snapshots
    WHERE snapshot_available_at<=:snapshot_as_of
      AND is_eligible=TRUE
)
SELECT
    channel,
    checkout_week,
    COUNT(DISTINCT checkout_id) AS starts,
    COUNT(DISTINCT booking_id) FILTER (
      WHERE confirmed_at IS NOT NULL
        AND confirmed_at<=:snapshot_as_of
    ) AS confirmed
FROM eligible_checkout
GROUP BY channel,checkout_week;
```

**Truy vấn này mới chỉ là skeleton**. Trước khi dùng cần kiểm ràng buộc mỗi checkout thuộc một booking và đúng as-of, version, time attribution; `COUNT(DISTINCT booking_id)` không tự xử lý double attribution across checkouts; booking confirmation event có thể đến muộn và cần trạng thái canonical. Không triển khai nguyên truy vấn mà không có schema/governance thật.

### 10.8. Định nghĩa test case chống sai lệch số liệu

Trước khi cho các trang dùng chung metric layer, nên có tests:

- W4 completion **192/460≈41,74%**, không phải 40,83% từ AVG hai kênh.
- W4 cancellation **46/192≈23,96%**.
- W4 overdue **36/120=30%**.
- W4 retained **192−46=146**.
- Mỗi row confirmed≤starts≤sessions, cancelled≤confirmed, late≤tickets.
- 8 unique `week_start×channel` rows.
- Các policy flags đúng **1 Growth, 2 Cancellation, 2 SLA**.
- Cùng snapshot/as-of cho các panel gộp và drill-down.
- Nếu source có lỗi, dashboard báo **unavailable/provisional**, không impute 0 như KPI tốt.

## 11. Python/pandas: tạo scorecard và quyết định có kiểm chứng

Các đoạn Python dưới đây dùng **pandas và NumPy** để tái tạo số liệu; matplotlib chỉ dùng cho phần hình. Chúng là **mã học tập minh họa, không được Worker chạy khi viết bài**. Chạy nối tiếp từng đoạn trong cùng notebook, không cần file hoặc API thực.

### 11.1. Tạo DataFrame đúng tám hàng

```python
import pandas as pd
import numpy as np

ROWS = [
    # week, channel, sessions, starts, confirmed,
    # cancelled7d, support, late24h
    ("W1","app",1000,200,100,10,40,4),
    ("W1","web", 800,120, 60, 6,30,3),
    ("W2","app",1100,220,110,11,45,5),
    ("W2","web", 900,135, 63, 9,35,4),
    ("W3","app",1200,240,108,18,50,12),
    ("W3","web",1000,150, 70,14,40, 8),
    ("W4","app",1400,280,126,28,65,20),
    ("W4","web",1200,180, 66,18,55,16),
]

df = pd.DataFrame(ROWS,columns=[
    "week","channel","sessions",
    "checkout_starts","confirmed_bookings",
    "cancelled_7d","support_tickets",
    "late_tickets_24h",
])

WEEK_STARTS = {
    "W1":"2026-09-07",
    "W2":"2026-09-14",
    "W3":"2026-09-21",
    "W4":"2026-09-28",
}
df["week_start"] = pd.to_datetime(
    df["week"].map(WEEK_STARTS)
)
df["retained_7d"] = (
    df["confirmed_bookings"]-df["cancelled_7d"]
)

assert len(df)==8
assert not df[["week","channel"]].duplicated().any()
assert set(df["channel"])=={"app","web"}
assert df.groupby("week").size().eq(2).all()
assert df["confirmed_bookings"].le(
    df["checkout_starts"]
).all()
assert df["checkout_starts"].le(
    df["sessions"]
).all()
assert df["cancelled_7d"].le(
    df["confirmed_bookings"]
).all()
assert df["late_tickets_24h"].le(
    df["support_tickets"]
).all()

print(df)
```

**Dữ liệu toy đã trưởng thành theo snapshot 12/10/2026 00:00+07**. `pd.to_datetime` trên chuỗi ngày ở ví dụ là representation giản lược của tuần; trong dữ liệu thật timezone và event timestamp phải được chuẩn hóa trong source contract.

### 11.2. Kiểm tổng số liệu và không nhân grain

```python
expected_totals = {
    "sessions":8600,
    "checkout_starts":1525,
    "confirmed_bookings":703,
    "cancelled_7d":114,
    "retained_7d":589,
    "support_tickets":360,
    "late_tickets_24h":72,
}

for col,expected in expected_totals.items():
    assert int(df[col].sum())==expected

assert (
    df["confirmed_bookings"].sum()
    -df["cancelled_7d"].sum()
    ==df["retained_7d"].sum()
)
print("All synthetic total-count checks passed")
```

Các assertions này **chỉ kiểm logic của toy**. Khi có nguồn fact tables, cần kiểm thêm duplicate event IDs, mapping session→checkout→booking, time attribution và support ticket lifecycle.

### 11.3. Tính KPI theo hàng

```python
def safe_rate(num,den):
    if np.isscalar(den):
        return float(num/den) if den else np.nan
    result=num.div(den.replace(0,np.nan))
    return result

df["checkout_start_rate"] = safe_rate(
    df["checkout_starts"],df["sessions"]
)
df["checkout_completion"] = safe_rate(
    df["confirmed_bookings"],df["checkout_starts"]
)
df["confirmed_per_session"] = safe_rate(
    df["confirmed_bookings"],df["sessions"]
)
df["cancel_rate_7d"] = safe_rate(
    df["cancelled_7d"],df["confirmed_bookings"]
)
df["overdue_rate_24h"] = safe_rate(
    df["late_tickets_24h"],df["support_tickets"]
)
df["retained_per_session"] = safe_rate(
    df["retained_7d"],df["sessions"]
)

assert np.isclose(
    df.loc[
      df["week"].eq("W4")&df["channel"].eq("app"),
      "checkout_completion"
    ].iloc[0],.45
)
assert np.isclose(
    df.loc[
      df["week"].eq("W4")&df["channel"].eq("web"),
      "checkout_completion"
    ].iloc[0],66/180
)
```

**Tỷ lệ được định nghĩa từ đúng cột numerator/denominator**. Khi lượng dữ liệu lớn, nên tính trong semantic/warehouse layer và để dashboard **chỉ trình bày**, tránh mỗi trang tự code định nghĩa khác nhau.

### 11.4. Tổng hợp tuần trước, chia sau

```python
COUNT_COLS=[
    "sessions","checkout_starts",
    "confirmed_bookings","cancelled_7d",
    "retained_7d","support_tickets",
    "late_tickets_24h",
]
weekly=df.groupby("week",sort=True)[COUNT_COLS].sum()

weekly["checkout_completion"] = safe_rate(
    weekly["confirmed_bookings"],
    weekly["checkout_starts"]
)
weekly["confirmed_per_session"] = safe_rate(
    weekly["confirmed_bookings"],
    weekly["sessions"]
)
weekly["cancel_rate_7d"] = safe_rate(
    weekly["cancelled_7d"],
    weekly["confirmed_bookings"]
)
weekly["overdue_rate_24h"] = safe_rate(
    weekly["late_tickets_24h"],
    weekly["support_tickets"]
)
weekly["retained_per_session"] = safe_rate(
    weekly["retained_7d"],
    weekly["sessions"]
)

assert weekly.loc["W1","sessions"]==1800
assert weekly.loc["W1","confirmed_bookings"]==160
assert weekly.loc["W1","retained_7d"]==144
assert weekly.loc["W4","sessions"]==2600
assert weekly.loc["W4","checkout_starts"]==460
assert weekly.loc["W4","confirmed_bookings"]==192
assert weekly.loc["W4","cancelled_7d"]==46
assert weekly.loc["W4","retained_7d"]==146
assert weekly.loc["W4","late_tickets_24h"]==36

assert np.isclose(
    weekly.loc["W1","checkout_completion"],.50
)
assert np.isclose(
    weekly.loc["W4","checkout_completion"],192/460
)
assert np.isclose(
    weekly.loc["W4","cancel_rate_7d"],46/192
)
assert np.isclose(
    weekly.loc["W4","overdue_rate_24h"],.30
)
assert np.isclose(
    weekly.loc["W4","retained_per_session"],146/2600
)
print(weekly.round(4))
```

**Không lấy `df.groupby("week")["checkout_completion"].mean()` làm KPI toàn hệ thống**, bởi các kênh có mẫu số khác nhau.

### 11.5. Chứng minh lỗi trung bình tỷ lệ bằng Python

```python
w4=df.loc[df["week"].eq("W4")]
wrong_unweighted=float(
    w4["checkout_completion"].mean()
)
correct_weighted=float(
    weekly.loc["W4","checkout_completion"]
)
difference_pp=100*(correct_weighted-wrong_unweighted)

assert np.isclose(
    wrong_unweighted,
    (126/280+66/180)/2
)
assert np.isclose(
    correct_weighted,
    (126+66)/(280+180)
)
assert wrong_unweighted<correct_weighted
assert 0.90<difference_pp<0.91

print({
    "unweighted_pct":100*wrong_unweighted,
    "correct_weighted_pct":100*correct_weighted,
    "difference_pp":difference_pp,
})
```

Kỳ vọng khoảng **40,83% vs 41,74%**, chênh khoảng **0,91 pp**. Đây là kiểm tra toán học, **không cần giả định mô hình thống kê**.

### 11.6. Tính flags phục vụ ba decision cards

```python
df["growth_flag"]=(
    df["checkout_starts"].ge(100)
    &df["checkout_completion"].lt(.45)
)
df["cancel_flag"]=(
    df["confirmed_bookings"].ge(50)
    &df["cancel_rate_7d"].gt(.20)
)
df["sla_flag"]=(
    df["support_tickets"].ge(30)
    &df["overdue_rate_24h"].gt(.25)
)

flags=df[[
    "week","channel",
    "growth_flag","cancel_flag","sla_flag"
]].copy()

assert int(df["growth_flag"].sum())==1
assert int(df["cancel_flag"].sum())==2
assert int(df["sla_flag"].sum())==2
assert flags.loc[
    flags["growth_flag"],["week","channel"]
].values.tolist()==[["W4","web"]]
assert set(map(tuple,flags.loc[
    flags["cancel_flag"],["week","channel"]
].values.tolist()))=={
    ("W4","app"),("W4","web")
}
assert set(map(tuple,flags.loc[
    flags["sla_flag"],["week","channel"]
].values.tolist()))=={
    ("W4","app"),("W4","web")
}

df["any_flag"]=df[
    ["growth_flag","cancel_flag","sla_flag"]
].any(axis=1)
assert int(df["any_flag"].sum())==2
print(flags.to_string(index=False))
```

**Đây là các rule minh họa, không phải mô hình anomaly detection hay phép chứng minh nguyên nhân.** Các đếm flag dựa trên **8 channel-week rows**, không được diễn giải như số ticket cần xử lý hoặc số sự cố độc lập.

### 11.7. Scorecard Executive từ cùng metric layer

```python
w1=weekly.loc["W1"]
w4=weekly.loc["W4"]

growth_sessions=w4["sessions"]/w1["sessions"]-1
growth_confirmed=(
    w4["confirmed_bookings"]/w1["confirmed_bookings"]-1
)
growth_retained=w4["retained_7d"]/w1["retained_7d"]-1
retained_rate_change_pp=100*(
    w4["retained_per_session"]
    -w1["retained_per_session"]
)

assert np.isclose(growth_sessions,800/1800)
assert np.isclose(growth_confirmed,.20)
assert np.isclose(growth_retained,2/144)
assert -2.39<retained_rate_change_pp<-2.38

executive=pd.DataFrame({
    "metric":[
        "sessions",
        "confirmed_bookings",
        "retained_7d",
        "cancel_rate_7d",
        "overdue_rate_24h",
        "retained_per_session",
    ],
    "W1":[
        w1["sessions"],w1["confirmed_bookings"],
        w1["retained_7d"],w1["cancel_rate_7d"],
        w1["overdue_rate_24h"],
        w1["retained_per_session"],
    ],
    "W4":[
        w4["sessions"],w4["confirmed_bookings"],
        w4["retained_7d"],w4["cancel_rate_7d"],
        w4["overdue_rate_24h"],
        w4["retained_per_session"],
    ],
})
print(executive)
```

**Đừng làm tròn tỷ lệ trong quá trình tính toán rồi đem trừ**; format 2 chữ số phần trăm chỉ nên áp ở bước trình bày.

### 11.8. Vẽ tỷ lệ completion theo kênh

```python
import matplotlib.pyplot as plt

fig,ax=plt.subplots(figsize=(8,4))
for channel in ("app","web"):
    s=df.loc[df["channel"].eq(channel)].sort_values(
        "week_start"
    )
    ax.plot(
        s["week"],
        100*s["checkout_completion"],
        marker="o",
        label=channel,
    )

ax.axhline(
    45.0,
    linestyle="--",
    label="Illustrative investigation threshold",
)
ax.set(
    xlabel="Tuần",
    ylabel="Checkout completion (%)",
    title="Funnel by channel: 2026-09",
    ylim=(0,60),
)
ax.legend()
plt.tight_layout()
plt.show()
```

Một hình hữu ích vẫn cần **sample sizes và ngưỡng được định nghĩa**. Có thể thêm bảng 66/180 cạnh điểm W4/web. Không dùng màu để tự suy “nguyên nhân đã xác định”.

### 11.9. Phân biệt provisional và final ở layer dữ liệu

Trong production, nên có metadata:

```text
metric_id: checkout_completion_rate_v1
week_start: 2026-09-28
channel: web
numerator: 66
denominator: 180
value: 0.3666666667
timezone: Asia/Ho_Chi_Minh
snapshot_as_of: 2026-10-12T00:00:00+07:00
maturity_status: FINAL
quality_status: PASS
metric_owner: <assigned business role>
pipeline_version: <approved version>
```

**Các metadata placeholders phải được cấu hình trong môi trường thật**, không phải giá trị đã tồn tại. Nếu `maturity_status != FINAL` hoặc `quality_status != PASS`, decision rule cần cách xử lý đã thống nhất; không mặc nhiên khởi động hành động dựa trên số có thể bị backfill.

## 12. R base: scorecard nhất quán mà không cần thư viện phụ

Các ví dụ dưới đây chạy trong **R base**, không cài package và không đọc file ngoài. Mọi dữ liệu đều là tám hàng synthetic ở mục 4. Chạy theo thứ tự trong cùng R session; **Worker không thực thi R** khi biên soạn tài liệu.

### 12.1. Tạo bảng gốc và kiểm số hàng

```r
toy_r <- data.frame(
  week=rep(paste0("W",1:4),each=2),
  channel=rep(c("app","web"),4),
  sessions=c(
    1000,800,1100,900,1200,1000,1400,1200
  ),
  checkout_starts=c(
    200,120,220,135,240,150,280,180
  ),
  confirmed_bookings=c(
    100,60,110,63,108,70,126,66
  ),
  cancelled_7d=c(
    10,6,11,9,18,14,28,18
  ),
  support_tickets=c(
    40,30,45,35,50,40,65,55
  ),
  late_tickets_24h=c(
    4,3,5,4,12,8,20,16
  ),
  stringsAsFactors=FALSE
)

toy_r$retained_7d <- (
  toy_r$confirmed_bookings-toy_r$cancelled_7d
)

stopifnot(
  nrow(toy_r)==8L,
  !anyDuplicated(toy_r[c("week","channel")]),
  all(table(toy_r$week)==2L),
  all(toy_r$confirmed_bookings<=toy_r$checkout_starts),
  all(toy_r$checkout_starts<=toy_r$sessions),
  all(toy_r$cancelled_7d<=toy_r$confirmed_bookings),
  all(toy_r$late_tickets_24h<=toy_r$support_tickets)
)

print(toy_r)
```

### 12.2. Các bất biến cộng dồn

```r
expected_totals <- c(
  sessions=8600,
  checkout_starts=1525,
  confirmed_bookings=703,
  cancelled_7d=114,
  retained_7d=589,
  support_tickets=360,
  late_tickets_24h=72
)

observed_totals <- colSums(
  toy_r[names(expected_totals)]
)

stopifnot(
  all(observed_totals==expected_totals),
  sum(toy_r$confirmed_bookings)-
    sum(toy_r$cancelled_7d)==
    sum(toy_r$retained_7d)
)
print(observed_totals)
```

Đây là phép đối chiếu trực tiếp với bảng gốc: **8.600 sessions, 1.525 starts, 703 confirmed, 114 cancelled, 589 retained, 360 support, 72 late**. Trong production, các kiểm tra còn phải xét snapshot maturity và unique keys trước khi SUM.

### 12.3. Tính tỷ lệ an toàn khi mẫu số bằng 0

```r
safe_rate_r <- function(numerator,denominator) {
  stopifnot(length(numerator)==length(denominator))
  result <- rep(NA_real_,length(numerator))
  valid <- !is.na(denominator) & denominator>0 &
    !is.na(numerator)
  result[valid] <- numerator[valid]/denominator[valid]
  result
}

toy_r$checkout_completion <- safe_rate_r(
  toy_r$confirmed_bookings,toy_r$checkout_starts
)
toy_r$cancel_rate_7d <- safe_rate_r(
  toy_r$cancelled_7d,toy_r$confirmed_bookings
)
toy_r$overdue_rate_24h <- safe_rate_r(
  toy_r$late_tickets_24h,toy_r$support_tickets
)
toy_r$retained_per_session <- safe_rate_r(
  toy_r$retained_7d,toy_r$sessions
)

stopifnot(
  isTRUE(all.equal(
    toy_r$checkout_completion[toy_r$week=="W4" &
      toy_r$channel=="app"],0.45
  )),
  isTRUE(all.equal(
    toy_r$checkout_completion[toy_r$week=="W4" &
      toy_r$channel=="web"],66/180
  ))
)
```

Hàm **trả NA** cho tỷ lệ khi denominator 0/missing, thay vì gán bằng 0%. Trong báo cáo, một KPI không xác định nên đi với lý do và mẫu số, không biến thành dấu hiệu hoàn thành tốt.

### 12.4. Tổng hợp theo tuần đúng thứ tự phép tính

```r
count_cols <- c(
  "sessions","checkout_starts",
  "confirmed_bookings","cancelled_7d",
  "retained_7d","support_tickets",
  "late_tickets_24h"
)

weekly_r <- aggregate(
  toy_r[count_cols],
  by=list(week=toy_r$week),
  FUN=sum
)
weekly_r <- weekly_r[
  order(weekly_r$week),,drop=FALSE
]

weekly_r$completion <- safe_rate_r(
  weekly_r$confirmed_bookings,
  weekly_r$checkout_starts
)
weekly_r$cancel_rate <- safe_rate_r(
  weekly_r$cancelled_7d,
  weekly_r$confirmed_bookings
)
weekly_r$overdue_rate <- safe_rate_r(
  weekly_r$late_tickets_24h,
  weekly_r$support_tickets
)
weekly_r$retained_per_session <- safe_rate_r(
  weekly_r$retained_7d,weekly_r$sessions
)

w1_r <- weekly_r[weekly_r$week=="W1",]
w4_r <- weekly_r[weekly_r$week=="W4",]

stopifnot(
  w1_r$sessions==1800,
  w1_r$confirmed_bookings==160,
  w1_r$retained_7d==144,
  w4_r$sessions==2600,
  w4_r$checkout_starts==460,
  w4_r$confirmed_bookings==192,
  w4_r$cancelled_7d==46,
  w4_r$retained_7d==146,
  isTRUE(all.equal(w4_r$completion,192/460)),
  isTRUE(all.equal(w4_r$cancel_rate,46/192)),
  isTRUE(all.equal(w4_r$overdue_rate,0.30))
)
print(weekly_r)
```

### 12.5. R cũng phải phân biệt trung bình tỷ lệ và tỷ lệ tổng

```r
w4_rows_r <- toy_r[toy_r$week=="W4",]
bad_mean <- mean(w4_rows_r$checkout_completion)
good_total <- (
  sum(w4_rows_r$confirmed_bookings)/
  sum(w4_rows_r$checkout_starts)
)

stopifnot(
  isTRUE(all.equal(
    bad_mean,(126/280+66/180)/2
  )),
  isTRUE(all.equal(
    good_total,192/460
  )),
  bad_mean<good_total
)

cat("Unweighted average:",100*bad_mean,"%\n")
cat("Correct total rate:",100*good_total,"%\n")
cat("Difference:",100*(good_total-bad_mean),"pp\n")
```

**Tỷ lệ tổng nên lấy numerator và denominator đã cộng trước**, không phải trung bình của hai tỷ lệ đã làm tròn. Quy tắc này giúp cùng một semantic layer cho dashboard Executive và Growth.

### 12.6. Chính sách flags với điều kiện nghiêm ngặt

```r
toy_r$growth_flag <- (
  toy_r$checkout_starts>=100 &
  toy_r$checkout_completion<0.45
)
toy_r$cancel_flag <- (
  toy_r$confirmed_bookings>=50 &
  toy_r$cancel_rate_7d>0.20
)
toy_r$sla_flag <- (
  toy_r$support_tickets>=30 &
  toy_r$overdue_rate_24h>0.25
)
toy_r$any_flag <- (
  toy_r$growth_flag |
  toy_r$cancel_flag |
  toy_r$sla_flag
)

stopifnot(
  sum(toy_r$growth_flag)==1L,
  sum(toy_r$cancel_flag)==2L,
  sum(toy_r$sla_flag)==2L,
  sum(toy_r$any_flag)==2L
)

growth_hit <- toy_r[
  toy_r$growth_flag,c("week","channel")
]
stopifnot(
  nrow(growth_hit)==1L,
  growth_hit$week=="W4",
  growth_hit$channel=="web"
)
print(toy_r[
  c("week","channel",
    "growth_flag","cancel_flag","sla_flag")
])
```

**Một hàng có thể có hai flags**, nên số matches không phải số sự cố nguyên nhân độc lập. Nếu cần group alerts vào một investigation, thiết kế dedup/escalation riêng.

### 12.7. Vẽ một biểu đồ phục vụ Growth

```r
app_r <- toy_r[toy_r$channel=="app",]
web_r <- toy_r[toy_r$channel=="web",]

plot(
  1:4,100*app_r$checkout_completion,
  type="b",pch=16,lty=1,
  xlab="Tuan",ylab="Completion (%)",
  xaxt="n",ylim=c(0,60),
  main="Checkout completion theo kenh"
)
lines(
  1:4,100*web_r$checkout_completion,
  type="b",pch=1,lty=2
)
abline(h=45,lty=3)
axis(1,at=1:4,labels=paste0("W",1:4))
legend(
  "topright",
  legend=c("app","web","investigation threshold"),
  pch=c(16,1,NA),
  lty=c(1,2,3)
)
```

Khi trình bày bằng chart thực, bổ sung **starts counts** và metadata snapshot. Một người ra quyết định không nên phải suy mẫu số từ chiều cao đường vẽ.

### 12.8. Một thông điệp R dùng để kiểm định policy chứ không tự hành động

```r
if (any(toy_r$growth_flag)) {
  cat(
    "Co cohort can Growth kiem tra. ",
    "Khong tu dong ket luan nguyen nhan ",
    "hay dung chien dich.\n"
  )
}
```

Đoạn này **chỉ in thông báo trong môi trường học**. Production alert cần owner, lịch, trạng thái nguồn, chống trùng lặp thông báo và quy trình kiểm soát false positives; không tự gọi API gửi tin hoặc thay đổi campaign vì một `if`.

## 13. Thiết kế yêu cầu dashboard như một sản phẩm nội bộ

### 13.1. User stories cần quyết định có thể quan sát

Thay vì:

> “Là Growth, tôi muốn biểu đồ conversion đẹp để xem hiệu suất.”

viết:

> “Là Growth Lead, mỗi khi nhận snapshot tuần đã trưởng thành, tôi muốn biết kênh nào có checkout completion thấp hơn ngưỡng đã phê duyệt và có đủ starts, để chọn **cần điều tra hay theo dõi**, tạo ticket có owner, deadline và các phân rã cần kiểm chứng.”

Thay vì:

> “Là Ops, tôi muốn biết khách có hài lòng không.”

viết:

> “Là Operations Lead, tôi muốn nhìn cancellations và tỷ lệ first-response SLA theo cohort, kèm đường tới queue đang mở được phân quyền, để điều phối **những case cần xử lý hiện tại** và phân biệt chúng với các vi phạm đã xảy ra.”

Thay vì:

> “Là CEO, tôi muốn xem tất cả KPI.”

viết:

> “Là người có quyền điều chỉnh ưu tiên nguồn lực, mỗi tuần tôi muốn biết tăng trưởng đầu vào có đi cùng retained outcomes và guardrails hay không; nếu không, tôi cần thấy ai sở hữu điều tra và thời điểm có khuyến nghị dựa trên economics.”

**Một user story tốt nêu được trigger, action và bằng chứng**, không chỉ vị trí của biểu đồ.

### 13.2. Acceptance criteria có thể kiểm thử bằng dữ liệu

Ví dụ cho Growth:

```text
Given:
  Snapshot W4 đã final, quality PASS;
  channel = web;
  checkout_starts = 180;
  confirmed_bookings = 66.

When:
  Growth mở trang tuần W4.

Then:
  Completion = 66/180 = 36.67%;
  Cờ investigate = TRUE vì <45% và starts>=100;
  Cờ không tự động thay đổi ngân sách hoặc cấu hình thanh toán;
  Có owner, đường đi tạo ticket và as-of timestamp;
  Khi chọn channel=app, tỷ lệ =126/280=45%;
  App không flag do policy dùng ngưỡng nghiêm ngặt <45%.
```

Acceptance criteria cho Ops:

```text
Given:
  W4/app cancelled_7d = 28, confirmed=126;
  support_tickets=65, late_tickets_24h=20;
  nhãn đã trưởng thành.

Then:
  Cancellation = 28/126 = 22.22% -> cancel flag TRUE;
  Overdue = 20/65 = 30.77% -> SLA flag TRUE;
  Không hiển thị "20 case đang mở" từ late cohort;
  Case-level drill-down chỉ xuất hiện cho role được phép.
```

**Test hành vi của dashboard không chỉ kiểm số**, mà còn kiểm **trạng thái, mẫu số, ngưỡng, quyền và hành động**.

### 13.3. Prioritize tính năng bằng giá trị cho quyết định

Một dashboard backlog tốt không bắt đầu bằng “30 widgets” mà là **decision opportunities**. Có thể xếp thứ tự bằng:

\[
\operatorname{Priority}
=f(\text{decision frequency},
\text{potential impact},
\text{risk},
\text{data readiness},
\text{implementation effort}).
\]

Đây là khung lập luận, **không phải một công thức chuẩn có trọng số chung**. Khi chấm điểm:

- **Frequency:** quyết định diễn ra hằng ngày hay mỗi năm?
- **Value:** dữ liệu có thể thay đổi phương án nào?
- **Reversibility:** quyết định có thể sửa dễ hay rủi ro lớn?
- **Data readiness:** có metric owner, data grain, nhãn mature và nguồn đáng tin chưa?
- **Effort/complexity:** có thể giải bằng một bảng hiện có hay cần xây pipeline phức tạp?
- **Risks:** privacy, fairness, false alerts và hành động không được phép.

**Ưu tiên decision value, không phải những widget dễ vẽ.** Nếu một quyết định quan trọng chưa có dữ liệu đáng tin, việc cần làm đầu tiên có thể là thiết kế data contract, không phải mockup chart.

### 13.4. MVP khác “bản dashboard chưa đẹp”

Một **minimum viable decision dashboard** cần đủ:

1. Đúng một hoặc vài quyết định cụ thể có owner.
2. Metric definition được kiểm chứng.
3. Mẫu số/segment, baseline và time/maturity.
4. Action path và đường đến bằng chứng.
5. Data quality, access control và monitoring cơ bản.
6. Trạng thái khi dữ liệu thiếu hoặc không thể tính.

MVP có thể chỉ là **một bảng dễ đọc với link tới ticket điều tra**. Chức năng lọc nâng cao, animation, hàng chục drill-down và custom theme có thể thêm sau nếu thực sự giúp quyết định.

### 13.5. Cách đo “dashboard thành công”

Những metric sản phẩm của dashboard có thể đo:

| Nhóm | Metric đánh giá | Cần diễn giải cùng |
|---|---|---|
| **Task success** | % người dùng hoàn thành decision task chính xác | Bộ nhiệm vụ mẫu, câu trả lời đúng |
| **Time-to-decision** | Thời gian từ mở dashboard tới chốt hành động | Độ khó task, so quy trình cũ |
| **Time-to-investigation** | Thời gian từ flag tới khi owner nhận việc | Lịch làm việc, SLA/working hours |
| **Decision consistency** | Hai người dùng có chọn cùng hành động khi cùng evidence? | Policy đã phê duyệt |
| **Metric trust** | Số tranh chấp về công thức được giải quyết, QA errors | Khả năng phát hiện lỗi |
| **Appropriate action** | % flags có triage/no-action reason đúng quy trình | Tránh thưởng cho số lượng task vô nghĩa |
| **Outcome change** | Guardrail/dịch vụ cải thiện sau quy trình | Confounding, có/không có thiết kế causal |
| **Adoption** | Đúng decision owners sử dụng lúc cần | Đừng dùng page views làm mục tiêu duy nhất |

**Lượt xem không chứng minh ra quyết định tốt.** Một người dùng mở dashboard 20 lần vì số liệu khó tìm có thể là **dấu hiệu UX tệ**, không phải adoption thành công.

### 13.6. Usability test với các nhiệm vụ thật

Ví dụ cho ba người sử dụng:

- **Growth:** “Từ bảng W1–W4, chọn kênh cần điều tra và nói vì sao. Không được nhìn trước đáp án.”
- **Ops:** “Trong W4, cancellation và SLA có vượt ngưỡng không? Có thể suy có bao nhiêu case đang nằm chờ không?”
- **Executive:** “Sessions tăng mạnh, có thể kết luận chất lượng tăng trưởng tốt không? Cần hỏi thêm số liệu gì trước khi quyết ngân sách?”

Đo:

1. **Kết quả:** có xác định đúng việc và mức độ bằng chứng?
2. **Thời gian:** mất bao lâu, thao tác bao nhiêu lần?
3. **Lỗi diễn giải:** có nhầm mẫu số, kỳ, status, color hoặc owner?
4. **Tính tự tin:** tự tin có phù hợp với mức chứng cứ không?
5. **Hành động:** có tìm được đường thực hiện/escalate?

Chạy thử trên bản thiết kế **trước khi tự động hóa nguồn dữ liệu phức tạp** để sửa những hiểu nhầm có chi phí thấp.

### 13.7. Shadow-mode trước khi tự tạo alerts

Có thể theo dõi rule Growth/Ops trong shadow mode:

- Tính flags, **không gửi hàng loạt thông báo**.
- So mỗi flag với nhận xét của owner và sự cố đã điều tra.
- Đo false alerts và thời gian phản hồi cần thiết.
- Kiểm các trường hợp thiếu dữ liệu, backfill, timezones và seasonality.
- Chọn ngưỡng có lợi ích thực tế và nguồn lực phù hợp.
- Nếu cần, giới hạn số alerts/người/ca và gộp nhiều rule matches vào một investigation.

**Không hiệu chỉnh threshold trên chính holdout rồi báo nó vẫn là test độc lập**. Chọn rule trên giai đoạn development/validation, chấm trên giai đoạn tiếp theo không dùng để chọn, ghi quyết định thay đổi version nếu cần.

### 13.8. Thu thập feedback mà không bị thiên lệch

Người dùng thích thêm biểu đồ không nhất thiết cần thêm biểu đồ; có thể họ đang thiếu **định nghĩa metric** hoặc không có quyền **tạo investigation ticket**. Khi hỏi feedback:

- “Bạn vừa thử giải quyết việc gì?”
- “Bạn đưa ra quyết định gì?”
- “Bạn thiếu thông tin nào và trước đây lấy ở đâu?”
- “Bạn hiểu thời gian/cỡ mẫu/độ tươi ở đâu?”
- “Bạn đã hành động chưa? Điều gì cản trở?”

Nên ghi **task và evidence**, không chỉ lưu câu “dashboard đẹp / không đẹp”.

## 14. Data governance, quyền truy cập và quản lý thay đổi

### 14.1. Quyền truy cập phải đi cùng nhiệm vụ

| Vai trò | Thông tin cần | Hạn chế hợp lý |
|---|---|---|
| Executive | Tổng hợp quality-adjusted outcomes và owners | Không cần raw PII/ticket body |
| Growth | Funnel theo channel và các breakdown hợp lệ | Không mặc định được xem thông tin khách cá nhân |
| Ops | SLA/cancellation cohort, link tới work queue | Case-level chỉ qua quyền ở hệ thống hỗ trợ |
| Analyst | Metric lineage, diagnostics và dữ liệu được cấp quyền | Truy cập theo need-to-know và data-use policy |
| Data steward | Pipeline checks và definition versions | Tránh xuất dữ liệu nhạy cảm vào logs không bảo vệ |

**Không chỉ ẩn cột trong frontend** nếu dữ liệu thô vẫn được API gửi xuống trình duyệt. Quyền hạn cần thực thi ở data query/API layer với audit log phù hợp.

### 14.2. Metric owner và change control

Khi business muốn đổi “confirmed booking” thành “retained after 7d”, cần:

1. Xác nhận **đây là metric khác**, không silently rewrite tên cũ.
2. Công bố mẫu số, thời điểm cohort, maturity và trạng thái booking.
3. Đổi `metric_id/version`, giải thích với người xem.
4. Kiểm việc backfill và khả năng so lịch sử.
5. Cập nhật decision cards và threshold policy tương ứng.
6. Chạy lại reconciliation tests trước khi phát hành.

**Không điều chỉnh KPI definition để làm số đẹp hơn**. Mọi thay đổi cần giải thích được bằng nghiệp vụ và kiểm soát phiên bản.

### 14.3. Những metadata tối thiểu khi nhìn một số

Một KPI tile đủ tốt thường cho biết:

```text
Name: Checkout completion rate
Scope: W4 / web
Numerator: 66 confirmed bookings
Denominator: 180 checkout starts
Value: 36.67%
Data as-of: 2026-10-12 00:00 +07
Maturity: FINAL
Quality: PASS
Metric version: checkout_completion_rate_v1
Owner: Growth/Product metric owner
Action: investigate if <45% and starts>=100
```

Nếu người dùng phải hỏi analyst chỉ để biết **“mẫu số là gì?”**, tile chưa hoàn thành công việc.

### 14.4. Trạng thái dữ liệu như một phần của giao diện

| Trạng thái | Ý nghĩa | Cách dashboard ứng xử |
|---|---|---|
| **FINAL/PASS** | Cohort/label đã mature, nguồn vượt kiểm chất lượng | Có thể sử dụng theo decision policy |
| **PROVISIONAL/PASS** | Dữ liệu hiện có nhưng còn thay đổi | Ghi nhãn provisional; không so như final tùy tiện |
| **STALE** | Pipeline không cập nhật đúng lịch | Hiện as-of và thông báo stale; chặn hành động đòi dữ liệu mới |
| **FAILED QUALITY** | Duplicate/missing/contract violation | Hiển thị cảnh báo và nguyên nhân, không hiển thị 0 như thành công |
| **NO DATA** | Denominator không có | Hiện “Không đủ dữ liệu”, không tính rate |
| **ACCESS RESTRICTED** | Người xem không có quyền | Không lộ raw data hoặc thông tin qua error message |

**Không coi 0, NULL, missing, not-yet-mature và access-denied là cùng một trạng thái.** Nhầm lẫn ấy có thể trực tiếp tạo quyết định sai.

### 14.5. Monitoring dashboard như một hệ thống dữ liệu

Theo dõi:

- Pipeline freshness, uptime, data latency và last successful refresh.
- Coverage của sessions, checkout events, confirmed bookings và support tickets.
- Unique key constraints, fan-out joins, drift của metric definition.
- Backfill count và chênh snapshot provisional/final.
- Thời gian tải trang và lỗi truy vấn theo từng người dùng.
- Quyền truy cập, access failures và export logs phù hợp.
- Tỷ lệ tasks bị bỏ dở do người dùng không tìm ra thông tin.
- Alert noise và số investigation tickets trùng nhau.

Khi các chỉ tiêu chất lượng thất bại, hệ thống nên **làm rõ không đủ dữ liệu**, không tiếp tục vẽ đường trend với giá trị 0 hoặc mang dữ liệu tuần cũ sang tuần mới mà không ghi nhãn.

### 14.6. Dashboard không tự chứng minh tác động nhân quả

Nếu sau khi ra dashboard, overdue rate giảm từ 30% xuống 15% trong một kỳ tiếp theo, chưa thể tự nói **dashboard gây ra cải thiện** vì có thể:

- Nhân sự và lịch phân ca thay đổi cùng lúc.
- Số ticket/mức độ khó khác nhau.
- Hệ thống hỗ trợ hoặc định nghĩa “đúng hạn” thay đổi.
- Các đội vốn đã cải tiến trước khi dashboard xuất hiện.

Muốn đánh giá tác động thực, có thể thử **phân phối dashboard theo giai đoạn**, nhóm đối chứng hợp lý, hoặc so quy trình trước/sau có kiểm soát confounding; cân nhắc spillovers khi các nhóm chia sẻ người/nguồn lực. **Chỉ sử dụng thiết kế thí nghiệm/quasi-experiment khi có quyền và đủ cơ sở nghiệp vụ.**

### 14.7. Decision log để kết nối số liệu với hành động

| Trường | Ví dụ |
|---|---|
| `decision_id` | `G-01-2026-W4-web` |
| `decision_owner` | Growth/Product Lead |
| `observed_at` | Ngày họp sau snapshot |
| `data_snapshot_as_of` | 12/10/2026 00:00+07 |
| `metric_version` | `checkout_completion_rate_v1` |
| `evidence` | 66/180=36,67%; web W1=50% |
| `condition_met` | Completion<45%, starts≥100, quality PASS |
| `decision` | Yêu cầu điều tra funnel |
| `action_owner` | QA/Engineering được phân công |
| `deadline` | Do owner điền theo lịch thực |
| `review_date` | Ngày đối chiếu điều tra/tuần tiếp theo |
| `outcome` | Chỉ ghi sau khi kiểm chứng |

**Đây là ví dụ mẫu log, không phải quyết định có thật đã được đưa ra.** Decision log giúp tránh vòng lặp “xem biểu đồ tuần này rồi quên hành động tuần trước”.

### 14.8. Chính sách báo cáo khi dữ liệu chưa đủ

Khi một stakeholder hỏi “nên tăng ngân sách không?” nhưng dashboard mới có sessions, bookings, cancellations và SLA, đáp án đúng là:

> “Số liệu hiện tại cho thấy retained booking growth kém hơn sessions growth và các guardrails chất lượng xấu đi. Điều này hỗ trợ **ưu tiên kiểm tra chất lượng và bổ sung business economics**. Chưa đủ để lượng hóa ROI hay kết luận nên tăng/cắt ngân sách.”

Phần **dữ liệu cần bổ sung** có thể gồm spend, CAC, verified revenue, margin, hoàn tiền/chi phí xử lý, churn, customer acquisition mix và effects của rollout — **không tự tạo số giả trong báo cáo thật**.

## 15. Các sai lầm thường gặp khi xác định đối tượng và quyết định dashboard

| Sai lầm | Hậu quả đối với quyết định | Cách làm đúng |
|---|---|---|
| Hỏi “muốn có chart gì?” trước khi hỏi người dùng phải quyết gì | Dashboard đẹp nhưng không hành động được | Interview theo decision, choices, owner và deadline |
| Đồng nhất người xem với người ra quyết định | Giao hành động cho người không có quyền | Ghi decision rights và action owner |
| Không xác định ai sở hữu một metric | Tranh cãi định nghĩa | Chỉ định metric owner và version |
| Cho tất cả người dùng một trang giống hệt | Executive quá tải, Ops thiếu queue | Chung semantic layer, khác decision views |
| Chọn KPI theo khả năng kéo dữ liệu dễ nhất | Thiếu outcome/guardrails quan trọng | Đi từ decision tới metric contract |
| Trang chỉ có sessions tăng | Che cancellation và chất lượng retained | Outcome proxy kèm quality guardrails |
| Gọi confirmed bookings là “doanh thu” | Ra quyết định ngân sách sai | Định nghĩa revenue/net margin riêng |
| Gọi retained sau 7 ngày là lifetime retention | Sai horizon | Tên metric nêu đúng 7-day booking status |
| Lấy average của tỷ lệ các kênh | KPI gộp sai do mẫu số khác | `SUM(num)/SUM(den)` |
| Lấy 192/460 là “% người dùng thanh toán” | Mẫu số là checkout starts, không phải users | Ghi đơn vị và grain rõ |
| Trộn sessions và support tickets trong một mẫu số | Không cùng population | Chọn denominator theo ticket/booking contract |
| Không xác định confirmation cohort | Cùng booking có thể bị tính tuần khác | Join checkout→booking có quy tắc attribution |
| Đếm cancellation theo tuần hủy nhưng chia booking xác nhận của tuần đó | Trộn hai cohort khác nhau | Gán cancellation về confirmation cohort |
| So cancellation W4 khi chưa đủ 7 ngày | Underestimate rate | Label maturity và FINAL/provisional |
| Gọi số late tickets của cohort là số đang backlog | Ra lịch xử lý sai | Dùng open queue source riêng |
| Không hiện snapshot as-of | Người xem tưởng dữ liệu realtime | Kèm as-of, freshness và kỳ |
| Coi 0, NULL, missing và stale giống nhau | “0 lỗi” giả khi pipeline đứt | Phân biệt trạng thái và dừng decision policy |
| Lọc web nhưng denominator vẫn toàn hệ thống | Sai conversion | Filter cùng cohort ở numerator/denominator |
| Hiển thị % mà không có counts | Hiểu sai độ tin cậy ở mẫu nhỏ | Kèm `n` và raw counts |
| Ngưỡng không xác định dấu `<` hay `≤` | Flag tùy người đọc | Định nghĩa toán học và test tại ranh giới |
| Dùng 45% rule như chuẩn phổ quát | False alerts hoặc miss | Chọn từ baseline/cost/owner approval |
| Có alert mà không có người xử lý | Alert fatigue | Owner, action, deadline, escalation |
| Nhiều flags = nhiều sự cố độc lập | Nhân workload | Gộp theo case/root cause sau khi kiểm |
| Chart vẽ màu đỏ mà không giải thích | Người xem suy causal incident | Tooltip/label giải thích điều kiện |
| Dashboard hỗ trợ phát hiện rồi tự động dừng campaign | Vượt quyền, gây thiệt hại | Điều tra/QA và phê duyệt theo policy |
| Dùng static cohort late để phân công ca hiện tại | Không có queue state | Link đến work queue realtime được phân quyền |
| Chỉ xem số lượt mở dashboard | Đo sai thành công | Test task completion và decision quality |
| Không kiểm performance trên thiết bị người dùng | Ops không đọc được khi trực | Usability test trên thiết bị/role thực |
| Không hỗ trợ dùng bàn phím/độ tương phản | Người dùng bị loại khỏi quy trình | Accessibility từ đầu |
| Cho Executive thấy danh sách ticket có PII | Lộ dữ liệu không cần thiết | Aggregate + row-level access control |
| Ẩn raw columns trong UI nhưng API vẫn gửi | Vi phạm privacy | Bảo vệ ở query/API layer |
| Dữ liệu đổ vào cache nhưng không ghi phiên bản | Không audit backfill | Snapshot/version và metric lineage |
| Sửa định nghĩa KPI âm thầm | Lịch sử không so sánh được | Change log, approval và backfill notes |
| Coi trend xấu là bằng chứng release gây ra | Bỏ qua confounding | Điều tra, thí nghiệm/quasi-experiment khi cần |
| Tin rằng dashboard tối ưu ngân sách từ sessions/booking count | Thiếu spend/CAC/margin | Báo data gaps và giới hạn quyết định |
| Dashboard chứa mọi drill-down ngay đầu | Cognitive overload | Decision overview → diagnostics → workbench |
| Không có “no-action reason” | Không biết ai đã xem/đã quyết | Decision log ghi hành động hoặc lý do không làm |
| Cứ số giảm là sửa giao diện | Hành động không có giả thuyết | Kiểm nguồn data, cohort, seasonality trước |
| Không đo hậu quả của quyết định | Không cải tiến được workflow | Review outcomes và guardrails |
| Tối ưu threshold bằng final test | Hiệu quả bị lạc quan | Validation để chọn, holdout thời gian để kiểm |
| Thay dashboard rồi coi KPI cải thiện là causal impact | Can thiệp khác cùng diễn ra | Thiết kế evaluation có nhóm/điều kiện thích hợp |

### 15.1. Tín hiệu tốt chưa tự tạo khuyến nghị kinh tế

Nhìn W4: sessions **2.600**, confirmed **192**, retained sau 7d **146**, cancellations **46**, overdue **36**. Những con số đó đủ để đề xuất **kiểm tra chất lượng funnel và hỗ trợ**. Chúng chưa đủ để tính:

- Doanh thu thuần từng booking, vì thiếu giá và hoàn tiền.
- CAC/marketing ROI, vì thiếu chi phí thu hút và attribution.
- Lợi nhuận biên, vì thiếu biến phí và phí giao dịch.
- Giá trị việc bổ sung nhân sự, vì thiếu review minutes, ca, backlog hiện tại.
- Tác động của thay đổi sản phẩm, vì thiếu thiết kế causal.

**Một dashboard hữu ích có thể trả lời “chưa đủ để quyết ngân sách, nhưng biết phải lấy dữ liệu nào tiếp”.** Đó là cách hỗ trợ quyết định có trách nhiệm.

### 15.2. Khi hai stakeholder muốn hai số khác nhau

Ví dụ Growth hỏi completion của **checkout starts**; Finance hỏi “bao nhiêu booking sau hủy”. Không nên cố gọi hai metric cùng tên “conversion”. Cần:

- `checkout_completion_rate_v1`: `confirmed/checkout starts`.
- `retained_booking_rate_7d_v1`: `(confirmed-cancelled7d)/confirmed` nếu cần xác suất giữ booking, hoặc `retained/sessions` nếu cần yield trên phiên — **hai mẫu số khác nhau**.
- Công bố hai metric ở đúng decision context và nối từ semantic layer có cùng source facts.

**Metric dictionary giúp nhiều vai trò cùng đúng**, không phải ép tất cả dùng một mẫu số sai mục đích.

### 15.3. Khi một stakeholder không sử dụng dashboard

Không nên kết luận người đó “chống dữ liệu”. Có thể:

- Quyết định được đưa ra vào **thời điểm trước khi số liệu refresh**.
- Người đó không có quyền làm gì sau khi thấy KPI.
- Những chỉ số quan trọng không đủ tin cậy.
- Dashboard yêu cầu quá nhiều thao tác để giải một câu hỏi.
- Hành động thực xảy ra trong hệ thống ticket/CRM khác.
- Người đó đã có nguồn thông tin tốt hơn.

Phản ứng phù hợp là **nghiên cứu workflow**, không tự thêm chart hoặc ép đăng nhập theo KPI adoption.

## 16. Bài tập tự luyện

**Bài 3–13** sử dụng duy nhất **tám hàng synthetic** của mục 4. Những tình huống policy bổ sung trong **bài 14–19** là bài tập phương pháp, **không thay đổi số liệu gốc**. Hãy tự trả lời trước khi mở phần giải, vì việc xác định đúng **người ra quyết định và hành động** quan trọng không kém phép chia KPI.

### Bài 1 — Phân biệt người xem và người ra quyết định

Đội Growth xem tỷ lệ hoàn tất checkout; Ops cần phân tuyến các ticket quá SLA; lãnh đạo quyết ưu tiên nguồn lực. Viết một câu quyết định mà **mỗi vai trò** có thể cần hỗ trợ và một ví dụ quyết định họ **chưa được phép hoặc chưa đủ dữ liệu** để đưa ra chỉ từ dashboard.

### Bài 2 — Chuyển yêu cầu mơ hồ thành decision card

Stakeholder nói “Tôi muốn dashboard cho biết doanh nghiệp đang tăng trưởng tốt không”. Đề xuất tối thiểu **tám trường** trong decision card, bao gồm owner, quyết định, thời gian, metric/outcome, guardrail, hành động, ranh giới bằng chứng và cách kiểm kết quả.

### Bài 3 — Tổng hợp số đếm

Từ tám hàng dữ liệu, tính tổng `sessions`, `checkout_starts`, `confirmed_bookings`, `cancelled_7d`, `retained_7d`, `support_tickets` và `late_tickets_24h` của **toàn bốn tuần**. Kiểm công thức retained.

### Bài 4 — Chọn mẫu số cho ba câu hỏi

Tính W4 **checkout completion**, **confirmed booking/session** và **cancellation 7 ngày** của toàn hệ thống. Chỉ ra ba mẫu số khác nhau và vì sao không thể gọi cả ba cùng tên “conversion”.

### Bài 5 — Phát hiện lỗi average(rate)

W4 app có 126 confirmed trên 280 starts, web có 66 confirmed trên 180 starts. Tính:

- Trung bình số học của hai tỷ lệ.
- Tỷ lệ toàn hệ thống đúng.
- Độ chênh **điểm phần trăm**.

Vì sao dashboard không được dùng trung bình tỷ lệ các kênh?

### Bài 6 — Growth cần điều tra kênh nào?

Tính checkout completion **W1 và W4 riêng ở app/web**; tính chênh pp. Kênh nào có mức giảm lớn hơn? Từ số liệu này có thể khẳng định nguyên nhân lỗi ở payment gateway không?

### Bài 7 — Leading signal không đủ để kết luận outcome

Tính **checkout start rate = starts/sessions** ở W1 và W4. So thay đổi của nó với **checkout completion = confirmed/starts**. Vì sao một dashboard Growth chỉ có sessions/starts có thể bỏ lỡ điểm nghẽn cuối funnel?

### Bài 8 — Rule Growth với dấu so sánh nghiêm ngặt

Cho policy giả định `checkout_completion<45\%` và `checkout_starts≥100`, áp cho mọi channel-week. Có bao nhiêu flags? Tuần và kênh nào flag? Vì sao W3/app và W4/app không flag?

### Bài 9 — Cancellation qua tuần

Tính cancellation rate toàn hệ thống ở W1 và W4; tính chênh pp. Riêng W4/app và W4/web có tỷ lệ bao nhiêu, kênh nào cao hơn?

### Bài 10 — Ops cancellation rule

Cho rule `cancellation_rate>20\%` và `confirmed≥50`, áp trên từng channel-week. Liệt kê flags. Tại sao W3/web với 14/70 không được tính flag?

### Bài 11 — Overdue khác open backlog

Ở W4, app có 20/65 ticket late, web 16/55; hãy tính hai tỷ lệ, tỷ lệ tổng và áp rule `overdue>25\%` với `support≥30`. Có thể kết luận **36 ticket đang mở và cần phân công ngay** không? Muốn biết open overdue backlog cần trường nào?

### Bài 12 — Executive quality-adjusted growth

So W1 và W4:

- Tốc độ tăng sessions.
- Tốc độ tăng confirmed bookings.
- Tốc độ tăng retained after 7d.
- Retained/session tại mỗi kỳ và chênh pp.

Viết một câu kết luận mô tả và một câu cảnh báo suy luận tài chính.

### Bài 13 — Nhiều flags có phải nhiều sự cố?

Theo rule Growth, cancellation và SLA, tổng số rule matches ở tám hàng là bao nhiêu? Có bao nhiêu **channel-week rows** được gắn ít nhất một flag? Có thể suy số sự cố độc lập đã xác nhận không?

### Bài 14 — Maturity và snapshot

W4 kéo dài từ 28/09/2026 đến hết 04/10/2026 (+07), cancellation được tính trong 7 ngày sau xác nhận. Nếu dashboard được chụp vào **05/10/2026 00:00+07**, có nên xem cancellation W4 như final không? Nếu không, cần hiển thị gì?

### Bài 15 — Không có mẫu số khác 0

Giả sử một channel-week không có checkout starts và không có confirmed booking. Giá trị `confirmed/starts` nên hiển thị bằng **0%**, **100%** hay **không xác định**? Vì sao policy alert không nên coi nó là conversion thấp?

### Bài 16 — Cùng metric, khác quyết định

Vì sao Executive, Growth và Ops có thể dùng cùng một semantic layer nhưng cần **ba trang khác nhau**? Đề xuất trên mỗi trang **một metric chính, một guardrail, một action path**.

### Bài 17 — Thiết kế phân quyền

Executive yêu cầu xuất danh sách phiếu hỗ trợ có số điện thoại khách để “xem chi tiết”; Operations được phép xử lý case trong công cụ support. Thiết kế luồng drill-down nào phù hợp hơn và vì sao **ẩn cột trong frontend** chưa đủ bảo vệ dữ liệu?

### Bài 18 — Viết acceptance criteria

Viết một kiểm thử Given/When/Then cho W4/web:

- Numerator, denominator, tỷ lệ.
- Ngưỡng Growth.
- Trạng thái quality/maturity.
- Hành động hợp lệ và hành động bị cấm.

### Bài 19 — Đánh giá dashboard thành công

Một dashboard có lượng page views tăng gấp ba lần sau khi ra mắt. Có thể kết luận nó giúp quyết định tốt hơn không? Đề xuất ít nhất **bốn thước đo** về công việc/định nghĩa/độ tin cậy và một thiết kế đánh giá thận trọng hơn.

### Bài 20 — Executive memo ngắn

Viết **8–10 câu** cho lãnh đạo từ bộ dữ liệu toy, có sessions, confirmed, retained after 7d, cancellation và overdue; chỉ ra điều Growth/Ops cần điều tra, thông tin còn thiếu để quyết ngân sách và hạn chế causal inference. **Không bịa thêm chi phí marketing, revenue hoặc kết quả thử nghiệm chưa có.**

## 17. Đáp án và phương pháp tự đối chiếu

<details>
<summary>Mở lời giải sau khi tự làm và kiểm tra lựa chọn của mình</summary>

**Bài 1 — Phân vai quyết định.** Growth cần quyết định **có mở điều tra checkout web** khi completion giảm và dữ liệu đủ tin không; không được tự kết luận payment gateway gây lỗi hoặc dừng chiến dịch chỉ vì dashboard báo đỏ. Ops cần quyết định **triage cancellation và kiểm queue hỗ trợ hiện tại** ở đâu; không thể tính số nhân sự bổ sung từ số late tickets trong cohort khi thiếu workload theo ca. Executive cần quyết định **yêu cầu Growth/Ops kiểm chất lượng tăng trưởng và bổ sung economics** trước họp phân bổ ưu tiên; chưa đủ dữ liệu ROI để tăng/cắt ngân sách. Một vai trò “xem chỉ số” chỉ có nghĩa khi có thẩm quyền hoặc escalation path rõ.

**Bài 2 — Decision card.** Ví dụ một card đúng: (1) `decision_id` “điều tra quality-adjusted growth”; (2) owner là executive phụ trách quyết ưu tiên; (3) cadence họp tuần và deadline; (4) lựa chọn **tiếp tục kế hoạch / yêu cầu điều tra / trì hoãn quyết định ngân sách**; (5) metric chính là retained bookings after 7d với cohort và as-of; (6) diagnostics sessions, confirmed, checkout completion; (7) guardrails cancellations và overdue response; (8) ngưỡng/evidence trigger được owner phê duyệt; (9) dữ liệu chưa có: spend/CAC/margin; (10) hành động giao Growth/Ops xác minh; (11) ngày xem lại, outcome và action owner; (12) quy tắc phân quyền và data-quality gate. Không chọn “revenue tăng” khi dữ liệu chỉ có số booking.

**Bài 3 — Tổng số đếm.** Cộng tám hàng:

\[
\begin{aligned}
\text{Sessions}&=1.800+2.000+2.200+2.600=\boxed{8.600},\\
\text{Checkout starts}&=320+355+390+460=\boxed{1.525},\\
\text{Confirmed}&=160+173+178+192=\boxed{703},\\
\text{Cancelled 7d}&=16+20+32+46=\boxed{114},\\
\text{Retained 7d}&=703-114=\boxed{589},\\
\text{Support tickets}&=70+80+90+120=\boxed{360},\\
\text{Late >24h}&=7+9+20+36=\boxed{72}.
\end{aligned}
\]

Các tổng được tính trên **đúng tám channel-week rows**; retained không phải một bảng nhập độc lập trong toy mà được dẫn xuất từ confirmed minus cancellations thuộc cùng cohort.

**Bài 4 — Ba mẫu số.** W4 toàn hệ thống:

\[
\operatorname{CheckoutCompletion}
=192/460\approx\boxed{41{,}74\%}
\quad(\text{mẫu số 460 starts}).
\]

\[
\operatorname{ConfirmedPerSession}
=192/2.600\approx\boxed{7{,}38\%}
\quad(\text{mẫu số 2.600 sessions}).
\]

\[
\operatorname{Cancellation7d}
=46/192\approx\boxed{23{,}96\%}
\quad(\text{mẫu số 192 confirmed}).
\]

Ba đại lượng trả lời ba câu hỏi khác nhau: hoàn thành checkout, yield trên phiên và xác suất booking xác nhận bị hủy trong bảy ngày. Không gọi cả ba là “conversion” vì người dùng sẽ ra quyết định sai.

**Bài 5 — Trung bình tỷ lệ.** App `126/280=\boxed{45\%}`; web `66/180≈36,67\%`. Average không trọng số:

\[
\frac{45\%+36{,}6667\%}{2}
\approx\boxed{40{,}83\%}.
\]

Tỷ lệ gộp đúng:

\[
\frac{126+66}{280+180}
=\frac{192}{460}
\approx\boxed{41{,}74\%}.
\]

Độ chênh chính xác khoảng **+0,9058 pp** (tỷ lệ đúng trừ average sai), tức làm tròn **+0,91 pp**. Vì app có **280 starts**, web **180 starts**, trọng số đúng không phải 50/50. Phải cộng numerator và denominator trước khi chia.

**Bài 6 — Kênh giảm mạnh hơn.** W1/app `100/200=50\%` và W4/app `126/280=45\%`, giảm **5 pp**. W1/web `60/120=50\%` và W4/web `66/180≈36,67\%`, giảm **13,33 pp**. **Web** giảm nhiều hơn, và thấp hơn app ở W4 khoảng **8,33 pp**. Dữ liệu đủ để đề xuất điều tra web funnel, nhưng không chỉ ra nguồn gốc là payment gateway hay một bản phát hành cụ thể; cần thêm logs, versions, source coverage và thiết kế xác minh.

**Bài 7 — Leading và outcome.** Checkout start rate:

\[
\operatorname{W1}=320/1.800\approx\boxed{17{,}78\%},
\]

\[
\operatorname{W4}=460/2.600\approx\boxed{17{,}69\%}.
\]

Nó chỉ giảm khoảng **0,09 pp**, gần như giữ mức cũ. Nhưng completion từ **50% xuống 41,74%**, giảm **8,26 pp**. Vì vậy số starts tăng `320→460` không chứng minh phần cuối funnel cải thiện; cần hai bước cùng mẫu số và guardrail chất lượng.

**Bài 8 — Rule Growth.** Áp `completion<45\%` và `starts≥100`:

- **W4/web**: `66/180≈36,67\%<45\%`, starts 180 → **flag**.
- **W3/app**: `108/240=45\%`, không thỏa dấu `<` → **không flag**.
- **W4/app**: `126/280=45\%`, cũng **không flag**.
- Các hàng khác ≥45% hoặc cao hơn.

Vậy có đúng **1 flag Growth** ở **W4/web**. Một hệ thống tốt phải kiểm thử **giá trị đúng ranh giới 45%** để tránh sai chính sách do dùng `≤` thay `<`.

**Bài 9 — Cancellation.** W1 `16/160=\boxed{10\%}`; W4 `46/192≈\boxed{23,96\%}`, chênh **+13,96 pp**. Ở W4/app `28/126≈\boxed{22,22\%}`; W4/web `18/66≈\boxed{27,27\%}`. Web cao hơn app khoảng **5,05 pp**. Đây là hủy **trong bảy ngày sau xác nhận**, chưa xác định nguyên nhân hoặc chi phí hủy.

**Bài 10 — Rule Ops cancellation.** Với `cancel_rate>20\%` và `confirmed≥50`, **W4/app** (`28/126≈22,22%`) và **W4/web** (`18/66≈27,27%`) flag. **W3/web** `14/70=20\%` đúng bằng ngưỡng, không thỏa `>20\%`. Các hàng khác không vượt; có **2 cancellation flags**.

**Bài 11 — SLA versus backlog.** W4/app `20/65≈\boxed{30,77\%}`, W4/web `16/55≈\boxed{29,09\%}`; tổng `(20+16)/(65+55)=36/120=\boxed{30\%}`. Cả hai kênh có support≥30 và rate>25%, nên có **2 SLA flags**. Số `36` là số **ticket thuộc cohort W4 đã vi phạm thời gian phản hồi đầu tiên**, có thể đã được xử lý sau đó. Không suy `36` đang nằm trong backlog. Muốn biết queue hiện tại cần `ticket_state, opened_at, first_response_at, assigned_team, now_at, SLA policy` và quyền truy cập case-level.

**Bài 12 — Executive quality-adjusted growth.**

\[
\text{Session growth}
=(2.600-1.800)/1.800
\approx\boxed{44{,}44\%}.
\]

\[
\text{Confirmed growth}
=(192-160)/160
=\boxed{20\%}.
\]

\[
\text{Retained growth}
=(146-144)/144
\approx\boxed{1{,}39\%}.
\]

W1 retained/session `144/1.800=\boxed{8\%}`; W4 `146/2.600≈\boxed{5,62\%}`; giảm khoảng **2,38 pp**. Câu mô tả: **“Đầu vào và số booking xác nhận tăng nhưng lượng booking giữ lại trong bảy ngày hầu như không tăng, trong khi guardrails hủy và SLA xấu đi.”** Câu cảnh báo: **“Chưa đủ số liệu spend, revenue/margin, lý do hủy hoặc thiết kế nhân quả để quyết phải tăng hay cắt ngân sách.”**

**Bài 13 — Flags không phải incidents.** Growth **1** flag (W4/web); cancellation **2** (W4/app và web); SLA **2** (W4/app và web). Tổng **5 rule matches**. Có **2 distinct channel-week rows** mang ít nhất một flag, là **W4/app và W4/web**. Không suy “5 sự cố độc lập”: cùng root cause có thể ảnh hưởng hai kênh và nhiều metrics, hoặc các biến động không có lỗi thực; cần điều tra.

**Bài 14 — Nhãn chưa mature.** W4 kết thúc ngày 04/10/2026 tại +07, booking xác nhận gần hết tuần có thể bị hủy **trong bảy ngày tiếp theo**, đến 11/10/2026. Snapshot **05/10/2026 00:00+07** là quá sớm để gọi cancellation W4 **FINAL**. Phải đánh dấu **PROVISIONAL / incomplete 7-day window**, ghi as-of, không so ngang với tuần đã mature một cách không điều chỉnh; hoặc chỉ hiển thị cohort đã đủ tuổi. Nếu dùng mô hình ước lượng sớm, công bố phương pháp và uncertainty riêng.

**Bài 15 — Denominator 0.** `0/0` **không xác định**; hiển thị “N/A — 0 starts”, không ghi 0% hay 100%. Một policy `completion<45\%` có minimum starts≥100 nên không nên flag nhóm không có cơ hội checkout. Hệ thống cần phân biệt **không có traffic** với **có traffic nhưng không có confirmed**, hai tình huống ra quyết định khác nhau.

**Bài 16 — Chung nguồn, khác nhiệm vụ.** Executive dùng outcome **retained bookings 7d**, guardrail **cancellation 7d**, action **yêu cầu điều tra và bổ sung economics**. Growth dùng **checkout completion**, guardrail **payment event quality/cancellation**, action **mở investigation về web funnel**. Ops dùng **SLA overdue/24h** hoặc cancellation, guardrail **queue age/service quality**, action **triage được phân quyền trên work queue thực**. Dùng chung canonical events và metric dictionary nhưng bày từng view theo **decision frequency, owner, access và hành động**.

**Bài 17 — Phân quyền.** Executive nên có số **tổng hợp và xu hướng**, có thể click sang investigation summary đã ẩn danh, không mặc định xuất số điện thoại từng khách. Ops được phân quyền có thể click qua **công cụ support** để xử lý case, nơi kiểm soát role, truy cập, audit và cần-thiết-để-biết. **Ẩn cột frontend không đủ** nếu API vẫn truyền PII xuống máy người dùng; phân quyền phải có ở data API/query và export layer, với data minimization.

**Bài 18 — Acceptance criteria.** Ví dụ:

```text
Given:
  Snapshot W4 FINAL/PASS lúc 12/10/2026 00:00+07;
  channel=web; confirmed=66, starts=180.

When:
  Growth Lead xem KPI và rule weekly.

Then:
  Hiển thị 66/180 = 36.67%;
  Flag TRUE vì 36.67%<45% và 180>=100;
  Gắn Growth owner + đường tạo investigation ticket;
  Không tự gán nguyên nhân payment failure;
  Không thay chiến dịch hoặc ngân sách tự động;
  Cho xem metric definition và snapshot/as-of.
```

Nếu quality FAIL hoặc snapshot chưa mature, phải hiển thị đúng trạng thái và áp policy xử lý dữ liệu chưa tin cậy thay vì tự tạo alert khẳng định vấn đề.

**Bài 19 — Đo dashboard thành công.** Page views tăng gấp ba **không đủ**. Nên đo: (1) tỷ lệ người dùng giải đúng decision tasks; (2) thời gian chốt quyết định/tiếp nhận điều tra; (3) số diễn giải sai mẫu số/trạng thái dữ liệu; (4) độ nhất quán quyết định giữa người được cấp quyền; (5) tỷ lệ flags được triage đúng và ghi no-action reason; (6) độ tin cậy metric/quality incidents; (7) usability/accessibility. Có thể đánh giá **trước/sau trên cùng bộ nhiệm vụ** hoặc triển khai theo nhóm/giai đoạn phù hợp rồi so thời gian/độ chính xác, kiểm độ khó nhiệm vụ và confounding; không tự nhận causal impact từ adoption.

**Bài 20 — Ví dụ memo 9 câu.** “Báo cáo này sử dụng **bốn tuần dữ liệu giả định** của hai kênh app/web và chỉ xét các cohort đã trưởng thành tại snapshot ngày 12/10/2026. Sessions tăng từ **1.800 ở W1 lên 2.600 ở W4 (+44,44%)**, còn confirmed bookings tăng từ **160 lên 192 (+20%)**. Tuy nhiên, retained bookings sau bảy ngày chỉ thay đổi **144→146 (+1,39%)**, làm retained/session giảm từ **8% xuống khoảng 5,62%**. Cùng thời gian, cancellation 7 ngày tăng **10%→23,96%**, còn first-response overdue tăng **10%→30%**. Growth nên ưu tiên **điều tra web checkout** vì completion W4/web **66/180=36,67%**, thấp hơn W1/web **50%** và dưới ngưỡng điều tra minh họa. Operations cần kiểm cancellation và SLA của **cả app và web**, nhưng số late tickets của cohort không phải số backlog hiện tại. Các ngưỡng ở đây chỉ là policy học tập, cần business owner duyệt và kiểm nguồn dữ liệu trước khi gửi alerts thật. Dashboard hiện chưa có **marketing spend, CAC, net revenue, margin, staffing và root-cause evidence**, nên chưa đủ để quyết ngân sách hoặc nhân sự. Những biến động quan sát không chứng minh một bản phát hành hay chiến dịch là nguyên nhân; cần điều tra, đối soát hệ thống và thiết kế nghiên cứu phù hợp trước khi kết luận.”

</details>

## Checklist cuối bài: dashboard đã thực sự hỗ trợ quyết định chưa?

### A. Đối tượng và quyền quyết định

- [ ] Có tên **decision owner**, **action owner**, người sở hữu metric và data steward.
- [ ] Đã nói rõ **người xem khác với người có quyền ra quyết định**.
- [ ] Đã ghi **tình huống** khiến người dùng mở trang, không chỉ “xem KPI”.
- [ ] Có **decision cadence**, deadline và thời gian dữ liệu cần sẵn sàng.
- [ ] Có các phương án hợp lệ: hành động, điều tra, hoãn, escalate hoặc không làm gì có lý do.
- [ ] Không vượt phân quyền: analyst không tự được dừng campaign/điều chỉnh nhân sự.
- [ ] Đã kiểm thiết bị và attention budget của người ra quyết định thực tế.
- [ ] Các nhóm Executive/Growth/Ops có **view theo nhiệm vụ**, không phải ba bản sao của một trang chung.

### B. Metric và ngữ cảnh

- [ ] Có metric contract: **tử số, mẫu số, grain, attribution, time basis, filters, owner, version**.
- [ ] Có mẫu số đi cùng tỷ lệ, không chỉ số phần trăm đã làm tròn.
- [ ] Tỷ lệ tổng tính bằng **SUM(numerator)/SUM(denominator)**, không lấy average của các tỷ lệ.
- [ ] Mỗi tỷ lệ dùng cùng cohort/phạm vi ở numerator và denominator.
- [ ] Gross confirmation khác retained after 7d; retained booking khác net revenue.
- [ ] Late first response theo cohort khác open overdue queue tại thời điểm hiện tại.
- [ ] Đã phân biệt **leading signal, outcome và guardrail**, không chọn chỉ số làm đẹp câu chuyện.
- [ ] Có benchmark phù hợp và giải thích chọn khoảng thời gian so sánh.
- [ ] Có breakdown theo nhóm/tuần khi nó giúp định hướng chẩn đoán.
- [ ] Denominator 0 được hiển thị **không xác định**, không thành 0% giả.

### C. Độ tin cậy và thời điểm

- [ ] Snapshot `as_of_at` và timezone được hiển thị, không mập mờ là real time.
- [ ] Có `FINAL, PROVISIONAL, STALE, FAILED QUALITY, NO DATA` và cách xử lý khác nhau.
- [ ] Cancellation trong 7 ngày chỉ FINAL khi booking cohort đủ thời gian quan sát.
- [ ] Support late 24h chỉ đánh giá khi ticket đủ tuổi và policy first response rõ.
- [ ] Không so một tuần provisional với tuần final mà không giải thích.
- [ ] Đã kiểm unique business keys, join fan-out, event coverage, backfill và freshness.
- [ ] Một metric thay definition có version/changelog, không âm thầm sửa lịch sử.
- [ ] Alert policy chỉ chạy khi dữ liệu đạt quality/maturity gate phù hợp.

### D. Actionability và governance

- [ ] Mỗi flagged KPI có **hành động được phép**, người xử lý và deadline.
- [ ] Threshold định nghĩa rõ `<, ≤, >, ≥`, minimum sample và owner phê duyệt.
- [ ] Có test ở điểm đúng bằng ngưỡng để tránh flag sai.
- [ ] Nhiều rule matches không bị báo thành nhiều incidents độc lập.
- [ ] Có decision log cho hành động **hoặc lý do chưa hành động**.
- [ ] Có đường drill-down phù hợp, không xuất PII ra trang điều hành tổng hợp.
- [ ] Hạn chế truy cập thực thi ở API/data layer, không chỉ ẩn cột frontend.
- [ ] Có fallback và cơ chế ngừng/giải thích khi nguồn dữ liệu mất tin cậy.
- [ ] Không tuyên bố causality từ dashboard observational trend.
- [ ] Không tự ra quyết định ngân sách nếu thiếu spend/CAC/margin/economics.

### E. Kiểm toán ca giả định

- [ ] Đã xác nhận **8 hàng = 4 tuần × 2 kênh**.
- [ ] Tổng `sessions=8.600`, `checkout_starts=1.525`, `confirmed=703`.
- [ ] Tổng `cancelled_7d=114`, `retained_7d=589`.
- [ ] Tổng `support_tickets=360`, `late_tickets_24h=72`.
- [ ] W1 tổng `confirmed=160`, `starts=320` → completion **50%**.
- [ ] W4 tổng `confirmed=192`, `starts=460` → completion **≈41,74%**.
- [ ] W4 app completion **126/280=45%**, web **66/180≈36,67%**.
- [ ] Average sai hai kênh W4 **≈40,83%**, khác tỷ lệ tổng **≈41,74%**.
- [ ] W4 cancellation **46/192≈23,96%**, W1 **16/160=10%**.
- [ ] W4 overdue **36/120=30%**, W1 **7/70=10%**.
- [ ] W4 retained after 7d **146**, W1 **144**.
- [ ] Sessions W1→W4 **+44,44%**, confirmed **+20%**, retained **+1,39%**.
- [ ] Retained/session W1 **8%**, W4 **≈5,62%**.
- [ ] Growth rule minh họa có **1 flag W4/web**.
- [ ] Cancellation rule có **2 flags W4/app, W4/web**.
- [ ] SLA rule có **2 flags W4/app, W4/web**.
- [ ] Tổng **5 rule matches**, nhưng chỉ **2 channel-week rows** có flag bất kỳ.
- [ ] Mọi số liệu đều được ghi rõ là **synthetic**, không gán cho công ty hoặc khách hàng thật.

### F. Đo chất lượng dashboard sau phát hành

- [ ] Có ít nhất một usability task trực tiếp gắn với quyết định của từng persona.
- [ ] Đo **task correctness, time-to-decision, misinterpretation, triage và user trust**, không chỉ page views.
- [ ] Các chart dùng nhãn, contrast và nội dung đủ rõ trên thiết bị của người dùng.
- [ ] Có monitoring pipeline freshness, data quality, permissions và dashboard errors.
- [ ] Có kế hoạch shadow-mode cho rule mới khi chưa biết false-alert burden.
- [ ] Có lịch xem lại decision cards, threshold, nguồn và metric versions.
- [ ] Đã phân biệt **hoàn tất bản thảo Knowledge tại STEP 4** với **Content QA chuyên môn STEP 6 chưa thực hiện**.

## Ghi nhớ

**Bắt đầu thiết kế dashboard từ người ra quyết định và hành động được phép, không bắt đầu từ danh sách chart.** Trong tình huống giả định **4 tuần × 2 kênh**, sessions tăng từ **1.800 lên 2.600 (+44,44%)**, confirmed bookings tăng **160→192 (+20%)**, nhưng retained bookings sau 7 ngày chỉ tăng **144→146 (+1,39%)**. Đồng thời checkout completion giảm **50%→41,74%**, cancellation tăng **10%→23,96%** và tỷ lệ support tickets trễ phản hồi tăng **10%→30%**. Vì vậy **Growth** cần một dashboard chỉ ra **web checkout W4** cần kiểm tra; **Operations** cần tỷ lệ hủy, SLA và đường tới **work queue hiện tại** được phân quyền; **Executive** cần biết outcome chất lượng tăng trưởng và ai chịu trách nhiệm điều tra trước khi chọn ưu tiên nguồn lực. Cả ba dùng **cùng định nghĩa metric, snapshot, chất lượng và phép cộng mẫu số đúng**, nhưng không cần ba màn hình giống nhau. Một decision card tốt có **owner, câu hỏi, ngưỡng được duyệt, mẫu số, guardrail, thời điểm dữ liệu trưởng thành, đường hành động, quyền truy cập và cách kiểm kết quả**. Trong **DATA_ANALYTICS**, một dashboard có giá trị khi **giúp người đúng vai trò đưa ra quyết định đúng hơn, kịp thời hơn, với độ tin cậy và giới hạn được công bố**, chứ không phải khi có nhiều lượt xem hoặc màu sắc bắt mắt.








