# Giới hạn danh tính triển khai theo môi trường và tài nguyên

Trong module `DEVSECOPS_PIPELINE_SECURITY`, bước triển khai là một trong những hoạt động có đặc quyền cao nhất của pipeline. Job deploy có thể thay đổi workload đang chạy, cấu hình mạng, secret, quyền truy cập, database hoặc tài nguyên cloud. Nếu mọi môi trường dùng chung một service account hoặc một role có quyền quản trị rộng, một lỗi trong workflow staging, pull request hoặc action bên thứ ba có thể trở thành đường đi vào production.

Danh tính triển khai cần được giới hạn theo **môi trường**, **tài nguyên**, **hành động**, **nguồn gọi** và **thời gian**. Job staging chỉ được tác động staging; job production chỉ nhận role production sau khi ref, workflow, artifact, approval và policy đã được xác minh. Ngay cả khi một identity có thể deploy, nó cũng chỉ nên cập nhật đúng service/namespace/cluster hoặc nhóm tài nguyên cần thiết. Không dùng một credential dùng chung cho build, publish, signing và deploy.

## 1. Vì sao cần tách danh tính theo môi trường?

Các môi trường development, test, staging và production có mức độ nhạy cảm khác nhau. Chúng thường chứa dữ liệu, network route, secret và tài nguyên với giá trị khác nhau. Dùng chung một danh tính cho tất cả môi trường làm mất ranh giới bảo mật: bất kỳ job nào có credential đó đều có thể tác động đến mọi môi trường mà identity được cấp quyền.

Các tình huống rủi ro thường gặp:

- Job test dùng cùng cloud access key với job production và vô tình nhận quyền deploy production.
- Workflow staging có thể assume role production vì trust policy chỉ kiểm tra organization hoặc repository, không kiểm tra environment/ref.
- Một service account Kubernetes có quyền `cluster-admin` được dùng cho mọi namespace.
- Deploy token có quyền sửa tất cả ứng dụng, secret và network policy trong cluster dù chỉ cần cập nhật một deployment.
- Pull request thay đổi script deploy hoặc action bên thứ ba rồi chạy trong job có production credential.
- Job publish artifact cũng được cấp quyền deploy, khiến compromise ở bước publish có thể thay đổi production.
- Một credential tĩnh tồn tại lâu trên runner, bị đọc từ workspace hoặc log và được tái sử dụng ngoài pipeline.
- Approval được cấp cho staging nhưng pipeline sử dụng lại để deploy production.

Tách identity giúp giới hạn thiệt hại khi một job, runner hoặc workflow bị xâm nhập. Nếu credential staging bị lộ, nó không nên có quyền đọc secret production hoặc sửa tài nguyên production. Nếu role deploy chỉ được phép cập nhật một service, lỗi ở job đó không nên cho phép tạo user quản trị hoặc thay đổi toàn bộ cloud account.

## 2. Phân biệt danh tính, quyền và phạm vi tài nguyên

Danh tính trả lời “ai hoặc workload nào đang thực hiện hành động?”. Quyền trả lời “danh tính đó được phép làm gì?”. Phạm vi tài nguyên trả lời “quyền đó áp dụng lên đối tượng nào?”. Cả ba phải được giới hạn cùng lúc.

| Thành phần | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Principal/identity | Ai gọi API hoặc assume role? | GitHub Actions workflow, service account, managed identity |
| Authentication | Bằng chứng nào xác nhận danh tính? | OIDC token, workload identity, certificate hoặc credential tạm |
| Authorization | Hành động nào được phép? | Update deployment, read config, restart service |
| Resource scope | Hành động áp dụng lên đâu? | Một project, resource group, cluster, namespace hoặc service |
| Conditions | Khi nào danh tính được dùng? | Repository/ref/environment/workflow đã bảo vệ |
| Session lifetime | Quyền tồn tại bao lâu? | Credential chỉ sống trong thời gian job cần thiết |
| Audit context | Làm sao truy vết hành động? | Run ID, commit SHA, workflow identity, role session và deployment ID |

Không dừng ở việc tạo một role riêng cho production. Nếu role đó có `*` trên mọi resource hoặc có quyền quản trị IAM, việc tách tên role không tạo ra least privilege. Cần giới hạn action và resource cụ thể, đồng thời kiểm tra quyền gián tiếp qua group, inherited role, policy attachment hoặc service account binding.

