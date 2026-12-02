# Phân biệt H2 nhúng với PostgreSQL bên ngoài trong Sonatype Nexus Repository

## 1. Bài toán lưu trữ của Nexus

Sonatype Nexus Repository là dịch vụ quản lý và phân phối artifact trong chuỗi build/phát hành: Maven JAR/POM, npm package, Docker/OCI image và nhiều định dạng khác. Khi cài Nexus, nhóm vận hành không chỉ chọn dung lượng ổ đĩa mà còn phải hiểu **database lưu metadata** và **blob store lưu nội dung artifact**. Hai tầng này phải nhất quán để Nexus có thể tìm, cấp quyền, tải và dọn dẹp các artifact đúng cách.

Đối với những phiên bản/edition Nexus Repository 3 có hỗ trợ, hai phương án database thường được xem xét là **H2 nhúng (embedded H2)** và **PostgreSQL chạy độc lập (external PostgreSQL)**.

- **H2 nhúng** chạy trong cùng tiến trình Nexus và thường lưu dữ liệu database bền vững dưới dạng file trên storage mà Nexus quản lý.
- **PostgreSQL bên ngoài** là một tiến trình/dịch vụ database độc lập, Nexus kết nối qua mạng và sử dụng database đó để lưu thông tin được ứng dụng quản lý.

**Điểm cốt lõi:** Dùng PostgreSQL không có nghĩa JAR, npm tarball hay Docker layer được chuyển sang các bảng PostgreSQL; chúng vẫn được Nexus lưu, tra cứu và phục vụ thông qua cơ chế blob store. Database giữ metadata và quan hệ tham chiếu tới nội dung.

### Mục tiêu học tập

Hoàn thành bài này, bạn có thể:

1. Giải thích metadata database và blob store nằm ở đâu trong kiến trúc Nexus.
2. Phân biệt vòng đời, failure domain, yêu cầu tài nguyên, backup và mức độ phức tạp giữa H2 và PostgreSQL.
3. Chọn hướng triển khai sơ bộ cho môi trường học tập, một node và hệ thống cần vận hành/khả dụng cao.
4. Xác định những điều cần kiểm tra trước khi đổi database hoặc nâng cấp Nexus.
5. Chẩn đoán các triệu chứng liên quan tới database mà không sửa trực tiếp dữ liệu nội bộ của Nexus.

> **Giới hạn phiên bản:** Khả năng dùng H2/PostgreSQL, cấu hình, yêu cầu license, hỗ trợ clustering/HA và con đường chuyển đổi database **phụ thuộc phiên bản, edition và kiến trúc Nexus cụ thể**. Không tự coi mọi bản Nexus đều hỗ trợ cả hai cách. Bài này giải thích nguyên lý và quy trình ra quyết định; trước thao tác thực tế phải kiểm tra tài liệu Sonatype cho đúng bản đang sử dụng.

## 2. Metadata và blob store là hai lớp khác nhau

Xét một CI pipeline publish Maven artifact:

```text
com.example:checkout-api:2.4.0
  checkout-api-2.4.0.pom
  checkout-api-2.4.0.jar
```

Nexus có thể cần ghi các thông tin như repository chứa artifact, tọa độ component, đường dẫn và thuộc tính asset, checksum, liên kết tới blob, cũng như nhiều thông tin về cấu hình, bảo mật hoặc tác vụ vận hành. **Metadata database** giúp Nexus truy vấn và quản lý những thông tin này.

Nội dung nhị phân của các file POM, JAR hoặc các thành phần image thuộc lớp **blob store**. Blob store có thể được lưu trên filesystem hoặc backend được phiên bản/edition hỗ trợ. Một repository hosted hoặc proxy có thể được gán blob store; group chủ yếu tổng hợp các repository thành viên để client đọc.

```mermaid
flowchart TB
    C["CI/CD, Maven, npm, Docker client"] --> N["Nexus Repository application"]
    N --> R["Repository logic: hosted / proxy / group"]
    R --> M["Metadata: component, asset, config, blob reference"]
    R --> B["Blob content: JAR, POM, npm tarball, image data"]
    M --> D{"Database backend"}
    D --> H["H2 embedded: cùng tiến trình Nexus"]
    D --> P["PostgreSQL: dịch vụ riêng"]
    B --> S[("Blob store: filesystem / backend hỗ trợ")]
```

Sơ đồ mô tả **hai lựa chọn database thay thế nhau** trong cùng một triển khai, không phải Nexus sẽ ghi đồng thời metadata vào cả H2 lẫn PostgreSQL. Các quan hệ vật lý nội bộ, loại metadata và đường dẫn phụ thuộc phiên bản sản phẩm.

