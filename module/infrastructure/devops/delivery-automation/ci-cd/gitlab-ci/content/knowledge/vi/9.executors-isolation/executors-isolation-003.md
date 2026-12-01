# Docker executor và vòng đời container của job

Bài học thuộc chương **Executor và cô lập** của mô-đun `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI`. Mô-đun hướng dẫn thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Người học cũng thực hành quản lý artifact, cache, secrets, merge request và môi trường phát hành để tự động hóa quy trình giao phần mềm an toàn.

Docker executor là một cách để GitLab Runner thực thi job trong container Docker. Mỗi job có môi trường chạy riêng dựa trên image được chọn, có thể kết nối với các service container như PostgreSQL hoặc Redis và được Runner quản lý theo vòng đời của job. Hiểu các container nào được tạo, bước nào chạy trong container nào và dữ liệu nào còn tồn tại sau job giúp thiết kế pipeline dễ tái lập, kiểm soát tài nguyên và tránh nhầm lẫn giữa container tạm với cache hoặc artifact.

## 1. Docker executor là gì?

GitLab Runner nhận job từ GitLab rồi dùng executor để quyết định cách thực thi. Với Docker executor, Runner sử dụng Docker Engine để tạo container từ các image đã cấu hình. Job chạy trong container dựa trên `image` của job hoặc image mặc định trong cấu hình Runner.

Ví dụ, một job Node.js có thể chạy trong `node:22`, job kiểm thử Python chạy trong `python:3.12`, còn job đóng gói có thể dùng một image chứa công cụ build. Mỗi job có thể chọn image phù hợp mà không cần cài tất cả công cụ lên máy host của Runner.

Docker executor thường tạo và quản lý một số loại container:

| Container | Nhiệm vụ | Vòng đời thông thường |
| --- | --- | --- |
| Job/build container | Chạy lệnh `before_script`, `script` và `after_script` của job | Được tạo cho job và bị xóa khi job kết thúc |
| Helper container | Thực hiện các bước chuẩn bị và hậu xử lý như checkout mã nguồn, khôi phục cache, tải hoặc tải lên artifact | Được tạo khi cần cho từng job và được dọn sau khi hoàn tất |
| Service container | Cung cấp dịch vụ phụ trợ như database, cache hoặc message broker cho job | Được khởi chạy để phục vụ job và dừng/dọn khi job kết thúc |

Các container trên được quản lý bởi Runner, nhưng không có nghĩa mọi dữ liệu đều tự động biến mất. Volume mount, cache, artifact và dữ liệu ghi ra hệ thống bên ngoài có thể tồn tại sau khi container bị xóa.

## 2. Cấu hình Docker executor ở phía Runner

Docker executor được cấu hình trong file `config.toml` của GitLab Runner. Ví dụ tối giản:

```toml
[[runners]]
  name = "docker-runner"
  url = "https://gitlab.example.com"
  executor = "docker"

  [runners.docker]
    image = "alpine:3.20"
    privileged = false
    disable_cache = false
    volumes = ["/cache"]
    pull_policy = "if-not-present"
```

Ý nghĩa một số tùy chọn:

- `executor = "docker"`: chọn Docker executor cho Runner.
- `image`: image mặc định khi job không chỉ định image riêng.
- `privileged`: bật hoặc tắt chế độ privileged cho container. Chỉ bật khi workload thực sự cần và đã đánh giá rủi ro.
- `volumes`: khai báo volume mount cho container, ví dụ `/cache` để lưu dữ liệu cache theo cấu hình Runner.
- `pull_policy`: quy định cách Runner lấy image, ví dụ `always`, `if-not-present` hoặc `never`, tùy chính sách và phiên bản hỗ trợ.

Runner cần kết nối được tới Docker Engine. Trên Linux, điều này thường được thực hiện qua Docker socket hoặc endpoint Docker đã cấu hình. Tài khoản Runner phải có quyền phù hợp với Docker Engine; quyền truy cập Docker socket thường tương đương quyền quản trị host, vì vậy cần bảo vệ socket và máy Runner như tài nguyên đặc quyền.

