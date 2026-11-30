# Đưa thư viện bên thứ ba vào hosted với tọa độ và POM phù hợp

## Mục tiêu bài học

Một dự án Java đôi khi phải sử dụng thư viện do nhà cung cấp bên thứ ba giao dưới dạng file JAR, không có sẵn trên Maven Central hoặc một repository bên ngoài được doanh nghiệp cho phép truy cập. Nếu mỗi developer sao chép file vào thư mục `lib/` hoặc tự cài vào Maven local repository, build trên CI runner mới có thể thất bại và khó kiểm soát phiên bản.

Trong **Sonatype Nexus Repository**, chúng ta có thể đưa thư viện đã thẩm định vào **Maven hosted repository**. Client Maven và CI/CD sử dụng tọa độ **GAV (groupId, artifactId, version)** để tải JAR cùng POM theo một quy trình nhất quán. Bài học thuộc chương **Maven client** này tập trung vào **tọa độ chính xác, POM phù hợp, nguồn gốc và khả năng tái lập build**.

Sau bài học, người học có thể:

1. Phân biệt trường hợp nên sử dụng Maven proxy và trường hợp cần nhập một thư viện bên thứ ba vào hosted.
2. Chọn đúng GAV, packaging và classifier; ánh xạ JAR/POM vào Maven repository layout.
3. Xử lý ba trường hợp: có POM chính thức, chỉ có JAR không phụ thuộc bắc cầu, và JAR cần POM với dependencies.
4. Dùng Maven Deploy Plugin để publish vào hosted qua credential có phạm vi tối thiểu.
5. Kiểm tra kết quả bằng client Maven mới, qua group repository và so sánh checksum.
6. Xử lý lỗi xác thực, không tìm thấy POM, trùng GAV, snapshot/release policy và khác biệt giữa cache cục bộ với Nexus.
7. Đặt yêu cầu về giấy phép, nguồn gốc, bảo mật, retention, backup và kiểm thử CI/CD cho một quy trình nhập artifact có thể kiểm toán.

> **Phạm vi:** Ví dụ sử dụng Nexus Repository 3 với repository định dạng Maven 2 và Maven 3.x tương thích Maven Deploy Plugin được chỉ định. Tên menu, chính sách, khả năng và quyền phụ thuộc phiên bản/edition. Các tên miền, nhà cung cấp và package trong bài là giả định.

## 1. Khi nào cần nhập thư viện bên thứ ba vào hosted?

Giả sử nhà cung cấp gửi:

~~~text
vendor-release/
├── vendor-parser-2.5.0.jar
├── vendor-parser-2.5.0.pom       (có thể không có)
├── vendor-parser-2.5.0.jar.sha256
└── vendor-license.txt
~~~

Ứng dụng cần `vendor-parser` ở giai đoạn build và runtime. Để sử dụng nhất quán trên nhiều máy, doanh nghiệp cần một nguồn phân phối package có quyền truy cập và lịch sử phiên bản rõ ràng.

| Tình huống | Cách tiếp cận nên khảo sát | Lý do |
| --- | --- | --- |
| Package chính thức đã có trên Maven Central, được phép sử dụng | Maven **proxy** kết nối đến upstream | Giữ nguồn gốc public, cache và quản trị đường truy cập |
| Package có trên repository Maven riêng của vendor, được tổ chức chấp thuận | Maven **proxy** đến vendor repository nếu tương thích và được hỗ trợ | Tránh nhập thủ công từng phiên bản |
| Vendor chỉ giao JAR/POM qua cổng khách hàng, không có upstream Maven được phép | Maven **hosted** để nhập bản đã thẩm định | Có nơi lưu và phân phối nội bộ theo chính sách |
| CI nội bộ tự build JAR | Maven **hosted** dành cho artifact nội bộ | Tách quy trình build/publish khỏi thư viện vendor |
| Build cần đọc package từ hosted nội bộ và proxy công khai | Maven **group** có các member phù hợp | Đọc dependency qua một URL chung |
| Chỉ thử tạm trên một laptop | `mvn install:install-file` có thể dùng cho khám phá | Chỉ cài trên máy đó, không phân phối cho runner khác |

Mô hình phổ biến là **publish vào hosted, đọc qua group**. Maven group không phải mặc định là đích upload artifact của vendor.

~~~mermaid
flowchart LR
    V["Vendor: JAR / POM / checksum"]
    Q["Thẩm định nguồn, giấy phép, integrity"]
    I["CI / tài khoản import"]
    H["Maven hosted: maven-thirdparty"]
    G["Maven group: maven-public"]
    P["Proxy Maven Central"]
    C["Maven client / CI/CD"]

    V --> Q --> I
    I -->|"deploy-file"| H
    H --> G
    P --> G
    C -->|"resolve dependency"| G
~~~

**Tại sao không dùng `systemPath` hoặc commit JAR vào Git?** Những cách này khiến đường dẫn file và classpath phụ thuộc từng project, khó kiểm soát dependency bắc cầu và làm runner mới không tái tạo được build một cách chuẩn Maven. Nexus hosted giúp chuyển file thành một dependency được quản lý bằng tọa độ và POM.

## 2. Chọn tọa độ Maven GAV

Một dependency có tọa độ cơ bản:

~~~text
groupId : artifactId : version
~~~

Ngoài ra, Maven phân biệt loại artifact (`packaging` hoặc type) và biến thể (`classifier`) khi cần.

| Thuộc tính | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| `groupId` | `vn.example.thirdparty` | Namespace được quản lý, hoặc GAV gốc của vendor đã xác minh |
| `artifactId` | `vendor-parser` | Tên module |
| `version` | `2.5.0` | Phiên bản artifact cụ thể |
| `packaging` | `jar` | Kiểu đóng gói chính |
| `classifier` | `sources`, `javadoc` | Biến thể cùng GAV nếu vendor cung cấp |

Ví dụ:

~~~text
vn.example.thirdparty:vendor-parser:2.5.0
~~~

Maven repository layout tạo đường dẫn **logic**:

~~~text
vn/example/thirdparty/vendor-parser/2.5.0/
├── vendor-parser-2.5.0.jar
└── vendor-parser-2.5.0.pom
~~~

