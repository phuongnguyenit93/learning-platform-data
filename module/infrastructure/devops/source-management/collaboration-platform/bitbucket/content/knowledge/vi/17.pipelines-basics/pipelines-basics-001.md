# Vai trò và phạm vi của Bitbucket Pipelines trên Cloud

> **Chương:** Pipelines cơ bản  
> **Module:** `COLLABORATION_BITBUCKET` — học tổ chức cộng tác phát triển trên Bitbucket qua workspace, repository Git, phân quyền, branch, pull request, code review, merge checks, Bitbucket Pipelines, webhook, runner và các biện pháp bảo mật để quản lý thay đổi mã và phát hành theo nhóm.  
> **Phạm vi:** Giải thích vai trò, thành phần, cách kích hoạt, giới hạn vận hành và ranh giới trách nhiệm của **Bitbucket Pipelines trong Bitbucket Cloud**. Ví dụ workspace, repository, nhánh và lệnh triển khai là dữ liệu giả định, chỉ dùng ở môi trường thực hành.

Một nhóm phát triển dịch vụ thanh toán làm việc trên Bitbucket Cloud. Developer có thể chạy unit test thành công trên laptop, nhưng sau khi push code, đồng đội lại gặp lỗi vì dependency, hệ điều hành hoặc cấu hình khác nhau. Một pull request (PR) có thể được duyệt dù bản build mới nhất chưa được kiểm thử. Khi phát hành, nhóm còn phải kiểm soát ai được đưa phiên bản nào lên staging hoặc production.

**Bitbucket Pipelines** giải quyết một phần quan trọng của các vấn đề này bằng cách cung cấp dịch vụ **CI/CD tích hợp với repository Bitbucket Cloud**: khi có sự kiện phù hợp, Bitbucket đọc tệp cấu hình được version-control cùng mã, tạo môi trường chạy và thực thi các lệnh build, test hoặc deployment. Kết quả và log được liên kết với lần chạy/commit, giúp developer và reviewer nhìn thấy bằng chứng kỹ thuật.

Tuy nhiên, Pipelines **không đồng nghĩa** mọi thay đổi đã an toàn, **không tự buộc** reviewer phải approve và **không tự bảo vệ** nhánh `main` khỏi direct push. Nó là một mắt xích trong chuỗi: **Git → kiểm thử → review → merge policy → phát hành**.

## 1. Mục tiêu học tập

Hoàn thành bài này, bạn có thể:

1. Giải thích CI, CD và mục đích của Bitbucket Pipelines trong cộng tác phát triển trên Cloud.
2. Xác định đâu là **đầu vào**, **môi trường thực thi**, **kết quả đầu ra** và **điểm tích hợp** của một pipeline.
3. Phân biệt phạm vi **repository**, **branch**, **pull request**, **tag**, **deployment environment** và **workspace variables/runners**.
4. Nhận diện vai trò của `bitbucket-pipelines.yml`, `pipelines`, `step`, `script`, `image`, `cache`, `artifacts`, `services` và `runner`.
5. Chọn đúng điều kiện chạy `default`, `branches`, `pull-requests`, `tags`, `custom`/schedule; nhận biết cơ chế `triggers` theo điều kiện được hỗ trợ trong Cloud.
6. Mô tả mối quan hệ giữa build status, Code Insights, pull request review, merge checks và branch permissions.
7. Cấu hình và quan sát một pipeline đơn giản, hiểu vì sao các step không tự chia sẻ filesystem.
8. Nhận biết giới hạn về build minutes, runner, môi trường Linux/Windows/macOS, fork và chi phí.
9. Thiết kế pipeline cơ bản không làm lộ secret hoặc cấp quyền production quá mức.
10. Giải thích tại sao pipeline `PASSED` là bằng chứng quan trọng nhưng chưa đủ để quyết định merge/deploy.

**Điều kiện thực hành:** Tài khoản Bitbucket Cloud có quyền phù hợp trên một repository **sandbox**; hiểu Git branch/commit, YAML và lệnh shell căn bản. Ví dụ Node.js cần repository có `package.json`, `package-lock.json` và các script tương ứng; nếu không có, dùng ví dụ `echo` an toàn ở phần 8.

## 2. CI và CD: Pipelines nằm ở đâu trong quy trình?

**Continuous Integration (CI)** là thực hành tích hợp mã thường xuyên rồi kiểm tra tự động để phát hiện lỗi sớm. **Continuous Delivery** giữ phiên bản sau kiểm thử ở trạng thái có thể phát hành theo quy trình; **Continuous Deployment** tiến xa hơn, tự triển khai khi thỏa các điều kiện đã định nghĩa. Một pipeline có thể phục vụ CI, CD hoặc cả hai, nhưng việc đặt tên là "CD" không tự biến nó thành quy trình release an toàn.

```text
Developer
   │
   │ git commit / git push
   ▼
Bitbucket Cloud repository
   │
   ├── Branch hoặc pull request được cập nhật
   │
   ▼
Bitbucket Pipelines
   ├── Checkout mã theo commit/ref
   ├── Chuẩn bị image/runtime/runner
   ├── Cài dependency
   ├── Lint / unit test / integration test / build
   ├── Tạo status, log, artifacts, reports
   └── (Nếu được thiết kế) deploy staging/production
                   │
                   ▼
       Pull request + build status
                   │
            Human code review
                   │
            Merge checks / permissions
                   │
                   ▼
           Merge và phát hành
```

Trong nhóm dùng pull request, pipeline hữu ích **trước** merge: reviewer nhìn kết quả kiểm thử trên phiên bản mã đang đề nghị thay đổi. Sau merge, một pipeline khác có thể đóng gói artifact hoặc triển khai theo quy trình của tổ chức.

### 2.1. Những lợi ích chính

| Lợi ích | Biểu hiện trong nhóm | Điều vẫn cần kiểm soát |
| --- | --- | --- |
| Kiểm thử lặp lại được | Mỗi commit đi qua lệnh test giống nhau | Test có đủ chất lượng và bao phủ không? |
| Phát hiện lỗi sớm | Build đỏ xuất hiện trước hoặc trong PR | Reviewer phải phân tích nguyên nhân |
| Tính minh bạch | Log, commit SHA và thời điểm chạy được lưu | Log có thể thiếu ngữ cảnh hoặc chứa dữ liệu nhạy cảm |
| Tự động đóng gói | Tạo package/container từ mã đã kiểm tra | Cần quản trị dependency, image, artifact provenance |
| Hỗ trợ phát hành | Chạy deployment khi được phép | Cần quyền môi trường, secret và rollback |
| Giảm thao tác thủ công | Không phải để mỗi developer tự chạy các lệnh như nhau | Cần kiểm soát chi phí, quota và lỗi CI |

### 2.2. Pipelines không có nghĩa mọi thứ chạy tự động

Khi tạo tệp YAML, chỉ các **start conditions** được cấu hình mới tạo pipeline run. `custom` thường chạy khi được kích hoạt thủ công hoặc theo lịch; các bước manual cần người có quyền khởi chạy; một job deploy có thể yêu cầu phê duyệt. Ngược lại, một push có thể kích hoạt **nhiều** pipeline nếu định nghĩa các điều kiện chồng lấn.

**CI là cách thu thập bằng chứng**, không phải sự thay thế cho branch restrictions, code review, threat modeling, kiểm thử thủ công hay quyết định chấp nhận rủi ro.

## 3. Bitbucket Pipelines là gì, và không phải là gì?

Theo tài liệu Atlassian, Pipelines là **dịch vụ CI/CD được xây dựng vào Bitbucket Cloud**, cấu hình qua tệp **`bitbucket-pipelines.yml` ở thư mục gốc repository**. Bitbucket có thể tạo các container thực thi trên hạ tầng Cloud cho bạn; ngoài ra còn hỗ trợ self-hosted runners.

### 3.1. Phân biệt các thành phần thường gặp