`config.toml` là cấu hình hạ tầng Runner, còn `.gitlab-ci.yml` là cấu hình pipeline trong repository. Người viết job thường chọn image, service, script và artifact trong `.gitlab-ci.yml`; quản trị viên Runner kiểm soát executor, volume, quyền và cách container được tạo.

## 3. Vòng đời container của một job

Ở mức khái quát, Docker executor thực hiện các giai đoạn sau:

```mermaid
flowchart TD
    A[Runner nhận job] --> B[Prepare environment]
    B --> C[Tạo network và khởi chạy service containers]
    C --> D[Pre-job: helper checkout source, restore cache, tải artifacts]
    D --> E[Job container chạy before_script và script]
    E --> F[after_script]
    F --> G[Post-job: helper upload artifacts và cache]
    G --> H[Cleanup containers và network]
```

### Prepare environment — chuẩn bị môi trường

Runner kiểm tra khả năng thực thi, lấy các image cần thiết theo pull policy, tạo network nếu cấu hình yêu cầu và khởi chạy service container. Sau đó Runner tạo container dành cho job với image tương ứng. Nếu không thể lấy image, khởi chạy Docker hoặc tạo container, job có thể thất bại ngay ở giai đoạn chuẩn bị trước khi các lệnh trong `script` chạy.

### Pre-job — chuẩn bị mã nguồn và dữ liệu đầu vào

GitLab Runner dùng helper image để thực hiện các thao tác chuẩn bị như lấy mã nguồn, khôi phục cache và tải artifact từ các job phụ thuộc. Đây là lý do log của job có thể hiển thị các bước checkout hoặc download artifact trước khi bắt đầu lệnh `before_script` của người viết pipeline.

### Job — chạy các lệnh của người dùng

Các lệnh `before_script`, `script` và `after_script` được thực thi trong job container. `before_script` và `script` dùng chung shell context; `after_script` chạy trong shell context riêng nhưng vẫn làm việc trên workspace của job. Job container có thể truy cập service container thông qua hostname hoặc alias được cấu hình.

### Post-job — lưu kết quả

Sau phần thực thi chính và `after_script`, helper container thực hiện các thao tác hậu xử lý như upload artifact và cache. Vì vậy, file được tạo trong `after_script` vẫn có thể được đưa vào artifact nếu đường dẫn đó được khai báo trong `artifacts:paths` và bước upload hoàn tất.

### Cleanup — thu hồi container

Sau khi hoàn tất các bước cần thiết, Runner dọn job container, helper container, service container và network tạm do job sử dụng. Nếu Runner hoặc Docker host gặp sự cố đột ngột, quá trình cleanup có thể không hoàn tất; quản trị viên cần theo dõi tài nguyên còn sót và có chính sách thu hồi phù hợp.

## 4. Job container, service container và helper container

### Job container

Đây là môi trường chính chạy lệnh của job. Job có thể chọn image ngay trong `.gitlab-ci.yml`:

```yaml
unit_tests:
  image: node:22-alpine
  script:
    - node --version
    - npm ci
    - npm test
```

Runner lấy image `node:22-alpine` theo pull policy rồi tạo container cho job. Các lệnh được chạy bên trong container này, không chạy trực tiếp trong shell của máy host. Nếu job cần công cụ khác, hãy chọn image có sẵn công cụ hoặc tạo image CI riêng đã được kiểm soát.

### Service container

Service là container phụ trợ được khởi chạy cùng job, thường dùng cho database, cache hoặc message broker. Service không tự chạy script của job; nó cung cấp endpoint để job kết nối.

```yaml
integration_test:
  image: alpine:3.20
  services:
    - name: postgres:16-alpine
      alias: db
  variables:
    POSTGRES_DB: app_test
    POSTGRES_USER: app
    POSTGRES_PASSWORD: test-only-password
  script:
    - apk add --no-cache postgresql-client
    - until pg_isready -h db -U "$POSTGRES_USER"; do sleep 1; done
    - psql -h db -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c 'SELECT 1'
```

Trong ví dụ, service PostgreSQL có alias `db`; job kết nối tới host `db` thay vì địa chỉ IP container. Mật khẩu chỉ là giá trị giả lập cho môi trường test, không dùng lại credential production. Service container có vòng đời gắn với job và được Runner dọn sau job.

