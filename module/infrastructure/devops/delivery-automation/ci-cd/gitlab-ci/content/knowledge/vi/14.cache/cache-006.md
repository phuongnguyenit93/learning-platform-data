# Cache cục bộ so với cache phân tán của nhiều runner

GitLab CI/CD cache lưu lại những file có thể tái sử dụng giữa các job hoặc pipeline, thường là dependency đã tải về, package manager cache và dữ liệu trung gian giúp giảm thời gian cài đặt. Vị trí lưu cache phụ thuộc cấu hình GitLab Runner. Với cấu hình mặc định, cache nằm trên máy cài Runner; khi bật distributed cache, Runner có thể tải lên và tải xuống cache từ kho lưu trữ dùng chung.

Khác biệt này trở nên quan trọng khi dự án có nhiều Runner, dùng Docker/Kubernetes executor hoặc bật autoscaling. Job có thể được giao cho một Runner khác với Runner đã tạo cache. Nếu cache chỉ nằm trên ổ đĩa cục bộ của một máy, Runner còn lại có thể không tìm thấy dữ liệu đó. Bài học này giải thích hai mô hình lưu trữ, cách chọn mô hình theo kiến trúc Runner và cách giữ cache an toàn, dễ dự đoán.

## 1. Cache lưu gì và hoạt động khi nào?

Cache là một tập hợp file hoặc thư mục được khai báo trong file .gitlab-ci.yml bằng từ khóa cache. GitLab Runner khôi phục cache trước khi chạy before_script và script; sau khi job kết thúc, Runner có thể đóng gói và lưu lại các đường dẫn đã khai báo theo policy và when.

Ví dụ, job Node.js lưu cache tải package của npm:

~~~yaml
unit-tests:
  stage: test
  image: node:22
  cache:
    key:
      files:
        - package-lock.json
    paths:
      - .npm/
  script:
    - npm ci --cache .npm --prefer-offline
    - npm test
~~~

Trong ví dụ, thư mục .npm/ là cache dữ liệu package của npm. File package-lock.json tạo cache key dựa trên nội dung file khóa dependency. Khi file này không đổi, các pipeline có thể tìm lại cùng cache; khi dependency thay đổi, key mới được tạo và cache được làm mới.

Cache chỉ là tối ưu hiệu năng. GitLab không bảo đảm cache luôn tồn tại hoặc luôn được khôi phục thành công. Job phải có khả năng cài dependency và chạy bình thường khi cache trống, hết hạn, bị xóa hoặc không truy cập được.

## 2. Cache cục bộ trên máy Runner

Khi không cấu hình distributed cache, GitLab Runner lưu archive cache trên máy chủ nơi Runner hoạt động. Mỗi job tạo hoặc khôi phục cache theo project và cache key. Vị trí cụ thể phụ thuộc executor và cấu hình cache_dir hoặc volume của Runner.

Với mô hình này, cache dễ được tái sử dụng khi các job liên quan tiếp tục chạy trên cùng Runner và cùng máy. Ví dụ, job build chạy trên Runner A tạo cache dependency; job test tiếp theo cũng được giao cho Runner A thì có thể khôi phục cache từ ổ đĩa của máy đó.

~~~mermaid
flowchart TD
    A[Job build] --> B[Runner A]
    B --> C[Cache trên ổ đĩa máy A]
    D[Job test tiếp theo] --> E[Runner A]
    E --> F[Khôi phục cache cục bộ]
    C --> F
~~~

Ưu điểm của cache cục bộ:

- Không cần thêm dịch vụ object storage hoặc cấu hình quyền truy cập kho lưu trữ.
- Tốc độ khôi phục có thể cao khi cache nằm trên ổ đĩa cục bộ nhanh.
- Phù hợp với dự án nhỏ, Runner cố định và các job thường được xử lý trên cùng máy.
- Không phát sinh lưu lượng upload/download cache qua mạng đến kho lưu trữ bên ngoài.

