# Image bất biến, tài khoản không đặc quyền và quyền tệp

## 1. Mục tiêu của bài học

Khi đưa Apache Tomcat vào Docker hoặc Kubernetes, việc ứng dụng trả HTTP 200 mới chỉ chứng minh servlet container có thể xử lý một request. Một image dùng cho production còn phải có nguồn gốc kiểm chứng được, không cần quyền root, giới hạn rõ nơi được ghi dữ liệu, bảo vệ cấu hình và bí mật, đồng thời có quy trình phát hành và rollback tái lập được.

Bài thuộc chương **Dịch vụ và container** của module **RUNTIME_SERVLET_CONTAINER_TOMCAT**. Nội dung gắn với thực tế vận hành Tomcat cho Java web application: WAR, Connector, Servlet/JSP, session, JNDI, TLS, logging, JVM memory, health checks và troubleshooting.

Ba câu hỏi xuyên suốt:

1. **Image bất biến:** làm thế nào bảo đảm cùng một artifact, cùng phiên bản Tomcat/JDK và có thể truy vết từ source đến production?
2. **Tài khoản không đặc quyền:** tiến trình Tomcat có thực sự chạy bằng UID/GID hạn chế thay vì root, kể cả lúc startup và khi volume được mount?
3. **Quyền tệp:** vùng nào Tomcat chỉ cần đọc, vùng nào phải ghi; certificate, credentials, logs, temp, work và session data được phân quyền ra sao?

Sau bài học, người học có thể thiết kế Dockerfile và Kubernetes manifest theo nguyên tắc giảm đặc quyền, kiểm chứng runtime bằng bằng chứng thực, xử lý lỗi Permission denied mà không cần `chmod 777`, và thực hiện rollout với rollback đáng tin cậy.

## 2. “Image bất biến” có nghĩa chính xác là gì?

Container image là tập các layers được tạo khi build. Layers của một image đã được định danh bằng content digest là nội dung cố định; việc ứng dụng tạo file lúc runtime diễn ra trên lớp writable hoặc trên volume được gắn vào, **không ghi ngược vào image layers gốc**.

~~~text
Source + locked dependencies
             |
          CI build
             |
             v
      Image layers (read-only)
             |
       image digest sha256:...
             |
             v
  Container created from image
             |
             +-- writable container layer (nếu được phép)
             +-- mounted volumes / tmpfs
             |
           Tomcat process
~~~

Cần phân biệt:

- **Image immutable:** artifact đã build và được tham chiếu bằng digest không thay đổi nội dung.
- **Tag:** tên như `app:1.2.0` hoặc `latest` có thể bị registry trỏ lại một digest khác; tag không phải bằng chứng bất biến.
- **Container writable layer:** nhiều runtime cho phép ghi lên filesystem container mặc dù image layers bất biến.
- **`readOnlyRootFilesystem`:** kiểm soát runtime để ngăn ghi lên root filesystem của container; đây là điều khác với chỉ dùng image immutable.
- **Volume mount:** có thể vẫn ghi được tại đường mount cho phép, kể cả khi root filesystem read-only.
- **Immutable deployment:** mỗi bản phát hành dùng artifact mới, không SSH vào Pod sửa class/JAR rồi để thay đổi tồn tại ngoài pipeline.

Vì vậy, một image có digest cố định **chưa đủ** để kết luận Tomcat không ghi file tại runtime hoặc không thể bị thay đổi trạng thái trong container.

## 3. Tại sao ba chủ đề liên quan trực tiếp đến bảo mật?

Một tiến trình Tomcat có thể chịu rủi ro từ lỗ hổng Servlet/framework, cấu hình quản trị không an toàn, upload file, thư viện native, remote code execution hoặc lỗi triển khai. Nếu process có quyền quá rộng, sự cố có thể lan từ ứng dụng ra filesystem, host hoặc các workload khác.

| Biện pháp | Giảm loại rủi ro nào? | Không tự giải quyết điều gì? |
|---|---|---|
| Image theo digest, build tái lập | Tránh phát hành artifact không rõ nguồn gốc, hỗ trợ rollback | Không vá lỗ hổng nếu digest cũ còn lỗi |
| Non-root user | Giảm quyền trong container, hạn chế một số thao tác ghi/quản trị | Không thay thế sandbox và kernel hardening |
| Read-only root filesystem | Hạn chế sửa nội dung ứng dụng và ghi file tùy ý vào rootfs | Không ngăn ghi vào volume writable |
| File/dir permissions tối thiểu | Giới hạn đọc/ghi JAR, keys, logs, data | Không thay thế authentication/authorization |
| Dropped Linux capabilities | Giảm những đặc quyền bổ sung | Không ngăn mọi container escape |
| Secret mounts và network policy | Hạn chế lộ secret, cô lập đường truy cập | Không giải quyết secret đã bị application log |
| Security updates | Giảm known vulnerabilities | Không loại bỏ lỗi logic hoặc zero-day |

Mục tiêu là **defense in depth**: không giao toàn bộ quyền host cho một service web và không kỳ vọng một cấu hình duy nhất loại bỏ mọi rủi ro.

## 4. Bố cục tệp Tomcat trong container

Tomcat phân biệt `CATALINA_HOME` và `CATALINA_BASE`:

- `CATALINA_HOME`: bản phân phối Tomcat, JAR thư viện chung và scripts.
- `CATALINA_BASE`: cấu hình và dữ liệu runtime cho một instance, thường gồm `conf`, `logs`, `temp`, `webapps`, `work`.

Trong image Tomcat phổ biến, cả hai có thể trỏ đến `/usr/local/tomcat`. Trong một bố cục chủ động tách instance, chúng có thể khác nhau.

~~~text
/usr/local/tomcat/                 CATALINA_HOME (program files)
  bin/                            scripts / startup code
  lib/                            Tomcat libraries

/opt/tomcat-instance/             CATALINA_BASE (instance)
  conf/                           config: typically read-only at runtime
  webapps/                        deployed WAR / exploded webapps
  work/                           JSP compile, work files
  temp/                           temporary files
  logs/                           logs if configured to files
~~~

Không được giả định **mọi** thư mục trên luôn cần ghi. Nhu cầu cụ thể phụ thuộc Host `unpackWARs`/`autoDeploy`, JSP, Tomcat logging, ứng dụng, Java temp dir và các cấu hình khác. Nguyên tắc là **chỉ cấp ghi cho những đường dẫn được kiểm chứng là cần thiết**, còn binary/config/webapp code nên read-only trong runtime.

## 5. Vì sao không chạy Tomcat bằng root?

Trên Linux container, UID 0 là root trong namespace của container; mức quyền thực chịu ảnh hưởng user namespaces, Linux capabilities và chính sách runtime. Nhưng chạy ứng dụng web bằng UID 0 vẫn làm tăng rủi ro, nhất là khi volume host/secret có quyền không phù hợp hoặc một capability bị cấp dư.

Ưu tiên dùng một UID/GID dành riêng cho process, ví dụ:

~~~text
Tomcat process user: UID 10001
Tomcat process group: GID 10001

Port: 8080 (không phải cổng đặc quyền)
Application code: read-only
Runtime temp/work: writable
Config and secrets: read-only, access được bằng UID/GID cần thiết
~~~

UID `10001` là ví dụ, không phải mã người dùng chuẩn. Trong tổ chức có chính sách cấp UID, hãy dùng mã phù hợp để tránh xung đột trên shared volume hoặc host.

**Không** dùng `USER root` trong Dockerfile cuối chỉ vì Tomcat cần ghi logs hoặc work. Hãy chỉnh quyền sở hữu/đường ghi trong giai đoạn build và mount volume thích hợp khi chạy.

Non-root không đảm bảo container an toàn nếu vẫn mount Docker socket, hostPath nhạy cảm, chạy privileged, cấp host network/PID namespace hoặc thiếu network segmentation.

## 6. Dockerfile minh họa: Tomcat chạy bằng non-root

