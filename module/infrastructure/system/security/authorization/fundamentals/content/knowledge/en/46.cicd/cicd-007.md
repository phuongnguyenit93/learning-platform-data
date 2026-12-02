# Runner identity: danh tính và quyền của CI/CD runner

Trong một pipeline CI/CD, mã nguồn được tải về, chạy test, tạo artifact, truy cập registry, triển khai hạ tầng hoặc thực hiện migration database. Những tác vụ này thường được thực hiện tự động bởi **runner** — một tiến trình/máy thực thi job. Nếu runner, job hoặc token mà job nhận được có quyền quá rộng, mã độc đi vào pipeline qua dependency, pull request hoặc cấu hình workflow có thể biến thành quyền truy cập cloud, repository, secret hoặc môi trường production.

**Runner identity** là chủ đề về cách xác định **thực thể đang thực thi job, chứng minh job thuộc workflow/nguồn đáng tin cậy nào, ánh xạ nó sang những quyền tối thiểu và quản lý toàn bộ vòng đời danh tính đó**. Điều này khác với việc chỉ cài một agent CI hay đặt tên runner là `production-runner`.

Bài thuộc chương **CI/CD** của module **`SECURITY_AUTHORIZATION_FUNDAMENTALS`**. Người học áp dụng mô hình **subject – action – resource – context**, phân biệt xác thực với phân quyền, dùng RBAC/ABAC, giới hạn quyền theo đối tượng và tenant, thực thi ở server/control plane, quản lý policy, audit và kiểm thử các đường vượt quyền. Ví dụ xuyên suốt là pipeline xây dựng và triển khai dịch vụ `billing-api` cho môi trường staging và production của một hệ thống đa tenant.

## 1. Runner identity gồm những danh tính nào?

Trước tiên, cần tách những thực thể thường bị gọi chung là “runner”:

| Danh tính | Nó đại diện cho ai/cái gì? | Ví dụ | Rủi ro nếu nhầm lẫn |
| --- | --- | --- | --- |
| **Người kích hoạt** (*triggering actor*) | User hoặc bot tạo commit, mở PR, bấm dispatch | Developer mở PR | Cho rằng người mở PR có quyền cloud của job |
| **Danh tính repository/workflow** | Workflow và nguồn mã được CI platform xác định | Repo `acme/billing-api`, ref `main`, workflow deploy | Tin tên repo/branch do job tự khai |
| **Runner host/agent identity** | Máy/agent được đăng ký với CI platform để nhận job | Self-hosted runner ID `runner-14` | Tin runner label như một bằng chứng có quyền |
| **Job identity** | Phiên thực thi cụ thể, có run/job ID và claims | Job deploy trong run `2041` | Dùng một token chung cho mọi job |
| **CI platform token** | Credential do nền tảng CI cấp để gọi API nền tảng | Token đọc repository, tải artifact | Token mặc định có quyền ghi repo quá rộng |
| **Cloud workload principal** | Role/service account được cloud công nhận sau chứng thực | `ci-prod-deployer` | Job build PR giả làm deployer production |
| **Database/registry principal** | Quyền thực thi tại đích đến | DB migration role, container registry writer | Lấy quyền ghi dữ liệu chỉ vì job đã được xác thực |

Các danh tính có thể liên hệ với nhau, nhưng **không tự động tương đương**. Ví dụ, một self-hosted runner được đăng ký với organization chỉ có nghĩa nền tảng CI có thể gửi job đến agent đó theo cấu hình. Nó **không** chứng minh mọi job chạy trên agent đều được quyền truy cập production.

Tương tự, một job có token API của CI không tự được phép sửa cloud IAM, tải secret ở mọi tenant hoặc tạo snapshot database. Quyền phải được cấp theo **job/workload cụ thể, hành động, tài nguyên và bối cảnh được xác minh**.

## 2. Xác thực runner khác với cấp quyền cho job

Ví dụ một agent tự đăng ký vào CI platform, dùng credential/registration token theo quy trình nhà cung cấp:

- Nền tảng CI xác định agent đã được đăng ký đúng nơi và có thể nhận job phù hợp.
- Scheduler quyết định agent nào nhận job dựa trên group, label, khả năng và quy tắc phân phối.
- Khi job chạy, CI cấp một số credential hoặc cơ chế lấy identity token theo phạm vi job.
- Cloud/registry/database **tự xác minh danh tính và chính sách** trước khi cho job thực hiện action.

Điểm quan trọng: **label như `linux`, `high-memory`, `prod` không nên được dùng làm bằng chứng ủy quyền production**. Label chỉ hỗ trợ scheduling, có thể bị cấu hình sai và không diễn tả sự chấp thuận của policy.

Sự phân biệt có thể mô tả như sau:

```mermaid
flowchart TD
    A[Developer / bot action] --> B[CI platform: event + repository + workflow]
    B --> C[Schedule job to runner]
    C --> D[Runner host executes job]
    D --> E[Job obtains short-lived identity assertion]
    E --> F[Cloud / registry trust verification]
    F --> G{Authorization policy}
    G -->|Permit| H[Scoped workload credentials]
    G -->|Deny| I[No privileged credentials]
    H --> J[Deploy / publish / migrate scoped resource]
    J --> K[Audit run and action outcome]
```

**PEP** trong chuỗi có thể nằm ở cloud IAM/STS, registry, secret manager, Kubernetes API hoặc database. **PDP** là nơi đánh giá rule/role/policy. Cloud chấp nhận assertion hợp lệ chỉ là bước xác thực job; để truy cập tài nguyên, role được trao phải có permission tương ứng và mọi điều kiện bổ sung phải thỏa.

## 3. Mô hình subject – action – resource – context cho runner

Một chính sách cấp quyền CI/CD nên nêu rõ:

| Yếu tố | Ví dụ | Nguồn tin cậy |
| --- | --- | --- |
| Subject | Workload identity của job deploy | Token đã xác minh chữ ký, issuer/audience/claims |
| Action | `artifact:publish`, `service:deploy`, `secret:read`, `db:migrate` | API/action mà hệ thống đích kiểm tra |
| Resource | Registry repository, Kubernetes namespace, cloud account/project, DB schema | Resource ID của cloud/service đích |
| Context | Repo ID, branch/ref, workflow identity, event, environment, approval, thời điểm, run ID | Claims do CI phát hành và trạng thái/điều kiện được hệ thống tin cậy xác thực |
| Effect | Permit/Deny | Policy có phiên bản của hệ thống đích |

Policy minh họa:

```text
Permit ci-prod-deployer to service:deploy
when
  token.issuer == trusted_ci_issuer
  AND token.audience == target_sts_audience
  AND token.repository_id == trusted_repository_id
  AND token.workflow_identity == approved_deploy_workflow
  AND token.environment == production
  AND environment_protection_conditions_are_met
  AND token_is_valid_now
on
  resource == production/billing-api

Otherwise deny.
```

Đây là **pseudocode**, không phải DSL chuẩn cho mọi nhà cung cấp. Không phải CI/cloud nào cũng phát hành hoặc hỗ trợ điều kiện cho tất cả claims. Cần xác minh các claim thực tế và khả năng đánh giá của provider. Nếu không có claim/điều kiện thiết yếu, **không tự coi nó là đúng**.

Một repository có thể chứa code cho nhiều tenant; điều kiện `repository=trusted` **không đồng nghĩa** job được phép truy cập mọi database tenant. Các deployment task và data migration phải có policy bổ sung theo môi trường, namespace, account, schema hoặc tài nguyên được cấp.

## 4. Mối đe dọa: từ mã không tin cậy đến quyền production

Một tình huống nguy hiểm:

1. Pipeline chạy pull request từ fork.
2. Job tải và thực thi code của PR bằng test/script/build.
3. Runner có sẵn secret cloud, quyền container registry hoặc volume chứa credentials.
4. Code PR truy cập credential trong môi trường job hoặc tài nguyên còn sót từ job trước.
5. Credential cho phép ghi artifact production, đọc secret hoặc triển khai dịch vụ.

Nguyên nhân không nằm ở việc test code PR là sai; vấn đề là **mã chưa tin cậy được chạy trong ngữ cảnh có đặc quyền vượt nhu cầu kiểm thử**.

| Bề mặt | Giả định sai | Hậu quả tiềm năng |
| --- | --- | --- |
| Pull request từ fork | Người gửi chỉ sửa code nên không chạm secrets | Build script vẫn là mã thực thi |
| Workflow có secret chung | Repo private nghĩa là mọi job đều đáng tin | Dependency/action bị chiếm có thể đọc secret |
| Self-hosted runner dùng lại | Job kết thúc thì không còn dấu vết | Cache, workspace, process hoặc credential bị lưu lại |
| Container job | Container luôn cô lập khỏi host | Volume/socket/privileged mode có thể mở ranh giới host |
| CI platform token rộng | Build cần quyền ghi repository | Có thể sửa workflow, release hoặc artifact |
| Deploy step trong job build | Chỉ chạy khi build xanh | Mã build có thể tiếp cận credentials trước deploy |
| Trust dựa trên branch text | Branch tên `main` nghĩa là đã được duyệt | Ref/event/claims hoặc workflow có thể khác giả định |
| Runner label `prod` | Đã được scheduler gán nên an toàn | Job từ nguồn không tin cậy vẫn có thể chạy trên host nhạy cảm |

Biện pháp chính: **phân tầng trust** giữa kiểm thử PR, build từ mã đã được review, ký/phát hành artifact và deploy. Không trao quyền deploy chỉ vì một job đang chạy trên máy thuộc nhóm runner production.

## 5. Hosted runner và self-hosted runner

| Tiêu chí | Hosted runner do CI platform quản lý | Self-hosted runner |
| --- | --- | --- |
| Vòng đời máy | Thường do nền tảng tạo/dọn theo mô hình cung cấp | Do tổ chức quản lý và phải xác minh isolation |
| Network đến tài nguyên nội bộ | Cần thiết kế kết nối riêng | Có thể gần hạ tầng nội bộ hơn, rủi ro mạng cao hơn |
| Patch/OS hardening | Một phần do nhà cung cấp chịu trách nhiệm | Tổ chức chịu trách nhiệm chính |
| Credential runner registration | Theo cơ chế nhà cung cấp | Cần bảo vệ trên host và trong quy trình bootstrap |
| Khả năng bị ảnh hưởng giữa các job | Phụ thuộc lớp cách ly nhà cung cấp | Rủi ro nếu dùng host lâu dài hoặc nhiều trust level |
| Kiểm soát môi trường | Ít linh hoạt hơn | Linh hoạt nhưng bề mặt tấn công lớn hơn |
| Quyền cloud của job | Vẫn phải cấp riêng | Vẫn phải cấp riêng; không nên dựa vào quyền host |

**Ephemeral self-hosted runner** thường tốt hơn host tái sử dụng cho mã có rủi ro: một runner/VM/pod được tạo cho một job hoặc tập công việc có trust level tương đương rồi hủy theo vòng đời được kiểm soát. Tuy vậy, “ephemeral” **không tự chứng minh cách ly đầy đủ** nếu nhiều runner chia sẻ host, privileged container, disk, metadata endpoint, Docker socket hoặc IAM role quá rộng.

Một host self-hosted dài hạn phục vụ cả PR từ fork và deploy production là một **trường hợp cần ưu tiên loại bỏ**. Nếu bắt buộc dùng self-hosted, phân nhóm runner theo trust level, repository/workflow được chấp nhận, network segment và workload identity riêng; hạn chế scheduling của job không tin cậy.

## 6. Runner registration, lifecycle và token

Runner có vòng đời riêng với job:

```text
Provision isolated host -> Install/verify runner -> Register with CI
  -> Receive permitted job -> Execute -> Revoke/expire credentials
  -> Clean workspace, process, caches -> Deregister/destroy host
```

Những rủi ro cần kiểm soát:

- **Registration token** hoặc enrollment credential bị lộ có thể cho phép actor khác đăng ký runner dưới phạm vi tổ chức/repository nếu quy trình không được bảo vệ.
- **Long-lived runner credential** lưu trên đĩa có thể bị trích xuất nếu job được phép đọc filesystem host.
- **Runner bị thay thế hoặc clone** có thể trở thành thiết bị không còn được quản lý nhưng vẫn nhận job nếu không xóa đăng ký.
- **Host có quyền cloud mặc định** (instance metadata/service account) có thể trao quyền cho mọi job dù OIDC ở tầng workflow đã được cấu hình đúng.
- **Disk/workspace/cache artifacts** còn sót từ job trước có thể chứa source, config, secret hoặc token.
- **Runner tự cập nhật hoặc extension** cũng là thành phần supply chain cần tin cậy, integrity và quản lý phiên bản.

Các thực hành tốt:

1. Cấp credential đăng ký đúng phạm vi và thời hạn theo hướng dẫn nền tảng; không hardcode vào image/log.
2. Chỉ đăng ký runner từ provisioning pipeline đã xác thực; gắn runner group và quyền nhận job rõ ràng.
3. Ưu tiên runner ephemeral cho công việc có trust khác nhau; tái tạo image chuẩn, xóa credential và thu hồi đăng ký sau job.
4. Không mount secret của host, credential store, socket container runtime hoặc cloud instance metadata vào job không tin cậy.
5. Giám sát runner không dùng nữa, phiên bản agent, host integrity, điều kiện nhận job và hành vi lệch chuẩn.
6. Khi host nghi bị chiếm quyền, **coi tất cả credential mà host/job có thể tiếp cận là bị ảnh hưởng**, xử lý thu hồi theo năng lực của từng hệ thống.

Runner token và job token có mục đích khác nhau; không được dùng registration token để thay cho cloud deployment identity hoặc truyền nó cho build script.

## 7. Quyền tối thiểu cho CI platform token

CI platform có thể cấp job token để checkout code, đọc metadata, đăng status, upload artifact hoặc tạo release. Scope của token này cần được kiểm soát ngay cả khi không có cloud credential.

Ví dụ phân tách:

| Job | CI platform permission | Cloud/registry permission |
| --- | --- | --- |
| `lint-test-pr` | Read source và đăng kết quả nếu thật sự cần | Không có production role |
| `build-main` | Read source, upload artifact có giới hạn | Ghi vùng artifact build có scope |
| `release-artifact` | Read artifact đã kiểm, ký/phát hành theo quy trình | Registry publisher phạm vi hẹp |
| `deploy-staging` | Read artifact; phát hành identity assertion cho STS nếu cần | Staging deployer |
| `deploy-production` | Quyền đọc tối thiểu, OIDC token cho job đã bảo vệ | Production deployer giới hạn tài nguyên |
| `db-migration` | Read migration artifact đã kiểm | DB migration role tạm thời, theo schema/môi trường |
| `security-audit` | Read metadata/attestation cần thiết | Quyền xem audit, không sửa policy |

Một token có thể có khả năng sửa nội dung repository hoặc workflow nếu scope quá rộng. Điều này đặc biệt nguy hiểm vì kẻ tấn công có thể **thay đổi định nghĩa pipeline** để lấy quyền ở lần chạy tiếp theo.

Cần đặt default permissions tối thiểu, sau đó tăng đúng scope cho **job cụ thể**. Không tin rằng “token chỉ tồn tại vài phút” là đủ: token ngắn hạn vẫn có thể gây thay đổi nghiêm trọng trong thời gian tồn tại.

## 8. OIDC workload identity federation: tránh secret cloud dài hạn

**OIDC federation** cho phép job chứng minh một tập claims được CI platform ký bằng token ngắn hạn, rồi đổi token này tại hệ thống tin cậy của cloud để lấy credential giới hạn quyền.

Luồng khái niệm:

```mermaid
sequenceDiagram
    participant CI as CI platform / job
    participant OIDC as CI OIDC issuer
    participant STS as Cloud STS / identity provider
    participant IAM as Cloud IAM policy
    participant TGT as Cloud resource
    CI->>OIDC: Request job identity token (specific audience)
    OIDC-->>CI: Signed short-lived OIDC token
    CI->>STS: Exchange token with trust policy
    STS->>STS: Verify issuer, signature, audience, expiry and claims
    STS->>IAM: Evaluate role trust conditions
    IAM-->>STS: Permit / Deny role assumption
    STS-->>CI: Scoped short-lived cloud credentials (if permitted)
    CI->>TGT: Deploy with scoped credentials
    TGT->>IAM: Evaluate action and resource permissions
    IAM-->>TGT: Permit / Deny
```

Hai cửa kiểm soát độc lập:

1. **Trust/assume-role policy**: job có được phép trở thành workload principal `ci-prod-deployer` hay không?
2. **Permission policy của principal**: nếu đã trở thành principal đó, được làm action nào trên tài nguyên nào?

Một trust policy đúng nhưng principal có quyền admin toàn tài khoản vẫn tạo tác động rất lớn. Một permission policy tối thiểu cũng không hữu ích nếu trust policy cho **bất kỳ repository nào** nhận role đó.

Các yếu tố cần kiểm:

- `issuer` tin cậy và cơ chế verify signature/JWKS đúng.
- `audience` chính xác cho STS/service đích; không tái sử dụng token cấp cho dịch vụ khác.
- `expiration/not-before`, token freshness và điều kiện chấp nhận theo provider.
- Claims mang nguồn repo/workflow/environment/ref đủ mạnh; kiểm tra định danh ổn định như repository ID nếu provider hỗ trợ.
- Job không được tự đặt claims đáng tin bằng biến môi trường; STS chỉ dựa trên token đã được issuer chứng thực.
- Điều kiện tách production/staging/PR, không mở wildcard nguy hiểm.

**`id-token: write` của một job chỉ cho phép lấy OIDC token theo cơ chế CI; tự nó không cấp quyền cloud.** Quyền cloud phát sinh khi STS xác minh token và policy chấp nhận role.

