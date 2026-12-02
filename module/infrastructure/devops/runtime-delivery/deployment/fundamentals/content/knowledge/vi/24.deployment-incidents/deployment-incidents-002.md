# Gói không tải được hoặc môi trường thiếu thành phần chạy

Một lần triển khai có thể thất bại trước khi ứng dụng khởi động vì node không tải được image/package, registry từ chối xác thực, kết nối bị timeout hoặc artifact không tồn tại. Một tình huống khác là package đã tải và container đã chạy nhưng process thoát ngay vì thiếu runtime, thư viện hệ thống, certificate, cấu hình hoặc quyền truy cập cần thiết.

Hai nhóm lỗi này thường xuất hiện gần nhau trong pipeline nhưng cần được chẩn đoán riêng. Lỗi tải package xảy ra ở giai đoạn phân giải, xác thực, truyền tải hoặc giải nén artifact. Lỗi thiếu thành phần chạy xảy ra khi runtime khởi tạo process hoặc ứng dụng nạp dependency. Nếu chỉ restart Pod hoặc chạy lại pipeline mà không xác định giai đoạn thất bại, sự cố có thể lặp lại và làm tăng thời gian phục hồi.

Trong **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, xử lý sự cố triển khai cần bắt đầu từ bằng chứng: xác định thành phần nào thất bại, node hoặc môi trường nào bị ảnh hưởng, artifact identity nào đang được yêu cầu và lỗi xuất hiện ở bước nào. Sau đó kiểm tra lần lượt registry, network, authentication, artifact/platform compatibility và runtime prerequisites. Khắc phục cần có phạm vi rõ, có thể xác minh và có đường rollback.

## 1. Nhận diện đúng giai đoạn thất bại

Thông báo lỗi ban đầu thường cho biết sự cố nằm ở đâu trong vòng đời triển khai. Một Pod không Ready không đồng nghĩa image không tải được; một container restart liên tục cũng không nhất thiết do registry.

Có thể chia vòng đời thành các giai đoạn:

1. **Resolve:** hệ thống đọc package reference, tag, digest hoặc version.
2. **Authenticate:** runtime lấy credential và xác thực với registry/repository.
3. **Connect:** node kết nối đến registry, proxy hoặc package repository.
4. **Download:** các layer hoặc package được truyền về.
5. **Verify:** digest, signature, checksum hoặc metadata được kiểm tra.
6. **Unpack:** artifact được giải nén vào storage của runtime.
7. **Create:** runtime tạo container/process và gắn filesystem, network, mount.
8. **Start:** entrypoint hoặc executable được gọi.
9. **Initialize:** runtime, library và cấu hình được nạp.
10. **Ready:** health/readiness condition đạt và workload có thể nhận traffic.

Một lỗi ở bước trước có thể khiến bước sau không bao giờ bắt đầu. Cần xác định bước cuối cùng đã thành công trước khi thay đổi cấu hình.

### Triệu chứng thường gặp

| Triệu chứng | Giai đoạn có khả năng liên quan | Bằng chứng cần xem |
|---|---|---|
| ImagePullBackOff | Resolve, auth, connect hoặc download | Pod events, registry response, node network |
| ErrImagePull | Pull image thất bại | Thông báo chi tiết từ kubelet/runtime |
| NotFound / manifest unknown | Resolve hoặc registry | Repository, tag, digest, retention |
| Unauthorized / denied | Authentication/authorization | Identity, token scope, repository permission |
| TLS handshake error | Kết nối bảo mật | CA trust, certificate, proxy, system clock |
| i/o timeout / connection refused | Network | DNS, egress, firewall, proxy, registry health |
| no space left on device | Download/unpack/storage | Node disk, image filesystem, inode |
| exec format error | Start/platform | CPU architecture, binary format, entrypoint |
| shared library not found | Initialize | Dynamic libraries và runtime image |
| runtime version unsupported | Initialize | Runtime version, package metadata |
| CrashLoopBackOff | Start hoặc initialize | Container logs, exit code, previous logs |
| CreateContainerConfigError | Create | Secret, ConfigMap, volume, security context |
| Running nhưng NotReady | Ready | Readiness probe, dependency và startup state |

Các trạng thái như ImagePullBackOff hoặc CrashLoopBackOff là kết quả tổng hợp của nhiều lần thử. Cần đọc event và log gốc để biết nguyên nhân cụ thể.

## 2. Ổn định sự cố và giữ bằng chứng

Khi deployment đang ảnh hưởng production, ưu tiên đầu tiên là giới hạn tác động. Không nên đồng thời thay image, secret, node, network policy và runtime config vì sẽ làm mất khả năng xác định nguyên nhân.

Quy trình ban đầu:

1. Xác định service, environment, release ID và thời điểm bắt đầu lỗi.
2. Xác định số replica, node, region và cohort bị ảnh hưởng.
3. Tạm dừng rollout hoặc promotion nếu lỗi đang lan rộng.
4. Giữ phiên bản ổn định đang phục vụ traffic nếu còn khả năng.
5. Thu thập event, log, status, image reference và node condition.
6. Ghi lại digest/package version và cấu hình đã được áp dụng.
7. Phân loại lỗi tải artifact hay lỗi runtime sau khi artifact đã được tải.
8. Chỉ thay đổi một yếu tố có giả thuyết rõ, rồi xác minh kết quả.

Không xóa Pod, node hoặc cache ngay từ đầu nếu việc đó làm mất bằng chứng. Restart có thể khiến event cũ biến mất hoặc làm thay đổi node được scheduler chọn. Nếu cần restart để phục hồi, hãy thu thập dữ liệu cần thiết trước.

### Xác định phạm vi

