# Phạm vi token theo tổ chức, kho mã, công việc và môi trường

Trong module `DEVSECOPS_PIPELINE_SECURITY`, token và credential quyết định một workflow có thể đọc mã, tải dependency, truy cập secret, ghi artifact hay triển khai đến đâu. Một token có thể được giới hạn ở cấp tổ chức, repository, job hoặc môi trường. Nếu phạm vi được đặt quá rộng, một job kiểm thử hoặc một tài khoản tự động có thể tiếp cận tài nguyên phát hành mà nhiệm vụ của nó không cần.

Phạm vi token cần được thiết kế theo nơi quyền được quản lý và nơi token được sử dụng. Chính sách tổ chức đặt giới hạn chung; repository xác định quyền đối với một kho mã; job chỉ nhận quyền cần cho bước đang chạy; môi trường bổ sung điều kiện bảo vệ và credential cho đích như staging hoặc production. Các lớp này phối hợp với nhau nhưng không phải mọi nền tảng đều áp dụng cùng một quy tắc kế thừa. Khi cấu hình, cần xác minh cách nền tảng tính quyền hiệu lực thay vì giả định một khai báo hẹp ở cấp dưới luôn thu hẹp được mọi quyền đã cấp ở cấp trên.

## 1. Phạm vi token là gì?

Phạm vi token mô tả tập tài nguyên và hành động mà credential có thể đại diện. Một token có thể cho phép đọc repository, ghi package, tạo release, truy cập secret manager hoặc gọi API triển khai. Phạm vi cần trả lời ba câu hỏi:

1. **Tài nguyên nào?** Một tổ chức, một repository, một package, một registry, một namespace hoặc một môi trường cụ thể?
2. **Hành động nào?** Đọc, ghi, xóa, tạo tag, phê duyệt, ký, triển khai hay quản trị?
3. **Trong điều kiện nào và bao lâu?** Chỉ từ một workflow/ref/environment, chỉ sau phê duyệt, với audience nào và trong thời hạn nào?

Không nên xem token là một chuỗi bí mật đơn thuần. Token là một đại diện quyền. Khi token bị lộ, người khác có thể thực hiện các hành động mà token cho phép cho đến khi token hết hạn hoặc bị thu hồi. Vì vậy, giảm phạm vi, thời hạn và khả năng tiếp cận token là những biện pháp giảm tác động trực tiếp.

| Thuộc tính | Câu hỏi rà soát | Ví dụ |
|---|---|---|
| Chủ thể | Token đại diện cho ai hoặc workload nào? | User, GitHub App, CI job, cloud role |
| Tài nguyên | Token có thể truy cập đối tượng nào? | `repo/service-a`, `packages/service-a`, `environment/production` |
| Hành động | Token có thể làm gì? | `contents: read`, `packages: write`, deploy một ứng dụng |
| Ngữ cảnh | Token chỉ có hiệu lực trong trường hợp nào? | Ref `main`, tag release, workflow cụ thể, audience xác định |
| Thời hạn | Credential tồn tại bao lâu? | Token ngắn hạn theo job, session cloud có thời hạn |
| Thu hồi | Ai có thể vô hiệu hóa token và bằng cách nào? | Revoke installation token, xóa role binding, xoay vòng secret |

## 2. Bốn lớp phạm vi cần xem xét

### Cấp tổ chức

Phạm vi tổ chức là lớp quản trị chung cho nhiều repository. Tại đây, quản trị viên thường kiểm soát chính sách token, ứng dụng được cài đặt, quyền của nhóm, nguồn runner, secret dùng chung và giới hạn mà repository có thể yêu cầu.

Các quyết định ở cấp này có thể ảnh hưởng đến toàn bộ chuỗi cung ứng phần mềm. Ví dụ, một GitHub App được cài đặt cho tất cả repository và có quyền ghi nội dung sẽ có phạm vi rộng hơn một bot chỉ cần mở pull request trong một repository. Một organization secret được chia sẻ cho nhiều repository có thể làm tăng số nơi mà credential bị lộ.

Nên giới hạn:

- Những ứng dụng, GitHub App, OAuth app hoặc loại token nào được phép sử dụng.
- Repository nào được phép nhận organization secret hoặc dùng runner group.
- Nhóm nào có quyền quản trị repository, runner, Actions policy và môi trường.
- Quyền mặc định của `GITHUB_TOKEN` và quyền tối đa repository có thể yêu cầu.
- Chính sách thời hạn, phê duyệt và thu hồi token cá nhân hoặc credential tự động.
- Các trust policy liên kết danh tính workload với cloud hoặc dịch vụ bên ngoài.

Chỉ chia sẻ secret ở cấp tổ chức khi nhiều repository thực sự cần cùng credential. Nếu chỉ một số repository cần, giới hạn danh sách repository được phép truy cập. Credential có tác động cao nên được đặt trong hệ thống quản lý phù hợp và cấp theo workload hoặc môi trường cần dùng.

### Cấp repository

Phạm vi repository giới hạn token vào một kho mã hoặc tập tài nguyên liên quan. Đây thường là nơi xác định quyền đọc source, ghi nội dung, quản lý issue, tạo release, đọc/ghi package hoặc sử dụng secret riêng của repository.

Một workflow trong `service-a` thường không cần quyền đọc và ghi `service-b`. Một bot cập nhật dependency cũng không cần quyền quản trị toàn tổ chức nếu chỉ tạo pull request cho một repository. Dùng token hoặc GitHub App installation được giới hạn vào repository cần thiết, sau đó chọn permission đúng nhiệm vụ.

Các điểm cần kiểm tra:

- Quyền của người và bot trên repository có đúng nhiệm vụ không?
- Token có thể truy cập những repository nào?
- `GITHUB_TOKEN` có quyền mặc định nào và repository có thể giới hạn đến đâu?
- Repository secrets và variables được cấp cho workflow nào?
- Branch protection, tag rules và CODEOWNERS có bảo vệ file workflow, script build và cấu hình phát hành không?
- Quyền tạo release, ghi package và xóa artifact có được tách riêng không?

### Cấp job

Job là đơn vị thực thi phù hợp để giới hạn quyền trong một workflow. Các job kiểm thử, build, publish, ký và deploy có mục tiêu khác nhau nên thường cần permission và danh tính khác nhau.

Ví dụ, job test chỉ cần đọc nội dung repository. Job publish cần ghi package nhưng không cần ghi mã nguồn. Job deploy cần đọc artifact theo digest và cập nhật môi trường đích, nhưng không cần quyền publish hoặc thay đổi repository. Cấp quyền theo job giúp giảm khả năng một script trong bước kiểm thử sử dụng credential của bước phát hành.

Đối với GitHub Actions, có thể khai báo `permissions` ở cấp workflow và cấp job. Khai báo ở cấp job xác định quyền token cho job đó và ghi đè cấu hình mặc định ở cấp workflow cho job tương ứng. Khi khai báo `permissions`, các quyền không được liệt kê sẽ bị đặt về `none`. Quyền hiệu lực vẫn chịu giới hạn bởi chính sách cấp tổ chức và repository. Các nền tảng khác có thể có quy tắc kế thừa khác, do đó phải xác minh theo tài liệu của nền tảng đang dùng.

### Cấp môi trường

Môi trường biểu diễn đích triển khai và điều kiện bảo vệ gắn với đích đó, chẳng hạn `development`, `test`, `staging`, `release` hoặc `production`. Một môi trường có thể cung cấp secret riêng, giới hạn branch/tag được phép triển khai và yêu cầu người phê duyệt trước khi job tiếp tục.

Môi trường giúp gắn credential với ngữ cảnh sử dụng. Ví dụ, job `deploy-staging` chỉ nhận staging credential; job `deploy-production` chỉ nhận production credential sau khi đáp ứng policy và phê duyệt. Việc khai báo `environment: production` trong YAML không tự tạo ra mọi bảo vệ. Các rule như required reviewers, allowed branches/tags và secret theo môi trường cần được cấu hình trong phần quản trị môi trường của nền tảng CI/CD.

