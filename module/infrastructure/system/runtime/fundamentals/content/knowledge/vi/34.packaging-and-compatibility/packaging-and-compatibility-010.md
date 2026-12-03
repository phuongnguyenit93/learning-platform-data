# Tái lập môi trường chạy để kiểm tra lỗi chỉ xuất hiện ở máy đích

> **Chương:** Đóng gói và tương thích
> **Phạm vi:** Runtime của chương trình và phần mềm nói chung, độc lập với ngôn ngữ lập trình. Bài học hướng dẫn thu thập, mô tả và tái tạo các điều kiện thực thi của máy đích để điều tra lỗi không xuất hiện trong môi trường phát triển.

## 1. Vì sao lỗi chỉ xuất hiện trên máy đích?

Một chương trình có thể chạy ổn định trên máy phát triển nhưng lỗi khi được triển khai lên máy khác. Cùng một mã nguồn không có nghĩa là cùng một môi trường thực thi. Máy đích có thể khác về hệ điều hành, kernel, kiến trúc CPU, runtime, thư viện hệ thống, dependency, cấu hình, biến môi trường, tài khoản chạy, quyền truy cập, filesystem, locale, timezone, DNS, chứng chỉ, clock hoặc giới hạn tài nguyên.

Lỗi có thể biểu hiện dưới nhiều dạng:

- Chương trình không khởi động vì thiếu thư viện hoặc sai kiến trúc binary.
- Chỉ một thao tác thất bại vì tài khoản máy đích không có quyền truy cập file hoặc socket.
- Kết quả khác nhau vì locale, timezone, encoding hoặc thứ tự file khác nhau.
- Timeout chỉ xảy ra trên máy đích vì DNS, route, proxy, firewall hoặc latency khác.
- Lỗi chỉ xuất hiện khi chạy lâu vì resource limit, file descriptor, thread, memory hoặc disk khác.
- Chương trình chạy đúng trong terminal nhưng thất bại khi chạy như service vì working directory, environment hoặc identity khác.
- Lỗi chỉ xảy ra sau deploy vì artifact, dependency hoặc cấu hình thực tế không giống thứ đã kiểm thử.

**Tái lập môi trường chạy (runtime environment reproduction)** là quá trình mô tả và dựng lại những điều kiện thực thi có ảnh hưởng đến chương trình để có thể tái hiện lỗi một cách có kiểm soát.

Mục tiêu không nhất thiết là sao chép toàn bộ máy đích từng bit. Mục tiêu là nhận diện và tái tạo các điều kiện liên quan đến lỗi, giữ được bằng chứng về artifact và cấu hình, rồi thu hẹp khác biệt cho tới khi có thể tái hiện ổn định.

Sau bài học, bạn cần có khả năng:

1. Phân biệt tái lập build, tái lập artifact và tái lập môi trường chạy.
2. Liệt kê các chiều môi trường có thể làm thay đổi hành vi chương trình.
3. Thu thập thông tin máy đích an toàn, không làm lộ bí mật.
4. Đóng gói artifact và dependency với định danh có thể xác minh.
5. Tạo môi trường tương đương bằng VM, container hoặc máy thử nghiệm phù hợp.
6. So sánh dev và target theo từng lớp để tìm khác biệt gây lỗi.
7. Tạo bộ chẩn đoán và quy trình tái hiện có thể lặp lại.

## 2. Ba khái niệm cần phân biệt

### 2.1. Reproducible build

Reproducible build là khả năng tạo ra artifact giống nhau từ cùng đầu vào và quy trình build đã xác định. Điều này giúp xác minh binary/package được tạo ra từ source và toolchain nào.

Một build tái lập không bảo đảm artifact chạy giống nhau trên mọi máy. Runtime, OS, driver, cấu hình, quyền và dependency bên ngoài vẫn có thể khác.

### 2.2. Artifact parity

Artifact parity nghĩa là môi trường kiểm thử và máy đích sử dụng cùng artifact đã phát hành, hoặc artifact được chứng minh tương đương. Nếu máy phát triển chạy binary build tại chỗ nhưng production chạy package đã strip, sign, patch hoặc bundle dependency khác, kết quả kiểm thử có thể không phản ánh bản phát hành.

Nên kiểm thử chính artifact sẽ triển khai, được định danh bằng version, build ID hoặc digest.

### 2.3. Environment parity và environment reproduction

Environment parity là mức độ tương đồng giữa môi trường kiểm thử và môi trường đích. Environment reproduction là hành động dựng lại các điều kiện cần thiết để tái hiện hành vi.

Không phải lúc nào cũng cần giống hoàn toàn. Nếu lỗi phụ thuộc vào quyền file, chỉ cần tái tạo identity và permission liên quan; nếu lỗi phụ thuộc kernel hoặc driver, cần môi trường có kernel/driver tương ứng. Phạm vi tái tạo phải dựa trên giả thuyết và bằng chứng.

## 3. Mô hình các lớp của môi trường chạy

Có thể xem môi trường thực thi như tập hợp nhiều lớp liên quan:

~~~mermaid
flowchart TD
    A[Artifact và package] --> B[Runtime và dependency]
    B --> C[OS, kernel, ABI và system libraries]
    C --> D[Identity, permission và filesystem]
    D --> E[Config, environment và secrets]
    E --> F[Network, DNS, clock và locale]
    F --> G[CPU, memory, storage và resource limits]
    G --> H[Ứng dụng và hành vi quan sát được]
    I[VM / container / host platform] --> C
    I --> G
~~~

Các lớp không hoàn toàn độc lập. Ví dụ, container chia sẻ kernel host; VM có kernel guest riêng nhưng vẫn phụ thuộc hypervisor và phần cứng host. Một biến môi trường có thể thay đổi loader search path, proxy hoặc locale, từ đó làm thay đổi dependency hoặc network behavior.

### 3.1. Xác định phạm vi ảnh hưởng

