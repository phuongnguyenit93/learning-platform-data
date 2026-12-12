# Chính sách khi Broker không truy cập được hoặc thiếu bằng chứng

Trong pipeline contract testing, một lệnh kiểm tra tương thích có thể không trả về kết quả vì Pact Broker đang gián đoạn, CI không xác thực được, Pact chưa được publish, provider verification chưa chạy hoặc deployment metadata chưa được cập nhật. Những tình huống này không giống nhau. Một cặp consumer/provider có thể **đã được xác minh và không tương thích**, **chưa đủ bằng chứng để kết luận**, hoặc pipeline **không thể truy vấn Broker**.

Nếu pipeline gộp tất cả thành “test fail” hoặc “bỏ qua để deploy”, release policy sẽ đưa ra quyết định sai. Incompatibility có bằng chứng cần chặn candidate; thiếu evidence cũng thường cần chặn production; Broker outage cần xử lý như lỗi hạ tầng với retry và quy trình phục hồi. Chỉ một số tình huống được dùng ngoại lệ có phê duyệt, giới hạn và truy vết.

Bài thuộc chương **CI/CD** của module thực hành contract testing Java/Spring bằng Pact, Pact Broker và Spring Cloud Contract. Trọng tâm là thiết kế chính sách khi Broker không sẵn sàng hoặc dữ liệu compatibility chưa đầy đủ: phân loại trạng thái, fail-closed và fail-open có điều kiện, freshness của evidence, retry và cache, break-glass, rollback, đồng bộ deployment records và vận hành release gate. Mục tiêu là bảo vệ production mà vẫn có quy trình xử lý sự cố rõ ràng.

## 1. Ba trạng thái phải phân biệt

Một release gate nên trả lời riêng ba câu hỏi:

1. **Compatibility:** các version liên quan đã có verification evidence và kết quả có đạt không?
2. **Evidence completeness:** Broker có đủ dữ liệu để đánh giá candidate với các participant versions cần bảo vệ không?
3. **Broker availability:** pipeline có truy cập được Broker và xác thực để đọc dữ liệu không?

| Trạng thái | Ý nghĩa | Ví dụ | Quyết định mặc định cho production |
|---|---|---|---|
| **Incompatible / FAIL** | Có bằng chứng interaction không đáp ứng contract | Provider đổi response khiến Pact của consumer đang deploy bị fail | Chặn deploy |
| **Unknown / insufficient evidence** | Không có đủ verification/deployment data để kết luận | Pact mới chưa được provider verify | Chặn tới khi có evidence |
| **Broker unavailable / query error** | Không thể lấy kết quả do lỗi kết nối, auth hoặc dịch vụ | DNS, timeout, 503 hoặc 401 | Không coi là PASS; retry và xử lý sự cố |
| **Compatible / PASS** | Evidence phù hợp candidate và environment cho thấy tương thích | can-i-deploy đạt với đủ records liên quan | Cho phép đi tiếp qua các release gates khác |

**Unknown không đồng nghĩa với FAIL về hợp đồng, nhưng cũng không đồng nghĩa với PASS.** Broker unavailable là lỗi khả dụng của hệ thống evidence; nó không chứng minh consumer/provider tương thích hay không tương thích.

### 1.1. Ví dụ ba trường hợp

**Có mismatch thật:**

```text
checkout-service@c101 expects:
  GET /products/sku-42 -> availability.inStock

catalog-api@p200 returns:
  response without availability

Provider verification: FAIL
Broker query: available
```

Đây là incompatibility có bằng chứng. Retry không làm nó tự thành PASS; cần sửa provider/consumer hoặc thực hiện migration tương thích.

**Thiếu bằng chứng:**

```text
checkout-service@c102 publishes new Pact
catalog-api@p201 has no verification result for that Pact
Broker query: available
can-i-deploy: UNKNOWN / not safe
```

Broker đang hoạt động nhưng chưa có verification record. Cần chạy provider verification trên đúng build và publish result.

**Broker không truy cập được:**

```text
Provider candidate: catalog-api@p202
CI calls Pact Broker
Request times out / HTTP 503
No compatibility decision returned
```

Đây là lỗi hạ tầng. Pipeline không được chuyển timeout thành exit code thành công hoặc ghi nhận deployment như thể compatibility đã được xác minh.

## 2. Release gate phải kiểm tra đúng candidate và environment

Pact Broker lưu Pact, verification results và deployment/release metadata. Một quyết định deploy chỉ có ý nghĩa khi pipeline truyền đúng:

- Participant name.
- Immutable application version của candidate.
- Target environment.
- Deployment records và versions liên quan đã được cập nhật.
- Verification evidence cho đúng Pact content/consumer versions.

Ví dụ provider release gate:

```bash
pact-broker can-i-deploy \
  --pacticipant catalog-api \
  --version "$PROVIDER_VERSION" \
  --to-environment production \
  --broker-base-url "$PACT_BROKER_URL" \
  --broker-token "$PACT_BROKER_TOKEN"
```

Đây là ví dụ lệnh Pact Broker CLI; dùng đúng phiên bản CLI/Broker và cấu hình auth của tổ chức. PROVIDER_VERSION phải định danh build thực sự sẽ deploy, không dùng branch name, latest hoặc version của consumer.

Nếu lệnh không thành công, pipeline phải phân loại nguyên nhân từ exit status, output và lỗi kết nối. Không suy luận mọi exit code khác 0 đều là incompatibility; cũng không suy luận mọi lỗi truy vấn là “không có breaking change”.

## 3. Ma trận quyết định cho release pipeline

| Broker query | Evidence | Compatibility | Hành động |
|---|---|---|---|
| Thành công | Đầy đủ | PASS | Cho phép qua các release gates tiếp theo |
| Thành công | Đầy đủ | FAIL | Chặn; sửa incompatibility hoặc migration |
| Thành công | Thiếu | UNKNOWN | Chặn production; tạo verification/deployment evidence |
| Timeout/5xx | Không đọc được | Không xác định | Retry có giới hạn; giữ release pending |
| 401/403 | Không đọc được | Không xác định | Chặn; sửa credentials/permissions |
| DNS/TLS/connectivity error | Không đọc được | Không xác định | Chặn; xử lý mạng/chứng chỉ |
| Broker trả dữ liệu không hợp lệ | Không đáng tin | Không xác định | Chặn; điều tra response/configuration |
| Cache evidence cũ | Có thể stale | Chưa chắc | Chỉ dùng theo policy freshness rõ ràng |

Một job nên xuất ra trạng thái có cấu trúc, ví dụ:

```text
COMPATIBLE
INCOMPATIBLE
INSUFFICIENT_EVIDENCE
BROKER_UNAVAILABLE
AUTHORIZATION_ERROR
INVALID_BROKER_RESPONSE
```

Đây là trạng thái nội bộ của pipeline, không phải enum chính thức của Pact Broker. Chuẩn hóa giúp dashboard và release automation không phải parse log text tùy tiện.

## 4. Fail-closed và fail-open có nghĩa gì?

**Fail-closed:** khi không thể xác minh an toàn, pipeline không cho phép hành động rủi ro tiếp tục. Với production deployment, đây thường là mặc định hợp lý vì thiếu evidence không chứng minh tương thích.

**Fail-open:** khi hệ thống evidence không sẵn sàng, pipeline vẫn cho phép hành động theo một ngoại lệ được định nghĩa. Điều này có thể cần cho một số hoạt động ít rủi ro hoặc trong tình huống khẩn cấp, nhưng phải được giới hạn.

| Hành động | Policy thường phù hợp khi Broker unavailable |
|---|---|
| Build compile/package | Có thể tiếp tục; chưa cần kết luận compatibility |
| Unit tests | Tiếp tục |
| Consumer Pact test với mock server local | Có thể chạy; publication có thể chờ Broker |
| Provider verification với Pact artifact đã pin | Có thể chạy offline trong giới hạn; chưa chứng minh Broker đã lưu result |
| Publish verification result | Retry; chưa publish thì evidence chưa được Broker ghi nhận |
| Deploy staging không có dữ liệu thật | Có thể có policy ngoại lệ riêng |
| Deploy production | Mặc định fail-closed hoặc break-glass có kiểm soát |
| Ghi deployment record | Chỉ sau deployment thành công; nếu Broker down thì queue để đồng bộ sau |

Không nên dùng một cờ BROKER_OPTIONAL=true chung cho toàn pipeline. Build, test, publish, deploy và record deployment có mức rủi ro khác nhau; mỗi bước cần policy riêng.

## 5. Vì sao thiếu evidence phải được xử lý như UNKNOWN?

Một số nguyên nhân tạo ra trạng thái thiếu bằng chứng:

- Consumer vừa publish Pact nhưng provider chưa verify.
- Provider test chạy local nhưng result chưa publish lên Broker.
- Provider verification bị skip do generated tests không được phát hiện.
- Pact selectors không chọn Pact cần thiết.
- Consumer version mới chưa có Pact vì publication step bị bỏ qua.
- Deployment thực tế đã hoàn tất nhưng pipeline chưa ghi record-deployment.
- Environment name trong query khác environment đã ghi nhận.
- Provider/consumer application version được truyền sai.
- Broker retention hoặc cleanup khiến dữ liệu cần thiết không còn sẵn.
- Một consumer đang chạy production không được đăng ký/record trong Broker.

“Không thấy FAIL” không phải bằng chứng “không có incompatibility”. Nếu một consumer production bị bỏ khỏi deployment records, candidate provider có thể được đánh giá với tập consumer nhỏ hơn thực tế.