Môi trường cũng không tự động giới hạn mọi quyền của token. `GITHUB_TOKEN` và các credential khác vẫn cần được cấp permission phù hợp ở cấp workflow/job và trong policy của dịch vụ đích. Hãy xem môi trường là một lớp điều kiện và secret boundary, sau đó kiểm tra riêng quyền API hoặc cloud role mà job thực sự nhận.

## 3. Chọn loại token phù hợp với phạm vi

Các loại token khác nhau có mô hình chủ thể, thời hạn và phạm vi khác nhau. Không nên dùng một loại credential cho mọi tác vụ.

| Loại credential | Phạm vi thường gặp | Khi phù hợp | Lưu ý bảo mật |
|---|---|---|---|
| Token cá nhân (PAT) | Quyền gắn với tài khoản; có thể truy cập nhiều repository tùy loại và cấu hình | Tác vụ người dùng cần API khi không có lựa chọn phù hợp hơn | Tránh dùng trong automation lâu dài; đặt expiry, giới hạn quyền và repository nếu nền tảng hỗ trợ |
| Fine-grained PAT | Có thể giới hạn repository và permission cụ thể | Tích hợp cá nhân tạm thời với phạm vi nhỏ | Vẫn là credential gắn với người; cần owner, expiry, review và thu hồi |
| GitHub App installation token | Repository được cài đặt và permission được cấp cho App | Bot hoặc dịch vụ tự động làm việc theo repository | Ưu tiên token ngắn hạn, chọn đúng repository và permission khi tạo |
| `GITHUB_TOKEN` | Token do GitHub Actions cấp cho workflow/job trong repository hiện tại, theo permission được cấu hình | Tác vụ CI nội bộ như đọc source, tải artifact hoặc publish package | Đặt quyền tối thiểu theo job; kiểm tra giới hạn ở cấp tổ chức/repository |
| OIDC workload token | Token định danh workload, được dịch vụ bên ngoài xác minh theo claims | Đổi lấy credential cloud hoặc dịch vụ ngắn hạn | Giới hạn issuer, audience, subject và claims; không coi token là quyền truy cập vô hạn |
| Cloud role/session credential | Tài nguyên và hành động theo IAM policy, thời hạn session | Build, publish, ký hoặc triển khai lên cloud | Tách role theo nhiệm vụ, giới hạn resource và thời hạn |
| Secret tĩnh/API key | Quyền theo cấu hình của dịch vụ phát hành key | Chỉ khi không có cơ chế ngắn hạn phù hợp | Lưu trong secret manager, scope hẹp, xoay vòng và giám sát sử dụng |

Với automation, ưu tiên `GITHUB_TOKEN`, GitHub App installation token hoặc workload identity nếu chúng đáp ứng nhiệm vụ. PAT cá nhân thường tạo phụ thuộc vào tài khoản của một người và có thể tồn tại lâu hơn nhu cầu ban đầu. Nếu buộc phải dùng PAT, giới hạn repository/permission, đặt thời hạn ngắn phù hợp, ghi owner và có quy trình thu hồi khi người sở hữu đổi vai trò hoặc rời tổ chức.

## 4. Chính sách tổ chức đặt giới hạn cho token

Ở cấp tổ chức, hãy xác định giới hạn tối đa mà repository và workflow được phép yêu cầu. Điều này đặc biệt quan trọng với `GITHUB_TOKEN`, ứng dụng cài đặt và runner dùng chung.

Một chính sách phù hợp nên:

1. Đặt quyền mặc định của `GITHUB_TOKEN` ở mức tối thiểu, ưu tiên read-only khi phù hợp.
2. Giới hạn repository nào có thể dùng workflow/action từ bên ngoài và yêu cầu pin theo commit SHA cho action nhạy cảm.
3. Hạn chế ứng dụng hoặc GitHub App có quyền rộng; rà soát danh sách repository mà App được cài đặt.
4. Giới hạn quyền tạo PAT và yêu cầu approval cho token có quyền truy cập tổ chức nếu nền tảng hỗ trợ.
5. Phân vùng runner group theo repository hoặc nhóm dự án; không cho workflow không tin cậy gửi job đến runner đặc quyền.
6. Giới hạn organization secret theo repository cần dùng và rà soát quyền truy cập định kỳ.
7. Bảo vệ thay đổi policy bằng review của người có trách nhiệm và audit log.

