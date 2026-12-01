# Che dữ liệu trong log, đầu ra bước thực thi và thông báo lỗi

Trong module DEVOPS_INTERNAL_DEVELOPER_PLATFORM, Internal Developer Platform (IDP) giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Để cung cấp trải nghiệm self-service, IDP và các hệ thống tích hợp phải ghi log, lưu đầu ra của từng bước thực thi, thu thập telemetry và gửi thông báo khi có lỗi. Những kênh này rất hữu ích cho debug và audit, nhưng cũng có thể vô tình làm lộ mật khẩu, API token, private key, session cookie, connection string hoặc dữ liệu cá nhân.

Che dữ liệu nhạy cảm cần được thiết kế xuyên suốt từ ứng dụng, adapter, worker, CI/CD, collector đến dashboard và notification. Không nên chờ đến khi log đã được lưu rồi mới chạy một bộ lọc regex để tìm secret. Khi dữ liệu đã xuất hiện trong log, artifact, trace hoặc email, nó có thể được sao chép sang nhiều hệ thống, được giữ trong backup và hiển thị cho người có quyền rộng hơn quyền truy cập secret ban đầu.

Nguyên tắc quan trọng là chỉ ghi những thông tin cần để vận hành và điều tra. Dữ liệu bí mật nên được giữ ngoài log; đầu ra và thông báo chỉ chứa mã lỗi, tên bước, trạng thái, resource reference đã được phép và correlation ID. Khi cần chia sẻ một giá trị để đối chiếu, hãy dùng phương pháp che hoặc định danh an toàn được thiết kế trước, đồng thời kiểm soát quyền đọc và thời hạn lưu.

## Vì sao log và đầu ra thực thi dễ làm lộ bí mật?

Một workflow IDP có thể đi qua nhiều thành phần:

1. Developer gửi request tạo service hoặc resource.
2. Control plane xác thực, kiểm tra policy và tạo operation.
3. Adapter gọi source control, CI/CD, cloud API, Kubernetes hoặc secret manager.
4. Worker chạy script, command, build, test hoặc deployment.
5. Collector thu log, metric, trace và event.
6. Portal hiển thị trạng thái, còn notification gửi thông tin đến người dùng hoặc nhóm vận hành.

Ở mỗi bước, dữ liệu có thể bị ghi lại ngoài ý muốn. Ví dụ:

- HTTP client bật debug và ghi toàn bộ Authorization header.
- Shell bật trace mode và in command cùng biến môi trường đã expand.
- Script in toàn bộ environment để hỗ trợ debug.
- CI task in nội dung file cấu hình hoặc kubeconfig.
- Exception chứa connection string hoặc request body.
- Test thất bại in fixture có email, access token hoặc dữ liệu production.
- Collector nhận một field chứa private key và chuyển tiếp nguyên vẹn.
- Notification chèn nguyên văn lỗi provider trả về, trong đó có URL chứa credential.
- Artifact test report, crash dump hoặc build archive chứa secret dù console log đã được che.

Log thường được gửi đến hệ thống tập trung, có thể được truy vấn bởi nhiều nhóm và giữ lâu hơn secret lease. Đầu ra CI có thể được tải về, đính kèm ticket hoặc lưu trong artifact. Thông báo lỗi có thể xuất hiện trên thiết bị di động, email preview hoặc hệ thống chat. Vì vậy, mỗi kênh đều phải được xem là một nơi lưu trữ dữ liệu có rủi ro.

## Phân loại dữ liệu trước khi ghi

Không thể áp dụng một quy tắc giống nhau cho mọi field. Cần phân loại dữ liệu theo mức độ nhạy cảm và mục đích sử dụng.

| Nhóm dữ liệu | Ví dụ | Cách xử lý mặc định |
| --- | --- | --- |
| Public metadata | Tên runtime công khai, phiên bản sản phẩm được phép công bố | Có thể ghi theo policy |
| Operational metadata | Service ID, operation ID, job status, duration, retry count | Ghi khi cần, tránh gắn thêm dữ liệu nhạy cảm |
| Internal identifiers | Account ID, project ID, namespace, hostname nội bộ | Giới hạn theo audience và quyền đọc |
| Personal data | Email, tên, IP, user ID, địa chỉ hoặc dữ liệu người dùng | Giảm thiểu, pseudonymize hoặc redact theo mục đích |
| Confidential business data | Tên khách hàng, order ID, payload nghiệp vụ, giá hoặc dữ liệu nội bộ | Không ghi raw payload nếu không có nhu cầu và policy |
| Authentication secret | Password, API key, bearer token, refresh token, session cookie | Không ghi; redact trước khi dữ liệu rời nguồn |
| Cryptographic secret | Private key, signing key, seed, recovery code | Không ghi; nếu bị lộ phải xử lý như sự cố credential |
| Secret reference | Secret path, key name, lease ID | Chỉ ghi nếu cần và không làm lộ cấu trúc nhạy cảm |
| Certificate metadata | Issuer, serial, expiry, fingerprint, subject | Có thể ghi có kiểm soát; xem xét tính nhạy cảm của hostname và danh tính |
| Certificate private material | PEM private key, PKCS#12/PFX, keystore password | Không ghi hoặc đính kèm vào log/artifact |

