# Cấu hình pipeline mặc định và pipeline theo nhánh hoặc tag trong Bitbucket Cloud

Trong một repository Git, nhóm có thể muốn **chạy unit test trên mọi nhánh**, **build đầy đủ khi cập nhật `main`**, **kiểm tra phiên bản trên `release/*`** và **đóng gói khi đẩy tag `v1.2.0`**. Bitbucket Pipelines giải quyết bài toán đó bằng tệp `bitbucket-pipelines.yml` trong repository, với ba bộ chọn cơ bản: **`default`**, **`branches`** và **`tags`**.

Bài thuộc chương **Pipelines cơ bản** của mô-đun **COLLABORATION_BITBUCKET**. Khi nhóm cộng tác qua workspace, repository Git, phân quyền, branch, pull request (PR) và code review, các pipeline tự động cung cấp bằng chứng kiểm thử trước khi merge. Một số workflow còn dùng webhook, runner và công cụ bảo mật. Trọng tâm bài này là **chọn đúng pipeline khi push branch hoặc tag**, hiểu phạm vi công việc và kiểm tra kết quả — không phải viết toàn bộ quy trình triển khai production.

> **Phạm vi:** Các ví dụ dùng **Bitbucket Cloud**. Lệnh Node.js/npm, tên nhánh, repository và tag là minh họa; chỉ áp dụng khi repository thật có `package.json`, `package-lock.json` và các script tương ứng. Giao diện, gói dịch vụ và giới hạn tài nguyên có thể thay đổi. Không sử dụng credential hoặc nhánh production để thử nghiệm.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Đặt tệp `bitbucket-pipelines.yml` đúng vị trí và giải thích `image`, `pipelines`, `step`, `script`.
2. Phân biệt pipeline **`default`** với quy tắc riêng trong **`branches`** và **`tags`**.
3. Viết YAML có pipeline riêng cho `main`, `develop`, `feature/*`, `release/**` và tag `v*`.
4. Dự đoán pipeline nào sẽ chạy khi push đến một branch hoặc đẩy Git tag.
5. Hiểu wildcard `*`, `**`, tên branch cụ thể và nguyên tắc chọn pattern phù hợp nhất.
6. Dùng **YAML anchors** để tái sử dụng các step mà không sao chép script nhiều lần.
7. Kiểm tra kết quả trong Bitbucket, phân biệt branch pipeline, tag pipeline và PR pipeline.
8. Tránh lặp kiểm thử ngoài ý muốn, sai pattern, dùng nhầm secret và tự động deploy thiếu kiểm soát.

## 2. Mô hình hoạt động của Bitbucket Pipelines

**Bitbucket Pipelines** là dịch vụ CI/CD tích hợp trong Bitbucket Cloud. Khi được bật và cấu hình, nó đọc tệp YAML trong repository để xác định **khi nào chạy**, **chạy trong môi trường nào** và **thực hiện lệnh gì**.

```mermaid
flowchart TD
    A["Git push branch hoặc tag"] --> B["Bitbucket đọc bitbucket-pipelines.yml của ref/commit"]
    B --> C{"Sự kiện nào?"}
    C -->|"Branch push"| D{"Có rule branches khớp?"}
    D -->|"Có"| E["Chạy pipeline branches được chọn"]
    D -->|"Không"| F{"Có pipelines.default?"}
    F -->|"Có"| G["Chạy default"]
    F -->|"Không"| H["Không có pipeline tự động tương ứng"]
    C -->|"Tag push"| I{"Có rule tags khớp?"}
    I -->|"Có"| J["Chạy pipeline tags được chọn"]
    I -->|"Không"| H
    E --> K["Docker container / runner: các step"]
    G --> K
    J --> K
    K --> L["Build status, logs và kết quả kiểm thử"]
    L --> M["Reviewer xem PR / merge checks"]
```

Sơ đồ chỉ minh họa **bộ chọn `default` / `branches` / `tags` truyền thống**. Bitbucket Cloud còn có `pull-requests`, `custom`, lịch chạy và cơ chế `triggers` nâng cao; các cơ chế này có thể bổ sung những lần chạy khác, sẽ được phân biệt ở phần sau.

### Các khái niệm cần nhớ

| Thuật ngữ | Ý nghĩa |
| --- | --- |
| **Pipeline** | Một lần chạy CI/CD theo một cấu hình cụ thể cho commit/ref. |
| **Step** | Đơn vị thực thi lệnh `script` trong môi trường riêng; các step tuần tự chạy theo thứ tự khai báo nếu không cấu hình song song. |
| **Image** | Container image cung cấp công cụ/runtime, ví dụ `node:22`. |
| **Branch** | Tham chiếu Git có thể di chuyển theo commit mới, ví dụ `feature/SHOP-214`. |
| **Tag** | Tham chiếu Git gắn với một phiên bản/commit được chọn, ví dụ `v1.2.0`. |
| **Build status** | Trạng thái kết quả chạy được Bitbucket hiển thị và có thể dùng trong merge checks. |
| **Runner** | Tùy chọn môi trường chạy job do tổ chức tự quản lý; không thay đổi ý nghĩa của `default`, `branches`, `tags`. |

