# Điều khiển điều kiện chạy, bước thủ công và hành vi khi thất bại

## Mục tiêu bài học

Trong mô-đun **COLLABORATION_BITBUCKET**, nhóm học cách cộng tác trên Bitbucket bằng workspace, repository Git, quyền truy cập, nhánh, pull request, code review và merge checks. Khi đã có **Bitbucket Pipelines** cơ bản để tự động build/test, nhóm thường gặp ba vấn đề:

- Không phải mọi thay đổi đều cần chạy mọi bước: sửa tài liệu có thể không cần chạy test của dịch vụ thanh toán.
- Một số hành động như kiểm tra chuyên sâu hoặc triển khai cần có **điểm chờ xác nhận** thay vì chạy ngay sau commit.
- Khi lỗi xảy ra, có bước phải **dừng pipeline**, có bước có thể **thử lại do lỗi tạm thời**, có bước chỉ mang tính thông tin và được phép tiếp tục.

Bài học này hướng dẫn điều khiển **điều kiện chạy (`condition`)**, **bước thủ công (`trigger: manual`, `custom`)** và **hành vi khi thất bại (`on-fail`, `after-script`, `final`, `fail-fast`)** trong **Bitbucket Cloud Pipelines**.

Sau bài học, bạn có thể:

1. Phân biệt điều kiện **khởi động pipeline** với điều kiện **chạy một step/stage**.
2. Dùng `changesets.includePaths`, `changesets.excludePaths` và `condition.state` để tránh thực thi bước không cần thiết.
3. Hiểu khác biệt khi đánh giá changesets trong pipeline của branch và của pull request.
4. Tạo manual step, manual stage và custom pipeline an toàn; biết người nào được kích hoạt và các giới hạn về thứ tự.
5. Chọn `on-fail: fail`, `retry` hoặc `ignore` có chủ đích, không vô tình che giấu lỗi quan trọng.
6. Dùng `after-script`, `BITBUCKET_EXIT_CODE`, `final` và `fail-fast` đúng chức năng.
7. Diễn giải đúng kết quả **Skipped, Paused, Failed, Successful** và mối liên hệ với PR merge checks.
8. Thực hành với repository sandbox bằng các bước `echo`, `test`, không gọi hệ thống triển khai thật.

> **Phạm vi:** Áp dụng cho **Bitbucket Cloud** và tệp `bitbucket-pipelines.yml` tại thư mục gốc repository. Không sao chép cú pháp sang Bitbucket Data Center hoặc công cụ CI khác mà không kiểm tra. Các tên repo, branch, nhóm, biến và URL trong bài đều giả lập.

## 1. Ba lớp điều khiển cần phân biệt

Một pipeline nâng cao có ít nhất ba lớp quyết định khác nhau:

| Lớp | Câu hỏi | Cấu hình thường dùng | Kết quả |
| --- | --- | --- | --- |
| **Khởi động pipeline** | Sự kiện nào tạo một pipeline run? | `pipelines.default`, `branches`, `pull-requests`, `tags`, `custom`, `triggers` | Có hoặc không có **run** |
| **Chạy một bước** | Trong run đã khởi động, step/stage nào cần chạy? | `condition.changesets`, `condition.state`, `trigger: manual` | Step chạy, **Skipped** hoặc chờ thao tác thủ công |
| **Xử lý thất bại** | Khi một bước chạy rồi lỗi, pipeline nên làm gì? | `on-fail`, `after-script`, `final`, `fail-fast` | Dừng, retry, tiếp tục hoặc chạy cleanup |

Sơ đồ quyết định:

~~~mermaid
flowchart TD
    A["Push / PR / tag / thao tác thủ công"] --> B{"Pipeline trigger khớp?"}
    B -->|Không| Z["Không tạo run"]
    B -->|Có| C["Pipeline run bắt đầu"]
    C --> D{"Condition của step đúng?"}
    D -->|Không| E["Step Skipped"]
    D -->|Có| F{"trigger: manual?"}
    F -->|Có| G["Paused / đợi người có quyền Write"]
    G -->|Bấm Run| H["Thực thi script"]
    F -->|Không| H
    H --> I{"Script thành công?"}
    I -->|Có| J["Bước thành công"]
    I -->|Không| K{"on-fail strategy"}
    K -->|fail| L["Bước Failed; chặn luồng thông thường"]
    K -->|retry| M["Chạy lại trong giới hạn"]
    K -->|ignore| N["Step Failed; tiếp tục pipeline"]
    M --> I
    J --> P["Bước tiếp theo / tổng hợp run"]
    E --> P
    N --> P
    L --> Q["after-script / final theo phạm vi"]
    P --> Q
~~~

**Không có run** khác với **step Skipped**. Nếu một step được bỏ qua, không được xem đó là bằng chứng test đã thực sự chạy thành công. Cũng không được suy ra một pipeline xanh đồng nghĩa tất cả bước quan trọng đều đã được thực thi: cần xem logic điều kiện và merge policy của nhóm.

## 2. Chuẩn bị repository và quyền

### 2.1. Điều kiện đầu vào

Để thử ví dụ, chuẩn bị một repository **sandbox** trong Bitbucket Cloud:

~~~text
Workspace: team-platform
Repository: advanced-ci-lab
Branch: feature/control-flow-lab
Đường dẫn:
  README.md
  services/orders/order.txt
  services/payments/payment.txt
  docs/overview.md
  bitbucket-pipelines.yml
~~~

Bạn cần:

- Biết tạo branch/commit/push Git hoặc chỉnh file qua Bitbucket Source.
- Có quyền **Write** đối với repository sandbox để tạo commit và kích hoạt manual pipeline.
- Có quyền phù hợp nếu cần bật Pipelines trong **Repository settings → Pipelines → Settings**.
- Workspace còn hạn mức Pipelines cho các run thử.
- Không sử dụng deployment credentials, token production, webhook hoặc runner tự quản lý trong các ví dụ đầu.

**Tệp YAML phải nằm ở root repository** và thuộc revision Git được chạy. Nếu sửa YAML trên feature branch nhưng chạy pipeline của `main`, run có thể sử dụng định nghĩa cũ trên `main`.

### 2.2. Quy tắc làm việc theo PR

`bitbucket-pipelines.yml` là mã thực thi. Một thay đổi trong YAML có thể chuyển từ `echo` sang lệnh truy cập secrets, deploy hoặc xóa tài nguyên. Vì vậy:

1. Thử trên branch riêng.
2. Kiểm tra diff YAML trước commit.
3. Dùng PR để maintainer/DevOps review.
4. Giữ branch restrictions và merge checks cho nhánh tích hợp.
5. Không tăng quyền token hoặc vô hiệu hóa merge checks để “làm xanh” một pipeline.

## 3. Điều kiện tạo pipeline run: default, branch, PR, tag và custom

Các khóa trong `pipelines` xác định **khi nào khởi động run**:

| Cấu hình | Điều kiện cơ bản | Lưu ý |
| --- | --- | --- |
| `default` | Push lên branch không có pipeline trong `branches` phù hợp | Không tự chạy do push tag |
| `branches` | Push lên branch khớp tên/glob | Ưu tiên cấu hình branch khớp thay cho default |
| `pull-requests` | Tạo/cập nhật PR theo pattern source branch | Có thể chạy **thêm** cạnh default/branch pipeline |
| `tags` | Push tạo tag khớp pattern | Không coi tag là bằng chứng deploy |
| `custom` | Chạy thủ công hoặc theo lịch | Không tự chạy trên push thông thường, trừ khi được gọi bởi cơ chế trigger nâng cao |
| `triggers` (nâng cao) | Một sự kiện thỏa biểu thức điều kiện | Có thể khởi động nhiều custom pipelines song song |