Một public certificate không chứa private key, nhưng metadata của nó vẫn có thể tiết lộ hostname, internal service name hoặc kiến trúc. Cần phân biệt certificate chain công khai với private key, keystore password và file bundle chứa cả hai.

Phân loại nên được thể hiện trong schema và logging contract. Nếu một field được đánh dấu secret, logger phải từ chối hoặc che field đó dù developer vô tình truyền vào. Nếu không biết classification của payload, không nên ghi toàn bộ object bằng cách serialize tùy tiện.

## Các kênh phải được bảo vệ

Redaction policy cần áp dụng cho mọi đầu ra có thể lưu hoặc chia sẻ:

| Kênh | Rủi ro thường gặp | Biện pháp |
| --- | --- | --- |
| Application log | Header, payload, environment, exception | Structured logging, allowlist field, source-side redaction |
| Adapter log | Provider request/response, SDK debug | Sanitized request summary, header/body filtering |
| CI/CD console | Shell trace, command, test output | Tắt debug nhạy cảm, mask secret, kiểm soát command output |
| Step output | Output variable, generated file, summary | Schema allowlist, secret-aware output contract |
| Build/test artifact | JUnit XML, coverage, bundle, crash dump | Scan trước publish, giới hạn quyền và retention |
| Exception/error response | Stack, URL, SQL, request body | Error code ổn định, sanitized message |
| Trace/span attributes | URL, baggage, header, exception event | Attribute allowlist, processor redaction |
| Notification | Error text, link, preview, recipient list | Short summary, safe link, audience-specific detail |
| Audit log | Actor, resource, action và credential metadata | Chỉ ghi metadata cần thiết, tuyệt đối không ghi secret value |
| Support bundle | Config, diagnostic dump, environment | Explicit collection scope, scan, approval và expiry |

Che console log không bảo đảm artifact hoặc trace đã sạch. Mỗi kênh cần kiểm soát riêng và có kiểm tra trước khi xuất dữ liệu khỏi trust boundary.

## Nguyên tắc thiết kế: tránh ghi secret ngay từ nguồn

Biện pháp hiệu quả nhất là không đưa secret vào nội dung log. Redaction là lớp phòng thủ bổ sung, không phải lý do để cho phép ứng dụng ghi mọi thứ.

Nên áp dụng:

- Không log password, token, cookie, private key, secret value hoặc full connection string.
- Không serialize nguyên request/response object nếu không biết toàn bộ field.
- Dùng structured logging với danh sách field được phép.
- Tạo logging helper dùng chung để chuẩn hóa classification và redaction.
- Dùng error code và correlation ID thay vì đưa raw provider error ra client.
- Tắt HTTP wire logging hoặc SDK debug ở production trừ khi có quy trình hỗ trợ được kiểm soát.
- Không in environment variables, process arguments hoặc toàn bộ config.
- Không đưa secret vào command line nếu hệ điều hành có thể hiển thị command trong process list hoặc log.
- Không lưu secret trong output variable, build metadata, test report hoặc artifact.
- Không dùng dữ liệu production thật trong fixture/test snapshot nếu không có cơ chế bảo vệ phù hợp.

Ví dụ log an toàn:

~~~json
{
  "timestamp": "2026-12-01T04:20:00Z",
  "level": "ERROR",
  "serviceId": "svc-7f31",
  "operationId": "op-82d1",
  "adapter": "cloud-provisioner",
  "step": "create-database",
  "errorCode": "PROVIDER_AUTH_FAILED",
  "providerStatus": 401,
  "retryable": false,
  "credentialReference": "secret-ref-91"
}
~~~

Ví dụ này ghi lại service, operation, adapter, bước lỗi, mã lỗi và reference đã được phép. Nó không chứa token, secret path chi tiết hoặc response body của provider.

Ví dụ không an toàn:

~~~json
{
  "message": "Request failed",
  "authorization": "Bearer eyJhbGciOi...",
  "databaseUrl": "postgres://user:password@db.internal/app",
  "requestBody": {
    "clientSecret": "actual-secret-value"
  }
}
~~~

Không nên dựa vào việc backend sẽ tự che các field trong ví dụ không an toàn. Giá trị đã được ghi vào log source có thể tồn tại ở stdout, container runtime, sidecar hoặc file trước khi đến backend.

## Redaction, masking, tokenization và pseudonymization

Các kỹ thuật có mục tiêu khác nhau:

