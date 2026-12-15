# Khai báo deployment step và quản lý biến theo môi trường

Bitbucket Cloud Deployments cho phép liên kết một bước thực thi trong Pipelines với môi trường Test, Staging hoặc Production, cấp biến đúng môi trường và theo dõi lịch sử phát hành. Tuy nhiên, khóa `deployment` chỉ thiết lập ngữ cảnh và theo dõi; chính `script` mới phải triển khai và xác minh ứng dụng ngoài Bitbucket.

Bài thuộc chương **Triển khai** của mô-đun **COLLABORATION_BITBUCKET**. Phạm vi bao gồm workspace, Git repository, phân quyền, branch, PR, code review, merge checks, Pipelines, webhook, runner và bảo mật quy trình phát hành. Ví dụ áp dụng cho Bitbucket Cloud, không phải cấu hình production sẵn dùng.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **build step**, **deployment step**, **deployment stage**, **deployment environment** và lệnh thực thi triển khai.
2. Tạo và quản lý môi trường Test, Staging, Production trong Bitbucket Cloud.
3. Đặt `deployment` trên step/stage với tên environment phù hợp, hiểu yêu cầu thứ tự các loại môi trường.
4. Thiết kế quy trình build một lần và promote artifact đã kiểm thử qua nhiều môi trường.
5. Cấu hình `DEPLOY_TARGET`/`DEPLOY_TOKEN` theo từng environment với quyền tối thiểu.
6. Áp dụng quy tắc ưu tiên **Pipeline > Deployment > Repository > Workspace**; biết ngoại lệ shared output variables.
7. Phân biệt property `deployment` với `environment` của Cloud.
8. Kết hợp manual trigger, deployment permissions và branch restrictions.
9. Quan sát Deployments dashboard, phát hiện deployment sai, thiếu biến, xung đột concurrency.
10. Kiểm chứng mọi điều trên bằng bài thực hành sandbox không deploy thật.

## 2. Mô hình triển khai và những khái niệm dễ nhầm

| Thành phần | Vai trò | Có tự phát hành ứng dụng không? |
| --- | --- | --- |
| **Build/test step** | Chạy test, đóng gói mã theo commit, tạo artifact. | Không, trừ khi script có side effect. |
| **Deployment environment** | Đối tượng ở repository settings: tên, loại, biến, permissions và history. | Không. |
| **Deployment step/stage** | Step/stage với `deployment: <tên-môi-trường>` để được cấp context, variables và tracking. | Không nếu chỉ có lệnh `echo`; cần script thực. |
| **Deployment script/pipe** | Gọi Kubernetes/cloud API/SSH hoặc dịch vụ triển khai. | Có nếu gọi đúng target, chờ rollout và xác minh. |
| **Deployments dashboard** | Theo dõi commit, lượt phát hành, trạng thái và người chạy. | Không tự chứng minh dịch vụ ngoài Bitbucket đang khỏe. |

```mermaid
flowchart TD
    A["PR review + CI đạt"]
    B["Merge vào nhánh được bảo vệ"]
    C["Build artifact bất biến"]
    D["deployment: test"]
    E["Smoke tests"]
    F["deployment: staging"]
    G["QA và phê duyệt"]
    H["deployment: production"]
    I["Health, metrics và audit"]
    A --> B --> C --> D --> E --> F --> G --> H --> I
```

Một step tên `Deploy Production` mà chỉ chạy `echo "Done"` vẫn có thể trả mã thoát 0. Nếu gắn `deployment: production`, Bitbucket có thể ghi record “success” trong dashboard, dù **chưa có ứng dụng nào được thay đổi**. Đừng dựa duy nhất vào tên step hoặc dấu xanh; script cần gọi hệ thống đích và kiểm tra health/rollout thực tế.

## 3. Tạo environment trong giao diện Bitbucket Cloud

Khi bật Pipelines, Bitbucket tạo ba environment cơ bản loại **Test**, **Staging**, **Production**. Để cấu hình:

1. Mở repository và chọn **More actions (…) → Settings**.
2. Trong phần **Pipelines**, chọn **Deployments**.
3. Xem các environment, tên và loại (type). Chọn một môi trường để quản lý **Deployment variables** và permissions.
4. Muốn tạo thêm, chọn **Add environment** tại nhóm loại phù hợp, ví dụ `qa-lab` thuộc Test hoặc `uat` thuộc Staging.
5. Ghi lại **tên chính xác** để dùng sau `deployment:` trong YAML. Tên môi trường tùy chỉnh không tự được tạo bằng YAML.

| Type | Tên ví dụ (Name) | Cách dùng trong YAML | Thứ tự nếu đủ ba loại |
| --- | --- | --- | --- |
| Test | `test`, `qa-lab` | `deployment: qa-lab` | Trước Staging và Production. |
| Staging | `staging`, `uat` | `deployment: uat` | Sau Test, trước Production. |
| Production | `production`, `production-east` | `deployment: production-east` | Sau Test và Staging. |

**Name khác Type.** Environment tên `uat` thuộc loại Staging phải được tham chiếu bằng `deployment: uat`; không tự đổi nó thành `staging`. Theo tài liệu Bitbucket Cloud, khi nhiều deployment environment types xuất hiện trong cùng pipeline, thứ tự bắt buộc là **Test → Staging → Production**. Không nhất thiết dùng cả ba type, và các environment trong một type không buộc theo thứ tự riêng.

## 4. Khai báo `deployment` ở cấp step

```yaml
image: alpine:3.20

pipelines:
  branches:
    main:
      - step:
          name: Check repository
          script:
            - test -f bitbucket-pipelines.yml
      - step:
          name: Deploy to Test
          deployment: test
          script:
            - sh ./ci/deploy.sh test
```

