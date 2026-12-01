# Quản lý cache phân tán, workspace và dung lượng đĩa

GitLab Runner cần lưu nhiều dữ liệu trong quá trình chạy pipeline: source code được checkout, dependency đã tải, cache giữa các lần chạy, container image, build layer, artifact tạm và log. Khi số job đồng thời tăng hoặc Runner chạy trên nhiều máy, dữ liệu này có thể chiếm hết ổ đĩa, làm job chậm, không tạo được cache hoặc thất bại ở bước chuẩn bị và upload artifact.

Vận hành ổn định cần quản lý ba lớp riêng biệt:

- **Cache CI/CD**: dữ liệu có thể tái tạo, được dùng để giảm thời gian tải dependency.
- **Workspace của Runner**: thư mục làm việc, volume, pod hoặc máy ảo mà job sử dụng.
- **Dung lượng lưu trữ**: ổ đĩa local, Docker storage, Kubernetes ephemeral storage và object storage dùng cho cache phân tán.

Bài này hướng dẫn thiết kế cache cho nhiều Runner, cấu hình cache backend, quản lý vòng đời workspace, dọn Docker storage, đặt giới hạn dung lượng trên Kubernetes và theo dõi áp lực đĩa.

## 1. Phân biệt cache, artifact và workspace

Ba loại dữ liệu có vòng đời và mục đích khác nhau:

| Loại dữ liệu | Dùng để làm gì? | Nơi lưu thường gặp | Có thể tạo lại? |
|---|---|---|---|
| Cache | Tái sử dụng dependency hoặc dữ liệu trung gian để tăng tốc job. | Local storage của Runner hoặc object storage như S3, GCS, Azure Blob. | Có. Job phải chạy đúng ngay cả khi cache bị mất. |
| Artifact | Chuyển kết quả giữa các job hoặc lưu sản phẩm/report của pipeline. | GitLab artifact storage hoặc object storage được GitLab cấu hình. | Có thể tạo lại, nhưng cần lưu theo retention của quy trình phát hành. |
| Workspace | Chứa source checkout, file tạm, build output và dữ liệu trong lúc job chạy. | Docker volume, thư mục trên host, Kubernetes pod volume hoặc VM. | Thường có thể tạo lại từ source và dependency. |

Cache không phải kho lưu bản build chính thức. Không lưu binary phát hành duy nhất, secret, file cấu hình production hoặc dữ liệu không thể tái tạo trong cache. Nếu cần chuyển một file build giữa các job, dùng **artifacts**. Nếu cần lưu package/image lâu dài, dùng Package Registry hoặc Container Registry.

Các đường dẫn cache và artifact trong **.gitlab-ci.yml** phải nằm bên trong thư mục dự án. Cache được khai báo theo job bằng keyword **cache**; nếu không khai báo thì job không dùng cache.

## 2. Cache hoạt động qua các bước của Runner

Với Docker executor, một job thường đi qua các bước:

~~~text
Prepare
  |
  v
Pre-job
  - clone/fetch source
  - khôi phục cache
  - tải artifacts từ job trước
  |
  v
Job
  - chạy script build/test/deploy
  |
  v
Post-job
  - đóng gói và upload cache
  - upload artifacts
~~~

Kubernetes executor cũng có các bước tương tự: tạo pod, checkout source, khôi phục cache và artifact, chạy script, rồi đóng gói và upload dữ liệu. Vì cache được tải và giải nén trước khi script chạy, cache lớn có thể làm tăng thời gian khởi động job và tiêu thụ dung lượng tạm trên Runner.

Cache có thể được dùng lại giữa các pipeline của cùng project. Các project khác nhau không chia sẻ cache CI/CD chỉ bằng cách đặt cùng một key. Mặc định, cache của protected branch/tag được tách khỏi cache của ref không được bảo vệ. Đây là ranh giới bảo mật quan trọng.

## 3. Thiết kế cache key theo nội dung dependency

Cache key quyết định job tìm và ghi archive nào. Nếu nhiều job dùng cùng key nhưng cache các thư mục khác nhau, chúng có thể ghi đè archive của nhau.

Một cache key tốt nên gắn với:

- Lockfile hoặc manifest xác định phiên bản dependency.
- Hệ điều hành và kiến trúc nếu cache chứa binary/native module.
- Phiên bản runtime hoặc toolchain khi chúng ảnh hưởng đến nội dung cache.
- Branch/ref nếu cần cách ly dữ liệu giữa các luồng phát triển.

### Dùng cache:key:files

Với dự án Node.js, có thể tạo cache key từ nội dung **package-lock.json**:

~~~yaml
stages:
  - prepare
  - test

