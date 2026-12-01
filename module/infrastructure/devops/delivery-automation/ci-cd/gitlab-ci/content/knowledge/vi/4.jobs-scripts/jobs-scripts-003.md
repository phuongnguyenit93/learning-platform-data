# Biến môi trường, lệnh shell và quy tắc trích dẫn chuỗi

Một job trong GitLab CI/CD nhận cấu hình từ `.gitlab-ci.yml`, được GitLab chuẩn bị biến và giao cho GitLab Runner thực thi. Những lỗi tưởng như do lệnh shell đôi khi bắt đầu từ YAML phân tích sai chuỗi; lỗi khác đến từ biến bị ghi đè, dấu nháy làm thay đổi cách shell mở rộng giá trị hoặc cú pháp không tương thích với shell của runner.

Trong module `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI`, người học dùng job và script để build, kiểm thử, đóng gói và triển khai phần mềm. Hiểu đúng biến môi trường và cách trích dẫn chuỗi giúp job nhận đúng cấu hình, truyền tham số an toàn, giữ nguyên đường dẫn có dấu cách và báo lỗi đáng tin cậy.

## 1. Phân biệt YAML, GitLab và shell

Một dòng trong `.gitlab-ci.yml` có thể đi qua nhiều lớp xử lý. Cần biết lớp nào đang diễn giải dấu nháy, dấu hai chấm hoặc ký hiệu biến.

```mermaid
flowchart LR
  A[".gitlab-ci.yml"] --> B["YAML parser"]
  B --> C["GitLab tạo job và cấp biến"]
  C --> D["GitLab Runner chọn shell"]
  D --> E["Shell mở rộng biến và chạy lệnh"]
  E --> F["Exit code và trạng thái job"]
```

**YAML parser** đọc cấu trúc, kiểu dữ liệu, chuỗi và block scalar. Nó không phải shell. Ví dụ, dấu nháy đơn bên ngoài một phần tử `script` có thể chỉ dùng để bảo vệ chuỗi YAML; dấu nháy kép bên trong cùng phần tử mới là dấu nháy mà shell sẽ xử lý.

**GitLab** kết hợp cấu hình job với biến CI/CD, biến được định nghĩa trong giao diện và các biến dựng sẵn. Một số keyword như `rules:if` được GitLab đánh giá khi tạo pipeline, trước khi runner chạy shell.

**GitLab Runner** tạo script theo shell đã cấu hình, chẳng hạn Bash, sh hoặc PowerShell. Shell mới thực hiện mở rộng `$VARIABLE`, xử lý dấu nháy, gọi chương trình và trả exit code.

Ví dụ, trong lệnh:

```yaml
script:
  - 'printf "Project: %s\n" "$CI_PROJECT_PATH"'
```

YAML đọc toàn bộ nội dung giữa dấu nháy đơn thành một chuỗi. Khi job chạy trên Bash hoặc sh, shell xử lý phần `"$CI_PROJECT_PATH"` và truyền giá trị biến làm một đối số cho `printf`.

Vì vậy, khi sửa một lệnh, hãy xác định lỗi xuất hiện ở bước nào: YAML không hợp lệ, GitLab không cấp biến, shell phân tích sai cú pháp hay chương trình nhận sai đối số.

## 2. Khai báo và sử dụng biến CI/CD

Biến CI/CD là các giá trị được đưa vào môi trường của job để điều khiển cách lệnh hoạt động. Có thể dùng biến cho tên môi trường, thư mục build, cờ bật/tắt tính năng, địa chỉ dịch vụ và thông tin cấu hình không nhạy cảm.

### Biến ở cấp pipeline và cấp job

Khai báo `variables` ở đầu tệp để đặt giá trị mặc định cho các job. Có thể khai báo lại biến ở một job để thay đổi giá trị trong phạm vi job đó.

```yaml
variables:
  APP_ENV: "test"
  OUTPUT_DIR: "build output"
  FEATURE_FLAG: "false"

unit_test:
  stage: test
  variables:
    APP_ENV: "ci"
  script:
    - 'printf "Environment: %s\n" "$APP_ENV"'
    - 'printf "Output directory: %s\n" "$OUTPUT_DIR"'
```

