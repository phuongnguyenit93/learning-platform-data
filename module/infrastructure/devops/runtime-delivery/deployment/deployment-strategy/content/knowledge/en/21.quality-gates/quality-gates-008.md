# Quản lý ngoại lệ có thời hạn và ghi nhận lý do vượt cổng kiểm soát

Trong module `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`, quality gate là điều kiện kiểm tra trước hoặc trong khi phát hành nhằm ngăn phiên bản không đạt yêu cầu đi tiếp đến môi trường hoặc phạm vi người dùng lớn hơn. Gate có thể kiểm tra test, bảo mật, chất lượng mã, tương thích dữ liệu, health check, error rate, latency, quan sát và mức độ sẵn sàng rollback.

Trong thực tế, đôi khi một gate không đạt vì dữ liệu kiểm tra bị thiếu, hệ thống đo lường tạm thời gián đoạn hoặc một lỗi đã được đánh giá có phạm vi ảnh hưởng thấp và có biện pháp kiểm soát. Khi đó nhóm có thể cần một ngoại lệ (exception/waiver) để tiếp tục một bước phát hành có giới hạn. Ngoại lệ không có nghĩa là bỏ qua kiểm soát vô thời hạn. Nó phải nêu rõ gate nào không đạt, lý do, bằng chứng, phạm vi, người chịu trách nhiệm, biện pháp giảm thiểu và thời điểm tự hết hiệu lực.

Quản lý ngoại lệ tốt giúp quyết định phát hành có thể kiểm tra lại: ai đã cho phép, cho phép điều gì, trong môi trường nào, trong bao lâu, dựa trên bằng chứng nào và điều kiện nào khiến ngoại lệ bị thu hồi. Nếu thiếu những thông tin này, một quyết định tạm thời rất dễ trở thành đường tắt vĩnh viễn hoặc bị áp dụng nhầm cho artifact và môi trường khác.

## 1. Quality gate và exception khác nhau như thế nào?

Quality gate là một quy tắc quyết định. Nó đánh giá dữ liệu hoặc trạng thái rồi trả về kết quả như Pass, Fail, Warning hoặc Insufficient Data. Exception là một quyết định có thẩm quyền cho phép một phạm vi cụ thể tiếp tục dù một gate đang Fail hoặc chưa đủ dữ liệu, trong những điều kiện đã ghi nhận.

| Khái niệm | Câu hỏi được trả lời | Ví dụ |
|---|---|---|
| Quality gate | Điều kiện phát hành có đạt không? | Tỷ lệ lỗi canary dưới ngưỡng và đủ mẫu |
| Warning | Có dấu hiệu cần chú ý nhưng chưa chặn tự động không? | Coverage giảm nhẹ so với baseline |
| Insufficient data | Có đủ dữ liệu tin cậy để đánh giá không? | Telemetry đến chậm hoặc thiếu label version |
| Exception / waiver | Ai cho phép tiếp tục dù gate chưa đạt, trong phạm vi nào và đến khi nào? | Cho phép triển khai canary 2% trong 30 phút khi dashboard chính bị trễ, với health check độc lập và on-call giám sát |
| Remediation | Ai sẽ sửa nguyên nhân và khi nào? | Khôi phục collector và chạy lại phân tích trước khi promote |

Không nên đổi trạng thái Fail thành Pass chỉ để pipeline chạy tiếp. Gate vẫn phải lưu kết quả thật; hệ thống ghi nhận một quyết định exception riêng và liên kết nó với lần chạy pipeline. Nhờ đó báo cáo sau này vẫn cho thấy gate nào thất bại và vì sao phát hành được phép tiếp tục.

## 2. Phân loại gate trước khi xác định gate nào có thể được miễn

Không phải gate nào cũng phù hợp để tạo ngoại lệ. Trước tiên cần phân loại theo hậu quả nếu phát hành tiếp khi điều kiện chưa đạt.

