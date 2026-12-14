# Đặc quyền của builder và rủi ro Docker-in-Docker

> **Chương:** Bảo mật build · **Bài học:** Đặc quyền của builder và rủi ro Docker-in-Docker  
> **Ngữ cảnh module:** DEVSECOPS_CONTAINER_SECURITY — xây dựng bảo mật container xuyên suốt quá trình build, phân phối và chạy workload; bài này tập trung vào quyền của hệ thống **tạo image**, nơi mã nguồn và lệnh build có thể ảnh hưởng trực tiếp đến máy CI, daemon, cache, registry và bí mật.

## 1. Vì sao quyền của builder là vấn đề bảo mật?

Một pipeline có thể tạo ra image chạy với `USER 10001`, giảm Linux capabilities, bật seccomp và quét lỗ hổng đầy đủ nhưng **quá trình tạo image** vẫn có quyền rất lớn. Nếu job CI được phép điều khiển Docker daemon chạy bằng root hoặc chạy Docker-in-Docker (DinD) với `--privileged`, mã từ repository có thể tác động vượt khỏi phạm vi Dockerfile.

Điểm cần phân biệt:

- **Build-time:** ai có quyền thực thi `RUN`, tạo container tạm, truy cập mạng, cache, thư mục công việc, daemon, registry credential?
- **Runtime:** process trong image đã phát hành chạy dưới UID nào, được cấp capability gì và bị ràng buộc bởi chính sách gì?
- **Host/runner:** tiến trình Docker daemon hoặc BuildKit daemon có quyền gì trên kernel, filesystem, thiết bị và các workload khác?

Chỉ đặt `USER app` trong Dockerfile chủ yếu giới hạn process trong các tầng image tương ứng và khi container chạy. Thao tác này **không tự biến Docker daemon thành daemon phi root**, không sửa quyền của CI runner và không vô hiệu hóa socket Docker mà job có thể truy cập.

**Mục tiêu sau bài học**

1. Mô tả đúng ranh giới quyền giữa runner, job, daemon, builder, build step và registry.
2. Phân biệt Docker-in-Docker, dùng Docker socket của host và builder rootless/remote.
3. Giải thích vì sao `--privileged`, `/var/run/docker.sock` và API daemon mở không kiểm soát tạo ra rủi ro nghiêm trọng.
4. Lựa chọn mô hình build theo mức độ tin cậy của mã, ưu tiên quyền tối thiểu và môi trường cô lập, dùng một lần.
5. Kiểm tra quyền thực tế bằng lệnh quan sát và xây dựng tiêu chí chấp nhận cho CI.

**Điều kiện thực hành:** biết Dockerfile, container, khái niệm CI runner và các lệnh Linux cơ bản. Phần thực hành dùng Linux và yêu cầu quyền đọc thông tin runner; bài build rootless yêu cầu BuildKit rootless đã được quản trị viên thiết lập. Các đoạn cấu hình có ghi rõ khi chỉ là ví dụ cấu trúc.

## 2. Mô hình quyền trong một lần build

Một lần build thường có nhiều chủ thể:

| Chủ thể | Vai trò | Quyền phải đánh giá |
| --- | --- | --- |
| CI control plane | Nhận sự kiện commit/merge request, phân phối job | Ai sửa pipeline và ai cấp secret? |
| CI runner/agent | Nhận việc và khởi động môi trường thực thi | Quyền trên host, nhóm `docker`, mount, khả năng tạo container đặc quyền |
| Job container/process | Checkout mã, chạy `docker` hoặc `buildctl` | Socket/API được truy cập, file chứa token, network egress |
| Docker daemon / BuildKit daemon | Tạo container build, giải quyết filesystem/network và sinh artifact | UID thật, namespaces, Linux capabilities, thiết bị, storage và chính sách sandbox |
| Build steps | Thực thi các lệnh từ Dockerfile hoặc build script | Có thể chạy mã do người gửi PR kiểm soát không? Được phép đọc gì? |
| Registry / cache / artifact store | Nhận image, layer, cache, SBOM và metadata | Quyền đọc/ghi, tag có thể ghi đè, dữ liệu nhạy cảm bị đẩy lên không? |

`docker` CLI chỉ là **client**. Client gọi một Docker daemon. Khi daemon rootful nhận yêu cầu từ socket tin cậy, nó có thể tạo container với các tùy chọn mount, network hoặc privilege mà chính người dùng shell bình thường không thực hiện được. Vì thế, **quyền gọi API daemon** thường quan trọng hơn UID của process chạy CLI.

```mermaid
flowchart TD
    A["Commit / Merge request"] --> B["Pipeline và CI runner"]
    B --> C["Job: docker CLI / buildctl"]
    C --> D{"Điểm kết nối builder"}
    D -->|"Host Docker socket"| E["Docker daemon trên host"]
    D -->|"TCP tới DinD"| F["Docker daemon trong service DinD"]
    D -->|"Socket / API riêng"| G["Builder rootless hoặc builder tách biệt"]
    E --> H["Build steps, cache, image"]
    F --> H
    G --> H
    H --> I["Artifact / Registry"]
```

Sơ đồ thể hiện **luồng quyền**, không phải mặc định rằng mỗi đường đều an toàn. Cùng một Dockerfile có thể có mức rủi ro khác nhau hoàn toàn tùy builder mà CI chọn.

### 2.1. Tại sao mã trong Dockerfile phải được xem là mã thực thi?

Ví dụ:

```dockerfile
FROM alpine:3.21
RUN wget -qO- https://example.invalid/install.sh | sh
```

Lệnh `RUN` chạy trong môi trường build, có thể truy cập mạng và hưởng các quyền mà builder cấp. URL trên chỉ mang tính minh họa, không phải địa chỉ dùng để chạy. Ngoài lệnh `RUN`, trình quản lý gói, script cài đặt, Git hooks hoặc build tool cũng có thể thực thi mã của dependency. Một PR thay Dockerfile, script build hoặc dependency có khả năng thay đổi hành vi thực thi trước khi code được review.

Quy tắc thực tiễn: **nguồn mã chưa tin cậy kéo theo quá trình build chưa tin cậy**, kể cả khi mục đích của job chỉ là “kiểm tra PR”.

## 3. Ba kiến trúc thường bị gọi nhầm là “Docker trong CI”

### 3.1. Dùng Docker daemon của host (Docker-outside-of-Docker, DooD)

Job container được mount Docker socket của runner:

```yaml
# MẪU CẢNH BÁO: không dùng cho job chạy mã chưa tin cậy
volumes:
  - /var/run/docker.sock:/var/run/docker.sock
```

Job không chạy daemon riêng; Docker CLI trong job ra lệnh cho **daemon của host**. Nếu daemon rootful, người có quyền socket có thể yêu cầu tạo container mount đường dẫn host và truy cập tài nguyên host. Cho phép ghi vào `/var/run/docker.sock` gần tương đương trao **quyền quản trị host** cho mã trong job khi daemon rootful và không có cơ chế ủy quyền chặt chẽ.

Hệ quả:

- Một container job chạy dưới UID phi root vẫn nguy hiểm nếu UID ấy truy cập được socket.
- Gắn socket chỉ-đọc (`:ro`) không biến Docker API thành chỉ-đọc: endpoint Unix socket vẫn có thể nhận các yêu cầu điều khiển daemon.
- Gán người dùng vào nhóm `docker` trên host thường đồng nghĩa trao quyền điều khiển daemon rootful.
- Không dùng `chmod 666 /var/run/docker.sock` để “sửa” lỗi permission; thao tác đó mở rộng đối tượng điều khiển daemon.

Nếu kết nối là **rootless Docker socket**, quyền tác động bị giới hạn hơn theo người sở hữu rootless daemon, nhưng người truy cập socket vẫn điều khiển được toàn bộ workload và dữ liệu của daemon đó. Không chia sẻ cùng một rootless daemon giữa các nhóm không tin cậy.

### 3.2. Docker-in-Docker (DinD)

DinD khởi chạy **Docker daemon thứ hai** bên trong một container service; job kết nối tới daemon đó. Trong nhiều cấu hình truyền thống, service DinD cần chế độ `--privileged` để quản lý container lồng nhau, cgroups, storage và mạng.

```yaml
# MẪU KHÔNG AN TOÀN — để nhận diện, không sao chép vào CI sản xuất
image: docker:cli
services:
  - name: docker:dind
    alias: docker
variables:
  DOCKER_HOST: tcp://docker:2375
  DOCKER_TLS_CERTDIR: ""
build:
  script:
    - docker info
    - docker build -t app:demo .
```

Ở ví dụ kiểu GitLab CI này, cấu hình runner nằm ngoài YAML có thể đã bật `privileged = true`; các dòng trên **không tự chứng minh** runner có đặc quyền hay không. `2375` là ví dụ kết nối TCP không TLS trong cấu hình vô hiệu hóa TLS. Tuyến này không nên dùng cho mạng mà đối tượng khác có thể truy cập.

Container `--privileged` thường được cấp gần như toàn bộ Linux capabilities, thêm quyền truy cập thiết bị và nới lỏng các biện pháp bảo vệ như seccomp hoặc chính sách LSM tùy runtime. Do DinD vẫn dùng chung **kernel host**, daemon trong container không tạo ra một ranh giới an toàn giống máy ảo. Kernel, driver, cgroups, filesystem và thiết bị vẫn là các mặt tấn công liên quan tới host.

**Rootless DinD không tự đồng nghĩa với không có đặc quyền:** có hệ thống CI chạy daemon Docker rootless bên trong service nhưng vẫn phải cấp `privileged` cho container service do giới hạn triển khai. Cần kiểm tra **quyền của container bên ngoài** và của daemon bên trong, thay vì chỉ nhìn tên image “rootless”.

### 3.3. Builder riêng, giảm quyền hoặc không cần Docker daemon của host

Ví dụ các lựa chọn kiến trúc:

- **BuildKit rootless:** daemon và worker được khởi chạy dưới tài khoản Linux không phải root, sử dụng user namespace và phương thức filesystem/network tương thích.
- **Podman/Buildah rootless:** quy trình build rootless có thể hoạt động mà không cần cấp socket Docker rootful cho job.
- **Builder từ xa chuyên dụng:** job gửi build context đến daemon trên host/VM riêng có xác thực và quyền hạn được giới hạn.
- **Máy ảo builder dùng một lần:** tạo môi trường riêng cho mỗi job hoặc ranh giới tin cậy, sau đó hủy để hạn chế tồn dư cache, token và persistence.

“Rootless” chỉ mô tả một phần mô hình quyền. Cần xem **host nào chạy builder, ai sở hữu socket, namespace có thực sự hoạt động, dữ liệu nào được mount, cache có dùng chung và code nào được nhận**. Rootless vẫn dùng chung kernel Linux và không loại bỏ mọi khả năng tấn công lỗ hổng kernel.

