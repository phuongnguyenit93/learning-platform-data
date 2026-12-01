# Thụt dòng, danh sách, chuỗi và ký tự đặc biệt trong YAML

File `.gitlab-ci.yml` mô tả pipeline bằng YAML. YAML dùng khoảng trắng và cấu trúc dữ liệu để biểu diễn các stage, job, biến, lệnh và điều kiện chạy. Vì vậy, một thay đổi nhỏ về thụt dòng hoặc dấu nháy cũng có thể khiến GitLab hiểu cấu hình theo cách khác hoặc từ chối tạo pipeline.

Bài học thuộc chương **Cấu trúc YAML** của module **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI**. Module hướng dẫn thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`, từ job, stage, rule và runner đến build, kiểm thử, đóng gói, triển khai, quản lý artifact, cache, secrets, merge request và môi trường phát hành. Nắm chắc cú pháp YAML giúp bạn mô tả các bước tự động hóa đó rõ ràng, dễ kiểm tra và an toàn hơn.

## Mục tiêu

Sau bài học, bạn có thể:

- Đọc cấu trúc ánh xạ (mapping), danh sách (sequence) và giá trị đơn (scalar) trong YAML.
- Thụt dòng nhất quán để biểu diễn quan hệ cha-con giữa các khóa và phần tử.
- Chọn cách viết chuỗi không nháy, chuỗi nháy đơn, nháy kép và chuỗi nhiều dòng.
- Xử lý dấu `:`, `#`, dấu ngoặc, ký tự điều khiển và biểu thức biến trong `.gitlab-ci.yml`.
- Nhận biết lỗi cú pháp YAML với lỗi cấu hình GitLab CI và xác minh bằng CI Lint.

## 1. YAML biểu diễn dữ liệu như thế nào?

YAML thường dùng ba kiểu cấu trúc:

- **Mapping** là tập hợp các cặp khóa và giá trị. Mỗi khóa đứng trước dấu hai chấm, sau đó là giá trị.
- **Sequence** là danh sách có thứ tự. Mỗi phần tử bắt đầu bằng dấu gạch ngang và một khoảng trắng.
- **Scalar** là một giá trị đơn, chẳng hạn chuỗi, số, boolean hoặc null.

Ví dụ YAML độc lập:

```yaml
project:
  name: sample-api
  active: true
  maintainers:
    - An
    - Bình
```

Trong ví dụ này, `project` là một mapping lồng nhau. `name` và `active` là các khóa có giá trị scalar. `maintainers` là một sequence gồm hai chuỗi. Dấu `-` tạo phần tử danh sách; các khóa con của `project` được thụt vào sâu hơn cấp `project`.

Trong `.gitlab-ci.yml`, các cấu trúc này xuất hiện liên tục:

```yaml
stages:
  - validate
  - test

variables:
  NODE_ENV: "test"

unit_test:
  stage: test
  script:
    - npm ci
    - npm test
```

`stages` là danh sách tên stage; `variables` là mapping các biến; `unit_test` là mapping mô tả một job. `script` là danh sách lệnh mà runner sẽ thực thi.

## 2. Thụt dòng xác định cấu trúc

YAML dùng thụt dòng để thể hiện phần tử nào thuộc về khóa hoặc phần tử danh sách nào. Hãy dùng dấu cách, thường là hai dấu cách cho mỗi cấp lồng nhau, và giữ nhất quán trong toàn bộ file. Không dùng tab để thụt dòng.

Ví dụ hợp lệ:

```yaml
build_app:
  stage: build
  script:
    - npm ci
    - npm run build
```

`stage` và `script` cùng cấp bên trong job `build_app`. Hai lệnh là các phần tử của danh sách `script`, nên được thụt sâu hơn khóa `script`.

Ví dụ sai do `script` không cùng cấp với `stage`:

```yaml
build_app:
  stage: build
   script:
    - npm run build
```

Khóa `script` có một dấu cách thừa so với `stage`, làm cấu trúc không nhất quán. GitLab có thể báo lỗi phân tích YAML trước khi tạo pipeline.

### Thụt dòng với danh sách chứa mapping

Một phần tử danh sách cũng có thể là một mapping. Trường hợp này thường gặp trong `rules`, `needs`, `services` và một số cấu hình khác.