warm_npm_cache:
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

unit_tests:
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
~~~

GitLab tính cache key từ nội dung các file được khai báo. Khi lockfile thay đổi, key thay đổi và job bắt đầu một cache mới. Nếu file không tồn tại, file đó bị bỏ qua khi tính key; nếu không có file nào trong danh sách tồn tại, GitLab dùng key mặc định. Vì vậy, hãy xác nhận lockfile được commit và đường dẫn đúng.

Ví dụ dùng thư mục **.npm/** thay vì **node_modules/**. Cache npm download có thể được tái sử dụng, trong khi **npm ci** tạo lại thư mục cài đặt từ lockfile. Cách này giảm nguy cơ dùng lại một thư mục cài đặt không khớp với runtime hiện tại.

### Dùng fallback_keys

Khi cache theo branch chưa tồn tại, có thể khôi phục cache từ default branch:

~~~yaml
test_dependencies:
  image: node:22
  cache:
    key: npm-$CI_COMMIT_REF_SLUG
    fallback_keys:
      - npm-$CI_DEFAULT_BRANCH
      - npm-default
    paths:
      - .npm/
    policy: pull-push
  script:
    - npm ci --cache .npm --prefer-offline
    - npm test
~~~

GitLab tìm cache theo thứ tự:

1. Key chính của job.
2. Các key trong **fallback_keys**, theo thứ tự khai báo.
3. Global fallback key nếu được cấu hình qua **CACHE_FALLBACK_KEY**.

Khi tìm thấy cache đầu tiên, quá trình khôi phục dừng lại. Fallback chỉ giúp giảm lần tải đầu tiên; package manager vẫn phải kiểm tra lockfile và xác minh dependency theo quy trình của nó.

### Giới hạn và lưu ý về key

- Mỗi job hỗ trợ tối đa bốn cache entries.
- Key mặc định là **default** nếu không khai báo **cache:key**. Các job cùng dùng key mặc định có thể ghi đè archive của nhau nếu cache paths khác nhau.
- Key không được chứa dấu gạch chéo hoặc chỉ gồm dấu chấm.
- Nếu cache chứa native module, cân nhắc đưa OS, kiến trúc CPU và phiên bản runtime vào key.
- Đừng dùng một key chung cho thư mục dependency của nhiều toolchain không tương thích.

## 4. Chọn cache policy để tránh nhiều job ghi cùng lúc

Keyword **cache:policy** kiểm soát job tải cache, upload cache hay làm cả hai:

| Policy | Khi bắt đầu job | Khi job kết thúc | Trường hợp dùng |
|---|---|---|---|
| **pull-push** | Tải cache nếu có. | Upload cache mới/cập nhật. | Mặc định; phù hợp một job chuẩn bị cache. |
| **pull** | Chỉ tải cache. | Không upload. | Nhiều job test chạy song song và cùng đọc cache. |
| **push** | Không tải cache. | Upload cache. | Job tạo cache từ đầu hoặc cập nhật cache theo lịch. |

Nếu nhiều job song song cùng dùng một key và cùng có policy **pull-push**, chúng có thể upload archive theo thứ tự không dự đoán được. Điều này vừa tạo tải lên object storage vừa có thể khiến cache cuối cùng không phản ánh cùng một tập đường dẫn.

Mô hình dễ vận hành là một job chuẩn bị dependency dùng **pull-push**, còn các job test chỉ dùng **pull**. Nếu không có cache, job vẫn tải dependency từ nguồn và tạo kết quả đúng; chỉ có thời gian chạy tăng lên.

Có thể kế thừa cấu hình cache chung rồi ghi đè policy theo job:

~~~yaml
default:
  cache: &dependency_cache
    key:
      files:
        - package-lock.json
    paths:
      - .npm/
    policy: pull-push

unit_tests:
  cache:
    <<: *dependency_cache
    policy: pull
  script:
    - npm ci --cache .npm --prefer-offline
    - npm test
~~~

Nếu một job không nên dùng cache, đặt **cache: []** trong job đó để vô hiệu hóa cấu hình cache kế thừa.

## 5. Ranh giới bảo mật của cache

Cache có thể được ghi bởi pipeline và được khôi phục bởi pipeline sau. Nếu job từ branch không tin cậy ghi dữ liệu vào cache mà job phát hành tin cậy sử dụng, dữ liệu đã bị can thiệp có thể đi vào build hoặc test sau đó.

Các nguyên tắc cần giữ:

- Giữ tách biệt cache protected và non-protected branch/tag theo mặc định.
- Không tắt tùy chọn tách cache protected branch nếu contributor không được tin cậy tuyệt đối.
- Không cache file chứa token, password, private key, kubeconfig hoặc secret runtime.
- Không dùng cache làm nơi truyền dữ liệu nhạy cảm giữa các project.
- Kiểm tra dependency bằng lockfile, hash hoặc chữ ký; cache hit không phải bằng chứng dependency hợp lệ.
- Tách cache của pipeline fork/MR khỏi cache được dùng để publish hoặc deploy.
- Dùng quyền object storage chỉ cho phép Runner cần thiết đọc/ghi prefix cache của nó.

Từ GitLab Runner 18.4.0, có thể bật **FF_HASH_CACHE_KEYS** để Runner băm cache key bằng SHA-256 trước khi tạo đường dẫn cache. Tính năng này thay đổi tên và vị trí cache archive. Runner 19.0 bổ sung shard prefix cho distributed cache khi bật flag này; nâng cấp có thể làm cache cũ không còn được tìm thấy và job đầu tiên phải tải dependency lại. Các Runner chia sẻ cùng cache cần đồng bộ cấu hình flag.

## 6. Khi nào cần distributed cache?

Cache local phù hợp khi tất cả job có khả năng chạy trên cùng một Runner host hoặc nhóm job dùng chung một thư mục cache. Khi dùng nhiều Runner độc lập, job tiếp theo có thể được phân vào máy khác và không tìm thấy cache local.

Với autoscaling, mỗi job có thể chạy trên VM hoặc pod mới. Cache local của máy trước không tồn tại trên máy mới hoặc bị xóa sau khi job kết thúc. Distributed cache giải quyết vấn đề này bằng cách lưu archive vào object storage dùng chung.

GitLab Runner hỗ trợ các backend:

- Amazon S3.
- MinIO hoặc dịch vụ tương thích S3.
- Google Cloud Storage.
- Azure Blob Storage.

Mô hình hoạt động:

~~~mermaid
flowchart TD
    A["Runner A"] --> B["Object storage cache"]
    C["Runner B"] --> B
    D["Runner autoscale C"] --> B
    A --> E["Job restore cache"]
    C --> F["Job upload cache"]
    D --> G["Job restore cache"]
~~~

Runner tải cache archive từ object storage trước khi chạy script và upload archive sau khi job hoàn tất. Nếu một Runner tạo cache, Runner khác có thể khôi phục cùng cache khi project, key và quyền truy cập phù hợp.

Distributed cache không làm các project khác nhau tự động dùng chung cache. Cache vẫn được phân vùng theo project và cache key. Trường **Shared** trong cấu hình Runner bật chia sẻ cache giữa các Runner dùng cùng backend; nó không bỏ qua ranh giới project của GitLab.

## 7. Cấu hình distributed cache với S3

Ví dụ cấu hình một Runner dùng S3 và IAM role:

~~~toml
concurrent = 4

[[runners]]
  name = "runner-docker-a"
  executor = "docker"
  [runners.docker]
    image = "alpine:3.22"
    volumes = ["/cache"]

  [runners.cache]
    Type = "s3"
    Path = "gitlab-runner"
    Shared = true
    MaxUploadedArchiveSize = 1073741824

    [runners.cache.s3]
      AuthenticationType = "iam"
      BucketName = "ci-runner-cache"
      BucketLocation = "ap-southeast-1"
      RoleARN = "arn:aws:iam::123456789012:role/gitlab-runner-cache"
      ServerAddress = "s3.amazonaws.com"
      Insecure = false
~~~

Đây là cấu hình minh họa. Cần tạo bucket, IAM role và quyền đọc/ghi object phù hợp trước khi khởi động Runner. Identity của Runner phải lấy được credential từ AWS SDK default credential chain (ví dụ instance profile hoặc workload identity) và được phép AssumeRole sang RoleARN. Runner dùng credential tạm thời theo phạm vi object để upload/download cache. Không đưa access key dài hạn vào repository hoặc chia sẻ file config.toml có chứa credential.

Ý nghĩa các trường:

- **Type** chọn backend object storage.
- **Path** thêm prefix để nhóm cache trong bucket.
- **Shared** cho phép các Runner dùng chung cache backend.
- **MaxUploadedArchiveSize** giới hạn kích thước archive Runner chấp nhận upload; cần đặt giới hạn tương ứng ở storage provider vì riêng giới hạn này không thay thế được chính sách của bucket.
- **RoleARN** dùng IAM role để cấp quyền tạo URL upload/download có thời hạn; tránh lưu static key trong cấu hình.
- **BucketLocation** nên gần khu vực Runner để giảm độ trễ và chi phí truyền dữ liệu.

Với Google Cloud Storage, cấu hình **Type = "gcs"** và phần **runners.cache.gcs** với bucket cùng credential/Workload Identity phù hợp. Với Azure Blob Storage, dùng **Type = "azure"** và phần **runners.cache.azure**. Tên trường xác thực và cách cấp identity phụ thuộc backend; dùng managed/workload identity khi có thể.

### Bảo vệ và quản lý bucket

- Chỉ cấp quyền đọc/ghi đúng bucket hoặc prefix cache cho Runner manager.
- Bật mã hóa khi lưu trữ và TLS khi truyền dữ liệu.
- Không cho phép truy cập bucket công khai.
- Dùng lifecycle rule để xóa object cache cũ sau khoảng thời gian phù hợp với tần suất build.
- Theo dõi số object, tổng dung lượng, request rate, lỗi 4xx/5xx và chi phí request.
- Đặt quota/limit cho archive và dung lượng để một job không thể đẩy cache quá lớn.
- Không dùng bucket cache làm nơi lưu release artifact hoặc bản sao lưu.

Cache có thể được tạo lại nên retention thường ngắn hơn artifact phát hành. Chọn thời gian giữ dựa trên chu kỳ làm việc và chi phí; nếu xóa cache, job phải có thể tải dependency lại từ nguồn đáng tin cậy.

## 8. Tối ưu truyền cache phân tán

Với archive lớn hoặc Runner ở xa object storage, thời gian upload/download có thể chiếm phần đáng kể của job.

Các cách tối ưu:

- Đặt bucket cùng region hoặc gần Runner.
- Chỉ cache thư mục thực sự giúp giảm thời gian cài dependency.
- Tránh cache output đã có thể tải nhanh từ registry hoặc artifact store.
- Dùng compression phù hợp với CPU và network.
- Đo thời gian khôi phục và upload trước khi bật truyền song song.

GitLab Runner hỗ trợ các định dạng nén **zip**, **tarzstd** và **zipzstd**. TAR với Zstandard thường có tỷ lệ nén tốt; ZIP-Zstandard nén từng file song song nên có thể tạo/giải nén nhanh hơn trên Runner nhiều lõi nhưng archive có thể lớn hơn.

Ví dụ đặt định dạng nén cho job:

~~~yaml
dependency_cache:
  variables:
    CACHE_COMPRESSION_FORMAT: "tarzstd"
    CACHE_COMPRESSION_LEVEL: "fast"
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

Runner cũng hỗ trợ **FF_USE_PARALLEL_CACHE_TRANSFER** để tải theo nhiều range request hoặc upload multipart song song khi backend hỗ trợ. Các biến **CACHE_CONCURRENCY** và **CACHE_CHUNK_SIZE** điều khiển mức song song và kích thước chunk. Chỉ bật sau khi đo hiệu năng và xác nhận backend hỗ trợ range/multipart; tăng concurrency quá cao có thể làm tăng tải lên storage hoặc network.

## 9. Quản lý workspace và build directory

GitLab Runner quản lý thư mục build để checkout repository và chạy script. Vị trí mặc định phụ thuộc executor:

| Executor | Build directory mặc định |
|---|---|
| Docker, Kubernetes, Docker Machine | **/builds** bên trong container. |
| Docker Autoscaler | **/builds** bên trong container. |
| Shell | **$PWD/builds** trên máy Runner. |
| Instance, SSH, VirtualBox, Parallels | Thư mục **builds** trong home của user kết nối. |
| Custom | Phải cấu hình rõ. |

