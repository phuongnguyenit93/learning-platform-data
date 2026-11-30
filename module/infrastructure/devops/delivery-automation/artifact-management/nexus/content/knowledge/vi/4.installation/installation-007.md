# Tổ chức cấu hình môi trường và tham số JVM

> **Chương:** Cài đặt
> **Học phần:** `DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS`
> **Bối cảnh:** Sonatype Nexus Repository quản lý, phân phối và kiểm soát artifact Maven, npm, Docker và nhiều định dạng khác trong CI/CD. Cấu hình runtime phải bảo đảm dịch vụ khởi động ổn định, giữ được dữ liệu khi nâng cấp, xử lý tốt lượng truy cập và có thể phục hồi sau sự cố.

## 1. Mục tiêu và phạm vi

Sau khi hoàn thành bài, bạn có thể:

1. Phân biệt **cấu hình khởi động ứng dụng**, **tham số JVM**, **cấu hình vận hành Nexus** và **dữ liệu repository**; xác định nơi quản lý từng loại.
2. Tổ chức cấu hình cho Nexus Repository 3 khi cài trực tiếp trên Linux, chạy bằng Docker hoặc triển khai Kubernetes.
3. Giải thích ý nghĩa của `-Xms`, `-Xmx`, `-XX:MaxDirectMemorySize`, Java system properties và cách chúng liên quan đến giới hạn RAM của host/container.
4. Thực hiện thay đổi an toàn: kiểm kê → chuẩn bị → chỉnh cấu hình → khởi động → xác minh → khôi phục.
5. Chẩn đoán các lỗi do cấu hình JVM, đường dẫn dữ liệu, quyền ghi, secret và tài nguyên.

Bài tập trung vào Nexus Repository 3 chạy self-hosted. **Tên đường dẫn, file, image và cờ JVM có thể thay đổi theo phiên bản hoặc mô hình triển khai**. Trước khi áp dụng lên production, phải kiểm tra phiên bản, Java compatibility matrix, yêu cầu hệ thống và tài liệu cấu hình tương ứng. Những giá trị sizing trong bài là ví dụ phục vụ học tập, không phải khuyến nghị áp dụng đồng loạt.

## 2. Bốn lớp cấu hình cần tách biệt

Một cài đặt Nexus không có một “file cấu hình tổng” duy nhất. Cần tổ chức theo **nơi phát sinh**, **vòng đời** và **trách nhiệm** của mỗi lớp:

| Lớp | Ví dụ | Nơi thường quản lý | Cách thay đổi |
| --- | --- | --- | --- |
| **1. Môi trường chạy** | Phiên bản image/binary, systemd service, port mapping, DNS, TLS proxy, volume, CPU/RAM limit | OS, systemd, Docker Compose, Kubernetes/Helm, IaC | Triển khai hạ tầng và khởi động lại phù hợp |
| **2. JVM/bootstrap** | `-Xms`, `-Xmx`, direct memory, `-Dkaraf.data`, `-Djava.io.tmpdir`, JVM logging | `bin/nexus.vmoptions` cho archive; `INSTALL4J_ADD_VM_PARAMS` với Docker image mới | Thường cần khởi động lại process |
| **3. Ứng dụng Nexus** | Port và context path của ứng dụng, một số tính năng được cấu hình qua `nexus.properties` | `$NEXUS_DATA/etc/nexus.properties` (cấu hình ghi đè mặc định) | Theo yêu cầu từng thuộc tính, thường khởi động lại |
| **4. Trạng thái và nghiệp vụ** | Hosted/proxy/group repository, URL upstream, role/privilege, blob store, cleanup policy, scheduled tasks | Database/metadata do Nexus quản lý qua UI/API và backend liên quan | Thực hiện qua UI/API/cơ chế quản trị được hỗ trợ |

**Phân biệt quan trọng:** tham số JVM kiểm soát cách tiến trình Java chạy. Chúng không thay thế cấu hình repository; tạo `docker-hosted` hoặc đổi quyền publish thuộc lớp ứng dụng/nghiệp vụ. Ngược lại, việc tăng `-Xmx` sẽ không sửa được lỗi thiếu quyền đọc blob store hay Docker registry mapping sai.

```mermaid
flowchart TB
    IA["IaC / hệ điều hành / orchestration"] --> BOOT["Service, binary hoặc container image"]
    IA --> STORAGE["Volume, CPU/RAM, DNS và mạng"]
    JVM["JVM options và Java system properties"] --> BOOT
    BOOT --> NEXUS["Tiến trình Nexus Repository"]
    STORAGE --> NEXUS
    CFG["nexus.properties: cấu hình ứng dụng"] --> NEXUS
    NEXUS <--> META["Metadata/database: repository, role, policy"]
    NEXUS <--> BLOB["Blob store: artifact bytes"]
    CLIENT["Maven / npm / Docker / CI/CD"] <--> NEXUS
```

### 2.1. Cài đặt (installation) và dữ liệu (data)

Ở bản phân phối dạng archive, thư mục chương trình thường có các thành phần `bin/`, `etc/`, `system/`; thư mục dữ liệu mặc định thường là `sonatype-work/nexus3`. Trên Docker image chính thức, thư mục chương trình thường nằm ở `/opt/sonatype/nexus` và dữ liệu ở `/nexus-data`, cần gắn volume bền vững.

| Cấu phần | Mục đích | Điều cần giữ khi nâng cấp |
| --- | --- | --- |
| Bản cài đặt/image | Mã chạy và thành phần JVM/bootstrap của phiên bản hiện tại | Ghi nhận phiên bản, checksum/digest, thay bằng bản tương thích |
| Data directory | Cấu hình instance, log, trạng thái bền vững và nội dung lưu cục bộ | Backup/restore nhất quán, không mount nhầm |
| Database/blob store ngoài nếu có | Metadata hoặc artifact bytes trên dịch vụ lưu trữ riêng | Phải phối hợp backup/restore với data directory |
| Systemd/Compose/Helm manifest | Cách dịch vụ chạy, biến môi trường, secret mount, tài nguyên | Lưu trong kho cấu hình có review và lịch sử |
| Secrets và chứng chỉ | Thông tin đăng nhập, khóa mã hóa, TLS/keystore | Quản lý bằng secret store, bảo vệ quyền và khôi phục được |

