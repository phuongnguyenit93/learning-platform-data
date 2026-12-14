# Lọc và che dữ liệu nhạy cảm trước khi lưu hoặc chuyển tiếp

Pipeline CI/CD tạo ra nhiều dữ liệu trong suốt quá trình checkout source, chạy build script, truy cập dependency registry, lấy secret, scan, ký artifact và triển khai. Log, trace, report, event, cache metadata và notification có thể vô tình chứa access token, private key, password, URL có credential, source snippet, dữ liệu khách hàng hoặc thông tin hạ tầng nội bộ. Khi dữ liệu đã được gửi tới log collector, queue, SIEM, chat hoặc kho artifact, việc thu hồi thường khó hơn nhiều so với ngăn dữ liệu xuất hiện ngay từ đầu.

Trong `DEVSECOPS_PIPELINE_SECURITY`, lọc và che dữ liệu nhạy cảm là một phần của thiết kế pipeline, không phải thao tác làm sạch sau cùng. Cần giảm dữ liệu được tạo ra, phân loại ngay tại producer, lọc trước khi ghi hoặc chuyển tiếp, giữ raw evidence trong vùng hạn chế nếu có lý do hợp lệ, và kiểm soát mọi bản sao/derivative. Mỗi sink phải nhận đúng mức dữ liệu mà nó cần: developer có thể cần thông báo finding đã được redact; incident responder có thể cần raw evidence trong vault; hệ thống metrics chỉ cần số liệu tổng hợp.

Che dữ liệu không thay thế việc thu hồi credential bị lộ. Nếu token đã xuất hiện trong log hoặc artifact, phải đánh giá khả năng sử dụng, revoke/rotate theo quy trình và điều tra các lần truy cập. Redaction chỉ giảm khả năng tiếp tục phơi lộ và hạn chế người xem tiếp cận giá trị nhạy cảm.

## 1. Xác định dữ liệu cần lọc

Phạm vi dữ liệu nhạy cảm rộng hơn secret scanner thường nhận diện. Một giá trị có thể không phải credential nhưng vẫn tiết lộ topology, tài sản, source code hoặc thông tin cá nhân.

| Nhóm | Ví dụ | Cách xử lý thông thường |
|---|---|---|
| Credential | Bearer token, PAT, API key, password, cookie, session ID | Không ghi; redact toàn bộ giá trị; revoke nếu đã lộ |
| Cryptographic material | Private key, seed, certificate bundle có private key | Không đưa vào log; giữ trong secret/key manager; xử lý incident nếu lộ |
| Connection data | URL có username/password, connection string, DSN | Parse và loại userinfo/secret parameter; giữ hostname nếu được phép |
| Cloud/workload identity | Temporary credential, OIDC token, signed request | Không ghi token; chỉ lưu issuer/audience/subject/session reference cần thiết |
| Source content | Code snippet, diff, config, IaC fragment | Giảm context, kiểm tra quyền và phân loại trước khi lưu/chia sẻ |
| File path | Workspace path, home directory, secret mount, absolute path | Chuẩn hóa thành repository-relative path khi đủ dùng |
| Internal infrastructure | Private IP, hostname, cluster, namespace, account ID | Alias hoặc giới hạn theo audience/data label |
| Personal/customer data | Email, phone, user ID, request payload, tenant record | Minimize, pseudonymize hoặc redact theo mục đích và policy |
| Vulnerability details | Exploit path, vulnerable endpoint, unpatched component | Giữ theo project/incident scope; summary không cần phơi lộ chi tiết |
| Operational metadata | Command line, environment, process args, debug trace | Allowlist field; loại biến và tham số có thể chứa secret |

Phân loại theo ngữ cảnh. Repository name có thể bình thường trong log nội bộ nhưng không phù hợp với public notification. Một private IP có thể cần cho incident response nhưng không cần trong dashboard tổng hợp. Một secret name có thể tiết lộ chức năng hoặc môi trường dù value đã bị che.

## 2. Áp dụng data minimization trước khi nghĩ đến redaction

Biện pháp tốt nhất là không thu thập dữ liệu không cần thiết. Redaction có thể bỏ sót định dạng mới, encoding khác hoặc secret được chia thành nhiều phần. Hãy giới hạn dữ liệu từ producer:

- Không dump toàn bộ environment, request header, process table hoặc command line nếu chỉ cần một số field.
- Tắt shell tracing/debug trong vùng có credential.
- Không in response body đầy đủ từ secret manager, cloud API hoặc registry.
- Cấu hình scanner chỉ đính kèm source context cần cho remediation.
- Không lưu raw webhook payload nếu event metadata đã đủ; nếu cần lưu thì phân loại và hạn chế truy cập.
- Không đưa credential vào command argument, URL, build argument, image label hoặc artifact metadata.
- Dùng ID/reference thay cho giá trị secret.
- Đặt retention ngắn cho dữ liệu tạm và tránh nhân bản qua nhiều sink.

Hãy định nghĩa cho từng event: mục đích, consumer, field bắt buộc, field tùy chọn, classification và retention. Nếu không có consumer hợp lệ cho một field, không phát hành field đó.

## 3. Thiết kế các lớp lọc trong vòng đời dữ liệu

Một pipeline có thể ghi log ở runner, chuyển log qua agent, queue, collector, SIEM và dashboard. Một lớp lọc đơn lẻ không đủ vì dữ liệu có thể được nhân bản hoặc đi qua đường khác.

Các lớp kiểm soát nên gồm:

