# `include` từ tệp cục bộ, project khác và nguồn được hỗ trợ

Khi một dự án GitLab CI/CD có nhiều job, nhiều môi trường hoặc nhiều nhóm cùng duy trì pipeline, đặt toàn bộ cấu hình trong một file `.gitlab-ci.yml` sẽ khó đọc và khó tái sử dụng. GitLab cung cấp từ khóa `include` để ghép nhiều tệp cấu hình thành một pipeline configuration thống nhất. Các tệp có thể nằm trong repository hiện tại, một project khác, một URL bên ngoài hoặc nguồn cấu hình do GitLab cung cấp.

`include` giúp tách cấu hình dùng chung, chia pipeline thành các phần theo chức năng và chuẩn hóa quy trình giữa nhiều repository. Với module thực hành GitLab CI/CD này, kỹ năng quan trọng là chọn đúng nguồn include, quản lý phiên bản và quyền truy cập, hiểu cách GitLab hợp nhất cấu hình, rồi kiểm tra kết quả cuối cùng trước khi cho pipeline chạy.

## 1. `include` hoạt động ở thời điểm nào?

GitLab xử lý các tệp được include khi tạo pipeline. Nó tải hoặc đọc các tệp cấu hình được tham chiếu, xử lý các include lồng nhau, hợp nhất nội dung với `.gitlab-ci.yml` gốc rồi mới tạo pipeline graph gồm workflow, stages và jobs.

Điều này có một hệ quả quan trọng: `include` là cơ chế ghép cấu hình trước khi job chạy. Nó không phải lệnh tải file trong `script`, không tạo một job mới và cũng không truyền artifact từ job này sang job khác.

```mermaid
flowchart TD
    A[".gitlab-ci.yml gốc"] --> B["Đọc danh sách include"]
    B --> C["Đọc tệp local / project / remote / template / component"]
    C --> D["Xử lý include lồng nhau"]
    D --> E["Hợp nhất cấu hình"]
    E --> F["Đánh giá workflow và rules"]
    F --> G["Tạo pipeline graph"]
    G --> H["Runner thực thi jobs"]
```

Một file include không cần được copy vào repository chính. GitLab tham chiếu nguồn cấu hình theo loại include và quyền truy cập tương ứng. Nếu nguồn không tồn tại, không truy cập được hoặc YAML không hợp lệ, pipeline có thể thất bại ngay ở giai đoạn tạo pipeline trước khi có job nào được chạy.

## 2. Các nguồn include được hỗ trợ

GitLab hỗ trợ nhiều loại nguồn cấu hình phổ biến:

| Loại | Nguồn | Trường thường dùng | Trường hợp phù hợp |
|---|---|---|---|
| `local` | File trong repository đang chạy pipeline. | `local` | Tách job theo chức năng nhưng vẫn giữ cấu hình cùng project. |
| `project` | File trong repository của project GitLab khác. | `project`, `file`, `ref` | Dùng template nội bộ được quản lý tập trung. |
| `remote` | File YAML qua URL HTTP(S) có thể truy cập từ GitLab. | `remote`, có thể kèm `integrity` nếu phiên bản hỗ trợ | Dùng cấu hình được lưu ở nguồn bên ngoài. |
| `template` | Template CI/CD do GitLab cung cấp. | `template` | Bổ sung các quy trình chuẩn như security scanning. |
| `component` | CI/CD component có phiên bản. | `component`, `inputs` | Tái sử dụng một đơn vị pipeline có giao diện input rõ ràng. |

Có thể kết hợp nhiều nguồn trong một danh sách `include`. Cần chọn nguồn theo quyền sở hữu, độ tin cậy, khả năng ghim phiên bản và cách nhóm muốn bảo trì cấu hình.

## 3. Include tệp cục bộ bằng `include:local`

`include:local` đọc file YAML nằm trong cùng repository với file `.gitlab-ci.yml` gốc:

```yaml
include:
  - local: '/ci/jobs/test.yml'
  - local: '/ci/jobs/build.yml'
  - local: '/ci/jobs/deploy.yml'
```

Trong ví dụ, repository có ba file cấu hình riêng cho test, build và deploy. Dấu `/` đầu đường dẫn biểu thị đường dẫn từ thư mục gốc của repository. Có thể dùng đường dẫn tương đối như `ci/jobs/test.yml`; nên thống nhất một kiểu để người đọc dễ tìm file.