Quyền ở cấp tổ chức có thể tạo ra phạm vi ảnh hưởng lớn. Một thay đổi làm tăng quyền mặc định hoặc mở rộng danh sách repository của App có thể ảnh hưởng nhiều pipeline mà không cần sửa workflow. Do đó, thay đổi policy tổ chức cần được xem như thay đổi bảo mật và phải có bằng chứng review.

## 5. Giới hạn token ở cấp repository

Repository là đơn vị quản lý mã và workflow, nhưng không phải mọi workflow trong repository đều cần cùng quyền. Cấu hình repository cần xác định quyền tối đa, secret, branch/tag protection và ứng dụng được phép.

Nên áp dụng các nguyên tắc sau:

- Chỉ cấp quyền đọc cho job kiểm thử và phân tích mã.
- Chỉ cấp quyền ghi package cho job phát hành cần publish.
- Giới hạn quyền tạo tag/release cho nhóm hoặc quy trình phát hành được bảo vệ.
- Tách quyền quản trị repository khỏi quyền triển khai ứng dụng.
- Không để secret dùng chung cho toàn repository nếu chỉ một môi trường cần.
- Bảo vệ `.github/workflows/`, script build, script release và manifest triển khai bằng review thích hợp.
- Rà soát GitHub App và bot có quyền trên repository, kể cả quyền không được dùng thường xuyên.

Một repository có thể có nhiều ứng dụng hoặc nhiều môi trường. Nếu chúng có ranh giới dữ liệu và quyền khác nhau, hãy cân nhắc tách repository, secret và workflow hoặc dùng role riêng. Tránh cấp quyền package hoặc cloud trên toàn bộ tổ chức chỉ vì một repository cần publish một image.

## 6. Khai báo `GITHUB_TOKEN` theo job

Trong GitHub Actions, `GITHUB_TOKEN` được tạo cho workflow run và có thể giới hạn permission. Đặt permission mặc định ở mức thấp, sau đó khai báo quyền cần thiết cho từng job. Cần nhớ rằng permission của token không giới hạn mọi khả năng của runner: mã vẫn có thể truy cập file, socket, network hoặc credential khác được cung cấp trên máy chạy.

Ví dụ:

```yaml
name: scoped-token-example

on:
  pull_request:
  push:
    branches: [main]
  release:
    types: [published]

# Quyền mặc định của workflow là không cấp.
permissions: {}

jobs:
  verify:
    runs-on: ubuntu-24.04
    permissions:
      contents: read
    steps:
      - name: Checkout source
        uses: actions/checkout@<PINNED_FULL_COMMIT_SHA>
        with:
          persist-credentials: false
      - name: Run tests
        run: ./ci/test.sh

  publish:
    if: github.event_name == 'release'
    needs: verify
    runs-on: ubuntu-24.04
    environment: release
    permissions:
      contents: read
      packages: write
      id-token: write
    steps:
      - name: Checkout release scripts
        uses: actions/checkout@<PINNED_FULL_COMMIT_SHA>
        with:
          persist-credentials: false
      - name: Verify release input
        run: ./ci/verify-release.sh
      - name: Publish using workload identity
        run: ./ci/publish.sh
```

`<PINNED_FULL_COMMIT_SHA>` là chỗ giữ chỗ; phải thay bằng SHA đầy đủ đã được kiểm duyệt trước khi sử dụng. Ví dụ cho thấy job `verify` chỉ đọc repository, trong khi job `publish` có thêm quyền ghi package và yêu cầu OIDC token. Môi trường `release`, rule bảo vệ release, trust policy OIDC và quyền registry phải được cấu hình riêng. Nếu release event hoặc điều kiện `needs` của workflow thực tế khác, hãy điều chỉnh để chỉ revision được phép phát hành mới chạy job publish.

`persist-credentials: false` ngăn action checkout giữ credential xác thực trong cấu hình Git của workspace sau khi checkout. Nó không thay thế permission tối thiểu của token hoặc việc cô lập runner.