**Lưu ý:** Mỗi step thường dùng container riêng. File tạo trong step trước **không mặc nhiên** có ở step sau, trừ khi dùng artifacts hoặc cơ chế lưu trữ phù hợp. Cache giúp tăng tốc dependency, không phải bằng chứng một bản build đã pass.

## 3. Chuẩn bị repository và bật Pipelines

Để làm theo trên repository sandbox, bạn cần:

- Có quyền đọc repository; có quyền **Write** trên nhánh làm việc để commit `bitbucket-pipelines.yml`.
- Repository thuộc workspace Bitbucket Cloud có thể sử dụng Pipelines theo gói/thiết lập đang dùng.
- Biết **nhánh tích hợp thực tế** (`main`, `develop` hoặc tên khác); không tự suy từ ví dụ.
- Có bộ lệnh **build/test chạy được ở local** và môi trường CI có đủ dependencies.
- Có quyền xem trang Pipelines, log và kết quả kiểm thử; thao tác bật Pipelines/cài đặt biến có thể đòi quyền quản trị.

### Khởi tạo cấu hình

1. Mở repository trên Bitbucket Cloud.
2. Chọn **Pipelines**; nếu chưa bật, thực hiện **Enable Pipelines** theo giao diện và quyền được cấp.
3. Chọn mẫu phù hợp công nghệ hoặc tự tạo tệp **`bitbucket-pipelines.yml`** tại **thư mục gốc** của repository.
4. Kiểm tra YAML trong branch thử nghiệm và tạo PR theo branch restrictions của nhóm.
5. Push commit chứa YAML để Bitbucket có thể đọc cấu hình và tạo lần chạy tương ứng.

Đúng đường dẫn:

```text
orders-api/
├── bitbucket-pipelines.yml   # Tên tệp chính xác ở root
├── package.json
├── package-lock.json
└── src/
```

Nếu đặt file ở `ci/bitbucket-pipelines.yml`, đặt sai chính tả hoặc chỉ lưu file **local chưa push**, Bitbucket sẽ không dùng nó như cấu hình chuẩn tại root theo ví dụ.

## 4. Bắt đầu với pipeline mặc định

`pipelines.default` định nghĩa pipeline tự động **dự phòng cho những branch không khớp rule cụ thể trong `pipelines.branches`**.

Ví dụ tối giản của một dự án Node.js có `npm test`:

```yaml
image: node:22

pipelines:
  default:
    - step:
        name: Run unit tests
        script:
          - npm ci
          - npm test
```

Giải thích:

- `image: node:22` yêu cầu môi trường Docker có Node.js 22; trong repository thật cần chọn phiên bản được hỗ trợ và cân nhắc pin image digest để tái lập cao.
- `pipelines:` là gốc của cấu hình các tuyến chạy.
- `default:` chứa danh sách step cho **branch push không được cấu hình riêng**.
- `- step:` là một đơn vị chạy; `name` là nhãn trong giao diện.
- `script` chứa lệnh shell thực thi trong container; lệnh thất bại (exit code khác 0) thường khiến step thất bại nếu không bị script che lỗi.
- `npm ci` dựa trên `package-lock.json`; nó sẽ lỗi nếu không có lockfile hoặc lockfile không nhất quán.

Với file trên, push đến `feature/login`, `main` hay `develop` **đều chạy default** vì chưa khai báo rule riêng cho branch nào.

**Điểm dễ nhầm:** `default` **không có nghĩa “pipeline chỉ chạy trên default branch của Git”**. `default` trong YAML là **fallback** cho nhánh không khớp cấu hình riêng, khác với nhánh mặc định có tên `main`.

## 5. Tạo pipeline riêng cho một nhánh

Khi cần quy tắc khác cho `main`, thêm `pipelines.branches`:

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
          name: Test and build on main
          script:
            - npm ci
            - npm test
            - npm run build
