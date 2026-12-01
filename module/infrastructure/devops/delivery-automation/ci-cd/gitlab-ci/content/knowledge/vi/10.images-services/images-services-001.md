# `image` chỉ định môi trường chạy với executor có hỗ trợ

Trong GitLab CI/CD, mỗi job cần một môi trường có shell, runtime và công cụ phù hợp để thực thi các lệnh trong `script`. Với executor hỗ trợ container image, thuộc tính `image` trong file `.gitlab-ci.yml` cho biết image nào sẽ được dùng làm môi trường chính của job. Nhờ đó, các job trong cùng pipeline có thể dùng những phiên bản Node.js, Python, Java hoặc bộ công cụ build khác nhau mà không phải cài đặt thủ công trên máy Runner.

Module GitLab CI/CD sử dụng `image` cùng với job, stage, Runner tag và executor để tổ chức pipeline có thể lặp lại. Cần phân biệt image của job với executor tạo môi trường, Runner định tuyến job và service container cung cấp dịch vụ phụ trợ. Bài học này tập trung vào cách khai báo, kế thừa, ghi đè và kiểm soát image.

## 1. `image` làm nhiệm vụ gì?

`image` chỉ định image container được dùng làm môi trường chính để chạy job khi executor hỗ trợ image. Image thường chứa hệ điều hành user space, shell, runtime, package manager và các công cụ mà `script` cần.

Ví dụ, job sau chạy trong image Node.js:

~~~yaml
build-frontend:
  stage: build
  image: node:22-alpine
  script:
    - node --version
    - npm --version
    - npm ci
    - npm run build
~~~

Khi Runner thực thi job bằng Docker executor, Runner lấy image `node:22-alpine` từ registry nếu cần, tạo container cho job và chạy các lệnh trong `script` bên trong container đó. Image cung cấp môi trường Node.js 22 dựa trên Alpine Linux.

`image` không tự tạo pipeline, không chọn Runner và không quyết định thứ tự job. Những trách nhiệm đó thuộc về cấu hình pipeline, `tags`, `stage` và executor. Image chỉ mô tả môi trường container mà job cần khi Runner hỗ trợ cơ chế này.

## 2. Phân biệt executor, Runner tag và image

Ba cấu hình thường xuất hiện cùng nhau nhưng có ý nghĩa khác nhau:

- **Executor** xác định cách Runner tạo môi trường thực thi, ví dụ Docker hoặc Kubernetes.
- **Runner tag** giúp GitLab định tuyến job đến Runner có đủ tag phù hợp.
- **Image** chọn môi trường container được dùng bên trong executor hỗ trợ image.

Ví dụ:

~~~yaml
python-tests:
  stage: test
  tags:
    - linux-docker
  image: python:3.12
  script:
    - python --version
    - python -m unittest
~~~

Trong cấu hình này, tag `linux-docker` chọn một Runner đã được gắn tag tương ứng. Runner phải được cấu hình executor hỗ trợ image; khi đó `python:3.12` là image dùng để chạy job. Tag không tự chuyển Runner sang Docker executor và image không thay thế cấu hình executor.

`image` được hỗ trợ bởi các executor container như Docker và Kubernetes. Với executor không hỗ trợ image, khai báo `image` không tạo ra container mới hoặc cài đặt runtime trên host. Ví dụ, Shell executor chạy lệnh trong môi trường host theo shell và công cụ đã cài ở đó. Nếu job cần Python trên Shell executor, Python phải có sẵn trên host hoặc job phải được định tuyến đến Runner có môi trường phù hợp.

~~~mermaid
flowchart TD
    A[Pipeline tạo job] --> B[Runner tag chọn Runner phù hợp]
    B --> C[Runner dùng executor đã cấu hình]
    C --> D{Executor hỗ trợ image?}
    D -->|Có| E[Chuẩn bị container theo image của job]
    D -->|Không| F[Dùng môi trường do executor cung cấp]
    E --> G[Thực thi script]
    F --> G
~~~

## 3. Khai báo image trực tiếp cho job

Cách đơn giản nhất là khai báo tên image dưới dạng chuỗi:

~~~yaml
lint-node:
  stage: test
  image: node:22-alpine
  script:
    - npm ci
    - npm run lint

test-python:
  stage: test
  image: python:3.12-slim
  script:
    - pip install -r requirements.txt
    - python -m unittest
~~~

Hai job sử dụng hai image khác nhau. `lint-node` có Node.js và npm; `test-python` có Python và pip. Khi dùng executor container, mỗi job có môi trường riêng theo image của nó, giúp tránh phụ thuộc vào runtime được cài sẵn trên máy Runner.

Tên image thường có cấu trúc:

~~~text
<registry>/<namespace>/<repository>:<tag>
~~~

