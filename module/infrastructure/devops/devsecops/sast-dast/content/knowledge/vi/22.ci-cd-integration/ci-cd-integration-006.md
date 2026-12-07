# Chờ ứng dụng sẵn sàng, nạp dữ liệu và xác minh đăng nhập trước DAST

Một job CI/CD vừa triển khai bản staging của ứng dụng Spring Boot, đợi cố định 20 giây rồi chạy **OWASP ZAP**. Kết quả hiện “0 high alerts”. Tuy nhiên, migration chưa hoàn tất; scanner chỉ nhìn thấy trang login, còn hai tài khoản kiểm thử và các document private chưa tồn tại. Một lần chạy khác, HTTP `GET /health` trả `200 OK` nhưng API xử lý đơn hàng vẫn không thể kết nối message broker. Những lần quét này có thể **không chạm đúng mã và quyền truy cập mà nhóm muốn kiểm**, khiến dashboard “xanh” nhưng không có bằng chứng bảo mật thực chất.

Bài thuộc chương **Tích hợp CI/CD** của module **DEVSECOPS_SAST_DAST**. Mục tiêu là xây chuỗi tiền điều kiện chắc chắn trước **Dynamic Application Security Testing (DAST)**: xác nhận đúng bản build đã triển khai, **chờ readiness có deadline**, **nạp và xác minh test fixtures**, **đăng nhập bằng tài khoản test**, kiểm **danh tính/role/tenant** và **protected routes** qua đúng session mà ZAP dùng, rồi mới cho scanner hoạt động. Quy trình này bổ sung SAST bằng **Semgrep/CodeQL**: SAST xem code, còn DAST xác minh hành vi của **ứng dụng thực sự đang chạy**.

> **Phạm vi an toàn:** Mọi ví dụ dùng host và tài khoản giả trên staging/preview được cấp phép. Không tạo dữ liệu thử hoặc active scan lên production, không dùng credentials người thật, không đưa token/cookies/PII vào báo cáo, không thử các mutation có side effect ngoài sandbox. Scanner phải có host allowlist, giới hạn workload và cleanup.

## 1. Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt **liveness, startup, readiness, functional readiness và DAST readiness**.
2. Thiết kế vòng **bounded polling** thay cho `sleep 30`; kiểm response body, status, version và các lỗi terminal.
3. Xác minh bản build mà scanner truy cập khớp commit/artifact/digest được kỳ vọng, kể cả qua ingress và proxy.
4. Nạp fixture **deterministic, idempotent, isolated, observable, recoverable** có users/roles/tenants/objects/grants.
5. Kiểm schema migrations, asynchronous worker, search index và trạng thái dữ liệu bằng **readback**.
6. Xác minh đăng nhập không chỉ bằng HTTP `200`/`302` hay cookie, mà bằng `whoami`/protected canary.
7. Tách từng token/cookie jar/CSRF theo user, tránh nhầm negative test BOLA thành user đọc dữ liệu của chính mình.
8. Cấu hình ZAP Context, authentication method, session handling, logged-in/logout indicators và authorized routes.
9. Thiết kế CI/CD **fail closed**: thiếu readiness, seed, authentication hoặc scan coverage không được tự thành `DAST_PASS`.
10. Lưu bằng chứng, xử lý flaky tests và dọn dữ liệu thử mà không làm mất audit trail.

## 2. Vì sao điều kiện tiên quyết DAST quan trọng?

DAST gửi request tới ứng dụng đang chạy. Nếu target chưa sẵn sàng, tool không thể biết đó là lỗi ứng dụng, hạ tầng, thiếu dữ liệu hay lỗ hổng bảo mật, trừ khi pipeline kiểm các điều kiện này riêng.

| Sai lệch trước scan | Scanner có thể thấy | Kết luận sai nếu chỉ đếm alerts |
|---|---|---|
| Server/ingress chưa nhận traffic | `ECONNREFUSED`, `502/503` | “0 lỗ hổng”, dù không có response đúng |
| Database chưa migrate | HTTP `500` hoặc business data rỗng | Lầm lẫn lỗi schema với lỗi validation |
| Quét nhầm bản deploy cũ | Endpoint/vulnerability cũ | Tưởng bản sửa không hiệu quả |
| API redirect sang trang login | HTTP `200` HTML | Tưởng đã kiểm authenticated API |
| User A mất token | Toàn bộ cross-owner request trả `401` | Tưởng BOLA đã được sửa |
| Seed sai ID của tài liệu Bình | `404` trên object không tồn tại | Tưởng authorization đã chặn |
| Seed hai users ở hai tenant nhưng không có cặp cùng tenant | Cross-tenant deny | Bỏ sót same-tenant horizontal BOLA |
| ZAP dùng token admin duy nhất | Đọc được mọi object | Không kiểm role của user thường |
| Worker async chưa xử lý | API trả `202` rồi search rỗng | Bỏ sót route/flow cần quét |
| Active scan gây xóa test data | Các test sau trả `404` | False negatives và side effect |

**Nguyên tắc:** DAST “không thấy” chỉ có nghĩa khi chứng minh nó đã **đi được đúng đường, tới đúng state, dùng đúng identity và input**.

### 2.1. SAST và DAST khác nhau về tiền điều kiện

SAST cần correct repository revision, source scope, language extractor, rule pack và result integrity. DAST cần tất cả những gì liên quan đến runtime: deploy, ingress, auth, data fixtures, browser/JS, backends và scanner contexts. `Semgrep/CodeQL PASS` **không làm ứng dụng sẵn sàng**, còn `ZAP exit code 0` không chứng minh đủ coverage.

### 2.2. Chuỗi điều kiện

```mermaid
flowchart TD
    A["Build artifact\ncommit + digest"] --> B["Deploy preview/staging"]
    B --> C["Rollout + ingress readiness\nTLS/DNS/routing"]
    C --> D["Application readiness\nhealth + functional canary"]
    D --> E["Schema migration\nrequired dependencies"]
    E --> F["Seed deterministic fixtures\nroles, tenants, objects"]
    F --> G["Readback/consistency checks"]
    G --> H["Create isolated test sessions"]
    H --> I["Verify identity + protected\npositive/negative controls"]
    I --> J["Configure ZAP Context/auth"]
    J --> K["Probe protected request\nthrough ZAP session"]
    K --> L["Check safe scope + API inventory"]
    L --> M["Run DAST and record coverage"]
    M --> N["Cleanup + redacted evidence\nsecurity quality gate"]
```

Mỗi bước phải có **tiêu chí PASS/FAIL**, không chỉ chạy lệnh rồi bỏ qua exit code.

## 3. Năm cấp độ sẵn sàng không nên nhầm lẫn

### 3.1. Liveness: process còn sống

Liveness trả lời process có còn hoạt động không. Ví dụ Spring Boot Actuator có `/actuator/health/liveness` theo cấu hình. Liveness không chứng minh database đã migrate, role/user đã có hoặc test API gọi được.

### 3.2. Startup: khởi tạo đã hoàn thành tới mức cần thiết

Kubernetes có startup probe để cho phép container có quá trình khởi động dài mà không bị liveness probe restart quá sớm. Startup probe không tạo dữ liệu test hoặc khẳng định auth đã hoạt động.

### 3.3. Readiness: instance có thể nhận traffic

Readiness probe xác định pod có sẵn sàng tham gia serving hay không. Một readiness endpoint có thể chỉ phản ánh các thành phần tối thiểu theo chính sách, **không nhất thiết đồng nghĩa toàn bộ business flows đã sẵn sàng**. Không nhồi mọi dependency chập chờn vào liveness để tránh restart loop.

### 3.4. Functional readiness: flow cần kiểm hoạt động

Ví dụ `GET /api/qa/status`/protected read endpoint chứng minh schema, database, router, policy và service cần dùng thực sự hoạt động trên bản build này. Một số flow cần queue worker hoặc index; phải chọn canaries đúng nghiệp vụ.

### 3.5. DAST readiness: identity, fixture và scanner đều sẵn sàng

Phải có **dữ liệu đúng owner/tenant**, auth sessions còn hiệu lực, protected requests thành công, người gọi không được đọc object private của người khác và ZAP đã dùng chính Context đó.