```

Nếu push:

| Branch được push | Pipeline được chọn | Vì sao |
| --- | --- | --- |
| `main` | `branches.main` | Có rule tên branch cụ thể. |
| `develop` | `default` | Chưa có rule `develop`. |
| `feature/SHOP-214` | `default` | Chưa có rule `feature/*`. |
| `release/1.2` | `default` | Chưa có rule `release/*`. |

**Không chạy đồng thời default và branches cho cùng một branch push** chỉ vì hai block cùng xuất hiện. Với bộ chọn truyền thống, khi `branches.main` khớp thì **default không phải pipeline bổ sung cho main**. Nếu muốn mọi branch đều chạy test, nhớ đặt test **trong mỗi rule riêng** hoặc dùng step tái sử dụng.

### Nhánh mặc định của repository không bắt buộc là main

Nếu repository dùng `master`, `trunk` hoặc `production`, rule `main:` sẽ chỉ khớp branch **thật sự tên `main`**, không tự bám theo cấu hình “default branch”. Hãy dùng đúng tên và chữ hoa/chữ thường thực tế.

## 6. Dùng glob pattern cho nhóm nhánh

`branches` và `tags` hỗ trợ **glob pattern** để chọn nhiều tên tham chiếu.

| Pattern | Khớp | Không khớp | Lưu ý |
| --- | --- | --- | --- |
| `main` | `main` | `Main`, `develop` | So khớp có phân biệt chữ hoa/chữ thường. |
| `'feature/*'` | `feature/SHOP-214` | `feature/SHOP-214/ui` | `*` không khớp dấu `/`. |
| `'feature/**'` | `feature/SHOP-214`, `feature/SHOP-214/ui` | `fix/SHOP-214` | `**` có thể khớp nhiều mức đường dẫn. |
| `'release/*'` | `release/1.2` | `release/1.2/rc1` | Phù hợp quy ước nhánh một mức. |
| `'release/**'` | `release/1.2`, `release/1.2/rc1` | `hotfix/1.2` | Bao phủ nhánh lồng nhau nếu nhóm cho phép. |
| `'v*'` | Tag `v1.2.0`, `v2.0.0-rc1` | Tag `release/1.2.0` | Pattern tag cũng dùng quy tắc glob. |
| `'**'` | Mọi tên branch/tag trong phạm vi block | — | Rất rộng; phải đặt trong dấu nháy. |

### Quy tắc viết YAML

- **Bọc dấu nháy đơn** cho pattern bắt đầu bằng `*`, ví dụ `'**'`, vì `*` có ý nghĩa đặc biệt với YAML aliases.
- Có thể trích dẫn mọi pattern để rõ ràng, ví dụ `'feature/*'`, `'v*'`.
- Dùng **dấu cách để thụt lề**, không dùng tab.
- Branch và tag **phân biệt chữ hoa/thường**: `'Release/*'` khác `'release/*'`.
- Không nhầm cú pháp **glob** với **regex**: `feature/*` không có nghĩa “dùng biểu thức chính quy tùy ý”.

### Nếu nhiều pattern cùng khớp thì sao?

Trong các bộ chọn **truyền thống** (`branches`, `tags`), Bitbucket chọn **rule phù hợp cụ thể nhất**, không lần lượt chạy mọi rule đều khớp. Ví dụ:

```yaml
pipelines:
  branches:
    'feature/*':
      - step:
          script:
            - echo "Generic feature"
    'feature/SHOP-214':
      - step:
          script:
            - echo "Specific feature"
```

Khi push `feature/SHOP-214`, pipeline của **tên cụ thể** được chọn thay vì pipeline `feature/*`. Vì vậy không nên khai báo nhiều pattern chồng lấn rồi dự đoán rằng các script sẽ **cộng dồn**. Nếu hai glob có độ ưu tiên không rõ, cần thử với tên branch cụ thể và kiểm tra hướng dẫn Atlassian.

## 7. Cấu hình hoàn chỉnh: default, branches và tags

Giả sử dự án Node.js của nhóm có:

- `npm test` để chạy unit tests;
- `npm run build` để tạo bản build;
- `package-lock.json` đã commit;
- branch `main`, `develop`, `feature/*`, `release/*`;
- tag phiên bản `v1.2.0`, `v1.3.0`...

Đây là **một mẫu YAML hoàn chỉnh ở mức build/test**, chưa triển khai sản phẩm:

```yaml
image: node:22

definitions:
  caches:
    npm: ~/.npm
  steps:
    - step: &unit-test
        name: Unit tests
        caches:
          - npm
        script:
          - npm ci
          - npm test

    - step: &build
        name: Build application
        caches:
          - npm
        script:
          - npm ci
          - npm run build

pipelines:
  # Fallback cho những branch không có rule riêng.
  default:
    - step: *unit-test

  branches:
    main:
      - step: *unit-test
      - step: *build

    develop:
      - step: *unit-test

    'feature/*':
      - step: *unit-test

    'release/**':
      - step: *unit-test
      - step: *build

  tags:
    'v*':
      - step: *unit-test
      - step: *build
```

### Đọc mẫu theo chiều từ trên xuống

1. **`image`:** các step dùng image Node.js trừ khi step tự ghi đè image.
2. **`definitions.caches.npm`:** khai báo cache `~/.npm` để hạn chế tải lại dependency. Cache không thay thế `npm ci`.
3. **`definitions.steps`:** khai báo hai step có **YAML anchor**: `&unit-test` và `&build`.
4. **`*unit-test`, `*build`:** alias tham chiếu các step đã định nghĩa; nhờ đó mỗi branch/tag không cần sao chép toàn bộ script.
5. **`default`:** cho branch không thuộc các rule trong `branches`, ví dụ `docs/update-readme`.
6. **`branches.main`:** chạy test **rồi** build trên `main`.
7. **`branches.develop` / `feature/*`:** chỉ chạy unit tests.
8. **`branches.'release/**'`:** chạy test + build trên nhánh release, kể cả tên lồng nhiều cấp.
9. **`tags.'v*'`:** khi đẩy tag phiên bản bắt đầu bằng `v`, chạy test + build đối với commit được tag tham chiếu.

### Cảnh báo về ví dụ

- `npm ci` và `npm test` phải thực sự có thể chạy trong dự án. Nếu app cần DB hoặc service container, phải cấu hình thêm `services` và biến môi trường phù hợp.
- `npm run build` chỉ chạy nếu `package.json` có script `build`.
- Hai step chạy trong container tách biệt. **Artifact từ bước build không tự chuyển sang bước tiếp theo** nếu pipeline sau này bổ sung deploy; cần `artifacts` hoặc kho lưu artifact.
- Image `node:22` là minh họa phiên bản runtime; pin image bằng tag/digest theo chính sách của nhóm để tránh sai lệch build.
- Ví dụ **không tự deploy** khi có tag, do việc đẩy tag không nên tự cấp quyền triển khai production.

## 8. Ma trận dự đoán khi push branch/tag

Áp dụng chính xác YAML ở phần 7:

| Sự kiện Git | Selector khớp | Các step dự kiến |
| --- | --- | --- |
| Push `main` | `branches.main` | Unit tests → Build |
| Push `develop` | `branches.develop` | Unit tests |
| Push `feature/SHOP-214` | `branches.'feature/*'` | Unit tests |
| Push `feature/SHOP-214/ui` | **`default`** | Unit tests; vì `feature/*` không khớp `/` lồng thêm. |
| Push `release/1.2` | `branches.'release/**'` | Unit tests → Build |
| Push `release/1.2/rc1` | `branches.'release/**'` | Unit tests → Build |
| Push `hotfix/urgent-login` | `default` | Unit tests |
| Push tag `v1.2.0` | `tags.'v*'` | Unit tests → Build |
| Push tag `v2.0.0-rc1` | `tags.'v*'` | Unit tests → Build |
| Push tag `release/1.2.0` | Không khớp `tags.'v*'` | Không có **tag pipeline** tương ứng trong mẫu. |

**Quy tắc quan trọng:** `default` không phải pipeline dự phòng cho một **tag push** chưa khớp `tags`. Nó là fallback dành cho **branch** trong bộ chọn truyền thống. Không suy ra một sự kiện đẩy tag đã chạy test chỉ vì branch tương ứng từng có pipeline xanh.

Một repository có thể tạo nhiều lần chạy theo **những sự kiện khác nhau**, ví dụ đẩy commit lên `main` trước, rồi đẩy tag vào commit đó sau; đây là hai sự kiện Git độc lập. Nếu thêm `pull-requests` hoặc `triggers` nâng cao thì có thể xuất hiện các lần chạy **bổ sung**, sẽ bàn ở phần 11.

## 9. Tạo và push branch để thử pipeline

Chỉ thực hiện với repository sandbox hoặc nhánh bạn được cấp quyền Write. Dùng tên branch đúng với YAML đang có:

```bash
git fetch origin
git switch main
git pull --ff-only origin main

# Tạo nhánh thử nghiệm từ nhánh nền được nhóm cho phép.
git switch -c feature/SHOP-214-ci-config

# Sau khi thêm hoặc chỉnh sửa bitbucket-pipelines.yml:
git add bitbucket-pipelines.yml
git diff --cached -- bitbucket-pipelines.yml
git commit -m "ci: configure branch and tag pipelines"
git push -u origin feature/SHOP-214-ci-config
```

Ở lần push đầu tiên, hãy xem **Pipelines** trên Bitbucket. Nếu branch `feature/SHOP-214-ci-config` khớp `feature/*`, cấu hình trong commit mới nhất sẽ chạy **Unit tests** theo YAML mẫu.

Nếu nhóm yêu cầu PR để thay đổi nhánh `main`, tạo PR từ branch thử nghiệm. Không push cấu hình CI trực tiếp vào `main` khi branch restrictions/merge checks không cho phép. Trước merge, reviewer cần xem script có truy cập secret, mạng và dịch vụ bên ngoài nào.

### Chạy một thử nghiệm kiểm tra fallback

Trên sandbox, tạo branch `docs/check-default` rồi commit một thay đổi tài liệu vô hại. Vì không có rule cho `docs/*`, pipeline **default** sẽ chạy. Nếu bạn muốn **không chạy CI trên docs-only change**, đó là yêu cầu điều kiện nâng cao; phải thiết kế riêng chứ không kỳ vọng `default` tự bỏ qua file Markdown.

### Ghi nhận lần chạy

Lưu tên branch, commit SHA, selector mong đợi, pipeline ID/trạng thái, tên step và thời gian. Nếu pipeline không chạy, so sánh đúng tên branch (có phân biệt chữ hoa/thường), vị trí tệp YAML và trạng thái bật Pipelines.

## 10. Tạo tag và kiểm tra tag pipeline

Git tag thường đại diện cho **một phiên bản hoặc một điểm phát hành**. Một tag không phải branch; trong quá trình chạy tag pipeline, `BITBUCKET_TAG` có thể có giá trị còn `BITBUCKET_BRANCH` không nhất thiết có.

### Tạo annotated tag trên một commit đã xác minh

```bash
# Đọc commit hiện tại; chỉ tag khi đã xác nhận đây là commit cần gắn phiên bản.
git rev-parse HEAD
git log -1 --oneline

# Ví dụ: tag phiên bản trên commit hiện tại của sandbox.
git tag -a v1.2.0 -m "Release candidate v1.2.0"

# Chỉ đẩy đúng tag cần thử.
git push origin v1.2.0
```

Khi Bitbucket nhận **tag push** `v1.2.0`, quy tắc `tags.'v*'` trong YAML **ở revision mà tag tham chiếu** phải được kiểm tra để xác định pipeline. Hãy chắc chắn commit được gắn tag **đã có** cấu hình `tags` phù hợp; nếu tag trỏ tới commit cũ chưa có YAML, không nên kỳ vọng tag pipeline hiện hành trên `main` tự được dùng.

**Không chạy `git push --tags` vô điều kiện** trong repository thực: lệnh này có thể đẩy hàng loạt tag local ngoài dự kiến. Không force-push, xóa hoặc di chuyển release tag khi chưa có quy trình kiểm soát và thông báo cho nhóm.

### Annotated tag và lightweight tag

Bitbucket Pipelines có thể khớp quy tắc `tags` cho **Git tag** phù hợp; không chỉ tên branch. Việc tổ chức dùng lightweight hay annotated tags nên theo quy ước release. Annotated tag giữ thêm thông điệp/người tạo tag; riêng việc có tag **không chứng minh** code đã được review hoặc artifact đủ điều kiện production.

### Khi tag không chạy

Kiểm tra lần lượt:

1. Tag có được **push lên remote** hay mới tồn tại local?
2. Tên tag có đúng glob `'v*'`? `v1.2.0` khác `V1.2.0`.
3. Commit được tag trỏ đến có `bitbucket-pipelines.yml` với rule `tags` phù hợp không?
4. Repository có bật Pipelines và còn đủ khả năng chạy theo gói/quota không?
5. Giao diện **Pipelines** có hiển thị lần chạy lỗi hoặc pending cho tag/commit đó không?

## 11. Quan hệ với PR pipelines và các cách kích hoạt khác

Khi nhóm sử dụng PR và code review, cần phân biệt các bộ chọn:

| Bộ chọn | Kích hoạt điển hình | Quan hệ với `default` |
| --- | --- | --- |
| `default` | Push lên branch **không khớp** `branches`. | Pipeline fallback cho branch. |
| `branches` | Push lên branch khớp tên/pattern. | Thay cho `default` trên branch tương ứng. |
| `tags` | Push tag khớp tên/pattern. | Độc lập với `default` dành cho branch. |
| `pull-requests` | PR được tạo/cập nhật với source branch khớp quy tắc. | Có thể chạy **ngoài** pipeline branch/default → dễ trùng build. |
| `custom` | Chạy thủ công hoặc theo lịch đã cấu hình. | Không tự chạy chỉ vì push commit nếu dùng theo cơ chế custom thông thường. |
| `triggers` nâng cao | Điều kiện dựa trên sự kiện/biểu thức. | Có thể **cộng dồn** với các selector truyền thống khi cùng khớp. |

Ví dụ PR pipeline bổ sung (không cần đặt vào YAML mẫu nếu chưa có yêu cầu):

```yaml
pipelines:
  pull-requests:
    '**':
      - step:
          name: PR checks
          script:
            - npm ci
            - npm test
```

Với một PR có source branch `feature/SHOP-214`, khi cùng cấu hình `branches.'feature/*'` và `pull-requests.'**'`, bạn có thể thấy **hai lần chạy riêng** cho commit/PR. Hãy thiết kế rõ một pipeline kiểm tra branch và pipeline kiểm tra sự kết hợp source–destination, thay vì tạo hai job giống hệt mà không có mục đích.

**Không tự coi PR pipeline là tag pipeline.** PR gắn với branch nguồn và có cơ chế kiểm tra trong ngữ cảnh PR; tag pipeline gắn với commit của tag và quy ước phiên bản. Nếu hệ thống có `triggers` nâng cao, các điều kiện có thể được tính tích lũy; không áp dụng nhầm “chỉ một pattern” của `branches/tags` truyền thống cho mọi cơ chế mới.

## 12. Bảo mật và kiểm soát phát hành theo branch/tag

### Chạy CI không đồng nghĩa được phép deploy

YAML:

```yaml
pipelines:
  tags:
    'v*':
      - step:
          name: Verify release tag
          script:
            - echo "Validate release candidate"
```

chỉ xác định **khi nào chạy** và **lệnh nào chạy**. Nó không tự yêu cầu approval, không xác minh ai được phép tạo tag, không bảo vệ secret và không tự thiết lập merge checks.

Để phát hành an toàn:

- Bảo vệ **source/destination branch** bằng repository permissions và branch restrictions; yêu cầu PR/review/merge checks phù hợp.
- Không để tag do người có quyền Write không phù hợp tạo ra một **đường deploy production tự động** mà không có cổng kiểm soát bổ sung.
- Sử dụng **deployment environments**, deployment variables và deployment permissions theo gói dịch vụ; với nhánh production quan trọng, cân nhắc **manual step**, người được phép deploy và approvals nội bộ.
- Khi build artifact theo tag, lưu commit SHA, tag và checksum/artifact ID để có thể truy vết bản được triển khai.
- Runner tự quản lý vẫn phải tuân thủ cơ chế bảo vệ secret và quyền hệ thống; runner không tự làm một pipeline “đáng tin”.

### Ví dụ tách bước xác minh và triển khai thủ công

Đoạn sau chỉ là mô tả cấu hình **bổ sung** cho tag pipeline sau khi test/build đã chạy; thao tác thực thi production cần script và chính sách riêng:

```yaml
pipelines:
  tags:
    'v*':
      - step:
          name: Verify release source
          script:
            - echo "Verify commit and build results"
      - step:
          name: Approve production deployment
          trigger: manual
          deployment: production
          script:
            - echo "Demo only: no actual deployment"
```

Đây là **step thủ công trong YAML**, không phải approval bảo mật duy nhất. Tùy gói và cấu hình, việc ai có quyền kích hoạt step/deploy còn phụ thuộc **deployment permissions** và phân quyền repository. Đừng gắn credential production vào script minh họa hoặc log.

### Biến môi trường hữu ích

| Biến | Dùng trong trường hợp | Ghi chú |
| --- | --- | --- |
| `BITBUCKET_BRANCH` | Pipeline chạy trong ngữ cảnh branch. | Không mặc định có giá trị khi chạy tag pipeline. |
| `BITBUCKET_TAG` | Pipeline được kích hoạt bằng tag. | Dùng kiểm tra tên phiên bản, không tự chứng minh tag đáng tin. |
| `BITBUCKET_COMMIT` | Mọi lần chạy gắn với commit Git. | Nên ghi lại trong metadata artifact/log. |
| `BITBUCKET_REPO_SLUG` | Nhận diện repository hiện hành. | Có thể đổi khi đổi tên repo; UUID ổn định hơn cho tích hợp. |
| `BITBUCKET_PIPELINE_UUID` | Một lần chạy pipeline. | Không phải commit hash hoặc tag. |

Ví dụ kiểm tra an toàn, không in secrets:

```bash
printf 'commit=%s\nbranch=%s\ntag=%s\n' \
  "$BITBUCKET_COMMIT" "${BITBUCKET_BRANCH:-}" "${BITBUCKET_TAG:-}"
```

Biến tự định nghĩa cho token/khóa truy cập nên đặt tại **Repository settings → Pipelines → Repository variables** hoặc **deployment variables** với tùy chọn **Secured**. Việc masking trong log có giới hạn; không in secret ra console, đưa vào artifact hay truyền ra endpoint không được phép.

## 13. Xem kết quả và chẩn đoán khi pipeline không chạy như dự kiến

### Cách xem trên Bitbucket Cloud

1. Mở repository → **Pipelines**.
2. Chọn lần chạy gắn với branch, tag hoặc commit bạn đang kiểm tra.
3. Đối chiếu **ref**, **commit SHA**, **pipeline type** và **thời điểm**.
4. Mở các step để đọc log, trạng thái và mã lỗi thực tế.
5. Nếu dùng PR, xem **build status**/merge checks trên PR tương ứng; lưu ý PR có thể còn các điều kiện reviewer, task hoặc quyền merge khác.
6. Khi thay YAML, kiểm tra log của **lần chạy mới**; kết quả xanh của commit cũ không chứng minh cấu hình hiện tại đúng.