| Nhóm gate | Ví dụ | Cách xử lý ngoại lệ |
|---|---|---|
| Bảo vệ an toàn/bảo mật bắt buộc | Lộ secret, xác thực bị vô hiệu, lỗ hổng có khai thác đang hoạt động, vi phạm quyền truy cập | Thường là hard stop; chỉ quy trình khẩn cấp được phê duyệt riêng mới có thể thay đổi cách xử lý, không được tắt kiểm tra cốt lõi |
| Tính đúng đắn dữ liệu/nghiệp vụ | Migration có nguy cơ mất dữ liệu, thanh toán sai, ghi trùng đơn hàng | Không miễn khi chưa có biện pháp bảo vệ và phương án phục hồi được chứng minh |
| Độ tin cậy vận hành | Health check fail, error rate vượt hard threshold, crash loop | Dừng hoặc rollback theo runbook; ngoại lệ chỉ phù hợp nếu chứng minh tín hiệu sai và có kiểm tra độc lập |
| Chất lượng kỹ thuật | Test không liên quan đến thay đổi bị flaky, coverage giảm nhẹ | Có thể xem xét ngoại lệ hẹp nếu lỗi test được xác định và phần rủi ro còn lại được kiểm tra |
| Dữ liệu quan sát/phân tích | Telemetry thiếu nhãn, dữ liệu đến chậm, sample size chưa đủ | Có thể giữ exposure ở mức giới hạn nếu có tín hiệu độc lập, nhưng không được kết luận metric chưa đủ dữ liệu là đạt |
| Quy trình/phê duyệt | Thiếu một xác nhận hành chính hoặc tài liệu chưa đồng bộ | Chỉ xem xét khi chính sách cho phép và có người chịu trách nhiệm hoàn tất trước hạn |

Một số tổ chức quy định rõ gate không thể miễn, chẳng hạn kiểm soát pháp lý, bảo vệ dữ liệu hoặc xác minh chữ ký artifact. Danh sách này phải được định nghĩa ở cấp policy của tổ chức. Người trực phát hành không tự ý phân loại một hard gate thành soft gate trong lúc incident.

## 3. Nguyên tắc của một ngoại lệ an toàn

Một exception cần đáp ứng các nguyên tắc sau:

1. **Cụ thể:** chỉ rõ gate, rule ID, lần chạy, artifact/version, service và môi trường chịu ảnh hưởng.
2. **Có lý do:** giải thích nguyên nhân gate không đạt và vì sao tiếp tục là quyết định hợp lý trong tình huống hiện tại.
3. **Có bằng chứng:** đính kèm log, kết quả test, dashboard, incident hoặc phân tích rủi ro có thể kiểm tra.
4. **Có phạm vi nhỏ:** giới hạn theo service, version, environment, region, cohort hoặc tỷ lệ traffic cần thiết.
5. **Có thời hạn:** đặt thời điểm hết hạn rõ ràng theo UTC; không dùng “đến khi có thông báo mới”.
6. **Có người sở hữu:** chỉ định người yêu cầu, người phê duyệt và owner khắc phục.
7. **Có biện pháp bù:** nêu kiểm tra thay thế, guardrail, giám sát tăng cường và rollback trigger.
8. **Có audit:** lưu trạng thái gate gốc và quyết định exception riêng, không xóa dấu vết thất bại.
9. **Tự hết hiệu lực:** pipeline phải từ chối dùng exception sau expiry hoặc khi artifact/phạm vi không còn khớp.
10. **Có điều kiện thu hồi:** định nghĩa tình huống phải dừng ngay, kể cả trước thời điểm hết hạn.

Ngoại lệ càng rộng, càng lâu và càng liên quan đến dữ liệu hoặc bảo mật thì mức phê duyệt càng cao. Không tạo một exception global cho mọi version chỉ vì một lần deploy gặp sự cố.

## 4. Ghi nhận lý do vượt gate

Phần lý do cần đủ thông tin để một người không tham gia quyết định ban đầu vẫn hiểu được hoàn cảnh và đánh giá lại được.

### 4.1. Cấu trúc lý do

Một bản ghi tốt nên trả lời:

- **What failed?** Gate nào không đạt, rule/threshold nào bị vi phạm và kết quả thực tế là gì?
- **Why did it fail?** Nguyên nhân đã xác định hay vẫn là giả thuyết? Có phải lỗi sản phẩm, môi trường kiểm thử hay pipeline đo lường?
- **Why proceed?** Vì sao tiếp tục trong phạm vi giới hạn ít rủi ro hơn việc chờ sửa hoàn toàn? Lợi ích và hậu quả nếu chờ là gì?
- **What evidence supports this?** Có log, test bổ sung, trace, dashboard hoặc incident record nào xác nhận nhận định?
- **What remains unknown?** Rủi ro nào chưa loại trừ được và dữ liệu nào còn thiếu?
- **How is risk reduced?** Có guardrail, traffic cap, canary, read-only mode, backup hoặc người giám sát nào?
- **Who owns remediation?** Ai sửa nguyên nhân, deliverable là gì và hạn hoàn thành khi nào?
- **When does it expire?** Ngoại lệ hết hạn lúc nào và điều kiện nào khiến nó bị thu hồi sớm?

