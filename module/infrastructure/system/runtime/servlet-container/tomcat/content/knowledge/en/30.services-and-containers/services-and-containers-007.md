# Đưa cấu hình, bí mật và dữ liệu ra vị trí phù hợp

Apache Tomcat có thể chạy như một dịch vụ Linux/Windows, một tiến trình trong VM hoặc một container thuộc Docker/Kubernetes. Dù triển khai theo cách nào, ứng dụng web Java vẫn cần cấu hình Connector, Context, JDBC, logging, TLS và nhiều loại dữ liệu: session, file upload, cache, log, tệp tạm hoặc chứng chỉ. **Không nên coi mọi thứ này là một phần bất biến của WAR hay container image**.

Nguyên tắc trung tâm là **tách mã và runtime có phiên bản khỏi những thông tin thay đổi theo môi trường, những bí mật phải được kiểm soát quyền và những dữ liệu cần tồn tại qua vòng đời process**. Cách phân tách này giúp phát hành cùng một artifact qua staging/production, xoay vòng credential không sửa mã, giữ dữ liệu quan trọng khi Pod bị thay và giảm hậu quả khi bị lộ cấu hình.

Bài học hướng dẫn cách đặt từng loại dữ liệu vào đúng nơi khi vận hành Apache Tomcat, từ `CATALINA_HOME`/`CATALINA_BASE` tới systemd, Docker, Kubernetes, secret stores và persistent volumes. Các đoạn cấu hình là mẫu tham khảo; khi dùng thực tế phải điều chỉnh theo Tomcat/JDK version, hạ tầng, chính sách tổ chức và khả năng truy cập của process.

## 1. Ba loại tài sản không nên trộn lẫn

Hãy phân loại trước khi quyết định đường dẫn:

| Nhóm | Ví dụ | Yêu cầu quan trọng | Nơi thường phù hợp |
|---|---|---|---|
| Artifact bất biến | Tomcat binaries, WAR/JAR, static resources được build | Versioned, checksum, reproducible | Package registry, image hoặc thư mục phát hành read-only |
| Cấu hình không bí mật | Connector port, context path, timeout, mức log, feature flags công khai nội bộ | Phân biệt môi trường, có review/audit | Config file bên ngoài artifact, ConfigMap, service config |
| Bí mật | DB password, private key TLS, API token, credential JMX | Quyền tối thiểu, rotation, không lộ log/SCM | Secret manager, secret volume/file được bảo vệ |
| Dữ liệu bền vững | File upload nghiệp vụ, hồ sơ người dùng, kết quả job cần giữ | Persistence, backup, kiểm soát đồng thời | Database, object storage, persistent volume |
| Dữ liệu tạm | Multipart temp, work/cache có thể tạo lại | Có dung lượng và cơ chế dọn dẹp | Temp volume, `emptyDir`/ephemeral disk |
| Dữ liệu giám sát | Access logs, application logs, metrics, thread/JFR dumps | Thu thập, phân quyền, retention | Stdout/central collector; kho bảo mật cho dumps |
| Trạng thái phiên | `HttpSession` hoặc external session store | TTL, failover, logout semantics | Memory có ràng buộc hoặc session store được thiết kế |

Một file `application.properties` có thể chứa cả port và password; điều đó **không có nghĩa phải đặt chúng cùng một repo, quyền đọc và vòng đời**. Tách cấu hình thường, bí mật và dữ liệu bền vững trước khi triển khai.

## 2. Mô hình trách nhiệm qua các tầng

~~~mermaid
flowchart TD
    A[Source / Build pipeline] --> B[WAR/JAR + Tomcat versioned image]
    C[Environment config] --> D[Runtime settings]
    E[Secret provider] --> F[Credential/certificate mounted securely]
    G[Persistent store] --> H[Business data]
    B --> I[Tomcat process / application]
    D --> I
    F --> I
    I <--> H
    I --> J[stdout / metrics / log collector]
    I --> K[Temporary work/cache]
~~~

Quyền sở hữu cần rõ:

- **Nhóm ứng dụng** chịu trách nhiệm logic đọc cấu hình, bảo vệ dữ liệu và không hard-code bí mật.
- **Nhóm platform/ops** thường sở hữu Tomcat/JDK runtime image, filesystem, mounts, runtime identity, Connector/network và orchestrator.
- **Nhóm bảo mật/secret platform** định nghĩa nguồn cấp credential, IAM, rotation, audit.
- **Nhóm dữ liệu** chịu trách nhiệm backup/restore, schema và giới hạn bền vững của DB/object store.

Ranh giới thực tế có thể khác theo tổ chức. Quan trọng là không có một file bí mật hoặc một mount quan trọng bị bỏ trống trách nhiệm quản lý.

## 3. CATALINA_HOME và CATALINA_BASE: nền tảng của Tomcat standalone

Tomcat cho phép tách **phần mềm cài đặt** và **dữ liệu vận hành của một instance**:

- `CATALINA_HOME`: thư mục Tomcat binaries, scripts và shared libraries theo một bản phát hành.
- `CATALINA_BASE`: thư mục cấu hình, webapps và các vùng làm việc cho **một Tomcat instance**.

Mô hình khái niệm:

~~~text
/opt/tomcat/releases/10.1.x/      (CATALINA_HOME)
    bin/
    lib/

/srv/tomcat/shop-instance/       (CATALINA_BASE)
    conf/
        server.xml
        context.xml
        web.xml
    webapps/
        shop.war
    logs/
    temp/
    work/
~~~

Một bản cài `CATALINA_HOME` có thể được nhiều instance `CATALINA_BASE` dùng chung khi bố trí và version tương thích. Việc tách này giúp:

1. Nâng Tomcat binary không trộn với config runtime.
2. Chạy các instance khác nhau có port, Context, JDBC và logs riêng.
3. Giới hạn quyền ghi ở BASE, giữ HOME read-only với service user.
4. So sánh cấu hình instance qua version control hoặc config management.
5. Cô lập dữ liệu tạm/work/logs khỏi Tomcat distribution.

**CATALINA_BASE không có nghĩa “tất cả dữ liệu phải lưu mãi trong BASE”**. File upload nghiệp vụ và secrets cần storage/quyền phù hợp, thường tách tiếp khỏi BASE.

## 4. CATALINA_BASE: không phải cứ mount cả thư mục là an toàn

Mặc định trong nhiều cách triển khai, Tomcat dùng `conf`, `logs`, `temp`, `work` và `webapps` dưới BASE. Nhưng các thư mục có vòng đời khác nhau:

| Thư mục | Vai trò điển hình | Chính sách nên cân nhắc |
|---|---|---|
| `conf/` | `server.xml`, Context defaults, Realm và config khác | Read-only sau triển khai, audit thay đổi, không ghi password plain nếu tránh được |
| `webapps/` | WAR/exploded web applications | Deploy artifact có version, không dùng làm durable user storage |
| `logs/` | Tomcat/JULI logs khi cấu hình file logging | Log rotation/collector/retention, tránh filesystem đầy |
| `temp/` | Tệp tạm do runtime dùng | Writeable, quota và cleanup |
| `work/` | Cache/work product như JSP compilation | Writeable khi cần, thường có thể tạo lại, cleanup sau version change |
| `lib/` của HOME | Shared runtime libraries | Không để app tự ghi; quản lý version và scanning |

Nếu mount toàn `CATALINA_BASE` từ một persistent disk lâu năm mà không có phương án, có thể giữ lại WAR cũ, JSP compiled artifacts, temp files và config đã lỗi thời sau upgrade. Cần thiết kế **phần nào được tái tạo, phần nào cần backup, phần nào không được ghi**.

## 5. Không đưa cấu hình môi trường vào WAR

Ví dụ cấu trúc **không mong muốn**:

~~~text
shop.war
  WEB-INF/classes/application.properties
      db.url=jdbc:postgresql://prod-db/...
      db.password=real-password
      external.api.key=real-token