```yaml
deploy:
  stage: deploy
  rules:
    - if: '$CI_COMMIT_BRANCH == "main"'
      when: manual
    - if: '$CI_COMMIT_TAG'
      when: on_success
```

Mỗi dấu `-` mở đầu một phần tử trong danh sách `rules`. Các khóa `if` và `when` thụt sâu hơn dấu `-`, vì chúng thuộc mapping của phần tử đó. Phần tử thứ hai bắt đầu ở cùng cột với phần tử thứ nhất.

Không nên căn chỉnh bằng mắt một cách tùy tiện. Khi thêm khóa mới, hãy so sánh nó với khóa cùng cấp ở phía trên và xác định rõ nó thuộc mapping hay sequence nào.

## 3. Danh sách và các kiểu lồng nhau trong GitLab CI

Các khóa GitLab CI thường dùng sequence gồm:

| Khóa | Vai trò | Ví dụ |
| --- | --- | --- |
| `stages` | Khai báo thứ tự stage | `- build`, `- test`, `- deploy` |
| `script` | Các lệnh trong job | `- npm ci`, `- npm test` |
| `before_script` | Lệnh chạy trước `script` | `- node --version` |
| `after_script` | Lệnh chạy sau script chính | `- echo "finished"` |
| `tags` | Chọn runner có tag phù hợp | `- linux`, `- docker` |
| `rules` | Danh sách điều kiện quyết định job có được thêm vào pipeline và cách chạy | `- if: ...` |

Ví dụ `rules` gồm nhiều mapping:

```yaml
publish:
  stage: deploy
  script:
    - ./scripts/publish.sh
  rules:
    - if: '$CI_COMMIT_BRANCH == "main"'
      when: manual
    - if: '$CI_COMMIT_TAG'
      when: on_success
    - when: never
```

GitLab xét các rule theo thứ tự từ trên xuống và dùng rule đầu tiên khớp. Trong ví dụ, job có thể được chạy thủ công trên nhánh `main`, chạy tự động khi pipeline gắn tag, và không được thêm vào pipeline nếu không có rule nào trước đó khớp. `when: never` là rule cuối để loại job trong trường hợp còn lại.

Một số khóa nhận scalar thay vì danh sách. Ví dụ `stage` nhận tên một stage, còn `image` nhận tên image. Không thêm dấu `-` trước các giá trị này:

```yaml
test_api:
  stage: test
  image: node:22-alpine
  script:
    - npm test
```

Trong `.gitlab-ci.yml`, một job thường có dạng mapping với các khóa như `stage`, `image`, `tags`, `rules`, `variables` và `script`. GitLab chấp nhận `script` dưới dạng một chuỗi hoặc một danh sách chuỗi; dùng danh sách giúp từng lệnh hiển thị rõ ràng. Cần đối chiếu kiểu dữ liệu mà từng khóa chấp nhận trong tài liệu GitLab CI/CD; YAML hợp lệ chưa chắc đã là cấu hình CI hợp lệ.

## 4. Viết chuỗi và chọn dấu nháy

YAML hỗ trợ chuỗi không nháy, chuỗi nháy đơn và chuỗi nháy kép. Chọn cách viết sao cho giá trị được giữ nguyên như mong muốn.

### Chuỗi không nháy

Chuỗi đơn giản có thể viết trực tiếp:

```yaml
image: node:22-alpine
stage: test
description: Run unit tests
```

Tuy nhiên, một số ký tự có ý nghĩa cú pháp. Nếu giá trị có dấu hai chấm kèm khoảng trắng, dấu `#` có thể mở đầu chú thích, hoặc bắt đầu bằng ký tự đặc biệt, hãy đặt chuỗi trong dấu nháy.

### Chuỗi nháy đơn

Nháy đơn phù hợp khi giá trị cần chứa dấu nháy kép hoặc biểu thức GitLab:

```yaml
variables:
  RELEASE_NOTE: 'Deploy: "candidate" #2'

check_branch:
  rules:
    - if: '$CI_COMMIT_BRANCH == "main"'
```

Các dấu `:` và `#` trong `RELEASE_NOTE` là một phần của chuỗi vì toàn bộ giá trị đã được đặt trong nháy đơn. Trong `if`, dấu nháy đơn bên ngoài thuộc cú pháp YAML; dấu nháy kép bên trong là một phần của biểu thức GitLab.