Đây là **khung cấu hình**, chỉ chạy được nếu repository đã có script `ci/deploy.sh` phù hợp, có quyền mạng/credential và logic triển khai được kiểm chứng. Bitbucket **không tạo script đó**. `branches.main` chọn trigger theo commit trên nhánh `main`, **không tự cấp quyền push/merge main**.

**Đọc đúng cấu trúc:** `deployment` là property ngang cấp với `name` và `script`, không phải lệnh shell. Một step thường đứng trước không tự nhận deployment variables chỉ vì tên nó có chữ “Test”.

```yaml
# Sai: deployment bị đặt thành mục script, không phải property của step.
script:
  - deployment: production
```

```yaml
# Đúng về cấu trúc: deployment nằm trong step.
- step:
    name: Publish release
    deployment: production
    script:
      - sh ./ci/deploy.sh production
```

**Lưu ý:** Step có tên “Deploy Production” nhưng **không có `deployment: production`** có thể vẫn thực hiện lệnh bên ngoài; nó không tự được gắn tracking/deployment variables/permissions trong môi trường Production của Bitbucket.

### 4.1. Manual step không được đứng đầu

Khi muốn xác nhận thủ công trước deploy, dùng `trigger: manual` trên bước triển khai **sau ít nhất một bước tự động**; manual step/stage không được là phần tử đầu tiên của pipeline được kích hoạt theo commit. Nếu muốn **toàn bộ pipeline** chỉ chạy thủ công, định nghĩa một `pipelines.custom` rồi dùng **Pipelines → Run pipeline**.

## 5. Ví dụ Test → Staging → Production với artifact

Để giữ ví dụ độc lập với ngôn ngữ ứng dụng, bước build tạo file `release/revision.txt` chứa commit SHA. **Đây chỉ là metadata**, không phải JAR/container image thật. Đối với repository thực tế, thay bằng artifact đã build/test và script triển khai thực.

```yaml
image: alpine:3.20

pipelines:
  branches:
    main:
      - step:
          name: Build release input
          script:
            - mkdir -p release
            - 'printf "commit=%s\n" "$BITBUCKET_COMMIT" > release/revision.txt'
            - test -s release/revision.txt
          artifacts:
            - release/**

      - step:
          name: Deploy to Test
          deployment: test
          script:
            - test -s release/revision.txt
            - test -n "$DEPLOY_TARGET"
            - test -n "$DEPLOY_TOKEN"
            - sh ./ci/deploy.sh release/revision.txt

      - step:
          name: Deploy to Staging
          deployment: staging
          trigger: manual
          script:
            - test -s release/revision.txt
            - test -n "$DEPLOY_TARGET"
            - test -n "$DEPLOY_TOKEN"
            - sh ./ci/deploy.sh release/revision.txt

      - step:
          name: Deploy to Production
          deployment: production
          trigger: manual
          script:
            - test -s release/revision.txt
            - test -n "$DEPLOY_TARGET"
            - test -n "$DEPLOY_TOKEN"
            - sh ./ci/deploy.sh release/revision.txt
```

### 5.1. Hợp đồng bắt buộc của `ci/deploy.sh`

Đây là **script do nhóm tạo**, không có sẵn trong Bitbucket. Nó cần:

1. Chỉ phát hành **artifact có commit/digest xác định**, không tải branch HEAD mới rồi rebuild.
2. Lấy `DEPLOY_TARGET` và `DEPLOY_TOKEN` của **step hiện tại**, kiểm tra target thuộc allowlist đã duyệt.
3. Dùng HTTPS/TLS/SSH/OIDC được quản lý phù hợp; không tắt xác minh chứng chỉ.
4. Chờ rollout thực sự hoàn tất; chạy health check và **trả exit code khác 0 khi không đạt**.
5. An toàn khi chạy lại cùng release (**idempotency**) để không gây side effect trùng.
6. Ghi commit, artifact digest, release ID và correlation ID, **không ghi credential**.

Đoạn ví dụ chưa có application binary, artifact registry hoặc script triển khai nên **không phải bản pipeline production dùng ngay**.

### 5.2. Vì sao build một lần?

```text
Commit C đã review/test
    |
Build artifact A + digest SHA256
    |
    +----> Test:       deploy A
    +----> Staging:    deploy A
    +----> Production: deploy A
```

Rebuild từ source riêng ở từng environment có thể tạo bản khác do dependency, timestamp, base image hoặc toolchain. Với container nên pin **image digest**; với binary thì dùng file checksum và artifact registry. **Pipelines artifacts** có hạn lưu và không phải kho phát hành lâu dài.

## 6. Biến theo môi trường: một tên nhưng nhiều giá trị

| Biến | Staging | Production | Đánh dấu Secured? |
| --- | --- | --- | --- |
| `DEPLOY_TARGET` | `https://staging-deployer.example.net` | `https://prod-deployer.example.net` | Tùy tính nhạy cảm của URL. |
| `DEPLOY_TOKEN` | Credential **chỉ có quyền Staging**. | Credential khác, **chỉ có quyền Production**. | **Có**. |
| `APP_MODE` | `staging` | `production` | Không nếu chỉ là nhãn. |
| `HEALTHCHECK_URL` | Endpoint health Staging. | Endpoint health Production. | Tùy chính sách nội bộ. |

**Các giá trị trong bảng chỉ là ví dụ**, không phải secret thực để nhập vào Git. Cách tạo:

1. Mở **Repository Settings → Pipelines → Deployments**.
2. Chọn environment `staging` → **Deployment variables**.
3. Thêm `DEPLOY_TARGET` (URL staging) và `DEPLOY_TOKEN` (credential staging, bật **Secured**).
4. Lặp lại với `production` nhưng dùng giá trị/credential **riêng của Production**.
5. Xác minh credential staging không được phép deploy Production và ngược lại.
6. Chỉ người được ủy quyền mới được sửa variables hoặc deployment permissions.

Khi step gắn `deployment: staging`, Bitbucket sẽ cấp biến Staging. Step `deployment: production` nhận biến Production (trừ khi có **nguồn ưu tiên cao hơn ghi đè**, xem mục 7).

### 6.1. Các biến mặc định để audit

- `BITBUCKET_COMMIT`: SHA commit gắn với pipeline.
- `BITBUCKET_BUILD_NUMBER`: số thứ tự build trong repository.
- `BITBUCKET_PIPELINE_UUID` và `BITBUCKET_STEP_UUID`: định danh pipeline và step.
- `BITBUCKET_DEPLOYMENT_ENVIRONMENT`: tên environment, **chỉ ở deployment step**.
- `BITBUCKET_DEPLOYMENT_ENVIRONMENT_UUID`: định danh environment, **chỉ ở deployment step**.

Đừng giả định `BITBUCKET_DEPLOYMENT_ENVIRONMENT` có trong build step bình thường. Không in secret để debug; chỉ log metadata an toàn.

## 7. Thứ tự ưu tiên Workspace, Repository, Deployment, Pipeline

| Cấp | Cấu hình ở đâu? | Phạm vi |
| --- | --- | --- |
| **Workspace** | Workspace settings → Pipelines → Workspace variables. | Nhiều repository trong cùng workspace. |
| **Repository** | Repository Settings → Pipelines → Repository variables. | Các pipelines của một repository. |
| **Deployment** | Repository Settings → Pipelines → Deployments → environment. | Step/stage có ngữ cảnh environment đó. |
| **Pipeline/run** | Biến nhập khi chạy pipeline hoặc trigger được hỗ trợ. | Một lượt chạy. |
| **Step `export`** | Trong shell/script của step. | Không tự chuyển sang Docker step khác. |

Tài liệu **Variables and secrets** của Atlassian nêu thứ tự **cao xuống thấp**:

```text
Pipeline > Deployment > Repository > Workspace
```

Ví dụ `DEPLOY_TARGET` có giá trị Workspace = `https://shared.example.net`, Repository = `https://checkout.example.net`, Deployment Staging = `https://staging-deployer.example.net`. Nếu không có biến Pipeline trùng tên, trong Staging step sẽ nhận **`https://staging-deployer.example.net`**.

**Nguy cơ:** Biến nhập ở Pipeline/run **có thể ghi đè** biến Deployment. Nếu người chạy Production được nhập tùy ý `DEPLOY_TARGET`, họ có thể thay đích triển khai. Hãy tách tên biến input khỏi tên secret/target, bảo vệ người chạy và kiểm tra allowlist/audience trong script.

**Ngoại lệ:** Shared output variables từ step trước qua `output-variables` có quy tắc ưu tiên riêng, có thể ghi đè cả deployment/repository/workspace và biến nhập lúc chạy. Không cho output variable không tin cậy trùng tên `DEPLOY_TOKEN` hoặc `DEPLOY_TARGET`.

### 7.1. Quy tắc tên biến và thời điểm

- Dùng chữ, số và dấu gạch dưới; **không bắt đầu bằng chữ số**; phân biệt hoa/thường.
- Không đặt biến tùy chỉnh tên `PATH` vì có thể làm shell không tìm được lệnh.
- Không ghi đè các tên mặc định `BITBUCKET_*`.
- `export X=...` trong Step A không tự tồn tại ở Step B khi dùng Docker steps.
- `$DEPLOY_TOKEN` trong `script` được xử lý ở **runtime**; **YAML templating lúc parse** không có deployment variables và không sử dụng secured variables. Không chèn secret vào thuộc tính `image`, `name` hay `deployment` của YAML.

## 8. Secured variables và các biện pháp bảo vệ

Biến **Secured** được bảo vệ trong UI và Bitbucket mask một số dạng giá trị trong build log. Tuy nhiên masking **không đủ để ngăn script gửi secret đi**, encode biến theo cách khác, ghi artifact hoặc lộ ở host runner:

1. Không `echo "$DEPLOY_TOKEN"`, `env`, `printenv`, `set -x` hoặc in HTTP Authorization header.
2. Không lưu secret trong Git, YAML, Dockerfile, artifact, test report hay URL query.
3. Tách credential theo environment, chỉ cấp scope cần thiết và có lịch rotate/revoke.
4. Review thay đổi YAML/script CI như code có rủi ro bảo mật.
5. Không cho step chạy mã PR chưa duyệt quyền truy cập Production credential.
6. Bảo vệ self-hosted runner/network và dọn secret sau job.
7. Với external cloud provider, cân nhắc OIDC để tránh token sống dài.

### 8.1. OIDC ngắn hạn thay secret dài hạn khi phù hợp

```yaml
pipelines:
  branches:
    main:
      - step:
          name: Deploy with OIDC identity
          deployment: production
          oidc: true
          script:
            - test -n "$BITBUCKET_STEP_OIDC_TOKEN"
            - sh ./ci/deploy-with-oidc.sh
```

`oidc: true` tạo ID token cho step theo tài liệu Bitbucket. **Không tự cấp quyền deploy**: cần cấu hình trust policy tại cloud provider, ràng buộc repository/workspace/environment/audience và script `ci/deploy-with-oidc.sh` thực tế. Tuyệt đối không in token.

