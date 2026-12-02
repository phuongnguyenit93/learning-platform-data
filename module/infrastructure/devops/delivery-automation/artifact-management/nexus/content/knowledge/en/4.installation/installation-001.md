# Kiểm tra yêu cầu hệ điều hành, Java và kiến trúc máy theo phiên bản Nexus Repository

## Mục tiêu bài học

**Sonatype Nexus Repository** là nơi lưu trữ, phân phối và kiểm soát artifact phục vụ build và phát hành: dependency Maven, package npm, Docker image và nhiều định dạng khác. Để các repository **hosted**, **proxy**, **group** và pipeline CI/CD hoạt động ổn định, người vận hành cần kiểm tra nền tảng cài đặt trước khi tải gói, khởi chạy dịch vụ hoặc chuyển dữ liệu production.

Trong chương **Cài đặt**, bài học này hướng dẫn cách xác định **phiên bản Nexus đích**, đối chiếu **hệ điều hành**, **Java runtime**, **kiến trúc CPU**, **kiểu gói phân phối** và điều kiện hạ tầng tối thiểu. Sau bài học, bạn có thể:

1. Lập bảng yêu cầu kỹ thuật **theo đúng phiên bản và hình thức triển khai**: bản cài trực tiếp, Docker image hoặc Kubernetes.
2. Chạy các lệnh kiểm tra hệ điều hành, CPU, Java, RAM, đĩa và giới hạn hệ thống trước khi cài.
3. Phân biệt Java của **máy chủ Nexus** với Java của **job Maven/CI** và nhận diện trường hợp Java đã được đóng gói sẵn.
4. Nhận biết xung đột `amd64`/`arm64`, Java sai major version hoặc khác biệt giữa host và container.
5. Đưa ra quyết định **PASS / BLOCKED / NEEDS_VERIFICATION**, kèm bằng chứng có thể kiểm tra lại khi nâng cấp.

> **Quy tắc:** Không tồn tại một câu trả lời cố định kiểu “Nexus Repository 3 luôn cần Java X” hoặc “có thể chạy trên mọi máy 64-bit”. Hỗ trợ thay đổi theo mốc phiên bản, hệ điều hành, kiến trúc, gói cài và Java thực tế mà tiến trình Nexus sử dụng.

## 1. Xác định chính xác hệ thống định cài

Trước khi hỏi máy chủ có phù hợp hay không, hãy chốt **đối tượng sẽ triển khai**:

| Thuộc tính | Ghi nhận ví dụ | Tại sao quan trọng |
|---|---|---|
| Sản phẩm | Sonatype Nexus Repository, tự lưu trữ (`self-hosted`) | Tránh nhầm với Nexus Repository Cloud, Sonatype IQ hoặc sản phẩm khác |
| Phiên bản đầy đủ | `3.x.y`, kể cả bản vá khi có | Yêu cầu Java và cách đóng gói có thể thay đổi theo release |
| Edition | Community/Pro/edition được cấp phép | Tính năng và kiến trúc triển khai có thể liên quan edition |
| Hình thức | Native archive/installer, Docker, Kubernetes | Quyết định hệ điều hành và Java nào thực sự vận hành tiến trình |
| OS/architecture | Linux x86-64, Linux AArch64, Windows x86-64, macOS arm64… | Gói native và image có kiến trúc phù hợp riêng |
| Nguồn artifact | Trang tải chính thức, image `sonatype/nexus3`, registry nội bộ | Bản sao nội bộ có thể thiếu tag/manifest hoặc dùng image tùy biến |
| Cách lưu dữ liệu | Dữ liệu local, volume, PostgreSQL, blob store | Ảnh hưởng đến yêu cầu disk, quyền truy cập và khả năng phục hồi |

**Không chọn phiên bản chỉ bằng nhãn `latest`**. Với Docker, pin tag phiên bản cụ thể và lưu digest nếu cần tái lập triển khai; với native installer, lưu tên gói, checksum và release notes. Bản build đang chạy có thể khác với tag mà cấu hình deployment khai báo nếu chưa rollout hoặc dùng cache image.

Quy trình ra quyết định:

```mermaid
flowchart TD
    A["Chọn Nexus version và edition"] --> B["Chọn native / Docker / Kubernetes"]
    B --> C["Đối chiếu OS và CPU architecture"]
    C --> D["Xác định Java mà Nexus sẽ sử dụng"]
    D --> E["Kiểm tra RAM, disk, user, file limits, storage"]
    E --> F{"Đủ bằng chứng và tương thích?"}
    F -->|Có| G["PASS: cho phép cài thử ở staging"]
    F -->|Thiếu dữ liệu| H["NEEDS_VERIFICATION: xác minh tài liệu/manifest/runtime"]
    F -->|Không| I["BLOCKED: đổi version, gói hoặc hạ tầng"]
```

## 2. Những mốc Java quan trọng theo phiên bản