Một file local có thể chứa job, `stages`, `variables`, `default`, `workflow` hoặc các từ khóa cấu hình cấp cao khác theo cú pháp GitLab CI/CD. Ví dụ:

```yaml
# .gitlab-ci.yml
stages:
  - verify
  - build
  - deploy

include:
  - local: '/ci/common.yml'
  - local: '/ci/jobs.yml'
```

```yaml
# ci/common.yml
default:
  image: alpine:3.20
  before_script:
    - echo "Prepare job environment"
```

```yaml
# ci/jobs.yml
lint:
  stage: verify
  script:
    - ./ci/lint.sh

build_app:
  stage: build
  script:
    - ./ci/build.sh
```

### Đường dẫn local và include lồng nhau

Đường dẫn `local` được giải quyết trong repository của pipeline đang chạy, theo ref chứa `.gitlab-ci.yml` gốc. Nếu một file được include từ project khác lại khai báo `include:local`, đường dẫn local vẫn được tìm trong project chạy pipeline, không tự động chuyển sang project nơi file include đó được lưu.

Chi tiết này dễ gây lỗi khi xây dựng thư viện cấu hình dùng chung. Nếu file ở project template cần tham chiếu một file khác trong chính project template, hãy cân nhắc dùng `include:project` với đường dẫn và ref rõ ràng thay vì giả định `include:local` sẽ lấy file cùng project của nó.

GitLab cũng hỗ trợ pattern để include nhiều file local trong những trường hợp phù hợp. Khi dùng wildcard, hãy giữ cấu trúc file dễ hiểu và tránh include cả những file thử nghiệm hoặc file không dành cho pipeline hiện tại.

## 4. Include từ project khác bằng `include:project`

`include:project` dùng khi nhiều repository cần chia sẻ cấu hình được quản lý ở một project trung tâm, ví dụ `platform/ci-templates`.

```yaml
include:
  - project: 'platform/ci-templates'
    ref: 'v2.4.1'
    file: '/templates/nodejs.yml'
```

Các trường:

- `project`: đường dẫn đầy đủ của project chứa file cấu hình.
- `file`: đường dẫn file trong repository đó. Có thể dùng danh sách file khi cần include nhiều file.
- `ref`: branch, tag hoặc commit SHA chứa cấu hình. Nếu bỏ qua, GitLab dùng ref mặc định của project được include.

Ví dụ project template có nhiều cấu hình:

```yaml
include:
  - project: 'platform/ci-templates'
    ref: 'v2.4.1'
    file:
      - '/templates/base.yml'
      - '/templates/security.yml'
```

### Quyền truy cập project nguồn

Project chứa template có thể là private. Người tạo pipeline phải có quyền đọc project nguồn theo yêu cầu của GitLab; nếu không, GitLab không thể lấy file cấu hình. Đây là quyền được kiểm tra khi xử lý cấu hình, không phải quyền mà một job có thể tự cấp bằng cách chạy `git clone` trong `script`.

Khi thiết kế project template nội bộ:

- Cấp quyền đọc cho đúng nhóm project consumer.
- Giữ project template ổn định và có người chịu trách nhiệm bảo trì.
- Không đặt secret trong file YAML dùng chung.
- Ghim `ref` vào tag phát hành hoặc commit SHA đã kiểm tra.
- Có quy trình cập nhật phiên bản để project consumer chủ động nâng cấp.

### Vì sao nên ghim `ref`?

Nếu include không khai báo `ref`, cấu hình được lấy từ ref mặc định của project nguồn. Khi ref đó thay đổi, pipeline của các project consumer có thể thay đổi theo mà không có commit nào trong repository consumer.

Để tăng khả năng tái lập, nên dùng tag phiên bản bất biến theo chính sách nhóm hoặc commit SHA:

```yaml
include:
  - project: 'platform/ci-templates'
    ref: '4f6d8b2a9c1e'
    file: '/templates/nodejs.yml'
```

Tag dễ đọc và thuận tiện nâng cấp; commit SHA xác định chính xác nội dung. Nếu tổ chức cho phép di chuyển tag, tag đó không còn bảo đảm tính bất biến. Với pipeline phát hành quan trọng, cần có quy trình bảo vệ tag và kiểm tra thay đổi trong project template.

## 5. Include từ URL bằng `include:remote`

`include:remote` lấy file YAML từ URL HTTP(S):

```yaml
include:
  - remote: 'https://ci.example.com/templates/security.yml'
```