### 5.1. Kiểm tra selection trước khi kết luận

Provider selectors có thể lấy Pact của deployed/released versions, main branch, matching branch hoặc WIP theo policy. Nếu selector set sai, provider test có thể xanh nhưng không kiểm tra consumer cần bảo vệ.

Một log hữu ích nên ghi:

```text
provider participant/version:
target environment:
consumer versions selected:
Pact references selected:
interactions executed:
verification result publication:
```

Nếu số Pact/interactions bằng 0 trong khi provider dự kiến có consumer contracts, pipeline phải đánh dấu thiếu evidence hoặc configuration error. Không chấp nhận suite PASS chỉ vì không có test nào chạy.

## 6. Phân loại lỗi truy cập Broker

| Lỗi | Dấu hiệu thường gặp | Xử lý |
|---|---|---|
| Timeout | Request không hoàn thành trong thời gian giới hạn | Retry có backoff/jitter; kiểm tra network/service health |
| HTTP 5xx | Broker/service gateway lỗi phía server | Retry giới hạn; theo dõi outage |
| HTTP 429 | Rate limit/quota | Tôn trọng Retry-After nếu có; giảm concurrency |
| HTTP 401 | Token thiếu, hết hạn hoặc sai | Chặn; kiểm tra secret và identity |
| HTTP 403 | Đã xác thực nhưng không có quyền | Chặn; sửa role/scope |
| DNS failure | Không resolve Broker hostname | Kiểm tra DNS/network |
| TLS/certificate error | Trust chain, expiry hoặc hostname mismatch | Chặn; sửa chứng chỉ/truststore |
| HTTP 404 cho Pact reference | Reference sai, Pact không tồn tại hoặc không còn truy cập | Kiểm tra event/version/reference; không retry vô hạn |
| Invalid JSON/schema | Proxy/cache/API mismatch hoặc response hỏng | Chặn; giữ diagnostic đã redact |
| Query thành công nhưng result thiếu | Verification chưa publish hoặc selectors sai | UNKNOWN; chạy đúng verification |

**401/403 không nên retry liên tục** như lỗi 503. Retry auth failure chỉ tạo noise và có thể khóa account hoặc che khuất lỗi cấu hình. Cũng không nên tự động đổi sang anonymous access để “cứu” release gate.

## 7. Retry phải có giới hạn và phân biệt loại operation

Retry có ích cho lỗi tạm thời, nhưng cần hiểu operation nào đang được retry:

1. Đọc Pact/compatibility.
2. Tải contract artifact.
3. Gửi provider verification result.
4. Ghi deployment/undeployment.
5. Tạo CI job hoặc gửi webhook.

Một policy minh họa:

```yaml
brokerRetry:
  connectTimeout: 3s
  requestTimeout: 10s
  maxAttempts: 4
  initialBackoff: 1s
  maxBackoff: 15s
  jitter: true
  retryable:
    - timeout
    - http-5xx
    - http-429
  nonRetryable:
    - http-401
    - http-403
    - invalid-request
```

Đây là pseudo-configuration, không phải cấu hình CLI chính thức. Thời gian thực tế cần dựa trên latency/SLO của Broker và thời hạn release. Dùng exponential backoff và jitter để nhiều CI jobs không cùng retry đồng thời rồi tạo tải đột biến.

### 7.1. Không retry mismatch như lỗi mạng

Nếu provider verification trả FAIL vì response sai, chạy lại cùng artifact và cùng state thường cho cùng kết quả. Retry có thể hợp lý nếu có bằng chứng test flaky hoặc hạ tầng state không ổn định, nhưng phải có policy riêng và giữ nguyên kết quả fail đầu tiên trong audit.

Không tự động retry Pact mismatch vô hạn cho đến khi có lần xanh ngẫu nhiên. Điều đó biến release gate thành cơ chế tìm một kết quả may mắn.

### 7.2. Publish result thất bại sau khi test PASS

Một tình huống đặc biệt:

```text
Provider verification: PASS
Broker publish result: HTTP 503
CI job: publication incomplete
```

Test evidence local tồn tại, nhưng Broker chưa chắc đã lưu result. Có thể retry publication của cùng verification result nếu provider artifact, Pact selection và test report vẫn xác định. Nếu không biết Broker đã nhận request trước timeout chưa, tra cứu result/idempotency trước khi gửi lại.

Release gate không nên coi local PASS là Broker PASS nếu policy yêu cầu Broker record.

## 8. Cache evidence: hữu ích nhưng có thể nguy hiểm

Cache có thể giữ kết quả can-i-deploy gần nhất để giảm phụ thuộc vào Broker trong outage ngắn. Tuy nhiên, compatibility là quyết định theo **candidate version và environment state**. Kết quả cũ có thể không còn đúng khi:

- Candidate provider version đã thay đổi.
- Consumer mới được deploy sau lần cache.
- Một provider/consumer cũ bị rollback.
- Pact content mới được publish.
- Deployment records được cập nhật.
- Branch/version selector set thay đổi.
- Verification result mới chuyển từ PASS sang FAIL.

### 8.1. Cache key phải bao gồm đầy đủ ngữ cảnh

Một cache record nội bộ có thể lưu:

```json
{
  "participant": "catalog-api",
  "candidateVersion": "p205",
  "targetEnvironment": "production",
  "decision": "PASS",
  "checkedAt": "2026-12-12T10:00:00Z",
  "brokerOrigin": "https://broker.example.internal",
  "policyVersion": "release-policy-4"
}
```

Đây là schema cache do tổ chức định nghĩa. Không dùng cache key chỉ gồm participant name hoặc branch. Candidate version, target environment và policy version là tối thiểu; có thể cần thêm selection/evidence digest để xác định ngữ cảnh chính xác.

### 8.2. Đặt freshness và không stale-while-revalidate cho production

| Evidence age | Staging | Production |
|---|---|---|
| Mới trong TTL ngắn, cùng candidate/environment/policy | Có thể dùng nếu policy cho phép | Chỉ khi tổ chức đã phê duyệt cached decision và không có state change |
| Cũ hơn TTL | Query lại Broker | Chặn nếu không thể xác minh mới |
| Candidate version thay đổi | Bỏ cache | Bỏ cache |
| Deployment state thay đổi | Bỏ cache | Bỏ cache |
| Broker unavailable | Giữ UNKNOWN nếu không đủ cơ sở | Fail-closed hoặc break-glass |

Một cache PASS từ 10 phút trước không nhất thiết an toàn nếu consumer mới vừa deploy trong 1 phút trước. **Freshness không chỉ là thời gian**; nó còn phụ thuộc thay đổi của candidate và environment.

### 8.3. Cache không phải source of truth

Cache chỉ là bản sao có TTL. Không ghi đè Broker records hoặc tự tạo verification result từ cache. Khi Broker phục hồi, cần query lại và đồng bộ theo dữ liệu nguồn.

## 9. Break-glass: ngoại lệ có kiểm soát khi production không thể chờ

Có thể xảy ra outage Broker trong lúc cần khôi phục dịch vụ hoặc phát hành hotfix bảo mật. Fail-closed tuyệt đối có thể kéo dài outage; fail-open tùy ý tạo rủi ro phá tích hợp. Cần một quy trình **break-glass** được phê duyệt trước.

Một ngoại lệ nên yêu cầu:

1. **Lý do cụ thể:** incident ID, security hotfix hoặc khôi phục production.
2. **Phạm vi hẹp:** participant, candidate version, environment và thời hạn.
3. **Bằng chứng thay thế:** provider verification local/CI với Pact artifacts đã pin, consumer versions cần bảo vệ và test reports có thể truy vết.
4. **Người phê duyệt:** owner/service lead và release/incident authority theo policy.
5. **Kiểm soát runtime:** canary, feature flag, traffic limit, rollback plan và monitoring.
6. **Audit:** ai phê duyệt, lúc nào, vì sao, build nào và evidence nào được dùng.
7. **Hậu kiểm:** sau khi Broker phục hồi, publish results, cập nhật deployment records và xác minh lại compatibility.

Không nên cho phép checkbox “ignore Broker” không có expiry hoặc người phê duyệt. Ngoại lệ phải gắn với **một lần triển khai cụ thể** và tự hết hiệu lực.

### 9.1. Khi nào không nên dùng break-glass?

Không dùng chỉ vì:

- Một Pact consumer đang deployed đã verification FAIL.
- Team muốn deploy nhanh hơn.
- Pipeline thiếu test do cấu hình sai.
- Consumer/provider version không xác định.
- Không biết production đang chạy version nào.
- Không có artifact/test report để tái lập.
- Người yêu cầu không có quyền phê duyệt.

Broker outage có thể biện minh cho ngoại lệ trong incident, nhưng **incompatibility đã xác nhận** là rủi ro kỹ thuật khác. Chỉ có phê duyệt rủi ro rõ ràng và mitigation phù hợp mới có thể cân nhắc override một gate FAIL; không đổi nhãn FAIL thành UNKNOWN để vượt gate.

## 10. Evidence thay thế khi Broker tạm thời unavailable

Có thể chuẩn bị một gói evidence nội bộ trong CI:

- Immutable provider build SHA/artifact digest.
- Consumer Pact files đã tải và pin.
- Consumer application versions/branches.
- Provider verification reports cho từng Pact.
- Danh sách interactions thực sự đã chạy.
- Test environment/provider configuration.
- Timestamp và tool versions.
- Checksum của Pact artifacts.
- Deployment versions đang hoạt động theo inventory đáng tin cậy.

