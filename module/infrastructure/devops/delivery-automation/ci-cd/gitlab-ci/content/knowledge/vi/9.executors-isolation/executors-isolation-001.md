# Executor quyết định môi trường thực thi của job

Bài học thuộc chương **Executor và cô lập** của module **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI**. Module hướng dẫn thiết kế pipeline GitLab CI/CD bằng .gitlab-ci.yml, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Người học cũng thực hành quản lý artifact, cache, secrets, merge request và môi trường phát hành để tự động hóa quy trình giao phần mềm an toàn.

Khi một job được đưa vào hàng đợi, GitLab Runner cần một cách cụ thể để chuẩn bị môi trường và chạy các lệnh trong script. Cách đó được gọi là **executor**. Executor quyết định job chạy trực tiếp trên máy chủ, trong container, trong Kubernetes hay trong một môi trường do hệ thống tùy chỉnh cung cấp. Lựa chọn này ảnh hưởng đến thời gian khởi tạo, khả năng tái lập, mức cô lập, cách dùng image và dịch vụ phụ trợ, cũng như rủi ro khi chạy mã không đáng tin cậy.

Sau bài học, bạn có thể:

- Phân biệt GitLab Runner, executor, runner tag và image của job.
- Mô tả các giai đoạn chuẩn bị, thực thi và dọn dẹp job.
- So sánh executor Shell, Docker và Kubernetes theo môi trường, mức cô lập và trường hợp sử dụng.
- Nhận biết những gì được chia sẻ giữa các job và giới hạn bảo mật của container.
- Chọn executor phù hợp với loại workload, yêu cầu bảo mật và hạ tầng của dự án.

## 1. Runner và executor có vai trò khác nhau

GitLab quản lý pipeline và lập lịch job. GitLab Runner là chương trình nhận job từ GitLab rồi điều phối việc thực thi. Executor là thành phần trong cấu hình Runner xác định **job được chạy ở đâu và môi trường được tạo như thế nào**.

Một Runner có thể được cấu hình với một loại executor. Khi đăng ký hoặc cấu hình Runner, quản trị viên chọn executor và các tham số tương ứng trong cấu hình config.toml. Khi job đến, Runner sử dụng cấu hình đó để chuẩn bị môi trường.

Các khái niệm liên quan:

| Thành phần | Vai trò | Ví dụ |
|---|---|---|
| GitLab Runner | Nhận job, chuẩn bị thực thi, thu thập kết quả và gửi trạng thái về GitLab. | Một Runner cài trên máy Linux hoặc được triển khai trong Kubernetes. |
| Executor | Xác định môi trường chạy job và cách tạo môi trường đó. | shell, docker, kubernetes. |
| Runner tag | Nhãn để GitLab chọn Runner phù hợp với job. | linux, docker, gpu. |
| image của job | Chọn container image làm môi trường job đối với executor hỗ trợ image. | alpine:3.20, node:22. |
| script | Các lệnh mà Runner thực thi trong môi trường job. | npm test, ./build.sh. |

Runner tag không phải executor. Ví dụ, tag docker chỉ là nhãn do quản trị viên gán cho Runner; nó không tự biến Runner thành Docker executor. Một job có tags: [docker] được định tuyến đến Runner mang tag đó. Executor thực tế vẫn do cấu hình của Runner quyết định.

Tương tự, image không phải lựa chọn executor. Trường image yêu cầu môi trường container ở những executor có hỗ trợ, chẳng hạn Docker hoặc Kubernetes. Với Shell executor, job chạy trong shell trên máy chủ và trường image không tạo container mới.

## 2. Job đi qua những giai đoạn nào?

Sau khi Runner nhận job, nó thực hiện một chuỗi bước. Tên chi tiết có thể khác theo executor, nhưng luồng khái quát gồm:

1. **Prepare:** chuẩn bị môi trường thực thi. Với Shell, Runner chọn shell và thư mục làm việc trên máy chủ. Với Docker, Runner tạo container và cấu hình mạng, volume. Với Kubernetes, Runner tạo Pod cho job.
2. **Pre-job:** chuẩn bị mã nguồn và dữ liệu đầu vào. Tùy cấu hình, Runner checkout repository, khôi phục cache và tải artifact từ job trước.
3. **Job:** chạy các lệnh before_script và script trong môi trường đã chuẩn bị. Các lệnh sử dụng công cụ, biến môi trường và dịch vụ được cấp cho job.
4. **Post-job:** tải artifact và cache lên nơi lưu trữ, thu thập kết quả và dọn dẹp tài nguyên thực thi.

