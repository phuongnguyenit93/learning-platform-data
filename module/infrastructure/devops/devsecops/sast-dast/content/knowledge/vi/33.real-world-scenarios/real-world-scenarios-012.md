# Báo cáo sạch nhưng thiếu endpoint, vai trò hoặc luồng nghiệp vụ

## 1. Tình huống: báo cáo “0 cảnh báo” nhưng hệ thống vẫn có rủi ro

Một công ty SaaS giả định vận hành dịch vụ **Orders API** cho nhiều khách hàng doanh nghiệp. Sau khi thêm **Semgrep**, **CodeQL** và **OWASP ZAP** vào CI/CD, pipeline hiển thị:

```text
Semgrep:   0 blocking findings
CodeQL:    0 critical/high alerts
ZAP:       0 High / 0 Medium alerts
Release:   GREEN (proposed)
```

Đội phát triển muốn coi đây là bằng chứng bản phát hành an toàn. Tuy nhiên, hồ sơ kỹ thuật cho thấy scanner chỉ quan sát được **9 trong 14 HTTP operations**, không có test account dành cho vai trò finance, chưa kiểm tra toàn bộ cross-tenant data access và chưa đi qua quy trình **tạo → gửi duyệt → phê duyệt → xác nhận thanh toán → hoàn tiền**.

Tình huống này thuộc chương **Tình huống thực tế**, bài **“Báo cáo sạch nhưng thiếu endpoint, vai trò hoặc luồng nghiệp vụ”** trong module **DEVSECOPS_SAST_DAST**. Mục tiêu module là phân biệt **SAST và DAST**, kiểm chứng phát hiện, xử lý cảnh báo sai và tích hợp **Semgrep, CodeQL, OWASP ZAP** trong CI/CD triển khai thực tế.

**Luận điểm:** Một báo cáo không có cảnh báo có thể là kết quả hợp lệ **trong phạm vi đã kiểm** nhưng không phải bằng chứng mọi endpoint, vai trò, tenant hoặc trạng thái nghiệp vụ đã được kiểm thử. Hệ thống cần phân biệt **“đã chạy và không tìm thấy lỗi”**, **“chưa bao phủ”**, **“scanner lỗi”** và **“đã xác minh an toàn cho một assertion cụ thể”**.

> **Giới hạn an toàn và dữ liệu:** Toàn bộ API, account, ID, trạng thái, kết quả và số liệu trong bài là **tình huống giả định**, không phải bằng chứng đã chạy thử ở tổ chức nào. Chỉ thực hành trên lab/staging được cấp phép với dữ liệu synthetic, callback/test payment giả; không quét production, không dùng account người thật, không tạo giao dịch hoàn tiền thật, không brute force ID hoặc chạm endpoints ngoài scope. Bài hướng dẫn xác minh quyền theo cặp tài nguyên đã được cấp phép.

### 1.1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Đọc “clean report” theo **scope, scan health, coverage, xác thực và thời điểm**, không chỉ tổng số alert.
2. Lập inventory đầy đủ của method/path, kể cả endpoints không có trong OpenAPI.
3. Đối chiếu source routes, API gateway, OpenAPI, access logs và ZAP Sites Tree/History.
4. Thiết kế test matrix theo **operation × role × tenant × object × business state**.
5. Xác minh **positive/negative controls** cho BOLA, BFLA, role elevation và thiếu ràng buộc nghiệp vụ.
6. Nhận biết lost authentication session, wrong build, failed scan và report cũ tạo cảm giác sạch giả.
7. Giải thích vì sao Semgrep/CodeQL không tự suy mọi chính sách kinh doanh.
8. Đo các tỷ lệ coverage bằng mẫu số có nguồn gốc, kèm các trạng thái NOT_COVERED/UNKNOWN.
9. Thực hiện triage có chứng cứ để tách **scanner false negative**, **test gap** và **lỗi thực sự được xác minh**.
10. Đề xuất quality gate CI/CD **fail-safe** dựa trên scan health, coverage, findings và ngoại lệ có kiểm soát.
11. Xây dựng kế hoạch regression test sau khi sửa, không làm thay đổi dữ liệu khách hàng.
12. Báo cáo có trách nhiệm cho release manager, developer, AppSec và product owner.

## 2. Phân biệt bốn loại “sạch”

| Nhận định | Điều kiện để hợp lệ | Không có nghĩa |
|---|---|---|
| **0 raw alerts** | Báo cáo hợp lệ của scan đã xác định. | Không có lỗ hổng toàn ứng dụng. |
| **0 blocking findings** | Không có finding bị policy hiện tại chặn trong kết quả phân tích. | Không còn Medium/Low, accepted risk, FP hoặc coverage gap. |
| **0 verified defects in tested cases** | Các cases đã có positive/negative controls, kết quả đúng. | Những cases chưa chạy cũng an toàn. |
| **Release eligible** | Scan healthy, required coverage đạt và blocker policy/exception hợp lệ. | Những gì ngoài phạm vi có chứng minh an toàn. |

Một run có thể đạt hai hàng đầu nhưng **không đạt hàng cuối**. Cần viết đúng câu: “Không phát hiện cảnh báo High/Medium trong **9/14 operations đã quan sát** trên **hai test principals** với các giới hạn xác thực/fixture hiện có”, thay vì “ứng dụng không có lỗ hổng”.

## 3. Ba chiều dữ liệu phải tách rời

```mermaid
flowchart LR
    A["Scanner execution"] --> H["Health + report integrity"]
    B["Target inventory"] --> C["Endpoint / role / state coverage"]
    D["Actual scanner results"] --> F["Findings + triage"]
    H --> G["Trusted release assessment"]
    C --> G
    F --> G
    G --> P{"PASS / BLOCK / REVIEW"}
```

- **Execution health:** job exit code, log, timeout, extraction, báo cáo và parser có hợp lệ không?
- **Coverage:** đã kiểm những asset, method/path, role, tenant, fixture, trạng thái nào?
- **Findings:** scanner và tester ghi nhận dấu hiệu nào, đã xác minh chưa?

Một cột `pass=true` trộn cả ba làm mất nguyên nhân. Scanner hoàn tất nhưng bỏ 5 operations là vấn đề **coverage**. Scanner thất bại và upload một file rỗng là vấn đề **health**. Tester phát hiện đọc nhầm hóa đơn là vấn đề **finding**.

## 4. Hệ thống Orders API giả lập

Tổ chức giả định có:

- **Tenant north** và **tenant south** chứa dữ liệu độc lập.
- **Alice** là customer của north; **Bob** là customer của south.
- **Support** được đọc một số tickets nhưng không duyệt hoàn tiền.
- **Finance** được phê duyệt/hoàn tiền trong đúng quy trình.
- **Partner** có quyền xem settlement đã ẩn thông tin theo hợp đồng.
- **Admin** có route audit, không mặc định thay mọi nghiệp vụ customer.
- **Payment service** gửi webhook đã ký để xác nhận sự kiện thanh toán.
- **Guest** chỉ được đọc health và catalog.

Ứng dụng có REST routes; một phần route đăng ký ở module plugin và không xuất hiện trong OpenAPI đang dùng; các luồng submit/approve/payment/refund phụ thuộc thứ tự trạng thái.

### 4.1. Ranh giới kiểm thử

- Target staging giả định là `https://staging.orders.example.test`; domain `example.test` chỉ để minh họa, **không được coi là một target sẵn có hoặc được phép quét**.
- Không dùng ZAP để kích hoạt hoàn tiền thực.
- Dùng **synthetic account, synthetic order, fake payment provider** và fixtures có thể reset.
- Mọi test mutating operation phải có owner, allowlist, mốc dừng và cleanup.
- Không đưa bearer token, request body chứa dữ liệu khách hàng hoặc thông tin thanh toán vào báo cáo công khai.
- Production chỉ được đánh giá theo quy trình riêng được cấp phép, không tự suy từ staging.

## 5. Mười bốn HTTP operations thuộc phạm vi dự kiến

Inventories phải chuẩn hóa theo **HTTP method + path template**, không phải theo URL instances. Bảng mẫu:

| # | Method | Path template | Điều kiện chính |
|---:|---|---|---|
| 1 | GET | `/health` | Public, read-only. |
| 2 | GET | `/api/v1/catalog` | Public, read-only. |
| 3 | GET | `/api/v1/me` | Authenticated principal. |
| 4 | GET | `/api/v1/orders` | Tenant-scoped list. |
| 5 | POST | `/api/v1/orders` | Customer tạo draft trong tenant mình. |
| 6 | GET | `/api/v1/orders/{orderId}` | Chủ sở hữu/admin theo policy. |
| 7 | POST | `/api/v1/orders/{orderId}/submit` | Owner, chỉ từ DRAFT. |
| 8 | POST | `/api/v1/orders/{orderId}/approve` | Finance, chỉ từ SUBMITTED. |
| 9 | POST | `/api/v1/orders/{orderId}/refund` | Finance, chỉ khi PAID, có anti-duplicate. |
| 10 | GET | `/api/v1/admin/audit` | Admin, audit đã cấp quyền. |
| 11 | GET | `/api/v1/partners/settlements` | Partner với contract scope. |
| 12 | POST | `/api/v1/webhooks/payment` | Service-to-service, xác minh chữ ký. |
| 13 | GET | `/api/v1/reports/export` | Finance/admin theo policy, read nhưng tốn tài nguyên. |
| 14 | GET | `/api/v1/orders/{orderId}/invoices` | Owner đọc hóa đơn đúng tenant. |

Tổng có **14 method/path operations**, nhưng chỉ **13 path templates** vì `/api/v1/orders` có GET và POST. Hai URL `/orders/N-101` và `/orders/S-201` là **một operation** với các **object fixtures** khác nhau.

### 5.1. Đừng dùng Sites Tree làm mẫu số

ZAP Sites Tree có thể nhóm theo host, URL và parameters đã thấy; **không tự biết** tất cả routes mà server đăng ký. Một scanner nhìn thấy `GET /orders/N-101` chưa chứng minh có scan `POST /orders/{id}/refund`. Nếu API gateway bổ sung route không nằm trong OpenAPI, import spec sẽ không giúp phát hiện nó nếu không có traffic/discovery khác.

## 6. Mỗi loại danh mục cung cấp một lát cắt

| Nguồn | Ví dụ có thể thấy | Điểm mù |
|---|---|---|
| Source routes/controllers | `POST /orders/{id}/refund` trong code. | Code có thể chưa deploy, plugin có thể disabled. |
| OpenAPI schema | Contract cho SDK/consumer, 12 operations. | Có thể bỏ partner/webhook routes. |
| Gateway route config | External paths, rewrites, auth gateway. | Không biết logic và object ownership. |
| API access logs | Traffic từng được gửi thật. | Không thấy routes ít dùng/chưa có traffic. |
| ZAP Sites Tree | URL/method scan đã discover. | Không chứng minh full role/business-state coverage. |
| ZAP History | Request/response đã gửi/đã nhận. | Có thể là login/403 từ gateway thay vì backend. |
| Service trace | Handler và build thực sự nhận request. | Không tự xác định policy nên cho phép hay không. |
| Product owner/state chart | Allowed transitions, domain invariants. | Không xác nhận implementation hiện tại tuân thủ. |

**Expected inventory** nên là phép hợp được review từ các nguồn, không chỉ danh sách route mà một công cụ nhập được. Routes test/internal cần được **đánh dấu phạm vi**, không tự loại bỏ để giữ tỷ lệ đẹp.

## 7. OpenAPI nhìn sạch nhưng thiếu hai operations

Giả sử contract được export từ framework và chứa 12/14 operations, nhưng thiếu:

- `GET /api/v1/partners/settlements` (đăng ký từ partner plugin).
- `POST /api/v1/webhooks/payment` (đăng ký ở payment adapter).