Gói này hữu ích để chạy offline provider verification hoặc hỗ trợ break-glass. Tuy nhiên:

| Evidence | Có thể chứng minh | Không tự chứng minh |
|---|---|---|
| Pact file đã pin | Contract content đã biết | Pact đó là toàn bộ consumer versions cần bảo vệ |
| Provider JUnit report | Build đã chạy tests được ghi nhận | Broker đã lưu result |
| CI build metadata | Artifact/provider version được test | Version đang chạy production |
| Deployment inventory | Runtime versions nếu nguồn inventory đáng tin | Consumer/provider contracts đã PASS |
| Cache can-i-deploy | Quyết định trước đó trong ngữ cảnh cũ | Quyết định mới khi environment thay đổi |

Offline verification là **biện pháp duy trì tiến độ kiểm thử**, không tự thay thế Broker release gate nếu policy yêu cầu deployment/verification records tại Broker.

### 10.1. Pin và lưu evidence an toàn

Pact files và test reports cần được lưu trong CI artifact store có retention phù hợp, access control và integrity checks. Không lấy file Pact bất kỳ trong workspace nếu không biết nó thuộc consumer version nào. Không lưu Broker token hoặc dữ liệu nhạy cảm trong gói evidence.

Khi Broker phục hồi, publish result cho đúng provider version và contract reference nếu workflow hỗ trợ. Nếu evidence cũ không thể ánh xạ đáng tin cậy tới version, hãy chạy lại verification.

## 11. Consumer và provider pipeline nên xử lý outage khác nhau

| Pipeline step | Khi Broker unavailable | Hành vi khuyến nghị |
|---|---|---|
| Consumer unit tests | Không phụ thuộc Broker | Tiếp tục |
| Consumer Pact mock tests | Có thể chạy local | Tiếp tục và giữ Pact artifact |
| Consumer Pact publish | Cần Broker | Retry; nếu hết retry thì pending publication, không báo đã publish |
| Provider local verification với Pact đã pin | Có thể không cần truy vấn Broker nếu source local | Chạy nếu policy cho phép, lưu reports |
| Provider selector query | Cần Broker | UNKNOWN; không giả vờ đã chọn đủ consumer contracts |
| Provider verification result publication | Cần Broker | Retry và đánh dấu pending evidence |
| can-i-deploy | Cần Broker/environment data | Chặn mặc định hoặc break-glass |
| record-deployment | Cần Broker | Queue/retry sau deploy; đảm bảo audit và đồng bộ sau |

Consumer build có thể hoàn tất tests và tạo Pact artifact dù không publish được. Trạng thái build phải thể hiện **Pact publication pending**, không được thông báo rằng provider đã nhận hợp đồng.

Provider có thể chạy verification với Pact artifacts đã pin trong offline mode, nhưng không thể biết chắc selectors đã bao gồm toàn bộ consumer versions hiện hoạt nếu không có Broker hoặc inventory đáng tin cậy.

## 12. Deployment thành công khi Broker unavailable: ghi nhận thế nào?

Đây là tình huống khó: release đã được phê duyệt bằng break-glass, deployment thành công, nhưng Broker vẫn không truy cập được để ghi record-deployment.

Không nên:

- Ghi deployment record trước khi rollout thực sự thành công.
- Tạo application version giả chỉ để “đánh dấu”.
- Bỏ qua hoàn toàn thông tin deployment.
- Giả định Broker sẽ tự phát hiện cluster.
- Ghi version staging thay cho production.

Thay vào đó:

1. Deployment system ghi nhận thành công vào nguồn inventory/audit nội bộ.
2. Lưu participant, immutable version, environment, deployment time, rollout ID và incident/approver reference.
3. Đánh dấu Broker synchronization là pending.
4. Khi Broker phục hồi, retry record-deployment cho đúng participant/version/environment.
5. Xác nhận Broker đã ghi nhận trạng thái.
6. Nếu rollback xảy ra trước khi đồng bộ, gửi records theo **trạng thái cuối cùng thực tế** và dùng audit trail để giải thích thứ tự.

Một outbox pattern có thể giúp không mất event deployment:

```text
Deployment transaction:
  persist deployment success
  persist outbox event: RECORD_DEPLOYMENT_PENDING

Background publisher:
  read outbox
  call Pact Broker record-deployment
  on success -> mark delivered
  on retryable failure -> retry with backoff
  on permanent failure -> alert/dead-letter
```

Outbox là trạng thái nội bộ của deployment system; không phải tính năng tự động có sẵn của Pact Broker. Publisher phải idempotent và không tạo deployment record cho rollout thất bại.

## 13. Phục hồi sau outage: reconciliation là bước bắt buộc

