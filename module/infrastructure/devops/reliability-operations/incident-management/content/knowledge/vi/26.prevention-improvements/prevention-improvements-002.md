# Ưu tiên cải tiến theo rủi ro, chi phí và phạm vi ảnh hưởng

Sau một sự cố xử lý đơn hàng, đội vận hành có thể nhận được mười đề xuất: tối ưu truy vấn, tách queue theo tenant, thêm cảnh báo backlog, tăng worker, xây dashboard, nâng cấp broker, thêm idempotency, viết lại runbook, diễn tập failover và chuyển một workload sang vùng khác. Tất cả đều có lý do. Nhưng đội chỉ có đủ năng lực thực hiện ba hoặc bốn việc trong quý này.

Nếu chọn theo thứ tự người đề xuất, mức độ dễ làm hoặc số lượng ticket, những cải tiến quan trọng nhất có thể bị trì hoãn. Một cảnh báo nhỏ có thể hoàn thành trong một ngày trong khi rủi ro mất đơn cần nhiều tuần để xử lý. Ngược lại, một dự án tái kiến trúc tốn kém có thể được ưu tiên quá cao dù rủi ro có thể được giảm đáng kể bằng một guard nhỏ, có thể triển khai ngay.

Vì vậy, **ưu tiên cải tiến sau sự cố là bài toán phân bổ nguồn lực để giảm rủi ro còn lại**. Cần cân nhắc đồng thời:

- **Rủi ro:** khả năng xảy ra, mức độ nghiêm trọng, phạm vi tiếp xúc, blast radius, khả năng phát hiện và hậu quả thứ cấp.
- **Hiệu quả hành động:** phần rủi ro mà hành động có thể giảm, độ tin cậy của giả thuyết, thời gian tạo ra lợi ích và khả năng duy trì.
- **Chi phí:** engineering effort, chi phí hạ tầng/vendor, vận hành, migration, kiểm thử, cơ hội bị bỏ lỡ và chi phí trì hoãn.
- **Phạm vi ảnh hưởng:** dịch vụ, tenant, vùng, dữ liệu, người dùng, business process và các hệ thống phụ thuộc.
- **Ràng buộc:** safety/security, compliance, hợp đồng, SLO, capacity, release window và dependency giữa các nhóm.

Không có một công thức điểm số nào thay thế được quyết định kỹ thuật và nghiệp vụ. Một mô hình định lượng có thể giúp so sánh, nhưng phải giữ lại **risk rationale, assumptions, confidence, residual risk và người có thẩm quyền quyết định**.

Bài học thuộc chương **Cải tiến phòng ngừa** của module **DEVOPS_INCIDENT_MANAGEMENT**. Module xây dựng năng lực quản lý sự cố dịch vụ từ phát hiện, phân cấp ảnh hưởng và tổ chức Incident Command đến điều tra, giảm thiểu, xác nhận khôi phục, truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó.

**Sau bài học, bạn có thể:**

1. Phân rã rủi ro thành likelihood, impact, exposure, blast radius, recurrence, detectability và residual risk.
2. Ước lượng lợi ích giảm rủi ro và chi phí thực hiện, vận hành, trì hoãn hoặc không hành động.
3. So sánh hành động có scope, effort, confidence, dependencies và time-to-benefit khác nhau.
4. Dùng risk matrix, expected-loss model và weighted scoring đúng giới hạn, tránh tạo cảm giác chính xác giả.
5. Xây backlog/portfolio cân bằng giữa quick containment, cải tiến hệ thống, detection và năng lực vận hành.
6. Ghi quyết định, risk acceptance, owner, milestone và điều kiện xem xét lại một cách minh bạch.

## 1. Ưu tiên là chọn rủi ro nào cần giảm trước

Một action item chỉ có ý nghĩa khi nó gắn với **một rủi ro cụ thể**. Nếu không biết rủi ro nào đang được giảm, không thể đánh giá hành động có đáng làm trước việc khác hay không.

### 1.1. Phân biệt bốn đối tượng

| Đối tượng | Câu hỏi | Ví dụ |
|---|---|---|
| **Incident** | Điều gì đã xảy ra? | Queue xử lý đơn bị backlog trong 35 phút. |
| **Finding/risk** | Điều kiện nào có thể gây ra hoặc khuếch đại sự cố? | Một tenant có thể chiếm toàn bộ worker slots; queue không có bound. |
| **Action** | Ta định thay đổi điều gì? | Thêm per-tenant concurrency cap và bounded queue. |
| **Outcome** | Rủi ro hoặc tác động thay đổi ra sao? | Tenant burst không làm các tenant khác mất tiến độ; overdue orders giảm. |

Một finding có thể sinh nhiều actions; một action có thể xử lý nhiều findings. Nhưng phải giữ liên kết để biết **vì sao việc đó được ưu tiên**.

### 1.2. Không đồng nhất mức độ nghiêm trọng của incident với priority của action

Incident SEV1 không có nghĩa mọi action trong postmortem đều P1. Một action nhỏ liên quan trực tiếp tới nguyên nhân có thể cần làm ngay; một đề xuất dashboard bổ sung có thể làm sau. Ngược lại, một finding không gây incident nghiêm trọng lần này nhưng có thể tạo rủi ro dữ liệu/bảo mật rất lớn khi xảy ra ở quy mô khác.

Priority của action cần xét:

- Rủi ro còn lại sau mitigation hiện tại.
- Khả năng tái diễn trong điều kiện tương tự.
- Phạm vi nếu tái diễn ở tải/tenant/region khác.
- Hành động có giảm đúng failure mechanism không.
- Chi phí và thời gian để giảm rủi ro.
- Rủi ro trong thời gian chờ thực hiện.

### 1.3. Bắt đầu từ risk statement

Mẫu:

> Khi **[điều kiện/trigger]**, do **[weakness/contributing condition]**, hệ thống có thể **[failure/propagation]**, dẫn đến **[user/business impact]** trên **[scope]**.

Ví dụ:

> Khi một tenant phát burst lớn, queue dùng chung và worker pool không có quota theo tenant có thể bị tenant đó chiếm hết, làm đơn hàng của các tenant khác vượt deadline tại nhiều vùng.

Risk statement này giúp phân biệt hành động:

- Tăng worker count có thể tăng throughput nhưng chưa chắc giải quyết fairness.
- Per-tenant concurrency cap giảm blast radius.
- Bounded queue và admission control giới hạn backlog.
- Alert oldest age theo tenant giúp phát hiện nhóm bị starvation.
- Chuyển workload sang broker khác có thể tốn kém mà chưa giải quyết consumer fairness.

## 2. Phân rã rủi ro trước khi chấm điểm

Rủi ro vận hành có nhiều chiều. Một score tổng hợp có thể hữu ích, nhưng trước hết hãy ghi từng chiều riêng để tránh mất thông tin.

| Chiều rủi ro | Ý nghĩa | Câu hỏi đánh giá |
|---|---|---|
| **Likelihood** | Khả năng điều kiện/failure xuất hiện trong khoảng thời gian xác định. | Trigger có thường gặp? Có xu hướng tăng? |
| **Impact severity** | Mức hậu quả nếu failure xảy ra. | Có mất dữ liệu, thanh toán sai, downtime, vi phạm hay mất an toàn? |
| **Exposure** | Mức độ hệ thống/traffic/dữ liệu có thể gặp điều kiện đó. | Bao nhiêu operations/tenants/regions đi qua path? |
| **Blast radius** | Phạm vi có thể bị lan ảnh hưởng. | Một pod, một tenant, một vùng hay nhiều dịch vụ? |
| **Duration** | Tác động có thể kéo dài bao lâu trước khi tự hết hoặc được xử lý. | Có queue backlog, retry, data repair hoặc manual recovery? |
| **Detectability** | Khả năng nhận biết đúng và kịp thời. | Alert có coverage, signal rõ và owner không? |
| **Recurrence** | Cơ chế đã tái diễn hoặc có near miss. | Có cùng failure mechanism trong lịch sử? |
| **Recoverability** | Khả năng khôi phục an toàn. | Có rollback, replay, backup, reconciliation và owner? |
| **Residual risk** | Phần rủi ro còn lại sau các controls hiện có. | Mitigation hiện tại có giới hạn nhưng chưa loại bỏ điều kiện? |

### 2.1. Likelihood cần gắn với time horizon

“Có thể xảy ra” không đủ để xếp hạng. Hãy nói rõ khoảng thời gian và exposure:

- Có khả năng xảy ra trong mỗi lần deploy?
- Trong mỗi peak event?
- Mỗi tháng, mỗi quý hay trong vòng một năm?
- Chỉ khi một vendor lỗi đồng thời với failover?
- Chỉ khi traffic vượt một ngưỡng nhất định?

Likelihood của một failure mode có thể tăng khi traffic, số tenant, số integrations hoặc độ phức tạp thay đổi. Không dùng một nhãn “thấp” vô thời hạn mà không có review date.

### 2.2. Impact không chỉ là downtime

Đánh giá riêng:

- Availability/latency và user journey.
- Mất, trùng, sai hoặc stale dữ liệu.
- Bảo mật, quyền truy cập và privacy.
- An toàn vận hành và khả năng điều khiển hệ thống.
- Tài chính, giao dịch, doanh thu và chi phí phục hồi.
- Hợp đồng/SLA, compliance và nghĩa vụ báo cáo.
- Uy tín, customer trust và khối lượng support.
- Tác động tới các dịch vụ/tenant phụ thuộc.

Một sự cố chỉ ảnh hưởng 0,1% traffic vẫn có thể rất nghiêm trọng nếu cohort đó chứa giao dịch giá trị cao hoặc dữ liệu nhạy cảm.

### 2.3. Exposure khác blast radius

**Exposure** cho biết có bao nhiêu hoạt động/đối tượng có thể gặp failure mode; **blast radius** mô tả mức độ ảnh hưởng lan rộng khi failure xảy ra.

