# Xuất bản bằng Maven Deploy Plugin

## 1. Mục tiêu của bài học

Trong một chuỗi DevOps, Maven biên dịch, kiểm thử và đóng gói ứng dụng Java; **Sonatype Nexus Repository** quản lý và phân phối artifact để các build, môi trường kiểm thử và quy trình phát hành khác sử dụng. Để đưa kết quả build Maven lên Nexus một cách nhất quán, cần hiểu **Apache Maven Deploy Plugin** và mối quan hệ của nó với POM, Maven settings, tài khoản CI/CD và **Maven hosted repository**.

Sau bài học thuộc chương **Maven client**, bạn có thể:

1. Phân biệt pha Maven <code>install</code> (cài artifact vào repository cục bộ) với <code>deploy</code> (xuất bản vào repository từ xa).
2. Cấu hình <code>distributionManagement</code> cho cả release và snapshot.
3. Gắn <code>server.id</code> trong <code>settings.xml</code> với <code>repository.id</code> để Maven gửi thông tin xác thực đúng đích.
4. Chạy Maven Deploy Plugin để xuất bản JAR/POM từ dự án Maven hoặc file JAR đã tạo sẵn.
5. Xác minh artifact thực sự được lưu trên Nexus; phân biệt lỗi quyền truy cập, version policy, mạng, metadata và cache.
6. Tích hợp publish vào CI/CD, quản lý quyền tối thiểu, kiểm thử và truy vết commit tới artifact.

Ví dụ xuyên suốt dùng ứng dụng <code>catalog-api</code> với Maven coordinate <code>com.example:catalog-api</code>. URL và tên repository như <code>https://nexus.example.internal/repository/maven-releases/</code> chỉ là **giá trị minh họa**; phải thay theo cấu hình Nexus thực tế.

## 2. Maven Deploy Plugin nằm ở đâu trong Maven lifecycle?

Maven có **lifecycle** gồm các pha liên tiếp. Đối với dự án đóng gói JAR thông thường, một số mốc cần nhớ:

| Pha | Tác dụng liên quan | Nơi chứa kết quả |
|---|---|---|
| <code>compile</code> | Biên dịch mã nguồn | Thư mục build, thường là <code>target/</code> |
| <code>test</code> | Chạy những kiểm thử được cấu hình trong lifecycle | Kết quả kiểm thử trong workspace |
| <code>package</code> | Tạo artifact, chẳng hạn JAR/WAR | <code>target/catalog-api-1.4.0.jar</code> |
| <code>verify</code> | Thực hiện các bước kiểm tra được gắn vào pha này | Kết quả kiểm chứng của build |
| <code>install</code> | Đưa artifact vào **Maven local repository** | Thường là <code>~/.m2/repository</code> |
| <code>deploy</code> | Đưa artifact vào **remote repository** qua Maven Deploy Plugin | Nexus Maven hosted |

Khi chạy <code>mvn clean deploy</code>, Maven đi qua các pha trước <code>deploy</code> và thực hiện những plugin goal được gắn với chúng. Tuy nhiên, dự án có thể chủ động bỏ qua test hoặc thay đổi binding, nên **deploy thành công không tự chứng minh mọi kiểm thử bảo mật/chất lượng đã diễn ra**. Pipeline vẫn phải có các cổng kiểm soát theo quy định.

Điểm dễ nhầm:

- <code>mvn package</code> tạo tệp mà chưa upload lên Nexus.
- <code>mvn install</code> giúp dự án khác trên **cùng máy** resolve artifact, nhưng không công bố artifact cho nhóm.
- <code>mvn deploy</code> xuất bản artifact/POM đến remote repository được cấu hình, để người khác tải qua Nexus.
- <code>mvn deploy:deploy-file</code> là goal riêng dùng chủ yếu khi đã có **một file artifact** cần upload, kể cả file không được tạo bằng Maven.

~~~mermaid
flowchart LR
    G["Git commit"] --> B["Maven build + test"]
    B --> P["package: JAR / POM"]
    P --> I["install: ~/.m2/repository"]
    I --> D["deploy: Maven Deploy Plugin"]
    D --> N["Nexus maven2 hosted"]
    N --> C["Maven consumer / CI-CD"]
~~~

**Nexus lưu và phục vụ artifact**, còn Maven Deploy Plugin là thành phần client chịu trách nhiệm upload theo định dạng và metadata Maven. Việc Maven gọi pha <code>deploy</code> không đồng nghĩa với triển khai ứng dụng đến Kubernetes hay production; deployment runtime là bước khác của CD.

## 3. Kiến trúc Nexus: hosted là đích ghi, group/proxy phục vụ việc đọc

Để publish bằng Maven Deploy Plugin, trước tiên cần một **maven2 (hosted)** repository trên Nexus:

| Repository | Chức năng | Có dùng làm đích Maven Deploy Plugin? |
|---|---|---|
| **Hosted** | Lưu artifact do tổ chức phát hành | **Có**, khi account có quyền ghi và version policy phù hợp |
| **Proxy** | Tải/cache dependency từ Maven Central hoặc upstream | **Không**, proxy không nhận artifact nội bộ như hosted |
| **Group** | Cung cấp một URL đọc tổng hợp từ các hosted/proxy member | **Không** dùng làm đích upload thông thường |

Ví dụ:

~~~text
Nexus Repository
  maven-releases    (hosted: Version policy = Release)
  maven-snapshots   (hosted: Version policy = Snapshot)
  maven-central     (proxy : Maven Central)
  maven-public      (group : releases + snapshots + central, nếu chính sách cho phép)

Maven publisher (CI):
  1.4.0          -> maven-releases
  1.5.0-SNAPSHOT -> maven-snapshots

Maven consumer:
  dependency download -> URL đọc của hosted/group theo policy
~~~

Trong Nexus, **Version policy** phải chấp nhận loại phiên bản được xuất bản. Một kho <code>Release</code> thường từ chối version kết thúc <code>-SNAPSHOT</code>; kho <code>Snapshot</code> thường từ chối version release. **Deployment policy** điều khiển việc có được phép ghi đè cùng artifact hay không: release nên dùng chính sách không cho redeploy, snapshot có thể cần cho phép cập nhật metadata và xuất bản những bản build kế tiếp. Kiểm tra giá trị thực trên Nexus thay vì giả định mặc định giống nhau ở mọi môi trường.

Nên tách account CI publish khỏi account chỉ tải dependency. Đối với kho hosted, một tài khoản upload cần những privilege repository thích hợp như <code>add</code> và có thể <code>edit</code> khi cập nhật metadata/snapshot; tài khoản consumer chỉ cần <code>read</code> và khi cần thì <code>browse</code>. Không dùng tài khoản quản trị Nexus làm credential cho pipeline.

## 4. Khai báo Maven coordinate và phiên bản

Một artifact Maven thường được nhận diện bằng:

~~~text
groupId:artifactId:version[:packaging[:classifier]]

com.example:catalog-api:1.4.0
com.example:catalog-api:1.5.0-SNAPSHOT
~~~

Ba phần cốt lõi gồm:

- **groupId:** namespace của nhóm/tổ chức, ví dụ <code>com.example</code>.
- **artifactId:** tên module, ví dụ <code>catalog-api</code>.
- **version:** số phiên bản logic; hậu tố <code>-SNAPSHOT</code> phân biệt build đang phát triển với release.

<code>packaging</code> của project thường là <code>jar</code>, <code>war</code> hoặc <code>pom</code>. Một lần deploy có thể xuất bản cả JAR, POM và những artifact gắn classifier, chẳng hạn <code>sources</code> và <code>javadoc</code>, nếu pipeline đã cấu hình các plugin tạo và attach chúng.

Đường dẫn Maven chuẩn của release:

~~~text
com/example/catalog-api/1.4.0/
  catalog-api-1.4.0.jar
  catalog-api-1.4.0.pom
~~~

Với snapshot, Maven thường xuất bản **unique snapshot** có timestamp và build number, đồng thời cập nhật <code>maven-metadata.xml</code>. Vì vậy, version <code>1.5.0-SNAPSHOT</code> có thể được resolve đến những binary khác nhau theo thời gian. Khi cần truy vết một build, lưu commit, CI run, timestamped file và checksum thay vì chỉ ghi base version.

## 5. Cấu hình `pom.xml` với `distributionManagement`

Maven tìm **đích xuất bản** trong <code>distributionManagement</code> của POM. Đây là cơ chế khác với <code>repositories</code>, vốn phục vụ **tải dependency**, và khác với <code>pluginRepositories</code>, vốn phục vụ tải Maven plugin.

Một POM tối thiểu minh họa cấu hình publish cho cả release và snapshot:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>com.example</groupId>
  <artifactId>catalog-api</artifactId>
  <version>1.4.0</version>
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

  <build>
    <plugins>
      <plugin>
        <groupId>org.apache.maven.plugins</groupId>
        <artifactId>maven-deploy-plugin</artifactId>
        <version>3.2.0</version>
      </plugin>
    </plugins>
  </build>
</project>
~~~

Phiên bản <code>3.2.0</code> minh họa **nhánh Maven Deploy Plugin 3.x dành cho Maven 3**. Khi dùng Maven 4 hoặc phiên bản/plugin khác, phải kiểm tra yêu cầu tương thích và cú pháp của đúng nhánh; không tự thay sang bản beta chỉ vì có số phiên bản mới hơn.