## 3. Ma trận danh tính theo môi trường

Mỗi môi trường nên có identity và policy riêng. Tên identity cần thể hiện mục đích, môi trường và hệ thống sở hữu để dễ review và audit.

| Môi trường | Danh tính ví dụ | Quyền điển hình | Giới hạn quan trọng |
|---|---|---|---|
| Development | `ci-deploy-dev` | Cập nhật workload dev, đọc config dev | Không truy cập staging/production; không quản trị IAM |
| Test/QA | `ci-deploy-test` | Cập nhật namespace test, chạy migration test | Chỉ tài nguyên test; dữ liệu giả hoặc đã kiểm soát |
| Staging | `ci-deploy-staging` | Cập nhật service staging và config tương ứng | Chỉ nhận artifact đã qua gate; không dùng production secret |
| Production | `ci-deploy-prod` | Cập nhật service production được chỉ định | Yêu cầu protected ref, approval, artifact digest và session ngắn hạn |
| Disaster recovery | `ci-deploy-dr` | Thao tác trên tài nguyên DR theo quy trình | Chỉ bật trong workflow/approval khẩn cấp, có audit riêng |

Không cần tạo identity mới cho mọi thao tác nhỏ nếu hệ thống đã có cách giới hạn permission theo resource. Tuy nhiên, identity của các môi trường có mức rủi ro khác nhau phải được phân tách rõ. Tên role riêng nhưng cùng chia sẻ một key tĩnh hoặc cùng có quyền assume lẫn nhau không tạo ra sự cô lập thực sự.

Ma trận cũng cần bao gồm tài nguyên phụ trợ. Ví dụ, staging deploy có thể cần đọc staging secret, ghi staging deployment, đọc image registry và truy cập staging database migration endpoint. Nó không cần đọc production secret, sửa production DNS hoặc tạo IAM role.

## 4. Giới hạn theo tài nguyên và hành động

Một identity chỉ nên được cấp đúng các API/action cần để hoàn thành một nhiệm vụ cụ thể. Hãy phân rã quy trình deploy thành thao tác thực tế thay vì cấp quyền quản trị tổng quát.

Ví dụ với một service container:

| Tác vụ | Quyền có thể cần | Quyền nên tránh |
|---|---|---|
| Đọc artifact | Pull image theo digest từ registry | Xóa image hoặc quản trị toàn registry |
| Cập nhật workload | Patch deployment/service được chỉ định | Tạo cluster, sửa mọi namespace hoặc `cluster-admin` |
| Đọc config | Đọc config/secret của đúng service và môi trường | List/get mọi secret trong cluster |
| Theo dõi rollout | Đọc trạng thái deployment/pod của service | Sửa node, network policy hoặc admission controller |
| Chạy migration | Gọi migration job/schema được chỉ định | Quyền DBA toàn bộ database nếu không cần |
| Rollback | Khôi phục revision/service theo policy | Xóa namespace hoặc thay đổi cluster-wide |

Quyền cần được giới hạn cả theo resource ARN/ID, namespace, project, resource group hoặc label selector tùy nền tảng. Tránh wildcard resource nếu nền tảng hỗ trợ resource-level scope. Nếu API không hỗ trợ giới hạn đủ hẹp, cân nhắc tách service, dùng deployment controller trung gian hoặc đặt một lớp policy kiểm tra request.

Không cấp quyền tạo hoặc sửa IAM role cho deploy identity. Quyền thay đổi identity/policy có thể cho phép principal tự nâng quyền. Tách quyền quản trị hạ tầng và quản lý quyền truy cập khỏi quyền cập nhật ứng dụng.

## 5. Dùng workload identity/OIDC thay cho credential dài hạn

Credential tĩnh như access key, service principal secret hoặc kubeconfig lâu dài có thể bị sao chép và sử dụng ngoài pipeline. Nếu nền tảng hỗ trợ, ưu tiên workload identity federation/OIDC để job đổi token có thời hạn lấy credential tạm.

Luồng tổng quát:

1. CI platform xác thực workflow/job và phát hành OIDC token.
2. Job gửi token đến cloud/provider identity endpoint.
3. Provider kiểm tra issuer, audience, subject và các claim được cấu hình.
4. Nếu trust policy đạt, provider cấp session credential ngắn hạn cho role được chỉ định.
5. Job sử dụng session để deploy đúng resource scope.
6. Session hết hạn hoặc bị thu hồi theo cơ chế provider; audit ghi principal và session context.

OIDC không tự động tạo least privilege. Nếu trust policy chỉ kiểm tra issuer hoặc organization, nhiều workflow có thể nhận cùng role. Nếu role có quyền rộng, credential ngắn hạn vẫn có thể gây thiệt hại lớn trong thời gian hiệu lực. Cần ràng buộc danh tính nguồn và permission của role.

Các claim cần đánh giá theo nền tảng:

- `iss`: issuer phải là CI provider được phê duyệt.
- `aud`: audience phải dành cho đúng cloud/provider/service.
- `sub`: subject cần ràng buộc repository, branch/tag hoặc environment theo policy.
- Repository/owner identity: chỉ cho phép repository được chỉ định.
- Ref/event: chỉ protected branch hoặc release tag; từ chối fork/PR cho role production.
- Workflow identity: giới hạn workflow file/reusable workflow được phép yêu cầu role.
- Environment: chỉ cấp role production khi job chạy trong environment có protection rule.

Claim cụ thể và khả năng kiểm tra khác nhau giữa provider. Không sao chép nguyên một trust policy từ môi trường khác mà không xác minh token thực tế và semantics của provider.

## 6. Ràng buộc danh tính deploy với environment protection

Environment là một phần của trust boundary. Với GitHub Actions, có thể khai báo environment trong job và cấu hình required reviewers, allowed branches/tags, wait timer hoặc protection rule tương ứng trong repository settings.

Ví dụ job production:

```yaml
permissions: {}

jobs:
  deploy-production:
    if: github.event_name == 'push' && startsWith(github.ref, 'refs/tags/v')
    runs-on: [self-hosted, production-deploy]
    environment: production
    permissions:
      contents: read
      id-token: write
    steps:
      - name: Verify release artifact
        run: ./ci/verify-release-artifact.sh
      - name: Obtain production workload identity
        run: ./ci/exchange-oidc-token.sh
      - name: Deploy approved digest
        run: ./ci/deploy-by-digest.sh
```

Đây là khung minh họa; `production` phải được cấu hình protection rule ở repository settings, không chỉ khai báo trong YAML. Tag phải được bảo vệ bằng ruleset và job cần xác minh commit, provenance, test evidence, chữ ký và digest trước khi deploy. `<self-hosted, production-deploy>` chỉ là nhãn định tuyến; runner group, provisioning và quyền quản trị phải được giới hạn để PR không thể sử dụng runner production.

Environment approval cần gắn với release context và artifact digest. Nếu artifact thay đổi sau approval, yêu cầu đánh giá lại. Approval staging không thay thế approval production. Không lưu production credential ở repository secret dùng chung nếu chỉ một environment cần sử dụng.

## 7. Ví dụ trust policy cho GitHub OIDC

Một trust policy tốt giới hạn role production cho workflow release cụ thể, repository cụ thể và environment/ref được bảo vệ. Cấu trúc claim và cách ánh xạ sang điều kiện provider có thể thay đổi; ví dụ dưới đây chỉ mô tả ý tưởng kiểm soát, không phải policy JSON dùng trực tiếp cho một cloud cụ thể.

```text
ALLOW assume production-deploy-role WHEN:
  issuer == approved_ci_issuer
  AND audience == production_identity_audience
  AND repository == "acme/payments-api"
  AND workflow == ".github/workflows/release.yml"
  AND ref is a protected release tag
  AND environment == "production"
  AND event is an approved release event
DENY otherwise
```

Nếu provider chỉ hỗ trợ một số claim trong trust condition, cần dùng combination phù hợp với tài liệu provider và bảo vệ workflow/environment ở CI platform. Đảm bảo role không thể được assume từ workflow khác chỉ vì cùng repository. Với reusable workflow, xác minh claim thể hiện caller/callee theo đúng cách provider phát hành.