### Bảng lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách khắc phục |
| --- | --- | --- |
| Không chạy pipeline sau push branch. | Chưa bật Pipelines, file YAML không ở root/không được commit, branch không có rule và cũng không có default. | Kiểm tra thiết lập, path và ref/commit đang chứa YAML. |
| Push `main` nhưng chỉ thấy test của default. | YAML mà lần chạy đọc chưa có `branches.main` hoặc branch tên khác, cấu hình chưa được merge. | Xác nhận Git ref, commit và nội dung YAML thực tế. |
| `feature/SHOP-214/ui` không chạy rule `feature/*`. | `*` không khớp slash lồng nhau. | Dùng `'feature/**'` khi muốn nhiều cấp hoặc đổi quy ước branch. |
| YAML báo lỗi parse near `*`. | Pattern bắt đầu bằng `*` không được quote, hoặc thụt lề sai. | Dùng `'**'`, `'v*'` và thụt lề bằng spaces. |
| Một rule branch cụ thể không chạy khi đã có rule tổng quát. | Rule cụ thể ghi đè lựa chọn của glob chung. | Xem độ ưu tiên; đặt step bắt buộc trong rule cụ thể. |
| Tag `v1.2.0` không chạy. | Tag chỉ ở local, commit được tag thiếu YAML/rule, tên tag không khớp. | `git push origin v1.2.0`, kiểm tra commit của tag và `tags`. |
| Thấy hai build cho một PR. | Cả branch/default và pull-requests pipeline cùng chạy, hoặc thêm trigger nâng cao. | Phân biệt run type, thiết kế loại kiểm tra khác nhau hoặc bỏ trùng hợp lý. |
| `npm ci` thất bại. | Không có lockfile, lockfile khác `package.json`, runtime không phù hợp. | Kiểm tra scripts, lockfile và image. |
| `npm run build` báo Missing script. | Repo không khai báo script `build`. | Dùng lệnh build thật của project. |
| Step 2 không tìm thấy output step 1. | Mỗi step dùng container riêng, artifact chưa được khai báo. | Khai báo và chuyển `artifacts` hoặc lưu artifact theo quy trình. |
| Build xanh dù test trong log lỗi. | Script che exit status, dùng `|| true` hoặc bỏ qua test. | Đảm bảo lệnh quan trọng trả exit code khác 0 và được kiểm tra. |
| Pipeline không chạy sau commit. | Commit message có `[skip ci]` hoặc `[ci skip]` theo quy tắc hỗ trợ, hoặc có hạn chế khác. | Đọc message và chính sách tổ chức; không dùng skip CI để bỏ qua kiểm tra bắt buộc. |
| Có pipeline nhưng vẫn không thể merge. | Thiếu approvals, task còn mở, build check không đạt hoặc không có quyền merge. | Xem PR merge checks và branch restrictions riêng. |