## 9. Phân biệt property `deployment` và `environment`

Bitbucket Cloud hiện hỗ trợ cả `deployment` và `environment` trên step/stage, nhưng mục đích không hoàn toàn giống nhau:

| Cách khai báo | Tác dụng | Có ghi nhận deployment tương ứng không? |
| --- | --- | --- |
| `deployment: staging` | Chọn environment, dùng biến/quyền, gắn tracking và cơ chế deployment concurrency. | **Có** ở Deployments dashboard. |
| `environment: staging` | Cấp **environment context/variables/permissions** cho một step hoặc stage chưa chắc phát hành. | **Không phải** một deployment record như `deployment`. |
| Không có cả hai | Step CI thông thường. | Không. |

Ví dụ kiểm tra đầu vào của một hệ thống Staging mà **không ghi bản phát hành mới**:

```yaml
pipelines:
  branches:
    main:
      - step:
          name: Check staging config without deploying
          environment: staging
          script:
            - test -n "$HEALTHCHECK_URL"
            - echo "Staging variables are available"
```

Lệnh trong ví dụ chỉ kiểm tra sự **hiện diện của biến**, chưa gọi health endpoint. Nếu muốn kiểm tra sức khỏe thật, phải thêm kết nối HTTPS đúng target, timeout, status validation và logs đã lọc. Nếu thực sự thay phiên bản ứng dụng trên Staging, hãy dùng `deployment` và theo dõi record đúng mục đích.

## 10. Deployment stage: nhiều bước dùng chung ngữ cảnh

Đôi khi triển khai gồm một nhóm công việc: đưa artifact lên cluster, chờ rollout, chạy smoke tests. Có thể gom chúng thành **deployment stage**:

```yaml
image: alpine:3.20

pipelines:
  branches:
    main:
      - step:
          name: Build release metadata
          script:
            - mkdir -p release
            - echo "release candidate" > release/revision.txt
          artifacts:
            - release/**
      - stage:
          name: Staging deployment and health checks
          deployment: staging
          trigger: manual
          steps:
            - step:
                name: Publish release to Staging
                script:
                  - test -n "$DEPLOY_TOKEN"
                  - sh ./ci/deploy.sh release/revision.txt
            - step:
                name: Verify rollout
                script:
                  - sh ./ci/check-health.sh
```

**Giả định:** `ci/deploy.sh` và `ci/check-health.sh` có thật, dùng được trong image/runner và đã được review. Nếu thiếu, script sẽ thất bại; đây là ví dụ cấu trúc, không phải release hoàn chỉnh.

Với deployment stage:

- Các step con **chạy tuần tự**, không tự thành một nhóm parallel.
- Những step con có **context và deployment variables của Staging**.
- Trên Docker runtime, mỗi step vẫn có container riêng; cần artifacts/storage ngoài khi bước sau cần file bước trước.
- Deployment stage có thể giữ **lock của môi trường suốt nhiều bước**, tránh một pipeline khác deploy xen giữa Publish và Health check.
- Step con **không được override `deployment`** đã đặt ở stage, ví dụ không đổi một step con thành Production.
- Stage không chứa **parallel group** hoặc step **`trigger: manual`** riêng; manual nằm ở cấp stage. Parallel nếu có đặt ngoài stage.

### 10.1. Rerun và redeploy

Atlassian cho phép rerun một bước chưa hoàn thành trong deployment stage **khi artifact còn hạn và chưa có deployment mới hơn tới cùng environment**. Với một stage đã hoàn tất thành công, redeploy phải theo quy trình chạy lại **cả stage**. Không dùng một artifact cũ tùy tiện để ghi đè trạng thái mới; kiểm tra cả release ID, migration dữ liệu, lock và permissions.

## 11. Manual deployment và quyền triển khai

### 11.1. Manual gate

`trigger: manual` cho phép người dùng khởi chạy step/stage trong Pipelines UI khi những bước trước đã thành công. Theo tài liệu, người nhấn manual cần quyền **Write** trên repository. Step/stage manual:

- **Không được là phần tử đầu tiên** của một pipeline tự chạy theo commit.
- Chỉ chạy theo thứ tự; không thể bỏ qua step trước chưa thành công.
- Nếu muốn toàn bộ pipeline chạy theo yêu cầu, dùng `pipelines.custom`.
- Có thể phụ thuộc artifacts được tạo trước; artifacts Pipelines thường chỉ giữ **14 ngày**, nên đừng trì hoãn manual gate đến khi gói đã hết hạn.

```yaml
pipelines:
  branches:
    main:
      - step:
          name: Verify release
          script:
            - test -f bitbucket-pipelines.yml
      - step:
          name: Publish production release
          deployment: production
          trigger: manual
          script:
            - sh ./ci/deploy.sh
```

Lệnh deploy là **placeholder phụ thuộc repo ứng dụng**, không thực thi được khi script thiếu. Manual không có nghĩa chỉ người có chức danh release owner mới được nhấn; phải kiểm tra **deployment permissions** và chính sách tổ chức.

### 11.2. Premium deployment permissions

Bitbucket Cloud **Premium** cho phép giới hạn quyền của từng environment:

- Chỉ admin được deploy khi bật lựa chọn tương ứng.
- Cho phép những **người dùng/nhóm** cụ thể kích hoạt triển khai.
- Giới hạn **branches hoặc patterns** được phép deploy.
- Trong một số trường hợp, deployment tự động hoặc scheduled cũng có thể bị **pause** và đòi người được phép resume.

Đường dẫn: **Repository Settings → Pipelines → Deployments → chọn environment → Deployment permissions** (tên chính xác của nút có thể thay đổi theo giao diện).