~~~

Hậu quả:

- Mỗi môi trường cần build một WAR khác, khó chứng minh artifact được test và artifact production giống nhau.
- Bí mật dễ xuất hiện trong repo, CI cache, artifact registry, image layers hoặc bản backup.
- Rotation credential yêu cầu rebuild dù business code không đổi.
- Quyền đọc WAR/file artifact có thể rộng hơn quyền đọc secret.
- Dễ vô tình phân phối credential production sang staging/dev.

Mẫu phù hợp hơn:

~~~text
Versioned release:
  shop.war (không chứa credential theo môi trường)

Runtime config:
  /etc/shop/config.properties         (không bí mật)

Secret source:
  /run/secrets/shop-db-password       (quyền hẹp)

Durable business data:
  database + object storage

Ephemeral data:
  /var/tmp/shop-work
~~~

Đường dẫn chỉ minh họa. Trong container, mount config/secret có thể dùng đường dẫn khác; cần xem app có hỗ trợ đường dẫn tương ứng hay không.

## 6. Những thông số nào thuộc Tomcat và thông số nào thuộc app?

Cần phân biệt **container-level** với **application-level**:

| Thông số | Chủ sở hữu thường gặp | Nơi cấu hình |
|---|---|---|
| HTTP Connector port, `maxThreads`, `maxConnections` | Tomcat/platform | `server.xml`, API embedded hoặc framework server config |
| TLS Connector/`SSLHostConfig` | Platform/Tomcat nếu terminate tại Tomcat | Tomcat config + secret certificate/key |
| Reverse proxy headers/`RemoteIpValve` | Platform và security | Proxy + Tomcat trust config |
| Context path, Host mapping | Tomcat/container hoặc framework | Context descriptor/WAR name/embedded config |
| JDBC connection parameters | App/platform tùy dùng JNDI | App config hoặc Tomcat Resource/JNDI |
| DataSource password | Secret owner | Secret provider/file, không để trong source |
| Business feature flag | App | Externalized application config |
| Log level app | App/ops | Logging config hoặc management controls được bảo vệ |
| GC/`-Xmx` | JVM runtime/platform | Launch options/systemd/container image |
| Session state | App architecture | Local manager, cluster manager hoặc external store |

Khi app deploy dưới dạng WAR lên external Tomcat, thay `server.port` trong Spring Boot `application.properties` **không điều chỉnh port của external Connector**. Với executable Spring Boot JAR, `server.port` thường điều khiển embedded server nếu framework hỗ trợ.

## 7. Cấu hình có thể đổi theo môi trường, artifact không đổi

Một release nên có các đầu vào rõ ràng:

~~~text
Same app artifact: shop-v5.2.0.war

Staging:
  app.mode=staging
  db.host=staging-db.internal
  request.timeout.ms=3000

Production:
  app.mode=production
  db.host=prod-db.internal
  request.timeout.ms=3000
~~~

Đây chỉ là cấu hình **không bí mật**. Password, token và private key không được đặt cùng ví dụ file ở nơi quyền truy cập rộng.

Một release pipeline tốt:

1. Build artifact một lần.
2. Ghi checksum, SBOM và version.
3. Deploy artifact tới từng environment.
4. Inject config/secret từ nguồn môi trường.
5. Validate effective config mà không in secret values.
6. Kiểm tra readiness, functional smoke test và HTTP SLI.
7. Giữ bản rollback cùng compatibility với data/schema.

Tách artifact khỏi config không cho phép bỏ qua change control: **thay config cũng là một release-risk event** và cần review/rollback phù hợp.

## 8. Environment variables: tiện nhưng không phải kho bí mật

Environment variables có lợi cho config đơn giản như `APP_MODE`, `HTTP_PORT`, hoặc hostname. Nhưng chúng có giới hạn:

- Chỉ được truyền vào process lúc khởi động trong cách dùng thông thường.
- Thay giá trị ở orchestrator không đồng nghĩa JVM đang chạy nhận giá trị mới.
- Có thể bị lộ qua crash dumps, công cụ debug/process inspection, configuration endpoints hoặc incident logs tùy hệ điều hành/quyền.
- Child processes có thể kế thừa environment.
- Giá trị thường là string; application phải parse/validate type.
- Giá trị nhiều dòng/certificate có thể cần xử lý quoting khó.

**Không mặc định environment variables là an toàn hơn secret files**. Với credential nhạy cảm, secret manager/secret volume được bảo vệ và quyền đọc tối thiểu thường cho phép kiểm soát tốt hơn; cách chọn phụ thuộc threat model và ứng dụng có hỗ trợ đọc file hay không.

## 9. JVM system properties có thể bị lộ qua command line

Ví dụ với cấu hình không bí mật:

~~~bash
java \
  -Dshop.http.readTimeoutMillis=3000 \
  -Dshop.mode=production \
  -jar shop-service.jar
~~~

Cần phân biệt:

- **JVM system property** (`-Dkey=value`): có thể đọc qua `System.getProperty(...)`; có thể xuất hiện trong process arguments hoặc diagnostic commands.
- **Environment variable**: đọc qua `System.getenv(...)`; do launcher/service manager cấp.
- **Application config file**: app/framework phải nạp nó theo precedence rõ ràng.
- **Tomcat `server.xml` property substitution**: phụ thuộc property sources được cấu hình và phiên bản Tomcat.

Không truyền `-Ddb.password=real-secret` hoặc `--db.password=real-secret` qua command line rồi nghĩ nó bí mật, vì argv và command diagnostics có thể để lộ. Cũng không ghi nguyên command line chứa credential vào deployment logs.

## 10. Tomcat property substitution không tự hiểu mọi file secret

`server.xml` có thể sử dụng cách thay thế property theo cơ chế Tomcat, nhưng **không được giả định mọi biến environment, file trên disk hoặc key của Spring Boot đều tự động thay thế được**.

Cần xác minh:

1. Tomcat version và PropertySource được hỗ trợ.
2. Nguồn property đã được đăng ký đúng qua cơ chế startup/config.
3. Giá trị được resolve **trước hoặc trong khi Tomcat parse cấu hình**.
4. Unknown property được xử lý thế nào và có fail-fast không.
5. Secret value có bị ghi ra log diagnostics lúc parser lỗi không.
6. Chạy `configtest` và đọc effective behavior thay vì chỉ nhìn XML.

Nếu dùng framework như Spring Boot, `application.yaml` và `server.xml` là **hai hệ thống cấu hình khác nhau**. Spring config không mặc định thay các thuộc tính của một standalone Catalina instance độc lập.

## 11. Secret: vòng đời cần dài hơn một lần deploy

Một secret nên có:

- **Owner và nguồn sự thật**: hệ thống secret quản lý version.
- **Authentication/IAM**: runtime identity được quyền đọc đúng secret cần dùng.
- **Least privilege**: app chỉ đọc credential cần thiết, không được list toàn bộ vault.
- **Rotation**: quy trình phát hành giá trị mới và thu hồi giá trị cũ.
- **Audit**: biết ai hoặc service nào đã truy cập/đổi secret.
- **Transport protection**: mạng/mount access được bảo vệ.
- **At-rest protection**: secret store dùng encryption và quyền được kiểm soát.
- **Failure handling**: khi secret chưa sẵn sàng, app phải fail rõ ràng, không fall back về credential cũ hard-coded.
- **Retention/cleanup**: không để bản sao trong log, core dump, CI artifact hoặc temporary files.

Cần phân biệt **secret đã thay trong kho** với **secret đã được app đang chạy thực sự sử dụng**. Rotation thường cần reload connector/pool hoặc rolling restart theo loại credential và khả năng ứng dụng.

## 12. File secret và nguyên tắc chỉ đọc

Trong một runtime Linux có thể mount:

~~~text
/run/secrets/shop-db-password
/run/secrets/tls-keystore.p12
~~~

Quyền phù hợp phụ thuộc service UID/GID và cách volume được tạo. Một mô hình an toàn là:

- Thư mục chứa secret không public-listable.
- File chỉ readable bởi đúng process identity hoặc một group được phép.
- Process chạy **non-root** và không có quyền ghi/xóa secret được mount read-only.
- Không dùng `chmod 777` hoặc ghi secret sang `/tmp` công khai.
- Không đưa file secret vào WAR/JAR hoặc final image layer.
- Không in nội dung secret khi validate.
- Backup/incident dumps chứa secret phải có phân loại và retention đặc biệt.

Một file secret không tự biến JVM thành môi trường an toàn tuyệt đối: khi app đọc giá trị, nó có thể tồn tại trong heap, connection pool config hoặc bản dump. Cần bảo vệ các kênh chẩn đoán và process access.

## 13. TLS private key, keystore và truststore phải đặt đúng chỗ

Khi Tomcat trực tiếp terminate TLS, nó cần certificate chain cùng private key/keystore, có thể còn truststore cho mTLS.

| Tài sản | Bí mật? | Vị trí/chính sách |
|---|---|---|
| Public server certificate | Thường không bí mật | Mount config/certificate material có quản lý |
| Private key PEM | Rất nhạy cảm | Secret provider, read-only, quyền hẹp |
| PKCS12 keystore chứa key | Nhạy cảm | Secret volume, rotate theo certificate lifecycle |
| Keystore password | Nhạy cảm | Tách khỏi keystore khi khả thi, secret source khác |
| Truststore CA public | Thường không bí mật nhưng cần integrity | Versioned config/trust distribution |
| Client private key cho mTLS | Rất nhạy cảm | Secret provider, quyền đúng client |

Tình huống khác: nếu HTTPS terminate ở **ingress/proxy**, private key nằm ở tầng đó, không nhất thiết phải đưa vào Tomcat container. Nhưng proxy→Tomcat có thể cần TLS/mTLS tùy network trust boundary; đừng giả định backend HTTP luôn an toàn.

Đừng cho mọi Pod cùng dùng một private key/TLS cert khi không có yêu cầu và quy trình rotation rõ ràng. Không lưu mật khẩu PKCS12 trong “file config công khai” để dễ startup.

## 14. DB credential và connection pools

Khi Tomcat dùng JNDI DataSource, cấu hình URL/pool có thể nằm ở `Context` Resource còn password đến từ secret mechanism được hỗ trợ trong môi trường. Với Spring Boot embedded, ứng dụng có thể đọc external settings rồi xây HikariCP/Tomcat pool.

Không tự coi ví dụ khai báo:

~~~xml
<Resource
    name="jdbc/OrdersDB"
    auth="Container"
    type="javax.sql.DataSource"
    driverClassName="org.postgresql.Driver"
    url="jdbc:postgresql://db.internal:5432/orders"
    username="shop_app"
    maxTotal="30" />
~~~

là một Resource hoạt động đầy đủ trong production: factory/pool, naming setup và credential injection cần đúng Tomcat/version. Đây chỉ là excerpt cho thấy **config URL/pool không nhất thiết phải giữ chung secret**.

Khi đổi DB password:

1. Cấp credential mới và cấu hình DB chấp nhận theo rotation window.
2. Cập nhật nguồn secret.
3. Đảm bảo Tomcat/app thực sự reload DataSource/connection pool hoặc rolling restart.
4. Kiểm tra pooled connections cũ và authentication errors.
5. Thu hồi credential cũ sau khi xác nhận tất cả node đã chuyển.
6. Không tăng JDBC pool để “chữa” lỗi authentication.

**Thay file secret không tự làm các connection đang mở đổi password.** Cần hiểu runtime cache và cách pool khởi tạo connection mới.

## 15. Configuration reload không đồng nghĩa secret rotation hoàn tất

Một hệ thống có thể dùng nhiều kiểu cập nhật:

| Cơ chế | Khi nguồn đổi | Runtime có dùng ngay không? |
|---|---|---|
| Environment variable lúc process start | Deployment đổi env spec | Process đang chạy thường không đổi; rollout/restart |
| File config trên mount | File content có thể đổi | App phải reload/đọc lại; không tự bảo đảm |
| Spring Boot config | Source thay đổi | Phụ thuộc cách reload đã tích hợp; không mặc định |
| Tomcat `server.xml` | File đổi | Nhiều thành phần cần restart/reconfigure theo lifecycle |
| TLS certificate/keystore | Secret mount được cập nhật | Connector reload/restart theo phiên bản/cơ chế cấu hình |
| DB password | Secret đổi | Connection pool cần dùng credential mới cho connection mới |
| Dynamic config service | Provider phát hiện thay đổi | Phải có validation, rollback, consistency và failure policy |

Vì thế mỗi loại config/secret cần xác định **cơ chế reload chính xác, thời điểm có hiệu lực, cách quan sát và rollback**. Khi không chắc, dùng **rolling restart có readiness/drain** thay vì giả định hot reload tự động an toàn.

## 16. Dữ liệu bền vững không nên đặt trong container writable layer

Container image và writable layer có vòng đời ngắn: khi container bị thay hoặc Pod chuyển node, dữ liệu có thể mất.

Không lưu dữ liệu nghiệp vụ ở:

- `/usr/local/tomcat/webapps/shop/uploads` trong một Pod không có durable mount.
- `/tmp` hoặc `$CATALINA_BASE/temp` như kho duy nhất.
- File được sửa ngay bên trong WAR đã expand.
- Container image layer sau build như nơi nhận upload.
- Local node disk mà không có backup/recovery nếu nghiệp vụ yêu cầu dữ liệu sống qua node failure.

Các lựa chọn:

| Dữ liệu | Vị trí khuyến nghị |
|---|---|
| Account/order/payment | Transactional database theo consistency cần thiết |
| Upload tài liệu/ảnh | Object storage hoặc PV được thiết kế đúng |
| Job result cần tải về lâu dài | Durable object store, database metadata |
| HttpSession cần failover | External session store/replication theo yêu cầu |
| Cache có thể tái tạo | In-memory hoặc ephemeral cache có hạn mức |
| JSP compiled output | `work`/temporary writable volume |
| Temporary multipart files | Ephemeral volume, quota và cleanup |
| Audit log bắt buộc lưu lâu dài | Central log pipeline/storage có retention và integrity |
| Thread/heap/JFR dumps | Secured diagnostic artifact storage, không public |

“Persistent volume” không tự giải quyết đồng thời ghi nhiều Pod hoặc backup. Cần xác định access modes, ownership và application write consistency.
## 17. Filesystem mount và vòng đời dữ liệu

Không phải mọi đường dẫn mount cần cùng độ bền:

~~~text
Tomcat runtime/container
  /opt/app/ or /usr/local/tomcat     immutable runtime
  /opt/shop/config                   read-only non-secret config
  /run/secrets/shop                   read-only secret material
  /var/tmp/shop                       ephemeral writable workspace
  /var/log/shop (nếu file-based)      log pipeline / rotation
  /mnt/shop-uploads                   durable store khi cần
~~~

Với upload:

1. Request đến Servlet qua Connector.
2. Multipart parser có thể ghi tệp tạm vào `temp`.
3. Application kiểm tra auth, MIME/type, kích thước, virus scanning theo policy.
4. Sau đó ứng dụng ghi dữ liệu **đã được xác minh** sang durable store.
5. Metadata được ghi vào database, tránh trạng thái mồ côi.
6. Tệp tạm được xóa khi hoàn tất/thất bại.

**Không coi thao tác đổi tên tệp giữa hai filesystem là một giao dịch atomic mặc định.** Khi tệp tạm và persistent volume khác filesystem, cần copy/move theo API hỗ trợ, xác minh checksum và rollback/cleanup nếu lỗi.

## 18. Đặc tính của các kiểu storage trong Kubernetes

