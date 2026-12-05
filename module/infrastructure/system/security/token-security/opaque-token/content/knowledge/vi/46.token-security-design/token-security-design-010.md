# Ghi lại quyết định trong thiết kế token security

Một hệ thống bảo mật token không chỉ cần cấu hình đúng; nhóm phát triển còn cần biết **vì sao cấu hình và kiến trúc đó được chọn, phương án nào đã bị loại, ai chấp nhận hệ quả và điều kiện nào buộc phải xem xét lại**. Nếu quyết định chỉ nằm trong một cuộc họp, tin nhắn hoặc trí nhớ của một kỹ sư, vài tháng sau nhóm khác có thể thay đổi introspection cache, token lifetime, audience policy hay cách lưu token mà không hiểu risk trade-off ban đầu.

**Architecture Decision Record (ADR)** là một bản ghi ngắn, có cấu trúc, mô tả một quyết định kiến trúc quan trọng cùng bối cảnh và hệ quả của nó. ADR giúp đội ngũ duy trì lịch sử quyết định, review security trade-offs, onboard thành viên mới, điều tra incident và đánh giá tác động khi thay đổi Authorization Server (AS), Resource Server (RS), client hoặc hạ tầng.

Bài **“Ghi lại quyết định”** thuộc chương **“Thiết kế token security”** của mô-đun `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`. Mô-đun học cơ chế opaque access token trong OAuth 2.0, phân biệt với JWT và cách RS xác minh hiệu lực qua introspection; đồng thời quản lý scope, audience, thời hạn, thu hồi, caching và resilience. Bài này tập trung vào **decision records**: ghi lại lựa chọn thiết kế sao cho người đọc hiểu được vấn đề, tiêu chí, phương án, quyết định, hệ quả, owner, evidence và trigger review.

Ví dụ dùng OAuth 2.0, RFC 6749/6750/7009/7662, resource indicators, Spring Boot 3.x và Spring Security 6.5+ khi cần minh họa. Tên service, endpoint, client, token và số liệu là giả lập; quyết định trong ví dụ không phải mặc định phù hợp với mọi tổ chức.

## 1. Vì sao cần ghi lại quyết định?

Quyết định kiến trúc thường có tuổi thọ dài hơn người đưa ra quyết định. Chẳng hạn, nhóm chọn opaque token vì muốn kiểm soát revocation qua introspection. Lựa chọn đó kéo theo:

- RS phải xác thực với AS khi gọi introspection.
- AS và token store trở thành dependency trên request path.
- Cache giúp giảm latency/QPS nhưng tạo revocation delay.
- AS outage cần một failure policy rõ ràng.
- Token metadata và caller credentials phải được bảo vệ.
- Capacity planning phải tính introspection traffic.
- Khi thay đổi issuer hoặc multi-region topology, cần xem lại consistency.

Nếu chỉ ghi “dùng opaque token vì an toàn hơn JWT”, nhóm không thể biết trade-off nào đã được chấp nhận hoặc điều kiện nào làm lựa chọn mất hiệu lực.

ADR giúp:

1. **Giữ lý do:** ghi vấn đề và drivers tại thời điểm ra quyết định.
2. **Minh bạch trade-off:** chỉ ra lợi ích, chi phí và rủi ro của từng option.
3. **Tạo accountability:** xác định owner, approver và người thực hiện.
4. **Hỗ trợ review:** reviewer kiểm tra logic và bằng chứng.
5. **Giảm quyết định lặp:** nhóm sau tìm được kết quả đánh giá trước đó.
6. **Hỗ trợ vận hành:** on-call biết behavior mong đợi khi AS/cache/key gặp sự cố.
7. **Quản lý thay đổi:** ADR mới supersede quyết định cũ thay vì âm thầm ghi đè lịch sử.

## 2. ADR là gì và không phải là gì?

ADR là một bản ghi về **một quyết định có ý nghĩa kiến trúc**. Nó thường đủ ngắn để đọc nhanh, nhưng đủ rõ để một người không dự họp có thể hiểu tại sao hệ thống hoạt động theo cách đó.

| Tài liệu | Mục đích | Ví dụ |
|---|---|---|
| ADR | Ghi một quyết định và hệ quả | Chọn opaque AT với introspection |
| Design/specification | Mô tả toàn bộ thiết kế hoặc contract | API introspection contract |
| Runbook | Hướng dẫn thao tác vận hành | Xử lý AS introspection outage |
| Security standard | Quy định bắt buộc áp dụng rộng | Không log bearer tokens |
| Threat model | Phân tích assets, threats, controls | Token theft và replay |
| Change record | Theo dõi một lần thay đổi cụ thể | Rotate RS introspection credential |
| Incident report | Ghi sự kiện đã xảy ra và response | Token cache giữ verdict active quá lâu |

ADR có thể liên kết tới các tài liệu này, nhưng không nên sao chép toàn bộ nội dung của chúng. Ví dụ ADR ghi “positive introspection cache tối đa 20 giây vì revocation SLO là 30 giây”; runbook mô tả cách đo cache/invalidation; test report chứng minh behavior.

### 2.1. ADR không phải biên bản họp

Biên bản họp ghi ai nói gì và diễn biến thảo luận. ADR ghi:

- Vấn đề cần giải quyết.
- Các lựa chọn thực sự được cân nhắc.
- Tiêu chí và constraints.
- Lựa chọn cuối cùng.
- Hệ quả và risk còn lại.
- Owner, approval và trạng thái.

Không cần chép mọi ý kiến hoặc tranh luận. Giữ lại những lý do cần thiết để đánh giá quyết định sau này.

### 2.2. ADR không thay thế code/config

ADR không chứng minh implementation đang đúng. Nó phải liên kết tới source/config/test/monitoring evidence nếu có. Nếu ADR nói cache TTL là 20 giây nhưng production config là 5 phút, đó là configuration drift cần xử lý.

### 2.3. ADR không phải policy override

Một ADR được approve không thể hợp thức hóa việc vi phạm luật, security standard hoặc protocol requirement. Nếu cần exception, ghi rõ policy owner, phạm vi, thời hạn và risk acceptance theo quy trình của tổ chức.

## 3. Khi nào cần tạo ADR?

Không phải mọi thay đổi đều cần ADR. Hãy tạo khi quyết định:

- Ảnh hưởng nhiều service, team, client hoặc resource.
- Tạo security boundary hoặc thay đổi trust relationship.
- Khó đảo ngược hoặc có migration cost cao.
- Thay đổi authentication/authorization semantics.
- Tác động revocation, privacy, availability hoặc incident response.
- Tạo dependency mới trên request path.
- Ảnh hưởng key/secret lifecycle hoặc cryptographic trust.
- Đưa ra risk acceptance/exception.
- Có nhiều phương án hợp lý với trade-offs khác nhau.

Ví dụ nên có ADR:

- Chọn opaque token hay JWT cho access token.
- Dùng introspection mỗi request hay bounded positive cache.
- Lưu raw opaque token hay keyed digest trong token store.
- Dùng per-RS credential hay shared introspection credential.
- Chọn audience/resource model cho nhiều API.
- Quy định revocation SLA và behavior khi AS unavailable.
- Dùng mTLS/DPoP hay bearer token thuần.
- Chọn multi-region consistency strategy cho token state.
- Cách migrate client/RS đang dùng JWT sang opaque token.

Ví dụ thường không cần ADR riêng:

- Đổi tên một biến nội bộ không đổi semantics.
- Sửa lỗi typo trong tài liệu.
- Nâng patch version không thay behavior/trust boundary.
- Thay một test fixture không ảnh hưởng contract.

Nếu một quyết định nhỏ nhưng lặp lại nhiều nơi, hãy ghi thành standard hoặc guideline thay vì tạo nhiều ADR giống nhau.

## 4. Một ADR nên ghi một quyết định

ADR có giá trị khi phạm vi đủ hẹp để trạng thái và hệ quả rõ ràng. Không gom toàn bộ “OAuth security architecture” vào một ADR duy nhất.