Hỏi các câu hỏi sau:

- Chỉ một Pod hay mọi replica đều lỗi?
- Chỉ một node, một subnet hay toàn cluster?
- Chỉ một image/repository hay mọi package?
- Chỉ production hay staging cũng gặp lỗi?
- Chỉ version mới hay cả version cũ?
- Lỗi bắt đầu sau thay đổi image, credential, CA, proxy, node image hay policy nào?
- Các workload khác trên cùng node có tải package được không?

Nếu chỉ một node bị lỗi, ưu tiên kiểm tra node runtime, disk, DNS và egress. Nếu tất cả node cùng lỗi với một repository, xem registry, identity và policy dùng chung.

## 3. Xác minh package identity trước khi kiểm tra network

Package reference phải trỏ đến artifact tồn tại và đúng nội dung. Một chuỗi image hoặc package version sai không thể được khắc phục bằng cách restart.

Với container image, kiểm tra đầy đủ:

- Registry hostname.
- Repository path.
- Tag hoặc digest.
- Image index/platform nếu multi-architecture.
- Quyền truy cập repository.
- Artifact retention và replication.
- Build/publish run tương ứng.

Ví dụ tham chiếu image:

~~~text
registry.example.com/platform/orders-api:2.4.1
registry.example.com/platform/orders-api@sha256:0123456789abcdef...
~~~

Tag dễ đọc nhưng có thể bị ghi đè. Digest định danh nội dung cụ thể và giúp xác nhận runtime tải đúng artifact đã được duyệt.

### Các lỗi identity thường gặp

- Sai hostname hoặc repository path.
- Sai tag do pipeline tạo tên không đúng.
- Digest bị copy thiếu ký tự hoặc thuộc repository khác.
- Artifact đã bị xóa theo retention policy.
- PR cập nhật cấu hình nhưng image chưa được publish.
- Registry mirror chưa đồng bộ digest mới.
- Manifest tham chiếu sai chart/package version.
- Tag tồn tại nhưng không có manifest cho architecture của node.

Không thay tag bằng latest chỉ để làm Pod chạy. Cách đó che mất lỗi identity và khiến lần triển khai sau không tái lập được.

### Kiểm tra artifact từ môi trường có quyền phù hợp

Dùng registry UI, API hoặc CLI đã được cấu hình an toàn để xác nhận repository, tag và digest tồn tại. Không đưa token vào argument hoặc in credential trong log. Kiểm tra cả registry gốc lẫn mirror mà node thực sự truy cập.

Nếu registry trả về digest khác với release record, dừng promotion và xác minh nguồn artifact trước khi tiếp tục.

## 4. Registry và package repository có sẵn sàng không?

Một image có thể tồn tại nhưng node không thể tải vì registry hoặc package repository không sẵn sàng.

Kiểm tra:

- Registry endpoint có hoạt động không.
- API và blob storage có cùng khả năng truy cập không.
- Registry có đang bảo trì hoặc gặp outage không.
- Repository có bị quarantine hoặc policy block không.
- Artifact đã được replicate đến region đích chưa.
- Rate limit hoặc quota có bị vượt không.
- Registry mirror/cache có stale metadata không.
- DNS record có trỏ đúng endpoint không.

### Phân biệt metadata request và layer download

Một số registry trả về metadata thành công nhưng khi runtime tải blob/layer thì kết nối đến object storage hoặc CDN khác. Vì vậy, test được endpoint registry chính không chứng minh mọi download endpoint đều truy cập được.

Kiểm tra log registry, proxy và runtime để biết URL/host nào thất bại. Khi chia sẻ log, loại bỏ query token hoặc signed URL.

### Rate limit và quota

Nếu nhiều node cùng pull một image lớn, registry có thể áp dụng rate limit. Nếu quota storage hoặc bandwidth bị giới hạn, download có thể chậm hoặc thất bại giữa chừng.

Giải pháp có thể gồm:

- Giới hạn pull concurrency.
- Dùng registry mirror/cache gần cluster.
- Pre-pull artifact theo lịch có kiểm soát.
- Giảm kích thước image.
- Tối ưu layer để chia sẻ cache.
- Mở quota hoặc capacity theo quy trình.
- Tránh để mọi node cùng tải lại toàn bộ image sau mỗi release.

Không tăng retry vô hạn khi registry đang throttling. Retry có backoff và jitter giúp tránh tạo thêm tải.

## 5. Kiểm tra DNS, egress, proxy và firewall

Lỗi DNS hoặc network thường biểu hiện dưới dạng timeout, connection refused hoặc không resolve được hostname.

Kiểm tra theo đường đi thực tế từ node:

1. Node có phân giải được registry hostname không?
2. DNS resolver có reachable và trả record đúng không?
3. Route đến IP đích có tồn tại không?
4. Firewall/security group/network policy có cho phép egress không?
5. Proxy có được cấu hình cho container runtime không?
6. Proxy có cho phép registry và blob storage hostname không?
7. TLS inspection có thay certificate chain không?
8. Kết nối có bị reset bởi NAT, load balancer hoặc middlebox không?

### Kiểm tra từ đúng nơi chạy

Một lệnh curl trên laptop thành công không chứng minh node production có thể kết nối. Node có thể nằm ở subnet khác, dùng DNS khác hoặc đi qua proxy riêng.

Chẩn đoán cần chạy từ node, debug environment được phê duyệt hoặc công cụ quản trị có cùng network path. Không đưa secret vào command. Tránh mở egress rộng ra toàn Internet chỉ để kiểm tra; xác định hostname và port cần thiết rồi điều chỉnh theo policy.

### Proxy configuration