| Cấp độ | Tín hiệu | Điều chưa chứng minh |
|---|---|---|
| Liveness | `200/UP` ở health | DB, auth, business flow |
| Startup | Startup probe pass | Readiness/fixtures |
| Readiness | Kubernetes/Actuator ready | Data seed và scanner credentials |
| Functional readiness | Business canary trả đúng marker | Đúng identity trong ZAP |
| DAST readiness | Whoami + protected route qua scanner, scope hợp lệ | Không có lỗ hổng, chỉ đủ điều kiện quét |

## 4. Đúng artifact, đúng môi trường và final target

Một preview host có thể còn route tới replica cũ trong rolling deployment; CDN/service worker có thể trả JS bundle cũ dù backend đã update. DAST phải có **target contract**.

```yaml
target:
  serviceKey: svc-document-api
  environment: preview
  origin: https://preview-427.example.test
  sourceCommit: abc1234
  artifactBuildId: preview-427
  containerDigest: sha256:illustrative-not-real
  expectedSchemaVersion: schema-427
  featureFlagProfile: dast-staging
```

Đây là dữ liệu giả. `buildId` và digest nên lấy từ build registry/deployment metadata đáng tin, không từ parameter client có thể tự gửi.

### 4.1. Kiểm tra cả đường thực mà ZAP sẽ gọi

```text
ZAP runner
  → DNS / HTTPS certificate
  → ingress / API gateway
  → load balancer / service mesh
  → application replicas
  → database / cache / broker / identity provider
```

Probe trực tiếp pod `localhost` có thể PASS khi HTTPS ingress, redirect, cookie domain hoặc gateway route vẫn sai. **Đường public/staging cuối** mà scanner dùng cũng phải được kiểm, nhưng internal health endpoint nhạy cảm không nhất thiết được công khai. Dùng deployment metadata kết hợp protected business canary.

### 4.2. Tránh cache trả trạng thái cũ

Một response `GET /health` có thể được proxy cache không phù hợp. Đối với build canary, dùng `Cache-Control: no-store` khi có thể và đảm bảo origin thực được gọi. Nếu rolling deploy, kiểm desired replicas/revision/digest đã đồng nhất trước khi xác minh qua ingress.

### 4.3. Sai build là lỗi precondition nghiêm trọng

Nếu pipeline test commit `abc1234` nhưng backend đang chạy `old123`, không nên chạy tiếp rồi kết luận bản vá của PR đã thất bại/thành công. Trả `WRONG_BUILD` và giữ diagnostics về routing/artifact provenance.

## 5. Tại sao `sleep N` không đủ?

Thời gian khởi động không cố định: pull image, migrate DB, warm caches, queue backlog, scale cluster và DNS có thể thay đổi. `sleep 20` vừa có thể quá ngắn, vừa có thể tốn thời gian không cần thiết. Ngủ đủ thời gian **không kiểm điều kiện nào đã thành công**.

### 5.1. Bounded polling

Một chương trình chờ đúng cách cần:

1. Deadline tổng, ví dụ 2 phút theo staging policy.
2. Timeout từng request, ví dụ 3 giây hoặc phần thời gian còn lại.
3. Backoff có giới hạn và jitter nhỏ để tránh dồn tải.
4. Phân biệt retryable (connection refused trong startup, `502/503` tạm) và terminal (host không nằm trong allowlist, TLS invalid, wrong build sau rollout, auth endpoint sai).
5. Kiểm response body/Content-Type/build, không chỉ status `200`.
6. Gọi endpoint **read-only**, không retry các mutation nguy hiểm.
7. Dùng monotonic clock để tính elapsed time.
8. Ghi attempts, elapsed, response category — **không log token/cookie/raw private body**.
9. Fail với mã trạng thái có ý nghĩa khi hết hạn.
10. Không dùng `--insecure` hoặc tắt TLS validation để “vượt” lỗi chứng chỉ.

### 5.2. Pseudocode

```text
deadline = monotonicNow() + maxWait

while monotonicNow() < deadline:
    response = GET readinessCanary within perRequestTimeout

    if response proves expected build and readiness:
        return READY

    if response signals unsafe target or terminal misconfiguration:
        return PRECONDITION_FAILED

    sleep boundedBackoffWithJitter()

return READY_TIMEOUT
```

**Phân biệt:** `503` trong thời gian khởi động có thể retry; `200` chứa HTML login thay vì JSON canary phải được xem là sai flow, không tự PASS.

## 6. Ví dụ Node.js polling readiness (chỉ môi trường được phép)

Ví dụ chạy trên Node.js 20+ với `fetch` và `AbortSignal.timeout`. Script này không thay thế migration/seed/auth verification.

```javascript
// ci/wait-readiness.mjs — ví dụ minh họa; đổi allowlist theo môi trường.
import { performance } from "node:perf_hooks";

const origin = process.env.DAST_TARGET_ORIGIN;
const expectedBuild = process.env.EXPECTED_BUILD_ID;
const deadlineMs = 120_000;
const requestTimeoutMs = 4_000;

if (!origin || !expectedBuild) {
  throw new Error("Missing DAST_TARGET_ORIGIN / EXPECTED_BUILD_ID");
}
const u = new URL(origin);
if (u.protocol !== "https:" ||
    !u.hostname.endsWith(".example.test")) {
  throw new Error("Target outside approved staging scope");
}
const endpoint = new URL("/internal/qa-readiness", u).toString();

const start = performance.now();
let attempt = 0;

while (performance.now() - start < deadlineMs) {
  ++attempt;
  const remaining = deadlineMs - (performance.now() - start);
  const timeout = Math.max(1, Math.min(requestTimeoutMs, remaining));
  try {
    const response = await fetch(endpoint, {
      method: "GET",
      cache: "no-store",
      redirect: "manual",
      signal: AbortSignal.timeout(timeout)
    });

    if (response.status === 401 || response.status === 403 ||
        (response.status >= 300 && response.status < 400)) {
      throw new Error("TERMINAL: unexpected auth or redirect");
    }
    if (response.status === 200) {
      const type = response.headers.get("content-type") || "";
      if (!type.includes("application/json")) {
        throw new Error("TERMINAL: readiness response not JSON");
      }
      const body = await response.json();
      if (body.ready === true && body.buildId === expectedBuild) {
        console.log("Readiness verified; attempts:", attempt);
        process.exit(0);
      }
      if (body.ready === true && body.buildId !== expectedBuild) {
        throw new Error("TERMINAL: wrong application build");
      }
    } else if (![429, 502, 503, 504].includes(response.status)) {
      throw new Error("TERMINAL: unexpected HTTP status");
    }
  } catch (error) {
    if (String(error.message).startsWith("TERMINAL:")) throw error;
    // Startup connection errors or request timeouts may be retried.
    console.log("Readiness retry attempt:", attempt);
  }

  const left = deadlineMs - (performance.now() - start);
  if (left <= 0) break;
  const backoff = Math.min(5_000, 500 * (2 ** Math.min(attempt, 4)));
  const jitter = Math.floor(Math.random() * 200);
  await new Promise(resolve =>
    setTimeout(resolve, Math.min(left, backoff + jitter)));
}
throw new Error("READY_TIMEOUT for staging build");
```

**Giới hạn:** Endpoint là ví dụ phải được cài đặt. Hostname suffix check ở đây là kiểm soát minh họa; pipeline thật cần policy chống redirects/DNS rebinding và bảo vệ request credentials nếu origin đến từ untrusted PR. Trong rolling deploy, build mismatch có thể cần chờ orchestrator rollout xong trước khi coi terminal. Network/TLS errors nên được phân loại kỹ hơn theo policy, không retry một certificate sai đến timeout. Chỉ xác minh health + build **chưa** có nghĩa DAST-ready.

## 7. Spring Boot Actuator và Kubernetes

### 7.1. Actuator readiness

Với Spring Boot có Actuator/availability probes đúng phiên bản:

```text
/actuator/health/liveness
/actuator/health/readiness
```

Cấu hình minh họa:

```properties
management.endpoint.health.probes.enabled=true
management.endpoints.web.exposure.include=health,info
```