Ví dụ, các quyết định sau có thể liên quan nhưng nên tách:

1. Chọn opaque access token cho Orders API.
2. Chọn introspection cache policy.
3. Chọn HMAC digest lookup trong token store.
4. Chọn per-resource audience.
5. Chọn sender-constrained token profile.
6. Chọn multi-region revocation consistency.

Các ADR có thể liên kết nhau bằng ID. Nếu một quyết định phụ thuộc quyết định khác, ghi dependency rõ ràng.

### 4.1. Tránh tách quá nhỏ

Không cần ADR riêng cho từng timeout, tên metric hoặc field mapping nếu đó là chi tiết triển khai theo cùng một decision. Ghi các tham số quan trọng trong ADR chính hoặc specification được ADR tham chiếu.

### 4.2. Dấu hiệu phạm vi quá rộng

- Có nhiều quyết định có thể được approve/reject độc lập.
- Có nhiều owner không cùng authority.
- Một phần đã accepted, phần khác vẫn unresolved.
- Hệ quả của từng lựa chọn bị lẫn vào nhau.
- ADR dài như một design document và khó cập nhật.

Khi gặp các dấu hiệu này, tách ADR theo decision boundary và tạo một overview liên kết chúng.

## 5. Các nguyên tắc ghi quyết định tốt

### 5.1. Ghi sự kiện và bối cảnh tại thời điểm quyết định

Ghi version, ngày, constraints, traffic assumptions, SLO, client capabilities và threat model đã biết. Không viết lại lịch sử để làm cho quyết định cũ trông hợp lý hơn sau khi đã biết kết quả.

### 5.2. Nêu tiêu chí trước khi chọn option

Tiêu chí có thể gồm:

- Security properties.
- Protocol/interoperability.
- Revocation latency.
- Availability/latency.
- Throughput/cost.
- Privacy/data minimization.
- Operational complexity.
- Migration/rollback.
- Team capability và support model.

Tránh chọn option trước rồi mới tạo tiêu chí để bảo vệ nó.

### 5.3. Mô tả option công bằng

Mỗi option cần có ưu điểm, nhược điểm, risk và điều kiện áp dụng. Không dựng một phương án yếu để làm lựa chọn mong muốn có vẻ hiển nhiên.

### 5.4. Ghi rõ hệ quả, kể cả hệ quả tiêu cực

Nếu opaque introspection tăng dependency trên AS, hãy ghi. Nếu positive cache làm chậm nhận biết revocation, hãy ghi. Nếu JWT offline vẫn được accept đến exp, hãy ghi. Không giấu trade-off bằng từ “secure”, “scalable” hoặc “best practice” chung chung.

### 5.5. Tách facts, assumptions và decisions

- **Fact:** RFC 7662 định nghĩa token introspection response có trường active.
- **Assumption:** 90% API traffic dùng lại cùng access token trong 20 giây.
- **Decision:** RS cache positive verdict tối đa 15 giây.
- **Consequence:** revocation có thể trễ theo cache/invalidation design và processing delays.

Assumption cần owner và cách kiểm chứng; nếu sai, ADR có thể cần review.

### 5.6. Viết cho người đọc tương lai

Người đọc có thể chưa biết lịch sử dự án. Giải thích acronym ở lần đầu, liên kết tài liệu cần thiết, nêu decision owner và ngày review. Không dùng câu kiểu “như đã trao đổi ở thread kia”.

## 6. Trạng thái và vòng đời ADR

Một lifecycle đơn giản:

```mermaid
stateDiagram-v2
    [*] --> Proposed
    Proposed --> Accepted
    Proposed --> Rejected
    Accepted --> Superseded
    Accepted --> Deprecated
    Accepted --> Revisited
    Revisited --> Accepted
    Revisited --> Superseded
    Revisited --> Rejected
    Superseded --> [*]
    Deprecated --> [*]
    Rejected --> [*]
```

Ý nghĩa:

| Status | Ý nghĩa |
|---|---|
| Proposed | Đang review, chưa được xem là quyết định có hiệu lực |
| Accepted | Đã được authority phù hợp chấp nhận |
| Rejected | Đã cân nhắc nhưng không chọn |
| Superseded | Được thay thế bởi ADR khác |
| Deprecated | Không còn áp dụng; không nhất thiết có replacement |
| Revisited | Đang xem xét lại; cần nêu quyết định hiện hành trong thời gian review |

Tên trạng thái có thể tùy chỉnh theo repository, nhưng semantics phải được định nghĩa. Đừng dùng Approved và Accepted lẫn lộn nếu không có khác biệt rõ.

### 6.1. Proposed không được triển khai như policy đã duyệt

Có thể thử nghiệm trong sandbox theo phạm vi cho phép, nhưng production rollout cần approval gate riêng. ADR Proposed phải nêu rõ những phần chưa được phép áp dụng.

### 6.2. Accepted không có nghĩa mọi việc đã triển khai xong

Decision status và implementation status là hai trạng thái khác nhau. ADR có thể Accepted trong khi rollout còn pending. Theo dõi implementation tasks trong issue/project tracker, không dùng ADR status để giả định production đã đạt.

### 6.3. Supersede thay vì sửa lịch sử

Khi quyết định thay đổi, tạo ADR mới giải thích:

- ADR cũ nào bị thay thế.
- Trigger khiến phải xem lại.
- Điều gì thay đổi trong context.
- Migration path và thời điểm cutover.
- Hệ quả của việc giữ/loại bỏ quyết định cũ.

Giữ ADR cũ để audit và hiểu lịch sử.

## 7. Metadata tối thiểu của một ADR

Mỗi ADR nên có:

| Field | Mục đích |
|---|---|
| ID | Định danh ổn định |
| Title | Quyết định được ghi |
| Status | Proposed/Accepted/Rejected/Superseded/Deprecated |
| Date | Ngày tạo hoặc accepted |
| Decision owner | Người chịu trách nhiệm |
| Approvers/reviewers | Các authority tham gia |
| Scope | Services, clients, resources, environments |
| Related ADRs | Quyết định phụ thuộc/thay thế |
| Review trigger/date | Khi nào cần xem lại |
| Version/context | Baseline và assumptions |

Không đưa client secret, raw token, private key, password, token digest hoặc PII vào metadata. Dùng alias/reference đã được phép.

### 7.1. ID và tên file

Một quy ước có thể là:

```text
ADR-0042-use-opaque-access-tokens.md
ADR-0043-bound-introspection-cache.md
ADR-0044-per-resource-audience.md
```

ID phải duy nhất và không tái sử dụng. Title nên mô tả quyết định, không chỉ ghi tên công nghệ.

### 7.2. Metadata có thể dùng YAML front matter

```yaml
---
id: ADR-0042
title: Use opaque access tokens for Orders API
status: Proposed
date: 2026-12-05
owner: identity-architecture
scope:
  - orders-api
  - primary-authorization-server
review_trigger:
  - revocation-slo-change
  - introspection-capacity-breach
related:
  - ADR-0031
---
```

Đây là front matter minh họa. Repository có thể dùng metadata file hoặc ticket system; quan trọng là fields nhất quán và dễ tìm.

## 8. Cấu trúc nội dung ADR

Một template thực dụng:

1. **Context:** bối cảnh và vấn đề.
2. **Decision drivers:** tiêu chí/ưu tiên.
3. **Constraints and assumptions:** giới hạn và điều chưa chắc chắn.
4. **Options considered:** các phương án đã đánh giá.
5. **Decision:** lựa chọn và phạm vi áp dụng.
6. **Rationale:** vì sao option này đáp ứng drivers tốt nhất.
7. **Consequences:** positive, negative, neutral.
8. **Security and privacy consequences:** threat, trust, data exposure, residual risk.
9. **Operational consequences:** monitoring, SLO, capacity, incident handling.
10. **Implementation and migration:** rollout, compatibility, rollback.
11. **Verification:** tests, metrics, evidence, acceptance criteria.
12. **Ownership and review:** owner, approver, trigger/date.
13. **References:** standards, specifications và related ADRs.