| Loại dữ liệu | Ví dụ | Thành phần đảm nhận chính |
| --- | --- | --- |
| Danh tính component/asset | Maven coordinates, asset path, thuộc tính được quản lý | Metadata/database của Nexus |
| Quan hệ tới nội dung | Tham chiếu nội bộ từ asset tới blob | Metadata kết hợp blob store |
| Byte artifact | JAR, npm package tarball, nội dung Docker/OCI | Blob store |
| Cấu hình và trạng thái ứng dụng | Nhiều thông tin repository, quyền, tác vụ và trạng thái vận hành | Database/cấu hình Nexus tùy phiên bản |
| File cấu hình triển khai | Tham số khởi động, secret được inject, cấu hình container/host | Hệ thống triển khai; không mặc định nằm toàn bộ trong database |

**Hậu quả vận hành:** Khôi phục chỉ blob store mà thiếu metadata tương ứng, hoặc chỉ database mà không có blob tương ứng, có thể khiến Nexus nhìn thấy asset nhưng không tải được, hoặc có blob mà ứng dụng không còn liên kết tới. Vì vậy backup/restore phải xét **toàn bộ hệ thống lưu trữ nhất quán**.

## 3. H2 nhúng hoạt động như thế nào?

**H2** là hệ quản trị cơ sở dữ liệu quan hệ có chế độ embedded. Trong cấu hình H2 nhúng được Nexus hỗ trợ, engine database chạy cùng JVM/tiến trình Nexus. Dữ liệu bền vững thường được ghi vào file ở vùng dữ liệu Nexus, không phụ thuộc một daemon database riêng.

```mermaid
flowchart LR
    U["Maven / npm / CI client"] --> NX["Container / process Nexus"]
    subgraph Host["Host/container runtime"]
      NX --> H["H2 engine nhúng"]
      H --> F[("File database trên persistent storage")]
      NX --> BS[("Blob store")]
    end
```

### 3.1. Ưu điểm

- **Ít thành phần cần vận hành:** Không bắt buộc triển khai, cấu hình mạng, tài khoản và giám sát một PostgreSQL server riêng chỉ để khởi động Nexus.
- **Dễ dựng môi trường học tập hoặc single-node:** Có thể quản lý vòng đời ứng dụng và dữ liệu trong cùng mô hình triển khai bền vững.
- **Không cần kết nối database qua mạng:** Một lớp lỗi mạng giữa Nexus và DB được loại bỏ; vẫn cần giám sát filesystem, storage và tài nguyên JVM.
- **Cấu hình ban đầu gọn:** Phù hợp khi phiên bản Nexus được chọn cho phép H2 và nhu cầu vận hành thực tế không đòi hỏi kiến trúc khác.

### 3.2. Giới hạn và trách nhiệm

- **Chung failure domain với tiến trình/host Nexus:** Lỗi host, storage hoặc quy trình phục hồi có thể ảnh hưởng đồng thời ứng dụng và database.
- **Database sử dụng tài nguyên của node Nexus:** Khối lượng metadata, contention I/O, CPU và bộ nhớ có thể cạnh tranh với xử lý repository và blob store.
- **Không phải PostgreSQL server cho phép kết nối ngoài:** Không thiết kế nhiều tiến trình Nexus tùy ý cùng mở file H2 để chia sẻ database.
- **Backup phải nhất quán:** Sao chép file H2 trong khi Nexus vẫn ghi có thể không tạo được bản backup hợp lệ; phải dùng phương pháp sao lưu được Sonatype hỗ trợ cho phiên bản và trạng thái dịch vụ.
- **Giới hạn HA và scale phụ thuộc hỗ trợ của sản phẩm:** Không suy rằng gắn chung thư mục chứa file H2 vào nhiều pod tạo thành một cụm Nexus an toàn.

### 3.3. H2 embedded không đồng nghĩa với in-memory tạm thời

H2 có nhiều chế độ trong hệ sinh thái chung. **H2 nhúng được Nexus cấu hình để lưu bền vững** khác với database in-memory chỉ sống theo vòng đời tiến trình.

Điều gì xảy ra khi xóa container Nexus phụ thuộc nơi chứa dữ liệu:

| Cấu hình dữ liệu | Tác động khi xóa/tạo lại container |
| --- | --- |
| File H2 và blob store nằm trong **persistent volume/storage** đúng cách | Có thể tiếp tục sử dụng khi container mới gắn đúng dữ liệu và phiên bản tương thích |
| Dữ liệu nằm trên writable layer tạm của container | Có nguy cơ mất metadata và artifact khi container bị xóa |
| Volume mới/rỗng được gắn nhầm | Nexus có thể khởi tạo như hệ thống mới dù volume cũ vẫn còn |
| File H2 bị sửa/copy thủ công khi Nexus đang hoạt động | Có nguy cơ thiếu nhất quán, corruption hoặc không được hỗ trợ |

Ví dụ Docker có thể mount `/nexus-data` ra named volume. **Không suy ra đường dẫn cụ thể của file database H2 chỉ từ tên /nexus-data:** bố cục file và cơ chế lưu trữ phụ thuộc bản Nexus; không tự sửa, di chuyển hoặc khóa/xóa file DB bên trong.

## 4. PostgreSQL bên ngoài hoạt động như thế nào?