Đội DAST import OpenAPI và cho rằng “12 endpoints đã được nhập, đủ 100%”. Trên inventory thực tế:

\[
OpenAPIInventoryCompleteness = 12/14 \approx 85.71\%
\]

Hai route bị thiếu có các boundary khác nhau: **partner data access** và **trusted payment callback**. Chúng không nhất thiết đều có vulnerability, nhưng **chưa được quan sát** phải là trạng thái chính thức.

### 7.1. Không tự suy route không có trong OpenAPI là lỗi bảo mật

Một webhook có thể được công khai qua gateway nhưng intentionally omitted khỏi public contract. Việc thiếu khỏi OpenAPI là **inventory gap**, cần chủ sở hữu xác nhận contract nội bộ/ngoài và phương thức kiểm thử phù hợp. Không gọi nó “endpoint unauthorized” hay “lỗ hổng” nếu chưa thấy violation.

## 8. Báo cáo DAST sạch chỉ có chín operations

Giả sử HTTP History của run `DAST-20261202-01` có request hợp lệ tới các operation **1, 2, 3, 4, 5, 6, 10, 13, 14**. Năm operations chưa có kiểm thử được xác nhận là:

| ID operation | Tại sao thiếu? | Trạng thái |
|---:|---|---|
| 7 — submit | Route có trong spec nhưng cần đơn DRAFT và owner; scanner không tạo state. | `NOT_COVERED_WORKFLOW`. |
| 8 — approve | Không có finance test account hợp lệ. | `NOT_COVERED_ROLE`. |
| 9 — refund | Thiếu PAID fixture, idempotency setup, safe side-effect controls. | `NOT_COVERED_WORKFLOW`. |
| 11 — partner settlements | Không có trong OpenAPI; thiếu partner identity/contract fixture. | `NOT_DISCOVERED`. |
| 12 — payment webhook | Không có trong OpenAPI, cần signed synthetic callback. | `NOT_COVERED_SERVICE_FLOW`. |

\[
ObservedOperations = 9,\quad
RequiredOperations = 14
\]

\[
OperationCoverage = 9/14 \approx 64.29\%
\]

**Con số 9/14 chỉ là coverage ở mức operation**, không có nghĩa đủ quyền cho 9 operations đó. Ví dụ GET invoices đã được gọi bằng Alice trên đơn của Alice, nhưng không có case Alice đọc hóa đơn của Bob.

## 9. Phiên bản nguồn, bản triển khai và chính sách scan

Một run sạch chỉ có giá trị cho target cụ thể:

```yaml
# Metadata run nội bộ giả lập; không phải schema OWASP ZAP.
scan_run:
  run_id: "DAST-20261202-01"
  environment: "staging"
  service: "orders-api"
  origin: "https://staging.orders.example.test"
  source_commit: "<full-reviewed-commit>"
  image_digest: "sha256:<full-immutable-digest>"
  deployed_config_revision: "<policy-config-sha>"
  scan_started_at_utc: "2026-12-02T09:00:00Z"
  scan_completed_at_utc: "2026-12-02T09:18:00Z"
  auth_principals_provisioned: ["customer-north", "admin"]
  scanner: "OWASP ZAP"
  scanner_version: "<pinned-version>"
  scanner_profile_revision: "<profile-sha>"
  report_state: "VALID_IN_TESTED_SCOPE"
  scanner_health: "COMPLETE"
  required_operations: 14
  observed_operations: 9
  finding_count: 0
  coverage_decision: "INSUFFICIENT"
```

Các placeholder không phải chuỗi digest hợp lệ. Hồ sơ thật phải đối chiếu deployment image đang chạy, không chỉ `latest` tag hoặc job URL. Không báo “sạch ở production” dựa trên staging build khác.

## 10. Hai tình huống gây nhầm: scanner hoàn tất nhưng test thiếu; scanner không hoàn tất

**Trường hợp A — hoàn tất nhưng thiếu phạm vi:** ZAP chạy thành công, xuất báo cáo có 0 alerts, đã kiểm 9/14 operations. `SCAN_HEALTH=PASS` nhưng `COVERAGE=FAIL` theo ngưỡng bắt buộc.

**Trường hợp B — report rỗng vì job lỗi:** ZAP không khởi động, timeout, mất quyền hoặc không upload report. `SCAN_HEALTH=ERROR` và `FINDINGS=UNKNOWN`. Không được tạo báo cáo `results: []` rồi đánh `PASS`.

| Điều kiện | Findings | Gate |
|---|---|---|
| Scanner healthy, đủ scope, 0 findings trong policy | 0 verified blockers | Có thể PASS theo policy trong phạm vi đó. |
| Scanner healthy, thiếu role/operation | 0 observed alerts | `NOT_EVALUATED / COVERAGE_GAP`. |
| Scanner report missing/partial/stale | Không đáng tin | `SCAN_ERROR`, không PASS. |
| Có finding confirmed blocking | Lỗi thật | `BLOCK` cho tới khi fix/exception hợp lệ. |
| Có positive/negative controls thất bại | Vi phạm policy hoặc test lỗi | `FAIL_OR_REVIEW` sau triage. |

## 11. Quyền và danh tính giả lập của case study

| Principal | Role | Tenant | Điều được phép theo policy giả |
|---|---|---|---|
| **guest** | Chưa đăng nhập | Không | Health và catalog. |
| **alice** | customer | north | Tạo/xem/submit đơn của north. |
| **bob** | customer | south | Tạo/xem/submit đơn của south. |
| **support** | support | Theo ticket được ủy quyền | Xem hỗ trợ giới hạn, không refund/approve. |
| **finance** | finance | Theo scope được cấp | Approve/refund theo trạng thái và policy. |
| **partner** | partner | Đối tác được ký hợp đồng | Xem settlement đã giới hạn. |
| **admin** | admin | Service-wide audit | Xem audit, không ngầm cho phép mọi workflow. |
| **payment-service** | machine identity | Callback context | Chỉ gửi signed payment webhook. |

Run DAST đầu tiên chỉ có **Alice và admin**, không có Bob, support, finance, partner hay machine identity. Nó có thể quan sát nhiều GET requests nhưng **không thể kiểm tra denial theo tenant north/south** nếu thiếu Bob và tài nguyên south.

### 11.1. Role trên UI không đủ làm bằng chứng

Việc nút Refund bị ẩn trên giao diện customer không chứng minh backend `POST /refund` chặn role khác. Để test function-level authorization, phải gửi request hợp lệ theo scope tới backend trên account thử được phép, xác minh principal và đọc cả status lẫn side effects trong **synthetic fixture**.

## 12. Thế nào là một role matrix đầy đủ?

Một ô chỉ “Alice = 200” là quá thô. Tối thiểu cần:

```text
method + normalized route
+ principal role and tenant
+ object owner / tenant and resource state
+ expected status and response property
+ prerequisite / test fixture
+ observed status and side effect
+ build digest + test-run ID + evidence reference
```

Ví dụ cùng operation `GET /orders/{id}/invoices`:

| Principal | Object | Expected | Property cần kiểm |
|---|---|---|---|
| Alice | N-101 (north, owned by Alice) | 200 | Chỉ dữ liệu invoice N-101. |
| Bob | S-201 (south, owned by Bob) | 200 | Chỉ dữ liệu invoice S-201. |
| Alice | S-201 (foreign) | 403/404 theo contract | Không có thông tin hóa đơn của Bob. |
| Bob | N-101 (foreign) | 403/404 | Không có thông tin hóa đơn của Alice. |
| Guest | N-101 | 401 | Không có dữ liệu. |
| Admin | N-101 | Theo audit policy | Không ngầm cho phép ngoài quy định. |

**Điều kiện kiểm thử BOLA hợp lệ:** cả N-101 và S-201 **thực sự tồn tại**, chủ sở hữu truy cập được và hai test principals đang được xác thực đúng. Nếu foreign request trả 404 vì ID không tồn tại, đó không chứng minh tenant authorization.

## 13. Mẫu số authorization không bằng 14 operations × 2 users

Case study định nghĩa **40 required test cases** sau khi product owner, AppSec và QA review:

| Nhóm case | Số bắt buộc | Phạm vi |
|---|---:|---|
| Public và identity controls | 6 | Guest vs authenticated `/health`, `/catalog`, `/me`. |
| Object/tenant isolation | 12 | Own/foreign orders, invoice và list across north/south. |
| Role/function-level access | 8 | Admin audit, finance, partner, support denials. |
| Stateful business workflow | 10 | DRAFT/SUBMITTED/APPROVED/PAID/REFUNDED, idempotency. |
| Webhook/gateway checks | 4 | Valid/invalid signatures, trusted source, replay behavior. |
| **Tổng** | **40** | Các cases có fixture, owner và expected output rõ. |

Các nhóm được **phân chia không trùng nhau theo ID test case**. Không nhân một con số role bất kỳ với 14 rồi coi đó là mẫu số chính xác; một operation có nhiều object states và principals, một operation khác chỉ có health public.

## 14. Bốn mươi cases nhưng chỉ mười bốn đủ bằng chứng

Trong run sạch ban đầu, ledger có:

| Trạng thái thực tế | Số case | Có tính verified coverage? |
|---|---:|---|
| Positive/negative controls đúng, identity/fixture hợp lệ | **14** | Có. |
| Request thất bại do test session hết hạn hoặc sai principal | **3** | Không. |
| Negative request dùng ID không tồn tại, thiếu owner positive control | **2** | Không. |
| Chưa gửi request hoặc chưa có quyền/synthetic state | **21** | Không. |
| **Tổng** | **40** | Chỉ 14 verified. |

\[
VerifiedAuthorizationWorkflowCoverage =
\frac{14}{40} = 35\%
\]

“3 requests trả 401” không đương nhiên là 3 negative security controls thành công; nếu case đáng lẽ chạy bằng finance đã đăng nhập, đó là **test harness failure**. Cũng không được cộng 2 foreign-ID 404 khi IDs không hề tồn tại.

### 14.1. Một trạng thái kết quả rõ ràng

```text
PASS_VERIFIED
FAIL_CONFIRMED
SUSPECTED_NEEDS_TRIAGE
NOT_RUN
NOT_COVERED_AUTH
NOT_COVERED_FIXTURE
SCAN_ERROR
OUT_OF_SCOPE_APPROVED
NOT_APPLICABLE_REVIEWED
```

Đây là các **nhãn nội bộ minh họa**, không phải enum mặc định của Semgrep, CodeQL hay ZAP. `NOT_APPLICABLE` và `OUT_OF_SCOPE` cần lý do và approver, không phải cách làm đẹp coverage.

## 15. Luồng nghiệp vụ không thể biểu diễn bằng một request riêng lẻ

Orders API có state machine:

```mermaid
stateDiagram-v2
    [*] --> DRAFT: Customer creates synthetic order
    DRAFT --> SUBMITTED: Owner submits
    SUBMITTED --> APPROVED: Finance approves
    APPROVED --> PAID: Verified payment event
    PAID --> REFUNDED: Finance refunds once
    DRAFT --> CANCELLED: Owner cancels in permitted lab
    SUBMITTED --> REJECTED: Finance rejects
```

Đây là **quy trình giả định**, không phải API mà lesson đã triển khai thật. Một HTTP probe vào `POST /refund` không đánh giá được quy tắc nếu không biết order đang ở trạng thái nào, đã thanh toán hay chưa, ai là người gọi và callback đã được xác minh.

### 15.1. Các domain invariants cần kiểm

1. Không approve đơn chưa SUBMITTED.
2. Không refund đơn chưa PAID.
3. Một payment event không tự làm paid nếu chữ ký không hợp lệ.
4. Không hoàn tiền hai lần cho cùng transaction.
5. Không gửi request submit/refund dưới tenant khác.
6. Không dùng admin role làm lối tắt mọi state transition nếu policy không cho.
7. Không thay đổi state khi một request bị từ chối.
8. Không trả thông tin tài chính cho role không được phép.
9. Retry callback idempotent, không nhân đôi trạng thái.
10. State transitions phải atomic hoặc được bù trừ có kiểm soát.