| Công cụ/khái niệm | Vai trò chính | Không nên nhầm với |
| --- | --- | --- |
| **Bitbucket repository** | Lưu Git commit, branch, tag và file cấu hình | Môi trường chạy build |
| **Bitbucket Pipelines** | Điều phối lệnh CI/CD theo sự kiện | Người review hoặc hệ thống phân quyền Git |
| **`bitbucket-pipelines.yml`** | Tệp YAML mô tả bước chạy và điều kiện kích hoạt | Script build duy nhất; YAML thường gọi các script khác |
| **Pipeline run** | Một lần thực thi với commit, cấu hình, trạng thái, log | Một branch tồn tại vĩnh viễn |
| **Step** | Đơn vị chạy lệnh trong môi trường riêng | Một lệnh shell đơn lẻ |
| **Pipe** | Thành phần tích hợp đóng gói tác vụ tái sử dụng | Toàn bộ Bitbucket Pipelines |
| **Runner** | Nơi thực hiện step: Cloud hoặc hạ tầng tự quản | Webhook receiver |
| **Build/commit status** | Trạng thái CI gắn với commit/PR | Merge permission hoặc approval |
| **Code Insights** | Report/annotation phân tích mã từ công cụ tích hợp | Tự động chặn merge chỉ bằng report |
| **Merge checks** | Điều kiện PR phải đáp ứng trước merge, tùy chế độ thực thi | Công cụ biên dịch/chạy test |
| **Branch restrictions** | Giới hạn ai được push/merge trên nhánh | Pipeline script |
| **Webhook** | Gửi HTTP callback cho hệ thống ngoài khi có event | Cơ chế bắt buộc để Pipelines nội bộ chạy |

### 3.2. Điểm khác với Jenkins hoặc GitHub Actions

Một hệ thống CI ngoài như Jenkins cũng có thể clone Git từ Bitbucket và chạy test. Pipelines thuận tiện vì tích hợp tự nhiên với **Bitbucket Cloud repository, commit/PR, deployment environments và UI logs**. Jenkins có thể phù hợp khi tổ chức đã có hạ tầng CI phức tạp, plugin đặc thù hoặc yêu cầu kiểm soát runtime sâu hơn.

Không bắt buộc mỗi repository chỉ dùng **một** hệ thống CI. Nhưng nhiều hệ thống cùng chạy bộ test giống nhau sẽ làm tăng chi phí và gây nhiễu nếu không xác định **nguồn build status nào là tiêu chuẩn trước merge**.

## 4. Phạm vi của Pipelines: điều gì thuộc repository, điều gì thuộc workspace?

### 4.1. Phạm vi chính là repository

`bitbucket-pipelines.yml` nằm tại **root của repository Git**; các branch có thể chứa **phiên bản YAML khác nhau**. Khi một commit/nhánh được chạy, Bitbucket dùng cấu hình tương ứng với ngữ cảnh pipeline. Việc chỉnh YAML trên một feature branch không có nghĩa YAML trên `main` lập tức thay đổi.

```text
Workspace: commerce-team
  │
  ├── Repository: payment-api
  │     ├── main
  │     ├── develop
  │     └── bitbucket-pipelines.yml
  │
  └── Repository: storefront-web
        └── bitbucket-pipelines.yml (định nghĩa khác)
```

Mỗi repo có thể xác định image, bước CI, điều kiện chạy và deployment riêng. Nếu nhiều repo muốn tái sử dụng logic, cần thiết kế script, container image, pipe hoặc khả năng cấu hình chia sẻ được sản phẩm hỗ trợ; **không** giả định thêm một YAML ở workspace sẽ tự trở thành pipeline cho mọi repository.

### 4.2. Workspace cung cấp phạm vi quản trị và tài nguyên

Bitbucket Cloud workspace là nơi quản lý người dùng, nhóm, hạn mức sử dụng và một số tài nguyên dùng chung như **workspace variables** hoặc runner tùy cấu hình. Các bước chạy CI vẫn được liên kết với repository/pipeline run cụ thể.

| Phạm vi | Ví dụ cấu hình | Tác dụng |
| --- | --- | --- |
| Workspace | Variable dùng chung, quota/build minutes, runner management | Phục vụ nhiều repo theo quyền |
| Repository | Bật Pipelines, YAML, repository variables, SSH keys | Định nghĩa hành vi CI của repo |
| Branch/tag/PR | `branches`, `tags`, `pull-requests` | Chọn ref/sự kiện nào khiến pipeline chạy |
| Step | `image`, `script`, `caches`, `services`, `size` | Quy định môi trường và tác vụ cụ thể |
| Deployment environment | `deployment: staging/production`, secrets và permissions | Quản trị bước triển khai theo môi trường |

Một quyền **Write** repository có thể cho phép chỉnh file YAML qua PR/commit tùy branch restrictions. Vì YAML có thể chạy lệnh và đọc biến môi trường theo scope, **việc sửa YAML là thay đổi nhạy cảm cần review**, không chỉ là thay một tệp văn bản.

### 4.3. Pipeline không tự có quyền production

Một pipeline chạy thành công có thể chỉ tạo artifact trong CI. Muốn deploy đến hệ thống đích, phải bổ sung lệnh hoặc pipe phù hợp, danh tính/credential có quyền và môi trường được cho phép. Quyền truy cập repository không tự cấp quyền ghi vào cloud account hay cụm Kubernetes.

## 5. Từ Git push đến một pipeline run

### 5.1. Chu kỳ chạy cơ bản

1. Developer push commit lên Bitbucket hoặc có sự kiện khác được cấu hình.
2. Bitbucket xác định pipeline definition thích hợp trong YAML.
3. Tạo **pipeline run** gắn với repository, ref, commit và thông tin người/sự kiện kích hoạt.
4. Chuẩn bị môi trường thực thi (Cloud-hosted hoặc runner phù hợp).
5. Lấy mã nguồn, khởi động step, thực thi các lệnh `script` theo thứ tự trong step.
6. Nếu step thành công, chạy step tiếp theo theo định nghĩa; nếu thất bại, pipeline thường dừng hoặc chuyển trạng thái theo cấu hình xử lý lỗi.
7. Lưu trạng thái, logs và artifacts theo tính năng/cấu hình.
8. Hiển thị kết quả trong **Pipelines** và có thể trong ngữ cảnh **Commit/PR**.

Ví dụ:

```text
Push feature/payment-timeout at commit SHA abc123
       │
       ▼
Pipeline run #271
  Step 1: Install and test     PASSED
  Step 2: Build package       PASSED
  Step 3: Deployment          Không có ở workflow PR
       │
       ▼
Source commit abc123 có CI status phù hợp
```

**Không dùng một build xanh trên SHA cũ làm bằng chứng commit mới đã đạt.** Khi source branch nhận thêm commit, phải đọc trạng thái CI của phiên bản mới nhất và bảo đảm các bước bắt buộc đã thực sự chạy.

### 5.2. Pipeline là một tiến trình có thể thất bại

Lệnh trong `script` có thể trả exit code khác `0`; image có thể không tải được; dependency có thể timeout; runner có thể offline hoặc không đủ RAM. Những trường hợp này làm pipeline thất bại hoặc không chạy hết, nhưng **không chứng minh** có lỗi trong logic nghiệp vụ. Phải đọc logs và phân biệt lỗi mã, lỗi môi trường, lỗi test bất ổn (flaky) hoặc lỗi hạ tầng.

### 5.3. Event không bằng business intent

Một push vào `feature/*` có thể kích hoạt test; push vào `main` có thể kích hoạt build; tag `v1.2.3` có thể kích hoạt đóng gói. Nhưng **event được phát** không tự đồng nghĩa người dùng có quyền deploy production hoặc một phiên bản đã được duyệt phát hành.

## 6. Các thuật ngữ cốt lõi trong YAML

| Thuật ngữ | Vai trò | Ví dụ |
| --- | --- | --- |
| **Pipeline** | Danh sách bước và điều kiện chạy | `pipelines.default` |
| **Step** | Đơn vị công việc có script, môi trường và trạng thái | Run unit tests |
| **Stage** | Nhóm nhiều steps thành một giai đoạn | Test hoặc Deploy |
| **Parallel** | Chạy một số steps đồng thời | Unit test và lint |
| **Image** | Docker image cung cấp công cụ cho step container | `node:22` |
| **Script** | Lệnh shell thực thi trong step | `npm ci`, `npm test` |
| **Service** | Container phụ hỗ trợ step (ở môi trường được hỗ trợ) | PostgreSQL, Docker daemon |
| **Cache** | Dữ liệu tạm phục vụ tăng tốc các lần build | npm cache |
| **Artifact** | File output lưu để step sau hoặc người dùng sử dụng | `dist/**`, test report |
| **Pipe** | Tác vụ tích hợp đóng gói dùng lại | Publish artifact, thông báo |
| **Runner** | Hạ tầng thực thi step | Cloud Linux hoặc self-hosted |
| **Deployment** | Step/stage được đánh dấu gửi tới environment | `deployment: staging` |
| **Variable** | Giá trị dùng khi chạy | `BITBUCKET_COMMIT`, `API_URL` |