**PostgreSQL bên ngoài** là dịch vụ database độc lập với tiến trình Nexus. Nexus sử dụng kết nối database qua driver/giao thức đã được bản phát hành hỗ trợ. PostgreSQL có thể chạy trên VM riêng, dịch vụ managed database hoặc container/service riêng; chữ **bên ngoài** nói về **ranh giới tiến trình/vòng đời**, không nhất thiết bắt buộc khác máy vật lý.

```mermaid
flowchart LR
    C["Clients / CI/CD"] --> NX["Nexus app service"]
    NX -->|Kết nối DB được cấu hình| PG["PostgreSQL service"]
    NX --> BS[("Blob store")]
    PG --> PD[("PostgreSQL persistent data / backup")]
    OPS["DB operations"] --> PG
    OPS --> PD
```

### 4.1. Lợi thế kiến trúc và vận hành

- **Tách vòng đời:** Có thể quản lý bản vá, cấu hình, tài nguyên, log, backup và recovery của DB riêng theo các đường nâng cấp được hỗ trợ.
- **Công cụ vận hành trưởng thành:** Hệ sinh thái PostgreSQL hỗ trợ giám sát connection, transaction, disk, replication, backup/PITR trong điều kiện được thiết kế đúng.
- **Tách tài nguyên:** Có thể cấp CPU, RAM và storage riêng cho DB, giảm cạnh tranh tài nguyên trực tiếp trên node Nexus.
- **Phù hợp các kiến trúc đòi hỏi database service độc lập:** Trong phiên bản/edition Nexus hỗ trợ, PostgreSQL có thể là thành phần cần thiết cho một số topology production hoặc HA.

### 4.2. Đổi lại: thêm trách nhiệm vận hành

- **Phụ thuộc mạng và DNS:** Latency, packet loss, firewall, TLS, connection pool hoặc failover PostgreSQL có thể ảnh hưởng request của Nexus.
- **Phải quản trị DB riêng:** Version được hỗ trợ, schema/migration, ổ đĩa, WAL, backup, giám sát, vacuum, quyền database và lifecycle.
- **Ranh giới bảo mật bổ sung:** Cần service account có đặc quyền vừa đủ, secret manager, TLS nếu triển khai yêu cầu, hạn chế network path tới DB.
- **Phối hợp backup phức tạp hơn:** Database và blob store có thể ở hai nền tảng lưu trữ khác nhau; phải có quy trình bảo đảm điểm khôi phục nhất quán.

**Quan trọng:** Có PostgreSQL, replication hoặc managed database **không tự động biến Nexus thành HA**. Tính sẵn sàng cao của ứng dụng phụ thuộc kiến trúc Nexus, edition/license, các node ứng dụng, blob store và database được Sonatype hỗ trợ. Không khởi chạy nhiều Nexus độc lập cùng trỏ tới một PostgreSQL và blob store nếu topology đó chưa được xác nhận là được hỗ trợ.

## 5. Bảng so sánh H2 và PostgreSQL

| Tiêu chí | H2 nhúng | PostgreSQL bên ngoài |
| --- | --- | --- |
| Vị trí engine | Trong tiến trình/JVM Nexus | Dịch vụ DB riêng, kết nối qua mạng |
| Nơi lưu metadata | File database bền vững do Nexus quản lý | PostgreSQL database trên storage của DB service |
| Nơi lưu byte artifact | Blob store do Nexus cấu hình | Vẫn là blob store do Nexus cấu hình |
| Thành phần vận hành | Ít thành phần, dễ bắt đầu | Phải vận hành thêm PostgreSQL và kết nối |
| Phụ thuộc mạng tới DB | Không có chặng mạng DB riêng | Có, kể cả khi DB cùng host qua service endpoint |
| Cô lập tài nguyên | Chia sẻ tài nguyên với Nexus | Có thể cấp tài nguyên riêng cho DB |
| Backup metadata | Theo cách backup H2/Nexus được hỗ trợ; chú ý trạng thái ghi | Theo quy trình backup PostgreSQL được hỗ trợ, phối hợp với Nexus/blob |
| Restore | Khôi phục dữ liệu Nexus/H2 cùng blob tương thích | Khôi phục PostgreSQL và blob tại điểm nhất quán |
| Giám sát | JVM/ứng dụng, filesystem, lỗi database/storage | Thêm availability, connection, query, disk, WAL, replication/backup |
| Thay đổi schema | Do Nexus quản lý khi nâng cấp theo đường hỗ trợ | Vẫn do Nexus quản lý khi nâng cấp; DB admin không tự sửa schema |
| Mô hình mở rộng | Thường gắn với triển khai Nexus một tiến trình; giới hạn theo bản/edition | Mở đường cho một số topology production được hỗ trợ, nhưng không đủ để bảo đảm HA |
| Phụ thuộc phiên bản/license | Phải xác minh H2 được hỗ trợ | Phải xác minh PostgreSQL version, entitlement và cấu hình được hỗ trợ |

### Không nên chọn chỉ bằng một chỉ số

