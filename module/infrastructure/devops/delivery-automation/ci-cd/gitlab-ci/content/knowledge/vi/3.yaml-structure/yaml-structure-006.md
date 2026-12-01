# Phân biệt giá trị YAML với biểu thức được shell diễn giải

Bài học thuộc chương **Cấu trúc YAML** của module **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI**. Module hướng dẫn thiết kế pipeline GitLab CI/CD bằng **.gitlab-ci.yml**, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai; đồng thời thực hành quản lý artifact, cache, secrets, merge request và môi trường phát hành. Khi viết cấu hình, một nguồn lỗi phổ biến là nhầm lẫn giữa cú pháp YAML, biểu thức mà GitLab đánh giá và lệnh mà shell thực thi. Ba lớp này xử lý nội dung ở những thời điểm khác nhau, vì vậy cùng một ký tự có thể mang ý nghĩa khác nhau tùy vị trí.

Sau bài học, bạn có thể:

- Giải thích YAML phân tích một giá trị như thế nào và khi nào giá trị trở thành chuỗi.
- Phân biệt dấu nháy của YAML với dấu nháy được shell sử dụng.
- Nhận diện nơi GitLab đánh giá biểu thức rules:if và nơi shell mở rộng biến.
- Viết script nhiều dòng, biến môi trường và chuỗi có ký tự đặc biệt an toàn.
- Chẩn đoán lỗi do YAML parse sai, GitLab hiểu sai cấu hình hoặc shell thực thi lệnh sai.

## 1. Ba lớp xử lý trong một pipeline

Một file .gitlab-ci.yml không được thực thi như một file shell. Nội dung của file đi qua nhiều bước:

1. **YAML parser đọc cú pháp và tạo dữ liệu:** parser nhận diện mapping, sequence, scalar, kiểu dữ liệu, dấu nháy và block scalar. Ở bước này, YAML không chạy lệnh echo, không đọc biến môi trường và không thực hiện $(date).
2. **GitLab đọc và đánh giá cấu hình CI/CD:** GitLab kiểm tra cấu trúc, xác định job, stage, điều kiện rules, quan hệ phụ thuộc và các trường có hỗ trợ mở rộng biến. Biểu thức rules:if được GitLab đánh giá bằng ngôn ngữ biểu thức của GitLab.
3. **Runner thực thi job:** runner chuẩn bị môi trường, tạo script từ các lệnh của job và chạy bằng shell được cấu hình. Trong phần script, shell mới xử lý biến môi trường, dấu nháy shell, command substitution, pipe và chuyển hướng.

~~~mermaid
flowchart TD
    A[File .gitlab-ci.yml] --> B[YAML parser]
    B --> C[Dữ liệu cấu hình: chuỗi, số, boolean, mapping, sequence]
    C --> D[GitLab kiểm tra và tạo pipeline]
    D --> E[GitLab đánh giá rules:if và luồng phụ thuộc]
    E --> F[Runner nhận job]
    F --> G[Shell thực thi script]
    G --> H[Biến môi trường, command substitution, pipe, lệnh]
~~~

Điểm cần nhớ là dấu $ không tự động có nghĩa “hãy thay biến” ở mọi nơi. YAML giữ nó như một ký tự trong scalar. GitLab chỉ mở rộng hoặc đánh giá biến tại những trường và thời điểm được hỗ trợ. Shell xử lý biến theo cú pháp shell khi thực thi script.

| Lớp | Ví dụ | Ai xử lý? |
|---|---|---|
| Giá trị YAML | "release", false, block scalar (ký hiệu \|) | YAML parser |
| Biểu thức điều kiện | $CI_COMMIT_BRANCH == "main" trong rules:if | GitLab expression evaluator |
| Biến trong lệnh | "$CI_COMMIT_BRANCH" trong script | Shell khi chạy job |
| Thay thế kết quả lệnh | $(date -u +%Y-%m-%d) trong script | Shell khi chạy job |

## 2. YAML phân tích giá trị, không chạy lệnh

YAML là định dạng biểu diễn dữ liệu. Các giá trị không đặt trong dấu nháy có thể được parser nhận diện thành kiểu dữ liệu thay vì chuỗi. Những kiểu thường gặp gồm:

| Cách viết YAML | Kiểu hoặc ý nghĩa thường được parser nhận diện | Lưu ý trong .gitlab-ci.yml |
|---|---|---|
| name: build | Chuỗi | Thường phù hợp cho tên job hoặc stage. |
| enabled: true | Boolean | Đây là giá trị boolean, không phải chuỗi "true". |
| retries: 3 | Số nguyên | Không phải chuỗi "3". |
| ratio: 1.5 | Số thực | Có thể làm mất cách biểu diễn ban đầu nếu cần giữ chính xác như văn bản. |
| value: null hoặc value: ~ | Null | Không phải chuỗi "null" hoặc chuỗi rỗng. |
| value: "false" | Chuỗi | Phù hợp khi cần truyền chữ false cho biến môi trường. |

Trong GitLab CI/CD, nhiều giá trị như tên biến môi trường, phiên bản, mã phát hành và cờ cấu hình cần được truyền dưới dạng chuỗi. Hãy đặt chúng trong dấu nháy để tránh YAML diễn giải thành boolean, số hoặc null.

Ví dụ:

~~~yaml
variables:
  DEPLOY_ENABLED: "false"
  APP_VERSION: "1.10"
  RETRY_COUNT: "3"
  RELEASE_CHANNEL: "on"
~~~

Các giá trị trên đều là chuỗi. Nếu viết DEPLOY_ENABLED: false, YAML sẽ tạo boolean false; nếu viết APP_VERSION: 1.10, parser có thể tạo số thực và làm mất cách viết hai chữ số thập phân ở cuối. Các từ như yes, no, on, off cũng có thể bị diễn giải thành boolean trong các môi trường dùng quy tắc YAML 1.1. Cách an toàn là đặt giá trị biến cần giữ nguyên văn bản trong dấu nháy.

### Dấu nháy YAML và các kiểu scalar

YAML có scalar không đặt trong dấu nháy, scalar nháy đơn, scalar nháy kép và block scalar. Mỗi dạng có quy tắc riêng:

- **Không đặt dấu nháy:** gọn, nhưng một số từ và ký tự có ý nghĩa cú pháp. Ví dụ # có thể bắt đầu comment khi đứng ở vị trí phù hợp; dấu : theo sau bởi khoảng trắng có thể tạo ranh giới mapping.
- **Nháy đơn ('...'):** giữ nguyên nội dung bên trong, không xử lý escape kiểu \n. Muốn ghi một dấu nháy đơn trong scalar thì viết hai dấu liên tiếp ('').
- **Nháy kép ("..."):** hỗ trợ escape của YAML như \n, \t, \\, và \". Dấu $ vẫn chỉ là ký tự thông thường; YAML không mở rộng biến shell.
- **Block literal (|):** giữ các dòng xuống hàng, phù hợp với script nhiều dòng.
- **Block folded (>):** thường gộp các dòng liên tiếp thành khoảng trắng. Có thể hữu ích cho văn bản dài, nhưng cần cẩn thận vì việc gộp dòng có thể thay đổi cách shell hiểu lệnh.

Ví dụ dưới đây cho thấy YAML nháy kép biến \n thành một ký tự xuống dòng trong giá trị:

~~~yaml
variables:
  MESSAGE: "first line\nsecond line"
~~~

Nếu muốn giữ nguyên hai ký tự gạch chéo ngược và n trong giá trị, cần escape dấu gạch chéo ngược hoặc dùng nháy đơn:

~~~yaml
variables:
  FORMAT: '%s\n'
~~~

Trong ví dụ này, FORMAT chứa dấu gạch chéo ngược theo đúng cách viết. Lệnh printf diễn giải chuỗi định dạng khi giá trị được truyền vào.

## 3. Dấu nháy YAML không phải dấu nháy shell

Đây là điểm dễ gây nhầm nhất. Dấu nháy bao quanh scalar chỉ giúp YAML xác định ranh giới và cách phân tích giá trị. Sau khi parser hoàn tất, dấu nháy YAML bên ngoài bị loại bỏ. Runner nhận phần nội dung scalar để tạo script.

