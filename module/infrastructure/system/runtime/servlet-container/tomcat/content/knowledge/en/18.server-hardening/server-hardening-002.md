# Quyền trên conf, webapps, logs, temp và work

Một Apache Tomcat có HTTPS và authentication đúng vẫn có thể bị xâm nhập nghiêm trọng nếu tài khoản chạy server được phép sửa `server.xml`, thay WAR hoặc ghi JSP vào thư mục ứng dụng. Ngược lại, nếu khóa toàn bộ thư mục thành read-only, Tomcat có thể không khởi động được, không ghi log, không biên dịch JSP hoặc xử lý file upload thất bại. Bảo vệ filesystem vì vậy là bài toán **cấp đúng quyền cho từng loại dữ liệu và từng tác nhân**, không phải chọn một con số `chmod` rồi áp dụng cho tất cả.

Các thư mục `conf`, `webapps`, `logs`, `temp` và `work` có vai trò khác nhau: cấu hình, mã có thể thực thi, log, file tạm và scratch/cache. Bài học này giải thích ranh giới tin cậy, chính sách owner/group, quyền POSIX và Windows NTFS ACL, cách phối hợp với `CATALINA_HOME`/`CATALINA_BASE`, `autoDeploy`, `unpackWARs`, systemd sandbox, quy trình triển khai bất biến và phương pháp xử lý lỗi quyền trong production.

Các ví dụ hướng đến Apache Tomcat 11 nhưng nhiều nguyên tắc áp dụng được cho Tomcat 9/10.1. Với Tomcat 11, hỗ trợ cấu hình Java Security Manager đã bị loại bỏ; việc cô lập ứng dụng cần dựa vào identity của tiến trình, cơ chế hệ điều hành, container/VM và kiến trúc triển khai phù hợp.

## 1. Vì sao cần phân quyền theo thư mục?

Giả sử một Servlet gặp lỗ hổng arbitrary file write. Quyền của tài khoản service quyết định mức độ tổn hại:

| Vùng bị ghi | Hậu quả có thể xảy ra |
|---|---|
| `conf` | Sửa Connector, Realm, policy; thay cấu hình khi restart; lộ secret |
| `webapps` | Thêm WAR/JSP, thay class/JAR hoặc sửa code ứng dụng |
| `logs` | Xóa/sửa log, che dấu dấu vết, làm đầy disk |
| `temp` | Tạo file lớn, để lộ dữ liệu upload hoặc gây exhaustion |
| `work` | Phá cache/JSP compilation, ghi dữ liệu phát sinh hoặc làm đầy disk |

Mục tiêu hardening là: nếu ứng dụng bị khai thác, tiến trình Tomcat **không được sửa cấu hình hoặc phần mềm đang chạy**, trừ khi chính sách triển khai có chủ đích cần quyền đó. Những nơi phải writable vẫn cần quota, giám sát và quyền đọc hạn chế.

~~~mermaid
flowchart TD
    D["Admin / CI deployer"] -->|"Ghi khi phát hành"| S["conf + webapps"]
    T["Tomcat service account"] -->|"Chỉ đọc"| S
    T -->|"Ghi runtime"| L["logs"]
    T -->|"Ghi runtime"| P["temp"]
    T -->|"Ghi runtime"| W["work"]
    U["HTTP request"] --> A["Web application"]
    A -->|"Thực thi với quyền Tomcat"| T
    S -.-> Z["Hạn chế sửa config/mã nếu app bị chiếm"]
~~~

Sơ đồ là mô hình **immutable deployment**. Nếu Tomcat tự nhận WAR bằng Manager, `autoDeploy=true` hoặc tự giải nén WAR với `unpackWARs=true`, nó có thể cần ghi vào `webapps`. Khi đó cần chọn thiết kế quyền khác, thay vì cấu hình mâu thuẫn.

### Hai loại quyền cần phân biệt

**Quyền filesystem** (Linux UID/GID/mode/ACL, Windows NTFS ACL) xác định process được đọc/ghi một file hay directory. **Quyền HTTP** (Servlet authentication, authorization, role, security constraint) xác định request từ client có được truy cập endpoint hay không. Chúng bổ sung, không thay thế nhau.

Đường dẫn `WEB-INF` không được client truy cập trực tiếp qua HTTP nhưng vẫn có thể bị sửa qua một lỗ hổng file write nếu UID Tomcat có quyền ghi. Ngược lại, một file `server.xml` được chmod an toàn không tự bảo vệ một endpoint quản trị nếu ứng dụng có lỗi phân quyền.

## 2. CATALINA_HOME và CATALINA_BASE

Tomcat dùng:

- `CATALINA_HOME`: thư mục cài đặt binary, script và các JAR của Tomcat.
- `CATALINA_BASE`: thư mục cấu hình và dữ liệu của một instance đang chạy.

Mặc định hai biến có thể trỏ cùng nơi. Trong production nên cân nhắc tách biệt để nâng cấp binary độc lập với cấu hình ứng dụng.

~~~text
/opt/tomcat-11/                 # CATALINA_HOME
├── bin/
└── lib/

/srv/tomcat/instance-a/         # CATALINA_BASE
├── conf/
├── webapps/
├── logs/
├── temp/
└── work/
~~~

Đây là ví dụ, không phải đường dẫn bắt buộc. `Host.appBase` có thể khác `webapps`; `Host.workDir`/`Context.workDir` có thể đổi nơi lưu scratch; `java.io.tmpdir` và logging handlers có thể trỏ ra ngoài `BASE`. Phải xác định **đường dẫn hiệu lực** của instance trước khi thay owner/mode.

### Kiểm tra service identity và base directory

Trên Linux dùng systemd:

~~~bash
sudo systemctl cat tomcat
sudo systemctl show tomcat -p User -p Group -p Environment
~~~