| Cơ chế | Kiểm soát điều gì? | Không thay thế cho |
| --- | --- | --- |
| `trigger: manual` | Có cần người thực hiện hành động để bước chạy không. | Phân quyền Production chi tiết. |
| **Deployment permissions** | Ai/nhánh nào được dùng environment, đặc biệt trên Premium. | Code review và xác minh chất lượng. |
| **Branch restrictions** | Ai có thể push/merge vào `main` hay nhánh được bảo vệ. | Quyền deploy từng environment. |
| **Merge checks** | Test/review/approvals trước khi PR merge. | Health check sau deployment. |

Không đưa quyền Production Admin vào mọi step CI. Nên tách trách nhiệm developer, reviewer, người quản lý biến, người deploy và tài khoản automation.

### 11.3. Một deployment in progress cho mỗi môi trường

Bitbucket Cloud giới hạn **một deployment đang diễn ra** trên một environment tại cùng thời điểm. Nếu pipeline khác muốn triển khai cùng environment, lượt sau có thể bị **tạm dừng**. Hãy xem pipeline nào đang chiếm môi trường, bản release nào có ưu tiên và chỉ resume khi lượt trước hoàn tất; không tắt protections để giải quyết một lượt pause.

## 12. Theo dõi kết quả trong Deployments dashboard

Sau khi có một step/stage gắn `deployment` đã chạy:

1. Mở repository → **Deployments**.
2. Chọn environment `test`, `staging` hoặc `production`.
3. Xem lịch sử các deployment, commit và trạng thái.
4. Mở bản deployment summary, xem thông tin phiên bản, thời điểm, thay đổi so với lần trước.
5. Chọn liên kết pipeline/build để xem step logs.
6. Với manual deployment, đối chiếu người kích hoạt khi có dữ liệu tương ứng.
7. Kiểm tra tại **hệ thống đích**: image digest, release ID, readiness, HTTP error rate và log ứng dụng.

**Không xem dashboard xanh là bằng chứng tuyệt đối.** Bitbucket chủ yếu biết trạng thái script/step; nếu script trả exit code 0 trước khi rollout hoàn tất hoặc chỉ in “Done”, dashboard vẫn có thể thể hiện thành công. Bước deploy nên chờ rollout và health check thật rồi mới trả exit code 0.

### 12.1. Thông tin audit tối thiểu

| Dữ liệu | Ý nghĩa |
| --- | --- |
| Workspace, repository, branch | Phân biệt nguồn và phạm vi phát hành. |
| Commit SHA, artifact digest | Truy ra chính xác mã được chạy. |
| Environment name/UUID | Xác định đích Test/Staging/Production. |
| Pipeline UUID, build number, step UUID | Đối chiếu logs và thực thi CI. |
| Principal kích hoạt | Ghi người/automation chịu trách nhiệm. |
| Thời gian và kết quả health | Phục vụ giám sát/sự cố. |
| Release/rollback ID | Biết phiên bản trước và sau sự cố. |

## 13. Luân chuyển credential, artifact và rollback

### 13.1. Secret theo môi trường

- Staging và Production **không dùng chung quyền**, dù có thể có cùng tên biến `DEPLOY_TOKEN`.
- Không đặt Production secret cấp Workspace/Repository khi chỉ một deployment environment cần đến nó.
- Đánh dấu Secured hoặc dùng secret manager; áp dụng expiry và quyền ít nhất.
- Không để mã chưa review trong PR chạy với secret deploy Production.
- Khi token cần rotate, tạo credential mới trên đích, cập nhật **đúng environment**, chạy thử có kiểm soát, sau đó thu hồi token cũ.
- Không thay Workspace variable trùng tên rồi nghĩ nó sẽ thay một Deployment variable có ưu tiên cao hơn.

### 13.2. Tại sao artifact promotion quan trọng?

Một artifact được build và test ở commit `C` nên được promote bằng **digest bất biến** tới Test, Staging rồi Production. Không rebuild từ branch ở mỗi bước, vì dependency, image và toolchain có thể thay đổi. Pipelines artifacts có giới hạn dung lượng và thời hạn, nên phát hành dài hạn cần artifact registry/container registry với chính sách immutable và kiểm tra chữ ký/checksum.

### 13.3. Rollback không chỉ là một nút

Khi một bản Production lỗi:

1. Xác định artifact/digest và commit đã hoạt động tốt trước đó.
2. Đánh giá database migration, dữ liệu và tương thích ngược; rollback ứng dụng có thể không rollback được schema.
3. Xem deployment hiện tại và các bước release khác đang chờ.
4. Kích hoạt **redeploy/rollback theo quy trình được phép**, dùng artifact đáng tin và quyền môi trường.
5. Đối chiếu release ID, health, metrics, lỗi người dùng; ghi audit.

Bitbucket có dashboard và những thao tác redeploy phù hợp, nhưng **không tự đảo ngược toàn bộ tài nguyên cloud hay dữ liệu**. Không rerun một step cũ nếu vừa có deployment mới hơn mà chưa xác minh tình trạng.

## 14. Thực hành sandbox: kiểm chứng biến mà không phát hành ứng dụng

### 14.1. Chuẩn bị một môi trường riêng cho bài học

Trong một repository thử nghiệm, ví dụ `acme-eng/deployment-lab`:

1. Bật Pipelines.
2. Tạo environment **`lab-verification`** thuộc loại **Test** trong **Settings → Pipelines → Deployments**.
3. Thêm deployment variable không secured `APP_MODE=sandbox`.
4. Thêm secured variable `LAB_ACCESS_KEY` bằng **một chuỗi giả không có quyền thật** để học kiểm tra sự hiện diện của secret.
5. Không gắn thử nghiệm này với bất kỳ production endpoint hoặc credential thật nào.