| Kỹ thuật | Cách hoạt động | Khi phù hợp | Giới hạn |
| --- | --- | --- | --- |
| Redaction | Loại bỏ giá trị nhạy cảm và thay bằng dấu hiệu cố định | Secret không cần xuất hiện ở đầu ra | Không thể khôi phục giá trị từ log |
| Masking | Hiển thị một phần hoặc thay ký tự, ví dụ ****1234 | Người vận hành cần nhận diện bản ghi hoặc account | Phần còn lại có thể vẫn nhạy cảm; không phù hợp cho token |
| Tokenization | Thay giá trị bằng token tham chiếu, mapping giữ ở nơi riêng | Cần liên kết bản ghi mà không lộ dữ liệu gốc | Token service và mapping phải được bảo vệ |
| Pseudonymization | Thay identifier bằng mã giả ổn định | Phân tích xu hướng theo user/resource mà không cần danh tính thật | Vẫn có thể tái nhận diện nếu có dữ liệu bổ trợ |
| Hashing | Tạo digest từ giá trị | Kiểm tra trùng lặp trong một số trường hợp | Hash thường có thể bị dò từ giá trị entropy thấp |
| HMAC | Tạo digest có khóa bí mật | Correlation ổn định mà không công bố giá trị gốc | Khóa HMAC phải được bảo vệ và xoay vòng |

Với credential như password, bearer token, private key hoặc session cookie, lựa chọn mặc định là không ghi giá trị. Không dùng masking vài ký tự cuối cho token truy cập; một phần token vẫn có thể hữu ích cho kẻ tấn công hoặc cho phép ghép nối với dữ liệu khác.

Nếu cần correlation cho email hoặc user ID, có thể dùng tokenization hoặc HMAC với key quản lý riêng. Không dùng plain hash cho email, số điện thoại hoặc identifier có không gian giá trị nhỏ vì có thể dò ngược bằng dictionary.

## Redaction theo cấu trúc và theo schema

Regex có thể phát hiện một số mẫu phổ biến nhưng không đủ để bảo vệ mọi dữ liệu. Secret có thể được encode, escape, chia thành nhiều dòng, đổi tên field hoặc xuất hiện trong URL, YAML, JSON, shell command và stack trace.

Ưu tiên xử lý theo cấu trúc:

1. Xác định schema của log/event/output.
2. Đánh dấu field nhạy cảm trong schema.
3. Chỉ cho phép ghi field cần thiết.
4. Áp dụng redaction theo field type trước serialization.
5. Kiểm tra output sau serialization để phát hiện mẫu bất thường.
6. Nếu payload không parse được hoặc schema không rõ, loại bỏ/quarantine phần nội dung không an toàn và ghi metadata về lỗi redaction.

Ví dụ schema:

~~~yaml
logging:
  event: adapter.request.completed
  fields:
    serviceId:
      classification: internal
      action: allow
    operationId:
      classification: operational
      action: allow
    providerStatus:
      classification: operational
      action: allow
    authorization:
      classification: secret
      action: drop
    connectionString:
      classification: secret
      action: drop
    customerEmail:
      classification: personal
      action: tokenize
~~~

Đây là schema minh họa. Cần thống nhất cách xử lý khi field bị thiếu classification. Với log application, default nên là deny/drop đối với object không nằm trong allowlist. Không nên tự động cho phép field mới chỉ vì schema của ứng dụng vừa mở rộng.

### Redaction theo tên field

Một danh sách field nhạy cảm có thể bao gồm:

- password, passwd, secret, client_secret.
- access_token, refresh_token, id_token, bearer, authorization.
- cookie, set-cookie, session, session_id.
- api_key, private_key, signing_key, encryption_key.
- connection_string, database_url, jdbc_url.
- kubeconfig, credential, recovery_code.
- certificate_password, keystore_password.

Tên field có thể khác nhau giữa provider. Cần map alias và schema cụ thể; không coi danh sách tên này là đầy đủ. Một field tên config hoặc value vẫn có thể chứa secret.

### Redaction theo nội dung

Content scanner có thể tìm các mẫu như:

- Authorization header và bearer token.
- PEM private key block.
- Cloud access key hoặc token có format đặc trưng.
- URL có user/password trong authority hoặc query parameter.
- Cookie/session token.
- Credential trong YAML/JSON key-value.
- Secret được phát hiện bởi entropy hoặc provider-specific scanner.

Content scanner cần chạy trên dữ liệu đã chuẩn hóa nhưng không nên thay thế schema-aware logging. Entropy cao có thể là ID ngẫu nhiên hợp lệ; token có thể không có entropy pattern rõ; regex có thể bỏ sót dữ liệu đã encode.

## Xử lý encoding và dữ liệu bị chia nhỏ

Một secret có thể xuất hiện ở nhiều dạng:

- URL encoding hoặc percent encoding.
- JSON escaping.
- Base64 hoặc base64url.
- Unicode normalization.
- PEM nhiều dòng.
- Chuỗi bị chia giữa hai chunk log.
- Header bị nối với dấu xuống dòng.
- Secret bị cắt bớt hoặc có prefix/suffix.

Redaction cần xác định vị trí áp dụng. Nếu logger chia output thành nhiều chunk trước khi redaction, một token bị chia đôi có thể không khớp với pattern. Nếu pipeline nhận streaming output, cần buffer có giới hạn hoặc giữ overlap đủ để phát hiện mẫu qua ranh giới chunk; phải cân bằng memory và latency.

Không nên giải mã mọi nội dung một cách mù quáng vì có thể làm hỏng payload hoặc tạo thêm bản sao nhạy cảm. Hãy chuẩn hóa có kiểm soát theo content type và schema. Nếu không thể xác định encoding, không ghi raw payload; ghi error code và kích thước/loại nội dung nếu metadata đó được phép.

