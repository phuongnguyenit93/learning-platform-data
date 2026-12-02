# Tạo Maven hosted dành cho snapshot

## 1. Mục tiêu và bối cảnh

Trong quy trình DevOps, Maven tạo artifact như JAR, POM hoặc WAR từ mã nguồn. **Sonatype Nexus Repository** tiếp nhận, lưu trữ và phân phối những artifact này để các nhóm phát triển, pipeline CI/CD và môi trường thử nghiệm sử dụng lại. Nexus có ba kiểu repository thường gặp: **hosted** để lưu artifact do tổ chức xuất bản; **proxy** để lấy và cache dependency từ upstream; **group** để cung cấp một endpoint đọc hợp nhất từ nhiều repository thành viên.

Bài học thuộc chương **Kho Maven** tập trung vào việc tạo **Maven 2 hosted repository dành riêng cho snapshot**. Sau bài, bạn có thể cấu hình kho trên Nexus, tích hợp Maven Deploy Plugin, giới hạn quyền upload, xác minh một bản snapshot và thiết lập nguyên tắc lưu giữ.

Một tình huống xuyên suốt: nhóm phát triển dịch vụ Java <code>catalog-api</code> đang chuẩn bị bản <code>1.8.1</code>. Mỗi lần CI chạy trên nhánh tích hợp, nhóm muốn xuất bản <code>com.example:catalog-api:1.8.1-SNAPSHOT</code> để các dịch vụ khác kiểm thử trước khi chốt bản phát hành.

> **Maven snapshot** thể hiện phiên bản đang phát triển và có thể thay đổi theo các lần build. **Maven release** là phiên bản đã chốt, thường cần được bảo vệ khỏi ghi đè. Vì hai loại có vòng đời khác nhau, nên dùng hosted repository tách biệt cho snapshot và release.

## 2. Snapshot là gì và tại sao cần kho riêng?

Trong Maven, phần đuôi <code>-SNAPSHOT</code> của <code>version</code> xác định một phiên bản phát triển. Ví dụ:

| Tọa độ Maven | Phân loại | Ý nghĩa |
|---|---|---|
| <code>com.example:catalog-api:1.8.1-SNAPSHOT</code> | Snapshot | Nội dung có thể thay đổi khi pipeline xuất bản bản build mới |
| <code>com.example:catalog-api:1.8.1</code> | Release | Phiên bản đã chốt; nên lưu giữ ổn định và không redeploy |
| <code>com.example:catalog-api:1.9.0-SNAPSHOT</code> | Snapshot | Đường phát triển cho phiên bản kế tiếp |

Maven thường xuất bản **unique snapshot**: tên logic vẫn là <code>1.8.1-SNAPSHOT</code>, trong khi file được upload có phiên bản mang timestamp và số thứ tự build, ví dụ:

~~~text
com/example/catalog-api/1.8.1-SNAPSHOT/
  catalog-api-1.8.1-20261130.021500-4.jar
  catalog-api-1.8.1-20261130.021500-4.pom
  maven-metadata.xml
~~~

Tên timestamp chỉ là **minh họa**, không phải giá trị có thật được tạo bởi CI. Maven dùng nội dung <code>maven-metadata.xml</code> để phân giải phiên bản snapshot hiện hành. Khi triển khai lặp lại, snapshot mới thường có một timestamp/build number mới và metadata được cập nhật.

Hệ quả quan trọng:

- Cùng dependency coordinate <code>1.8.1-SNAPSHOT</code> ở hai thời điểm có thể dẫn đến **hai binary khác nhau**.
- Một developer có thể thấy nội dung cũ do Maven local cache hoặc chính sách cập nhật metadata.
- Artifact đã dùng cho kiểm thử cần được truy vết bằng **commit, CI run, timestamped version và checksum**.
- Snapshot phù hợp với phát triển/tích hợp liên tục; bản production ổn định nên dùng release đã phê duyệt hoặc tham chiếu nội dung bất biến theo chính sách.

## 3. Kiến trúc truy cập Maven trong Nexus

~~~mermaid
flowchart LR
    G["Git commit / CI"] --> M["Maven: clean deploy"]
    M --> H["Nexus: maven-snapshots (hosted)"]
    H --> D["Nexus database: metadata"]
    H --> B["Nexus blob store: JAR, POM, asset"]
    H --> Q["Nexus: maven-development (group)"]
    R["Nexus: maven-releases (hosted)"] --> Q
    P["Nexus: maven-central (proxy)"] --> Q
    Q --> C["Maven client: resolve dependency"]