Không phải ADR nào cũng cần tất cả headings dài như nhau. Một quyết định nhỏ có thể gộp mục; một quyết định security-critical nên giữ đủ nội dung để review.

## 9. Template ADR có thể tái sử dụng

```markdown
# ADR-NNNN: <Decision title>

- Status: Proposed
- Date: YYYY-MM-DD
- Owner: <team/person>
- Scope: <services, clients, resources, environments>
- Review trigger/date: <condition or date>
- Related ADRs: <IDs or none>

## Context
<Problem, current state, affected flows and why a decision is needed.>

## Decision drivers
- <Security requirement>
- <Availability/performance requirement>
- <Interoperability/operational requirement>

## Constraints and assumptions
- <Known constraint>
- <Assumption + how it will be validated>

## Options considered
### Option A — <name>
- Benefits:
- Costs/risks:
- Conditions:

### Option B — <name>
- Benefits:
- Costs/risks:
- Conditions:

## Decision
<Chosen option, exact scope, policy boundary and exclusions.>

## Rationale
<Map the choice to the decision drivers.>

## Consequences
### Positive
- ...
### Negative
- ...
### Neutral / follow-up
- ...

## Security and privacy consequences
- Threats/controls:
- Residual risks:
- Data minimization:

## Operational consequences
- Dependencies/SLO:
- Metrics/alerts:
- Failure behavior:
- Runbooks/ownership:

## Implementation and migration
- Rollout:
- Compatibility:
- Rollback:

## Verification
- Tests:
- Evidence:
- Acceptance criteria:

## Review
- Owner:
- Approvers:
- Review trigger/date:

## References
- ...
```

Template nên được lưu ở nơi dễ discover và có owner. Nếu tổ chức có security decision template bắt buộc, dùng template chính thức thay vì tạo bản song song.

## 10. Cách đánh giá các phương án

ADR nên cho thấy các option được đánh giá theo cùng tiêu chí. Có thể dùng decision matrix, nhưng không nên giả vờ rằng mọi yếu tố đều đo được bằng một con số chính xác.

### 10.1. Xác định drivers và trọng số

Ví dụ cho Orders API:

| Driver | Priority | Cách kiểm chứng |
|---|---|---|
| Revocation sau grant revoke | Must | Revoke-to-denial integration test |
| Audience isolation | Must | Cross-resource negative test |
| Introspection availability | Must | Fault injection và SLO |
| P99 API latency | High | Load test với cache |
| AS capacity/cost | High | QPS/capacity model |
| Client compatibility | High | Contract tests |
| Privacy/data minimization | High | Response/log review |
| Operational simplicity | Medium | Runbook/on-call review |

Đánh dấu **must-have** riêng với tiêu chí có thể trade-off. Một option vi phạm security must-have không được thắng chỉ vì tổng điểm performance cao.

### 10.2. Dùng bảng so sánh có giải thích

Ví dụ:

| Option | Revocation | Request dependency | Latency | Operational cost |
|---|---|---|---|---|
| JWT offline | Thường tới `exp` nếu không có revocation check | JWKS/cache | Thấp sau warm-up | Key rotation và revocation gap |
| Opaque introspection mỗi request | AS state có thể được kiểm tra mỗi request | AS + token store | Phụ thuộc network/AS | QPS và availability cao |
| Opaque + bounded cache | Revocation bị giới hạn bởi cache/invalidation window | AS khi cache miss | Có thể thấp hơn | Cache consistency và TTL policy |

Bảng này chỉ mô tả trade-off tổng quát. Revocation semantics cụ thể còn phụ thuộc AS consistency, cache, event propagation và RS validation.

### 10.3. Không dùng tổng điểm để che security failure

Nếu audience validation không đúng, option đó phải bị loại hoặc sửa trước khi chấm performance. Nếu RS có thể fail-open khi introspection timeout, đó là một security constraint cần giải quyết, không phải một điểm trừ nhỏ trong weighted score.

### 10.4. Ghi lý do loại option

Option bị loại vẫn cần ghi ngắn:

- Không đáp ứng driver nào?
- Có thể dùng trong phạm vi nào khác?
- Điều kiện nào khiến cần đánh giá lại?

Điều này giúp nhóm sau không lặp lại một thử nghiệm đã thất bại hoặc không hiểu vì sao một giải pháp từng bị loại.

## 11. Các nhóm quyết định thường gặp trong opaque-token architecture

Một decision map giúp nhận diện những chủ đề cần ADR:

```mermaid
flowchart TD
    A[Token security architecture] --> B[Token profile]
    A --> C[Issuance policy]
    A --> D[Validation and introspection]
    A --> E[Authorization]
    A --> F[Lifecycle]
    A --> G[Storage and keys]
    A --> H[Operations]
    B --> B1[Opaque vs JWT / sender-constrained]
    C --> C1[Client, resource, scope, lifetime]
    D --> D1[Caller auth, cache, timeout, failure]
    E --> E1[Audience, tenant, object policy]
    F --> F1[Expiry, refresh, revocation]
    G --> G1[Token digest, encryption, key rotation]
    H --> H1[Metrics, incident, DR, migration]
```

Không cần một ADR cho mọi node. Tạo ADR cho những lựa chọn có ảnh hưởng độc lập; liên kết các ADR có dependency.

### 11.1. Token profile

Ghi:

- Opaque hay JWT access token.
- Bearer hay sender-constrained.
- Issuer và token type/profile.
- Resource/audience semantics.
- Token lifetime và claims/metadata contract.
- Compatibility requirements.

### 11.2. Issuance policy

Ghi:

- Client registration và grant types được phép.
- Scope request/consent/approved scope calculation.
- Resource indicators/audience.
- Token format selection.
- Access-token lifetime.
- Refresh token rotation/reuse behavior.
- Multi-tenant boundaries.

### 11.3. Validation và introspection

Ghi:

- Fixed introspection endpoint.
- RS caller authentication method.
- TLS/mTLS trust.
- `active` handling và metadata validation.
- Cache key, TTL, invalidation.
- Timeout/retry/circuit breaker.
- Fail-closed behavior.
- AS availability dependency.

### 11.4. Authorization

Ghi:

- Scope-to-authority mapping.
- Audience allowlist.
- Tenant/subject mapping.
- Object-level authorization.
- Client vs user principal semantics.
- Default deny behavior.

### 11.5. Lifecycle

Ghi:

- Expiry and clock skew.
- Refresh token rotation.
- Token/grant revocation.
- Logout semantics.
- Key/secret rotation.
- Cache invalidation and legacy token drain.

### 11.6. Storage and keys

Ghi:

- Raw token vs keyed digest.
- Encryption at rest.
- HMAC/KMS key lifecycle.
- Backup/restore.
- Access permissions.
- Audit and retention.

### 11.7. Operations

Ghi:

- Metrics/SLO/alerts.
- Capacity planning.
- Runbooks.
- DR and region consistency.
- Migration/cutover/rollback.
- Ownership and support.

## 12. Ghi quyết định về token format

Một ADR chọn opaque hay JWT phải nói rõ **vấn đề cụ thể**. Không dùng câu “opaque bảo mật hơn” hoặc “JWT scale tốt hơn” như kết luận đầy đủ.

### 12.1. Câu hỏi cần trả lời

- RS cần biết token state/revocation nhanh đến mức nào?
- Có chấp nhận AS dependency trong request path không?
- RS có network path đáng tin đến AS không?
- Token metadata nào cần giữ kín khỏi client?
- Có nhiều RS/audience và policy riêng không?
- Traffic và token cardinality ra sao?
- Cache có thể đáp ứng revocation SLO không?
- AS/token store có HA/capacity phù hợp không?
- Client có phụ thuộc decode JWT claims không?
- Có requirement sender-constrained token không?

### 12.2. Ví dụ các options

**Option A — JWT access token, offline validation**

