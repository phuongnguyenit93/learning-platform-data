# Phân biệt đầu vào cấu hình với biến tạo khi job đang chạy

Trong GitLab CI/CD, một pipeline có thể nhận tham số cấu hình trước khi được tạo, sử dụng biến môi trường khi job thực thi và sinh thêm dữ liệu trong quá trình chạy. Ba nhóm này có thời điểm tồn tại và phạm vi sử dụng khác nhau. Nhầm lẫn giữa chúng dễ dẫn đến lỗi như dùng một biến chưa được tạo trong `rules`, mong đợi lệnh `export` truyền dữ liệu sang job khác hoặc dùng artifact để lưu thông tin nhạy cảm.

Đầu vào cấu hình (input) cung cấp giá trị cho cấu hình pipeline hoặc CI/CD component trước khi các job chạy. Biến môi trường (variable) cung cấp giá trị cho job trong môi trường thực thi. Một job cũng có thể tạo ra giá trị mới; nếu cần truyền giá trị đó sang job khác, phải dùng cơ chế trao đổi dữ liệu như dotenv report artifact.

## 1. Ba thời điểm cần phân biệt

Một pipeline có thể được nhìn theo ba thời điểm:

```mermaid
flowchart TD
    A["Người gọi cung cấp input"] --> B["GitLab xử lý cấu hình và include"]
    B --> C["Tạo pipeline graph: stages, jobs, rules"]
    C --> D["Runner khởi chạy job"]
    D --> E["Job nhận variables trong môi trường"]
    E --> F["Script tạo giá trị mới"]
    F --> G["Ghi dotenv report artifact"]
    G --> H["Job phụ thuộc tải artifact và nhận biến"]
```

| Thời điểm | Dữ liệu | Có thể dùng cho việc gì? |
|---|---|---|
| Trước khi pipeline được tạo | Input cấu hình, biến có sẵn ở giai đoạn đánh giá cấu hình | Tham số hóa cấu hình dùng chung, chọn môi trường, xác định giá trị được chèn vào cấu hình. |
| Khi job bắt đầu và đang chạy | Biến môi trường của job | Cấu hình công cụ, truyền tham số cho script, kết nối dịch vụ. |
| Sau khi script tạo ra giá trị | Biến hoặc file do job sinh | Dùng tiếp trong chính job; truyền sang job sau bằng dotenv/artifact hoặc storage phù hợp. |

Điểm quan trọng là GitLab tạo đồ thị pipeline trước khi Runner thực thi script. Vì vậy, dữ liệu chỉ được tạo trong script không thể quay ngược thời gian để quyết định job nào được thêm vào pipeline hoặc pipeline đã được tạo theo cấu hình nào.

## 2. Đầu vào cấu hình là gì?

GitLab hỗ trợ khai báo inputs cho cấu hình CI/CD có thể tái sử dụng, chẳng hạn CI/CD component hoặc file cấu hình được include. Inputs tạo thành giao diện tham số rõ ràng: người sử dụng cấu hình truyền giá trị, còn tác giả cấu hình khai báo tên, kiểu dữ liệu, giá trị mặc định và các ràng buộc.

Ví dụ một file cấu hình triển khai dùng lại được:

```yaml
spec:
  inputs:
    environment:
      description: "Môi trường đích"
      default: staging
      options:
        - staging
        - production
    deploy-stage:
      description: "Stage chạy job triển khai"
      default: deploy
---

deploy_application:
  stage: $[[ inputs.deploy-stage ]]
  environment:
    name: $[[ inputs.environment ]]
  variables:
    TARGET_ENV: "$[[ inputs.environment ]]"
  script:
    - ./ci/deploy.sh "$TARGET_ENV"
```

Phần `spec:inputs` mô tả hai tham số. `environment` chỉ nhận `staging` hoặc `production`; nếu người gọi không truyền giá trị, input dùng mặc định `staging`. `deploy-stage` cho phép chọn stage, mặc định là `deploy`. Dấu phân cách `---` tách phần khai báo spec khỏi phần cấu hình CI/CD.

