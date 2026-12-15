# Quản lý biến theo workspace, repository và môi trường triển khai

> **Mô-đun:** `COLLABORATION_BITBUCKET` — học tổ chức cộng tác phát triển trên Bitbucket qua workspace, repository Git, phân quyền, branch, pull request và code review; ứng dụng merge checks, Bitbucket Pipelines, webhook, runner và biện pháp bảo mật để quản lý thay đổi mã và phát hành theo nhóm.  
> **Chương:** Pipeline nâng cao  
> **Phạm vi:** **Bitbucket Cloud Pipelines**, không áp dụng máy móc cho Bitbucket Data Center hoặc hệ thống CI/CD khác. Những URL, workspace, repository và giá trị cấu hình trong bài là ví dụ **giả định**; lệnh deploy chỉ thực hiện khi được nhóm cho phép và đã chuẩn bị script thực tế.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **default variables**, **workspace variables**, **repository variables**, **deployment variables**, biến nhập khi chạy pipeline và biến chia sẻ giữa các step.
2. Chọn đúng phạm vi của từng cấu hình để giảm trùng lặp, tránh lộ thông tin và không dùng nhầm credential môi trường production.
3. Giải thích thứ tự ưu tiên **pipeline > deployment > repository > workspace** theo tài liệu biến Bitbucket Cloud, cùng các trường hợp đặc biệt của output variables và biến shell.
4. Tạo/cập nhật biến từ giao diện có quyền, đánh dấu **Secured** cho secrets và hiểu giới hạn của việc masking.
5. Sử dụng từ `bitbucket-pipelines.yml` đúng cách: `$API_BASE_URL` là giá trị lúc chạy; `${{IMAGE_NAME}}` là YAML templating lúc parse cấu hình.
6. Gắn một `step` hoặc `stage` với **deployment environment** chính xác để nhận biến đúng môi trường và ghi nhận trên Deployments dashboard.
7. Thiết kế pipeline kiểm thử → staging → production có phân quyền, manual approval và phạm vi secrets tối thiểu.
8. Dùng output variables để chia sẻ **metadata không nhạy cảm** giữa các step, không truyền token bằng cơ chế này.
9. Chẩn đoán biến rỗng, sai thứ tự ưu tiên, lỗi quyền, masking, biến dùng sai môi trường và race trong parallel steps.
10. Xác minh cấu hình bằng thử nghiệm lab an toàn, có bằng chứng mà không in giá trị bí mật ra log.

## 1. Bức tranh tổng thể: biến trong Bitbucket Pipelines là gì?

Một **pipeline** gồm các step thực thi lệnh build, test và deploy. Những step này cần cấu hình khác nhau:

- Tên sản phẩm và lệnh chạy test có thể **giống ở nhiều repository**.
- Đường dẫn API hoặc image của một service có thể **riêng từng repository**.
- Endpoint, region, tài khoản cloud và token có thể **khác nhau giữa staging và production**.
- Commit SHA hoặc build number do Bitbucket **tạo tự động** mỗi lần chạy.
- Version build hay tên artifact có thể được **tính khi runtime** rồi chia sẻ sang step tiếp theo.

Thay vì commit các giá trị vào YAML, quản trị viên có thể khai báo **variables** trong workspace, repository và deployment environment. Pipelines cung cấp chúng như các **environment variables** cho script trong container/runner.

```mermaid
flowchart TD
    W["Workspace variables\nDùng chung cho các repo"] --> R["Repository variables\nGiá trị riêng từng repo"]
    R --> S["Build / Test step"]
    R --> E["Deployment environment\nstaging / production"]
    E --> D["Deployment step / stage"]
    V["Default variables\nBITBUCKET_COMMIT, ..."] --> S
    V --> D
    C["Custom pipeline input\n(nếu có)"] --> S
    C --> D
    S --> OUT["Output variables\nmetadata runtime không nhạy cảm"]
    OUT --> D
    D --> AUDIT["Deployments dashboard\ntrạng thái, môi trường"]
```

Đường nối trong sơ đồ minh họa **nguồn cấu hình**, không hàm ý rằng mọi step đều tự truy cập được deployment secrets. Biến của một môi trường chỉ được đưa vào step/stage gắn đúng environment và vượt các kiểm tra quyền có liên quan.

### Tại sao không ghi cứng vào YAML?

Ví dụ không nên làm:

```yaml
pipelines:
  branches:
    main:
      - step:
          script:
            - export PROD_PASSWORD=real-secret-value
            - ./deploy.sh
```

Một giá trị secret trong YAML đi vào **lịch sử Git**, có thể xuất hiện trong pull request, artifact, bản sao và các môi trường đọc source. Việc xóa dòng ở commit sau không thu hồi được secret; nếu đã bị lộ phải rotate/revoke theo quy trình.

Nên:

```yaml
pipelines:
  branches:
    main:
      - step:
          name: Deploy production
          deployment: production
          script:
            - test -n "$DEPLOY_TOKEN"
            - ./scripts/deploy.sh production
```

Trong ví dụ thứ hai, `DEPLOY_TOKEN` là biến **Secured** của deployment environment `production`; script chỉ tham chiếu biến, không khai báo giá trị. File `scripts/deploy.sh` là script do dự án tự tạo, không phải file Bitbucket tự sinh.

## 2. Bản đồ các loại biến và phạm vi

| Loại biến | Được định nghĩa ở đâu? | Phạm vi sử dụng | Người quản lý điển hình |
| --- | --- | --- | --- |
| **Default (built-in)** | Bitbucket tự cung cấp khi chạy | Các step phù hợp ngữ cảnh của pipeline | Bitbucket; không tự tạo |
| **Workspace** | Workspace settings → Pipelines → Workspace variables | Pipeline builds trong các repo của workspace | Workspace admin |
| **Repository** | Repository settings → Pipelines → Repository variables | Pipeline builds của **một** repo | Repository admin |
| **Deployment** | Repository settings → Pipelines → Deployments → environment | Step/stage được gắn đúng environment | Repository admin hoặc quyền quản trị phù hợp |
| **Pipeline/custom input** | Giá trị nhập khi khởi chạy custom pipeline hoặc cấu hình điều phối phù hợp | Lần chạy được kích hoạt | Người được phép khởi chạy |
| **Output (shared)** | Step ghi `KEY=value` vào file variable sharing và khai báo `output-variables` | **Các step tiếp theo** trong pipeline run | Step tạo metadata |
| **Shell-local** | Lệnh `export VAR=value` bên trong step | Quá trình shell và tiến trình con của **step đó** | Tác giả script |

**Đừng gộp bảy loại trên thành cùng một khái niệm.** Ví dụ `export RELEASE_TAG=...` trong step Build không tự làm `RELEASE_TAG` có mặt ở step Deploy vì các step chạy trong môi trường thực thi tách biệt. Nếu cần truyền metadata, phải dùng output variables hoặc artifact theo quy định.

### 2.1. Default variables thường dùng

| Biến | Ý nghĩa | Lưu ý |
| --- | --- | --- |
| `BITBUCKET_COMMIT` | Commit SHA kích hoạt build | Dùng truy vết build/artifact, không thay bằng branch name |
| `BITBUCKET_BUILD_NUMBER` | Số thứ tự build | Metadata, không dùng làm secret |
| `BITBUCKET_WORKSPACE` | Workspace hiện tại | Ưu tiên thay `BITBUCKET_REPO_OWNER` cũ đã deprecated |
| `BITBUCKET_REPO_SLUG` | Repository slug | Phù hợp tạo link API hoặc artifact path |
| `BITBUCKET_BRANCH` | Branch tương ứng khi có | Không có trong mọi loại run như tag |
| `BITBUCKET_TAG` | Tag nếu là tag pipeline | Kiểm tra tồn tại trước dùng |
| `BITBUCKET_PR_ID` | Pull request ID trong PR pipeline | Không nên mặc định có trong branch pipeline |
| `BITBUCKET_DEPLOYMENT_ENVIRONMENT` | Tên environment khi chạy deployment | Không có ở step thông thường |
| `BITBUCKET_PIPELINES_VARIABLES_PATH` | Đường dẫn file export output variables | Không ghi secrets vào file chia sẻ |