Đường dẫn này là địa chỉ được Maven client yêu cầu qua Nexus, không phải khẳng định rằng blob store vật lý bên dưới có đúng cấu trúc thư mục như vậy.

### 2.1. Chọn `groupId` như thế nào?

- **Nếu vendor đã công bố GAV chính thức**, đối chiếu POM, tài liệu phát hành và nguồn tin cậy, rồi ưu tiên giữ nguyên tọa độ khi có quyền phân phối tương ứng.
- **Nếu chỉ có JAR và không có GAV xác thực**, dùng namespace do doanh nghiệp kiểm soát (ví dụ `vn.example.thirdparty`); không tự tuyên bố sở hữu namespace của vendor.
- **Nếu package đã dùng một GAV cũ trong công ty**, cần đánh giá tác động trước khi thay tên; thông báo cho consumer và lưu bản đồ chuyển đổi.

Với thư viện khác nhau, không dùng chung một `artifactId` chỉ vì chúng đến từ cùng nhà cung cấp.

### 2.2. Một version release nên gắn với một bộ byte xác định

Nếu hai file cùng tên `vendor-parser-2.5.0.jar` có SHA-256 khác nhau, phải dừng nhập và điều tra. Không ghi đè `2.5.0` vì Maven local cache hoặc các đường phân phối khác có thể còn giữ bản trước.

Khi vendor gửi một bản sửa nhưng không tăng version, có thể đề nghị vendor cấp version chính thức mới hoặc dùng quy ước revision nội bộ có phê duyệt (ví dụ `2.5.0-internal.1`), lưu ánh xạ đến bản vendor gốc, checksum và giải thích sửa đổi. Không tự thay version mà làm mất truy xuất nguồn gốc.

### 2.3. Classifier không phải một module mới

Các file sau có thể thuộc một GAV:

~~~text
vendor-parser-2.5.0.jar
vendor-parser-2.5.0-sources.jar
vendor-parser-2.5.0-javadoc.jar
vendor-parser-2.5.0.pom
~~~

`sources` và `javadoc` là classifier. Ngược lại, nếu vendor giao `parser-api.jar`, `parser-core.jar`, `parser-utils.jar` như ba module thực sự, nên thiết kế GAV/POM riêng và khai báo quan hệ dependency đúng. Không đưa tất cả file vào một module giả tạo chỉ để giảm số tọa độ.

## 3. Vai trò của POM đối với thư viện bên thứ ba

**JAR** chứa mã và tài nguyên. **POM** mô tả tọa độ Maven và những metadata giúp client hiểu cách sử dụng package, đặc biệt **transitive dependencies**.

Ví dụ client khai báo:

~~~xml
<dependency>
  <groupId>vn.example.thirdparty</groupId>
  <artifactId>vendor-parser</artifactId>
  <version>2.5.0</version>
</dependency>
~~~

Maven cần POM để biết artifact còn yêu cầu thư viện nào, version và scope nào, liệu có parent hoặc dependency management liên quan. Một JAR tồn tại trong Nexus chưa đủ bảo đảm ứng dụng chạy đúng trên một classpath sạch.

### 3.1. Ba cách chuẩn bị POM

| Đầu vào | Lựa chọn | Điều phải xác minh |
| --- | --- | --- |
| Vendor cung cấp JAR và POM hợp lệ | Dùng **POM vendor** với `-DpomFile` | GAV, parent, dependencies, BOM, version và giấy phép |
| Chỉ có JAR; đã xác minh không cần transitive dependencies | Dùng **generated POM** qua `-DgeneratePom=true` | POM tối thiểu không biết về dependency ngoài JAR |
| Chỉ có JAR; tài liệu cho biết có dependencies | **Tự biên soạn POM** được kiểm chứng | Group/artifact/version, scope, optional, exclusions và parent |

Không nên tự động sinh POM rồi kết luận “upload thành công tức là dependency đã đầy đủ”.

### 3.2. POM tối thiểu minh họa

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>vn.example.thirdparty</groupId>
  <artifactId>vendor-parser</artifactId>
  <version>2.5.0</version>
  <packaging>jar</packaging>
  <name>Vendor Parser - Internal Distribution</name>
  <description>Thư viện bên thứ ba được phân phối nội bộ sau thẩm định.</description>
</project>
~~~

Lưu file này với tên `vendor-parser-2.5.0.pom` khi tự biên soạn. **POM trên không khai báo dependencies.** Chỉ phù hợp nếu đã xác minh package thực sự không cần bắc cầu hoặc đã có phương án dependency rõ ràng khác.

Không tự điền `<licenses>` bằng một giấy phép đoán từ tên vendor. Điều khoản thực tế phải được xác minh.

### 3.3. POM có dependency

*Ví dụ giả định:* tài liệu vendor ghi rõ `vendor-parser` phiên bản `2.5.0` cần SLF4J API `2.0.13`. Thêm đoạn bên trong `<project>`:

~~~xml
<dependencies>
  <dependency>
    <groupId>org.slf4j</groupId>
    <artifactId>slf4j-api</artifactId>
    <version>2.0.13</version>
  </dependency>
</dependencies>
~~~

**Đây là ví dụ dạy cách viết, không phải thông tin về package vendor có thật.** Chỉ khai báo dependencies đã kiểm tra bằng POM gốc, tài liệu nhà cung cấp và thử nghiệm. Một phiên bản dependency bị khai báo sai có thể gây lỗi tương thích hoặc đưa thêm thư viện không cần thiết vào classpath.

Các yếu tố cần đối chiếu: `compile`, `runtime`, `provided`, `test`, `optional`, `exclusions`, parent POM, BOM và `dependencyManagement`. POM có `<parent>` không truy cập được vẫn có thể khiến Maven thất bại dù JAR đã upload.

### 3.4. Khi nào dùng POM gốc?

Nếu vendor có POM phù hợp, dùng nó để giữ dependency graph và thông tin phiên bản do nhà cung cấp công bố. Nếu POM gốc có URL repository ngoài chính sách hoặc parent/BOM không tồn tại, không âm thầm xóa phần khó; cần đánh giá một trong các phương án:

- Cho Maven proxy đến nguồn tin cậy tương thích theo chính sách.
- Nhập các POM/module phụ thuộc chính thức nếu được phép và kiểm soát được nguồn.
- Xây một POM nội bộ thay thế đã được duyệt, lưu cả bản gốc và giải thích những thay đổi.

## 4. Kiểm tra nguồn gốc, giấy phép và checksum trước khi publish

Nhập một JAR vào hosted khiến nó có thể được hàng chục pipeline tin dùng. Vì vậy, quy trình phải bắt đầu từ việc **xác minh artifact**, không chỉ kiểm tra file có đọc được hay không.

### 4.1. Bằng chứng nhập artifact

1. **Nguồn giao:** vendor, phiên bản phát hành, kênh nhận, mã ticket hoặc yêu cầu công việc.
2. **Quyền sử dụng/phân phối:** giấy phép có cho phép lưu và phát hành trong phạm vi nội bộ hoặc khách hàng dự kiến không?
3. **Hash tin cậy:** SHA-256 từ nguồn độc lập đáng tin cậy để so với byte JAR.
4. **Chữ ký nếu có:** kiểm tra theo khóa và quy trình phê duyệt nhà xuất bản; hash không tự chứng minh danh tính người gửi.
5. **Thẩm định bảo mật:** rà soát dependency, lỗ hổng, license và yêu cầu SCA/SBOM theo chính sách.
6. **GAV + POM:** xác định file nào đi với tọa độ nào; kiểm tra đầy đủ dependencies.
7. **Người phê duyệt/owner:** ai chịu trách nhiệm bản vendor này, vá lỗi và nâng cấp sau này?
8. **Retention:** bản nào cần giữ để build lại, rollback hoặc kiểm toán.

Một bản copy JAR trong Nexus Repository **không tự động chứng minh** nó an toàn hoặc được phép phân phối. Việc kiểm tra chữ ký, scan vulnerability, SBOM, license và provenance cần quy trình/công cụ phù hợp.

### 4.2. Tính SHA-256

Trên Linux hoặc môi trường có `sha256sum`:

~~~bash
sha256sum ./incoming/vendor-parser-2.5.0.jar
~~~

Trên Windows PowerShell:

~~~powershell
Get-FileHash -LiteralPath .\incoming\vendor-parser-2.5.0.jar -Algorithm SHA256
~~~

Ghi cả giá trị tính được và giá trị tham chiếu của vendor vào hồ sơ import. Nếu hai hash khác nhau, **không publish**, kể cả tên file giống nhau.

### 4.3. Kiểm tra khả năng phân phối các dependencies liên quan

Nếu POM gốc đòi hỏi package đã có trên Maven Central và được phép dùng, hãy cho client tải qua Maven proxy. Không tự tải một loạt dependency từ Internet rồi import vào hosted nếu không có nhu cầu/giấy phép và kế hoạch duy trì, vì sẽ làm mất dấu nguồn và tăng gánh quản trị.

## 5. Chuẩn bị Nexus Maven hosted và group đọc

Tạo một repository **Maven 2 (hosted)** dành riêng cho các package bên thứ ba đã được duyệt, ví dụ `maven-thirdparty`.

| Thiết lập | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| Repository type | Maven 2 (hosted) | Nơi publish JAR và POM |
| Name | `maven-thirdparty` | Tách khỏi output do CI nội bộ build |
| Version policy | Release | Dành cho các phiên bản vendor chính thức |
| Layout policy | Strict nếu phù hợp | Tuân theo layout Maven chuẩn |
| Deployment policy | Disable redeploy nếu có và phù hợp | Chặn thay byte release tùy tiện |
| Blob store | Backend được phiên bản hỗ trợ | Bảo vệ nội dung JAR/POM |
| Quyền publish | Tài khoản import chuyên dụng | Tránh user bình thường thay artifact |

Địa chỉ đích upload minh họa:

~~~text
https://nexus.example.internal/repository/maven-thirdparty/
~~~

Để consumer đọc từ một URL chung, thêm `maven-thirdparty` vào một Maven group phù hợp, chẳng hạn `maven-public`:

~~~text
maven-public (group)
├── maven-releases      (hosted artifact nội bộ)
├── maven-thirdparty    (hosted artifact nhập)
└── maven-central-proxy (proxy đến nguồn Maven được phê duyệt)
~~~

URL group đọc ví dụ:

~~~text
https://nexus.example.internal/repository/maven-public/
~~~

**Không publish vào group theo mặc định.** Mô hình rõ ràng là upload vào `maven-thirdparty`, còn client Maven `resolve` qua `maven-public`. Quy tắc member, thứ tự phân giải và cache phải được kiểm chứng, nhất là khi hosted và proxy có cùng GAV.

### 5.1. Release khác snapshot

Nếu vendor cung cấp bản release cố định `2.5.0`, nên import vào hosted policy **Release**. Nếu dùng một phiên bản dạng `2.6.0-SNAPSHOT`, cần repository và version policy snapshot thích hợp cùng kế hoạch lưu giữ khác. Không đổi version thành `-SNAPSHOT` chỉ để vượt qua cơ chế cấm ghi đè release.

## 6. Chuẩn bị Maven settings và quyền đăng nhập

Lệnh `deploy:deploy-file` dùng `repositoryId` để chọn mục `<server>` trong `settings.xml`. **ID phải khớp chính xác**; tên repository Nexus có thể khác với ID dùng trong Maven client.

Ví dụ file `ci-import-settings.xml`:

~~~xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
  <servers>
    <server>
      <id>nexus-thirdparty</id>
      <username>ENV_NEXUS_IMPORT_USER</username>
      <password>ENV_NEXUS_IMPORT_TOKEN</password>
    </server>
  </servers>
</settings>
~~~

Trong ví dụ này, **`ENV_NEXUS_IMPORT_USER` và `ENV_NEXUS_IMPORT_TOKEN` là chỗ giữ chỗ**, không phải cú pháp Maven tự lấy biến. Khi chạy thật, CI phải tạo file settings tạm an toàn hoặc dùng cú pháp nội suy biến mà phiên bản Maven hỗ trợ, với secret được cung cấp lúc runtime; tránh in file chứa token vào log và không commit file chứa credential thực.