Biểu thức `$[[ inputs.environment ]]` được GitLab nội suy khi xử lý cấu hình. Trong ví dụ, giá trị input được đưa vào tên environment và được ánh xạ thành biến `TARGET_ENV` để script sử dụng. Việc ánh xạ này là chủ động; bản thân input không tự động trở thành biến môi trường của shell.

Một file cấu hình chính có thể truyền input khi include file trên:

```yaml
stages:
  - verify
  - deploy

include:
  - local: '/ci/deploy-template.yml'
    inputs:
      environment: staging
      deploy-stage: deploy
```

Tên file và stage trong ví dụ là minh họa. Repository phải có file được include và phải khai báo stage tương ứng. Khi dùng component từ project hoặc registry, cách tham chiếu component và phiên bản sẽ theo địa chỉ component đang sử dụng.

### Input có kiểu và ràng buộc

Inputs có thể khai báo kiểu để GitLab kiểm tra giá trị khi xử lý cấu hình. Tùy mục đích, có thể dùng `string`, `number`, `boolean` hoặc `array`, đồng thời đặt `default`, `options`, `regex` và `description` phù hợp.

Ví dụ:

```yaml
spec:
  inputs:
    replicas:
      type: number
      default: 2
    run-smoke-test:
      type: boolean
      default: true
    region:
      type: string
      options: [ap-southeast-1, ap-northeast-1]
      default: ap-southeast-1
    image-tag:
      type: string
      regex: '^[a-zA-Z0-9._-]+$'
---

deploy:
  script:
    - ./ci/deploy.sh
```

`type` kiểm tra kiểu dữ liệu; `options` giới hạn tập giá trị; `regex` kiểm tra chuỗi theo mẫu. Các ràng buộc giúp phát hiện input không hợp lệ ngay khi GitLab xử lý cấu hình thay vì đợi job chạy mới phát hiện lỗi.

### Input và variable có mục đích khác nhau

Input là tham số của cấu hình, được thay thế trong quá trình xử lý pipeline configuration. Variable là dữ liệu được đưa vào môi trường của job. Nếu script cần đọc giá trị input như một biến shell, hãy ánh xạ input vào `variables` như ví dụ `TARGET_ENV`.

Input phù hợp với các giá trị có ý nghĩa như một phần giao diện cấu hình: tên môi trường, stage, phiên bản component, số replica hoặc tùy chọn bật/tắt một phần cấu hình. Variable phù hợp với dữ liệu cần có trong môi trường chạy: đường dẫn, endpoint, tham số runtime hoặc credential được cấp từ nơi quản lý bí mật.

## 3. Biến môi trường trong GitLab CI/CD

Variable là cặp tên–giá trị được cung cấp cho job. Runner đưa các biến phù hợp vào môi trường của tiến trình chạy script. Trong YAML, có thể khai báo biến ở cấp pipeline hoặc cấp job:

```yaml
variables:
  APP_ENV: "test"
  LOG_LEVEL: "info"

unit_tests:
  stage: verify
  variables:
    TEST_WORKERS: "4"
  script:
    - echo "Environment: $APP_ENV"
    - echo "Workers: $TEST_WORKERS"
    - npm test
```

`APP_ENV` và `LOG_LEVEL` được khai báo ở cấp cao nhất nên là giá trị mặc định cho các job; `TEST_WORKERS` chỉ thuộc job `unit_tests`. Giá trị biến có thể bị ghi đè bởi biến cùng tên ở một nguồn có mức ưu tiên cao hơn theo quy tắc precedence của GitLab.

### Các nguồn biến thường gặp