1. **Producer:** tránh tạo secret-bearing output và dùng structured logging có schema.
2. **Runner/agent:** chặn hoặc redact dữ liệu trước khi ghi log local hay gửi stream.
3. **Collector/ingest gateway:** xác thực producer, phân loại, kiểm tra schema và áp dụng redaction theo policy.
4. **Queue/event bus:** chỉ chuyển payload đã được kiểm soát; giới hạn quyền đọc và retention.
5. **Storage:** tách sanitized records khỏi restricted raw evidence, mã hóa và audit.
6. **Consumer/API:** kiểm tra quyền, lọc field theo audience và không trả raw data ngoài scope.
7. **Export/notification:** áp dụng redaction lần cuối theo recipient và destination.

```mermaid
flowchart TD
    A[Build, scan, deploy producers] --> B[Minimize fields and structured logging]
    B --> C[Runner or local log filter]
    C --> D[Authenticated ingest gateway]
    D --> E{Schema and classification valid?}
    E -- No --> F[Quarantine or reject with safe audit]
    E -- Yes --> G[Redact and create sanitized record]
    G --> H[Policy-controlled storage and queue]
    H --> I[Authorized SIEM, dashboard, ticket or notification]
    G --> J[Optional restricted raw evidence vault]
```

Raw evidence vault chỉ nên tồn tại khi có mục đích hợp lệ như forensic, audit hoặc điều tra. Không mặc định giữ raw copy của mọi log. Nếu phải giữ, cần scope, owner, approval, retention, encryption và audit riêng.

## 4. Phân biệt redaction, masking, pseudonymization và tokenization

Các kỹ thuật này có mục tiêu khác nhau:

| Kỹ thuật | Cách hoạt động | Khi phù hợp | Giới hạn |
|---|---|---|---|
| Redaction | Thay hoặc loại bỏ giá trị nhạy cảm | Log, notification, report chia sẻ rộng | Không thể khôi phục từ bản đã redact |
| Masking | Chỉ hiển thị một phần, ví dụ vài ký tự cuối | Hỗ trợ nhận diện account/token đã biết | Phần còn lại vẫn có thể nhạy cảm; không dùng cho secret entropy thấp |
| Pseudonymization | Thay danh tính bằng mã giả có thể liên kết | Phân tích xu hướng mà không cần danh tính trực tiếp | Mapping hoặc dữ liệu phụ có thể tái nhận diện |
| Tokenization | Thay giá trị bằng token; mapping nằm trong hệ thống riêng | Cần tham chiếu ổn định và có quy trình giải mã được kiểm soát | Token vault trở thành tài sản nhạy cảm |
| Aggregation | Chuyển dữ liệu chi tiết thành số liệu tổng hợp | Metrics/dashboard | Nhóm nhỏ hoặc bộ lọc kết hợp có thể tiết lộ cá nhân |

Không dùng masking vài ký tự cuối cho bearer token hoặc private key. Một phần token có thể đủ để nhận diện hoặc hỗ trợ dò đoán; đối với credential, nên loại toàn bộ value và lưu credential ID/reference nếu cần truy nguyên.

## 5. Chuẩn hóa schema log để lọc chính xác

Structured logging giúp phân biệt field có kiểu dữ liệu rõ ràng với chuỗi tự do. Ví dụ, `authorization` là field credential-bearing, `repository_id` là metadata và `message` là text không cấu trúc. Policy có thể áp dụng quy tắc khác nhau cho từng field.

Schema nên định nghĩa:

- Event type và schema version.
- Producer identity, run/job/attempt ID và correlation ID.
- Field bắt buộc, tùy chọn, kiểu dữ liệu và giới hạn độ dài.
- Data classification/sensitivity label.
- Field có thể chứa credential hoặc personal data.
- Redaction rule ID/version và trạng thái xử lý.
- Allowed destinations/audience.
- Retention class và raw-evidence requirement nếu có.

Không dùng một field `message` để nhét toàn bộ JSON, headers, command và response body. Nếu buộc phải lưu text tự do, áp dụng bộ lọc bổ sung và đánh nhãn độ tin cậy thấp hơn.

Ví dụ event đã được chuẩn hóa:

```json
{
  "schema_version": "1.0",
  "event_type": "pipeline.job.completed",
  "run_id": "run-4821",
  "job_id": "job-test",
  "producer": "runner-agent",
  "repository_id": "repo-91",
  "source_commit": "<commit-sha>",
  "status": "succeeded",
  "duration_ms": 18342,
  "credential_reference": "secret-ref:ci-registry-read",
  "redaction": {
    "status": "applied",
    "policy_version": "log-redaction-v4"
  }
}
```

Ví dụ này chỉ minh họa schema. `credential_reference` phải là ID không tiết lộ secret value hoặc đường dẫn vault nhạy cảm; các ID và commit cần lấy từ nguồn authoritative.

## 6. Ưu tiên allowlist field cho event quan trọng

Với event nhạy cảm, nên chọn field được phép phát hành thay vì thu thập tất cả rồi cố phát hiện mọi secret. Allowlist có thể bao gồm event type, run ID, job ID, actor reference, repository ID, commit SHA, status, duration và artifact digest.

Các field thường cần loại hoặc hạn chế:

- `Authorization`, `Cookie`, `Set-Cookie` và header chứa credential.
- Environment dump, command argument và shell trace.
- Secret manager response, token claims không cần thiết và private key material.
- Full request/response body.
- Source snippet, raw diff hoặc file content.
- URL query string có access token hoặc signature.
- Customer payload, email, phone và dữ liệu cá nhân không cần.

Nếu producer gửi field ngoài schema, collector nên từ chối hoặc quarantine theo policy, thay vì tự động lưu. Với event vận hành có thể cho phép extension field nhưng phải giới hạn tên, kiểu, kích thước và classification.

## 7. Redact credential trong HTTP header

