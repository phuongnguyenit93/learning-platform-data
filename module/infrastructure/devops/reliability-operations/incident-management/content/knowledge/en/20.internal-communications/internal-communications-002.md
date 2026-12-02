# Chuẩn hóa thông báo mở sự cố với tác động và thời điểm cập nhật tiếp

## Mục tiêu học tập

Sau bài học, người học có thể:
- Viết thông báo mở sự cố nội bộ ngắn gọn, có thể hành động và thống nhất với Incident Command.
- Phân biệt điều đã xác minh, giả thuyết đang điều tra và thông tin chưa biết.
- Mô tả ảnh hưởng theo dịch vụ, hành trình người dùng, khu vực, cohort, thời gian và mức độ gián đoạn.
- Ghi severity theo policy, giải thích impact bằng số liệu có nguồn, phạm vi và timestamp.
- Nêu trạng thái xử lý, mitigation, owner, yêu cầu phối hợp và thời điểm cập nhật tiếp theo.
- Chọn audience/kênh phù hợp; giữ một nguồn thông tin chuẩn.
- Sửa thông tin sai, cập nhật khi scope thay đổi và bàn giao truyền thông khi đổi ca.
- Dùng template, checklist và diễn tập để chuẩn hóa truyền thông trong **DEVOPS_INCIDENT_MANAGEMENT**.

## 1. Vì sao cần chuẩn hóa thông báo mở sự cố?

Khi dịch vụ thanh toán bắt đầu timeout, các nhóm có thể cùng lúc nhận alert, báo cáo từ hỗ trợ khách hàng, dashboard và thông tin từ đối tác. Nếu mỗi người gửi một phiên bản khác nhau, người đọc sẽ không biết sự cố nào đang được điều phối, journey nào bị ảnh hưởng, điều gì đã xác minh, ai đang chỉ huy và khi nào có thông tin tiếp theo.

**Thông báo mở sự cố (incident opening notice)** là thông điệp đầu tiên trong kênh phối hợp nội bộ để xác lập bức tranh chung, khởi động nhịp cập nhật và giúp các nhóm liên quan hành động có tổ chức. Nó không phải postmortem và không cần chờ xác định root cause mới gửi.

Trong module **DEVOPS_INCIDENT_MANAGEMENT**, thông báo mở sự cố phải trả lời năm câu hỏi:

1. **Điều gì đang xảy ra?** Dịch vụ, hành trình và thời điểm phát hiện.
2. **Ai/cái gì bị ảnh hưởng?** Phạm vi, mức độ, bằng chứng và giới hạn hiểu biết.
3. **Đội đang làm gì?** Trạng thái điều tra, mitigation và nhóm chịu trách nhiệm.
4. **Cần ai phối hợp?** Owner, SME, business/security/support hoặc quyết định cần thiết.
5. **Khi nào có tin tiếp?** Thời điểm cụ thể, múi giờ và kênh cập nhật.

> **Nguyên tắc:** Gửi sớm khi đã xác định cần phối hợp; nêu sự kiện đã xác minh, tác động hiện tại, hành động đang diễn ra và thời điểm cập nhật tiếp. Nếu chưa biết nguyên nhân, nói rõ là chưa biết.

### 1.1. Thông báo mở sự cố khác với alert và postmortem

| Loại thông tin | Mục đích | Nội dung chính |
| --- | --- | --- |
| Alert | Báo điều kiện cần kiểm tra | Metric/event, ngưỡng, thời gian, telemetry |
| Incident opening notice | Tạo nhận thức và phối hợp chung | Impact, scope, severity, status, owner, next update |
| Operational update | Cập nhật diễn biến | Delta kể từ bản trước, bằng chứng, quyết định, việc tiếp |
| Stakeholder/customer notice | Giúp đối tượng chịu ảnh hưởng hiểu tình trạng | Tác động, workaround, thời điểm cập nhật |
| Resolution notice | Xác nhận phục hồi trong scope | Bằng chứng, residual và monitoring |
| Postmortem | Học hỏi và cải tiến | Timeline, contributing factors, impact, actions |

Một alert không tự động là incident. Một incident có thể cần nhiều alert. Opening notice được gửi khi Incident Commander hoặc quy trình trực xác định cần điều phối nhiều người/nhóm, có tác động hoặc rủi ro đáng kể.

### 1.2. Ai sở hữu thông báo?

- **Incident Commander (IC):** chịu trách nhiệm về trạng thái, mức độ, quyết định và nhịp cập nhật.
- **Communications/Scribe:** soạn, kiểm tra, gửi và ghi lại bản tin theo hướng dẫn của IC.
- **Technical/Operations Lead:** cung cấp bằng chứng kỹ thuật, scope, mitigation và thay đổi trạng thái.
- **Business/Service Owner:** xác nhận journey, tác động nghiệp vụ, ưu tiên và workaround.
- **Security/Privacy/Legal:** tham gia theo quy trình khi có dữ liệu, bảo mật, pháp lý hoặc nghĩa vụ thông báo.
- **Support/Customer Operations:** cung cấp tín hiệu từ người dùng và chuyển tiếp hướng dẫn đã duyệt.

Trong incident nhỏ, IC có thể trực tiếp gửi. Dù ai soạn, một vai trò phải chịu trách nhiệm duyệt nội dung và giữ nguồn thông tin chuẩn.

## 2. Khi nào gửi thông báo mở sự cố?

### 2.1. Gửi theo nhu cầu điều phối, không đợi đủ nguyên nhân

Có thể cần mở incident khi:
- SLI/SLO hoặc hành trình quan trọng bị suy giảm.
- Dependency làm nhiều dịch vụ hoặc nhóm người dùng bị ảnh hưởng.
- Có nguy cơ data loss, duplicate side effect, security/privacy hoặc correctness.
- Cần nhiều nhóm cùng điều tra hoặc thực hiện mitigation.
- Cần quyết định ưu tiên, thay đổi traffic, tạm dừng công việc hoặc thông báo stakeholder.
- Nguyên nhân chưa rõ nhưng phạm vi/tác động cần phối hợp khẩn cấp.

Không cần chờ root cause. Có thể mở với status INVESTIGATING và ghi “nguyên nhân đang được xác minh”.

### 2.2. Không biến mọi cảnh báo thành incident

Trước khi gửi, xác định:
- Có tác động hoặc rủi ro dịch vụ đủ đáng kể?
- Có cần điều phối vượt quá một người trực?
- Có cần một kênh incident/source of truth?
- Có hành động hoặc quyết định cần người khác biết?

Nếu chỉ là cảnh báo tự hồi phục, không có tác động và không cần phối hợp, xử lý theo quy trình alert/operational event. Nếu tác động chưa rõ nhưng cần điều tra, có thể mở incident với scope thận trọng và cập nhật khi có dữ liệu.

### 2.3. Severity có thể thay đổi

Severity là mức ưu tiên ứng phó theo policy nội bộ. Opening notice cần ghi severity hiện tại, thời điểm phân loại, tác động dẫn tới phân loại và owner có quyền thay đổi severity.