Ví dụ:

~~~yaml
script:
  - 'printf "%s\n" "$CI_COMMIT_BRANCH"'
~~~

YAML nháy đơn bao quanh toàn bộ scalar. Giá trị sau khi parse là:

~~~sh
printf "%s\n" "$CI_COMMIT_BRANCH"
~~~

Shell thấy dấu nháy kép quanh $CI_COMMIT_BRANCH, vì vậy shell mở rộng biến và truyền giá trị của biến cho printf. Dấu nháy đơn YAML bên ngoài không ngăn shell mở rộng biến.

Muốn shell in nguyên văn $CI_COMMIT_BRANCH mà không mở rộng biến, hãy để dấu nháy đơn của shell xuất hiện trong nội dung scalar:

~~~yaml
script:
  - |
    printf '%s\n' '$CI_COMMIT_BRANCH'
~~~

Trong trường hợp này, YAML block scalar giữ nguyên dòng lệnh. Shell nhìn thấy dấu nháy đơn quanh $CI_COMMIT_BRANCH, nên in đúng chuỗi ký tự đó.

So sánh ba trường hợp:

| Nội dung scalar sau khi YAML parse | Cách shell hiểu | Kết quả |
|---|---|---|
| printf '%s\n' "$CI_COMMIT_BRANCH" | Dấu nháy kép của shell cho phép mở rộng biến. | In giá trị branch. |
| printf '%s\n' '$CI_COMMIT_BRANCH' | Dấu nháy đơn của shell giữ nguyên nội dung. | In chữ $CI_COMMIT_BRANCH. |
| printf '%s\n' $CI_COMMIT_BRANCH | Shell mở rộng biến, sau đó có thể tách từ và mở rộng wildcard. | Có thể tạo nhiều đối số ngoài dự kiến nếu giá trị chứa khoảng trắng hoặc ký tự wildcard. |

Khi truyền biến vào lệnh, thường nên dùng dấu nháy kép của shell, ví dụ "$CI_COMMIT_BRANCH", để giữ giá trị trong một đối số và tránh word splitting hoặc pathname expansion. Đây là quy tắc của shell, độc lập với việc scalar được viết bằng nháy đơn hay nháy kép của YAML.

## 4. Biến trong script được shell mở rộng khi job chạy

Các biến CI/CD được GitLab cung cấp cho job thường xuất hiện dưới dạng biến môi trường. Trong lệnh script, shell có thể đọc chúng bằng $VARIABLE.

~~~yaml
variables:
  BUILD_MODE: "release"

build_app:
  stage: build
  script:
    - printf 'Commit: %s\n' "$CI_COMMIT_SHA"
    - printf 'Mode: %s\n' "$BUILD_MODE"
    - ./build.sh --mode "$BUILD_MODE"
~~~

YAML chỉ lưu ba lệnh thành các chuỗi trong danh sách script. Khi runner thực thi, shell thay $CI_COMMIT_SHA và $BUILD_MODE bằng giá trị môi trường tương ứng. YAML parser không biết CI_COMMIT_SHA là biến CI/CD và cũng không chạy build.sh.

### Command substitution cũng thuộc về shell

Shell hỗ trợ $(...) để chạy một lệnh và thay biểu thức bằng đầu ra của lệnh đó. Ví dụ:

~~~yaml
show_build_time:
  script:
    - BUILD_TIME="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
    - printf 'Build time: %s\n' "$BUILD_TIME"
~~~

Khi job chạy, shell thực thi date, lấy kết quả rồi gán cho BUILD_TIME. YAML chỉ giữ nguyên văn biểu thức $(date -u +%Y-%m-%dT%H:%M:%SZ) trong chuỗi lệnh. Nếu đặt cùng cú pháp trong một trường chỉ nhận giá trị cấu hình hoặc trong rules:if, nó không tự trở thành lệnh shell.

### Viết script nhiều dòng bằng block scalar

Khi lệnh có dấu :, #, dấu nháy hoặc nhiều dòng, block scalar thường dễ đọc và ít lỗi escape hơn:

~~~yaml
deploy_staging:
  stage: deploy
  script:
    - |
      set -eu
      printf 'Deploying commit %s\n' "$CI_COMMIT_SHA"
      if [ "$CI_COMMIT_BRANCH" = "develop" ]; then
        ./deploy.sh staging
      else
        echo 'This job is intended for the develop branch'
        exit 1
      fi
~~~

Ký hiệu | giữ các dòng script. YAML |- loại bỏ dòng xuống hàng cuối của block; |+ giữ lại các dòng cuối. Với script, | là lựa chọn dễ dự đoán. Ký hiệu > gộp các dòng văn bản thông thường thành khoảng trắng, nên có thể làm thay đổi cấu trúc lệnh nếu dùng cho shell script nhiều dòng.

Shell thực tế phụ thuộc cấu hình runner và executor. Ví dụ, runner có thể dùng Bash, sh hoặc PowerShell. Các ví dụ trong bài dùng cú pháp POSIX shell; nếu job chạy bằng PowerShell, cú pháp biến, dấu nháy, điều kiện và command substitution sẽ khác.

## 5. rules:if là biểu thức của GitLab, không phải lệnh shell

GitLab đánh giá rules:if khi quyết định job có được đưa vào pipeline và khi nào job được chạy. Giá trị của if là một biểu thức theo cú pháp GitLab. Nó có thể tham chiếu biến CI/CD và so sánh giá trị, nhưng không chạy lệnh hệ điều hành.

~~~yaml
deploy_production:
  stage: deploy
  script:
    - ./deploy.sh production
  rules:
    - if: '$CI_COMMIT_BRANCH == "main"'
      when: manual
    - when: never
~~~

YAML parse scalar if thành chuỗi $CI_COMMIT_BRANCH == "main". GitLab expression evaluator đọc chuỗi đó và so sánh biến CI_COMMIT_BRANCH với main. Runner chỉ thực thi script nếu job được đưa vào pipeline và được kích hoạt theo điều kiện tương ứng.

Trong rules:if:

- Dùng cú pháp biểu thức của GitLab, chẳng hạn ==, !=, &&, ||, =~ và !~ theo ngữ cảnh được hỗ trợ.
- Dùng dấu nháy để biểu diễn chuỗi theo cú pháp biểu thức và để YAML phân tích scalar rõ ràng.
- Không dùng cú pháp shell như $(git branch), ;, pipe hoặc if [ ... ] với kỳ vọng GitLab sẽ chạy chúng.

Ví dụ điều kiện theo nguồn pipeline:

~~~yaml
run_for_merge_request:
  script:
    - echo "Validating merge request"
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
~~~

Ở đây, dấu nháy đơn ngoài cùng là dấu nháy YAML. Dấu nháy kép quanh merge_request_event là một phần của biểu thức GitLab sau khi YAML parse. Không có shell nào chạy biểu thức này.

Nếu cần kiểm tra một điều kiện bằng lệnh shell trong lúc job chạy, hãy đặt nó trong script:

~~~yaml
check_branch_in_job:
  script:
    - |
      if [ "$CI_COMMIT_BRANCH" = "main" ]; then
        echo 'Main branch'
      else
        echo 'Other branch'
      fi
~~~

Hai ví dụ có vẻ tương tự nhưng chạy ở hai thời điểm khác nhau: rules:if quyết định job trước khi runner thực thi; if trong script được shell đánh giá khi job đang chạy.

## 6. Những lỗi thường gặp khi trộn lẫn các lớp

