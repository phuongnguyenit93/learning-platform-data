# Tránh lưu bí mật trong template, Git, artifact và lịch sử công việc

Template, repository, pipeline và lịch sử công việc là những nơi thường xuyên được chia sẻ trong quá trình phát triển phần mềm. Chúng giúp developer khởi tạo service nhanh, review thay đổi, build artifact và phối hợp xử lý sự cố. Tuy nhiên, nếu password, API token, private key, certificate private key hoặc connection string có credential bị ghi vào các nơi này, bí mật có thể tồn tại lâu hơn nhiều so với thời gian cần dùng. Một token bị xóa khỏi file hiện tại vẫn có thể nằm trong Git history, pull request diff, build log, cache, container layer, artifact, test report hoặc bản sao được tải về.

Trong Internal Developer Platform (IDP), template và pipeline là đường đi tiêu chuẩn để tạo project, cấp tài nguyên và triển khai. Vì vậy, nền tảng cần thiết kế golden path sao cho developer chỉ nhận được tham chiếu tới secret hoặc credential ngắn hạn, còn giá trị bí mật được cấp từ secret manager hoặc workload identity tại thời điểm sử dụng. Quy tắc này phải được áp dụng xuyên suốt vòng đời: từ template ban đầu, commit và review, build/test, đóng gói artifact, triển khai, tới log và lịch sử job.

Bài viết giải thích loại dữ liệu nào được xem là bí mật, cách chúng vô tình lọt vào template/Git/artifact/job history, cách thiết kế luồng tham chiếu và cấp phát an toàn, các biện pháp prevention/scanning, xử lý khi secret đã bị lộ và cách đo hiệu quả bảo vệ. Mục tiêu là để developer vẫn tự phục vụ được dự án và pipeline mà không phải sao chép credential vào những nơi khó kiểm soát.

## Nhận diện bí mật và nơi có thể bị lộ

Secret là dữ liệu cho phép xác thực, ký, giải mã hoặc truy cập tài nguyên mà người không được phép không nên sở hữu. Không phải mọi cấu hình đều là secret: hostname nội bộ hoặc tên queue có thể là metadata; password, token hoặc private key dùng để truy cập queue đó là secret. Một số giá trị ban đầu không nhạy cảm nhưng trở nên nhạy cảm khi kết hợp với thông tin khác, ví dụ URL có username/password hoặc signed URL chứa token trong query string.

### Những loại dữ liệu cần bảo vệ

| Loại | Ví dụ | Vì sao nhạy cảm |
| --- | --- | --- |
| Password / passphrase | Database password, service account password | Có thể cho phép đăng nhập trực tiếp |
| API key / access token | Cloud key, SaaS token, personal access token | Có thể cấp quyền đọc, ghi hoặc quản trị API |
| Refresh token / session cookie | OAuth refresh token, session cookie | Có thể duy trì phiên truy cập lâu dài |
| Private key | SSH key, TLS private key, signing key | Có thể giả mạo identity hoặc ký artifact |
| Client certificate credential | Certificate kèm private key | Có thể xác thực workload hoặc người dùng |
| Connection string có credential | `postgres://user:password@host/db` | Gói cả endpoint và thông tin xác thực |
| Encryption key / data key | KMS key material, application encryption key | Có thể giải mã dữ liệu được bảo vệ |
| Recovery code / bootstrap secret | Initial admin password, one-time setup token | Có thể mở quyền cao trong giai đoạn khởi tạo |
| Signed URL / temporary credential | URL download có chữ ký, cloud STS token | Có thể cho phép truy cập tài nguyên trong thời hạn nhất định |

Secret cần được phân loại theo khả năng và phạm vi truy cập. Một token chỉ đọc repository có mức ảnh hưởng khác với cloud administrator key; một credential development khác với production database credential. Tuy nhiên, token scope nhỏ vẫn là secret và cần được bảo vệ, theo dõi expiry và thu hồi khi không còn cần.

### Phân biệt secret value, reference và metadata

IDP nên giúp developer phân biệt ba loại thông tin:

| Loại | Ví dụ | Có thể đưa vào Git/template không? |
| --- | --- | --- |
| Secret value | Password, token, private key, certificate private key | Không |
| Secret reference | `secret://payments/dev/database` hoặc tên secret manager path | Có, nếu reference không tự cấp quyền và không chứa value |
| Non-secret configuration | Hostname, database name, timeout, feature flag không nhạy cảm | Có thể, theo policy và phân loại dữ liệu |

Reference chỉ an toàn khi người đọc không thể dùng riêng reference để lấy secret. Secret manager phải xác thực principal, kiểm tra authorization theo project/environment/resource và ghi audit. Nếu URL reference chứa embedded token hoặc một query parameter có quyền truy cập, nó không còn là reference thuần túy.

### Bề mặt rò rỉ trong vòng đời phần mềm

Secret có thể xuất hiện ở nhiều lớp:

- template scaffold, example config, `.env.example` và file mặc định;
- source code, commit, branch, tag, Git history và pull request diff;
- issue, review comment, wiki, chat, ticket hoặc tài liệu vận hành;
- pipeline variable, command line, environment dump và shell trace;
- build log, test output, stack trace, debug report và screenshot;
- container build argument, image layer, package và compiled bundle;
- artifact registry, build cache, test report và release attachment;
- deployment manifest, IaC state, rendered configuration và Helm output;
- job history, workflow summary, annotation và retained runner workspace;
- observability log, trace attribute, crash dump và support bundle.