| Trường | Vai trò |
| --- | --- |
| `<server><id>nexus-thirdparty</id>` | Credential Maven để publish |
| `-DrepositoryId=nexus-thirdparty` | Chọn credential có ID khớp trong settings |
| `-Durl=https://.../maven-thirdparty/` | Chọn Nexus hosted đích |
| `maven-public` | Group URL để client đọc, không phải đích publish |

Chọn quyền tối thiểu cho tài khoản importer: publish ở hosted đích; không có quyền sửa user/role, xóa repository hoặc quản trị Nexus.

**Điều kiện trước khi gọi `deploy-file`:** Maven phải resolve được bản Maven Deploy Plugin được pin và dependencies của plugin. Ở mạng air-gapped hoặc runner mới, cần chuẩn bị proxy/cache/plugin repository hợp lệ; lỗi không tải được plugin thường xảy ra trước khi Nexus nhận bất kỳ upload nào.

## 7. Trường hợp A — Vendor cung cấp JAR và POM gốc

Đây là trường hợp lý tưởng nếu vendor đã phát hành POM đúng.

~~~text
incoming/
├── vendor-parser-2.5.0.jar
└── vendor-parser-2.5.0.pom
~~~

Trước khi publish, đọc POM và kiểm tra GAV, packaging, dependencies, parent/BOM cùng thông tin vendor. Với Maven Deploy Plugin, lệnh minh họa:

~~~bash
mvn --batch-mode --settings ./ci-import-settings.xml \
  org.apache.maven.plugins:maven-deploy-plugin:3.1.3:deploy-file \
  -Dfile=./incoming/vendor-parser-2.5.0.jar \
  -DpomFile=./incoming/vendor-parser-2.5.0.pom \
  -DrepositoryId=nexus-thirdparty \
  -Durl=https://nexus.example.internal/repository/maven-thirdparty/
~~~

Giải thích:

- `-Dfile` là byte JAR cần upload.
- `-DpomFile` dùng POM gốc để giữ tọa độ và dependency metadata.
- `-DrepositoryId` ánh xạ tới `server.id` trong Maven settings.
- `-Durl` là hosted, không phải group đọc.
- Plugin được ghi rõ version trong lệnh để thuận tiện tái lập; kiểm tra bản plugin `3.1.3` có phù hợp Maven/JDK và policy trước khi chạy thực tế.

**PowerShell:** các lệnh trên dùng dấu gạch chéo ngược (backslash) ở cuối dòng theo cú pháp Bash. Trên Windows PowerShell cần gộp lệnh thành một dòng hoặc dùng cú pháp nối dòng riêng của PowerShell.

### 7.1. Điều cần đối chiếu trong POM vendor

- `groupId`, `artifactId`, `version` có đúng thông tin nhà cung cấp công bố?
- `packaging=jar` có khớp file được giao?
- `parent`, `dependencyManagement`, import BOM có thể phân giải từ các repository được phép không?
- `dependencies` và scope có phù hợp phiên bản này không?
- POM có khai báo repository/URL ngoài chính sách hoặc thông tin nhạy cảm không?
- Có cần module khác hoặc file native/classifier mà vendor chưa giao không?

Upload JAR thành công **không chứng minh POM hoặc dependency graph đã đúng**. Sau upload vẫn phải thực hiện client smoke test và test runtime.

## 8. Trường hợp B — Chỉ có JAR, không có POM

Nếu đã kiểm chứng thư viện không có dependency bắc cầu, Maven Deploy Plugin có thể tạo một POM tối thiểu:

~~~bash
mvn --batch-mode --settings ./ci-import-settings.xml \
  org.apache.maven.plugins:maven-deploy-plugin:3.1.3:deploy-file \
  -Dfile=./incoming/vendor-parser-2.5.0.jar \
  -DgroupId=vn.example.thirdparty \
  -DartifactId=vendor-parser \
  -Dversion=2.5.0 \
  -Dpackaging=jar \
  -DgeneratePom=true \
  -DrepositoryId=nexus-thirdparty \
  -Durl=https://nexus.example.internal/repository/maven-thirdparty/
~~~

Điểm cần nhớ:

- `-DgeneratePom=true` tạo metadata Maven tối thiểu theo GAV được cung cấp.
- Plugin **không phân tích JAR để suy ra dependencies** và không xác minh giấy phép.
- Nếu thư viện có dependency runtime, POM sinh tự động có thể khiến consumer bị `NoClassDefFoundError` hoặc `ClassNotFoundException`.
- Nếu tên/version sai, một Maven GAV sai sẽ được publish và có thể tồn tại lâu vì release policy không cho redeploy.

Không dùng phương án này chỉ vì vendor POM bị lỗi; hãy phân tích nguyên nhân và thẩm định metadata thay thế.

## 9. Trường hợp C — Tự viết POM có dependencies đã xác minh

Khi vendor không cung cấp POM nhưng tài liệu nêu rõ thư viện cần những dependencies nào, nhóm nhập phải xây dựng **POM đã được kiểm chứng**. Đây là công việc mô tả quan hệ phụ thuộc, không phải thao tác đổi tên file.

Ví dụ giả định vendor xác nhận `vendor-parser:2.5.0` sử dụng `org.slf4j:slf4j-api:2.0.13`, với POM đầy đủ:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>vn.example.thirdparty</groupId>
  <artifactId>vendor-parser</artifactId>
  <version>2.5.0</version>
  <packaging>jar</packaging>
  <name>Vendor Parser - Approved Internal Distribution</name>

  <dependencies>
    <dependency>
      <groupId>org.slf4j</groupId>
      <artifactId>slf4j-api</artifactId>
      <version>2.0.13</version>
    </dependency>
  </dependencies>
</project>
~~~

**Cảnh báo học thuật:** đây chỉ là ví dụ minh họa cấu trúc XML; không khẳng định một sản phẩm vendor thật sự cần SLF4J. Thay mọi dependency bằng danh sách đã kiểm tra ở phiên bản chính xác của nhà cung cấp.

Lưu POM thành `incoming/vendor-parser-2.5.0.pom` rồi dùng lệnh ở **phần 7** với `-DpomFile`. Không dùng generated POM để thay POM tự viết khi thư viện có dependencies thực sự.

### 9.1. Những metadata dễ thiếu

