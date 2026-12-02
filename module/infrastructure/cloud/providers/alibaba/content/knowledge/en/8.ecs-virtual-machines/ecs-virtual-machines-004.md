# Khởi tạo máy chủ bằng user data và cloud-init trên Alibaba Cloud ECS

> **Chương:** Máy chủ ảo ECS  
> **Mô-đun:** `CLOUD_PROVIDERS_ALIBABA`  
> **Bối cảnh học tập:** Xây dựng và vận hành ứng dụng Java/Spring Boot trên Alibaba Cloud, từ tài khoản, RAM, VPC, ECS, OSS và RDS đến container, serverless, giám sát và chi phí. Bài này tập trung vào cách tự động cấu hình một máy chủ **Elastic Compute Service (ECS)** trong quá trình tạo instance, để những máy mới có cấu hình nhất quán, an toàn và dễ kiểm chứng.

## 1. Vấn đề: một máy chủ mới cần tự chuẩn bị như thế nào?

Khi tạo một ECS instance bằng tay, người phát triển thường thực hiện nhiều bước: đăng nhập Linux, cập nhật package, cài JDK, tạo user chạy dịch vụ, tạo thư mục, chép JAR, cấu hình systemd và bật giám sát. Nếu cần 10 instance cho các môi trường development, staging và production, quy trình lặp thủ công dễ tạo ra khác biệt khó phát hiện.

**User data** là dữ liệu cấu hình/khởi tạo được cung cấp cho instance khi triển khai hoặc theo những cơ chế cập nhật mà ECS hỗ trợ. Trên nhiều Linux image đã tích hợp **cloud-init**, instance có thể đọc user data và thực hiện các bước bootstrap trong quá trình khởi động ban đầu. Nhờ đó, những việc đơn giản và lặp lại có thể được tự động hóa.

Ví dụ, khi tạo một instance mới cho ứng dụng `order-service`, ta muốn:

1. Có Java runtime tương thích với ứng dụng Spring Boot.
2. Có user riêng để chạy process, không sử dụng `root`.
3. Có thư mục và systemd unit cho dịch vụ.
4. Có log/bootstrap marker để biết chuẩn bị thành công hay thất bại.
5. Không nhúng mật khẩu RDS, AccessKey hay token vào user data.
6. Sẵn sàng nhận một JAR/image đã build từ pipeline triển khai sau khi bootstrap hoàn tất.
7. Có thể tạo instance thứ hai theo cùng bản khai báo với kết quả tương đương.

Đây là bài toán **bootstrap máy chủ**. User data và cloud-init không thay thế toàn bộ quản lý cấu hình dài hạn, CI/CD hoặc hạ tầng khai báo, nhưng là một nền tảng quan trọng khi triển khai ứng dụng bằng ECS.

Sau bài học, người học có thể giải thích cách user data đi vào cloud-init; phân biệt shell script với `#cloud-config`; soạn cấu hình bootstrap phù hợp một máy Java; kiểm tra trạng thái và log; thiết kế idempotency, quản lý credential, mạng và chi phí; xử lý tình huống bootstrap lỗi; và hiểu khi nào nên chuyển sang custom image hoặc công cụ quản lý cấu hình.

**Lưu ý áp dụng:** cách ECS nhận dữ liệu, API/Console hỗ trợ, dung lượng tối đa, chính sách mã hóa Base64, cơ chế sửa user data, phiên bản cloud-init và danh sách module khả dụng có thể thay đổi theo image, hệ điều hành và sản phẩm. Luôn xác nhận các điều kiện của image/Region đang sử dụng trong tài liệu ECS chính thức trước khi triển khai sản xuất.

## 2. User data, cloud-init, image và cloud assistant khác nhau thế nào?

| Thành phần | Vai trò | Dùng cho việc gì? | Giới hạn cần nhớ |
| --- | --- | --- | --- |
| **ECS user data** | Payload được ECS cung cấp cho instance | Truyền script hoặc cấu hình khởi tạo | Không nên chứa bí mật; không tự bảo đảm được thực thi |
| **cloud-init** | Agent trên hệ điều hành guest đọc datasource/user data và chạy module | Tạo user, ghi file, cài package, chạy lệnh theo stage | Phải có và được cấu hình đúng trong image |
| **Public/custom image** | Bản ảnh hệ điều hành và phần mềm đã chuẩn bị | Đóng gói baseline/JDK/agent cần khởi động nhanh | Cần quy trình bảo trì, patch và version image |
| **Cloud Assistant** | Công cụ chạy command/automation trên instance theo tính năng ECS | Tác vụ sau khi máy đã chạy, kiểm tra hoặc sửa lỗi | Khác cơ chế bootstrap lần đầu và cần quyền truy cập |
| **IaC** (Terraform/ROS, ...) | Khai báo và tạo hạ tầng | Tạo VPC, Security Group, ECS và tham chiếu user data | Không tự sửa nội dung user data hoặc lỗi ứng dụng |
| **CI/CD / configuration management** | Phân phối ứng dụng và thay đổi sau bootstrap | Triển khai JAR, rollback, cấu hình theo môi trường | Cần quản lý artifact, secret và trạng thái đích |

Một ECS instance được tạo bằng Terraform có thể truyền nội dung cloud-init vào thuộc tính user data. Terraform tạo tài nguyên; **cloud-init bên trong Linux** mới là thành phần chạy cấu hình đó. Nếu image thiếu cloud-init hoặc datasource không hoạt động, Terraform vẫn có thể tạo instance thành công nhưng phần bootstrap không chạy.

Cloud-init thích hợp cho những thao tác có thể lặp lại, ngắn gọn và được xác định từ trước. Với môi trường có hàng chục bản phát hành Java mỗi tuần, không nên buộc toàn bộ quá trình deploy JAR diễn ra trong một lần bootstrap duy nhất: hãy tách **provisioning instance** khỏi **delivery artifact**.

### 2.1. Cơ chế tổng quan

```mermaid
sequenceDiagram
    actor Dev as Developer / CI
    participant ECS as Alibaba Cloud ECS Control Plane
    participant VM as Instance Linux
    participant CI as cloud-init
    participant Repo as Package/Artifact Origin
    Dev->>ECS: Tạo ECS + image + user data
    ECS->>VM: Khởi tạo VM và cung cấp metadata/user data
    VM->>CI: Khởi chạy cloud-init theo các stage
    CI->>CI: Đọc datasource và xác định instance ID
    CI->>Repo: Lấy package nếu có đường mạng
    Repo-->>CI: Package/artifact được phép truy cập
    CI->>VM: Tạo user, file cấu hình, systemd unit
    CI-->>VM: Ghi trạng thái và log bootstrap
    VM-->>Dev: Instance sẵn sàng cho deploy/health check
```

Việc ECS báo trạng thái instance là **Running** chỉ có nghĩa máy ảo đã được bật theo control plane. Nó **không đủ để kết luận cloud-init đã hoàn tất**, JDK đã cài thành công hoặc API Spring Boot sẵn sàng nhận request.

## 3. Cloud-init nhận loại user data nào?