## 4. Mô hình đe dọa: từ PR đến runner, image và registry

Giả sử một người bên ngoài tạo merge request vào repository. Nếu pipeline chạy nội dung PR bằng runner chung, cho truy cập Docker socket của host hoặc khởi chạy DinD đặc quyền, có các đường rủi ro sau:

| Tài sản cần bảo vệ | Đường tấn công | Tác động có thể xảy ra |
| --- | --- | --- |
| Host CI và các job khác | Điều khiển daemon rootful hoặc khai thác mặt tấn công do đặc quyền cao | Đọc/sửa file host, can thiệp container khác, thoát ranh giới job |
| CI secrets và token | Biến môi trường, file mount, metadata credentials, log hoặc layer | Lộ khóa registry, tài khoản cloud, token deploy |
| Image đầu ra | Chèn lệnh độc hại qua Dockerfile/dependency/build script | Image bị cài backdoor dù quét CVE không phát hiện |
| Cache và artifact | Cache ghi chung, cache export có dữ liệu nhạy cảm | Đầu độc build kế tiếp, rò rỉ dữ liệu, build khó tái lập |
| Registry | Job PR có credential push hoặc ghi đè tag | Thay image hợp lệ, phát hành artifact chưa được phê duyệt |
| Tính sẵn sàng runner | Build tiêu tốn CPU, ổ đĩa, inode, network; nested daemon để lại layer | DoS, hết đĩa, ảnh hưởng workload đồng trú |

Một đường tấn công cụ thể:

1. Attacker sửa script cài dependency được gọi từ `RUN` hoặc lệnh CI.
2. Pipeline MR tự động chạy script trên builder có quyền lớn.
3. Script dò tìm socket Docker, file credential, endpoint metadata hoặc registry token mà môi trường job vô tình cấp.
4. Nếu điều khiển được Docker daemon rootful, attacker có thể yêu cầu daemon tạo workload với mount host; nếu không, vẫn có thể lấy bí mật được cấp và đầu độc artifact hoặc cache.
5. Token hoặc image thu được có thể ảnh hưởng cả quá trình publish/deploy về sau.

Đây là **mô hình khả năng**, không phải khẳng định bất kỳ runner cụ thể nào đã bị chiếm. Khi đánh giá cần chứng minh chính xác quyền thực tế của job.

### 4.1. Các tình huống dễ bị bỏ sót

- **PR từ fork và PR nội bộ:** policy cấp secrets, cache và quyền push có thể khác nhau; phải đo theo sự kiện CI thực tế.
- **Runner đa tenant:** một socket hoặc daemon cache dùng chung tạo ranh giới tin cậy lớn hơn phạm vi một job.
- **Docker CLI ở trong container:** không chứng minh daemon cũng nằm trong container; cần xem `DOCKER_HOST` và context.
- **TLS trên API Docker:** mã hóa và xác thực đường truyền hữu ích, nhưng client đã được cấp quyền đầy đủ vẫn có thể điều khiển daemon. TLS không giải quyết bài toán phân quyền API.
- **Một builder lâu sống:** token, cache, filesystem, network và cấu hình còn tồn tại sau job có thể ảnh hưởng lần build tiếp theo.
- **BuildKit entitlements:** `security.insecure` và `network.host` có thể nới sandbox của bước build nếu daemon cho phép và request yêu cầu; không bật chỉ để vượt lỗi build.

## 5. Lựa chọn kiến trúc theo mức độ tin cậy

| Cách triển khai | Quyền và ranh giới chính | Đánh giá phù hợp |
| --- | --- | --- |
| Job mount `/var/run/docker.sock` của host rootful | Job có thể điều khiển daemon rootful trên runner | Rủi ro cao, đặc biệt với PR không tin cậy và runner dùng chung |
| Service DinD chạy `--privileged` | Daemon lồng nhau nhưng container service có đặc quyền host cao | Rủi ro cao, cần cô lập host bằng VM và giới hạn nguồn mã |
| DinD rootless nhưng service ngoài vẫn đặc quyền | Rootless cho daemon bên trong; quyền container ngoài vẫn phải xét | Không xem là đạt chính sách “không đặc quyền” |
| BuildKit / Podman / Buildah rootless trên host dành riêng | Builder phi root, namespace phù hợp, socket riêng | Có thể phù hợp job có rủi ro vừa; vẫn cần cô lập secrets, network và cache |
| Builder chạy trong VM dùng một lần cho từng nguồn mã/tác vụ | Ranh giới kernel, storage và vòng đời riêng | Ưu tiên khi build mã không tin cậy hoặc có yêu cầu phân tách mạnh |
| Remote builder dùng chung nhiều nhóm | Phụ thuộc xác thực, phân quyền, isolation, cache và vòng đời | Chỉ phù hợp khi có bằng chứng cô lập giữa tenant/job |

Không có một cấu hình an toàn tuyệt đối cho mọi đội ngũ. Cách ra quyết định thực tế:

1. **Xác định ai có thể thay đổi mã sẽ chạy:** contributor bên ngoài, developer nội bộ, maintainer hay hệ thống release.
2. **Ghi rõ tài sản được cấp:** registry write, cloud credentials, source private, SSH key, runner filesystem.
3. **Ưu tiên tách nền tảng build:** job mã chưa tin cậy vào VM/builder dùng một lần; job release chỉ nhận mã và artifact đã được phê duyệt.
4. **Loại bỏ quyền không cần thiết:** không gắn host Docker socket, không bật privileged mặc định, không dùng network host/hostPath nếu không bắt buộc.
5. **Xác minh bằng runtime evidence:** review YAML và cấu hình runner chưa đủ; phải quan sát process UID, socket, Pod securityContext, quyền token và chính sách admission.

## 6. Thiết kế pipeline hai mức tin cậy

Một thiết kế thực tế chia thành hai miền:

```text
Commit / PR chưa tin cậy
    |
    +--> kiểm tra cú pháp, unit test, build thử
         |  runner/VM dùng một lần
         |  không có token push, secret sản xuất, host Docker socket
         |  cache riêng, quyền mạng giới hạn
         +--> kết quả kiểm thử, scan, SBOM thử nghiệm
                   |
          review + bảo vệ nhánh + điều kiện hợp lệ
                   |
Nhánh / commit được tin cậy
    |
    +--> build phát hành trong môi trường riêng
         |  dependencies, Dockerfile, build tool đã kiểm soát
         |  secret build ngắn hạn, chỉ cấp khi cần
         +--> scan, SBOM, provenance, ký/xác thực
                   |
            publish bằng credential phạm vi hẹp
                   |
            triển khai có kiểm soát
```

Các nguyên tắc quan trọng:

- **Không trao registry push hoặc cloud deploy token cho job chạy code PR chưa tin cậy.** Cả script CI lẫn Dockerfile có thể chạy code từ PR.
- **Không tự động “nâng hạng” artifact từ PR thành artifact phát hành.** Nếu dùng artifact đã tạo trong môi trường thiếu tin cậy, phải ràng buộc và xác minh theo commit, nguồn gốc và chính sách release; phương án phổ biến là build lại từ commit đã được chấp nhận.
- **Không dùng chung cache ghi** giữa PR thiếu tin cậy và build phát hành. Nếu dùng cache đọc, đánh giá khả năng cache poisoning và nguồn metadata.
- **Phân tách vai trò build và publish:** builder chỉ cần quyền đọc dependency/base image; job publish được cấp quyền ghi repository đích và token tồn tại ngắn.
- **Ghép bảo mật builder với bảo mật chuỗi cung ứng:** pin digest của base image và build tool, xác thực nguồn dependency, tạo SBOM, quét nội dung, ghi provenance và kiểm tra chữ ký theo chính sách tổ chức.

Ví dụ cấu trúc GitLab CI cho một runner đã được **cấu hình sẵn** với BuildKit rootless và socket riêng cho job:

```yaml
# Minh họa luồng build không publish; thay tag, UID và đường dẫn
# bằng giá trị đã xác minh của runner thật.
stages:
  - build

build_check:
  stage: build
  tags:
    - ephemeral-rootless-builder
  variables:
    BUILDKIT_HOST: "unix:///run/user/1000/buildkit/buildkitd.sock"
  script:
    - test -S /run/user/1000/buildkit/buildkitd.sock
    - buildctl --addr "$BUILDKIT_HOST" debug workers
    - buildctl --addr "$BUILDKIT_HOST" build --frontend dockerfile.v0 --local context=. --local dockerfile=. --output type=oci,dest=image.oci.tar
  artifacts:
    paths:
      - image.oci.tar
    expire_in: 1 day
```

**Giả định bắt buộc:** runner là máy/VM dùng một lần; BuildKit daemon đã chạy dưới UID phi root tương ứng; socket thuộc riêng job hoặc một miền tin cậy duy nhất; chính sách runner không cấp privileged, host Docker socket hay secrets phát hành. Nếu job chạy trong container, cần xác minh cách chuyển socket vào job, quyền của socket, và khả năng truy cập chéo. Tên tag `ephemeral-rootless-builder` không tự đảm bảo những thuộc tính này.

Dùng `--output type=oci` chỉ xuất OCI image layout vào artifact; lệnh này không tự push lên registry. Việc upload artifact cũng phải kiểm soát quyền đọc và thời hạn lưu trữ.

## 7. Giới hạn đặc quyền Linux và Kubernetes cho builder

### 7.1. Các lớp bảo vệ cần xét đồng thời

| Kiểm soát | Tác dụng | Giới hạn cần nhớ |
| --- | --- | --- |
| Chạy daemon/build worker phi root | Giảm đặc quyền Linux nếu builder bị khai thác | Rootless vẫn chia sẻ kernel host |
| User namespaces | Ánh xạ UID 0 trong namespace sang UID không phải root ngoài host | Phải kiểm tra ánh xạ và chính sách kernel; UID trong container chưa phản ánh quyền host |
| Capabilities tối thiểu | Hạn chế các thao tác được phép | `--privileged` có thể phá vỡ mô hình tối thiểu |
| `allowPrivilegeEscalation: false` | Ngăn một số cách tăng quyền qua exec/setuid trong container | Không khắc phục host socket hoặc daemon đã có quyền lớn |
| Seccomp / AppArmor / SELinux | Giảm syscall và hành vi nhạy cảm | Phụ thuộc runtime, kernel, profile và điều kiện tương thích |
| Không mount hostPath nhạy cảm | Tránh làm lộ socket, filesystem hoặc credential host | Cần xem cả volume, mount propagation và thiết bị |
| Network egress hạn chế | Giảm khả năng lấy secret và giao tiếp ngoài ý muốn | Build vẫn có thể cần registry/package mirror |
| CPU, memory, disk quota | Giảm DoS do build hoặc cache | Cần áp dụng ở cgroup, VM và lưu trữ thực tế |