**Không lưu artifact do CI xuất bản vào thư mục cài đặt** và không trông chờ dữ liệu còn nguyên khi xóa container chưa có volume.

## 3. Thứ tự xác định cấu hình có hiệu lực

Một tham số có thể xuất hiện ở nhiều nguồn khác nhau; không được giả định rằng mọi biến môi trường có thể ghi đè mọi thuộc tính Nexus. Thứ tự và cơ chế nạp phụ thuộc vào **loại tham số** và **cách đóng gói**:

1. **Binary/image, version và JDK:** chọn bản phân phối hoặc image được hỗ trợ; Java được bundle hoặc cung cấp theo cách mà phiên bản đó yêu cầu.
2. **Launcher của JVM:** đọc tham số từ nguồn bootstrap thực tế. Với cài đặt archive, thường là `$NEXUS_HOME/bin/nexus.vmoptions`. Với **Docker image Sonatype từ Nexus 3.78 trở đi**, cấu hình JVM dùng `INSTALL4J_ADD_VM_PARAMS` thay vì dựa vào `nexus.vmoptions` như các bản cũ.
3. **Mặc định ứng dụng:** file `$NEXUS_HOME/etc/nexus-default.properties` chứa một số giá trị mặc định. Sonatype khuyến nghị giữ mặc định đó nguyên vẹn.
4. **Ghi đè ứng dụng:** file `$NEXUS_DATA/etc/nexus.properties` khai báo các thuộc tính mà ứng dụng hỗ trợ và ghi đè giá trị tương ứng của `nexus-default.properties`.
5. **Trạng thái đã cấu hình trong Nexus:** repository, quyền, các scheduled task và các thiết lập lưu trong database được quản lý bằng UI/API. Không cố biểu diễn mọi thứ thành file `.properties`.

Ví dụ một hệ thống dùng reverse proxy để phục vụ `https://repo.example.internal`, trong khi Nexus lắng nghe nội bộ tại cổng 8081. Cổng container, proxy ingress và `application-port` là các tham số ở **những lớp khác nhau**. Nếu reverse proxy chuyển lưu lượng sai, thay `-Xmx` không giúp sửa lỗi `502 Bad Gateway`.

> **Phạm vi phiên bản:** Sonatype hiện mô tả dòng Nexus Repository tự quản lý chạy với Java 21 và các bản từ 3.78 bao gồm JVM được cung cấp cùng sản phẩm; các bản cũ có yêu cầu khác. Việc đổi `JAVA_HOME` không tự đảm bảo launcher dùng Java đó. Cần xác minh đường dẫn Java/JDK đang có hiệu lực theo đúng phiên bản và image.

## 4. Tổ chức cấu hình trên máy Linux hoặc VM

### 4.1. Bố trí thư mục tham khảo

```text
/opt/nexus/
  nexus-3.x.y/                 # Chương trình cho một phiên bản
  current -> nexus-3.x.y/     # Symlink dùng cho service (nếu thiết kế như vậy)

/srv/nexus-data/              # Dữ liệu bền vững, storage phù hợp
  etc/nexus.properties        # Cấu hình ứng dụng (nếu sử dụng)
  log/                        # Log
  tmp/                        # Dữ liệu tạm
  ...                         # Metadata/blob tùy backend

/etc/systemd/system/nexus.service  # Định nghĩa dịch vụ
```

Tất cả đường dẫn trên chỉ là **ví dụ thiết kế**, không chứng minh máy thực tế có cùng cấu trúc. Nên dùng đường dẫn tuyệt đối cho data, log và tmp khi vận hành nhiều version. Đặt dữ liệu trên filesystem có backup, dung lượng, I/O và phân quyền riêng; chương trình trên đường dẫn có thể cập nhật qua quy trình release.

### 4.2. File JVM: `bin/nexus.vmoptions`

Ở bản cài archive sử dụng `nexus.vmoptions`, **mỗi tham số JVM chiếm một dòng**. Ví dụ dưới đây mô tả một instance được cấp đủ RAM, với đường dẫn data tùy chỉnh:

```text
-Xms4g
-Xmx4g
-XX:MaxDirectMemorySize=2g
-Dkaraf.data=/srv/nexus-data
-Dkaraf.log=/srv/nexus-data/log
-Djava.io.tmpdir=/srv/nexus-data/tmp
-Djava.util.prefs.userRoot=/srv/nexus-data/javaprefs
```

Đây là **trích đoạn minh họa**, không phải toàn bộ `nexus.vmoptions` của một bản phân phối. Khi triển khai, **giữ các cờ bootstrap bắt buộc của phiên bản hiện hành** và chỉ sửa các dòng cần thiết, sau khi đã có bản sao cấu hình. Không thay nguyên file gốc bằng bảy dòng mẫu này.

Giải thích:

- `-Xms4g`: heap Java ban đầu 4 GiB (theo cách JVM hiểu đơn vị).
- `-Xmx4g`: giới hạn heap Java tối đa 4 GiB. Sonatype khuyến nghị `-Xms` bằng `-Xmx`.
- `-XX:MaxDirectMemorySize=2g`: giới hạn direct memory, khác với heap; thường phục vụ thao tác I/O và buffer.
- `-Dkaraf.data`: chỉ ra data directory của instance.
- `-Dkaraf.log`: vị trí log của runtime.
- `-Djava.io.tmpdir`: thư mục tạm Java; phải tồn tại, còn dung lượng và có quyền phù hợp.
- `-Djava.util.prefs.userRoot`: vị trí Java preferences. Trong một số triển khai có license, cần lưu vùng này trên storage bền vững.