Trong ví dụ, `APP_ENV` có giá trị mặc định `test`, nhưng job `unit_test` sử dụng giá trị `ci`. `OUTPUT_DIR` và `FEATURE_FLAG` vẫn lấy giá trị mặc định.

Luôn đặt giá trị biến trong dấu nháy đơn hoặc nháy kép YAML để bảo đảm chúng được đọc như chuỗi. GitLab dùng Psych YAML parser; giá trị không được trích dẫn có thể bị diễn giải thành số hoặc kiểu dữ liệu khác. Ví dụ, `012345` có thể được phân tích thành số bát phân và trở thành `5349`. Viết `"012345"` giữ nguyên chuỗi `012345`. Những giá trị như `"false"`, `"0"`, phiên bản, mã bưu chính và chuỗi có dấu đặc biệt cũng nên được trích dẫn.

### Nguồn biến và thứ tự ưu tiên

Biến có thể đến từ nhiều nguồn:

| Nguồn | Phạm vi sử dụng |
| --- | --- |
| Predefined variables | GitLab tự cung cấp, ví dụ `CI_PROJECT_PATH`, `CI_COMMIT_REF_SLUG`, `CI_JOB_ID`. |
| Top-level `variables` trong YAML | Giá trị mặc định dùng cho các job trong pipeline. |
| Job-level `variables` trong YAML | Ghi đè giá trị mặc định cùng tên ở cấp tệp trong job đó. |
| Project, group hoặc instance variables | Được cấu hình trong Settings > CI/CD; phạm vi phụ thuộc nơi khai báo và environment scope. |
| Pipeline variables | Có thể được truyền khi chạy pipeline thủ công, qua schedule hoặc API; thường có mức ưu tiên cao. |
| Dotenv report | Chuyển một số giá trị được tạo trong job trước sang job sau khi cấu hình quan hệ phụ thuộc phù hợp. |

Nếu cùng một tên biến xuất hiện ở nhiều nguồn, GitLab áp dụng thứ tự ưu tiên của CI/CD variables. Các biến truyền vào pipeline và biến được cấu hình ở project/group có thể ghi đè giá trị trong YAML. Trong phần biến khai báo bằng YAML, biến ở job có ưu tiên cao hơn biến mặc định ở đầu tệp. Do đó, khi giá trị thực tế khác với nội dung trong repository, hãy kiểm tra cả Settings > CI/CD > Variables, biến truyền khi chạy pipeline và các khai báo `rules:variables`, `workflow:rules:variables` hoặc job-level variables.

Không ghi đè các predefined variables như `CI_PROJECT_PATH` hay `CI_COMMIT_SHA`. Tên biến nên dễ hiểu, không có dấu cách và thường dùng chữ hoa, chữ số, dấu gạch dưới; tránh tên trùng với biến dựng sẵn hoặc tên dành riêng của shell.

### Biến môi trường trong lệnh shell

Trong Bash và sh, đọc biến bằng ký hiệu `$`:

```sh
printf 'Project: %s\n' "$CI_PROJECT_PATH"
printf 'Branch: %s\n' "$CI_COMMIT_REF_NAME"
```

Có thể tạo biến shell trong script:

```sh
BUILD_LABEL="build-$CI_PIPELINE_IID"
export BUILD_LABEL
./scripts/package.sh --label "$BUILD_LABEL"
```

Lệnh `export` đưa biến shell vào môi trường của các tiến trình con được khởi chạy từ shell hiện tại. Biến tạo trong một job không tự động trở thành biến của job khác, vì mỗi job có môi trường thực thi riêng. Nếu cần chuyển kết quả sinh ra giữa các job, hãy dùng artifact phù hợp, chẳng hạn `artifacts:reports:dotenv` cho các giá trị không nhạy cảm, và cấu hình `needs` hoặc `dependencies` theo luồng pipeline.

Không dùng biến môi trường để truyền bí mật qua file dotenv hoặc artifact thông thường. Bí mật nên được quản lý bằng CI/CD variables được bảo vệ hoặc hệ thống secrets chuyên dụng.

