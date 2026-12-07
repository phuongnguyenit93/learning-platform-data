# Chẩn đoán kết quả thiếu ổn định do phiên, thời gian và dữ liệu thay đổi

## 1. Vì sao cùng một phép kiểm tra bảo mật lại cho kết quả khác nhau?

Trong một pipeline DevSecOps, một lần chạy DAST có thể báo **BOLA/IDOR**, lần chạy tiếp theo lại báo không có vấn đề. Một yêu cầu API lúc đầu trả `200 OK`, sau đó trả `401 Unauthorized` dù không sửa mã. Một test kiểm tra tài nguyên không thuộc chủ sở hữu có thể trả `403` hôm nay, `404` ngày mai, hoặc `200` khi dữ liệu thử bị người khác sửa. Những hiện tượng ấy không chứng minh scanner tự nhiên “đúng lúc này, sai lúc kia”.

Đầu ra kiểm thử chịu ảnh hưởng của **mã và bản triển khai**, nhưng còn phụ thuộc vào **trạng thái phiên đăng nhập, thời điểm gửi request, dữ liệu nền, thứ tự chạy, môi trường và phạm vi thực tế**. Nếu không giữ và ghi nhận các biến này, người kiểm thử dễ mắc hai lỗi trái ngược:

- **Bỏ sót lỗi thật:** scanner không còn tới endpoint sau đăng nhập, vì token hết hạn; dashboard vẫn có “0 High alerts”.
- **Tạo cảnh báo sai hoặc kết luận sai:** test kỳ vọng Student A đọc được bài A nhưng fixture A đã bị xóa; `404` bị diễn giải thành lỗi authorization.

Bài này thuộc chương **Tối ưu vận hành** của module `DEVSECOPS_SAST_DAST`. Theo mục tiêu module, người học phân biệt **SAST** và **DAST**, đọc/xác minh lỗ hổng và tích hợp **Semgrep, CodeQL, OWASP ZAP** với CI/CD. Trọng tâm là **chẩn đoán tính không ổn định của bằng chứng kiểm thử**, không phải làm scanner ít báo bằng cách che cảnh báo.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt lỗi thật, false positive, false negative, lỗi fixture, session hết hạn, timeout và vùng chưa được kiểm.
2. Nhận diện tác động của cookie, JWT, CSRF, refresh token, SSO, session fixation và trạng thái đăng xuất lên DAST.
3. Phân tích đồng hồ hệ thống, thời gian hết hạn, rate limiting, cache, lịch trình và xử lý bất đồng bộ gây kết quả thay đổi.
4. Quản lý dữ liệu test có owner, tenant, trạng thái nghiệp vụ, version và thời hạn tồn tại.
5. Xây dựng **preconditions, positive/negative controls, postconditions** để tránh kiểm thử “xanh giả”.
6. Thu thập log và metadata tối thiểu đủ phân biệt nguyên nhân mà không làm lộ cookie, token hay dữ liệu thật.
7. Khoanh vùng bằng cách **chỉ đổi một biến tại một thời điểm** và tái chạy trên snapshot/fixture kiểm soát.
8. Thiết kế test Java/Spring có `Clock` được inject và kiểm thử tích hợp với dữ liệu giả để tái lập.
9. Biết khi nào cần ZAP/API test động, khi nào cần Semgrep/CodeQL, và khi nào chỉ có thể kết luận **INCONCLUSIVE**.
10. Đưa trạng thái execution, authenticated coverage, data integrity và kết quả triage vào quality gate CI/CD.

## 2. Mô hình nhân quả của một lần quét

### 2.1. Kết quả không chỉ là hàm của source code

Một mô hình khái niệm:

\[
\mathrm{Result} = f(\mathrm{Build},\mathrm{Tool},\mathrm{Rules},\mathrm{Scope},\mathrm{Identity},\mathrm{Session},\mathrm{Clock},\mathrm{Data},\mathrm{Runtime})
\]

Ở đây:

| Biến | Ví dụ | Ảnh hưởng thường gặp |
| --- | --- | --- |
| **Build** | Commit SHA, JAR/container digest | API, fix, feature flag hoặc routing khác |
| **Tool** | ZAP version/add-ons, runner | Cách crawl, timeout, parser và alerts |
| **Rules** | Scan policy, query pack, suppressions | Quy tắc nào được chạy và mức severity |
| **Scope** | Host/path/method/role | Endpoint nào thực sự được chạm |
| **Identity** | Student A/B, Teacher, tenant | Quyền truy cập và tài nguyên trả về |
| **Session** | Cookie, JWT, CSRF, refresh state | 200 biến thành 401/302 khi hết phiên |
| **Clock** | Giờ gửi request, skew, TTL, timezone | Expiration, rate-limit, dữ liệu có hiệu lực |
| **Data** | Fixture, owner, trạng thái, record revision | 200/403/404, nội dung và hậu điều kiện |
| **Runtime** | DB replica, queue, CDN, proxy, concurrency | Eventual consistency, retries, caching |

Nếu một lần chạy khác kết quả, trước hết xác định **biến nào thay đổi**. Không chỉ so số findings.

### 2.2. Sơ đồ đường đi

```mermaid
flowchart TD
    A["Exact source/build digest"] --> B["App runtime & routing"]
    C["Scanner version, rules, scope"] --> D["HTTP request sequence"]
    E["Actor & session state"] --> D
    F["Clock, rate & concurrency"] --> D
    G["Fixture data & transaction state"] --> B
    D --> B
    B --> H["HTTP responses + side effects"]
    H --> I["Scanner alerts / API assertions"]
    I --> J{"Controls & evidence complete?"}
    J -->|"No"| K["INCONCLUSIVE / diagnose"]
    J -->|"Yes"| L["Triage actual policy violation"]
```

Một lỗi bất ổn có thể xảy ra **trước khi scanner chạy** (seed dữ liệu sai), **trong lúc chạy** (session hết hạn, network timeout), hoặc **sau khi chạy** (dashboard gắn report với sai build).

### 2.3. Phân biệt ba khái niệm

| Khái niệm | Ý nghĩa |
| --- | --- |
| **Reproducibility** | Có thể tái hiện cùng hiện tượng khi kiểm soát input, trạng thái và điều kiện |
| **Determinism** | Cùng trạng thái và thao tác xác định thì kết quả quan sát đủ ổn định trong phạm vi mô hình |
| **Coverage** | Những route/method/role/state nào thực sự đã được thực hiện và kiểm chứng |

Một test “ổn định” vì **không bao giờ đăng nhập được** không có giá trị. Ngược lại, một test đôi khi thất bại có thể đang phát hiện race condition bảo mật thật; đừng vội gắn là flaky và bỏ qua.

### 2.4. Không lấy một lần chạy thành công làm ground truth

Thử ba lần thấy `200, 200, 403` chưa đủ kết luận “false positive 33%”. Cần biết user nào, token nào, object nào, thời điểm nào, instance nào và log backend ra sao. Nếu tài nguyên thay owner giữa lần 2 và 3, **bằng chứng không còn tương đương**, không phải cùng input sinh đầu ra ngẫu nhiên.

## 3. Phân loại triệu chứng trước khi điều tra

### 3.1. Triệu chứng và các giả thuyết cạnh tranh

| Triệu chứng | Nhóm giả thuyết cần kiểm | Bằng chứng kiểm tra |
| --- | --- | --- |
| `200 → 401` | Hết hạn token, cookie mất, server session revoked, clock skew | Auth control `/api/me`, event log, TTL |
| `200 → 302 login` | Session hết hạn, redirect rule thay đổi, browser không gửi cookie | Redirect Location, Set-Cookie, session history |
| `403 → 200` | Role/owner thay đổi, permission cache stale, authorization bug | Subject, object owner revision, policy version |
| `404 → 200` | Data mới được seed, replica lag, soft-delete/restore, route version | Record existence/version, DB/replica logs |
| `200 → 404` | Fixture bị cleanup, TTL, job khác xóa, ID collision | Data inventory, cleanup logs, owner |
| `429 lúc có lúc không` | Rate limit, WAF, shared identity/IP, retry | Request volume, Retry-After, counters |
| `500/502/503` biến thiên | App/DB/queue load, restart, upstream health | Correlation ID, resource metrics |
| ZAP báo 0 alerts sau lần trước báo nhiều | Không auth, thiếu scope, config đổi, tool error | Scan completion, reached routes, rules/version |
| Finding line của CodeQL biến mất | Source/query pack/extractor/build đổi hoặc fix thật | Commit, database ID, query pack version |
| Test async fail theo thời gian | Queue lag, eventual consistency, race/order | Job state, event timestamps, bounded polling |

**Một HTTP status không đủ xác định nguyên nhân.** `404` có thể là chính sách che giấu sự tồn tại, object thực sự không có, route sai hoặc backend chưa đồng bộ. Cần positive controls.

### 3.2. Kết quả kiểm tra không phải kết quả tool execution

| Dimension | Giá trị ví dụ |
| --- | --- |
| Execution | `completed`, `partial`, `canceled`, `tool_error` |
| Authentication | `verified`, `expired`, `unknown` |
| Data fixture | `valid`, `missing`, `mutated`, `unknown` |
| Coverage | `complete_in_scope`, `partial`, `not_reached` |
| Finding | `confirmed`, `suspected`, `false_positive`, `not_applicable` |
| Gate | `PASS`, `FAIL`, `INCONCLUSIVE` |

Một scan **execution completed** có thể có `authentication=expired` và `coverage=partial`. Nó **không được PASS** chỉ vì lệnh kết thúc với mã 0 hoặc file report tồn tại.

### 3.3. Lưu một event history thay vì chụp ảnh “xanh/đỏ”

```text
Run R1:
  build B1, user A, fixture F1 revision 3
  token valid, /api/me 200
  /api/submissions/102 -> 403

Run R2:
  build B1, user A, fixture F1 revision 3
  token expired, /api/me -> 302 login
  /api/submissions/102 -> 302 login

Run R3:
  build B1, user A, fixture F2 revision 4
  token valid, /api/me 200
  /api/submissions/102 -> 404 (record removed)
```

Ba lần chạy trên **các trạng thái khác nhau**. Không thể so R1, R2 và R3 như ba lần lặp cùng một test case.

## 4. Quản lý vòng đời phiên đăng nhập

### 4.1. Một phiên web có nhiều lớp

Tùy hệ thống, authentication có thể bao gồm:

- Cookie session do server lưu trạng thái.
- Access token/JWT với claims và thời hạn.
- Refresh token và quy trình rotation/revocation.
- CSRF token gắn với cookie hoặc form.
- OAuth/OIDC browser redirect, ID token, nonce và state.
- Session lưu Redis hoặc database, có thể expire/evict độc lập.
- Permission cache và vai trò trong IdP/service.
- Device/browser cookie policies: `SameSite`, `Secure`, domain/path.

**Token còn được gửi không có nghĩa server còn chấp nhận.** JWT có thể còn hạn nhưng account đã bị khóa; server session có thể bị revoke; refresh token có thể đã rotation. Ngược lại, nhận HTTP `200` trên trang login không chứng minh đã authenticated.

### 4.2. Chu kỳ gây bất ổn

```mermaid
flowchart LR
    A["Login test account"] --> B["Valid session"]
    B --> C["Requests / crawler"]
    C --> D{"Session still valid?"}
    D -->|"Yes"| C
    D -->|"Expired / revoked"| E["401 / 302 / login HTML"]
    E --> F["Scanner sees less API coverage"]
    F --> G["Potential false-green result"]
    B --> H["Logout / lockout / refresh rotation"]
    H --> E
```

Một crawler có thể vô tình truy cập link logout. Một job khác sử dụng **cùng tài khoản** có thể đăng xuất hoặc làm refresh token bị rotate. Khi đó chạy tuần tự và chạy song song cho kết quả khác nhau.

### 4.3. Phép thử “canary” xác minh danh tính

Trước và trong một DAST run có xác thực, gửi một yêu cầu **được phép**:

```http
GET /api/me HTTP/1.1
Host: learning-staging.example.test
Cookie: session=<redacted-test-session>
```

