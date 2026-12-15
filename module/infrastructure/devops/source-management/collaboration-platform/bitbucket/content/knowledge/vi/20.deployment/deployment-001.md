# Mô hình môi trường test, staging và production trong Bitbucket Deployments

> **Chương:** Triển khai  
> **Module:** `COLLABORATION_BITBUCKET` — cộng tác phát triển trên Bitbucket qua workspace, repository Git, phân quyền, branch, pull request, code review, merge checks, Bitbucket Pipelines, webhook, runner và bảo mật.  
> **Phạm vi:** Bitbucket Cloud Deployments; thiết kế ba môi trường Test → Staging → Production, `bitbucket-pipelines.yml`, deployment variables, permissions, lịch sử, concurrency, rollback và quy trình phát hành an toàn. Tên repository, máy chủ, tài khoản và giá trị trong ví dụ đều giả định. Bài tập không triển khai lên production thật.

Một nhóm đang phát triển dịch vụ thanh toán. Developer cho biết thay đổi đã “được deploy”, QA tìm trên Staging thì chưa thấy, còn release manager không chắc Production đang chạy phiên bản nào. Nhóm có CI xanh nhưng không có bản đồ cho biết **commit nào được kiểm tra ở đâu, ai đã triển khai và khi có lỗi sẽ quay về bản nào**. Vấn đề không chỉ nằm ở lệnh triển khai mà còn ở cách định nghĩa và quản trị các môi trường.

**Bitbucket Deployments** giúp theo dõi các môi trường triển khai ở cấp repository. Khi một `step` hoặc `stage` của Bitbucket Pipelines khai báo `deployment: <tên-môi-trường>`, Bitbucket liên kết hoạt động đó với một environment để hiển thị trạng thái, lịch sử, commit changes và variables tương ứng. Nếu dùng gói và quyền phù hợp, nhóm còn có thể giới hạn người và nhánh được phép triển khai.

**Điểm cần nhớ ngay từ đầu:** ba environment types Test, Staging và Production là cách **phân nhóm logic** trong Bitbucket, **không phải ba máy chủ được tự động tạo ra**. Lệnh thực sự cài đặt ứng dụng vào Kubernetes, VM hay dịch vụ cloud vẫn do script, pipe hoặc deployment tool thực hiện.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích môi trường Deployments trong Bitbucket Cloud khác gì với Git branch, pipeline run, runner và hạ tầng thật.
2. Phân biệt vai trò Test, Staging và Production theo mục tiêu kiểm thử, dữ liệu, quyền, độ ổn định và mức rủi ro.
3. Trình bày luồng CI → Test → Staging → Production với nguyên tắc build một lần, promote cùng artifact.
4. Tạo hoặc kiểm tra environment tại Repository settings → Pipelines → Deployments.
5. Gắn `deployment` vào `step` hoặc `stage` trong `bitbucket-pipelines.yml`.
6. Thiết kế automatic Test deployment và manual Staging/Production deployments đúng thứ tự.
7. Hiểu thứ tự ưu tiên của workspace, repository, deployment và pipeline variables.
8. Phân biệt manual trigger, custom deployment permissions, deployment checks, PR merge checks và cloud IAM.
9. Xem deployment dashboard, history, status, commits, pipeline logs và các linked Jira issues.
10. Giải thích concurrency control khi nhiều pipelines triển khai cùng environment.
11. Xây runbook redeploy/rollback, không nhầm thao tác triển khai lại với phục hồi thực sự.
12. Hoàn thành bài lab YAML chỉ mô phỏng, không cần truy cập hoặc dùng credentials production.

**Điều kiện:** Có quyền xem repository Bitbucket Cloud và pipeline logs. Để chỉnh môi trường hoặc permissions cần quyền quản trị phù hợp; một số tính năng bảo vệ chỉ có trong Premium. Sử dụng repository sandbox, không chạy bài thực hành vào hệ thống thật.

## 2. Deployments là gì và không phải là gì?

Bốn đối tượng cần tách bạch:

| Đối tượng | Trả lời câu hỏi | Ví dụ |
| --- | --- | --- |
| Git commit | Phiên bản source nào? | Commit `abc123` |
| Artifact/image | Package nào thực sự được tạo? | `payment-api@sha256:XYZ` |
| Deployment environment | Triển khai vào đích logic nào? | `staging` |
| Infrastructure | Hệ thống nào thực sự chạy code? | K8s cluster staging |

Một pipeline step có thể trông như sau:

```yaml
- step:
    name: Simulate production deployment
    deployment: production
    script:
      - echo "This is a training step only"
```

Bước này được đánh dấu trong ngữ cảnh production environment nhưng **không triển khai bất kỳ ứng dụng nào**. Chính script chỉ ghi một dòng log. Vì vậy, trong bài học cần phân biệt rõ **deployment record** với **runtime state**.

### 2.1. Bitbucket Deployments hỗ trợ gì?

- Nhóm environments theo loại Test, Staging, Production.
- Đặt tên, sắp xếp và gắn biến riêng theo environment.
- Theo dõi những pipeline steps/stages được khai báo là deployment.
- Xem môi trường, status, thời điểm, người trigger manual, commit history và file diff.
- Áp deployment permissions hoặc checks khi tính năng/gói cho phép.
- Hạn chế các deployment đồng thời tới cùng một environment được theo dõi.
- Hỗ trợ một số thao tác Redeploy theo điều kiện được tài liệu mô tả.

### 2.2. Deployments không tự làm gì?

- Không tự tạo server, database, Kubernetes namespace hoặc cloud account.
- Không tự deploy app khi script chỉ `echo`.
- Không tự bắt ứng dụng phải có unit tests hoặc security scans.
- Không tự ép mọi production release có approval chỉ vì environment type là Production.
- Không bảo vệ external production resources khỏi người có credential đi vòng ngoài pipeline.
- Không đảm bảo mọi database migration có thể rollback.
- Không tự xác minh runtime vẫn chạy đúng artifact dashboard ghi nhận nếu có thay đổi ngoài Bitbucket.

Nói cách khác, Deployments là **lớp theo dõi và quản trị** trong pipeline release, không phải toàn bộ hệ thống vận hành production.

## 3. Test: kiểm chứng tích hợp sớm

