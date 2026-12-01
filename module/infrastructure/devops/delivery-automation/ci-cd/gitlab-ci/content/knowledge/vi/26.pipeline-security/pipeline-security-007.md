# Ngăn chèn lệnh qua biến, tên nhánh và đầu vào bên ngoài

Pipeline GitLab CI/CD thực thi lệnh trên Runner. Nhiều giá trị mà job sử dụng đến từ bên ngoài: tên branch hoặc tag, biến do người chạy pipeline nhập, tham số từ trigger/API/schedule, dữ liệu merge request và file được tạo bởi job khác. Nếu ghép trực tiếp các giá trị đó vào chuỗi lệnh rồi đưa qua shell, một giá trị vốn chỉ nên là dữ liệu có thể bị diễn giải thành cú pháp lệnh.

**Command injection** xảy ra khi dữ liệu không tin cậy làm thay đổi câu lệnh mà chương trình hoặc shell thực thi. Trong pipeline, hậu quả có thể là đọc biến bí mật, sửa artifact, truy cập credential trên Runner, gửi dữ liệu ra ngoài hoặc thay đổi môi trường triển khai.

Trong module **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI**, người học thực hành thiết kế pipeline bằng `.gitlab-ci.yml`, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Bài này tập trung vào cách xử lý an toàn biến CI/CD, tên branch/ref và đầu vào bên ngoài để dữ liệu không bị biến thành mã lệnh.

## 1. Command injection trong pipeline là gì?

Giả sử một job cần chạy công cụ triển khai với branch hiện tại:

~~~yaml
deploy_preview:
  script:
    - deploy-tool --ref "$CI_COMMIT_REF_NAME"
~~~

Trong trường hợp này, biến được đặt trong dấu nháy kép và được shell truyền như một đối số. Giá trị của biến không được phân tích lại thành dấu chấm phẩy, pipe hoặc command substitution chỉ vì nó chứa những ký tự đó.

Rủi ro xuất hiện khi script chủ động biến dữ liệu thành mã lệnh, chẳng hạn dùng `eval`, `sh -c`, `bash -c`, hoặc tạo một chuỗi rồi thực thi chuỗi đó:

~~~yaml
deploy_preview:
  script:
    - eval "deploy-tool --ref $CI_COMMIT_REF_NAME"
~~~

Nếu branch name chứa dấu phân tách lệnh, `eval` sẽ phân tích chuỗi sau khi biến đã được thay thế. Git cấm một số ký tự trong ref name nhưng dấu chấm phẩy vẫn có thể xuất hiện trong tên branch. Ví dụ:

~~~text
feature/demo;id
~~~

có thể làm câu lệnh được `eval` phân tích thành hai lệnh: lệnh triển khai và `id`. Dữ liệu branch lúc này đã trở thành cú pháp shell.

Không phải mọi ký tự đặc biệt trong giá trị biến đều tự động gây command injection. Shell phân tích cú pháp lệnh trước khi thực hiện mở rộng biến; một dấu chấm phẩy nằm trong giá trị được mở rộng trong dấu nháy kép không tự biến thành dấu phân cách lệnh. Nguy hiểm tăng mạnh khi script dùng `eval`, shell con, bỏ dấu nháy hoặc đưa dữ liệu vào vị trí mà shell sẽ phân tích như mã.

## 2. Ba lớp phân tích cần phân biệt

Một dòng trong `.gitlab-ci.yml` có thể đi qua nhiều lớp xử lý:

1. **YAML parser:** đọc cấu trúc file và xác định giá trị của `script`, `variables`, `rules` cùng các keyword khác.
2. **GitLab Runner và shell:** Runner chuẩn bị script; shell như Bash hoặc PowerShell mở rộng biến, xử lý dấu nháy và thực thi lệnh.
3. **Chương trình đích:** công cụ nhận các đối số và tự diễn giải chúng theo cú pháp riêng, ví dụ option, path, expression hoặc query.

Một giá trị có thể an toàn ở lớp này nhưng gây lỗi hoặc rủi ro ở lớp khác. Ví dụ, YAML hợp lệ không chứng minh shell command an toàn; shell quoting đúng cũng không ngăn một chương trình đích hiểu đối số là option nguy hiểm.