HTTP header thường chứa bearer token, cookie, API key hoặc thông tin xác thực proxy. Không ghi nguyên header map vào log.

Quy tắc:

- Loại `Authorization`, `Proxy-Authorization`, `Cookie` và `Set-Cookie` khỏi log thông thường.
- Không ghi header tùy chỉnh chứa API key hoặc signed request secret.
- Dùng allowlist header an toàn như content type, request ID hoặc user agent đã được đánh giá.
- Không ghi raw header trong exception hoặc HTTP client debug mode.
- Nếu cần truy nguyên auth, lưu principal ID, auth method, token/session reference và authorization result.
- Kiểm tra reverse proxy, service mesh và tracing agent vì chúng có thể capture header độc lập với ứng dụng.

Không giả định framework tự che `Authorization`. Kiểm tra cấu hình logger, HTTP instrumentation, APM agent và gateway ở từng lớp.

## 8. Redact token và API key trong text tự do

Secret có thể xuất hiện trong exception, shell output, URL, JSON string hoặc log do dependency tạo ra. Bộ lọc text nên nhận diện nhiều dạng phổ biến nhưng không được coi regex là biện pháp duy nhất.

Quy trình:

1. Nhận diện context như `token=`, `api_key:`, `password=`, `Authorization: Bearer` hoặc `client_secret`.
2. Parse cấu trúc đã biết trước nếu dữ liệu là JSON, URL hoặc header.
3. Thay giá trị bằng marker không chứa thông tin có thể khôi phục, ví dụ `[REDACTED:credential]`.
4. Không lưu giá trị gốc trong error message hoặc diagnostic của filter.
5. Ghi rule ID và số lượng match, không ghi matched value.
6. Kiểm tra false positive để tránh xóa các ID không nhạy cảm.

Ví dụ trước/sau:

```text
Trước: request failed: Authorization: Bearer eyJ...secret-value...
Sau:   request failed: Authorization: [REDACTED:bearer-token]

Trước: registry login failed for https://user:password@registry.internal/v2
Sau:   registry login failed for https://[REDACTED]@registry.internal/v2
```

Các chuỗi minh họa không phải credential thật. Khi xử lý URL, dùng URL parser để loại userinfo và query parameter nhạy cảm; không dựa hoàn toàn vào regex vì URL có encoding và format khác nhau.

## 9. Xử lý private key, certificate và secret nhiều dòng

Private key thường có nhiều dòng và marker định dạng rõ. Redaction theo một dòng có thể bỏ sót phần body hoặc chỉ che marker.

Kiểm soát:

- Không đưa nội dung private key/certificate bundle vào log.
- Nhận diện block nhiều dòng và thay toàn bộ block trong sanitized output.
- Không chỉ che dòng đầu/cuối mà để lộ phần base64 body.
- Không ghi secret vào artifact debug hoặc crash dump có quyền rộng.
- Lưu key ID, certificate serial/fingerprint hoặc KMS key reference nếu cần truy nguyên.
- Nếu private key đã xuất hiện trong sink không được phép, đánh giá compromise và rotate/revoke certificate.

Certificate công khai không nhất thiết là secret, nhưng certificate có thể chứa subject, SAN, internal DNS name hoặc metadata nhạy cảm. Phân loại nội dung và mục đích chia sẻ trước khi phát hành.

## 10. Lọc URL, query string và connection string

Credential có thể nằm trong URL userinfo hoặc query parameter như `token`, `sig`, `key`, `password`, `credential`, `X-Amz-Signature` hoặc tham số tương tự. Connection string có thể chứa username/password và database name.

Thực hành:

- Parse URL thành scheme, host, path, query và fragment.
- Loại userinfo và tham số credential theo danh sách được quản lý.
- Không log signed URL đầy đủ; lưu object reference và expiry metadata.
- Giữ hostname/path chỉ khi classification cho phép.
- Parse connection string theo driver/protocol thay vì cắt chuỗi thủ công.
- Không log DSN hoặc connection options đầy đủ trong exception.
- Tránh ghi redirect URL có token sang log proxy.

Không loại toàn bộ query string một cách mù quáng nếu cần giữ request ID hoặc pagination; dùng allowlist tham số an toàn và redact phần còn lại.

## 11. Che dữ liệu trong environment variable và command line

CI job thường nhận secret qua environment, file mount hoặc credential helper. Lệnh `env`, `printenv`, `set`, shell `-x`, debug trace và process inspection có thể làm lộ giá trị.

Biện pháp:

- Không dump toàn bộ environment.
- Truyền secret chỉ tới step cần dùng.
- Dùng secret file/mount với permission hẹp nếu nền tảng hỗ trợ.
- Tránh đưa secret vào command argument vì process list và diagnostic có thể ghi lại.
- Tắt shell tracing trong vùng credential.
- Không in command đã interpolate secret.
- Dùng tool hỗ trợ stdin hoặc credential helper để tránh secret xuất hiện trong argv.
- Xóa file tạm theo lifecycle và không đưa vào workspace/cache/artifact.

Ví dụ shell an toàn hơn về mặt logging:

```sh
set +x
# Credential được inject vào process scope bởi CI secret manager.
# Không echo biến, không dump environment và không bật trace ở đoạn này.
registry-client login --credential-stdin
```

Tên option là minh họa; hãy dùng cơ chế stdin/credential helper thực tế của client. Việc tắt `set -x` không ngăn process khác hoặc agent đặc quyền đọc memory/environment; runner isolation và scope credential vẫn cần thiết.

## 12. Kiểm soát shell trace và debug mode

Shell trace thường in command sau khi expansion, có thể làm lộ secret dù script không chủ động echo. Debug mode của SDK, HTTP client, package manager hoặc cloud CLI cũng có thể ghi request header và response.