Một secret có thể bị sao chép tự động qua nhiều hệ thống. Ví dụ, developer commit `.env`, CI checkout repository, build job đóng gói cả workspace, artifact được upload, job log hiển thị lệnh chạy và người khác tải artifact về. Xóa file khỏi branch mới không loại bỏ các bản sao đã được tạo.

## Quy tắc thiết kế: đưa reference vào source, lấy value khi runtime

Nguyên tắc cơ bản là source code và template mô tả secret cần dùng, còn secret manager hoặc identity provider cung cấp giá trị cho principal được phép tại thời điểm chạy. Điều này giúp tránh việc credential bị nhân bản qua repository, build artifact và lịch sử job.

### Mô hình truy cập an toàn

Một luồng phổ biến:

1. Developer tạo service từ template của IDP.
2. Template sinh tên secret reference theo project và environment; không sinh password thật.
3. Workload hoặc pipeline xác thực bằng workload identity.
4. Secret broker/manager xác minh issuer, subject, audience và resource scope.
5. Policy kiểm tra principal có được đọc secret cụ thể không.
6. Secret được cấp dưới dạng credential ngắn hạn hoặc mount vào nơi cần dùng.
7. Ứng dụng sử dụng credential mà không ghi value vào log hoặc artifact.
8. Credential hết hạn, được rotate hoặc revoke theo lifecycle.

```mermaid
sequenceDiagram
    participant Dev as Developer
    participant IDP as Developer Platform
    participant Repo as Git Repository
    participant CI as CI Workload
    participant IAM as Identity Provider
    participant SM as Secret Manager
    participant App as Application
    Dev->>IDP: Tạo service từ template
    IDP->>Repo: Sinh secret reference và config không nhạy cảm
    Dev->>Repo: Commit source
    CI->>IAM: Xác thực workload identity
    IAM-->>CI: Token có subject/audience/scope
    CI->>SM: Yêu cầu secret được phép
    SM->>IAM: Xác minh identity và policy
    SM-->>CI: Credential ngắn hạn hoặc secret mount
    CI->>App: Deploy artifact cùng secret reference
    App->>SM: Lấy credential qua workload identity khi runtime
```

Sơ đồ thể hiện một mô hình khái niệm. Cơ chế cụ thể có thể dùng OIDC federation, cloud workload identity, Kubernetes service account, secret broker hoặc agent/CSI driver. Dù triển khai bằng cách nào, source và artifact không được chứa secret value.

### Tách quyền của developer, pipeline và workload

Không nên dùng cùng một token cho người phát triển, build job và ứng dụng chạy production. Mỗi principal có nhiệm vụ và vòng đời khác nhau:

| Principal | Nhu cầu | Credential phù hợp |
| --- | --- | --- |
| Developer | Tạo project, đọc tài liệu, debug trong phạm vi được giao | SSO/OIDC và quyền truy cập cá nhân; không dùng token cá nhân làm runtime credential |
| CI build job | Checkout source, build và publish artifact | Workload identity với quyền registry/build tối thiểu |
| CI deploy job | Deploy artifact vào environment được phép | Identity riêng theo service/environment và approval context |
| Application workload | Kết nối database, queue, storage hoặc API | Workload identity hoặc credential ngắn hạn từ secret manager |
| Platform controller | Provision resource và áp dụng policy | Service identity giới hạn theo operation và resource |

Build job không cần quyền đọc production database chỉ để compile code. Deploy job không cần quyền quản trị toàn bộ cloud account nếu chỉ triển khai một service. Workload production không nên dùng personal access token của developer.

## Tránh secret trong template và project scaffold

Template là điểm khởi đầu cho nhiều repository, nên một secret bị đưa vào template có thể lan tới hàng trăm project. Platform team cần kiểm soát cả file mẫu, generator, template variable và hướng dẫn đi kèm.

### Template chỉ chứa placeholder và reference

Ví dụ cấu hình an toàn:

```yaml
database:
  host: ${DATABASE_HOST}
  name: ${DATABASE_NAME}
  credentialRef: secret://payments/${ENVIRONMENT}/ledger-db
```

Ví dụ này chứa endpoint và reference được resolve theo environment. Secret manager vẫn phải kiểm tra identity và policy; biết chuỗi `credentialRef` không cấp quyền đọc credential.

Một file `.env.example` có thể mô tả tên biến và giá trị giả:

```dotenv
DATABASE_HOST=localhost
DATABASE_NAME=ledger_dev
DATABASE_USER=example_user
DATABASE_PASSWORD=replace-with-local-test-value
```

Giá trị ví dụ phải là dữ liệu giả không thể đăng nhập vào hệ thống thật. Tránh sao chép password development đang hoạt động vào file example chỉ vì nó tiện cho onboarding.

### Các anti-pattern trong template