Hai kiểu thường gặp trên Linux:

### 3.1. Shell script với shebang

Một payload bắt đầu bằng `#!/bin/bash` có thể được cloud-init nhận là user-data script:

```bash
#!/bin/bash
set -Eeuo pipefail

logger -t ecs-bootstrap "Starting order-service baseline setup"
mkdir -p /opt/order-service
chmod 0755 /opt/order-service

printf '%s\n' "initialized" > /var/lib/order-service-bootstrap.marker
logger -t ecs-bootstrap "Bootstrap script completed"
```

Đây là ví dụ thao tác file tối giản, giả định shell Bash và quyền root của giai đoạn thực thi script theo image. Nó không cài Java, không mở cổng 8080 và không chạy ứng dụng. Sau khởi động, kiểm tra marker/log để biết bước này đã chạy.

Các điểm cần hiểu:

- `#!/bin/bash` ở **đầu payload** giúp xác định đây là shell script; tránh thêm dòng trống/ký tự trước shebang.
- `set -Eeuo pipefail` giúp phát hiện nhiều loại lỗi shell. Một bước thất bại có thể làm script dừng; cần chủ đích về xử lý lỗi/retry.
- Không in secret, token hoặc nội dung metadata chứa credential ra stdout/stderr vì có thể xuất hiện trong log của cloud-init.
- File marker chứng minh script đã tới dòng cuối, **không tự chứng minh mọi dịch vụ sau đó khỏe**.

### 3.2. Cloud-config dạng YAML

Payload bắt đầu bằng `#cloud-config` có thể dùng các directive/module của cloud-init để quản lý user, package và file. Ví dụ đơn giản:

```yaml
#cloud-config
package_update: true
packages:
  - curl
write_files:
  - path: /etc/order-service-bootstrap.conf
    owner: root:root
    permissions: '0644'
    content: |
      environment=lab
      application=order-service
runcmd:
  - [ sh, -c, 'echo ready > /var/lib/order-service-bootstrap.marker' ]
```

Cấu hình này yêu cầu cloud-init xử lý cập nhật metadata package, cài `curl`, ghi file và tạo marker. Nó chỉ chạy khi image và cloud-init hỗ trợ các directive đó; tên package và package manager phải phù hợp distro. Nếu không có đường đến repository, bước package có thể thất bại.

**Đừng nhầm cloud-config YAML với YAML ứng dụng Spring Boot.** `#cloud-config` mô tả công việc hệ điều hành; `application.yml` là cấu hình của Java application. Hai file có mục đích khác nhau và được xử lý bởi thành phần khác nhau.

### 3.3. Các kiểu user data khác

Cloud-init còn có thể hỗ trợ MIME multipart, include directives, boothook hoặc các dạng cấu hình khác tùy phiên bản. Những loại này hữu ích khi cần kết hợp nhiều phần, nhưng làm tăng độ phức tạp. Với một lab ECS Java, bắt đầu bằng một shell script hoặc một `#cloud-config` rõ ràng sẽ dễ kiểm thử và khắc phục lỗi hơn.

Không suy rằng mọi image đều có cùng cloud-init version, cùng tập module hoặc cùng đường dẫn cấu hình; custom image có thể đã tắt cloud-init hoặc điều chỉnh tần suất chạy.

## 4. Cloud-init chạy ở giai đoạn nào?

Trên Linux có cloud-init, quá trình thường được mô tả bằng các stage:

| Stage | Vai trò chính | Ví dụ |
| --- | --- | --- |
| **Local** (`cloud-init-local`) | Phát hiện datasource và các thao tác sớm trước khi mạng được cấu hình hoàn chỉnh | Nhận diện metadata/datasource |
| **Network / Init** (`cloud-init`) | Phần khởi tạo cần mạng/datasource và cấu hình nền | Thiết lập môi trường/cloud-init context |
| **Config** (`cloud-config`) | Chạy nhiều module cloud-config | Xử lý user, package, write_files theo stage của bản cài |
| **Final** (`cloud-final`) | Chạy tác vụ muộn, user scripts và hoàn thiện bootstrap | Thực thi runcmd/script, thông báo hoàn tất |

Các stage có thể được ánh xạ tới systemd units. Thứ tự **module cụ thể** phụ thuộc cấu hình cloud-init trên image. Ví dụ:

- `write_files` thường chạy để file có sẵn trước khi script của người dùng cần tới nó.
- `runcmd` là directive ghi nhận lệnh; các lệnh được thực thi khi module scripts-user chạy ở giai đoạn tương ứng, thường là final.
- User-data script thông thường được thực hiện theo tần suất **mỗi instance** theo cơ chế mặc định, thường trong lần khởi tạo đầu.

**Quan trọng:** user data **không phải “startup script chạy mỗi reboot” theo mặc định**. Nhiều module cloud-init được thiết kế chạy một lần cho instance ID mới; reboot máy cũ có thể không chạy lại. Nếu yêu cầu tác vụ phải chạy mỗi lần hệ điều hành khởi động, hãy dùng systemd service/timer phù hợp hoặc module cloud-init có frequency được hỗ trợ, rồi kiểm chứng trong image thực tế.

### 4.1. Instance ID và state của cloud-init

Cloud-init lưu state/semantics trong các đường dẫn như `/var/lib/cloud/`. Datasource và instance ID được dùng để xác định module nào đã chạy. Khi tạo custom image từ một instance đã từng chạy cloud-init, **state cũ không được làm ô nhiễm image**: có thể khiến instance mới bỏ qua một số tác vụ nếu cache không được chuẩn bị đúng.

Việc xây dựng golden image cần quy trình riêng để dọn state cloud-init theo hướng dẫn của image builder, **trước khi capture image** và theo yêu cầu bảo mật. Không chạy các lệnh dọn state/re-run cloud-init trên production đang hoạt động chỉ để thử.

### 4.2. Cập nhật user data sau khi đã tạo instance

Một số cơ chế ECS/API có thể cho phép xem hoặc thay đổi user data theo trạng thái instance và giới hạn hiện hành. Nhưng thay payload **không đồng nghĩa cloud-init tự động chạy lại** nội dung trên instance đang hoạt động. Phải kiểm tra ý nghĩa thao tác và cơ chế re-run cụ thể của ECS/image trước khi sử dụng nó cho rollout.

Với cập nhật ứng dụng hoặc thay cấu hình nhiều lần, dùng CI/CD, systemd deployment, Cloud Assistant hoặc công cụ quản lý cấu hình thay vì kỳ vọng “sửa user data rồi reboot là đủ”.

## 5. Điều kiện để user data chạy thành công trên ECS

Trước khi tạo instance, kiểm tra các yếu tố:

1. **Image:** hệ điều hành Linux hỗ trợ cloud-init và datasource tương thích Alibaba Cloud ECS; version hiện hành đáp ứng cloud-config định dùng.
2. **Cách nhập payload:** Console, API hoặc IaC có thể xử lý encoding khác nhau. Một số API yêu cầu nội dung user data được **Base64-encode**, trong khi giao diện có thể nhận văn bản và xử lý hộ; xem đúng tài liệu, tránh encode hai lần.
3. **Kích thước:** user data thường có giới hạn dung lượng và định dạng, nên giữ ngắn gọn; tránh nhúng JAR, certificate/private key lớn hoặc toàn bộ source code.
4. **Quyền và môi trường:** script có quyền thực thi thích hợp và biết đường dẫn hệ điều hành; không mặc định có user, package manager hoặc service name giống distro khác.
5. **Mạng:** nếu bootstrap tải package từ repository, lấy artifact từ OSS hoặc gọi API, VPC/Security Group/NAT/EIP/endpoint và DNS phải cho phép outbound đúng đích.
6. **Repository và phiên bản:** package cần tồn tại trong repo của image; các tên `java-17-openjdk-headless` hoặc `openjdk-17-jre-headless` có thể khác giữa RPM và Debian.
7. **Tài nguyên máy:** đĩa hệ thống còn dung lượng; ECS có đủ CPU/RAM để cài package và khởi động Java.
8. **Observability:** có cách truy cập console/serial/log hoặc Cloud Assistant phù hợp khi SSH không được; có tiêu chí xác nhận bootstrap hoàn thành.

Không nhầm lỗi mạng với lỗi cloud-init. Cloud-init có thể nhận payload đúng nhưng thất bại ở bước `dnf install` do máy private không có egress hoặc DNS repository không phân giải được.

### 5.1. Chọn image cho bài thực hành

Để học trên Alibaba Cloud, có thể chọn một **Alibaba Cloud Linux** image hoặc distro Linux khác được ECS hỗ trợ và có cloud-init. Bài lab này dùng **dòng Linux tương thích RPM/systemd** làm ví dụ. Với Ubuntu/Debian, đổi package names và package manager tương ứng; với Windows, sử dụng cơ chế khởi tạo được ECS/Windows image hỗ trợ, không giả định cloud-init Linux áp dụng nguyên vẹn.

Hãy xem image có `cloud-init` bằng các lệnh kiểm tra sau khi instance khởi động; không tự cài thêm một bản cloud-init vào image sản xuất mà chưa xem datasource và công cụ quản lý image.

## 6. Ví dụ chính: chuẩn bị ECS để nhận JAR Spring Boot

**Bài toán:** team có ứng dụng `order-service` đã build bằng Maven/Gradle thành `order-service.jar`. Ta muốn instance mới sẵn sàng cho pipeline chép JAR và khởi chạy sau khi bootstrap. Đối với production, runtime nên tách biệt quyền cloud và credential database; user data chỉ làm phần hệ điều hành cơ bản.

### 6.1. Cloud-config bootstrap tham khảo

Ví dụ sử dụng syntax cloud-init thông dụng và package `java-17-openjdk-headless` theo một image RPM có repository cung cấp package đó. **Phải kiểm tra tên package/đường dẫn Java trên image thật trước khi áp dụng.**

```yaml
#cloud-config
package_update: true
packages:
  - java-17-openjdk-headless

users:
  - default
  - name: orderapp
    system: true
    shell: /sbin/nologin
    lock_passwd: true

write_files:
  - path: /etc/order-service/runtime.env
    owner: root:root
    permissions: '0644'
    content: |
      SPRING_PROFILES_ACTIVE=lab
      SERVER_PORT=8080
  - path: /etc/systemd/system/order-service.service
    owner: root:root
    permissions: '0644'
    content: |
      [Unit]
      Description=Spring Boot Order Service
      Wants=network-online.target
      After=network-online.target

      [Service]
      Type=simple
      User=orderapp
      Group=orderapp
      WorkingDirectory=/opt/order-service
      EnvironmentFile=/etc/order-service/runtime.env
      ExecStart=/usr/bin/java -jar /opt/order-service/order-service.jar
      Restart=on-failure
      RestartSec=5
      NoNewPrivileges=true
      PrivateTmp=true

      [Install]
      WantedBy=multi-user.target

runcmd:
  - [ install, -d, -o, orderapp, -g, orderapp, -m, '0755', /opt/order-service ]
  - [ systemctl, daemon-reload ]
  - [ touch, /var/lib/order-service-bootstrap.ready ]
```

**Những gì cấu hình làm:**

- Cài Java runtime từ package repository của image.
- Tạo user hệ thống `orderapp`, khóa password login và dùng shell nologin.
- Tạo file môi trường chỉ có **cấu hình công khai** (profile và port).
- Ghi systemd unit chạy JAR dưới quyền `orderapp`; process sẽ được restart khi gặp lỗi theo `Restart=on-failure`.
- Chuẩn bị thư mục cho artifact và tạo marker sau khi các lệnh trong `runcmd` thành công.
- Reload systemd để unit mới được nhận diện.

**Những gì cấu hình chưa làm:** không tạo database, không tải JAR, không cấp RAM role, không lấy bí mật từ secret manager, không bật service và không mở Security Group. Điều này có chủ đích: JAR được phân phối riêng bởi quy trình triển khai, sau khi các dependency được chuẩn bị.

Cần lưu ý chính xác thứ tự module cloud-init của image và phiên bản package thực tế. Nếu môi trường không có package tên như ví dụ hoặc `/usr/bin/java` không tồn tại sau cài đặt, bootstrap phải báo lỗi và cần chỉnh cấu hình; không đánh dấu instance đạt chuẩn chỉ vì systemd unit đã được ghi.

### 6.2. Phát hành artifact sau bootstrap

Khi instance đã qua kiểm tra cloud-init, pipeline deploy hoặc nhân sự được cấp quyền có thể đưa JAR đã build lên máy qua kênh an toàn. Ví dụ các thao tác **chạy trên instance** sau khi JAR đã được truyền đến một thư mục tạm:

```bash
# Giả định file /tmp/order-service.jar đã được phân phối an toàn.
sudo install -o orderapp -g orderapp -m 0640 \
  /tmp/order-service.jar /opt/order-service/order-service.jar

# Kiểm tra runtime và unit đã được cloud-init tạo.
java -version
sudo systemctl daemon-reload
sudo systemctl enable --now order-service
sudo systemctl status order-service --no-pager

# Quan sát output và health.
sudo journalctl -u order-service -n 80 --no-pager
curl -fsS http://127.0.0.1:8080/actuator/health
```

Các lệnh chỉ minh họa **bước deployment sau provisioning**, không phải nội dung cần nhét hết vào user data. URL health yêu cầu dự án đã bật Spring Boot Actuator. Nếu `order-service` bắt buộc kết nối RDS ngay khi startup, phải cấp cấu hình kết nối/bí mật theo phương án an toàn **trước** khi bật service; nếu không, service có thể crash/restart liên tục.

### 6.3. Khi muốn instance tự chạy ứng dụng ngay

Có thể thiết kế bootstrapping để tải artifact từ kho đáng tin cậy rồi bật service. Khi đó cần thêm:

- Nguồn artifact **bất biến** có version/checksum; ví dụ object trong OSS được version hóa hoặc kho artifact nội bộ.
- RAM role instance với quyền tối thiểu, credential provider hoặc cơ chế lấy token tạm được hỗ trợ.
- Xác minh checksum/chữ ký artifact trước khi chạy.
- Retry có backoff và timeout nếu mạng chưa sẵn sàng.
- Chỉ `systemctl enable --now` khi file đã tải và kiểm tra thành công.
- Cơ chế báo thất bại cho pipeline/Auto Scaling, không coi instance `Running` là `healthy`.

Đây là mức nâng cao. Với hệ thống production cập nhật thường xuyên, custom image được kiểm soát phiên bản hoặc pipeline rollout có thể ổn định và dễ rollback hơn việc luôn tải mọi dependency bằng user data trong lần khởi động.

## 7. Viết shell user data an toàn và dễ lặp

Script dài nên chia thành các thao tác **idempotent**, nghĩa là chạy lại không phá hủy trạng thái hoặc tạo resource trùng ngoài ý muốn. Cloud-init user script thường chỉ chạy một lần trên mỗi instance, nhưng idempotency vẫn cần cho test, retry hoặc khi xây dựng image.

Ví dụ dưới đây không đụng tới secret và tránh overwrite file ứng dụng:

```bash
#!/usr/bin/env bash
set -Eeuo pipefail

APP_DIR=/opt/order-service
APP_USER=orderapp
MARKER=/var/lib/order-service-baseline.done

if [[ -f "$MARKER" ]]; then
  logger -t order-bootstrap "Baseline already initialized"
  exit 0
fi

if ! id "$APP_USER" >/dev/null 2>&1; then
  useradd --system --shell /sbin/nologin "$APP_USER"
fi

install -d -o "$APP_USER" -g "$APP_USER" -m 0755 "$APP_DIR"

# Chỉ ghi marker khi các thao tác bắt buộc đã thành công.
touch "$MARKER"
logger -t order-bootstrap "Baseline initialized"
```

**Giới hạn của marker:** file marker là công cụ kiểm soát đơn giản, không thay thế xác minh version/configuration. Nếu bootstrap một phần thành công rồi lỗi trước khi tạo marker, lần chạy lại phải xử lý được các bước đã hoàn tất; nếu có thay đổi yêu cầu (ví dụ JDK nâng cấp), marker cũ không tự áp cấu hình mới.

Với script được quản lý trong Git, nên ghi **bootstrap version** vào log/marker và có test trên image mới. Một script boot dài gồm quá nhiều lệnh shell rời rạc sẽ khó biết giai đoạn nào thất bại; cân nhắc tách thành các phần/command với log và failure handling.

### 7.1. Tránh những thao tác nguy hiểm trong bootstrap

- Không xóa dữ liệu trên volume hoặc format disk chỉ dựa vào giả định tên thiết bị. Khả năng gắn data disk và filesystem cần được xác minh riêng.
- Không ghi `chmod 777` cho thư mục application, thư mục log hoặc secret.
- Không mở toàn bộ cổng SSH/DB ra `0.0.0.0/0` cho tiện truy cập.
- Không đưa mật khẩu, private key, AccessKey vào user data, cloud-init logs hoặc image.
- Không tự ý chạy lệnh tải script rồi pipe trực tiếp vào root shell từ nguồn chưa kiểm chứng.
- Không tắt firewall/audit/SSH hardening để tránh lỗi cài đặt.
- Không để lỗi package installation bị bỏ qua rồi đánh dấu bootstrap thành công.
- Không sử dụng `cloud-init clean` trên môi trường đang chạy chỉ để thử “chạy lại user data”.

## 8. Dùng cloud-init để thiết lập user và SSH an toàn

Cloud-init có thể tạo user và cấu hình public SSH keys khi datasource và image cho phép. Ví dụ mục `users` trong cloud-config có thể mô tả người dùng triển khai và quyền sudo theo chính sách tổ chức.

Tuy nhiên, **user cài ứng dụng** không nhất thiết là **user quản trị SSH**. Với `orderapp`:

- Dùng system user, shell `/sbin/nologin`, không có mật khẩu đăng nhập.
- Chỉ cấp quyền đọc/chạy JAR và thư mục ứng dụng cần thiết.
- Không thêm vào nhóm sudo hoặc docker nếu không có nhu cầu.
- Không dùng user này để tạo/xóa ECS, RAM role hoặc bucket OSS.

Danh tính con người/pipeline cần quyền riêng, có kiểm soát SSH/Cloud Assistant hoặc truy cập qua kênh quản trị an toàn. Một số image có default user và SSH key behavior riêng; khi khai báo `users`, giữ `- default` nếu cần bảo toàn default user theo cơ chế cloud-init. Trước production, xác minh việc tạo user/SSH key để tránh khóa mình khỏi instance.

### 8.1. RAM role cho workload Java

Ứng dụng có thể cần gọi OSS SDK hoặc API Alibaba Cloud khác. Trên ECS, nên gán **RAM role** phù hợp cho instance/workload theo cơ chế được hỗ trợ thay vì đặt `ALIYUN_ACCESS_KEY_ID` và `ALIYUN_ACCESS_KEY_SECRET` tĩnh trong user data.

Luồng thiết kế:

```mermaid
flowchart LR
    ECS["ECS / Spring Boot"] --> Provider["Alibaba Cloud credential provider"]
    Provider --> IAM["Thông tin đăng nhập tạm\nqua cơ chế role/metadata"]
    IAM --> OSS["OSS API"]
    ECS --> DB["RDS private\nDB user/secret riêng"]
```

RAM role quyết định quyền gọi API cloud; database có danh tính và cơ chế credential riêng. Với OSS, giới hạn policy tới bucket/prefix và action ứng dụng cần. Với RDS, sử dụng endpoint private, TLS và quản lý credential theo yêu cầu. Bootstrap không được in thông tin metadata nhạy cảm, token hoặc tệp cấu hình secret ra log.

### 8.2. Metadata service và dữ liệu nhạy cảm

ECS cung cấp cơ chế **instance metadata** để guest xác định một số thông tin và lấy credential tạm theo cấu hình. Quyền truy cập metadata từ process trong instance cần được coi là ranh giới an toàn. Khi hỗ trợ, ưu tiên phiên bản/cơ chế metadata với token và các biện pháp giảm rủi ro SSRF phù hợp; không mở metadata cho ứng dụng không được tin cậy.

**User data thường có thể được lưu/đọc lại bởi các thành phần quản trị hoặc guest theo cơ chế của image và ECS.** Vì vậy, giả định user data *không phải kho bí mật*. Mọi token, private key hoặc password đặt trong payload đều có nguy cơ xuất hiện trong metadata, state hoặc log. Nếu cần secret, dùng hệ thống quản lý bí mật với kiểm soát RAM/KMS và tải trong runtime bằng cơ chế được hỗ trợ.

## 9. Quản lý cấu hình, secret và file hệ thống

Chia cấu hình thành ba loại:

| Loại dữ liệu | Ví dụ | Nơi quản lý hợp lý |
| --- | --- | --- |
| Baseline không nhạy cảm | App name, port, environment label, đường dẫn service | User data/cloud-config hoặc custom image |
| Artifact/version | JAR checksum, container image tag, build ID | CI/CD, artifact repository, manifest phiên bản |
| Secret | Password RDS, API token, private key | Secret manager/vault được kiểm soát; cấp phát qua role |

Nếu `/etc/order-service/runtime.env` chỉ chứa `SPRING_PROFILES_ACTIVE=lab` và `SERVER_PORT=8080`, quyền file `0644` có thể đủ trong lab. Nếu cùng file chứa secret thật, phải xem lại thiết kế: dùng quyền chặt hơn (ví dụ `0600`), hạn chế nhóm đọc, bảo vệ backup/log và ưu tiên không viết secret dạng plaintext lâu dài lên đĩa.

### 9.1. Thí dụ file môi trường cho Spring Boot

```properties
SPRING_PROFILES_ACTIVE=staging
SERVER_PORT=8080
JAVA_TOOL_OPTIONS=-XX:MaxRAMPercentage=70.0
```

Nội dung trên chỉ là biến không nhạy cảm. Trong systemd, cú pháp `EnvironmentFile` có quy tắc parsing riêng; không tự coi mọi cú pháp `.env` của Docker Compose là tương thích với systemd. Cũng cần kiểm thử `JAVA_TOOL_OPTIONS` với version JDK và giới hạn bộ nhớ instance được cấp.

### 9.2. Spring Boot cần sẵn sàng sau bootstrap

Để load balancer hoặc Auto Scaling xác định ứng dụng có thể nhận traffic, cần health/readiness endpoint phù hợp. Spring Boot Actuator có thể cung cấp `/actuator/health` cùng các nhóm health theo cấu hình. Không mở toàn bộ Actuator public nếu có endpoint quản trị nhạy cảm.

Một lần cloud-init hoàn tất chỉ chứng minh tác vụ bootstrap đã chạy theo kết quả log. Nó không đồng nghĩa:

- App JAR đã tồn tại.
- DB credential đã được cấp.
- Spring Boot kết nối được RDS.
- ALB target health check đã pass.
- Traffic thực tế qua HTTPS đã thành công.

Cần có **hai loại kiểm tra riêng**: bootstrap hoàn tất và application readiness đạt.

## 10. Những phụ thuộc mạng trong quá trình bootstrap

User data thường chạy **rất sớm**. Một số bước có thể đòi hỏi mạng dù ứng dụng chưa khởi động:

| Bước | Phụ thuộc | Lỗi thường thấy |
| --- | --- | --- |
| Cài JDK bằng package manager | DNS, repository, route Internet hoặc mirror nội bộ | Timeout/không resolve được host |
| Tải JAR từ OSS | OSS endpoint, RAM role, quyền bucket/object, network | 403 hoặc connection timeout |
| Lấy cấu hình từ service discovery | DNS, API service, TLS/auth | Connection refused/timeout |
| Gọi Secret Manager/KMS | Endpoint và RAM policy hợp lệ | AccessDenied/timeout |
| Đẩy log lên dịch vụ quản lý | Agent, endpoint, quyền và mạng | Log không xuất hiện dù bootstrap chạy |
| Kết nối RDS khi startup | VPC, SG/allowlist, endpoint, DB user | JDBC connection failure |

Một ECS private không có EIP có thể cần **Internet NAT Gateway + EIP/SNAT** để tải package từ Internet, hoặc sử dụng repository/endpoint nội bộ được Alibaba Cloud hỗ trợ. Tạo route `0.0.0.0/0` chưa bảo đảm Internet egress nếu NAT/SNAT/SG/DNS sai.

**Không dùng user data để “sửa mạng” bằng cách mở toàn bộ cổng**. Người tạo ECS phải cấu hình VPC, vSwitch, Security Group và các đường egress phù hợp; user data chỉ triển khai phần hệ điều hành trong giới hạn đó.

### 10.1. Tránh phụ thuộc mạng khiến Auto Scaling khởi tạo chậm

Nếu mỗi instance mới cần tải vài gigabyte package, build Java source, tải nhiều dependency rồi mới khởi động, **thời gian scale-out** có thể trở nên khó dự đoán và origin repository có thể bị quá tải khi nhiều instance khởi động cùng lúc.

Các giải pháp thực tế:

- Dùng **custom image đã có JDK/agent và baseline** nếu thời gian boot quan trọng.
- Chỉ tải artifact cần thiết theo version, tận dụng object storage/repository gần Region.
- Có timeout/retry/backoff giới hạn, tránh vòng lặp vô hạn khi origin thất bại.
- Cấp health check grace period theo thời gian bootstrap và application readiness đã đo.
- Không đặt việc biên dịch/migration schema phá vỡ dữ liệu trong mỗi instance boot.
- Đo boot time p50/p95 và error rate cho instance mới.

## 11. Quan sát cloud-init: trạng thái, log và lỗi

Trên image có cloud-init, các lệnh thường dùng:

```bash
# Xem version và trạng thái; --wait tùy phiên bản.
cloud-init --version
sudo cloud-init status
sudo cloud-init status --long

# Kiểm tra log theo giai đoạn và output script.
sudo tail -n 100 /var/log/cloud-init.log
sudo tail -n 100 /var/log/cloud-init-output.log

# Quan sát các service systemd (nếu image dùng systemd).
sudo systemctl status cloud-init-local --no-pager
sudo systemctl status cloud-init --no-pager
sudo systemctl status cloud-config --no-pager
sudo systemctl status cloud-final --no-pager

# Kiểm tra các artifact từ bootstrap.
getent passwd orderapp
ls -ld /opt/order-service
ls -l /etc/systemd/system/order-service.service
test -f /var/lib/order-service-bootstrap.ready && echo bootstrap-ready
```

Tùy image và phiên bản cloud-init, tên unit hoặc lựa chọn dòng lệnh có thể khác; kiểm tra log và các service thực tế. `cloud-init status` có thể trả `running`, `done` hoặc trạng thái lỗi; không được coi `done` là app-ready mà không kiểm tra marker, package, service và health.

### 11.1. Đọc log theo nguyên nhân

| Triệu chứng | Khả năng | Cách kiểm tra |
| --- | --- | --- |
| User data không chạy | Image thiếu cloud-init, user data sai định dạng, datasource không được nhận | Version/service/datasource và log đầu boot |
| Cloud-config bị parse lỗi | Sai YAML, sai indentation, dấu nháy hoặc key | `cloud-init schema` nếu phiên bản hỗ trợ; log |
| Script chạy một phần rồi dừng | Lệnh trả non-zero, `set -e` hoặc thiếu file | Output log và dòng lệnh lỗi |
| `packages` thất bại | Không có repo, tên package sai, mạng/DNS lỗi | Package manager log, `getent hosts`, route |
| User/systemd unit không tồn tại | Cloud-init module chưa chạy/không áp dụng | Module logs, `write_files`, `runcmd` |
| Unit tồn tại nhưng app không chạy | JAR chưa phân phối, Java sai version, env/DB thiếu | `systemctl status` và `journalctl -u` |
| Service chạy nhưng ALB unhealthy | SG, port, health check, app readiness | ALB target health, `curl localhost` |
| Reboot mà script không chạy lại | Module theo tần suất once-per-instance | Xem cloud-init state/frequency |
| Tạo instance từ custom image và bị bỏ qua | State cloud-init còn trong image hoặc datasource sai | Image build workflow và instance ID |
| Lệnh đọc OSS báo 403 | Role/policy hoặc bucket policy sai | Principal thực, action/resource và request ID |