Runner có thể đặt lại **builds_dir** trong **config.toml**. Đường dẫn dự án được phân vùng theo Runner, concurrent slot, namespace và project. Không đặt tool dùng chung hoặc dữ liệu cần giữ lâu trong thư mục build; GitLab Runner cần toàn quyền quản lý nội dung tại đây và không bảo đảm các file tự thêm sẽ tồn tại ổn định giữa các lần chạy.

Một job nên tự chuẩn bị môi trường từ source, lockfile, image và dependency. Nếu cần tái sử dụng dữ liệu giữa các job, khai báo cache hoặc artifact rõ ràng. Không dựa vào việc job trước để lại file trong workspace của job sau.

### Shell executor cần chú ý hơn

Shell executor chạy script trực tiếp trên máy host dưới user của Runner. Workspace và file tạm có thể tồn tại trên filesystem của host, vì vậy:

- Tách Runner theo project hoặc mức độ tin cậy.
- Không chạy job từ fork không tin cậy trên host có credential production.
- Dọn workspace theo lịch và theo trạng thái job; không xóa thư mục đang được job sử dụng.
- Kiểm tra file tạm, tool cache và Git configuration có thể tồn tại giữa các job.
- Không cài dependency hoặc tool vào thư mục build của project nếu cần dùng lâu dài.