Trước khi dựng môi trường, hãy hỏi lỗi xuất hiện ở bước nào: build, package install, process startup, module loading, request handling, shutdown hay recovery. Bước lỗi thường giúp thu hẹp các lớp cần kiểm tra.

### 3.2. Phân biệt khác biệt cần thiết và khác biệt ngẫu nhiên

Không nên sao chép mọi chi tiết của máy đích một cách máy móc. Hostname, user ID hoặc địa chỉ IP có thể không quan trọng với lỗi; nhưng nếu chương trình dùng chúng trong policy, path, certificate hoặc service discovery thì chúng trở thành một phần của điều kiện tái lập.

## 4. Những chiều môi trường cần kiểm tra

| Chiều | Khác biệt có thể gây lỗi |
|---|---|
| OS và kernel | System call, kernel behavior, permission model, driver |
| CPU architecture | Instruction set, word size, alignment, endianness |
| ABI và loader | Calling convention, symbol, binary format, shared library |
| Runtime | Phiên bản runtime, GC, memory model, feature hoặc policy |
| Dependency | Phiên bản thư viện, transitive dependency, plugin |
| Configuration | File config, default, feature flag, path |
| Environment | Biến môi trường, working directory, startup arguments |
| Identity và permission | User/group, ACL, capability, token, service account |
| Filesystem | Case sensitivity, path separator, mount, symlink, quota |
| Locale và time | Encoding, collation, timezone, clock, daylight saving |
| Network | DNS, proxy, route, firewall, TLS, service discovery |
| Resource limits | CPU, memory, process, thread, handle, file descriptor |
| Device và host | GPU, storage controller, NIC, firmware, hypervisor |
| Operational policy | Service manager, sandbox, security policy, startup order |

Danh sách này là điểm bắt đầu. Chỉ những chiều liên quan mới cần được tái tạo ở mức chi tiết; tuy nhiên cần ghi nhận các chiều đã kiểm tra và lý do loại trừ.

## 5. Thu thập thông tin máy đích

Trước khi thay đổi máy đích, hãy thu thập một snapshot có cấu trúc về môi trường. Ghi lại thời điểm, phiên bản ứng dụng, build ID, host/VM/container identity ở mức cần thiết và nguồn của từng thông tin.

### 5.1. Thông tin nền tảng

Nên ghi nhận:

- OS distribution/edition và version.
- Kernel version và patch level.
- CPU architecture, word size và instruction features cần thiết.
- ABI và binary format.
- Phiên bản runtime, system libraries và loader.
- Driver, firmware và thiết bị liên quan.
- VM/hypervisor hoặc container runtime nếu có.
- Resource limit và quota hiệu lực.

### 5.2. Thông tin process

Ghi nhận command line, startup arguments, working directory, process owner, group, umask, environment variables được phép chia sẻ, open handles và giới hạn process/thread. Nếu process được service manager khởi chạy, cần lưu cả unit/service configuration và policy áp dụng.

### 5.3. Dependency inventory

Thu thập danh sách thư viện/module thực tế được nạp, package version, đường dẫn artifact và checksum khi có thể. Danh sách khai báo trong package manager có thể khác với module loader thực sự đã nạp, nhất là khi có plugin hoặc thư viện được load muộn.

### 5.4. Cấu hình và feature flags

Ghi nhận file config, thứ tự ưu tiên cấu hình, default, feature flags, startup arguments và các giá trị được lấy từ secret/config service. Cần ghi rõ giá trị nào là mặc định, giá trị nào được override ở môi trường đích.

### 5.5. Network và dịch vụ phụ thuộc

Ghi nhận DNS resolver, proxy mode, route, firewall policy, endpoint/service discovery, TLS trust store, certificate chain và timeout. Không nhất thiết lưu mọi địa chỉ nội bộ vào tài liệu chia sẻ; có thể dùng nhãn đã che hoặc reference tới hệ thống quản lý cấu hình có quyền truy cập phù hợp.

### 5.6. Không thu thập bí mật thô

Environment snapshot có thể vô tình chứa password, access token, private key, cookie, connection string hoặc dữ liệu cá nhân. Không đưa các giá trị này vào log, ticket hoặc artifact debug.

Thay bí mật bằng tên biến, loại credential, nguồn cấp và fingerprint không thể đảo ngược nếu cần so sánh. Nếu phải tái tạo secret để kiểm thử, hãy cấp secret thử nghiệm riêng với quyền tối thiểu và thời hạn ngắn; không sao chép credential production sang máy phát triển.

## 6. Tạo bản mô tả môi trường

Một environment manifest là bản mô tả có cấu trúc về điều kiện cần để chạy chương trình. Manifest nên được lưu cùng release hoặc diagnostic bundle, có version và owner.

Ví dụ nội dung khái niệm:

~~~yaml
application:
  version: "4.8.1"
  build_id: "build-2026-12-03.17"
  artifact_digest: "sha256:<digest>"
platform:
  os: "Linux distribution and release"
  kernel: "target kernel version"
  architecture: "x86_64"
runtime:
  name: "runtime family"
  version: "runtime version"
dependencies:
  manifest: "dependency-lock reference"
  image_digest: "sha256:<image-digest>"
execution:
  user: "service-account"
  working_directory: "/srv/application"
  timezone: "UTC"
  locale: "C.UTF-8"
limits:
  memory: "configured limit"
  cpu: "configured quota"
  open_files: "effective descriptor limit"
~~~

Đây là ví dụ minh họa, không phải schema chuẩn của một nền tảng cụ thể. Không điền secret vào manifest; chỉ tham chiếu tới secret manager hoặc tên credential.

### 6.1. Manifest phải phân biệt mong muốn và thực tế

Deployment manifest có thể mô tả cấu hình mong muốn, còn runtime snapshot ghi nhận trạng thái thực tế. Hai bản này nên được so sánh. Ví dụ, image khai báo một dependency nhưng loader lại nạp phiên bản từ host path; hoặc service khai báo timezone UTC nhưng process nhận biến môi trường override.