Giới hạn của cache cục bộ:

- Cache gắn với máy Runner. Job chạy trên máy khác có thể không thấy cache vừa được tạo.
- Runner ephemeral hoặc autoscaled có thể bị hủy sau job; cache trên máy đó cũng mất theo.
- Nhiều Runner trên các máy khác nhau có thể tạo các bản cache riêng, gây cache miss lặp lại.
- Với Docker executor, volume cache có thể được tạo riêng cho từng Runner instance; các Runner đồng thời không tự động chia sẻ cùng cache.
- Nếu máy Runner hỏng hoặc bị thay thế, cache cục bộ có thể mất và phải tải dependency lại.

Cache cục bộ phù hợp khi số Runner ít, có tính ổn định và các job dùng chung cache được định tuyến về cùng máy. Có thể dùng Runner tag để tăng khả năng các job liên quan được giao cho cùng nhóm Runner, nhưng tag không tự bảo đảm chúng luôn chạy trên cùng một máy.

## 3. Vấn đề khi nhiều Runner chỉ dùng cache cục bộ

Giả sử dự án có hai Runner độc lập:

- Runner A chạy job build và lưu dependency vào ổ đĩa A.
- Runner B chạy job test và tìm cache trên ổ đĩa B.

Mặc dù hai job có cùng cache key và cache paths, Runner B không thể tự đọc dữ liệu nằm trên ổ đĩa của Runner A. Bởi vậy, job test có thể tải dependency lại từ đầu.

~~~mermaid
flowchart LR
    A[Job build] --> B[Runner A]
    B --> C[(Local cache A)]
    D[Job test] --> E[Runner B]
    E --> F[(Local cache B)]
    C -. Không chia sẻ tự động .-> F
~~~

Đây không phải lỗi của cache key. Cache key xác định tên vùng cache cần tìm; nó không tự vận chuyển file giữa các máy. Để nhiều Runner dùng chung cache, cần chọn một trong các cách:

1. Định tuyến các job dùng cache đến một Runner ổn định.
2. Cấu hình nhiều Runner dùng chung một thư mục lưu cache qua network filesystem phù hợp, chẳng hạn NFS, đồng thời kiểm soát kiến trúc và quyền truy cập.
3. Bật distributed cache để Runner tải và lưu cache qua object storage.

Trong môi trường nhiều máy hoặc autoscaling, distributed cache thường dễ mở rộng và vận hành hơn việc phụ thuộc vào một ổ đĩa cục bộ.

## 4. Cache phân tán (distributed cache)

Distributed cache lưu archive cache trong một kho lưu trữ dùng chung mà nhiều Runner có thể truy cập. GitLab Runner tải cache từ kho lưu trữ trước khi chạy job và upload cache sau khi job kết thúc theo cấu hình.

Các backend được GitLab Runner hỗ trợ gồm:

- Amazon S3 và các dịch vụ tương thích S3.
- Google Cloud Storage (GCS).
- Azure Blob Storage.

~~~mermaid
flowchart TD
    A[Job build] --> B[Runner A]
    B --> C[Upload cache]
    C --> D[(Object storage)]
    E[Job test] --> F[Runner B]
    D --> G[Download cache]
    G --> F
    F --> H[Khôi phục và dùng cache]
~~~

Với mô hình này, Runner A và Runner B không cần dùng chung ổ đĩa. Miễn là chúng được cấu hình cùng backend, cùng vùng lưu trữ và cùng cách tạo cache key, job có thể chia sẻ cache qua object storage.

Ưu điểm:

- Cache có thể dùng chung giữa nhiều Runner và nhiều máy.
- Phù hợp với Runner autoscaling hoặc máy thực thi được tạo mới cho từng job.
- Runner có thể được thay thế mà cache vẫn tồn tại trong kho lưu trữ.
- Có thể mở rộng dung lượng và áp dụng lifecycle rule ở object storage để xóa cache cũ.