**Quy tắc chọn URL:** khi <code>project.version</code> kết thúc bằng <code>-SNAPSHOT</code>, Maven dùng <code>snapshotRepository</code> nếu có; với bản <code>1.4.0</code>, Maven dùng <code>repository</code>. Tên <code>id</code> là định danh logic để tra thông tin xác thực, còn <code>url</code> mới chỉ rõ endpoint thực trên Nexus. Không có yêu cầu <code>id</code> phải trùng tên repository Nexus, nhưng nên đặt dễ hiểu và nhất quán.

**Lưu ý về POM đa module:** một POM cha có thể cung cấp <code>distributionManagement</code> cho các module con. Hãy kiểm tra **effective POM** của module cần deploy để tránh kế thừa sai URL/ID. Không chép nhiều khối <code>distributionManagement</code> trùng lặp vào cùng một project.

## 6. Cấu hình `settings.xml` và bảo vệ credential

**Không đặt password hoặc token Nexus trong POM** vì POM thường nằm trong Git và được chia sẻ cùng artifact. Maven lấy credential từ phần <code>servers</code> của <code>settings.xml</code>; <code>server.id</code> phải trùng với <code>distributionManagement.repository.id</code> hoặc <code>snapshotRepository.id</code>.

Ví dụ <code>settings.xml</code> dùng các biến môi trường được CI secret store cung cấp:

~~~xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
  <servers>
    <server>
      <id>nexus-releases</id>
      <username>${env.NEXUS_USERNAME}</username>
      <password>${env.NEXUS_PASSWORD}</password>
    </server>
    <server>
      <id>nexus-snapshots</id>
      <username>${env.NEXUS_USERNAME}</username>
      <password>${env.NEXUS_PASSWORD}</password>
    </server>
  </servers>
</settings>
~~~

Trong cú pháp Maven settings, ví dụ có thể dùng <code>${env.NEXUS_USERNAME}</code> và <code>${env.NEXUS_PASSWORD}</code> để đọc các biến môi trường. Đây là **ví dụ template**; không commit tệp đã chứa giá trị secret thật. Thực tế nên dùng **hai danh tính publisher riêng** cho snapshot và release nếu có thể, với quyền ghi giới hạn đến từng repository. Nếu sử dụng token đặc thù của Nexus, tên user/token phải theo đúng cơ chế xác thực của instance.

Trên runner CI, quản lý <code>settings.xml</code> ở nơi chỉ job được phép đọc, không in ra log. Dự án có thể chỉ tham chiếu một file settings riêng qua <code>-s</code>; account CI release không cần được sử dụng trên pipeline publish snapshot.

~~~bash
# Chạy trong workspace của project Java, sau khi CI đã cấp secret.
mvn -B -ntp -s ./ci-settings.xml clean deploy
~~~

Chỉ dùng HTTPS tới Nexus với chứng chỉ hợp lệ. Không bỏ kiểm tra TLS để chữa lỗi chứng chỉ, không ghi secret trong command-line <code>-Dpassword=...</code>, và hạn chế in Maven debug log khi chứa cấu hình xác thực. Mật khẩu có trong <code>~/.m2/settings.xml</code> của máy cá nhân nên được mã hóa/bảo vệ theo công cụ và chính sách Maven phù hợp.

### Bảng đối chiếu ID, URL và credential

| Vị trí | Giá trị ví dụ | Ý nghĩa |
|---|---|---|
| <code>distributionManagement/repository/id</code> | <code>nexus-releases</code> | Khóa tra credential của release |
| <code>distributionManagement/snapshotRepository/id</code> | <code>nexus-snapshots</code> | Khóa tra credential của snapshot |
| <code>settings.xml/servers/server/id</code> | <code>nexus-releases</code> | Credential dùng khi upload release |
| <code>settings.xml/servers/server/id</code> | <code>nexus-snapshots</code> | Credential dùng khi upload snapshot |
| <code>distributionManagement/.../url</code> | <code>/repository/maven-releases/</code> | Đích HTTP của upload |

Một lỗi phổ biến là POM khai báo <code>id=nexus-release</code> nhưng settings chỉ có <code>id=nexus-releases</code>; Maven không lấy được credential mong muốn dù URL là chính xác. Hãy đối chiếu **từng ký tự** của ID.

## 7. Xuất bản một project Maven bằng `mvn deploy`

### Bước 1 — Chuẩn bị trước khi chạy

Xác nhận trên Nexus đã tồn tại **maven2 hosted** cho release và snapshot, chính sách version/layout/deployment phù hợp, blob store có dung lượng, account publisher được cấp quyền upload. Trên máy build, xác nhận:

~~~bash
mvn -version
git rev-parse HEAD
~~~

