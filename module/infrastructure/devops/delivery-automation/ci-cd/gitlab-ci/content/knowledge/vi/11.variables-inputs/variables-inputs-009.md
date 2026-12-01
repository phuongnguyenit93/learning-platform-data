# Chuyển dữ liệu phát sinh qua báo cáo dotenv

Trong module **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI**, người học thực hành thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Trong lúc chạy, một job có thể tạo ra thông tin chỉ biết được sau khi thực thi, chẳng hạn phiên bản build, image tag, mã phát hành hoặc URL của môi trường review. Các job sau cần nhận được những giá trị này để tiếp tục quy trình.

GitLab hỗ trợ báo cáo dotenv thông qua `artifacts:reports:dotenv`. Job tạo một file gồm các cặp `KEY=VALUE`, sau đó GitLab đọc file và cung cấp các giá trị thành biến môi trường cho những job downstream phù hợp. Bài học này giải thích cách tạo, truyền, sử dụng và bảo vệ dữ liệu phát sinh bằng dotenv report.

Sau bài học, người học có thể:

- Giải thích vai trò của `artifacts:reports:dotenv` trong việc truyền biến được tạo lúc chạy.
- Tạo file dotenv từ script và khai báo file đó trong job producer.
- Cấu hình job downstream nhận dotenv report qua stage, `needs` hoặc `dependencies`.
- Phân biệt dotenv report với biến YAML, CI/CD variables và artifact thông thường.
- Nhận biết giới hạn định dạng, thời điểm khả dụng và quy tắc ưu tiên biến.
- Dùng dữ liệu phát sinh cho build, deploy và URL của môi trường động.
- Tránh đưa secrets hoặc dữ liệu không tin cậy vào dotenv report.

## 1. Dotenv report giải quyết vấn đề gì?

Các biến khai báo trong `.gitlab-ci.yml` thường được xác định trước khi job chạy. Tuy nhiên, có những giá trị chỉ xuất hiện sau khi một lệnh hoàn tất. Ví dụ:

- Lệnh build đọc phiên bản từ `package.json`.
- Job tạo container image và xác định tag theo commit.
- Script triển khai tạo URL thực tế cho môi trường review.
- Job phát hành sinh ra release ID hoặc tên gói đã được lưu vào registry.
- Job kiểm tra tạo ra một metadata nhỏ để các job sau dùng làm đầu vào.

Biến shell mà job tạo trong `script` chỉ tồn tại trong tiến trình shell của job đó. Khi job kết thúc, biến shell không tự chuyển sang job khác. Dotenv report cung cấp một kênh có cấu trúc để truyền các giá trị này trong cùng pipeline.

Ví dụ, job build có thể ghi:

```dotenv
APP_VERSION=2.4.1
IMAGE_TAG=8ac31f2
```

Sau khi GitLab nhận báo cáo dotenv, job downstream có thể đọc `APP_VERSION` và `IMAGE_TAG` như biến môi trường. Nhờ vậy, job deploy dùng đúng phiên bản và image tag được tạo từ bước build.

## 2. Vòng đời của dotenv report

Quy trình có bốn giai đoạn:

1. **Producer tạo dữ liệu:** script chạy lệnh, thu thập giá trị phát sinh và ghi các cặp `KEY=VALUE` vào file dotenv.
2. **Job công bố báo cáo:** `artifacts:reports:dotenv` chỉ rõ file mà GitLab cần đọc.
3. **GitLab xử lý artifact:** khi job hoàn tất, GitLab phân tích file báo cáo và lưu các biến của pipeline theo cơ chế dotenv.
4. **Consumer nhận biến:** các job downstream được cấu hình nhận artifact phù hợp sẽ có các biến này trong môi trường thực thi.

```mermaid
flowchart TD
    A[Job producer bắt đầu] --> B[Chạy build hoặc deploy script]
    B --> C[Tạo file metadata.env]
    C --> D[artifacts:reports:dotenv]
    D --> E[GitLab phân tích báo cáo]
    E --> F[Job downstream nhận biến môi trường]
    F --> G[Build tiếp, kiểm thử hoặc deploy]
```

