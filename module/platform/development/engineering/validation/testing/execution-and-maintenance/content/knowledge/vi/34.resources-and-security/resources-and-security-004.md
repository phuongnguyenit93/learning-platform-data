# Giữ secret bên ngoài source, báo cáo và artifact công khai

Trong module **VALIDATION_TESTING_EXECUTION_AND_MAINTENANCE**, các đợt kiểm thử thường cần credential để gọi API, truy cập database, đọc package registry, kết nối dịch vụ sandbox hoặc triển khai môi trường tạm. Những giá trị như password, API token, private key, certificate, signing key, session cookie và connection string có thông tin xác thực đều là **secret**. Nếu secret xuất hiện trong source code, test fixture, log, report, screenshot hoặc artifact có thể chia sẻ công khai, người không được phép có thể sử dụng nó để truy cập hệ thống hoặc dữ liệu.

Nguyên tắc cốt lõi là chỉ cấp secret cho đúng tiến trình, đúng môi trường, đúng thời gian và đúng phạm vi cần thiết. Source code chỉ tham chiếu tên cấu hình hoặc secret reference; hệ thống quản lý secret cung cấp giá trị lúc chạy. Report và artifact chỉ chứa bằng chứng cần thiết để điều tra, không chứa credential có thể tái sử dụng. Khi secret bị lộ, phải coi đó là sự cố bảo mật: thu hồi hoặc rotate, điều tra phạm vi sử dụng và kiểm tra các bản sao đã được phân phối.

## 1. Phân biệt secret với cấu hình thông thường

Không phải mọi giá trị cấu hình đều là secret. Phân loại đúng giúp biết dữ liệu nào có thể đưa vào repository và dữ liệu nào cần bảo vệ.

| Loại dữ liệu | Ví dụ | Cách quản lý |
|---|---|---|
| Cấu hình không nhạy cảm | Tên service, port, timeout, feature flag không bí mật | Có thể lưu trong source hoặc config versioned nếu chính sách cho phép |
| Secret xác thực | Password, API token, OAuth client secret, session cookie | Secret manager hoặc cơ chế cấp credential an toàn |
| Khóa mật mã | Private key, signing key, encryption key | KMS/HSM hoặc secret manager có kiểm soát truy cập và audit |
| Certificate và credential bundle | Client certificate kèm private key, trust material nhạy cảm | Kho chứng thư hoặc secret manager; quản lý expiry và rotation |
| Dữ liệu nhạy cảm | PII, thông tin thanh toán, dữ liệu production | Data governance, masking/tokenization và kiểm soát truy cập; không mặc định mọi dữ liệu nhạy cảm là secret |
| Secret reference | Tên secret, path hoặc identifier trong vault | Có thể lưu trong config nếu bản thân reference không cấp quyền truy cập |

Một chuỗi như `PAYMENT_API_URL` thường là cấu hình; `PAYMENT_API_TOKEN` là secret. Connection string có thể chứa hostname và database name không nhạy cảm nhưng vẫn là secret nếu nhúng username/password. Đánh giá theo khả năng chuỗi đó cấp quyền hoặc giúp vượt qua kiểm soát truy cập, không chỉ theo tên biến.

## 2. Những nơi secret thường bị lộ trong vòng đời kiểm thử

Secret có thể đi qua nhiều lớp từ máy phát triển tới CI/CD và nơi lưu bằng chứng:

- Source code, file cấu hình, test helper, fixture, snapshot và script.
- File `.env`, file tạm, shell history, command-line argument và process environment.
- Pull request, commit message, review comment, issue hoặc chat log.
- CI variable, job trace, debug output, runner workspace và cache.
- Test report, stack trace, HTTP dump, database dump và application log.
- Screenshot, video trình duyệt, HAR/network capture và trace span.
- Build artifact, package, container layer, test bundle và crash dump.
- Artifact được tải xuống, đính kèm vào ticket, chia sẻ với vendor hoặc publish lên trang công khai.

Không chỉ secret xuất hiện dưới dạng chuỗi rõ ràng mới nguy hiểm. Token có thể nằm trong URL query, Basic Authorization header, cookie, JSON response, biến môi trường được dump, encoded value hoặc một phần của connection string. Ảnh chụp màn hình có thể hiển thị credential trong form hoặc developer tools.