Container runtime thường có cấu hình proxy riêng với shell của người vận hành. Thiết lập HTTP_PROXY/HTTPS_PROXY cho terminal không nhất thiết thay đổi proxy của containerd, CRI-O hoặc Docker daemon.

Kiểm tra:

- Proxy service và port.
- NO_PROXY có bao gồm đúng registry nội bộ hoặc cluster endpoint không.
- Proxy có hỗ trợ CONNECT và kích thước response không.
- Proxy có chặn registry redirect hoặc blob host không.
- Runtime đã nhận cấu hình mới sau khi restart theo quy trình chưa.

Không restart runtime hàng loạt chỉ để thử proxy. Xác định node bị ảnh hưởng, thay đổi có kiểm soát và kiểm tra workload khác trên node.

## 6. TLS, certificate và thời gian hệ thống

Registry private thường dùng TLS. Lỗi certificate có thể do CA chưa được cài, certificate hết hạn, hostname mismatch hoặc node có clock sai.

Kiểm tra:

- Certificate chain có đầy đủ không.
- Certificate có còn hạn không.
- Subject Alternative Name có khớp hostname không.
- CA nội bộ có nằm trong trust store của runtime không.
- Proxy có thay certificate không.
- System clock/NTP trên node có chính xác không.
- Runtime có dùng trust store riêng không.

### Không tắt kiểm tra TLS để khắc phục lâu dài

Tắt TLS verification có thể khiến credential và artifact bị lộ hoặc bị thay thế trên đường truyền. Đây không phải biện pháp sửa lỗi hợp lệ cho production.

Nếu thiếu CA, cài CA đúng vào trust store mà runtime sử dụng, kiểm tra fingerprint và certificate chain, rồi xác minh lại. Không dùng insecure registry setting như giải pháp tạm thời kéo dài.

### Certificate rotation

Sau khi registry certificate được rotate, node cũ có thể vẫn dùng CA bundle cũ. Cần xác định thời điểm rotation, node nào đã nhận CA mới và có cần reload/restart thành phần runtime hay không. Thực hiện theo từng nhóm node và kiểm tra tác động.

## 7. Authentication và authorization với registry

Lỗi unauthorized hoặc denied thường liên quan đến credential sai, hết hạn hoặc không có quyền trên repository cụ thể.

Kiểm tra:

- Identity nào đang thực hiện pull: node identity, kubelet credential provider hay imagePullSecret?
- Credential có hết hạn không?
- Token có scope pull/read đúng repository không?
- Repository path có đúng với policy không?
- Secret có nằm trong namespace của Pod không?
- ServiceAccount được Pod sử dụng có gắn imagePullSecrets phù hợp không?
- Credential provider có hoạt động trên node không?
- Token exchange hoặc workload identity trust policy có khớp không?

### Kubernetes imagePullSecrets

ImagePullSecret phải tồn tại trong cùng namespace với Pod và có type/format phù hợp. Có thể kiểm tra metadata mà không in nội dung secret:

~~~bash
kubectl get pod orders-api-7c9f -n production \
  -o jsonpath='{.spec.imagePullSecrets[*].name}'

kubectl get secret registry-credentials -n production \
  -o jsonpath='{.type}'
~~~

Không chạy lệnh in toàn bộ Secret YAML hoặc decode dữ liệu credential ra terminal/log. Nếu cần xác minh secret, kiểm tra tên, type, key presence và quyền truy cập bằng công cụ được phê duyệt mà không hiển thị giá trị.

Pod có thể sử dụng ServiceAccount mặc định hoặc ServiceAccount riêng. Kiểm tra Pod spec và ServiceAccount thực tế, không giả định mọi workload dùng cùng identity.

### Least privilege

Credential pull chỉ cần quyền đọc artifact cần thiết. Không dùng token có quyền push, delete hoặc admin nếu workload chỉ cần pull. Tách credential theo environment/repository để thu hồi một token không làm gián đoạn toàn bộ hệ thống.

## 8. Kiểm tra architecture và platform compatibility

Artifact có thể tồn tại và tải được nhưng không chạy trên node do sai CPU architecture hoặc OS/ABI.

Ví dụ:

- Image chỉ có linux/amd64 nhưng node là linux/arm64.
- Binary được build cho ARM nhưng chạy trên x86_64.
- Executable dùng instruction set không có trên CPU đích.
- Image Windows được schedule lên Linux node hoặc ngược lại.
- Image index thiếu manifest cho platform cần thiết.

### Multi-architecture image

OCI image index có thể tham chiếu nhiều manifest theo platform. Runtime chọn manifest phù hợp với node. Cần kiểm tra image index có platform tương ứng với tất cả node pool được phép chạy workload.

Không giả định cùng tag nghĩa là mọi kiến trúc đều có image hợp lệ. Một tag có thể tồn tại nhưng manifest arm64 bị thiếu.

### Xác minh node và image

Trong Kubernetes, xem node architecture và OS:

~~~bash
kubectl get nodes \
  -L kubernetes.io/arch,kubernetes.io/os
~~~

Kiểm tra image metadata bằng registry tool hoặc công cụ OCI phù hợp. Nếu workload chỉ hỗ trợ một platform, dùng nodeSelector/affinity rõ ràng và bảo đảm node pool tương ứng còn capacity.

### Exec format error

Thông báo exec format error thường gợi ý executable không tương thích với kernel/architecture hoặc định dạng file. Kiểm tra binary format, shebang, line ending và platform trước khi thay runtime config.

Không giải quyết bằng cách ép schedule lên một node bất kỳ. Xác nhận image được build đúng target platform hoặc điều chỉnh scheduling theo hỗ trợ thực tế.

## 9. Disk, inode và image unpack