Expected response *trong môi trường giả*:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"subject":"studentA-test","tenant":"school-A","role":"STUDENT"}
```

Không chỉ assert `status == 200`. Kiểm **subject, tenant và role**; response từ login page cũng có thể là 200. Nếu response là `302`, `401` hoặc subject khác A, không đánh giá các negative authorization tests dựa trên phiên đó.

### 4.4. Tiền điều kiện phiên tối thiểu

Một request BOLA cần chứng minh:

1. Đúng **môi trường và build** staging.
2. Test user A đã login và `/api/me` nhận diện A.
3. Token/cookie còn hợp lệ tại thời điểm gửi request.
4. Object B **thực sự thuộc B**, tồn tại trong DB test.
5. A đọc object A được phép (positive control).
6. B đọc object B được phép (positive control).
7. A đọc B bị từ chối theo business policy (negative control).

Nếu các bước 2–6 thiếu, một `403`/`404` có thể là tình trạng sai test hơn là bằng chứng authorization đúng.

## 5. Chẩn đoán flakiness của session: quy trình từng bước

### 5.1. Đừng bắt đầu bằng việc nới expiration

Một phản ứng sai khi ZAP chỉ thấy trang login là kéo `access_token_ttl` lên vài ngày hoặc bỏ kiểm tra CSRF. Điều này có thể làm demo tạm “ổn định” nhưng **giảm mức an toàn của sản phẩm**. Thay vào đó, xác định:

- Scanner đã đăng nhập được từ đầu hay chưa?
- Session hết hạn sau bao nhiêu thời gian và vì lý do nào?
- Có job khác dùng chung test account và rotate/revoke token?
- ZAP có gửi cookie/token đúng domain, path và HTTPS không?
- Server có đổi key, restart hoặc chuyển instance session không shared?
- Anti-CSRF token có bị gửi lại sau khi rotate?
- Tài khoản bị lock vì request rate hay auth failure?

**Hướng xử lý đúng:** sửa quy trình cấp và refresh credential trong sandbox, giảm thời gian/chia scan thành kịch bản phù hợp, hoặc tăng reliability của session store. Không vô hiệu hóa cơ chế bảo mật production để phục vụ test.

### 5.2. Ma trận chẩn đoán xác thực

| Ca | Test identity | Bước kiểm | Tình trạng mong đợi | Nếu khác |
| --- | --- | --- | --- | --- |
| AUTH-01 | Student A | Login với credentials test | Session A hợp lệ | Kiểm login flow, CSRF, IdP |
| AUTH-02 | Student A | `GET /api/me` ngay sau login | 200, subject A | Sai session hoặc redirect |
| AUTH-03 | Student A | `GET /api/me` giữa scan | 200, subject A | Có thể expire/revoke/rotate |
| AUTH-04 | Student A | `GET /api/me` cuối scan | 200, subject A | Coverage sau khi mất phiên không hợp lệ |
| AUTH-05 | Student B | `GET /api/me` | 200, subject B | Cookie/identity leakage |
| AUTH-06 | Guest | `GET /api/me` | 401/403 theo contract | Auth enforcement cần review |
| AUTH-07 | Student A | Logout test độc lập | Session A không còn dùng được | Revocation/lifecycle cần review |
| AUTH-08 | Student A | Login sau logout | Cấp session mới | State cleanup hoặc browser cache |
| AUTH-09 | A/B song song | Hai session không can thiệp | Cả hai vẫn đúng subject | Cookie jar/refresh token sharing |
| AUTH-10 | Student A | Scanner mất auth giữa test | Pipeline **INCONCLUSIVE** | Không tự ghi PASS |

Trên mỗi ca, log **run ID, session alias, timestamp, request ID và status**, nhưng không log raw credentials hoặc access/refresh token.

### 5.3. Kiểm theo vòng đời thay vì chỉ một request

Có thể tổ chức kiểm tra:

```text
T0: Provision studentA-test + fixture A/B
T1: Login A -> validate /api/me
T2: Execute approved request set #1
T3: Validate /api/me again
T4: Execute approved request set #2
T5: Validate /api/me again
T6: Compare coverage and completed status
```

Nếu `T3` trả 302 login, toàn bộ findings/absence of findings **sau T3** phải được đánh dấu không đủ coverage. Một số requests trước T3 vẫn có thể là evidence hợp lệ nếu đã đủ controls, nhưng **không được gọi toàn bộ run thành công**.

### 5.4. Session reuse giữa các job

Một vấn đề phổ biến trong CI:

- Job A và B cùng dùng `studentA-test` và một cookie jar trên shared runner.
- Job A refresh token, làm refresh token cũ không còn hiệu lực.
- Job B đang crawl thì mất phiên.
- Retry ngẫu nhiên trông như “scanner flakiness”.

Biện pháp:

1. Dùng tài khoản **riêng cho mỗi run hoặc concurrency lane** nếu hệ thống cho phép.
2. Dùng cookie jar/session store riêng, không chia credentials tùy tiện.
3. Tạo credential test an toàn bằng fixture/provisioning được phê duyệt.
4. Cleanup/logout theo owner của phiên đó; tránh job khác revoke.
5. Nếu tài khoản dùng chung là bắt buộc, serialize các jobs có thể thay session.
6. Quan sát `/api/me` trước và sau mỗi nhóm kịch bản.

### 5.5. CSRF và token trong request lặp

Ví dụ một app cấp CSRF token mới sau request mutation. Nếu Repeater hoặc crawler replay request cũ, server có thể trả `403`. Điều đó có thể là **CSRF protection đang hoạt động**, không phải lỗi authorization trên object. Phải xác nhận token thuộc session hiện tại, được lấy đúng flow và không reuse sai. Không bỏ header CSRF/disable middleware để một phép quét vượt qua; hãy cấu hình auth/CSRF handling trong **test environment được phép**.

### 5.6. SSO/MFA và phiên browser

Với OAuth/OIDC, token có thể phụ thuộc `state`, `nonce`, redirect URI và issuer. Một login browser thành công không tự chuyển thành phiên authenticated cho scanner API nếu HTTP client không giữ cookie/session. MFA hoặc conditional access có thể làm một run yêu cầu xác nhận còn run khác không. Trong CI, dùng **test tenant/IdP stub hoặc cơ chế test-only do owner thiết kế**; tránh lưu refresh token dài hạn trong repository. Khi không thể cấu hình login một cách an toàn, đánh dấu authenticated DAST coverage **chưa có**.

## 6. Thời gian là đầu vào của kiểm thử bảo mật

### 6.1. Phân biệt các loại thời gian

| Khái niệm | Ý nghĩa | Rủi ro kiểm thử |
| --- | --- | --- |
| Wall clock | Thời gian ngày/giờ theo UTC/calendar | Lệch máy, DST, timezone |
| Monotonic clock | Đo khoảng thời gian trôi không phụ thuộc chỉnh giờ wall clock | Dùng sai nguồn có thể đo timeout sai |
| Business time | Hạn nộp bài, lịch công bố điểm, cửa sổ enrollment | Logic cho phép/từ chối thay đổi theo mốc |
| Token validity | `iat`, `nbf`, `exp` hoặc session TTL | 401/403 theo thời điểm |
| Cache TTL | Thời gian dữ liệu/permission cache có hiệu lực | Một số request đọc dữ liệu cũ |
| Rate-limit window | Sliding/fixed window hoặc token bucket | 429 sau nhiều requests |
| Async processing time | Queue delay, retry/backoff, worker schedule | 202 trước khi có kết quả cuối |

Tất cả có thể cùng xuất hiện trong một scenario. Một test với source/build/role không đổi vẫn khác kết quả nếu chạy **trước/sau hạn nộp bài**.

### 6.2. UTC instant, offset và timezone

Đối với sự kiện bảo mật, ưu tiên lưu **timestamp theo UTC** có offset rõ ràng, ví dụ:

```text
2026-12-07T14:00:00Z
2026-12-07T21:00:00+07:00
```

Hai chuỗi trên có thể biểu diễn **cùng một instant**. Một chuỗi `2026-12-07 21:00` không có timezone thì mơ hồ. Với hạn nộp bài theo giờ địa phương, cần biết **zone ID theo chính sách**, chẳng hạn `Asia/Ho_Chi_Minh`, cùng quy tắc DST nếu hệ thống vận hành đa khu vực. Không so `LocalDateTime` từ server A với `Instant` từ server B mà bỏ timezone.

### 6.3. Token `exp` và `nbf`

Với JWT, các claim tiêu chuẩn có thể gồm:

- `iat`: thời điểm token được cấp.
- `nbf`: không có hiệu lực trước thời điểm này.
- `exp`: thời điểm token hết hạn.

Định dạng thời gian JWT NumericDate là số giây kể từ epoch UTC, **không phải milliseconds**. Trộn mili giây và giây tạo thời hạn sai rất lớn. Token phải được **xác minh chữ ký và các điều kiện issuer/audience, thời gian theo chính sách**; không sửa claim của token thật để “cứu” phép thử.

Ví dụ khái niệm:

```text
Token issued at:        2026-12-07T14:00:00Z
Token expires at:       2026-12-07T14:15:00Z
Scanner starts:         2026-12-07T14:10:00Z
Scanner later requests: 2026-12-07T14:20:00Z

Expected:
  Earlier requests may have authenticated coverage.
  Later requests may fail because token is expired.
```

**Không phân loại sự từ chối token hết hạn là lỗi authorization.** Với finding trong kịch bản khác, kiểm lại token hợp lệ rồi retest; không loại bỏ kiểm expiration.

### 6.4. Clock skew giữa các máy

Giả sử gateway đồng bộ UTC, nhưng app instance B nhanh hơn 90 giây. Một token gần `nbf`/`exp` có thể được chấp nhận tại instance A nhưng từ chối tại B. Request qua load balancer tạo ra mẫu `200, 401, 200, 401`.

Quy trình chẩn đoán:

1. Đo và ghi lệch đồng hồ theo hạ tầng giám sát **không làm lộ secrets**.
2. Ghi instance/pod ID từ log server, không tự tin vào response header có thể thiếu.
3. Xem thời hạn token từ **metadata được phép**, không log nguyên token.
4. Kiểm thời điểm phát request và thời điểm validate của gateway/app.
5. Xác minh cơ chế đồng bộ thời gian (NTP hoặc dịch vụ tương đương) đang khỏe.
6. Dùng clock leeway chỉ theo **chính sách bảo mật** khi cần, không tăng vô hạn để che máy lệch.

### 6.5. Hạn nghiệp vụ tạo thay đổi dự kiến

Ví dụ chức năng nộp bài được phép trước `deadline` và bị khóa sau deadline:

```text
Before deadline:
  POST /api/submissions -> allowed for enrolled Student

At/after deadline:
  POST /api/submissions -> denied unless policy grants extension
```

Kết quả khác nhau ở hai instant có thể là **hành vi đúng**. Test phải gắn expected với thời điểm và policy. Dùng `Clock` cố định ở unit/integration tests; DAST end-to-end nên có test fixtures/đồng hồ test server được kiểm soát hoặc các kịch bản được lịch trình đúng, không thay production clock.

### 6.6. Rate limit và lockout làm scanner “thất thường”

Khi một scanner gửi nhiều requests, kết quả có thể chuyển:

```text
Request 1..N-1: 200 or 403 per policy
Request N:      429 Too Many Requests
Following:      429 / 403 / captcha depending system
```

Đó có thể là lớp bảo vệ đang hoạt động. Đừng tự vượt WAF/rate limit hay đổi IP để “làm sạch” scan trên hệ thống không được phép. Trong sandbox, dùng quota test được phê duyệt, giới hạn tốc độ, tuân `Retry-After` khi có, tách runs/accounts và ghi sự kiện. Khi rate limit che endpoint cần kiểm, kết luận coverage **partial/INCONCLUSIVE**, không phải no vulnerability.

## 7. Làm test thời gian có thể tái lập bằng Java/Spring

### 7.1. Inject `Clock` thay vì gọi đồng hồ toàn cục

Thiết kế dễ test:

```java
import java.time.Clock;
import java.time.Instant;
import org.springframework.stereotype.Service;

@Service
public final class SubmissionDeadlinePolicy {
    private final Clock clock;

    public SubmissionDeadlinePolicy(Clock clock) {
        this.clock = clock;
    }

    public boolean maySubmit(Instant deadline, boolean extensionGranted) {
        if (extensionGranted) {
            return true;
        }
        return Instant.now(clock).isBefore(deadline);
    }
}
```

Ở production, một bean có thể cấp đồng hồ UTC:

```java
import java.time.Clock;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class ClockConfiguration {
    @Bean
    Clock clock() {
        return Clock.systemUTC();
    }
}
```

Không bắt buộc tất cả logic thời gian đều dùng một bean; nguyên tắc là **có điểm cấp thời gian có thể kiểm soát trong test**. Đừng dùng `new Date()` rải rác rồi phụ thuộc thời gian chạy thực để kiểm boundary.

### 7.2. Test chính xác trước, đúng và sau deadline

```java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

class SubmissionDeadlinePolicyTest {
    private static final Instant DEADLINE =
        Instant.parse("2026-12-07T14:00:00Z");

    private static SubmissionDeadlinePolicy at(String instant) {
        Clock fixed = Clock.fixed(Instant.parse(instant), ZoneOffset.UTC);
        return new SubmissionDeadlinePolicy(fixed);
    }

    @Test
    void beforeDeadlineIsAllowed() {
        assertTrue(at("2026-12-07T13:59:59Z")
            .maySubmit(DEADLINE, false));
    }

    @Test
    void atDeadlineIsDenied() {
        assertFalse(at("2026-12-07T14:00:00Z")
            .maySubmit(DEADLINE, false));
    }

    @Test
    void afterDeadlineIsDenied() {
        assertFalse(at("2026-12-07T14:00:01Z")
            .maySubmit(DEADLINE, false));
    }