Broker phục hồi không có nghĩa toàn bộ evidence tự đầy đủ. Có thể đã có consumer Pact publish pending, provider verification local PASS nhưng chưa publish, deployment thành công chưa được record, rollback, webhook queue hoặc cache cũ.

Một quy trình reconciliation:

1. Xác định khoảng thời gian Broker unavailable.
2. Lấy danh sách consumer versions đã build/publish pending.
3. Tải hoặc tái tạo Pact artifact tương ứng.
4. Chạy provider verification cho đúng provider versions và selectors.
5. Publish verification results theo version bất biến.
6. Đối chiếu deployment inventory với Broker environments.
7. Ghi deployment/undeployment records còn thiếu.
8. Xóa cache decisions cũ hoặc đánh dấu invalid.
9. Xử lý webhook queue/dead-letter và deduplicate.
10. Chạy lại can-i-deploy cho release candidates còn hiệu lực.
11. Đóng incident sau khi Broker state và runtime inventory khớp.

### 13.1. Không phát lại toàn bộ queue một cách mù quáng

Một số jobs có thể đã lỗi thời. Ví dụ consumer c101 đã bị thay bằng c102 trước khi Broker phục hồi; provider p201 đã rollback; release candidate cũ không còn dự định deploy. Reconciliation phải phân loại:

- **Still relevant:** version còn candidate/active hoặc evidence cần lưu.
- **Superseded:** version đã được thay thế và không còn cần gate.
- **Already processed:** Broker đã có record tương ứng.
- **Needs rerun:** artifact/evidence không còn đáng tin hoặc provider build đã đổi.
- **Deployment state correction:** record cần thêm hoặc gỡ theo runtime thực tế.

Giữ audit history nhưng không chạy những job không còn giá trị.

## 14. Tích hợp policy vào CI/CD

Một release pipeline không nên chỉ kiểm tra exit code chung rồi chuyển sang deploy khi command lỗi. Cần phân loại rõ trạng thái. Ví dụ pseudo-code:

```java
enum GateDecision {
    ALLOW,
    BLOCK_INCOMPATIBLE,
    BLOCK_INSUFFICIENT_EVIDENCE,
    BLOCK_BROKER_UNAVAILABLE,
    REQUIRE_BREAK_GLASS
}

GateDecision evaluateBrokerResult(BrokerOutcome outcome) {
    return switch (outcome.kind()) {
        case COMPATIBLE -> GateDecision.ALLOW;
        case INCOMPATIBLE -> GateDecision.BLOCK_INCOMPATIBLE;
        case UNKNOWN -> GateDecision.BLOCK_INSUFFICIENT_EVIDENCE;
        case UNAVAILABLE -> GateDecision.BLOCK_BROKER_UNAVAILABLE;
    };
}
```

Đây là code minh họa, không phải API Pact Broker. Implementation cần map chính xác CLI exit code/HTTP response và phân biệt lỗi kết nối, authentication, compatibility và insufficient evidence.

### 14.1. Pseudo-pipeline

```yaml
release:
  steps:
    - resolve_immutable_candidate_version
    - query_pact_broker_can_i_deploy
    - classify_result:
        compatible: continue
        incompatible: block
        insufficient_evidence: block_and_request_verification
        broker_unavailable: retry_then_block_or_break_glass
    - require_approval_if_break_glass
    - deploy_candidate
    - verify_rollout
    - record_deployment_or_queue_sync
    - reconcile_broker_state
```

Đây là pseudo-YAML mô tả policy; cần ánh xạ sang GitHub Actions, GitLab CI, Jenkins hoặc hệ thống deployment thực tế. Deploy chỉ chạy sau khi gate được cho phép theo policy; record deployment chỉ chạy sau khi rollout thành công.

### 14.2. Tách stage để pipeline không nuốt lỗi

Có thể chia:

- broker_preflight: kiểm tra health/auth và candidate identity.
- compatibility_gate: chạy can-i-deploy, phân loại PASS/FAIL/UNKNOWN.
- break_glass_approval: chỉ mở khi incident policy cho phép.
- deploy: thực thi rollout.
- record_deployment: ghi nhận sau thành công hoặc đưa vào outbox.
- reconciliation: đồng bộ các record pending.

Không dùng lệnh shell kiểu bỏ qua exit code hoặc continue-on-error chung cho toàn bộ job. Nếu cần cho phép một bước không quan trọng tiếp tục, hãy áp dụng đúng stage và giữ trạng thái release gate riêng.

## 15. Những câu hỏi cần có câu trả lời trước khi override

Trước khi cho một production release đi tiếp khi Broker unavailable hoặc thiếu evidence, người phê duyệt cần biết:

1. Candidate participant/version chính xác là gì?
2. Artifact digest nào sẽ được deploy?
3. Production hiện đang chạy những consumer/provider versions nào?
4. Có Pact artifacts và verification reports nào đã pin?
5. Những interactions nào đã thực sự chạy?
6. Có consumer nào chưa được đưa vào evidence set?
7. Thay đổi có ảnh hưởng endpoint/message contract nào?
8. Có thể deploy theo canary/feature flag hoặc giới hạn traffic không?
9. Có rollback artifact và người trực xử lý không?
10. Incident/approval hết hạn khi nào?
11. Ai chịu trách nhiệm publish/reconcile evidence sau outage?
12. Nếu Broker trả về FAIL sau khi phục hồi, hành động tiếp theo là gì?

Nếu không trả lời được các câu hỏi cốt yếu về candidate và runtime versions, ngoại lệ không có đủ cơ sở. Một phê duyệt chỉ nói “Broker đang down, cứ deploy” không phải release evidence.

## 16. Các tình huống vận hành thường gặp

| Tình huống | Quyết định hợp lý | Bước tiếp theo |
|---|---|---|
| Broker timeout trong provider PR | Không nhất thiết chặn compile/unit tests | Retry query; giữ contract job pending |
| Broker 401 trong release | Chặn | Sửa credentials/permissions |
| Pact mới chưa provider verify | UNKNOWN, chặn production consumer rollout | Kích hoạt provider verification |
| Provider local verification PASS, publish result 503 | Evidence local, Broker record chưa xác nhận | Retry publication; chưa dựa vào record chưa lưu |
| Provider verification FAIL với deployed consumer | Chặn provider deploy | Sửa breaking change hoặc migration |
| Deployment thành công nhưng record call timeout | Runtime đã deploy, Broker state pending | Outbox/retry và reconcile |
| Broker outage trong incident P1 | Cân nhắc break-glass theo authority | Dùng pinned evidence, canary, rollback và hậu kiểm |
| Cache PASS cũ nhưng consumer mới vừa deploy | Cache invalid | Query Broker mới khi phục hồi; không dùng stale decision |
| Consumer publish Pact nhưng event webhook bị mất | Evidence thiếu | Reconciliation/scheduled verification |
| Staging có đủ evidence, production thiếu | Chỉ staging được đánh giá PASS | Bổ sung production evidence; không suy từ staging |
| Broker 429 do nhiều CI jobs | Không bypass | Backoff, jitter, concurrency limit |
| Provider selector trả 0 Pact | Configuration/evidence gap | Sửa selector và xác nhận interaction count |

## 17. Runbook xử lý Broker outage trong release window

### Giai đoạn 1 — phát hiện và khoanh vùng

- Ghi nhận thời điểm lỗi đầu tiên và Broker endpoint.
- Xác định lỗi là DNS/TLS/network, authentication, rate limit hay server-side.
- Kiểm tra các CI jobs khác có cùng lỗi hay chỉ một runner/network segment.
- Dừng các retry không giới hạn để tránh tạo tải.
- Đánh dấu release gate là BROKER_UNAVAILABLE, không phải PASS.

### Giai đoạn 2 — giữ candidate và evidence

- Pin provider/consumer candidate versions.
- Lưu Pact artifacts và verification reports đã có.
- Ghi lại target environment và deployment inventory.
- Đánh dấu job publish/query pending.
- Không ghi deployment record trước khi deploy thành công.

### Giai đoạn 3 — quyết định release

- Nếu không khẩn cấp: chờ Broker phục hồi, chạy gate lại.
- Nếu incident cần release: dùng break-glass có approval, evidence thay thế, canary và rollback.
- Nếu có incompatibility FAIL đã xác nhận: xử lý như rủi ro contract, không gọi đó là outage.
- Nếu thiếu evidence: bổ sung verification/records; không suy đoán.

### Giai đoạn 4 — phục hồi và đóng incident

- Retry operations còn pending theo idempotency key.
- Publish verification results đúng provider version.
- Ghi deployment/undeployment theo runtime thực tế.
- Reconcile event queue và webhook delivery.
- Invalidate cached decisions cũ.
- Chạy lại can-i-deploy cho candidate còn hiệu lực.
- Ghi audit về mọi ngoại lệ và xác nhận không còn evidence gap.

## 18. Bài tập: phân loại quyết định

### Tình huống A — can-i-deploy trả incompatible

Provider candidate catalog-api@p205 không còn field sku mà checkout-service@c101 đang dùng. Broker truy cập bình thường và verification FAIL.

**Quyết định:** chặn. Đây là incompatibility đã được chứng minh, không phải thiếu bằng chứng. Cần khôi phục field, version API hoặc migration consumer trước.

### Tình huống B — can-i-deploy không thể truy vấn do timeout

Provider candidate p206 đã chạy unit tests nhưng Broker timeout. Không có cached evidence cùng candidate/environment.

**Quyết định:** UNKNOWN/BROKER_UNAVAILABLE; retry có giới hạn rồi chặn production mặc định. Không chuyển timeout thành PASS.