| Anti-pattern | Rủi ro | Cách thay thế |
| --- | --- | --- |
| Sinh `.env` chứa credential thật | Mỗi repository mới nhận một bản sao secret | Sinh file local từ secret manager hoặc dev credential broker |
| Hard-code default admin password | Nhiều project dùng chung credential | Bootstrap bằng one-time token hoặc identity federation |
| Đặt cloud access key trong `values.yaml` | Secret bị commit hoặc đóng gói trong chart | Dùng workload identity và secret reference |
| Tạo private key trong generator rồi ghi ra repository | Private key có thể nằm trong Git history | Tạo key tại nơi sử dụng, giữ trong KMS/HSM/secret manager |
| Dùng placeholder trông như token thật | Scanner có thể bỏ sót hoặc developer thay sai | Dùng marker rõ ràng và kiểm tra secret thật khi provision |
| Đưa secret vào README để onboarding dễ hơn | Tài liệu có thể được chia sẻ rộng và lưu lâu | Hướng dẫn cách lấy quyền và reference an toàn |
| Copy pipeline variable vào config file | Value có thể đi vào artifact | Inject tại runtime hoặc mount secret có scope |

### Generator và template input

Template engine có thể nhận input như project name, owner, region và environment. Nếu form cho nhập password hoặc token, cần cân nhắc vì input có thể được lưu trong generator history, operation record, telemetry hoặc audit. Tốt hơn là form chỉ nhận secret reference hoặc tạo secret qua một workflow riêng, nơi value được gửi trực tiếp tới secret manager với kiểm soát phù hợp.

Nếu bắt buộc nhận secret bootstrap, giao diện phải:

- dùng kênh truyền mã hóa và không ghi request body vào log;
- không lưu value trong template render history;
- không echo value trong error message hoặc operation output;
- chuyển value trực tiếp tới secret manager;
- chỉ trả secret reference và trạng thái thành công;
- xóa buffer hoặc dữ liệu tạm theo thiết kế runtime;
- audit principal, action và target mà không ghi secret value.

Template output nên được scan trước khi tạo repository hoặc publish project. Không chỉ scan file `.yaml`; cần scan file sinh ra, hidden file, generated script và nội dung metadata.

## Tránh secret trong Git và lịch sử repository

Git lưu lịch sử thay đổi. Xóa một secret khỏi file hiện tại không loại bỏ secret khỏi commit cũ, branch khác, tag, fork hoặc pull request diff. Vì vậy, phòng ngừa trước commit quan trọng hơn việc chỉ sửa file sau khi lộ.

### Những nơi trong Git cần kiểm soát

- tracked file và untracked file được thêm vào commit;
- commit message và annotated tag;
- branch, release tag và merge commit;
- pull request diff, review comment và CI annotation;
- Git LFS object hoặc binary được track;
- fork, mirror, clone local và cached checkout;
- repository archive và source bundle;
- submodule hoặc generated file được commit.

`.gitignore` chỉ ngăn một số file chưa được track bị thêm tự động; nó không xóa file đã commit và không chặn developer dùng `git add -f`. Không được xem `.gitignore` là cơ chế bảo mật.

### Secret scanning trước và sau khi push

Một chiến lược nhiều lớp gồm:

1. **IDE/pre-commit scan:** cảnh báo ngay khi developer chuẩn bị commit.
2. **Server-side push protection:** chặn push nếu phát hiện credential có độ tin cậy cao theo policy.
3. **Pull request scan:** quét diff và nội dung liên quan trước merge.
4. **Repository history scan:** phát hiện secret đã tồn tại trong commit cũ hoặc branch khác.
5. **Periodic scan:** quét định kỳ vì pattern, key và advisory có thể thay đổi.
6. **Runtime monitoring:** phát hiện credential bị sử dụng bất thường hoặc đã bị thu hồi.

Scanner có thể tạo false positive và false negative. Kết quả cần có loại detector, confidence, secret type, vị trí và hướng xử lý. Không nên cho phép developer tự đánh dấu mọi finding là false positive mà không có owner hoặc lý do. Với secret thật, bước đầu tiên là revoke/rotate; việc xóa khỏi Git history là bước bổ sung để giảm khả năng tái sử dụng.

### Nếu secret đã được commit

Hãy coi secret là đã bị lộ, kể cả repository private hoặc commit chỉ tồn tại trong thời gian ngắn.

1. Xác định loại secret, owner, scope, environment và quyền mà nó cấp.
2. Revoke hoặc rotate credential tại issuer/provider; không chờ xóa commit.
3. Kiểm tra audit log để xác định credential có bị sử dụng bất thường không.
4. Cập nhật secret manager và workload/pipeline consumer.
5. Quét repository, branch, tag, fork, PR, mirror và artifact liên quan.
6. Nếu cần, làm sạch Git history theo quy trình phối hợp với owner.
7. Thông báo người đang clone/fork để họ đồng bộ lại history đã sửa.
8. Xác minh pipeline và deployment hoạt động với credential mới.
9. Ghi incident, root cause và biện pháp phòng ngừa.

Rewriting history có thể làm thay đổi commit hash và ảnh hưởng branch/fork đang hoạt động. Cần phối hợp trước khi force-push. History rewrite không làm credential cũ an toàn trở lại; rotate/revoke vẫn là ưu tiên.

### Ví dụ kiểm tra trước commit

Một pre-commit hook có thể gọi secret scanner và từ chối commit khi finding có độ tin cậy cao. Cơ chế này cải thiện feedback nhưng có thể bị bỏ qua nếu chỉ chạy trên máy developer. Server-side push protection và CI scan vẫn cần được duy trì.

```bash
# Ví dụ khái niệm: chạy scanner trước khi commit
secret-scanner scan --staged --fail-on-high-confidence
```

Lệnh và cờ cụ thể tùy scanner được tổ chức lựa chọn. Không đưa token scanner hoặc credential có quyền rộng vào hook repository.