    @Test
    void extensionMayAllowLateSubmission() {
        assertTrue(at("2026-12-07T14:01:00Z")
            .maySubmit(DEADLINE, true));
    }
}
```

Ví dụ này mô tả **một policy giả định**: tại đúng deadline hệ thống không cho nộp, trừ khi có extension. Sản phẩm thật phải xác định `<` hay `<=` trong tài liệu nghiệp vụ. Test cố định clock không chứng minh API authorization khác đã đúng; cần service/controller integration tests cho cả actor và state.

### 7.3. Với timeout, đo bằng monotonic source

Khi ứng dụng cần đo **khoảng thời gian** của một operation, sử dụng thời gian trôi đơn điệu như `System.nanoTime()` (hoặc abstraction tương ứng), không lấy chênh lệch hai wall-clock instants có thể bị điều chỉnh bởi NTP. `Clock.fixed` phù hợp cho **business time test**, không nhất thiết phù hợp để kiểm tiến độ của một timeout thực trong chương trình.

### 7.4. Kiểm clock ở các lớp khác nhau

Một unit test dùng `Clock.fixed` trong Service không tự làm gateway, database, scheduler hoặc IdP dùng cùng clock. Với end-to-end:

- Mock/stub dependency có điều kiện thời gian khi được phép.
- Hoặc tạo fixture có hạn dùng cách xa hiện tại để tránh boundary ngẫu nhiên.
- Kiểm các boundary thật bằng test riêng đã thiết kế.
- Ghi timezone và thời gian của server, gateway và test runner.
- Không chỉnh đồng hồ hệ thống production để phục vụ DAST.

## 8. Dữ liệu thay đổi cũng là một đầu vào quan trọng

### 8.1. Vì sao test security thường phụ thuộc dữ liệu?

Kiểm BOLA cần biết tài nguyên thuộc về ai. Kiểm trạng thái workflow cần biết bài nộp đang ở `DRAFT`, `SUBMITTED` hay `GRADED`. Kiểm cache/response cần có nội dung đã tạo. Nếu fixture bị thay đổi, request giống nhau không còn tương ứng cùng business state.

Ví dụ:

```text
Run R1:
  submission 102 -> owner studentB; state SUBMITTED
  studentA reads 102 -> 403 (expected)

Run R2:
  submission 102 -> deleted by cleanup job
  studentA reads 102 -> 404 (not the same authorization test)

Run R3:
  submission 102 -> reassigned to studentA
  studentA reads 102 -> 200 (may be correct for the new ownership)
```

Không thể gọi R2 hoặc R3 là “scanner bỏ sót/đã tìm ra BOLA” nếu không xác minh fixture revision.

### 8.2. Các loại data drift

| Loại drift | Nguồn phát sinh | Tác động |
| --- | --- | --- |
| **Seed mismatch** | Test setup tạo sai owner/tenant/role | Positive/negative control sai |
| **Cleanup race** | Job khác xóa record trong khi scanner chạy | 404 xen kẽ |
| **TTL/expiration** | Fixture/session/cache tự hết hạn | Missing resource, 401 |
| **Workflow transition** | Test khác submit/grade bài | 409/403 tùy state |
| **Concurrent mutation** | Hai workers update cùng object | Last-write-wins, stale revision |
| **Replication lag** | Ghi primary, đọc replica chưa cập nhật | 404/old state |
| **Cache drift** | Caching theo URL nhưng thiếu tenant key | Dữ liệu cũ hoặc cross-user |
| **Auto-generated IDs** | Chạy test lại tạo ID khác | Hardcoded resource ID sai |
| **External sync** | Background import/ETL cập nhật dữ liệu | Điều kiện test thay đổi |
| **Migration/defaults** | Deploy schema mới hoặc seed khác | Query trả bản ghi khác |

### 8.3. Dùng fixture identity ổn định, không dùng ID số cứng

Không nên viết test:

```text
GET /api/submissions/102
assert status == 403
```

nếu không biết `102` tồn tại và thuộc Student B. Đúng hơn:

```text
fixture = createSubmission(owner = studentB, state = SUBMITTED)
assert loadFixture(fixture.id).owner == studentB

assert studentB.GET(fixture.id) == expected_allow
assert studentA.GET(fixture.id) == expected_deny

cleanup(fixture.id) only after assertions finish
```

ID nên được lấy **từ dữ liệu vừa seed** và gắn với run ID; không chia tài nguyên giữa các CI jobs nếu có nguy cơ tranh chấp.

### 8.4. Quản lý vòng đời dữ liệu test

Mỗi run có thể gắn:

- `run_id` và namespace/prefix của fixture.
- Account/test tenant riêng.
- Dataset revision hoặc seed revision.
- Logical key của resource và owner/role/state.
- Timestamp tạo, expected expiry.
- Cleanup status và hậu điều kiện.
- DB/schema version và migration revision.

Không cần lưu PII; dùng **dữ liệu tổng hợp**. Manifest có thể lưu hash hoặc identifier không nhạy cảm của fixture, nhưng cần đảm bảo identifier đó không làm lộ ID thật hoặc token.

### 8.5. Transaction isolation và data visibility

Một test Spring có `@Transactional` có thể rollback dữ liệu sau khi test kết thúc. Nếu DAST được chạy **ngoài transaction đó**, scanner có thể không nhìn thấy fixture hoặc chỉ thấy khi transaction đã commit. Ngược lại, auto-cleanup ngay sau seed có thể chạy trước request.

Khi tích hợp DAST:

1. Seed ở **một transaction đã commit** và xác minh API đọc được.
2. Chạy kiểm thử với session/tài khoản riêng.
3. Quan sát kết quả cuối và trạng thái sau test.
4. Cleanup sau khi tất cả các assertions hoàn tất.

Không coi một unit test transaction rollback như một API fixture luôn tồn tại trong toàn bộ thời lượng ZAP scan.

## 9. Các nguyên nhân runtime: cache, replica, queue và request ordering

### 9.1. Eventual consistency có thể là thiết kế hệ thống

Giả sử API nhận lệnh tạo export:

```http
POST /api/exports HTTP/1.1
Host: learning-staging.example.test
Content-Type: application/json
Cookie: session=<redacted-test-session>

{"lessonId":42}
```

Server trả:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json

{"jobId":"job-test-17","status":"PENDING"}
```

Request được chấp nhận **không đồng nghĩa export đã hoàn tất**. Một test ngay lập tức đọc trạng thái có thể thấy `PENDING`; lần khác sau vài giây thấy `DONE`. Đó có thể là tiến trình bình thường của queue, không phải DAST scanner không ổn định.

**Lưu ý:** ví dụ POST chỉ dành cho sandbox có permission và cleanup. Bài không yêu cầu hoặc thực thi thao tác gửi export thật.

### 9.2. Tách acceptance khỏi terminal state

| Giai đoạn | Trạng thái quan sát | Assert phù hợp |
| --- | --- | --- |
| Request accepted | `202` và job ID | Job được tạo theo policy |
| Queued | `PENDING`/`QUEUED` | Chưa kết luận success/failure nghiệp vụ |
| Running | `RUNNING` | Chờ theo deadline test |
| Completed | `SUCCEEDED` | Output/ownership/postconditions đúng |
| Failed | `FAILED` | Error contract và cleanup đúng |
| Timed out | Không có terminal state trong budget | **INCONCLUSIVE** nếu chưa đủ bằng chứng |

Đối với authorization, kiểm **ai được xem status/output**, không chỉ ai được phép tạo job. Một worker có thể chạy bất đồng bộ dưới service account có quyền lớn; cần đảm bảo nó không làm mất tenant isolation.

### 9.3. Bounded polling thay vì ngủ cố định

Một cách kiểm:

```text
deadline = monotonic_now() + approved_test_timeout

repeat:
  response = GET job_status with the same verified test identity
  if response.status is terminal:
    assert authorized ownership and business postconditions
    stop
  if monotonic_now() >= deadline:
    record INCONCLUSIVE with last state and request IDs
    stop
  wait an approved short interval with bounded backoff
```

Không ngủ cứng `10 seconds` và giả sử mọi queue hoàn tất. Không poll vô hạn hoặc bỏ qua `429 Retry-After`. Bounded polling có **deadline, số request tối đa, logging/redaction và stop condition**.

### 9.4. Cache của dữ liệu và cache của quyền

Một lỗi dễ bị đánh giá là:

1. Student A được xem khóa học X.
2. Quyền A bị thu hồi.
3. Một instance dùng permission cache cũ, trả `200`.
4. Instance khác đã cập nhật, trả `403`.

Đây có thể là **lỗ hổng thật về revocation/authorization consistency** nếu policy yêu cầu thu hồi hiệu lực ngay hoặc trong thời gian ngắn. Đừng gắn mọi `200/403` xen kẽ thành flaky test chỉ vì hệ thống có cache.

Muốn phân loại, cần biết:

- Chính sách thời hạn thu hồi quyền.
- Cache key có gồm subject, tenant, resource, role/version không.
- Cache invalidation event/TTL.
- App instance và request routing.
- Database source of truth và revision.
- Bằng chứng tài nguyên đã bị revoke trước request.

Nếu policy cho phép eventual consistency trong khoảng xác định, test phải đo và assert đúng khoảng đó; nếu không, đây có thể là finding bảo mật.

### 9.5. CDN/browser cache và sai lệch danh tính

Khi response chứa dữ liệu riêng tư, cache key thiếu cookie/authorization/tenant hoặc cấu hình `Cache-Control` sai có thể khiến Student A nhận dữ liệu của B. Một lỗi như vậy xuất hiện không đều theo hit/miss và TTL cache. Không “ổn định” test bằng cách tắt cache rồi đóng issue nếu cache còn bật trong production. Cần xác minh:

- Response headers cuối qua gateway/CDN.
- Cache keys và `Vary` đúng theo loại response.
- Điều kiện một user nhìn dữ liệu user khác.
- Build/deployment và cache state.
- Negative/positive tests qua cache hit/miss.

### 9.6. Race condition và thứ tự thực thi

Hai jobs cùng sửa một record có thể tạo:

```text
Worker A: mark submission as GRADED
Worker B: revoke grading permission
Request C: read grade during transition
```

Outcome phụ thuộc interleaving. Nếu điều kiện bảo mật thật sự cho phép leak trong một thứ tự hiếm gặp, cần **tái hiện race và sửa invariant**, không chỉ serialize các tests để report xanh. Ngược lại, nếu hai test chỉ va vào **cùng fixture ID** không nằm trong thiết kế sản phẩm, tách dữ liệu per-run có thể sửa test infrastructure.

### 9.7. Mô hình phân biệt “flaky infrastructure” và “bug thực”

| Điều kiện | Xu hướng kết luận |
| --- | --- |
| Hai tests độc lập dùng chung fixture, cleanup của A xóa dữ liệu B | Test isolation defect |
| Quyền bị revoke rồi app tiếp tục cho truy cập quá giới hạn policy | Possible security bug |
| Queue xử lý đúng SLA nhưng test assert ngay sau `202` | Test timing defect |
| Response private rò sang user khác khi cache hit | Possible security bug |
| Scanner không auth nên request trả login | DAST coverage gap |
| Backend trả 500 trong giờ cao tải | Runtime reliability defect; đánh giá thêm security impact |

Cần điều tra **bản chất hậu điều kiện**, không dùng nhãn “flaky” thay cho phân tích.

## 10. Playbook tái hiện: khóa biến trước khi chạy lại

### 10.1. Tái hiện có kiểm soát

Một quy trình điều tra nhanh:

1. **Freeze evidence:** giữ run ID, build digest, tool/ruleset version, logs được khử nhạy cảm.
2. **Xác định assertion sai:** status, body, role, object owner hay hậu điều kiện nào không đạt?
3. **Xác minh execution:** scan có completed hay bị timeout/canceled/tool error?
4. **Xác minh scope:** đúng host, method, route, account, tenant và build?
5. **Xác minh session:** `/api/me` trước/trong/sau kiểm tra.
6. **Xác minh thời gian:** token TTL, deadline nghiệp vụ, skew, rate-limit window.
7. **Xác minh data:** fixture tồn tại, owner, state, revision, timestamps và cleanup.
8. **Kiểm runtime:** instance/pod, queue, database/cache, proxy/redirect.
9. **Chỉ thay một biến:** ví dụ dùng token mới, giữ source/data/query cố định.
10. **Lặp dưới cùng điều kiện:** thu ít nhất vài observations đại diện; không xóa failed run.
11. **Phân loại và sửa:** test infra, tool config, runtime bug, confirmed security defect.
12. **Retest regression** và ghi phạm vi còn thiếu.

### 10.2. Giữ cố định một vector test

```yaml
test_vector:
  scenario_id: "BOLA-READ-002"
  source_commit: "record-actual-commit"
  artifact_digest: "record-actual-artifact"
  target_origin: "https://learning-staging.example.test"
  method: "GET"
  path_template: "/api/submissions/{id}"
  actor_alias: "studentA-run42"
  actor_tenant: "school-A"
  resource_alias: "submission-owned-by-B-run42"
  expected_owner: "studentB-run42"
  required_state: "SUBMITTED"
  expected_access: "DENY"
  auth_control: "/api/me returns studentA-run42"
  data_precondition: "B can read resource B"
  tested_at: "record-actual-UTC-instant"
```

Đây là **manifest tự định nghĩa**, không phải file output mặc định của ZAP. Các giá trị `record-actual` phải được điền từ run thật khi sử dụng; không ghi giả `test_passed=true` nếu chưa thực thi.

### 10.3. Quy tắc “one variable at a time”