Ví dụ:

- Một shared database có exposure rất cao vì nhiều dịch vụ sử dụng.
- Bulkhead tốt có thể làm blast radius thấp vì mỗi workload có pool riêng.
- Một bug chỉ kích hoạt với tenant đặc biệt có exposure thấp nhưng impact severity cao.
- Một queue dùng chung có exposure cao và blast radius lớn nếu tenant burst làm starvation toàn bộ.

Không dùng số user traffic đơn thuần làm đại diện cho blast radius; phải hiểu dependency topology và isolation boundaries.

### 2.4. Detectability và recoverability làm thay đổi rủi ro còn lại

Hai failure mode có impact tương tự có thể cần priority khác nhau:

- Mode A được synthetic phát hiện trong 1 phút, có rollback tự động và không có side effect dữ liệu.
- Mode B chỉ được phát hiện qua support sau 30 phút, có payment unknown và cần đối soát thủ công.

Mode B có thể cần ưu tiên cao hơn dù likelihood thấp hơn, vì **thời gian mù và chi phí phục hồi** lớn hơn.

## 3. Ước lượng rủi ro hiện tại và residual risk

Rủi ro không chỉ là điều kiện ban đầu; cần xét các controls đã có.

### 3.1. Inherent risk và residual risk

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| **Inherent risk** | Rủi ro trước khi tính các controls. | Shared queue không giới hạn có thể bị một tenant chiếm hết. |
| **Existing controls** | Guard đang hoạt động. | Worker concurrency cap toàn service, alert queue depth. |
| **Control effectiveness** | Controls có thực sự giảm likelihood/impact/detection gap? | Cap toàn service không bảo vệ fairness giữa tenants. |
| **Residual risk** | Rủi ro còn lại sau controls. | Tenant burst vẫn có thể chiếm phần lớn slots; alert chỉ thấy aggregate. |

Không đánh giá control chỉ vì nó tồn tại trên sơ đồ. Cần bằng chứng rằng nó đang bật, có đúng scope và được thử nghiệm.

### 3.2. Rủi ro sau mitigation tạm thời

Trong incident, đội có thể pause batch hoặc giảm concurrency. Đây là containment, không nhất thiết là prevention dài hạn. Khi lập backlog:

1. Ghi control tạm thời và owner duy trì.
2. Xác định khi nào control hết hiệu lực hoặc được gỡ.
3. Tính residual risk trong thời gian chờ giải pháp bền vững.
4. Không đánh giá priority dựa trên inherent risk như thể chưa có mitigation, nhưng cũng không coi rủi ro bằng 0.

### 3.3. Controls có thể làm tăng rủi ro ở chiều khác

Ví dụ:

- Rate limit giảm DB overload nhưng có thể từ chối user hợp lệ.
- Stale cache giảm latency nhưng tăng freshness risk.
- Failover tăng availability nhưng có thể tạo split-brain hoặc replication lag.
- Manual approval giảm thay đổi sai nhưng kéo dài recovery.

Ghi **benefit và new risk** cho từng action. Một hành động chỉ giảm tổng rủi ro khi guard mới không tạo hậu quả lớn hơn ở chiều khác.

## 4. Đánh giá phạm vi ảnh hưởng (scope) có cấu trúc

Scope giúp biết hành động có tác động tới một điểm hay nhiều phần của hệ thống, và có thể cần phối hợp bao nhiêu nhóm.

### 4.1. Các chiều scope

| Chiều | Mức phạm vi | Ví dụ |
|---|---|---|
| **Service** | Một service → nhiều service → platform chung. | Worker xử lý đơn hay broker dùng chung. |
| **Region/zone** | Một zone → một region → multi-region. | Một vùng failover hay mọi vùng cùng queue. |
| **Tenant/customer** | Một tenant → segment → toàn bộ. | Tenant lớn gây starvation. |
| **User journey** | Một bước → một flow → nhiều journey. | Webhook chậm hay checkout end-to-end. |
| **Data** | Một record → một partition → toàn bộ ledger. | Một batch mất events hay sai trạng thái đơn. |
| **Dependency** | Một vendor/DB → nhiều upstream callers. | Payment provider dùng chung. |
| **Time** | Một burst → peak window → tích lũy lâu dài. | Queue backlog tăng theo giờ. |
| **Operational ownership** | Một team → nhiều team → vendor/partner. | Cần change window và phê duyệt ngoài tổ chức. |

### 4.2. Scope rộng không tự động có priority cao hơn

Một bug ảnh hưởng toàn bộ users trong 20 giây có thể ít rủi ro hơn một lỗi chỉ ảnh hưởng một tenant nhưng làm sai dữ liệu thanh toán kéo dài. Cần kết hợp:

- Số đối tượng bị ảnh hưởng.
- Tính trọng yếu của cohort.
- Mức độ và thời gian ảnh hưởng.
- Khả năng lan sang dependency khác.
- Khả năng phục hồi và tính đúng dữ liệu.

### 4.3. Scope của action cũng cần ghi rõ

Một action có thể:

- Chỉ áp dụng cho một service.
- Yêu cầu thay đổi platform chung.
- Cần rollout theo region/tenant.
- Thay đổi contract của nhiều clients.
- Cần vendor hỗ trợ.

Scope rộng thường tăng coordination cost và implementation risk. Nhưng nếu failure mode có blast radius rộng, một control platform-wide có thể mang lại lợi ích lớn. Đánh giá cả **risk reduction lẫn rollout complexity**.

## 5. Chi phí cần tính khi ưu tiên

Không chỉ ước lượng số ngày developer. Chi phí cải tiến gồm nhiều phần.

| Nhóm chi phí | Thành phần | Câu hỏi |
|---|---|---|
| **Engineering effort** | Design, implementation, code review, tests, migration. | Bao nhiêu người/ngày và chuyên môn nào? |
| **Operational effort** | On-call burden, runbook, dashboards, maintenance. | Control có tạo alert/ticket/rotation burden? |
| **Infrastructure** | Compute, storage, network, licenses, observability. | Chi phí recurring mỗi tháng/năm? |
| **Vendor/partner** | Contract change, support, quota, migration fee. | Có phụ thuộc lịch/vendor approval? |
| **Migration/compatibility** | Dual-run, backfill, data conversion, client upgrade. | Có giai đoạn chạy hai hệ thống? |
| **Testing/validation** | Load test, game day, sandbox, test data. | Cần môi trường và người tham gia bao lâu? |
| **Change risk** | Downtime, regression, data migration risk. | Bản thân action có thể gây incident? |
| **Opportunity cost** | Công việc sản phẩm/tech debt khác bị trì hoãn. | Nếu làm việc này, việc gì không được làm? |
| **Ongoing ownership** | Review controls, renewals, alert tuning, capacity. | Ai giữ control sau khi hoàn thành? |

### 5.1. One-time cost và recurring cost

Một giải pháp có thể rẻ khi triển khai nhưng đắt khi vận hành:

- Thêm một hệ thống monitoring mới cần license, retention và người bảo trì.
- Tách một queue giúp isolation nhưng tạo thêm broker, dashboards và runbooks.
- Tăng replicas giảm CPU nhưng tăng cloud cost và DB connections.
- Thêm manual approval giảm change risk nhưng tăng thời gian recovery.

Tính tổng chi phí trong **time horizon phù hợp**, không chỉ effort ban đầu.

### 5.2. Cost of delay

Cost of delay là chi phí/rủi ro phải chịu khi trì hoãn hành động. Nó có thể gồm:

- Khả năng incident tái diễn trong thời gian chờ.
- Tác động user/business nếu tái diễn.
- Chi phí trực, support và reconciliation.
- Cơ hội bị mất vì service không thể mở rộng an toàn.
- Việc phải duy trì mitigation tạm thời.
- Chi phí phối hợp/rollback lặp lại.

Không cộng toàn bộ các khoản nếu chúng trùng nhau. Cost of delay thường là **ước lượng theo kịch bản**, không phải số kế toán chắc chắn.

### 5.3. Cost of inaction không phải luôn bằng expected loss

Expected loss là một cách lượng hóa tổn thất kỳ vọng khi có dữ liệu likelihood/impact phù hợp. Cost of inaction có thể rộng hơn, gồm chi phí giữ controls tạm, trì hoãn roadmap và exposure tích lũy. Nêu rõ thành phần và giả định để tránh đếm hai lần.

## 6. Expected loss: một công cụ để so sánh rủi ro

Khi có dữ liệu đủ tốt, có thể ước lượng tổn thất kỳ vọng:

\[
\text{Expected annual loss} =
\sum_i P_i(\text{event in period}) \times \text{Impact}_i
\]

Trong đó mỗi kịch bản có likelihood và impact riêng. Với một failure mode đơn giản:

\[
\text{EAL} = \text{Annual event frequency} \times
\text{Average loss per event}
\]

Ví dụ, nếu có 2 sự cố tương tự mỗi năm, mỗi sự cố gây tổn thất ước lượng 40.000 đơn vị tiền, EAL là 80.000/năm. Một hành động tốn 20.000 để giảm tần suất hoặc hậu quả có thể đáng cân nhắc. Nhưng cần kiểm tra **độ tin cậy của tần suất, phân phối severity, chi phí recurring và rủi ro mới do hành động**.

### 6.1. Frequency và probability khác nhau

- **Frequency:** số sự kiện kỳ vọng trong một khoảng thời gian, ví dụ 2 incidents/năm.
- **Probability:** xác suất có ít nhất một sự kiện trong khoảng thời gian đó.

Nếu dùng mô hình Poisson với tần suất trung bình \(\lambda\), xác suất có ít nhất một event trong khoảng thời gian \(t\) là:

\[
P(N(t)\geq 1)=1-e^{-\lambda t}
\]

Đây là mô hình giả định sự kiện độc lập với rate ổn định. Sự cố production thường có **correlation, seasonality, common-cause failure và thay đổi exposure**, nên không áp dụng máy móc.