Maven/JDK phải tương thích với POM và plugin. Lệnh Git ghi commit thực tế; pipeline nên dùng **full commit SHA** để liên kết artifact với mã nguồn.

### Bước 2 — Build, kiểm thử và deploy

~~~bash
mvn -B -ntp -s ./ci-settings.xml clean deploy
~~~

Tham số:

- <code>-B</code>: non-interactive (batch mode), phù hợp CI.
- <code>-ntp</code>: giảm thông báo tiến độ download.
- <code>-s</code>: dùng file Maven settings đã chuẩn bị.
- <code>clean</code>: xóa kết quả build cũ trước khi chạy lifecycle (nếu Maven Clean Plugin được cấu hình/resolve thành công).
- <code>deploy</code>: chạy lifecycle đến pha deploy, gọi Deploy Plugin để gửi artifact/POM lên Nexus.

Một lần deploy thành công cần có log về các file được upload và kết quả **BUILD SUCCESS**. Nếu cùng một project gắn thêm <code>sources</code>, <code>javadoc</code>, checksum hoặc ký artifact thông qua plugin khác, các thành phần đó chỉ được publish khi đã được tạo và attach đúng vào project.

**Đừng đồng nhất BUILD SUCCESS với phát hành production.** Build có thể đang ở nhánh phát triển, chưa có kiểm tra tích hợp hoặc phê duyệt. Release management/CD phải chọn đúng artifact đã được kiểm chứng để đưa vào staging/production.

### Bước 3 — Xác minh đầu ra trên Nexus

Truy cập **Browse** hoặc **Search** trong Nexus, mở đúng hosted repository, tìm:

~~~text
Repository: maven-releases
groupId:    com.example
artifactId: catalog-api
version:    1.4.0

Maven path:
com/example/catalog-api/1.4.0/catalog-api-1.4.0.jar
com/example/catalog-api/1.4.0/catalog-api-1.4.0.pom
~~~

Xác minh các asset tương ứng có thể **tải lại** qua repository endpoint bằng user có quyền read, rồi so checksum SHA-256 của tệp với artifact vừa build. Nếu Nexus có thể liệt kê component nhưng payload không tải được, cần kiểm tra blob store, quyền đọc, log và metadata; hiển thị trên UI chưa đủ để chứng minh publish hoàn chỉnh.

Ví dụ chỉ đọc với repository công khai hoặc URL mà client có quyền đọc:

~~~bash
sha256sum target/catalog-api-1.4.0.jar

curl --fail --location --show-error --silent \
  -o /tmp/catalog-api-1.4.0-from-nexus.jar \
  "https://nexus.example.internal/repository/maven-releases/com/example/catalog-api/1.4.0/catalog-api-1.4.0.jar"

sha256sum /tmp/catalog-api-1.4.0-from-nexus.jar
~~~

Với repository private, <code>curl</code> trên có thể trả HTTP 401/403 khi chưa cấp credential; dùng tài khoản được phép, phương thức xác thực được tổ chức hỗ trợ hoặc một Maven consumer đã có <code>settings.xml</code> hợp lệ. Không nhúng mật khẩu trực tiếp vào URL. Chỉ so checksum khi cả hai file là **cùng loại artifact**, ví dụ JAR đã đóng gói, không so với POM.

## 8. Publish snapshot khác gì publish release?

Giả sử đổi <code>pom.xml</code> sang:

~~~xml
<version>1.5.0-SNAPSHOT</version>
~~~

Khi chạy Maven lifecycle <code>deploy</code>, Maven chọn URL trong <code>snapshotRepository</code>. Unique snapshot có thể được publish dưới tên timestamped:

~~~text
catalog-api-1.5.0-20261130.031000-2.jar
catalog-api-1.5.0-20261130.031000-2.pom
maven-metadata.xml
~~~

Tên file ở trên chỉ minh họa cơ chế; **không tự tính timestamp** từ giờ pipeline để kết luận artifact thực tế là file nào. Lấy metadata đã upload, version timestamp/build number và checksum thật.

| Vấn đề | Snapshot | Release |
|---|---|---|
| <code>project.version</code> | <code>1.5.0-SNAPSHOT</code> | <code>1.4.0</code> |
| Đích publish | Hosted snapshot | Hosted release |
| Nội dung có thể thay đổi | Có thể cập nhật qua các lần build | Nên được giữ bất biến |
| Cấu hình thường gặp | Version policy Snapshot; upload/metadata phù hợp policy | Version policy Release; disable redeploy |
| Mục đích | Test tích hợp, phát triển liên tục | Phát hành đã kiểm chứng, triển khai có truy vết |
| Điểm lưu bằng chứng | CI run, commit, timestamped snapshot, SHA-256 | CI run, commit, coordinate và SHA-256 |