Ví dụ chọn pipeline theo branch:

~~~yaml
image: alpine:3.22

pipelines:
  default:
    - step:
        name: General checks
        script:
          - test -s README.md

  branches:
    main:
      - step:
          name: Main checks
          script:
            - test -s README.md

    'feature/*':
      - step:
          name: Feature checks
          script:
            - test -s README.md

  pull-requests:
    '**':
      - step:
          name: Pull request checks
          script:
            - test -s README.md
~~~

Diễn giải:

- Push `main` → chạy cấu hình `branches.main` thay vì `default`.
- Push `feature/control-flow-lab` → khớp `branches.'feature/*'`.
- Push một branch khác không có rule phù hợp → dùng `default`.
- Mở/cập nhật PR từ `feature/control-flow-lab` → có thể có **thêm** PR pipeline bên cạnh pipeline branch.

**Hạn chế hiểu nhầm:** Bộ lọc `pull-requests` truyền thống dựa trên **source branch**, không đơn thuần theo tên nhánh đích. PR pipeline thử merge mã từ destination branch trước khi chạy; PR đến từ fork có hành vi kích hoạt riêng và không được tự giả định luôn chạy như PR trong cùng repo.

### 3.1. Triggers nâng cao là một cơ chế khác

Bitbucket Cloud hiện hỗ trợ khối `triggers` ở root với biểu thức logic cho các sự kiện. Cơ chế này **cộng dồn** với selectors truyền thống, không tự thay thế chúng. Nếu cả hai khớp, nhiều pipeline có thể được khởi động và tiêu thụ build minutes.

Ví dụ **chỉ ở mức minh họa**, dùng một pipeline đã định nghĩa trong `custom` để chạy khi push `main` và có thay đổi trong `services/orders/`:

~~~yaml
image: alpine:3.22

pipelines:
  custom:
    orders-safety-check:
      - step:
          name: Check orders
          script:
            - echo "Orders check for sandbox"
            - test -s README.md

triggers:
  repository-push:
    - condition: 'BITBUCKET_BRANCH == "main" && changesetInclude("services/orders/**")'
      pipelines:
        - orders-safety-check
~~~

Điểm cần nhớ:

- `triggers.repository-push` xử lý sự kiện push; `condition` ở đây là **biểu thức của trigger**, không phải `step.condition`.
- Chỉ các pipeline **được định nghĩa trong `custom`** mới được tham chiếu bằng tên dưới `triggers.*.pipelines`.
- Biểu thức hỗ trợ `==`, `!=`, `&&`, `||`, `!`, `glob(...)`, `changesetInclude(...)` và `changesetExclude(...)` theo tài liệu.
- Nếu cùng lúc cấu hình `default` hoặc `branches.main`, cả pipeline selector truyền thống và pipeline từ `triggers` có thể chạy.
- Tránh ghép nhiều sự kiện hoàn tất pipeline/deployment thành vòng lặp tự kích hoạt.

**Gợi ý:** Học chắc `default`, `branches` và điều kiện ở step trước khi thêm `triggers` nâng cao. Không nên tự triển khai trigger sự kiện trên repo production chỉ để kiểm tra cú pháp.

## 4. Điều kiện step: chỉ chạy khi tệp liên quan thay đổi

### 4.1. `condition.changesets.includePaths`

Ví dụ trong repository nhiều dịch vụ (monorepo), bước Orders chỉ cần chạy nếu có thay đổi trong `services/orders/`:

~~~yaml
image: alpine:3.22

pipelines:
  default:
    - step:
        name: Always verify README
        script:
          - test -s README.md

    - step:
        name: Orders-specific check
        condition:
          changesets:
            includePaths:
              - "services/orders/**"
        script:
          - echo "Orders files changed; run Orders checks"
          - test -f services/orders/order.txt
~~~

`includePaths` sử dụng **glob patterns** tương đối với `$BITBUCKET_CLONE_DIR`. Nếu không có file nào khớp pattern, **step được Skipped**, không phải Failed. Nếu có file khớp, step chạy và lệnh test có thể thành công hoặc thất bại theo nội dung thực tế.

Không dùng đường dẫn tuyệt đối từ máy developer, ví dụ `C:\project\services\orders\**`; pattern phải là đường dẫn tương đối trong repository.

### 4.2. `condition.changesets.excludePaths`

Đảo chiều: chạy bước quan trọng khi **có ít nhất một file thay đổi nằm ngoài** những đường dẫn được phép bỏ qua. Ví dụ muốn bỏ kiểm tra kỹ thuật nếu commit **chỉ thay docs**:

~~~yaml
image: alpine:3.22

pipelines:
  default:
    - step:
        name: Check source unless docs-only
        condition:
          changesets:
            excludePaths:
              - "docs/**"
              - "*.md"
        script:
          - echo "Changes outside docs detected"
          - test -s README.md
~~~

Diễn giải:

| File thay đổi trong phạm vi xét | Kết quả step |
| --- | --- |
| Chỉ `docs/overview.md` | **Skipped** |
| `docs/overview.md` và `services/orders/order.txt` | **Chạy** |
| Chỉ `services/orders/order.txt` | **Chạy** |
| Chỉ `README.md` | Skipped do pattern `*.md` khớp file Markdown tại root |

**Không nhầm nghĩa:** `excludePaths` không có nghĩa bước “sẽ chạy nếu *không có bất kỳ tệp docs nào*”. Bước vẫn chạy nếu **có một thay đổi nằm ngoài** danh sách loại trừ.

Trong một `changesets`, hãy chọn **`includePaths` hoặc `excludePaths`** tùy mục đích; không cố trộn cả hai như hai bộ lọc AND/OR chưa được xác nhận.

### 4.3. PR và branch nhìn changesets khác nhau

Quy tắc quan trọng theo Atlassian:

- Trong **`pull-requests` pipeline**, `changesets` xét **tất cả các commit** liên quan tới PR.
- Trong các loại pipeline khác, `changesets` thường **chỉ xét commit cuối cùng** của lần thay đổi được đánh giá.

Ví dụ:

~~~text
PR #28: feature/orders -> main

Commit A: sửa services/orders/order.txt
Commit B: sửa docs/overview.md

Nếu dùng includePaths: ["services/orders/**"]:
  pull-requests pipeline -> Orders step chạy
  default/branches pipeline đánh giá commit B -> Orders step có thể Skipped
~~~

Đây là một lý do khiến người học thấy **branch pipeline xanh do step bị skip**, trong khi PR pipeline vẫn chạy test Orders và có thể fail.

Đừng dùng `includePaths` để kết luận toàn bộ một nhánh đã được kiểm tra đầy đủ. Đặc biệt khi push nhiều commit, thay đổi ở commit trước có thể không nằm trong tập file của commit cuối được pipeline non-PR xét. Cần thiết kế PR checks và merge checks để bảo vệ kiểm tra quan trọng.

### 4.4. Step bị skip không đồng nghĩa đã test

Có thể xuất hiện:

~~~text
Pipeline #301 — Successful
  Always verify README — Successful
  Orders-specific check — Skipped
~~~