## Tránh secret trong CI/CD log và lịch sử job

CI/CD thường xử lý secret để deploy hoặc tích hợp với dịch vụ bên ngoài. Pipeline có thể vô tình ghi value vào console output, command line, debug trace, environment dump, test report hoặc job summary. Log thường được lưu tập trung và nhiều người có quyền đọc hơn quyền đọc secret ban đầu.

### Các đường rò rỉ trong pipeline

| Đường rò rỉ | Ví dụ | Biện pháp |
| --- | --- | --- |
| Shell tracing | `set -x` in command sau khi biến đã được expand | Tắt tracing quanh thao tác có secret; không bật debug toàn cục |
| Echo/print | `echo $TOKEN` hoặc debug object chứa credential | Không in secret; redact output và review script |
| Command argument | Truyền password bằng `--password value` | Dùng file descriptor, stdin an toàn hoặc secret mount theo công cụ hỗ trợ |
| Environment dump | `env`, `printenv`, debug context | Không dump toàn bộ environment; giới hạn process và runner access |
| Test failure | Assertion hiển thị connection string hoặc request header | Redact exception và test report |
| HTTP debug | Dump request/response header | Che `Authorization`, cookie và token |
| Job summary/annotation | Ghi secret vào markdown hoặc error detail | Chỉ ghi reference, status và reason code |
| Cache/workspace | File credential còn trong runner workspace hoặc cache | Dùng ephemeral runner, cleanup và exclude secret path |
| Deployment output | Tool in rendered manifest có secret | Không render secret vào console; dùng reference/mount |
| Manual approval | Approval form hoặc job input lưu token | Không dùng job input làm nơi chứa secret value |

### Masking log chỉ là lớp phòng vệ bổ sung

CI platform thường hỗ trợ mask một số giá trị đã đăng ký. Tuy nhiên, masking không phải bảo đảm tuyệt đối:

- tool có thể encode, split hoặc biến đổi secret trước khi in;
- một phần secret hoặc derived value có thể không được mask;
- secret có thể xuất hiện trong command argument, trace hoặc artifact khác;
- masking rule có thể không nhận ra giá trị được tạo động;
- log có thể đã được gửi tới backend trước khi filter áp dụng.

Vì vậy, không chủ động in secret rồi trông chờ CI mask. Hãy ngăn output ngay từ script và chỉ dùng masking như defense-in-depth. Nếu secret đã xuất hiện trong log, xử lý như một incident và xác định mọi bản sao/retention.

### Tránh truyền secret qua command line

Command line có thể bị ghi vào shell history, process listing, audit log hoặc telemetry của runner. Một số công cụ hỗ trợ đọc credential từ file descriptor, stdin hoặc file được mount với permission chặt. Chọn cơ chế theo khả năng của tool và đảm bảo file tạm được xóa an toàn.

Không dùng query string URL để truyền token vì URL có thể xuất hiện trong proxy log, browser history, referer hoặc error trace. Dùng header hoặc cơ chế xác thực được hỗ trợ, đồng thời tránh ghi header vào debug output.

### Ví dụ pipeline sử dụng secret reference

Ví dụ dưới đây minh họa cách lấy credential từ secret manager bằng workload identity; pipeline không khai báo giá trị secret trong YAML:

```yaml
jobs:
  deploy-staging:
    permissions:
      id-token: write
      contents: read
    steps:
      - name: Checkout
        uses: actions/checkout@v4
      - name: Authenticate workload
        run: platform-auth login --audience secret-manager
      - name: Deploy
        env:
          DATABASE_CREDENTIAL_REF: secret://payments/staging/ledger-db
        run: platform-deploy --secret-ref "$DATABASE_CREDENTIAL_REF"
```

Đây là YAML giả định theo một CLI minh họa, không phải cấu hình trực tiếp cho một CI provider cụ thể. `id-token: write` chỉ nên cấp cho job cần federation; `platform-auth` phải đổi assertion lấy identity ngắn hạn và `platform-deploy` phải resolve reference qua policy. Không đặt secret value vào `env` hoặc command argument.

## Tránh secret trong artifact, image và build cache

Artifact thường được xem là sản phẩm build có thể chia sẻ và triển khai. Nếu secret lọt vào artifact, nó có thể được tải về, mirror, cache hoặc deploy qua nhiều môi trường. Việc xóa secret khỏi source sau đó không làm artifact cũ an toàn.

### Container image và build layer

Một lỗi thường gặp là dùng `ARG` hoặc `ENV` trong Dockerfile để truyền credential:

```dockerfile
# Không an toàn: giá trị có thể tồn tại trong build metadata/layer
ARG PACKAGE_TOKEN
RUN package-manager login --token "$PACKAGE_TOKEN"
```

Build argument hoặc environment có thể bị lộ qua build metadata, history, process output hoặc layer tùy builder và cách sử dụng. Không dùng chúng như secret channel.

Với builder hỗ trợ secret mount, có thể dùng cơ chế mount tạm trong đúng build step:

```dockerfile
# Cần builder hỗ trợ secret mount; secret không được ghi vào image layer
RUN --mount=type=secret,id=package_config \
    package-manager install --config /run/secrets/package_config
```

Lệnh build tương ứng cần truyền secret từ secret store hoặc CI secret mount theo cơ chế của builder. Không copy file secret vào build context. Cần kiểm tra tool không sao chép credential vào package config, cache hoặc output sau khi hoàn tất.