Runner thường chờ service khởi động dựa trên các cổng được expose và health check có thể thực hiện được, nhưng ứng dụng vẫn nên kiểm tra readiness trước khi chạy test. Một container đã khởi chạy chưa chắc database đã sẵn sàng nhận truy vấn.

### Helper container

Helper image do GitLab Runner sử dụng để thực hiện các thao tác tích hợp với GitLab như checkout repository, download/upload artifacts và cache. Thông thường người viết `.gitlab-ci.yml` không cần gọi helper container trực tiếp. Nếu log báo lỗi ở bước helper, cần kiểm tra khả năng tải helper image, kết nối GitLab, quyền truy cập repository, cache hoặc artifact thay vì chỉ xem script ứng dụng.

## 5. Dữ liệu nào tồn tại sau khi container kết thúc?

Xóa container không đồng nghĩa xóa mọi dữ liệu mà job đã tạo. Cần phân biệt các loại dữ liệu sau:

| Loại dữ liệu | Nơi lưu | Có tồn tại sau khi job container bị xóa? |
| --- | --- | --- |
| File chỉ nằm trong filesystem writable của container | Lớp filesystem của container | Thông thường không; dữ liệu mất khi container bị xóa. |
| File trong bind mount hoặc Docker volume | Đường dẫn hoặc volume được mount từ bên ngoài container | Có thể còn tồn tại sau job, tùy cấu hình volume và thao tác cleanup. |
| GitLab cache | Cache path/volume hoặc backend cache được cấu hình | Có thể được tái sử dụng bởi job khác theo key và cấu hình cache. |
| GitLab artifact | Kho artifact của GitLab | Được lưu theo cấu hình artifact và thời hạn hết hạn, độc lập với job container. |
| Tài nguyên bên ngoài như database, cloud VM hoặc namespace | Hệ thống bên ngoài Docker host | Không tự biến mất khi container job bị xóa; cần cleanup riêng hoặc TTL. |

### Filesystem tạm của container

File được tạo trong thư mục container không được mount ra ngoài thường chỉ tồn tại trong vòng đời container. Ví dụ, nếu script tạo `/tmp/output.txt` rồi job kết thúc, file đó sẽ mất khi container bị xóa trừ khi được đưa vào artifact hoặc ghi vào một volume có thể tồn tại lâu hơn.

### Volume và bind mount

Volume cho phép chia sẻ dữ liệu giữa host và container hoặc giữa nhiều container theo cấu hình. Ví dụ, Runner có thể mount `/cache` để lưu cache. Volume có thể tồn tại qua nhiều job, do đó không nên lưu secret hoặc dữ liệu nhạy cảm trong đó nếu không có chính sách phân quyền, cách ly và xóa rõ ràng.

### Cache và artifact

Cache dùng để tăng tốc các job bằng cách tái sử dụng dependency hoặc dữ liệu có thể tạo lại. Artifact dùng để chuyển kết quả build, báo cáo hoặc file cần lưu từ job này sang job khác hoặc để tải xuống. Hai cơ chế này do GitLab quản lý ở mức pipeline; chúng không phải cùng một thứ với filesystem của Docker container.

## 6. Ví dụ pipeline có job image, service, cache và artifact

Ví dụ dưới đây minh họa một pipeline Node.js chạy trên Docker executor. Job dùng image Node, service PostgreSQL, cache dependency và artifact build:

```yaml
stages:
  - test
  - build

unit_tests:
  stage: test
  image: node:22-alpine
  services:
    - name: postgres:16-alpine
      alias: db
  variables:
    POSTGRES_DB: app_test
    POSTGRES_USER: app
    POSTGRES_PASSWORD: test-only-password
    DATABASE_HOST: db
  cache:
    key:
      files:
        - package-lock.json
    paths:
      - .npm/
  script:
    - npm ci --cache .npm --prefer-offline
    - npm test

build_app:
  stage: build
  image: node:22-alpine
  cache:
    key:
      files:
        - package-lock.json
    paths:
      - .npm/
    policy: pull
  script:
    - npm ci --cache .npm --prefer-offline
    - npm run build
  artifacts:
    paths:
      - dist/
    expire_in: 7 days
```

Khi pipeline chạy:

1. Runner tạo môi trường Docker cho `unit_tests`, lấy image Node và PostgreSQL, sau đó chạy helper để checkout mã nguồn và khôi phục cache.
2. Job container chạy `npm ci` và `npm test`; service PostgreSQL được truy cập qua alias `db`.
3. Runner upload cache theo key của `package-lock.json` sau khi job hoàn tất.
4. `build_app` được chạy trong job container riêng, có thể khôi phục cache đã được tạo trước đó và build thư mục `dist/`.
5. Runner upload `dist/` thành artifact. Sau khi các bước hậu xử lý hoàn tất, container của job và service được dọn theo vòng đời Docker executor.

Trong ví dụ, cache chỉ hỗ trợ tái sử dụng dependency để giảm thời gian cài đặt; artifact `dist/` mới là đầu ra build cần lưu để job sau hoặc bước phát hành sử dụng. Mỗi job có container riêng nên file chỉ tồn tại trong filesystem của job trước sẽ không tự xuất hiện ở job sau nếu không được chuyển qua artifact, cache hoặc volume được cấu hình.

## 7. Cấu hình mạng và giao tiếp giữa các container

Job container cần kết nối service container để chạy integration test. Docker executor có thể sử dụng network mặc định hoặc network riêng cho từng build tùy cấu hình Runner và feature flag. Khi dùng network riêng cho từng build, các container trong cùng job có thể giao tiếp qua alias của service, đồng thời job khác được tách khỏi network đó.

Không nên hard-code IP của service container vì địa chỉ có thể thay đổi giữa các lần chạy. Dùng alias được khai báo trong `services` để cấu hình host ổn định hơn. Chỉ mở cổng và kết nối cần thiết; không đưa service database thử nghiệm ra mạng host nếu job chỉ cần truy cập nội bộ trong network của job.

Nếu service không truy cập được, kiểm tra:

- `services` có đúng image và alias hay không.
- Runner có bật Docker executor và tạo network đúng cách không.
- Image job có client hoặc thư viện cần thiết để kết nối service không.
- Service đã sẵn sàng nhận kết nối chưa; log service có báo lỗi khởi động không.
- Cấu hình network, DNS, firewall hoặc proxy có chặn kết nối không.

## 8. Giới hạn cô lập và thực hành an toàn

Docker executor cung cấp môi trường container tách biệt cho job, nhưng container vẫn dùng chung kernel với host. Đây không phải ranh giới cô lập mạnh như máy ảo riêng biệt. Mức cô lập thực tế phụ thuộc cấu hình Docker, executor, quyền người dùng, volume mount, network và kernel host.

Các điểm cần chú ý:

- **Hạn chế privileged mode.** `privileged = true` cấp thêm quyền cho container và làm giảm đáng kể mức cô lập. Chỉ bật cho workload thật sự cần, chẳng hạn một số cách build container; cân nhắc runner chuyên dụng và chỉ nhận job từ nguồn tin cậy.
- **Bảo vệ Docker socket.** Mount `/var/run/docker.sock` cho job có thể cho phép job điều khiển Docker Engine trên host, tương đương quyền rất cao. Không mount socket cho job chạy mã chưa tin cậy.
- **Kiểm soát volume.** Không mount thư mục host chứa credential, source nhạy cảm hoặc dữ liệu của project khác vào container job nếu không cần.
- **Tách runner theo mức độ tin cậy.** Dùng runner hạn chế cho merge request/fork và runner riêng có kiểm soát cho build hoặc deploy đặc quyền.
- **Dùng image đáng tin cậy.** Pin version hoặc digest khi cần tính tái lập; cập nhật image và quét lỗ hổng định kỳ.
- **Giới hạn quyền mạng.** Job chỉ nên truy cập dịch vụ và subnet cần thiết. Tránh để container build từ mã không tin cậy truy cập trực tiếp vào control plane hoặc production network.
- **Dọn dữ liệu nhạy cảm.** Không ghi secrets vào image layer, cache hoặc artifact. Dùng CI/CD variables hoặc secret manager với phạm vi và quyền tối thiểu.
- **Theo dõi container còn sót.** Nếu Runner hoặc Docker host dừng bất thường, container có thể chưa được xóa. Có thể giám sát theo nhãn Runner/job và có quy trình thu hồi an toàn; tránh chạy lệnh prune diện rộng làm ảnh hưởng workload khác.