**Test environment** thường là nơi nhận bản build để kiểm tra hành vi chạy thực tế trong điều kiện kiểm thử. Nó có thể phục vụ development team, QA và integration tests.

Các nhiệm vụ thường gặp:

- Deploy phiên bản mới sau khi CI trên nhánh tích hợp đạt.
- Kiểm tra app startup, container readiness và health endpoint.
- Chạy smoke tests với dữ liệu thử.
- Kiểm tra kết nối database, message queue, service discovery hoặc API nội bộ giả lập.
- Phát hiện lỗi cấu hình/hạ tầng mà unit tests trong container CI không phát hiện.
- Cho phép developer/QA phản hồi nhanh.

Môi trường Test nên dễ tái tạo, dữ liệu synthetic, không chứa production secrets và có mức tự động hóa cao. Nếu một lần deploy làm Test tạm không dùng được, nhóm cần có cách reset hoặc deploy lại nhanh.

### 3.1. Test không đồng nghĩa “chạy unit test”

Step `npm test` trong CI chỉ chạy test trên runner, không nhất thiết đã **triển khai** app vào một Test environment. Nếu đánh dấu mọi test step bằng `deployment: test`, dashboard có thể ghi nhận các lần “deployment” dù chưa có workload nào được cập nhật.

Ví dụ phân biệt:

```text
Step A: npm ci && npm test             → CI verification
Step B: build and publish image       → Package
Step C: deploy image to test cluster   → Deployment: test
Step D: smoke against test endpoint    → Post-deploy verification
```

Chỉ gắn `deployment` cho phần thực sự đại diện cho hoạt động deployment, hoặc cho một deployment stage bao gồm các bước apply và verify đúng nghĩa.

## 4. Staging: diễn tập phát hành

**Staging** là môi trường kiểm chứng release candidate trước khi phục vụ khách hàng thật. Mức tương đồng với production cần đủ để phát hiện lỗi triển khai quan trọng.

Những công việc thường cần:

- Promote cùng artifact đã được test.
- Thực hành deployment script và database migration.
- Kiểm thử end-to-end, regression hoặc UAT.
- Xác nhận TLS, ingress, routing, service dependencies và cấu hình feature flags.
- Kiểm tra logging, metrics, alerts và rollback procedure.
- Xác nhận những acceptance criteria trước Production.

Staging nên dùng dữ liệu synthetic hoặc đã ẩn danh. Không cần sao chép toàn bộ customer database vào Staging chỉ để “giống production”.

### 4.1. Staging là release rehearsal, không phải Production thứ hai

Nếu nhóm chọn cùng CPU/RAM cho mọi môi trường, chi phí tăng mà chưa chắc cải thiện chất lượng. Tốt hơn là bảo đảm những yếu tố **ảnh hưởng rủi ro phát hành** tương đồng: phiên bản runtime, dependency, hạ tầng đường đi, schema, policies và deployment tool.

Ví dụ staging có thể dùng ít replicas hơn production nhưng vẫn dùng cùng cơ chế rolling update, ingress rules và migration framework.

## 5. Production: vận hành trước người dùng thật

**Production** phục vụ dữ liệu hoặc giao dịch thật, nên tác động nếu deployment lỗi thường cao nhất.

Thông thường nhóm cần:

- Release candidate đã qua các mức kiểm tra phù hợp.
- Người được ủy quyền triển khai, tách khỏi người chỉ được push source.
- Production credentials riêng biệt với Test/Staging.
- Health checks, observability, SLO và incident response.
- Kiểm soát change window hoặc các gate theo chính sách.
- Quy trình rollback/canary/blue-green nếu hạ tầng hỗ trợ.
- Cơ chế theo dõi chính xác artifact digest đang phục vụ.

Một production deployment có thể được tự động hóa sâu, nhưng automation phải có **điều kiện và quyền được thực thi**, không chỉ dựa vào tên step hay branch.

### 5.1. Bảng so sánh ba loại môi trường

| Đặc điểm | Test | Staging | Production |
| --- | --- | --- | --- |
| Mục đích | Phản hồi kỹ thuật nhanh | Xác minh release | Phục vụ khách hàng |
| Tần suất triển khai | Cao | Theo release candidate | Theo release policy |
| Dữ liệu | Test fixtures | Synthetic hoặc ẩn danh | Dữ liệu thật |
| Kiểm thử | Smoke, integration | UAT, migration rehearsal | Health và business monitoring |
| Người sử dụng | Dev/QA | QA/Release | End users |
| Tính ổn định | Dễ reset | Cần ổn định để xác minh | Yêu cầu nghiêm ngặt |
| Trigger | Thường tự động | Thường có manual gate | Phân quyền và approval chặt |
| Secret | Test only | Staging only | Production only |
| Khôi phục | Recreate/redeploy | Redeploy known-good | Formal rollback/incident |
| Mức độ rủi ro | Thấp hơn | Trung bình | Cao |

Đây là **thiết kế thực hành khuyến nghị**, không phải việc chọn type trong Bitbucket tự thực hiện các yêu cầu trên.

## 6. Không nhầm Git branch với deployment environment

Một repository có thể có Git branches:

```text
main
develop
feature/payment-timeout
release/2.1
```

Còn Deployments có:

```text
test
staging
production
```

Hai tập tên **không cần tương ứng một-một**.

| Khái niệm | Vai trò |
| --- | --- |
| `branches: main` | Chọn khi nào pipeline chạy theo Git ref |
| `deployment: staging` | Gắn step vào Staging environment |
| `BITBUCKET_COMMIT` | Commit source của pipeline |
| `IMAGE_DIGEST` | Artifact identity sẽ được promote |
| Runner | Máy/container thực hiện script |
| `DEPLOY_TARGET` | Cluster/service thực tế được script gọi |

Một lần merge PR vào `main` có thể tạo artifact duy nhất rồi lần lượt triển khai Test, Staging và Production. Không cần tạo ba Git branches chỉ để có ba environments.

### 6.1. Rủi ro khi rebuild ở từng nhánh

Nếu nhóm merge từ branch `develop` sang `staging` rồi `production` và build lại ở mỗi nhánh, các builds có thể khác nhau vì runtime image, dependency registry hoặc thời điểm build. Muốn chứng minh bản đã thử ở Staging chính là bản được đưa lên Production, cần gắn vào **immutable artifact version/digest** thay vì chỉ tên branch.