“PostgreSQL luôn nhanh hơn H2” hoặc “H2 luôn phù hợp mọi tải nhỏ” đều quá đơn giản. Hiệu năng phụ thuộc số lượng request, component/asset, read/write, độ trễ storage, cache, kích thước JVM, cấu hình DB, mạng và tác vụ nền. Nếu cần đưa ra quyết định production, hãy kiểm thử với **workload gần thực tế**, bao gồm resolve dependency, publish artifact, tìm kiếm và maintenance.

Một Nexus lưu rất nhiều blob lớn nhưng ít metadata update có thể có bottleneck khác với Nexus lưu hàng triệu asset nhỏ. Vì vậy, **dung lượng blob store** và **số lượng/hoạt động metadata** cần được giám sát thành hai khía cạnh riêng.

## 6. Luồng dữ liệu thực tế với Maven, npm và Docker

### 6.1. Publish Maven hosted artifact

Giả sử CI publish:

```text
Repository: maven-releases
Component: com.example:checkout-api:2.4.0
Assets: checkout-api-2.4.0.jar, checkout-api-2.4.0.pom
```

Ở mức logic, Nexus:

1. Nhận yêu cầu publish qua endpoint Maven hosted sau khi kiểm tra quyền.
2. Quản lý nội dung byte của asset trong blob store.
3. Ghi/đối soát metadata về repository, component, asset và tham chiếu lưu trữ trong database đã cấu hình.
4. Phục vụ các request tải hoặc tra cứu sau này dựa trên metadata và blob.

H2 và PostgreSQL **thay đổi nơi thực thi các thao tác database**, không đổi nguyên tắc: người dùng vẫn publish/download qua Nexus repository endpoint. Pipeline không cần biết file H2 hoặc hostname PostgreSQL để tải JAR.

### 6.2. npm proxy và group repository

Một developer chạy `npm ci` thông qua `npm-group`. Group có thể kết hợp npm hosted và npm proxy. Khi proxy cần tải package từ upstream, Nexus có thể cache package/metadata để phục vụ những lần sau.

Metadata database giúp hệ thống quản lý các đối tượng của proxy; byte package cache nằm ở blob store. Nếu PostgreSQL tạm thời không truy cập được, **gói đã có trong blob store cũng không đảm bảo sẽ được phục vụ**, vì ứng dụng còn cần metadata và trạng thái hoạt động bình thường.

### 6.3. Docker/OCI registry

Docker image có manifest, tag và layer/content blob theo mô hình registry. Nexus quản lý các đối tượng và liên kết theo format Docker/OCI trong phiên bản triển khai. Nội dung layer/manifest được lưu qua cơ chế blob store; metadata và trạng thái liên quan do ứng dụng quản lý qua DB.

Nếu đổi từ H2 sang PostgreSQL theo **quy trình migration được hỗ trợ**, client Docker vẫn dùng registry endpoint của Nexus. Việc đó không tự cấp quyền push/pull mới, không tự đổi image digest, và cũng không có nghĩa registry đã trở thành một PostgreSQL blob store.

## 7. Lựa chọn theo nhu cầu triển khai

| Môi trường/nhiệm vụ | Hướng đánh giá ban đầu | Điều kiện phải xác minh |
| --- | --- | --- |
| Lab cá nhân, học hosted/proxy/group, dữ liệu dễ tạo lại | H2 nhúng nếu bản Nexus hỗ trợ | Persistent volume, backup tối thiểu, tài nguyên host |
| Nexus một node phục vụ nhóm nhỏ | H2 hoặc PostgreSQL tùy nhu cầu vận hành và hỗ trợ | Tải thật, yêu cầu phục hồi, quyền/cleanup, backup test |
| Tổ chức đã chuẩn hóa PostgreSQL/managed DB | Đánh giá PostgreSQL bên ngoài | Version hỗ trợ, latency, TLS/network, chi phí, chủ sở hữu vận hành DB |
| Cần phân tách DB khỏi ứng dụng | Đánh giá PostgreSQL | Quyền DB, kết nối, backup phối hợp với blob store |
| Yêu cầu HA, failover, nhiều node Nexus | Bắt đầu từ kiến trúc HA **được Sonatype hỗ trợ** | Edition/license, DB topology, shared storage, load balancer, migration, test failover |
| Chuyển từ bản Nexus cũ sang bản mới | Kiểm tra đường nâng cấp và migration của bản nguồn | DB hiện tại có thể là OrientDB/H2/PostgreSQL; không chọn backend bằng cách sửa một biến |

Ví dụ một nhóm đang vận hành Nexus dưới Docker Compose với local named volume:

- **Phương án H2:** Nexus container dùng persistent volume cho vùng dữ liệu và blob store. Ít dịch vụ, nhưng cần quy trình sao lưu/khôi phục được Nexus hỗ trợ.
- **Phương án PostgreSQL:** Nexus container kết nối tới PostgreSQL chạy độc lập, và blob store vẫn được cấu hình riêng. Hệ thống cần giám sát cả ứng dụng, database, mạng và blob store.