~~~

Sơ đồ phân biệt **đường ghi** và **đường đọc**:

1. **Publish:** CI gọi Maven <code>deploy</code> để upload snapshot trực tiếp vào **hosted** <code>maven-snapshots</code>.
2. **Consume:** Developer hoặc pipeline khác đọc dependency từ hosted hoặc một Maven **group** đã đưa hosted snapshot vào danh sách thành viên.
3. **Resolve upstream:** Maven Central được truy cập qua repository **proxy** khi cần tải dependency công khai; bản snapshot nội bộ vẫn do hosted của tổ chức quản lý.

Tên <code>maven-snapshots</code>, <code>maven-releases</code> và <code>maven-development</code> là ví dụ. Cấu hình thật có thể khác. Một group repository chủ yếu là endpoint **đọc**; khi publish Maven phải hướng về hosted có quyền ghi. Không cấu hình <code>distributionManagement</code> trỏ tới group thông thường.

## 4. Chuẩn bị trước khi tạo repository

Trước khi chỉnh Nexus, xác nhận:

1. **Phiên bản và edition:** Instance Nexus Repository 3 đang chạy, quyền quản trị phù hợp và hỗ trợ định dạng Maven 2. Tên menu có thể thay đổi theo phiên bản.
2. **Phân loại dữ liệu:** Artifact snapshot là nội bộ, có thể chứa tính năng chưa công bố. Xác định ai được đọc và ai được upload.
3. **Blob store:** Chọn backend bền vững được hỗ trợ và còn đủ dung lượng. Database giữ metadata, blob store giữ payload; cả hai phải có kế hoạch backup.
4. **Mạng:** Chuẩn bị URL HTTPS mà Maven/CI truy cập được, ví dụ <code>https://nexus.example.internal</code>, với chứng chỉ TLS hợp lệ.
5. **Phiên bản tách biệt:** Có hoặc dự kiến có hosted cho release; không dùng snapshot hosted để tiếp nhận các bản <code>1.8.1</code> không có hậu tố snapshot.
6. **Danh tính CI:** Chuẩn bị service account hoặc token có quyền tối thiểu. Không dùng tài khoản quản trị để chạy Maven deploy thường xuyên.

Chọn một quy ước tên ổn định, ví dụ <code>maven-snapshots</code>. Tên này xuất hiện trong repository URL; khi đổi tên có thể phải sửa POM, CI, Maven settings và các group tham chiếu.

## 5. Tạo Maven 2 hosted repository qua giao diện Nexus

Đăng nhập Nexus bằng tài khoản được cấp quyền quản trị repository. Trong Nexus Repository 3, đường thao tác thường là:

**Administration → Repositories → Create repository → maven2 (hosted)**.

Các trường quan trọng và giá trị gợi ý:

| Trường | Giá trị ví dụ | Vì sao chọn |
|---|---|---|
| **Name** | <code>maven-snapshots</code> | Endpoint riêng, dễ phân biệt với release và proxy |
| **Online** | Bật | Cho phép repository phục vụ request sau khi cấu hình xong |
| **Storage / Blob store** | Blob store bền vững đã chuẩn bị | Lưu JAR/POM và asset thuộc kho này |
| **Strict Content Type Validation** | Bật khi phù hợp định dạng và policy | Giảm nguy cơ upload tệp sai kiểu; kiểm tra thêm trường hợp artifact đặc thù |
| **Maven 2 / Version policy** | **Snapshot** | Chỉ chấp nhận phiên bản snapshot phù hợp chính sách định dạng |
| **Maven 2 / Layout policy** | **Strict** | Tuân theo cấu trúc đường dẫn Maven chuẩn |
| **Hosted / Deployment policy** | **Allow redeploy** | Phù hợp việc snapshot/metadata được xuất bản và cập nhật nhiều lần |

Sau khi kiểm tra các giá trị, chọn **Create repository** hoặc thao tác lưu tương ứng. Trong danh sách repository, xác nhận <code>maven-snapshots</code> có **Format = maven2**, **Type = hosted**, trạng thái **Online** và liên kết đến blob store đúng kế hoạch.

