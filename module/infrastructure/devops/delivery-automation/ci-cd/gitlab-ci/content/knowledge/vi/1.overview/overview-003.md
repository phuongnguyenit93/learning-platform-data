# Luồng từ thay đổi mã nguồn đến kiểm tra, đóng gói và triển khai

Trong module **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI**, người học thực hành thiết kế pipeline GitLab CI/CD bằng file `.gitlab-ci.yml`: khai báo job, stage, rule và runner; tự động build, kiểm thử, đóng gói và triển khai phần mềm; đồng thời quản lý artifact, cache, secrets, merge request và môi trường phát hành. Bài học này mô tả đường đi của một thay đổi mã nguồn qua pipeline, giải thích vai trò của từng thành phần và minh họa bằng một cấu hình có thể điều chỉnh cho dự án thực tế.

Sau bài học, người học có thể:

- Mô tả cách một commit hoặc merge request khởi chạy pipeline.
- Phân biệt pipeline, stage, job và runner; giải thích thứ tự thực thi.
- Dùng `workflow: rules`, `rules` và `needs` để điều khiển luồng công việc.
- Tổ chức các bước kiểm tra, build và lưu đầu ra bằng artifact.
- Phân biệt artifact với cache và xác định dữ liệu nào cần được lưu giữ.
- Thiết kế điểm kiểm soát trước khi triển khai lên staging hoặc production.

## 1. Từ thay đổi mã nguồn đến pipeline

Một thay đổi phần mềm thường bắt đầu khi lập trình viên tạo nhánh, sửa mã nguồn, chạy kiểm tra trên máy cá nhân rồi commit và push lên GitLab. Commit lưu lại một trạng thái xác định của mã nguồn. Khi nhận được sự kiện phù hợp, GitLab đọc cấu hình `.gitlab-ci.yml` trong repository, xác định pipeline và các job cần chạy, sau đó đưa job vào hàng đợi để runner thực thi.

Luồng tổng quát có thể hình dung như sau:

```mermaid
flowchart TD
    A[Thay đổi mã nguồn] --> B[Commit và push hoặc tạo merge request]
    B --> C[GitLab đọc .gitlab-ci.yml]
    C --> D[Áp dụng workflow và rules]
    D --> E[Pipeline gồm các job]
    E --> F[Runner thực thi kiểm tra và kiểm thử]
    F --> G{Các kiểm tra đạt?}
    G -->|Không| H[Hiển thị lỗi để sửa]
    G -->|Có| I[Build và đóng gói]
    I --> J[Lưu artifact hoặc image]
    J --> K[Triển khai staging]
    K --> L[Kiểm tra và phê duyệt phát hành]
    L --> M[Triển khai production]
```

Đây là luồng khái niệm. Pipeline thực tế có thể bỏ qua hoặc thêm bước tùy loại sự kiện, nhánh, quy tắc bảo vệ và kiến trúc ứng dụng. Chẳng hạn, pipeline của merge request thường tập trung vào kiểm tra thay đổi; pipeline trên nhánh mặc định có thể triển khai staging; pipeline được tạo từ tag phát hành có thể chờ người có quyền xác nhận triển khai production.

Các sự kiện thường khởi chạy pipeline gồm:

| Sự kiện | Mục đích thường gặp |
| --- | --- |
| Push lên nhánh | Kiểm tra thay đổi mới được commit. |
| Tạo hoặc cập nhật merge request | Kiểm tra mã nguồn trước khi hợp nhất. |
| Push tag | Xác nhận phiên bản và chuẩn bị phát hành. |
| Lịch chạy (schedule) | Chạy kiểm tra định kỳ, chẳng hạn kiểm thử hồi quy hoặc quét phụ thuộc. |
| Chạy thủ công hoặc qua API | Phục vụ thao tác có chủ đích hoặc tích hợp với hệ thống khác. |

`.gitlab-ci.yml` là bản mô tả pipeline được lưu cùng mã nguồn. Nhờ đó, thay đổi về quy trình CI/CD có thể được review qua merge request, theo dõi bằng Git và áp dụng nhất quán giữa các phiên bản của dự án.

## 2. Pipeline, stage, job và runner