Node có thể tải được layer nhưng không giải nén được vì hết dung lượng hoặc inode. Một số runtime còn cần dung lượng tạm để lưu compressed layer và extracted filesystem.

Kiểm tra:

- Dung lượng filesystem chứa container images.
- Inode còn lại.
- Image layer cũ không còn dùng.
- Container log và writable layer.
- Ephemeral storage request/limit.
- Node disk pressure condition.
- Runtime snapshotter và storage backend.

Ví dụ kiểm tra node Linux:

~~~bash
df -h
df -i
~~~

Trong Kubernetes, xem node condition và event:

~~~bash
kubectl describe node worker-01
kubectl get events -A --sort-by=.lastTimestamp
~~~

Không xóa thủ công thư mục runtime hoặc snapshotter để giải phóng dung lượng. Dùng cơ chế garbage collection và quy trình bảo trì của container runtime. Xóa nhầm layer đang được tham chiếu có thể làm hỏng container đang chạy.

### Image quá lớn

Image lớn kéo dài pull time và tăng nguy cơ timeout. Giảm kích thước bằng multi-stage build, base image phù hợp, loại build tools khỏi runtime image và giảm file không cần thiết. Không loại bỏ CA, timezone data hoặc runtime library mà ứng dụng thực sự cần.

## 10. Package tải được nhưng container không khởi động

Khi pull và unpack đã thành công, chuyển sang kiểm tra startup. Các dấu hiệu thường thấy:

- Container tạo xong rồi thoát với exit code khác 0.
- CrashLoopBackOff.
- Executable không tồn tại.
- Permission denied.
- Shared library không tìm thấy.
- Runtime version không hỗ trợ ứng dụng.
- Entry point hoặc command sai.
- Config/secret/volume bị thiếu.
- Process không thể bind port hoặc truy cập dependency.

Thu thập logs của lần chạy hiện tại và lần trước:

~~~bash
kubectl logs orders-api-7c9f -n production
kubectl logs orders-api-7c9f -n production --previous
kubectl describe pod orders-api-7c9f -n production
~~~

Không phải container nào cũng tạo được log. Nếu runtime không thể start process, xem Pod events và node runtime logs theo quyền vận hành.

### Phân biệt image pull và application crash

- ImagePullBackOff: container chưa có image để chạy.
- CreateContainerError: runtime không tạo được container.
- CrashLoopBackOff: container đã start nhưng thoát lặp lại.
- Running/NotReady: process còn chạy nhưng readiness condition chưa đạt.

Chẩn đoán sai giai đoạn dẫn đến sửa sai lớp. Ví dụ, đổi readiness probe không khắc phục được lỗi image pull; thay registry credential không khắc phục được thiếu shared library sau khi process đã start.

## 11. Runtime version và dependency của ứng dụng

Mỗi ứng dụng có runtime requirement. Ví dụ:

- Java application cần JRE/JDK version phù hợp.
- Node.js application cần Node runtime tương thích với syntax và native modules.
- Python application cần interpreter version và wheels tương ứng.
- .NET application cần runtime/framework phù hợp với build target.
- PHP/Ruby/Go application có yêu cầu runtime hoặc native dependency riêng.

### Runtime mismatch

Một package có thể được build với version mới hơn runtime có trong image. Ứng dụng sẽ báo lỗi khi khởi động, load assembly/module hoặc thực thi syntax/API không được hỗ trợ.

Kiểm tra:

- Runtime version trong image.
- Build target và runtime target.
- Package lockfile và dependency metadata.
- Native extension đã được build cho đúng runtime ABI chưa.
- Base image có chứa đúng runtime package không.
- Build stage và runtime stage có dùng ABI tương thích không.

Không cài một runtime mới trực tiếp vào container đang chạy để sửa production. Thay đổi cần được đóng gói thành artifact mới, kiểm tra và phát hành qua pipeline.

## 12. Shared library và native dependency

Một số executable phụ thuộc thư viện hệ thống như OpenSSL, libstdc++, ICU, libgcc, zlib hoặc thư viện database client. Build thành công không đảm bảo runtime image có đủ library.

Các lỗi thường gặp:

- cannot open shared object file.
- version GLIBC_x.y not found.
- symbol lookup error.
- library architecture mismatch.
- native module load failed.

### Phân biệt glibc và musl

Một binary build trên môi trường glibc có thể không chạy trên base image dùng musl nếu binary hoặc dependency cần ABI glibc. Các image Alpine thường dùng musl; một số package cần biến thể tương thích riêng.

Cần build trong môi trường tương thích với runtime target, hoặc dùng base image có ABI phù hợp. Không giả định mọi Linux image đều có cùng libc.

### Xác minh dependency

Với binary Linux đáng tin cậy, công cụ như readelf hoặc ldd có thể hỗ trợ kiểm tra dynamic dependency. Chỉ phân tích binary từ nguồn tin cậy; không chạy ldd trên executable không tin cậy vì một số implementation có thể thực thi code trong quá trình kiểm tra.

Đối với Java/Node/Python, kiểm tra native module, shared object và runtime loader theo cách phù hợp với ecosystem.

## 13. OS package và công cụ hệ thống bị thiếu

Một ứng dụng có thể phụ thuộc các thành phần không được đóng gói trong language package:

- CA certificates để gọi HTTPS.
- tzdata để xử lý timezone.
- Shell hoặc command utility mà entrypoint gọi.
- Font hoặc locale data.
- Database client library.
- DNS utility hoặc resolver config.
- User/group và thư mục writable.
- Kernel capability hoặc device interface.

### Minimal base image

Distroless hoặc minimal image giảm attack surface nhưng có thể không chứa shell, package manager, curl hoặc công cụ debug. Điều này không tự động là lỗi; ứng dụng cần được thiết kế để chạy mà không phụ thuộc các tiện ích không có.