Trường hợp PostgreSQL service chạy ngay trên cùng VM với Nexus vẫn là **PostgreSQL bên ngoài tiến trình Nexus**, nhưng không loại bỏ failure domain cấp VM. Một thiết kế production cần phân biệt tách tiến trình, tách host, replicated DB và HA của toàn dịch vụ.

## 8. Xác định database hiện tại mà không tác động dữ liệu

Trước khi backup, nâng cấp hoặc migration, bước đầu là **xác nhận cấu hình đang chạy**, không suy đoán backend từ tên image, container hay việc có file trên đĩa.

### 8.1. Từ giao diện/log và cấu hình được hỗ trợ

Người có quyền quản trị có thể:

1. Ghi nhận phiên bản/edition Nexus và đường cài đặt (container, VM, Kubernetes, v.v.).
2. Kiểm tra tài liệu/cấu hình database được bản triển khai đó hỗ trợ.
3. Xem log khởi động, trạng thái database/health và tài liệu cấu hình được chính Nexus công bố.
4. Kiểm tra mục mount volume để biết vùng dữ liệu bền vững thực tế.
5. Với PostgreSQL, kiểm tra kết nối tới DB service được duyệt bằng công cụ chỉ đọc, không in credential.

**Không kết luận:** “Có PostgreSQL port 5432 trên cùng mạng tức Nexus đang dùng PostgreSQL”. DB đó có thể thuộc ứng dụng khác. Cũng không nên dò file H2 rồi sửa, đổi tên hoặc xóa để xem Nexus phản ứng ra sao.

### 8.2. Kiểm tra mount container

Nếu Nexus chạy bằng Docker và container tên `nexus3`, có thể kiểm tra thông tin mount:

```bash
docker inspect nexus3 \
  --format '{{range .Mounts}}{{println .Type .Name .Source .Destination}}{{end}}'
```

Lệnh chỉ đọc metadata Docker. Nó cho biết persistent volume/bind mount, **không đủ xác nhận đang dùng H2 hay PostgreSQL**. Named volume cho `/nexus-data` vẫn quan trọng trong trường hợp PostgreSQL bởi Nexus còn cần dữ liệu và cấu hình cục bộ/blob store tùy thiết kế.

### 8.3. Kiểm tra PostgreSQL network/readiness

Nếu vận hành PostgreSQL bên ngoài và đã có quyền kiểm tra, ví dụ:

```bash
pg_isready -h pg.example.internal -p 5432 -d nexus -U nexus_app
```

Đây là một **kiểm tra chấp nhận kết nối cơ bản của PostgreSQL**, không xác nhận Nexus đã xác thực được, database có schema phù hợp, storage đủ dung lượng hay ứng dụng đã sẵn sàng. Thay endpoint, tên DB/user theo hệ thống thật. Cần kiểm tra log Nexus, kết nối thực, health và tác vụ đọc/publish có kiểm soát để xác nhận end-to-end.

Không đưa mật khẩu lên command line hoặc commit file cấu hình có secret. Dùng secret manager/cơ chế cấp credential phù hợp với triển khai.

## 9. Sao lưu và khôi phục: điểm khác biệt quan trọng nhất

Database và blob store cần khôi phục cùng nhau về **một trạng thái logic nhất quán**. Nếu backup hai bên ở thời điểm lệch nhau khi đang có ghi dữ liệu, các asset/component hoặc blob reference có thể không còn khớp.

```mermaid
flowchart TD
    R["Xác định Nexus version / edition / backend"] --> M["Chọn chế độ maintenance và phương pháp backup được hỗ trợ"]
    M --> DB["Sao lưu metadata DB nhất quán"]
    M --> BS["Sao lưu blob store nhất quán"]
    DB --> V["Đảm bảo cùng mốc khôi phục logic"]
    BS --> V
    V --> T["Thử restore tại môi trường biệt lập"]
    T --> A["Xác minh UI/API, component, asset, checksum"]
```

### 9.1. Với H2 nhúng

- Cần cơ chế backup file database **có tính nhất quán với transaction** và trạng thái ứng dụng; cách làm cụ thể do phiên bản Nexus hỗ trợ quyết định.
- **Không dùng thao tác sao chép tùy ý file H2 đang được Nexus ghi** rồi xem là bản backup đã kiểm chứng.
- Bao gồm blob store, metadata/cấu hình Nexus và những tài nguyên phụ trợ cần thiết; dữ liệu trong `/nexus-data` có thể chứa nhiều hơn chỉ database.
- Với bài thực hành nhỏ, dừng Nexus có trật tự và chụp snapshot/copy theo hướng dẫn hỗ trợ có thể đơn giản hóa tính nhất quán, nhưng vẫn phải kiểm tra yêu cầu cụ thể của version/storage.
- Thử restore bằng bản sao riêng, đối chiếu artifact và checksum, không trỏ môi trường thử vào dữ liệu production đang hoạt động.

### 9.2. Với PostgreSQL bên ngoài

