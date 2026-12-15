# Kích hoạt pipeline cho pull request và tránh chạy trùng không cần thiết

## 1. Mục tiêu và bối cảnh

Trong **Bitbucket Cloud**, mỗi lần một thành viên mở hoặc cập nhật **pull request (PR)**, nhóm thường muốn chạy lint, unit test, security scan và kiểm tra khả năng tích hợp với nhánh đích. **Bitbucket Pipelines** tự động thực hiện những công việc đó theo tệp `bitbucket-pipelines.yml` ở gốc repository. Nhưng nếu cùng một bộ kiểm tra được khai báo trong cả `default`, `branches` và `pull-requests`, một lần push lên nhánh đang có PR có thể sinh **nhiều pipeline runs** gần như giống nhau.

Chạy trùng làm tăng build minutes, thời gian chờ tài nguyên, build statuses và thông báo; reviewer cũng khó biết kết quả nào thực sự áp dụng cho commit hiện tại. Ngược lại, tối ưu quá mức có thể khiến PR không còn test bắt buộc trước merge. Bài thuộc chương **Pipelines cơ bản** của module cộng tác trên Bitbucket, tập trung vào việc chọn **đúng thời điểm, đúng sự kiện, đúng phạm vi** để chạy CI mà không làm yếu review, merge checks hoặc bảo mật.

Sau bài học, bạn có thể:

1. Phân biệt `default`, `branches`, `pull-requests`, `tags`, `custom` và cơ chế `triggers`.
2. Giải thích vì sao PR pipeline có thể chạy **cùng** pipeline `default` hoặc `branches`.
3. Cấu hình PR CI và một pipeline riêng cho `main` để giảm test trùng lặp.
4. Dùng glob source branch và lọc destination branch đúng ngữ cảnh.
5. Dùng `changesets.includePaths`/`excludePaths` để bỏ qua step không liên quan, không nhầm với việc ngăn tạo pipeline run.
6. Biết khi nào dùng pipeline thủ công, `[skip ci]` và trigger theo biểu thức.
7. Kiểm chứng PR pipeline quét cây mã mô phỏng merge, hiểu giới hạn fork/runner/secrets.
8. Chẩn đoán runs trùng, runs thiếu, steps bị skip và build status không thuộc commit hiện tại.
9. Thực hành trước–sau trên repository thử nghiệm và báo cáo bằng run ID, SHA, log cùng kiểm tra merge checks.

> **Phạm vi:** Bitbucket **Cloud** tại https://bitbucket.org, không phải Bitbucket Data Center. Các tên repository, nhánh và PR dưới đây là ví dụ giả định; các mẫu YAML là **phương án riêng biệt**, không nên ghép tất cả vào một file khi chưa thiết kế rõ trigger.

## 2. Hiểu pipeline và các loại điều kiện khởi chạy

### 2.1. Pipeline, run, step và selector

- **Pipeline**: quy trình CI/CD được mô tả trong YAML.
- **Run**: một lần thực thi, có build number, commit, trạng thái và log riêng.
- **Step**: nhóm lệnh có môi trường thực thi, có thể chạy hoặc bị bỏ qua theo điều kiện.
- **Selector**: quy tắc khởi chạy, ví dụ push vào branch hay PR được tạo/cập nhật.
- **Build status**: kết quả gắn với commit/PR; có thể được merge checks sử dụng nếu đã cấu hình.

| Khóa trong YAML | Khi nào được xét? | Ví dụ sử dụng |
| --- | --- | --- |
| `default` | Push vào branch **không khớp selector `branches` riêng**. | Kiểm tra các nhánh không có rule cụ thể. |
| `branches` | Push vào branch có tên/glob khớp. | `main`, `release/*`, `feature/*`. |
| `pull-requests` | PR được tạo/cập nhật, **source branch** khớp pattern. | `'**'`, `'feature/*'`. |
| `tags` | Push/tạo Git tag khớp pattern. | Kiểm tra hoặc đóng gói bản phát hành. |
| `custom` | Chạy thủ công/theo lịch, hoặc được `triggers` gọi. | Deep scan, audit, báo cáo chuyên sâu. |
| `triggers` | Cơ chế event-conditioned ở **gốc YAML**, có rule và biểu thức. | Chỉ tạo run khi PR hướng tới `main`. |

**Chốt quan trọng:** Trong hệ selector truyền thống, `default` và `branches` chọn pipeline cho **branch push**. `pull-requests` phục vụ **sự kiện PR riêng**. Branch đã khớp `branches` **không loại trừ** một PR run cũng khớp; vì vậy một push vào nhánh có PR vẫn có thể tạo **hai pipeline runs**.

### 2.2. Sơ đồ hai luồng sự kiện

~~~mermaid
flowchart TD
    PUSH["Push commit lên feature/APP-317"] --> BE["Sự kiện push branch"]
    PUSH --> PE{"Source đang có PR phù hợp?"}
    BE --> BS{"branches có khớp?"}
    BS -- "Có" --> BR["Run từ branches"]
    BS -- "Không" --> DF{"Có default?"}
    DF -- "Có" --> DR["Run từ default"]
    PE -- "Có" --> PR["Run từ pull-requests"]
    PE -- "Không" --> N["Không có PR run"]
    BR --> O["Có thể cùng tồn tại"]
    DR --> O
    PR --> O
~~~

Đây không nhất thiết là lỗi hệ thống hoặc webhook bị gửi hai lần. Muốn sửa phải xác định **run được chọn bởi selector nào**, không chỉ dừng một trong hai runs rồi coi như đã giải quyết.