Kết quả tổng thể có thể xanh vì những step thực thi đều đạt. Nhưng **Orders test không chạy**. Trước khi merge PR đụng vào Orders, reviewer phải xác minh vì sao nó bị skip: đúng mong đợi hay pattern/loại trigger sai?

## 5. Điều kiện động bằng biến: `condition.state`

### 5.1. Biểu thức điều kiện

`condition.state` đánh giá một **biểu thức boolean** khi step hoặc stage sẵn sàng chạy. Ví dụ muốn bật kiểm tra mở rộng khi cấu hình repository variable `RUN_EXTENDED_CHECKS` có giá trị boolean `true`:

~~~yaml
image: alpine:3.22

pipelines:
  default:
    - step:
        name: Basic check
        script:
          - test -s README.md

    - step:
        name: Optional extended check
        condition:
          state: RUN_EXTENDED_CHECKS == true
        script:
          - echo "Extended checks enabled"
          - test -s README.md
~~~

Trước khi chạy, người có quyền phù hợp cần tạo **Repository variable** `RUN_EXTENDED_CHECKS` với giá trị `true` hoặc `false`, **không đánh dấu Secured** vì nó không chứa bí mật. Biến chỉ thể hiện quyết định chạy bước, không lưu token hay mật khẩu.

- Khi biểu thức đúng: step chạy.
- Khi biểu thức sai: step được Skipped.
- Nếu biểu thức **không thể đánh giá**, ví dụ biến bắt buộc không tồn tại, step có thể **Failed** thay vì Skipped. Kiểm tra diagnostic của Pipelines.

### 5.2. Vì sao không dùng secured variable trong điều kiện?

Tài liệu Atlassian nêu `condition.state` hỗ trợ các biến từ Environment, Workspace, Repository và Pipeline nhưng **không hỗ trợ secured variables hoặc vault variables** trong biểu thức điều kiện. Đừng viết:

~~~yaml
# KHÔNG NÊN: secret không dùng được để đánh giá condition.state
condition:
  state: DEPLOY_API_TOKEN != ""
~~~

Thay vào đó, dùng **cờ không nhạy cảm** như `RUN_EXTENDED_CHECKS` để quyết định có thực hiện bước hay không. Khi step đã được cho chạy, các credential phục vụ công việc thật phải được lấy qua cơ chế secure variables/identity phù hợp, không in ra log.

### 5.3. Kết hợp thay đổi tệp và biến

Một step/stage có thể có **cả `changesets` và `state`**. Trong trường hợp đó, **cả hai đều phải đúng**; Bitbucket đánh giá changesets trước, rồi mới đánh giá state:

~~~yaml
image: alpine:3.22

pipelines:
  default:
    - step:
        name: Base check
        script:
          - test -s README.md

    - step:
        name: Orders extended check
        condition:
          changesets:
            includePaths:
              - "services/orders/**"
          state: RUN_EXTENDED_CHECKS == true
        script:
          - echo "Orders changed and extended checks are enabled"
          - test -f services/orders/order.txt
~~~

Bảng quyết định:

| Orders có thay đổi trong tập commit được xét? | RUN_EXTENDED_CHECKS | Kết quả |
| --- | --- | --- |
| Không | true | Skipped |
| Có | false | Skipped |
| Có | true | Chạy step |
| Có | không tồn tại/không đánh giá được | Có thể fail do condition |

**Giới hạn:** Cờ không nhạy cảm là một lựa chọn cấu hình, **không phải cơ chế ủy quyền triển khai**. Người có quyền sửa YAML hoặc repository variables có thể tác động điều kiện; không dùng `state` đơn độc thay thế deployment permissions và approvals.

### 5.4. Khi nào condition được đánh giá?

- **Step tự động:** đánh giá khi step **sẵn sàng bắt đầu**, tức sau khi step trước đã hoàn tất.
- **Step manual chỉ có changesets:** điều kiện được đánh giá khi step sẵn sàng để chờ người chạy.
- **Step manual có state:** điều kiện liên quan được đánh giá khi người dùng bấm **Run/Deploy**.
- **Step có chiến lược retry:** điều kiện có thể được **đánh giá lại ở mỗi lần retry**.

Nếu một run ở trạng thái chờ, biến hoặc trạng thái hạ tầng có thể thay đổi trước khi thao tác manual. Vì vậy, không dựa duy nhất vào ảnh chụp điều kiện thời điểm tạo run; cần xác minh bối cảnh tại thời điểm thao tác.

## 6. Điều kiện cho cả stage

**Stage** nhóm nhiều step và có thể đặt điều kiện ở cấp stage để cả nhóm cùng được chạy hoặc bỏ qua.

Ví dụ:

~~~yaml
image: alpine:3.22

pipelines:
  default:
    - step:
        name: Check README
        script:
          - test -s README.md

    - stage:
        name: Orders verification
        condition:
          changesets:
            includePaths:
              - "services/orders/**"
        steps:
          - step:
              name: Orders static check
              script:
                - echo "Static check for Orders"
                - test -f services/orders/order.txt

          - step:
              name: Orders contract check
              script:
                - echo "Contract check for Orders sandbox"
~~~

Nếu condition không khớp, **stage và các step thuộc stage không thực hiện**. Khi condition khớp, các step chạy theo cấu trúc stage. Stage thích hợp khi nhiều bước có cùng điều kiện, tránh lặp lại cùng pattern trên nhiều step.

**Không đặt `condition` vào sai cấp thụt dòng:** `condition` của stage phải nằm dưới `stage`, ngang cấp với `name`/`steps`; `condition` riêng của step nằm dưới `step`.

## 7. Bước thủ công: `trigger: manual`

### 7.1. Manual step để làm gì?

Trong pipeline có bước tự động, ta có thể đặt một bước **chờ người có thẩm quyền bấm Run**. Ví dụ:

- Kiểm tra chuyên sâu có chi phí cao.
- Thu thập log ở chế độ hỗ trợ.
- Xác nhận thủ công trước hành động có tác động bên ngoài.
- Bước chạy kiểm tra lại đã được duyệt trong sandbox.

Ở bài này, manual step chỉ `echo`/`test`, **không deploy**.

### 7.2. Ví dụ pipeline có manual step

~~~yaml
image: alpine:3.22

pipelines:
  default:
    - step:
        name: Automatic validation
        script:
          - echo "Running required checks"
          - test -s README.md

    - step:
        name: Manual sandbox verification
        trigger: manual
        script:
          - echo "Manual check approved by a team member"
          - test -s README.md
~~~

Diễn giải:

1. Khi push, bước **Automatic validation** chạy.
2. Nếu bước đầu thành công, pipeline tới bước **Manual sandbox verification** và chờ.
3. Người có quyền **Write** trong repo có thể vào Pipelines, mở run và bấm nút Run của manual step.
4. Manual step thực thi script, rồi pipeline tiếp tục theo cấu hình.
5. Nếu không bấm Run, phần manual **không tự hoàn thành**.

### 7.3. Quy tắc bắt buộc của manual step/stage

Theo Atlassian, manual step và manual stage:

- **Không được là step/stage đầu tiên** trong một pipeline. Nếu muốn cả pipeline chỉ khởi động thủ công, dùng **`pipelines.custom`**.
- Phải chạy **theo thứ tự**; không thể bỏ qua một manual step/stage ở giữa để chạy các bước sau.
- Chỉ có thể kích hoạt khi **step/stage trước đó đã thành công**.
- Chỉ người có **Write permission** vào repository mới có thể kích hoạt qua giao diện Pipelines.
- Nếu phụ thuộc artifacts của step trước, lưu ý artifacts chỉ được giữ **14 ngày** sau khi tạo; quá thời hạn này manual step/stage không thể thực thi theo cơ chế phụ thuộc đó.