Không dùng subject pattern quá rộng như mọi branch trong organization cho role production. Không cho phép `pull_request`, `pull_request_target` hoặc workflow_dispatch từ ref tùy ý nhận role production. Nếu cần triển khai khẩn cấp, tạo quy trình break-glass riêng với approval, thời hạn, audit và quyền tối thiểu.

## 8. Phân tách identity theo dịch vụ và nhiệm vụ

Ngay cả trong cùng production, các workload có thể cần quyền khác nhau. Một identity deploy frontend không nên đọc database credential của backend; một job chạy migration không nên có quyền thay đổi network policy hoặc IAM.

Ví dụ phân tách:

| Identity | Phạm vi | Nhiệm vụ |
|---|---|---|
| `prod-deploy-api` | API deployment/service trong namespace `payments` | Cập nhật image digest và rollout API |
| `prod-deploy-web` | Web deployment/service trong namespace `frontend` | Cập nhật frontend và kiểm tra rollout |
| `prod-migrate-payments` | Database migration endpoint/schema `payments` | Chạy migration đã phê duyệt |
| `prod-read-observability` | Metrics/log/health endpoint | Xác minh sau triển khai, không sửa workload |
| `prod-rollback-api` | Rollback API theo revision đã lưu | Khôi phục phiên bản trước theo quy trình |

Không nhất thiết mỗi identity phải có một credential tĩnh. Có thể dùng cùng cơ chế federation nhưng ánh xạ đến role/service account riêng theo job. Mục tiêu là tách quyền và điều kiện sử dụng, không chỉ tách tên.

## 9. Giới hạn Kubernetes RBAC theo namespace và resource

Với workload chạy trên Kubernetes, deploy identity thường tương tác qua Kubernetes API bằng service account hoặc credential do cloud identity mapping cấp. Tránh cấp `cluster-admin` cho pipeline ứng dụng nếu chỉ cần cập nhật một vài resource trong namespace.

Ví dụ Role chỉ cho phép đọc và cập nhật Deployment trong namespace `payments`:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: ci-deploy-payments
  namespace: payments