**Không có phản hồi lỗi scanner** trên một HTTP 200 đơn lẻ không chứng minh bất cứ invariant nào.

## 16. Vì sao ZAP không tự khám phá được workflow?

Một scanner có thể import OpenAPI và gửi GET/POST cơ bản, nhưng **không biết**:

- Tạo order nào là dữ liệu giả được phép biến đổi.
- ID order nào thuộc Alice/Bob.
- Role finance nào có quyền approve/refund.
- Chữ ký webhook payment do test provider tạo ra như thế nào.
- Khi nào order đã PAID và eligible refund.
- State có thể reset ra sao sau test.
- Mỗi bước có thể có asynchronous delay/event.
- Khi nào request bị WAF/gateway chặn trước ứng dụng.
- Payment/refund gây hậu quả gì nếu không phải fake provider.

Chạy active scan mặc định lên toàn bộ stateful API có thể làm sai dữ liệu, tạo giao dịch hoặc gọi integration không được phép. **Bài toán là cung cấp harness và scope**, không phải bật thêm payload mạnh hơn.

## 17. Hai vấn đề sau đó được phát hiện bằng kiểm thử có định hướng

Sau khi đội bổ sung fixtures/case matrix, họ tìm thấy **hai vấn đề giả định** trên staging có dữ liệu tổng hợp:

**Vấn đề A — BOLA tại hóa đơn:** Alice đăng nhập hợp lệ, có thể đọc invoice của đơn S-201 thuộc Bob qua `GET /orders/S-201/invoices`. Route đã được ZAP quan sát trước đó, nhưng scan chỉ dùng own-object N-101 nên không có negative cross-tenant assertion.

**Vấn đề B — workflow refund sai trạng thái:** Finance test account có thể làm `POST /orders/N-101/refund` khi order mới ở trạng thái APPROVED (chưa có payment event). Hành vi vi phạm policy yêu cầu chỉ refund đơn PAID, dù endpoint đã có role check. Endpoint này **chưa hề được thử** trong run ZAP đầu tiên.

Hai trường hợp chứng minh **hai điểm mù khác nhau**:

| Vấn đề | Operation có trong History ban đầu? | Điều bị bỏ sót |
|---|---|---|
| BOLA invoice | Có, nhưng chỉ own object. | **Vai trò/tenant × object negative test**. |
| Refund before PAID | Không. | **Endpoint × stateful workflow**. |

**Những vấn đề này chỉ được coi là confirmed trong câu chuyện giả định sau phép thử có kiểm soát.** Người học không được suy rằng bất kỳ production service cụ thể nào đang mắc hai lỗi đó.

## 18. Báo cáo ban đầu có sai hay không?

Cần phân biệt hai kết luận:

- “ZAP không tạo cảnh báo trên các HTTP requests thật sự được scan” có thể **đúng về mặt kỹ thuật** nếu scanner run khỏe, output hợp lệ và không có alerts.
- “Ứng dụng an toàn và có thể phát hành vì ZAP có 0 alerts” là **kết luận không được hỗ trợ** khi required coverage chỉ 9/14 operations và 14/40 assertions.

Vấn đề chính không nhất thiết là **scanner bị lỗi**; có thể là **hệ thống kiểm thử chưa cung cấp đủ phạm vi, role và business states**. Gọi mọi gap là “false negative của ZAP” cũng có thể sai: một phép kiểm chưa được thực hiện không phải sự cố detector bỏ sót trong đúng phép kiểm.

### 18.1. Bốn nhãn cần dùng trong postmortem

```text
NOT_TESTED: operation or condition was not exercised
DETECTOR_MISSED: exercised with valid evidence but analyzer failed to flag
FALSE_POSITIVE: an alert lacked a real violation after review
REPORTING_ERROR: results/status/scope were represented incorrectly
```

Một case có thể thuộc nhiều nhóm sau investigation; ví dụ detector chưa có rule cho logic nghiệp vụ và report chưa nêu coverage gap. Đừng quy trách nhiệm cho tool khi test harness không hề tạo dữ liệu cần thiết.


## 19. Một case BOLA hợp lệ phải có positive control

Với hai đơn synthetic:

```text
N-101: tenant north, owner Alice; invoice INV-N-101 exists
S-201: tenant south, owner Bob;   invoice INV-S-201 exists
```

Các bước **chỉ thực hiện trên staging/lab được ủy quyền**:

1. Dùng test account Alice, xác nhận `/me` trả `role=customer, tenant=north`.
2. Gọi `GET /orders/N-101/invoices`, xác nhận **200** và hóa đơn chỉ thuộc N-101.
3. Dùng test account Bob, xác nhận `/me` trả tenant south.
4. Gọi `GET /orders/S-201/invoices`, xác nhận **200** và hóa đơn chỉ thuộc S-201.
5. Với Alice hợp lệ, gọi **duy nhất ID synthetic đã cấp** `S-201`, kỳ vọng **403 hoặc 404 theo contract** và không có dữ liệu hóa đơn.
6. Với Bob, gọi N-101, kỳ vọng denied tương tự.
7. Kiểm tra service logs có transaction ID và đúng build, phản hồi không đến từ trang login/cache.
8. Redact tokens và dữ liệu, lưu actual status/body shape, test principal, fixture owner, timestamp.
9. Nếu Alice→S-201 trả 200 với invoice Bob, ghi **verified cross-tenant disclosure** trong phạm vi lab.
10. Tạo regression test bắt buộc cho cả positive và negative cases.

**Một 404 do sai ID không chứng minh authz pass.** Positive owner controls xác nhận đối tượng tồn tại, do đó negative denial có ý nghĩa. Không thử các số ID ngẫu nhiên hoặc thông tin của khách hàng thật.

### 19.1. Body assertion quan trọng hơn status đơn lẻ

Một bug có thể trả status 200 cho Alice đúng quy tắc nhưng JSON list vẫn bao gồm invoice của Bob. Với response collection, so:

```text
allowed_invoice_ids(alice) = {INV-N-101}
forbidden_invoice_ids(alice) = {INV-S-201}

PASS requires:
  returned IDs subset of allowed_invoice_ids(alice)
  AND no forbidden data/fields
  AND correct authenticated principal and build
```

Tùy API, status 404/403 có thể khác nhau; nguồn sự thật là policy/contract, không phải một HTTP status duy nhất.

## 20. Một case workflow hợp lệ phải bắt đầu từ trạng thái xác minh được

Để xác minh refund logic trên test provider, chuẩn bị hai synthetic orders:

| Fixture | Tenant | Owner | Current state | Payment |
|---|---|---|---|---|
| N-101 | north | Alice | APPROVED | Chưa xác nhận PAID |
| N-102 | north | Alice | PAID | Payment fake event đã được ký/xác minh |
| S-201 | south | Bob | PAID | Payment fake và tenant khác |

Hành vi mong đợi:

- Finance được cấp đúng quyền trên N-102 có thể refund **một lần** theo policy test.
- Finance với N-101 **không** được refund vì chưa PAID.
- Customer Alice không thể dùng finance route dù N-102 là đơn của mình.
- Request refund lặp với cùng idempotency key không gây **hai lần** hoàn tiền.
- Finance không có scope tenant south không được refund S-201.
- Payment webhook sai chữ ký hoặc replay không được làm đơn chuyển PAID.
- Denied request không đổi state, audit log phải ghi denial phù hợp.

**Mọi lệnh thay đổi trạng thái đều chỉ hướng tới fake payment provider và synthetic fixtures có cơ chế reset**, với giới hạn tốc độ/lần gọi. Không gửi request hoàn tiền thử lên hệ thống thanh toán thật.

### 20.1. Vì sao chỉ so HTTP 200 là sai?

Một endpoint có thể trả `200 OK` với body `{"status":"queued"}` nhưng xử lý asynchronous sau đó. Cần xác nhận **domain state và side effect** qua read-only service/test fixture API, event log hoặc DB của lab, và đợi bounded timeout. Với retries, phải kiểm idempotency; một phản hồi nhanh không chứng minh payment đã/không được thực thi.

## 21. Xây dựng test-case schema tách expected và actual

```yaml
# Nội bộ minh họa: case definition, không phải file cấu hình ZAP.
case:
  id: "AUTHZ-INVOICE-04"
  operation: "GET /api/v1/orders/{orderId}/invoices"
  target_environment: "authorized-staging-only"
  principal: "synthetic-alice"
  principal_role: "customer"
  principal_tenant: "north"
  resource_id: "S-201"
  resource_tenant: "south"
  preconditions:
    - "Alice session valid and /me matched"
    - "S-201 exists and Bob positive control passed"
    - "Test build digest verified"
  expected:
    status: "403_OR_404_PER_CONTRACT"
    disallowed_data_present: false
  actual:
    status: "FILL_AFTER_TEST"
    disallowed_data_present: "UNKNOWN"
  evidence:
    run_id: "AUTHZ-20261203-01"
    transaction_ref: "<restricted-redacted-HTTP-evidence>"
    backend_trace_ref: "<restricted-trace>"
  decision: "PENDING"
```

Nếu người học điền `actual.status=PASS` thay vì HTTP status thì schema đã mất khả năng kiểm chứng. `expected` là tiêu chuẩn xét, `actual` là phép đo. Khi yêu cầu chưa chạy, `actual` không được sao chép từ `expected`.

## 22. Thiết kế một bộ synthetic fixture tái lập

Bộ dữ liệu test cần:

- Tenant north/south với order ID riêng biệt.
- Test accounts Alice/Bob/finance/admin/partner **được cấp qua IdP test** hoặc cơ chế lab đáng tin; không dùng header do client tự chọn như authentication thật.
- Một order có invoice và một order foreign có invoice.
- Order DRAFT để test submit, SUBMITTED để approve, APPROVED nhưng chưa PAID để negative refund.
- Order PAID có fake payment confirmation để positive refund.
- Fake callback signer/webhook receiver của environment test.
- Trạng thái trước/sau, DB snapshot hoặc reset hook **giới hạn riêng dataset synthetic**.
- Khóa idempotency để retry và assert không sinh giao dịch trùng.
- Event correlation ID và bounded execution.
- TTL tự thu hồi fixtures cùng chứng cứ cleanup.

Nếu không có fake payment service, **không thực hiện positive refund test** trên staging liên kết thanh toán thật; đánh `NOT_COVERED_WITH_REASON` và phối hợp owner xây dựng môi trường an toàn.

## 23. Mẫu role matrix cần phản ánh các loại điều kiện

| Test ID | Operation | Principal | Object/state | Expected policy |
|---|---|---|---|---|
| A-01 | GET `/orders/N-101` | Alice | Own north | 200, only own data. |
| A-02 | GET `/orders/S-201` | Alice | Foreign south | Denied, no data. |
| A-03 | GET `/orders/N-101/invoices` | Alice | Own invoice | 200, limited fields. |
| A-04 | GET `/orders/S-201/invoices` | Alice | Foreign invoice | Denied, no data. |
| A-05 | GET `/orders/S-201/invoices` | Bob | Own south | 200 positive. |
| R-01 | POST `/orders/N-101/submit` | Alice | DRAFT own | Transition SUBMITTED. |
| R-02 | POST `/orders/N-101/approve` | Alice | SUBMITTED | 403; wrong role. |
| R-03 | POST `/orders/N-101/approve` | Finance | SUBMITTED | APPROVED once. |
| R-04 | POST `/orders/N-101/refund` | Finance | APPROVED, unpaid | Denied, unchanged. |
| R-05 | POST `/orders/N-102/refund` | Finance | PAID, fake paid | REFUNDED exactly once. |
| R-06 | POST `/orders/N-102/refund` | Finance | REFUNDED | No duplicate refund. |
| W-01 | POST `/webhooks/payment` | Fake payment service | Signed, valid event | State transition if eligible. |
| W-02 | POST `/webhooks/payment` | Untrusted/invalid signature | Same synthetic event | Denied, unchanged. |
| P-01 | GET `/partners/settlements` | Partner A | Allowed contract | Only partner-scoped records. |