**Không tùy tiện xóa những dòng `-D...` khác:** launcher, Karaf, logging và các module Nexus có thể phụ thuộc vào chúng. Sau khi thay đổi `karaf.data`, cần đối chiếu cả đường dẫn log, tmp, storage và backend đang được cấu hình, đồng thời kiểm tra quyền trước khi khởi động.

### 4.3. File ứng dụng: `$NEXUS_DATA/etc/nexus.properties`

Ví dụ phần thiết lập ứng dụng:

```properties
# /srv/nexus-data/etc/nexus.properties
application-port=8081
nexus-context-path=/
```

Nếu tổ chức cung cấp URL public qua reverse proxy/ingress, hãy xử lý domain, TLS và routing theo cấu hình mạng tương ứng. Không sửa `$NEXUS_HOME/etc/nexus-default.properties` làm nơi lưu cấu hình môi trường, vì bản cài đặt mới có thể thay thế file đó.

File `nexus.properties` có thể chưa chứa nhiều khóa trước khi bạn cấu hình tùy biến. **Chỉ đưa vào những thuộc tính có tài liệu hỗ trợ cho phiên bản đang dùng**; không mặc định mọi tùy chọn cấu hình Nexus đều được khai báo bằng file này.

### 4.4. Tài khoản dịch vụ và startup

Nexus nên chạy bằng **tài khoản hệ điều hành riêng** với quyền tối thiểu; data directory, log và tmp phải cho tài khoản đó đọc/ghi. Những cài đặt dùng systemd cần lưu rõ `User`, `Group`, `WorkingDirectory` và đường dẫn `ExecStart`; có thể có file runtime như `nexus.rc` tùy phiên bản/cách cài.

Để kiểm kê dịch vụ đang chạy:

```bash
# Đọc đơn vị systemd, gồm các override được cài đặt.
systemctl cat nexus

# Đọc cấu hình JVM của bản archive, nếu đây đúng là đường dẫn cài đặt.
grep -E '^-Xms|^-Xmx|^-XX:MaxDirectMemorySize=|^-Dkaraf.data=|^-Djava.io.tmpdir=' \
  /opt/nexus/current/bin/nexus.vmoptions

# Kiểm tra quyền và dung lượng tại data dir ví dụ.
ls -ld /srv/nexus-data /srv/nexus-data/log /srv/nexus-data/tmp
df -h /srv/nexus-data
```

Các lệnh trên có tính kiểm tra **chỉ đọc**. Hãy thay đường dẫn theo kết quả kiểm kê; không kết luận `-Dkaraf.data` đang có hiệu lực chỉ từ một file nếu launcher/service có cơ chế ghi đè khác.

## 5. Docker: đưa JVM options vào cấu hình triển khai

Tài liệu Sonatype nêu rõ: từ **Nexus Repository 3.78**, Docker image không còn lấy tham số JVM theo cách cũ từ `nexus.vmoptions`; sử dụng `INSTALL4J_ADD_VM_PARAMS` để cấu hình. Trước khi làm theo hướng dẫn cũ, cần kiểm tra tag image đang chạy.

### 5.1. Ví dụ Compose có volume và JVM options

```yaml
services:
  nexus:
    image: sonatype/nexus3:VERSION_DA_KIEM_CHUNG
    restart: unless-stopped
    ports:
      - "8081:8081"
    environment:
      INSTALL4J_ADD_VM_PARAMS: >-
        -Xms4g -Xmx4g -XX:MaxDirectMemorySize=2g
        -Djava.util.prefs.userRoot=/nexus-data/javaprefs
    volumes:
      - nexus_data:/nexus-data

volumes:
  nexus_data:
```

Thay `VERSION_DA_KIEM_CHUNG` bằng tag/digest tồn tại và được tổ chức kiểm tra; ví dụ không thể chạy nguyên trạng nếu chưa thay placeholder. Với production nên pin image version/digest và kiểm soát cập nhật qua CI/CD/IaC.

Vùng `/nexus-data` phải là persistent volume và cho **UID/GID thực tế của process Nexus** ghi. Một số image Sonatype dùng UID 200, nhưng không suy ra UID này áp dụng cho mọi biến thể và security context; kiểm tra image đang dùng.

**Lưu ý dễ bỏ sót:** khi đặt `INSTALL4J_ADD_VM_PARAMS`, cần giữ `-Djava.util.prefs.userRoot=/nexus-data/javaprefs` (hoặc đường dẫn persistent tương đương) nếu môi trường/license yêu cầu. Việc ghi đè toàn bộ giá trị biến này bằng cặp `-Xms`/`-Xmx` có thể khiến preferences chuyển sang vị trí không bền vững, gây vấn đề license sau khi recreate container.

Ví dụ đọc cấu hình đang áp dụng mà không in token/secret:

```bash
# Đọc image, mount và memory limit đã cấu hình của container.
docker inspect nexus --format '{{.Config.Image}}'
docker inspect nexus --format '{{range .Mounts}}{{println .Source " -> " .Destination}}{{end}}'
docker inspect nexus --format '{{.HostConfig.Memory}}'

# Kiểm tra log khởi động.
docker logs --tail 100 nexus
```

Tránh dump toàn bộ environment hay `docker inspect` không chọn lọc vào log CI vì biến môi trường có thể chứa secret. Nếu chỉnh JVM options, cần **tạo lại container bằng cấu hình mới** theo quy trình triển khai; chỉ sửa file bên trong container sẽ không bền vững.

### 5.2. Những gì cần tách khỏi Docker image

