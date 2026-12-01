# Mở rộng biến trong YAML, GitLab và shell

## Mục tiêu

Sau bài này, bạn có thể xác định một biến được xử lý ở giai đoạn nào trong pipeline GitLab CI/CD: khi GitLab đọc cấu hình, khi Runner chuẩn bị job hay khi shell thực thi `script`. Bạn sẽ biết cú pháp tham chiếu biến, cách truyền giá trị giữa các job, cách xử lý giá trị có khoảng trắng và cách tránh lộ secrets khi dùng biến.

Bài học thuộc module `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI`, nơi bạn thực hành thiết kế pipeline bằng `.gitlab-ci.yml`. Biến giúp tái sử dụng cấu hình giữa các job và môi trường, truyền thông tin commit hoặc branch, điều khiển `rules` và cung cấp cấu hình cho công cụ build. Muốn pipeline hoạt động đúng, bạn cần biết biến nào có sẵn ở từng thời điểm và thành phần nào chịu trách nhiệm mở rộng giá trị.

## Một biến có thể được mở rộng ở nhiều giai đoạn

Khi đọc một dòng như `IMAGE_REF: "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHORT_SHA"`, đừng mặc định YAML tự thay thế các biến. YAML chỉ phân tích cấu trúc và giá trị của tài liệu. Việc mở rộng biến do GitLab, GitLab Runner hoặc shell thực hiện tùy vị trí sử dụng.

| Giai đoạn | Thành phần xử lý | Ví dụ công việc |
| --- | --- | --- |
| Đọc YAML | YAML parser | Nhận diện chuỗi, số, boolean, list, mapping và cấu trúc `.gitlab-ci.yml`; không chạy shell. |
| Tạo pipeline và đánh giá cấu hình | GitLab | Đánh giá `workflow:rules`, `rules:if`, chọn job và xử lý biến ở những keyword GitLab hỗ trợ. |
| Chuẩn bị job | GitLab Runner | Mở rộng biến trong một số keyword Runner hỗ trợ, ví dụ image hoặc service name. |
| Thực thi lệnh | Shell của job | Mở rộng `$VAR`, `${VAR}`, command substitution và các biểu thức shell trong `script`. |

Không phải mọi keyword đều hỗ trợ biến hoặc dùng cùng một cơ chế mở rộng. Hãy kiểm tra tài liệu của keyword cụ thể nếu cần dùng biến trong `image`, `services`, `cache`, `artifacts`, `environment` hoặc `rules`. Biến chỉ có thể được mở rộng khi nó đã tồn tại ở giai đoạn mà thành phần xử lý cần giá trị đó.

## YAML lưu giá trị, không thực thi shell

Trong `.gitlab-ci.yml`, khai báo `variables` tạo các giá trị cấu hình được chuyển vào job. Ví dụ:

```yaml
variables:
  APP_NAME: "orders-api"
  BUILD_DIR: "dist"
  LOG_LEVEL: "info"

build_app:
  stage: build
  script:
    - mkdir -p "$BUILD_DIR"
    - echo "Building $APP_NAME"
    - npm run build
```

YAML parser đọc `"dist"` và `"orders-api"` như các chuỗi. Khi Runner thực thi `script`, shell mới thay `$BUILD_DIR` và `$APP_NAME` bằng giá trị tương ứng.

Đặt giá trị dạng chuỗi trong dấu nháy khi có thể gây nhầm lẫn với kiểu dữ liệu YAML. Ví dụ, dùng `"false"` nếu muốn biến môi trường chứa chuỗi `false`, không phải giá trị boolean YAML `false`.

```yaml
variables:
  FEATURE_ENABLED: "false"
  RETRY_COUNT: "3"
  RELEASE_CHANNEL: "stable"
```

Biến môi trường thường được truyền dưới dạng chuỗi. Nếu ứng dụng cần boolean hoặc số, hãy chuyển đổi và kiểm tra kiểu trong script hoặc chương trình sử dụng biến.

Một giá trị trong `variables` có thể tham chiếu biến khác ở những ngữ cảnh GitLab hỗ trợ mở rộng biến. Tuy nhiên, việc tham chiếu đó không chạy shell và không hỗ trợ mọi cú pháp shell. Với phép ghép phức tạp hoặc giá trị cần tính toán, hãy tạo biến dẫn xuất trong `script` ở thời điểm chạy job.

## Mở rộng trong cấu hình GitLab