Trong Kubernetes, chính sách Pod Security Admission mức `restricted` có thể giúp chặn nhiều cấu hình đặc quyền, nhưng một số công nghệ build cũ không hoạt động dưới các giới hạn đó. Khi build thất bại, **không tự mở `privileged` hoặc `seccompProfile: Unconfined`** để “cho chạy được”; chuyển sang builder hỗ trợ policy, hoặc dùng VM builder riêng với quyền và vòng đời được kiểm soát.

Ví dụ định hướng securityContext cho một Pod chạy workload phi đặc quyền (không phải manifest khẳng định mọi rootless builder đều chạy được):

```yaml
securityContext:
  runAsNonRoot: true
  runAsUser: 1000
  runAsGroup: 1000
  seccompProfile:
    type: RuntimeDefault
containers:
  - name: build-client
    securityContext:
      privileged: false
      allowPrivilegeEscalation: false
      capabilities:
        drop:
          - ALL
```

Đoạn trên chỉ minh họa **các trường cần kiểm tra**. Một Pod hoàn chỉnh còn cần image, volume, resource policy, service account và cấu hình phù hợp. Chính sách của cluster có thể đòi thêm điều kiện cho volume, quyền ghi và user namespace.

### 7.2. Điều kiện triển khai rootless

BuildKit rootless có thể phụ thuộc vào user namespace, các UID/GID ánh xạ trong `/etc/subuid` và `/etc/subgid`, runtime directory, driver overlay hoặc FUSE tương thích và cấu hình kernel. Không phải distro, runner hay cluster nào cũng hỗ trợ giống nhau.

Lỗi `operation not permitted` khi mount hoặc tạo user namespace **không phải lý do đủ để bật đặc quyền toàn runner**. Cần điều tra bản chất giới hạn và lựa chọn phương án được hỗ trợ: rootless trên VM phù hợp, builder từ xa hoặc pipeline sử dụng image sẵn có. Các chế độ bỏ process sandbox hoặc bật entitlement không an toàn phải xem là thay đổi ranh giới tin cậy, không phải mẹo sửa lỗi vô hại.

## 8. Bí mật build, cache và quyền publish

Builder cần tải dependency private hoặc đẩy image, nhưng cách cấp token quyết định mức lộ lọt.

**Không truyền secret qua `ARG`, `ENV`, `COPY` hoặc hard-code vào Dockerfile.** Giá trị có thể hiện trong image history, layer, log, cache export hoặc metadata tùy cách dùng. Xóa file ở một lệnh `RUN` sau đó không đảm bảo secret biến mất khỏi layer cũ. Đừng đưa toàn bộ thư mục home hoặc `.env` vào build context.

Ví dụ Dockerfile dùng BuildKit secret mount cho cấu hình npm private:

```dockerfile
# syntax=docker/dockerfile:1
FROM node:22-alpine AS deps
WORKDIR /app
COPY package.json package-lock.json ./
RUN --mount=type=secret,id=npmrc,target=/root/.npmrc,required=true \
    npm ci --ignore-scripts

FROM deps AS build
COPY . .
RUN npm run build

FROM deps AS prod-deps
RUN npm prune --omit=dev

FROM node:22-alpine
ENV NODE_ENV=production
WORKDIR /app
RUN addgroup -S app && adduser -S -G app app
COPY --from=build --chown=app:app /app/dist ./dist
COPY --from=prod-deps --chown=app:app /app/node_modules ./node_modules
USER app
CMD ["node", "dist/server.js"]
```

Từ một job được tin cậy, đã chọn đúng builder:

```bash
# File /secure/ci/npmrc được cấp ngắn hạn bởi hệ thống secrets,
# không nằm trong repository hoặc build context.
docker buildx build \
  --secret id=npmrc,src=/secure/ci/npmrc \
  --tag app:local-check \
  --load .
```

Điểm kiểm tra:

- `/root/.npmrc` chỉ được mount vào **lệnh RUN đó** và không nằm trong layer do mount tạo ra. Script có đặc quyền đang chạy trong bước build vẫn có thể **đọc** secret trong thời gian mount; vì vậy chỉ dùng với mã và dependency đã được tin cậy.
- `npm ci --ignore-scripts` giảm script cài đặt dependency nếu ứng dụng cho phép; có dự án cần script native, khi đó phải đánh giá rủi ro và pin dependency.
- Không nên in nội dung `.npmrc` hoặc chạy script debug tiết lộ token; kiểm tra log và image history trước khi phát hành.
- `--load` nhập image vào image store của Docker daemon mà CLI đang kết nối. Nếu mục tiêu là tránh hoàn toàn Docker socket rootful, dùng `buildctl` với rootless BuildKit và output OCI như phần thực hành; **lệnh buildx tự nó không chứng minh rootless**.
- Hai tag `node:22-alpine` và `alpine:3.21` trong bài chỉ phục vụ minh họa. Trong pipeline phát hành, pin phiên bản phù hợp và digest đã xác minh; cập nhật có kiểm soát.
- Bổ sung `.dockerignore` cho `.git`, `.env`, private keys, credential, artifact không cần thiết; kiểm tra không loại nhầm input build.
- Cấp token riêng cho từng hành động: pull dependency, push image, ký artifact, deploy. Không phát hành nhiều quyền bằng một token toàn năng.