Bốn khái niệm này liên kết với nhau nhưng có trách nhiệm khác nhau:

| Thành phần | Vai trò | Ví dụ |
| --- | --- | --- |
| Pipeline | Một lần chạy quy trình CI/CD được tạo bởi một sự kiện hoặc thao tác. | Pipeline cho commit `a1b2c3d`. |
| Stage | Nhóm các công việc theo giai đoạn và quy định thứ tự tổng quát giữa các nhóm. | `verify`, `test`, `package`, `deploy`. |
| Job | Một đơn vị công việc có script, môi trường và trạng thái riêng. | `lint`, `unit_test`, `build`. |
| Runner | Tác nhân nhận job từ GitLab và chạy các lệnh của job. | Runner dùng Docker executor hoặc Kubernetes executor. |

Một pipeline có thể chứa nhiều stage; mỗi stage có một hoặc nhiều job. Theo hành vi mặc định, GitLab chờ các job trong stage hiện tại hoàn tất thành công rồi mới chuyển sang stage tiếp theo. Các job cùng stage có thể chạy song song nếu có đủ runner và không bị ràng buộc bởi phụ thuộc khác. Nếu một job thất bại, các stage tiếp theo thường bị bỏ qua, trừ khi cấu hình có quy tắc xử lý lỗi riêng.

Runner là nơi lệnh thực sự được thực thi. GitLab điều phối job, còn runner cung cấp tài nguyên như CPU, bộ nhớ, hệ điều hành, công cụ build và kết nối mạng. Runner có thể được cấu hình ở cấp instance, group hoặc project; có thể dùng executor như Shell, Docker hoặc Kubernetes. Nếu job yêu cầu tag mà không runner khả dụng nào đáp ứng, job sẽ nằm ở trạng thái pending. Nếu cấu hình `image`, cần dùng executor hỗ trợ môi trường container như Docker hoặc Kubernetes; Shell executor không tự tạo container theo trường `image`.

Một job thường có các phần:

- `stage`: giai đoạn mà job thuộc về.
- `image`: môi trường container để chạy lệnh, nếu executor hỗ trợ.
- `before_script`: lệnh chuẩn bị chạy trước `script`.
- `script`: các lệnh chính của công việc.
- `after_script`: lệnh dọn dẹp hoặc xử lý sau script.
- `artifacts` và `cache`: cách lưu đầu ra cần chuyển tiếp hoặc dữ liệu giúp lần chạy sau nhanh hơn.
- `rules`, `needs`, `when`, `allow_failure`: điều kiện chạy, quan hệ phụ thuộc và cách xử lý kết quả.

Trạng thái job như `pending`, `running`, `success`, `failed`, `canceled` hoặc `skipped` giúp nhóm phát triển xác định pipeline đang chờ runner, đang thực thi hay đã gặp lỗi.

## 3. Điều khiển luồng bằng workflow, rules và needs

`workflow: rules` quyết định có tạo pipeline cho sự kiện hiện tại hay không. `rules` ở cấp job quyết định job có được đưa vào pipeline hay không và có chạy tự động, thủ công hoặc trong điều kiện nào. Các rule được xét từ trên xuống; rule phù hợp đầu tiên quyết định kết quả.

Ví dụ, dự án có thể ưu tiên merge request pipeline, chạy pipeline cho tag và tránh tạo đồng thời một branch pipeline khi nhánh đó đã có merge request mở:

```yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_COMMIT_TAG'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH && $CI_OPEN_MERGE_REQUESTS'
      when: never
    - if: '$CI_COMMIT_BRANCH'
```

Trong ví dụ này, pipeline của merge request được chấp nhận trước. Pipeline của tag cũng được chấp nhận. Với một nhánh đang có merge request mở, rule thứ ba bỏ qua pipeline phát sinh từ push lên nhánh để hạn chế chạy trùng; pipeline của merge request vẫn được tạo. Những nhánh còn lại được phép tạo pipeline.

Một số biến có sẵn thường dùng trong điều kiện:

| Biến | Ý nghĩa |
| --- | --- |
| `CI_PIPELINE_SOURCE` | Nguồn tạo pipeline, ví dụ `push`, `merge_request_event`, `schedule` hoặc `web`. |
| `CI_COMMIT_BRANCH` | Tên nhánh của commit khi pipeline chạy trên nhánh. |
| `CI_COMMIT_TAG` | Tên tag khi pipeline chạy cho tag. |
| `CI_DEFAULT_BRANCH` | Tên nhánh mặc định của repository. |
| `CI_COMMIT_SHORT_SHA` | SHA rút gọn của commit hiện tại. |
| `CI_OPEN_MERGE_REQUESTS` | Thông tin các merge request đang mở liên quan đến nhánh. |

`needs` khai báo job phụ thuộc vào job nào. Khi dùng `needs`, pipeline có thể vận hành theo đồ thị phụ thuộc (DAG): một job bắt đầu ngay khi các job được khai báo trong `needs` hoàn tất, thay vì phải chờ toàn bộ stage trước đó. `needs` cũng có thể chỉ rõ artifact cần tải từ job phụ thuộc. Chỉ nên khai báo quan hệ thật sự cần thiết để đồ thị dễ hiểu và tránh cho job chạy trước khi đầu vào của nó sẵn sàng.

Ví dụ:

```yaml
deploy_staging:
  stage: deploy
  needs:
    - job: build
      artifacts: true
  script:
    - ./scripts/deploy.sh staging dist/
```

Job `deploy_staging` cần đầu ra của `build`. GitLab tải artifact từ job đó để script triển khai sử dụng thư mục `dist/`.

## 4. Kiểm tra mã nguồn và tạo gói phát hành

Các bước kiểm tra nên phát hiện lỗi sớm, trước khi nhóm dành tài nguyên cho việc đóng gói hoặc triển khai. Tùy loại dự án, pipeline có thể gồm:

1. **Kiểm tra định dạng và chất lượng mã:** formatter, linter, kiểm tra kiểu dữ liệu và quy ước lập trình.
2. **Kiểm thử đơn vị:** xác minh từng hàm hoặc thành phần nhỏ hoạt động theo mong đợi.
3. **Kiểm thử tích hợp:** kiểm tra sự phối hợp giữa các thành phần, dịch vụ hoặc cơ sở dữ liệu.
4. **Kiểm thử đầu cuối:** mô phỏng hành vi của người dùng qua các luồng chính.
5. **Kiểm tra bảo mật và phụ thuộc:** tìm lỗ hổng đã biết, secret bị đưa nhầm vào mã nguồn hoặc cấu hình không an toàn.
6. **Build:** biên dịch hoặc tạo đầu ra có thể triển khai, chẳng hạn thư mục static, gói nhị phân hoặc container image.

Mỗi loại kiểm tra nên có job và log riêng để người phát triển biết bước nào thất bại. Một kiểm tra bắt buộc thất bại thường làm pipeline thất bại và ngăn các bước phát hành tiếp tục. Với một kiểm tra mang tính thông tin, nhóm có thể đặt `allow_failure: true`, nhưng cần hiểu rằng job đó sẽ không còn là cổng chặn phát hành.

Build nên tạo đầu ra có thể nhận diện theo commit hoặc phiên bản. Với ứng dụng web, đầu ra có thể là thư mục `dist/`; với ứng dụng backend, có thể là file JAR, binary hoặc gói triển khai; với ứng dụng container, đầu ra có thể là image được đẩy lên Container Registry. Khi có thể, hãy build một lần rồi đưa cùng một artifact qua các môi trường. Nếu staging và production được build lại độc lập, hai môi trường có thể nhận các gói khác nhau dù cùng xuất phát từ một commit.

## 5. Artifact và cache

Artifact và cache đều lưu dữ liệu giữa các job hoặc lần chạy, nhưng phục vụ hai mục đích khác nhau:

| Tiêu chí | Artifact | Cache |
| --- | --- | --- |
| Mục đích | Lưu đầu ra của job để tải xuống, kiểm tra hoặc chuyển cho job sau. | Tăng tốc bằng cách tái sử dụng dữ liệu có thể tạo lại. |
| Ví dụ | `dist/`, file nhị phân, báo cáo kiểm thử. | Cache tải package của npm, pip hoặc Maven. |
| Tính tin cậy | Là đầu ra gắn với lần chạy cụ thể; có thời hạn lưu theo cấu hình. | Có thể bị thay thế hoặc không tồn tại; job phải chạy đúng khi cache bị thiếu. |
| Cách dùng | Dùng `artifacts` và `needs` hoặc cơ chế tải artifact. | Dùng `cache` với key và đường dẫn phù hợp. |