### 11.2. Điều tra theo thứ tự

```mermaid
flowchart TD
    Start["ECS Running nhưng bootstrap/app lỗi"] --> Img{"Image có cloud-init hoạt động?"}
    Img -->|Không| FixImg["Kiểm tra image/datasource"]
    Img -->|Có| Data{"User data đúng format/encoding?"}
    Data -->|Không| FixData["Sửa payload khi tạo instance mới"]
    Data -->|Có| Logs{"Cloud-init logs có lỗi?"}
    Logs -->|Có| Reason{"Package, quyền, YAML hay mạng?"}
    Reason --> FixStep["Sửa bước lỗi, thử trên instance lab mới"]
    Logs -->|Không| App{"Marker, Java, JAR, systemd OK?"}
    App -->|Không| FixApp["Kiểm tra artifact/config/unit"]
    App -->|Có| Health{"Spring Boot health/ALB pass?"}
    Health -->|Không| FixHealth["Điều tra VPC/SG/RDS/app"]
    Health -->|Có| Good["Bootstrap và ứng dụng sẵn sàng"]
```

Đừng xóa log hoặc chạy lại toàn bộ bootstrap trên instance production chưa đánh giá ảnh hưởng. Với lỗi preflight, tạo **instance lab mới** bằng payload đã sửa thường cho kết quả dễ tái hiện hơn.

### 11.3. Cloud-init schema và lỗi YAML

Một số phiên bản cloud-init cung cấp công cụ kiểm tra cú pháp:

```bash
# Chạy trên image có hỗ trợ câu lệnh này.
cloud-init schema --config-file /path/to/cloud-config.yml
```

Đây là kiểm tra cấu trúc theo phiên bản cloud-init đang có; không chứng minh package tồn tại, quyền mạng đúng, hoặc cloud-config sẽ hoàn tất ở production. Kết hợp kiểm tra schema với một lần boot thật trên image đích.

## 12. User data và quy trình thay đổi không gián đoạn

Bootstrap hoạt động ở **thời điểm instance được khởi tạo**, trong khi ứng dụng có thể deploy nhiều lần trong vòng đời máy. Nên phân tách ba pha:

```mermaid
flowchart LR
    IaC["IaC: ECS/VPC/SG/role/user data"] --> Boot["Cloud-init: Java/user/systemd"]
    Boot --> Deploy["CI/CD: JAR/config/release"]
    Deploy --> Check["Health + ALB + metrics"]
    Check --> Roll["Roll forward / rollback"]
```

**Lợi ích:** người kiểm tra biết lỗi ở pha nào; CI/CD rollback JAR không cần phá máy; Auto Scaling tạo instance mới bằng một baseline nhất quán; và secrets không nằm cố định trong user data.

### 12.1. Khi nào dùng user data đơn lẻ?

Phù hợp khi:

- Cần thực hiện vài lệnh baseline nhỏ, tạo thư mục/file và agent cấu hình.
- Không có nhiều tác vụ phụ thuộc mạng.
- Hệ thống có quy trình tạo mới instance để áp dụng thay đổi.
- Nội dung bootstrap được version hóa và có cơ chế đọc log/health rõ ràng.

### 12.2. Khi nào cần custom image?

Nên cân nhắc khi:

- Cài nhiều package/JDK/agent nặng, boot mất nhiều phút.
- Auto Scaling cần instance mới sẵn sàng nhanh, ổn định.
- Package repository không luôn sẵn hoặc phụ thuộc bên ngoài quá nhiều.
- Cần baseline bảo mật/kiểm thử đã chuẩn hóa.

Custom image vẫn cần cập nhật bản vá và quản trị vòng đời. Không dùng image chứa credential hoặc state của instance gốc.

### 12.3. Khi nào dùng container/SAE/ACK?

Nếu mục tiêu là triển khai Spring Boot theo image và scaling nhanh, nền tảng container/ứng dụng được quản lý có thể giảm việc tự cấu hình Linux và systemd. Tuy nhiên, hiểu user data/cloud-init vẫn hữu ích khi vận hành ECS truyền thống hoặc node/hạ tầng nền dưới các hệ thống khác. Quyết định dựa trên mức kiểm soát mong muốn, chi phí, độ phức tạp và mục tiêu vận hành.

## 13. Hạ tầng khai báo và kiểm soát phiên bản bootstrap

Khi tạo ECS bằng **Terraform, Alibaba Cloud Resource Orchestration Service (ROS)** hoặc công cụ IaC tương thích, user data nên là template có version được review trong Git. Kế hoạch triển khai:

1. Xác định image ID/version, ECS instance type, VPC/vSwitch, SG, disk và RAM role.
2. Đưa nội dung cloud-config/script vào source có review.
3. Nếu API/provider yêu cầu Base64, encode **đúng một lần** theo contract của công cụ; đừng double encode.
4. Không inject secret thô qua template variables hoặc đưa vào plan/log/state không được bảo vệ.
5. Tạo instance trong môi trường staging/lab, kiểm tra cloud-init + app readiness.
6. Ghi bootstrap version/image version theo instance tags hoặc inventory.
7. Triển khai sang production qua cơ chế thay thế instance có kiểm soát nếu cần thay baseline.
8. Giữ kế hoạch rollback image và artifact; loại bỏ instance cũ khi lưu lượng đã chuyển và không còn phụ thuộc.

**Lưu ý về Terraform:** cách diễn đạt thuộc tính `user_data` hoặc cách mã hóa có thể khác theo provider version. Ví dụ trong một provider có thể nhận plaintext và tự encode, provider khác có thể yêu cầu Base64. Hãy xem schema của **đúng provider Alibaba Cloud** được sử dụng. Không ghép cứng một ví dụ từ nền tảng cloud khác.

### 13.1. User data có được đổi mà không tạo lại instance không?

Đây là hành vi phụ thuộc ECS/API/provider/image và tần suất module cloud-init. Với nhiều hệ thống, thay đổi user data trong IaC có thể khiến instance được cập nhật/recreated theo quy tắc provider, nhưng không nên giả định payload mới sẽ chạy trên máy đã boot. Kiểm tra **plan thực tế** và cơ chế cloud-init khi thay đổi, nhất là với instance chứa dữ liệu.

Các thay đổi baseline nên ưu tiên **immutable rollout** khi có thể: tạo instance mới với image/user data mới, đợi health pass, chuyển traffic ALB, rồi thu hồi instance cũ. Dữ liệu nghiệp vụ nằm ở RDS/OSS, không bị phụ thuộc vào disk tạm của một ECS.