### 6.2. Ghi lại nguồn và thời điểm

Mỗi giá trị nên có nguồn: package metadata, OS query, runtime diagnostic, deployment manifest hay quan sát trực tiếp. Thông tin cũ có thể không còn đúng sau update hoặc restart; timestamp giúp đánh giá độ tin cậy.

## 7. Đóng gói artifact và dependency

Một cách giảm khác biệt giữa môi trường là đóng gói ứng dụng cùng những dependency mà nó cần, trong phạm vi giấy phép và kiến trúc cho phép. Tuy nhiên, package không thể mang theo mọi thứ: kernel, driver, firmware, identity, network policy và một số system library vẫn do máy đích cung cấp.

### 7.1. Các hình thức đóng gói

| Hình thức | Thành phần thường được đóng gói | Phụ thuộc còn lại |
|---|---|---|
| Native package/installer | Binary, resource, metadata, script cài đặt | OS, ABI, system library, service manager |
| Application bundle | Ứng dụng và một phần thư viện/runtime | OS, kernel, driver, permission và external service |
| Container image | Root filesystem, application, user-space dependency | Host kernel, container runtime, CPU architecture, mounts, network và limits |
| VM image | Guest OS, runtime, package và cấu hình máy | Hypervisor, virtual device, host capacity, external network/service |
| Portable archive | Binary/resource và dependency được chọn | Loader, runtime hoặc system library cần có trên máy đích |

Không có hình thức đóng gói nào tự động bảo đảm tương thích trên mọi nền tảng. Cần xác định chính xác ranh giới giữa những gì được bundle và những gì được cung cấp từ host.

### 7.2. Pin dependency và lưu lockfile

Khóa phiên bản dependency giúp tránh resolver chọn một phiên bản khác vào lần deploy sau. Lưu lockfile hoặc package manifest cùng release, gồm nguồn package và checksum khi hệ sinh thái hỗ trợ.

Pin phiên bản không thay thế việc kiểm tra artifact. Cùng version có thể có build khác nhau, bản vá của nhà phân phối hoặc target architecture khác nhau.

### 7.3. Artifact digest và chữ ký

Checksum hoặc cryptographic digest giúp xác nhận artifact nhận được có đúng nội dung đã phát hành. Chữ ký số giúp xác minh nguồn phát hành theo trust policy. Khi điều tra, so sánh digest của package/image ở máy đích với artifact release đã kiểm thử.

Không dùng tên file hoặc version string làm bằng chứng duy nhất vì chúng có thể giống nhau dù nội dung khác.

### 7.4. SBOM và provenance

Software Bill of Materials (SBOM) liệt kê thành phần phần mềm và dependency trong artifact. Build provenance ghi nhận nguồn source, toolchain, quy trình và danh tính hệ thống tạo artifact. Hai loại bằng chứng này hỗ trợ xác định dependency bất ngờ, phiên bản dễ tổn thương hoặc artifact không được tạo từ pipeline tin cậy.

SBOM và provenance cần được gắn với đúng digest của artifact; một danh sách dependency không liên kết với bản binary cụ thể có thể không mô tả thứ thực sự đang chạy.

### 7.5. Kiểm thử package đã phát hành

CI nên cài hoặc chạy package/image đã tạo theo cùng cách deploy. Không chỉ chạy test trên thư mục build hoặc máy developer đã cài sẵn dependency. Kiểm tra install, upgrade, startup, health check, shutdown, permissions và uninstall/rollback nếu có.

### 7.6. Không bundle thành phần nền tảng một cách tùy tiện

Bundle một system library có thể giải quyết thiếu dependency nhưng cũng có thể xung đột với loader, ABI hoặc policy của OS. Kernel module và driver thường phải tương thích chặt với kernel/firmware. Cần tuân theo mô hình hỗ trợ của nền tảng và nhà cung cấp.

## 8. Cấu hình, biến môi trường và startup contract

Ứng dụng thường nhận cấu hình từ nhiều nguồn: file, command line, environment variables, secret store, service manager, registry hoặc control plane. Thứ tự ưu tiên không rõ ràng có thể khiến máy đích chạy với giá trị khác dự kiến.

### 8.1. Xác định thứ tự ưu tiên

Tài liệu triển khai cần ghi nguồn cấu hình và thứ tự override. Ví dụ, file cấu hình có thể đặt timeout 5 giây nhưng environment variable hoặc startup argument trên máy đích ghi đè thành 500 mili giây.

### 8.2. Working directory và relative path

Relative path được phân giải dựa trên working directory của process. Chạy thủ công trong thư mục dự án có thể thành công, trong khi service manager khởi chạy từ thư mục khác khiến ứng dụng không tìm thấy config, certificate hoặc file dữ liệu.

Nên xác định working directory rõ ràng và dùng path tuyệt đối cho những tài nguyên cần định vị ổn định.

### 8.3. Startup arguments và service manager

Ghi lại command line, user, group, working directory, environment, restart policy, dependency ordering, timeout và resource limit của service. Một service có thể nhận environment khác shell đăng nhập; không giả định biến môi trường của terminal được truyền nguyên vẹn cho daemon.

### 8.4. Defaults và feature flags

Default có thể thay đổi giữa phiên bản. Hãy ghi rõ giá trị hiệu lực thay vì chỉ ghi những key đã cấu hình. Feature flag có thể bật một code path chỉ trên máy đích; cần đưa trạng thái flag vào snapshot để tái hiện.

### 8.5. Secrets và trust material

Secret, certificate và trust store có thể khác giữa máy. Trong manifest, ghi nhận secret reference, issuer, subject, expiry và fingerprint phù hợp; không ghi private key hoặc token. Dùng credential thử nghiệm để tái hiện lỗi xác thực, trừ khi điều tra bắt buộc cần môi trường production với quyền kiểm soát chặt.

## 9. Identity, permission và filesystem

Quyền truy cập được quyết định bởi identity thực tế của process và policy trên máy đích. Một user có thể đọc được file khi đăng nhập tương tác nhưng service account không có quyền tương tự.