## 9. Ví dụ GitHub Actions: quyền OIDC cấp cho job cần thiết

Ví dụ minh họa cách tách các job. Cú pháp GitHub Actions bên dưới chỉ biểu diễn cơ chế cấp quyền CI cho OIDC; **chưa phải workflow deploy chạy được** vì chưa có bước cấu hình nhà cung cấp cloud và lệnh triển khai. Khi triển khai thật, action bên thứ ba phải được kiểm tra và pin theo commit SHA được phê duyệt.

```yaml
name: Build and deploy
on:
  push:
    branches: [main]

permissions: {} # Mặc định không cấp quyền repo rộng.

jobs:
  test:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - name: Test with unprivileged build logic
        run: echo "Run vetted checkout/build/test steps here"

  deploy-production:
    needs: [test]
    runs-on: ubuntu-latest
    environment: production
    permissions:
      contents: read
      id-token: write
    steps:
      - name: Exchange OIDC token with cloud STS
        run: echo "Use a vetted provider-specific OIDC login step"
      - name: Deploy a verified artifact
        run: echo "Deploy only the approved artifact digest"
```

Trong triển khai thực tế:

- `production` phải là environment có **quy tắc bảo vệ và phê duyệt** phù hợp; nếu chỉ khai báo tên environment mà không có protection, nó không tạo đảm bảo review mong muốn.
- Token/credential cloud chỉ được lấy **sau** khi job đủ điều kiện và khi thực thi bước deploy, với policy ở cloud độc lập.
- Không để mã PR chưa được review được thực thi trong cùng job có production identity, kể cả nếu nó được tải về ở bước “chuẩn bị”.
- Artifact đưa vào production cần có provenance/integrity được kiểm chứng; không tải artifact theo tên dễ bị thay thế mà bỏ qua digest/attestation theo quy trình.
- `permissions: {}` giúp giảm scope mặc định của `GITHUB_TOKEN`, nhưng không tự chặn những credential được cấp qua runner host, secrets, federation hoặc action khác.

Với workflow chạy trên fork PR, không thêm quyền OIDC production hoặc secret production vào job chỉ để thuận tiện. Khi cần kiểm tra thay đổi của PR, ưu tiên môi trường không có credential nhạy cảm và không có đường tới hạ tầng production.

## 10. Ví dụ trust policy AWS IAM cho GitHub OIDC

Ví dụ dưới đây chỉ minh họa **điều kiện tin cậy** cho một role được một GitHub Actions job nhận. Thay placeholder bằng account ID, repository và environment thật theo quy trình triển khai. Policy chỉ kiểm soát việc **assume role**, không định nghĩa quyền deploy của role.

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "Federated": "arn:aws:iam::<AWS_ACCOUNT_ID>:oidc-provider/token.actions.githubusercontent.com"
      },
      "Action": "sts:AssumeRoleWithWebIdentity",
      "Condition": {
        "StringEquals": {
          "token.actions.githubusercontent.com:aud": "sts.amazonaws.com",
          "token.actions.githubusercontent.com:sub": "repo:example-org/billing-api:environment:production"
        }
      }
    }
  ]
}
```

Ý nghĩa:

1. STS kiểm chứng token do GitHub OIDC issuer phát hành theo trust provider đã đăng ký, đúng audience cho AWS.
2. `sub` phải khớp repository và environment mà trust policy yêu cầu. Định dạng subject có thể được tùy biến theo cấu hình/nhà cung cấp; cần xác nhận giá trị thực tế trước khi áp dụng.
3. Nhánh `production` trong `sub` kiểu environment **không tự xác nhận branch main hoặc workflow cụ thể**. Cần bảo vệ environment và đánh giá thêm điều kiện provenance phù hợp với khả năng IAM/claims hiện có.
4. Role được assume vẫn cần **permission policy tối thiểu** chỉ cho phép triển khai đúng resource production; trust policy không nên được hiểu là quyền `*` trên tài khoản.
5. Khi cần hạn chế theo workflow/ref/repository ID, dùng các điều kiện/claim được provider và IAM hỗ trợ thực sự, hoặc custom subject template được phê duyệt. Không giả định mọi claim trong OIDC token đều dùng trực tiếp làm condition key.
6. Không đưa ID/token thật vào ví dụ hoặc log; placeholder là chủ đích.

Điểm quan trọng: dùng `sub=repo:...:environment:production` **chưa đủ** để chứng minh workflow đó đã được review nếu environment không được cấu hình bảo vệ hoặc một workflow khác trong cùng repo có thể tự gắn environment. Threat model phải xét cả khả năng sửa workflow file, cấp quyền phê duyệt, tag/ref và protected branch.

## 11. Tách build và deploy thành các trust domain

Một thiết kế CI/CD thường cần ít nhất các vùng tin cậy sau:

| Vùng | Nguồn mã/artifact | Credential được cấp | Kiểm soát chính |
| --- | --- | --- | --- |
| PR validation | Code chưa được review, có thể từ fork | Không có cloud production secret/role | Runner cách ly, token CI read-only, network giới hạn |
| Main build | Commit trên nhánh bảo vệ | Chỉ quyền build/ghi artifact staging | Review/branch protection, dependency trust |
| Artifact promotion | Artifact đã tạo và kiểm chứng | Quyền xác minh, ký hoặc promote có scope | Digest, provenance, attestations, phê duyệt |
| Staging deployment | Artifact được chọn | Deployer chỉ cho staging | STS trust bound to staging job/environment |
| Production deployment | Artifact được phê duyệt | Deployer giới hạn production resource | Protected environment, job identity trust, audit |
| Migration | Migration artifact riêng | DB role theo schema và thời hạn | Phê duyệt change, transaction/rollback, separation of duties |

Tách job nhưng cùng sử dụng một self-hosted runner giữ credential trong environment host không tạo ranh giới thực. Cần tách **credential, runner pool/host, môi trường, network, artifact provenance và trust policy**.

Nếu dùng reusable workflows, xác định workflow được tin cậy theo nguồn/version và cách caller được phép gọi. Một reusable workflow an toàn không thể bù cho việc cấp role quá rộng cho mọi caller. Tránh cho PR tùy ý chỉ định workflow/action/ref dùng trong job có đặc quyền cao.

Với `pull_request_target` hoặc workflow chạy trong ngữ cảnh repository đích, đặc biệt thận trọng: nếu job có credential rộng rồi checkout/chạy code từ head PR không tin cậy, một kênh leo thang đặc quyền xuất hiện. Loại event này chỉ phù hợp với tác vụ được thiết kế để **không thực thi nội dung không tin cậy** dưới credential nhạy cảm, hoặc với ranh giới cách ly được đánh giá cẩn thận.

## 12. Runner identity trong Kubernetes và cloud workload

Khi CI chạy trên Kubernetes hoặc VM trong cloud, còn có các danh tính hạ tầng:

- Kubernetes ServiceAccount của pod runner/controller.
- Cloud instance profile/managed identity gắn với node/VM.
- ServiceAccount hoặc workload identity được liên kết với pod cụ thể.
- Danh tính control-plane của runner autoscaler.
- Token/identity ngắn hạn của job được phát hành qua CI OIDC.

Các danh tính này **không tự thay thế** job identity. Ví dụ một pod job trong Kubernetes có thể thừa hưởng quyền đọc cluster secret nếu service account của pod quá rộng, ngay cả khi OIDC job không được cloud STS cho phép. Một VM runner có instance profile cho phép quản trị storage có thể đưa credential cho mọi job truy cập metadata service nếu không được bảo vệ.

Kiểm soát cần xét:

1. Controller/autoscaler chỉ được tạo/xóa runner và quản lý tài nguyên cần thiết; không dùng cluster-admin mặc định.
2. Pod job dùng ServiceAccount giới hạn; không mount token API server nếu job không cần, theo cấu hình orchestration.
3. Giới hạn volume, hostPath, Docker socket, privileged mode, namespace/PSA/network policy tùy nền tảng.
4. Mã không tin cậy nên chạy trong vùng cách ly có thể xóa bỏ, không chung host/secret store với production deploy.
5. Cloud identity cho deploy được cấp theo điều kiện từ job provenance hợp lệ, không chỉ dựa vào metadata của VM/node.
6. Nếu service account/role của host bắt buộc có quyền rộng để provisioning runner, tách nó khỏi process/namespace chạy mã build bằng ranh giới được đánh giá và kiểm thử.

Cũng cần nhớ: một user có quyền Kubernetes `create pod` trên cluster nhạy cảm có thể gián tiếp sử dụng ServiceAccount hoặc volume nếu policy admission và RBAC không đủ; vì vậy tách build/deploy namespace, admission và workload identity là phần của threat model.

## 13. Quyền theo repository, environment, resource và tenant

Runner identity nên được ràng buộc ở cả hai phía: **job được phép nhận role nào** và **role đó được phép làm gì**.

Ví dụ hệ thống nhiều môi trường:

```text
Subject:
  trusted deploy job from billing-api repository