### 14.2. YAML chạy được trong sandbox đã chuẩn bị

```yaml
image: alpine:3.20

pipelines:
  custom:
    verify-deployment-variables:
      - step:
          name: Verify pipeline prerequisites
          script:
            - test -f bitbucket-pipelines.yml
            - 'echo "Sandbox commit: $BITBUCKET_COMMIT"'

      - step:
          name: LAB ONLY - deployment context check
          deployment: lab-verification
          script:
            - test "$APP_MODE" = sandbox
            - test -n "$LAB_ACCESS_KEY"
            - test "$BITBUCKET_DEPLOYMENT_ENVIRONMENT" = lab-verification
            - echo "Variables validated; no application deployed"
```

**Cảnh báo về tracking:** Đây là một `deployment` step, nên Bitbucket **có thể tạo record thành công** trên Deployments dashboard, mặc dù script **không phát hành phần mềm**. Vì vậy đặt tên **LAB ONLY** và chỉ dùng môi trường thử độc lập, không dùng cách này trên Production.

### 14.3. Các bước thực hành

1. Commit YAML vào nhánh `feature/deployment-lab`.
2. Mở **Pipelines → Run pipeline**, chọn nhánh và custom pipeline `verify-deployment-variables`.
3. Xem step `Verify pipeline prerequisites`: chỉ kiểm tra file và commit.
4. Xem step `LAB ONLY`: test biến hiện diện và tên environment; **không in `LAB_ACCESS_KEY`**.
5. Mở **Deployments → lab-verification** và xem record liên quan pipeline.
6. Tạo một lượt thử sai riêng: đổi `APP_MODE` thành `wrong` trong lab, chạy lại và xác minh step fail.
7. Khôi phục `APP_MODE=sandbox`; thử giữ `APP_MODE` ở Repository khác với Deployment và chứng minh Deployment thắng khi không có Pipeline override.
8. Ghi kết quả HTTP/log/trạng thái vào báo cáo học tập đã che dữ liệu nhạy cảm; thu hồi chuỗi thử sau khi xong.

| Kiểm thử | Kết quả mong đợi |
| --- | --- |
| T1: Đúng environment và `APP_MODE=sandbox`. | Step lab PASS. |
| T2: `LAB_ACCESS_KEY` secured có giá trị. | `test -n` pass, không in secret. |
| T3: `APP_MODE` sai. | Step lab FAIL, lỗi được thấy trên pipeline. |
| T4: Repository variable cùng tên nhưng Deployment = `sandbox`. | Deployment variable thắng. |
| T5: Không có `LAB_ACCESS_KEY`. | Step fail closed, không coi thiếu secret là thành công. |
| T6: Xem Deployments dashboard. | Có record context lab; **không có ứng dụng thật được deploy**. |

**Tiêu chí đạt:** Người học giải thích được sự khác nhau giữa **Bitbucket deployment record** và **deploy thực**, xác nhận đúng environment variables, secured logging và fail status khi cấu hình thiếu/sai.

## 15. Tình huống nhóm PAYMENTS: dùng một artifact cho ba đích

Nhóm giả định `PAYMENTS` có repository `checkout-api`. An viết feature, Bình review PR, Chi là release owner, Dũng vận hành runner/CI.

Một phát hành đã được merge tại commit `C` sẽ được build thành artifact `checkout-api@sha256:...` và trải qua:

| Giai đoạn | Variables/target | Người và chính sách | Bằng chứng |
| --- | --- | --- | --- |
| **Build** | Không có credential Production. | CI kiểm tra mã sau merge. | Commit C, artifact digest. |
| **Test** | `DEPLOY_TARGET` và credential Test. | Có thể tự động sau CI. | Smoke tests. |
| **Staging** | Target/credential Staging riêng. | Manual sau Test; QA phê duyệt. | E2E, release candidate. |
| **Production** | Target/credential Production riêng. | Manual + deployment permissions Premium + protected branch. | Health/metrics + release ID. |

Sau khi Production chạy, Dũng kiểm tra release digest tại hệ thống đích và đối chiếu dashboard. Nếu hệ thống lỗi, release owner theo quy trình rollback tới artifact đã kiểm chứng; không tự tạo một bản build mới rồi gọi đó là rollback.

**Tình huống lỗi:** một người chạy pipeline với biến run `DEPLOY_TARGET` trùng tên nhưng trỏ sang một host khác. Vì cấp Pipeline có độ ưu tiên cao hơn Deployment, script thiếu kiểm tra sẽ triển khai sai. Biện pháp là **không cho phép tùy ý override tên target/secret**, kiểm tra allowlist host/audience, giới hạn quyền bấm deploy và quản lý approval độc lập.

