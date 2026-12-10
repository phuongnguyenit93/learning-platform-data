# Dùng phản hồi từ bên sử dụng để cải thiện chất lượng tại nguồn

**Chương:** Vận hành và cải tiến  
**Module:** `DATA_QUALITY`  
**Đối tượng:** Data engineer, data steward, analyst, domain owner, platform operator và người sử dụng dữ liệu.

Một bảng dữ liệu có thể vượt qua tất cả quy tắc định dạng nhưng vẫn khiến người dùng ra quyết định sai: báo cáo doanh thu thiếu giao dịch vừa hoàn tiền, một khách hàng bị nhập nhầm thành hai người, số lượng tồn kho đúng kiểu số nhưng không phản ánh kho thực tế, hoặc dashboard được cập nhật sau giờ họp. Các vấn đề như vậy thường được phát hiện **đầu tiên bởi người sử dụng dữ liệu** — những người biết kết quả phải thể hiện hành vi kinh doanh nào. Nếu tổ chức chỉ ghi nhận phản ánh, sửa thủ công báo cáo rồi đóng ticket, lỗi gốc tại nguồn hoặc trong hợp đồng dữ liệu sẽ tiếp tục xuất hiện.

Bài học xây dựng vòng phản hồi **từ bên sử dụng → kiểm chứng tín hiệu → xác định nguyên nhân → sửa và ngăn lỗi ở nguồn → đo hiệu quả → phản hồi người báo → theo dõi tái diễn**, thuộc phạm vi `DATA_QUALITY`: đánh giá **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất, kịp thời**, không dừng ở kiểm tra format. Chúng ta sẽ thực hành data profiling, thiết kế quy tắc và chỉ số, truy vấn SQL, mã Java 17+, phát hiện bất thường, quarantine/backfill, kiểm soát pipeline và cơ chế ưu tiên cải tiến.

**Ranh giới:** phản ánh của người dùng là **bằng chứng/giả thuyết ban đầu**, không mặc nhiên là một lỗi dữ liệu đã được chứng minh. Một metric dashboard khác với kỳ vọng có thể do filter, ngữ nghĩa nghiệp vụ, độ trễ hợp đồng, quyền truy cập, reference snapshot hoặc mô hình trình bày, thay vì producer ghi sai. Để sửa **tại nguồn**, phải phân biệt vị trí phát sinh lỗi với vị trí đầu tiên quan sát thấy lỗi, giữ trace/audit và làm việc với owner có thẩm quyền. Các dữ liệu, định danh và chỉ số trong ví dụ đều **giả lập**, không là số liệu production.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích tại sao phản hồi của người sử dụng bổ sung được thông tin mà quy tắc tự động không phát hiện.
2. Phân biệt `feedback`, `complaint`, `incident`, `confirmed DQ defect`, `false positive`, `feature/definition request` và `source improvement proposal`.
3. Tạo kênh tiếp nhận có cấu trúc theo asset, business key/scope, snapshot, thời điểm, ngữ nghĩa kỳ vọng, tác động và quyền sử dụng.
4. Chuẩn hóa tín hiệu phản hồi thành **triage states** có minh chứng và cơ chế chống lặp, không bỏ các bên sử dụng ít tiếng nói.
5. Vạch lineage từ dashboard/API về curated table, transform, pipeline và authoritative producer/source contract.
6. Định nghĩa phân loại nguyên nhân tại source, transform, reference, consumption, infrastructure và policy; xác minh nguyên nhân bằng thử nghiệm.
7. Chọn thay đổi có thể ngăn lỗi tái phát **ở biên tạo dữ liệu**: validation, UI/producer controls, schema contract, event semantics, reconciliation, canonical IDs và ownership.
8. Xây các quy tắc `DATA_QUALITY` theo sáu chiều, định nghĩa grain, denominator, thresholds, applicability, versions và expected source population.
9. Dùng SQL để phát hiện missing/extra business keys, duplicate revisions, wrong values, stale partitions và đo tần suất lỗi trước/sau.
10. Dùng Java 17+ thiết kế typed feedback intake và bộ phân loại/routing có idempotency, quyền truy cập, không log PII.
11. Phân biệt sửa symptom (dashboard patch) với permanent corrective/preventive action (CAPA) và backfill/historical repair.
12. Xử lý late arrivals, correction/replay, conflict, historical SLA và retrospective verification.
13. Đo hiệu quả cải tiến bằng leading indicators và lagging outcome, có tính đến selection bias và thay đổi volume/mix.
14. Vận hành closed-loop status, SLO/SLI, risk-based prioritization, owner approval và thông báo kết quả cho người phản ánh.
15. Thiết kế bộ kiểm thử biên và bài tập để không nhầm source không báo dữ liệu, không có complaint và không có checker với chất lượng đạt.

## 1. Tại sao người sử dụng là một cảm biến chất lượng thiết yếu?

### 1.1. Máy biết quy tắc, người dùng biết tác động

Một pipeline có thể kiểm:

~~~text
amount_minor IS NOT NULL
amount_minor >= 0 for PAID
currency IN approved enum
event_time parses to timestamp
unique(operation_id, source_revision) within scope
source-to-usable lag <= SLO
~~~

Nhưng nếu producer gửi amount=900 thay vì amount=990 vì một lỗi ở form nhập liệu, tất cả ràng buộc trên vẫn có thể PASS. Người dùng đối chiếu với hóa đơn gốc mới phát hiện **accuracy defect**. Ngược lại, analyst nói “dashboard thiếu 30% đơn hàng” nhưng dashboard đang lọc `status='SETTLED'` theo hợp đồng trong khi họ kỳ vọng tất cả `ORDERED`; đây có thể là **semantic mismatch**, không là lỗi nguồn.

**Hai câu hỏi phải tách:** “Người dùng đang trải nghiệm điều gì?” và “Có sự sai lệch dữ liệu so với hợp đồng được phê duyệt không?” Chỉ sau khi kiểm chứng câu thứ hai mới có cơ sở nói loại DQ defect và corrective action.

### 1.2. Tín hiệu phản hồi mạnh và tín hiệu yếu

| Tín hiệu | Giá trị | Điểm chưa đủ |
| --- | --- | --- |
| Analyst chỉ ra order ID và invoice độc lập | Khả năng xác minh accuracy cao. | Cần kiểm source/reference snapshots, quyền chia sẻ và effective time. |
| Người dùng nói “hôm nay doanh thu thấp hơn bình thường” | Có thể chỉ ra drift hoặc missing feed. | Có thể do mùa vụ, hành vi thực, filter. |
| 50 tickets về một mã sản phẩm trùng tên | Hữu ích cho uniqueness/matching. | Có thể cùng một lỗi được nhiều người báo, không là 50 entities sai. |
| Alert dashboard stale 4 giờ | Gợi ý timeliness. | Đôi khi source theo hợp đồng chỉ publish theo ngày. |
| 0 complaints trong tháng | Không có tín hiệu chủ động. | Không chứng minh data PASS; kênh ít người dùng có thể không được quan sát. |
| Consumer “sửa tay” Excel | Có thể chứa tri thức nghiệp vụ. | Không mặc nhiên là ground truth; cần kiểm authority/traces. |
| Product owner báo definition đã thay đổi | Gợi ý contract drift. | Cần phiên bản policy, effective date, migration plan. |

### 1.3. Sáu chiều DQ và ví dụ phát hiện qua phản hồi

| Chiều | Phản ánh điển hình | Câu kiểm chứng |
| --- | --- | --- |
| **Completeness — Đầy đủ** | “Thiếu giao dịch cửa hàng B ngày 09.” | Expected source scope và business keys nào đã final? |
| **Validity — Hợp lệ** | “Trạng thái đơn là `DELIVRD` lạ.” | Có vi phạm enum/schema/effective rule version không? |
| **Accuracy — Chính xác** | “Tổng invoice đúng là 990, hệ thống ghi 900.” | Reference nào có thẩm quyền, cùng currency/tax basis/as-of? |
| **Consistency — Nhất quán** | “Order có customer ID nhưng CRM không tìm thấy.” | Parent reference đã final và temporal join đúng chưa? |
| **Uniqueness — Duy nhất** | “Một đơn hiển thị hai lần.” | Duplicate business operation hay two receipts/revisions/visual row fanout? |
| **Timeliness — Kịp thời** | “Dữ liệu ngày trước chưa sẵn lúc 08:00.” | Deadline hợp đồng, event/ingest/usable time và timezone nào? |

**Không mặc định gán một phản ánh vào đúng một chiều.** Cùng một duplicate operation có thể gây accuracy sai tổng tiền, consistency join fanout và completeness ảo. Một incident có primary dimension, secondary impacts và root-cause category riêng.

## 2. Khung vòng lặp cải tiến khép kín

### 2.1. Quy trình từ evidence đến prevention

~~~mermaid
flowchart TD
    U[Người dùng báo quan sát và tác động] --> I[Tiếp nhận có cấu trúc và quyền truy cập]
    I --> D{Ticket trùng hoặc cần bổ sung?}
    D -->|Trùng| M[Gộp tín hiệu, giữ từng người bị ảnh hưởng]
    D -->|Thiếu dữ liệu| Q[Yêu cầu evidence an toàn]
    D -->|Đủ| T[Triage, scope, mức độ và owner]
    M --> T
    Q --> T
    T --> V[Xác minh trên source/reference snapshots]
    V --> C{Defect đã xác nhận?}
    C -->|Không| N[Giải thích definition/consumer behavior, đóng có chứng cứ]
    C -->|Chưa đủ| P[PENDING evidence, theo dõi dependency]
    C -->|Có| R[Lineage + RCA với owner nguồn]
    R --> A[Containment và ảnh hưởng downstream]
    A --> F[Fix tại source/contract và guardrails]
    F --> B[Backfill và tái kiểm bằng SQL/Java]
    B --> G{Điều kiện chấp nhận đạt?}
    G -->|Không| R
    G -->|Có| S[Owner xác nhận, thông báo cho người dùng]
    S --> O[Theo dõi tái diễn, metrics, postmortem]
    O --> T
~~~

Một vòng lặp chỉ thực sự **đóng** khi có chứng cứ giải pháp đã xử lý root cause, dữ liệu bị ảnh hưởng được đối soát, người phản ánh nhận được thông tin phù hợp và hệ thống đã bổ sung kiểm soát chống tái diễn. `Ticket CLOSED` không đồng nghĩa `DQ issue RESOLVED` nếu source producer vẫn phát sinh lỗi.

### 2.2. Phân tách bốn loại công việc

| Loại | Ví dụ | Mục đích |
| --- | --- | --- |
| **Containment** | Tạm đánh dấu báo cáo “provisional”, quarantine source conflict, giữ last-known-good. | Hạn chế tổn thất trước khi fix. |
| **Correction** | Sửa 120 rows bị ghi nhầm tại nguồn có audit, tái đồng bộ. | Phục hồi đúng dữ liệu cụ thể. |
| **Corrective action** | Sửa logic tính số lượng ở producer. | Loại bỏ nguyên nhân đã tạo defect. |
| **Preventive action** | Thêm contract test, source UI validation, threshold và ownership. | Giảm xác suất lặp lỗi cùng loại hoặc tương tự. |

“Sửa dashboard bằng `COALESCE(amount,0)`” có thể là workaround gây hại: khiến required NULL biến thành 0 và làm mất bằng chứng. Có trường hợp remediation đúng là sửa consumer contract, không sửa producer; cần RCA trước khi ra lệnh “fix source” mọi lần.

### 2.3. Chủ thể và quyền ra quyết định

| Vai trò | Trách nhiệm chính | Không nên tự quyết |
| --- | --- | --- |
| **Người sử dụng (consumer)** | Mô tả hành vi kỳ vọng, tác động, kiểm phục hồi theo use case. | Sửa authoritative source hoặc đặt rule cho toàn domain. |
| **Data steward** | Chuẩn hóa case, phân loại DQ, theo dõi chất lượng/lineage, điều phối. | Override source owner trên business truth. |
| **Source/domain owner** | Xác thực ground truth, revision semantics, thiết kế fix tại producer. | Công bố downstream readiness khi mandatory checks chưa xong. |
| **Data/platform engineer** | SQL/Java checks, instrumentation, backfill, idempotency, pipeline controls. | Thay nghĩa metric nếu domain chưa duyệt. |
| **Product/business owner** | Xếp hạng tác động, phê duyệt semantics/SLA và mức chấp nhận rủi ro. | Bỏ qua bảo mật/quyền riêng tư hoặc critical legal controls. |
| **Security/privacy owner** | Scope quyền, retention, masking, evidence access. | Tự định nghĩa business validity. |

Trong incident nghiêm trọng, người điều phối duy trì incident timeline và trách nhiệm phản hồi; engineering sửa mã nguồn, owner xác nhận truth và người dùng xác nhận use case. **Chia ownership không phải đẩy ticket vòng quanh**: mỗi trạng thái nên có một accountable owner và next action rõ.

## 3. Thiết kế biểu mẫu phản hồi có thể kiểm chứng

### 3.1. Những trường cần biết ngay lúc intake

| Trường | Ý nghĩa | Ví dụ giả lập |
| --- | --- | --- |
| `feedback_id` | ID kỹ thuật cho một lần gửi phản ánh. | `F-001`. |
| `consumer_team / contact_ref` | Ai chịu tác động và có thể xác nhận. | `finance-analytics`, opaque contact ref. |
| `asset_id` | Data product/report/API đang sử dụng. | `sales_daily_v4`. |
| `observed_at` | Lúc người dùng thấy vấn đề, timezone/instant. | `2026-12-09T08:20:00+07:00`. |
| `business_period` | Ngày/kỳ bị ảnh hưởng theo calendar contract. | `2026-12-08`. |
| `scope_ref` | Tenant/source/site/region mà người dùng có quyền báo. | `store-A/ORDERS`. |
| `observed_behavior` | Vấn đề được nhìn thấy, không suy nguyên nhân. | “O108 không xuất hiện.” |
| `expected_behavior` | Điều người dùng kỳ vọng và căn cứ. | “Manifest chứa O108.” |
| `evidence_ref` | Link/mã tham chiếu tới bằng chứng hạn quyền. | `EV-981`. |
| `reproduction_steps` | Truy vấn/report filter, phiên bản dashboard, as-of. | `report=v4; status=PAID`. |
| `impact` | Tiền, người dùng, quyết định, phạm vi và deadline. | “Chặn đối soát ngày.” |
| `severity_claim` | Mức người báo đề xuất, chưa chốt. | `HIGH`. |
| `source_snapshot_hint` | ID dữ liệu người dùng thấy, nếu có. | `S1`. |
| `privacy_classification` | Dữ liệu đính kèm có chứa PII hoặc bí mật? | `RESTRICTED`. |
| `reporter_consent / permitted_use` | Quyền sử dụng feedback/evidence cho điều tra. | `approved_purpose`. |

Trong UX, không bắt buộc người sử dụng biết source system/revision và SQL schema để nộp phản ánh. Có thể bắt đầu với asset, thời điểm, điều “sai”, điều “đúng”, tác động, rồi data steward bổ sung scope/evidence sau. Trường không biết là **UNKNOWN**, không điền bừa “all tenants”, “UTC”, “0 rows”, hoặc auto suy source snapshot.

### 3.2. Phản hồi tự do cần chuẩn hóa, không bóp méo ý định

Ví dụ raw statement:

> “Báo cáo sáng nay thiếu đơn O108 và doanh thu đơn O102 thấp hơn hóa đơn. Đồng nghiệp báo O101 xuất hiện hai lần.”

Nên tách thành **ba observations** liên quan một submission, có mã `OBS-MISSING-ID`, `OBS-AMOUNT-MISMATCH` và `OBS-APPARENT-DUPLICATE`. Không gộp cả ba thành ticket `BAD_DATA` rồi “fix count” bằng một câu SQL. Giữ raw quote ở restricted evidence nếu hợp pháp; summary dùng mã không lộ customer data.

### 3.3. Bằng chứng tối thiểu để tái hiện

1. **Cái gì:** asset/version, field/metric, observed và expected behavior; nếu có, business key/grain.
2. **Ở đâu:** tenant/site/source, business date/time window, segment, filter, access role.
3. **Khi nào:** observed instant, source/reference snapshot/as-of, original deadline.
4. **Vì sao tin expected:** invoice/contract/source manifest hoặc domain owner; phiên bản làm căn cứ.
5. **Tác động:** người dùng quyết định gì sai/không thể làm, độ rộng/khẩn cấp.
6. **Chứng cứ bảo mật:** restricted reference, không đưa raw PII vào chat công khai.

Nếu thiếu đủ chứng cứ, triage ở `NEEDS_EVIDENCE` và cung cấp cách bổ sung an toàn. Không “đóng no issue” chỉ vì reporter không biết SQL hoặc không thể chia sẻ tài liệu nhạy cảm vào ticket.

### 3.4. Nhận phản hồi bằng nhiều kênh, nhưng một sổ cái

Nguồn có thể là help desk, in-app “Report data issue”, data observability portal, analyst review, business reconciliation, user interview hoặc automated alert. Tất cả phải được đồng bộ về một **feedback ledger** có provenance, state, visibility và dedupe. Không mặc định chuyển Slack/email message có PII vào hệ công khai. Bot/AI có thể gợi ý phân loại, nhưng owner xác thực trước khi thay đổi truth/critical rule.

## 4. Vòng đời và phân loại feedback

### 4.1. Trạng thái đề xuất

~~~text
RECEIVED
  -> NEEDS_EVIDENCE / TRIAGED
  -> INVESTIGATING
  -> CONFIRMED_DQ / EXPECTED_BEHAVIOR / NON_DQ / DUPLICATE
  -> SOURCE_FIX_PLANNED / CONSUMER_FIX_PLANNED / POLICY_CHANGE
  -> FIX_IMPLEMENTED
  -> BACKFILL_OR_REPROCESSING
  -> VERIFYING
  -> RESOLVED_VERIFIED
  -> COMMUNICATED
  -> MONITORED / REOPENED

PENDING_REFERENCE / BLOCKED_BY_DEPENDENCY
  may interrupt investigation or verification
~~~

Không ép mọi case đi tuyến tính. Với incident cấp cao, **containment** có thể triển khai ngay khi `INVESTIGATING`, nhưng verification/release phải theo đầy đủ evidence. `DUPLICATE` là trạng thái liên kết tới canonical case; phải giữ count người bị ảnh hưởng, không xóa bài báo cáo riêng.

### 4.2. Tách classification khỏi root cause

| Thuộc tính | Ví dụ |
| --- | --- |
| `feedback_status` | `INVESTIGATING`. |
| `issue_type` | `SUSPECTED_ACCURACY`. |
| `confirmation` | `NOT_YET_CONFIRMED`, `CONFIRMED`, `NOT_DQ_DEFECT`. |
| `root_cause_layer` | `SOURCE_PRODUCER`, `TRANSFORM`, `REFERENCE`, `CONSUMER`, `CONTRACT`, `UNKNOWN`. |
| `primary_dq_dimension` | `ACCURACY`. |
| `secondary_dimensions` | `COMPLETENESS,TIMELINESS` nếu có chứng cứ. |
| `containment_state` | `ACTIVE` hoặc `NOT_NEEDED`. |
| `fix_state` | `PLANNED`, `DEPLOYED`, `VERIFIED`. |
| `consumer_confirmation_state` | `PENDING_ACK`, `ACKNOWLEDGED`. |

Một ticket có thể có `CONFIRMED_DQ` nhưng `root_cause_layer=UNKNOWN` trong lúc RCA. Không giả rằng chỉ vì người dùng gặp defect ở dashboard thì root cause ở data warehouse.

### 4.3. Quy tắc chống đóng ticket sớm

Trước `RESOLVED_VERIFIED`, tối thiểu:

- Finding/repro đã có trace tới dataset + business scope + version.
- Corrective action có owner, change ID, deployment/effective time và rollback path.
- Historical affected IDs/periods có repair/backfill plan rõ, không chỉ next-day data.
- Post-fix DQ checks và expected-keyset reconciliation đã chạy đủ, không có `CHECK_ERROR/MISSING_RESULT` trên mandatory rules.
- Outcome đã được owner/domain review, privacy/purpose constraints được giữ.
- Consumer được xác nhận update hoặc có documented communication/ack policy.
- Có recurrence monitoring và criteria cho reopening case.

Nếu chính sách cho “closed as explained/not a defect”, vẫn phải ghi **căn cứ**: definition version, reproduction query, consumer explanation và person phê duyệt; không “ignore user” hay xóa log.

## 5. Dedupe phản hồi nhưng không bỏ mức ảnh hưởng

### 5.1. Một lỗi có thể có nhiều người báo