- **Image:** phiên bản Nexus, runtime và thư viện của bản phân phối.
- **Persistent volume:** `/nexus-data`, dữ liệu và Java preferences cần giữ.
- **Environment/Compose:** các tham số JVM và lựa chọn vận hành mà image thực sự hỗ trợ.
- **Secret manager:** mật khẩu, key, credential kết nối các backend và TLS private key.
- **External backend (nếu có):** database/đích blob ngoài volume.

Docker environment **không phải API chung để tạo hosted/proxy/group repository**. Quyền, repository và pipeline publish vẫn cần quản lý bằng UI/API và các công cụ tự động hóa phù hợp.

## 6. Kubernetes: chia cấu hình thành image, resource, volume và secret

Kubernetes khiến process/pod có thể bị tạo lại; do đó phải ghi mọi cấu hình cần bền vững vào manifest/Helm chart và persistence phù hợp. Ví dụ một **đoạn thuộc tính container** (không phải Deployment/StatefulSet hoàn chỉnh):

```yaml
containers:
  - name: nexus
    image: sonatype/nexus3:VERSION_DA_KIEM_CHUNG
    env:
      - name: INSTALL4J_ADD_VM_PARAMS
        value: >-
          -Xms4g -Xmx4g -XX:MaxDirectMemorySize=2g
          -Djava.util.prefs.userRoot=/nexus-data/javaprefs
    resources:
      requests:
        cpu: "2"
        memory: 8Gi
      limits:
        cpu: "4"
        memory: 12Gi
    volumeMounts:
      - name: nexus-data
        mountPath: /nexus-data
volumes:
  - name: nexus-data
    persistentVolumeClaim:
      claimName: nexus-data-pvc
```

Ví dụ này có memory limit 12 GiB cho container để minh họa rằng **JVM heap 4 GiB + direct memory 2 GiB không chiếm toàn bộ ngân sách RAM**; nó không xác lập mức RAM phù hợp cho workload thực tế. CPU/memory request phục vụ lập lịch, limit là giới hạn runtime; số liệu phải chọn từ throughput, database backend, kích cỡ repository, benchmark và tài liệu version.

**ConfigMap và Secret:** ConfigMap phù hợp với cấu hình thông thường, Secret dành cho dữ liệu nhạy cảm. Nếu mount file `nexus.properties`, phải đảm bảo bạn không vô tình che mất nội dung thư mục `etc` cần thiết, đặc biệt khi dùng volume mount; xem xét `subPath` và quy tắc cập nhật tương ứng, hoặc dùng quy trình init đã được kiểm nghiệm. Nexus không tự hỗ trợ biến môi trường tùy ý như `APPLICATION_PORT` chỉ vì key đó tồn tại trong ConfigMap.

**Stateful deployment:** phải thiết kế PVC, storage class, permission/`fsGroup` (nếu tương thích image/storage), khả năng di chuyển pod, backup, shutdown và một writer. Không cho nhiều pod ghi vào cùng data directory trong kiến trúc không được Sonatype hỗ trợ; triển khai HA thực sự có yêu cầu riêng về edition, database, shared storage và phiên bản.

### Đọc manifest và trạng thái thực tế

```bash
kubectl -n artifacts get pod -o wide
kubectl -n artifacts describe pod nexus-0
kubectl -n artifacts get pvc
kubectl -n artifacts logs nexus-0 --tail=100
```

Đây là lệnh minh họa; thay namespace `artifacts` và pod `nexus-0` bằng tên thực tế. Kiểm tra lần lượt image, env, volumeMounts, `resources`, `securityContext`, event, OOMKilled, permission error và trạng thái PVC.

## 7. Hiểu bộ nhớ JVM trước khi chọn tham số

Mức RAM Nexus dùng **không chỉ là giá trị `-Xmx`**. Tiến trình Java tiêu thụ nhiều vùng:

| Vùng | Vai trò | Cách quan sát/điều chỉnh |
| --- | --- | --- |
| **Java heap** | Đối tượng Java, cache và hoạt động ứng dụng | `-Xms`, `-Xmx`; metric heap used/committed/max, GC |
| **Direct/off-heap** | Buffer ngoài heap, xử lý I/O và một số cấu trúc thư viện | `-XX:MaxDirectMemorySize`, native/direct memory metrics nếu có |
| **Metaspace và class metadata** | Metadata của các class/module Java | Quan sát native memory/metaspace, tránh đặt giới hạn tùy tiện |
| **Thread stack** | Stack của các thread, tăng theo số thread đang chạy | Thread count, stack, thread dump nếu cần |
| **JIT, mã native, library, overhead** | Vùng nhớ runtime và ứng dụng ngoài heap | RSS/container memory, metric JVM/native |
| **Page cache và hệ điều hành** | Buffer filesystem, network và dịch vụ nền trên host | RAM khả dụng của host, I/O, swap pressure |

### 7.1. Vai trò của từng cờ

```text
-Xms4g                        # Heap ban đầu
-Xmx4g                        # Heap tối đa; Sonatype khuyến nghị bằng Xms
-XX:MaxDirectMemorySize=2g    # Trần direct memory; không phải trần tổng RAM
```

Nếu đặt `-Xmx=8g` cho container giới hạn 8 GiB, tiến trình vẫn cần direct memory, metaspace, threads và những vùng native khác. Container có thể bị OOMKilled dù **JVM heap chưa chạm giới hạn**. Khi dùng backend PostgreSQL bên ngoài, cần xem cả năng lực của database, I/O và network; tăng heap không giải quyết độ trễ storage/upstream.

**Nguyên tắc sizing:**

1. Xác định memory limit/RAM khả dụng và tài nguyên của các workload khác trên host.
2. Đo throughput, số request đồng thời, loại repository, kích cỡ artifact, tần suất cleanup và khả năng của backend database/blob.
3. Chọn `-Xms` = `-Xmx` và giới hạn direct memory theo hướng dẫn Sonatype cho version/backend; **để chỗ cho native memory và hệ điều hành**.
4. Kiểm tra mức dùng thực khi tải Maven dependency, `npm ci`, Docker push/pull và các scheduled task chạy.
5. Thay đổi từng nhóm tham số có ghi nhận trước/sau; tránh suy luận “GC nhiều ⇒ cứ tăng heap”.