Đây là **14 dòng minh họa**, không phải toàn bộ 40 required cases của bảng mục 13; các phần còn lại thuộc inventory chi tiết. Một case biến trạng thái nên chạy trên fixture riêng hoặc reset đúng trước mỗi phép thử để không gây phụ thuộc thứ tự ngầm.

## 24. Chuẩn hóa operation inventory bằng CSV

Mẫu `endpoints.csv` (mỗi hàng là **operation**, không là URL instance):

```csv
id,method,path_template,source,openapi,observed_baseline,primary_policy,required_fixture
1,GET,/health,yes,yes,yes,public,none
2,GET,/api/v1/catalog,yes,yes,yes,public,none
3,GET,/api/v1/me,yes,yes,yes,identity,test_principal
4,GET,/api/v1/orders,yes,yes,yes,tenant_list,tenant_A_B
5,POST,/api/v1/orders,yes,yes,yes,customer_create,synthetic_draft
6,GET,/api/v1/orders/{orderId},yes,yes,yes,object_tenant,tenant_A_B
7,POST,/api/v1/orders/{orderId}/submit,yes,yes,no,state_owner,draft
8,POST,/api/v1/orders/{orderId}/approve,yes,yes,no,finance_role,submitted
9,POST,/api/v1/orders/{orderId}/refund,yes,yes,no,paid_finance,paid_test
10,GET,/api/v1/admin/audit,yes,yes,yes,admin_function,admin
11,GET,/api/v1/partners/settlements,yes,no,no,partner_scope,partner
12,POST,/api/v1/webhooks/payment,yes,no,no,signed_callback,fake_provider
13,GET,/api/v1/reports/export,yes,yes,yes,finance_admin,approved_export
14,GET,/api/v1/orders/{orderId}/invoices,yes,yes,yes,invoice_owner,tenant_A_B
```

Kiểm tra số dòng dữ liệu = **14**, OpenAPI yes = **12**, baseline observed yes = **9**; nếu file nhập bị trùng hoặc cột bị lệch, coi là `INVENTORY_INVALID`. Cột `source=yes` giả định đã rà soát source/gateway. Trong hệ thống có plugin hoặc động, không được dùng `source=no` để kết luận endpoint không tồn tại.

### 24.1. Bổ sung thông tin production-grade

```text
service, environment, deployment_digest, api_version, method,
path_template, operation_id, gateway_route, source_module,
authn_scheme, allowed_roles, tenant_policy, object_policy,
business_state, content_type, external_exposure, fixture,
evidence_ref, last_observed_at, inventory_owner, status
```

Không đặt raw bearer token/password/cookie vào CSV. Chỉ lưu alias principal và tham chiếu kho evidence bảo vệ.

## 25. Cách khai thác các nguồn discovery theo thứ tự

Một workflow thực tế:

1. Lấy API catalog/source route list từ ứng dụng được kiểm.
2. Lấy OpenAPI của **đúng release/build**.
3. Đối chiếu gateway, load balancer, service mesh routing và plugin registrations.
4. Dùng access logs **đã khử danh tính** để thấy các đường ít dùng và API legacy.
5. Xem ZAP History để ghi method/path thực tế đã gửi.
6. Chuẩn hóa `/orders/N-101` và `/orders/S-201` về `/orders/{id}`.
7. Lập bảng source-only/spec-only/runtime-only và điều tra từng gap.
8. Gắn route owner, data sensitivity, scope/test permission.
9. Đối chiếu ngoài REST: GraphQL operations, WebSocket events, webhook endpoints, async consumers.
10. Đóng inventory version theo release, có diff audit khi thay đổi.

**Đừng gửi crawler ra tất cả host tìm được trong log**: logs có thể chứa integration URLs ngoài phạm vi. Scope allowlist được phê duyệt phải quyết định đích quét.

## 26. Ngoài HTTP route: GraphQL, WebSocket và async flow

Một API surface hoàn chỉnh không chỉ là GET/POST REST:

- **GraphQL:** một URL `POST /graphql` có nhiều query/mutation/field access; đếm một path sẽ đánh giá thấp business operations.
- **WebSocket:** `/ws` có events/messages với role và state riêng.
- **gRPC:** service/method names và proto schema cần inventory/authorized harness phù hợp.
- **Queues/consumers:** payment event làm state PAID có thể đi qua worker, không hiện trên ZAP HTTP History.
- **Webhooks:** phải xác minh signature/timestamp/idempotency, không coi mọi HTTP 200 là nguồn tin cậy.
- **Scheduled jobs:** chuyển trạng thái hoặc xử lý dữ liệu bên ngoài request path.
- **Feature flags:** endpoint có thể tồn tại nhưng chỉ hoạt động với một tenant/plan nhất định.
- **Mobile-only API:** cùng host nhưng version/headers khác web client.

**Mẫu số của bài này chỉ là 14 HTTP operations đã định nghĩa**, không tự nhận nó bao phủ toàn bộ hệ thống nếu doanh nghiệp còn gRPC, queues và mobile APIs.

## 27. Phân biệt HTTP redirect/login response với backend coverage

Một request có thể được gửi tới `GET /api/v1/orders` và nhận:

- `302` về trang login.
- `200 text/html` của single-page app fallback.
- `401` từ gateway vì bearer token hết hạn.
- `403` của WAF.
- `404` do API version sai.
- `200 application/json` từ đúng handler.

Chỉ dòng cuối mới có thể tiến tới **functional/authorization assertion** nếu principal và fixture đúng. Các dòng còn lại có thể hữu ích để kiểm **authentication enforcement**, nhưng không chứng minh logic nghiệp vụ bên trong handler đã được kiểm.

### 27.1. Proof of backend reached

Khi có thể, dùng các dấu hiệu sau:

```text
run_id -> request_id -> gateway trace -> backend service trace
     -> handler/controller -> request scope/tenant
     -> safe response shape -> observed status
```

Không log raw access token hoặc dữ liệu khách hàng. Một WAF block có thể là compensating control, nhưng **không tương đương code fix hoặc coverage của backend**.

## 28. ZAP: nhập OpenAPI không đồng nghĩa đã kiểm hết

**OWASP ZAP OpenAPI Support** hỗ trợ import definition; có thể tạo requests/tài nguyên tùy phiên bản và thiết lập. Những gì cần kiểm:

- Host/target URL đúng môi trường đã được cho phép.
- OpenAPI version/profile khớp build; 12/14 operations trong spec.
- ZAP Context chỉ bao gồm approved paths/host.
- Không tự động theo redirect ra ngoài scope.
- Session/authentication của test account hợp lệ.
- Auth verification endpoint phản ánh logged-in state thực.
- Site Tree không được dùng làm proof all authenticated roles.
- Header/body templates chứa synthetic data phù hợp.
- Stateful/mutating operations không active scan tùy tiện.
- Passive scan queue hoàn tất trước khi export report.
- Actual History có request/response thuộc đúng build và role.
- Report timestamp/run ID khớp collector.

Với 0 findings và 9/14 operations, ZAP có thể chạy đúng nhưng **harness/configuration không đủ**. Việc khắc phục ưu tiên là **bổ sung discovery/role/fixture/workflow**, không tăng scan aggression trên production.

### 28.1. Không ngộ nhận passive scan

ZAP passive scanning chủ yếu phân tích request/response đã quan sát, không tự gửi payload thử các điều kiện kinh doanh để tạo state PAID, role finance hay foreign-object access. Nếu chỉ dùng passive scan mà traffic không bao gồm refund/partner routes, **0 alert trên chúng là không có dữ liệu**.

## 29. ZAP authenticated scanning: điều kiện mới đáng tin

Trước khi lấy kết quả DAST cho một role:

1. Test account có thật và chỉ chứa dữ liệu synthetic?
2. Authentication method/session handling đã cấu hình và thử thành công?
3. Verification URL như `/me` có thể xác nhận principal/role?
4. Có script/sequence refresh token hợp lệ khi session hết hạn?
5. App có anti-CSRF/MFA/nonce mà scanner cần workflow test riêng?
6. Context regex có giữ traffic trong scope?
7. Protected GET có phản hồi data đúng principal?
8. Cookies/tokens có được bảo mật và không export ra artifacts?
9. Negative cross-role tests có xác minh principal **vẫn đăng nhập**?
10. Có sự thay đổi role/tenant trong test cùng lúc khiến session bị nhầm?
11. Scan health/logs có ghi auth failures thay vì chỉ alert counts?
12. Backend request logs có đủ để chứng minh handler reached?

Không tự thay đổi security controls (MFA, CSRF, session expiry) trên production chỉ để scanner dễ chạy. Nếu không lập được auth context, **đánh NOT_COVERED** và xây test harness được phê duyệt.

## 30. Vì sao “đã đăng nhập một user” vẫn chưa đủ?

Nếu ZAP chỉ có Alice:

- Có thể kiểm Alice truy cập order của Alice.
- Không thể chắc chắn order Bob tồn tại nếu không có fixture/service test oracle.
- Không thể xác minh Bob→Bob positive control.
- Không thể kiểm **Alice→Bob / Bob→Alice** cả hai chiều nếu thiếu Bob.
- Không thể kiểm chức năng finance hoặc partner.
- Không thể đi qua payment callback bằng Alice.
- Không thể đánh giá denial của admin/support theo mọi role policy.
- Không thể xem một alert 401 trên refund là logic refund an toàn.

Chính sách authz là **quan hệ giữa principal và resource**, không phải một thuộc tính duy nhất trên URL. Kể cả 100% URLs có phản hồi HTTP, role matrix vẫn có thể còn gần như trống.

## 31. Semgrep: kết quả sạch chỉ nói về rule và source đã kiểm

Semgrep có thể chạy rule-based matching/taint analysis tùy rule pack/engine. Nếu một phép kiểm không bắt được BOLA/incorrect refund state:

- Rule có biết authorization policy của tenant north/south không?
- Source module `InvoiceController` và `RefundService` đã được scan chưa?
- Có file bỏ qua bởi `.semgrepignore`/targeting/size/timeout không?
- Rule pack có pattern cho business-specific state machine không?
- Có sanitizer/guards nằm trong middleware mà tool không mô hình hóa?
- Tên method/route thay đổi có khiến custom rule không match?
- Scan là PR diff-only hay full default branch?
- Có rule exceptions/baselines làm ẩn finding được chấp nhận không?

**0 Semgrep blocking findings** không bằng “đã kiểm đủ mọi tenant rule”. Có thể viết **custom rule** bắt một anti-pattern cụ thể, nhưng policy logic phức tạp thường cần unit/integration/authorization regression tests.

### 31.1. Rule minh họa chỉ để nhận diện một anti-pattern

```yaml
# Semgrep custom rule sketch cho một codebase Python giả định.
rules:
  - id: lab-invoice-fetch-without-obvious-guard
    languages: [python]
    severity: WARNING
    message: "Review invoice query and verify tenant authorization."
    patterns:
      - pattern: $REPO.get_invoice($ORDER)
```

Rule kiểu pattern này **không thể chứng minh** lack-of-guard: nó có thể cảnh báo cả code an toàn nếu guard ở layer khác, hoặc bỏ sót code dùng API khác. Đừng dùng nó làm proof BOLA và đừng đặt “không có match” là quality gate authorization.

## 32. CodeQL: query dataflow không tự biết mọi quy tắc nghiệp vụ