Giả sử có 70 tickets về “doanh thu cửa hàng A lệch ngày 08”. Nếu cùng asset/scope/snapshot/root cause, có thể gộp về một incident `INC-42`, nhưng **70 reporters** giúp ước lượng phạm vi ảnh hưởng và nhu cầu truyền thông. Dedupe không nên làm “1 ticket = chỉ một user impact”.

| Identity | Dùng để làm gì |
| --- | --- |
| `feedback_id` | Duy nhất mỗi submission; audit/reply riêng. |
| `observation_id` | Một vấn đề cụ thể được nêu trong submission. |
| `incident_id` | Một incident gồm nhiều observations được xác nhận liên quan. |
| `root_cause_id` | Nguyên nhân có thể tác động nhiều incidents/assets. |
| `correction_id` | Một action/rollback/repair; có thể gồm nhiều code changes. |
| `source_business_key` | Entity/event nghiệp vụ; **không** là feedback ID. |

Không dedupe bằng text similarity một cách mù quáng: “O101 lặp hai lần” có thể là dashboard join fanout hoặc double side effect thật. Phân nhóm trước khi gộp, preserve raw submission identity và quyền riêng tư.

### 5.2. Idempotency cho API tiếp nhận

Một browser có thể retry POST sau timeout. Nếu idempotency key giống nhau và payload thực sự giống nhau, server nên trả canonical feedback record thay vì tạo bản ghi trùng; nếu cùng key nhưng payload khác, báo conflict/đánh dấu review, không ghi đè âm thầm. Idempotency scope phải chứa tenant/caller/purpose, bounded retention và version. Số lần HTTP retry không được cộng vào metric “số người phản ánh”.

### 5.3. Chống thiên lệch theo quyền báo cáo

Không có tickets từ một vùng nhỏ **không chứng minh** vùng đó chất lượng cao: có thể ít người, không có nút report, rào cản ngôn ngữ hoặc họ đã sửa tay. Đo **adoption, reporting coverage, active users/transactions, exposure** và bổ sung sampling/chủ động phỏng vấn để tìm blind spots. Không xếp hạng source owner chỉ bằng số ticket thô nếu volume và kênh báo cáo khác nhau.

## 6. Case xuyên suốt: phản hồi về dữ liệu đơn hàng

### 6.1. Context và hợp đồng minh họa

Một hệ thống bán hàng có data product `daily_paid_orders`. Người dùng tài chính báo:

- `F-001`: “Không thấy đơn O108 trong báo cáo ngày 08/12.”
- `F-002`: “Đơn O102 có tổng 900 nhưng hóa đơn ký nhận là 990.”
- `F-003`: “Đơn O101 hiện hai dòng, có thể bị thu tiền hai lần.”
- `F-004`: “Dữ liệu O107 chỉ xuất hiện sau hạn chốt báo cáo.”
- `F-005`: “Giá trị O105 đổi sau khi đã chốt; bản nào có hiệu lực?”
- `F-006`: “Người dùng cần số đơn ORDERED nhưng dashboard chỉ PAID.”

**Policy giả lập:** source `ORDERS` gửi mỗi logical order ID với source revision tăng dần; exact retry có thể có nhiều receipts cùng revision/fingerprint; cùng ID/revision nhưng fingerprint khác nhau là conflict. `PAID` cần amount_minor không NULL và không âm; một authoritative invoice reference chứa số đúng theo cùng currency/as-of. Business day tính theo `Asia/Ho_Chi_Minh`; original usable deadline `08:00` hôm sau. Producer có manifest COMPLETE để source expected keys có thể xác minh. **Không coi một ticket là verified truth trước khi kiểm chứng.**

### 6.2. Phân biệt business grain và physical transport

| Entity | Identity | Ý nghĩa |
| --- | --- | --- |
| Physical receipt | `receipt_id` | Mỗi lần event tới ingestion. |
| Logical order | `tenant_id/source/business_date/order_id` | Một đối tượng nghiệp vụ trong scope. |
| Revision | `order_id,revision` | Phiên bản do producer có thẩm quyền phát ra. |
| Exact retry | Cùng business revision + same canonical payload | Thường là delivery retry, không new order. |
| Conflict | Cùng business revision nhưng khác payload | Không chọn record cuối một cách tùy tiện. |
| Invoice reference | `order_id,reference_snapshot` | Căn cứ độc lập kiểm accuracy. |
| Feedback | `feedback_id/observation_id` | Phản ánh, không phải order identity. |
| Improvement | `action_id/change_version` | Control được triển khai và theo dõi. |

**Một record lặp trên dashboard không chứng minh tiền đã bị thu hai lần.** Cần kiểm operation side-effect/payment ledger, idempotency token và provider evidence, không suy từ raw receipt count.

### 6.3. Golden expected set

Trong snapshot giả lập `S1`, manifest xác nhận **8 expected logical orders** `O101...O108` cho scope tenant A/source ORDERS/business date 08/12. Raw ingestion có **10 physical receipts** nhưng chỉ **7 observed logical IDs**:

| Order | Receipt(s) | Source revision | Vấn đề cần phân biệt |
| --- | --- | --- | --- |
| O101 | 1,2 | r1 giống nhau | Exact retry, source raw không sai identity. |
| O102 | 3 | r1 amount 900 | Invoice authoritative 990 → accuracy candidate. |
| O103 | 4 | r1 amount NULL | Required value missing. |
| O104 | 5 | r1 amount -20 | Invalid PAID amount. |
| O105 | 6,7 | r1=700, r2=750 | Correction hợp lệ nếu revision contract cho phép. |
| O106 | 8,9 | cùng r1 nhưng 350/351 | Same-revision conflicting payload. |
| O107 | 10 | r1 amount 200 | Late arrival so với deadline. |
| O108 | không có | expected, không observed | Source completeness issue khi S1 final. |

Sau khi quarantine O106 và chọn current revision cho O105, có **6 current nonconflicted candidates**: O101/O102/O103/O104/O105/O107. **Không** được gọi 6 “accepted” khi O102 accuracy fail, O103 missing, O104 invalid hoặc O107 late. Raw business-key coverage `7/8=87,5%`, usable data coverage còn thấp hơn tùy policy. Nó không phải tỷ lệ `10/8=125%` từ physical receipts.

## 7. PostgreSQL lab: dữ liệu có thể tái hiện

### 7.1. Tạo bảng receipts nguồn

~~~sql
-- PostgreSQL; sử dụng database/session lab riêng.
CREATE TEMP TABLE dq_order_receipt (
  receipt_id BIGINT PRIMARY KEY,
  tenant_id TEXT NOT NULL,
  source_system TEXT NOT NULL,
  business_date DATE NOT NULL,
  order_id TEXT,
  source_revision INT,
  fingerprint TEXT,
  status TEXT,
  amount_minor BIGINT,
  currency TEXT,
  event_at TIMESTAMPTZ,
  ingested_at TIMESTAMPTZ
);

INSERT INTO dq_order_receipt VALUES
 (1,'A','ORDERS',DATE '2026-12-08','O101',1,
  'fp101','PAID',500,'VND',
  TIMESTAMPTZ '2026-12-08 09:00:00+07',
  TIMESTAMPTZ '2026-12-08 09:00:02+07'),
 (2,'A','ORDERS',DATE '2026-12-08','O101',1,
  'fp101','PAID',500,'VND',
  TIMESTAMPTZ '2026-12-08 09:00:00+07',
  TIMESTAMPTZ '2026-12-08 09:01:00+07'),
 (3,'A','ORDERS',DATE '2026-12-08','O102',1,
  'fp102','PAID',900,'VND',
  TIMESTAMPTZ '2026-12-08 09:03:00+07',
  TIMESTAMPTZ '2026-12-08 09:03:02+07'),
 (4,'A','ORDERS',DATE '2026-12-08','O103',1,
  'fp103','PAID',NULL,'VND',
  TIMESTAMPTZ '2026-12-08 09:04:00+07',
  TIMESTAMPTZ '2026-12-08 09:04:01+07'),
 (5,'A','ORDERS',DATE '2026-12-08','O104',1,
  'fp104','PAID',-20,'VND',
  TIMESTAMPTZ '2026-12-08 09:05:00+07',
  TIMESTAMPTZ '2026-12-08 09:05:02+07'),
 (6,'A','ORDERS',DATE '2026-12-08','O105',1,
  'fp105r1','PAID',700,'VND',
  TIMESTAMPTZ '2026-12-08 09:06:00+07',
  TIMESTAMPTZ '2026-12-08 09:06:02+07'),
 (7,'A','ORDERS',DATE '2026-12-08','O105',2,
  'fp105r2','PAID',750,'VND',
  TIMESTAMPTZ '2026-12-08 09:06:00+07',
  TIMESTAMPTZ '2026-12-08 10:06:00+07'),
 (8,'A','ORDERS',DATE '2026-12-08','O106',1,
  'fp106a','PAID',350,'VND',
  TIMESTAMPTZ '2026-12-08 09:07:00+07',
  TIMESTAMPTZ '2026-12-08 09:07:02+07'),
 (9,'A','ORDERS',DATE '2026-12-08','O106',1,
  'fp106b','PAID',351,'VND',
  TIMESTAMPTZ '2026-12-08 09:07:00+07',
  TIMESTAMPTZ '2026-12-08 09:07:03+07'),
 (10,'A','ORDERS',DATE '2026-12-08','O107',1,
  'fp107','PAID',200,'VND',
  TIMESTAMPTZ '2026-12-08 09:08:00+07',
  TIMESTAMPTZ '2026-12-09 09:30:00+07');
~~~

`fingerprint` trong lab chỉ là label; production phải có canonical serialization, hash/version/collision policy và quyền truy cập. Raw receipt table **cố ý không có UNIQUE(order_id)** để bảo toàn retries/revisions trong evidence. `amount_minor` gọi là đơn vị nhỏ theo domain; trong ví dụ VND đã quy định values trực tiếp ở đơn vị giả lập, không tự suy precision của mọi currency.

### 7.2. Expected registry và source manifest

~~~sql
CREATE TEMP TABLE dq_required_scope (
  tenant_id TEXT NOT NULL,
  source_system TEXT NOT NULL,
  business_date DATE NOT NULL,
  required BOOLEAN NOT NULL,
  PRIMARY KEY(tenant_id,source_system,business_date)
);

INSERT INTO dq_required_scope VALUES
 ('A','ORDERS',DATE '2026-12-08',TRUE),
 ('B','ORDERS',DATE '2026-12-08',TRUE),
 ('C','ORDERS',DATE '2026-12-08',TRUE);

CREATE TEMP TABLE dq_source_manifest (
  tenant_id TEXT NOT NULL,
  source_system TEXT NOT NULL,
  business_date DATE NOT NULL,
  source_snapshot_id TEXT,
  state TEXT NOT NULL,
  expected_keys BIGINT,
  PRIMARY KEY(tenant_id,source_system,business_date)
);

INSERT INTO dq_source_manifest VALUES
 ('A','ORDERS',DATE '2026-12-08','S1','COMPLETE',8),
 ('B','ORDERS',DATE '2026-12-08',NULL,'PENDING',NULL);

CREATE TEMP TABLE dq_expected_order (
  tenant_id TEXT NOT NULL,
  source_system TEXT NOT NULL,
  business_date DATE NOT NULL,
  order_id TEXT NOT NULL,
  PRIMARY KEY(tenant_id,source_system,business_date,order_id)
);

INSERT INTO dq_expected_order VALUES
 ('A','ORDERS',DATE '2026-12-08','O101'),
 ('A','ORDERS',DATE '2026-12-08','O102'),
 ('A','ORDERS',DATE '2026-12-08','O103'),
 ('A','ORDERS',DATE '2026-12-08','O104'),
 ('A','ORDERS',DATE '2026-12-08','O105'),
 ('A','ORDERS',DATE '2026-12-08','O106'),
 ('A','ORDERS',DATE '2026-12-08','O107'),
 ('A','ORDERS',DATE '2026-12-08','O108');
~~~

Tenant `B` required nhưng source manifest PENDING, raw không có rows; tenant `C` required nhưng không có manifest/raw. Nếu query chỉ dùng `FROM dq_order_receipt`, **B và C biến mất khỏi kiểm soát**. Một manifest `COMPLETE expected0` khác hẳn source im lặng và missing manifest; chỉ chấp nhận expected0 nếu authoritative evidence final.

### 7.3. Reference invoice độc lập và feedback records

~~~sql
CREATE TEMP TABLE dq_invoice_ref (
  tenant_id TEXT NOT NULL,
  source_system TEXT NOT NULL,
  business_date DATE NOT NULL,
  order_id TEXT NOT NULL,
  expected_amount_minor BIGINT NOT NULL,
  currency TEXT NOT NULL,
  reference_snapshot_id TEXT NOT NULL,
  PRIMARY KEY(
    tenant_id,source_system,business_date,order_id,
    reference_snapshot_id
  )
);

INSERT INTO dq_invoice_ref VALUES
 ('A','ORDERS',DATE '2026-12-08','O101',500,'VND','R1'),
 ('A','ORDERS',DATE '2026-12-08','O102',990,'VND','R1'),
 ('A','ORDERS',DATE '2026-12-08','O103',600,'VND','R1'),
 ('A','ORDERS',DATE '2026-12-08','O104',20,'VND','R1'),
 ('A','ORDERS',DATE '2026-12-08','O105',750,'VND','R1'),
 ('A','ORDERS',DATE '2026-12-08','O106',350,'VND','R1'),
 ('A','ORDERS',DATE '2026-12-08','O107',200,'VND','R1'),
 ('A','ORDERS',DATE '2026-12-08','O108',400,'VND','R1');

CREATE TEMP TABLE dq_feedback (
  feedback_id TEXT PRIMARY KEY,
  canonical_incident_id TEXT NOT NULL,
  asset_id TEXT NOT NULL,
  tenant_id TEXT NOT NULL,
  business_date DATE NOT NULL,
  order_id TEXT,
  category_claim TEXT NOT NULL,
  intake_at TIMESTAMPTZ NOT NULL,
  evidence_ref TEXT,
  triage_state TEXT NOT NULL
);

INSERT INTO dq_feedback VALUES
 ('F-001','INC-1','daily_paid_orders','A',
  DATE '2026-12-08','O108','MISSING_ORDER',
  TIMESTAMPTZ '2026-12-09 08:20+07','EV-1','TRIAGED'),
 ('F-002','INC-2','daily_paid_orders','A',
  DATE '2026-12-08','O102','WRONG_AMOUNT',
  TIMESTAMPTZ '2026-12-09 08:22+07','EV-2','TRIAGED'),
 ('F-003','INC-3','daily_paid_orders','A',
  DATE '2026-12-08','O101','DUPLICATE_DISPLAY',
  TIMESTAMPTZ '2026-12-09 08:25+07','EV-3','TRIAGED'),
 ('F-004','INC-4','daily_paid_orders','A',
  DATE '2026-12-08','O107','LATE_DATA',
  TIMESTAMPTZ '2026-12-09 09:40+07','EV-4','TRIAGED'),
 ('F-005','INC-5','daily_paid_orders','A',
  DATE '2026-12-08','O105','CHANGED_AMOUNT',
  TIMESTAMPTZ '2026-12-09 10:10+07','EV-5','TRIAGED'),
 ('F-006','INC-6','daily_paid_orders','A',
  DATE '2026-12-08',NULL,'DEFINITION_REQUEST',
  TIMESTAMPTZ '2026-12-09 10:15+07',NULL,'TRIAGED');
~~~

**Production:** mã `tenant/order/feedback` trong SQL là synthetic; không log payload hoặc định danh nhạy cảm thật. `evidence_ref` trỏ tới kho chứng cứ hạn quyền, phải validate quyền truy cập độc lập. `triage_state='TRIAGED'` chỉ xác nhận phản ánh được tiếp nhận, không phải DQ defect đã confirmed.

## 8. SQL profiling: kiểm quan sát trước khi tuyên nguyên nhân

### 8.1. Đếm đúng ba grain

~~~sql
-- PostgreSQL, giả định đã pin raw source snapshot S1.
SELECT COUNT(*) AS physical_receipts,
       COUNT(DISTINCT order_id) AS distinct_order_ids,
       COUNT(DISTINCT (order_id,source_revision))
           AS distinct_order_revisions,
       COUNT(*) FILTER (WHERE order_id IS NULL)
           AS null_business_key_receipts
FROM dq_order_receipt
WHERE tenant_id='A'
  AND source_system='ORDERS'
  AND business_date=DATE '2026-12-08';
~~~

Kỳ vọng `physical_receipts=10`, `distinct_order_ids=7`, `distinct_order_revisions=8`, `null_business_key_receipts=0`. Trong PostgreSQL, `COUNT(DISTINCT (order_id,source_revision))` sử dụng row-constructor semantics; không sao chép nguyên qua mọi SQL dialect. **Không tính completeness 10/8=125%**: mẫu số là 8 expected **logical IDs**, raw observed có 7.

### 8.2. Exact source keyset hai chiều

~~~sql
WITH actual_keys AS (
  SELECT DISTINCT tenant_id,source_system,business_date,order_id
  FROM dq_order_receipt
  WHERE tenant_id='A'
    AND source_system='ORDERS'
    AND business_date=DATE '2026-12-08'
    AND order_id IS NOT NULL
),
expected_keys AS (
  SELECT tenant_id,source_system,business_date,order_id
  FROM dq_expected_order
  WHERE tenant_id='A'
    AND source_system='ORDERS'
    AND business_date=DATE '2026-12-08'
),
missing AS (
  SELECT * FROM expected_keys
  EXCEPT SELECT * FROM actual_keys
),
extra AS (
  SELECT * FROM actual_keys
  EXCEPT SELECT * FROM expected_keys
)
SELECT 'MISSING' AS finding,order_id FROM missing
UNION ALL
SELECT 'EXTRA',order_id FROM extra
ORDER BY finding,order_id;
~~~

Kỳ vọng đúng **`MISSING O108`**; không có extra key. Source S1 được manifest xác nhận final ⇒ lỗi completeness raw có thể **CONFIRMED**. Nếu S1 chưa final hoặc expected key registry thiếu provenance, phải ghi `PENDING_REFERENCE/UNKNOWN` thay vì khẳng định producer mất O108.

### 8.3. Kiểm các source expected nhưng hoàn toàn im lặng

~~~sql
WITH observed AS (
  SELECT tenant_id,source_system,business_date,
         COUNT(*) AS physical_receipts,
         COUNT(DISTINCT order_id) AS observed_ids
  FROM dq_order_receipt
  GROUP BY tenant_id,source_system,business_date
)
SELECT e.tenant_id,e.source_system,e.business_date,
       m.state,m.source_snapshot_id,m.expected_keys,
       COALESCE(o.physical_receipts,0) AS physical_receipts,
       COALESCE(o.observed_ids,0) AS observed_ids,
       CASE
         WHEN m.tenant_id IS NULL THEN 'MISSING_MANIFEST'
         WHEN m.state <> 'COMPLETE' THEN 'PENDING_SOURCE'
         WHEN m.expected_keys IS NULL THEN 'UNKNOWN_EXPECTED'
         WHEN COALESCE(o.observed_ids,0)=m.expected_keys
           THEN 'COUNT_MATCH_REQUIRES_KEYSET_AND_RULES'
         ELSE 'COUNT_MISMATCH'
       END AS coverage_stage
FROM dq_required_scope AS e
LEFT JOIN dq_source_manifest AS m
  ON m.tenant_id=e.tenant_id
 AND m.source_system=e.source_system
 AND m.business_date=e.business_date
LEFT JOIN observed AS o
  ON o.tenant_id=e.tenant_id
 AND o.source_system=e.source_system
 AND o.business_date=e.business_date
WHERE e.required
ORDER BY e.tenant_id;
~~~

Kỳ vọng: A `COUNT_MISMATCH` vì 7/8, B `PENDING_SOURCE`, C `MISSING_MANIFEST`. Hai scope B/C có observed0 nhưng **không** là những lô “không có lỗi”. `COUNT_MATCH` cũng chưa là PASS nếu expected ID khác actual ID nhưng cùng số lượng, hoặc current records chưa usable.

### 8.4. Kiểm exact retries và same-revision conflicts

~~~sql
SELECT tenant_id,source_system,business_date,
       order_id,source_revision,
       COUNT(*) AS physical_receipts,
       COUNT(DISTINCT fingerprint) AS distinct_fingerprints,
       COUNT(*) FILTER (
         WHERE fingerprint IS NULL
       ) AS missing_fingerprint_rows
FROM dq_order_receipt
WHERE tenant_id='A'
  AND source_system='ORDERS'
  AND business_date=DATE '2026-12-08'
GROUP BY tenant_id,source_system,business_date,
         order_id,source_revision
