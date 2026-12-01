# CI/CD component và đầu vào cấu hình khi nền tảng hỗ trợ

Khi nhiều repository cần cùng một quy trình kiểm tra, build hoặc phát hành, sao chép các job vào từng `.gitlab-ci.yml` làm cấu hình nhanh chóng lệch nhau. Một project có thể đã sửa lỗi bảo mật trong job scan, trong khi project khác vẫn dùng bản cũ. GitLab cung cấp các cách tái sử dụng cấu hình như `include`, YAML anchors, `extends` và CI/CD components. Với nền tảng hỗ trợ CI/CD components và inputs, nhóm có thể đóng gói job dùng chung thành thành phần có phiên bản, đồng thời cho phép project gọi truyền tham số đã được kiểm tra.

Bài học thuộc chương **Tái sử dụng cấu hình** của module **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI**. Module hướng dẫn thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Người học cũng cần biết quản lý artifact, cache, secrets, merge request và môi trường phát hành để tự động hóa quy trình giao phần mềm an toàn. Bài học này tập trung vào CI/CD components, cách khai báo inputs và các giới hạn cần kiểm tra trước khi dùng trong project.

## Mục tiêu

Sau bài học, bạn có thể:

- Giải thích CI/CD component giải quyết vấn đề tái sử dụng cấu hình nào.
- Phân biệt component, `include`, `extends`, YAML anchor, CI/CD inputs và CI/CD variables.
- Khai báo `spec:inputs` với kiểu dữ liệu, giá trị mặc định và ràng buộc hợp lệ.
- Gọi component bằng `include:component` và truyền inputs.
- Đóng gói component theo phiên bản để nhiều project dùng chung có kiểm soát.
- Tránh xung đột tên job, cấu hình stage và lỗi khi component được gọi nhiều lần.
- Kiểm tra tính tương thích của GitLab instance trước khi áp dụng tính năng.

## 1. Vì sao cần tái sử dụng cấu hình?

Giả sử một tổ chức có nhiều repository. Mỗi repository cần lint, unit test, kiểm tra dependency và đóng gói image. Nếu mỗi project tự viết các job này, các nhóm phải tự cập nhật khi thay image nền, thay quy tắc scan hoặc sửa lỗi trong lệnh build. Theo thời gian, các pipeline sẽ có hành vi khác nhau dù mục đích giống nhau.

Tái sử dụng cấu hình giúp:

- Chuẩn hóa quy trình build/test/scan giữa nhiều project.
- Sửa một thành phần dùng chung rồi phát hành phiên bản mới cho các project nâng cấp.
- Cho phép project tùy chỉnh tham số hợp lệ như stage, đường dẫn, tag runner hoặc chế độ kiểm tra.
- Giảm sao chép YAML và làm rõ trách nhiệm giữa nhóm nền tảng với nhóm sản phẩm.
- Quản lý thay đổi thông qua review, release và versioning.

Tuy nhiên, tái sử dụng cấu hình cũng tạo phụ thuộc. Nếu component thay đổi hành vi, nhiều pipeline có thể bị ảnh hưởng. Vì vậy, cần định nghĩa giao diện inputs rõ ràng, review mã component và cố định phiên bản được sử dụng.

## 2. Các cơ chế tái sử dụng trong GitLab CI/CD

GitLab có nhiều cơ chế phục vụ các phạm vi khác nhau:

| Cơ chế | Phạm vi sử dụng | Khi phù hợp |
| --- | --- | --- |
| YAML anchor và alias | Trong cùng file YAML | Chia sẻ một đoạn cấu hình nhỏ trong một `.gitlab-ci.yml` |
| `extends` | Kế thừa cấu hình job từ hidden job/template | Nhiều job trong cùng cấu hình cần chung `image`, `before_script`, `tags` hoặc cấu hình mặc định |
| `include:local` | File khác trong cùng repository | Chia một pipeline lớn thành các file theo module |
| `include:project` | File cấu hình từ project GitLab khác | Dùng template chung được quản lý trong repository nội bộ |
| `include:template` | Template có sẵn do GitLab cung cấp | Bắt đầu từ mẫu pipeline phổ biến |
| CI/CD component | Thành phần cấu hình có giao diện inputs và phiên bản | Chia sẻ job/workflow giữa nhiều project theo cách có quản lý |