### 6.1. Step và script không giống nhau

Một step có thể thực thi **nhiều câu lệnh**:

```yaml
- step:
    name: Install and test
    script:
      - npm ci
      - npm test
      - npm run lint
```

Những lệnh này chạy trong cùng môi trường step theo thứ tự. Tuy nhiên, **step tiếp theo thông thường có môi trường riêng**, không nên giả định thư mục `node_modules/` hoặc biến shell vừa `export` còn nguyên. Muốn chia sẻ file có chủ đích, dùng artifacts; muốn tái sử dụng dependency qua build, dùng caches phù hợp.

### 6.2. Pipeline run khác step và stage

Một pipeline run có thể gồm nhiều steps, chạy tuần tự hoặc song song. UI có thể hiển thị run `FAILED` dù chỉ **một** step test không đạt. Khi giải quyết lỗi, cần tìm step đầu tiên gây thất bại thay vì chỉ xem màu trạng thái tổng.

## 7. Chọn điều kiện khởi chạy: default, branches, PR, tags, custom

Đây là phần quyết định **phạm vi CI** và chi phí vận hành.

### 7.1. Các điều kiện chuẩn

| YAML key | Khi nào thường chạy? | Ví dụ phù hợp |
| --- | --- | --- |
| `default` | Push vào branch không khớp định nghĩa branch-specific | Kiểm thử cơ bản mọi feature branch |
| `branches` | Push tới branch có tên khớp pattern | Build trên `main`, `develop`, `release/*` |
| `pull-requests` | PR được tạo/cập nhật theo điều kiện của PR pipeline | Kiểm tra thay đổi đang review |
| `tags` | Có Git tag khớp pattern | Đóng gói release candidate |
| `custom` | Chạy thủ công hoặc theo lịch được cấu hình | Smoke test theo nhu cầu, tác vụ maintenance |
| `triggers` ở cấp root | Quy tắc điều kiện theo event, có thể kích hoạt nhiều named custom pipelines | Tách nhiều workflow độc lập trên cùng sự kiện |

**Lưu ý bản Cloud hiện hành:** Ngoài cách định nghĩa các selector truyền thống, Bitbucket Cloud còn hỗ trợ **`triggers`** ở cấp root với điều kiện logic. Mô hình này có thể cho **nhiều pipelines chạy song song cho một event**, trong khi các selector truyền thống chọn pipeline theo rule. Các `triggers` có thể **cộng dồn** với selector, nên phải kiểm tra trùng lặp khi áp dụng.

### 7.2. `default` và `branches`

Ví dụ:

```yaml
image: node:22

pipelines:
  default:
    - step:
        name: Test on other branches
        script:
          - npm ci
          - npm test

  branches:
    main:
      - step:
          name: Test and build main
          script:
            - npm ci
            - npm test
            - npm run build
```

Ở ví dụ này, push vào `main` chọn pipeline `branches.main`; các branch không có định nghĩa riêng chạy `default`. **Không có nghĩa cả default và branches.main luôn chạy cho cùng push** chỉ vì cả hai đều xuất hiện trong YAML.

### 7.3. `pull-requests` và khác biệt quan trọng

Một PR pipeline trong Bitbucket Cloud được thiết kế để kiểm thử thay đổi theo ngữ cảnh PR:

- Có thể chạy khi PR được tạo/cập nhật theo điều kiện sản phẩm.
- Có bước **tích hợp nhánh destination vào working branch** để kiểm tra khả năng phối hợp mã. Nếu không merge được trong bước chuẩn bị, PR pipeline có thể dừng.
- Việc tích hợp trong build **không phải Git merge thực sự lên destination repository**; không thay trạng thái PR thành Merged.
- **PR source từ fork repository không tự kích hoạt pull-request pipelines**, theo tài liệu Atlassian.
- PR pipeline có thể chạy **cùng lúc** với default/branch pipeline cho cùng commit nếu điều kiện chồng lấn.

Ví dụ:

```yaml
pipelines:
  pull-requests:
    '**':
      - step:
          name: Verify proposed change
          script:
            - echo "Checking a pull request"
            - echo "Source branch: $BITBUCKET_BRANCH"
            - echo "PR ID: $BITBUCKET_PR_ID"
```

Ở selector `pull-requests`, pattern như `'**'` dùng để khớp **source branch** theo mô hình selector truyền thống; **không** coi nó là cách trực tiếp chọn destination `main`. Nếu cần điều kiện theo destination, xem các biến PR, khả năng `triggers` theo điều kiện hoặc kiểm tra trong script tùy thiết kế. Không đưa secret production vào bước chạy mã từ contributor chưa được tin cậy.

### 7.4. `tags` và `custom`

```yaml
pipelines:
  tags:
    'v*':
      - step:
          name: Package a version tag
          script:
            - echo "Tag: $BITBUCKET_TAG"

  custom:
    smoke-check:
      - step:
          name: Manual smoke check
          script:
            - echo "Run an approved smoke check"
```

- `tags`: có thể xây gói phần mềm theo tag đã được phê duyệt.
- `custom`: không tự chạy trên mọi push chỉ vì định nghĩa có trong YAML; người có quyền có thể kích hoạt từ UI hoặc thiết lập schedule.
- Một **manual step** đặt trong pipeline tự động thường không được dùng làm step **đầu tiên**; muốn toàn bộ workflow bắt đầu thủ công, dùng `custom` pipeline.

### 7.5. Bỏ qua CI trên một commit

Bitbucket hỗ trợ các commit-message markers như `[skip ci]` hoặc `[ci skip]` để bỏ qua pipeline được trigger từ push theo hành vi được tài liệu mô tả. Không dùng marker này như **cơ chế bảo mật**: người có quyền tạo commit có thể chủ động đặt marker, và không phải mọi loại trigger/workflow đều có cùng ý nghĩa.

Nếu PR vào `main` phải có build xanh, chỉ một marker tránh chạy CI không được xem là bằng chứng an toàn; merge checks cần được cấu hình để kiểm tra đúng commit và status.

## 8. Ví dụ YAML đầu tiên: kiểm tra kết nối mà không cần ứng dụng

Trên repository sandbox mới, có thể bắt đầu bằng một pipeline an toàn không cần npm, database hay cloud credential.

Tạo **`bitbucket-pipelines.yml`** tại **root repository**:

```yaml
image: alpine:3.20

pipelines:
  default:
    - step:
        name: Hello Bitbucket Pipelines
        script:
          - echo "Pipelines is running"
          - echo "Repository: $BITBUCKET_REPO_SLUG"
          - echo "Commit: $BITBUCKET_COMMIT"
          - echo "Branch: $BITBUCKET_BRANCH"
          - uname -a
```

**Giải thích:**

- `image: alpine:3.20`: dùng Linux container nhỏ có shell và một số công cụ cơ bản.
- `pipelines`: chứa định nghĩa workflow.
- `default`: thực thi theo điều kiện push mặc định cho branch tương ứng.
- `step`: một đơn vị thực thi.
- `name`: tên hiển thị ở UI.
- `script`: các lệnh sẽ chạy.
- `BITBUCKET_REPO_SLUG`, `BITBUCKET_COMMIT`, `BITBUCKET_BRANCH`: các biến mặc định hữu ích cho truy vết.

**Kết quả dự kiến:** khi file được commit/push và Pipelines đã được bật đúng cách, Bitbucket tạo một run có log chứa repository slug, commit SHA và branch.

Ví dụ không tự deploy, không push code trở lại repository và không cần secret. Khi muốn chuyển sang Node, Java hoặc Python, hãy chọn image có toolchain đúng dự án.

## 9. Bắt đầu trên giao diện Bitbucket Cloud