Khi một job cần nhiều thao tác khác nhau, cân nhắc tách thành các job nhỏ hơn để mỗi job có quyền hẹp hơn. Ví dụ, job tạo SBOM không cần quyền ghi package; job publish không cần quyền phê duyệt production; job deploy không cần quyền thay đổi repository.

## 7. Secret theo tổ chức, repository và môi trường

Secret có thể được quản lý ở nhiều cấp. Phạm vi chia sẻ càng rộng thì số workflow có khả năng truy cập càng lớn.

| Vị trí secret | Phạm vi truy cập | Cách sử dụng phù hợp |
|---|---|---|
| Organization secret | Các repository được tổ chức cho phép | Credential dùng chung thật sự giữa một nhóm repository |
| Repository secret | Workflow trong một repository theo policy nền tảng | Credential riêng cho dịch vụ hoặc repository đó |
| Environment secret | Job tham chiếu môi trường tương ứng sau khi vượt qua protection rule | Credential staging/production gắn với đích triển khai |
| Secret manager bên ngoài | Workload hoặc principal được IAM policy cho phép | Credential cần audit tập trung, rotation và short-lived access |

Không đặt production credential ở cấp tổ chức nếu chỉ một deployment workflow cần dùng. Ưu tiên environment secret hoặc secret manager có policy giới hạn theo workload. Nếu nhiều cấp có secret trùng tên, hành vi ưu tiên phụ thuộc nền tảng; tránh trùng tên để người review không phải suy đoán giá trị nào được sử dụng.

Secret không nên được truyền từ job ít tin cậy sang job đặc quyền. Nếu job publish cần một credential, hãy để chính job publish lấy credential sau khi điều kiện và approval đạt. Không đưa secret vào artifact, cache, job output hoặc log. Với cloud, ưu tiên OIDC để lấy session credential ngắn hạn thay cho lưu access key dài hạn trong repository secret.

## 8. Ràng buộc credential với môi trường triển khai

Mỗi môi trường nên có danh tính và policy riêng. `staging-deploy-role` chỉ được cập nhật staging; `production-deploy-role` chỉ được cập nhật tài nguyên production đã xác định. Không dùng một role toàn quyền cho mọi môi trường chỉ để giảm số lượng cấu hình.

Ví dụ ma trận:

| Thành phần | Staging | Production |
|---|---|---|
| Credential | Role staging ngắn hạn | Role production ngắn hạn riêng |
| Nguồn được phép | Nhánh đã bảo vệ hoặc artifact đã xác minh | Tag/release được phép và artifact đã duyệt |
| Approval | Có thể tự động theo policy | Required reviewer hoặc approval độc lập |
| Quyền tài nguyên | Namespace/project staging | Namespace/project production cụ thể |
| Artifact | Digest đã qua test | Cùng digest đã qua gate và được phê duyệt |
| Audit | Ghi run, digest và kết quả | Ghi run, digest, approver, role và kết quả |

Trong GitHub Actions, khai báo `environment: production` liên kết job với protected environment. Quản trị viên cần cấu hình allowed branches/tags, required reviewers và environment secrets ở repository settings. Chỉ đưa job cần credential production vào môi trường đó. Không gắn toàn bộ workflow với production nếu các job test/build không cần secret hoặc quyền triển khai.

Một approval nên gắn với đúng artifact digest, môi trường và thay đổi được triển khai. Nếu digest hoặc đích triển khai thay đổi sau approval, yêu cầu đánh giá lại. Không để người có thể thay đổi policy môi trường tự động trở thành người duy nhất phê duyệt deployment.

## 9. OIDC: giới hạn quyền theo workload và claims

OIDC cho phép một job chứng minh danh tính workload với dịch vụ bên ngoài. Dịch vụ đích kiểm tra token do issuer tin cậy phát hành, sau đó cấp credential theo role hoặc policy. Cách này giảm nhu cầu lưu khóa cloud lâu dài trong CI, nhưng chỉ an toàn khi trust policy được giới hạn chặt.