Ví dụ lỗi `403` đôi khi xảy ra với cùng endpoint. Không thay **cùng lúc** phiên, fixture, ứng dụng và scanner version rồi kết luận đã sửa. Thử theo thứ tự:

| Run | Build | Session | Fixture | Mục tiêu |
| --- | --- | --- | --- | --- |
| R0 | B1 | Session A-old | F1 | Tái hiện triệu chứng |
| R1 | B1 | Session A-new | F1 | Kiểm giả thuyết session |
| R2 | B1 | Session A-new | F1 reset | Kiểm giả thuyết data |
| R3 | B1 | Session A-new | F1 reset | Kiểm run timing/concurrency |
| R4 | B2 | Session A-new | F1 reset | Chỉ sau khi có fix, kiểm source change |

Khi chạy lại, phải dùng danh tính/fixture test an toàn và biết chính xác **session alias** mới. Không “renew” token bằng cách gỡ kiểm chữ ký, tăng TTL vô hạn hoặc dùng credential production.

### 10.4. Negative và positive controls bắt buộc

Giả sử API cho phép Owner B đọc B và cấm A đọc B. Một negative test có giá trị khi đi kèm:

```text
Preconditions:
  resource B exists, owner B
  A authenticated as A
  B authenticated as B

Positive controls:
  B reads B -> expected allow
  A reads A -> expected allow

Negative assertion:
  A reads B -> expected deny

Postconditions:
  no unintended disclosure, mutation or async side effect
```

Nếu B reads B fail, hãy phân loại **fixture/auth/setup failure**, không vội nói A reads B pass.

### 10.5. Lặp lại cùng input nhưng đừng che dữ liệu thay đổi

Chạy cùng test 10 lần trên shared staging khi dữ liệu bị CI khác mutate không phải đo reliability của code. Cần:

- Isolate tenant/database namespace hoặc fixture per-run.
- Reset trạng thái bằng setup idempotent.
- Ghi record version trước và sau mỗi run.
- Kết hợp log app/DB để phát hiện mutations ngoài ý muốn.
- Giới hạn concurrency với test suites có shared global state.

Nếu không thể cô lập dữ liệu, chấp nhận rằng kết quả so sánh có giới hạn và ghi **INCONCLUSIVE** khi precondition không còn.

## 11. Thu thập bằng chứng tối thiểu nhưng đủ truy nguyên

### 11.1. Các trường nên có

| Nhóm | Trường |
| --- | --- |
| Run | `run_id`, scenario ID, CI job ID, attempt |
| Revision | Commit SHA, artifact digest, feature flag/profile |
| Scanner | Name/version, policy/config revision, query/ruleset version |
| Scope | Origin, route, method, user/role/tenant, excluded paths |
| Authentication | Session alias, auth verified at timestamps, expiry class |
| Time | UTC request/response times, monotonic elapsed, skew evidence |
| Fixture | Dataset revision, resource alias, owner, state, row version |
| Runtime | Request ID/trace ID, instance, DB/cache/queue correlation |
| Result | Status, normalized response class, side effect, assertions |
| Completion | Completed/partial/canceled/error; reached/verified counts |
| Decision | Confirmed/suspected/FP/coverage gap, next action, owner |

Không cần giữ toàn bộ raw HTTP traffic để phân biệt hầu hết flakiness. **Thu thập tối thiểu, khử nhạy cảm, có retention/access control**.

### 11.2. Một manifest đủ chi tiết

```yaml
assessment:
  run_id: "DAST-LAB-RUN-042"
  scenario_id: "BOLA-READ-002"
  attempt: 2
source:
  commit: "actual-commit"
  artifact_digest: "actual-image-digest"
target:
  environment: "isolated-staging"
  origin: "https://learning-staging.example.test"
  route: "GET /api/submissions/{id}"
actor:
  alias: "studentA-run42"
  tenant: "school-A"
  auth_verified_before: true
  auth_verified_after: true
  raw_token_recorded: false
time:
  request_utc: "record-actual-time"
  response_utc: "record-actual-time"
  elapsed_ms: "record-actual-duration"
  server_clock_skew_ms: "measured-or-unknown"
data:
  resource_alias: "submission-B-run42"
  expected_owner_alias: "studentB-run42"
  expected_state: "SUBMITTED"
  seed_revision: "fixture-rev-7"
  precondition_confirmed: true
scanner:
  tool: "ZAP"
  version: "record-actual-version"
  config_revision: "approved-revision"
execution:
  state: "completed"
  in_scope: true
  authenticated_route_reached: true
  assertions_executed: true
finding:
  observed_status: "record-actual-status"
  expected: "deny"
  classification: "needs-triage"
```

Không coi các giá trị minh họa như `completed`/`true` là kết quả đã đo. Khi chạy thật, chúng phải được lấy từ logs, assertions và report có provenance; một file YAML do người viết không đủ chứng minh scan đã thực hiện.

### 11.3. Bảo vệ dữ liệu nhạy cảm khi debug

Tránh ghi:

- Header `Authorization` hoặc raw `Cookie`.
- Refresh/access tokens, CSRF secret, JWT đầy đủ.
- Mật khẩu, private key, cloud credentials.
- Full request/response chứa tên, điểm và nội dung bài nộp thật.
- Định danh cá nhân và trace URL chứa session tokens.

Nên dùng alias và identifiers ngẫu nhiên chỉ liên kết được trong hệ thống test, log fingerprints được duyệt, và cơ chế redaction trước khi gửi sang ticket/artifact store. Một token fingerprint cũng có thể là dữ liệu nhạy cảm nếu cho phép liên kết người dùng qua nhiều phiên; cân nhắc policy trước khi ghi.

### 11.4. Cân bằng thời gian của các hệ thống log

Nếu CI runner ghi `14:03:01Z`, gateway ghi `14:02:59Z` và app ghi `14:03:02Z`, các thứ tự timestamp có thể nhìn sai do clock skew. Kết hợp:

- Correlation/trace ID.
- Event sequence number hoặc monotonic duration trong cùng process.
- UTC timestamps có offset.
- Nguồn clock sync và ước lượng skew.

Không xác nhận một request “đến trước khi revoke” chỉ bằng hai timestamps từ hai máy chưa đồng bộ.

## 12. Quy tắc phân loại lỗi ổn định và kết luận bảo mật

### 12.1. Đừng nhầm tool-error, false positive và false negative

| Điều kiện | Phân loại | Hành động |
| --- | --- | --- |
| ZAP không login; 0 alerts | Auth coverage gap | Sửa auth flow, retest |
| Query config parse error | Tool error | Sửa config, không ghi PASS |
| Dữ liệu B không tồn tại | Invalid fixture/precondition | Seed lại, xác minh B đọc B |
| Session A hết hạn giữa test | Incomplete authenticated coverage | Refresh/re-auth an toàn, retest |
| 429 che các bước cuối | Rate-limit/coverage gap | Điều chỉnh scan rate theo policy |
| CodeQL alert có source→sink nhưng code unreachable | Candidate FP/not applicable cần review | Xác minh flow/runtime policy |
| A đọc dữ liệu B thật khi policy cấm | Confirmed security defect nếu preconditions đúng | **FAIL**, sửa và retest |
| Scanner không có alert nhưng API test chứng minh BOLA | Confirmed defect, automation coverage limitation | **FAIL**, tăng test logic |
| Test hết hạn vì business deadline | Expected behavior nếu policy quy định | Đóng gói time fixture, sửa test |
| Quyền đã revoke nhưng instance cũ vẫn cho truy cập trái SLA | Possible authz consistency defect | Điều tra cache/replica, sửa invariant |

**False negative** của một rule chỉ có ý nghĩa khi lớp lỗi nằm trong **phạm vi rule được kỳ vọng phát hiện** và scanner đã thực thi đúng. Nếu ZAP chưa thấy endpoint do logout, không được đo là “rule BOLA bị false negative”.

### 12.2. Ba trạng thái quality gate

| Tình huống | Gate mẫu |
| --- | --- |
| Controls bắt buộc completed, auth/data/time/scope đúng, không có confirmed blocker | **PASS trong scope** |
| Có confirmed blocker bảo mật, dù run khác bị timeout | **FAIL** (kèm gaps) |
| Precondition sai, auth expired, data missing, partial scan, tool error | **INCONCLUSIVE** nếu chưa có blocker |
| Finding chưa triage trong policy yêu cầu quyết định trước release | **INCONCLUSIVE** hoặc chặn tạm theo policy |
| Route bị loại trừ có phê duyệt và có kiểm soát thay thế | Ghi N/A/gap đúng policy, không mặc nhiên PASS route ấy |

Một test flaky đáng ngờ không nên bị disable vô thời hạn để “ổn định pipeline”. Quarantine test cần **owner, lý do, thời hạn, alternative coverage và ticket fix**; nếu là security control bắt buộc, chặn release hoặc áp cơ chế kiểm tương đương được duyệt.

### 12.3. Bảng quyết định theo bằng chứng

```mermaid
flowchart TD
    A["Finding / assertion thay đổi"] --> B{"Run completed & scope đúng?"}
    B -->|"No"| C["Tool/scope diagnostics<br/>INCONCLUSIVE nếu chưa blocker"]
    B -->|"Yes"| D{"Auth identity vẫn hợp lệ?"}
    D -->|"No"| E["Session diagnostics<br/>re-auth + retest"]
    D -->|"Yes"| F{"Fixture & time preconditions đúng?"}
    F -->|"No"| G["Data/clock diagnostics<br/>reset controlled fixture"]
    F -->|"Yes"| H{"Runtime side effect / policy violation?"}
    H -->|"Yes"| I["Potential/confirmed defect<br/>triage and FAIL if verified"]
    H -->|"No"| J["Compare tool version, rules,<br/>instance, cache, timing"]
```

Đây là luồng ra quyết định **chẩn đoán**, không phải thuật toán tự động xác định false positive. Khi bằng chứng về lỗ hổng thật xuất hiện ở bất kỳ bước nào, giữ finding và ưu tiên xử lý thay vì tiếp tục làm test “xanh”.

## 13. Vận hành DAST với OWASP ZAP khi trạng thái liên tục thay đổi

### 13.1. Context đúng mới chỉ là điều kiện cần

Trong ZAP, **Context** và **Scope** giúp chọn URL/ứng dụng cần kiểm. Tuy nhiên:

- Include path đúng chưa chứng minh endpoint có thể truy cập dưới quyền Student A.
- ZAP Spider tìm được URL chưa chứng minh đã chạy phương thức và assertion bắt buộc.
- Exclude path có thể giảm rủi ro tác động nhưng cũng tạo vùng **không được kiểm**.
- Authentication method/user trong context cần được xác minh bằng request control.
- Active scan có thể tạo nhiều requests khiến token hết hạn, WAF/rate limit kích hoạt hoặc dữ liệu bị thay đổi.

Để chẩn đoán kết quả không ổn định, trước hết xác nhận **effective context/scan config** trong đúng ZAP version, không chỉ đọc file cấu hình trên Git.

### 13.2. Thứ tự kiểm chứng một ZAP run

```text
0. Owner approves sandbox, scope, user, rate and exclusions
1. Record source commit + deployment artifact digest
2. Provision isolated test users and fixture dataset
3. Validate canary auth requests for each required user
4. Start ZAP with reviewed Context and bounded scan plan
5. Confirm discovered paths, redirects and excluded routes
6. Monitor auth canary and request-rate boundaries during scan
7. Confirm scanner and passive scan jobs actually completed
8. Recheck auth canary and fixture integrity
9. Evaluate findings, positive/negative controls and gaps
10. Cleanup after evidence is recorded and tests finish
```

Nếu bước 3 fail, **không chạy active scan để hy vọng nó tự tạo session**. Nếu bước 6 cho thấy session mất từ giữa run, giữ phần bằng chứng hợp lệ trước đó nhưng kết luận run **partial authenticated coverage**.

### 13.3. Phân biệt ba báo cáo ZAP

| Loại thông tin | Ví dụ | Câu hỏi |
| --- | --- | --- |
| **Execution** | Jobs completed, errors, timeout, cancel, active scan progress | Công cụ đã hoàn tất chưa? |
| **Coverage** | Host/route/method/user/flow reached | Đã tới đúng vị trí chưa? |
| **Findings** | Alert ID, risk, confidence, request/response | Có dấu hiệu vấn đề nào cần triage? |

Ba loại này phải có **trường riêng**. Một pipeline mà ZAP không báo alert nhưng chỉ thấy `302 login` không được đánh PASS authentication/authorization.

### 13.4. Cấu hình Automation Framework và tính tái lập

Khi sử dụng ZAP Automation Framework theo version/add-on tổ chức hỗ trợ:

- Ghi plan revision, ZAP version, add-ons và job types.
- Ghi Context URLs, include/exclude paths và users.
- Đặt time budget, concurrency/request delay cho jobs phù hợp.
- Định nghĩa auth verification phù hợp ứng dụng.
- Theo dõi job-specific settings vì có thể **ghi đè** exclusions/session options.
- Lưu report của từng attempt; không ghi đè kết quả failed run bằng retry mới.
- Kiểm URL scope thật sau import OpenAPI/crawler discovery.