Quy tắc vận hành:

- Không bật `set -x`, verbose HTTP hoặc SDK debug trong bước xử lý secret.
- Nếu cần debug, dùng dữ liệu giả hoặc credential canary đã vô hiệu hóa.
- Giới hạn thời gian và scope debug; ghi owner và lý do.
- Chỉ bật debug cho một step/job cần thiết, không bật ở toàn pipeline.
- Chuyển diagnostic sang restricted sink đã có access control.
- Sau debug, xác minh không có secret trong log/artifact và tắt cấu hình.

Masking do CI platform cung cấp là lớp hỗ trợ. Nó có thể bỏ sót giá trị đã encode, chia nhỏ, biến đổi, base64 hoặc ghi ra một định dạng khác. Không dựa vào masking để cho phép in secret.

## 13. Lọc dữ liệu trong exception và stack trace

Exception có thể chứa request URL, header, object path, SQL parameter, filesystem path, environment hoặc source fragment. Stack trace thường hữu ích nhưng không nên được gửi nguyên vẹn tới mọi consumer.

Nên tách:

- Client-facing error: error code, request ID và thông điệp đã loại dữ liệu nhạy cảm.
- Operational diagnostic: stack trace và context cần thiết trong log nội bộ có quyền hạn.
- Forensic evidence: raw exception chỉ khi có mục đích điều tra và lưu trong restricted store.

Trước khi log exception, lọc field credential, URL query, request body và path. Không stringify toàn bộ request/response object vì thư viện có thể serialize header hoặc token tự động.

## 14. Lọc dữ liệu từ scanner và security report

SAST, DAST, SCA, secret scanner, IaC scanner và container scanner có thể tạo report chứa source snippet, absolute path, internal endpoint, package coordinate riêng tư và exploit detail.

Thiết kế report:

- Tạo summary riêng cho dashboard và pull request check.
- Dùng repository-relative path thay absolute runner path.
- Giới hạn source context theo finding và quyền source.
- Không đưa secret value vào finding; giữ fingerprint/reference an toàn.
- Phân loại raw report và lưu trong storage riêng.
- Redact internal hostname/IP khi consumer không cần.
- Gắn report với source commit/artifact digest và policy version.
- Giữ raw report bất biến chỉ khi cần audit/forensic; đặt retention cụ thể.

Không xóa finding detail cần cho remediation. Hãy giữ rule ID, location tương đối, severity, component và hướng khắc phục đủ dùng; chỉ hạn chế phần có thể tiết lộ dữ liệu ngoài nhu cầu.

## 15. Lọc log từ package manager và dependency resolver

Package manager có thể in registry URL, private package namespace, auth config path, environment và dependency source. Một số công cụ in request details khi bật verbose.

Biện pháp:

- Không log nội dung `.npmrc`, `.pypirc`, Maven settings, NuGet config hoặc file auth.
- Không đưa registry token vào URL hoặc command argument.
- Redact userinfo/query trong registry endpoint.
- Giữ package coordinate cần cho SBOM nhưng phân loại private namespace theo policy.
- Không upload cache/config chứa credential như artifact debug.
- Dùng lockfile và digest để truy nguyên dependency thay vì log credential fetch.
- Hạn chế verbose network logs; dùng request ID để tra cứu ở registry audit.

Nếu report cần chỉ ra package private, dùng quyền repository/project phù hợp. Không biến mọi package name thành public metadata chỉ vì nó xuất hiện trong SBOM.

## 16. Lọc log từ cloud CLI, IaC và deployment tools

Cloud CLI và deployment tool có thể ghi account ID, resource ARN, cluster name, namespace, request body, policy path và token refresh details. IaC plan có thể hiển thị giá trị sensitive nếu schema hoặc provider không đánh dấu đúng.

Thực hành:

- Không log credential chain, token response hoặc environment dump.
- Dùng output mode chỉ hiển thị resource/action cần thiết.
- Cấu hình IaC sensitive attributes và kiểm tra plan JSON trước khi lưu.
- Redact account/tenant identifiers theo audience.
- Không upload state file chứa secret vào artifact thông thường.
- Tách deployment audit authoritative khỏi shell transcript.
- Giữ resource ID cần cho audit trong restricted log nếu cần.
- Không đưa raw cloud API response vào chat/notification.

Không giả định mọi công cụ IaC luôn che field `sensitive`; kiểm tra provider schema, output transformation và file state thực tế. State/plan có thể chứa giá trị nhạy cảm ngay cả khi terminal summary đã ẩn.

## 17. Lọc webhook, event payload và queue message

Webhook payload có thể chứa actor metadata, source diff, comment, branch name, request body và URL. Queue message có thể được chuyển qua nhiều consumer và lưu lâu hơn request ban đầu.

Quy tắc:

- Xác minh chữ ký và nguồn trước khi xử lý.
- Validate schema và giới hạn payload size.
- Chỉ giữ field downstream thực sự cần.
- Loại header, cookie, token và raw request credential.
- Redact comment/body có thể chứa dữ liệu nhạy cảm nếu không cần.
- Không đưa raw webhook body vào dead-letter queue rộng quyền.
- Giới hạn producer/consumer permission và retention của queue.
- Giữ event ID, delivery ID và source reference để truy nguyên.

Nếu cần raw payload phục vụ điều tra, lưu riêng theo event ID trong restricted vault, không phát lại payload thô qua mọi consumer.

## 18. Redaction theo cấu trúc trước, regex sau

Khi dữ liệu có định dạng, parse theo cấu trúc sẽ chính xác hơn regex:

- JSON: parse field và redact key nhạy cảm theo schema.
- HTTP: loại header credential và parse URL.
- YAML: nhận diện secret/config key theo schema; tránh parse file không tin cậy bằng loader cho phép thực thi tag.
- XML: parse an toàn, tắt external entity và redact node nhạy cảm.
- SQL/DSN: dùng parser hoặc driver-specific sanitizer.
- Log line: áp dụng rule text cho phần không cấu trúc còn lại.

Regex vẫn hữu ích để phát hiện pattern token/credential trong text tự do, nhưng cần timeout, giới hạn input và test chống catastrophic backtracking. Không chạy regex phức tạp trên payload không giới hạn trong thread ingest quan trọng.

## 19. Quy tắc redaction có version và owner

Một policy redaction nên có version, owner và phạm vi áp dụng. Nếu chỉ sửa regex rải rác trong nhiều service, không thể biết event nào đã được xử lý bằng rule nào.

Mỗi rule nên khai báo:

- Rule ID, version và owner.
- Data type/pattern hoặc field áp dụng.
- Source/producer và destination/sink.
- Action: drop, redact, mask, tokenize, quarantine hoặc allow.
- Replacement marker và cách giữ cấu trúc.
- False-positive/false-negative test fixture.
- Effective date, review date và rollback procedure.
- Logging metadata được phép để audit rule mà không lộ matched value.

Không đưa secret literal vào file policy hoặc test fixture production. Dùng fake token rõ ràng và không thể xác thực.

## 20. Chọn hành động khi phát hiện dữ liệu nhạy cảm

Không phải mọi field nhạy cảm đều nên xử lý giống nhau. Policy cần phân biệt loại dữ liệu, sink và mức rủi ro:

| Hành động | Khi phù hợp | Ví dụ |
|---|---|---|
| `DROP` | Field không cần thiết và không có giá trị audit | Header cookie trong log thông thường |
| `REDACT` | Cần giữ ngữ cảnh nhưng không cần giá trị | `password=[REDACTED]` |
| `MASK` | Chỉ cần nhận diện một đối tượng đã biết | Hiển thị hậu tố của account ID theo policy |
| `TOKENIZE` | Cần liên kết record mà không lộ giá trị gốc | Pseudonymous actor key |
| `QUARANTINE` | Payload có dữ liệu bất ngờ hoặc cần review | Raw report chứa private key |
| `REJECT` | Không thể xử lý an toàn hoặc schema vi phạm policy | Event chứa secret field bị cấm |
| `ALLOW` | Field đã được phân loại và sink có quyền nhận | Run ID, status, duration |

Nếu filter không thể xác định payload có an toàn hay không, không gửi nguyên payload tới sink rộng quyền. Chuyển vào quarantine hoặc từ chối theo policy, đồng thời phát một audit event tối thiểu đã được redact.

## 21. Xử lý filter failure và fail-safe behavior

Redaction service có thể lỗi, timeout hoặc không hiểu schema mới. Hệ thống cần xác định hành vi khi filter không hoạt động.

Với sink có khả năng nhận secret hoặc dữ liệu restricted, lựa chọn an toàn thường là fail closed: tạm giữ, quarantine hoặc drop event theo policy, không forward raw payload. Tuy nhiên, việc mất audit event cũng có rủi ro; cần tạo event trạng thái tối thiểu không chứa payload nhạy cảm để báo filter failure.

Quy trình dự phòng:

- Ghi filter error code, producer ID, event ID và thời điểm.
- Không log input payload hoặc matched value vào error diagnostic.
- Buffer trong vùng hạn chế nếu có capacity và retention được quản lý.
- Retry có giới hạn; tránh queue vô hạn chứa raw data.
- Alert owner khi schema/pattern mới gây quarantine tăng.
- Có quy trình review/reprocess sau khi policy được cập nhật.
- Không tự động release quarantine chỉ vì service đã phục hồi; cần áp dụng policy version mới và xác minh.

Với event telemetry không nhạy cảm, có thể cho phép degradation theo policy. Mỗi event type cần quyết định rõ, không để hành vi fallback tùy ý của từng service.

## 22. Quản lý raw evidence và sanitized derivative

Đôi khi incident responder cần raw output để phân tích chính xác. Khi đó, giữ hai đối tượng tách biệt:

- Raw evidence: dữ liệu gốc, chỉ giữ khi có mục đích và approval; storage riêng, quyền hạn chế, immutable/retention phù hợp.
- Sanitized derivative: bản đã redact cho dashboard, notification, ticket và truy vấn vận hành.

Mỗi derivative nên ghi `derived_from` reference tới raw object ID/digest nếu raw evidence được giữ hợp lệ, cùng redaction policy version và timestamp. Không ghi raw content hoặc secret value trong metadata mapping.

Nếu không có lý do giữ raw evidence, chỉ lưu sanitized record. Không tạo raw copy “phòng khi cần” rồi để tồn tại vô thời hạn. Nếu cần legal/incident hold, chỉ định owner, scope, retention và access audit.

## 23. Bảo vệ log local và buffer trên runner

Trước khi log được gửi tới collector, nó có thể tồn tại trên workspace, disk spool, container filesystem hoặc agent buffer. Nếu runner bị compromise, attacker có thể đọc log chưa redact.

Kiểm soát:

- Redact tại producer/agent trước khi ghi vào buffer nếu có thể.
- Hạn chế permission file log và spool directory.
- Không để job untrusted đọc log của job khác.
- Mã hóa spool khi lưu nếu nền tảng hỗ trợ.
- Đặt TTL và giới hạn dung lượng; không giữ log local vô thời hạn.
- Không cache log raw trong workspace dùng chung.
- Xóa buffer theo lifecycle sau khi xác nhận delivery và retention.
- Giữ audit cho việc export hoặc truy cập log local trong incident.

