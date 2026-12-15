# Tổ chức step, stage và bước chạy song song

Khi một pull request (PR) vào repository Bitbucket có nhiều thay đổi, một pipeline chỉ chạy hai lệnh `npm ci` và `npm test` sẽ sớm trở nên khó quản lý. Nhóm muốn **build một lần**, chạy **kiểm tra độc lập song song** để giảm thời gian chờ, sau đó **tổng hợp kết quả**, và chỉ khi sẵn sàng mới cho phép chạy một nhóm bước **staging** có kiểm soát. Trong Bitbucket Pipelines, ba cấu trúc thường dùng cho thiết kế này là **`step`**, **`stage`** và **`parallel`**. Chúng giải quyết các bài toán khác nhau, không phải ba cách viết thay thế cho nhau.

Bài thuộc chương **Pipeline nâng cao** của mô-đun **COLLABORATION_BITBUCKET**: cộng tác phát triển trên workspace, Git repository, phân quyền, branch, PR, code review, merge checks, Bitbucket Pipelines, webhook, runner và các biện pháp bảo mật phục vụ thay đổi mã/phát hành theo nhóm. Hướng dẫn áp dụng cho **Bitbucket Cloud Pipelines**; những ví dụ dựa trên **Docker steps** chạy trên hạ tầng Cloud hoặc Linux Docker runner. Trên Linux Shell, Windows/macOS runner, lệnh có thể chạy trên host với đặc điểm cách ly khác. Tên workspace, repository và dự án trong bài là giả định.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt step tuần tự, stage nhóm các step và parallel group chạy đồng thời.
2. Vẽ được luồng **build → kiểm tra song song → tổng hợp → duyệt triển khai** cùng các điểm chờ.
3. Viết đúng cú pháp YAML `- step:`, `- stage:`, `- parallel:` và `steps:` ở từng cấp.
4. Hiểu giới hạn: **stage không chứa parallel**, không có **parallel stages**, và step trong stage không thể kích hoạt `manual` riêng.
5. Phân biệt cấu hình chung ở stage, điều kiện `trigger: manual` cho stage và `deployment: staging`.
6. Sử dụng artifacts từ step trước cho các nhánh song song và gom artifacts sau khi nhóm kết thúc.
7. Dùng `BITBUCKET_PARALLEL_STEP`, `BITBUCKET_PARALLEL_STEP_COUNT` để chia test suite và hiểu `fail-fast`.
8. Phân tích thời gian chạy, số build minutes, giới hạn concurrency và cách tránh race condition.
9. Xử lý lỗi stage, một step trong nhóm parallel, deployment lock và rerun theo chính sách.
10. Tạo pipeline thực hành không triển khai thật, theo dõi tiến trình và trả lời câu hỏi kiểm tra.

## 2. So sánh step, stage và parallel

| Thành phần | Định nghĩa | Cách chạy các step con | Trường hợp sử dụng |
| --- | --- | --- | --- |
| **`step`** | Đơn vị thực thi có `script`, image, logs, trạng thái riêng. | Các lệnh trong `script` chạy tuần tự trong **một** step. | Cài/test/build, tạo artifact, chạy scanner. |
| **`stage`** | Nhóm **một hoặc nhiều step chạy tuần tự** và có thể chia sẻ thuộc tính nhóm. | **Step bên trong stage chạy lần lượt**, không phải đồng thời. | Nhóm Build and Test, chuỗi thao tác cùng môi trường staging, duyệt thủ công **toàn stage**. |
| **`parallel`** | Nhóm các step độc lập có thể chạy đồng thời. | Các step trong nhóm được lên lịch cùng lúc; bước tiếp theo **chờ cả nhóm kết thúc** theo quy tắc lỗi. | Chia unit tests, chạy lint và SAST, kiểm thử nhiều vùng độc lập. |

**Tư duy quan trọng:** `stage` tổ chức logic/chính sách dùng chung và đặc biệt hữu ích với **deployment environment**; `parallel` tập trung giảm thời gian chờ khi các việc **không phụ thuộc kết quả trung gian của nhau**. Hai loại này là **những phần tử ngang hàng trong pipeline YAML**, không lồng vào nhau.

```mermaid
flowchart TD
    A["Commit / PR event"]
    B["Stage Prepare<br/>Step 1: Validate<br/>Step 2: Build"]
    C["Parallel group"]
    D["Step: Unit tests A"]
    E["Step: Unit tests B"]
    F["Step: Security scan"]
    G["Step: Collect results"]
    H["Manual Stage: Review staging"]
    I["Step 1: Verify artifacts"]
    J["Step 2: Record approval"]
    A --> B --> C
    C --> D
    C --> E
    C --> F
    D --> G
    E --> G
    F --> G
    G --> H --> I --> J
```

Sơ đồ là **luồng logic**. Dấu mũi tên từ các step song song tới bước tổng hợp thể hiện **barrier**: bước tổng hợp chỉ bắt đầu sau khi nhóm parallel xử lý xong theo quy tắc đã cấu hình, không chạy ngay khi step nhanh nhất kết thúc.

## 3. Ôn cấu trúc bitbucket-pipelines.yml

File cấu hình được đặt tại **gốc Git repository**. Repository cần bật Pipelines, và trigger phải khớp để Bitbucket khởi tạo pipeline run. Ví dụ một luồng tuần tự đơn giản:

```yaml
image: alpine:3.20

pipelines:
  default:
    - step:
        name: Check repository
        script:
          - test -f bitbucket-pipelines.yml
    - step:
        name: Print revision
        script:
          - 'echo "Commit: $BITBUCKET_COMMIT"'
```

Step thứ hai bắt đầu sau step thứ nhất thành công; trên Docker runtime, hai step dùng **container riêng**. File/tệp tạm trong container đầu không tự chuyển sang container sau. Các cơ chế chung như `artifacts`, `caches`, variables hoặc storage ngoài giúp chuyển đúng dữ liệu cần thiết.

### 3.1. Hệ cây YAML: đặt block đúng vị trí

```text
pipelines:
  default:                 # danh sách phần tử pipeline
    - step: ...            # step tuần tự
    - stage:               # nhóm tuần tự
        name: ...
        steps:
          - step: ...
          - step: ...
    - parallel:            # nhóm đồng thời ở cùng cấp
        steps:
          - step: ...
          - step: ...
    - step: ...            # chạy sau nhóm parallel
```

Thụt lề chính xác đặc biệt quan trọng: `- step:` bên dưới `stage.steps` chỉ thuộc stage; `- step:` bên dưới `parallel.steps` thuộc parallel group; `- step:` nằm cùng cấp với `- stage:` là phần tử pipeline kế tiếp.

## 4. Step tuần tự: ranh giới làm việc và phụ thuộc dữ liệu

Một pipeline tuần tự thường có bước **Prepare**, **Build**, **Test**. Bước sau có thể cần đầu ra của bước trước:

```yaml
image: alpine:3.20

pipelines:
  default:
    - step:
        name: Generate metadata
        script:
          - mkdir -p shared
          - 'printf "commit=%s\n" "$BITBUCKET_COMMIT" > shared/commit.txt'
        artifacts:
          - shared/**

    - step:
        name: Read metadata
        script:
          - test -s shared/commit.txt
          - cat shared/commit.txt
```

Không có `artifacts`, bước sau không được bảo đảm nhìn thấy `shared/commit.txt`. Thông tin này nền tảng cho parallel group: nếu hai nhánh chạy đồng thời đều cần một output, phải tạo output **trước nhóm** (hoặc dùng storage ngoài đã kiểm soát), không đặt nó trong nhánh song song khác rồi đoán thời điểm đã hoàn thành.

### 4.1. Khi nào **không** nên tách thành nhiều step?

- Hai lệnh cần dùng chung một process/background server chỉ sống trong step hiện tại.
- Một công việc rất nhỏ, mỗi step mới thêm chi phí startup/clone/image.
- Các bước cần chia sẻ trạng thái filesystem chưa có quy trình artifact rõ ràng.
- Việc tách khiến bí mật hoặc thông tin trung gian phải chuyển qua artifact không an toàn.

Ngược lại, tách step giúp log/timeout/nguồn tài nguyên và trách nhiệm rõ ràng, đặc biệt khi test một vùng độc lập.

## 5. Stage: gom các step có chung mục đích

`stage` tạo **một nhóm bước thực thi tuần tự** có tên và các thuộc tính dùng chung. Đây không phải một container chung: từng step Docker trong stage vẫn là môi trường/container riêng.

### 5.1. Stage cơ bản có hai step

```yaml
image: alpine:3.20

pipelines:
  default:
    - stage:
        name: Validate repository
        steps:
          - step:
              name: Check pipeline file
              script:
                - test -f bitbucket-pipelines.yml
          - step:
              name: Show commit
              script:
                - 'echo "Validated: $BITBUCKET_COMMIT"'
```

Trình tự: Bitbucket bắt đầu stage; step **Check pipeline file** chạy và kết thúc, sau đó step **Show commit** mới bắt đầu. Nếu step đầu fail theo xử lý lỗi mặc định, stage/pipeline không tiếp tục như thể đã thành công.

**Không suy ra rằng stage được chạy trong một container duy nhất:** Trạng thái `export VAR=...`, file không khai báo artifact và process của step đầu **không tự được chuyển** sang step tiếp theo trong stage.

### 5.2. Stage và deployment environment

Stage đặc biệt hữu ích khi nhiều bước thuộc **cùng một deployment**:

```yaml
image: alpine:3.20

pipelines:
  branches:
    main:
      - step:
          name: Prepare package
          script:
            - mkdir -p dist
            - 'echo "placeholder build" > dist/summary.txt'
          artifacts:
            - dist/**

      - stage:
          name: Review staging readiness
          deployment: staging
          trigger: manual
          steps:
            - step:
                name: Check package
                script:
                  - test -s dist/summary.txt
            - step:
                name: Record smoke check
                script:
                  - 'echo "Sandbox check only; no deployment performed"'
```

Ví dụ **không triển khai ứng dụng thật**; nó cho thấy cách đặt `deployment: staging` ở **cấp stage**, khiến các step trong stage dùng cùng deployment context (biến theo môi trường, permissions và khóa môi trường nếu đã cấu hình). `trigger: manual` đặt ở **stage** khiến người được phép xác nhận **toàn nhóm**, không đặt ở step con.

Trong repository thật, deployment environment `staging` phải được cấu hình trong Bitbucket và những bước deploy sẽ cần credential, script và quyền thích hợp. Không coi `echo` trong ví dụ là triển khai thành công.

### 5.3. `deployment` và `environment` không hoàn toàn giống nhau

Bitbucket Cloud hỗ trợ các lựa chọn đặt context môi trường ở stage. Khác biệt quan trọng:

| Thuộc tính stage | Mục đích | Hiệu ứng cần hiểu |
| --- | --- | --- |
| `name` | Đặt tên nhóm trong Pipelines UI. | Không tự thiết lập quyền. |
| `steps` | Danh sách step tuần tự. | Mỗi step vẫn có logs/status riêng. |
| `deployment` | Gắn nhóm với **deployment environment**. | Các step trở thành deployment steps, có locking, deployment variables/permissions và tracking trên Deployments dashboard. |
| `environment` | Đặt **environment context** chung cho stage theo tính năng được hỗ trợ. | Chia sẻ variables/permissions của môi trường; không đánh đồng với việc đã thực thi triển khai. |
| `trigger: manual` | Đòi người dùng kích hoạt cả stage. | Không đặt manual ở step con và không dùng cho đơn vị đầu pipeline. |
| `condition` | Cho cả stage chạy theo điều kiện. | Không đặt các step conditional riêng bên trong stage. |
| `on-fail` | Quy định xử lý lỗi của stage trong phạm vi cho phép. | Không dùng để âm thầm bỏ qua kiểm tra bảo mật quan trọng. |

Khi một thuộc tính đã đặt ở stage, step con **không được override thuộc tính ấy**. Nếu cần hai môi trường deploy khác nhau, thiết kế **hai stage** hoặc các bước riêng, không đặt `deployment: staging` ở stage rồi cố ghi đè `deployment: production` trong một step con.

### 5.4. Tại sao deployment stage hữu ích?

- Nhóm các bước deploy, smoke test và kiểm tra tình trạng **cùng một môi trường** dưới một đơn vị logic.
- Dùng **deployment variables** chung cho các step; tránh lặp cấu hình.
- Giữ **deployment lock** trong suốt nhiều bước để pipeline khác không can thiệp cùng môi trường giữa chừng.
- Theo dõi lịch sử ở **Deployments** và xác định bước nào thất bại.
- Rerun hoặc redeploy theo điều kiện được hỗ trợ, thay vì tùy tiện gọi lại một bước đã dựa trên state cũ.

**Giới hạn về rerun:** Artifact phải còn hạn, và một step deployment stage chưa hoàn thành chỉ có thể được rerun theo quy tắc Bitbucket nếu chưa có deployment mới hơn vào cùng environment. Không dùng rerun một bước từ artifact cũ để ghi đè bản mới đã triển khai.

## 6. Giới hạn cấu trúc stage: những điều **không** được lồng

Tài liệu **Stage options** của Atlassian nêu rõ:

1. **Không hỗ trợ parallel stages.**
2. **Stage không chứa parallel groups.**
3. **Stage không chứa các step có `trigger: manual`**, nhưng chính stage được phép có `trigger: manual`.
4. **Stage không chứa các step có `condition` riêng**, nhưng chính stage có thể có `condition`.
5. Không cho **tắt artifact downloads** ở bên trong stage theo hạn chế hiện hành.
6. Step con **không override** thuộc tính cùng tên đã được đặt ở stage.
7. Giới hạn số step trong stage: **10 trên Free**, **100 trên Standard/Premium**, đồng thời vẫn tuân theo giới hạn tổng thể của pipeline.