| Nguồn | Phạm vi | Ví dụ |
|---|---|---|
| Predefined variables | GitLab cung cấp theo ngữ cảnh pipeline/job. | `CI_COMMIT_SHA`, `CI_PIPELINE_ID`, `CI_PROJECT_PATH`. |
| Project variables | Các job trong project theo phạm vi và điều kiện bảo vệ. | `TEST_API_URL`, `DEPLOY_TOKEN`. |
| Group hoặc instance variables | Nhiều project được quản lý chung có thể sử dụng. | `REGISTRY_MIRROR`, `ORG_PROXY`. |
| YAML `variables` | Pipeline hoặc job theo vị trí khai báo. | `APP_ENV`, `LOG_LEVEL`. |
| Variables truyền khi chạy pipeline | Giá trị được người dùng hoặc API truyền khi tạo pipeline, theo quyền và chính sách. | `RUN_SMOKE_TEST=true`. |
| Runner variables | Giá trị do cấu hình môi trường runner cung cấp. | Đường dẫn công cụ hoặc thông tin môi trường runner. |
| Dotenv report | Giá trị được job trước tạo và truyền qua artifact. | `APP_VERSION` được sinh từ commit. |

GitLab có thứ tự ưu tiên riêng khi cùng tên biến xuất hiện ở nhiều nguồn. Vì vậy, không nên giả định giá trị trong `.gitlab-ci.yml` luôn thắng giá trị từ project, group, pipeline hoặc policy. Khi một job nhận giá trị ngoài dự kiến, hãy kiểm tra nguồn khai báo, phạm vi áp dụng và precedence của phiên bản GitLab đang dùng.

### Biến predefined có các giai đoạn tồn tại khác nhau

Không phải biến predefined nào cũng sẵn có ở mọi thời điểm. GitLab phân loại biến theo giai đoạn như pre-pipeline, pipeline và job-only. Ví dụ, biến pre-pipeline có thể dùng trong một số quyết định chọn cấu hình; biến job-only chỉ tồn tại khi job được thực thi.

Do đó, hãy kiểm tra giai đoạn tồn tại của biến trước khi sử dụng nó trong `include`, `workflow:rules`, `rules` hoặc `script`. Một biến chỉ xuất hiện khi job đã chạy không thể dùng để quyết định job có được tạo trong pipeline hay không.

## 4. Biến tạo bên trong script chỉ tồn tại trong tiến trình của job

Trong shell, có thể tạo biến hoặc export biến khi job chạy:

```yaml
build_app:
  stage: build
  script:
    - APP_VERSION="1.4.${CI_PIPELINE_IID}"
    - export BUILD_LABEL="${CI_COMMIT_SHORT_SHA}"
    - echo "Version: $APP_VERSION"
    - echo "Label: $BUILD_LABEL"
    - npm run build
```

Các biến `APP_VERSION` và `BUILD_LABEL` được tạo trong shell của job. Chúng có thể được các lệnh tiếp theo trong cùng script sử dụng. Chúng không tự động được lưu lại trong GitLab, không sửa cấu hình pipeline và không tự xuất hiện trong môi trường của job khác.

Mỗi job có môi trường thực thi riêng. Ngay cả khi hai job chạy trên cùng một runner hoặc cùng node, không nên dựa vào việc chúng dùng chung shell process. Biến shell cục bộ và lệnh `export` chỉ có hiệu lực trong tiến trình hiện tại cùng các tiến trình con được tạo từ nó.

### Phân biệt biến shell với biến GitLab YAML

Hai đoạn dưới đây có ý nghĩa khác nhau:

```yaml
variables:
  APP_MODE: "test"
```

```yaml
script:
  - export APP_MODE="test"
```

Đoạn đầu khai báo một GitLab CI/CD variable trong cấu hình job/pipeline. Đoạn sau tạo biến shell khi script thực thi. Dù cả hai có thể làm cho lệnh shell đọc được `$APP_MODE`, thời điểm tạo, phạm vi và khả năng truyền sang job khác khác nhau.

## 5. Truyền biến được tạo khi chạy sang job khác bằng dotenv artifact

