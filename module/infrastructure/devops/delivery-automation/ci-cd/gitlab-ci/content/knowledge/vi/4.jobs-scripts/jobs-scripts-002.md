# Thư mục làm việc và các tệp được checkout từ repository

Bài học này thuộc module `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI`. Module hướng dẫn thực hành thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Người học cũng thực hành quản lý artifact, cache, secrets, merge request và môi trường phát hành để tự động hóa quy trình giao phần mềm an toàn.

Khi GitLab Runner thực thi một job, nó chuẩn bị một thư mục làm việc, đưa mã nguồn của phiên bản cần chạy vào đó và thực hiện các lệnh của job trong môi trường do executor cung cấp. Việc hiểu thư mục hiện tại và nội dung được checkout giúp script tìm đúng tệp, gọi đúng công cụ, tạo đầu ra đúng vị trí và tránh phụ thuộc vào dữ liệu còn sót lại từ lần chạy trước.

Sau bài học, người học có thể xác định thư mục làm việc bằng các biến CI/CD, mô tả cách Runner lấy mã nguồn từ repository, chọn chiến lược checkout phù hợp, xử lý submodule và đường dẫn tệp, đồng thời giải thích vì sao dữ liệu tạo ra trong một job cần được chuyển tiếp bằng artifact hoặc cache.

## 1. Thư mục làm việc của job là gì?

Mỗi job được Runner chuẩn bị một thư mục làm việc để thao tác với mã nguồn và các tệp liên quan. Trong trường hợp thông thường, Runner checkout repository vào thư mục này và chạy `before_script` cùng `script` từ thư mục gốc của project. Đường dẫn đầy đủ được cung cấp qua biến predefined `CI_PROJECT_DIR`.

Ví dụ, repository có cấu trúc:

```text
web-app/
├── .gitlab-ci.yml
├── package.json
├── package-lock.json
├── src/
│   └── index.js
├── tests/
│   └── index.test.js
└── scripts/
    └── build.sh
```

Khi job bắt đầu ở thư mục gốc của project, lệnh `npm ci` có thể đọc `package-lock.json`, còn `./scripts/build.sh` có thể được gọi bằng đường dẫn tương đối. Nếu cần tham chiếu một tệp từ bất kỳ thư mục hiện tại nào, có thể dùng đường dẫn tuyệt đối dựa trên `CI_PROJECT_DIR`.

```yaml
inspect-workspace:
  script:
    - echo "Project directory: $CI_PROJECT_DIR"
    - pwd
    - ls -la
    - test -f "$CI_PROJECT_DIR/package.json"
```

`pwd` hiển thị thư mục hiện tại của shell. `ls -la` liệt kê cả tệp ẩn, trong đó có thể có `.git`. `test -f` kiểm tra một tệp có tồn tại và là tệp thường hay không. Đây là những lệnh đơn giản nhưng hữu ích khi job không tìm thấy cấu hình hoặc script.

## 2. Phân biệt `CI_BUILDS_DIR` và `CI_PROJECT_DIR`

GitLab Runner cung cấp hai biến quan trọng để xác định vị trí làm việc:

| Biến | Ý nghĩa | Cách sử dụng |
| --- | --- | --- |
| `CI_BUILDS_DIR` | Thư mục gốc mà Runner sử dụng để lưu các bản build/workspace | Hiểu vị trí tổng thể của các workspace trên runner hoặc cấu hình đường dẫn clone tùy chỉnh |
| `CI_PROJECT_DIR` | Đường dẫn đầy đủ đến thư mục project mà job đang làm việc | Đọc tệp nguồn, gọi script, tạo đầu ra và tham chiếu đường dẫn trong job |

Đường dẫn thực tế phụ thuộc executor, cấu hình Runner và cách project được bố trí trên máy. Không nên viết cứng một đường dẫn như `C:\builds\project` hoặc `/home/runner/builds/project` vào script vì job có thể chạy trên runner khác, executor khác hoặc hệ điều hành khác.

Hãy sử dụng biến do GitLab cung cấp:

```yaml
show-paths:
  script:
    - echo "Build root: $CI_BUILDS_DIR"
    - echo "Project root: $CI_PROJECT_DIR"
    - cd "$CI_PROJECT_DIR"
    - pwd
```

Trong ví dụ, `cd` đưa shell về thư mục project. Khi script cần dùng một tệp ở thư mục con, có thể ghép đường dẫn từ `CI_PROJECT_DIR`, chẳng hạn `"$CI_PROJECT_DIR/src/index.js"`. Việc đặt biến trong dấu nháy giúp đường dẫn có khoảng trắng không bị shell tách thành nhiều tham số.

### Chọn thư mục clone tùy chỉnh

Thông thường Runner tự xác định thư mục clone. Nếu có lý do rõ ràng để thay đổi vị trí, có thể dùng biến `GIT_CLONE_PATH`:

```yaml
variables:
  GIT_CLONE_PATH: "$CI_BUILDS_DIR/custom/web-app"

build-app:
  script:
    - echo "Source is checked out under $CI_PROJECT_DIR"
    - npm ci
    - npm run build
```

`GIT_CLONE_PATH` phải nằm bên trong `CI_BUILDS_DIR`. Khả năng dùng đường dẫn clone tùy chỉnh còn phụ thuộc tùy chọn `custom_build_dir` của Runner; nếu tính năng này không được bật, cấu hình có thể không hoạt động như mong muốn. Tránh đặt nhiều job đồng thời vào cùng một thư mục clone vì chúng có thể ghi đè hoặc xóa dữ liệu của nhau. Chỉ tùy chỉnh đường dẫn khi quản trị viên Runner đã thiết kế rõ cách cô lập workspace.

## 3. Runner checkout repository như thế nào?

Sau khi GitLab giao job, Runner chuẩn bị môi trường thực thi và lấy mã nguồn theo chiến lược Git được cấu hình. Mã nguồn được lấy từ repository của project tại ref/commit tương ứng với pipeline. Với pipeline của một commit cụ thể, checkout giúp job làm việc trên phiên bản mã nguồn mà pipeline đại diện.

Luồng tổng quát có thể biểu diễn như sau:

```mermaid
flowchart TD
    A[GitLab giao job cho Runner] --> B[Executor chuẩn bị môi trường]
    B --> C[Runner chuẩn bị thư mục làm việc]
    C --> D{GIT_STRATEGY}
    D -->|clone| E[Clone repository mới]
    D -->|fetch| F[Tái sử dụng workspace nếu có và fetch cập nhật]
    D -->|none| G[Bỏ qua thao tác Git]
    D -->|empty| H[Tạo thư mục làm việc trống]
    E --> I[Chuẩn bị submodule nếu được yêu cầu]
    F --> I
    G --> J[Khôi phục cache và tải artifact theo cấu hình]
    H --> J
    I --> J
    J --> K[Chạy before_script và script]
    K --> L[Thu thập artifact/cache và kết thúc job]
```

Các thao tác cụ thể có thể khác theo executor và cấu hình. Điểm quan trọng là mã nguồn checkout, cache và artifact là các nguồn tệp khác nhau; một tệp có trong workspace của job này không mặc nhiên có trong workspace của job tiếp theo.

### Các giá trị của `GIT_STRATEGY`

Biến `GIT_STRATEGY` quyết định cách Runner chuẩn bị repository:

| Giá trị | Hành vi | Khi nào cân nhắc |
| --- | --- | --- |
| `clone` | Tạo workspace mới và clone repository từ đầu | Khi cần workspace sạch, không muốn tái sử dụng bản checkout cũ |
| `fetch` | Tái sử dụng bản làm việc hiện có nếu có thể, fetch cập nhật và checkout phiên bản cần chạy | Khi muốn giảm thời gian clone trên runner có workspace được tái sử dụng |
| `none` | Bỏ qua các thao tác Git của Runner | Chỉ khi job chủ động cung cấp mã nguồn hoặc không cần repository; phải hiểu rõ dữ liệu nào có thể còn trong workspace |
| `empty` | Chuẩn bị thư mục làm việc trống cho job | Khi job cần chạy mà không checkout repository; Runner vẫn có thể xử lý cache và artifact theo cấu hình |