Nếu một pipeline cố deploy bản <code>1.5.0-SNAPSHOT</code> vào hosted Release, Nexus có thể trả lỗi do **version policy**. Khi đã có release <code>1.4.0</code> và policy không cho redeploy, upload lần nữa cùng asset có thể bị từ chối. **Không nới policy chỉ để cho một CI job cũ chạy lại**; đối chiếu version, checksum và chiến lược quản lý release.

## 9. Khi nào dùng `deploy:deploy-file`?

Goal <code>deploy:deploy-file</code> thường phục vụ tình huống có một JAR/WAR/file xây dựng từ công cụ ngoài Maven hoặc cần đưa artifact bên thứ ba vào hosted repository theo quy trình kiểm soát. Nó **không phải** lựa chọn mặc định để thay cho <code>mvn deploy</code> của một project Maven đầy đủ.

Ví dụ: thư viện <code>vendor-lib-1.0.0.jar</code> đã được tổ chức duyệt, nhưng không có project Maven gốc tương ứng. Lệnh minh họa với **Maven Deploy Plugin 3.2.0**:

~~~bash
mvn -B -ntp -s ./ci-settings.xml \
  org.apache.maven.plugins:maven-deploy-plugin:3.2.0:deploy-file \
  -Dfile=./vendor-lib-1.0.0.jar \
  -DgroupId=com.example.vendor \
  -DartifactId=vendor-lib \
  -Dversion=1.0.0 \
  -Dpackaging=jar \
  -DrepositoryId=nexus-releases \
  -Durl=https://nexus.example.internal/repository/maven-releases/ \
  -DgeneratePom=true
~~~

**Tham số quan trọng:**

| Tham số | Ý nghĩa |
|---|---|
| <code>-Dfile</code> | Đường dẫn artifact đã tồn tại |
| <code>-DgroupId</code>, <code>-DartifactId</code>, <code>-Dversion</code> | Coordinate Maven của artifact |
| <code>-Dpackaging</code> | Loại artifact, ví dụ JAR |
| <code>-DrepositoryId</code> | Khóa tra <code>settings.xml/servers/server/id</code> |
| <code>-Durl</code> | Endpoint **hosted repository** nhận file |
| <code>-DgeneratePom=true</code> | Tạo một POM tối thiểu khi không cung cấp POM gốc |
| <code>-DpomFile</code> | Dùng POM có sẵn nếu cần giữ thông tin metadata/dependency thực tế |

**Cảnh báo metadata:** POM sinh tự động là POM tối thiểu, có thể không mô tả đúng dependency, giấy phép, SCM và các thuộc tính cần thiết của thư viện. Nếu tác giả đã phát hành POM chuẩn, hãy ưu tiên cung cấp <code>-DpomFile=...</code> và xác minh tọa độ trước khi upload; không dựa vào POM tự sinh để che thiếu thông tin của gói không rõ nguồn.

**Cảnh báo nguồn gốc:** chỉ nhập thư viện bên thứ ba sau khi kiểm tra nguồn tải, checksum/chữ ký nếu có, giấy phép và quy định bảo mật. Không upload lại một JAR lấy từ nguồn không tin cậy chỉ để “Maven resolve được”.

Nếu cần publish cả classifier như sources/javadoc, Maven Deploy Plugin có các tùy chọn tương ứng nhưng cú pháp phụ thuộc nhánh plugin. Hãy kiểm tra tài liệu của đúng version trước khi dùng, đảm bảo từng artifact phụ đều thực sự tồn tại và đúng cùng GAV.

## 10. Các tham số deploy nâng cao thường dùng trong CI

### Ghi đè đích deploy có kiểm soát

Trong Maven Deploy Plugin 3.x, có thể cấu hình một đích thay thế bằng:

~~~bash
mvn -B -ntp -s ./ci-settings.xml clean deploy \
  -DaltDeploymentRepository=nexus-releases::https://nexus.example.internal/repository/maven-releases/
~~~

Cấu trúc của 3.x là <code>id::url</code>. Ở nhánh 2.x cũ, cú pháp từng là <code>id::layout::url</code>; không áp dụng cú pháp legacy đó cho plugin 3.x.

Ngoài <code>altDeploymentRepository</code>, plugin 3.x còn hỗ trợ <code>altReleaseDeploymentRepository</code> và <code>altSnapshotDeploymentRepository</code> để chọn đích theo loại version. Đây là công cụ hữu ích cho pipeline có nhu cầu đặc biệt, nhưng với workflow thông thường **khai báo <code>distributionManagement</code> rõ ràng và ổn định** giúp hạn chế publish nhầm môi trường.

**Đừng cho phép người dùng không được ủy quyền tự thay URL deploy** trong một job có quyền upload mạnh. Việc ID credential hợp lệ được ghép với URL không mong muốn có thể khiến artifact hoặc credential được gửi sai nơi; CI cần cố định và kiểm tra URL đích trước khi chạy.