Không cài thêm package thủ công trong container production chỉ để chạy một lệnh chẩn đoán. Dùng ephemeral debug container hoặc image chẩn đoán được phê duyệt nếu cần công cụ.

### CA certificates và timezone

Nếu ứng dụng gọi HTTPS và thiếu CA bundle, lỗi có thể xuất hiện dưới dạng certificate verify failed. Nếu thiếu tzdata, timestamp hoặc lịch nghiệp vụ có thể sai. Cần xác định dependency thực sự cần và đưa vào image theo cách có thể tái lập.

## 14. Entrypoint, command, shell và file permissions

Container runtime dùng image metadata và Pod/manifest command để khởi chạy process. Sai entrypoint hoặc command có thể làm container thoát ngay.

Kiểm tra:

- Entrypoint và CMD trong image.
- Command/args được override trong manifest.
- File executable có tồn tại trong filesystem không.
- Shebang có trỏ đến interpreter tồn tại không.
- Script có line ending phù hợp không.
- File có execute permission không.
- User/group chạy process có quyền đọc và thực thi không.
- Working directory có tồn tại không.

Ví dụ, script dùng shebang /bin/bash nhưng base image không có Bash sẽ thất bại ngay khi start. Nếu image chỉ có /bin/sh, script phải tương thích hoặc cần chọn base image phù hợp.

### Non-root execution

Container thường chạy với non-root user để giảm quyền. Nếu ứng dụng cần ghi vào /app/logs hoặc /data nhưng thư mục thuộc root và không writable, process có thể thoát với Permission denied.

Ưu tiên đặt ownership/permission trong image build và dùng securityContext rõ ràng. Không chạy container bằng root như cách sửa mặc định. Nếu cần volume writable, cấu hình quyền và fsGroup theo nền tảng, sau đó kiểm tra quyền thực tế.

## 15. Config, Secret, volume và environment

Một image hợp lệ vẫn có thể không chạy nếu môi trường thiếu cấu hình bắt buộc.

Kiểm tra:

- ConfigMap hoặc config file đã tồn tại trong namespace.
- Secret reference đúng tên/key và workload identity có quyền đọc.
- Environment variable bắt buộc được cấp.
- Volume mount path khớp với application config.
- File permission của mounted volume.
- PVC đã Bound và có thể mount.
- Config version tương thích với artifact.
- Giá trị endpoint/region/database phù hợp environment.

Trong Kubernetes, CreateContainerConfigError có thể chỉ ra Secret hoặc ConfigMap bị thiếu. Mount failure có thể xuất hiện trong Pod events trước khi process khởi động.

Không in giá trị Secret khi chẩn đoán. Chỉ xác minh object tồn tại, key cần thiết có mặt, quyền truy cập và version; nếu cần kiểm tra credential, dùng quy trình xác minh không hiển thị giá trị.

### Config drift giữa môi trường

Nếu staging chạy được nhưng production thiếu runtime component, có thể hai môi trường dùng image hoặc node pool khác nhau. So sánh artifact digest, config revision, runtime class, node OS và identity thay vì chỉ so sánh YAML cấp ứng dụng.

## 16. Kernel, container runtime và node prerequisites

Một số workload cần tính năng kernel hoặc runtime cụ thể:

- cgroup version hoặc controller.
- seccomp profile và Linux capabilities.
- syscall hoặc kernel feature.
- GPU/device plugin.
- FUSE, eBPF hoặc shared memory.
- RuntimeClass hoặc sandbox runtime.
- Architecture và kernel module.

Lỗi có thể xuất hiện khi container start hoặc khi ứng dụng truy cập thiết bị. Kiểm tra node pool, kernel version, container runtime version và policy của cluster.

Không tắt seccomp/AppArmor hoặc cấp privileged chỉ để làm lỗi biến mất. Xác định syscall/capability cần thiết, đánh giá rủi ro và cấp quyền tối thiểu theo policy.

### Node image và runtime upgrade

Một bản cập nhật node OS hoặc container runtime có thể làm thay đổi CA bundle, libc, kernel, storage driver hoặc behavior của runtime. Nếu sự cố bắt đầu sau node image upgrade, so sánh các thành phần đó và kiểm tra node pool theo từng nhóm.

## 17. Công cụ chẩn đoán trong Kubernetes

Một bộ lệnh đọc trạng thái cơ bản:

~~~bash
kubectl get pods -n production -o wide
kubectl describe pod orders-api-7c9f -n production
kubectl get events -n production --sort-by=.lastTimestamp
kubectl get nodes -o wide
kubectl describe node worker-01
~~~

Các lệnh giúp xác định:

- Pod nằm trên node nào.
- Container state và reason.
- Image reference.
- ImagePullSecrets và ServiceAccount.
- Event từ scheduler, kubelet và volume controller.
- Node condition như DiskPressure hoặc MemoryPressure.

Xem logs khi process đã chạy:

~~~bash
kubectl logs orders-api-7c9f -n production
kubectl logs orders-api-7c9f -n production --previous
~~~

Nếu cần kiểm tra container runtime trên node, dùng công cụ và quyền quản trị đã được phê duyệt, ví dụ crictl hoặc journal logs của container runtime. Không chia sẻ output chứa token, private registry URL có credential hoặc dữ liệu nhạy cảm.

### Không thay đổi cluster trong lúc chẩn đoán chỉ đọc

Các lệnh get, describe, logs và events hỗ trợ thu thập bằng chứng. Những thao tác như delete Pod, rollout restart, drain node, prune image cache hoặc sửa Secret có tác động và cần dựa trên giả thuyết đã kiểm chứng cùng quy trình vận hành phù hợp.