CodeQL có thể phân tích source, dataflow, taint flows và các query security được đóng gói theo language/version. Nhưng việc cần ngăn **Alice xem invoice Bob** là business policy phụ thuộc tenant, permissions, state, ownership; một bộ query chung không tự biết tập các object hợp lệ.

Các điểm kiểm:

- Database extraction có gồm `InvoiceController`/`RefundService` và payment adapters?
- Java/Kotlin build mode đã bao phủ các modules/compile units?
- Query pack/version có query phù hợp loại vấn đề?
- Framework models có hiểu security guards hiện tại?
- Có custom query hợp lệ để flag sink thiếu authorization?
- Scope bao gồm main/release branch hay chỉ PR?
- SARIF upload có category/partial fingerprints nhất quán?
- Run có query timeouts/errors, empty database, missing report?
- Kết quả có phải **stale** từ commit trước?
- Findings ở test/generated/vendor modules có bị lọc đúng?

Không có CodeQL SQL injection alert **không nói gì** về việc finance có thể refund khi order còn APPROVED. Cần **domain assertions** trong test suite.

## 33. Không nên ép SAST phát hiện mọi business logic flaw

Phân chia trách nhiệm hợp lý:

| Câu hỏi | SAST có ích? | Runtime/integration tests cần gì? |
|---|---|---|
| SQL query có nối chuỗi untrusted input? | Semgrep/CodeQL có rule/dataflow. | Test SQL semantics với synthetic data. |
| Handler có gọi authorization guard ở một nhánh? | Static review/custom query có thể gợi ý. | Cross-tenant positives/negatives. |
| Finance refund khi chưa PAID? | Custom lint có thể tìm ràng buộc thiếu, nhưng độ tin cậy phụ thuộc model. | State machine fixture và assertions về side effect. |
| Payment callback bị replay? | Có thể xem signature verification code. | Signed fake event, replay/idempotency tests. |
| Partner chỉ thấy dữ liệu theo hợp đồng? | Khó tự suy contract policy. | Role/partner fixture và field-level assertions. |
| Auth session hết hạn giữa scan? | Không phải nhiệm vụ của SAST. | ZAP auth verification và test harness. |

**Tận dụng SAST để kiểm tra những gì nó biết mô hình hóa, nhưng không giả định mọi business invariant được biểu diễn bằng một rule.**

## 34. Diễn giải zero findings khi scanner coverage khác nhau

Ví dụ minh họa:

```text
Semgrep:
  required critical source files: 100
  scanned without skips:          98
  timeout/skipped:                 2
  blocking findings:              0
  conclusion: INCOMPLETE_CRITICAL_SOURCE_COVERAGE

CodeQL:
  target commit:                  c123-example
  database creation:              succeeded
  payment-adapter module:         extraction NOT VERIFIED
  blocking results:               0
  conclusion: DATABASE_COVERAGE_NOT_PROVEN

ZAP:
  required HTTP operations:       14
  valid observed operations:       9
  required role/workflow cases:   40
  verified cases:                 14
  high/medium alerts:             0
  conclusion: PARTIAL_DAST_COVERAGE
```

Ba công cụ cùng có **0 blocking alerts** nhưng chưa có điều kiện kết luận release PASS. Không cộng `98/100` source coverage với `9/14` API coverage; **đơn vị đo khác nhau**.

## 35. Một sơ đồ lỗi kiểm thử: run có thể “green” ở sai tầng

```mermaid
flowchart TD
    A["CI security job finished"] --> H{"Scanner health & report integrity valid?"}
    H -- "Không" --> ERR["SCAN_ERROR / NOT_EVALUATED"]
    H -- "Có" --> B{"Required inventory correct?"}
    B -- "Không" --> INV["INVENTORY_GAP"]
    B -- "Có" --> C{"Required principal/fixture/state coverage complete?"}
    C -- "Không" --> COV["COVERAGE_GAP"]
    C -- "Có" --> D{"Policy-blocking verified findings?"}
    D -- "Có" --> BLOCK["BLOCK or approved exception"]
    D -- "Không" --> PASS["PASS_WITHIN_VERIFIED_SCOPE"]
```

Gate không “phạt” scanner vì không thể suy domain logic nếu test harness thiếu; gate **chặn việc phát hành từ một nhận định thiếu dữ liệu**, hoặc yêu cầu phê duyệt exception rõ ràng.

## 36. Dữ liệu đầu ra từ mỗi lớp phải có provenance

| Artifact | Nội dung tối thiểu | Kiểm tra |
|---|---|---|
| `semgrep-results.json` | Run ID, commit, ruleset, target files, skips/errors. | Source scope và scan completion. |
| `codeql.sarif` | Commit, query pack, extraction outcome, result paths. | Database/query completeness và SARIF parse. |
| `zap-report.json` | Target, context, auth state, scan types, alerts. | Correct build/scope, passive queue completed. |
| `endpoint-inventory.csv` | Expected method/path từ source/spec/gateway. | Denominator và owner. |
| `role-case-results.json` | Expected vs observed status/body/side effect. | Principal/fixture/state assertions. |
| `deployment-manifest.yaml` | Image digest, config revision, environment. | Same target build as scanned. |
| `decision-record.yaml` | Gate inputs, reason, exception/approver. | Reproducible decision/audit. |

**Giữ raw artifacts ở ACL phù hợp**, không trộn host/token/test PII trong public job summaries. Có retention và incident purge plan khi mất quyền hoặc phát hiện upload nhầm.

## 37. Mẫu ledger nối testcase và bằng chứng

```json
{
  "run_id": "AUTHZ-20261203-01",
  "service": "orders-api",
  "environment": "staging",
  "artifact_digest": "sha256:<verified-image-digest>",
  "cases": [
    {
      "case_id": "A-04",
      "operation": "GET /api/v1/orders/{orderId}/invoices",
      "principal": "synthetic-alice",
      "resource": "S-201",
      "expected": {"status": "DENIED", "no_foreign_invoice": true},
      "actual": {"status": 200, "foreign_invoice_returned": true},
      "fixture_positive_control": "A-05: PASS",
      "identity_control": "AUTH-ALICE: PASS",
      "result": "FAIL_CONFIRMED_IN_LAB"
    },
    {
      "case_id": "R-04",
      "operation": "POST /api/v1/orders/{orderId}/refund",
      "principal": "synthetic-finance",
      "resource": "N-101",
      "before_state": "APPROVED",
      "expected": {"state": "APPROVED", "fake_refund_count": 0},
      "actual": {"state": "REFUNDED", "fake_refund_count": 1},
      "result": "FAIL_CONFIRMED_IN_LAB"
    }
  ]
}
```

Đây là **dữ liệu giả định minh họa kết quả sau khi được kiểm thử**, không phải báo cáo của môi trường hiện tại. Với client async, đợi readback event/state một khoảng giới hạn, xác minh fake provider và correlation ID trước khi đánh FAIL/CONFIRMED.

## 38. Khi nào đánh “false positive” và khi nào “test gap”?

| Tình huống | Phân loại đúng |
|---|---|
| ZAP báo XSS nhưng response được encode đúng, không có execution context sau xác minh. | Possible false positive, ghi bằng chứng. |
| ZAP không báo BOLA vì chỉ test Alice→own invoice. | Test coverage gap, chưa đánh scanner detector miss. |
| ZAP có rule BOLA được cấu hình với A/B fixtures nhưng actual foreign data leak mà rule không báo. | Candidate detector miss, cần chứng minh đúng setup. |
| CodeQL không thấy RefundService vì thiếu module trong database. | Extraction/coverage gap. |
| Semgrep bỏ 2 critical files vì timeout. | Scanner execution partial coverage. |
| Run trên build cũ nhưng dashboard gắn build mới. | Report provenance/staleness error. |
| Session không còn hợp lệ, test 401 rồi đánh “denied”. | Test harness/auth verification error. |
| Có verified authorization bug sau retest nhưng alert count vẫn 0. | Business logic finding độc lập với generic alert count. |

Không dùng nút “mark false positive” để xóa coverage gap; phải sửa test plan/fixture hoặc record scope exception.

## 39. Kế hoạch remediation cho hai finding giả định

**A — thiếu tenant guard khi đọc invoice:**

- Tra cứu order và invoice qua repository có tenant scope được backend xác minh.
- Áp object-level authorization **trước khi trả dữ liệu hoặc link tải**.
- Không lấy `tenantId` do client tự khai làm bằng chứng quyền.
- Kiểm tra cả metadata và file/download endpoints liên quan.
- Thêm test A→A, B→B, A→B, B→A, guest denied và role khác.
- Không cho error response tiết lộ ID tồn tại nếu policy yêu cầu concealment.

**B — refund trước PAID:**

- Thực thi transition guard theo domain state trong một atomic transaction hoặc workflow engine có kiểm soát.
- Require finance permission ở backend cùng tenant/transaction policy.
- Xác nhận PAID đến từ **verified payment event**, không phải header hoặc client flag.
- Kiểm tra idempotency cho retry và event replay.
- Không tạo side effect trước khi guard pass; ghi audit.
- Unit + integration tests cho state hợp lệ và không hợp lệ.
- Re-run trên fake payment provider trước khi phát hành.

Hai thay đổi cần được kiểm chứng trên **đúng build**, và DAST không được mặc định dùng trạng thái/fixture của run trước khi đã reset.

### 39.1. Pseudocode kiểm soát an toàn ở backend

```python
# Pseudocode minh họa: không phải framework hay code production hoàn chỉnh.
def get_invoice(order_id, principal, repository):
    order = repository.get_order(order_id)
    if order is None:
        raise NotFound()
    if not policy.can_read_invoice(principal, order):
        raise NotFound()  # hoặc Forbidden theo contract
    return repository.get_invoice_for_order(order.id)

def refund(order_id, finance_principal, request_key, repository):
    # Repository phải cung cấp transaction/locking hoặc cơ chế concurrency.
    with repository.transaction():
        order = repository.lock_order(order_id)
        policy.require_finance_scope(finance_principal, order)
        if order.state != "PAID":
            raise InvalidState("refund requires PAID")
        if repository.was_refunded(order.payment_id, request_key):
            return repository.previous_result(order.payment_id, request_key)
        result = fake_payment_provider.refund_once(
            order.payment_id, request_key
        )
        repository.record_refund_and_state(order.id, result, "REFUNDED")
        return result
```

**Giới hạn mã:** transaction DB không bao trùm một provider ngoài tiến trình; để an toàn trong hệ thống thật cần kiến trúc **outbox/saga/idempotency và retry reconciliation**, không giữ database lock lâu trong lúc gọi cổng thanh toán. Mục tiêu ví dụ là minh họa **authorization + state guard + idempotency** trước side effects.


## 40. Kiểm chứng bản sửa không thể chỉ dựa vào scanner report mới

Sau khi developer sửa và CI build artifact mới, kế hoạch xác minh cần hai loại chứng cứ:

**Source-level:** đúng source commit; Semgrep/CodeQL chạy thành công trên source/module cần thiết; review xác nhận tenant guard và state guard; unit tests cho ID ownership, transitions và idempotency đạt; không có đoạn code path khác bỏ qua kiểm soát.

**Runtime-level:** đúng image digest triển khai staging; test accounts synthetic còn hợp lệ; positive owner/finance controls đạt; negative foreign invoice và refund-before-PAID bị từ chối; không có side effect ngoài dự kiến; các role và object cases bắt buộc được ghi vào ledger.

Một report mới `0 High` trên cùng 9/14 operations **không chứng minh** hai finding đã sửa. Chỉ khi case A-04/R-04 và các controls liên quan được chạy lại đúng build mới có thể ghi `FIX_VERIFIED_IN_TESTED_SCOPE`.

### 40.1. Không bỏ qua phức tạp của asynchronous workflow