### 9.1. Tạo pipeline từ UI

1. Mở **repository sandbox** trên Bitbucket Cloud.
2. Chọn **Pipelines** từ thanh điều hướng repository.
3. Chọn **Create your first pipeline** hoặc tùy chọn cấu hình tương ứng.
4. Chọn template phù hợp công nghệ hoặc **Start from scratch**.
5. Mở YAML editor, tạo/nội dung `bitbucket-pipelines.yml` ở root.
6. Xem lại thay đổi, nhất là những lệnh có thể gọi hệ thống bên ngoài.
7. Commit tệp theo quy trình nhánh/PR của repository; người có quyền phù hợp cần bảo đảm Pipelines được bật.
8. Mở **Pipelines** để xem run được kích hoạt, status và logs.
9. Nếu chưa có run, kiểm tra start condition, tên file, YAML, quyền và trạng thái Pipelines.

Giao diện và danh sách template có thể được Atlassian cập nhật; tài liệu **Configure your first pipeline** là nguồn tham chiếu cho luồng UI hiện hành.

### 9.2. Tạo bằng Git local

Một cách khác trên repository sandbox đã clone:

```bash
git status
git branch --show-current
git remote -v

# Mở editor và tạo bitbucket-pipelines.yml ở root repo.
git add bitbucket-pipelines.yml
git diff --cached --check
git commit -m "ci: add first Bitbucket pipeline"
git push origin HEAD
```

`git push origin HEAD` gửi commit của nhánh hiện tại lên remote theo ref tương ứng khi cách dùng Git phù hợp; trước khi thực hiện, kiểm tra đúng branch và remote. Với nhánh được bảo vệ, hãy mở PR, không cố bypass branch restrictions để thêm YAML.

### 9.3. Xem một lần chạy

Khi pipeline đã chạy, đọc:

- Tên pipeline và **source commit SHA**.
- Nguyên nhân trigger: push, PR, tag, manual hoặc điều kiện tương ứng.
- Run status: pending/in progress/success/failed/stopped theo UI.
- Thời gian start/end, các steps và step thất bại đầu tiên.
- Log lệnh; không vô tình copy secret vào ticket hoặc chat công khai.
- Artifacts và test reports nếu pipeline tạo.
- Mối liên kết từ Commit hoặc PR tới build status.

Một lần chạy `PASSED` chỉ xác nhận **những bước đã chạy theo cấu hình hiện tại** không báo lỗi; nó không chứng minh các bước kiểm tra cần thiết đã được **định nghĩa** đầy đủ.

## 10. Ví dụ CI thực tế cho repository Node.js

Giả sử `payment-api` có:

```text
payment-api/
├── package.json
├── package-lock.json
├── src/
├── test/
└── bitbucket-pipelines.yml
```

`package.json` có các script `test`, `lint` và `build`. Nếu dự án thực tế dùng Java/Gradle, Python/pytest hay Go, hãy thay lệnh và image tương ứng.

### 10.1. Một YAML chứa branch CI và PR CI

```yaml
image: node:22

definitions:
  caches:
    npm: ~/.npm

pipelines:
  default:
    - step:
        name: Basic tests for other branches
        caches:
          - npm
        script:
          - npm ci --cache ~/.npm --prefer-offline
          - npm test

  branches:
    main:
      - step:
          name: Verify main
          caches:
            - npm
          script:
            - npm ci --cache ~/.npm --prefer-offline
            - npm run lint
            - npm test
            - npm run build
          artifacts:
            - dist/**

  pull-requests:
    '**':
      - step:
          name: Review validation
          caches:
            - npm
          script:
            - npm ci --cache ~/.npm --prefer-offline
            - npm run lint
            - npm test

  custom:
    training-staging-check:
      - step:
          name: Staging placeholder
          deployment: staging
          script:
            - echo "Example only - no real deployment"
```

### 10.2. Cách đọc ví dụ

- **Default**: test các branch không có định nghĩa `branches` riêng, chẳng hạn `feature/...`.
- **`branches.main`**: chạy lint, test, build khi `main` có push.
- **`pull-requests.'**'`**: chạy kiểm tra PR theo source branch, bao gồm bối cảnh tích hợp destination khi sản phẩm hỗ trợ.
- **`custom.training-staging-check`**: một pipeline có thể gọi thủ công; step gắn với environment `staging` nhưng **chỉ echo**, không tự deploy.
- **`definitions.caches.npm`**: lưu cache npm để giảm việc tải package không cần thiết; `npm ci` vẫn cài dependencies từ lockfile.
- **`artifacts: dist/**`**: cung cấp output build cho step tiếp theo/khả năng xem artifact theo chính sách giữ dữ liệu.

**Lưu ý trùng run:** Một push lên branch đang có PR có thể kích hoạt **default** và **pull-requests** cho cùng commit. Nếu mục tiêu chỉ chạy test PR, cân nhắc chỉnh selector để tránh lặp hoặc dùng điều kiện mới `triggers` có kiểm soát. Không kết luận Bitbucket lỗi chỉ vì UI hiển thị hai pipeline runs.

### 10.3. Vì sao nên dùng lockfile và image cụ thể?

`npm ci` dựa trên `package-lock.json`, giúp cài dependency nhất quán hơn. `image: node:22` chọn runtime có major version rõ ràng thay vì `latest`; với hệ thống quan trọng có thể pin Docker image theo digest và kiểm tra nguồn image.

Không sử dụng image không đáng tin hoặc script tải và thực thi code tùy ý từ Internet mà không xác minh nguồn, đặc biệt nếu pipeline có quyền đọc secret/deploy.

## 11. Môi trường chạy: Cloud-hosted và self-hosted runners

### 11.1. Cloud-hosted Pipelines

Trong mô hình mặc định, Bitbucket chuẩn bị môi trường chạy trên hạ tầng Atlassian. Hầu hết các bước Cloud-hosted thông thường chạy trong **Linux Docker containers**, với image và cấu hình do YAML xác định.

**Ưu điểm:** không phải vận hành máy build, dễ bắt đầu, logs và status tích hợp với repository.

**Giới hạn:** tài nguyên theo size/plan, thời gian build, networking và quyền truy cập vào hệ thống nội bộ. Không giả định cloud container có quyền truy cập trực tiếp database hoặc host trong private VPC của tổ chức.

### 11.2. Self-hosted runners

Bitbucket Cloud hỗ trợ tự triển khai runner để chạy job trên hạ tầng do tổ chức quản lý, trong đó có các loại **Linux Docker**, **Linux Shell**, **Windows** và **macOS** theo yêu cầu nền tảng được công bố.

| Mô hình | Nơi chạy | Khi phù hợp | Trách nhiệm tăng thêm |
| --- | --- | --- | --- |
| Cloud-hosted Linux Docker | Hạ tầng Bitbucket Cloud | CI phổ thông, không cần tài nguyên nội bộ | Kiểm soát minute usage/image/secrets |
| Self-hosted Linux Docker | Máy Linux do tổ chức quản lý | Build cần mạng nội bộ, custom resources | Runner patching, Docker, network, access |
| Self-hosted Linux Shell | Linux host trực tiếp | Toolchain/thiết bị hoặc luồng phù hợp shell | Cách ly kém hơn container nếu không tự thiết kế |
| Self-hosted Windows | Máy Windows | Build .NET/Windows-specific | Bảo trì OS, PowerShell, credential |
| Self-hosted macOS | Máy Mac | Build/hệ sinh thái Apple | Hạ tầng và licensing tương ứng |

Không mặc định một bước dùng Windows hoặc macOS chỉ bằng cách chọn Docker image Windows/macOS trên Cloud runner. Cần **runner loại phù hợp**, các labels và điều kiện sản phẩm hỗ trợ.

### 11.3. Self-hosted không đồng nghĩa an toàn hơn

Self-hosted runner có thể truy cập tài nguyên nội bộ, nhưng vì thế cũng **nguy hiểm hơn nếu mã PR chưa tin cậy** được chạy cùng credentials nhạy cảm. Cần phân tách runner theo mức tin cậy, bảo vệ token, giới hạn outbound network, xóa trạng thái cũ và giám sát máy chủ.