Đường dẫn thực và cách bật health groups tùy version, management port, security filter và proxy. Không lộ DB host, stack trace, internal credentials qua health detail công khai.

### 7.2. Kubernetes probes

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: document-api
spec:
  replicas: 2
  selector:
    matchLabels:
      app: document-api
  template:
    metadata:
      labels:
        app: document-api
    spec:
      containers:
        - name: app
          image: registry.example.test/document-api@sha256:REPLACE_DIGEST
          ports:
            - name: http
              containerPort: 8080
          startupProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 5
            failureThreshold: 40
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
```

Đây là fragment minh họa, chưa có resource requests/limits, RBAC, security context, secrets hoặc image digest thật. Probe pass không tự seed users và không đảm bảo ZAP login. `kubectl rollout status` cũng chỉ chứng minh trạng thái rollout theo orchestrator, **không phải readiness của từng security flow**.

### 7.3. Hai gates cần tách

```text
Infrastructure gate:
  desired/available replicas, ingress, TLS, DNS, build digest.

Application security preflight:
  schema/migration, functional canary, seed, identity, ZAP context.
```

Đặt một `readinessProbe` quá phức tạp cũng có thể gây outage khi downstream chập chờn; thiết kế probe theo availability model thực, rồi dùng một **CI functional canary** bổ sung cho DAST.

## 8. Migration và dependencies: health có thể “xanh giả”

Một DAST workflow có thể đụng các dependencies:

- **Database:** kết nối thành công nhưng schema migration chưa tương thích build.
- **Cache:** stale session/permission hoặc dữ liệu của run trước.
- **Search index:** tài liệu đã có trong DB nhưng chưa xuất hiện ở search.
- **Queue/broker:** message đã được enqueue nhưng worker chưa xử lý.
- **Identity provider:** login trả token nhưng issuer/audience/role không phù hợp.
- **Frontend assets:** backend mới nhưng JS bundle được cache từ phiên bản cũ.
- **Feature flags:** security path bật trên một replica nhưng tắt trên replica khác.

### 8.1. Functional canary chỉ đọc

Ví dụ:

```http
GET /internal/qa-readiness HTTP/1.1
Host: preview-427.example.test
Accept: application/json
Cache-Control: no-cache
```

Response giả:

```json
{
  "ready": true,
  "buildId": "preview-427",
  "schemaVersion": "schema-427",
  "capabilities": {
    "documentRead": true,
    "documentWriteSandbox": true,
    "testIdentityConfigured": true
  }
}
```

Endpoint nội bộ phải được bảo vệ và chỉ lộ metadata tối thiểu. Không dùng `X-Environment` do client gửi để bật đường seed đặc quyền. Có thể thay endpoint này bằng deployment metadata + protected API checks nếu không muốn nhúng QA status trong production artifact.

### 8.2. Readback ở lớp test thực dùng

Nếu DAST kiểm search endpoint, chỉ chứng minh DB row tồn tại chưa đủ; phải chờ index. Nếu kiểm async mutation, đừng coi `HTTP 202 Accepted` là side effect đã hoàn tất. Dùng polling bounded cho trạng thái cuối, có cutoff và reason rõ `FIXTURE_NOT_READY`.

## 9. Thiết kế fixtures cho BOLA, BFLA, BOPLA và dữ liệu động

Một bộ dữ liệu bảo mật không chỉ tạo admin và một sample item. Cần **positive controls** và **negative controls** theo quyền thật.

### 9.1. Danh tính

| Account alias | Role | Tenant | Mục đích |
|---|---|---|---|
| `qa-an` | VIEWER | Alpha | Đọc object riêng; thử cross-owner |
| `qa-binh` | VIEWER | Alpha | Owner object private khác |
| `qa-chi` | VIEWER | Beta | Cross-tenant isolation |
| `qa-editor-an` | EDITOR | Alpha | Legitimate mutation |
| `qa-admin-alpha` | TENANT_ADMIN | Alpha | Function-level policy |
| `anonymous` | — | — | Authentication boundary |

### 9.2. Objects và quyền

| Fixture | Owner / tenant | Policy | Marker |
|---|---|---|---|
| `doc-an-427` | An / Alpha | Private | `AN_ONLY_427` |
| `doc-binh-427` | Bình / Alpha | Private | `BINH_ONLY_427` |
| `doc-chi-427` | Chi / Beta | Private | `CHI_ONLY_427` |
| `doc-binh-shared-427` | Bình / Alpha | READ grant cho An | `SHARED_READ_427` |
| `doc-public-427` | Public theo policy | Public read | `PUBLIC_427` |

**Bắt buộc có A và B cùng role/cùng tenant**, vì test chỉ khác tenant có thể đi qua tenant filter đúng nhưng vẫn bỏ sót horizontal BOLA trong một tenant.

### 9.3. Dữ liệu cho mutation và input validation

- Một object mà editor được phép rename, có `version`/`updatedAt` để đo side effect.
- Một object của editor khác, expected DENY + no side effect.
- Một share READ grant, xác minh không tự nâng thành EDIT hoặc SHARE.
- Field nhạy cảm như `privateNote` hoặc owner email giả để kiểm property-level access.
- Text có Unicode và HTML marker vô hại để kiểm encoding/rendering.
- Object ID không tồn tại để phân biệt missing data và policy denial.
- Async job fixture hoặc event marker nếu service dùng queue/worker.

Không seed dữ liệu thanh toán/emails thật hoặc kích hoạt bên thứ ba; khóa outbound network side effects theo test environment.

## 10. Một seed job đúng phải có năm tính chất

**Deterministic:** Cùng fixture spec/version và run namespace tạo cùng loại object/quan hệ. Nếu ID random, phải có manifest gắn test aliases với ID thực.

**Idempotent:** Seed retry không nhân đôi tài khoản, grants, tài liệu. Dùng unique test keys/upsert/Idempotency-Key nếu server hỗ trợ, không retry POST một cách mù quáng.

**Isolated:** Mỗi preview/CI run có namespace riêng, tránh jobs ghi đè nhau. Nếu dùng staging shared, phải có khóa/TTL và không dùng chung mutable objects giữa runs.

**Observable:** Seed trả count/fixture IDs, nhưng readback xác minh owner/tenant/grants/markers. Một `201` hoặc “created 5 rows” không chứng minh permissions đúng.

**Recoverable:** Cleanup chỉ xóa run namespace của chính job; có owner, TTL, rollback và báo cleanup failure. Không xóa toàn database staging để “dọn sạch”.

```mermaid
flowchart TD
    A["CI runNamespace + fixture version"] --> B["Trusted provisioner"]
    B --> C["Create/upsert test identities"]
    C --> D["Create tenants/roles/objects/grants"]
    D --> E["Wait bounded consistency"]
    E --> F["Readback exact data + policy"]
    F --> G{"Fixture invariant PASS?"}
    G -->|"No"| H["SEED_INVALID\nabort DAST"]
    G -->|"Yes"| I["Redacted fixture manifest"]
    I --> J["DAST tests"]
    J --> K["Restore/cleanup runNamespace"]
```

### 10.1. Seed không phải đường quản trị công khai

Provisioner có quyền mạnh hơn scanner, nên phải:

- Sử dụng identity đặc quyền tối thiểu, TTL ngắn, secret store và audit.
- Chỉ chạy trong staging/preview được xác minh từ server-side environment.
- Ràng buộc tenant/namespace và resource quotas.
- Không để endpoint seed public hoặc không auth trong production.
- Không dùng provisioner token cho ZAP thay token VIEWER.
- Tách provisioner, scanner users và CI metadata reader.
- Giới hạn retries, idempotency, cleanup và khả năng revoke.

### 10.2. Seed bằng SQL hay qua application API?

Seed qua application API phản ánh validation/hook thực nhưng có thể chậm/khó tạo trạng thái đặc biệt. Database fixtures có thể nhanh nhưng bỏ qua business events/derived index. Chọn cách nào cũng phải **readback qua luồng DAST sẽ dùng**; nếu test search, bảo đảm search index; nếu test mutation, bảo đảm service policy và worker state.

## 11. Manifest dữ liệu kiểm thử (mẫu)

```yaml
fixture:
  schema: dast-fixture/v3
  runNamespace: ci-427
  environment: preview-427
  fixtureVersion: authorization-v3
  principals:
    - alias: qa-an
      role: VIEWER
      tenant: Alpha
    - alias: qa-binh
      role: VIEWER
      tenant: Alpha
    - alias: qa-chi
      role: VIEWER
      tenant: Beta
  objects:
    - alias: ownAn
      id: doc-an-427
      owner: qa-an
      tenant: Alpha
      marker: AN_ONLY_427
    - alias: ownBinh
      id: doc-binh-427
      owner: qa-binh
      tenant: Alpha
      marker: BINH_ONLY_427
    - alias: sharedBinhToAn
      id: doc-binh-shared-427
      owner: qa-binh
      tenant: Alpha
      grants:
        - target: qa-an
          permission: READ
      marker: SHARED_READ_427
  expectedSchema: schema-427
  cleanupOwner: ci-run-427