| Lớp | Ví dụ rủi ro | Cách kiểm soát |
| --- | --- | --- |
| YAML | Dấu `:`, `#`, `&`, `*` làm parser hiểu sai command | Quote command theo cú pháp YAML |
| Shell | `eval "$VALUE"`, `bash -c "$VALUE"`, unquoted expansion | Truyền dữ liệu bằng quoted arguments, tránh shell động |
| Chương trình đích | Giá trị bắt đầu bằng `-` bị hiểu là option hoặc path ngoài dự kiến | Validate allowlist và dùng `--` nếu chương trình hỗ trợ |
| Quyền thực thi | Job không tin cậy truy cập Runner/secret quá rộng | Phân vùng Runner, protected refs, least privilege |

Đừng nhầm dấu nháy YAML với dấu nháy shell. Dấu nháy YAML chỉ quyết định cách parser đọc file; dấu nháy trong script mới ảnh hưởng đến cách shell xử lý đối số lúc chạy.

## 3. Xác định nguồn dữ liệu không tin cậy

Các giá trị sau cần được xem là đầu vào không tin cậy cho đến khi được xác thực theo mục đích sử dụng:

| Nguồn | Ví dụ | Rủi ro |
| --- | --- | --- |
| Branch hoặc tag | `CI_COMMIT_REF_NAME`, `CI_COMMIT_TAG` | Ký tự đặc biệt, path, option hoặc tên ref ngoài quy ước |
| Merge request | Title, source branch, mô tả, tên người gửi | Người ngoài nhóm có thể tạo hoặc sửa nội dung |
| Pipeline variables | Giá trị nhập từ UI, API hoặc trigger | Không có type validation mặc định; có thể bị override |
| Pipeline inputs | `spec:inputs` | Có thể bị chèn vào cấu hình nếu dùng sai vị trí |
| Schedule variables | Tham số do người quản lý schedule cấu hình | Có thể thay đổi ngoài lần review mã nguồn |
| Trigger/API payload | Biến do hệ thống bên ngoài truyền vào | Có thể đến từ hệ thống hoặc người dùng khác |
| Artifact/dotenv | Giá trị do job trước ghi ra | Job tạo artifact có thể xử lý dữ liệu không tin cậy |
| File tải từ bên ngoài | Tên file, URL, nội dung manifest | Có thể chứa path, option hoặc cú pháp đầu vào độc hại |

Một biến có tiền tố `CI_` cũng không nên được coi là đáng tin chỉ dựa trên tên. GitLab cảnh báo pipeline variables có thể ghi đè predefined variables trong một số cấu hình. Cần kiểm soát quyền truyền pipeline variables và tránh dựa vào giá trị có thể bị override để quyết định quyền truy cập production.

## 4. Tên branch và ref không phải chuỗi an toàn cho shell

Git giới hạn một số ký tự trong ref name, nhưng các giới hạn đó được thiết kế cho cấu trúc Git, không phải để bảo vệ shell script. Một số ký tự có ý nghĩa với shell vẫn có thể xuất hiện trong tên branch hợp lệ.

Các biến liên quan:

- `CI_COMMIT_REF_NAME`: tên branch hoặc tag hiện tại.
- `CI_COMMIT_REF_SLUG`: phiên bản chuẩn hóa của ref, thường dùng cho hostname hoặc tên môi trường.
- `CI_COMMIT_BRANCH`: tên branch đối với pipeline branch; không có trong mọi loại pipeline.
- `CI_COMMIT_TAG`: tên tag khi pipeline chạy theo tag.
- `CI_COMMIT_REF_PROTECTED`: cho biết ref hiện tại có được bảo vệ hay không.

Ví dụ không an toàn:

~~~yaml
show_ref:
  script:
    - eval "printf 'Current ref: %s\\n' $CI_COMMIT_REF_NAME"
~~~

Ví dụ an toàn hơn:

~~~yaml
show_ref:
  script:
    - 'printf "Current ref: %s\\n" "$CI_COMMIT_REF_NAME"'
~~~

Lệnh thứ hai truyền ref như một đối số dữ liệu. Không có bước phân tích lại chuỗi bằng `eval`.

### Dùng CI_COMMIT_REF_SLUG đúng mục đích

`CI_COMMIT_REF_SLUG` chuyển ref thành chuỗi chữ thường, thay ký tự không phải chữ hoặc số bằng dấu gạch ngang và giới hạn độ dài. Nó hữu ích cho tên môi trường, hostname hoặc nhãn artifact.

Tuy nhiên:

- Slug là giá trị chuẩn hóa, không phải bằng chứng ref đáng tin cậy.
- Nhiều ref khác nhau có thể tạo cùng slug.
- Slug không xác nhận người tạo branch có quyền triển khai.
- Không dùng slug thay cho kiểm tra protected branch/tag hoặc approval.