Không dùng severity thay cho mô tả tác động. “SEV2” không cho người đọc biết checkout, login hay batch nào bị ảnh hưởng.

## 3. Thu thập dữ kiện trước khi viết

### 3.1. Bộ dữ kiện tối thiểu

| Trường | Cần xác minh | Ví dụ |
| --- | --- | --- |
| Incident ID | ID chính thức | INC-2026-0412 |
| Thời điểm | Phát hiện, bắt đầu ước tính, cập nhật | 09:12 ICT |
| Service/journey | Dịch vụ hoặc hành trình | Checkout payment API |
| Scope | Region, route, tenant tier, version, job class | Region A, payment authorization |
| Impact | Loại lỗi và ảnh hưởng | Timeout/5xx tăng |
| Magnitude | Count/rate/percentage và denominator | 720/4.000 attempts |
| User/business effect | Hành động nào chậm/thất bại | Payment confirmation chậm |
| Severity/status | Phân loại và trạng thái | SEV2 / INVESTIGATING |
| Evidence | Dashboard, alert, trace, support signal | Link dashboard đã kiểm tra |
| Action | Mitigation và trạng thái | Giảm concurrency worker |
| Owner | IC, technical lead, communications | Role/team theo roster |
| Next update | Thời điểm cập nhật tiếp | 09:35 ICT |

Không phải trường nào cũng cần giá trị chính xác ngay. Nếu chưa có số liệu tin cậy, ghi “đang xác minh” và nêu nguồn sẽ dùng. Không tạo số ước lượng để làm bản tin có vẻ đầy đủ.

### 3.2. Gắn thời điểm và nguồn cho số liệu

Mỗi con số nên trả lời:
- Đo từ khi nào đến khi nào?
- Denominator là gì?
- Phạm vi nào?
- Dữ liệu đã mature hay còn pending?
- Nguồn nào cung cấp?

Ví dụ tốt: “Trong 8 phút gần nhất, 720/4.000 payment attempts tại region A thất bại hoặc timeout theo gateway metric đến 09:20 ICT.”

Ví dụ thiếu: “Khoảng 20% giao dịch bị lỗi.”

Nếu metric đo attempts chứ không phải khách hàng duy nhất, không gọi đó là “20% khách hàng”. Một khách hàng có thể tạo nhiều attempts; timeout cũng chưa chứng minh provider không thực hiện side effect.

### 3.3. Phân biệt fact, hypothesis và unknown

| Nhãn | Ý nghĩa | Cách viết |
| --- | --- | --- |
| **Đã xác minh** | Có bằng chứng từ nguồn đáng tin | “Gateway ghi nhận timeout tăng tại region A.” |
| **Đang điều tra** | Giả thuyết cần kiểm tra | “Đội đang kiểm tra khả năng liên quan tới provider latency.” |
| **Chưa xác định** | Chưa đủ dữ liệu kết luận | “Nguyên nhân gốc chưa được xác nhận.” |
| **Boundary** | Phạm vi đã kiểm tra hoặc chưa kiểm chứng | “Chưa ghi nhận cùng mẫu lỗi ở region B tới 09:20 ICT.” |

Không biến correlation thành causation. Nếu provider latency tăng cùng lúc với timeout, có thể nói hai tín hiệu đang được điều tra cùng nhau; không kết luận provider là nguyên nhân cho tới khi có bằng chứng.

### 3.4. Nói rõ điều chưa biết

Các câu có thể dùng:
- “Nguyên nhân gốc hiện chưa được xác nhận.”
- “Chưa xác định được số lượng người dùng duy nhất bị ảnh hưởng.”
- “Một số payment outcome vẫn đang được đối soát; timeout không đồng nghĩa giao dịch chưa được xử lý.”
- “Phạm vi ngoài region A đang được kiểm tra.”
- “Chưa có ETA khôi phục đáng tin cậy; thời điểm cập nhật tiếp theo là 09:35 ICT.”

Không thay phần chưa biết bằng “dự kiến sớm”, “chắc chắn do deploy” hoặc “không có dữ liệu nào bị mất” nếu chưa kiểm chứng.

## 4. Mô tả tác động rõ ràng và có giới hạn

### 4.1. Dùng cấu trúc scope → symptom → user effect

Một mô tả tác động nên gồm:
1. **Scope:** service, route, region, cohort, version hoặc thời gian.
2. **Symptom:** timeout, 5xx, latency, backlog, data mismatch.
3. **User/business effect:** hành động nào chậm, thất bại hoặc chưa thể xác nhận.
4. **Magnitude:** số liệu, denominator, thời điểm và nguồn.
5. **Boundary:** phần nào chưa bị ảnh hưởng hoặc chưa được xác minh.

Ví dụ:

“Checkout payment API tại region A đang có tỷ lệ timeout tăng. Trong 8 phút tới 09:20 ICT, gateway ghi nhận 720/4.000 attempts timeout hoặc thất bại. Người dùng có thể chưa nhận được xác nhận thanh toán; trạng thái cuối của một số attempts đang được đối soát. Chưa ghi nhận cùng mẫu lỗi ở region B trong dữ liệu hiện có.”

Câu này mô tả tác động mà không khẳng định mọi giao dịch đều thất bại hoặc mọi khách hàng đều bị ảnh hưởng.

### 4.2. Nêu cả chức năng còn hoạt động

Khi hữu ích, ghi:
- Journey nào vẫn hoạt động.
- Region/route nào chưa ghi nhận tác động.
- Workaround nào đã được xác minh.
- Chức năng nào bị giới hạn do mitigation.

Ví dụ: “Trang checkout vẫn truy cập được; một số yêu cầu thanh toán có thể timeout. Không gửi lại payment request nhiều lần khi trạng thái giao dịch trước chưa được xác minh.”

Chỉ nêu điều đã kiểm tra. “Login vẫn hoạt động” cần có nguồn đo hoặc xác nhận; không suy ra từ việc checkout page mở được.

### 4.3. Không trộn impact với root cause

Impact trả lời “điều gì đang xảy ra với dịch vụ/người dùng”. Root cause trả lời “vì sao”. Opening notice cần impact rõ ngay cả khi root cause chưa biết.

Không viết:
- “Do DB lỗi nên 20% khách hàng không thanh toán được” nếu DB chỉ là giả thuyết.
- “Provider đã thu tiền nhưng không phản hồi” nếu chưa đối soát.
- “Không có data loss” nếu chưa kiểm tra nguồn dữ liệu liên quan.

Có thể viết:
- “DB pool wait và provider 429 đang tăng; quan hệ nhân quả chưa được xác nhận.”
- “Payment outcomes đang ở trạng thái chưa rõ; đội đang đối chiếu provider reference.”
- “Chưa phát hiện data mismatch trong scope đã kiểm tra tới thời điểm này.”

### 4.4. Khi tác động chưa thể định lượng

Dùng phạm vi định tính có giới hạn:
- “Một số request trong route X đang timeout.”
- “Queue age đang tăng; số lượng job trễ đang được xác minh.”
- “Một nhóm tenant thuộc tier Y báo lỗi; chưa có denominator đủ tin cậy.”
- “Có khả năng ảnh hưởng tới giao dịch đang chờ xác nhận; đội đang đối soát.”