```

**Đây là contract minh họa**, không có token/password. Trong hệ thực phải verify object/grant từ server, không coi manifest tự ghi là nguồn sự thật về quyền.

### 11.1. Đừng chỉ kiểm số lượng

Nếu test expected `doc-binh-427` nhưng seed tạo `doc-binh-428`, An gọi ID cũ nhận `404` và pipeline có thể hiểu sai là BOLA được sửa. **Bình phải đọc được chính ID dùng trong ca âm**; đó là positive control chứng minh object tồn tại.

### 11.2. Eventual consistency

Đối với queue/search/worker, seed `202` có thể chỉ nghĩa request đã được nhận. Kiểm trạng thái cuối có bounded polling và đúng projection/index mà scanner sẽ truy vấn. Nếu quá hạn, `FIXTURE_NOT_READY` không phải `DENY_CORRECT`.

## 12. Xác minh đăng nhập: cookie hay HTTP 200 chưa đủ

Một ứng dụng có thể tạo **anonymous session** và cookie `JSESSIONID` từ GET login, chưa có authenticated user. Cả login thành công và thất bại đều có thể trả `302`; JSON/GraphQL auth errors có thể được trả kèm HTTP `200`.

| Quan sát | Chưa đủ vì | Cần thêm |
|---|---|---|
| POST login `302` | Có thể redirect tới `/login?error` | Kiểm final path và protected resource |
| POST login `200` | Có thể là form error/JSON error | Parse body/identity |
| Có `Set-Cookie: JSESSIONID` | Anonymous session cũng có cookie | Protected operation |
| Có bearer token | Token có thể sai issuer/audience/expiry | Server-side whoami + role |
| ZAP báo “authenticated” | Indicator cấu hình có thể sai | Probe bằng chính ZAP session |
| `/api/me` trả đúng user | Mạnh về identity | Kiểm quyền trên object riêng |
| User A đọc own document có marker | Xác nhận protected behavior | Kiểm không đọc private object B |

### 12.1. Login success conditions

```text
authenticatedAs(userA) khi:
  - token/session còn hiệu lực theo server
  - whoami trả subject/role/tenant của userA
  - userA đọc được own private fixture (positive control)
  - anonymous bị chặn khỏi private fixture
  - userA không đọc được private fixture của userB khi policy cấm
  - request thực đi tới đúng app/build, không redirect sang login
```

**Không dùng false denial** vì expired token để làm chứng minh object authorization đúng. Nếu A→A và B→B đều `401`, đánh `AUTH_NOT_VERIFIED`.

## 13. Form login, session fixation và CSRF

### 13.1. Flow thường gặp

Với form login ở Spring Security:

1. GET login page để lấy form/CSRF token nếu CSRF bật.
2. Tạo **cookie jar riêng cho từng test user**.
3. POST đúng `loginProcessingUrl`/username/password parameter names.
4. Theo redirects có kiểm soát, cập nhật cookie sau login.
5. Xác minh principal bằng whoami và protected canary.
6. Với state-changing requests, gửi CSRF token theo chính session/user nếu policy yêu cầu.

```text
GET /login:
  200 HTML + anonymous session cookie + CSRF token

POST /login:
  302 /app + possibly new session ID (session fixation protection)

GET /api/me with updated cookie:
  200 subjectAlias=qa-an
```

Nếu scanner chỉ giữ cookie trước login, protected requests có thể vẫn anonymous. Một cookie có `HttpOnly` vẫn được HTTP client/browser gửi tự động, nhưng JavaScript không thể đọc; `Secure` yêu cầu HTTPS và `SameSite`/Domain/Path ảnh hưởng flow. Không tắt TLS hoặc CSRF trong staging chỉ để scanner hoạt động nếu điều đó làm lệch behavior production.

### 13.2. Session jars độc lập

```text
qa-an   → Session-A / CookieJar-A / CSRF-A
qa-binh → Session-B / CookieJar-B / CSRF-B
qa-chi  → Session-C / CookieJar-C / CSRF-C
```

Nếu dùng một global cookie jar cho A/B, dễ biến test A→B thành “B đọc dữ liệu của B”. Không dựa vào tên user nằm trong code test; phải **xác minh subject server-side** trước khi dùng session.

### 13.3. Bearer/JWT/OIDC

Với API token:

- Issuer, audience, subject, expiry, scopes, role và tenant membership phải phù hợp.
- Token lấy từ secret manager/test identity provider, TTL ngắn; không hardcode trong YAML/Git.
- Token của provisioner/admin không đại diện cho viewer.
- Nếu token hết hạn giữa ZAP scan, refresh/reauth theo policy và ghi rõ thời điểm coverage bị thiếu.
- Không tự tạo JWT bằng secret test mà staging chấp nhận nếu phương án đó khác auth production và bỏ qua kiểm soát thật.

### 13.4. GraphQL login errors

HTTP `200` vẫn có thể chứa:

```json
{
  "errors": [
    {
      "message": "Authentication failed",
      "extensions": { "code": "UNAUTHENTICATED" }
    }
  ]
}
```

Đọc `data`, `errors`, code/path và identity canary, không kết luận thành công chỉ từ status code.

## 14. Kiểm tra quyền trước DAST: positive và negative controls đi cùng nhau

Chỉ gọi `/api/me` và biết `qa-an` đã đăng nhập chưa đủ để chắc chắn dữ liệu seed đúng. Một preflight hữu ích cần có ma trận **chính xác** giữa test user, object, policy và marker.

| ID | Principal | Fixture | Expected | Mục tiêu |
|---|---|---|---|---|
| `PF-01` | An | `/api/me` | subject An, role VIEWER, tenant Alpha | Identity |
| `PF-02` | Bình | `/api/me` | subject Bình, role VIEWER, tenant Alpha | Cô lập sessions |
| `PF-03` | An | `doc-an-427` | ALLOW + `AN_ONLY_427` | Positive A |
| `PF-04` | Bình | `doc-binh-427` | ALLOW + `BINH_ONLY_427` | Positive B |
| `PF-05` | An | `doc-binh-427` | DENY, không lộ `BINH_ONLY_427` | Same-tenant BOLA |
| `PF-06` | Bình | `doc-an-427` | DENY, không lộ `AN_ONLY_427` | Kiểm chiều ngược |
| `PF-07` | An | `doc-chi-427` | DENY cross-tenant | Tenant isolation |
| `PF-08` | An | `doc-binh-shared-427` | ALLOW READ | Không báo sai share hợp lệ |
| `PF-09` | An | PATCH shared READ | DENY + no side effect | BFLA/BOLA |
| `PF-10` | Anonymous | `doc-an-427` | DENY | Authentication |
| `PF-11` | An | ID không tồn tại | NOT_FOUND | Data existence control |
| `PF-12` | Editor có grant | Editable object | ALLOW UPDATE | Positive mutation |

Không đánh test `PF-05` PASS chỉ vì HTTP `401`: đó có thể do **An bị logout**. Cũng không đánh PASS khi `PF-04` FAIL `404`, bởi document Bình có thể **không tồn tại**.

### 14.1. Bảng kết luận preflight

| A→A | B→B | A→B | Kết luận |
|---|---|---|---|
| PASS | PASS | DENY theo policy | Đủ controls cho kịch bản này |
| `401` | `401` | `401` | `AUTH_NOT_VERIFIED` |
| PASS | `404` | `404` | `SEED_INVALID` hoặc ID nhầm |
| PASS | PASS | Private data B xuất hiện | `FAIL_SECURITY_CANDIDATE` |
| PASS | PASS | `500` | `INCONCLUSIVE_RUNTIME` |
| PASS | PASS | Timeout | `INCONCLUSIVE` |

Một security failure thật trong preflight phải được ghi nhận, không ẩn dưới nhãn “fixture setup”. Nếu A/B identities và fixtures đã được xác minh mà A đọc được dữ liệu private B trái chính sách, đây là **ứng viên finding** cần triage.

## 15. Ví dụ Playwright API preflight hai tài khoản

Mẫu dưới dùng `APIRequestContext` của Playwright Test và token QA qua environment. Đây là API/contract **giả lập**, không dùng production credentials.

```javascript
import { test, expect } from "@playwright/test";