Nếu một job tạo giá trị mà job sau cần dùng, có thể ghi giá trị đó vào file dotenv và khai báo file bằng `artifacts:reports:dotenv`.

```yaml
stages:
  - prepare
  - build

prepare_version:
  stage: prepare
  script:
    - APP_VERSION="1.4.${CI_PIPELINE_IID}"
    - printf 'APP_VERSION=%s\n' "$APP_VERSION" > build.env
  artifacts:
    reports:
      dotenv: build.env

build_app:
  stage: build
  needs:
    - job: prepare_version
      artifacts: true
  script:
    - echo "Building version $APP_VERSION"
    - npm run build
```

Luồng dữ liệu:

1. `prepare_version` tạo biến `APP_VERSION` trong shell của job.
2. Script ghi cặp `APP_VERSION=value` vào file `build.env` theo định dạng dotenv.
3. GitLab lưu file dưới dạng dotenv report artifact của job.
4. `build_app` khai báo dependency với `needs` và tải artifact từ `prepare_version`.
5. GitLab đưa biến trong dotenv report vào môi trường của job nhận, nên script có thể đọc `$APP_VERSION`.

Dotenv report phù hợp để truyền giá trị dạng chuỗi như version, image tag, tên gói hoặc endpoint tạm. Nó không phải cơ chế truyền file build; dùng artifact thông thường cho file và thư mục đầu ra.

### Điều dotenv không làm

Giá trị được tạo sau khi job chạy không thể thay đổi pipeline graph đã được tạo. Vì vậy, biến trong dotenv report không thể dùng để quyết định `workflow:rules`, `rules`, `include`, tên job hoặc stage của chính pipeline đang chạy. Những quyết định đó được xử lý trước khi job tạo ra dotenv file.

Dotenv cũng không phải nơi lưu bí mật. File report là artifact được truyền đến job khác theo cấu hình; không ghi password, access token, private key hoặc dữ liệu nhạy cảm vào đó. Hãy dùng CI/CD variables hoặc secret manager được hỗ trợ để cấp bí mật cho job cần sử dụng.

## 6. Các cách truyền dữ liệu giữa job và lựa chọn đúng cơ chế

Không phải mọi dữ liệu sinh ra trong job đều nên trở thành biến môi trường. Chọn cơ chế theo dạng dữ liệu và vòng đời cần thiết:

| Nhu cầu | Cơ chế | Ví dụ |
|---|---|---|
| Truyền một số giá trị dạng chuỗi cho job sau | Dotenv report artifact | `APP_VERSION`, `IMAGE_TAG`, `PACKAGE_NAME`. |
| Chuyển file hoặc thư mục đầu ra | Job artifacts | `dist/`, báo cáo test, file nhị phân. |
| Tái sử dụng dependency có thể tải/tạo lại | Cache | Thư mục package manager hoặc compiler cache. |
| Lưu image hoặc gói để sử dụng ngoài pipeline | Container registry hoặc package registry | Docker image, package đã đóng gói. |
| Lưu dữ liệu cần chia sẻ lâu dài | Object storage hoặc hệ thống lưu trữ phù hợp | Bộ dữ liệu test lớn hoặc kết quả phân tích. |
| Cấp credential cho job | CI/CD variables hoặc secret manager | Deploy token, database password, cloud credential. |

Cache nhằm tăng tốc và có thể bị xóa hoặc không được khôi phục trong một lần chạy. Không dùng cache làm nguồn duy nhất cho file bắt buộc để triển khai. Artifact phù hợp với đầu ra cần gắn với job/pipeline; registry hoặc storage phù hợp với dữ liệu cần có vòng đời riêng.

## 7. Inputs, variables và secrets

Input thường mô tả tham số của cấu hình; variable cung cấp dữ liệu cho tiến trình; secret là dữ liệu nhạy cảm cần được quản lý đặc biệt. Ba khái niệm này không thể thay thế tùy tiện cho nhau.