Sonatype công bố [Java Runtime Compatibility Matrix](https://help.sonatype.com/en/java-compatibility-matrix.html). Tài liệu này cần được đối chiếu với release notes của phiên bản đích, đặc biệt nếu dùng **Java bên ngoài** (`external JVM`). Các mốc có ý nghĩa vận hành gồm:

| Dòng Nexus Repository | Java cần kiểm tra | Ghi chú vận hành |
|---|---|---|
| **3.70.x trở xuống** | Các thế hệ Java 8/11 hoặc Java khác tùy phiên bản, cơ sở dữ liệu và ma trận chính thức | Nhiều cài đặt cũ còn dùng OrientDB. Không suy rằng Java mới nhất tự động tương thích với phiên bản cũ |
| **3.71.x–3.86.x** | **Java 17** theo ma trận hỗ trợ | Các bản thuộc khoảng này đã qua mốc không còn hỗ trợ Java 8/11. Kiểm tra cả kiểu gói và Java được chọn khi khởi động |
| **3.87.0 trở lên** | **Java 21** | Gói cài và image chính thức từ 3.87.0 đi kèm Java 21. Nếu dùng JVM bên ngoài, phải bảo đảm JVM phù hợp ma trận của release |

Các cột trên là **mốc để định hướng kiểm tra**, không thay thế ma trận chi tiết. Ví dụ, nhóm 3.69/3.70 có khác biệt phụ thuộc cơ sở dữ liệu và khả năng hỗ trợ Java 17; khi di chuyển hệ thống cũ phải đọc ma trận cho **đúng phiên bản nguồn và đích**.

Một thay đổi đáng nhớ khác: từ **3.78.0**, các bộ phân phối chính thức bắt đầu đóng gói runtime được khuyến nghị. Từ **3.87.0**, các installer và image chính thức có **Java 21**. Do đó, kết quả chạy `java -version` trong terminal của host **không tự chứng minh** Nexus có dùng Java đó. Tham khảo [Upgrade Nexus Repository Java Version](https://help.sonatype.com/en/upgrade-nexus-repository-java-version.html) và [release notes 3.87.0](https://help.sonatype.com/en/sonatype-nexus-repository-3-87-0-release-notes.html).

### Khi nào cần cài Java trên host?

- **Bản cài có bundled runtime:** thường không cần cài thêm Java hệ thống chỉ để chạy Nexus. Vẫn phải kiểm tra runtime được đóng gói và tùy chọn override.
- **Bản phân phối dùng external JVM:** chọn bản JDK/JRE được Sonatype hỗ trợ cho phiên bản Nexus cụ thể, cùng kiến trúc CPU/OS. Không tự suy từ `JAVA_HOME` của shell đăng nhập.
- **Container từ image chính thức:** Java chạy **bên trong image**; `java -version` trên Docker host chỉ mô tả Java của host, thường không có liên quan.
- **Image tùy biến hoặc container tự build:** trách nhiệm kiểm tra Java, các thư viện OS, base image, CPU architecture và cách khởi động thuộc về nhóm xây image.

### Ba “phiên bản Java” dễ bị nhầm

1. **Java cài trong hệ điều hành**: kết quả của `java -version` hoặc `JAVA_HOME`.
2. **Java chạy Nexus**: runtime được launcher/service/container **thực sự chọn**. Đây là giá trị quyết định tương thích máy chủ.
3. **Java của pipeline Maven/Gradle**: JDK được CI dùng để biên dịch mã, có thể là Java 8/17/21 tùy dự án. Nó **không cần cùng major version** với Java đang chạy Nexus, miễn artifact/package manager và các plugin tương thích với nhu cầu build.

Ví dụ: một CI build Java 17 có thể publish file JAR vào Maven hosted trên Nexus chạy Java 21. Nexus quản lý artifact và metadata; thông thường nó không thực thi bytecode của ứng dụng được upload. Việc cài Java 21 cho Nexus cũng **không tự nâng JDK của Jenkins runner**.

## 3. Kiểm tra hệ điều hành và kiến trúc CPU

Tài liệu [System Requirements](https://help.sonatype.com/en/sonatype-nexus-repository-system-requirements.html) nêu các họ OS được hỗ trợ là **Linux, Windows và macOS**. Tuy nhiên, không phải mọi bản phân phối, phiên bản hệ điều hành, bản build CPU hoặc gói cài đều có cùng mức hỗ trợ. Trang [Download](https://help.sonatype.com/en/download.html) của Sonatype phân biệt các gói native, trong đó có:

| Môi trường | Dạng kiến trúc nên tìm | Điểm cần nhớ |
|---|---|---|
| Linux Intel/AMD 64-bit | `x86_64` / `amd64` | Chọn **Linux x86-64**, không chọn archive Windows hoặc macOS |
| Linux ARM 64-bit | `aarch64` / `arm64` | Chọn **Linux AArch64**, kiểm tra gói cho đúng phiên bản |
| Windows Intel/AMD 64-bit | `x86_64` / `amd64` | Dùng bộ phân phối Windows x86-64 được phát hành cho phiên bản đó |
| macOS Intel 64-bit | `x86_64` | Dùng gói macOS Intel tương ứng |
| macOS Apple silicon | `arm64` / `aarch64` | Dùng gói macOS ARM64/AArch64 khi có; không dùng nhầm Unix/Linux archive |
| Docker/Kubernetes | `linux/amd64` hoặc `linux/arm64` | Kiểm tra manifest **của tag image cụ thể** và nền tảng thực tế của node |

Image chính thức `sonatype/nexus3` hiện được phát hành đa nền tảng cho **`linux/amd64`** và **`linux/arm64`** trên các dòng tag hiện hành, nhưng cần xác minh khi dùng tag cũ, bản fork hoặc registry mirror. Đây là **Linux container image**, không phải Windows container image. Tham khảo [Sonatype Container Deployment](https://help.sonatype.com/en/cloud-deployments.html) và [Docker Hub tags](https://hub.docker.com/r/sonatype/nexus3/tags).

Kiến trúc CPU được công cụ hiển thị bằng nhiều tên:

| Giá trị quan sát | Diễn giải |
|---|---|
| `x86_64` trong `uname -m` | CPU 64-bit Intel/AMD, thường khớp Docker `linux/amd64` |
| `aarch64` hoặc `arm64` | CPU ARM 64-bit, thường khớp Docker `linux/arm64` |
| `i386` / `i686` | Môi trường 32-bit; không dùng khi gói yêu cầu 64-bit |
| `armv7l` | ARM 32-bit; không phải ARM64 |

**Khả năng tương thích bộ lệnh không chỉ là tên CPU.** Hãy kiểm tra OS là 64-bit, image/native package có build tương ứng, Java cùng kiến trúc và thư viện runtime phù hợp. Máy Apple silicon chạy Docker Desktop sử dụng Linux VM/container; một image `linux/arm64` không đồng nghĩa ứng dụng đang dùng binary native của macOS. Không dựa vào emulation như một lựa chọn production khi chưa có kiểm thử và mức hỗ trợ phù hợp.

## 4. Thu thập bằng chứng trên Linux

Chạy các lệnh **chỉ đọc** dưới đây trên VM/bare metal hoặc máy dự kiến làm Docker host. Kết quả minh họa cho host; với container cần thêm kiểm tra image ở mục 7.

### 4.1. OS, kernel, CPU

```bash
uname -s
uname -r
uname -m
getconf LONG_BIT
cat /etc/os-release
```

Giải thích:

- `uname -s`: họ kernel; `Linux` là giá trị thường gặp.
- `uname -r`: bản kernel, dùng để đối chiếu với yêu cầu container/runtime nếu cần.
- `uname -m`: kiến trúc máy, ví dụ `x86_64` hay `aarch64`.
- `getconf LONG_BIT`: số bit của môi trường userland hiện tại; thông thường cần `64`.
- `/etc/os-release`: ID, version và tên bản phân phối. Lưu **đúng release**, không chỉ ghi “Linux”.

### 4.2. Java đang có trên PATH

```bash
command -v java || true
java -version
java -XshowSettings:properties -version 2>&1 |
  grep -E 'java\.home|java\.vendor|java\.version|os\.arch|sun\.arch\.data\.model'
```

Ví dụ kết quả có thể chứa:

```text
java.version = 21.0.x
java.vendor = Eclipse Adoptium
os.arch = amd64
sun.arch.data.model = 64
```

Đây là **minh họa**; số patch của Java có thể khác. Nếu `java` không tồn tại trên `PATH` nhưng bạn định dùng gói Nexus có bundled Java, hãy kiểm tra launcher và distribution trước khi kết luận thất bại. Nếu muốn dùng JVM bên ngoài, ghi lại **full version/patch, vendor, `java.home` và kiến trúc** theo ma trận hỗ trợ.

Đừng chỉ nhìn `JAVA_HOME`: dịch vụ systemd, shell của người vận hành và Docker container có thể nhận biến môi trường khác nhau.

### 4.3. CPU, RAM, đĩa và file descriptor

```bash
nproc
free -h
df -h
df -i
id
ulimit -n
```

`free` và `nproc` là công cụ thường có trên Linux; ở bản phân phối tối giản có thể cần lệnh tương đương. Đặc biệt:

- **RAM**: phải tính cả JVM heap, memory ngoài heap, cache hệ điều hành và workload thực tế. Hướng dẫn sizing của Sonatype khuyến nghị dự trù dung lượng theo profile; không được lấy dung lượng heap bằng toàn bộ RAM.
- **Disk**: dữ liệu artifact của Maven, npm, Docker có thể lớn hơn rất nhiều gói ứng dụng Nexus. Theo System Requirements, cần giữ **tối thiểu 4 GiB dung lượng đĩa trống**; mức cần cho production thường cao hơn tùy quy mô.
- **Inode/quota**: `df -h` báo dung lượng nhưng không đủ để loại trừ hết lỗi filesystem; xem thêm `df -i` và quota nếu có.
- **File handles**: `ulimit -n` trong terminal phản ánh shell hiện tại, **không chắc** là giới hạn của service. Sonatype yêu cầu chú ý nâng giới hạn mở file descriptor trên Linux/macOS.
- **Tài khoản chạy dịch vụ**: nên dùng tài khoản riêng, có quyền ghi thư mục dữ liệu và shell hợp lệ; không chạy Nexus dưới quyền `root`.

Nếu dùng systemd và service đã được tạo:

```bash
systemctl show nexus -p User -p Group -p LimitNOFILE -p MemoryMax
```

Tên `nexus` chỉ là **ví dụ service name**; thay bằng tên unit thực tế. Lệnh `systemctl show` cho thông tin cấu hình hiệu lực của unit và giúp phát hiện việc sửa `ulimit` ở shell nhưng quên giới hạn của dịch vụ.

## 5. Thu thập bằng chứng trên Windows

Với bản cài native Windows, PowerShell giúp kiểm tra môi trường trước khi giải nén hoặc cấu hình Windows Service:

```powershell
# Thông tin hệ điều hành
Get-CimInstance Win32_OperatingSystem |
  Select-Object Caption, Version, BuildNumber, OSArchitecture

# CPU và kiến trúc hệ thống
Get-CimInstance Win32_Processor |
  Select-Object Name, AddressWidth, NumberOfLogicalProcessors

[Environment]::Is64BitOperatingSystem
[Environment]::Is64BitProcess

# Java từ PATH (nếu có)
where.exe java
java -version

# RAM và ổ đĩa
Get-CimInstance Win32_ComputerSystem |
  Select-Object TotalPhysicalMemory
Get-PSDrive -PSProvider FileSystem
```

`Is64BitOperatingSystem` phải được đối chiếu với **kiến trúc gói Windows** được nhà cung cấp phát hành. `Is64BitProcess` chỉ cho biết PowerShell đang chạy 32-bit hay 64-bit, không phải bằng chứng trực tiếp về Nexus. Nếu hệ điều hành có nhiều Java, `where.exe java` giúp phát hiện thứ tự `PATH`, nhưng launcher của Nexus vẫn có thể chọn runtime khác.

Windows on ARM, môi trường chạy qua lớp tương thích hay gói Windows không đúng CPU cần được coi là **chưa xác minh** cho đến khi tra trang Download/System Requirements của đúng bản Nexus. Không dựa riêng vào việc JVM có thể khởi chạy dưới giả lập.

Đối với Windows Service, cần kiểm tra **tài khoản chạy service**, vị trí thư mục dữ liệu, quyền filesystem và Java mà service thực sự sử dụng. Phiên PowerShell của người quản trị có thể có biến `JAVA_HOME` khác phiên môi trường dịch vụ.

## 6. Thu thập bằng chứng trên macOS

Trên macOS Intel hoặc Apple silicon:

```bash
sw_vers
uname -s
uname -m
sysctl -n hw.memsize
df -h
ulimit -n

command -v java || true
java -version
/usr/libexec/java_home -V
```

`uname -m` thường hiển thị `x86_64` trên Intel hoặc `arm64` trên Apple silicon. Nếu chạy terminal qua Rosetta hoặc sử dụng bộ phân phối native khác CPU, hãy xác nhận kiến trúc **của process Nexus và gói cài thực tế**, không chỉ nhìn vỏ máy. `/usr/libexec/java_home -V` giúp liệt kê các runtime Java được macOS phát hiện, nhưng với Nexus sử dụng bundled runtime thì danh sách này chưa chắc bao gồm Java chạy dịch vụ.

Không dùng archive Linux để cài trực tiếp lên macOS chỉ vì cả hai dùng shell Unix. Từ các đợt thay đổi packaging, runtime và bộ thư viện native theo hệ điều hành cần đúng bản build.

## 7. Kiểm tra Docker image và Kubernetes node

Khi dùng Docker, có **ít nhất ba kiến trúc** phải phân biệt: kiến trúc máy host, nền tảng image được publish và nền tảng thực sự của container. Với Kubernetes, còn có node mà scheduler chọn cho Pod.

### Docker: xác nhận tag và manifest

```bash
# Thay 3.x.y bằng tag phiên bản đã được nhóm phê duyệt.
docker buildx imagetools inspect sonatype/nexus3:3.x.y

# Nếu không có buildx, có thể thử:
docker manifest inspect sonatype/nexus3:3.x.y
```

Các lệnh kiểm tra manifest cần mạng truy cập registry và có thể cần quyền đọc registry. Hãy tìm các giá trị `os` và `architecture`, ví dụ `linux/amd64` hoặc `linux/arm64`. **Không suy ngược** rằng mọi tag lịch sử đều có cả hai kiến trúc từ việc tag mới có multi-arch.

Sau khi pull image vào môi trường thử nghiệm:

```bash
docker image inspect sonatype/nexus3:3.x.y \
  --format 'Image={{.Id}} OS={{.Os}} ARCH={{.Architecture}}'
```

Đây là thông tin image **đang có trên máy**, có thể là một biến thể platform đã được chọn từ manifest list. Khi container đã chạy, dùng `docker inspect <container-name>` để biết image ID/digest thực tế mà workload đang dùng. Việc manifest hỗ trợ kiến trúc mong muốn chưa đủ nếu image tùy biến, entrypoint hoặc volume có lỗi.

### Java trong container

Image Nexus chính thức có runtime phục vụ ứng dụng; kiểm tra log khởi động, cấu hình image hoặc tiến trình trong container để xác định Java hiệu lực. Nếu image có công cụ `java` trên `PATH`:

```bash
docker exec <nexus-container> java -version
```

Lệnh trên là **kiểm tra tùy điều kiện**: một số image tối giản có thể không cung cấp `java` trên `PATH` mặc dù runtime vẫn tồn tại ở đường dẫn khác. Vì vậy, phải đối chiếu với documentation/configuration của image và logs thay vì xem lỗi `command not found` là kết luận thiếu Java.

Không chạy thử Nexus bằng tag `latest` rồi dùng kết quả để khẳng định tag phiên bản sẽ deploy. Chạy thử trên **đúng tag/digest và đúng platform** là cần thiết.

### Kubernetes: kiểm tra node và Pod được đặt ở đâu

```bash
kubectl get nodes \
  -o custom-columns=NAME:.metadata.name,OS:.status.nodeInfo.operatingSystem,ARCH:.status.nodeInfo.architecture,KERNEL:.status.nodeInfo.kernelVersion

kubectl get pods -n <namespace> -o wide
```

Ví dụ: node ghi `arm64` nhưng image chỉ xuất bản `linux/amd64` thì Pod có thể không pull/run được. Nếu cụm có cả `amd64` và `arm64`, phải bảo đảm image dùng được trên các node đủ điều kiện scheduling; xem thêm node selector, affinity và các kiến trúc mà registry mirror hiện có.

Những lỗi `ImagePullBackOff`, `ErrImagePull` và `exec format error` có thể do **nhiều nguyên nhân**, từ quyền registry đến sai kiến trúc. Đọc `kubectl describe pod` và events trước khi kết luận. Mã lỗi về platform có giá trị hơn phỏng đoán từ nhãn node.

## 8. Xác định Java mà tiến trình Nexus thật sự chạy

Các biến và đường dẫn cấu hình phổ biến cần đối chiếu theo release và hình thức triển khai là `JAVA_HOME`, `APP_JAVA_HOME`, `INSTALL4J_JAVA_HOME_OVERRIDE` và cấu hình launcher/installer. Không phải bản nào cũng dùng tất cả các biến này, và thứ tự ưu tiên có thể thay đổi. Tra [hướng dẫn nâng Java](https://help.sonatype.com/en/upgrade-nexus-repository-java-version.html) của phiên bản đích.

Với **Nexus đang hoạt động trên Linux**, có thể tìm JVM process:

```bash
pgrep -af java
```

Chọn PID chính xác của Nexus sau khi đối chiếu với service/container. Với PID minh họa `12345`:

```bash
readlink -f /proc/12345/exe
tr '\0' '\n' < /proc/12345/environ |
  grep -E '^(APP_JAVA_HOME|INSTALL4J_JAVA_HOME_OVERRIDE|JAVA_HOME)='
```

Việc đọc `/proc/<pid>` có thể bị giới hạn bởi quyền OS. Lệnh lọc ở trên chỉ lấy các biến liên quan tới Java; **không** in hoặc chia sẻ toàn bộ environment vì có thể chứa mật khẩu, token CI hay khóa kết nối. Đường dẫn `/proc/<pid>/exe` chỉ có ở Linux và có thể trả về path bên trong container; khi chạy trong Kubernetes, hãy thực hiện trong namespace/container phù hợp.

Những gì cần xác nhận:

| Điểm kiểm tra | Ví dụ bằng chứng | Kết luận |
|---|---|---|
| Nexus release | UI About / System Information, release package | Biết Java major cần đối chiếu |
| JVM đã chọn | Đường dẫn executable/runtime hoặc log startup | Biết Java mà **service** dùng |
| Java major/patch | Runtime version, log, thông tin JDK bundled | So với Java Compatibility Matrix |
| JVM architecture | `os.arch`, binary platform, image architecture | Khớp với OS và CPU |
| Truststore khi nâng cấp | Cấu hình chứng chỉ tin cậy được áp dụng cho runtime mới | LDAP, proxy upstream, SSO/TLS không bị lỗi chứng chỉ |

**Ví dụ thay đổi khi nâng từ trước 3.87 lên 3.87+:** gói chính thức chuyển sang bundled Java 21. Các chứng chỉ nội bộ từng được nhập trực tiếp vào truststore của JVM cũ **không tự động chuyển** sang truststore mặc định mới. Điều này có thể làm hỏng kết nối HTTPS tới Maven/npm upstream hoặc LDAP dù Nexus vẫn khởi động. Lập kế hoạch đối chiếu và cài chứng chỉ theo hướng dẫn chính thức; tuyệt đối không tắt kiểm tra TLS để che lỗi. Tham khảo [Nexus Repository Upgrade Paths](https://help.sonatype.com/en/nexus-repository-upgrade-paths.html).

## 9. Các điều kiện OS liên quan trực tiếp đến cài đặt

Đủ phiên bản Java và CPU vẫn chưa đồng nghĩa máy chủ sẵn sàng. Cần thu thập thêm bằng chứng cho những điểm sau:

| Hạng mục | Kiểm tra | Tác động nếu bỏ qua |
|---|---|---|
| OS được hỗ trợ | Họ OS, release, patch, kiến trúc gói và chính sách EOL | Không có bản phân phối phù hợp hoặc thiếu hỗ trợ khi phát sinh lỗi |
| Quyền OS | User riêng, shell hợp lệ, quyền ghi app/data/log | Nexus không tạo dữ liệu, service lỗi hoặc tăng rủi ro khi chạy root |
| File descriptors | `ulimit` của process/service hoặc giới hạn container | Cạn file handles, gián đoạn request và có nguy cơ hỏng dữ liệu |
| RAM và CPU | Dung lượng thực tế, resource limits, profile tải | JVM bị OOM, GC kéo dài, throughput Maven/npm/Docker giảm |
| Đĩa | Dung lượng trống, filesystem, inode, quyền ghi | Không tải/cache/publish được; rủi ro ảnh hưởng database |
| Lưu trữ | Work directory, blob store, latency, độ bền, backup | Nexus chạy chậm, khó phục hồi hoặc vi phạm ràng buộc lưu trữ |
| Mạng và TLS | DNS, proxy, cổng, certificate trust, upstream | Proxy repository không truy cập được registry bên ngoài |
| Database | Embedded/external theo phiên bản, kiến trúc triển khai | Phiên bản mới không tương thích dữ liệu cũ; cần migration |

Sonatype khuyến nghị dùng **tài khoản hệ điều hành dành riêng cho Nexus**, không chạy `root`, và tăng giới hạn file handles khi cần. Hệ thống lưu artifact có thể tạo nhiều kết nối/file đồng thời; sức chứa filesystem và I/O thực tế thường quan trọng không kém CPU.

Đặc biệt với **nâng cấp**: mốc **3.71.0** loại bỏ hỗ trợ OrientDB, đi kèm yêu cầu xem xét cơ chế migration sang H2/PostgreSQL; việc chỉ nâng Java hoặc thay gói cài không thay thế cho migration dữ liệu. Tham khảo [Upgrade Nexus Repository](https://help.sonatype.com/en/upgrade-nexus-repository.html). Đây là điều kiện phụ thuộc phiên bản cần đưa vào checklist khi máy chủ hiện tại không phải cài mới.

### Ví dụ dự kiến quy mô nhỏ và quy mô production

Một máy dùng để học thử và một máy dùng làm registry production không thể đánh giá RAM/disk bằng cùng một con số. Theo [System Requirements](https://help.sonatype.com/en/sonatype-nexus-repository-system-requirements.html), hướng dẫn sizing của Sonatype phân nhóm theo profile tải và yêu cầu để lại RAM cho OS. Ở production, cần ước lượng số lượng artifact, tốc độ build, số lượng job đồng thời, lưu lượng pull Docker, thời gian retention, tốc độ tăng blob store và mục tiêu khôi phục.

**Đừng xem cấu hình trong ví dụ blog cũ là minimum chính thức**. Với tải nhỏ, tối thiểu về khả năng khởi động khác với mức tài nguyên đủ cho CI/CD chạy ổn định. Chọn sizing theo tài liệu dành cho **edition/version/architecture đang chạy** và đo kiểm trên staging trước khi cho phép production publish.

## 10. Ma trận quyết định trước khi cài

Mẫu dưới minh họa cách đánh giá; **không phải kết quả đo của hệ thống đang có**.

| Trường hợp | Phân tích | Quyết định |
|---|---|---|
| Linux `x86_64`, gói Nexus 3.87+ chính thức x86-64, dùng bundled Java 21, RAM/disk đạt thiết kế | OS/CPU/runtime khớp theo giả định; vẫn cần kiểm tra quyền và storage | **PASS có điều kiện** |
| Linux `aarch64`, image `sonatype/nexus3` với manifest `linux/arm64` cho đúng tag | Image đúng platform; cần xác minh pull/start và giới hạn node | **PASS có điều kiện** |
| Linux `aarch64`, image chỉ có `linux/amd64` trong tag được chọn | Không có image tương thích native cho node | **BLOCKED**; chọn image/tag hỗ trợ arm64 hoặc node amd64 |
| Nexus 3.87+ cấu hình dùng external Java 17 | Java major không khớp yêu cầu Java 21 | **BLOCKED**; dùng bundled Java 21 hoặc JVM hỗ trợ |
| Nexus 3.86 trên host có Java 21 nhưng không rõ bundled/launcher | `java -version` của host chưa chứng minh JVM service | **NEEDS_VERIFICATION** |
| Windows ARM64, chỉ tìm thấy native installer Windows x86-64 | Chưa có bằng chứng về gói native Windows ARM64 | **NEEDS_VERIFICATION**; không mặc định giả lập được hỗ trợ |
| Java đúng nhưng volume dữ liệu gần đầy, service thiếu quyền ghi | Không đáp ứng điều kiện vận hành dù runtime tương thích | **BLOCKED** |
| Cụm Kubernetes có node `amd64`/`arm64`, image được xác nhận cho cả hai và storage phù hợp | Cần thêm kiểm thử pull/start trên node sẽ được scheduling | **PASS sau smoke test** |

Lưu ý: `PASS` ở đây chỉ là điều kiện **sẵn sàng cài thử**; cần kiểm tra ứng dụng khởi động, xác thực, repository, giao tiếp upstream và backup/restore trước khi kết luận sẵn sàng production.

## 11. Lỗi thường gặp và cách phân tích

| Triệu chứng | Nguyên nhân đáng kiểm tra | Cách xác minh và khắc phục |
|---|---|---|
| `UnsupportedClassVersionError` hoặc lỗi class version | Runtime Java quá cũ hoặc không tương thích với mã ứng dụng | Xác định JVM mà service chạy, đối chiếu ma trận phiên bản |
| `exec format error` khi start container | Image hoặc binary không khớp CPU architecture | Kiểm tra `uname -m`, `docker manifest inspect`, Pod/node platform |
| `java: command not found` trên Docker host | Host không cài Java, nhưng image có thể đã bundled | Kiểm tra image/runtime thực tế trước khi kết luận |
| `java -version` đúng nhưng Nexus không chạy | Service dùng Java khác, sai quyền hoặc còn lỗi cấu hình | Kiểm tra launcher, `APP_JAVA_HOME`/override, unit và startup log |
| `Permission denied` trên data/work directory | Tài khoản service hoặc UID container không có quyền ghi | Kiểm tra ownership, mount/volume, runAsUser, filesystem permissions |
| JVM `OutOfMemoryError` hoặc Pod `OOMKilled` | Giới hạn RAM không đủ, cấu hình heap/resource limits không phù hợp | So sánh heap và memory limit, workload, log và metric |
| `Too many open files` | File descriptor limit thấp | Kiểm tra giới hạn **process thực**, systemd/container và nhu cầu tải |
| Nexus boot được nhưng proxy repo lỗi TLS | Runtime/truststore mới thiếu chứng chỉ CA nội bộ | Kiểm tra chain chứng chỉ và truststore đang dùng; bổ sung CA hợp lệ |
| Image pull thất bại | Tag sai, không có platform, registry auth hoặc mạng | Xem event/pull error; đối chiếu tag, digest, manifest và registry |
| Service không thể truy cập DB hoặc dữ liệu cũ | DB version/migration chưa phù hợp khi nâng Nexus | Dùng hướng dẫn upgrade/migration theo mốc phiên bản nguồn/đích |
| Maven/npm/Docker không tải được artifact sau cài | Cổng, DNS, TLS, reverse proxy, permission hoặc repository configuration | Kiểm thử riêng từng client qua endpoint Nexus đã cấu hình |

**Phân biệt lỗi cài đặt và lỗi package manager:** khi Nexus mở được UI nhưng Maven/npm/Docker không resolve artifact, nguyên nhân có thể nằm ở cấu hình repository, credentials hoặc reverse proxy. Không tự động quy lỗi đó cho Java version nếu tiến trình JVM và các health check vẫn ổn định.

## 12. Quy trình thực hành preflight hoàn chỉnh

**Tình huống:** Đội DevOps cần triển khai Nexus Repository cho ba hệ sinh thái Maven, npm và Docker, chạy bằng container trên cụm Kubernetes có node `amd64` và `arm64`. Sau khi cài, Nexus sẽ cung cấp hosted repository cho CI publish, proxy repository để cache upstream, và group repository để các nhóm ứng dụng tải dependency. Nhóm cũng muốn đặt retention policy, giới hạn quyền truy cập và lên kế hoạch backup.

### Bước A — Chốt phiên bản và nguồn tải

Điền:

```text
TARGET_PRODUCT    = Sonatype Nexus Repository (self-hosted)
TARGET_VERSION    = <exact-version>
EDITION           = <community/pro/...>
DEPLOYMENT        = <native/docker/kubernetes>
PACKAGE_OR_IMAGE  = <exact-filename-or-tag>
IMAGE_DIGEST      = <sha256... nếu dùng image>
REFERENCE_DOCS    = <system-requirements + java-matrix + release-notes>
```

Ở cuối bước này, người khác có thể tải đúng artifact đã chọn; không còn giá trị mơ hồ như “Nexus mới nhất”.

### Bước B — Kiểm tra OS và kiến trúc

Trên host/container node thích hợp, ghi lại `uname -s`, `uname -m`, `/etc/os-release` và `getconf LONG_BIT`; với Windows/macOS dùng lệnh ở mục 5–6. Đối với Kubernetes, xuất danh sách node và kiến trúc; đối chiếu với manifest image của đúng tag.

**Điều kiện đạt:** gói hoặc image có bản dành cho OS/CPU được chọn, không bị phụ thuộc vào giả lập chưa xác minh.

### Bước C — Xác định Java hiệu lực

Xem ma trận Java cho **TARGET_VERSION**, rồi xác định Java lấy từ bundled runtime hay external JVM. Nếu external JVM, ghi đầy đủ `java.version`, `java.home`, vendor và `os.arch`. Nếu bundled, ghi gói image/installer và kết quả kiểm tra JVM sau startup.

**Điều kiện đạt:** Java thực tế chạy Nexus khớp ma trận hỗ trợ của Sonatype và được cấu hình để tự khởi động ổn định khi reboot/rollout.

### Bước D — Kiểm tra khả năng vận hành

Đối chiếu CPU, RAM, dung lượng filesystem, tốc độ đĩa, user/permissions, file limits, network/TLS, database và backup strategy với System Requirements cùng quy mô tải dự kiến. Ghi rõ vùng dữ liệu: installation directory, working/data directory, blob store, database và nơi backup.

**Điều kiện đạt:** nền tảng đủ tài nguyên và quyền để chạy workload mong đợi; có kế hoạch khi storage đầy hoặc node hỏng.

### Bước E — Smoke test trên môi trường thử nghiệm

Sau khi được cho phép cài trên staging:

1. Khởi động **đúng version, image digest và kiến trúc** sẽ dùng.
2. Kiểm tra tiến trình không lặp crash, log xác nhận khởi động hoàn tất, health check và phiên bản Nexus đúng.
3. Xác nhận bundled/external Java thực tế, giới hạn RAM và file descriptors.
4. Thử thao tác **đọc** một Maven dependency, một npm package và một Docker manifest qua các repository được cấu hình.
5. Thử **publish** bằng tài khoản CI vào hosted repository dành cho staging, đọc lại artifact, xác minh checksum/digest.
6. Kiểm tra quyền chỉ đọc, chính sách retention dự kiến, kết nối upstream và cơ chế backup/restore tương ứng với kiến trúc triển khai.

### Bước F — Lập báo cáo kết quả

| Hạng mục | Bằng chứng cần lưu | Trạng thái |
|---|---|---|
| Nexus version và release notes | Build/edition, nguồn tải, checksum/digest | PASS / BLOCKED / NEEDS_VERIFICATION |
| OS | Distro, version, kernel và trạng thái hỗ trợ | PASS / BLOCKED / NEEDS_VERIFICATION |
| CPU architecture | `uname -m` / Windows Architecture / node architecture | PASS / BLOCKED / NEEDS_VERIFICATION |
| Package/image platform | File gói, Docker manifest, tag/digest | PASS / BLOCKED / NEEDS_VERIFICATION |
| Java runtime | Java Compatibility Matrix, bundled/external, runtime thực tế | PASS / BLOCKED / NEEDS_VERIFICATION |
| RAM/CPU/disk | Lệnh đo host và resource limits của workload | PASS / BLOCKED / NEEDS_VERIFICATION |
| OS permissions và file limits | User/UID, ownership, service/container limits | PASS / BLOCKED / NEEDS_VERIFICATION |
| Storage/DB và backup | Volume, blob store, DB, restore-test plan | PASS / BLOCKED / NEEDS_VERIFICATION |
| Maven/npm/Docker smoke test | Log đã ẩn credentials, URLs và mã trạng thái | PASS / BLOCKED / NEEDS_VERIFICATION |

Không ghi `PASS` khi chưa có bằng chứng thực tế, đặc biệt ở mục image architecture và Java đang chạy. Nếu một bước phụ thuộc tài liệu của version cụ thể chưa được xác minh, dùng `NEEDS_VERIFICATION` để chặn việc chuyển production cho đến khi hoàn tất.

## 13. Checklist trước khi triển khai production

- [ ] Đã chọn chính xác Nexus version, edition, kênh phân phối, tag/digest và lưu release notes.
- [ ] Đã kiểm tra OS, kernel, bản phân phối, kiến trúc CPU và loại gói cài tương ứng.
- [ ] Đã xác minh các mốc Java cho phiên bản đích, phân biệt bundled với external JVM.
- [ ] Đã xác minh JVM **thực tế** mà Nexus service/container chạy; không chỉ dựa vào `java -version` của host.
- [ ] Đã xác minh Docker manifest và node architecture nếu triển khai container/Kubernetes.
- [ ] Đã đánh giá CPU, RAM, disk, inode/file descriptor, user và quyền ghi dữ liệu.
- [ ] Đã đối chiếu database, cấu trúc storage, backup/restore và các yêu cầu migration khi nâng cấp.
- [ ] Đã chuẩn bị TLS/DNS/port/proxy để Nexus phục vụ Maven, npm và Docker registry.
- [ ] Đã smoke test trên staging với artifact thử nghiệm, quyền CI phù hợp và dữ liệu có thể phục hồi.
- [ ] Đã lưu biên bản preflight với trạng thái, bằng chứng, người xác nhận và thời điểm kiểm tra.

## 14. Câu hỏi tự đánh giá

1. Máy Linux chạy `aarch64`, còn tag Docker chỉ có manifest `linux/amd64`. Cần đổi những gì để đạt yêu cầu?
2. Host báo `java -version` là Java 17, nhưng Nexus 3.87+ chạy bằng image chính thức. Có thể kết luận Nexus dùng Java 17 không? Cần kiểm tra thêm bằng chứng nào?
3. Vì sao máy chủ Nexus dùng Java 21 vẫn có thể lưu và phân phối artifact do CI build bằng Java 8/17?
4. Một Windows Service không khởi động dù Java 21 có trong `PATH` của tài khoản quản trị. Tại sao `java -version` của tài khoản đó chưa đủ để tìm nguyên nhân?
5. Khi nâng một máy Nexus chạy OrientDB từ bản cũ lên 3.87+, vì sao đổi Java và installer vẫn chưa đủ? Nêu những tài liệu/version gate cần tra.
6. Cụm Kubernetes gồm node `amd64` và `arm64`. Hãy nêu cách xác minh cùng một Nexus image tag có thể chạy trên những node mà Pod có khả năng được scheduling.

## 15. Nguồn tham khảo và cách cập nhật thông tin

Các nguồn chính thức cần mở lại trước mỗi đợt cài hoặc nâng cấp (đã đối chiếu cho bài học vào **30/11/2026**):

1. [Sonatype Nexus Repository System Requirements](https://help.sonatype.com/en/sonatype-nexus-repository-system-requirements.html): OS, Java, sizing, disk, file handles, storage và điều kiện vận hành.
2. [Java Runtime Compatibility Matrix](https://help.sonatype.com/en/java-compatibility-matrix.html): các phiên bản Java hỗ trợ cho từng dải Nexus Repository.
3. [Upgrade Nexus Repository Java Version](https://help.sonatype.com/en/upgrade-nexus-repository-java-version.html): runtime đóng gói, Java bên ngoài và cấu hình override.
4. [Sonatype Nexus Repository 3.87.0 Release Notes](https://help.sonatype.com/en/sonatype-nexus-repository-3-87-0-release-notes.html): mốc chuyển Java 21.
5. [Download Nexus Repository](https://help.sonatype.com/en/download.html): file native theo OS và kiến trúc CPU.
6. [Sonatype Container Deployment](https://help.sonatype.com/en/cloud-deployments.html) và [Docker Hub image tags](https://hub.docker.com/r/sonatype/nexus3/tags): nền tảng Linux `amd64`/`arm64` và tag image.
7. [Nexus Repository Upgrade Paths](https://help.sonatype.com/en/nexus-repository-upgrade-paths.html): các thay đổi cần xử lý khi vượt mốc release, bao gồm Java truststore.

**Ghi nhớ:** Một môi trường đạt yêu cầu cài đặt khi **Nexus version + gói phân phối + OS + CPU architecture + Java runtime thực tế + điều kiện vận hành** đều đã được kiểm tra cùng nhau. Lưu bằng chứng preflight giúp đội DevOps tránh lỗi khi khởi động, giữ ổn định registry Maven/npm/Docker và có cơ sở để đánh giá rủi ro trước mỗi đợt nâng cấp.