HAVING COUNT(*) > 1
    OR COUNT(DISTINCT fingerprint) <> 1
    OR COUNT(*) FILTER (
         WHERE fingerprint IS NULL
       ) > 0
ORDER BY order_id,source_revision;
~~~

Kỳ vọng O101/r1 hai receipts same fingerprint và O106/r1 hai fingerprints **khác**. Exact retry là **physical delivery property**, không nhất thiết là data-quality violation nếu consumer chuẩn hóa đúng business grain. O106 conflict là source consistency/uniqueness issue cần source owner xác minh. Nếu fingerprint NULL, không được kết luận “identical payload” chỉ vì `COUNT(DISTINCT)` trả 0.

### 8.5. Xác định current candidates, không “last receipt wins”

~~~sql
-- PostgreSQL. Loại business IDs có bất kỳ source-revision
-- conflict/missing key trước khi chọn revision hiện hành.
WITH per_revision AS (
  SELECT tenant_id,source_system,business_date,
         order_id,source_revision,
         COUNT(DISTINCT fingerprint) AS fingerprints,
         COUNT(*) FILTER (
           WHERE fingerprint IS NULL
         ) AS missing_fingerprints
  FROM dq_order_receipt
  WHERE tenant_id='A'
    AND source_system='ORDERS'
    AND business_date=DATE '2026-12-08'
  GROUP BY tenant_id,source_system,business_date,
           order_id,source_revision
),
bad_order AS (
  SELECT DISTINCT tenant_id,source_system,business_date,
         order_id
  FROM per_revision
  WHERE order_id IS NULL
     OR source_revision IS NULL
     OR fingerprints <> 1
     OR missing_fingerprints > 0
),
good_raw AS (
  SELECT r.*
  FROM dq_order_receipt AS r
  WHERE r.tenant_id='A'
    AND r.source_system='ORDERS'
    AND r.business_date=DATE '2026-12-08'
    AND r.order_id IS NOT NULL
    AND r.source_revision IS NOT NULL
    AND NOT EXISTS (
      SELECT 1 FROM bad_order AS b
      WHERE b.tenant_id=r.tenant_id
        AND b.source_system=r.source_system
        AND b.business_date=r.business_date
        AND b.order_id=r.order_id
    )
)
SELECT DISTINCT ON (
  tenant_id,source_system,business_date,order_id
)
  order_id,source_revision,receipt_id,status,
  amount_minor,currency,event_at,ingested_at
FROM good_raw
ORDER BY tenant_id,source_system,business_date,
         order_id,source_revision DESC,receipt_id DESC;
~~~

Kỳ vọng 6 current nonconflicted candidates: O101/O102/O103/O104/O105/O107; O106 bị loại ra khỏi **candidate selection**, nhưng **không** xóa khỏi expected business population hoặc incident evidence. `DISTINCT ON` là PostgreSQL-specific; “revision lớn nhất” chỉ có ý nghĩa khi contract định nghĩa revision monotonic và source finality. O102/O103/O104 vẫn chưa hợp lệ/chính xác, nên sáu candidates này **không** được gọi “six accepted orders”.

### 8.6. Query chứng minh consumer fanout khác source duplicate

~~~sql
-- Một dashboard join thẳng physical receipts có thể trả O101
-- hai dòng. Cùng source data, chọn business current
-- sau dedupe/revision handling mới cho một O101.
SELECT order_id,COUNT(*) AS raw_display_rows
FROM dq_order_receipt
WHERE tenant_id='A'
  AND source_system='ORDERS'
  AND business_date=DATE '2026-12-08'
  AND order_id='O101'
GROUP BY order_id;
~~~

Result `O101=2 raw rows` **không** xác nhận double charge. RCA có thể là consumer dùng bảng raw receipts sai abstraction. Cách giải có thể là **publish curated current-order contract** hoặc sửa join/report thay vì bắt producer chặn retries (retries đôi khi cần thiết cho delivery reliability).

## 9. Kiểm chứng accuracy, validity và timeliness theo phản ánh

### 9.1. Amount required/valid không giống amount accurate

~~~sql
-- PostgreSQL: current-candidate fixture sau khi HOLD O106.
WITH current_order(order_id,amount_minor,currency,status) AS (
  VALUES ('O101',500::BIGINT,'VND','PAID'),
         ('O102',900::BIGINT,'VND','PAID'),
         ('O103',NULL::BIGINT,'VND','PAID'),
         ('O104',-20::BIGINT,'VND','PAID'),
         ('O105',750::BIGINT,'VND','PAID'),
         ('O107',200::BIGINT,'VND','PAID')
)
SELECT order_id,
       CASE
         WHEN status IS NULL THEN 'MISSING_STATUS'
         WHEN status='PAID' AND amount_minor IS NULL
           THEN 'MISSING_PAID_AMOUNT'
         WHEN status='PAID' AND amount_minor < 0
           THEN 'INVALID_PAID_AMOUNT'
         ELSE 'PASS_VALIDITY'
       END AS validity_outcome
FROM current_order
ORDER BY order_id;
~~~

Kỳ vọng O103 `MISSING_PAID_AMOUNT`, O104 `INVALID_PAID_AMOUNT`; O102 amount900 là số không âm nên **validity PASS** theo rule trên, nhưng vẫn có thể **accuracy FAIL** khi so hóa đơn.

### 9.2. So authoritative reference theo full grain

~~~sql
WITH current_order(order_id,amount_minor,currency) AS (
  VALUES ('O101',500::BIGINT,'VND'),
         ('O102',900::BIGINT,'VND'),
         ('O103',NULL::BIGINT,'VND'),
         ('O104',-20::BIGINT,'VND'),
         ('O105',750::BIGINT,'VND'),
         ('O107',200::BIGINT,'VND')
),
reference AS (
  SELECT order_id,expected_amount_minor,currency
  FROM dq_invoice_ref
  WHERE tenant_id='A' AND source_system='ORDERS'
    AND business_date=DATE '2026-12-08'
    AND reference_snapshot_id='R1'
)
SELECT c.order_id,c.amount_minor,
       r.expected_amount_minor,
       CASE
         WHEN r.order_id IS NULL THEN 'PENDING_REFERENCE'
         WHEN c.amount_minor IS NULL THEN 'MISSING_REQUIRED_AMOUNT'
         WHEN c.currency IS DISTINCT FROM r.currency
           THEN 'CURRENCY_MISMATCH'
         WHEN c.amount_minor
             IS DISTINCT FROM r.expected_amount_minor
           THEN 'AMOUNT_MISMATCH'
         ELSE 'PASS_ACCURACY'
       END AS accuracy_state
FROM current_order AS c
LEFT JOIN reference AS r ON r.order_id=c.order_id
ORDER BY c.order_id;
~~~

Kỳ vọng `O102 AMOUNT_MISMATCH` (900 vs 990), `O103 MISSING_REQUIRED_AMOUNT`, `O104 AMOUNT_MISMATCH` (-20 vs 20). O105 correction amount750 khớp R1. Query cố ý **chỉ kiểm current nonconflicted candidates**; O106 HOLD và O108 missing phải có những rule/evaluation ledger riêng, không coi là accuracy PASS vì vắng khỏi join. Production reference join cần full tenant/source/date/ID và approved as-of semantics; ở đây CTE đã scope một tenant/ngày và reference snapshot R1.

### 9.3. Tính ngày trễ theo original deadline

~~~sql
WITH policy AS (
  SELECT TIMESTAMPTZ '2026-12-09 08:00:00+07'
           AS original_deadline
)
SELECT r.order_id,r.event_at,r.ingested_at,
       EXTRACT(EPOCH FROM (
         r.ingested_at-r.event_at
       )) AS ingestion_lag_seconds,
       EXTRACT(EPOCH FROM (
         r.ingested_at-p.original_deadline
       )) AS seconds_after_deadline
FROM dq_order_receipt AS r
CROSS JOIN policy AS p
WHERE r.tenant_id='A' AND r.source_system='ORDERS'
  AND r.business_date=DATE '2026-12-08'
  AND r.order_id='O107';
~~~

Kỳ vọng O107 ingestion lag `87.720 giây` (24 giờ 22 phút), đến sau deadline `5.400 giây` (1 giờ 30 phút). Lưu ý đây là **ingestion lateness**, chưa chứng minh `usable_ready_at` nếu còn validation/reconciliation. Timeliness của data product phải đo **source-to-verified-usable deadline** riêng, thường chậm hơn ingest. Nếu sửa dữ liệu bằng backfill sau hạn, **historical on-time vẫn FAIL**; current validity/completeness có thể đổi sau revalidation.

### 9.4. Khi người dùng nêu bất thường nhưng không có key

Một phản ánh “tổng hôm nay giảm 25%” cần profiling:

~~~sql
-- Kiểm phân phối RAW physical receipts theo ngày
-- để khoanh vùng; không là business metric doanh thu.
SELECT business_date,
       COUNT(*) AS physical_receipts,
       COUNT(DISTINCT order_id) AS distinct_ids,
       COUNT(*) FILTER (
         WHERE amount_minor IS NULL
       ) AS missing_amount_receipts,
       COUNT(*) FILTER (
         WHERE amount_minor < 0
       ) AS negative_amount_receipts
FROM dq_order_receipt
WHERE tenant_id='A' AND source_system='ORDERS'
GROUP BY business_date
ORDER BY business_date;
~~~

So với historical baseline cùng weekday/season/promotion, source volume và contract cohorts; không chốt DQ incident chỉ vì một ngày có giá trị thấp. Tần suất giao dịch thật có thể giảm; xác định **bằng chứng source expected** trước khi gán missing. Phân biệt anomaly detection dùng để **gợi ý điều tra** và hard gate dựa trên authoritative expectation.

### 9.5. Đọc phản hồi theo incident, không chỉ số ticket

~~~sql
SELECT category_claim,
       COUNT(*) AS submissions,
       COUNT(DISTINCT canonical_incident_id)
           AS incident_groups,
       COUNT(*) FILTER (
         WHERE evidence_ref IS NULL
       ) AS submissions_without_evidence_ref
FROM dq_feedback
WHERE tenant_id='A'
  AND business_date=DATE '2026-12-08'
GROUP BY category_claim
ORDER BY category_claim;
~~~

Với fixture mỗi category một submission, counts bằng nhau. Khi duplicate reports được gộp, phải giữ cả `submissions`, `distinct reporters/affected users` (chỉ nếu được phép và dedupe đúng) và `confirmed incident count`. **Số phiếu giảm** sau khi sửa UX nút báo lỗi không chứng minh source chất lượng tốt hơn.

## 10. Từ phản hồi đến RCA: tìm nơi lỗi thật sự được tạo

### 10.1. Lineage có nhiều nút và nhiều kiểu lỗi

~~~text
User view/report
  ├─ dashboard filters, aggregation and permissions
  ↓
Data product / semantic model
  ├─ version, metric definition, join grain
  ↓
Serving curated table / API
  ├─ snapshots, cache freshness, schema
  ↓
SQL/Java transformations
  ├─ coercion, dedup, CDC revisions, currency/date join
  ↓
Ingestion pipeline
  ├─ expected source manifest, offsets, late arrivals
  ↓
Source producer/API/form
  ├─ validation, race conditions, business operation rules
  ↓
Authoritative business system/reference
  └─ invoice, payment ledger, master data, policy owner
~~~

Root cause không nhất thiết ở nút cuối. Khi dashboard join raw receipt hai lần (F-003), producer có thể hoàn toàn tuân thủ contract retry; fix đúng ở **consumer semantic model**. Với O102 source payload đã sai so invoice và transform chỉ sao chép, fix cần ở producer hoặc source mapping. Với O107 ingestion trễ, cần xác định delay nằm ở producer queue, network, connector, backpressure hay DQ verification—không mặc nhiên producer chịu lỗi.

### 10.2. Phương pháp kiểm từng boundary

Với một business key đã được phép điều tra:

1. Pin **observed consumer output** kèm report version/filter/cache time và quyền xem.
2. Pin **candidate serving snapshot**, truy vết materialization run, source/ref snapshots.
3. So output với transform-stage rows bằng **full business key** và canonical serialization.
4. So transform-stage rows với raw ingestion receipts và source manifest: missing, extra, duplicate, revision conflicts.
5. So raw ingestion với producer authoritative export/event ledger tại cùng snapshot/offset ranges.
6. So producer với original business fact/reference như invoice, order ledger, device/event provenance.
7. Tìm **boundary đầu tiên** có evidence mismatch và change timeline phù hợp; chạy controlled reproduction hoặc synthetic fixture.
8. Chốt RCA bằng causal evidence, không chỉ correlation: code/config/contract revision gây lỗi và vì sao guardrail hiện có không phát hiện.

Đừng phán nguyên nhân từ một SQL result đơn lẻ khi source/reference timestamps không cùng as-of. Nếu source snapshot S1 và reference R2 đã sửa lịch sử, so chúng có thể tạo false mismatch; cần time-travel/version matching hoặc ghi `PENDING_REFERENCE`.

### 10.3. Ma trận triage sáu feedback mẫu

| Phản hồi | Kiểm chứng | RCA có thể xác nhận | Action phù hợp |
| --- | --- | --- | --- |
| F-001 O108 missing | S1 COMPLETE, expected key O108, raw absent | Producer/connector bỏ event hoặc scope mismatch; cần trace thêm để xác định boundary. | Reconcile, repair/upstream replay; source manifest anti-join gate. |
| F-002 O102 900 vs 990 | Raw O102=900, R1 invoice=990 | Nếu producer event cũng 900 và invoice đúng, bug mapping/source capture. | Sửa producer mapping, accuracy control tại publish. |
| F-003 O101 duplicate display | Hai receipts same revision/fingerprint, one logical order | Dashboard lấy physical receipts hoặc join fanout. | Curated business grain/report fix; không chặn legitimate retries. |
| F-004 O107 late | Ingest sau 08:00 + source trace | Producer, queue hay ingest lag chưa được chứng minh chỉ từ row times. | Instrument per-stage lag, sửa bottleneck thực, timeliness gate. |
| F-005 O105 changed | r1/r2 hợp lệ theo revision policy, latest750=R1 | Có thể là correction hợp lệ; consumer thiếu as-of versioning. | Hiển thị as-of/source revision; chỉ sửa source nếu correction sai contract. |
| F-006 report chỉ PAID | Hợp đồng report PAID khác yêu cầu ORDERED | Definition/request mismatch, chưa là DQ defect. | Đổi sản phẩm/metric definition có version, consumer education. |

**Không ép “mọi feedback phải sửa source”.** Mục đích là dùng feedback để tăng khả năng kiểm soát chất lượng **tại điểm phát sinh** nếu RCA chứng minh vấn đề từ source, đồng thời chỉnh phần tiêu thụ/hợp đồng khi đó mới là nơi sai.

## 11. Root Cause Analysis có chứng cứ, không chỉ họp “5 Why”

### 11.1. Một RCA record tốt

~~~text
incident_id / confirmed problem statement
affected consumer asset, use cases and business scopes
first wrong boundary in versioned lineage
source/reference/policy snapshots and evidence links
trigger event / code or configuration change
causal mechanism and reproducible synthetic test
why existing preventive/detective controls missed it
impact: affected business keys, outcomes, SLA
containment, correction, corrective/preventive actions
owner, reviewers, target version/deployment window
verification tests and rollback condition
residual risk, follow-up date and recurrence signal
~~~

Không nên có các kết luận chung chung như “lỗi con người”, “dữ liệu bẩn”, “đội nguồn bất cẩn”. Chúng không chỉ ra **cơ chế nhân quả có thể sửa và kiểm thử**. Ví dụ: “Import service cho phép `PAID.amount_minor=NULL` vì Java mapping dùng nullable type mà không có required-field validation ở commit boundary; rule chỉ chạy downstream sau 08:00; thêm producer validation + contract test + pre-publication hard gate” rõ ràng hơn nhiều.

### 11.2. Five Whys trên O102 — ví dụ *giả thuyết* cần chứng minh

| Câu hỏi | Giả thuyết | Evidence phải kiểm |
| --- | --- | --- |
| Vì sao dashboard O102 hiển thị 900? | Curated table lưu 900. | Serving snapshot and query. |
| Vì sao curated lưu 900? | Transform copy event raw 900. | Transform SQL/Java run version. |
| Vì sao event raw là 900? | Producer emit 900. | Signed source event/CDC payload. |
| Vì sao producer emit 900? | Mapping bỏ qua discount/tax component cần cộng. | Producer code change, known-good invoice and synthetic reproduction. |
| Vì sao không bị chặn? | Chỉ kiểm nonnegative, không reconcile invoice. | Source contract, quality rule inventory, change tests. |

Không dừng ở bước 4 nếu invoice R1 không phải authoritative reference cùng effective time/currency. Nếu mapping đúng theo policy cũ nhưng definition vừa đổi, nguyên nhân có thể là **contract change không được versioned**, không phải lỗi số học.

### 11.3. Event timeline giúp tìm trigger, không kết luận chỉ từ trùng ngày

~~~text
2026-12-07 18:00  Producer deploy mapping v12
2026-12-08 09:03  Source emits O102 amount900
2026-12-08 09:03  Ingest receipt3 stores amount900
2026-12-09 07:50  Curated S1 published
2026-12-09 08:22  Analyst reports invoice expected990
2026-12-09 10:00  Investigation begins
~~~

Trùng thời gian deploy v12 là tín hiệu mạnh nhưng **chưa chứng minh** nó gây lỗi: có thể invoice reference thay đổi hay upstream data khác. Cần test v11/v12 trên cùng synthetic input, so raw/source values, lineage và code/config diff.

### 11.4. Fishbone taxonomy để không quá sớm đổ lỗi source

| Nhóm nguyên nhân | Ví dụ |
| --- | --- |
| **Contract/semantics** | Đơn `PAID` được định nghĩa khác giữa finance và commerce. |
| **Producer implementation** | Rounding/discount, key generation, required fields bỏ trống. |
| **Input process** | UI cho nhập sai, manual import thiếu validation, API client dùng schema cũ. |
| **Transport/ingest** | Queue drops, wrong partition, offsets skipped, connector lag. |
| **Transform/reference** | Join fanout, timezone casts, stale dimensions, CDC revision order. |
| **Consumer/caching** | Dashboard stale, filter mismatch, cache đọc S0 thay S1. |
| **Observability/gating** | Expected source không được đăng ký, missing mandatory rule run. |
| **Governance** | Không rõ owner, không có policy version, ngưỡng lỗi quá rộng, thiếu approvals. |

Một incident có thể có **root cause chính** ở producer và **contributing factors** ở observability (lẽ ra bị phát hiện sớm). CAPA nên xử lý cả hai: sửa nguồn và nâng khả năng phát hiện trước khi đến người dùng.

### 11.5. Mức độ tin cậy của RCA

| Mức | Diễn giải |
| --- | --- |
| `SUSPECTED` | Chỉ có correlation/log không hoàn chỉnh. |
| `SUPPORTED` | Evidence phù hợp, ít nhất một test tái hiện. |
| `CONFIRMED` | Có causal mechanism + independent evidence + owner validation. |
| `DISPUTED` | Source/reference/consumer evidence mâu thuẫn. |
| `UNDETERMINED` | Evidence không đủ; không giả nguyên nhân để đóng. |

Không dùng số tickets hay một model tự động để biến `SUSPECTED` thành `CONFIRMED`. Lưu what changed và who approved, nhất là với tác động tài chính/pháp lý.

## 12. Chọn “fix tại nguồn” đúng nghĩa

### 12.1. Tìm boundary kiểm soát tốt nhất

Một nguyên tắc thực dụng: **ngăn lỗi tại boundary sớm nhất vừa có đầy đủ dữ kiện, vừa có thẩm quyền thay đổi, vừa không phá legitimate events**. Ví dụ:

| Defect đã xác minh | Corrective control tại nguồn | Detective control downstream |
| --- | --- | --- |
| `PAID.amount_minor=NULL` từ producer | Validate required amount trước business commit/event publish. | Rule completeness ở ingestion và pre-serving. |
| `PAID.amount_minor=-20` | Business state/type-specific validator, reject/quarantine invalid input. | Validity checker cho every expected scope. |
| O102 amount900 vs invoice990 | Tính theo authoritative pricing/order-total component; producer contract/invoice reconciliation. | Accuracy diff theo full ID/currency/as-of. |
| O106 same revision hai payload khác | Atomic revision assignment/optimistic concurrency; idempotent producer key. | Same-revision fingerprint conflict hard gate. |
| O108 expected nhưng không emit | Transactional outbox/CDC with completeness watermark/manifest, replay repair. | Expected keyset anti-join, missing-source alert. |
| O107 late event | Producer queue/connector performance, retry/dead-letter repair, source deadline. | Source-to-usable SLA, per-stage lag monitoring. |
| O101 duplicate report | Producer retries có thể hợp lệ; **không cấm retry**. | Current business-key view và consumer-level join grain test. |