Nếu cần có dấu nháy đơn bên trong chuỗi nháy đơn, viết thành hai dấu nháy đơn liên tiếp:

```yaml
variables:
  MESSAGE: 'It''s ready to deploy'
```

Giá trị sau khi phân tích là `It's ready to deploy`.

### Chuỗi nháy kép

Nháy kép cho phép dùng các chuỗi escape như `\n`, `\t`, `\"` và `\\`:

```yaml
variables:
  WINDOWS_PATH: "C:\\build\\output"
  TWO_LINES: "first line\nsecond line"
  MESSAGE: "The job says: \"passed\""
```

Trong chuỗi nháy kép, dấu gạch chéo ngược có ý nghĩa escape. Nếu muốn lưu một dấu `\` theo nghĩa đen, thường phải viết thành `\\`. Khi không cần escape, nháy đơn thường dễ đọc hơn.

### Giá trị trông giống số, boolean hoặc null

YAML có thể diễn giải một số giá trị không nháy thành kiểu dữ liệu như số, boolean hoặc null. Một số từ như `true`, `false`, `yes`, `no`, `on`, `off`, `null` hoặc chuỗi chỉ gồm chữ số có thể được diễn giải khác nhau tùy phiên bản YAML và parser.

Trong GitLab CI, giá trị của biến môi trường thường cần là chuỗi. Hãy đặt trong dấu nháy nếu muốn giữ nguyên văn bản:

```yaml
variables:
  FEATURE_ENABLED: "false"
  RELEASE_CHANNEL: "on"
  BUILD_NUMBER: "0012"
  EMPTY_LABEL: "null"
```

Ví dụ, `BUILD_NUMBER: "0012"` giữ số 0 ở đầu. Nếu viết không nháy, parser có thể diễn giải nó thành một giá trị số và làm mất định dạng ban đầu.

## 5. Xử lý ký tự đặc biệt

Một số ký tự được YAML dùng làm dấu phân cách hoặc chỉ thị. Chúng có thể xuất hiện bình thường bên trong chuỗi đã nháy, nhưng cần cẩn thận khi viết giá trị không nháy.

| Ký tự | Ý nghĩa thường gặp trong YAML | Cách viết an toàn |
| --- | --- | --- |
| `:` | Phân cách khóa và giá trị khi theo sau bởi khoảng trắng | Nháy chuỗi có dạng `Deploy: production` |
| `#` | Bắt đầu chú thích khi nằm ngoài chuỗi và ở vị trí phù hợp | Nháy giá trị có dấu `#`, ví dụ `"build #12"` |
| `-` | Mở đầu một phần tử danh sách khi theo sau bởi khoảng trắng | Nháy chuỗi bắt đầu bằng dấu gạch ngang nếu dễ gây nhầm |
| `[ ]`, `{ }` | Cấu trúc danh sách và mapping dạng flow | Nháy nếu chúng là ký tự văn bản |
| `&`, `*` | Khai báo anchor và tham chiếu alias | Nháy nếu muốn lưu dấu này như văn bản |
| `!` | Chỉ thị tag của YAML | Nháy chuỗi bắt đầu bằng dấu `!` |
| `|`, `>` | Mở đầu chuỗi nhiều dòng dạng literal hoặc folded | Dùng đúng cú pháp block scalar hoặc nháy nếu là văn bản |
| `'`, `"` | Dấu phân cách chuỗi | Chọn kiểu nháy phù hợp hoặc escape theo quy tắc |

Ví dụ dễ gây lỗi nếu viết không nháy:

```yaml
variables:
  RELEASE_NOTE: Deploy: production #2
```

Parser có thể hiểu dấu `:` là dấu phân cách cấu trúc và phần sau `#` là chú thích, khiến giá trị không còn như mong muốn hoặc YAML không hợp lệ. Hãy viết:

```yaml
variables:
  RELEASE_NOTE: 'Deploy: production #2'
```

### Dấu nháy trong lệnh `script`

Lệnh shell có thể chứa dấu hai chấm, dấu ngoặc, dấu `#` hoặc dấu nháy. Khi lệnh có ký tự dễ bị YAML hiểu nhầm, hãy nháy toàn bộ scalar của lệnh:

```yaml
script:
  - 'printf "Status: %s\n" "$CI_JOB_STATUS"'
  - 'echo "Build #2 is ready"'
```