Nếu cần giữ raw log trên runner để điều tra, quarantine runner và chuyển dữ liệu qua quy trình forensic; không để runner quay lại pool với raw buffer còn tồn tại.

## 24. Bảo vệ queue, event bus và dead-letter queue

Redaction trước queue làm giảm số bản sao nhạy cảm. Queue và dead-letter queue vẫn cần access control, encryption và retention vì payload có thể còn chứa source hoặc infrastructure metadata.

Yêu cầu:

- Producer chỉ publish vào topic/queue được phép.
- Consumer chỉ đọc queue cần thiết.
- Message có schema version, producer identity và event ID.
- Không đưa credential vào message attribute, header hoặc tracing baggage.
- Dead-letter queue có quyền hẹp và retention ngắn hơn hoặc theo policy.
- Không forward raw payload sang diagnostic queue rộng quyền.
- Ghi retry count và failure reason đã redact.
- Xác minh payload trước khi replay hoặc reprocess.

Replay message phải chạy lại redaction theo policy hiện hành và kiểm tra authorization. Không giả định message đã qua filter một lần thì mọi consumer tương lai đều có quyền đọc.

## 25. Bảo vệ tracing, metrics và APM

Tracing agent thường tự động thu thập URL, request/response header, SQL statement, span attribute, exception và baggage. Metrics label có thể làm lộ hostname hoặc tạo cardinality quá lớn.

Thực hành:

- Không đưa token, session ID, customer payload hoặc source snippet vào span attribute.
- Tắt capture header/body mặc định nếu không cần.
- Allowlist header/attribute an toàn.
- Redact URL query và database connection string.
- Không dùng email, user ID hoặc secret reference làm metric label nếu có thể tránh.
- Giới hạn cardinality và tránh label chứa dữ liệu tự do.
- Áp dụng access policy/retention riêng cho trace có nội dung nhạy cảm.
- Kiểm tra auto-instrumentation vì nó có thể bypass logger của ứng dụng.

Một service có thể redact application log nhưng APM agent vẫn gửi cùng request tới vendor. Inventory mọi telemetry exporter và kiểm tra policy tại điểm xuất dữ liệu.

## 26. Lọc dữ liệu trước khi gửi notification hoặc ticket

Notification thường được phân phối tới nhiều người hơn raw report. Nội dung cần ngắn và đủ để điều hướng người có quyền tới hệ thống nguồn.

Nên gửi:

- Project/repository alias phù hợp với audience.
- Run/report ID và trạng thái tổng hợp.
- Finding count/severity nếu policy cho phép.
- Owner/team hoặc remediation reference.
- Link yêu cầu đăng nhập và kiểm tra quyền lại.

Không gửi source snippet, absolute path, raw command output, internal URL, token, private key, signed URL dài hạn hoặc customer payload. Trước khi gửi, kiểm tra recipient list theo membership hiện tại và destination classification.

Ticket/chat integration cần dùng service identity có scope hẹp. Không cấp bot quyền đọc mọi raw report chỉ để tạo ticket chứa summary.

## 27. Pseudonymization và liên kết sự kiện mà không lộ danh tính

Một số analytics cần biết hai event có cùng actor mà không cần biết danh tính trực tiếp. Có thể dùng pseudonymous identifier được tạo bởi service tin cậy.

Ví dụ khái niệm:

```text
actor_key = HMAC(analytics_key, tenant_id || stable_actor_id)
```

Key phải được quản lý riêng, không nằm trong repository hoặc runner. Dùng tenant scope để giảm khả năng liên kết chéo tổ chức; version hóa key và có kế hoạch rotation. Không dùng hash không khóa của email hoặc user ID nếu có thể bị dò ngược bằng dictionary.

Pseudonymization không làm dữ liệu trở thành anonymous. Mapping, key hoặc dữ liệu phụ có thể tái nhận diện; vẫn áp dụng access control và retention phù hợp.

## 28. Redaction theo audience và destination

Một record có thể được dùng ở nhiều nơi. Không nhất thiết phải tạo một bản duy nhất cho tất cả consumer.

Ví dụ:

| Destination | Nội dung được phép | Nội dung cần loại/hạn chế |
|---|---|---|
| CI job console | Status, error code, repository-relative path cần thiết | Token, raw headers, full environment |
| Project dashboard | Finding summary, owner, commit/run reference | Raw source snippet nếu user không có quyền |
| Security evidence vault | Raw report khi có purpose/approval | Truy cập đại trà, public link |
| SIEM | Actor reference, event type, decision, resource ID được phép | Secret value, full payload |
| Chat/email | Summary và authenticated link | Raw report, internal path, signed URL bearer |
| Metrics platform | Counts, durations, coarse labels | User PII, free-text, secret-bearing labels |
| External support bundle | Sanitized diagnostic và approved metadata | Private source, topology, credential, customer data không liên quan |

Tạo derivative theo audience từ một canonical sanitized record hoặc raw evidence vault có kiểm soát. Không cho consumer tự chọn field tùy ý mà bỏ qua policy.

## 29. Ngăn dữ liệu nhạy cảm trong artifact và cache

Secret có thể bị đóng gói vào container layer, build output, debug bundle, package metadata hoặc cache. Redaction log không xử lý được bản sao nằm trong artifact.

Kiểm soát:

- Loại secret file và credential mount khỏi build context.
- Không truyền secret qua Docker build argument hoặc image environment.
- Không cache home/config directory chứa credential.
- Quét artifact, image layer, archive và cache metadata trước publication.
- Nếu phát hiện secret, quarantine artifact/cache và revoke credential.
- Rebuild từ source và input sạch; không chỉ xóa file ở layer cuối.
- Lưu digest và evidence của artifact bị quarantine để điều tra.