**Sửa tại nguồn không có nghĩa xóa dấu vết raw**. Khi nhập liệu sai, có thể phát bản correction/revision với lineage và audit thay vì sửa thẳng append-only event ledger. Kiến trúc có transactional outbox cũng không bảo đảm exactly-once external effects nếu consumer không idempotent; cần end-to-end operation ledger/reconciliation.

### 12.2. Producer validation nên xuất findings có cấu trúc

~~~text
rule_id = PAID_AMOUNT_REQUIRED
rule_version = 3
business_key_scope = tenant/source/date/order_id
source_system_version = producer-v13
observed_kind = SQL_NULL
finding = MISSING_REQUIRED_AMOUNT
decision = REJECT_OR_QUARANTINE
event_revision = 1
evidence_ref = restricted-pointer
~~~

Khác với `throw new Exception("Bad row")` rồi drop message: producer phải có **quy tắc xử lý lỗi** theo mức nghiêm trọng, retryability, ownership và feedback tới caller/upstream operator. Một validation failure có thể ngăn commit, quarantine có lý do, hoặc đánh dấu correction needed; **không silently discard** để downstream chỉ thấy ít rows hơn.

### 12.3. Preventive control nhiều tầng

~~~text
Input UI/API schema validation
     ↓
Source business transaction invariants
     ↓
Outbox/CDC manifest + completeness
     ↓
Ingestion schema and semantic contract tests
     ↓
Transformation exact reconciliation
     ↓
Serving DQ quality gate
     ↓
Consumer discrepancy feedback + recurrence monitoring
~~~

Không chỉ tin vào client-side form validation: các nguồn data import/API/batch có thể bypass UI. Server-side/source commit invariants cần thiết. Nhưng không phải rule nào cũng kiểm được ở producer, ví dụ accuracy so external accounting reference chỉ final sau vài phút; rule đó đặt ở **điểm sớm nhất có source/reference evidence đầy đủ**, và chặn serving khi chưa verified.

### 12.4. Rule ownership và versioning

Một change `amount_minor >= 0` cho trạng thái PAID phải ghi:

~~~text
rule_id / rule_version
owner, steward, impacted consumers
eligibility and business-grain definition
source contract and schema version
effective_from / effective_to
source/reference snapshot as-of requirement
NULL / zero / correction semantics
severity and release decision
exceptions/waivers with expiry and approver
rollback and historical re-evaluation policy
~~~

Nếu business policy đổi theo thời gian, **không dùng rule v3 để đánh giá lại dữ liệu năm trước như thể v3 đã có hiệu lực** trừ khi có mục đích retroactive re-evaluation được duyệt. Historical outcomes nên giữ policy version/effective time tại thời điểm đánh giá, và có thể bổ sung current re-evaluation riêng.

### 12.5. Đừng “sửa” bằng COALESCE/CAST/LOWER một cách mù quáng

Ví dụ `COALESCE(amount_minor,0)` giấu required NULL, `LOWER(customer_id)` có thể gộp hai external IDs case-sensitive, `CAST(raw_time AS timestamp)` có thể làm mất timezone, `DISTINCT` có thể che duplicate business side effects. Các transformations chỉ hợp lệ nếu **business contract xác nhận** semantics và có golden tests. Nếu không, nên ghi finding, quarantine hoặc giữ source raw để investigation.

## 13. Triển khai thay đổi nguồn an toàn

### 13.1. Quy trình change management gắn ticket

~~~text
feedback F-002
  -> incident INC-2 (confirmed accuracy mismatch)
  -> root cause RCA-2 (producer amount component)
  -> change CHG-22 (source mapping + source validator)
  -> rule DQ-ACC-07/v2
  -> deployment producer-v13
  -> correction backfill B-22 (affected source snapshot)
  -> verification RUN-22 (source/accepted key parity, R1 compare)
  -> consumer confirmation ACK-2
  -> recurrence monitor MON-22
~~~

Các IDs là synthetic. Cần liên kết **hai chiều** từ feedback tới code change và từ deploy tới affected source/consumer assets; như vậy khi một regression mới xuất hiện, biết cải tiến nào cần rollback.

### 13.2. Pre-deploy contract test

Test không chỉ chạy một “happy path”; phải bao phủ:

- Required NULL, negative, overflow và currency mismatch.
- Duplicate retry/revision conflict, out-of-order correction.
- Idempotent producer retry, source registry expected0 và missing source.
- Tenant isolation, invalid auth, malformed payload, backwards compatibility.
- Source/reference snapshot mismatch và effective time/timezone.
- Pipeline failure, rollback, replay và dead-letter handling.
- Golden case O102 (900 vs invoice990) phải tạo finding, không thể “PASS” vì số900 hợp lệ về dấu.

Tách **producer commit acceptance tests** (reject invalid raw) khỏi **downstream DQ outcome tests** (detect and block if producer bypassed); không cho một layer kiểm lỗi thay thế mọi layer khác.

### 13.3. Canary và shadow evaluation

Một cách rollout an toàn:

1. Producer chạy `v13` trên synthetic/canary tenant subset có approval.
2. Shadow-check candidate events bằng quy tắc mới, không phát external duplicate side effects.
3. So exact business keys, current revisions, invoice amounts, error rates và timeliness với version cũ trên cùng scopes.
4. Kiểm security/privacy, schema backward compatibility, DB/queue throughput và consumer decoding.
5. Tăng traffic theo risk policy; giữ rollback route và last-known-good snapshot.
6. Chỉ công nhận fix “verified” khi affected historical scopes đã được tái kiểm **và** regression tests không tìm critical errors.

**Canary PASS chỉ chứng minh canary scope.** Không extrapolate từ một tenant nhỏ sang tất cả tenants nếu data mix/permissions khác nhau.

### 13.4. Feature flags không là cách giữ hai “sự thật” mãi mãi

Khi producer v12/v13 chạy song song, mỗi event phải mang schema/policy version hoặc có deterministic routing. Nếu cùng logical order ID/r1 nhưng hai versions phát amounts khác nhau, sẽ thành same-revision conflict như O106. Không “fix” bằng random last writer wins. Deployment phải có source revision fencing/idempotent publish và migration plan cho consumers cũ.

## 14. Historical repair, replay và backfill không phải “đã giải quyết”

### 14.1. Fix code chỉ ảnh hưởng dữ liệu tương lai

Nếu producer-v13 sửa O102, record amount900 đã publish vẫn có thể tồn tại trong raw, curated, dashboard cache hoặc exported CSV. Không đóng F-002 chỉ vì unit test v13 PASS. Cần:

~~~text
identify affected source snapshots and business keys
approve authoritative correction/revision
replay affected transformations with versioned inputs
invalidate stale caches and downstream exports as approved
run mandatory DQ rules and exact expected-keyset reconciliation
retain original history, source lineage and incident audit
notify affected consumers of corrected verified snapshot
~~~

Đừng overwrite raw event nếu audit/lineage cần giữ. Sửa business payment/tax side effects không đồng nghĩa update báo cáo: có thể cần external reconciliation/compensating transaction được source owner phê duyệt.

### 14.2. Trạng thái current và historical phải độc lập

Giả sử S1 có O102=900, source correction trong S2 là O102 revision2=990, reference R1 vẫn expected990:

| Snapshot/as-of | Amount | Accuracy | Kết luận |
| --- | ---: | --- | --- |
| S1 | 900 | FAIL | Defect gốc đã xác nhận. |
| S2 | 990 | PASS current | Corrected value, sau khi revalidation. |
| S1 báo cáo lúc deadline 08:00 | 900 | FAIL | Không bị viết lại bởi S2. |
| S2 verified lúc 11:00 | 990 | PASS current, late historical | Hai đánh giá khác nhau. |

**Không dùng PASS S2 để thay historical verdict S1**, cũng không dùng source ngày nay đúng để phủ nhận việc người dùng đã ra quyết định sai trước đó.

### 14.3. Idempotent correction và replay

Một rerun có thể được kích hoạt nhiều lần bởi source retransmission, pipeline retry, API retry hoặc admin thao tác. Idempotency key phải phản ánh domain như `(tenant,source,logical_id,revision,source_snapshot)` và operation purpose. Cùng key nhưng payload khác phải báo conflict, không overwrite. Serving promotion nên dùng versioned candidate pointer hoặc atomic swap; output findings và notifications cần duplicate suppression. Không hứa exactly-once external effects chỉ vì local database transaction chạy thành công.

### 14.4. Containment trước, repair sau, prevention dài hạn

1. **Contain:** gắn data product `PROVISIONAL/HOLD`, giữ last-known-good nếu hợp đồng cho phép, báo users cần tránh hành động nào.
2. **Isolate:** pin affected source/reference snapshots, business keyset và impacted consumers.
3. **Repair:** correction, replay, backfill có approval/evidence.
4. **Verify:** mandatory six-dimensional DQ, exact IDs, right as-of reference, original deadline.
5. **Prevent:** producer validation/outbox, contract tests và recurrence alerts.
6. **Communicate:** ghi lại thay đổi visible data, limitation, consumer acknowledgment và cách re-open.

### 14.5. Late arrivals phải tái kiểm kỳ lịch sử

O107 business_date08 nhưng ingest ngày09. Query chỉ đọc `DATE(ingested_at)=business_date` làm O107 biến mất. Khi correction/late data đến:

~~~text
identify impacted original business-day scopes
invalidate affected candidate snapshot and stale PASS
create a new versioned evaluation, not rewrite old run
reconcile expected/raw/current/accepted logical keysets
re-evaluate dependent rule/ref and propagation to consumers
retain original business deadline and late verdict
~~~

Nếu đến ngoài retention hoặc sau source finality, phải ghi incident/timeliness failure hoặc exception policy có chứng cứ; không đơn giản bỏ event vì “đã hết cửa sổ”.

## 15. Xác minh fix trước khi đóng phản hồi

### 15.1. Acceptance criteria theo loại lỗi

| Defect/fix | Evidence sau khi sửa | Hard gate |
| --- | --- | --- |
| Missing O108 | O108 nằm trong source/accepted keyset mới, không extra keys, manifest final. | Exact keyset reconciliation. |
| Wrong O102 | Latest approved source revision amount990, matches R1. | Accuracy theo amount/currency/as-of. |
| Missing O103 amount | Required amount present hoặc not-applicable policy được owner duyệt. | Completeness field rule. |
| Invalid O104 negative PAID | Producer sửa/reject theo state-specific policy, không silently drop. | Source validity và output eligibility. |
| Conflicted O106 | Source xác định một authorized payload per revision, conflict resolved có audit. | Same-revision fingerprint hard gate. |
| Late O107 | Future events meet SLO, historical lateness preserved. | Timeliness và recurrence monitoring. |
| O101 double display | Dashboard hiển thị đúng một logical order, raw retry vẫn có audit. | Consumer business-grain contract. |
| F-006 definition request | Approved versioned metric, consumers được giải thích. | Contract compatibility/change review. |

Không thể tuyên fix thành công chỉ vì “số ticket giảm”. Cần SQL/Java tests trên **đúng affected keyset, snapshot, reference, rule version** và chứng cứ guardrails cho future events.

### 15.2. Phân biệt ba loại coverage

~~~text
expected raw business IDs for A             = 8
observed distinct raw IDs                   = 7
raw business-key coverage                   = 7/8 = 87.5%

current nonconflicted candidates            = 6
current-candidate coverage                  = 6/8 = 75%
verified usable data                        = separately measured
~~~

Tỷ lệ 75% **chưa** là usable coverage: O102/O103/O104 vẫn có findings, O107 late theo deadline. Mỗi tỷ lệ phải có grain/denominator, eligibility, exclusions, snapshot và measurement state. Scope B/C chưa final **không** thể bị gộp vào mẫu số rồi báo một tỷ lệ “chắc chắn” không có expected registry.

### 15.3. Dùng expected registry để không quên mandatory checks

~~~sql
-- PostgreSQL lab: mandatory check inventory.
CREATE TEMP TABLE dq_required_check (
  tenant_id TEXT NOT NULL,
  source_system TEXT NOT NULL,
  business_date DATE NOT NULL,
  rule_id TEXT NOT NULL,
  rule_version INT NOT NULL,
  PRIMARY KEY (
    tenant_id,source_system,business_date,rule_id,rule_version
  )
);

INSERT INTO dq_required_check VALUES
 ('A','ORDERS',DATE '2026-12-08','SOURCE_KEYSET',1),
 ('A','ORDERS',DATE '2026-12-08','PAID_AMOUNT',1),
 ('A','ORDERS',DATE '2026-12-08','INVOICE_ACCURACY',1),
 ('A','ORDERS',DATE '2026-12-08','SOURCE_TIMELINESS',1),
 ('B','ORDERS',DATE '2026-12-08','SOURCE_KEYSET',1),
 ('C','ORDERS',DATE '2026-12-08','SOURCE_KEYSET',1);

CREATE TEMP TABLE dq_check_result (
  tenant_id TEXT NOT NULL,
  source_system TEXT NOT NULL,
  business_date DATE NOT NULL,
  rule_id TEXT NOT NULL,
  rule_version INT NOT NULL,
  input_snapshot_id TEXT,
  state TEXT NOT NULL,
  outcome TEXT NOT NULL,
  eligible_keys BIGINT,
  invalid_keys BIGINT,
  PRIMARY KEY (
    tenant_id,source_system,business_date,rule_id,rule_version
  )
);

INSERT INTO dq_check_result VALUES
 ('A','ORDERS',DATE '2026-12-08','SOURCE_KEYSET',1,
  'S1','COMPLETE','FAIL',8,1),
 ('A','ORDERS',DATE '2026-12-08','PAID_AMOUNT',1,
  'S1','COMPLETE','FAIL',6,2),
 ('A','ORDERS',DATE '2026-12-08','INVOICE_ACCURACY',1,
  'S1','COMPLETE','FAIL',6,3),
 ('B','ORDERS',DATE '2026-12-08','SOURCE_KEYSET',1,
  NULL,'PENDING','UNKNOWN',NULL,NULL);
~~~

Các số là **illustrative evaluation metrics** trên rule-specific eligible scope; không xem O106 conflict là accuracy PASS vì không có trong current candidates. A `SOURCE_TIMELINESS` và C `SOURCE_KEYSET` chưa có result: bắt buộc ghi `MISSING_RESULT`.

~~~sql
SELECT e.tenant_id,e.rule_id,
       COALESCE(r.state,'MISSING_RESULT') AS state,
       COALESCE(r.outcome,'UNKNOWN') AS outcome
FROM dq_required_check AS e
LEFT JOIN dq_check_result AS r
  ON r.tenant_id=e.tenant_id
 AND r.source_system=e.source_system
 AND r.business_date=e.business_date
 AND r.rule_id=e.rule_id
 AND r.rule_version=e.rule_version
ORDER BY e.tenant_id,e.rule_id;
~~~

Kỳ vọng **6 mandatory instances, 4 stored result rows, 2 MISSING_RESULT** (A timeliness, C keyset). Chỉ **3/6=50% COMPLETE** (3 rows A), vì B PENDING không được đếm complete. Không dùng 4/6 = 66,7% rồi gọi là verified coverage. Quyết định release với source/rule incompleteness là HOLD/BLOCK theo approved risk policy.

### 15.4. Checklist cho verified resolution

~~~text
authoritative source/tenant/day manifest is final
input/reference/policy snapshots match candidate
expected business keys reconciled both directions
no unresolved revision conflicts or required NULL keys
all mandatory rule instances have COMPLETE results
critical outcomes pass approved release policy
historical SLA retained separately from current readiness
consumer use case reproduced on verified output
source preventive tests and monitoring are deployed
owner reviews outcome, communications and evidence
~~~

Một query chỉ đọc observed rows không thể bảo đảm điều kiện “mọi expected source đều được kiểm” khi tenant C hoàn toàn không có dữ liệu. `PASS` cần cả **presence of expected work**, không chỉ kết quả của những checks tình cờ đã chạy.

## 16. Đo vòng phản hồi bằng chỉ số có mẫu số đúng

### 16.1. Không lấy số complaint tuyệt đối làm chất lượng dữ liệu

Sau chiến dịch “hãy báo vấn đề”, tickets có thể tăng từ 20 lên 100 dù defect rate thực giảm: nhiều người biết kênh feedback hơn. Ngược lại, số tickets giảm có thể do người báo không còn dùng sản phẩm hoặc đã chuyển sang “sửa tay” Excel.

Nên đo **ba nhóm metrics độc lập**:

1. **Signal capture:** submissions, distinct reporter teams, active users, evidence completeness và feedback latency.
2. **Confirmed DQ defects:** distinct business IDs với confirmed findings theo eligible/expected population và sáu chiều.
3. **Prevention outcomes:** producer invalid emission, recurrence, first-pass source quality, source-to-usable timeliness và user impact sau fix.

Một ticket có thể mô tả nhiều defects; một defect có thể được nhiều users báo. Đếm raw tickets không cho số affected entities chính xác.

### 16.2. Các chỉ số và denominator cần định nghĩa

| Chỉ số | Công thức/đơn vị | Cảnh báo |
| --- | --- | --- |
| **Feedback intake coverage** | Active reporter teams / eligible target teams. | Không có report không phải PASS. |
| **Evidence completeness** | Cases có minimum evidence / cases cần triage. | Dùng restricted ref cho PII, không yêu cầu public data. |
| **Triage time** | `triaged_at-received_at`. | SLA theo severity/working calendar. |
| **Time to confirmation** | `confirmed_at-received_at`. | PENDING cases vẫn có trong coverage. |
| **Time to containment** | `contained_at-detected_at`. | Containment không phải source fix. |
| **Time to verified resolution** | `verified_at-received_at`. | CLOSED ticket không đủ. |
| **Confirmed defect rate** | Distinct confirmed bad keys / distinct eligible keys. | Một key có thể nhiều findings. |
| **Source escape rate** | Confirmed escaped bad keys / verified served eligible keys. | Phụ thuộc reporting coverage. |
| **First-pass source quality** | Keys đạt producer controls lần đầu / eligible source keys. | Retry/correction không double-count. |
| **Recurrence rate** | RCA categories tái xuất hiện / resolved RCA cohorts. | Theo dõi window/rule version. |
| **Fix verification coverage** | Actions được fully verified / actions tới hạn verify. | PENDING/CHECK_ERROR không COMPLETE. |
| **Historical readiness SLA** | On-time verified snapshots / scheduled expected snapshots. | Không sửa lịch sử khi backfill. |
| **Consumer recovery** | Affected users/teams đã nhận verified correction / cần thông báo. | Giới hạn quyền và consent. |

Các metrics cần lưu cohort/source, window, grain/denominator, policy version, measurement state và snapshot IDs. Không công bố một tỷ lệ khi tử hoặc mẫu số UNKNOWN.

### 16.3. Grain của business defect rate