Atlassian cho biết **build minutes của self-hosted runners không bị tính vào hosted build minutes**, nhưng tổ chức tự chịu chi phí máy, lưu trữ, mạng và vận hành. Các limits/concurrency khác vẫn cần được kiểm tra theo gói và cấu hình.

### 11.4. Pipeline là nơi điều phối, runner là nơi chạy

```text
Bitbucket Cloud:
  - nhận event
  - đọc YAML
  - lập lịch job
  - theo dõi trạng thái
  - hiển thị logs/results
            │
            ├── Cloud-hosted Linux Docker
            │
            └── Self-hosted runner
                   ├── Linux Docker/Shell
                   ├── Windows
                   └── macOS
```

Sự khác biệt này hữu ích khi troubleshooting: một pipeline **Pending** có thể do thiếu runner đang online, không phải lỗi logic code.

## 12. Step isolation, caches, artifacts và services

### 12.1. Vì sao step tiếp theo không thấy file vừa tạo?

Mỗi step thường có môi trường làm việc độc lập. Ví dụ step Build tạo `dist/app.js`, nhưng step Deploy trong môi trường mới có thể không thấy file đó nếu không xuất bản **artifact**.

```yaml
image: node:22

pipelines:
  default:
    - step:
        name: Build
        script:
          - npm ci
          - npm run build
        artifacts:
          - dist/**

    - step:
        name: Inspect packaged output
        script:
          - ls -la dist
```

**Giải thích:** `artifacts` làm cho output được bảo lưu theo cơ chế của Pipelines để step tiếp theo lấy được. Artifacts không thay thế một **artifact registry** dùng lưu phiên bản lâu dài. Atlassian hiện mô tả artifacts thường hết hạn sau **14 ngày**; hãy đẩy package/image quan trọng vào kho lưu trữ được quản trị riêng.

### 12.2. Cache khác artifact

| Thành phần | Mục tiêu | Ví dụ | Lưu ý |
| --- | --- | --- | --- |
| **Cache** | Tăng tốc cài dependency giữa các run/step | npm cache | Không dùng như bằng chứng output đã được kiểm tra |
| **Artifact** | Chia sẻ/lưu output của một step | `dist/**`, coverage report | Có vòng đời/giới hạn lưu trữ |
| **Service** | Chạy dependency tạm thời cho một step | Database hoặc Docker daemon | Cần tài nguyên và cấu hình cổng/mạng |
| **Container image** | Chọn môi trường có công cụ cần thiết | `node:22` | Cần pin version và tin cậy nguồn |

Không lưu secrets vào artifact hoặc cache. Xóa dữ liệu nhạy cảm và xác định file patterns cụ thể để tránh xuất bản `.env`, cloud credentials hoặc private key.

### 12.3. Parallel steps tăng tốc nhưng dùng tài nguyên

Có thể chạy lint và unit test song song khi chúng độc lập:

```yaml
image: node:22

pipelines:
  default:
    - parallel:
        - step:
            name: Lint
            script:
              - npm ci
              - npm run lint
        - step:
            name: Unit tests
            script:
              - npm ci
              - npm test
```

Điều này giảm thời gian chờ trong một số trường hợp, nhưng có thể tăng **tổng tài nguyên tiêu thụ** và bị giới hạn concurrency. Đừng giả định artifacts do step song song tạo ra luôn sẵn có cho **một step song song khác** đang chạy cùng lúc.

### 12.4. Services cần mục đích rõ ràng

Integration test có thể cần database, Redis hoặc Docker daemon. Khi thêm service, phải:

- Chọn image và version phù hợp.
- Cấu hình biến không nhạy cảm, endpoint và readiness check.
- Tính toán memory/resources của cả step lẫn service.
- Không mở dữ liệu production vào môi trường build.
- Phân biệt test container tạm với deployment infrastructure thật.

## 13. Bitbucket Pipelines trong pull request và merge checks

### 13.1. Build status là tín hiệu, không phải phê duyệt

Một pipeline báo `SUCCESSFUL` nghĩa là **những lệnh có trong định nghĩa đã chạy và không báo lỗi**. Reviewer vẫn phải kiểm tra:

- PR có đúng yêu cầu nghiệp vụ không?
- Diff có thay đổi bảo mật/kiến trúc chưa được test không?
- Kết quả gắn với **HEAD commit** hiện tại hay SHA cũ?
- Build có chạy đúng branch/destination context không?
- Có test bị skip hoặc chỉ chạy mock không?
- Có findings từ Code Insights/third-party scanner cần giải thích không?

### 13.2. Kết hợp với merge checks

Một cấu hình quản trị thường gồm:

```text
Developer push feature branch
        │
        ▼
Pipelines chạy test trên commit/PR
        │
        ▼
Build status gắn với commit
        │
        ▼
Reviewer đọc Diff + Logs + Reports
        │
        ▼
Merge checks xét:
  - approvals
  - unresolved tasks
  - successful builds trên commit mới nhất
  - điều kiện khác theo policy
        │
        ▼
Người có quyền merge thực hiện merge
```

Nếu cần **buộc** phải có build xanh trước khi merge, repository/project cần cấu hình **merge checks** và kiểm tra tính năng **enforcement** theo gói. Ở Bitbucket Cloud, nhiều checks trên gói không có Premium có thể chỉ cảnh báo; **Premium** cho phép thực thi các checks theo cấu hình. Đồng thời phải hạn chế direct push vào nhánh bảo vệ để không có đường bỏ qua quy trình PR.

### 13.3. Code Insights không phải build status

Một security scanner có thể tạo report **Code Insights FAILED** nhưng step CI vẫn trả mã thoát `0` và build status báo xanh. Kết quả Code Insights không tự biến thành merge check bắt buộc.

Nếu nhóm muốn scanner fail **chặn merge**, cần thiết kế CI status hoặc Forge custom merge check theo chính sách cùng cấu hình enforcement. **Pipelines** cung cấp nơi chạy scanner; **Code Insights** trình bày phát hiện; **merge checks** quyết định điều kiện chặn; **reviewer** đánh giá ngữ cảnh.

### 13.4. Chú ý PR từ fork

Theo tài liệu **Pipeline start conditions**, pull-request pipelines **không tự kích hoạt từ PR có source là fork repository**. Cần kế hoạch CI riêng, ví dụ chạy trên branch của fork khi được phép, hoặc build có kiểm soát do maintainer khởi chạy.

Không cấp secret production cho một fork hoặc chạy mã chưa tin cậy trên runner nội bộ chỉ vì muốn xuất hiện build xanh trong PR. Thiết kế kiểm thử cho contributions bên ngoài phải đặt an toàn credential lên trước sự tiện lợi.

## 14. Delivery và deployment environments: từ build đến phát hành

### 14.1. Phân biệt Continuous Delivery và deployment thật

Một pipeline có thể **build artifact** mà không deploy. Một bước deploy sẽ chạy command tác động tới một môi trường cụ thể. Hai trách nhiệm cần được tách rõ:

| Giai đoạn | Đầu ra | Quyền thường cần |
| --- | --- | --- |
| Verify | Test/lint/scan results | Đọc repository và dependency cần thiết |
| Package | Artifact/image có version | Ghi registry/artifact store |
| Deploy staging | Dịch vụ ở môi trường thử nghiệm được cập nhật | Credential staging giới hạn |
| Deploy production | Dịch vụ production được cập nhật | Credential production + approval/policy |
| Verify/rollback | Health check, rollback nếu cần | Quyền vận hành theo runbook |

Không cho mọi branch hoặc mọi contributor tự gọi deployment production.

### 14.2. Đánh dấu bước deployment

```yaml
image: alpine:3.20

pipelines:
  custom:
    staging-check:
      - step:
          name: Staging integration placeholder
          deployment: staging
          script:
            - echo "Confirm staging configuration"
            - echo "No actual deployment is performed"
```

Từ khóa `deployment: staging` cho Bitbucket biết step gắn với môi trường staging để quản lý/hiển thị thông tin deployment và biến theo môi trường. **Nó không tự chứa lệnh deploy**: script ví dụ chỉ echo.

Khi xây dựng CD thật, cần lệnh phát hành riêng, cơ chế quyền, hậu kiểm và rollback. Atlassian có **Deployments dashboard**, deployment variables và, tùy gói/quyền, **deployment permissions**.

### 14.3. Manual và approval