- Lợi ích: RS verify chữ ký và claims cục bộ; ít remote calls.
- Chi phí: JWKS/key rotation, claim exposure, revocation gap nếu không có thêm mechanism.
- Phù hợp khi: short lifetime và revocation latency đến `exp` được chấp nhận.

**Option B — Opaque access token, introspection mỗi request**

- Lợi ích: RS nhận verdict từ AS/token state; metadata không cần encode trong token.
- Chi phí: AS/token store dependency, network latency, QPS và availability design.
- Phù hợp khi: revocation/state checks quan trọng và AS capacity đáp ứng.

**Option C — Opaque access token, bounded positive cache**

- Lợi ích: giảm remote calls trong khi giữ revocation delay có giới hạn.
- Chi phí: stale positive verdict trong cache window, invalidation complexity.
- Phù hợp khi: có revocation SLO rõ, cache TTL được giới hạn và AS outage policy được định nghĩa.

### 12.3. Phạm vi quyết định

Không ghi “toàn công ty dùng opaque” nếu quyết định chỉ áp dụng Orders API. Ghi:

- Client registrations nằm trong scope.
- Resource/audience cụ thể.
- Environment/region.
- Grant types.
- Cutover date hoặc rollout cohort.
- Exclusions và legacy compatibility.

## 13. Ghi quyết định về introspection contract

Introspection không chỉ là một URL. ADR cần xác định contract giữa RS và AS.

### 13.1. Các yếu tố cần chốt

| Concern | Câu hỏi quyết định |
|---|---|
| Endpoint | URL lấy từ trusted config nào? |
| Caller authentication | Client secret, private_key_jwt, mTLS hay workload identity? |
| Authorization | RS nào được introspect resource/token nào? |
| Request | Token truyền trong body theo contract nào? |
| Response | `active`, scope, aud, exp và principal fields nào cần? |
| Error | HTTP 401/403/429/5xx/timeout được phân loại ra sao? |
| Privacy | AS trả tối thiểu metadata nào? |
| Observability | Correlation, metrics và audit nào được ghi? |

### 13.2. Phân biệt token inactive với introspection failure

- HTTP 200 với `active:false`: AS đã trả verdict inactive.
- HTTP 401/403: có thể RS caller authentication/authorization sai.
- HTTP 429: caller/rate limit.
- HTTP 5xx: AS hoặc dependency lỗi.
- Timeout/DNS/TLS: không nhận được verdict đáng tin.
- HTTP 200 với malformed JSON hoặc sai field types: protocol/contract failure.

Không ghi tất cả các trường hợp thành `invalid_token`. ADR cần định nghĩa mapping tới 401/403/5xx và alert để on-call phân biệt user token invalid với AS integration failure.

### 13.3. Caller credential là asset riêng

RS introspection credential không phải access token của end-user. ADR phải nêu:

- Identity của từng RS.
- Credential method và storage reference.
- Permission scope tại AS.
- Rotation/overlap process.
- Audit và rate limit.
- Behavior khi credential bị revoke/rotate.

Ưu tiên identity riêng cho mỗi RS để giới hạn blast radius; nếu dùng shared credential, ADR phải giải thích lý do và compensating controls.

## 14. Ghi quyết định về scope, audience và principal

Một ADR cần làm rõ **ai được gọi API nào và thực thi hành động gì**. Không chỉ ghi “dùng scope-based authorization”.

### 14.1. Scope

Ghi:

- Scope names và semantics.
- Ai được request scope.
- AS tính granted scope từ request, consent, client và resource policy thế nào.
- RS map scope thành authority nào.
- Scope nào nhạy cảm hoặc cần step-up approval.
- Negative test chứng minh scope không bị mở rộng.

Ví dụ:

| Requested scope | Grant/policy | Effective scope |
|---|---|---|
| `orders:read` | Allowed | `orders:read` |
| `orders:read orders:write` | Client chỉ được read | `orders:read` |
| `orders:admin` | Không được đăng ký | Không cấp |

### 14.2. Audience/resource

Ghi:

- Resource identifier chính thức.
- Cách client request resource.
- AS kiểm tra client có quyền xin resource đó không.
- RS so audience với resource identifier nào.
- Một token có được dùng cho nhiều resource không và vì sao.
- Gateway/downstream propagation rules.

Không để client tự khai `aud` rồi AS phát token cho resource chưa được authorize.

### 14.3. Subject và client principal

Ghi:

- Token đại diện user hay workload.
- Namespace/issuer của subject.
- Client identity field nào được tin.
- Tenant context được lấy từ đâu.
- Cách xử lý service account và delegated user.
- Object-level authorization ở đâu.

Cùng một chuỗi `sub` từ hai issuer khác nhau không mặc nhiên là cùng một principal.

## 15. Ghi quyết định về expiration và revocation

Expiration và revocation liên quan nhưng khác nhau:

- **Expiration:** token tự hết hiệu lực sau thời điểm định trước.
- **Revocation:** authority chủ động làm token/grant không còn hợp lệ trước expiry.

ADR cần nêu:

- AT TTL theo resource/client/risk.
- RT lifetime và rotation.
- Clock skew/precision.
- Revocation granularity: token, grant, session, client.
- Revocation propagation và cache invalidation.
- Offline JWT behavior nếu còn tồn tại.
- Logout/security incident semantics.

### 15.1. Viết revocation requirement có thể đo

Không ghi “revoke ngay lập tức” nếu kiến trúc có cache. Viết theo SLO:

```text
Requirement:
  A revoked opaque access token must stop being accepted
  by all production Orders RS instances within 30 seconds.

Measurement:
  time(revoke committed) -> time(last RS denial)

Included delays:
  AS state propagation
  positive cache TTL
  invalidation delivery
  RS clock/processing

Exclusions:
  explicitly documented disaster mode only
```

Số 30 giây là ví dụ. SLO thực tế phải được security/business owner phê duyệt và kiểm chứng trong multi-region tests.

### 15.2. JWT và opaque có thể có revocation semantics khác nhau

Nếu JWT được verify offline, RS có thể tiếp tục accept token đến `exp` sau khi AS revoke grant. Opaque token qua introspection có thể nhận `active:false`, nhưng cache vẫn có thể trì hoãn verdict mới. ADR phải ghi rõ cả hai acceptance windows.

## 16. Ghi quyết định về caching và resilience

Đây là nhóm quyết định cần ghi rõ trade-off giữa availability, latency, QPS và revocation freshness.

### 16.1. Cache policy

ADR cần ghi:

- Cache positive, negative hay cả hai.
- Key composition: issuer, token fingerprint, resource/caller context.
- Positive TTL và negative TTL.
- TTL có bị giới hạn bởi token `exp` không.
- Invalidation event có được hỗ trợ không.
- Single-flight/request coalescing.
- Cache eviction, memory limits và multi-node behavior.
- Data encryption/access control nếu distributed cache.

### 16.2. Failure policy

Phân biệt:

- Token verdict inactive.
- AS caller unauthorized.
- AS rate limited.
- AS unavailable.
- Network/TLS/DNS failure.
- Malformed/ambiguous response.
- Local cache hit/miss.

ADR phải nêu từng failure class được xử lý thế nào, có retry không, timeout budget và khi nào request bị fail closed.

### 16.3. Không ghi “fail closed” rồi bỏ qua UX/operations

Fail closed là nguyên tắc bảo vệ authorization khi không có verdict đáng tin. Nhưng ADR vẫn cần mô tả:

- HTTP response cho client.
- Alert và dashboard.
- Retry/backoff/circuit breaker.
- Degraded mode có được phép không.
- Support/on-call action.
- Điều kiện khôi phục traffic.

Không tạo một “emergency allow” không có owner/expiry chỉ để giảm 401.

## 17. Ghi quyết định về token storage và cryptographic keys

ADR về storage phải mô tả cả cách tìm token record và lifecycle của key.

### 17.1. Raw token hay keyed digest?

Options có thể gồm:

- Lưu raw token được mã hóa.
- Lưu hash/digest không keyed.
- Lưu HMAC digest với key được quản lý riêng.

Đánh giá:

- Khả năng lookup theo token nhận từ RS.
- Hậu quả nếu database bị đọc.
- Hậu quả nếu HMAC key bị lộ hoặc mất.
- Key rotation và dual-read migration.
- Backup/restore.
- Performance/indexing.
- Khả năng hỗ trợ incident/revocation.

Không ghi “hash là an toàn” mà không nói loại hash, key management và threat model. Opaque token cần entropy cao; digest design không thay thế token generation an toàn.

### 17.2. Key separation

Ghi riêng purpose:

- HMAC lookup key.
- Encryption/wrapping key.
- JWT signing key nếu có JWT.
- mTLS client private key.
- DPoP key.
- Database TLS key/certificate.

Không tái sử dụng một key cho nhiều mục đích chỉ để tiện cấu hình. ADR nên nêu owner, KMS/HSM reference, versioning, rotation, revocation và recovery.

### 17.3. Backup và restore

Quyết định storage cần nêu:

- Snapshot/replica nào chứa token/grant data.
- Key version cần thiết để decrypt.
- Revocation events sau snapshot được replay thế nào.
- Restore có thể làm token revoked trở lại active không.
- Ai được quyền restore và ai review.
- RTO/RPO.

## 18. Ghi quyết định về multi-tenant và multi-region

Các quyết định này thường ảnh hưởng trực tiếp tới blast radius.

### 18.1. Multi-tenant

ADR cần ghi:

- Tenant context source-of-truth.
- Tenant binding trong grant/token metadata.
- Client/resource/tenant authorization matrix.
- Cache key có tenant context không.
- Introspection caller có được query cross-tenant không.
- Data isolation trong DB, cache, logs và backups.
- Support/admin access.

Không tin tenant ID chỉ vì nó xuất hiện trong request header hoặc custom claim chưa được AS xác thực.

### 18.2. Multi-region

ADR cần ghi:

- Token issuance region và introspection region.
- Token/grant state replication mode.
- Revocation consistency guarantee.
- Cache invalidation propagation.
- Behavior khi region partition.
- KMS/secret availability và key replication.
- Failover/DR restore và revocation reconciliation.

Nếu không thể đảm bảo immediate revocation trong partition, ghi rõ bounded window và risk acceptance. Không gọi eventual consistency là “real-time”.

### 18.3. Region failover

Ghi trigger chuyển region, authority được phép kích hoạt, DNS/service discovery behavior, credential availability, cache invalidation và test drill. Tránh để failover vô tình đổi issuer/audience semantics.

## 19. Decision owner, reviewers và approval

ADR phải xác định **ai chịu trách nhiệm quyết định** và ai cung cấp chuyên môn. “Team đã đồng ý” không đủ rõ khi có incident hoặc cần xem lại risk acceptance.

### 19.1. Vai trò gợi ý

| Vai trò | Trách nhiệm |
|---|---|
| Decision owner | Đảm bảo ADR đầy đủ, đưa ra đề xuất và duy trì review |
| Architecture reviewer | Đánh giá fit với kiến trúc và dependencies |
| Security reviewer | Đánh giá threat, trust boundaries, residual risk |
| AS owner | Xác nhận issuance, introspection, revocation và key behavior |
| RS/API owner | Xác nhận validation, authorization và failure behavior |
| Platform/SRE | Xác nhận capacity, availability, monitoring và DR |
| Privacy/data owner | Xác nhận data minimization, retention và access |
| Approver/risk authority | Chấp nhận quyết định hoặc risk exception theo mandate |
| Implementer | Thực hiện và cung cấp evidence |

Một người có thể đảm nhiệm nhiều vai trò trong nhóm nhỏ, nhưng cần ghi rõ role. Người viết ADR không tự động là approver.

### 19.2. Chọn approver theo impact

- Thay scope/audience policy: AS owner và RS/resource owner.
- Thay introspection credential model: AS security owner và platform identity owner.
- Thay revocation SLA: security/business owner, AS/RS/SRE.
- Thay token storage/key lifecycle: crypto/key custodian, database/platform và security.
- Thay privacy metadata: data/privacy owner.
- Chấp nhận fail-open/degraded access: risk authority được chỉ định, không chỉ người trực on-call.

### 19.3. Approval phải có phạm vi

Ghi rõ approval áp dụng cho:

- Environment nào.
- Client/resource/tenant nào.
- Thời gian nào.
- Assumptions nào.
- Risk nào được chấp nhận.
- Điều kiện nào làm approval hết hiệu lực.

Approval cho staging không tự động là approval production. Approval cho Orders API không tự động áp dụng Payments API.

## 20. Evidence: làm sao biết quyết định có cơ sở?

Một ADR tốt không chỉ ghi ý kiến. Nó liên kết tới bằng chứng phù hợp:

- RFC/specification hoặc security standard.
- Threat model và asset inventory.
- Load test, latency histogram, QPS forecast.
- Integration/contract tests.
- Revocation-to-denial measurements.
- Fault injection và chaos test.
- IAM/secret manager/KMS policy review.
- Privacy/data flow assessment.
- Pilot/canary results.
- Incident/operational evidence đã được sanitize.

### 20.1. Evidence phải đúng câu hỏi

| Claim trong ADR | Evidence phù hợp |
|---|---|
| Cache giảm introspection load | Load test với token reuse distribution |
| Revocation đạt 30 giây | Revoke-to-denial test trên mọi RS region |
| RS caller chỉ introspect Orders token | Negative authorization test bằng Payments identity |
| Không log raw token | Sentinel token scan qua logs/traces |
| Key rotation không downtime | Rotation drill với overlap/rollback |
| Fail closed khi AS outage | Fault injection, assert controller không chạy |
| Tenant isolation giữ nguyên | Cross-tenant integration tests |

Không dùng screenshot dashboard làm bằng chứng duy nhất nếu không có query, time window, environment và metric definition.

### 20.2. Ghi evidence link có version

Nếu evidence thay đổi theo thời gian, ghi:

- Test suite/build identifier.
- Commit/release version.
- Environment.
- Ngày chạy.
- Sample size/time window.
- Owner.
- Link tới report đã được access-control phù hợp.

Không nhúng raw token, secret hoặc PII vào test report.

### 20.3. Assumption phải có validation owner

Ví dụ assumption: “90% token requests có cache reuse trong 20 giây”. Ghi:

- Nguồn giả định: telemetry nào.
- Owner: team nào xác nhận.
- Validation deadline.
- Threshold khiến decision cần xem lại.

Nếu assumption không được xác minh, đánh dấu rõ là open risk.

## 21. Ghi residual risk và risk acceptance

Không ADR nào loại bỏ mọi risk. Phần residual risk cần trả lời:

- Risk nào còn lại?
- Vì sao không xử lý trong phạm vi hiện tại?
- Impact/likelihood/exposure là gì?
- Control bù trừ nào đang có?
- Ai chấp nhận?
- Chấp nhận đến khi nào?
- Trigger nào làm phải escalate hoặc xem lại?

### 21.1. Ví dụ residual risk

| Residual risk | Control bù trừ | Owner/trigger |
|---|---|---|
| Revocation chậm tối đa theo positive cache TTL | TTL bounded, invalidation event | Security owner; review nếu SLA đổi |
| AS outage làm request opaque cache miss bị từ chối | Multi-AZ AS, alert, runbook | SRE; review khi availability SLO breach |
| Legacy JWT còn sống đến exp | Short TTL, cutoff và drain | Identity owner; review khi có compromise |
| Shared KMS control plane là dependency | Dual control, audit, DR | Platform security; review khi key scope đổi |

### 21.2. Risk acceptance có expiry

Risk acceptance không nên vô thời hạn. Ghi ngày hết hạn hoặc condition-based expiry, người phê duyệt và remediation plan. Nếu đến hạn mà chưa xử lý, cần re-approve theo quy trình.

### 21.3. ADR không thay risk register

ADR giải thích quyết định. Risk register theo dõi risk, owner, due date và trạng thái remediation. Liên kết hai tài liệu để tránh một residual risk bị quên sau khi ADR accepted.