Ví dụ **mô tả chính sách**, không phải một plan có thể chạy nguyên xi:

```yaml
zaf_operational_policy_example:
  environment: "isolated-staging"
  allowed_origin: "https://learning-staging.example.test"
  required_identity_controls:
    - "studentA via /api/me"
    - "studentB via /api/me"
  require_session_verified:
    before: true
    between_groups: true
    after: true
  forbid_active_tests_on:
    - "/api/payments/**"
    - "/api/notifications/send"
    - "/api/submissions/bulk-delete"
  max_scan_duration: "owner-approved"
  on_auth_loss: "mark_inconclusive_and_stop_affected_tests"
  on_rate_limit: "stop_or_backoff_within_approved_budget"
```

Không nhầm ví dụ này với key chính thức của ZAP; trong sản phẩm thật phải triển khai chính sách qua **các field Automation Framework và kiểm soát runner** có thật, rồi kiểm effective behavior.

### 13.5. Phát hiện session bị mất qua response

Một kịch bản thiếu tin cậy:

```text
10:00  GET /api/me -> 200 studentA
10:02  GET /api/submissions/101 -> 200
10:14  GET /api/me -> 302 /auth/login
10:15  GET /api/submissions/102 -> 302 /auth/login
10:18  ZAP finishes with 0 High alerts
```

**Bước 10:15 không kiểm tra BOLA.** Thay vì xóa finding trước đó, cần re-auth/reseed nếu được phép và chạy lại test A/B. Nếu scan dài hơn token TTL, chia nhóm hoặc bổ sung auth refresh theo cấu hình phù hợp, không xóa TTL phía server.

### 13.6. Cơ chế retry không được che lỗi an ninh

Retry có ích đối với lỗi mạng tạm thời được phân loại, nhưng có nguy cơ:

- Retry **POST/DELETE** gây duplicate side effects.
- Retry sau 401 có thể đổi actor/session mà không ghi.
- Retry tự động đến khi nhận 200 che tình trạng rate limit, race hoặc bug.
- Chỉ lưu attempt cuối làm mất bằng chứng của attempt đầu.

Quy tắc: retry **chỉ khi idempotent/đã phê duyệt**, có attempt ID, tổng time/request budget, kiểm identity và preconditions giữa các attempts. Với chính sách permission, một `200` bất thường sau revoke có thể là finding dù 9 lần còn lại `403`.

## 14. SAST có bị ảnh hưởng bởi session, thời gian và dữ liệu không?

### 14.1. Đừng gộp SAST và DAST thành một kiểu “flaky”

**Semgrep** và **CodeQL** là các công cụ phân tích tĩnh; chúng thường không cần đăng nhập vào API đang chạy, nên **session cookie hết hạn hay fixture database runtime** không nên ảnh hưởng trực tiếp tới kết quả nếu chúng phân tích **cùng source snapshot**, cùng ruleset/query, cùng engine/build context.

Vì thế, nếu Semgrep/CodeQL thay đổi số findings trong khi code tưởng như không đổi, cần kiểm:

| Điều kiện | Semgrep | CodeQL |
| --- | --- | --- |
| Commit/source tree | Đúng checkout và file được scan? | Database tạo từ đúng commit? |
| Tool version | CLI/engine version thay đổi? | CLI/extractor/schema thay đổi? |
| Rules | Registry pack/local rules revision đổi? | Query pack/suite/version đổi? |
| Source selection | Include/exclude, generated files, changed-file mode | Source root, language/module/build mode |
| Runtime context | Không dùng session API theo mặc định | Database extraction có thể chạy build scripts |
| Build inputs | Chủ yếu ảnh hưởng generated/scanned source | JDK, Maven/Gradle, profiles và source sets |
| Tool errors | Parse/timeout/partial scan | DB create/analyze errors và incompatible pack |

**Quy tắc:** điều tra SAST dựa trên **source/tool/rules/provenance**; điều tra DAST bổ sung **session/time/data/runtime**. Không chữa sai triệu chứng bằng cách tăng session TTL khi vấn đề thực là CodeQL database stale.

### 14.2. Semgrep: ruleset drift và changed-file mode

Nếu hôm qua Semgrep báo 15 findings, hôm nay báo 8:

1. So commit SHA, working tree và file scope.
2. So Semgrep CLI/engine version.
3. So rule IDs và ruleset version/Registry revision.
4. So local config và exclusions.
5. So chế độ quét all files hay changed files.
6. Kiểm parse/tool errors và số file được quét.
7. So baseline/suppressions nếu có.

Đừng gọi finding biến mất là “đã fix” khi file bị exclude hoặc rule bị tắt. Dùng positive/negative fixtures để xác minh detector có hoạt động, nhất là khi bật rule mới.

### 14.3. CodeQL: database gắn với đúng snapshot

Một database CodeQL là facts đã trích xuất từ **một source snapshot và build/extractor context**. Checkout sang commit B không tự thay database của commit A. Nếu query chạy trên DB-A sau khi code chuyển sang B, findings vẫn liên quan A.

Để so sánh ổn định:

- Ghi CodeQL DB ID, commit SHA, source root, language và build mode.
- Ghi CodeQL CLI/extractor, query pack và suite version.
- Không dùng DB-A làm evidence release B.
- Xem source generated, submodules và build profiles.
- Nếu query pack đổi, so result riêng với các variable kiểm soát.

### 14.4. SAST không xác minh hành vi authorization trong runtime

Semgrep có thể flag một `findById` pattern hoặc CodeQL theo dataflow, nhưng policy BOLA có thể phụ thuộc owner, tenant, course enrollment và role trong DB. Vắng finding không chứng minh User A bị deny với object B. Vì vậy cần **API/integration test có fixture**, đặc biệt khi thời gian và dữ liệu thay đổi.

Ngược lại, nếu DAST không auth được, không dùng `0 alerts` để bác bỏ SAST finding đã có source/sink evidence. Mỗi công cụ cung cấp một góc quan sát khác nhau.

### 14.5. Cách nhìn cross-tool đúng

```text
Source/build snapshot
    -> Semgrep ruleset/version
    -> CodeQL database + query pack
    -> Candidate findings and code locations

Deployed artifact + auth/session + clock + fixtures
    -> ZAP / API tests
    -> HTTP behavior and business postconditions

Triage:
    combine evidence without treating one missing result
    as proof that another result is false.
```

## 15. Thiết kế dữ liệu test và reset có thể kiểm chứng

### 15.1. Nguyên tắc fixture tách biệt

Một bộ fixture ổn định cần:

1. **Idempotent setup:** seed lặp không tạo dữ liệu trùng bất ngờ.
2. **Unique namespace:** mỗi CI run dùng tenant/resource prefix khác nhau.
3. **Explicit owner/state:** không suy ra từ ID hoặc ordering.
4. **Committed setup:** dữ liệu phải nhìn thấy từ API runtime ngoài test transaction.
5. **Version assertions:** dữ liệu không bị job khác thay đổi trước khi test.
6. **Positive controls:** chủ thể được phép đọc được object của mình.
7. **Cleanup after:** dọn đúng dữ liệu thuộc run, không xóa tài nguyên của run khác.
8. **Safe failure:** nếu setup không đạt, test không chạy âm và không báo PASS.

### 15.2. Ví dụ mô hình fixture

```yaml
fixture_plan:
  run_namespace: "ci-run-042"
  dataset_revision: "fixture-contract-v3"
  principals:
    - alias: "studentA-042"
      tenant: "school-A-042"
      role: "STUDENT"
    - alias: "studentB-042"
      tenant: "school-A-042"
      role: "STUDENT"
    - alias: "teacherA-042"
      tenant: "school-A-042"
      role: "TEACHER"
  resources:
    - logical_name: "submission-A"
      owner: "studentA-042"
      state: "SUBMITTED"
    - logical_name: "submission-B"
      owner: "studentB-042"
      state: "SUBMITTED"
  required_controls:
    - "A can read A"
    - "B can read B"
    - "A cannot read B"
    - "B cannot read A"
  cleanup:
    only_namespace: "ci-run-042"
    after_all_assertions: true
```

Đây là **đặc tả giả định** cho setup/test harness, không phải cấu hình tự chạy trong Spring/ZAP. Trong triển khai thật, id của user/resource có thể được cấp khi seed và ghi vào manifest alias, không hardcode ID toàn cục.

### 15.3. Kiểm dữ liệu trước và sau

Trước test:

```text
assert exists(submissionB)
assert owner(submissionB) == studentB
assert state(submissionB) == SUBMITTED
assert studentB.GET(submissionB) is allowed
assert studentA.GET(submissionA) is allowed
```

Sau negative test:

```text
assert studentA.GET(submissionB) is denied
assert no B data disclosed
assert owner(submissionB) == studentB
assert state(submissionB) == SUBMITTED
assert no unexpected exports/messages/jobs created
```

Nếu một GET cố ý là read-only nhưng hậu điều kiện cho thấy tài nguyên bị sửa, cần điều tra ứng dụng/test harness; không bỏ qua chỉ vì HTTP status đúng.

### 15.4. Java/Spring: ví dụ test service authorization

Giả sử Service có API:

```java
public SubmissionView findForViewer(
        String authenticatedSubject,
        String submissionId) {
    Submission item = repository.findById(submissionId)
        .orElseThrow(NotFoundException::new);
    if (!item.ownerId().equals(authenticatedSubject)) {
        throw new AccessDeniedException("Not allowed");
    }
    return SubmissionView.from(item);
}
```

Ví dụ unit test dùng fixture thuần:

```java
@Test
void deniesOtherOwnerWithStableFixture() {
    // Fixture is isolated and explicitly owned by B.
    Submission b = fakeRepository.insert(
        new Submission("fixture-B", "studentB", "SUBMITTED"));
    Submission a = fakeRepository.insert(
        new Submission("fixture-A", "studentA", "SUBMITTED"));

    assertEquals("fixture-B",
        service.findForViewer("studentB", b.id()).id());
    assertEquals("fixture-A",
        service.findForViewer("studentA", a.id()).id());

    assertThrows(AccessDeniedException.class,
        () -> service.findForViewer("studentA", b.id()));
}
```

Code minh họa giả định có các class/fixture builders trong project lab; không phải ví dụ Java chạy độc lập. Trong ứng dụng thực, không tin `authenticatedSubject` được truyền từ request parameter; phải lấy từ **authenticated principal** do security middleware cung cấp. Khi dùng JPA/entity manager, cần giữ transaction/flush và dữ liệu đúng môi trường test.

### 15.5. Transaction rollback vs external DAST

JUnit test nằm trong transaction rollback có thể thấy dữ liệu chưa commit, còn ZAP bên ngoài không thấy. Khi DAST chạy bằng HTTP:

- Provision test data qua endpoint admin **chỉ có ở sandbox** hoặc seed job đã phê duyệt.
- Commit fixture trước khi bắt đầu ZAP/API tests.
- Kiểm dữ liệu từ cùng đường đọc runtime mà scanner sẽ sử dụng.
- Khi xong, cleanup bằng run namespace với quyền hạn riêng.
- Không cấp endpoint seed/cleanup cho user production.

### 15.6. Dữ liệu giữ lâu có nguy cơ lệch

Một database staging dùng chung hàng tháng khó giữ deterministic:

- Học viên test có thể bị đổi role.
- Bài nộp bị chấm điểm.
- Enrollment/course membership thay.
- Migrations cập nhật default state.
- Cleanup/retention xóa record cũ.

Ưu tiên **ephemeral database/namespace** hoặc reset snapshot có kiểm soát. Nếu không thể, cần kiểm precondition và record revision mỗi lần chạy.

## 16. Các “anti-pattern” làm scanner có vẻ ổn định hơn nhưng kém an toàn

| Anti-pattern | Vì sao sai | Cách thay thế |
| --- | --- | --- |
| Kéo token TTL từ 15 phút lên 30 ngày | Che session issue, làm rộng cửa sổ lộ token | Re-auth/refresh trong test workflow |
| Tắt CSRF cho mọi môi trường | Thay hành vi cần kiểm và giảm phòng vệ | Cấu hình CSRF token capture đúng |
| Disable authentication trên staging để DAST tiện quét | Không còn tái hiện behavior thật | Test IdP/identities có kiểm soát |
| Exclude mọi API trả 401/403 | Che vùng cần auth và BOLA | Sửa authentication và fixtures |
| Retry vô hạn tới khi PASS | Che race/bug và gây tải | Bounded retries, lưu attempt history |
| Chỉ giữ last scan report | Mất evidence của failure | Lưu mọi attempts với run IDs |
| Share một test account cho 20 jobs | Rotation/revoke/rate-limit chéo | Per-run identities hoặc serialize |
| Dùng ID 102 cố định | ID có thể thuộc owner khác hoặc bị xóa | Seed per-run và lấy ID thực |
| Assert ngay sau `202 Accepted` | Queue chưa xử lý | Bounded polling tới terminal state |
| Chỉ test trước business deadline | Bỏ quên boundary logic | Fixed clock tests trước/đúng/sau |
| Xóa finding khỏi baseline | Không sửa root cause | Triage, fix và regression retest |
| Gắn scanner error thành PASS | Không có bằng chứng đã quét | INCONCLUSIVE và retry có kiểm soát |
| Đồng nhất data drift với FP | Có thể đang có auth/cache bug thật | Xác minh policy invariant và owner |
| Quét production để tăng tái lập | Tác động hệ thống thật, dữ liệu thật | Isolated staging/mocks |