Ví dụ đọc **chỉ metadata không nhạy cảm**:

```bash
printf 'Repository: %s/%s\n' "$BITBUCKET_WORKSPACE" "$BITBUCKET_REPO_SLUG"
printf 'Commit: %s\n' "$BITBUCKET_COMMIT"
printf 'Build number: %s\n' "$BITBUCKET_BUILD_NUMBER"
```

Không dùng `printenv`/`env` không giới hạn trong logs pipeline, vì chúng có thể chứa secrets.

## 3. Workspace variables: cấu hình dùng chung

Workspace có nhiều repo, ví dụ:

```text
acme-engineering/
  checkout-api
  order-service
  catalog-service
```

Cả ba có thể dùng một **khóa cấu hình không nhạy cảm** như:

| Tên biến | Giá trị ví dụ | Lý do đặt workspace |
| --- | --- | --- |
| `ORG_NAME` | `CommercePlatform` | Dùng chung |
| `NODE_RUNTIME_CHANNEL` | `lts` | Chính sách runtime của nhóm |
| `ARTIFACT_NAMESPACE` | `commerce-services` | Quy ước tên artifact |
| `SECURITY_SCANNER_URL` | `https://scanner.example.org` | Endpoint dịch vụ chung nếu được phép |

Đây là dữ liệu **minh họa**. Biến runtime channel không tự thay `image:` trong YAML nếu không có YAML templating phù hợp và ảnh thực tế.

### 3.1. Tạo workspace variable trong UI

Người có quyền **workspace admin**:

1. Vào workspace Bitbucket Cloud thích hợp.
2. Mở **Workspace settings → Pipelines → Workspace variables**.
3. Chọn **Add variable** hoặc thao tác thêm biến tương đương.
4. Nhập tên, ví dụ `ORG_NAME` và giá trị thử `CommercePlatform`.
5. Nếu giá trị là credential, bật **Secured** trước khi lưu.
6. Lưu và kiểm tra biến xuất hiện trong danh sách.
7. Chạy pipeline **lab** để xác minh **biến có tồn tại** trong step phù hợp.

Các tên menu có thể thay đổi theo giao diện. Quyền tạo workspace variable không tự thuộc về mọi người có quyền push repo.

### 3.2. Khi nào không nên đặt workspace?

Nếu có `PROD_DEPLOY_TOKEN` cho **chỉ một ứng dụng**, đừng đặt rộng trong workspace chỉ để tiện dùng lại. Biến workspace có thể khả dụng cho builds của nhiều repository trong workspace, làm tăng vùng ảnh hưởng khi một repo hoặc cấu hình pipeline không được kiểm soát tốt. Ưu tiên secret riêng repository hoặc **deployment production**.

## 4. Repository variables: tùy biến một ứng dụng

Trong `checkout-api`, nhóm có thể đặt:

| Tên | Giá trị minh họa | Loại |
| --- | --- | --- |
| `SERVICE_NAME` | `checkout-api` | Không nhạy cảm |
| `API_BASE_URL` | `https://dev-api.example.org` | Không nhạy cảm nếu URL công khai được phép |
| `CONTAINER_REPOSITORY` | `checkout-api` | Không nhạy cảm |
| `INTEGRATION_API_TOKEN` | Giá trị do secret manager cung cấp | **Secured** |
| `ENABLE_EXPERIMENTAL_TESTS` | `false` | Không nhạy cảm |

### 4.1. Thao tác

1. Mở đúng repository Bitbucket Cloud.
2. Vào **Repository settings → Pipelines → Repository variables**.
3. Người có quyền repository admin chọn thêm biến mới.
4. Nhập tên hợp lệ và giá trị.
5. Chọn **Secured** cho secrets, rồi lưu.
6. Xác minh biến **ở đúng repo**, không nhầm project hoặc workspace có tên tương tự.
7. Trong pipeline lab, kiểm tra sự hiện diện của biến mà **không in giá trị secret**.

Repository variable ảnh hưởng **các build của repo** chứ không chỉ branch `main`. Không gắn production credential ở đây nếu mục tiêu là chỉ cho deployment production được sử dụng.

### 4.2. Quy tắc đặt tên

Theo Atlassian:

- Chỉ dùng chữ cái, chữ số và dấu gạch dưới `_`.
- **Phân biệt hoa/thường**: `API_BASE_URL` khác `api_base_url`.
- **Không bắt đầu bằng chữ số**.
- Giới hạn độ dài **giá trị** được tài liệu hóa là **120.000 ký tự**; không nên lạm dụng biến để chứa file/artifact lớn.
- Tránh tạo biến tên `PATH` vì có thể phá vỡ đường tìm lệnh trong step.

Nên dùng quy ước viết hoa với dấu gạch dưới: `API_BASE_URL`, `DEPLOY_TOKEN`, `SERVICE_NAME`. Tránh đặt trùng tên biến mặc định của Bitbucket hoặc tên hệ thống shell.

## 5. Deployment environments: phân tách test, staging và production

**Deployment variable** gắn với một environment thuộc **một repository**. Tên có thể giống nhau nhưng giá trị khác nhau.

Ví dụ nhóm tạo ba môi trường:

| Environment | `API_BASE_URL` | `DEPLOY_TOKEN` | Mức rủi ro |
| --- | --- | --- | --- |
| `test` | `https://test-api.example.org` | Secret của tài khoản test | Thấp hơn |
| `staging` | `https://staging-api.example.org` | Secret riêng staging | Trung bình |
| `production` | `https://api.example.org` | Secret riêng production | Cao nhất |

**Không bao giờ đặt chung một credential với toàn quyền trên cả ba môi trường** chỉ vì tên biến giống nhau. Tách account, role và token theo đúng phạm vi môi trường.

### 5.1. Tạo và quản trị trong Bitbucket

Người có quyền quản trị repository:

1. Mở repository → **Repository settings → Pipelines → Deployments**.
2. Chọn environment đang có hoặc **Add environment** nếu cần thêm.
3. Đặt environment name, ví dụ `staging`; tên phải **khớp chính xác** với trong YAML.
4. Tại cấu hình environment, thêm `API_BASE_URL` và `DEPLOY_TOKEN` tương ứng.
5. Đánh dấu **Secured** cho `DEPLOY_TOKEN`.
6. Với production, cấu hình **deployment permissions** (nhóm/người được phép, restrictions theo branch) nếu gói và quyền cho phép.
7. Kiểm tra thứ tự environment type và dashboard sau khi pipeline lab chạy.

Bitbucket Cloud cung cấp các loại môi trường **Test, Staging, Production** để tổ chức deployment. Khi một pipeline định nghĩa nhiều deployment steps, Atlassian yêu cầu thứ tự loại **test → staging → production**. Tên của environment có thể do tổ chức đặt, nhưng phải thuộc loại phù hợp.

### 5.2. Phạm vi biến của deployment step

Một step không gắn deployment:

```yaml
- step:
    name: Unit tests
    script:
      - npm test
```

không mặc nhiên có `DEPLOY_TOKEN` của staging/production. Để biến môi trường deployment được đưa vào step theo đúng phạm vi:

```yaml
- step:
    name: Deploy staging
    deployment: staging
    script:
      - test -n "$DEPLOY_TOKEN"
      - ./scripts/deploy.sh staging
```

`deployment: staging` phải trùng environment name trong Repository settings. Người đọc YAML cần hiểu: **tên branch “staging” không tự cấp deployment variables**. Cần khai báo `deployment:` (hoặc cấu hình environment/stage tương ứng được tài liệu hỗ trợ) và vượt kiểm tra quyền.

### 5.3. Deployment stage dùng cùng environment

Nếu một môi trường cần nhiều bước (deploy + smoke tests), có thể gắn `deployment: staging` ở cấp `stage`:

```yaml
- stage:
    name: Deploy and verify staging
    deployment: staging
    steps:
      - step:
          name: Deploy application
          script:
            - ./scripts/deploy.sh staging
      - step:
          name: Smoke tests
          script:
            - ./scripts/smoke-test.sh staging
```

