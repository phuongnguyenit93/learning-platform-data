# Chia sẻ cấu hình và sử dụng pipeline cha–con khi được hỗ trợ trên Bitbucket Cloud

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **YAML anchors**, **shared pipeline configurations** (import/export), **parent/child pipelines** và **Dynamic Pipelines**; chọn đúng cơ chế tránh cấu hình lặp.
2. Xác định **điều kiện hỗ trợ theo gói**: chia sẻ cấu hình Pipelines được Atlassian ghi là tính năng **Bitbucket Cloud Premium**; kiểm tra khả năng chạy child pipeline trên workspace thực tế trước khi áp dụng.
3. Tạo file cấu hình chia sẻ trong **cùng repository** với `definitions.pipelines` và import qua `definitions.imports`.
4. Export một pipeline trong repository dùng chung bằng `export: true` rồi import ở **repository khác trong cùng workspace**, sử dụng branch hoặc tag theo chiến lược quản lý phiên bản.
5. Khai báo một **parent pipeline** dùng `step.type: pipeline` và `custom` để chạy **child pipeline** trong cùng repository/cùng commit.
6. Truyền **input-variables** và **artifacts** qua ranh giới cha–con đúng cú pháp, biết các giới hạn, quyền, những biến không được truyền và cách chẩn đoán lỗi.
7. Tổ chức kiểm thử song song, bảo vệ secrets, runner, code review, branch restrictions, merge checks và deployment policy khi dùng cấu hình tái sử dụng.
8. Xác minh kết quả qua **run ID, commit SHA, cấu hình thực thi, artifact, log và trạng thái child**, không nhầm “đã import” với “đã chạy đạt”.

Đây là bài thuộc chương **Pipeline nâng cao** của mô-đun **COLLABORATION_BITBUCKET**. Mô-đun hướng dẫn nhóm phát triển cộng tác bằng workspace, Git repository, phân quyền, branch, pull request, code review, merge checks, Bitbucket Pipelines, webhook, runner và bảo mật. Khi một workspace có nhiều service, những pipeline tương tự nhau thường dẫn đến sao chép YAML, cấu hình lệch nhau và khó audit. Bài này trình bày **hai hướng mở rộng được Bitbucket Cloud hỗ trợ khi đúng điều kiện**: chia sẻ **định nghĩa** và chia nhỏ **quy trình thực thi**.

> **Phạm vi:** Bitbucket **Cloud**, không lấy cú pháp này áp dụng cho Bitbucket Data Center/Jenkins/GitLab CI. Các tên workspace, repository, tag, commit, branch và kết quả là **ví dụ giả định**. Tính năng và giới hạn thay đổi theo thời điểm/gói dịch vụ: đọc tài liệu Atlassian hiện hành và thử trên sandbox trước khi bật trên repository sản xuất. Không có lệnh nào trong bài chủ động triển khai production hoặc làm thay đổi tài nguyên ngoài bài tập.

## 1. Bài toán: nhiều service, nhiều YAML và một tiêu chuẩn CI

Giả sử workspace `acme-platform` có:

- `checkout-api`: dịch vụ thanh toán Node.js.
- `catalog-api`: dịch vụ danh mục Node.js.
- `orders-web`: ứng dụng web.
- `ci-standards`: repository do nhóm Platform Engineering quản lý.

Mỗi repo cần lint, unit test và quét phụ thuộc trước khi merge. Nếu ba repo sao chép hàng trăm dòng `bitbucket-pipelines.yml`, khi nâng phiên bản Node hoặc thêm cổng kiểm tra bảo mật, nhóm phải sửa từng file. Ngược lại, một pipeline monolithic chạy tất cả service theo thứ tự có thể chậm và khó theo dõi.

Hai vấn đề cần giải riêng:

1. **Chia sẻ cấu hình**: “Làm sao nhiều pipeline dùng chung một định nghĩa YAML?” → **YAML anchors** hoặc **shared pipeline import/export**.
2. **Chia nhỏ thực thi**: “Làm sao một run điều phối nhiều nhóm bước độc lập?” → **parent/child pipelines** và có thể chạy các children song song.

Một cơ chế tái sử dụng YAML không tự sinh một **child pipeline**; ngược lại một child pipeline không tự chia sẻ YAML qua các repository. Chúng giải quyết hai trục **cấu hình** và **orchestration** khác nhau.

### 1.1. Sơ đồ quyết định

```mermaid
flowchart TD
    A["Muốn giảm lặp hoặc chia nhỏ CI/CD?"] --> B{"Vấn đề chính?"}
    B -- "Lặp đoạn YAML cùng file" --> C["YAML anchors + aliases"]
    B -- "Tái sử dụng definition" --> D{"Có Premium và<br/>cùng workspace?"}
    D -- "Có" --> E["Shared Pipelines<br/>export/import"]
    D -- "Không" --> F["Fallback: anchors, scripts,<br/>Docker images, templates"]
    B -- "Tách run thành các mô-đun" --> G{"Parent/Child được hỗ trợ?"}
    G -- "Có" --> H["step type: pipeline<br/>custom child trong cùng repo"]
    G -- "Không" --> I["Dùng steps/stages/parallel<br/>hoặc API điều phối có kiểm soát"]
    H --> J["Kiểm tra SHA, logs,<br/>artifacts, quyền và gates"]
    E --> J
```

### 1.2. Bảng so sánh

| Cơ chế | Phạm vi | Tái sử dụng điều gì? | Điều kiện/giới hạn đáng nhớ |
| --- | --- | --- | --- |
| **YAML anchors** | Trong một tài liệu YAML | Đoạn cấu hình như step | Không tạo pipeline con, không phải import file khác. |
| **Shared pipeline configurations** | Trong repo hoặc nhiều repo **cùng workspace** | Định nghĩa pipeline YAML | **Premium**, import/export, kiểm soát quyền và version. |
| **Parent/Child pipelines** | **Cùng repository**, cùng commit | Một pipeline được gọi như một bước trong parent | `type: pipeline`, child ở `pipelines.custom`, chỉ **1 tầng**. |
| **Parallel steps** | Trong một pipeline | Thực thi các step song song | Không tự tách thành run child riêng. |
| **Dynamic Pipelines** | Repo/workspace theo ứng dụng Forge | Biến đổi cấu hình **khi chạy** | **Premium**, cần app/provisioning và quản trị độc lập. |
| **API trigger** | Tùy API/identity được cấp | Tạo run qua REST API | Không mặc nhiên có quan hệ cha–con hoặc chia sẻ artifacts. |

**Kết luận phần này:** Chọn cơ chế theo nhu cầu và gói đang sử dụng, không trộn những từ “reuse”, “template”, “trigger” và “child” như các chức năng đồng nghĩa.

## 2. Kiểm tra khả năng hỗ trợ và quyền trước khi cấu hình

### 2.1. Chia sẻ cấu hình là tính năng Premium

Theo trang **Share Pipelines Configurations** của Atlassian, tính năng dùng `definitions.imports` và `export: true` để chia sẻ định nghĩa pipeline là **Bitbucket Cloud Premium only**.

Trước khi dùng:

1. Mở **Workspace settings / Plan details** và xác nhận gói hiện hành.
2. Xác định repository **xuất** và repository **nhập** cùng **workspace** khi import liên repository.
3. Kiểm tra Bitbucket Pipelines đã bật và tệp `bitbucket-pipelines.yml` có trên branch/commit cần chạy.
4. Kiểm tra người sửa YAML có quyền phù hợp ở repository của họ.
5. Chọn repo thử nghiệm, không đổi trực tiếp cấu hình CI nhiều repo sản xuất.
6. Nếu tính năng không có trong gói, dùng phương án thay thế ở phần 10 thay vì thử né điều kiện qua file khác.

**Lưu ý:** Chia sẻ cấu hình **nội bộ cùng repository** bằng cơ chế Premium cũng khác với YAML anchors cơ bản. Khi không có Premium, bạn vẫn có thể dùng **anchors trong một YAML** mà không cần import/export.

### 2.2. Parent/Child phải được xác minh theo môi trường

Atlassian có tài liệu riêng cho **Parent/Child Pipelines** và `Child pipeline step options`. Đây là một khả năng được mô tả cho **Bitbucket Cloud**, nhưng không nên suy “tài khoản của tôi chắc chắn chạy được” chỉ vì thấy cú pháp trên web. Phải kiểm tra:

- Bitbucket Cloud workspace/repo đang dùng có chấp nhận `type: pipeline` theo trình kiểm tra cấu hình hiện tại không?
- Tệp YAML trên branch được chọn đã khai báo `pipelines.custom.<child-name>` chưa?
- Người chạy có quyền pipeline và có đủ build minutes/concurrency/runner capacity không?
- Các tính năng song song, artifact, variables và bước triển khai có tương thích flow thực không?
- Có chính sách bảo mật ngăn mã PR/fork chưa được tin cậy đọc secrets hay dùng runner nội bộ không?

**Không khẳng định child pipelines là Premium-only nếu tài liệu tính năng không công bố điều kiện đó**; kiểm tra khả dụng thực tế và kế hoạch workspace. Đối với shared configuration, điều kiện Premium là rõ ràng.

### 2.3. Quyền chỉnh pipeline và kiểm soát merge

`bitbucket-pipelines.yml` là **mã có thể thực thi shell commands**. Người có quyền thay YAML có thể ảnh hưởng test, dependencies, secrets, cách gọi runner và hành động phát hành. Vì vậy:

- Thay đổi CI phải được review qua pull request và có owner rõ.
- Nhánh main/release dùng **branch restrictions** và **merge checks** theo policy.
- Repo chứa YAML chia sẻ cần có owner Platform Engineering và quy trình version/phê duyệt.
- Các biến secured/deployment và token phải cấp quyền tối thiểu.
- Runner nội bộ phải được cô lập; không cho code từ fork không đáng tin tự do dùng quyền production.
- Không coi việc một build “SUCCESSFUL” là bảo đảm mọi test, scan và deployment đã hoàn thành.

## 3. Giảm lặp trong một file bằng YAML anchors

**YAML anchor** tạo một đoạn cấu hình đặt tên và **alias** để tham chiếu lại đoạn đó. Đây là kỹ thuật YAML được Bitbucket Pipelines hỗ trợ, không cần có một repository xuất chung.

### 3.1. Ví dụ `&` và `*`

```yaml
image: node:22

definitions:
  steps:
    - step: &unit-tests
        name: Unit tests
        script:
          - npm ci
          - npm test

pipelines:
  branches:
    develop:
      - step: *unit-tests
    main:
      - step: *unit-tests
```