Nêu rõ thời điểm và kế hoạch lấy số liệu. Cập nhật magnitude khi có denominator đáng tin cậy.

## 5. Severity, status và mức độ chắc chắn

### 5.1. Severity theo policy nội bộ

Tổ chức có thể dùng SEV1–SEV4 hoặc thang khác. Không tự định nghĩa lại thang severity trong từng thông báo. Dùng tiêu chí nội bộ về:
- Mức độ ảnh hưởng tới dịch vụ trọng yếu.
- Số lượng/cohort người dùng.
- Thời gian gián đoạn và business deadline.
- Data correctness, security/privacy và financial risk.
- Khả năng có workaround.
- Phạm vi lan rộng và dependency.

Nếu severity chưa được chốt, ghi “classification in progress” theo quy trình; người nhận vẫn cần biết impact và owner.

### 5.2. Status không đồng nghĩa severity

Các trạng thái tham khảo:
- **INVESTIGATING:** đang xác minh scope, nguyên nhân và tác động.
- **IDENTIFIED:** đã xác định cơ chế/nguyên nhân đủ để chọn hành động.
- **MITIGATING:** đang triển khai hoặc đánh giá biện pháp giảm thiểu.
- **MONITORING:** mitigation/recovery có hiệu lực, đang kiểm chứng.
- **RESOLVED:** tiêu chí phục hồi trong scope đã đạt và residual được bàn giao theo policy.

Một incident SEV2 có thể chuyển INVESTIGATING → MITIGATING → MONITORING nhưng vẫn giữ SEV2 cho tới khi impact/criteria cho phép thay đổi. Không dùng RESOLVED chỉ vì alert đã tắt.

### 5.3. Thay đổi severity và scope

Khi severity tăng/giảm:
- Nêu severity mới và thời điểm thay đổi.
- Nêu bằng chứng/tác động làm thay đổi phân loại.
- Ghi người quyết định theo policy.
- Cập nhật đối tượng nhận tin và nhịp cập nhật.
- Giữ lịch sử, không sửa lặng lẽ bản tin cũ.

Khi phát hiện thêm region hoặc cohort bị ảnh hưởng, sửa scope và thông báo rõ phạm vi mới được xác nhận.

## 6. Cấu trúc thông báo mở sự cố

### 6.1. Tiêu đề dễ tìm và dễ phân loại

Một tiêu đề hữu ích:

`[INCIDENT][SEV2][checkout-payment] Timeout tăng tại region A — 09:20 ICT`

Tiêu đề nên có:
- Nhãn INCIDENT để phân biệt với câu hỏi thường.
- Severity hiện tại.
- Service/journey hoặc incident ID.
- Triệu chứng/tác động ngắn.
- Timestamp hoặc link incident thread.

Không đưa dữ liệu cá nhân, token, payment reference hoặc chi tiết khai thác vào tiêu đề.

### 6.2. Thứ tự nội dung

Thông báo mở nên ưu tiên:
1. **Tình trạng:** incident ID, severity, status, thời điểm.
2. **Tác động:** service/journey, scope, symptom, magnitude và boundary.
3. **Điều đã biết/chưa biết:** facts, hypotheses, unknowns.
4. **Hành động:** mitigation đang thực hiện, trạng thái hiệu lực.
5. **Điều phối:** IC, technical lead, nhóm cần phối hợp.
6. **Yêu cầu:** việc cụ thể người nhận cần làm hoặc không làm.
7. **Cập nhật tiếp:** thời điểm cụ thể, múi giờ và kênh.

Đặt impact và next update ở vị trí dễ nhìn. Người đọc không nên phải đọc một đoạn kỹ thuật dài mới biết journey nào bị ảnh hưởng.

### 6.3. Thông tin next update phải cụ thể

Một cam kết tốt gồm:
- Ngày nếu có khả năng qua nửa đêm.
- Giờ và múi giờ, ví dụ `09:35 ICT (UTC+7)`.
- Kênh cập nhật.
- Cam kết vẫn gửi bản tin khi chưa có thay đổi đáng kể.

Ví dụ: “Cập nhật tiếp theo lúc 09:35 ICT trong #inc-2026-0412, kể cả khi chưa có thay đổi về impact.”

Tránh:
- “Sẽ cập nhật sớm.”
- “Cập nhật khi có thông tin.”
- “Trong ít phút nữa” mà không có mốc cụ thể.
- Timestamp không có timezone khi các nhóm ở nhiều khu vực.

Nếu chưa thể dự báo ETA khôi phục, đừng bịa ETA. Next update là thời điểm đội sẽ cung cấp trạng thái mới, không phải lời hứa sự cố sẽ được giải quyết.

### 6.4. Kênh và nguồn thông tin chuẩn

Thông báo nên chỉ rõ:
- Incident channel/thread là nơi cập nhật kỹ thuật và quyết định.
- Incident record/ticket là nơi lưu timeline và owner.
- Dashboard/status tool là nguồn số liệu có timestamp.
- Kênh stakeholder/customer được dùng theo quy trình phê duyệt riêng.

Không để các nhóm thảo luận rải rác rồi mỗi nơi có một trạng thái khác nhau. Tóm tắt quyết định quan trọng từ cuộc gọi vào incident record hoặc kênh chuẩn.

```mermaid
flowchart TD
    A[Signal and initial verification] --> B{Incident needs coordination?}
    B -- No --> C[Handle as operational alert]
    B -- Yes --> D[Assign IC and incident ID]
    D --> E[Open channel and source-of-truth record]
    E --> F[Verify scope, impact, evidence and unknowns]
    F --> G[Draft notice with actions, owners and next update]
    G --> H[Check audience, privacy and accuracy]
    H --> I[Publish opening notice]
    I --> J[Update on cadence or material change]
    J --> K{Scope/status changed?}
    K -- Yes --> L[Publish delta or correction]
    L --> J
    K -- No --> M[Send next update at committed time]
    M --> J
    J --> N[Resolution and handoff notice]
```

## 7. Mẫu thông báo mở sự cố chuẩn

Mẫu có thể sao chép và điền; xóa trường không áp dụng nhưng không bỏ scope, impact, owner hoặc next update.

```text
[INCIDENT][SEV<level>][<service-or-journey>] <short impact> — <HH:MM TZ>

Incident ID: <ID>
Status: INVESTIGATING
Opened/updated: <YYYY-MM-DD HH:MM TZ>
Incident Commander: <role/name according to internal policy>
Technical Lead: <role/team>

WHAT IS HAPPENING
<One or two sentences describing the observed symptom and time range.>

IMPACT AND SCOPE
- Affected service/journey: <service, route, workflow>
- Scope: <region/cohort/version/tenant tier>
- User/business effect: <what users or operations experience>
- Magnitude: <count/rate/denominator/time/source, or "being verified">
- Not currently observed / not yet verified: <explicit boundary>

WHAT WE KNOW / DO NOT KNOW
- Verified: <facts and evidence>
- Investigating: <hypotheses, clearly labelled>
- Unknown: <material unknowns>

CURRENT ACTIONS
- <mitigation/action, owner, state: planned/in progress/effective>
- <what other teams should do or avoid>

COORDINATION
- Incident channel/thread: <link or channel>
- Support needed: <team/SME/decision>
- Updates are coordinated by: <role>

NEXT UPDATE
<YYYY-MM-DD HH:MM TZ> in <channel>, even if there is no material change.
Recovery ETA: <only if evidence supports it; otherwise "not yet available">
```