Không nên dùng cache làm kênh chuyển giao gói phát hành vì cache có thể không được khôi phục. Ngược lại, không cần lưu mọi thư mục phụ thuộc như artifact nếu mục tiêu chỉ là giảm thời gian tải lại. Cache cần có key phù hợp, thường dựa trên lockfile, để thay đổi phiên bản phụ thuộc tạo ra cache mới. Pipeline phải vẫn chạy đúng khi cache rỗng hoặc bị xóa.

Ví dụ lưu gói build:

```yaml
build:
  stage: package
  script:
    - npm run build
  artifacts:
    name: "app-$CI_COMMIT_SHORT_SHA"
    paths:
      - dist/
    expire_in: 1 week
```

Artifact ở đây chứa thư mục `dist/` và tên gắn với commit. Thời hạn một tuần chỉ là ví dụ; cần điều chỉnh theo thời gian review, phát hành và yêu cầu lưu trữ của dự án. Với gói cần tồn tại lâu dài hoặc được triển khai nhiều lần, có thể đẩy package hoặc container image vào registry và tham chiếu bằng phiên bản bất biến hoặc digest.

## 6. Triển khai qua môi trường và bảo vệ secrets

Môi trường triển khai biểu diễn nơi ứng dụng đang chạy, ví dụ `development`, `staging` và `production`. GitLab environment giúp theo dõi deployment theo môi trường, commit và pipeline. Một luồng phổ biến là triển khai tự động lên staging sau khi build trên nhánh mặc định, kiểm tra ứng dụng tại staging, rồi yêu cầu người có quyền xác nhận trước khi triển khai production từ tag phát hành.

Job triển khai thường cần:

- Artifact hoặc image đã được tạo ở bước build.
- Thông tin đích triển khai và công cụ cần thiết.
- Quyền truy cập được cấp cho runner hoặc job.
- Environment phù hợp để theo dõi lịch sử deployment.
- Quy tắc xác định khi nào triển khai tự động và khi nào cần thao tác thủ công.

Thông tin nhạy cảm như token, mật khẩu, khóa SSH và thông tin đăng nhập registry phải được lưu trong CI/CD variables hoặc secret manager được tích hợp. Không commit secret vào repository, không ghi secret ra log và không truyền secret qua artifact. Với biến trong GitLab, hãy cân nhắc bật `masked` và `protected`, đặt environment scope phù hợp và giới hạn người có quyền sửa biến. Biến `protected` chỉ được cung cấp cho pipeline chạy trên ref được bảo vệ; vì vậy cần bảo vệ nhánh hoặc tag phát hành tương ứng. Có thể bảo vệ environment production để giới hạn ai được triển khai.

Job thủ công có thể tạo một điểm xác nhận trước phát hành:

```yaml
deploy_production:
  stage: deploy
  script:
    - ./scripts/deploy.sh production dist/
  environment:
    name: production
  rules:
    - if: '$CI_COMMIT_TAG'
      when: manual
      allow_failure: false
```

`when: manual` yêu cầu người dùng kích hoạt job. `allow_failure: false` làm cho job thủ công trở thành bước cần hoàn tất để pipeline được xem là thành công. Quyền kích hoạt thực tế còn phụ thuộc quyền project, cấu hình protected environment và chính sách phê duyệt của nhóm.

Triển khai cần có phương án xử lý khi phiên bản mới gặp lỗi. Tùy kiến trúc, nhóm có thể triển khai lại artifact của phiên bản ổn định trước, chuyển traffic về phiên bản cũ hoặc thực hiện rollback bằng công cụ của nền tảng. Cần lưu lại phiên bản đã triển khai để việc khôi phục có thể xác định chính xác gói nào cần dùng.

## 7. Ví dụ pipeline hoàn chỉnh