Một bước deployment production có thể cần người có quyền kích hoạt. Tuy nhiên:

- `custom` khởi chạy thủ công **không tự là phê duyệt bảo mật**.
- `trigger: manual` cho step có các hạn chế vị trí và thứ tự; step đầu tiên của một pipeline tự động không được cấu hình manual theo mô hình cơ bản.
- Phân quyền môi trường có thể chặn người không được phép kích hoạt deployment.
- Kể cả khi UI cho chạy, vẫn cần bảo vệ credential và kiểm tra artifact/version sẽ được deploy.

Không dùng một `echo "approved"` trong script để thay thế quy trình phê duyệt của tổ chức.

## 15. Secrets, credentials và OIDC

Pipelines thường cần credential để đọc package registry hoặc deploy. Đây là phần rủi ro cao nhất nếu YAML, branch và runner không được kiểm soát.

### 15.1. Biến môi trường có phạm vi

Theo tài liệu **Variables and secrets**, thứ tự ưu tiên giá trị khi tên biến trùng nhau về cơ bản là:

```text
Pipeline variable > Deployment variable > Repository variable > Workspace variable
```

| Loại biến | Mục đích | Ví dụ |
| --- | --- | --- |
| **Workspace variable** | Cấu hình dùng chung nhiều repository | `ORG_PACKAGE_REGISTRY` |
| **Repository variable** | Giá trị riêng cho một repository | `SERVICE_NAME` |
| **Deployment variable** | Giá trị theo môi trường staging/production | `API_URL`, credential môi trường |
| **Pipeline/custom variable** | Giá trị cung cấp khi chạy workflow | Version, feature flag hợp lệ |
| **Default variable** | Thông tin do Bitbucket cấp theo run | `BITBUCKET_COMMIT`, `BITBUCKET_BRANCH` |

**Không commit token/private key vào `bitbucket-pipelines.yml`.** Với thông tin nhạy cảm lưu trong Bitbucket, chọn biến **Secured** để che giá trị trong UI/log theo cơ chế sản phẩm. Dù có masking, không nên in secret, truyền qua command debug hay đưa nó vào artifacts.

### 15.2. OIDC giảm phụ thuộc khóa dài hạn

Bitbucket Pipelines hỗ trợ **OpenID Connect (OIDC)** để workload có thể lấy danh tính/token ngắn hạn và truy cập dịch vụ như AWS/GCP/Vault khi có cấu hình trust phù hợp.

Ví dụ khai báo ý định:

```yaml
pipelines:
  custom:
    inspect-oidc:
      - step:
          name: OIDC test placeholder
          oidc: true
          script:
            - echo "OIDC identity is configured for this step"
            - echo "Never print the raw OIDC token"
```

Phải cấu hình **trust policy ở resource server** đúng workspace/repository/environment, không chỉ bật `oidc: true` là đã có quyền cloud. Không in `$BITBUCKET_STEP_OIDC_TOKEN` vào logs. Với production, ưu tiên token ngắn hạn và phạm vi least privilege hơn là khóa cloud dài hạn lưu dưới dạng biến.

### 15.3. Rủi ro với mã PR chưa tin cậy

Bất cứ lệnh script nào được thực thi cũng có thể cố đọc environment variables hoặc gọi network. Đặc biệt cẩn thận khi:

- Người đóng góp ngoài tổ chức có thể sửa code/script được chạy.
- Cấu hình pipeline được chỉnh qua PR chưa review.
- Runner có network tới hệ thống nội bộ.
- Build step dùng SSH key hoặc token có quyền ghi repository.
- Tool cài dependency chạy post-install scripts.

Biện pháp: phân tách trust zones cho runner, giới hạn secrets theo environment, review YAML, không cấp quyền deploy cho pipeline kiểm tra PR từ nguồn không đáng tin, và bảo vệ các nhánh chứa cấu hình phát hành.

## 16. Giới hạn, build minutes và chi phí

### 16.1. Giới hạn theo gói và loại runner

Tài liệu Atlassian **Limitations of Bitbucket Pipelines** hiện liệt kê số **hosted build minutes mỗi tháng** khác nhau theo gói. Các mức tham khảo tại thời điểm biên soạn:

| Gói Bitbucket Cloud | Hosted build minutes bao gồm/tháng |
| --- | ---: |
| Free | 50 |
| Standard | 2.500 |
| Premium | 3.500 |

Các con số/gói có thể được Atlassian thay đổi; trước khi lập ngân sách, kiểm tra trang **Limitations**, Billing và cấu hình workspace thực tế. Hệ số tính build minutes có thể phụ thuộc size của step; không phải mọi phút đồng hồ đều tương đương một build minute tính phí.

**Self-hosted runner:** Atlassian không tính hosted build minutes cho các job chạy trên hạ tầng tự quản, nhưng tổ chức vẫn trả chi phí máy, bảo trì, điện, network, storage và yêu cầu bảo mật.

### 16.2. Một số giới hạn kỹ thuật có ảnh hưởng

- Hosted Pipelines dùng các tài nguyên, step size và mức concurrency giới hạn theo gói.
- Các push chứa **quá nhiều refs** (ví dụ nhiều hơn năm branches/tags/bookmarks theo giới hạn được Atlassian công bố) có thể không kích hoạt pipeline như các push thông thường.
- Pipelines hiện chủ yếu dùng **IPv4** đối với networking theo tài liệu giới hạn.
- Artifacts có thời gian giữ dữ liệu; không coi chúng là kho lưu trữ release lâu dài.
- Việc tăng parallel steps có thể giảm thời gian chờ nhưng tăng consumption.
- Một job không chạy vì **quota**, **runner offline** hoặc **tài nguyên không đủ** không nên bị phân loại nhầm thành lỗi code.

### 16.3. Giảm build trùng và lãng phí

Một số chiến lược:

1. Chỉ chạy test nặng khi cần: chọn đúng branch, PR, tag hoặc condition.
2. Không vô tình định nghĩa cùng bộ test ở `default`, `pull-requests` và `triggers` mà không mong đợi nhiều runs.
3. Dùng cache dependency đúng cách; không cache secrets hay output thay cho kiểm thử.
4. Dùng parallel có cân nhắc thời gian và tổng tài nguyên.
5. Hạn chế chạy deployment trên mọi feature push.
6. Hủy/đánh dấu obsolete các build cũ theo workflow được hỗ trợ khi có commit mới.
7. Giám sát build minutes, tỷ lệ failed và thời gian chờ runner.

**Không tối ưu chi phí bằng cách tắt các kiểm tra bảo mật bắt buộc** trên nhánh production. Tối ưu phải đi cùng mức rủi ro được tổ chức chấp nhận.

## 17. Pipelines kết hợp các thành phần khác của Bitbucket Cloud

| Thành phần | Điểm tích hợp với Pipelines | Ranh giới trách nhiệm |
| --- | --- | --- |
| **Git commits/branches** | Kích hoạt run, chọn code theo SHA/ref | Git giữ mã, không tự kiểm thử |
| **Pull requests** | Hiển thị build status, logs và có thể test PR context | Approval/comment thuộc review workflow |
| **Merge checks** | Đánh giá successful builds và yêu cầu khác | Cấu hình enforcement không nằm trong script CI |
| **Branch restrictions** | Bảo vệ nhánh chứa YAML và nhánh đích | Không thay thế pipeline |
| **Deployments** | Theo dõi môi trường và deployment runs | Cần lệnh deploy thật và quyền môi trường |
| **Code Insights** | Scanner/pipe có thể publish reports/annotations | Report `FAILED` không tự là hard merge gate |
| **Pipes** | Đóng gói tác vụ tích hợp dịch vụ ngoài | Kiểm tra version, publisher và secrets của pipe |
| **Webhooks** | Kích hoạt hệ thống CI ngoài hoặc gửi sự kiện | Pipelines nội bộ không bắt buộc có webhook custom |
| **Self-hosted runner** | Thực thi step trong môi trường tự quản | Owner phải bảo vệ runner/hạ tầng |
| **Jira** | Có thể liên kết build/deployment theo work item | Jira issue không tự trở thành điều kiện CI pass |

Một repository có cả Pipelines và Jenkins không phải sai. Tuy nhiên, cần định nghĩa **pipeline nào là source of truth cho merge check**, tránh một status xanh của job phụ che mất job bảo mật đang fail.