### 7.1. Phiên bản ngắn cho kênh chat

```text
[INCIDENT][SEV2][checkout-payment] Timeout tăng tại region A — 09:20 ICT

Tác động: Trong 8 phút tới 09:20 ICT, gateway ghi nhận 720/4.000 payment attempts timeout hoặc thất bại tại region A. Một số người dùng có thể chưa nhận được xác nhận thanh toán; outcome của các attempts đang được đối soát. Chưa ghi nhận cùng mẫu lỗi ở region B trong dữ liệu hiện có.

Trạng thái: INVESTIGATING. Nguyên nhân gốc chưa được xác nhận.
Đang làm: IC điều phối; Operations đang giảm concurrency worker và kiểm tra provider/DB signals.
Lưu ý: Không gửi lại payment request khi trạng thái giao dịch trước chưa được xác minh.
Điều phối: <incident channel/thread>; IC: <role>.
Cập nhật tiếp: 09:35 ICT tại <incident channel>, kể cả khi chưa có thay đổi đáng kể.
ETA khôi phục: Chưa có cơ sở đáng tin cậy để đưa ETA.
```

### 7.2. Phiên bản khi chưa có số liệu impact

```text
[INCIDENT][SEV?][<service>] Suy giảm đang được xác minh — <HH:MM TZ>

Đội trực đang điều tra các tín hiệu lỗi trên <service/route>. Phạm vi và số lượng người dùng bị ảnh hưởng chưa được xác định; hiện chưa có denominator đủ tin cậy để định lượng. Incident Commander đã được chỉ định và đang phối hợp với <team/SME>. Các hành động giảm thiểu sẽ được thông báo sau khi xác minh tác động và rủi ro.

Cập nhật tiếp: <YYYY-MM-DD HH:MM TZ> tại <channel>, kể cả khi chưa có thay đổi đáng kể.
```

### 7.3. Phiên bản cho incident có rủi ro correctness/security

```text
[INCIDENT][<severity>][<service>] Tạm dừng xử lý một luồng để xác minh tính đúng — <HH:MM TZ>

Tác động đã xác minh: <scope and observed condition>.
Rủi ro đang đánh giá: <possible duplicate/data exposure/corruption, clearly labelled as unconfirmed if so>.
Hành động: <pause/isolate/containment> đang được thực hiện theo incident procedure.
Yêu cầu: Không replay, retry thủ công, sửa dữ liệu hoặc chia sẻ payload liên quan ngoài quy trình được duyệt.
Owner: <IC and data/security owner>.
Cập nhật tiếp: <YYYY-MM-DD HH:MM TZ> tại <channel>.
```

## 8. Kiểm tra thông báo trước khi gửi

### 8.1. Kiểm tra nội dung

- Incident ID và severity đúng.
- Tên dịch vụ/journey và scope cụ thể.
- Impact nói bằng ngôn ngữ người dùng/nghiệp vụ.
- Số liệu có denominator, khoảng thời gian, nguồn và timestamp.
- Fact, hypothesis và unknown được tách.
- Không suy đoán root cause, ETA hoặc data safety.
- Hành động ghi rõ planned/in progress/effective.
- Owner và yêu cầu hỗ trợ cụ thể.
- Next update có ngày/giờ/timezone/kênh.
- Có ghi workaround hoặc hành động người nhận cần tránh nếu cần.

### 8.2. Kiểm tra khả năng đọc

Một người không trực tiếp xử lý có thể trả lời trong 30 giây:
- Dịch vụ nào đang gặp sự cố?
- Người dùng/hoạt động nào bị ảnh hưởng?
- Tác động lớn tới đâu và phạm vi nào?
- Đội đang làm gì?
- Ai điều phối?
- Khi nào có tin tiếp?

Nếu không, rút ngắn phần kỹ thuật, đưa impact lên trước và tách chi tiết vào thread/dashboard.

### 8.3. Kiểm tra bảo mật và quyền riêng tư

Không đưa vào thông báo rộng:
- Tên, email, số điện thoại, địa chỉ hoặc định danh người dùng.
- Payment/card data, token, credential, API key, secret.
- Payload đầy đủ, log chứa dữ liệu nhạy cảm.
- Chi tiết exploit, lỗ hổng chưa công bố hoặc thông tin có thể giúp tấn công.
- Thông tin đối tác bị ràng buộc bởi hợp đồng/bảo mật.

Chia sẻ evidence qua hệ thống được phân quyền. Nếu cần hỗ trợ security/privacy/legal, dùng kênh và quy trình phù hợp; không đính kèm dữ liệu nhạy cảm vào chat mở.

## 9. Chọn đối tượng nhận tin và mức chi tiết

### 9.1. Nhóm kỹ thuật trực tiếp

Cần service/component/region/version/dependency, alert/dashboard/log/trace link, impact/scope, mitigation/owner/next action và thay đổi cần phối hợp. Giữ chi tiết nhạy cảm trong hệ thống có phân quyền.

### 9.2. Lãnh đạo và stakeholder nghiệp vụ

Cần journey bị ảnh hưởng, tác động khách hàng/doanh thu/vận hành/deadline, mức độ và xu hướng phạm vi, workaround đã xác minh, quyết định/nguồn lực cần hỗ trợ và next update. Không cần stack trace hoặc tên pod nếu không giúp ra quyết định.

### 9.3. Support và customer operations

Cần dấu hiệu người dùng gặp, điều đã xác minh/chưa thể hứa, workaround được duyệt, cách ghi nhận ticket/escalation và câu trả lời thống nhất. Không yêu cầu support khuyên người dùng lặp payment/reset/retry thao tác có side effect khi trạng thái chưa rõ.

### 9.4. Security, privacy và legal

Khi có dấu hiệu security/privacy:
- Thông báo theo incident/security response policy.
- Giới hạn audience theo need-to-know.
- Bảo toàn evidence theo quy trình.
- Không kết luận có hoặc không có data breach khi chưa xác minh.
- Để security/privacy/legal owner quyết định nghĩa vụ và nội dung thông báo bên ngoài.

Thông báo mở incident kỹ thuật không thay thế quy trình thông báo vi phạm dữ liệu hoặc nghĩa vụ pháp lý.

## 10. Nhịp cập nhật sau thông báo mở

### 10.1. Cam kết cadence ngay trong bản đầu

Chọn cadence theo severity, volatility và tốc độ thay đổi:
- Incident tác động cao/đang lan rộng: cập nhật thường xuyên hơn theo incident policy.
- Incident đang điều tra ổn định: cadence cố định, ví dụ 15–30 phút.
- Incident đang monitoring: cadence có thể thưa hơn nhưng nêu rõ điều kiện đổi nhịp.
- Hard safety/security event: cập nhật theo quy trình chuyên biệt.