Trong ví dụ:

- `&unit-tests` định nghĩa anchor trên đối tượng step.
- `*unit-tests` tái sử dụng step ở các nhánh khác nhau.
- Khi sửa `npm test` ở anchor, các nơi dùng alias kế thừa định nghĩa mới.
- Không xuất hiện **pipeline run con**; Bitbucket vẫn chạy các step trong pipeline được chọn.

Tệp trên chỉ hoạt động nếu repository Node.js có `package.json` và script `test` hợp lệ. `npm ci` đòi hỏi lockfile phù hợp.

### 3.2. Override bằng `<<:`

```yaml
image: node:22

definitions:
  steps:
    - step: &base-checks
        name: Default checks
        script:
          - npm ci
          - npm test

pipelines:
  branches:
    develop:
      - step: *base-checks
    main:
      - step:
          <<: *base-checks
          name: Checks on main
```

`<<: *base-checks` thêm các field từ mapping gốc, và `name` trong block mới ghi đè field tương ứng. Không dùng merge keys một cách máy móc với các danh sách như `script`; khi override một danh sách, phải hiểu **toàn bộ giá trị mới có thể thay giá trị cũ**.

### 3.3. Khi nào anchors không đủ?

- Tái sử dụng cấu hình giữa **nhiều file hoặc repository khác nhau**.
- Muốn một nhóm Platform quản lý **một nguồn YAML** dùng chung toàn workspace.
- Muốn chốt và nâng version shared pipeline độc lập với từng repository.
- Muốn tạo một **child run** có trạng thái, biến và artifact boundary riêng.

YAML anchors thông thường có phạm vi **một tài liệu YAML**; không giả định alias `*unit-tests` ở file khác được import xuyên file mà không có cơ chế hỗ trợ.

## 4. Shared pipeline trong cùng repository (Premium)

### 4.1. Mô hình

Repository `checkout-api` có:

```text
checkout-api/
├── bitbucket-pipelines.yml
└── .bitbucket/
    └── shared-pipelines.yml
```

File `.bitbucket/shared-pipelines.yml` giữ các **pipeline definitions**; file root `bitbucket-pipelines.yml` **import** những definition đó khi khởi chạy theo trigger. Đây là tái sử dụng **định nghĩa YAML** trong cùng repo, không làm phát sinh một repository, một child run hay step đặc biệt.

### 4.2. File được chia sẻ: `.bitbucket/shared-pipelines.yml`

```yaml
definitions:
  pipelines:
    lint-and-unit:
      - step:
          name: Lint and unit test
          image: node:22
          script:
            - npm ci
            - npm run lint
            - npm test
```

Tài liệu Atlassian yêu cầu file YAML chia sẻ ngoài file root dùng hậu tố `*pipelines.yml`; đường dẫn `.bitbucket/shared-pipelines.yml` là một ví dụ hỗ trợ. Các định nghĩa chia sẻ đặt dưới **`definitions.pipelines`**, không đặt thành `pipelines.custom` ở file xuất này.

Không cần `export: true` nếu chỉ import giữa các file **trong cùng repository và cùng ngữ cảnh**, giúp giới hạn phạm vi chia sẻ không cần thiết.

### 4.3. File root: `bitbucket-pipelines.yml`

```yaml
definitions:
  imports:
    local-checks: .bitbucket/shared-pipelines.yml

pipelines:
  pull-requests:
    "**":
      import: lint-and-unit@local-checks
  custom:
    verify-on-demand:
      import: lint-and-unit@local-checks
```

Giải thích:

1. `definitions.imports` khai báo alias **`local-checks`** trỏ tới path của nguồn cấu hình.
2. `lint-and-unit` là tên pipeline trong `definitions.pipelines` của file đã chia sẻ.
3. `import: lint-and-unit@local-checks` theo cấu trúc **`pipeline-name@import-source-name`**.
4. Có thể dùng shared definition dưới trigger PR hoặc custom theo tài liệu.
5. Script `npm ...` thực thi **trong repository nhập/config đang chạy**, không tự clone repo khác.

**Điểm đáng nhớ:** Khóa `import` không giống `type: pipeline`. Import chọn **YAML definition dùng để cấu hình một pipeline**; child step tạo **một run con trong lúc parent đang chạy**.

### 4.4. Kiểm tra hiệu lực

1. Kiểm tra gói Premium và file chia sẻ có trong branch/commit được chạy.
2. Đảm bảo path `.bitbucket/shared-pipelines.yml` đúng chữ hoa/thường và hậu tố.
3. Đảm bảo `lint-and-unit` tồn tại dưới `definitions.pipelines`.
4. Chạy một pipeline custom trong sandbox, không dùng lệnh production.
5. Ghi pipeline run, SHA và các steps được import thực tế; đọc log để biết `npm test` đã được thực thi chưa.
6. Nếu editor giao diện không validate file YAML chia sẻ, kiểm tra cú pháp/tài liệu và thử build thực tế.

**Không suy “import hợp lệ” = “mã đã qua test”**. Cấu hình import chỉ nói cách lấy định nghĩa; bước kiểm tra có thể vẫn fail vì dependency, script, quyền mạng hoặc runner.

## 5. Chia sẻ pipeline giữa nhiều repository trong cùng workspace (Premium)

### 5.1. Bài toán của nhóm Platform Engineering

Đội Platform muốn ba repository `checkout-api`, `catalog-api` và `orders-web` sử dụng một định nghĩa test tiêu chuẩn, nhưng không muốn ai cũng phải copy `npm ci`, `npm test` hoặc bước quét tương tự vào từng YAML. Họ tạo repository riêng:

```text
Workspace: acme-platform
Exporter repository: ci-standards
Exporter file: .bitbucket/shared-pipelines.yml

Importer repositories:
- checkout-api
- catalog-api
- orders-web
```

Các repository **phải cùng workspace** khi dùng tính năng share config theo tài liệu hiện hành. Đây không phải cơ chế import YAML từ GitHub, một workspace khác hoặc URL bất kỳ.

### 5.2. File xuất ở repo `ci-standards`

```yaml
export: true

definitions:
  pipelines:
    org-node-checks:
      - step:
          name: Organization Node checks
          image: node:22
          script:
            - npm ci
            - npm run lint
            - npm test
```

Lưu file trên branch/tag được quản lý, ví dụ path `.bitbucket/shared-pipelines.yml`.

Ở đây `export: true` **phải nằm ở cấp root của YAML**, không nằm dưới `definitions` hay `pipelines`. Nó cho phép **những repository khác trong cùng workspace** sử dụng định nghĩa đã công bố. Vì vậy hãy xem đây là một thao tác mở quyền **chia sẻ cấu hình CI** trong workspace, cần owner phê duyệt.

**Không** đưa private key, token, mật khẩu, dữ liệu khách hàng hoặc nội dung lệnh chứa secret hardcode vào file xuất; những repository khác trong workspace có thể suy ra nội dung qua build/config dù người dùng không có quyền đọc trực tiếp source repo.

### 5.3. File nhập tại repo `checkout-api` — pin bằng tag

```yaml
definitions:
  imports:
    platform-checks: ci-standards:v1.2.0:.bitbucket/shared-pipelines.yml

pipelines:
  branches:
    main:
      import: org-node-checks@platform-checks
  custom:
    verify-platform-checks:
      import: org-node-checks@platform-checks
```

Để YAML này chạy được trong thực tế:

- Workspace phải dùng gói hỗ trợ **shared pipeline configurations**.
- Repo `ci-standards` phải **cùng workspace**.
- Git tag `v1.2.0` **thực sự tồn tại** trên repo xuất.
- File export phải ở đúng path và có `export: true`.
- Có định nghĩa tên `org-node-checks` dưới `definitions.pipelines`.
- Importer `checkout-api` phải có dependencies/scripts mà `npm` cần.
- Pipeline đang chạy phải được cấp đúng scopes/secrets trong importer; không mặc định được dùng credential của repo xuất.

Theo tài liệu, import source có thể ở một trong ba dạng:

```text
<file-path>                             # Cùng repository, cùng ref hiện tại
<exporting-repo-slug>:<branch-or-tag>  # File bitbucket-pipelines.yml của repo xuất
<exporting-repo-slug>:<branch-or-tag>:<file-path>
                                        # Một file YAML khác của repo xuất
```

Khai báo alias trong `definitions.imports` và tham chiếu với:

```text
<pipeline-name>@<import-source-alias>
```

**Không dùng tên workspace trong import slug** khi hợp đồng API chỉ yêu cầu repository slug và ref ở **cùng workspace**. Không được tùy tiện dùng commit SHA thay cho branch/tag nếu cú pháp phiên bản hiện hành chỉ công bố branch/tag.

### 5.4. Sử dụng export từ file root của repository khác

Nếu repo xuất đặt shared definitions ngay trong `bitbucket-pipelines.yml`, import source chỉ cần **repository slug + ref**:

```yaml
# Tại repository nhập
definitions:
  imports:
    platform-defaults: ci-standards:main

pipelines:
  custom:
    check-on-demand:
      import: org-node-checks@platform-defaults
```

Điều kiện: file **`bitbucket-pipelines.yml` của repo `ci-standards`** phải có `export: true` ở root và định nghĩa `org-node-checks` trong `definitions.pipelines`. Dạng này khác nguồn có `:path` ở ví dụ trước.

### 5.5. Dùng branch hay tag để import?

| Tham chiếu trong import source | Khi chạy lấy cấu hình nào? | Thích hợp | Rủi ro |
| --- | --- | --- | --- |
| `ci-standards:main` | HEAD của `main` ở repo export tại thời điểm import | Cập nhật tiêu chuẩn tập trung, thử nghiệm liên tục | Một merge mới ở exporter có thể thay đổi CI của nhiều repo ngay khi chạy. |
| `ci-standards:v1.2.0` | Commit mà tag `v1.2.0` chỉ tới | Release CI ổn định, rollout theo phiên bản | Phải nâng tag ở từng importer khi muốn cập nhật. |
| `ci-standards:main:.bitbucket/shared-pipelines.yml` | File path tại HEAD của branch `main` | Share từ YAML tách riêng | Rủi ro thay đổi cấu hình upstream không kiểm soát. |
| `ci-standards:v1.2.0:.bitbucket/shared-pipelines.yml` | File path tại commit của tag `v1.2.0` | Mô hình quản trị phiên bản rõ ràng | Phải bảo vệ tag, không di chuyển tag đã công bố. |