## 3. Không đặt secret trong source code hoặc repository

Không hardcode secret trong application code, test code, Dockerfile, workflow, notebook, README, fixture hoặc file cấu hình được commit. Ví dụ không an toàn:

```ts
// Không làm như sau: credential bị lưu trong lịch sử source.
const apiToken = "REPLACE_WITH_A_REAL_TOKEN";
const databaseUrl = "postgres://user:password@db.example.invalid/test";
```

Thay bằng tham chiếu cấu hình được cung cấp lúc chạy:

```ts
const apiToken = process.env.PAYMENT_API_TOKEN;
if (!apiToken) {
  throw new Error("Missing PAYMENT_API_TOKEN");
}
```

Đoạn mã trên chỉ minh họa cách đọc cấu hình. Trong hệ thống thực tế, cần xác thực rằng biến được cấp từ nguồn tin cậy, có scope phù hợp và không được in ra log khi thiếu hoặc sai. Thông báo lỗi chỉ nên nêu tên biến hoặc secret reference, không đưa giá trị secret vào message.

Với local development, có thể dùng `.env` cục bộ nhưng phải loại file chứa giá trị thật khỏi version control. Commit file mẫu chỉ chứa tên biến và hướng dẫn:

```dotenv
# .env.example - chỉ chứa placeholder, không chứa credential.
PAYMENT_API_TOKEN=
TEST_DATABASE_URL=
OAUTH_CLIENT_SECRET=
```

Ví dụ `.gitignore`:

```gitignore
.env
.env.*
!.env.example
*.pem
*.key
secrets/
```

Điều chỉnh mẫu ignore theo quy ước repository. Không ignore rộng đến mức vô tình loại bỏ file mẫu hoặc tài liệu cần review. Quan trọng: `.gitignore` chỉ ngăn file chưa được track bị thêm mới; nó không tự xóa file đã commit hoặc secret đã xuất hiện trong Git history.

## 4. Dùng secret manager hoặc cơ chế cấp credential của nền tảng

Secret nên được lưu trong hệ thống được thiết kế để bảo vệ và quản lý vòng đời credential, ví dụ secret manager của cloud, vault nội bộ, KMS/HSM hoặc secret store được tích hợp với CI. Source và pipeline chỉ giữ reference hoặc tên secret.

Một secret manager phù hợp thường hỗ trợ:

- Mã hóa khi lưu và khi truyền.
- Kiểm soát truy cập theo identity, role, project, environment và secret path.
- Audit log về việc đọc, cập nhật, rotate và thu hồi secret.
- Versioning và rotation có kiểm soát.
- Cấp credential tạm thời hoặc dynamic credential nếu hệ thống hỗ trợ.
- Chính sách expiry và cảnh báo sắp hết hạn.
- Phân tách quyền quản trị secret với quyền sử dụng secret.

Không nên cấp quyền đọc toàn bộ vault cho mọi runner chỉ vì một job cần một token. Tạo scope hẹp theo service và môi trường; một job chỉ nhận secret mà test của nó thực sự cần.

## 5. Ưu tiên credential ngắn hạn và identity liên kết

Khi nền tảng hỗ trợ, ưu tiên credential ngắn hạn được cấp dựa trên workload identity hoặc OpenID Connect (OIDC) thay cho access key dài hạn lưu trong CI settings. CI job xác thực với identity provider, nhận token có audience/scope giới hạn và đổi lấy credential tạm thời cho đúng tài nguyên.

Lợi ích của credential ngắn hạn:

- Giảm thời gian một credential bị lợi dụng nếu bị lộ.
- Không cần sao chép một access key dài hạn qua nhiều repository hoặc runner.
- Có thể giới hạn theo project, branch, environment, workflow hoặc service account.
- Dễ thu hồi session và theo dõi identity phát sinh truy cập.

OIDC không tự động an toàn nếu trust policy quá rộng. Cần xác minh issuer, audience, subject, repository/project, branch hoặc environment claim theo khả năng của nền tảng. Không cho phép mọi branch hoặc fork nhận credential triển khai production.