Tránh lý do chung chung như “cần deploy gấp”, “đã kiểm tra rồi”, “lỗi không đáng kể” hoặc “được quản lý đồng ý”. Nếu có lý do kinh doanh khẩn cấp, ghi rõ deadline hoặc tác động thực tế; vẫn phải mô tả rủi ro kỹ thuật và biện pháp kiểm soát.

### 4.2. Bằng chứng cần đính kèm

Tùy gate, bằng chứng có thể gồm:

- Test report, danh sách test flaky và lịch sử lỗi tái hiện.
- Artifact digest, commit SHA, image tag bất biến và build ID.
- Dashboard theo version/region/route, timestamp dữ liệu và sample count.
- Security scan result, advisory ID và đánh giá exploitability.
- Kết quả migration dry-run, backup verification, row count/checksum và replication lag.
- Health check, SLO/error budget, trace hoặc log đã loại dữ liệu nhạy cảm.
- Incident/change ticket, runbook và kế hoạch rollback đã kiểm tra.

Liên kết evidence phải trỏ đến bản ghi có thể truy cập và giữ được sau khi pipeline kết thúc. Không đính kèm password, token, private key, session cookie hoặc payload chứa dữ liệu cá nhân không cần thiết.

## 5. Phạm vi exception: càng hẹp càng tốt

Một exception phải gắn với đúng đối tượng được đánh giá. Những trường sau giúp ngăn việc tái sử dụng ngoài ý muốn:

| Phạm vi | Ví dụ | Lý do cần giới hạn |
|---|---|---|
| Service | `checkout-api` | Không ảnh hưởng service khác |
| Gate/rule | `canary-min-sample-size` | Không vô hiệu hóa toàn bộ quality pipeline |
| Artifact | Digest của image cụ thể | Build khác phải được kiểm tra lại |
| Version/commit | `v2.4.1`, commit SHA | Không áp dụng cho lần phát hành tiếp theo |
| Environment | `staging` hoặc `production` | Exception staging không tự có hiệu lực production |
| Region | `region-a` | Không tự mở rộng sang vùng khác |
| Traffic/cohort | Canary tối đa 2% hoặc tenant thử nghiệm | Giới hạn blast radius |
| Thời gian | Bắt đầu và hết hạn UTC | Ngăn exception tồn tại vô thời hạn |

Nếu pipeline chạy lại với artifact digest khác, gate phải đánh giá lại. Nếu tăng Canary từ 2% lên 20%, đó là thay đổi phạm vi và cần xác nhận exception có cho phép mức exposure mới hay không. Mặc định nên yêu cầu phê duyệt mới khi phạm vi tăng.

## 6. Thời hạn, TTL và tự động hết hiệu lực

Thời hạn exception cần đủ để xử lý tình huống được nêu nhưng không dài hơn mức cần thiết. Thời hạn có thể tính bằng phút/giờ cho sự cố rollout hoặc ngày cho việc hoàn thiện tài liệu/quy trình, tùy loại gate và policy.

### 6.1. Các mốc thời gian

- `requested_at`: thời điểm gửi yêu cầu.
- `approved_at`: thời điểm người có thẩm quyền phê duyệt.
- `effective_from`: thời điểm exception bắt đầu có hiệu lực.
- `expires_at`: thời điểm tự hết hiệu lực.
- `review_by`: thời điểm cần kiểm tra lại trước khi hết hạn, nếu có.
- `remediation_due_at`: hạn hoàn thành việc khắc phục nguyên nhân.

Lưu thời gian theo UTC và hiển thị timezone rõ ràng cho người vận hành. Không dùng chuỗi như “hết ca trực” hoặc “cuối ngày” vì mỗi người có thể hiểu khác nhau.

### 6.2. Hành vi khi hết hạn

Khi đến `expires_at`:

1. Exception chuyển sang Expired và không còn được dùng cho lần đánh giá gate tiếp theo.
2. Pipeline áp dụng lại gate gốc; nếu gate vẫn Fail thì deployment bị chặn hoặc giữ ở checkpoint an toàn.
3. Hệ thống thông báo owner và approver về việc hết hạn và remediation còn mở.
4. Nếu cần tiếp tục, tạo yêu cầu mới với bằng chứng và đánh giá rủi ro cập nhật; không tự gia hạn.

Không nên xóa record exception sau khi hết hạn. Giữ lịch sử để audit và phân tích các ngoại lệ lặp lại.

### 6.3. Không tự gia hạn theo lần chạy pipeline

TTL phải gắn với exception record, không được reset mỗi khi pipeline retry. Nếu không, một exception 30 phút có thể tồn tại vô hạn chỉ vì job liên tục chạy lại. Gia hạn phải là quyết định mới, có lý do, approver và thời hạn mới.

## 7. Quy trình yêu cầu và phê duyệt

Một workflow cơ bản:

1. **Gate đánh giá:** pipeline ghi kết quả Pass/Fail/Warning/Insufficient Data cùng rule, thời điểm và artifact.
2. **Tạo yêu cầu:** owner tạo exception tham chiếu đến đúng lần chạy và mô tả phạm vi, lý do, evidence, risk và TTL.
3. **Đánh giá:** approver kiểm tra gate có được miễn theo policy không, bằng chứng có đủ không và biện pháp bù có thực hiện được không.
4. **Phê duyệt:** người có thẩm quyền ký quyết định; người yêu cầu không tự phê duyệt yêu cầu của chính mình nếu policy yêu cầu separation of duties.
5. **Áp dụng:** pipeline xác minh exception còn hiệu lực và scope khớp artifact/environment trước khi cho phép bước tiếp theo.
6. **Theo dõi:** dashboard và alert theo dõi guardrail, expiry và remediation.
7. **Đóng:** khi gate đã đạt hoặc nguyên nhân đã khắc phục, đóng exception sớm và ghi bằng chứng xác nhận.
8. **Hết hạn/thu hồi:** tự chuyển trạng thái, chặn sử dụng tiếp và thông báo owner.

```mermaid
flowchart TD
    A[Quality gate chạy] --> B{Gate đạt?}
    B -->|Có| C[Tiếp tục pipeline bình thường]
    B -->|Không| D[Fail + ghi evidence]
    D --> E{Gate được phép exception theo policy?}
    E -->|Không| F[Block / remediation]
    E -->|Có| G[Tạo exception: scope, reason, evidence, TTL]
    G --> H[Approver đánh giá rủi ro]
    H --> I{Phê duyệt?}
    I -->|Không| F
    I -->|Có| J[Pipeline xác minh scope và expiry]
    J --> K[Tiếp tục có guardrail]
    K --> L{Gate phục hồi hoặc exception hết hạn?}
    L -->|Gate phục hồi| M[Đóng exception sớm]
    L -->|Hết hạn| N[Exception Expired, gate gốc áp dụng lại]
```

### 7.1. Vai trò và separation of duties

| Vai trò | Trách nhiệm |
|---|---|
| Requester / Service owner | Mô tả gate, lý do, scope, evidence, remediation và đề xuất TTL |
| Approver | Đánh giá rủi ro, xác nhận policy cho phép và phê duyệt trong thẩm quyền |
| On-call / Incident commander | Theo dõi guardrail trong cửa sổ khẩn cấp; có thể thu hồi theo runbook |
| Security / Data owner | Đánh giá ngoại lệ liên quan bảo mật, dữ liệu, privacy hoặc compliance |
| Release controller / CI system | Kiểm tra chữ ký, scope, trạng thái và expiry; thực thi quyết định |
| Auditor | Xem lịch sử yêu cầu, phê duyệt, sử dụng, gia hạn và đóng exception |

Với gate rủi ro cao, yêu cầu ít nhất hai vai trò độc lập hoặc phê duyệt theo cấp. Một người không nên vừa tạo, vừa phê duyệt, vừa tự xác nhận hoàn tất remediation nếu policy yêu cầu kiểm soát chéo.

## 8. Biện pháp bù (compensating controls)