Ví dụ cấu hình ở cấp job:

```yaml
inspect-release:
  variables:
    GIT_STRATEGY: clone
  script:
    - git rev-parse HEAD
    - git status --short
```

`clone` tạo một bản checkout mới để job bắt đầu từ workspace sạch. Đổi lại, thao tác này có thể tốn thời gian và băng thông hơn so với `fetch`, đặc biệt với repository lớn.

`fetch` thường là lựa chọn mặc định phù hợp khi Runner có thể tái sử dụng workspace. Runner cập nhật repository rồi đưa working tree về commit cần chạy. Nếu chưa có bản làm việc có thể tái sử dụng, Runner phải tạo bản clone để có workspace hợp lệ.

`none` không có nghĩa Runner tự tải một bản mã nguồn khác. Vì thao tác Git bị bỏ qua, các tệp còn lại từ workspace trước có thể xuất hiện nếu môi trường được tái sử dụng. Không dùng chiến lược này cho job cần bảo đảm mã nguồn đúng commit nếu chưa có bước tự chuẩn bị và xác minh nguồn mã.

`empty` tạo workspace rỗng. Job vẫn có thể nhận cache hoặc artifact theo cấu hình, nhưng không có repository được checkout tự động. Chiến lược này hữu ích cho một số job điều phối hoặc xử lý đầu vào được cung cấp từ nguồn khác.

### Điều khiển checkout và dọn dẹp

Một số biến bổ sung cho phép điều khiển chi tiết quá trình lấy mã nguồn:

- `GIT_CHECKOUT`: khi bật, Runner checkout commit/ref cần thiết sau bước lấy dữ liệu Git. Khi tắt, Runner không thực hiện checkout phiên bản đó; working tree có thể không ở commit mà người viết pipeline kỳ vọng. Chỉ tắt khi job có chủ đích tự quản lý trạng thái Git.
- `GIT_CLEAN_FLAGS`: truyền cờ cho lệnh `git clean` dùng để dọn tệp không được Git theo dõi. Giá trị mặc định thường là `-ffdx`, gồm cả việc xóa tệp bị ignore. Đặt `GIT_CLEAN_FLAGS: none` để bỏ bước clean khi thực sự cần giữ tệp cục bộ, nhưng điều này làm tăng nguy cơ dữ liệu cũ ảnh hưởng kết quả.
- `GIT_DEPTH`: giới hạn độ sâu lịch sử khi clone/fetch nông. Giá trị nhỏ có thể tăng tốc tải mã nguồn, nhưng những lệnh cần lịch sử dài, merge base hoặc tag cũ có thể không hoạt động như mong đợi.

Ví dụ:

```yaml
variables:
  GIT_DEPTH: "20"

unit-test:
  variables:
    GIT_STRATEGY: fetch
    GIT_CLEAN_FLAGS: "-ffdx"
  script:
    - git rev-parse --short HEAD
    - npm ci
    - npm test
```

Ở đây Runner lấy lịch sử nông với độ sâu 20 và sử dụng `fetch`. `GIT_CLEAN_FLAGS` yêu cầu dọn các tệp không được theo dõi và tệp bị ignore theo cờ Git đã nêu. Nếu test cần chạy `git describe` dựa trên tag cũ hoặc so sánh với commit xa, cần đánh giá lại `GIT_DEPTH`.

## 4. Những tệp nào có trong workspace?

Sau checkout thành công, workspace thường có:

- Các tệp được Git theo dõi tại commit/ref của pipeline, gồm mã nguồn, cấu hình, script và các thư mục dự án.
- Thư mục metadata Git như `.git` nếu chiến lược checkout tạo working copy Git thông thường.
- Nội dung submodule nếu chiến lược submodule cho phép khởi tạo và cập nhật chúng.
- Cache được khôi phục và artifact được tải về theo cấu hình của job.
- Các tệp được chính job tạo ra trong quá trình chạy.