### 9.1. User, group và service identity

Ghi lại user/group hoặc service account, supplementary groups, capability, token và policy liên quan. Trên một số nền tảng, service chạy trong sandbox hoặc security context riêng, nên tên user giống nhau chưa chắc có cùng quyền hiệu lực.

### 9.2. File permission và ACL

Kiểm tra quyền trên toàn bộ đường dẫn, không chỉ file cuối. Process cần quyền traverse trên thư mục cha, quyền đọc/ghi file và quyền truy cập mount hoặc volume. ACL, mandatory access control, sandbox policy hoặc security label có thể bổ sung điều kiện ngoài mode bits thông thường.

### 9.3. Case sensitivity và path semantics

Một đường dẫn có thể hoạt động trên filesystem không phân biệt chữ hoa/chữ thường nhưng thất bại trên filesystem phân biệt case. Path separator, reserved name, Unicode normalization, symlink, hard link và giới hạn độ dài path cũng có thể khác giữa OS hoặc filesystem.

### 9.4. Mount, volume và quota

Máy đích có thể mount thư mục khác, dùng read-only volume, network filesystem hoặc quota riêng. Kiểm tra mount point, filesystem type, free bytes, inode, ownership và mount options. Trong container, đường dẫn nhìn thấy trong namespace có thể không tương ứng với đường dẫn host.

### 9.5. Temporary directory và file locking

Temporary directory có thể khác hoặc không writable. File lock và rename semantics cũng có thể khác giữa filesystem local và network. Nếu lỗi liên quan lock, atomic rename hoặc file watcher, cần tái tạo cùng loại filesystem và mount option.

## 10. Locale, encoding, timezone và clock

Locale và thời gian có thể thay đổi cách parse, format, sort và so sánh dữ liệu.

### 10.1. Locale và encoding

Locale có thể ảnh hưởng decimal separator, grouping, collation, case conversion và định dạng ngày. Encoding mặc định có thể khác giữa máy; tên file hoặc dữ liệu không phải ASCII có thể được xử lý khác nhau.

Ghi nhận locale hiệu lực của process, encoding của terminal, file và protocol. Với dữ liệu có hợp đồng rõ ràng, nên chỉ định encoding và định dạng thay vì phụ thuộc default của máy.

### 10.2. Timezone và daylight saving

Một timestamp được hiển thị theo timezone local có thể thành ngày khác trên máy khác. Quy tắc daylight saving và database timezone cũng có thể khác phiên bản. Khi tái hiện lỗi thời gian, ghi lại instant UTC, timezone ID, timezone database version nếu có và quy tắc chuyển đổi đang áp dụng.

### 10.3. Wall clock và monotonic clock

Wall clock có thể được điều chỉnh bởi NTP hoặc thao tác quản trị; monotonic clock phù hợp để đo khoảng thời gian vì không được kỳ vọng lùi theo cách của đồng hồ lịch. Timeout, retry delay và duration nên dựa trên clock phù hợp với semantics cần dùng.

### 10.4. Clock drift và time synchronization

Máy đích có thể lệch thời gian hoặc đồng bộ không ổn định. Điều này ảnh hưởng certificate expiry, token validity, distributed lease, log correlation và timeout. Ghi nhận trạng thái time synchronization và sai lệch ước lượng, không chỉ lưu timestamp của log.

## 11. Network, DNS, proxy và TLS

Hai máy cùng chạy một binary nhưng có thể nhìn thấy một mạng hoàn toàn khác. Firewall, route, DNS, proxy, NAT, service discovery và policy egress có thể làm thay đổi đường đi của request.

### 11.1. DNS và service discovery

Ghi nhận resolver, search domain, DNS cache, TTL và cách service endpoint được phát hiện. Một hostname có thể phân giải ra nhiều địa chỉ hoặc kết quả khác nhau theo subnet, region và thời điểm.

Khi lỗi chỉ xảy ra theo chu kỳ, hãy kiểm tra TTL, cache, load balancing và thay đổi endpoint. Không nên chỉ ghi một địa chỉ IP hiện tại rồi coi đó là cấu hình cố định.

### 11.2. Proxy, route và firewall

Process có thể dùng proxy từ environment hoặc cấu hình riêng. Máy phát triển có thể truy cập trực tiếp nhưng máy đích bắt buộc qua proxy; ngược lại, proxy có thể chặn protocol hoặc TLS feature mà ứng dụng cần.

Ghi lại proxy mode, route, DNS path, egress policy, firewall rule và network namespace liên quan. Khi tạo môi trường tái lập, chỉ mở kết nối cần thiết và giữ nguyên ranh giới bảo mật.

### 11.3. TLS và trust store

TLS phụ thuộc certificate chain, trust store, hostname validation, cipher/protocol support, client certificate và clock. Cùng endpoint có thể thành công trên máy này nhưng thất bại trên máy khác do trust store hoặc thời gian khác.

Để chẩn đoán, có thể ghi issuer, subject, SAN, expiry, chain result, protocol version và lỗi xác thực. Không xuất private key, session secret hoặc credential vào diagnostic bundle.

### 11.4. Network namespace và port availability

Container, VM và host có thể có network namespace, NAT hoặc port mapping khác nhau. Port đang rảnh trong host không bảo đảm rảnh trong namespace của process. Kiểm tra bind address, listen interface, ephemeral port range và giới hạn socket.

## 12. Resource limits và thiết bị

Máy đích có thể có cùng số CPU/RAM nhìn thấy nhưng limit hiệu lực khác. Một container có thể bị CPU throttling hoặc memory cgroup limit; service có thể có file descriptor limit riêng; VM có thể bị hypervisor overcommit.

### 12.1. CPU và scheduling

Ghi nhận số CPU logic, affinity, quota, throttling, priority và mức contention. CPU count hiển thị không luôn phản ánh năng lực CPU có thể dùng liên tục.