Ví dụ dưới đây mô tả một ứng dụng Node.js có các script `lint`, `test` và `build` trong `package.json`, tạo đầu ra ở `dist/` và có script triển khai tại `scripts/deploy.sh`. Các tên lệnh và đường dẫn là giả định minh họa; cần thay bằng lệnh thực tế của repository. Job triển khai cũng cần image và công cụ phù hợp với nền tảng đích.

```yaml
stages:
  - verify
  - test
  - package
  - deploy

workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_COMMIT_TAG'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH && $CI_OPEN_MERGE_REQUESTS'
      when: never
    - if: '$CI_COMMIT_BRANCH'

.node_job:
  image: node:22-alpine
  before_script:
    - npm ci --cache .npm --prefer-offline
  cache:
    key:
      files:
        - package-lock.json
    paths:
      - .npm/

lint:
  extends: .node_job
  stage: verify
  script:
    - npm run lint

unit_test:
  extends: .node_job
  stage: test
  script:
    - npm test

build:
  extends: .node_job
  stage: package
  script:
    - npm run build
  artifacts:
    name: "app-$CI_COMMIT_SHORT_SHA"
    paths:
      - dist/
    expire_in: 1 week

deploy_staging:
  stage: deploy
  image: alpine:3.21
  needs:
    - job: build
      artifacts: true
  script:
    - ./scripts/deploy.sh staging dist/
  environment:
    name: staging
    url: https://staging.example.com
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'

deploy_production:
  stage: deploy
  image: alpine:3.21
  needs:
    - job: build
      artifacts: true
  script:
    - ./scripts/deploy.sh production dist/
  environment:
    name: production
  rules:
    - if: '$CI_COMMIT_TAG'
      when: manual
      allow_failure: false
```

Trong cấu hình này:

- `stages` sắp xếp các giai đoạn theo thứ tự kiểm tra, kiểm thử, đóng gói và triển khai.
- `.node_job` là job ẩn dùng làm mẫu chung. Các job kế thừa nó dùng Node.js, cài phụ thuộc và chia sẻ cache npm dựa trên `package-lock.json`.
- `lint` và `unit_test` kiểm tra chất lượng trước khi build. Nếu một job bắt buộc thất bại, các bước phát hành tiếp theo không được thực hiện theo luồng mặc định.
- `build` tạo `dist/` và lưu thành artifact có tên gắn với commit.
- `deploy_staging` chỉ được đưa vào pipeline của nhánh mặc định. `needs` yêu cầu artifact của `build` để triển khai.
- `deploy_production` chỉ xuất hiện trong pipeline của tag và cần người dùng kích hoạt thủ công.
- `CI_COMMIT_SHORT_SHA`, `CI_COMMIT_TAG` và `CI_DEFAULT_BRANCH` là các biến predefined của GitLab.

Trong môi trường thực tế, `alpine:3.21` chỉ là image ví dụ. Nếu script triển khai cần SSH, `curl`, `bash`, `kubectl`, Helm hoặc công cụ riêng của nhà cung cấp cloud, hãy chọn image có sẵn các công cụ đó hoặc cài đặt chúng trong job. Các thông tin xác thực phải được lấy từ biến bảo mật được cấu hình trong GitLab; script không nên chứa khóa hoặc token cố định.

## 8. Theo dõi pipeline theo từng loại thay đổi

Với cấu hình ví dụ trên, có thể đọc hành vi pipeline theo ba tình huống chính:

| Tình huống | Các job dự kiến | Kết quả phát hành |
| --- | --- | --- |
| Merge request được tạo hoặc cập nhật | `lint`, `unit_test`, `build` | Không triển khai staging hoặc production. Kết quả pipeline hỗ trợ quyết định merge. |
| Push lên nhánh mặc định, không có merge request mở | `lint`, `unit_test`, `build`, `deploy_staging` | Tự động triển khai artifact lên staging nếu các bước trước thành công. |
| Push một tag | `lint`, `unit_test`, `build`, `deploy_production` | Production chờ người có quyền kích hoạt job thủ công. |