Theo tài liệu Bitbucket Cloud, các step trong deployment stage cùng nhận deployment variables, có thể chia sẻ khóa môi trường và stage giúp giữ **deployment lock** trong quá trình thực hiện. Không gắn thêm `deployment: staging` vào từng step khi parent stage đã khai báo cùng thuộc tính.

### 5.4. Environment và deployment không hoàn toàn cùng mục đích

Các tài liệu Bitbucket Cloud mới cũng mô tả thuộc tính **`environment:`** cho step/stage để gắn environment (truy cập variables theo kiểm tra quyền) mà không nhất thiết coi đây là **một hoạt động deploy**.

- **`deployment: staging`**: sử dụng khi đang **phát hành/triển khai**, tích hợp Deployments dashboard.
- **`environment: staging`**: dùng cho công việc cần ngữ cảnh môi trường theo tài liệu phiên bản đang sử dụng (ví dụ kiểm tra staging); phải xem chính xác điều kiện runtime/permissions của tính năng.
- Không thay thế hai thuộc tính cho nhau chỉ vì cùng tên; kiểm tra Step/Stage options và loại environment thực tế.

## 6. Thứ tự ưu tiên khi biến trùng tên

Đây là điểm trọng tâm nhất của việc quản lý biến nhiều cấp.

Theo trang **[Variables and secrets](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/)** hiện hành của Atlassian, thứ tự ưu tiên của các cấp biến được mô tả:

```text
Pipeline > Deployment > Repository > Workspace
(cao hơn ghi đè thấp hơn, khi cùng tên và trong phạm vi áp dụng)
```

Cần phân biệt **thứ tự ưu tiên** và **khả năng truy cập**: một deployment variable có thể ưu tiên repository variable trong **step gắn đúng deployment**, nhưng **không có mặt trong step build thường**.

### 6.1. Ma trận giá trị mẫu

Giả sử đặt trùng tên `API_BASE_URL`:

| Cấp | Giá trị giả định |
| --- | --- |
| Workspace | `https://shared.example.org` |
| Repository `checkout-api` | `https://repo-dev.example.org` |
| Deployment `staging` | `https://staging.example.org` |
| Deployment `production` | `https://api.example.org` |

Kết quả mong đợi **khi không có pipeline-level override hoặc output variable trùng tên**:

| Step | Có gắn environment? | `API_BASE_URL` áp dụng |
| --- | --- | --- |
| Build `checkout-api` | Không | `https://repo-dev.example.org` |
| Unit test `checkout-api` | Không | `https://repo-dev.example.org` |
| Deploy staging | `deployment: staging` | `https://staging.example.org` |
| Smoke test trong stage staging | `stage.deployment: staging` | `https://staging.example.org` |
| Deploy production | `deployment: production` | `https://api.example.org` |
| Build của repo khác không override | Không | `https://shared.example.org` |

Các URL chỉ minh họa. **Không in credential trong bài thử precedence**. Để xem giá trị hiệu dụng, dùng một biến không nhạy cảm đã được tổ chức cho phép như `API_BASE_URL` hoặc kiểm tra hành vi bằng script chỉ xác nhận host đích thuộc allowlist, không dùng secret thật.

### 6.2. Pipeline-level variables có thể ưu tiên hơn deployment

Một số custom pipelines cho phép người được quyền khởi chạy **nhập biến lúc trigger**. Tài liệu biến mô tả cấp **Pipeline** ưu tiên trên **Deployment**.

Rủi ro: nếu pipeline cho nhập tùy ý `DEPLOY_TOKEN` hoặc `API_BASE_URL`, một người được phép bấm Run có thể thay giá trị mà team tưởng cố định trong environment. Vì vậy:

- Không dùng các **tên secrets production** làm biến nhập tùy ý.
- Chỉ cho nhập các metadata ít rủi ro như `RELEASE_LABEL`, `TEST_PROFILE` khi thực sự cần.
- Nếu dùng allowed values, thiết lập danh sách được phép và kiểm chứng lại ở script.
- Đối với production, xác thực đúng branch, commit SHA, environment và người phê duyệt **ngoài việc so biến**.
- Đừng coi thứ tự ưu tiên là cơ chế phân quyền; người có quyền chạy YAML và script cần được xem xét theo threat model.

### 6.3. Output variables có quy tắc đặc biệt