## 22. Consequences: ghi đủ positive, negative và neutral

Hệ quả nên chia nhóm để người đọc đánh giá cân bằng:

### 22.1. Positive consequences

- Có thể giảm thời gian token bị chấp nhận sau khi revoke.
- Metadata nhạy cảm không cần nằm trong bearer token.
- AS có thể thay đổi authorization state mà không phát hành lại JWT claims.
- Có thể tập trung policy và introspection audit.

Các lợi ích này chỉ đạt được nếu AS/RS/cache/authorization được triển khai đúng.

### 22.2. Negative consequences

- RS có thêm network dependency.
- AS/token store chịu thêm QPS.
- Introspection caller credential cần bảo vệ và rotation.
- Cache tạo consistency/revocation trade-off.
- AS outage có thể làm request không có verdict bị từ chối.
- Debugging có thêm protocol/error classes.

### 22.3. Neutral/follow-up consequences

- Cần client cache theo resource và scope.
- Cần dashboard riêng cho introspection.
- Cần update runbook và capacity model.
- Cần inventory endpoint, secret và token store.
- Cần contract tests khi thay AS/RS version.

Không ghi consequence chung như “tăng security” mà không chỉ rõ security property nào thay đổi.

## 23. ADR mẫu: dùng opaque token cho Orders API

Phần dưới là một **ADR minh họa**. Các số liệu, SLO, tên service và approval là giả lập. Khi áp dụng, phải thay bằng evidence và authority thực tế.

```markdown
# ADR-0042: Use opaque access tokens for Orders API

- Status: Accepted (illustrative)
- Date: 2026-12-05
- Owner: Identity Architecture
- Approvers: Orders API Owner, Identity Security Owner, SRE
- Scope: orders-web-v2, Orders API, production and staging
- Related: ADR-0043 (Introspection cache), ADR-0044 (Resource audience)
- Review trigger: revocation SLO change, AS topology change, capacity breach

## Context

Orders API currently accepts JWT access tokens and validates them offline.
The business requires a bounded time for a revoked user grant to stop being
accepted. The current offline path may accept an already-issued JWT until
its expiry unless an additional revocation mechanism is added.

## Decision drivers

- Enforce the Orders resource audience.
- Make grant revocation observable by the RS within the approved SLO.
- Avoid exposing authorization metadata in a client-readable token.
- Keep P99 API latency and AS load within service budgets.
- Preserve least-privilege RS-to-AS introspection access.

## Constraints and assumptions

- The AS can provide a highly available RFC 7662 introspection endpoint.
- Orders API has a stable workload identity.
- The initial cohort uses one Orders resource identifier.
- The illustrative revocation target is 30 seconds.
- Capacity assumptions must be verified in a production-like load test.

## Options considered

### A. Keep JWT offline validation
- Low request latency and no per-request AS call.
- Revocation gap remains until exp unless an additional mechanism is added.
- Does not meet the stated revocation requirement by itself.

### B. Opaque token with introspection on every request
- AS can provide a current active verdict for each request.
- Adds network latency and AS/token-store QPS.
- Requires strong AS availability and bounded timeout behavior.

### C. Opaque token with bounded positive cache
- Reduces introspection calls for repeated token use.
- Introduces a bounded stale-positive window.
- Requires cache TTL, invalidation and expiry enforcement.

## Decision

Issue opaque access tokens for the Orders API cohort. Orders API validates
them through the fixed AS introspection endpoint. Positive introspection
verdicts may be cached for at most 15 seconds and never beyond token exp.
The RS validates active state, Orders audience, required scopes and tenant
context before authorizing the operation. Introspection failures without a
trusted cached verdict fail closed.

## Rationale

Option C meets the revocation target while reducing repeated remote calls.
The cache window is shorter than the illustrative 30-second target, leaving
budget for state propagation and request processing. The AS remains the
authority for token state; the RS remains responsible for API authorization.

## Consequences

### Positive
- Token metadata need not be encoded in the bearer value.
- Grant revocation can be reflected through introspection.
- Orders audience and scope are checked at the resource boundary.

### Negative
- AS availability and token-store performance affect cache misses.
- Positive cache can delay observation of revocation.
- RS introspection credentials and cache metadata require protection.

### Follow-up
- Capacity test the AS at expected peak QPS.
- Add revoke-to-denial synthetic test across production regions.
- Add separate metrics for inactive verdicts and introspection failures.

## Security and privacy consequences

- Use a distinct workload credential for Orders API.
- Do not log Authorization headers, raw access tokens or full introspection
  responses.
- Return only metadata needed by Orders API.
- Enforce tenant/object authorization after token authentication.
- Residual risk: an already-cached positive verdict may remain usable until
  TTL expiry or reliable invalidation.

## Operational consequences

- Fixed endpoint and TLS trust are deployed from trusted configuration.
- Timeout/retry budgets and circuit breaker are bounded.
- No fail-open on introspection timeout or malformed response.
- Alert on latency, caller authentication errors, AS 5xx and cache age.
- Runbook covers AS outage, credential rotation and stale cache.

## Implementation and migration

- Start with an internal canary client.
- Verify response parsing and audience/scope mapping.
- Expand by approved client cohort.
- Freeze legacy JWT issuance after client compatibility is confirmed.
- Drain/revoke legacy JWTs before disabling their validator.

## Verification

- Active opaque token with correct audience/scope is accepted.
- Inactive, expired, wrong-audience and wrong-scope tokens are rejected.
- Orders RS identity cannot introspect an unrelated resource.
- AS timeout with cache miss does not create an authenticated principal.
- Revoked token is denied within the approved SLO.
- Raw test token does not appear in logs or traces.

## Review

- Owner: Identity Architecture
- Approvers: Orders API Owner, Identity Security Owner, SRE
- Review on: AS topology change, revocation SLO change or capacity breach
```

### 23.1. Vì sao ADR mẫu này hữu ích?

Nó nêu một quyết định cụ thể, giới hạn ở Orders API, chỉ ra options, giải thích cache TTL bằng revocation requirement và nêu rõ negative consequences. Nó cũng không đánh đồng `active:true` với authorization: RS vẫn kiểm tra audience, scope, tenant và object-level access.

### 23.2. Những phần phải thay trước khi dùng thật

- Status/approvers.
- Traffic, P99, cache reuse và AS capacity measurements.
- Revocation SLO được business/security phê duyệt.
- Token audience/scope contract.
- Timeout/retry/circuit breaker values.
- Credential method và secret reference.
- Test/build/evidence links.
- Rollout dates, owner và rollback conditions.

Không copy status Accepted hoặc approval giả lập vào ADR production.

## 24. ADR mẫu: lưu keyed digest cho opaque token

Một quyết định storage khác có thể ghi:

```text
Context:
  AS must look up opaque tokens during introspection.
  Database read exposure should not reveal reusable raw tokens.

Options:
  A. Store raw token encrypted.
  B. Store unkeyed digest.
  C. Store HMAC digest with versioned key.

Decision:
  Store HMAC digest using a dedicated key version.
  Keep raw token only during issuance/response and request processing.

Consequences:
  + A database-only read does not directly reveal raw bearer tokens.
  + Lookup remains deterministic for a given key version.
  - HMAC key availability and rotation become critical dependencies.
  - Dual-read/version migration and recovery tests are required.

Verification:
  - Raw token is not stored in database columns.
  - Wrong key version cannot silently map to another token.
  - Rotation preserves lookup for valid existing tokens.
  - Backup restore does not reactivate revoked grants.
```

Đây chỉ là outline. ADR thực tế cần nêu HMAC algorithm/key handling, digest schema, key version, dual-read duration, performance evidence và recovery authority. Không ghi key material vào ADR.

## 25. Cách ghi decision matrix cho opaque-token choices

Một matrix tổng hợp có thể giúp review nhanh:

| Decision area | Questions to record | Evidence |
|---|---|---|
| Token format | Opaque/JWT, bearer/PoP, resource profile? | Threat model, client compatibility |
| Issuance | Client, grant, scope, audience, lifetime? | AS policy tests |
| Introspection | Caller auth, endpoint, response fields? | Contract tests, AS audit |
| Cache | Positive/negative TTL, key, invalidation? | QPS and revocation tests |
| Failure | Timeout, 401/403, 429, 5xx, malformed response? | Fault injection |
| Authorization | Scope, audience, tenant, object rules? | Negative authorization tests |
| Storage | Raw token/digest/encryption/backup? | DB and key review |
| Key lifecycle | Purpose, rotation, retirement, recovery? | Rotation/recovery drill |
| Multi-region | Consistency, failover, RPO/RTO? | Region partition/DR test |
| Operations | SLO, metrics, alerts, runbook? | Dashboard and game day |
| Migration | Cohort, cutoff, drain, rollback? | Canary and acceptance report |

Matrix không thay nội dung ADR. Nó giúp reviewer kiểm tra nhanh những quyết định liên quan đã được ghi hay chưa.

## 26. ADR storage, discoverability và access control

ADR chỉ hữu ích nếu người cần có thể tìm được và biết bản nào đang có hiệu lực.

### 26.1. Lưu gần source hoặc trong decision repository

Có thể lưu:

- Trong repository service dưới thư mục `docs/decisions/`.
- Trong architecture repository dùng chung.
- Trong internal knowledge base có version history.
- Trong ticket system nếu hỗ trợ immutable history và search.

Chọn một source of truth. Nếu copy ADR sang nhiều nơi, ghi canonical link và tránh sửa bản sao.

### 26.2. Quy tắc discoverability

- ID/title thống nhất.
- Search theo service, resource, client, decision topic.
- Index trạng thái và related ADRs.
- Link từ design docs/runbooks tới ADR hiện hành.
- Có owner và review trigger.
- Có changelog/superseded link.

### 26.3. Access control và confidentiality

ADR có thể chứa topology, issuer aliases, security gaps và risk acceptance. Phân loại tài liệu theo sensitivity; không công khai nội bộ rộng hơn mức cần thiết. Tuy nhiên, đừng biến ADR thành secret vault: không lưu credentials, raw tokens hoặc private keys.

### 26.4. ADR phải giữ lịch sử

Không rewrite file Accepted để thay đổi lựa chọn mà không có history. Dùng version control hoặc append-only decision log. Nếu sai chính tả, có thể sửa editorially theo quy tắc repository; nếu thay semantics, tạo ADR mới hoặc revision được audit.

## 27. Review trigger và cách xem lại quyết định

ADR không phải văn bản “viết một lần rồi quên”. Mỗi quyết định cần có trigger làm nó được xem lại.

### 27.1. Trigger theo thay đổi kỹ thuật

- AS đổi token store, introspection endpoint hoặc deployment topology.
- Thêm RS/client/resource hoặc grant type.
- Thay audience/scope/tenant model.
- Thay cache TTL, invalidation mechanism hoặc cache backend.
- Rotate/revoke HMAC/KMS/mTLS/DPoP/signing key.
- Thay multi-region replication/failover.
- Thay Spring Security hoặc OAuth client/resource server library theo cách ảnh hưởng behavior.
- Thay issuer metadata hoặc token response contract.

### 27.2. Trigger theo vận hành/risk

- Revocation SLO bị breach.
- Introspection latency/QPS vượt capacity budget.
- AS outage gây ảnh hưởng vượt availability SLO.
- Có incident token theft, replay, cross-audience hoặc stale cache.
- Audit phát hiện credential dùng chung hoặc IAM quá rộng.
- Privacy review thay đổi metadata/retention requirements.
- Risk acceptance sắp hết hạn.
- Threat landscape hoặc regulatory requirement thay đổi.

### 27.3. Review định kỳ

Ngoài event triggers, owner có thể đặt lịch review theo risk tier:

| Decision criticality | Review cadence minh họa |
|---|---|
| Critical trust/key/revocation decision | Mỗi 6–12 tháng hoặc khi có trigger |
| High-impact API/security decision | Hàng năm |
| Local implementation choice | Khi có major change |

Cadence là gợi ý; policy tổ chức và risk appetite quyết định lịch chính thức.

### 27.4. Kết quả review

Review có thể:

- Giữ nguyên quyết định và ghi ngày/evidence mới.
- Mở ADR sang trạng thái Revisited trong khi đánh giá.
- Tạo ADR mới để supersede.
- Deprecate khi capability không còn dùng.
- Rejected nếu proposal thay đổi không được chấp nhận.

Không đổi status chỉ để làm dashboard trông sạch. Ghi lý do và link decision mới.

## 28. Supersede và quản lý thay đổi

Một ADR mới thay thế ADR cũ cần giải thích **điều gì đã thay đổi khiến lựa chọn cũ không còn phù hợp**.

### 28.1. Supersession record

```yaml
id: ADR-0058
title: Reduce Orders introspection positive cache TTL
status: Proposed
supersedes:
  - ADR-0043
trigger:
  - revocation-slo-tightened
  - cache-invalidation-latency-increased
effective_scope:
  - orders-api
  - production
migration:
  - deploy-new-cache-policy
  - invalidate-existing-cache-entries
  - verify-revoke-to-denial-slo
```

Đây là metadata minh họa. Khi ADR-0058 được accepted, ADR-0043 chuyển thành Superseded và link tới ADR mới. Không xóa nội dung cũ.

### 28.2. Backward compatibility

Khi thay token/introspection contract:

- RS cũ có thể còn chạy trong rolling deployment.
- AS có thể cần support response fields trong overlap window.
- Cache entry cũ có thể còn tồn tại.
- Client có thể giữ AT cũ đến `exp`.
- Multi-region rollout có thể cập nhật không đồng thời.

ADR mới cần ghi versioning, overlap, cutoff, rollback và test mixed-version behavior.

### 28.3. Không thay đổi semantics bằng editorial update

Sửa typo hoặc link có thể là editorial change. Thay revocation SLA, audience rule, cache TTL, allowed client, token format hoặc failure behavior là substantive change; phải có review/approval theo policy.

## 29. Liên kết ADR với implementation

Một quyết định chỉ có giá trị vận hành khi implementation phù hợp với nó.

### 29.1. Link tới nơi thực thi

ADR có thể tham chiếu:

- AS policy/config source.
- RS security configuration.
- Secret manager/KMS reference (alias, không secret value).
- Database schema/migration.
- Tests và CI report.
- Dashboard/alert.
- Runbook.
- Rollout ticket và change record.

### 29.2. Kiểm tra drift

Ví dụ ADR accepted quy định:

```yaml
orders:
  introspection:
    positive-cache-ttl: 15s
    fail-open: false
    audience: https://api.example.test/orders
```

Implementation drift có thể là:

- Cache TTL production thành 5 phút.
- Một RS replica dùng endpoint khác.
- Audience validator bị bỏ qua trong một route.
- Retry policy vượt timeout budget.
- Fail-open được bật trong một environment.

ADR review hoặc config compliance check cần phát hiện những khác biệt này. Đừng tự động coi mọi config khác nhau là lỗi: có thể environment-specific, nhưng phải được ghi và approve.

### 29.3. Traceability

Từ ADR cần truy được:

```text
ADR -> implementation PR/change
    -> configuration version
    -> tests/evidence
    -> rollout/canary
    -> dashboard/alerts
    -> runbook
```

Ngược lại, một thay đổi production lớn nên link về ADR hoặc tạo ADR mới nếu thay đổi quyết định kiến trúc.

## 30. Cách viết quyết định khi còn uncertainty

Không phải lúc nào cũng đủ dữ liệu để chọn ngay. ADR nên làm lộ uncertainty thay vì giả vờ đã chắc chắn.

### 30.1. Decision pending evidence

Ghi:

- Câu hỏi còn mở.
- Options đang xem xét.
- Evidence cần thu thập.
- Owner và deadline.
- Điều kiện pass/fail.
- Phạm vi thử nghiệm.
- Rủi ro trong lúc chờ.