Đánh đổi:

- Cần cấu hình backend, quyền truy cập, network và mã hóa.
- Job phải tải archive qua mạng; với cache rất lớn, thời gian truyền có thể lớn hơn thời gian tải lại dependency.
- Object storage phát sinh chi phí lưu trữ, request và truyền dữ liệu.
- Nhiều job cùng upload một key có thể ghi đè cache của nhau.
- Khi backend gặp sự cố hoặc Runner mất quyền truy cập, cache có thể miss; job vẫn phải chạy được khi không có cache.

## 5. Cấu hình distributed cache trên GitLab Runner

Distributed cache được cấu hình ở phía GitLab Runner trong file config.toml, không phải chỉ bằng file .gitlab-ci.yml. Phần YAML xác định cache key và paths; config.toml xác định nơi Runner lưu cache.

Ví dụ cấu hình S3 tối giản:

~~~toml
[[runners]]
  name = "shared-docker-runner"
  executor = "docker"

  [runners.docker]
    image = "alpine:3.20"
    volumes = ["/cache"]

  [runners.cache]
    Type = "s3"
    Path = "gitlab-runner-cache"
    Shared = true

    [runners.cache.s3]
      ServerAddress = "s3.amazonaws.com"
      BucketName = "company-gitlab-runner-cache"
      BucketLocation = "ap-southeast-1"
      AuthenticationType = "iam"
~~~

Ý nghĩa các trường chính:

| Trường | Vai trò |
| --- | --- |
| Type | Chọn backend, ví dụ s3, gcs hoặc azure. |
| Path | Tiền tố đường dẫn object trong bucket/container. |
| Shared | Cho phép chia sẻ cache giữa các Runner theo cấu hình distributed cache. |
| ServerAddress | Endpoint của S3 hoặc dịch vụ tương thích S3. |
| BucketName | Bucket chứa cache archive. |
| BucketLocation | Region của bucket. |
| AuthenticationType | Cách xác thực với S3; iam dùng credential chain của AWS SDK. |

Ví dụ trên giả định máy GitLab Runner có IAM role phù hợp để truy cập bucket. Trong môi trường production, ưu tiên IAM role hoặc cơ chế danh tính tạm thời thay cho ghi access key dài hạn vào config.toml. Nếu dùng credential tĩnh, bảo vệ file cấu hình và giới hạn quyền đọc/ghi đúng bucket cache.

Không sao chép nguyên cấu hình mẫu vào môi trường thật khi chưa thay tên bucket, region, endpoint, quyền IAM và chính sách mã hóa theo hạ tầng của tổ chức. Cấu hình GCS và Azure dùng các section riêng [runners.cache.gcs] và [runners.cache.azure]; không thay Type rồi giữ nguyên các trường S3.

## 6. Cấu hình cache trong file .gitlab-ci.yml

Runner backend quyết định nơi lưu cache; job quyết định nội dung và thời điểm dùng cache. Các thuộc tính thường dùng:

| Thuộc tính | Tác dụng |
| --- | --- |
| key | Định danh cache mà job muốn khôi phục hoặc cập nhật. |
| paths | Danh sách file/thư mục trong working copy được lưu cache. |
| policy | Chọn tải cache, upload cache hoặc cả hai. |
| fallback_keys | Danh sách key dự phòng khi key chính không có cache. |
| when | Quy định trạng thái job nào cho phép upload cache. |

Các path phải nằm trong working copy của dự án. Không dùng cache để lưu file nằm ngoài thư mục làm việc của job. Nếu không khai báo key, GitLab dùng key mặc định default; nhiều job không có key riêng có thể dùng chung cache và vô tình ghi đè nội dung của nhau.

Ví dụ dùng lockfile làm key:

~~~yaml
install-dependencies:
  stage: build
  image: node:22
  cache:
    key:
      files:
        - package-lock.json
    paths:
      - .npm/
    policy: pull-push
  script:
    - npm ci --cache .npm --prefer-offline