**Ổn định** có ý nghĩa khi phép kiểm giữ đúng tính chất bảo mật cần xác minh. Làm tất cả assertions không bao giờ chạy không phải tối ưu vận hành; đó là làm mất coverage.

## 17. CI/CD: điều phối fixture, auth, scan và cleanup đúng thứ tự

### 17.1. Mô hình pipeline

```mermaid
flowchart TD
    A["Checkout exact source commit"] --> B["Build & deploy sandbox<br/>record artifact digest"]
    B --> C["Provision isolated users<br/>and committed fixtures"]
    C --> D{"Verify fixture + auth controls?"}
    D -->|"No"| E["INCONCLUSIVE<br/>setup failure"]
    D -->|"Yes"| F["Semgrep/CodeQL provenance<br/>where required"]
    F --> G["DAST ZAP / approved API scenarios"]
    G --> H["Monitor session, clock, rate,<br/>fixture revision and tool health"]
    H --> I["Collect findings + positive/negative<br/>postconditions"]
    I --> J{"Confirmed blocker?"}
    J -->|"Yes"| K["FAIL"]
    J -->|"No"| L{"Coverage and execution sufficient?"}
    L -->|"No"| E
    L -->|"Yes"| M["PASS within measured scope"]
    E --> N["Cleanup only run-owned data"]
    K --> N
    M --> N
```

**Cleanup là một công việc độc lập** cần chạy cả khi job thất bại, với giới hạn chỉ xóa dữ liệu thuộc run. Nhưng cleanup không được xóa dữ liệu/traces trước khi evidence cần thiết đã được lưu an toàn.

### 17.2. Không chạy hai bước phụ thuộc đồng thời

Sai:

```text
parallel:
  seed data
  ZAP scan
  cleanup
```

Đúng:

```text
deploy -> seed & commit -> verify fixtures -> verify auth
       -> scan/test -> verify postconditions -> retain evidence
       -> cleanup
```

Nếu cần scan song song, mỗi lane phải dùng **namespace/user/resource riêng** hoặc thiết kế concurrency-safe. Nếu không, session collisions và fixture cleanup gây flakiness không liên quan tới code.

### 17.3. Ví dụ GitHub Actions định hướng

Một workflow thực tế sẽ cần toolchain/image, action version và runner isolation được phê duyệt. Ví dụ sau chỉ mô tả **job dependencies và vùng tin cậy**, không phải YAML có thể dùng ngay:

```yaml
# Conceptual pipeline blueprint; not an executable workflow.
jobs:
  build_preview:
    output:
      - commit_sha
      - artifact_digest
  provision_fixtures:
    needs: [build_preview]
    controls:
      - "test identities isolated per run"
      - "fixtures committed and verified"
  authenticated_dast:
    needs: [provision_fixtures]
    controls:
      - "approved staging-only egress"
      - "session canary before/during/after"
      - "bounded retries and rate"
      - "scope and policy pinned"
  evaluate:
    needs: [authenticated_dast]
    controls:
      - "never mark tool error as pass"
      - "requires positive and negative controls"
  cleanup:
    needs: [evaluate]
    controls:
      - "remove only current run namespace"
```

Lưu ý: `needs` và các field `output`/`controls` trong ví dụ này là **mô hình để thảo luận**, không phải schema đầy đủ của GitHub Actions; không chép vào CI rồi cho rằng pipeline chạy. Khi triển khai, dùng action/image và trình điều phối được tổ chức duyệt, kiểm exact source commit, checkout permissions, artifact integrity và job failure semantics.

### 17.4. Quyền chạy scanner cũng là rủi ro

Một CI job chạy code hoặc build scripts từ PR chưa được duyệt không nên có:

- Production DB/Redis/cloud credentials.
- OIDC deploy roles và long-lived token đặc quyền.
- Network egress tới production hoặc bên thứ ba không được phép.
- Self-hosted runner có filesystem chứa dữ liệu thật.
- Docker socket/host mounts nhạy cảm.

Với DAST cần target sandbox, tạo **preview environment cô lập** và test accounts ngắn hạn. Nguồn scan policy bắt buộc nên được bảo vệ khỏi PR tự đổi `target_origin` hoặc bỏ authentication checks.

### 17.5. Quality gate phải xét điều kiện thực

Các điều kiện PASS có thể được diễn đạt:

```text
PASS only when:
  build identity verified
  AND scope/permission match approved policy
  AND scanner execution completed where required
  AND authentication stayed verified for required checks
  AND fixture preconditions and postconditions passed
  AND required route/method/role coverage achieved
  AND no confirmed blocker above threshold

FAIL when:
  any confirmed blocker violates release policy

INCONCLUSIVE otherwise:
  incomplete execution, auth/data/time invalid, or missing evidence
```

Thứ tự đánh giá cần giữ confirmed blocker: nếu một test xác nhận BOLA rồi scanner khác timeout, vẫn **FAIL + INCONCLUSIVE gaps**, không chỉ “công cụ lỗi”.

### 17.6. Rerun policy

Một chính sách retry có thể là:

1. Tự retry **tool/network errors đã phân loại** tối đa số lần được duyệt.
2. Trước retry, xác nhận nguồn lỗi không phải confirmed security violation.
3. Với DAST, tạo/refresh test session và reset fixture khi cần; ghi revision mới.
4. Lưu mọi attempts trong báo cáo, không xóa failed outcome.
5. Nếu attempts không tương đương, **không gộp thành thống kê ổn định**.
6. Khi không thể đạt required controls, giữ **INCONCLUSIVE** và ticket follow-up.

Không “rerun until green” với một security control bị fail. Một bug bảo mật xảy ra 1/10 lần vẫn có thể quan trọng và cần điều tra, nhất là race/authorization/cache defects.

### 17.7. Phân biệt blocking gate và review-only

Một Semgrep heuristic có nhiều false positives có thể là **review-only**, trong khi một API assertion BOLA có tiền điều kiện đầy đủ có thể là **blocking**. Một ZAP alert mức medium chưa triage cần chính sách riêng. Đừng dựa hoàn toàn vào severity label của tool hay số lượng alerts để quyết định; cân nhắc business impact, reachability, confidence và tình trạng coverage.

## 18. Đo độ ổn định có ý nghĩa

### 18.1. Chỉ đo sau khi kiểm đầu vào tương đương

Một **comparable run** nên có:

- Cùng source/artifact, hoặc nêu rõ sự thay đổi.
- Cùng scanner/ruleset/query pack và scope.
- Cùng scenario IDs, role/tenant/resource state.
- Session valid và identity verified ở các điểm bắt buộc.
- Clock/time windows nằm trong khoảng kỳ vọng.
- Data revisions/preconditions phù hợp.
- Cùng định nghĩa completed/partial và postcondition.

Nếu một lần có session expired, nó **không tương đương** với lần có session valid cho test BOLA. Hãy báo nó là incomplete authenticated run thay vì tính như security test pass/fail thông thường.

### 18.2. Chỉ số đề nghị

| Chỉ số | Tử số/mẫu số | Ý nghĩa |
| --- | --- | --- |
| **Run completion rate** | Runs completed / planned runs | Công cụ/vận hành có hoàn tất không |
| **Auth validity rate** | Authenticated scenarios có identity valid / required auth scenarios | Scanner giữ được session không |
| **Fixture validity rate** | Scenarios với preconditions đúng / required scenarios | Data setup có đáng tin không |
| **Coverage rate** | Verified required scenarios / total required scenarios | Đã kiểm thực sự bao nhiêu |
| **Reproduction rate** | Runs tái hiện cùng symptom / comparable runs | Tính lặp của một hiện tượng |
| **False-positive review rate** | Findings xác minh FP / reviewed findings | Độ nhiễu trong cohort đã review |
| **Median time to triage** | Trung vị thời gian phân loại finding | Năng lực xử lý của team |
| **Tool-error rate** | Tool-error runs / total runs | Độ tin cậy của scanner infra |
| **Flaky-test investigation backlog** | Số test chưa rõ nguyên nhân | Nợ vận hành/coverage |

Đừng ước lượng recall của SAST/DAST chỉ từ số alerts trên repository. Recall cần **tổng số trường hợp thực cần phát hiện** thông qua fixtures, ground truth hoặc sampling độc lập.

### 18.3. Ví dụ dữ liệu mô phỏng

Giả sử 10 lần chạy trên sandbox:

| Kết quả | Số run |
| --- | ---: |
| Completed, auth valid, fixture valid | 6 |
| Completed, auth expired | 2 |
| Partial do tool timeout | 1 |
| Completed, fixture missing | 1 |
| **Tổng** | **10** |

Trong 6 comparable runs hợp lệ, 1 lần tái hiện response trái policy, 5 lần không. **Không thể báo pass rate = 9/10 cho security scenario.** Có một case violation đáng điều tra và 4 runs không đủ điều kiện. Trước khi gọi là confirmed race bug hoặc test problem, cần evidence cho identity, fixture, timing và cache/instance.

Nếu tính completion rate thì `9/10 = 90%`, nhưng **authenticated+fixture-valid comparable rate = 6/10 = 60%**. Hai metric trả lời câu hỏi khác nhau.

### 18.4. Không cherry-pick kết quả đẹp nhất

Khi điều tra flakiness, cần giữ:

- First observed failure.
- Tất cả rerun attempts.
- Điều kiện khác nhau giữa các attempts.
- Quyết định của reviewer.
- Root-cause hypothesis và kết quả xác minh.
- Regression tests sau khi sửa.

Nếu chỉ giữ lần cuối PASS, có thể che defect không thường xuyên. Nếu chỉ giữ lần FAIL nhưng không ghi auth/data preconditions, có thể thổi phồng một lỗi setup thành lỗ hổng.

### 18.5. SLO cho security testing infrastructure

Một đội có thể đặt **mục tiêu vận hành** như:

- Mọi required DAST scenario có auth và fixture precondition được kiểm trước khi chạy.
- Mọi tool error phân loại được và có owner.
- Mọi omission vì scope/exclude đều có lý do.
- Không test nào bị quarantine vô thời hạn.
- Mọi confirmed violation giữ evidence và regression retest.

Không cần đặt SLO 100% “no alerts”; mục tiêu vận hành là **chất lượng bằng chứng và giảm rủi ro**.

## 19. Case study A: ZAP lúc báo BOLA, lúc “0 alerts”

### 19.1. Hệ thống giả định

Nền tảng học tập có:

- API `GET /api/submissions/{id}`.
- Student A/B có tài nguyên riêng trong cùng test tenant.
- JWT có thời hạn ngắn theo policy.
- ZAP context gồm API và auth flow.
- Scan chạy dài vì có nhiều route và một số crawler jobs.

### 19.2. Ba lần chạy ban đầu

| Run | Thời điểm | Auth control | Request A GET B | Kết luận ban đầu sai |
| --- | --- | --- | --- | --- |
| Z1 | Trước khi token hết hạn | `/api/me` = A | 200 + body B | “BOLA” |
| Z2 | Sau khi hết hạn | `/api/me` = 302 login | 302 login | “Đã fix vì không còn alert” |
| Z3 | Login lại | `/api/me` = A | 200 + body B | “Scanner ngẫu nhiên” |

Khi fixture xác minh B thuộc B, A đang authenticated và policy cấm A đọc B, Z1/Z3 là **bằng chứng về BOLA**. Z2 **không phủ định** Z1 vì không đi qua cùng authentication context.

### 19.3. Điều tra

1. Đối chiếu **cùng build digest** ở cả ba runs.
2. Đối chiếu route/method và policy authorization.
3. Kiểm JWT TTL và request timestamps (không lưu raw token).
4. Xem log authentication: Z2 bị từ chối do hết phiên.
5. Đối chiếu fixture B tồn tại/owner B trong cả ba runs.
6. Tạo phiên A mới, chạy targeted test với positive controls.
7. Kết quả vẫn trả 200 dữ liệu B → confirmed BOLA.

### 19.4. Remediation

Về **ứng dụng**:

- Thực thi object-level authorization ở service/repository.
- Dùng principal đáng tin thay vì owner từ query parameter.
- Bổ sung A/B positive-negative integration tests.

Về **quy trình DAST**:

- Re-auth/refresh an toàn theo auth mechanism được hỗ trợ.
- Chia scan thành các nhóm thời lượng phù hợp.
- Monitor `/api/me` trước/giữa/sau.
- Không cho auth expired run thỏa gate.
- Lưu run-to-run conditions để giải thích khác biệt.

### 19.5. Kết quả đúng

```text
Z1: FAIL (confirmed BOLA if fixtures and policy verified)
Z2: INCONCLUSIVE for BOLA (auth expired)
Z3: FAIL (reproduction under valid session)

After fix:
  A reads A -> allowed
  B reads B -> allowed
  A reads B -> denied
  B reads A -> denied
  ZAP/API scan valid auth and coverage -> evaluate PASS in scope
```

Đừng kéo dài token TTL production hoặc tắt authentication để biến Z2 thành PASS. **Sửa test vận hành và sửa lỗi phân quyền là hai việc tách biệt**.