~~~mermaid
flowchart TD
    A[GitLab lập lịch job] --> B[Runner nhận job]
    B --> C[Prepare: executor tạo môi trường]
    C --> D[Pre-job: checkout, cache, artifact]
    D --> E[Job: before_script và script]
    E --> F[Post-job: upload artifact/cache]
    F --> G[Dọn dẹp và gửi trạng thái]
~~~

Ở Docker executor, các bước pre-job và post-job có thể chạy trong helper container, còn lệnh của người dùng chạy trong job container. Với Kubernetes executor, Runner tạo Pod và các container phục vụ công việc. Cách triển khai chi tiết khác nhau nhưng mục tiêu vẫn là cung cấp mã nguồn, thực thi script và lưu đầu ra.

Một job thành công không có nghĩa chỉ riêng lệnh cuối trong script thành công. Nếu bước upload artifact hoặc cache ở giai đoạn post-job gặp lỗi, job có thể bị đánh dấu thất bại dù các lệnh build đã hoàn tất. Khi điều tra, hãy xem log từ đầu đến cuối để xác định giai đoạn gây lỗi.

## 3. Shell executor: chạy trực tiếp trên máy của Runner

Shell executor chạy lệnh trong shell được cấu hình trên máy cài GitLab Runner. Job dùng công cụ và hệ điều hành sẵn có trên máy đó.