**Chú ý Version policy:** <code>Snapshot</code> là thuộc tính quyết định đây là kho snapshot. <code>Mixed</code> thường chấp nhận nhiều loại phiên bản và không đáp ứng yêu cầu tách snapshot/release của bài này. <code>Release</code> dành cho artifact không mang hậu tố snapshot.

**Chú ý Deployment policy:** Trong vòng đời snapshot, metadata có thể được cập nhật khi publish một snapshot mới. Chọn <code>Allow redeploy</code> cho kho snapshot để tránh vô tình chặn workflow Maven hợp lệ. Tuy nhiên, quyền write phải rất hạn chế; chính sách cho phép redeploy không đồng nghĩa mọi user đều có thể ghi.

### Vì sao ưu tiên Strict layout?

Maven dùng cấu trúc chuẩn theo <code>groupId/artifactId/version</code>. Với ví dụ:

~~~text
groupId:    com.example
artifactId: catalog-api
version:    1.8.1-SNAPSHOT

Đường dẫn logic:
com/example/catalog-api/1.8.1-SNAPSHOT/
~~~

Layout <code>Strict</code> giúp sớm phát hiện upload đặt sai đường dẫn hoặc cấu trúc package. <code>Permissive</code> có thể phù hợp một số hệ thống kế thừa, nhưng không nên chọn chỉ để bỏ qua lỗi tích hợp của Maven client.

## 6. Cấp quyền đọc và ghi tối thiểu

Tạo role cho CI publish và role cho developer/consumer. Nexus sử dụng RBAC, với các privilege liên quan <code>repository-view</code> cho định dạng Maven. Ví dụ tên privilege được tạo theo mẫu:

~~~text
nx-repository-view-maven2-maven-snapshots-read
nx-repository-view-maven2-maven-snapshots-browse
nx-repository-view-maven2-maven-snapshots-add
nx-repository-view-maven2-maven-snapshots-edit
nx-repository-view-maven2-maven-snapshots-delete
~~~

Tên chính xác cần xác nhận trong giao diện **Security → Privileges** ở instance đang vận hành.

| Vai trò | Quyền gợi ý | Không nên cấp |
|---|---|---|
| **CI publisher** | <code>read</code>, <code>add</code>, <code>edit</code> trên đúng <code>maven-snapshots</code>; <code>browse</code> khi workflow cần | Quản trị Nexus, xóa tùy ý, ghi sang hosted release không liên quan |
| **Developer/CI consumer** | <code>read</code>; thêm <code>browse</code> nếu cần tìm asset/UI | <code>add</code>, <code>edit</code>, <code>delete</code> |
| **Cleanup operator** | Quyền theo tác vụ/quy trình bảo trì đã duyệt | Quyền quản trị rộng nếu chỉ cần đọc |
| **Anonymous** | Thường **không** có quyền đọc snapshot nội bộ | Mọi quyền ghi/xóa; wildcard truy cập tất cả repository |

Vì publish snapshot mới có thể cập nhật <code>maven-metadata.xml</code>, service account cần quyền **thêm asset mới** và **cập nhật nội dung/metadata phù hợp**; thiếu <code>edit</code> có thể gây lỗi khi phiên bản snapshot được deploy lần tiếp theo. Xác minh quyền chính xác theo build và phiên bản sản phẩm, thay vì cấp <code>nx-admin</code> để chữa lỗi 403.

Để phân biệt các pipeline, nên tạo account riêng theo nhóm hoặc ứng dụng; lưu credential trong secret manager của CI và cấp qua môi trường chạy. Không ghi token vào POM, <code>settings.xml</code> được commit hoặc log.

## 7. Cấu hình dự án Maven để publish snapshot

Maven chọn repository đích qua <code>distributionManagement</code> trong <code>pom.xml</code>. Với project đang phát triển:

~~~xml
<!-- Trích đoạn đặt trong phần tử <project> của pom.xml -->
<groupId>com.example</groupId>
<artifactId>catalog-api</artifactId>
<version>1.8.1-SNAPSHOT</version>
<packaging>jar</packaging>

<distributionManagement>
  <repository>
    <id>nexus-releases</id>
    <url>https://nexus.example.internal/repository/maven-releases/</url>
  </repository>
  <snapshotRepository>
    <id>nexus-snapshots</id>
    <url>https://nexus.example.internal/repository/maven-snapshots/</url>
  </snapshotRepository>