Nếu phải dùng secret tĩnh, đặt expiry, quyền tối thiểu, owner, rotation schedule và quy trình thu hồi. Không tái sử dụng cùng một credential cho local, CI, staging và production.

## 6. Cấp secret an toàn trong CI/CD

CI/CD là môi trường có nhiều job, worker và artifact. Mỗi pipeline cần nhận đúng secret theo ngữ cảnh chạy.

Các nguyên tắc thực hành:

1. Dùng secret store được nền tảng hỗ trợ hoặc lấy secret từ vault bằng workload identity.
2. Chỉ cấp secret cho job cần dùng; không truyền toàn bộ secret set ở cấp workflow nếu không cần.
3. Phân tách credential theo environment và service; test job không dùng production credential.
4. Giới hạn job được phép truy cập secret theo branch, protected environment và quyền phê duyệt.
5. Không cấp secret cho pipeline từ fork hoặc pull request không tin cậy.
6. Không để secret trong artifact, cache, output variable hoặc file được upload.
7. Tắt debug logging hoặc shell tracing ở đoạn xử lý credential.
8. Xóa file tạm và workspace nhạy cảm sau job theo chính sách runner.
9. Dùng runner cô lập cho job có quyền cao; tránh runner dùng chung không tin cậy.
10. Ghi nhận secret reference/version đã dùng mà không ghi giá trị secret.

Ví dụ workflow khái niệm:

```yaml
jobs:
  integration-test:
    environment: staging-test
    permissions:
      id-token: write
      contents: read
    steps:
      - name: Checkout
        uses: actions/checkout@v4
      - name: Exchange workload identity and run test
        run: ./scripts/run-integration-with-credential.sh
      - name: Publish redacted test summary
        if: always()
        run: ./scripts/publish-redacted-test-summary.sh
```

Đây là ví dụ minh họa. Script `run-integration-with-credential.sh` đại diện cho bước xác thực workload identity, lấy credential ngắn hạn từ secret broker rồi truyền credential trực tiếp cho tiến trình test mà không ghi vào log hoặc artifact. Cú pháp và cơ chế OIDC/secret injection phụ thuộc nền tảng CI; không sao chép nguyên mẫu nếu chưa cấu hình trust policy, protected environment và quyền tối thiểu. Nếu nền tảng dùng secret tĩnh thay cho OIDC, chỉ inject secret ở bước thực sự cần và giới hạn quyền/lifetime theo policy.

## 7. Kiểm soát secret trong pull request và pipeline từ fork

Pull request từ fork hoặc nhánh không tin cậy có thể thay đổi workflow, test script hoặc dependency để cố đọc và gửi secret ra ngoài. Do đó:

- Không cấp production secret cho pipeline từ fork.
- Không chạy workflow có quyền ghi hoặc deploy với mã chưa được review.
- Tách validation không cần secret khỏi integration test cần credential.
- Dùng sandbox hoặc fake service cho pull request bên ngoài.
- Chỉ chạy job có quyền cao sau khi code được chấp thuận và theo chính sách bảo vệ branch/environment.
- Review mọi thay đổi workflow, permission, action/plugin và script được gọi.
- Pin action/dependency theo revision đáng tin cậy khi chính sách yêu cầu.

Không cho rằng secret masking sẽ bảo vệ được credential nếu mã chạy trong job có quyền đọc secret. Một script độc hại có thể encode hoặc gửi secret qua mạng mà không in nguyên chuỗi. Ranh giới bảo vệ quan trọng là kiểm soát mã nào được phép chạy với credential.

## 8. Không để secret lọt vào log và test report

Log và report thường được chia sẻ rộng hơn môi trường chạy test. Chỉ ghi dữ liệu cần thiết để điều tra. Không log toàn bộ request/response nếu chúng có Authorization header, cookie, token hoặc dữ liệu nhạy cảm.

Các điểm cần kiểm soát:

- Redact `Authorization`, `Proxy-Authorization`, `Cookie`, `Set-Cookie` và header tùy biến có credential.
- Loại token, password và connection string khỏi exception message.
- Không dump toàn bộ environment variables khi debug.
- Che query parameter nhạy cảm trước khi log URL.
- Không in object cấu hình đầy đủ nếu object chứa secret.
- Tránh ghi body của request/response nếu có credential hoặc PII không cần thiết.
- Cấu hình logger và test reporter để mask dữ liệu nhạy cảm ở nhiều lớp.
- Kiểm tra log của cả test runner và dịch vụ phụ trợ.

Ví dụ hàm che dữ liệu đơn giản cho log:

```ts
function redactHeaders(headers: Record<string, string>) {
  const sensitive = new Set([
    "authorization",
    "proxy-authorization",
    "cookie",
    "set-cookie",
    "x-api-key"
  ]);

  return Object.fromEntries(
    Object.entries(headers).map(([key, value]) => [
      key,
      sensitive.has(key.toLowerCase()) ? "[REDACTED]" : value
    ])
  );
}
```

Đây chỉ là lớp bảo vệ minh họa, không phải bộ lọc hoàn chỉnh. Tên header tùy biến, token nằm trong body/query, nested object, binary payload và nhiều định dạng khác vẫn có thể lọt qua. Nên dùng cơ chế redaction tập trung, schema-aware và kiểm thử bằng dữ liệu giả có pattern secret.

## 9. Bảo vệ screenshot, video, trace và network capture

Artifact trực quan có thể chứa secret dù log text đã được mask:

- Screenshot trang đăng nhập có thể chụp giá trị token hoặc password.
- Video browser có thể ghi lại thao tác paste credential.
- HAR file có thể lưu request header, cookie và body.
- Trace span có thể ghi URL query hoặc request attribute nhạy cảm.
- Crash dump hoặc heap dump có thể chứa dữ liệu trong memory.

Trước khi upload artifact:

1. Xác định loại dữ liệu mà reporter/capture tool thu thập.
2. Tắt capture request body hoặc header nhạy cảm khi không cần.
3. Dùng masking/screenshot redaction ở vùng nhập liệu và thông tin nhận dạng.
4. Lọc query parameter và span attribute.
5. Kiểm tra quyền truy cập, thời hạn lưu và khả năng public link.
6. Chỉ chia sẻ artifact đã được duyệt; giữ bản nhạy cảm trong kho hạn chế nếu thực sự cần cho điều tra.

Không giả định artifact nội bộ là an toàn để public. Quyền truy cập nội bộ cũng cần theo nguyên tắc least privilege và thời hạn lưu.

## 10. Quản lý test data và credential giả lập

Test nên dùng dữ liệu tổng hợp và credential riêng cho môi trường kiểm thử. Không sao chép production password, access token, private key hoặc session cookie vào fixture để làm test “giống thật”.

Các lựa chọn phù hợp:

- Tạo test account riêng, quyền tối thiểu và dữ liệu không thuộc người dùng thật.
- Dùng sandbox credential do nhà cung cấp cấp, tách biệt với production.
- Dùng fake token hoặc stub ở unit/component test khi không cần xác thực thật.
- Dùng database credential tạm thời hoặc dynamic credential cho integration job.
- Dùng synthetic PII và dữ liệu thanh toán giả theo quy tắc test.
- Reset hoặc expire credential sau test nếu nền tảng hỗ trợ.

Token giả vẫn nên có định dạng rõ để secret scanner không nhầm với credential thật, hoặc được cấu hình allowlist có kiểm soát. Không dùng một token thật nhưng hết hạn làm fixture công khai; credential cũ có thể vẫn còn quyền ở hệ thống khác hoặc tiết lộ cấu trúc nhạy cảm.

## 11. Kiểm soát quyền truy cập và phạm vi secret

Áp dụng nguyên tắc least privilege:

- Một test job chỉ có quyền gọi API và tài nguyên cần cho test đó.
- Credential chỉ có quyền trên project, tenant, namespace hoặc database test.
- Không dùng quyền administrator nếu test chỉ cần đọc hoặc ghi một nhóm tài nguyên.
- Tách secret theo môi trường: local, CI, integration, staging và production.
- Giới hạn thời gian sống và khả năng tái sử dụng.
- Tách quyền đọc secret, sửa secret và quản trị policy.
- Ghi audit log cho truy cập và thay đổi credential.
- Review quyền định kỳ và thu hồi credential không còn owner hoặc mục đích.