GitLab đánh giá một số biến trước khi Runner bắt đầu thực thi job. Ví dụ, `workflow:rules` và `rules:if` có thể dùng predefined variables hoặc các CI/CD variables có sẵn ở thời điểm tạo pipeline.

```yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
    - when: never

stages:
  - verify

unit_tests:
  stage: verify
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
    - when: never
  script:
    - npm ci
    - npm test
```

Trong `rules:if`, GitLab so sánh giá trị biến để quyết định pipeline hoặc job có được tạo hay không. Biểu thức này không chạy trong shell. Vì vậy, không viết `$(command)` hoặc dùng cú pháp shell như `$(git rev-parse ...)` trong `rules:if` để mong GitLab thực thi lệnh.

Biến do một job tạo ra trong lúc chạy chưa thể ảnh hưởng đến việc GitLab chọn job của chính pipeline đó. GitLab đã xây dựng pipeline graph và đánh giá rules trước khi script bắt đầu.

### Biến trong keyword được Runner mở rộng

Một số keyword được mở rộng khi Runner chuẩn bị job. Ví dụ, job có thể chọn image theo biến đã được cung cấp:

```yaml
variables:
  NODE_IMAGE: "node:22-alpine"

test_app:
  stage: test
  image: "$NODE_IMAGE"
  script:
    - node --version
    - npm ci
    - npm test
```

Ở đây, `image` là trường cấu hình được Runner xử lý theo cơ chế mở rộng biến được hỗ trợ. Việc này không có nghĩa mọi chuỗi trong YAML đều được mở rộng tự động. Nếu biến chưa có ở giai đoạn Runner cần nó hoặc keyword không hỗ trợ mở rộng, giá trị có thể không được thay như bạn mong đợi.

Với các trường như `image` và `services`, cần phân biệt biến được mở rộng trước khi container được tạo với biến chỉ tồn tại bên trong container sau khi job bắt đầu. Một biến có thể dùng trong `script` nhưng không dùng được để chọn image nếu nó chỉ được tạo trong script.

## Mở rộng trong shell khi chạy `script`

Trong `script`, shell của Runner thực thi lệnh và xử lý biến theo cú pháp shell. Hai cách tham chiếu phổ biến là `$VARIABLE` và `${VARIABLE}`. Dạng có ngoặc nhọn hữu ích khi ghép biến với văn bản liền kề:

```yaml
variables:
  APP_NAME: "orders-api"

build_image:
  stage: build
  script:
    - IMAGE_TAG="${CI_COMMIT_SHORT_SHA}"
    - IMAGE_REF="${CI_REGISTRY_IMAGE}/${APP_NAME}:${IMAGE_TAG}"
    - echo "Building ${IMAGE_REF}"
    - docker build -t "${IMAGE_REF}" .
```

Shell thực hiện lần lượt các bước:

1. Đọc `CI_COMMIT_SHORT_SHA` từ môi trường job và gán vào `IMAGE_TAG`.
2. Ghép registry, tên ứng dụng và tag để tạo `IMAGE_REF`.
3. Thay `${IMAGE_REF}` bằng giá trị đã ghép khi chạy lệnh.
4. Truyền image reference đã hoàn chỉnh cho lệnh `docker build`.

Việc gán biến như `IMAGE_TAG=...` tạo biến shell cho các lệnh tiếp theo trong cùng ngữ cảnh script. Nếu cần dùng giá trị ở job khác, hãy truyền qua artifact, dotenv report hoặc một cơ chế lưu trữ/trao đổi phù hợp; biến shell không tự động đi sang job khác.

## Dùng dấu nháy đúng cách

Dấu nháy ảnh hưởng đến việc shell xử lý giá trị sau khi mở rộng:

| Cách viết | Hành vi trong shell |
| --- | --- |
| `"$VAR"` | Mở rộng biến và giữ toàn bộ kết quả thành một đối số, kể cả khi có khoảng trắng. |
| `'$VAR'` | Giữ nguyên ký tự `$VAR`, không mở rộng biến. |
| `$VAR` | Mở rộng biến; kết quả có thể bị tách thành nhiều đối số hoặc mở rộng wildcard. |
| `${VAR:-default}` | Dùng giá trị mặc định nếu biến chưa được đặt hoặc đang rỗng. |

Ví dụ, nếu `DEPLOY_DIR` là `/srv/apps/orders api`, lệnh sau giữ đường dẫn thành một đối số:

```bash
mkdir -p "$DEPLOY_DIR"
```