### Quy trình điều tra ngắn

```text
1. Đúng repo và branch/tag?
2. Đúng commit/ref có bitbucket-pipelines.yml?
3. YAML hợp lệ và Pipelines đã bật?
4. Sự kiện branch hay tag?
5. Pattern nào khớp cụ thể nhất? Có fallback default không?
6. Có PR/custom/trigger khác tạo run bổ sung không?
7. Step đã chạy và fail ở lệnh nào?
8. Build status, approvals, merge checks, quyền merge hiện ra sao?
```

Bitbucket có trình **kiểm tra cấu hình YAML** trong hướng dẫn/công cụ Pipelines; nên dùng validator tương ứng trước khi merge thay đổi CI. Validator giúp phát hiện lỗi cấu trúc nhưng không chứng minh script, credential hoặc triển khai production sẽ thành công.

## 14. Thực hành theo kịch bản

**Tình huống:** Một nhóm có repository sandbox `acme-dev/orders-api`. Nhóm muốn test nhanh mọi nhánh, build đầy đủ trên `main` và `release/*`, đồng thời chạy kiểm tra phiên bản khi push tag `v*`. Bạn không được yêu cầu deploy thật.

### Phần A — Thiết kế YAML

1. Tạo tệp `bitbucket-pipelines.yml` ở root với `image` đúng công nghệ đã chọn.
2. Viết `pipelines.default` chạy một lệnh test **có thật**.
3. Thêm `branches.main` chạy test rồi build.
4. Thêm `branches.'feature/*'` chạy unit test.
5. Thêm `branches.'release/**'` chạy test rồi build.
6. Thêm `tags.'v*'` để kiểm tra và đóng gói trên commit tag.
7. Tái sử dụng step với YAML anchors nếu nhiều selector chạy lệnh tương tự.