### Biến kiểu File

Project, group và instance variables có thể được khai báo với kiểu `File`. Với kiểu này, GitLab ghi nội dung biến vào một tệp tạm và đặt giá trị biến môi trường thành **đường dẫn tới tệp**. Chương trình cần đọc nội dung file thông qua đường dẫn đó.

Ví dụ, nếu `KUBECONFIG_FILE` là CI/CD variable kiểu File, lệnh có thể dùng:

```sh
kubectl --kubeconfig "$KUBECONFIG_FILE" get namespaces
```

Không truyền biến kiểu File như thể nó là nội dung kubeconfig. Hãy kiểm tra yêu cầu đầu vào của công cụ để biết công cụ cần đường dẫn hay nội dung trực tiếp.

## 3. Quy tắc trích dẫn trong shell

Dấu nháy trong shell quyết định biến có được mở rộng hay không, khoảng trắng có chia đối số hay không và ký tự đại diện có được diễn giải hay không.

| Cách viết trong Bash/sh | Ý nghĩa |
| --- | --- |
| `'$APP_ENV'` | Chuỗi nguyên văn; shell không mở rộng biến bên trong dấu nháy đơn. |
| `"$APP_ENV"` | Mở rộng biến nhưng giữ toàn bộ giá trị thành một đối số, kể cả khi có dấu cách. |
| `$APP_ENV` | Mở rộng không được trích dẫn; shell có thể tách từ theo khoảng trắng và mở rộng ký tự đại diện như `*`. |
| `\$` | Ký tự `$` được bảo vệ khỏi việc mở rộng trong ngữ cảnh shell tương ứng. |

Giả sử `OUTPUT_DIR` có giá trị `build output`:

```sh
mkdir -p $OUTPUT_DIR
```

Shell có thể hiểu đây là hai đối số `build` và `output`, tạo ra hai thư mục ngoài ý muốn. Cách đúng là:

```sh
mkdir -p "$OUTPUT_DIR"
```

Giá trị biến được giữ nguyên thành một đối số. Quy tắc này cũng áp dụng cho đường dẫn, tên file, branch name và tham số truyền cho script.

**Dấu nháy đơn** giữ nguyên nội dung bên trong. Trong Bash/sh, `'$APP_ENV'` in ra chữ `$APP_ENV`, không phải giá trị của biến. Dùng dấu nháy đơn cho chuỗi cố định, chẳng hạn định dạng của `printf`:

```sh
printf 'Deploying to %s\n' "$APP_ENV"
```

**Dấu nháy kép** cho phép shell mở rộng biến và một số biểu thức như command substitution, đồng thời giữ khoảng trắng trong một đối số:

```sh
MESSAGE="Deploying to $APP_ENV"
printf '%s\n' "$MESSAGE"
```

Dấu nháy kép không làm mọi ký tự trở nên nguyên văn: `$`, dấu backtick trong Bash và một số cách dùng dấu gạch chéo ngược vẫn có ý nghĩa đặc biệt. Nếu cần truyền một chuỗi cố định có ký tự đặc biệt, chọn cách trích dẫn phù hợp và kiểm tra bằng shell thực tế của runner.

Khi chuyển tiếp danh sách tham số của một script Bash hoặc POSIX shell, dùng `"$@"` để giữ mỗi tham số ban đầu thành một đối số riêng:

```sh
#!/bin/sh
./tool "$@"
```

Tránh `eval` hoặc ghép một lệnh thành chuỗi rồi thực thi lại. Khi dữ liệu từ biến chứa ký tự đặc biệt, `eval` có thể khiến dữ liệu bị diễn giải thành cú pháp shell. Hãy truyền giá trị qua đối số đã được trích dẫn hoặc qua biến môi trường.

Dùng `printf` để in dữ liệu có định dạng rõ ràng. Cách xử lý option và ký tự escape của `echo` có thể khác giữa các shell; `printf '%s\n' "$VALUE"` giúp hành vi nhất quán hơn.

## 4. Quy tắc trích dẫn của YAML trong trường script