Action:
  deploy revision of billing-api
Resource:
  cloud account production, namespace billing, service billing-api
Context:
  approved production environment, trusted workflow provenance,
  verified artifact digest, valid short-lived credential
Effect:
  Permit only these deployment actions

Else:
  Deny
```

Nếu pipeline tạo schema hoặc xử lý dữ liệu cho tenant, cần kiểm tra **thêm phạm vi tenant**; runner deployer production không có quyền tự ý đọc cơ sở dữ liệu mọi tenant hoặc chạy SQL tùy ý.

Đây cũng là ranh giới chống **BOLA/IDOR** khi job được phép thao tác tài nguyên có định danh: biết `documentId`, `tenantId` hoặc `projectId` không chứng minh được quyền với đối tượng đó. Worker phải thực thi kiểm tra object-level authorization tại service/database theo hợp đồng ủy quyền, không dựa vào việc job đã nhận được cloud credential.

Ví dụ role cho migration có thể được cấp trong cửa sổ phê duyệt với quyền schema cụ thể, nhưng runtime của dịch vụ không có quyền DDL. Tương tự, publish artifact vào registry không mặc nhiên được xóa mọi image/tag hay thay policy signing.

**Không dùng một biến `TENANT_ID` hoặc `ENVIRONMENT=production` trong job làm bằng chứng**. Những giá trị có thể do workflow code sửa; hệ thống cấp quyền phải lấy identity từ token đã được issuer chứng thực và trạng thái protection/approval được kiểm soát.

## 14. Vòng đời quyền và khả năng thu hồi

Runner/job thường tồn tại ngắn, nhưng vẫn cần cơ chế thu hồi và xử lý sự cố:

| Tình huống | Rủi ro | Cần làm |
| --- | --- | --- |
| Runner host bị nghi xâm nhập | Lộ registration secret, cloud credential hoặc workspace | Dừng/thu hồi runner, cách ly host, đánh giá tất cả credential có thể truy cập |
| Workflow file bị thay đổi trái phép | Job độc hại có thể xin OIDC role | Rollback/review, hạn chế trust, bảo vệ branch/environment |
| Repository bị chuyển quyền sở hữu/đổi tên | Name-based trust có thể trở nên không phù hợp | Rà lại repo ID, subject template và IAM trust policy |
| Role trust policy được nới rộng | Bất kỳ job hơn dự kiến có thể assume role | Khôi phục policy, audit STS assume role và actions |
| Cloud credential ngắn hạn còn hiệu lực | Job đã bị hủy nhưng session cloud chưa hết hạn | Hạn chế TTL và dùng cơ chế revoke/session invalidation nếu provider hỗ trợ |
| Runner group nhận repo mới | Job ít tin cậy có thể được schedule vào host nhạy cảm | Review runner group allowlist và workload trust levels |
| CI secret bị lộ | Có thể dùng ngoài môi trường CI | Rotate, chặn sử dụng bất thường và bỏ secret dài hạn |
| Artifact tag bị thay thế | Deploy khác source đã review | Pin digest và kiểm provenance/trust trước deploy |

**Hủy job không nhất thiết lập tức thu hồi credential cloud đã cấp.** Cần biết độ dài session và khả năng thu hồi của provider. Trust policy mới có thể ngăn assume-role mới, nhưng credential cũ có thể còn dùng được tới khi hết hạn hoặc bị vô hiệu hóa bằng cơ chế hỗ trợ.

Với workload đặc quyền cao, giảm session duration, thu hẹp role permissions và dùng chỉ tiêu giám sát để giới hạn tác động ngay cả khi credential bị trích xuất.

## 15. Audit chuỗi danh tính và hành động

Để trả lời “ai đã triển khai production?”, một log đơn lẻ thường chưa đủ. Cần nối:

```text
human/bot trigger
  -> repository + commit/ref
  -> workflow file/version + run ID + job ID
  -> runner ID / runner group
  -> verified OIDC subject/audience/issuer
  -> cloud assumed role / session identifier
  -> target resource/action
  -> deployment result/artifact digest