## 14. Auto Scaling và bootstrap nhiều instance

Khi ECS Auto Scaling tạo nhiều máy, user data có thể phục vụ việc khởi tạo đồng nhất cho từng instance. Nhưng có các rủi ro:

- **Bootstrap storm:** hàng chục instance cùng tải package/JAR gây quá tải repository hoặc gateway.
- **Race condition:** nhiều instance cùng chạy migration DB, tạo queue hoặc thao tác schema phá vỡ ứng dụng.
- **Artifact drift:** script luôn tải `latest.jar` làm các máy trong cùng nhóm chạy bản khác nhau.
- **Khác biệt thời gian:** instance bật `Running` trước khi JDK/app đã sẵn sàng.
- **Điểm lỗi chung:** tất cả instance phụ thuộc một file server hoặc NAT route duy nhất khi boot.
- **Giới hạn chi phí:** số instance, outbound traffic, disk snapshot và log tăng theo số lượng được tạo.

Biện pháp phù hợp:

1. Pin version image, JAR/container image và checksum.
2. Chạy schema migration **một lần** trong pipeline kiểm soát, không chạy trên mỗi instance bootstrap.
3. Dùng health check grace period theo thời gian boot thực đo.
4. Chỉ cho ALB nhận traffic khi readiness đã pass.
5. Dùng repository/OSS endpoint phù hợp với mạng và giảm tải bằng image đã chuẩn bị.
6. Đặt timeout/retry có backoff cho tác vụ mạng, không chạy vô hạn.
7. Ghi metric `time-to-ready` và tỷ lệ lỗi boot; đặt cảnh báo nếu instance mới không healthy.

Nếu cloud-init bị lỗi trên nhiều instance cùng lúc, xem lại **payload/image/dependency chung** trước khi tăng số lượng máy.

## 15. Hiệu năng, bảo mật và chi phí

### 15.1. Đo thời gian từ tạo ECS tới ứng dụng sẵn sàng

Một thước đo hữu ích:

```text
Tổng thời gian sẵn sàng =
  thời gian cấp phát ECS
+ thời gian khởi động OS/cloud-init
+ thời gian tải/cài package và artifact
+ thời gian khởi động JVM
+ thời gian readiness/ALB health
```

Nếu ứng dụng cần mở rộng trong vài chục giây nhưng cloud-init phải cài hàng loạt package mỗi lần, kiến trúc sẽ khó đạt mục tiêu dù ECS có thể cấp phát nhanh. Hãy đo từng phần thay vì quy toàn bộ chậm cho JVM hoặc cloud.

### 15.2. Checklist bảo mật trước production

- [ ] Image nguồn được tin cậy, có quy trình vá OS/JDK và kiểm tra cloud-init.
- [ ] User data **không** chứa AccessKey, DB password, private key hoặc token thật.
- [ ] App chạy bằng user riêng; file/dir/systemd có quyền phù hợp.
- [ ] RAM role giới hạn quyền OSS/API đúng nhu cầu, metadata access được kiểm soát.
- [ ] Package/artifact tải từ nguồn tin cậy, version/checksum được pin và kiểm tra.
- [ ] VPC/SG/NACL chỉ mở cổng cần thiết; SSH/management có nguồn hạn chế.
- [ ] Secret được cấp bằng dịch vụ/quy trình an toàn, không hiện trong cloud-init logs.
- [ ] Bootstrap có log, error handling, marker/version và điều kiện sẵn sàng rõ.
- [ ] Không chạy migration DB phá vỡ dữ liệu từ từng instance khi scale-out.
- [ ] Có kế hoạch thay thế máy và rollback khi image/user data mới lỗi.
- [ ] Bảo vệ disk/snapshot/log, retention và audit đúng chính sách tổ chức.

### 15.3. Các loại chi phí liên quan

| Thành phần | Tác động chi phí |
| --- | --- |
| ECS instance và thời gian chờ bootstrap | Máy tính phí trong khi chưa phục vụ request, tùy model billing |
| System/data disk, snapshot, image | Dung lượng và snapshot có thể tính phí |
| NAT Gateway, EIP, outbound traffic | Download package/artifact và gọi API ngoài Internet |
| OSS và request | Lưu/tải artifact, log và dữ liệu ứng dụng |
| Log/monitoring | Agent, ingest, retention và dashboard |
| Auto Scaling | Nhiều máy boot đồng thời có thể tạo đỉnh chi phí |
| Package repository/private artifact server | Băng thông, số request hoặc dịch vụ trung gian |

Giá, tính phí theo giờ/giây, quota và dữ liệu truyền phụ thuộc Region/sản phẩm/gói. Đặt budget/cảnh báo chi phí trước lab và xóa instance, EIP/NAT, snapshot/volume/endpoint thử nghiệm sau khi hoàn tất nếu không còn cần.

## 16. Lab: từ tạo ECS tới health endpoint Spring Boot

**Mục tiêu:** tạo một ECS bằng user data dạng cloud-config, xác minh cloud-init đã chuẩn bị Java, user `orderapp`, thư mục và systemd unit; sau đó triển khai JAR và kiểm tra health.

### 16.1. Chuẩn bị

- Tài khoản Alibaba Cloud lab với quyền RAM được cấp hợp lệ, ngân sách hữu hạn.
- Region/Zone hỗ trợ ECS image phù hợp; một Linux image có cloud-init.
- VPC/vSwitch/Security Group có luồng quản trị an toàn và outbound cần thiết cho package repository.
- JAR Spring Boot đã build trong môi trường development/staging, có actuator `/actuator/health`.
- Công cụ truy cập ECS được phép; không dựa vào đăng nhập root công khai.
- Nội dung `#cloud-config` ở mục 6.1 được lưu thành payload trong thao tác tạo instance; không nhúng bí mật.

**Trước khi cấp phát:** kiểm tra tên package `java-17-openjdk-headless`, vị trí java binary, version cloud-init và cơ chế nhập user data của image/Console/API. Nếu image sử dụng Ubuntu, hãy điều chỉnh tên package và những chi tiết phụ thuộc distro.

### 16.2. Quy trình thực hành

1. Tạo ECS trong VPC và chọn image đã kiểm tra. Truyền user data theo đúng chế độ của Console/API.
2. Đợi máy boot, kiểm tra `cloud-init status` và log `cloud-init-output.log`. Nếu bootstrap lỗi, ghi lại lỗi thay vì tiếp tục deploy như đã thành công.
3. Xác minh `java -version`, user `orderapp`, thư mục `/opt/order-service`, unit file và marker.
4. Kiểm tra file `/etc/order-service/runtime.env` chỉ chứa thông tin không nhạy cảm.
5. Đưa `order-service.jar` tới ECS bằng kênh triển khai an toàn và kiểm tra checksum/artifact version.
6. Cấp các cấu hình/runtime secret cần thiết theo chính sách của môi trường.
7. Chạy `systemctl enable --now order-service` và kiểm tra `journalctl -u order-service`.
8. Gọi `curl http://127.0.0.1:8080/actuator/health` từ instance và thử qua ALB/kênh quản trị được phép.
9. Reboot instance lab có kiểm soát, xác minh systemd tự khởi động ứng dụng trong khi bootstrap user script không bị thực thi thêm ngoài dự kiến.
10. Tạo **instance mới** cùng image/user data; so sánh user, Java version, unit và thời gian sẵn sàng.
11. Ghi lại lỗi/chi phí và dọn dẹp tài nguyên sau khi lưu kết quả cần thiết.