Ví dụ `node:22-alpine` là image trên Docker Hub; `registry.example.com/ci/python:3.12` là image trong registry riêng của tổ chức. Nếu không ghi registry, Docker thường sử dụng registry mặc định được cấu hình cho image name đó.

Chọn image có đúng hệ điều hành, kiến trúc CPU và công cụ mà job yêu cầu. Image tối giản có thể giảm thời gian tải nhưng thường thiếu một số tiện ích như `bash`, `git`, `curl` hoặc compiler. Hãy kiểm tra công cụ thực tế trong image trước khi dùng nó cho pipeline.

## 4. Dùng `default:image` cho nhiều job

Nếu phần lớn job dùng cùng một môi trường, có thể khai báo image mặc định bằng `default:image` ở cấp cao nhất:

~~~yaml
default:
  image: node:22-alpine

stages:
  - verify
  - test
  - package

lint:
  stage: verify
  script:
    - npm ci
    - npm run lint

unit-tests:
  stage: test
  script:
    - npm test

package-app:
  stage: package
  script:
    - npm run build
~~~

Trong ví dụ, ba job kế thừa image `node:22-alpine` từ `default:image`. Việc khai báo một lần giúp giảm lặp lại và giữ môi trường thống nhất cho những job cùng loại.

Job có thể ghi đè image mặc định bằng thuộc tính `image` riêng:

~~~yaml
default:
  image: node:22-alpine

lint:
  stage: test
  script:
    - npm run lint

security-check:
  stage: test
  image: alpine:3.20
  script:
    - echo "Run a lightweight security check"
~~~

`lint` dùng image mặc định Node.js. `security-check` khai báo image riêng nên dùng `alpine:3.20`. Giá trị `image` ở cấp job thay thế giá trị mặc định cho job đó.

Nên ưu tiên `default:image` khi cần một môi trường chung. Cú pháp `image` ở cấp cao nhất vẫn có thể xuất hiện trong các cấu hình cũ, nhưng nên dùng `default:image` để thể hiện rõ đây là giá trị mặc định cho job.

## 5. Dùng dạng object để cấu hình image

Ngoài dạng chuỗi, `image` có thể khai báo dưới dạng object với thuộc tính `name` và các tùy chọn liên quan:

~~~yaml
container-job:
  stage: test
  image:
    name: node:22-alpine
  script:
    - node --version
~~~

`name` chứa tên đầy đủ của image. Dạng object hữu ích khi cần cấu hình thêm entrypoint hoặc chính sách tải image:

~~~yaml
container-job:
  stage: test
  image:
    name: node:22-alpine
    entrypoint: [""]
    pull_policy: if-not-present
  script:
    - node --version
    - npm --version
~~~

Các tùy chọn cụ thể phụ thuộc phiên bản GitLab Runner và executor. Nếu dùng thuộc tính nâng cao, hãy xác nhận phiên bản Runner đang chạy hỗ trợ nó và chính sách Runner cho phép giá trị đã khai báo.

## 6. Entry point của image và khả năng chạy script

Một image có thể định nghĩa `ENTRYPOINT` để chạy một chương trình mặc định khi container khởi động. Với CI job, Runner cần khởi chạy shell hoặc cơ chế thực thi lệnh phù hợp để đưa nội dung `script` vào container.

Nếu entrypoint của image không tương thích với cách Runner khởi chạy job, container có thể thoát ngay hoặc không nhận được script như dự kiến. Khi đó có thể ghi đè entrypoint trong cấu hình image:

~~~yaml
test-custom-image:
  stage: test
  image:
    name: registry.example.com/ci/custom-tool:2.4
    entrypoint: [""]
  script:
    - ./run-tests.sh
~~~

`entrypoint: [""]` yêu cầu Runner xóa entrypoint được định nghĩa trong image đối với job này. Chỉ dùng cách đó khi image cần chạy shell/script của CI trực tiếp. Nếu image được thiết kế để khởi chạy một ứng dụng cụ thể, hãy kiểm tra hướng dẫn của image trước khi ghi đè entrypoint.

Image cũng cần có shell tương thích với executor và Runner. Một số image cực nhỏ hoặc chỉ chứa binary có thể không có shell mà Runner cần để thực thi script. Nếu job báo lỗi không tìm thấy shell hoặc không thể khởi chạy lệnh, kiểm tra cấu trúc image, shell có sẵn và entrypoint.

## 7. Chọn tag image và bảo đảm tính tái lập

Tag image giúp chọn phiên bản, ví dụ:

~~~yaml
image: node:22-alpine
~~~

Tag `22-alpine` dễ đọc và thuận tiện cập nhật, nhưng tag có thể được nhà phát hành cập nhật để trỏ đến image mới. Vì vậy, hai lần chạy ở hai thời điểm khác nhau có thể nhận được nội dung image khác nhau dù `.gitlab-ci.yml` không đổi.