Một phần tử `script` là chuỗi YAML trước khi trở thành lệnh shell. Vì vậy, dấu nháy bảo vệ chuỗi YAML và dấu nháy được shell xử lý là hai lớp khác nhau.

### Trích dẫn toàn bộ lệnh khi có ký tự đặc biệt

Một chuỗi YAML không trích dẫn có thể bị hiểu sai nếu chứa dấu hai chấm theo sau bởi khoảng trắng, dấu `#` sau khoảng trắng hoặc các ký tự có ý nghĩa đặc biệt khác. GitLab khuyến nghị trích dẫn toàn bộ lệnh khi cần, đặc biệt với `:`, `#`, `{`, `}`, `[`, `]`, `&`, `*`, `?`, `|`, `-`, `<`, `>`, `=`, `!` và `%`.

Ví dụ, viết lệnh có dấu hai chấm trong chuỗi định dạng như sau:

```yaml
show_status:
  script:
    - 'printf "Status: %s\n" "$CI_JOB_STATUS"'
```

Dấu nháy đơn bên ngoài là cú pháp YAML. Dấu nháy kép quanh chuỗi định dạng và quanh biến là cú pháp shell. Nếu chuỗi YAML dùng dấu nháy đơn ở bên trong, có thể đổi dấu nháy shell sang nháy kép hoặc dùng block scalar để tránh phải lồng nhiều lớp dấu nháy.

Trong YAML, nếu cần chứa dấu nháy đơn bên trong một chuỗi YAML được bao bằng dấu nháy đơn, viết thành hai dấu nháy đơn liên tiếp. Với chuỗi YAML được bao bằng dấu nháy kép, các dấu nháy kép bên trong cần được escape theo cú pháp YAML. Khi câu lệnh phức tạp, block scalar thường dễ đọc và ít lỗi hơn.

### Dùng block scalar cho lệnh nhiều dòng

YAML hỗ trợ hai dạng block scalar phổ biến:

- `|` là literal block scalar: giữ nguyên các dấu xuống dòng trong nội dung.
- `>` là folded block scalar: gộp các dòng thường thành khoảng trắng, phù hợp để xuống dòng trình bày một lệnh dài.

Ví dụ dùng `|` cho một cấu trúc shell:

```yaml
check_release:
  script:
    - |
      if [ -n "$CI_COMMIT_TAG" ]; then
        printf 'Release tag: %s\n' "$CI_COMMIT_TAG"
      else
        printf 'This pipeline is not a tag release.\n'
      fi
```

Ví dụ dùng `>` để trình bày một lệnh gọi công cụ dài trên nhiều dòng:

```yaml
package:
  script:
    - >
      ./scripts/package.sh
      --environment "$APP_ENV"
      --output "$OUTPUT_DIR"
```

Với folded scalar, các dòng được nối thành một lệnh; hãy bảo đảm lệnh vẫn đúng khi các dòng được ghép lại. Dòng trống có thể bắt đầu một command section mới. Có thể thêm hậu tố `-` như `|-` hoặc `>-` để loại bỏ dấu xuống dòng cuối của scalar khi cần kiểm soát chính xác nội dung.

Với các thao tác độc lập, nên viết mỗi lệnh thành một phần tử `script` riêng. Tài liệu GitLab lưu ý rằng khi nhiều lệnh được gộp vào một chuỗi script, trạng thái thành công/thất bại được báo cáo có thể chỉ phản ánh lệnh cuối do một lỗi đã biết. Với block nhiều dòng, hãy chủ động kiểm tra mã thoát và dùng `exit 1` khi một bước bắt buộc thất bại.

## 5. Chọn đúng shell của GitLab Runner

GitLab Runner hỗ trợ Bash, sh, PowerShell và PowerShell Core (pwsh). Shell thực tế phụ thuộc hệ điều hành, executor và cấu hình `config.toml`. Trên hệ Unix, Bash hoặc sh thường được dùng; trên Windows, PowerShell hoặc pwsh có thể là mặc định tùy executor và cấu hình runner.