Các khoảng thời gian là ví dụ, không thay policy nội bộ. Quan trọng là giữ đúng mốc đã hứa hoặc chủ động gửi thông báo nếu cần đổi lịch.

### 10.2. Mỗi bản cập nhật phải nói điều gì đã thay đổi

Cấu trúc:
1. Timestamp và status.
2. Thay đổi về impact/scope kể từ bản trước.
3. Bằng chứng mới.
4. Hành động đã hoàn tất/đang làm.
5. Rủi ro hoặc unknown còn lại.
6. Next update time.

Nếu không có thay đổi:
“Chưa có thay đổi đáng kể về phạm vi/tác động kể từ 09:20 ICT. Đội tiếp tục kiểm tra provider outcome và DB pool; cập nhật tiếp lúc 09:50 ICT.”

Đừng gửi lại toàn bộ opening notice như thể đó là update mới. Giữ summary và nêu delta.

### 10.3. Cập nhật ngay khi có thay đổi trọng yếu

Không đợi cadence tiếp theo nếu:
- Severity tăng.
- Tác động lan sang region/journey mới.
- Mitigation đã có hiệu lực hoặc thất bại.
- Data/security correctness risk được xác nhận.
- Có workaround mới đã được duyệt.
- ETA thay đổi đáng kể hoặc đã có căn cứ mới.
- Incident chuyển sang MONITORING/RESOLVED.

Sau update sớm, đặt lại next update time và thông báo rõ.

### 10.4. Không có ETA đáng tin cậy

ETA chỉ nên đưa khi kế hoạch kỹ thuật rõ, phụ thuộc/propagation được hiểu, thời gian kiểm chứng đã tính và owner chịu trách nhiệm. Nếu chưa có, nói “chưa có ETA đáng tin cậy” và cam kết thời điểm cập nhật tiếp theo. Đây hữu ích hơn một con số đoán.

## 11. Cập nhật scope, sửa sai và quản lý phiên bản thông tin

### 11.1. Scope mở rộng hoặc thu hẹp

Khi scope thay đổi, ghi:
- Phạm vi cũ và mới.
- Dữ liệu xác nhận thay đổi.
- Thời điểm áp dụng.
- Severity có thay đổi hay không.
- Nhóm/đối tượng mới cần được thông báo.

Không xóa lịch sử. Giữ bản trước và đăng bản mới có timestamp.

### 11.2. Sửa thông tin sai

Nếu đã gửi sai số liệu hoặc thông tin:
1. Gửi correction rõ ràng trong cùng kênh.
2. Nêu chính xác câu/số liệu trước sai ở đâu.
3. Đưa giá trị đúng, denominator, time range và nguồn.
4. Nêu tác động tới quyết định trước đó nếu có.
5. Cập nhật incident record và thông báo các nhóm đã nhận bản cũ.
6. Không chỉnh sửa âm thầm hoặc chỉ sửa tài liệu gốc.

Ví dụ:
“Correction 09:42 ICT: Bản tin 09:20 ghi 720/4.000 attempts. Sau khi loại duplicate telemetry, số liệu được xác minh là 680/4.000. Severity và phạm vi region A không thay đổi.”

### 11.3. Tránh nhiều nguồn sự thật

Mỗi incident nên có:
- Một incident channel/thread chuẩn.
- Một incident record/timeline.
- Một dashboard/status source có timestamp.
- Một owner truyền thông.

Các bản tin qua email hoặc nhóm stakeholder nên liên kết tới source of truth và có cùng timestamp/status. Nếu công cụ status page và incident channel không đồng bộ, chỉ rõ nguồn nào là nguồn cập nhật chuẩn.

## 12. Case study giả định: mở incident cho payment timeout

> **Tên dịch vụ, số liệu, severity, thời gian và quyết định dưới đây là giả định đào tạo.** Không dùng làm severity policy hoặc ngưỡng production.

### 12.1. Tình huống

Lúc 09:12 ICT, alert phát hiện payment timeout tăng ở region A. Gateway metric trong khoảng 09:12–09:20 ghi nhận 4.000 attempts, trong đó 720 timeout/failed. Tỷ lệ quan sát:

```text
720 / 4,000 * 100 = 18%
```

Checkout page vẫn truy cập được. Một số payment attempts chưa có kết quả cuối; timeout không chứng minh provider chưa xử lý giao dịch. Chưa có số liệu khách hàng duy nhất. Region B chưa ghi nhận cùng mẫu lỗi trong telemetry hiện tại. Root cause chưa xác định.

IC phân loại SEV2 theo policy giả định và mở incident channel. Operations đang giảm concurrency worker reconciliation để bảo vệ DB pool; payment SME kiểm tra provider references và trạng thái giao dịch.

### 12.2. Thông báo mở lúc 09:20 ICT

```text
[INCIDENT][SEV2][checkout-payment] Timeout tăng tại region A — 09:20 ICT

Incident ID: INC-2026-0412
Status: INVESTIGATING
Opened: 09:20 ICT
Incident Commander: Incident Commander on-call
Technical Lead: Payments Operations

TÁC ĐỘNG
Trong 8 phút tới 09:20 ICT, gateway ghi nhận 720/4.000 payment attempts timeout hoặc thất bại tại region A (18%). Checkout page vẫn truy cập được, nhưng một số người dùng có thể chưa nhận được xác nhận thanh toán. Trạng thái cuối của một số attempts đang được đối soát. Chưa có số liệu khách hàng duy nhất. Chưa ghi nhận cùng mẫu lỗi ở region B trong telemetry hiện có.

ĐÃ BIẾT / CHƯA BIẾT
- Đã xác minh: timeout tăng tại payment route ở region A.
- Đang điều tra: DB pool pressure và provider latency.
- Chưa xác định: root cause và trạng thái cuối của các attempts timeout.

ĐANG THỰC HIỆN
- Operations giảm concurrency worker reconciliation; đang xác minh hiệu lực.
- Payments SME đối chiếu provider reference và local ledger.
- IC điều phối trong #inc-2026-0412.

YÊU CẦU
Không gửi lại payment request khi trạng thái giao dịch trước chưa được xác minh. Chuyển trường hợp cần hỗ trợ vào incident channel theo quy trình; không chia sẻ payment reference hoặc payload nhạy cảm ở kênh rộng.

CẬP NHẬT TIẾP
09:35 ICT trong #inc-2026-0412, kể cả khi chưa có thay đổi đáng kể.
ETA khôi phục: Chưa có cơ sở đáng tin cậy để đưa ETA.
```

### 12.3. Timeline và nhịp cập nhật

| Thời điểm | Diễn biến | Truyền thông |
| --- | --- | --- |
| 09:12 | Alert phát hiện timeout tăng | On-call xác minh signal |
| 09:16 | Nhiều nhóm cần phối hợp; IC được chỉ định | Tạo incident channel/record |
| 09:20 | Có scope và số liệu gateway ban đầu | Gửi opening notice SEV2 |
| 09:24 | Worker concurrency giảm; propagation đang diễn ra | Chưa gọi mitigation effective |
| 09:28 | Worker state đã hội tụ; timeout rate bắt đầu giảm | Gửi update sớm nếu là thay đổi trọng yếu |
| 09:35 | Đến mốc update đã cam kết | Báo impact mới, provider reconciliation và next update |
| 09:50 | Cohort business outcomes bắt đầu mature | Cập nhật số liệu có denominator và trạng thái pending |
| 10:05 | Ledger/provider đã đối chiếu scope ban đầu | IC xem xét MONITORING nếu gates đạt |