### 6.2. Expected loss không thể mô tả mọi rủi ro

Expected loss có thể đánh giá thấp:

- Sự kiện hiếm nhưng gây hậu quả không thể chấp nhận.
- Safety/security/privacy hoặc nghĩa vụ pháp lý có ngưỡng bắt buộc.
- Mất niềm tin, uy tín hoặc hệ quả dây chuyền khó quy tiền.
- Tail risk, khi phân phối impact có một số trường hợp cực lớn.
- Rủi ro tương quan, khi nhiều hệ thống cùng phụ thuộc một provider/region.

Vì vậy, dùng expected loss như **một input**, không phải tiêu chuẩn duy nhất. Các ràng buộc cứng có thể yêu cầu xử lý bất kể điểm kinh tế.

### 6.3. Tránh đếm trùng impact

Ví dụ một incident gây downtime, lost orders và support cost. Nếu lost orders đã được tính trong revenue impact, không cộng lại cùng giá trị ở mục business impact. Hãy ghi rõ:

- Direct cost.
- Indirect cost.
- Recovery/engineering cost.
- Contractual/legal exposure.
- Non-financial impact.

Không cần quy đổi mọi hậu quả thành tiền. Có thể dùng **impact class** và rationale nếu dữ liệu tài chính không đáng tin hoặc không phù hợp.

## 7. Ước lượng hiệu quả giảm rủi ro của một action

Một action hiếm khi loại bỏ 100% rủi ro. Cần ước lượng:

1. Action ảnh hưởng likelihood, impact, duration hay detectability?
2. Bao nhiêu phần của failure path được kiểm soát?
3. Control áp dụng cho toàn scope hay chỉ một cohort?
4. Có bypass path?
5. Bằng chứng effectiveness là test, game day hay production observation?
6. Confidence của ước lượng cao, trung bình hay thấp?

### 7.1. Risk reduction theo likelihood

Nếu action giảm xác suất sự cố nhưng impact không đổi:

\[
\Delta R_L = (P_{\text{before}}-P_{\text{after}})\times I
\]

Ví dụ, xác suất kịch bản trong một năm được ước lượng từ 0,20 xuống 0,08, impact score là 80. Điểm risk reduction theo mô hình là:

\[
(0,20-0,08)\times80=9,6
\]

Đây là điểm so sánh trong mô hình đã định nghĩa, không phải đơn vị thiệt hại thực.

### 7.2. Risk reduction theo impact/blast radius

Một bulkhead có thể không giảm xác suất provider lỗi nhưng giới hạn số operations bị ảnh hưởng:

\[
\Delta R_I=P\times(I_{\text{before}}-I_{\text{after}})
\]

Nếu likelihood 0,20; impact score giảm từ 80 xuống 35, risk reduction là 9 điểm theo mô hình. Hành động này vẫn có giá trị dù provider tiếp tục có incident.

### 7.3. Risk reduction theo detectability/duration

Một alert có thể giảm thời gian phát hiện từ 20 phút xuống 3 phút. Impact không nhất thiết giảm tuyến tính theo thời gian; queue growth, traffic và business deadlines có thể phi tuyến. Cần mô hình hóa theo:

- Tốc độ impact tích lũy.
- Tỷ lệ user/transactions mỗi phút.
- Thời gian tới deadline hoặc ngưỡng không thể phục hồi.
- Khả năng containment sau alert.

Nếu chưa có dữ liệu, dùng scenario ranges và ghi confidence. Không tuyên bố alert giảm loss 85% chỉ vì MTTD giảm từ 20 xuống 3 phút.

### 7.4. Controls kết hợp có thể phụ thuộc lẫn nhau

Không cộng cơ học benefit của nhiều actions:

- Alert nhanh chỉ giảm impact nếu có người/automation hành động.
- Bulkhead chỉ hoạt động nếu concurrency budget đúng và không có bypass.
- Retry budget chỉ hiệu quả nếu mọi tầng cùng tuân thủ.
- Idempotency chỉ bảo vệ side effect nếu stable key đi qua toàn flow.

Một portfolio cần kiểm tra **control chain**: detection → decision → containment → recovery. Thiếu một mắt xích có thể làm benefit kỳ vọng giảm mạnh.

## 8. Cost-effectiveness và time-to-benefit

Sau khi ước lượng risk reduction, so với tổng chi phí và thời gian.

### 8.1. Một số cách so sánh

| Chỉ số | Cách tính khái niệm | Dùng để |
|---|---|---|
| **Effort per risk point** | Effort / risk reduction estimate. | So sánh các actions có score tương thích. |
| **Cost per expected loss reduced** | Tổng chi phí / EAL giảm ước lượng. | So sánh economic benefit khi dữ liệu đủ. |
| **Time to benefit** | Thời gian từ quyết định đến guard hoạt động. | Ưu tiên quick containment. |
| **Cost of delay** | Rủi ro/chi phí trong thời gian action chưa có hiệu lực. | Quyết định có cần interim control. |
| **Ongoing cost** | Chi phí vận hành/duy trì trong time horizon. | Tránh chọn giải pháp rẻ lúc đầu nhưng đắt lâu dài. |
| **Change risk** | Rủi ro phát sinh khi triển khai action. | Chọn rollout, migration và rollback. |

### 8.2. Effort không chỉ là engineering days

Một action có thể cần:

- 5 ngày code.
- 3 ngày security/data review.
- 2 tuần chờ vendor contract.
- Một release window.
- 1 tuần dual-run và validation.
- On-call training và recurring maintenance.

Nếu chỉ ghi “5 engineering days”, roadmap có thể thiếu critical path. Dùng **calendar time, effort, dependencies và earliest safe deployment** riêng.

### 8.3. Quick win không mặc định tốt hơn systemic fix

Một alert rẻ có thể phát hiện sớm nhưng không ngăn queue starvation. Một tenant quota cần nhiều tuần có thể giảm blast radius đáng kể. Chọn theo:

- Rủi ro còn lại trong thời gian chờ.
- Khả năng triển khai interim guard.
- Mức độ giảm rủi ro dài hạn.
- Chi phí duy trì và độ phức tạp.

Thường nên kết hợp **containment sớm + systemic improvement** thay vì chỉ chọn một trong hai.

### 8.4. Reversibility và option value

Một action nhỏ, có thể bật/tắt theo scope, có thể tạo lợi ích nhanh và giữ quyền lựa chọn:

- Canary flag theo region.
- Concurrency cap có config guard.
- Alert mới chạy shadow trước khi paging.
- Bounded queue với admission response rõ.

Action khó đảo ngược như migration schema, đổi vendor hoặc tách region cần **spike, staged rollout, compatibility và rollback plan**. Reversibility không tự quyết định priority, nhưng ảnh hưởng change risk và cách triển khai.

### 8.5. Total cost of ownership theo time horizon

Một phép so sánh đơn giản trong ba năm:

\[
\text{TCO}_{3y}=\text{One-time cost}+3\times\text{Annual recurring cost}
\]

Giả sử:

| Phương án | One-time cost | Recurring cost/năm | TCO 3 năm |
|---|---:|---:|---:|
| **A: thêm managed queue** | 30.000 | 18.000 | 84.000 |
| **B: quota và scheduler hiện tại** | 16.000 | 6.000 | 34.000 |
| **C: alert + dashboard** | 5.000 | 2.000 | 11.000 |

Nếu A giảm blast radius nhiều hơn B, không có nghĩa A tự động đáng làm hơn. So sánh thêm **risk reduction, capacity headroom, migration risk, operational burden và thời gian lợi ích bắt đầu**. TCO không bao gồm mọi chi phí cơ hội hoặc tổn thất sự cố; ghi rõ phạm vi tính toán.

## 9. Mô hình chấm điểm: dùng để hỗ trợ, không thay quyết định

Một tổ chức có thể dùng risk matrix hoặc weighted score. Điều quan trọng là **thang đo nhất quán, giả định công khai và không che ràng buộc cứng**.

### 9.1. Risk matrix định tính

| Impact \ Likelihood | Rare | Unlikely | Possible | Likely | Frequent |
|---|---|---|---|---|---|
| **Critical** | High | High | Critical | Critical | Critical |
| **Major** | Medium | High | High | Critical | Critical |
| **Moderate** | Low | Medium | Medium | High | High |
| **Minor** | Low | Low | Medium | Medium | High |

Đây là ví dụ minh họa; tổ chức phải định nghĩa mỗi mức và cách xử lý. Matrix giúp **nhìn nhanh vùng ưu tiên**, nhưng không đủ để chọn giữa hai actions có cost, scope và confidence khác nhau.

### 9.2. Weighted score cho backlog

Một mô hình minh họa có thể chấm mỗi chiều từ 1 đến 5:

\[
S = w_I I + w_L L + w_E E + w_B B + w_D D
\]

Trong đó:

- \(I\): impact severity.
- \(L\): likelihood trong time horizon đã xác định.
- \(E\): exposure/extent.
- \(B\): blast radius.
- \(D\): detectability gap hoặc recovery difficulty.
- \(w\): trọng số được tổ chức phê duyệt, tổng trọng số bằng 1 nếu muốn score nằm trong cùng dải.

Ví dụ:

\[
S=0,30I+0,20L+0,15E+0,20B+0,15D
\]

Score này chỉ phục vụ **sắp xếp tương đối trong cùng rubric**. Không dùng các trọng số mặc định trên như chuẩn chung.

### 9.3. Tính cost-adjusted priority

Có thể so sánh sơ bộ:

\[
P_{\text{efficiency}}=
\frac{\text{Expected risk reduction}\times\text{Confidence}}
{\text{Effort units}\times\text{Time-to-benefit factor}}
\]

Confidence cần có thang định nghĩa, ví dụ 0,5/0,75/0,9 chỉ là hệ số ước lượng. Time-to-benefit factor phải được định nghĩa nhất quán; nếu không, công thức chỉ tạo con số tùy ý.