Khi một gate được miễn tạm thời, phải xác định kiểm soát nào thay thế hoặc giảm phần rủi ro còn lại. Ví dụ:

| Gate chưa đạt | Rủi ro | Biện pháp bù có thể xem xét |
|---|---|---|
| Canary sample size chưa đủ | Chưa đủ độ tin cậy để so sánh tỷ lệ/percentile | Giữ traffic ở mức rất nhỏ, kéo dài quan sát, dùng health/error signal độc lập; không tuyên bố metric thống kê đã đạt |
| Telemetry đến chậm | Dashboard có thể bỏ sót lỗi mới | Giữ exposure, theo dõi health check, application logs/alerts độc lập và chờ dữ liệu hoàn chỉnh trước promote |
| Một test không ổn định | Có thể bỏ sót regression liên quan | Chạy test thay thế, test thủ công có ghi nhận, kiểm tra phạm vi code liên quan và tạo remediation ticket |
| Coverage thấp ở một package ít thay đổi | Có thể thiếu kiểm tra nhánh | Review diff, chạy test targeted và giới hạn phát hành theo route/feature flag |
| Migration check chưa có dữ liệu đủ mới | Có thể chuyển traffic khi replication lag còn cao | Không chuyển writer; xác minh backup, watermark và read-only shadow trước khi cutover |
| Dashboard một region thiếu label | Không thể phân tích lỗi riêng theo version/region | Giữ rollout ở vùng đó, dùng log/trace đã xác minh và sửa instrumentation trước khi mở rộng |

Biện pháp bù phải đo được và có owner. “Theo dõi kỹ hơn” chưa đủ nếu không nói rõ metric nào, ngưỡng nào, ai trực và hành động khi vượt ngưỡng.

## 9. Ví dụ cấu trúc exception record

Ví dụ YAML dưới đây là cấu trúc minh họa để thể hiện các trường cần lưu; tên field thực tế cần khớp với hệ thống quản lý release/exception của tổ chức.

```yaml
exception_id: EXC-2026-041
status: APPROVED
service: checkout-api
gate:
  id: canary-min-sample-size
  original_result: INSUFFICIENT_DATA
artifact:
  image_digest: sha256:0123456789abcdef
  commit: 8f31c2a
scope:
  environment: production
  region: region-a
  rollout_strategy: CANARY
  max_traffic_percent: 2
reason: >-
  Telemetry collector tại region-a đang có backlog. Sample size chưa đạt
  ngưỡng phân tích, nhưng health check, application error signal và payment
  reconciliation độc lập đang ổn định. Chỉ cho phép giữ canary ở 2% để
  tiếp tục thu thập dữ liệu; chưa cho phép promote.
evidence:
  - incident: INC-2041
  - dashboard: checkout-canary-region-a
  - reconciliation_run: recon-2026-041
compensating_controls:
  - max_traffic_percent: 2
  - monitor_payment_errors: true
  - require_on_call_observer: true
  - promotion_blocked_until_gate_passes: true
requested_by: service-owner@example.invalid
approved_by: release-approver@example.invalid
approved_at: 2026-11-30T08:00:00Z
expires_at: 2026-11-30T08:30:00Z
remediation_owner: observability-owner
remediation_due_at: 2026-11-30T12:00:00Z
revocation_conditions:
  - payment_error_guardrail_breached
  - application_5xx_guardrail_breached
  - telemetry_integrity_failure
```

Ví dụ này cho thấy exception chỉ cho phép duy trì canary ở mức 2% trong một region và trong 30 phút. Nó không biến kết quả `INSUFFICIENT_DATA` thành Pass, không cho phép promote và vẫn yêu cầu sửa pipeline telemetry. Địa chỉ email minh họa không phải danh tính hoặc địa chỉ dùng trong hệ thống thật.

## 10. Ví dụ thực hành: vượt gate sample size trong Canary

Giả sử `checkout-api:v2` đang chạy Canary 2% tại Region A. Gate yêu cầu tối thiểu 1.000 request cho mỗi nhóm trước khi đánh giá conversion và error rate. Sau 15 phút, Canary mới có 350 request vì traffic thấp; telemetry collector cũng có ingestion lag 4 phút.

**Bước 1 — Giữ kết quả gốc.** Pipeline ghi `INSUFFICIENT_DATA` cho sample-size gate và cảnh báo freshness chưa đạt. Không sửa trạng thái thành Pass.