## Bảo vệ application log

Logger trong ứng dụng nên cung cấp API có cấu trúc và policy mặc định an toàn. Một event nên chứa:

- Timestamp.
- Level.
- Service ID, environment và version.
- Operation/request/trace ID.
- Event name và error code.
- Resource reference đã được phân loại.
- Duration, retry count hoặc provider status khi cần.

Không ghi:

- Full request hoặc response body mặc định.
- Authorization, Cookie, Set-Cookie và các header credential.
- Password, API key, private key hoặc secret value.
- Connection string đầy đủ.
- Dữ liệu cá nhân hoặc payload nghiệp vụ không cần thiết.
- Local variable dump hoặc object graph khi exception.

Ví dụ pseudo-code:

~~~typescript
logger.error("adapter.operation.failed", {
  serviceId: context.serviceId,
  operationId: context.operationId,
  adapterId: adapter.id,
  action: "database.create",
  errorCode: normalizeProviderError(error),
  providerStatus: safeStatus(error),
  retryable: classifyRetry(error)
});
~~~

Hàm normalizeProviderError chỉ nên trả mã lỗi đã chuẩn hóa và thông tin an toàn. Không đưa error.message nguyên gốc vào log nếu SDK/provider có thể chèn URL, header hoặc body. Khi cần điều tra sâu, có thể lưu diagnostic detail đã được lọc trong hệ thống hạn chế quyền và thời hạn ngắn.

## Bảo vệ đầu ra của CI/CD và từng execution step

CI/CD step output có thể được xử lý như biến đầu vào cho step tiếp theo. Vì vậy, secret trong output có thể lan truyền qua workflow, artifact và deployment metadata.

Các nguyên tắc:

- Không in secret ra stdout/stderr để mong CI engine tự mask.
- Dùng secret store hoặc protected variable của CI/CD system.
- Truyền secret trực tiếp qua secure file descriptor, mounted file hoặc secret injection mechanism được hỗ trợ.
- Không đưa secret vào command-line argument nếu có thể tránh; argument có thể xuất hiện trong process list, audit hoặc diagnostic dump.
- Không bật shell xtrace khi command có thể mở rộng secret.
- Không chạy lệnh dump toàn bộ environment trong job có credential.
- Dùng output schema allowlist cho step outputs.
- Không cho step ghi secret vào build metadata, artifact name, annotation hoặc cache key.
- Tách runner theo trust level; mã pull request không tin cậy không nhận secret deploy.
- Mask secret theo cơ chế của CI engine nhưng vẫn tránh in secret ngay từ đầu.

Ví dụ script không an toàn:

~~~bash
set -x
echo "Deploying with token: $DEPLOY_TOKEN"
env
curl -H "Authorization: Bearer $DEPLOY_TOKEN" "$DEPLOY_URL"
~~~

Shell trace có thể in command sau khi biến được expand. Lệnh env có thể in toàn bộ credential. HTTP client debug cũng có thể ghi header. Tắt xtrace quanh đoạn nhạy cảm vẫn chưa đủ nếu command hoặc tool tự log request.

Ví dụ an toàn hơn:

~~~bash
set +x
if [ -z "$DEPLOY_TARGET" ]; then
  echo "ERROR_CODE=DEPLOY_TARGET_MISSING" >&2
  exit 1
fi
deploy-client --credential-source workload-identity --target "$DEPLOY_TARGET"
status=$?
if [ "$status" -ne 0 ]; then
  echo "ERROR_CODE=DEPLOY_FAILED" >&2
  exit "$status"
fi
echo "DEPLOY_STATUS=SUCCEEDED"
~~~

Đoạn minh họa không đọc token từ biến môi trường hoặc in token. Client lấy credential qua workload identity; log chỉ ghi mã lỗi và trạng thái. Cần kiểm tra deploy-client không tự bật verbose request logging và không đưa credential vào exception.

### Output variable và step summary

Một số CI engine cho phép step xuất biến cho step sau, ghi summary hoặc upload report. Cần phân biệt:

- **Secret channel:** cơ chế được CI engine bảo vệ để truyền credential.
- **Step output:** dữ liệu không bí mật để điều khiển workflow.
- **Artifact:** file được lưu và tải về.
- **Summary:** nội dung hiển thị cho người xem pipeline.
- **Log:** bản ghi console có thể được index và tìm kiếm.

Không dùng step output hoặc summary làm secret channel. Nếu một output cần chứa credential, hãy xem lại thiết kế và chuyển sang secret manager hoặc protected environment. Trước khi upload artifact, scan file cấu hình, test report, coverage report và generated manifest.

## Bảo vệ exception và error message

Exception hữu ích cho developer nhưng có thể chứa dữ liệu nhạy cảm trong:

- Message của HTTP/SDK client.
- URL với username/password hoặc token trong query.
- SQL statement có literal value.
- Request/response body.
- Stack trace chứa object representation.
- Environment variable hoặc config dump.
- File path và hostname nội bộ.
- Certificate parsing error chứa PEM input.