| Shell | Cách tham chiếu biến môi trường | Ví dụ in biến |
| --- | --- | --- |
| Bash / sh | `$APP_ENV` hoặc `${APP_ENV}` | `printf '%s\n' "$APP_ENV"` |
| PowerShell / pwsh | `$env:APP_ENV` | `Write-Output $env:APP_ENV` |

Ví dụ lệnh PowerShell trong YAML:

```yaml
windows_test:
  script:
    - '$env:APP_ENV = "test"'
    - 'Write-Output "Environment: $env:APP_ENV"'
    - '& .\scripts\test.ps1 -OutputDir "$env:OUTPUT_DIR"'
```

Không trộn cú pháp của Bash với PowerShell. Ví dụ `export APP_ENV=test` không phải cú pháp PowerShell; ngược lại, `$env:APP_ENV` không phải cú pháp biến môi trường của Bash. Trước khi viết script, kiểm tra shell được chọn trong runner và cách executor khởi chạy nó. Nếu cần dùng cú pháp đặc thù, hãy chỉ định shell phù hợp trong cấu hình runner theo hướng dẫn của GitLab.

## 6. Xử lý lỗi và giữ hành vi script có thể dự đoán

Một job thường thất bại khi một lệnh trả về exit code khác 0. Khi viết script, cần tránh che giấu lỗi hoặc khiến lệnh cuối cùng thành công dù bước quan trọng trước đó thất bại.

**Ưu tiên một lệnh cho mỗi phần tử script** khi các thao tác độc lập:

```yaml
verify:
  script:
    - 'test -n "$APP_ENV"'
    - 'mkdir -p "$OUTPUT_DIR"'
    - './scripts/lint.sh'
    - './scripts/test.sh'
```

Mỗi lệnh được thể hiện riêng, nên log và trạng thái lỗi dễ đọc hơn. Nếu cần một cấu trúc điều khiển nhiều dòng, hãy dùng block scalar và xử lý lỗi rõ ràng:

```yaml
build:
  script:
    - |
      if ! ./scripts/build.sh; then
        printf 'Build failed.\n' >&2
        exit 1
      fi
      ./scripts/package.sh
```

Lệnh `exit 1` làm job thất bại khi build không thành công. Không đặt `|| true` sau một lệnh quan trọng chỉ để làm pipeline xanh; cách đó có thể che lỗi thật. Chỉ bỏ qua lỗi khi đó là tình huống đã được xác định và có xử lý rõ ràng.

Nếu dùng `&&` để nối nhiều lệnh trên một dòng, hãy kiểm tra cách chuỗi lệnh trả exit code và tham khảo hướng dẫn khắc phục lỗi script của GitLab. GitLab ghi nhận trường hợp chuỗi lệnh có thể báo trạng thái sai; một cách khắc phục được tài liệu đề xuất là nhóm chuỗi trong dấu ngoặc đơn, hoặc tách thành các phần tử script riêng.

Với Bash/sh, `set -e` thường được dùng để dừng script khi một lệnh không thành công, nhưng nó có ngoại lệ theo ngữ cảnh như điều kiện `if`, `while`, danh sách `&&`/`||` và pipeline. Nếu dùng `set -o pipefail`, xác nhận shell là Bash hoặc shell hỗ trợ tùy chọn đó; không mặc định mọi môi trường `sh` đều có `pipefail`.

## 7. Bảo vệ bí mật khi sử dụng biến

Các biến như token, mật khẩu, private key và thông tin xác thực registry cần được quản lý trong Settings > CI/CD > Variables hoặc hệ thống secrets được tích hợp. Không ghi bí mật vào `.gitlab-ci.yml`, mã nguồn, artifact, thông báo lỗi hoặc lệnh in ra log.

Khi cấu hình biến nhạy cảm, cân nhắc các thuộc tính:

- **Masked:** GitLab che giá trị khi nó xuất hiện đúng dạng trong job log. Điều kiện masking giới hạn định dạng giá trị.
- **Hidden:** ngoài masking, giá trị không được hiển thị lại trong giao diện sau khi tạo nếu tính năng và phiên bản hỗ trợ.
- **Protected:** chỉ cung cấp biến cho pipeline chạy trên protected branch hoặc protected tag, theo điều kiện của GitLab.
- **Environment scope:** giới hạn biến cho môi trường cụ thể nếu phạm vi và gói dịch vụ hỗ trợ.
- **File type:** lưu nội dung vào tệp tạm và cung cấp đường dẫn tệp cho job.

Masking giảm nguy cơ vô tình in bí mật, nhưng không ngăn được script độc hại đọc rồi gửi bí mật ra ngoài. Người review cần kiểm tra mọi thay đổi đối với `.gitlab-ci.yml`, đặc biệt khi chạy pipeline của merge request từ fork hoặc mã nguồn chưa đáng tin cậy.

Không dùng `echo "$TOKEN"`, `env`, `printenv` hoặc `set -x` để kiểm tra bí mật. Debug trace có thể làm lộ giá trị trong log. Thay vào đó, kiểm tra biến có được đặt hay không mà không in nội dung:

```sh
if [ -n "$DEPLOY_TOKEN" ]; then
  printf 'Deploy token is configured.\n'
else
  printf 'Deploy token is missing.\n' >&2
  exit 1
fi
```

Nếu một công cụ yêu cầu secret dưới dạng file, ưu tiên CI/CD variable kiểu File hoặc secrets manager thay vì ghi secret ra file thủ công trong script.

## 8. Ví dụ tích hợp: kiểm thử với biến cấu hình và đường dẫn có dấu cách

Giả sử nhóm muốn dùng cùng một job kiểm thử trên nhiều môi trường. Thư mục đầu ra có dấu cách; job cần dùng biến mặc định ở cấp tệp và ghi đè một biến ở cấp job.

```yaml
stages:
  - test

variables:
  APP_ENV: "test"
  OUTPUT_DIR: "build output"

verify_application:
  stage: test
  variables:
    APP_ENV: "ci"
  script:
    - 'test -n "$APP_ENV"'
    - 'mkdir -p "$OUTPUT_DIR"'
    - 'printf "Project: %s\n" "$CI_PROJECT_PATH"'
    - 'printf "Environment: %s\n" "$APP_ENV"'
    - './scripts/test.sh --output "$OUTPUT_DIR"'
```

Khi job chạy trên Bash hoặc sh, nó sử dụng `APP_ENV=ci` do khai báo ở cấp job. Giá trị `OUTPUT_DIR=build output` vẫn được dùng; dấu nháy kép bảo đảm đường dẫn được truyền thành một đối số duy nhất. `CI_PROJECT_PATH` là predefined variable do GitLab cung cấp.

Một job triển khai có thể sử dụng token đã cấu hình trong giao diện:

```yaml
deploy_staging:
  stage: deploy
  environment:
    name: staging
  script:
    - 'test -n "$DEPLOY_TOKEN"'
    - './scripts/deploy.sh --environment "staging"'
```

Trong ví dụ, `DEPLOY_TOKEN` phải được cấu hình ở Settings > CI/CD > Variables với quyền và phạm vi phù hợp. Script triển khai đọc token từ môi trường của tiến trình; YAML không chứa giá trị bí mật và log không in token.

Nếu `DEPLOY_TOKEN` được cấu hình kiểu File, biến môi trường chứa đường dẫn tệp. Khi đó, script triển khai phải đọc file theo đường dẫn được truyền hoặc nhận đường dẫn qua tham số, tùy giao diện của công cụ triển khai.