\[
\text{Confirmed source defect rate}
=
\frac{\#\{\text{distinct eligible IDs with confirmed source defect}\}}
     {\#\{\text{distinct eligible IDs in authoritative scope}\}}.
\]

Trong fixture cố ý có nhiều lỗi, nếu đếm O102 wrong, O103 missing amount, O104 invalid, O106 conflict, O107 late, O108 missing thì có sáu **distinct** affected IDs trên 8 expected → `6/8=75%`. Đây chỉ là ví dụ, **không đại diện dữ liệu production**. Không coi O101 raw retry tự là source defect nếu retry contract cho phép; không cộng trùng khi một ID đồng thời vi phạm nhiều dimensions. Tách confirmed DQ issue với xác định chính xác **root-cause-at-source**.

### 16.4. So before/after cần cùng ngữ nghĩa

| Giai đoạn | Eligible IDs | Confirmed defective IDs | Rate |
| --- | ---: | ---: | ---: |
| Before 28 ngày | 100.000 | 1.200 | 1,20% |
| After 28 ngày | 120.000 | 360 | 0,30% |

Rate giảm 0,90 điểm phần trăm, tương ứng 75% tương đối. Tuy nhiên kết luận “source fix giảm lỗi 75%” cần kiểm **cùng rule/version, source mix, time windows, reporting coverage, seasonality và reference availability**. Nếu sau deploy nhiều records không được scan hoặc checker bị tắt, rate có thể giảm giả. Có thể dùng matched cohorts, control group/shadow run hoặc interrupted-time-series khi phù hợp; không gọi correlation là causal proof.

### 16.5. Đừng tối ưu một metric để làm hại metric khác

Nếu producer validation chặn invalid events bằng cách silently discard chúng, “invalid rows observed downstream” giảm về 0, nhưng **completeness có thể sụp đổ**. Đo cùng lúc:

~~~text
submitted logical operations
accepted valid operations
rejected and quarantined operations with reason
corrected/retried operations
final expected/observed keyset coverage
source-to-usable on-time at original deadline
confirmed consumer-escaped defects
~~~

Trạng thái rejected phải có remediation và feedback tới source submitter; không coi loss là prevention. Nếu rule chỉ đo accepted population thì **denominator bias** sẽ che những events bị loại ngay tại nguồn.

## 17. Ưu tiên cải tiến theo rủi ro và phạm vi, không theo người nói to nhất

### 17.1. Các yếu tố quyết định

- **Severity:** có nguy cơ mất tiền, sai quyết định, vi phạm riêng tư, pháp lý hoặc an toàn không?
- **Affected scope:** distinct business keys, affected users/tenants và downstream dependencies.
- **Frequency/recurrence:** một lần, thường xuyên, nhiều products hay historical.
- **Evidence confidence:** confirmed, suspected hay disputed; uncertainty không làm critical risk biến mất.
- **Time sensitivity:** business deadline, regulatory cutoff và duration of incorrect serving.
- **Fix effort/dependencies:** producer deploy, contract compatibility, repair cost và rollback.
- **Risk of side effects:** fix có gây source event loss, double effect hoặc downstream incompatibility không?
- **Equity/observability:** nhóm ít quyền báo, assets ít quan sát, high-stakes use cases.

Weighted scoring/RICE chỉ hỗ trợ backlog bình thường; **critical hard gates không được weighted score bù**. Một confirmed incident tài chính nghiêm trọng phải được escalated theo incident policy, không bị trì hoãn vì ticket count thấp.

### 17.2. Ma trận quyết định cho case mẫu

| Case | Rủi ro nếu confirmed | Evidence còn cần | Hành động ưu tiên |
| --- | --- | --- | --- |
| O102 wrong amount | High nếu phục vụ đối soát. | Producer/invoice provenance và mapping. | Contain, independent accuracy verify, source fix. |
| O108 missing | High nếu required order và S1 final. | Producer source event/outbox/offset trace. | HOLD incomplete batch, repair missing. |
| O106 conflict | Critical nếu tạo double/incorrect operation. | Revision authority và side-effect ledger. | Quarantine, fencing/idempotency fix. |
| O107 late | Theo original SLA/consumer deadline. | Per-stage lag metrics. | SLO incident, queue/source bottleneck fix. |
| O101 duplicate display | Có thể làm user nhìn sai; không tự double charge. | Curated join + operation ledger. | Fix consumer grain và kiểm charge riêng. |
| F-006 definition | Product/contract request. | Owner-approved expected semantics. | Versioned semantic contract change. |

### 17.3. Tránh incentives làm méo metrics

Nếu KPI thưởng số tickets đóng/ngày, team có thể gộp bừa, đóng `CANNOT_REPRODUCE` quá sớm hoặc sửa dashboard để hết phản ánh mà producer vẫn sai. Kết hợp time-to-useful-response, evidence quality, **verified source fix**, consumer recovery, recurrence/reopen rate và confirmed escaped defects. Báo raw counts khi mẫu nhỏ; không tuyên giảm 100% bền vững nếu chỉ từ một incident xuống 0.

### 17.4. Ưu tiên phản hồi ít tiếng nói

Một vùng nhỏ có obligation compliance vẫn có thể cần sửa trước một dashboard đông users. Khi phân tích reporting rate, cân nhắc access, active usage, language, timezones và khả năng gửi evidence. Authentication/rate limits bảo vệ chống spam nhưng không ngăn người dùng hợp lệ hoặc yêu cầu họ đăng dữ liệu nhạy cảm vào kênh public.

## 18. Java 17+: tiếp nhận phản hồi có cấu trúc

### 18.1. Tách quan sát, kỳ vọng và chứng cứ

~~~java
import java.time.Instant;
import java.time.LocalDate;
import java.util.Objects;

public record DqFeedbackIntake(
    String feedbackId,
    String assetId,
    String tenantId,
    LocalDate businessDate,
    String restrictedBusinessKeyRef,
    String observedSummary,
    String expectedSummary,
    String restrictedEvidenceRef,
    Instant observedAt,
    String reporterContactRef) {

    public DqFeedbackIntake {
        requireNonblank(feedbackId,"feedbackId");
        requireNonblank(assetId,"assetId");
        requireNonblank(tenantId,"tenantId");
        Objects.requireNonNull(businessDate,"businessDate");
        requireNonblank(observedSummary,"observedSummary");
        Objects.requireNonNull(observedAt,"observedAt");
        requireNonblank(reporterContactRef,"reporterContactRef");
        // Expected/evidence may be absent at intake:
        // route to NEEDS_EVIDENCE rather than inventing them.
    }

    private static void requireNonblank(
            String value,String name) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(
                name + " is required");
        }
    }
}
~~~

Trong use case order-day, `businessDate` bắt buộc cho triage chi tiết. Nếu người dùng chưa biết kỳ nghiệp vụ, một intake draft DTO riêng có trường nullable và triage bổ sung; **không đoán “hôm nay”** để làm source scope. `restrictedBusinessKeyRef` nên là opaque handle và chỉ resolve trong trusted authorization boundary. Free-text summary có thể chứa PII, nên không đưa thẳng vào logs/public search index.

### 18.2. Domain enums

~~~java
public enum FeedbackState {
    RECEIVED,
    NEEDS_EVIDENCE,
    TRIAGED,
    INVESTIGATING,
    CONFIRMED_DQ,
    EXPECTED_BEHAVIOR,
    NOT_DQ_DEFECT,
    SOURCE_FIX_PLANNED,
    CONSUMER_FIX_PLANNED,
    FIX_IMPLEMENTED,
    VERIFYING,
    RESOLVED_VERIFIED,
    COMMUNICATED,
    MONITORED,
    REOPENED
}

public enum DqDimension {
    COMPLETENESS,
    VALIDITY,
    ACCURACY,
    CONSISTENCY,
    UNIQUENESS,
    TIMELINESS
}

public enum RootCauseLayer {
    SOURCE_PRODUCER,
    INGESTION,
    TRANSFORMATION,
    REFERENCE,
    CONSUMER,
    CONTRACT,
    UNKNOWN
}

public enum MeasurementState {
    COMPLETE,
    PARTIAL_WITH_CONFIRMED_FAIL,
    PENDING,
    MISSING_RESULT,
    CHECK_ERROR
}

public enum RuleOutcome {
    PASS, FAIL, UNKNOWN, NOT_APPLICABLE
}
~~~

Các enum minh họa là types của học viên; production cần persistent schema migrations và approved transitions. Không dùng literal `CLOSED` thay cho cả `EXPECTED_BEHAVIOR` và `RESOLVED_VERIFIED`.

### 18.3. Triage theo trạng thái evidence, không chỉnh source tự động

~~~java
import java.util.Objects;

public final class FeedbackRouting {
    private FeedbackRouting() {}

    public enum EvidenceStatus {
        SUFFICIENT,
        INSUFFICIENT,
        DISPUTED
    }

    public record TriageDecision(
            FeedbackState nextState,
            String reasonCode) {
        public TriageDecision {
            Objects.requireNonNull(nextState);
            Objects.requireNonNull(reasonCode);
        }
    }

    public static TriageDecision triage(
            DqFeedbackIntake feedback,
            EvidenceStatus evidence) {
        Objects.requireNonNull(feedback);
        Objects.requireNonNull(evidence);
        return switch (evidence) {
            case SUFFICIENT -> new TriageDecision(
                FeedbackState.TRIAGED,
                "EVIDENCE_READY_FOR_VALIDATION");
            case INSUFFICIENT -> new TriageDecision(
                FeedbackState.NEEDS_EVIDENCE,
                "REQUEST_SECURE_SOURCE_OR_REFERENCE_EVIDENCE");
            case DISPUTED -> new TriageDecision(
                FeedbackState.INVESTIGATING,
                "REQUIRES_DOMAIN_OWNER_RESOLUTION");
        };
    }
}
~~~

`SUFFICIENT` chỉ cho phép bắt đầu xác minh, không xác nhận data defect. Không triển khai `if (userSaysWrong) source.update(...)` hoặc tự để một model sinh SQL UPDATE từ free-text feedback. Mọi source change cần lineage evidence, owner approval, canary và audit.

### 18.4. Authorization và data-error classification độc lập

Một field `tenantId="A"` hợp lệ không cấp quyền xem tenant A. Trusted boundary phải authenticate caller, authorize tenant+asset+purpose, kiểm evidence reference scope, redaction, retention và audit. Nếu constructor ném `IllegalArgumentException` do request thiếu field, đây là **invalid intake**, không phải source data quality FAIL. Nếu SQL checker timeout, đó là `CHECK_ERROR/UNKNOWN`; một data finding chỉ confirmed khi checker có đủ rule/reference/snapshot evidence.

## 19. Java 17+: quyết định verified resolution theo nhiều gate

### 19.1. Typed summary với unknown counts

~~~java
import java.util.Objects;

public record DqEvaluationSummary(
    String inputSnapshotId,
    String referenceSnapshotId,
    String policyVersion,
    MeasurementState measurementState,
    RuleOutcome ruleOutcome,
    Long eligibleKeys,
    Long invalidKeys) {

    public DqEvaluationSummary {
        Objects.requireNonNull(inputSnapshotId);
        Objects.requireNonNull(policyVersion);
        Objects.requireNonNull(measurementState);
        Objects.requireNonNull(ruleOutcome);
        if (eligibleKeys != null && eligibleKeys < 0L) {
            throw new IllegalArgumentException(
                "Negative eligible count");
        }
        if (invalidKeys != null && invalidKeys < 0L) {
            throw new IllegalArgumentException(
                "Negative invalid count");
        }
        if (measurementState == MeasurementState.COMPLETE) {
            if (eligibleKeys == null || invalidKeys == null) {
                throw new IllegalArgumentException(
                    "COMPLETE requires measured counts");
            }
            if (invalidKeys > eligibleKeys) {
                throw new IllegalArgumentException(
                    "Invalid count exceeds eligible count");
            }
        }
    }
}
~~~

`Long` nullable phân biệt SQL NULL/UNKNOWN và số 0 đã đo. Một checker timeout sau 7/8 orders **không** được tạo `COMPLETE invalidKeys=0`. Record cũng chưa chứng minh source manifest final hay expected rule instances có mặt; điều đó phải kiểm ở orchestration.

### 19.2. Gate ngăn closure sớm

~~~java
import java.util.List;
import java.util.Objects;

public final class VerifiedResolutionGate {
    private VerifiedResolutionGate() {}

    public enum Decision {
        VERIFIED_READY,
        CONFIRMED_BLOCKER,
        INSUFFICIENT_EVIDENCE
    }

    public record RequiredEvidence(
            boolean sourceManifestFinal,
            boolean snapshotsMatchCandidate,
            boolean exactExpectedKeysetMatches,
            boolean allRequiredRuleResultsPresent,
            boolean preventiveControlDeployed,
            boolean impactedConsumersRevalidated,
            List<DqEvaluationSummary> mandatoryResults) {
        public RequiredEvidence {
            Objects.requireNonNull(mandatoryResults);
            mandatoryResults = List.copyOf(mandatoryResults);
        }
    }

    public static Decision decide(RequiredEvidence e) {
        Objects.requireNonNull(e);
        if (e.mandatoryResults().stream().anyMatch(
                r -> r.ruleOutcome() == RuleOutcome.FAIL)) {
            return Decision.CONFIRMED_BLOCKER;
        }
        if (!e.sourceManifestFinal()
                || !e.snapshotsMatchCandidate()
                || !e.exactExpectedKeysetMatches()
                || !e.allRequiredRuleResultsPresent()
                || !e.preventiveControlDeployed()
                || !e.impactedConsumersRevalidated()) {
            return Decision.INSUFFICIENT_EVIDENCE;
        }
        boolean completePass = e.mandatoryResults().stream()
            .allMatch(r ->
                r.measurementState() == MeasurementState.COMPLETE
                && r.ruleOutcome() == RuleOutcome.PASS);
        return completePass
            ? Decision.VERIFIED_READY
            : Decision.INSUFFICIENT_EVIDENCE;
    }
}
~~~

**Giới hạn:** code không tự xác minh mandatoryResults có đúng expected IDs/versions, không duplicates và không empty-list false pass. Caller phải so expected rule registry chính xác trước khi gán `allRequiredRuleResultsPresent=true`. Java `allMatch` trả true cho empty list nhưng flag phải false khi registry required nonempty. `NOT_APPLICABLE` cần approved applicability policy thay vì ép PASS. `VERIFIED_READY` hỗ trợ owner review, chưa là quyền automatic production publish.

### 19.3. Critical FAIL và missing check không được weighted score bù

99 rules PASS, một critical FAIL → `CONFIRMED_BLOCKER`. 99 PASS, một rule missing → `INSUFFICIENT_EVIDENCE`, không 99/99=100%. Đừng tạo default `DqEvaluationSummary` với count0 khi không nhận được kết quả; `MISSING_RESULT` là trạng thái không biết.

### 19.4. Không tự động hóa hành động có hậu quả

Java classifier/gate hỗ trợ routing có chứng cứ, nhưng không tự xóa dữ liệu, khóa tài khoản, phát charge, sửa authoritative facts hoặc gửi PII qua email. Changes cần owner approval, security scope, transactional safeguards và audit.

## 20. SQL ledger cho feedback, RCA và hành động sửa lỗi

### 20.1. Các danh tính khác nhau phải có bảng/quan hệ riêng

~~~text
feedback submission (raw observation, permissioned evidence)
  -> incident (canonical issue)
  -> RCA (confirmed cause and owner)
  -> corrective/preventive action (change/rollback)
  -> verification run (source/reference/policy snapshot)
  -> communication/acknowledgment (per reporter rights)
~~~

Một incident có nhiều submissions; một RCA có thể liên quan nhiều incidents. Tạo bảng/quan hệ riêng để biết source đã sửa hay chỉ ticket được đóng. Dưới đây là **PostgreSQL lab schema**, không phải production DDL áp đặt.

### 20.2. Incident và action versioned records

~~~sql
CREATE TEMP TABLE dq_incident (
  incident_id TEXT PRIMARY KEY,
  asset_id TEXT NOT NULL,
  tenant_id TEXT NOT NULL,
  source_system TEXT,
  business_date DATE,
  primary_dimension TEXT,
  confirmation_state TEXT NOT NULL,
  root_cause_layer TEXT NOT NULL,
  severity TEXT NOT NULL,
  accountable_owner TEXT NOT NULL,
  source_snapshot_id TEXT,
  reference_snapshot_id TEXT,
  created_at TIMESTAMPTZ NOT NULL,
  last_changed_at TIMESTAMPTZ NOT NULL,
  CHECK (last_changed_at >= created_at)
);

CREATE TEMP TABLE dq_source_action (
  action_id TEXT PRIMARY KEY,
  incident_id TEXT NOT NULL REFERENCES dq_incident(incident_id),
  action_kind TEXT NOT NULL,
  target_boundary TEXT NOT NULL,
  owner_ref TEXT NOT NULL,
  approved_change_ref TEXT,
  target_policy_version TEXT,
  deployment_state TEXT NOT NULL,
  verification_state TEXT NOT NULL,
  prevention_rule_id TEXT,
  evidence_ref TEXT
);
~~~

Một production ledger thường cần many-to-many association giữa incidents và actions, immutable status transition history, access control và legal retention. Không đưa customer name, email hoặc invoice image vào bảng shared dashboard; `evidence_ref` trỏ protected store. Một string `approved_change_ref` không tự cấp quyền deploy.

### 20.3. Giữ root cause UNKNOWN khi chưa có chứng cứ

~~~sql
INSERT INTO dq_incident VALUES
 ('INC-1','daily_paid_orders','A','ORDERS',
  DATE '2026-12-08','COMPLETENESS',
  'CONFIRMED','UNKNOWN','HIGH','source-steward',
  'S1',NULL,
  TIMESTAMPTZ '2026-12-09 08:20+07',
  TIMESTAMPTZ '2026-12-09 09:00+07'),
 ('INC-2','daily_paid_orders','A','ORDERS',
  DATE '2026-12-08','ACCURACY',
  'CONFIRMED','SOURCE_PRODUCER','HIGH','orders-owner',
  'S1','R1',
  TIMESTAMPTZ '2026-12-09 08:22+07',
  TIMESTAMPTZ '2026-12-09 10:00+07'),
 ('INC-3','daily_paid_orders','A','ORDERS',
  DATE '2026-12-08','UNIQUENESS',
  'NOT_SOURCE_DQ','CONSUMER','MEDIUM','analytics-owner',
  'S1',NULL,
  TIMESTAMPTZ '2026-12-09 08:25+07',
  TIMESTAMPTZ '2026-12-09 10:30+07');

INSERT INTO dq_source_action VALUES
 ('ACT-21','INC-2','CORRECTIVE','SOURCE_PRODUCER',
  'orders-owner','CHG-22','producer-v13',
  'PLANNED','NOT_VERIFIED',
  'INVOICE_AMOUNT_RECONCILIATION',NULL),
 ('ACT-22','INC-3','CORRECTIVE','CONSUMER_SEMANTIC_MODEL',
  'analytics-owner','CHG-23','report-v5',
  'PLANNED','NOT_VERIFIED',
  'LOGICAL_ORDER_GRAIN_CONTRACT',NULL);
~~~

INC-1 source key O108 missing là confirmed but **first wrong boundary chưa xác định**; giữ `root_cause_layer=UNKNOWN`. INC-3 phản ánh trải nghiệm duplicate, không mặc nhiên là double charge/source problem, nên action target là consumer model. Phân loại `NOT_SOURCE_DQ` không được dùng để xóa ảnh hưởng của người báo.

### 20.4. SQL phân biệt action đã đăng ký với action verified

~~~sql
SELECT i.incident_id,i.confirmation_state,
       i.root_cause_layer,
       COUNT(a.action_id) AS linked_actions,
       COUNT(*) FILTER (
         WHERE a.verification_state='VERIFIED'
       ) AS verified_actions
FROM dq_incident AS i
LEFT JOIN dq_source_action AS a
  ON a.incident_id=i.incident_id
GROUP BY i.incident_id,i.confirmation_state,
         i.root_cause_layer
ORDER BY i.incident_id;
~~~

Kỳ vọng INC-1 không có action, INC-2/INC-3 có một action mỗi incident và verified0. `COUNT(*)` sau LEFT JOIN trả 1 kể cả khi không có matching row; **dùng `COUNT(a.action_id)` để đếm actions thật**. Không coi issue fixed chỉ vì đã gắn ticket với code change.

### 20.5. Screening trước khi owner review

~~~sql
SELECT a.action_id,i.incident_id,
       CASE
         WHEN a.deployment_state <> 'DEPLOYED'
           THEN 'PENDING_DEPLOYMENT'
         WHEN a.verification_state <> 'VERIFIED'
           THEN 'PENDING_VERIFICATION'
         WHEN a.approved_change_ref IS NULL
           THEN 'MISSING_CHANGE_APPROVAL'
         ELSE 'READY_FOR_OWNER_REVIEW'
       END AS action_stage
FROM dq_source_action AS a
JOIN dq_incident AS i
  ON i.incident_id=a.incident_id;
~~~

`READY_FOR_OWNER_REVIEW` vẫn chưa `RESOLVED_VERIFIED`. Owner phải xác nhận run/version/evidence, source and reference snapshots, accepted keyset parity, mandatory checks, downstream impact và communication. Một action có thể `VERIFIED` cho source data nhưng consumer dashboard vẫn stale do cache; closure còn cần consumer revalidation.

## 21. Source validation phải bảo toàn phép đối soát completeness

### 21.1. False success khi chỉ đo invalid rows accepted

Trước fix:

~~~text
submitted distinct operations=1000
accepted into ingestion=1000
invalid PAID amount cases=20
~~~

Sau fix:

~~~text
submitted distinct operations=1000
accepted into ingestion=980
invalid PAID amount cases in accepted=0
rejected at producer=20
~~~

Nếu chỉ theo dõi “invalid rows observed downstream” thì về 0 và trông tốt, nhưng 20 business operations chưa được xử lý. Producer phải trả rejection reason/correction path, keep source expected registry, quarantine/retry theo policy. `0 invalid/980 accepted` **không** đồng nghĩa full readiness 1.000/1.000.

### 21.2. Terminal-state balance invariant

Nếu hợp đồng bảo đảm mỗi logical operation ở đúng một terminal status:

\[
\text{submitted IDs} =
\text{accepted IDs}+\text{rejected IDs}+
\text{quarantined IDs}+\text{pending IDs}
\]