- **Parent POM/BOM:** nếu POM kế thừa phiên bản dependency từ parent hoặc import BOM, cần bảo đảm các POM này có thể tải từ các repository được phép.
- **Scope:** `compile`, `runtime`, `provided`, `test` không thay thế nhau; phạm vi không phù hợp có thể khiến thiếu class khi chạy hoặc đưa dependency không cần thiết đến consumer.
- **Optional/exclusions:** ảnh hưởng cách transitive dependencies được mang sang project khác.
- **Classifier/native binaries:** một thư viện có thể yêu cầu JAR `sources`, `tests` hoặc native artifact dùng cơ chế phù hợp; không giả định một JAR duy nhất luôn đầy đủ.
- **Dependency conflicts:** cùng một package bắc cầu có thể xuất hiện ở nhiều version; cần đánh giá `dependencyManagement`, Maven dependency mediation và compatibility.

### 9.2. Khi vendor gửi nhiều module

Giả sử vendor phát hành ba JAR thực sự khác module:

~~~text
vendor-api-2.5.0.jar
vendor-core-2.5.0.jar
vendor-adapters-2.5.0.jar
~~~

Mỗi module thường nên có GAV/POM riêng; nếu `vendor-adapters` cần `vendor-core`, hãy khai báo dependency đúng. Đừng đưa cả ba vào một tọa độ và hy vọng Maven tự lắp ghép classpath. Cũng không tự gắn classifier chỉ vì cả ba đến từ cùng gói ZIP: classifier phù hợp cho biến thể của **cùng một module**.

### 9.3. Chú ý thứ tự import và tính bất biến

Nếu module A có POM phụ thuộc module B, hãy kiểm tra B có sẵn hoặc import theo lộ trình để client cuối cùng resolve đầy đủ. Việc nhập sai POM vào hosted release cấm redeploy có thể đòi hỏi version điều chỉnh hoặc quy trình sửa phát hành được phê duyệt. Vì vậy phải kiểm tra POM **trước** lần publish đầu tiên.

## 10. Đọc lại qua Maven group với local cache sạch

Upload thành công chỉ là **một nửa** quy trình. Cần chứng minh một Maven client khác tải đúng GAV, JAR, POM và dependencies qua endpoint đã được phê duyệt.

### 10.1. Dùng group thay vì hosted URL trong project

Ví dụ `ci-read-settings.xml` cho CI build:

~~~xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
  <mirrors>
    <mirror>
      <id>nexus-maven-public</id>
      <mirrorOf>external:*</mirrorOf>
      <url>https://nexus.example.internal/repository/maven-public/</url>
    </mirror>
  </mirrors>
</settings>
~~~

Nếu group yêu cầu đăng nhập, cấu hình `<server>` có ID **`nexus-maven-public`** và credential đọc từ secret manager. Không dùng credential importer có quyền publish cho mọi developer/CI runner.

Mirror chuyển các repository **đã biết và khớp điều kiện** về URL group. Nó không tự bật snapshot repository hoặc khai báo các source mà Maven chưa biết; điều chỉnh profile/repository policies nếu thực sự có SNAPSHOT.

### 10.2. Kiểm tra bằng Maven Dependency Plugin

Chạy thử từ thư mục làm việc có Maven và file settings hợp lệ:

~~~bash
mvn --batch-mode --settings ./ci-read-settings.xml \
  -Dmaven.repo.local=./.m2-thirdparty-verify \
  org.apache.maven.plugins:maven-dependency-plugin:3.6.1:get \
  -Dartifact=vn.example.thirdparty:vendor-parser:2.5.0 \
  -Dtransitive=true
~~~

Lệnh sử dụng Maven local repository tạm `./.m2-thirdparty-verify` để tránh thành công giả từ bản JAR đã tồn tại trên máy. Phiên bản Maven Dependency Plugin được pin làm ví dụ; trước khi áp dụng production cần xác nhận chính sách plugin và compatibility với Maven/JDK đang dùng.

Khi `-Dtransitive=true`, Maven cũng thử phân giải các dependencies được khai báo trong POM. Điều này giúp phát hiện parent/BOM hoặc dependency bị thiếu, nhưng **chưa bảo đảm chương trình chạy đúng**. Cần một consumer project thực sự compile/test với thư viện.

### 10.3. Consumer project dùng dependency thông thường

Trong `pom.xml` của ứng dụng tiêu thụ:

~~~xml
<dependencies>
  <dependency>
    <groupId>vn.example.thirdparty</groupId>
    <artifactId>vendor-parser</artifactId>
    <version>2.5.0</version>
  </dependency>
</dependencies>
~~~

Đây là phần bên trong `<project>`, không phải toàn bộ POM. Nếu ứng dụng đã có phần tử `<dependencies>`, chỉ thêm phần tử `<dependency>` vào đó.

Kiểm tra đồ thị với một project Maven đã cấu hình:

~~~bash
mvn --batch-mode --settings ./ci-read-settings.xml \
  -Dmaven.repo.local=./.m2-consumer-test \
  dependency:tree

mvn --batch-mode --settings ./ci-read-settings.xml \
  -Dmaven.repo.local=./.m2-consumer-test \
  clean verify
~~~

Khi test, xem dependency tree, log resolve plugin và runtime smoke test. Maven build có thể vẫn thiếu native library, biến môi trường, license key hoặc class được tải qua reflection dù dependency graph hợp lệ; yêu cầu vendor cần được kiểm chứng bằng use case thực tế.

### 10.4. Đối chiếu JAR và POM bằng URL logic

Sau khi upload đúng GAV, hai đường dẫn trong group thường có dạng:

~~~text
https://nexus.example.internal/repository/maven-public/vn/example/thirdparty/vendor-parser/2.5.0/vendor-parser-2.5.0.jar

https://nexus.example.internal/repository/maven-public/vn/example/thirdparty/vendor-parser/2.5.0/vendor-parser-2.5.0.pom
~~~

Tải JAR để so SHA-256 (trong môi trường đã tạo thư mục `retrieved`):

~~~bash
curl --fail --location \
  --output ./retrieved/vendor-parser-2.5.0.jar \
  "https://nexus.example.internal/repository/maven-public/vn/example/thirdparty/vendor-parser/2.5.0/vendor-parser-2.5.0.jar"