### Tình huống C — provider verification local PASS, Broker publish lỗi

Pact files được pin và test report cho p207 PASS, nhưng Broker trả 503 khi publish result.

**Quyết định:** test local PASS, evidence Broker chưa được xác nhận. Retry publication của cùng result; nếu phải break-glass thì lưu artifact/report và approval, sau đó reconcile.

### Tình huống D — staging PASS, production thiếu deployment records

p208 tương thích với consumer versions ở staging. Production Broker environment không có record cho một consumer thực tế đang chạy.

**Quyết định:** production evidence không đầy đủ. Không dùng staging result thay thế; cập nhật inventory/records và chạy gate đúng environment.

### Tình huống E — Broker down trong hotfix khẩn cấp

Một hotfix cần triển khai để xử lý incident bảo mật. Broker down; có pinned Pact artifacts, provider verification trên đúng artifact, inventory production đáng tin và approval incident.

**Quyết định:** có thể cân nhắc break-glass nếu policy cho phép, với scope/expiry, canary, rollback và hậu kiểm. Ghi deployment ở nguồn audit nội bộ và reconcile Broker khi phục hồi.

### Tình huống F — cached PASS nhưng candidate đã đổi SHA

Cache có PASS cho p209. Build hiện tại là p210 nhưng pipeline vẫn dùng cache theo participant name.

**Quyết định:** cache key sai và evidence không áp dụng. Candidate version thay đổi phải invalidate cache và truy vấn/verify lại.

## 19. Checklist chính sách Broker unavailable và thiếu evidence

- [ ] Pipeline phân biệt INCOMPATIBLE, UNKNOWN/INSUFFICIENT_EVIDENCE và BROKER_UNAVAILABLE.
- [ ] Production mặc định fail-closed khi không thể có compatibility decision đáng tin.
- [ ] Build/unit tests được tách khỏi release compatibility gate.
- [ ] can-i-deploy dùng participant, immutable version và target environment chính xác.
- [ ] Provider/consumer selectors bao phủ các versions cần bảo vệ.
- [ ] 0 Pact/0 interactions được coi là evidence gap nếu không đúng kỳ vọng.
- [ ] 401/403 không retry như lỗi tạm thời.
- [ ] Timeout/5xx/429 có retry giới hạn, backoff và jitter.
- [ ] Pact mismatch không retry vô hạn để tìm kết quả xanh ngẫu nhiên.
- [ ] Local verification PASS được phân biệt với Broker result đã publish.
- [ ] Publish failure được retry/đối soát bằng cùng artifact và version.
- [ ] Cache key bao gồm candidate version, environment và policy context.
- [ ] Cached decision có TTL và invalidation khi candidate/runtime state thay đổi.
- [ ] Stale cache không tự động cho phép production deploy.
- [ ] Break-glass có incident ID, scope, expiry, approval và audit.
- [ ] Break-glass không biến incompatibility đã xác nhận thành UNKNOWN.
- [ ] Evidence thay thế được pin, có integrity và truy vết.
- [ ] Deployment thành công khi Broker down được lưu ở inventory/outbox nội bộ.
- [ ] record-deployment chỉ đồng bộ sau khi rollout thành công.
- [ ] Rollback và undeployment được reconcile theo runtime thực tế.
- [ ] Có reconciliation sau outage cho Pact, verification, webhook và deployment records.
- [ ] Queue retry/dedup xử lý event stale/superseded.
- [ ] CI không bỏ qua lỗi chung để vượt release gate.
- [ ] Mọi ngoại lệ đều có hậu kiểm và xác nhận Broker state đã đồng bộ.

## Kết luận

Khi Pact Broker không truy cập được hoặc thiếu bằng chứng, pipeline cần phân biệt **incompatibility đã xác nhận**, **unknown do evidence chưa đủ** và **lỗi khả dụng của Broker**. FAIL có nghĩa contract bị vi phạm; UNKNOWN có nghĩa chưa thể kết luận; Broker unavailable có nghĩa không lấy được quyết định. Cả UNKNOWN và outage đều không phải PASS.

Với Java/Spring CI/CD, hãy tách build/test khỏi compatibility release gate, dùng retry có giới hạn cho lỗi hạ tầng, pin application versions và Pact artifacts, chỉ dùng cache theo candidate/environment/policy còn fresh, và mặc định fail-closed cho production. Break-glass chỉ phù hợp khi có incident, approval, evidence thay thế, canary, rollback và audit. Sau outage, reconciliation phải publish verification results, đồng bộ deployment/undeployment records và chạy lại can-i-deploy cho candidates còn hiệu lực. Như vậy hệ thống vẫn có đường xử lý sự cố nhưng không đánh đổi tính toàn vẹn của bằng chứng contract testing.