### 6.1. Ví dụ sai: parallel lồng trong stage

```yaml
# KHÔNG HỢP LỆ — không dùng trên Bitbucket Cloud
pipelines:
  default:
    - stage:
        name: Tests
        steps:
          - parallel:
              steps:
                - step:
                    script:
                      - echo "A"
                - step:
                    script:
                      - echo "B"
```

Nếu muốn hai test chạy đồng thời, **đưa nhóm `parallel` ra cùng cấp pipeline với `stage`**:

```yaml
image: alpine:3.20

pipelines:
  default:
    - stage:
        name: Prepare inputs
        steps:
          - step:
              name: Validate repository
              script:
                - test -f bitbucket-pipelines.yml

    - parallel:
        steps:
          - step:
              name: Test A
              script:
                - echo "Independent test A"
          - step:
              name: Test B
              script:
                - echo "Independent test B"
```

**Mẹo thiết kế:** Muốn đặt tên “Test” cho parallel group như một stage? Hãy xem nhóm `parallel` là **một khối kiểm thử độc lập**, đặt tên rõ cho từng step và thể hiện nhóm trong tài liệu kỹ thuật; **đừng cố lồng stage** trái schema.

### 6.2. Ví dụ sai: step manual bên trong stage

```yaml
# KHÔNG HỢP LỆ — trigger manual ở step con của stage
pipelines:
  default:
    - stage:
        name: Gated stage
        steps:
          - step:
              name: Pause here
              trigger: manual
              script:
                - echo "Needs confirmation"
```

**Sửa:** Đặt `trigger: manual` ở **cấp stage** và bảo đảm stage không phải phần tử đầu tiên của pipeline:

```yaml
image: alpine:3.20

pipelines:
  default:
    - step:
        name: Build prerequisite
        script:
          - echo "Ready"
    - stage:
        name: Manually approved checks
        trigger: manual
        steps:
          - step:
              name: Confirm artifact
              script:
                - echo "Approval received"
```

## 7. Parallel: cho các step độc lập chạy đồng thời

`parallel` nhóm các step có thể chạy cùng lúc nhằm giảm **elapsed time**. Nó **không** gộp chúng thành một container. Mỗi step có môi trường, logs, exit status và artifacts riêng.

### 7.1. Mẫu đơn giản

```yaml
image: alpine:3.20

pipelines:
  default:
    - step:
        name: Prepare
        script:
          - echo "Prepared"

    - parallel:
        steps:
          - step:
              name: Validate YAML
              script:
                - test -f bitbucket-pipelines.yml
          - step:
              name: Read Git commit
              script:
                - 'echo "SHA: $BITBUCKET_COMMIT"'

    - step:
        name: Completed checks
        script:
          - echo "Parallel group completed successfully"
```

Step **Completed checks** chỉ chạy sau khi nhóm `parallel` hoàn tất thành công theo chiến lược lỗi. Nếu một step đỏ theo mặc định, pipeline không tự chạy tiếp như thể tất cả đã pass.

### 7.2. Parallel không bảo đảm “khởi chạy cùng một mili-giây”

Bitbucket có thể khởi động các step cùng nhóm ở thời điểm gần nhau, nhưng **lịch thực tế** chịu ảnh hưởng queue, số concurrent steps workspace được phép, thời gian pull image, clone và runner availability. Dù có parallel, step B có thể bắt đầu trễ hơn step A. Vì vậy **không thiết kế phụ thuộc thời điểm** hoặc nghĩ rằng B sẽ đọc file vừa tạo bởi A.

### 7.3. Cắt suite kiểm thử bằng chỉ số parallel

Trong mỗi step thuộc parallel group, Bitbucket cung cấp biến:

- `BITBUCKET_PARALLEL_STEP`: chỉ số step **bắt đầu từ 0**.
- `BITBUCKET_PARALLEL_STEP_COUNT`: **tổng số step trong nhóm**.

Ví dụ bash/sh trong ứng dụng có script `ci/run-shard.sh`:

```yaml
image: node:22-bookworm

pipelines:
  pull-requests:
    "**":
      - parallel:
          steps:
            - step:
                name: Test shard 1
                script:
                  - npm ci
                  - sh ./ci/run-shard.sh
            - step:
                name: Test shard 2
                script:
                  - npm ci
                  - sh ./ci/run-shard.sh
            - step:
                name: Test shard 3
                script:
                  - npm ci
                  - sh ./ci/run-shard.sh
```

Script giả định `ci/run-shard.sh` phải đọc `BITBUCKET_PARALLEL_STEP` và `BITBUCKET_PARALLEL_STEP_COUNT` rồi **phân nhóm test theo quy tắc ổn định**. Ba step đều chạy cùng một script nhưng nhận chỉ số khác nhau.

**Đừng nhân số test lên ba lần** bằng cách gọi toàn bộ suite trong cả ba step. Nếu script chưa hỗ trợ sharding, ví dụ trên chỉ làm test trùng và tốn tài nguyên.

### 7.4. Minh họa phân chia ổn định

Giả sử có 12 bộ test đánh số 0–11 và ba step; phân theo phần dư:

```text
shard index 0: 0, 3, 6, 9
shard index 1: 1, 4, 7, 10
shard index 2: 2, 5, 8, 11
```

Quy tắc đơn giản là **index test % total shards = BITBUCKET_PARALLEL_STEP**. Trong thực tế nên cân bằng theo thời gian chạy lịch sử và tránh chia hai test dùng cùng database/test resource mà không cô lập.

## 8. Artifacts và cache trong nhóm parallel

### 8.1. Artifacts tạo **trước** parallel

Một bước build tạo `dist/**`, sau đó hai kiểm tra song song cần đọc cùng đầu ra:

```yaml
image: alpine:3.20

pipelines:
  default:
    - step:
        name: Create shared package
        script:
          - mkdir -p dist
          - 'echo "build from $BITBUCKET_COMMIT" > dist/build.txt'
        artifacts:
          - dist/**

    - parallel:
        steps:
          - step:
              name: Check package A
              script:
                - test -s dist/build.txt
          - step:
              name: Check package B
              script:
                - grep -q "build from" dist/build.txt
```

Hai step cùng nhóm có thể **tải artifact từ step trước nhóm**. Điều này **khác** việc một nhánh song song đọc artifact mới tạo bởi nhánh khác trong chính nhóm.

### 8.2. Artifacts tạo **trong** parallel

```yaml
image: alpine:3.20

pipelines:
  default:
    - parallel:
        steps:
          - step:
              name: Checks A
              script:
                - mkdir -p results/a
                - echo PASS > results/a/summary.txt
              artifacts:
                - results/a/**

          - step:
              name: Checks B
              script:
                - mkdir -p results/b
                - echo PASS > results/b/summary.txt
              artifacts:
                - results/b/**

    - step:
        name: Aggregate
        script:
          - cat results/a/summary.txt
          - cat results/b/summary.txt
```

Sau nhóm parallel, step **Aggregate** có thể nhận **tổng hợp artifacts** của các step đã xuất file. **Trong lúc** nhóm đang chạy, Checks B không được dựa vào artifact do Checks A đang tạo.