### 30.2. Time-boxed experiment

Ví dụ:

```text
Hypothesis:
  A 10-second positive cache reduces introspection QPS
  without breaching the 30-second revocation objective.

Experiment:
  7-day staging replay with production-like token reuse.

Measure:
  cache hit ratio, AS QPS, p99 latency, revoke-to-denial.

Decision date:
  after evidence review by AS, RS and security owners.

Stop condition:
  any cross-audience acceptance or revocation SLO breach.
```

Experiment không được dùng production data/credentials tùy tiện. Dùng test tokens, synthetic load và privacy-approved telemetry.

### 30.3. Reversible và irreversible decisions

- **Reversible:** dễ đổi bằng config hoặc code, migration nhỏ.
- **Costly-to-reverse:** cần client release, token drain hoặc data migration.
- **Hard-to-reverse:** đổi issuer/subject namespace, key architecture, persisted token format.

Quyết định càng khó đảo ngược càng cần evidence, stakeholder review và migration/rollback plan trước khi accepted.

## 31. Anti-pattern khi ghi ADR

### 31.1. “We chose X because it is more secure”

Không chỉ rõ security property, threat model và evidence. Viết lại: X giảm exposure nào, chống threat nào, residual risk nào vẫn còn.

### 31.2. Không ghi options đã cân nhắc

Người đọc không biết có giải pháp khác hoặc tại sao bị loại. Ghi ít nhất các option thực tế và lý do chọn/bỏ.

### 31.3. Chỉ ghi positive consequences

Opaque introspection không tự động rẻ, nhanh hoặc luôn available. Ghi network dependency, QPS, cache freshness và operational burden.

### 31.4. Ghi assumptions như facts

“AS luôn available” hoặc “token reuse 90%” phải có evidence/owner. Nếu chưa xác minh, đánh dấu assumption.

### 31.5. Không xác định scope

Một ADR có thể bị áp dụng nhầm cho tất cả clients/resources. Ghi exact scope và exclusions.

### 31.6. Không ghi owner/approver

Không biết ai duy trì hoặc ai đã chấp nhận risk. Ghi accountable owner và authority.

### 31.7. ADR Proposed bị xem như production policy

Status và approval gate không rõ. Ghi Proposed, sandbox-only scope nếu cần và production approval requirement.

### 31.8. Ghi approval mà không expiry cho exception

Risk tồn tại vô thời hạn. Ghi expiry/review trigger và remediation owner.

### 31.9. Sửa lịch sử thay vì supersede

Mất lý do cũ và audit trail. Tạo ADR mới liên kết ADR cũ.

### 31.10. Lưu secret trong ADR

Tài liệu được search/index/copy rộng, làm tăng exposure. Chỉ ghi secret alias/reference.

### 31.11. Dùng ADR làm runbook

Người on-call không biết thao tác. ADR ghi quyết định; runbook ghi các bước vận hành cụ thể.

### 31.12. Không liên kết evidence

Lựa chọn không thể kiểm chứng. Link test, report, metric query, security review và config version.

### 31.13. Không xem lại sau incident

Incident có thể chứng minh assumption sai. Tạo review trigger và cập nhật decision record bằng ADR mới nếu semantics thay đổi.

## 32. Checklist review một ADR về opaque token

### Context và phạm vi

1. Vấn đề và current state được mô tả rõ.
2. AS, RS, client, resource và environment trong scope được xác định.
3. Trust boundaries và data flows liên quan được chỉ ra.
4. Drivers và must-have security constraints được tách khỏi nice-to-have.
5. Facts, assumptions và unknowns được phân biệt.

### Options và decision

6. Có các phương án thực tế đã cân nhắc.
7. Ưu/nhược điểm của mỗi option được mô tả công bằng.
8. Lý do loại option được ghi.
9. Lựa chọn cuối cùng và exclusions rõ ràng.
10. Rationale map trực tiếp tới drivers.

### Token security

11. Token format/profile được nêu.
12. Issuer, client, resource và audience được xác định.
13. Scope calculation và authorization mapping rõ.
14. Subject/user/workload semantics rõ.
15. Expiration/clock skew được nêu.
16. Revocation granularity và latency/SLO được nêu.
17. Introspection endpoint/caller authentication được nêu.
18. Active state và response metadata validation rõ.
19. Cache key/TTL/invalidation được ghi.
20. AS outage/timeout/malformed response behavior được ghi.
21. Token store/digest/key/backup design được liên kết.
22. Tenant/object-level authorization được giữ.
23. Sender-constrained binding được đề cập nếu áp dụng.

### Consequences và governance

24. Positive, negative và neutral consequences đều có.
25. Residual risk và compensating controls được nêu.
26. Risk acceptance có owner và expiry.
27. Decision owner, reviewers và approvers được ghi.
28. Scope của approval không mơ hồ.
29. Related/superseded ADRs được liên kết.
30. Review triggers/date được xác định.

### Evidence và implementation

31. Claims quan trọng có evidence phù hợp.
32. Tests có positive và negative cases.
33. Revocation/failure behavior được fault test.
34. Capacity/latency assumptions được đo.
35. Implementation/config source được liên kết.
36. Rollout/cutover/rollback được mô tả.
37. Runbook/metrics/alerts có owner.
38. Không có raw token, secret, private key hoặc PII không cần thiết.
39. ADR status phản ánh đúng approval state.
40. Người không dự họp có thể hiểu quyết định mà không cần hỏi lại tác giả.

## 33. Kết luận

**Ghi lại quyết định là cách biến lựa chọn kiến trúc thành tri thức có thể kiểm tra và duy trì.** Một ADR tốt cho biết vấn đề, tiêu chí, assumptions, options, lựa chọn, hệ quả, residual risk, owner, approval và bằng chứng. Nó giải thích vì sao một quyết định được đưa ra trong bối cảnh cụ thể và điều kiện nào khiến nhóm cần xem lại.

Trong opaque-token architecture, những quyết định cần ghi thường xoay quanh token profile, issuance policy, introspection contract, scope/audience, principal mapping, expiration/revocation, caching/resilience, token storage/key lifecycle, multi-tenant isolation, multi-region consistency và operational ownership. Mỗi quyết định phải nói rõ trade-off: opaque token có thể hỗ trợ revocation qua AS nhưng tạo dependency; cache giảm QPS nhưng làm verdict stale; fail closed bảo vệ authorization nhưng ảnh hưởng availability; key separation giảm blast radius nhưng tăng quản lý lifecycle.

ADR không thay thế specification, threat model, runbook, risk register hay implementation tests. Nó liên kết các tài liệu đó để người đọc đi từ **lý do → lựa chọn → hệ quả → implementation → evidence**. Khi bối cảnh thay đổi, tạo ADR mới để supersede quyết định cũ, giữ lịch sử và cập nhật owner/review trigger. Cách làm này giúp hệ thống token security có thể tiến hóa mà không đánh mất lý do của những quyết định quan trọng.

## 34. Tài liệu tham khảo

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749.html): OAuth roles, grants, token endpoint và refresh token.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html): bearer token presentation và security considerations.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009.html): token revocation endpoint và semantics.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html): introspection request/response, active state và caller authorization.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707.html): resource-specific access token requests.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700.html): OAuth security best practices.
- [Michael Nygard — Documenting Architecture Decisions](https://cognitect.com/blog/2011/11/15/documenting-architecture-decisions): ADR format and rationale.
- [ADR GitHub organization — ADR templates and examples](https://adr.github.io/): lightweight architecture decision records and conventions.
- [MADR — Markdown Architectural Decision Records](https://adr.github.io/madr/): structured ADR template and status conventions.
- [OWASP — Threat Modeling Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Threat_Modeling_Cheat_Sheet.html): assets, threats, trust boundaries and risk.
- [OWASP — Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): secret lifecycle and access control.
- [NIST SP 800-30 Rev. 1 — Guide for Conducting Risk Assessments](https://csrc.nist.gov/pubs/sp/800/30/r1/final): impact, likelihood and risk assessment.
