# Đánh giá trách nhiệm khi chia sẻ dữ liệu cho nhiều hệ thống

Một nguồn dữ liệu đơn hàng phát 12 bản ghi, ba hệ thống nhận dữ liệu là **CRM**, **BILLING** và **ANALYTICS**. Sau một kỳ đồng bộ, CRM thiếu một đơn và nhận một đơn hai lần; BILLING có một tổng tiền bị thay đổi; ANALYTICS thiếu một đơn và một đơn đến trễ. Trong khi đó, một đơn có Customer ID trống ngay từ nguồn. Ai chịu trách nhiệm cho từng vấn đề: nhóm quản lý dữ liệu nguồn, nhóm vận hành nền tảng tích hợp, nhóm sở hữu hệ nhận, hay người quản trị chất lượng?

Câu trả lời **không phải “mọi người cùng chịu trách nhiệm”**, cũng không phải “bất cứ hệ nào hiển thị lỗi thì hệ ấy có lỗi”. Phải xác định **hợp đồng dữ liệu ở mỗi ranh giới, quyền kiểm soát tại từng công đoạn, bằng chứng đầu vào/đầu ra, nghĩa vụ phát hiện – phản ứng, và người có quyền quyết định xử lý**.

Bài **“Đánh giá trách nhiệm khi chia sẻ dữ liệu cho nhiều hệ thống”** thuộc chương **Quản trị chất lượng** trong module **DATA_QUALITY**. Người học thực hành phân định trách nhiệm khi cùng một tập dữ liệu được dùng cho nhiều mục đích, thiết kế hợp đồng chia sẻ, phân quyền, giám sát các chiều chất lượng dữ liệu, xử lý tranh chấp lỗi và đánh giá tác động trên hệ thống nhận. Bài có ví dụ **PostgreSQL**, **Java 17**, bảng RACI, chứng cứ lineage, runbook, checklist và bài tập có đáp án.

Bối cảnh DATA_QUALITY bao gồm **độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời**, không chỉ định dạng JSON hay kiểu cột. Do đó, trách nhiệm chia sẻ dữ liệu phải trải dài từ **khởi tạo, truyền tải, biến đổi, kiểm định, lưu trữ, sử dụng đến khắc phục và phát hành lại**.

> **Tư duy chính:** **Nguyên nhân gốc**, **trách nhiệm vận hành kiểm soát**, **trách nhiệm phê duyệt quyết định nghiệp vụ** và **trách nhiệm thông báo cho bên bị ảnh hưởng** là bốn câu hỏi khác nhau. Một sự cố có thể có một nguyên nhân tại nguồn, nhưng nhiều kiểm soát độc lập bị bỏ lỡ ở các hệ nhận.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **data producer, publisher, broker/integration platform, transformer, data consumer, data owner, steward và control owner**.
2. Xác định **bên có quyền kiểm soát (control owner)**, **bên chịu trách nhiệm giải trình (accountable)**, **bên cần phối hợp** và **bên nhận thông báo** tại mỗi ranh giới.
3. Định nghĩa một **data sharing contract** với dataset ID, entity grain, schema/policy version, SLA, độ đầy đủ, tính chính xác, bảo mật, mục đích sử dụng và xử lý thay đổi.
4. Phân biệt **nguồn chuẩn cho thuộc tính nghiệp vụ** với **nguồn chuẩn chứng minh sự kiện đã giao/nhận**.
5. Xây **manifest expected delivery keys**, so sánh với consumer receipts và đánh giá **missing, late, duplicate, conflicting, corrupted**.
6. Tách **business data defects** khỏi **delivery/processing defects** và **measurement defects**.
7. Xác định trách nhiệm đối với **lỗi dữ liệu có sẵn từ nguồn**, **lỗi biến đổi khi chia sẻ**, **bản ghi bị mất/đến muộn** và **lỗi sử dụng sau khi nhận**.
8. Quản trị **scope khác nhau theo CRM, BILLING, ANALYTICS** mà không áp một rule tùy tiện cho tất cả hệ.
9. Tính tỷ lệ delivery coverage theo **expected receiver-record pairs**, không theo raw row count.
10. Thiết kế **idempotency, audit, lineage, correction, replay, source close và consumer acknowledgments**.
11. Viết PostgreSQL tạo **12 đơn hàng × 3 hệ nhận = 36 cặp phải giao**, với các lỗi có chủ đích.
12. Viết Java 17 tái lập counters, tìm missing keys, duplicate, sai lệch tiền và đúng hạn.
13. Tính **34/36 = 94,44% coverage**, một duplicate extra row, một record đến muộn và hai record không tới.
14. Xử lý trách nhiệm theo **RACI cho từng control**, không gán một owner chung cho toàn bộ pipeline.
15. Lập **incident evidence ledger** và runbook có owner, SLA, containment, revalidation và downstream restatement.
16. Nhận diện rủi ro khi chia sẻ **PII, dữ liệu tài chính, dữ liệu bị suy diễn sai** và khi hệ nhận dùng ngoài mục đích được duyệt.
17. Phân biệt báo cáo **quan sát lỗi**, **giả thuyết nguyên nhân** và **nguyên nhân đã tái hiện/xác minh**.
18. Giải bài tập tình huống độc lập với số liệu, lời giải và checklist triển khai.

## 2. Một sự cố chia sẻ dữ liệu có nhiều lớp trách nhiệm

Giả sử đơn `O004` đi từ Sales API tới CRM nhưng `customer_id=NULL` ngay trong payload gốc.

- **Sales API/producer** là bên phải sửa **lỗi nội dung tại nguồn**, nếu data contract yêu cầu Customer ID nonblank với đơn thuộc phạm vi.
- **Nền tảng tích hợp** phải bảo toàn nội dung, provenance và không được tự tạo ID giả để vượt validation.
- **CRM/consumer** có nghĩa vụ kiểm tra contract lúc tiếp nhận, xử lý quarantine hoặc trạng thái chờ thay vì tự dùng ID rỗng.
- **Data owner/steward** phê duyệt ý nghĩa “Customer ID bắt buộc”, exception và phương án correction.
- **DQ/on-call** phát hiện, liên kết finding với incident, theo dõi SLA và chứng cứ revalidation.
- **Business owner** có quyền quyết định có được tiếp tục sử dụng dữ liệu hay phải chặn một workflow nhạy cảm.

Đó không phải sáu “root causes” khác nhau. **Một lỗi nguồn có thể kích hoạt nhiều trách nhiệm**, trong đó một số bên chịu trách nhiệm **phòng ngừa**, bên khác **phát hiện**, bên khác **điều phối và khôi phục**.

### 2.1. Bốn câu hỏi không được trộn

| Câu hỏi | Ví dụ | Cách trả lời |
|---|---|---|
| **Ai tạo sai lệch?** | Producer gửi Customer ID trống | Trace raw tại nguồn và contract |
| **Ai phải kiểm và ngăn truyền tiếp?** | CRM dùng record sai dù đã có cảnh báo | Acceptance gate và runbook của CRM |
| **Ai chịu trách nhiệm giải trình mục tiêu?** | KPI hoàn chỉnh khách hàng xuống dưới SLO | Business/Data owner được chỉ định |
| **Ai thông báo và khắc phục?** | BILLING đã dùng số tiền sai để lập hóa đơn | Incident commander, billing owner, downstream consumers |

**Không quy kết lỗi theo tên hệ thống xuất hiện trong dashboard.** Một câu lệnh BI thấy sai ở BILLING không chứng minh bug nằm trong BILLING; lỗi có thể đã xuất hiện ở producer, transform adapter hoặc bản tham chiếu mà BILLING dùng.

## 3. Khái niệm quyền sở hữu trong data sharing

| Khái niệm | Quyền và nghĩa vụ | Ví dụ |
|---|---|---|
| **Data owner** | Quyết định định nghĩa, mục đích, mức rủi ro và cách xử lý dữ liệu thuộc domain | Sales Data Owner |
| **Data producer / source owner** | Sinh dữ liệu, công bố schema/manifest, bảo đảm quy tắc nguồn đã cam kết | Sales API team |
| **Publisher / exchange owner** | Quản lý outbox/topic, publication identity, delivery intent | Event publication team |
| **Integration / transport owner** | Routing, retries, topic ACL, delivery receipts, transforms được ủy quyền | Data Platform |
| **Transformer / adapter owner** | Giữ semantics khi map schema, currency, enum, tiền và keys | BILLING adapter team |
| **Consumer owner** | Áp đúng consumer contract, dedup, checkpoint, không dùng dữ liệu chưa đủ điều kiện | CRM/BILLING/ANALYTICS owner |
| **Business steward** | Chuẩn hóa thuật ngữ, phân xử ngoại lệ và tranh chấp nguồn chuẩn | Data Governance |
| **DQ control owner** | Thiết kế rule, SLI, coverage, golden tests, giám sát false PASS và missing evaluation | DQ team |
| **Incident commander** | Điều phối khi lỗi liên hệ nhiều hệ thống, giữ timeline và quyết định escalation | On-call lead |
| **Security/privacy owner** | Quyền chia sẻ, mục đích, truy cập, lưu trữ, xóa và bằng chứng tuân thủ | Security/Privacy team |

**Owner của một dataset không mặc nhiên là owner của mọi lần biến đổi và sử dụng dataset ấy.** Ngược lại, consumer cũng không miễn trách nhiệm chỉ vì “nguồn đã cam kết sẽ sạch”.

### 3.1. RACI và trách nhiệm giải trình

- **R – Responsible:** thực hiện control/hành động.
- **A – Accountable:** người chịu trách nhiệm cuối đối với quyết định/đầu ra theo mô hình tổ chức.
- **C – Consulted:** phải được tham vấn.
- **I – Informed:** phải được thông báo.

Nên có **một bên A rõ ràng cho mỗi loại quyết định**, dù nhiều bên R phối hợp. Ví dụ A cho **chất lượng Customer ID tại Sales API** khác A cho **tính toàn vẹn của BILLING adapter** hoặc A cho **quyết định phát hành hóa đơn**.

## 4. Hợp đồng chia sẻ cần gắn với từng consumer và mục đích

Một nguồn `orders` có thể phục vụ các consumer với yêu cầu khác nhau:

| Điều kiện | CRM | BILLING | ANALYTICS |
|---|---|---|---|
| Mục đích chính | Liên hệ/quản lý khách hàng | Hóa đơn, đối soát tiền | Báo cáo cohort và xu hướng |
| Customer ID nonblank | **Bắt buộc** trong demo | Không dùng làm gate của ví dụ này | Tùy chọn trong demo, có báo completeness |
| Số tiền khớp nguồn công bố | Có thể dùng tham khảo | **Bắt buộc** | Có thể đưa vào quality dashboard |
| Đủ mọi đơn kỳ vọng | Có, theo manifest | Có | Có |
| Không tạo bản ghi logic trùng | Có | **Đặc biệt quan trọng**, tránh hóa đơn lặp | Có, tránh nhân KPI |
| Delivery SLA từ publish | ≤5 phút | ≤5 phút | ≤5 phút trong demo |
| Event key/version/snapshot | Bắt buộc | Bắt buộc | Bắt buộc |
| Hành động khi invalid | Hold/quarantine/contact owner | Hold financial action, verify amount | Gắn trạng thái/loại khỏi KPI theo policy |
| Quyền PII | Chỉ trường cần cho workflow | Tối thiểu theo nghiệp vụ | Dùng mã giả danh/tổng hợp khi có thể |

Những lựa chọn này là **hợp đồng minh họa**, không phải quyền truy cập mặc định cho mọi tổ chức.

### 4.1. Một data contract phải chứa gì?

~~~text
contract_id, contract_version, status
dataset_id, business_term_ids, source_system
consumer_id, approved_purpose, legal/business basis
tenant_scope, eligible_source_events, entity_grain
business_key, business_version, idempotency_key
schema_version, field definitions, units and currency
required_fields_by_consumer, validity/accuracy policies
source-of-truth authority for each important attribute
source_snapshot_id, source_close, expected key manifest
published_at, delivery SLA, business/event-time semantics
delivery mechanism, ack/receipt, retry and DLQ semantics
consumer checkpoints and dedup obligations
reference/policy versions, UNKNOWN/NOT_EVALUATED handling
sensitivity, classification, minimum necessary fields
retention, deletion/correction propagation and audit
freshness/coverage/consistency SLO and error budgets
owner, control_owner, escalation, severity and approvals
change notice, compatibility, deprecation and rollback
downstream consumers, impact and restatement policy
~~~

Không nên quy định “đầu ra của producer luôn sạch” rồi bỏ mọi acceptance checks. **Điều kiện đầu vào có thể khác nhau theo consumer**, và pipeline cần chứng minh **đủ dữ liệu, đúng phiên bản, đúng ngữ nghĩa và đúng thời điểm** trước khi dùng.

### 4.2. Quyết định tại các ranh giới

| Ranh giới | Bằng chứng cần | Bên duy trì control |
|---|---|---|
| Producer → outbox | Source manifest, raw payload hash, schema, publish time | Producer/publisher |
| Outbox → transport | Topic offset, route intent, checkpoint, retry semantics | Integration platform |
| Transport → consumer inbox | Receipt ID, destination, source key/version, arrival time, integrity hash | Platform + consumer |
| Inbox → canonical consumer | Rule outcomes, idempotent key, accepted/quarantined reason | Consumer owner |
| Canonical → business action | Authorization/purpose, business state and decision version | Consumer business owner |
| Correction → downstream | Replay version, event supersession, receipt/ACK and restatement | Correcting owner + affected consumers |

**Bằng chứng end-to-end không chỉ là một flag `job_status=SUCCESS`.** Job thành công không chứng minh mỗi consumer đã thấy đúng tập keys hoặc đã xử lý idempotent.

## 5. Một nguồn – nhiều hệ nhận: mô hình lineage và trust boundary

~~~mermaid
flowchart TD
  A["Sales API: 12 logical orders"] --> B["Closed source manifest + outbox"]
  B --> C["Integration broker / routes"]
  C --> D["CRM inbox + validation"]
  C --> E["BILLING adapter + financial gate"]
  C --> F["ANALYTICS inbox + aggregation"]
  D --> G["CRM actions"]
  E --> H["Invoices / settlement"]
  F --> I["Reports / dashboards"]
  J["Independent reconciliation + receipt ledger"] --> K{"Contract health"}
  B --> J
  C --> J
  D --> J
  E --> J
  F --> J
  K -- "Mismatch" --> L["Incident + ownership + hold/replay"]
  K -- "Satisfied" --> M["Approve versioned publication"]
~~~

Mỗi consumer có **một trust boundary**. Một event được công bố trong topic không chứng minh event đã được CRM chấp nhận, BILLING tính đúng và ANALYTICS tổng hợp đúng. Ngược lại, một consumer không có data không đủ chứng minh producer chưa phát event — phải đối soát theo **source manifest, publish receipts, broker offsets, route logs và consumer ACK**.

### 5.1. Grain phải đúng trước khi quy trách nhiệm

| Đối tượng | Khóa/grain | Có thể nhân số khi nào? |
|---|---|---|
| Source business order | `(tenant,order_id,business_version)` | Correction/version hợp lệ tạo bản mới |
| Source raw arrival | `(source,partition,offset)` | Retry có thể tạo nhiều raw events |
| Publication intent | `(source_event_id,destination,contract_version)` | Mỗi destination là một nghĩa vụ riêng |
| Delivery attempt | `(event_id,destination,attempt_id)` | Retry làm nhiều attempts |
| Consumer receipt | `(destination,receipt_id)` | Mỗi attempt có thể một receipt |
| Logical delivered pair | `(destination,source_event_id,business_version)` | Chỉ tính một khi đã xác minh same-key duplicates |
| Rule evaluation | `(run,entity,rule_id,policy_version)` | Một entity có nhiều rule findings |
| Downstream side effect | `(business_action_id,source_event_version)` | Duplicate phải chặn double charge |