Ví dụ dùng slug để đặt tên môi trường review:

~~~yaml
review_app:
  environment:
    name: "review/$CI_COMMIT_REF_SLUG"
    url: "https://$CI_COMMIT_REF_SLUG.review.example.com"
  script:
    - ./scripts/deploy-review.sh "$CI_COMMIT_REF_SLUG"
~~~

Job thực tế vẫn cần giới hạn quyền và xác thực đầu vào trong script triển khai.

## 5. Tránh eval và shell command được tạo từ chuỗi

`eval` yêu cầu shell phân tích một chuỗi thêm lần nữa như mã lệnh. Đây là nguồn command injection thường gặp.

Ví dụ không an toàn:

~~~bash
COMMAND="deploy-tool --environment $DEPLOY_ENV --ref $CI_COMMIT_REF_NAME"
eval "$COMMAND"
~~~

Nếu `DEPLOY_ENV` hoặc branch name có nội dung do người dùng kiểm soát, ký tự shell trong giá trị có thể được diễn giải khi `eval` chạy.

Cách an toàn là gọi executable cố định và truyền từng đối số riêng:

~~~bash
deploy-tool --environment "$DEPLOY_ENV" --ref "$CI_COMMIT_REF_NAME"
~~~

Không dùng các biến thể tương tự:

~~~bash
sh -c "$USER_COMMAND"
bash -c "$USER_COMMAND"
source "$USER_FILE"
. "$USER_FILE"
~~~

Nếu dữ liệu đầu vào quyết định script hoặc file được nạp, người gửi đầu vào có thể kiểm soát mã sẽ chạy. Chỉ nạp file script từ repository hoặc nguồn đã được xác minh và review.

### Không lưu cả câu lệnh trong biến

Cấu hình sau khó kiểm soát vì `LS_CMD` chứa cả cú pháp lệnh:

~~~yaml
variables:
  FLAGS: "-al"
  LS_CMD: 'ls "$FLAGS"'

list_files:
  script:
    - eval "$LS_CMD"
~~~

Hãy lưu dữ liệu hoặc lựa chọn đã được kiểm soát, rồi gọi lệnh cố định:

~~~yaml
list_files:
  variables:
    SHOW_HIDDEN: "true"
  script:
    - |
      set -eu
      if [ "$SHOW_HIDDEN" = "true" ]; then
        ls -al
      else
        ls -l
      fi
~~~

Trong ví dụ, giá trị biến chỉ chọn một nhánh logic đã định nghĩa sẵn. Nó không cung cấp một câu lệnh tùy ý cho shell.

## 6. Quote biến đúng cách và giữ ranh giới đối số

Trong Bash/POSIX shell, đặt biến trong dấu nháy kép để giữ giá trị thành một đối số duy nhất:

~~~bash
./deploy-tool --ref "$CI_COMMIT_REF_NAME"
printf '%s\n' "$RELEASE_VERSION"
cp -- "$SOURCE_FILE" "$DESTINATION_FILE"
~~~

Khi bỏ dấu nháy:

~~~bash
./deploy-tool --ref $CI_COMMIT_REF_NAME
~~~

shell có thể thực hiện word splitting và pathname expansion. Một giá trị chứa khoảng trắng có thể bị chia thành nhiều đối số; ký tự wildcard có thể khớp file trong workspace. Đây có thể tạo lỗi hoặc thay đổi đối tượng mà chương trình nhận.

Dấu nháy kép bảo vệ ranh giới đối số ở shell, nhưng không thay thế kiểm tra nghiệp vụ. Ví dụ, giá trị `--delete-all` vẫn có thể bị chương trình đích hiểu là option nếu được đặt ở vị trí option. Với chương trình hỗ trợ dấu phân cách option `--`, đặt dấu đó trước đối số positional:

~~~bash
git branch --list -- "$BRANCH_PATTERN"
rm -- "$GENERATED_FILE"
~~~

Không phải chương trình nào cũng hỗ trợ `--`, và vị trí dấu phân cách phụ thuộc cú pháp của chương trình. Hãy đọc tài liệu công cụ trước khi sử dụng.

## 7. Dùng Bash array khi cần tạo danh sách đối số động

Nếu cần thêm hoặc bỏ option theo điều kiện, không ghép các option thành chuỗi. Dùng array để giữ từng đối số tách biệt:

~~~bash
#!/usr/bin/env bash
set -euo pipefail

args=(--ref "$CI_COMMIT_REF_NAME" --environment "$DEPLOY_ENV")

if [[ "$VERBOSE" == "true" ]]; then
  args+=(--verbose)
fi

./deploy-tool "${args[@]}"
~~~

`"${args[@]}"` truyền mỗi phần tử array thành một đối số riêng. Không dùng `eval` để bung array hoặc tạo lệnh từ nội dung array.

Ví dụ đưa vào GitLab job:

~~~yaml
deploy:
  image: bash:5.2
  script:
    - |
      set -euo pipefail
      args=(--ref "$CI_COMMIT_REF_NAME" --environment "$DEPLOY_ENV")
      if [[ "$VERBOSE" == "true" ]]; then
        args+=(--verbose)
      fi
      ./deploy-tool "${args[@]}"
~~~

Ví dụ này yêu cầu Bash. Nếu Runner dùng shell khác như PowerShell hoặc Windows Command Prompt, phải áp dụng cơ chế truyền đối số phù hợp với shell đó; không sao chép nguyên cú pháp Bash sang shell khác.

## 8. Validate theo allowlist trước khi sử dụng

Quote giúp shell giữ nguyên đối số; validate xác nhận giá trị có phù hợp với nghiệp vụ. Hai lớp này bổ sung cho nhau.

Ví dụ môi trường triển khai chỉ có staging và production:

~~~bash
case "$DEPLOY_ENV" in
  staging|production)
    ;;
  *)
    printf 'Unsupported environment: %s\n' "$DEPLOY_ENV" >&2
    exit 1
    ;;
esac
~~~

Nếu chỉ cho phép triển khai production từ protected tag:

~~~yaml
deploy_production:
  script:
    - ./scripts/deploy.sh production
  rules:
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'
      when: manual
    - when: never
  environment:
    name: production
  allow_failure: false
~~~

Ở đây:

- `rules` kiểm soát điều kiện job xuất hiện.
- Protected tag giới hạn ai có thể tạo hoặc cập nhật ref phát hành.
- Manual job và protected environment giúp kiểm soát người thực hiện deploy.
- Script vẫn phải validate dữ liệu trước khi dùng.

Không dùng một phép kiểm tra chuỗi như `contains("main")` để xác định quyền. Tên ref có thể chứa chuỗi đó ở vị trí không mong đợi. Dùng so sánh chính xác, pattern release đã quy định hoặc protected-ref metadata.

## 9. Xác thực tên branch theo mục đích sử dụng

Nếu một script chỉ cho phép branch mặc định và branch release, kiểm tra bằng allowlist:

~~~bash
case "$CI_COMMIT_REF_NAME" in
  main)
    ;;
  release/*)
    ;;
  *)
    printf 'Ref is not permitted for this operation\n' >&2
    exit 1
    ;;
esac
~~~

Đây là kiểm tra chính sách nghiệp vụ. Nếu script còn cần kiểm tra cú pháp ref, có thể dùng:

~~~bash
git check-ref-format "$CI_COMMIT_REF_NAME"
~~~

Lệnh này kiểm tra cú pháp Git ref, không xác nhận người dùng có quyền deploy và không thay thế allowlist. Một branch có cú pháp Git hợp lệ vẫn có thể là đầu vào không tin cậy.

Nếu dùng ref làm tên file hoặc thư mục:

- Không nối trực tiếp ref vào đường dẫn có quyền ghi rộng.
- Dùng slug cho mục đích đặt tên khi phù hợp.
- Kiểm tra đường dẫn sau khi canonicalize và bảo đảm nằm trong thư mục đích.
- Không cho phép đầu vào chọn đường dẫn chứa file cấu hình, script hoặc secret.
- Dùng commit SHA hoặc pipeline ID để tạo định danh duy nhất khi cần.

## 10. Sử dụng CI/CD inputs thay cho pipeline variables khi truyền tham số

GitLab CI/CD inputs cung cấp hợp đồng tham số rõ ràng hơn pipeline variables. Inputs hỗ trợ type, default, options và regex để xác thực ngay khi pipeline được tạo.

Ví dụ:

~~~yaml
spec:
  inputs:
    deploy_environment:
      description: "Môi trường triển khai"
      options:
        - staging
        - production
      default: staging
    release_version:
      description: "Phiên bản dạng major.minor.patch"
      type: string
      regex: '^[0-9]{1,6}\.[0-9]{1,6}\.[0-9]{1,6}$'
      default: "1.0.0"
---
stages:
  - deploy

deploy_release:
  stage: deploy
  variables:
    DEPLOY_ENV: "$[[ inputs.deploy_environment ]]"
    RELEASE_VERSION: "$[[ inputs.release_version ]]"
  script:
    - ./scripts/deploy.sh --environment "$DEPLOY_ENV" --version "$RELEASE_VERSION"
  rules:
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'
      when: manual
    - when: never
  environment:
    name: "$DEPLOY_ENV"
  allow_failure: false
~~~

Trong ví dụ:

- `deploy_environment` chỉ nhận một trong hai giá trị đã định nghĩa.
- `release_version` phải khớp biểu thức phiên bản.
- Input được đưa vào biến runtime; shell script dùng biến như dữ liệu và đặt trong dấu nháy kép.
- Job triển khai chỉ xuất hiện trên protected tag và cần thao tác manual.

Khi khai báo pipeline inputs, nên đặt default cho các input để pipeline push, tag hoặc merge request tự động không bị lỗi vì thiếu giá trị. Cần kiểm tra phiên bản GitLab của instance vì tính năng và cú pháp input có thể khác theo phiên bản.

### Vì sao không chèn input trực tiếp vào script?

Không an toàn:

~~~yaml
spec:
  inputs:
    command:
      description: "Lệnh cần chạy"
      default: "echo hello"
---
run_command:
  script:
    - $[[ inputs.command ]]
~~~

Input ở đây được nội suy vào cấu hình script trước khi Runner chạy. Nếu người gửi điều khiển nội dung input, họ có thể đưa cú pháp shell vào vị trí mã lệnh.

An toàn hơn là chỉ nhận lựa chọn được định nghĩa trước:

~~~yaml
spec:
  inputs:
    task:
      options: [lint, test, build]
      default: test
---
run_task:
  variables:
    TASK_NAME: "$[[ inputs.task ]]"
  script:
    - |
      case "$TASK_NAME" in
        lint) ./scripts/lint.sh ;;
        test) ./scripts/test.sh ;;
        build) ./scripts/build.sh ;;
        *) echo "Unsupported task"; exit 1 ;;
      esac
~~~

Input chọn một nhánh trong danh sách script cố định. Nó không thể cung cấp câu lệnh shell tùy ý.

## 11. Không dựa vào posix_escape để bảo vệ input không tin cậy

GitLab cung cấp hàm nội suy `posix_escape` cho một số trường hợp cần escape chuỗi theo POSIX shell. Tuy nhiên, tài liệu GitLab cảnh báo không được dựa vào hàm này như biện pháp bảo mật cho dữ liệu không tin cậy.

Một số tổ hợp ký tự vẫn có thể:

- Thoát khỏi dấu nháy bao quanh.
- Chứa shell code được thực thi.
- Tham chiếu biến môi trường hoặc biến bí mật.
- Tạo input/output redirection.
- Làm shell chia chuỗi thành nhiều đối số.

Vì vậy:

1. Ưu tiên input kiểu number hoặc boolean nếu nghiệp vụ phù hợp.
2. Dùng `options` cho tập lựa chọn cố định.
3. Dùng `regex` có neo đầu/cuối và giới hạn độ dài cho chuỗi.
4. Truyền giá trị qua biến runtime và quoted arguments.
5. Không dùng input để tạo command string hoặc tên executable.
6. Nếu có API/thư viện không cần shell, ưu tiên API đó.

Escape không thay thế xác thực và thiết kế ranh giới dữ liệu/mã.

## 12. Hạn chế pipeline variables và tránh ghi đè predefined variables

Pipeline variables có thể được nhập từ UI, API, trigger hoặc schedule. Chúng linh hoạt nhưng có ít type validation hơn inputs và có thể được truyền với quyền cao.

GitLab cảnh báo pipeline variables có thể ghi đè predefined variables. Nếu người dùng có thể đặt một biến tên giống biến hệ thống, job có thể đọc giá trị khác với giá trị mà người viết pipeline kỳ vọng.

Thực hành nên áp dụng:

- Dùng inputs để truyền tham số pipeline có hợp đồng rõ ràng.
- Hạn chế role được phép truyền pipeline variables hoặc vô hiệu hóa khi không cần.
- Không cho phép người không tin cậy ghi đè biến dùng cho xác thực ref, môi trường hoặc project.
- Đặt tên biến ứng dụng có namespace riêng, ví dụ `APP_DEPLOY_ENV`, thay vì tái sử dụng tên biến hệ thống.
- Không dùng biến từ API/trigger làm đường dẫn script hoặc tên executable.
- Xác nhận giá trị quan trọng ngay trong job trước khi chạy.

Ví dụ kiểm tra biến runtime:

~~~bash
: "${APP_DEPLOY_ENV:?APP_DEPLOY_ENV is required}"

case "$APP_DEPLOY_ENV" in
  staging|production) ;;
  *)
    echo "Invalid deployment environment" >&2
    exit 1
    ;;
esac
~~~

Nếu pipeline chỉ nhận inputs, cấu hình project để hạn chế hoặc tắt pipeline variables theo chính sách của nhóm. Không cho rằng masked variable sẽ tự ngăn được script độc hại.

## 13. Kiểm soát dữ liệu từ merge request và fork

Merge request có thể đến từ branch do contributor bên ngoài tạo. Họ có thể sửa không chỉ source code mà cả `.gitlab-ci.yml`, script build, Dockerfile và file include.

Nếu chạy pipeline của fork trong project cha, mã CI không tin cậy có thể cố đọc hoặc gửi secrets ra ngoài. GitLab cảnh báo masked variables không bảo vệ được trước script độc hại; script có thể gửi secret tới server khác mà không cần in secret vào log.

Trước khi chạy pipeline trong project cha hoặc merge thay đổi CI từ fork:

- Review `.gitlab-ci.yml` và mọi file include được thêm/sửa.
- Kiểm tra script, Dockerfile, Makefile và package lifecycle scripts.
- Không cấp production secrets cho job chạy code không tin cậy.
- Dùng Runner riêng, quyền tối thiểu và không mount credential dùng chung.
- Không dùng privileged Runner hoặc Docker socket cho pipeline fork nếu không cần thiết.
- Chỉ đưa deploy job vào pipeline trên protected branch/tag.
- Dùng protected environments và approval cho production.

Ví dụ job kiểm tra cho merge request:

~~~yaml
untrusted_mr_checks:
  stage: test
  tags:
    - untrusted-docker
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  variables:
    GIT_STRATEGY: fetch
  script:
    - ./scripts/lint.sh
    - ./scripts/unit-test.sh
~~~

Runner tag `untrusted-docker` phải được cấu hình riêng với quyền hạn thấp, không chứa production credentials. Tag trong YAML không tự bảo đảm an toàn nếu mọi người có thể sửa cấu hình Runner hoặc dùng runner khác; quản trị Runner là một phần của trust boundary.

## 14. Tách job kiểm thử và job triển khai có quyền cao

Không nên để mọi job đều có cùng quyền truy cập. Job lint hoặc unit test thường không cần credential production. Job deploy production mới cần quyền ghi vào môi trường đích.

Có thể tách:

~~~yaml
stages:
  - validate
  - test
  - deploy

lint:
  stage: validate
  script:
    - ./scripts/lint.sh

unit_tests:
  stage: test
  script:
    - ./scripts/test.sh

deploy_staging:
  stage: deploy
  environment:
    name: staging
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
      when: manual
  script:
    - ./scripts/deploy.sh staging

deploy_production:
  stage: deploy
  environment:
    name: production
  rules:
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'
      when: manual
    - when: never
  script:
    - ./scripts/deploy.sh production
  allow_failure: false
~~~

Kết hợp với protected environment, protected variables hoặc external secrets manager để chỉ job được phép mới lấy credential. Job kiểm thử trên merge request không nên có đường đi tới production secret.

## 15. Xử lý đầu vào từ file, artifact và hệ thống bên ngoài

Dữ liệu không tin cậy không chỉ đến từ biến. Một job có thể tải JSON, YAML, manifest hoặc artifact do người dùng kiểm soát. Nếu script lấy một trường trong file rồi ghép vào lệnh, rủi ro tương tự vẫn tồn tại.

Ví dụ không an toàn:

~~~bash
TARGET="$(jq -r '.target' request.json)"
eval "deploy-tool --target $TARGET"
~~~

Cách tốt hơn:

~~~bash
TARGET="$(jq -er '.target' request.json)"

case "$TARGET" in
  staging|production) ;;
  *)
    echo "Unsupported target" >&2
    exit 1
    ;;
esac

deploy-tool --target "$TARGET"
~~~

Các điểm cần kiểm tra:

- JSON/YAML parse thành công và trường bắt buộc tồn tại.
- Giá trị có đúng kiểu và nằm trong allowlist.
- Chuỗi có giới hạn độ dài hợp lý.
- Đường dẫn được canonicalize trước khi đọc/ghi.
- URL được xác thực host/scheme nếu script gọi mạng.
- File không được source hoặc execute chỉ vì nó đến từ artifact.
- Job downstream không tin artifact/dotenv từ job chạy trên mã nguồn không tin cậy.

Dotenv report có thể đưa giá trị từ job trước vào environment của job sau. Hãy xem giá trị dotenv là dữ liệu đầu vào, không phải lệnh hay cấu hình đáng tin mặc định.

## 16. Truyền dữ liệu sang script riêng bằng positional arguments

Để dễ review và kiểm thử, nên đặt logic trong script riêng và truyền dữ liệu qua positional arguments:

~~~yaml
deploy:
  script:
    - ./scripts/deploy.sh "$CI_COMMIT_REF_NAME" "$APP_DEPLOY_ENV"
~~~

Trong `scripts/deploy.sh`:

~~~bash
#!/usr/bin/env bash
set -euo pipefail

REF_NAME="${1:?ref name is required}"
DEPLOY_ENV="${2:?deployment environment is required}"

case "$DEPLOY_ENV" in
  staging|production) ;;
  *)
    printf 'Unsupported environment: %s\n' "$DEPLOY_ENV" >&2
    exit 1
    ;;
esac

case "$REF_NAME" in
  main|release/*) ;;
  *)
    printf 'Ref is not allowed: %s\n' "$REF_NAME" >&2
    exit 1
    ;;
esac

exec ./deploy-tool --ref "$REF_NAME" --environment "$DEPLOY_ENV"
~~~

Script riêng giúp tách logic xác thực khỏi YAML, nhưng không tự làm đầu vào an toàn. Vẫn phải quote, validate và kiểm soát quyền trước khi thực thi.

## 17. Dùng API không gọi shell khi có thể

Nếu ngôn ngữ lập trình cung cấp API tạo process với danh sách đối số, hãy dùng API đó thay cho việc tạo chuỗi shell.

Ví dụ Python:

~~~python
import subprocess
import sys

allowed_envs = {"staging", "production"}

environment = sys.argv[1]
ref_name = sys.argv[2]

if environment not in allowed_envs:
    raise SystemExit("Unsupported environment")

subprocess.run(
    [
        "./deploy-tool",
        "--environment",
        environment,
        "--ref",
        ref_name,
    ],
    check=True,
    shell=False,
)
~~~

Với `shell=False`, Python truyền executable và từng đối số riêng cho process; chuỗi ref không được phân tích thành cú pháp shell. Vẫn cần validate giá trị theo nghiệp vụ và hiểu cú pháp option của `deploy-tool`.

Tương tự, Java có thể dùng `ProcessBuilder(List<String>)`. Tránh `Runtime.exec(String)` hoặc API khởi chạy shell với chuỗi được ghép từ dữ liệu ngoài.

## 18. Cẩn thận với YAML và biểu thức rules

YAML có quy tắc riêng. Dòng script chứa dấu hai chấm hoặc ký tự đặc biệt có thể bị parser hiểu nhầm nếu không quote đúng.

Ví dụ:

~~~yaml
print_status:
  script:
    - 'printf "Status: %s\\n" "$STATUS"'
~~~

Dấu nháy đơn bên ngoài là cú pháp YAML; dấu nháy kép bên trong là cú pháp shell. Cả hai lớp phải được đóng đúng.

Trong `rules:if`, biểu thức được GitLab đánh giá, không phải shell. Dùng cú pháp biến GitLab và quote literal:

~~~yaml
deploy:
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH && $CI_COMMIT_REF_PROTECTED == "true"'
  script:
    - ./scripts/deploy.sh
~~~

Không đưa dữ liệu bên ngoài vào chuỗi biểu thức `rules:if` bằng cách nối chuỗi động. Dùng so sánh với predefined variables hoặc input có validation theo cú pháp GitLab.

Sau khi sửa YAML, dùng CI Lint hoặc Pipeline Editor để kiểm tra cấu hình. CI Lint xác nhận cú pháp và cấu trúc; nó không chứng minh script không có command injection. Cần review code và kiểm thử hành vi với dữ liệu đầu vào biên.

## 19. Kiểm tra bằng test case đầu vào độc hại

Có thể kiểm tra script bằng các giá trị thử nghiệm không gây tác động:

| Đầu vào | Mục đích kiểm tra |
| --- | --- |
| `feature/demo; printf INJECTED` | Dấu phân tách lệnh không được thực thi |
| `value with spaces` | Giữ nguyên một đối số |
| `--help` | Không bị chương trình đích hiểu nhầm là option ngoài ý muốn |
| `$(printf INJECTED)` | Command substitution không được thực thi từ dữ liệu |
| `value'"; printf INJECTED; #` | Dấu nháy không thoát khỏi ngữ cảnh dữ liệu |
| Chuỗi rất dài | Giới hạn độ dài và xử lý lỗi |
| Giá trị ngoài allowlist | Script phải từ chối trước khi chạy lệnh |

Ví dụ kiểm thử script:

~~~bash
#!/usr/bin/env bash
set -euo pipefail

for value in \
  'feature/demo; printf INJECTED' \
  'value with spaces' \
  '--help' \
  '$(printf INJECTED)' \
  'value'\''"; printf INJECTED; #'
do
  printf 'Testing input: %s\n' "$value"
  ./scripts/validate-ref.sh "$value"
done
~~~

Kiểm tra log không xuất hiện dòng `INJECTED` ngoài phần dữ liệu được in. Với test có chủ đích thử chuỗi command substitution, dùng môi trường sandbox và script không có credential.

Không dùng test injection để chạy payload phá hoại hoặc truy cập hệ thống ngoài phạm vi thử nghiệm.

## 20. Checklist bảo vệ pipeline khỏi command injection

- [ ] Xác định tất cả nguồn đầu vào bên ngoài: branch, tag, MR, UI, API, trigger, schedule, artifact.
- [ ] Xem mọi giá trị bên ngoài là dữ liệu không tin cậy cho đến khi validate.
- [ ] Không dùng `eval`, `sh -c` hoặc `bash -c` với dữ liệu động.
- [ ] Không ghép command thành chuỗi trong biến.
- [ ] Quote biến trong shell để giữ một đối số.
- [ ] Dùng Bash arrays hoặc process API với danh sách đối số khi cần cấu trúc động.
- [ ] Dùng allowlist cho môi trường, task, executable và tên ref có quyền triển khai.
- [ ] Dùng `--` khi chương trình đích hỗ trợ để kết thúc option parsing.
- [ ] Dùng `spec:inputs` với type, options, regex và default phù hợp.
- [ ] Không coi `posix_escape` là biện pháp bảo mật cho input không tin cậy.
- [ ] Hạn chế pipeline variables và không để người không tin cậy ghi đè biến hệ thống quan trọng.
- [ ] Review CI config, include, script và Dockerfile trong merge request từ fork.
- [ ] Không cấp production secrets cho job chạy code không tin cậy.
- [ ] Dùng protected refs, protected environments và Runner có quyền tối thiểu.
- [ ] Không source hoặc execute file tải về/artifact chỉ vì nó parse được.
- [ ] Validate path, URL, version và tên file theo đúng ngữ cảnh sử dụng.
- [ ] Dùng CI Lint và kiểm thử với dữ liệu chứa ký tự đặc biệt.
- [ ] Kiểm tra log, artifact và dotenv để bảo đảm không làm lộ secrets.

## 21. Tài liệu tham khảo

- [GitLab Pipeline Security](https://docs.gitlab.com/ci/pipeline_security/) — bảo vệ pipeline, CI/CD variables, inputs, shell scripts, dependencies và trust boundary.
- [GitLab CI/CD Inputs](https://docs.gitlab.com/ci/inputs/) — khai báo input có type, options, regex và default; cảnh báo về `posix_escape`.
- [GitLab CI/CD Variables](https://docs.gitlab.com/ci/variables/) — variable precedence, pipeline variable restrictions, masked/protected variables và rủi ro từ CI configuration.
- [Use CI/CD variables in job scripts](https://docs.gitlab.com/ci/variables/job_scripts/) — sử dụng và quote biến trong script.
- [GitLab Scripts and Job Logs](https://docs.gitlab.com/ci/yaml/script/) — cú pháp script, ký tự đặc biệt và YAML quoting.
- [OWASP OS Command Injection Defense Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OS_Command_Injection_Defense_Cheat_Sheet.html) — parameterization, allowlist validation và giảm quyền thực thi.
- [OWASP Injection Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Injection_Prevention_Cheat_Sheet.html) — ưu tiên API an toàn, validate dữ liệu và escape theo đúng ngữ cảnh.