**Khuyến nghị cho production:** Dùng **tag release bất biến theo chính sách**, gắn với PR/review và changelog của repository xuất. Với sandbox hoặc khi muốn cập nhật tự động, branch HEAD là lựa chọn linh hoạt nhưng nên có kiểm soát đặc biệt với thay đổi upstream.

### 5.6. Toàn pipeline rerun khác rerun một step

Một chi tiết quan trọng trong tài liệu Atlassian:

- **Rerun toàn bộ pipeline** đã import từ branch: cấu hình **được import lại** tại thời điểm rerun. Nếu branch của exporter đã đổi, pipeline rerun có thể dùng YAML mới dù repository nhập không đổi commit.
- **Rerun chỉ một step**: cấu hình step đó **giữ như lần chạy ban đầu**, không lấy phiên bản mới của file export.

Ví dụ:

```text
T1: importer run #501 sử dụng ci-standards:main ở commit X.
T2: platform team sửa YAML exporter; main nay ở commit Y.
T3: rerun toàn pipeline #501 -> có thể import config Y.
T4: rerun chỉ step đã thất bại -> giữ config step của lần đầu.
```

Đây là lý do cần ghi **ref và revision của shared configuration**, không chỉ SHA source code. Khi điều tra một lỗi build có vẻ không tái hiện được, hỏi cả “pipeline import từ cấu hình nào?”.

### 5.7. Quy tắc và giới hạn import

Theo tài liệu Share Pipelines Configurations:

1. **Tối đa 50 import sources** được khai báo trong một file pipeline.
2. Tên pipeline import phải **exact match**; không hỗ trợ glob matching cho pipeline name.
3. Shared configs chỉ chia sẻ trong **cùng workspace**.
4. Cross-repo cần `export: true`; same-repo cùng file không cần cờ đó.
5. Nếu import từ **ref khác của chính repository**, tài liệu yêu cầu `export: true` cho kiểu tham chiếu theo repo/ref.
6. Định nghĩa dùng chung có thể được gọi từ nhiều pipeline start conditions mà Bitbucket hỗ trợ.
7. Cú pháp import inline kiểu `repo-slug:ref:pipeline-name` tồn tại như **legacy**, nhưng Atlassian khuyến nghị định nghĩa `definitions.imports` rõ ràng.

Ví dụ import cùng repo nhưng từ tag khác (cần cờ export theo hợp đồng cross-ref):

```yaml
definitions:
  imports:
    pinned-same-repo: checkout-api:v1.2.0:.bitbucket/shared-pipelines.yml

pipelines:
  custom:
    pinned-check:
      import: org-node-checks@pinned-same-repo
```

Như mọi ví dụ import, nó chỉ hợp lệ nếu file và tag thật sự tồn tại trong repo.

### 5.8. Kế thừa variables, secrets, images và caches

Đây là phần **dễ gây sự cố bảo mật nhất** khi import từ repo khác.

**Variables/secrets:**

- Bước chạy được import sử dụng các **variables và secrets của repository nhập** theo scopes hiện hành.
- **Không chuyển giá trị variables/secrets của repository xuất** sang repository nhập.
- Nếu exported script tham chiếu `$PACKAGE_TOKEN` và importer có biến cùng tên, script có thể dùng biến đó theo quyền/ngữ cảnh của importer.
- Vì vậy **không đặt token thật trong file YAML được export**; quản lý secrets và quyền của importer độc lập.
- Với custom pipeline dùng shared configuration, Atlassian ghi một **giới hạn đã biết**: các giá trị input variable nhập trong UI lúc runtime **có thể không được chuyển vào thực thi imported pipeline**; giá trị **default trong cấu hình được export** được dùng. Kiểm tra kỹ trước khi dựa vào input nhạy cảm.

**Global options và definitions:**

Khi cả exporter và importer cùng khai báo các global options như `image`, `clone`, `size`, `max-time`, `docker` hoặc definitions `caches`/`services` trùng tên, tài liệu nói **ưu tiên những giá trị trong repository xuất** cho pipeline được import.

Ví dụ:

```text
Exporter: image=node:22, service redis:6
Importer: image=node:20, service redis:7
Imported pipeline: có thể chạy theo image/services của exporter.
```

Do vậy, trước khi dùng imported pipeline cho workload nhạy cảm, hãy xem cả **cấu hình exporter**: chỉ kiểm tra `bitbucket-pipelines.yml` của importer có thể chưa biết chính xác image hoặc service thực thi.

### 5.9. Shared YAML không tự chia sẻ file script của repo xuất

Giả sử exporter có:

```text
ci-standards/
├── .bitbucket/shared-pipelines.yml
└── scripts/security-check.sh
```

Nếu shared YAML gọi:

```yaml
script:
  - ./scripts/security-check.sh
```

Điều đó **không tự làm file `security-check.sh` xuất hiện trong workspace của importer**. Theo KB Atlassian, chức năng share config chỉ chia sẻ **YAML definition**, không cấp quyền đọc/clone nội dung Git của repo xuất.

Những lựa chọn phù hợp:

- Đặt script đã được review trong từng repository nhập (hoặc package được quản lý).
- Đóng gói tool trong **Docker image có version/digest** và cấp quyền tải an toàn.
- Tải script từ nguồn được phê duyệt theo checksum/signature và quyền tối thiểu **nếu chính sách cho phép**.
- Dùng thư viện CI chuẩn đã có các bước trong container, tránh việc chạy trực tiếp nội dung tải từ Internet chưa kiểm chứng.

Không “giải quyết” bằng `curl URL | sh` chạy code tùy ý hoặc chia sẻ Git access token rộng cho mọi importer.

## 6. Quản trị thay đổi cấu hình được chia sẻ

### 6.1. Mô hình sở hữu

Repository `ci-standards` nên có:

- **Owner**: nhóm Platform Engineering chịu trách nhiệm nội dung exported YAML.
- **Code owners/reviewers**: người có hiểu biết về CI security, image, secrets, build minutes.
- **Branch restrictions**: chỉ người được phép sửa `main` hoặc tạo tag chính thức.
- **Pull request và merge checks**: để kiểm tra YAML và tác động lên các importer.
- **Change log/release notes**: nêu thay đổi cần chú ý, breaking changes và cách rollback.
- **Danh sách importer**: repo nào đang dùng branch live, repo nào pin tag.

Không cấp quyền sửa exporter quá rộng vì **một thay đổi upstream có thể ảnh hưởng nhiều pipeline** tại workspace.

### 6.2. Quy trình nâng phiên bản có kiểm soát

```mermaid
flowchart TD
    A["PR vào repo exporter"] --> B["Review bảo mật/YAML<br/>và unit test config"]
    B --> C["Chạy canary importer<br/>trên sandbox"]
    C --> D{"Bằng chứng đạt?"}
    D -- "Không" --> E["Sửa exporter, test lại"]
    E --> B
    D -- "Có" --> F["Tag v1.3.0 có kiểm soát"]
    F --> G["PR cập nhật import ref<br/>ở các repo tiêu thụ"]
    G --> H["Review/CI/merge checks<br/>của từng importer"]
    H --> I["Theo dõi runs + rollback<br/>qua tag cũ khi cần"]
```

Đây là quy trình đề xuất cho production, không phải hành vi bắt buộc do Bitbucket tự tạo. Mỗi repository nhập có lifecycle riêng và phải qua review/CI theo chính sách.

### 6.3. Cách ghi bằng chứng cấu hình

```text
Importing repository: acme-platform/checkout-api
Source commit: <FULL_SHA>
Pipeline run: <RUN_LINK_AND_NUMBER>
Imported name: org-node-checks
Import source: ci-standards:v1.2.0:.bitbucket/shared-pipelines.yml
Exporter ref/commit: <TAG_AND_RESOLVED_SHA>
Actual image/tools: <FROM_CONFIG_AND_LOG>
Status/tests: <ACTUAL_RESULTS>
Reviewer: <APPROVED_USER_OR_TEAM>
```

Không điền “PASS” hoặc một SHA giả định như thể đã chạy. Nếu pipeline import ref branch HEAD thì phải ghi **revision exporter ở lúc import** nếu cần khả năng tái hiện.

## 7. Parent/Child Pipelines: một pipeline gọi pipeline khác

### 7.1. Định nghĩa và điểm khác với import

Ở Bitbucket Cloud, **parent pipeline** chạy một step kiểu `type: pipeline` để kích hoạt **child pipeline** được khai báo trong `pipelines.custom` của **cùng repository**. Child có run/steps riêng nhưng được parent điều phối.

Luồng cơ bản:

1. Parent bắt đầu bởi trigger `default`, `branches`, `pull-requests` hoặc `custom`.
2. Parent chạy những step cần thiết trước, ví dụ build một file.
3. Đến một step có `type: pipeline`, Bitbucket khởi tạo child có tên ở `custom`.
4. Child chạy trên **cùng repository và cùng commit** với parent.
5. Parent **chờ** child hoàn thành; trạng thái step parent phản ánh kết quả child.
6. Nếu child thành công, parent chuyển tới step tiếp theo; nếu child fail, parent cũng phản ánh lỗi theo cơ chế mặc định.

**Không cần Git push mới** chỉ để gọi một child: child được parent kích hoạt khi runtime gặp step này. **Không tự clone hoặc chạy pipeline từ repository khác** theo cách `type: pipeline`: tính năng này không tương đương import config chéo repository.

### 7.2. Sơ đồ quan hệ

```mermaid
flowchart TD
    P["Parent run: main @ SHA A"] --> B["Build / kiểm tra input"]
    B --> C["step type: pipeline<br/>custom: child-check"]
    C --> D["Child run: same repo<br/>same SHA A"]
    D --> E["Child steps:<br/>validate/test/report"]
    E --> F{"Child result"}
    F -- "Successful" --> G["Parent tiếp tục:<br/>đọc report/đánh giá"]
    F -- "Failed / stopped" --> H["Parent step nhận lỗi<br/>không tự qua gate"]
```

### 7.3. Ví dụ nhỏ nhất: parent gọi child

**Một file `bitbucket-pipelines.yml` trong repo sandbox:**

```yaml
image: alpine:3.20

pipelines:
  custom:
    parent-check:
      - step:
          name: Prepare parent
          script:
            - echo "Preparing parent run"

      - step:
          name: Start child
          type: pipeline
          custom: child-check

      - step:
          name: Final parent check
          script:
            - echo "Child completed successfully"

    child-check:
      - step:
          name: Check inside child
          script:
            - echo "Running child pipeline"
            - test -n "$BITBUCKET_COMMIT"
```

Điểm chính:

- `parent-check` là một custom pipeline để người học chạy **thủ công** từ UI; chỉ định nghĩa không tự kích hoạt.
- `child-check` cũng là custom pipeline, nhưng được gọi bởi parent khi tới `type: pipeline`.
- `type: pipeline` đặt **bên trong step**, `custom: child-check` là tên **chính xác**, phân biệt hoa/thường.
- Một step kiểu child **không chứa `script`**; các lệnh thực thi được viết **trong định nghĩa child**.
- Child có thể có nhiều step và được Bitbucket theo dõi riêng; parent chờ kết quả.
- Tên `child-check` phải tồn tại dưới `pipelines.custom` trong **repo và revision đang chạy**.

Ví dụ chỉ chạy `echo` và `test`, không truy cập mạng nội bộ, không triển khai, không dùng secret.

### 7.4. Cách thử trên UI

1. Bật Bitbucket Pipelines cho repository sandbox theo chính sách.
2. Tạo branch và đặt `bitbucket-pipelines.yml` ở thư mục gốc.
3. Commit/push, mở PR để review YAML và các scripts sẽ chạy.
4. Sau khi repo/branch được phép chạy, vào **Pipelines → Run pipeline**.
5. Chọn branch chứa hai custom definitions và chọn `parent-check`.
6. Chạy và quan sát step **Start child** cùng run child liên kết.
7. Đọc log child và status step parent.
8. Lưu commit SHA, build numbers/run links và kết luận chỉ dựa trên thông tin thực.

Nếu editor/API báo không nhận `type: pipeline`, kiểm tra gói và khả năng tính năng trên workspace; không thay thế nó bằng một `pipe:` tùy tiện rồi tuyên bố đã có parent/child.

## 8. Truyền biến cho child pipeline

### 8.1. Mặc định biến gì có sẵn?

Vì child chạy trong **cùng repository**, các biến workspace/repository được cấp trong ngữ cảnh child có thể được đọc theo quy tắc thông thường; những built-in variables của child được thiết lập theo run của nó. Tuy nhiên:

- **Custom input variables**, **output variables** hoặc giá trị runtime từ parent **không tự xuất hiện** trong child.
- Cần truyền tường minh bằng `input-variables` tại step gọi child khi muốn dùng một giá trị runtime của parent.
- **Secured variables không được chuyển qua `input-variables`** theo tài liệu; tham chiếu secured variable trong trường truyền này sẽ làm step lỗi.
- Điều này **không có nghĩa** được phép in secured repository variable ra log ở child: bí mật vẫn phải chịu policy, scope và kiểm soát quyền thực thi.

### 8.2. Ví dụ truyền giá trị tĩnh và biến có sẵn

```yaml
image: alpine:3.20

pipelines:
  custom:
    parent-with-input:
      - step:
          name: Invoke QA child
          type: pipeline
          custom: qa-child
          input-variables:
            TEST_LEVEL: basic
            SOURCE_COMMIT: $BITBUCKET_COMMIT

    qa-child:
      - step:
          name: QA summary
          script:
            - echo "Level is $TEST_LEVEL"
            - echo "Commit is $SOURCE_COMMIT"
            - test "$TEST_LEVEL" = "basic"
```

`input-variables` là **mapping** `KEY: VALUE`, không phải danh sách `- name:` như phần khai báo input cho một custom pipeline khi chạy trực tiếp.

Ở ví dụ này, `TEST_LEVEL` là chuỗi tĩnh và `SOURCE_COMMIT` là biến built-in được truyền tường minh. Không có token, password hay email nhạy cảm.

### 8.3. Truyền output variable từ step trước

Trong parent, một step trước đó có thể xuất giá trị:

```yaml
image: alpine:3.20

pipelines:
  custom:
    parent-variable-demo:
      - step:
          name: Produce build label
          script:
            - echo "BUILD_LABEL=qa-example" >> "$BITBUCKET_PIPELINES_VARIABLES_PATH"
          output-variables:
            - BUILD_LABEL

      - step:
          name: Call child with label
          type: pipeline
          custom: show-label
          input-variables:
            CHECK_LABEL: $BUILD_LABEL

    show-label:
      - step:
          name: Read input label
          script:
            - test "$CHECK_LABEL" = "qa-example"
            - echo "Label accepted"
```

Đoạn trên chỉ tạo nhãn không nhạy cảm. `output-variables` thuộc **step thực thi shell thông thường** của parent, không thuộc step `type: pipeline`. Nếu môi trường không hỗ trợ output variables, cần kiểm tra tài liệu và dùng cơ chế thích hợp thay vì dựa vào giá trị chưa tồn tại.

### 8.4. Quy tắc tên biến và giới hạn

| Thuộc tính | Quy tắc từ tài liệu |
| --- | --- |
| `input-variables` | Mapping tên → giá trị tại step gọi child |
| Tên biến | Chữ ASCII, số và `_`; **không bắt đầu bằng số** |
| Số lượng | **Tối đa 20** input variables cho một `type: pipeline` step |
| Nội dung value | Giá trị tĩnh hoặc **`$NAME` là toàn bộ value** để tham chiếu một biến được phép |
| Undefined variable | Tham chiếu biến chưa khai báo/không có giá trị hợp lệ có thể làm parent step lỗi |
| Secured variable | **Không được truyền** qua `input-variables` |
| Repository/workspace variables | Có sẵn trong child theo ngữ cảnh repo và chính sách bảo mật |

Ví dụ sai:

```yaml
input-variables:
  API_SECRET: $PRODUCTION_API_KEY     # Không chuyển secured secret
  1TEST: "smoke"                     # Tên bắt đầu bằng số
  VERSION: "v-$BITBUCKET_BUILD_NUMBER" # Không dùng interpolation trộn text ở đây
```

Muốn tạo version dạng `v-123`, nên tạo output variable từ step parent hoặc tính trong child bằng lệnh đã kiểm soát, rồi truyền nguyên `$NAME` nếu có hỗ trợ.

### 8.5. Bảo mật khi dùng input

- Chỉ truyền tham số **không nhạy cảm** như tên test suite, mức kiểm tra, tên module.
- Giới hạn `TEST_LEVEL` vào tập giá trị được chấp nhận trong **script child**; đừng chỉ tin dữ liệu gửi sang.
- Không dùng `eval "$USER_INPUT"` hay gọi shell command tạo từ input chưa kiểm tra.
- Không suy rằng input variable có thể thay **quyền deploy**: deployment permissions và approval là lớp riêng.
- Log chỉ những tham số thực sự cần cho audit; không ghi token/secrets.

## 9. Chuyển artifact giữa parent và child

### 9.1. Hai chiều và hai lớp khai báo

Parent có thể tạo một artifact để child dùng; child có thể tạo report để gửi ngược lại parent. Cơ chế được tài liệu gọi:

- `artifacts.upload` **trên child-trigger step**: chọn artifact đã có ở parent để **chia sẻ vào child**.
- `artifacts.download` **trên child-trigger step**: chọn artifact đã được child tạo để **trả về parent** sau khi child thành công.

Các step **tạo ra file** vẫn phải khai báo artifact theo cú pháp `artifacts` thông thường. Chỉ liệt kê tên ở child-trigger step **không tự tạo file**.

### 9.2. Ví dụ đầy đủ: build input → child tạo report → parent kiểm tra

```yaml
image: alpine:3.20

pipelines:
  custom:
    parent-artifact-demo:
      - step:
          name: Prepare input artifact
          script:
            - echo "test-data-v1" > input.txt
          artifacts:
            - input.txt

      - step:
          name: Run validation child
          type: pipeline
          custom: validate-input
          input-variables:
            CHECK_LEVEL: strict
          artifacts:
            upload:
              - input.txt
            download:
              - report.txt

      - step:
          name: Parent verifies report
          script:
            - test -s report.txt
            - grep -q "RESULT=OK" report.txt
            - echo "Child report verified"

    validate-input:
      - step:
          name: Validate the input
          script:
            - test -s input.txt
            - test "$CHECK_LEVEL" = "strict"
            - echo "RESULT=OK" > report.txt
            - echo "LEVEL=$CHECK_LEVEL" >> report.txt
          artifacts:
            - report.txt
```

Giải thích từng bước:

1. Parent tạo `input.txt` rồi khai báo nó là một pipeline artifact.
2. Child-trigger step có `artifacts.upload: [input.txt]` nên child được cung cấp file đó.
3. Child kiểm tra file và biến `CHECK_LEVEL`, tạo `report.txt`.
4. Child khai báo `report.txt` là artifact đầu ra của step thực thi.
5. Parent chỉ nhận `report.txt` qua `artifacts.download` **sau khi child thành công**.
6. Step parent tiếp theo **phải kiểm tra file tồn tại và có nội dung**, không tin rằng download luôn có file.

Đây là ví dụ tối giản chạy trên Alpine, không yêu cầu npm, secret hoặc dịch vụ bên ngoài.

### 9.3. Quy tắc matching quan trọng

Theo tài liệu:

- Có thể tham chiếu artifact bằng **tên artifact được khai báo** hoặc **đường dẫn chính xác**.
- Một glob pattern `dist/**` khai báo artifact **không mặc định khớp** `dist/app.js` khi truyền theo tên/path: phải khớp đúng cách định nghĩa artifact.
- Khi có nhiều step tạo artifact cùng tên, hệ thống có thể chọn artifact **gần nhất** theo quy tắc.
- Nếu không tìm thấy artifact được liệt kê trong `upload`/`download`, Bitbucket có thể **bỏ qua mà không báo lỗi**.
- File từ child được trả về parent **chỉ khi child thành công**.
- Giới hạn **tối đa 20 upload và 20 download artifacts** cho một child-trigger step.

Vì việc thiếu file có thể không khiến ngay child-trigger step báo lỗi, các step tiêu thụ nên xác minh rõ bằng `test -f`/`test -s`, checksum và nội dung phù hợp.

### 9.4. Artifacts không phải kho release lâu dài

Artifact giữa pipeline steps phục vụ **truyền dữ liệu trong vòng đời CI**; không nên coi là registry bất biến, Git commit hoặc Bitbucket Downloads. Với gói build quan trọng:

- Ghi SHA của source và checksum file.
- Dùng artifact registry/kho được phê duyệt cho bản phát hành cần lưu lâu.
- Không truyền dữ liệu chứa token/PII qua artifacts nếu chính sách cấm.
- Nếu child kiểm tra image/binary sẽ deploy, phải xác minh **chính artifact đã scan** là artifact được parent dùng để phát hành.

## 10. Chạy nhiều child pipelines song song và hiểu giới hạn