**Không dùng `COUNT(raw_deliveries)` làm số đơn đã giao thành công.** Một duplicate có thể bù đúng một missing event về số hàng, trong khi consumer vẫn thiếu bản ghi cần thiết.

## 6. Bảng RACI theo control, không theo cảm tính

Bảng sau phân bổ minh họa; tổ chức thực tế phải duyệt và công bố mapping người/đội cụ thể.

| Control / hành động | Source owner | Platform | Consumer owner | DQ/steward | Business owner |
|---|---|---|---|---|---|
| Định nghĩa `customer_id` bắt buộc | C | I | C | **R** | **A** |
| Chất lượng payload tại nguồn | **A/R** | I | C | C | I |
| Đóng manifest và publish | **A/R** | C | I | C | I |
| Routing, retry, delivery SLA | C | **A/R** | C | C | I |
| Mapping amount của BILLING adapter | C | **A/R** (nếu adapter thuộc platform) | C | C | I |
| Consumer acceptance/dedup gate | I | C | **A/R** | C | I |
| Kiểm nguồn chuẩn và rule semantics | C | C | C | **R** | **A** |
| Điều tra nghi ngờ mất delivery | C | **A/R** trước khi xác minh nguyên nhân | R | C | I |
| Quyết định chặn hóa đơn sai | C | I | **R** | C | **A** |
| Replay và reconciliation của route | C | **A/R** | R | C | I |
| Chốt sửa dữ liệu nguồn | **R** | I | C | C | **A** |
| Thông báo/restatement downstream | C | R | **R** | C | **A** |

Nếu BILLING adapter do team BILLING sở hữu chứ không phải Platform, **A/R của phép biến đổi phải chuyển sang đúng owner** theo catalog đã được phê duyệt; không suy từ tên “adapter” hay vị trí deploy.

### 6.1. Nguyên tắc trách nhiệm chung có điểm kết thúc

- **Một source defect** có thể đi qua ba consumer, nhưng **nguồn** vẫn chịu trách nhiệm sửa raw/correction theo hợp đồng.
- **Mỗi consumer** có trách nhiệm áp chính sách acceptance và không tạo tác động nghiệp vụ sai.
- **Một route failure** cần phân công đội có quyền sửa routing, checkpoint và replay, không đẩy về producer khi publish thành công đã được chứng minh.
- **Một semantic disagreement** cần owner của định nghĩa nghiệp vụ phân xử, không để team kỹ thuật đổi công thức để metric “đẹp”.
- **Incident coordination** có thể do một người điều phối nhưng người này **không phải root-cause owner** của mọi phát hiện.


## 7. Bộ ví dụ xuyên suốt: 12 đơn nguồn và ba hệ nhận

Giả sử Sales API phát **12 đơn logic** `O001`–`O012` cùng business date **2026-12-09**, tenant `T1`, business version `v1`, schema `ORDER-V2` và source snapshot `ORD-20261209-CLOSED`. Source manifest đã đóng và toàn bộ 12 events đã được công bố trong outbox tại **09:00:30 +07**.

Ba bên nhận CRM, BILLING và ANALYTICS cùng ký hợp đồng nhận **đủ 12 đơn** trong snapshot. Delivery SLA là **không muộn quá 5 phút kể từ lúc source publish**: deadline mỗi event là **09:05:30 +07**. Tất cả dữ liệu synthetic, không phải đơn hàng hoặc hóa đơn thực.

### 7.1. Tập dữ liệu nguồn và lỗi đã biết

| Order | Customer ID tại nguồn | Amount tại nguồn (VND) | Ghi chú |
|---|---|---:|---|
| O001 | C001 | 100.000 | Chuẩn |
| O002 | C002 | 100.000 | Chuẩn |
| O003 | C003 | 100.000 | Chuẩn |
| **O004** | **NULL** | 100.000 | **Source completeness defect**, Customer ID thiếu |
| O005 | C005 | 100.000 | Chuẩn |
| O006 | C006 | 100.000 | Chuẩn |
| **O007** | C007 | 100.000 | Source đúng, BILLING adapter sẽ làm sai amount |
| **O008** | C008 | 100.000 | Source đúng, CRM nhận lại retry |
| O009 | C009 | 100.000 | Chuẩn |
| **O010** | C010 | 100.000 | Source đúng, ANALYTICS bị mất route |
| **O011** | C011 | 100.000 | Source đúng, ANALYTICS đến trễ |
| **O012** | C012 | 100.000 | Source đúng, CRM bị mất route |

**Authority trong demo:** source manifest + signed raw snapshot được coi là bằng chứng về **giá trị đã công bố**, không phải nguồn chứng minh tiền thực thu hoặc Customer ID tồn tại tại MDM. Nếu cần kiểm accuracy đối với giao dịch tài chính, phải đối chiếu ledger/invoice có thẩm quyền riêng.

### 7.2. Mô phỏng các delivery events

- **CRM:** nhận O001–O011, **không nhận O012**; `O008` có **hai raw deliveries giống nhau**. Mười một logical pairs đã có mặt nhưng 12 raw delivery rows.
- **BILLING:** nhận đủ O001–O012 một lần. Tuy nhiên adapter đổi `amount_vnd` của **O007 từ 100.000 thành 120.000**, tạo sai lệch **+20.000 VND** trên payload gửi cho BILLING.
- **ANALYTICS:** nhận tất cả trừ **O010**. `O011` đến lúc **09:08:00 +07**, trễ hơn deadline 09:05:30; mười bản đã nhận khác tới lúc **09:02:00 +07**.
- **Nguồn:** `O004.customer_id=NULL` ngay trước khi phát và được bảo toàn qua các route có nhận nó. Lỗi này không do CRM hoặc adapter bịa ra.

### 7.3. Ma trận giao nhận theo đơn

Ký hiệu `✓`: nhận đúng hạn, `M`: missing, `D`: raw duplicate same payload, `A`: amount đã bị adapter thay đổi, `L`: đến muộn.

| Source order | CRM | BILLING | ANALYTICS |
|---|---|---|---|
| O001 | ✓ | ✓ | ✓ |
| O002 | ✓ | ✓ | ✓ |
| O003 | ✓ | ✓ | ✓ |
| **O004** | ✓ (Customer ID NULL) | ✓ | ✓ |
| O005 | ✓ | ✓ | ✓ |
| O006 | ✓ | ✓ | ✓ |
| **O007** | ✓ | **A +20.000** | ✓ |
| **O008** | **D: 2 attempts** | ✓ | ✓ |
| O009 | ✓ | ✓ | ✓ |
| **O010** | ✓ | ✓ | **M** |
| **O011** | ✓ | ✓ | **L** |
| **O012** | **M** | ✓ | ✓ |

**Một nguồn record có thể liên quan đến nhiều controls mà không cần cùng lúc FAIL ở mọi consumer.** O004 FAIL CRM customer completeness nhưng ANALYTICS theo ví dụ không yêu cầu ID để chấp nhận vào reporting pipeline. Dẫu vậy, ANALYTICS không được tự công bố dữ liệu khách hàng đầy đủ 100% nếu đã nhận O004 với NULL.

## 8. Định nghĩa chỉ số giao nhận không nhập nhằng

Tập logical expected delivery keys:

\[
E=\{(\mathrm{destination},\mathrm{orderId},\mathrm{version}):
\mathrm{destination}\in\{CRM,BILLING,ANALYTICS\},
\mathrm{orderId}\in O001..O012\}.
\]

\[
|E|=3\times12=\boxed{36\ \mathrm{expectedPairs}}.
\]

Tập `R` là các keys có ít nhất một receipt hợp lệ. Tổng:

| Destination | Expected | Raw arrivals | Unique observed pairs | Missing pairs | Duplicate extra rows |
|---|---:|---:|---:|---:|---:|
| **CRM** | 12 | 12 | 11 | 1 (O012) | 1 (O008) |
| **BILLING** | 12 | 12 | 12 | 0 | 0 |
| **ANALYTICS** | 12 | 11 | 11 | 1 (O010) | 0 |
| **Tổng** | **36** | **35** | **34** | **2** | **1** |

\[
\mathrm{DeliveryCoverage}
=\frac{|E\cap R|}{|E|}=\frac{34}{36}
\approx\boxed{94{,}44\%}.
\]

\[
\mathrm{MissingExpectedPairs}=36-34=\boxed{2}.
\]

\[
\mathrm{DuplicateExtraRows}=
\sum_{k\in R}\max(n_k-1,0)=\boxed{1}.
\]

**35 raw receipts không có nghĩa 35/36 logical delivery completeness.** Ngược lại, nếu một missing và một duplicate bù nhau thì tổng raw có thể bằng số expected dù delivery coverage vẫn chưa đủ. Cần đối chiếu **tập khóa**, không chỉ `COUNT(*)`.

### 8.1. Tính đúng hạn theo hợp đồng

- CRM: 11 unique receipts, đều đúng hạn.
- BILLING: 12 unique receipts, đều đúng hạn (dù O007 sai amount).
- ANALYTICS: 11 unique receipts, **10 đúng hạn**, **O011 trễ**.

\[
\mathrm{OnTimeGivenDelivered}=\frac{33}{34}
\approx\boxed{97{,}06\%}.
\]

\[
\mathrm{OnTimeAcrossExpected}=\frac{33}{36}
\approx\boxed{91{,}67\%}.
\]

**Hai KPI khác nhau:** bản chưa đến không nằm trong numerator của on-time-across-expected, nhưng không phải một bản “trễ đã quan sát” trong mẫu số conditional. Nếu late event đến sau kỳ chốt thì trạng thái chuyển từ **missing at cutoff** sang **late arrival**, cần ghi evaluation/publication version mới.

### 8.2. Tỷ lệ dữ liệu nguồn và dữ liệu bên nhận

- Nguồn có **11/12 = 91,67%** orders có Customer ID nonblank (O004 NULL).
- CRM có **10/11 ≈ 90,91%** *đơn đã nhận* có Customer ID nonblank.
- CRM có **10/12 ≈ 83,33%** *đơn kỳ vọng* vừa đến vừa có Customer ID nonblank.
- BILLING có **11/12 ≈ 91,67%** receipts khớp `amount_vnd` của nguồn (O007 bị thay đổi).
- BILLING có **1/12 = 8,33%** receipts amount mismatch và synthetic absolute discrepancy **20.000 VND**.
- ANALYTICS có **10/11 ≈ 90,91%** observed receipts đúng hạn; **10/12 ≈ 83,33%** expected receipts đúng hạn.

**Không gọi 20.000 VND là tiền khách hàng bị tính sai.** Đó là sai lệch payload giả lập, chưa có bằng chứng hóa đơn/phát hành hay settlement thực. **Không gọi 91,67% BILLING “accuracy”**: so amount với nguồn công bố chỉ chứng minh **cross-system consistency**; accuracy cần nguồn nghiệp vụ có thẩm quyền.

### 8.3. Đếm lỗi cần phân biệt từng grain

Trong demo có các finding:

| Finding | Entity/pair | Loại control | Gốc lỗi minh họa |
|---|---|---|---|
| Source Customer ID thiếu | Source O004 | **Source DQ** | Producer/source transformation |
| CRM thiếu delivery | (CRM,O012) | **Delivery completeness** | Route/platform |
| CRM O008 giao lại | (CRM,O008) | **Duplicate attempt** | Retry; không nhất thiết là defect nếu idempotent |
| BILLING O007 sai amount | (BILLING,O007) | **Transformation consistency** | BILLING adapter |
| ANALYTICS thiếu delivery | (ANALYTICS,O010) | **Delivery completeness** | Route/platform |
| ANALYTICS O011 đến trễ | (ANALYTICS,O011) | **Timeliness** | Delivery path/platform |

Bảng có **sáu signal categories/instances** nhưng không được diễn giải đơn giản là “sáu bản dữ liệu nguồn lỗi” hay “sáu thiệt hại”. O008 retry có thể là hành vi transport bình thường; chỉ thành lỗi ứng dụng nếu vi phạm delivery contract hoặc tạo side effect trùng.

## 9. Ma trận nguyên nhân và nghĩa vụ kiểm soát

| Bằng chứng | Nguyên nhân gốc giả định trong fixture | Bên sửa gốc | Bên bắt buộc phát hiện/giới hạn tác động |
|---|---|---|---|
| O004 NULL từ signed raw nguồn | Producer không điền ID | Source owner | CRM acceptance gate, DQ monitoring |
| O007 source=100k, BILLING inbox=120k | Adapter mapping đổi amount | Adapter owner theo registry | BILLING financial gate + platform integrity check |
| CRM O012: source published nhưng không có consumer receipt | Route bị lọc sai | Integration owner, nếu hop trace xác nhận | CRM missing-key reconciliation |
| ANALYTICS O010: source published nhưng thiếu receipt | Route/filter bỏ sót | Integration owner, sau trace | ANALYTICS/source-manifest reconciliation |
| ANALYTICS O011 +7 phút 30 giây so publish | Queue/route chậm | Platform delivery owner nếu producer publish đúng hạn | ANALYTICS freshness gate |
| CRM O008 receipt lặp cùng payload | At-least-once retry | Có thể không phải bug | CRM consumer idempotency, platform attempt metrics |

**Không mặc định nguyên nhân production** bằng cách nhìn triệu chứng. Trong bộ mẫu, những nguyên nhân này được **cài sẵn để dạy cách truy cứu**. Ngoài đời, giả thuyết “route làm mất O012” phải được chứng minh bằng **outbox record, broker/route logs, checkpoint, consumer ACK và DLQ**.

### 9.1. Trách nhiệm về phát hiện không xóa trách nhiệm về nguồn

Nếu CRM thiếu gate nên vẫn chấp nhận O004 NULL, phải ghi **hai findings khác nhau**:

1. **Source completeness defect** có root-cause owner là producer.
2. **Consumer control failure** (nếu acceptance policy buộc HOLD nhưng CRM đã dùng record) có owner là CRM.

Sửa O004 tại nguồn **không chứng minh** CRM gate đã được khôi phục. Ngược lại, CRM quarantine O004 **không làm dữ liệu nguồn tự đúng**; producer vẫn phải tạo correction và phát lại theo hợp đồng.

### 9.2. Trong hợp đồng chia sẻ, trách nhiệm không luôn bằng nghĩa vụ pháp lý

Các quy định về quyền riêng tư, hợp đồng, xử lý dữ liệu cá nhân và retention phụ thuộc bối cảnh pháp lý, vai trò thực tế và mục đích xử lý. **Bảng RACI kỹ thuật không thay thế hợp đồng pháp lý hoặc quyết định về quyền xử lý dữ liệu**. Khi chia sẻ dữ liệu nhạy cảm, cần kiểm bộ phận pháp chế/an ninh, data classification và approval thực tế, không suy quyền truy cập chỉ từ việc hệ nhận có technical connectivity.

## 10. Bằng chứng đủ để phân định trách nhiệm

Một incident record cần liên kết qua các hop bằng ID bất biến:

~~~text
source_event_id, tenant_id, order_id, business_version
source_snapshot_id, source_manifest_id
source_payload_hash, schema_id, policy_version
published_at, outbox_commit_id
topic, partition, offset, route_id, route_version
delivery_attempt_id, delivery_attempt_at
destination_id, consumer_receipt_id, received_at
consumer_payload_hash, adapter_build_id
transform_rule_version, transformation_evidence
consumer_checkpoint, canonical_key, dedup_state
validation_run_id, outcome, reason_code
business_action_id, action_state, published_at_consumer
correction_event_id, superseded_event_id
incident_id, owner, approval, mitigation and close evidence
~~~

**Truy vết là chuỗi chứng cứ**, không phải một trường “last_updated_by” cuối cùng. Nếu timestamp do đồng hồ nhiều hệ ghi khác nhau, cần chuẩn hóa timezone, đồng bộ clock hoặc dùng ordering dựa trên broker offsets/causal IDs trước khi kết luận vi phạm SLA.

### 10.1. Quy tắc gán owner theo hop đầu tiên xuất hiện sai lệch

~~~mermaid
flowchart TD
 A["Finding ở consumer"] --> B["Khóa source key + version + snapshot"]
 B --> C["Source manifest & raw đã đúng?"]
 C -- "Không" --> D["Producer/source incident"]
 C -- "Có" --> E["Outbox/publish có chứng cứ?"]
 E -- "Không" --> F["Publisher/outbox owner"]
 E -- "Có" --> G["Broker route/adapter output đúng?"]
 G -- "Không" --> H["Integration/transform owner"]
 G -- "Có" --> I["Consumer receipt và canonical state đúng?"]
 I -- "Không" --> J["Consumer ingest/dedup owner"]
 I -- "Có" --> K["Business use/rule/reference đúng?"]
 K -- "Không" --> L["Consumer business/policy owner"]
 K -- "Có" --> M["Kiểm DQ rule/metric/observability"]
~~~

Đây là **quy trình điều tra**, không phải phán quyết pháp lý. Một consumer có thể thiếu ACK do outage phía mình dù broker gửi đúng; phải giữ nguyên giả thuyết cho tới khi tìm được **hop đầu tiên có chứng cứ lệch**.

### 10.2. Khi không xác minh được hop

Nếu không có outbox log, route ledger hoặc consumer receipts, gắn `OWNER_PENDING_EVIDENCE` và đặt một **incident coordinator** tạm chịu trách nhiệm thu thập, không tự chuyển root-cause owner sang phía yếu thế nhất. Tạo hành động cải thiện **observability coverage** để lần sau không lặp tình trạng “không biết ai làm mất bản ghi”.


## 11. PostgreSQL: tạo nguồn và ba hợp đồng chia sẻ

Các câu SQL sau dùng **PostgreSQL TEMP TABLE/VIEW**, chạy trong **cùng một session** theo thứ tự. Chúng dựng synthetic fixtures, không có kết nối tới source hoặc consumer thật. Không gửi sự kiện kiểm thử vào hệ thống thanh toán thật.

### 11.1. Source manifest đã chốt và dữ liệu gốc

~~~sql
CREATE TEMP TABLE dq_share_source (
    tenant_id TEXT NOT NULL,
    order_id TEXT NOT NULL,
    business_version INTEGER NOT NULL,
    schema_version TEXT NOT NULL,
    source_snapshot_id TEXT NOT NULL,
    business_date DATE NOT NULL,
    customer_id TEXT,
    amount_vnd BIGINT NOT NULL CHECK (amount_vnd>=0),
    published_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (tenant_id,order_id,business_version)
);

INSERT INTO dq_share_source
    (tenant_id,order_id,business_version,schema_version,
     source_snapshot_id,business_date,customer_id,
     amount_vnd,published_at)
SELECT
    'T1',
    'O'||lpad(n::TEXT,3,'0'),
    1,
    'ORDER-V2',
    'ORD-20261209-CLOSED',
    DATE '2026-12-09',
    CASE
      WHEN n=4 THEN NULL
      ELSE 'C'||lpad(n::TEXT,3,'0')
    END,
    100000::BIGINT,
    TIMESTAMPTZ '2026-12-09 09:00:30+07'
FROM generate_series(1,12) AS g(n);

CREATE TEMP TABLE dq_share_source_control (
    source_snapshot_id TEXT PRIMARY KEY,
    expected_records INTEGER NOT NULL,
    source_closed BOOLEAN NOT NULL,
    closed_at TIMESTAMPTZ NOT NULL,
    source_owner TEXT NOT NULL
);

INSERT INTO dq_share_source_control VALUES
('ORD-20261209-CLOSED',12,TRUE,
 TIMESTAMPTZ '2026-12-09 09:01:00+07',
 'SalesSourceOwner');
~~~

Trong ví dụ, `source_closed=TRUE` là giả định fixture. Production chỉ được tuyên bố **source complete** khi có manifest, event offsets, producer acknowledgment và chính sách source-close đáng tin. Nếu manifest còn mở, tính coverage **provisional**, không xem missing là lỗi cuối kỳ.

~~~sql
SELECT
    COUNT(*) AS source_records,
    COUNT(DISTINCT (
      tenant_id,order_id,business_version
    )) AS distinct_logical_orders,
    COUNT(*) FILTER (
      WHERE customer_id IS NULL
         OR btrim(customer_id)=''
    ) AS source_missing_customer_id
FROM dq_share_source;
~~~

Kết quả: **12, 12, 1**.

### 11.2. Hợp đồng của mỗi hệ nhận

~~~sql
CREATE TEMP TABLE dq_share_destination (
    destination TEXT PRIMARY KEY,
    contract_version TEXT NOT NULL,
    sla_minutes INTEGER NOT NULL CHECK (sla_minutes>0),
    requires_customer_id BOOLEAN NOT NULL,
    requires_source_amount_match BOOLEAN NOT NULL,
    control_owner TEXT NOT NULL
);

INSERT INTO dq_share_destination VALUES
('CRM','SHARE-CRM-1',5,TRUE,FALSE,'CRMDataOwner'),
('BILLING','SHARE-BILLING-1',5,FALSE,TRUE,
 'BillingDataOwner'),
('ANALYTICS','SHARE-ANALYTICS-1',5,FALSE,FALSE,
 'AnalyticsDataOwner');
~~~

Cột `requires_customer_id` là **điều kiện hợp đồng của consumer**. Nó không có nghĩa thiếu Customer ID ở source được miễn trách nhiệm vì một consumer khác không yêu cầu. Một thuộc tính có thể bị đánh giá theo nhiều policies tại nhiều trust boundaries.

### 11.3. Tạo tập expected pairs độc lập với số đã giao

~~~sql
CREATE TEMP VIEW dq_share_expected AS
SELECT
    s.tenant_id,s.order_id,s.business_version,
    s.schema_version,s.source_snapshot_id,
    s.business_date,
    s.customer_id AS source_customer_id,
    s.amount_vnd AS source_amount_vnd,
    s.published_at,
    d.destination,d.contract_version,d.sla_minutes,
    d.requires_customer_id,
    d.requires_source_amount_match,
    d.control_owner
FROM dq_share_source AS s
CROSS JOIN dq_share_destination AS d;
~~~

~~~sql
SELECT
    destination,
    COUNT(*) AS expected_pairs
FROM dq_share_expected
GROUP BY destination
ORDER BY destination;
~~~

Dự kiến **12 expected pairs cho từng destination, tổng 36**. Trên production, danh sách `destinations` phải lấy từ **approved subscription/consumer manifest** cho source snapshot và thời điểm hiệu lực. Không dùng một danh sách consumer hiện tại để gán nghĩa vụ giao cho một thời kỳ mà consumer chưa đăng ký.

## 12. PostgreSQL: mô phỏng route loss, mutation, retry và late delivery

### 12.1. Các delivery attempts

~~~sql
CREATE TEMP TABLE dq_share_delivery (
    delivery_id BIGINT GENERATED ALWAYS AS IDENTITY
        PRIMARY KEY,
    destination TEXT NOT NULL
        REFERENCES dq_share_destination(destination),
    tenant_id TEXT NOT NULL,
    order_id TEXT NOT NULL,
    business_version INTEGER NOT NULL,
    contract_version TEXT NOT NULL,
    customer_id TEXT,
    amount_vnd BIGINT NOT NULL,
    received_at TIMESTAMPTZ NOT NULL
);

INSERT INTO dq_share_delivery
    (destination,tenant_id,order_id,business_version,
     contract_version,customer_id,amount_vnd,received_at)
SELECT
    d.destination,
    s.tenant_id,s.order_id,s.business_version,
    d.contract_version,
    s.customer_id,
    CASE
      WHEN d.destination='BILLING'
       AND s.order_id='O007'
        THEN 120000::BIGINT
      ELSE s.amount_vnd
    END,
    CASE
      WHEN d.destination='ANALYTICS'
       AND s.order_id='O011'
        THEN TIMESTAMPTZ '2026-12-09 09:08:00+07'
      ELSE TIMESTAMPTZ '2026-12-09 09:02:00+07'
    END
FROM dq_share_source AS s
CROSS JOIN dq_share_destination AS d
WHERE NOT (
    d.destination='CRM' AND s.order_id='O012'
)
AND NOT (
    d.destination='ANALYTICS' AND s.order_id='O010'
);

-- CRM receives a second identical delivery of O008.
INSERT INTO dq_share_delivery
    (destination,tenant_id,order_id,business_version,
     contract_version,customer_id,amount_vnd,received_at)
SELECT
    destination,tenant_id,order_id,business_version,
    contract_version,customer_id,amount_vnd,received_at
FROM dq_share_delivery
WHERE destination='CRM'
  AND order_id='O008';
~~~

Bảng attempts có **35 rows**: CRM 12, BILLING 12, ANALYTICS 11. Về mặt mô phỏng, chúng ta **biết code tạo ra lỗi ở đâu**; trong incident thật, các thông tin gốc phải đến từ **producer/outbox/route/adapter/consumer evidence**.

### 12.2. Số raw rows và logical keys

~~~sql
SELECT
    destination,
    COUNT(*) AS raw_delivery_rows,
    COUNT(DISTINCT (
      tenant_id,order_id,business_version
    )) AS unique_delivered_keys,
    COUNT(*) - COUNT(DISTINCT (
      tenant_id,order_id,business_version
    )) AS duplicate_extra_rows
FROM dq_share_delivery
GROUP BY destination
ORDER BY destination;
~~~

| Destination | Raw rows | Unique delivered | Extra rows |
|---|---:|---:|---:|
| ANALYTICS | 11 | 11 | 0 |
| BILLING | 12 | 12 | 0 |
| CRM | 12 | 11 | 1 |

`COUNT(*)−COUNT(DISTINCT key)` đo **extra raw deliveries**, không khẳng định chúng là duplicated business actions. Để đánh giá liệu retry là lỗi, cần xem **delivery semantics (at-least-once/exactly-once claim), idempotency contract và side-effect ledger**.

### 12.3. Kiểm conflicting retries trước khi khử trùng

~~~sql
SELECT
    destination,tenant_id,order_id,business_version,
    COUNT(*) AS delivery_attempts,
    COUNT(DISTINCT (
      customer_id,amount_vnd,contract_version
    )) AS distinct_payload_variants
FROM dq_share_delivery
GROUP BY
    destination,tenant_id,order_id,business_version
HAVING COUNT(DISTINCT (
      customer_id,amount_vnd,contract_version
    ))>1;
~~~

Kỳ vọng **0 rows** trong fixture. `O008` được gửi hai lần nhưng **giống nhau** theo các trường đang mô hình hóa. Production còn phải so **full canonical payload hash, schema version, input snapshot và transformer build**; một vài field bằng nhau không chứng minh hai payload giống hệt.

Nếu có conflict, gắn trạng thái `CONFLICTING_DELIVERY` và kiểm sửa/replay/version; không âm thầm chọn một attempt để làm canonical.

### 12.4. Dùng một logical row mỗi destination-order pair

Khi đã kiểm không có conflicting payload, chọn bản nhận sớm nhất:

~~~sql
CREATE TEMP VIEW dq_share_canonical_delivery AS
SELECT DISTINCT ON (
    destination,tenant_id,order_id,business_version
)
    delivery_id,destination,tenant_id,order_id,
    business_version,contract_version,customer_id,
    amount_vnd,received_at
FROM dq_share_delivery
ORDER BY
    destination,tenant_id,order_id,business_version,
    received_at,delivery_id;
~~~

**Lưu ý:** Đây chỉ là phép chọn đại diện cho **idempotent retry đã xác minh**, không phải quyết định dùng first-write-wins cho mọi correction. Một correction hợp lệ cần version, causal ID và rule reconciliation riêng.

## 13. PostgreSQL: đối soát expected vs actual theo từng recipient

### 13.1. Không dùng INNER JOIN làm mất expected keys

~~~sql
CREATE TEMP VIEW dq_share_reconciliation AS
SELECT
    e.destination,e.contract_version,
    e.tenant_id,e.order_id,e.business_version,
    e.source_snapshot_id,e.source_customer_id,
    e.source_amount_vnd,e.published_at,
    e.sla_minutes,e.requires_customer_id,
    e.requires_source_amount_match,
    e.control_owner,
    a.delivery_id,
    a.customer_id AS received_customer_id,
    a.amount_vnd AS received_amount_vnd,
    a.received_at,
    (a.delivery_id IS NOT NULL) AS delivered,
    (
      a.delivery_id IS NOT NULL
      AND a.received_at<=
        e.published_at +
        e.sla_minutes*INTERVAL '1 minute'
    ) AS on_time
FROM dq_share_expected AS e
LEFT JOIN dq_share_canonical_delivery AS a
  ON a.destination=e.destination
 AND a.tenant_id=e.tenant_id
 AND a.order_id=e.order_id
 AND a.business_version=e.business_version
 AND a.contract_version=e.contract_version;
~~~

`LEFT JOIN` bắt đầu từ **approved delivery obligations** để các keys bị mất **vẫn có row** trong view. Một `INNER JOIN` chỉ cho 34 bản đã nhận, không hiển thị CRM O012 hay ANALYTICS O010, khiến delivery health trông đủ.

### 13.2. Báo cáo coverage và freshness theo destination

~~~sql
SELECT
    destination,
    COUNT(*) AS expected_pairs,
    COUNT(*) FILTER (
      WHERE delivered
    ) AS observed_pairs,
    COUNT(*) FILTER (
      WHERE NOT delivered
    ) AS missing_pairs,
    COUNT(*) FILTER (
      WHERE on_time
    ) AS on_time_pairs,
    COUNT(*) FILTER (
      WHERE delivered AND NOT on_time
    ) AS late_pairs,
    ROUND(
      100.0*COUNT(*) FILTER (
        WHERE delivered
      )/NULLIF(COUNT(*),0),2
    ) AS delivery_coverage_pct,
    ROUND(
      100.0*COUNT(*) FILTER (
        WHERE on_time
      )/NULLIF(COUNT(*),0),2
    ) AS on_time_across_expected_pct
FROM dq_share_reconciliation
GROUP BY destination
ORDER BY destination;
~~~

Kết quả:

| Destination | Expected | Observed | Missing | On time | Late | Coverage | On-time/expected |
|---|---:|---:|---:|---:|---:|---:|---:|
| ANALYTICS | 12 | 11 | 1 | 10 | 1 | 91,67% | 83,33% |
| BILLING | 12 | 12 | 0 | 12 | 0 | 100% | 100% |
| CRM | 12 | 11 | 1 | 11 | 0 | 91,67% | 91,67% |