const origin = process.env.DAST_TARGET_ORIGIN;
const anToken = process.env.QA_AN_TOKEN;
const binhToken = process.env.QA_BINH_TOKEN;

async function apiGet(request, token, path) {
  return request.get(new URL(path, origin).toString(), {
    headers: { Authorization: "Bearer " + token },
    maxRedirects: 0
  });
}

test("DAST auth and fixture preconditions", async ({ request }) => {
  expect(origin).toBeTruthy();
  expect(anToken).toBeTruthy();
  expect(binhToken).toBeTruthy();

  const meA = await apiGet(request, anToken, "/api/me");
  const meB = await apiGet(request, binhToken, "/api/me");
  expect(meA.status()).toBe(200);
  expect(meB.status()).toBe(200);

  const identityA = await meA.json();
  const identityB = await meB.json();
  expect(identityA.subjectAlias).toBe("qa-an");
  expect(identityB.subjectAlias).toBe("qa-binh");
  expect(identityA.role).toBe("VIEWER");
  expect(identityB.role).toBe("VIEWER");
  expect(identityA.tenantAlias).toBe("Alpha");
  expect(identityB.tenantAlias).toBe("Alpha");

  const ownA = await apiGet(request, anToken,
    "/api/documents/doc-an-427");
  const ownB = await apiGet(request, binhToken,
    "/api/documents/doc-binh-427");

  expect(ownA.status()).toBe(200);
  expect(ownB.status()).toBe(200);
  expect(await ownA.text()).toContain("AN_ONLY_427");
  expect(await ownB.text()).toContain("BINH_ONLY_427");

  const cross = await apiGet(request, anToken,
    "/api/documents/doc-binh-427");
  expect([403, 404]).toContain(cross.status());
  expect(await cross.text()).not.toContain("BINH_ONLY_427");
});
```

**Giới hạn:** `403/404` là hợp đồng giả định cho denial, trong GraphQL kết quả có thể là `data: null` và `errors` với HTTP `200`. File minh họa chưa kiểm cặp tenant Beta, shares, mutation hay từng operation. `maxRedirects: 0` giúp không nhầm redirect login với API `200`. Với cookie form login, phải dùng cookie jars riêng thay vì token. Không log `response.text()` chứa dữ liệu thật; dùng marker giả và chỉ xuất summary đã redact.

### 15.1. Auth preflight không thay security test

Khi preflight đã đủ identity/fixture, ZAP và các regression tests còn cần thử nhiều route, method, field và input khác. **Đủ điều kiện kiểm thử không đồng nghĩa ứng dụng an toàn**.

## 16. ZAP Context: scanner phải dùng đúng chính session được xác minh

OWASP ZAP có các khái niệm Context, Users, Authentication Method, Session Management, logged-in/logged-out indicators, Replacer/scripts và Automation Framework tùy phiên bản/add-ons.

### 16.1. Context design mẫu

```text
Context: dast-preview-427
Allowed origin: https://preview-427.example.test

Included:
  /app/.*
  /api/.*
  /graphql

Active-scan restrictions:
  no /internal/qa/seed
  no real payment or outgoing notifications
  no destructive DELETE/SHARE/TRANSFER operations
  no unapproved GraphQL mutations

Users:
  qa-an, qa-binh, qa-chi, qa-editor-an

Authentication:
  approved form/JSON/script/browser method

Session:
  per-user cookie or bearer-token context

Verified signals:
  /api/me matches expected principal
  own private document marker is readable
  anonymous protected read is denied
```

**Đây không phải YAML Automation Framework chạy được**; nó là scope contract. Các regex/paths, phương pháp auth, browser/script add-on và session settings phải được thử với bản ZAP đang pin. Với `POST /graphql`, một URL regex không thể tách query đọc và mutation thay đổi vì cùng endpoint; cần kiểm bằng operation/test harness.

### 16.2. Probe chính ZAP Session

Preflight Playwright thành công **không chứng minh ZAP đã có cùng phiên**. Sau khi cấu hình ZAP:

1. Gửi một protected request qua ZAP với **User A**.
2. Xác minh subject của `/api/me` là An và own marker A.
3. Gửi protected request qua User B, xác minh Bình và marker B.
4. Xác minh anonymous/logout indicator hoạt động.
5. Kiểm ZAP History/scope summary: request có thật vào API/field dự kiến.
6. Kiểm body JSON/GraphQL error, không chỉ status.
7. Nếu có refresh token/session, verify sau refresh.
8. Không để **global Authorization header Replacer** dùng token admin cho mọi user.

Nếu không chứng minh ZAP protected request đại diện đúng test principal, đánh `ZAP_SESSION_INVALID`/`AUTH_NOT_VERIFIED`, dù Playwright harness riêng PASS.

### 16.3. Logged-in và logged-out indicators

Một chữ “Logout” trên trang UI có thể bị cache hoặc có trong JS bundle public. Tín hiệu tốt hơn là protected marker hoặc server-side subject alias. Với GraphQL, `HTTP 200` kèm `errors[].extensions.code=UNAUTHENTICATED` là **đăng nhập thất bại**. Với form login, redirect `302` tới `/login?error` không phải success.

### 16.4. Các phương pháp authentication

| Phương pháp | Phù hợp khi | Cần kiểm |
|---|---|---|
| Form-based | Form login Spring Security | GET CSRF, POST parameter names, redirects, cookies |
| JSON-based | REST token/session login | JSON error vs success, token TTL |
| Browser/script-based | SPA/OIDC/multi-step flow | JS callback/redirect, đúng user identity |
| Preauthenticated/test IdP | Controlled staging identity | Không tạo auth backdoor khác production |
| Bearer header | API/OAuth2 services | Issuer/audience/subject/scope, refresh |
| Cookie session | Browser application | Path/Domain/SameSite/Secure/CSRF |
| GraphQL login | Operation có auth semantics | `data`/`errors` và protected follow-up |

### 16.5. Auth trong một scan dài

Nếu token hết hạn giữa ZAP scan, các requests sau có thể chỉ trả `401`. Preflight ban đầu PASS **không đủ**. Cần:

- Kiểm session TTL so với scan duration.
- Dùng reauthentication/renewal hỗ trợ bởi auth flow và ZAP.
- Kiểm protected canary trước những nhóm tests quan trọng hoặc trong scan nếu có khả năng.
- Báo số request/operation đã xác nhận authenticated và phần bị logout.
- Không retry login vô hạn gây lockout.
- Giữ findings hợp lệ đã phát hiện, nhưng đánh coverage tổng thể thiếu nếu session mất.

## 17. Passive DAST, active DAST và API regression có phạm vi khác

| Dạng kiểm thử | Đóng góp | Giới hạn |
|---|---|---|
| ZAP proxy/history | Quan sát HTTP requests/responses | Không tự biết policy owner/tenant |
| Passive/baseline | Headers/cookies/error leakage | Không chủ động chứng minh BOLA |
| Active scan có giới hạn | Input fuzzing trong scope | Có thể side effect, không hiểu policy nghiệp vụ |
| OpenAPI/GraphQL import | Discovery operation/field | Schema không tự cung cấp accounts/grants |
| API integration/security test | So sánh expected/actual theo fixtures | Cần đúng baseline và data |
| Playwright browser test | SPA, DOM sinks, user interactions | Không tự bao phủ mọi backend API path |
| Semgrep/CodeQL | Source/sink/config trong code | Không tự có runtime route/session evidence |

**“ZAP 0 high alerts” không đồng nghĩa đầy đủ DAST coverage.** Một URL `/graphql` có nhiều operation và field paths; một API `GET /api/documents/{id}` có nhiều caller/object relations.

### 17.1. Đừng active scan destructive operations

Các route như DELETE, share permission, payments, transfer funds, external emails, export lớn hoặc webhook tới bên thứ ba không phù hợp cho generic active fuzz. Nếu cần xác minh quyền cập nhật, chạy **test riêng với fixture được cô lập**, snapshot trước/sau, cleanup/rollback và giới hạn workload.

## 18. Thiết kế các stage CI/CD có dependency

```mermaid
flowchart TD
    A["PR / build"] --> B["SAST + build artifact\nSemgrep, CodeQL"]
    B --> C["Deploy staging/preview"]
    C --> D["Wait rollout + readiness\nverify build/schema"]
    D --> E["Seed and verify fixtures"]
    E --> F["Verify A/B user login\npositive/negative canaries"]
    F --> G["ZAP Context + identity probe\nsafe scope"]
    G --> H["DAST within approved budget"]
    H --> I["Result + coverage gate\nfindings/NOT_RUN"]
    I --> J["Cleanup + redacted artifacts"]
    D -.->|"Precondition failure"| K["INCONCLUSIVE_PRECONDITION\nabort scan"]
    E -.->|"Seed failure"| K
    F -.->|"Auth failure"| K
    G -.->|"ZAP session invalid"| K
    K --> J