### Multi-module Maven build

Trong reactor build có nhiều module, từng module có thể tạo POM/JAR riêng. Tham số <code>deployAtEnd</code> của Deploy Plugin cho phép **hoãn upload đến cuối build đa module**:

~~~xml
<plugin>
  <groupId>org.apache.maven.plugins</groupId>
  <artifactId>maven-deploy-plugin</artifactId>
  <version>3.2.0</version>
  <configuration>
    <deployAtEnd>true</deployAtEnd>
  </configuration>
</plugin>
~~~

Điều này giúp hạn chế upload các module sớm khi những module sau thất bại. Tuy nhiên, **deployAtEnd không tạo transaction nguyên tử** trên Nexus: một số upload có thể hoàn tất trước khi một upload khác gặp lỗi, và plugin không tự rollback toàn bộ lô đã publish. Đối với release nhiều module, cần xây dựng kiểm tra đầy đủ và quy trình xử lý bản phát hành dở dang.

### Skip deploy và retry

Một số pipeline chỉ chạy build/test, không publish. Tham số <code>-Dmaven.deploy.skip=true</code> có thể dùng để bỏ qua goal deploy; nhánh 3.x còn có giá trị theo loại version như <code>releases</code>/<code>snapshots</code>. Nếu cần retry transient network failure, plugin có tham số <code>retryFailedDeploymentCount</code> theo version. Không lạm dụng retry đối với lỗi quyền hoặc version policy vốn sẽ thất bại lặp lại.

## 11. CI/CD: chỉ publish artifact đã đạt yêu cầu

Một pipeline thường dùng:

~~~mermaid
flowchart TD
    A["Checkout commit cụ thể"] --> B["Kiểm tra version / nhánh / quyền"]
    B --> C["Build + unit/integration tests"]
    C --> S["Security/license policy và các cổng bắt buộc"]
    S --> D["mvn clean deploy với CI credential"]
    D --> V["Tải lại, so checksum, kiểm tra metadata"]
    V --> R["Ghi build record / release manifest"]
    R --> E["CD chọn artifact đã phê duyệt"]
~~~

Ví dụ phân quyền:

| Danh tính | Quyền Nexus | Tác vụ |
|---|---|---|
| **CI snapshot publisher** | Đọc dependency; <code>add/edit</code> đúng hosted snapshot | Xuất bản bản đang phát triển |
| **CI release publisher** | Đọc dependency; <code>add</code> hosted release theo policy | Xuất bản release đã được duyệt |
| **Developer/consumer** | <code>read</code> các repository cần thiết | Tải dependency, không upload |
| **CD deployer** | <code>read</code> đúng artifact release | Triển khai binary được chọn |
| **Admin Nexus** | Quyền quản trị theo role riêng | Cấu hình kho, RBAC, retention, backup |

Giữ secret trong CI secret manager; tránh token admin, token dùng chung lâu dài hoặc ghi password vào log. Trên runner tạm, tạo <code>settings.xml</code> chỉ tồn tại trong quá trình job, thiết lập quyền file phù hợp rồi xóa theo cơ chế cleanup của runner. Phân biệt credentials **đọc dependency** qua group/proxy với credentials **ghi artifact** vào hosted; cùng một file settings có thể có nhiều <code>server</code> ID nhưng mỗi account phải có quyền tối thiểu.

### Thông tin cần ghi sau mỗi lần publish

~~~yaml
build:
  project: "catalog-api"
  git_commit: "FULL_COMMIT_SHA"
  ci_run: "482"
  maven_version: "VERSION_THUC_TE"
artifact:
  coordinate: "com.example:catalog-api:1.4.0"
  repository: "maven-releases"
  sha256: "SHA256_CUA_JAR_DA_XUAT_BAN"
quality:
  tests: "PASSED_OR_PENDING"
  policy: "PASSED_OR_PENDING"
release_approval: "PENDING"
~~~

Đây là **bản ghi minh họa**, không phải cấu hình bắt buộc của Nexus. Các trường phải lấy từ CI/Nexus thật; không tự điền <code>PASSED</code> khi kiểm tra chưa chạy. Với snapshot, nên bổ sung timestamped version và metadata liên quan để có thể tái hiện đúng binary.

## 12. Chẩn đoán lỗi Maven deploy theo từng lớp