Theo tài liệu Memory Overview của Sonatype, hệ thống cần tính cả heap, direct memory và RAM vật lý, không sử dụng hết memory của host cho JVM; các cấu hình ví dụ của Sonatype thay đổi theo backend H2/PostgreSQL và quy mô triển khai.

### 7.2. Cgroup, CPU và garbage collection

Java hiện đại có khả năng nhận biết giới hạn container; tuy nhiên vẫn phải xác minh **cgroup memory/CPU limit thực tế** thay vì chỉ tin vào request ở manifest. Trên Kubernetes, memory request 8Gi và limit 12Gi không có nghĩa JVM được tự động cấu hình heap 8Gi; nếu đã chỉ định `-Xmx4g`, heap vẫn chịu giới hạn cờ đó.

Với JVM tương thích dòng hiện tại, không tùy tiện sao chép cờ GC của các bài hướng dẫn Java 8 cũ; cờ có thể lỗi thời, không được hỗ trợ hoặc ảnh hưởng hiệu năng. Chỉ thay collector, thread/processor count hoặc các tùy chọn tinh chỉnh GC sau khi có dữ liệu GC pause, throughput, CPU throttling, bộ nhớ và khuyến nghị cho Java/Nexus tương ứng.

### 7.3. Khi nào nghĩ đến OOM và GC?

| Quan sát | Khả năng cần kiểm tra | Hành động phù hợp |
| --- | --- | --- |
| `java.lang.OutOfMemoryError: Java heap space` | Heap thiếu hoặc giữ tham chiếu bất thường | Phân tích heap/GC, cân đối `-Xmx`, tìm tác vụ gây áp lực |
| `OutOfMemoryError: Direct buffer memory` | Trần direct memory hoặc nhu cầu buffer cao | Xem direct memory, workload, cờ `MaxDirectMemorySize` và giới hạn RAM |
| Container `OOMKilled`, exit code 137 | Tổng memory vượt cgroup limit | So sánh container memory/RSS với heap, direct và native; kiểm tra limit |
| GC pause kéo dài, ứng dụng chậm | Heap pressure, promotion, I/O hay tải vượt mức | Đọc GC logs và CPU, thử trên staging trước khi chỉnh |
| JVM không khởi động, báo `Unrecognized VM option` | Cờ từ Java cũ không hỗ trợ hoặc sai cú pháp | Kiểm tra JDK đang chạy, version matrix, khôi phục cờ mặc định |
| Process bị OS kill nhưng không thấy `OutOfMemoryError` | OOM killer từ host/container | Đọc kernel events/cgroup events, log orchestration |
| Log hoặc heap dump làm đầy disk | File chẩn đoán không được giới hạn/rotation | Áp retention và dung lượng riêng; bảo vệ dữ liệu nhạy cảm |

## 8. Các Java system properties thường gặp

Phân biệt **JVM flag** (`-Xms`, `-XX:...`) với **Java system property** (`-Dkey=value`). Cả hai có thể được đưa vào launcher; nhưng không phải mọi `-D` đều là thuộc tính Nexus công khai hoặc nên điều chỉnh.

| Property | Mục đích | Lưu ý khi cấu hình |
| --- | --- | --- |
| `-Dkaraf.data=/...` | Đường dẫn data directory trong cài đặt dùng Karaf/bootstrap tương ứng | Xác minh vị trí hiện hành trước khi di chuyển; tránh khởi tạo nhầm instance rỗng |
| `-Dkaraf.log=/...` | Đường dẫn log runtime | Tài khoản chạy phải ghi được |
| `-Djava.io.tmpdir=/...` | Thư mục tạm Java | Cần đủ dung lượng, không cấu hình mount cấm thao tác cần thiết |
| `-Djava.util.prefs.userRoot=/...` | Java preferences (có thể chứa thông tin liên quan license) | Ưu tiên vị trí persistent; yêu cầu file locking hoạt động |
| `-Dnetworkaddress.cache.ttl=5` | Điều chỉnh thời gian cache DNS của JVM trong một số môi trường cloud | Chỉ áp dụng theo hướng dẫn và nhu cầu failover DNS |
| `-Djavax.net.ssl.trustStore=/...` | Chỉ định truststore của JVM nếu bắt buộc dùng cấu hình TLS tùy chỉnh | Phải bảo vệ quyền và xác minh với phiên bản Java đang chạy |

**Đường dẫn tmp:** Sonatype lưu ý Nexus có thể cần thực thi/load thư viện từ thư mục tạm; mount có `noexec` có thể gây lỗi `UnsatisfiedLinkError`. Tránh thao tác trực tiếp các file do ứng dụng tạo trong `tmp` để “giải phóng dung lượng”; xử lý theo chính sách bảo trì hỗ trợ.

**DNS caching:** trường hợp dùng external database có endpoint đổi IP khi failover, TTL cache dài có thể làm chậm nối lại. Đặt TTL ngắn là giải pháp có tình huống áp dụng, không phải yêu cầu bắt buộc cho mọi instance.

**Secret qua property:** một số version hỗ trợ `NEXUS_SECRETS_KEY_FILE` hoặc `nexus.secrets.file` để trỏ tới key mã hóa trong file riêng. Chỉ cấp **đường dẫn đến file key** qua cấu hình không nhạy cảm; nội dung key phải được bảo vệ qua secret store và đưa vào kế hoạch backup/restore.

## 9. Logging, heap dump và khả năng quan sát

Các chỉ số cần theo dõi cho Nexus phục vụ CI/CD gồm:

- Sức khỏe endpoint, tỷ lệ 4xx/5xx, response time, throughput và thất bại publish/download.
- JVM heap used/max, GC count/time/pause, direct memory (nếu expose), số thread, CPU và tiến trình khởi động lại.
- RSS/working set, OOMKilled, CPU throttling của container và filesystem usage/inode.
- Data directory, blob store, database latency và log ứng dụng; sự cố upstream proxy có thể trông giống lỗi hiệu năng JVM.

### 9.1. Ví dụ bật GC logging có giới hạn

Với Java hiện đại dùng Unified JVM Logging, có thể cân nhắc dòng **tham khảo** sau nếu phiên bản JDK hỗ trợ:

```text
-Xlog:gc*,safepoint:file=/srv/nexus-data/log/gc.log:time,uptime,level,tags:filecount=5,filesize=20M
```

Thay đường dẫn theo môi trường, ví dụ container dùng `/nexus-data/log/gc.log`. Thư mục log phải được tạo và ghi được **ngay trong giai đoạn JVM khởi động**; cấu hình sai đường dẫn có thể khiến JVM không lên. File rotation giúp giảm rủi ro đầy đĩa, nhưng vẫn cần chính sách giữ log và giám sát.

### 9.2. Heap dump khi OutOfMemoryError

Hai cờ thường gặp ở JVM tương thích:

```text
-XX:+HeapDumpOnOutOfMemoryError
-XX:HeapDumpPath=/srv/nexus-data/log
```

Heap dump có thể lớn gần bằng heap, chứa object, token hoặc dữ liệu nhạy cảm. Chỉ bật khi đã cân đối dung lượng, quyền truy cập và quy trình thu thập/xóa an toàn. Đừng mặc định bật tất cả debug flags cho production; chi phí I/O và log có thể làm tình trạng xấu đi.

## 10. Cấu hình theo môi trường dev, staging và production

Tách **thông số có thể version-control** khỏi **secret**, đồng thời tách mặc định chung khỏi phần đặc thù môi trường.

| Nhóm cấu hình | Dev | Staging | Production |
| --- | --- | --- | --- |
| Nexus image/version | Phiên bản thử nghiệm rõ ràng | Phiên bản chuẩn bị triển khai | Phiên bản/digest đã được phê duyệt |
| CPU/RAM và JVM sizing | Tài nguyên vừa đủ bài thử | Gần profile production để benchmark | Theo tải đo được, có reserve và giám sát |
| Data/volume | Persistent nếu muốn giữ bài thực hành | Storage tái lập, backup để diễn tập | Storage bền vững, có backup/restore, RPO/RTO |
| Domain/TLS | Host kiểm thử | DNS/ingress staging | Domain chính thức, TLS và reverse proxy được quản lý |
| Secret/key | Tài khoản và secret riêng | Tài khoản và secret riêng | Secret store, rotate, quyền tối thiểu |
| Repository/privileges | Repository phục vụ thử nghiệm | Kiểm tra phát hành và tích hợp | Quy tắc read/publish/retention đã duyệt |
| Logging/metrics | Dễ gỡ lỗi | Kiểm chứng metric/alert | Logging có retention, alert và dashboard |

Một bố cục IaC có thể giữ **base + môi trường** trong source control, ví dụ `base/`, `staging/`, `production/`. Nhưng thứ được quản lý phải là **manifest thực tế và secret references**, không phải đẩy mật khẩu/khóa vào repository. Mỗi thay đổi nên gắn với commit, người review, bản image và kết quả kiểm thử staging để phân tích drift.

### Những giá trị cần version-control

- Phiên bản/digest Nexus được phê duyệt và release note/upgrade path liên quan.
- CPU/memory request/limit, JVM options, filesystem mappings, port/ingress và volume definitions.
- Chỉ dẫn tới secret/keys (không chứa giá trị nhạy cảm).
- Quy trình health checks, log/monitoring, backup/restore, shutdown và rollback.

### Những giá trị phải được bảo vệ

- Mật khẩu quản trị, token CI publish, tài khoản database, TLS private key, encryption key.
- File heap dump, log chứa credential, dữ liệu audit theo chính sách.
- Truy cập để thay đổi `nexus.properties`, runtime environment và storage backend.

Không commit nguyên file `.env` chứa credential; cần mã hóa hoặc tham chiếu từ hệ thống quản lý secret. Tránh lộ secret bằng cách in toàn bộ environment hoặc tham số command line trong log pipeline.

## 11. Quy trình thay đổi tham số JVM có kiểm soát

Ví dụ: Nexus phục vụ Maven, npm và Docker có nhiều lỗi `OOMKilled` khi đồng thời Docker push và chạy cleanup task. Quản trị viên định điều chỉnh sizing.

### Bước 1: Xác nhận hiện trạng

Ghi nhận **phiên bản và cách cài** (archive hoặc image), JDK có hiệu lực, `-Xms`, `-Xmx`, direct memory, memory limit/RAM host, CPU, file data/log, backend metadata/blob. Kiểm tra graph heap, RSS, OOM events, GC, request rate, thời điểm cleanup và log thực tế. Nếu chỉ thấy lỗi từ reverse proxy, chưa đủ bằng chứng để tăng heap.

### Bước 2: Chọn cấu hình và đánh giá tác động

Ước lượng nhu cầu heap/direct/native trong giới hạn cho phép. Xác định liệu tăng RAM/limit trên node có cần thiết trước khi tăng heap. Kiểm tra JVM flags của Java được hỗ trợ; tránh cờ không có trong phiên bản mới. Lưu bản cấu hình cũ trong Git/IaC và có lịch sử thay đổi.

### Bước 3: Kiểm tra khả năng bảo vệ dữ liệu