Không nên giả định mọi tệp xuất hiện trên máy phát triển đều có mặt trong CI. Ví dụ, một tệp chưa được commit và không được đưa vào artifact sẽ không tự xuất hiện trong bản checkout sạch. Tương tự, tệp bị ignore thường không thuộc repository; nếu job cần nó, hãy tạo trong job, cung cấp qua biến hoặc lấy từ một nguồn lưu trữ được quản lý.

### Tệp bị ignore và tệp không được theo dõi

`.gitignore` hướng dẫn Git bỏ qua những đường dẫn chưa được theo dõi phù hợp với mẫu. Nó không loại bỏ một tệp đã được commit khỏi checkout. Do đó:

- `src/config.example.yml` đã commit vẫn được checkout dù có quy tắc ignore tương tự.
- `local.env` chưa được commit và bị ignore sẽ không được clone từ repository.
- Tệp được tạo trong job nhưng chưa được theo dõi có thể bị xóa ở bước clean của lần chạy tiếp theo.

Không đưa secrets hoặc cấu hình riêng của máy phát triển vào repository chỉ để CI tìm thấy. Hãy dùng CI/CD variables, secrets hoặc artifact được kiểm soát phù hợp với mục đích.

### Submodule

Nếu repository chứa Git submodule, thư mục submodule không nhất thiết được điền nội dung chỉ bằng thao tác checkout repository chính. Biến `GIT_SUBMODULE_STRATEGY` điều khiển cách Runner khởi tạo submodule:

| Giá trị | Hành vi |
| --- | --- |
| `none` | Không tự khởi tạo/cập nhật submodule |
| `normal` | Khởi tạo và cập nhật các submodule trực tiếp |
| `recursive` | Khởi tạo và cập nhật cả các submodule lồng nhau |

Ví dụ:

```yaml
build-with-submodules:
  variables:
    GIT_SUBMODULE_STRATEGY: recursive
  script:
    - git submodule status
    - ./scripts/build.sh
```

Job này yêu cầu Runner chuẩn bị cả các submodule lồng nhau. Runner cần có quyền truy cập repository submodule; nếu submodule là private, thông tin xác thực phải được cấu hình an toàn. Khi job báo thiếu thư mục hoặc thiếu mã nguồn từ submodule, hãy kiểm tra `.gitmodules`, URL, quyền truy cập và `GIT_SUBMODULE_STRATEGY`.

## 5. Đường dẫn tương đối và cách gọi tệp trong script

Đường dẫn tương đối được tính từ thư mục hiện tại của shell. Nếu job bắt đầu ở `CI_PROJECT_DIR`, `src/index.js` trỏ đến tệp `src/index.js` bên trong repository. Sau lệnh `cd`, cùng một đường dẫn tương đối có thể trỏ đến vị trí khác.

Ví dụ:

```yaml
build-web:
  script:
    - echo "Start at $PWD"
    - test -f "src/index.js"
    - cd scripts
    - test -f "build.sh"
    - ./build.sh
    - cd "$CI_PROJECT_DIR"
    - mkdir -p dist
    - cp src/index.js dist/index.js
```

Sau `cd scripts`, shell đang ở thư mục `scripts`, nên `build.sh` được tham chiếu trực tiếp. Trước khi thao tác với `src`, script quay lại `CI_PROJECT_DIR`. Có thể dùng đường dẫn tuyệt đối dựa trên `CI_PROJECT_DIR` để giảm phụ thuộc vào vị trí hiện tại.

Với script nhiều dòng, dùng block scalar của YAML để dễ đọc:

```yaml
run-checks:
  script:
    - |
      echo "Project: $CI_PROJECT_DIR"
      cd "$CI_PROJECT_DIR"
      find src -type f -name '*.js'
      npm test
```

Shell và hệ điều hành của executor ảnh hưởng cú pháp lệnh, dấu phân cách đường dẫn và công cụ có sẵn. Ví dụ `find`, `ls` và `pwd` thường có trên môi trường Linux; job chạy bằng PowerShell hoặc Windows shell cần dùng lệnh tương ứng. Tránh trộn cú pháp đường dẫn Windows và Unix trong cùng một script nếu pipeline chạy trên nhiều hệ điều hành.

## 6. Workspace giữa các job: checkout, artifact và cache