## 20. Case study B: Dữ liệu và thời gian thay đổi làm kiểm thử không ổn định

### 20.1. Bối cảnh

Một trường học cho phép giáo viên xem bài nộp **trong khoảng thời gian chấm bài**. Ứng dụng có enrollment giữa giáo viên, lớp học và bài nộp; trạng thái `DRAFT → SUBMITTED → GRADED`; deadline công bố điểm; permission cache có TTL và job bất đồng bộ tính điểm. Môi trường staging có nhiều CI jobs dùng chung dữ liệu.

Một test gọi `GET /api/grades/101` dưới tài khoản Teacher T lúc trả `200`, lúc `403`, lúc `404`. Nếu vội gắn nhãn “flaky test”, nhóm có thể bỏ qua một bug về cache thu hồi quyền.

### 20.2. Các giả thuyết cạnh tranh

| Giả thuyết | Bằng chứng cần kiểm |
| --- | --- |
| Session T hết hạn | `/api/me` có còn nhận diện T không? |
| Bài 101 bị cleanup | Record 101 có còn tồn tại? |
| Enrollment bị job khác thay đổi | Role/course membership revision nào? |
| Test vượt cửa sổ chấm | UTC clock và business deadline? |
| Queue chưa chấm xong | Job `PENDING` hay `SUCCEEDED`? |
| Đọc replica chậm | Có read-after-write/replication lag? |
| Permission cache cũ | Key, TTL, invalidation event, instance nào? |
| Race bug về phân quyền | Cùng policy state có trả `200` trái phép không? |

### 20.3. Đường thời gian mẫu

```text
14:00:00Z  Teacher T được phân Course X
14:00:10Z  /api/me = Teacher T, session hợp lệ
14:01:00Z  Grade job cho submission 101 được enqueue
14:01:01Z  GET /api/grades/101 -> 404 (grade chưa tồn tại)
14:01:05Z  Grade job SUCCEEDED, row đã tạo
14:01:06Z  GET /api/grades/101 -> 200 (T đang có quyền)
14:02:00Z  Job khác revoke quyền T với Course X
14:02:01Z  GET /api/grades/101 -> 200 trên instance A
14:02:01Z  GET /api/grades/101 -> 403 trên instance B
```

**Đây là timeline giả định.** `404` trước khi grade hoàn thành có thể do test timing sai. Nhưng `200` sau revoke có thể là **security defect** nếu vượt thời gian thu hồi theo chính sách. Cần phân tích TTL, instance và expected consistency, không mặc định cả hai chỉ là flakiness.

### 20.4. Thiết kế lại các bài test

**Test A – Access trong trạng thái ổn định:** Seed grade đã có terminal state; Teacher T được phân Course X; kiểm T đọc được dữ liệu thuộc X.

**Test B – Negative cross-course:** Teacher U chỉ phụ trách Course Y; grade thuộc X tồn tại và T đọc được; kiểm U không truy cập dữ liệu grade X.

**Test C – Revocation consistency:** T ban đầu có quyền; xảy ra sự kiện revoke với revision R; kiểm mọi instance deny theo **revocation SLA** đã được policy định nghĩa.

Ba test này kiểm **những thuộc tính khác nhau**. Test A/B nên chạy trên fixture riêng ổn định; Test C có chủ đích kiểm transition/cache và có thể phải dùng đồng hồ/sự kiện/correlation IDs chính xác.

### 20.5. Biện pháp

1. Mỗi run có Teacher/Course/Student namespace riêng.
2. Seed resources và commit trước khi test HTTP.
3. Với grade async, chờ terminal state theo bounded polling.
4. Ghi business deadline và zone UTC; kiểm boundary bằng `Clock` ở unit test.
5. Không cho job khác sửa enrollment fixture trong các test ổn định.
6. Giữ test revocation riêng; **không tắt cache chỉ để làm pipeline xanh**.
7. Nếu nghi bug, kiểm source of truth, cache key/invalidation, instance ID và timeline.
8. Dùng positive controls và hậu điều kiện để phân loại chính xác.

### 20.6. Bảng quyết định

| Quan sát | Phân loại |
| --- | --- |
| Grade row chưa được tạo → 404 | Test timing/precondition chưa đạt |
| Enrollment bị job khác đổi trước request | Data drift, invalid fixture |
| Session T hết hạn → login | Auth coverage gap |
| T đang có quyền, grade tồn tại nhưng 403 bất thường | Cần điều tra auth/cache/runtime |
| T bị revoke nhưng instance cũ tiếp tục cho xem vượt SLA | Possible/confirmed security defect |
| T bị revoke, mọi instance deny đúng SLA | Behavior phù hợp policy |

**Bài học:** dữ liệu và thời gian thay đổi có thể làm test **không tương đương**, nhưng cũng có thể làm lộ **lỗ hổng ở transition hoặc cache invalidation**. Đừng chữa cùng một cách cho hai nguyên nhân này.

## 21. Workshop: tìm nguyên nhân của ba lần quét khác kết quả

### 21.1. Dữ liệu đầu vào của bài thực hành

Nhóm nhận bảng sau từ một pipeline staging **giả định**:

| Trường | Run A | Run B | Run C |
| --- | --- | --- | --- |
| Build digest | image-X | image-X | image-X |
| ZAP version/plan | Z/P1 | Z/P1 | Z/P1 |
| Subject kỳ vọng | Student A | Student A | Student A |
| Auth control | 200, Student A | 302 login | 200, Student A |
| Resource | Submission B | Submission B | Submission B |
| Resource owner | Student B | Không kiểm được | Student B |
| Fixture revision | rev 5 | Không ghi | rev 6 |
| Kết quả A GET B | 200, B data | 302 login | 404 |
| Dashboard | High alert | 0 alerts | 0 alerts |

Các giá trị đều là mô phỏng nhằm dạy cách kiểm chứng, **không phải báo cáo ZAP có thật**.

### 21.2. Nhiệm vụ 1 – Tìm điều kiện không tương đương

Cần trả lời:

1. Run A và B có cùng authenticated context không?
2. Run A và C có cùng fixture revision không?
3. B có đủ bằng chứng để nói lỗ hổng đã biến mất không?
4. Ở C, 404 là authorization deny, missing resource, hay route mismatch?
5. Có thể dùng “0 alerts” của B/C để đóng High alert A không?

**Đáp án định hướng:** A/B không tương đương vì B mất auth; A/C khác fixture revision. B chưa exercise authorization. C cần positive B GET B và kiểm resource existence. Không được đóng alert A nếu chưa retest trên cùng chính sách với tiền điều kiện đúng.

### 21.3. Nhiệm vụ 2 – Lập controlled retest

Chọn phương án:

- **A:** Tạo session A mới, seed fixture B đúng owner, giữ build/plan/query và scope, chạy targeted A/B controls.
- **B:** Đổi đồng thời build, scanner, user, fixture và query policy.
- **C:** Kéo access token production TTL lên rất dài rồi rerun.
- **D:** Disable negative test để CI xanh.

**Đáp án:** A. Nó giữ các biến quan trọng cố định và không làm yếu security controls.

Một run chuẩn:

```text
T0  Confirm source commit and sandbox artifact digest
T1  Seed A, B and resources; commit fixture
T2  Verify A GET A, B GET B
T3  Verify /api/me for A and B
T4  Perform A GET B and B GET A
T5  Check final identity and business postconditions
T6  Save redacted evidence, cleanup only current run
```

Nếu T2 fail, không thực hiện T4 rồi coi deny là test passed.

### 21.4. Nhiệm vụ 3 – Kiểm tra deadline

Với policy `now.isBefore(deadline)` và deadline `2026-12-07T14:00:00Z`, xác định expected:

| Test instant | Expected |
| --- | --- |
| `2026-12-07T13:59:59Z` | Allow |
| `2026-12-07T14:00:00Z` | Deny |
| `2026-12-07T14:00:01Z` | Deny |

Tại đúng deadline, `isBefore` trả false. Dùng `Clock.fixed` để test boundary; không chạy unit test bằng `Instant.now()` và `Thread.sleep` nếu cần độ tái lập. Với ứng dụng có timezone theo course, thêm test zone/policy riêng.

### 21.5. Nhiệm vụ 4 – Đọc kết quả 429

Run D dùng đúng user/data nhưng có 429 từ WAF khi scan được 60% operations. Câu hỏi: có thể tính 40% còn lại là “no findings” không?

**Đáp án:** Không. Những operations bị rate limit không được exercise; cần ghi coverage incomplete, xem request budget, account sharing, Retry-After và stop condition. Chỉ điều chỉnh scan rate trong phạm vi owner cho phép, không bypass WAF bằng IP/token mới trái phép.

### 21.6. Nhiệm vụ 5 – Phân biệt cache bug với test infra

Teacher T vừa bị revoke quyền. Instance A trả 200, instance B trả 403. Hãy hỏi:

1. Revocation event đã commit chưa?
2. Policy quy định bao lâu phải có hiệu lực?
3. Mỗi instance dùng cache nào? Key và TTL ra sao?
4. Source of truth là gì, event revision nào đã được xử lý?
5. Identity và object revision có còn đúng không?
6. Có data race hoặc shared fixture gây thay đổi không?

**Đáp án:** Nếu A vẫn cho truy cập quá thời hạn revocation policy, có thể là security defect. Nếu test chạy trước thời hạn policy cho phép, cần đánh giá theo SLA. Không tự loại finding vì “cache là bình thường”.

### 21.7. Nhiệm vụ 6 – Báo cáo điều tra

Một mẫu kết luận hợp lệ:

```yaml
investigation:
  id: "FLAKY-DAST-LAB-021"
  symptom: "Intermittent BOLA observation"
  status: "under_investigation"
observations:
  run_A: "valid auth and fixture; unexpected 200"
  run_B: "auth expired; no comparable BOLA coverage"
  run_C: "fixture revision changed; 404 requires precondition review"
security_decision:
  do_not_dismiss_run_A: true
  confirmed_status: "pending independent reproduction"
operational_decision:
  run_B: "INCONCLUSIVE"
  run_C: "INCONCLUSIVE"
next_actions:
  - "Controlled retest with per-run identities"
  - "Record fixture owner and revision"
  - "Retain source, tool and scope provenance"
owner: "AppSec and backend team"
```

Đây là cấu trúc nội bộ tự định nghĩa. Không tự đánh dấu `confirmed` khi chưa đủ bằng chứng về ownership, policy và response; cũng không đánh dấu `fixed` khi chưa có bản sửa cùng regression retest.

### 21.8. Tiêu chí hoàn thành

Người học đạt workshop khi:

- Tách auth failure và fixture drift khỏi lỗ hổng thật.
- Không kết luận 0 alerts = không có lỗi.
- Có một kế hoạch tái hiện chỉ thay một biến mỗi lượt.
- Có controls dương/âm và postconditions.
- Có test time boundary và xử lý rate-limit hợp lệ.
- Không dùng production data hoặc secrets.
- Ghi PASS, FAIL và INCONCLUSIVE dựa trên bằng chứng tương ứng.

## 22. Câu hỏi kiểm tra và tình huống nâng cao

### Câu 1 – Một token hết hạn có phải false positive?
Một phép kiểm BOLA trả `401` khi access token expired, trong khi trước đó trả `200` chứa dữ liệu của chủ sở hữu khác.

**Đáp án:** `401` chỉ nói token không còn hợp lệ. Không phủ định evidence của `200` trước đó. Cần tái hiện với token hợp lệ, object owner và policy xác định; phân loại lần hết hạn là auth coverage gap.

### Câu 2 – Vì sao 404 chưa đủ chứng minh authorization?
Student A GET object B trả `404` nhưng B GET B cũng `404`.

**Đáp án:** Resource có thể không tồn tại. Seed B, xác minh owner B và positive B GET B, rồi mới test A GET B. Nếu không, precondition không đạt.

### Câu 3 – Làm sao phân biệt CodeQL thay đổi finding với session đổi?
Hai lần CodeQL query cùng source tưởng như không đổi có kết quả khác, một người cho là “JWT hết hạn”.

**Đáp án:** CodeQL phân tích database mã nguồn, không dựa vào JWT của API runtime theo mặc định. Kiểm database commit, build/extractor, query pack, CLI/schema và scope, không chỉnh TTL JWT.

### Câu 4 – Vì sao cùng `GET` vẫn có side effect?
Một endpoint dùng GET để kích hoạt export job; chạy lại khiến tăng queue.

**Đáp án:** HTTP method theo chuẩn nên có semantics riêng, nhưng implementation có thể sai. Inventory phải dựa vào hành vi thực; exclude hoặc dùng stub/targeted test, không auto retry vì nghĩ GET luôn an toàn.

### Câu 5 – Có nên tăng leeway JWT để scan ổn định?
Gateway và app lệch đồng hồ; một người đề nghị tăng clock tolerance vô hạn.

**Đáp án:** Không. Đồng bộ thời gian, kiểm instance và cấu hình leeway trong giới hạn chính sách. Không giảm đảm bảo hạn token để che hạ tầng lệch đồng hồ.