Cộng toàn bộ **expected=36, observed=34, missing=2, on-time=33, late=1**. Trên hệ thực, delivery deadline phải dựa vào event/source publication policy và đồng hồ đáng tin; một message được publish muộn từ producer có trách nhiệm khác với message publish đúng hạn nhưng broker xử lý chậm.

### 13.3. Liệt kê đúng hai keys không có receipt

~~~sql
SELECT
    destination,tenant_id,order_id,business_version,
    source_snapshot_id
FROM dq_share_reconciliation
WHERE NOT delivered
ORDER BY destination,order_id;
~~~

Kết quả:

~~~text
ANALYTICS  T1  O010  1  ORD-20261209-CLOSED
CRM        T1  O012  1  ORD-20261209-CLOSED
~~~

Đây là **missing at observed cutoff**, dựa trên manifest và trạng thái của fixture. Nếu source window còn mở, kết quả phải có nhãn **PROVISIONAL**; khi event đến sau SLA, lưu history missing-at-cutoff và chuyển sang late-arrival correction version nếu phù hợp.

### 13.4. Kiểm unexpected deliveries bên ngoài manifest

~~~sql
SELECT
    a.destination,a.tenant_id,a.order_id,
    a.business_version,a.contract_version
FROM dq_share_canonical_delivery AS a
LEFT JOIN dq_share_expected AS e
  ON e.destination=a.destination
 AND e.tenant_id=a.tenant_id
 AND e.order_id=a.order_id
 AND e.business_version=a.business_version
 AND e.contract_version=a.contract_version
WHERE e.order_id IS NULL;
~~~

Fixture trả **0 rows**. Trong production, unexpected delivery có thể là sai tenant, replay lạc scope, schema/contract cũ hoặc consumer đăng ký ngoài thời hiệu lực. Không đưa tự động những raw lạ này vào denominator của KPI đã duyệt.


## 14. PostgreSQL: kiểm chất lượng nội dung và sự thay đổi ở từng ranh giới

Một delivery nhận đủ và đúng hạn **vẫn có thể sai nghiệp vụ**. Cần kiểm **bảo toàn semantics** và điều kiện riêng của từng consumer.

### 14.1. Quy tắc nội dung gắn với consumer contract

~~~sql
SELECT
    destination,
    COUNT(*) FILTER (WHERE delivered)
      AS observed_pairs,
    COUNT(*) FILTER (
      WHERE delivered
        AND requires_customer_id
        AND NULLIF(btrim(received_customer_id),'')
            IS NULL
    ) AS missing_required_customer_ids,
    COUNT(*) FILTER (
      WHERE delivered
        AND requires_source_amount_match
        AND received_amount_vnd
            IS DISTINCT FROM source_amount_vnd
    ) AS amount_mismatches,
    SUM(
      received_amount_vnd - source_amount_vnd
    ) FILTER (
      WHERE delivered
        AND requires_source_amount_match
        AND received_amount_vnd
            IS DISTINCT FROM source_amount_vnd
    ) AS mismatched_amount_delta_vnd
FROM dq_share_reconciliation
GROUP BY destination
ORDER BY destination;
~~~

Kết quả:

| Destination | Observed | Missing required Customer ID | Amount mismatches | Delta mismatch VND |
|---|---:|---:|---:|---:|
| ANALYTICS | 11 | 0 (không required theo demo) | 0 (không required) | NULL |
| BILLING | 12 | 0 (không required) | **1** | **+20.000** |
| CRM | 11 | **1** | 0 (không required) | NULL |

**0 trong cột không required** chỉ có nghĩa **không áp kiểm ấy theo consumer contract**, không chứng minh field dữ liệu của hệ ấy chắc chắn đúng. Trên dashboard nên hiển thị `NOT_APPLICABLE`, thay vì cho 0 lỗi thành 100% chất lượng của trường không được kiểm.

### 14.2. Đối chiếu dữ liệu nguồn với payload đã nhận

~~~sql
SELECT
    destination,order_id,
    source_customer_id,received_customer_id,
    source_amount_vnd,received_amount_vnd,
    received_amount_vnd-source_amount_vnd
        AS amount_delta_vnd
FROM dq_share_reconciliation
WHERE delivered
  AND (
    received_customer_id IS DISTINCT
        FROM source_customer_id
    OR received_amount_vnd IS DISTINCT
        FROM source_amount_vnd
  )
ORDER BY destination,order_id;
~~~

Kỳ vọng một hàng:

~~~text
BILLING O007 C007 C007 100000 120000 +20000
~~~

Query xác nhận **khác biệt xuất hiện giữa snapshot nguồn và payload đã nhận**; chưa cho biết **chính xác hop nào** nếu đường từ nguồn đến consumer có nhiều tầng biến đổi. Muốn gán root-cause cho BILLING adapter cần trace, build/config hash và phép replay xác nhận adapter tạo sai số.

### 14.3. Chỉ rõ lỗi nội dung có mặt từ nguồn

~~~sql
SELECT
    s.order_id,s.customer_id,
    r.destination,r.received_customer_id
FROM dq_share_source AS s
JOIN dq_share_reconciliation AS r
  ON r.tenant_id=s.tenant_id
 AND r.order_id=s.order_id
 AND r.business_version=s.business_version
WHERE s.customer_id IS NULL
  AND r.delivered
ORDER BY s.order_id,r.destination;
~~~

Fixture trả ba destinations của **O004**, đều giữ `customer_id=NULL`. Đó là **evidence của lỗi đã có trước khi chia sẻ**. Hợp đồng CRM bắt buộc nonblank nên CRM có finding acceptance; BILLING và ANALYTICS vẫn cần tuân thủ chính sách hiển thị/ẩn dữ liệu nhưng không bị tự gán cùng một outcome FAIL CRM.

### 14.4. Không gộp mọi tình trạng thành một nhãn FAIL

~~~sql
CREATE TEMP VIEW dq_share_health_flags AS
SELECT
    r.*,
    (
      r.delivered
      AND r.requires_customer_id
      AND NULLIF(btrim(r.received_customer_id),'')
          IS NULL
    ) AS consumer_required_field_missing,
    (
      r.delivered
      AND r.requires_source_amount_match
      AND r.received_amount_vnd
          IS DISTINCT FROM r.source_amount_vnd
    ) AS consumer_amount_mismatch,
    (r.delivered AND NOT r.on_time)
        AS consumer_delivery_late,
    (NOT r.delivered) AS consumer_delivery_missing
FROM dq_share_reconciliation AS r;
~~~

~~~sql
SELECT
    destination,order_id,
    consumer_delivery_missing,
    consumer_delivery_late,
    consumer_required_field_missing,
    consumer_amount_mismatch
FROM dq_share_health_flags
WHERE consumer_delivery_missing
   OR consumer_delivery_late
   OR consumer_required_field_missing
   OR consumer_amount_mismatch
ORDER BY destination,order_id;
~~~

Các findings chính là: ANALYTICS O010 missing, ANALYTICS O011 late, BILLING O007 mismatch, CRM O004 missing required field và CRM O012 missing. **CRM O008 duplicate** xuất hiện ở kiểm `dq_share_delivery` riêng, vì đã được khử trùng trong canonical reconciliation.

Không dùng một `CASE` ưu tiên duy nhất nếu một pair có nhiều lỗi đồng thời: nó có thể che lỗi nghiêm trọng phía sau. Nên giữ **multi-flag evidence** rồi ánh xạ sang severity, owner và control-specific incident categories.

## 15. PostgreSQL: chỉ số tổng, control gates và assertions

### 15.1. Tổng kết giao nhận trên expected universe

~~~sql
SELECT
    COUNT(*) AS expected_pairs,
    COUNT(*) FILTER (WHERE delivered)
      AS observed_pairs,
    COUNT(*) FILTER (WHERE NOT delivered)
      AS missing_pairs,
    COUNT(*) FILTER (WHERE on_time)
      AS ontime_pairs,
    COUNT(*) FILTER (
      WHERE delivered AND NOT on_time
    ) AS late_pairs,
    ROUND(
      100.0*COUNT(*) FILTER (
        WHERE delivered
      )/NULLIF(COUNT(*),0),2
    ) AS coverage_pct,
    ROUND(
      100.0*COUNT(*) FILTER (
        WHERE on_time
      )/NULLIF(COUNT(*),0),2
    ) AS ontime_expected_pct,
    ROUND(
      100.0*COUNT(*) FILTER (
        WHERE on_time
      )/NULLIF(
        COUNT(*) FILTER (
          WHERE delivered
        ),0
      ),2
    ) AS ontime_delivered_pct
FROM dq_share_reconciliation;
~~~

~~~text
expected_pairs=36
observed_pairs=34
missing_pairs=2
ontime_pairs=33
late_pairs=1
coverage_pct=94.44
ontime_expected_pct=91.67
ontime_delivered_pct=97.06
~~~

### 15.2. Kiểm logic key-set, đúng kỳ và đúng hợp đồng

~~~sql
SELECT
    destination,tenant_id,order_id,business_version,
    COUNT(*) AS pair_rows
FROM dq_share_reconciliation
GROUP BY destination,tenant_id,order_id,business_version
HAVING COUNT(*)<>1;
~~~

Kỳ vọng **0 rows**. Một expected logical pair phải xuất hiện đúng một lần trong reconciliation view, dù raw attempts của nó là 0, 1 hay nhiều. Production còn phải kiểm **cặp keys nằm trong approved snapshot/version và unique keys của source manifest**.

~~~sql
SELECT
    r.destination,r.order_id,
    r.contract_version,a.contract_version
        AS actual_contract_version
FROM dq_share_reconciliation AS r
JOIN dq_share_canonical_delivery AS a
  ON a.delivery_id=r.delivery_id
WHERE a.contract_version<>r.contract_version;
~~~

Fixture **0 rows**. Đây là kiểm soát minh họa; **vì view reconciliation đã match theo contract version**, một receipt ở contract version sai có thể xuất hiện như **missing expected + unexpected actual** thay vì mismatch trực tiếp. Vì thế phải chạy thêm query unexpected deliveries mục 13.4 để không bỏ sót drift.

### 15.3. Một assertion chạy trên golden fixture

~~~sql
DO $audit$
DECLARE
    e INTEGER;
    o INTEGER;
    m INTEGER;
    t INTEGER;
    l INTEGER;
    raw_n INTEGER;
BEGIN
    SELECT
      COUNT(*),
      COUNT(*) FILTER (WHERE delivered),
      COUNT(*) FILTER (WHERE NOT delivered),
      COUNT(*) FILTER (WHERE on_time),
      COUNT(*) FILTER (
        WHERE delivered AND NOT on_time
      )
    INTO e,o,m,t,l
    FROM dq_share_reconciliation;

    SELECT COUNT(*) INTO raw_n
    FROM dq_share_delivery;

    IF e<>36 OR o<>34 OR m<>2
       OR t<>33 OR l<>1 OR raw_n<>35 THEN
        RAISE EXCEPTION
          'Sharing control regression: expected 36/34/2/33/1/35, got %/%/%/%/%/%',
          e,o,m,t,l,raw_n;
    END IF;
END
$audit$;
~~~

Đây là **test trên fixture cố định**, không phải query phải dùng hằng số 36 cho production. Trong thực tế, expected count/keys phải lấy từ **source manifest + effective subscription contract registry**, rồi so bộ actual receipts đã commit, đầy đủ timezone và snapshot.

### 15.4. Lưu hiện trạng incident thay vì đổ trách nhiệm tự động

Một audit ledger tối thiểu (schema minh họa):

~~~sql
CREATE TEMP TABLE dq_share_incident (
    incident_id TEXT PRIMARY KEY,
    destination TEXT,
    order_id TEXT NOT NULL,
    issue_type TEXT NOT NULL,
    evidence_ref TEXT NOT NULL,
    root_cause_hypothesis TEXT,
    root_cause_status TEXT NOT NULL CHECK (
      root_cause_status IN (
        'OBSERVED','UNDER_INVESTIGATION',
        'REPRODUCED','VERIFIED','UNRESOLVED'
      )
    ),
    incident_coordinator TEXT NOT NULL,
    responsible_control_owner TEXT NOT NULL,
    business_approval_owner TEXT,
    resolution_state TEXT NOT NULL,
    opened_at TIMESTAMPTZ NOT NULL
);
~~~

Có thể ghi ví dụ:

~~~sql
INSERT INTO dq_share_incident VALUES
(
 'INC-CRM-O012','CRM','O012',
 'MISSING_DELIVERY',
 'manifest:ORD-20261209-CLOSED;receipt:none',
 'Suspected route filter',
 'UNDER_INVESTIGATION',
 'DataPlatformOnCall',
 'IntegrationDeliveryOwner',
 'CRMDataOwner',
 'OPEN',
 TIMESTAMPTZ '2026-12-09 09:07:00+07'
);
~~~

**Tên owner ở đây là ví dụ.** Không cho script suy ra **`VERIFIED`** chỉ vì không có receipt: đó là một observation. Cần thêm outbox/broker/consumer logs, reproduction hoặc evidence tương đương trước khi gán nguyên nhân đã được xác minh.

## 16. Metric contracts cho trách nhiệm giao nhận

Các chỉ số cần version hóa có thể gồm:

| Metric ID minh họa | Định nghĩa | Control owner |
|---|---|---|
| `expected_delivery_coverage_v1` | Unique delivered expected pairs / all expected pairs at cutoff | Integration + consumer reconciliation |
| `ontime_across_expected_v1` | Delivered by deadline / all expected pairs | Delivery platform |
| `ontime_given_delivered_v1` | Received by deadline / unique pairs with receipts | Delivery platform |
| `duplicate_attempt_extra_rate_v1` | Extra raw attempts / raw attempts | Transport telemetry |
| `consumer_customer_nonblank_v1` | CRM received nonblank / CRM received eligible unique pairs | CRM gate + source contract |
| `billing_amount_source_match_v1` | BILLING exact amount matches / comparable receipts | Adapter + Billing gate |
| `consumer_acceptance_coverage_v1` | Accepted-or-quarantined with evidence / unique received | Consumer owner |
| `correction_delivery_coverage_v1` | Required correction ACKs / correction expected subscribers | Publication/replay owner |
| `source_quality_defects_v1` | Source records violating source rule / source eligible records | Producer |
| `sharing_alert_delivery_v1` | Delivered synthetic incident alerts / expected alert probes | Monitoring/incident platform |

**Một metric không tự trả lời “ai có lỗi”.** `billing_amount_source_match=91,67%` chỉ cho biết có một sai lệch so nguồn trong 12 receipts. Attribution cần lineage, mapping rule, actual authority và evidence của từng hop.

### 16.1. Tập trung vào KPI dễ sai mẫu số

- 34/36 là **delivery coverage**, không phải 35/36 theo raw attempts.
- 33/34 là **conditional on-time**, không chứng minh 36/36 nhận đúng hạn.
- 10/11 là **CRM Customer ID present among delivered**; chưa bao gồm CRM O012 bị mất.
- 11/12 là **BILLING consistency with published amount**, không phải **financial accuracy**.
- Một consumer optional field không có quyền báo **100% validity** cho field ấy vì không áp rule.
- Khi denominator bằng 0, dùng **N/A/NO_ELIGIBLE_PAIRS**, không mặc định 100%.
- Khi source manifest chưa chốt hoặc checker/receiver ledger unhealthy, trạng thái metric là **PROVISIONAL/UNKNOWN**, không phải FINAL.

### 16.2. Quy tắc nâng mức severity