Tên service `tomcat` chỉ minh họa; có thể là `tomcat11` hoặc một tên instance riêng. `EnvironmentFile`, startup script và systemd drop-in cũng có thể thay các biến khi chạy, do đó đừng chỉ dựa vào một dòng `Environment=`.

Trên Windows:

~~~powershell
Get-CimInstance Win32_Service -Filter "Name='Tomcat11'" |
    Select-Object Name, StartName, PathName
~~~

Kiểm tra `StartName` trước khi đánh giá NTFS ACL: service có thể chạy bằng local account, domain account hoặc virtual service account khác người đang đăng nhập.

## 3. Ma trận quyền theo mô hình bất biến

Trong một Tomcat instance chỉ đọc ứng dụng và không tự deploy:

| Vị trí | Tomcat đọc | Tomcat ghi | Owner nên xem xét | Rủi ro khi ghi quá rộng |
|---|---|---|---|---|
| `HOME/bin` và `HOME/lib` | Có | Không | Admin/root | Thay script hoặc JAR runtime |
| `BASE/conf` | Có | Không | Admin/root; group service đọc | Thay policy, lộ credential |
| `BASE/webapps` | Có | Không nếu deploy bất biến | Admin/deployer | Thêm WAR/JSP, thực thi code |
| `BASE/logs` | Tùy handler | Có | Tài khoản Tomcat | Sửa log, lộ dữ liệu, đầy disk |
| `BASE/temp` | Có | Có | Tài khoản Tomcat | Dữ liệu tạm/upload nhạy cảm |
| `BASE/work` | Có | Có | Tài khoản Tomcat | Jasper/JSP scratch và class phát sinh |
| Persistent storage bên ngoài | Theo ứng dụng | Theo ứng dụng | Identity chuyên biệt | Mất hoặc lộ dữ liệu nghiệp vụ |

Không có một bộ mode áp dụng đúng mọi hệ thống. Đặc biệt, **không cấp quyền ghi `webapps` nếu không thực sự cần**, nhưng cũng không khóa read-only khi vẫn kỳ vọng Tomcat Manager tự tải WAR hoặc `unpackWARs` tự tạo directory.

Mọi đường dẫn được truy cập đều cần quyền execute/traverse trên các directory cha. Một file cấu hình `0640` vẫn không đọc được nếu `/srv/tomcat` hoặc `instance-a` không cho group service traverse.

## 4. Service account và ranh giới quyền

Không chạy Tomcat dưới `root`/Administrator để giải quyết vấn đề cổng thấp hay lỗi permission. Tạo hoặc dùng tài khoản service chuyên dụng có quyền tối thiểu; nếu cần cổng 80/443, cân nhắc reverse proxy, socket/capability giới hạn hoặc kiến trúc khác thay vì chạy cả JVM với đặc quyền root.

Một policy thường dùng trên Linux:

~~~text
Runtime UID: tomcat
Runtime GID: tomcat
conf/ owner: root, group: tomcat (read/traverse, no write)
webapps/ owner: root hoặc deployer, group: tomcat (read/traverse)
logs/ owner: tomcat
temp/ owner: tomcat
work/ owner: tomcat
~~~

Tài khoản service không nên có quyền sudo, sửa systemd unit, thay JDK/JRE, cài package, ghi `CATALINA_HOME/bin` hoặc đăng nhập SSH từ xa. Nếu có một ứng dụng khác chạy trên cùng UID, file permissions không tự tạo cách ly: tiến trình có cùng UID có thể truy cập các tài nguyên mà UID đó được phép.

**Tomcat 11 không còn cơ chế cấu hình Java Security Manager** như trước. Muốn cô lập các ứng dụng có mức tin cậy khác nhau, ưu tiên instance/UID/container/VM riêng, không chỉ dùng Context path hoặc webapp classloader.

## 5. conf: read-only đối với runtime

Thư mục `conf` thường chứa:

- `server.xml`: Connector, Realm, Engine/Host/Context, JNDI resources.
- `web.xml`: default Servlet/filter và policy liên quan.
- `context.xml` và Context descriptors dưới `conf/Catalina/localhost/`.
- `logging.properties`: cấu hình JULI.
- `tomcat-users.xml` nếu dùng UserDatabase/Realm.
- Các file tham chiếu keystore, certificate, credential hoặc tích hợp nội bộ.

**Cấu hình là nguồn tin cậy của Tomcat**, không phải dữ liệu ứng dụng được ghi lúc chạy. Service cần đọc chúng nhưng thường không nên được phép chỉnh sửa. Với `tomcat-users.xml`, file backup và các file chứa connection credential cần cùng mức bảo vệ như file chính.

Gợi ý mode trong mô hình immutable:

| Thành phần | Owner/group | Mode mẫu |
|---|---|---|
| `conf/` và các thư mục con | `root:tomcat` | `0750` |
| `server.xml`, `web.xml`, `logging.properties` | `root:tomcat` | `0640` |
| File secret riêng | Admin và group hẹp nhất | `0640` hoặc chặt hơn |
| `conf/*.bak`, bản backup | Kho backup riêng | Không world-readable |

`0750` cho directory nghĩa là owner có quyền đầy đủ, group được list/traverse, others không có quyền. `0640` cho file nghĩa là owner đọc/ghi, group chỉ đọc. Các mode này chỉ là **baseline**, cần bổ sung ACL hoặc policy riêng nếu file có yêu cầu bảo mật cao hơn.

### Keystore và private key

Private key dùng cho TLS có thể được lưu trong secret mount hoặc directory riêng, không nhất thiết nằm trong `conf`. Service phải được đọc **đúng key cần thiết** và đường dẫn cha, không được mở quyền đọc mọi secret.