Nên chuyển lỗi kỹ thuật thành một error contract ổn định:

~~~json
{
  "error": {
    "code": "RESOURCE_PROVISION_FAILED",
    "message": "Không thể tạo tài nguyên theo yêu cầu.",
    "correlationId": "op-82d1",
    "retryable": false,
    "supportReference": "incident-ref-104"
  }
}
~~~

Người dùng nhận được thông tin đủ để tra cứu operation và biết bước tiếp theo. Portal không trả stack trace, provider response body hoặc credential. Nội bộ có thể lưu sanitized diagnostic event với error class, provider status, component version và correlation ID.

### Phân biệt lỗi có thể hiển thị và lỗi nội bộ

| Thông tin | Hiển thị cho developer | Log nội bộ |
| --- | --- | --- |
| Error code | Có | Có |
| Correlation ID | Có | Có |
| Bước thất bại | Có | Có |
| Provider HTTP status | Khi phù hợp | Có |
| Retryable flag | Có | Có |
| Stack trace đầy đủ | Không mặc định | Chỉ khi đã lọc và giới hạn quyền |
| Request/response body | Không | Không mặc định; chỉ diagnostic capture được phê duyệt |
| Authorization header | Không | Không bao giờ |
| Secret value/private key | Không | Không bao giờ |
| Internal endpoint/path | Tùy policy | Có thể ghi ở mức hạn chế nếu cần |

Không nên đưa exception nguyên bản vào notification chỉ vì log nội bộ đã có. Notification thường có audience rộng hơn và có thể được forward.

## Bảo vệ trace, metric và telemetry attributes

Secret có thể xuất hiện trong OpenTelemetry span attributes, baggage, event và exception stack. Ví dụ:

- URL có query parameter chứa token.
- HTTP header được capture tự động.
- Database statement có literal parameter.
- Baggage chứa user data hoặc session identifier.
- Span event ghi nguyên request body.
- Exception event lưu message có credential.

Nên:

- Chỉ capture các header được allowlist.
- Loại bỏ Authorization, Cookie, Set-Cookie và header nội bộ nhạy cảm.
- Loại bỏ hoặc chuẩn hóa query parameter nhạy cảm.
- Không ghi SQL bind parameter có dữ liệu cá nhân hoặc secret.
- Dùng attribute schema và data classification.
- Redact ở instrumentation trước khi export, sau đó có collector processor làm lớp bảo vệ bổ sung.
- Giới hạn quyền truy vấn trace và thời gian retention.
- Không đặt secret trong baggage hoặc span name.

Metric label cũng cần tránh dữ liệu cá nhân và secret. Label có cardinality cao có thể làm tăng chi phí và để lộ identifier. Dùng service ID hoặc mã giả có kiểm soát thay vì email hoặc token.

## Bảo vệ certificate và private key trong chẩn đoán

Certificate lifecycle thường tạo ra log và lỗi dễ làm lộ material:

- PEM certificate chain.
- PEM private key.
- PKCS#12/PFX bundle.
- Keystore hoặc truststore.
- Keystore password.
- CSR chứa subject và metadata nội bộ.
- Kubeconfig hoặc TLS client config.

Certificate công khai có thể cần được kiểm tra, nhưng private key và password phải luôn được xem là secret. Khi certificate parse, rotate hoặc renew thất bại, log nên chứa:

- Certificate reference hoặc managed resource ID.
- Serial number hoặc fingerprint nếu policy cho phép.
- Issuer và expiry.
- Loại lỗi như invalid chain, expired, hostname mismatch hoặc key mismatch.
- Operation ID và provider status.

Không ghi PEM private key, PFX bytes, keystore content hoặc secret password vào log để “giúp debug”. Nếu cần kiểm tra certificate, dùng công cụ chỉ xuất metadata công khai và tránh in key material. Kubeconfig có thể chứa bearer token hoặc client key; không đưa toàn bộ file vào support bundle.

## Redaction ở nhiều lớp

Không có một lớp duy nhất bảo vệ được mọi kênh. Có thể triển khai theo các lớp:

~~~mermaid
flowchart TB
    A[Application / Adapter] --> B[Structured logger and safe error mapper]
    B --> C[CI step output and artifact gate]
    C --> D[Collector redaction and validation]
    D --> E[Log / Trace / Event backend]
    E --> F[Dashboard and query access]
    F --> G[Notification sanitizer]
    A -. source-side secret prevention .-> H[Secret manager / workload identity]
    H -. reference only .-> A
    D -. detection and quarantine .-> I[Security review queue]
~~~

### Lớp nguồn

Ứng dụng và adapter không log secret. Logger dùng schema allowlist, error mapper và field classification. Đây là lớp quan trọng nhất vì secret không được tạo bản sao ở stdout hoặc file.

### Lớp workflow

CI/CD mask secret theo cơ chế provider, kiểm soát shell trace, output variable, artifact và test report. Runner không tin cậy không được nhận credential nhạy cảm. Job chỉ xuất dữ liệu theo output contract.

### Lớp collector