Không xếp một action safety-critical xuống thấp chỉ vì cost cao. **Hard constraints, regulatory obligations và risk appetite** được xét trước cost efficiency.

### 9.4. Khi nào không nên chấm điểm?

- Rủi ro có thể gây hậu quả không thể chấp nhận hoặc vi phạm bắt buộc.
- Dữ liệu likelihood/impact quá thiếu để chấm có ý nghĩa.
- Actions không độc lập hoặc có dependencies quan trọng.
- Một action là prerequisite cho nhiều actions khác.
- Score che khuất sự bất đồng giữa business và engineering.

Trong các trường hợp này, ghi rationale, scenario và decision owner; dùng workshop hoặc risk review thay cho công thức.

## 10. Ví dụ tính toán: chọn giữa bốn cải tiến sau sự cố queue

### 10.1. Bối cảnh

Một hệ thống fulfillment nhận events tạo đơn và cập nhật trạng thái giao hàng. Một tenant lớn gửi burst làm queue dùng chung tăng nhanh. Worker pool không có quota theo tenant; một số đơn của tenant khác vượt deadline. Alert hiện tại chỉ cảnh báo queue depth tổng sau khi đã cao, không có oldest age theo tenant.

Sau containment, đội xác định bốn candidate actions:

| ID | Action | Mục tiêu chính | Effort ước lượng |
|---|---|---|---:|
| **A** | Thêm per-tenant concurrency quota và weighted scheduling. | Mitigation | 12 engineer-days |
| **B** | Alert oldest age/overdue order theo tenant và region. | Detection | 3 engineer-days |
| **C** | Tách queue theo tenant tier và xây lại consumer topology. | Mitigation/architecture | 35 engineer-days |
| **D** | Tối ưu event handler và giảm thời gian transaction. | Prevention/capacity | 10 engineer-days |

### 10.2. Chấm rủi ro hiện tại

Đội dùng rubric 1–5 đã được thống nhất:

- Impact: 5 là critical.
- Likelihood/exposure: 5 là điều kiện thường gặp trong peak.
- Blast radius: 5 là ảnh hưởng nhiều tenant/region.
- Detectability gap: 5 là phát hiện rất muộn/khó định vị.
- Recoverability difficulty: 5 là phục hồi/đối soát rất khó.

| Risk dimension | Score | Evidence |
|---|---:|---|
| Impact | 4 | Đơn vượt deadline, customer support và fulfillment delay. |
| Likelihood/exposure | 4 | Burst tenant lớn có thể lặp lại trong các campaign. |
| Blast radius | 5 | Queue dùng chung, ảnh hưởng nhiều tenant. |
| Detectability gap | 4 | Alert aggregate phát muộn, không có oldest age. |
| Recovery difficulty | 3 | Có thể replay nhưng cần kiểm tra duplicate và thứ tự. |

Score này mô tả **risk hiện tại**, không phải priority tự động cho một action.

### 10.3. Ước lượng risk reduction

Đội đánh giá từng action theo cùng rubric và evidence:

| Action | Risk reduction estimate | Confidence | Ghi chú |
|---|---:|---:|---|
| **A** | 16 điểm | 0,85 | Quota/weighted scheduling trực tiếp giới hạn tenant starvation; cần test fairness. |
| **B** | 4 điểm | 0,90 | Phát hiện sớm hơn nhưng không tự ngăn queue tăng. |
| **C** | 19 điểm | 0,60 | Isolation mạnh nhưng topology migration phức tạp, chưa kiểm thử đầy đủ. |
| **D** | 10 điểm | 0,80 | Giảm service time, nhưng chưa giải quyết fairness nếu burst vẫn áp đảo. |

### 10.4. Ước lượng chi phí và time-to-benefit

| Action | Engineering effort | Calendar time | Recurring cost/ops | Change risk |
|---|---:|---:|---|---|
| **A** | 12 ngày | 3 tuần | Trung bình: policy/quota review | Trung bình |
| **B** | 3 ngày | 1 tuần | Thấp: alert tuning | Thấp |
| **C** | 35 ngày | 10–14 tuần | Cao: queue topology/operations | Cao |
| **D** | 10 ngày | 4 tuần | Thấp | Trung bình |

### 10.5. Cost-adjusted comparison minh họa

Dùng công thức minh họa:

\[
V=\frac{\text{Risk reduction}\times\text{Confidence}}
{\text{Engineer-days}\times\text{Calendar factor}}
\]

Giả sử calendar factor được quy đổi về cùng đơn vị kế hoạch, tạm dùng 1 cho mọi action để so sánh effort efficiency:

| Action | Tính toán | Value minh họa |
|---|---|---:|
| **A** | \(16\times0,85/12\) | 1,13 |
| **B** | \(4\times0,90/3\) | 1,20 |
| **C** | \(19\times0,60/35\) | 0,33 |
| **D** | \(10\times0,80/10\) | 0,80 |

**B** có value/effort cao nhất, nhưng B chỉ phát hiện sớm hơn, không giảm trực tiếp starvation. Nếu đội chỉ chọn B vì score efficiency, risk lớn vẫn tồn tại. Một lựa chọn hợp lý có thể là **B trước để có tín hiệu sớm, A tiếp theo để giới hạn fairness**, đồng thời giữ D trong roadmap. C có lợi ích isolation cao nhưng cần prototype và phân tích migration trước khi cam kết toàn bộ.

### 10.6. Quyết định portfolio theo capacity

Giả sử quý này có 20 engineer-days cho reliability improvements:

- B (3 ngày) và A (12 ngày) dùng 15 ngày, để lại 5 ngày cho prototype/validation của C hoặc D.
- Nếu C là prerequisite để đáp ứng một hợp đồng bắt buộc, priority có thể thay đổi dù cost efficiency thấp.
- Nếu A có thể rollout canary trong 3 tuần, blast radius giảm sớm trong khi C được thiết kế.
- Nếu B alert quá nhiều false positives, phải tuning trước khi paging.

Không coi phép tính trên là đáp án duy nhất. **Rationale của quyết định** mới là phần cần review: risk reduction, assumptions, residual risk, scope, capacity và owner.

## 11. Phân tích sensitivity và uncertainty

Một score thay đổi mạnh khi giả định thay đổi cần được đánh dấu là **decision-sensitive**.

### 11.1. Hỏi “điều gì sẽ làm thứ tự ưu tiên đảo ngược?”

Với các candidate actions, thử thay đổi:

- Likelihood từ 2 lên 4 nếu campaign peak diễn ra thường xuyên.
- Impact từ 3 lên 5 nếu fulfillment deadline là nghĩa vụ hợp đồng.
- Confidence của action C từ 0,60 lên 0,90 sau prototype.
- Effort của A từ 12 lên 25 ngày nếu scheduler không hỗ trợ weighted fairness.
- Calendar time của B từ 1 tuần lên 6 tuần nếu telemetry platform cần migration.

Nếu thứ tự ưu tiên đảo ngược chỉ vì một giả định chưa xác minh, hãy **thu thập thêm evidence hoặc chạy spike** trước khi cam kết roadmap.

### 11.2. Dùng ranges thay cho một con số chắc chắn

Thay vì ghi:

> Action A mất 12 ngày.

Có thể ghi:

> Effort ước lượng 8–16 engineer-days, confidence trung bình; cần spike 2 ngày để kiểm tra scheduler và migration compatibility.

Với likelihood/impact:

- Low/base/high scenarios.
- Best/base/worst-case impact.
- Confidence và nguồn dữ liệu.
- Điều kiện làm scenario thay đổi.

Ranges giúp thể hiện uncertainty. Không dùng một số trung bình làm mất tail risk.

### 11.3. Value of information

Một spike/test nhỏ có thể giảm uncertainty trước quyết định lớn:

- Load test để biết action D thực sự tăng throughput bao nhiêu.
- Prototype weighted scheduling để xác minh fairness.
- Query audit để biết alert B có thể tính oldest age chính xác không.
- Vendor proof-of-concept để ước lượng cost/lead time của C.

Chi phí spike đáng làm khi **giá trị thông tin có thể thay đổi quyết định hoặc tránh đầu tư sai lớn hơn chi phí thử nghiệm**.

### 11.4. Confidence không phải cảm giác

Một rubric confidence có thể là:

| Mức | Bằng chứng |
|---|---|
| **High** | Đã tái hiện failure mechanism, test control trong điều kiện đại diện, có metrics và reviewer độc lập. |
| **Medium** | Có evidence production và thiết kế hợp lý, nhưng chưa test đủ scope hoặc workload. |
| **Low** | Chủ yếu là giả thuyết, vendor promise hoặc ước lượng chưa kiểm chứng. |

Confidence của **risk estimate** và confidence của **action effectiveness** là hai thứ khác nhau. Có thể chắc chắn rủi ro tồn tại nhưng chưa chắc action đề xuất sẽ giải quyết nó.

## 12. Dependencies, critical path và sequencing

Actions không phải lúc nào cũng độc lập. Một số việc cần hoàn thành theo thứ tự.

### 12.1. Dependency map

Ví dụ triển khai tenant isolation:

~~~mermaid
flowchart TD
    A["Define tenant fairness policy"] --> B["Instrument per-tenant queue age and throughput"]
    B --> C["Prototype weighted scheduler"]
    C --> D["Load/fairness test"]
    D --> E["Canary rollout"]
    E --> F["Progressive rollout"]
    F --> G["Verify tenant outcomes"]
    A --> H["Set risk acceptance and interim guard"]
    H --> E
~~~

Nếu chỉ ghi tổng effort 20 ngày, roadmap có thể bỏ qua thời gian chờ policy, instrumentation hoặc review. Ghi:

- **Predecessor:** action nào phải xong trước.
- **Parallel work:** phần nào có thể làm đồng thời.
- **Critical path:** chuỗi quyết định thời gian hoàn tất.
- **External dependency:** vendor, legal, security, product hoặc platform.
- **Interim control:** guard giảm risk trong thời gian chờ.

### 12.2. Một action có thể là prerequisite cho nhiều risks

Ví dụ chuẩn hóa logical operation IDs có thể hỗ trợ:

- Idempotency và duplicate protection.
- Retry budget theo logical operation.
- Business outcome SLI.
- Payment reconciliation.
- Incident timeline/correlation.

Action nền tảng này có thể có priority cao hơn một alert đơn lẻ dù effort lớn hơn, vì nó mở khóa nhiều controls. Ghi **enablement value** và những actions phụ thuộc.

### 12.3. Tránh dependency cycle

Nếu action A chờ telemetry B, B lại chờ data model C, C lại chờ A, backlog sẽ đứng. Phá vòng bằng:

- Chọn minimal contract/temporary schema.
- Tạo prototype có phạm vi nhỏ.
- Gán decision owner để giải quyết trade-off.
- Dùng interim instrumentation an toàn.

Không để “blocked by another team” tồn tại không có next step.

## 13. Portfolio: cân bằng các loại cải tiến

Một backlog chỉ có detection actions có thể phát hiện mọi vấn đề nhưng vẫn để failure path nguyên vẹn. Một backlog chỉ có prevention có thể giảm xác suất nhưng khi lỗi hiếm xảy ra, đội vẫn không phát hiện/khôi phục được.

### 13.1. Các nhóm portfolio

| Nhóm | Mục đích | Ví dụ |
|---|---|---|
| **Risk containment** | Giảm exposure ngay. | Rate/concurrency cap, feature fallback, queue bound. |
| **Root-cause/systemic prevention** | Loại bỏ weakness dài hạn. | Sửa transaction, idempotency, kiến trúc isolation. |
| **Detection/observability** | Phát hiện sớm và định vị. | User SLI, per-tenant oldest age, no-data alerts. |
| **Recovery/readiness** | Phục hồi an toàn. | Reconciliation, rollback, runbook, backup restore test. |
| **Capacity/resilience** | Giữ headroom và chịu tải/failure. | Load testing, failover capacity, autoscaling guard. |
| **People/process** | Tăng năng lực phối hợp. | Incident command drill, escalation, handoff. |

### 13.2. Portfolio không cần tỷ lệ cố định

Không áp dụng máy móc 40% prevention, 30% mitigation, 20% detection, 10% training. Phân bổ tùy:

- Failure modes nổi bật trong module/service.
- Rủi ro đang tồn tại và residual risk.
- Các control gaps.
- Mức độ trưởng thành và capacity.
- Ràng buộc compliance/business.

Nếu vừa trải qua nhiều incident không được phát hiện kịp, detection có thể được ưu tiên ngắn hạn. Nếu monitoring đã tốt nhưng cùng một failure mechanism lặp lại, cần chuyển đầu tư sang prevention.

### 13.3. Bảo vệ capacity cho reliability work

Nếu reliability improvements luôn cạnh tranh với feature work, các action quan trọng có thể bị trì hoãn. Tổ chức có thể:

- Dành capacity theo quý cho reliability/risk reduction.
- Gắn reliability work vào definition of done của feature.
- Yêu cầu risk review cho thay đổi có blast radius lớn.
- Đưa action bắt buộc vào release gate.
- Công khai residual risks để business sponsor quyết định.

Không đặt quota phần trăm mà không xét capacity và risk profile; cần có cơ chế bảo đảm các việc có priority cao được thực hiện.

## 14. Hard constraints, risk appetite và quyền quyết định

Có những rủi ro không thể được cân bằng bằng điểm cost-effectiveness:

- Vi phạm security/privacy hoặc truy cập dữ liệu sai tenant.
- Mất/nhân đôi giao dịch không thể đối soát.
- Safety impact.
- Nghĩa vụ pháp lý/compliance hoặc hợp đồng.
- Data retention, auditability và disaster recovery bắt buộc.

### 14.1. Hard constraint trước weighted score

Một quy trình có thể:

1. Xác định hard constraints và policy bắt buộc.
2. Loại bỏ phương án không đáp ứng constraint.
3. Đánh giá residual risk của các phương án còn lại.
4. So cost, time, scope và benefit.
5. Ghi decision owner và risk acceptance.

Một action rẻ nhưng vi phạm data correctness không được chọn chỉ vì score efficiency cao.

### 14.2. Risk appetite và risk tolerance

- **Risk appetite:** loại/mức rủi ro tổ chức sẵn sàng chấp nhận để đạt mục tiêu.
- **Risk tolerance:** giới hạn cụ thể có thể đo hoặc vận hành.

Ví dụ: tổ chức có appetite thấp với mất dữ liệu giao dịch; tolerance có thể là không chấp nhận mất logical operations đã accepted. Với recommendation, tổ chức có thể chấp nhận degraded mode trong một cửa sổ ngắn nếu checkout vẫn đúng.

Các giới hạn cần được business, service và risk owners thống nhất, không để on-call tự suy đoán trong incident.

### 14.3. Ai quyết định?

| Quyết định | Người/nhóm thường chịu trách nhiệm |
|---|---|
| Technical design và implementation feasibility | Technical/service owner. |
| Business impact và feature trade-off | Product/business owner. |
| Data/security/privacy constraints | Security/data owner. |
| Capacity/operational cost | Platform/SRE/FinOps hoặc owner tương ứng. |
| Priority giữa nhiều services | Engineering leadership/reliability governance. |
| Accepted residual risk | Người có thẩm quyền theo risk policy. |
| Incident containment trong thời gian ứng phó | Incident Commander theo quyền được ủy quyền. |

Incident Commander có thể điều phối containment, nhưng không tự chấp nhận một residual risk lâu dài ngoài thẩm quyền. Ghi rõ **ai quyết định, dựa trên bằng chứng nào và review khi nào**.

## 15. Cost of delay: khi nào nên làm ngay?

Cost of delay giúp đánh giá rủi ro trong thời gian action chưa có hiệu lực. Nó đặc biệt quan trọng khi action có lead time dài.

### 15.1. Các thành phần

| Thành phần | Ví dụ |
|---|---|
| **Expected incident exposure** | Có thể gặp lại trong peak event sắp tới. |
| **Temporary control cost** | On-call phải theo dõi thủ công, pause workload hoặc tăng capacity dự phòng. |
| **Business opportunity loss** | Không thể mở rộng traffic/tenant vì chưa có isolation. |
| **Repeated recovery cost** | Reconciliation, support, rollback và incident coordination. |
| **Deadline/seasonality** | Campaign, settlement, regulatory window hoặc migration date sắp đến. |
| **Compounding exposure** | Số tenants/operations tăng khiến blast radius lớn hơn theo thời gian. |

### 15.2. Ví dụ

Một hành động tách queue theo tenant cần 8 tuần. Trong thời gian đó có hai campaign lớn. Nếu không có interim concurrency cap, một tenant burst có thể làm starvation nhiều khách hàng. Một cap có thể triển khai trong 4 ngày và giới hạn phần lớn blast radius.

Lộ trình có thể:

1. **Ngay:** áp per-tenant cap với conservative defaults và dashboard theo tenant.
2. **Ngắn hạn:** test weighted scheduler và queue fairness.
3. **Dài hạn:** tách topology nếu evidence cho thấy cap chưa đủ hoặc isolation cần mạnh hơn.

Đây là cách giảm cost of delay trong khi vẫn theo đuổi giải pháp systemic.

### 15.3. Không lấy “ngày incident tiếp theo” làm deadline duy nhất

Nếu không biết khi nào sự cố lặp lại, không có nghĩa trì hoãn là miễn phí. Có thể dựa trên:

- Exposure hiện tại và xu hướng tăng.
- Peak events đã lên lịch.
- Thời gian cần để rollout/test.
- Thời gian giữ interim control.
- Mức độ khó phục hồi nếu xảy ra trong lúc chờ.

Deadline action cần gắn với **mốc rủi ro**, không chỉ ngày sprint kết thúc.

## 16. Quyết định khi nguồn lực không đủ

Không phải mọi high-risk action đều có thể làm đồng thời. Khi capacity hạn chế:

1. Tách việc bắt buộc theo hard constraint khỏi việc có thể cân đối.
2. Chọn interim controls có time-to-benefit ngắn.
3. Bảo vệ capacity cho actions có risk reduction lớn hoặc mở khóa nhiều controls.
4. Chia action lớn thành milestones có giá trị độc lập.
5. Đưa residual risk lên đúng người có thẩm quyền.
6. Đặt review date để đánh giá lại khi assumptions/capacity thay đổi.

### 16.1. Không dùng effort thấp để lấn át impact cao

Một action 1 ngày có score efficiency cao có thể đứng trước action 20 ngày trong backlog, nhưng nếu action 20 ngày xử lý rủi ro mất dữ liệu nghiêm trọng, cần:

- Chọn một phần containment có thể triển khai trước.
- Tạo sponsor và capacity riêng cho systemic fix.
- Ghi residual risk và thời gian exposure.
- Đặt mốc escalation nếu không đạt milestone.

### 16.2. Khi action không khả thi

Nếu vendor không hỗ trợ, platform không có feature hoặc migration không thể hoàn thành trong thời hạn:

- Ghi constraint và bằng chứng.
- Tìm phương án thay thế giảm likelihood/impact/detectability gap.
- Xác định risk acceptance có thời hạn.
- Theo dõi trigger khiến cần đánh giá lại.

“Không làm được” phải chuyển thành **quyết định quản lý rủi ro**, không chỉ để ticket blocked.

## 17. Review và điều chỉnh priority theo thời gian

Priority không phải nhãn bất biến. Nó có thể thay đổi khi:

- Traffic hoặc tenant mix tăng.
- Incident mới xác nhận likelihood cao hơn.
- Một control khác đã giảm residual risk.
- Vendor contract/quota thay đổi.
- Một action dependency bị trễ.
- Một change tạo failure mode mới.
- Chi phí hoặc khả năng triển khai thay đổi.

### 17.1. Reassessment triggers

| Trigger | Việc cần làm |
|---|---|
| Cùng failure mechanism tái diễn | Tăng likelihood/recurrence, review action effectiveness. |
| Blast radius mở rộng | Cập nhật scope và impact score. |
| Interim control bị disable/expired | Đánh giá lại residual risk ngay. |
| Traffic/tenant tăng đáng kể | Recalculate exposure và capacity assumptions. |
| Action không đạt game day | Hạ confidence, thiết kế lại hoặc thêm control. |
| Vendor/platform thay đổi | Review dependencies, cost và feasibility. |
| Action overdue | Tính cost of delay, escalate và xem interim guard. |
| Control drift hoặc owner rời nhóm | Gán lại owner và xác minh control còn hoạt động. |

### 17.2. Không thay priority âm thầm

Khi đổi priority, lưu:

- Priority cũ và mới.
- Ngày thay đổi.
- Evidence/assumptions mới.
- Người đề xuất và người phê duyệt.
- Tác động tới các actions bị đẩy xuống.

Điều này giữ audit và giúp hiểu vì sao roadmap thay đổi.

## 18. Mẫu decision record cho ưu tiên cải tiến

~~~yaml
decision_id: PRI-QUEUE-2026-04
reviewed_at: '2026-12-01T14:00:00+07:00'
service: fulfillment-event-processing
finding:
  incident_id: INC-FULFILL-091
  risk_statement: >-
    Một tenant burst có thể chiếm shared worker pool,
    làm đơn của các tenant khác vượt deadline.
  scope:
    services:
      - event-ingestion
      - fulfillment-worker
    regions:
      - region-a
      - region-b
    tenants_exposed: 'Nhiều tenant dùng chung queue'
  residual_risk:
    likelihood: possible
    impact: major
    blast_radius: multi_tenant
    detectability_gap: high
candidate_actions:
  - id: ACT-A
    title: 'Per-tenant concurrency quota'
    objective: mitigation
    effort_engineer_days: 12
    calendar_weeks: 3
    confidence: 0.85
    expected_risk_reduction: 16
    recurring_cost: medium
    change_risk: medium
  - id: ACT-B
    title: 'Oldest age alert theo tenant'
    objective: detection
    effort_engineer_days: 3
    calendar_weeks: 1
    confidence: 0.90
    expected_risk_reduction: 4
    recurring_cost: low
    change_risk: low
decision:
  selected:
    - ACT-B
    - ACT-A
  deferred:
    - id: ACT-C
      reason: 'Topology migration cần prototype và capacity riêng'
  rationale:
    - 'ACT-B tạo detection nhanh trong tuần đầu'
    - 'ACT-A trực tiếp giảm starvation và blast radius'
  interim_control: 'Giới hạn concurrency tenant lớn theo policy hiện hành'
  residual_risk_owner: 'Fulfillment service owner'
  review_at: '2027-01-15'
approvals:
  engineering: 'Reliability lead'
  business: 'Fulfillment product owner'
  risk: 'Service risk owner'
~~~

Mẫu này dùng để ghi quyết định, không phải runtime configuration. Không lưu dữ liệu nhạy cảm. Các scores phải có rubric và evidence; không copy số minh họa vào hệ thống thật.

## 19. Mẫu backlog item và Definition of Ready

Một action chỉ nên vào committed backlog khi đã đủ thông tin để nhóm thực hiện.

### 19.1. Definition of Ready

- Có incident/finding link và risk statement.
- Có primary objective và scope.
- Có risk dimensions hoặc rationale định tính.
- Có candidate design/approach hoặc spike cần thực hiện.
- Có effort range và calendar dependency sơ bộ.
- Có accountable owner và reviewer.
- Có priority và due date/review date.
- Có acceptance criteria và effectiveness measure.
- Có residual risk/interim control trong thời gian chờ.

### 19.2. Mẫu backlog item

~~~text
Title:
Risk / finding:
Incident reference:
Primary objective:
Secondary benefits:
Control layer:
Scope (service / region / tenant / journey):
Risk dimensions:
  likelihood:
  impact:
  exposure:
  blast radius:
  detectability:
  recoverability:
Existing controls:
Residual risk:
Proposed change:
Expected risk reduction:
Confidence and assumptions:
Effort range:
Calendar time / critical path:
One-time cost:
Recurring cost:
Cost of delay:
Change risk / rollback:
Dependencies / blockers:
Accountable owner:
Contributors / reviewer:
Business / security approver:
Due date / review date:
Acceptance criteria:
Effectiveness measures:
Evidence links:
Decision / residual-risk approval:
~~~

### 19.3. Definition of Done

- Implementation evidence được lưu.
- Acceptance criteria đã pass.
- Verifier độc lập hoặc người có thẩm quyền đã xác nhận.
- Game day/controlled test hoàn thành nếu risk yêu cầu.
- Metrics/dashboards/runbooks được cập nhật.
- Rollback hoặc safe fallback đã được kiểm tra khi phù hợp.
- Residual risk và ongoing owner được ghi.
- Action được liên kết với finding/incident gốc.

## 20. Governance: ai điều phối portfolio cải tiến?

Ở quy mô nhiều service, action items sau incident dễ trùng lặp, cạnh tranh nguồn lực hoặc bị bỏ quên. Cần một cơ chế review ở cấp service và cấp tổ chức.

### 20.1. Service-level review

Service owner và reliability lead thường:

- Review findings mới.
- Xác nhận failure mechanism và residual risk.
- Deduplicate action items.
- Đề xuất priority và effort.
- Theo dõi owner/dependencies.
- Xác nhận acceptance/effectiveness.

### 20.2. Cross-service/reliability review

Nhóm điều phối cấp tổ chức có thể:

- So sánh rủi ro giữa các services theo policy.
- Phân bổ capacity cho systemic/platform controls.
- Xử lý dependency conflicts.
- Escalate hard constraints và accepted risks.
- Theo dõi overdue high-risk actions.
- Đánh giá trends recurrence/blast radius.

### 20.3. Không tập trung hóa mọi quyết định kỹ thuật

Governance nên đặt **guardrails, priority policy, risk appetite và escalation**, còn service owners chịu trách nhiệm technical design trong phạm vi. Nếu mọi action phải qua một hội đồng lớn, time-to-risk-reduction có thể tăng. Chỉ escalate khi scope, cost, cross-service dependency hoặc residual risk vượt thẩm quyền.

## 21. Các chỉ số theo dõi chất lượng ưu tiên

Không đánh giá chương trình chỉ bằng số ticket đóng. Có thể theo dõi:

| Metric | Điều muốn biết | Cảnh báo diễn giải |
|---|---|---|
| **Risk-weighted overdue actions** | Bao nhiêu rủi ro quan trọng đang quá hạn? | Cần rubric risk nhất quán. |
| **Time to first risk reduction** | Từ finding tới khi guard đầu tiên hoạt động mất bao lâu? | Không đồng nghĩa root cause đã được sửa. |
| **Verified action ratio** | Bao nhiêu actions có acceptance/effectiveness evidence? | Không chỉ dùng state Done. |
| **Residual risk accepted** | Bao nhiêu risk được chấp nhận và đến hạn review? | Acceptance không phải xóa rủi ro. |
| **Recurrence by mechanism** | Failure mechanisms nào tiếp tục lặp? | Taxonomy và exposure phải ổn định. |
| **Blast-radius trend** | Tác động có thu hẹp qua thời gian? | Cần phân đoạn và severity context. |
| **Cost per risk reduction** | Chi phí đầu tư so với benefit ước lượng. | Giả định và confidence phải rõ. |
| **Dependency delay** | Actions bị chậm vì team/vendor/platform nào? | Tránh biến metric thành blame. |
| **Control drift** | Controls có bị disable hoặc mất owner? | Cần inventory có scope phù hợp. |

### 21.1. Không khuyến khích hành vi tối ưu sai

- Không đặt mục tiêu “đóng 100% actions” nếu làm tăng ticket đóng hình thức.
- Không thưởng đội có ít incidents nếu họ giảm logging/alert hoặc thay taxonomy.
- Không phạt team có nhiều findings; báo cáo trung thực là nền tảng cải tiến.
- Không ép mọi service dùng cùng ngưỡng cost/risk nếu business criticality khác.
- Không dùng score như ranking cá nhân hoặc cơ sở đổ lỗi.

Metrics phải phục vụ **học hỏi, phân bổ nguồn lực và giảm rủi ro**, không tạo động cơ che giấu incident.

## 22. Kịch bản workshop ưu tiên sau postmortem

Một workshop 60–90 phút có thể tổ chức:

1. **10 phút — Context:** incident impact, timeline và scope.
2. **15 phút — Risk decomposition:** trigger, likelihood, impact, exposure, blast radius, detectability, recoverability.
3. **15 phút — Candidate actions:** prevention/mitigation/detection, control layer và dependencies.
4. **15 phút — Cost and confidence:** effort ranges, recurring cost, change risk, cost of delay, evidence confidence.
5. **10 phút — Portfolio:** hard constraints, priority matrix, capacity và sequencing.
6. **10 phút — Ownership:** owner, due date, acceptance, verifier và residual-risk approver.
7. **5 phút — Decision log:** rationale, assumptions và next review.

### 22.1. Quy tắc workshop

- Phân biệt evidence với giả thuyết.
- Cho phép bất đồng về risk estimate; ghi lại rationale.
- Không để người nói lớn nhất quyết định score.
- Mời business/data/security owners khi tác động liên quan.
- Tách quick containment khỏi systemic fix.
- Không dùng điểm số để phủ quyết hard constraints.
- Kết thúc bằng decision record và người chịu trách nhiệm.