### Các loại artifact cần quét

- container image và từng layer;
- package archive, wheel, jar, npm bundle và compiled frontend asset;
- Helm chart, rendered manifest và deployment bundle;
- Terraform plan/state export và IaC package;
- test report, coverage report, crash dump và debug symbols;
- build cache, dependency cache và workspace snapshot;
- release attachment, SBOM metadata và provenance payload;
- backup hoặc export được tạo bởi pipeline.

Quét file nén cần kiểm tra nội dung sau khi giải nén và có giới hạn chống archive bomb. Quét binary cần scanner phù hợp với định dạng; secret có thể được embed trong source map, compiled JavaScript hoặc string resource. Một scan chỉ tìm pattern trong file text không đủ cho mọi artifact.

### IaC state và plan artifact

Infrastructure as Code có thể lưu secret value trong state hoặc plan dù source chỉ chứa reference. Ví dụ provider có thể đọc password rồi ghi giá trị vào state, hoặc output được đánh dấu sensitive nhưng vẫn tồn tại trong file state.

Biện pháp:

- lưu state trong backend được mã hóa, có access control và audit;
- không upload state/plan vào artifact registry hoặc job summary công khai;
- giới hạn ai được tải plan và state;
- không coi thuộc tính `sensitive` là mã hóa; nó thường chỉ che hiển thị ở một số output;
- ưu tiên provider/data source không cần đưa secret value vào state nếu có thể;
- redact output và tránh `terraform show`/debug dump vào log rộng;
- áp dụng retention, backup và incident response cho state như dữ liệu nhạy cảm.

Nếu plan cần được review, chia sẻ metadata và diff cần thiết qua hệ thống có quyền phù hợp; không gửi toàn bộ state hoặc secret-bearing plan qua ticket/comment chung.

### Kiểm soát build context và cache

Docker build context có thể bao gồm mọi file trong thư mục được gửi tới builder. `.dockerignore` giúp loại file như `.env`, private key và local credential khỏi context, nhưng cần kiểm tra thực tế và không thay thế việc giữ secret ngoài workspace.

Cache cần được phân quyền theo project và trust boundary. Không cho pull request từ fork không tin cậy đọc cache có thể chứa dữ liệu hoặc credential của protected build. Ephemeral runner nên cleanup workspace, temp file và credential mount sau job.

## Tránh secret trong lịch sử công việc và công cụ cộng tác

Job history không chỉ là console log. Nhiều nền tảng lưu input parameter, environment metadata, workflow summary, output variable, artifact, annotation, approval comment và link tới hệ thống ngoài. Ticket, issue, chat và tài liệu hỗ trợ cũng có thể lưu secret vô thời hạn.

### Những nơi dễ bị bỏ quên

| Nơi lưu | Cách secret có thể xuất hiện | Cách xử lý |
| --- | --- | --- |
| Job input/parameter | Người chạy nhập token vào form | Chỉ nhận secret reference hoặc dùng secure input không lưu history |
| Workflow output | Step ghi secret ra output variable | Không export secret thành output; truyền reference hoặc credential ngắn hạn |
| Job summary | Script chèn full environment/config | Chỉ ghi status, resource ID và reference đã redact |
| Approval comment | Người review paste credential để hỗ trợ | Dùng secure support channel và rotate nếu đã paste |
| Issue/PR comment | Log hoặc curl command chứa token | Redact, xóa/ẩn theo khả năng và revoke credential |
| Chat/ticket | Gửi password để “debug nhanh” | Dùng secret sharing có kiểm soát nếu được phép; không gửi value qua chat thường |
| Shell history | Command chứa password hoặc token | Không đặt secret trên command line; xử lý history theo policy |
| Runner cache | Credential file còn lại sau job | Ephemeral runner, cleanup và cache allowlist |
| Artifact download | Log/report được đóng gói cùng build | Scan và kiểm soát quyền/retention |
| Browser history | Token trong URL hoặc signed link | Không dùng query string cho credential; link ngắn hạn và scope nhỏ |

### Job history cần lưu gì?

Job history hữu ích để tái dựng kết quả: ai chạy, pipeline revision nào, artifact nào được tạo, resource nào bị thay đổi, gate nào đạt và lỗi gì xảy ra. Nó không cần lưu password hoặc token để đạt mục đích đó.

Nên lưu:

- principal và workload identity reference;
- run ID, source revision và pipeline definition revision;
- operation ID, resource ID và artifact digest;
- secret reference hoặc credential version ID nếu cần audit;
- trạng thái, reason code và error classification;
- timestamp, approval reference và correlation ID.

Không lưu:

- secret value, private key hoặc raw token;
- toàn bộ environment dump;
- request header/cookie chứa credential;
- full rendered manifest có secret;
- command line chứa password;
- debug snapshot hoặc memory dump không được kiểm soát.

Nếu nền tảng cần giữ input nhạy cảm cho một operation, value phải được lưu trong secret vault với quyền, retention và audit riêng; job history chỉ giữ reference. Việc mã hóa job database không thay thế nguyên tắc data minimization.

## Quản lý secret theo môi trường và vòng đời

Không dùng chung một secret cho development, test, staging và production. Mỗi environment cần identity, credential, scope và rotation policy phù hợp. Điều này giúp hạn chế blast radius khi secret của môi trường thử nghiệm bị lộ.

### Tách secret theo project và environment