### 12.2. Memory và process limits

Ghi nhận memory limit, swap policy, overcommit behavior, process/thread limit và OOM event. Phân biệt memory limit của process/container với RAM vật lý của host.

### 12.3. File descriptor, handle và thread

Kiểm tra giới hạn open files, process count, thread count, handle hoặc kernel object. Một máy đích có thể đặt soft limit thấp hơn máy phát triển dù cả hai dùng cùng OS family.

### 12.4. GPU, accelerator và driver

Nếu chương trình dùng GPU hoặc thiết bị tăng tốc, cần ghi model thiết bị, driver version, runtime/SDK, compute capability, firmware và quyền truy cập thiết bị. Container có thể nhìn thấy device node nhưng vẫn thiếu driver hoặc capability cần thiết trên host.

### 12.5. Hardware feature và firmware

Instruction set, virtualization feature, entropy source, secure boot hoặc firmware setting có thể ảnh hưởng startup và hành vi. Chỉ tái tạo các đặc tính phần cứng liên quan; không nên giả định VM có thể mô phỏng chính xác mọi lỗi thiết bị vật lý.

## 13. Chọn cách dựng môi trường tái lập

Công cụ dựng môi trường cần phù hợp với lớp khác biệt nghi ngờ gây lỗi. Container, VM và máy vật lý thử nghiệm giải quyết các bài toán khác nhau.

| Phương án | Phù hợp khi | Giới hạn cần biết |
|---|---|---|
| Container | Khác biệt user-space, package, runtime, config và dependency | Chia sẻ kernel host; không tái tạo đầy đủ kernel, driver hoặc firmware |
| VM | Khác biệt OS/kernel guest, service, filesystem và cấu hình máy | Phần cứng ảo có thể không giống host; passthrough/driver có giới hạn |
| Máy vật lý thử nghiệm | Lỗi phụ thuộc NIC, GPU, firmware, thiết bị hoặc timing phần cứng | Khó snapshot, tốn tài nguyên và cần quản lý trạng thái vật lý |
| Chroot/application bundle | Khác biệt filesystem và user-space trong một số tình huống | Không phải ranh giới kernel hoặc bảo mật đầy đủ |

### 13.1. Khi dùng container

Dùng image theo digest, khóa package, đặt user, working directory, mount, environment, network và resource limit tương tự máy đích. Chạy cùng entrypoint và startup arguments. Không dùng tag mutable làm định danh duy nhất của image.

Container giúp tái tạo root filesystem và user-space dependency nhưng dùng kernel host. Nếu lỗi phụ thuộc kernel version, syscall behavior, driver hoặc kernel module, cần dùng host có kernel phù hợp hoặc VM.

### 13.2. Khi dùng VM

Dùng VM image đã version hóa, xác định OS/kernel, virtual device model, CPU compatibility, disk layout, service identity và resource limit. Snapshot giúp lưu trạng thái nhưng cần ghi rõ snapshot có bao gồm disk, memory và device state hay không.

VM có thể tái tạo OS guest tốt hơn container nhưng không bảo đảm cùng firmware, CPU feature, timing hoặc thiết bị vật lý. Lỗi chỉ xuất hiện trên GPU/NIC cụ thể có thể cần máy vật lý hoặc thiết bị passthrough tương ứng.

### 13.3. Khi dùng máy vật lý thử nghiệm

Dùng một máy có model phần cứng và firmware tương đương, được quản lý như môi trường thử nghiệm. Giữ lại image hệ điều hành, driver, cấu hình BIOS/UEFI và dữ liệu đầu vào. Cần có quy trình reset trạng thái để lần chạy sau không bị ảnh hưởng bởi lần trước.

### 13.4. Chọn mức tương đồng tối thiểu cần thiết

Bắt đầu bằng môi trường rẻ và dễ lặp nhất có thể tái hiện giả thuyết. Nếu không tái hiện được, bổ sung từng lớp: kernel, identity, mount, network, resource limit, driver hoặc phần cứng. Cách tăng dần này giúp biết chính xác điều kiện nào làm lỗi xuất hiện.

## 14. Quy trình tái hiện lỗi có kiểm soát

Một quy trình có thể lặp lại nên gồm các bước:

1. Ghi nhận lỗi gốc: symptom, timestamp, request/input, log và điều kiện xuất hiện.
2. Xác minh artifact: version, build ID, digest và dependency thực tế.
3. Chụp environment snapshot ở máy đích, có nguồn và timestamp.
4. Viết giả thuyết về lớp môi trường có thể gây lỗi.
5. Dựng môi trường gần nhất có thể từ manifest, image hoặc VM snapshot.
6. Dùng cùng artifact và dữ liệu thử nghiệm đã được làm sạch.
7. Chạy lại theo cùng command, identity, working directory và resource limits.
8. So sánh kết quả với máy đích và ghi lại khác biệt.
9. Thay đổi từng biến một để xác định điều kiện cần cho lỗi.
10. Đóng gói reproduction recipe, evidence và kết quả để người khác chạy lại.

### 14.1. Giữ nguyên đầu vào và đường chạy

Nếu input, command line hoặc thứ tự request thay đổi, không thể biết kết quả khác do môi trường hay do dữ liệu. Lưu một bộ input tối thiểu có thể chia sẻ, command chính xác, working directory, identity và các bước trước khi lỗi xảy ra.

### 14.2. Thu hẹp bằng cách thay đổi từng yếu tố

Khi lỗi đã tái hiện, thay một yếu tố mỗi lần: runtime version, dependency, locale, permission, network route hoặc resource limit. Nếu thay nhiều yếu tố cùng lúc, khó xác định điều kiện nào làm lỗi biến mất.

Có thể dùng binary search trên các phiên bản package hoặc tập cấu hình khi số lượng lớn, nhưng phải giữ artifact và dữ liệu so sánh cố định.

### 14.3. Phân biệt lỗi không ổn định