CI/CD component là một đơn vị cấu hình pipeline có thể được project khác đưa vào bằng `include:component`. Component có thể chứa một hoặc nhiều job, hidden job và cấu hình liên quan. Inputs cho phép bên sử dụng tùy chỉnh những giá trị mà tác giả component đã công bố.

Component không phải container image, package thư viện hay chương trình được cài vào runner. Nó là cấu hình được GitLab hợp nhất vào pipeline khi pipeline được tạo. Các script trong component vẫn chạy trên runner theo executor, image, quyền và môi trường mà cấu hình job quy định.

## 3. Điều kiện nền tảng và khả năng hỗ trợ

CI/CD components và CI/CD inputs phụ thuộc phiên bản GitLab, cấu hình instance và khả năng được quản trị viên bật. Để công bố component và tham chiếu bằng `include:component`, project chứa component cần được cấu hình làm CI/CD Catalog project theo điều kiện của GitLab. Trên GitLab Self-Managed, tính năng hoặc catalog có thể chưa được bật; trên GitLab.com, khả năng sử dụng phụ thuộc gói dịch vụ và chính sách hiện hành.

Trước khi áp dụng, hãy xác minh:

1. GitLab instance đang chạy phiên bản hỗ trợ `include:component` và `spec:inputs`.
2. Project chứa component đã được cấu hình làm CI/CD Catalog project nếu muốn công bố và tham chiếu component bằng `include:component`.
3. Người dùng có quyền đọc project chứa component và project đã được cấu hình quyền truy cập phù hợp.
4. Phiên bản component cần dùng đã được tạo và có thể truy cập từ project gọi.
5. CI Lint hoặc Pipeline Editor của chính instance chấp nhận cú pháp và schema đang sử dụng.

Nếu instance chưa hỗ trợ CI/CD components, có thể dùng `include:project` hoặc `include:local` để tái sử dụng file YAML. Không giả định mọi tính năng của GitLab.com đều có sẵn trên mọi GitLab Self-Managed instance.

## 4. Khai báo inputs bằng `spec:inputs`

Inputs định nghĩa các tham số mà cấu hình tái sử dụng cho phép bên gọi truyền vào. Phần khai báo thường bắt đầu bằng `spec:`, sau đó là `inputs:`. Dấu phân cách YAML `---` kết thúc phần specification và bắt đầu nội dung pipeline thực tế.

Ví dụ một file component đơn giản:

```yaml
spec:
  inputs:
    stage:
      description: "Stage chạy kiểm tra dependency"
      default: test
    scan-path:
      description: "Đường dẫn cần quét"
      default: "."
    allow-failure:
      description: "Có cho phép job thất bại mà không làm hỏng pipeline không"
      type: boolean
      default: false
---

dependency_audit:
  stage: $[[ inputs.stage ]]
  allow_failure: $[[ inputs.allow-failure ]]
  script:
    - ./scripts/audit-dependencies.sh "$[[ inputs.scan-path ]]"
```

Trong ví dụ:

- `stage` là chuỗi có giá trị mặc định `test`.
- `scan-path` là chuỗi có giá trị mặc định `.`.
- `allow-failure` là boolean và mặc định `false`.
- `$[[ inputs.<tên> ]]` là cú pháp nội suy input của GitLab.
- Nội dung sau `---` là cấu hình job được đưa vào pipeline.

Nếu input không có `default`, bên gọi phải cung cấp giá trị. GitLab kiểm tra các input theo định nghĩa khi xử lý cấu hình; input sai kiểu hoặc không đáp ứng ràng buộc có thể khiến pipeline không được tạo.

## 5. Các thuộc tính thường dùng của input

Tùy phiên bản GitLab, inputs hỗ trợ các thuộc tính như `type`, `default`, `description`, `options` và `regex`.

| Thuộc tính | Công dụng | Ví dụ |
| --- | --- | --- |
| `type` | Xác định kiểu dữ liệu của input | `string`, `number`, `boolean`, `array` |
| `default` | Giá trị dùng khi bên gọi không truyền input | `default: test` |
| `description` | Mô tả ý nghĩa và cách dùng | `description: "Stage chạy test"` |
| `options` | Giới hạn giá trị chuỗi trong danh sách lựa chọn | `options: [test, security]` |
| `regex` | Kiểm tra chuỗi theo biểu thức chính quy | `regex: '^v[0-9]+\.[0-9]+\.[0-9]+$'` |

### Giới hạn lựa chọn bằng `options`

Nếu component chỉ cho phép một số stage nhất định, hãy dùng `options` thay vì chấp nhận chuỗi tùy ý:

```yaml
spec:
  inputs:
    stage:
      type: string
      options:
        - test
        - security
      default: test
---

dependency_audit:
  stage: $[[ inputs.stage ]]
  script:
    - ./scripts/audit-dependencies.sh
```

Giá trị truyền vào phải thuộc danh sách cho phép. Điều này giúp phát hiện lỗi cấu hình sớm, ví dụ nhập nhầm `securty` thay vì `security`.

### Kiểm tra định dạng bằng `regex`

Với input chuỗi có định dạng xác định, có thể dùng regex:

```yaml
spec:
  inputs:
    release-tag:
      type: string
      regex: '^v[0-9]+\.[0-9]+\.[0-9]+$'
---

show_release:
  script:
    - echo "Release tag: $[[ inputs.release-tag ]]"
```

Input hợp lệ theo mẫu như `v2.4.1`; giá trị `latest` hoặc `v2.4` sẽ bị từ chối. Regex phù hợp để kiểm tra cú pháp; nếu cần kiểm tra điều kiện nghiệp vụ phức tạp, hãy xác minh thêm trong job.

### Chọn kiểu dữ liệu rõ ràng

Ví dụ boolean và number:

```yaml
spec:
  inputs:
    retries:
      type: number
      default: 2
    verbose:
      type: boolean
      default: false
---

run_checks:
  script:
    - ./scripts/check.sh --retries "$[[ inputs.retries ]]"
    - if [ "$[[ inputs.verbose ]]" = "true" ]; then echo "Verbose mode"; fi
```

Khai báo đúng kiểu giúp GitLab kiểm tra dữ liệu đầu vào trước khi job chạy. Khi input được nội suy vào shell command, vẫn cần đặt trong dấu nháy phù hợp và tránh tạo lệnh từ chuỗi không tin cậy.

## 6. Gọi CI/CD component từ project sử dụng

Project sử dụng component bằng `include:component`. Địa chỉ component có dạng:

```text
$CI_SERVER_FQDN/group/project/component-name@version
```

Trong đó:

- `$CI_SERVER_FQDN` là hostname của GitLab instance.
- `group/project` là project chứa component.
- `component-name` là tên component được công bố trong project.
- `version` là version hoặc ref mà project muốn sử dụng.

Ví dụ:

```yaml
include:
  - component: $CI_SERVER_FQDN/platform/ci-components/dependency-audit@1.2.0
    inputs:
      stage: security
      scan-path: "services/api"
      allow-failure: false

stages:
  - build
  - test
  - security
  - deploy
```

GitLab lấy component từ project được tham chiếu, áp dụng inputs và hợp nhất cấu hình component vào pipeline của project gọi. Stage `security` phải có trong danh sách stage của pipeline hoặc được cung cấp theo cấu hình phù hợp; nếu component yêu cầu một stage chưa được khai báo, pipeline có thể không hợp lệ.

Inputs phải khớp tên và kiểu đã công bố trong `spec:inputs`. Nếu component không có input `scan-path`, việc truyền input này sẽ gây lỗi cấu hình thay vì tự tạo biến mới.

## 7. Tổ chức và công bố component có phiên bản

Component nên được lưu trong project chuyên trách, có review và quy trình phát hành rõ ràng. Để công bố component trong CI/CD Catalog, project chứa component cần được bật như một Catalog project và đáp ứng điều kiện phát hành của GitLab. Các file component thường được đặt trong thư mục `templates/`, mỗi file YAML đại diện cho một component; tên file được dùng trong phần `component-name` của địa chỉ tham chiếu.

Quy trình khái quát:

1. Tạo project chứa component và giới hạn quyền ghi.
2. Viết component YAML với `spec:inputs`, defaults và validation rõ ràng.
3. Viết tài liệu mô tả mục đích, inputs, quyền cần thiết, đầu ra và cách dùng.
4. Kiểm tra cấu hình bằng CI Lint và thử trong project mẫu.
5. Review thay đổi, đặc biệt các lệnh shell, image, token và artifact.
6. Tạo release/tag theo phiên bản đã kiểm thử.
7. Cấu hình project làm CI/CD Catalog project, kiểm tra component trong thư mục `templates/` và phát hành theo yêu cầu của catalog.
8. Thông báo phiên bản mới và kế hoạch nâng cấp cho các project tiêu thụ.