Nguồn remote phù hợp khi cấu hình được lưu ở một hệ thống bên ngoài GitLab. GitLab cần truy cập được URL khi tạo pipeline. Cấu hình remote thông thường phải có thể truy cập công khai; không giả định GitLab sẽ dùng credential của job hoặc token được khai báo trong `script` để đăng nhập vào máy chủ remote.

### Rủi ro khi dùng URL thay đổi nội dung

Một URL cố định có thể trả về nội dung khác theo thời gian. Nếu quản trị viên nguồn remote thay đổi file, pipeline consumer có thể nhận cấu hình mới ở lần chạy tiếp theo dù repository consumer không thay đổi.

Để kiểm soát thay đổi:

- Dùng URL có phiên bản hoặc đường dẫn bất biến nếu nguồn hỗ trợ.
- Ưu tiên nguồn có quy trình review và phát hành rõ ràng.
- Chỉ include từ domain đáng tin cậy qua HTTPS.
- Dùng `integrity` để xác minh nội dung remote nếu phiên bản GitLab đang triển khai hỗ trợ thuộc tính này.
- Theo dõi thay đổi của nguồn và kiểm tra pipeline sau khi nâng cấp.

Ví dụ minh họa thuộc tính integrity:

```yaml
include:
  - remote: 'https://ci.example.com/releases/security-v3.yml'
    integrity: 'sha256-<BASE64_SHA256_DIGEST>'
```

`<BASE64_SHA256_DIGEST>` là placeholder, cần thay bằng digest SHA-256 thực tế theo định dạng integrity mà GitLab yêu cầu. Không sao chép nguyên placeholder vào pipeline. Hãy xác nhận phiên bản GitLab hỗ trợ `include:remote:integrity` trước khi sử dụng; nếu không hỗ trợ, ghim nguồn remote theo cách khác hoặc chuyển cấu hình vào project được quản lý phiên bản.

## 6. Include template do GitLab cung cấp

GitLab duy trì các template CI/CD cho một số quy trình phổ biến. Có thể include template bằng tên:

```yaml
include:
  - template: 'Jobs/SAST.gitlab-ci.yml'
```

Template có thể cung cấp job và cấu hình đã được chuẩn hóa, ví dụ kiểm tra bảo mật hoặc quy trình hỗ trợ ngôn ngữ/framework. Tên template và nội dung phụ thuộc phiên bản GitLab cùng các tính năng được bật.

Trước khi sử dụng template:

1. Kiểm tra tên template có tồn tại trong phiên bản GitLab của instance hay không.
2. Đọc tài liệu template để biết job, biến, stage và dependency mà nó yêu cầu.
3. Kiểm tra template có tạo job trùng tên với job hiện có hay không.
4. Xác định có cần thêm stage vào `stages` hay cấu hình biến đầu vào không.
5. Dùng CI Lint để xem cấu hình đã hợp nhất và chạy thử trên branch phù hợp.

Không nên coi template của GitLab là cấu hình không cần xem xét. Template vẫn ảnh hưởng đến pipeline graph, quyền truy cập, tài nguyên runner và thời gian chạy. Cần kiểm tra trước khi áp dụng vào project có quy tắc phát hành riêng.

## 7. Include CI/CD component có phiên bản

CI/CD component là đơn vị cấu hình có thể tái sử dụng với giao diện input được khai báo. Component thường được tham chiếu bằng địa chỉ project, tên component và version:

```yaml
include:
  - component: '$CI_SERVER_FQDN/platform/ci-components/build-image@1.2.0'
    inputs:
      stage: build
      image-name: app
```

Địa chỉ component có dạng `<GitLab instance>/<project path>/<component name>@<version>`. Các input hợp lệ phụ thuộc `spec:inputs` do component khai báo. Có thể dùng component từ CI/CD Catalog hoặc project component được quản lý theo chính sách của tổ chức.

Component phù hợp khi nhóm muốn chia sẻ một đơn vị pipeline có hợp đồng rõ ràng: người dùng truyền input, component tạo job và hành vi tương ứng. So với include một file YAML tự do, component giúp chuẩn hóa tên, phiên bản và giao diện cấu hình.

Khi dùng component:

- Ghim version cụ thể thay vì dùng phiên bản thay đổi liên tục.
- Đọc `spec:inputs` và kiểm tra kiểu, default, options hoặc regex.
- Xem component tạo những job nào và có yêu cầu stage/variable nào.
- Tránh truyền secret qua input; cấp credential bằng cơ chế bảo mật phù hợp.
- Kiểm tra quyền đọc project chứa component và khả năng truy cập catalog.