Dotenv report được xử lý sau khi producer hoàn tất. Vì vậy, biến được tạo không thể dùng để quyết định việc tạo pipeline hoặc các `rules` cần đánh giá trước khi job chạy. Producer cũng không nhận lại biến do chính report của nó tạo ra trong cùng `script`; nếu cần dùng giá trị ngay trong job producer, hãy giữ nó trong biến shell hoặc đọc lại file theo cách thông thường.

## 3. Tạo dotenv report trong job producer

Ví dụ dưới đây đọc phiên bản ứng dụng từ `package.json`, lấy commit SHA rút gọn và ghi hai giá trị vào `build.env`:

```yaml
stages:
  - package
  - deploy

build_metadata:
  stage: package
  image: node:22-alpine
  script:
    - APP_VERSION="$(node -p 'require("./package.json").version')"
    - IMAGE_TAG="$CI_COMMIT_SHORT_SHA"
    - printf 'APP_VERSION=%s\nIMAGE_TAG=%s\n' "$APP_VERSION" "$IMAGE_TAG" > build.env
    - cat build.env
  artifacts:
    reports:
      dotenv: build.env
    paths:
      - build.env
    expire_in: 1 day
```

Các điểm cần chú ý:

- `build.env` là file được script tạo ra trong thư mục làm việc của project.
- `artifacts:reports:dotenv` yêu cầu GitLab phân tích file và đưa các giá trị vào pipeline.
- `artifacts:paths` là tùy chọn bổ sung nếu muốn file có thể được tải xuống hoặc kiểm tra như artifact thông thường. Chỉ khai báo `reports:dotenv` đã đủ cho mục đích truyền biến.
- `expire_in` xác định thời gian lưu artifact. Hãy chọn thời hạn phù hợp với thời gian pipeline cần sử dụng và chính sách lưu trữ.
- Dòng `cat build.env` chỉ phù hợp với dữ liệu metadata không nhạy cảm. Không dùng cách này để in secrets.

Lệnh `printf` tạo một dòng cho mỗi biến. Với dữ liệu đến từ nguồn bên ngoài, cần kiểm tra và chuẩn hóa giá trị trước khi ghi để bảo đảm mỗi giá trị nằm trên một dòng hợp lệ và không thể chèn thêm biến ngoài dự kiến.

## 4. Nhận biến trong job downstream

Job ở stage sau có thể nhận dotenv report từ job producer. Khi dùng `needs`, hãy khai báo producer và cho phép tải artifact:

```yaml
deploy:
  stage: deploy
  image: docker:27-cli
  needs:
    - job: build_metadata
      artifacts: true
  script:
    - test -n "$APP_VERSION"
    - test -n "$IMAGE_TAG"
    - echo "Deploying version $APP_VERSION with image tag $IMAGE_TAG"
    - docker build -t "$CI_REGISTRY_IMAGE:$IMAGE_TAG" .
    - docker push "$CI_REGISTRY_IMAGE:$IMAGE_TAG"
```

GitLab cung cấp `APP_VERSION` và `IMAGE_TAG` trong môi trường của job downstream. Job có thể sử dụng chúng như các biến môi trường thông thường. Nếu dependency được khai báo với `artifacts: false`, artifact từ producer sẽ không được tải và dotenv report sẽ không được truyền theo dependency đó.

Với job không dùng `needs`, GitLab mặc định tải artifact từ các stage trước. Có thể dùng `dependencies` để chọn các job ở stage trước mà consumer cần tải artifact:

```yaml
deploy:
  stage: deploy
  dependencies:
    - build_metadata
  script:
    - echo "Deploying $APP_VERSION ($IMAGE_TAG)"
```

`needs` và `dependencies` có vai trò khác nhau. `needs` tạo quan hệ phụ thuộc trong đồ thị DAG và có thể cho job chạy sớm khi các dependency hoàn tất. `dependencies` chọn artifact cần tải trong mô hình stage thông thường. Không khai báo đồng thời `needs` và `dependencies` trong cùng job; khi dùng `needs`, hãy điều khiển việc tải dotenv bằng `needs:artifacts`.