</distributionManagement>
~~~

Đây là **đoạn POM minh họa**, phải được tích hợp vào một <code>pom.xml</code> hợp lệ có đủ model version và cấu trúc project; không sao chép chồng các trường đã tồn tại. Khi project version có hậu tố <code>-SNAPSHOT</code>, Maven chọn <code>snapshotRepository</code>. Khi build release, Maven chọn <code>repository</code>; service account publish snapshot có thể không được cấp quyền release.

Trường <code>id</code> là tên logic, phải khớp với <code>server.id</code> trong Maven settings. **URL** quyết định endpoint Nexus; không suy rằng <code>id</code> giống tên hosted là đủ để Maven tự tìm đúng URL.

### Khai báo tài khoản trong Maven settings

Maven dùng <code>settings.xml</code> để lấy thông tin xác thực cho repository đích. Một template có thể đặt ở thư mục cấu hình CI và sử dụng biến môi trường do secret store cung cấp:

~~~xml
<settings>
  <servers>
    <server>
      <id>nexus-snapshots</id>
      <username>${env.NEXUS_USERNAME}</username>
      <password>${env.NEXUS_PASSWORD}</password>
    </server>
  </servers>
</settings>
~~~

Các biến <code>NEXUS_USERNAME</code> và <code>NEXUS_PASSWORD</code> phải được CI cấp giá trị thật khi chạy. Maven hỗ trợ biểu thức môi trường trong settings; nên kiểm tra cách template được xử lý ở phiên bản Maven đang dùng. Một phương án khác là tạo <code>settings.xml</code> tạm từ secret manager ở runner và giới hạn quyền đọc file.

Lưu ý: đoạn <code>${env.NEXUS_PASSWORD}</code> chỉ là **placeholder**; không đặt mật khẩu thực trong Git. Nếu template được đưa vào script shell, phải bảo đảm cách tạo tệp không làm in nội dung secret ra stdout hoặc log.

Không dùng thông tin account CI trên máy cá nhân để chia sẻ quyền upload. Developer có thể chỉ cần quyền đọc, trong khi job phát hành snapshot có token riêng dễ thu hồi khi pipeline thay đổi.

## 8. Chạy Maven deploy và hiểu artifact được tạo ra

Trên workspace đã checkout đúng commit và có Maven/JDK phù hợp:

~~~bash
# settings-ci.xml là template chứa server.id nexus-snapshots.
# CI cần cấp NEXUS_USERNAME và NEXUS_PASSWORD từ secret store.
mvn -B -ntp --settings settings-ci.xml clean deploy
~~~

Lệnh Maven chạy các pha build và kiểm thử mặc định, tạo POM/JAR rồi thực hiện <code>deploy</code>. Tùy dự án, <code>mvn clean deploy</code> có thể chạy thêm plugin, test hoặc bước build khác. Nếu pipeline dùng profile hoặc skip test, cần ghi rõ điều kiện đó trong bằng chứng build; không suy rằng mọi lần <code>deploy</code> đều có mức kiểm thử giống nhau.

Kết quả publish hợp lệ có thể gồm:

~~~text
repository: maven-snapshots
coordinate: com.example:catalog-api:1.8.1-SNAPSHOT
CI build:   #482
source:     Git commit đã được ghi đầy đủ

Nexus asset:
  com/example/catalog-api/1.8.1-SNAPSHOT/
    catalog-api-1.8.1-<timestamp>-<build>.pom
    catalog-api-1.8.1-<timestamp>-<build>.jar
    maven-metadata.xml
~~~

Tên file tại Nexus phụ thuộc Maven Deploy Plugin, version và quy trình triển khai. Khi cần ghi nhận artifact chính xác đã được kiểm thử, lấy metadata thực tế sau upload và checksum của file, không tự tạo timestamp dựa trên đồng hồ CI.

### Mối liên hệ giữa version logic và unique snapshot

Ví dụ ở hai lần CI chạy:

| Lần build | Version khai báo trong POM | Một file thực tế có thể xuất hiện |
|---|---|---|
| CI #482 | <code>1.8.1-SNAPSHOT</code> | <code>catalog-api-1.8.1-20261130.021500-4.jar</code> |
| CI #483 | <code>1.8.1-SNAPSHOT</code> | <code>catalog-api-1.8.1-20261130.024200-5.jar</code> |