Collector có thể lọc header, attribute hoặc field theo policy; phát hiện mẫu secret và loại bỏ/quarantine record. Lớp này giảm nguy cơ khi ứng dụng cấu hình sai, nhưng không được xem là bảo đảm duy nhất.

### Lớp backend và truy cập

Backend phân quyền theo service/team/environment, mã hóa dữ liệu, giới hạn retention và audit truy cập. Dashboard không hiển thị raw payload cho người không cần. Export/download cần quyền riêng.

### Lớp notification

Notification sanitizer chỉ nhận error summary đã chuẩn hóa. Nó loại bỏ raw exception, query string nhạy cảm, stack trace và payload. Link dẫn đến portal có xác thực; không nhúng log đầy đủ vào email hoặc chat preview.

## Xử lý khi phát hiện secret trong log

Khi scanner phát hiện credential, cần xem đây là một sự cố tiềm ẩn chứ không chỉ là một warning formatting.

Quy trình phản ứng:

1. Xác định secret type, source, service, environment và khoảng thời gian bị lộ.
2. Hạn chế quyền truy cập log/artifact/notification có liên quan.
3. Đánh giá secret còn hiệu lực hay không và phạm vi quyền của nó.
4. Revoke hoặc rotate credential; thu hồi session/lease liên quan khi cần.
5. Tìm bản sao trong console output, collector buffer, backend, artifact, cache, ticket và notification.
6. Xóa hoặc quarantine dữ liệu theo khả năng và policy retention; kiểm tra backup và bản export.
7. Kiểm tra audit để xác định ai hoặc hệ thống nào đã truy cập bản ghi.
8. Sửa nguồn phát, redaction rule hoặc output contract gây rò rỉ.
9. Thêm regression test để ngăn tái diễn.
10. Ghi incident record với loại dữ liệu, impact, action và bằng chứng xử lý.

Xóa dòng log khỏi dashboard không làm credential mất hiệu lực. Nếu token hoặc private key đã được lưu ở một nơi có thể truy cập, phải đánh giá và rotate/revoke theo loại credential. Việc xóa dữ liệu khỏi backend có thể không loại bỏ bản sao trong backup, archive, email hoặc cache.

## Kiểm thử redaction

Redaction cần được kiểm thử như một phần của logging contract và CI pipeline. Không chỉ kiểm tra một chuỗi token đơn giản.

Test case nên bao gồm:

- Secret nằm trong field có tên rõ ràng.
- Secret nằm trong nested object hoặc array.
- Header Authorization, Cookie và Set-Cookie.
- URL có credential trong userinfo hoặc query.
- PEM private key nhiều dòng.
- Token ở dạng URL-encoded, JSON-escaped hoặc base64 khi policy yêu cầu phát hiện.
- Secret bị chia giữa hai chunk output.
- Exception message và nested cause chứa credential.
- Test report, artifact metadata và support bundle.
- Notification preview và error summary.
- Field mới không có classification.
- Secret scanner gặp false positive để xác minh luồng quarantine/review.

Ví dụ test theo nguyên tắc:

~~~typescript
const event = {
  serviceId: "svc-7f31",
  operationId: "op-82d1",
  authorization: "Bearer test-secret-value",
  customerEmail: "person@example.test",
  result: "failed"
};

const safe = sanitizeLogEvent(event);

expect(JSON.stringify(safe)).not.toContain("test-secret-value");
expect(JSON.stringify(safe)).not.toContain("person@example.test");
expect(safe.serviceId).toBe("svc-7f31");
expect(safe.operationId).toBe("op-82d1");
~~~

Đây là pseudo-test. Implementation cần xác định rõ customerEmail được tokenize, redact hay drop theo policy. Test cũng cần kiểm tra không chỉ chuỗi JSON cuối mà cả stdout/stderr, exception, artifact và telemetry exporter.

### Canary secret cho kiểm tra pipeline

Có thể dùng một giá trị canary không có quyền truy cập thật để kiểm tra xem secret có lọt qua log pipeline hay không. Canary cần được tạo riêng cho môi trường test, nhận diện rõ, không dùng lại ở production và không giống credential hợp lệ đang hoạt động. Nếu canary xuất hiện ở backend, test phải thất bại và chỉ ra chặng gây rò rỉ.

Không dùng một secret thật làm canary. Không đưa canary vào notification công khai; dùng giá trị test không nhạy cảm và có kế hoạch dọn dữ liệu sau kiểm tra.

## Quản lý false positive và khả năng điều tra

Redaction quá rộng có thể làm mất dữ liệu cần thiết để chẩn đoán. Ví dụ, che toàn bộ provider status hoặc operation ID khiến đội vận hành không xác định được lỗi. Vì vậy:

- Chỉ che field hoặc pattern có nguy cơ, không xóa toàn bộ event.
- Giữ error code, status, duration, retry count và correlation ID.
- Dùng tokenization/HMAC cho identifier cần liên kết xuyên log.
- Ghi reason code khi field bị drop hoặc redact.
- Định nghĩa ngoại lệ theo field và data classification, có owner và expiry.
- Không tạo allowlist theo kiểu “bỏ qua redaction cho service này”.
- Đo tỷ lệ record bị redacted, dropped, quarantined và false positive.