Ví dụ thao tác kiểm tra khi nghi có rò rỉ (chỉ dùng giá trị giả hoặc dữ liệu được phép đọc):

```bash
docker history --no-trunc app:local-check
docker image inspect app:local-check
```

Hai lệnh trên có thể phát hiện một số lỗi như `ARG`/`ENV` chứa token, nhưng **không chứng minh hoàn toàn không có bí mật trong filesystem layer, cache hoặc artifact**. Cần xem thêm build context, cache export, SBOM/provenance, log và kết quả quét secret chuyên dụng.

## 9. Thực hành 1: điều tra ai có quyền điều khiển builder

**Mục tiêu:** lập bản đồ luồng quyền cho runner Linux hiện tại bằng thao tác đọc. Chạy trên runner thử nghiệm hoặc môi trường được phép quan sát; không cần thử escape container.

### Bước 1 — Xác định user và Docker endpoint

```bash
id
id -nG
docker context show
docker context inspect
docker info --format '{{json .SecurityOptions}}'
```

Diễn giải:

- Nếu `id -nG` có nhóm `docker` và Docker daemon là rootful, hãy xem quyền đó là đặc quyền cao.
- `docker context inspect` cho biết endpoint client đang sử dụng; có thể là Unix socket, SSH hoặc TCP. `DOCKER_HOST` và các biến liên quan có thể ghi đè hành vi context; kiểm tra chúng theo chính sách không lộ secret.
- `SecurityOptions` có thể chứa thông tin rootless, userns, seccomp; cần đối chiếu với process daemon và host. Không suy luận rootless chỉ từ UID job hoặc Dockerfile.

### Bước 2 — Kiểm tra socket và tiến trình (nếu có quyền trên Linux host)

```bash
stat -c '%A %U:%G %n' /var/run/docker.sock
ps -eo user,pid,args | grep -E '[d]ockerd|[b]uildkitd|[r]ootlesskit'
```

Nếu socket không tồn tại, đó có thể là remote endpoint hoặc builder không dùng Docker. Nếu `stat` trả permission denied, ghi nhận hạn chế quan sát và hỏi người quản trị runner lấy bằng chứng; không đổi mode của socket.

Điều cần ghi vào báo cáo review: **socket thuộc ai, daemon chạy dưới UID nào, daemon nằm ở host/VM nào và job nào có quyền kết nối**.

### Bước 3 — Kiểm tra dấu hiệu DinD, host socket và đặc quyền

Đối với một pipeline cụ thể, đọc cấu hình job/runner thuộc phạm vi được cấp phép; tìm:

- `docker:dind`, `DOCKER_HOST`, cổng `2375`/`2376`, `DOCKER_TLS_CERTDIR`.
- `privileged`, `/var/run/docker.sock`, `hostPath`, `/dev/fuse`, `hostNetwork`, `security.insecure`, `network.host`.
- Secret variables và token push được cấp cho merge request; tag runner dùng chung hay riêng.

Nếu job chạy trong Kubernetes, khi có quyền đọc Pod:

```bash
kubectl -n "$NS" get pod "$POD" -o jsonpath='{range .spec.containers[*]}{.name}{" privileged="}{.securityContext.privileged}{" escalation="}{.securityContext.allowPrivilegeEscalation}{"\n"}{end}'
kubectl -n "$NS" get pod "$POD" -o yaml
```

Trong output Kubernetes, field `privileged` bị lược bỏ thường tương ứng mặc định false, nhưng **không có field không phải là bằng chứng mọi lớp bảo vệ đang bật**. Phải đọc cả volume, securityContext cấp Pod/container, service account, host namespaces và chính sách admission. Nếu có sidecar DinD, xét **cả sidecar**, không chỉ container job.

### Mẫu bảng ghi kết quả

| Câu hỏi | Bằng chứng | Điều kiện chấp nhận |
| --- | --- | --- |
| Code PR chạy ở đâu? | Sự kiện CI, runner ID, loại môi trường | Đường chạy rõ ràng, tách miền tin cậy |
| Daemon thực tế là ai? | Endpoint, owner socket, UID/PID daemon | Không điều khiển daemon rootful host từ PR |
| Service có privileged không? | Cấu hình runner, Pod spec, runtime inspect | Không privileged trên môi trường nhận code chưa tin cậy |
| Job có secret gì? | Policy CI và danh sách quyền, không in giá trị | Không có token publish/deploy ở job PR |
| Cache và registry có tách biệt? | Cache namespace, IAM/token scope | Không có cache ghi chung từ PR vào release |
| Host có dùng lại sau job? | Lifecycle VM/runner, cleanup log | Được hủy hoặc reset tin cậy sau tác vụ |

**Kết quả đạt:** có bằng chứng về endpoint, daemon UID, mức privileged, secret scope và tính cô lập của runner. Nếu một mục chưa kiểm chứng được, đánh dấu “chưa xác minh”, không mặc định “an toàn”.

## 10. Thực hành 2: build image qua BuildKit rootless

Thực hành này **không yêu cầu mount Docker socket rootful** và không yêu cầu DinD. Nó minh họa cách một client gửi build đến daemon BuildKit rootless đã được quản trị viên cấu hình.

### Điều kiện trước khi chạy