## 7. Cấu trúc môi trường mặc định của Bitbucket

Theo tài liệu Atlassian, khi bật Pipelines repository được tạo ba môi trường cơ bản:

```text
Test
Staging
Production
```

Mỗi environment có:

- **Name**: tên được sử dụng trong YAML.
- **Type**: Test, Staging hoặc Production.
- Vị trí/nhóm hiển thị trên dashboard.
- Deployment-specific variables.
- Deployment permissions nếu gói và quyền cho phép.
- History của những deployment được theo dõi.

**Environment type chủ yếu giúp sắp xếp logic trên dashboard**. Nó không tự gắn infrastructure, chạy tool hoặc thêm policy bảo mật.

### 7.1. Thêm nhiều environments trong cùng type

Ví dụ:

```text
Test type
├── test
└── qa-integration

Staging type
├── staging
└── preprod

Production type
├── production
├── production-east
└── production-west
```

Một multi-region application có thể cần history riêng cho từng region. Mỗi environment đồng thời cũng có secret/permission/concurrency riêng, nên chỉ thêm khi có lý do vận hành.

### 7.2. Phạm vi là repository

Deployment environments được cấu hình cho repository tương ứng, không phải một biến toàn cục tự động tạo cùng môi trường cho mọi project. Trong workspace có nhiều repos, cần nhất quán tên và policies nếu muốn cùng triển khai một hệ thống.

### 7.3. Quy trình cấu hình trong UI

1. Mở Bitbucket Cloud repository sandbox.
2. Chọn More actions (…) → Settings.
3. Trong nhóm Pipelines chọn Deployments.
4. Xem Test, Staging, Production được cấu hình.
5. Chọn environment để xem/chỉnh tên, variables hoặc quyền.
6. Muốn thêm environment, chọn Add environment trong nhóm type phù hợp.
7. Đặt tên có nghĩa, ví dụ `qa-integration` (Test) hoặc `production-east` (Production).
8. Ghi lại tên environment chính xác để tham chiếu trong YAML.
9. Chỉ định owner và mục đích; document mapping tới target thật.
10. Kiểm thử bằng pipeline không tác động production.

Nếu admin đã đổi tên mặc định, **không giả định** `deployment: staging` còn khớp. Xem tên thật trong repository settings và tài liệu YAML hiện hành.

## 8. Thứ tự Test → Staging → Production

Atlassian hướng dẫn nhóm các deployment steps/stages theo thứ tự type **Test trước Staging trước Production**. Một workflow có thể có nhiều environments mỗi type nhưng phải giữ thứ tự phù hợp.

```text
Build and verify (no deployment)
      │
      ▼
Deploy test              [Test type]
      │
      ▼
Deploy qa-integration    [Test type]
      │
      ▼
Deploy staging           [Staging type]
      │
      ▼
Deploy preprod           [Staging type]
      │
      ▼
Deploy production        [Production type]
```

Nếu định nghĩa Production trước Test trong cùng pipeline, validator có thể báo sai thứ tự deployment environments.

### 8.1. Thứ tự không tự là quality gate

Dù sắp đúng Test → Staging → Production, Bitbucket không tự chạy smoke/UAT/security scan; team vẫn phải thêm **lệnh kiểm tra thực** và các bước phê duyệt.

### 8.2. Mô hình promotion mẫu

| Giai đoạn | Đầu vào | Điều kiện để đi tiếp |
| --- | --- | --- |
| CI | Commit SHA | Unit tests, lint, scanners đạt theo policy |
| Test | Artifact/digest đã build | Deployment và smoke tests đạt |
| Staging | Chính artifact đó | UAT/migration rehearsal đạt |
| Production | Digest được phê duyệt | Người/role hợp lệ, gate hoàn tất |
| Post-deploy | Runtime production | Health/metrics đạt, nếu lỗi kích hoạt rollback |

Điều kiện trong bảng là **chính sách khuyến nghị** chứ không phải quy tắc được type tự động áp đặt.

## 9. YAML an toàn đầu tiên: mô phỏng ba môi trường

Tạo tệp `bitbucket-pipelines.yml` tại root repository sandbox:

```yaml
image: alpine:3.20

pipelines:
  branches:
    main:
      - step:
          name: Verify code
          script:
            - echo "CI checks happen here"
            - echo "Commit $BITBUCKET_COMMIT"

      - step:
          name: Simulate Test deployment
          deployment: test
          script:
            - echo "No real deployment: Test"

      - step:
          name: Simulate Staging deployment
          deployment: staging
          trigger: manual
          script:
            - echo "No real deployment: Staging"

      - step:
          name: Simulate Production deployment
          deployment: production
          trigger: manual
          script:
            - echo "No real deployment: Production"
```

**Giải thích:**

- `branches.main` chạy khi có push phù hợp trên `main`.
- Step Verify chỉ thực hiện CI, không được đánh dấu triển khai.
- Step Test chạy tự động khi bước trước thành công.
- Staging và Production yêu cầu manual trigger.
- `deployment` liên kết từng step với environment tương ứng.
- Mọi script đều **chỉ echo**, không truy cập target hoặc secret.

**Giả định:** repo sandbox thực sự có environment tên `test`, `staging`, `production`. Nếu tên đã được thay đổi, sửa YAML theo tên trong Deployments settings.

### 9.1. Không thể tùy tiện đặt manual đầu pipeline

Theo Step options, một `step` hoặc `stage` manual **không được là bước đầu tiên của pipeline tự động**. Nếu muốn toàn bộ pipeline chỉ bắt đầu khi người dùng chủ động yêu cầu, dùng `pipelines.custom`.

Manual steps phải chạy theo thứ tự; không thể mặc nhiên bỏ qua Staging manual để kích hoạt ngay bước Production nằm sau nó.

### 9.2. Không đồng nghĩa đã deploy thật

Nếu chạy ví dụ trên, dashboard có thể có record deployment dù script không đụng hạ tầng. Đây là lý do chỉ dùng ví dụ này trong **sandbox học tập** và trong production chỉ đánh dấu `deployment` cho bước có ý nghĩa triển khai thật.