Nếu nhiều test dùng chung một credential, một test bị xâm nhập có thể ảnh hưởng toàn bộ suite. Khi có thể, cấp credential theo job/run hoặc worker để giảm blast radius. Với test song song, tránh để worker chia sẻ một tài khoản có trạng thái mutable nếu điều đó gây tranh chấp hoặc khó truy vết.

## 12. Quản lý secret trong container, image và build artifact

Không truyền secret bằng Docker build argument hoặc ghi secret vào layer của image. Build argument có thể xuất hiện trong metadata, build history hoặc cache tùy builder; file được copy rồi xóa ở layer sau vẫn có thể tồn tại trong layer trước.

Nguyên tắc:

- Build image không cần credential runtime nếu có thể.
- Dùng secret mount được hỗ trợ bởi build system khi cần credential trong lúc build, với scope và lifetime giới hạn.
- Không COPY file `.env`, private key hoặc vault export vào image.
- Không để secret trong package, source map, test bundle hoặc generated config.
- Kiểm tra image layer, package content và artifact trước khi publish.
- Tránh ghi secret vào cache được chia sẻ giữa project hoặc tenant khác nhau.
- Dùng runtime injection từ secret manager hoặc orchestrator.

Một file secret bị xóa trong Dockerfile sau khi đã thêm vào layer không được xem là đã loại bỏ. Cần loại bỏ secret khỏi quá trình build, xây lại image sạch và thu hồi credential nếu giá trị đã từng được đưa vào artifact.

## 13. Secret scanning trong quy trình phát triển

Secret scanning giúp phát hiện credential vô tình được thêm vào source hoặc artifact. Có thể triển khai ở nhiều điểm:

| Điểm kiểm tra | Mục tiêu | Hành động khi phát hiện |
|---|---|---|
| Pre-commit/local hook | Chặn sớm trước khi commit | Ngăn commit, chỉ cách chuyển sang secret manager |
| Pull request | Quét diff và file mới | Chặn merge theo policy, tạo finding có owner |
| CI repository scan | Quét source tree và lịch sử theo lịch | Phân loại finding và xác định secret còn hiệu lực |
| Container/package scan | Kiểm tra layer, bundle và package | Chặn publish hoặc gỡ artifact có secret |
| Artifact/report scan | Phát hiện credential trong log, report và file đính kèm | Hạn chế truy cập, redaction và xử lý incident |
| Public repository monitoring | Phát hiện secret bị công khai | Thu hồi ngay, điều tra và làm sạch lịch sử theo quy trình |

Scanner có thể có false positive và false negative. Không được bỏ qua finding chỉ vì tên file là test fixture; cần xác minh đó là placeholder rõ ràng hay credential có thể sử dụng. Allowlist phải giới hạn theo fingerprint, file, rule và thời hạn; không tạo ignore rộng cho toàn thư mục test hoặc báo cáo.

Secret scanning không thay thế thiết kế quyền truy cập. Một secret có thể bị lộ qua runtime log hoặc memory mà source scanner không nhìn thấy.

## 14. Phát hiện secret đã bị commit hoặc public

Nếu secret bị commit, xóa dòng khỏi file ở commit tiếp theo chưa đủ. Credential có thể vẫn tồn tại trong Git history, fork, clone, cache, pull request diff, artifact và mirror.

Quy trình xử lý:

1. Xác định loại secret, hệ thống đích, owner và phạm vi quyền.
2. Đánh giá credential còn hiệu lực hay đã bị thu hồi; không thử sử dụng nó để “xác nhận” bằng cách đăng nhập nếu không được phép.
3. Thu hồi hoặc rotate ngay theo mức độ rủi ro; ưu tiên giảm khả năng sử dụng trước khi làm sạch lịch sử.
4. Kiểm tra audit log để xác định truy cập bất thường trong khoảng thời gian có thể bị lộ.
5. Xác định mọi nơi secret đã xuất hiện: repository history, branch, fork, CI logs, cache, artifact, report, package và public link.
6. Hạn chế quyền truy cập hoặc gỡ artifact công khai theo quy trình incident.
7. Làm sạch history và bản sao theo chính sách repository; phối hợp với người có trách nhiệm vì rewrite history ảnh hưởng clone và branch khác.
8. Quét lại toàn bộ nơi có thể chứa giá trị và xác minh secret cũ không còn sử dụng được.
9. Ghi incident, nguyên nhân gốc, phạm vi ảnh hưởng và biện pháp ngăn tái diễn.