## 16. Các lỗi triển khai thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| YAML báo environment không hợp lệ. | Tên `deployment` không khớp môi trường đã tạo hoặc sai cấp YAML. | Soát Settings → Deployments, tên/type và property. |
| Production đứng trước Staging bị từ chối. | Sai thứ tự environment types. | Test → Staging → Production. |
| Step tên “Deploy” không có trong dashboard. | Thiếu `deployment` hoặc step chưa chạy. | Kiểm tra property/context và trigger. |
| Dashboard báo PASS nhưng ứng dụng không đổi. | Script chỉ `echo` hoặc trả 0 quá sớm. | Thực thi release thật và chờ health/rollout. |
| `DEPLOY_TOKEN` trống ở build step. | Deployment variable không áp dụng cho build step bình thường. | Chỉ dùng trong step/stage đúng environment. |
| Production deploy tới staging target. | Biến override hoặc chọn nhầm environment. | Kiểm tra thứ tự ưu tiên, run inputs và allowlist. |
| Secret xuất hiện trong artifact/log. | Masking không chặn mọi đường xuất dữ liệu. | Thu hồi/rotate, điều tra, sửa runner/script và quyền. |
| `trigger: manual` không bấm được. | Bước trước fail, thiếu Write/permission, hoặc artifact hết hạn. | Xem logs, quyền, thời gian lưu và trạng thái step. |
| Pipeline Production bị pause. | Một deployment đang chạy hoặc Premium deployment permissions. | Kiểm tra môi trường/owner và resume hợp lệ. |
| Deployment stage không cho parallel. | Stage không hỗ trợ parallel bên trong. | Đặt parallel group ngoài stage. |
| Step con override `deployment` bị lỗi. | Property stage không được ghi đè ở step. | Tách stage hoặc đổi context stage. |
| `BITBUCKET_DEPLOYMENT_ENVIRONMENT` trống. | Không ở deployment step phù hợp. | Xem property `deployment` và trigger. |
| YAML templating không thay secret. | Deployment/secured variables không có ở parse time. | Dùng runtime `$DEPLOY_TOKEN` trong script. |
| Deploy external API 401/403. | Token hết hạn, sai target, scope hoặc OIDC trust policy. | Kiểm tra secret đúng môi trường, quyền và rotation. |
| Rerun một release lỗi thời. | Artifacts hết hạn hoặc có deployment mới hơn. | Kiểm tra digest/registry và quy trình redeploy. |
| Hai pipeline tranh quyền deploy Production. | Một deployment in progress mỗi environment. | Kiểm soát lịch và lượt chờ. |
| Token Production bị lộ trong PR pipeline. | Credential cấp rộng hoặc script/runner thiếu isolation. | Tách phạm vi secret, branch protections và deployment permissions. |

**Trình tự chẩn đoán:** (1) repository/branch/commit, (2) tên/type environment, (3) property YAML, (4) nguồn biến có ưu tiên cao nhất, (5) quyền user/branch/token, (6) artifact/digest, (7) runner/CLI/exit code, (8) trạng thái hệ thống đích và audit. Không cấp Admin hoặc bỏ bảo vệ branch chỉ vì một mã 403.

## 17. Checklist trước khi phát hành thật

**Pipeline và artifact:**

- [ ] Môi trường đã tạo đúng tên/type, thứ tự Test → Staging → Production.
- [ ] Build/test được tách khỏi deployment; chỉ artifact đã kiểm thử được promote.
- [ ] `deployment` nằm đúng step/stage; không nhầm với `environment`.
- [ ] Script deploy thật, có timeout, idempotency, health check và exit code đúng.
- [ ] Artifacts/digest có retention đủ và có registry cho release dài hạn.
- [ ] Manual step không ở đầu pipeline và không vượt qua điều kiện trước đó.
- [ ] Deployment stage gồm các step tuần tự, không lồng parallel/manual step riêng.

**Biến, bảo mật và quyền:**

- [ ] `DEPLOY_TARGET`, `DEPLOY_TOKEN` phân tách theo environment.
- [ ] Hiểu ưu tiên Pipeline > Deployment > Repository > Workspace, không cho ghi đè tên nhạy cảm.
- [ ] Secured variables không nằm trong code, logs, artifact hay URL.
- [ ] Người quản trị biến/runner/deploy có quyền tối thiểu.
- [ ] Branch restrictions, merge checks, Premium deployment permissions (nếu cần) đã được kiểm chứng.
- [ ] OIDC trust policy hoặc secret provider được kiểm soát theo repo và environment.
- [ ] Mã PR chưa review không được chạy với token Production.

**Quan sát và khôi phục:**

- [ ] Dashboard/CI logs ghi đúng commit, environment, owner và release ID.
- [ ] Health check và monitoring xác minh hệ thống đích sau deploy.
- [ ] Có cơ chế rotate/revoke credential và audit thay đổi.
- [ ] Có artifact bất biến/rollback plan được thử nghiệm.
- [ ] Đã chạy sandbox, không dùng secret hoặc target Production thật.

## 18. Câu hỏi tự kiểm tra

**Câu 1.** Chỉ khai báo `deployment: production` có tự triển khai ứng dụng không?  
**Đáp án:** Không. Property dùng cho context và tracking; `script` phải thực thi và xác minh release.

**Câu 2.** Môi trường deployment được quản lý ở đâu?  
**Đáp án:** **Repository Settings → Pipelines → Deployments**.

**Câu 3.** Ba nhóm môi trường mặc định là gì?  
**Đáp án:** Test, Staging và Production.

**Câu 4.** Environment tên `uat` thuộc Staging, YAML ghi gì?  
**Đáp án:** `deployment: uat`, dùng **Name**, không tự đổi thành Type.

**Câu 5.** Nếu cùng pipeline có cả ba type, thứ tự đúng là gì?  
**Đáp án:** Test → Staging → Production; không buộc có đủ cả ba.

**Câu 6.** `deployment` là property của `script` hay `step`?  
**Đáp án:** Của `step` hoặc `stage`, không phải câu lệnh nằm trong `script`.

**Câu 7.** Có Workspace, Repository và Deployment cùng đặt `DEPLOY_TARGET`, không có Pipeline override: ở deployment step dùng giá trị nào?  
**Đáp án:** Deployment variable có ưu tiên cao hơn Repository và Workspace.