Hai tên trên chỉ minh họa quy tắc timestamp. Nếu CI #483 tạo binary khác nhưng vẫn cùng coordinate logic, dependency consumer có thể dùng bản mới sau lần cập nhật metadata. Do đó, **không dùng một snapshot coordinate đang thay đổi để bảo đảm tái lập byte của bản phát hành production**.

## 9. Cho phép developer và CI khác tải snapshot

Để Maven **đọc** snapshot, cần cấu hình repository có snapshots enabled. Một ví dụ trong phần <code>repositories</code> của consumer POM:

~~~xml
<repositories>
  <repository>
    <id>nexus-snapshot-consume</id>
    <url>https://nexus.example.internal/repository/maven-snapshots/</url>
    <releases>
      <enabled>false</enabled>
    </releases>
    <snapshots>
      <enabled>true</enabled>
      <updatePolicy>daily</updatePolicy>
    </snapshots>
  </repository>
</repositories>
~~~

Đoạn này dùng khi tổ chức cho phép khai báo repository trực tiếp trong project. Nhiều tổ chức tập trung chính sách tải dependency qua Maven <code>settings.xml</code> và một endpoint **group** (ví dụ <code>maven-development</code>). Khi dùng group, phải bảo đảm group chứa <code>maven-snapshots</code> và có cơ chế cho phép phân giải snapshot; tránh đưa snapshot nội bộ vào endpoint nhóm cung cấp cho bên ngoài.

Một consumer phụ thuộc vào snapshot có thể khai báo:

~~~xml
<dependency>
  <groupId>com.example</groupId>
  <artifactId>catalog-api</artifactId>
  <version>1.8.1-SNAPSHOT</version>
</dependency>
~~~

Theo mặc định, Maven có thể cache metadata và artifact snapshot theo chính sách cập nhật. Để **buộc kiểm tra cập nhật snapshot** trong phiên làm việc hiện tại:

~~~bash
mvn -B -ntp -U --settings settings-consumer.xml dependency:tree
~~~

Lệnh này giả định dự án consumer có dependency snapshot trong POM và có <code>settings-consumer.xml</code> phù hợp. Tùy local cache, cấu hình mirror và repository, Maven vẫn có thể trả từ cache cho nội dung đã phân giải. Muốn kiểm chứng end-to-end, nên chạy trong workspace/runner sạch hoặc dùng Maven local repository riêng, kết hợp kiểm tra log request trên Nexus.

**Không mặc định rằng cờ <code>-U</code> sửa được mọi lỗi:** nếu repository URL sai, thiếu quyền đọc hoặc metadata trong Nexus lỗi, phải tìm nguyên nhân gốc.

## 10. Kiểm thử sau khi tạo Maven snapshot hosted

Một kiểm thử có ý nghĩa phải bao gồm đường **publish** lẫn đường **consume**.

### Bước 1 — Kiểm tra cấu hình hosted

Trong UI Nexus, xác nhận:

- Repository <code>maven-snapshots</code> có format **maven2** và type **hosted**.
- **Version policy = Snapshot**, **Layout policy = Strict** và deployment policy phù hợp workflow.
- Repository ở trạng thái online, liên kết blob store đúng và còn đủ dung lượng.
- CI publisher có quyền add/edit cần thiết; consumer chỉ có quyền đọc.

### Bước 2 — Publish một phiên bản SNAPSHOT

Tạo project mẫu không chứa dữ liệu mật, khai báo version <code>0.1.0-SNAPSHOT</code>, cấu hình <code>snapshotRepository</code> và chạy Maven deploy bằng token thử nghiệm. Xác nhận log hiển thị upload lên hosted snapshot, không đi nhầm group hoặc release repo.

### Bước 3 — Kiểm tra asset thực tế

Trong **Browse** hoặc **Search** của Nexus, tìm component và asset tương ứng. Kiểm tra POM/JAR, đường dẫn, thời điểm publish và metadata snapshot. Có thể xem metadata qua endpoint đọc đã cấp quyền:

~~~text
https://nexus.example.internal/repository/maven-snapshots/
  com/example/catalog-api/1.8.1-SNAPSHOT/maven-metadata.xml
~~~