| Cách viết hoặc dấu hiệu | Vì sao có vấn đề? | Cách sửa |
|---|---|---|
| variables: DEPLOY: false | YAML tạo boolean, trong khi biến môi trường thường cần chuỗi. | Viết DEPLOY: "false". |
| variables: VERSION: 1.10 | YAML có thể nhận diện số thực, làm mất định dạng văn bản mong muốn. | Viết VERSION: "1.10". |
| Dùng YAML nháy đơn quanh "$TOKEN" rồi nghĩ biến sẽ không mở rộng. | Dấu nháy YAML bị loại bỏ trước khi shell chạy; shell vẫn thấy dấu nháy kép và mở rộng biến. | Dùng nháy đơn của shell trong nội dung scalar nếu cần giữ nguyên chữ $TOKEN. |
| Đặt $(date) trong variables: và mong lệnh được chạy. | YAML và trường cấu hình biến không phải shell. | Tính giá trị trong script, rồi gán cho biến shell trong job. |
| Đặt if [ "$BRANCH" = "main" ] trong rules:if. | rules:if dùng biểu thức của GitLab, không dùng cú pháp điều kiện shell. | Dùng $CI_COMMIT_BRANCH == "main" trong rules:if, hoặc chuyển kiểm tra vào script. |
| Viết scalar không nháy có : hoặc comment # ngoài vị trí chuỗi. | YAML có thể hiểu ký tự đó là cú pháp mapping hoặc comment. | Dùng nháy hoặc block scalar \|. |
| Dùng > cho script nhiều dòng và thấy lệnh bị gộp. | Folded scalar chuyển các xuống dòng thông thường thành khoảng trắng. | Dùng \| để giữ cấu trúc dòng lệnh. |
| Viết echo $VALUE với giá trị có khoảng trắng hoặc wildcard. | Shell có thể tách một giá trị thành nhiều đối số hoặc mở rộng tên tệp. | Dùng printf '%s\n' "$VALUE" hoặc trích dẫn biến theo đúng mục đích. |

### Ví dụ chẩn đoán một lỗi parse

Giả sử cấu hình có dòng:

~~~yaml
script:
  - echo Build: $CI_COMMIT_SHA # release
~~~

Scalar không đặt trong dấu nháy có dấu : theo sau bởi khoảng trắng, vì vậy YAML có thể diễn giải phần này như cú pháp mapping thay vì một lệnh shell hoàn chỉnh. Dấu # cũng có thể bắt đầu comment. Cách sửa rõ ràng là dùng block scalar:

~~~yaml
script:
  - |
    echo "Build: $CI_COMMIT_SHA # release"
~~~

Sau khi YAML parse, runner nhận một chuỗi lệnh. Shell sẽ mở rộng $CI_COMMIT_SHA; dấu # nằm trong dấu nháy kép của shell nên được giữ như nội dung chuỗi.

## 7. Cách kiểm tra một giá trị qua từng lớp

Khi cấu hình hoạt động khác dự kiến, đừng chỉ nhìn dòng YAML ban đầu. Hãy lần lượt xác định dữ liệu mà từng lớp nhận được:

1. **Kiểm tra cú pháp YAML:** xác nhận thụt lề, dấu :, comment, dấu nháy, kiểu scalar và block scalar. Một lỗi parse khiến GitLab không thể tạo cấu hình hợp lệ.
2. **Kiểm tra ý nghĩa cấu hình GitLab:** xem field có đúng kiểu mà GitLab yêu cầu không; rules:if có biểu thức hợp lệ không; job có được đưa vào pipeline không; biến có được hỗ trợ mở rộng trong field đó không.
3. **Kiểm tra nội dung lệnh shell:** xác định chính xác scalar sau khi YAML parse sẽ trở thành lệnh nào. Chú ý dấu nháy shell còn lại, $VARIABLE và $(command).
4. **Kiểm tra môi trường runner:** xác nhận shell, executor, biến môi trường và quyền truy cập phù hợp. Một lệnh hợp lệ với Bash có thể không hợp lệ với PowerShell.
5. **Đọc job log:** xác định lệnh nào đã chạy, giá trị đầu ra nào được in, mã thoát là bao nhiêu và lỗi phát sinh ở bước nào. Không in token hoặc bí mật để debug.

Trong job log, GitLab có thể hiển thị lệnh sau một số bước chuẩn bị. Tuy nhiên, log không phải lúc nào cũng cho thấy toàn bộ cách parser hoặc GitLab đã diễn giải cấu hình. Nếu cấu hình không parse được, kiểm tra kết quả CI Lint hoặc thông báo lỗi cấu hình trước khi điều tra shell.

## 8. Thực hành tổng hợp

Xét cấu hình sau:

~~~yaml
variables:
  DEPLOY_ENABLED: "true"
  RELEASE_LABEL: "candidate-1.10"