Một naming convention có thể gồm:

```text
<organization>/<project>/<environment>/<service>/<purpose>

engineering/payments/development/ledger-api/database
engineering/payments/staging/ledger-api/database
engineering/payments/production/ledger-api/database
```

Tên path chỉ là tổ chức metadata. Secret manager vẫn phải kiểm tra identity và policy, không cấp quyền chỉ vì client đoán được tên. Workload identity `ledger-api` trong staging không được đọc secret production chỉ bằng cách đổi path trong cấu hình.

### Ưu tiên credential ngắn hạn

Khi dịch vụ hỗ trợ, ưu tiên:

- OIDC federation để workload đổi identity token thành credential cloud ngắn hạn;
- database authentication bằng IAM hoặc token có TTL;
- certificate ngắn hạn do internal CA cấp;
- dynamic secret do broker tạo riêng cho workload;
- signed URL có thời hạn và quyền tối thiểu.

Nếu hệ thống legacy chỉ hỗ trợ password tĩnh, đặt password trong secret manager, giới hạn principal đọc, rotate theo lịch hoặc theo sự kiện và theo dõi việc sử dụng. Không đưa password vào template để giải quyết hạn chế của hệ thống legacy.

### Rotation và revocation

Secret lifecycle cần có owner, creation time, expiry/rotation schedule, consumer và trạng thái. Khi rotate:

1. Tạo credential mới hoặc cập nhật key tại issuer.
2. Cấp secret mới qua secret manager.
3. Cập nhật workload/consumer theo cơ chế an toàn.
4. Xác minh kết nối và health.
5. Thu hồi credential cũ.
6. Kiểm tra audit để xác nhận không còn sử dụng credential cũ.
7. Cập nhật metadata và thông báo nếu có downtime hoặc hành động cần thiết.

Với key pair hoặc certificate, cần quản lý cả public certificate, private key, chain, expiry và trust store. Khi private key lộ, việc chỉ cấp certificate mới mà không revoke hoặc thay trust relationship có thể không đủ.

## Policy và kiểm soát tự động trong IDP

IDP có thể ngăn secret xuất hiện ở các bước khác nhau bằng policy-as-code và kiểm tra ở server-side. Policy cần phân biệt loại dữ liệu, nơi lưu, principal, environment và hành động.

### Các gate gợi ý

| Điểm kiểm tra | Quy tắc | Hành động |
| --- | --- | --- |
| Template publish | Không chứa secret value hoặc credential mặc định | Deny publish và chỉ rõ file/field |
| Project generation | Output không chứa secret; input nhạy cảm chỉ qua secure workflow | Chặn tạo project hoặc chuyển secret tới vault |
| Git push / PR | Secret scanner finding theo confidence/severity | Block push/merge hoặc yêu cầu xử lý |
| CI configuration | Không echo, dump environment hoặc truyền secret qua command line | Policy warning/deny theo mức rủi ro |
| Build | Không đưa secret vào build context/layer/cache | Fail build và giữ evidence đã redact |
| Artifact publish | Scan artifact và metadata trước publish | Quarantine hoặc deny |
| Deployment | Chỉ secret reference được phép theo project/environment | Deny deployment nếu identity/scope sai |
| Job history | Output/summary không chứa secret pattern hoặc raw environment | Redact, chặn lưu hoặc tạo incident |
| Runtime | Workload identity và secret access theo least privilege | Deny và audit truy cập ngoài scope |

### Ví dụ policy giả mã

```text
deny if template.contains_live_credential
deny if git_change.detected_secret and finding.confidence == "high"
deny if artifact.scan.has_unapproved_secret
deny if pipeline.command_exposes_secret
deny if deployment.secret_reference.environment != deployment.environment
allow if workload.identity is valid
  and secret.project == workload.project
  and secret.environment == workload.environment
  and secret.purpose in workload.allowed_secret_purposes
```

Đây là logic khái niệm. Policy thực tế cần xử lý false positive, exception có owner/expiry và evidence. Không nên cho phép một nhãn `secret-safe=true` do người dùng tự khai báo thay thế kết quả scan hoặc provenance đáng tin cậy.

### Exception phải có giới hạn

Một số artifact có thể chứa test fixture hoặc chuỗi trông giống token nhưng không có quyền truy cập. Exception cần:

- finding ID và file/line hoặc artifact digest;
- lý do kỹ thuật;
- người xác nhận và approver;
- phạm vi repository/pipeline;
- thời hạn hoặc điều kiện review;
- bằng chứng giá trị không phải credential đang hoạt động.

Không dùng exception toàn repository vô thời hạn chỉ để giảm cảnh báo. Khi exception hết hạn, scanner phải đánh giá lại.

## Xử lý sự cố khi phát hiện secret bị lộ

Khi phát hiện secret trong Git, log, artifact hoặc job history, ưu tiên vô hiệu hóa khả năng truy cập. Xóa nội dung khỏi nơi xuất hiện là cần thiết nhưng không thay thế revoke/rotation.

### Quy trình phản ứng