| Biểu hiện | Nguyên nhân có thể | Kiểm tra đầu tiên |
|---|---|---|
| <code>repository element was not specified</code> hoặc thiếu repository | Không có <code>distributionManagement</code> hoặc alt repository phù hợp | Xem effective POM, cấu hình <code>repository</code>/<code>snapshotRepository</code> |
| HTTP 401 | ID credential sai, token hết hạn hoặc realm không chấp nhận | Đối chiếu POM <code>id</code> và settings <code>server.id</code>; kiểm tra account |
| HTTP 403 | Account đã xác thực nhưng thiếu privilege upload/edit | Xem role trên đúng hosted, log Nexus và quyền CI |
| HTTP 400 khi upload snapshot/release | Version policy hoặc layout policy không phù hợp; metadata/coordinate sai | Kiểm tra <code>project.version</code>, hosted format/version policy |
| HTTP 405 hoặc lỗi method | Dùng nhầm URL group/proxy/read-only, reverse proxy chặn method | Xác nhận URL hosted, HTTP method và deployment policy |
| HTTP 409, lỗi redeploy, artifact đã tồn tại | Hosted release không cho ghi đè hoặc xung đột bản build | Đối chiếu version/checksum; chọn version mới khi cần |
| <code>PKIX path building failed</code> | Chứng chỉ TLS/CA không được JVM tin cậy | Kiểm tra chain chứng chỉ, truststore JDK và reverse proxy |
| Timeout, connection refused | DNS, firewall, Nexus offline, network/DB/blob store quá tải | Kiểm tra endpoint từ runner, log, trạng thái hạ tầng |
| Upload xong nhưng consumer không thấy | Group chưa gồm hosted, mirror sai, Maven cache hoặc snapshots disabled | Xem <code>settings.xml</code>, metadata và access log |
| UI thấy component nhưng JAR không tải được | Blob store không đọc được, metadata/asset lỗi, quyền tải thiếu | Thử download thực, kiểm tra checksum, log và backend storage |
| Một module trong reactor thiếu artifact | Plugin binding/skipped module, build trước đó thất bại hoặc deployAtEnd | Đọc reactor summary và log upload từng module |

**Bài học từ HTTP status:** 401/403 thường gợi ý authentication/authorization; 400 có thể đến từ policy định dạng/version; 5xx cần kiểm tra Nexus, DB, blob store hoặc reverse proxy. Đây là **gợi ý khoanh vùng**, không thay thế log chi tiết và xác minh request thật.

### Lộ trình điều tra tối thiểu

1. Ghi lại <code>mvn -version</code>, plugin version, command, CI run, commit và version POM.
2. Xác nhận **URL hosted** và Version/Deployment policy trên Nexus.
3. Xác nhận account service, <code>server.id</code>, quyền <code>add/edit</code> phù hợp.
4. Kiểm tra log Maven và HTTP status; đối chiếu thời điểm với log Nexus.
5. Nếu upload thành công, tải lại đúng asset và kiểm chứng SHA-256.
6. Nếu consumer gặp lỗi, kiểm tra endpoint đọc, group membership, metadata và local cache riêng.

Không chữa lỗi deploy bằng cách cấp quyền <code>nx-admin</code> cho CI hoặc bật anonymous write. Không sửa trực tiếp cấu trúc blob store/database để “đặt file vào Nexus”; Maven Deploy Plugin và giao thức repository mới là đường tích hợp được kiểm soát.

## 13. Tình huống thực hành tổng hợp

**Bối cảnh:** nhóm phát triển <code>catalog-api</code> cần publish hai dòng artifact:

- <code>1.5.0-SNAPSHOT</code> từ nhánh tích hợp để nhóm QA thử nghiệm.
- <code>1.4.0</code> từ commit/tag đã được duyệt để phân phối cho môi trường staging và production.

**Yêu cầu:** cả hai dòng đều dùng Maven Deploy Plugin, đi vào đúng hosted repository, không ghi đè release và có bằng chứng kiểm tra nội dung.

Thực hiện:

1. Kiểm tra Nexus có <code>maven-snapshots</code> (Version policy Snapshot) và <code>maven-releases</code> (Version policy Release); cả hai là **maven2 hosted**.
2. Tạo service account/role publish snapshot và release riêng, với quyền tối thiểu.
3. Cấu hình <code>distributionManagement</code> hai endpoint cùng các <code>id</code> tương ứng.
4. Tạo <code>settings.xml</code> trên runner từ secret store; đối chiếu <code>server.id</code>, không log secret.
5. Deploy <code>1.5.0-SNAPSHOT</code>; tìm timestamped asset và <code>maven-metadata.xml</code> trên snapshot hosted.
6. Deploy <code>1.4.0</code> sau khi đạt các cổng kiểm thử; tìm JAR/POM trên release hosted.
7. Tải lại artifact được publish, so SHA-256 với file đầu ra của lần build chính xác.
8. Thử upload lại release <code>1.4.0</code> trong **repository thử nghiệm** với policy không redeploy: yêu cầu phải bị từ chối.
9. Thử bằng account consumer chỉ đọc: phải resolve được khi có quyền read và không thể publish.
10. Ghi release record liên kết Git commit, CI run, POM coordinate, Nexus repository, checksum, kết quả test và phê duyệt.