- Linux runner hoặc VM riêng, có `buildctl` và BuildKit rootless hoạt động dưới user bình thường.
- User namespaces, filesystem driver và runtime directory đã được thiết lập tương thích với distro.
- Socket BuildKit của user hiện tại tồn tại tại `$XDG_RUNTIME_DIR/buildkit/buildkitd.sock` (đường dẫn có thể khác ở hệ thống thật).
- Không cấp `--privileged`, socket Docker host, `security.insecure` hoặc token phát hành chỉ để hoàn thành bài lab.

Tạo một thư mục thử nghiệm tạm **trên VM lab** với Dockerfile:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21
RUN addgroup -S app && adduser -S -G app app
USER app
CMD ["sh", "-c", "id; echo build-ok"]
```

Đặt Dockerfile trên vào thư mục hiện tại và chạy:

```bash
id -u
test -n "$XDG_RUNTIME_DIR"
test -S "$XDG_RUNTIME_DIR/buildkit/buildkitd.sock"

# Nhận diện daemon: UID thực tế phải là user phi root đã cấu hình.
ps -eo user,pid,args | grep '[b]uildkitd'

# Chứng minh client kết nối đúng socket BuildKit đã chọn.
buildctl --addr "unix://$XDG_RUNTIME_DIR/buildkit/buildkitd.sock" debug workers

# Xuất kết quả dạng OCI archive; không cần quyền push registry.
buildctl --addr "unix://$XDG_RUNTIME_DIR/buildkit/buildkitd.sock" build \
  --frontend dockerfile.v0 \
  --local context=. \
  --local dockerfile=. \
  --output type=oci,dest=image.oci.tar