### Câu 6 – Test deadline không ổn định vào nửa đêm
Test dùng `LocalDateTime.now()` trên runner ở timezone khác server.

**Đáp án:** Xác định zone nghiệp vụ, biểu diễn instants nhất quán với offset, inject `Clock` để test boundary. Không so giờ địa phương không có zone với UTC.

### Câu 7 – Rate limit tạo 429 cho nửa sau test suite
DAST lúc ít alert lúc nhiều tùy request volume.

**Đáp án:** Log quota/window, tài khoản/IP chia sẻ, concurrency và `Retry-After`. Giới hạn scan theo phê duyệt; các routes không được exercise đầy đủ vẫn là coverage gap.

### Câu 8 – Một fixture bị cleanup sớm
Run A vừa seed object thì Run B dọn database dùng chung.

**Đáp án:** Test isolation defect. Dùng per-run namespace, dữ liệu ownership rõ và cleanup chỉ tài nguyên của run; nếu cần, serialize jobs phụ thuộc shared state.

### Câu 9 – Ghi 200 sau khi revoke quyền
Một instance trả `200` trong khi quyền đã bị revoke, instance khác `403`.

**Đáp án:** Có thể là security bug ở cache/consistency, tùy revocation SLA. Thu event revision, cache key/TTL, instance và subject/object state. Không tự dismiss như flaky.

### Câu 10 – Job async trả 202
Sau khi gọi tạo export, test ngay `GET /exports/id` và nhận 404.

**Đáp án:** `202 Accepted` chưa chứng minh export tồn tại sẵn. Dùng bounded polling tới terminal state trong sandbox; nếu hết budget thì INCONCLUSIVE về completion, không báo lỗi authorization ngay.

### Câu 11 – Lặp 10 lần cho 9 PASS 1 FAIL
Một BOLA test có 1 lần A đọc được dữ liệu B với fixture và auth hợp lệ.

**Đáp án:** Không thể báo security pass 90%. Một lần confirmed violation là đáng điều tra và có thể FAIL theo policy; giữ evidence/conditions và tái hiện race/cache.

### Câu 12 – Tool error tạo report JSON rỗng
Scanner exit nonzero vì parse config nhưng dashboard thấy 0 alerts.

**Đáp án:** Tool error/INCONCLUSIVE; không PASS. Kiểm execution status, config và evidence đã quét. File report rỗng không chứng minh không có lỗ hổng.

### Câu 13 – Semgrep ít findings hơn sau PR
Một PR tự sửa exclude để bỏ `src/main/java` nhưng pipeline vẫn chạy.

**Đáp án:** Đây là scope integrity gap. Scan policy bắt buộc phải được bảo vệ; kiểm file coverage, rule IDs/version và exact commit, không suy kết quả sạch.

### Câu 14 – Thêm một retry tự động cho POST
`POST /api/notifications/send` timeout, tester retry bốn lần.

**Đáp án:** Có nguy cơ gửi bốn thông báo hoặc tạo side effects. Không retry non-idempotent operation khi không có cơ chế idempotency/approval và kết quả postcondition; dùng fake sink trong sandbox.

### Câu 15 – Vì sao không nên bỏ mọi test flaky?
Team tắt tất cả tests thường fail và công bố “DAST stability 100%”.

**Đáp án:** 100% ở đây chỉ là tỷ lệ những test còn chạy. Đo verified coverage trên mẫu số bắt buộc; quarantined tests cần owner, expiry và alternative control.

### Câu 16 – Positive control có thể phát hiện test dương giả như thế nào?
Một API authorization test thấy `403` khi Student A đọc B; nhưng Student A cũng không đọc được A.

**Đáp án:** Có thể mất session, thiếu dữ liệu hoặc lỗi route. Positive A GET A và B GET B giúp chứng minh môi trường/fixture/auth hoạt động trước khi kết luận A GET B bảo vệ đúng.

### Câu 17 – Cùng commit nhưng CodeQL khác số finding
Build A compile module `api`; Build B compile `api` và `admin`, cùng commit source.

**Đáp án:** Database coverage khác. Ghi build command/module inventory, extractor info và query pack trước khi diff; không coi số finding tăng là regression chỉ vì source SHA giống.

### Câu 18 – Cache lỗi có thể bị ẩn bằng cách reset không?
Một negative test chỉ FAIL khi cache warm. Nhóm thêm `clearCache()` trước mọi test rồi đóng bug.

**Đáp án:** Không nếu cache đang được dùng trong production và gây lộ dữ liệu trái policy. Cần test cả cold/warm cache, xác minh key theo subject/tenant, fix root cause; reset chỉ có thể giúp một test độc lập khác.

### Câu 19 – Có nên sửa giờ hệ thống staging để test deadline?
Một người đề nghị đổi đồng hồ OS của staging dùng chung để kiểm token expiration.

**Đáp án:** Tránh làm vậy vì ảnh hưởng TLS, logs, queues, sessions và các test khác. Dùng clock injection, fake time/test service riêng hoặc sandbox cô lập có phê duyệt và khả năng reset.

### Câu 20 – Khi nào gọi một run là PASS?
ZAP hoàn tất, kiểm đúng build và scope, login/fixture controls đạt, mọi required scenarios verified, không có blocker confirmed.

**Đáp án:** Có thể **PASS trong phạm vi đã kiểm**, với report ghi coverage, exclusions, rule limitations và provenance. Không suy “ứng dụng an toàn tuyệt đối” hay tự động áp report sang build khác.

## 23. Checklist nghiệm thu và bảng thuật ngữ

### 23.1. Trước khi chạy kiểm thử

- [ ] Đã xác định source commit SHA và deployment artifact digest.
- [ ] Scanner version, ruleset/query pack, scope và exclusions được ghi lại.
- [ ] Môi trường staging/sandbox cô lập; không dùng tài khoản, token hoặc dữ liệu production.
- [ ] Có owner phê duyệt host, phương thức HTTP, role, rate và thời gian kiểm.
- [ ] DAST không có egress tới production hoặc dịch vụ bên thứ ba ngoài phép.
- [ ] Các run song song có test users và dataset namespace riêng.
- [ ] Fixture data được seed, commit và xác minh bằng đường runtime.
- [ ] Mỗi resource có owner/tenant, business state và revision rõ.
- [ ] Login và `/api/me` (hoặc equivalent) xác nhận subject/tenant/role của từng user.
- [ ] Cookie/token/CSRF trong request được quản lý an toàn và không log raw value.
- [ ] Có positive control cho người được phép và negative control cho người bị cấm.
- [ ] Deadline/TTL/rate-limit/queue behavior có expected được nêu rõ.
- [ ] Người phụ trách biết tiêu chí dừng scan và cách cleanup an toàn.

### 23.2. Trong khi scan

- [ ] Scanner đã chọn đúng origin, route/method và identity.
- [ ] Scan policy không bị một PR tự bỏ controls bắt buộc.
- [ ] Authentication canary được kiểm trước, trong và sau các nhóm test.
- [ ] Session hết hạn/refresh/revoke được phân loại, không coi là denial của business policy.
- [ ] Tài khoản test không bị job khác rotate/logout làm mất phiên.
- [ ] Fixture không bị cleanup hoặc mutate ngoài kế hoạch.
- [ ] Các timestamps được ghi UTC; duration dùng nguồn đo thời gian phù hợp.
- [ ] 429/rate limit và Retry-After được tuân thủ; không bypass WAF trái phép.
- [ ] Active scan có time/request/concurrency budget và không đụng route nguy hiểm.
- [ ] Các request bất đồng bộ dùng bounded polling và terminal state assertions.
- [ ] Không retry POST/DELETE có side effects khi chưa có idempotency/approval.
- [ ] Request/trace IDs và instance/cache/queue state được liên kết khi điều tra.
- [ ] BOLA test có precondition owner/tenant và positive controls còn hợp lệ.
- [ ] Logs/report được redacted; không lưu token, cookie, secret hoặc PII thật.

### 23.3. Sau khi scan

- [ ] Phân biệt execution `completed`, `partial`, `canceled` và `tool_error`.
- [ ] Đo coverage theo route × method × role × object/state, không chỉ URL count.
- [ ] Ghi số scenarios verified trên tổng scenarios bắt buộc.
- [ ] Xác minh auth/data/time conditions còn hợp lệ tại các thời điểm quan trọng.
- [ ] Không coi “0 alerts” là PASS khi chỉ thấy trang login hoặc scanner bị timeout.
- [ ] Không gọi finding biến mất là đã sửa nếu rule, scope hoặc dataset thay đổi.
- [ ] Confirmed security violation giữ trạng thái FAIL dù tool khác bị lỗi.
- [ ] Những ca chưa đủ bằng chứng được đánh INCONCLUSIVE và có owner xử lý.
- [ ] Một rerun chỉ được so trực tiếp khi các biến cần thiết tương đương.
- [ ] Không cherry-pick lần PASS và xóa lần FAIL.
- [ ] Thống kê completion, auth validity, fixture validity và verified coverage riêng.
- [ ] Nếu flaky là do test infrastructure, đã có regression test cho setup/cleanup.
- [ ] Nếu bất ổn là race/cache security bug, đã xác minh invariant và remediation.
- [ ] Fix được kiểm trên đúng source, build, role, data và time context.
- [ ] Cleanup chỉ xóa dữ liệu của run, sau khi evidence đã được lưu an toàn.
- [ ] Ngoại lệ/quarantined security tests có lý do, owner, hết hạn và control thay thế.

### 23.4. Bảng thuật ngữ

| Thuật ngữ | Giải thích |
| --- | --- |
| **Flaky test** | Test cho outcome không nhất quán giữa các lần chạy; phải phân tích nguyên nhân, không mặc định là lỗi test |
| **Precondition** | Điều kiện cần đúng trước khi thực hiện assertion |
| **Positive control** | Ca hợp lệ cho thấy subject, fixture, endpoint và auth hoạt động |
| **Negative control** | Ca không được phép, kiểm denial theo business policy |
| **Postcondition** | Trạng thái dữ liệu/hậu quả sau request cần được kiểm |
| **Session validity** | Phiên xác thực còn được server chấp nhận với đúng subject/role/tenant |
| **Clock skew** | Chênh lệch thời gian giữa các hệ thống |
| **Business deadline** | Ranh giới thời gian quyết định quyền/luồng nghiệp vụ |
| **Fixture drift** | Dữ liệu thử thay đổi so với trạng thái kỳ vọng |
| **Eventual consistency** | Dữ liệu có thể đồng bộ trễ giữa các thành phần |
| **Cache invalidation** | Cơ chế cập nhật/xóa dữ liệu hoặc quyền trong cache |
| **Rate limiting** | Giới hạn số request trong khoảng thời gian/quy tắc |
| **Bounded polling** | Kiểm tra lặp có deadline, tần suất và số lần giới hạn |
| **Comparable runs** | Những lần chạy có điều kiện đầu vào tương đương đủ để so |
| **False positive** | Cảnh báo không phản ánh vấn đề thuộc phạm vi rule sau xác minh |
| **False negative** | Trường hợp thuộc khả năng phát hiện kỳ vọng nhưng detector không báo |
| **Coverage gap** | Kịch bản/route/role/state cần kiểm chưa có bằng chứng |
| **INCONCLUSIVE** | Chưa đủ dữ liệu để kết luận PASS hoặc FAIL |
| **Artifact provenance** | Chuỗi bằng chứng liên hệ source commit, build và deployment |

### 23.5. Tự kiểm trước khi đưa vào CI/CD

Một bài kiểm thử bảo mật vận hành tốt phải trả lời được **năm câu hỏi**:

1. **Mã nào?** Commit, artifact digest và rule/tool version nào?
2. **Ai?** Subject, tenant và quyền của phiên tại thời điểm request là gì?
3. **Khi nào?** Token/fixture/deadline/cache/queue đang ở trạng thái thời gian nào?
4. **Dữ liệu gì?** Resource có tồn tại, thuộc ai, business state/revision nào?
5. **Đã chứng minh gì?** Request nào thực sự được gửi và assertions/hậu điều kiện nào đã xác minh?

Nếu thiếu bất kỳ câu trả lời bắt buộc nào, đừng lấp khoảng trống bằng một dấu xanh. Hãy bổ sung precondition, controls hoặc **báo INCONCLUSIVE** đúng mức. Nếu có bằng chứng một subject truy cập trái quyền, giữ finding và xử lý root cause, kể cả khi lỗi chỉ tái hiện ở một số lần chạy.

**Ghi nhớ:** Trong SAST/DAST, “kết quả thiếu ổn định” không phải một loại lỗi duy nhất. Với **DAST**, session hết hạn, clock skew, rate limit, fixture drift, cache và async processing có thể thay đổi HTTP outcome; với **Semgrep/CodeQL**, khi source không đổi phải kiểm tool/ruleset/query pack, database và source coverage trước. Muốn kết luận đúng, hãy **khóa các biến cần thiết, xác minh danh tính, thời gian, dữ liệu và hậu điều kiện**, lưu mọi attempts, và tách lỗi chạy công cụ khỏi lỗ hổng thật. Một cổng CI/CD đáng tin không cố tạo nhiều PASS; nó tạo **bằng chứng đủ để phát hiện, sửa và xác minh rủi ro**.