Một secret bị xóa ở layer mới vẫn có thể tồn tại trong layer cũ. Cần kiểm tra toàn bộ image history/layers hoặc archive members theo khả năng của công cụ.

## 30. Xử lý dữ liệu đã bị lộ trước khi redaction

Nếu giá trị nhạy cảm đã được ghi hoặc chuyển tiếp, redaction bản mới không xóa bản cũ.

Quy trình:

1. Xác định loại dữ liệu, credential owner và nơi đã nhận dữ liệu.
2. Revoke/rotate credential nếu có khả năng còn hiệu lực.
3. Xác định log stream, object version, queue, dead-letter, trace, cache, artifact và notification liên quan.
4. Hạn chế truy cập và quarantine bản raw theo incident policy.
5. Đánh giá ai đã đọc, tải hoặc forward dữ liệu.
6. Xóa hoặc redact bản sao theo retention/legal requirements; giữ evidence cần thiết trong vault.
7. Cập nhật producer/filter rule và kiểm thử lại.
8. Ghi incident ID, affected object IDs/digests, action và kết quả.

Không xóa log trước khi đánh giá nghĩa vụ evidence/incident hold. Đồng thời không để credential đang hoạt động chỉ vì cần giữ raw record; revoke/rotate và lưu bằng chứng theo quy trình.

## 31. Kiểm thử redaction bằng dữ liệu giả

Test fixture cần bao phủ các định dạng và đường đi dữ liệu có thể gặp:

- Bearer token, API key, PAT và cookie giả.
- URL userinfo, query parameter và signed URL giả.
- Private key block nhiều dòng giả.
- JSON/YAML/XML field nhạy cảm.
- Connection string và SQL diagnostic giả.
- Shell trace có biến đã interpolate.
- Unicode, newline, escape sequence và encoding.
- Secret bị chia qua nhiều chunk log.
- Secret đã URL/base64 encode trong fixture kiểm thử.
- Source snippet, absolute path và internal hostname giả.
- Exception và APM span attributes.
- Export archive, notification, queue và dead-letter path.

Kiểm tra cả sanitized output lẫn nơi lưu trữ, cache và downstream consumer. Test phải xác nhận secret không còn trong raw accessible sink, không chỉ rằng UI hiển thị `[REDACTED]`.

## 32. Kiểm soát false positive và false negative

Redaction quá rộng có thể xóa run ID, commit SHA hoặc finding location cần cho điều tra. Redaction quá hẹp có thể bỏ sót secret mới hoặc định dạng khác.

Quản lý chất lượng:

- Dùng parser/schema trước regex.
- Gắn rule ID và version cho mỗi match.
- Duy trì fixture positive/negative với dữ liệu giả.
- Đánh giá false positive trên ID không nhạy cảm và false negative trên credential format.
- Giới hạn regex input, execution time và pattern complexity.
- Theo dõi số lượng redact/quarantine theo producer và event type.
- Review rule khi provider hoặc credential format thay đổi.
- Có rollback version và quy trình reprocess object bị ảnh hưởng.

Không log matched value để debug false positive. Dùng fixture synthetic và metadata về rule, field, producer, event ID.

## 33. Theo dõi sức khỏe của pipeline redaction

Redaction service cần được quan sát như một security control. Nếu service bị bypass hoặc lỗi im lặng, dữ liệu nhạy cảm có thể đi thẳng tới sink.

Chỉ số hữu ích:

- Tổng event được xử lý theo producer/event type.
- Số field bị redact theo rule ID, không ghi value.
- Số event bị quarantine/reject và reason code.
- Filter latency, timeout và error rate.
- Schema validation failure và unknown field rate.
- Tỷ lệ sink nhận record sanitized có policy version.
- Số raw object được giữ và thời gian retention còn lại.
- Số secret finding dẫn đến credential rotation.
- Số mismatch giữa producer-side và collector-side redaction.

Alert khi filter ngừng hoạt động, tỷ lệ quarantine tăng bất thường, producer mới gửi schema lạ hoặc sanitized record thiếu policy version. Dashboard phải tránh hiển thị raw field/matched value.

## 34. Bảo vệ cấu hình và quyền quản trị redaction

Người có thể sửa policy redaction có khả năng làm lộ dữ liệu trên diện rộng. Policy cần được quản lý như security-sensitive configuration.

Kiểm soát:

- Lưu policy trong repository/control plane được bảo vệ và review độc lập.
- Tách quyền sửa policy khỏi quyền chạy job thông thường.
- Yêu cầu approval cho thay đổi làm nới lỏng redaction hoặc mở raw sink.
- Version hóa, ký hoặc ghi digest policy release.
- Audit actor, diff, reason, approval và thời điểm deploy policy.
- Test policy trên fixture trước khi rollout.
- Rollout canary theo producer/sink, có rollback rõ.
- Theo dõi policy version được áp dụng ở từng collector.

Không cho pull request untrusted thay đổi rule đang lọc log của chính job đó rồi gửi output chưa redact. Policy có quyền bảo vệ dữ liệu phải nằm ngoài trust boundary của source không tin cậy.

## 35. Quy trình xử lý event có secret hoặc schema bất thường

Khi collector phát hiện credential hoặc payload không tuân thủ schema:

1. Gắn event ID, producer ID và run/job reference từ metadata đã xác thực.
2. Không ghi matched value vào diagnostic log.
3. Áp dụng action theo classification: redact, quarantine hoặc reject.
4. Tạo sanitized audit event mô tả rule/reason và kết quả.
5. Nếu credential có thể hoạt động, tạo incident/security signal cho owner.
6. Giữ raw payload chỉ khi có purpose/approval và vault phù hợp.
7. Thông báo producer owner để sửa cách tạo log.
8. Kiểm tra các sink đã nhận bản copy trước thời điểm phát hiện.