với điều kiện các tập **loại trừ nhau** và cùng source snapshot/grain. Nếu mỗi ID có nhiều revisions, trước tiên xác định current terminal state theo source contract; không cộng physical retries.

~~~sql
-- PostgreSQL, fixture riêng minh họa state balance.
WITH current_status(logical_id,status) AS (
  VALUES ('X1','ACCEPTED'),
         ('X2','ACCEPTED'),
         ('X3','REJECTED'),
         ('X4','QUARANTINED'),
         ('X5','PENDING')
)
SELECT COUNT(DISTINCT logical_id) AS submitted_ids,
       COUNT(*) FILTER (
         WHERE status='ACCEPTED'
       ) AS accepted_ids,
       COUNT(*) FILTER (
         WHERE status='REJECTED'
       ) AS rejected_ids,
       COUNT(*) FILTER (
         WHERE status='QUARANTINED'
       ) AS quarantined_ids,
       COUNT(*) FILTER (
         WHERE status='PENDING'
       ) AS pending_ids
FROM current_status;
~~~

Kỳ vọng `5=2+1+1+1`. Production cần unique/current state per business key, status enum validity, source manifest finality và idempotent replay. Nếu bảng có duplicate IDs, `COUNT(*) FILTER` có thể double-count terminal statuses; SQL này **minh họa invariant**, không tự enforce nó.

### 21.3. Một fix phải kiểm cả hiệu năng và side effects

Source validation gọi remote invoice API per event có thể giảm accuracy defects nhưng làm nguồn trễ SLA, đồng thời gây outages/timeout. Nếu reference chưa final, producer có thể ghi `PENDING_REFERENCE` thay vì chặn vô thời hạn; serving gate kiểm khi đủ evidence. Đo thêm source-to-usable timeliness, accepted/rejected completeness, external side effects, schema/backward compatibility và privacy. Đừng đổi lỗi accuracy thành một lỗi completeness/timeliness lớn hơn.

### 21.4. Không xóa historical on-time

Khi 20 rejected operations được sửa và replay ngày hôm sau, current completeness có thể PASS theo S2, nhưng original deadline/consumer impact phải còn. Không dùng `updated_at` từ correction thay `event_at` rồi báo “tất cả events đến đúng hạn”.

## 22. Phản hồi trở lại cho người sử dụng là một bước kỹ thuật

### 22.1. Một update có ích chứa gì?

~~~text
feedback and incident reference
status: confirmed / not a DQ defect / investigating / verified
observed cause and consumer-visible explanation
affected asset, business scope and report version
what source/reference/policy version was verified
whether earlier reports/decisions may be impacted
corrected data snapshot and available as-of time
whether historical figures were restated
remaining limitations, pending dependencies
safe self-service verification link within user rights
contact/channel to dispute or reopen
~~~

Nếu financial report trước đó sai, người dùng downstream cần **restatement notice** và cách xác định affected snapshots; chỉ reply người mở ticket là chưa đủ. Nhưng không tiết lộ invoices/PII cho recipients không được phép. Communication phải dùng impacted consumer inventory và role/purpose access controls.

### 22.2. Thông báo “chưa biết nguyên nhân” vẫn hữu ích

Ví dụ F-001:

> Đã xác nhận O108 nằm trong expected source snapshot S1 nhưng không có raw receipt trong scope được kiểm. Chúng tôi chưa đủ evidence xác định producer không gửi hay connector làm mất sự kiện. Kỳ báo cáo bị HOLD do missing expected key. Đội nguồn đang đối chiếu outbox và ingestion offsets. Kết quả xác minh, corrected snapshot và quyền sử dụng lại báo cáo sẽ được ghi vào incident.

Thông báo điều đã biết/chưa biết, tác động và next action, **không** bịa root cause hoặc hứa hoàn tất vào một ngày chưa có căn cứ.

### 22.3. Đưa phương pháp consumer tự kiểm

~~~text
data product/report version = sales_daily_v5
verified source snapshot = S2
verified reference snapshot = R1
business period = 2026-12-08
expected result = corrected O102 amount matches invoice
historical affected snapshot = S1
revalidation = approved business report comparison
~~~

Không gửi full raw SQL/PII qua email hoặc ticket public. Có thể dùng một status page theo role cho rule outcomes, snapshot freshness, incident references và definitions.

### 22.4. Consumer acknowledgment khác proof dữ liệu đúng

Người báo thấy dashboard “ổn rồi” không làm source mandatory check tự chạy hoặc O106 conflict tự biến mất. Ngược lại, SQL DQ PASS nhưng user vẫn thấy cache/filter sai thì phải reopen consumer validation. `verified source readiness`, `consumer-observed recovery` và `communication acknowledgment` là **ba states riêng**.

### 22.5. Không yêu cầu người báo vi phạm quyền riêng tư

Một analyst có thể chỉ có quyền đọc aggregate và không truy cập invoices raw. Data steward/source owner phải lấy evidence qua trusted channels, cung cấp restricted pointer và cập nhật triage. Không buộc reporter dán account/email/customer PII lên kênh public để “chứng minh lỗi”.

## 23. Giám sát tái diễn sau cải tiến

### 23.1. Theo dõi nguyên nhân, không chỉ số ticket

| Root cause | Leading indicator | Lagging outcome |
| --- | --- | --- |
| O102 amount mapping sai | Producer invoice reconciliation fail. | Confirmed amount mismatch escaped to serving. |
| O108 missing event | Source outbox/offset gap và manifest anti-join. | Consumer missing orders sau deadline. |
| O106 revision collision | Same ID/revision với 2 fingerprints. | Conflict quarantine/double-effect investigation. |
| O103 required NULL | Producer validation/reject counts and coverage. | Missing required PAID amount IDs. |
| O107 late event | Queue age, oldest pending source offset, stage lag. | Verified usable deadline breach. |
| O101 duplicate display | Curated join fanout/business-grain test. | Consumer duplicate display complaints. |

**Nguyên tắc:** đo producer boundary, ingestion, transformed/served data, và escaped defects cùng lúc. Zero complaints trong khi source guardrail chưa chạy = **UNKNOWN**, không là quality PASS.

### 23.2. Định nghĩa recurrence theo causal signature và effective window

Hai tickets “sai doanh thu” có thể do currency rounding và missing source manifest, không phải một recurrence. `same causal signature` phải có owner taxonomy và evidence. Để gọi post-fix recurrence, cần source defect phát sinh **sau fix verified/effective time** trong population được rollout; reporter gửi complaint sau ngày fix về **lỗi lịch sử** không tự là new source defect.

~~~sql
-- PostgreSQL: fixture recurrence độc lập.
WITH incidents(
  incident_id,root_cause_code,opened_at,case_state
) AS (
  VALUES
    ('I1','PRODUCER_AMOUNT_MAPPING',
     TIMESTAMPTZ '2026-11-01 10:00+07','VERIFIED'),
    ('I2','PRODUCER_AMOUNT_MAPPING',
     TIMESTAMPTZ '2026-12-01 09:00+07','CONFIRMED'),
    ('I3','CURATED_JOIN_FANOUT',
     TIMESTAMPTZ '2026-12-02 09:00+07','CONFIRMED'),
    ('I4','SOURCE_OUTBOX_GAP',
     TIMESTAMPTZ '2026-12-03 09:00+07','CONFIRMED')
)
SELECT root_cause_code,COUNT(*) AS incident_count,
       MIN(opened_at) AS first_seen,
       MAX(opened_at) AS last_seen
FROM incidents
GROUP BY root_cause_code
ORDER BY incident_count DESC,root_cause_code;
~~~

`PRODUCER_AMOUNT_MAPPING` xuất hiện 2 incidents, nhưng chưa đủ chứng minh “fix thất bại”: có thể I1 chưa được sửa trước I2. Cần `fix_verified_at`, affected cohorts, source snapshots và rule version để phân loại post-fix recurrence.

### 23.3. Java 17+: phân biệt thời gian defect và thời gian phản ánh

~~~java
import java.time.Instant;
import java.util.Objects;

public record RecurrenceEvidence(
    String causalSignature,
    Instant fixVerifiedAt,
    Instant newDefectOccurredAt,
    boolean sameSourceScope,
    boolean sourceDefectConfirmed) {

    public RecurrenceEvidence {
        Objects.requireNonNull(causalSignature);
        Objects.requireNonNull(fixVerifiedAt);
        Objects.requireNonNull(newDefectOccurredAt);
    }

    public boolean isConfirmedPostFixRecurrence() {
        return sourceDefectConfirmed
            && sameSourceScope
            && newDefectOccurredAt.isAfter(fixVerifiedAt);
    }
}
~~~

Đây chỉ là một predicate nhỏ; causal signature phải do owner xác nhận, và sự kiện có thể thuộc legacy producer cohort chưa nhận fix dù thời gian phát sinh sau deployment global. Đừng dùng `feedback_intake_at` làm `newDefectOccurredAt`, bởi người dùng có thể báo rất muộn một lỗi cũ.

### 23.4. Alert storms và dedupe có kiểm soát

Một source gap có thể sinh 20.000 record-level alerts và hàng trăm tickets. Gộp theo canonical incident/RCA, nhưng vẫn ghi **distinct affected keys/reporters, severity, business scopes**. Giảm duplicate notifications sau acknowledgment; không mute một new critical dimension chỉ vì cùng asset.

### 23.5. Cần proactive verification khi kênh báo yếu

Khi user coverage thấp hoặc reporting tool bị outage, zero tickets không thể được dùng đo escape rate. Schedule independent source-to-reference reconciliation, golden synthetic cases, data profiling, drift detection và owner walkthroughs. Chất lượng phải có **automatic baseline + consumer intelligence**, không dựa vào phản ánh như sensor duy nhất.

## 24. Kiểm chứng hiệu quả cải tiến và quản trị thay đổi

### 24.1. Một thí nghiệm tốt phải có điều kiện đối sánh

Giả sử source control triển khai vào tuần 2. Nếu lỗi giảm từ 1,2% xuống 0,3%, cần loại trừ:

- Rule version hoặc điều kiện eligibility đã đổi.
- Dataset after chỉ còn high-quality tenants, trước có mix khác.
- Reference snapshots thay đổi, thiếu source finality.
- Data volume/seasonality và business behavior biến động.
- Data quality checker thiếu run, timeout hoặc giảm sampling.
- Consumer channels bị khóa hoặc ít người sử dụng hơn.
- Fix bị rollout một phần, còn old-version cohorts phát lỗi.
- Rejected data bị drop thay vì quarantine và repair.

Một thiết kế có thể dùng **matched tenant cohorts**, so stable 28-day windows cùng weekday, giữ versioned rule và source snapshots; nếu có control cohort không nhận change, có thể đo difference-in-differences sau khi kiểm assumptions. Với critical data defects, không cố tình để một nhóm tiếp tục bị ảnh hưởng chỉ để A/B test; dùng **shadow/dry-run** hoặc historical replay an toàn.

### 24.2. Difference-in-differences chỉ là phương pháp, không bảo đảm causal truth

Ví dụ synthetic:

| Cohort | Before defect rate | After defect rate | Change |
| --- | ---: | ---: | ---: |
| Treated (v13) | 1,2% | 0,3% | −0,9 pp |
| Control (v12) | 1,0% | 0,8% | −0,2 pp |

DiD estimate là `−0,9 − (−0,2) = −0,7 điểm phần trăm`. Nhưng kết luận causality phụ thuộc **parallel trends**, stable measurement, no spillovers, matching source mix và policy. Nếu v13 đồng thời thay dữ liệu bị reject/required population, chỉ số “defect among accepted” không so được; phải kiểm full source accounting.

### 24.3. Confidence và sample size

Trên một source có chỉ 2 cases trước, 0 sau, “giảm100%” rất dễ nhiễu. Báo raw counts, eligible denominators, uncertainty/context và observation window. Không dùng confidence intervals để biện minh bỏ critical confirmed financial defect; chúng chỉ hỗ trợ quyết định improvement hiệu quả trên population.

### 24.4. Change log là một phần dữ liệu

Một change cần có:

~~~text
change_id, parent_incident_id, root_cause_id
source component/version before and after
schema/rule/contract versions and effective date
deployment cohort + rollout window
source/reference snapshot and test evidence
owner approvals, privacy/security review
pre-change baseline metrics and post-change metrics
affected historical scope and correction IDs
rollback instructions and last-known-good
communication and recurrence-monitor references
~~~

Nếu một rule đổi `PAID` từ nonnegative sang strictly positive, baseline cũ có thể xem amount0 PASS, mới FAIL; **không** diễn giải chênh lệch defect rate là producer chất lượng đột ngột giảm mà chưa đối chiếu version.

### 24.5. Khi nào source improvement được coi hoàn thành?

**Bốn bằng chứng độc lập**:

1. **Fix mechanism:** source/component change đúng causal root cause, đã review và deployed vào cohort cần bảo vệ.
2. **Data repair:** affected historical/current keys có corrected values hoặc documented quarantine/exception, theo authoritative reference.
3. **Quality verification:** mandatory DQ rules executed đủ, exact expected keysets, no critical conflict, timing và privacy controls rõ.
4. **Consumer outcome:** report/use case restored, affected users informed, recurrence monitor active và rollback path sẵn.

Một bước có thể PENDING trong khi bước khác đã thành công. Ghi trạng thái riêng, đừng gom thành “done”.

## 25. Mẫu runbook vận hành khi nhận phản hồi bất thường

### 25.1. Mười bước có thể thi hành theo vai trò

1. **Log:** nhận phản hồi, xác thực permission/scope và tạo feedback/observation IDs.
2. **Acknowledge:** trả lời đã nhận với safe incident ref và mức ảnh hưởng sơ bộ.
3. **Classify:** tách observation/expected behavior, source/reference snapshot và rule dimension.
4. **Contain:** nếu có critical potential harm, áp policy HOLD/last-known-good/banners khi cần.
5. **Reproduce:** kiểm report filters/version, dashboard cache và source expected keys bằng SQL scoped.
6. **Locate:** truy boundary đầu tiên có mismatch trên lineage đã versioned.
7. **Confirm:** domain owner xác nhận truth và causal evidence; ghi UNKNOWN nếu chưa đủ.
8. **Correct/prevent:** source/consumer action theo RCA, change approval, regression tests.
9. **Verify/communicate:** re-evaluate affected scopes, exact keyset/mandatory DQ, original SLA; thông báo kết quả tới affected users.
10. **Learn:** đo baseline/post-fix, recurrence, reopen và cải thiện source contract/monitoring.

**Nếu bất kỳ mandatory SQL/Java checker bị lỗi hoặc chưa chạy, không được tự coi PASS.** Nếu user feedback mâu thuẫn policy approved, giải thích định nghĩa, điều kiện cập nhật và option thay đổi contract; không sửa số nguồn để “khớp kỳ vọng” một cách tuỳ tiện.

### 25.2. Ticket reopen conditions

Reopen nếu cùng causal signature xuất hiện sau rollout, affected business keys chưa được sửa, source/consumer snapshots lệch, regression làm mất rows, consumer lại thấy wrong output hoặc mandatory rule verification bị invalidated. Nếu hoàn cảnh chỉ là feedback mới khác root cause, có thể tạo linked incident mới thay vì sửa lịch sử của incident cũ.

### 25.3. Tách reporting SLA khỏi business readiness SLA

| SLI/SLO | Bắt đầu | Kết thúc |
| --- | --- | --- |
| First-response | Feedback received | Ack hữu ích gửi reporter. |
| Triage | Feedback received | Category/scope/owner đã xác định. |
| Containment | Confirmed/credible detection | Consumer risk mitigated. |
| Source fix | RCA confirmed | Approved source mechanism deployed. |
| Verified resolution | Feedback received | Data backfill + mandatory DQ + owner verified. |
| Business readiness | Original source business deadline base | Verified usable snapshot available. |

Một team trả lời ticket trong 10 phút nhưng dữ liệu chỉ usable sau 6 giờ có tốt **first-response SLA** nhưng xấu **data timeliness**. Hai metrics phải được report độc lập.

### 25.4. Incident severity và “missing source” trên sản phẩm critical

Khi một required source scope chưa có manifest, observed0 có thể là “chưa nhận dữ liệu”, “nguồn xác nhận expected0” hoặc “checker chưa chạy”; ba trạng thái khác nhau. Nếu legal/financial cutoff gần tới, escalated owner không được coi `PENDING` thành PASS. Tạo explicit action kế tiếp, source evidence request và communications phù hợp.

### 25.5. Lưu lại điều đã học vào source contract

Sau F-002, không chỉ thêm `amount>=0`; đó đã là rule cũ và không phát hiện 900 vs 990. Bài học là thêm **invoice reconciliation với cùng currency/effective reference** tại boundary có đầy đủ evidence. Sau F-003, ghi rõ **raw receipt vs logical order grain** trong contract/report docs để consumer không lấy physical rows làm doanh thu.

## 26. Sáu mươi kiểm thử biên của vòng phản hồi cải tiến

Mỗi test nên có `test_case_id`, fixture/scope, expected incident/feedback states, actual result, nguồn chứng cứ, expected mandatory rule count và `executed=true/false`. **Không phải mọi test đều có thể chạy bằng một SQL SELECT**: cần phối hợp API/Java unit tests, SQL integration tests, canary/contract tests, authorization tests và kiểm acceptance bởi người sử dụng. Toàn bộ dữ liệu trong lab là synthetic.

### 26.1. Nhóm A — Intake, phạm vi và chứng cứ (T01–T15)

| Test | Trường hợp | Kỳ vọng |
| --- | --- | --- |
| **T01** | User báo O102 amount sai và kèm invoice R1 độc lập. | Intake hợp lệ; verify reference/snapshot trước CONFIRMED. |
| **T02** | User chỉ viết “data wrong”, không asset/date. | NEEDS_EVIDENCE, không bịa source. |
| **T03** | Reporter chỉ xem aggregate, không xem raw ID. | Vẫn tiếp nhận; steward lấy evidence qua restricted channel. |
| **T04** | Screenshot có PII trong feedback public. | Privacy block/quarantine, secure evidence transfer. |
| **T05** | Authenticated user tenant B nhập scope tenant A. | Deny unauthorized lookup, không leak existence. |
| **T06** | Reporter gửi cùng idempotency key/payload hai lần. | Một canonical submission; preserve retry audit. |
| **T07** | Cùng idempotency key nhưng payload khác. | Conflict/review, không overwrite first message. |
| **T08** | Một feedback chứa missing O108 và wrong O102. | Hai observations, linked one submission. |
| **T09** | 70 reporters báo một incident. | Dedupe incident nhưng giữ 70 reporters/impact references theo privacy. |
| **T10** | Hai tickets giống text nhưng source root causes khác. | Không merge mù quáng theo text similarity. |
| **T11** | Không có feedback từ một vùng ít users. | UNKNOWN user-report coverage; proactive sampling. |
| **T12** | Reported observed_at thiếu timezone. | Yêu cầu offset/zone policy trước tính SLA. |
| **T13** | User phản ánh về snapshot S0 nhưng owner chỉ có S2. | PENDING_SOURCE_VERSION; không đối chiếu khác as-of. |
| **T14** | Source event key chứa PII không được phép đưa vào shared logs. | Opaque reference, redaction/access controls. |
| **T15** | Reporter yêu cầu đổi metric từ PAID sang ORDERED. | Definition request, không mặc nhiên DQ source FAIL. |

### 26.2. Nhóm B — Reproduction, lineage và nguyên nhân (T16–T30)

| Test | Trường hợp | Kỳ vọng |
| --- | --- | --- |
| **T16** | Manifest A/S1 expected8, raw observed7. | Missing O108, completeness FAIL khi final. |
| **T17** | Source B PENDING, 0 observed. | PENDING/UNKNOWN, không PASS. |
| **T18** | Source C required nhưng không manifest/raw. | MISSING_MANIFEST/MISSING_RESULT, không biến mất. |
| **T19** | Manifest COMPLETE expected0, actual0. | Verified empty scope, rate 0/0 N/A. |
| **T20** | O101 hai identical receipts. | Exact retry, không xác nhận double charge. |
| **T21** | O106 cùng revision khác fingerprint. | Conflict/quarantine; không last-writer-wins. |
| **T22** | O105 r1=700, r2=750 với approved revision ordering. | Current candidate750; preserve r1 history. |
| **T23** | O102 amount900 vs authoritative990. | Accuracy FAIL dù nonnegative validity PASS. |
| **T24** | O103 PAID amount NULL. | Required completeness FAIL; không COALESCE thành 0. |
| **T25** | O104 PAID amount -20. | Validity FAIL theo domain policy. |
| **T26** | O107 ingested ngày sau, deadline08:00. | Late by5400 seconds (ingest), historical SLA FAIL. |
| **T27** | Dashboard join raw O101 receipts. | Consumer grain issue, không bắt producer xóa retries. |
| **T28** | Source r1 corrected after consumer saw old report. | Snapshot/as-of distinction; không giả data corruption. |
| **T29** | Reference invoice R2 đổi nhưng source S1 pin. | Explicit reference-as-of review; no random mismatch. |
| **T30** | Deploy v13 cùng ngày có lỗi nhưng synthetic reproduction không xác nhận. | RCA SUSPECTED, không CONFIRMED chỉ vì correlation. |