Thứ tự ưu tiên là vô hiệu hóa credential bị lộ, sau đó mới làm sạch bản sao. Việc rewrite Git history không thể đảm bảo xóa mọi clone, cache hoặc bản tải xuống; rotate/revoke mới làm giá trị cũ mất khả năng cấp quyền.

## 15. Rotation và vòng đời secret

Secret cần owner, mục đích, scope, thời hạn và quy trình thay thế. Một lifecycle có thể gồm:

1. **Provision:** tạo secret trong secret manager với quyền tối thiểu.
2. **Distribute:** cấp reference hoặc credential tạm thời cho workload được phép.
3. **Use:** chỉ dùng trong job/process cần thiết; không ghi giá trị vào log hoặc artifact.
4. **Monitor:** theo dõi truy cập, expiry, lỗi xác thực và hành vi bất thường.
5. **Rotate:** tạo giá trị mới, cập nhật consumer, xác minh hoạt động rồi vô hiệu hóa giá trị cũ.
6. **Revoke:** thu hồi ngay khi nghi ngờ bị lộ hoặc không còn cần thiết.
7. **Audit/retire:** ghi lịch sử và xóa reference/permission không còn sử dụng.

Với secret được rotate định kỳ, tránh đổi đồng loạt không có kế hoạch vì có thể làm gián đoạn test và release. Dùng quy trình overlap ngắn khi nền tảng hỗ trợ: tạo credential mới, chuyển consumer, xác minh, rồi thu hồi credential cũ. Nếu secret bị lộ, không kéo dài overlap quá mức cần thiết.

## 16. Thiết kế test để xác minh không rò rỉ secret

Có thể thêm kiểm tra bảo mật cho chính pipeline và test harness:

- Tạo canary token giả, không có quyền thật, để xác minh logger và reporter có redaction.
- Gửi request có header giả lập rồi kiểm tra report không chứa giá trị canary.
- Tạo exception chứa marker nhạy cảm trong môi trường thử nghiệm và xác minh output được mask.
- Kiểm tra screenshot/video không chụp giá trị trong field nhạy cảm.
- Quét artifact sau test bằng secret scanner.
- Kiểm tra image/package không chứa file `.env`, private key hoặc secret pattern.
- Xác minh job từ fork không nhận được secret của protected environment.
- Kiểm tra quyền service account chỉ đủ cho test scope.

Canary token phải là dữ liệu giả không có quyền truy cập, được tạo riêng cho kiểm thử redaction và không trùng với credential thật. Test không được phát tán marker ra hệ thống công khai nếu nó có thể gây cảnh báo hoặc tiết lộ thông tin nội bộ.

## 17. Những sai lầm thường gặp

- Hardcode token hoặc password trong source, test hoặc fixture.
- Cho rằng `.gitignore` loại bỏ secret đã được commit.
- Dùng cùng credential cho local, CI, staging và production.
- Đưa secret vào Docker build argument hoặc container layer.
- Tin rằng CI masking bảo vệ được mọi dạng encoded/partial output.
- Cấp secret cho workflow từ fork hoặc mã chưa được tin cậy.
- Dump toàn bộ environment hoặc request/response để debug.
- Upload HAR, screenshot, video hoặc trace mà không kiểm tra dữ liệu nhạy cảm.
- Chỉ xóa secret khỏi file mà không rotate/revoke credential.
- Dùng allowlist scanner quá rộng khiến finding thật bị bỏ qua.
- Để credential không có owner, expiry hoặc rotation policy.
- Đưa production data/credential vào test sandbox để tăng tính chân thực.

## 18. Checklist trước khi chạy test và công bố artifact