Giả sử Maven build đã tạo `target/orders.war`. Một image dựa trên bản Tomcat có distro Debian/Ubuntu có thể được dựng như sau:

~~~dockerfile
# Chỉ là tag minh họa; production phải ghim digest/bản vá đã phê duyệt.
FROM tomcat:10.1-jdk17-temurin

# Các lệnh tạo user ở đây giả định base image có groupadd/useradd.
RUN set -eux; \
    groupadd --gid 10001 tomcatapp; \
    useradd --uid 10001 --gid 10001 --no-create-home \
      --home-dir /usr/local/tomcat --shell /usr/sbin/nologin tomcatapp; \
    mkdir -p /usr/local/tomcat/logs \
             /usr/local/tomcat/temp \
             /usr/local/tomcat/work \
             /usr/local/tomcat/webapps; \
    chown -R 10001:10001 \
      /usr/local/tomcat/logs \
      /usr/local/tomcat/temp \
      /usr/local/tomcat/work \
      /usr/local/tomcat/webapps

# Thao tác sao chép được thực hiện ở build-time.
COPY --chown=10001:10001 target/orders.war \
     /usr/local/tomcat/webapps/orders.war

USER 10001:10001

EXPOSE 8080
CMD ["catalina.sh", "run"]
~~~

Đây là **ví dụ học thuật có giả định cụ thể**, không phải công thức áp nguyên cho mọi image. Kiểm tra base image là biến thể hỗ trợ `groupadd`/`useradd`, location của Tomcat, `CATALINA_BASE` và command mặc định. Với Alpine/distroless hoặc image tự xây, cách tạo tài khoản và startup khác.

Chỉ nên áp dụng sau khi xác minh bản Tomcat/JDK còn được hỗ trợ, ghim image digest, xử lý CVE và kiểm tra user permissions. `EXPOSE` là metadata, **không tự public** cổng; network exposure do `docker run -p`/orchestrator quyết định.

Trong mô hình trên, Tomcat có thể cần ghi `webapps` để giải nén WAR lúc khởi động. Vì vậy Dockerfile này phục vụ **giai đoạn học non-root** chứ chưa đạt mục tiêu read-only rootfs chặt chẽ nhất. Phương án không ghi webapps ở runtime được trình bày sau.

## 7. Chown tại build-time khác chown khi container khởi động

Hai chiến lược dễ bị nhầm:

~~~dockerfile
# Build-time: chạy một lần khi tạo image.
RUN chown -R 10001:10001 /usr/local/tomcat/work

# Runtime: script entrypoint thực hiện mỗi lần container start.
# chown -R ...
~~~

**Build-time chown** có thể biến ownership thành metadata của image layers, sau đó runtime dùng non-root. Trong khi đó **runtime chown** thường buộc entrypoint chạy root hoặc được cấp quyền đặc biệt, làm giảm lợi ích hardening và có thể chậm khi volume lớn.

Với `COPY --chown`:

~~~dockerfile
COPY --chown=10001:10001 target/orders.war \
    /usr/local/tomcat/webapps/orders.war
~~~

Tệp được đặt ownership ngay trong bước copy, không cần chạy `chown` sau đó. Tuy nhiên, nếu Kubernetes mount một volume lên chính `/usr/local/tomcat/webapps`, mount này **che nội dung/permission từ image tại path đó**. Quyền của volume phải được xử lý riêng, build-time `COPY --chown` không còn tác dụng trên mount.

Đừng tự động `chown -R` mọi thư mục dưới `CATALINA_HOME`. Các thư mục thư viện, scripts và configuration nên được sở hữu bởi bên build/administrator, thường không cần writable bởi Tomcat runtime user.

## 8. Image digest, tag và rollback

Một tag:

~~~text
registry.example.com/orders-tomcat:1.4.2
~~~

có thể bị build lại và push trùng tên; hai node lấy cùng tag ở hai thời điểm có thể nhận digest khác nhau nếu registry policy không cấm overwrite.

Một deployment có thể tham chiếu content digest:

~~~text
registry.example.com/orders-tomcat@sha256:<approved-digest>
~~~

`<approved-digest>` là placeholder được pipeline thay bằng digest thực, không phải chuỗi có thể dùng nguyên. Khi tag được ghim bằng digest hợp lệ, runtime kéo đúng manifest/image content tương ứng, hỗ trợ truy vết và rollback.

Để việc rollback đáng tin:

1. Ghi commit, build ID, SBOM, base image digest, Tomcat/JDK version.
2. Chạy vulnerability scan, license policy và artifact verification.
3. Ký hoặc xác thực nguồn image theo cơ chế supply-chain của tổ chức.
4. Deploy theo digest, giữ lại các digest cần cho rollback.
5. Tách cấu hình/secret runtime và ghi version của chúng.
6. Kiểm tra tương thích database schema khi rollback ứng dụng.
7. Không `docker exec` vào Pod sửa JAR rồi gọi đó là hotfix bền vững.

**Image bất biến không có nghĩa dữ liệu ứng dụng bất biến**: database, uploaded files và external session store vẫn thay đổi; rollback code phải xét tính tương thích với dữ liệu đã được phiên bản mới ghi.

## 9. Reproducible build không chỉ là cùng Dockerfile

Cùng Dockerfile chưa chắc cho byte-for-byte image giống nhau nếu dùng base tag mutable, dependencies không khóa, file build chứa timestamp, remote resources thay đổi hoặc build tool tạo metadata khác nhau.

Chuỗi nguồn cung ứng nên như sau:

~~~text
Reviewed source commit
         |
Version-locked build dependencies
         |
Build WAR/JAR + verify tests
         |
Pinned base image digest
         |
Build container image
         |
Scan / SBOM / provenance / signature
         |
Publish immutable image digest
         |
Deployment references digest
~~~

Một pipeline nên lưu cả **app artifact checksum** và **container digest**. Khi điều tra production, xác định đúng artifact đang chạy, không chỉ hỏi “đội nào deploy hôm qua?”.

Nếu cần cập nhật Tomcat do CVE, rebuild image từ base đã vá, kiểm tra ứng dụng và phát hành một digest mới. Đừng cố `apt update` hoặc sửa thư viện Tomcat bên trong Pod đang sống vì thay đổi không tái lập và sẽ mất ở lần tạo Pod tiếp theo.

## 10. Không sao chép mọi file vào image

Một Docker context có thể vô tình chứa:

- `.env`, `application-production.properties` hoặc credential tạm.
- Private keys, client certificate, keystore/truststore có secret.
- Source kiểm thử chứa test tokens.
- `target/` hoặc `build/` artifact thừa.
- Git history hoặc file cấu hình developer.
- Heap dump, stack dump, logs chứa session IDs.

Dùng `.dockerignore` để hạn chế build context và chỉ `COPY` những artifact cần thiết. Ví dụ minh họa:

~~~dockerignore
.git
.env
*.pem
*.key
*.jks
*.p12
*.hprof
logs/
tmp/
*.log
~~~

Nếu muốn copy đúng WAR đã build, không dùng `COPY . /app` một cách tùy tiện. Một `.dockerignore` giúp giảm rủi ro, nhưng **không thay thế review build context và secret scanning**; secret từng được đưa vào một image layer trước khi xóa vẫn có thể tồn tại trong image history/layers.

Build secret nên sử dụng cơ chế build-time secret được hỗ trợ và không ghi token vào `RUN echo ...` hoặc `ARG`/`ENV` tồn tại trong image metadata.

## 11. Linux permission: file và directory không giống nhau

Trong Linux, quyền truy cập chịu ảnh hưởng owner UID, group GID, permission bits, ACL, mount flags và đôi khi SELinux/AppArmor. Ba chữ số của mode tương ứng owner/group/other.