### 8.3. Tránh artifact cùng đường dẫn

Nếu hai step song song đều ghi `results/report.json` rồi khai báo artifact giống nhau, khi hợp nhất artifacts có **xung đột đường dẫn**. Theo tài liệu Cloud, trên từng file trùng đường dẫn, giá trị từ **step đứng sau trong YAML** thắng; điều này **không có nghĩa** file của step chạy nhanh hay hoàn thành cuối sẽ thắng.

Vì vậy:

- Dùng thư mục riêng `results/unit/`, `results/integration/`, `results/security/` cho mỗi step.
- Nếu cần một report tổng hợp, tạo trong **step tuần tự sau parallel**.
- Không cho nhiều step đồng thời ghi cùng một object/key ở storage ngoài mà không có locking/versioning.
- Hạn chế artifacts chứa secret, token, key hoặc dữ liệu khách hàng.

### 8.4. Cache không thay artifacts

**Artifacts:** chuyển output có ý nghĩa giữa các step **trong pipeline**.  
**Caches:** tăng tốc cài dependencies qua các bước/lượt chạy, có thể cache miss, hết hạn hoặc bị vô hiệu hóa.

Cache không phải cơ chế đồng bộ giữa các step parallel. Nếu hai step cùng dùng một key cache, không dựa vào đó để trao đổi file đang được một step khác ghi. Mỗi step nên hoạt động đúng ngay cả khi cache rỗng.

## 9. Xử lý lỗi trong parallel: fail-fast và on-fail

### 9.1. `fail-fast` hoạt động thế nào?

Mặc định `fail-fast: false`: khi một step thất bại, những step song song khác **có thể tiếp tục đến khi xong**, giúp thu thập đầy đủ kết quả. Tuy nhiên pipeline vẫn được đánh dấu thất bại nếu có step bắt buộc fail theo chính sách mặc định.

Với `fail-fast: true` tại nhóm, khi một step fail, Bitbucket có thể **dừng cưỡng bức** các step còn đang chạy trong nhóm để tiết kiệm tài nguyên/thời gian:

```yaml
image: alpine:3.20

pipelines:
  default:
    - parallel:
        fail-fast: true
        steps:
          - step:
              name: Validate syntax
              script:
                - test -f bitbucket-pipelines.yml
          - step:
              name: Test input
              script:
                - test -s bitbucket-pipelines.yml
```

**Đừng nhầm:** `fail-fast: true` không phải yêu cầu “tất cả step phải pass”; nó điều khiển **dừng sớm những step còn chạy** khi có lỗi. Chế độ mặc định vẫn có thể khiến toàn pipeline fail nhưng giữ các step khác chạy đến hết.

### 9.2. Override ở một step trong nhóm

Khi nhóm `fail-fast: true`, Bitbucket hỗ trợ đặt `fail-fast: false` trên một step cụ thể để cho step đó tiếp tục chạy nếu step khác fail:

```yaml
image: alpine:3.20

pipelines:
  default:
    - parallel:
        fail-fast: true
        steps:
          - step:
              name: Critical unit tests
              script:
                - test -f bitbucket-pipelines.yml
          - step:
              name: Collect diagnostics
              fail-fast: false
              script:
                - echo "Collecting non-sensitive diagnostics"
```

Tuy vậy, nếu **chính step Collect diagnostics** fail và chính sách error thông thường vẫn áp dụng, pipeline có thể bị ảnh hưởng. `fail-fast: false` **không tự đánh dấu lỗi là được bỏ qua**.

### 9.3. `on-fail` khác `fail-fast`

Bitbucket Cloud có tùy chọn `on-fail` cho một số step, parallel group hoặc stage:

| Cấu hình | Ý nghĩa | Rủi ro nếu dùng sai |
| --- | --- | --- |
| `strategy: fail` | Lỗi làm workflow dừng/thất bại theo mặc định. | Phù hợp với test quan trọng. |
| `strategy: retry` | Tự thử lại step theo `maxRetryCount` trong giới hạn cho phép. | Che test flaky hoặc nhân tác dụng phụ nếu step không idempotent. |
| `strategy: ignore` | Step có thể hiển thị Failed nhưng toàn pipeline tiếp tục. | **Nguy hiểm** nếu dùng cho SAST/unit test bắt buộc. |
| `fail-fast: true` | Dừng các step song song còn đang chạy khi một step fail. | Có thể mất log/test result từ các step chưa hoàn tất. |

Theo tài liệu Step options, `on-fail: strategy: retry/ignore` **không tương thích với `fail-fast`** trên cùng step hoặc các step khác trong cùng parallel group. **Không phối cả hai** để mong có semantics vừa tự retry vừa dừng ngay cả nhóm.

Ví dụ một step có retry (trong pipeline **tuần tự**, không có fail-fast):

```yaml
image: alpine:3.20

pipelines:
  default:
    - step:
        name: Retryable external check
        on-fail:
          strategy: retry
          maxRetryCount: 2
        script:
          - test -f bitbucket-pipelines.yml
```

Chỉ sử dụng retry nếu step **an toàn chạy lại** và lỗi có khả năng tạm thời. Không tự động retry thao tác tạo release/tag hoặc thay đổi production mà chưa có kiểm tra idempotency.

### 9.4. Tại sao cần phân biệt error và test failure?

Nếu unit tests fail vì lỗi mã, thường nên **fail** và sửa mã. Nếu external dependency registry timeout, có thể xem xét retry có giới hạn. Nếu scanner bảo mật không chạy được, **không được đánh dấu Passed** chỉ vì báo cáo không tạo được. CI dùng làm merge gate phải bảo toàn kết quả lỗi để PR được review đúng.

## 10. Thời gian chạy, số build minutes và concurrency

Chạy song song thường giúp giảm **thời gian người dùng chờ**, nhưng không phải lúc nào cũng giảm chi phí.

### 10.1. Ví dụ tính gần đúng

Giả sử có một bước chuẩn bị 2 phút và ba bộ test độc lập, thời gian lần lượt 4, 6, 5 phút:

| Cấu trúc | Thời gian chờ ước tính | Tổng thời lượng step ước tính |
| --- | ---: | ---: |
| Tuần tự: Prepare → A → B → C | 2 + 4 + 6 + 5 = **17 phút** | **17 phút** |
| Prepare → parallel(A,B,C) | 2 + max(4,6,5) = **8 phút** | **17 phút** |

Đây là **mô hình lý tưởng**, chưa tính startup, clone, download cache, build queue hoặc giới hạn runner. Bitbucket tính build minutes theo thời lượng các step; parallel giúp giảm thời gian trôi qua, không tự giảm tổng số build minutes.

### 10.2. Giới hạn của workspace và pipeline

Theo tài liệu Parallel step options hiện hành:

- Một **pipeline** có tối đa **100 step**, tính cả các step nằm trong parallel group.
- Một **stage** có tối đa 10 step trên Free và 100 step trên Standard/Premium.
- Tổng số step chạy đồng thời trong workspace **phụ thuộc gói**. Tài liệu hiện nêu Free tối đa 10 và Standard/Premium tối đa 600 concurrent steps trên nhiều pipelines; bước vượt ngưỡng có thể fail.
- Parallel group cũng chịu giới hạn môi trường: các **deployment environments trong cùng parallel set phải thuộc cùng loại** (ví dụ cùng loại test), không trộn test và production trong một nhóm.

Con số và chính sách gói có thể đổi; kiểm tra tài liệu và gói workspace trước khi thiết kế hàng trăm nhánh chạy đồng thời.

### 10.3. Khi parallel có thể làm hệ thống chậm hơn

- Mỗi step cần clone source, pull image và cài dependency riêng.
- Tất cả step đua nhau truy cập cùng database/API thử nghiệm; test gây race condition.
- Runner/cơ sở dữ liệu bị nghẽn; tăng parallelism nhưng throughput không tăng.
- Build minutes tăng do cùng suite bị chạy lặp thay vì shard thực sự.
- Artifacts lớn từ từng nhánh làm upload/download tốn thời gian.
- Các step có nhiều kết quả cache xung đột hoặc job ghi chung một state.

**Tối ưu đúng:** Đo thời gian từng test/step, chia suite cân đối, chuẩn bị artifact dùng chung trước nhóm, cô lập test data, giới hạn concurrency hợp lý và tránh chạy deployment song song lên cùng môi trường khi không có chính sách điều phối.

## 11. Manual stage và kiểm soát triển khai

### 11.1. Điều kiện manual

Theo Stage options:

- `trigger: manual` đặt tại **stage** hoặc step tuần tự phù hợp, **không** đặt trong step của stage.
- **Phần tử đầu pipeline không thể là manual step/stage**. Nếu muốn toàn bộ pipeline được kích hoạt thủ công, dùng **`custom` pipeline**.
- Manual step/stage chỉ được chạy **theo thứ tự** và sau khi phần tử trước đã thành công.
- Người kích hoạt cần **Write permission** trên repository; ngoài ra deployment permissions có thể giới hạn thêm.
- Manual stage chờ lệnh từ UI; không tự động chạy chỉ vì trước nó pass.
- Artifacts có thời gian lưu thường **14 ngày**; nếu manual stage phụ thuộc artifact đã hết hạn, không thể tiếp tục theo cách cũ.

### 11.2. Lịch triển khai không chỉ do manual gate

Trên **Bitbucket Cloud Premium**, deployment permissions có thể giới hạn người hoặc branch được deploy. Sử dụng `deployment: staging` hay `deployment: production` đúng môi trường và chú ý thứ tự loại **test → staging → production** trong pipeline. Manual gate đơn lẻ **không thay** review PR, branch restrictions, approval, kiểm thử bảo mật hoặc kiểm soát credentials.

Đối với một **deployment stage**, Bitbucket có thể giữ lock môi trường suốt các step của stage, tránh một pipeline khác deploy cùng môi trường chen giữa Deploy và Smoke test. Nếu pipeline khác muốn deploy vào cùng environment trong khi đang có deployment in-progress, nó có thể bị pause/chờ theo tính năng concurrency của sản phẩm.

### 11.3. Rerun và trạng thái cũ

Khi stage có deployment thất bại:

1. Xác định **step** nào fail và artifact nào đang dùng.
2. Kiểm tra đã có deployment mới hơn vào cùng environment chưa.
3. Chỉ **rerun bước chưa hoàn thành** nếu Bitbucket cho phép và artifacts còn hiệu lực.
4. Nếu cần redeploy một stage đã thành công, tuân theo quy trình **rerun toàn stage** và yêu cầu phê duyệt.
5. Không tự sửa deployment records hoặc dùng token Admin để bỏ qua lock.

Nếu một stage đang chờ thủ công đã quá hạn artifact hoặc không còn phù hợp commit hiện tại, hãy chạy lại pipeline mới với commit và artifacts được xác minh.

## 12. Pipeline kết hợp step, stage và parallel có thể chạy trên sandbox

Đây là ví dụ **end-to-end** cho repository thử nghiệm chỉ cần có `bitbucket-pipelines.yml`. Nó cố ý không gọi mạng ngoài, không cần Node.js, không deploy và không chứa secret. Dùng image `alpine:3.20` để người học tập trung vào luồng thực thi.

```yaml
image: alpine:3.20

pipelines:
  default:
    - stage:
        name: Prepare inputs
        steps:
          - step:
              name: Check repository
              script:
                - test -f bitbucket-pipelines.yml
                - 'echo "Pipeline commit: $BITBUCKET_COMMIT"'

          - step:
              name: Create shared metadata
              script:
                - mkdir -p shared
                - 'printf "sha=%s\n" "$BITBUCKET_COMMIT" > shared/commit.txt'
                - test -s shared/commit.txt
              artifacts:
                - shared/**

    - parallel:
        fail-fast: true
        steps:
          - step:
              name: Validate metadata copy A
              script:
                - test -s shared/commit.txt
                - mkdir -p results/a
                - echo PASS > results/a/status.txt
              artifacts:
                - results/a/**

          - step:
              name: Validate metadata copy B
              script:
                - test -s shared/commit.txt
                - mkdir -p results/b
                - echo PASS > results/b/status.txt
              artifacts:
                - results/b/**

    - step:
        name: Aggregate checks
        script:
          - test -s results/a/status.txt
          - test -s results/b/status.txt
          - grep -qx PASS results/a/status.txt
          - grep -qx PASS results/b/status.txt
          - echo "Both independent checks passed"

    - stage:
        name: Manual final inspection
        trigger: manual
        steps:
          - step:
              name: Inspect the commit
              script:
                - test -s shared/commit.txt
                - cat shared/commit.txt

          - step:
              name: Finish sandbox exercise
              script:
                - echo "No deployment or release has happened"
```

### 12.1. Giải thích cấu trúc

1. **Stage Prepare inputs** gồm hai step tuần tự: kiểm tra input rồi tạo artifact `shared/commit.txt`.
2. **Parallel group** gồm hai step độc lập; cả hai đọc artifact `shared/**` đã được stage trước xuất ra.
3. Mỗi nhánh sinh file riêng `results/a/status.txt` hoặc `results/b/status.txt`, tránh ghi đè.
4. **Aggregate checks** chỉ bắt đầu sau khi cả hai nhánh thành công; nó nhận artifacts của cả hai nhánh và xác minh kết quả.
5. **Manual final inspection** chỉ chạy khi người có quyền bấm kích hoạt sau phần trước pass; hai step con trong stage vẫn là tuần tự.
6. Kết thúc example **không làm deployment**. Nó minh họa `manual` ở stage chứ không cấp quyền release.

### 12.2. Điều gì được chia sẻ và không được chia sẻ?