## 18. Quy trình khắc phục sự cố thường gặp

| Triệu chứng | Nguyên nhân có thể | Kiểm tra | Hướng xử lý |
| --- | --- | --- | --- |
| Push lên branch nhưng không có run | Pipelines chưa bật, YAML sai path, selector không khớp | Repository → Pipelines, file root, event | Bật đúng tính năng, sửa YAML/selector |
| YAML không được chấp nhận | Sai thụt lề, key sai, cấu trúc không hợp lệ | YAML editor/validator và logs | Sửa schema, không đổi file khác tùy tiện |
| `npm ci` thất bại | Thiếu lockfile hoặc mismatch | `package-lock.json`, npm logs | Đồng bộ lockfile đúng quy trình |
| `npm test` báo command not found | Image thiếu toolchain hoặc script | Image, package.json, npm logs | Chọn image/tool thích hợp |
| PR có hai runs cho cùng commit | `default`/branch và `pull-requests` cùng khớp | Run reason, selectors | Thiết kế điều kiện không trùng |
| Không có PR pipeline từ fork | Giới hạn trigger source là fork | Source repository/PR type | Dùng luồng CI fork an toàn |
| Run `PENDING` lâu | Thiếu quota/concurrency hoặc runner offline | Workspace minutes, runner health | Điều chỉnh capacity/runner |
| Step thứ hai không thấy `dist/` | Không khai báo artifacts hoặc path sai | Step output và artifact config | Xuất bản artifacts hợp lệ |
| Docker build lỗi | Chưa có Docker service hoặc memory thiếu | Step services, Docker logs | Cấp đúng service/resources |
| Build xanh nhưng PR không merge | Merge checks, approvals, tasks, branch permissions hoặc conflict | PR checks/destination rule | Xử lý điều kiện PR, không force merge |
| Build xanh trên SHA cũ | Source branch vừa có commit mới | SHA của run và PR HEAD | Chạy/đợi CI trên commit mới |
| Pipeline không truy cập server nội bộ | Cloud runner không nằm trong mạng nội bộ | Network, firewall, DNS | Dùng runner/network thiết kế có kiểm soát |
| Deployment không chạy | Manual approval, quyền môi trường, missing credentials | Deployment settings, log | Xử lý quyền, không bypass |
| Secret bị in ra logs | Script debug/third-party tool ghi dữ liệu | Logs, config, artifacts | Thu hồi/rotate secret và sửa workflow |
| Quá nhiều build minutes | Trùng triggers, step quá lớn, thiếu cache | Billing, run history | Tối ưu điều kiện và dependency |
| Script trả exit 0 dù test fail | Nuốt lỗi bằng `|| true`, bỏ qua exit code | Shell script, log của test | Sửa script để thất bại được phát hiện |
| Tag release không trigger | Tag pattern không khớp hoặc giới hạn push refs | Tags selector và Git ref | Kiểm tra sự kiện/tag thực |
| Pipeline đã merge nhưng chưa deploy | Chưa có deployment step hoặc manual gate chưa chạy | YAML, Deployments | Thực hiện workflow release đã duyệt |

### 18.1. Trình tự điều tra

1. **Có event hợp lệ không?** Commit/PR/tag/ref nào? SHA gì?
2. **YAML của branch đó có pipeline tương ứng không?** Có cấu hình trigger không?
3. **Pipelines đã được bật?** Workspace minutes và runner status ra sao?
4. **Run có được tạo?** Trạng thái `PENDING`, `IN PROGRESS`, `FAILED` hay `SUCCESSFUL`?
5. **Step nào hỏng đầu tiên?** Image, script, dependency, service, quyền hoặc network?
6. **Có dữ liệu mới?** Log, artifact, build status có gắn đúng SHA không?
7. **PR có điều kiện khác?** Reviewer, task, merge checks hoặc branch restriction?
8. **Có thay đổi cấu hình gần đây?** YAML, image tag, lockfile, credential, runner?

Khi ghi ticket sự cố, cung cấp **pipeline URL, run ID, commit SHA, step, lệnh lỗi và thông điệp không nhạy cảm**, không dán token hoặc full environment dump.

## 19. Tình huống xuyên suốt: Payment API từ commit đến release

Nhóm `commerce-team` phát triển `payment-api`, sử dụng `feature/*`, `main` và `release/*`.

### 19.1. Yêu cầu nghiệp vụ

- Developer làm việc trên feature branch và mở PR vào `main`.
- Trước review, cần lint và unit tests.
- Sau merge `main`, cần build artifact.
- Khi phát hành, release manager chủ động chạy workflow staging và đối chiếu test.
- Production deployment không được tự thực thi chỉ vì có push lên feature.
- PR có security finding nghiêm trọng không được coi là an toàn chỉ vì unit tests pass.

### 19.2. Chọn workflow theo phạm vi

| Sự kiện | Pipeline nên chạy | Đầu ra |
| --- | --- | --- |
| Push vào feature branch chưa có PR | CI cơ bản (`default`) | Test status |
| PR từ branch trong cùng repository được mở/cập nhật | `pull-requests` | PR test/analysis status |
| Push/merge vào `main` | `branches.main` | Test + build artifact |
| Tạo release tag `v*` | `tags` nếu được tổ chức dùng | Package/image versioned |
| Bắt đầu phát hành staging | `custom` hoặc deployment step có kiểm soát | Deployment record và smoke test |
| Cần production deployment | Workflow được phê duyệt với environment permission | Release theo artifact/SHA đã duyệt |

### 19.3. Cách một PR được kiểm tra

```text
PR #42: feature/payment-timeout → main
Source HEAD: abc123

Pipelines:
  PR validation: SUCCESSFUL (abc123)
Review:
  1 approval, 1 unresolved task
Security:
  Finding HIGH đang được triage

Kết luận: Không nên merge ngay chỉ vì CI xanh.
```

Reviewer phải giải quyết task, đánh giá finding và tuân thủ policy. Nếu sau đó developer push commit `def456`, phải kiểm tra run/status trên **`def456`**; `abc123` không còn là bằng chứng đủ về mã mới.

### 19.4. Khi nào cần self-hosted runner?

Ví dụ payment integration test cần kết nối tới một mock service đặt sau mạng công ty. Cloud-hosted runner có thể không có route phù hợp. Nhóm có thể dùng self-hosted runner tách biệt cho test này, nhưng phải:

- Không chạy code PR chưa tin cậy cùng secret production.
- Cho phép network tối thiểu cần thiết.
- Tách dữ liệu thử nghiệm khỏi thanh toán thật.
- Cấu hình runner access, logging, image/toolchain và patching.
- Xác minh build statuses vẫn liên kết với commit/PR.

## 20. Bài tập thực hành

### Bài A — Tạo pipeline đầu tiên không cần dependency

Trên repository sandbox:

1. Bật Bitbucket Pipelines theo quyền được cấp.
2. Tạo `bitbucket-pipelines.yml` từ ví dụ `alpine:3.20` ở phần 8.
3. Commit lên branch thử nghiệm và push.
4. Mở **Pipelines**, chọn run tương ứng.
5. Ghi tên step, commit SHA, trạng thái và một dòng log.
6. Sửa một dòng `echo`, tạo commit mới và xác minh một run mới nếu selector khớp.
7. Giải thích tại sao YAML cần nằm ở **root repository**.

### Bài B — Phân biệt selector

Với các định nghĩa:

```yaml
pipelines:
  default:
    - step:
        script:
          - echo "default"
  branches:
    main:
      - step:
          script:
            - echo "main"
  pull-requests:
    '**':
      - step:
          script:
            - echo "pr"
```

Dự đoán:

| Hành động | Kết quả dự kiến |
| --- | --- |
| Push branch `feature/login` chưa có PR | `default` |
| Push branch `main` | `branches.main` |
| Push `feature/login` đã có PR cùng repo | Có thể có **default và PR pipeline** |
| PR có source ở fork khác repository | Không tự kích hoạt `pull-requests` pipeline theo luồng được tài liệu mô tả |
| Chạy job theo yêu cầu quản trị | Cần định nghĩa `custom` hoặc cơ chế khác phù hợp |