Timeline là ví dụ. Từng mốc chỉ được công bố khi có evidence; nếu không đạt, thông báo trạng thái đang chờ thay vì tự điền kết quả dự kiến.

### 12.4. Ví dụ update lúc 09:35 ICT

```text
[UPDATE][INC-2026-0412][SEV2] Payment timeout — 09:35 ICT

Thay đổi kể từ 09:20:
- Worker concurrency đã về mức giới hạn theo mitigation; Operations xác nhận trạng thái trên các worker thuộc scope.
- Gateway timeout rate đang giảm trong các cửa sổ gần nhất; cần thêm mẫu trước khi kết luận ổn định.
- Provider reconciliation vẫn đang xử lý các attempts chưa rõ outcome.

Tác động:
- Phạm vi đã xác minh vẫn là payment route tại region A.
- Chưa có số liệu khách hàng duy nhất.
- Không ghi nhận cùng mẫu lỗi ở region B trong telemetry hiện tại.

Trạng thái: MITIGATING.
Nguyên nhân gốc: Chưa xác nhận.
Cập nhật tiếp: 09:50 ICT tại #inc-2026-0412.
```

### 12.5. Ví dụ update khi chuyển MONITORING

Chỉ dùng khi SLI, business outcomes và safety gates đã đạt theo tiêu chí thực tế:

```text
[UPDATE][INC-2026-0412][SEV2] Payment timeout — 10:05 ICT

Các chỉ số payment route trong scope region A đã trở về ngưỡng mục tiêu qua cửa sổ quan sát đã định. Các payment attempts trong manifest đối soát đã có final disposition; không còn UNKNOWN trong tập được kiểm tra. Không ghi nhận duplicate capture mới trong nguồn ledger/provider đã đối chiếu.

Trạng thái chuyển sang MONITORING. Worker vẫn giữ concurrency cap trong lúc nhóm kiểm tra capacity cho bước phục hồi tiếp theo. Dịch vụ đã phục hồi trong scope nêu trên; một số tác vụ nền vẫn ở chế độ giới hạn.

Cập nhật tiếp: 10:20 ICT tại #inc-2026-0412, hoặc sớm hơn nếu có regression.
```

### 12.6. Bài học từ case

- Số attempts không đồng nghĩa số khách hàng duy nhất.
- Timeout không đồng nghĩa payment thất bại hoặc chưa bị capture.
- Nêu rõ region A và boundary region B; không tuyên bố toàn hệ thống.
- Tách fact về timeout khỏi hypothesis DB/provider.
- Phân biệt worker action đã chạy với mitigation đã effective.
- Next update là cam kết thời điểm truyền thông, không phải ETA recovery.
- Khi chuyển MONITORING, nêu residual và chức năng vẫn bị giới hạn.

## 13. Mẫu runbook truyền thông mở sự cố

Mẫu YAML dưới đây phục vụ đào tạo, không phải cấu hình production:

```yaml
incident_communication:
  purpose: "internal_opening_notice"
  required:
    - incident_id
    - severity_and_status
    - opened_at_with_timezone
    - service_or_user_journey
    - impact_scope
    - evidence_and_time_range
    - verified_facts
    - unknowns_and_hypotheses
    - current_actions_and_state
    - incident_commander
    - coordination_channel
    - next_update_at_with_timezone
  impact:
    describe:
      - affected_scope
      - user_or_business_effect
      - magnitude_with_denominator
      - known_unaffected_or_unverified_boundary
    never_infer:
      - unique_customers_from_request_attempts
      - failed_payment_from_timeout_only
      - root_cause_from_correlation
      - recovery_eta_without_evidence
  update:
    include_delta_since_previous_notice: true
    preserve_previous_messages: true
    send_correction_if_wrong: true
    update_early_on_material_change: true
  privacy:
    no_credentials_or_tokens: true
    no_unnecessary_personal_data: true
    restricted_evidence_links: true
  ownership:
    incident_commander: "role from incident roster"
    communications_owner: "named role"
    scribe: "named role"
  next_update:
    explicit_date_time_timezone: true
    send_even_if_no_material_change: true
```

### 13.1. Checklist duyệt opening notice

```text
[ ] Incident ID, severity, status và timestamp chính xác.
[ ] Service/journey và scope cụ thể.
[ ] Impact có symptom, user/business effect và magnitude.
[ ] Số liệu có denominator, time range, source và maturity.
[ ] Fact / hypothesis / unknown được phân biệt.
[ ] Root cause và ETA không bị suy đoán.
[ ] Mitigation có owner và state planned/in progress/effective.
[ ] IC, technical lead, channel và support request rõ.
[ ] Next update có ngày, giờ, timezone và kênh.
[ ] Workaround/hành động người nhận cần tránh đã được duyệt.
[ ] Không có PII, credential, token hoặc payload nhạy cảm.
[ ] Bản tin được ghi vào source of truth.
```

## 14. Truy vấn và tín hiệu hỗ trợ impact statement

Các truy vấn dưới đây là ví dụ. Xác minh metric semantics, scope, counter reset, scrape lag và quyền truy cập trước khi dùng. Không chạy truy vấn nặng trên hệ thống đang suy giảm.

### 14.1. Attempts và failed attempts theo region

```promql
sum by (service, region, route) (
  increase(payment_attempts_total[8m])
)
```

```promql
sum by (service, region, route) (
  increase(payment_attempts_failed_or_timeout_total[8m])
)
```

Chỉ chia hai metric khi cùng cohort, cùng event semantics và cùng khoảng thời gian. Metric này đếm attempts, không đếm unique customers.

### 14.2. Error ratio có denominator

```promql
sum by (service, region, route) (
  rate(requests_failed_total[5m])
)
/
clamp_min(
  sum by (service, region, route) (
    rate(requests_total[5m])
  ),
  1e-6
)
```

Ghi rõ numerator/denominator, route và region. Nếu requests bị reject trước service, cần thêm admission/rejection metric để tránh che tác động.

### 14.3. Queue age và mitigation state

```promql
max by (queue, job_class) (
  oldest_unresolved_job_age_seconds
)
```

```promql
max by (worker_pool, region) (
  effective_worker_concurrency
)
```

Worker config metric phải phản ánh giá trị đang có hiệu lực, không chỉ giá trị control plane vừa yêu cầu.

### 14.4. Data correctness signal

```promql
increase(payment_reconciliation_mismatch_total[5m])
```

Đối chiếu với operation ledger/provider source. Counter không tăng không tự chứng minh không có mismatch nếu telemetry thiếu hoặc event chưa mature.

## 15. Những lỗi truyền thông thường gặp