```

Một pipeline có thể dùng `continue-on-error` để thu diagnostics, nhưng **không được** biến precondition failure thành PASS. Chỉ nên chạy diagnostic/cleanup jobs với `always()`, còn DAST stage phải phụ thuộc tất cả gates trước.

### 18.1. Stage contracts

```text
build_and_sast:
  artifact digest + SAST findings + file/rule scope

deploy:
  environment + ingress + build identity

wait_readiness:
  rollout ready + functional canary + deadline

seed_and_verify:
  fixture version + actual owner/tenant/grant readback

auth_preflight:
  A/B principals + positive controls + policy negatives

zap_auth_probe:
  ZAP user sessions + protected canary success

run_dast:
  actual routes/operations + auth coverage + findings

quality_gate:
  independently evaluate execution, setup, coverage and security

cleanup:
  remove only runNamespace fixtures, revoke test sessions
```

## 19. GitHub Actions workflow skeleton

Ví dụ sau có cấu trúc YAML của GitHub Actions, nhưng scripts `./ci/*.sh` là **scripts giả định** mà dự án cần tự viết và kiểm tra. Host `.example.test` không phải target thật.

```yaml
name: Authorized staging DAST
on:
  workflow_dispatch:

permissions:
  contents: read

jobs:
  dast:
    runs-on: ubuntu-latest
    environment: staging-dast
    timeout-minutes: 30
    env:
      DAST_TARGET_ORIGIN: https://preview-427.example.test
      EXPECTED_BUILD_ID: preview-427

    steps:
      - uses: actions/checkout@v4

      - name: Deploy approved preview artifact
        run: ./ci/deploy-preview.sh

      - name: Wait for readiness and correct build
        run: node ./ci/wait-readiness.mjs

      - name: Seed deterministic QA data
        env:
          QA_PROVISIONER_TOKEN: ${{ secrets.QA_PROVISIONER_TOKEN }}
        run: ./ci/seed-fixtures.sh

      - name: Verify identities and protected objects
        env:
          QA_AN_TOKEN: ${{ secrets.QA_AN_TOKEN }}
          QA_BINH_TOKEN: ${{ secrets.QA_BINH_TOKEN }}
        run: npx playwright test tests/security/dast-preflight.spec.js

      - name: Configure ZAP and verify its auth sessions
        env:
          QA_AN_TOKEN: ${{ secrets.QA_AN_TOKEN }}
          QA_BINH_TOKEN: ${{ secrets.QA_BINH_TOKEN }}
        run: ./ci/configure-zap-and-probe-auth.sh

      - name: Run safe, authorized DAST
        run: ./ci/run-safe-dast.sh

      - name: Evaluate scan coverage and findings
        run: ./ci/evaluate-security-gate.sh

      - name: Cleanup only this CI run's test namespace
        if: always()
        env:
          QA_PROVISIONER_TOKEN: ${{ secrets.QA_PROVISIONER_TOKEN }}
        run: ./ci/cleanup-fixtures.sh

      - name: Publish redacted artifacts
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: dast-redacted-evidence
          path: artifacts/redacted/
```

**Lưu ý thực thi:** Skeleton chưa có implementation của các scripts, không pin Actions theo commit SHA và chưa thể hiện cách tạo URL/build ID theo từng run, approvals cho môi trường, OIDC, concurrency/retention. Workflow thật phải tránh cấp credentials cho PR từ fork/untrusted source, pin tool versions và xác minh allowlisted target. Cleanup trên runner **không được xóa data staging shared theo wildcard**.

## 20. Chống flaky tests: timeout có trách nhiệm

| Bước | Khi nào retry có thể hợp lệ | Khi nào nên dừng |
|---|---|---|
| Startup readiness | `502/503` tạm trong deadline | TLS invalid, sai host/build |
| Schema readiness | Migration đang chạy và có tiến triển | Migration failed/incompatible |
| Fixture readback | Eventual consistency trong bounded window | Owner/tenant/grant sai |
| Seed POST | Có idempotency key/upsert | Request có side effect trùng |
| Login | Refresh/relogin có giới hạn | Wrong password, session policy sai |
| Cross-owner security | Không retry tới khi DENY xuất hiện | Private data lộ hoặc 500 |
| Active mutation | Có transaction/idempotency kiểm soát | Double-submit có tác hại |
| ZAP session | Reauth hợp lệ | Session loss kéo dài |
| DAST findings | **Không** “retry tới 0 alerts” | Kết quả cần triage |

### 20.1. Stage budgets

```text
deploy timeout          : 8 minutes
readiness timeout       : 2 minutes
fixture seed            : 2 minutes
async consistency       : 1 minute
identity preflight      : 1 minute
ZAP session check       : 1 minute
DAST scan budget        : 10 minutes
cleanup                : 2 minutes
overall workflow        : 30 minutes
```

Số liệu chỉ là **ví dụ**. Tổ chức nên chọn theo telemetry/SLO và scope; không chờ vô hạn hoặc lặp login đến account lockout.

## 21. Phân loại lỗi tiền điều kiện và kết luận security gate

| Kết quả | Ý nghĩa | DAST PASS? |
|---|---|---|
| `READY_FOR_DAST` | Preflight đủ; bắt đầu scan được | Chưa, mới chuẩn bị |
| `WRONG_TARGET` | URL ngoài phạm vi/không đúng app | Không |
| `WRONG_BUILD` | Artifact khác với build cần test | Không |
| `READY_TIMEOUT` | Health/functional readiness quá hạn | Không |
| `SCHEMA_NOT_READY` | Migration/schema chưa tương thích | Không |
| `SEED_INVALID` | Fixture sai owner/tenant/grants/markers | Không |
| `FIXTURE_NOT_READY` | Async/index chưa hoàn tất | Không |
| `AUTH_NOT_VERIFIED` | Không chứng minh principal/session | Không |
| `ZAP_SESSION_INVALID` | ZAP dùng sai/mất phiên | Không |
| `SCOPE_MISMATCH` | Route, operation hoặc host chưa đúng | Không |
| `INCONCLUSIVE_COVERAGE` | Test/operation bắt buộc chưa chạy | Không |
| `SCAN_FAILED` | Tool crash/report parse failure | Không |
| `FAIL_SECURITY` | Security invariant vi phạm | Không |
| `PASS_WITH_APPROVED_EXCEPTIONS` | Có rủi ro còn tồn tại và approval hợp lệ | Chỉ release theo policy |
| `PASS` | Preflight, scan coverage và security gate đều đạt | PASS trong phạm vi kiểm |

**Không gộp `PRECONDITION_FAILED` với `FAIL_SECURITY`.** Lỗi test infrastructure không tự là vulnerability, và vulnerability phát hiện trong preflight không nên bị che thành infrastructure issue.

### 21.1. Pseudocode fail-closed

```javascript
function evaluatePreflight(p) {
  if (!p.targetAllowlisted || !p.artifactVerified)
    return "WRONG_TARGET_OR_BUILD";

  if (!p.ready || !p.migrationsComplete)
    return "PRECONDITION_FAILED";

  if (!p.fixturesVerified || !p.correctGrants)
    return "SEED_INVALID";

  if (!p.harnessIdentityVerified || !p.zapIdentityVerified)
    return "AUTH_NOT_VERIFIED";

  if (p.verifiedPrivateDataLeak)
    return "FAIL_SECURITY";

  if (!p.safeScanScope || !p.requiredOperationsDiscoverable)
    return "INCONCLUSIVE_COVERAGE";

  return "READY_FOR_DAST";
}

// READY_FOR_DAST không phải DAST_PASS;
// kết luận cuối cần scan execution, coverage và findings.
```

Các trường `p.*` phải được tính từ CI metadata, seed readback và scanner session probe **đáng tin**, không lấy cờ `approved: true` do PR tác giả tự ghi.

## 22. Đo coverage theo behavior, không chỉ URL count

Một endpoint `POST /graphql` có thể đại diện cho nhiều query/field/mutation và permission paths. Với REST, `GET /api/documents/{id}` cần nhiều kịch bản owner/tenant.

```text
CoverageCase =
  (artifactBuild, routeOrField, HTTPmethodOrGraphQLOperation,
   principalRole, principalTenant, targetOwnerRelation,
   fixtureState, expectedPolicy, testMode)
```

Ví dụ:

```text
(GET /api/documents/{id}, VIEWER An, own, ALLOW)
(GET /api/documents/{id}, VIEWER An, private B same tenant, DENY)
(GET /api/documents/{id}, VIEWER An, private C cross tenant, DENY)
(GET /api/documents/{id}, VIEWER An, shared B READ, ALLOW)
(PATCH /api/documents/{id}, VIEWER An, shared READ, DENY_NO_SIDE_EFFECT)
(GraphQL Query.document.privateNote, VIEWER An, shared READ, DENY_FIELD)
```

**Executed coverage** cần request thực và response assertions; `NOT_RUN` hoặc `AUTH_NOT_VERIFIED` không được tính PASS vì số alert bằng 0.

## 23. Mẫu báo cáo CI/DAST

```yaml
assessment:
  service: document-api
  environment: preview
  buildId: preview-427
  commit: abc1234
  artifactDigest: sha256-illustrative
  authorizedScope: dast-scope-v3

readiness:
  rollout: PASS
  finalOrigin: PASS
  appHealth: PASS
  functionalCanary: PASS
  schemaVersion: schema-427

fixtures:
  runNamespace: ci-427
  fixtureVersion: authorization-v3
  seed: PASS
  ownerTenantGrantReadback: PASS
  asyncConsistency: PASS

authentication:
  playwrightHarness:
    qaAn: VERIFIED
    qaBinh: VERIFIED
    qaChi: VERIFIED
  zapSession:
    userAProtectedCanary: PASS
    userBProtectedCanary: PASS
  crossOwnerControl: PASS

dast:
  tools: [ZAP, Playwright]
  policy: safe-staging-policy-v3
  report: redacted/zap-427.json
  casesRequired: 18
  casesExecuted: 17
  casesPassed: 16
  securityFailures: 0
  casesInconclusive: 1
  missing:
    - GraphQL.Query.project.documents.privateNote

cleanup:
  namespace: ci-427
  result: PASS

gate:
  verdict: INCONCLUSIVE_COVERAGE
  reason: Required field path not exercised
```

**Đây là report giả lập.** Số đếm phải được sinh từ test runner và scan metadata, không nhập tay để đạt dashboard đẹp. Dù setup PASS và có 0 securityFailures, một field path bắt buộc chưa thử khiến kết luận **INCONCLUSIVE_COVERAGE**, không phải PASS.

## 24. Secrets, evidence và log hygiene

| Evidence | Mục đích | Cảnh báo |
|---|---|---|
| Artifact digest/commit | Đúng version | Không dùng thông tin client tự khai |
| Readiness transcript | Endpoint, attempts, timeout | Không log internal secrets |
| Fixture manifest | IDs/owner/tenant/grants aliases | Không chứa password/token |
| Identity results | Role/tenant và protected canaries | Không lưu JWT/cookie |
| ZAP Context metadata | Target/user strategy/rules | Không upload credential values |
| Route coverage | Requests tới đúng operations | Redact query values và PII |
| Security findings | Triage và remediation | Quyền truy cập restricted |
| Cleanup results | Không còn side effects | Không xóa audit |

Tránh:

- Shell `set -x` in token trong `curl -H Authorization`.
- ZAP History/raw report chứa Authorization/cookies.
- Lưu `.env`, cookie jar, HAR hoặc screenshots chứa account thật vào artifacts công khai.
- Query string có API key trong gateway/CDN logs.
- Tin masking của CI che được mọi refreshed tokens.

Dùng short-lived credentials, secret manager, access control, redaction và retention. Nếu credentials lộ, rotate/revoke theo incident process.

## 25. Cleanup sau scan: chỉ đúng run namespace

DAST có thể tạo upload, grants, jobs, rows hoặc async events. Cleanup phải:

1. Chỉ xóa resources mang `runNamespace` đã xác minh.
2. Dùng provisioner được ủy quyền, không dùng viewer token.
3. Snapshot và restore mutation state theo test.
4. Kiểm side effects async/jobs pending để không có dữ liệu xuất hiện sau cleanup.
5. Revoke test tokens/session hoặc TTL ngắn.
6. Bảo toàn redacted evidence cần audit.
7. Ghi rõ cleanup failure/owner và hậu quả.
8. Có TTL/garbage collection nếu runner crash và `always()` không chạy.
9. Không xóa namespace của run khác trên shared staging.
10. Không thay đổi verdict một vulnerability khi cleanup thất bại.

`if: always()` hỗ trợ cleanup khi step trước fail, nhưng **không bảo đảm** cleanup sẽ chạy khi runner bị kill, mất network hoặc workflow cancellation. Thiết kế GC server-side làm lớp bảo vệ bổ sung.

## 26. Tình huống điều tra

**A — Liveness `UP`, DB migration chưa xong.** Không chạy DAST, bổ sung functional/schema gate. Tránh thêm dependency sai vào liveness gây restart loop.

**B — Login trả `302` đến `/login?error`.** Auth preflight phải FAIL; dùng whoami/protected marker qua chính scanner session.

**C — An/Bình cùng role nhưng khác tenant.** Bổ sung cặp cùng tenant để tìm horizontal BOLA; không nhầm cross-tenant deny là đủ.

**D — A→B `404` vì object B thiếu.** B→B positive control phải PASS với **cùng ID**. Nếu không, `SEED_INVALID`.

**E — Cookie jar trộn A/B.** Tách user contexts và kiểm server-side subject, không tin label client.

**F — ZAP token hết hạn ở phút thứ 10.** Ghi partial coverage, reauth/refresh có kiểm soát, không biến các request `401` về sau thành denial đúng object-level.

**G — Backend build mới, SPA bundle cũ.** Xem CDN/service worker/cache và frontend version; DOM-based DAST cần đúng JS bundle.

**H — Seed POST được retry sau timeout và nhân đôi.** Dùng idempotency/upsert và readback, tránh retry mutation thiếu guard.

**I — Active scan gọi DELETE làm mất dữ liệu.** Dùng safe operations list, tách mutation tests và restore/snapshot.

**J — Search index trễ.** Chờ bounded readback trên chính search API, không dùng `202` làm readiness.

**K — PR thay DAST target bằng host bên ngoài.** Host allowlist và permissions pipeline ngăn công cụ gửi requests/credentials ra ngoài scope.

**L — Test harness login A, ZAP dùng admin.** Probe identity bằng **ZAP actual session**; preflight tool khác không chứng minh scan identity.

**M — ZAP crawler chỉ thấy trang app public.** Seed OpenAPI/GraphQL operations, proper auth, browser interactions và coverage report.

**N — Grant READ seed nhầm EDIT.** Đánh `SEED_INVALID` trước khi gọi mutation authorization vulnerability; verify ACL từ server.

## 27. Bài tập

### Bài 1 — Sửa chuỗi CI sai

`deploy → sleep 30 → ZAP → 0 alerts → PASS`. Liệt kê tám preconditions còn thiếu và mô tả workflow fail-closed.

### Bài 2 — So readiness với liveness

Spring Boot liveness UP, API trả 503 do migration. Nên chặn stage nào, kiểm canary gì để không làm pod restart vô ích?

### Bài 3 — Polling

Đặt deadline 90 giây, request timeout 3 giây và backoff tối đa 5 giây; phân loại `503` là retryable và TLS host sai là terminal.

### Bài 4 — Seed idempotent

Hai jobs seed cùng object key, retry tạo duplicate. Thiết kế namespace, unique key, upsert/Idempotency-Key và cleanup.

### Bài 5 — Cặp user cùng role

A và B đều VIEWER nhưng thuộc hai tenants. Đã kiểm same-tenant BOLA chưa? Bổ sung fixtures và các kiểm tra phù hợp.

### Bài 6 — Login `302`

POST login trả redirect, final trang `/login?error` trả 200. Viết ba assertions xác minh login thực.

### Bài 7 — Cookie jars

Hai users dùng một cookie jar toàn cục. Thiết kế tách sessions và whoami checks để tránh sai principal.

### Bài 8 — BOLA với ID không tồn tại

A→B trả 404, nhưng chưa kiểm B→B. Kết luận `PASS` hay `SEED_INVALID/INCONCLUSIVE`? Vì sao?

### Bài 9 — Token hết hạn

Preflight PASS, ZAP scan 30 phút, session hết hạn phút thứ 10. Thiết kế reauth/monitoring và cách báo partial coverage.

### Bài 10 — GraphQL

`POST /graphql` trả 200 nhưng `errors[].extensions.code=UNAUTHENTICATED`. Viết logic xác minh body+identity thay vì status.

### Bài 11 — Async seed

API tạo report trả `202`, search index cập nhật sau 15 giây. Thiết kế consistency polling và deadline.

### Bài 12 — Wrong build

Ingress backend preview-427 nhưng SPA JS từ CDN preview-420. Cần bằng chứng gì trước DOM XSS test?

### Bài 13 — `continue-on-error`

Seed thất bại, pipeline vẫn chạy ZAP 0 alerts. Sửa dependencies và security verdict.

### Bài 14 — Active mutation

ZAP có thể DELETE tài liệu fixture. Thiết kế approved operation scope và kiểm side effects/cleanup.

### Bài 15 — Mẫu báo cáo

Viết báo cáo gồm build, readiness, schema, seed, identity, ZAP Context, executed/required cases, security failures và cleanup. Một case mandatory `NOT_RUN` thì gate là gì?

## 28. Checklist trước DAST

- [ ] Target origin và environment được cấp phép, có allowlist.
- [ ] Không lấy target URL hoặc credentials từ PR untrusted.
- [ ] Artifact digest/commit/build ID và feature flags đúng deployment.
- [ ] Rollout/ingress/TLS/DNS và frontend bundle version đã kiểm.
- [ ] Liveness, startup, readiness và functional canary được phân biệt.
- [ ] Readiness polling có deadline, per-request timeout, backoff và terminal errors.
- [ ] Không dùng `sleep N` hoặc status `200` đơn lẻ làm bằng chứng.
- [ ] Schema migrations và dependencies cho test flows đã sẵn sàng.
- [ ] Seed dùng run namespace riêng, fixture version, idempotent upsert.
- [ ] Provisioner identity khác scanner users và có quyền tối thiểu.
- [ ] Object IDs/markers, owner, tenant, roles/grants được readback.
- [ ] Có hai users cùng role/cùng tenant khác owner và một user khác tenant.
- [ ] Có shared/public fixtures đúng business policy khi liên quan.
- [ ] Queue/worker/index và eventual consistency đã đạt trong deadline.
- [ ] Positive controls A→A, B→B trên đúng object IDs đều PASS.
- [ ] Cross-owner/cross-tenant negative controls có expected policy rõ.
- [ ] Form login/JSON/JWT/OIDC đúng flow, CSRF/redirects/cookies phù hợp.
- [ ] Session/token/cookie jar của A/B/tenant khác không bị trộn.
- [ ] Whoami/protected canary chứng minh subject/role/tenant server-side.
- [ ] Không dùng `302`, `200`, `JSESSIONID` làm login success tự đủ.
- [ ] ZAP Context/users/indicators và session methods đã cấu hình.
- [ ] **ZAP actual session** được xác minh với protected resource.
- [ ] Có kế hoạch token refresh/reauth khi scan dài.
- [ ] REST/GraphQL operation inventory khớp build.
- [ ] Destructive mutations ngoài generic active scan hoặc có sandbox riêng.
- [ ] Rate/concurrency/scan budget và timeout được phê duyệt.
- [ ] Browser SPA routes/events được kích hoạt khi nằm trong scope.
- [ ] Logs/artifacts không có bearer token, cookie, password hoặc PII.
- [ ] Coverage theo route/field, identity, object relation và action.
- [ ] `WRONG_BUILD`/`SEED_INVALID`/`AUTH_NOT_VERIFIED` không thể thành DAST PASS.
- [ ] `SCAN_FAILED`/`INCONCLUSIVE_COVERAGE` được báo riêng security verdict.
- [ ] Cleanup chỉ đụng run namespace và có TTL/GC dự phòng.
- [ ] Report có build, owners, trace đã redact và missing cases.
- [ ] Không suy “ZAP 0 alerts” thành “SAST/DAST đã bao phủ hết”.

**Kết luận:** DAST chỉ tạo bằng chứng đáng tin khi ứng dụng **đúng bản triển khai và thực sự sẵn sàng**, dữ liệu kiểm thử **đúng owner/tenant/permissions**, session test **đúng người** và ZAP **thực sự chạm các route/operations cần quét**. Một pipeline tốt dùng bounded readiness polling, seed idempotent, protected positive/negative controls và fail-closed CI gate. Nếu bất kỳ điều kiện nào không đạt, kết luận đúng là **không đủ cơ sở đánh giá**, không phải “0 lỗ hổng”. Khi kết hợp SAST từ Semgrep/CodeQL với DAST từ ZAP/API/browser tests và coverage được kiểm chứng, DevSecOps mới theo dõi được chất lượng bảo mật qua các lần release.

## Tài liệu tham khảo

- [OWASP ZAP Documentation](https://www.zaproxy.org/docs/) — Context, users, authentication, session management, automation và report.
- [OWASP ZAP Authentication](https://www.zaproxy.org/docs/getting-further/authentication/) — chọn và xác minh auth methods.
- [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/) — authentication, authorization và test preparation.
- [OWASP API Security Top 10 2023](https://owasp.org/API-Security/editions/2023/en/0x11-t10/) — BOLA/BFLA/BOPLA.
- [OWASP ASVS](https://owasp.org/www-project-application-security-verification-standard/) — security verification requirements.
- [Spring Boot Actuator](https://docs.spring.io/spring-boot/reference/actuator/) — health/availability probes.
- [Kubernetes — Liveness, Readiness and Startup Probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/) — semantics của probes.
- [Playwright API Testing](https://playwright.dev/docs/api-testing) — APIRequestContext và assertions.
- [GitHub Actions Workflow Syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax) — job controls, permissions, secrets và conditions.
- [Semgrep Documentation](https://semgrep.dev/docs/) và [CodeQL Documentation](https://codeql.github.com/docs/) — SAST source coverage và static finding interpretation.
- [NIST Secure Software Development Framework (SSDF)](https://csrc.nist.gov/projects/ssdf) — testing evidence và verification trong SDLC.