Không phát hành component mới bằng cách sửa âm thầm nội dung của một tag version đã được project khác pin. Một version đã công bố nên giữ tính bất biến để các lần chạy cùng cấu hình có thể truy vết và tái lập.

## 8. Quản lý version component

Project gọi component nên cố định version đã kiểm thử, ví dụ `@1.2.0`, thay vì luôn trỏ tới nhánh phát triển như `@main`.

| Cách tham chiếu | Đặc điểm | Khuyến nghị |
| --- | --- | --- |
| Version cố định, ví dụ `@1.2.0` | Kết quả có thể truy vết; cập nhật khi project chủ động đổi version | Phù hợp pipeline quan trọng và production |
| Ref/branch phát triển, ví dụ `@main` | Nội dung có thể thay đổi theo commit mới | Chỉ dùng thử nghiệm hoặc phát triển component |
| Version mới hơn trong cùng major | Có thể chứa tính năng hoặc thay đổi tương thích theo chính sách versioning | Kiểm tra release notes và thử pipeline trước khi nâng cấp |

Một quy ước versioning hữu ích:

- **PATCH:** sửa lỗi hoặc cập nhật không làm thay đổi giao diện inputs đã công bố.
- **MINOR:** thêm input tùy chọn hoặc tính năng mới tương thích ngược.
- **MAJOR:** thay đổi hoặc xóa input, đổi hành vi mặc định hay thay đổi cách job được tạo theo hướng có thể phá vỡ project sử dụng.

SemVer là quy ước quản lý version; GitLab không tự đảm bảo component tuân thủ ý nghĩa tương thích nếu nhóm phát hành không thực hiện quy trình review phù hợp.

## 9. Gọi cùng component nhiều lần mà không xung đột

Một project có thể cần cùng component để quét nhiều thư mục hoặc chạy nhiều biến thể. Nếu component luôn tạo job tên cố định `dependency_audit`, gọi hai lần có thể khiến hai cấu hình trùng tên được hợp nhất hoặc ghi đè một phần, tạo hành vi ngoài dự kiến.

Hãy công bố input để tạo tên job riêng:

```yaml
spec:
  inputs:
    job-prefix:
      type: string
      default: "audit-"
    scan-path:
      type: string
      default: "."
---

"$[[ inputs.job-prefix ]]dependency-audit":
  stage: security
  script:
    - ./scripts/audit-dependencies.sh "$[[ inputs.scan-path ]]"
```

Project có thể gọi hai lần:

```yaml
include:
  - component: $CI_SERVER_FQDN/platform/ci-components/dependency-audit@1.2.0
    inputs:
      job-prefix: "api-"
      scan-path: "services/api"
  - component: $CI_SERVER_FQDN/platform/ci-components/dependency-audit@1.2.0
    inputs:
      job-prefix: "worker-"
      scan-path: "services/worker"
```

Hai lần gọi tạo hai job có tên khác nhau. Hãy chọn prefix dễ nhận biết và bảo đảm tên job không trùng với job hiện có trong project hoặc component khác.

## 10. Hợp nhất cấu hình và tránh ghi đè ngoài ý muốn

GitLab hợp nhất các file được include với cấu hình gốc. Khi nhiều nguồn khai báo cùng một job name, các khóa cấu hình có thể được hợp nhất theo quy tắc cấu hình GitLab; cấu hình trong file `.gitlab-ci.yml` gốc có thể ghi đè phần tương ứng từ include. Điều này hữu ích để tùy chỉnh nhưng cũng có thể vô tình thay đổi hành vi component.

Ví dụ project khai báo lại job `dependency_audit`:

```yaml
dependency_audit:
  tags:
    - linux
```

Nếu component cũng định nghĩa job cùng tên, GitLab có thể hợp nhất các thuộc tính thay vì tạo một job độc lập thứ hai. Người đọc cần kiểm tra merged configuration để biết `script`, `rules`, `tags`, `variables`, `needs` và các thuộc tính cuối cùng.

Các nguyên tắc:

- Dùng tên job có prefix đặc trưng cho component.
- Chỉ công bố inputs thực sự cần cho project sử dụng.
- Tránh định nghĩa global keywords như `variables`, `default` hoặc `stages` trong component nếu có thể gây ảnh hưởng toàn pipeline.
- Nếu component cần stage riêng, mô tả rõ project phải khai báo stage đó hoặc dùng stage input có danh sách giá trị hợp lệ.
- Kiểm tra merged YAML để phát hiện job trùng tên, rule bị ghi đè hoặc `needs` không còn hợp lệ.