Ở dữ liệu tài chính, **một amount mutation** có thể đòi hỏi **HOLD/SEV cao** dù chỉ 1/12 records. Một duplicate raw attempt có thể chỉ là **INFO** nếu consumer được chứng minh idempotent. Sử dụng **risk to downstream decision**, không xếp hạng chỉ bằng tần suất. Severity là quyết định của approved data sharing contract, không phải giá trị ngẫu nhiên hardcode trong SQL.


## 17. Java 17: kiểm toán từng destination theo hợp đồng chia sẻ

Ví dụ `SharingResponsibilityDemo.java` sử dụng **Java 17/JDK chuẩn**, không cần package ngoài. Nó mô phỏng đúng dữ liệu của các câu PostgreSQL: 12 source orders, 3 subscribers, 2 missing pairs, 1 duplicate attempt, 1 delivery late, 1 thiếu Customer ID tại nguồn và 1 BILLING amount mutation.

Những thuộc tính quan trọng:

- `Source` là **published source snapshot** đã được pin. Trong hệ thật, bằng chứng này phải đến từ nguồn đã ký/đóng manifest, không tự tổng hợp từ consumer.
- `Delivery` là raw receipt. Có thể có nhiều attempts cho một logical key, nhưng chỉ một bản canonical khi retry **đúng cùng payload**.
- Thời hạn giao tính từ **source publishedAt**, không từ thời gian event được phát hiện tại dashboard.
- `Summary` tách **expected, raw, observed, missing, duplicate, on time, late, contract content failures**.
- Assertions chỉ dùng để chứng minh fixture không bị đổi tình cờ; không tuyên bố test runner đã chạy trong STEP 4.

### 17.1. Mã nguồn Java 17

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public final class SharingResponsibilityDemo {

    static final Instant PUBLISHED_AT =
        Instant.parse("2026-12-09T02:00:30Z");

    static final Instant NORMAL_RECEIVED_AT =
        Instant.parse("2026-12-09T02:02:00Z");

    static final Instant LATE_RECEIVED_AT =
        Instant.parse("2026-12-09T02:08:00Z");

    static final Duration DELIVERY_SLA =
        Duration.ofMinutes(5);

    static final List<String> DESTINATIONS =
        List.of("CRM","BILLING","ANALYTICS");

    record Source(
        String orderId,
        String customerId,
        long amountVnd,
        Instant publishedAt
    ) {}

    record Delivery(
        String destination,
        String orderId,
        String customerId,
        long amountVnd,
        Instant receivedAt
    ) {}

    record Pair(String destination,String orderId) {}

    record Summary(
        String destination,
        int expected,
        int rawRows,
        int observed,
        int missing,
        int duplicateExtraRows,
        int onTime,
        int late,
        int missingRequiredCustomer,
        int amountMismatches,
        long amountDeltaVnd
    ) {}

    static List<Source> sourceManifest() {
        List<Source> sources = new ArrayList<>();

        for (int i=1; i<=12; i++) {
            String orderId = String.format(
                Locale.ROOT,"O%03d",i);
            String customerId = i==4
                ? null
                : String.format(Locale.ROOT,"C%03d",i);

            sources.add(new Source(
                orderId,customerId,100000L,PUBLISHED_AT
            ));
        }

        return List.copyOf(sources);
    }

    static List<Delivery> deliveredEvents(
        List<Source> sources
    ) {
        List<Delivery> deliveries = new ArrayList<>();

        for (String destination : DESTINATIONS) {
            for (Source source : sources) {
                String id = source.orderId();

                if ("CRM".equals(destination)
                    && "O012".equals(id)) {
                    continue; // Missing route to CRM.
                }
                if ("ANALYTICS".equals(destination)
                    && "O010".equals(id)) {
                    continue; // Missing route to ANALYTICS.
                }

                long deliveredAmount =
                    "BILLING".equals(destination)
                    && "O007".equals(id)
                    ? 120000L
                    : source.amountVnd();

                Instant receivedAt =
                    "ANALYTICS".equals(destination)
                    && "O011".equals(id)
                    ? LATE_RECEIVED_AT
                    : NORMAL_RECEIVED_AT;

                Delivery first = new Delivery(
                    destination,
                    id,
                    source.customerId(),
                    deliveredAmount,
                    receivedAt
                );
                deliveries.add(first);

                if ("CRM".equals(destination)
                    && "O008".equals(id)) {
                    // Same payload delivered again.
                    deliveries.add(first);
                }
            }
        }

        return List.copyOf(deliveries);
    }

    static Map<String,Source> sourceIndex(
        List<Source> sources
    ) {
        Map<String,Source> indexed = new LinkedHashMap<>();

        for (Source source : sources) {
            if (indexed.putIfAbsent(
                source.orderId(),source
            )!=null) {
                throw new IllegalArgumentException(
                    "Duplicate source manifest key: "
                    +source.orderId());
            }
        }
        return indexed;
    }

    static Map<Pair,List<Delivery>> deliveryIndex(
        List<Delivery> raw,
        Map<String,Source> sourceById
    ) {
        Map<Pair,List<Delivery>> grouped =
            new HashMap<>();

        for (Delivery d : raw) {
            if (!DESTINATIONS.contains(d.destination())) {
                throw new IllegalArgumentException(
                    "Unexpected subscriber: "
                    +d.destination());
            }
            if (!sourceById.containsKey(d.orderId())) {
                throw new IllegalArgumentException(
                    "Unexpected source key: "
                    +d.orderId());
            }
            grouped.computeIfAbsent(
                new Pair(d.destination(),d.orderId()),
                key -> new ArrayList<>()
            ).add(d);
        }

        return grouped;
    }

    static Summary audit(
        String destination,
        List<Source> sources,
        Map<Pair,List<Delivery>> grouped
    ) {
        int observed=0;
        int missing=0;
        int rawRows=0;
        int duplicateExtra=0;
        int onTime=0;
        int late=0;
        int missingCustomer=0;
        int amountMismatches=0;
        long amountDelta=0;

        for (Source source : sources) {
            Pair key = new Pair(
                destination,source.orderId());
            List<Delivery> receipts = grouped.get(key);

            if (receipts==null || receipts.isEmpty()) {
                missing++;
                continue;
            }

            observed++;
            rawRows += receipts.size();
            duplicateExtra += receipts.size()-1;

            // Fixture uses identical same-key retry.
            // Production must compare full canonical hashes
            // and allow explicit versioned corrections.
            Delivery canonical = receipts.get(0);

            for (Delivery receipt : receipts) {
                if (!Objects.equals(
                        canonical.customerId(),
                        receipt.customerId())
                    || canonical.amountVnd()
                        !=receipt.amountVnd()) {
                    throw new IllegalStateException(
                        "Conflicting duplicate: "+key);
                }
                if (receipt.receivedAt().isBefore(
                        canonical.receivedAt())) {
                    canonical=receipt;
                }
            }

            if (!canonical.receivedAt().isAfter(
                source.publishedAt().plus(DELIVERY_SLA)
            )) {
                onTime++;
            } else {
                late++;
            }

            if ("CRM".equals(destination)
                && (canonical.customerId()==null
                    || canonical.customerId()
                        .trim().isEmpty())) {
                missingCustomer++;
            }

            if ("BILLING".equals(destination)
                && canonical.amountVnd()
                    !=source.amountVnd()) {
                amountMismatches++;
                amountDelta=Math.addExact(
                    amountDelta,
                    Math.subtractExact(
                        canonical.amountVnd(),
                        source.amountVnd()
                    )
                );
            }
        }

        return new Summary(
            destination,
            sources.size(),
            rawRows,
            observed,
            missing,
            duplicateExtra,
            onTime,
            late,
            missingCustomer,
            amountMismatches,
            amountDelta
        );
    }

    static String pct(int numerator,int denominator) {
        if (denominator==0) return "N/A";

        return BigDecimal.valueOf(numerator)
            .multiply(BigDecimal.valueOf(100))
            .divide(
                BigDecimal.valueOf(denominator),
                2,
                RoundingMode.HALF_UP
            )
            .toPlainString()+"%";
    }

    static void assertCount(
        long actual,long expected,String label
    ) {
        if (actual!=expected) {
            throw new AssertionError(
                label+" expected="+expected
                +" actual="+actual);
        }
    }

    static void print(Summary s) {
        System.out.printf(Locale.ROOT,
            "%s expected=%d raw=%d observed=%d "+
            "missing=%d duplicate_extra=%d "+
            "on_time=%d late=%d "+
            "missing_customer=%d amount_mismatch=%d "+
            "amount_delta_vnd=%d%n",
            s.destination(),
            s.expected(),
            s.rawRows(),
            s.observed(),
            s.missing(),
            s.duplicateExtraRows(),
            s.onTime(),
            s.late(),
            s.missingRequiredCustomer(),
            s.amountMismatches(),
            s.amountDeltaVnd());
    }

    public static void main(String[] args) {
        List<Source> source = sourceManifest();
        List<Delivery> raw = deliveredEvents(source);

        Map<String,Source> sourceById =
            sourceIndex(source);

        Map<Pair,List<Delivery>> grouped =
            deliveryIndex(raw,sourceById);

        Summary crm = audit("CRM",source,grouped);
        Summary billing = audit("BILLING",source,grouped);
        Summary analytics = audit(
            "ANALYTICS",source,grouped);

        print(crm);
        print(billing);
        print(analytics);

        int expected =
            crm.expected()+billing.expected()
            +analytics.expected();
        int rawCount =
            crm.rawRows()+billing.rawRows()
            +analytics.rawRows();
        int observed =
            crm.observed()+billing.observed()
            +analytics.observed();
        int missing =
            crm.missing()+billing.missing()
            +analytics.missing();
        int duplicateExtra =
            crm.duplicateExtraRows()
            +billing.duplicateExtraRows()
            +analytics.duplicateExtraRows();
        int onTime =
            crm.onTime()+billing.onTime()
            +analytics.onTime();
        int late =
            crm.late()+billing.late()
            +analytics.late();

        int sourceMissingCustomer=0;
        for (Source s : source) {
            if (s.customerId()==null
                || s.customerId().trim().isEmpty()) {
                sourceMissingCustomer++;
            }
        }

        assertCount(source.size(),12,"source manifest");
        assertCount(raw.size(),35,"raw delivery rows");
        assertCount(expected,36,"expected pairs");
        assertCount(rawCount,35,"raw by subscriber");
        assertCount(observed,34,"unique delivered");
        assertCount(missing,2,"missing pairs");
        assertCount(duplicateExtra,1,"duplicate extra");
        assertCount(onTime,33,"on-time pairs");
        assertCount(late,1,"late delivered pairs");

        assertCount(crm.observed(),11,"CRM observed");
        assertCount(crm.missing(),1,"CRM missing");
        assertCount(crm.missingRequiredCustomer(),1,
                    "CRM missing Customer ID");
        assertCount(billing.observed(),12,
                    "BILLING observed");
        assertCount(billing.amountMismatches(),1,
                    "BILLING amount mismatch");
        assertCount(billing.amountDeltaVnd(),20000,
                    "BILLING amount delta");
        assertCount(analytics.observed(),11,
                    "ANALYTICS observed");
        assertCount(analytics.late(),1,
                    "ANALYTICS late");
        assertCount(sourceMissingCustomer,1,
                    "source missing Customer ID");

        System.out.printf(Locale.ROOT,
            "TOTAL expected=%d raw=%d observed=%d "+
            "missing=%d duplicate_extra=%d "+
            "on_time=%d late=%d%n",
            expected,rawCount,observed,
            missing,duplicateExtra,onTime,late);

        System.out.printf(Locale.ROOT,
            "delivery_coverage=%d/%d=%s "+
            "ontime_delivered=%d/%d=%s "+
            "ontime_expected=%d/%d=%s%n",
            observed,expected,pct(observed,expected),
            onTime,observed,pct(onTime,observed),
            onTime,expected,pct(onTime,expected));

        System.out.printf(Locale.ROOT,
            "producer_missing_customer=%d "+
            "billing_amount_delta_vnd=%d%n",
            sourceMissingCustomer,
            billing.amountDeltaVnd());
    }
}
~~~

### 17.2. Đầu ra kỳ vọng

~~~text
CRM expected=12 raw=12 observed=11 missing=1 duplicate_extra=1 on_time=11 late=0 missing_customer=1 amount_mismatch=0 amount_delta_vnd=0
BILLING expected=12 raw=12 observed=12 missing=0 duplicate_extra=0 on_time=12 late=0 missing_customer=0 amount_mismatch=1 amount_delta_vnd=20000
ANALYTICS expected=12 raw=11 observed=11 missing=1 duplicate_extra=0 on_time=10 late=1 missing_customer=0 amount_mismatch=0 amount_delta_vnd=0
TOTAL expected=36 raw=35 observed=34 missing=2 duplicate_extra=1 on_time=33 late=1
delivery_coverage=34/36=94.44% ontime_delivered=33/34=97.06% ontime_expected=33/36=91.67%
producer_missing_customer=1 billing_amount_delta_vnd=20000
~~~

### 17.3. Giới hạn của chương trình mẫu

- Java không đọc broker/consumer thật; nguồn và receipts được **tạo nhân tạo**, không phải bằng chứng của một incident.
- `Source` là nguồn so **payload consistency**, không phải accuracy authority cho tiền thực thu.
- Hai receipts của O008 được coi idempotent vì **cùng fields được mô hình hóa**. Production cần **payload hash, source event identity, schema/build version**, kiểm idempotency và downstream side effects.
- Mã xử lý cùng một source snapshot và mỗi destination nhận toàn bộ source orders; với đăng ký theo bộ lọc hợp lệ, expected pairs phải được tạo từ **approved subscription applicability manifest**.
- Khi producer publish muộn, đồng hồ hệ nhận sai hoặc consumer chỉ ACK chứ chưa commit, cần đo riêng **source publish SLA, clock integrity, consumer durable commit và processing completion**.
- `trim()` xử lý ví dụ ASCII; Unicode normalization của Customer ID phải có policy chung nếu áp trên dữ liệu đa ngôn ngữ.
- Phần trăm dùng `BigDecimal` để hiển thị, tiền VND dùng `long` và `Math.*Exact` chống overflow; số tiền có phần thập phân/currency khác cần decimal/rounding contract.
- Không dùng self-generated “golden expected” từ cùng code bị kiểm để chứng minh source data thật đúng. Trong production phải đọc evidence độc lập và so với rule contract đã duyệt.
- Không chạy mã Java hay SQL trong bước soạn Markdown này; QA chuyên môn và kiểm thử thuộc công đoạn tiếp theo.

## 18. Trách nhiệm về semantics khi consumer biến đổi dữ liệu

Lỗi không chỉ là thiếu delivery hoặc sai byte. Một adapter có thể thay đổi *ý nghĩa* mà dữ liệu vẫn qua schema validator:

| Biến đổi | Rủi ro | Nghĩa vụ |
|---|---|---|
| `amount_vnd` × 1000 | Nhầm đơn vị VND/nghìn đồng | Bảo toàn units, golden amount test |
| `customer_id` đổi namespace | JOIN nhầm người | Mapping registry theo scope/as-of |
| `NULL` → `''` hoặc `'UNKNOWN'` | Che completeness defect | Giữ null semantics và provenance |
| Enum status đổi `PAID` → `COMPLETED` | Gộp trạng thái không tương đương | Reviewed code mapping |
| Timestamp cắt offset | Sai business date/SLA | Event-time/timezone contract |
| JSON array chỉ lấy phần tử đầu | Mất child data | Hierarchical grain/path coverage |
| Tính lại amount bỏ discount | Sai tổng tiền | Independent contract computation |
| Lọc records FAIL trước aggregate | Làm quality KPI “đẹp” giả | Raw manifest vs canonical reconcile |
| Dùng reference mới chấm lịch sử | Accuracy/ref integrity sai thời kỳ | Valid-time snapshot |
| Dedupe theo customer thay vì order | Mất nhiều đơn của một khách | Logical entity key đúng |
| Masking PII không theo quy tắc | Dữ liệu không còn dùng được hoặc bị lộ | Security approval, purpose limits |