test -s image.oci.tar
tar -tf image.oci.tar
tar -xOf image.oci.tar index.json
```

**Cách kiểm chứng:**

1. `id -u` là UID phi root; owner và PID của `buildkitd` được kiểm tra trên **host chạy daemon**, không chỉ trong namespace job.
2. `buildctl ... debug workers` kết nối đúng endpoint dự kiến. Kiểm tra không có kết nối ngầm tới `/var/run/docker.sock` và không có daemon rootful được chia sẻ.
3. Lệnh build hoàn thành, `image.oci.tar` có dữ liệu và `index.json` hợp lệ theo định dạng OCI. Đây là bằng chứng tạo được artifact, **không phải chứng minh image đã sạch lỗ hổng**.
4. Review runner/VM xác nhận không dùng privileged, hostPath nhạy cảm, token publish hoặc cache chung với nguồn thiếu tin cậy.
5. Nếu cần kiểm chứng process runtime chạy phi root, có thể tải OCI archive vào một runtime an toàn tại môi trường lab và chạy image để quan sát `id`; giá trị `USER app` trong Dockerfile chỉ phục vụ phần runtime.

Rootless BuildKit **không phải chỉ cần chạy `buildctl` là xong**. Lệnh `buildctl` là client; mức độ an toàn phụ thuộc vào daemon được khởi chạy và giới hạn bởi kernel, user namespaces và runner như thế nào.

### Bảng chẩn đoán lỗi thường gặp

| Triệu chứng | Khả năng cần kiểm tra | Cách xử lý có kiểm soát |
| --- | --- | --- |
| `no such file or directory` ở BuildKit socket | Daemon chưa chạy, sai `XDG_RUNTIME_DIR` hoặc đường dẫn | Xác minh endpoint và tiến trình user, khởi động dịch vụ đúng cấu hình |
| `permission denied` ở socket | Owner/UID khác, socket bị chia sẻ sai | Sửa ownership và kiến trúc socket theo từng job, không chmod công khai |
| `operation not permitted` khi mount | User namespace, seccomp, storage driver hoặc kernel không hỗ trợ | Thu thập log và chuyển sang môi trường rootless hỗ trợ; không tự bật privileged |
| Thiếu quyền mạng hoặc không tải base image | DNS, proxy, registry policy, egress rule | Mở đúng endpoint theo allowlist và credential có phạm vi hẹp |
| Artifact không thể load | Định dạng xuất/khả năng runtime không tương thích | Kiểm tra `--output`, OCI layout, công cụ import |
| Build thành công nhưng vẫn có daemon rootful chung | Cấu hình runner và endpoint chưa được cô lập | Coi lab chưa đạt mục tiêu bảo mật; sửa kiến trúc rồi xác minh lại |

## 11. Các kiểm soát nên tự động hóa tại CI và cluster

**Ở tầng cấu hình:**

- Quét chính sách CI/IaC để phát hiện `privileged: true`, bind mount Docker socket, `hostPath` nhạy cảm, Docker TCP không xác thực, entitlement không an toàn.
- Bật admission/policy phù hợp để chặn Pod đặc quyền, host namespaces, allowPrivilegeEscalation và capability không cần thiết đối với namespace chạy builder; theo dõi ngoại lệ có chủ sở hữu.
- Quản lý runner bằng code, giới hạn người có quyền sửa tag runner, cấu hình executor và secret policy.
- Bắt buộc xác thực và mã hóa cho remote builder; giới hạn bằng network policy/firewall; không công khai Docker API trên mạng mở.

**Ở tầng build artifact:**

- Chỉ dùng nguồn base và dependency có chính sách tin cậy; pin digest và dùng mirror đáng tin nếu thích hợp.
- Kiểm soát build context, không đưa secret vào layer hoặc cache; rà soát image history và kiểm tra secret trước publish.
- Sinh SBOM, quét lỗ hổng và policy image; ký hoặc xác minh provenance nếu hệ thống hỗ trợ.
- Dùng repository/tag riêng cho môi trường thử và phát hành; chỉ cấp quyền push cho job release hợp lệ.

**Ở tầng vận hành:**

- Ghi audit về ai tạo runner, ai cấp privilege, job nào kết nối daemon, image nào được xuất/push và token nào được sử dụng.
- Thu thập log build và daemon an toàn, tự động che secret; log nhạy cảm phải có thời hạn lưu và quyền đọc giới hạn.
- Thiết lập quota CPU/memory/disk và dọn VM/cache theo vòng đời job; hạn chế lưu trữ dữ liệu giữa hai tenant.
- Khi phát hiện job bất thường, cô lập runner, vô hiệu hóa/đổi token liên quan, thu thập bằng chứng theo quy trình, hủy và tái tạo môi trường build; rà soát image đã phát hành và provenance trước khi khôi phục.

## 12. Tình huống đánh giá và quyết định

### Tình huống A — “Container job không chạy root nên an toàn?”

**Thông tin:** Docker CLI trong job chạy với UID 1000 nhưng được mount `/var/run/docker.sock` từ host rootful.

**Đánh giá:** chưa an toàn. Quyền điều khiển daemon rootful thông qua socket có thể vượt xa UID 1000 của CLI. Cần loại mount, chuyển job sang builder riêng được cách ly và kiểm tra ai có quyền trên socket.

### Tình huống B — “DinD bên trong service rootless đã đủ?”

**Thông tin:** image service mang tên rootless nhưng executor của runner bật `privileged = true`.

**Đánh giá:** chưa đáp ứng yêu cầu không đặc quyền. Phải kiểm tra cả quyền của service bên ngoài, các thiết bị/LSM, UID daemon bên trong, khả năng truy cập host và tính cô lập runner. Nếu bắt buộc dùng kiến trúc đó, nên có ranh giới VM riêng và chỉ nhận nguồn mã phù hợp với mức rủi ro được chấp nhận.

### Tình huống C — “Bật TLS cho Docker API ở cổng 2376 là xong?”

**Thông tin:** runner dùng remote Docker daemon rootful và mỗi job đều nhận chứng chỉ client có toàn quyền.

**Đánh giá:** TLS giảm nghe lén và truy cập không có chứng chỉ, nhưng bất kỳ job giữ credential hợp lệ vẫn có quyền điều khiển daemon. Cần xác thực theo job/tenant, giới hạn phạm vi, socket hoặc builder riêng và vòng đời credential ngắn.

### Tình huống D — “PR không có secret nhưng được dùng chung cache ghi với release?”

**Thông tin:** builder rootless, không có token registry trong PR, nhưng PR có thể export cache vào cùng key mà build release import.

**Đánh giá:** vẫn có nguy cơ cache poisoning và ảnh hưởng integrity. Tách namespace/cache write; chỉ import cache theo nguồn tin cậy và xác minh output release.

### Tình huống E — “Dockerfile có `USER app` ở cuối rồi?”

**Thông tin:** các lệnh `RUN` trước `USER app` cài dependency và lấy token từ CI; daemon rootful chạy trên runner chung.

**Đánh giá:** `USER app` giúp runtime image chạy phi root, nhưng không bảo vệ host builder và không ngăn token bị đọc trong bước build. Cần sửa quyền daemon, kiến trúc CI và cách cấp secret; kiểm tra layer, history và cache.

## 13. Checklist hoàn thành bài học

Đánh dấu sau khi có bằng chứng thực tế, không chỉ dựa vào tên công cụ.

- [ ] Vẽ được đường đi của code từ PR tới job, client, daemon, worker, cache và registry.
- [ ] Phân biệt rõ DinD, host Docker socket và builder rootless/remote.
- [ ] Đã xác minh daemon UID, loại socket/API và quyền của các service/sidecar trên runner thực tế.
- [ ] Job nhận mã thiếu tin cậy không có quyền điều khiển Docker daemon rootful host, không dùng privileged và không có secret phát hành.
- [ ] Build và publish được tách theo mức tin cậy; credential push có phạm vi và thời gian tồn tại tối thiểu.
- [ ] Cache và artifact được phân quyền, không để PR ghi đè dữ liệu mà release tin cậy.
- [ ] Secret build sử dụng cơ chế cấp tạm thời; Dockerfile, history, layer, cache và log được kiểm tra.
- [ ] Khi dùng builder rootless, đã chứng minh daemon thực sự phi root và chạy trong môi trường hỗ trợ user namespace; không chỉ nhìn CLI.
- [ ] Có chính sách phát hiện/chặn host socket, privileged, entitlement không an toàn và network API phơi bày.
- [ ] Có khả năng truy vết, cô lập, thay token và tái tạo runner sau sự cố.

## 14. Ghi nhớ

**Đặc quyền quyết định ở ranh giới builder**, không quyết định bởi nhãn “Docker-in-Docker”, tên image “rootless” hoặc `USER` của image được tạo. Với mã chưa tin cậy, không cấp quyền điều khiển Docker daemon rootful của host và không mở `--privileged` như cấu hình mặc định. Hãy chọn builder phi root hoặc máy ảo dùng một lần theo mức rủi ro; phân tách CI build/publish, quản lý secret và cache, sau đó **xác minh bằng thông tin thực tế của runner, daemon và artifact**. Đây là nền tảng để các bước quét lỗ hổng, SBOM, ký image và bảo vệ registry trong chuỗi DevSecOps có ý nghĩa.