Hai dòng trên diễn giải một URL liên tục, không phải hai địa chỉ khác nhau. Khi chạy thực tế, nối thành một URL hợp lệ theo đúng groupId/artifactId/version.

Kiểm tra SHA-256 của artifact được tải về và so với byte artifact CI đã xuất bản. Nếu muốn so với checksum do Nexus cung cấp, cần xác nhận giá trị tham chiếu ứng với **đúng asset**. Chỉ thấy component trên UI chưa chứng minh payload trong blob store có thể tải thành công.

### Bước 4 — Resolve từ môi trường sạch

Dùng một project consumer có dependency snapshot, cấp account chỉ đọc và chọn repository/group đúng. Dùng local repository riêng để tránh kết quả thành công giả do cache:

~~~bash
mvn -B -ntp -U --settings settings-consumer.xml \
  -Dmaven.repo.local=/tmp/maven-snapshot-smoke-test \
  dependency:tree
~~~

Ở Windows hoặc CI runner khác, thay đường dẫn local repository bằng thư mục phù hợp hệ điều hành. Đối chiếu log resolve với hosted và timestamp/metadata được mong đợi.

### Bước 5 — Kiểm thử âm tính

Kiểm thử các tình huống **phải bị từ chối**:

1. Dùng anonymous hoặc account chỉ đọc thực hiện upload: không được thành công.
2. Dùng account CI của kho snapshot upload bản release như <code>0.1.0</code> không có <code>-SNAPSHOT</code>: version policy phải từ chối.
3. Dùng account publish snapshot thử ghi vào <code>maven-releases</code> khi không có quyền: phải bị từ chối.
4. Dùng client không có quyền đọc snapshot thử tải artifact đã biết tồn tại: không được thành công.

Chỉ thực hiện kiểm thử ghi bằng **artifact thử nghiệm không ảnh hưởng production**. HTTP status có thể khác nhau theo Nexus version, client và reverse proxy; kết luận dựa vào việc hành động có được chấp nhận hay không và log tương ứng.

## 11. Tích hợp vào pipeline CI/CD có kiểm soát

Một pipeline đơn giản:

~~~mermaid
flowchart LR
    C["Commit trên nhánh tích hợp"] --> V["Version kết thúc bằng -SNAPSHOT"]
    V --> T["Build và test"]
    T --> S["Quét/chính sách bắt buộc"]
    S --> P["mvn deploy -> maven-snapshots"]
    P --> A["Ghi CI run, commit, checksum"]
    A --> U["Consumer build/kiểm thử tích hợp"]
~~~

Nguyên tắc vận hành:

- **Chỉ publish khi kiểm tra bắt buộc đạt:** chất lượng snapshot sẽ giảm nếu mọi build lỗi đều được đẩy lên kho dùng chung.
- **Tách token theo nhiệm vụ:** pipeline publish cần add/edit; pipeline consumer chỉ cần read; không dùng token admin.
- **Ghi nguồn gốc:** lưu Git commit đầy đủ, version POM, CI run, metadata timestamped snapshot và checksum/JAR SHA-256.
- **Kiểm soát concurrency:** hai CI job cùng xuất bản một baseVersion có thể tạo metadata mới liên tiếp; consumer cần biết build nào được chọn.
- **Bảo vệ secrets:** dùng CI secret store, mask log; tránh <code>mvn -X</code> trên môi trường có credential nếu log chưa được xử lý an toàn.
- **Môi trường triển khai:** snapshot là dependency động. Các bản production nên dùng release được phê duyệt và artifact bất biến; nếu môi trường thử nghiệm dùng snapshot, ghi exact asset đã resolve.

Nếu CI báo publish thành công nhưng consumer chưa nhận bản mới, kiểm tra updatePolicy/Maven cache, metadata và quyền group trước khi đổi version hoặc upload lại một cách ngẫu nhiên.

## 12. Dọn dẹp snapshot và quản lý dung lượng

Snapshot có thể được xuất bản hàng chục hoặc hàng trăm lần mỗi ngày. Nếu mỗi lần sinh unique snapshot JAR/POM mới, blob store tăng liên tục. Nexus hỗ trợ cơ chế cleanup/retention và scheduled tasks tùy phiên bản; cần chọn chính sách thích hợp với định dạng Maven, quy mô và yêu cầu rollback.