Một lỗi chỉ xuất hiện thỉnh thoảng có thể phụ thuộc race condition, load, clock, DNS rotation hoặc resource pressure. Chạy lặp lại nhiều lần, ghi xác suất xuất hiện và giữ lại telemetry của lần thành công lẫn lần thất bại.

### 14.4. Khi không thể truy cập máy đích

Nếu không thể đăng nhập hoặc chụp snapshot trực tiếp, yêu cầu operator cung cấp manifest, log đã lọc bí mật, package digest, runtime/OS metadata và kết quả kiểm tra cụ thể. Ghi rõ dữ liệu nào là do người vận hành cung cấp và thời điểm thu thập.

## 15. So sánh môi trường phát triển và máy đích

So sánh theo từng chiều thay vì đọc hai bản log dài rồi tìm bằng mắt. Một bảng diff nên ghi giá trị ở dev, target, mức độ khác nhau, khả năng liên quan và bằng chứng.

| Hạng mục | Dev | Target | Liên quan tới lỗi? | Bằng chứng/ghi chú |
|---|---|---|---|---|
| Artifact digest |  |  |  |  |
| OS/kernel |  |  |  |  |
| CPU architecture/feature |  |  |  |  |
| Runtime/system library |  |  |  |  |
| Dependency/module loaded |  |  |  |  |
| Config/feature flag |  |  |  |  |
| User/group/permission |  |  |  |  |
| Working directory/path |  |  |  |  |
| Filesystem/mount |  |  |  |  |
| Locale/timezone/clock |  |  |  |  |
| DNS/proxy/TLS |  |  |  |  |
| Resource limit/usage |  |  |  |  |
| Device/driver |  |  |  |  |

### 15.1. Phân loại khác biệt

Có thể phân loại mỗi khác biệt thành:

- **Đã biết và được kỳ vọng:** khác biệt được thiết kế, có tài liệu.
- **Đã biết nhưng chưa kiểm thử:** khác biệt có thật nhưng chưa được xác nhận tương thích.
- **Bất ngờ:** khác với manifest hoặc deployment intent.
- **Chưa biết:** chưa có dữ liệu đủ tin cậy.

Ưu tiên xử lý khác biệt bất ngờ và khác biệt có quan hệ nhân quả hợp lý với symptom.

### 15.2. Ví dụ lệnh thu thập trên Linux

Các lệnh dưới đây chỉ là ví dụ cho Linux; OS khác cần dùng công cụ tương ứng. Chạy trong đúng context của process hoặc service khi có thể:

~~~sh
uname -a
cat /etc/os-release
id
pwd
ulimit -a
df -h
df -i
mount
~~~

Để xác minh artifact, có thể dùng công cụ digest và binary inspection phù hợp, ví dụ:

~~~sh
sha256sum /path/to/application
file /path/to/application
readelf -h /path/to/application
~~~

Chỉ dùng công cụ kiểm tra dependency trên artifact đáng tin cậy. Kết quả từ loader inspection cần được đối chiếu với các module thực tế process đã nạp.

### 15.3. Không dump toàn bộ environment một cách tùy tiện

Lệnh liệt kê toàn bộ environment có thể in secret. Thay vào đó, chỉ thu thập các key được cho phép, che giá trị nhạy cảm và ghi nguồn cấu hình. Tương tự, không xuất toàn bộ process command line nếu argument có thể chứa token hoặc password.

### 15.4. So sánh trạng thái thực tế với manifest

Sau khi tạo diff dev-target, tạo thêm diff target-manifest. Diff thứ hai cho biết máy đích đang chạy đúng deployment intent hay đã drift do hotfix, package update, manual configuration hoặc thay đổi ngoài pipeline.

## 16. Diagnostic bundle có thể chia sẻ

Diagnostic bundle là tập bằng chứng tối thiểu giúp người khác hiểu và tái hiện sự cố. Bundle nên có cấu trúc, có version, timestamp và hướng dẫn giải nén/chạy lại.

### 16.1. Thành phần nên có

- Reproduction recipe: bước chạy, command, input đã làm sạch và điều kiện xảy ra lỗi.
- Artifact identity: version, build ID, digest và nguồn phát hành.
- Environment manifest: OS, kernel, architecture, runtime, dependency, config và limits.
- Dependency inventory/SBOM: các package và module liên quan.
- Logs: đoạn thời gian liên quan, timestamp và correlation ID đã được lọc.
- Metrics/traces: resource pressure, latency, queue, dependency call và lỗi.
- Crash dump hoặc core dump nếu cần, được bảo vệ theo chính sách dữ liệu.
- Environment diff: các khác biệt đã xác nhận giữa dev, target và manifest.
- Expected/actual result: hành vi mong đợi, hành vi quan sát và tần suất tái hiện.

### 16.2. Chỉ thu thập dữ liệu cần thiết

Không đưa toàn bộ filesystem, memory dump hoặc log lịch sử vào bundle nếu không cần. Memory dump có thể chứa password, token, dữ liệu người dùng và nội dung request. Chỉ tạo khi có lý do kỹ thuật, giới hạn người truy cập và thời gian lưu.

### 16.3. Redaction và data minimization

Trước khi chia sẻ, loại bỏ hoặc thay thế:

- Password, API key, access token, cookie và private key.
- PII, dữ liệu khách hàng và payload nghiệp vụ không cần thiết.
- Địa chỉ nội bộ hoặc topology nhạy cảm nếu không liên quan.
- Header xác thực, connection string và query chứa dữ liệu riêng tư.

Giữ lại cấu trúc và kiểu dữ liệu đủ để tái hiện. Ví dụ, thay token bằng placeholder cùng độ dài hoặc cùng định dạng nếu độ dài ảnh hưởng parsing; thay hostname bằng tên giả nhất quán nếu cần kiểm tra routing logic.

### 16.4. Integrity và access control

Tạo checksum cho bundle, ghi người tạo và thời điểm, lưu ở nơi có access control và retention rõ. Nếu bundle chứa dữ liệu nhạy cảm được phê duyệt, dùng kênh truyền mã hóa và giới hạn người nhận. Không gửi bundle qua kênh công khai.