Không tự động forward payload chỉ vì redaction parser không hiểu schema. Không âm thầm drop event mà không có audit gap; giữ metadata tối thiểu để biết event đã bị chặn.

## 36. Ví dụ policy redaction

Ví dụ YAML minh họa rule theo field và destination:

```yaml
apiVersion: logging.example.internal/v1
kind: RedactionPolicy
metadata:
  name: ci-pipeline-log-policy
spec:
  version: "4"
  defaults:
    unknownFieldAction: quarantine
    rawPayloadForwarding: false
  fields:
    authorization:
      action: drop
    cookie:
      action: drop
    source_snippet:
      action: restricted_reference_only
    absolute_path:
      action: normalize_repository_relative
    connection_string:
      action: redact_credentials
    credential_value:
      action: redact
  destinations:
    dashboard:
      maxClassification: INTERNAL
    siem:
      maxClassification: CONFIDENTIAL
    notification:
      maxClassification: INTERNAL
    evidence_vault:
      requireCaseReference: true
      requireApproval: true
      retentionClass: incident_evidence
```

Schema và action name chỉ mang tính minh họa. Policy thật cần định nghĩa cách nhận diện field, xử lý nested object, multi-line value, unknown schema, destination scope và precedence giữa rule. Không lưu secret literal trong policy.

## 37. Ví dụ pseudocode lọc event trước khi gửi sink

```text
function process_event(event, producer, destination):
    verify_producer_identity(producer)
    validate_event_schema(event)

    policy = load_policy_for(event.type, destination)
    classification = classify_fields(event, policy)

    if classification.has_unknown_restricted_data:
        quarantine(event.id, producer.id, reason="UNKNOWN_SENSITIVE_FIELD")
        emit_safe_audit_event(event.id, "QUARANTINED")
        return

    sanitized = apply_field_rules(event, policy)
    validate_no_prohibited_values(sanitized)
    attach_redaction_metadata(sanitized, policy.version)
    authorize_destination(sanitized, destination)
    write_sanitized_record(sanitized, destination)
```

Đây là pseudocode. `validate_no_prohibited_values` không thể chứng minh tuyệt đối rằng payload không còn secret; nó là một lớp kiểm tra bổ sung sau schema/field policy. Mọi bước cần giới hạn input, timeout, audit và xử lý lỗi an toàn. Không truyền object gốc vào exception hoặc debug log khi một bước thất bại.

## 38. Checklist trước khi ghi hoặc chuyển tiếp log

Trước khi phát hành event tới collector, queue, SIEM, dashboard hoặc notification, xác nhận:

- [ ] Mục đích và consumer của từng field đã được xác định.
- [ ] Producer không dump environment, header, command hoặc response body không cần thiết.
- [ ] Event dùng schema version và structured fields.
- [ ] Credential, private key, cookie và connection secret không được ghi.
- [ ] URL userinfo/query và HTTP header đã được parse/redact.
- [ ] Source snippet, absolute path và internal metadata có classification phù hợp.
- [ ] Shell trace, SDK debug và APM capture được kiểm soát.
- [ ] Unknown field/payload có hành vi quarantine/reject rõ.
- [ ] Redaction policy có version và metadata áp dụng.
- [ ] Sanitized output đã được kiểm tra trước khi gửi sink.
- [ ] Raw evidence nếu có được giữ trong vault riêng, có purpose/approval/retention.
- [ ] Notification/export chỉ nhận derivative phù hợp audience.

## 39. Checklist kiểm thử và vận hành redaction

Định kỳ xác nhận:

- [ ] Fixture cover token, key, URL, JSON, multiline, encoded value và source/path.
- [ ] Test qua runner, collector, queue, SIEM, trace, cache, export và notification.
- [ ] Không có secret trong error path, filter diagnostic hoặc dead-letter sink rộng quyền.
- [ ] False positive/negative được review bằng dữ liệu giả.
- [ ] Filter failure tạo safe audit event và không forward raw payload.
- [ ] Policy changes có review, approval, version và rollback.
- [ ] Metrics/alert phát hiện filter outage, schema drift và quarantine spike.
- [ ] Credential đã lộ có quy trình revoke/rotate và incident follow-up.
- [ ] Raw evidence có owner, access audit, legal/incident hold và expiry.
- [ ] Bản copy cũ, cache, artifact và backup được đánh giá khi có exposure.
- [ ] Quyền consumer và destination được review định kỳ.

## 40. Nguyên tắc áp dụng

Giảm dữ liệu ngay tại producer, dùng structured logging và allowlist field cho event quan trọng. Parse JSON, URL, header và connection string theo cấu trúc trước khi áp dụng pattern filter cho text tự do. Loại toàn bộ credential value khỏi log thông thường; dùng ID/reference an toàn để truy nguyên. Chuẩn hóa path, phân loại source snippet và metadata hạ tầng, đồng thời giới hạn raw report theo audience.

Áp dụng redaction ở producer/runner, ingest gateway, storage, consumer và export; version hóa policy; kiểm thử bằng fixture giả; theo dõi filter failure và schema drift. Khi không thể xác định payload an toàn, quarantine hoặc reject theo policy thay vì forward raw data. Nếu raw evidence cần cho incident, giữ trong vault riêng với owner, approval, access audit và retention rõ ràng. Khi credential đã lộ, revoke/rotate và điều tra mọi bản sao. Chỉ chuyển tiếp sanitized derivative phù hợp với quyền của destination và người nhận.