### 26.3. Nhóm C — Corrective actions, replay và source controls (T31–T45)

| Test | Trường hợp | Kỳ vọng |
| --- | --- | --- |
| **T31** | Producer validation reject 20/1000, downstream invalid0. | Expected source balance và completeness vẫn kiểm, không fake PASS. |
| **T32** | Producer silently drop invalid source events. | Missing source keys reported; prevention FAIL. |
| **T33** | Mapping fixed v13 nhưng historical O102/S1 vẫn900. | Backfill/correction required; S1 history remains FAIL. |
| **T34** | Correction O102/S2 amount990. | Current accuracy PASS vs R1 nếu same as-of; S1 historical FAIL. |
| **T35** | Retry correction cùng ID/revision/fingerprint. | Idempotent, không duplicate business effect. |
| **T36** | Retry same business revision nhưng different payload. | Conflict; no overwrite/DO NOTHING hiding mismatch. |
| **T37** | Producer v12/v13 cùng phát một ID/r1 với payload khác. | Revision fencing/rollout contract breach flagged. |
| **T38** | Late correction về source period đã chốt 72h trước. | Historical re-evaluation/exception, preserve original deadline. |
| **T39** | Một source fix giảm bad rows nhưng tăng source-to-usable lag. | Performance/timeliness regression visible; not all-green. |
| **T40** | Backfill sửa current data nhưng dashboard cache S1. | Consumer recovery verification still pending. |
| **T41** | Source fix chạy canary tenant A; tenant B chưa nhận. | Canary PASS không chứng minh global deployment. |
| **T42** | Corrective action planned but not deployed. | PENDING_DEPLOYMENT, không RESOLVED_VERIFIED. |
| **T43** | Action deployed nhưng mandatory rule chưa chạy. | PENDING_VERIFICATION/HOLD. |
| **T44** | Action verified nhưng consumer đang nhìn stale report. | Consumer revalidation/reopen, không close end-to-end. |
| **T45** | Rollback source change nhưng external side effect đã xảy ra. | Compensating/reconciliation plan, no automatic undo. |

### 26.4. Nhóm D — Metrics, governance và resilience (T46–T60)

| Test | Trường hợp | Kỳ vọng |
| --- | --- | --- |
| **T46** | 20→100 tickets sau chiến dịch tăng reporting adoption. | Không kết luận DQ xấu đi chỉ từ tickets. |
| **T47** | Ticket count về 0 nhưng reporting channel offline. | Reporting coverage UNKNOWN; independent DQ checks. |
| **T48** | Raw physical10, expected logical8. | Không tính completeness 125%. |
| **T49** | Raw IDs7, expected8, nonconflicted candidates6. | Raw87,5%; candidate75%; usable riêng. |
| **T50** | Một order vi phạm 3 rules. | Defect entities distinct không cộng ba lần. |
| **T51** | Mandatory6, COMPLETE3, PENDING1, missing2. | Verified coverage50%, hold release. |
| **T52** | SQL checker timeout khi đo accuracy. | CHECK_ERROR/UNKNOWN, không zero invalid. |
| **T53** | Java Long nullable metric không có value. | UNKNOWN khác 0; no default success. |
| **T54** | Root cause category recurrence sau fix but old event occurred before fix. | Historical report, không post-fix recurrence. |
| **T55** | Source defect rate giảm do loại low-quality tenants khỏi population. | Mix/coverage bias detected. |
| **T56** | Producer fix validated trên accepted IDs nhưng rejected IDs mất. | Source accounting invariant FAIL. |
| **T57** | High weighted score nhưng một critical O106 conflict. | Hard gate BLOCK, không average score bù. |
| **T58** | New rule version thay denominator trước/after. | Comparability FAIL nếu không rebaseline. |
| **T59** | Test runner executes zero mandatory cases and reports “0 defects”. | Missing executions FAIL, no empty PASS. |
| **T60** | Close incident trước consumer notice/owner verification. | Closure gate FAIL, maintain pending state. |

### 26.5. Năm mutation drills kết hợp

**Drill A — Consumer ticket nhưng source thực ra đúng**

~~~text
input: O101 raw has two identical retries
mutation: dashboard does SUM(amount) over receipts
expected: RCA consumer-grain issue
  no source "reject retry" fix
  corrected curated view + business operation check
~~~

**Drill B — Source error bị ẩn vì không còn observed rows**

~~~text
input: source manifest expected O108
mutation: producer silently drops O108 after validation
expected: exact expected-minus-actual finds O108
  source manifest and operational gates fail
~~~

**Drill C — Defect được sửa nhưng historical SLA bị viết lại**

~~~text
input: O102 wrong at original deadline, corrected in S2
mutation: report overwrites S1 PASS and on_time flag
expected: historical accuracy/timeliness preserved;
  current S2 evaluation separate
~~~

**Drill D — Missing mandatory checker**

~~~text
input: required rule instances=6
mutation: only 3 COMPLETE + 1 PENDING, two omitted
expected: completed coverage=50%, two MISSING_RESULT
  release not READY
~~~

**Drill E — Ticket KPI bị biến thành mục tiêu sai**

~~~text
input: 100 tickets, 15 confirmed source defects
mutation: close 80 tickets without verifying source actions
expected: tickets_closed rises but verified source fix not
  recurrence and consumer recovery indicators unchanged
~~~

Không chạy mutation hay chaos trên production. Tất cả tests phải xác nhận **đã thực thi**, không thể coi test skipped vì thiếu quyền/snapshot là PASS. Khi synthetic data không chứa PII thật, vẫn cần kiểm quyền và retention nếu test hệ thống feedback/incident ở môi trường chia sẻ.

## 27. Bài tập thực hành

### Bài tập A — Triage feedback có chứng cứ

Người dùng gửi:

~~~text
report1: "Order O102 shows 900, signed invoice says 990"
report2: "Revenue looks weird today"
report3: "O101 appears twice"
report4: "I need ORDERED, dashboard filters PAID"
~~~

**Yêu cầu:**

1. Những trường intake tối thiểu nào để xác minh report1?
2. Report2 nên có trạng thái gì khi thiếu scope/as-of?
3. Report3 có xác nhận double charge không? Vì sao?
4. Report4 là DQ source defect hay semantic requirement?
5. Report1 có thể xác nhận accuracy FAIL khi nào?
6. Reporter không được share invoice ở public ticket: lấy evidence thế nào?
7. Report1 gửi năm lần do HTTP retry: dedupe theo identity nào?
8. Phân biệt feedback status, confirmation, root-cause layer và source corrective action.

### Bài tập B — SQL expected population và nguồn im lặng

~~~text
A expected order IDs = O101..O108 = 8
A observed raw distinct IDs = O101..O107 = 7
A physical receipts = 10
A current nonconflicted candidates = 6
B required manifest PENDING, raw 0
C required manifest absent, raw 0
~~~

**Yêu cầu:**

1. Tính raw keyset coverage A và current candidate coverage A.
2. Vì sao 10/8 không phải completeness percentage?
3. Viết SQL source-minus-actual và actual-minus-source bằng full business key.
4. A còn thiếu key nào?
5. B/C có thể báo complete0 rows không?
6. Nếu A expected0 và manifest COMPLETE thực sự, rate 0/0 nên là gì?
7. Vì sao GROUP BY raw receipts bỏ B/C?
8. Nếu source manifest S1 chưa final, O108 nên có measurement state nào?

### Bài tập C — RCA và chọn đúng nơi sửa

~~~text
O101 identical physical receipts=2, display rows=2
O102 producer raw=900, invoice R1=990
O105 revisions r1=700, r2=750, reference R1=750
O106 same revision r1 payloads 350 and 351
O107 ingested 09:30, original deadline next day 08:00
~~~

**Yêu cầu:**

1. O101 có nhất thiết là lỗi producer không?
2. O102 cần chứng cứ nào để kết luận defect phát sinh ở producer?
3. O105 có phải duplicate business order không?
4. O106 cần quarantine hay chọn last writer?
5. O107 trễ deadline bao nhiêu giây?
6. Nêu hai preventive controls và một detective control cho O102.
7. Phân biệt RCA suspected vs confirmed nếu deploy v13 cùng ngày.
8. Nếu dashboard đọc cache S0 thay serving S1, boundary nào cần sửa?

### Bài tập D — Source fix không gây mất dữ liệu

~~~text
before: submitted=1000, accepted=1000, invalid=20
after:  submitted=1000, accepted=980,
        rejected=20, invalid among accepted=0
~~~

**Yêu cầu:**

1. Vì sao “DQ defect rate đã về0” là chưa đủ?
2. Viết terminal-state balance invariant.
3. 20 rejected operations không được upstream biết: hậu quả gì?
4. Source fix cần làm gì với rejected/quarantined events?
5. Phân biệt guardrail detection success với business completeness.
6. Backfill 20 operations ngày hôm sau có đổi historical on-time không?
7. Rủi ro khi producer sửa bằng `COALESCE(NULL,0)`?
8. Đề xuất bốn hard gates cho release.

### Bài tập E — Java feedback routing và quality gate

~~~text
feedback F-002:
  expected behavior present, invoice pointer restricted
source manifest A final, source candidate S2
6 mandatory rule instances
3 COMPLETE results, 1 PENDING, 2 MISSING_RESULT
1 of 3 COMPLETE outcomes = FAIL
~~~

**Yêu cầu:**

1. `FeedbackRouting.triage` làm gì khi evidence insufficient?
2. Khi evidence sufficient, có được auto sửa source không?
3. `DqEvaluationSummary` dùng `Long` nullable vì sao?
4. `VerifiedResolutionGate` quyết định thế nào với một confirmed FAIL?
5. Không có FAIL nhưng còn PENDING/MISSING_RESULT, trạng thái nào?
6. Vì sao `allMatch` trên empty list nguy hiểm?
7. Nêu ít nhất sáu fields của versioned evaluation ledger.
8. Làm sao ngăn cross-tenant feedback lookup?

### Bài tập F — Metrics trước/sau và recurrence

~~~text
Before 28 days: 100000 eligible IDs, 1200 defective
After 28 days:  120000 eligible IDs, 360 defective
Control cohort before 1.0%, after 0.8%
Treated cohort before 1.2%, after 0.3%
Tickets before=20, after=100
Reporting adoption rose after new feedback button
~~~

**Yêu cầu:**

1. Tính raw source defect rates trước/sau.
2. Tính giảm tuyệt đối theo điểm phần trăm và giảm tương đối.
3. Difference-in-differences estimate là bao nhiêu?
4. Vì sao 5x tickets chưa chứng minh source xấu đi?
5. Nêu ít nhất bốn confounders cần kiểm.
6. Reported-at sau fix nhưng event-at trước fix có gọi recurrence?
7. Nếu after sample bỏ các rejected source operations, metric có vấn đề gì?
8. Đề xuất ba leading indicators và ba lagging outcomes.

### Bài tập G — Vận hành cải tiến DATA_QUALITY

~~~text
100 required tenant/source/day scopes
96 authoritative source manifests final
2000 expected mandatory DQ evaluations
1920 COMPLETE, 50 CHECK_ERROR, 30 MISSING_RESULT
400 feedback submissions, 250 deduplicated incidents
40 confirmed source defects
20 confirmed consumer/definition issues
15 source actions deployed, 9 verified
user reporting coverage estimated 60%
~~~

**Yêu cầu:**

1. Tính source manifest coverage và mandatory check coverage.
2. Tính action verification coverage theo deployed actions.
3. Có thể nói 400 tickets = 400 source defects không?
4. 40 confirmed source defects có cho source defect rate không? Thiếu gì?
5. Có được đánh giá overall data product READY không?
6. Đề xuất cơ chế ưu tiên và owner accountability cho incident critical.
7. Lập tối thiểu 5 metrics cho feedback-to-source improvement dashboard.
8. Viết runbook cho source missing/accuracy mismatch có source fix và backfill.
9. Đề xuất cách giảm reporting bias trong 60% reporting coverage.
10. Viết executive summary trung thực, không giả mọi action deployed đã verified.

## 28. Lời giải và reasoning thực hành

### Đáp án A — Triage feedback

1. Với report1 cần asset/report version, business period/timezone, scoped tenant/source, order ID hoặc restricted handle, observed900, expected990, invoice R1/effective as-of, observed-at, impact, reporter role và evidence ref. Không yêu cầu reporter truy cập SQL raw nếu họ không có quyền.
2. Report2 chưa biết source/date/filter/snapshot nên `NEEDS_EVIDENCE`; nếu đang nghi critical anomaly có thể `TRIAGED/INVESTIGATING` với missing evidence flagged, không tự kết luận source defect.
3. Không. Hai O101 identical raw receipts là exact retry candidate; phải xem logical current-order grain, dashboard join và **independent payment operation ledger** để xác minh double charge.
4. `ORDERED` vs `PAID` thường là semantic definition/product feature request, không mặc nhiên producer data error. Nếu contract đã cam kết ORDERED mà report thực hiện PAID, đó có thể là consumer contract violation, cần owner review.
5. Sau khi invoice snapshot R1 được owner xác nhận authoritative cùng business key/currency/as-of, nguồn/candidate snapshot S1 chứa amount900, transform không làm thay đổi, ta có confirmed **ACCURACY_FAIL**. Root cause tại producer vẫn cần evidence boundary.
6. Lưu restricted evidence pointer hoặc dùng role-authorized steward để lấy invoice, redact screenshots, tuân thủ retention; không dán invoice/PII vào chat public.
7. Dedupe API retry bằng idempotency key scoped theo tenant/caller và payload hash/version, giữ response canonical feedback ID. Không merge các submissions độc lập chỉ vì văn bản giống nhau.
8. `feedback_status` chỉ workflow (TRIAGED). `confirmation` là truth assessment (CONFIRMED/UNKNOWN/NOT_DQ). `root_cause_layer` chỉ boundary phát sinh (SOURCE/CONSUMER...). `corrective action` là change có owner/deploy/verify, có thể chưa được triển khai.

### Đáp án B — Source keyset và expected-scope

1. Raw A coverage `7/8=87,5%`; current nonconflicted candidates `6/8=75%`. 75% chưa là usable coverage vì O102/O103/O104 còn defects.
2. 10 đếm physical receipts, 8 đếm expected logical orders; khác grains. Exact retries/corrections làm physical rows lớn hơn business IDs.
3. SQL minh họa:

   ~~~sql
   WITH expected AS (
     SELECT tenant_id,source_system,business_date,order_id
     FROM dq_expected_order
     WHERE tenant_id='A'
       AND source_system='ORDERS'
       AND business_date=DATE '2026-12-08'
   ),
   actual AS (
     SELECT DISTINCT tenant_id,source_system,business_date,order_id
     FROM dq_order_receipt
     WHERE tenant_id='A'
       AND source_system='ORDERS'
       AND business_date=DATE '2026-12-08'
       AND order_id IS NOT NULL
   ),
   missing AS (
     SELECT * FROM expected EXCEPT SELECT * FROM actual
   ),
   extra AS (
     SELECT * FROM actual EXCEPT SELECT * FROM expected
   )
   SELECT 'MISSING' AS finding,order_id FROM missing
   UNION ALL
   SELECT 'EXTRA',order_id FROM extra;
   ~~~

   Trong production phải pin source/reference snapshots, kiểm null source business keys riêng và verify membership/multiplicity ngoài set semantics.
4. `MISSING O108` khi S1 manifest COMPLETE và expected source registry đã được xác thực.
5. Không. B `PENDING`, C `MISSING_MANIFEST`, observed0 không chứng minh expected0.
6. Khi authoritative manifest COMPLETE expected0, tỷ lệ `0/0` undefined/`N/A`; một explicit verified empty scope có thể PASS presence theo approved policy, nhưng tỷ lệ không tự là 100%.
7. Query `FROM raw GROUP BY source` chỉ sinh groups có observed rows; B/C hoàn toàn vắng sẽ không xuất hiện. Phải bắt đầu từ `required_scope LEFT JOIN manifest/observed`.
8. Khi source S1 chưa final, O108 `PENDING/UNKNOWN` hoặc `PENDING_SOURCE_FINALITY`; không confirmed missing cho tới watermark/manifest authority.

### Đáp án C — RCA và boundary

1. Không. Raw O101 có exact retry giống nhau; consumer model có thể đang dùng physical receipts, nhưng producer retries là hợp lệ theo delivery contract.
2. So serving→transform→raw→producer event→invoice authoritative, cùng full business key, reference R1, currency, policy effective date và source snapshot. Để confirmed producer RCA cần reproduce mapping bug hoặc signed producer payload/confirmed code path.
3. Không khi source contract cho phép revision monotonic và r2 thay r1. Lưu revisions và current-as-of; không xem như hai business orders.
4. O106 cùng r1 hai fingerprints khác nhau → `CONFLICT/QUARANTINE`, source owner quyết định authorized correction; không “last receipt wins”.
5. O107 ingest 09:30, deadline 08:00 hôm sau theo +07 → trễ `90 phút=5.400 giây`; đó là **ingest-after-deadline**, còn verified usable time có thể trễ hơn.
6. Preventive: correct source amount component mapping và atomic source invoice reconciliation/input contract test; detective: independent invoice accuracy join theo order/currency/as-of ở pre-serving gate, có alert.
7. Deploy trùng ngày là suspected correlation. Confirmed cần reproduction, code/config evidence, change version, unchanged inputs và independent authoritative reference. Không đổ lỗi một deploy nếu chưa chứng minh causal boundary.
8. Boundary consumer cache/report serving: kiểm cache invalidation và snapshot pointer, không sửa producer đúng chỉ để làm dashboard cập nhật.

### Đáp án D — Source validation và completeness

1. `0 invalid/980 accepted` đã bỏ 20 rejected khỏi denominator. Source contract phải giải thích 1.000 submitted keys và rejection remediation; không dùng absence of invalid accepted làm complete production.
2. Với exclusive terminal states cùng snapshot: `submitted=accepted+rejected+quarantined+pending`. Ví dụ `1000=980+20+0+0`; nhưng rejected vẫn chưa usable.
3. Upstream không nhận rejection → mất operations im lặng, reconciliation mismatch, ảnh hưởng khách hàng và business SLA. Cần durable reject reason/quarantine và response.
4. Ghi finding/identity/reason/snapshot, báo caller/source owner, có correction/retry path, dedupe/idempotency và replay approval. Không xóa raw evidence.
5. Guardrail success = invalid data không vượt boundary; business completeness = mọi expected operation được giải thích/usable theo contract. Hai metrics khác nhau và phải kiểm cùng.
6. Không. Replay làm current accepted/validity có thể PASS, nhưng original `on_time_at_deadline` vẫn FAIL nếu verified usable sau hạn.
7. `COALESCE(NULL,0)` làm required missing giống amount0 hợp lệ, che defect và có thể sai tiền, không có independent authority.
8. Ví dụ four hard gates: final expected source manifest/keyset parity, all mandatory rule results COMPLETE, no critical unapproved DQ finding/conflict, source/reference/policy snapshots matched và historical SLA tracked; privacy/authorization cũng phải được duyệt.

### Đáp án E — Java routing và closure gate

1. `EvidenceStatus.INSUFFICIENT` trả `NEEDS_EVIDENCE` với reason `REQUEST_SECURE_SOURCE_OR_REFERENCE_EVIDENCE`; không làm `CONFIRMED_DQ`.
2. Không. Evidence sufficient chỉ cho phép phân loại/điều tra. Source correction cần confirmed root cause, permissions, owner approval, change/rollback plan và downstream verification.
3. `Long` nullable giữ nghĩa `UNKNOWN` khi SQL checker không chạy/timeout hoặc expected reference chưa final. Primitive `long=0` không phân biệt unknown với zero.
4. Với một mandatory `RuleOutcome.FAIL`, gate `CONFIRMED_BLOCKER`; dù các rules khác PASS, weighted score không cho bù critical defect. Execution error/partial count vẫn phải ghi riêng.
5. Nếu không có confirmed FAIL nhưng có PENDING/MISSING_RESULT, trả `INSUFFICIENT_EVIDENCE` và HOLD; không `VERIFIED_READY`.
6. `Stream.allMatch` trên empty list trả true do vacuous truth. Phải kiểm `required rule registry` nonempty, đúng expected instances/versions/tenants và không duplicate before setting `allRequiredRuleResultsPresent`.
7. Ít nhất: tenant/source/business period, input snapshot ID, reference snapshot ID, policy/rule version, eligible count, invalid count, measurement state, outcome, check-run ID, checked-at/evidence ref. Đừng dùng result row count thay expected count.
8. Authenticate caller; authorize tenant+asset+purpose independent from DTO values; use opaque scoped reference, query filters, RLS/least privilege, audit, redaction và no existence-leak responses.