Dấu nháy đơn ngoài cùng là cú pháp YAML và được loại bỏ khi YAML được phân tích. Shell nhận lệnh có dấu nháy kép ở bên trong. Những dấu nháy thuộc câu lệnh shell vẫn có tác dụng với shell sau khi GitLab chuyển lệnh cho runner.

Một khác biệt quan trọng: YAML không tự mở rộng biến `$CI_JOB_STATUS`. YAML chỉ lưu nội dung chuỗi. Biến được GitLab cung cấp trong môi trường job và shell mở rộng biến khi thực thi lệnh. Với trường `rules:if`, GitLab đánh giá biểu thức theo cú pháp của GitLab CI.

## 6. Chuỗi nhiều dòng: `|` và `>`

YAML có hai kiểu block scalar thường dùng để biểu diễn văn bản nhiều dòng:

- `|` (literal) giữ các dấu xuống dòng trong nội dung.
- `>` (folded) gộp các dòng văn bản thông thường thành khoảng trắng; dòng trống vẫn tạo ranh giới đoạn.

Trong `script`, dùng `|` khi muốn viết nhiều lệnh shell trên các dòng riêng:

```yaml
verify:
  stage: test
  script:
    - |
      echo "Checking runtime"
      node --version
      npm ci
      npm test
```

Các dòng trong block phải thụt sâu hơn dòng `- |`. Khi phân tích, YAML tạo một scalar chứa các dòng lệnh có ký tự xuống dòng; runner thực thi nội dung đó như một đoạn script.

Ví dụ `>` phù hợp khi muốn trình bày một giá trị văn bản dài thành nhiều dòng trong file nhưng kết quả là một dòng:

```yaml
variables:
  RELEASE_SUMMARY: >
    The application was built and tested
    before publishing to the staging environment.
```

Giá trị `RELEASE_SUMMARY` được gộp thành một dòng với khoảng trắng giữa các dòng thông thường. Không dùng `>` nếu bạn muốn mỗi lệnh shell được thực thi trên một dòng riêng; hãy dùng `|` cho trường hợp đó.

### Điều khiển ký tự xuống dòng cuối

Có thể thêm ký hiệu chomping sau `|` hoặc `>`:

| Cú pháp | Hành vi với ký tự xuống dòng ở cuối |
| --- | --- |
| `|` hoặc `>` | Giữ một ký tự xuống dòng cuối (clip, mặc định) |
| `|-` hoặc `>-` | Loại bỏ ký tự xuống dòng cuối và các dòng trống cuối (strip) |
| `|+` hoặc `>+` | Giữ các ký tự xuống dòng và dòng trống cuối (keep) |

Thông thường, `|` là lựa chọn dễ hiểu nhất cho script nhiều dòng. Chỉ dùng `-` hoặc `+` khi định dạng chính xác của giá trị cuối có ý nghĩa với chương trình nhận nó.

## 7. Ví dụ `.gitlab-ci.yml` tổng hợp

Ví dụ sau kết hợp mapping, sequence, scalar, thụt dòng, chuỗi nháy và biểu thức `rules`:

```yaml
stages:
  - validate
  - test

variables:
  NODE_ENV: "test"
  ENABLE_DIAGNOSTICS: "false"
  RELEASE_NOTE: 'Pipeline: "verify" # sample'

validate:
  stage: validate
  image: node:22-alpine
  script:
    - 'printf "Environment: %s\n" "$NODE_ENV"'
    - |
      node --version
      npm ci
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_COMMIT_BRANCH == "main"'
      when: on_success

test:
  stage: test
  image: node:22-alpine
  script:
    - npm test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_COMMIT_BRANCH == "main"'
      when: on_success
```

Đọc cấu hình theo thứ tự:

1. `stages` là sequence xác định stage `validate` chạy trước `test`.
2. `variables` là mapping; các giá trị được nháy để bảo toàn kiểu chuỗi, kể cả văn bản `false` và nội dung có `:` hoặc `#`.
3. `validate` và `test` là hai job. Mỗi job có mapping con cho `stage`, `image`, `script` và `rules`.
4. `script` là sequence các lệnh. Phần tử thứ hai của `validate` là block scalar `|` chứa nhiều lệnh shell.
5. `rules` là sequence các mapping. Các biểu thức `if` được nháy theo cú pháp YAML; GitLab sẽ đánh giá nội dung biểu thức.