**Bước 2 — Xác định điều có thể tiếp tục.** Nhóm đánh giá đây không phải hard gate về dữ liệu sai hoặc lỗi bảo mật. Health check, crash rate và payment reconciliation độc lập vẫn ổn định. Đề xuất giữ canary ở 2%, không tăng traffic và không promote.

**Bước 3 — Tạo exception.** Ghi rõ artifact digest, region, gate ID, số mẫu 350, ingestion lag 4 phút, lý do traffic thấp, dashboard và incident collector. Đặt TTL 30 phút, người theo dõi on-call và owner sửa collector.

**Bước 4 — Phê duyệt.** Release approver xác nhận policy cho phép ngoại lệ với gate sample-size trong điều kiện giới hạn. Security/data owner được yêu cầu tham gia nếu dữ liệu hoặc rủi ro thuộc phạm vi của họ.

**Bước 5 — Áp dụng có giới hạn.** Pipeline xác minh chữ ký phê duyệt, artifact digest, region, max traffic 2% và expiry. Hệ thống vẫn chặn bước promote vì gate gốc chưa đạt.

**Bước 6 — Hết hạn hoặc đóng sớm.** Nếu collector phục hồi và dữ liệu hoàn chỉnh, chạy lại phân tích theo event time, đạt sample gate rồi đóng exception. Nếu hết 30 phút mà gate vẫn chưa đạt, exception tự hết hiệu lực; pipeline giữ trạng thái Hold và yêu cầu đánh giá mới nếu muốn tiếp tục.

Nếu trong thời gian này payment error vượt hard threshold, on-call thu hồi exception và dừng/rollback canary ngay. Không cần chờ TTL hết hạn.

## 11. Tự động hóa enforcement trong CI/CD

Pipeline không nên tin một cờ boolean do người dùng truyền như `SKIP_GATE=true` mà không xác minh quyền và phạm vi. Cần có exception record được quản lý tập trung, có chữ ký hoặc danh tính xác thực và có thể kiểm tra lại.

Một luồng kiểm tra có thể gồm:

1. Lấy kết quả gate gốc và artifact digest.
2. Tìm exception có trạng thái APPROVED, đúng service/gate/environment/region/artifact.
3. Kiểm tra thời gian hiện tại nằm trong `[effective_from, expires_at)`.
4. Kiểm tra approver có quyền với loại gate và môi trường đó.
5. Kiểm tra scope không rộng hơn giới hạn đã phê duyệt.
6. Áp dụng compensating controls và ghi nhận exception ID vào pipeline run.
7. Nếu không có exception hợp lệ, giữ hành vi Fail/Block như bình thường.

Pseudocode minh họa:

```typescript
function mayProceed(gate: GateResult, run: ReleaseRun, exception?: Exception) {
  if (gate.status === "PASS") return { allowed: true, reason: "gate_passed" };

  if (!exception) return { allowed: false, reason: "no_exception" };
  if (exception.status !== "APPROVED") return { allowed: false, reason: "not_approved" };
  if (Date.now() >= Date.parse(exception.expiresAt)) {
    return { allowed: false, reason: "exception_expired" };
  }
  if (!matchesExactScope(exception, gate, run)) {
    return { allowed: false, reason: "scope_mismatch" };
  }
  if (isNonWaivableGate(gate.id)) {
    return { allowed: false, reason: "non_waivable_gate" };
  }

  return {
    allowed: true,
    reason: "approved_exception",
    exceptionId: exception.id,
    controls: exception.compensatingControls
  };
}
```

Đây là pseudocode, không phải thư viện policy hoàn chỉnh. Hệ thống thật cần xác minh chữ ký, danh tính approver, quyền theo môi trường, chống sửa record sau phê duyệt, đồng hồ tin cậy và trạng thái thu hồi. Kiểm tra exception phải chạy ở phía control plane/pipeline có quyền; không để ứng dụng tự tin dữ liệu exception do client gửi lên.

### 11.1. Fail closed khi không thể xác minh exception

Nếu exception service không truy cập được, chữ ký không hợp lệ, thời gian không xác định hoặc scope thiếu field bắt buộc, pipeline nên từ chối dùng exception và giữ gate gốc. Đây là lựa chọn fail closed cho cơ chế override. Cần có quy trình break-glass riêng được kiểm soát cho incident thực sự khẩn cấp, có audit và review sau sự kiện.