### 16.5. Reproduction recipe phải độc lập với máy tạo bundle

Ghi rõ prerequisites, cách dựng môi trường, cách cài artifact, input, command, expected output và cleanup. Không dựa vào file hoặc biến môi trường tồn tại riêng trên máy người tạo mà không mô tả.

## 17. Khoanh vùng theo triệu chứng

Triệu chứng không chỉ ra nguyên nhân duy nhất, nhưng có thể giúp chọn lớp kiểm tra đầu tiên:

| Triệu chứng | Lớp cần kiểm tra trước | Bằng chứng gợi ý |
|---|---|---|
| Không khởi động, thiếu symbol/library | Artifact, architecture, ABI, loader, dependency | Digest, binary metadata, loaded modules, loader error |
| Chạy terminal được nhưng service thất bại | Identity, working directory, environment, service policy | Effective user, command line, service config, file access result |
| Chỉ lỗi trên filesystem đích | Path semantics, case sensitivity, ACL, mount, quota, lock | Mount info, owner/ACL, exact path, filesystem type |
| Kết quả ngày/giờ khác | Locale, timezone, clock, encoding | Locale snapshot, timezone ID, UTC timestamp, clock sync |
| DNS/TLS/connection timeout | DNS, proxy, route, firewall, trust store, clock | Resolver result, endpoint, certificate chain, network trace |
| Lỗi sau thời gian chạy dài | Resource limit, leak, queue, dependency saturation | Memory/handle/thread trend, queue age, open connection |
| Chỉ lỗi ở tải cao | CPU/memory quota, concurrency, contention, rate limit | Throttling, queue wait, p95/p99, resource pressure |
| Chỉ lỗi với GPU hoặc thiết bị | Driver, firmware, device permission, runtime/SDK | Device model, driver version, capability và error code |
| Lỗi ngẫu nhiên sau deploy | Artifact drift, rollout, config/feature flag, host variation | Build digest, deployment history, canary comparison |

### 17.1. Decision flow

~~~mermaid
flowchart TD
    A[Lỗi chỉ xuất hiện trên máy đích] --> B{Lỗi ở bước nào?}
    B -->|Startup/load| C[Artifact, ABI, runtime, dependency]
    B -->|Request/runtime| D[Config, identity, filesystem, network]
    B -->|Sau thời gian/tải| E[Resource limits, queue, concurrency, clock]
    C --> F[So sánh manifest và artifact digest]
    D --> F
    E --> F
    F --> G[Tạo môi trường tái lập]
    G --> H{Tái hiện được?}
    H -->|Có| I[Thay từng biến và xác định điều kiện gây lỗi]
    H -->|Không| J[Bổ sung lớp môi trường hoặc dữ liệu còn thiếu]
    J --> G
~~~

Decision flow chỉ hỗ trợ chọn hướng điều tra; không thay thế bằng chứng. Một symptom có thể do nhiều lớp kết hợp, ví dụ clock sai làm TLS fail rồi retry tạo resource pressure.

## 18. Tình huống thực tế: chạy được trong terminal nhưng lỗi khi chạy như service

Một ứng dụng xử lý file chạy bình thường khi operator đăng nhập máy đích và khởi chạy thủ công. Khi service manager tự khởi động ứng dụng sau reboot, ứng dụng báo không tìm thấy file cấu hình và không kết nối được dịch vụ bên ngoài.

### 18.1. So sánh hai context

Điều tra cho thấy:

- Lệnh chạy thủ công được thực hiện từ thư mục cài đặt, còn service có working directory là thư mục hệ thống.
- Chương trình dùng relative path để tìm file cấu hình và certificate.
- Process thủ công chạy bằng tài khoản operator; service chạy bằng service account có quyền hạn chế.
- Environment của terminal có proxy và biến cấu hình; service không nhận các biến đó.
- Cấu hình service có restart policy nên log lỗi bị lặp sau mỗi lần khởi động.

### 18.2. Tạo reproduction

1. Dùng đúng package digest đã cài trên máy đích.
2. Tạo VM hoặc môi trường thử nghiệm với cùng OS/runtime và filesystem semantics.
3. Tạo service account có quyền tương đương, không dùng credential production.
4. Dùng cùng command line, working directory, environment allowlist và resource limits.
5. Khởi chạy qua service manager hoặc một harness mô phỏng đúng startup context.
6. Xác nhận lỗi xuất hiện rồi thay từng yếu tố: absolute path, permission hoặc proxy setting.

### 18.3. Sửa và xác minh

Ứng dụng được cấu hình working directory rõ ràng, dùng path ổn định cho config/certificate và khai báo proxy qua cơ chế cấu hình được quản lý. Service account chỉ được cấp quyền đọc các file cần thiết. Sau khi sửa, kiểm thử cả startup tự động, restart, upgrade và chạy trong context tối thiểu.

### 18.4. Bằng chứng hoàn tất

Lưu manifest trước/sau, package digest, service configuration đã loại secret, permission report, log startup và reproduction recipe. Nhờ đó nhóm khác có thể xác minh lỗi đã được giải quyết trong cùng context triển khai.