| Dữ liệu | Step/khối tạo | Ai dùng được? | Cơ chế |
| --- | --- | --- | --- |
| `shared/commit.txt` | Stage Prepare | Cả hai parallel steps và các step sau | **Artifact của step trước**. |
| `results/a/status.txt` | Parallel step A | Aggregate và step sau (không phải B khi B đang chạy) | **Artifact A**. |
| `results/b/status.txt` | Parallel step B | Aggregate và step sau (không phải A khi A đang chạy) | **Artifact B**. |
| `export TEMP=x` nếu thêm trong A | Step A | Chỉ A theo mặc định | Biến shell cục bộ của step. |
| File không khai báo artifact | Step chứa file | Không tự thấy ở step sau | Container độc lập. |
| Deployment variables của môi trường | Stage có deployment context phù hợp | Những step trong context được phép | Bitbucket environment/permission config. |

### 12.3. Nếu cần đổi tên thành pipeline dành cho PR

Ví dụ trên đang ở `pipelines.default` để người học chỉ cần push branch sandbox. Sau khi đã test, có thể chuyển nguyên danh sách các step/stage/parallel sang **`pipelines.pull-requests."**"`** nếu muốn kiểm tra PR, nhưng phải cân nhắc:

- Một push trên source branch có PR Open có thể khởi chạy **cả branch/default pipeline và PR pipeline** nếu định nghĩa chồng lấn.
- PR pipeline có ngữ cảnh source/destination riêng; build status phải gắn đúng commit mà merge check dùng.
- Không nên đặt **manual deployment production** trong pipeline chạy trên mã PR chưa review.
- Những quy tắc branch restrictions và merge checks có thể quyết định khi nào PR được phép merge.

## 13. Thực hành: đo thứ tự, kiểm chứng barrier và xử lý lỗi

### 13.1. Chuẩn bị

Sử dụng repository sandbox có quyền Write, ví dụ `acme-eng/pipeline-advanced-lab`. Trước khi sửa YAML, bảo đảm không có pipeline triển khai production đang phụ thuộc file đó. Mỗi người làm trên branch riêng như `feature/ci-stage-parallel-demo`.

1. Bật Pipelines nếu repository sandbox chưa bật.
2. Tạo `bitbucket-pipelines.yml` ở gốc repo với cấu hình phần 12.
3. Commit/push lên branch thử.
4. Mở **Pipelines**, chọn run mới và xác định tên stage/parallel/step trên giao diện.
5. Quan sát log step **Check repository**, **Create shared metadata**, hai nhánh parallel và **Aggregate checks**.
6. Xác nhận artifacts `shared/commit.txt`, `results/a/status.txt`, `results/b/status.txt`.
7. Sau khi phần tự động pass, kích hoạt **Manual final inspection** bằng tài khoản được phép.
8. Ghi thời điểm từng step bắt đầu/kết thúc và so sánh với thứ tự dự kiến.

### 13.2. Bảng quan sát

| Mục | Kỳ vọng | Bằng chứng |
| --- | --- | --- |
| Check repository | Chạy đầu tiên trong stage Prepare. | Start/end timestamps, log. |
| Create shared metadata | Chạy sau Check repository. | File artifact, log step. |
| Parallel A và B | Cùng thuộc nhóm parallel; có thể overlap thời gian. | Timeline step và log. |
| Artifact shared | Được cả A và B đọc. | `test -s shared/commit.txt` pass. |
| Artifacts riêng | A tạo `results/a`, B tạo `results/b`. | Aggregate đọc đủ hai file. |
| Aggregate checks | Chỉ chạy sau nhóm parallel hợp lệ. | Timestamp và nội dung PASS. |
| Manual stage | Ở trạng thái cần người kích hoạt. | UI manual stage; user có Write. |
| Hai step manual stage | Chạy tuần tự sau khi bấm kích hoạt cả stage. | Thời gian/log riêng. |
| Deploy | **Không triển khai thật**. | Log chỉ in thông điệp sandbox. |

### 13.3. Thử lỗi có kiểm soát

Trên **một branch thử riêng**, sửa câu lệnh của parallel step A thành `exit 1` (hoặc thêm `exit 1` sau lệnh test):

- Nếu nhóm `fail-fast: true`, step B còn đang chạy có thể bị dừng khi A fail; nếu B đã kết thúc thì không có gì để dừng.
- Aggregate không chạy theo đường thành công mặc định.
- Manual stage phía sau không sẵn sàng như khi tất cả điều kiện trước đã pass.
- Pipeline báo trạng thái failed và người học tìm đúng step gây lỗi trong log.

Tiếp tục thử đổi `fail-fast: false` và quan sát các step khác vẫn có cơ hội hoàn tất, nhưng **pipeline không thành công** khi có step bắt buộc fail. Không đặt `on-fail: ignore` vào kiểm thử bảo mật hoặc điều kiện release chỉ để được pipeline xanh.

### 13.4. Câu hỏi phản biện

1. Khi A và B cùng bắt đầu, tại sao B không đọc được `results/a/status.txt` ngay lập tức?
2. Vì sao `results/a` và `results/b` cần đường dẫn riêng?
3. Nếu bật fail-fast, log kiểm thử còn lại có thể bị ảnh hưởng thế nào?
4. Vì sao manual stage cần nằm sau ít nhất một phần tử tự động?
5. Có thể đổi `stage: Prepare inputs` thành `parallel` để hai step con chạy đồng thời không, nếu step hai cần artifact từ step một?

## 14. Áp dụng vào dự án Node.js có PR review

Giả sử nhóm `PAYMENTS` có repository `checkout-api`, `package-lock.json`, script `lint`, `test` và `build` trong `package.json`. Một thiết kế hợp lý:

```yaml
image: node:22-bookworm

pipelines:
  pull-requests:
    "**":
      - step:
          name: Install and build
          script:
            - npm ci
            - npm run build
          artifacts:
            - dist/**

      - parallel:
          fail-fast: false
          steps:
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
            - step:
                name: Inspect built files
                script:
                  - test -d dist
                  - find dist -type f

      - stage:
          name: Post-test checks
          steps:
            - step:
                name: Verify manifest
                script:
                  - test -f package-lock.json
            - step:
                name: Summarize
                script:
                  - 'echo "PR checks completed for $BITBUCKET_COMMIT"'
```

**Điều kiện để chạy được:** Các script `lint`, `test`, `build` thực sự tồn tại, `npm ci` có lockfile tương ứng và `npm run build` tạo `dist`. Nếu build ra `build/` hoặc `target/`, thay đúng artifact glob và kiểm tra. Nhóm dùng Docker runtime trên Bitbucket Cloud hoặc Linux Docker runner phù hợp.

Đoạn trên đặt `fail-fast: false` để quan sát **đầy đủ** lint và unit-test errors trong PR, thay vì dừng nhánh còn lại khi một test lỗi. Không dùng `on-fail: ignore` để bỏ qua lỗi. Nếu cần SAST, thêm một step song song chạy scanner đã cấu hình đúng; report Code Insights giúp reviewer đọc findings nhưng cần CI build status/merge check nếu muốn chặn merge khi security policy không đạt.