Một chính sách mẫu cho snapshot phát triển:

| Nhóm dữ liệu | Chính sách ví dụ | Điều cần bảo vệ |
|---|---|---|
| Snapshot rất mới | Giữ để developer và CI khác kiểm thử | Các CI run đang sử dụng |
| Snapshot cũ không còn tham chiếu | Xem xét cleanup sau thời gian giữ được duyệt | Các build đang điều tra lỗi |
| Snapshot dùng để tái hiện sự cố | Gắn với ticket/CI run và giữ theo quy trình | Khả năng tải lại đúng byte để debug |
| Release đã phê duyệt | Lưu ở **hosted release riêng** | Không bị quy tắc cleanup snapshot xóa |

Một số lưu ý:

1. **Xóa logic chưa chắc thu hồi byte ngay:** blob store có thể cần tác vụ compact được hỗ trợ mới giải phóng dung lượng vật lý.
2. **Đo tăng trưởng thực tế:** ghi số component/asset, dung lượng file blob store, tần suất CI và nhu cầu restore.
3. **Không cleanup trước khi đối chiếu pipeline:** một consumer có thể đang phụ thuộc timestamped snapshot cũ.
4. **Không sửa tay nội dung blob store hoặc database:** dùng UI/API/tác vụ Nexus được hỗ trợ.
5. **Backup và phục hồi phải nhất quán:** metadata database, blob payload và cấu hình liên quan cần được sao lưu cùng thời điểm logic.

Chính sách “giữ N snapshot gần nhất” hoặc “xóa sau X ngày” chỉ là ví dụ thiết kế. Khả năng biểu đạt điều kiện, lịch task và chính xác component nào bị xóa phụ thuộc bản Nexus và cleanup policy thực tế; phải thử trong kho test trước khi áp dụng lên dữ liệu của nhóm.

## 13. Xử lý sự cố khi tạo hoặc sử dụng snapshot hosted

| Triệu chứng | Nguyên nhân thường gặp | Kiểm tra/khắc phục |
|---|---|---|
| <code>mvn deploy</code> báo 401/403 | Sai credential, server.id không khớp, thiếu quyền add/edit | So <code>distributionManagement.snapshotRepository.id</code> với <code>settings.xml</code>, kiểm tra role và log |
| Nexus trả 400 khi upload bản release | Version policy Snapshot từ chối phiên bản không có <code>-SNAPSHOT</code> | Đổi đúng version project hoặc xuất bản vào hosted release có quyền |
| Upload đi nhầm release repo | POM version không có <code>-SNAPSHOT</code>, thiếu snapshotRepository hoặc cấu hình ghi đè | Đọc effective POM và log đích deploy |
| Lần snapshot đầu thành công, lần sau lỗi ghi metadata | Thiếu quyền edit hoặc deployment policy không phù hợp | Kiểm tra quyền cập nhật metadata và policy; không cấp quyền admin toàn hệ thống |
| Developer vẫn dùng JAR cũ | Maven cache, updatePolicy, group chưa đưa snapshot vào | Chạy kiểm thử <code>-U</code> trên client sạch, đọc metadata và log resolve |
| Maven không tìm thấy snapshot | Không bật snapshots trên endpoint resolve, URL sai, package chưa xuất bản | Xác minh <code>repositories</code>/<code>settings.xml</code>, group member và version |
| Có tên asset trong UI nhưng tải lỗi | Blob store, metadata, quyền đọc hoặc backend lỗi | Thử tải file thật; kiểm tra log, storage, checksum |
| Snapshot bị xóa quá sớm | Cleanup policy/lịch task hoặc script dọn dẹp quá rộng | Kiểm tra retention, task log và quy trình rollback; khôi phục từ backup nếu cần |
| Kho đầy và upload thất bại | Blob store/filesystem đầy, nhiều unique snapshot tích lũy | Giám sát I/O, free space, cleanup và compact có kiểm soát |
| Group trả artifact không mong đợi | Thứ tự thành viên, package trùng tên, proxy/hosted xung đột | Kiểm tra repository group order, dependency coordinate, provenance và cache |

**Không nên xử lý lỗi bằng cách xóa tệp trực tiếp trong vùng <code>blobs</code> hoặc thư mục database.** Làm vậy có thể khiến metadata và binary mất đồng bộ, làm hỏng cả snapshot lẫn artifact khác.