Nếu repository không dùng Node.js, thay các lệnh `npm` bằng bộ test/build phù hợp; nội dung học cần đúng **cách chọn pipeline**, không phụ thuộc ngôn ngữ lập trình.

### Phần B — Dự đoán và xác minh

Không cần tạo tất cả branch/tag thật. Trước hết điền kết quả dự kiến cho các event sau:

| Event | Dự đoán rule |
| --- | --- |
| Push `main` | ... |
| Push `docs/readme` | ... |
| Push `feature/SHOP-214` | ... |
| Push `feature/SHOP-214/ui` | ... |
| Push `release/2.0/rc1` | ... |
| Push tag `v2.0.0` | ... |
| Push tag `release/2.0.0` | ... |

Sau đó chọn **một branch sandbox** và **một tag thử nghiệm không ảnh hưởng phát hành** theo quyền được cấp. Kiểm tra trong Pipelines: commit SHA, ref, step nào chạy, log và trạng thái.

### Phần C — Câu hỏi tự kiểm tra

1. `pipelines.default` có chỉ chạy trên nhánh Git mặc định `main` không?
2. Khi push `main` có cả `default` và `branches.main`, Bitbucket chọn gì?
3. Tại sao `'feature/*'` không khớp `feature/a/b`?
4. Pattern `'**'` khác `'*'` như thế nào?
5. Vì sao cần đặt `'v*'` trong dấu nháy khi viết YAML?
6. Tag `v1.2.0` có tự triển khai production chỉ vì tên bắt đầu bằng `v` không?
7. Tại sao phải xem `bitbucket-pipelines.yml` ở commit được tag trỏ tới?
8. Cấu hình `pull-requests` có thể khiến một PR tạo thêm build ngoài branch pipeline không?
9. Vì sao test pass trên một commit cũ chưa bảo đảm PR HEAD đã được kiểm thử?
10. Artifact tạo ở step trước có tự động tồn tại ở container step sau không?
11. Nếu build xanh nhưng `npm test` không chạy, phải kiểm tra gì?
12. Vì sao gói dịch vụ, branch restrictions và deployment permissions vẫn quan trọng khi đã cấu hình tag pipeline?