~~~yaml
lint_on_host:
  stage: test
  tags:
    - shell-linux
  script:
    - git --version
    - shellcheck --version
    - shellcheck scripts/*.sh
~~~

Trong ví dụ, job yêu cầu Runner có tag shell-linux. Executor thực tế là Shell do quản trị viên cấu hình cho Runner đó. Các lệnh chạy trực tiếp trên máy chủ trong môi trường người dùng mà Runner sử dụng.

**Ưu điểm của Shell executor:**

- Khởi tạo nhanh vì không phải tạo container hoặc Pod cho mỗi job.
- Dễ truy cập công cụ, thiết bị hoặc phần cứng đã cài trên máy Runner.
- Phù hợp với tác vụ quản trị máy chủ, công việc cần tương tác với môi trường host hoặc workload đặc thù.

**Hạn chế và rủi ro:**

- Job chia sẻ hệ điều hành và nhiều tài nguyên của máy chủ Runner.
- Tệp, tiến trình hoặc cấu hình còn lại từ job trước có thể ảnh hưởng đến job sau nếu không dọn dẹp đúng cách.
- Job chạy mã không đáng tin cậy có thể đọc hoặc sửa dữ liệu mà tài khoản Runner được phép truy cập.
- Việc bảo đảm cùng phiên bản compiler, SDK và dependency giữa các lần chạy phụ thuộc vào quản lý máy chủ.

Shell executor thường có mức cô lập thấp hơn container hoặc máy ảo riêng. Không nên dùng chung một máy Shell Runner cho các job không đáng tin cậy từ nhiều nhóm hoặc dự án có ranh giới bảo mật khác nhau. Nếu bắt buộc sử dụng, hãy giới hạn quyền của tài khoản Runner, tách máy theo mức độ tin cậy và quản lý workspace sau mỗi job.

## 4. Docker executor: chạy job trong container

Docker executor tạo container để chạy job. Quản trị viên cấu hình Docker executor trong Runner, còn job có thể chọn image bằng trường image.

~~~yaml
unit_test:
  stage: test
  tags:
    - docker-linux
  image: node:22
  script:
    - node --version
    - npm ci
    - npm test
~~~

Job được gửi đến Runner có tag docker-linux. Nếu Runner đó dùng Docker executor, Runner tạo container từ image node:22 rồi thực thi script bên trong container. Tag chọn Runner; image chọn môi trường container mà Runner hỗ trợ.

Docker executor có thể tạo thêm service container để cung cấp cơ sở dữ liệu hoặc dịch vụ phụ trợ cho job:

~~~yaml
integration_test:
  stage: test
  tags:
    - docker-linux
  image: node:22
  services:
    - name: postgres:16
      alias: db
  variables:
    POSTGRES_DB: app_test
    POSTGRES_USER: app
    POSTGRES_PASSWORD: test-only-password
    DB_HOST: db
  script:
    - npm ci
    - npm run test:integration
~~~

Ví dụ minh họa cách cấu hình service PostgreSQL cho bài kiểm thử. Trong dự án thật, hãy dùng thông tin xác thực thử nghiệm phù hợp và không tái sử dụng mật khẩu của môi trường thật. Cấu hình mạng và biến môi trường của service cần phù hợp với phiên bản Runner và executor đang dùng.

**Ưu điểm của Docker executor:**

- Môi trường job dễ tái lập bằng image đã định phiên bản.
- Các job thường chạy trong container riêng, giúp giảm ảnh hưởng của tệp và tiến trình giữa các job.
- Dễ cung cấp nhiều bộ công cụ khác nhau mà không cần cài tất cả lên máy Runner.
- Hỗ trợ service container cho các bài kiểm thử tích hợp.

**Hạn chế và rủi ro:**

- Cần Docker Engine hoặc môi trường container tương thích và có tài nguyên để tạo container.
- Image phải được tải từ registry hoặc có sẵn trên máy; việc tải image làm tăng thời gian khởi tạo.
- Container vẫn chia sẻ kernel của máy host, nên không tương đương máy ảo có kernel riêng.
- Volume, Docker socket, chế độ privileged và cache dùng chung có thể làm giảm ranh giới cô lập.

Container riêng cho từng job không tự động bảo đảm an toàn tuyệt đối. Cần xem xét cả quyền của daemon, cấu hình mạng, volume được mount và quyền truy cập registry.

## 5. Kubernetes executor: chạy job trong Pod

Kubernetes executor tạo Pod trong cluster để chạy job. Runner kết nối Kubernetes API bằng danh tính và quyền được cấu hình, sau đó tạo Pod với các container cần thiết.

~~~yaml
build_in_cluster:
  stage: build
  tags:
    - kubernetes
  image: golang:1.23
  script:
    - go version
    - go test ./...
    - go build -o dist/app ./cmd/app
  artifacts:
    paths:
      - dist/app
~~~

Nếu job được định tuyến đến Runner dùng Kubernetes executor, trường image chọn image cho container build trong Pod. Pod có vòng đời gắn với job; khi job kết thúc, Runner thu thập kết quả và dọn dẹp tài nguyên theo cấu hình.

**Ưu điểm của Kubernetes executor:**

- Tận dụng khả năng lập lịch, quota và autoscaling của Kubernetes.
- Có thể tạo môi trường job theo nhu cầu thay vì duy trì một máy chạy tất cả job.
- Phù hợp với workload container-native và tổ chức đã vận hành Kubernetes.
- Có thể áp dụng policy của cluster như network policy, service account, resource limits và admission control.

**Hạn chế và rủi ro:**

- Cần quản trị cluster, quyền Kubernetes API, namespace, service account và quota.
- Job có thể chờ Pod được lập lịch hoặc image được tải xuống.
- Cấu hình Pod, volume, network và service account ảnh hưởng trực tiếp đến mức cô lập.
- Pod của nhiều job trong cùng cluster vẫn phụ thuộc vào cấu hình bảo mật của cluster và node.

Các container trong cùng Pod chia sẻ một số phạm vi như network namespace và volume được gắn vào Pod. Do đó, không nên đặt các container không cùng mức tin cậy vào chung một Pod nếu chúng không cần chia sẻ tài nguyên.

## 6. So sánh executor và chọn theo workload

| Tiêu chí | Shell | Docker | Kubernetes |
|---|---|---|---|
| Nơi chạy script | Trực tiếp trên máy Runner | Trong job container | Trong container thuộc Pod |
| Trường image | Không tạo môi trường image | Chọn job image | Chọn image cho container job |
| Service container | Không được cung cấp theo cơ chế Docker/Kubernetes services | Có hỗ trợ | Có thể cấu hình container/service trong Pod theo executor |
| Cô lập giữa job | Thấp; phụ thuộc tài khoản và máy host | Tách container, nhưng dùng chung kernel host | Tách Pod, nhưng vẫn chia sẻ node và cluster |
| Thời gian chuẩn bị | Thường thấp | Có thể cần tải image và tạo container | Có thể chờ lập lịch Pod và tải image |
| Công việc phù hợp | Công cụ host, thiết bị đặc thù, tác vụ quản trị | Build/test cần môi trường đóng gói, nhất quán | Workload container-native, quy mô và điều phối bằng cluster |
| Yêu cầu vận hành | Máy host và tài khoản Runner | Docker Engine và quản trị image/daemon | Kubernetes cluster và quyền API |

Không có executor phù hợp cho mọi job. Hãy chọn dựa trên:

- **Tính chất workload:** job cần công cụ host, thiết bị đặc biệt, container image hay khả năng lập lịch trong cluster?
- **Mức độ tin cậy của mã:** job đến từ protected branch, merge request nội bộ hay mã bên ngoài?
- **Tính tái lập:** cần cố định phiên bản hệ điều hành, compiler và dependency đến mức nào?
- **Tài nguyên và thời gian:** chi phí tạo container/Pod có chấp nhận được không, job có cần chạy song song ở quy mô lớn không?
- **Khả năng vận hành:** nhóm có đủ năng lực quản lý Docker hoặc Kubernetes, cập nhật image và bảo vệ hạ tầng không?

Ví dụ, một job lint nhỏ dùng công cụ host có thể phù hợp với Shell Runner chuyên dụng. Bộ kiểm thử Node.js có thể dùng Docker image đã ghim phiên bản. Nhiều job build container trong một nền tảng đã vận hành Kubernetes có thể dùng Kubernetes executor.

## 7. Executor, image, service và tag phối hợp ra sao?

Khi đọc một job, hãy phân biệt bốn trường:

~~~yaml
integration_test:
  stage: test
  tags:
    - docker-linux
  image: python:3.12
  services:
    - name: redis:7
      alias: cache
  script:
    - python --version
    - pytest
~~~

- tags yêu cầu một Runner mang tag docker-linux.
- Executor của Runner đó quyết định cách tạo môi trường. Trong ví dụ giả định, Runner dùng Docker executor.
- image chọn image Python cho container chạy script.
- services yêu cầu dịch vụ Redis hỗ trợ job; job có thể truy cập service qua hostname alias cache theo cấu hình mạng của executor.

Nếu job được gửi đến Shell Runner có cùng tag, Runner vẫn chạy bằng Shell executor. image và services không tự chuyển nó sang Docker. Điều này có thể dẫn đến job chạy sai môi trường hoặc thiếu dịch vụ nếu tag của Runner được đặt không nhất quán.

Vì vậy, hãy đặt tag theo năng lực và chính sách của Runner, ví dụ docker-linux, shell-linux, kubernetes, thay vì dùng một tag chung mơ hồ cho nhiều loại executor.

## 8. Cô lập không chỉ phụ thuộc vào executor

Executor ảnh hưởng lớn đến ranh giới môi trường, nhưng cấu hình Runner và quyền của job cũng quan trọng. Một container có thể bị mở rộng quyền truy cập host thông qua volume hoặc socket được mount. Một Pod có thể truy cập tài nguyên cluster nếu service account có quyền quá rộng.

### Các điểm cần kiểm tra

| Thành phần | Rủi ro | Biện pháp kiểm soát |
|---|---|---|
| Tài khoản chạy Shell Runner | Job có thể đọc hoặc sửa file mà tài khoản được phép truy cập. | Dùng tài khoản riêng, quyền tối thiểu, máy chuyên dụng và workspace được dọn dẹp. |
| Docker privileged mode | Container có quyền cao trên host; ranh giới cô lập giảm đáng kể. | Tắt privileged nếu không thật sự cần; tách runner chuyên dụng khi workload cần quyền này. |
| Docker socket mount | Job có thể điều khiển Docker daemon trên host và tạo container với quyền rộng. | Tránh mount socket vào job không đáng tin cậy; giới hạn runner và quyền truy cập. |
| Volume dùng chung | Job có thể đọc hoặc ghi dữ liệu từ job khác hoặc host. | Chỉ mount đường dẫn cần thiết; tránh chia sẻ thư mục nhạy cảm. |
| Kubernetes service account | Job có thể gọi Kubernetes API theo quyền của service account. | Dùng service account riêng, quyền tối thiểu và tắt quyền truy cập API nếu không cần. |
| Network và service | Job có thể truy cập dịch vụ nội bộ hoặc dữ liệu ngoài phạm vi cần thiết. | Giới hạn network, namespace, ingress/egress và secret được cấp cho Pod. |
| Cache và artifact | Dữ liệu có thể chứa mã hoặc thông tin nhạy cảm được tái sử dụng giữa job. | Phân tách key/phạm vi, quyền truy cập và thời hạn lưu; không lưu secret trong artifact/cache. |

### Job không đáng tin cậy cần Runner riêng

Merge request từ fork hoặc mã do người ngoài đóng góp có thể thay đổi .gitlab-ci.yml và script. Nếu job đó chạy trên Runner có quyền truy cập mạng nội bộ, Docker socket, secret production hoặc thư mục dùng chung, mã độc có thể khai thác quyền của Runner.

Đối với mã không đáng tin cậy:

- Dùng Runner riêng hoặc runner được cấu hình để không truy cập tài nguyên nhạy cảm.
- Không cấp protected variables hoặc deploy credentials cho pipeline không đủ tin cậy.
- Tắt privileged mode và các volume mount không cần thiết.
- Hạn chế quyền mạng, quyền Kubernetes và quyền truy cập registry.
- Cấu hình runner protected để chỉ nhận job từ ref được bảo vệ khi workload cần quyền cao.

Không xem container hoặc Pod là ranh giới bảo mật tuyệt đối. Ranh giới thực tế còn phụ thuộc kernel, daemon, node, quyền tài khoản, cấu hình mạng và cách cấp secret.

## 9. Quy trình chọn và kiểm tra executor

Khi đưa một workload mới vào GitLab CI/CD:

1. **Mô tả yêu cầu job:** xác định hệ điều hành, công cụ, image, thiết bị, service và tài nguyên cần dùng.
2. **Xác định mức tin cậy:** phân loại job theo nguồn mã và quyền truy cập mà job cần.
3. **Chọn executor:** dùng Shell cho tác vụ cần host, Docker cho môi trường container riêng, Kubernetes cho workload cần điều phối cluster; cân nhắc executor khác nếu hạ tầng yêu cầu.
4. **Cấu hình Runner:** đặt executor, quyền, concurrency, network và volume phù hợp. Chỉ quản trị viên có quyền mới nên thay đổi cấu hình này.
5. **Gán tag có ý nghĩa:** bảo đảm job chỉ được nhận bởi Runner có đúng năng lực và chính sách.
6. **Khai báo image/service:** chỉ dùng các trường này khi executor hỗ trợ và chọn image có phiên bản rõ ràng.
7. **Kiểm tra vòng đời:** quan sát log prepare, checkout, cache/artifact, script và cleanup; xác nhận dữ liệu không tồn dư ngoài dự kiến.
8. **Kiểm tra ranh giới:** xác nhận job không thể truy cập secret, socket, volume, namespace hoặc mạng không thuộc phạm vi cần thiết.

Nếu job ở trạng thái pending, hãy kiểm tra Runner có online, có tag phù hợp và có quyền nhận job hay không. Nếu job chạy nhưng thiếu lệnh hoặc dependency, kiểm tra executor thực tế và image được sử dụng. Nếu job hoạt động trên máy cá nhân nhưng thất bại trên Runner, so sánh hệ điều hành, shell, image, phiên bản công cụ, quyền file và biến môi trường.

## 10. Tự kiểm tra

**Tình huống 1:** Một job khai báo tags: [docker-linux] và image: node:22. Có thể kết luận executor của nó chắc chắn là Docker không?

Đáp án: không. Tag chỉ định tuyến job đến Runner có tag tương ứng. Executor do cấu hình Runner quyết định. Nếu Runner mang tag đó dùng Shell executor, trường image không tạo container Node.js.

**Tình huống 2:** Vì sao Shell executor có rủi ro khi chạy nhiều job không cùng mức tin cậy trên một máy?

Đáp án: các job chạy trực tiếp trên host và dùng tài khoản của Runner. Job có thể truy cập file, tiến trình hoặc tài nguyên mà tài khoản đó được phép sử dụng; dữ liệu còn lại cũng có thể ảnh hưởng đến job sau.

**Tình huống 3:** Docker executor tạo container riêng cho mỗi job. Điều đó có nghĩa container có kernel riêng không?

Đáp án: không. Container dùng chung kernel của host. Container riêng giúp phân tách môi trường và filesystem theo cấu hình, nhưng không tương đương máy ảo có kernel riêng.

**Tình huống 4:** Một job cần PostgreSQL để kiểm thử tích hợp. Với Docker executor, trường nào thường dùng để khai báo dịch vụ?

Đáp án: services. Runner tạo service container và kết nối nó với job theo cấu hình mạng; job dùng hostname alias để truy cập.

**Tình huống 5:** Một job trong Kubernetes executor có thể truy cập API cluster chỉ vì nó chạy trong Pod không?

Đáp án: không nhất thiết. Quyền truy cập phụ thuộc service account, token được mount và cấu hình quyền Kubernetes. Nên dùng quyền tối thiểu và tắt quyền truy cập API khi không cần.

Khi hiểu executor là cách Runner tạo môi trường thực thi, bạn có thể chọn đúng nơi chạy cho từng job và đánh giá rủi ro từ quyền host, container, Pod, network và secret. Đây là cơ sở để xây dựng pipeline có môi trường nhất quán, dễ vận hành và phù hợp với mức độ tin cậy của mã nguồn.