### 2.3. PR pipeline có ngữ cảnh khác branch pipeline

Theo Atlassian, `pull-requests` pipeline **mô phỏng merge nhánh đích vào working branch trước khi chạy script**. Nó có thể phát hiện lỗi tích hợp mà test source branch riêng không thấy.

Các biến thường liên quan:

| Biến | Ý nghĩa | Ghi chú |
| --- | --- | --- |
| `BITBUCKET_COMMIT` | Commit kích hoạt pipeline. | Không mặc định giống working HEAD trong PR run. |
| `BITBUCKET_PR_ID` | ID PR. | Chỉ PR pipeline/ngữ cảnh phù hợp. |
| `BITBUCKET_PR_DESTINATION_BRANCH` | Nhánh đích PR. | Được dùng khi cần lọc PR hướng tới `main`. |
| `BITBUCKET_PR_DESTINATION_COMMIT` | SHA đích trong ngữ cảnh PR build. | Dùng để truy vết kết quả tích hợp. |
| `BITBUCKET_PIPELINE_UUID` | Định danh lần chạy. | Hữu ích khi chống log/webhook trùng. |
| `BITBUCKET_BRANCH` | Tên branch trong branch pipeline. | Không dựa vào nó trong mọi loại pipeline. |

`git rev-parse HEAD` trong job phản ánh cây Git **đang được script chạy**; có thể khác `BITBUCKET_COMMIT` khi có merge mô phỏng. Nếu merge phát sinh conflict, PR pipeline có thể **dừng trước khi script chạy**; đây là tình trạng cần sửa conflict, không phải test đã pass.

**PR từ fork:** Theo tài liệu Bitbucket Cloud, pull request từ forked repository **không tự kích hoạt `pull-requests` pipeline** theo cơ chế này. Không dùng token/runner có secret production để tự chạy code chưa tin cậy từ fork chỉ vì muốn có dấu xanh.

