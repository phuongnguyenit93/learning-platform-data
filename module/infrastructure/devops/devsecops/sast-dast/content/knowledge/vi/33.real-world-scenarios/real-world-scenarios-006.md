# Cùng một lỗi xuất hiện trong nhiều công cụ và nhiều bản triển khai

## 1. Bối cảnh: mười cảnh báo có phải mười lỗ hổng?

Dịch vụ **Orders API** của một doanh nghiệp SaaS giả định có endpoint tra cứu đơn hàng theo từ khóa. Nhóm DevSecOps chạy **Semgrep** trên pull request, **CodeQL** trên nhánh chính và **OWASP ZAP** trên ứng dụng staging. Sau một lần triển khai, bảng cảnh báo có nhiều dòng trông rất giống nhau: Semgrep phát hiện chuỗi SQL được ghép trực tiếp, CodeQL mô tả dữ liệu đi từ tham số HTTP đến JDBC query, ZAP ghi nhận phản hồi đáng ngờ khi kiểm thử tham số tìm kiếm. Trong cùng tuần, các môi trường **staging**, **canary** và **production** không đồng nhất phiên bản.

Nếu cộng tất cả cảnh báo, đội vận hành báo “10 lỗ hổng”. Nếu gộp vội và đóng một ticket khi staging được sửa, dashboard lại báo “đã giải quyết 100%”. **Cả hai cách đều sai** nếu không xác minh: tín hiệu nào có chung root cause, tín hiệu nào là vấn đề độc lập, build nào thực sự chứa mã lỗi và môi trường nào đã chạy bản sửa.

Đây là tình huống thuộc chương **Tình huống thực tế**, bài **“Cùng một lỗi xuất hiện trong nhiều công cụ và nhiều bản triển khai”** của module **DEVSECOPS_SAST_DAST**: phân biệt SAST và DAST, kiểm chứng lỗ hổng bằng Semgrep, CodeQL, OWASP ZAP và tích hợp các kiểm tra vào CI/CD. Bài cung cấp một **case study xuyên suốt**, không chỉ liệt kê tính năng riêng của từng scanner.

> **An toàn và độ tin cậy:** Tất cả tên miền, ID, build, log và số liệu là giả lập; không có thử nghiệm nào thực sự được thực hiện. Chỉ kiểm tra DAST chủ động trong staging/lab được cấp phép với fixture vô hại. Không dùng payload khai thác SQL để đọc dữ liệu trái phép, không quét production hoặc canary khi chưa được phép. Ở production, ưu tiên chứng cứ triển khai/định cấu hình, kiểm thử chức năng read-only đã phê duyệt và xác minh từ chủ sở hữu.

### Mục tiêu học tập

Sau khi hoàn thành, bạn có thể:

1. Phân biệt **raw result**, **alert instance**, **canonical finding**, **root cause**, **affected deployment** và **remediation task**.
2. Chứng minh khi nào Semgrep, CodeQL và ZAP phản ánh **cùng lỗi** và khi nào không nên gộp.
3. Giữ đường dẫn bằng chứng từ source commit, scanner run, HTTP request đến bản build đang chạy.
4. Đối chiếu deployment bằng **immutable artifact digest**, không chỉ tag hoặc tên môi trường.
5. Xây dựng tiêu chí deduplication không làm mất tác động bảo mật theo role, API route và tenant.
6. Phân biệt **SAST confidence**, **DAST runtime observation** và **security impact đã xác minh**.
7. Xác minh lỗi SQL injection bằng dữ liệu và phép thử an toàn trong lab, đồng thời không xem một warning là proof of exploit.
8. Theo dõi sửa mã, merge, build, deploy và kiểm tra lại trên từng môi trường.
9. Thiết kế quality gates và báo cáo có đủ coverage, health, unresolved findings và residual risk.
10. Phân tích false positives, false negatives, alert reappeared, stale reports và hệ quả của scanner upgrade.
11. Tính số canonical issues và các deployment exposures theo nhiều đơn vị đếm khác nhau.
12. Bàn giao bản ghi triage, provenance, regression và các nhiệm vụ có owner cụ thể.

## 2. Kịch bản giả lập: Orders Search

Dịch vụ giả có một operation:

```http
GET /api/v2/orders/search?q=blue&limit=10 HTTP/1.1
Host: staging.orders.example.test
Authorization: Bearer <synthetic-lab-token>
Accept: application/json
X-Test-Run-Id: CASE-MULTITOOL-006
```

Đây là request minh họa trên domain `example.test`, không phải endpoint công khai để gọi. Người dùng đã đăng nhập được phép tra cứu **chỉ các đơn hàng cùng tenant**. Service được viết bằng Java/Spring JDBC, gọi một lớp query dùng chung. Tham số `q` từ URL phải được xử lý như **dữ liệu**, không phải một phần của cú pháp SQL.

Các chức năng liên quan:

| Thành phần | Vai trò | Ranh giới |
|---|---|---|
| `OrdersController.search` | Nhận `q`, xác thực đầu vào ở mức hình thức. | User-controlled input. |
| `OrderSearchService.search` | Quyết định tenant và truy vấn. | Authorization/business policy. |
| `OrderRepository.search` | Thực thi câu lệnh JDBC. | SQL interpreter/sink. |
| API gateway | Chuyển route, có thể có WAF/rate limit. | Không thay kiểm tra backend. |
| Database | Chứa order synthetic ở lab, tenant A/B. | Data isolation. |
| CI | Semgrep/CodeQL scan mã theo commit. | Static evidence. |
| Staging ZAP | Gửi request theo test account và fixture. | Runtime evidence. |

### 2.1. Một root cause giả định

Phiên bản dễ gặp lỗi chứa code sau (đơn giản hóa):

```java
// CODE CỐ Ý KHÔNG AN TOÀN — chỉ dùng để hiểu finding.
// Không chạy với dữ liệu thật, không sao chép sang production.
public List<Order> search(
        Connection connection, String tenantId, String query)
        throws SQLException {

    String sql =
        "SELECT id, tenant_id, title FROM orders " +
        "WHERE tenant_id = '" + tenantId + "' " +
        "AND title LIKE '%" + query + "%'";

    try (Statement statement = connection.createStatement();
         ResultSet results = statement.executeQuery(sql)) {
        return mapOrders(results);
    }
}
```

**Nguyên nhân gốc:** `query` đến từ tham số HTTP, được nối vào string SQL và chuyển tới `Statement.executeQuery`. Việc tạo statement sau khi ghép chuỗi không tự bảo vệ truy vấn khỏi **SQL injection**. Nếu `tenantId` cũng được ghép chuỗi, đó là một điểm rủi ro bổ sung; dù tenant ID đến từ server-validated session, parameter hóa cả hai giá trị vẫn là phương án chuẩn.

**Không suy ngay tác động thực tế:** khả năng truy cập ngoài tenant, loại DB, quyền DB account, gateway behavior, escaping ở các lớp trước và các biến thể runtime phải được xác minh. Một code snippet gây nghi ngờ không tự chứng minh đã khai thác được.

## 3. Hai luồng chứng cứ: source và runtime

```mermaid
flowchart LR
    I["HTTP q parameter"] --> C["OrdersController"]
    C --> S["OrderSearchService"]
    S --> R["OrderRepository.search"]
    R --> DB[("JDBC database")]
    SG["Semgrep scan"] -. "Rule/code match" .-> R
    CQ["CodeQL analysis"] -. "Potential source-to-sink path" .-> S
    Z["ZAP authorized staging"] -. "Runtime request/response" .-> C
    DEP["Deployment manifests"] -. "Commit/digest mapping" .-> C
    TRI["Canonical issue record"] --> SG
    TRI --> CQ
    TRI --> Z
    TRI --> DEP
```

SAST dùng **source** và tùy khả năng công cụ có thể mô tả pattern hoặc dataflow; DAST dùng **HTTP behavior của một bản triển khai**. Deployment provenance là cầu nối quyết định giữa hai loại chứng cứ.

### 3.1. Những điều cần phân biệt

| Bằng chứng | Có thể hỗ trợ | Không tự chứng minh |
|---|---|---|
| Semgrep rule match | Có đoạn mã phù hợp pattern đáng ngờ. | Input có thể đến từ người dùng trong mọi runtime path. |
| CodeQL path | Một đường truyền dữ liệu từ source tới sink theo query/model. | Mọi precondition đều xảy ra hoặc exploit thành công. |
| ZAP alert | Runtime có phản hồi tương ứng với kiểm thử trên host/build nhất định. | Mọi deployment hoặc mọi tenant đều có tác động tương tự. |
| Gateway WAF block | Một lớp bảo vệ đã chặn request thử. | Code/backend đã được sửa. |
| Pull request đã merge | Source branch chứa bản vá. | Bản vá đang chạy ở canary/production. |
| Container tag `release-2.4.8` | Có nhãn vận hành. | Artifact bất biến và giống commit được scan. |
| Digest của image + SBOM | Bằng chứng artifact cụ thể. | Không có sai khác runtime configuration. |
| Retest staging hợp lệ | Lỗi không còn tái hiện trong phạm vi staging đã kiểm. | Canary/production chắc chắn an toàn. |

## 4. Timeline của tình huống

Giả sử thời gian đều ở **UTC** và mang tính minh họa:

| Mốc | Sự kiện | Bằng chứng |
|---|---|---|
| 02/11/2026 | Build `2.4.7` tạo từ commit `c47`, image digest `sha256:img47`. | CI signed/attested build record. |
| 03/11 08:10 | Semgrep trên `c47` cảnh báo ở `OrderRepository.search`. | SAST run `SG-301`. |
| 03/11 08:25 | CodeQL trên `c47` báo đường dữ liệu từ `q` đến `executeQuery`. | CodeQL run `CQ-771`. |
| 03/11 10:00 | Staging deploy image `sha256:img47`. | CD manifest. |
| 03/11 11:30 | ZAP lab scan staging với test user và fixtures; tạo runtime alert cần xác minh. | `ZAP-421`. |
| 04/11 | Canary chạy cùng digest `sha256:img47` nhưng không được active-scan. | Deployment image digest verified. |
| 04/11 | Production đang chạy `2.4.6`, digest `sha256:img46`. | Provenance có, mức ảnh hưởng mã chưa kiểm. |
| 05/11 | AppSec xác minh một root cause; tạo canonical issue `SEC-184`. | Triage + correlation log. |
| 07/11 | Merge bản vá `c48`, build `2.4.8` digest `sha256:img48`. | CI run và bản vá. |
| 08/11 | Staging deploy bản mới; SAST và kiểm thử hồi quy staging đạt. | `SG-315`, `CQ-790`, `ZAP-438`, test assertions. |
| 08/11 | Canary vẫn chạy `sha256:img47`. | CD inventory. |
| 10/11 | Canary mới cập nhật `sha256:img48`, chạy approved read-only/telemetry controls. | Deployment + verification records. |
| 10/11 | Production vẫn `sha256:img46`; chưa đủ chứng cứ phân loại. | `EXPOSURE_UNKNOWN`, owner follow-up. |

Đây **không phải** dữ liệu từ một công ty cụ thể. Các digest `sha256:img47` chỉ là nhãn tượng trưng trong bài; digest Docker/OCI thật là chuỗi SHA-256 đầy đủ.

### 4.1. Vì sao timeline quan trọng?