**Gợi ý:** (1) Không, default là fallback cho branch; (2) branches.main; (3) `*` không khớp slash; (4) `**` khớp nhiều cấp; (5) `*` có nghĩa đặc biệt trong YAML; (6) không, YAML chỉ chạy lệnh đã khai báo, deploy cần kiểm soát; (7) pipeline lấy cấu hình theo ref/commit; (8) có; (9) nội dung source đã thay đổi; (10) không, cần artifacts/lưu trữ; (11) script, exit code và step; (12) để giới hạn người có quyền phát hành và bảo vệ secret/môi trường.

## 15. Checklist trước khi merge cấu hình pipeline

- [ ] `bitbucket-pipelines.yml` có đúng tên và ở **root** repository.
- [ ] Pipelines đã được bật và thành viên có quyền cần thiết để xem/chạy.
- [ ] `default` chỉ được dùng cho những branch không có selector riêng.
- [ ] Tất cả branch quan trọng (`main`, `develop`, `release/*`) có quy tắc chính xác.
- [ ] Các pattern có `*` được quote, dùng `*`/`**` đúng theo quy ước tên.
- [ ] Đã kiểm tra trường hợp rule cụ thể ghi đè glob tổng quát.
- [ ] Tag release có naming convention rõ ràng, ví dụ `v1.2.0`.
- [ ] Tag pipeline chạy trên **đúng commit** có YAML và đã được review.
- [ ] Script thực sự tồn tại, runtime/image và lockfile phù hợp.
- [ ] Test/build lỗi phải trả exit status thất bại; không vô tình nuốt lỗi.
- [ ] Cache, artifacts và container isolation được hiểu rõ.
- [ ] Không có secret thật trong YAML, log hoặc artifact.
- [ ] Tác vụ triển khai quan trọng có quyền, môi trường và xác nhận phù hợp.
- [ ] PR pipelines/triggers nâng cao không gây trùng lặp vô ý.
- [ ] Reviewer đã xem log của commit mới nhất và merge checks tương ứng.
- [ ] Đã thử bằng branch/tag sandbox và ghi nhận kết quả.