Nguồn: [Atlassian — Pipeline start conditions](https://support.atlassian.com/bitbucket-cloud/docs/pipeline-start-conditions/), [Variables and secrets](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/).

## 3. Hai cấu hình thường gây pipeline chạy trùng

### 3.1. `default` cộng với `pull-requests`

Giả sử repository lab có `README.md` không rỗng:

~~~yaml
image: atlassian/default-image:5

pipelines:
  default:
    - step:
        name: Generic tests after branch push
        script:
          - test -s README.md
          - echo "Generic checks"

  pull-requests:
    '**':
      - step:
          name: Checks for PR
          script:
            - test -s README.md
            - echo "Generic checks"
~~~

**Diễn biến:**

1. Push vào `feature/APP-317-search` khi chưa mở PR: `default` có thể chạy.
2. Tạo PR từ feature vào `main`: `pull-requests` chạy.
3. Push commit mới lên source khi PR đang **Open**: `default` chạy theo **push branch** và `pull-requests` chạy theo **PR update**. Hai runs cùng thực hiện `test -s README.md`.

Không phải `default` và `branches` đồng thời chạy cho cùng một branch push: nếu một selector `branches` cụ thể khớp, `default` được bỏ qua cho push đó. Nhưng **branch-specific pipeline** vẫn có thể chạy cùng PR pipeline.

### 3.2. `branches.feature/*` cộng với `pull-requests.feature/*`

~~~yaml
image: atlassian/default-image:5

pipelines:
  branches:
    'feature/*':
      - step:
          name: Feature branch tests
          script:
            - test -s README.md
  pull-requests:
    'feature/*':
      - step:
          name: Feature PR tests
          script:
            - test -s README.md
~~~

Khi source `feature/APP-317-search` có PR, cả hai selector trên có thể tạo runs. Đây là **hai cơ chế kích hoạt độc lập**, không phải hệ thống vô tình chạy cùng một selector hai lần.

### 3.3. Phân biệt trùng lặp với nhiều kiểm tra có chủ đích

| Tình huống | Có phải lãng phí? | Giải thích |
| --- | --- | --- |
| Default và PR cùng chạy toàn bộ unit tests trên source đang có PR | **Thường là trùng**. | Cùng trách nhiệm kiểm tra, nhiều build minutes. |
| Branch step chạy lint nhanh, PR step chạy integration test | **Không nhất thiết**. | Hai mục tiêu khác nhau. |
| PR pipeline trước merge và branch main pipeline sau merge | **Thường hợp lý**. | Thời điểm, code/commit và mục tiêu khác nhau. |
| Hai step trong một PR run: lint rồi unit test | **Không phải hai runs**. | Là nhiều bước của một pipeline. |
| PR auto run và người dùng chủ động rerun | **Có thể cần thiết**. | Kiểm tra lý do rerun, commit và thời điểm. |
| Một sự kiện khớp cả `triggers` và `pull-requests` | **Cần rà lại**. | `triggers` là cơ chế cộng dồn. |

Không loại bỏ PR validation chỉ vì một branch build đã xanh: PR build còn có giá trị **kiểm tra kết quả mô phỏng merge**.

## 4. Cấu hình A: PR CI và kiểm tra riêng nhánh `main`

Đây là cấu hình đơn giản khi nhóm chỉ cần CI tự động **khi có PR**, và một đợt xác minh **sau khi merge vào `main`**.

~~~yaml
image: atlassian/default-image:5

pipelines:
  pull-requests:
    '**':
      - step:
          name: Validate pull request
          script:
            - echo "PR = $BITBUCKET_PR_ID"
            - echo "Trigger commit = $BITBUCKET_COMMIT"
            - echo "Destination = $BITBUCKET_PR_DESTINATION_BRANCH"
            - echo "Destination SHA = $BITBUCKET_PR_DESTINATION_COMMIT"
            - echo "Working HEAD = $(git rev-parse HEAD)"
            - test -s README.md

  branches:
    main:
      - step:
          name: Verify integrated main
          script:
            - echo "Main commit = $BITBUCKET_COMMIT"
            - test -s README.md
~~~

**Điều kiện:** Pipelines bật, file `bitbucket-pipelines.yml` ở **gốc repository**, `README.md` đã tồn tại không rỗng, image có Git/shell. Đây là smoke test minh họa trigger, **chưa phải test ứng dụng thực tế**.

| Sự kiện | Run tự động dự kiến trong cấu hình A |
| --- | --- |
| Push vào `feature/APP-317-search` trước khi mở PR | **Không có** selector tự động phù hợp. |
| Tạo PR từ feature vào `main` | **Một PR run**. |
| Push commit mới vào source đang có PR | **Một PR run**; không có feature/default pipeline. |
| Merge PR vào `main` tạo commit mới trên `main` | **Một branch run `main`**. |
| Push vào `experimental` không có PR | **Không có** run tự động. |
| Push trực tiếp vào `main` nếu người dùng có quyền | Một branch run; branch restrictions cần kiểm soát việc push. |

Các dự kiến tính **riêng selectors trong ví dụ**. Nếu có `triggers` khác, manual runs, schedules hoặc CI bên ngoài, tổng số jobs có thể nhiều hơn.

**Đánh đổi:** Không nhận CI feedback tự động trên feature branch **trước khi tạo PR**. Đây không phải lựa chọn tối ưu cho mọi nhóm.

### 4.1. Thay smoke check bằng test thật

Với một ứng dụng Node.js **có `package-lock.json` và các scripts phù hợp**, ví dụ độc lập:

~~~yaml
image: node:22

pipelines:
  pull-requests:
    '**':
      - step:
          name: Lint and unit tests
          script:
            - npm ci
            - npm run lint
            - npm test

  branches:
    main:
      - step:
          name: Build integrated main
          script:
            - npm ci
            - npm run build
~~~

Chỉ chạy `npm run lint`/`npm run build` nếu repo có những scripts đó. Với dự án thật, pin image đã được phê duyệt, kiểm soát dependency/caches và không gắn deployment production vào PR test đơn giản.

## 5. Cấu hình B: Giữ CI sớm nhưng không lặp test nặng

Một nhóm có thể muốn developer được phản hồi ngay sau mỗi push **trước khi mở PR**. Khi đó có thể chấp nhận hai runs sau khi PR được mở, nhưng **phân trách nhiệm** để không chạy cùng một bộ test hai lần.

~~~yaml
image: atlassian/default-image:5

pipelines:
  branches:
    'feature/*':
      - step:
          name: Fast feature smoke
          script:
            - test -s README.md
            - echo "Fast checks only"

    main:
      - step:
          name: Main verification
          script:
            - test -s README.md

  pull-requests:
    '**':
      - step:
          name: PR integration checks
          script:
            - echo "Run full project tests on PR merge context"
            - test -s README.md
~~~

Ở ví dụ đơn giản, `test -s README.md` được dùng như placeholder; trong thực tế hãy thay **feature smoke** bằng lint/type-check nhanh, và **PR checks** bằng test tích hợp đầy đủ, tránh lặp chính xác cùng suite.

### 5.1. Phân bổ công việc theo thời điểm

| Giai đoạn | Kiểm tra hợp lý | Không nên |
| --- | --- | --- |
| Feature trước PR | Lint, format, type-check hoặc test rất nhanh. | Chạy scanner nặng trên mọi commit không cần thiết. |
| PR Open/cập nhật | Unit/integration/security/contract tests thích hợp, kiểm tra merge result. | Lặp nguyên bộ test đã chạy trên branch nếu không có lợi ích thêm. |
| Sau merge vào main | Build artifact, xác minh source tích hợp, kiểm tra phát hành. | Đồng nhất “PR passed” với “main artifact đã build”. |
| Tag/release | Kiểm tra version/artifact/deployment khi được phê duyệt. | Cho PR chưa merge truy cập secret production. |

**Giới hạn:** `default` không tự biết một branch đã có PR. Đổi `branches.feature/*` thành `default` **không** tránh trùng với `pull-requests`. Một script GET PR rồi `exit 0` có thể bỏ bớt lệnh nặng, nhưng pipeline vẫn được tạo, tiêu thụ tài nguyên và có nguy cơ tạo **status xanh sai nghĩa** cho các bước chưa thực hiện.

## 6. Glob của `pull-requests` khớp **source branch**

Ví dụ:

~~~yaml
pipelines:
  pull-requests:
    'feature/*':
      - step:
          script:
            - echo "Source branch matches feature/*"
~~~

Selector `'feature/*'` áp dụng cho **source branch**. Một PR từ `bugfix/APP-318` vào đích `main` **không** khớp rule này chỉ vì nó hướng tới main.

Trong glob của Bitbucket, `*` thường khớp các ký tự trong một đoạn nhưng không qua dấu `/`, còn `**` có thể khớp qua các đoạn. Tên `feature/team/APP-317` có thể cần `'feature/**'` thay vì `'feature/*'`. Hãy thử đúng branch naming convention của đội. Đặt pattern có `*` trong **dấu nháy** để không bị YAML hiểu sai.

### 6.1. Lọc theo nhánh đích với step `condition.state`

~~~yaml
image: atlassian/default-image:5

pipelines:
  pull-requests:
    '**':
      - step:
          name: Check PR targeting main
          condition:
            state: BITBUCKET_PR_DESTINATION_BRANCH == "main"
          script:
            - echo "Run when destination is main"
            - test -s README.md
~~~

**Phân biệt quan trọng:** Với `'**'`, PR pipeline run vẫn có thể được **khởi tạo** cho nhiều PR; `condition.state` chỉ quyết định **step có chạy hay bị skipped**. Nếu tất cả steps bị skip, reviewer không được coi như integration tests đã chạy đầy đủ.

Trong PR pipeline, cần dùng `BITBUCKET_PR_DESTINATION_BRANCH` để lọc destination. `BITBUCKET_BRANCH` là biến của ngữ cảnh branch; không lấy nó làm nhánh đích PR.

Nguồn: [Atlassian — Trigger pipelines on PR to destination branch](https://support.atlassian.com/bitbucket-cloud/kb/trigger-pipelines-on-pull-request-to-destination-branch/), [Step options](https://support.atlassian.com/bitbucket-cloud/docs/step-options/).

## 7. `changesets`: bỏ qua step không liên quan

Trong monorepo có backend, frontend và tài liệu, không nhất thiết phải chạy mọi test cho mọi thay đổi. Điều kiện `changesets` giúp **skip step hoặc stage** dựa trên file đã đổi.

### 7.1. `includePaths`

~~~yaml
image: atlassian/default-image:5

pipelines:
  pull-requests:
    '**':
      - step:
          name: Required baseline (always)
          script:
            - test -s README.md

      - step:
          name: Documentation checks
          condition:
            changesets:
              includePaths:
                - "docs/**"
                - "README.md"
          script:
            - echo "Run docs lint or link checker here"

      - step:
          name: Backend tests
          condition:
            changesets:
              includePaths:
                - "backend/**"
                - "shared/**"
          script:
            - echo "Run backend test suite here"
~~~

Baseline luôn chạy; docs step chỉ chạy khi thay đổi tài liệu khớp pattern; backend step chỉ chạy khi thay đổi code tương ứng. Các lệnh `echo` là placeholder; thay bằng kiểm tra thật khi triển khai.

### 7.2. `excludePaths`

~~~yaml
image: atlassian/default-image:5

pipelines:
  pull-requests:
    '**':
      - step:
          name: Baseline
          script:
            - test -s README.md

      - step:
          name: App tests unless only docs changed
          condition:
            changesets:
              excludePaths:
                - "docs/**"
                - "README.md"
          script:
            - echo "Application checks"
~~~

Với `excludePaths`, step chạy khi **ít nhất một file thay đổi nằm ngoài** các path loại trừ. Nếu PR đổi cả `docs/guide.md` **và** `src/app.js`, app step vẫn chạy. Nếu chỉ đổi docs/README, app step có thể được bỏ qua.

### 7.3. Giới hạn bắt buộc phải nhớ

- Một `condition.changesets` dùng **`includePaths` hoặc `excludePaths`**, không dùng cả hai đồng thời.
- Theo Atlassian, PR pipeline xét **các commit thuộc PR** khi tính changesets; với branch/default pipeline, chủ yếu **commit cuối** được xét. Vì vậy cùng glob có thể cho kết quả khác nhau.
- `changesets` **bỏ step**, không nhất thiết **ngăn tạo pipeline run**. Nếu muốn không tạo run, cần chỉnh selector/trigger trước.
- Bỏ test trên PR docs-only chỉ hợp lý khi docs không ảnh hưởng app, OpenAPI, generated source, build, security/ops. Đừng skip test quan trọng chỉ vì path trông giống tài liệu.
- Nếu merge check yêu cầu successful build trên latest commit, phải hiểu rằng **status thành công không tự chứng minh một step bị skip đã chạy**.

Nguồn: [Atlassian — Step options](https://support.atlassian.com/bitbucket-cloud/docs/step-options/), [Dynamic step conditions](https://support.atlassian.com/bitbucket-cloud/docs/dynamic-step-conditions/).

## 8. Nâng cao: `triggers` lọc sự kiện **trước khi chạy**

Tài liệu Bitbucket Cloud hiện có cơ chế `triggers` ở **gốc YAML**. Không giống `condition.state` nằm ở step, `triggers` có thể chỉ **tạo** run khi điều kiện event đúng. Nó tham chiếu các pipeline được định nghĩa trong `pipelines.custom`.

### 8.1. Ví dụ PR chỉ hướng tới `main`

~~~yaml
image: atlassian/default-image:5

pipelines:
  custom:
    pr-to-main:
      - step:
          name: Validate PR to main
          script:
            - echo "PR $BITBUCKET_PR_ID"
            - test -s README.md

  branches:
    main:
      - step:
          name: Verify main
          script:
            - test -s README.md

triggers:
  pullrequest-push:
    - condition: BITBUCKET_PR_DESTINATION_BRANCH == "main"
      pipelines:
        - pr-to-main
~~~

**Đọc đúng:** `pullrequest-push` xét event PR tạo/cập nhật theo ngữ cảnh API, và gọi custom pipeline nếu destination là `main`. Branch selector `main` vẫn chạy khi branch `main` được push sau merge.

**Cảnh báo tránh trùng:** `triggers` là **cơ chế cộng dồn với selector truyền thống**. Nếu file còn `pull-requests: '**'` cùng chạy test và vừa thêm rule `triggers.pullrequest-push`, một sự kiện phù hợp có thể **khởi chạy cả hai**. Các rule trong `triggers` cũng có thể gọi **nhiều** custom pipelines, không phải mặc nhiên chỉ một.

Trước khi áp dụng:

1. Kiểm tra giao diện/repository và phiên bản tài liệu hiện hành có hỗ trợ cấu hình này theo chính sách tổ chức.
2. Xác định trigger truyền thống nào sẽ được **thay thế**, không chỉ thêm rule mới.
3. Dùng repository lab tạo PR tới `main` và tới `develop` để đối chiếu expected/actual.
4. Kiểm tra custom pipeline được gọi tự động bởi trigger đã có quyền và context đúng.
5. Chỉ dùng khi có nhu cầu lọc event thực sự; cấu hình A đơn giản hơn cho nhóm mới.

**Custom không luôn chỉ chạy bằng tay:** `pipelines.custom` tự nó chủ yếu phục vụ manual/scheduled, nhưng `triggers` có thể **gọi một custom pipeline tự động** nếu rule khớp.

Nguồn: [Atlassian — Pipeline start conditions: triggers](https://support.atlassian.com/bitbucket-cloud/docs/pipeline-start-conditions/).

## 9. Manual/custom pipeline và `[skip ci]`

### 9.1. Custom dành cho kiểm tra sâu không thường xuyên

~~~yaml
image: atlassian/default-image:5

pipelines:
  pull-requests:
    '**':
      - step:
          name: Required PR smoke
          script:
            - test -s README.md

  custom:
    deep-audit:
      - step:
          name: Optional deep audit
          script:
            - echo "Use approved security checks here"
~~~

Nếu `deep-audit` **không** được `triggers` tham chiếu, người có **Write permission** phù hợp có thể chạy từ **Pipelines → Run pipeline**, hoặc menu Branches/Commits, theo giao diện. Chạy custom pipeline trên một branch không tự cung cấp đầy đủ `BITBUCKET_PR_ID`/PR merge-result context như `pull-requests` pipeline; không dùng một custom run trên branch như bằng chứng chắc chắn đã test kết quả tích hợp.

### 9.2. Manual step khác custom pipeline

~~~yaml
pipelines:
  pull-requests:
    '**':
      - step:
          name: Auto smoke
          script:
            - echo "First step automatic"
      - step:
          name: Optional manual check
          trigger: manual
          script:
            - echo "Run by authorized person"
~~~

Manual step hoặc stage **không thể làm phần tử đầu tiên** của pipeline; muốn **cả pipeline chạy thủ công**, dùng `custom`. Đừng chuyển test bắt buộc sang manual rồi bỏ qua nhằm làm PR trông xanh. Manual stage/step và artifacts có giới hạn vòng đời riêng.

### 9.3. `[skip ci]` không phải cách né chạy trùng an toàn

Bitbucket cho phép đặt chính xác `[skip ci]` hoặc `[ci skip]` trong **200 ký tự đầu của commit message** để bỏ build tự động cho commit đó.

~~~text
docs: regenerate an approved index [skip ci]
~~~

Nhưng:

- Latest commit có thể **không có successful build status**.
- Merge check yêu cầu build mới nhất có thể **không đạt**.
- Bỏ qua test security/integration là rủi ro nếu commit thay mã thật.
- Manual pipeline vẫn có thể chạy, nhưng phải xác nhận nó dùng **đúng SHA**, đúng test và đủ quyền.
- Không chèn `[skip ci]` vào mọi commit tài liệu theo thói quen; có thể docs được build/deploy.

`[skip ci]` phù hợp với một số trường hợp máy tạo commit để tránh vòng lặp khi **quy trình và chính sách cho phép**, không phải giải pháp mặc định để “trị trùng pipeline”.

Nguồn: [Atlassian — Scheduled and manually triggered pipelines](https://support.atlassian.com/bitbucket-cloud/docs/pipeline-triggers/), [Atlassian — How to skip CI](https://support.atlassian.com/bitbucket-cloud/kb/how-to-skip-triggering-an-automatic-pipeline-build-using-skip-ci-label/).

## 10. Freshness: PR được test trên commit và đích nào?

Ví dụ:

~~~text
               main: A --- C
                      \
               feature: B

Branch test trên B: PASS
PR pipeline mô phỏng hợp nhất B + C: FAIL hoặc CONFLICT
~~~

Khi reviewer xem PR:

1. Ghi source SHA và destination SHA trong PR.
2. Mở pipeline run, xác định `BITBUCKET_COMMIT` và, với PR pipeline, `BITBUCKET_PR_DESTINATION_COMMIT`.
3. Kiểm tra log các steps thực sự chạy; nếu một step `SKIPPED`, không nhận nó là `PASSED`.
4. Nếu merge conflict khiến pipeline dừng, xử lý trên source branch và chạy lại.
5. Nếu destination có commit mới sau build, cân nhắc test lại trạng thái tích hợp.
6. Kiểm tra approvals, unresolved tasks, build status và branch restrictions trước merge.

**Không nhầm:**

- Build xanh trên source không chứng minh integration với destination hiện tại.
- PR pipeline xanh khi đích còn ở `D1` không nhất thiết đủ cho đích `D2`.
- Pipeline run sau PR merge trên `main` là giai đoạn/commit khác, không đương nhiên là trùng lặp.
- Code Insights report và build status có mô hình dữ liệu riêng; external CI phải gắn status vào **đúng commit đã test**.

**Merge checks:** Một số cấu hình/gói Bitbucket Cloud có checks chỉ mang tính khuyến nghị; enforcement phụ thuộc tính năng/tùy chọn thực tế. Muốn chống direct push bypass PR, phải phối hợp branch restrictions. Không tắt checks để giảm số pipeline runs.

Nguồn: [Atlassian — Check build status in a pull request](https://support.atlassian.com/bitbucket-cloud/docs/check-build-status-in-a-pull-request/), [Merge checks](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/).

## 11. Bảo mật khi PR tự kích hoạt pipeline

### 11.1. Source code không tin cậy

Một PR từ fork hoặc contributor bên ngoài có thể đưa mã thực thi vào test script. Nếu dùng self-hosted runner có network access hoặc secured variables chứa token production, chạy mã đó có thể tiết lộ dữ liệu. Không tự tạo webhook chạy mọi PR trên runner có quyền cao để lách giới hạn fork PR pipelines.

| Rủi ro | Biện pháp |
| --- | --- |
| Token/API key trong YAML | Dùng secured variables/secret store được duyệt, không commit vào Git. |
| Fork PR có mã chưa tin cậy | Review/risk assessment trước khi chạy có quyền; sandbox không có secret. |
| Self-hosted runner | Giới hạn `runs-on`, network, filesystem, service account và secrets. |
| Tool/pipe bên thứ ba | Review nguồn, pin version/digest và quyền cần thiết. |
| Logs/artifacts/caches | Không in credential/PII, kiểm soát quyền xem và retention. |
| Deployment | Không tự deploy production từ mọi PR; dùng approval/environment policy. |
| External webhook | Xác thực nguồn, chống replay/duplicate và lưu đúng SHA/job ID. |

### 11.2. Giảm lặp không đồng nghĩa cấp quyền rộng

Nếu một runner không khởi chạy do thiếu nhãn, thiếu tài nguyên hoặc quyền, đừng “sửa” bằng cách chuyển job sang runner production hoặc cấp token admin rộng hơn. Thay vào đó, xác minh cấu hình đúng môi trường, capacity, phạm vi secrets và quyền của bot.

## 12. Quan sát số run và chi phí thực tế

### 12.1. Điều tra trong Bitbucket UI

1. Mở **Repository → Pipelines**.
2. Lọc/đối chiếu các runs gần một lần push hay PR update.
3. Ghi **build number, trigger/selector, branch, PR ID, commit SHA, thời điểm, status và duration**.
4. Mở log từng run: steps nào thực hiện, steps nào bị skipped?
5. Đối chiếu YAML **ở commit đã chạy**, không chỉ YAML hiện tại (có thể vừa thay).
6. Mở PR → Build statuses/merge checks, xác định build nào áp dụng source tip hiện tại.
7. Nếu có Slack/email/webhook thông báo hai lần, so sánh **run ID** để phân biệt hai runs với **hai notifications về cùng run**.

### 12.2. Bảng minh họa

| Run | Selector | Input | Mục đích | Quyết định |
| --- | --- | --- | --- | --- |
| `#201` | `default` sau feature push | Commit `A` | Unit test giống PR | Có thể bỏ nếu không cần CI trước PR. |
| `#202` | `pull-requests` của PR `#57` | `A` + đích lúc run | Integration checks | Giữ nếu là quality gate PR. |
| `#203` | `branches.main` sau merge | Commit `M` | Kiểm tra main | Giữ; giai đoạn khác. |

**Đây là dữ liệu giả định**, không phải một repo đã được kiểm tra.

### 12.3. Chỉ số theo dõi

- Số **runs trên mỗi PR update** và nguồn selector.
- **Build minutes** theo step/loại run; đo từ dữ liệu thực, không suy tiền từ số runs.
- Thời gian từ push tới **kết quả CI hữu ích**.
- Số step skipped đúng/sai điều kiện.
- PR thiếu **required build** sau khi tối ưu.
- Số lần status cũ bị nhầm là current hoặc test thiết yếu bị bỏ qua.
- Lỗi integration phát hiện sau merge.

Mục tiêu là giảm **công việc trùng vô ích**, không phải làm nhỏ số run bằng cách bỏ kiểm tra quan trọng.

## 13. Xử lý sự cố

| Hiện tượng | Nguyên nhân khả dĩ | Hướng giải quyết |
| --- | --- | --- |
| Một push tạo hai pipeline runs | Branch/default và PR selector cùng khớp. | Xem YAML, áp dụng cấu hình A hoặc phân vai B. |
| Đã bỏ `default` nhưng vẫn hai runs | `branches.feature/*`, `triggers` hoặc CI khác. | Đối chiếu selector/run IDs. |
| PR vào main không chạy test | Pattern PR khớp **source**, không phải destination. | Dùng `'**'` và condition đích, hoặc trigger biểu thức. |
| `feature/team/APP-317` không khớp `feature/*` | Glob nhiều cấp có dấu slash. | Kiểm tra `feature/**`, thử tên nhánh mẫu. |
| Pipeline có nhưng steps skipped hết | `changesets` hoặc `state` không khớp. | Xem step logs, pattern và changed files. |
| Branch step bị skip khi push nhiều commits | Branch/default changesets có thể xét commit cuối. | Dùng PR pipeline nếu cần đánh giá toàn PR. |
| App test chạy dù có đổi docs | `excludePaths` chạy nếu còn file ngoài danh sách. | Kiểm tra diff toàn PR, sửa pattern. |
| Không thấy pipeline của commit mới | Thiếu selector, `[skip ci]`, YAML lỗi, sự kiện/giới hạn. | Kiểm tra YAML tại commit, message, UI Pipelines. |
| PR từ fork không trigger | Giới hạn cơ chế PR Pipelines với fork. | Áp dụng quy trình sandbox được phê duyệt, không cấp secret bừa bãi. |
| PR pipeline dừng trước test | Conflict khi mô phỏng merge đích. | Giải quyết conflict ở source, cập nhật và kiểm tra lại. |
| `git HEAD` khác `BITBUCKET_COMMIT` | Working tree PR có merge mô phỏng. | Đối chiếu source/destination/working HEAD. |
| Pipeline xanh nhưng test quan trọng bị skipped | Condition quá rộng hoặc chỉ có smoke check. | Xem logs từng step; củng cố required gates. |
| Có `[skip ci]` và merge check thiếu successful build | Commit cuối không chạy automatic CI. | Không bypass, chạy kiểm tra hợp lệ theo chính sách. |
| Manual step không chạy đầu tiên | Manual step/stage không được làm bước đầu. | Dùng `custom` cho pipeline thủ công toàn phần. |
| Filter destination vẫn có run | `condition.state` chỉ skip step. | Dùng `triggers` nếu cần lọc trước khởi chạy. |
| Thêm `triggers` rồi bị hai runs | `triggers` cộng dồn selectors. | Xóa rule chồng hoặc phân công trách nhiệm. |
| Slack gửi hai thông báo giống nhau | Hai subscriptions/webhook, chưa chắc hai runs. | So pipeline/build IDs. |
| Push nhiều commits không có run cho từng commit | Pipelines thường trigger HEAD của push, có giới hạn. | Xem KB build not triggered; không kỳ vọng mỗi commit có run. |
| Runner không chạy | Runner offline, sai labels, thiếu capacity hoặc quyền. | Kiểm tra runner, không mở quyền production để xử lý. |
| Đích mới đổi sau PR build xanh | Kết quả integration cũ không còn đủ. | Rerun/merge queue theo policy. |

Nguồn: [Atlassian — Why a build was not triggered](https://support.atlassian.com/bitbucket-cloud/kb/the-build-was-not-triggered-for-a-particular-commit/).

## 14. Bài thực hành: từ hai runs xuống một run có chủ đích

**Môi trường:** Repository private lab `training-team/pipelines-lab`, có `main`, `README.md` không rỗng, Bitbucket Pipelines bật và người học được cấp quyền chỉnh YAML/tạo PR. Không dùng repo production hoặc secrets deployment.

### Phần A — Tái hiện chạy trùng

1. Trên branch `feature/LAB-317-pr-ci`, thêm cấu hình `default` + `pull-requests` từ phần 3.1.
2. Push branch trước khi mở PR, ghi run từ `default`.
3. Tạo PR vào `main`, ghi run từ `pull-requests`.
4. Tạo thêm một commit vô hại và push khi PR Open.
5. Mở Pipelines, ghi **run IDs, commit, selector, thời điểm và logs**; xác nhận có hai runs và đều thực thi cùng lệnh.
6. Phân biệt hai runs thật với hai Slack notifications về một run.

### Phần B — Thay bằng cấu hình A

1. Chỉnh YAML trên source branch theo phần 4: **chỉ `pull-requests` + `branches.main`**, không có `default`.
2. Push thay đổi YAML và kiểm tra PR run.
3. Push thêm một commit khác; kiểm tra expected **một PR run** từ selectors trong ví dụ.
4. Nếu vẫn còn runs khác, xem `triggers`, manual/scheduled runs hoặc CI ngoài.
5. Kiểm tra log để xác nhận smoke/test vẫn chạy; không chỉ dựa vào số lần chạy giảm.

### Phần C — Thử `changesets`

1. Thêm baseline step và docs step có `includePaths` cho `docs/**`/`README.md`.
2. Sửa file code trong repo lab, quan sát docs step skipped.
3. Sửa README/docs, xác nhận docs step chạy.
4. Thử `excludePaths` với PR docs-only và PR đổi cả docs lẫn code.
5. Giải thích **step skipped ≠ pipeline không được khởi chạy**.

### Phần D — Lọc theo nhánh đích

1. Nếu lab có `develop`, tạo PR vào `main` và một PR khác vào `develop` (trong phạm vi quyền).
2. Dùng `condition.state: BITBUCKET_PR_DESTINATION_BRANCH == "main"` trong step, ghi expected/actual.
3. **Tùy chọn:** Nếu hỗ trợ, dùng `triggers.pullrequest-push` gọi custom pipeline chỉ khi destination là main.
4. Kiểm tra không giữ đồng thời `pull-requests: '**'` thực hiện cùng trách nhiệm.
5. Nếu không được phép bật tính năng, ghi `NOT RUN` thay vì đoán kết quả.

### Phần E — Kiểm tra chất lượng và bảo mật

1. Ghi SHA source và destination, so `BITBUCKET_COMMIT` với working HEAD của PR pipeline.
2. Mở PR build statuses/merge checks và xác minh test phù hợp trên commit hiện tại.
3. Thảo luận vì sao `[skip ci]` có thể làm thiếu required build; không dùng nhãn đó để qua lab.
4. Kiểm tra YAML không có secret, không tự cho phép fork PR chạy trên runner có quyền production.
5. Báo cáo sự khác biệt trước/sau và một đề xuất cải tiến.

### Mẫu báo cáo

~~~text
Workspace / repository: ...
PR ID / source -> destination: ...
SHA và YAML ở baseline: ...
Run IDs baseline (selector/commit/status): ...
Nguyên nhân trùng: ...
YAML tối ưu và SHA sau thay đổi: ...
Run IDs tối ưu (selector/commit/status): ...
Test thực tế: PASS / FAIL / NOT RUN
Changesets docs step: RUN / SKIPPED / NOT RUN
Branch/destination filtering: ...
Advanced triggers (nếu có): ...
Build minutes quan sát: ...
PR build statuses/merge checks: ...
Quyền runner/secret/fork risks: ...
Điểm còn hạn chế và người xử lý: ...
~~~

### Tiêu chí hoàn thành

| Tiêu chí | Đạt khi |
| --- | --- |
| **Trigger semantics** | Phân biệt đúng default/branches/PR/custom và vì sao có hai runs. |
| **Cấu hình** | PR pattern khớp source, main branch có pipeline riêng. |
| **Giảm trùng** | Có run IDs chứng minh bỏ chạy cùng bộ test không cần thiết. |
| **Không mất kiểm soát** | Test cần thiết vẫn chạy, không dùng false-green hoặc `[skip ci]` để bypass. |
| **Changesets** | Biết include/exclude, PR vs branch commit scope và step skip. |
| **Destination** | Dùng đúng biến PR destination, không nhầm source pattern. |
| **Security** | Không cấp secrets production cho fork/untrusted code. |
| **Evidence** | Ghi expected/actual, SHA, log và lý do NOT RUN trung thực. |

## 15. Quy tắc quyết định trước khi triển khai thật

Đội nên trả lời:

| Câu hỏi | Quyết định cần ghi |
| --- | --- |
| Có cần CI trước khi mở PR không? | Có branch fast-check hay chỉ PR CI? |
| Bộ test nào bắt buộc? | Bước nào luôn chạy, bước nào được skip có điều kiện? |
| Nhánh đích nào cần integration test? | Mọi PR hay chỉ main/release? |
| Khi nào dùng scanner nặng? | Mỗi PR update, theo changed paths hay manual/scheduled? |
| Sau merge cần gì? | Main build, artifact, release smoke hoặc deployment gate? |
| Có CI ngoài và webhook không? | Ai quản lý status key, revision, retry và dedup? |
| PR từ fork xử lý thế nào? | Sandbox, review trước, không secrets production? |
| Khi pipeline skipped/failed? | Ai điều tra và merge checks xử lý thế nào? |
| Khi đổi tên nhánh hay monorepo layout? | Ai cập nhật glob/changesets và thử lại ma trận? |

**Đánh giá sau một sprint:** So số runs/build minutes, thời gian phản hồi PR, test bị skip, lỗi integration và số trường hợp thiếu required build. Tối ưu chỉ thành công khi **giảm công việc lặp nhưng vẫn giữ chứng cứ chất lượng đáng tin**.

## 16. Ghi nhớ

- `pull-requests` có thể chạy **thêm** bên cạnh `default` hoặc `branches` trên source đang có PR: hai runs thường là hệ quả cấu hình, không phải lỗi webhook.
- `default` không chạy khi đã có `branches` cụ thể khớp branch push, **nhưng không chặn PR pipeline**.
- Cấu hình đơn giản để giảm trùng: **`pull-requests: '**'` cho PR + `branches.main` sau merge**, bỏ `default`/feature checks khi không cần feedback trước PR.
- Nếu muốn feedback sớm, dùng branch fast-check **khác phạm vi** PR integration tests.
- Glob PR xét **source branch**, không phải destination; lọc destination bằng `BITBUCKET_PR_DESTINATION_BRANCH` hoặc `triggers` phù hợp.
- `changesets` giúp **skip step**, còn `triggers` có thể ngăn tạo run theo điều kiện. `triggers` **cộng dồn** selector truyền thống, phải tránh chồng lấn.
- `[skip ci]` và manual/custom dùng có chủ đích, **không thay required builds, review hoặc merge checks**.
- PR pipeline mô phỏng merge destination trước script, vì vậy working HEAD có thể khác commit kích hoạt; cần kiểm tra source/destination SHA và kết quả tích hợp.
- Giảm build trùng đúng cách phải **giữ bảo mật, quyền, test bắt buộc và bằng chứng trên commit hiện tại**.

## Tài liệu tham khảo chính thức

- [Atlassian — Pipeline start conditions](https://support.atlassian.com/bitbucket-cloud/docs/pipeline-start-conditions/)
- [Atlassian — Get started with Bitbucket Pipelines](https://support.atlassian.com/bitbucket-cloud/docs/get-started-with-bitbucket-pipelines/)
- [Atlassian — Step options and changesets](https://support.atlassian.com/bitbucket-cloud/docs/step-options/)
- [Atlassian — Dynamic step conditions](https://support.atlassian.com/bitbucket-cloud/docs/dynamic-step-conditions/)
- [Atlassian — Variables and secrets](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/)
- [Atlassian — Trigger pipelines on pull request to destination branch](https://support.atlassian.com/bitbucket-cloud/kb/trigger-pipelines-on-pull-request-to-destination-branch/)
- [Atlassian — Scheduled and manually triggered pipelines](https://support.atlassian.com/bitbucket-cloud/docs/pipeline-triggers/)
- [Atlassian — How to skip CI](https://support.atlassian.com/bitbucket-cloud/kb/how-to-skip-triggering-an-automatic-pipeline-build-using-skip-ci-label/)
- [Atlassian — Why a pipeline was not triggered](https://support.atlassian.com/bitbucket-cloud/kb/the-build-was-not-triggered-for-a-particular-commit/)
- [Atlassian — Check build status in a pull request](https://support.atlassian.com/bitbucket-cloud/docs/check-build-status-in-a-pull-request/)
- [Atlassian — Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/)
- [Atlassian — Deploy with pull requests](https://support.atlassian.com/bitbucket-cloud/docs/deploy-with-pull-requests/)