1. **Triage:** xác định secret type, owner, issuer, scope, environment và nơi phát hiện.
2. **Containment:** revoke/disable token hoặc key; giảm scope hoặc chặn principal nếu chưa thể rotate ngay.
3. **Impact assessment:** xác định thời gian secret có thể truy cập, ai có quyền đọc bản sao và liệu có dấu hiệu sử dụng bất thường.
4. **Rotation:** tạo credential mới và cập nhật consumer an toàn.
5. **Replica discovery:** tìm Git history, forks, mirrors, logs, artifact, cache, job history, ticket, chat và backup liên quan.
6. **Cleanup:** xóa hoặc hạn chế bản sao theo policy, làm sạch history khi cần và phối hợp owner của hệ thống lưu trữ.
7. **Verification:** kiểm tra credential cũ không còn hiệu lực, workload dùng credential mới và scanner không còn finding chưa xử lý.
8. **Audit/report:** ghi incident, timeline, affected resource, decision, approval và evidence.
9. **Prevention:** sửa template, pipeline, policy hoặc training gây ra sự cố.

Không đăng lại secret vào incident ticket để minh họa. Dùng secret fingerprint, detector ID, resource reference hoặc secure incident vault có quyền riêng. Không yêu cầu người phát hiện gửi giá trị secret đầy đủ qua chat.

### Xử lý theo nơi phát hiện

| Nơi phát hiện | Hành động ưu tiên |
| --- | --- |
| Template/repository | Rotate/revoke, chặn template publish, quét generated projects và xử lý Git history |
| Pull request/comment | Thu hồi credential, hạn chế quyền đọc nếu cần, xử lý diff/comment và các notification copy |
| CI log/job history | Rotate, giới hạn quyền log, xác định retention/replica và cleanup theo quy trình |
| Artifact/container image | Quarantine artifact, revoke credential, build artifact sạch với digest mới và cập nhật deployment |
| Build cache/runner workspace | Dừng/thu hồi runner nếu cần, xóa cache/workspace và kiểm tra job khác dùng chung |
| IaC state/plan | Giới hạn backend access, rotate secret, cập nhật state theo quy trình và kiểm tra bản backup |
| Ticket/chat/document | Hạn chế chia sẻ, xóa/ẩn nếu khả thi và xác định bản sao/export |
| Runtime/observability | Revoke, redact hoặc purge theo policy và kiểm tra access audit |

Nếu secret production bị lộ, đánh giá mức độ khẩn cấp theo quyền và dấu hiệu sử dụng; không chờ kết thúc phân tích nguyên nhân mới revoke. Nếu rotate có nguy cơ làm gián đoạn dịch vụ, phối hợp với owner để triển khai credential mới trước rồi thu hồi credential cũ trong cửa sổ an toàn.

## Quản lý quyền truy cập vào log, artifact và lịch sử job

Không phải mọi người có quyền xem pipeline đều cần quyền tải artifact hoặc xem raw log. Cần tách quyền đọc metadata, log đã redact, artifact và secret reference.

| Action | Quyền gợi ý | Kiểm soát |
| --- | --- | --- |
| Xem job status | `pipeline:read-status` | Project membership |
| Xem log đã redact | `pipeline:read-logs` | Project/environment scope |
| Tải artifact | `artifact:download` | Artifact classification và owner approval khi cần |
| Xem IaC plan/state | `iac:read-plan` / `iac:read-state` | Quyền riêng, audit và scope hẹp |
| Đọc secret | `secret:read` | Workload identity hoặc JIT grant; không suy ra từ log access |
| Quản lý pipeline variable | `pipeline:manage-config` | Separation of duties và audit |
| Xem security incident | `security:investigate` | Incident scope và data classification |

Artifact registry và CI platform cần hỗ trợ access log, retention và revoke download link khi cần. Với artifact đã tải xuống, tổ chức không thể thu hồi bản sao một cách chắc chắn; vì vậy cần hạn chế quyền tải và không đưa secret vào artifact ngay từ đầu.

## Ví dụ end-to-end: tạo và triển khai ledger-api bằng golden path

Một developer tạo service `ledger-api` từ template IDP và cần kết nối PostgreSQL staging, publish container image và deploy qua pipeline.

1. **Template:** IDP sinh source, Dockerfile, pipeline và cấu hình chứa secret reference `secret://payments/staging/ledger-db`; không có password hoặc token mặc định.
2. **Project setup:** repository được tạo với `.gitignore`, `.dockerignore`, pre-commit scanner và push protection theo policy.
3. **Developer workflow:** developer dùng SSO để truy cập repository; `.env.example` chỉ chứa placeholder giả cho local development.
4. **Build:** CI job dùng workload identity để đọc dependency private và publish image; package credential được mount tạm trong build step.
5. **Scan:** source, dependency, container layer, test report và artifact metadata được quét; finding có confidence cao chặn publish.
6. **Artifact:** image được lưu theo digest; build provenance và SBOM được gắn với artifact; không có `.env`, private key hoặc state file trong image.
7. **Deploy:** deploy job có identity riêng cho staging, lấy secret reference và resolve credential qua secret manager.
8. **Runtime:** workload identity của `ledger-api` chỉ đọc database credential staging; production credential nằm ở path và policy khác.
9. **Job history:** pipeline lưu run ID, commit, digest, operation ID và kết quả; log không chứa token, password hoặc environment dump.
10. **Rotation:** database credential staging được rotate; secret manager cấp version mới, workload reconnect và credential cũ bị revoke.
11. **Audit:** platform ghi principal, secret reference, action, environment và outcome; không ghi secret value.

Nếu developer vô tình commit token, push protection chặn commit trước khi vào repository. Nếu token vẫn lọt qua một đường khác và xuất hiện trong job log, incident workflow revoke token, xác định log retention và các artifact liên quan, sau đó cập nhật pipeline để không tái diễn.