sha256sum ./retrieved/vendor-parser-2.5.0.jar
~~~

Nếu có xác thực, dùng credential đọc được cấp an toàn; tránh đặt token trực tiếp trên dòng lệnh hoặc trong log. Cần so cả nội dung POM sau khi tải; chỉ kiểm JAR trả `200 OK` là chưa đủ để bảo đảm Maven dependency dùng được.

## 11. Khác biệt giữa Maven local install và deploy vào Nexus

Có ba cách thao tác thường bị nhầm:

| Lệnh Maven | Vị trí artifact | Tình huống sử dụng |
| --- | --- | --- |
| `install:install-file` | `~/.m2/repository` hoặc local repository đã chỉ định của máy hiện tại | Khảo sát cục bộ, không chia sẻ tới CI runner khác |
| `deploy:deploy-file` | Remote Maven repository như Nexus **hosted** | Nhập JAR/POM của vendor hoặc file độc lập |
| `deploy` | Remote repository theo `distributionManagement` của Maven project | Publish artifact do Maven build thông thường tạo ra |

Một developer dùng `install:install-file` sẽ có thể build thành công trên laptop trong khi CI runner mới vẫn báo thiếu dependency. Muốn xác minh Nexus, luôn chạy từ local cache mới hoặc runner chưa cài package và kiểm tra URL mà Maven truy cập.

### 11.1. Tại sao `systemPath` thường không phù hợp?

Ví dụ cấu hình Maven phụ thuộc một file nằm trong source tree:

~~~xml
<dependency>
  <groupId>vn.example.thirdparty</groupId>
  <artifactId>vendor-parser</artifactId>
  <version>2.5.0</version>
  <scope>system</scope>
  <systemPath>PATH_TO_LOCAL_LIB/vendor-parser-2.5.0.jar</systemPath>
</dependency>
~~~

Đây chỉ là ví dụ mô tả cơ chế; Maven yêu cầu đường dẫn hệ thống phù hợp, và cách này không cho phép Maven phân phối JAR/POM như một dependency bình thường. Với CI/CD sử dụng Nexus, hãy dùng GAV và repository chuẩn thay vì dựa vào file trên từng máy.

## 12. Quản lý quyền và tính bất biến của release

### 12.1. Phân vai rõ ràng

| Chủ thể | Quyền cần thiết | Không nên được phép |
| --- | --- | --- |
| Importer CI / platform team | Upload bản vendor đã duyệt vào `maven-thirdparty` | Quản trị toàn bộ Nexus, sửa các kho khác |
| Developer / CI reader | Đọc Maven group được chấp thuận | Upload, xóa, thay repository config |
| CI publisher nội bộ | Publish vào hosted cho artifact do công ty build | Tự sửa thư viện vendor đã duyệt |
| Administrator | Quản trị repo/role/cleanup có kiểm soát | Dùng credential admin làm secret của mọi pipeline |

Hãy kiểm tra **quyền âm tính**: tài khoản `ci-reader` có thể tải JAR nhưng phải bị từ chối nếu thử upload vào hosted; importer không thể sửa role hoặc xóa repository khác. Quyền thực tế phải được xác minh với mô hình privilege và version Nexus.

### 12.2. Release đã dùng thì không được tự ghi đè

Một GAV release nên chỉ về nội dung đã được duyệt. Nếu chính sách hosted cấm redeploy, lần upload thứ hai có thể bị từ chối. **Đây có thể là kiểm soát đúng**, không phải lý do tắt policy cho tất cả repository.

Nếu phát hiện JAR hoặc POM được import sai:

1. Xác định các consumer hiện sử dụng GAV đó, môi trường đã triển khai và checksum đã ghi nhận.
2. So sánh bản nhập với gói vendor và hồ sơ phê duyệt.
3. Chọn cách tạo revision mới/phiên bản mới hoặc quy trình sửa có kiểm soát theo chính sách tổ chức.
4. Thông báo consumer và kiểm thử thay đổi trên runner sạch.
5. Giữ lại dữ liệu cần rollback/điều tra, tránh xóa artifact vật lý trực tiếp trong blob store.

### 12.3. Tình huống lỗi mạng khi upload

Nếu Maven báo timeout ở cuối `deploy-file`, chưa thể kết luận JAR chưa được ghi vào hosted. Trước khi retry:

- Kiểm tra log Nexus và trạng thái upload của artifact.
- Dùng API hoặc URL GET được hỗ trợ để xem JAR/POM có đủ và trùng checksum chưa.
- Nếu đã đầy đủ, không nên upload lại chỉ vì client không nhận phản hồi.
- Nếu dữ liệu chưa nhất quán, điều tra và thực hiện quy trình khôi phục được hỗ trợ.
- Không tắt chính sách bất biến và không sửa trực tiếp database/blob store để “cho phép chạy lại”.

## 13. Quy trình CI/CD chuẩn cho nhập thư viện bên thứ ba

Một pipeline import có thể chia thành các cổng kiểm soát:

~~~mermaid
flowchart TD
    A["Yêu cầu nhập package từ vendor"]
    B["Xác minh license, nguồn, SHA-256 và chữ ký nếu có"]
    C["Chốt GAV, POM và dependencies"]
    D["Phê duyệt import"]
    E["CI deploy-file vào hosted"]
    F["Maven client sạch tải qua group"]
    G["So checksum, test dependency graph và runtime"]
    H["Ghi hồ sơ, retention và backup"]

    A --> B --> C --> D --> E --> F --> G --> H
~~~

**Đầu vào pipeline cần được quản lý:** file JAR/POM nguyên gốc, hash, GAV, biểu mẫu phê duyệt và version Maven plugin. Secrets được inject tại runtime. Job phải fail nếu thiếu xác minh hoặc phát hiện GAV tồn tại với checksum khác.

**Đầu ra nghiệm thu:** ghi nhận URL hosted/group, tọa độ, hash byte đã tải lại, job chạy consumer test, người phê duyệt, phiên bản vendor và kết quả bảo mật/giấy phép. Artifact phải được giữ đủ lâu để build lại và rollback theo nhu cầu thật.

### 13.1. Ví dụ pseudocode kiểm soát trạng thái