## 5. Ví dụ hoàn chỉnh: tạo metadata và triển khai image

Pipeline sau tạo metadata một lần, sau đó dùng cùng tag cho bước build image và bước triển khai:

```yaml
stages:
  - prepare
  - package
  - deploy

generate_metadata:
  stage: prepare
  image: alpine:3.20
  script:
    - VERSION="${CI_COMMIT_TAG:-$CI_COMMIT_SHORT_SHA}"
    - printf 'RELEASE_VERSION=%s\nIMAGE_TAG=%s\n' "$VERSION" "$CI_COMMIT_SHORT_SHA" > release.env
  artifacts:
    reports:
      dotenv: release.env
    expire_in: 1 day

build_image:
  stage: package
  image: docker:27-cli
  services:
    - docker:27-dind
  needs:
    - job: generate_metadata
      artifacts: true
  script:
    - echo "$CI_REGISTRY_PASSWORD" | docker login "$CI_REGISTRY" -u "$CI_REGISTRY_USER" --password-stdin
    - docker build -t "$CI_REGISTRY_IMAGE:$IMAGE_TAG" .
    - docker push "$CI_REGISTRY_IMAGE:$IMAGE_TAG"

deploy_staging:
  stage: deploy
  image: alpine:3.20
  needs:
    - job: generate_metadata
      artifacts: true
    - job: build_image
      artifacts: false
  script:
    - echo "Deploy release $RELEASE_VERSION"
    - ./scripts/deploy.sh "$CI_REGISTRY_IMAGE:$IMAGE_TAG"
  environment:
    name: staging
```

Trong ví dụ:

- `generate_metadata` tạo `RELEASE_VERSION` và `IMAGE_TAG` sau khi pipeline đã bắt đầu.
- `build_image` nhận dotenv report để gắn tag cho container image.
- `deploy_staging` cũng nhận report để biết phiên bản phát hành; nó chờ `build_image` hoàn tất nhưng không tải artifact từ job đó.
- `needs:artifacts: false` trên `build_image` thể hiện deploy chỉ cần chờ job build image, còn biến metadata đến từ `generate_metadata`.

Ví dụ giả định Docker-in-Docker đã được cấu hình an toàn cho runner, script triển khai có trong repository và registry credentials đã được cấp bằng CI/CD variables phù hợp. Không ghi credentials vào `release.env`.

## 6. Dotenv report và biến môi trường động

Một ứng dụng thực tế thường tạo URL review environment sau khi deploy. URL có thể phụ thuộc vào hostname hoặc địa chỉ mà nền tảng triển khai trả về. GitLab cho phép dùng dotenv report để cập nhật `environment:url` sau khi job triển khai hoàn tất.

```yaml
deploy_review:
  stage: deploy
  script:
    - REVIEW_URL="$(./scripts/deploy-review.sh)"
    - printf 'DYNAMIC_ENVIRONMENT_URL=%s\n' "$REVIEW_URL" > deploy.env
  artifacts:
    reports:
      dotenv: deploy.env
  environment:
    name: review/$CI_COMMIT_REF_SLUG
    url: $DYNAMIC_ENVIRONMENT_URL
```

Trong trường hợp này, script triển khai tạo URL và ghi vào dotenv report. Sau khi job hoàn tất, GitLab đọc giá trị để cập nhật URL của environment. Đây là trường hợp đặc biệt hữu ích vì GitLab xử lý URL sau khi job đã tạo báo cáo.

Không nên nhầm khả năng cập nhật `environment:url` sau job với việc dùng biến dotenv trong `rules`. `rules` được đánh giá khi GitLab tạo pipeline, trước khi report tồn tại. Nếu cần điều kiện tạo job dựa trên dữ liệu phát sinh, hãy thiết kế pipeline nhiều giai đoạn hoặc dùng một cơ chế điều phối phù hợp thay vì kỳ vọng dotenv thay đổi đồ thị đang chạy.