- Dùng phương pháp backup phù hợp PostgreSQL (logical backup, physical backup/snapshot, PITR tùy RPO/RTO và nền tảng), phối hợp với **blob store và trạng thái Nexus**.
- `pg_dump` có thể tạo logical backup database, nhưng **chỉ có dump PostgreSQL không thể khôi phục toàn bộ Nexus** nếu blob store đã mất.
- PostgreSQL WAL/replication giúp thiết kế khả năng phục hồi DB nhưng **không tự đảm bảo mốc dữ liệu tương ứng của blob store**.
- Tài khoản DB, certificate, secret/config và quy trình kết nối sau restore phải được giữ/khôi phục theo chính sách.
- Restore cần được kiểm thử với phiên bản Nexus được hỗ trợ cho schema database tại thời điểm snapshot.

### 9.3. RPO, RTO và tiêu chí thành công

| Thuật ngữ | Câu hỏi vận hành | Liên quan tới |
| --- | --- | --- |
| **RPO** (Recovery Point Objective) | Chấp nhận mất tối đa bao nhiêu dữ liệu sau sự cố? | Lịch và độ nhất quán backup DB + blob |
| **RTO** (Recovery Time Objective) | Dịch vụ cần khôi phục trong bao lâu? | Dung lượng artifact, thời gian restore, khởi động Nexus, DNS/network |
| **Restore verification** | Khôi phục xong có tải được đúng artifact không? | API, quyền truy cập, component/asset, checksum, pipeline thử nghiệm |
| **Disaster recovery scope** | Mất host Nexus, DB, blob storage hoặc cả site thì sao? | Vị trí backup, secret, cấu hình và hạ tầng độc lập |

Một backup có tên file và timestamp đẹp nhưng chưa từng restore thành công chưa đủ chứng minh khả năng phục hồi hệ thống.

## 10. Chuyển đổi H2 ↔ PostgreSQL và nâng cấp Nexus

**Thay URL database không phải là migration.** Nếu Nexus đã có metadata trong H2, cấu hình trỏ sang PostgreSQL trống không tự động chuyển user, repository, component, asset hoặc quan hệ blob. Điều tương tự đúng ở chiều ngược lại, và không phải mọi hướng chuyển đều được Sonatype hỗ trợ.

Đặc biệt, các cài đặt Nexus Repository 3 cũ có thể xuất phát từ **OrientDB**, trong khi các bản khác sử dụng H2 hoặc PostgreSQL. Đường migration giữa database và các giới hạn edition/version có thể khác nhau; không lấy hướng dẫn cho OrientDB áp dụng máy móc vào H2.

### 10.1. Quy trình chuẩn bị migration

1. **Kiểm kê:** Ghi phiên bản/edition Nexus, database đang chạy, blob stores, repository formats, plugins, số component/asset, size, và các thao tác CI/CD phụ thuộc.
2. **Xác minh đường nâng cấp:** Đối chiếu tài liệu chính thức cho **đúng source version, target version, edition và database backend**. Kiểm tra yêu cầu version PostgreSQL nếu đích là PostgreSQL.
3. **Lập kế hoạch downtime và rollback:** Quy định cửa sổ bảo trì, hạn chế ghi, RPO/RTO và phương án phục hồi từ backup trước thay đổi.
4. **Backup đầy đủ, nhất quán:** Bao gồm metadata/database, blob store và cấu hình/secret cần thiết. Thử restore trước khi migration.
5. **Thử trên môi trường cô lập:** Dùng bản sao dữ liệu đã được xử lý bảo mật, chạy công cụ/đường migration **được Sonatype hỗ trợ** theo hướng dẫn và kiểm tra số liệu.
6. **Thực hiện production có giám sát:** Dừng/gating ghi từ CI phù hợp, chạy thao tác theo tài liệu chính thức, theo dõi log và lỗi, tránh chạy song song hai Nexus ghi vào cùng một dữ liệu.
7. **Xác minh sau chuyển đổi:** Xem đủ repository, quyền, user, component/asset, checksum, download Maven/npm/Docker và chức năng publish thử có kiểm soát.

### 10.2. Những thao tác cần tránh

- Không tự copy file DB H2 vào thư mục PostgreSQL rồi kỳ vọng PostgreSQL đọc được.
- Không sửa trực tiếp bảng/schema SQL hoặc blob reference để “chuyển backend” khi không có thủ tục hỗ trợ.
- Không chạy hai Nexus khác phiên bản cùng ghi vào một database/blob store vì tưởng như vậy sẽ đồng bộ dữ liệu.
- Không tự động downgrade Nexus về image cũ trên database đã được migrate schema khi chưa có đường downgrade được hỗ trợ.
- Không xóa data volume cũ trước khi chứng minh bản mới phục vụ đầy đủ và backup có thể khôi phục.

**Rollback đúng** thường phải tính đến việc khôi phục **cùng bộ database + blob store từ trước khi thay đổi**, bởi bản Nexus mới có thể đã thay đổi schema và dữ liệu khi khởi động.

## 11. Bảo mật và quan sát vận hành