Nếu cần truy cập diagnostic data thô trong một sự cố, dùng workflow break-glass hoặc support bundle được phê duyệt, giới hạn thời gian và người xem. Không nới redaction toàn hệ thống chỉ để debug một service.

## Quyền truy cập, retention và data residency

Sau khi redaction, log vẫn có thể chứa dữ liệu nội bộ hoặc dữ liệu cá nhân. Cần:

- Phân quyền theo service, team, environment và data classification.
- Tách quyền query, export, delete và quản trị retention.
- Dùng MFA/step-up cho truy cập production diagnostic data nhạy cảm.
- Mã hóa khi truyền và lưu.
- Đặt retention riêng cho application log, audit, trace và artifact.
- Xác định vùng lưu trữ và yêu cầu residency.
- Audit truy vấn, export và chia sẻ dữ liệu.
- Xóa hoặc ẩn dữ liệu theo quy trình privacy/retention được tổ chức phê duyệt.
- Không dùng notification làm nơi lưu lịch sử lỗi chi tiết.

Audit cần ghi ai truy cập log nào, khi nào và theo phạm vi nào, nhưng không ghi secret value vào chính audit event. Metadata audit cũng cần retention và access policy.

## Ví dụ end-to-end: pipeline triển khai bị lỗi xác thực

Developer yêu cầu triển khai order-api lên staging. IDP tạo operation op-82d1 và CI/CD adapter trigger pipeline. Deployment step lấy credential qua workload identity. Provider trả lỗi 401 do role binding chưa được cấu hình đúng.

Một implementation không an toàn bật shell trace, in environment và ghi HTTP debug. Token xuất hiện trong console log, support bundle và notification. Khi đó credential có thể đã bị sao chép ra nhiều nơi.

Implementation an toàn thực hiện:

1. Không in environment hoặc command đã expand credential.
2. Adapter dùng workload identity để lấy token ngắn hạn.
3. HTTP client không log Authorization header hoặc request body.
4. Error mapper chuyển lỗi provider thành DEPLOY_CREDENTIAL_REJECTED.
5. Log ghi service ID, operation ID, adapter, provider status 401 và correlation ID.
6. Notification chỉ ghi bước deploy thất bại và link đến operation page.
7. Portal hiển thị hướng dẫn kiểm tra role binding, không hiển thị raw response.
8. Nếu secret scanner phát hiện canary hoặc credential pattern, pipeline quarantine output và phát cảnh báo bảo mật.

~~~mermaid
sequenceDiagram
    participant D as Developer
    participant I as IDP
    participant A as Deployment Adapter
    participant W as Workload Identity
    participant P as Provider API
    participant L as Sanitized Logger
    participant N as Notification
    D->>I: Request staging deployment
    I->>A: Operation op-82d1
    A->>W: Exchange workload assertion
    W-->>A: Short-lived credential
    A->>P: Deploy request
    P-->>A: 401 credential rejected
    A->>L: Error code + status + correlation ID
    L-->>I: Sanitized operation event
    I->>N: Safe failure summary + portal link
    N-->>D: Deployment failed; inspect operation
~~~

Developer có đủ thông tin để xác định operation và bước lỗi. Người có quyền phù hợp có thể mở portal để xem diagnostic detail đã được lọc; credential không xuất hiện trong console hoặc notification.

## Đo chất lượng bảo vệ dữ liệu

Đội platform, security và application owner có thể theo dõi:

| Chỉ số | Ý nghĩa |
| --- | --- |
| Secret leakage findings | Số lần scanner phát hiện secret trong log/output/artifact |
| Confirmed exposure count | Số sự cố đã xác nhận có credential hoặc dữ liệu nhạy cảm bị lưu |
| Redaction coverage | Tỷ lệ kênh và event type đi qua policy redaction |
| Unclassified field rate | Tỷ lệ field chưa có data classification |
| Output quarantine rate | Tỷ lệ output bị giữ lại do vi phạm policy |
| Secret rotation/revocation time | Thời gian từ phát hiện đến vô hiệu hóa credential |
| Notification sanitization coverage | Tỷ lệ notification dùng error summary an toàn |
| Artifact scan coverage | Tỷ lệ artifact/test report được scan trước khi publish |
| False positive rate | Tỷ lệ cảnh báo redaction không phải dữ liệu nhạy cảm |
| Diagnostic usefulness | Tỷ lệ incident có đủ error code, correlation và metadata để điều tra |
| Unauthorized log access | Số lần truy cập/query/export bị từ chối hoặc bất thường |
| Retention policy compliance | Tỷ lệ dữ liệu được xóa/ẩn đúng thời hạn |

Không nên chỉ đo số secret scanner finding giảm. Nếu scanner bị tắt hoặc không còn nhận dữ liệu, số finding cũng có thể giảm. Cần đo coverage của scanner, test canary, số kênh được bảo vệ và khả năng debug còn lại.

## Các lỗi thiết kế thường gặp