### 16.3. Ma trận kiểm thử

| Kiểm thử | Kỳ vọng |
| --- | --- |
| Cloud-init đã nhận user data | Log và trạng thái phản ánh bootstrap được xử lý |
| Java runtime | `java -version` khớp yêu cầu ứng dụng |
| User không đặc quyền | `orderapp` tồn tại, không phải root và không đăng nhập bằng password |
| File cấu hình | Runtime env và systemd unit hiện diện đúng quyền |
| Marker bootstrap | Có sau khi các lệnh bắt buộc thành công |
| Chưa deploy JAR | Service chưa bị coi là ready chỉ vì ECS Running |
| Deploy JAR và bật service | `systemctl status` active, health endpoint trả OK |
| Không có EIP/egress cần thiết | Bootstrap có thể thất bại khi tải package; logs nêu nguyên nhân |
| Reboot | systemd điều khiển app, cloud-init không tự chạy lại toàn bộ user script theo mặc định |
| Instance mới cùng template | Cấu hình baseline nhất quán trong giới hạn phiên bản và repo đã pin |
| Secret exposure | Không có credential thật trong user data/log/artifact |
| Cleanup | Tài nguyên lab không còn phát sinh chi phí ngoài dự kiến |

### 16.4. Bài tập lỗi có kiểm soát

Chỉ làm trên **instance lab**:

- Thay package thành tên không tồn tại, quan sát lỗi package manager/cloud-init. Sửa template và tạo máy lab mới.
- Cắt egress outbound cho repository, phân biệt lỗi DNS/mạng với lỗi syntax cloud-config.
- Đưa vào cloud-config một lỗi indentation, dùng schema/log để nhận diện.
- Triển khai JAR không tương thích JDK, quan sát `UnsupportedClassVersionError` và sửa runtime/artifact.
- Giữ JAR đúng nhưng cấu hình RDS sai, so sánh app readiness với cloud-init success.
- Reboot sau khi bootstrap xong, quan sát cái gì được systemd khởi chạy và cái gì chỉ chạy once-per-instance.

Mỗi lỗi cần ghi: **triệu chứng → log chứng minh → nguyên nhân → cách sửa → lần xác minh sau**. Không cần tạo test tự động chỉ để xác nhận YAML chứa đúng chuỗi ban đầu; giá trị của bài kiểm tra nằm ở hành vi thực của ECS/JVM/OS.

## 17. Câu hỏi tự kiểm tra và hướng mở rộng

1. User data là gì và cloud-init làm vai trò gì trong ECS?
2. Vì sao ECS `Running` không chứng minh Spring Boot đã ready?
3. Điểm khác nhau giữa payload `#!/bin/bash` và `#cloud-config`?
4. `runcmd` chạy ở giai đoạn nào, và vì sao không nên mặc định nó chạy lại mỗi lần reboot?
5. Nếu bootstrap cần tải Java package mà ECS không có Internet egress, bước nào thất bại? Cách cấp đường mạng an toàn?
6. Vì sao không được đặt AccessKey/DB password trong user data, dù payload chỉ được dùng lúc tạo máy?
7. Khi dùng RAM role cho ECS, role giải quyết quyền gì? Còn database password và SQL authorization thuộc lớp nào?
8. Vì sao tạo custom image từ một máy đã chạy cloud-init cần quản lý state của cloud-init?
9. Tại sao pipeline phát hành JAR nên tách khỏi bootstrap máy chủ trong ứng dụng có nhiều bản release?
10. Auto Scaling tạo 20 ECS cùng lúc có thể khiến package repository hoặc RDS chịu tác động gì?
11. Nếu cloud-init báo done nhưng systemd service crash, phải kiểm tra log nào và quy trình phân loại ra sao?
12. Khi thay `user_data` bằng Terraform/provider, điều gì cần xác minh về update/recreate và việc chạy lại script?
13. Tại sao marker file không đủ để kết luận service thực sự healthy?
14. Để rút ngắn time-to-ready, khi nào nên chuyển từ user data dài sang custom image?
15. Những khoản chi phí phát sinh nào có thể tồn tại dù instance chỉ phục vụ cho lab?

**Bài tập mở rộng:** thiết kế một pipeline `IaC → ECS + RAM role → cloud-init baseline → lấy artifact phiên bản cụ thể → systemd → ALB health check` cho ứng dụng Java. Đề xuất cơ chế rollback khi bootstrap lỗi, artifact lỗi và DB chưa sẵn sàng. Ghi rõ thành phần nào có quyền thay VPC/ECS, thành phần nào chỉ có quyền tải OSS, và cách chứng minh credential không nằm trong user data.

## 18. Tài liệu chính thức cần đối chiếu khi triển khai

Ưu tiên kiểm tra hướng dẫn chính thức theo image, Region và phiên bản:

- **Alibaba Cloud ECS — Use instance user data:** định dạng payload, yêu cầu Base64, kích thước, thao tác tại Console/API và hỗ trợ từng hệ điều hành.
- **Alibaba Cloud ECS — Linux instance initialization/cloud-init:** cách image nhận user data, datasource, cloud-init version, module/stage và trạng thái chạy.
- **Alibaba Cloud ECS — Instance metadata / RAM roles:** cách nhận temporary credentials, bảo vệ metadata service, giới hạn truy cập.
- **Alibaba Cloud VPC / Security Groups / NAT Gateway:** mạng outbound cho package, OSS endpoint và kết nối private RDS.
- **Alibaba Cloud ECS Images / Custom Images / Auto Scaling:** image baseline, state cloud-init khi chụp image, quy trình thay instance và health checking.
- **Alibaba Cloud Cloud Assistant / monitoring/logging:** công cụ chạy lệnh quản trị, giám sát bootstrap và thu thập log.
- **Spring Boot / systemd / Java runtime:** endpoint health, runtime configuration, memory, shutdown và cách chạy JAR ổn định.
- **Alibaba Cloud Terraform provider hoặc ROS:** schema hiện hành của user data và cách tài nguyên thay đổi khi cập nhật template.

**Nguyên tắc cần nhớ:** Hãy coi **ECS user data** là chỉ dẫn đầu vào, **cloud-init** là bộ thực thi bên trong máy, **image** là baseline có version, còn **health check** là bằng chứng ứng dụng đã phục vụ được. Kết hợp các thành phần này với RAM role, mạng an toàn, artifact bất biến và CI/CD sẽ giúp triển khai Java/Spring Boot có thể lặp lại, mở rộng và kiểm soát được.