~~~text
Nhận JAR/POM đã phê duyệt
  |
  +-- SHA-256 không khớp nguồn tin cậy --> STOP
  |
  +-- POM/GAV/dependencies chưa được xác minh --> STOP
  |
  +-- GAV đã tồn tại:
  |     |
  |     +-- Byte/POM khớp hồ sơ --> xác minh, không upload thêm
  |     |
  |     +-- Byte/POM khác hồ sơ --> STOP, yêu cầu phiên bản mới
  |
  +-- GAV mới --> deploy-file tới hosted bằng tài khoản importer
  |
  +-- Pull từ group bằng runner sạch
  |
  +-- So checksum, dependency:tree, consumer smoke test
  |
  +-- Ghi kết quả, phân phối cho các dự án tiêu thụ
~~~

Mục tiêu là **tránh nhập không kiểm soát, tránh đổi byte cùng version và phát hiện sai POM trước khi nhiều project phụ thuộc**.

## 14. Xử lý sự cố

| Triệu chứng | Nguyên nhân cần phân biệt | Hướng kiểm tra |
| --- | --- | --- |
| `401 Unauthorized` lúc deploy | Credential sai/hết hạn, `server.id` khác `repositoryId` | Kiểm ID, auth realm/token, settings được Maven đọc |
| `403 Forbidden` | Tài khoản thiếu privilege publish | Kiểm quyền hosted; không chuyển sang admin chỉ để vượt lỗi |
| `400` hoặc `409` | Sai policy, sai GAV/path, asset đã tồn tại hoặc redeploy bị chặn | Xem thông báo Nexus, repository version/deployment policy |
| Không tải được Maven Deploy Plugin | Plugin chưa có trong proxy/local cache hoặc TLS/egress lỗi | Kiểm plugin repository, mirror và mạng |
| Upload xong nhưng group báo `404` | Group chưa chứa hosted, sai GAV, policy hoặc chưa có POM/JAR | Xem hosted URL, group membership và asset |
| `ClassNotFoundException` khi chạy | Thiếu dependency trong POM, sai scope hoặc cần runtime riêng | Kiểm dependency:tree, tài liệu vendor và smoke test |
| `Non-resolvable parent POM` | Parent/BOM của POM vendor chưa truy cập được | Kiểm POM gốc, upstream/hosted, parent version |
| Artifact checksum khác đầu vào | Nhập nhầm file, nguồn thay đổi hoặc GAV trùng | Đối chiếu SHA-256, hồ sơ vendor, hosted asset |
| Laptop build được, CI mới thất bại | Maven local install/cache che giấu thiếu file trong Nexus | Chạy với `maven.repo.local` riêng, xem URL thực |
| Maven đi ra Central thay vì Nexus | Mirror/settings chưa áp dụng | Kiểm `--settings`, `mirrorOf`, log resolve |
| Lỗi TLS `PKIX path building failed` | JDK truststore không tin CA/certificate chain | Sửa CA và hostname, không tắt xác minh TLS |
| Group trả JAR khác mong đợi | GAV trùng giữa hosted và proxy, cache hoặc thay member | So SHA-256, thành viên, metadata, nguồn |
| Release cần rollback không còn | Retention/cleanup xóa asset, backup thiếu | Kiểm backup, khôi phục và chính sách giữ bản |

### 14.1. Runbook khi upload thành công nhưng Maven không tìm được

1. Xác định **tọa độ GAV và URL hosted** mà lệnh `deploy-file` đã sử dụng.
2. Kiểm tra cả **JAR lẫn POM** đã tồn tại trong hosted với đường dẫn đúng.
3. Xác nhận `maven-public` chứa `maven-thirdparty`, đúng định dạng và policy.
4. Kiểm tra `settings.xml`/mirror trong đúng runner và tài khoản đọc.
5. Thử Maven với local repository riêng để tránh thành công/thất bại giả do cache.
6. Phân biệt lỗi `401/403`, `404`, `5xx`, lỗi TLS và lỗi metadata.
7. Tải byte JAR/POM qua URL GET được hỗ trợ, so checksum và chạy consumer test.
8. Ghi nguyên nhân, cách khắc phục và tác động đến phiên bản đã phát hành.

### 14.2. Runbook khi POM thiếu dependency

1. Đọc POM trên Nexus và POM/tài liệu vendor gốc.
2. Kiểm tra parent, BOM, `dependencies`, scope, optional và exclusions.
3. Chạy `dependency:tree` từ project tiêu thụ trên runner/cache sạch.
4. Xác minh mọi dependency cần thiết đều có trong hosted/proxy được phép.
5. Test tính năng thực sự gọi thư viện ở compile và runtime.
6. Nếu release POM đã sai, sửa bằng quy trình phát hành/điều chỉnh version được phê duyệt, không thay byte âm thầm tại cùng GAV.

## 15. Retention, backup và khôi phục

Một bản JAR/POM nhập vào hosted có thể là điều kiện bắt buộc để CI build lại ứng dụng hoặc triển khai bản vá. **Hosted không tự thay thế backup.**

- **Retention:** giữ các GAV còn sử dụng ở production và những phiên bản thuộc cửa sổ rollback; phân biệt release với snapshot.
- **Backup:** bảo vệ cả blob và metadata/datastore cùng cấu hình cần thiết bằng phương án được Nexus phiên bản đó hỗ trợ.
- **Restore test:** khôi phục trên môi trường cách ly, kiểm tra repository, quyền đọc, GET POM/JAR và SHA-256, sau đó chạy consumer Maven test.
- **RPO/RTO:** quy định mức mất dữ liệu và thời gian phục hồi phù hợp tác động đến pipeline.
- **Nguồn vendor:** lưu bản đầu vào và hồ sơ xác minh ở hệ thống được quản trị theo chính sách để điều tra hoặc nhập lại khi cần, tránh phụ thuộc duy nhất vào email cá nhân.

Nhớ rằng Maven group chỉ cung cấp đường đọc: **group không giữ bản sao độc lập** của JAR được upload vào hosted. Cleanup làm mất hosted release có thể khiến build lỗi dù group vẫn tồn tại và giao diện Nexus hoạt động.

## 16. Bài tập thực hành

### Bài tập 1 — Chọn proxy hay hosted