Đối với pipeline cần khả năng tái lập cao, có thể pin image bằng digest:

~~~yaml
image: node:22-alpine@sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef
~~~

Digest trong ví dụ chỉ là giá trị minh họa; khi sử dụng cần thay bằng digest thực tế của image đã xác minh trong registry. Pin digest giúp xác định chính xác nội dung image, nhưng đội ngũ vẫn cần quy trình cập nhật digest để nhận bản vá bảo mật và phiên bản mới.

Một số nguyên tắc chọn image:

- Ưu tiên image chính thức hoặc image nội bộ có chủ sở hữu và quy trình cập nhật rõ ràng.
- Chọn phiên bản cụ thể thay vì dùng tag trôi nổi như `latest` cho pipeline quan trọng.
- Dùng digest khi cần cố định chính xác nội dung image.
- Kiểm tra kiến trúc image có tương thích với Runner host hay không.
- Quét lỗ hổng, theo dõi nguồn gốc và cập nhật image định kỳ.
- Tránh đưa token, mật khẩu hoặc dữ liệu bí mật vào layer của image.

## 8. Pull policy và tải image từ registry

Runner cần lấy image từ registry hoặc dùng bản image đã có trên máy. Chính sách tải image ảnh hưởng đến độ mới, khả năng chạy khi mất kết nối registry và thời gian khởi tạo job.

Các chính sách thường gặp:

| Chính sách | Hành vi | Khi cân nhắc |
| --- | --- | --- |
| `always` | Yêu cầu kiểm tra/tải image từ registry theo chính sách pull | Muốn nhận image mới nhất theo tag và giảm nguy cơ dùng cache cũ. |
| `if-not-present` | Dùng image đã có trên máy nếu phù hợp; nếu chưa có thì tải | Giảm thời gian tải và phụ thuộc registry, nhưng cần quản lý cache image. |
| `never` | Không tải từ registry; chỉ dùng image có sẵn trên Runner | Môi trường ngoại tuyến hoặc image được quản trị sẵn trên host. |

Ví dụ khai báo pull policy ở image:

~~~yaml
test-app:
  stage: test
  image:
    name: alpine:3.20
    pull_policy: if-not-present
  script:
    - echo "Run tests"
~~~

Runner phải được cấu hình cho phép pull policy mà job yêu cầu. Nếu job yêu cầu chính sách không nằm trong danh sách Runner cho phép, job có thể thất bại khi chuẩn bị môi trường. Một số cấu hình executor hoặc phiên bản Runner có cách quản lý pull policy khác nhau; hãy kiểm tra cấu hình Runner khi thay đổi hành vi tải image.

`if-not-present` có thể làm pipeline sử dụng image cũ nếu tag được cập nhật nhưng máy Runner vẫn giữ bản cũ. `never` khiến job thất bại nếu image chưa có trên máy. `always` tăng tính cập nhật nhưng có thể làm tăng thời gian và phụ thuộc vào registry. Hãy chọn chính sách cùng với cách pin tag/digest và chiến lược cache phù hợp.

## 9. Dùng image từ registry riêng

Doanh nghiệp thường lưu image CI trong registry riêng để kiểm soát phiên bản công cụ, thêm chứng thư nội bộ hoặc sử dụng image chỉ dành cho dự án:

~~~yaml
internal-build:
  stage: build
  image: registry.example.com/platform/ci-node:22
  script:
    - node --version
    - npm ci
    - npm run build
~~~

Runner cần có quyền tải image từ registry trước khi `script` bắt đầu. Với Docker executor, có thể cấu hình xác thực qua `DOCKER_AUTH_CONFIG` hoặc thông tin xác thực do quản trị Runner cung cấp. Cơ chế cụ thể phụ thuộc loại registry và executor.

Nếu dùng biến `DOCKER_AUTH_CONFIG` trong GitLab, hãy lưu JSON xác thực trong CI/CD variable phù hợp ở cấp project hoặc group, đặt quyền truy cập và trạng thái protected/masked theo chính sách tổ chức. Không commit thông tin đăng nhập vào `.gitlab-ci.yml`, không ghi token ra log và không đưa credential vào image.

Ví dụ cấu trúc JSON xác thực chỉ mang tính minh họa, không chứa thông tin đăng nhập thực:

~~~json
{
  "auths": {
    "registry.example.com": {
      "auth": "<base64-credential>"
    }
  }
}
~~~

Tên registry trong cấu hình xác thực phải khớp với hostname và port được dùng trong image reference. Nếu image không tải được, kiểm tra địa chỉ registry, quyền pull, tên project/repository, tag hoặc digest, chứng thư TLS và cấu hình xác thực của Runner.

## 10. Phân biệt `image`, `services`, artifact và cache

`image` và `services` thường được khai báo cùng nhau nhưng có mục đích khác:

- `image` là môi trường chính chứa lệnh của job.
- `services` là các container phụ trợ mà job kết nối tới, ví dụ PostgreSQL, Redis hoặc một API giả lập.
- `artifacts` lưu và truyền đầu ra do job tạo ra, chẳng hạn file build hoặc báo cáo kiểm thử.
- `cache` lưu dữ liệu có thể tái sử dụng giữa các lần chạy, chẳng hạn dependency đã tải.

Ví dụ job Node.js kết nối tới PostgreSQL:

~~~yaml
integration-tests:
  stage: test
  image: node:22-alpine
  services:
    - name: postgres:16-alpine
      alias: db
  variables:
    POSTGRES_DB: app_test
    POSTGRES_USER: app
    POSTGRES_PASSWORD: test-password
    DATABASE_URL: postgres://app:test-password@db:5432/app_test
  script:
    - npm ci
    - npm run test:integration
~~~

Trong ví dụ, lệnh Node.js chạy trong image `node:22-alpine`; PostgreSQL chạy trong service container và được truy cập qua hostname alias `db`. Đây là minh họa cho môi trường thử nghiệm; trong dự án thực tế, không dùng mật khẩu yếu hoặc hard-code credential có quyền truy cập dữ liệu thật. Hãy dùng biến CI/CD phù hợp và dữ liệu kiểm thử riêng.

Image không phải artifact hay cache. Khi job kết thúc, container thường được dọn theo vòng đời executor; nếu cần giữ file kết quả để job sau hoặc người dùng tải về, cấu hình `artifacts`. Nếu cần tăng tốc việc tải dependency giữa các lần chạy, cấu hình `cache`.

## 11. Lỗi thường gặp khi dùng `image`

- **Executor không hỗ trợ image:** job không được chạy trong container như mong đợi. Kiểm tra executor của Runner và định tuyến job đến Runner hỗ trợ image.
- **Image không tồn tại hoặc tag sai:** kiểm tra registry, repository, tag và digest.
- **Không có quyền tải image riêng:** cấu hình xác thực registry qua cơ chế được hỗ trợ và cấp quyền pull tối thiểu.
- **Image thiếu shell hoặc công cụ:** kiểm tra nội dung image; chọn image có shell và runtime mà script yêu cầu.
- **Entrypoint không tương thích:** kiểm tra `ENTRYPOINT`; cân nhắc `entrypoint: [""]` nếu job cần Runner khởi chạy shell trực tiếp.
- **Sai kiến trúc CPU:** image hoặc binary trong image không tương thích với Runner host; chọn image đúng kiến trúc hoặc Runner phù hợp.
- **Pull policy không được cho phép:** đối chiếu pull policy của job với chính sách Runner.
- **Image tag trôi nổi:** pipeline có thể thay đổi kết quả theo thời điểm; pin tag cụ thể hoặc digest và cập nhật có kiểm soát.
- **Job cần công cụ không có trong image:** bổ sung công cụ vào image CI được quản lý hoặc chọn image phù hợp; tránh cài đặt thủ công lặp lại trong mọi job nếu có thể đóng gói.

Khi job thất bại trước khi chạy `script`, xem log phần chuẩn bị executor, tải image và khởi tạo container. Khi `script` đã chạy nhưng lệnh thất bại, kiểm tra phiên bản runtime, shell, PATH và công cụ có trong image.

## 12. Thực hành

Tạo pipeline có `default:image` là `node:22-alpine` và hai job `lint` cùng `unit-tests` kế thừa image mặc định. Thêm job `python-check` với image riêng `python:3.12-slim`. Chạy pipeline và ghi lại phiên bản runtime mà từng job nhận được.

Tiếp theo, chuyển image Node.js sang dạng object với `name` và `entrypoint`. Dùng một image thử nghiệm có entrypoint riêng, quan sát lỗi nếu entrypoint không tương thích và thử cấu hình `entrypoint: [""]` khi phù hợp. Thử khai báo `pull_policy` theo chính sách Runner cho phép và so sánh hành vi tải image.

Cuối cùng, dùng một image trong registry riêng của phòng lab. Cấu hình xác thực bằng CI/CD variable, không commit credential. Kiểm tra job tải image thành công, sau đó thử sai tag hoặc bỏ quyền pull để nhận diện lỗi chuẩn bị môi trường. Ghi lại sự khác nhau giữa image chính, service container, artifact và cache trong pipeline vừa tạo.

## Tài liệu tham khảo

- [GitLab Docs: Define an image for a job](https://docs.gitlab.com/ci/docker/using_docker_images/)
- [GitLab Docs: CI/CD YAML syntax reference — image](https://docs.gitlab.com/ci/yaml/#image)
- [GitLab Docs: Use Docker to build Docker images](https://docs.gitlab.com/ci/docker/using_docker_build/)