**Câu 8.** Biến Pipeline truyền khi chạy có thể ghi đè deployment variable cùng tên không?  
**Đáp án:** Có. Cần giới hạn đầu vào và kiểm tra allowlist để bảo vệ Production.

**Câu 9.** `export TOKEN=...` từ Step Build có tự qua Step Deployment Docker không?  
**Đáp án:** Không. Mỗi Docker step có môi trường riêng; dùng secret theo environment đúng cách.

**Câu 10.** Secured variable có an toàn khi in ra log để kiểm tra không?  
**Đáp án:** Không. Masking không chống mọi cách encode/exfiltrate; kiểm tra sự hiện diện mà không in giá trị.

**Câu 11.** `environment` và `deployment` khác nhau ở đâu?  
**Đáp án:** Cả hai cấp môi trường context, nhưng `deployment` còn tạo tracking/lượt phát hành trên Deployments dashboard.

**Câu 12.** Có thể để `trigger: manual` ở bước đầu pipeline tự động không?  
**Đáp án:** Không. Nếu muốn pipeline hoàn toàn thủ công, dùng `custom` pipeline.

**Câu 13.** Có repository Write là luôn được deploy Production không?  
**Đáp án:** Không khi environment dùng Premium deployment permissions giới hạn user/group/branch.

**Câu 14.** Hai deployment cùng muốn vào Production đang bận thì sao?  
**Đáp án:** Bitbucket chỉ cho một deployment in progress mỗi environment; lượt sau có thể bị pause.

**Câu 15.** Tại sao promote cùng artifact thay vì build lại trên Staging/Production?  
**Đáp án:** Tránh thay đổi dependency, image, timestamp/toolchain; cùng digest giúp kiểm chứng nhất quán.

**Câu 16.** Có thể override `deployment` ở step con trong deployment stage không?  
**Đáp án:** Không. Tách stage khác nếu cần deployment environment khác.

**Câu 17.** Có nên đưa secured deployment variable vào YAML parse-time templating không?  
**Đáp án:** Không. Deployment/secured variables không sẵn khi parse YAML; dùng trong `script` ở runtime.

**Câu 18.** Dùng OIDC cho step đã đủ quyền cloud deploy chưa?  
**Đáp án:** Chưa. Cần trust policy giới hạn đúng repo/environment/audience và script triển khai phù hợp.

**Câu 19.** Deployment step xanh nhưng health endpoint vẫn lỗi 500, đã xong chưa?  
**Đáp án:** Chưa. Phải kiểm tra rollout/health thực và để script fail nếu hệ thống không đạt.

**Câu 20.** Khi manual gate chờ lâu tới mức artifact hết hạn, có nên cố deploy bản cũ?  
**Đáp án:** Không. Tạo pipeline/release hợp lệ mới hoặc dùng artifact bất biến lưu trong registry theo quy trình được duyệt.

## 19. Ghi nhớ

Quản lý deployment trên Bitbucket Cloud bắt đầu từ **tạo environment**, khai báo `deployment` cho đúng step/stage và dùng script **thực sự triển khai, xác minh trạng thái đích**. Deployment variables cho phép cùng tên như `DEPLOY_TARGET` và `DEPLOY_TOKEN` nhưng khác giá trị giữa Test/Staging/Production; quy tắc ưu tiên chính là **Pipeline > Deployment > Repository > Workspace**. Đừng để pipeline inputs/output variables ghi đè secret/target ngoài ý muốn. Kết hợp **secured variables, OIDC khi thích hợp, manual gate, Premium deployment permissions, protected branch, artifact promotion, dashboard audit và health check thật** để hạn chế deploy nhầm và bảo vệ Production.

### Tài liệu tham khảo chính thức

- [Atlassian — Set up and monitor deployments](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-monitor-deployments/): tạo environment, types/order, biến, dashboard và một deployment in progress mỗi environment.
- [Atlassian — Variables and secrets](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/): ưu tiên Pipeline/Deployment/Repository/Workspace, secured variables và biến mặc định.
- [Atlassian — Variable sharing](https://support.atlassian.com/bitbucket-cloud/docs/variable-sharing/): shared output variables và quy tắc ghi đè.
- [Atlassian — Step options](https://support.atlassian.com/bitbucket-cloud/docs/step-options/): property `deployment`, `environment`, `oidc` và `trigger`.
- [Atlassian — Stage options](https://support.atlassian.com/bitbucket-cloud/docs/stage-options/): deployment stages, context/lock, giới hạn, rerun/redeploy.
- [Atlassian — Set custom deployment permissions for your environments](https://support.atlassian.com/bitbucket-cloud/docs/set-custom-deployment-permissions-for-your-environments/): Premium permissions và tác động tới các lượt triển khai.
- [Atlassian — Scheduled and manually triggered pipelines](https://support.atlassian.com/bitbucket-cloud/docs/pipeline-triggers/): manual gate, custom pipelines và quyền thực thi.
- [Atlassian — Bitbucket deployment guidelines](https://support.atlassian.com/bitbucket-cloud/docs/bitbucket-deployment-guidelines/): promote artifact, review deployment và rollback.
- [Atlassian — YAML templating](https://support.atlassian.com/bitbucket-cloud/docs/yaml-templating/): parse-time variables và giới hạn deployment/secured variables.
- [Atlassian — Track deployment status on pull requests](https://support.atlassian.com/bitbucket-cloud/docs/track-deployment-status-on-pull-requests/): trạng thái deployment theo commit/PR.
- [Atlassian — Integrate Pipelines with resource servers using OIDC](https://support.atlassian.com/bitbucket-cloud/docs/integrate-pipelines-with-resource-servers-using-oidc/): định danh step và cấu hình trust bên ngoài.