Từ GitLab Runner 17.10, Runner dọn một số Git lock files và post-checkout hook ở đầu/cuối build. **clean_git_config** mặc định bật với hầu hết executor nhưng mặc định tắt với Shell executor và khi **GIT_STRATEGY=none**. Hãy kiểm tra cấu hình thực tế, đặc biệt với Runner chạy nhiều project.

## 10. Quản lý Docker volumes, images và build cache

Docker executor thường lưu:

- Workspace ở **/builds/namespace/project**.
- Cache ở **/cache** trong container.
- Persistent volume được khai báo trong **volumes** của Runner.
- Image layers và build cache trong Docker storage của host.

Ví dụ cấu hình volume:

~~~toml
[[runners]]
  executor = "docker"
  [runners.docker]
    image = "alpine:3.22"
    volumes = [
      "/cache",
      "/srv/gitlab-runner/builds:/builds"
    ]
~~~

Nếu thay đổi đường dẫn cache của Docker executor, cần khai báo volume tương ứng trong **volumes** để dữ liệu được lưu bền vững. Các thư mục trong **volumes** tồn tại qua nhiều build; do đó chúng cần được giám sát và dọn theo vòng đời.

### Kiểm tra Docker storage

Trên host Runner, dùng:

~~~sh
df -h
df -i
docker system df
clear-docker-cache space
~~~