| Mode | File | Directory |
|---|---|---|
| `0644` | Owner đọc/ghi, group/other đọc | Không phù hợp cho directory vì thiếu execute |
| `0640` | Owner đọc/ghi, group đọc | Thiếu execute nếu áp cho directory |
| `0600` | Owner đọc/ghi | Không traverse được nếu áp cho directory |
| `0755` | File executable/readable theo quyền | Owner ghi; mọi user đọc/traverse directory |
| `0750` | File có owner execute, group read/execute | Directory: owner quản lý, group traverse, other không |
| `0700` | Chỉ owner dùng | Chỉ owner đọc/traverse/ghi directory |

Directory cần bit `x` để process đi qua nó và mở file ở phía dưới; chỉ có quyền `r` trên file không đủ nếu parent directory không cho traverse.

Ví dụ đọc-only config và secret với ownership phù hợp:

~~~bash
# Chỉ dùng trong lab có quyền; UID/GID phải được xác minh trước.
chmod 0750 /opt/tomcat-instance/conf
chmod 0640 /opt/tomcat-instance/conf/server.xml
chmod 0700 /opt/tomcat-instance/secrets
chmod 0400 /opt/tomcat-instance/secrets/db-password
~~~

Nếu Tomcat không phải owner của file `0400`, chính nó cũng không thể đọc. Không dùng `chmod -R 777` để chữa lỗi Permission denied: quyền ghi cho mọi user làm tăng nguy cơ sửa code, config và secret. Phải sửa ownership, group, mount hoặc đường ghi đúng nguyên nhân.

## 12. Tách vùng chỉ đọc và vùng writable

Một chính sách file permission có thể là:

~~~text
/usr/local/tomcat/bin/              code/script: read+execute
/usr/local/tomcat/lib/              libraries: read
/usr/local/tomcat/conf/             config: read only
/usr/local/tomcat/webapps/orders/   webapp: read only
/usr/local/tomcat/work/             generated work: writable
/usr/local/tomcat/temp/             temp files: writable
/usr/local/tomcat/logs/             writable if file logging enabled
/etc/tomcat/secrets/                read-only secret mounts
~~~

Các đường dẫn và policy là **thiết kế minh họa**, không phải default chính xác của mọi image. Process không cần sở hữu toàn bộ `CATALINA_HOME`; thư viện, scripts và config lý tưởng do bên build/platform kiểm soát, không ghi được từ runtime user.

Một directory writable có thể cho phép thay/rename file bên trong ngay cả khi file đó có mode read-only. Vì vậy phải bảo vệ quyền **parent directory**, không chỉ file code.

Một số JVM libraries có thể ghi vào `java.io.tmpdir` hoặc `user.home`. Khi bật rootfs read-only, cần kiểm tra những path đó thay vì chỉ cấp writable `work` và `temp` của Tomcat.

## 13. Numeric UID/GID và supplemental groups

Tên user trong image chỉ là cách biểu diễn: kernel kiểm tra numeric UID/GID. Khi container chạy `UID 10001`, một bind mount do UID 20001 sở hữu và mode `0700` sẽ không được đọc/ghi bởi process, bất kể hai tài khoản cùng tên `tomcatapp` ở các máy.

Ví dụ:

~~~text
Process: UID 10001 / primary GID 10001
Volume: owner UID 10001, group GID 10001, mode 0750
=> Process owner có thể traverse/write

Process: UID 20001 / primary GID 20001
Same volume and mode 0750
=> Không có quyền mặc định
~~~

Khi có shared storage, có thể sử dụng group được quản lý và ACL/setgid directories theo policy. Không cấp quyền all-users để sửa nhanh.

Kubernetes `runAsUser`/`runAsGroup` có thể override user đã khai báo trong image. Kiểm tra process identity, home directory, Java user.home, file permissions thực và policies của runtime. Một process non-root với UID lạ vẫn có thể gặp lỗi vì thiếu home/writable temp.

## 14. Không cần root để phục vụ HTTP port 8080

Một thiết kế thường gặp:

~~~text
Client -- HTTPS:443 --> Ingress / reverse proxy
                                |
                             HTTP:8080
                                |
                          Tomcat non-root
~~~

Các cổng thấp truyền thống có thể cần Linux `CAP_NET_BIND_SERVICE` hoặc một cấu hình kernel namespace thích hợp. Thay vì thêm quyền cho Tomcat để bind 80/443, hãy để proxy/LB giữ cổng public và Tomcat listen trên 8080/8443 trong mạng được bảo vệ.

`EXPOSE 8080` trong Dockerfile chỉ là metadata, **không** tự mở port trên host. Cần xác minh Connector port/bind address, Service `targetPort`, ingress routes và network policy. Không dùng host networking hoặc cấp capabilities bổ sung nếu chưa có nhu cầu được đánh giá.

## 15. Kiểm kê tất cả nơi Tomcat có thể ghi

| Path/phạm vi | Ghi lúc runtime thường do đâu? | Định hướng |
|---|---|---|
| `work/` | JSP compilation và work files của Context | Writable volume có quota khi cần |
| `temp/` | Servlet upload buffers, temporary files | Writable volume; hạn chế size |
| `logs/` | JULI/file access logs | stdout/collector hoặc writable log volume |
| `webapps/` | WAR extraction/auto-deploy | Pre-explode khi build hoặc thiết kế vùng ghi riêng |
| `conf/` | Thông thường chỉ đọc | Không cấp write cho Tomcat |
| `bin/`, `lib/` | Code và Tomcat JARs | Chỉ đọc |
| `java.io.tmpdir` | JVM/third-party temporary files | Trỏ đến writable mount |
| Upload file storage | Dữ liệu người dùng | Object store/PV, không để trong webapp code |

Nếu application sinh PDF, upload multipart hoặc JSP runtime compiler, nó có thể ghi vào path không nằm trong danh sách trên. Dùng test trên **artifact thật** và ghi nhận writes thực tế. Read-only rootfs là cơ chế phát hiện assumptions ẩn, không phải lý do để vô hiệu hóa logging hoặc bỏ chức năng ứng dụng.

Temp/work/log thường có vòng đời ephemeral; file uploads hoặc session persistence bền vững không nên đưa vào `emptyDir` rồi kỳ vọng còn sau khi Pod bị thay.

## 16. readOnlyRootFilesystem là kiểm soát runtime riêng

Một container security context ví dụ:

~~~yaml
securityContext:
  runAsNonRoot: true
  runAsUser: 10001
  runAsGroup: 10001
  readOnlyRootFilesystem: true
  allowPrivilegeEscalation: false
  capabilities:
    drop:
      - ALL
~~~

`runAsNonRoot`/`runAsUser` giúp hạn chế process identity, `readOnlyRootFilesystem` ngăn ghi trực tiếp vào root filesystem, `allowPrivilegeEscalation: false` và capability drop giảm quyền kernel bổ sung trong môi trường Linux phù hợp.

Các writable mounts vẫn có thể ghi, và security context **không thay thế** NetworkPolicy, TLS, application authorization, image scanning hay kernel patching. Nếu Tomcat startup cố ghi vào `webapps`/`logs`/`work` mà chưa có writable volume, nó có thể fail hoặc không chạy đúng chức năng.

Vì vậy cần phối hợp **image code immutable + rootfs read-only + mount writable cụ thể + non-root UID/GID + kiểm thử runtime**.

## 17. Tránh giải nén WAR vào webapps ở thời điểm khởi động

Tomcat Host có cơ chế deploy/extract WAR khi được cấu hình tương ứng. Nếu image chỉ chứa `orders.war` trong `webapps` và Tomcat cần giải nén vào cùng directory khi khởi động, rootfs read-only có thể gây Permission denied.

Một lựa chọn là **giải nén WAR ngay trong build pipeline** được kiểm soát:

~~~text
orders.war (đã build/kiểm tra)
         |
   Build-stage extract
         |
         v
Image contains an exploded webapp:
  /usr/local/tomcat/webapps/orders/
    WEB-INF/
      classes/
      lib/
    META-INF/
    static assets
~~~

Khi chạy, Tomcat đọc nội dung webapp từ image, còn JSP compiler hoặc thư viện runtime ghi vào `work`/`temp` volume. Đây là mô hình **đưa code vào image, đưa dữ liệu runtime ra writable mount**.