- **Tin vào mask của CI engine:** secret đã có thể được ghi vào file hoặc artifact trước khi mask.
- **Chỉ dùng regex:** bỏ sót nested field, encoding, PEM nhiều dòng hoặc secret chia chunk.
- **Log toàn bộ object:** schema mới có thể thêm secret field mà logger không biết.
- **Bật shell xtrace:** command sau khi expand có thể chứa token.
- **Dump environment:** lộ mọi protected variable được inject vào job.
- **Đưa token vào command-line:** xuất hiện trong process list hoặc diagnostic.
- **Ghi exception nguyên bản:** URL, SQL, body hoặc header có thể chứa secret.
- **Che mọi thứ:** mất correlation ID và error code cần để điều tra.
- **Chỉ redaction ở backend:** secret đã đi qua stdout, collector buffer và file tạm.
- **Bỏ qua artifact và support bundle:** console sạch nhưng report hoặc archive vẫn có credential.
- **Gửi raw exception qua notification:** nội dung bị forward đến audience rộng.
- **Coi public certificate và private key như nhau:** có thể làm lộ key material hoặc che mất metadata cần thiết.
- **Không có quy trình rotate/revoke:** xóa log nhưng credential vẫn còn hiệu lực.
- **Không kiểm thử output đa kênh:** chỉ test logger mà bỏ trace, notification và artifact.
- **Không quản lý false positive:** developer tắt redaction để khôi phục khả năng debug.

## Lộ trình triển khai

1. **Inventory kênh đầu ra:** application log, adapter log, CI console, step output, artifact, trace, error response, notification và support bundle.
2. **Phân loại dữ liệu:** secret, private key, personal data, confidential business data, internal metadata và public metadata.
3. **Định nghĩa logging/output contract:** field allowlist, classification, action và retention.
4. **Chuẩn hóa logger và error mapper:** loại bỏ raw request/response, secret và exception chưa lọc.
5. **Bảo vệ CI/CD:** tắt debug nhạy cảm, shell trace, environment dump; dùng secret channel và workload identity.
6. **Bổ sung collector policy:** lọc field, phát hiện secret, quarantine và telemetry về redaction.
7. **Bảo vệ artifact và notification:** scan trước publish, summary an toàn và link có xác thực.
8. **Thiết lập incident response:** revoke/rotate, tìm bản sao, hạn chế truy cập và ghi nhận xử lý.
9. **Viết regression test:** nested object, encoding, multiline, chunk boundary, exception, trace và notification.
10. **Đo coverage và diagnostic usefulness:** theo dõi false positive, leakage finding và thời gian khắc phục.
11. **Mở rộng qua Golden Path:** template ứng dụng và adapter mới kế thừa logger, policy và test chuẩn.

Nên bắt đầu với các workflow có quyền cao như cloud provisioning, deployment production, secret rotation và certificate renewal. Khi các kênh này được bảo vệ, đưa policy vào template để service mới mặc định có logging an toàn.

## Checklist đánh giá

1. Có inventory đầy đủ application log, adapter log, CI output, artifact, trace, error và notification không?
2. Dữ liệu có classification và owner rõ ràng không?
3. Logger có dùng schema allowlist và drop field secret không?
4. Có cấm log password, token, cookie, private key và connection string không?
5. Có phân biệt certificate public metadata với private key/keystore material không?
6. Shell trace, verbose HTTP debug và environment dump có bị kiểm soát không?
7. Secret có được truyền qua secret channel/workload identity thay vì output hoặc command line không?
8. Exception có được chuẩn hóa thành error code và correlation ID không?
9. Trace header, baggage, URL query và SQL parameter có được lọc không?
10. Collector có redaction, detection và quarantine như lớp bổ sung không?
11. Artifact, test report, cache và support bundle có được scan trước khi chia sẻ không?
12. Notification chỉ chứa summary an toàn và link có xác thực không?
13. Redaction có xử lý encoding, multiline và chunk boundary không?
14. Có test canary và regression test cho từng kênh không?
15. Khi phát hiện secret, có quy trình revoke/rotate và tìm bản sao không?
16. Log có access control, retention, encryption và audit phù hợp không?
17. Có đo redaction coverage, false positive và diagnostic usefulness không?

## Kết luận

Che dữ liệu trong log, đầu ra bước thực thi và thông báo lỗi là một phần của thiết kế bảo mật IDP. Ứng dụng và adapter cần tránh ghi secret ngay từ nguồn; logger và workflow dùng schema allowlist; CI/CD kiểm soát shell trace, output variable và artifact; collector cung cấp lớp redaction bổ sung; backend, dashboard và notification áp dụng access control, retention và sanitization riêng.

Credential, private key và secret value không nên xuất hiện trong log hoặc notification. Khi cần điều tra, hãy giữ error code, correlation ID, provider status, resource reference đã được phép và diagnostic detail đã lọc. Khi phát hiện lộ lọt, cần revoke/rotate credential, tìm các bản sao và sửa nguồn gây rò rỉ. Một hệ thống có redaction tốt vừa bảo vệ bí mật vừa giữ đủ bằng chứng an toàn để developer và đội vận hành xử lý sự cố.