rules:
  - apiGroups: ["apps"]
    resources: ["deployments"]
    resourceNames: ["payments-api"]
    verbs: ["get", "patch", "update"]
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list"]
```

RoleBinding nên gắn Role này với đúng service account/identity được cấp cho job production deploy. `resourceNames` có thể giới hạn một số thao tác theo tên resource; cần xác minh hành vi của verb/API cụ thể, vì không phải mọi thao tác `create` hoặc `list` đều có thể giới hạn bằng resourceNames theo cách mong muốn. Nếu pipeline cần cập nhật ConfigMap hoặc chạy Job migration, thêm đúng resource/verb và tên cụ thể sau khi review.

Không cấp quyền đọc tất cả Secret chỉ để deploy. Kubernetes Secret thường chứa credential; quyền `list`/`get` rộng có thể làm lộ nhiều ứng dụng. Nếu deploy cần cập nhật một Secret, cân nhắc dùng external secret controller hoặc service chuyên trách với scope hẹp. Không cấp quyền tạo Role/RoleBinding cho deploy identity vì có thể tự nâng quyền.

## 10. Giới hạn quyền cloud theo resource scope

Cloud IAM thường cho phép giới hạn role theo project/account, resource group, resource ARN/ID hoặc condition. Hãy dùng scope nhỏ nhất mà API hỗ trợ.

Ví dụ, một role deploy chỉ nên:

- Đọc image từ đúng registry/repository.
- Cập nhật đúng workload/service hoặc nhóm tài nguyên.
- Đọc config/secret của đúng environment nếu thực sự cần.
- Ghi deployment event hoặc metadata cần thiết.
- Đọc trạng thái rollout và health check.

Role không nên:

- Tạo user, access key, service principal hoặc IAM role.
- Thay trust policy hoặc gán quyền cho principal khác.
- Đọc mọi secret trong account/project.
- Xóa registry repository hoặc artifact dùng chung.
- Thay network route, firewall hoặc cluster control plane nếu deploy ứng dụng không cần.
- Tạo hoặc sửa resource ngoài danh sách service được giao.

Nếu API yêu cầu quyền rộng cho một thao tác, hãy kiểm tra có controller/service trung gian nào có thể nhận request đã validate và thực hiện thay job không. Tránh cấp quyền quản trị chỉ vì một lệnh deploy tiện lợi cần nhiều API.

## 11. Tách quyền đọc artifact, publish và deploy

Quy trình phát hành có nhiều giai đoạn. Nếu cùng một identity vừa build, vừa ký, vừa publish, vừa deploy, một lỗi trong bất kỳ giai đoạn nào có thể chiếm toàn bộ chuỗi.

| Giai đoạn | Identity | Quyền chính |
|---|---|---|
| Build | `ci-build` | Đọc source/dependency, ghi artifact tạm |
| Scan/verify | `ci-verify` | Đọc artifact, SBOM, provenance và report |
| Sign | `ci-sign` hoặc signing service | Ký digest đã được policy cho phép |
| Publish | `ci-publish` | Ghi đúng repository/namespace registry |
| Deploy staging | `ci-deploy-staging` | Cập nhật staging resources |
| Deploy production | `ci-deploy-production` | Cập nhật production resources được chỉ định |

Deploy job chỉ nên đọc artifact đã được ký và xác minh theo digest. Không để deploy job tự build lại từ source hoặc tải artifact theo tag mới nhất. Nếu cần thay đổi artifact, quay lại build/verify/sign flow và tạo release record mới.

## 12. Quản lý credential tạm và session lifetime

Credential deploy cần sống đủ lâu để hoàn thành thao tác nhưng không lâu hơn cần thiết. Session dài hạn tăng thời gian attacker có thể sử dụng credential sau khi chiếm runner hoặc log.

Các yêu cầu:

- Ưu tiên OIDC/workload identity hoặc credential tạm do secret manager cấp.
- Giới hạn session duration theo thời gian triển khai và yêu cầu rollback đã định nghĩa.
- Không lưu access key/kubeconfig lâu dài trong runner image hoặc repository.
- Không truyền token qua command-line argument nếu có cơ chế an toàn hơn.
- Không ghi token vào log, output, cache hoặc artifact.
- Thu hồi session hoặc credential tạm khi job kết thúc nếu provider hỗ trợ.
- Xoay vòng credential khi nghi ngờ lộ và rà soát audit log.
- Tách credential staging và production; không dùng một token cho nhiều môi trường.

Nếu job deploy cần credential cho nhiều bước, chỉ cấp ở job đó và tránh để action không liên quan chạy trong cùng job. Mọi step trong một job có thể có quyền truy cập environment và token của job theo cơ chế nền tảng. Nếu cần dùng action bên thứ ba, đánh giá kỹ hoặc tách action sang job không có credential nhạy cảm.

## 13. Kiểm soát network và đường truy cập từ runner

Identity hẹp vẫn có thể bị lạm dụng nếu runner có thể kết nối đến mọi endpoint và credential có quyền vượt khỏi mục tiêu. Network policy là lớp bổ sung để giảm đường đi.

Ví dụ:

- Staging runner chỉ truy cập staging control plane, staging registry và observability staging.
- Production deploy runner chỉ truy cập endpoint triển khai production và registry đã được phê duyệt.
- Build/test runner không truy cập production control plane, metadata service hoặc secret admin endpoint.
- Runner không có inbound access tùy ý từ internet hoặc network tenant khác.
- Egress proxy/firewall ghi log và allowlist endpoint cần thiết.

Không dựa vào network segmentation để thay thế IAM. Một role có quyền production vẫn nguy hiểm nếu runner vô tình được nối vào production network. Ngược lại, IAM hẹp nhưng network quá rộng vẫn có thể để lộ dữ liệu hoặc mở đường lateral movement. Kết hợp cả hai và kiểm tra DNS, route, proxy, metadata service và private endpoint.

## 14. Approval và separation of duties

Triển khai production nên có kiểm soát approval độc lập với người tạo thay đổi hoặc build artifact khi rủi ro yêu cầu. Approval cần xác định đúng artifact digest, môi trường, thời gian và phạm vi triển khai.

Các biện pháp:

- Protected branch/tag và required review cho thay đổi source/workflow.
- Environment protection với required reviewers cho production.
- Tách người thay đổi IAM/trust policy khỏi người thực hiện deploy.
- Tách signer khỏi deployer; deployer chỉ xác minh chữ ký và dùng artifact đã ký.
- Yêu cầu change ticket hoặc maintenance window nếu quy trình tổ chức quy định.
- Approval hết hiệu lực nếu digest, target hoặc cấu hình quan trọng thay đổi.
- Break-glass có danh tính riêng, thời hạn ngắn, lý do bắt buộc và audit đầy đủ.

Không dùng biến môi trường do người khởi chạy tự đặt như `SKIP_APPROVAL=true` để bỏ qua environment protection. Các điều kiện phê duyệt cần được quản lý ở CI platform hoặc hệ thống change management, không chỉ trong script repository có thể bị sửa.

## 15. Ví dụ GitHub Actions dùng identity riêng theo environment

Ví dụ dưới đây minh họa hai job staging và production dùng environment và quyền OIDC riêng. Các job cần lấy artifact đã được xác minh từ cùng release record; action SHA là placeholder.

```yaml
name: environment-scoped-deploy