Để pipeline merge request thực sự bảo vệ chất lượng mã, nhóm cần bật cấu hình merge request pipeline phù hợp và đặt chính sách yêu cầu pipeline thành công trước khi merge. Job triển khai production cũng cần được giới hạn bằng quyền truy cập và protected environment; `when: manual` tự nó không thay thế việc quản lý quyền.

Sau khi pipeline chạy, trang pipeline cung cấp trạng thái tổng thể và đồ thị job. Mở log của job thất bại để xác định lệnh, biến hoặc phụ thuộc gây lỗi. Khi điều tra, nên phân biệt lỗi cấu hình YAML, lỗi runner, lỗi script, lỗi kiểm thử và lỗi quyền truy cập vì mỗi nhóm có cách xử lý khác nhau.

## 9. Xử lý các lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Pipeline không được tạo | `workflow: rules` không khớp sự kiện hoặc rule loại pipeline. | Kiểm tra `CI_PIPELINE_SOURCE`, nhánh/tag và thứ tự các rule. |
| Job ở trạng thái pending lâu | Không có runner khả dụng, runner bị pause hoặc tag không khớp. | Kiểm tra runner được gán cho project, trạng thái runner và `tags` của job. |
| Job báo lỗi cấu hình | YAML sai cú pháp hoặc trường cấu hình không hợp lệ. | Dùng CI Lint trong GitLab và xem vị trí lỗi được báo. |
| Lệnh build không tìm thấy | Image thiếu runtime hoặc script phụ thuộc vào đường dẫn/công cụ chưa cài. | Kiểm tra `image`, `before_script`, quyền thực thi và working directory. |
| Job sau không tìm thấy file build | Artifact chưa được khai báo, hết hạn hoặc job sau không tải artifact. | Kiểm tra `artifacts.paths`, `expire_in` và `needs: artifacts`. |
| Pipeline chậm dù có cache | Cache key thay đổi liên tục, cache không được khôi phục hoặc job tải sai đường dẫn. | Kiểm tra key, paths và log cache; bảo đảm job vẫn chạy đúng khi cache trống. |
| Deploy bị từ chối quyền | Biến protected không có trong ref hiện tại hoặc người chạy không có quyền deploy. | Kiểm tra protected branch/tag, CI/CD variables và quyền của environment. |

Sau khi sửa lỗi, hãy chạy lại pipeline trên đúng loại sự kiện. Một lần chạy thành công trên nhánh thường không chứng minh rằng pipeline tag hoặc merge request cũng hoạt động, vì các biến và rule của từng nguồn có thể khác nhau.

## 10. Nguyên tắc thiết kế luồng CI/CD dễ vận hành

- Chia pipeline thành các job nhỏ có mục tiêu rõ ràng để log và trạng thái dễ đọc.
- Đặt kiểm tra nhanh ở đầu luồng để phát hiện lỗi trước khi build hoặc deploy.
- Dùng `rules` để thể hiện rõ job nào chạy trên merge request, nhánh mặc định và tag phát hành.
- Dùng `needs` khi muốn biểu diễn quan hệ phụ thuộc và chuyển artifact cụ thể giữa các job.
- Dùng artifact cho đầu ra cần kiểm tra hoặc triển khai; dùng cache cho dữ liệu có thể tạo lại nhằm tăng tốc.
- Gắn gói build với commit hoặc phiên bản, và ưu tiên đưa cùng một gói đã kiểm tra qua các môi trường.
- Lưu secrets trong cơ chế quản lý biến bảo mật, giới hạn phạm vi và quyền truy cập, đồng thời tránh để lộ chúng trong log.
- Bảo vệ môi trường production và xác định rõ ai có thể phê duyệt hoặc kích hoạt triển khai.
- Theo dõi lịch sử deployment và chuẩn bị cách khôi phục phiên bản ổn định khi phát hành gặp sự cố.

Khi các nguyên tắc này được thể hiện trong `.gitlab-ci.yml`, mỗi thay đổi mã nguồn sẽ đi qua một quy trình có thể quan sát và lặp lại: GitLab xác định pipeline phù hợp, runner thực thi các bước kiểm tra, job build tạo gói có thể truy vết, artifact được chuyển đến môi trường đích và các cổng kiểm soát quyết định thời điểm phát hành.
