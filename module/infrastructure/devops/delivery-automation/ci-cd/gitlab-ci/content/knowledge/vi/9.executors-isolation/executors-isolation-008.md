# Workspace, volume và dữ liệu còn sót giữa các lần chạy

Một job GitLab CI/CD có thể tạo ra nhiều loại dữ liệu: mã nguồn được checkout, file build, báo cáo kiểm thử, dependency đã tải, file tạm và thông tin xác thực. Một số dữ liệu chỉ cần tồn tại trong thời gian job chạy; một số cần chuyển sang job khác hoặc dùng lại ở pipeline sau. Nếu không hiểu vòng đời của workspace và volume, nhóm có thể vô tình dùng dữ liệu cũ, làm rò rỉ secrets hoặc khiến kết quả build phụ thuộc vào trạng thái của Runner từ lần chạy trước.

Workspace là thư mục mà job dùng để làm việc, thường được truy cập qua biến `CI_PROJECT_DIR`. Volume là vùng lưu trữ được gắn vào môi trường thực thi, có thể tồn tại lâu hơn container hoặc pod chứa job. Khi job kết thúc, container hay pod có thể bị xóa nhưng dữ liệu trong volume được gắn ngoài vẫn còn. Ngược lại, một host Runner dùng lâu dài có thể giữ lại file trong workspace ngay cả khi tiến trình job đã dừng.

Bài học này thuộc module thực hành thiết kế pipeline GitLab CI/CD bằng .gitlab-ci.yml. Người học sẽ tìm hiểu vòng đời workspace và volume trên các executor phổ biến, phân biệt dữ liệu tạm với cache và artifact, kiểm soát Git checkout/cleanup, và thiết kế cách lưu trữ, chia sẻ, làm sạch dữ liệu an toàn giữa các lần chạy.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích vai trò của workspace, `CI_PROJECT_DIR`, volume và mount point.
- Phân biệt vòng đời file trong container, volume, host và pod.
- Mô tả dữ liệu có thể tồn tại sau job với Shell, Docker và Kubernetes executor.
- Sử dụng `GIT_STRATEGY` và `GIT_CLEAN_FLAGS` phù hợp với yêu cầu checkout.
- Phân biệt workspace, cache và artifact theo mục đích và vòng đời.
- Thiết kế quy trình làm sạch file tạm, credentials và dữ liệu build còn sót.
- Nhận diện nguy cơ rò rỉ hoặc nhiễm chéo khi nhiều job hoặc project dùng chung volume.

## Workspace và volume là gì?

### Workspace

Workspace là thư mục làm việc của job. Khi GitLab Runner checkout mã nguồn, repository thường được đặt trong thư mục dự án và đường dẫn được cung cấp qua biến `CI_PROJECT_DIR`. Các lệnh trong `script` thường chạy tại thư mục này.

Ví dụ:

~~~yaml
inspect_workspace:
  stage: test
  script:
    - echo "Project directory: $CI_PROJECT_DIR"
    - pwd
    - ls -la
~~~

Workspace có thể chứa:

- Mã nguồn được checkout.
- File được tạo trong lúc build hoặc kiểm thử.
- Dependency được tải về nếu công cụ lưu chúng trong repository.
- File tạm, log phụ hoặc dữ liệu trung gian.
- File cấu hình được tạo bởi script.

Workspace không mặc nhiên là nơi lưu trữ lâu dài. Vòng đời của nó phụ thuộc executor, cấu hình Runner, chiến lược Git và cơ chế cleanup.

### Volume và mount point

Volume là vùng lưu trữ được gắn vào môi trường thực thi. Mount point là đường dẫn bên trong container hoặc pod nơi volume xuất hiện. Ví dụ, một Docker container có thể nhìn thấy volume tại `/cache`, trong khi dữ liệu thực tế được lưu trong Docker volume hoặc một thư mục trên host.

Volume có thể được dùng để:

- Lưu cache hoặc dependency để tái sử dụng.
- Chia sẻ dữ liệu giữa các container hoặc job nếu cấu hình cho phép.
- Cung cấp file cấu hình hoặc chứng chỉ cho công cụ.
- Lưu dữ liệu cần tồn tại sau khi container hoặc pod kết thúc.