**Không nhầm:** Manual step khác reviewer approval của PR. Người có Write bấm Run chưa chắc đã là người được giao duyệt release. Muốn kiểm soát môi trường staging/production, cần thiết lập **deployment permissions, security checks và approvals** tương ứng, không chỉ đặt `trigger: manual`.

### 7.4. Ví dụ sai: manual ở đầu

~~~yaml
# SAI: manual step là step đầu tiên của default pipeline
pipelines:
  default:
    - step:
        name: Incorrect first step
        trigger: manual
        script:
          - echo "This cannot be the first step"
~~~

Để toàn bộ pipeline chỉ chạy khi yêu cầu, hãy dùng **custom pipeline** ở mục 9.

## 8. Manual stage cho nhiều bước liên tiếp

Khi nhiều bước cùng cần một quyết định bắt đầu, dùng `stage.trigger: manual` để người dùng khởi động cả nhóm:

~~~yaml
image: alpine:3.22

pipelines:
  default:
    - step:
        name: Automatic precheck
        script:
          - test -s README.md

    - stage:
        name: Manual QA review rehearsal
        trigger: manual
        steps:
          - step:
              name: Validate Orders fixture
              script:
                - test -f services/orders/order.txt

          - step:
              name: Print QA summary
              script:
                - echo "QA rehearsal completed"
~~~

Ưu điểm: Một điểm chờ trước nhóm QA thay vì yêu cầu bấm thủ công riêng cho từng step.

Giới hạn giống manual step: không đặt stage manual đầu tiên, không vượt qua các bước chưa thành công, cần Write permission. Cấu hình stage có `deployment` là một bước phát triển khác: cần kiểm tra quyền môi trường và policy; **không chuyển ví dụ sandbox thành production deployment chỉ bằng cách thêm biến secret**.

## 9. Custom pipeline: cả quy trình chỉ chạy khi yêu cầu

### 9.1. Khác với manual step

| Khái niệm | Cơ chế | Thời điểm có run |
| --- | --- | --- |
| `step.trigger: manual` | Một bước trong **run đã bắt đầu** chờ Run | Run đã tồn tại do trigger khác |
| `stage.trigger: manual` | Một nhóm step trong run đã bắt đầu chờ Run | Run đã tồn tại |
| `pipelines.custom` | Một **pipeline riêng** không tự khởi động bởi push thông thường | Người dùng chọn Run pipeline hoặc lịch chạy; có thể được gọi bởi triggers nâng cao |
| `triggers` | Đánh giá sự kiện và biểu thức để khởi động custom pipelines | Khi rule nâng cao khớp |

### 9.2. Ví dụ custom pipeline an toàn

~~~yaml
image: alpine:3.22

pipelines:
  custom:
    inspect-sandbox:
      - step:
          name: On-demand inspection
          script:
            - echo "On-demand inspection only"
            - test -s README.md
~~~

Cách chạy:

1. Mở **Repository → Pipelines → Run pipeline**.
2. Chọn branch có YAML này.
3. Chọn **inspect-sandbox** trong danh sách custom pipelines.
4. Kiểm tra branch/commit, bấm **Run**.
5. Mở run để xem log và trạng thái.

Có thể mở **Branches → menu (…) → Run pipeline for a branch** hoặc **Commits → chọn commit → Run pipeline**. Người kích hoạt cần Write permission. Run thủ công vẫn tiêu thụ build minutes và có thể chạm secrets nếu YAML có cấu hình nhạy cảm.

### 9.3. Biến nhập lúc chạy custom pipeline

Custom pipeline có thể khai báo các biến để người chạy chọn giá trị, ví dụ giới hạn hai chế độ không nhạy cảm:

~~~yaml
image: alpine:3.22

pipelines:
  custom:
    inspect-sandbox:
      - variables:
          - name: CHECK_MODE
            default: "quick"
            allowed-values:
              - "quick"
              - "full"
      - step:
          name: Report selected mode
          script:
            - echo "Selected mode is $CHECK_MODE"
            - test -s README.md
~~~

`allowed-values` giúp giảm lỗi nhập liệu nhưng **không phải rào bảo mật**. Không tạo input cho token hoặc mật khẩu rồi `echo` ra log. Đối với deployment thật, dùng quyền môi trường, secure variables/OIDC và duyệt thay đổi theo chính sách.

## 10. Khi step thất bại: `on-fail`

### 10.1. Ba chiến lược

`on-fail` điều chỉnh xử lý **sau khi một step thực sự chạy và thất bại**:

| Chiến lược | Hành vi | Phù hợp |
| --- | --- | --- |
| `strategy: fail` | Bước fail làm pipeline dừng theo luồng thông thường và báo Failed | Unit test, security check, build bắt buộc |
| `strategy: retry` | Thử thực thi lại step theo giới hạn | Lỗi mạng/transient có thể tái thử an toàn |
| `strategy: ignore` | Step vẫn hiển thị **Failed**, nhưng lỗi không làm toàn pipeline thất bại; các bước khác tiếp tục | Thu thập số liệu/kiểm tra tham khảo không bắt buộc |

**Mặc định là `fail`** khi không cấu hình `on-fail`. Không dùng `ignore` cho một test hoặc security scan mà chính sách bảo mật yêu cầu phải đạt.

### 10.2. Ví dụ `fail` — kiểm tra bắt buộc

~~~yaml
image: alpine:3.22

pipelines:
  default:
    - step:
        name: Required README validation
        on-fail:
          strategy: fail
        script:
          - test -s README.md

    - step:
        name: Next required check
        script:
          - echo "Only runs after previous required step passes"
~~~

Nếu README không tồn tại hoặc rỗng, step đầu Failed; bước tiếp theo **không chạy theo chuỗi thông thường**. `strategy: fail` là giá trị mặc định nên có thể bỏ cả khối `on-fail` để giảm YAML.

### 10.3. Ví dụ `retry` — thử lại tối đa hai lần

~~~yaml
image: alpine:3.22

pipelines:
  default:
    - step:
        name: Retryable sandbox check
        on-fail:
          strategy: retry
          maxRetryCount: 2
        script:
          - echo "Retry example without external side effects"
          - test -s README.md
~~~

`maxRetryCount` nhận số nguyên **từ 1 đến 10**, mặc định **1** nếu không ghi. Với `maxRetryCount: 2`, bước có thể được thử lại tối đa **hai lần sau lần chạy đầu** nếu thất bại.

Chỉ nên retry khi lỗi có thể **tạm thời** và thao tác **idempotent** (chạy lại không gây hậu quả phụ). Chẳng hạn:

- Gặp lỗi registry hoặc network ngẫu nhiên khi tải dependency.
- Runner gặp lỗi thoáng qua và task chỉ đọc dữ liệu.
- Một phép kiểm tra chờ service thử nghiệm ổn định, có timeout và chẩn đoán.

**Không retry mù:** migration database, gửi email thanh toán, phát hành artifact trùng, lệnh tạo tài nguyên cloud hoặc deployment không idempotent.

Ví dụ `test -s README.md` với file không tồn tại là lỗi xác định: retry sẽ chỉ lặp lỗi, tăng build minutes mà không sửa vấn đề.

### 10.4. Ví dụ `ignore` — kiểm tra tham khảo

~~~yaml
image: alpine:3.22