## Chỉ số đánh giá hiệu quả bảo vệ secret

| Nhóm | Chỉ số | Ý nghĩa |
| --- | --- | --- |
| Prevention | Số finding bị chặn trước commit/push | Đánh giá hiệu quả guardrail sớm |
| Exposure | Secret finding trong Git history, log, artifact và job history | Đo bề mặt rò rỉ còn tồn tại |
| Response | Mean time to revoke/rotate | Thời gian từ phát hiện tới vô hiệu hóa credential |
| Coverage | Tỷ lệ repository/template/pipeline/artifact được scan | Độ bao phủ kiểm soát |
| Runtime identity | Tỷ lệ workload dùng identity/credential ngắn hạn | Mức giảm phụ thuộc vào static secret |
| Rotation | Rotation compliance và credential age | Secret có vòng đời phù hợp không? |
| False positive | Tỷ lệ finding được xác nhận là false positive | Chất lượng detector và exception process |
| Exception | Số exception quá hạn hoặc không có owner | Khoảng trống trong governance |
| Audit | Tỷ lệ secret access có principal/action/outcome | Khả năng truy vết |
| Developer experience | Thời gian hoàn thành golden path và số ticket xin secret | Guardrail có dễ sử dụng không? |

Metric cần có định nghĩa và mẫu số. Số finding tăng có thể do scan coverage tốt hơn chứ không nhất thiết hệ thống kém an toàn hơn. Nên theo dõi finding mới, finding tồn đọng, thời gian xử lý và số secret còn active trong lịch sử hoặc artifact.

## Những lỗi thường gặp

| Lỗi | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| Cho rằng repository private thì có thể lưu secret | Collaborator, token hoặc bản clone có thể làm lộ credential | Không commit secret; dùng secret manager |
| Nghĩ xóa file là xóa secret khỏi Git | Commit cũ, tag, fork và PR vẫn còn | Revoke/rotate trước, sau đó xử lý history và bản sao |
| Tin `.gitignore` bảo vệ mọi trường hợp | File đã tracked hoặc `git add -f` vẫn có thể commit | Pre-commit và server-side push protection |
| Đặt password trong template để onboarding dễ | Secret lan tới mọi project được tạo | Sinh reference và dùng workload identity |
| Dùng CI masking như biện pháp chính | Encoded/derived value hoặc đường log khác có thể lộ | Ngăn secret được in; masking chỉ là defense-in-depth |
| Truyền token qua command line hoặc URL | Shell/process/proxy history có thể lưu token | Dùng secret mount, stdin hoặc identity federation |
| Dùng Docker `ARG`/`ENV` cho build secret | Secret có thể nằm trong metadata/layer | Dùng secret mount của builder |
| Upload Terraform state vào artifact chung | State có thể chứa secret và resource metadata nhạy cảm | Backend riêng, encryption, RBAC và audit |
| Lưu raw input trong job history | Secret tồn tại lâu và nhiều người có thể đọc | Lưu reference; tách secure vault khỏi job record |
| Dùng chung credential dev/prod | Secret non-production bị lộ có thể mở production | Tách identity, secret path và policy |
| Không rotate sau khi phát hiện | Credential cũ vẫn có thể bị dùng | Revoke/rotate ngay rồi xử lý bản sao |
| Không kiểm tra artifact/cache | Secret tiếp tục tồn tại ngoài source | Scan image/layer/cache/report và quarantine |

## Checklist trước khi phát hành template và pipeline

Trước khi đưa một golden path vào IDP, platform team nên xác nhận:

- template không chứa secret value, private key hoặc credential mặc định;
- template chỉ tạo secret reference và non-secret configuration;
- input nhạy cảm không bị lưu vào generator history hoặc operation log;
- `.env.example` và fixture chỉ dùng giá trị giả;
- `.gitignore` và `.dockerignore` loại file local nhạy cảm nhưng không được coi là security boundary;
- pre-commit, push protection và CI scan được cấu hình;
- pipeline không echo/dump environment hoặc truyền secret qua command line;
- build job và deploy job dùng identity tách biệt, scope tối thiểu;
- secret được cấp từ manager theo workload identity hoặc credential ngắn hạn;
- container build dùng secret mount, không dùng build ARG/ENV để truyền credential;
- build context/cache/workspace được kiểm soát và cleanup;
- source, image, package, IaC output, report và artifact được scan;
- IaC state/plan được bảo vệ riêng và không upload vào artifact/log rộng;
- job history chỉ lưu reference, run ID, digest và outcome; không lưu secret value;
- log, trace, test report và annotation có redaction;
- secret được tách theo project/environment và có owner/rotation policy;
- incident workflow bao gồm revoke, rotate, replica discovery, cleanup và audit;
- exception có owner, approver, scope và expiry;
- dashboard theo dõi coverage, exposure, rotation và response time.

Template, Git, artifact và lịch sử công việc là các thành phần cần thiết của quy trình phát triển, nhưng không phải nơi lưu credential. Khi IDP thiết kế golden path dựa trên secret reference, workload identity, cấp phát ngắn hạn, scan nhiều lớp và job history không chứa giá trị bí mật, developer có thể tự tạo và triển khai service thuận tiện hơn mà tổ chức vẫn kiểm soát được vòng đời, phạm vi và khả năng thu hồi của từng secret.