## 7. Định dạng và giới hạn của file dotenv

Dotenv report dùng định dạng đơn giản gồm các dòng `KEY=VALUE`. Đây không phải file YAML và cũng không phải shell script. Một số quy tắc quan trọng:

- File phải dùng UTF-8.
- Mỗi biến nằm trên một dòng riêng.
- Tên biến chỉ nên dùng chữ cái ASCII, chữ số và dấu gạch dưới; tên không bắt đầu bằng chữ số.
- Không dùng cú pháp shell như `export KEY=value`.
- Không dùng dòng comment hoặc dòng trống.
- Giá trị không hỗ trợ dữ liệu nhiều dòng; không dùng dotenv để truyền nội dung chứng thư, khóa hoặc JSON lớn.
- Không dựa vào cú pháp nội suy biến như `${OTHER_VAR}` trong file; hãy tính giá trị trước khi ghi.
- Không dùng dotenv để truyền file build, thư mục hoặc dữ liệu lớn; hãy dùng artifact thông thường.

Ví dụ hợp lệ:

```dotenv
APP_VERSION=2.4.1
IMAGE_TAG=8ac31f2
DEPLOY_REGION=ap-southeast-1
```

Ví dụ không phù hợp:

```dotenv
export APP_VERSION=2.4.1
# version generated by build
MULTILINE_VALUE=first line
second line
```

GitLab áp dụng giới hạn kích thước dotenv report và số lượng biến được kế thừa. Giới hạn cụ thể phụ thuộc GitLab.com tier hoặc cấu hình GitLab Self-Managed; quản trị viên Self-Managed có thể điều chỉnh một số giới hạn. Vì vậy, hãy giữ report nhỏ và chỉ truyền những giá trị thực sự cần thiết cho job sau.

## 8. Thời điểm khả dụng và phạm vi sử dụng

Dotenv report chỉ có giá trị sau khi producer hoàn tất và GitLab xử lý artifact. Điều này dẫn đến một số giới hạn:

| Nơi sử dụng | Có thể dùng biến dotenv? | Giải thích |
| --- | --- | --- |
| `script` của producer | Không dưới dạng biến CI/CD do report tạo ra | Producer có thể dùng biến shell cục bộ hoặc đọc file vừa tạo. |
| `script` của job downstream | Có | Khi downstream nhận artifact report từ producer. |
| `rules` | Không | Rules được đánh giá trước khi job tạo dotenv report chạy. |
| `workflow:rules` | Không | Pipeline được quyết định trước khi có dữ liệu runtime. |
| `include:rules` | Không | Điều kiện include được xử lý trong giai đoạn tạo pipeline. |
| `environment:url` | Có trong trường hợp được GitLab hỗ trợ | GitLab có thể cập nhật URL sau khi job công bố dotenv report. |

Dotenv report thường được dùng để truyền dữ liệu trong cùng pipeline. Nó không tự trở thành biến cấu hình lâu dài của project và không tự truyền sang pipeline độc lập hoặc pipeline khác. Nếu cần chuyển dữ liệu giữa các pipeline, hãy chọn cơ chế artifact hoặc API phù hợp với quan hệ pipeline đó.

## 9. Quy tắc ưu tiên và trùng tên biến

Dotenv variables tham gia vào cơ chế phân giải biến CI/CD của GitLab. Nếu cùng một tên được khai báo ở nhiều nguồn, giá trị job nhận phụ thuộc quy tắc ưu tiên biến của GitLab và phạm vi biến được áp dụng. Vì vậy, không nên giả định rằng giá trị trong dotenv luôn ghi đè mọi biến khác.

Để giảm lỗi:

- Dùng tên có ngữ cảnh như `BUILD_IMAGE_TAG`, `RELEASE_VERSION` hoặc `REVIEW_APP_URL`.
- Tránh dùng tên của predefined variables như `CI_COMMIT_SHA`, `CI_JOB_ID` hoặc `CI_PROJECT_PATH`.
- Tránh trùng tên với project/group/instance variables hoặc biến pipeline do người chạy truyền vào.
- Kiểm tra giá trị thực tế trong job downstream mà không in secrets.
- Ghi rõ producer nào chịu trách nhiệm tạo biến và consumer nào sử dụng nó.