Trust policy cần kiểm tra tối thiểu:

- Issuer chính xác của nền tảng CI.
- Audience dành cho dịch vụ đích, tránh chấp nhận token được phát hành cho dịch vụ khác.
- Subject hoặc claims xác định repository và workload được phép.
- Ref/branch/tag được phép, đặc biệt với quyền publish và deploy.
- Workflow hoặc reusable workflow được phép nếu issuer cung cấp claim tương ứng.
- Environment claim khi quyền gắn với staging hoặc production.
- Thời hạn session và quyền của role được cấp.

Ví dụ policy khái niệm:

```yaml
workload_access:
  issuer: https://token.actions.example
  audience: cloud-deploy
  repository: acme/payments-api
  ref: refs/tags/v*
  workflow: .github/workflows/deploy.yml
  environment: production
  role_permissions:
    - deploy:payments-api:production
  session_duration: short
```

Đây là cấu trúc minh họa, không phải schema OIDC hoặc policy của một cloud provider cụ thể. Tên claim, cách tạo `sub` và điều kiện policy khác nhau theo issuer và nhà cung cấp. Cần kiểm tra token thực tế trong môi trường thử nghiệm và viết policy theo đúng cú pháp dịch vụ đích.

Không dùng wildcard rộng như mọi repository hoặc mọi branch nếu chỉ một workflow cần role. Cũng không xem `id-token: write` là quyền deploy trực tiếp: nó chỉ cho phép job yêu cầu OIDC token trên GitHub Actions. Quyền thực tế đến từ trust policy và role mà dịch vụ đích cấp sau khi xác minh token.

## 10. Token, runner và dữ liệu được chia sẻ

Token có phạm vi hẹp vẫn có thể bị lạm dụng nếu job chạy trên runner chứa credential khác hoặc đọc dữ liệu tồn dư. Vì vậy, phạm vi token phải được xem cùng runner, workspace, cache và network.

- Dùng runner tạm thời cho pull request hoặc mã chưa tin cậy.
- Tách runner pool cho test, build tin cậy, publish và deploy.
- Không lưu token dài hạn trong image runner hoặc file cấu hình dùng chung.
- Làm sạch workspace và file tạm; không tái sử dụng máy có dữ liệu từ job khác mức tin cậy.
- Phân vùng cache; job PR không được ghi cache mà job release tin cậy đọc.
- Hạn chế egress và chỉ cho phép kết nối đến registry/API cần thiết.
- Không truyền token hoặc secret qua artifact, output, command line hay log.

Một job có thể không có quyền ghi repository nhưng vẫn có thể sửa file trên runner. Nếu job tiếp theo dùng cùng máy hoặc workspace, dữ liệu đó có thể ảnh hưởng bước phát hành. Tách job chỉ tạo ranh giới tốt khi dữ liệu chuyển tiếp được xác định, xác minh và lưu trữ với quyền phù hợp.

## 11. Rà soát quyền hiệu lực và thu hồi token

Quyền được cấu hình có thể thay đổi do chính sách tổ chức, repository, job, ứng dụng hoặc role cloud. Khi rà soát, cần kiểm tra quyền hiệu lực ở dịch vụ đích, không chỉ đọc YAML.

Quy trình rà soát có thể gồm:

1. Liệt kê token, App, bot, service account và workload identity đang hoạt động.
2. Xác định owner, repository, job, environment và tài nguyên đích của từng credential.
3. Đọc permission ở cấp tổ chức và repository; xác định mức quyền tối đa được phép.
4. Đọc permission theo workflow/job và các secret được gắn vào môi trường.
5. Kiểm tra trust policy OIDC, role cloud, audience, claims và thời hạn session.
6. Đối chiếu audit log để biết token/role nào đã được sử dụng, bởi job nào và vào thời điểm nào.
7. Thu hẹp hoặc thu hồi quyền không còn cần; xác minh tác động trước khi xóa quyền dùng chung.
8. Ghi nhận ngoại lệ, người phê duyệt, thời hạn và ngày rà soát tiếp theo.