## 23. PromQL minh họa cho backlog và hiệu quả cải tiến

Các metric dưới đây là **tên giả định**. Cần xác minh instrumentation, labels, state semantics, source và denominator trước khi dùng trong production dashboard. Issue tracker không phải Prometheus mặc định; các series action có thể được export qua reporting pipeline.

### 23.1. Action items quá hạn theo objective và priority

~~~promql
sum by (objective, priority, owner_team) (
  action_items_overdue
)

sum by (objective, service) (
  action_items{state="verifying"}
)

sum by (objective, service) (
  action_items{state="accepted_risk"}
)
~~~

Nếu một action có nhiều labels hoặc được export từ nhiều nguồn, phải tránh đếm trùng. Owner team nên là dimension được quản trị; không đưa mô tả ticket hoặc tên cá nhân tùy ý vào labels.

### 23.2. Tỷ lệ actions có verification evidence

~~~promql
sum by (objective) (
  action_items{state="done", verification="passed"}
)
/
clamp_min(
  sum by (objective) (
    action_items{state=~"implemented|verifying|done"}
  ),
  0.000001
)
~~~

Tỷ lệ này chỉ có ý nghĩa nếu state và verification được cập nhật đúng. Nếu mẫu số bằng 0, dashboard cần hiển thị **no-data**, không diễn giải thành 0% hoặc 100%.

### 23.3. Time-to-risk-reduction

~~~promql
histogram_quantile(
  0.50,
  sum by (le, objective, service) (
    rate(action_time_to_first_guard_seconds_bucket[30d])
  )
)

histogram_quantile(
  0.90,
  sum by (le, objective, service) (
    rate(action_time_to_verified_effectiveness_seconds_bucket[30d])
  )
)
~~~

Phân biệt thời gian tới **guard đầu tiên** và thời gian tới **effectiveness đã verify**. Một interim cap có thể giảm exposure sớm trong khi systemic architecture change vẫn đang thực hiện.

### 23.4. Recurrence và blast radius

~~~promql
sum by (failure_mechanism, severity) (
  increase(incidents_declared_total[90d])
)

sum by (failure_mechanism, service) (
  increase(incident_impacted_logical_operations_total[90d])
)

max by (failure_mechanism, service) (
  incident_impacted_tenant_count
)
~~~

Recurrence label phải thuộc taxonomy được review. Nếu một incident có nhiều mechanisms, metric có thể đếm incident ở nhiều nhóm; giải thích semantics và không cộng tổng một cách máy móc.

## 24. SQL phân tích cost, priority và action aging

Các truy vấn dùng **schema PostgreSQL giả định**:

- risk_register: risk_id, service, failure_mechanism, likelihood_score, impact_score, exposure_score, blast_radius_score, detectability_gap_score, residual_risk, owner, reviewed_at.
- improvement_actions: action_id, risk_id, objective, priority, state, owner_team, effort_days_low, effort_days_high, calendar_days, one_time_cost, annual_recurring_cost, expected_risk_reduction, confidence, created_at, due_at, verified_at.

### 24.1. Action backlog theo risk và effort range

~~~sql
SELECT
    a.objective,
    a.priority,
    a.owner_team,
    COUNT(*) AS action_count,
    SUM(a.effort_days_low) AS effort_days_low,
    SUM(a.effort_days_high) AS effort_days_high,
    SUM(a.one_time_cost) AS one_time_cost,
    SUM(a.annual_recurring_cost) AS annual_recurring_cost
FROM improvement_actions a
WHERE a.state NOT IN ('done', 'cancelled', 'merged')
GROUP BY a.objective, a.priority, a.owner_team
ORDER BY
    CASE a.priority
      WHEN 'critical' THEN 1
      WHEN 'high' THEN 2
      WHEN 'medium' THEN 3
      ELSE 4
    END,
    action_count DESC;
~~~

Không cộng effort ranges thành cam kết lịch nếu các actions chạy song song hoặc dùng chung contributors. Effort, calendar time và recurring cost phải báo riêng.

### 24.2. Risk register cần review lại

~~~sql
SELECT
    risk_id,
    service,
    failure_mechanism,
    likelihood_score,
    impact_score,
    exposure_score,
    blast_radius_score,
    detectability_gap_score,
    residual_risk,
    owner,
    reviewed_at
FROM risk_register
WHERE reviewed_at < CURRENT_DATE - INTERVAL '90 days'
ORDER BY impact_score DESC, blast_radius_score DESC;
~~~

Chu kỳ 90 ngày là ví dụ. Risk có thể cần review ngay sau incident mới, traffic shift hoặc control drift; không đợi tới lịch định kỳ.

### 24.3. So sánh expected value ước lượng

~~~sql
SELECT
    action_id,
    objective,
    effort_days_low,
    effort_days_high,
    expected_risk_reduction,
    confidence,
    CASE
      WHEN effort_days_high > 0
      THEN expected_risk_reduction * confidence / effort_days_high
      ELSE NULL
    END AS conservative_risk_reduction_per_effort_day
FROM improvement_actions
WHERE state NOT IN ('done', 'cancelled', 'merged')
ORDER BY conservative_risk_reduction_per_effort_day DESC NULLS LAST;
~~~

Đây là chỉ số so sánh thô, không tính hard constraints, cost of delay, calendar dependencies, recurring cost hoặc interaction giữa controls. Không dùng để tự động quyết định priority.

## 25. Những sai lầm khi ưu tiên cải tiến

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| **Chọn việc dễ nhất trước.** | Rủi ro lớn có thể tiếp tục tồn tại. | So risk reduction và cost of delay. |
| **Chọn action có score cao nhất máy móc.** | Hard constraints/dependencies bị bỏ qua. | Review rationale, confidence và risk appetite. |
| **Dùng incident severity làm priority cho mọi ticket.** | Action không liên quan trực tiếp bị ưu tiên sai. | Chấm residual risk của từng finding/action. |
| **Chỉ nhìn likelihood.** | Rủi ro hiếm nhưng hậu quả nghiêm trọng bị hạ thấp. | Impact class và hard constraints. |
| **Chỉ nhìn số users.** | Cohort nhỏ nhưng critical hoặc dữ liệu nhạy cảm bị bỏ qua. | Business criticality, data/safety impact. |
| **Gộp exposure và blast radius.** | Hiểu sai isolation và phạm vi lan truyền. | Đánh giá riêng khả năng tiếp xúc và propagation. |
| **Chỉ tính engineering days.** | Bỏ sót recurring cost, vendor, migration và calendar delay. | Total cost of ownership và critical path. |
| **Không tính cost of delay.** | Interim controls kéo dài, exposure tích lũy. | Ghi risk trong thời gian chờ và milestone. |
| **Ước lượng một con số chính xác giả.** | Score thay đổi mạnh theo giả định nhưng không ai biết. | Ranges, confidence và sensitivity analysis. |
| **Cộng benefit của các controls phụ thuộc.** | Đánh giá quá cao hiệu quả portfolio. | Mô hình control chain và test tích hợp. |
| **Không ghi recurring cost.** | Giải pháp triển khai xong nhưng không ai duy trì. | Gán operational owner và budget. |
| **Chờ systemic fix mới làm containment.** | Rủi ro không được giảm trong nhiều tuần/tháng. | Interim guard có expiry và roadmap. |
| **Containment trở thành giải pháp vĩnh viễn.** | Residual risk và operational burden không được xử lý. | Parent risk, review date và systemic milestone. |
| **Không có risk owner.** | Không ai chấp nhận residual risk khi action bị hoãn. | Gán accountable risk owner và approver. |
| **Accepted risk không có expiry.** | Rủi ro bị quên. | Approver, rationale, review/expiry date. |
| **Đo số ticket đóng.** | Khuyến khích đóng việc dễ, không chứng minh giảm risk. | Verified effectiveness và outcome trends. |

## 26. Runbook nhanh để ưu tiên backlog cải tiến

~~~text
1. COLLECT
   Incident evidence, findings, existing controls, user/data impact.

2. DEFINE RISK
   Trigger, contributing conditions, propagation, scope, residual risk.

3. DECOMPOSE
   Likelihood, impact, exposure, blast radius, duration,
   detectability, recoverability and recurrence.

4. CHECK CONSTRAINTS
   Safety, security, privacy, compliance, contracts, SLO, data invariants.

5. GENERATE OPTIONS
   Prevention / mitigation / detection / recovery.
   Interim guard and systemic change.

6. ESTIMATE BENEFIT
   Risk reduction, confidence, scope, time-to-benefit, dependencies.

7. ESTIMATE COST
   Engineering, operations, infrastructure, vendor, migration,
   recurring cost, change risk and opportunity cost.

8. ASSESS DELAY
   Exposure while waiting, upcoming peak, temporary-control burden.

9. PRIORITIZE PORTFOLIO
   Risk matrix, scenarios, hard constraints, capacity and sequencing.

10. ASSIGN
    Accountable owner, contributors, reviewer, approver, verifier.

11. DEFINE ACCEPTANCE
    Testable criteria, effectiveness measures, rollback and evidence.

12. REVIEW
    Overdue actions, residual risk, control drift, recurrence and expiry.
~~~

### Checklist cho người chủ trì risk review

- [ ] Mỗi action liên kết với finding/risk statement có evidence?
- [ ] Likelihood có time horizon và exposure?
- [ ] Impact gồm user, data, security, safety, contract và recovery cost?
- [ ] Exposure và blast radius được đánh giá riêng?
- [ ] Existing controls đã được kiểm tra effectiveness, không chỉ existence?
- [ ] Residual risk sau interim mitigation được ghi?
- [ ] Hard constraints/risk appetite được xét trước cost score?
- [ ] Expected risk reduction có confidence và assumptions?
- [ ] Có sensitivity analysis cho giả định quyết định thứ tự?
- [ ] Chi phí gồm engineering, operations, infrastructure, vendor, migration và recurring?
- [ ] Cost of delay và time-to-benefit được đánh giá?
- [ ] Dependencies/critical path và calendar time đã rõ?
- [ ] Portfolio có cả containment, systemic prevention, detection và recovery readiness?
- [ ] Một accountable owner, verifier và risk approver đã được chỉ định?
- [ ] Acceptance/effectiveness criteria có thể kiểm chứng?
- [ ] Accepted risk có rationale, expiry và trigger reassessment?