**df -h** cho biết dung lượng filesystem; **df -i** cho biết inode còn lại; **docker system df** cho biết dung lượng images, containers, volumes và build cache; **clear-docker-cache space** hiển thị dung lượng Docker có thể thu hồi.

### Dọn dữ liệu không còn sử dụng

GitLab cung cấp script **clear-docker-cache** để loại bỏ container và volume không còn được sử dụng bởi Runner. Có thể chạy định kỳ, ví dụ hàng tuần, nhưng cần giữ một lượng image/container gần đây để không làm mất toàn bộ lợi ích cache.

Ví dụ:

~~~sh
clear-docker-cache space
clear-docker-cache prune-volumes
~~~

Script **clear-docker-cache** không xóa Docker images. Nếu cần thu hồi image không còn dùng, trước tiên kiểm tra dung lượng và danh sách image, sau đó mới cân nhắc:

~~~sh
docker system df
docker image ls
docker system prune
~~~

**docker system prune** có thể xóa container, network, image không còn được tham chiếu và build cache không dùng. Đọc kỹ nội dung sẽ bị xóa trước khi chạy trên Runner production. Không dùng lệnh xóa toàn bộ Docker storage hoặc xóa volume đang được job sử dụng.

Nếu dùng Podman rootless, script cleanup phải chạy dưới đúng user sở hữu storage. Nếu chạy dưới user khác, script có thể nhìn thấy một storage trống và không dọn được dữ liệu thật.

## 11. Dung lượng ephemeral storage trên Kubernetes executor

Kubernetes executor tạo một pod cho mỗi job. Pod có build container, helper container và các service container. Build directory mặc định là ephemeral; khi pod bị xóa, dữ liệu trong pod sẽ mất.

Các vị trí có thể tiêu thụ dung lượng:

- Container writable layer.
- Image được pull vào node.
- **emptyDir** volume chứa workspace hoặc file tạm.
- Log của container.
- Artifact/cache archive trong giai đoạn nén và upload.
- PersistentVolumeClaim nếu cấu hình giữ workspace hoặc môi trường.

### Đặt request và limit

Kubernetes executor hỗ trợ cấu hình **ephemeral_storage_request** và **ephemeral_storage_limit** cho build container; các trường tương tự có thể đặt cho helper và service container. Request giúp scheduler tính tài nguyên cần thiết; limit giới hạn mức tiêu thụ của container.

Ví dụ:

~~~toml
[[runners]]
  executor = "kubernetes"
  [runners.kubernetes]
    ephemeral_storage_request = "2Gi"
    ephemeral_storage_limit = "6Gi"
    helper_ephemeral_storage_request = "1Gi"
    helper_ephemeral_storage_limit = "3Gi"
    service_ephemeral_storage_request = "1Gi"
    service_ephemeral_storage_limit = "3Gi"
~~~

Các giá trị trên chỉ minh họa. Hãy đo workload thực tế, tính cả workspace, image layer và artifact/cache archive trước khi chọn request/limit. Nếu job vượt ephemeral storage limit hoặc node thiếu dung lượng, pod có thể bị evict hoặc thất bại trong lúc ghi file.

### Dùng emptyDir hoặc PVC