## 18. Bảng chẩn đoán theo lỗi phổ biến

| Lỗi | Nguyên nhân thường gặp | Kiểm tra đầu tiên | Hướng khắc phục |
|---|---|---|---|
| manifest unknown | Tag/digest sai hoặc artifact chưa publish | Registry manifest và release record | Sửa package identity, publish đúng artifact |
| repository not found | Sai path hoặc quyền che giấu repository | Repository path và registry policy | Sửa path/permission |
| unauthorized | Token hết hạn hoặc thiếu pull scope | Identity, expiry, repository permission | Cấp credential ngắn hạn đúng scope |
| TLS unknown authority | Thiếu CA hoặc proxy thay certificate | Trust store của node/runtime | Cài CA đúng và xác minh chain |
| DNS lookup failure | Resolver hoặc record lỗi | DNS từ node | Sửa DNS/path theo policy |
| connection timeout | Egress, firewall, proxy hoặc registry outage | Network path và endpoint | Khôi phục kết nối có giới hạn |
| rate limit | Pull burst hoặc quota | Registry response và pull concurrency | Backoff, cache/mirror, quota |
| no space left | Disk/inode hết | Node storage condition | GC theo runtime, mở rộng storage |
| unsupported platform | Thiếu manifest cho architecture | Node arch và image index | Build/publish platform phù hợp |
| exec format error | Binary/entrypoint sai platform | ELF format, shebang, image platform | Build đúng target hoặc sửa entrypoint |
| library not found | Runtime image thiếu shared library | Startup log và dependency list | Bổ sung dependency vào image |
| runtime unsupported | Runtime version không khớp build | Runtime/build target | Dùng runtime tương thích |
| permission denied | User/group hoặc volume mode | Security context và filesystem | Sửa ownership/mode tối thiểu |
| config missing | Secret/ConfigMap/env/volume thiếu | Pod events và config reference | Cấp đúng config, giữ secret an toàn |
| readiness timeout | Dependency/startup chưa đạt | App logs, probe và dependency health | Sửa startup hoặc readiness contract |

Bảng này là điểm bắt đầu. Một lỗi có thể có nhiều nguyên nhân đồng thời; xác nhận bằng event/log và trạng thái thực tế trước khi thay đổi.

## 19. Quy trình khắc phục package pull failure

Một quy trình có thể áp dụng:

1. Ghi lại image reference đầy đủ và release ID.
2. Xác nhận tag/digest tồn tại trong registry.
3. Kiểm tra repository path và registry endpoint.
4. Xác minh identity pull và scope quyền.
5. Kiểm tra Secret/ServiceAccount hoặc credential provider nếu dùng Kubernetes.
6. Kiểm tra DNS, egress, proxy và TLS từ node bị lỗi.
7. Kiểm tra rate limit, registry availability và mirror replication.
8. Kiểm tra disk/inode và runtime storage.
9. Xác minh platform/architecture có manifest phù hợp.
10. Thực hiện một lần thử có kiểm soát sau khi sửa nguyên nhân.
11. Xác minh Pod đã tải đúng digest và tiến đến Ready.
12. Theo dõi các node/replica còn lại trước khi mở rộng rollout.

Nếu chỉ một node bị lỗi, có thể chuyển workload sang node khỏe theo policy sau khi đã thu thập bằng chứng. Không drain node hàng loạt nếu chưa xác định capacity và ảnh hưởng workload khác.

## 20. Quy trình khắc phục thiếu runtime component

Khi artifact đã tải thành công nhưng process không start:

1. Xác định exit code, reason và log lần chạy trước.
2. Xác nhận image digest và architecture.
3. Kiểm tra entrypoint, command, args và working directory.
4. Kiểm tra runtime version và package target.
5. Kiểm tra shared library/native dependency.
6. Kiểm tra OS package như CA bundle, tzdata hoặc shell nếu ứng dụng cần.
7. Kiểm tra user/group, permission và writable path.
8. Kiểm tra Secret, ConfigMap, environment và volume.
9. Kiểm tra kernel/runtime feature và security policy.
10. Tái hiện lỗi bằng cùng artifact trong môi trường tương đương.
11. Tạo image mới với dependency đã khai báo và pin version.
12. Chạy test startup, smoke test và security scan trước khi deploy lại.

Không cài package thủ công trong container đang chạy để coi đó là bản sửa hoàn chỉnh. Thay đổi phải được ghi trong Dockerfile/build manifest hoặc package definition để lần build tiếp theo tái lập được.

## 21. Chọn biện pháp phục hồi và rollback

Không phải lỗi nào cũng cần rollback artifact. Chọn hành động theo nguyên nhân:

- **Sai package reference:** sửa desired state về digest đã được xác minh.
- **Artifact chưa publish:** dừng promotion, hoàn tất build/publish và xác minh supply chain.
- **Credential hết hạn:** cấp credential mới đúng scope, không thay image.
- **Registry/network outage:** pause rollout, giữ workload hiện tại, khôi phục đường tải.
- **Node disk pressure:** xử lý storage theo runtime procedure và capacity plan.
- **Thiếu runtime dependency trong image mới:** rollback về image tương thích hoặc phát hành image sửa lỗi.
- **Thiếu config/secret:** khôi phục cấu hình/identity đúng version, không đưa secret vào log.
- **Platform mismatch:** sửa image build target hoặc scheduling theo platform được hỗ trợ.

### Khi nào rollback?

Rollback phù hợp khi artifact mới gây lỗi và phiên bản trước còn tương thích với schema, message và dữ liệu hiện tại. Nếu lỗi do registry outage, rollback có thể không giúp nếu node cần pull lại image cũ từ cùng registry đang lỗi; cần xác minh image cũ còn cache hoặc registry mirror hoạt động.