| Tiêu chí | Input cấu hình | Variable | Secret |
|---|---|---|---|
| Mục đích | Tham số hóa cấu hình pipeline/component. | Cung cấp giá trị cho môi trường thực thi. | Cấp dữ liệu xác thực hoặc bí mật cho tiến trình được phép. |
| Thời điểm | Khi GitLab xử lý cấu hình trước khi job chạy. | Theo giai đoạn và phạm vi biến; biến job được đưa vào môi trường lúc thực thi. | Được cấp theo chính sách secret/variable cho job cần dùng. |
| Kiểm tra | Có thể khai báo type, options, regex và default. | Có thể kiểm soát qua nguồn, phạm vi và precedence. | Có thể dùng masked/protected hoặc secret provider theo khả năng nền tảng. |
| Truyền giữa job | Không phải kênh truyền output runtime. | Dùng dotenv report hoặc cơ chế khác nếu giá trị được tạo trong job. | Không truyền qua dotenv/artifact; cấp lại an toàn cho từng job cần dùng. |

Không đặt password hoặc token thật trong `spec:inputs`, vì giá trị input thuộc cấu hình được xử lý và có thể xuất hiện trong nội dung cấu hình đã mở rộng hoặc thông tin pipeline. Không ghi secret vào YAML, log, dotenv report hoặc artifact. Dùng CI/CD variables masked/protected hoặc secret manager phù hợp với hạ tầng.

Masking chỉ hỗ trợ che giá trị trong log theo quy tắc của GitLab; nó không ngăn script hoặc tiến trình được cấp biến đọc giá trị đó. Chỉ đưa secret vào job đáng tin cậy, giới hạn branch/tag được phép nhận secret và không in toàn bộ môi trường bằng `env` hay `printenv`.

## 8. Ví dụ tổng hợp: input chọn môi trường, dotenv tạo image tag

Ví dụ này kết hợp hai giai đoạn dữ liệu: input chọn môi trường triển khai trước khi pipeline được tạo; job chuẩn bị sinh image tag trong khi pipeline chạy và truyền tag sang job build.

File `/ci/release-template.yml`:

```yaml
spec:
  inputs:
    target-environment:
      default: staging
      options: [staging, production]
---

prepare_image_tag:
  stage: prepare
  script:
    - IMAGE_TAG="${CI_COMMIT_SHORT_SHA}-${CI_PIPELINE_IID}"
    - printf 'IMAGE_TAG=%s\n' "$IMAGE_TAG" > image.env
  artifacts:
    reports:
      dotenv: image.env

build_image:
  stage: build
  needs:
    - job: prepare_image_tag
      artifacts: true
  variables:
    TARGET_ENV: "$[[ inputs.target-environment ]]"
  script:
    - echo "Building $IMAGE_TAG for $TARGET_ENV"
    - docker build --tag "$CI_REGISTRY_IMAGE:$IMAGE_TAG" .
```

File `.gitlab-ci.yml` chính:

```yaml
stages:
  - prepare
  - build

include:
  - local: '/ci/release-template.yml'
    inputs:
      target-environment: staging
```

Ví dụ giả định runner có Docker executor hoặc môi trường hỗ trợ lệnh build image, biến registry được cấu hình và project có quyền push image nếu bổ sung bước publish. `target-environment` được chốt khi GitLab xử lý include; `IMAGE_TAG` chỉ được tạo sau khi `prepare_image_tag` chạy. `build_image` nhận cả hai theo hai cơ chế khác nhau: `TARGET_ENV` từ input được nội suy vào cấu hình, còn `IMAGE_TAG` đến từ dotenv artifact.

Không thể dùng `IMAGE_TAG` do job đầu sinh ra để đổi tên job hoặc chọn `rules` của job sau trong cùng pipeline. Nếu cần một quyết định ảnh hưởng đến cấu trúc pipeline, hãy xác định dữ liệu đó trước khi pipeline được tạo hoặc dùng cơ chế tạo downstream/child pipeline với cấu hình được sinh ra theo thiết kế phù hợp.