## 10. Khai báo deployment ở step hoặc stage

### 10.1. Deployment step

```yaml
- step:
    name: Deploy to staging
    deployment: staging
    script:
      - echo "Staging placeholder, not a real deployment"
```

Bước này có environment context và variables tương ứng.

### 10.2. Deployment stage

Khi quá trình deploy có nhiều bước liên tiếp:

```yaml
image: alpine:3.20

pipelines:
  custom:
    staging-rehearsal:
      - step:
          name: Prepare
          script:
            - echo "Prepare a release candidate"

      - stage:
          name: Stage and verify
          deployment: staging
          steps:
            - step:
                name: Apply
                script:
                  - echo "Apply staging placeholder"
            - step:
                name: Verify
                script:
                  - echo "Smoke check placeholder"
```

Khai báo `deployment` trên `stage` giúp nhóm các steps trong cùng giai đoạn. Nếu code thật cần truyền file giữa các steps, vẫn phải dùng artifacts hoặc registry; **stage không tự chia sẻ filesystem**.

### 10.3. Manual deployment stage

```yaml
- stage:
    name: Promote to staging
    deployment: staging
    trigger: manual
    steps:
      - step:
          name: Check preconditions
          script:
            - echo "Verify approved artifact"
      - step:
          name: Apply release
          script:
            - echo "Simulation only"
```

Phải đặt sau một bước tự động hợp lệ khi dùng trong pipeline tự động. `trigger: manual` chỉ kiểm soát khởi chạy; nó **không tự chứng minh** đã có QA approval.

## 11. Build once, promote the same artifact

Một nguyên tắc phát hành đáng tin:

```text
Source commit abc123
          │
          ▼
CI builds payment-api@sha256:XYZ
          │
          ▼
TEST:       deploy sha256:XYZ
          │
          ▼
STAGING:    deploy sha256:XYZ
          │
          ▼
PRODUCTION: deploy sha256:XYZ
```

**Build một lần** giúp giảm khả năng khác biệt do thời điểm download dependency hoặc image/runtime khác nhau.

### 11.1. Source commit khác artifact

Commit SHA định danh mã Git; image digest định danh nội dung image. Cùng source commit **có thể tạo nhiều output khác nhau** nếu toolchain, base image hoặc dependencies thay đổi. Vì vậy promotion nên gắn với artifact digest/version đã được kiểm chứng.

### 11.2. Không bake production secrets vào image

Container image nên dùng chung cho các environments nếu kiến trúc cho phép. Secrets, API URL và target cluster được đưa vào lúc deploy/runtime qua credential/variable phù hợp. Nếu secret nằm trong image, nó có thể bị lộ khi image được chạy trên Test hoặc tải về bởi người có quyền registry.

### 11.3. Artifacts và registry

Pipelines artifacts có hạn dùng khoảng **14 ngày**. Để rollback sau nhiều tuần/tháng, publish image/package tới registry có retention và version/digest rõ ràng. Không dựa vào một artifact tạm hết hạn làm bản release duy nhất.

## 12. Deployment variables: cùng script, target khác nhau

Ví dụ deploy script giả định:

```bash
./scripts/deploy.sh "$DEPLOY_TARGET" "$IMAGE_DIGEST"
```

Để dùng script đó cho nhiều environments, cần các biến:

| Biến | Test | Staging | Production |
| --- | --- | --- | --- |
| `DEPLOY_TARGET` | `test-cluster` | `staging-cluster` | `prod-cluster` |
| `API_URL` | `https://test.example.test` | `https://staging.example.test` | `https://api.example.test` |
| Deployment token | Token Test | Token Staging | Token Production |
| `IMAGE_DIGEST` | `sha256:XYZ` | `sha256:XYZ` | `sha256:XYZ` |

URLs và digest chỉ là ví dụ. Lệnh deploy thực tế phải tồn tại trong repo/toolchain, có quyền phù hợp và được review.

### 12.1. Thứ tự ưu tiên variables

Theo Atlassian:

```text
Pipeline > Deployment > Repository > Workspace
```

| Loại variable | Phạm vi chính |
| --- | --- |
| Workspace | Dùng chung nhiều repositories |
| Repository | Cấu hình riêng của repository |
| Deployment | Chỉ có trong môi trường deployment tương ứng |
| Pipeline/custom | Giá trị cấp lúc chạy, có thể override cấp khác |
| Default variables | Thông tin do Bitbucket cấp về run/commit |

**Lưu ý rủi ro shadowing:** pipeline variable có thể có cùng tên `DEPLOY_TARGET` và độ ưu tiên cao hơn deployment variable. Đừng thiết kế môi trường production chỉ dựa trên tên biến có thể bị người không đủ quyền override.

### 12.2. Tạo variable theo môi trường

1. Mở Repository settings → Pipelines → Deployments.
2. Chọn environment, ví dụ `staging`.
3. Tạo biến không nhạy cảm `DEPLOY_TARGET=staging-sandbox`.
4. Với credential, chọn Secured và lưu theo chính sách secret.
5. Tạo giá trị riêng cho Production bằng credential có quyền tối thiểu.
6. Trong YAML, đặt `deployment: staging` ở step cần dùng các biến đó.
7. Kiểm tra biến không nhạy cảm qua log sandbox.
8. Không in token hoặc tất cả environment variables vào build log.

### 12.3. Secured chưa phải an toàn tuyệt đối

Secured variables giúp che giá trị trong giao diện/log theo cơ chế Bitbucket, nhưng script đang chạy vẫn có thể sử dụng secrets. Mã pull request chưa được tin cậy không nên nhận production credentials.

### 12.4. OIDC cho thông tin xác thực ngắn hạn

Bitbucket Pipelines hỗ trợ OpenID Connect nếu resource server được cấu hình trust phù hợp.

```yaml
pipelines:
  custom:
    staging-oidc-check:
      - step:
          name: Inspect OIDC configuration
          deployment: staging
          oidc: true
          script:
            - echo "OIDC is enabled for this step"
            - echo "No token is printed"
```

`oidc: true` không tự cho phép truy cập cloud account. Phải cấu hình identity/trust policy chặt theo workspace, repository, environment và role. Không log `$BITBUCKET_STEP_OIDC_TOKEN`.