Thư viện `org.apache.commons:commons-lang3` đã có trên Maven Central được doanh nghiệp cho phép. Nhóm muốn tải JAR rồi tự upload hosted vì “như vậy không phụ thuộc Internet”.

**Câu hỏi:** nên khảo sát giải pháp nào trước? Khi nào hosted vẫn hợp lý?

*Gợi ý:* Maven proxy là lựa chọn thường phù hợp khi có upstream chính thức được phép; cache chỉ hỗ trợ những nội dung đã có, không tự bảo đảm offline cho mọi version. Hosted dùng cho artifact riêng/không có upstream được phép hoặc bản phân phối nội bộ cần kiểm soát, với thẩm định nguồn và giấy phép.

### Bài tập 2 — Chọn GAV

Vendor giao `ledger-connector-4.2.1.jar`, có SHA-256 nhưng không có Maven GAV. Công ty quản lý namespace `vn.example.thirdparty`.

**Yêu cầu:** đề xuất GAV và đường dẫn Maven; nêu ít nhất bốn bước trước khi publish.

*Đáp án tham khảo:* `vn.example.thirdparty:ledger-connector:4.2.1`; asset path `vn/example/thirdparty/ledger-connector/4.2.1/ledger-connector-4.2.1.jar`. Kiểm nguồn, license, checksum, dependency/POM, quyền, hosted policy rồi mới upload.

### Bài tập 3 — Generated POM thiếu dependencies

Một team dùng `-DgeneratePom=true` nhập JAR. `dependency:get` thành công, nhưng ứng dụng chạy lỗi `NoClassDefFoundError`.

**Câu hỏi:** nguyên nhân nào khả dĩ và làm sao khắc phục?

*Đáp án tham khảo:* POM tối thiểu không có dependencies; local classpath cũ có thể đã che giấu thiếu file. Kiểm tài liệu vendor, POM, dependency tree và runtime. Biên soạn POM đúng rồi phát hành phiên bản điều chỉnh có kiểm soát nếu GAV cũ đã dùng.

### Bài tập 4 — Sai `repositoryId`

Maven settings có `server.id=maven-thirdparty`, trong khi `deploy-file` gọi `-DrepositoryId=nexus-thirdparty`; Nexus trả lỗi auth.

**Yêu cầu:** xác định sai ở đâu.

*Đáp án tham khảo:* Maven chọn credential theo `repositoryId` khớp `server.id`; phải sửa ID cho thống nhất và bảo đảm secret được nạp an toàn. Nexus repository name không tự động làm Maven chọn server credential.

### Bài tập 5 — Cùng version nhưng checksum khác

Vendor gửi bản `2.5.0` mới có SHA-256 khác artifact `2.5.0` đang được 20 dự án sử dụng. Importer đề nghị tắt Disable redeploy.

**Câu hỏi:** cần thực hiện gì trước?

*Đáp án tham khảo:* Dừng import, xác minh nguồn và lý do byte khác; thống kê consumer, chọn version/revision có phê duyệt, chạy regression test và giữ hồ sơ. Ghi đè cùng GAV có thể khiến những runner khác nhau tải các byte khác nhau.

### Bài tập 6 — Khôi phục sau mất dữ liệu

Nhóm đã backup một file JAR nhưng không có POM, metadata/datastore hay cấu hình repository. Nexus được cài lại với group đọc cũ.

**Câu hỏi:** vì sao build chưa chắc hoạt động? Cần cải thiện gì?

*Đáp án tham khảo:* JAR đơn lẻ không tự tái lập mapping GAV, POM/dependencies và quyền. Cần backup nhất quán Nexus theo quy trình được hỗ trợ, restore thử và tải artifact qua group, so hash và consumer test.

## 17. Checklist nghiệm thu

| Điều cần xác minh | Bằng chứng nên có |
| --- | --- |
| Nguồn | Vendor, kênh giao, bản phát hành, SHA-256/chữ ký khi có |
| Giấy phép | Quyền phân phối và sử dụng nội bộ đã xác nhận |
| GAV | Group/artifact/version/packaging/classifier chính xác, không trùng mâu thuẫn |
| POM | POM gốc hoặc POM tự soạn được kiểm tra; dependencies đầy đủ |
| Hosted | `maven-thirdparty` có version/layout/deploy policy phù hợp |
| Credential | `repositoryId` khớp `server.id`, secret không nằm trong Git |
| Đường đọc | Maven group chứa hosted và CI thật sự dùng mirror URL |
| Toàn vẹn | Hash byte JAR tải lại khớp bản đã duyệt |
| Dependency graph | Project tiêu thụ resolve POM và transitive dependencies từ local cache sạch |
| Runtime | Smoke test thực sự gọi thư viện thành công |
| Phân quyền | Reader không thể upload; importer không có quyền admin |
| Bất biến | Một GAV release không bị thay byte tùy tiện |
| CI/CD | Import có phê duyệt, job/test và hồ sơ truy xuất |
| Retention | Không xóa bản đang dùng hoặc còn trong cửa sổ rollback |
| Backup/restore | Có diễn tập khôi phục JAR/POM và kiểm chứng qua Maven client |
| Ownership | Có nhóm chịu trách nhiệm vendor update, lỗ hổng và nâng cấp |

## 18. Tổng kết

**Đưa một JAR bên thứ ba vào Nexus Maven hosted là một hoạt động phát hành có kiểm soát, gồm xác minh nguồn, chọn đúng GAV và cung cấp POM phản ánh dependency thật.** Khi vendor có POM hợp lệ, nên nhập cùng JAR bằng `deploy:deploy-file` với `-DpomFile`. Nếu chỉ có JAR không có dependencies bắc cầu, có thể sử dụng generated POM; nếu thư viện cần dependencies, phải tự xây POM đã kiểm chứng.

Luồng điển hình là **publish vào Maven hosted** bằng một tài khoản importer riêng, **đọc qua Maven group** trên developer/CI và kiểm tra lại từ local cache sạch. Đối chiếu checksum JAR/POM, chạy dependency resolution và consumer test, rồi bảo vệ release bằng chính sách bất biến, retention và backup có thử restore. Khi làm đúng các bước này, thư viện bên thứ ba trở thành một dependency có thể quản lý, tái lập và kiểm toán trong chuỗi CI/CD.