## 9. Những nhầm lẫn thường gặp

- **Cho rằng input tự động là biến môi trường**: input được nội suy vào cấu hình; muốn script đọc được, ánh xạ nó vào `variables`.
- **Cho rằng `export` truyền biến sang job kế tiếp**: export chỉ áp dụng cho shell hiện tại và tiến trình con; dùng dotenv report hoặc cơ chế trao đổi dữ liệu.
- **Dùng biến sinh trong script cho `rules`**: pipeline graph được tạo trước khi script chạy, nên biến runtime không thể quyết định job có xuất hiện hay không.
- **Dùng dotenv để truyền file build**: dotenv chỉ truyền các cặp tên–giá trị; dùng artifact thông thường để truyền file/thư mục.
- **Dùng dotenv để chuyển secret**: artifact có thể được job khác tải; cấp secret qua CI/CD variables hoặc secret manager.
- **Coi cache như đầu ra bắt buộc**: cache có thể không có ở lần chạy sau; dùng artifact hoặc registry cho dữ liệu cần thiết.
- **Không xét precedence của variables**: giá trị cùng tên từ nguồn có ưu tiên cao hơn có thể ghi đè giá trị trong YAML.
- **Dùng biến job-only ở cấp cấu hình**: kiểm tra giai đoạn tồn tại của predefined variable trước khi dùng trong `include` hoặc rules.

## 10. Cách xác định dữ liệu nên được khai báo ở đâu

Khi thiết kế một pipeline mới, hãy tự trả lời các câu hỏi sau theo thứ tự:

1. Giá trị có cần được biết trước khi pipeline graph được tạo không? Nếu có, xem xét input cấu hình hoặc biến có sẵn ở giai đoạn đánh giá cấu hình.
2. Giá trị có phải là tham số mà người dùng cấu hình hoặc component consumer cần truyền không? Nếu có, khai báo input với kiểu và ràng buộc phù hợp.
3. Giá trị có cần script đọc trong lúc job chạy không? Nếu có, cung cấp qua CI/CD variable, predefined variable hoặc ánh xạ input sang `variables`.
4. Giá trị chỉ được tạo sau khi job thực thi? Giữ nó trong shell nếu chỉ dùng tại chỗ; nếu job khác cần, ghi vào dotenv report hoặc lưu file thành artifact.
5. Dữ liệu có nhạy cảm không? Cấp qua secret manager hoặc CI/CD variables an toàn; không ghi vào input công khai, dotenv hay artifact.
6. Dữ liệu cần tồn tại lâu hơn pipeline không? Chọn registry hoặc storage có vòng đời và quyền truy cập phù hợp.

Khi debug, xác định thời điểm giá trị được tạo và nơi nó được đọc. Nếu giá trị đúng trong log của job tạo nhưng trống ở job sau, kiểm tra dotenv report, `needs`/artifact download và tên biến. Nếu giá trị không xuất hiện trong `rules`, hãy kiểm tra xem nó có tồn tại trước thời điểm GitLab tạo pipeline hay không.

## 11. Ghi nhớ

Input cấu hình là tham số được GitLab xử lý trước khi job chạy, thường dùng để tạo giao diện rõ ràng cho CI/CD component hoặc cấu hình dùng chung. Variable là giá trị được đưa vào môi trường job theo phạm vi và quy tắc ưu tiên của GitLab. Biến tạo bằng `export` chỉ tồn tại trong tiến trình của job; muốn truyền giá trị dạng chuỗi sang job sau, hãy dùng dotenv report artifact và khai báo dependency để tải nó. Dùng artifacts cho file đầu ra, cache cho dữ liệu có thể tái tạo và secret manager/CI/CD variables cho bí mật. Luôn chọn cơ chế theo thời điểm cần giá trị, phạm vi sử dụng và độ nhạy cảm của dữ liệu.