Lưu ý:

- Không để đồng thời `orders.war` và `orders/` không nhất quán cùng context path.
- Kiểm tra Host `autoDeploy`, `deployOnStartup`, `unpackWARs` và Context descriptor theo phiên bản.
- Nếu có JSP/TLD scanning, thử trên đúng image sau packaging.
- Build extraction phải từ artifact đáng tin và xử lý archive traversal/symlink đúng policy.
- Application không được tự sửa classes, JSP source hoặc static assets trong docBase.
- Nếu sử dụng WAR deploy động, cần thiết kế một deployment mechanism khác; không thể vừa cấm ghi code vừa dựa vào runtime deploy ghi đè.

Pre-explode không phải giải pháp duy nhất, nhưng cần có một chiến lược rõ để Tomcat không cần sửa code deployment trong process đang phục vụ traffic.

## 18. Deployment Kubernetes minh họa

Giả định image đã chứa exploded webapp, non-root UID được hỗ trợ và chỉ cần writable `work`, `temp`, `logs`. Manifest dưới đây **chưa phải production-ready** và yêu cầu thay digest thật.

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-tomcat
spec:
  replicas: 2
  selector:
    matchLabels:
      app: orders-tomcat
  template:
    metadata:
      labels:
        app: orders-tomcat
    spec:
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        fsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: tomcat
          image: registry.example.com/orders@sha256:REPLACE_WITH_REAL_DIGEST
          imagePullPolicy: IfNotPresent
          ports:
            - name: http
              containerPort: 8080
          securityContext:
            readOnlyRootFilesystem: true
            allowPrivilegeEscalation: false
            capabilities:
              drop:
                - ALL
          volumeMounts:
            - name: work
              mountPath: /usr/local/tomcat/work
            - name: temp
              mountPath: /usr/local/tomcat/temp
            - name: logs
              mountPath: /usr/local/tomcat/logs
      volumes:
        - name: work
          emptyDir:
            sizeLimit: 256Mi
        - name: temp
          emptyDir:
            sizeLimit: 128Mi
        - name: logs
          emptyDir:
            sizeLimit: 128Mi
~~~

Cần thêm resource requests/limits, health probes, Service/Ingress, rollout policy, secret config và kiểm tra dung lượng/tính năng thực. Một số ứng dụng còn ghi ngoài ba path trên: chỉ bổ sung writable path sau khi hiểu nhu cầu của ứng dụng.

`fsGroup` có thể thay đổi quyền group của một số volume được hỗ trợ, nhưng không áp dụng như `chown` phổ quát trên mọi CSI driver. Image được ghim bằng digest hợp lệ mới đảm bảo nội dung đã phê duyệt; chuỗi `REPLACE_WITH_REAL_DIGEST` là placeholder, không dùng nguyên.

## 19. emptyDir và tmpfs không lưu được dữ liệu bền vững

Kubernetes `emptyDir` gắn với vòng đời Pod. Dữ liệu của nó thường được giữ qua việc container restart trong cùng Pod, nhưng **mất khi Pod bị xóa/thay**. Nó thích hợp với temp/work, không thích hợp để giữ uploads/session bền vững.

Các lựa chọn:

- Disk-backed `emptyDir`: temp/work dữ liệu tạm, chịu node ephemeral storage pressure.
- Memory-backed `emptyDir` bằng `medium: Memory`: tmpfs tính vào memory usage/limits theo runtime accounting.
- PersistentVolumeClaim: dùng khi nghiệp vụ cần lưu qua Pod replacement, với storage class và access mode phù hợp.
- Object storage/database: nhiều loại dữ liệu bền vững nên lưu ngoài local filesystem container.

Ví dụ tmpfs:

~~~yaml
volumes:
  - name: temp
    emptyDir:
      medium: Memory
      sizeLimit: 64Mi
~~~

Một request upload lớn có thể làm temp tmpfs đầy hoặc gây OOM/memory pressure. Chọn `sizeLimit` theo upload size và concurrency; đừng tưởng memory-backed volume là “bộ nhớ miễn phí” ngoài container memory budget.

## 20. Mount che khuất nội dung của image

Giả sử image chứa:

~~~text
/usr/local/tomcat/webapps/orders/WEB-INF/web.xml
/usr/local/tomcat/webapps/orders/WEB-INF/classes/...
~~~

Nếu mount `emptyDir` tại `/usr/local/tomcat/webapps`, nội dung image tại path đó **bị volume che khuất**. Tomcat có thể trả 404 dù WAR đã được build.

Để phòng tránh:

1. Không mount vào code/docBase chỉ vì cần sửa permission.
2. Mount vào đường runtime cụ thể như `work` hoặc `temp`.
3. Nếu volume cần populate từ image, phải có bước sao chép được thiết kế rõ, không dựa vào giả định mount tự copy file.
4. Xem mounts thực tế và test HTTP route trên Pod đang chạy.
5. Với ConfigMap/Secret, mount cả directory có thể che các file sibling trong image; đánh giá `subPath` hoặc layout config tách biệt, đồng thời hiểu giới hạn cập nhật của `subPath`.

Đây là lý do một image “chạy được trên Docker laptop” nhưng Pod Kubernetes lại báo thiếu webapp: lỗi có thể nằm ở `volumeMounts` chứ không phải Connector hay Servlet mapping.

## 21. fsGroup và CSI storage: các giới hạn thực tế

`fsGroup` được cấu hình ở Pod securityContext để hỗ trợ access dựa trên group đối với một số volume. Tuy nhiên:

- Kubelet hoặc CSI driver có thể thực hiện ownership handling khác nhau.
- `fsGroupChangePolicy` có hiệu lực phụ thuộc loại volume và driver.
- Với NFS, UID/GID mapping và root-squash có thể khiến ownership operations bị từ chối.
- Với `hostPath`, permissions của host có thể không cho non-root process truy cập; bản thân hostPath còn có rủi ro bảo mật.
- Supplemental groups và filesystem ACL có thể ảnh hưởng access thực.
- Mounted Secrets/ConfigMaps có semantics riêng về mode, ownership và tính read-only.

Không coi `fsGroup: 10001` là bảo đảm mọi directory ghi được. Khi có lỗi, xác minh numeric identity, mode, mount options, driver, namespace và security policy **trên đúng Pod**.

Nếu volume cần shared access giữa nhiều containers, thiết kế group permissions và storage access mode có kiểm soát. Tránh init container chạy privileged chỉ để `chmod -R 777`.

## 22. Đọc secret/certificate từ read-only mount

Một Pod fragment minh họa mount secret:

~~~yaml
volumeMounts:
  - name: tls-material
    mountPath: /etc/tomcat/tls
    readOnly: true
volumes:
  - name: tls-material
    secret:
      secretName: tomcat-tls
      defaultMode: 0440
~~~

`defaultMode: 0440` trong YAML là ví dụ dùng octal; với JSON hoặc một số generator, biểu diễn số có thể khác. Cần xác minh UID/GID/mode thực sau khi mount, nhất là khi container đang chạy non-root.

Quy tắc:

- Keystore/private key chỉ được đọc bởi identity cần thiết.
- Không đưa secret vào `webapps`, logs, image layers hoặc Dockerfile `ENV`.
- Nếu TLS termination nằm ở ingress, Tomcat có thể không cần private key TLS public.
- Nếu dùng TLS/mTLS ở backend, cấu hình SSLHostConfig và trust material phù hợp, có rotation plan.
- Không giải quyết “không đọc được secret” bằng cách cấp `0777` hoặc copy sang directory tĩnh public.
- Một mounted secret read-only vẫn có thể bị process hợp lệ đọc và gửi ra mạng: giới hạn egress, permissions và diagnostics.

Đối với Java truststore/keystore, đường file, password và certificate policy phải được kiểm chứng trên JVM thực; không log system properties chứa password chỉ để xác nhận đã mount thành công.