- Không lưu password/keystore trong WAR hoặc repository công khai.
- Chỉ tài khoản vận hành được thay file và rotate secret.
- Cấp read-only cho service, hạn chế khả năng sửa/đổi tên.
- Kiểm tra owner/group của symlink và target thật khi dùng mount secret.
- Đánh giá tác động restart/reload TLS của Connector đang sử dụng.

Không dùng `chmod 644` trên private key chỉ để Tomcat đọc được. Nếu gặp `Permission denied`, xác định đúng UID/GID rồi cấp quyền nhỏ nhất.

## 6. webapps: hai chiến lược deploy không thể trộn lẫn

`webapps` thường là `Host.appBase`. Ứng dụng được đóng gói thành WAR hoặc directory exploded. Nếu tiến trình có quyền ghi ở đây, một lỗ hổng trong webapp có thể thêm JSP/WAR độc hại hoặc thay class/JAR.

### A. Immutable deployment: Tomcat chỉ đọc

CI/deployer tạo và kiểm chứng artifact, triển khai trong cửa sổ có kiểm soát rồi chạy Tomcat dưới tài khoản chỉ đọc. Ví dụ Host:

~~~xml
<Host name="localhost"
      appBase="webapps"
      deployOnStartup="true"
      autoDeploy="false"
      unpackWARs="false" />
~~~

Ví dụ phù hợp khi dùng **exploded directory đã chuẩn bị** hoặc WAR nén được Tomcat phục vụ mà không cần tự giải nén. Trong trường hợp đó Tomcat không cần quyền ghi `webapps`. `autoDeploy=false` đồng nghĩa thay file khi JVM đang chạy không tự được quét liên tục; phải có cơ chế release/restart hoặc deployment riêng.

Nếu chọn exploded directory, đừng để thêm WAR cùng base name trong `appBase` một cách không kiểm soát. Nếu chọn WAR nén với `unpackWARs=false`, kiểm thử ảnh hưởng tới JAR scanning và các framework cần tài nguyên dạng file.

### B. Runtime deployment: Tomcat có quyền ghi appBase

Ví dụ Host:

~~~xml
<Host name="localhost"
      appBase="webapps"
      deployOnStartup="true"
      autoDeploy="true"
      unpackWARs="true" />
~~~

Nếu Tomcat tự giải nén `shop.war` thành `webapps/shop/`, **nó phải có quyền tạo file/directory ở vị trí đó**. Tomcat Manager và các chức năng deploy runtime cũng có thể cần ghi `webapps`. Không thể kỳ vọng cả hai việc: khóa `webapps` read-only tuyệt đối và vẫn tự triển khai/giải nén vào đó.

Khi dùng cách B, giảm rủi ro bằng cách bảo vệ Tomcat Manager, giới hạn IP nguồn, yêu cầu credential mạnh, ghi audit deployment, chỉ tin artifact đã được duyệt, tách ứng dụng không cùng trust domain và tránh cấp write cho `conf`/`bin`/`lib`.

### Không đặt dữ liệu người dùng vào webapps

Không lưu hóa đơn, ảnh upload, cache cần bền vững hoặc trạng thái session lâu dài trong `webapps/shop/uploads`. Khi WAR được cập nhật, Tomcat có thể xóa/tạo lại directory exploded. Dữ liệu nghiệp vụ nên nằm trong object storage, database hoặc volume riêng có quota, backup và identity phù hợp.

## 7. logs: ghi được nhưng không public-read

`logs` thường chứa JULI logs, Catalina, localhost và access log, tùy cấu hình. Log có thể ghi IP, URI, user, session metadata, exception, tên bảng/host nội bộ; một ứng dụng lỗi còn có thể ghi token hoặc dữ liệu người dùng.

Điểm khởi đầu trên Linux:

~~~text
logs/              tomcat:tomcat  0700 hoặc 0750
logs/*.log         tomcat:tomcat  0600 hoặc 0640
~~~

Chỉ cho nhóm log collector/ops đọc khi thực sự cần; không cấp write chỉ vì collector cần đọc. Nếu log collector chạy dưới UID khác, dùng dedicated group hoặc ACL rõ ràng.

### Rotation, retention và integrity

- File log sau rotation phải có owner/group/mode đúng, không bị world-readable.
- Kết hợp đúng cơ chế JULI/AccessLogValve rotation với công cụ logrotate bên ngoài.
- Không dùng `copytruncate` mà chưa đánh giá khả năng mất log trong khoảng copy/truncate.
- Giới hạn dung lượng, retention và lưu backup ở nơi có quyền tương đương.
- Ghi log tập trung hoặc lưu bất biến từ xa nếu cần chứng cứ chống sửa đổi.

Log thuộc quyền ghi của Tomcat **không thể tự chống sửa đổi bởi chính tiến trình Tomcat đã bị xâm nhập**. Filesystem DAC không đủ để bảo đảm log tamper-proof; cần pipeline log độc lập/append-only hoặc remote collection.

Một lỗi phổ biến: log đầu tiên được tạo khi admin chạy Tomcat bằng root, sau đó service account không thể append. Phải kiểm tra và sửa owner của **file cụ thể** hoặc chính sách rotation, không mở cả `logs` thành `0777`.

## 8. temp: file tạm có thể chứa dữ liệu nhạy cảm

`CATALINA_BASE/temp` thường là temporary directory mặc định của instance, nhưng ứng dụng/JVM có thể dùng đường dẫn khác qua `java.io.tmpdir`. Nguồn dữ liệu tạm gồm:

- Multipart file upload.
- File do thư viện tạo qua Java temporary-file APIs.
- Các bản sao tài nguyên khi dùng cơ chế như `antiResourceLocking`.
- Dữ liệu trung gian của report, export hoặc xử lý media.

Policy tham khảo:

~~~text
temp/    tomcat:tomcat    0700
~~~

Quyền `0700` ngăn người dùng OS khác duyệt và đọc file tạm. Nếu nhiều WAR chạy cùng UID, `0700` không cô lập giữa các WAR; cần process/UID/container riêng nếu dữ liệu thuộc các trust domain khác nhau.

### Giới hạn dung lượng và cleanup

- Đặt giới hạn request/file upload và dung lượng temp storage.
- Dùng API tạo file tạm an toàn với tên khó đoán, không ghép path từ input không tin cậy.
- Xóa file khi thành công, thất bại, request bị hủy hoặc hết TTL.
- Theo dõi quota, bytes/inodes và số file stale.
- Không định kỳ xóa đệ quy `temp` trong lúc process đang dùng mà không kiểm chứng.

Thư mục `/tmp` dùng chung với sticky bit `1777` không tự thay thế vùng temp riêng của Tomcat. Sticky bit hạn chế xóa file của người khác trong directory nhưng không ngăn mọi trường hợp đọc file sai mode hoặc race/symlink.

## 9. work: JSP compiler và scratch directory

Tomcat dùng `work` làm vùng làm việc của Context. Jasper có thể dịch JSP thành mã Java rồi biên dịch thành class, ví dụ:

~~~text
$CATALINA_BASE/work/
└── Catalina/
    └── localhost/
        └── shop/
            └── org/apache/jsp/
                ├── index_jsp.java
                └── index_jsp.class
~~~

`jakarta.servlet.context.tempdir` là ServletContext attribute chứa thư mục scratch; `Host.workDir` và `Context.workDir` có thể thay vị trí. Thông thường runtime cần đọc và ghi:

~~~text
work/    tomcat:tomcat    0700 hoặc quyền tương đương
~~~

Nếu khóa `work` read-only mà Jasper vẫn biên dịch JSP, request đầu tiên có thể gặp `JasperException`, `FileNotFoundException` hoặc `Permission denied`. Nếu đã precompile JSP và muốn khóa chặt `work`, phải kiểm thử **mọi** đường ghi runtime khác trước khi giảm quyền.

### work không phải nơi lưu dữ liệu bền vững

Java/class do Jasper sinh là cache/artifact phát sinh có thể được tạo lại. Không đưa session state, upload lâu dài hoặc dữ liệu nghiệp vụ cần backup vào đây. Không xóa `work` khi ứng dụng đang hoạt động chỉ vì response JSP cũ; phải xác định cache, deployment và quy trình cleanup đúng trước.

## 10. Quyền trên các directory cha và đường dẫn thực

File mode không nói hết chính sách. Nếu `conf/server.xml` là `0640` và group có quyền read nhưng directory cha không cho execute/traverse, Tomcat vẫn không đọc được. Ngược lại, owner của directory có quyền ghi có thể rename/xóa file ngay cả khi file mode là read-only.

Trên Linux:

~~~bash
namei -l /srv/tomcat/instance-a/conf/server.xml
stat -c '%A %U:%G %n' /srv/tomcat/instance-a/conf/server.xml
getfacl /srv/tomcat/instance-a/conf
~~~

`getfacl` hữu ích khi có ACL mở rộng; `ls -l`/`stat` không luôn thể hiện hết các user/group được cấp quyền.

Đường dẫn có thể là symlink, bind mount hoặc mount secret. Phải kiểm tra cả target, filesystem, SELinux/AppArmor policy và các directory cha. Không tùy ý bật cơ chế cho phép web application đi qua symlink ra ngoài `docBase` chỉ để chữa lỗi file not found.

## 11. Cấu hình permission minh họa trên Linux

Phần này chỉ mô tả **mô hình immutable deployment** với các giả định:

~~~text
CATALINA_HOME=/opt/tomcat-11
CATALINA_BASE=/srv/tomcat/instance-a
Service user/group=tomcat:tomcat
conf/webapps: root sở hữu, Tomcat chỉ đọc
logs/temp/work: Tomcat sở hữu, có quyền ghi
Deployment: quản lý riêng, không yêu cầu ghi vào appBase
~~~

Những lệnh bên dưới chỉ là ví dụ để học; **không chạy nguyên khối trên production**. Trước tiên phải xác minh đường dẫn, service account, symlink/mount, việc deploy WAR và nhu cầu ghi file thực tế. Đặc biệt, nếu Tomcat đang dùng `unpackWARs=true` và cần tự giải nén WAR, cách đặt `webapps` read-only có thể làm deploy thất bại.

### Bước 1: Kiểm kê và sao lưu baseline

~~~bash
id tomcat
stat -c '%A %U:%G %n' /srv/tomcat/instance-a
stat -c '%A %U:%G %n' /srv/tomcat/instance-a/conf
stat -c '%A %U:%G %n' /srv/tomcat/instance-a/webapps
stat -c '%A %U:%G %n' /srv/tomcat/instance-a/logs
stat -c '%A %U:%G %n' /srv/tomcat/instance-a/temp
stat -c '%A %U:%G %n' /srv/tomcat/instance-a/work
~~~

Với hệ thống dùng ACL mở rộng, có thể lưu snapshot bằng `getfacl` qua quy trình cấu hình được phê duyệt. Kiểm tra quyền của `/srv`, `/srv/tomcat` và `instance-a` trước khi đánh giá file con.

### Bước 2: Chỉ cấp quyền đọc cho runtime trên conf và webapps

~~~bash
# CHỈ ÁP DỤNG sau khi đã kiểm tra đường dẫn và chế độ deployment.
sudo chown -R root:tomcat /srv/tomcat/instance-a/conf
sudo chown -R root:tomcat /srv/tomcat/instance-a/webapps

# Directory cần quyền traverse (x), file thường không cần executable bit.
sudo find /srv/tomcat/instance-a/conf -type d -exec chmod 0750 {} +
sudo find /srv/tomcat/instance-a/conf -type f -exec chmod 0640 {} +
sudo find /srv/tomcat/instance-a/webapps -type d -exec chmod 0750 {} +
sudo find /srv/tomcat/instance-a/webapps -type f -exec chmod 0640 {} +
~~~

Những lệnh `find` này không cố ý đi theo symlink. Với bind mount, hard link, file có ACL đặc biệt hoặc native executable mà ứng dụng cần, phải đánh giá ngoại lệ trước khi áp dụng. Không dùng `chmod -R 0750` trên cả cây để tránh gắn executable bit cho những file không cần thiết.

`chown -R` cũng không nên áp dụng lên một vùng `webapps` đang được shared với hệ thống triển khai khác khi chưa phối hợp. Một thay đổi ownership không chủ đích có thể làm hỏng pipeline release hoặc khiến rollback không ghi được artifact.

### Bước 3: Cấp quyền ghi cho đúng ba thư mục runtime

~~~bash
sudo install -d -o tomcat -g tomcat -m 0700 \
    /srv/tomcat/instance-a/logs \
    /srv/tomcat/instance-a/temp \
    /srv/tomcat/instance-a/work
~~~

`install -d` tạo hoặc đặt owner/mode của directory mục tiêu; **không tự điều chỉnh owner của tất cả file con đã tồn tại**. Nếu một file log được tạo từ lần chạy bằng root trước đó, phải kiểm tra và thay đúng file/rotation policy, không tự động `chown -R` mọi dữ liệu ngoài phạm vi đã duyệt.

Đảm bảo directory cha `instance-a` cho UID/GID service traverse. Thư mục `0700` thuộc `tomcat` bên trong parent `0750` thuộc `root:tomcat` là một mô hình hợp lệ nếu các cấp cha khác cũng cho traverse.

### Bước 4: Kiểm tra bằng chính service account

~~~bash
# Phải thành công: đọc cấu hình.
sudo -u tomcat test -r /srv/tomcat/instance-a/conf/server.xml
echo "conf readable exit code: $?"

# Phải thất bại trong mô hình immutable: ghi conf/webapps.
sudo -u tomcat test -w /srv/tomcat/instance-a/conf
echo "conf writable exit code (expect nonzero): $?"

sudo -u tomcat test -w /srv/tomcat/instance-a/webapps
echo "webapps writable exit code (expect nonzero): $?"

# Phải thành công: ghi vùng runtime.
sudo -u tomcat test -w /srv/tomcat/instance-a/logs
echo "logs writable exit code: $?"

sudo -u tomcat test -w /srv/tomcat/instance-a/temp
echo "temp writable exit code: $?"

sudo -u tomcat test -w /srv/tomcat/instance-a/work
echo "work writable exit code: $?"
~~~

Với `test`, exit code `0` nghĩa là điều kiện đúng; khác `0` nghĩa là sai. Trong mô hình đã chọn, `conf`/`webapps` phải **không ghi được**, còn `logs`/`temp`/`work` phải ghi được.

Đây mới là kiểm tra quyền theo UID ngoài process service. Nếu dùng systemd sandbox, SELinux/AppArmor hoặc container mount namespace, kết quả chạy bằng `sudo -u` có thể khác quyền hiệu lực của Tomcat. Phải tiếp tục thử trong đúng môi trường service.

### Bước 5: Smoke test các hành vi thật

- Tomcat khởi động và đọc được `server.xml`/`logging.properties`.
- WAR hoặc exploded application được deploy từ nguồn đã chuẩn bị.
- JSP compile được khi cần, không gặp lỗi ghi vào `work`.
- JULI và AccessLogValve tạo log mới, rotation hoạt động.
- Multipart upload và file tạm được tạo/xóa đúng.
- Nếu Tomcat tự kết thúc TLS, keystore/private key được đọc thành công.
- Service không thể sửa `conf`/`webapps` khi chính sách immutable cấm.

Không kết luận đã hardening xong chỉ vì lệnh `stat` hiển thị mode mong muốn.

## 12. umask: quyền cho file tạo mới

`chmod` sửa quyền hiện có; **umask** ảnh hưởng những quyền bị bỏ đi lúc tiến trình tạo file/directory tương lai.

| umask | File tạo từ mode cơ sở 0666 | Directory tạo từ mode cơ sở 0777 |
|---|---|---|
| `0022` | `0644` | `0755` |
| `0027` | `0640` | `0750` |
| `0077` | `0600` | `0700` |

Tài liệu bảo mật Tomcat 11 ghi nhận bản phân phối `.tar.gz` trên Unix có mặc định umask `0027` để các file như log và WAR giải nén không world-readable. Tài liệu cũng mô tả một mô hình vận hành riêng ở ASF với umask `0007`. **Không suy ra umask hiệu lực của mọi hệ thống chỉ từ hướng dẫn chung**: package của OS, systemd unit, container entrypoint hoặc startup script tự viết có thể đặt giá trị khác.

Ví dụ với systemd:

~~~ini
[Service]
UMask=0027
~~~

Giá trị này phải nằm trong unit/override của service thật, không phải chỉ được gõ `umask 0027` ở terminal của người quản trị. `UMask` không thay đổi owner/mode các file đã tạo trước đó, cũng không thay thế NTFS ACL hoặc Linux ACL.

Nếu log collector không cần group-read, có thể cân nhắc `0077`; nhưng phải kiểm thử log collection và mọi quy trình backup/rotation đang phụ thuộc group permission.

## 13. Hardening thêm bằng systemd và container

Filesystem owner/mode là lớp nền. Với systemd, có thể thêm sandbox ở cấp process để ngăn ghi những vị trí không được phê duyệt ngay cả khi Unix mode vô tình quá rộng.

Ví dụ **fragment tham khảo**, không phải service unit hoàn chỉnh:

~~~ini
[Service]
User=tomcat
Group=tomcat
UMask=0027
NoNewPrivileges=true
ProtectSystem=strict
ProtectHome=true
PrivateTmp=true
ReadWritePaths=/srv/tomcat/instance-a/logs
ReadWritePaths=/srv/tomcat/instance-a/temp
ReadWritePaths=/srv/tomcat/instance-a/work
~~~

Ý nghĩa:

- `ProtectSystem=strict` tạo chế độ filesystem phần lớn read-only trong mount namespace của service.
- `ReadWritePaths` liệt kê vùng được **phép** ghi trong sandbox, không tự cấp quyền khi ACL/mode vẫn từ chối.
- `NoNewPrivileges=true` hạn chế quá trình nâng đặc quyền qua exec.
- `ProtectHome=true` giới hạn một số đường dẫn home; cần kiểm thử nếu keystore, JDK hoặc app data ở đó.
- `PrivateTmp=true` tạo vùng `/tmp`/`/var/tmp` riêng cho service; nó không tự bảo vệ `CATALINA_BASE/temp` nếu JVM sử dụng đường dẫn này.

Nếu service dùng `autoDeploy`/`unpackWARs` hoặc Manager upload WAR, sandbox ví dụ sẽ có khả năng **chặn chính quy trình deploy** vì `webapps` không nằm trong `ReadWritePaths`. Phải chọn kiến trúc trước khi áp sandbox, không mở toàn bộ `/srv` chỉ để làm hết lỗi.

Một unit production còn cần `ExecStart`, `ExecStop`, Java environment, `WorkingDirectory`, PID/runtime directory, logging, network và tài nguyên khác. Những đường dẫn JFR, heap dump, JMX agent, instrumentation hoặc app cache cũng phải được kiểm tra.

### Nếu Tomcat chạy trong container/Kubernetes

Các nguyên tắc tương ứng:

- Chạy bằng UID/GID không phải root.
- Giữ image layer và mã triển khai read-only khi có thể.
- Mount writable volume/tmpfs chỉ cho `logs`/`temp`/`work` và data cần bền vững.
- Mount secret ở chế độ read-only với identity phù hợp.
- Dùng quota/`sizeLimit` cho volume dữ liệu tạm nếu nền tảng hỗ trợ.
- Kiểm thử `readOnlyRootFilesystem` với Jasper, file upload và `java.io.tmpdir`.
- Hạn chế quyền container, không mount Docker socket hoặc host filesystem không cần thiết.

Nếu log được đưa thẳng tới stdout/stderr, có thể không cần file logs riêng cho từng handler; nhưng vẫn phải xác minh JULI/ứng dụng không cố ghi file đến một directory read-only.

## 14. Windows: quản lý bằng NTFS ACL

Windows không dùng `chmod 0750`. Quyền được kiểm soát bởi NTFS ACL và identity mà service thực sự dùng.

Một số service Tomcat chạy bằng:

- Local hoặc domain account chuyên dụng.
- Built-in `LocalService`/`NetworkService` theo cấu hình.
- Virtual service account nếu đã cấu hình phù hợp.

Đừng giả định service tên `Tomcat11` nhất định dùng `NT SERVICE\Tomcat11`; hãy kiểm tra `StartName` trước.

| Thư mục | Quyền runtime trong mô hình immutable | Quyền của admin/deployer |
|---|---|---|
| `conf` | Read / Read & Execute | Modify hoặc Full Control theo chính sách |
| `webapps` | Read / Read & Execute | Modify |
| `logs` | Modify | Đọc/audit/rotation |
| `temp` | Modify | Quản lý cleanup |
| `work` | Modify | Quản lý cleanup |

Kiểm tra:

~~~powershell
Get-CimInstance Win32_Service -Filter "Name='Tomcat11'" |
    Select-Object Name, StartName

Get-Acl 'C:\Tomcat\instance-a\conf' | Format-List
icacls 'C:\Tomcat\instance-a\webapps'
icacls 'C:\Tomcat\instance-a\logs'
icacls 'C:\Tomcat\instance-a\temp'
icacls 'C:\Tomcat\instance-a\work'
~~~

Trước khi dùng `icacls /grant` hoặc `/remove`, kiểm tra ACL inheritance, `SYSTEM`, tài khoản backup, admin và service identity. **Không chạy `icacls /reset` hoặc `/inheritance:r` trên toàn bộ cây mà không có snapshot và phương án khôi phục**, vì có thể làm mất quyền của service hoặc quản trị viên.

Nếu Tomcat chạy bằng Windows service, thử nghiệp vụ dưới chính service account; việc khởi động bằng PowerShell Administrator thành công không chứng minh service account có đủ quyền.

## 15. Khi quyền Unix mode đúng nhưng vẫn Permission denied

Một số cơ chế khác có thể quyết định kết quả:

| Lớp | Ví dụ vấn đề | Hướng xác minh |
|---|---|---|
| Directory cha | File readable, parent thiếu execute | `namei -l` |
| Linux ACL | Một user/group bị deny hoặc ACL effective khác | `getfacl` |
| SELinux | Label hoặc policy chặn Tomcat đọc/ghi | Audit log, `getenforce`, `ls -Z` |
| AppArmor | Profile từ chối một đường dẫn | Kernel/audit logs và profile |
| systemd sandbox | `ProtectSystem` hoặc `ReadWritePaths` chặn | Unit/override hiệu lực, journal |
| Container mount | Volume read-only hoặc UID/GID mapping sai | Mount config, securityContext |
| Filesystem | Read-only remount, quota, hết inode | `mount`, `df -h`, `df -i` |
| Log rotation | File mới thuộc root, mode khác trước | File owner, logrotate, JULI |
| Symlink | Target nằm ngoài path được phép | `readlink`, `namei`, ACL target |

Không tắt SELinux/AppArmor trên toàn hệ thống để chữa một lỗi. Xem audit log rồi điều chỉnh label/policy theo cấu hình được hỗ trợ và phê duyệt.

### Bảng triệu chứng theo Tomcat

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Startup lỗi đọc `server.xml` | `conf` hoặc parent không readable/traversable | Kiểm tra identity và `namei` |
| TLS Connector không khởi động | Keystore/private key không đọc được | Kiểm tra đúng file, owner và mount secret |
| Không tạo được JULI log | `logs` không writable hoặc file cũ root-owned | Kiểm tra log destination và mode file |
| WAR không được giải nén | `webapps` read-only khi `unpackWARs=true` | Chọn lại deploy mode hoặc cấp quyền có kiểm soát |
| Manager upload WAR thất bại | appBase bị khóa hoặc service thiếu quyền | Xác minh Manager mode và `webapps` |
| JSP lỗi compile | `workDir`/`scratchdir` không writable | Xem Jasper stack trace và work path |
| Upload file thất bại | `temp`/`java.io.tmpdir` không writable hoặc đầy | Kiểm tra quota, limits và temp path |
| Chạy bằng admin được, chạy service lỗi | Khác UID/GID/ACL/systemd sandbox | Xác nhận service identity |
| Log collector mất log sau rotation | File mới group/mode không phù hợp | Sửa rotation/umask/ACL |
| Container start lỗi với rootfs read-only | Chưa mount writable path runtime | Bổ sung volume đúng nơi cần |
| Disk đầy hoặc inodes hết | Log/temp/work tăng không giới hạn | Retention, quota, cleanup an toàn |

### Quy trình xử lý lỗi theo thứ tự

1. Ghi lại operation thất bại: đọc, tạo, ghi, rename, xóa, execute hoặc traverse.
2. Xác định chính xác đường dẫn trong stack trace/log, không đoán từ tên thư mục mặc định.
3. Xác định UID/GID/service account, `CATALINA_BASE` và mount thực tế.
4. Kiểm tra owner/mode/ACL cả file lẫn tất cả directory cha.
5. Kiểm tra policy SELinux/AppArmor, systemd sandbox hoặc container mounts.
6. Kiểm tra dung lượng, inode, quota và trạng thái read-only của filesystem.
7. Sửa **phạm vi nhỏ nhất** có thể, không mở quyền toàn bộ instance.
8. Chạy smoke test và kiểm tra cả negative permission test sau thay đổi.

Ví dụ:

~~~bash
sudo journalctl -u tomcat --since '1 hour ago'
namei -l /srv/tomcat/instance-a/work/Catalina/localhost
df -h /srv/tomcat/instance-a
df -i /srv/tomcat/instance-a
~~~

`journalctl` và `namei` có thể cần quyền quản trị hoặc không có sẵn trên một số distribution. Thay bằng công cụ tương đương khi cần.

## 16. Hai anti-pattern đặc biệt nguy hiểm

### Anti-pattern 1: chmod 777 toàn bộ Tomcat

~~~bash
# KHÔNG CHẠY: mọi user có thể sửa cấu hình và mã ứng dụng.
chmod -R 777 /srv/tomcat/instance-a
~~~

Việc này làm mất ranh giới giữa config/code bất biến và runtime scratch, đồng thời có thể tạo điều kiện cho user khác sửa WAR hoặc nội dung cấp quản trị.

### Anti-pattern 2: cho Tomcat sở hữu tất cả config và binary

~~~bash
# KHÔNG CHẠY: tài khoản ứng dụng có thể thay cả phần mềm Tomcat.
chown -R tomcat:tomcat /opt/tomcat-11 /srv/tomcat/instance-a
~~~

Sau thao tác này, một lỗi file-write trong ứng dụng có thể trở thành sửa mã và cấu hình rộng hơn nhiều. Nếu hệ thống đang ở trạng thái này, khôi phục từng subtree theo baseline có backup và kiểm thử, thay vì áp một lệnh chmod khác để che vấn đề.

## 17. Kiểm toán và phát hiện drift

Một chính sách permission tốt cần được giám sát sau deploy:

- Owner/group/mode/ACL bất thường trên `conf`/`webapps`.
- Thay đổi checksum `server.xml`, Context descriptor và artifact WAR ngoài pipeline.
- File JSP/WAR/JAR mới bất thường trong `webapps`.
- Một symlink/mount mới dẫn ra ngoài vùng dự kiến.
- File trong `temp`/`work` quá cũ hoặc tăng dung lượng đột biến.
- Log bị dừng, bị xóa, rotation sai hoặc chuyển quyền cho user khác.
- Tài khoản service được thêm vào group đặc quyền hoặc chạy bằng root.
- Thay đổi systemd sandbox/SELinux/AppArmor/container mounts.

Ví dụ tìm file/directory có quyền world-writable trong một filesystem đã xác định:

~~~bash
sudo find /srv/tomcat/instance-a -xdev -perm -0002 -print
~~~

Ví dụ kiểm tra nhanh owner/mode:

~~~bash
stat -c '%a %U:%G %n' /srv/tomcat/instance-a/conf
stat -c '%a %U:%G %n' /srv/tomcat/instance-a/webapps
stat -c '%a %U:%G %n' /srv/tomcat/instance-a/logs
stat -c '%a %U:%G %n' /srv/tomcat/instance-a/temp
stat -c '%a %U:%G %n' /srv/tomcat/instance-a/work
~~~

Với `logs/temp/work`, file mới là hành vi bình thường; nên phân biệt tăng trưởng hợp lệ với thay đổi bất thường bằng baseline, retention và metric. Với `conf/webapps` trong mô hình immutable, thay đổi ngoài kỳ triển khai cần được điều tra.

## 18. Quy trình rollout quyền trong production

Đề xuất triển khai theo các bước có thể rollback:

1. **Inventory:** ghi nhận Tomcat version, `CATALINA_HOME`/`BASE`, Host.appBase, workDir, tempdir và log destinations.
2. **Identity:** xác nhận tài khoản chạy process; không suy từ tên thư mục hoặc account đang login.
3. **Deployment mode:** chọn rõ immutable, autoDeploy, Manager upload và chính sách unpack WAR.
4. **Data classification:** phân loại config/code, writable runtime, secrets và dữ liệu bền vững.
5. **Baseline:** lưu owner/mode/ACL, mount labels, systemd settings và artifact checksum.
6. **Staging:** áp chính sách mới trên môi trường tương đương production.
7. **Positive tests:** startup, app deployment, HTTPS, JSP, logging, upload và cleanup đều thành công.
8. **Negative tests:** account Tomcat không ghi được conf/webapps khi thiết kế cấm.
9. **Rollback check:** thử khôi phục quyền cũ và artifact nếu service fail.
10. **Progressive rollout:** đưa từng node ra khỏi load balancer, thay đổi, health check và đưa trở lại.
11. **Monitor:** journal, access log, permission denial, disk usage, deployment drift.
12. **Handover:** ghi runbook rõ ai được ghi vào từng directory, cách rotate log và quản lý secrets.

Việc hardening chỉ có ý nghĩa khi **server vẫn đáp ứng đúng chức năng và không thể ghi ngoài phạm vi được duyệt**.

## 19. Checklist hardening quyền trên năm thư mục

- [ ] Tomcat không chạy dưới root/Administrator; service identity chuyên dụng.
- [ ] Đã xác định đúng `CATALINA_HOME`, `CATALINA_BASE` và đường dẫn appBase hiệu lực.
- [ ] `CATALINA_HOME/bin` và `lib` không được runtime sửa.
- [ ] `conf` chỉ runtime đọc; mật khẩu, keystore và bản backup được giới hạn quyền.
- [ ] `webapps` read-only khi chọn immutable deployment.
- [ ] Nếu dùng autoDeploy/unpackWARs/Manager, đã ghi rõ lý do và giảm quyền tới mức cần thiết.
- [ ] `logs` ghi được, không world-readable và có retention/rotation phù hợp.
- [ ] Log collector có quyền đọc cần thiết, không tự có quyền sửa log.
- [ ] `temp` private, có upload size limits, quota và cleanup.
- [ ] `work` ghi được khi Jasper/JSP hoặc Context scratch cần.
- [ ] Dữ liệu nghiệp vụ cần giữ lâu nằm ngoài `webapps/temp/work`.
- [ ] Parent directories, symlink targets và bind mounts đều được kiểm tra.
- [ ] Umask của **process thực tế** được xác minh, không chỉ trong terminal quản trị.
- [ ] systemd sandbox/SELinux/AppArmor/container policies không mở rộng đặc quyền ngoài ý muốn.
- [ ] Windows NTFS ACL được kiểm tra với đúng `StartName` và inheritance.
- [ ] Không áp `chmod 777` hoặc `chown -R tomcat` lên toàn bộ instance/binary.
- [ ] Đã thử startup, JSP compile, TLS certificate read, log rotation, upload và rollback.
- [ ] Có baseline owner/mode/ACL và giám sát thay đổi file trong conf/webapps.
- [ ] Các ứng dụng khác trust boundary có process/UID/instance riêng khi cần.

## Kết luận

Bảo vệ filesystem của Tomcat bắt đầu bằng việc tách **cấu hình và mã được phát hành** khỏi **dữ liệu được tạo khi chạy**. `conf` và `webapps` nên chỉ cho Tomcat đọc trong mô hình triển khai bất biến; `logs`, `temp` và `work` thường cần quyền ghi nhưng phải hạn chế người đọc, có quota, retention và cleanup. Tài khoản Tomcat cần ít đặc quyền nhất có thể, không phải root.

Không có một lệnh `chmod` phù hợp mọi môi trường. `autoDeploy` và `unpackWARs` có thể cần ghi vào `webapps`; systemd/container read-only có thể chặn những đường dẫn `temp/work` thực sự cần ghi; Windows dùng ACL thay vì mode POSIX. Chính sách tốt là chính sách dựa trên topology cụ thể, kiểm thử đủ đường đi của ứng dụng và có quy trình rollback/giám sát drift.

## Tài liệu tham khảo

- [Apache Tomcat 11 — Security Considerations](https://tomcat.apache.org/tomcat-11.0-doc/security-howto.html)
- [Apache Tomcat 11 — Introduction: CATALINA_HOME và CATALINA_BASE](https://tomcat.apache.org/tomcat-11.0-doc/introduction.html)
- [Apache Tomcat 11 — Host Container Configuration](https://tomcat.apache.org/tomcat-11.0-doc/config/host.html)
- [Apache Tomcat 11 — Context Container Configuration](https://tomcat.apache.org/tomcat-11.0-doc/config/context.html)
- [Apache Tomcat 11 — Web Application Deployment](https://tomcat.apache.org/tomcat-11.0-doc/deployer-howto.html)
- [Apache Tomcat 11 — Logging](https://tomcat.apache.org/tomcat-11.0-doc/logging.html)
- [Apache Tomcat 11 — Manager App How-To](https://tomcat.apache.org/tomcat-11.0-doc/manager-howto.html)
- [Apache Tomcat 11 — Windows Service How-To](https://tomcat.apache.org/tomcat-11.0-doc/windows-service-howto.html)
- [Apache Tomcat — Migration Guide: Tomcat 11](https://tomcat.apache.org/migration-11.0.html)