| Lỗi | Vì sao gây hại | Cách sửa |
| --- | --- | --- |
| “Hệ thống đang lỗi” | Không rõ service/scope/impact | Nêu journey, region, symptom và boundary |
| Chỉ ghi SEV2 | Không cho biết người dùng chịu ảnh hưởng gì | Thêm user/business impact |
| Đoán root cause | Dẫn hướng điều tra sai và giảm tin cậy | Tách hypothesis khỏi fact |
| Không có denominator | Phần trăm có thể gây hiểu nhầm | Ghi count, denominator, time range |
| Gọi attempts là customers | Đếm sai người dùng | Dùng đúng đơn vị đo |
| Timeout được gọi là failed payment | Có thể gây retry/duplicate side effect | Nêu outcome chưa rõ và reconciliation |
| “Sẽ cập nhật sớm” | Không tạo nhịp phối hợp | Ghi timestamp và timezone |
| Đưa ETA thiếu căn cứ | Tạo kỳ vọng sai | Nêu next update, không đoán ETA |
| Không nói ai điều phối | Các nhóm làm việc rời rạc | Ghi IC và channel chuẩn |
| Nói mitigation effective khi mới chạy lệnh | Tạo cảm giác an toàn giả | Xác minh T_effective/actual state |
| Sửa số liệu âm thầm | Người đọc giữ thông tin sai | Gửi correction có timestamp |
| Dán log/payload nhạy cảm | Rủi ro bảo mật/riêng tư | Dùng evidence link có phân quyền |

## 16. Postmortem và cải tiến quy trình truyền thông

### 16.1. Câu hỏi hồi cứu

- Opening notice được gửi khi đã có đủ dữ kiện tối thiểu chưa?
- Có chậm trễ vì chờ root cause hoặc số liệu hoàn chỉnh?
- Impact có mô tả đúng service, scope, cohort và user effect?
- Số liệu có denominator, time range, source và maturity?
- Fact/hypothesis/unknown có được tách rõ?
- Severity có theo policy và có lý do?
- Ai chịu trách nhiệm duyệt và cập nhật thông tin?
- Next update có timestamp/timezone cụ thể và được giữ đúng?
- Các nhóm nhận tin có hiểu đúng yêu cầu cần làm?
- Có bản tin mâu thuẫn giữa incident channel, ticket và stakeholder channel?
- Correction có được gửi tới tất cả nhóm đã nhận bản cũ?
- Có chia sẻ PII, secret hoặc evidence ngoài quyền?
- Handoff có giữ continuity của thông tin và owner?

Không kết luận “người viết thiếu cẩn thận” như nguyên nhân duy nhất. Hãy tìm xem template, nguồn số liệu, quyền duyệt, incident tooling, channel ownership và nhịp cập nhật có giúp người trực làm đúng trong điều kiện áp lực hay không.

### 16.2. Hành động cải tiến có thể kiểm định

| Phát hiện | Cải tiến | Cách xác minh |
| --- | --- | --- |
| Opening notice thiếu denominator | Template bắt buộc count/time/source | Tabletop có số liệu nhiễu |
| Không nêu next update | Timestamp/timezone là field bắt buộc | Review bản tin trong game day |
| Root cause bị suy đoán | Tách fact/hypothesis/unknown | Đưa dữ kiện mâu thuẫn cho người viết |
| Không rõ IC | Roster/role field trong incident template | Diễn tập đổi IC |
| Nhiều nguồn trạng thái | Chọn channel và incident record chuẩn | Tabletop gửi update nhiều kênh |
| Sửa số liệu âm thầm | Quy trình correction/version history | Inject sai denominator rồi sửa |
| Lộ thông tin nhạy cảm | Audience review và restricted evidence links | Security tabletop |
| ETA không có căn cứ | Phân biệt recovery ETA với next update | Diễn tập dependency chưa rõ |
| Scope thay đổi không báo | Delta update và timestamp | Mở rộng region/cohort trong game day |
| Support đưa workaround sai | Approved response snippet và owner | Mô phỏng payment timeout |

### 16.3. Game day viết opening notice

Trong sandbox/tabletop:
1. Cung cấp alert 5xx tăng nhưng chưa có root cause.
2. Đưa số liệu attempts và denominator khác nhau giữa hai dashboard.
3. Mô phỏng payment timeout với provider outcome chưa rõ.
4. Yêu cầu người viết phân biệt fact/hypothesis/unknown.
5. Chỉ định IC, communications owner và incident channel.
6. Viết opening notice trong thời gian ngắn theo policy.
7. Thêm thông tin region thứ hai bị ảnh hưởng; yêu cầu cập nhật scope/severity.
8. Gửi một số liệu sai có chủ đích; yêu cầu correction minh bạch.
9. Mô phỏng mất ETA; yêu cầu cam kết next update cụ thể.
10. Kiểm tra privacy/security trước khi gửi.
11. Bàn giao cho ca trực tiếp theo và yêu cầu người nhận tóm tắt impact/next action.
12. Viết postmortem về chất lượng thông tin và quyết định.

Không sử dụng dữ liệu khách hàng thật hoặc gửi thông báo ra kênh công khai trong game day nếu chưa được phê duyệt.

## 17. Checklist trực on-call

- [ ] Xác định đây là incident cần điều phối, có incident ID.
- [ ] Severity và status theo policy hiện hành.
- [ ] Service/journey, scope và thời điểm được xác minh.
- [ ] Impact mô tả symptom và user/business effect.
- [ ] Magnitude có count, denominator, time range, source và timestamp.
- [ ] Attempts, sessions, customers và transactions không bị dùng lẫn.
- [ ] Fact, hypothesis và unknown được tách.
- [ ] Root cause, safety và ETA không bị suy đoán.
- [ ] Mitigation/action có owner và trạng thái thực tế.
- [ ] Incident Commander, technical lead và communications owner rõ.
- [ ] Kênh chuẩn và incident record được liên kết.
- [ ] Người nhận biết điều cần làm/không nên làm.
- [ ] Next update có ngày/giờ/timezone/kênh.
- [ ] Cam kết gửi update ngay khi có thay đổi trọng yếu.
- [ ] Không chứa PII, credential, token hoặc payload nhạy cảm.
- [ ] Correction và scope change giữ lịch sử.
- [ ] Handoff có owner, residual, next update và re-escalation.

## 18. Bài tập tự kiểm tra và gợi ý đáp án

**Bài 1 – Opening notice.** Một alert báo 5xx tăng nhưng root cause chưa rõ. Có nên chờ điều tra xong mới gửi?

**Gợi ý:** Không nếu incident cần phối hợp. Gửi thông báo INVESTIGATING với symptom, scope đã biết, unknown và next update.

**Bài 2 – Severity.** Bản tin chỉ ghi SEV2. Người đọc còn thiếu gì?

**Gợi ý:** Service/journey, user/business impact, scope, magnitude, status, owner, action và next update.

**Bài 3 – Denominator.** Có 720 failed/timeout trên 4.000 attempts. Tỷ lệ là bao nhiêu?

**Gợi ý:** 720/4.000 = **18%**. Gọi đây là attempt failure/timeout ratio trong scope và time range đã nêu.