Thu hồi token khi người sở hữu rời tổ chức, bot đổi nhiệm vụ, credential nghi bị lộ hoặc quyền không còn cần. Với token ngắn hạn, giảm thời hạn giúp thu hẹp cửa sổ lạm dụng; tuy nhiên, vẫn cần khả năng revoke role/session hoặc khóa nguồn cấp token khi xảy ra sự cố.

## 12. Những lỗi thường gặp khi đặt phạm vi token

| Lỗi | Rủi ro | Cách khắc phục |
|---|---|---|
| Dùng token có quyền toàn tổ chức cho một repository | Sự cố trong một pipeline ảnh hưởng nhiều repository | Giới hạn repository và permission theo nhiệm vụ |
| Dùng PAT cá nhân lâu dài trong CI | Khó quản lý owner, expiry và thu hồi; quyền có thể rộng | Dùng `GITHUB_TOKEN`, GitHub App hoặc workload identity khi phù hợp |
| Cấp `GITHUB_TOKEN` quyền ghi ở workflow | Job test có thể kế thừa quyền không cần thiết | Đặt mặc định tối thiểu và khai báo permission theo job |
| Chia sẻ organization secret cho mọi repository | Nhiều pipeline có thể tiếp cận cùng credential | Giới hạn repository hoặc chuyển secret về environment/secret manager |
| Dùng cùng cloud role cho staging và production | Credential staging có thể tác động production | Tách role và policy theo môi trường |
| Trust policy OIDC quá rộng | Workflow ngoài dự kiến có thể nhận role | Ràng buộc issuer, audience, repository, ref, workflow và environment |
| Cho rằng khai báo environment tự giới hạn mọi token | Job có thể vẫn có API permission hoặc credential khác | Kiểm tra riêng environment protection, token permission và IAM role |
| Chỉ kiểm tra YAML mà không kiểm tra policy nền tảng | Quyền thực tế khác quyền reviewer tưởng rằng đã cấp | Đối chiếu cấu hình CI, organization policy và IAM của dịch vụ đích |
| Không có owner hoặc expiry cho credential | Token cũ tiếp tục tồn tại sau khi nhu cầu kết thúc | Gắn owner, thời hạn, quy trình rotation và thu hồi |

## 13. Checklist thiết kế phạm vi token

- [ ] Mỗi token có principal, owner, mục đích và tài nguyên đích rõ ràng.
- [ ] Chính sách tổ chức đặt quyền mặc định và mức quyền tối đa phù hợp.
- [ ] Token của bot hoặc App chỉ truy cập repository cần thiết.
- [ ] `GITHUB_TOKEN` được giới hạn theo job; job test chỉ có quyền đọc khi phù hợp.
- [ ] PAT cá nhân không được dùng làm credential automation lâu dài nếu có lựa chọn phù hợp hơn.
- [ ] Secret được đặt ở cấp hẹp nhất có thể: organization, repository, environment hoặc secret manager theo nhu cầu.
- [ ] Job publish, sign và deploy sử dụng danh tính riêng.
- [ ] Staging và production có role, secret và resource scope tách biệt.
- [ ] OIDC trust policy kiểm tra issuer, audience, subject và claims cụ thể.
- [ ] Protected environment có allowed ref, reviewer và secret được cấu hình trong nền tảng.
- [ ] Runner và cache được phân vùng theo mức tin cậy; token không bị lưu trong workspace.
- [ ] Credential có thời hạn, quy trình rotation/revoke và audit sử dụng.
- [ ] Quyền hiệu lực được kiểm tra ở cả CI platform và dịch vụ đích.

Phạm vi token tốt giúp mỗi lớp chỉ cấp đúng quyền mà nhiệm vụ cần: tổ chức đặt guardrail chung, repository giới hạn tài nguyên mã, job giới hạn hành động trong lần chạy và môi trường kiểm soát credential cùng điều kiện triển khai. Khi các lớp được cấu hình và kiểm tra nhất quán, một token bị lộ hoặc một job bị kiểm soát sẽ có phạm vi tác động nhỏ hơn, đồng thời nhóm có thể truy vết chính xác credential nào đã được dùng để tạo artifact hoặc thay đổi môi trường.