## 11. Inputs khác CI/CD variables như thế nào?

Inputs và variables đều có thể thay đổi hành vi pipeline, nhưng được dùng ở thời điểm và phạm vi khác nhau.

| Tiêu chí | CI/CD inputs | CI/CD variables |
| --- | --- | --- |
| Thời điểm | Được kiểm tra và nội suy khi GitLab xử lý cấu hình/tạo pipeline | Được đưa vào môi trường job hoặc dùng trong quá trình xử lý pipeline tùy nguồn |
| Kiểu dữ liệu | Có thể khai báo string, number, boolean, array | Giá trị thường được biểu diễn dưới dạng chuỗi |
| Validation | Có thể khai báo default, options, regex và type | Thường cần kiểm tra trong script hoặc cấu hình riêng |
| Thay đổi lúc job chạy | Giá trị input được nội suy vào cấu hình và không phải biến runtime để job cập nhật | Job có thể đọc giá trị từ môi trường; shell có thể gán lại biến trong tiến trình của mình |
| Mục đích phù hợp | Tham số cấu hình pipeline/component có giao diện rõ ràng | Runtime configuration, credentials và giá trị môi trường |

Inputs không tự động trở thành environment variables. Muốn dùng giá trị input trong script, component phải nội suy nó vào cấu hình, như ví dụ `$[[ inputs.scan-path ]]`.

### Truyền inputs cho file include thông thường

Inputs cũng hữu ích khi tái sử dụng file cấu hình qua `include:project`, ngay cả khi project chưa dùng CI/CD Catalog:

```yaml
include:
  - project: platform/ci-templates
    ref: v2.3.0
    file: /templates/security-scan.yml
    inputs:
      stage: security
      scan-path: "services/api"
```

File `/templates/security-scan.yml` trong project được include phải khai báo các input tương ứng bằng `spec:inputs` và dấu phân cách `---`. Cách này tái sử dụng file cấu hình có tham số; nó không biến file đó thành một CI/CD Catalog component. Hãy cố định `ref` của project template để tránh thay đổi ngoài dự kiến.

Không truyền secret qua inputs. Giá trị input được nội suy vào cấu hình pipeline và có thể xuất hiện trong merged configuration hoặc các ngữ cảnh hiển thị khác. Secrets nên được cấp bằng CI/CD variables được bảo vệ hoặc external secrets provider theo quyền tối thiểu.

## 12. Bảo vệ component và inputs

Component có thể thêm script vào pipeline của project gọi. Vì vậy, việc sử dụng component cũng là quyết định tin cậy mã thực thi.

Trước khi dùng component từ project khác:

- Xác minh namespace/project sở hữu component.
- Review mã component, shell script được gọi, image và các dependency.
- Cố định version đã kiểm thử; tránh dùng nhánh thay đổi liên tục trong pipeline phát hành.
- Xem component yêu cầu runner tag, network access, artifact hoặc CI/CD variables nào.
- Không cung cấp secrets rộng hơn nhu cầu của job.
- Kiểm tra quyền project chứa component và quy trình review/release của chủ sở hữu.

Với inputs do người gọi truyền:

- Dùng `options` hoặc `regex` để giới hạn giá trị có thể chấp nhận.
- Không nội suy input tùy ý vào câu lệnh shell, tên file hoặc biểu thức nhạy cảm nếu chưa kiểm tra.
- Đặt giá trị trong dấu nháy shell phù hợp khi dùng làm đối số.
- Kiểm tra đường dẫn để tránh truy cập file ngoài phạm vi dự kiến.
- Không dùng input như cơ chế xác thực người gọi hoặc cấp quyền truy cập secret.

Ví dụ, input `scan-path` nên được giới hạn theo cấu trúc repository hoặc kiểm tra trong script. Nếu người dùng truyền `../../` hay chuỗi có ký tự đặc biệt, script không nên vô tình đọc file ngoài thư mục cần quét.

## 13. Ví dụ tổng hợp: component kiểm tra dependency

File component `dependency-audit.yml`:

```yaml
spec:
  inputs:
    stage:
      type: string
      options: [test, security]
      default: security
    job-prefix:
      type: string
      default: ""
    scan-path:
      type: string
      default: "."
    severity-threshold:
      type: string
      options: [low, medium, high, critical]
      default: high
---

"$[[ inputs.job-prefix ]]dependency-audit":
  stage: $[[ inputs.stage ]]
  image: alpine:3.21
  script:
    - ./scripts/audit-dependencies.sh --path "$[[ inputs.scan-path ]]" --threshold "$[[ inputs.severity-threshold ]]"
  artifacts:
    when: always
    paths:
      - reports/dependency-audit.json
    expire_in: 1 week
```