~~~

cache:key:files tạo key dựa trên nội dung file được chỉ định. Khi lockfile đổi, key đổi theo; khi lockfile không đổi, các branch và pipeline có thể dùng chung cache tương ứng. Cách này thường phù hợp hơn key cố định cho toàn dự án vì dependency cache được gắn với bộ dependency đã khóa.

Có thể dùng key theo branch khi muốn tách cache giữa các branch:

~~~yaml
cache:
  key: "npm-$CI_COMMIT_REF_SLUG"
  paths:
    - .npm/
~~~

Không đưa dấu / trực tiếp vào cache key. CI_COMMIT_REF_SLUG phù hợp hơn CI_COMMIT_REF_NAME vì giá trị slug được chuẩn hóa để dùng trong tên key.

## 7. Chọn policy để tránh nhiều job cùng ghi một cache

policy điều khiển cách job tương tác với cache:

- pull-push: tải cache trước job và upload cache sau job; đây là mặc định.
- pull: chỉ tải cache, không upload bản mới.
- push: không tải cache đầu job, chỉ upload cache sau khi chạy.

Khi nhiều job chạy song song và cùng dùng một key, không nên để tất cả đều pull-push nếu chúng ghi nội dung cache khác nhau. Job hoàn tất sau có thể ghi đè archive của job trước. Một mẫu phổ biến là dùng một job chuẩn bị cache để upload, còn các job kiểm thử chỉ đọc:

~~~yaml
stages:
  - prepare
  - test

prepare-node-cache:
  stage: prepare
  image: node:22
  cache:
    key:
      files:
        - package-lock.json
    paths:
      - .npm/
    policy: pull-push
  script:
    - npm ci --cache .npm --prefer-offline

unit-tests:
  stage: test
  image: node:22
  cache:
    key:
      files:
        - package-lock.json
    paths:
      - .npm/
    policy: pull
  script:
    - npm ci --cache .npm --prefer-offline
    - npm test

integration-tests:
  stage: test
  image: node:22
  cache:
    key:
      files:
        - package-lock.json
    paths:
      - .npm/
    policy: pull
  script:
    - npm ci --cache .npm --prefer-offline
    - npm run test:integration
~~~

Job prepare-node-cache có thể tạo hoặc cập nhật cache. Hai job kiểm thử chỉ tải cache và không tranh nhau upload. Các job vẫn chạy npm ci để cài dependency đúng với lockfile; cache .npm/ chỉ giúp giảm tải package từ registry.

## 8. Dùng fallback key khi cache chính chưa tồn tại

Một branch mới thường chưa có cache riêng. fallback_keys cho phép thử cache của branch mặc định hoặc cache dùng chung trước khi tải dependency hoàn toàn từ đầu:

~~~yaml
cache:
  key: "npm-$CI_COMMIT_REF_SLUG"
  fallback_keys:
    - npm-$CI_DEFAULT_BRANCH
    - npm-default
  paths:
    - .npm/
  policy: pull-push
~~~

GitLab thử key chính trước. Nếu không tìm thấy, GitLab lần lượt thử từng fallback key; nếu không có cache nào, job tiếp tục chạy mà không dùng cache. Khi job hoàn tất, Runner có thể upload cache mới theo key chính.

Fallback cache hữu ích khi branch mới bắt đầu từ dependency giống branch mặc định. Tuy nhiên, chỉ dùng fallback giữa các nhóm có cùng định dạng cache và tương thích về nền tảng, kiến trúc, phiên bản runtime. Không dùng fallback quá rộng khiến job nhận dữ liệu cũ hoặc không tương thích.

## 9. Cache và artifact có mục đích khác nhau

Cache và artifact đều chuyển file giữa các lần chạy, nhưng phục vụ hai nhu cầu khác nhau:

| Tiêu chí | Cache | Artifact |
| --- | --- | --- |
| Mục đích | Tăng tốc bằng cách tái sử dụng dependency hoặc dữ liệu có thể tạo lại | Chuyển giao kết quả job, build output, report hoặc file cần tải xuống |
| Nơi lưu | Runner local cache hoặc distributed object storage do Runner cấu hình | GitLab lưu artifact của job |
| Phạm vi | Có thể dùng giữa pipeline và job có cùng cache key | Thường gắn với job/pipeline cụ thể |
| Độ tin cậy | Không bảo đảm luôn có; job phải xử lý cache miss | Dùng để cung cấp đầu ra đã tạo, có thời hạn lưu theo cấu hình |
| Ví dụ | .npm/, .cache/pip/, vendor/bundle/ | dist/, package build, test report |

Không dùng cache làm nơi lưu kết quả build bắt buộc phải chuyển sang job deploy. Với kết quả cần chuyển giao chính xác, dùng artifacts. Ngược lại, không cần upload dependency cache thành artifact nếu mục tiêu chỉ là giảm thời gian tải lại.

## 10. Bảo mật và phân vùng cache

Cache có thể chứa file được tạo từ mã hoặc dependency không đáng tin cậy. Nếu một pipeline có thể ghi cache mà pipeline khác có quyền tin cậy sẽ đọc lại, nội dung cache có thể bị thay thế hoặc đầu độc.

Một số nguyên tắc:

- Không lưu password, token, private key hoặc file chứa secrets trong cache.
- Tách cache theo project, lockfile, nền tảng hoặc kiến trúc khi nội dung không tương thích.
- Không chia sẻ cache giữa các nhóm có mức tin cậy khác nhau nếu không có kiểm soát.
- Giữ thiết lập tách cache giữa protected và non-protected branches trừ khi đã đánh giá rõ rủi ro và người dùng có quyền ghi cache đều đáng tin cậy.
- Giới hạn quyền đọc/ghi object storage cho Runner cần dùng; không cấp quyền bucket rộng cho job script.
- Dùng mã hóa tại chỗ lưu trữ và TLS khi truyền dữ liệu theo chính sách tổ chức.
- Đặt lifecycle rule để xóa cache cũ, giảm chi phí và hạn chế dữ liệu tồn tại lâu.
- Dùng key có version hoặc gắn lockfile để tránh tái sử dụng cache không tương thích.

Cache không phải một ranh giới bảo mật. Job có thể đọc dữ liệu cache được khôi phục vào working directory. Vì vậy, không để job không tin cậy đọc cache chứa nội dung nhạy cảm.

## 11. Chọn mô hình theo kiến trúc Runner

| Kiến trúc triển khai | Mô hình cache phù hợp | Lưu ý |
| --- | --- | --- |
| Một Runner cố định trên một máy | Cache cục bộ | Các job cần cache nên được định tuyến về Runner đó. |
| Nhiều Runner cố định trên các máy khác nhau | Distributed cache hoặc shared filesystem | Nếu dùng local cache riêng, job có thể miss cache khi đổi máy. |
| Docker executor với nhiều Runner instance | Distributed cache hoặc mount chung được quản trị | Docker volume mặc định có thể tách riêng theo Runner instance. |
| Kubernetes executor | Distributed cache qua object storage | Pod job có thể được tạo trên node khác nhau; cache local của pod không bền. |
| Runner autoscaling/ephemeral | Distributed cache | Máy mới không có cache cục bộ của máy đã bị thu hồi. |
| Runner dùng NFS/shared mount | Shared filesystem có kiểm soát | Cần cùng kiến trúc và cấu hình mount ổn định; đánh giá hiệu năng và locking. |

Khi chọn distributed cache, hãy đo cả thời gian tải archive và thời gian tiết kiệm được nhờ tránh tải dependency. Với dependency nhỏ, việc tải archive từ object storage có thể không nhanh hơn tải trực tiếp từ package registry ở gần Runner.

## 12. Chẩn đoán cache không được chia sẻ hoặc không được khôi phục