### 11.2. Không để exception bị tái sử dụng

Gắn exception với một hoặc nhiều định danh bất biến:

- Pipeline run ID và artifact digest.
- Service, environment và region.
- Gate ID/rule version.
- Rollout strategy và traffic cap.

Nếu build mới, rule thay đổi hoặc scope tăng, yêu cầu đánh giá lại. Nếu cho phép dùng cùng một exception cho nhiều lần retry của cùng pipeline run, phải giới hạn theo run ID và TTL; không mở rộng ngầm sang release khác.

## 12. Audit trail, thông báo và review sau khi dùng

Lịch sử exception cần ghi đủ vòng đời:

- Yêu cầu được tạo, sửa hoặc rút lại.
- Gate gốc và kết quả tại thời điểm yêu cầu.
- Evidence được đính kèm và phiên bản evidence.
- Người phê duyệt, vai trò, thời gian và nội dung quyết định.
- Thời điểm pipeline sử dụng exception, run ID và artifact digest.
- Guardrail được áp dụng và cảnh báo xảy ra trong cửa sổ exception.
- Gia hạn, thu hồi, hết hạn và đóng sớm.
- Remediation ticket, người sở hữu và bằng chứng hoàn tất.

Audit log nên append-only hoặc có kiểm soát chống sửa; quyền xem và sửa phải tách biệt. Thông báo nên gửi cho requester, approver, service owner và on-call khi exception được duyệt, sắp hết hạn, hết hạn hoặc bị thu hồi.

Sau khi dùng exception, thực hiện review ngắn:

1. Quyết định có giảm rủi ro đúng như dự kiến không?
2. Guardrail có phát hiện vấn đề kịp thời không?
3. Gate bị miễn có cần sửa ngưỡng, sửa instrumentation hay giữ nguyên?
4. Remediation có hoàn tất đúng hạn không?
5. Exception có bị yêu cầu lặp lại không? Nếu có, cần xử lý nguyên nhân gốc hoặc xem lại thiết kế gate.

## 13. Theo dõi exception đang hoạt động

Nên có dashboard riêng cho exception thay vì chỉ tìm trong log pipeline.

| Metric | Mục đích |
|---|---|
| `active_exceptions` | Số ngoại lệ đang có hiệu lực |
| `exceptions_by_gate` | Gate nào thường xuyên cần miễn |
| `exceptions_by_service/environment` | Service hoặc môi trường nào có rủi ro lặp lại |
| `exception_age_seconds` | Ngoại lệ đã tồn tại bao lâu |
| `exceptions_expiring_soon` | Ngoại lệ sắp hết hạn cần owner xử lý |
| `expired_exception_reuse_attempts` | Pipeline cố dùng exception đã hết hạn |
| `scope_mismatch_attempts` | Cố áp dụng exception cho artifact/region khác |
| `remediation_overdue` | Công việc khắc phục đã quá hạn |
| `exception_revocations` | Số ngoại lệ bị thu hồi sớm |
| `repeat_exception_count` | Số lần cùng gate/service cần exception lặp lại |

Theo dõi tỷ lệ exception theo số release, không chỉ tổng số. Một service có nhiều release có thể có số exception cao hơn tự nhiên; tỷ lệ giúp so sánh công bằng hơn. Tuy nhiên, không dùng chỉ số này để tạo áp lực khiến team che giấu exception. Mục tiêu là tìm gate thiếu ổn định hoặc quy trình cần cải thiện.

## 14. Phối hợp với Recreate, Rolling Update, Blue-Green và Canary

Exception cần phản ánh blast radius và khả năng rollback của chiến lược đang dùng.

| Chiến lược | Phạm vi exception nên giới hạn | Guardrail/biện pháp bù cần cân nhắc |
|---|---|---|
| Recreate | Một service, một artifact và một cửa sổ bảo trì cụ thể | Xác nhận backup, startup/health sau khi tạo lại, thời gian downtime và runbook phục hồi |
| Rolling Update | Batch/Pod hoặc revision cụ thể; không mặc định miễn cho toàn bộ rollout | Giữ maxUnavailable phù hợp, kiểm tra readiness, error rate và tương thích phiên bản |
| Blue-Green | Môi trường Green hoặc bước chuyển route cụ thể | Giữ Blue sẵn sàng, xác minh dữ liệu và route, giới hạn traffic trước khi cutover hoàn toàn |
| Canary | Region/cohort/traffic cap và thời gian quan sát cụ thể | Không tăng weight khi thiếu dữ liệu; theo dõi hard guardrail và giữ khả năng đưa weight về 0 |