Giải thích vì sao chạy hai pipeline không nhất thiết là lỗi, nhưng cần cân nhắc build minutes.

### Bài C — Vẽ ranh giới giữa CI và merge policy

Giả sử một PR có:

```text
Source HEAD: 123abc
Pipeline: SUCCESSFUL
Reviewer approvals: 0
Unresolved tasks: 2
Branch destination: main
```

Trả lời:

1. Pipelines chứng minh được điều gì?
2. Vì sao pipeline xanh không tự bảo đảm PR mergeable?
3. Merge checks nào cần cấu hình nếu nhóm muốn chặn việc merge khi chưa có review?
4. Khi nào enforcement là bắt buộc theo gói?
5. Nếu developer có direct Write vào `main`, còn rủi ro nào ngoài PR không?

### Bài D — Tối ưu và bảo mật

Một repo đang chạy unit tests giống nhau ở `default`, `pull-requests` và `triggers` khi có push. Step chứa secured variable của production nhưng cũng chạy trên feature branch. Hãy đề xuất:

- Tối giản selectors, loại bỏ runs không mang thêm bằng chứng.
- Chỉ cấp secret cho deployment environment phù hợp.
- Đánh giá code PR từ nguồn không tin cậy và lựa chọn runner.
- Tách unit test, security scan, build, staging và production.
- Xác định một build/status nào cần được merge check xem xét.
- Ghi nhận cách kiểm tra lại tiết kiệm build minutes mà không giảm an toàn.

### Bài E — Đọc lỗi pipeline

Một run có ba bước:

```text
Step 1: Install dependencies   PASSED
Step 2: Unit tests             FAILED
Step 3: Package                NOT RUN
```

Hãy tìm lệnh test thất bại và exit code trong log, xác minh commit SHA, điều tra khác biệt giữa local và CI, sửa code hoặc test hợp lệ rồi push commit mới. Không sửa YAML thành `npm test || true` để làm pipeline giả xanh.

## 21. Câu hỏi tự đánh giá

1. Bitbucket Pipelines thực hiện vai trò nào trong CI/CD trên Bitbucket Cloud?
2. Tệp cấu hình bắt buộc có tên gì và nằm ở đâu?
3. Phạm vi định nghĩa pipeline gắn chủ yếu với repository hay workspace?
4. Pipeline, step, stage và runner khác nhau như thế nào?
5. `default` khác `branches.main` ở điểm nào?
6. Một pull request pipeline kiểm tra bối cảnh nhánh đích bằng cách nào?
7. Vì sao một push trên branch có PR có thể tạo hai runs?
8. PR từ fork có tự kích hoạt pull-request pipeline như PR cùng repository không?
9. `tags` và `custom` phục vụ nhu cầu khác nhau nào?
10. `triggers` điều kiện mới khác selector truyền thống ở điểm nào?
11. Vì sao `image: node:22` không thích hợp cho mọi dự án?
12. Caches khác artifacts ở đâu?
13. Vì sao step thứ hai thường không tự thấy tệp do step trước tạo?
14. Khi nào cần self-hosted runner và ai chịu trách nhiệm bảo vệ nó?
15. Build xanh có nghĩa mọi kiểm tra bảo mật đều được thực hiện không?
16. Code Insights report `FAILED` có tự chặn merge trên Cloud không?
17. Muốn yêu cầu build xanh trước merge phải phối hợp cơ chế nào?
18. Vì sao phải so build status với source HEAD SHA?
19. `deployment: staging` có tự động thực hiện lệnh deploy không?
20. Tại sao secret production không nên sẵn có trong PR pipeline?
21. Secured variable có bảo đảm không thể bị lộ trong mọi trường hợp không?
22. OIDC giúp giảm nhu cầu giữ credential dài hạn như thế nào?
23. Hosted build minutes khác chi phí self-hosted runner ra sao?
24. Làm gì khi pipeline Pending lâu nhưng source code không thay đổi?
25. Một job bị fail vì mạng/runner có thể kết luận code sai không?

**Tiêu chí hoàn thành:** Người học mô tả được Pipelines như một dịch vụ CI/CD tích hợp Bitbucket Cloud, tạo và đọc một run cơ bản, chọn đúng sự kiện/ref cần test, phân biệt build evidence với quyết định merge, và nhận biết giới hạn chi phí, runner, quyền và bảo mật.

## 22. Checklist thiết kế pipeline cơ bản cho nhóm

### Trước khi viết YAML

- [ ] Xác định mục tiêu là verify, package hay deploy.
- [ ] Chỉ rõ repository, branch/PR/tag và các sự kiện kích hoạt.
- [ ] Phân biệt CI bắt buộc và tác vụ chỉ chạy thủ công.
- [ ] Chọn image/toolchain đáng tin, version phù hợp.
- [ ] Liệt kê dependencies, services và tài nguyên cần thiết.
- [ ] Xác định pipeline này sẽ tạo build status nào cho PR.
- [ ] Ghi rõ tiêu chí thất bại (test exit code, security threshold).

### Khi triển khai

- [ ] `bitbucket-pipelines.yml` ở root và được review như code.
- [ ] Start conditions không chồng lấn vô ý.
- [ ] Secrets không nằm trong YAML hoặc artifacts.
- [ ] Branch restrictions bảo vệ `main` và quy trình review YAML.
- [ ] Không cấp credential deploy production cho step PR không đáng tin.
- [ ] Artifact/cache paths phù hợp, không chứa dữ liệu nhạy cảm.
- [ ] Runner/môi trường được chọn theo trust và networking.
- [ ] Có giới hạn thời gian/resource và kế hoạch sử dụng build minutes.

### Khi quan sát và duy trì

- [ ] Kiểm tra commit SHA và nguyên nhân trigger của mỗi run.
- [ ] Đọc step đầu tiên thất bại và lỗi thật, không che bằng exit code 0.
- [ ] Theo dõi số runs trùng và quota.
- [ ] Đối chiếu build status với PR HEAD trước review.
- [ ] Kết hợp merge checks và quyền branch theo chính sách.
- [ ] Có đường chạy lại và xử lý flaky tests được kiểm soát.
- [ ] Rà lại image versions, dependencies, tokens và runner patches.
- [ ] Xác minh deployment permissions và quy trình rollback trước khi phát hành.

## 23. Tài liệu tham khảo chính thức

Tài liệu dưới đây dành cho **Bitbucket Cloud**, không sử dụng hướng dẫn Bitbucket Data Center thay thế:

- [Get started with Bitbucket Pipelines — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/get-started-with-bitbucket-pipelines/)
- [Configure your first pipeline — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/configure-your-first-pipeline/)
- [Configure bitbucket-pipelines.yml — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/configure-bitbucket-pipelinesyml/)
- [Pipeline start conditions — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/pipeline-start-conditions/)
- [Step options — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/step-options/)
- [Docker image options — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/docker-image-options/)
- [Pipeline artifacts — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/use-bitbucket-artifacts-in-step/)
- [Variables and secrets — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/)
- [Runners — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/runners/)
- [Configure a runner in bitbucket-pipelines.yml — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/configure-your-runner-in-bitbucket-pipelines-yml/)
- [Limitations of Bitbucket Pipelines — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/limitations-of-bitbucket-pipelines/)
- [Set up and monitor deployments — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-monitor-deployments/)
- [Deployment permissions — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/set-custom-deployment-permissions-for-your-environments/)
- [Integrate Pipelines with resource servers using OIDC — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/integrate-pipelines-with-resource-servers-using-oidc/)
- [Suggest or require checks before a merge — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/)
- [Pipeline start conditions for pull requests and forks — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/pipeline-start-conditions/)
- [Code Insights — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/code-insights/)

**Ghi nhớ:** **Bitbucket Pipelines** là nơi mô tả và thực thi CI/CD gắn với repository Bitbucket Cloud. `bitbucket-pipelines.yml` cho biết **khi nào chạy, chạy ở đâu và chạy lệnh gì**; build status/log là **bằng chứng**, không phải approval hoặc quyền merge. Muốn sử dụng an toàn trong nhóm, hãy kiểm soát **phạm vi event, tài nguyên runner, secrets, build minutes, chất lượng test và các merge checks/branch permissions độc lập** trước khi tự động hóa phát hành.