**Tiêu chí đạt:** đúng hai loại artifact đi vào đúng hosted; snapshot có metadata hợp lệ; release không bị ghi đè; quyền CI được giới hạn; mọi artifact quan trọng tải lại khớp checksum và có thể truy vết về commit.

## 14. Những điểm cần nhớ và câu hỏi tự kiểm tra

| Câu hỏi | Hướng trả lời |
|---|---|
| <code>mvn install</code> có xuất bản artifact cho nhóm không? | Không. Nó lưu vào Maven local repository; remote publication cần <code>deploy</code>. |
| <code>distributionManagement</code> khác <code>repositories</code> thế nào? | Một bên chỉ định **nơi publish**, bên kia chỉ định **nơi resolve dependency**. |
| <code>server.id</code> có phải URL Nexus không? | Không. Nó là khóa để Maven tra credential trong settings. |
| Vì sao cần hosted riêng cho snapshot và release? | Hai loại version có chính sách xuất bản, ghi đè và lưu giữ khác nhau. |
| Vì sao <code>deploy:deploy-file</code> không nên thay cho <code>mvn deploy</code> ở mọi project? | Nó phục vụ file có sẵn, thường không mang đầy đủ ngữ cảnh lifecycle và POM của project. |
| <code>deployAtEnd</code> có bảo đảm upload nguyên tử không? | Không. Nó hoãn upload, không tự rollback một phần đã thành công. |
| Cách xác minh publish đáng tin cậy là gì? | Kiểm tra log, truy vấn đúng hosted, tải lại JAR/POM và so checksum, ghi CI run/commit. |

## 15. Checklist trước khi cho pipeline xuất bản thật

- [ ] Nexus có **maven2 hosted** riêng cho release/snapshot; URL và version policy đúng.
- [ ] POM khai báo <code>distributionManagement</code>; effective POM của module thực sự chứa URL dự kiến.
- [ ] Maven Deploy Plugin version phù hợp Maven/JDK, cú pháp tham số đúng nhánh.
- [ ] <code>settings.xml</code> có <code>server.id</code> trùng repository ID; secret được CI cung cấp an toàn.
- [ ] Service account chỉ có quyền tối thiểu; không dùng credential admin và không cho anonymous upload.
- [ ] Build/test/security policy đã đạt trước khi cho phép publish release.
- [ ] Đã chạy <code>mvn clean deploy</code> vào đúng hosted, kiểm tra JAR/POM/metadata và checksum.
- [ ] Đã thử quyền đọc của consumer và đường phân giải group/proxy khi cần.
- [ ] Release không cho redeploy tùy tiện; snapshot có retention/cleanup được kiểm soát.
- [ ] Đã ghi version, commit, CI run, checksum và nơi lưu artifact để phục vụ phát hành hoặc rollback.

Maven Deploy Plugin là cầu nối từ **kết quả build** sang **Nexus artifact repository**. Một quy trình publish đáng tin cậy cần cấu hình đúng đích, tài khoản phù hợp, kiểm tra artifact sau upload và ghi nguồn gốc phiên bản. Khi có những yếu tố này, CI/CD có thể phân phối Maven artifact lặp lại mà vẫn giữ khả năng kiểm toán, phát hành và khôi phục.

## 16. Tài liệu tham khảo

1. [Apache Maven Deploy Plugin — Usage](https://maven.apache.org/plugins/maven-deploy-plugin/usage.html): mục đích của deploy phase và deploy-file.
2. [Apache Maven Deploy Plugin — deploy:deploy](https://maven.apache.org/plugins/maven-deploy-plugin/deploy-mojo.html): tham số 3.x, altDeploymentRepository, deployAtEnd và skip.
3. [Apache Maven Deploy Plugin — deploy:deploy-file](https://maven.apache.org/plugins/maven-deploy-plugin/deploy-file-mojo.html): các tham số upload file có sẵn.
4. [Apache Maven — Deploying over HTTP, FTP and SSH](https://maven.apache.org/guides/mini/guide-deployment-transports.html): liên hệ giữa distributionManagement và Maven settings credentials.
5. [Sonatype Nexus Repository — Maven Repositories](https://help.sonatype.com/en/maven-repositories.html): hosted repository và cách cấu hình Maven với Nexus.
6. [Sonatype Nexus Repository — Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html): Version/Deployment policy và các trường repository.

Các liên kết là nguồn học tập về cơ chế chính; khi triển khai sản phẩm thật, cần đối chiếu phiên bản Maven, Deploy Plugin, Nexus Repository và các tính năng/edition đang sử dụng.