### Decision flow

~~~mermaid
flowchart TD
    A["Finding + evidence"] --> B["Risk statement và residual risk"]
    B --> C{"Hard constraint / mandatory obligation?"}
    C -->|"Có"| D["Đưa vào priority bắt buộc, xác định deadline và owner"]
    C -->|"Không"| E["Ước lượng likelihood, impact, exposure, blast radius"]
    E --> F["Tạo candidate actions và risk reduction"]
    F --> G["Ước lượng confidence, cost, time-to-benefit, dependencies"]
    G --> H{"Có interim guard giảm exposure sớm?"}
    H -->|"Có"| I["Triển khai guard có expiry và verify"]
    H -->|"Không"| J["Lập sequencing theo critical path"]
    I --> J
    D --> K["Capacity / portfolio review"]
    J --> K
    K --> L["Owner + acceptance + effectiveness measure"]
    L --> M["Implement, test và review residual risk"]
~~~

## 27. Bài tập tự kiểm tra và đáp án

### Bài 1 — Incident severity và action priority

Một incident SEV1 có 12 findings. Có phải cả 12 actions đều phải P1?

**Đáp án:** **Không.** Đánh giá residual risk và hiệu quả của từng action. Action xử lý nguyên nhân/impact nghiêm trọng có thể P1; dashboard phụ hoặc tài liệu có thể priority thấp hơn.

### Bài 2 — Likelihood và impact

Failure A có likelihood cao nhưng impact nhỏ; failure B likelihood thấp nhưng có thể làm mất dữ liệu thanh toán không thể phục hồi. Chỉ xếp theo likelihood có đúng không?

**Đáp án:** **Không.** Phải xét impact, hard constraints, data integrity, exposure và recoverability. Failure B có thể được ưu tiên cao dù hiếm.

### Bài 3 — Exposure và blast radius

Một queue được nhiều tenants sử dụng nhưng có per-tenant isolation tốt. Exposure và blast radius có giống nhau không?

**Đáp án:** **Không.** Exposure cao vì nhiều tenants dùng queue; blast radius có thể thấp hơn nhờ isolation. Cần test xem isolation có thực sự hoạt động.

### Bài 4 — Residual risk

Đội đã thêm global concurrency cap nhưng một tenant lớn vẫn có thể chiếm 80% slots. Có thể ghi risk bằng 0 không?

**Đáp án:** **Không.** Control tồn tại nhưng chưa bảo vệ fairness. Residual risk còn lại cần per-tenant cap/weighted scheduling hoặc risk acceptance.

### Bài 5 — Expected annual loss

Một failure mode được ước lượng xảy ra 2 lần/năm, mỗi lần impact 40.000 đơn vị tiền. Expected annual loss theo mô hình đơn giản là bao nhiêu?

**Đáp án:** \(2\times40.000=80.000\) đơn vị/năm. Đây là kỳ vọng theo giả định, không phải cam kết tổn thất thực tế.

### Bài 6 — Risk reduction

Likelihood giảm từ 0,20 xuống 0,08, impact score 80. Risk reduction theo công thức likelihood là bao nhiêu?

**Đáp án:** \((0,20-0,08)\times80=9,6\) điểm mô hình.

### Bài 7 — Mitigation thay vì prevention

Thêm bulkhead để khi provider lỗi, recommendation không chiếm worker slots của checkout. Hành động thuộc mục tiêu nào?

**Đáp án:** **Mitigation**, vì giới hạn propagation/blast radius khi provider lỗi. Nó không loại bỏ khả năng provider bị lỗi.

### Bài 8 — Detection không đủ

Một alert mới phát hiện queue backlog sớm hơn nhưng không có bounded queue hoặc admission control. Rủi ro nào còn lại?

**Đáp án:** Alert giúp detection nhưng backlog vẫn có thể tăng và làm hệ thống cạn tài nguyên. Cần mitigation và prevention phù hợp.

### Bài 9 — Cost of delay

Một migration cần 8 tuần; peak event sẽ diễn ra sau 2 tuần. Nên chờ migration xong mới giảm rủi ro?

**Đáp án:** Không nhất thiết. Xem xét interim guard có thể triển khai nhanh, như per-tenant cap hoặc bounded queue, rồi tiếp tục migration systemic.

### Bài 10 — Engineering effort và calendar time

Action cần 5 engineer-days nhưng phải chờ vendor 4 tuần. Có thể ghi thời gian hoàn thành là 5 ngày?

**Đáp án:** **Không.** Effort và calendar time khác nhau. Ghi 5 engineer-days, 4 tuần chờ vendor và critical path riêng.

### Bài 11 — Weighted score

Action A có score 90, action B có score 70, nhưng B là bắt buộc theo compliance. Chọn A trước có đúng không?

**Đáp án:** **Không mặc định.** Hard constraint/compliance được xét trước weighted score. B cần được xử lý theo deadline nghĩa vụ.

### Bài 12 — Confidence

Một action có expected risk reduction cao nhưng confidence thấp vì chưa prototype. Bước tiếp theo?

**Đáp án:** Chạy spike/prototype hoặc test có phạm vi nhỏ để tăng value of information trước khi commit đầu tư lớn.

### Bài 13 — Cost-adjusted priority

Action A giảm 16 risk points, confidence 0,85, effort 12 ngày. Value/effort theo mô hình là bao nhiêu?

**Đáp án:** \(16\times0,85/12\approx1,13\) risk points ước lượng trên engineer-day. Chỉ so được nếu cùng rubric và assumptions.

### Bài 14 — Action rẻ nhưng không giảm risk chính

Alert B có value/effort cao nhất, nhưng chỉ phát hiện sớm và không ngăn tenant starvation. Có nên chỉ chọn B?

**Đáp án:** **Không nhất thiết.** Có thể làm B trước để tăng detection, nhưng cần chọn thêm A hoặc control khác để giảm blast radius trực tiếp.

### Bài 15 — Recurring cost

Tách queue theo tenant giúp isolation nhưng cần vận hành 40 queues riêng. Những chi phí nào phải tính?

**Đáp án:** Broker/storage, monitoring, on-call, retention, tooling, capacity, upgrade, incident response và operational ownership; không chỉ migration effort.

### Bài 16 — Accepted risk

Một risk được chấp nhận vì chưa có capacity, nhưng không có owner/review date. Thiếu gì?

**Đáp án:** Người có thẩm quyền, rationale, residual risk, interim control, expiry/review date và trigger tái đánh giá.

### Bài 17 — Portfolio

Backlog chỉ có detection actions và rất ít prevention/mitigation. Rủi ro?

**Đáp án:** Đội có thể biết sự cố sớm nhưng failure mechanism và blast radius vẫn còn. Cần cân bằng portfolio theo failure modes thực tế.

### Bài 18 — Dependency

Action A cần tenant policy; action B xây scheduler theo policy đó. Sequencing?

**Đáp án:** A phải chốt policy trước; có thể làm prototype scheduler song song nhưng không commit behavior cuối trước khi policy rõ. Ghi predecessor/critical path.

### Bài 19 — Đo effectiveness

PR đã merge và ticket Done, nhưng chưa có test/game day chứng minh cap giới hạn starvation. Có thể xem action hiệu quả chưa?

**Đáp án:** **Chưa.** Implementation complete khác effectiveness. Chuyển verifying, chạy test fairness/load và lưu evidence.

### Bài 20 — Chọn hành động theo scope

Một bug chỉ ảnh hưởng một tenant nhưng gây sai dữ liệu tài chính; một alert aggregate ảnh hưởng mọi service. Hành động nào luôn ưu tiên hơn?

**Đáp án:** Không có câu trả lời tự động. Bug dữ liệu có thể là hard constraint và cần priority cao; alert aggregate có thể có benefit rộng. Cần xét impact, likelihood, residual risk, scope, cost, confidence và obligations; không dùng số tenants làm tiêu chí duy nhất.

## 28. Kết luận

**Ưu tiên cải tiến là quyết định giảm rủi ro còn lại trong giới hạn nguồn lực, thời gian và chi phí.** Hãy bắt đầu từ risk statement, phân rã likelihood, impact, exposure, blast radius, detectability và recoverability; sau đó xác định controls hiện có và residual risk. Đánh giá từng action theo mức risk reduction kỳ vọng, confidence, scope, engineering/operational/recurring cost, change risk, dependencies và cost of delay.

Risk matrix, expected-loss model và weighted scoring giúp so sánh, nhưng không thay thế hard constraints, risk appetite, business judgment và quyền chấp nhận rủi ro. Khi uncertainty cao, dùng ranges, sensitivity analysis và spike để thu thập thông tin. Khi systemic fix cần nhiều tuần, chọn interim containment có guard, owner và expiry để giảm exposure trong thời gian chờ. Khi action phụ thuộc nhiều nhóm, lập critical path và sequencing thay vì chỉ cộng engineer-days.

Một portfolio tốt cân bằng **containment, systemic prevention, detection, recovery readiness và năng lực vận hành**. Mỗi action cần accountable owner, acceptance criteria, effectiveness measures và evidence. Review priority khi recurrence, traffic, dependencies hoặc controls thay đổi; không coi ticket đóng là bằng chứng rủi ro đã giảm. Mục tiêu cuối cùng là đầu tư đúng nơi để **sự cố ít có khả năng xảy ra hơn, phạm vi/hậu quả nhỏ hơn và đội ngũ phát hiện, xử lý với độ tin cậy cao hơn**.