pipelines:
  default:
    - step:
        name: Advisory lint simulation
        on-fail:
          strategy: ignore
        script:
          - echo "This advisory step intentionally returns failure"
          - exit 1

    - step:
        name: Required README check
        script:
          - test -s README.md
~~~

Kết quả dự kiến:

~~~text
Advisory lint simulation — Failed
Required README check — Successful
Pipeline overall — có thể Successful
~~~

**Cảnh báo rất quan trọng:** `on-fail: ignore` không biến failed step thành step pass. Nó chỉ bỏ qua lỗi khi **tổng hợp trạng thái pipeline**. Reviewer phải đọc cả step details; merge check chỉ yêu cầu successful pipeline có thể **không phát hiện** kiểm tra đang bị bỏ qua. Không dùng chế độ này để “né” merge checks hoặc cho mã không đạt security tests đi qua nhánh bảo vệ.

### 10.5. Phạm vi và giới hạn của `on-fail`

- Có thể cấu hình ở `step`, `parallel` hoặc `stage` theo tài liệu.
- **Không được dùng `on-fail` trên deployment step/stage.** Cần tuân thủ trạng thái deployment và quyền môi trường, không chủ động ignore lỗi deploy.
- Trong parallel group sử dụng `fail-fast`, chỉ chiến lược `fail` tương thích với cơ chế fail-fast; `ignore` và `retry` bị vô hiệu hóa nếu fail-fast được bật ở cùng step hoặc một step khác trong nhóm.
- Điều kiện chạy step có thể được **đánh giá lại** trước mỗi retry.
- Retry tự động khác thao tác **Rerun failed steps** hoặc **Rerun entire pipeline** thủ công từ trang kết quả.

## 11. Khi nhiều step chạy song song: `fail-fast`

### 11.1. Vấn đề và hành vi

Với `parallel`, nhiều step bắt đầu gần như đồng thời. Nếu một bước lỗi, bạn có thể:

- Để các step khác tiếp tục để thu đủ log, test report.
- Dừng sớm các step còn lại để tiết kiệm thời gian/phút build.

`fail-fast` dùng cho trường hợp thứ hai:

~~~yaml
image: alpine:3.22

pipelines:
  default:
    - parallel:
        fail-fast: true
        steps:
          - step:
              name: Unit tests
              script:
                - test -s README.md

          - step:
              name: Contract tests
              script:
                - test -f services/orders/order.txt
~~~

Nếu một step fail, `fail-fast: true` sẽ dừng nhóm parallel thay vì để các sibling tiếp tục chạy hết. Đây là **tối ưu xử lý lỗi**, không phải cơ chế tự sửa lỗi và không đồng nghĩa pipeline được coi thành công.

### 11.2. So sánh với on-fail

| Vấn đề | Chọn cơ chế |
| --- | --- |
| Lỗi cần dừng pipeline | `on-fail: fail` hoặc mặc định |
| Lỗi có thể tạm thời và an toàn khi lặp | `on-fail: retry` |
| Lỗi chỉ mang tính tham khảo và có thể bỏ qua | `on-fail: ignore`, với phê duyệt rõ ràng |
| Một step parallel fail thì dừng cả nhóm sớm | `fail-fast: true` |
| Muốn thu đầy đủ kết quả mọi step song song | Không bật fail-fast hoặc đặt giá trị phù hợp |

**Không kết hợp `fail-fast` với `on-fail: retry/ignore` trong cùng parallel group** vì không tương thích theo quy định sản phẩm. Đừng thiết kế một step vừa “bỏ qua lỗi” vừa “dừng mọi bước vì lỗi” rồi kỳ vọng kết quả nhất quán.

## 12. `after-script` và `BITBUCKET_EXIT_CODE`

### 12.1. Luôn chạy sau script của chính step

`after-script` chứa các lệnh chạy **sau `script` của cùng step**, dù script thành công hay thất bại. Nó phù hợp để:

- Ghi trạng thái bước vào log.
- Thu thập thông tin hỗ trợ chẩn đoán.
- Dọn tệp tạm **trong phạm vi step**, không xóa tài nguyên không được phép.
- Gửi thông báo qua cơ chế đã được kiểm soát, tránh lộ secrets.

Biến `BITBUCKET_EXIT_CODE` sẵn có trong `after-script` để kiểm tra trạng thái của `script` (ví dụ 0 thành công, 1 thất bại).

### 12.2. Ví dụ điều tra lỗi không tạo side effects

~~~yaml
image: alpine:3.22

pipelines:
  default:
    - step:
        name: Validate and report
        script:
          - test -f README.md
        after-script:
          - echo "Script exit code: $BITBUCKET_EXIT_CODE"
          - |
            if [ "$BITBUCKET_EXIT_CODE" -ne 0 ]; then
              echo "Required file check failed; review this step's log"
            else
              echo "Required file check passed"
            fi
~~~

Khi `test` fail, `after-script` vẫn có thể in thông báo. **Nhưng bước gốc vẫn Failed**. Không suy ra việc `after-script` hoàn thành sẽ “sửa” trạng thái đỏ.

Nếu một lệnh trong `after-script` fail, các lệnh `after-script` sau nó không tiếp tục; thất bại của `after-script` **không thay đổi reported status của step** theo Atlassian. Vì vậy, đừng đặt bước kiểm tra bắt buộc chỉ trong `after-script` rồi coi nó là điều kiện chặn merge.

## 13. `final`: bước ở cuối pipeline

### 13.1. Khác `after-script` ở phạm vi

- `after-script` chạy cuối **một step**.
- `final` là **một bước riêng ở cuối pipeline** nhằm chạy các nhiệm vụ như cleanup, log collection, analytics hoặc thông báo, ngay cả khi các bước khác thất bại/bị bỏ qua/tạm dừng theo quy định sản phẩm.

Ví dụ:

~~~yaml
image: alpine:3.22

pipelines:
  default:
    - step:
        name: Validate repository
        script:
          - test -s README.md

    - final:
        name: Final sandbox summary
        script:
          - echo "Pipeline reached final reporting step"
~~~

Đặc điểm:

1. Chỉ có **một `final`** và phải đặt **cuối** pipeline.
2. Phải có **ít nhất một step thường** trước nó.
3. Không đặt `final` trong `stage` hoặc `parallel`.
4. Không sử dụng `trigger: manual`, `deployment` hoặc `fail-fast` với `final`.
5. `final` có một số tùy chọn riêng như image, runtime, caches/artifacts, condition và `on-fail` theo tham chiếu chính thức.
6. `final` có thể chạy lại khi rerun/resume/redeploy, nên thiết kế side effects **idempotent**.

Dùng `final` để thu thập báo cáo chứ không dùng như đường vòng để deploy khi job build đã Failed. **Không tạo một final step có credential production** với mục đích “dù test lỗi vẫn triển khai”.

### 13.2. Tổng hợp ba cơ chế sau lỗi

| Cơ chế | Phạm vi | Có làm pipeline xanh khi kiểm tra quan trọng fail? |
| --- | --- | --- |
| `after-script` | Cuối một step, sau script thành công/thất bại | **Không**; không đổi reported status của step |
| `final` | Một step cuối của pipeline | **Không mặc nhiên**; chỉ phục vụ cleanup/report |
| `on-fail: ignore` | Chiến lược xử lý thất bại của step/nhóm | **Có thể có**; tổng thể không fail do lỗi đã ignore |

Do đó `on-fail: ignore` có tác động đến chính sách kết quả mà `after-script` và `final` không được xem là có.