Nếu bỏ dấu nháy, shell có thể tách đường dẫn thành hai đối số `'/srv/apps/orders'` và `'api'`. Khi dùng biến chứa đường dẫn, tên branch, image reference hoặc giá trị có thể có khoảng trắng, hãy đặt biến trong dấu nháy kép.

Không dùng `eval` để ép shell mở rộng một chuỗi nhiều lần trừ khi bạn đã kiểm soát chặt nguồn dữ liệu. `eval` có thể biến nội dung biến thành lệnh shell, tạo nguy cơ command injection nếu giá trị đến từ người dùng hoặc pipeline không đáng tin cậy.

## Nguồn biến và phạm vi sử dụng

GitLab có thể cung cấp biến từ nhiều nơi:

- **Predefined variables:** GitLab tự tạo thông tin về project, commit, branch, pipeline, job và registry, ví dụ `CI_PROJECT_PATH`, `CI_COMMIT_SHA`, `CI_COMMIT_REF_NAME`, `CI_PIPELINE_SOURCE`.
- **Instance, group và project CI/CD variables:** quản trị viên hoặc người quản lý project cấu hình giá trị dùng chung.
- **Pipeline variables:** giá trị truyền khi tạo pipeline từ giao diện, API, trigger hoặc schedule, tùy quyền và chính sách project.
- **YAML variables:** giá trị khai báo ở cấp pipeline hoặc cấp job trong `.gitlab-ci.yml`.
- **Dotenv report:** biến do một job ghi vào tệp dotenv và xuất bản thành artifact để job sau sử dụng.

Nếu nhiều nguồn khai báo cùng tên biến, GitLab áp dụng quy tắc precedence của CI/CD variables. Kết quả thực tế có thể khác với giá trị bạn nhìn thấy trong `.gitlab-ci.yml`. Khi debug, xác định nguồn biến và kiểm tra quy tắc precedence của phiên bản GitLab đang dùng; tránh in giá trị secret ra log chỉ để tìm nguồn.

Biến khai báo ở cấp pipeline có thể được các job kế thừa; biến khai báo ở cấp job chỉ dành cho job đó. Phạm vi hẹp hơn không mặc nhiên có precedence cao hơn: một biến từ project, group hoặc pipeline có thể thắng biến khai báo trong YAML tùy quy tắc precedence của GitLab. Hãy đối chiếu bảng precedence của phiên bản đang dùng thay vì giả định job-level luôn ghi đè project-level. Đặt tên biến rõ ràng và tránh khai báo trùng tên nếu không có chủ đích.

## Truyền biến giữa các job bằng dotenv artifact

Biến shell của một job không tự động tồn tại trong job khác vì mỗi job có môi trường thực thi riêng. Nếu job sau cần một giá trị do job trước tạo ra, có thể dùng dotenv report:

```yaml
stages:
  - prepare
  - deploy

prepare_release:
  stage: prepare
  script:
    - RELEASE_VERSION="1.8.${CI_PIPELINE_IID}"
    - echo "RELEASE_VERSION=${RELEASE_VERSION}" > release.env
  artifacts:
    reports:
      dotenv: release.env

deploy_release:
  stage: deploy
  script:
    - echo "Deploying release ${RELEASE_VERSION}"
    - ./deploy.sh "${RELEASE_VERSION}"
```

GitLab đọc file `release.env` từ dotenv report của job `prepare_release` và cung cấp biến cho các job phù hợp ở giai đoạn sau. Job `deploy_release` có thể sử dụng `RELEASE_VERSION` khi chạy script.

Dotenv report được tạo sau khi job chạy. Vì vậy, biến trong dotenv không thể dùng để quyết định `workflow:rules` hoặc `rules` của pipeline đang chạy; các quyết định đó đã được thực hiện trước khi job `prepare_release` bắt đầu. Không dùng dotenv làm cơ chế truyền dữ liệu ngược về bước tạo pipeline.

Dotenv phù hợp cho metadata nhỏ như phiên bản build, URL preview hoặc tên artifact. Không dùng dotenv report để truyền mật khẩu, token hoặc dữ liệu bí mật; artifact có thể được tải bởi người có quyền truy cập phù hợp trong project.

## Biến kiểu file và secrets

CI/CD variables có thể được cấu hình theo kiểu `File`. Với kiểu này, GitLab tạo một tệp tạm chứa giá trị và đặt biến môi trường bằng đường dẫn tới tệp đó. Script cần đọc đường dẫn từ biến:

```yaml
deploy:
  stage: deploy
  script:
    - deploy-tool --config "$DEPLOY_CONFIG_FILE"
```

Nếu `DEPLOY_CONFIG_FILE` là file-type variable, biến chứa đường dẫn tới tệp tạm, không phải nội dung cấu hình. Đừng in nội dung file ra log. Sau job, GitLab Runner quản lý vòng đời tệp tạm theo cơ chế thực thi của runner.

Với secrets:

- Lưu token, mật khẩu và khóa trong CI/CD variables hoặc secret manager được tổ chức phê duyệt.
- Dùng `masked`/`hidden` khi phù hợp để giảm nguy cơ giá trị xuất hiện trong log; masking không ngăn script gửi secret ra mạng hoặc ghi vào artifact.
- Dùng `protected` để giới hạn biến cho pipeline trên ref được bảo vệ theo cấu hình project.
- Dùng environment scope nếu secret chỉ cần cho một môi trường cụ thể.
- Chỉ truyền secret cho job cần dùng và giới hạn ai có thể thay đổi `.gitlab-ci.yml` hoặc chạy pipeline trên ref được phép.

Không giả định mọi predefined variable đều có sẵn trong mọi giai đoạn. Ví dụ, biến chỉ có ở job runtime không thể được dùng để quyết định `workflow:rules`. Hãy xem bảng availability của predefined variables nếu cần dùng một biến trong một keyword cụ thể.

## Chẩn đoán khi biến không được mở rộng

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Log in nguyên văn `$APP_NAME` | Shell không thấy biến, biến chưa được truyền vào job hoặc giá trị được đặt trong dấu nháy đơn. | Kiểm tra scope, tên biến và cách đặt dấu nháy; chỉ in biến không nhạy cảm. |
| `image` không được chọn theo biến | Biến không có ở giai đoạn Runner cần nó hoặc keyword không hỗ trợ kiểu mở rộng mong muốn. | Kiểm tra keyword và nguồn biến; dùng giá trị có sẵn trước khi job được tạo. |
| `rules:if` không khớp | Biến chưa tồn tại khi GitLab đánh giá rules hoặc biểu thức sai cú pháp. | Kiểm tra nguồn biến, thời điểm khả dụng và biểu thức `if`. |
| Giá trị có khoảng trắng bị tách | Biến không được quote trong shell. | Dùng `"$VARIABLE"` hoặc `${VARIABLE}` trong dấu nháy kép. |
| Job sau không thấy biến do job trước tạo | Biến chỉ tồn tại trong shell của job trước hoặc dotenv report không được xuất bản/nhận. | Dùng dotenv artifact và kiểm tra stage, artifact cùng tên biến. |
| Giá trị khác với khai báo YAML | Một nguồn biến khác có precedence cao hơn. | Xác định nguồn biến và xem xét khai báo trùng tên ở project, group, pipeline hoặc job. |

Khi điều tra, ghi lại tên biến, nơi khai báo, giai đoạn cần dùng và keyword đang tham chiếu. Không đưa giá trị secret vào log, ticket hoặc thông báo debug.

## Bài thực hành

1. Khai báo `APP_NAME` và `BUILD_DIR` trong YAML; dùng chúng trong `script` để tạo thư mục build và in thông tin không nhạy cảm.
2. Dùng `CI_COMMIT_SHORT_SHA` để tạo `IMAGE_TAG`, rồi ghép image reference bằng shell.
3. Đưa một biến vào `rules:if` và quan sát job được thêm hoặc bỏ khỏi pipeline theo giá trị ở thời điểm tạo pipeline.
4. Dùng biến trong `image` hoặc `services` theo keyword được hỗ trợ; xác nhận Runner tải đúng image.
5. Tạo job `prepare_release` xuất `RELEASE_VERSION` bằng dotenv report và job sau sử dụng biến đó.
6. Tạo file-type variable trong project thử nghiệm và dùng đường dẫn của nó trong lệnh công cụ; không in nội dung tệp.
7. Thử cùng tên biến ở hai scope trong project thử nghiệm để quan sát precedence, sau đó đổi tên để tránh xung đột.

Khi hoàn thành, bạn có thể lần theo đường đi của một biến từ cấu hình YAML đến GitLab, Runner và shell. Xác định đúng giai đoạn mở rộng giúp bạn viết `rules` chính xác, chọn image đúng thời điểm, truyền metadata giữa job và bảo vệ secrets trong log cũng như artifact.