## 13. Deployment permissions: ai được triển khai?

**Quyền repository** và **quyền deployment** khác nhau. Một developer có thể được phép push branch hoặc chạy unit tests nhưng không được quyền triển khai production.

Bitbucket Cloud **Premium** hỗ trợ custom deployment permissions theo user/group và các giới hạn môi trường. Repository Admin là người quản lý các cấu hình này theo quyền hiện hành.

### 13.1. Các điểm cần nhớ

- Cần Pipelines bật và có deployment environment.
- Cần quyền admin repository để cấu hình deployment permissions.
- Người thực hiện deployment cần có **Write access** vào repository để chạy pipeline.
- Thêm user chỉ có Read access vào allowlist không tự cấp khả năng trigger deployment.
- Khi custom permissions áp dụng, chỉ users/groups đủ điều kiện mới được thực hiện.
- Scheduled/automated deployments có thể bị pause hoặc chặn, cần người được ủy quyền xử lý.
- Theo tài liệu Atlassian, tối đa 100 users/groups cộng lại cho một environment trong custom permission list.

### 13.2. Ma trận quyền gợi ý

| Vai trò | Test | Staging | Production |
| --- | --- | --- | --- |
| Developer | Trigger theo policy | Đề xuất hoặc xem | Không |
| QA | Trigger và kiểm thử | Trigger nếu được phép | Thường chỉ xem |
| Release manager | Xem | Promote sau QA | Trigger bản được duyệt |
| SRE/Operations | Hỗ trợ | Hỗ trợ | Trigger/rollback theo policy |
| Repository Admin | Quản trị configs | Quản trị quyền | Quản trị quyền, vẫn tuân thủ change policy |

Đây không phải ma trận quyền mặc định Bitbucket. Tổ chức phải tự định nghĩa nhóm, owner và người phê duyệt.

### 13.3. Cấu hình permissions qua UI

1. Chọn repository và Settings.
2. Mở Pipelines → Deployments.
3. Chọn environment cần hạn chế, ví dụ Production.
4. Chọn chế độ admin-only hoặc custom users/groups theo tính năng có sẵn.
5. Thêm các nhóm release managers/operations hợp lệ.
6. Nếu cần, giới hạn branches được phép deploy.
7. Kiểm tra với một tài khoản Write được phép và một tài khoản Write không thuộc nhóm.
8. Kiểm tra automated runs có bị pause theo policy không.
9. Ghi lại những thay đổi quyền và người phê duyệt.

**Manual trigger không thay thế quyền cloud IAM**. Nếu một token production bị lộ, kẻ có token có thể đi vòng quanh giao diện Bitbucket; phải bảo vệ cả đích triển khai.

## 14. Manual trigger, merge checks và deployment checks khác nhau

| Cơ chế | Bảo vệ hành động nào? | Ví dụ |
| --- | --- | --- |
| Branch permissions | Ai push/merge vào nhánh? | Chặn direct push `main` |
| PR merge checks | PR đã đủ điều kiện merge? | Build xanh và approvals |
| CI test/scanner | Code/artifact có đạt bộ kiểm tra? | Unit test, security scan |
| Manual deployment step | Cần người bấm tiếp tục? | Staging promotion |
| Deployment permissions | Ai/nhánh nào được deploy environment? | Production chỉ nhóm release |
| Deployment checks | Quy tắc trước khi deployment tiến hành | Forge app kiểm tra điều kiện |
| Cloud IAM | Credential có được sửa workload đích? | Role deploy production |

**Merge PR không đồng nghĩa deploy Production.** Một PR hợp lệ có thể chờ nhiều ngày ở Staging; một pipeline deploy vẫn có thể bị chặn do permissions mặc dù CI đã xanh.

### 14.1. Manual không tự là approval chất lượng

Người bấm **Run** có thể có quyền Write repository nhưng chưa đọc kết quả UAT. Muốn chất lượng được bảo đảm, cần kết hợp:

- test report/acceptance criteria;
- evidence của staging;
- quyền người duyệt;
- artifact digest và change record;
- deployment checks nếu dùng;
- verification sau khi deploy.

### 14.2. Mức gói và cơ chế enforcement

Một số khả năng chặn merge/deployment có điều kiện gói hoặc quyền. Không giả định mọi tài khoản đều có Premium. Hãy kiểm tra trực tiếp các nút/settings có sẵn, quyền của người thao tác và tài liệu Atlassian tương ứng.

## 15. Deployment dashboard và history

Sau khi một step/stage có `deployment` chạy, Bitbucket có thể ghi nhận hoạt động vào environment tương ứng.

### 15.1. Xem lịch sử

1. Mở repository.
2. Tìm trang Deployments dashboard.
3. Chọn Test, Staging hoặc Production environment.
4. Mở deployment history.
5. Chọn một bản ghi để xem deployment summary.
6. Chọn pipeline number để truy cập logs của run.
7. Đối chiếu artifact digest/source SHA với runtime thực tế.

### 15.2. Thông tin theo tài liệu

Deployment summary có thể cung cấp:

- Environment.
- Deployment trước đó.
- Trạng thái và thời gian.
- Người trigger nếu deployment manual.
- Danh sách commits giữa các lần deployment.
- File diff so với deployment trước.
- Jira issues liên quan khi có tích hợp và issue key trong commit.

Ở lần triển khai đầu tiên hoặc rerun cùng một build, diff có thể không có hoặc không thay đổi. Điều đó không tự là lỗi.

### 15.3. Dashboard không phải runtime inventory

Giả sử dashboard ghi:

```text
Test        digest B   PASSED
Staging     digest B   PASSED
Production  digest A   PASSED
```

Điều này cho biết pipeline đã ghi nhận B ở Test/Staging và A là bản production mới nhất theo Deployments. Nhưng nếu một người có quyền cloud trực tiếp chỉnh workload ngoài pipeline, trạng thái thật có thể khác. Cần **quan sát runtime và đối soát drift**.

## 16. Deployment concurrency: tránh thay đổi chồng lấn

Hai pipelines cùng deploy vào `staging` có thể ghi đè kết quả, chạy migration chồng nhau hoặc tạo race condition.