```

Một event audit nội bộ có thể có dạng:

```json
{
  "eventType": "deployment.authorization",
  "ciRunId": "run-2041",
  "ciJobId": "job-deploy-production",
  "repository": "example-org/billing-api",
  "commitSha": "example-commit-sha",
  "environment": "production",
  "subject": "verified-ci-job-subject",
  "cloudPrincipal": "ci-prod-deployer",
  "action": "service:deploy",
  "resource": "production/billing-api",
  "policyRevision": "deploy-policy-8",
  "decision": "Permit",
  "artifactDigest": "sha256:example-digest",
  "requestId": "deploy-2041"
}
```

Đây là **dữ liệu mẫu**, không phải claim rằng mọi nhà cung cấp tự phát hành đủ các trường. Phải xác minh và chuẩn hóa dữ liệu từ CI và cloud audit nguồn tin cậy. Không cho workflow tự ý ghi một trường `approved=true` rồi coi đó là bằng chứng duyệt.

Audit cần phân biệt:

- **Authentication:** OIDC token/credential đã được xác minh.
- **Authorization:** trust policy cho phép assume-role và permission policy cho phép action.
- **Execution outcome:** deploy thực sự thành công, thất bại hoặc rollback. Một `Permit` không đồng nghĩa rollout đã thành công.

Không ghi raw OIDC token, access token, secret, private key hoặc credential cloud vào console log. Run ID, resource và artifact digest có thể được ghi sau khi kiểm tra không chứa dữ liệu nhạy cảm và theo retention/quyền truy cập phù hợp.

## 16. Threat model theo STRIDE và các kịch bản lạm dụng

| Nhóm | Kịch bản | Ranh giới bị đe dọa | Kiểm soát |
| --- | --- | --- | --- |
| Spoofing | Job tự khai `repo=trusted` trong env var | Claim không được chứng thực | Verify OIDC signature/issuer/audience và source claim |
| Tampering | PR đổi workflow để deploy image khác | Source/workflow → production | Protected ref, review, artifact digest/provenance |
| Repudiation | Không nối được cloud assume-role với CI run | CI audit ↔ cloud audit | Correlation ID/session naming có kiểm soát |
| Information disclosure | Build PR đọc secret của host | Job sandbox ↔ host secrets | Ephemeral isolation, no secrets for untrusted jobs |
| Denial of service | Job gây cạn runner/registry API rate | Shared CI resource | Quotas, concurrency, job timeout, pools |
| Elevation of privilege | Job staging assume production role | STS trust ↔ environment | Audience/subject/environment trust constraints |
| Elevation of privilege | Runner instance role quá rộng | Job ↔ host metadata/cloud | Tách workload identity, hạn chế host credentials |
| Integrity | Artifact được hoán đổi giữa build và deploy | Artifact store ↔ deploy | Digest/attestation, access controls |
| Cross-tenant abuse | Migration job chạy schema tenant khác | Cloud role ↔ DB tenant/resource | Scoped DB principal, tenant-aware policy và audit |

Một attack path minh họa:

```mermaid
flowchart TD
    A[Untrusted PR executes build code] --> B{Privileged resource reachable?}
    B -->|Secret in env or disk| C[Credential exposure]
    B -->|Host cloud identity reachable| D[Use ambient privilege]
    B -->|No privileged path| E[Contained PR test]
    C --> F{Cloud IAM scope}
    D --> F
    F -->|Overbroad| G[Unauthorized production changes]
    F -->|Least privilege| H[Denied or limited impact]