Nếu một job downstream nhận giá trị khác dự kiến, hãy kiểm tra report có được tải không, tên biến có khớp không và có biến cùng tên từ nguồn có mức ưu tiên cao hơn hay không.

## 10. Bảo mật khi truyền dữ liệu bằng dotenv

Dotenv report là artifact của pipeline. Người có quyền truy cập artifact hoặc job phù hợp có thể xem nội dung báo cáo; các biến cũng được đưa vào môi trường của job downstream. Vì vậy, chỉ truyền metadata không nhạy cảm.

Không đưa những dữ liệu sau vào dotenv report:

- Password, API token, access key hoặc refresh token.
- Private SSH key, private certificate hoặc kubeconfig chứa credentials.
- Nội dung secret từ vault hoặc secret manager.
- Dữ liệu cá nhân hoặc dữ liệu nghiệp vụ nhạy cảm không cần cho job downstream.

Secrets nên được quản lý bằng CI/CD variables có bảo vệ hoặc secret manager được tích hợp. Nếu một job cần token để deploy, hãy cấp token riêng theo project/environment và quyền tối thiểu; dotenv chỉ truyền tên phiên bản, image tag hoặc URL không nhạy cảm.

Ngoài ra, cần xác thực dữ liệu trước khi ghi:

- Chỉ cho phép ký tự hợp lệ trong image tag, release version hoặc environment slug.
- Không ghép trực tiếp nội dung do người dùng hoặc merge request không tin cậy cung cấp vào dòng `KEY=VALUE` mà không kiểm tra.
- Tránh ký tự xuống dòng trong giá trị để không cho phép chèn thêm biến ngoài ý muốn.
- Đặt thời hạn lưu artifact phù hợp và giới hạn quyền truy cập artifact theo chính sách project.
- Không dùng `cat` để in report nếu dữ liệu có thể chứa thông tin nhạy cảm.

Ví dụ kiểm tra image tag trước khi ghi:

```bash
IMAGE_TAG="$CI_COMMIT_SHORT_SHA"
case "$IMAGE_TAG" in
  *[!a-zA-Z0-9_.-]*|'')
    echo 'IMAGE_TAG không hợp lệ' >&2
    exit 1
    ;;
esac

printf 'IMAGE_TAG=%s\n' "$IMAGE_TAG" > build.env
```

## 11. Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra và xử lý |
| --- | --- | --- |
| Job downstream không thấy biến | Producer không tạo file hoặc không khai báo `reports:dotenv`. | Kiểm tra đường dẫn file và log producer; bảo đảm file tồn tại trước khi job kết thúc. |
| Biến rỗng trong downstream | Tên key sai, file không được tải hoặc giá trị không được phân tích như mong đợi. | Kiểm tra chính tả, định dạng `KEY=VALUE` và `needs:artifacts`. |
| Job dùng `needs` không nhận dotenv | Dependency đặt `artifacts: false` hoặc không liệt kê producer. | Thêm producer vào `needs` với `artifacts: true`. |
| Job dùng `dependencies` không nhận report | Producer không nằm trong danh sách dependencies hoặc không ở stage trước. | Kiểm tra thứ tự stage và danh sách job trong `dependencies`. |
| GitLab từ chối dotenv artifact | File sai UTF-8, có dòng trống/comment, cú pháp không hợp lệ hoặc vượt giới hạn. | Tạo lại file theo định dạng đơn giản và giảm số biến/kích thước. |
| Biến không dùng được trong `rules` | Report chỉ có sau khi producer chạy. | Đưa điều kiện vào cấu hình pipeline từ đầu hoặc thiết kế pipeline khác phù hợp. |
| Environment URL không cập nhật | Tên biến trong report khác với `environment:url` hoặc job không công bố report. | Kiểm tra key, report và log triển khai. |
| Giá trị biến không như dự kiến | Trùng tên với biến từ nguồn có ưu tiên cao hơn. | Dùng tên riêng có ngữ cảnh và kiểm tra phạm vi biến CI/CD. |
| Job sau chạy nhưng thiếu file build | Chỉ truyền biến dotenv mà không truyền artifact chứa file. | Khai báo `artifacts:paths` và tải artifact qua `needs` hoặc cơ chế phù hợp. |