publish_candidate:
  stage: deploy
  rules:
    - if: '$CI_COMMIT_BRANCH == "main"'
      when: manual
    - when: never
  script:
    - |
      printf 'Release: %s\n' "$RELEASE_LABEL"
      if [ "$DEPLOY_ENABLED" = "true" ]; then
        BUILD_DATE="$(date -u +%Y-%m-%d)"
        printf 'Build date: %s\n' "$BUILD_DATE"
        ./publish.sh --label "$RELEASE_LABEL" --date "$BUILD_DATE"
      else
        echo 'Publishing is disabled'
        exit 1
      fi
~~~

Đọc cấu hình theo đúng thứ tự:

- **YAML parser:** nhận DEPLOY_ENABLED và RELEASE_LABEL là chuỗi; tạo job publish_candidate; lưu rules và script theo cấu trúc YAML.
- **GitLab:** đánh giá $CI_COMMIT_BRANCH == "main". Job chỉ được thêm vào pipeline khi điều kiện khớp, và ở trạng thái chờ thao tác thủ công theo when: manual. Nhánh when: never là quy tắc dự phòng.
- **Runner và shell:** khi job được chạy, shell mở rộng $RELEASE_LABEL và $DEPLOY_ENABLED; thực thi if; chạy date qua command substitution; gán kết quả cho BUILD_DATE rồi gọi publish.sh.

Nếu thay DEPLOY_ENABLED: "true" bằng DEPLOY_ENABLED: true, YAML có thể tạo boolean thay vì chuỗi. Nếu chuyển biểu thức điều kiện shell vào rules:if, GitLab không thực thi nó như shell. Nếu đặt dấu nháy YAML đơn quanh toàn bộ lệnh, điều đó vẫn không ngăn shell mở rộng $RELEASE_LABEL khi nội dung lệnh có dấu nháy kép của shell.

## 9. Tự kiểm tra

**Tình huống 1:** Trong script, bạn viết - 'echo "$CI_COMMIT_BRANCH"'. Dấu nháy đơn bên ngoài có ngăn shell mở rộng biến không?

Đáp án: không. Dấu nháy đơn bên ngoài là dấu nháy YAML và bị loại bỏ sau khi parse. Shell nhận echo "$CI_COMMIT_BRANCH", trong đó dấu nháy kép của shell cho phép mở rộng biến.

**Tình huống 2:** Bạn cần giữ nguyên chữ $CI_COMMIT_BRANCH khi in ra log. Nên viết thế nào?

Đáp án: đặt biến trong dấu nháy đơn của shell, ví dụ:

~~~yaml
script:
  - |
    printf '%s\n' '$CI_COMMIT_BRANCH'
~~~

**Tình huống 3:** rules:if có thể dùng $(git branch --show-current) để lấy nhánh không?

Đáp án: không. rules:if được GitLab đánh giá bằng ngôn ngữ biểu thức của GitLab, trước khi shell chạy. Hãy dùng biến CI/CD phù hợp như $CI_COMMIT_BRANCH trong biểu thức.

**Tình huống 4:** Vì sao nên viết APP_VERSION: "1.10" thay vì APP_VERSION: 1.10?

Đáp án: phiên bản là dữ liệu văn bản. Không đặt dấu nháy có thể khiến YAML phân tích thành số thực và thay đổi cách biểu diễn. Dấu nháy giữ giá trị thành chuỗi.

**Tình huống 5:** Khi cần viết script gồm nhiều dòng, nên ưu tiên | hay >?

Đáp án: thường ưu tiên | vì giữ nguyên xuống dòng và cấu trúc lệnh. > gộp các dòng thông thường thành khoảng trắng, phù hợp hơn với văn bản hoặc nội dung cần gấp dòng.

Khi xác định rõ YAML đang lưu dữ liệu gì, GitLab đánh giá biểu thức nào và shell thực thi lệnh ra sao, bạn có thể viết .gitlab-ci.yml dễ đọc hơn và tìm đúng lớp gây lỗi. Cách phân biệt này đặc biệt hữu ích khi xử lý biến CI/CD, điều kiện rules, chuỗi có ký tự đặc biệt và script triển khai nhiều bước.