Atlassian mô tả **mỗi environment chỉ có một deployment đang chạy** trong cơ chế concurrency của Deployments. Khi một run đang deploy, các runs khác nhắm cùng environment sẽ bị pause/halt thay vì chạy song song.

```text
10:00 Pipeline #271 deploys staging: image A
10:02 Pipeline #272 wants staging: image B → PAUSED
10:07 #271 finishes
10:08 Operator reviews whether #272 is still desired
```

Sau khi run hiện tại kết thúc, người dùng có thể tiếp tục deployment bị pause hoặc rerun pipeline từ đầu theo UI.

### 16.1. Đừng resume bản lỗi thời

Nếu trong lúc chờ, nhóm đã quyết định promote image C thay B, việc resume B có thể làm staging quay lại bản cũ. Trước khi tiếp tục, kiểm tra:

- Version/digest trong run chờ.
- Mục tiêu release hiện hành.
- Approval và bằng chứng test.
- Phiên bản thực tại đích.
- Các thay đổi cấu hình/schema giữa lúc chờ.

### 16.2. Ranh giới concurrency

Concurrency của Bitbucket điều phối các deployment steps/stages được nó theo dõi. Nó **không tự khóa** người SSH trực tiếp vào server hoặc CD tool khác không tích hợp cùng cơ chế. Nếu tổ chức có nhiều đường deploy, cần locking/coordination tại hệ thống đích.

## 17. Redeploy khác rollback

### 17.1. Redeploy

Redeploy là thực thi lại một bước triển khai được hỗ trợ từ Pipelines/Deployments UI. Nó có thể hữu ích nếu muốn đưa lại bản đã thành công trước đó.

Theo Atlassian, để nút Redeploy khả dụng, thường cần:

- Deployment step ban đầu đã **thành công**.
- Người thao tác đáp ứng deployment permissions nếu đã cấu hình.
- Artifacts cần thiết **chưa hết hạn**.

Vì artifacts thường hết hạn sau **14 ngày**, không thể dựa vào UI Redeploy làm kế hoạch rollback duy nhất cho nhiều tháng.

### 17.2. Rollback

Rollback nghĩa là khôi phục **trạng thái phục vụ đúng**, thường phải xác minh binary, database, traffic, config và health.

Ví dụ:

```text
Before release: image A, schema v5
After release:  image B, schema v6, error rate high
Desired rollback: image A + compatible data/schema state
```

Nếu migration v6 xóa dữ liệu hoặc cột mà image A cần, chỉ chạy lại image A có thể thất bại. Cần chiến lược migration backward-compatible, backup/restore và thử rollback trên Staging.

### 17.3. Runbook rollback khuyến nghị

1. Xác định sự cố và phạm vi ảnh hưởng.
2. Chỉ định người có thẩm quyền phát hành/incident.
3. Xác minh image digest, cấu hình và schema đang chạy.
4. Chọn last-known-good digest/version.
5. Đánh giá tính tương thích migration và dữ liệu.
6. Redeploy bản đã duyệt hoặc thực hiện rollback qua tool/registry theo runbook.
7. Kiểm tra health, error rate, latency và business KPIs.
8. Ghi trạng thái khôi phục, timeline và artifact evidence.
9. Tiến hành postmortem, cập nhật tests và release policy.

**Không dùng “Redeploy succeeded” làm bằng chứng đủ rằng khách hàng đã được phục vụ bình thường.**

## 18. Feature flags, canary và blue/green

Ba môi trường không bắt buộc mỗi lần deploy phải bật mọi tính năng ngay cho khách hàng.

| Chiến lược | Mục đích | Lưu ý |
| --- | --- | --- |
| Feature flag | Deploy code nhưng bật tính năng theo chính sách | Flag state/owner phải được quản trị |
| Canary | Thử với một phần traffic production | Cần metrics và tự động/ thủ công dừng rollout |
| Blue/green | Đổi traffic giữa hai tập workloads | Cần hạ tầng routing và rollback |
| Rolling update | Cập nhật dần replicas | Cần readiness/liveness, version compatibility |
| Manual promotion | Người có quyền lựa chọn lúc deploy | Không tự là kiểm tra chất lượng |

Đây là chiến lược **deployment tool/infrastructure**, không phải các chức năng tự xuất hiện chỉ vì environment type là Production.

## 19. Tình huống xuyên suốt: Payment API

Nhóm `commerce-team/payment-api` dùng một registry nội bộ, ba clusters và pipeline trên `main`.

```text
PR #42 → merge into main at abc123
         │
         ▼
CI tests + security scan
         │
         ▼
Build payment-api@sha256:XYZ
         │
         ▼
Test       (auto)   → smoke PASS
         │
         ▼
Staging    (manual) → UAT + migration rehearsal PASS
         │
         ▼
Production (manual + permissions)
         │
         ▼
Health/metrics checks → accept or rollback
```

### 19.1. Ma trận release

| Điều kiện | Test | Staging | Production |
| --- | --- | --- | --- |
| CI đã đạt | Bắt buộc | Bắt buộc | Bắt buộc |
| Dùng cùng digest | XYZ | XYZ | XYZ |
| Data | Synthetic | Synthetic/ẩn danh | Real |
| Target | Test cluster | Staging cluster | Prod cluster |
| Manual gate | Không nhất thiết | Thường có | Theo policy |
| Quyền | CI/Dev | QA/Release | Release/SRE |
| Bằng chứng | Smoke | UAT/migration rehearsal | Post-deploy metrics |
| Phục hồi | Recreate | Redeploy | Incident/rollback |

### 19.2. Trường hợp CI xanh nhưng không nên promote

- PR đã merge nhưng security scanner phát hiện HIGH finding chưa xử lý.
- Test deploy báo success nhưng smoke tests fail.
- Staging dùng artifact khác digest đang dự kiến cho production.
- Migration Staging chưa được diễn tập.
- Approval/release permission chưa được xác nhận.
- Một pipeline cũ đang paused và chứa phiên bản không còn mong muốn.

Không để màu xanh của một job phụ thay thế trạng thái toàn bộ release.

### 19.3. Ghi nhận release

Trước production deploy cần ít nhất:

```text
Source commit: abc123
Artifact digest: sha256:XYZ
Pipelines run: #271
Test deployment: PASSED
Staging deployment: PASSED
Approver: authorized release owner
Production target: prod-cluster
Rollback digest: sha256:PREVIOUS
```

Mẫu này chỉ là bản mô tả record; không đưa secret hoặc private endpoint nhạy cảm vào log.

## 20. YAML lab nâng cao: truyền identity giữa các bước

Để thực hành artifact mà không cài ứng dụng, dùng một file chứa commit SHA:

```yaml
image: alpine:3.20

pipelines:
  branches:
    main:
      - step:
          name: Prepare release identity
          script:
            - mkdir -p release
            - echo "$BITBUCKET_COMMIT" > release/commit.txt
          artifacts:
            - release/commit.txt

      - step:
          name: Test deployment simulation
          deployment: test
          script:
            - test -f release/commit.txt
            - echo "Simulate Test deploy"

      - step:
          name: Staging simulation
          deployment: staging
          trigger: manual
          script:
            - test -f release/commit.txt
            - echo "Simulate Staging deploy"

      - step:
          name: Production simulation
          deployment: production
          trigger: manual
          script:
            - test -f release/commit.txt
            - echo "Simulate Production deploy"
```

File `release/commit.txt` là **shared artifact** từ bước đầu. Nó không phải dependency cache và không thay thế image digest. Bước sau phải tải artifact khi cần; mặc định Pipelines có thể tải shared artifacts còn hợp lệ từ các steps trước.

**Chú ý:** tên environment phải đúng cấu hình repository, và các bước manual phụ thuộc artifacts có thể không sử dụng được nếu artifacts đã hết hạn. Đừng thay file release identity bằng một mutable tag như `latest` mà không xác minh digest thật.

## 21. Bài thực hành sandbox

### Bài A — Kiểm kê môi trường

1. Mở repository sandbox → Settings → Pipelines → Deployments.
2. Ghi ba default environments và types.
3. Tìm nơi chỉnh name, variables và permissions.
4. Tạo thêm `qa-integration` thuộc Test nếu có quyền và mục đích.
5. Ghi môi trường nào là shared, ai là owner và hạ tầng được ánh xạ ra sao.
6. Giải thích vì sao Bitbucket không tự tạo máy chủ khi bạn chọn Add environment.

### Bài B — Chạy pipeline mô phỏng

1. Tạo YAML từ phần 9 trên nhánh sandbox phù hợp.
2. Kiểm tra indent và tên environments.
3. Commit qua quy trình branch/PR được phép.
4. Chạy pipeline và quan sát bước Test.
5. Với quyền hợp lệ, thực hiện manual Staging trên sandbox.
6. Thử manual Production chỉ khi chắc chắn script chỉ `echo`.
7. Xem deployment history, commit SHA và pipeline logs.
8. Nêu bằng chứng chứng minh **chưa có deployment thực** mặc dù dashboard có records.

### Bài C — Deployment variables

Thiết lập `DEPLOY_TARGET`:

```text
test        → test-cluster
staging     → staging-cluster
production  → production-cluster
```

Không dùng credential thật. Kiểm tra mỗi step có đúng `deployment` và nhận giá trị tương ứng. Thử thêm repository variable cùng tên và giải thích vì sao deployment variable override nó; nếu đặt pipeline variable trùng tên, xem lại precedence.

### Bài D — Quyền

Giả sử một user có repository Read access và được thêm vào allowlist Production. Họ có trigger deployment không? Giải thích vì sao **Write access repository** vẫn là điều kiện theo tài liệu và custom deployment permissions chỉ là lớp giới hạn bổ sung trên Premium.

### Bài E — Concurrency

Pipeline A đang deploy Staging. Pipeline B muốn deploy một bản mới cùng Staging nên bị pause. Trong khi chờ, team chấp nhận bản C thay B. Hãy nêu cách xử lý an toàn: xác minh digest C, không resume B máy móc, hủy/đánh giá bản chờ theo quyền và giữ audit.

### Bài F — Rollback

Production đã lên image B nhưng customer error rate tăng. Image A chạy ổn trước đó một tháng. Hãy xác định:
- Artifacts Pipelines sau một tháng có thể đã hết hạn chưa?
- Đã có image A trong registry với digest không?
- Migration B có tương thích image A không?
- Ai được quyền rollback?
- Cần health verification nào sau khi khôi phục?

## 22. Các lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Có `deployment: staging` nhưng app không đổi | Script chỉ echo hoặc không gọi tool thật | Kiểm tra script và target |
| Dashboard không thấy deployment | Step không gắn deployment hoặc chưa chạy | Kiểm tra YAML và run |
| Validator báo thứ tự environment | Type order sai | Sắp Test → Staging → Production |
| Environment `prod` không được tìm thấy | Name không trùng setting | Dùng tên thật |
| Biến Deployment bị rỗng | Sai scope hoặc step không ở đúng environment | Kiểm tra settings |
| Biến bị ghi đè bất ngờ | Pipeline variable trùng tên | Rà precedence và override |
| Manual staging không chạy | Chưa được trigger | Kiểm tra pipeline và quyền |
| Người Read không trigger được | Thiếu Write access | Cấp quyền theo policy |
| Automated production bị pause | Deployment permissions | Người được phép resume |
| Hai pipelines cùng muốn deploy staging | Concurrency control | Đánh giá bản chờ |
| Deploy xanh nhưng service lỗi | Thiếu health check | Kiểm tra runtime, rollback |
| Redeploy button không khả dụng | Original step fail, quyền hoặc artifact expiry | Đối chiếu điều kiện |
| Dashboard sai với runtime | Thay đổi ngoài Bitbucket | Kiểm tra drift/đối soát |
| Image staging khác image prod | Rebuild hoặc dùng mutable tag | Promote cùng digest |
| Migration không rollback được | Schema/data không tương thích | Dùng migration/restore runbook |
| Secret Production lộ trong logs | Script in token hoặc output sai | Revoke/rotate và xử lý sự cố |
| Pipelines runner không truy cập được cluster | Network/IAM/DNS | Kiểm tra connectivity/credentials |
| Staging pass nhưng Production fail | Config/data/network khác | So sánh environment-specific differences |

### 22.1. Trình tự debug