## 9. Chẩn đoán lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra và xử lý |
| --- | --- | --- |
| Pipeline báo YAML invalid | Chuỗi script có `:`, `#` hoặc ký tự đặc biệt làm YAML parser hiểu sai | Trích dẫn toàn bộ phần tử script hoặc chuyển sang block scalar; chạy CI Lint. |
| Biến in ra rỗng hoặc khác giá trị trong YAML | Biến cùng tên được định nghĩa ở project, group, pipeline hoặc job khác | Kiểm tra thứ tự ưu tiên, phạm vi và các khai báo biến trong job/workflow/rules. Không in giá trị bí mật khi debug. |
| Lệnh nhận hai tham số thay vì một | Biến chứa dấu cách nhưng được mở rộng không trích dẫn | Dùng `"$VARIABLE"` trong Bash/sh hoặc cú pháp trích dẫn phù hợp với shell đang dùng. |
| Script chạy được trên Linux nhưng lỗi trên Windows | Lệnh dùng cú pháp Bash nhưng runner đang dùng PowerShell, hoặc ngược lại | Kiểm tra shell trong cấu hình runner và viết lại script theo shell đó. |
| Job xanh dù một bước trong block bị lỗi | Nhiều lệnh được gộp thành một chuỗi và chỉ trạng thái lệnh cuối được báo cáo | Tách các lệnh độc lập thành từng phần tử script; trong block điều khiển, kiểm tra mã thoát và gọi `exit 1` khi bước bắt buộc lỗi. |
| Biến bí mật không xuất hiện trong job | Biến protected nhưng ref không được bảo vệ, environment scope không khớp hoặc pipeline không được phép truy cập | Kiểm tra protected branch/tag, environment scope, nguồn pipeline và quyền truy cập. |
| Script thất bại khi xử lý đường dẫn có ký tự đặc biệt | Chuỗi chưa được trích dẫn đúng ở YAML hoặc shell | Kiểm tra từng lớp trích dẫn; dùng biến đã trích dẫn và `printf` để chẩn đoán giá trị không nhạy cảm. |

Dùng CI Lint hoặc Pipeline Editor để kiểm tra cấu trúc YAML trước khi chạy. Khi điều tra lỗi shell, xác định runner đang dùng Bash, sh hay PowerShell; thử với giá trị không nhạy cảm có khoảng trắng hoặc ký tự đặc biệt để phát hiện lỗi trích dẫn. Không bật debug trace hoặc in toàn bộ môi trường khi job có quyền truy cập bí mật.

## 10. Checklist trước khi hoàn tất job script

- [ ] Giá trị trong `variables` được trích dẫn để YAML giữ đúng kiểu chuỗi.
- [ ] Tên biến không trùng predefined variable hoặc tên dành riêng của shell.
- [ ] Đã kiểm tra nguồn và thứ tự ưu tiên nếu cùng tên biến xuất hiện ở nhiều nơi.
- [ ] Biến được tham chiếu bằng cú pháp phù hợp với Bash/sh hoặc PowerShell.
- [ ] Mọi biến có thể chứa khoảng trắng hoặc ký tự đặc biệt đều được trích dẫn đúng khi truyền cho lệnh.
- [ ] Các lệnh có ký tự YAML đặc biệt được trích dẫn toàn bộ hoặc đặt trong block scalar.
- [ ] Lệnh độc lập được tách thành các phần tử script riêng; các block nhiều dòng xử lý lỗi rõ ràng.
- [ ] Secret được lưu trong CI/CD variables hoặc secrets manager, không xuất hiện trong YAML hay log.
- [ ] Đã xác nhận shell và executor của runner trước khi dùng cú pháp đặc thù.
- [ ] Đã chạy CI Lint và thử pipeline trên nhánh an toàn trước khi dùng cho phát hành thật.

## 11. Tài liệu tham khảo

- [CI/CD variables](https://docs.gitlab.com/ci/variables/) — khai báo biến, biến dựng sẵn, phạm vi, thứ tự ưu tiên, biến kiểu File và bảo mật.
- [Scripts and job logs](https://docs.gitlab.com/ci/yaml/script/) — ký tự đặc biệt, dấu nháy, block scalar, lệnh nhiều dòng và xử lý exit code.
- [CI/CD YAML syntax reference](https://docs.gitlab.com/ci/yaml/) — cú pháp keyword trong `.gitlab-ci.yml`.
- [Types of shells supported by GitLab Runner](https://docs.gitlab.com/runner/shells/) — Bash, sh, PowerShell và PowerShell Core.
- [Troubleshooting scripts and job logs](https://docs.gitlab.com/ci/yaml/script_troubleshooting/) — lỗi khi kết hợp lệnh, folded scalar và trạng thái job.