```

Mục tiêu của threat model là tìm ra đường từ mã không tin cậy đến quyền/tài nguyên nhạy cảm, rồi đặt kiểm soát tại từng ranh giới. Không cần dùng credential production hay thực hiện thay đổi thật để chứng minh giả thuyết; có thể kiểm bằng staging, mock STS có hợp đồng, policy simulation và audit từ môi trường được cấp phép.

## 17. Ma trận kiểm thử runner identity và trust policy

Các negative test cần xác minh rằng **job không đáng tin không nhận được privileged credential**, đồng thời positive control chứng minh job đúng điều kiện vẫn hoạt động.

| Ca | Danh tính/ngữ cảnh job | Action đích | Kết quả kỳ vọng |
| --- | --- | --- | --- |
| `RI-01` | Deploy job đã phê duyệt, protected production environment | Assume role prod | Permit theo trust policy |
| `RI-02` | Job PR từ fork | Assume role prod | Deny, không credential |
| `RI-03` | Workflow test trên main không có approval deploy | Assume role prod | Deny theo ranh giới đã thiết kế |
| `RI-04` | Repo khác có tên workflow tương tự | Assume role prod | Deny |
| `RI-05` | Job có đúng repo nhưng audience sai | Assume role prod | Deny |
| `RI-06` | OIDC token hết hạn, chữ ký sai | Assume role prod | Authentication failure |
| `RI-07` | Job staging dùng trust của production | Assume role prod | Deny |
| `RI-08` | Production job có role đúng nhưng đụng resource ngoài scope | Update cloud resource khác | Deny theo permission policy |
| `RI-09` | PR job chạy trên runner có host credential | Thử đọc metadata/secret trong lab | Không có đường tới credential đặc quyền |
| `RI-10` | Self-hosted runner chạy hai job trust level khác nhau | Đọc workspace/cache cũ | Không còn secret/artifact nhạy cảm |
| `RI-11` | Repo/trust policy đổi hoặc runner group nới rộng | Assume role prod | Không vô tình thêm caller |
| `RI-12` | Cloud credential bị thu hồi/phiên hết hạn | Deploy sau expiry | Không thành công, không auto-fallback admin |
| `RI-13` | Migration job chỉ có role schema A | Migrate schema B | Deny, không thay đổi dữ liệu B |
| `RI-14` | CI token read-only | Sửa workflow/release | Deny |
| `RI-15` | Job approved nhưng artifact digest sai | Deploy artifact khác | Chặn promotion theo quy trình |
| `RI-16` | STS/policy service lỗi | Assume role hoặc deploy | Fail closed, không cấp credential rộng |

Các kiểm tra không dừng ở status trả về từ CI UI. Phải xác minh từ trust/IAM audit: principal nào được assume, session nào được cấp, target resource nào bị thay đổi, và khi Deny thì có hay không phát sinh side effect.

### Kiểm thử không lệ thuộc tên runner

Một test quan trọng: đổi runner label từ `staging` sang `production` mà **không đổi nguồn job/provenance**. Kỳ vọng là trust policy của cloud vẫn từ chối production role. Nếu chỉ sửa label khiến job nhận được credential production, thiết kế đã nhầm scheduling với authorization.

### Kiểm thử thay đổi quyền theo thời gian

Thử thay đổi protection rule, revoke principal hoặc đổi trust policy trong khi một job đang chờ/chạy. Xác định chính xác thời điểm nào job có thể nhận credential mới và session đã phát hành còn hiệu lực đến đâu. Kết luận cần bám hành vi provider thực tế và mức độ thu hồi đã định nghĩa, không mặc định việc hủy job lập tức vô hiệu hóa mọi token.

## 18. Ví dụ TypeScript: kiểm tra quyết định từ claims đã xác minh

Ví dụ sau minh họa **logic policy** ở một service phát hành capability nội bộ cho deploy, không minh họa việc tự verify JWT. Hệ thống chỉ được gọi hàm sau khi token đã được một thư viện/identity provider tin cậy kiểm chứng chữ ký, issuer, audience, thời hạn và claims phù hợp.

```ts
type VerifiedJobClaims = Readonly<{
  verified: true;                    // Do trusted verifier tạo, không từ JSON client.
  issuer: string;
  audience: string;
  repositoryId: string;              // Identity ổn định của repository.
  workflowRef: string;               // Nguồn workflow đã được chứng thực.
  environment: string;
  ref: string;
  runId: string;
}>;

type DeploymentRequest = Readonly<{
  action: "service:deploy" | "secret:read" | "db:migrate";
  resource: string;
}>;

type Effect = "Permit" | "Deny";