## 8. Kết hợp nhiều nguồn include

Một pipeline có thể lấy cấu hình nền từ project nội bộ, thêm job local và dùng template GitLab:

```yaml
stages:
  - verify
  - build
  - deploy

include:
  - project: 'platform/ci-templates'
    ref: 'v2.4.1'
    file: '/templates/security.yml'
  - local: '/ci/jobs/test.yml'
  - template: 'Jobs/SAST.gitlab-ci.yml'

variables:
  APP_ENV: "test"
```

Khi kết hợp nhiều nguồn, cần kiểm tra:

- Tên job có trùng nhau giữa các file hay không.
- Các file có khai báo `stages` khác nhau hay không.
- `default`, `variables`, `workflow` hoặc các từ khóa cấp cao có bị hợp nhất ngoài ý muốn không.
- Có job nào bị ghi đè hoặc thay đổi thuộc tính do file include khác không.
- Template có yêu cầu biến, quyền hoặc runner tag riêng không.

Việc include thành công chỉ chứng minh GitLab lấy và hợp nhất được cấu hình; nó không chứng minh các job đã được thiết kế đúng với quy trình của project.

## 9. Thứ tự và quy tắc hợp nhất cấu hình

GitLab xử lý các file include theo thứ tự trong danh sách; các include lồng nhau cũng được xử lý. Sau đó, cấu hình trong `.gitlab-ci.yml` gốc được hợp nhất sau cùng. Khi cùng một khóa được khai báo nhiều lần, cấu hình được hợp nhất theo quy tắc của GitLab: các hash/map được hợp nhất theo khóa, còn array thường được thay thế như một giá trị hoàn chỉnh. Cấu hình ở file gốc có thể ghi đè giá trị tương ứng đến từ file include.

Ví dụ file dùng chung:

```yaml
# /ci/base.yml
build_app:
  image: node:22-alpine
  variables:
    LOG_LEVEL: info
    BUILD_MODE: release
  script:
    - npm run build
```

File gốc:

```yaml
include:
  - local: '/ci/base.yml'

build_app:
  variables:
    LOG_LEVEL: debug
    APP_NAME: storefront
```

Job `build_app` sau hợp nhất giữ `image` và `script` từ file dùng chung. Map `variables` được hợp nhất theo khóa: `LOG_LEVEL` nhận giá trị `debug` từ file gốc, `BUILD_MODE` giữ giá trị `release`, và `APP_NAME` được thêm vào.

Tuy nhiên, array không được nối tự động. Nếu file gốc khai báo `script`, `rules`, `tags`, `needs` hoặc một danh sách khác cùng khóa với file include, danh sách tương ứng có thể bị thay thế hoàn toàn theo quy tắc merge. Đừng giả định hai danh sách `script` hoặc `rules` sẽ được nối với nhau.

### Job trùng tên

Nếu nhiều file định nghĩa cùng một job name, GitLab hợp nhất các thuộc tính của job đó. Đây có thể là cách tùy chỉnh một job dùng chung, nhưng cũng có thể tạo ra kết quả khó hiểu nếu không biết file nào ghi đè thuộc tính nào.

Nên:

- Dùng tên job có namespace hoặc tiền tố theo nhóm/chức năng khi job không nhằm được override.
- Dùng hidden job và `extends` cho quan hệ kế thừa rõ ràng.
- Chỉ override job cùng tên khi đã chủ động thiết kế điểm mở rộng.
- Kiểm tra cấu hình merged YAML bằng CI Lint.

## 10. Include có điều kiện

Có thể chỉ include một cấu hình khi điều kiện phù hợp, dùng `rules` bên trong phần tử include:

```yaml
include:
  - local: '/ci/deploy.yml'
    rules:
      - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
```

Ví dụ này chỉ include phần cấu hình deploy khi pipeline chạy trên branch mặc định. Có thể dùng các điều kiện được hỗ trợ như `if`, `exists` hoặc `changes` tùy loại include và phiên bản GitLab. Cần kiểm tra tài liệu phiên bản đang triển khai vì khả năng và ngữ cảnh đánh giá điều kiện include có thể khác nhau.

`include:rules` được đánh giá trong lúc GitLab xử lý cấu hình, trước khi job chạy. Vì vậy, không dùng biến được tạo trong `script` hoặc biến chỉ tồn tại ở runtime của job để quyết định include. Hãy dùng biến có sẵn ở giai đoạn tạo pipeline hoặc input cấu hình phù hợp.