1. Xác nhận commit SHA, artifact version và pipeline run ID.
2. Xem trigger và YAML từ đúng branch.
3. Kiểm tra `deployment` name và type order.
4. Đối chiếu variables và cấp ưu tiên.
5. Xem manual/deployment permissions.
6. Xem runner/network và cloud IAM.
7. Kiểm tra log của lệnh deploy thật.
8. Đối chiếu runtime trạng thái workload và artifact digest.
9. Đọc deployment history và previous deployment.
10. Quyết định tiếp tục, khắc phục hoặc rollback.

Không dùng một status `SUCCESSFUL` khi script chỉ `echo` để tuyên bố release production đã an toàn.

## 23. Câu hỏi tự đánh giá

1. Deployments giải quyết vấn đề quản trị nào?
2. Ba nhóm environment type mặc định là gì?
3. Environment type có tự tạo server hay cluster không?
4. Vì sao branch `main` không tương đương Production?
5. Một commit có thể được triển khai lên ba environments không?
6. `deployment` có thể nằm ở step hay stage?
7. Vì sao một unit test step không nhất thiết cần `deployment: test`?
8. Thứ tự environment types trong pipeline là gì?
9. Vì sao manual step không thể là bước đầu của pipeline tự động?
10. Khi nào nên dùng `pipelines.custom`?
11. Manual gate có chứng minh QA đã approve không?
12. Deployment variables được scope như thế nào?
13. Thứ tự override variables là gì?
14. Vì sao Production credentials cần tách khỏi Test/Staging?
15. Secured variables có bảo vệ khỏi code chưa tin cậy hoàn toàn không?
16. Custom deployment permissions có sẵn ở gói nào?
17. Một user Read được thêm vào allowlist có tự chạy deploy được không?
18. Deployment permissions có thể ảnh hưởng scheduled deployments không?
19. Merge checks và deployment permissions bảo vệ các hành động nào?
20. Dashboard có cho biết người trigger và commit diff không?
21. Vì sao dashboard không đủ để xác nhận production runtime?
22. Hai pipelines triển khai cùng environment sẽ thế nào?
23. Vì sao cần xét digest trước khi resume một job bị pause?
24. Redeploy và rollback khác nhau ra sao?
25. Artifact hết hạn ảnh hưởng gì tới Redeploy?
26. Vì sao rollback binary chưa chắc rollback schema database?
27. Build once, promote same artifact có ý nghĩa gì?
28. Có thể chạy feature flag/canary sau production deploy không?
29. Phải ghi lại những bằng chứng release nào?
30. Khi nào cần thêm các environments production-east và production-west?

**Tiêu chí đạt:** Người học tạo/đọc được mô hình Test, Staging, Production; giải thích ranh giới logical environment so với infrastructure; viết được YAML có `deployment` và manual gate đúng thứ tự; dùng deployment variables/permissions an toàn và mô tả được history, concurrency, rollback.

## 24. Checklist triển khai thật

### Thiết kế môi trường

- [ ] Test, Staging, Production có owner và target rõ.
- [ ] Dữ liệu/secret từng environment được tách biệt.
- [ ] Xác định smoke, UAT và production health criteria.
- [ ] Đã định nghĩa artifact digest/version và release policy.
- [ ] Có mapping source branch và permission tương ứng.

### Cấu hình Bitbucket

- [ ] Environments được đặt đúng types.
- [ ] YAML dùng chính xác environment name.
- [ ] Test trước Staging trước Production.
- [ ] Các bước chỉ CI không được gắn deployment nhầm.
- [ ] Staging/Production có manual/permission gates thích hợp.
- [ ] Đã kiểm tra Premium entitlements nếu cần custom permissions.
- [ ] Deployment variables và override được rà soát.
- [ ] Không cấp production secrets cho PR chưa tin cậy.
- [ ] Build/deploy steps được review qua branch permissions.

### Promotion và vận hành

- [ ] CI tests/scanners đạt trước Test.
- [ ] Test deploy/smoke đạt trước Staging.
- [ ] Staging nhận đúng artifact digest và UAT đạt.
- [ ] Production có người cho phép theo policy.
- [ ] Cloud IAM giới hạn deployment credentials.
- [ ] Concurrency không khiến bản cũ được resume sai.
- [ ] Post-deploy health/metrics được xác minh.
- [ ] Dashboard được đối chiếu runtime inventory.
- [ ] Có known-good image và database rollback strategy.
- [ ] Audit ghi commit, digest, pipeline run, environment và owner.

## 25. Tài liệu tham khảo chính thức

Tài liệu sau dành cho **Bitbucket Cloud**, không nhầm với Bitbucket Data Center:

- [Set up and monitor deployments — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-monitor-deployments/)
- [Set up and monitor Bitbucket Deployments — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-monitor-bitbucket-deployments/)
- [Bitbucket deployment guidelines — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/bitbucket-deployment-guidelines/)
- [Deployments — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/deployments/)
- [Deployment concurrency control — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/deployment-concurrency-control/)
- [Set custom deployment permissions — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/set-custom-deployment-permissions-for-your-environments/)
- [Variables and secrets — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/)
- [Step options — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/step-options/)
- [Stage options — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/stage-options/)
- [Deployment stages — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/deployment-stages/)
- [Deploy with pull requests — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/deploy-with-pull-requests/)
- [Enable and add deployment checks — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/enable-and-add-deployment-checks/)
- [Use OIDC in Pipelines — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/integrate-pipelines-with-resource-servers-using-oidc/)
- [Pipeline artifacts — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/use-bitbucket-artifacts-in-step/)
- [Suggest or require checks before merge — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/)
- [Use branch permissions — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/use-branch-permissions/)
- [Pipeline start conditions — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/pipeline-start-conditions/)

**Ghi nhớ:** Bitbucket Deployments tổ chức **Test, Staging và Production thành môi trường logic** để cấu hình variables, kiểm soát quyền và theo dõi lịch sử. Chúng không tự tạo hạ tầng hoặc bảo đảm chất lượng phát hành. Hãy **build một lần, promote đúng artifact, tách secrets/permissions, giữ Test → Staging → Production, kiểm soát deployment concurrency, xác minh runtime và chuẩn bị rollback** để nối quy trình PR/code review với phát hành thực tế.