### 10.1. Parallel children

Khi những công việc độc lập như kiểm tra dependency và rà license không phụ thuộc kết quả lẫn nhau, parent có thể gọi nhiều children trong **`parallel`**. Parent sẽ đợi tất cả cùng hoàn thành.

```yaml
image: alpine:3.20

pipelines:
  custom:
    parallel-audit-parent:
      - step:
          name: Prepare candidate
          script:
            - echo "candidate-for-demo" > package.txt
          artifacts:
            - package.txt

      - parallel:
          - step:
              name: Security demo
              type: pipeline
              custom: security-child
              artifacts:
                upload:
                  - package.txt
                download:
                  - security-report.txt

          - step:
              name: License demo
              type: pipeline
              custom: license-child
              artifacts:
                upload:
                  - package.txt
                download:
                  - license-report.txt

      - step:
          name: Collect reports
          script:
            - test -s security-report.txt
            - test -s license-report.txt
            - echo "Both demo reports are present"

    security-child:
      - step:
          name: Create mock security report
          script:
            - test -s package.txt
            - echo "DEMO_SECURITY_REPORT_ONLY" > security-report.txt
          artifacts:
            - security-report.txt

    license-child:
      - step:
          name: Create mock license report
          script:
            - test -s package.txt
            - echo "DEMO_LICENSE_REPORT_ONLY" > license-report.txt
          artifacts:
            - license-report.txt
```

**Đặc biệt:** Hai báo cáo ở đây chỉ là **nội dung mô phỏng** để học truyền artifacts. Những câu `echo "DEMO..."` **không thực hiện quét bảo mật/license thật**; không dùng kết quả này làm merge check hoặc approval phát hành.

### 10.2. Điều kiện chạy song song

| Điều kiện | Vì sao quan trọng |
| --- | --- |
| Child tasks độc lập | Không phụ thuộc một child vừa sửa dữ liệu chung mà child khác chưa biết. |
| Runner/build minutes đủ | Chạy parallel có thể tăng mức sử dụng đồng thời và chi phí. |
| Artifacts khác tên hoặc có quy tắc rõ | Tránh ghi đè report từ nhiều child. |
| Có giới hạn timeout | Một child treo có thể khiến parent chờ lâu. |
| Tác vụ có idempotency | Retry/rerun không tạo trùng issue, package hoặc deployment. |
| Parent kiểm tra kết quả | Một child fail không được “nhìn lướt” qua như thể cả nhóm đều pass. |

### 10.3. Giới hạn của parent/child trong tài liệu Atlassian

| Giới hạn | Giá trị/ý nghĩa |
| --- | --- |
| **Độ sâu lồng nhau** | **1 tầng**: parent → child, **child không được gọi tiếp child khác**. |
| **Số `type: pipeline` steps** | **Tối đa 20** trong một pipeline. |
| **`input-variables`** | **Tối đa 20**/child-trigger step. |
| **Artifacts vào child** | **Tối đa 20** `upload` entries/child-trigger step. |
| **Artifacts từ child** | **Tối đa 20** `download` entries/child-trigger step. |
| **Vị trí child** | Định nghĩa dưới **`pipelines.custom` trong cùng repository**. |
| **Commit** | Child chạy **cùng commit** với parent. |
| **Deployment** | **Không được** đặt deployment steps/stages trong child hoặc `deployment` ở step `type: pipeline`. |
| **Manual steps** | Child có thể tạm dừng ở manual step được hỗ trợ; parent hiển thị cần hành động và chờ tiếp tục. |

Với nhu cầu nhiều tầng (parent → child → grandchild) hoặc chạy ở nhiều repo độc lập, cần thay đổi kiến trúc: điều phối cấp parent, sử dụng parallel steps, shared definition hoặc orchestrator phù hợp, không cố lách giới hạn một tầng bằng YAML không được hỗ trợ.

### 10.4. Những thuộc tính KHÔNG đặt ở step `type: pipeline`

Theo **Child pipeline step options**, trigger step này **không thực thi script của riêng nó**; nó tạo một child run. Một số thuộc tính step thông thường **không được hỗ trợ** tại đây:

```text
script            # Không chạy ở child-trigger step
deployment        # Không hỗ trợ
image
runs-on
size
runtime
clone
caches
oidc
output-variables
stage
```

Đặt những thuộc tính cho môi trường thực thi như `image`, `runs-on`, `caches`, `script` **trong step thông thường thuộc định nghĩa child**, không đặt ở trigger step.

Ví dụ **SAI**:

```yaml
- step:
    name: Wrong child trigger
    type: pipeline
    custom: security-child
    image: alpine:3.20  # Sai: image thuộc step thật của child
    script:
      - echo "This is not executed here"
```

Ví dụ **ĐÚNG**:

```yaml
- step:
    name: Trigger security child
    type: pipeline
    custom: security-child
```

Định nghĩa child `security-child` sẽ có step chứa `image`/`script` hợp lệ ở chỗ riêng của nó.

## 11. Deployment, review và merge checks trong kiến trúc cha–con

### 11.1. Vì sao deployment phải nằm ở parent?

Bitbucket Cloud quy định **child pipeline không chứa deployment step/stage**, và `type: pipeline` trigger step cũng không có `deployment`. Vì vậy nếu một workflow có:

1. Build sản phẩm.
2. Child A chạy test tích hợp.
3. Child B chạy dependency/license/security scan.
4. Merge policy và release owner phê duyệt.
5. **Deploy staging**.

thì bước deploy phải là **step/stage hợp lệ ở parent**, sau khi các kiểm tra cần thiết đã thành công. Child có thể **sản xuất bằng chứng** (test report, artifact đã scan), nhưng không tự đóng vai deployment environment.

### 11.2. Sơ đồ gate phát hành

```mermaid
flowchart TD
    A["PR + source SHA"] --> B["Build và tests cơ bản"]
    B --> C["Parent gọi children<br/>security + integration"]
    C --> D{"Tất cả kết quả<br/>đạt yêu cầu?"}
    D -- "Không" --> E["Dừng / báo lỗi<br/>không bypass merge checks"]
    D -- "Có" --> F["Code review + merge policy<br/>theo branch"]
    F --> G["Merge được ủy quyền"]
    G --> H["Parent release workflow<br/>artifact đã kiểm chứng"]
    H --> I["Deployment staging<br/>với permissions phù hợp"]
    I --> J["Smoke/health checks<br/>và release record"]
```

**Chú ý:** Một parent pipeline chạy trên PR chưa merge **không tự được quyền deploy**. Sơ đồ phân biệt kiểm tra PR và quy trình release sau merge. Nếu team có pipeline riêng ở `main`, cần đối chiếu SHA và artifact giữa hai luồng.

### 11.3. Merge checks phải gắn revision phù hợp

Khi dùng parent/child trong quy trình code review:

- Reviewer cần biết PR source SHA nào đã được build.
- Một child `Successful` chỉ xác nhận **những step trong child đó** hoàn thành.
- Parent status có thể phản ánh tổng kết theo flow, nhưng không thay thế **required approvals**, unresolved tasks hoặc branch restrictions.
- Nếu PR đã push commit mới, kết quả cũ không đủ làm bằng chứng cho source revision mới.
- Nếu CI dựa vào shared config từ branch live, phiên bản YAML **có thể đổi** ở lần rerun toàn pipeline; cần xác minh cấu hình thực sự dùng.
- Không được cho bot tự sửa YAML upstream để biến test bắt buộc thành `echo "pass"`.

### 11.4. Run trên runner tự quản lý

Child có thể có các step thông thường dùng **self-hosted runner** nếu được hỗ trợ và repo đã cấu hình runner:

```yaml
pipelines:
  custom:
    runner-child:
      - step:
          name: Test on internal sandbox runner
          runs-on:
            - self.hosted
            - linux
          script:
            - echo "Sandbox runner job"
```

Điều kiện: labels, loại runner, quyền mạng và capacity thực phải khớp cấu hình. **Không** đặt `runs-on` ở step `type: pipeline` của parent; runner selection thuộc step được thực thi trong child.

Vì mã chạy trên runner có thể truy cập mạng/filesystem nội bộ, không cấp runner/credentials production cho PR từ fork chưa qua trust controls.

### 11.5. Khi dùng webhook hoặc API để kích hoạt

Webhook `repo:push`, `pullrequest:created` hay `pullrequest:fulfilled` có thể làm hệ thống ngoài yêu cầu pipeline chạy. Nhưng:

- Webhook retry có thể kích hoạt nhiều job nếu receiver không idempotent.
- Một PR merge có thể sinh cả event PR và push branch đích.
- Gọi một pipeline qua REST API **không tự tạo quan hệ parent/child** trừ khi run được cấu hình có step `type: pipeline`.
- Khi release, khóa công việc theo **repository UUID + commit SHA + artifact digest + environment** để tránh phát hành lặp.
- Phân quyền và kết quả merge checks cần xác minh từ hệ thống nguồn, không tin một body webhook không được ký.

## 12. Dynamic Pipelines: khác với share config và child

**Dynamic Pipelines** là một tính năng **Bitbucket Cloud Premium** dùng ứng dụng **Forge** để **biến đổi cấu hình pipeline ở runtime** trước khi build chạy, ví dụ áp dụng chính sách image được phép hoặc chọn runner theo quy tắc workspace.

Khác biệt:

| Cơ chế | Thời điểm tác động | Lý do sử dụng |
| --- | --- | --- |
| YAML anchors | Khi parse cùng một YAML | Giảm lặp trong một file. |
| Shared import/export | Khi resolve YAML definition được import | Tập trung hóa CI configuration trong workspace. |
| Parent/Child | **Trong runtime** khi parent gặp `type: pipeline` step | Tách chạy các mô-đun, quản lý kết quả/biến/artifacts. |
| Dynamic Pipelines | Khi middleware Forge **biến đổi pipeline config** | Ép chính sách/logic điều phối cấp repo hoặc workspace. |

Một workspace có thể triển khai kết hợp các cơ chế khi được hỗ trợ, nhưng phải kiểm thử **cấu hình cuối cùng thực thi**, không chỉ file gốc trong Git.

### 12.1. Rủi ro workspace-wide dynamic pipeline

Theo Atlassian, dynamic pipeline cấp workspace có thể tác động đến **mọi pipeline run trong workspace**. Một bug trong Forge app/logic policy có thể làm hỏng build ở hàng loạt repo.

Quy trình quản trị cần:

1. App do admin có quyền cài đặt và có owner vận hành.
2. Test/canary ở repository sandbox trước khi áp dụng toàn workspace.
3. Có rollback và giám sát lỗi build.
4. Tránh circular dependency khiến CI của app dynamic pipeline tự bị app lỗi chặn.
5. Kiểm tra **View the configuration** trên trang run khi Bitbucket hiển thị cấu hình đã được sinh/biến đổi.

**Không cần Dynamic Pipelines** để làm hai ví dụ import hoặc parent/child trong bài. Chỉ cân nhắc khi muốn logic biến đổi cấu hình tổ chức có kiểm soát.

## 13. Nếu tính năng không khả dụng, thay thế thế nào?

### 13.1. Không có Premium cho shared configs

Có thể:

- Dùng **YAML anchors** trong `bitbucket-pipelines.yml` để tránh lặp step nội bộ.
- Viết shell scripts được review trong từng repo, hoặc phát hành script dưới dạng **package có version**.
- Sử dụng **Docker image nội bộ** đã ký/scan chứa toolchain chuẩn và tham chiếu bằng digest.
- Xây **template generator** do nhóm Platform quản trị, tạo PR cập nhật YAML ở mỗi repo (vẫn phải review).
- Dùng scripts từ mono-repo khi kiến trúc tổ chức cho phép.

Nhược điểm: mất khả năng share YAML definition tập trung tự nhiên; cần quản lý drift/upgrade. **Không giả vờ** YAML anchors chạy xuyên repository vì chúng không làm việc đó.

### 13.2. Child pipelines chưa được bật/hỗ trợ

Có thể:

- Dùng nhiều **step** hoặc **stage** trong một pipeline.
- Dùng **parallel steps** cho những job độc lập nếu hỗ trợ.
- Dùng một script có cấu trúc điều phối nhưng phải giữ log/error handling dễ truy vết.
- Trigger nhiều pipelines qua API hoặc công cụ orchestrator **được phê duyệt**, ghi correlation ID và result nhưng **không tự gọi đó là parent/child native**.
- Với CI lớn, cân nhắc hệ orchestration có khả năng DAG/cross-repo nếu Bitbucket Cloud hiện tại không đáp ứng.

### 13.3. Không có đường truyền artifacts như mong muốn

Thay vì cố truyền path không khớp:

- Kiểm tra cách khai báo artifact theo tên/path chính xác.
- Sử dụng workspace của cùng pipeline khi chỉ là step nội bộ.
- Với artifact lớn/cần sống lâu, publish vào registry/object storage bảo mật, có checksum và TTL.
- Với thông tin nhỏ, truyền **output variable được phép** thay vì đưa secret trong file.
- Không coi việc truyền artifacts giữa các pipeline độc lập qua API là tính năng tự có; cần cơ chế kho lưu/identifiers thích hợp.

## 14. Case study: chuẩn hóa CI cho Checkout và Catalog

### 14.1. Bối cảnh

Nhóm Platform Engineering đang quản lý ba repository cùng workspace `acme-platform`:

```text
ci-standards    # Xuất chuẩn cấu hình, có owner và release tag
checkout-api    # Code dịch vụ thanh toán
catalog-api     # Code dịch vụ danh mục
```

Mục tiêu:

1. Hai service chia sẻ một định nghĩa lint/unit test được kiểm soát phiên bản.
2. Nhóm Checkout còn muốn **tách kiểm tra chất lượng** của chính service thành một child pipeline.
3. Reviewer không được merge PR thiếu bằng chứng CI cần thiết.
4. Không cấp secret production cho repo/runner xử lý mã chưa tin cậy.
5. Khi tiêu chuẩn CI thay đổi, nhóm có thể thử canary và rollback.

### 14.2. Thiết kế chia sẻ ở workspace

Nhóm Platform đặt file `ci-standards/.bitbucket/shared-pipelines.yml`:

```yaml
export: true

definitions:
  pipelines:
    standard-node-checks:
      - step:
          name: Shared lint and unit tests
          image: node:22
          script:
            - npm ci
            - npm run lint
            - npm test
```

Sau khi review và test với những repo tương thích, họ gắn tag **`v1.2.0`** trên commit exporter.

Mỗi repository importer cấu hình `definitions.imports` trỏ đến `ci-standards:v1.2.0:.bitbucket/shared-pipelines.yml` và sử dụng `standard-node-checks@...`. Điều này làm chuẩn CI **có version** mà không copy từng lệnh trong nhiều repository.

### 14.3. Tách một quy trình phụ trong Checkout

Độc lập với shared CI, Checkout có một **custom child** để kiểm tra một artifact ngay trong `checkout-api`:

```yaml
image: alpine:3.20

pipelines:
  custom:
    checkout-parent-demo:
      - step:
          name: Prepare input
          script:
            - echo "checkout-demo" > payload.txt
          artifacts:
            - payload.txt

      - step:
          name: Call checkout child
          type: pipeline
          custom: checkout-child-demo
          artifacts:
            upload:
              - payload.txt
            download:
              - result.txt

      - step:
          name: Verify child result
          script:
            - test -s result.txt
            - grep -q "OK" result.txt

    checkout-child-demo:
      - step:
          name: Validate input
          script:
            - test -s payload.txt
            - echo "OK" > result.txt
          artifacts:
            - result.txt
```

Ví dụ cố tình **tách khỏi shared import** để người học thấy rằng hai tính năng **không cần gọi lẫn nhau**. Đây là CI demo, không phải deployment hoặc security scan thật.

### 14.4. Đối chiếu hai luồng

| Câu hỏi | Shared configuration | Parent/Child |
| --- | --- | --- |
| Định nghĩa nằm ở đâu? | Repo `ci-standards`, tag `v1.2.0` | `checkout-api`, cùng file/root repo của parent |
| Có tạo child run không? | **Không** chỉ vì import YAML | **Có**, khi parent tới step `type: pipeline` |
| Cùng workspace là đủ? | Cùng workspace **và Premium/export** | **Cùng repository**, feature phải được hỗ trợ |
| Giá trị secret nào được dùng? | Theo context **importer**, không lấy secret exporter | Theo repo parent/child, vẫn kiểm soát pass-through |
| Cần review ở đâu? | Exporter và importer | PR sửa parent/child trong cùng repo |
| Version nào cần lưu? | Export tag/commit + importer SHA | Commit parent/child SHA + run IDs |
| Khi lỗi, xem đâu? | Import source/definition và pipeline logs | Parent step và run/logs của child |

### 14.5. Kịch bản sự cố: exporter đổi image

Ngày T1, Checkout chạy CI xanh với shared definition `v1.2.0`, Node `22`. Ngày T2, Platform đổi branch `main` của exporter sang một image khác. Nếu Checkout **import theo tag `v1.2.0`**, CI không tự nhận image mới. Nếu importer dùng `ci-standards:main`, lần chạy/rerun toàn pipeline sau đó có thể tải config mới.

**Hành động đúng:**

1. Kiểm tra importer đang trỏ **branch hay tag**.
2. Xác minh SHA của exporter tương ứng lần build.
3. So image/scripts/services/caches thực tế từ definition đã resolve.
4. Xem error log/step result, không suy rằng code Checkout tự lỗi.
5. Rollback importer về tag cũ nếu thay đổi chuẩn CI gây lỗi.
6. Sửa exporter qua PR và kiểm thử canary trước khi nâng đồng loạt.

### 14.6. Kịch bản sự cố: child báo pass nhưng không có report

Một người sửa `artifacts.download` thành `reports/result.txt` trong khi child chỉ khai báo `result.txt`. Theo tài liệu, artifact không khớp có thể bị **bỏ qua mà không báo lỗi khi chuyển**.

Step parent `test -s reports/result.txt` phải **fail**, giúp tránh báo cáo sai. Nếu không có bước xác minh file, parent có thể thiếu bằng chứng dù child xử lý khác mong đợi. Bài học: **khớp chính xác artifact và kiểm tra bên tiêu thụ**, không suy có file chỉ từ cấu hình khai báo.

## 15. Khắc phục sự cố theo triệu chứng

| Triệu chứng | Nguyên nhân khả dĩ | Hướng kiểm tra |
| --- | --- | --- |
| `import` không được hỗ trợ | Workspace chưa có tính năng Premium/không đúng Cloud | Kiểm tra Plan details, cấu hình root, tài liệu Share Pipelines. |
| Không thấy shared pipeline ở import | Sai import alias, pipeline name hoặc file path | Xem `definitions.imports` và `definitions.pipelines`, exact match. |
| Import khác workspace thất bại | Shared configs chỉ cùng workspace | Đặt exporter và importer trong cùng workspace, hoặc dùng phương án khác. |
| Import từ repo khác không đọc được | Quên `export: true` hoặc sai tag/ref | Kiểm tra root export flag, branch/tag, path và quyền/config. |
| Import cùng repo thất bại | File không có trên branch chạy, tên không kết thúc `pipelines.yml` | Kiểm tra Git tree và path thật. |
| Cấu hình import không đúng version | Dùng branch HEAD thay vì tag cố định | Pin tag, lưu exporter SHA và release notes. |
| Rerun toàn pipeline cho kết quả khác | Import lại config mới từ branch exporter | So thời điểm rerun, exporter ref và logs/config thực. |
| Rerun một step vẫn giữ behavior cũ | Step rerun giữ config của lần đầu | Đây là ngữ nghĩa được Atlassian mô tả; kiểm tra type rerun. |
| Job thiếu script trong exporter | Import chỉ chia sẻ YAML, không checkout source exporter | Đặt script ở importer/package/image có version. |
| Variable của exporter không có | Secrets dùng từ importer, không lấy từ exporter | Khai báo biến được phép ở importer với quyền tối thiểu. |
| Input UI của custom shared config không có hiệu lực | Giới hạn đã biết: default export được dùng | Xem hướng dẫn shared config, thử nghiệm hoặc thay thiết kế. |
| Image/caches không như importer dự tính | Global options/definitions từ exporter có quyền ưu tiên | Xem image/services/caches thực tế của exporter. |
| Child `could not be found` | `custom` của trigger step không khớp tên child | Kiểm tra `pipelines.custom` và phân biệt chữ hoa/thường. |
| `type: pipeline` bị validator từ chối | Tính năng chưa hỗ trợ/step có thuộc tính sai | Kiểm tra điều kiện tính năng và Child pipeline step options. |
| Child không nhận input variable | Quên `input-variables` hoặc value không phải `$NAME` nguyên giá trị | Truyền tường minh, kiểm tra tên và biến đã có. |
| Parent báo unknown/secured variables | Cố chuyển secured hoặc undefined variable | Không pass secret; dùng variables theo context an toàn. |
| Step trigger child không chạy `script` | `script` không được hỗ trợ ở `type: pipeline` | Chuyển script vào step bình thường của child. |
| Child báo “deployment steps not allowed” | Đặt `deployment` trong child | Để deployment trong parent với permissions phù hợp. |
| Child gọi tiếp child thất bại | Giới hạn độ sâu một tầng | Đưa điều phối lên parent, không lồng tiếp. |
| Child success nhưng parent không có report | `artifacts.download` sai tên/path hoặc child chưa xuất file | Kiểm tra artifact matching, `test -s` và logs. |
| Parent/child sử dụng SHA khác dự kiến | Xem nhầm run/trigger hoặc metadata | Kiểm tra cùng repository/commit, run IDs thực. |
| Child fail và parent dừng | Parent chờ và phản ánh trạng thái child | Xem child logs/steps; không bypass bằng `echo "pass"`. |
| Parent bị stop, child cũng stop | Theo cơ chế dừng liên kết | Kiểm tra người dừng, retry policy và impact. |
| Parallel children tranh chấp tài nguyên | Các job chạy đồng thời trên shared runner/service | Giảm mức song song, tách tài nguyên, idempotency. |
| Build xanh nhưng merge vẫn bị chặn | Chưa đạt required approval, merge checks hoặc SHA khác | Kiểm tra PR, branch restrictions và pipeline statuses. |
| Child pipeline cố dùng runner không có | Runner offline/nhãn `runs-on` sai | Xem runner status, labels và quota. |
| Workflow tạo vòng lặp qua webhook | Xử lý trùng push/PR events, không có dedup | Xác minh HMAC, idempotency và release orchestration. |