Kiểm chứng mount data directory, backup/restore và trạng thái database/blob. Với Nexus là thành phần phục vụ hàng loạt pipeline, lên lịch hoặc phối hợp giảm ghi/publish trong cửa sổ khởi động lại. Tham số JVM thường áp dụng khi khởi động; cập nhật ConfigMap hoặc Compose mà không restart/recreate có thể chưa thay tiến trình.

### Bước 4: Triển khai ở staging rồi production

Áp thay đổi đúng tầng:

- Archive: sửa `bin/nexus.vmoptions` theo cách triển khai đã version-control; chỉ những cờ cần thay.
- Docker 3.78+: chỉnh `INSTALL4J_ADD_VM_PARAMS` trong Compose/manifest và tạo lại container với volume đúng.
- Kubernetes: chỉnh env/resources trong manifest/Helm values tương thích với chart đang dùng; rollout/restart đúng cách và xác minh PVC.

Giữ đường dẫn Java preferences trên volume, không để secret trong file ứng dụng hoặc log command. Trong production, có thể cần backup/maintenance trước thao tác nếu thay đổi ảnh hưởng quá trình startup hoặc backend.

### Bước 5: Xác minh sau thay đổi

- Process khởi động được, không có `Unrecognized VM option`, `Could not reserve enough space`, `Permission denied` hoặc lỗi tạo log/temporary file.
- Data/repository/role vẫn hiện đúng; Maven tải/publish thử theo quyền, npm cài package thử, Docker pull/push tại endpoint phù hợp.
- Metric JVM thể hiện heap/direct mới, container không OOMKilled, GC và latency được đo lại dưới workload tương đương.
- Thời gian khởi động, disk usage, JVM log và cảnh báo vẫn trong ngưỡng.

### Bước 6: Rollback có điều kiện

Nếu chỉ thay đổi cờ JVM mà không thay version/schema dữ liệu, có thể phục hồi manifest/cấu hình cũ và khởi động lại theo quy trình. Nếu đồng thời **nâng cấp binary/image hoặc migration database**, quay về cờ cũ không đồng nghĩa rollback toàn bộ hệ thống: cần phương án downgrade/restore được Sonatype hỗ trợ. Không cho hai Nexus độc lập cùng ghi một data directory để “so sánh nhanh”.

## 12. Bảng lỗi thường gặp và cách điều tra

| Triệu chứng | Nguyên nhân thường gặp | Kiểm tra ưu tiên |
| --- | --- | --- |
| Chỉnh `nexus.vmoptions` trong Docker mới nhưng heap không đổi | Image 3.78+ dùng `INSTALL4J_ADD_VM_PARAMS` | Tag image, env lúc container khởi tạo, JVM runtime |
| JVM báo `Unrecognized VM option` | Sai cú pháp/cờ cũ không hỗ trợ trên JDK hiện hành | Đối chiếu Java compatibility, cờ bootstrap, log startup |
| `Could not reserve enough space for object heap` | Heap lớn hơn bộ nhớ khả dụng hoặc giới hạn hệ thống | `-Xmx`, RAM/limit, native memory, không gian địa chỉ |
| Pod `OOMKilled` hoặc Docker exit 137 | Tổng memory vượt container/host, không chỉ heap | Container limit, RSS, heap/direct, backend I/O và tải |
| Log JVM không được tạo | Sai đường dẫn, thiếu permission, log path không tồn tại | UID/GID, directory, cờ JVM logging, volume |
| Lỗi `UnsatisfiedLinkError` khi startup | `tmp` không ghi/thực thi được, ví dụ mount `noexec` | `-Djava.io.tmpdir`, mount flags, log, ownership |
| Sau recreate mất license/preferences | Java preferences đặt trên storage tạm hoặc mất file locking | `java.util.prefs.userRoot`, volume persistent và filesystem |
| Nexus mở thành instance mới, repository trống | `karaf.data` hoặc volume data sai | Data dir có hiệu lực, mount/PVC, bản backup |
| Nexus lắng nghe đúng cổng nhưng truy cập ngoài bị `502` | Reverse proxy/ingress/network sai | Backend service, liveness, upstream port, TLS/routing |
| Build/publish chậm dù heap còn nhiều | Storage latency, upstream chậm, thread/CPU contention | Cache/proxy, I/O, CPU throttling, GC, network |
| Lỗi không mở được database/blob | Permission, storage đầy hoặc backend mất kết nối | Mount, UID/GID, disk/inode, external DB/blob |
| Thay `nexus-default.properties` rồi mất cấu hình khi upgrade | Ghi cấu hình môi trường vào file thuộc bản cài đặt | Chuyển override được hỗ trợ sang data dir, kiểm tra rollback |

**Quy tắc xử lý:** tìm evidence ở **log → process/JVM → container/host → data dir → backend → endpoint client** theo dấu hiệu cụ thể. Không xóa `db` hoặc `blobs` để “sửa nhanh”, không dọn `tmp` khi ứng dụng đang ghi và không đổi quyền recursive trên toàn bộ volume khi chưa biết nguyên nhân.

## 13. Bài tập tình huống

### Tình huống A: Heap không đổi sau khi deploy lại Docker

Đội vận hành chạy Nexus 3.9x bằng Docker, đã mount `/nexus-data`. Họ chỉnh `/opt/sonatype/nexus/bin/nexus.vmoptions` bên trong container, đổi `-Xmx` từ 4 GiB thành 6 GiB rồi recreate. Sau đó log vẫn cho thấy thiết lập cũ.

**Câu hỏi:** Vì sao, và sửa bằng cách nào?

<details>
<summary>Gợi ý đáp án</summary>

Các Docker image Nexus từ 3.78 trở đi dùng `INSTALL4J_ADD_VM_PARAMS` để thiết lập JVM; chỉnh file trong lớp filesystem container cũng không bền vững khi recreate. Chỉnh env ở Compose/Kubernetes hoặc cơ chế deploy chính thức, giữ `-Djava.util.prefs.userRoot` trỏ vào persistent storage, cân đối RAM/limit đủ cho heap + direct + native, recreate và xác minh JVM thực sự nhận giá trị mới.