## 19. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu phù hợp |
|---|---|
| Cùng source code nghĩa là cùng runtime behavior. | OS, runtime, dependency, config và quyền có thể làm hành vi khác nhau. |
| Build thành công chứng minh package chạy được trên target. | Loader, ABI, system library, identity và resource limit vẫn có thể khác. |
| Container tái tạo toàn bộ máy đích. | Container thường chia sẻ kernel host và không tái tạo driver/firmware. |
| VM giống hệt phần cứng vật lý. | VM cung cấp thiết bị ảo; timing, firmware và một số feature có thể khác. |
| Chỉ cần so sánh version string. | Cần digest, build ID, dependency thực tế và target architecture. |
| Environment manifest là bằng chứng runtime thực tế. | Manifest mô tả mong muốn; cần snapshot trạng thái process/máy để xác nhận. |
| Chạy trong terminal giống chạy như service. | User, group, working directory, environment và policy có thể khác. |
| Copy toàn bộ production environment là cách tái lập tốt nhất. | Cần tối thiểu hóa dữ liệu và không sao chép secret production sang môi trường thử nghiệm. |
| Dump toàn bộ environment giúp chẩn đoán nhanh. | Environment và command line có thể chứa token, password hoặc dữ liệu nhạy cảm. |
| Lỗi biến mất sau khi đổi nhiều setting nghĩa là đã tìm ra nguyên nhân. | Cần thay từng biến và tái hiện lại để xác nhận quan hệ nhân quả. |
| Snapshot luôn bao gồm mọi trạng thái cần thiết. | Snapshot có thể chỉ gồm disk hoặc có thêm memory/device state tùy nền tảng. |
| Không tái hiện được nghĩa là lỗi đã hết. | Có thể còn thiếu load, timing, network, hardware hoặc dữ liệu đầu vào. |

## 20. Checklist tái lập môi trường chạy

Trước khi kết luận đã tái lập được môi trường máy đích, hãy kiểm tra:

1. Đã ghi nhận symptom, thời điểm, input và bước gây lỗi chưa?
2. Artifact đang chạy có đúng version, build ID và digest không?
3. Package/image được kiểm thử có giống artifact sẽ deploy không?
4. OS, kernel, architecture và ABI có được ghi nhận không?
5. Runtime, system library và dependency thực tế đã nạp có được xác minh không?
6. Có lockfile, SBOM hoặc dependency inventory tương ứng không?
7. Config, feature flag, startup argument và default hiệu lực có được ghi lại không?
8. Working directory và service startup context có tương đương không?
9. User, group, capability, ACL và permission có tương đương không?
10. Filesystem, mount, path semantics và quota có được so sánh không?
11. Locale, encoding, timezone và clock synchronization có được kiểm tra không?
12. DNS, proxy, route, firewall, TLS và trust store có được kiểm tra không?
13. CPU, memory, process, thread, handle và I/O limit có được ghi lại không?
14. Driver, firmware, GPU hoặc thiết bị liên quan có được xác minh không?
15. Đã chọn container, VM hay máy vật lý theo đúng lớp lỗi chưa?
16. Reproduction dùng cùng command, input, identity và resource limits chưa?
17. Đã thay từng biến và xác nhận điều kiện gây lỗi chưa?
18. Diagnostic bundle đã loại secret và dữ liệu không cần thiết chưa?
19. Có checksum, timestamp, nguồn dữ liệu và reproduction recipe không?
20. Có kiểm thử lại sau sửa, restart, upgrade và điều kiện tải liên quan không?

## 21. Bài tập vận dụng

### Bài 1 — Binary không khởi động

Một package chạy trên máy phát triển nhưng máy đích báo thiếu symbol khi khởi động. Hãy liệt kê bằng chứng cần thu thập để phân biệt sai architecture, ABI mismatch, thiếu dependency và loader search path.

### Bài 2 — Chạy terminal được, chạy service thất bại

Một ứng dụng đọc được file cấu hình khi chạy thủ công nhưng không đọc được khi chạy qua service manager. Hãy lập danh sách khác biệt về identity, working directory, environment và permission cần kiểm tra.

### Bài 3 — Khác biệt filesystem

Một ứng dụng mở file thành công trên máy phát triển nhưng thất bại trên máy đích. Tên file chỉ khác chữ hoa/chữ thường. Hãy giải thích nguyên nhân và thiết kế reproduction tối thiểu.

### Bài 4 — Lỗi TLS

Cùng một endpoint nhưng chỉ máy đích báo certificate verification failed. Hãy nêu các yếu tố về trust store, certificate chain, hostname, clock và proxy cần so sánh.

### Bài 5 — Container hay VM?

Một lỗi chỉ xảy ra khi chương trình gọi system call trên kernel máy đích. Hãy giải thích vì sao container dùng cùng host kernel có thể chưa đủ để tái hiện, và khi nào nên dùng VM hoặc máy vật lý thử nghiệm.

### Bài 6 — Dependency drift

Deployment manifest khai báo một phiên bản thư viện nhưng process thực tế nạp phiên bản khác từ host path. Hãy đề xuất cách xác minh artifact, loader path và dependency inventory.

### Bài 7 — Lỗi chỉ xuất hiện khi tải cao

Một service chạy đúng khi ít request nhưng thất bại ở production peak. Hãy lập kế hoạch tái hiện resource limit, concurrency, queue, network và dependency latency mà không sao chép dữ liệu production nhạy cảm.

### Bài 8 — Diagnostic bundle

Thiết kế một diagnostic bundle để gửi cho nhóm khác. Hãy liệt kê artifact, manifest, log, metrics, input và reproduction recipe cần có; chỉ rõ trường nào phải redact hoặc thay bằng reference an toàn.

## 22. Kết luận

Lỗi chỉ xuất hiện trên máy đích thường bắt nguồn từ khác biệt trong toàn bộ môi trường thực thi, không chỉ từ mã nguồn. Artifact, runtime, OS/ABI, dependency, config, identity, filesystem, locale, clock, network, resource limit và thiết bị đều có thể làm thay đổi hành vi.

Quy trình tái lập đáng tin cậy bắt đầu bằng việc xác minh đúng artifact, thu thập manifest và trạng thái thực tế, chọn container/VM/máy thử nghiệm phù hợp, giữ nguyên input và startup context, rồi thay từng biến để xác định điều kiện gây lỗi. Diagnostic bundle cần đủ bằng chứng để người khác chạy lại nhưng phải loại secret và dữ liệu không cần thiết. Khi môi trường được mô tả và version hóa, lỗi máy đích trở thành một tình huống có thể so sánh, tái hiện và kiểm chứng thay vì một hiện tượng chỉ có thể quan sát tại chỗ.