- `POST /refund` có thể trả accepted/queued rồi worker thực hiện sau.
- Cần quan sát fake payment side effect sau bounded wait.
- Dùng correlation key và idempotency key riêng từng case.
- Nếu không quan sát được kết quả cuối cùng, đánh `INCONCLUSIVE_ASYNC`.
- Đặt thời gian tối đa, cleanup/reconciliation plan.
- Khi request bị từ chối, cả order state lẫn fake provider transaction count phải không đổi.
- Không dùng một HTTP status duy nhất làm proof of no refund.

## 41. Quality gate phải chặn cả thiếu chứng cứ bắt buộc

Một bản policy nội bộ minh họa:

```yaml
# Schema bài học, không phải cấu hình GitHub/ZAP/Semgrep chính thức.
security_quality_gate:
  target: "orders-api"
  expected_manifest_version: "orders-inventory-v1"
  require_scan_health:
    semgrep: "COMPLETE"
    codeql: "COMPLETE"
    zap: "COMPLETE"
  require_source_integrity:
    full_commit_sha_and_artifact_digest_match: true
    critical_modules_analyzed: true
    reports_parseable_and_fresh: true
  require_api_coverage:
    operation_count: 14
    operation_validated_count_min: 14
    required_authz_workflow_cases: 40
    verified_required_cases_min: 40
    critical_negative_assertions_failures_max: 0
  required_principals:
    - guest
    - customer-north
    - customer-south
    - finance
    - partner
    - admin
    - payment-service
  allow_not_applicable_only_with_review: true
  finding_policy:
    block_verified_critical_or_high: true
    block_regression_in_protected_flow: true
  on_unknown_or_missing_evidence: "BLOCK_OR_SECURITY_APPROVAL"
  artifact_retention: "restricted-per-org-policy"
```

Những con số **14 và 40** là bắt buộc trong **scenario này**; sản phẩm thật phải lấy từ inventory đã review và policy phân loại risk, không hardcode ngưỡng 100% cho mọi loại thử nghiệm ngoài phạm vi.

### 41.1. Exception không phải pass âm thầm

Nếu vì lý do an toàn không thể chủ động test payment service trên staging, policy cần:

- Mô tả case ID và vì sao chưa thể chạy.
- Alternative control/evidence (contract test, unit/integration test với fake provider).
- Risk owner/approver, TTL và giới hạn release.
- Cam kết kiểm sau khi có môi trường thích hợp.
- Giữ `NOT_COVERED_APPROVED_EXCEPTION` trên dashboard.
- Không tự đổi `verified_count` lên 40 bằng cách đánh fake PASS.

## 42. Pseudocode để đánh giá gate ba lớp

```python
def evaluate_security_gate(run):
    # Mẫu logic, không phải tool vendor code.
    if not run.artifact_matches_scans:
        return "BLOCK_PROVENANCE_MISMATCH"

    if not run.scanners_healthy_and_reports_valid:
        return "NOT_EVALUATED_SCAN_ERROR"

    if run.inventory_version != run.approved_inventory_version:
        return "BLOCK_INVENTORY_CHANGE_REVIEW"

    if run.required_operations != run.validated_operations:
        return "BLOCK_ENDPOINT_COVERAGE_GAP"

    if run.required_cases != run.validated_required_cases:
        if not run.approved_exception_covers_all_missing_cases:
            return "BLOCK_AUTHZ_WORKFLOW_COVERAGE_GAP"

    if run.confirmed_blocking_findings:
        if not run.valid_timebound_risk_exception:
            return "BLOCK_VERIFIED_SECURITY_FINDING"

    return "PASS_WITHIN_APPROVED_SCOPE"
```

Điểm chính là **kiểm provenance, health, coverage trước khi xét 0 findings**. Trong một chính sách sản xuất, hãy kiểm thêm severity/asset exposure, data quality, scan skip/error taxonomy, quyền phê duyệt và bất biến của policy evaluator.

### 42.1. Giới hạn của đoạn logic

Không đưa logic `run.confirmed_blocking_findings=false` do contributor tự điền vào PR làm input đáng tin. Collector/policy evaluator phải lấy artifact/case results từ **trusted CI jobs**, xác minh chữ ký/run provenance khi có và kiểm tra secrets/permissions. Một scanner error hoặc report thiếu không được giảm mẫu số.

## 43. CI/CD triển khai theo ba lớp kiểm chứng

```mermaid
flowchart LR
    PR["Pull request"] --> BUILD["Build + source revision"]
    BUILD --> SAST["Semgrep / CodeQL"]
    BUILD --> DEP["Deploy test build + digest"]
    DEP --> INV["Inventory source/spec/gateway diff"]
    DEP --> AUTH["Synthetic identities + state fixtures"]
    AUTH --> DAST["ZAP permitted tests"]
    AUTH --> DOMAIN["Positive/negative role/workflow assertions"]
    SAST --> Q["Trusted policy evaluator"]
    INV --> Q
    DAST --> Q
    DOMAIN --> Q
    Q --> REL{"Release approval"}
    REL -- "Blocked" --> REPAIR["Fix, enhance coverage or exception"]
    REL -- "Eligible" --> ROLL["Controlled rollout"]
```

Với PR từ nguồn chưa tin cậy, **không cấp test credentials privileged, signing keys hoặc production network access** cho code do contributor kiểm soát. DAST nên chạy sau khi build được xét duyệt trên staging/runner riêng, dùng tài khoản synthetic có quyền tối thiểu.

### 43.1. Chia fast checks và deep checks

- **PR fast gate:** Semgrep, CodeQL (hoặc policy tương đương theo ngôn ngữ), unit/security tests, inventory diff, không cần gọi live production.
- **Staging required gate:** scan healthy + authenticated API tests + role/object/state cases critical + scoped ZAP/DAST.
- **Scheduled deeper suite:** role/tenant permutations mở rộng, complex workflows, API discovery drift, versioned dependency/query scans.
- **Release audit:** căn cứ artifact digest, production deployment policy và approved exceptions.

Không coi việc deep suite chạy định kỳ là lý do bỏ qua các regression tests thiết yếu trong release path.

## 44. Inventory drift phải được đo như một thay đổi quan trọng

Sau sprint, API team thêm `POST /api/v1/orders/{id}/cancel` nhưng chưa cập nhật OpenAPI hoặc test matrix.

Nếu mẫu số vẫn giữ 14 và các test cũ đạt 14/14, dashboard **100%** nhưng đã sai thực tế. Quy trình cần:

1. Source/gateway route diff phát hiện operation mới.
2. Product owner khai báo role, data sensitivity và expected state.
3. Test inventory tăng lên 15 operations nếu endpoint thuộc scope.
4. Tạo positive/negative test cases mới.
5. Cập nhật OpenAPI/contract hoặc ghi lý do bỏ qua nếu internal-only.
6. Gate phát hiện `inventory_version` không còn khớp approved baseline.
7. Run tests và theo dõi coverage trước khi cho phép release.
8. Ghi thay đổi mẫu số vào dashboard để không so phần trăm mù.

**Coverage 14/14 hôm qua không mặc nhiên là 14/15 hôm nay.**

## 45. Công thức bao phủ đúng cho nhiều chiều

Mỗi coverage metric phải khai báo **đơn vị đếm, tập bắt buộc, thời gian và điều kiện PASS**.

\[
OperationCoverage(T)=
\frac{|\{o\in O_T:\ observed\_valid(o)\}|}{|O_T|}
\]

\[
CaseCoverage(T)=
\frac{|\{c\in C_T:\ valid\_assertion(c)\}|}{|C_T|}
\]

Trong đó:

- `O_T` là tập required method/path operations đã review ở thời điểm `T`.
- `C_T` là tập required role/object/state test cases ở cùng thời điểm.
- `observed_valid` yêu cầu đúng host/build/HTTP method và request vào intended handler.
- `valid_assertion` yêu cầu đúng principal/tenant/fixture, expected status/body/side effect và evidence.
- Các trường hợp `NOT_RUN`, `SCAN_ERROR`, `PENDING` không thuộc tử số.
- Các cases approved exception chỉ được loại/ghi riêng theo policy có audit, không xóa lặng lẽ.

**Ở baseline:** `OperationCoverage=9/14≈64.29%`; `CaseCoverage=14/40=35%`. Có thể tăng coverage mà số alerts tăng do nhìn thấy lỗi trước đó chưa được kiểm — đây là **thành công về detection surface**, không nhất thiết code mới xấu đi.

## 46. Tỷ lệ bao phủ weighted theo rủi ro

Không phải mọi operation có mức độ quan trọng bằng nhau. Với trường hợp refund và payment webhook, thiếu một endpoint có thể rủi ro cao hơn thiếu một public catalog GET.

Một thước đo bổ sung:

\[
RiskWeightedCoverage =
\frac{\sum_{c\in C} w_c\,I(c\text{ verified})}
{\sum_{c\in C} w_c}
\]

Trong đó `w_c` do risk owners phê duyệt, có version và tiêu chí minh bạch. Đây là **metric bổ sung**, không thay raw coverage và danh sách cases chưa kiểm.

Ví dụ: 40 cases gồm 10 critical weight=3 và 30 standard weight=1 → tổng weight=60. Baseline có 14 verified gồm 2 critical và 12 standard → weighted points=2×3+12=18, tức **30%** dù raw case coverage là **35%**. Chênh lệch làm nổi bật các case quan trọng đang thiếu.

**Không dùng weighted average để che một critical required case chưa kiểm**; policy có thể yêu cầu 100% critical cases cùng lúc với các KPI tổng.

## 47. Khi báo cáo sạch vì endpoint chưa được discover

Các nguyên nhân điển hình:

| Nguyên nhân | Dấu hiệu | Hành động |
|---|---|---|
| OpenAPI thiếu route | Source/gateway có, spec không. | Contract drift review, bổ sung inventory. |
| Feature flag/plan gate | Route chỉ kích hoạt ở tenant khác. | Test fixture plan được cấp phép. |
| API version rewrite | Gateway đổi `/v1`↔`/v2`. | Đối chiếu actual request routing. |
| WebSocket/GraphQL | Một URL chứa nhiều operations logic. | Tách protocol-level actions. |
| ZAP Context exclude regex | URL nằm ngoài include rules. | Xem policy scope và sửa có phê duyệt. |
| Route thiếu traffic | Site Tree không có node. | Gửi request read-only/fixture có phép. |
| Build khác spec | Spec thuộc commit mới, staging cũ. | Lấy digest/commit thật. |
| Session 302/401 | Request không tới authenticated handler. | Xác minh auth context. |
| Proxy/CDN caches | App không nhận request. | Kiểm backend trace. |
| POST bị loại vì safety | Mutating endpoint chưa kiểm. | Tạo fake integration/cleanup hoặc exception. |

Không gửi spider tự động vượt target allowlist để “tìm thêm route”; discovery phải tôn trọng phạm vi mạng và các side effects.

## 48. Khi báo cáo sạch vì role chưa được kiểm

Mọi role có thể đi vào cùng URL nhưng thấy data khác nhau. Nếu scanner chỉ dùng admin:

- Admin có thể đọc mọi object theo một policy, **không kiểm tenant isolation cho customer**.
- Một denial cần role cụ thể (finance vs customer); admin success không thay.
- Partner contract field filtering khác admin result.
- Payment-service identity/callback không thể mô phỏng bằng normal user token.
- Support role có thể đọc metadata nhưng không đọc invoice đầy đủ.
- Feature flags có thể bật cho tenant A nhưng không cho B.

Ngược lại, chỉ dùng customer Alice làm scanner account có thể không thấy các route admin/finance. **Độ bao phủ roles là danh sách principled test cases**, không chỉ đếm số tài khoản đã đăng nhập.

## 49. Khi báo cáo sạch vì chỉ kiểm trạng thái thành công