## 9. Chẩn đoán lỗi theo giai đoạn vòng đời

| Dấu hiệu trong log | Giai đoạn có thể gặp lỗi | Hướng kiểm tra |
| --- | --- | --- |
| Không pull được image | Prepare environment | Kiểm tra tên/tag image, registry credential, DNS, proxy và pull policy. |
| Không tạo được container hoặc network | Prepare environment | Kiểm tra Docker daemon, quyền socket, dung lượng host, network driver và cấu hình executor. |
| Checkout hoặc download artifact thất bại | Pre-job | Kiểm tra helper image, token, quyền repository, artifact expiry và kết nối GitLab. |
| Lệnh `script` không tìm thấy công cụ | Job | Kiểm tra `image` của job và công cụ có trong image hay chưa. |
| Không kết nối được database service | Job/service | Kiểm tra alias, readiness, port, log service và network. |
| Artifact/cache không được lưu | Post-job | Kiểm tra đường dẫn, quyền ghi, dung lượng, helper image và cấu hình cache/artifact. |
| Container còn tồn tại sau job | Cleanup | Kiểm tra log Runner/Docker daemon, container đang chạy, volume và sự cố host. |

Khi điều tra, hãy xác định lỗi xảy ra ở giai đoạn nào trước khi thay đổi script. Một job chưa chạy được `script` có thể do image hoặc Docker daemon; sửa lệnh ứng dụng trong trường hợp đó sẽ không giải quyết nguyên nhân.

## 10. Tình huống tự kiểm tra

**Tình huống 1:** Job chạy trong image `node:22-alpine` tạo file `/tmp/report.txt`. Job kết thúc và container bị xóa. File có còn không?

**Trả lời:** Thông thường không. File nằm trong filesystem tạm của container sẽ mất khi container bị xóa. Nếu cần lưu, hãy khai báo nó trong `artifacts:paths` hoặc ghi vào volume được quản lý phù hợp.

**Tình huống 2:** Job khai báo service PostgreSQL với alias `db`. Script nên kết nối tới địa chỉ nào?

**Trả lời:** Kết nối tới hostname `db` trên network của job, thay vì hard-code IP của container service.

**Tình huống 3:** Job A tạo thư mục `dist/` trong container. Job B chạy ở stage sau nhưng không có `needs`, `dependencies`, cache hoặc volume dùng chung. Job B có tự nhìn thấy `dist/` không?

**Trả lời:** Không. Mỗi job chạy trong container riêng. Muốn chuyển kết quả build, hãy khai báo artifact và cấu hình job sau tải artifact phù hợp.

**Tình huống 4:** Runner mount `/var/run/docker.sock` vào container job để hỗ trợ build image. Rủi ro chính là gì?

**Trả lời:** Job có thể điều khiển Docker Engine của host, tạo container đặc quyền hoặc truy cập tài nguyên ngoài phạm vi dự kiến. Chỉ cấp quyền này cho runner và nguồn mã đáng tin cậy, đồng thời cô lập runner khỏi workload khác.

**Tình huống 5:** Log cho thấy job thất bại trước khi `before_script` chạy vì không pull được image. Nên kiểm tra phần nào trước?

**Trả lời:** Kiểm tra giai đoạn prepare environment: tên và tag image, credential registry, pull policy, DNS/proxy và kết nối Docker daemon.

## Kết luận

Docker executor tạo môi trường container cho từng job và quản lý các container phụ trợ trong suốt vòng đời thực thi. Helper container đảm nhiệm các bước lấy mã nguồn và chuyển cache/artifact; job container chạy lệnh của người dùng; service container cung cấp dịch vụ phụ trợ. Sau khi job hoàn tất, Runner thực hiện hậu xử lý rồi dọn container và network tạm. File trong filesystem container thường mất khi container bị xóa, còn volume, cache, artifact và tài nguyên bên ngoài có vòng đời riêng. Khi thiết kế pipeline, hãy phân biệt rõ các loại dữ liệu, giới hạn quyền Docker và kiểm tra lỗi theo đúng giai đoạn của vòng đời job.