Điều quan trọng là phân biệt vòng đời của môi trường thực thi với vòng đời của nơi lưu trữ. Xóa container không nhất thiết xóa volume được gắn vào container đó. Xóa pod cũng không xóa PersistentVolumeClaim hoặc dữ liệu bên dưới nếu chính sách lưu trữ giữ lại dữ liệu.

## Dữ liệu tồn tại ở đâu sau khi job kết thúc?

Một file có thể nằm trong nhiều lớp lưu trữ:

| Vị trí | Vòng đời thường gặp | Điều cần kiểm tra |
|---|---|---|
| Writable layer của container | Thường mất khi container bị xóa | Container có được tái sử dụng hay bị thay thế sau job? |
| Docker volume | Có thể tồn tại sau khi container bị xóa | Runner tạo, gắn lại và thu hồi volume theo cấu hình nào? |
| Bind mount từ host | Tồn tại theo vòng đời thư mục trên host | Job khác hoặc project khác có thể đọc/ghi cùng đường dẫn không? |
| Thư mục trên host Shell executor | Có thể còn sau job và được dùng lại | Git checkout và cleanup có xóa file không thuộc repository không? |
| Kubernetes `emptyDir` | Tồn tại trong vòng đời pod | Pod có bị xóa sau job và có còn bản sao ở nơi khác không? |
| Kubernetes PersistentVolumeClaim | Có thể tồn tại lâu hơn pod | Chính sách lưu trữ, quyền truy cập và reclaim policy là gì? |
| Cache của GitLab CI/CD | Theo backend, key và chính sách cache | Cache được chia sẻ ở phạm vi nào và có thể bị thay mới khi nào? |
| Artifact | Được GitLab lưu theo cấu hình và thời hạn | Job hoặc người dùng nào có quyền tải và thời điểm hết hạn? |

Các vòng đời trên là những mẫu thường gặp; cấu hình cụ thể của Runner và backend lưu trữ quyết định hành vi thực tế. Không nên suy luận rằng mọi dữ liệu đều biến mất chỉ vì job đã hoàn tất.

~~~mermaid
flowchart TB
    J["Job chạy"] --> W["Workspace / CI_PROJECT_DIR"]
    J --> T["File tạm"]
    J --> V["Volume được mount"]
    W --> C["Cleanup hoặc tái sử dụng"]
    T --> D["Xóa khi job kết thúc"]
    V --> P["Có thể tồn tại sau container / pod"]
    J --> A["Artifact / Cache"]
    A --> S["Lưu theo chính sách riêng"]
~~~

Sơ đồ cho thấy workspace, file tạm, volume, artifact và cache có vòng đời khác nhau. Khi thiết kế pipeline, cần xác định rõ dữ liệu nào được giữ lại và nơi nào chịu trách nhiệm xóa dữ liệu.

## Workspace theo từng executor

### Shell executor

Với Shell executor, script chạy trực tiếp trên máy host của Runner dưới tài khoản hệ điều hành mà Runner sử dụng. Workspace thường nằm trong thư mục builds của Runner. Host được dùng lâu dài nên file ngoài repository, dữ liệu tạm, công cụ đã cài và các thư mục được mount có thể tồn tại qua nhiều job.

GitLab Runner quản lý checkout theo chiến lược Git. Với chiến lược `fetch`, working copy cục bộ có thể được tái sử dụng để cập nhật repository. Runner thực hiện thao tác cleanup theo cấu hình `GIT_CLEAN_FLAGS`. Mặc định thông thường là `-ffdx`, loại bỏ file và thư mục chưa được Git theo dõi cùng các file bị bỏ qua trong working tree. Tuy nhiên, cleanup này không xóa mọi dữ liệu ở ngoài workspace hoặc mọi thư mục được mount riêng.

Shell executor có rủi ro nhiễm chéo cao hơn nếu nhiều workload không cùng mức độ tin cậy dùng chung tài khoản hoặc host. Một script có thể ghi file vào `/tmp`, thư mục home, cache công cụ hoặc vị trí ngoài repository. Những file đó không nhất thiết được dọn bởi Git cleanup.

### Docker executor

Với Docker executor, job chạy trong container. Container có writable layer riêng; khi container bị xóa, dữ liệu chỉ nằm trong layer này thường không còn. Nhưng các volume và bind mount được gắn vào container có vòng đời riêng.

Ví dụ:

- Một thư mục được ghi trong `/tmp` bên trong container thường thuộc writable layer của container.
- Một thư mục tại `/cache` có thể được gắn vào volume do Runner quản lý hoặc một đường dẫn host được cấu hình.
- Một bind mount như `/srv/runner-cache:/cache` trỏ đến dữ liệu trên host; xóa container không xóa thư mục nguồn trên host.

Vì vậy, cần đọc cấu hình volume của Docker executor và biết đường dẫn nào thực sự được lưu ngoài container. Không gắn cùng một thư mục workspace có thể ghi cho các job không tin cậy hoặc các project không cùng mức độ bảo vệ.

Ví dụ minh họa bind mount trong cấu hình Runner:

~~~toml
[runners.docker]
  volumes = ["/srv/gitlab-runner/cache:/cache:rw"]
~~~

Trong ví dụ, `/cache` trong container trỏ đến thư mục `/srv/gitlab-runner/cache` trên host. Dữ liệu tại host path có thể còn sau khi container bị xóa. Quản trị viên cần quyết định cách phân vùng theo project, quyền đọc/ghi và lịch dọn dữ liệu. Không dùng một thư mục chung để chứa secrets hoặc dữ liệu build riêng tư của nhiều project.

### Kubernetes executor

Kubernetes executor thường tạo pod cho mỗi job. Pod có thể chứa container build và các container service. Khi pod bị xóa, filesystem tạm của container và volume `emptyDir` gắn với pod thường kết thúc theo vòng đời pod.

Các loại volume cần phân biệt:

- `emptyDir`: vùng tạm được tạo khi pod được gán vào node và tồn tại trong vòng đời pod. Khi pod bị xóa khỏi node, dữ liệu `emptyDir` cũng bị xóa.
- `persistentVolumeClaim`: yêu cầu lưu trữ bền vững được gắn vào pod. Dữ liệu có thể tồn tại sau khi pod bị xóa, tùy PersistentVolume và reclaim policy.
- `hostPath`: đường dẫn trên filesystem của node được mount vào pod. Dữ liệu có thể tồn tại sau pod và được pod khác trên cùng node truy cập nếu quyền và cấu hình cho phép.

Pod mới không có nghĩa mọi dữ liệu đều mới. Image cache ở node, PVC hoặc hostPath có thể tồn tại qua nhiều job. Cần kiểm tra cấu hình Runner Kubernetes executor, quyền của service account, quyền volume và chính sách của cluster.

## Git strategy và cleanup workspace

GitLab Runner cung cấp biến `GIT_STRATEGY` để điều khiển cách lấy mã nguồn. Lựa chọn này ảnh hưởng đến việc working copy có được tái sử dụng hay tạo mới.

| Giá trị | Hành vi khái quát | Trường hợp sử dụng |
|---|---|---|
| `clone` | Xóa working copy hiện có rồi clone repository mới | Muốn checkout mới, giảm phụ thuộc trạng thái Git cũ |
| `fetch` | Tái sử dụng working copy nếu có, fetch cập nhật và checkout commit cần thiết | Tăng tốc trên Runner có workspace cục bộ ổn định |
| `none` | Bỏ qua thao tác Git; working copy cục bộ có thể được giữ lại nếu tồn tại | Job không cần checkout mới và tự quản lý nguồn đầu vào |
| `empty` | Tạo build directory rỗng trước job, không checkout repository | Job tự tải đầu vào hoặc chỉ chạy công việc không cần source checkout |

Ví dụ buộc job tạo working copy mới:

~~~yaml
fresh_checkout:
  stage: test
  variables:
    GIT_STRATEGY: clone
  script:
    - ./scripts/test.sh
~~~

`clone` có thể tốn thời gian và băng thông hơn `fetch`, nhưng giúp tránh dùng working copy Git cũ. Nó không tự xóa dữ liệu trong bind mount, Docker volume, thư mục `/tmp` trên host hoặc cache bên ngoài build directory.

### GIT_CLEAN_FLAGS

Với chiến lược `fetch`, Runner thường chạy `git clean` để dọn file không được Git theo dõi. `GIT_CLEAN_FLAGS` điều khiển các tham số của lệnh đó. Giá trị mặc định thông thường là `-ffdx`; cấu hình `none` bỏ qua bước `git clean`.

Ví dụ:

~~~yaml
test:
  stage: test
  variables:
    GIT_STRATEGY: fetch
    GIT_CLEAN_FLAGS: "-ffdx"
  script:
    - ./scripts/test.sh
~~~

Không nên đặt `GIT_CLEAN_FLAGS: none` chỉ để giữ file build cũ nếu pipeline cần kết quả tái lập. File không được Git theo dõi có thể làm job dùng nhầm kết quả từ lần trước. Nếu cần giữ dữ liệu, hãy chuyển nó sang cache hoặc artifact với key, đường dẫn và thời hạn rõ ràng.

Git cleanup chỉ tác động working tree Git trong phạm vi Runner thực hiện. Nó không phải công cụ tổng quát để dọn volume, thư mục host, cache backend hay artifact.

## Phân biệt workspace, cache và artifact

Ba cơ chế này thường bị nhầm vì đều có thể chứa file do job tạo ra:

| Cơ chế | Mục đích | Vòng đời và phạm vi |
|---|---|---|
| Workspace | Nơi job checkout source và thực hiện lệnh | Phụ thuộc executor, Git strategy và cleanup; có thể được tái sử dụng cục bộ |
| Cache | Tăng tốc bằng cách tái sử dụng dữ liệu có thể tạo lại, như dependency | Phụ thuộc cache key, policy và backend; có thể dùng giữa job hoặc pipeline |
| Artifact | Chuyển giao hoặc lưu đầu ra của một job, như gói build và báo cáo | GitLab lưu theo cấu hình, thời hạn và quyền truy cập; job sau có thể tải artifact |

Ví dụ cache dependency và artifact gói build:

~~~yaml
build:
  stage: build
  image: node:22
  cache:
    key: "npm-$CI_COMMIT_REF_SLUG"
    paths:
      - .npm/
  script:
    - npm ci --cache .npm
    - npm run build
  artifacts:
    paths:
      - dist/
    expire_in: 1 week
~~~

Trong ví dụ, `.npm/` là cache để giảm thời gian tải dependency ở những lần chạy sau. Thư mục `dist/` là artifact đầu ra của lần build này. Nếu cache mất, job vẫn phải có khả năng tải lại dependency; artifact mới là kết quả cần được chuyển tiếp hoặc tải xuống.

Không lưu credentials, file `.env` hoặc dữ liệu nhạy cảm trong cache. Artifact cũng cần được rà soát trước khi lưu vì có thể được tải bởi người có quyền truy cập pipeline.

## Dữ liệu tồn dư gây ra vấn đề gì?

### Build không tái lập

Một file cũ trong workspace có thể khiến build bỏ qua bước tạo lại, dùng nhầm output hoặc vượt qua kiểm thử bằng dữ liệu lỗi thời. Kết quả pipeline khi đó phụ thuộc vào job đã chạy trước trên cùng Runner.

### Nhiễm chéo giữa project hoặc job

Nếu hai project dùng chung bind mount hoặc thư mục host, job này có thể đọc hoặc ghi dữ liệu của job kia. Điều này có thể làm sai kết quả, tiết lộ mã nguồn hoặc tạo cơ hội đầu độc dependency và artifact.

### Secrets còn sót

Token, file cấu hình, khóa ký hoặc credential được ghi vào workspace hay volume có thể còn sau job. Nếu job sau chạy với tài khoản hoặc mount có quyền đọc, dữ liệu bí mật có thể bị lộ.

### Dữ liệu tạm chiếm dung lượng

Build output, cache cũ, container, volume và log có thể tích lũy, làm đầy ổ đĩa hoặc tăng chi phí lưu trữ. Hệ quả có thể là job thất bại do thiếu dung lượng hoặc Runner không thể tạo môi trường mới.

### Đầu độc cache

Job không tin cậy có thể sửa dữ liệu trong cache dùng chung. Job khác sau đó tải lại cache đã bị thay đổi và sử dụng dependency hoặc output không mong muốn. Cần giới hạn cache key, phạm vi chia sẻ và quyền ghi; không chia sẻ cache ghi được giữa workload có mức độ tin cậy khác nhau.

## Thiết kế cleanup an toàn

### Chỉ tạo file tạm trong thư mục riêng của job

Tạo một thư mục tạm có tên riêng cho job, đặt quyền truy cập hạn chế và xóa nó khi script kết thúc:

~~~yaml
temporary_work:
  stage: build
  script:
    - |
      set -eu
      umask 077
      job_tmp="$(mktemp -d "$CI_PROJECT_DIR/.ci-tmp-$CI_JOB_ID.XXXXXX")"
      trap 'rm -rf "$job_tmp"' EXIT
      ./scripts/build.sh --temp-dir "$job_tmp"
~~~

`umask 077` giới hạn quyền mặc định của file mới. `mktemp` tạo thư mục riêng, tránh dùng một tên cố định có thể đụng với job khác. `trap` xóa thư mục khi shell kết thúc bình thường. Nếu host bị mất điện, tiến trình bị kill cưỡng bức hoặc Runner gặp sự cố, trap có thể không chạy; vì vậy vẫn cần chính sách cleanup ở cấp Runner hoặc hạ tầng.

Không dùng lệnh xóa với đường dẫn chưa được kiểm tra. Không xóa trực tiếp `$CI_PROJECT_DIR` hoặc thư mục gốc của volume. Chỉ xóa thư mục con mà job đã tạo và xác định rõ.

### Dọn file chứa credentials

Ưu tiên dùng CI/CD variables hoặc secret manager để cấp credentials vào job. Nếu công cụ yêu cầu file tạm, tạo file với quyền hạn chế, không in nội dung và xóa sau khi dùng. Không sao chép file bí mật vào thư mục artifact hoặc cache.

Không xem `after_script` là cơ chế duy nhất bảo đảm dọn sạch. `after_script` hữu ích để thực hiện cleanup bổ sung khi job kết thúc theo luồng Runner hỗ trợ, nhưng sự cố host, container hoặc Runner có thể ngăn bước này chạy. Với dữ liệu nhạy cảm, cần giảm thời gian tồn tại, giới hạn quyền truy cập và dùng môi trường có vòng đời ngắn khi phù hợp.

### Cleanup ở cấp Runner và hạ tầng

Quản trị viên cần có chính sách riêng cho:

- Thư mục builds trên Shell executor.
- Docker container, volume và image không còn sử dụng.
- Bind mount và thư mục cache trên host.
- Kubernetes pod, `emptyDir`, PVC và `hostPath`.
- Cache backend và artifact theo thời hạn lưu giữ.

Không xóa volume chỉ dựa vào tên hoặc tuổi nếu chưa xác định job/project nào đang dùng. Cần gắn nhãn hoặc phân vùng dữ liệu để có thể thu hồi an toàn. Việc dọn dẹp cần phối hợp với concurrency để tránh xóa dữ liệu của job đang chạy.

## Chia sẻ volume giữa các job: khi nào nên và không nên?

Chia sẻ volume có thể tăng tốc khi nhiều job cần cùng một dữ liệu lớn hoặc công cụ được cài sẵn. Tuy nhiên, volume dùng chung cũng tạo ra phụ thuộc ẩn giữa các job.

Chỉ nên chia sẻ khi:

- Dữ liệu có thể tái tạo hoặc có quy trình xác thực tính toàn vẹn.
- Các job có cùng mức độ tin cậy và quyền truy cập phù hợp.
- Có cơ chế khóa hoặc phân vùng để tránh ghi đồng thời gây hỏng dữ liệu.
- Có chính sách hết hạn và cleanup rõ ràng.
- Nội dung không chứa secrets hoặc dữ liệu riêng tư không cần thiết.

Tránh chia sẻ volume ghi được giữa:

- Project nội bộ và project nhận mã nguồn từ bên ngoài.
- Pipeline merge request không tin cậy và pipeline triển khai production.
- Các job có quyền hoặc phạm vi dữ liệu khác nhau.
- Nhiều job ghi cùng một thư mục mà không có cơ chế đồng bộ.

Nếu cần truyền dữ liệu giữa các job trong cùng pipeline, ưu tiên artifact và `needs`/dependency phù hợp. Nếu cần tái sử dụng dependency, dùng cache có key và policy rõ ràng. Volume nên dành cho nhu cầu lưu trữ ở cấp executor hoặc hạ tầng mà các cơ chế CI/CD tiêu chuẩn không đáp ứng.

## Ví dụ kiểm tra dữ liệu còn sót