### 15.1. Quy trình chẩn đoán theo từng lớp

1. **Sản phẩm/gói:** Bitbucket Cloud? Có Premium cho shared import? Parent/Child đã hỗ trợ trên workspace?
2. **Repository/branch:** Đang chạy đúng repo và commit có YAML cần dùng?
3. **Tên và path:** Import alias/file/tag đúng? `custom` child đúng tên exact match?
4. **Quyền:** Exporter/importer cùng workspace, `export: true` khi cần, token/variables có đúng phạm vi?
5. **Cấu hình:** Đã resolve đúng image/services/caches và scripts chưa?
6. **Runtime:** Parent/child có cùng SHA, steps/run IDs thế nào, có run nào stopped/failed không?
7. **Dữ liệu:** Input variables có được chuyển, artifact names/paths có đúng không?
8. **Bảo mật:** Có secret được truyền sai hoặc runner/branch không được tin cậy?
9. **Policy:** Status đã đủ cho merge checks và deployment permissions chưa?
10. **Hậu kiểm:** Ghi root cause, cách sửa, link run, versions và regression test.

### 15.2. Trình tự sửa lỗi an toàn

- Dùng một **repository sandbox** hoặc canary importer.
- Chỉ thay một yếu tố mỗi lần: alias/tag, child name, artifact path hoặc input variable.
- Chạy lại trên commit rõ ràng; phân biệt rerun whole pipeline và rerun một step.
- Đối chiếu logs/metadata của exporter và importer hoặc parent/child.
- Không xóa history/run records, không share credentials trong ticket.
- Chỉ merge thay đổi đã review và test; cập nhật runbook cho các repo liên quan.

## 16. Bài thực hành: xây dựng shared config và một child pipeline

**Bối cảnh học tập:** Workspace Bitbucket Cloud sandbox `devops-lab` với repo `service-demo` và, nếu có Premium, repo `ci-standards-demo`. Có quyền phù hợp để tạo branch/PR và chạy Pipelines. Không dùng secrets production, deployment hay runner nội bộ nhạy cảm. **Nếu không có Premium hoặc child pipelines không khả dụng, dùng chế độ mô phỏng và phương án thay thế; không vượt giới hạn gói.**

### Phần A — YAML anchors (không phụ thuộc shared import)

1. Tạo một branch lab từ `main` theo chính sách nhóm.
2. Viết `bitbucket-pipelines.yml` với anchor `&base-check` chứa lệnh `echo` và `test` vô hại.
3. Sử dụng alias `*base-check` trong hai pipeline start conditions hoặc custom definitions theo schema.
4. Kiểm tra indentation/YAML, tạo PR cho reviewer, ghi thay đổi sẽ tác động nơi nào.
5. Sau khi được cấp quyền, chạy pipeline và ghi **commit SHA + run ID + log**.
6. Giải thích vì sao đây **không phải child pipeline**.

### Phần B — Shared configuration nội bộ repo (nếu Premium)

1. Trong `service-demo`, chuẩn bị file `.bitbucket/shared-pipelines.yml` có `definitions.pipelines.demo-check`.
2. File root khai báo `definitions.imports.local-shared` trỏ tới file.
3. Trong `pipelines.custom` thêm pipeline import `demo-check@local-shared`.
4. Ghi rõ vì sao **không cần `export: true`** nếu không chia sẻ ra repository khác.
5. Chạy custom pipeline trong sandbox nếu được phép; kiểm tra logs có thực thi step đã import.
6. Thay một dòng `echo` trong file chia sẻ qua PR, chạy lại để thấy thay đổi đúng commit/config.

### Phần C — Shared config giữa các repo (nếu Premium)

1. Ở `ci-standards-demo`, chuẩn bị file export YAML với `export: true` và `definitions.pipelines.standard-demo`.
2. Tạo một Git tag demo có kiểm soát, ví dụ `v0.1.0`.
3. Ở `service-demo`, thêm `definitions.imports` trỏ `ci-standards-demo:v0.1.0:.bitbucket/shared-pipelines.yml`.
4. Dùng `import: standard-demo@...` trong custom pipeline và mở PR cho reviewer.
5. Khi được phép, chạy và xác minh script chạy **ở repo service-demo**, không phải clone source từ ci-standards.
6. Ghi exporter ref, SHA/tag, importer SHA và run.
7. Thảo luận vì sao **branch HEAD** có thể gây thay đổi bất ngờ khi rerun toàn pipeline.

### Phần D — Parent/Child trong cùng repository (khi được hỗ trợ)

1. Thêm `parent-demo` và `child-demo` trong `pipelines.custom` của `service-demo`.
2. Parent tạo `input.txt` và công bố làm artifact.
3. Thêm step `type: pipeline`, `custom: child-demo`, truyền `input-variables.TEST_LEVEL`.
4. Khai báo `artifacts.upload: input.txt` và `artifacts.download: report.txt`.
5. Child kiểm tra input, tạo report và khai báo `artifacts: - report.txt`.
6. Parent kiểm tra `test -s report.txt`.
7. Chạy **parent** từ Pipelines; mở cả parent run và child run, ghi SHA và status.
8. Thử tình huống giả định sai path artifact và giải thích tại sao parent cần validation.
9. Không thêm `deployment` vào child; nếu cần deployment giả định, đặt ở bước parent sau các gate.

### Phần E — Bài toán kết hợp và bảo mật

Trả lời:

1. Repo xuất có thể chứa script `scan.sh` và mong nó tự xuất hiện ở importer không?
2. Importer có dùng được secret của exporter không? Vì sao?
3. Nếu tag `v0.1.0` được thay bằng `main`, hành vi phiên bản thay đổi thế nào?
4. `type: pipeline` có thể gọi một child ở repo khác không?
5. Có thể truyền secured variable của parent qua `input-variables` không?
6. Artifacts có chắc được chuyển nếu tên/path không khớp không?
7. Vì sao cần reviewer và merge checks cho YAML shared và parent/child?
8. Nếu CI xanh ở commit A nhưng PR đã thêm commit B, có thể merge dựa vào A không?
9. Nếu workspace chưa có tính năng này, giải pháp được phép nào phù hợp?

### Tiêu chí nghiệm thu

| Tiêu chí | Bằng chứng đạt |
| --- | --- |
| **Phân biệt cơ chế** | Giải thích đúng anchors, imports, parent/child và Dynamic Pipelines. |
| **Kiểm tra điều kiện** | Biết Premium cho sharing, kiểm tra child support và quyền repo. |
| **Shared same-repo** | File chia sẻ, `definitions.imports` và `pipeline@source` đúng. |
| **Cross-repo sharing** | `export: true`, cùng workspace và ref/tag đúng khi tính năng cho phép. |
| **Version control** | Biết branch HEAD khác tag và rerun whole khác rerun step. |
| **Child pipeline** | `type: pipeline` và `custom` đúng, cùng repo/SHA, không deploy trong child. |
| **Input/artifacts** | Chuyển biến tường minh, đúng đường dẫn file, không truyền secured secret. |
| **Quan sát** | Ghi run ID, source SHA, config ref, status và report thực. |
| **Bảo mật** | Không hardcode token hoặc vượt quyền reviewer/runner/deployment. |
| **Trung thực kết quả** | Mọi ví dụ chưa chạy ghi mô phỏng, không tự tuyên bố PASS. |

## 17. Checklist trước khi áp dụng ở repository thật

### 17.1. Với shared configurations

- [ ] Workspace có **Bitbucket Cloud Premium** và feature đã được bật?
- [ ] Exporter và importer nằm trong **cùng workspace**?
- [ ] Repo xuất có owner, reviewer và branch/tag protections phù hợp?
- [ ] File được import có đúng path, hậu tố và `definitions.pipelines`?
- [ ] Nếu cross-repo/cross-ref, đã đặt `export: true` ở root?
- [ ] Không đưa bí mật vào file có `export: true`?
- [ ] Tên pipeline và import alias khớp **chính xác**?
- [ ] Đã quyết định dùng **tag đã kiểm soát** hay branch HEAD và hiểu ảnh hưởng?
- [ ] Biết cách rollback config bằng tag cũ?
- [ ] Đã kiểm tra image, caches, services và script thực tế từ exporter?
- [ ] Đã xác minh importer có scripts/dependencies cần thiết; không mặc định source exporter được clone?
- [ ] Secrets trong importer được phân quyền tối thiểu và không bị biến thường thay thế?
- [ ] Nếu dùng custom runtime input, đã kiểm chứng giới hạn truyền variable?
- [ ] Có danh sách consumers và chiến lược canary trước thay đổi chuẩn CI?

### 17.2. Với parent/child