**emptyDir** tạo thư mục tạm gắn với vòng đời pod. Mặc định dữ liệu nằm trên node storage; có thể đặt **size_limit** để giới hạn dung lượng. Nếu đặt **medium = "Memory"**, Kubernetes dùng tmpfs và dữ liệu tiêu thụ RAM, không phải disk.

~~~toml
[[runners.kubernetes.volumes.empty_dir]]
  name = "job-tmp"
  mount_path = "/tmp/job-data"
  size_limit = "2Gi"
~~~

Chỉ dùng PVC khi thật sự cần dữ liệu tồn tại qua nhiều job hoặc cần cơ chế resume. PVC có thể tăng chi phí và tạo dữ liệu tồn dư nếu không có cleanup. Nếu dùng PVC cho build directory, cần tránh nhiều job đồng thời ghi vào cùng một thư mục; có thể cần một PVC cho mỗi concurrency slot hoặc storage hỗ trợ ReadWriteMany.

Với các môi trường job suspend/resume thử nghiệm, GitLab Runner có cleanup loop cho PVC hết hạn. Tính năng này cần feature flag và quyền Kubernetes phù hợp; TTL mặc định của môi trường suspend là 7 ngày. Không áp dụng cấu hình PVC tạm này cho workspace thông thường nếu chưa xác nhận executor và tính năng đang dùng.

### Theo dõi node và pod

Khi job bị evict hoặc không ghi được file, kiểm tra:

~~~sh
kubectl get pods -n gitlab-runner
kubectl describe pod <job-pod> -n gitlab-runner
kubectl describe node <node-name>
kubectl get events -n gitlab-runner --sort-by=.lastTimestamp
~~~

Tìm các sự kiện **DiskPressure**, **ephemeral-storage**, eviction, volume mount hoặc lỗi ghi file. Kiểm tra cả node image filesystem và node local ephemeral storage; tăng request của pod không giải quyết được node đã hết dung lượng.

## 12. Lập kế hoạch dung lượng theo concurrency

Không chỉ tính dung lượng trung bình của một job. Khi nhiều job chạy đồng thời, workspace, image pull, cache restore và archive tạm có thể cùng tiêu thụ dung lượng.

Ước lượng ban đầu:

~~~text
Dung lượng cần cho Runner
  >= số job đồng thời
     x dung lượng làm việc đỉnh của một job
   + Docker images và build layers
   + cache archive tạm khi tải/nén
   + artifact tạm khi đóng gói/upload
   + log và file hệ thống
   + phần dự phòng vận hành
~~~

Ví dụ, nếu 8 job có thể dùng tối đa khoảng 3 GB workspace/cache tạm mỗi job, riêng phần job có thể cần khoảng 24 GB ở thời điểm cao điểm. Cần cộng thêm Docker images, build cache, log, artifact staging và khoảng trống cho quá trình cleanup. Đây là cách ước lượng, không phải mức cấp phát cố định cho mọi Runner.

Các khuyến nghị vận hành:

- Tách filesystem cho **/builds**, **/cache** và Docker data root khi cần giới hạn ảnh hưởng giữa các loại dữ liệu.
- Theo dõi cả dung lượng byte và inode; filesystem có thể hết inode dù vẫn còn GB trống.
- Dành headroom để job có thể nén và upload artifact trước khi cleanup.
- Không đặt concurrency chỉ theo số CPU; cân nhắc RAM, disk throughput, network và dung lượng tạm.
- Dùng autoscaling hoặc node pool riêng cho workload có yêu cầu storage khác nhau.
- Đặt lịch cleanup và retention cho local volumes, object storage cache và PVC.
- Không để log debug hoặc artifact không cần thiết tồn tại vô hạn.

## 13. Giám sát Runner, cache và storage

GitLab Runner có endpoint Prometheus **/metrics** khi bật metrics server trong **config.toml**. Metrics bao gồm số job đang chạy, số request API, lỗi, CPU/memory/process metrics và thông tin phiên bản Runner.

Ví dụ bật metrics:

~~~toml
listen_address = "127.0.0.1:9252"
~~~

Prometheus có thể scrape:

~~~sh
curl -s http://127.0.0.1:9252/metrics
~~~

Không expose endpoint metrics hoặc pprof ra Internet công cộng. Metrics server không có xác thực mặc định; giới hạn truy cập bằng loopback, firewall hoặc network policy.

Metrics Runner không thay thế metrics filesystem. Kết hợp với node exporter, cloud monitoring hoặc Kubernetes metrics để theo dõi:

| Nhóm | Chỉ số nên theo dõi |
|---|---|
| Runner | Jobs running, API request errors, runner errors, concurrency và job duration. |
| Host | Disk used/free, inode used/free, I/O wait, memory, CPU và network. |
| Docker | Image/volume/container/build cache size, reclaimable space và số container tồn dư. |
| Kubernetes | Node DiskPressure, ephemeral storage usage, pod eviction, PVC usage và event. |
| Object storage | Bucket size, object count, request latency, 4xx/5xx, lifecycle deletion và chi phí. |
| Pipeline | Cache hit/miss, thời gian restore/upload, job failure ở prepare/post-job và artifact size. |

Đặt cảnh báo theo xu hướng và tốc độ tăng trưởng, không chỉ theo một ngưỡng dung lượng. Ví dụ, nếu filesystem liên tục tăng sau mỗi pipeline và không giảm sau cleanup, cần tìm nguồn dữ liệu không có vòng đời rõ ràng.

## 14. Quy trình xử lý sự cố cache và hết dung lượng

Khi job báo cache miss, archive lỗi, không ghi được file hoặc Runner hết dung lượng:

1. Ghi nhận job ID, Runner ID, executor, project, cache key và thời điểm.
2. Kiểm tra job log ở bước restore/upload cache để phân biệt cache miss với lỗi quyền hoặc lỗi network.
3. Xác nhận các Runner có dùng cùng backend, prefix, bucket và cấu hình key hay không.
4. Kiểm tra cache path và paths trong YAML có khớp nhau không; bảo đảm các job dùng cùng key cũng dùng cùng tập đường dẫn.
5. Đo dung lượng local disk, inode, Docker storage hoặc Kubernetes ephemeral storage.
6. Kiểm tra quyền đọc/ghi object storage, IAM role, bucket policy, TLS và lifecycle rule.
7. Nếu cache bị hỏng hoặc không tương thích, đổi cache key hoặc xóa cache theo quy trình.
8. Dọn container/volume không dùng và object cache hết hạn; không xóa workspace hoặc volume đang có job hoạt động.
9. Chạy lại job và xác nhận nó có thể tải dependency từ nguồn ngay cả khi cache trống.
10. Ghi nguyên nhân gốc và điều chỉnh cache key, retention, concurrency hoặc storage capacity.

### Bảng lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Job trên Runner A có cache, Runner B không có | Hai Runner dùng local cache riêng. | Dùng một Runner cho nhóm job hoặc bật distributed cache/NFS dùng chung. |
| Cache miss thường xuyên khi autoscale | VM/pod mới không có local cache của máy trước. | Cấu hình object storage distributed cache. |
| Cache bị ghi đè giữa hai job | Cùng key nhưng cache paths khác nhau hoặc nhiều writer đồng thời. | Tách key theo nội dung/path; dùng một writer và policy pull cho consumer. |
| Job chậm khi restore cache | Archive quá lớn, network xa hoặc nén/giải nén tốn CPU. | Thu hẹp paths, đặt bucket gần Runner, đo compression và parallel transfer. |
| S3 trả AccessDenied | IAM role hoặc bucket policy thiếu GetObject/PutObject. | Kiểm tra role, prefix, region, endpoint và quyền thực tế. |
| Cache upload thất bại vì archive quá lớn | Archive vượt giới hạn hoặc storage policy. | Giảm cache paths, đặt MaxUploadedArchiveSize và giới hạn phía provider. |
| Runner báo no space left on device | /builds, /cache, Docker data root hoặc tmp đã đầy. | Đo từng filesystem, dọn dữ liệu không dùng và tăng dung lượng/concurrency phù hợp. |
| Docker disk usage tăng liên tục | Container, volume, image hoặc build layer không được dọn. | Dùng clear-docker-cache, kiểm tra docker system df và prune có chọn lọc. |
| Docker cleanup không giảm image storage | clear-docker-cache không xóa Docker images. | Kiểm tra image và dùng docker system prune sau khi xác nhận. |
| Kubernetes pod bị evict | Node hoặc container vượt ephemeral storage. | Kiểm tra DiskPressure, requests/limits, emptyDir và image storage. |
| Job sau dùng file cũ trong workspace | Workspace/persistent volume được dùng lại ngoài dự kiến. | Làm sạch dữ liệu job, tách concurrency slot và không dựa vào workspace giữa job. |
| Cache sau nâng cấp Runner bị miss | Đường dẫn cache thay đổi do FF_HASH_CACHE_KEYS hoặc thay đổi volume naming. | Đồng bộ feature flag, đọc migration note và dự kiến rebuild cache. |
| Job thành công nhưng cleanup không chạy | Cleanup phụ thuộc executor/host hoặc lỗi quyền dọn. | Kiểm tra Runner log, user sở hữu storage và quyền xóa volume/PVC. |