### 11.1. H2 nhúng

- Giới hạn quyền hệ điều hành trên vùng dữ liệu Nexus; tránh chia sẻ volume với container hoặc tiến trình lạ.
- Theo dõi filesystem capacity, I/O latency, log ứng dụng, lỗi database/storage và khả năng khởi động lại sau bảo trì.
- Không mở file database bằng công cụ khác trong khi Nexus đang vận hành trừ khi quy trình do sản phẩm hỗ trợ cho phép.
- Bảo vệ bản sao lưu vì metadata có thể chứa cấu hình và thông tin nhạy cảm.

### 11.2. PostgreSQL bên ngoài

- Dùng **database và role chuyên dụng cho Nexus**, chỉ với quyền được tài liệu phiên bản yêu cầu; không dùng superuser cho vận hành thường nhật nếu không bắt buộc.
- Giới hạn mạng tới DB, cấu hình TLS/CA và secrets phù hợp, không log password hoặc connection string đầy đủ.
- Theo dõi CPU/RAM, I/O, free disk, WAL, transaction, active/idle connections, max connections, query latency và trạng thái backup/replication nếu có.
- Kiểm tra tham số connection pool, timeout và yêu cầu connection count của phiên bản Nexus để tránh cạn kết nối trong giờ cao điểm.
- Lập lịch maintenance và nâng cấp PostgreSQL theo matrix version được Nexus hỗ trợ; không nâng major version DB theo lịch chung mà bỏ qua tương thích ứng dụng.

### 11.3. Giám sát hoạt động Nexus từ góc nhìn người dùng

Các tín hiệu cần đo cùng nhau: thời gian trả lời API, khả năng tải asset, lỗi Maven resolve, npm install, Docker pull/push, thời gian publish, số 5xx, log Nexus, dung lượng blob và log database. DB “up” chỉ là một phần; Nexus có thể không phục vụ artifact nếu blob store lỗi, repository offline hoặc permission không đúng.

## 12. Chẩn đoán sự cố theo tầng

| Triệu chứng | Tầng có thể liên quan | Hướng kiểm tra phù hợp |
| --- | --- | --- |
| Nexus H2 không khởi động sau restart container | Persistent volume, quyền file, đầy đĩa, DB integrity, tương thích version | Xem log Nexus, mount đúng data volume, storage metrics, backup; không xóa file DB |
| Nexus PostgreSQL báo connection refused/timeout | Network, DNS, firewall, PostgreSQL listener/service | Kiểm tra endpoint, `pg_isready`, port, chính sách mạng, log hai phía |
| PostgreSQL trả lỗi authentication/TLS | Credential, role, certificate, `pg_hba.conf`/network auth | Đối chiếu secrets và chính sách SSL/TLS, quyền role, cert chain mà không in secret |
| Connection pool cạn, request chậm | PostgreSQL max connections, pool, transaction, tải tăng | Xem metrics DB và Nexus, tuning theo tài liệu, đánh giá workload |
| Metadata còn nhưng download artifact thất bại | Blob store, blob reference, checksum hoặc quyền | Kiểm tra log Nexus, trạng thái blob store và download URL; không sửa metadata thủ công |
| Nexus chạy nhưng không thấy repository cũ | Trỏ nhầm DB hoặc nhầm volume/storage; tài khoản không đủ quyền | Xác minh cấu hình backend, đúng database, đúng data mount và người dùng |
| CI gặp 401/403 sau chuyển DB | Users/roles/realm, quyền repo, cấu hình proxy/auth | So sánh metadata bảo mật và identity provider, không kết luận do PostgreSQL |
| Đĩa đầy dù đã xóa nhiều snapshot | Blob store cleanup/compact hoặc DB/WAL growth | Phân biệt dung lượng database, WAL và blob; theo dõi maintenance theo phiên bản |
| Chạy nhiều Nexus cùng H2 bị lỗi khóa file | Nhiều tiến trình dùng chung embedded DB | Dừng cấu hình không hỗ trợ; chọn topology được Sonatype phê duyệt |
| Sau nâng cấp Nexus, bản cũ không đọc được DB | Schema migration/compatibility | Dừng thay đổi, kiểm tra supported downgrade; phục hồi bản sao trước nâng cấp nếu cần |

### Đường điều tra gợi ý

```mermaid
flowchart TD
    A["Maven/npm/Docker request lỗi"] --> B{"Nexus app có sẵn sàng?"}
    B -- Không --> C["Kiểm tra startup, JVM, config, database connection, storage"]
    B -- Có --> D{"Metadata và repository truy vấn được?"}
    D -- Không --> E["Kiểm tra DB backend, quyền, schema, log, repo online"]
    D -- Có --> F{"Asset tải được byte?"}
    F -- Không --> G["Kiểm tra blob store, path, auth, network, checksum"]
    F -- Có --> H["Kiểm tra client config, cache, CI pipeline và hành vi format"]
```

Dùng log và các API được Nexus hỗ trợ; không tác động trực tiếp vào tables hoặc blob để xử lý triệu chứng trước khi xác định nguyên nhân.