Mỗi job có vòng đời thực thi và workspace riêng theo cấu hình Runner/executor. Hai job có thể chạy trên hai runner khác nhau hoặc hai môi trường hoàn toàn tách biệt. Ngay cả khi chúng tình cờ chạy trên cùng máy, không nên dựa vào việc một thư mục làm việc cục bộ còn nguyên cho job tiếp theo.

Nếu job build tạo `dist/` và job deploy cần thư mục đó, hãy truyền nó qua artifact:

```yaml
stages:
  - build
  - deploy

build-app:
  stage: build
  script:
    - npm ci
    - npm run build
  artifacts:
    paths:
      - dist/
    expire_in: 1 day

deploy-app:
  stage: deploy
  needs:
    - job: build-app
      artifacts: true
  script:
    - test -d dist
    - ./scripts/deploy.sh dist/
```

GitLab lưu `dist/` dưới dạng artifact của job build. Job deploy khai báo phụ thuộc và tải artifact đó vào workspace của chính nó. Đường dẫn artifact được tính tương đối từ thư mục project; hãy bảo đảm đường dẫn khai báo tồn tại khi job kết thúc.

Cache có mục tiêu khác: tái sử dụng dữ liệu để tăng tốc, ví dụ thư viện đã tải. Cache không nên là kênh duy nhất để chuyển đầu ra bắt buộc giữa các job, vì việc khôi phục cache phụ thuộc key, policy, runner và backend cache. Dùng artifact cho đầu ra cần chuyển giao có chủ đích; dùng cache cho dữ liệu có thể tái tạo và có lợi khi tái sử dụng.

| Nhu cầu | Cơ chế phù hợp | Ví dụ |
| --- | --- | --- |
| Cần chuyển file build từ job build sang job deploy | Artifact | `dist/`, gói cài đặt, báo cáo kiểm thử |
| Muốn giảm thời gian tải dependency giữa các lần chạy | Cache | thư mục package cache hoặc dependency đã tải |
| Cần cấu hình riêng theo môi trường hoặc thông tin xác thực | CI/CD variables hoặc secrets | endpoint, token triển khai |
| Cần lưu trạng thái lâu dài dùng ngoài vòng đời pipeline | Hệ thống lưu trữ hoặc dịch vụ bên ngoài | object storage, registry, database |

## 7. Kiểm tra và chẩn đoán workspace

Khi job báo không tìm thấy file hoặc sử dụng nhầm phiên bản mã nguồn, hãy thu thập thông tin ngay đầu job:

```yaml
debug-workspace:
  script:
    - echo "CI_PROJECT_DIR=$CI_PROJECT_DIR"
    - echo "CI_BUILDS_DIR=$CI_BUILDS_DIR"
    - echo "CI_COMMIT_SHA=$CI_COMMIT_SHA"
    - pwd
    - ls -la
    - git rev-parse HEAD
    - git status --short
    - find . -maxdepth 2 -type f
```

Các lệnh trên cho biết thư mục hiện tại, vị trí project, commit Git đang checkout, trạng thái working tree và một phần danh sách tệp. `find` là lệnh thường có trên Linux; thay bằng lệnh phù hợp nếu executor dùng shell khác. Tránh in nội dung file cấu hình có thể chứa secrets.

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| `No such file or directory` | Sai đường dẫn tương đối, job đang ở thư mục khác hoặc tệp không được commit | In `pwd`, `CI_PROJECT_DIR`, liệt kê thư mục và kiểm tra tệp trong commit |
| Tệp có trên máy cá nhân nhưng không có trong CI | Tệp chưa được commit, bị ignore hoặc chỉ tồn tại cục bộ | Kiểm tra `git status`, quy tắc ignore và cách cung cấp tệp cho CI |
| Job chạy trên mã nguồn cũ | Checkout bị bỏ qua, workspace cũ được tái sử dụng hoặc script tự chuyển nhánh | Kiểm tra `GIT_STRATEGY`, `GIT_CHECKOUT`, `git rev-parse HEAD` và các lệnh Git trong script |
| Tệp sinh ở job trước biến mất | Job sau dùng workspace khác hoặc tệp không được truyền dưới dạng artifact | Khai báo artifact và `needs`/quan hệ phụ thuộc thích hợp |
| Thư mục submodule trống | Chưa khởi tạo submodule hoặc Runner không truy cập được repository con | Kiểm tra `GIT_SUBMODULE_STRATEGY`, `.gitmodules`, URL và quyền truy cập |
| Kết quả thay đổi giữa các lần chạy | Tệp cũ còn lại, cache không phù hợp hoặc phụ thuộc vào workspace tái sử dụng | Kiểm tra chiến lược checkout, clean flags, cache key và tính tái lập của script |