| Kiểu lưu | Vòng đời thường gặp | Phù hợp |
|---|---|---|
| Container writable layer | Gắn với container, có thể mất khi recreate | Không dùng cho state quan trọng |
| `emptyDir` | Tồn tại trong vòng đời Pod, mất khi Pod bị xóa | Temp/cache có thể tái tạo |
| PVC/PV | Tồn tại theo storage reclaim policy, độc lập tương đối với Pod | Dữ liệu cần giữ qua Pod recreation |
| `configMap` projected volume | Dữ liệu cấu hình không bí mật | Config files read-only |
| `secret` projected volume | Secret files được mount theo policy | Credential/certificate với quyền giới hạn |
| Object storage/database | Tách khỏi Pod và node | File nghiệp vụ/transactional state, nhiều replicas |
| Node hostPath | Gắn trực tiếp với node cụ thể | Chỉ khi có lý do đặc biệt và ràng buộc bảo mật |

`emptyDir` **không phải persistent storage**: nó có thể sống khi một container trong cùng Pod restart nhưng mất khi Pod bị xóa hoặc dời node.

Một PVC không tự có backup; loại `ReadWriteOnce` thường hạn chế cách gắn volume theo node, không có nghĩa nhiều replicas trên nhiều node có thể cùng ghi an toàn. Một PVC `ReadWriteMany` có thể cho phép nhiều clients mount, nhưng ứng dụng vẫn cần xử lý concurrent writes/locking.

Với cluster Tomcat replicas, object storage hoặc database thường thuận tiện hơn một shared filesystem cho upload nghiệp vụ, tùy độ trễ và yêu cầu giao dịch.

## 19. Dữ liệu tạm cũng cần giới hạn dung lượng

Không bền vững không có nghĩa không cần quản lý. `/tmp`, `work` và multipart upload temp có thể làm đầy disk/ephemeral storage, gây:

- HTTP 500 khi ghi file tạm thất bại.
- JSP compile fail vì `work` không writable.
- Container bị eviction do ephemeral-storage pressure.
- Node I/O chậm, ảnh hưởng các Pod khác.
- File chứa payload người dùng tồn tại lâu hơn dự kiến.
- Log rotation không kịp khiến filesystem đầy.

Cần:

1. Chọn thư mục tạm riêng và write permissions tối thiểu.
2. Đặt multipart size limits và request body limits.
3. Có retention/cleanup an toàn theo lifecycle.
4. Theo dõi disk usage, inode count và file count.
5. Trong Kubernetes, cân nhắc `emptyDir.sizeLimit` cùng resource requests/limits cho ephemeral storage.
6. Không xóa toàn `work/temp` của instance đang chạy tùy tiện nếu chưa biết ứng dụng đang dùng file nào.

Việc chuyển file lớn từ temp sang durable store phải xử lý lỗi giữa chừng; không giả định application luôn có đủ disk.

## 20. Log file, stdout và chính sách thu thập

Tomcat standalone thường dùng JULI và các file log dưới `CATALINA_BASE/logs`, còn Tomcat embedded qua framework thường gửi application logs ra console. Trong container, log collector thu **stdout/stderr** thường có lợi:

- Không cần mỗi Pod tự có persistent log volume.
- Aggregation theo service/node/pod labels.
- Có retention/tìm kiếm tập trung.
- Log không mất chỉ vì ephemeral filesystem bị xóa, **nếu collector đã nhận và lưu thành công**.

Nhưng không tự giả định **mọi log Tomcat** đã ra stdout: JULI file handlers, `AccessLogValve`, application logging frameworks và GC log flags có cấu hình riêng.

Chính sách phù hợp:

| Loại | Khuyến nghị | Chú ý |
|---|---|---|
| Application logs | Structured stdout/stderr hoặc approved sink | Không log tokens/PII/password |
| HTTP access logs | Collector hoặc file với rotation | Không log `JSESSIONID`, Authorization |
| Tomcat JULI logs | Xác minh handlers và output thực | Không để file ngoài collector tự đầy |
| GC logs | Rotation, giới hạn size | Có thể chứa thông tin path/runtime |
| Security audit | Bền vững, access controls và integrity | Không lưu tùy tiện trên ephemeral disk |
| Thread/heap/JFR dump | Secure incident artifact storage | Có thể chứa dữ liệu người dùng/secret |

Nếu dùng file logging trong container, phải chủ động tail/ship và cấu hình rotation. “Có đường dẫn logs” không đồng nghĩa log đã được bảo toàn.

## 21. Chạy Tomcat như systemd service: nơi đặt cấu hình

Trên Linux VM, có thể quản lý Tomcat qua systemd unit. Ví dụ **minh họa**:

~~~ini
[Unit]
Description=Tomcat shop application
After=network.target

[Service]
Type=simple
User=tomcat-shop
Group=tomcat-shop
Environment="CATALINA_HOME=/opt/tomcat/current"
Environment="CATALINA_BASE=/srv/tomcat/shop"
EnvironmentFile=/etc/shop/tomcat-environment
ExecStart=/opt/tomcat/current/bin/catalina.sh run
Restart=on-failure
RestartSec=5
TimeoutStopSec=45
NoNewPrivileges=true
ProtectSystem=strict
ReadWritePaths=/srv/tomcat/shop/logs /srv/tomcat/shop/temp /srv/tomcat/shop/work

[Install]
WantedBy=multi-user.target
~~~

**Đây không phải unit production sẵn dùng.** Trước khi áp dụng cần tạo service identity, directories, perms, paths và kiểm tra hành vi stop signal/startup của đúng script/version. Nếu `webapps` hoặc app cần ghi, phải chủ đích cấp quyền ở đúng nơi; không mở quyền toàn HOME/BASE tùy tiện.

`EnvironmentFile` phù hợp cho **giá trị không bí mật** như app mode, host, port. Nó không tự mã hóa credential và quyền file/diagnostic phải được xét; tránh cho password thật vào environment file dùng chung.

Với systemd hỗ trợ credentials API như `LoadCredential=`, có thể truyền secret dưới dạng file runtime do manager kiểm soát; vẫn cần **ứng dụng/JNDI biết cách đọc path**, và kiểm tra phiên bản systemd/hệ điều hành. Không giả định Tomcat script tự đọc credential file.

## 22. Tổ chức thư mục trên VM và quyền đọc/ghi

Một mô hình tham khảo:

~~~text
/opt/tomcat/current              root-owned, read-only Tomcat runtime
/srv/tomcat/shop/conf            read-only cho tomcat-shop
/srv/tomcat/shop/webapps         artifact deploy có owner rõ
/srv/tomcat/shop/logs            writable, rotated/collected
/srv/tomcat/shop/temp            writable, limited
/srv/tomcat/shop/work            writable, limited
/etc/shop/config.properties      non-secret config, version-managed
/run/secrets/shop/*              secret file, least privilege
/mnt/shop-uploads                durable storage nếu cần
~~~

Đừng triển khai bằng cách chạy Tomcat với quyền root chỉ để ghi log/temp. Hãy cấp `chown`/ACL cho đúng thư mục writable, và thiết kế cách deploy artifact bởi một tài khoản/CI riêng. Process HTTP runtime nên có quyền **đọc WAR và config**, nhưng không nhất thiết được thay binary hoặc overwrite các file cấu hình nhạy cảm.

Một file `server.xml` có khai báo credential hoặc path nhạy cảm cần permission phù hợp ngay cả khi chỉ đọc được bởi service user.

## 23. Docker image nên chứa gì?

Một image Tomcat standalone thường có:

- JDK/JRE được hỗ trợ và Apache Tomcat runtime đã khóa version.
- Application WAR đã được build/test.
- Các thư viện cần cho runtime (không chứa test/CI secrets).
- Bootstrap/health scripts nếu có review và version control.
- Không chứa production password/private key hoặc user uploads.

Minh họa **Dockerfile cấu trúc**, image base là placeholder của tổ chức:

~~~dockerfile
# Chọn image nội bộ đã phê duyệt và khóa digest trong pipeline.
FROM registry.example.test/platform/tomcat:approved

# Artifact bất biến; không COPY credential hoặc upload.
COPY shop.war /usr/local/tomcat/webapps/shop.war

# Runtime config, secrets và temp writable paths
# được quản lý tại deployment/pod spec bên ngoài image.
~~~

Tên registry/tag chỉ minh họa, không phải image có thể tải công khai. Production nên pin base image theo digest đã kiểm duyệt và cập nhật định kỳ để vá CVE.

Cần xác nhận appPath/`CATALINA_BASE` của base image thực tế: không phải mọi image đặt chúng ở `/usr/local/tomcat`. Nếu chạy non-root, phải chuẩn bị quyền writable cho `work`, `temp`, `logs` và các file runtime cần thiết **trước** khi siết filesystem thành read-only.

Không đưa secrets bằng `ARG PASSWORD=...` hoặc `RUN echo token...` trong Dockerfile: build history, layers, caches và logs có thể để lộ giá trị ngay cả khi xóa file ở layer sau.

## 24. Docker Compose lab: tách config, secret và dữ liệu

Ví dụ chỉ dành cho **local/staging được phép**, không phải cấu hình production chuẩn:

~~~yaml
services:
  tomcat:
    image: registry.example.test/platform/shop-tomcat:approved
    ports:
      - "127.0.0.1:8080:8080"
    environment:
      SHOP_CONFIG_FILE: /opt/shop/config/application.properties
      SHOP_DB_PASSWORD_FILE: /run/secrets/shop_db_password
    volumes:
      - ./config/application.properties:/opt/shop/config/application.properties:ro
      - shop-temp:/var/tmp/shop-work
    secrets:
      - shop_db_password

secrets:
  shop_db_password:
    file: ./local-secrets/db-password.txt

volumes:
  shop-temp:
~~~

Những điều bắt buộc hiểu:

- Giá trị `SHOP_DB_PASSWORD_FILE` là **đường dẫn**; Tomcat hoặc app **phải có logic đọc file**. Đặt environment variable đó không tự động khiến JDBC pool có password.
- `./local-secrets/db-password.txt` là file secret của **lab cục bộ**, phải được loại khỏi Git, backup công khai và CI logs. Không dùng cách cấp này như secret manager production.
- Cách Compose cung cấp secrets là file mount; **không mặc nhiên có bảo đảm encryption/ACL của một external secrets manager**.
- Volume `shop-temp` được Docker quản lý có vòng đời khác `emptyDir` của Kubernetes; chỉ dùng cho temp trong ví dụ dù có khả năng tồn tại khi recreate container.
- Đường bind file config yêu cầu file nguồn tồn tại và đúng quyền; app phải được thiết kế đọc config external.
- Chỉ bind HTTP port vào loopback trong lab để tránh mở public.

Với production, nên thay secret source bằng provider được phê duyệt và xác định cơ chế rotation/restart.

## 25. Kubernetes ConfigMap: chứa cấu hình không bí mật

Một ConfigMap ví dụ cho shop app:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: shop-config
data:
  application.properties: |
    shop.mode=production
    shop.read-timeout-ms=3000
    shop.upload-temp-dir=/var/tmp/shop-work
~~~

Các key không bí mật có thể được:

- Inject thành environment variables (với tên key hợp lệ) vào Pod.
- Project thành file trong một read-only volume.
- Được application đọc từ một đường dẫn đã biết.

**Kubernetes không tự liên kết ConfigMap file với Spring, Tomcat `server.xml` hoặc JDBC pool.** Cần cấu hình code/framework/entrypoint để nạp chính xác nội dung và precedence.

Đừng đặt password/token trong ConfigMap vì người có quyền đọc ConfigMaps có thể đọc plaintext. Dù ConfigMap được mount read-only, nội dung vẫn không được mã hóa theo cách của một hệ thống secret-management chỉ vì nó nằm trong Kubernetes.

## 26. Kubernetes Secret: quy trình tạo nằm ngoài source code

Một Secret object có thể được Pod tham chiếu qua volume hoặc environment variable, nhưng **Kubernetes Secret không phải kho mật mã bảo đảm an toàn theo mặc định**:

- Trường `data` dùng encoding base64, **không phải encryption**.
- Dữ liệu lưu trong etcd cần được bảo vệ bằng encryption-at-rest và quyền Kubernetes RBAC phù hợp.
- Kubernetes audit/logging, workload identity và quyền đọc secrets cần đánh giá.
- Quyền cho phép list/watch Secret trong namespace có thể rất nhạy cảm.
- Secret manifest chứa `stringData` plaintext không nên commit vào Git hoặc chia sẻ rộng.

Ví dụ bên dưới **không tạo Secret với giá trị giả**, mà giả định đội platform đã provision sẵn một Secret hợp lệ tên `shop-db-credentials` chứa key `password`.

Khi dùng Secret từ external provider, vẫn cần kiểm tra cơ chế đồng bộ, độ trễ cập nhật, quyền mount, audit và hành vi khi provider mất kết nối. Không trông chờ secret tự xoay vòng nếu application không reload.

## 27. Kubernetes Deployment: mount đúng ba loại dữ liệu

Đoạn YAML minh họa **chỉ các phần liên quan đến config/secret/temp** của một workload; deployment thực cần đảm bảo image, readiness, storage và network được kiểm duyệt:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: shop
spec:
  replicas: 2
  selector:
    matchLabels:
      app: shop
  template:
    metadata:
      labels:
        app: shop
    spec:
      containers:
        - name: tomcat
          image: registry.example.test/platform/shop-tomcat:approved
          ports:
            - name: http
              containerPort: 8080
          env:
            - name: SHOP_CONFIG_FILE
              value: /opt/shop/config/application.properties
            - name: SHOP_DB_PASSWORD_FILE
              value: /run/secrets/shop/password
          volumeMounts:
            - name: config
              mountPath: /opt/shop/config
              readOnly: true
            - name: db-secret
              mountPath: /run/secrets/shop
              readOnly: true
            - name: temp
              mountPath: /var/tmp/shop-work
          resources:
            requests:
              cpu: "250m"
              memory: "512Mi"
            limits:
              cpu: "1"
              memory: "1Gi"
      volumes:
        - name: config
          configMap:
            name: shop-config
        - name: db-secret
          secret:
            secretName: shop-db-credentials
            items:
              - key: password
                path: password
        - name: temp
          emptyDir:
            sizeLimit: "512Mi"
~~~

Những con số tài nguyên chỉ làm ví dụ. **Deployment này chưa phải cấu hình production hoàn chỉnh**: chưa thể hiện startup/readiness/liveness probes, securityContext, ephemeral-storage requests/limits, Secret creation, network policy, Ingress, PDB, HPA hay đường dẫn logs/work và Tomcat base permissions.

Đặc biệt:

- `SHOP_CONFIG_FILE` và `SHOP_DB_PASSWORD_FILE` chỉ là **hợp đồng mà ứng dụng cần hỗ trợ**; nó không được Tomcat/Java tự hiểu.
- ConfigMap/Secret không tự thay cấu hình Connector của Tomcat external, trừ khi bootstrap/container được thiết kế nạp chúng.
- Nếu Tomcat cần ghi `work/temp/logs`, phải cấp writable paths riêng phù hợp với image.
- Một Pod có read-only config/secret mount vẫn có thể bị lỗi nếu process user không có quyền đọc file.
- `emptyDir` là temp; không dùng nó làm kho upload nghiệp vụ cần tồn tại qua Pod recreation.

## 28. Mount server.xml: cẩn thận cấu hình mặc định

Nhiều người muốn mount riêng `server.xml` từ ConfigMap để thay HTTP port hoặc thread settings. Cần thận trọng:

- `server.xml` là **toàn bộ cấu hình Catalina Server/Service/Engine/Host/Connector**, không phải một mẩu properties.
- Nếu mount **cả thư mục `conf/`** từ ConfigMap chỉ chứa một file, các file mặc định khác như `web.xml`, `context.xml`, `catalina.properties` có thể bị che.
- Mount từng file bằng `subPath` có thể hữu ích nhưng **không nhận projected ConfigMap updates theo cơ chế cập nhật volume thông thường**.
- Nếu config change đòi Tomcat restart, hot-update file cũng không khiến Connector tự reload.
- Nếu chứa secret hoặc certificate path, phải dùng secret volume riêng, không đưa secret plaintext vào ConfigMap.
- Tomcat base dir, owner/group, file permissions và startup parser cần đồng bộ.

Một thiết kế có kiểm soát: tạo hoàn chỉnh BASE config qua image hoặc init/bootstrap từ **source versioned**, mount file config thích hợp vào path mà Tomcat thực sự đọc, xác minh file tồn tại/quyền rồi khởi động. Thay đổi cấu hình bằng **rolling deployment có readiness** thay vì dựa vào việc file tự thay khi app đang chạy.

## 29. ConfigMap/Secret update không phải hot reload ứng dụng

Kubernetes có nhiều cơ chế trình bày dữ liệu:

| Nguồn | Khi thay Secret/ConfigMap | JVM/Tomcat có dùng ngay không? |
|---|---|---|
| Container env từ ConfigMap/Secret | Env của Pod hiện tại thường không đổi | Thường phải tạo Pod mới |
| Projected ConfigMap/Secret volume | Kubelet cập nhật theo cơ chế có độ trễ, trừ các trường hợp như `subPath` | Chỉ khi app reread/reload |
| Volume với `subPath` | Không nhận automatic projected updates theo cách thông thường | Thường cần rollout/remount |
| External CSI/provider volume | Phụ thuộc driver/provider và tính năng rotation | Phụ thuộc app reload và driver |
| WAR config packaged sẵn | Không đổi khi ConfigMap đổi | Phải thay artifact/launcher hoặc nạp external config |

Nếu cần mật khẩu DB mới, cập nhật Kubernetes Secret **không đồng nghĩa HikariCP/DBCP2 tự đọc lại password**. Nếu cần keystore TLS mới, Tomcat Connector phải reload certificate theo API/version hỗ trợ hoặc rolling restart.

Thực hành an toàn là dùng checksum/config version làm trigger cho rolling update (nếu pipeline hỗ trợ), có readiness probe, quan sát lỗi xác thực/TLS và rollback. Tránh ghi nhận "rotation complete" chỉ vì Kubernetes Secret đã được cập nhật.

## 30. Chạy non-root và read-only root filesystem

Một Pod có thể đặt:

~~~yaml
securityContext:
  runAsNonRoot: true
  runAsUser: 10001
  runAsGroup: 10001
  allowPrivilegeEscalation: false
  readOnlyRootFilesystem: true
  capabilities:
    drop: ["ALL"]
~~~

Đây là **securityContext cấp container**, cần đặt đúng vị trí trong Pod spec, không phải file standalone hoàn chỉnh.

Lợi ích: hạn chế quyền ghi/leo thang của process. Nhưng nếu dùng Tomcat distribution mặc định và chỉ bật ngay `readOnlyRootFilesystem` mà không chuẩn bị mounts, có thể gặp:

- `work` không ghi được JSP compiled files.
- `temp` không ghi được multipart data.
- File logs không ghi được nếu JULI/accesslog vẫn ghi file.
- Runtime tạo file dưới BASE nhưng BASE read-only.
- Secret file không readable bởi UID 10001.
- WAR auto-deploy/expand cần ghi vào appBase nhưng appBase bị read-only.

Cách xử lý đúng: thiết kế image với đường dẫn read-only và **các vùng writable tối thiểu**, gắn `emptyDir` hoặc volume phù hợp, phân quyền đúng UID/GID. Không bật root hoặc `chmod 777` để che lỗi permission.
## 31. UID/GID và quyền truy cập volume

Non-root chỉ phát huy tác dụng khi **process identity** và **file ownership/mode** tương thích. Hãy xác minh:

- `runAsUser`/`runAsGroup` có khớp với user trong image và các thư mục ứng dụng?
- Process có quyền đi qua các thư mục cha (execute bit) để đọc file secret?
- Secret projection và volume driver có hỗ trợ ownership/`fsGroup` theo cách mong muốn?
- ConfigMap/Secret chỉ được mount read-only; application không cố ghi đè chúng?
- `work`, `temp` và file logging có vùng writable riêng, có quota?
- UID động của môi trường chạy có được image hỗ trợ?
- Không bật privileged container, hostPath hoặc chmod quá rộng để che lỗi?

Một file có mode đọc hạn chế nhưng thư mục cha không traverse được vẫn gây Permission denied. Cần sửa quyền có mục đích, không chuyển tất cả secrets thành world-readable.

## 32. Dữ liệu upload: PV hay object storage?

File upload nghiệp vụ phải đi qua xác thực, giới hạn kích thước, kiểm tra nội dung/MIME và cơ chế lưu bền vững.

**Object storage** thường phù hợp với nhiều replicas khi cần upload/download qua API hoặc signed URL. Cần bucket IAM, encryption, versioning/retention, checksum và backup.

**Persistent volume** có thể phù hợp với ứng dụng legacy yêu cầu filesystem, nhưng cần đánh giá:

- Access modes `ReadWriteOnce`/`ReadWriteMany` và multi-node scheduling.
- Đồng thời ghi, file locks, atomic updates và path traversal.
- Dung lượng, permissions, backup/snapshot và restore.
- Sự nhất quán giữa file và metadata DB.
- Storage failure domain và reclaim policy.

Một response `201 Created` trả về khi file chỉ tồn tại trong `emptyDir` có thể vi phạm hợp đồng nghiệp vụ nếu người dùng mong file còn tồn tại sau khi Pod bị xóa.

## 33. Session state cần quyết định riêng

`HttpSession` thường nằm trong heap của một JVM. Tăng số replica Tomcat không tự biến session thành durable storage.

| Giải pháp | Lưu state tại | Cần kiểm thử |
|---|---|---|
| Local session + LB sticky | Heap một node | Pod chết, LB failover |
| Tomcat Tribes replication | Bản sao giữa các node | Serializable, membership, split-brain |
| External session store | DB/Redis qua integration | TTL, revoke/logout, failover |
| Stateless design | Token/identity + DB nghiệp vụ | Token rotation/revocation, bảo mật |

**Không coi session replication là database transaction.** Order/payment cần durable business store với concurrency/idempotency semantics rõ ràng.

## 34. Startup validation: thất bại rõ nhưng không lộ bí mật

Lúc Tomcat/ứng dụng khởi động, nên kiểm tra:

1. Các file cấu hình bắt buộc tồn tại và readable.
2. Secret path hợp lệ, file có đúng nội dung theo format hợp đồng.
3. Connector, ports, thread/pool limits được parse đúng.
4. `temp/work` writable, có đủ ephemeral storage.
5. DB và dependency thiết yếu có timeout/retry hợp lý.
6. Nếu cấu hình sai vĩnh viễn, fail-fast để rollout bị chặn; nếu dependency tạm unavailable, readiness phản ánh đúng.
7. Error log chỉ ghi **tên key/path và nguyên nhân**, tuyệt đối không in secret values.
8. Có smoke tests kiểm tra actual runtime config mà không lộ credentials.

Ví dụ message phù hợp:

~~~text
ERROR: SHOP_DB_PASSWORD_FILE is missing or unreadable
ERROR: shop.read-timeout-ms must be a positive integer
ERROR: Catalina work directory is not writable
~~~

Ví dụ cần tránh:

~~~text
ERROR: DB password was SuperSecret...
DEBUG: Dumping all environment variables
~~~

## 35. Đọc file secret khi dùng Spring Boot

Một biến environment có hậu tố `_FILE` là **hợp đồng do ứng dụng hoặc entrypoint tự định nghĩa**, không phải chức năng mặc định của Tomcat hoặc mọi JDBC library.

Ví dụ Spring Boot dùng HikariCP, với điều kiện nhóm đã cấu hình dependency/framework phù hợp:

~~~java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import javax.sql.DataSource;
import com.zaxxer.hikari.HikariConfig;
import com.zaxxer.hikari.HikariDataSource;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.env.Environment;

@Configuration
public class ShopDataSourceConfiguration {

    @Bean
    DataSource dataSource(Environment env) throws Exception {
        String file = System.getenv("SHOP_DB_PASSWORD_FILE");
        if (file == null || file.isBlank()) {
            throw new IllegalStateException(
                "Missing SHOP_DB_PASSWORD_FILE");
        }

        String password = Files.readString(
            Path.of(file), StandardCharsets.UTF_8);

        HikariConfig cfg = new HikariConfig();
        cfg.setJdbcUrl(
            env.getRequiredProperty("spring.datasource.url"));
        cfg.setUsername(
            env.getRequiredProperty("spring.datasource.username"));
        cfg.setPassword(password);
        cfg.setMaximumPoolSize(20);

        return new HikariDataSource(cfg);
    }
}
~~~

Đây là **ví dụ minh họa**, không phải production configuration hoàn chỉnh. Cần JDBC/TLS settings, limits/timeouts, graceful close, audit và handling khi secret file format có newline. **Không tự `trim()` secret** vì một số password hợp lệ có khoảng trắng; định dạng file phải được thống nhất với secret provisioner.

Đoạn code chỉ đọc password **khi tạo bean**. Sau khi Kubernetes cập nhật file, Hikari pool không tự thay credential; cần cơ chế reload được support hoặc rolling restart. Nếu ứng dụng sử dụng Tomcat JNDI DataSource do container sở hữu, phải xử lý credential ở **Resource/container layer**, không tạo thêm pool vô ý.

## 36. Startup, readiness và liveness với WAR trên Tomcat

Nếu WAR deploy ở `/shop`, probe phải gọi **đúng Context path**, không chỉ root page của Tomcat.

~~~yaml
startupProbe:
  httpGet:
    path: /shop/health/startup
    port: http
  periodSeconds: 5
  failureThreshold: 24

readinessProbe:
  httpGet:
    path: /shop/health/ready
    port: http
  periodSeconds: 5
  failureThreshold: 3

livenessProbe:
  httpGet:
    path: /shop/health/live
    port: http
  periodSeconds: 10
  failureThreshold: 3
~~~

Đây chỉ là đoạn cấu hình probe trong container, endpoint phải được ứng dụng cung cấp và bảo vệ phù hợp. `http` phải khớp named port.

- **Startup** cho thời gian Catalina khởi tạo/triển khai WAR.
- **Readiness** quyết định nhận traffic mới khi config/secret/dependency đủ dùng.
- **Liveness** quyết định process còn có khả năng tiến triển, không nên phụ thuộc trực tiếp một database bên ngoài đang outage nếu điều đó tạo restart storm.

HTTP 200 tại `/` không chứng minh `/shop` hoạt động, và readiness 503 không đồng nghĩa JVM phải restart.

## 37. Rolling update khi config hoặc secret thay đổi

~~~mermaid
sequenceDiagram
    participant Owner as Config/Secret owner
    participant CD as Deployment pipeline
    participant K as Kubernetes
    participant Old as Old Tomcat Pods
    participant New as New Tomcat Pods

    Owner->>CD: Phê duyệt config/secret version mới
    CD->>K: Update source và workload revision
    K->>New: Tạo Pods với revision mới
    New->>New: Validate, start và readiness
    K->>Old: Drain/terminate theo policy
    K->>New: Tăng traffic dần
    CD->>CD: Quan sát 5xx, latency, auth, logs
    CD->>Owner: Hoàn tất hoặc rollback
~~~

Để an toàn:

1. Cấu hình có version/change ID và review.
2. Secret đã provision trước khi tạo workload revision mới.
3. Startup xác nhận file path, quyền và schema.
4. Pod mới ready trước khi rút đủ Pod cũ.
5. Database/HTTP upstream có budget cho surge.
6. Credentials mới/cũ có thời gian overlap khi provider cho phép.
7. Rollback không phụ thuộc credential cũ đã bị revoke.
8. Hoàn tất khi **runtime thực sự dùng phiên bản mới**, không chỉ object Secret đã đổi.

Kubernetes **không mặc định restart mọi Pod** chỉ vì ConfigMap/Secret đổi. Phải dùng workload revision/rollout controller phù hợp nếu muốn restart có kiểm soát.

## 38. Runbook đổi password database

**Mục tiêu:** đổi secret mà không sửa WAR/image và giảm downtime.

1. Kiểm kê DataSource owner: Tomcat JNDI Resource hay application-managed pool?
2. Tạo credential mới và xác định overlap/grace period theo DB policy.
3. Provision phiên bản mới trong secret store.
4. Kiểm tra IAM và quyền secret mount của workload.
5. Canary một node/POD mới, kiểm tra connection creation.
6. Giám sát JDBC authentication errors, pool borrows, HTTP 5xx và p95/p99.
7. Rollout dần, không tạo connection storm vào database.
8. Xác nhận không node nào còn dùng credential cũ để tạo connection mới.
9. Revoke credential cũ khi chứng cứ cho phép.
10. Kiểm tra backup/rollback plan không tham chiếu secret đã bị thu hồi.
11. Ghi audit trail **không chứa password thật**.

Đổi Secret volume không tự làm Tomcat DBCP2/HikariCP thay password và tất cả pooled connections. Nếu DB không hỗ trợ overlap, cần maintenance plan hoặc cơ chế chuyển đổi riêng có phê duyệt.

## 39. Runbook đổi TLS certificate

1. Xác định TLS terminate tại ingress/proxy hay Tomcat Connector.
2. Kiểm tra domain/SAN, chain, expiry, key type và mTLS requirements.
3. Nhận/cấp certificate và private key qua secret provider được duyệt.
4. Mount certificate/PKCS12 read-only, password/key permission hạn chế.
5. Chọn reload mechanism thực sự hỗ trợ bởi đúng Tomcat/ingress version hoặc rolling restart.
6. Canary kiểm tra HTTPS hostname/SNI/chain và TLS handshake.
7. Giám sát 4xx/5xx, TLS errors và backend health.
8. Rollout các node, xác minh certificate mới đang được endpoint phục vụ.
9. Revoke/xóa key cũ theo chính sách, xét cả backups/file tạm.

Khi TLS terminate tại proxy, Tomcat không nhất thiết phải restart. Khi TLS terminate tại Tomcat, file keystore đã thay **không chứng minh** Connector đã nạp certificate mới; phải kiểm tra kết quả handshake thực tế.

## 40. Backup/restore phải bám theo dữ liệu nghiệp vụ

| Tài sản | Cách quản lý khôi phục |
|---|---|
| Tomcat binary/WAR/image | Giữ artifact/checksum và rebuild/redeploy policy |
| Config không bí mật | Version control, history/approval |
| Secrets | Secret provider backup/recovery có mã hóa/kiểm soát quyền |
| Database | Backup/PITR và restore drill theo RPO/RTO |
| Upload/object storage | Backup/versioning cùng metadata consistency |
| PVC chứa dữ liệu nghiệp vụ | Snapshot/backup theo storage/app consistency |
| `temp/work`/cache | Thường có thể tái tạo, không cần backup |
| Access/audit logs | Retention/integrity theo compliance |
| Heap/JFR dumps | Retention ngắn, bảo vệ đặc biệt vì có thể chứa PII/secrets |

Backup container image **không phải backup database hoặc upload**. Tạo snapshot thành công cũng chưa đủ; phải thực hành restore vào môi trường riêng, đo RPO/RTO và kiểm chứng dữ liệu có thể phục vụ.

## 41. Khi file đã thay nhưng runtime vẫn chạy cấu hình cũ

Những nguyên nhân thường gặp:

- `CATALINA_BASE` runtime khác path bạn đang sửa.
- ConfigMap mount đến đường dẫn không được Tomcat/app đọc.
- Spring Environment override bằng env/profile cao ưu tiên hơn config file.
- `server.xml` được mount sau khi Tomcat đã parse; restart/reload chưa xảy ra.
- Secret bị mount bằng `subPath`, không nhận projected update.
- DB pool giữ password cũ trong memory.
- App đang chạy image/WAR version cũ dù deployment spec đã đổi.
- Một vài Pod còn ở revision cũ do rollout chưa hoàn tất.
- Secret file không readable bởi UID/GID process.
- ConfigMap thiếu các Tomcat `conf` files mặc định bị mount che.
- Log file vẫn nằm dưới `logs` nhưng collector chỉ thu stdout.

Giải pháp là kiểm chứng **effective config path, Pod image/revision, mount, process identity, startup logs và SLI**. Không dump toàn bộ environment/system properties hoặc in nội dung secret ra terminal để tìm lỗi.

## 42. Troubleshooting theo triệu chứng

| Triệu chứng | Giả thuyết | Kiểm tra |
|---|---|---|
| Pod CrashLoopBackOff | Config sai, secret thiếu, permission, OOM | Exit reason, redacted logs, startup validation |
| Tomcat Permission denied | Root FS read-only hoặc UID sai | `work/temp/logs` volumes và ownership |
| Multipart upload 500 | Temp full hoặc durable store down | Quota, disk/inodes, storage health |
| Upload mất sau redeploy | Ghi container layer/emptyDir | Durable store và backup |
| DB auth fail sau rotation | Pool/Pod giữ credential cũ | Secret version và rolling restart |
| Connection storm lúc rollout | Too many pool initializations | Surge budget, backoff, DB max connections |
| TLS vẫn trả cert cũ | Connector/ingress chưa reload | Handshake probes tới mọi node |
| Một Pod giữ config cũ | Revision/subPath/update delay | Pod age, mounts, rollout status |
| App không thấy ConfigMap | Wrong path hoặc app không nạp file | Source precedence, entrypoint |
| Tomcat restart storm khi DB down | Liveness dependency quá mạnh | Tách readiness/liveness |
| RSS cao dù heap thấp | Native/direct memory/thread stacks | JVM metrics, NMT, cgroup |
| Không thấy access log | JULI/Valve ghi file ngoài collector | Handlers, shipper/rotation |
| Secret lộ image history | Build ARG/layer chứa secret | Rotate/revoke, audit, rebuild |
| Secret unreadable | UID/GID/file mode/driver | Mount permission và process identity |
| Hai Pod ghi đè file | Shared PV thiếu concurrency logic | Locking/DB/object-store approach |
| JNDI Resource không hiệu lực | Container vs embedded ownership sai | Resource config/lookup và pool |
| Restore không dùng được | Snapshot không nhất quán, chưa thử | Restore drill và data integrity |

Không khắc phục bằng cách tắt TLS, RBAC hoặc bật privileged/root khi chưa xác định nguyên nhân.

## 43. Bài thực hành staging

**Môi trường:** Tomcat staging, dữ liệu/credentials giả, không truy cập Internet công khai ngoài nhu cầu lab.

### A. Phân loại và externalize

1. Kiểm kê artifact, non-secret config, secret, durable files, temp, logs và session.
2. Tách file cấu hình không bí mật khỏi WAR/image.
3. Mount ConfigMap/config file tới path app đọc thực tế.
4. Provision secret file bằng nguồn được phê duyệt.
5. Chuẩn bị `temp/work` writable và upload store bền vững.
6. Kiểm tra startup/readiness, log không in secret values.

### B. Thử vòng đời dữ liệu

1. Upload một file giả, xác minh metadata và durable object.
2. Restart/recreate Pod.
3. Kiểm tra file vẫn tải về đúng authorization.
4. Tạo tệp cache/temp và xác nhận mất nó không ảnh hưởng nghiệp vụ.
5. Xác nhận các log đã được collector lưu theo retention.

### C. Thử rotation

1. Thay credential DB lab với overlap nếu có.
2. Rollout canary, kiểm tra kết nối với password mới mà không in password.
3. Thu hồi credential cũ, xác nhận không có node tiếp tục dùng.
4. Thử rollback image/config theo kế hoạch.
5. Thử đổi certificate lab, kiểm tra handshake sau reload.

### D. Thử lỗi an toàn

1. Cho config bắt buộc bị thiếu → startup fail rõ.
2. Cho secret unreadable → error message không lộ nội dung.
3. Cho temp mount không writable → tái hiện và khắc phục quyền.
4. Cho DB lab unavailable → readiness NOT_READY mà không tạo restart storm.
5. Thử ConfigMap update khi app không reload → nhận biết cần restart.
6. Thử restore một object/record từ backup sandbox.

Ghi bảng: **tài sản → nguồn → đường runtime → quyền → persistence → reload/rotation → backup → owner → evidence**. Không chạy các fault tests này trên production.

## 44. Checklist production

- [ ] WAR/JAR và Tomcat binaries versioned, image reproducible, không chứa secret.
- [ ] Đã phân biệt `CATALINA_HOME` và `CATALINA_BASE`, biết runtime thực đọc đường nào.
- [ ] Tách non-secret config, secret, durable data, temp, logs và diagnostics.
- [ ] Không hard-code credential vào source, image, artifact, command-line flags.
- [ ] Environment variables được dùng theo threat model, không coi như secret vault.
- [ ] Secret provider có IAM/RBAC, audit, rotation và recovery được kiểm soát.
- [ ] Secret volume read-only, UID/GID/mode đúng, không dùng chmod rộng.
- [ ] Rotation có kế hoạch reload/restart của Tomcat/DB pool/Connector thật.
- [ ] Không giả định Spring config tự cấu hình external Tomcat `server.xml`.
- [ ] TLS private key được lưu ở đúng termination point.
- [ ] Không tạo trùng JDBC connection pool và không vượt global DB budget.
- [ ] Upload/job results bền vững ở DB/object storage/PV phù hợp; có backup/restore drill.
- [ ] Container writable layer/`emptyDir` không phải kho dữ liệu nghiệp vụ.
- [ ] Multipart limits, temp quotas, disk/inode monitoring và cleanup có hiệu lực.
- [ ] Logs có collector hoặc file rotation/shipper; heap/JFR dumps được bảo vệ.
- [ ] Process non-root, filesystem read-only khi có writable mounts phù hợp.
- [ ] ConfigMap/Secret mounts không che mất Tomcat default `conf`.
- [ ] Hiểu `subPath` và cơ chế cập nhật volume khi ConfigMap/Secret thay đổi.
- [ ] Startup/readiness/liveness probes đúng Context path và dependency semantics.
- [ ] Rollout có config version, change approval, canary, rollback và smoke tests.
- [ ] Có kế hoạch backup/restore, RPO/RTO và session strategy khi scale replicas.
- [ ] Có runbook chẩn đoán auth failures, permission, missing files, stale config.
- [ ] Từng tài sản có owner, source of truth, quyền truy cập và retention rõ.

**Kết luận:** Khi vận hành Apache Tomcat như dịch vụ hoặc container, **không đóng gói toàn bộ cấu hình, bí mật và dữ liệu cùng WAR/image**. Artifact nên bất biến và có version; cấu hình thường được cấp theo môi trường; secrets có nguồn tin cậy, quyền hạn và rotation riêng; dữ liệu nghiệp vụ nằm ở store bền vững; logs và temp có collector/quota/cleanup. Kết hợp `CATALINA_HOME`/`CATALINA_BASE`, systemd, Docker/Kubernetes mounts, non-root permissions, startup validation, rollout và restore drills sẽ giúp hệ thống Tomcat dễ nâng cấp, an toàn và phục hồi được trong production.