**Không phải mọi thay đổi payload đều là lỗi.** Một số phép biến đổi (tokenization, schema mapping, currency conversion được phê duyệt) là hợp lệ nếu contract nêu rõ **semantic equivalence, unit, mapping version, access rights và evidence**. Quy trách nhiệm sai khi so byte-to-byte một trường được phép chuyển đổi theo policy; cần xác định **giá trị chuẩn hóa hoặc hậu điều kiện** tương đương, không suy lỗi từ raw bytes khác nhau.

### 18.1. Source quality và receiving quality không dùng chung một mẫu số

Nếu một source record sai được phát cho ba consumer, **source DQ count** có thể là một affected source entity, trong khi **consumer observation count** là ba impacted delivery pairs. Khi tổng hợp tổn thất, không nhân 3 để nói có ba nghiệp vụ nguồn sai.

Tương tự, nếu BILLING adapter tạo một amount mismatch, **BILLING quality** bị ảnh hưởng nhưng **source original quality** không phải vì thế sai. Có thể đo:

\[
\operatorname{SourceDefectRate}=
\frac{\#\mathrm{AffectedSourceKeys}}{\#\mathrm{EligibleSourceKeys}},
\]

\[
\operatorname{ConsumerContractFailureRate}_c=
\frac{\#\mathrm{FailedRequiredConsumerChecks}_c}
{\#\mathrm{EvaluatedApplicableChecks}_c}.
\]

Hai tỷ số có grain và denominator khác, không cộng phần trăm của chúng để ra “tổng lỗi data sharing”.

### 18.2. Trách nhiệm khi dữ liệu sai được phát hiện ở nhiều nơi

Nếu cả CRM và BILLING cùng nhìn thấy O004 NULL, không nên tạo hai tickets buộc producer sửa O004 hai lần mà không có correlation. Nên có:

- Một **source defect incident** ở logical source entity/version với owner sửa gốc.
- Nhiều **affected consumer records** liên kết source incident, mỗi nơi có gate/impact riêng.
- Một **correction event** có ID, version và danh sách consumer cần nhận.
- Mỗi consumer ACK và revalidate sau correction theo hợp đồng.
- Hàng đợi còn thiếu hoặc failed consumers tiếp tục mở cho tới khi có chứng cứ hoàn tất.


## 19. Runbook: xử lý sự cố khi nhiều consumer cùng bị ảnh hưởng

Một cảnh báo `DATA_SHARE_CONTRACT_BREACH` cần dẫn tới **khôi phục, revalidate và xác nhận từng consumer**, không chỉ yêu cầu “nguồn gửi lại toàn bộ”.

### 19.1. Quy trình theo bằng chứng và trách nhiệm

| Bước | Việc thực hiện | Bên chịu trách nhiệm | Chứng cứ cần giữ |
|---|---|---|---|
| **1. Nhận diện** | Xác nhận dataset/source/tenant/date/snapshot/destination | DQ/on-call | Alert, first_seen, contract |
| **2. Khóa phạm vi** | Lấy source manifest và subscription effective | Source + platform | Source close, expected keys |
| **3. Bảo toàn dữ liệu** | Pin raw/outbox, receipts, adapter config, business actions | Các hệ liên quan | Hash, offsets, builds, timestamps |
| **4. Phân loại** | Missing, late, duplicate, mutated, invalid, rule bug | DQ/control owner | Findings theo key |
| **5. Định vị hop** | Tìm hop đầu tiên đầu ra sai/thiếu commit | Source/platform/consumer | Route trace, checkpoint, DLQ |
| **6. Giới hạn tác động** | Hold billing, quarantine CRM, báo cáo provisional | Consumer business owner | Approval, affected scope |
| **7. Sửa gốc** | Producer correction, route fix, adapter rollback, dedup fix | Root-cause control owner | Change ID, reviewer, tests |
| **8. Replay an toàn** | Idempotent redelivery theo source key/version | Platform + consumer | Replay ID, receipts |
| **9. Revalidate** | Chạy đúng consumer rules và snapshot | Consumer/DQ owner | PASS/FAIL/UNKNOWN/coverage |
| **10. Đối soát downstream** | Kiểm hóa đơn, action, report, ACK | Consumer owners | Side-effect ledger, restatement |
| **11. Kết luận RCA** | Chốt root cause và control gaps | Incident lead + owners | Evidence/confidence |
| **12. Phòng tái phát** | Golden tests, monitor, contract version, owner review | Governance + engineers | CI và SLI |
| **13. Đóng** | Mọi impacted consumer có evidence hoàn tất hoặc exception duyệt | Business owner | Closure approval |

### 19.2. BILLING O007: xử lý sai lệch tiền

Vì payload BILLING bị đổi từ **100.000 thành 120.000 VND**:

1. **Hold** nghiệp vụ hóa đơn/settlement phụ thuộc O007 nếu policy rủi ro yêu cầu.
2. Giữ source snapshot, outbox, adapter input/output, transformer version, consumer receipt và mọi business action.
3. So với **nguồn có thẩm quyền về tiền thực thu**, không coi 20.000 VND discrepancy synthetic là loss đã xảy ra.
4. Replay cùng input qua adapter đang chạy để chứng minh hop sinh sai lệch.
5. Fix/rollback adapter, version hóa, tạo correction/replay có idempotency key.
6. BILLING xác nhận **một canonical order** và không sinh hóa đơn/charge trùng.
7. Nếu downstream đã dùng số tiền sai, đánh giá impact và sửa chứng từ/report với phê duyệt.
8. Đóng khi business state và receipt/revalidation đạt, không chỉ khi query số tiền về 100.000.

### 19.3. CRM O012 và ANALYTICS O010: missing deliveries

- Đối chiếu source manifest và outbox proof: source thực sự publish?
- Kiểm broker offset/partition, route version, subscription scope và cutoff.
- Kiểm inbox, DLQ, rejected payloads, consumer checkpoints.
- Nếu broker có event mà consumer không nhận, phân biệt **routing failure** và **consumer outage** bằng hop logs.
- Sửa điểm lỗi, phát lại **đúng hai missing pairs** hoặc replay scope được duyệt; không gửi mù cả 12 nếu có side effects.
- Xác nhận durable receipt, canonical key đúng, rule outcome và downstream processing.
- Nếu báo cáo cũ đã thiếu O010, quyết định historical restatement và publication version mới.

### 19.4. CRM O008: raw retry không luôn là lỗi

Hai receipts cùng logical key và same payload có thể là hành vi **at-least-once delivery** được phép. Kiểm:

- Hợp đồng at-least-once hay exactly-once business effect?
- Canonical consumer sink có unique key theo event/version không?
- Có hai email, hai API actions hoặc double charge do retry không?
- Consumer checkpoint và dedup state có sống qua restart/rebalance không?
- Dedup window có bao phủ replay muộn không?

Không tự coi retry là business duplicate nếu idempotency đạt, nhưng vẫn theo dõi attempt counts, chi phí và rủi ro.

## 20. Mục đích sử dụng, bảo mật và sự lan truyền khi sửa/xóa dữ liệu

Mỗi consumer có mục đích khác nhau, nên nghĩa vụ không dừng ở **receiving the bytes**.

### 20.1. Purpose limitation và minimization

1. Mục đích được phê duyệt phải có **consumer scope**, không áp một quyền cho mọi hệ.
2. Chỉ chia sẻ **fields cần thiết**; ANALYTICS không nên tự được quyền xem hồ sơ khách hàng chi tiết nếu chỉ cần aggregate.
3. Áp **role-/attribute-based access**, tránh ghi raw PII vào findings.
4. Quản lý **retention, correction/deletion propagation** theo policy và nghĩa vụ hiện hành.
5. Giữ danh sách downstream subscribers/third-party processors được phép.
6. Audit mục đích mới, geographic scope, role access và data export.
7. Cách ly synthetic canaries khỏi hóa đơn, tin nhắn, tài khoản thật.
8. RACI kỹ thuật **không thay thế** đánh giá pháp lý, quyền riêng tư hoặc hợp đồng xử lý dữ liệu nơi áp dụng.

### 20.2. Correction/deletion phải có ACK từ những nơi đã nhận

~~~text
source_entity_key
source_event_version
correction_or_deletion_id
reason_and_authority
affected_field_scope
source_effective_time
approved_downstream_recipients
expected_consumer_acknowledgments
consumer_processing_state
failed_or_delayed_propagation_list
revalidation_or_purge_evidence
closure_approval
~~~

Không tự xóa raw audit một cách tùy tiện. Retention và xóa phải tuân chính sách, quyền xử lý, yêu cầu kiểm toán và quy định liên quan; cần có approved decision và evidence về nơi đã thực hiện.

### 20.3. Technical delivery không tạo quyền dùng dữ liệu

BILLING có thể nhận một trường không cần để lập hóa đơn; sự có mặt của trường ấy không tự cấp quyền dùng vào mục đích khác. ANALYTICS có thể đánh giá **completeness** trên ID đã pseudonymize mà không cần deanonymize khách hàng. Governance phân biệt ba lớp: **delivery**, **authorization** và **approved business use**.


## 21. Change management khi một hệ nhận đổi hợp đồng

Một consumer đổi schema, required fields, mapping hoặc SLA có thể làm sự cố xuất hiện **dù producer không đổi record nào**.

| Thay đổi | Rủi ro | Kiểm soát cần |
|---|---|---|
| CRM đổi Customer ID optional → required | Dữ liệu trước đây accepted nay bị giữ | Consumer contract và rule version |
| BILLING đổi decimal scale | Số tiền sai hệ số | Golden money fixtures, dual-run |
| ANALYTICS đổi timezone | Cohort/KPI bị chuyển ngày | Metric/window definition version |
| Producer thêm enum trạng thái | Consumer parser reject hoặc map nhầm | Compatibility contract test |
| Route đổi destination/tenant filter | Missing expected keys | Subscription manifest version |
| Broker thay delivery semantics | Raw retry tăng, business effect trùng | Idempotency tests |
| Consumer đổi ID namespace | Sai JOIN, uniqueness | Mapping authority approval |
| Source đổi authoritative amount | Consistency/accuracy KPI thay đổi | Source-of-truth decision |
| Contract đổi event applicability | Expected 36 không còn đúng | New expected-pair manifest |

### 21.1. Tương thích schema không bảo đảm tương thích nghiệp vụ

Thêm một JSON field optional có thể không breaking về syntax nhưng có thể phá strict parser, tiết lộ PII hoặc làm đổi aggregations. Đổi precision tiền có thể vẫn parse được nhưng sai nghĩa.

Cần kiểm:

- **Syntactic:** field path/type/version.
- **Semantic:** unit, currency, enum, null/unknown, reference authority.
- **Operational:** rate, SLA, ordering, retry, DLQ, size/depth limits.
- **Authorization:** approved fields, purpose, retention, location.
- **Governance:** owner, rule/metric version, change approval, consumer migration.

**Consumer-driven contract tests** kiểm mỗi hệ nhận trước rollout. Không tự đổi nghĩa payload hoặc subscription mà giữ nguyên ID/version nếu thay đổi làm KPI không so được qua thời gian.

### 21.2. Release gate minh họa

~~~text
source_manifest_contract = APPROVED
subscription_versions = COMPATIBLE
schema_and_field_semantics = PASS
contract_golden_tests = PASS
producer_consumer_idempotency = PASS
canary_expected_delivery_coverage = COMPLETE
billing_amount_transform = VERIFIED
security_purpose_and_acl = APPROVED
correction_and_rollback = TESTED
dashboard_metric_versions = UPDATED
control_ownership_and_oncall = PUBLISHED
~~~

Đây là checklist ví dụ. Business risk owner quyết định đâu là hard gate và ngoại lệ nào được chấp thuận có thời hạn, không hardcode cùng một chặn cho mọi loại telemetry.

## 22. SLI/SLO theo đúng điểm chịu trách nhiệm

| SLI | Câu hỏi | Điểm sở hữu |
|---|---|---|
| Source required-field pass rate | Payload ban đầu đủ trường bắt buộc? | Producer |
| Source publish timeliness | Producer công bố đúng hạn nguồn? | Publisher |
| Expected recipient coverage | Subscribers có đủ approved keys? | Integration + consumer |
| End-to-end on-time delivery | Consumer commit đúng deadline? | Transport + consumer |
| Adapter semantic parity | Mapping/transform còn đúng? | Adapter owner |
| Consumer acceptance correctness | Invalid record được hold đúng policy? | Consumer |
| Idempotent business action | Retry có tạo side effect trùng? | Consumer business system |
| Correction ACK coverage | Bản sửa đến đủ các subscribers? | Replay owner + consumers |
| Reference readiness | Source chuẩn closed/exhaustive đúng time? | Reference owner |
| DQ self-monitor health | Bộ kiểm có chạy đầy đủ và đúng? | DQ/on-call |
| Incident response MTTA/MTTR | Có người nhận và xử lý đúng SLA? | Incident management |

### 22.1. Không dùng một SLO thay thế tất cả

Tổng **34/36=94,44%** có thể che việc consumer quan trọng nhất có lỗi. Nên giữ:

- Global expected-pair coverage, kèm sample size.
- Per-consumer coverage **CRM 11/12**, **BILLING 12/12**, **ANALYTICS 11/12**.
- Critical consumer gates, ví dụ BILLING amount mismatch cần điều tra dù delivery đủ.
- Missing identities chứ không chỉ số lượng.
- Timeliness từ source publication đến durable consumer commit.
- Validation coverage và UNKNOWN/UNTRUSTED nếu checker/master/manifest có vấn đề.
- Separate alert delivery health: phát hiện đúng mà không có on-call ACK vẫn là control gap.

### 22.2. Ngưỡng minh họa, không phải tiêu chuẩn phổ quát

~~~text
critical_billing_amount_mismatches == 0
critical_missing_delivery_pairs == 0
source_manifest_closed == TRUE
required_consumer_rule_coverage == 100%
conflicting_duplicate_business_actions == 0
required_correction_ack_coverage == 100%
blocking_reference_conflicts == 0
~~~

Các mức trên là chính sách minh họa. Một sự cố tiền **1/12** có thể nghiêm trọng hơn hàng trăm retry attempts không tạo tác động, nên quyết định severity phải dựa vào **hậu quả nghiệp vụ và khả năng kiểm soát**, không chỉ số phần trăm.

### 22.3. Chia latency budget để định vị hop trễ

Nếu contract end-to-end là 5 phút từ source publish đến durable consumer receipt:

\[
L_{\mathrm{endToEnd}}
=L_{\mathrm{publish\to broker}}
+L_{\mathrm{route}}
+L_{\mathrm{consumerCommit}}.
\]

Phải đo cùng causal event ID và đồng hồ/ordering đáng tin. Budget giúp **định vị đoạn trễ**, không tự chứng minh ai tạo ra trễ. Nếu consumer đã receipt đúng hạn nhưng việc xử lý business action chậm, cần **processing SLA riêng**.

## 23. Các tình huống tranh chấp trách nhiệm

### 23.1. Producer nói đã gửi, consumer nói chưa nhận

Cần xem **outbox commit, broker partition/offset, route policy, delivery attempt và consumer durable receipt**. Nếu thiếu log một hop, ghi **UNRESOLVED** và đặt incident coordinator, không gán nguyên nhân bằng suy đoán.

### 23.2. Consumer nói source sai, producer nói adapter sai

Pin cùng source event/version, source payload và destination output; replay transformer trên cùng raw input. Source đã sai → source defect; source đúng nhưng transform sai → adapter defect; cả hai đúng nhưng dashboard tính sai → metric/consumer defect. **Consistency mismatch không tự bằng business accuracy failure.**

### 23.3. Business owner đổi chuẩn sau khi đã giao dữ liệu

Rule/policy mới có thể đánh FAIL trên dữ liệu PASS trước đây. Phải dùng effective-time rule contract, re-evaluate có version và ghi restatement nếu áp hồi tố. Không lấy chuẩn mới làm bằng chứng producer đã vi phạm hợp đồng cũ nếu chưa đủ điều kiện.

### 23.4. Lỗi nguồn được ba hệ thống phát hiện

Một source defect incident ở logical source key/version có thể liên kết ba affected consumer records. **Không nhân số source defects bằng số subscribers.** Mỗi consumer vẫn phải kiểm việc đã dùng dữ liệu sai và trạng thái khắc phục.

### 23.5. Consumer muốn dùng dữ liệu ngoài mục đích ban đầu

Cần xem lại **purpose/permission, minimization, authority scope, retention và downstream access**. Không cho quyền chỉ vì subscriber nhìn thấy topic; yêu cầu mới cần approval và contract version tương ứng.


## 24. Bài tập độc lập: tám bản ghi cho SUPPORT và REPORTING

Một nguồn `TICKET_SVC` công bố **8 ticket events** `E01`–`E08` thuộc tenant `T2`, business version `1` và schema `TICKET-V1`. Manifest đã đóng, cả tám source events có source payload khác nhau theo event key, đều được publish đúng thời hạn và contract yêu cầu giao tất cả tám events cho hai hệ **SUPPORT** và **REPORTING**.

**Bộ này là synthetic fixtures, không liên quan dữ liệu thực tế.**

### 24.1. Hợp đồng

| Thuộc tính | SUPPORT | REPORTING |
|---|---|---|
| Eligible source events | E01–E08 | E01–E08 |
| Phone number nonblank | **Bắt buộc** | Optional |
| Amount giữ nguyên so nguồn | Optional trong demo | **Bắt buộc** |
| Receipt SLA tính từ source publish | ≤5 phút | ≤5 phút |
| Logical delivery key | Destination + source event ID/version | Tương tự |
| Idempotent consumer action | Bắt buộc | Bắt buộc |
| Correction ACK | Bắt buộc | Bắt buộc |

Tại source, **E02 có phone=NULL**, bảy source events còn lại có phone nonblank. Tất cả source events có `amount_vnd=50.000`. `REPORTING` không được xem amount source là giá trị tiền được xác minh ngoài nguồn; đây là consistency rule.

### 24.2. Những gì thực sự tới consumer

| Source event | SUPPORT | REPORTING |
|---|---|---|
| E01 | Đúng hạn | Đúng hạn |
| **E02** | Đúng hạn, phone=NULL từ source | Đúng hạn |
| **E03** | **Hai raw deliveries giống nhau** | Đúng hạn |
| **E04** | Đúng hạn | **Amount bị adapter đổi thành 53.000 VND** |
| E05 | Đúng hạn | Đúng hạn |
| E06 | Đúng hạn | Đúng hạn |
| **E07** | Đúng hạn | **Nhận sau 8 phút**, muộn hơn SLA |
| **E08** | **Không có receipt** | Đúng hạn |

Mọi delivery không ghi đặc biệt đều nhận sau 2 phút. Không có conflicting duplicate và không có unexpected source keys. Chưa có bằng chứng REPORTING dùng amount E04 để tạo quyết định tài chính.

### 24.3. Câu hỏi thực hành

1. Xác định **grain** của source event, raw delivery attempt và logical delivered pair.
2. Có bao nhiêu expected delivery pairs theo cả hai approved subscriptions?
3. SUPPORT có bao nhiêu **raw receipt rows** và bao nhiêu unique delivered pairs?
4. REPORTING có bao nhiêu raw rows và unique delivered pairs?
5. Tính tổng raw arrivals trên hai destination.
6. Có bao nhiêu unique observed pairs trên toàn sharing graph?
7. Có bao nhiêu missing expected pairs? Chỉ rõ key.
8. Có bao nhiêu duplicate extra rows? Chỉ rõ key.
9. Vì sao raw rows bằng số expected pairs trong bài này nhưng **không chứng minh coverage đủ**?
10. Tính global delivery coverage và nêu tử số/mẫu số.
11. Tính delivery coverage của SUPPORT.
12. Tính delivery coverage của REPORTING.
13. Có bao nhiêu unique pairs đúng hạn, bao nhiêu pairs đã nhận nhưng đến muộn?
14. Tính on-time given delivered.
15. Tính on-time across expected.
16. Tính source phone completeness trên tám source records.
17. Tính phone presence among observed SUPPORT pairs.
18. Tính phone presence across expected SUPPORT pairs.
19. E02 phone=NULL là source defect hay SUPPORT routing defect?
20. SUPPORT phải làm gì nếu phone nonblank là hard acceptance gate?
21. E04 REPORTING nhận amount=53.000, nguồn=50.000: có bao nhiêu amount mismatches và tổng delta?
22. Chỉ từ so payload, có thể khẳng định adapter là nguyên nhân gốc không?
23. Có thể gọi 3.000 VND là thất thoát tài chính đã xác nhận không?
24. E07 REPORTING đến sau tám phút: trễ bao nhiêu phút so SLA năm phút?
25. Nếu source đã publish đúng hạn nhưng REPORTING nhận muộn, trách nhiệm điều tra bắt đầu ở đâu?
26. E03 được giao hai lần: có nhất thiết là lỗi business uniqueness không?
27. Ai chịu trách nhiệm bảo đảm idempotent side effects ở SUPPORT?
28. Nếu source đã publish E08 và broker có offset nhưng SUPPORT không commit, cần xem thêm những logs nào?
29. Nếu schema mapping đổi phone `NULL → 'UNKNOWN'` để vượt gate, cách xử lý đúng là gì?
30. Nếu hợp đồng REPORTING không yêu cầu phone, có thể tuyên bố 100% phone completeness không?
31. Viết SQL phác thảo tìm missing pairs mà không dùng INNER JOIN.
32. Viết SQL phác thảo đo duplicate extra rows.
33. Nêu tối thiểu 12 metadata trường cần để gán trách nhiệm theo từng hop.
34. Trình bày RACI ngắn cho case source E02 phone thiếu.
35. Trình bày RACI ngắn cho case REPORTING adapter amount mutation.
36. Nếu source manifest chưa chốt, nên công bố delivery coverage trạng thái nào?
37. Nếu E08 tới SUPPORT muộn sau kỳ đóng, những số liệu lịch sử cần thay đổi thế nào?
38. Nếu correction E02 được phát lại sau khi thêm phone, cần gì để không tạo side effect trùng?
39. Một metric báo 16/16 raw receipts còn metric khác báo 15/16 unique pairs: cần làm gì trước khi nói một metric sai?
40. Nêu checklist tối thiểu khi một hệ nhận mới muốn lấy cùng nguồn cho mục đích khác.

## 25. Đáp án gợi ý và giải thích

### 25.1. Population, độ phủ và thời gian

**Câu 1.** Source event có key `(tenant,event_id,business_version)`. Raw delivery attempt có key `(destination,delivery_attempt_id)`. Logical delivered pair là `(destination,source_event_id,business_version)` trong approved subscription scope; nhiều attempts có thể cùng một pair.

**Câu 2.** Hai consumers × tám source events:

\[
E=2\times8=\boxed{16\ \mathrm{expectedPairs}}.
\]

**Câu 3.** SUPPORT nhận E01–E07 và E03 lặp: **8 raw rows**, nhưng chỉ **7 unique delivered pairs**.

**Câu 4.** REPORTING nhận E01–E08 mỗi event một lần: **8 raw rows**, **8 unique pairs**.

**Câu 5.** `8+8=\boxed{16}` raw deliveries.

**Câu 6.** `7+8=\boxed{15}` unique delivered pairs.

**Câu 7.** Missing **1 pair: `(SUPPORT,E08,v1)`**.

**Câu 8.** Duplicate extra **1 row** ở `(SUPPORT,E03,v1)`. Hai deliveries giống nhau nên có thể là at-least-once retry được chấp nhận.

**Câu 9.** `16 raw=16 expected` nhưng duplicate của E03 **bù** missing E08. Chỉ so raw counts sẽ kết luận sai; phải so tập expected keys với unique actual keys.

**Câu 10.** Global delivery coverage:

\[
\frac{15}{16}=\boxed{93{,}75\%}.
\]

**Câu 11.** SUPPORT `7/8=\boxed{87{,}5\%}`.

**Câu 12.** REPORTING `8/8=\boxed{100\%}` về delivery coverage, **không có nghĩa data content đúng**: E04 vẫn bị mutate.

**Câu 13.** SUPPORT có **7 on-time**, REPORTING có **7 on-time, 1 late (E07)**. Tổng **14 on-time** trên 15 unique delivered, **1 late**, **1 missing**.

**Câu 14.** On-time given delivered:

\[
\frac{14}{15}\approx\boxed{93{,}33\%}.
\]

**Câu 15.** On-time across expected:

\[
\frac{14}{16}=\boxed{87{,}5\%}.
\]

**Câu 16.** Source có một phone NULL trên 8, nên source phone completeness:

\[
\frac7{8}=\boxed{87{,}5\%}.
\]

**Câu 17.** Trong bảy ticket unique SUPPORT nhận có E02 phone NULL, còn sáu khác nonblank:

\[
\frac67\approx\boxed{85{,}71\%}.
\]

**Câu 18.** Trong tám expected SUPPORT pairs, sáu vừa nhận vừa có phone nonblank:

\[
\frac68=\boxed{75\%}.
\]

### 25.2. Nguyên nhân, kiểm soát và tác động

**Câu 19.** E02 phone NULL đã có ngay tại source nên là **source content defect** nếu source contract cam kết nonblank. SUPPORT routing không tạo ra field NULL này. SUPPORT vẫn có trách nhiệm kiểm acceptance.

**Câu 20.** SUPPORT phải **hold/quarantine/reject theo contract**, lưu finding và source key/version, thông báo producer và business owner; không tự điền ID/phone giả hoặc phát tác động nghiệp vụ dựa trên field thiếu. Cần revalidate sau correction.

**Câu 21.** **Một amount mismatch**, delta:

\[
53000-50000=\boxed{+3000\ \mathrm{VND}}.
\]

Đó là observed discrepancy so source, chưa phải tổn thất tiền.

**Câu 22.** Chưa. Phải kiểm source signed payload, outbox, broker payload, route transform config/build, REPORTING inbox và replay để chứng minh hop đầu tiên làm đổi amount.

**Câu 23.** Không. Chưa biết REPORTING có dùng amount vào nghiệp vụ tài chính hoặc có invoice/ledger xác nhận. Cần authoritative business impact evidence.

**Câu 24.** SLA năm phút, event nhận sau tám phút:

\[
8-5=\boxed{3\ \mathrm{phút\ quá\ SLA}}.
\]

Nếu clock không đồng bộ, phải xác minh timestamps/offsets trước khi kết luận.

**Câu 25.** Bắt đầu bằng source publish proof rồi broker/route/consumer receipt logs. Nếu source publish đúng, tìm hop bị trễ trong delivery path; root-cause owner được xác nhận sau trace, không suy từ tên hệ REPORTING.

**Câu 26.** Không. Hai raw attempts cùng payload có thể đúng at-least-once semantics; kiểm có tạo **hai canonical records/side effects** không. Nếu SUPPORT idempotent, đó là retry telemetry, không nhất thiết là business uniqueness defect.

**Câu 27.** SUPPORT consumer/business system owner chịu trách nhiệm **idempotent processing** theo key và business action. Integration platform chịu trách nhiệm giao đúng semantics và cung cấp attempt metadata.

**Câu 28.** Xem broker partition/offset, subscription route/filter version, delivery attempts, network/auth failures, DLQ, SUPPORT inbox, durable commit/ACK và checkpoint; phân biệt route failure và consumer outage.

**Câu 29.** Không mask NULL thành `'UNKNOWN'` để vượt hard gate mà không có policy. Giữ null semantics/evidence; nếu dùng token có chủ đích, phải version hóa contract và phân biệt placeholder với ID/phone thật.

**Câu 30.** Không. REPORTING không yêu cầu phone thì rule ấy là **NOT_APPLICABLE** theo contract. Không có cơ sở báo phone completeness 100% chỉ vì không kiểm nó; nếu muốn công bố một KPI phone riêng phải định nghĩa và thực thi phép đo.

**Câu 31.** SQL phác thảo:

~~~sql
SELECT e.destination,e.event_id,e.business_version
FROM expected_pairs AS e
LEFT JOIN (
    SELECT DISTINCT
      destination,event_id,business_version
    FROM raw_receipts
) AS a
  ON a.destination=e.destination
 AND a.event_id=e.event_id
 AND a.business_version=e.business_version
WHERE a.event_id IS NULL;
~~~

`expected_pairs` phải được tạo từ **manifest + approved subscriptions**, không tính từ actual receipts. Đây là pseudocode SQL trên bảng giả định của bài tập.

**Câu 32.** SQL phác thảo:

~~~sql
WITH per_key AS (
  SELECT
    destination,event_id,business_version,
    COUNT(*) AS attempt_n
  FROM raw_receipts
  GROUP BY destination,event_id,business_version
)
SELECT
  COUNT(*) FILTER (
    WHERE attempt_n>1
  ) AS duplicate_groups,
  SUM(GREATEST(attempt_n-1,0))
    AS duplicate_extra_rows
FROM per_key;
~~~

Cần phân biệt duplicate retries **giống payload** với **conflicting duplicate**; cả hai có thể cùng được đếm ở extra rows nhưng mức độ rủi ro khác.

### 25.3. RACI, lineage và sửa đổi hợp đồng

**Câu 33.** Ít nhất: `source_event_id, tenant_id, entity_key, business_version, source_snapshot_id, source_payload_hash, source_publish_at, outbox_commit_id, topic, partition, offset, route_id, route_version, destination, contract_version, delivery_attempt_id, consumer_receipt_id, received_at, adapter_build_id, consumer_payload_hash, consumer_checkpoint, rule_policy_version, evaluation_id, business_action_id, incident_id, control_owner`.

**Câu 34.** Source owner **R** sửa phone tại nguồn, business data owner **A** với field contract và correction decision, SUPPORT consumer **R** acceptance/quarantine, DQ/steward **C** về definition và finding, platform **I/C** nếu cần replay. Bên A cụ thể phụ thuộc RACI được duyệt.

**Câu 35.** Nếu adapter thuộc integration team, adapter owner **A/R** về semantic transformation; REPORTING owner **R** kiểm contract và giữ gate; source owner **C** để xác nhận source amount; DQ/steward **C** về rule/metric; business owner **A** về quyết định sửa publication nếu impact. Không tự cho platform chịu A nếu adapter thật thuộc REPORTING.

**Câu 36.** **PROVISIONAL/PENDING**, vì expected universe chưa chốt. Không tính missing-final từ một kỳ còn mở rồi tự phán breach, trừ khi có deadline source close vi phạm được đo thành **separate timeliness incident**.

**Câu 37.** Phải giữ **history tại cutoff** (E08 missing) và thêm arrival muộn với receipt time. Nếu current view sau replay có đủ 16/16, current coverage thành **100%**, nhưng **on-time across expected** vẫn **14/16=87,5%** nếu E08 đến sau deadline, còn observed late count tăng từ 1 lên 2. Chạy lại metric theo publication generation/version và ghi rõ số theo cutoff hay latest.

**Câu 38.** Correction event `E02-v2`/supersession ID, source authority, expected subscribers, idempotency key, consumer dedup và action reconciliation, ACK từng destination, new validation run và event lineage. Không trộn version 1 và 2 thành duplicate cùng-key một cách vô nghĩa.

**Câu 39.** Đầu tiên kiểm **grain và mẫu số**: 16 raw attempts có E03 duplicate, nhưng chỉ 15 unique delivered expected pairs vì E08 missing. Hai con số có thể cùng đúng nếu đặt tên metric rõ; sai nếu một metric gọi raw count là delivered unique coverage.

**Câu 40.** Kiểm approved purpose, data minimization, sensitivity/PII, authority, subscription filter/effective time, contract/schema/version, fields/semantic units, identity key, SLA/ack, idempotency, error/UNKNOWN handling, lineage/audit, deletion/correction propagation, owner/RACI, golden contract tests và data access approval.


## 26. Mẫu báo cáo đánh giá trách nhiệm và phạm vi ảnh hưởng

Một báo cáo cho nhiều bên cần **tránh quy lỗi dựa trên cảm tính**. Các phần thông tin tối thiểu:

~~~text
assessment_id
dataset_id, source_system, tenant, business_window
source_snapshot_id, source_closed, reference_health
approved_subscription_manifest_version
consumer_contract_versions
expected_logical_events, expected_delivery_pairs
raw_delivery_attempts, observed_unique_pairs
missing_pairs, late_pairs, duplicate_attempts
content_rule_findings, schema/semantic_conflicts
critical_consumer_effects, downstream_action_state
source/transport/transform/consumer evidence links
root_cause_hypotheses, confidence, unresolved_hops
source_quality_owner, integration_owner, consumer_owner
incident_coordinator, business_decision_approver
containment_decision, SLA, corrective_action_ids
replay_generation, correction_version, expected_acks
verified_receipts, revalidation outcomes
historical_restatement_decision, consumer acknowledgments
security/privacy approval, residual_risk, closure evidence
~~~

### 26.1. Mẫu bảng kết quả trong fixture

| Vấn đề | Quan sát đã có | Root-cause hypothesis | Owner để điều tra/sửa | Quyết định cần |
|---|---|---|---|---|
| O004 Customer ID NULL | Giá trị NULL ngay tại source snapshot | Producer bỏ required ID | Sales source owner | Source correction; CRM hold |
| CRM O012 missing | Manifest có, receipt không có | Route/filter hoặc consumer ingestion | Integration + CRM, incident coordinator | Trace, replay có idempotency |
| CRM O008 extra attempt | Hai receipts same-key/same payload | At-least-once retry | Platform theo dõi; CRM dedup owner | Chứng minh không có side effect trùng |
| BILLING O007 amount +20k | Source=100k; adapter/consumer=120k | Transformation mapping bug | Adapter owner + BILLING risk owner | Hold và replay, xem invoice state |
| ANALYTICS O010 missing | Manifest có, receipt không có | Route/filter | Integration + ANALYTICS | Backfill, dashboard restatement |
| ANALYTICS O011 late | +7m30 từ publish, vượt SLA +2m30 | Queue congestion/route/consumer commit | Delivery pipeline owners | Triage latency segments |

**Giá trị +7m30** là độ trễ từ source publish 09:00:30 tới receipt 09:08:00; **vượt hạn 2m30** vì deadline là 09:05:30. Đừng dùng số này thay cho **trễ 3 phút** trong bài tập thứ hai, nơi event E07 được giả định nhận sau 8 phút từ thời điểm publish và SLA 5 phút. Hai bài dùng hai bộ mốc khác nhau.

Bảng trên có thể viết **root-cause hypothesis** nhưng không nên điền `VERIFIED` khi thiếu trace/build/replay evidence. Owner điều tra có thể được chỉ định ngay để xử lý, còn quyết định cuối về lỗi phải theo bằng chứng.

### 26.2. Phân biệt “hệ bị ảnh hưởng” và “hệ có quyền sửa”

Nếu O007 amount bị mutate trên đường tới BILLING, BILLING bị ảnh hưởng nhưng **adapter owner có thể là người sửa gốc**. BILLING vẫn phải đảm bảo không phát hành chứng từ chưa được xác minh. Nếu ANALYTICS O010 missing, hệ nhận cần cảnh báo và restate reports, dù route owner sửa subscription. Vì vậy, incident có thể có các thuộc tính độc lập:

~~~text
fault_origin_owner = integration_adapter
detection_control_owner = billing_validation
business_impact_owner = billing_business
remediation_owner = integration_release
replay_owner = platform_delivery
consumer_reconciliation_owner = billing_data
incident_coordination_owner = platform_oncall
approval_owner = finance_business_owner
~~~

Các role names chỉ là ví dụ. **Không gán “A” chung cho cả incident** nếu các quyết định có chủ sở hữu khác nhau; phải phân ra việc cụ thể và kiểm trạng thái của từng việc.

### 26.3. Trạng thái bằng chứng nên có trong báo cáo

| Trạng thái | Có nghĩa gì |
|---|---|
| `OBSERVED` | Có evidence về triệu chứng, ví dụ missing key hoặc amount delta |
| `HYPOTHESIS` | Có dự đoán cơ chế, đang đối chiếu logs và controls |
| `REPRODUCED` | Tái hiện trên cùng input/snapshot và version |
| `VERIFIED_ROOT_CAUSE` | Hop/code/config cụ thể gây lỗi được chứng minh |
| `REMEDIATED` | Fix/replay đã xong nhưng có thể còn downstream work |
| `VALIDATED_CLOSED` | Acceptance, side-effect reconciliation, approvals đạt |
| `UNRESOLVED` | Không đủ chứng cứ hoặc còn mâu thuẫn, có owner thu thập |

**Một incident có thể sửa xong mà chưa chứng minh được root cause**, và cũng có thể biết root cause nhưng chưa khắc phục downstream. Không sử dụng một trạng thái `SUCCESS` duy nhất cho cả hai.

## 27. Checklist triển khai quản trị trách nhiệm chia sẻ dữ liệu

### 27.1. Source, authority và publication

- [ ] Có source data owner và người chịu trách nhiệm publish theo dataset/domain.
- [ ] Thuật ngữ, entity grain, business key/version và schema được định nghĩa rõ.
- [ ] Đã xác định authoritative source cho từng thuộc tính quan trọng.
- [ ] Có source manifest, source-close/watermark và scope của kỳ.
- [ ] Raw/source payload hash, publish timestamp và outbox commit có thể truy vết.
- [ ] Có hợp đồng source completeness/validity, không chỉ schema parse.
- [ ] Reference time/namespace/currency được nêu cho accuracy và integrity checks.
- [ ] Producer hỗ trợ correction/version và không xóa raw trước khi hết retention.
- [ ] Các source controls không bị tắt im lặng khi deploy.

### 27.2. Subscription, transport và integration

- [ ] Mỗi subscriber có contract version, approved purpose, eligible source events.
- [ ] Có expected-pair manifest theo **destination × source logical event/version**.
- [ ] Source/route/consumer đều lưu correlation IDs và checkpoints.
- [ ] Delivery attempts, retries, DLQ và consumer durable receipts được lưu riêng.
- [ ] Có quy định at-least-once/exactly-once business effect và idempotency.
- [ ] Có cơ chế so full payload/semantic invariants trước và sau transform.
- [ ] Route/adapter configuration hash, build version và owners được lưu.
- [ ] Không dùng raw count làm delivery coverage; so unique keys theo manifest.
- [ ] Tách missing, late, duplicate, conflicting và unexpected delivery findings.
- [ ] SLA tính từ mốc được duyệt, nhất quán event time, publish time và commit time.
- [ ] Thay subscription/filter phải qua compatibility test và impact assessment.
- [ ] Có quyền replay đúng scope, có throttle, audit và downstream ACK.

### 27.3. Consumer acceptance và sử dụng nghiệp vụ

- [ ] CRM/BILLING/ANALYTICS có field/rule applicability theo mục đích cụ thể.
- [ ] Consumer kiểm schema, semantic units, business state và key/version.
- [ ] Invalid/UNKNOWN/NOT_EVALUATED được giữ riêng, không biến thành PASS.
- [ ] Các nghiệp vụ quan trọng có hold/quarantine hoặc approved exception workflow.
- [ ] Mỗi consumer idempotent theo logical event/business action key.
- [ ] Consumer xác nhận **durable commit** thay vì chỉ network acknowledgment.
- [ ] Không phát email/hóa đơn/settlement lần hai khi reprocess cùng event.
- [ ] BI/dashboard truy được metric ID, definition version, numerator/denominator và as-of.
- [ ] Consumer có runbook phục hồi, late arrival và historical restatement.
- [ ] Các bảng số tiền được đối chiếu source cùng **authority ngoài nguồn** khi đánh giá accuracy.

### 27.4. Governance, quyền hạn và trách nhiệm

- [ ] RACI có **A rõ cho mỗi control/decision**, không dùng “shared” mơ hồ.
- [ ] Fault-origin owner, detector owner, business impact owner và correction owner được tách.
- [ ] Data sharing purpose/access/retention được duyệt theo từng subscriber.
- [ ] PII, tài chính và các thuộc tính nhạy cảm được kiểm soát tối thiểu quyền.
- [ ] Có audit khi thêm consumer, đổi field, dùng dữ liệu ngoài mục đích hoặc cấp quyền mới.
- [ ] Root cause chỉ nâng lên VERIFIED khi có evidence, không suy từ tên hệ nhận.
- [ ] Incident có correlation key để không nhân ba một source defect thành ba nguyên nhân.
- [ ] Tách quality findings, failed delivery pairs, raw attempts, affected entities và business actions.
- [ ] Metric SLI/SLO có rule version, source scope, owner, time window và sample sizes.
- [ ] Có chênh lệch giữa published-at và consumer commit theo từng hop, không chỉ dashboard freshness.
- [ ] Có action owner, due date, escalation, approval và thông tin tới affected consumers.
- [ ] Có kế hoạch correction propagation, deletion, replay, restatement và xác nhận ACK.
- [ ] Không đóng incident khi chỉ fix code nhưng chưa xử lý downstream affected state.

### 27.5. Golden tests và hậu kiểm

- [ ] Golden test có **missing delivery**, không chỉ expected raw count.
- [ ] Golden test có **same-payload retry** và **conflicting duplicate**.
- [ ] Golden test có **adapter mutation** gây sai semantics dù schema hợp lệ.
- [ ] Golden test có Customer ID NULL tại nguồn và recipient-specific field policy.
- [ ] Golden test có **late delivery** và missing-at-cutoff trở thành late-after-replay.
- [ ] Golden test có sai route/tenant/schema/contract version.
- [ ] Golden test có reference outage → UNKNOWN, không FAIL giả.
- [ ] SQL và Java đối chiếu **exact expected keys, receipts và outcomes**, không chỉ hai tỷ lệ.
- [ ] Synthetic events có namespace cách ly, không tạo action thật.
- [ ] Postfix metrics theo mỗi consumer không còn breach trong scope đã xử lý.
- [ ] Alert route và on-call acknowledgment được thử, không có silence vô thời hạn.
- [ ] Đã chốt residual risk, exceptions có hạn và bằng chứng đóng incident.

## 28. Tổng kết: chia sẻ dữ liệu là chia sẻ quyền và nghĩa vụ kiểm soát

1. **Data owner, source owner, transport owner, adapter owner, consumer owner và business decision owner** có những trách nhiệm khác nhau, dù cùng làm việc trên một event.
2. **Chất lượng nội dung nguồn** không đồng nghĩa **độ tin cậy giao nhận**, **độ đúng phép biến đổi** hay **độ đúng cách consumer sử dụng**.
3. Một source defect như O004 Customer ID NULL vẫn thuộc producer để sửa, nhưng CRM có nghĩa vụ phát hiện và giới hạn tác động.
4. Missing CRM O012 và ANALYTICS O010 cần đối soát outbox–broker–route–consumer để xác định hop trước khi kết luận nguyên nhân.
5. BILLING O007 amount +20.000 VND là **payload consistency mismatch**, không tự đồng nghĩa financial loss đã xác minh.
6. CRM O008 nhận hai lần có thể là at-least-once retry hợp lệ; **không được để retry tạo side effects trùng**.
7. ANALYTICS O011 đúng là đã nhận nhưng **đến muộn**, không thể báo delivery success là đã đạt SLA.
8. Bộ demo có **12 source orders × 3 subscribers = 36 expected logical pairs**, **35 raw deliveries, 34 unique pairs, 2 missing và 1 duplicate extra row**.
9. Tỷ lệ delivery coverage **34/36=94,44%**, on-time given delivered **33/34=97,06%**, on-time across expected **33/36=91,67%** — mỗi KPI có mẫu số riêng.
10. **RACI phải gắn từng control/decision**, không dùng một owner chung cho toàn bộ lỗi khi quy trình sửa, kiểm và phê duyệt khác nhau.
11. **Source manifest, contract version, source payload, outbox, route, consumer receipt, adapter build và business action** tạo chuỗi bằng chứng phân định trách nhiệm.
12. Một finding ở consumer **không tự chứng minh consumer là nguồn lỗi**, cũng không miễn consumer nghĩa vụ kiểm soát dữ liệu họ sử dụng.
13. Khi chưa đủ log, chỉ định incident coordinator và ghi **UNRESOLVED/PENDING_EVIDENCE**, không đổ lỗi cho một team theo suy đoán.
14. Dữ liệu nhạy cảm cần **purpose limitation, minimization, authorization và correction/deletion propagation**, bên cạnh kiểm tra schema/data quality.
15. **Correction/replay phải idempotent, versioned và có ACK từng consumer**; việc sửa source không tự sửa mọi downstream quyết định đã phát hành.
16. SQL PostgreSQL giúp đối soát expected/actual key sets, defects, transformation deltas, late arrivals và ledger; Java 17 giúp kiểm độc lập counters và bất biến.
17. Một RCA đã tìm ra bug nhưng chưa khôi phục hóa đơn/báo cáo downstream thì **chưa hoàn thành nghĩa vụ khắc phục**.

**Câu hỏi kiểm soát cuối bài:** *“Khi cùng một bản ghi được ba hệ thống sử dụng, ta có chứng minh được nó đã được tạo đúng, giao đủ, biến đổi đúng, kiểm đúng, dùng đúng quyền, sửa được khi sai — và biết chính xác ai phải hành động ở mỗi bước không?”* Trả lời được câu hỏi này mới là nền tảng của **Quản trị chất lượng** trong **DATA_QUALITY**: mỗi chiều **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời** đều có định nghĩa, bằng chứng và trách nhiệm rõ ràng trên toàn vòng đời chia sẻ dữ liệu.