Khi job liên tục tải dependency lại từ đầu, hãy kiểm tra:

1. Job có khai báo cache và paths đúng không?
2. Cache key có giống nhau giữa job tạo và job đọc không?
3. Các job có được giao cho cùng Runner/máy hay khác Runner?
4. Nếu dùng Docker, volume cache có được chia sẻ đúng giữa các Runner instance không?
5. Nếu dùng distributed cache, Type, bucket/container, region, endpoint và Shared có đồng nhất không?
6. Runner manager có quyền đọc/ghi object storage không?
7. Network, DNS, TLS và endpoint object storage có hoạt động không?
8. policy có cho phép job upload cache không?
9. Protected/non-protected cache separation có làm key khác nhau không?
10. Cache có bị ghi đè bởi job khác cùng key hoặc bị lifecycle rule xóa không?

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Job A tạo cache, job B không tìm thấy | Hai job chạy trên Runner/máy khác nhau và chỉ có local cache | Dùng distributed cache hoặc định tuyến về cùng Runner ổn định. |
| Cache miss sau khi dependency đổi | Lockfile làm cache key thay đổi | Đây là hành vi mong đợi; job tạo cache mới. |
| Cache thường xuyên bị thay thế | Nhiều job cùng key và cùng pull-push upload khác nhau | Chỉ định một job upload, các job còn lại dùng pull. |
| Runner không upload được cache | Sai quyền bucket, endpoint, region hoặc credential | Kiểm tra log Runner manager và quyền object storage. |
| Cache cũ gây lỗi build | Key không phản ánh runtime/OS/architecture hoặc dependency | Bổ sung thành phần vào key hoặc đổi version prefix. |
| Cache không tương thích giữa hai máy | Khác kiến trúc hoặc runtime | Tách key theo OS/architecture/runtime. |
| Cache biến mất trên Runner autoscale | Máy tạo cache đã bị thu hồi | Dùng distributed cache bền vững. |

Để làm mới cache, có thể đổi cache key hoặc xóa cache theo chức năng quản lý của GitLab. Sau khi xóa, job sẽ phải tải dependency lại; hãy bảo đảm dependency được pin bằng lockfile để kết quả cài đặt không thay đổi ngoài dự kiến.

## 13. Thực hành

Tạo một pipeline Node.js có job prepare-cache và hai job unit-tests, integration-tests. Dùng package-lock.json làm cache key và lưu thư mục .npm/. Cấu hình job chuẩn bị dùng pull-push, hai job kiểm thử dùng pull. Chạy pipeline hai lần trên cùng Runner và so sánh log tải package.

Tiếp theo, chạy các job trên hai Runner khác máy với distributed cache tắt. Quan sát cache miss khi job chuyển Runner. Sau đó cấu hình object storage cho Runner lab, bật distributed cache và chạy lại để xác nhận Runner thứ hai có thể khôi phục cache do Runner thứ nhất tạo.

Cuối cùng, tạo một branch mới và thêm fallback_keys trỏ đến cache của branch mặc định. Thử thay đổi package-lock.json, kiểm tra cache key mới và quan sát cache miss dự kiến. Ghi lại thời gian chạy, dung lượng archive, thời gian upload/download và số lần cache hit/miss. Không đưa credential hoặc file nhạy cảm vào thư mục cache trong bài thực hành.

## Tài liệu tham khảo

- [GitLab Docs: Caching in GitLab CI/CD](https://docs.gitlab.com/ci/caching/)
- [GitLab Docs: CI/CD YAML syntax reference — cache](https://docs.gitlab.com/ci/yaml/#cache)
- [GitLab Runner Docs: Advanced configuration — distributed cache](https://docs.gitlab.com/runner/configuration/advanced-configuration/#the-runnerscache-section)
- [GitLab Runner Docs: Autoscale and distributed cache](https://docs.gitlab.com/runner/configuration/autoscale/)