on:
  workflow_dispatch:
    inputs:
      release_digest:
        description: Verified artifact digest
        required: true
        type: string

permissions: {}

jobs:
  deploy-staging:
    runs-on: [self-hosted, staging-deploy]
    environment: staging
    permissions:
      contents: read
      id-token: write
    steps:
      - name: Validate release digest
        env:
          RELEASE_DIGEST: ${{ inputs.release_digest }}
        run: ./ci/validate-release-digest.sh "$RELEASE_DIGEST"
      - name: Exchange staging identity
        run: ./ci/exchange-identity.sh --environment staging
      - name: Deploy staging
        run: ./ci/deploy-by-digest.sh --environment staging

  deploy-production:
    needs: deploy-staging
    if: startsWith(github.ref, 'refs/tags/v')
    runs-on: [self-hosted, production-deploy]
    environment: production
    permissions:
      contents: read
      id-token: write
    steps:
      - name: Re-verify release and staging evidence
        env:
          RELEASE_DIGEST: ${{ inputs.release_digest }}
        run: ./ci/verify-production-release.sh "$RELEASE_DIGEST"
      - name: Exchange production identity
        run: ./ci/exchange-identity.sh --environment production
      - name: Deploy production
        run: ./ci/deploy-by-digest.sh --environment production