**Tách CI khỏi deployment:** không chạy deployment production tự động từ source branch PR chỉ vì các test trên pass. Sau merge vào nhánh được bảo vệ, dùng pipeline/stage phát hành riêng có quyền môi trường, manual gate nếu cần và kiểm soát secrets.

## 15. Sự cố thường gặp và cách chẩn đoán

| Dấu hiệu | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| YAML không chấp nhận `parallel` trong `stage.steps` | **Không hỗ trợ parallel bên trong stage**. | Đưa `parallel` ra cùng cấp với stage. |
| YAML không chấp nhận `trigger: manual` ở step con | Stage không chứa manual steps riêng. | Đặt manual tại stage; bảo đảm stage không đứng đầu. |
| Bước đầu pipeline bị báo không hỗ trợ manual | Manual step/stage không được là phần tử đầu. | Đặt một bước tự động trước hoặc dùng `custom` pipeline. |
| Step B song song không thấy file A vừa tạo | Hai step chạy độc lập, không truyền artifact giữa sibling cùng nhóm. | Tạo artifact trước nhóm hoặc dùng storage bên ngoài có đồng bộ phù hợp. |
| Aggregate thiếu một số kết quả | Một nhánh fail, không tạo artifact, hoặc glob sai. | Kiểm tra log/artifact từng step và chiến lược fail-fast. |
| Report từ parallel bị ghi đè | Hai step cùng tạo file dưới cùng path. | Dùng thư mục riêng, tổng hợp tuần tự sau nhóm. |
| Một test fail khiến nhánh khác dừng | `fail-fast: true` hoặc chính sách lỗi. | Kiểm tra cấu hình, tách test có giá trị log độc lập và chọn fail-fast phù hợp. |
| Step fail nhưng pipeline vẫn xanh | `on-fail: ignore` hoặc script che exit code bằng `|| true`. | Bỏ cấu hình ignore cho test bắt buộc, truyền đúng exit status. |
| Không thể dùng retry với fail-fast | `on-fail: retry/ignore` không tương thích trong cùng parallel group có fail-fast. | Tách công việc hoặc chọn chính sách lỗi nhất quán. |
| Parallel không rút ngắn thời gian | Runner queue, cài dependencies lặp, test không được shard hoặc DB nghẽn. | Đo startup/step duration, dùng cache hợp lý, cô lập test data. |
| Workspace bị giới hạn parallelism | Vượt concurrency limit theo gói hoặc thiếu runners. | Giảm số nhánh đồng thời, kiểm tra quota và runner availability. |
| Stage deployment bị khóa/chờ | Có deployment khác đang dùng cùng environment. | Xem Deployments dashboard và luồng in-progress; không bypass bằng token Admin. |
| Không chạy được manual stage | Chưa đạt bước trước, thiếu Write/permission, artifact hết hạn. | Kiểm tra tiến trình, quyền, thời hạn artifacts và commit. |
| Rerun một deployment step bị từ chối | Có deployment mới hơn cùng environment hoặc artifact không còn. | Dùng quy trình redeploy thích hợp, tránh dùng output cũ. |
| Một step không thấy biến từ step trước | Mỗi Docker step có môi trường riêng. | Sử dụng variables/output-variables hoặc artifact cho dữ liệu không nhạy cảm. |
| Hai pipeline chạy sau một push | `default`/`branches` và `pull-requests` cùng khớp. | Kiểm tra start conditions và mục đích CI, tránh nhân đôi không cần. |
| Một parallel step dùng deployment production cạnh step test | Deployment environment types trong parallel set phải cùng loại. | Tách deployment production thành stage/step độc lập sau test. |
| Đổi stage-level deployment tại step con không được | Không được override thuộc tính đã đặt ở stage. | Tách stage hoặc điều chỉnh context ở cấp stage. |

### 15.1. Trình tự điều tra

1. Xác định run, commit, branch/PR và YAML đang được sử dụng.
2. Xem **cấu trúc**: step, stage hay parallel ở cấp nào; có lồng cấu trúc bị cấm không?
3. Xem **status và thời điểm** của từng step, artifact upload/download.
4. Xác minh dependencies có sẵn **trước** khi step song song bắt đầu.
5. Kiểm tra `fail-fast`, `on-fail` và exit code thực tế.
6. Kiểm tra runner capacity, image pull, Git clone và cache.
7. Nếu có deployment, xem environment lock, permissions và lịch sử triển khai.
8. Khi sửa, thử lại trên sandbox hoặc branch test trước khi sửa pipeline dùng cho release.

## 16. Checklist thiết kế trước khi áp dụng thực tế

- [ ] Mỗi step có một trách nhiệm rõ, tên logs dễ hiểu.
- [ ] Step phụ thuộc đầu ra được đặt **sau** step tạo artifact.
- [ ] Stage chỉ chứa **step tuần tự**; không lồng `parallel` hoặc manual step riêng.
- [ ] Parallel group chỉ chứa các step **độc lập**, không dựa vào file mới tạo từ sibling.
- [ ] Phần tử đầu pipeline không đặt `trigger: manual`.
- [ ] Thuộc tính `deployment`/`environment` đặt đúng stage, step không override thuộc tính chung.
- [ ] Artifacts được đặt tên riêng theo mỗi parallel step; không ghi đè cùng đường dẫn.
- [ ] Caches không được dùng thay cho cơ chế chia sẻ artifact/state.
- [ ] `fail-fast` được quyết định theo ưu tiên: dừng sớm hay thu thập đủ log.
- [ ] `on-fail: ignore` không áp dụng cho unit test/SAST/deploy gate bắt buộc.
- [ ] Tổng số step và concurrency nằm trong giới hạn gói và runner.
- [ ] Tách deployment permissions, manual approval và secrets khỏi PR build chưa tin cậy.
- [ ] Khi manual stage phụ thuộc artifact, xem thời hạn lưu và điều kiện rerun.
- [ ] Đã kiểm tra branch/PR trigger để tránh pipeline không chạy hoặc chạy trùng.
- [ ] Thử trên sandbox, quan sát đúng thứ tự step, artifact, status và logs.

## 17. Câu hỏi tự kiểm tra

**Câu 1.** Stage có giống parallel group không?  
**Đáp án:** Không. `stage` gom các step **tuần tự** và có thể chia sẻ thuộc tính; `parallel` cho các step chạy đồng thời.

**Câu 2.** Trong Bitbucket Cloud, có đặt `parallel` bên trong `stage.steps` được không?  
**Đáp án:** Không. Đặt stage và parallel ở **cùng cấp pipeline**.

**Câu 3.** Có thể chạy hai stage song song bằng cách đặt `stage` trong `parallel.steps` không?  
**Đáp án:** Không. Atlassian hiện không hỗ trợ **parallel stages**.

**Câu 4.** Một stage có ba step có phải dùng cùng một container không?  
**Đáp án:** Không trên Docker runtime; mỗi step vẫn có container riêng, chạy tuần tự.