## 23. Tách cấu hình và secret khỏi image

Image có mục tiêu tái sử dụng qua staging, production và có thể nhiều region. Những thứ như cổng dịch vụ, endpoints phụ thuộc, connection pool size, mức log và trust policies nên được cung cấp theo môi trường qua cơ chế **externalized configuration** được quản trị.

Một sơ đồ:

~~~text
Immutable image (WAR + Tomcat + JDK)
             |
Deployment spec / ConfigMap (non-secret config)
             |
Secret manager / Kubernetes Secret (sensitive data)
             |
Mounted files or controlled environment
             |
Tomcat reads config at startup
~~~

Quy tắc quan trọng:

- Không đưa password, access token hoặc private key vào Dockerfile `ARG`/`ENV`, source code hay image layer.
- Environment variables có thể bị lộ qua debug dumps hoặc process diagnostics; không coi chúng là kho bí mật tuyệt đối.
- Mount secret file với quyền tối thiểu và sử dụng secret provider được phê duyệt.
- Không tự động expose Spring/Tomcat config dump qua HTTP.
- Nếu cần rotate certificate/secret, kiểm tra ứng dụng có nạp lại được hay phải rolling restart.
- Ghi version của ConfigMap/Secret references cùng image digest để tái hiện một deployment.

**Image digest giống nhau không đảm bảo runtime giống nhau** nếu hai môi trường khác nhau về config, secrets, cgroup limits hoặc proxy routing. Do đó cần phát hành artifact và cấu hình theo một release record có truy vết.

## 24. Logging: stdout khác file logs của Tomcat

Tomcat có nhiều nguồn log: JULI/Catalina logs, access logs qua Valve, application SLF4J/Logback, JVM GC log và output của launcher. Một container không nên viết mọi thứ vào writable rootfs vô hạn.

Hướng phổ biến:

- Application logs và console logs đưa tới `stdout`/`stderr` để container runtime/collector thu thập.
- Access logs được định dạng có kiểm soát; có thể ghi ra kênh collector hoặc file volume ngắn hạn theo chính sách.
- JULI file handlers, nếu còn bật, cần directory writable hoặc cấu hình chuyển kênh phù hợp.
- GC logs nếu ghi file phải có path được mount/cho phép và rotation.
- Logs chứa request URI có query/token hoặc cookie là rủi ro bảo mật; tránh log dữ liệu nhạy cảm.

Đặc biệt, chạy `catalina.sh run` thường đưa output console theo cơ chế phù hợp container, trong khi một số logger Tomcat vẫn có thể ghi `logs/`. Không mặc định chuyển ứng dụng sang stdout đã làm **mọi** component ngừng ghi file.

Nếu muốn chạy hoàn toàn không có mount logs, phải sửa logging configuration và test tất cả sources. Nếu không, một mount writable nhỏ cho logs có quota và file rotation là giải pháp rõ ràng hơn `chmod 777 /usr/local/tomcat`.

## 25. JSP, TLD và thư mục work

Tomcat có thể biên dịch JSP thành Java source/class ở một vùng work tương ứng Context. Vì vậy, rootfs read-only vẫn có thể chạy JSP nếu **thư mục work thực sự writable** và classloader/Jasper có quyền đọc nguồn JSP.

~~~text
Read-only image:
  webapps/orders/WEB-INF/
  webapps/orders/WEB-INF/lib/
  webapps/orders/views/report.jsp
                |
          Jasper/JSP compile
                |
Writable work volume:
  work/Catalina/.../org/apache/jsp/...
~~~

Những điều cần kiểm tra:

1. Đúng JSP engine và EL/taglib dependencies.
2. `work/` có quyền traverse/write cho UID/GID thực.
3. Dung lượng work volume đủ với số JSP/compilation artifacts.
4. Không dùng webapps directory làm nơi ghi generated classes tùy tiện.
5. Khi deployment đổi JSP, work data cũ không gây sai lệch (test trên Pod mới).
6. Những thư viện caching/template khác có thể dùng path ngoài `work`; cần kiểm chứng riêng.

Nếu ứng dụng không dùng JSP, có thể giảm dependencies và file writes liên quan Jasper. Nhưng không loại bỏ work/temp một cách mù quáng nếu các phần khác của Tomcat hoặc ứng dụng vẫn cần chúng.

## 26. Multipart uploads, temp và size limits

Một API upload file có thể buffer request body trên disk/temp trước khi xử lý. Các limits như `maxPostSize`, multipart config, framework upload limits và proxy limits có semantics khác nhau; phải xác định giới hạn thực của từng tầng.

~~~text
Client POST multipart
          |
      Ingress/proxy
          |
    Tomcat Connector
          |
 Servlet multipart processing
          |
    temp / upload buffer
          |
    object storage / persistent data
~~~

Một Pod với `temp emptyDir sizeLimit: 64Mi` có thể fail khi đồng thời nhiều request upload lớn, dù Tomcat đã khởi động bình thường. Không nâng temp vô hạn; chọn streaming/size limits/backpressure và có kiểm tra disk/memory pressure.

**Tuyệt đối không** để untrusted user uploads trong `webapps`/static docBase với quyền execute hoặc khả năng bị phục vụ dưới dạng JSP/class. Tách đường lưu dữ liệu, làm sạch filename, kiểm soát path traversal và dùng object storage/PV với validation, malware scanning nếu chính sách yêu cầu.

Read-only rootfs góp phần ngăn upload ghi đè mã ứng dụng, nhưng không thay thế kiểm tra upload logic.

## 27. Cấu hình TLS certificate và file permissions

Nếu Tomcat trực tiếp terminate TLS:

- Private key/keystore phải nằm tại đường đọc được bởi Tomcat runtime identity.
- Chỉ những process/nhóm được phép mới có thể đọc private key.
- SSLHostConfig/Connector phải trỏ tới đường file đúng sau mount.
- Chứng thư phải còn hiệu lực, có SAN/chain hợp lệ; hostname verification ở client vẫn cần.
- Có cơ chế rotation và rolling replacement, không sửa secret file trong image đang chạy.
- Debug TLS hoặc Java system properties có thể vô tình lộ keystore password; giới hạn log/command-line diagnostics.

Khi TLS terminate ở ingress, Tomcat có thể chỉ nhận HTTP ở backend riêng; dù vậy cần network isolation và policy xem có TLS/mTLS ở chặng nội bộ hay không.

Một secret mount bị mode `0440` có thể đọc được nhờ group của process hoặc `fsGroup` trên volume hỗ trợ, nhưng không nên **đoán**. Kiểm tra bằng ứng dụng startup handshake trên staging và quan sát lỗi permission/certificate. Không thay TLS private key thành world-readable để vượt lỗi non-root.

## 28. Session, cache và dữ liệu không thể nằm trong image

HTTP session trong JVM có thể mất khi Pod restart; nếu cấu hình persistence/replication, dữ liệu đó vẫn phải được quản lý tách khỏi code image.

Các ví dụ dữ liệu có lifecycle khác nhau:

| Dữ liệu | Lưu ở đâu phù hợp hơn? |
|---|---|
| Java code, WAR, Tomcat libraries | Immutable image |
| Cấu hình chung theo môi trường | External config/ConfigMap |
| Secrets/keys | Secret provider/mounted Secret |
| JSP compiled classes, temp | Ephemeral work/temp volume |
| Access logs dài hạn | Log pipeline/collector |
| User uploaded files bền vững | Object storage/PVC có policy |
| Database state | Database external managed |
| Session state multi-node | External session store/replication nếu cần |
| Heap/thread diagnostics | Secure diagnostic volume/collector, không public |

Nếu bật session persistence vào một local file dưới `work` rồi dùng `emptyDir`, dữ liệu có thể còn qua container restart **trong cùng Pod**, nhưng không còn khi Pod bị thay. Đừng mặc định đó là session HA.

Một image immutable chỉ đảm bảo package được tái lập; sự nhất quán của session/database khi rollback là một bài toán riêng.