## 14. Tình huống thực tế của nhóm DevOps

### 14.1. Monorepo gồm Payments và Orders

Nhóm có monorepo:

~~~text
repo/
  services/orders/
  services/payments/
  docs/
  bitbucket-pipelines.yml
~~~

Yêu cầu:

- Orders thay đổi → chạy Orders tests.
- Payments thay đổi → chạy Payments tests.
- Docs-only change → bỏ qua hai bộ test dịch vụ nếu chính sách cho phép.
- PR thay nhiều dịch vụ → chạy đầy đủ các bộ test liên quan.
- Không làm run “xanh giả” khi một test cần thiết bị skip do xét commit cuối sai phạm vi.

**Thiết kế đề xuất:** đặt `changesets.includePaths` cho từng step và chạy kiểm tra đầy đủ trong `pull-requests` nếu policy PR yêu cầu. Reviewers phải đọc trạng thái **Skipped** khi quyết định merge; merge checks tối thiểu nên buộc build cần thiết của last commit.

### 14.2. Chạy kiểm tra bảo mật sâu theo yêu cầu

Nhóm có bước kiểm tra dependency chuyên sâu chi phí lớn, không cần mỗi push.

Giải pháp phù hợp là **`custom` pipeline** do người có Write chủ động kích hoạt hoặc dùng `trigger: manual` sau bước CI thường. Không dùng `on-fail: ignore` để che lỗi security scan khi đã yêu cầu phải pass trước release. Nếu scan bắt buộc, phải đặt trong nhánh/PR policy và enforce status theo khả năng của gói.

### 14.3. Deploy staging cần người xác nhận

Luồng mong muốn:

~~~text
Build/test tự động
  ↓
Reviewer xác minh PR / merge policy
  ↓
Manual stage cho staging
  ↓
Kiểm tra deployment / smoke test
~~~

`trigger: manual` tạo điểm chờ nhưng **không thay thế** việc giới hạn quyền deployment environment, OIDC/secret scope, branch restrictions hoặc quy trình change approval. Không cho PR từ mã chưa review quyền truy cập production chỉ bằng một bước manual.

### 14.4. Registry thỉnh thoảng lỗi

Nếu một bước `npm ci` hoặc kéo image thất bại do network tạm thời, cân nhắc `on-fail: retry` với giới hạn nhỏ, kết hợp log và cảnh báo lỗi lặp. Không retry không giới hạn. Nếu cùng lỗi tái diễn, điều tra registry, DNS, proxy, runner hoặc lockfile, không chỉ tăng `maxRetryCount`.

### 14.5. Lint không bắt buộc nhưng test phải pass

Một nhóm đang chuyển đổi quy chuẩn formatting. Trong ngắn hạn:

- Lint advisory có thể dùng `on-fail: ignore` **nếu policy cho phép**.
- Unit/integration/security tests bắt buộc dùng `fail`.
- Reviewer ghi rõ **lint vẫn Failed** dù pipeline overall Successful.
- Đặt mục tiêu loại bỏ ignore sau khi codebase được sửa.

Dùng ignore lâu dài cho kiểm tra bắt buộc sẽ khiến mọi người hiểu sai chất lượng CI.

## 15. Bài thực hành A — Conditional steps bằng thay đổi tệp

### 15.1. Chuẩn bị

Repository sandbox có `README.md`, `services/orders/order.txt` và `docs/overview.md`; các file phải tồn tại và được commit. Đảm bảo Pipelines đã bật, không có deployment job, và bạn có quyền Write.

### 15.2. YAML thử nghiệm

~~~yaml
image: alpine:3.22

pipelines:
  default:
    - step:
        name: Always check README
        script:
          - test -s README.md

    - step:
        name: Orders path test
        condition:
          changesets:
            includePaths:
              - "services/orders/**"
        script:
          - echo "Orders-specific check ran"
          - test -f services/orders/order.txt
~~~

### 15.3. Kịch bản

1. Trên branch sandbox, commit thay đổi **chỉ `docs/overview.md`**.
2. Push và mở run trên **Pipelines**.
3. Xác nhận `Always check README` Successful và `Orders path test` **Skipped**.
4. Commit thay đổi `services/orders/order.txt` trong commit tiếp theo.
5. Push, mở run mới và xác nhận **Orders path test chạy**.
6. Ghi lại **commit hash, file thay đổi, step status** của hai run.

| Commit | Thay đổi | Always check | Orders path test |
| --- | --- | --- | --- |
| A | `docs/overview.md` | Successful | Skipped |
| B | `services/orders/order.txt` | Successful | Successful nếu file tồn tại |

**Kết quả cần hiểu:** Pipeline của A có thể Successful dù Orders test không hề chạy. B mới là bằng chứng thử nghiệm logic `includePaths` cho Orders.

### 15.4. Mở rộng PR

Nếu workspace sandbox cho phép:

1. Tạo PR có cả commit A và B.
2. Khai báo PR pipeline với cùng condition Orders trong branch thực hành.
3. Quan sát `changesets` của PR xét cả commit liên quan, không chỉ commit cuối như non-PR pipeline.
4. Không thay đổi branch protections của repository thật.

## 16. Bài thực hành B — Manual step và custom pipeline

### 16.1. YAML an toàn

~~~yaml
image: alpine:3.22

pipelines:
  default:
    - step:
        name: Automatic base check
        script:
          - test -s README.md

    - step:
        name: Manual QA acknowledgment
        trigger: manual
        script:
          - echo "Manual step executed in sandbox"

  custom:
    inspect-sandbox:
      - step:
          name: Standalone on-demand check
          script:
            - test -s README.md
            - echo "Custom pipeline completed"
~~~

### 16.2. Các bước

1. Commit YAML lên branch sandbox và push.
2. Quan sát bước automatic chạy; manual step chờ thao tác.
3. Xác minh manual step không tự khởi chạy.
4. Dùng tài khoản có Write, mở run → chọn manual step → Run.
5. Đọc log, xác nhận đã in dòng `Manual step executed in sandbox`.
6. Mở **Pipelines → Run pipeline**, chọn branch và **inspect-sandbox**, chạy.
7. So sánh: custom tạo **run mới**, còn manual step tiếp tục một **run đã tồn tại**.
8. Nếu muốn thử lỗi, làm trên một run sandbox khác: cho base check fail; xác nhận không thể bỏ qua lỗi để chạy manual step tiếp theo.

**Không thử trên production:** Một nút Run có thể là bước deploy thật. Nhìn tên step/YAML và môi trường trước khi bấm.

## 17. Bài thực hành C — Fail, retry, ignore và after-script

Bài này dùng các **đoạn YAML độc lập**; mỗi lần chỉ đặt một cấu hình trên branch sandbox và commit. Không ghép tùy tiện với manual deployment, parallel fail-fast hoặc secret thật.

### 17.1. `fail`: lỗi phải hiển thị đỏ

~~~yaml
image: alpine:3.22

pipelines:
  default:
    - step:
        name: Required file check
        script:
          - test -f FILE_NOT_PRESENT.md
~~~

Kỳ vọng: step Failed và pipeline Failed. Ghi log của lệnh `test`.

### 17.2. `retry`: lỗi vẫn không tự sửa

~~~yaml
image: alpine:3.22

pipelines:
  default:
    - step:
        name: Retry demonstration
        on-fail:
          strategy: retry
          maxRetryCount: 2
        script:
          - test -f FILE_NOT_PRESENT.md