**Bài 4 – Attempts vs customers.** Có 4.000 attempts nhưng chưa biết unique customer count. Có thể viết “720 khách hàng bị ảnh hưởng”?

**Gợi ý:** Không. Chỉ có thể nói 720 attempts nếu đó là đơn vị metric; unique customers đang được xác minh.

**Bài 5 – Timeout payment.** Payment request timeout. Có thể hướng dẫn khách gửi lại request ngay?

**Gợi ý:** Không nếu outcome trước chưa rõ. Có thể tạo duplicate side effect; cần reconciliation và hướng dẫn đã được duyệt.

**Bài 6 – Fact vs hypothesis.** DB pool wait và provider 429 cùng tăng. Có thể viết “provider gây lỗi DB”?

**Gợi ý:** Không. Ghi hai tín hiệu đã quan sát và nêu quan hệ nhân quả đang được điều tra.

**Bài 7 – Next update.** “Sẽ cập nhật sớm” có đủ không?

**Gợi ý:** Không. Ghi ngày/giờ/timezone và kênh cụ thể; gửi update kể cả khi không có thay đổi đáng kể.

**Bài 8 – ETA.** Chưa rõ dependency recovery time. Nên đưa ETA 15 phút để người đọc yên tâm?

**Gợi ý:** Không. Nói chưa có ETA đáng tin cậy và cam kết thời điểm cập nhật tiếp theo.

**Bài 9 – Scope boundary.** Region A lỗi, region B chưa thấy lỗi trong telemetry. Nên viết “region B không bị ảnh hưởng”?

**Gợi ý:** Viết “chưa ghi nhận cùng mẫu lỗi ở region B trong telemetry tới thời điểm X”; nêu giới hạn bằng chứng.

**Bài 10 – Mitigation status.** Lệnh giảm concurrency trả success nhưng worker chưa hội tụ. Có thể viết mitigation effective?

**Gợi ý:** Không. Ghi action đã thực hiện/đang propagation; chỉ gọi effective sau khi xác minh actual worker state.

**Bài 11 – Severity change.** Phát hiện thêm region C bị ảnh hưởng. Bản tin cần cập nhật gì?

**Gợi ý:** Scope, impact, severity nếu policy yêu cầu, evidence/time, owner và next update; giữ lịch sử bản cũ.

**Bài 12 – Correction.** Bản tin trước ghi 720/4.000 nhưng dữ liệu sạch xác nhận 680/4.000. Cần làm gì?

**Gợi ý:** Gửi correction có timestamp, số cũ/số mới, lý do, denominator/time range và tác động tới quyết định; không sửa âm thầm.

**Bài 13 – Security evidence.** Một engineer muốn dán full request payload vào incident channel rộng. Hành động?

**Gợi ý:** Không. Dùng evidence store có phân quyền, loại bỏ dữ liệu nhạy cảm và mời security/privacy owner nếu cần.

**Bài 14 – Workaround.** Support muốn hướng dẫn người dùng retry payment để giảm ticket. Có thể tự gửi?

**Gợi ý:** Không nếu payment outcome chưa rõ. Chỉ phát hành workaround đã được payment/business owner xác minh.

**Bài 15 – Update không đổi.** Đến mốc 09:35 nhưng chưa có thông tin mới. Có nên bỏ qua update?

**Gợi ý:** Không. Gửi bản tin ngắn xác nhận chưa có thay đổi đáng kể, công việc đang làm và next update tiếp theo.

**Bài 16 – Nhiều kênh.** Engineering channel ghi MITIGATING, stakeholder email ghi RESOLVED. Vấn đề?

**Gợi ý:** Có hai trạng thái mâu thuẫn. Đồng bộ từ source of truth, correction tới audience nhận bản sai và chỉ định owner truyền thông.

**Bài 17 – Status vs severity.** Incident chuyển MONITORING. Có bắt buộc hạ severity ngay?

**Gợi ý:** Không. Severity theo impact/policy; status mô tả giai đoạn xử lý. Thay đổi độc lập nếu tiêu chí cho phép.

**Bài 18 – Không có số liệu.** Chỉ biết một số người báo lỗi, denominator chưa có. Viết thế nào?

**Gợi ý:** Nêu signal và scope hiện biết, số lượng chưa xác định, nguồn đang kiểm tra và next update; không tự ước lượng.

**Bài 19 – Impact vs root cause.** Opening notice cần ưu tiên phần nào?

**Gợi ý:** Impact và scope đã xác minh. Root cause có thể để “đang điều tra” cho tới khi có bằng chứng.

**Bài 20 – Customer vs internal notice.** Có thể gửi cùng một bản tin kỹ thuật cho khách hàng?

**Gợi ý:** Không mặc định. Customer notice cần ngôn ngữ người dùng, hướng dẫn được duyệt và không chứa chi tiết nội bộ/nhạy cảm.

**Bài 21 – IC handoff.** Đổi Incident Commander giữa incident. Cần chuyển gì?

**Gợi ý:** Incident summary, impact/scope, severity/status, timeline, actions, unknowns, decisions, next update commitment, owners và residual.

**Bài 22 – Correction impact.** Số liệu correction làm severity có thể thay đổi. Cần làm gì?

**Gợi ý:** IC đánh giá lại theo policy, ghi decision/time/evidence, cập nhật audience và nhịp truyền thông.

**Bài 23 – Resolution.** Alert tắt nhưng payment reconciliation còn UNKNOWN. Có gửi RESOLVED?

**Gợi ý:** Không nếu business outcome là exit gate. Nêu service signals đã phục hồi nhưng reconciliation còn pending, owner và next update.

**Bài 24 – Viết thông báo.** Soạn một opening notice ngắn cho API login có timeout ở một region, root cause chưa rõ và update tiếp sau 15 phút.

**Gợi ý:** “[INCIDENT][CLASSIFICATION IN PROGRESS][login-api] Timeout tăng tại region A — 14:00 ICT. Gateway ghi nhận timeout tăng trong route login tại region A; số request và tỷ lệ đang được xác minh. Người dùng trong scope có thể gặp lỗi đăng nhập hoặc phải thử lại sau khi trạng thái session được kiểm tra. Nguyên nhân gốc chưa xác nhận. IC đã mở incident channel; Operations đang kiểm tra gateway, identity provider và session store. Cập nhật tiếp lúc 14:15 ICT tại <channel>, kể cả khi chưa có thay đổi đáng kể.”

---

**Ghi nhớ:** **Chuẩn hóa thông báo mở sự cố với tác động và thời điểm cập nhật tiếp** là tạo một bức tranh chung có thể kiểm chứng ngay từ đầu. Nêu service, scope, impact, magnitude có denominator, severity/status, fact/hypothesis/unknown, hành động, owner và next update có timezone. Không đoán nguyên nhân hoặc ETA; không gọi attempts là customers; không coi timeout là payment failure; không chia sẻ dữ liệu nhạy cảm. Giữ một source of truth, cập nhật khi có thay đổi trọng yếu, sửa sai minh bạch và bàn giao rõ để mọi nhóm phối hợp theo cùng một trạng thái.