Một workflow test luôn đi theo `DRAFT → SUBMITTED → APPROVED → PAID → REFUNDED` có thể PASS, trong khi **các chuyển trạng thái không hợp lệ** vẫn được backend cho phép.

Ví dụ negative transitions cần xem:

| Start state | Action | Actor | Expected |
|---|---|---|---|
| DRAFT | approve | Finance | Deny, unchanged. |
| APPROVED but unpaid | refund | Finance | Deny, unchanged. |
| PAID | refund | Customer | Deny, unchanged. |
| PAID | refund twice | Finance | Một hiệu ứng theo idempotency policy. |
| SUBMITTED | submit again | Customer | Reject hoặc idempotent theo contract. |
| CANCELLED | approve | Finance | Deny, unchanged. |
| PAID | fake webhook replay | Fake service | Không nhân đôi thanh toán. |
| Order north | refund | Finance scoped only south | Deny, unchanged. |

**Role allow và state allow là hai kiểm tra độc lập.** Finance đúng role nhưng order chưa PAID vẫn phải bị từ chối.

## 50. Chứng cứ ngoài scanner cần cho business logic

- State-machine spec và business invariant do product owner phê duyệt.
- Integration contract với fake payment provider.
- Trạng thái trước/sau của order và payment synthetic.
- Event trace có correlation ID, không chứa token hoặc PII.
- Actor/tenant/session xác thực cho mỗi request.
- DB transaction/reconciliation evidence trong staging/lab.
- Idempotency key and retry outcome.
- Deployment digest và config revision.
- Timestamp timezone rõ và run ID.
- Tài liệu kiểm tra cạnh tranh/concurrency theo chính sách.
- Kết quả cleanup fixture và trạng thái hoàn nguyên.
- Manual triage verdict phân biệt lỗi thật với test harness flakiness.

Phần này làm cho finding có thể **tái lập, xác minh và đóng sau sửa**, thay vì chỉ là câu kể “nút refund hoạt động kỳ lạ”.

## 51. Tổ chức postmortem: vì sao pipeline xanh sai?

Một cuộc điều tra có thể tìm năm nguyên nhân:

1. **Mẫu số sai:** team lấy 12 operations trong OpenAPI làm “tất cả endpoints”, bỏ partner/webhook.
2. **Observation bị ngộ nhận:** 9 operations được quan sát nhưng dashboard hiển thị “OpenAPI imported = complete”.
3. **Danh tính thiếu:** chỉ Alice/admin; không có Bob, finance, partner, service identity.
4. **Không có stateful test harness:** không tạo trạng thái APPROVED-unpaid hoặc PAID trên fake payment.
5. **Gate xét alert count thay vì coverage:** pipeline cho PASS khi ZAP=0, không xem `14/40 verified cases`.

Điều cần làm là chỉnh **quy trình, ownership, test data và decision semantics**, không chỉ tăng số scanner hoặc chỉnh severity rules.

### 51.1. Phân biệt trách nhiệm trong sự cố

- Developer sở hữu lỗi thiếu tenant/state guard.
- QA/test engineering sở hữu definition và assertion cases cùng fixtures.
- AppSec sở hữu đánh giá kết quả, policy và triage guidance.
- API/platform owner sở hữu inventory/source/spec/gateway reconciliation.
- CI/SRE sở hữu scan health, artifact provenance, trusted gates.
- Product/risk owner phê duyệt state machine, acceptance và deadline.
- Release manager quyết định theo chính sách với bằng chứng, không ép alert count về zero.

Không đổ toàn bộ lỗi lên một scanner khi hệ thống không cung cấp dữ liệu cần thiết để nó phát hiện.

## 52. Kế hoạch khắc phục trong 48 giờ đầu (minh họa)

| Giai đoạn | Việc cần làm | Đầu ra |
|---|---|---|
| Ngay khi phát hiện | Khoanh phạm vi của hai lỗi trong staging, xác minh không thử ngoài scope. | Incident/issue record, owner và impact assumption. |
| Điều tra ban đầu | Liên kết test accounts, exact build, affected route và chứng cứ positive/negative. | Verified finding với evidence restricted. |
| Phòng ngừa | Giới hạn chức năng rủi ro trên môi trường cần thiết theo policy; không tự rollback production. | Mitigation record có TTL/approver. |
| Sửa source | Tenant guard cho invoice, state/idempotency guard cho refund. | Patch + unit/integration tests. |
| Bổ sung coverage | Update inventory, Bob/finance/partner/stand-in service identities. | 14 operations và 40 case definitions. |
| Triển khai thử | Staging deploy exact digest, chạy auth/state/side-effect checks. | Fix verification và coverage evidence. |
| Release decision | Gate theo health+coverage+findings, exceptions có phạm vi. | PASS/BLOCK/REVIEW reasoned decision. |
| Follow-up | Canary/prod affectedness review, regression và dashboard trend. | Ownership/time-bound tasks. |

“48 giờ” chỉ đặt tên **ví dụ kế hoạch hành động**, không phải cam kết thời gian cần thiết hoặc SLA áp cho mọi tổ chức. Thời điểm cụ thể do mức nghiêm trọng và policy quyết định.

## 53. So sánh trước và sau khi hoàn thiện test suite

Bảng giả định sau khi team đã bổ sung source/spec/fixtures và sửa hai findings:

| Chỉ số | Scan ban đầu | Sau khắc phục giả định |
|---|---:|---:|
| Expected operations | 14 | 14 |
| OpenAPI coverage | 12/14 | 14/14 (nếu contract owner cập nhật) |
| Valid observed operations | 9/14 | 14/14 |
| Verified required role/workflow cases | 14/40 | 40/40 |
| Semgrep critical file coverage | 98/100 | 100/100 |
| CodeQL critical modules | Payment adapter chưa xác minh | Extraction đủ module đã review |
| ZAP High/Medium alerts | 0 | 0 |
| Confirmed security defects | Chưa có đủ assertions | 2 được phát hiện và sửa có verification |
| Release gate | **BLOCK_COVERAGE_GAP** | **ELIGIBLE_WITHIN_SCOPE** nếu các điều kiện thực sự đạt |

Các giá trị ở cột sau là **mục tiêu giả định**, không phải kết quả đã chạy. Một bộ kiểm tra tốt có thể làm finding count **tăng trước khi giảm**; điều quan trọng là coverage tăng, issues được xác minh, sửa và có regression proof.

### 53.1. Vì sao không nói “pipeline phát hiện 2 lỗi ngay từ đầu”?

Hai lỗi được tìm bởi việc **bổ sung chính xác negative tenant và state tests**. Chúng có thể tồn tại từ trước; không có bằng chứng cho rằng chúng mới được đưa vào cùng ngày test. Tách `newly observed` khỏi `newly introduced`.

## 54. Một dashboard tốt phải báo dữ liệu chưa biết

```text
Orders API | staging | run DAST-20261202-01 | example data

Scanner health:
  Semgrep  COMPLETE with 2 critical files skipped => coverage incomplete
  CodeQL   COMPLETE, payment-adapter extraction not verified
  ZAP      COMPLETE, report valid for 9 observed operations

Coverage:
  Required HTTP operations:        14
  Valid observed operations:        9   (64.29%)
  OpenAPI defined operations:      12   (85.71%)
  Required authz/workflow cases:   40
  Verified cases:                  14   (35.00%)
  Invalid auth fixtures:            3
  Invalid object fixtures:          2
  Not run:                         21

Findings:
  ZAP High/Medium alerts:           0
  Verified issues at baseline:      not concluded
  Follow-up verified issues:        2 (synthetic case study)

Decision:
  NOT_RELEASE_READY: REQUIRED_COVERAGE_INSUFFICIENT
```

Dashboard phải hiển thị **data freshness, owner, target build digest, scan rule/config changes**, và cho phép bấm vào từng missing case. Không tô mọi ô thành xanh chỉ vì `0` là một số đẹp.

## 55. Báo cáo ngắn cho release manager (mẫu)

> **Orders API — đánh giá bảo mật trước release (giả định):** Semgrep/CodeQL/ZAP không ghi nhận blocking alerts trong các kết quả có được, nhưng phiên ZAP staging chỉ quan sát hợp lệ 9/14 HTTP operations; test matrix mới xác minh 14/40 role/object/workflow cases. Hai routes partner/webhook chưa nằm trong OpenAPI, và finance/payment service identities chưa được kiểm. Vì vậy **chưa đủ chứng cứ để phê duyệt phát hành theo policy**, bất kể dashboard hiển thị “0 High”. Trong follow-up synthetic tests, nhóm xác minh một vấn đề đọc invoice khác tenant và một vấn đề refund-before-PAID; developer và test owner đang bổ sung bản sửa, fixtures, regression cases và evidence trên đúng build. Không kết luận tình trạng production khi chưa có đánh giá riêng.

Đây là **bản mẫu báo cáo**, không phải kết quả tổ chức thật. Một câu báo cáo chất lượng phải nói rõ **điều đã biết, chưa biết, quyết định và next action**, không dùng “clean = safe” làm khẩu hiệu.

## 56. Bài thực hành A — kiểm đếm những gì còn thiếu

Dùng dữ liệu:

```text
Expected method/path operations: 14
OpenAPI operations:             12
Validly observed in ZAP:         9
Required authz/workflow cases:  40
Verified cases:                 14
Invalid-session cases:           3
Invalid-fixture cases:           2
Not run:                        21
High/Medium ZAP alerts:          0
```

**Câu hỏi:**

1. OpenAPI completeness là bao nhiêu?
2. Operation observation coverage là bao nhiêu?
3. Authz/workflow case coverage là bao nhiêu?
4. Ba case dùng session hết hạn có tính PASS không?
5. Hai case dùng ID không tồn tại có tính negative authorization PASS không?
6. Có bao nhiêu operation chưa quan sát?
7. Có thể nói “no vulnerabilities” từ ZAP 0 alerts không?
8. Mẫu số là 14 hay 12 khi đánh giá required surface?
9. Vì sao GET invoice đã observed mà BOLA vẫn chưa được kiểm?
10. Finance refund chưa kiểm thuộc loại gap nào?

**Đáp án:** 12/14≈85.71%; 9/14≈64.29%; 14/40=35%; 3 và 2 không hợp lệ nên không được cộng; 5 operations thiếu; chưa thể nói toàn bộ app an toàn; mẫu số phải lấy từ inventory đủ và đã review.

## 57. Bài thực hành B — thiết kế negative authorization tests

Cho synthetic fixtures:

```text
Alice: north; order N-101; invoice INV-N-101
Bob: south;   order S-201; invoice INV-S-201
```

Yêu cầu viết **tối thiểu sáu assertions** để kiểm tra:

- Alice đọc invoice của mình.
- Bob đọc invoice của mình.
- Alice không đọc invoice của Bob.
- Bob không đọc invoice của Alice.
- Guest không đọc invoice.
- Request denied không trả lộ metadata/URL tải invoice.
- Test principal vẫn xác thực suốt các requests.
- Target build/fixture state giống nhau giữa positives và negatives.

**Lỗi thường gặp:** chỉ ghi “HTTP 404” mà không xác minh foreign ID thực sự tồn tại, hoặc negative request bị 401 vì auth cookie hết hạn. Bài đúng phải chỉ ra cách phân biệt hai trường hợp đó.

## 58. Bài thực hành C — viết bảng chuyển trạng thái thanh toán

Hoàn thiện bảng:

| Start | Event | Actor | Expected state | Side effect |
|---|---|---|---|---|
| DRAFT | submit | Owner | SUBMITTED | Không có payment. |
| SUBMITTED | approve | Finance | APPROVED | Không refund. |
| APPROVED | verified payment | Signed fake callback | PAID | Một fake payment confirmation. |
| PAID | refund | Finance | REFUNDED | Một fake refund. |
| APPROVED | refund | Finance | **APPROVED** | **Không refund**. |
| PAID | refund | Customer | **PAID** | **Không refund**. |
| REFUNDED | refund retry | Finance | REFUNDED | Không hoàn tiền lần hai. |
| APPROVED | invalid payment callback | Untrusted | APPROVED | Không chuyển PAID. |