~~~

Kỳ vọng: step cố thử thêm theo giới hạn; vì file luôn thiếu nên cuối cùng vẫn Failed. Quan sát số lần thử và chi phí build minutes.

**Bài học:** Retry thích hợp cho lỗi ngẫu nhiên/idempotent, không phù hợp để che lỗi chắc chắn.

### 17.3. `ignore`: tổng thể có thể xanh dù step đỏ

~~~yaml
image: alpine:3.22

pipelines:
  default:
    - step:
        name: Advisory check
        on-fail:
          strategy: ignore
        script:
          - exit 1

    - step:
        name: Required check
        script:
          - test -s README.md
~~~

Kỳ vọng: Advisory check Failed; Required check chạy tiếp và Successful; overall có thể Successful. Ghi rõ sự khác nhau giữa step và pipeline status.

### 17.4. `after-script`: in trạng thái mà không thay kết quả

~~~yaml
image: alpine:3.22

pipelines:
  default:
    - step:
        name: Failure report practice
        script:
          - test -f FILE_NOT_PRESENT.md
        after-script:
          - echo "Observed exit code = $BITBUCKET_EXIT_CODE"
~~~

Kỳ vọng: bước vẫn Failed; dòng báo exit code xuất hiện trong log sau script. Không dùng lệnh `exit 0` ở after-script để tưởng rằng có thể “xóa” lỗi của script.

### 17.5. Bảng ghi nhận kết quả

| Cấu hình | Step thất bại? | Bước sau còn chạy? | Tổng thể |
| --- | --- | --- | --- |
| Mặc định/`fail` | Có | Dừng theo luồng thông thường | Failed |
| `retry: 2`, lỗi cố định | Có sau các lần thử | Dừng nếu retry không thành công | Failed |
| `ignore` | Có, vẫn ghi Failed | Có | Có thể Successful nếu phần còn lại đạt |
| `after-script` | Có | Không đổi luồng mặc định | Vẫn Failed |

**Khôi phục YAML** sau bài thực hành, push commit mới và xác nhận pipeline đã hoạt động bình thường trước khi mở PR.

## 18. Xử lý sự cố thường gặp

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra |
| --- | --- | --- |
| Không có pipeline run | Trigger không khớp, Pipelines tắt, YAML sai revision | Kiểm tra `pipelines` selectors, branch và file tại root |
| Step bị Skipped dù người học nghĩ phải chạy | `includePaths`/`excludePaths` sai hoặc chỉ commit cuối được xét | Xem diff, PR vs branch context, glob và dấu slash |
| Step Failed thay vì Skipped | Biểu thức `state` không đánh giá được hoặc script fail | Đọc log/diagnostic, xác nhận biến có tồn tại |
| `condition.state` không đọc secured variable | Secured/vault variables không được hỗ trợ ở điều kiện | Dùng cờ điều khiển không nhạy cảm |
| Manual step không có nút Run | Đặt manual ở step đầu, bước trước Failed, thiếu quyền Write | Kiểm tra cấu trúc và quyền repository |
| Manual step không chạy sau thời gian dài | Artifact từ step trước hết hạn hoặc pipeline không còn khả dụng | Kiểm tra retention 14 ngày và run context |
| Custom pipeline không tự chạy sau push | Đó là hành vi mặc định của `custom` | Chọn Run pipeline/schedule hoặc trigger rule được thiết kế rõ |
| Lint step Failed nhưng overall xanh | `on-fail: ignore` | Đọc step details, xem policy nào cho phép ignore |
| Retry lặp mà không hết lỗi | Lỗi xác định hoặc thiếu dependency/file | Dừng retry, sửa source/config |
| Pipeline tổng thể Failed nhưng after-script đã chạy | `after-script` không override script status | Xác minh exit code của script gốc |
| Step final vẫn chạy sau lỗi | `final` được thiết kế cho cleanup/report | Không xem final xanh là CI pass |
| Parallel step bị dừng theo bước khác | `fail-fast: true` | Kiểm tra nhóm parallel và chiến lược fail |
| YAML báo lỗi khi kết hợp `on-fail` với deployment | `on-fail` không được dùng trên deployment | Bỏ on-fail, dùng policy deployment phù hợp |
| Trùng nhiều pipeline trên một push | Traditional selectors và `triggers` cùng khớp | Đọc tất cả rule trigger, giảm job trùng |
| Merge PR được dù kiểm tra quan trọng fail | Bị ignore/skip hoặc merge checks không được enforce | Đọc step details và merge checklist trên last commit |
| Build minutes tăng bất thường | Nhiều trigger cùng chạy, retry cao hoặc run thủ công liên tiếp | Phân tích run history, giảm trigger/ retry cần thiết |

### 18.1. Cây quyết định ngắn

~~~text
Bước dự kiến đã chạy?
├── Không
│   ├── Không có run? → xem pipeline trigger.
│   ├── Run có, step Skipped? → xem changesets/state.
│   └── Run có, step Paused? → xem manual step, quyền, artifacts.
└── Có
    ├── Successful → xem bước khác và last commit của PR.
    └── Failed
        ├── on-fail fail → pipeline dừng theo mặc định.
        ├── on-fail retry → xem các lần thử/giới hạn.
        ├── on-fail ignore → step đỏ nhưng tổng thể có thể xanh.
        └── after-script/final → xem báo cáo, không thay kết luận lỗi.
~~~

## 19. Bảo mật, phân quyền và merge checks

### 19.1. Đừng để điều kiện chạy trở thành cách né review

Một pipeline chỉ kiểm tra một phần mã:

- `condition` có thể skip một step.
- `on-fail: ignore` có thể khiến pipeline overall Successful dù step vẫn Failed.
- `[skip ci]` trong commit message có thể bỏ qua trigger tự động khi Bitbucket hỗ trợ.
- `custom` có thể không chạy nếu không ai bấm Run.
- Bước `manual` có thể chưa được thực thi.

Nếu branch bảo vệ chỉ yêu cầu “một successful build”, đôi khi điều đó **không chứng minh** tất cả security/quality checks đã chạy. Nhóm cần thiết kế merge checks dựa trên các trạng thái bắt buộc của **last commit**, kết hợp approvals, unresolved tasks và quyền merge.

Bitbucket Cloud **Premium** cung cấp các khả năng enforce merge checks; ở những cấu hình khác, UI có thể chỉ cảnh báo. Không mặc định một pipeline xanh hoặc đỏ luôn đồng nghĩa UI chặn/cho phép merge; phải xem repository settings và policy thực tế.

### 19.2. Vai trò của người chạy manual step

Người có **Write** có thể kích hoạt manual step theo quy định sản phẩm. Nhưng Write **không đồng nghĩa** có quyền thay mặt nhóm phê duyệt deployment production. Khi chuyển từ ví dụ `echo` sang deploy thật, cần tách quyền CI và CD:

- Giới hạn quyền chỉnh `bitbucket-pipelines.yml` và branch được phép deploy.
- Dùng deployment permissions và approver của tổ chức.
- Tạo secured variables đúng phạm vi repository/workspace/deployment, không đưa token vào YAML.
- Ưu tiên quyền ngắn hạn/OIDC khi phù hợp, giới hạn khả năng truy cập runner/network.
- Kiểm tra idempotency trước khi retry, rerun hoặc resume deploy.

### 19.3. Không làm lộ secret qua điều kiện và log