Khi điều tra, kiểm tra theo thứ tự: producer có chạy thành công không; file dotenv có được tạo đúng đường dẫn không; GitLab có nhận report không; consumer có nhận artifact không; tên biến có chính xác không; và có nguồn biến nào khác cùng tên không.

## 12. Ví dụ thực hành: truyền phiên bản và URL review

Giả sử nhóm muốn tạo một môi trường review cho mỗi merge request. Job triển khai tạo URL thực tế, sau đó job kiểm thử smoke dùng URL đó để gọi endpoint.

```yaml
stages:
  - deploy
  - verify

deploy_review:
  stage: deploy
  script:
    - REVIEW_URL="$(./scripts/deploy-review.sh)"
    - case "$REVIEW_URL" in https://*) ;; *) echo 'Review URL không hợp lệ' >&2; exit 1 ;; esac
    - printf 'REVIEW_APP_URL=%s\n' "$REVIEW_URL" > review.env
  artifacts:
    reports:
      dotenv: review.env
    expire_in: 1 day
  environment:
    name: review/$CI_COMMIT_REF_SLUG
    url: $REVIEW_APP_URL

smoke_test:
  stage: verify
  needs:
    - job: deploy_review
      artifacts: true
  script:
    - test -n "$REVIEW_APP_URL"
    - ./scripts/smoke-test.sh "$REVIEW_APP_URL"
```

Trong ví dụ, `deploy_review` tạo URL và công bố dưới dạng dotenv report. GitLab dùng giá trị này để cập nhật URL environment. `smoke_test` nhận biến từ report qua `needs` và chạy kiểm thử trên môi trường vừa triển khai. Nếu bỏ `artifacts: true`, job smoke test không nhận report theo dependency đó.

Bài thực hành có thể mở rộng bằng cách thêm `RELEASE_VERSION`, `IMAGE_TAG` hoặc `DEPLOY_REGION` vào cùng report. Hãy giữ mỗi report nhỏ, dễ đọc, không chứa secrets và chỉ truyền các giá trị mà consumer thực sự cần.

## 13. Nguyên tắc sử dụng dotenv report

- Dùng dotenv để truyền các biến nhỏ được tạo trong lúc chạy job.
- Khai báo file bằng `artifacts:reports:dotenv` và bảo đảm producer tạo file trước khi kết thúc.
- Cấu hình consumer nhận artifact bằng `needs:artifacts` hoặc `dependencies` phù hợp.
- Không kỳ vọng dotenv có mặt trong `rules`, `workflow:rules` hoặc trong script của chính producer dưới dạng biến CI/CD.
- Tuân thủ định dạng `KEY=VALUE`, giới hạn kích thước và số biến của GitLab.
- Dùng tên biến riêng có ngữ cảnh để tránh xung đột với các nguồn biến khác.
- Không truyền password, token, private key hoặc secrets qua dotenv report.
- Dùng artifact thông thường để chuyển file và dữ liệu lớn; dotenv chỉ truyền metadata.
- Đặt thời hạn lưu và quyền truy cập artifact phù hợp với dữ liệu được công bố.
- Kiểm tra producer, report và consumer khi biến downstream không có hoặc sai giá trị.

Dotenv report giúp các job chia sẻ metadata được tạo trong lúc pipeline chạy mà không cần lưu biến lâu dài trong cấu hình project. Khi producer tạo report đúng định dạng và consumer nhận artifact phù hợp, pipeline có thể truyền phiên bản, image tag hoặc URL phát sinh một cách rõ ràng, có thể truy vết và kiểm soát.