**Câu 5.** Muốn xác nhận thủ công toàn nhóm staging gồm ba step, đặt `trigger: manual` ở đâu?  
**Đáp án:** Ở **stage**, không đặt ở các step con.

**Câu 6.** Có thể để manual stage là phần tử đầu tiên của pipeline `default` không?  
**Đáp án:** Không. Phần tử đầu phải tự động; nếu muốn chủ động khởi chạy toàn pipeline, dùng `custom`.

**Câu 7.** Parallel step A tạo `results/a.txt`; step B cùng nhóm có tự đọc được file ấy không?  
**Đáp án:** Không. Artifacts từ step trước nhóm mới có thể cung cấp cho cả nhóm; artifacts do sibling tạo chỉ sẵn sàng cho step **sau** nhóm theo cơ chế hỗ trợ.

**Câu 8.** Hai parallel steps cùng xuất `report.json`, bản nào được dùng?  
**Đáp án:** Có nguy cơ ghi đè; Cloud quy định step xuất hiện **sau trong YAML** thắng khi trùng path trên từng file. Tránh bằng thư mục riêng.

**Câu 9.** `BITBUCKET_PARALLEL_STEP` bắt đầu từ 1 hay 0?  
**Đáp án:** **0**. `BITBUCKET_PARALLEL_STEP_COUNT` là tổng số step của nhóm.

**Câu 10.** `fail-fast: false` có làm pipeline PASS dù một step fail không?  
**Đáp án:** Không. Nó chỉ tránh dừng cưỡng bức các step khác; lỗi bắt buộc vẫn làm pipeline thất bại theo chính sách.

**Câu 11.** Khi nào dùng `fail-fast: true`?  
**Đáp án:** Khi thất bại của một step làm kết quả của các step đang chạy ít giá trị và cần tiết kiệm tài nguyên; không dùng nếu cần thu thập tất cả log.

**Câu 12.** Có thể kết hợp `on-fail: strategy: retry` với `fail-fast: true` trong cùng parallel group không?  
**Đáp án:** Không theo giới hạn tài liệu: `retry/ignore` không tương thích với fail-fast trên cùng hoặc các step khác trong parallel group.

**Câu 13.** Chạy ba test 4, 6, 5 phút song song sau prepare 2 phút thì thời gian lý tưởng là bao nhiêu?  
**Đáp án:** **8 phút** (2 + max(4,6,5)), thay vì 17 phút tuần tự; tổng build minutes vẫn gần tổng thời lượng step.

**Câu 14.** Stage deployment và stage chỉ có tên khác nhau thế nào?  
**Đáp án:** `deployment: staging` thêm context environment, variables, permissions, locking và tracking; stage chỉ có `name` đơn thuần không tự thực hiện deployment.

**Câu 15.** Vì sao không nên redeploy tùy tiện một stage cũ khi production đã có deployment mới?  
**Đáp án:** Có thể dùng artifact/commit lỗi thời và ghi đè state mới; Bitbucket có điều kiện rerun để giảm nguy cơ này.

**Câu 16.** Một PR pipeline song song gồm lint và SAST; nên dùng `on-fail: ignore` cho SAST để giữ build xanh không?  
**Đáp án:** Không nếu SAST là điều kiện bắt buộc. CI build status/merge checks phải phản ánh security policy thực.

**Câu 17.** Cấu hình nào hỗ trợ thu thập kết quả từ ba parallel test steps?  
**Đáp án:** Mỗi step xuất artifact dưới đường dẫn riêng; một **step tuần tự sau parallel** tổng hợp.

**Câu 18.** Vì sao parallel 10 step chưa chắc nhanh hơn parallel 3 step?  
**Đáp án:** Có startup/clone lặp, giới hạn concurrency/runner và cạnh tranh tài nguyên; cần đo throughput và cân bằng sharding.

**Câu 19.** Có thể đặt `deployment: staging` ở stage rồi override thành production ở một step con không?  
**Đáp án:** Không. Step trong stage không được override thuộc tính đã đặt ở stage; tách môi trường thành stage riêng.

**Câu 20.** Khi một deployment stage chờ manual đã quá hạn artifact, có thể cứ bấm chạy rồi dùng file cũ không?  
**Đáp án:** Không. Kiểm tra thời hạn artifact (thường 14 ngày), commit và trạng thái deployment; nếu hết hạn, chạy lại quy trình phù hợp.

## 18. Ghi nhớ

Trong **Bitbucket Cloud Pipelines**, **step** là đơn vị thực thi, **stage** nhóm các step **tuần tự** với ngữ cảnh/chính sách chung, và **parallel** cho các step **độc lập chạy đồng thời**. Muốn xây luồng **Prepare → parallel tests → Aggregate → manual staging**, đặt các block ở **cùng cấp pipeline**, không lồng parallel vào stage. Truyền đầu ra bằng artifacts từ bước trước; dùng đường dẫn riêng cho từng nhánh; hiểu `fail-fast` khác `on-fail`; giám sát concurrency, build minutes và deployment locks; đồng thời bảo vệ secrets/branch/PR để pipeline nâng cao vẫn an toàn, dễ kiểm tra và đáng tin khi phục vụ review/merge.

### Tài liệu tham khảo chính thức

- [Atlassian — Parallel step options](https://support.atlassian.com/bitbucket-cloud/docs/parallel-step-options/): cú pháp parallel, fail-fast, số step, biến index/count, giới hạn concurrency, artifacts giữa các parallel steps.
- [Atlassian — Stage options](https://support.atlassian.com/bitbucket-cloud/docs/stage-options/): nhóm step tuần tự, deployment/environment, manual stage, giới hạn không chứa parallel/conditional/manual steps, rerun.
- [Atlassian — Step options](https://support.atlassian.com/bitbucket-cloud/docs/step-options/): step, script, after-script, `on-fail`, final step, điều khiển lỗi.
- [Atlassian — Bitbucket Pipelines configuration reference](https://support.atlassian.com/bitbucket-cloud/docs/bitbucket-pipelines-configuration-reference/): vị trí `pipelines`, `stage`, `parallel` và các thuộc tính YAML.
- [Atlassian — Set up and monitor deployments](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-monitor-deployments/): môi trường deployment, variables/permissions, khóa môi trường và thứ tự test/staging/production.
- [Atlassian — Pipeline start conditions](https://support.atlassian.com/bitbucket-cloud/docs/pipeline-start-conditions/): trigger `default`, `branches`, `pull-requests` và `custom`.
- [Atlassian — Pipeline artifacts](https://support.atlassian.com/bitbucket-cloud/docs/use-bitbucket-artifacts-in-step/): chia sẻ artifact giữa các step, glob, thời hạn.
- [Atlassian — Variables and secrets](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/): variables bảo mật và biến môi trường trong parallel group.
- [Atlassian — Use branch permissions](https://support.atlassian.com/bitbucket-cloud/docs/use-branch-permissions/): bảo vệ nhánh chính và quyền hợp nhất qua PR.
- [Atlassian — Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/): dùng CI status trong merge checks và điều kiện cưỡng chế theo gói.