## 14. Thực hành tổng hợp: tạo kho snapshot cho một đội Java

**Yêu cầu:** nhóm Java có hosted releases đang dùng, cần bổ sung chỗ lưu snapshot cho CI tích hợp. Snapshot không được công khai và phải giữ đủ thời gian để điều tra lỗi build.

**Các bước thực hiện:**

1. Kiểm tra instance Nexus, quyền quản trị, dung lượng và blob store bền vững.
2. Tạo <code>maven2 (hosted)</code> tên <code>maven-snapshots</code>.
3. Đặt **Version policy = Snapshot**, **Layout policy = Strict**, **Deployment policy = Allow redeploy**, trạng thái online.
4. Tạo role publisher có <code>read/add/edit</code> và role consumer có <code>read</code>; không gán quyền ghi cho anonymous.
5. Trong project Maven mẫu, khai báo version <code>0.1.0-SNAPSHOT</code> và <code>distributionManagement.snapshotRepository</code> trỏ vào hosted mới.
6. Cấp thông tin xác thực qua Maven <code>settings.xml</code> riêng trong CI, kiểm tra <code>server.id</code> trùng với POM.
7. Chạy <code>mvn clean deploy</code>, xác minh POM/JAR, metadata và checksum trên Nexus.
8. Dùng project consumer với snapshot enabled và một local repository sạch; xác minh dependency được tải thành công.
9. Kiểm thử âm tính với user không có quyền ghi và một version không có hậu tố snapshot.
10. Ghi lại CI run, commit, unique snapshot và retention; tạo cleanup policy sau khi thống nhất thời hạn giữ.

**Tiêu chí hoàn thành:** hosted snapshot hoạt động, Maven xuất bản và tải lại artifact đúng nội dung, quyền CI/developer tách biệt, version policy từ chối release và quy trình cleanup không ảnh hưởng các bản cần truy vết.

### Câu hỏi tự kiểm tra

1. Vì sao Maven snapshot nên nằm ở hosted repository riêng với Maven release?
2. Sự khác nhau giữa Maven baseVersion <code>1.8.1-SNAPSHOT</code> và file timestamped snapshot là gì?
3. Vì sao cấu hình <code>distributionManagement</code> phải trỏ đến hosted thay vì group?
4. Khi tạo <code>maven2 (hosted)</code>, ba trường version policy, layout policy và deployment policy cần chọn gì cho snapshot?
5. Vì sao CI publisher có thể cần cả privilege add lẫn edit?
6. Vì sao developer có thể tiếp tục thấy binary cũ dù snapshot mới đã được upload?
7. Cleanup snapshot khác gì bảo vệ release artifact? Tại sao cần lưu checksum và CI run?
8. Nếu UI hiển thị asset nhưng Maven tải bị lỗi, phải kiểm tra những thành phần backend nào?

## 15. Checklist đưa Maven snapshot hosted vào sử dụng

- [ ] Repository mới là <code>maven2 (hosted)</code>, tên và URL chính xác.
- [ ] **Version policy = Snapshot**, **Layout policy = Strict**, deployment policy phù hợp các lần publish.
- [ ] Blob store bền vững, đủ dung lượng và có giám sát.
- [ ] CI publisher có quyền tối thiểu; consumer chỉ đọc; anonymous không thể ghi.
- [ ] <code>snapshotRepository.id</code> và <code>settings.xml/server.id</code> khớp; credential lấy từ secret store.
- [ ] Đã deploy một snapshot và đối chiếu timestamped artifact, metadata, checksum.
- [ ] Consumer resolve được snapshot từ hosted hoặc group đã cấu hình snapshots enabled.
- [ ] Test âm tính xác nhận release bị từ chối trên snapshot hosted và user thiếu quyền không được upload.
- [ ] Có quy tắc retention/cleanup và kế hoạch backup cả metadata lẫn payload.
- [ ] Bản production không phụ thuộc ngầm vào snapshot thay đổi liên tục; thông tin release có thể truy vết chính xác artifact.

Khi các tiêu chí trên đạt, <code>maven-snapshots</code> trở thành nơi phân phối bản build đang phát triển cho Maven và CI/CD, đồng thời giữ ranh giới rõ ràng giữa artifact thử nghiệm và bản release được kiểm soát.