Ví dụ, một exception cho phép Canary 2% tại Region A không tự cho phép mở Region B hoặc tăng traffic lên 20%. Một exception cho health check ở staging không được tái sử dụng trong production. Khi đổi từ Canary sang Blue-Green, phạm vi và rủi ro đã thay đổi nên phải đánh giá lại.

## 15. Khi nào phải thu hồi exception ngay?

Hết hạn là một điều kiện thu hồi tự động, nhưng có các điều kiện cần hành động sớm:

- Hard guardrail về bảo mật, dữ liệu hoặc nghiệp vụ bị vi phạm.
- Error rate, latency, crash hoặc saturation vượt ngưỡng abort đã định.
- Biện pháp bù không hoạt động hoặc telemetry dùng để giám sát bị mất.
- Artifact digest, config, region hoặc traffic scope thay đổi khỏi phạm vi được duyệt.
- Phát hiện evidence sai, thiếu hoặc bị sửa.
- Người phê duyệt thu hồi hoặc incident commander kích hoạt runbook.
- Remediation làm thay đổi giả định rủi ro ban đầu.

Khi thu hồi, pipeline phải ngừng sử dụng exception ngay cho bước tiếp theo. Tùy trạng thái phát hành, hành động có thể là giữ rollout, dừng nhận traffic mới, rollback hoặc chuyển sang chế độ an toàn. Không tự động kill mọi instance chỉ vì exception hết hạn nếu điều đó có thể gây downtime; thực hiện hành động theo policy và runbook đã xác định trước.

## 16. Checklist quản lý ngoại lệ quality gate

### Trước khi yêu cầu

- [ ] Gate và rule ID được xác định rõ; kết quả gốc Fail/Warning/Insufficient Data vẫn được giữ.
- [ ] Gate được policy cho phép xem xét ngoại lệ.
- [ ] Lý do nêu nguyên nhân, tác động nếu chờ và rủi ro còn lại.
- [ ] Evidence có thể truy cập, có timestamp và gắn với đúng artifact/run.
- [ ] Scope giới hạn theo service, gate, artifact, environment, region và traffic cần thiết.
- [ ] Có TTL, remediation owner, due date và điều kiện thu hồi.

### Phê duyệt và thực thi

- [ ] Approver có thẩm quyền; separation of duties được tuân thủ.
- [ ] Biện pháp bù có thể đo và có người trực theo dõi.
- [ ] Pipeline xác minh trạng thái, chữ ký, scope và expiry trước khi tiếp tục.
- [ ] Gate không thể miễn vẫn chặn pipeline.
- [ ] Exception không tự reset TTL khi retry và không được tái sử dụng cho artifact khác.
- [ ] Nếu không xác minh được exception, pipeline fail closed.

### Sau khi sử dụng

- [ ] Audit trail ghi requester, approver, reason, evidence, scope, run ID và artifact digest.
- [ ] Có thông báo trước expiry và khi exception bị thu hồi/hết hạn.
- [ ] Exception được đóng sớm khi gate phục hồi.
- [ ] Remediation hoàn tất và có bằng chứng xác nhận.
- [ ] Có review nếu cùng gate/service cần exception lặp lại.
- [ ] Không còn exception production hết hạn nhưng vẫn được áp dụng.

Ngoại lệ quality gate là một quyết định phát hành có kiểm soát, không phải cách biến một kết quả Fail thành Pass. Hãy giữ nguyên kết quả gate, ghi rõ lý do và bằng chứng, giới hạn đúng artifact/phạm vi, đặt TTL tự hết hạn, yêu cầu người có thẩm quyền phê duyệt và áp dụng guardrail bù. Khi điều kiện thay đổi hoặc rủi ro vượt ngưỡng, thu hồi ngoại lệ và dừng mở rộng; khi gate phục hồi, đóng exception cùng bằng chứng khắc phục để tránh đường tắt tạm thời trở thành quy trình mặc định.