Cache miss tự nó không phải lỗi tính đúng đắn. Nếu job chỉ thành công khi cache có sẵn, quy trình cài dependency đang phụ thuộc sai vào dữ liệu tăng tốc.

## 15. Bài thực hành

Tạo một project thử nghiệm Node.js và hai Runner dùng Docker executor:

1. Cấu hình job dùng cache thư mục **.npm/** với key lấy từ **package-lock.json**.
2. Chạy pipeline lần đầu và ghi nhận thời gian tải dependency, thời gian restore/upload cache.
3. Chạy pipeline lần hai và xác nhận cache được khôi phục.
4. Sửa package-lock.json, chạy lại và quan sát cache key mới.
5. Thêm fallback key theo default branch và kiểm tra branch mới có thể dùng cache dự phòng.
6. Tách job chuẩn bị cache dùng **pull-push** khỏi các job test song song chỉ dùng **pull**.
7. Gắn job vào hai Runner khác nhau; quan sát cache local không đồng bộ.
8. Cấu hình S3/MinIO/GCS/Azure distributed cache trong môi trường lab; xác nhận Runner thứ hai có thể khôi phục cache do Runner thứ nhất tạo.
9. Kiểm tra bucket policy và lifecycle rule; xác nhận cache object cũ được xóa theo retention.
10. Tạo một job thử nghiệm ghi dữ liệu vào workspace và quan sát thư mục build/volume sau khi job kết thúc.
11. Chạy **docker system df** và **clear-docker-cache space**, sau đó dọn container/volume không sử dụng.
12. Nếu dùng Kubernetes executor, đặt ephemeral storage request/limit và emptyDir size limit; quan sát pod events và node storage.
13. Bật Runner Prometheus metrics trong mạng nội bộ, kết hợp disk metrics của host/cluster.
14. Xóa cache thử nghiệm hoặc đổi key; xác nhận job vẫn hoàn tất bằng cách tải dependency lại từ lockfile.

Không chạy cleanup toàn bộ Docker host hoặc xóa PVC đang phục vụ job thật. Bài thực hành nên dùng Runner, bucket và namespace riêng.

## 16. Tự kiểm tra

- [ ] Tôi phân biệt cache, artifact và workspace.
- [ ] Tôi giải thích được vì sao cache miss không được làm sai kết quả build.
- [ ] Tôi thiết kế cache key theo lockfile, runtime và kiến trúc phù hợp.
- [ ] Tôi biết dùng fallback_keys và phân biệt pull, push, pull-push.
- [ ] Tôi biết protected và non-protected cache được tách mặc định.
- [ ] Tôi hiểu distributed cache giúp nhiều Runner/autoscaler chia sẻ dữ liệu qua object storage.
- [ ] Tôi biết cấu hình S3/GCS/Azure và quyền truy cập tối thiểu cho Runner.
- [ ] Tôi biết đặt lifecycle rule và giới hạn kích thước archive.
- [ ] Tôi xác định được build directory, cache directory và Docker storage.
- [ ] Tôi biết dọn container/volume và hiểu clear-docker-cache không xóa image.
- [ ] Tôi đặt được ephemeral storage request/limit và emptyDir size limit cho Kubernetes.
- [ ] Tôi biết theo dõi dung lượng byte, inode, Docker storage, PVC và object storage.
- [ ] Tôi biết xử lý cache mismatch, no space left on device và pod eviction.
- [ ] Tôi không lưu secret hoặc artifact phát hành duy nhất trong cache.

## Tài liệu tham khảo

- [GitLab Docs: Caching in GitLab CI/CD](https://docs.gitlab.com/ci/caching/)
- [GitLab Docs: CI/CD YAML syntax reference — cache](https://docs.gitlab.com/ci/yaml/#cache)
- [GitLab Docs: Advanced GitLab Runner configuration](https://docs.gitlab.com/runner/configuration/advanced-configuration/)
- [GitLab Docs: Speed up job execution and distributed cache](https://docs.gitlab.com/runner/configuration/speed_up_job_execution/)
- [GitLab Docs: Docker executor — storage and cache cleanup](https://docs.gitlab.com/runner/executors/docker/)
- [GitLab Docs: Kubernetes executor — storage requests, limits and volumes](https://docs.gitlab.com/runner/executors/kubernetes/)
- [GitLab Docs: Monitor GitLab Runner usage](https://docs.gitlab.com/runner/monitoring/)
- [GitLab Docs: Runner fleet configuration and best practices](https://docs.gitlab.com/topics/runner_fleet_design_guides/)