Một cách kiểm tra hữu ích là xác minh ba điều riêng biệt: job đang chạy ở thư mục nào; commit nào đã được checkout; và tệp cần dùng đến từ repository, artifact, cache hay nguồn bên ngoài. Khi biết nguồn của tệp, việc tìm lỗi sẽ rõ ràng hơn.

## 8. An toàn và tính tái lập của thư mục làm việc

Workspace có thể chứa mã nguồn, tệp build, log và dữ liệu được tạo trong quá trình chạy. Hãy xem nội dung workspace là dữ liệu đầu vào có thể ảnh hưởng đến kết quả job:

1. Ưu tiên `clone` hoặc `fetch` với checkout đúng commit cho job build và test thông thường. Tránh bỏ qua checkout nếu job cần mã nguồn của pipeline.
2. Giữ cơ chế clean phù hợp để tệp không được theo dõi từ lần chạy trước không làm sai kết quả. Chỉ giữ lại tệp cục bộ khi có lý do và đã hiểu tác động.
3. Không lưu secrets trong repository hoặc tệp workspace được đóng gói thành artifact. Dùng CI/CD variables/secrets có phạm vi và quyền phù hợp.
4. Không dùng chung một `GIT_CLONE_PATH` giữa các job có thể chạy đồng thời. Workspace phải được cô lập để tránh ghi đè hoặc đọc nhầm dữ liệu.
5. Dùng artifact để chuyển đầu ra bắt buộc, cache để tăng tốc. Đặt thời hạn lưu artifact và cache phù hợp với vòng đời dữ liệu.
6. Viết script có thể chạy từ `CI_PROJECT_DIR`, không phụ thuộc vào đường dẫn cố định trên một máy cụ thể.

Nếu job cần một tệp được tạo trong lúc chạy, hãy tạo tệp một cách tường minh hoặc khai báo nó là artifact. Nếu job cần dữ liệu từ lần chạy trước, hãy xác định rõ dữ liệu đó được quản lý bằng cache, artifact, registry hay hệ thống lưu trữ khác. Không dựa vào sự tồn tại ngẫu nhiên của workspace cũ.

## 9. Ghi nhớ khi viết job script

- `CI_PROJECT_DIR` là điểm tham chiếu chính cho mã nguồn và script của project; `CI_BUILDS_DIR` là thư mục gốc workspace của Runner.
- Runner checkout mã nguồn theo `GIT_STRATEGY`; `clone`, `fetch`, `none` và `empty` có hành vi khác nhau.
- `GIT_CHECKOUT`, `GIT_CLEAN_FLAGS`, `GIT_DEPTH` và `GIT_SUBMODULE_STRATEGY` điều chỉnh cách chuẩn bị repository.
- Đường dẫn tương đối phụ thuộc thư mục hiện tại; dùng `CI_PROJECT_DIR` khi cần đường dẫn ổn định.
- Mỗi job cần được xem là có workspace riêng; dùng artifact để chuyển đầu ra và cache để tái sử dụng dữ liệu có thể tái tạo.
- Kiểm tra `pwd`, `CI_PROJECT_DIR`, commit SHA và danh sách tệp trước khi thay đổi script phức tạp.

Một job đáng tin cậy luôn biết nó đang chạy ở đâu, đang sử dụng commit nào và lấy từng tệp từ nguồn nào. Khi quản lý rõ thư mục làm việc và quá trình checkout, pipeline sẽ ít phụ thuộc vào máy runner cụ thể, dễ chẩn đoán hơn và tạo ra kết quả có thể lặp lại.