Project sử dụng component:

```yaml
stages:
  - build
  - test
  - security
  - deploy

include:
  - component: $CI_SERVER_FQDN/platform/ci-components/dependency-audit@1.2.0
    inputs:
      stage: security
      job-prefix: "api-"
      scan-path: "services/api"
      severity-threshold: high
```

Ví dụ giả định component project có script `scripts/audit-dependencies.sh` và công cụ scan được đóng gói trong image đã chọn. Trong môi trường thật, cần bảo đảm script tạo `reports/dependency-audit.json`; nếu file không tồn tại, artifact path không thể thu thập được. Nếu muốn GitLab phân tích báo cáo theo một loại security report cụ thể, phải xuất đúng schema và khai báo khóa `artifacts:reports` tương ứng; chỉ lưu JSON bằng `paths` không làm GitLab tự nhận diện loại report.

## 14. Kiểm tra và gỡ lỗi component

Khi pipeline không tạo được hoặc component hoạt động khác dự kiến, hãy kiểm tra:

1. **Địa chỉ component:** hostname, group/project, tên component và version có chính xác không?
2. **Quyền truy cập:** project gọi có đọc được project component không?
3. **Inputs:** tên input có tồn tại, kiểu dữ liệu đúng và giá trị có thỏa options/regex không?
4. **Stage:** stage được truyền có nằm trong danh sách stage của pipeline không?
5. **Tên job:** gọi component nhiều lần có tạo tên job riêng không?
6. **Merged configuration:** job có bị hợp nhất hoặc ghi đè bởi file include/project root không?
7. **Runner:** tags, image, executor và quyền mạng có đáp ứng job không?
8. **Version:** component version có tồn tại và chứa nội dung mà project kỳ vọng không?

CI Lint và Pipeline Editor có thể kiểm tra cú pháp và cấu hình đã hợp nhất. Sau đó, chạy pipeline thử trên project sandbox với dữ liệu không nhạy cảm để xác minh script, artifact, rules và runner behavior.

| Triệu chứng | Nguyên nhân có thể có | Hướng xử lý |
| --- | --- | --- |
| Pipeline không tạo được sau khi include component | Sai địa chỉ/version hoặc project không truy cập được | Kiểm tra component reference và quyền đọc project |
| Báo input không hợp lệ | Tên input sai, thiếu input bắt buộc hoặc không đúng type/options/regex | Đối chiếu `spec:inputs` và giá trị truyền vào |
| Job không xuất hiện | `rules` trong component loại job hoặc tên job bị hợp nhất ngoài dự kiến | Xem merged configuration và điều kiện rule |
| Job dùng sai stage | Input stage không nằm trong `stages` của project | Khai báo stage hoặc dùng stage hợp lệ |
| Gọi component hai lần nhưng chỉ có một job | Hai lần gọi tạo cùng job name | Dùng input prefix hoặc job name riêng |
| Project không nhận cập nhật component | Project đang pin version cũ | Nâng version sau khi review release mới |
| Component chạy được nhưng artifact/report không có | Script không tạo file hoặc khai báo sai đường dẫn/schema | Kiểm tra script, workspace và artifact configuration |

## Checklist hoàn thành

- [ ] Giải thích được mục đích của CI/CD component.
- [ ] Phân biệt component với `include`, `extends`, YAML anchors và variables.
- [ ] Biết kiểm tra phiên bản GitLab và khả năng hỗ trợ catalog/inputs.
- [ ] Khai báo `spec:inputs` với default, type, options hoặc regex phù hợp.
- [ ] Gọi component bằng `include:component` và truyền inputs đúng tên.
- [ ] Cố định version component đã kiểm thử.
- [ ] Tránh xung đột job name khi dùng component nhiều lần.
- [ ] Kiểm tra stage, merged configuration, runner và quyền truy cập.
- [ ] Không truyền secrets qua inputs và review script của component.

Khi component có giao diện inputs rõ ràng, version được quản lý và quyền thực thi được kiểm soát, nhiều project có thể dùng chung quy trình CI/CD mà vẫn chủ động chọn các tham số phù hợp với repository của mình.