### Đáp án F — Before/after, DiD và recurrence

1. Before `1.200/100.000=1,2%`; after `360/120.000=0,3%`.
2. Chênh `−0,9 điểm phần trăm`, giảm tương đối `(1,2−0,3)/1,2=75%`.
3. Treated change `−0,9pp`; control change `−0,2pp`; DiD estimate `−0,7pp`. Chỉ là estimate có assumptions, không tự causal proof.
4. New feedback button/adoption có thể khiến người dùng báo nhiều hơn dù confirmed source defects giảm; ticket count phụ thuộc exposure/reporting behavior.
5. Confounders: rule versions/denominator, tenant/source mix, seasonality, promotions, reporting coverage, checker execution coverage, source/reference finality, producer rollout cohorts, rejected events.
6. Không mặc nhiên. Incident reported sau fix về một source event xảy ra trước fix là **late report of historical defect**; recurrence post-fix cần occurred-at/effective cohort và causal evidence.
7. Nếu after metrics chỉ tính accepted IDs, rejected invalid submissions bị loại khỏi numerator/denominator; source defect incidence giảm giả dù completeness bị hại. Phải đo source submitted/accepted/rejected/quarantined/pending balance.
8. Leading: source input validation failures by cause, outbox/source manifest gaps, same-revision conflict rate, queue age. Lagging: confirmed consumer-escaped defective IDs/eligible IDs, historical source-to-usable SLA breach, post-fix recurrence/reopen, affected-user recovery.

### Đáp án G — Governance và product-level decision

1. Source manifest coverage `96/100=96%`; mandatory rule completion `1.920/2.000=96%`. Còn 4 source scopes, 50 checker errors và 30 missing mandatory results.
2. Action verification among deployed `9/15=60%`; sáu deployed actions chưa verified. Không biết action-level overdue hoặc risk distribution nếu thiếu detail.
3. Không. 400 là submissions, 250 canonical incidents; có 40 confirmed source defect incidents và 20 consumer/definition issues. Một incident có thể ảnh hưởng nhiều business IDs và có nhiều submissions.
4. Chưa. Để tính source defect rate cần distinct eligible source business keys, distinct confirmed affected keys theo same scope/snapshot, detection/exposure coverage và rule version. Chỉ có incident count40 không cho percent.
5. Không. Required source coverage96%, mandatory checks96%, 50 `CHECK_ERROR`, 30 `MISSING_RESULT` và unverified fixes → **HOLD/UNKNOWN**, chưa đủ bằng chứng READY.
6. Severity/risk policy và incident commander; assign domain owner accountable, steward triage, source engineer RCA/fix, platform DQ verifier, privacy owner nếu sensitive; critical escalation và containment ngay, owner-approved completion/release.
7. Ví dụ source manifest coverage, mandatory rule completion, confirmed bad IDs per eligible source keys, time to confirmed RCA, verified source fix rate, consumer recovery, post-fix recurrence, source-to-usable lateness, evidence completeness, feedback reporting coverage.
8. Intake feedback→pin full business scope/S1/R1→reproduce exact missing/accuracy→trace producer/connector/transform→contain serving→confirm RCA→source fix with code/schema version→approved correction/replay affected keys→six-dimensional DQ and exact keyset verification→owner approval→consumer communication→recurrence tracking.
9. Mở thêm in-product anonymous/low-friction (có guardrails) reporting, proactive steward interviews, language/accessibility support, representative cross-tenant audits và automatic source/reference checks; đối chiếu với active usage/reporting adoption. Không suy zero tickets ở 40% unobserved users là zero defects.
10. Executive summary minh họa:

   > Đã tiếp nhận 400 phản ánh và chuẩn hóa thành 250 incidents; trong đó 40 incidents đã xác nhận vấn đề tại nguồn và 20 thuộc cách sử dụng/định nghĩa sản phẩm. Hiện mới có 96/100 required source manifests final (96%) và 1.920/2.000 mandatory quality evaluations hoàn tất (96%); 50 checks lỗi và 30 checks chưa có kết quả. Trong 15 actions đã deploy, 9 có chứng cứ verified (60%). Vì thiếu phép kiểm và source scope bắt buộc, dữ liệu chưa thể được tuyên READY; release tiếp tục HOLD theo policy. Công việc kế tiếp là hoàn thiện source/check coverage, phân loại ảnh hưởng business IDs, xác minh sáu actions còn lại, sửa root cause tại owner boundary, reprocess impacted snapshots và xác nhận khôi phục với người dùng, đồng thời tăng reporting coverage hiện ước tính 60%.

Phần đánh giá đúng nhất là sự cải thiện **đã được xác minh**, không phải tốc độ gộp/đóng tickets. Chỉ khi evidence đầy đủ và hậu quả ở source/consumer cùng được xử lý mới có thể đóng vòng phản hồi.

## 29. Checklist đóng vòng phản hồi và cải tiến tại nguồn

### 29.1. Tiếp nhận và phân loại

- [ ] Reporter có kênh gửi phản ánh dễ sử dụng, có quyền phù hợp và acknowledgment.
- [ ] Feedback có `feedback_id`, asset, observed/expected behavior, business scope/time và impact.
- [ ] Không yêu cầu reporter công bố PII/invoice raw; có restricted evidence references.
- [ ] Submission, observation, incident, RCA và action identities không bị trộn.
- [ ] Idempotent HTTP retries không tạo incident giả; payload conflicts được phát hiện.
- [ ] Dedupe bảo toàn distinct reporters/affected scope, không gộp incidents khác root cause.
- [ ] Intake thiếu evidence ở `NEEDS_EVIDENCE`, không bị đóng là “không lỗi” vô căn cứ.
- [ ] Feedback classification và DQ confirmation/primary dimension tách biệt.
- [ ] User expectation được so với metric/data contract version, không mặc nhiên là truth.
- [ ] Cases source wrong và consumer-definition issues được xử lý đúng boundary.

### 29.2. Data profiling, SQL và RCA

- [ ] Source registry/required scopes tồn tại độc lập với observed raw rows.
- [ ] Authoritative source manifest/finality, input/reference/policy snapshots được pin.
- [ ] Source/business identities và physical receipt/revision/fingerprint grains rõ.
- [ ] SQL xác định expected-minus-observed và observed-minus-expected cả hai chiều.
- [ ] Null business IDs không bị `COUNT DISTINCT` che.
- [ ] Conflicting same-revision payload bị HOLD, exact retries không tự là double operation.
- [ ] Accuracy dùng independent source of truth, cùng currency/effective date/snapshot.
- [ ] Validity, completeness, accuracy, consistency, uniqueness, timeliness có riêng rule/eligible denominator.
- [ ] Timezone/event/ingest/usable-ready/original deadline phân biệt.
- [ ] Source B PENDING/C missing manifest không biến mất khỏi reports.
- [ ] Root cause được tìm qua versioned lineage, first wrong boundary và causal test.
- [ ] Root cause còn `UNKNOWN/SUSPECTED` khi evidence chưa đủ; owner review documented.
- [ ] Domain owner xác định authoritative truth và correction semantics.
- [ ] Contributing cause ở monitoring/gating được xử lý, không chỉ sửa code chính.

### 29.3. Source corrective và preventive controls

- [ ] Containment có thông tin về impacted consumers, last-known-good/hold policy.
- [ ] Corrective action sửa đúng producer/ingestion/transform/consumer boundary theo RCA.
- [ ] Producer validation không silently drop required operations.
- [ ] Accepted/rejected/quarantined/pending source operations đối soát terminal state.
- [ ] Correction/revision semantics, unique operation identity và idempotent replay có contract.
- [ ] Source outbox/offset/manifest gap controls có regression cases.
- [ ] New schema/rule/policy versions có effective dates và compatibility/rollback.
- [ ] Source changes có owner/security approvals, code review, canary và golden tests.
- [ ] Historical affected keys có correction/reprocess/reconciliation plan.
- [ ] External side effects có ledger và compensating actions khi cần, không dùng DB rollback thay thế.
- [ ] Original deadline và historical DQ verdict vẫn được giữ sau backfill.
- [ ] Pre-serving DQ gate và future source preventive control cùng được deployed.

### 29.4. Verification, monitoring và communication

- [ ] Mandatory rule inventory so expected-vs-executed, không chỉ đếm results hiện có.
- [ ] `CHECK_ERROR/MISSING_RESULT/PENDING` không bị chuyển thành numeric zero/PASS.
- [ ] Critical findings có thể BLOCK dù weighted score cao.
- [ ] Exact keyset, rule outcomes, reference snapshots và privacy checks được xác minh.
- [ ] Consumer-visible report sau fix dùng đúng snapshot/version và được tái kiểm.
- [ ] Reporter/affected users được thông báo nguyên nhân, corrected data, limitations và reopen path.
- [ ] `RESOLVED_VERIFIED` yêu cầu evidence; `CLOSED` ticket không tự đủ.
- [ ] Recurrence monitors theo causal signature/source cohort, không chỉ ticket text.
- [ ] Reporting coverage, adoption và selection bias đi cùng defect metrics.
- [ ] Before/after so cùng denominator, rule version, source mix và observation window.
- [ ] Producer invalid emission giảm mà source completeness/timeliness không xấu đi.
- [ ] Audit/status transitions và protected evidence có retention/least-privilege.
- [ ] Canary, rollback/last-known-good, owner sign-off và historical re-evaluation rõ.

### 29.5. Một bảng minh chứng để duyệt issue

| Tiêu chí | Câu hỏi owner phải trả lời | Evidence |
| --- | --- | --- |
| **Truth** | Vấn đề có thật theo contract nào? | Rule/version/reference as-of. |
| **Scope** | Bao nhiêu expected business IDs, tenants, periods? | Source manifest và exact keyset. |
| **Cause** | Boundary nào đầu tiên sai, causal mechanism? | Lineage, reproducible test. |
| **Change** | Fix được triển khai tại component/version nào? | Change approval/deployment. |
| **Repair** | Historical data bị ảnh hưởng đã được xử lý thế nào? | Correction/replay and reconciliation. |
| **DQ verification** | Mandatory rules đủ và outcome ra sao? | Versioned evaluation ledger. |
| **Timeliness** | Original deadline có bị lỡ không? | Historical on-time record. |
| **Consumer** | User thấy phiên bản đúng và hiểu thay đổi không? | Scoped acknowledgment. |
| **Prevention** | Loại lỗi có còn bị phát sinh? | Source guardrail and recurrence monitor. |

Nếu một ô quan trọng chưa có evidence, để **PENDING/UNKNOWN** và nêu owner/next action; không điền `YES` vì issue trông đã “êm”.

## 30. Mini-project: đóng vòng feedback-to-source bằng DATA_QUALITY

### 30.1. Bối cảnh

Bạn là nhóm data platform, data steward và domain owner của hệ thống `daily_paid_orders`. Sáu phản hồi F-001...F-006 đã được nhận sau kỳ 08/12, trong khi source S1 expected8 logical orders nhưng observed7 IDs, 10 raw receipts, một source revision conflict và reference invoice R1. Bạn phải chứng minh **lỗi nào nằm tại nguồn**, thiết kế corrective/preventive action và chỉ công bố verified khi có đầy đủ DQ evidence.

Không truy cập production hay dùng PII thật. Các bảng fixture `dq_order_receipt`, `dq_expected_order`, `dq_invoice_ref`, `dq_feedback`, `dq_required_check`, `dq_incident` và `dq_source_action` đã được mô tả trong chính bài. Chúng là **PostgreSQL TEMP tables**, cần chạy trong một DB session lab có phạm vi phù hợp; một JDBC connection mới từ pool khác có thể không nhìn thấy TEMP tables đã tạo.

### 30.2. Các bước

1. **Khởi tạo contract:** định nghĩa business key grain, source revision semantics, PAID validity, invoice authoritative reference, business day timezone và original deadline.
2. **Nạp source fixture:** kiểm 10 raw receipts, 7 observed distinct order IDs, 8 distinct order revisions, expected8 order IDs và nguồn B/C absent/pending.
3. **Nạp feedback:** 6 submissions F-001...F-006, mỗi submission có observation/scope/evidence ref và người chịu trách nhiệm. Không biến tất cả thành confirmed defects.
4. **Xây case ledger:** thiết kế `feedback_id`/`incident_id`/`RCA_id`/`action_id`/`verification_run_id` và audit links.
5. **Chạy SQL profiling:** physical counts, missing amounts, negative PAID amount, fingerprint conflicts và late-ingest events; lưu query revision.
6. **Chạy exact expected keyset diff:** xác nhận missing O108, no extra source keys trên S1.
7. **Phân biệt duplicates:** O101 exact retry/consumer fanout, O105 correction, O106 conflicting same revision.
8. **Xác minh accuracy:** O102 amount900 vs invoice990; O103 missing required; O104 invalid; không nhầm “số không âm” với “số đúng”.
9. **Đo timeliness:** O107 ingest 90 phút sau original 08:00 deadline, đo current ready time riêng.
10. **RCA theo lineage:** cho mỗi feedback truy dashboard→curated→transform→ingest→producer→reference, ghi boundary đầu tiên sai, mức `SUSPECTED/SUPPORTED/CONFIRMED`.
11. **Lập CAPA:** O102 producer mapping/contract source control, O108 outbox/completeness check, O106 revision fencing, O101 consumer grain fix; nêu owner và rollback.
12. **Thiết kế Java intake:** dùng `DqFeedbackIntake`, `FeedbackRouting`, evidence refs và authorization. Viết tests cho evidence thiếu/tranh chấp và cross-tenant lookup.
13. **Thiết kế Java gate:** dùng `DqEvaluationSummary` và `VerifiedResolutionGate`; kiểm cases confirmed FAIL, PENDING, MISSING_RESULT, all-pass-with-verified-evidence.
14. **Thêm source balance invariant:** submitted=accepted+rejected+quarantined+pending, chống producer drop invalid events để giảm complaint rate giả.
15. **Tạo source fix candidate S2:** giả định authorized correction O102 revision2=990, O108 được source replay, O106 conflict resolved; giữ historical S1.
16. **Re-run six-dimensional mandatory checks** trên S2/R1/policy v2; so source↔accepted exact keysets, field truth, parent references, duplicate operations và original timeliness.
17. **Simulate failure:** bỏ một mandatory check khỏi registry results; quality gate không được READY. Tiêm checker SQL timeout; output `CHECK_ERROR/UNKNOWN`.
18. **So trước/sau:** baseline và post-fix trên cùng cohorts/rule versions, giữ reporter adoption/denominator; không tuyên causal success chỉ dựa giảm ticket count.
19. **Thông báo users:** mô tả versioned corrected report, affected period, historical limitations và cách người báo tự kiểm trong quyền.
20. **Theo dõi recurrence:** nguồn O102 mapping, O108 outbox gap, O106 revision collision và consumer fanout, có owner/threshold/runbook.

### 30.3. Golden results trước khi sửa

~~~text
S1/A expected distinct orders:            8
S1/A observed distinct orders:            7
S1/A physical receipts:                  10
S1/A distinct order revisions:            8
S1/A raw key coverage:                    7/8 = 87.5%
S1/A current nonconflicted candidates:     6
S1/A current-candidate coverage:           6/8 = 75%

missing order:                             O108
exact retry:                               O101
legitimate correction candidate:          O105 r2
same-revision payload conflict:           O106
PAID required amount missing:             O103
PAID invalid negative amount:             O104
amount accuracy mismatch:                 O102 (900 vs R1=990)
late ingestion:                            O107 (5400s after deadline)
source B:                                  PENDING / UNKNOWN
source C:                                  MISSING_MANIFEST / UNKNOWN
definition request:                        F-006, not automatic source FAIL

mandatory evaluations expected:            6
stored results:                            4
COMPLETE results:                          3
PENDING results:                           1
MISSING_RESULT results:                    2
mandatory completion coverage:            50%
release:                                   HOLD / BLOCKED by policy
~~~

“Source fixes được triển khai” chưa thể xác nhận S2 PASS nếu source manifest S2 không được chứng minh final, reference R1 không phù hợp effective time hoặc mandatory checks chưa complete. Do vậy **golden results sau fix là tiêu chí phải kiểm trong lab**, không phải số liệu đã có. Bài này không yêu cầu người học tạo 20 production files hay chạy trên môi trường của người khác.

### 30.4. Deliverables của học viên

~~~text
feedback intake contract and authorization model
incident/RCA/action/verification evidence schema
source->report lineage and first-wrong-boundary matrix
PostgreSQL fixture and exact source keyset queries
Java 17+ feedback triage and verified resolution gate
producer corrective/preventive action design
replay/backfill, current vs historical outcome policy
recurrence metrics and before/after comparison
consumer notification and restricted evidence plan
60 test-case outcomes and failure-injection report
rollout, rollback, owner responsibility and checklist
~~~

### 30.5. Rubric chấm bài

| Tiêu chí | Điểm |
| --- | ---: |
| Intake, phân loại có evidence, privacy và quyền truy cập | 15 |
| SQL fixture, expected population, six-dimensional DQ | 20 |
| RCA, boundary đầu tiên sai và source contract | 20 |
| Corrective/preventive source fix, replay và audit | 15 |
| Mandatory rule gates, Java 17+ và failure tests | 15 |
| Verified consumer recovery và recurrence metrics | 10 |
| Runbook, owner responsibility và rollback plan | 5 |
| **Tổng** | **100** |

Rubric phục vụ đào tạo; 95/100 điểm không bù một critical source key missing, privacy violation hoặc checker timeout đã bị che thành PASS.

## 31. Tổng kết

**Phản hồi của người sử dụng là cảm biến ngữ nghĩa và tác động**, không phải giấy phép trực tiếp sửa dữ liệu. Một quy trình `DATA_QUALITY` trưởng thành chuyển cảm biến đó thành **bằng chứng, kiểm chứng, nguyên nhân, fix phù hợp, tái kiểm và prevention**:

- **Nhận phản ánh có cấu trúc:** asset, business scope, observed/expected behavior, as-of, restricted evidence và impact. Không yêu cầu reporter viết SQL hoặc đưa PII vào ticket public.
- **Phân loại trung thực:** source DQ defect, downstream transformation/consumer issue, contract definition request, pending evidence và false-positive/expected behavior là các tình huống khác nhau.
- **Bắt đầu từ expected population:** một source im lặng không được bỏ khỏi report. So authoritative manifest/keyset, source snapshot và mandatory rules; SQL `COUNT(*)` observed-only không chứng minh completeness.
- **Tách business grain với physical delivery:** exact retry như O101 không tự là duplicate charge; correction như O105 khác conflict O106. Không “last-writer-wins” hoặc `DISTINCT` mù quáng để giấu vấn đề.
- **Tìm boundary đầu tiên sai:** dashboard, curated, transformation, ingestion, producer và reference đều có thể là nguyên nhân. Sửa producer khi có causal evidence; sửa semantic model/consumer khi đó mới là nơi sai.
- **Sửa tại nguồn phải có guardrails:** server-side validation, canonical operation identity, revision fencing, outbox/manifest reconciliation, test contract và owner review; không silently drop invalid events làm completeness giảm.
- **Historical repair khác future prevention:** deploy code mới không tự sửa snapshots cũ. Backfill/correction cần idempotency, audit, exact keyset kiểm chứng; giữ original deadline và historical failure.
- **Quality gate không chấp nhận unknown thành zero:** `PENDING`, `CHECK_ERROR`, `MISSING_RESULT` và confirmed critical `FAIL` dẫn đến HOLD/BLOCK theo policy, dù có 99 rules PASS hoặc weighted score rất cao.
- **Đo đúng tác động và tiến bộ:** source defect rate trên eligible distinct keys, source manifest/check execution coverage, producer rejection, source-to-usable timeliness, verified fix, consumer recovery và recurrence, cùng reporting adoption/bias.
- **Đóng vòng với người dùng:** báo corrected data product/snapshot, điều đã chứng minh/chưa biết, historical restatements, cách xác minh và kênh reopen. Ticket CLOSED không thay thế `RESOLVED_VERIFIED`.

Trong `DATA_QUALITY`, **cải thiện tại nguồn** không phải số lần sửa bảng hay số tickets đóng, mà là sự giảm lỗi **đã được chứng minh tại boundary phát sinh** mà vẫn bảo toàn **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời** cho mọi tập business data mà tổ chức cam kết cung cấp.