- [ ] Tính năng được hỗ trợ trên workspace/runtime hiện tại?
- [ ] Parent và child nằm trong **cùng repository** và cùng revision?
- [ ] Child có định nghĩa trong `pipelines.custom` với tên đúng?
- [ ] Step trigger khai báo `type: pipeline` và `custom`, **không đặt `script` hoặc `image` ở trigger**?
- [ ] Không có child gọi child khác (giới hạn 1 tầng)?
- [ ] Không có deployment step/stage trong child?
- [ ] `input-variables` đúng tên và số lượng, không chứa secured variable?
- [ ] Artifacts upload/download khớp tên/path với artifacts đã khai báo?
- [ ] Step tiêu thụ có `test -f`/`test -s` để phát hiện file thiếu?
- [ ] Parallel children không tranh chấp tài nguyên hoặc tạo side effect lặp?
- [ ] Đã đo build minutes, runner labels, concurrency và timeout?
- [ ] Parent/child logs và run IDs được lưu cho audit?
- [ ] CI gates, PR approvals và deployment permissions vẫn được cưỡng chế?
- [ ] Nếu child fail/stopped, parent có xử lý kết quả đúng thay vì bỏ qua?

### 17.3. Sau khi chạy

- [ ] Ghi **source commit SHA** và thông tin importer/exporter version phù hợp?
- [ ] Xác nhận pipeline run status là kết quả thật, không chỉ file YAML parse thành công?
- [ ] Các test/scan thực sự chạy và có báo cáo?
- [ ] Kiểm tra có phải **whole rerun** hay **single-step rerun** trước khi so config?
- [ ] Không có log hoặc artifacts chứa token/PII?
- [ ] Với release, artifact đã kiểm chứng được dùng cho deployment parent đúng môi trường?
- [ ] Có người chịu trách nhiệm sửa lỗi và rollback khi shared config gây sự cố nhiều repo?

## 18. Câu hỏi tự kiểm tra

**1. Chia sẻ cấu hình pipeline khác child pipeline ở đâu?**  
Shared configuration **tái sử dụng YAML definition**. Child pipeline là **run con được parent gọi trong lúc thực thi**, có trạng thái, dữ liệu vào/ra và giới hạn riêng.

**2. Tính năng chia sẻ config giữa các repository yêu cầu gói nào?**  
Theo Atlassian Bitbucket Cloud, **Premium** và các repository phải ở **cùng workspace**.

**3. Không có Premium, làm sao giảm lặp hai step trong một file?**  
Dùng YAML **anchors (`&name`)**, **aliases (`*name`)** và override `<<:` khi thích hợp.

**4. File YAML export cho repository khác cần khóa gì ở root?**  
`export: true`, còn các pipeline dùng chung được khai báo dưới `definitions.pipelines`.

**5. Khi import file chia sẻ trong cùng repo cùng ref, có bắt buộc `export: true` không?**  
Không; tài liệu yêu cầu cờ export cho việc chia sẻ ngoài repo hoặc tham chiếu qua repo/ref theo cú pháp cross-ref.

**6. Cú pháp dùng một shared pipeline đã khai báo alias là gì?**  
`import: <pipeline-name>@<import-source-name>`.

**7. Khi import file `bitbucket-pipelines.yml` của repo khác, import source có thể khai báo thế nào?**  
`repo-slug:branch-or-tag`; nếu file khác thì thêm `:file-path`.

**8. Import ref branch `main` khác tag `v1.2.0` thế nào?**  
Branch lấy **HEAD hiện tại** của exporter khi resolve; tag trỏ tới commit cụ thể và ổn định nếu tag được bảo vệ không di chuyển.

**9. Rerun toàn pipeline và rerun một step nhập config có giống nhau?**  
Không. Whole rerun **import lại** config theo ref; single-step rerun **giữ config của step ban đầu**.

**10. Secret của repository xuất có tự chuyển tới importer không?**  
Không. Pipeline được import dùng variables/secrets của **repository nhập** theo context được phép, không mượn secret của repo xuất.

**11. Nếu exported YAML gọi `./scripts/scan.sh`, Bitbucket có tự mang script từ exporter sang importer?**  
Không. Share configs chia sẻ **YAML**, không tự clone nội dung repository xuất.

**12. Một file YAML có thể khai báo bao nhiêu import sources theo tài liệu?**  
Tối đa **50**.

**13. Step nào trong parent kích hoạt một child?**  
`- step:` chứa `type: pipeline` và `custom: <child-name>`.

**14. Định nghĩa child phải nằm ở đâu?**  
Dưới `pipelines.custom` trong **cùng repository** với parent.

**15. Child chạy revision nào?**  
**Cùng commit với parent**. Đây không phải cú pháp để chạy nhánh tùy ý ở repo khác.

**16. Parent có chạy tiếp trước khi child kết thúc không?**  
Không theo cơ chế mặc định: parent **chờ** và step cha phản ánh trạng thái child.

**17. Child có thể gọi tiếp grandchild không?**  
Không. Tài liệu giới hạn **một tầng parent → child**.

**18. Child pipeline có thể chứa `deployment: production` không?**  
Không. Deployment step/stage thuộc **parent** với quyền và chính sách môi trường phù hợp.

**19. Truyền tham số từ parent vào child bằng gì?**  
Bằng mapping `input-variables` tại step `type: pipeline`, tối đa **20** entry, với tên biến hợp lệ.

**20. Vì sao không chuyển `$PRODUCTION_TOKEN` qua `input-variables`?**  
Vì **secured variables không được phép truyền** bằng cơ chế đó; phải quản lý secret theo context và quyền riêng, không cố né giới hạn.

**21. `artifacts.upload` trên trigger step nghĩa là gì?**  
Chọn artifact từ **parent để gửi vào child**, không phải tạo tệp mới.

**22. `artifacts.download` trên trigger step nghĩa là gì?**  
Chọn artifact do **child tạo** để gửi trở về parent khi child thành công.

**23. Vì sao cần kiểm tra file tồn tại sau child, dù đã khai báo `download`?**  
Vì khi artifact không khớp tên/path, việc chuyển có thể bị bỏ qua **không gây lỗi trực tiếp**; parent phải kiểm tra nội dung thực.

**24. Có thể gọi hai child song song không?**  
Có thể dùng `parallel` để các child-trigger steps chạy đồng thời khi được hỗ trợ; parent chờ kết quả các nhánh.

**25. Số `type: pipeline` steps tối đa trong một pipeline là bao nhiêu?**  
Theo tài liệu Parent/Child Pipelines, **20**.

**26. `image` và `runs-on` nên đặt ở đâu khi dùng child?**  
Trong **step thực thi của child**, không ở parent trigger step `type: pipeline`.

**27. Nếu child fail nhưng pipeline cha vẫn được báo “passed” theo một cách ngoài mong đợi, nên làm gì?**  
Kiểm tra step thực có khai báo `type: pipeline`, parent chờ child và trạng thái thật; không xem một log “OK” giả là bằng chứng.

**28. Dynamic Pipelines có đồng nghĩa shared pipeline không?**  
Không. Dynamic Pipelines dùng **Forge** để biến đổi cấu hình runtime, là một tính năng Premium khác.

**29. Một PR merge có chứng minh workflow shared/parent-child đã kiểm thử production chưa?**  
Không. Cần gắn CI run với SHA/steps, kiểm tra policy, artifact và deployment environment độc lập.

**30. Khi gặp lỗi import hoặc child không chạy, hành động đầu tiên là gì?**  
Kiểm tra **gói/tính năng**, repo/branch/SHA, đường dẫn/alias/tên child và logs. Không tự mở quyền rộng hoặc bỏ qua merge checks để “chạy cho xong”.

## Tài liệu tham khảo

1. [Share Pipelines Configurations — Atlassian Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/share-pipelines-configurations/) — **Premium**; `definitions.imports`, `export: true`, cùng repo/workspace, import ref/tag, quyền và quy tắc rerun.
2. [Parent/Child pipelines — Atlassian Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/parent-child-pipelines/) — Cơ chế parent/child, `type: pipeline`, cùng commit, truyền biến/artifacts, parallel, giới hạn và xử lý lỗi.
3. [Child pipeline step options — Atlassian Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/child-pipeline-step-options/) — Thuộc tính `custom`, `input-variables`, `artifacts.upload/download` và những thuộc tính không được dùng tại trigger step.
4. [YAML anchors — Atlassian Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/yaml-anchors/) — `&anchor`, `*alias`, `<<:` để tránh lặp trong cùng YAML.
5. [Dynamic pipelines — Atlassian Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/dynamic-pipelines/) — Forge, biến đổi pipeline config ở runtime và phạm vi workspace.
6. [Bitbucket Pipelines configuration reference — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/bitbucket-pipelines-configuration-reference/) — Tổng hợp options cho pipeline, definitions, step, parallel, artifact và stage.
7. [How to share a script across multiple repositories — Atlassian KB](https://support.atlassian.com/bitbucket-cloud/kb/how-to-share-a-script-across-multiple-repositories-using-the-shared-pipelines-feature-in-bitbucket-pipelines/) — Giới hạn **chỉ share YAML**, không chia sẻ source script ở repository xuất.
8. [Variables and secrets — Atlassian Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/) — Repository/workspace/deployment variables và kiểm soát secrets.
9. [Suggest or require checks before a merge — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/) — Cơ chế merge checks cho pull request.
10. [Bitbucket Cloud Runners — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/runners/) — Chạy steps trên runner do đội quản lý, labels và phạm vi quyền.

## Tóm tắt

Để tránh lặp YAML trên Bitbucket Cloud, hãy chọn **YAML anchors** khi tái sử dụng các step trong cùng file; dùng **shared pipeline configurations** với `definitions.pipelines`, `definitions.imports` và khi cần `export: true` để chia sẻ definition trong **cùng workspace**, với điều kiện **Premium**. Khi import từ repo khác, nên **pin bằng tag** cho release quan trọng, hiểu rằng chỉ **YAML** được chia sẻ, còn secrets được lấy từ **repository nhập**. Để chia một workflow thành các đơn vị thực thi riêng, dùng **parent/child** khi workspace hỗ trợ: parent khai báo step `type: pipeline` gọi một child dưới `pipelines.custom` **trong cùng repo và cùng commit**. Input được truyền tường minh bằng `input-variables`, artifact qua `artifacts.upload/download`, **không chuyển secured variables**, **không lồng child nhiều tầng** và **không deploy trong child**. Mọi cấu hình nâng cao phải đi kèm code review, merge checks, kiểm soát runner/secrets, version pinning và đối chiếu **run IDs, commit SHA, artifact, logs**. Những nguyên tắc này giúp đội ngũ **tái sử dụng cấu hình, điều phối kiểm tra và quản lý phát hành DevOps an toàn, dễ truy vết**.