- `condition.state` không hỗ trợ secured/vault variables; chỉ dùng cờ không nhạy cảm.
- Không chạy `env`, `printenv` hoặc `set -x` trên step có secrets.
- Không dùng `after-script` để in toàn bộ môi trường khi script thất bại.
- Masking log không bảo đảm che mọi dạng secret biến đổi/mã hóa.
- Không đưa credential vào file luyện tập, PR comment, pipeline artifacts hoặc webhook payload.

## 20. Câu hỏi tự kiểm tra

1. `pipelines.branches` và `step.condition` giải quyết hai vấn đề khác nhau như thế nào?
2. Khi `includePaths` không khớp, step sẽ Skipped hay Failed?
3. Nếu một commit sửa docs và một commit trước đó sửa Orders, `changesets` của branch pipeline và PR pipeline có thể khác nhau thế nào?
4. `excludePaths` chạy khi có ít nhất một thay đổi nằm ngoài pattern hay khi tất cả đều ngoài pattern?
5. Vì sao `condition.state` không nên dùng biến `API_TOKEN` được đánh dấu Secured?
6. Nếu một biến trong condition không tồn tại, kết quả có chắc là Skipped không?
7. Manual step có được làm bước đầu tiên của `default` pipeline không?
8. Ai có quyền kích hoạt manual step trong Bitbucket Cloud?
9. Custom pipeline khác manual step ở điểm nào về thời điểm tạo run?
10. Vì sao không được bỏ qua một manual step để chạy manual step phía sau?
11. `on-fail: fail` có phải hành vi mặc định không?
12. `maxRetryCount: 3` là ba lần thử lại hay tổng số lần chạy?
13. Tại sao `on-fail: ignore` có thể làm reviewer hiểu sai trạng thái CI?
14. `after-script` có làm bước Failed thành Successful không?
15. `final` khác `after-script` ở phạm vi và giới hạn thế nào?
16. `fail-fast` dùng cho nhóm parallel để đạt mục đích gì?
17. Có thể kết hợp retry/ignore và fail-fast trong cùng parallel group không?
18. Một step Skipped có đủ làm bằng chứng security test đã chạy không?
19. Vì sao manual approval không thay thế deployment permissions?
20. Khi PR có pipeline xanh nhưng một step đã bị ignore, bạn nên hỏi gì trước khi merge?

### Gợi ý đáp án cốt lõi

- **Câu 1:** Branch selector quyết định pipeline nào được khởi động; condition quyết định step nào chạy trong run.
- **Câu 2:** Skipped nếu condition đánh giá hợp lệ thành false.
- **Câu 3:** PR xét tất cả commits liên quan; non-PR thường chỉ xét commit cuối.
- **Câu 4:** Có ít nhất một file nằm ngoài tập loại trừ thì step chạy.
- **Câu 7:** Không; bước đầu phải tự động, hoặc dùng custom pipeline cho cả run thủ công.
- **Câu 8:** Thành viên có quyền Write vào repository.
- **Câu 12:** Tối đa ba lần **thử lại sau lần đầu**, nếu liên tục lỗi.
- **Câu 13:** Step vẫn Failed nhưng overall có thể Successful.
- **Câu 14:** Không; after-script không override kết quả script.
- **Câu 16:** Dừng sớm các sibling steps khi một step trong parallel group fail.
- **Câu 18:** Không; Skipped nghĩa là kiểm tra chưa thực thi.

## 21. Checklist trước khi áp dụng lên repository nhóm

- [ ] Tôi hiểu pipeline trigger, step condition và failure strategy là ba lớp khác nhau.
- [ ] Tôi đã kiểm tra YAML nằm tại root và khớp branch/commit đang chạy.
- [ ] Tôi dùng `includePaths`/`excludePaths` theo glob và hiểu cách xét changesets trong PR so với non-PR.
- [ ] Tôi không dùng step Skipped như bằng chứng test đã pass.
- [ ] Tôi chỉ dùng biến không nhạy cảm trong `condition.state`.
- [ ] Tôi hiểu khi condition không thể đánh giá, step có thể fail.
- [ ] Tôi không đặt manual step/stage đầu tiên; dùng `custom` nếu cả pipeline cần chạy thủ công.
- [ ] Tôi hiểu quyền Write và giới hạn artifacts 14 ngày đối với manual step phụ thuộc artifact.
- [ ] Tôi chỉ dùng `retry` cho công việc an toàn/idempotent, với giới hạn nhỏ.
- [ ] Tôi không dùng `ignore` cho kiểm tra bắt buộc về bảo mật, chất lượng hoặc release.
- [ ] Tôi biết `after-script`, `final` và `on-fail` có ảnh hưởng khác nhau.
- [ ] Tôi không kết hợp `fail-fast` với ignore/retry trong parallel group.
- [ ] Tôi đã xét build minutes, duplicate triggers và các run tự động bổ sung.
- [ ] Tôi bảo vệ thay đổi `bitbucket-pipelines.yml` qua PR và code review.
- [ ] Tôi xem merge checks, last commit, approvals và tasks trước khi cho phép merge.
- [ ] Tôi không dùng manual step làm cơ chế ủy quyền production duy nhất.
- [ ] Tôi đã chạy thử kịch bản fail/skip/manual/retry/ignore **trên sandbox**, không tác động hệ thống thật.

## Tài liệu tham khảo chính thức

- [Atlassian Support — Step options](https://support.atlassian.com/bitbucket-cloud/docs/step-options/): `condition`, `trigger: manual`, `on-fail`, `after-script`, `final`, `fail-fast` và giới hạn.
- [Atlassian Support — Dynamic step conditions](https://support.atlassian.com/bitbucket-cloud/docs/dynamic-step-conditions/): biểu thức biến, changesets, thời điểm đánh giá và Skipped/Failed.
- [Atlassian Support — Stage options](https://support.atlassian.com/bitbucket-cloud/docs/stage-options/): nhóm step thành stage, điều kiện và manual stage.
- [Atlassian Support — Pipeline start conditions](https://support.atlassian.com/bitbucket-cloud/docs/pipeline-start-conditions/): `default`, `branches`, `pull-requests`, `tags`, `custom` và `triggers` với biểu thức logic.
- [Atlassian Support — Scheduled and manually triggered pipelines](https://support.atlassian.com/bitbucket-cloud/docs/pipeline-triggers/): cách chạy custom pipelines, chạy theo branch/commit và quyền Write.
- [Atlassian Support — Bitbucket Pipelines configuration reference](https://support.atlassian.com/bitbucket-cloud/docs/bitbucket-pipelines-configuration-reference/): tham chiếu cấu trúc `bitbucket-pipelines.yml`.
- [Atlassian Support — Variables and secrets](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/): biến built-in, `BITBUCKET_EXIT_CODE`, variables theo scope và secured variables.
- [Atlassian Support — View your pipeline](https://support.atlassian.com/bitbucket-cloud/docs/view-your-pipeline/): trạng thái step/run, log, rerun và diagnostic.
- [Atlassian Support — Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/): build/approval/task checks trước khi merge và enforcement.

> **Ghi nhớ:** **Điều kiện chạy** giúp tránh công việc không cần thiết; **manual step/custom pipeline** tạo điểm kiểm soát có chủ đích; **failure strategy** quyết định lỗi sẽ dừng, retry hay chỉ ghi nhận. Thiết kế đúng phải giữ các kiểm tra bắt buộc thật sự được chạy, không che lỗi trước pull request và không dùng cơ chế kỹ thuật thay thế quyền/phê duyệt phát hành.