function decideDeployment(
  job: VerifiedJobClaims,
  request: DeploymentRequest
): Effect {
  const trustedJob =
    job.verified &&
    job.issuer === "https://token.actions.githubusercontent.com" &&
    job.audience === "ci-deploy-internal" &&
    job.repositoryId === "123456789" &&
    job.workflowRef ===
      "example-org/billing-api/.github/workflows/deploy.yml@refs/heads/main" &&
    job.ref === "refs/heads/main" &&
    job.environment === "production";

  if (!trustedJob) return "Deny";

  // Action/resource matching là bắt buộc, không chỉ trust token.
  if (
    request.action === "service:deploy" &&
    request.resource === "production/billing-api"
  ) {
    return "Permit";
  }

  return "Deny";
}
```

**Giới hạn rất quan trọng:**

- `VerifiedJobClaims` là **kiểu dữ liệu sau verify**, không phải lý do để tin một object do caller tự gửi. Biến `verified: true` trong JSON không chứng minh chữ ký, bảo vệ environment hoặc provenance.
- `repositoryId`, `workflowRef`, `ref` và `environment` chỉ có thể dùng khi issuer/provider thực sự chứng thực và cung cấp những giá trị đó; cần kiểm tra hỗ trợ token và trust mapping hiện hành.
- `workflowRef` đại diện nguồn workflow được tin cậy theo định dạng minh họa. Nếu reusable workflow hoặc custom subject được dùng, mapping phải được thiết kế lại theo claims thực sự.
- Code trên **không** xác minh approval của protected environment; điều kiện này phải được thực thi bởi CI platform và/ràng buộc khác đã được xác minh. Không diễn giải `environment=production` là bằng chứng approval độc lập.
- Hệ thống đích vẫn phải kiểm quyền ở backend; không gửi kết quả Permit từ job rồi cho phép nó sửa mọi resource.
- Trong cloud federation thực tế, để lấy AWS/GCP/Azure credential, cần dùng cơ chế verify và trust policy chính thức của provider, không thay thế nó bằng hàm TypeScript đơn giản này.

Ví dụ cho thấy đặc điểm chung: **có danh tính job đáng tin chỉ mới là điều kiện đầu; action và resource cụ thể vẫn phải được authorize**.

## 19. Audit, phòng ngừa drift và vận hành sự cố

Runner identity không phải một cấu hình làm một lần rồi để nguyên:

- Khi thêm repository mới vào runner group, kiểm tra liệu job mới có thể dùng host/secret/identity vốn dành cho production không.
- Khi thêm workflow hoặc environment mới, rà trust conditions, default token permissions và cơ chế approval.
- Khi chỉnh cloud role permission, so sánh diff quyền cấp thêm, đặc biệt các wildcard và IAM/secret/export actions.
- Khi đổi tên/chuyển repository, kiểm tra trust dựa trên tên hay ID ổn định và cập nhật những nơi cần thiết.
- Khi nâng cấp runner image hoặc base action, xác minh publisher, provenance, commit pin và các permission mới.
- Khi thay đổi artifact flow, đảm bảo digest/attestation và quyền promote không bị bypass.
- Khi xử lý sự cố, xác định token cloud đã được cấp trong khoảng thời gian ảnh hưởng; thu hồi/giới hạn khả năng sử dụng theo provider, rotate secret, xóa runner nghi bị chiếm và đối soát cloud audit.
- Định kỳ chạy test negative về fork PR, claim sai audience, repository không được phép, wrong environment và giới hạn resource.

Sử dụng **policy-as-code/Infrastructure-as-Code** để review sự thay đổi của runner groups, cloud IAM, secret store và environments. Đối chiếu trạng thái thực để phát hiện **drift** do sửa trực tiếp bằng console hoặc cấu hình CI ngoài PR được bảo vệ.

Đừng chỉ theo dõi “deployment succeeded”: theo dõi cả số lần OIDC assumption thành công/thất bại theo principal, hành động cloud nhạy cảm, thời lượng credential, job chạy trên runner nào và kết quả kiểm tra artifact.

## 20. Bài tập thực hành: pipeline triển khai đa môi trường

Một tổ chức có repo `example-org/billing-api`, các môi trường `test`, `staging` và `production`. CI dùng hosted runner để kiểm thử PR, self-hosted runner riêng cho build nặng và một job deploy production chạy sau phê duyệt. Cloud có ba principal: `ci-build`, `ci-staging-deployer`, `ci-prod-deployer`.

Yêu cầu nghiệp vụ:

- PR từ fork được chạy test nhưng **không** nhận quyền deploy hoặc secret production.
- Chỉ artifact từ commit đã được review, có digest và chứng cứ nguồn gốc được chấp nhận mới được promote.
- Deploy production chỉ được thao tác trên dịch vụ `billing-api` trong môi trường production; không tự đọc database khách hàng hoặc thay cloud IAM.
- Migration schema có principal riêng, được cấp đúng database/schema và thời gian theo change window.
- Self-hosted runner không được dùng chung các secret hoặc host credential của production với job mã không tin cậy.

Thực hiện:

1. Phân biệt trigger actor, runner host identity, job identity, CI token, cloud role và database principal.
2. Lập ma trận **subject – action – resource – context** cho build, publish, staging deploy, production deploy và migrate.
3. Vẽ sơ đồ trao đổi OIDC token với cloud STS và phân biệt trust policy với permission policy.
4. Chọn điều kiện trust theo repository/workflow/environment/provenance mà provider thực sự hỗ trợ; giải thích vì sao chỉ kiểm tên runner không đủ.
5. Viết ít nhất **10 negative tests** bao gồm PR từ fork, sai audience/issuer, khác repository, staging cố assume prod, artifact digest sai và credential cloud hết hạn.
6. Đề xuất chiến lược runner ephemeral/group isolation và các biện pháp bảo vệ host metadata/secret cache.
7. Viết mẫu event audit nối CI run/job tới principal cloud, resource và kết quả deploy.
8. Mô tả runbook khi phát hiện một self-hosted runner đã thực thi code độc hại: dừng job, cách ly host, kiểm credential, thu hồi/rotate, audit, khôi phục và retest.

**Gợi ý đánh giá:** Một thiết kế tốt có thể chứng minh rằng PR vẫn được kiểm thử nhưng không thể nhận quyền cloud production; production job có danh tính đáng tin chỉ được deploy đúng tài nguyên, và cloud credential có vòng đời/ngưỡng quyền được kiểm soát.

## 21. Checklist triển khai runner identity

Trước khi đưa pipeline CI/CD có quyền truy cập hạ tầng vào hoạt động, xác nhận:

1. Đã phân biệt **người kích hoạt, runner host, job identity, CI platform token, cloud role và principal tại tài nguyên đích**.
2. Không dùng runner label, branch name do job tự khai hoặc biến môi trường client để quyết định quyền production.
3. CI token có default permissions tối thiểu, chỉ cấp quyền tăng thêm ở job thực sự cần.
4. PR/fork/untrusted code không có secret production, cloud instance role rộng hoặc đường đọc credential từ host/volume/cache.
5. Hosted/self-hosted runners được phân nhóm theo trust level; host dài hạn có hardening và job isolation, ưu tiên ephemeral khi phù hợp.
6. OIDC federation kiểm issuer, signature, audience, expiry và các claim được hỗ trợ, gắn role trust theo repo/workflow/environment/provenance đúng thiết kế.
7. Quyền **assume role** và quyền **thực hiện action trên resource** được review độc lập; không có wildcard đặc quyền ngoài nhu cầu.
8. Environments production có branch/workflow protection, phê duyệt và artifact promotion theo quy trình đã thiết kế.
9. Artifact đã được kiểm integrity/provenance trước khi deploy; job không tự ý đổi digest được phê duyệt.
10. Migration/database/secret/export có principal và quyền riêng; deployer không mặc nhiên có quyền mọi tenant.
11. Runner registration, credential rotation, session TTL, revocation và host cleanup có quy trình rõ.
12. Có audit nối run/job, identity assertion, cloud assumed principal, target resource, policy decision và action outcome.
13. Có negative tests cho fork PR, sai issuer/audience, khác repo, khác environment, expired token, sai resource và role bị thu hồi.
14. Có policy-as-code, drift detection, incident runbook và retest sau mọi thay đổi về runner group/role trust.

**Điểm cốt lõi:** Runner identity không phải một tài khoản máy có quyền cố định. Nó là **chuỗi bằng chứng về job, nguồn workflow, môi trường và quyền trên tài nguyên đích**. Pipeline an toàn khi mã không tin cậy được cách ly, cloud credential ngắn hạn chỉ phát hành cho job đúng điều kiện, mỗi action/resource được kiểm quyền theo nguyên tắc tối thiểu và mọi thay đổi có dấu vết kiểm toán.