Một ví dụ include theo file thay đổi:

```yaml
include:
  - local: '/ci/frontend.yml'
    rules:
      - changes:
          - frontend/**/*
          - package.json
```

Điều kiện này có thể giảm cấu hình không cần thiết cho pipeline không đụng đến frontend. Cần thử với push, merge request, schedule và các nguồn pipeline khác vì cách xác định diff phụ thuộc ngữ cảnh sự kiện.

## 11. Biến trong phần `include`

Không phải mọi biến đều có thể dùng trong `include`. GitLab xử lý include trước khi job chạy và trước khi các biến YAML thông thường trở thành môi trường job. Các biến do job hoặc `script` tạo không thể dùng để xây dựng đường dẫn include.

Khi cần tham số hóa cấu hình, hãy ưu tiên `spec:inputs` và truyền `inputs` vào component hoặc file cấu hình có khai báo input. Với các trường include hỗ trợ biến, chỉ dùng các biến có sẵn ở thời điểm GitLab xử lý cấu hình theo tài liệu phiên bản hiện tại.

Ví dụ không nên dựa vào biến job:

```yaml
variables:
  TEMPLATE_FILE: '/ci/deploy.yml'

include:
  - local: '$TEMPLATE_FILE'
```

Biến YAML `TEMPLATE_FILE` không phải nguồn đáng tin cậy cho việc phân giải include ở giai đoạn này. Hãy khai báo đường dẫn trực tiếp hoặc dùng cơ chế input/điều kiện include được GitLab hỗ trợ.

## 12. Phân biệt include cấu hình với child pipeline dùng artifact

`include` ở cấp cao nhất ghép cấu hình đã tồn tại khi GitLab tạo pipeline. Một trường hợp khác là tạo child pipeline từ file YAML do job sinh ra. Đây là dynamic child pipeline và dùng `trigger:include:artifact`, không phải `include:artifact` ở cấp cao nhất.

Ví dụ minh họa:

```yaml
stages:
  - prepare
  - trigger

generate_child_config:
  stage: prepare
  script:
    - ./ci/generate-child-config.sh > generated-child.yml
  artifacts:
    paths:
      - generated-child.yml

run_child_pipeline:
  stage: trigger
  trigger:
    include:
      - artifact: generated-child.yml
        job: generate_child_config
```

Trong trường hợp này, job đầu tiên tạo YAML và lưu nó thành artifact. Job trigger sau đó yêu cầu GitLab tạo child pipeline từ artifact đó. Đây là luồng động sau khi parent pipeline đã bắt đầu, khác với `include:local` hoặc `include:project` được xử lý khi tạo cấu hình pipeline ban đầu.

## 13. Ví dụ tổ chức cấu hình cho một project

Một repository có thể giữ file gốc ngắn và chia các phần theo trách nhiệm:

```text
repository/
├── .gitlab-ci.yml
└── ci/
    ├── defaults.yml
    ├── jobs/
    │   ├── lint.yml
    │   ├── test.yml
    │   ├── build.yml
    │   └── deploy.yml
    └── rules/
        └── pipeline.yml
```

File `.gitlab-ci.yml`:

```yaml
stages:
  - verify
  - build
  - deploy

include:
  - local: '/ci/defaults.yml'
  - local: '/ci/rules/pipeline.yml'
  - local: '/ci/jobs/lint.yml'
  - local: '/ci/jobs/test.yml'
  - local: '/ci/jobs/build.yml'
  - local: '/ci/jobs/deploy.yml'
```

Trong mô hình lớn hơn, `defaults.yml` có thể được chuyển sang project template dùng chung; security template có thể được include từ GitLab; một job build có thể được đóng gói thành component có version. Mỗi cách tái sử dụng nên có ranh giới rõ để nhóm biết cấu hình nào do project sở hữu và cấu hình nào do nền tảng hoặc nhóm khác quản lý.

## 14. Bảo mật và độ tin cậy của nguồn include

File CI/CD có thể thay đổi lệnh shell, image, runner tags, quyền triển khai và cách xử lý secret. Vì vậy, nguồn include là một phần của chuỗi cung ứng phần mềm và phải được tin cậy như mã thực thi.

Các thực hành quan trọng:

- Ưu tiên include từ repository được tổ chức kiểm soát và có quy trình review.
- Ghim project include vào tag hoặc commit đã kiểm tra.
- Với remote include, dùng HTTPS, nguồn có phiên bản và integrity khi được hỗ trợ.
- Không include file từ URL hoặc project không rõ chủ sở hữu.
- Hạn chế quyền sửa project template và quyền phát hành tag template.
- Kiểm tra thay đổi trong template trước khi nâng version ở project consumer.
- Không lưu secret trong file cấu hình dùng chung; dùng cơ chế quản lý credential riêng.
- Dùng protected refs, protected environments và runner phù hợp cho job publish/deploy.
- Lưu dấu vết phiên bản template/component được dùng để có thể tái dựng pipeline khi điều tra.

Một thay đổi trong project template có thể tác động đến nhiều project consumer. Cần có versioning, changelog và quy trình tương thích ngược để nâng cấp không làm hỏng pipeline của nhóm khác.

## 15. Kiểm tra cấu hình sau khi include

Khi pipeline không tạo được hoặc một job biến mất, cần kiểm tra cấu hình sau hợp nhất thay vì chỉ đọc `.gitlab-ci.yml` gốc.

Quy trình kiểm tra:

1. Xác nhận mọi đường dẫn local tồn tại trong đúng repository và ref.
2. Xác nhận project include tồn tại, `ref` và `file` chính xác, người tạo pipeline có quyền đọc.
3. Kiểm tra URL remote truy cập được từ GitLab và nội dung là YAML hợp lệ.
4. Xác nhận template/component tồn tại trong instance và phiên bản đang dùng.
5. Kiểm tra include lồng nhau và các điều kiện `include:rules`.
6. Mở CI Lint để validate cấu hình và xem merged YAML nếu giao diện/phiên bản hỗ trợ.
7. Kiểm tra job trùng tên, array bị thay thế, stage thiếu và biến bị ghi đè.
8. Chạy thử trên branch hoặc pipeline không phát hành trước khi áp dụng vào production.

CI Lint giúp phát hiện lỗi cú pháp và hiển thị cấu hình sau khi include được xử lý. Tuy vậy, nó không thay thế kiểm tra quyền truy cập thực tế, tính tin cậy của nguồn remote hoặc việc chạy thử job trên runner phù hợp.

## 16. Những nhầm lẫn thường gặp

- **Cho rằng include chạy trong job**: include được xử lý khi GitLab tạo pipeline, trước khi Runner thực thi script.
- **Cho rằng `include:local` lấy file từ project chứa file include**: đường dẫn local được giải quyết trong project đang chạy pipeline; cần chú ý khi include lồng nhau từ project khác.
- **Bỏ `ref` của `include:project`**: cấu hình có thể thay đổi khi ref mặc định của project nguồn thay đổi.
- **Cho rằng GitLab dùng CI_JOB_TOKEN để tải remote URL**: remote include được GitLab lấy ở giai đoạn xử lý cấu hình; không dựa vào credential runtime của job.
- **Cho rằng array trong file gốc sẽ nối với array include**: array cùng khóa thường bị thay thế trong merge; kiểm tra `script`, `rules`, `tags`, `needs` và `stages`.
- **Không phát hiện job trùng tên**: các định nghĩa có thể được hợp nhất và làm thay đổi hành vi job.
- **Dùng biến do script tạo để chọn include**: biến runtime chưa tồn tại khi GitLab xử lý include.
- **Nhầm CI/CD component với file include thông thường**: component có giao diện input và version riêng; phải dùng đúng địa chỉ và input được công bố.
- **Nhầm dynamic child pipeline với top-level include**: file YAML do job sinh được tham chiếu qua `trigger:include:artifact`.
- **Tin rằng CI Lint xác nhận an toàn**: CI Lint kiểm tra cấu hình; nhóm vẫn phải đánh giá quyền, nguồn và tác động của code được include.

## 17. Ghi nhớ

`include` ghép cấu hình từ nhiều nguồn trước khi GitLab tạo pipeline graph. Dùng `local` để chia file trong repository, `project` để chia sẻ template nội bộ có ref rõ ràng, `remote` cho nguồn HTTPS đáng tin cậy, `template` cho cấu hình GitLab duy trì và `component` cho đơn vị pipeline có version cùng input. Nắm rõ quyền đọc nguồn, thứ tự hợp nhất, việc array bị thay thế và giới hạn biến ở thời điểm include. Ghim phiên bản, kiểm tra merged YAML bằng CI Lint và review mọi thay đổi từ nguồn dùng chung để pipeline có thể tái sử dụng mà vẫn tái lập, dễ bảo trì và an toàn.