## 29. Patch management và software supply chain

Các lớp cần quản lý phiên bản: JDK runtime, Tomcat embedded/standalone, OS base image, Java libraries trong WAR, JDBC drivers và các công cụ hỗ trợ.

Một quy trình đề xuất:

1. Ghim versions bằng dependency management/BOM và image digest.
2. Chạy SCA/vulnerability scan và đánh giá CVE theo mức phơi bày thực.
3. Tạo SBOM cho artifact/image và provenance theo quy trình build đáng tin.
4. Không cho production tự pull một base tag khác mà không qua release gate.
5. Khi có bản vá, rebuild artifact mới, chạy integration/security tests và phát hành digest mới.
6. Canary rồi rolling rollout; giữ digest cũ cho rollback nếu còn tương thích.
7. Theo dõi CVE mới cho những image đang chạy, không chỉ scan vào ngày build.

Một digest bất biến có thể trở nên **không an toàn theo thời gian** do advisory mới. “Bất biến” không phải lý do giữ bản JDK/Tomcat lỗi thời.

Không thay `tomcat.jar` thủ công trong container đang chạy: việc sửa này không có nguồn gốc rõ, mất khi rollout và có thể tạo library version mismatch.

## 30. Kiểm chứng non-root trên process thực

Không chỉ đọc Dockerfile; kiểm tra container process thật. Trong Pod staging được phép:

~~~bash
kubectl exec -n staging deploy/orders-tomcat -c tomcat -- id
kubectl exec -n staging deploy/orders-tomcat -c tomcat -- sh -c 'id -u; id -g; umask'
~~~

Kết quả kỳ vọng là UID/GID khác 0, đúng policy đã đặt. Các lệnh minh họa đòi image có shell và `id`; với distroless image, cần dùng debug tooling/metrics được phép, không nhất thiết thêm shell vào image production.

Tiếp tục xác minh các path dự kiến:

~~~bash
kubectl exec -n staging deploy/orders-tomcat -c tomcat -- \
  sh -c 'ls -ld /usr/local/tomcat/conf /usr/local/tomcat/webapps /usr/local/tomcat/work /usr/local/tomcat/temp /usr/local/tomcat/logs'
~~~

Chú ý `kubectl exec deploy/...` có thể chọn một Pod phù hợp, **không chứng minh mọi replica** có cùng cấu hình. Khi rollout, cần kiểm tra Pod per-revision/per-node và xem UID/permissions thực trên từng node cần xác nhận.

Không dùng một lệnh write probe với đường config/secret production chỉ để kiểm tra read-only; có thể vô tình thay đổi dữ liệu. Sử dụng test container trên staging hoặc công cụ/metadata read-only khi phù hợp.

## 31. Kiểm chứng rootfs và mounts thực

Với Pod đã cấu hình:

~~~yaml
securityContext:
  readOnlyRootFilesystem: true
~~~

Kiểm tra trên staging:

- Có mount `work/temp/logs` đúng vị trí và writable như thiết kế?
- `webapps` chứa đúng code/image artifact, không bị volume che?
- Tomcat có thể khởi động và phục vụ Servlet, JSP, upload theo hợp đồng?
- Các filesystem writes nằm trong các paths được phê duyệt?
- Nếu vô tình ghi vào `/usr/local/tomcat/conf`, startup hoặc test có thất bại rõ ràng không?
- Khi Pod bị thay, code version có còn đúng digest và không phụ thuộc file sinh ở container cũ?

Lệnh `mount` hoặc `findmnt` tùy image có thể cho thấy mount flags; ngoài ra xem Pod spec và container runtime metadata. Không dùng `kubectl exec -- chmod` để “chữa nhanh” lỗi volume trên live Pod mà bỏ qua release workflow.

**Một test end-to-end qua HTTP** là cần thiết: filesystem đúng trên giấy nhưng Tomcat vẫn có thể 404 vì WAR không deploy hoặc JSP không compile được.

## 32. Readiness và startup failures do quyền file

Khi read-only rootfs hoặc non-root làm lộ một write dependency, triệu chứng thường là:

~~~text
Container starts
    |
Tomcat reads configuration
    |
Attempts to create work/log/temp or unpack WAR
    |
Permission denied / Read-only file system
    |
Context initialization fails or functions unavailable
    |
Readiness should remain false
~~~

Một số lỗi có thể xuất hiện sớm; một số chỉ xảy ra khi JSP được gọi hoặc người dùng upload file. Vì vậy không coi Pod Running hay health endpoint trả 200 là bằng chứng mọi tính năng đều hoạt động.

Trong startup logs, tìm **đường file bị từ chối**, identity process và quyền mount. Nếu thiếu work writable, sửa manifest volume; nếu code cố ghi vào webapp root, sửa code/build layout; nếu Secret chưa đọc được, sửa group/mode/secret provider. Đừng bật root hay `chmod 777` như lựa chọn mặc định.

Khi một Pod mới fail readiness, rolling deployment nên giữ Pod cũ phục vụ traffic và rollback bản image/config mới nếu cần.

## 33. Resource requests/limits và ngân sách JVM

Một Tomcat không chạy bằng root vẫn có thể gây OutOfMemory hoặc làm cạn ephemeral storage. Cần kết hợp hardening filesystem với **resource budgets** và metrics.

Ví dụ Kubernetes container fragment:

~~~yaml
resources:
  requests:
    cpu: "500m"
    memory: "768Mi"
    ephemeral-storage: "256Mi"
  limits:
    cpu: "2"
    memory: "1536Mi"
    ephemeral-storage: "1Gi"
~~~

Các giá trị là ví dụ, không phải baseline. `requests` ảnh hưởng scheduling/capacity reservation theo cluster; `limits` ràng buộc tài nguyên theo cơ chế runtime. Một giới hạn memory 1536 MiB không có nghĩa nên đặt `-Xmx1536m`.

Process Tomcat cần ngân sách cho:

- Java heap used/committed.
- Metaspace, code cache, GC structures.
- NIO/direct buffers, TLS buffers và JNI libraries.
- Native thread stacks/Executor workers.
- Log/temp/tmpfs memory accounting và các process phụ trong container nếu có.

Nếu heap gần bằng memory limit, kernel có thể OOM kill container dù JVM heap chưa báo `OutOfMemoryError: Java heap space`. Dùng JMX/GC/RSS/cgroup metrics để đo peak dưới workload thật; không suy từ `-Xmx` rằng đó là toàn bộ process footprint.

Ephemeral storage limit và `emptyDir.sizeLimit` có thể khác về phạm vi/accounting. Một Pod có log file tăng không giới hạn có thể bị evict vì disk pressure, dù còn nhiều RAM.

## 34. Rootless runtime khác với process non-root

Ba khái niệm không đồng nhất:

1. `USER 10001` trong image: chỉ định mặc định identity của **process trong container**.
2. `runAsNonRoot` của Kubernetes: áp yêu cầu không chạy dưới UID 0 cho container.
3. **Rootless container runtime/user namespace:** engine chạy với quyền hạn chế trên host hoặc ánh xạ user IDs theo namespace; behavior của storage/network khác runtime truyền thống.

Một container rootless chưa chắc ứng dụng bên trong đã được cấu hình UID/GID và file permissions tối thiểu như mong muốn. Ngược lại, chạy app dưới UID 10001 trong một runtime do root quản lý vẫn hữu ích nhưng không đồng nghĩa host engine rootless.

Để đánh giá môi trường thực, kiểm tra cả process identity, container privileges, capabilities, namespace policies và host mounts. Không quảng cáo “rootless” chỉ vì Dockerfile có `USER tomcatapp`.

## 35. Seccomp, capabilities và privilege escalation

Một security context phổ biến trên Linux:

~~~yaml
securityContext:
  allowPrivilegeEscalation: false
  readOnlyRootFilesystem: true
  capabilities:
    drop:
      - ALL
  seccompProfile:
    type: RuntimeDefault
~~~

Ý nghĩa:

- `allowPrivilegeEscalation: false` hạn chế việc process tăng quyền qua các cơ chế như setuid trong ngữ cảnh được hỗ trợ.
- `capabilities.drop: [ALL]` bỏ các Linux capabilities bổ sung khỏi process theo policy.
- `seccompProfile.type: RuntimeDefault` dùng syscall filtering profile mặc định của runtime nếu được hỗ trợ.
- Rootfs read-only hạn chế thay đổi code/config trên writable container layer.

Không bật `privileged: true`, `hostPID`, `hostNetwork` hoặc mount Docker socket để sửa lỗi Tomcat startup. Các lựa chọn đó có thể làm biên giới bảo mật suy yếu nghiêm trọng.

Một số native libraries/JVM diagnostics có thể cần syscalls hoặc permissions đặc biệt; khi seccomp chặn, phải điều tra event/log và chỉ thay policy ở mức được phê duyệt. Không disable tất cả sandbox controls để làm một lệnh `jcmd` hoạt động.

## 36. Network isolation vẫn bắt buộc

Một Pod non-root có rootfs read-only vẫn có thể truy cập một database hoặc endpoint nội bộ nếu mạng cho phép. Các rủi ro còn lại:

- Ingress cho phép bypass authentication gateway.
- Admin/Manager/JMX endpoint bị public.
- Backend HTTP không dùng TLS khi network threat model yêu cầu encryption.
- Service có egress không giới hạn và token bị lộ.
- Các Connector nội bộ (AJP, debugging) không được hạn chế mạng.

Các biện pháp tương ứng:

1. Chỉ public ingress/ports cần thiết.
2. Dùng Kubernetes NetworkPolicy hoặc firewall/mesh policy có chức năng enforce thật.
3. Không triển khai Tomcat Manager/Host Manager nếu không cần.
4. Nếu phải quản trị, tách endpoint và yêu cầu authentication/TLS/authorization.
5. Kiểm tra forwarded headers từ proxy tin cậy, không tin mọi `X-Forwarded-For`.
6. Bảo vệ metrics/JMX/Actuator/heap dump, tránh tiết lộ secrets và cấu hình.

**Non-root và immutable image giảm blast radius, không thay thế application-layer security.**

## 37. Một quy trình xác minh artifact đang chạy

Một release nên có ba lớp bằng chứng:

| Lớp | Câu hỏi | Bằng chứng |
|---|---|---|
| Source/build | Binary có được build từ commit đã duyệt? | Commit ID, CI run, artifact checksum, provenance |
| Registry/deploy | Image có đúng digest đã duyệt? | Registry digest, manifest/image reference, deployment revision |
| Runtime | Pod thực đang chạy image/UID/permissions đúng? | Pod imageID, securityContext, process identity, file mounts |

Một số lệnh đọc-only tham khảo trên staging:

~~~bash
kubectl get deployment orders-tomcat -n staging -o yaml
kubectl get pods -n staging -l app=orders-tomcat -o wide
kubectl get pod -n staging <POD_NAME> -o jsonpath='{.status.containerStatuses[*].imageID}'
~~~

`<POD_NAME>` là placeholder; không chạy nguyên. Output `imageID` có thể sử dụng format theo runtime/registry, cần đối chiếu đúng dạng digest với release record. `kubectl get ... -o yaml` có thể lộ env hoặc secret references, nên chỉ chia sẻ phần cần thiết sau khi lọc.

Nếu deployment spec trỏ đúng digest nhưng Pod cũ vẫn còn đang nhận traffic, chưa thể tuyên bố rollout hoàn tất. Kiểm tra replica revisions, startup time, readiness và imageID của **toàn bộ Pod mục tiêu**.

## 38. Runbook khi gặp Permission denied hoặc Read-only file system

Quy trình ưu tiên khi thấy lỗi:

1. **Xác định exact path** bị từ chối trong log/stack trace.
2. **Xác định PID/UID/GID** của Tomcat thực trong Pod.
3. **Xác định volume mount** và rootfs policy đang áp dụng vào path đó.
4. **Xem owner/group/mode/ACL** và quyền traverse của parent directories.
5. **Phân loại path**: code/config/secret đáng lẽ read-only hay temp/work/data đáng lẽ writable?
6. **Sửa nguồn cấu hình đúng**: image build ownership, mount, UID/GID/fsGroup, hoặc ứng dụng đang ghi sai chỗ.
7. **Triển khai canary và test** chức năng liên quan, xác nhận không mở rộng quyền không cần thiết.
8. **Rollback** nếu rủi ro production lớn, giữ bằng chứng phục vụ root-cause analysis.

Ví dụ nếu lỗi là JSP compiler không tạo được class dưới `work`, giải pháp thường là writable work mount đúng quyền, **không** đổi cả `CATALINA_HOME` thành mode 0777.

Nếu lỗi là Tomcat muốn ghi vào `webapps/orders/WEB-INF/classes`, phải điều tra code library đang sinh file tại nơi chứa mã; nên chuyển output sang runtime temp/data path thay vì cho phép sửa webapp code.

## 39. Bảng tình huống lỗi thường gặp

| Triệu chứng | Nguyên nhân khả dĩ | Cách xác minh/xử lý |
|---|---|---|
| Tomcat khởi động thất bại sau bật non-root | Owner/mode của `work`, `temp`, `logs` không phù hợp | UID/GID, mounts, startup log |
| Docker chạy được, Kubernetes bị 404 | Volume mount che `webapps` hoặc app chưa deploy | Pod mounts, docBase, Context logs |
| WAR không giải nén được | `webapps` read-only, `unpackWARs` cần ghi | Pre-explode build hoặc đổi deployment approach |
| JSP trả 500 lần đầu | Compiler không ghi được `work` hoặc thiếu Jasper | work mount, JSP stack trace |
| File upload lỗi với request lớn | Temp hết quota, multipart buffering | emptyDir usage/limits, request sizes |
| Log file không sinh ra | JULI/access log path read-only | Logging config, writable mount/collector |
| Keystore lỗi Permission denied | Secret mode/group/traverse không đúng | Secret mount, UID/GID, TLS init |
| App chạy bằng UID 0 dù Dockerfile có USER | Runtime securityContext/entrypoint override | Process identity, Pod spec |
| Image tag giống nhau nhưng Pod khác mã | Mutable tag, cache/pull policy hoặc revision | imageID/digest, release record |
| `OOMKilled` dù heap còn trống | Native buffers, thread stacks, tmpfs hoặc memory limits | RSS/cgroup/NMT/GC |
| Pod evicted vì disk | Logs/tmp/work lớn, ephemeral storage pressure | Node/Pod storage metrics |
| ConfigMap mount làm mất server.xml | Mount directory che config gốc | volumeMounts, mount path/layout |
| Khi restart mất upload/session | Dùng `emptyDir` cho dữ liệu bền vững | Dữ liệu lifecycle, external storage |
| Root init container sửa permission mỗi startup | Chưa provision volume ownership đúng | CSI driver/fsGroup/build permissions |
| JMX/diagnostics không dùng được với hardened Pod | Quyền attach/security policy | Approved exporter/diagnostic workflow |

Không tự tăng quyền hoặc cho Pod chạy privileged vì thấy một lỗi permission. Mỗi hàng cần được gắn với **path, volume type và process thực**.

## 40. Bài lab A: từ Tomcat chạy root sang non-root

**Mục tiêu:** đo sự khác biệt giữa việc Dockerfile có `USER` và Tomcat thực sự hoạt động với ownership đúng.

### Chuẩn bị

- Một WAR staging không chứa secret và có `/health` hoặc endpoint đơn giản.
- Base Tomcat/JDK đã được duyệt, đúng Java/Servlet compatibility.
- Image được build trong CI/lab, không dùng cluster production.
- Một tài khoản numeric UID/GID do lab chọn, ví dụ 10001.

### Các bước