Tài liệu [Variable sharing](https://support.atlassian.com/bitbucket-cloud/docs/variable-sharing/) nêu output variables của step trước có thể **ghi đè** các biến workspace, repository, deployment và custom pipeline cùng tên trong các step sau.

Ví dụ nếu một step build vô tình xuất `API_BASE_URL=...` làm output, deploy step phía sau có thể nhận giá trị đó thay vì deployment setting. Đây là lý do nên đặt tên metadata riêng như `BUILD_VERSION`, `ARTIFACT_NAME` và **không** dùng output variable để truyền `DEPLOY_TOKEN`, `API_BASE_URL` hay khóa production.

### 6.4. Lệnh shell có thể thay giá trị trong chính step

Giả sử:

```bash
# Vị trí script bên trong step
export API_BASE_URL="https://temporary.example.org"
./scripts/run-test.sh
```

Giá trị `API_BASE_URL` dùng bởi `run-test.sh` là biến shell mới, dù Bitbucket đã inject một biến cùng tên. Đó là hành vi của môi trường shell **trong step**, không phải Bitbucket đã thay đổi variable trong Repository settings. Step tiếp theo không tự kế thừa `export` này.

**Khuyến nghị:** tránh `export` ghi đè cấu hình môi trường cốt lõi trong YAML; dùng biến tạm tên khác, ví dụ `TEST_TARGET_URL`, và xác minh rõ nguồn.

### 6.5. Cảnh báo khi có tài liệu không nhất quán

Một số bài hỗ trợ chuyên biệt/đời cũ có thể trình bày thứ tự ưu tiên khác. Khi gặp tài liệu mâu thuẫn, ưu tiên trang **Variables and secrets** và **Variable sharing** dành cho Bitbucket Cloud hiện hành, sau đó **kiểm chứng một biến không nhạy cảm trong repo lab**. Không áp dụng một tài liệu cũ về AWS credential precedence để suy luận thứ tự biến Bitbucket: AWS CLI có một hệ thứ tự ưu tiên riêng sau khi nhận environment variables.

## 7. Secured variables: che giá trị và giới hạn bảo vệ

Biến **Secured** là biến được đánh dấu để Bitbucket bảo vệ giá trị trong UI/logs và cung cấp cho build dưới dạng environment variable. Khi tạo biến:

1. Chọn đúng cấp (workspace/repository/deployment).
2. Nhập tên hợp lệ, ví dụ `DEPLOY_TOKEN`.
3. Chọn **Secured**.
4. Dán giá trị qua kênh được tổ chức cho phép.
5. Lưu; Bitbucket hiển thị biểu tượng ổ khóa.
6. Không kỳ vọng xem lại bản gốc của secured value: khi thay đổi phải **replace/rotate** theo cơ chế hệ thống.

### 7.1. Secured không đồng nghĩa không thể bị lộ

Atlassian mô tả masking giá trị Secured trong build logs, bao gồm các biến thể URL-encoded. Tuy nhiên, **masking không phải ranh giới chống lại mã pipeline độc hại**:

- Một script có thể chủ động gửi secret ra endpoint ngoài nếu người viết kiểm soát script.
- Mã có thể biến đổi dữ liệu trước khi in, khiến cơ chế masking không còn nhận diện chính xác.
- Secret có thể lọt qua artifacts, screenshot, crash dumps, process arguments hoặc công cụ bên thứ ba.
- Người có quyền sửa pipeline và kích hoạt step chứa secrets có thể có phạm vi ảnh hưởng lớn.
- Một chuỗi secret phổ biến có thể bị mask ở các chỗ không liên quan, làm log khó đọc.

Vì vậy phải **kết hợp secured variables với branch restrictions, PR review, merge checks, deployment permissions, quyền runner và quyền cloud**. Không chỉ bật Secured rồi cho mọi nhánh chạy deployment production.

### 7.2. Những điều tuyệt đối tránh

```bash
# KHÔNG làm trong pipeline có secrets:
# env
# printenv
# set -x
# echo "$DEPLOY_TOKEN"
# curl "https://debug.example.org/?token=$DEPLOY_TOKEN"
```

Khi cần chẩn đoán:

```bash
# Kiểm tra sự hiện diện, không in giá trị.
if [ -z "$DEPLOY_TOKEN" ]; then
  echo "Missing DEPLOY_TOKEN" >&2
  exit 1
fi
echo "Deployment credential is configured (value hidden)."
```

Đoạn trên không chứng minh token **đúng quyền hay chưa hết hạn**; cần kiểm tra qua API đích theo phương pháp an toàn, không ghi token ra log.

### 7.3. Có nên dùng workspace-level secret?

Chỉ nên nếu **nhiều repo thật sự phải dùng cùng dịch vụ/quyền** và tổ chức đã đánh giá hậu quả nếu một repo bị xâm phạm. Không nên dùng chung **một production credential** trên mọi repository chỉ vì cấu hình workspace đơn giản hơn.

### 7.4. Vòng đời secret

| Sự kiện | Việc cần làm |
| --- | --- |
| Tạo credential | Quyền tối thiểu, owner, hạn dùng và nơi lưu |
| Đưa vào Pipelines | Chọn scope hẹp, đánh dấu Secured, không hard-code |
| Sửa endpoint/role | Kiểm tra môi trường đúng, test theo chính sách |
| Đổi người/nhà cung cấp | Rotate/revoke credential cũ |
| Nghi bị lộ | Incident response, rotate ngay, kiểm tra logs/artifacts |
| Xóa environment/repo | Thu hồi credential ngoài Bitbucket, không chỉ xóa biến |
| Audit định kỳ | Xác nhận owner, phạm vi, quyền deploy, hạn token |

## 8. bitbucket-pipelines.yml: build, staging và production

Ví dụ dưới đây minh họa luồng **Build → Staging → Production** với variables ở các cấp. Các scripts `scripts/deploy.sh` và `scripts/smoke-test.sh` là **giả định do repository chuẩn bị**, không phải lệnh có sẵn trong Bitbucket. Chỉ dùng để thiết kế/test trong repo lab được cho phép.

### 8.1. Biến được cấu hình bên ngoài YAML

| Scope | Tên biến | Nội dung |
| --- | --- | --- |
| Workspace | `ORG_NAME` | `CommercePlatform` |
| Repository | `SERVICE_NAME` | `checkout-api` |
| Repository | `API_BASE_URL` | `https://repo-dev.example.org` |
| Staging | `API_BASE_URL` | `https://staging.example.org` |
| Staging | `DEPLOY_TOKEN` | Secret **staging**, Secured |
| Production | `API_BASE_URL` | `https://api.example.org` |
| Production | `DEPLOY_TOKEN` | Secret **production**, Secured |

### 8.2. YAML đề xuất

```yaml
image: node:22

pipelines:
  pull-requests:
    "**":
      - step:
          name: Validate PR (no deployment secrets)
          script:
            - npm ci
            - npm test

  branches:
    main:
      - step:
          name: Build and test
          script:
            - npm ci
            - npm test
            - npm run build
          artifacts:
            - dist/**

      - step:
          name: Deploy staging
          deployment: staging
          script:
            - test -n "$API_BASE_URL"
            - test -n "$DEPLOY_TOKEN"
            - ./scripts/deploy.sh staging

      - step:
          name: Verify staging
          script:
            - ./scripts/smoke-test.sh staging

      - step:
          name: Deploy production (manual)
          deployment: production
          trigger: manual
          script:
            - test -n "$API_BASE_URL"
            - test -n "$DEPLOY_TOKEN"
            - ./scripts/deploy.sh production
```

**Điểm cần chú ý:** step `Verify staging` trong ví dụ **không** có `deployment: staging`; nếu `smoke-test.sh` cần `API_BASE_URL` staging hoặc token staging, nó **không tự nhận** deployment variables của step trước. Có hai lựa chọn:

- Cho smoke test nhận URL từ artifact/metadata **không nhạy cảm** đã xác minh, hoặc cấu hình rõ `TEST_TARGET_URL`.
- Đưa **Deploy staging + Verify staging** vào **một deployment stage** gắn `deployment: staging` để cả hai cùng có deployment variables.

Không tùy tiện gắn `deployment: staging` cho hai bước độc lập nếu điều đó tạo hai deployment records không mong muốn; hãy dùng stage khi cần một lần triển khai nhiều bước.

### 8.3. Phiên bản staging sử dụng deployment stage

```yaml
pipelines:
  branches:
    main:
      - step:
          name: Build and test
          script:
            - npm ci
            - npm test

      - stage:
          name: Deploy and check staging
          deployment: staging
          steps:
            - step:
                name: Deploy
                script:
                  - test -n "$DEPLOY_TOKEN"
                  - ./scripts/deploy.sh staging
            - step:
                name: Smoke test
                script:
                  - ./scripts/smoke-test.sh staging

      - step:
          name: Deploy production
          deployment: production
          trigger: manual
          script:
            - test -n "$DEPLOY_TOKEN"
            - ./scripts/deploy.sh production
```

Đây là skeleton minh họa, không thể deploy một dự án thật nếu thiếu scripts, credentials, dependency và policy. Nó tuân thủ thứ tự loại môi trường **staging trước production**.

### 8.4. Manual trigger và quyền production

`trigger: manual` yêu cầu người dùng bấm chạy bước khi đến lượt. **Nó không thay thế deployment permissions**. Với Bitbucket Cloud **Premium**, có thể giới hạn người/nhóm hoặc branch được phép deploy environment. Nếu tổ chức không có tính năng hạn chế này, cần thiết kế thêm kiểm soát bên ngoài như role cloud tối thiểu, phê duyệt release, branch restrictions và policy phù hợp.

**Không coi điều kiện `branch: main` một mình là hàng rào bảo vệ secrets** nếu người có quyền sửa YAML/trigger pipeline có thể thay đổi luồng. Bảo vệ cả code, review, quyền chạy, environment và credential cloud.

## 9. Biến thời gian thực và YAML templating là hai cơ chế khác nhau

Có hai thời điểm sử dụng biến trong Bitbucket Pipelines:

| Cách tham chiếu | Khi nào xử lý? | Dùng được với gì? |
| --- | --- | --- |
| `$VAR`, `${VAR}` | **Runtime** trong shell/container | Các environment variables thực có ở step |
| `${{VAR}}` | **Parse-time** của Pipelines YAML | Một số workspace/repo variables **non-secured**, built-ins được hỗ trợ |

### 9.1. Runtime shell expansion

```yaml
pipelines:
  default:
    - step:
        script:
          - test -n "$SERVICE_NAME"
          - printf 'Build number is %s\n' "$BITBUCKET_BUILD_NUMBER"
```

Shell đọc giá trị lúc step chạy. Nếu `SERVICE_NAME` không tồn tại hoặc rỗng, `test -n` thất bại; pipeline nên dừng có thông báo đủ rõ.

### 9.2. YAML templating parse-time

Giả sử repository có **non-secured** variable `IMAGE_NAME=node:22`:

```yaml
image: ${{IMAGE_NAME}}

pipelines:
  default:
    - step:
        name: Build for ${{SERVICE_NAME}}
        script:
          - npm ci
          - npm test
```

`${{IMAGE_NAME}}` được thay **trước khi step chạy**, dùng được cho một số thuộc tính YAML như image, name, cache paths, deployment/environment name hoặc script khi tính năng hỗ trợ. Nhưng:

- **Secured variables không thể dùng trong YAML templating**.
- **Deployment variables không khả dụng ở thời điểm parse YAML**.
- **Output variables sinh ở runtime không khả dụng tại parse-time**.
- Không dùng template `${{DEPLOY_TOKEN}}` cho secret.
- Việc thay giá trị parse-time khác với đọc `$DEPLOY_TOKEN` từ shell trong step đã được cấp quyền.

**Hãy xác minh [YAML templating](https://support.atlassian.com/bitbucket-cloud/docs/yaml-templating/) khi dùng các trường YAML cụ thể.** Không nhầm với YAML anchors `&name` và `*name`: anchors là cơ chế tái sử dụng cấu trúc YAML, không lấy giá trị từ Variables settings.

### 9.3. Lỗi thường gặp

| Viết | Điều xảy ra |
| --- | --- |
| `image: ${{IMAGE_NAME}}` với IMAGE_NAME non-secured | Parser có thể thay giá trị trước khi chạy |
| `image: $IMAGE_NAME` | Không mặc nhiên được shell expansion vì image là field YAML, không phải script |
| `script: - ./deploy.sh $DEPLOY_TOKEN` | Shell truyền secret như tham số tiến trình, có thể lộ; nên dùng env của subprocess |
| `script: - ./deploy.sh ${{DEPLOY_TOKEN}}` | Không hỗ trợ secured templating; rủi ro lộ nếu cố hard-code |
| `deployment: ${{DEPLOY_ENV}}` | Chỉ dùng khi `DEPLOY_ENV` có nguồn parse-time hợp lệ và environment name tồn tại |
| `echo $SERVICE_NAME` | Có thể an toàn với non-secret, nhưng cần kiểm soát log |

## 10. Chia sẻ metadata giữa các step bằng output variables

Một `export` trong step A không tự xuất hiện ở step B. Bitbucket Cloud hỗ trợ **variable sharing**:

1. Step A ghi `KEY=VALUE` vào file có path trong `BITBUCKET_PIPELINES_VARIABLES_PATH`.
2. Step A liệt kê tên KEY trong `output-variables`.
3. Các **step bắt đầu sau khi A hoàn tất** nhận KEY như environment variable.

### 10.1. Ví dụ truyền phiên bản build không nhạy cảm

```yaml
pipelines:
  default:
    - step:
        name: Compute build version
        script:
          - export BUILD_VERSION="0.1.$BITBUCKET_BUILD_NUMBER"
          - printf 'BUILD_VERSION=%s\n' "$BUILD_VERSION" >> "$BITBUCKET_PIPELINES_VARIABLES_PATH"
        output-variables:
          - BUILD_VERSION

    - step:
        name: Use build version
        script:
          - test -n "$BUILD_VERSION"
          - printf 'Version %s\n' "$BUILD_VERSION"
```

`BUILD_VERSION` là metadata không nhạy cảm. Không dùng cách này để truyền token hay password, vì output variable values có thể xuất hiện trong log hoặc dữ liệu của hệ thống pipeline và **không có cùng chính sách bảo vệ như Secured variables**.

### 10.2. Giới hạn

Theo [Variable sharing](https://support.atlassian.com/bitbucket-cloud/docs/variable-sharing/):

- Tối đa **50 output variables cho một pipeline run**.
- Tổng kích thước output variables tối đa **100 KB**.
- Tên output variable theo quy tắc chữ/số/gạch dưới, không bắt đầu bằng chữ số.
- Output của step A chỉ khả dụng **sau khi step A hoàn tất**.
- Trong `parallel`, đừng kỳ vọng step B đọc output của step C chạy **đồng thời**.
- Output không tự truyền sang **child pipeline**; cần khai báo `input-variables` khi tài liệu child pipeline hỗ trợ.
- Output variable của step sau có thể ghi đè các biến có cùng tên từ cấp khác.

### 10.3. Không dùng output variable để vượt ranh giới production

Ví dụ sai:

```yaml
- step:
    name: Build untrusted branch
    script:
      - echo "DEPLOY_TOKEN=something" >> "$BITBUCKET_PIPELINES_VARIABLES_PATH"
    output-variables:
      - DEPLOY_TOKEN
```

Trong một pipeline có deployment step phía sau, tên `DEPLOY_TOKEN` xung đột với credential thật, có thể làm thay đổi giá trị hiệu dụng và gây sai hành vi. Hãy đặt tên output variables theo miền metadata như `BUILD_VERSION`, `IMAGE_DIGEST`, `ARTIFACT_NAME`.

**Tách secrets và metadata:** secret không đi qua output variables, console logs, artifact hoặc biến nhập không kiểm soát. Nếu cần truyền giá trị nhạy cảm giữa steps, thiết kế lại luồng dùng secret store/identity federation để mỗi step tự nhận quyền tối thiểu theo environment.

## 11. OIDC và secret manager: giảm phụ thuộc credential tĩnh

Với cloud deployments, một lựa chọn nâng cao là **OpenID Connect (OIDC)** giữa Bitbucket Pipelines và resource server (AWS/GCP/Azure/Vault hoặc nhà cung cấp tương thích). Thay vì lưu access key dài hạn trong repository/workspace:

1. Tạo trust relationship ở cloud identity provider.
2. Hạn chế trust theo workspace/repository/environment và các claims được hỗ trợ.
3. Cấu hình step Pipelines hỗ trợ **`oidc: true`**.
4. Step dùng `BITBUCKET_STEP_OIDC_TOKEN` để đổi lấy **temporary credentials** theo quyền đã cấp.
5. Không in token, không đưa vào artifact; credential hết hạn tự nhiên và có thể thu hồi qua policy.

```yaml
pipelines:
  branches:
    main:
      - step:
          name: Check release input
          script:
            - test -n "$BITBUCKET_COMMIT"
      - step:
          name: Assume cloud role (outline)
          deployment: production
          trigger: manual
          oidc: true
          script:
            - test -n "$BITBUCKET_STEP_OIDC_TOKEN"
            - echo "OIDC token available; configure your cloud-specific role exchange."
```

Ví dụ **không thực hiện deploy hoặc đổi role**; tổ chức phải cấu hình identity provider và lệnh cloud cụ thể theo tài liệu chính thức. Không in `BITBUCKET_STEP_OIDC_TOKEN` và không tin rằng `oidc: true` tự cấp quyền cloud khi chưa có trust policy.

Trong branch pipeline, `trigger: manual` **không được đặt ở step đầu tiên**; vì vậy ví dụ có một bước kiểm tra metadata trước bước production thủ công. Nếu muốn toàn bộ pipeline chỉ chạy theo yêu cầu, dùng `pipelines: custom:` theo hướng dẫn của Atlassian.

OIDC giảm rủi ro token tĩnh nhưng không thay thế quyền deploy và PR/code review. Một step độc hại với OIDC token hợp lệ vẫn có thể yêu cầu quyền đúng với trust policy đã cấp, nên **policy cloud** phải hạn chế đúng repository/environment và action.

Tài liệu: [Integrate Pipelines with resource servers using OIDC](https://support.atlassian.com/bitbucket-cloud/docs/integrate-pipelines-with-resource-servers-using-oidc/).

## 12. Phân quyền và chính sách vận hành theo môi trường

Một variable không tự bảo vệ được chính nó khi script dùng variable có thể bị sửa tùy ý. Hãy xem **ba vòng kiểm soát**:

1. **Ai có thể sửa cấu hình?** Quyền workspace admin, repository admin, quyền sửa `bitbucket-pipelines.yml`.
2. **Ai có thể chạy step?** Branch trigger, custom/manual trigger, deployment permissions và policy tương ứng.
3. **Step được cấp gì?** Variables scope, cloud IAM role, runner access, network routes và secret store.

### 12.1. Ma trận trách nhiệm đề xuất

| Công việc | Người phụ trách | Kiểm soát cần có |
| --- | --- | --- |
| Đặt workspace variables | Workspace admin | Chỉ giá trị thật sự cần trên nhiều repo |
| Đặt repository variables | Repository admin | Review phạm vi, đặt tên, ghi owner |
| Đặt staging variables | Repo/deployment admin | Token staging riêng, Secured |
| Đặt production variables | Repo/deployment admin được ủy quyền | Token production riêng, quyền tối thiểu |
| Sửa YAML pipeline | Developer có quyền push qua nhánh và PR | Code review, branch restrictions |
| Merge YAML vào main | Maintainer/reviewer theo chính sách | Merge checks, build status hiện hành |
| Bấm deploy production | Người/nhóm được phép | Manual approval và deployment permissions nếu có |
| Đọc logs/artifacts | Nhóm vận hành được cấp quyền | Không ghi secrets, retention hợp lý |
| Rotate credential | Chủ tích hợp + security/SRE | Thu hồi token cũ, kiểm chứng dịch vụ |

### 12.2. Deployment permissions theo gói

Tài liệu Atlassian nêu **custom deployment permissions** chỉ có trên **Premium**. Khi cấu hình cho environment production, người quản trị có thể giới hạn người/nhóm và branch được phép. Một số chính sách có thể khiến pipeline tự động bị **tạm dừng chờ người đủ quyền** thay vì chạy ngay.

Nếu môi trường của bạn không có Premium hoặc quyền sử dụng tính năng này, **không** tuyên bố rằng ghi `trigger: manual` đã tạo kiểm soát tương đương. Cần đánh giá biện pháp thay thế: branch permissions, protected release process, role cloud tách biệt, approval bên ngoài và nguyên tắc least privilege.

### 12.3. Pull request và mã chưa tin cậy

- PR có thể chứa thay đổi `bitbucket-pipelines.yml` hoặc script build.
- Không chạy step có production secrets từ branch/PR do nguồn chưa tin cậy có thể tùy ý sửa script.
- Với fork/external contributions, đánh giá riêng khả năng được cấp secrets và runner access theo chính sách.
- Không cho job test quyền ghi production chỉ vì muốn chạy end-to-end tests.
- Không coi chữ “Secured” trong UI là sandbox chống exfiltration.
- Production deploy nên phát hành **artifact đã kiểm thử** chứ không build lại tùy ý từ một nhánh lạ.

### 12.4. Runner tự quản lý và ranh giới mạng

Self-hosted runner có thể truy cập network/private services mà runner mặc định không thấy. Vì vậy:

- Gắn runner vào repo/workspace đúng quyền; không chạy code chưa tin cậy trên runner có mạng/secret production.
- Tách runner pool theo độ nhạy môi trường nếu cần.
- Dọn workspace, temporary files, Docker credentials và logs giữa jobs theo hướng dẫn runner.
- Hạn chế egress và quyền dịch vụ; áp dụng kiểm soát bảo mật hệ điều hành.
- Không tưởng rằng environment variable Secured tự xóa mọi artifact do script tạo ra.

## 13. Bảng khắc phục sự cố quản lý biến

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| `$API_BASE_URL` rỗng trong build step | Chưa khai báo workspace/repository hoặc sai tên | Kiểm tra đúng Settings và case |
| Biến có trong UI nhưng container không nhận | Pipeline dùng sai repo, step, branch hoặc không restart run | Kiểm tra nơi tạo và build mới |
| Repository variable không có tác dụng | Trùng tên với pipeline/deployment/output | Đối chiếu precedence và source của biến |
| Workspace variable bị ghi đè | Repo có biến cùng tên | Xem repository settings, thử biến không nhạy cảm |
| Staging nhận URL dev | Step không gắn `deployment: staging` | Gắn đúng môi trường hoặc stage |
| Production nhận URL staging | Environment name trong YAML sai hoặc biến được copy nhầm | Kiểm tra tên và quyền, stop deploy |
| Token production xuất hiện ở test step | Đặt secret quá rộng ở workspace/repo hoặc YAML dùng sai scope | Chuyển token về production environment, rotate nếu cần |
| `$DEPLOY_TOKEN` không hiện trong UI sau lưu | Đã đánh dấu Secured | Đây là hành vi bảo vệ, replace khi cần |
| Build logs che giá trị nhưng secret vẫn bị lộ ở artifact | Script ghi secret ra file/artifact | Thu hồi/rotate, ngừng export và điều tra |
| Không chạy được lệnh cơ bản | Đặt biến tên `PATH` | Đổi tên, khôi phục PATH |
| Biến tên `1_API_URL` bị từ chối | Tên bắt đầu bằng số | Đổi thành `API_URL_1` |
| `api_base_url` không đọc được như `API_BASE_URL` | Phân biệt hoa/thường | Chuẩn hóa tên |
| `image: ${{IMAGE_NAME}}` không được thay | Biến không có ở parse time hoặc là Secured/deployment | Đưa image name non-secret vào repo/workspace |
| `${{DEPLOY_TOKEN}}` không thay | Secured không hỗ trợ YAML templating | Dùng `$DEPLOY_TOKEN` trong runtime step có quyền |
| Staging variable chỉ xuất hiện ở Deploy nhưng không có ở Smoke Test | Smoke test ở step thường bên ngoài deployment | Dùng deployment stage hoặc metadata phù hợp |
| Không thể bấm deploy production | Deployment permissions, branch restriction hoặc người chạy không hợp lệ | Admin kiểm tra policy, không bỏ qua bằng nhánh lạ |
| Deployment step “paused” | Đang có deployment khác giữ môi trường | Xem dashboard, hoàn tất/rerun theo chính sách |
| `output-variables` không có trong step sau | Chưa ghi đúng file hoặc tên không nằm trong danh sách | Kiểm tra `BITBUCKET_PIPELINES_VARIABLES_PATH` và khai báo |
| Biến output không có ở parallel sibling | Hai step chạy đồng thời | Đặt consumer sau parallel block |
| Chia sẻ output sang child pipeline thất bại | Output không tự được truyền | Dùng `input-variables` phù hợp |
| Output variable ghi đè config production | Trùng tên output với deployment variable | Đổi tên output chỉ chứa metadata |
| Quá nhiều output variables | Vượt 50 hoặc tổng 100 KB | Giảm số lượng, dùng artifact phù hợp cho dữ liệu không bí mật |
| Có OIDC token nhưng cloud báo AccessDenied | Trust policy sai, role/audience/claims sai | Kiểm tra OIDC integration và IAM |
| Token bị 401/403 ở cloud | Hết hạn, không đúng region/role/permission | Kiểm tra identity và quyền, không in token |
| Deploy dùng credentials cũ sau rotate | Secret manager/Bitbucket chưa đồng bộ hoặc run cũ | Kiểm tra thời điểm run, quay vòng theo quy trình |
| Pipeline YAML lỗi parse | Thụt lề sai, stage/step đặt sai cấp, tên environment không tồn tại | Dùng validator và tài liệu config reference |
| Biến thường xuyên bị “thay đổi ngẫu nhiên” | Quản trị nhiều cấp chưa có owner rõ | Ghi catalog và review names/precedence |
| PR branch có thể chạy deploy prod | Quy tắc quyền hoặc trigger chưa kiểm soát | Chặn đường deploy, xem xét credential đã lộ, bổ sung permissions |

### Quy trình debug không tiết lộ secrets

1. Chọn **repo lab** có quyền hợp lệ; không dùng production credential.
2. Kiểm tra biến đã được tạo đúng **workspace/repository/environment**.
3. Kiểm tra **tên và chữ hoa/thường** trong YAML, không trông vào alias.
4. Xem step có `deployment:` hoặc stage phù hợp không.
5. Kiểm tra trùng tên theo precedence, kể cả output variables của step trước.
6. Kiểm tra biến có tồn tại bằng `test -n "$VAR"`, **không in value secret**.
7. Với biến non-secret được phép xem, so giá trị hiệu dụng với ma trận dự kiến.
8. Đối chiếu log CI, deployment permissions và environment dashboard.
9. Nếu credential có dấu hiệu bị lộ, **rotate/revoke trước**, điều tra sau theo incident policy.
10. Sau khi sửa, tạo pipeline run mới, kiểm chứng trên **commit hiện hành**.

## 14. Tình huống thực tế: ba dịch vụ, ba môi trường

Nhóm Commerce có ba repo: `checkout-api`, `order-service`, `catalog-service`. Cần build/test trên PR, deploy staging khi merge vào main và deploy production sau phê duyệt.

### 14.1. Phân chia biến

| Cấp | Biến | Giá trị/lý do |
| --- | --- | --- |
| Workspace | `ORG_NAME` | `CommercePlatform`, dùng chung |
| Workspace | `NODE_RUNTIME_CHANNEL` | `lts`, policy chung nếu có |
| Repository checkout-api | `SERVICE_NAME` | `checkout-api` |
| Repository checkout-api | `IMAGE_REPOSITORY` | `checkout-api` |
| Repository order-service | `SERVICE_NAME` | `order-service` |
| Repository catalog-service | `SERVICE_NAME` | `catalog-service` |
| Checkout staging | `API_BASE_URL` | `https://staging-api.example.org` |
| Checkout staging | `DEPLOY_TOKEN` | Secret riêng staging |
| Checkout production | `API_BASE_URL` | `https://api.example.org` |
| Checkout production | `DEPLOY_TOKEN` | Secret riêng production |
| Repository checkout-api | `API_BASE_URL` | `https://dev-api.example.org` cho build/test |

Đây là cách phân phạm vi **đề xuất**, không phải Bitbucket tự tạo biến. Các môi trường production của từng repo cần account/role riêng hoặc policy đủ hẹp để không có một credential vô tình mở quyền cho toàn bộ dịch vụ.

### 14.2. Luồng một thay đổi COM-142

```mermaid
flowchart TD
    PR["PR COM-142 (không có prod token)"] --> TEST["Build + unit tests\nrepo/workspace variables"]
    TEST --> MERGE["Merge vào main theo merge checks"]
    MERGE --> STAGE["Deployment: staging\nAPI_BASE_URL staging + token staging"]
    STAGE --> VERIFY["Smoke tests, QA"]
    VERIFY --> APPROVE{"Đã đủ quyền và được duyệt?"}
    APPROVE -- "Không" --> HOLD["Giữ release, không lộ prod credentials"]
    APPROVE -- "Có" --> PROD["Manual deployment: production\nprod endpoint + prod token"]
    PROD --> MONITOR["Dashboard/monitoring/rollback"]
```

**Ranh giới quan trọng:** deploy staging và production không chỉ khác tên biến mà còn khác **credential, role, quyền thao tác và quy trình duyệt**. Nếu staging test thất bại, không khởi chạy production chỉ vì nút manual còn xuất hiện.

### 14.3. Kiểm tra precedence bằng biến giả

Trong lab (không có secret thật), cố ý đặt `API_BASE_URL` cùng tên ở ba cấp:

1. Workspace → `https://shared.example.org`.
2. Repository → `https://dev-api.example.org`.
3. Deployment staging → `https://staging-api.example.org`.

Chạy:
- Step Build không deployment: giá trị mong đợi từ repository.
- Step Deploy staging: giá trị mong đợi từ staging.
- Step Deploy production với biến production riêng: giá trị mong đợi từ production.

Ghi kết quả **chỉ với URL giả/non-secret**, không quay clip/log production token. Sau thử nghiệm, xóa biến lab không dùng nữa.

### 14.4. Lỗi thường gặp trong kịch bản

Nếu author thêm `export API_BASE_URL=...` trong script Build rồi kỳ vọng Deploy production dùng giá trị đó, giả định **sai** vì các step riêng biệt. Nếu Build dùng output variable cùng tên, rủi ro còn lớn hơn: output có thể ghi đè deployment variable. Hãy chỉ truyền `BUILD_VERSION` hoặc digest artifact, không truyền endpoint và secret đích.

## 15. Thay đổi, rotate và rollback cấu hình biến

### 15.1. Quy trình thay biến non-secret

1. Ghi rõ lý do, owner và phạm vi thay đổi.
2. Kiểm tra liệu cùng tên biến có tồn tại ở cấp khác không.
3. Thử thay đổi ở môi trường test/staging trước.
4. Chạy build/smoke test có logging an toàn.
5. Phê duyệt theo policy rồi thay production nếu cần.
6. Ghi thời điểm, build/commit xác minh và kế hoạch quay lại giá trị cũ.

Nếu giá trị dùng parse-time `${{VAR}}`, thay repository variable có thể ảnh hưởng **lần chạy pipeline sau** khi YAML được parse lại; không kỳ vọng retroactively thay các run đã khởi chạy.

### 15.2. Quy trình rotate secret

1. Tạo credential mới ở hệ thống đích với **quyền tối thiểu**.
2. Thử credential mới ở môi trường lab/staging nếu cùng loại tích hợp.
3. Thay `Secured variable` đúng scope (production riêng).
4. Chạy một deployment/health check đã được phép, không in token.
5. Thu hồi credential cũ sau khi xác nhận cutover theo policy.
6. Kiểm tra các run cũ, artifacts, logs và trường hợp bị hard-code.
7. Ghi owner, lý do, thời gian rotate và lịch rotate tiếp.

**Đừng chỉ xóa biến khỏi Bitbucket** rồi cho rằng credential ở nhà cung cấp cloud đã bị thu hồi. Quyền thực của token nằm tại resource server/cloud provider.

### 15.3. Khi cần rollback production

Rollback là một **quy trình phát hành**, không nhất thiết là đổi biến về giá trị cũ. Cần kiểm tra:

- Artifact hoặc commit nào đang chạy trên production?
- Biến production hiện trỏ tới region, cluster, service account nào?
- Có thay đổi schema DB/data không thể rollback chỉ bằng deploy code cũ không?
- Ai có quyền khôi phục, và có môi trường staging để kiểm tra không?
- Có cần rotate lại token hoặc phục hồi trust policy không?

Không dùng `git push --force` hoặc tự thay biến production trong tình huống khẩn cấp nếu quy trình incident chưa cho phép.

## 16. Bài thực hành có hướng dẫn

**Chỉ dùng Bitbucket Cloud workspace/repository thử nghiệm.** Không tạo credential cloud thật hoặc sửa environment production của tổ chức khi không có quyền.

### 16.1. Chuẩn bị

- Workspace lab: `acme-lab`.
- Repository lab: `checkout-api-training`.
- Có quyền admin phù hợp để tạo workspace/repository/deployment variables hoặc có người quản trị hỗ trợ.
- Pipeline lab đã bật và có `bitbucket-pipelines.yml`.
- Tạo ít nhất hai môi trường `staging` và `production` trong lab; không dùng hạ tầng production.
- Dùng các placeholder và giá trị **không nhạy cảm** để thử precedence.
- Nếu không có quyền tạo biến tại workspace, ghi mô hình trên giấy và thực hành được phần repository/deployment mà không tự xin quyền rộng.

### 16.2. Nhiệm vụ A — Phân loại và đặt biến

1. Tạo workspace variable `ORG_NAME=CommerceLab`.
2. Tạo repository variable `SERVICE_NAME=checkout-api-training`.
3. Tạo repository variable `API_BASE_URL=https://repo-dev.example.org`.
4. Tạo deployment `staging` với `API_BASE_URL=https://staging.example.org`.
5. Tạo deployment `production` với `API_BASE_URL=https://prod.example.org`.
6. Nếu lab cho phép, tạo biến `LAB_SECRET` ở staging/production, đánh dấu **Secured**; giá trị phải là token giả/thử nghiệm và **không in ra log**.
7. Ghi vào bảng biến cấp nào đè biến nào và người có quyền sửa cấp đó.

### 16.3. Nhiệm vụ B — Kiểm chứng precedence

Tạo pipeline chỉ đọc **biến không nhạy cảm**:

```yaml
pipelines:
  custom:
    inspect-variable-scopes:
      - step:
          name: Repository-scope test
          script:
            - printf 'Repository URL = %s\n' "$API_BASE_URL"
      - step:
          name: Staging-scope test
          deployment: staging
          script:
            - printf 'Staging URL = %s\n' "$API_BASE_URL"
      - step:
          name: Production-scope test (lab only)
          deployment: production
          trigger: manual
          script:
            - printf 'Production LAB URL = %s\n' "$API_BASE_URL"
```

**Chỉ in URL giả công khai trong lab.** Không thay `API_BASE_URL` bằng `DEPLOY_TOKEN` để in. Nếu đã cấu hình deployment permissions, kiểm tra người bấm manual step có quyền và ghi nhận kết quả. Không chạy ví dụ này trên môi trường thật có endpoint hoặc tài khoản nhạy cảm.

### 16.4. Nhiệm vụ C — Output variables

1. Ở step A, tính `BUILD_VERSION` từ `BITBUCKET_BUILD_NUMBER`.
2. Viết `BUILD_VERSION=...` vào `BITBUCKET_PIPELINES_VARIABLES_PATH`.
3. Khai báo `output-variables: [BUILD_VERSION]` ở step A.
4. Đọc `BUILD_VERSION` tại step B sau A và quan sát kết quả.
5. Thử đặt step B trong cùng parallel block với step A, giải thích tại sao không nên phụ thuộc vào giá trị.
6. Không dùng secrets làm output variables; xác minh chỉ metadata không nhạy cảm được truyền.

### 16.5. Nhiệm vụ D — Templating và bảo mật

1. Tạo repository variable **non-secured** `IMAGE_NAME=node:22` và thử `image: ${{IMAGE_NAME}}`.
2. Giải thích vì sao `${{LAB_SECRET}}` không được thay nếu LAB_SECRET là Secured.
3. So sánh `$API_BASE_URL` trong script và `${{API_BASE_URL}}` trong YAML.
4. Kiểm tra logs khi `LAB_SECRET` được cấu hình: chỉ xác minh **sự tồn tại** bằng `test -n`; không in giá trị.
5. Nếu có quyền đọc policy, xác định ai được sửa production variables và ai được kích hoạt production deployment.
6. Mô tả cách khắc phục nếu Build step nhận production credential không mong muốn.

### 16.6. Tiêu chí hoàn thành

| Tiêu chí | Bằng chứng |
| --- | --- |
| Phân biệt scope | Workspace/repository/deployment đúng mục đích |
| Đặt tên đúng | Không số đầu, phân biệt hoa/thường, tránh `PATH` |
| Precedence | Có bảng kết quả lab với non-secret |
| Deployment | YAML gắn `deployment: staging`/`production` đúng |
| Biến Secured | Có dấu khóa, không lộ nội dung |
| Pipeline YAML | Branch/step/stage cấu trúc hợp lệ |
| Template | Hiểu parse-time và runtime, không dùng secret trong template |
| Output variables | Chỉ metadata, không xung đột secret |
| Quyền production | Nhận biết manual trigger và deployment permissions khác nhau |
| Bảo mật | Không ghi token ra log/artifacts |
| Vận hành | Có kế hoạch rotate, rollback và troubleshoot |

### 16.7. Câu hỏi tự kiểm tra

1. Workspace variable khác repository variable về phạm vi như thế nào?
2. Tại sao production secret nên ưu tiên đặt ở deployment environment thay vì workspace?
3. Tài liệu biến Bitbucket Cloud nêu thứ tự `Pipeline > Deployment > Repository > Workspace` có ý nghĩa gì?
4. Một step test bình thường có nhận deployment variable của `staging` không?
5. Vì sao tên branch `staging` không đủ để tự cấp secret staging?
6. `deployment: staging` và `environment: staging` có mục đích trùng hoàn toàn không?
7. Tại sao deployment steps nên theo thứ tự loại môi trường Test → Staging → Production?
8. Khi nào dùng deployment stage thay cho nhiều deployment steps độc lập?
9. Vì sao `trigger: manual` không tự là phân quyền production?
10. Tính năng custom deployment permissions phụ thuộc gói nào theo tài liệu?
11. `Secured` có bảo đảm script độc hại không thể exfiltrate secret không?
12. Biến có tên `API_BASE_URL` và `api_base_url` có giống nhau không?
13. Tại sao không nên tạo biến tên `PATH`?
14. `$API_BASE_URL` khác `${{API_BASE_URL}}` ở thời điểm và phạm vi sử dụng thế nào?
15. Vì sao secured/deployment variables không được dùng trực tiếp ở YAML templating parse-time?
16. `export BUILD_VERSION=...` ở step A có tự sang step B không?
17. Cần ghi file nào và khai báo gì để chia sẻ metadata giữa các steps?
18. Có nên đặt `DEPLOY_TOKEN` trong `output-variables` không? Vì sao?
19. Tại sao output variable trùng tên có thể làm thay đổi cấu hình deployment?
20. Output variables có tự được truyền tới child pipeline không?
21. OIDC giúp giảm loại secret tĩnh nào và còn yêu cầu policy gì phía cloud?
22. Làm gì khi biến production bị lộ qua build logs hoặc artifacts?
23. Vì sao xóa secured variable trong Bitbucket chưa chắc đã thu hồi token cloud?
24. Khi deploy production gặp 403, kiểm tra loại quyền nào trước khi xin thêm quyền?
25. Nếu staging smoke tests cần staging variables, thiết kế step/stage ra sao?
26. Làm sao chứng minh ma trận precedence đúng mà không hiển thị secret?

## 17. Tài liệu tham khảo chính thức

- [Atlassian — Variables and secrets](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/): workspace/repository/deployment variables, thứ tự ưu tiên, naming, Secured, default variables, YAML templating.
- [Atlassian — Set up and monitor deployments](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-monitor-deployments/): tạo environments, deployment variables, thứ tự Test/Staging/Production, quyền deploy và dashboard.
- [Atlassian — Step options](https://support.atlassian.com/bitbucket-cloud/docs/step-options/): thuộc tính `deployment` và `environment` trong step.
- [Atlassian — Stage options](https://support.atlassian.com/bitbucket-cloud/docs/stage-options/): deployment stages, cùng scope variables, stage locking và các giới hạn.
- [Atlassian — Set custom deployment permissions](https://support.atlassian.com/bitbucket-cloud/docs/set-custom-deployment-permissions-for-your-environments/): hạn chế người/nhóm được deploy, Premium feature.
- [Atlassian — Variable sharing](https://support.atlassian.com/bitbucket-cloud/docs/variable-sharing/): `BITBUCKET_PIPELINES_VARIABLES_PATH`, `output-variables`, giới hạn 50/100 KB, parallel/child pipelines và precedence.
- [Atlassian — YAML templating](https://support.atlassian.com/bitbucket-cloud/docs/yaml-templating/): `${{VAR}}` parse-time, variables non-secured, giới hạn deployment/secured/runtime.
- [Atlassian — Bitbucket Pipelines configuration reference](https://support.atlassian.com/bitbucket-cloud/docs/bitbucket-pipelines-configuration-reference/): YAML syntax, branch pipelines, script, steps và stages.
- [Atlassian — Integrate Pipelines with resource servers using OIDC](https://support.atlassian.com/bitbucket-cloud/docs/integrate-pipelines-with-resource-servers-using-oidc/): identity federation, `oidc: true`, token và trust policies.
- [Atlassian — Deploy on AWS using OIDC](https://support.atlassian.com/bitbucket-cloud/docs/deploy-on-aws-using-bitbucket-pipelines-openid-connect/): ví dụ trao đổi token tạm với cloud provider.
- [Atlassian — Use branch permissions](https://support.atlassian.com/bitbucket-cloud/docs/use-branch-permissions/): kiểm soát thay đổi các nhánh được bảo vệ.
- [Atlassian — Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/): approvals, tasks và build checks.
- [Atlassian — Workspace-level access token permissions](https://support.atlassian.com/bitbucket-cloud/docs/workspace-access-token-permissions/): scope quản lý Pipelines/variables theo loại token.

> **Ghi nhớ:** Chọn **workspace** cho cấu hình chung nhiều repo, **repository** cho cấu hình riêng một dịch vụ, **deployment environment** cho thông tin/credential theo test, staging, production. **Precedence không thay thế quyền.** Gắn đúng `deployment:` hoặc stage, đánh dấu secret **Secured**, hạn chế quyền chạy/sửa pipeline, không đưa token vào logs/artifacts/output variables. Dùng metadata runtime cho các step sau, dùng YAML templating chỉ cho biến không nhạy cảm khả dụng lúc parse, và cân nhắc OIDC để tránh credential cloud dài hạn.