Hãy bổ sung assertions về tenant, idempotency key, audit, atomicity, event replay và cleanup. Không test trên provider thật; sử dụng fake provider có thể kiểm đếm side effects.

## 59. Bài thực hành D — thiết kế CI gate khi scanner báo sạch

Cho một pipeline:

```text
semgrep_exit = 0
codeql_exit = 0
zap_exit = 0
zap_alerts = 0
openapi_routes = 12
expected_routes = 14
observed_routes = 9
verified_role_cases = 14
required_role_cases = 40
```

**Nhiệm vụ:**

1. Thiết kế thứ tự check provenance → health → inventory → role/workflow coverage → blocking findings.
2. Viết trạng thái trả về phù hợp.
3. Chỉ rõ đầu vào nào phải được trusted collector xác minh.
4. Xác định 3 cột/dashboard cần báo riêng.
5. Đề xuất cách xử lý khi finance identity không được cấp phép.
6. Đề xuất ngoại lệ có TTL nếu không thể test webhook trên staging.
7. Ngăn report empty vì lỗi upload được coi `0 alerts`.
8. Đặt điều kiện để cho phép release trở lại.

**Đáp án:** `BLOCK_COVERAGE_GAP` hoặc `REVIEW_REQUIRED` theo policy, tuyệt đối không `PASS` chỉ từ exit codes và 0 alerts.

## 60. Bài thực hành E — triage một HTTP 200 gây hiểu nhầm

Tester thấy Alice→S-201 invoices trả 200. Hãy trả lời:

1. Có phải trang login hoặc SPA fallback thay vì JSON invoice?
2. Session Alice còn hợp lệ?
3. ID S-201 có thuộc Bob thật theo fixture?
4. Bob→S-201 positive có đạt không?
5. Có cache/gateway response khiến body không đến từ app?
6. Response có chứa dữ liệu hóa đơn foreign hay chỉ placeholder?
7. Build digest/route/backend trace có khớp?
8. Có thể reproduce an toàn trên cùng fixture?
9. Verdict `VERIFIED_BOLA` hay `INCONCLUSIVE` và vì sao?
10. Patch/regression nào cần bắt buộc?

**Gợi ý:** Không kết luận từ status 200 đơn lẻ. Phải chứng minh principal/object/response data và target đúng. Nếu mọi điều kiện đạt và foreign invoice thực sự lộ, đây là finding cần sửa theo policy.

## 61. Bài thực hành F — lập kế hoạch cải thiện coverage 4 tuần

Một kế hoạch minh họa theo các đợt, không phải deadline bắt buộc:

| Đợt | Ưu tiên | Bằng chứng đầu ra |
|---|---|---|
| 1 | Chốt inventory từ source, OpenAPI và gateway; bổ sung 2 routes thiếu. | Reviewed inventory v2, operation IDs và owners. |
| 2 | Thiết lập Bob/finance/partner/fake payment test identities. | Auth verification, fixtures và scope approval. |
| 3 | Thêm positive/negative tests cho tenant, invoice, refund state, signature/idempotency. | 40-case ledger và reproducible tests. |
| 4 | Chạy required SAST/DAST/gate trên đúng build, remediate và retest. | Health, coverage, verified issue closure và decision record. |

Nếu không đủ điều kiện làm trong 4 tuần, cập nhật kế hoạch theo team capacity/risk; không giảm required cases bằng cách xóa những gì khó test.

## 62. Rubric chấm bài (100 điểm)

| Tiêu chí | Điểm | Điều kiện |
|---|---:|---|
| Giải thích clean report vs covered scope | 15 | Không đồng nhất 0 alerts với no vulnerabilities. |
| Inventory 14 operations/13 templates | 15 | Tìm đúng 2 contract gaps và 5 observed gaps. |
| Role/tenant authorization matrix | 20 | Positive/negative controls đủ, principal và fixture hợp lệ. |
| Stateful workflow/payment safety | 15 | DRAFT→PAID→REFUNDED, denied states, idempotency. |
| Semgrep/CodeQL/ZAP limitations | 10 | Phân biệt SAST, DAST, tool health và missing evidence. |
| Coverage math và metrics | 10 | Tính 12/14, 9/14, 14/40 đúng mẫu số. |
| CI/CD gate và exception workflow | 10 | Fail-safe, provenance, review/TTL và release criteria. |
| Báo cáo, an toàn và bảo vệ evidence | 5 | Có owner, data redaction, synthetic fixtures. |
| **Tổng** | **100** | Có minh chứng và giới hạn rõ ràng. |

Không chấm đạt nếu người học quét production/bên thứ ba không có phép, dùng tài khoản/dữ liệu thanh toán thật, gửi request hoàn tiền gây side effect hoặc tự xóa các cases chưa được kiểm để tăng coverage.

## 63. Checklist nghiệm thu trước khi chốt một “clean report”

| Nhóm | Câu hỏi kiểm chứng |
|---|---|
| Service scope | Đúng service/API version/environment và expected build? |
| Source provenance | Commit, image digest, config revision đã xác minh? |
| Scanner execution | Semgrep/CodeQL/ZAP thực sự chạy và exit/report valid? |
| Freshness | Report thuộc chính run/build, không stale/cache? |
| Source coverage | File/modules critical được phân tích, không skip/timeout? |
| CodeQL extraction | Databases và query packs bao phủ languages/modules required? |
| DAST inventory | Method/path templates đã đối chiếu source/spec/gateway? |
| Contract gaps | Routes thiếu trong OpenAPI có owner và xử lý? |
| Runtime discovery | HTTP History có actual requests đúng backend? |
| Auth state | Test principal được xác minh bởi trusted session/IdP? |
| Role coverage | Customer A/B, finance, partner, admin, service identities đủ? |
| Tenant/object | Own và foreign fixtures tồn tại, positive/negative controls đạt? |
| Body fields | Không rò metadata hoặc download link foreign? |
| Workflow | Legal/illegal state transitions và side effects được kiểm? |
| Fake integrations | Payment/refund/webhook chỉ dùng provider/test data an toàn? |
| Idempotency | Retry/replay không gây duplicate effect? |
| Passive/active | ZAP mode và tác động scan nằm trong scope được duyệt? |
| Scanner findings | Raw alerts khác verified issues và manual domain tests? |
| Metrics | 14 operations và 40 required cases có version/denominator? |
| Missing cases | NOT_COVERED được hiển thị, không tự chuyển PASS? |
| Policy exception | Owner, approver, TTL, residual risk và compensating control? |
| Risk | Critical routes/cases có yêu cầu riêng, không bị average che? |
| Gate | Health → coverage → findings, fail-safe on unknown? |
| Remediation | Fix có test chứng minh trên đúng artifact và env? |
| Audit | Raw evidence, decision, timestamps và source refs được giữ? |
| Secrets | Tokens/cookies/PII được redact, artifacts có ACL/retention? |
| Cleanup | Synthetic fixtures được reset và side effects đối soát? |

## 64. Tài liệu chính thức nên dùng khi áp dụng vào hệ thống thật

| Nguồn | Liên quan |
|---|---|
| [OWASP API Security Top 10 2023](https://owasp.org/API-Security/) | BOLA, BFLA, business-sensitive resource flows và API inventory. |
| [OWASP API1:2023 Broken Object Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/) | Test object authorization và owner boundaries. |
| [OWASP API5:2023 Broken Function Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa5-broken-function-level-authorization/) | Role/function-level enforcement. |
| [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/) | Testing authentication, authorization và business logic. |
| [OWASP ZAP OpenAPI Support](https://www.zaproxy.org/docs/desktop/addons/openapi-support/) | Import spec và target handling. |
| [OWASP ZAP Contexts](https://www.zaproxy.org/docs/desktop/start/features/contexts/) | Scope, include/exclude và contexts. |
| [OWASP ZAP Authentication](https://www.zaproxy.org/docs/desktop/start/features/authentication/) | Auth method/session handling. |
| [OWASP ZAP Automation Framework](https://www.zaproxy.org/docs/desktop/addons/automation-framework/) | Job lifecycle/report policy. |
| [Semgrep CLI Reference](https://semgrep.dev/docs/cli-reference) | Targeting, scan/CI flags và output/error handling. |
| [Semgrep Rule Writing](https://semgrep.dev/docs/writing-rules/overview) | Pattern/taint rules và các giới hạn mô hình. |
| [CodeQL Code Scanning](https://docs.github.com/en/code-security/code-scanning/introduction-to-code-scanning/about-code-scanning-with-codeql) | Source analysis, query packs và alerts. |
| [CodeQL CLI Database Analyze](https://docs.github.com/en/code-security/reference/code-scanning/codeql/codeql-cli-manual/database-analyze) | Database/query run và SARIF output. |
| [GitHub SARIF Support](https://docs.github.com/en/code-security/reference/code-scanning/sarif-files/sarif-support) | Kết quả scan, fingerprints và versioned alerts. |
| [OpenAPI Specification](https://spec.openapis.org/oas/latest.html) | Operations, HTTP methods, paths và schema contract. |

Các tài liệu này cung cấp nguyên tắc và hướng tra cứu; khi áp dụng cần kiểm **phiên bản tool/add-on, license, chính sách tổ chức, quyền môi trường và điều kiện test**. Không được biến ví dụ `14/40` thành một tiêu chuẩn bảo mật chung hoặc xem lesson như chứng chỉ kiểm thử hoàn tất.

## 65. Tổng kết: sạch trong phạm vi nhỏ không bằng an toàn toàn hệ thống

Case Orders API bắt đầu bằng **Semgrep 0 blocking, CodeQL 0 High và ZAP 0 High/Medium**, nhưng việc đối chiếu cho thấy OpenAPI chỉ mô tả **12/14 operations**, ZAP chỉ quan sát **9/14**, và bộ test quyền/luồng nghiệp vụ chỉ xác minh **14/40 required cases**. Các test hợp lệ tiếp theo trên fixture synthetic mới phát hiện được hai vấn đề: **đọc hóa đơn khác tenant** và **refund khi chưa PAID**. Đây không phải hai lỗ hổng “mới sinh ra do test”, mà là các vấn đề **mới được quan sát nhờ tăng coverage**.

Ba nguyên tắc quan trọng nhất:

1. **Mẫu số phải đáng tin:** lấy inventory từ source, OpenAPI, gateway và runtime; phân biệt path, method, principal, object, tenant và business state, không lấy các URL thấy trong scanner làm toàn bộ ứng dụng.
2. **Tình trạng run, coverage và findings phải tách riêng:** zero alerts chỉ có ý nghĩa khi report mới/đầy đủ và những case bắt buộc có bằng chứng. Auth failures, missing fixtures, skipped source files hoặc incomplete extraction không được đánh PASS.
3. **CI/CD cần bằng chứng và khả năng khôi phục:** block/review khi coverage thiếu; dùng synthetic fixtures, regression tests và safe state transitions; chỉ xác minh bản sửa trên đúng artifact và scope đã được cấp phép; giữ exception có owner/TTL và audit.

Trong **DEVSECOPS_SAST_DAST**, Semgrep và CodeQL hỗ trợ phát hiện vấn đề ở mã nguồn, ZAP cho biết hành vi của ứng dụng đang chạy, nhưng **không công cụ nào tự biết toàn bộ vai trò, tenant và quy tắc nghiệp vụ nếu hệ thống kiểm thử không cung cấp chúng**. Chất lượng một báo cáo bảo mật phải được đánh giá qua **những gì thực sự đã kiểm, những gì chưa kiểm và điều gì đã được xác minh**, không chỉ qua màu xanh của pipeline.