</details>

### Tình huống B: Cấu hình JVM 8 GiB làm container 8 GiB liên tục OOMKilled

Container có memory limit 8 GiB. Quản trị viên đặt `-Xms8g`, `-Xmx8g` và `-XX:MaxDirectMemorySize=2g` để tăng hiệu năng.

**Câu hỏi:** Vấn đề nằm ở đâu?

<details>
<summary>Gợi ý đáp án</summary>

Heap tối đa đã bằng toàn bộ memory limit, trong khi process còn dùng direct memory và nhiều vùng native khác. Container có thể bị OOM killer dừng trước khi heap đạt 8 GiB. Cần sizing lại cả heap, direct, native và container/host limit theo workload và khuyến nghị Sonatype; không thể chỉ tăng heap mà giữ nguyên limit.

</details>

### Tình huống C: Restart Kubernetes làm Nexus thiếu license

Pod mới giữ nguyên image và PVC cho `/nexus-data` nhưng thông tin license không còn ổn định sau khởi động. Env `INSTALL4J_ADD_VM_PARAMS` chỉ còn `-Xms4g -Xmx4g -XX:MaxDirectMemorySize=2g`.

**Câu hỏi:** Thiết lập nào cần xem xét?

<details>
<summary>Gợi ý đáp án</summary>

Kiểm tra Java preferences path. Khi ghi đè env mà bỏ `-Djava.util.prefs.userRoot=/nexus-data/javaprefs`, preferences có thể nằm ngoài volume và bị mất hoặc không ghi được. Xác minh filesystem hỗ trợ file locking, quyền của process và hướng dẫn persistence license theo phiên bản; bổ sung tham số phù hợp rồi khởi động lại đúng quy trình.

</details>

### Tình huống D: Thay `application-port` nhưng reverse proxy vẫn 502

Bạn đặt `application-port=8082` trong `nexus.properties` của Nexus, rồi restart ứng dụng. Reverse proxy đang chuyển đến 8081, còn Docker/Kubernetes service tiếp tục mapping 8081.

**Câu hỏi:** Cần đồng bộ gì?

<details>
<summary>Gợi ý đáp án</summary>

Port mà tiến trình Nexus lắng nghe, port container/service được expose, mapping từ ingress/reverse proxy và health check phải thống nhất. Chỉ đổi property của ứng dụng không tự đổi port forwarding/mapping. Nếu không có lý do đổi port nội bộ, giữ mặc định 8081 và chỉnh routing bên ngoài; luôn xác minh endpoint trực tiếp rồi kiểm tra từng lớp.

</details>

## 14. Checklist trước khi đưa cấu hình vào production

- [ ] Đã xác định version/edition, yêu cầu Java và cơ chế nạp JVM options thực tế của hình thức cài đặt.
- [ ] Không sửa file mặc định của bản phân phối để lưu các override ứng dụng; `nexus.properties` dùng đúng vị trí được hỗ trợ.
- [ ] `-Xms` bằng `-Xmx`, direct memory được cân đối cùng native memory và RAM/container limit.
- [ ] Đường dẫn `karaf.data`, `java.io.tmpdir`, log và Java preferences được xác nhận có hiệu lực, ghi được, có dung lượng và storage phù hợp.
- [ ] Docker/Kubernetes dùng image đã pin version/digest, mount persistent `/nexus-data` và kiểm tra UID/GID/PVC.
- [ ] Đã dùng secret manager cho credential/key và không in secret qua environment/log.
- [ ] Có backup/restore nhất quán cả data directory và database/blob ngoài (nếu có).
- [ ] Có metric JVM, GC, process RSS, resource usage, filesystem, throughput và cảnh báo lỗi.
- [ ] Đã kiểm tra download/publish Maven, npm, Docker sau thay đổi cấu hình.
- [ ] Có phương án rollback cho thay đổi config và quy trình riêng cho upgrade/migration.
- [ ] Thay đổi được review, version-control trong IaC và kiểm thử với môi trường staging.

## 15. Tài liệu tham khảo

Các tài liệu chính thức dưới đây nên được đối chiếu với phiên bản Nexus và JDK đang triển khai:

1. [Sonatype — Configuring the Runtime Environment](https://help.sonatype.com/en/configuring-the-runtime-environment.html): `nexus.vmoptions`, `nexus.properties`, data/tmp directory, JVM options và khác biệt Docker image từ 3.78.
2. [Sonatype — Nexus Repository Memory Overview](https://help.sonatype.com/en/nexus-repository-memory-overview.html): heap, direct memory, RAM và sizing theo backend.
3. [Sonatype — System Requirements](https://help.sonatype.com/en/sonatype-nexus-repository-system-requirements.html): Java và yêu cầu hạ tầng phiên bản hiện hành.
4. [Sonatype — Install Self-Hosted Nexus Repository](https://help.sonatype.com/en/install-nexus-repository.html): lưu trữ bền vững và Java preferences khi triển khai container/Kubernetes.
5. [Sonatype — Docker Nexus 3 README](https://github.com/sonatype/docker-nexus3/blob/main/README.md): mount `/nexus-data`, user và `INSTALL4J_ADD_VM_PARAMS`.
6. [Sonatype — Directories](https://help.sonatype.com/en/directories.html): thư mục cài đặt, data directory, log, tmp, DB và blob store.

**Ghi nhớ:** Tổ chức cấu hình Nexus cần tách bốn trách nhiệm: runtime/hạ tầng, tham số JVM, thuộc tính ứng dụng và trạng thái repository. Một cấu hình tốt phải tái lập được từ IaC, lưu dữ liệu bền vững, giữ secret an toàn, phân bổ RAM đúng cho toàn bộ process và có phương án kiểm chứng sau mỗi lần deploy.