Một job chẩn đoán có thể ghi nhận những thư mục đầu ra dự kiến và kiểm tra file cũ trong workspace. Không nên in toàn bộ nội dung file hoặc biến môi trường:

~~~yaml
workspace_check:
  stage: test
  script:
    - |
      printf 'job=%s project_dir=%s\n' "$CI_JOB_ID" "$CI_PROJECT_DIR"
      if [ -e "$CI_PROJECT_DIR/dist" ]; then
        printf 'warning=existing_build_output path=dist\n'
      else
        printf 'info=no_existing_build_output\n'
      fi
      find "$CI_PROJECT_DIR" -maxdepth 2 -type f -name '*.tmp' -print
~~~

Đây là bước chẩn đoán đơn giản, không thay thế cleanup. Với pipeline thực tế, cần tránh in đường dẫn hoặc tên file có thể chứa dữ liệu nhạy cảm và giới hạn phạm vi tìm kiếm để không tạo log quá lớn.

## Quy trình thiết kế vòng đời dữ liệu

Khi thêm một job hoặc cấu hình Runner, hãy trả lời các câu hỏi theo thứ tự:

1. **Job tạo ra dữ liệu gì?** Phân loại source checkout, file tạm, dependency, output, báo cáo và credentials.
2. **Dữ liệu cần tồn tại bao lâu?** Chỉ trong job, giữa các job trong cùng pipeline hay qua nhiều pipeline?
3. **Nó được lưu ở đâu?** Workspace, writable layer, Docker volume, bind mount, `emptyDir`, PVC, `hostPath`, cache hay artifact?
4. **Ai có thể truy cập?** Job khác, project khác, Runner khác hoặc người dùng tải artifact có thể đọc/ghi không?
5. **Cơ chế xóa là gì?** Git cleanup, xóa container/pod, cleanup script, chính sách volume hay thời hạn artifact?
6. **Điều gì xảy ra khi job bị hủy?** Kiểm tra timeout, Runner crash và host restart có để lại dữ liệu không?
7. **Có cần chia sẻ không?** Nếu chỉ cần chuyển output, dùng artifact; nếu cần tăng tốc dependency, dùng cache; nếu chia sẻ volume, giới hạn phạm vi và quyền.
8. **Làm sao xác minh?** Chạy thử hai lần liên tiếp, kiểm tra job thứ hai không dùng file cũ ngoài dự kiến và xác nhận dữ liệu nhạy cảm đã được dọn.

## Ghi nhớ

- Workspace là nơi job làm việc; `CI_PROJECT_DIR` cho biết thư mục dự án trong môi trường thực thi.
- Volume có thể tồn tại lâu hơn container hoặc pod. Bind mount, Docker volume, PVC và `hostPath` cần chính sách vòng đời riêng.
- Shell executor có thể giữ file trên host; Docker container bị xóa không đồng nghĩa volume được gắn vào cũng bị xóa; Kubernetes `emptyDir` thường gắn với vòng đời pod.
- `GIT_STRATEGY` quyết định cách checkout; `GIT_CLEAN_FLAGS` điều khiển cleanup working tree và không dọn mọi volume hoặc thư mục host.
- Workspace, cache và artifact có mục đích và vòng đời khác nhau.
- Không lưu secrets trong workspace dùng chung, cache hoặc artifact; giới hạn quyền và thời gian tồn tại của file nhạy cảm.
- Dùng thư mục tạm riêng, cleanup có kiểm soát và chính sách thu hồi ở cấp Runner/hạ tầng.
- Thử nhiều lần chạy liên tiếp để phát hiện dữ liệu tồn dư và phụ thuộc ẩn giữa các job.

## Câu hỏi tự kiểm tra

1. Vì sao xóa Docker container không nhất thiết xóa dữ liệu trong volume được mount vào container?
2. `GIT_STRATEGY: fetch` và `GIT_STRATEGY: clone` khác nhau như thế nào về working copy?
3. `GIT_CLEAN_FLAGS` có thể dọn file trong bind mount hoặc PVC không? Giải thích.
4. Khi nào nên dùng artifact, khi nào nên dùng cache, và khi nào mới cần chia sẻ volume?
5. Một job ghi file chứa token vào thư mục dùng chung trên host. Những rủi ro nào có thể ảnh hưởng đến job sau và cần thiết kế cleanup ra sao?