1. Build một image theo Dockerfile ở mục 6, thay version/base digest đúng.
2. Khởi chạy container bằng non-root user và port 8080.
3. Kiểm tra process identity và HTTP endpoint.
4. Quan sát ownership của `conf`, `webapps`, `work`, `temp` và `logs`.
5. Thử một endpoint tạo temporary file vào đường được phép.
6. Thử một tình huống JSP nếu WAR có JSP.
7. Dừng rồi tạo lại container từ cùng image digest; xác nhận code version không thay đổi.

### Kết quả mong đợi

- Process không có UID 0.
- HTTP request thành công và logs/temporary files được ghi ở đường dự định.
- Không có yêu cầu cấp `chmod 777` hoặc chạy privileged.
- Recreating container từ cùng image không phụ thuộc thay đổi thủ công ở container cũ.

## 41. Bài lab B: read-only root filesystem

**Mục tiêu:** phát hiện mọi đường write còn ẩn và chuẩn hóa volume mounts.

1. Chuẩn bị image đã có webapp exploded hoặc cách deploy không ghi vào `webapps` lúc start.
2. Triển khai Pod staging với `readOnlyRootFilesystem: true`.
3. Mount writable `work`, `temp`, `logs` với quota như đã thiết kế.
4. Chạy smoke tests: HTTP GET, Servlet/JSP, multipart upload giới hạn, session, error handling.
5. Thu log Permission denied/Read-only file system và xác định exact path.
6. Sửa code/runtime config/mount theo từng lỗi.
7. Thử giới hạn temp/log và quan sát hệ thống xử lý lỗi khi quota cạn.
8. Xóa/tạo lại Pod để kiểm tra dữ liệu tạm biến mất nhưng code vẫn nguyên.

Không ghi thử vào directory chứa secret hoặc code production chỉ để chứng minh rootfs là read-only. Sử dụng staging image và test resources riêng.

Bảng đánh giá:

| Hạng mục | Dự kiến | Thực đo |
|---|---|---|
| Image ID | Digest đã duyệt | Ghi lại |
| Process UID/GID | 10001/10001 | Ghi lại |
| Rootfs | Read-only | Ghi lại |
| `webapps` | Code chỉ đọc, deploy được | Ghi lại |
| `work`/`temp` | Writable, quota đủ | Ghi lại |
| Secret file | Read-only, hạn chế quyền | Ghi lại |
| HTTP + JSP + upload | Hoạt động | Ghi lại |
| Resource usage | Trong ngân sách | Ghi lại |
| Pod recreation | Khởi động lại ổn | Ghi lại |

## 42. Bài lab C: mount và quyền group

**Mục tiêu:** hiểu vì sao `fsGroup` không thể thay thế việc thiết kế storage ownership.

Trong môi trường test đã được phép:

1. Tạo volume chỉ cho phép owner UID 10001 ghi, directory mode 0700.
2. Chạy Pod với `runAsUser: 10001` và xác minh ghi thành công.
3. Chạy cấu hình dùng UID 20001, kiểm tra hành vi nếu policy cho phép.
4. Thử group-based access bằng group được cấp phép và mode directory phù hợp.
5. Ghi lại khác biệt giữa `emptyDir` và volume driver mà cluster đang dùng.
6. Kiểm tra parent directory traverse permissions và mounted readOnly flag.
7. Hoàn nguyên cấu hình về bản non-root đã được duyệt.

Bài lab phải dùng volume riêng không chứa dữ liệu thật. **Không chạy `chown -R` hay `chmod -R` trên shared production PVC** vì có thể làm gián đoạn ứng dụng khác hoặc thay đổi quyền dữ liệu.

## 43. Canary và rollback của một image hardened

Khi chuyển từ image runtime writable/root sang non-root + rootfs read-only, nên thực hiện theo từng nấc:

~~~text
Review Dockerfile + UID/GID + writable paths
             |
Build new image digest + scan
             |
Run integration/security tests
             |
Deploy isolated staging
             |
Canary 1 replica / limited traffic
             |
Observe 2xx/5xx, p95/p99, JVM/FS, readiness
             |
Increase replica/traffic gradually
             |
Complete or rollback image+config versions
~~~

Cần đánh giá:

- App có khai báo resources/Connector đúng topology?
- WAR/JSP có chạy khi webapps chỉ đọc?
- Temp/logs có đủ quota với peak workload?
- Có PVC/Secret mounts cần được provision ownership trước?
- Pod có recover sau node restart hoặc re-scheduling?
- Có endpoint nào tạo file vào path không cho phép không?
- Có rủi ro session loss/duplicate processing trong rollout không?
- Rollback image có tương thích DB schema và config mới không?

Rollback phải xác định được **image digest, manifest revision và phiên bản cấu hình**. Nếu chỉ rollback tag nhưng registry đã bị overwrite, không bảo đảm quay về artifact cũ.

## 44. Checklist production

**Image và supply chain**

- Bản JDK, Tomcat, WAR libraries được quản lý phiên bản và đã vá.
- Build từ source commit rõ, dependencies khóa và build log được giữ.
- Image được deploy theo digest, có SBOM/provenance/scan theo policy.
- Không có secret hoặc private key trong Docker image layers.
- Không chỉnh JAR/config bằng tay trong Pod đang phục vụ traffic.
- Có canary, rollback và kiểm tra artifact checksum.

**User, permission, runtime**

- Process Tomcat chạy UID/GID non-root được xác minh trên live Pod.
- Không cần privileged, hostPath nhạy cảm, hostPID hoặc Docker socket.
- Drop capabilities không cần thiết, `allowPrivilegeEscalation: false` và seccomp phù hợp.
- Rootfs read-only khi thiết kế cho phép.
- Code, JAR, scripts và config chỉ đọc; temp/work writable có quota.
- Không có directory/file `0777` để xử lý lỗi permission.
- Secret/keystore read-only với group/mode nhỏ nhất khả thi.
- Volume ownership và `fsGroup`/CSI behavior đã được kiểm chứng thực.

**Tomcat và ứng dụng**

- `CATALINA_HOME`/`CATALINA_BASE`, Host/Context/docBase xác định rõ.
- WAR deploy không cần ghi đè mã lúc runtime hoặc có cơ chế được phép.
- JSP, upload, session, JNDI, TLS, logging được smoke test.
- Tomcat Connector bind address/port phù hợp với Ingress/Service.
- Không public Manager, JMX, debug hoặc đường chứa secrets.
- JVM heap/native memory, FD, logs và ephemeral storage trong ngân sách.
- Readiness/liveness, graceful shutdown và network policies phù hợp.
- Có dashboard 5xx, latency, GC, disk/temp usage và restart/OOM events.

**Bằng chứng cuối rollout**

- Toàn bộ replicas mục tiêu dùng đúng imageID/digest.
- Process UID/GID và mount permissions đúng.
- API nghiệp vụ hoạt động, không chỉ Pod Running.
- Không có Permission denied, Read-only filesystem hoặc lỗi WAR/JSP.
- Có release record và quy trình rollback đã kiểm chứng.

## 45. Kết luận

Ba nguyên tắc bổ trợ nhau: **image bất biến giúp phát hành một artifact có thể truy vết**, **tài khoản không đặc quyền giảm quyền của Tomcat process**, và **quyền tệp/mounts tối thiểu giữ mã, cấu hình và bí mật ở trạng thái chỉ đọc trong khi vẫn cho phép runtime ghi dữ liệu cần thiết**.

Đối với Tomcat, điểm khó không phải chỉ thêm `USER 10001` hoặc `readOnlyRootFilesystem: true` mà là hiểu đúng `CATALINA_BASE`, WAR extraction, JSP compilation, logs, upload temp, session, secrets và storage driver. Một cấu hình production đáng tin phải được kiểm chứng trên **live Pod** với image digest, UID/GID, mode/mounts và HTTP smoke tests, rồi triển khai canary có rollback. Khi thực hiện đúng, hardening cải thiện bảo mật mà không biến vận hành Java servlet container thành chuỗi lỗi permission khó dự đoán.