- [ ] Source code, workflow, fixture và tài liệu không chứa secret thật.
- [ ] File `.env` và key cục bộ không được track; file mẫu chỉ có placeholder.
- [ ] Secret được lấy từ secret manager hoặc workload identity có kiểm soát.
- [ ] Credential có scope, environment, owner và lifetime phù hợp.
- [ ] Job từ fork hoặc mã không tin cậy không nhận protected secret.
- [ ] Không truyền secret qua command-line argument, shell history hoặc debug output khi có lựa chọn an toàn hơn.
- [ ] Logger và reporter che Authorization, cookie, token, password và connection string.
- [ ] Screenshot, video, HAR, trace, crash dump và test report được kiểm tra trước khi upload.
- [ ] Test data là synthetic/sandbox; không chứa production credential.
- [ ] Image, package, cache và artifact không chứa secret trong layer hoặc bundle.
- [ ] Secret scanning chạy ở các điểm phù hợp và finding có owner xử lý.
- [ ] Allowlist có phạm vi hẹp, lý do và thời hạn review.
- [ ] Rotation/revocation và incident response đã được xác định.
- [ ] Artifact chỉ chia sẻ với người cần thiết, có thời hạn và audit.
- [ ] Có test canary để xác minh redaction và quyền truy cập pipeline.

## 19. Ví dụ quy trình an toàn cho một integration test

Giả sử integration test cần gọi payment sandbox. Một luồng phù hợp:

1. Developer chạy unit test bằng stub, không cần credential.
2. Pull request chạy static test và contract test không cần secret.
3. Sau khi code được chấp thuận theo policy, job protected trong CI xác thực bằng workload identity.
4. Job lấy credential ngắn hạn chỉ có quyền trên sandbox project.
5. Test nhận credential qua secret injection; logger mask header và response nhạy cảm.
6. Test report chỉ ghi test ID, status, request correlation ID và kết quả đã redact.
7. Artifact scan kiểm tra log, report và bundle trước khi upload.
8. Job kết thúc, credential hết hạn hoặc bị thu hồi; workspace nhạy cảm được dọn theo chính sách runner.
9. Dashboard giữ run ID, secret reference/version và environment metadata, không giữ secret value.

Luồng này giúp nhóm truy vết được credential loại nào và môi trường nào đã được dùng mà không đưa giá trị bí mật vào báo cáo. Nếu test cần điều tra sâu, giữ trace đã lọc trong kho hạn chế truy cập và thời hạn lưu ngắn theo chính sách.

## 20. Checklist xử lý khi phát hiện secret bị lộ

- [ ] Ghi nhận nơi phát hiện, thời điểm, repository/artifact/report và loại secret.
- [ ] Xác định owner, hệ thống đích, quyền và phạm vi có thể bị ảnh hưởng.
- [ ] Thu hồi hoặc rotate credential theo mức độ khẩn cấp.
- [ ] Kiểm tra audit log và truy cập đáng ngờ.
- [ ] Liệt kê branch, fork, clone, CI log, cache, artifact, package và public copy có thể chứa secret.
- [ ] Hạn chế quyền truy cập hoặc gỡ bản public theo quy trình incident.
- [ ] Làm sạch lịch sử và bản sao theo quy trình có phối hợp.
- [ ] Quét lại và xác minh credential cũ không còn hiệu lực.
- [ ] Cập nhật test, scanner, redaction hoặc policy đã thất bại.
- [ ] Ghi nguyên nhân gốc, phạm vi ảnh hưởng và hành động phòng ngừa.

Giữ secret bên ngoài source, báo cáo và artifact công khai là yêu cầu xuyên suốt vòng đời kiểm thử. Secret manager, workload identity, quyền tối thiểu và credential ngắn hạn giảm nguy cơ lộ; redaction, scanning và kiểm tra artifact ngăn dữ liệu nhạy cảm đi vào nơi chia sẻ; rotation/revocation và audit giúp xử lý khi sự cố xảy ra. Khi mỗi job chỉ nhận đúng credential cần thiết và mọi bằng chứng được kiểm tra trước khi công bố, nhóm có thể duy trì khả năng tái lập và truy vết mà không biến report hoặc artifact thành một kênh phát tán bí mật.