Nếu artifact cũ không tương thích với dữ liệu đã thay đổi, ưu tiên forward fix hoặc bridge version theo kế hoạch. Không rollback mù quáng chỉ vì Pod mới chưa Ready.

### Giữ artifact phục hồi sẵn sàng

Registry retention phải giữ digest đang chạy và các digest trong rollback window. Với môi trường quan trọng, có thể cache hoặc replicate artifact đã duyệt đến region đích trước rollout. Kiểm tra khả năng pull artifact cũ trong diễn tập phục hồi, không đợi đến sự cố mới phát hiện đã bị xóa.

## 22. Ví dụ: ImagePullBackOff do thiếu quyền registry

Giả sử orders-api được cập nhật sang digest mới trong production. Pod chuyển sang ImagePullBackOff. Event cho biết registry trả Unauthorized.

Trình tự điều tra:

1. Xác nhận image reference đúng repository và digest từ release record.
2. Kiểm tra registry có artifact đó và repository không bị quarantine.
3. Xác định Pod dùng ServiceAccount nào.
4. Kiểm tra imagePullSecrets được tham chiếu có tồn tại trong namespace.
5. Xác minh credential còn hiệu lực và có pull scope với đúng repository.
6. Kiểm tra token rotation gần thời điểm deploy.
7. Cấp credential mới theo secret manager hoặc credential provider, quyền chỉ đọc.
8. Cập nhật Secret reference theo quy trình, không in giá trị.
9. Tạo lại Pod theo rollout controller và xác minh image pull thành công.
10. Xác minh runtime image identity đúng digest, readiness và smoke test đạt.

Không thay image thành public tag hoặc mở quyền registry toàn cục để né lỗi xác thực. Cần sửa identity và permission tại đúng ranh giới.

## 23. Ví dụ: Container chạy nhưng thiếu shared library

Giả sử image mới của report-worker được tải và container start, nhưng process thoát với lỗi không tìm thấy libssl. Staging chạy được còn production lỗi.

Điều tra:

1. Xác nhận digest ở staging và production có giống nhau không.
2. Xác định production có đang chạy node/platform khác không.
3. Đọc startup log và xác định executable hoặc native module cần library nào.
4. Kiểm tra base image và package manifest của runtime stage.
5. Xác minh library bị thiếu do build stage có package nhưng runtime stage không copy/install.
6. Kiểm tra ABI và phiên bản OpenSSL mà binary yêu cầu.
7. Cập nhật Dockerfile/runtime image để cài đúng package với version được hỗ trợ.
8. Build artifact mới, chạy startup/integration test trên platform tương ứng.
9. Scan và publish artifact, pin digest mới trong cấu hình.
10. Rollout có kiểm soát và xác minh process Ready.

Không copy thư viện ngẫu nhiên từ node production vào container. Cần khai báo dependency trong image build để artifact tái lập và có thể kiểm tra.

## 24. Phòng ngừa: làm cho artifact và runtime tự mô tả

Một image tốt nên có runtime contract rõ ràng:

- CPU architecture và OS platform.
- Runtime/interpreter version.
- System package và shared library requirement.
- Entrypoint, command và working directory.
- User/group và permission cần thiết.
- Port và protocol.
- Environment/config requirement.
- Volume/mount requirement.
- Health/readiness behavior.
- Resource request/limit và kernel feature nếu có.

Có thể lưu metadata và SBOM gắn với digest. SBOM hỗ trợ biết package nào có trong image; provenance giúp truy vết cách artifact được build. Những bằng chứng này giúp xác định dependency thiếu mà không phải suy đoán từ một log ngắn.

### Build một lần, promote cùng digest

Build artifact một lần rồi promote digest đã kiểm tra qua staging và production. Nếu production cần artifact khác, đó là release mới cần test và xác minh lại.

Không build lại image riêng cho mỗi môi trường nếu mục tiêu là đảm bảo cùng một nội dung đã được kiểm tra. Cấu hình runtime theo môi trường nên được inject qua config/secret reference, không đóng gói credential vào image.

### Preflight trước deployment

Pipeline có thể kiểm tra:

- Artifact digest tồn tại.
- Manifest hỗ trợ platform của node pool đích.
- Signature/provenance đạt policy.
- Image pull identity có quyền đọc repository.
- Registry mirror đã replicate.
- Runtime contract và required config được khai báo.
- Image có thể khởi động trong test environment tương đương.
- Image size và startup time nằm trong giới hạn vận hành.

Preflight không loại bỏ mọi sự cố network tại thời điểm deploy nhưng giảm lỗi do cấu hình và artifact có thể phát hiện sớm.

## 25. Kiểm thử runtime compatibility

Một pipeline nên test artifact trong môi trường gần production:

- Chạy đúng digest thay vì build lại từ source.
- Dùng cùng architecture và OS family.
- Chạy với non-root user tương đương.
- Áp dụng security context tương tự.
- Cấp config/secret reference thử nghiệm.
- Kiểm tra mounted path và permission.
- Kiểm tra startup, readiness và graceful shutdown.
- Gọi dependency qua network policy tương đương.
- Chạy smoke/integration test và quan sát logs.

Nếu production có nhiều node pool hoặc platform, cần test từng platform được hỗ trợ. Một image chạy được trên amd64 không chứng minh arm64 hoạt động.

### Kiểm tra dependency trong CI

Có thể thêm các gate:

- Validate Dockerfile/build definition.
- Scan image và SBOM.
- Kiểm tra package/runtime version.
- Xác minh dynamic library.
- Kiểm tra entrypoint tồn tại và executable.
- Test non-root startup.
- Kiểm tra CA trust và timezone nếu cần.
- Test với cấu hình thiếu để xác nhận lỗi rõ ràng.
- Kiểm tra image không chứa secret hoặc build tool không cần thiết.

## 26. Quan sát và cảnh báo cho pull/startup failures

Nên theo dõi metric và event theo service, release, node pool và registry:

- Số Pod ở ImagePullBackOff/ErrImagePull.
- Tỷ lệ pull failure theo registry/repository.
- Thời gian tải image và unpack.
- Registry request error/rate limit.
- Node disk pressure và image filesystem usage.
- Container create/start failure.
- CrashLoopBackOff và restart count.
- Startup duration và readiness latency.
- Runtime dependency errors.
- Số node/platform bị ảnh hưởng.

Cảnh báo nên phân biệt lỗi cục bộ với lỗi diện rộng. Một Pod thử lại trong thời gian ngắn có thể không cần incident lớn; tất cả workload mới không pull được image production cần cảnh báo mức cao.

Gắn release ID và digest vào event/log để nhóm biết thay đổi nào có liên quan. Không dùng label cardinality cao như Pod UID hoặc request ID trong metric aggregation nếu không cần.

## 27. Những lỗi thường gặp khi xử lý sự cố

- **Chỉ restart Pod:** không sửa registry permission, artifact identity hoặc missing dependency.
- **Dùng latest để thử:** che lỗi version và làm kết quả không tái lập.
- **Tắt TLS verification:** mở đường cho tấn công trung gian.
- **Mở quyền registry quá rộng:** sửa nhanh nhưng tạo rủi ro bảo mật.
- **In Secret để debug:** biến sự cố deploy thành sự cố credential leak.
- **Test từ laptop rồi kết luận node network tốt:** bỏ qua khác biệt subnet/proxy/DNS.
- **Xóa runtime cache thủ công:** có thể làm hỏng snapshot đang dùng.
- **Cài package trong container đang chạy:** sửa không bền vững và không có trong artifact.
- **Dùng base image khác tùy tiện:** có thể tạo ABI/runtime mismatch mới.
- **Bỏ qua architecture:** image có tag nhưng không có manifest cho node.
- **Không kiểm tra disk/inode:** layer tải dở hoặc unpack thất bại.
- **Chỉ đọc logs hiện tại:** bỏ qua logs của container lần trước.
- **Rollback image mà không kiểm tra dữ liệu:** phiên bản cũ có thể không tương thích schema mới.
- **Không giữ artifact cũ:** khi cần rollback, digest đã bị registry retention xóa.
- **Sửa nhiều biến cùng lúc:** mất khả năng tìm nguyên nhân gốc.

## 28. Checklist xử lý package không tải được hoặc thiếu runtime component

### Xác định và giữ bằng chứng

- [ ] Ghi release ID, service, environment và thời điểm bắt đầu.
- [ ] Xác định Pod/node/region và phạm vi ảnh hưởng.
- [ ] Phân biệt pull, unpack, create, start, initialize và readiness.
- [ ] Thu thập Pod events, logs hiện tại/previous và node condition.
- [ ] Pause rollout nếu lỗi đang lan rộng.

### Package và registry

- [ ] Repository, tag/digest và release record khớp.
- [ ] Artifact tồn tại và chưa bị retention/quarantine.
- [ ] Registry và mirror sẵn sàng, replication hoàn tất.
- [ ] Identity có pull permission đúng scope.
- [ ] Secret/ServiceAccount/credential provider được tham chiếu đúng.
- [ ] DNS, egress, proxy, firewall và TLS hoạt động từ node.
- [ ] Rate limit, quota và registry capacity được kiểm tra.
- [ ] Node có disk/inode đủ để tải và unpack.

### Platform và runtime

- [ ] Image có manifest cho OS/architecture đích.
- [ ] Runtime version tương thích với build target.
- [ ] Entrypoint, command, shebang và working directory đúng.
- [ ] Shared library/native dependency có mặt và đúng ABI.
- [ ] CA bundle, timezone và OS package cần thiết đã có.
- [ ] User/group và filesystem permission phù hợp.
- [ ] Kernel feature, RuntimeClass và security policy tương thích.
- [ ] Secret, ConfigMap, environment và volume cần thiết đã sẵn sàng.

### Khắc phục và xác minh

- [ ] Mỗi thay đổi có giả thuyết và phạm vi rõ.
- [ ] Không in credential hoặc tắt TLS để né lỗi.
- [ ] Artifact mới được build/test thay vì sửa container đang chạy.
- [ ] Rollback được đánh giá cùng database/message compatibility.
- [ ] Runtime pull đúng digest và workload đạt Ready.
- [ ] Smoke test và business guardrail đạt.
- [ ] Nguyên nhân gốc, biện pháp và phòng ngừa được ghi lại.

## Kết luận

Khi package không tải được, hãy kiểm tra theo thứ tự package identity, registry availability, authentication, network/TLS, platform compatibility và node storage. Khi package đã tải nhưng process không chạy, chuyển sang kiểm tra runtime version, shared library, OS package, entrypoint, permission, config/secret, volume và kernel prerequisites.

Phân biệt đúng giai đoạn thất bại giúp tránh những thao tác không giải quyết nguyên nhân như restart liên tục, dùng tag mutable hoặc cài package thủ công trong container. Giữ bằng chứng, thay đổi có kiểm soát, xác minh digest và runtime readiness, đồng thời giữ artifact phục hồi trong rollback window. Khi runtime contract, dependency, identity và preflight được kiểm tra từ CI, nhiều sự cố có thể được phát hiện trước khi release chạm production.