Hai job trong ví dụ chỉ được thêm vào pipeline cho merge request hoặc nhánh `main`. Để áp dụng cho dự án thật, điều chỉnh image, lệnh và điều kiện theo môi trường của dự án; bảo đảm runner có thể sử dụng image và có quyền nhận job.

## 8. Lỗi YAML thường gặp và cách khắc phục

| Triệu chứng | Nguyên nhân có thể có | Cách khắc phục |
| --- | --- | --- |
| `mapping values are not allowed here` | Dấu `:` xuất hiện trong chuỗi không nháy hoặc thụt dòng sai | Nháy chuỗi có dấu hai chấm và kiểm tra lại cấp thụt dòng |
| `did not find expected key` | Một khóa con bị lệch cấp hoặc thiếu dấu phân cách | Căn các khóa cùng cấp thẳng hàng và kiểm tra dấu `:` |
| `found character that cannot start any token` | Tab hoặc ký tự đặc biệt nằm ở vị trí không hợp lệ | Thay tab thụt dòng bằng dấu cách; nháy giá trị có ký tự đặc biệt |
| Giá trị biến bị thay đổi | Parser diễn giải giá trị không nháy thành số, boolean hoặc null | Đặt giá trị cần giữ nguyên trong dấu nháy |
| Nội dung sau `#` biến mất | Dấu `#` được hiểu là bắt đầu chú thích | Nháy toàn bộ chuỗi có dấu `#` |
| Job có `script` nhưng cấu hình bị từ chối | YAML có thể hợp lệ nhưng kiểu dữ liệu hoặc khóa không phù hợp schema GitLab CI | Kiểm tra tên khóa và kiểu giá trị theo tài liệu GitLab CI/CD |
| Job không chạy dù YAML hợp lệ | `rules`, `workflow`, stage, tag hoặc runner không đáp ứng điều kiện | Xem kết quả pipeline và log; kiểm tra điều kiện và runner riêng biệt |

## 9. Xác minh bằng CI Lint

Sau khi chỉnh sửa `.gitlab-ci.yml`, hãy kiểm tra cấu hình bằng CI Lint hoặc Pipeline Editor của GitLab:

1. Mở project trên GitLab và vào khu vực CI/CD, sau đó mở CI Lint hoặc Pipeline Editor (vị trí có thể thay đổi theo phiên bản giao diện).
2. Dán nội dung `.gitlab-ci.yml` hoặc chọn cấu hình cần kiểm tra.
3. Chạy Validate và đọc thông báo lỗi, bao gồm dòng hoặc vị trí GitLab chỉ ra.
4. Sửa lỗi rồi xác minh lại trước khi commit cấu hình.
5. Sau khi cấu hình hợp lệ, chạy pipeline và kiểm tra log của từng job để xác nhận lệnh thực thi đúng.

CI Lint giúp kiểm tra cú pháp và cấu trúc cấu hình GitLab CI. Kết quả hợp lệ không bảo đảm job sẽ thành công: runner có thể offline, tag không khớp, image không tải được, biến môi trường chưa được cấp hoặc lệnh ứng dụng có lỗi. Cần đọc log pipeline để xác định lỗi khi thực thi.

## Checklist hoàn thành

- [ ] Phân biệt được mapping, sequence và scalar.
- [ ] Dùng dấu cách và thụt dòng nhất quán; không dùng tab để thụt dòng YAML.
- [ ] Viết đúng danh sách và mapping lồng nhau trong `script`, `tags` và `rules`.
- [ ] Biết khi nào cần nháy chuỗi và cách xử lý `:`, `#`, dấu nháy cùng các ký tự đặc biệt.
- [ ] Chọn `|` cho nội dung nhiều dòng cần giữ xuống dòng và hiểu cách `>` gộp dòng.
- [ ] Phân biệt cú pháp YAML hợp lệ với cấu hình GitLab CI hợp lệ và đã xác minh bằng CI Lint.

Khi đọc và viết được các cấu trúc này, bạn có thể chỉnh sửa `.gitlab-ci.yml` có chủ đích, hiểu vì sao parser diễn giải từng giá trị theo cách đó và tìm lỗi cấu hình nhanh hơn trước khi chuyển sang thiết kế pipeline nhiều job và stage.