```

Đây là ví dụ kiến trúc, không phải workflow dùng trực tiếp. `workflow_dispatch` input là dữ liệu không tin cậy; `validate-release-digest.sh` phải xác minh digest thuộc release record đã ký, repository/ref được phép và artifact đã qua gate. `deploy-production` cần environment protection rule và tag/ref restrictions được cấu hình bên ngoài YAML. OIDC trust policy phải ánh xạ staging và production đến role khác nhau, đồng thời ràng buộc repository/workflow/ref/environment. Nếu yêu cầu production chỉ được deploy sau approval, required reviewer phải được cấu hình trong environment settings.

Hai job có thể chạy trong cùng workflow nhưng không dùng cùng cloud role. Job production cần xác minh lại evidence và digest thay vì tin output staging. Runner labels chỉ định tuyến; runner groups và quyền sử dụng phải được quản trị riêng. Nếu deployment không cần `contents: read`, có thể bỏ quyền này; khai báo permission tối thiểu theo nhu cầu thực tế.

## 16. Ví dụ policy quyền theo namespace Kubernetes

Ví dụ Role ở phần trên giới hạn thao tác Deployment trong namespace. Để hoàn thiện, cần tạo RoleBinding gắn đúng service account mà workload identity hoặc runner sử dụng. Không dùng một service account chung cho tất cả namespace.

Một thiết kế nên có:

- Service account riêng cho mỗi môi trường và ứng dụng nhạy cảm.
- Role/RoleBinding ở namespace cụ thể; tránh ClusterRoleBinding nếu không cần cluster-wide access.
- Chỉ cấp verb `get`, `patch`, `update` hoặc `watch` khi deployment controller thực sự cần.
- Không cấp `secrets` list/get rộng, `roles`/`rolebindings` create/update hoặc `nodes` access cho app deployer.
- Hạn chế quyền đọc Pod/log nếu có thể chứa secret hoặc dữ liệu nhạy cảm.
- Dùng admission policy để giới hạn image registry, digest, security context và namespace.
- Audit API server để biết principal nào đã thay đổi resource nào.

Nếu pipeline deploy bằng Helm hoặc GitOps controller, xem xét quyền thực tế của controller. Một deploy token có thể chỉ tạo custom resource nhưng controller lại có quyền rộng. Khi đó, cần giới hạn chart values, repository source, namespace và policy của controller; không chỉ kiểm tra quyền của token gọi API.

## 17. Rà soát quyền gián tiếp và đường nâng quyền

Một role có thể có vẻ hẹp nhưng vẫn tạo đường nâng quyền thông qua quyền quản trị khác hoặc service có đặc quyền.

Các trường hợp cần kiểm tra:

- Quyền tạo/sửa IAM role, policy, service account hoặc role binding.
- Quyền gắn policy có sẵn nhưng quá rộng vào principal khác.
- Quyền truyền role/service account cho workload mới.
- Quyền sửa trust relationship hoặc federated credential.
- Quyền cập nhật deployment có thể thay image/command để chạy dưới service account đặc quyền.
- Quyền sửa admission controller, webhook, cluster role hoặc namespace policy.
- Quyền đọc secret chứa credential có phạm vi rộng hơn deploy identity.
- Quyền ghi vào registry mà production workload tin cậy, cho phép thay image tag được sử dụng.

Đặc biệt, quyền cập nhật Deployment có thể cho phép thay container image, command, volume mount hoặc service account nếu schema không bị policy giới hạn. Nếu deployer có thể đặt `serviceAccountName` thành account mạnh hơn, quyền update Deployment có thể trở thành đường nâng quyền. Dùng admission policy/namespace separation để giới hạn service account, volume, hostPath, privileged container và registry/digest được phép.

## 18. Kiểm toán và phát hiện triển khai ngoài quy trình

Audit cần liên kết danh tính CI với thay đổi tài nguyên thực tế. Log “deployment succeeded” của workflow không đủ nếu không biết principal đã gọi API nào và digest nào được áp dụng.

Thông tin cần lưu:

- Repository, workflow path/revision, event, ref và run/job ID.
- OIDC issuer, audience, subject và claims đã được xác minh.
- Principal/role/service account được assume và session ID.
- Environment, cluster/project/account, namespace và resource ID.
- Artifact digest, signature/provenance reference và release record.
- Approver, approval timestamp, change ticket và policy version.
- API action, kết quả, thời điểm và resource thay đổi.
- Deployment revision, rollout status, health check và rollback event.
- Credential issuance/expiration/revocation nếu provider cung cấp.

Log phải được lưu ở hệ thống tập trung mà runner/job không thể sửa hoặc xóa. Không ghi access token, private key hoặc secret vào audit. Dùng principal/session ID để truy vết và đối chiếu với CI run.

Thiết lập phát hiện cho các hành vi bất thường như role production được assume từ branch không được bảo vệ, service account deploy staging gọi production API, role tạo IAM principal, thay đổi trust policy, truy cập secret ngoài namespace hoặc deploy digest không có release record. Cảnh báo cần kèm resource, principal và run ID để điều tra nhanh.

## 19. Xử lý khi danh tính triển khai bị lộ hoặc lạm dụng

Khi phát hiện credential deploy bị lộ hoặc identity thực hiện hành động ngoài policy:

1. Ngừng workflow/runner liên quan và chặn principal hoặc trust relationship bị ảnh hưởng.
2. Thu hồi session/token hoặc xoay vòng credential theo cơ chế provider.
3. Tạm dừng deployment và khóa release promotion nếu còn nguy cơ.
4. Xác định principal, role, session, resource và thời gian bị ảnh hưởng.
5. Đối chiếu cloud/Kubernetes audit với CI run, commit, workflow revision và artifact digest.
6. Kiểm tra thay đổi IAM, secret, workload, network, registry và deployment configuration.
7. Khôi phục resource từ trạng thái đã xác minh; redeploy artifact đã ký nếu cần.
8. Xác định secret hoặc workload identity nào cần rotate; kiểm tra lateral movement.
9. Sửa trust policy, resource scope, runner access và approval rule.
10. Lưu incident record, bằng chứng, người xử lý và quyết định phục hồi.

Không chỉ xóa secret khỏi repository rồi coi sự cố đã xử lý. Credential có thể đã được dùng để tạo session hoặc thay đổi resource. Cần kiểm tra hành động đã thực hiện và vô hiệu hóa các đường truy cập còn tồn tại. Với OIDC, kiểm tra trust policy và session duration; với credential tĩnh, revoke/rotate và rà soát nơi credential từng được lưu.

## 20. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Dùng một deploy credential cho mọi môi trường | Lỗi staging có thể tác động production | Tách identity và role theo environment |
| Role deploy có quyền quản trị cloud | Compromise job có thể tạo principal hoặc thay policy | Giới hạn action và resource; tách IAM administration |
| Trust policy chỉ kiểm tra organization | Nhiều workflow/branch có thể assume role | Ràng buộc repository, workflow, ref, audience và environment |
| Dùng access key dài hạn trên runner | Credential có thể bị sao chép và dùng lại | OIDC/workload identity và session ngắn hạn |
| Cấp `cluster-admin` cho pipeline | Job có thể sửa mọi resource trong cluster | Role/RoleBinding theo namespace và resource |
| Cho deployer đọc mọi Kubernetes Secret | Lộ credential của workload khác | Secret access riêng hoặc external secret controller |
| Cấp quyền tạo Role/RoleBinding cho deployer | Có thể tự nâng quyền | Tách quản trị RBAC khỏi deploy ứng dụng |
| Staging approval được dùng cho production | Thiếu kiểm soát độc lập cho môi trường nhạy cảm | Approval riêng theo environment và digest |
| Deploy theo tag di động | Nội dung có thể thay đổi sau khi review | Deploy đúng digest đã ký và xác minh |
| Runner deploy dùng chung với PR | Mã không tin cậy có thể tiếp cận production path | Runner pool riêng, ephemeral và group restriction |
| Không liên kết audit cloud với CI run | Khó xác định ai triển khai artifact nào | Ghi claims, principal, run ID, digest và resource ID |

## 21. Checklist giới hạn danh tính triển khai

- [ ] Mỗi môi trường có identity/role riêng hoặc policy tách biệt thực sự.
- [ ] Identity được ràng buộc với repository, workflow, ref, event, audience và environment phù hợp.
- [ ] Production chỉ được cấp credential sau protected ref và environment approval.
- [ ] Credential ưu tiên OIDC/workload identity; session duration ngắn và scope hẹp.
- [ ] Deploy role chỉ có action cần thiết trên resource/service/namespace cụ thể.
- [ ] Không cấp quyền IAM/RBAC administration hoặc tự gán quyền cho principal khác.
- [ ] Build, verify, sign, publish, staging deploy và production deploy dùng identity tách biệt.
- [ ] Runner deploy tách khỏi PR/fork runner; runner group và provisioning được bảo vệ.
- [ ] Secret/config chỉ được đọc trong đúng environment và service cần dùng.
- [ ] Network egress và route chỉ cho phép endpoint triển khai cần thiết.
- [ ] Artifact được xác minh chữ ký/provenance và digest trước khi deploy.
- [ ] Approval gắn với digest, environment, approver và thời điểm.
- [ ] Kubernetes Role/RoleBinding không dùng `cluster-admin` nếu không có yêu cầu quản trị riêng.
- [ ] Admission policy ngăn deployer thay service account, hostPath hoặc privileged workload ngoài policy.
- [ ] Audit liên kết OIDC claims, principal/session, CI run, resource ID và artifact digest.
- [ ] Có quy trình revoke/rotate, chặn principal, rollback và điều tra khi identity bị lạm dụng.

Danh tính triển khai cần được giới hạn đồng thời theo môi trường, tài nguyên và hành động. Tách staging khỏi production, dùng workload identity ngắn hạn, ràng buộc trust policy với workflow/ref/environment và giới hạn quyền ở đúng service/namespace sẽ giảm phạm vi thiệt hại khi một job bị xâm nhập. Khi approval, artifact digest và audit được liên kết với principal thực hiện thay đổi, tổ chức có thể chứng minh ai đã triển khai nội dung nào, đến đâu và theo điều kiện nào.