## 16. Tài liệu tham khảo chính thức

- [Atlassian — Get started with Bitbucket Pipelines](https://support.atlassian.com/bitbucket-cloud/docs/get-started-with-bitbucket-pipelines/): bật Pipelines, tệp cấu hình ở root và cơ chế chạy.
- [Atlassian — Pipeline start conditions](https://support.atlassian.com/bitbucket-cloud/docs/pipeline-start-conditions/): `default`, `branches`, `tags`, `pull-requests` và `triggers` nâng cao.
- [Atlassian — Use glob patterns on the Pipelines YAML file](https://support.atlassian.com/bitbucket-cloud/docs/use-glob-patterns-on-the-pipelines-yaml-file/): cú pháp `*`, `**`, so khớp và ưu tiên giữa pattern.
- [Atlassian — Bitbucket Pipelines configuration reference](https://support.atlassian.com/bitbucket-cloud/docs/bitbucket-pipelines-configuration-reference/): các thuộc tính cấu hình và tính hợp lệ của step/pipeline.
- [Atlassian — YAML anchors](https://support.atlassian.com/bitbucket-cloud/docs/yaml-anchors/): tái sử dụng step bằng `&anchor` và `*alias`.
- [Atlassian — Variables and secrets](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/): biến môi trường, `BITBUCKET_BRANCH`, `BITBUCKET_TAG` và secured variables.
- [Atlassian — Scheduled and manually triggered pipelines](https://support.atlassian.com/bitbucket-cloud/docs/pipeline-triggers/): custom pipelines và lịch chạy.
- [Atlassian — Step options](https://support.atlassian.com/bitbucket-cloud/docs/step-options/): script, image, caches, artifacts và môi trường thực thi riêng.

## Tổng kết

Để chọn đúng Bitbucket Pipelines theo sự kiện Git, hãy nhớ **`default` là fallback cho branch**, **`branches` chọn pipeline theo tên hoặc glob của nhánh**, còn **`tags` áp dụng cho Git tag phù hợp**. Với bộ chọn truyền thống, một rule cụ thể thay cho fallback hoặc pattern tổng quát; `*` không khớp dấu slash nhưng `**` có thể khớp. Viết các step kiểm thử tái sử dụng được, push lên **đúng branch/tag đã được phép**, xem log theo **commit SHA**, rồi đối chiếu với PR review và merge checks. Cấu hình chọn thời điểm chạy CI **không thay thế** chính sách phân quyền và an toàn phát hành.