Một lần sửa `c48` ngày 07/11 không có nghĩa finding đã được khắc phục trong cả ba môi trường:

- Source/main: đã đổi, SAST phải chạy lại.
- Staging: bản mới đã deploy và retest.
- Canary: đến ngày 08/11 vẫn chạy bản cũ.
- Production: bản khác, cần kiểm tra cấu trúc mã/phụ thuộc và policy riêng.

**Một issue có thể có trạng thái source fixed nhưng vẫn có deployment exposure outstanding.** Không ép mọi thứ vào một cột `fixed: true`.

## 5. Phân biệt ba mức nhận dạng

| Mức | Câu hỏi | Đơn vị đếm |
|---|---|---|
| **Tool observation** | Scanner nhìn thấy gì ở run nào? | Raw Semgrep result, CodeQL path, ZAP alert. |
| **Canonical security issue** | Cùng nguyên nhân kiểm soát nào cần sửa? | `SEC-184`. |
| **Deployment exposure** | Artifact/config đang chạy ở đâu, còn bị ảnh hưởng không? | `SEC-184 × staging/canary/production × digest`. |

Mô hình quan hệ:

```text
Canonical issue SEC-184
  Root cause: unsafe construction of SQL in OrderRepository.search
  Observations:
    Semgrep SG-301: rule match at repository line
    CodeQL CQ-771: user input q -> SQL sink
    ZAP ZAP-421: suspicious runtime behavior on staging
    Manual LAB-012: authorized fixture-level verification
  Deployment exposures:
    staging sha256:img47 -> confirmed affected before fix
    canary sha256:img47 -> code-likely affected; runtime validation scoped
    production sha256:img46 -> unassessed/unknown until provenance review
    staging sha256:img48 -> fixed and regression-verified
```

Một **canonical issue** có thể có nhiều tool observations và nhiều deployment exposures. Số tool alerts, số issues và số môi trường còn ảnh hưởng là **ba KPI khác nhau**, không được cộng gộp.

## 6. Mẫu dữ liệu đầu vào của ba công cụ

Giả sử sau khi lọc noise, có bản kê sau:

| Observation ID | Tool | Build/target | Rule/route | Trạng thái ban đầu |
|---|---|---|---|---|
| SG-301 | Semgrep | `c47` | `java.sql.string-concat` tại repository | Likely pattern. |
| SG-302 | Semgrep | `c47` | Custom rule báo cùng sink theo method khác | Candidate duplicate. |
| CQ-771 | CodeQL | `c47` | User-controlled `q` → JDBC sink | Dataflow alert. |
| CQ-772 | CodeQL | `c47` | Đường dataflow bổ sung tới **cùng sink** | Candidate same root cause. |
| ZAP-421 | ZAP | Staging `img47` | `GET /orders/search?q=...` | Suspicious runtime alert. |
| ZAP-422 | ZAP | Staging `img47` | Cùng route/param qua session khác | Candidate duplicate, verify. |
| REV-012 | Manual review | `c47`, staging `img47` | Code + approved fixture | Correlation evidence. |
| GATE-014 | API gateway | Canary `img47` | Request rejected by WAF | Compensating control; not fix. |

Các ID và tên rule đều là **giả lập**. **Không** hiểu `SG-301` hoặc `CQ-771` là ID do công cụ thật phát hành hoặc kỳ vọng số alert tương ứng xuất hiện khi chạy một rule cụ thể.

### 6.1. Cần kiểm tra trước khi gộp

- SG-301 và SG-302 có thực sự cùng `executeQuery` sink/method không?
- CQ-771 và CQ-772 có cùng source-to-sink endpoint hay paths khác root cause?
- ZAP-421 và ZAP-422 có cùng endpoint, param, role, tenant, build và hành vi không?
- Gateway GATE-014 có chỉ là WAF deny, không phản ánh backend đã nhận input?
- Có một report nào là stale, failed hoặc thuộc build khác không?
- Đã loại các trường hợp URL/role/tenant **khác authorization boundary** chưa?

Chỉ sau đó mới gắn liên kết **duplicate/corroborating evidence**. Các dòng nên còn nguyên, không xóa raw results.

## 7. Khi nào coi nhiều alert là một canonical finding?

Một heuristic đáng kiểm toán:

1. **Cùng ranh giới bảo mật bị vi phạm:** untrusted search string được coi như cú pháp SQL.
2. **Cùng sink và cơ chế sửa:** `OrderRepository.search` tạo SQL bằng nối chuỗi; sửa thành bound parameters.
3. **Cùng trách nhiệm code:** một nhóm owner và một patch khắc phục trực tiếp.
4. **Cùng artifact lineage:** SAST ở `c47` và DAST ở build chứa đúng `c47`.
5. **Cùng điều kiện kiểm thử:** ZAP request đến đúng handler, role/tenant/fixture hợp lệ.
6. **Bằng chứng không mâu thuẫn:** source mapping, runtime trace, release manifest nhất quán.
7. **Trường hợp khác phải tách:** sink khác, policy khác, dữ liệu nhạy khác hoặc remediation độc lập.
8. **Người review có quyền tách/merge lại:** liên kết phải có confidence, reason và audit.

**Quy tắc:** “Cùng CWE” hoặc “cùng URL” **chưa đủ**. Hai SQLi ở hai query sinks có thể cần hai canonical findings nếu mỗi lỗi sửa độc lập, cho dù cùng CWE-89.

## 8. Khi nào không được gộp?

| Hai cảnh báo trông giống | Lý do nên xem là riêng |
|---|---|
| SQLi ở `searchOrders` và ở `exportInvoices` | Khác sink, khác function và remediation ownership. |
| BOLA trên `/orders/{id}` và `/payments/{id}` | Khác object policy, khác tác động dữ liệu. |
| Tham số `q` trên production cũ và staging mới | Có thể là cùng root cause, nhưng **exposure per deployment** phải tách. |
| CodeQL phát hiện query từ test code, Semgrep ở production source | Scope/asset không tương đương. |
| ZAP alert qua WAF và backend code flow | WAF behavior có thể là một vấn đề riêng/false attribution. |
| XSS trong email template và trong browser-rendered page | Khác context/encoding sinks. |
| Hai endpoints dùng shared library nhưng có authorization/DB privilege khác | Có thể chia manifestations/risk records riêng dù cùng patch. |
| Cùng endpoint nhưng hai independent taint sources vào hai sinks | Cần chứng cứ để quyết định tách. |

**Dedupe không được làm mất khả năng ưu tiên các môi trường có mức độ phơi nhiễm cao.** Có thể quản lý một patch root cause nhưng nhiều remediation/deployment tasks.

## 9. Vì sao fingerprint không phải khóa tuyệt đối?

SARIF `ruleId`, `partialFingerprints` và đường dẫn giúp nền tảng theo dõi alert qua thay đổi mã; chúng không phải định nghĩa tuyệt đối của một vulnerability. Refactor có thể chuyển `OrderRepository.java:102` thành `OrderSearchRepository.java:158` dù sink và rủi ro giữ nguyên.

Một thuật toán correlation nên xem:

- Repository và component ownership.
- Canonical rule class, CWE khi phù hợp.
- AST/function/dataflow/source/sink context.
- File rename/move/line mapping theo commit history.
- Stable alert ID do vendor cung cấp khi có.
- Runtime route/method/parameter và principal/tenant.
- Artifact digest, branch và deployment environment.
- Reviewer decision với version của matching logic.

Không ghi đè fingerprint hoặc xóa event logs để khiến dashboard nhìn ổn. Nếu tool upgrade làm `SG-301` mất và `SG-999` xuất hiện, ghi `POTENTIAL_REKEY` rồi điều tra trước khi phát biểu lỗi đã fixed và lại introduced.

## 10. SAST không gắn trực tiếp với môi trường đang chạy

Khi Semgrep/CodeQL scan commit `c47`, họ phân tích **source tree** và cấu hình. Muốn kết luận một deployment có chứa lỗi phải nối qua chuỗi:

```mermaid
flowchart LR
    SRC["Commit c47"] --> CI["Reproducible CI build"]
    CI --> ART["OCI image digest img47"]
    ART --> DEP1["Staging deployment"]
    ART --> DEP2["Canary deployment"]
    DEP1 --> T1["DAST runtime evidence"]
    DEP2 --> T2["Approved read-only/telemetry evidence"]
```

Cần chứng minh:

1. Build record gắn commit/submodule/dependencies chính xác.
2. Artifact digest thuộc image đã phát hành.
3. Deployment thực sự chạy digest đó, không phải tag mutable.
4. Entry point và code path liên quan được bao gồm trong artifact/config.
5. Runtime flags, DB privilege, edge policy và auth conditions có thể ảnh hưởng exploitability.
6. Các sidecars/gateway/proxies có thể tạo hoặc che alerts.
7. Một service có nhiều replicas/revisions cần kiểm tra tỷ lệ traffic/canary.
8. Scan report thuộc commit đó và không phải cache cũ.

**SBOM và signed provenance** có ích, nhưng không thay runtime validation; một binary có method vulnerable chưa chắc mọi request trong production đều có thể chạm đến.

## 11. Tác động của mỗi môi trường không giống nhau

| Deployment | Digest giả lập | Exposure | Bằng chứng | Phân loại ngày 04/11 |
|---|---|---|---|---|
| Staging | `img47` | Chỉ test accounts và synthetic data | ZAP + worker logs + same code digest | `CONFIRMED_IN_LAB`. |
| Canary | `img47` | Một phần người dùng/test traffic tùy rollout | Digest chung; WAF có deny; chưa active probe | `CODE_AFFECTED_RUNTIME_UNVERIFIED`. |
| Production | `img46` | Có thể là public/customer traffic | Version khác; chưa xác minh source lineage | `UNKNOWN_REQUIRES_REVIEW`. |

Không gán `production vulnerable` chỉ vì staging báo lỗi: production có thể chạy code khác. **Cũng không gán production safe** vì nó chưa được scan. Cả hai suy luận đều vượt bằng chứng.

### 11.1. Thông tin deploy tối thiểu

```yaml
# Schema case study nội bộ, không phải GitOps/OCI chuẩn.
deployment_observation:
  service: "orders-api"
  environment: "canary"
  deployment_id: "canary-rollout-20261104"
  image_digest: "sha256:<full-real-digest-required>"
  source_commit: "c47-example"
  config_revision: "<config-sha>"
  authn_policy_revision: "<policy-sha>"
  gateway_revision: "<gateway-sha>"
  rollout_percentage: "10% (example, must verify)"
  observed_at_utc: "2026-11-04T11:00:00Z"
  evidence_ref: "<restricted-deployment-manifest>"
  state: "CODE_AFFECTED_RUNTIME_UNVERIFIED"
```

Dấu `<...>` là placeholders; một hồ sơ thật phải có digest/commit đầy đủ. Tỷ lệ rollout không nên đoán khi scheduler đã có traffic split hoặc request routing khác.

## 12. Cách đọc Semgrep finding không vội kết luận

Một Semgrep rule theo Java có thể bắt pattern nối chuỗi SQL, hoặc rule taint phát hiện đường truyền dữ liệu theo rule pack/engine. Với code mẫu:

- `Statement.executeQuery(sql)` là vị trí thực thi query.
- `sql` được xây từ hai thành phần nối chuỗi, trong đó `query` do user kiểm soát.
- SAST có thể highlight string building, không nhất thiết xem được authentication session.
- Một rule kiểu pattern có thể cảnh báo SQL được nối từ **hằng số an toàn**; cần triage source.
- Một custom rule chỉ nhận `executeQuery` có thể tạo nhiều false positives vì parameterization ở nơi khác.
- `semgrep scan` local và `semgrep ci` policy/platform có targeting, engines và exit semantics khác.

**Bước đọc tối thiểu:**

1. Capture Semgrep version, engine, rule ID/version, config digest.
2. Capture repository commit và language/targets.
3. Đọc matched code context + data origin.
4. Xác minh file không là test/generated/vendor code ngoài scope.
5. Xem có ignore, timeout, skip hoặc incomplete scan.
6. Link source sink với canonical issue nếu chứng cứ đủ.
7. Nếu rule sai dương, giữ verdict và logic exception cụ thể.
8. Không tắt toàn bộ SQLi rules chỉ để giảm alerts trùng.

Nguồn tham khảo: [Semgrep CLI Reference](https://semgrep.dev/docs/cli-reference), [Semgrep rules](https://semgrep.dev/docs/writing-rules/overview).

## 13. Cách đọc CodeQL path khác Semgrep match

CodeQL Java query pack có các truy vấn phân tích luồng dữ liệu và một số truy vấn SQL injection. Trong case giả lập, tool có thể báo:

```text
Source: parameter q at OrdersController.search
    -> OrderSearchService.search(query)
    -> OrderRepository.search(query)
    -> SQL string built by concatenation
Sink: Statement.executeQuery(sql)
```

**Đây là đường dataflow minh họa**, không khẳng định một CodeQL version nhất định sẽ nhận đúng method/line nếu thiếu extractor/query model. Kiểm tra:

- `database create` đã trích xuất Java/Spring code đầy đủ?
- Query pack/version và analysis category khớp?
- CodeQL path giải thích source → sink thế nào?
- Có sanitizer/validation thật ở một layer mà query chưa mô hình hóa?
- Có nhiều paths vào cùng sink hay nhiều sinks độc lập?
- Kết quả có ở branch `main` hay PR/unmerged code?
- SARIF có đủ `ruleId`, `locations`/`codeFlows` và result identifiers?
- Có lỗi query timeout/extraction hoặc report upload failed không?

**Hai paths tới cùng sink** có thể là hai đường khai thác tương đương của **một root cause**, nhưng cũng có thể là hai trust boundaries khác nhau. Dedupe phải dựa theo semantics, không theo số paths.

Nguồn: [CodeQL code scanning](https://docs.github.com/en/code-security/code-scanning/introduction-to-code-scanning/about-code-scanning-with-codeql), [CodeQL query help for Java](https://codeql.github.com/codeql-query-help/java/).

## 14. OWASP ZAP cho runtime: sự thật nào đã được quan sát?

Trên **staging được cấp phép** và có dữ liệu giả, tester chuẩn bị:

- User Alice tenant `north`, Bob tenant `south`, admin (nếu cần).
- Hai order fixtures synthetic và các expected results từ owner.
- Một URL `GET /api/v2/orders/search` có input `q` hợp lệ.
- Read-only query behavior baseline, status/content type/response shape.
- Gateway + app logs có correlation ID, token redacted.
- Kịch bản validation an toàn do service owner phê duyệt; không gửi payload nhằm lấy dữ liệu ngoài phạm vi.

Một ZAP alert nói có SQLi hoặc response anomaly **là bằng chứng scanner nghi ngờ**. Để xác minh:

1. Đảm bảo target build `img47` và đúng route.
2. Xác minh session Alice còn hợp lệ bằng protected `/me`.
3. Xác minh request tới backend handler, không chỉ WAF/login page.
4. Đọc evidence request/response đã redact, rule ID, risk và confidence.
5. Chạy positive/negative controls với synthetic input cho phép.
6. Xem server-side logs cho biết error hoặc query shape và tham số có được bind hay không.
7. Đối chiếu code sink và SAST paths; không kết luận từ status 500 đơn lẻ.
8. Tách `SCANNER_ALERT`, `RUNTIME_ANOMALY` và `VERIFIED_SECURITY_FINDING`.

**Không cần đưa mẫu SQL injection payload tấn công có khả năng đọc dữ liệu vào tài liệu** để đạt mục tiêu học này. Thử nghiệm khai thác chi tiết thuộc scope riêng do chủ hệ thống phê duyệt.

## 15. ZAP risk/confidence và business impact là các trục khác nhau

| Trục | Nguồn | Ví dụ |
|---|---|---|
| Rule classification | ZAP alert `pluginId`, `risk`, `confidence` theo phiên bản | “SQL Injection candidate — High risk/Medium confidence”. |
| Evidence quality | HTTP request/response, authenticated session, backend trace | “Đã xác minh request tới đúng query path”. |
| Exploit prerequisites | User role, input reachability, deployment, network | “Chỉ user đã đăng nhập được gọi search”. |
| Business impact | Data sensitivity, tenant breach, DB privilege, SLA | “Có khả năng ảnh hưởng dữ liệu order tenant khác; chưa chứng minh”. |
| Remediation ownership | Source component và deployment process | “OrderRepository owner + CD owners”. |

**High risk ZAP ≠ đã chứng minh khai thác Critical.** Semgrep severity hoặc CodeQL alert severity cũng không thay bằng chứng runtime và bối cảnh tài sản. Đặt một decision record riêng sau triage.

## 16. Một WAF chặn được phép thử không sửa mã

Ở canary, gateway có rule chặn một dạng request và ghi `403`. Đây có thể là **compensating control**; code `OrderRepository.search` vẫn nhận SQL chưa parameterized trong artifact `img47`.

Cách báo:

```text
Canonical issue SEC-184: OPEN
Source risk in c47/img47: confirmed from code lineage
Canary exploitation under tested edge path: blocked/unknown
Compensating control: gateway rule GATE-014
Control validation: limited to approved tested path
Residual risk: alternate route/bypass/reconfiguration still needs review
Remediation required: parameterized SQL in code + rollout
```

Không xóa finding vì WAF có một lần `403`. Ngược lại, không khẳng định exploitability cao nhất nếu chỉ có static evidence và WAF chặn kênh kiểm thử.

## 17. Runtime attribution: ZAP có tới đúng backend không?

Một HTTP response có thể đến từ:

- CDN cache.
- API gateway.
- WAF.
- Login redirect.
- Service mesh proxy.
- Application worker.
- Thậm chí fixture mock server khác.

Đối chiếu request ID xuyên:

```text
CI target:      orders-api staging / build img47
ZAP request:    CASE-MULTITOOL-006-REQ-17
Gateway log:    forwards to orders-api service instance 7
App trace:      controller.search -> repository.search
DB trace:       query execution with safe diagnostic metadata
ZAP response:   application/json from intended app
```

Những dòng trên là **dữ liệu minh họa**; không gắn token/SQL parameters chứa dữ liệu nhạy vào log. Nếu app trace vắng mặt và chỉ có WAF block, verdict phù hợp là `EDGE_BLOCKED / BACKEND_NOT_REACHED`, không phải `FIXED`.

## 18. Khi nào có đủ bằng chứng cho một canonical issue?

Nên dùng ba lớp:

| Mức | Nội dung | Kết luận |
|---|---|---|
| **Suspected** | Semgrep/CodeQL hoặc ZAP riêng lẻ, chưa đối chiếu | Candidate issue, triage required. |
| **Correlated** | SAST source/sink, build digest, ZAP route và trace khớp | Same root-cause evidence strengthened. |
| **Verified** | Chủ sở hữu/tester xác nhận vi phạm property theo policy trên fixture được phép | Canonical finding verified in bounded scope. |

Một pipeline có thể nâng confidence từ `SUSPECTED` lên `CORRELATED`, nhưng **không được tự đổi thành VERIFIED** nếu thiếu bước kiểm chứng điều kiện tác động. Mức độ tin cậy là thuộc tính có thể cải thiện theo evidence mới, không phải công thức cộng risk scores của ba tools.


## 19. Hồ sơ canonical finding phải giữ đủ các liên kết

Ví dụ một record nội bộ:

```yaml
# Minh họa mô hình dữ liệu triage, không phải output schema của scanner.
canonical_finding:
  id: "SEC-184"
  title: "Unsafe SQL construction in Orders search"
  security_property: "Untrusted q must not alter SQL syntax"
  cwe: "CWE-89"
  owner: "orders-api-team"
  affected_component: "OrderRepository.search"
  sink: "java.sql.Statement.executeQuery"
  first_observed_at_utc: "2026-11-03T08:10:00Z"
  state: "OPEN_CONFIRMED_IN_STAGING"
  confidence: "HIGH_AFTER_MANUAL_CORRELATION"
  risk_priority: "P1_PENDING_ENV_REVIEW"
  linked_observations:
    - {source: semgrep, id: "SG-301", commit: "c47"}
    - {source: semgrep, id: "SG-302", commit: "c47"}
    - {source: codeql, id: "CQ-771", commit: "c47"}
    - {source: codeql, id: "CQ-772", commit: "c47"}
    - {source: zap, id: "ZAP-421", deployment: "staging-img47"}
    - {source: zap, id: "ZAP-422", deployment: "staging-img47"}
  validated_manifestations:
    - "GET /api/v2/orders/search?q (staging; synthetic tenant)"
  deployment_exposures:
    - {environment: staging, digest: "img47", state: "CONFIRMED_IN_LAB"}
    - {environment: canary, digest: "img47", state: "CODE_AFFECTED_RUNTIME_UNVERIFIED"}
    - {environment: production, digest: "img46", state: "UNKNOWN"}
  remediation:
    fix_commit: "c48"
    action: "Use server-validated tenant and bound SQL parameters"
    fix_verified_on:
      - {environment: staging, digest: "img48", date: "2026-11-08"}
    verification_pending:
      - "canary"
      - "production lineage review"
  evidence_acl: "restricted-appsec"
```

**Những giá trị là giả lập.** `confidence`, `risk_priority` và `state` là trạng thái nội bộ chứ không phải enum của ZAP, Semgrep, CodeQL. Thông tin `fix_verified_on` chỉ chứng minh staging đã qua phép thử quy định; không được tự điền canary/production.

### 19.1. Không biến một ticket thành một máy ghi đè dữ liệu

Tách các collection: **canonical issues**, **observation links**, **deployment exposures**, **verification events**, **triage decisions**. Khi một ZAP alert bị xác minh là false positive, thay đổi **verdict của observation link**; không xóa kết luận root cause dựa trên source và những evidence khác nếu chúng vẫn hợp lệ.

## 20. Chuẩn hóa observation trước khi đối chiếu

Dữ liệu mỗi tool có hình thức khác, nhưng hệ thống correlation có thể tạo record chung:

```json
{
  "observation_id": "ZAP-421",
  "source_tool": "owasp-zap",
  "tool_version": "<pinned-version>",
  "run_id": "DAST-STAGING-20261103",
  "scanner_health": "COMPLETE",
  "scope_coverage": "AUTHENTICATED_SEARCH_ROUTE_VERIFIED",
  "artifact_digest": "<real-immutable-image-digest>",
  "branch": null,
  "commit_sha": "c47-example",
  "environment": "staging",
  "route_template": "GET /api/v2/orders/search",
  "input_location": "query:q",
  "rule_id": "<native-tool-rule-id>",
  "raw_alert_ref": "<restricted-evidence-ref>",
  "security_property": "untrusted-input-to-SQL-sink",
  "normalized_status": "CORRELATION_CANDIDATE"
}
```

Với SAST, `environment` có thể là `null`, `commit_sha` có ý nghĩa chính và `source_file/function/sink` cần ghi. Với DAST, `route_template`, principal, tenant, request ID, environment và digest trở thành bằng chứng trọng tâm. **Không copy nguyên access tokens hoặc payloads nhạy cảm vào kho correlation**.

### 20.1. Source-of-truth phải có giới hạn

- Raw SARIF/Semgrep JSON/ZAP JSON là nguồn cảnh báo, không phải canonical truth.
- Git/CI release record là nguồn provenance build, nhưng cũng có thể sai nếu artifact/tag bị thay.
- Cluster/CD inventory xác nhận image đang chạy, nhưng không chứng minh chính xác request routing.
- App traces/test fixture là nguồn xác minh runtime, không thay source review.
- Triage decision của AppSec có lý do và audit là nguồn **judgment**, không phủ nhận raw evidence.

## 21. Thuật toán correlation không nên chỉ so cùng CWE

Một flow thực tế:

```mermaid
flowchart TD
    A["Ingest raw tool alerts"] --> B{"Scanner run/coverage valid?"}
    B -- "Không" --> Q["Quarantine incomplete evidence"]
    B -- "Có" --> C["Normalize identifiers, source, route, build"]
    C --> D["Find candidate canonical issues"]
    D --> E{"Same trust boundary + sink/fix + provenance?"}
    E -- "Không" --> N["Create separate candidate issue"]
    E -- "Chưa chắc" --> M["Manual review; keep separate pending"]
    E -- "Có" --> F["Link as corroborating observation"]
    F --> G["Preserve raw alert + matching confidence"]
    N --> G
    M --> G
    G --> H["Map affected deployment digests"]
    H --> I["Triage risk and assign owner"]
```

**Điểm quan trọng:** một scanner run thất bại không khiến các cảnh báo cũ tự biến mất khỏi vấn đề đang mở. Và một warning mới không được tự gộp thành existing finding chỉ vì có cùng `CWE-89`.

### 21.1. Cách lưu quyết định matching

```yaml
match_decision:
  observation: "CQ-771"
  canonical_issue: "SEC-184"
  decision: "LINK_CORROBORATING"
  matching_dimensions:
    same_sink: true
    same_component: true
    same_security_property: true
    same_commit_lineage: true
    same_runtime_route: "not_applicable_for_SAST"
  confidence: "HIGH"
  reviewer: "appsec-peer-review"
  reviewed_at_utc: "2026-11-05T10:00:00Z"
  reversible: true
  reason: "Shared repository sink; same untrusted q flow"
```

Để phục vụ audit, khi unlink/merge/split phải ghi event mới, không xóa quyết định trước. Có thể dùng heuristic để gợi ý candidates nhưng cần reviewer cho case có tác động lớn, khác owner hay mâu thuẫn.

## 22. Phân tích tín hiệu mâu thuẫn: ba tình huống

### 22.1. Semgrep cảnh báo, CodeQL không thấy

Có thể do rule pattern false positive, query pack không bao phủ loại flow đó, extraction không đầy đủ hoặc nguồn thực sự an toàn. Cách xử lý: xem code origin/sink, CodeQL coverage/query errors, test fixture và loại rule. **Không coi thiếu CodeQL alert là “Semgrep sai”**.

### 22.2. CodeQL cảnh báo, ZAP không thấy

Có thể do route không được ZAP khám phá, user không có quyền, proxy/WAF chặn, request đã bị normalize, app chạy build khác, lỗi chỉ tồn tại trên branch hoặc test chưa tới điều kiện cần. **Không suy không tái hiện = code an toàn**. Ghi `DAST_NOT_REPRODUCED_WITHIN_TESTED_SCOPE` và tìm nguyên nhân.

### 22.3. ZAP cảnh báo, SAST không thấy

Có thể do code của thư viện phụ thuộc, reflection/dynamic SQL, generated code, language ngoài scanner scope, hệ thống đang chạy artifact khác, hoặc ZAP false attribution do gateway. Cần xác minh request/response, tracing, SBOM/deployed image và phép thử an toàn. **Không suy ZAP sai chỉ vì Semgrep/CodeQL im lặng**.

## 23. Các nguyên nhân false positive theo từng nguồn

| Nguồn | Tín hiệu giả thường gặp | Cần làm gì? |
|---|---|---|
| Semgrep | Rule nhận pattern concat nhưng dữ liệu là hằng hoặc query không tới sink. | Phân tích control/dataflow và code context. |
| CodeQL | Custom sanitizer/model chưa biết logic validation hoặc analyzer path không thể tới ở runtime. | Xem source-to-sink assumptions và path preconditions. |
| ZAP | WAF tạo lỗi khác biệt, session hết hạn, phản hồi cache, gateway 500. | Backend trace + positive/negative controls. |
| Correlator | Fingerprint trùng nhưng là hai sinks khác, hoặc file move làm ID đổi. | Manual lineage review, preserve raw IDs. |
| Deployment inventory | Tag trùng nhưng digest khác, cờ feature thay đổi. | Kiểm tra digest + runtime config. |

Một cảnh báo sai dương của **một công cụ** không làm **canonical finding** tự false positive nếu các bằng chứng còn lại vẫn chứng minh lỗi. Ngược lại, hai công cụ cùng báo có thể **cùng sai** vì dùng chung assumptions/ruleset hoặc cùng nhìn response do WAF gây ra.

## 24. Các nguyên nhân false negative khi chạy nhiều công cụ

- Semgrep chỉ chạy diff PR, bỏ source legacy.
- Semgrep `--timeout-threshold` bỏ tệp sau nhiều rule timeout.
- CodeQL database extraction không đủ Java/Kotlin/build tracing.
- CodeQL query suite không bao gồm query liên quan.
- ZAP không có test account đúng role/tenant.
- ZAP Import OpenAPI thiếu path params hoặc query giá trị phù hợp.
- ZAP chỉ passive scan, không có phép xác minh required behavior.
- Gateway chặn test traffic, backend chưa chạy query.
- Canary traffic split không đưa request vào phiên bản mong đợi.
- Staging build đã sửa, nhưng canary đang cũ.
- Upload SARIF bị lỗi, dashboard hiển thị kết quả từ commit trước.
- Fingerprint/tool update làm alert “mất” mà source chưa thay.

Vì vậy một báo cáo đầy đủ phải có **scanner health, coverage, build digest, rule/query profile, identity state và thời điểm quan sát** bên cạnh alert count.

## 25. Quy trình điều tra nếu ZAP evidence không khớp CodeQL sink

Một analyst nhận ZAP-421 (HTTP 500 sau test) và CQ-771 (dataflow SQLi), nhưng app log không có trace tới `OrderRepository.search`.

Quy trình:

1. Xác nhận ZAP HTTP request route/method, principal và parameter `q`.
2. Kiểm tra auth probe `/me` cùng phiên có thành công không.
3. Kiểm tra gateway log/trace ID, WAF và upstream routing.
4. Đối chiếu source commit với image digest đang chạy.
5. Xem 500 do DB call, gateway timeout hay lỗi khác.
6. Nếu request không tới handler, giữ `ZAP-421=UNATTRIBUTED_RUNTIME_ANOMALY`.
7. Vẫn giữ `CQ-771` và `SG-301` là code findings để triage riêng.
8. Không dùng 500 đơn lẻ làm exploit proof.
9. Nếu cần kiểm thêm, chỉ dùng synthetic staging fixtures trong scope đã cấp phép.
10. Khi tìm được root cause khác, tạo finding riêng, không ép ZAP alert vào `SEC-184`.

**Khả năng tái lập phải được ghi**, không chỉ “tôi thấy lỗi hai lần”. Retry 500 ở gateway có thể tạo ra cùng dạng body nhưng hoàn toàn không liên quan SQL sink.

## 26. Ma trận quyết định dedupe

| Trường hợp | Hành động | Lý do |
|---|---|---|
| SG-301 và CQ-771 cùng sink/commit | Link corroborating. | Một root cause được chứng thực từ hai góc SAST. |
| CQ-771 và CQ-772 hai paths vào cùng sink | Review rồi có thể link. | Số paths không là số vulnerabilities. |
| ZAP-421 staging khớp build/route/trace | Link runtime evidence. | Quan sát trên đúng artifact. |
| ZAP-422 session khác, cùng route/param/behavior | Link manifestation nếu controls đạt. | Tránh hai tickets không cần thiết. |
| SQLi khác ở `BillingRepository` | New canonical issue. | Sink và owner/remediation khác. |
| Canary chạy image giống staging | Map exposure riêng, **không tạo root cause mới**. | Một patch, hai deployments cần rollout. |
| Production image khác, source chưa kiểm | Exposure unknown. | Không suy affected/safe. |
| WAF block nhưng code vẫn lỗi | Keep issue; record control. | Chặn request ≠ fix code. |
| Fix verified staging nhưng canary cũ | Keep exposure canary open. | Đóng quá sớm sẽ bỏ sót. |
| Scanner rule upgrade đổi ID | Link lineage pending review. | Tránh false fixed/new counts. |

## 27. Phân loại mức ưu tiên theo từng deployment

Severity của lỗi code nên được triage theo tác động khả dĩ, còn mức ưu tiên xử lý thực tế còn phụ thuộc:

- Có external reachability không?
- Endpoint có yêu cầu authentication và role nào?
- Dữ liệu có nhạy cảm và chứa nhiều tenant không?
- DB account có quyền gì: chỉ select hay ghi/sửa?
- Input có đi tới sink ở build đang chạy không?
- Gateway/WAF/egress controls có tác dụng tới đường cụ thể nào?
- Có test evidence xác minh chưa?
- Số khách hàng/traffic bị ảnh hưởng, thời gian đã phơi nhiễm?
- Có cách giảm thiểu tạm có owner và TTL không?
- Có rollback/patch không làm gián đoạn dịch vụ?

Các nhãn **P0–P3** dưới đây chỉ là ví dụ quản trị nội bộ:

| Priority minh họa | Tình huống | Hành động |
|---|---|---|
| P0 | Đã xác minh rò dữ liệu quan trọng rộng, cần incident response. | Kích hoạt quy trình khẩn cấp theo tổ chức. |
| P1 | Root cause verified, endpoint nhạy, bản triển khai còn khả năng phơi nhiễm. | Ưu tiên patch/rollout và verify theo owner. |
| P2 | Code affected nhưng exploit prerequisites/edge controls làm rủi ro thấp hơn, vẫn tồn tại. | Lên lịch fix, giữ controls và đo residual risk. |
| P3 | Chỉ có low-confidence signal hoặc phạm vi test hạn chế. | Bổ sung bằng chứng/triage, không tuyên bố fixed. |

Không tự áp các bậc này làm chuẩn CVSS, EPSS hoặc quy định pháp lý. Nếu một finding mới là candidate, **priority to investigate** cũng khác **confirmed vulnerability severity**.

## 28. Sửa root cause: PreparedStatement và bind parameters

Một bản sửa minh họa cho Java/JDBC:

```java
// Ví dụ defensive programming; tối ưu SQL theo DB dialect thực tế.
public List<Order> search(
        Connection connection, String tenantFromVerifiedSession,
        String query) throws SQLException {

    if (query == null || query.length() > 100) {
        throw new IllegalArgumentException("invalid search query");
    }

    String sql =
        "SELECT id, tenant_id, title FROM orders " +
        "WHERE tenant_id = ? AND title LIKE ?";

    try (PreparedStatement statement =
             connection.prepareStatement(sql)) {
        statement.setString(1, tenantFromVerifiedSession);
        statement.setString(2, "%" + query + "%");

        try (ResultSet results = statement.executeQuery()) {
            return mapOrders(results);
        }
    }
}
```

**Các giá trị được bind**, nên user `query` không được chèn thành cú pháp SQL qua concatenation trong string statement. `tenantFromVerifiedSession` phải đến từ backend-validated identity/authorization context, **không lấy nguyên từ query/header client tự khai**.

Đoạn mã chưa hoàn thiện mọi vấn đề: `%` và `_` trong `LIKE` vẫn có nghĩa **wildcard** theo DB (có thể ảnh hưởng phạm vi tìm kiếm hoặc chi phí), nên nếu yêu cầu tìm literal substring cần xử lý escape ký tự `LIKE` theo **dialect/driver** đã chọn. Phải có giới hạn `limit`, timeout, indices, DB least privilege, xử lý phân quyền đối tượng và test dữ liệu nhạy.

### 28.1. Tại sao “escape dấu nháy” không phải giải pháp ưu tiên?

Tự nối chuỗi sau khi thay `'` bằng chuỗi escape thủ công dễ sai theo DB dialect, charset, encoding và các query contexts khác. PreparedStatement/parameterized queries tạo ranh giới rõ giữa **data** và **SQL code**. Với dynamic identifiers (tên bảng/cột/ORDER BY), không thể bind identifier như value; cần **allowlist** các options hợp lệ, không nối tùy ý user input.

## 29. Không chỉ sửa SQLi mà bỏ quên tenant isolation

Bản vá parameterized query ngăn input làm thay đổi cú pháp SQL; nó **không tự chứng minh** nghiệp vụ phân quyền đúng.

Các regression assertions cần có:

1. Alice chỉ nhận orders của tenant north.
2. Bob chỉ nhận orders tenant south.
3. Admin xem kết quả theo policy riêng (nếu được phép).
4. Guest bị từ chối trên search protected.
5. Request với input thông thường hoạt động đúng.
6. Query input được xử lý như dữ liệu, không làm thay cấu trúc SQL.
7. Không lộ lỗi DB stack trace/tên bảng qua response.
8. Limit/pagination không cho quét toàn bộ dữ liệu.
9. Query timeout và resource controls không gây ảnh hưởng dịch vụ.
10. Fix deployment không làm route/gateway thay nhầm.

Không dùng account production của người dùng để kiểm tra bất kỳ assertion nào. Fixture A/B phải là synthetic và được chủ hệ thống phê duyệt.

## 30. Chứng minh SAST sạch sau bản vá: cần đúng phạm vi

Trên commit `c48`:

- Semgrep scan cùng ruleset/rule IDs, so `c47` và `c48`.
- CodeQL tạo/analyze database mới hoặc theo workflow tương ứng, không dùng DB/report cũ.
- Xác minh code thực sự dùng `PreparedStatement` ở sink.
- Kiểm tra không còn path khác đi vào `Statement.executeQuery(sql)` bằng concat.
- Xem warnings, skipped files, timeouts và query errors.
- Các bản build phải include source/library patched.
- Giữ commit/ruleset/engine/DB/query pack metadata và scan timestamp.
- Xem alerts bị đổi fingerprint do refactor; không coi chúng tự biến mất vì patch.

**Kết luận phù hợp:** “Không còn cảnh báo tương ứng trên `c48` theo tool profiles đã kiểm, và source review xác nhận root cause được sửa”. Không nói “code không còn SQL injection nào” từ hai tools.

### 30.1. Một kết quả đáng nghi

Nếu CodeQL có `results: []` nhưng database extraction thiếu `OrderRepository`, phải ghi `COVERAGE_GAP`. Nếu Semgrep target bỏ file vì vượt size/timeout, không thể dùng report rỗng chứng minh patch. Scan complete và finding zero là hai thuộc tính độc lập.

## 31. Chứng minh DAST đã sửa: testcase và môi trường cụ thể

Trên staging digest `img48`, đội chạy **chỉ các request đã được cấp phép**:

1. Health, auth `/me` và target identity được xác minh.
2. Endpoint search với từ khóa synthetic bình thường trả dữ liệu tenant đúng.
3. Negative authorization tests dùng fixtures của tenant khác.
4. Kiểm tra DB/service diagnostic cho thấy query có bound parameters theo driver/tracing đã duyệt.
5. Kiểm tra response không phát exception/stack traces từ điều kiện input được cho phép.
6. Nếu ZAP alert cũ được retest, chỉ dùng phép kiểm an toàn thuộc scope staging, không tấn công production.
7. Chờ passive scan processing/report exporter hoàn tất.
8. Kết nối run ID, route, test role, build digest và logs.
9. Ghi các case không được kiểm và lý do.
10. Đánh dấu `FIX_VERIFIED_STAGING` **chỉ sau khi controls đạt**.

Một ZAP report không có alert mới nhưng không kiểm đúng input/role hoặc chỉ nhận 401 là **NOT_EVALUATED**, không phải fixed.

### 31.1. Ví dụ bằng chứng retest

```yaml
fix_verification:
  issue_id: "SEC-184"
  environment: "staging"
  artifact_digest: "sha256:<full-verified-digest>"
  source_commit: "c48-example"
  test_run_id: "DAST-STAGING-20261108"
  test_account: "synthetic-user-A"
  expected_behavior:
    - "only own tenant rows"
    - "input bound as SQL parameter"
    - "no information disclosure"
  observed:
    auth_probe: "PASS"
    positive_functional: "PASS"
    cross_tenant_denial: "PASS"
    safe_sql_parameterization_check: "PASS"
    zap_alert_coverage: "COMPLETE_WITHIN_APPROVED_TEST"
  reviewer: "appsec-and-service-owner"
  scope_limitation: "staging synthetic data only"
  decision: "FIX_VERIFIED_IN_STAGING"
```

Các giá trị PASS trong ví dụ **không phải kết quả chạy thật**; người học phải điền bằng chứng nếu áp dụng trong một lab được phép.

## 32. “Đã merge” không đồng nghĩa “đã rollout”

```mermaid
sequenceDiagram
    participant DEV as Developer
    participant CI as SAST + Build CI
    participant CD as Deployment system
    participant STG as Staging
    participant CAN as Canary
    participant PROD as Production
    DEV->>CI: Merge fix c48
    CI-->>DEV: Static scans and artifact img48
    CI->>CD: Attested image digest img48
    CD->>STG: Deploy img48
    STG-->>CD: Approved regression PASS
    Note over CAN: Still img47 until rollout
    CD->>CAN: Roll out img48
    CAN-->>CD: Digest and safe verification
    Note over PROD: Different image img46; lineage unknown
    CD->>PROD: Await separate review/decision
```

Cần tracking **deploy tasks per environment**, không chỉ một PR merged ticket. Nếu business owner hỏi “đã sửa ở production chưa?”, câu trả lời dựa trên digest/config/release lineage và approved verification, không lấy `main` là đủ.

## 33. Canary không phải staging thứ hai

Canary có thể có **traffic thật** với tỉ lệ nhỏ, route qua gateway khác, feature flags khác và backend replicas cũ mới song song. Vì vậy:

- Không chạy active SQLi probes lên canary chưa được phê duyệt.
- Có thể kiểm digest/replica rollout/status bằng CD system.
- Quan sát authorized read-only health/control endpoints và logs đã cho phép.
- Nếu canary img47 vẫn chạy, giữ `AFFECTED_CODE_PRESENT` ngay cả khi WAF chặn request thử.
- Khi canary nhận img48, cần kiểm tất cả replicas liên quan đã cập nhật.
- Kiểm tra route canary đến đúng version, không chỉ tag.
- Không bật tính năng bị lỗi trên một phần traffic trong khi báo toàn canary fixed.
- Đo risk exposure theo actual traffic và thời gian khi có dữ liệu tin cậy.

Không tự tính “10% rollout nghĩa là đúng 10% người dùng bị ảnh hưởng”: traffic routing, session pinning, geography và caching có thể khiến tỷ lệ thực khác.

## 34. Production: trạng thái chưa biết phải được công bố

Ở ngày 10/11, production chạy `img46`, khác digest staging/canary. Chưa đủ dữ liệu xác định `OrderRepository` có cùng code path nên trạng thái phải là `UNKNOWN_REQUIRES_REVIEW`.

Các bước được phép:

1. Lấy immutable deployment inventory/digest từ CD có quyền.
2. Liên kết digest với commit, dependency/SBOM và source branch.
3. Đọc code phiên bản production qua quyền repository đã cấp.
4. Đối chiếu repository method/sink, feature flags và gateway route.
5. Hỏi owner về cách triển khai query, cấu hình database least privilege.
6. Chỉ thực hiện non-invasive checks trên production nếu có authorization cụ thể.
7. Nếu không có kiểm chứng runtime, giữ `CODE_REVIEW_ONLY` và nêu giới hạn.
8. Nếu có dấu hiệu production bị ảnh hưởng, đưa vào incident/risk process theo policy.
9. Không dùng payload SQLi, brute force hay đọc dữ liệu thật khi chưa có phê duyệt.
10. Cập nhật status dựa trên bằng chứng, không dựa trên release label.

**UNKNOWN không bằng SAFE**. Việc “chưa scan vì lo tác động” là giới hạn phạm vi hợp lý và phải hiển thị công khai trong dashboard.

## 35. Trạng thái lỗi qua các bản triển khai

Một cách lưu **lifecycle theo deployment**:

```text
UNASSESSED
CODE_AFFECTED_RUNTIME_UNVERIFIED
RUNTIME_CONFIRMED_IN_APPROVED_TEST
MITIGATED_BY_COMPENSATING_CONTROL
FIX_BUILT_NOT_DEPLOYED
FIX_DEPLOYED_PENDING_VERIFICATION
FIX_VERIFIED
REGRESSION_SUSPECTED
REAPPEARED_AFTER_VERIFIED_FIX
OUT_OF_SCOPE_APPROVED
```

Đây là **schema nội bộ**, không thay thế state của platform security alerts. Có thể cùng lúc có:

```text
Canonical issue SEC-184: OPEN
Source c48: FIXED_AFTER_REVIEW
Staging img48: FIX_VERIFIED
Canary img48: FIX_DEPLOYED_PENDING_VERIFICATION
Production img46: UNASSESSED
```

Đừng ép toàn bộ thành `SEC-184.closed=true` cho đến khi policy quy định rõ điều kiện đóng và những exposure còn lại đã được giải quyết hoặc chấp nhận rủi ro đúng thủ tục.

## 36. Rollback và reappearance: không phải alert mới đơn thuần

Giả sử canary đã `FIX_VERIFIED` trên `img48`, nhưng rollback ngày 12/11 về `img47` do lỗi hiệu năng. Nếu issue vẫn có cùng root cause:

- Đây là **tái phơi nhiễm mã lỗi** sau một khoảng fixed.
- Có thể là **regression/reappearance** của deployment exposure.
- Không tạo một canonical issue mới chỉ vì rollback.
- Ghi event `REAPPEARED_AFTER_VERIFIED_FIX` ở deployment canary với digest/time.
- Kiểm lại runtime reachability/controls trước khi chấm impact.
- Đưa rollout fix trở lại và thiết lập gate không cho downgrade/rollback vào digest bị chặn nếu policy yêu cầu.

Ngược lại, nếu trước đó chỉ `FIX_DEPLOYED_PENDING_VERIFICATION`, không được gọi “reappeared after verified fix” vì chưa từng chứng minh fixed.

## 37. Ngoại lệ và residual risk phải gắn TTL

Trong khi chờ bản sửa canary/production, owner có thể áp mitigation tạm như gateway allowlist/rate limit hoặc tạm vô hiệu hóa tính năng. Một exception hợp lệ thường cần:

```yaml
# Mẫu exception nội bộ; không phải chuẩn CVSS.
risk_exception:
  issue_id: "SEC-184"
  environment: "canary"
  artifact_digest: "img47-example"
  temporary_control: "restrict search feature to approved tenants"
  owner: "orders-service-owner"
  approver: "security-risk-authority"
  accepted_residual_risk: "documented-with-limits"
  expires_at_utc: "2026-11-15T00:00:00Z"
  verification_method: "safe telemetry and policy tests"
  review_trigger:
    - "rollback"
    - "gateway policy change"
    - "exception expiry"
    - "new exploit evidence"
  state: "MITIGATED_NOT_FIXED"
```

Không coi `risk accepted` là `fixed` hoặc tự ẩn khỏi risk inventory. Exception hết hạn phải tạo hành động theo governance, không tự gia hạn im lặng.

## 38. Quality gate: ba trạng thái không được trộn

Một release gate tin cậy có ba tầng độc lập:

1. **Scanner health:** Semgrep/CodeQL/ZAP chạy thành công và report mới hợp lệ không?
2. **Required coverage:** source files/rules/DB extraction, API routes/roles/fixtures và target build đã được kiểm không?
3. **Finding/risk decision:** verified new/recurring blocker có được giải quyết hoặc exception hợp lệ không?

```mermaid
flowchart TD
    A["Commit/build artifact"] --> H{"All required scans healthy?"}
    H -- "Không" --> X["NOT_EVALUATED / BLOCK_OR_REVIEW"]
    H -- "Có" --> C{"Required scope covered?"}
    C -- "Không" --> Y["COVERAGE_GAP / BLOCK_OR_REVIEW"]
    C -- "Có" --> D["Normalize observations and dedupe"]
    D --> E{"Blocking canonical issue/exposure?"}
    E -- "Có" --> F["BLOCK or approved exception"]
    E -- "Không" --> G["PASS_WITHIN_VERIFIED_SCOPE"]
    D --> R["Update immutable evidence ledger"]
```

**Không** cho pipeline chuyển `report missing` thành `0 findings`, hoặc `WAF blocked` thành `SQLi fixed`. Giai đoạn deploy có thể bị chặn khi image digest nằm trong denylist của issue đã verified và chưa có exception.

## 39. Chặn đúng artifact, không chặn nhầm mọi build

Nếu chính sách cấm phát hành `img47` chứa lỗi đã xác minh, gate cần:

- Matching image digest, not just mutable tag.
- Xem stage/gate đúng service và deployment target.
- Đối chiếu canonical issue và affected version range theo evidence.
- Không đánh dấu `img46` safe nếu chưa kiểm; có workflow manual review khi affectedness unknown.
- Cho phép `img48` qua khi scan health/coverage đạt và policy blocker không còn.
- Chặn rollback về known affected digest trừ khi có emergency exception/incident procedure.
- Ghi approver, timestamp, run, exception scope/TTL và audit.
- Không ngăn các hệ thống không liên quan chỉ vì CWE giống nhau.

### 39.1. Pseudocode policy

```text
if artifact_provenance_invalid:
    BLOCK_PROVENANCE
elif required_scanners_unhealthy_or_reports_stale:
    BLOCK_REQUIRED_EVIDENCE
elif required_source_or_runtime_coverage_missing:
    REVIEW_COVERAGE_GAP
elif digest_matches_verified_affected_artifact and not valid_exception:
    BLOCK_KNOWN_AFFECTED_ARTIFACT
elif new_verified_blocker_on_this_release:
    BLOCK_SECURITY_POLICY
else:
    PASS_WITHIN_APPROVED_SCOPE
```

Đây là **logic minh họa**, không phải cấu hình chạy được cho GitHub/GitLab/Burp/ZAP và không mặc định production có thể auto-release. Policy thực phải được chạy trong trusted CI/CD context và có approver.


## 40. Pipeline minh họa: nối source scan với release và DAST

Một quy trình thích hợp cho case này:

```mermaid
flowchart LR
    PR["Pull request"] --> SG["Semgrep PR"]
    PR --> REV["Code review + tests"]
    SG --> M["Merge if policy allows"]
    REV --> M
    M --> CQ["CodeQL source analysis"]
    CQ --> BUILD["Build image and record digest"]
    BUILD --> STG["Deploy staging digest"]
    STG --> ZAP["Authorized scoped ZAP + auth checks"]
    ZAP --> TRI["Correlation/triage by canonical issue"]
    TRI --> GATE{"Release gate"}
    GATE -- "PASS" --> CAN["Canary rollout + digest verification"]
    GATE -- "BLOCK" --> FIX["Remediation / exception workflow"]
    CAN --> PROD["Production approval and evidence"]
```

**Mỗi box là bước nghiệp vụ, không phải một lệnh CLI cụ thể.** Không có giả định rằng Semgrep, CodeQL và ZAP luôn có sẵn license hoặc chạy với cùng cơ chế trên mọi CI. Pipeline thực phải pin versions, workflow permissions, scanner policies và target scopes.

### 40.1. Sample trusted run manifest

```yaml
# Internal CI evidence record — illustrative only.
security_run:
  ci_run_id: "RELEASE-20261108-001"
  service: "orders-api"
  source:
    commit: "c48-example"
    branch: "main"
    codeowners: "orders-team"
  artifact:
    image_digest: "sha256:<actual-digest>"
    build_provenance_verified: true
  scans:
    semgrep:
      run: "SG-315"
      state: "COMPLETE"
      critical_source_coverage: "VERIFIED"
      report_valid: true
    codeql:
      run: "CQ-790"
      state: "COMPLETE"
      database_extraction: "VERIFIED"
      report_valid: true
    zap:
      run: "ZAP-438"
      environment: "staging"
      target_artifact_match: true
      auth_and_route_coverage: "VERIFIED_WITHIN_SCOPE"
      passive_queue_complete: true
      report_valid: true
  canonical_issues:
    - id: "SEC-184"
      staging_verdict: "FIX_VERIFIED"
      canary_verdict: "ROLLOUT_PENDING"
      production_verdict: "UNASSESSED"
  gate:
    decision: "STAGING_PASS_ONLY"
    release_to_other_environments: "REQUIRES_PER_ENVIRONMENT_CHECKS"
```

Trường `report_valid=true` không có ý nghĩa nếu chỉ được developer tự điền trong repo. Collector/validator tin cậy phải xác minh file thật, run ID, scanner exit status, schema, commit, scope và upload receipt.

## 41. Không được dùng SARIF dashboard làm deployment inventory

SARIF phù hợp truyền đạt kết quả SAST và một số scanner khác; nó không nhất thiết chứa:

- Những replicas đang chạy artifact nào.
- Environment production đã deploy fix chưa.
- Session/role nào được ZAP sử dụng.
- WAF rule đã đổi lúc nào.
- Active scan có đến đúng backend không.
- Những fixtures tenant nào được kiểm.
- Residual risk do feature flags/DB permissions.

Vì vậy cần liên kết với **CD inventory, signed build provenance, test-case ledger và risk register**. Nếu source alert đã resolved trên default branch nhưng deployment cũ còn chạy, dashboard source-level có thể hiển thị “fixed” trong khi operation risk chưa được khép lại.

### 41.1. Một trường “latest deployed version” là chưa đủ

Với canary 10% traffic hoặc rolling deployments, có thể có hai ReplicaSets cùng lúc. Cần truy vấn **actual pods/revisions**, thời điểm quan sát, tỷ lệ rollout và route traffic. Không coi việc CD controller báo desired version `img48` là bằng chứng tất cả instances đều đã ngừng dùng `img47`.

## 42. Tính số alerts, canonical findings và deployment exposures

Giả sử nhập vào hệ thống những dòng **raw scanner findings** của mục 6:

- Semgrep: SG-301, SG-302 = **2**.
- CodeQL: CQ-771, CQ-772 = **2**.
- ZAP: ZAP-421, ZAP-422 = **2**.
- Manual REV-012 = **1 evidence record**, không phải alert scanner.
- Gateway GATE-014 = **1 control observation**, không phải finding.

Khi peer review xác nhận cả sáu scanner alerts cùng root cause và scope:

\[
RawScannerAlerts = 2+2+2=6
\]

\[
CanonicalIssues = 1
\]

Ngày 04/11 có các trạng thái:

```text
staging/img47: confirmed in authorized lab runtime -> 1 confirmed exposure
canary/img47: same affected code; runtime prerequisites unverified -> 1 code-affected record
production/img46: unknown lineage -> 1 unassessed record
```

Đây là **3 deployment records**, không phải “3 confirmed exploitable vulnerabilities”. Nếu báo **2 known code-affected deployments**, phải ghi rõ hai môi trường này cùng dùng artifact chứa root cause; chỉ staging có xác minh runtime theo test. Production vẫn **unknown**.

### 42.1. Vì sao `6 alerts ≠ 6 vulnerabilities`?

Một rule có thể đánh dấu vị trí concat, một query tìm đường dữ liệu vào cùng sink, một DAST alert mô tả tác động ở HTTP. Chúng giúp củng cố hoặc giới hạn đánh giá **một vấn đề**. Tuy nhiên nếu trong quá trình triage phát hiện hai sinks hoặc business boundaries độc lập, canonical count có thể trở thành 2 trở lên — số 1 là kết luận **sau review** của scenario, không phải quy tắc luôn đúng.

## 43. Tính coverage theo từng lớp

Ba mẫu số minh họa:

```text
Static source:
  Expected critical Java source files: 120
  Successfully analyzed by both required scan profiles: 118
  Missing due to skipped extraction/timeout: 2
  Static coverage = 118 / 120 = 98.33%

Authorized staging DAST:
  Required search operation-role-tenant cases: 12
  Validly executed and checked: 9
  Staging case coverage = 9 / 12 = 75%

Deployment provenance:
  Environments in inventory: 3
  Source/digest lineage fully reviewed: 2
  Provenance reviewed = 2 / 3 = 66.67%
```

**Đây là ví dụ tách biệt**, không phải dữ liệu tính từ timeline. Nếu quy định cần 100% kiểm các file critical và 12/12 authz cases, thì một báo cáo `0 High` vẫn **không đủ gate PASS**.

Đặc biệt, thiếu 2 source files chứa policy/sink hoặc thiếu 3 negative tenant tests có thể nguy hiểm hơn thiếu một số file không liên quan. KPI nên báo **required critical coverage** bên cạnh coverage toàn repo.

## 44. Báo cáo tiến độ theo thời gian: không trộn bốn mốc

Một issue có thể trải qua:

```text
03-Nov  First observed in Semgrep on c47
05-Nov  Canonical issue verified and assigned
07-Nov  Fix merged and image img48 built
08-Nov  Staging fix verified
10-Nov  Canary rolled out, checks in progress
Later   Production lineage and deployment reviewed
```

Các clock có nghĩa khác nhau:

| Mốc | Chỉ số |
|---|---|
| `first_seen_at` | Khi công cụ lần đầu quan sát within tracking scope. |
| `triaged_at` | Thời gian xác minh/ưu tiên ban đầu. |
| `fix_committed_at` | Thời gian source patch vào branch. |
| `fix_built_at` | Build artifact mới được tạo. |
| `fix_deployed_at(environment)` | Môi trường cụ thể nhận artifact. |
| `fix_verified_at(environment)` | Kiểm tra hợp lệ xác nhận sửa. |
| `last_affected_at(environment)` | Lần cuối được thấy phiên bản affected chạy. |
| `exception_expiry` | Hạn kết thúc risk acceptance/mitigation. |

**Không reset `first_seen_at` khi chuyển ticket hoặc đổi đường dẫn file.** Không đo remediation “đã xong” tại lúc merge nếu objective thực là giảm exposure trên môi trường đã triển khai.

## 45. Reopened và reappeared phải phân biệt

Ba tình huống:

1. **Manual reopen:** reviewer đánh dấu một alert false positive, sau đó đổi quyết định vì evidence mới. Đây là `REOPENED_BY_REVIEWER`, chưa chứng minh fix đã từng tồn tại.
2. **Reappearance after verified fix:** issue trên `img48` đã được verified fixed; rollback sang `img47` làm cùng rủi ro trở lại. Đây là `REAPPEARED_AFTER_VERIFIED_FIX` cho deployment.
3. **Identity churn:** Semgrep đổi rule ID hoặc CodeQL đổi fingerprint, tạo alert mới nhưng source chưa đổi. Đây là `REKEYED_OBSERVATION`, không phải new vulnerability hay regression.

Một dashboard tốt ghi riêng các counters và lưu **link cũ–mới** cho source alerts. Nếu tất cả được cộng vào “new findings”, ban quản lý sẽ hiểu sai chất lượng sửa lỗi.

## 46. Khi scanner và deployment report lệch nhau

| Dấu hiệu | Nguy cơ sai kết luận | Phương án điều tra |
|---|---|---|
| CodeQL main resolved, ZAP staging còn alert | Staging chạy digest cũ hoặc runtime issue khác. | So commit ↔ digest và route trace. |
| Semgrep vẫn cảnh báo sau PreparedStatement | Rule pattern overly broad, sink khác hoặc fix chưa build. | Đọc matched lines, query semantics, scan commit. |
| ZAP mất alert sau deploy nhưng mọi response 401 | Mất session/coverage chứ không phải fix. | `/me` positive control, auth probes. |
| CI upload SARIF lỗi | Dashboard hiển thị kết quả cũ. | Report schema, upload acknowledgment, category. |
| Canary 403 với mọi test | WAF/role/gateway chặn backend, chưa chứng minh fix. | Backend reached? Deploy digest? |
| Production chạy tag `latest` | Tag mutable, không biết source có patch. | Lấy actual OCI digest/provenance. |
| Scanner chạy trên PR nhưng deployment từ main cũ | Source analysis không gắn artifact deploy. | Dùng immutable build attestations. |
| Cùng URL xuất hiện trên hai tenants | Có thể hai authorization boundaries. | Test fixtures, identity và policy. |

Đừng sửa sự mâu thuẫn bằng cách **đóng thủ công alert ở tất cả hệ thống**. Các nguồn có thể đo những lát cắt hợp lệ khác nhau.

## 47. Mẫu cập nhật ngắn cho product, SRE và AppSec

Một báo cáo tình huống có thể viết:

> **SEC-184 — Orders search query construction (giả lập):** Sáu scanner alert instances từ Semgrep/CodeQL/ZAP đã được triage và liên kết tới **một root cause** trong `OrderRepository.search`. Staging `img47` có xác minh runtime bằng tài khoản/dữ liệu synthetic; canary cùng digest chứa mã ảnh hưởng nhưng chưa có phép kiểm runtime đầy đủ; production `img46` đang chờ review lineage, không kết luận safe/affected. Bản sửa parameterized SQL được merge tại `c48` và verified trên staging `img48`. Cần hoàn tất canary rollout/verification và production review trước khi đóng toàn bộ deployment risk. Các alert bị gộp về issue không bị xóa khỏi audit.

Đây là **bản mẫu**, phải đổi ID, trạng thái và bằng chứng theo run thực. Tránh thông điệp “100% fixed” nếu canary/production chưa được giải quyết. Khi có dữ liệu khách hàng hoặc dấu hiệu khai thác thực, dùng **quy trình incident response** theo tổ chức thay vì chỉ mở ticket thường.

## 48. RACI và quyền sở hữu khi cùng lỗi nhiều bản triển khai

| Vai trò | Trách nhiệm chính |
|---|---|
| **Application developer** | Sửa SQL construction, tạo unit/integration tests, review source. |
| **AppSec analyst** | Triage SAST/DAST, dedupe canonical issue, review risk/evidence. |
| **CI owner** | Scanner health/coverage, image provenance, report integrity. |
| **Staging test owner** | DAST test account, synthetic fixture, authorized retest. |
| **CD/SRE owner** | Deploy digest đúng, canary/production rollout, rollback controls. |
| **Gateway team** | Đánh giá WAF/edge controls và residual risk. |
| **Data owner** | Phê duyệt kiểm thử, sensitivity và impact boundary. |
| **Risk approver** | Ngoại lệ có hạn, tiêu chí closure, escalation. |

Một issue không nên có “owner=AppSec” cho mọi việc. AppSec sở hữu **triage và chứng cứ**; việc sửa code, rollout và kiểm soát dữ liệu cần owner của từng domain. Họp trạng thái nên dùng cả **canonical issue ID** và **deployment task IDs**.

## 49. Bài tập A — deduplicate mười dòng dữ liệu

Một bảng giả:

| Row | Công cụ/nguồn | Chứng cứ |
|---:|---|---|
| 1 | Semgrep | Concat `q` vào `OrderRepository.search`. |
| 2 | CodeQL | Source `q` → sink `OrderRepository.search`. |
| 3 | CodeQL | Đường khác, cùng JDBC sink trên Orders search. |
| 4 | ZAP | Runtime staging Orders search từ Alice. |
| 5 | ZAP | Cùng operation, session Bob, phản hồi tương đương. |
| 6 | Semgrep | Cùng `q` concat nhưng report từ ruleset khác. |
| 7 | Semgrep | `BillingRepository.export` có SQL concat riêng. |
| 8 | CodeQL | Path vào `BillingRepository.export`. |
| 9 | Gateway | WAF block request canary Orders search. |
| 10 | Deployment CD | Canary vẫn `img47`. |

**Câu hỏi:**

1. Có bao nhiêu scanner observations? (Các rows 1–8 = **8**.)
2. Có bao nhiêu canonical SQL issues nếu review xác nhận root causes khác nhau? (**2**: Orders và Billing.)
3. Row 9 có phải vulnerability không? (Không; là control/edge evidence.)
4. Row 10 có phải finding mới không? (Không; là deployment exposure/provenance.)
5. Vì sao rows 4 và 5 có thể chung issue nhưng vẫn cần giữ role-specific evidence?
6. Vì sao không gộp Billing chỉ vì cùng CWE?
7. Thiếu bằng chứng gì nếu ZAP request chỉ đến WAF?
8. Nếu rows 1–6 dùng report cũ, có còn giá trị cho build mới?
9. Cần những field nào để matching?
10. Nên có bao nhiêu owner/release tasks?

### 49.1. Đáp án định hướng

Rows 1–6 là **candidate observations cho Orders SEC-184**, rows 7–8 candidate cho **Billing issue riêng**; row 9 kiểm soát, row 10 thông tin triển khai. Hai issues không có nghĩa hai alerts hoặc hai environments; việc xác nhận cuối cùng phụ thuộc source sinks, deployments và quyền dữ liệu.

## 50. Bài tập B — xét trạng thái ba môi trường

Cho bảng:

```text
03-Nov:
  source c47: SAST suspicious + verified root cause
  staging img47: runtime verified with synthetic data
  canary img47: no active runtime test, WAF blocked a request
  production img46: source lineage unknown

08-Nov:
  source c48: fixed, full SAST scan with coverage
  staging img48: tested and verified
  canary img47: still old image
  production img46: unchanged
```

**Nhiệm vụ:**

1. Canonical issue `SEC-184` có thể đóng toàn bộ ngày 08/11 không?
2. Staging status là gì?
3. Canary có bản vá chưa? WAF có thay bản vá không?
4. Production có nên báo `SAFE`, `AFFECTED` hay `UNKNOWN`?
5. Scan Source `c48` giúp kết luận gì về `img47`?
6. Cần check nào cho ReplicaSet/traffic canary?
7. Nếu production vẫn chạy old code nhưng endpoint chưa reachable, nên ghi tác động thế nào?
8. Nếu staging retest bị 401 do session hết hạn, trạng thái fix verification có thay đổi không?
9. Phải lưu những bằng chứng nào cho việc gỡ gate?
10. Ai chịu trách nhiệm rollout/verification của từng môi trường?

**Đáp án:** Staging `FIX_VERIFIED`; canary `KNOWN_AFFECTED_CODE/ROLLOUT_PENDING`; production `UNASSESSED`. Canonical source fix đã merge nhưng deployment risk vẫn outstanding. WAF và 401 không chứng minh bản vá đã có hoặc test hợp lệ.

## 51. Bài tập C — tính metric khi một issue có nhiều cảnh báo

Dùng dữ liệu mục 6:

```text
Semgrep alerts: 2
CodeQL alerts: 2
ZAP alerts: 2
Manual review record: 1
Gateway control record: 1
Canonical confirmed issue: 1
Deployment records: 3
  staging: confirmed affected in lab
  canary: same affected code, runtime unverified
  production: unassessed
```

**Tính:**

- Scanner alert count = `2+2+2=6`.
- Canonical finding count = `1`.
- Total evidence records (nếu tính manual+gateway) = `8`, nhưng đây không phải “8 vulnerabilities”.
- Deployment records = `3`; không phải ba confirmed exploitable deployments.
- Confirmed runtime staging instances = `1` môi trường trong scope.
- Production unknown records = `1`; không đổi thành 0 risk.

Hãy viết một câu KPI không gây hiểu nhầm. Ví dụ: “Một canonical SQL issue được đối chiếu từ sáu scanner alerts; staging xác minh trong lab, canary cùng digest có affected code, production chờ lineage review”.

## 52. Bài tập D — phân loại scan kết quả trống và stale

Có các tình huống:

| Run | Tình trạng | Quyết định đúng |
|---|---|---|
| R1 | Semgrep `0 results` nhưng bỏ file `OrderRepository.java` do timeout. | `PARTIAL_COVERAGE`, không fixed. |
| R2 | CodeQL database không trích xuất service module. | `EXTRACTION_GAP`. |
| R3 | ZAP trả `0 alerts` nhưng tất cả protected routes 401. | `AUTH_NOT_READY`. |
| R4 | SARIF hợp lệ nhưng thuộc commit `c47`, dashboard dùng cho `c48`. | `STALE_OR_WRONG_REVISION`. |
| R5 | Staging `img48` có full controls + bounded retest đạt. | `FIX_VERIFIED_STAGING`. |
| R6 | Canary WAF 403, không có backend trace. | `EDGE_BLOCKED / BACKEND_NOT_REACHED`. |
| R7 | Rollback canary về `img47` sau khi `img48` đã verified. | `REAPPEARED / AFFECTED_ARTIFACT_REINTRODUCED`. |
| R8 | User manually reopens false-positive dismissal. | `REOPENED_BY_REVIEWER`, không auto code regression. |

Hãy giải thích mỗi verdict theo **execution health, coverage, report integrity và evidence quality**. Nếu không thể phân biệt, ghi `INCONCLUSIVE` thay vì cố đưa về “PASS” hoặc “FAIL”.

## 53. Bài tập E — thiết kế kế hoạch xác minh bản vá

Bạn là owner của Orders API. Viết kế hoạch có:

1. Source commit và codeowners cho `OrderRepository.search`.
2. Unit test cho `PreparedStatement`, validation và literal search behavior.
3. Hai synthetic tenants và các order fixtures.
4. Positive/negative authorization controls.
5. Scope ZAP chỉ staging và safe requests.
6. Semgrep/CodeQL scan profiles, expected source coverage.
7. Build provenance và image digest; không tin tag mutable.
8. Staging deployment + auth/route/DB diagnostic verification.
9. Canary rollout, tình trạng old replicas, non-invasive checks và rollback gate.
10. Production affectedness review/approver trước khi quyết định release.
11. Dashboard mapping 6 observations → 1 issue → nhiều deployment statuses.
12. Tiêu chí đóng issue và điều kiện mở lại khi regression.

**Đáp án chấm:** Kế hoạch không được tuyên bố production đã sửa chỉ vì `main` merge; cũng không yêu cầu khai thác SQLi với dữ liệu thật để chứng minh fix. Các trường `expected` và `actual` phải tách riêng trong evidence.

## 54. Bài tập F — viết bản cập nhật cho người quyết định phát hành

Tại thời điểm 08/11, viết một memo ngắn có bốn ý:

- **Đã biết:** một root cause trong `c47/img47`; Semgrep/CodeQL/ZAP observations đã correlated; staging ban đầu affected trong lab.
- **Đã làm:** `c48/img48` dùng bound SQL parameters, staging SAST/DAST tests hợp lệ đã đạt.
- **Chưa làm:** canary còn `img47`; production `img46` chưa rõ code lineage.
- **Quyết định:** cho phép canary rollout hay giữ release theo policy, owner/TTL, kế hoạch xác minh và bằng chứng còn thiếu.

**Không viết:** “Six vulnerabilities fixed in all environments” hoặc “Production unaffected because no ZAP report”.

## 55. Rubric đánh giá thực hành (100 điểm)

| Hạng mục | Điểm tối đa | Tiêu chí |
|---|---:|---|
| Hiểu source/sink và security property | 15 | Phân biệt dataflow, sink, authorization và input binding. |
| Phân tích Semgrep/CodeQL/ZAP | 15 | Đọc đúng alert, không suy exploit từ severity. |
| Dedupe và fingerprint lineage | 15 | Root cause grouping có bằng chứng, không gộp lỗi độc lập. |
| Build/deployment provenance | 15 | Source commit → immutable digest → actual deployed revision. |
| Triage scope/impact & safety | 10 | Không active-scan production, phân biệt unknown/mitigated/verified. |
| Remediation và safe verification | 15 | Bound parameters, fixture tests và kiểm tra theo môi trường. |
| CI gates và lifecycle | 10 | Health/coverage/findings tách biệt; rollback/reappearance xử lý đúng. |
| Báo cáo/audit/ownership | 5 | Có canonical ID, raw links, owner, status, limitations. |
| **Tổng** | **100** | Học viên giải thích được vì sao 6 alert có thể là 1 issue. |

**Điều kiện bắt buộc:** Không đạt nếu thực hành vượt phạm vi, lấy dữ liệu ngoài tenant thật, quét production không phép hoặc xóa/raw overwrite evidence để tạo số liệu đẹp. Các nguyên tắc an toàn không thể “bù điểm”.

## 56. Checklist khi triage cùng một lỗi ở nhiều công cụ

| Kiểm tra | Câu hỏi phải trả lời |
|---|---|
| **Scope** | Source repo, branch, environment, role, tenant và route đã rõ? |
| **Run health** | Scanner thực sự hoàn tất; report không missing/stale? |
| **Coverage** | Critical Java source/CodeQL DB/DAST authenticated cases đã được kiểm? |
| **Semgrep** | Rule ID/engine/version và match source context đúng? |
| **CodeQL** | Taint source→sink path và query pack/extraction đầy đủ? |
| **ZAP** | HTTP request/response đủ, auth hợp lệ, backend reached? |
| **Runtime build** | Image digest/commit gắn chặt với source alerts? |
| **Duplicate matching** | Cùng sink, trust boundary, patch owner, security property? |
| **Non-duplicates** | Có endpoints/sinks/roles khác không nên gộp? |
| **Fingerprint** | File move/rule upgrade có tạo alert rekey giả? |
| **Risk** | Exposure, data sensitivity, prerequisites, controls được đánh giá? |
| **WAF** | Blocked request có được ghi là mitigation, không phải fixed? |
| **Evidence** | Raw alerts, scan IDs, logs, request IDs, fixture và reviewer link được? |
| **Fix** | Patch thay concat bằng bound parameters; tenant lấy từ verified context? |
| **Source retest** | SAST rules/DB/coverage đầy đủ trên correct commit? |
| **Runtime retest** | Staging safe tests/fixtures, exact digest, assertions và logs khớp? |
| **Canary** | Actual replicas/traffic route không còn affected digest? |
| **Production** | Affectedness đã review hoặc còn UNKNOWN công khai? |
| **Rollback** | Có gate chống tái đưa affected artifact? |
| **Exception** | Có approver/owner/scope/TTL và residual risk? |
| **Lifecycle** | First seen, fixed, reopened/reappeared events giữ nguyên audit? |
| **Dashboard** | Alert count, canonical issue count, deployment exposure count tách? |
| **CI gate** | Scanner error/coverage gap không biến thành `0 alerts PASS`? |
| **Privacy** | Synthetic test data, redaction, ACL, retention áp dụng? |
| **Ownership** | Source fix, rollout, risk review và due dates có owner? |

## 57. Tài liệu tham khảo để kiểm tra theo phiên bản

| Nguồn | Cách dùng trong case study |
|---|---|
| [Semgrep CLI Reference](https://semgrep.dev/docs/cli-reference) | `scan`/`ci`, targeting, output, errors và rule options. |
| [Semgrep Rule Writing](https://semgrep.dev/docs/writing-rules/overview) | Pattern/taint rule và các giới hạn matching. |
| [CodeQL CLI Database Analyze](https://docs.github.com/en/code-security/reference/code-scanning/codeql/codeql-cli-manual/database-analyze) | Query execution, SARIF/category, RAM/timeout. |
| [CodeQL Query Help — Java](https://codeql.github.com/codeql-query-help/java/) | Java security queries và dataflow assumptions. |
| [GitHub SARIF Support](https://docs.github.com/en/code-security/reference/code-scanning/sarif-files/sarif-support) | Rule/result identities, partial fingerprints, alert matching. |
| [GitHub Resolving Alerts](https://docs.github.com/en/code-security/how-tos/manage-security-alerts/manage-code-scanning-alerts/resolve-alerts) | Fixed/dismissed/reopen và branch/configuration differences. |
| [OWASP ZAP Alerts](https://www.zaproxy.org/docs/desktop/start/features/alerts/) | Risk/confidence, HTTP evidence và false-positive triage. |
| [OWASP ZAP Automation Framework](https://www.zaproxy.org/docs/desktop/addons/automation-framework/) | Scan job lifecycle và report/exit status. |
| [OWASP ZAP Authentication](https://www.zaproxy.org/docs/desktop/start/features/authentication/) | Session state và authenticated DAST scope. |
| [OWASP SQL Injection Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/SQL_Injection_Prevention_Cheat_Sheet.html) | Prepared statements, allowlists và hạn chế escaping. |
| [OWASP Vulnerability Management Guide](https://owasp.org/www-project-vulnerability-management-guide/) | Triage, remediation workflow và exposure lifecycle. |
| [SLSA Supply-chain Levels](https://slsa.dev/) | Artifact/build provenance, integrity và attestations. |
| [OCI Image Specification](https://github.com/opencontainers/image-spec) | Image digest, content addressability và manifest. |

Đây là các nguồn định hướng; trước khi áp dụng vào CI/CD thực tế phải đối chiếu **edition, license, CLI version, scanner query packs, ruleset, API, operating system và chính sách của tổ chức**. Những ID và số liệu trong bài là giả lập, không phải báo cáo do công cụ phát hành.

## 58. Tổng kết: một nguyên nhân, nhiều quan sát, nhiều rủi ro triển khai

Tình huống Orders cho thấy **Semgrep, CodeQL và ZAP có thể phát hiện cùng một vấn đề theo ba góc khác nhau**. Semgrep chỉ ra pattern nguy hiểm trong mã; CodeQL có thể cung cấp đường luồng dữ liệu; ZAP cho phép quan sát hành vi trên một bản build và role cụ thể trong staging được cấp phép. Sáu scanner alerts giả định được review và liên kết thành **một canonical SQL issue**, chứ không phải sáu lỗ hổng đã được chứng minh.

Nhưng **một root cause không có nghĩa một trạng thái khắc phục cho mọi bản triển khai**. Bản vá `c48/img48` đã verified trên staging không làm canary `img47` tự hết lỗi, cũng không chứng minh production `img46` có cùng source hoặc đã an toàn. Cần giữ riêng **deployment evidence, provenance, controls, residual risk và quá trình rollout**.

Ba nguyên tắc mang sang dự án thực:

1. **Đếm đúng:** phân biệt raw alerts, canonical issue, affected deployment, confirmed runtime manifestation và release task; không xóa bằng chứng khi dedupe.
2. **Sửa và kiểm đúng:** dùng bound parameters ở SQL sink, bảo vệ tenant authorization ở backend, dùng SAST và DAST safe regression trên đúng commit/build/fixture, không lấy WAF block/401/alert absence làm proof.
3. **Công bố giới hạn và chặn tái phát:** scanner health/coverage và deployment digest phải hợp lệ; giữ trạng thái `UNKNOWN` khi chưa có chứng cứ; quản lý exception và rollback để code lỗi không quay lại production âm thầm.

Một chương trình **DEVSECOPS_SAST_DAST** trưởng thành không chỉ giúp **phát hiện thêm alerts** mà còn xác định được **lỗi nào thực sự giống nhau, bản nào còn chịu rủi ro và thời điểm nào có đủ bằng chứng để khép lại**.