## 13. Bài tập tình huống

**Tình huống A:** Một nhóm chạy Nexus trong một container với named volume cho `/nexus-data`. Họ dùng H2 và vừa nâng cấp image. Khi container mới gắn volume rỗng, danh sách repository biến mất. H2 có tự xóa toàn bộ dữ liệu không?

**Đáp án:** Chưa thể kết luận. Container có thể được gắn nhầm volume. Kiểm tra Docker mounts, tên volume thật, trạng thái volume cũ và backup; không ghi dữ liệu mới lên vị trí cũ hoặc tự thao tác file DB khi chưa xác định.

**Tình huống B:** Một hệ thống đã dùng PostgreSQL. Nhóm quản trị chạy `pg_dump` hằng đêm nhưng không sao lưu blob store. Họ có thể khôi phục Nexus đầy đủ sau khi mất bucket artifact không?

**Đáp án:** Không. Dump database chỉ chứa metadata ở PostgreSQL; dữ liệu byte của artifact vẫn cần blob backup tương ứng và cấu hình/secret liên quan. Phải thử restore cả hai ở mốc nhất quán.

**Tình huống C:** Muốn vận hành hai pod Nexus, nhóm đề xuất mount cùng một file H2 qua NFS. Có đủ để thiết lập HA không?

**Đáp án:** Không. Chia sẻ file embedded DB giữa nhiều instance không tự tạo được kiến trúc HA được hỗ trợ và có nguy cơ tranh chấp/không nhất quán. Cần kiểm tra kiến trúc HA, edition, DB và blob storage chính thức hỗ trợ.

**Tình huống D:** Pipeline Maven tải được JAR từ blob store của hệ thống cũ, nhưng sau khi trỏ Nexus mới vào PostgreSQL trống, API không liệt kê component. Vì sao?

**Đáp án:** Metadata và quan hệ asset/blob trong DB chưa được migrate. Không thể thay URL DB để chuyển data. Phải phục hồi hoặc migration theo phương pháp Sonatype hỗ trợ, bảo đảm metadata và blob khớp nhau.

**Tình huống E:** PostgreSQL chạy trên cùng VM với Nexus và chỉ có một disk. Việc chọn PostgreSQL đã giúp loại bỏ rủi ro mất máy chủ chưa?

**Đáp án:** Chưa. Hai tiến trình tách nhau nhưng vẫn chung failure domain cấp VM/disk. Muốn cải thiện khả năng phục hồi phải thiết kế storage, backup, replication/failover và dịch vụ Nexus theo kiến trúc phù hợp.

**Tình huống F:** H2 hay PostgreSQL sẽ khiến Docker image layer tự động được lưu trong database?

**Đáp án:** Không. Trong mô hình lưu trữ Nexus, blob store giữ nội dung asset; database quản lý metadata, tham chiếu và trạng thái. Backend DB không thay thế blob store.

## 14. Checklist trước khi quyết định

- [ ] Xác định chính xác Nexus version/edition và database backend thực tế; đối chiếu matrix hỗ trợ.
- [ ] Phân biệt dung lượng metadata/database, WAL (nếu có) và dung lượng blob store.
- [ ] Đánh giá workload Maven, npm, Docker, số asset/component, throughput, latency, peak publish và hoạt động cleanup.
- [ ] Có mục tiêu RPO/RTO và quy trình backup **nhất quán DB + blob + cấu hình**.
- [ ] Đã thử restore biệt lập và xác minh tải được artifact bằng checksum/digest.
- [ ] Có nhân sự và công cụ vận hành PostgreSQL nếu chọn external DB.
- [ ] Đã thiết kế secrets, TLS/network, cấp quyền database tối thiểu và monitoring.
- [ ] Nếu muốn HA/nhiều node, xác minh kiến trúc và entitlement được Sonatype hỗ trợ, không suy từ khả năng PostgreSQL.
- [ ] Nếu chuyển backend, có đường migration chính thức, staging test, downtime và kế hoạch rollback dựa trên backup.

## 15. Tổng kết

**H2 nhúng** ưu tiên sự đơn giản vì database chạy cùng tiến trình Nexus; **PostgreSQL bên ngoài** tách hệ quản trị database ra một dịch vụ độc lập, tạo nhiều khả năng kiểm soát vận hành hơn nhưng tăng yêu cầu về mạng, bảo mật, backup và giám sát. Cả hai đều phục vụ **metadata** của Nexus; nội dung JAR, npm package và Docker image vẫn thuộc **blob store**.

Lựa chọn đúng là lựa chọn **được phiên bản/edition hỗ trợ**, đáp ứng workload và mục tiêu phục hồi, với kế hoạch quản trị database, blob store và migration nhất quán. Khi đã hiểu ranh giới này, bạn có thể vận hành hosted/proxy/group repository và tích hợp CI/CD mà không nhầm lẫn giữa lỗi metadata database, lỗi storage artifact và lỗi quyền truy cập.

