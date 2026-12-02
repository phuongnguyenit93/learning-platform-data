# Kiểm tra POM, JAR, sources và Javadoc sau khi xuất bản lên Nexus Repository

## 1. Mục tiêu và bối cảnh

Trong chuỗi build và phát hành, lệnh `mvn deploy` báo **BUILD SUCCESS** chỉ là bước đầu. Đội DevOps cần biết chính xác những gì đã được ghi vào **Sonatype Nexus Repository**, bản tải qua repository của người dùng có đúng phiên bản và byte hay không, và liệu Maven consumer có thể sử dụng được artifact đó. Bài học thuộc chương **Kho Maven**, hướng dẫn quy trình xác minh **POM, JAR chính, sources JAR và Javadoc JAR sau khi publish**.

Sau bài học, người học có thể:

1. Xác định bộ tệp bắt buộc theo GAV, packaging và tiêu chuẩn release.
2. Xem từng asset qua Nexus Browse, Search và REST Search API; phân biệt component với asset.
3. Dùng HTTP GET kiểm tra byte, SHA-256 và nội dung thực của POM/JAR/sources/Javadoc.
4. Kiểm tra bằng Maven từ local repository sạch qua đường đọc Group, tách biệt với đích publish Hosted.
5. Đọc metadata SNAPSHOT và xây bước xác minh tự động trước khi chuyển artifact tới các môi trường tiếp theo.
6. Chẩn đoán lỗi thiếu classifier, thiếu quyền, sai Group members, corrupt file hoặc lỗi metadata/cache.

Trong mô hình quản lý artifact, **Hosted** là nơi CI ghi bản phát hành; **Proxy** cache Maven Central hoặc upstream khác; **Group** gom những nguồn được phép để developer/CI tải qua một URL. Quy trình kiểm tra cần xác nhận **cả Hosted và Group**, cùng với quyền truy cập, chính sách retention, backup và khả năng truy vết bản build.

> **Phân biệt phạm vi:** đủ file và checksum khớp giúp xác minh xuất bản và phân phối đúng byte. Điều đó chưa bảo đảm phần mềm an toàn hoặc chức năng đúng; chất lượng mã cần test report, scan bảo mật, SBOM, ký số hoặc provenance khi tổ chức yêu cầu.

## 2. Lập danh mục artifact kỳ vọng trước khi kiểm tra

Giả sử dự án publish thư viện Java:

```text
groupId    = com.acme.billing
artifactId = invoice-client
version    = 2.7.4
packaging  = jar
```

Hai endpoint minh họa:

```text
Publish: https://nexus.example.internal/repository/maven-releases/
Consume: https://nexus.example.internal/repository/maven-public/
```

Theo chính sách phát hành ví dụ, thư viện phải có:

| Asset | Classifier | Extension | Mục đích | Yêu cầu |
|---|---|---|---|---|
| `invoice-client-2.7.4.pom` | Không | `pom` | Metadata Maven, tọa độ, dependency graph | Bắt buộc |
| `invoice-client-2.7.4.jar` | Không | `jar` | Class và resource dùng lúc biên dịch/chạy | Bắt buộc với `packaging=jar` |
| `invoice-client-2.7.4-sources.jar` | `sources` | `jar` | Mã nguồn cho IDE, debug và tra cứu | Nếu release policy yêu cầu |
| `invoice-client-2.7.4-javadoc.jar` | `javadoc` | `jar` | Tài liệu Java API HTML đã đóng gói | Nếu release policy yêu cầu |

`sources` và `javadoc` là **classifier**, trong khi cả hai tệp đều có **extension `jar`**. Cùng với POM và JAR chính, chúng thuộc **một GAV**: `com.acme.billing:invoice-client:2.7.4`. Trong Nexus, [component Maven được nhận diện theo GAV](https://help.sonatype.com/en/nexus-repository-component-definitions.html), còn POM, JAR và các tệp đính kèm là **nhiều asset**. Một dòng kết quả Search ở cấp component không thể thay thế việc kiểm kê từng asset.

**Không yêu cầu JAR chính cho mọi module.** Parent POM hoặc BOM có `packaging=pom` thường chỉ xuất bản POM; WAR, ZIP và các package đặc thù có tập asset khác. Bộ kiểm thử phải đọc **packaging** và quy định của chính dự án thay vì chỉ đếm tệp.

### Chuyển GAVCE thành đường dẫn Maven

Maven Repository Layout:

```text
<groupId đổi dấu chấm thành />/<artifactId>/<version>/
    <artifactId>-<version>[-<classifier>].<extension>
```

Với release `2.7.4`, đường dẫn tương ứng:

```text
com/acme/billing/invoice-client/2.7.4/
├── invoice-client-2.7.4.pom
├── invoice-client-2.7.4.jar
├── invoice-client-2.7.4-sources.jar
└── invoice-client-2.7.4-javadoc.jar
```

URL tải tệp từ Hosted:

```text
https://nexus.example.internal/repository/maven-releases/com/acme/billing/invoice-client/2.7.4/invoice-client-2.7.4-sources.jar
```

Chỉ đổi `maven-releases` thành `maven-public` nếu Group được cấu hình để đọc artifact từ Hosted này. Không tự suy rằng Group đã có member hoặc quyền đọc chỉ vì Hosted tồn tại.

```mermaid
flowchart LR
    CI["CI publish"] -->|"POM/JAR/sources/Javadoc"| H["Maven Hosted"]
    Q["Verifier"] -->|"Browse, Search API, GET"| H
    CLIENT["Maven consumer"] -->|"Resolve GAV + classifier"| G["Maven Group"]
    G --> H
    G --> P["Maven Proxy"]
    P --> U["Maven Central / upstream"]
```

## 3. Thu thập bằng chứng từ job publish

Trước khi mở UI, xác nhận CI thật sự publish đúng bản dự kiến:

| Cần ghi | Nguồn | Điều có thể phát hiện |
|---|---|---|
| `groupId`, `artifactId`, `version`, `packaging` | POM/effective POM của chính job | Publish nhầm module hoặc version |
| Target Hosted | `distributionManagement` và Maven deploy log | Ghi vào snapshots thay vì releases hoặc URL khác |
| Bốn file cần publish | Log tạo artifact, danh sách file ở `target/` | Sources/Javadoc chưa được tạo hoặc attach |
| CI job ID, Git commit | Thông tin phiên build | Khó truy vết bản publish |
| SHA-256 gốc | Manifest từ **file CI thực sự upload** | File tải về sai hoặc bị thay đổi sau publish |
| Build/test result | Build log, test report | Build không kiểm thử hoặc bỏ qua lỗi Javadoc |

Trên máy producer, một cách kiểm tra tệp đã tạo:

```bash
mvn -B clean verify
find target -maxdepth 1 -type f -name 'invoice-client-2.7.4*' -print
```

Chạy trong đúng module Maven; `verify` tạo/kiểm tra artifact theo lifecycle nhưng **không tự upload lên Nexus**. Publish thực tế thường chạy `mvn deploy` và cần cấu hình `distributionManagement`/server credentials. Nếu sources/Javadoc không hiện trong `target/`, cần kiểm tra plugin producer trước khi quy trách nhiệm cho Nexus.

Apache Maven xác nhận [Source Plugin `jar-no-fork`](https://maven.apache.org/plugins/maven-source-plugin/jar-no-fork-mojo.html) mặc định tạo classifier `sources` và attach artifact; [Javadoc Plugin `jar`](https://maven.apache.org/plugins/maven-javadoc-plugin/jar-mojo.html) mặc định classifier `javadoc` và attach artifact. Chỉ tạo file trong `target/` nhưng không attach trước phase `deploy` có thể làm Nexus không nhận được classifier đó.

## 4. Kiểm tra trực tiếp trong giao diện Nexus

Tùy bản Nexus Repository, đường dẫn menu Browse, Repositories và Search có thể khác nhau. Trên **đúng instance**:

1. Chọn repository **Hosted** dùng để publish, ví dụ `maven-releases`; kiểm tra format `maven2` và online.
2. Duyệt `com/acme/billing/invoice-client/2.7.4/` trong Browse, hoặc Search theo group, artifact và version.
3. Mở **component** theo GAV rồi xem danh sách **assets** thực sự thuộc component đó.
4. Đối chiếu từng asset `.pom`, `.jar`, `-sources.jar`, `-javadoc.jar` với tiêu chuẩn release.
5. Kiểm tra `path`, `downloadUrl`, `size` và checksum nếu UI/API trả về; lưu báo cáo asset nào thiếu.
6. Mở Group mà ứng dụng sẽ dùng; kiểm tra member và thử đọc những file tương tự.
7. Lưu bằng chứng về repository, GAV, Nexus build, người kiểm tra và thời điểm, nhưng không ghi lại password hoặc token.

Không nhầm “có một **component**” với “chỉ có một **file**”, hoặc “có GAV” với “đủ cả bốn file”. Nếu không tìm thấy ở Group nhưng Hosted có đủ asset, hướng điều tra là **Group members, thứ tự, quyền và metadata/cache**.

Không sửa trực tiếp blob store/database để thêm nguồn hoặc tài liệu. Nếu artifact thiếu, quay về producer/plugin hoặc thực hiện sửa phát hành theo quy trình đã duyệt; một release bất biến có thể yêu cầu **version mới**.

## 5. Kiểm kê asset bằng Nexus REST Search API

Trên Nexus Repository 3 hỗ trợ Search API, thông thường có:

```text
GET /service/rest/v1/search
GET /service/rest/v1/search/assets
```

Theo [Sonatype Search API](https://help.sonatype.com/en/search-api.html), endpoint thứ nhất tìm **component**, endpoint thứ hai tìm **asset**, thường có trường `path`, `downloadUrl`, `checksum`. Cả hai hỗ trợ phân trang, nên phải xem `continuationToken` trước khi khẳng định không có file.

### Truy vấn theo Hosted và GAV

```bash
export NEXUS_URL='https://nexus.example.internal'
export NEXUS_READ_USER='release-auditor'

curl --fail --silent --show-error \
  --user "$NEXUS_READ_USER" \
  --get "$NEXUS_URL/service/rest/v1/search/assets" \
  --data-urlencode 'repository=maven-releases' \
  --data-urlencode 'group=com.acme.billing' \
  --data-urlencode 'name=invoice-client' \
  --data-urlencode 'version=2.7.4' |
  jq -r '.items[] | [.path, (.checksum.sha256 // "n/a"), .downloadUrl] | @tsv'
```

`curl --user "$NEXUS_READ_USER"` với chỉ username sẽ yêu cầu password tương tác khi chạy từ terminal thích hợp. Trong CI, dùng secret manager và cơ chế credential không tương tác được phê duyệt; **không viết mật khẩu vào query string, shell history hoặc log**.

Ví dụ bốn path dự kiến (chỉ minh họa):

```text
com/acme/billing/invoice-client/2.7.4/invoice-client-2.7.4.pom
com/acme/billing/invoice-client/2.7.4/invoice-client-2.7.4.jar
com/acme/billing/invoice-client/2.7.4/invoice-client-2.7.4-sources.jar
com/acme/billing/invoice-client/2.7.4/invoice-client-2.7.4-javadoc.jar
```

Response tổng quát:

```json
{
  "items": [
    {
      "repository": "maven-releases",
      "format": "maven2",
      "path": "com/acme/billing/invoice-client/2.7.4/invoice-client-2.7.4.jar",
      "checksum": {"sha256": "<example-sha256>"},
      "downloadUrl": "https://nexus.example.internal/repository/maven-releases/com/acme/billing/invoice-client/2.7.4/invoice-client-2.7.4.jar"
    }
  ],
  "continuationToken": null
}
```

Đây là **mẫu rút gọn**, không phải response thực tế. Nếu `continuationToken` khác `null`, tiếp tục gọi cùng endpoint với token cho tới hết. Lọc thêm GAV, path hoặc classifier trong client khi cần và đối chiếu API/Swagger trên **đúng bản Nexus**: một số chi tiết Search thay đổi theo release.

Mỗi GAV có thể có thêm file signature hoặc checksum, nên **đếm chính xác bốn asset** không phải tiêu chí tổng quát. Đúng hơn là **bốn loại bắt buộc phải hiện diện** theo chính sách dự án.

## 6. Tải artifact bằng HTTP GET để xác minh truy cập

API/Search cho thấy metadata; cần một lượt tải **byte thực** từ Hosted:

```bash
mkdir -p verify-maven-release
cd verify-maven-release

export NEXUS_URL='https://nexus.example.internal'
export NEXUS_READ_USER='release-auditor'
export MAVEN_PATH='com/acme/billing/invoice-client/2.7.4'

for name in \
  invoice-client-2.7.4.pom \
  invoice-client-2.7.4.jar \
  invoice-client-2.7.4-sources.jar \
  invoice-client-2.7.4-javadoc.jar
do
  curl --fail --location --silent --show-error \
    --user "$NEXUS_READ_USER" \
    --output "$name" \
    "$NEXUS_URL/repository/maven-releases/$MAVEN_PATH/$name" || exit 1
done
```

Đây là kiểm thử dành cho một dự án **yêu cầu cả bốn file**. Với BOM POM-only hoặc dự án không cam kết sources/Javadoc, điều chỉnh danh sách. Để kiểm tra trải nghiệm developer, thử lại URL qua `maven-public` từ mạng và danh tính **chỉ có quyền read**.

`401` có thể là chưa xác thực; `403` thường là thiếu quyền; `404` có thể là sai GAV/path, thiếu file, sai Group member hoặc lỗi route/proxy. Trước khi đánh giá tệp thiếu, so cùng đường dẫn trên Hosted và Group, và kiểm tra bằng đúng tài khoản. Đừng kết luận dựa riêng vào `curl -I` (HEAD); **GET lưu file** cung cấp bằng chứng rõ hơn về khả năng truy xuất và nội dung.

## 7. Đối chiếu checksum với bản CI đã publish

Sau khi tải:

```bash
sha256sum invoice-client-2.7.4.pom
sha256sum invoice-client-2.7.4.jar
sha256sum invoice-client-2.7.4-sources.jar
sha256sum invoice-client-2.7.4-javadoc.jar
```

Trên macOS có thể dùng `shasum -a 256 file.jar`; trên Windows dùng `Get-FileHash -Algorithm SHA256 file.jar`. So SHA-256 tải từ Nexus với **digest do CI tạo từ file đã upload**, hoặc kiểm tra nhất quán với checksum API. Lưu chính xác thuật toán dùng để so sánh. Nếu checksum từ Nexus chỉ có SHA-1, việc khớp SHA-1 **chưa phải bằng chứng nguồn gốc tin cậy**; dùng SHA-256 và chữ ký/attestation theo yêu cầu bảo mật.

| So sánh | Kết luận được phép | Giới hạn |
|---|---|---|
| File CI vs file tải từ Hosted | Byte được lưu/truyền đúng theo nguồn CI đã ghi | Không chứng minh CI hay source đáng tin cậy |
| File tải vs checksum Search API | Asset response nhất quán với metadata Nexus | Không thay chữ ký độc lập |
| Hosted vs Group | Group trả đúng bytes của Hosted tại thời điểm kiểm tra | Group có thể có member khác chứa cùng GAV |
| Hash release cũ vs mới trên cùng GAVCE | Phát hiện version bị thay bytes | Cần lưu digest phiên trước an toàn |

Nếu hash không khớp, kiểm tra lại GAV, classifier, repository, pipeline đã **rebuild** tệp sau lúc tạo manifest hay chưa, Group member priority và deployment policy. Hai build riêng từ cùng mã nguồn **không nhất thiết byte-identical** nếu timestamp, archive order hoặc build environment khác nhau. Đừng tự sửa file production để cho khớp.

## 8. Kiểm tra POM đã publish

Tệp `.pom` là **Maven Project Object Model** ở dạng XML. Ví dụ rút gọn:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0">
  <modelVersion>4.0.0</modelVersion>
  <groupId>com.acme.billing</groupId>
  <artifactId>invoice-client</artifactId>
  <version>2.7.4</version>
  <packaging>jar</packaging>
  <dependencies>
    <dependency>
      <groupId>org.slf4j</groupId>
      <artifactId>slf4j-api</artifactId>
      <version>2.0.17</version>
    </dependency>
  </dependencies>
</project>
```

Version dependency chỉ mang tính **minh họa**. Các tiêu chí kiểm tra:

1. Nội dung thực sự là **XML Maven hợp lệ**, không phải trang HTML `401/403` hoặc error proxy lưu với tên `.pom`.
2. Effective `groupId`, `artifactId` và `version` đúng bản phát hành. POM có thể **kế thừa** groupId/version từ parent nên không nhất thiết khai báo đủ ba tag trực tiếp.
3. `packaging` khớp loại project; ví dụ `pom` cho BOM/parent, `jar` cho thư viện.
4. Dependency, exclusions, optional flags, parent/BOM và thuộc tính phát hành phù hợp với source/tag đã publish.
5. Parent POM hoặc dependency bắc cầu cần thiết có thể tải bằng Maven consumer, kể cả khi network/role đi qua Nexus Group.
6. POM không chứa secret hoặc đường dẫn nội bộ không được phép công bố.

Chỉ xem POM từ nhánh Git hiện tại **chưa đủ**, vì file ở nhánh main có thể đã thay đổi sau release. Hãy xem **POM tải từ Nexus** và đối chiếu với project model của đúng CI job.

## 9. Kiểm tra JAR chính

JAR là archive ZIP có thể chứa Java bytecode, resources, `META-INF/MANIFEST.MF` và metadata build. Dùng tiện ích `jar` đi kèm JDK:

```bash
jar tf invoice-client-2.7.4.jar
```

Đầu ra **minh họa**:

```text
META-INF/
META-INF/MANIFEST.MF
com/acme/billing/InvoiceClient.class
com/acme/billing/InvoiceRequest.class
com/acme/billing/InvoiceResponse.class
```

**Các câu hỏi cần trả lời:**

- Archive có mở và liệt kê được không? Nếu `jar tf` lỗi, kiểm tra checksum, cấu trúc ZIP và khả năng file tải về thật ra là HTML error page.
- Những class và resource công khai quan trọng của thư viện có hiện diện không? Nếu project chỉ sinh JAR vài byte hoặc rỗng ngoài dự kiến, phải kiểm tra Maven Jar Plugin và build lifecycle.
- Có vô tình đóng gói `.env`, private key, credentials hoặc source nội bộ nhạy cảm không? Cần quy tắc kiểm tra trước publish.
- Có manifest attribute, `module-info.class`, service provider configuration hoặc multi-release layout khi dự án yêu cầu không? **Không bắt buộc mọi library JAR có `Main-Class`**.
- Một consumer thật có thể import class và resolve dependency transitive không? File mở được không thay thế kiểm thử compile/test.

Có thể kiểm tra tính hợp lệ của ZIP bằng `unzip -t invoice-client-2.7.4.jar` nếu máy có `unzip`. Thực hiện mọi thao tác trên **file tải xuống**, không sửa archive nằm trong Nexus.

## 10. Kiểm tra sources JAR

Source JAR mang classifier `sources`, thường chứa `.java`, các tài nguyên mã nguồn hoặc mã sinh tự động:

```bash
jar tf invoice-client-2.7.4-sources.jar
```

Ví dụ:

```text
META-INF/
META-INF/MANIFEST.MF
com/acme/billing/InvoiceClient.java
com/acme/billing/InvoiceRequest.java
com/acme/billing/InvoiceResponse.java
```

Với dự án Kotlin/Scala, tệp nguồn có thể mang phần mở rộng `.kt`/`.scala`; không đặt tiêu chí “phải có `.java`” cho mọi thư viện JVM. Xác minh sources thực sự đại diện cho **đúng commit/version** của JAR chính, không chứa secret, không nhầm test sources với main sources và IDE có thể tải source artifact qua Group.

### Tạo sources JAR nếu publisher chưa làm

Tại project Maven producer, một cấu hình tiêu biểu dùng Maven Source Plugin:

```xml
<build>
  <plugins>
    <plugin>
      <groupId>org.apache.maven.plugins</groupId>
      <artifactId>maven-source-plugin</artifactId>
      <version>3.4.0</version>
      <executions>
        <execution>
          <id>attach-sources</id>
          <phase>verify</phase>
          <goals>
            <goal>jar-no-fork</goal>
          </goals>
        </execution>
      </executions>
    </plugin>
  </plugins>
</build>
```

Mục tiêu `jar-no-fork` đóng gói và **attach** source archive; classifier mặc định là `sources`. Bind vào `verify` giúp attached artifact có sẵn trước `deploy`. Version plugin ở ví dụ dựa trên [tài liệu chính thức](https://maven.apache.org/plugins/maven-source-plugin/jar-no-fork-mojo.html); với dự án cụ thể, hãy dùng phiên bản plugin được phê duyệt và tương thích toolchain.

**Một lỗi rất thường gặp:** job chạy `mvn deploy` xong mới chạy `mvn source:jar`. Lệnh thứ hai có thể tạo file ở local build directory nhưng không làm file đó xuất hiện tự động trong Nexus. Cần tổ chức mục tiêu attach **trước deploy** hoặc dùng cách deploy attached artifacts được hỗ trợ, đúng chính sách bất biến release.

## 11. Kiểm tra Javadoc JAR

Javadoc JAR mang classifier `javadoc` và lưu các trang HTML API được Javadoc Tool sinh ra:

```bash
jar tf invoice-client-2.7.4-javadoc.jar
```

Ví dụ một phần cấu trúc:

```text
index.html
allclasses-index.html
com/acme/billing/InvoiceClient.html
com/acme/billing/package-summary.html
```

Tên file trang có thể thay đổi theo JDK, phiên bản Javadoc Plugin và cấu hình build; kiểm tra **có HTML và trang của API trọng yếu**, không áp đặt tuyệt đối tất cả đường dẫn trên. Cần xem:

1. Archive mở được, không phải file placeholder hoặc HTML báo lỗi.
2. Có trang Javadoc cho package/class thuộc public API đã cam kết.
3. Nội dung là của đúng phiên bản/commit đã publish, không phải tài liệu cũ.
4. Không vô tình công bố tài liệu chứa thông tin bí mật hoặc API nội bộ bị hạn chế.
5. Không bỏ qua lỗi tạo Javadoc chỉ để qua pipeline; những cảnh báo được phép phải theo policy.
6. IDE và người dùng có quyền read có thể tải `:jar:javadoc` qua Maven Group.

### Gắn Javadoc vào lifecycle Maven

```xml
<build>
  <plugins>
    <plugin>
      <groupId>org.apache.maven.plugins</groupId>
      <artifactId>maven-javadoc-plugin</artifactId>
      <version>3.12.0</version>
      <executions>
        <execution>
          <id>attach-javadoc</id>
          <phase>verify</phase>
          <goals>
            <goal>jar</goal>
          </goals>
        </execution>
      </executions>
    </plugin>
  </plugins>
</build>
```

Theo [Maven Javadoc Plugin `javadoc:jar`](https://maven.apache.org/plugins/maven-javadoc-plugin/jar-mojo.html), classifier mặc định là `javadoc` và `attach=true`. Chọn phiên bản plugin phù hợp JDK/Maven, cấu hình doclint và scope của public API. Nếu Javadoc không có trong Hosted, kiểm tra **log producer + file đính kèm + phase deploy** trước khi điều tra Group.

## 12. Kiểm thử bằng Maven client thật qua Group

HTTP GET đúng byte chưa chứng minh Maven consumer resolve đúng **GAV + type/classifier**. Tạo file Maven settings dùng **Group** của Nexus:

```xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
  <mirrors>
    <mirror>
      <id>nexus-mirror</id>
      <mirrorOf>*</mirrorOf>
      <url>https://nexus.example.internal/repository/maven-public/</url>
    </mirror>
  </mirrors>
</settings>
```

Khi Group yêu cầu xác thực, tạo cấu hình server có `id` khớp `nexus-mirror` và cung cấp mật khẩu/token từ nơi quản lý secrets. File XML trên chỉ là ví dụ, không chứa thông tin đăng nhập. Một tổ chức có nhiều repository cần rà soát `mirrorOf=*` và quy tắc ngoại lệ riêng.

### 12.1. Test JAR chính, POM, sources và Javadoc

Theo [Maven Dependency Plugin](https://maven.apache.org/plugins/maven-dependency-plugin/get-mojo.html), mục tiêu `dependency:get` nhận:

```text
groupId:artifactId:version[:packaging[:classifier]]
```

Với thư viện ví dụ:

```bash
# Thư mục .m2-verify phải mới/chưa có artifact đã cache.
mvn -s ./settings-verify.xml -U \
  -Dmaven.repo.local=./.m2-verify \
  org.apache.maven.plugins:maven-dependency-plugin:3.11.0:get \
  -Dartifact=com.acme.billing:invoice-client:2.7.4:jar \
  -Dtransitive=false

mvn -s ./settings-verify.xml -U \
  -Dmaven.repo.local=./.m2-verify \
  org.apache.maven.plugins:maven-dependency-plugin:3.11.0:get \
  -Dartifact=com.acme.billing:invoice-client:2.7.4:pom \
  -Dtransitive=false

mvn -s ./settings-verify.xml -U \
  -Dmaven.repo.local=./.m2-verify \
  org.apache.maven.plugins:maven-dependency-plugin:3.11.0:get \
  -Dartifact=com.acme.billing:invoice-client:2.7.4:jar:sources \
  -Dtransitive=false

mvn -s ./settings-verify.xml -U \
  -Dmaven.repo.local=./.m2-verify \
  org.apache.maven.plugins:maven-dependency-plugin:3.11.0:get \
  -Dartifact=com.acme.billing:invoice-client:2.7.4:jar:javadoc \
  -Dtransitive=false
```

**Vì sao dùng local repository mới?** Nếu `~/.m2/repository` đã cache sẵn artifact, Maven có thể thành công mà không hề truy cập Nexus. `-U` hỗ trợ cập nhật kiểm tra metadata, đặc biệt SNAPSHOT, nhưng không thay thế việc dùng cache mới khi cần xác nhận download thực.

Khi plugin chưa có trong Maven cache, Maven cũng phải resolve bản thân Dependency Plugin và các dependency của nó; lỗi ở bước này khác với việc thiếu `invoice-client`. Nên chọn plugin version cố định được phép dùng trong tổ chức, sau đó xem log URL để xác nhận request đi qua Nexus Group.

`-Dtransitive=false` chỉ tải tệp chỉ định. Với tiêu chí đầy đủ, chạy thêm một **consumer module thật** dùng dependency bình thường:

```xml
<dependency>
  <groupId>com.acme.billing</groupId>
  <artifactId>invoice-client</artifactId>
  <version>2.7.4</version>
</dependency>
```

Chạy `mvn -s ./settings-verify.xml test` trong consumer có code import một public class. Điều này phát hiện POM thiếu/mô tả sai dependency bắc cầu, repository không cho tải parent/BOM và một số lỗi API/bytecode mà `jar tf` chưa phát hiện.

### 12.2. Kiểm tra khác nhau giữa Hosted và Group

Nếu lệnh Maven qua Group trả `404` nhưng GET trực tiếp Hosted thành công:

- Kiểm tra Group có chứa **Hosted repo** đúng không, và thành viên đứng trước có trùng GAV khác byte không.
- Kiểm tra account chỉ đọc có quyền trên **đường Group** không; quyền qua Group không nhất thiết giống quyền trực tiếp vào Hosted.
- Kiểm tra mirror settings, endpoint và local cache.
- Kiểm tra lỗi proxy/upstream hoặc negative cache nếu Group có Proxy member.

**Không đổi sang user `admin` để làm thử nghiệm thay cho việc kiểm tra role thực tế**: như vậy sẽ che khuất lỗi quyền của consumer.

## 13. Riêng với SNAPSHOT: baseVersion, metadata và timestamp

Đối với `invoice-client:2.8.0-SNAPSHOT`, Maven có thể lưu các file với timestamped version:

```text
com/acme/billing/invoice-client/2.8.0-SNAPSHOT/
├── maven-metadata.xml
├── invoice-client-2.8.0-20261130.040512-3.pom
├── invoice-client-2.8.0-20261130.040512-3.jar
├── invoice-client-2.8.0-20261130.040512-3-sources.jar
└── invoice-client-2.8.0-20261130.040512-3-javadoc.jar
```

Timestamp chỉ minh họa. `baseVersion` là `2.8.0-SNAPSHOT`; `resolvedVersion` có thể là `2.8.0-20261130.040512-3`. Maven dùng `maven-metadata.xml` để xác định bản snapshot, không đoán file mới nhất bằng sắp xếp tên:

```xml
<versioning>
  <snapshot>
    <timestamp>20261130.040512</timestamp>
    <buildNumber>3</buildNumber>
  </snapshot>
  <snapshotVersions>
    <snapshotVersion>
      <extension>jar</extension>
      <value>2.8.0-20261130.040512-3</value>
    </snapshotVersion>
    <snapshotVersion>
      <classifier>sources</classifier>
      <extension>jar</extension>
      <value>2.8.0-20261130.040512-3</value>
    </snapshotVersion>
  </snapshotVersions>
</versioning>
```

Đoạn XML chỉ là một phần ví dụ, có thể còn entry POM và Javadoc. Quy trình kiểm tra SNAPSHOT:

1. Chọn đúng **Hosted snapshots** và version logic `2.8.0-SNAPSHOT`.
2. Đọc `maven-metadata.xml`, lấy giá trị snapshot cho từng **classifier + extension** tương ứng.
3. Xác nhận các file timestamped thực tồn tại, tải được và có checksum đúng **CI build ID**.
4. Dùng Maven local cache mới cùng update policy được duyệt để xem consumer resolve phiên snapshot nào.
5. Đối chiếu retention/cleanup: một snapshot có thể bị dọn theo policy sau thời gian nhất định.

Với SNAPSHOT, chỉ ghi `2.8.0-SNAPSHOT` vào báo cáo là chưa đủ để tái lập; nên lưu thêm timestamp, build number, repository, checksum và job ID. Đối với release cần tính bất biến, ưu tiên version cố định và kiểm soát chính sách redeploy.

## 14. Xử lý sự cố sau khi publish

| Triệu chứng | Cần điều tra | Cách xử lý |
|---|---|---|
| BUILD SUCCESS nhưng thiếu `-sources.jar` | Source Plugin chưa chạy hoặc chưa attach; profile không bật | Kiểm tra effective POM và log tạo source; sửa producer trước publish |
| Thiếu `-javadoc.jar` | Javadoc Plugin không chạy, bị skip hoặc lỗi doclint/JDK | Kiểm tra plugin, version và log; tạo/attach trước deploy |
| Có POM nhưng không có JAR | `packaging=pom` hợp lệ hoặc JAR chính chưa được tạo | Xem packaging; với BOM/parent không đòi JAR |
| Có JAR nhưng POM không resolve dependency | POM sinh tối giản, sai dependency/parent/BOM | Kiểm tra POM đã publish và consumer build |
| GAV hiện trong UI nhưng classifier 404 | Component tồn tại, asset classifier chưa có | Mở danh sách assets hoặc REST Search Assets |
| Hosted có đủ file, Group không thấy | Thiếu member, sai URL, quyền hoặc metadata/cache | Kiểm tra cấu hình Group và thử bằng user read |
| GET tải file `.jar` nhưng `jar tf` lỗi | Archive hỏng hoặc response HTML bị lưu nhầm | So checksum/status/content, dừng promote |
| SHA-256 khác bản CI | Nhầm version/classifier, release redeploy, trùng Group member | Đối chiếu manifest, Hosted/Group và lịch sử deploy |
| CI/consumer nhận `401` | Chưa xác thực, token hết hạn hoặc sai realm | Kiểm tra credential/`server id` và auth policy |
| CI/consumer nhận `403` | Thiếu quyền read/add/edit tương ứng | Xem role trên đúng repository; không cấp toàn quyền |
| Maven trên dev thành công, CI fail | Dev dùng local cache hoặc mirror khác | Chạy cache mới, xem effective settings và URL |
| SNAPSHOT tải bản cũ | `maven-metadata.xml`/cache/update policy | So snapshotVersions, `-U` và Group/proxy metadata |
| Search API chỉ có hai file | Trang đầu chưa đủ hoặc query quá rộng/sai version | Xử lý `continuationToken` và lọc GAV/Repository |
| Release không cho publish bù Javadoc | Hosted có deployment policy chống redeploy | Xem quy trình phát hành bản sửa, thường cần version mới |
| File biến mất sau một thời gian | Cleanup/retention áp dụng sai hoặc quá sớm | Kiểm tra policy, task và mục tiêu bảo vệ release |

Ghi thông tin điều tra gồm **Nexus version, repository name/type, GAVCE, URL, HTTP status, Maven/plugin version, checksum và timestamp CI**. Che `Authorization`, cookie, token, mật khẩu và nội dung credential file trước khi chia sẻ log.

## 15. Đặt bước verification gate trước khi phát hành tiếp

Một release gate hữu ích nên chạy **sau khi CI publish** và **trước promote/deploy production**:

```mermaid
flowchart TD
    A["CI deploy vào Hosted"] --> B["Kiểm tra GAV / target repository / build log"]
    B --> C["Search Assets: POM, JAR, sources, Javadoc"]
    C --> D["HTTP GET + so SHA-256 với build manifest"]
    D --> E["jar tf / kiểm tra POM XML và Javadoc HTML"]
    E --> F["Maven consumer resolve qua Group"]
    F --> G{"Đạt tất cả tiêu chí?"}
    G -->|Có| H["PASS: lưu bằng chứng, cho phép promote"]
    G -->|Không| I["FAIL: dừng promote, điều tra"]
```

| Bước | Điều kiện PASS | Khi FAIL |
|---|---|---|
| Publish | CI đúng GAV và Hosted, deploy thành công | Không chuyển bản phát hành |
| Asset inventory | Có đủ tệp bắt buộc theo packaging/policy | Nêu rõ asset thiếu, không chỉ báo lỗi chung |
| Integrity | HTTP GET thành công và SHA-256 đúng manifest | Dừng, kiểm tra file/repository |
| POM / JAR | POM hợp lệ, JAR đọc được, API cần thiết hiện diện | Trả lỗi về producer |
| Sources / Javadoc | Đúng classifier, nội dung phù hợp và không chứa bí mật | Sửa plugin hoặc nội dung tài liệu |
| Consumer | Maven resolve qua Group bằng role chỉ đọc với local cache mới | Kiểm tra quyền, metadata, members |
| SNAPSHOT | Đủ tệp của timestamp/build được chọn | Kiểm tra metadata và publish completeness |
| Biên bản | Lưu build ID, Git commit, GAVCE, digest, kết quả | Chưa đủ điều kiện xác nhận release |

Gate chỉ cần quyền **đọc**: gọi Search API, download và resolve dependency. Không cho gate tự bật quyền admin, xóa asset, xóa cache toàn hệ thống hoặc ghi đè release trong lúc xác minh. Nếu deployment policy cấm redeploy mà release thiếu artifact, nhóm phát hành cần quyết định **version mới** hoặc quy trình sửa có kiểm soát.

Với dự án multi-module, phải kiểm tra **từng module** theo packaging riêng. Thành công ở parent aggregator không chứng minh module con đã publish đủ tệp đính kèm.

## 16. Bài thực hành: kiểm toán bản phát hành payment-sdk

**Bối cảnh:** đội DevOps vừa publish `com.acme.payments:payment-sdk:4.6.1` lên `maven-releases`; developer tải qua `maven-public`. Chính sách quy định POM, JAR chính, sources và Javadoc đều là bắt buộc. Tài khoản `ci-publish` có quyền ghi Hosted, `ci-read` có quyền đọc Group.

### Nhiệm vụ A — xác định tệp mong đợi

Viết bốn đường dẫn đầy đủ của GAV trên theo Maven layout; chỉ ra classifier và extension. Giải thích vì sao `payment-sdk-4.6.1-javadoc.jar` vẫn thuộc **version `4.6.1`**, không phải version `4.6.1-javadoc`.

### Nhiệm vụ B — kiểm tra ở Hosted

1. Ghi số build Nexus, URL Hosted, CI job ID/commit.
2. Truy vấn `GET /service/rest/v1/search/assets` với `repository=maven-releases`, `group=com.acme.payments`, `name=payment-sdk`, `version=4.6.1`.
3. Lấy đầy đủ các trang Search, ghi danh sách asset, size và checksum.
4. Tải các file bắt buộc với user chỉ đọc; so SHA-256 với manifest CI tạo trước upload.
5. Đọc POM; dùng `jar tf` với JAR chính, sources và Javadoc, ghi bằng chứng những class/source/HTML quan trọng.

### Nhiệm vụ C — kiểm tra ở Group

1. Cấu hình Maven settings trỏ tới Group `maven-public`.
2. Dùng local repository mới; resolve lần lượt `:jar`, `:pom`, `:jar:sources` và `:jar:javadoc`.
3. Kiểm tra log cho thấy Maven truy cập Nexus Group chứ không lấy từ cache cũ hoặc repo khác.
4. Chạy một consumer test sử dụng class public của SDK để kiểm tra dependency bắc cầu.
5. Đối chiếu quyền: tài khoản không được phép không thể tải asset riêng, trong khi account `ci-read` tải được.

### Nhiệm vụ D — xử lý lỗi thực tế

Giả sử POM, JAR, sources đều PASS nhưng Javadoc trả 404 khi đi qua Group:

1. Kiểm tra Javadoc có trong **Hosted** không.
2. Nếu Hosted thiếu, kiểm tra producer `maven-javadoc-plugin` và attach/deploy phase.
3. Nếu Hosted có, xem Group members, quyền read, URL mirror và metadata/cache.
4. Do policy yêu cầu Javadoc, **không đánh dấu PASS**; xử lý theo deployment policy và quy trình phát hành bản sửa.

### Đáp án gợi ý cho nhiệm vụ A

| Asset | Path trong repository | Classifier / extension |
|---|---|---|
| POM | `com/acme/payments/payment-sdk/4.6.1/payment-sdk-4.6.1.pom` | Không / `pom` |
| JAR chính | `com/acme/payments/payment-sdk/4.6.1/payment-sdk-4.6.1.jar` | Không / `jar` |
| Sources | `com/acme/payments/payment-sdk/4.6.1/payment-sdk-4.6.1-sources.jar` | `sources` / `jar` |
| Javadoc | `com/acme/payments/payment-sdk/4.6.1/payment-sdk-4.6.1-javadoc.jar` | `javadoc` / `jar` |

**Tiêu chí đạt:** người học xác định đúng bộ GAVCE, kiểm tra thành công cả Hosted lẫn Group, so byte với manifest, giải thích được sources/Javadoc thiếu do publisher hay do quyền/cache, và đưa ra quyết định PASS/FAIL có bằng chứng.

## 17. Mẫu biên bản kiểm tra sau publish

| Trường | Giá trị ví dụ / cách ghi |
|---|---|
| Môi trường | `staging` / `production` |
| Nexus version/edition | Số build thực tế và edition |
| Tọa độ | `com.acme.billing:invoice-client:2.7.4` |
| Repository publish | `maven-releases`, type Hosted |
| Repository consume | `maven-public`, type Group |
| CI job/commit | Job ID, Git SHA, thời điểm publish |
| Packaging và file bắt buộc | `jar`; POM, main JAR, sources, Javadoc |
| POM | FOUND / VALID / SHA256_MATCH / FAIL |
| Main JAR | FOUND / ARCHIVE_VALID / SHA256_MATCH / FAIL |
| Sources JAR | FOUND / CONTENT_VALID / SHA256_MATCH / FAIL |
| Javadoc JAR | FOUND / HTML_VALID / SHA256_MATCH / FAIL |
| Maven resolution qua Group | PASS / FAIL, log đã che credential |
| SNAPSHOT metadata | N/A cho release hoặc timestamp/buildNumber nếu SNAPSHOT |
| Retention / immutability | Policy áp dụng, blob store, thời gian bảo vệ release |
| Người kiểm tra / ngày | Người phụ trách, ngày giờ, ticket |
| Kết luận | PASS / FAIL / NEEDS_VERIFICATION và nguyên nhân |

### Checklist chấp nhận

- [ ] Biết chính xác GAV, packaging và classifier/extension cần publish.
- [ ] CI đã deploy lên đúng Hosted release/snapshot và có log xác nhận.
- [ ] Kiểm tra **từng asset** trong UI/Search API, duyệt hết trang khi có continuation token.
- [ ] POM hợp lệ, đúng metadata và dependency graph được Maven consumer resolve.
- [ ] JAR chính mở được, có class/resource quan trọng theo hợp đồng release.
- [ ] Sources JAR có nội dung cần thiết và không chứa file bí mật, nếu policy yêu cầu.
- [ ] Javadoc JAR có trang HTML/API cần thiết, nếu policy yêu cầu.
- [ ] Các SHA-256 tải từ Nexus khớp build manifest của **đúng CI job**.
- [ ] Consumer dùng local repo mới resolve qua **Group** bằng role chỉ đọc.
- [ ] Với SNAPSHOT, đã lưu resolved timestamp và `maven-metadata.xml` tương ứng.
- [ ] Chính sách release immutability, cleanup, backup và phân quyền đã được xem xét.
- [ ] Biên bản lưu đầy đủ URL, GAVCE, digest, build ID và kết quả không chứa secret.

## 18. Nguồn tham khảo chính thức

1. [Sonatype — Maven Repositories](https://help.sonatype.com/en/maven-repositories.html): tọa độ Maven và cách tổ chức repository.
2. [Sonatype — How Components Are Defined](https://help.sonatype.com/en/nexus-repository-component-definitions.html): một Maven component có thể gồm nhiều asset cùng GAV.
3. [Sonatype — Search API](https://help.sonatype.com/en/search-api.html): `GET /service/rest/v1/search/assets`, checksum, URL và phân trang.
4. [Sonatype — API Reference](https://help.sonatype.com/en/api-reference.html): Swagger và schema phù hợp phiên bản Nexus.
5. [Sonatype — Repository Types](https://help.sonatype.com/en/repository-types.html): Hosted, Proxy, Group, release/snapshot.
6. [Apache Maven — Repository Layout](https://maven.apache.org/repository/layout.html): Maven path, SNAPSHOT và metadata.
7. [Apache Maven Source Plugin — jar-no-fork](https://maven.apache.org/plugins/maven-source-plugin/jar-no-fork-mojo.html): tạo và attach sources.
8. [Apache Maven Javadoc Plugin — jar](https://maven.apache.org/plugins/maven-javadoc-plugin/jar-mojo.html): tạo và attach Javadoc.
9. [Apache Maven Dependency Plugin — get](https://maven.apache.org/plugins/maven-dependency-plugin/get-mojo.html): kiểm tra GAV/classifier qua Maven client.
10. [Apache Maven Deploy Plugin — sources and Javadoc](https://maven.apache.org/plugins/maven-deploy-plugin/examples/deploying-sources-javadoc.html): deploy các archive đính kèm khi dùng `deploy-file`.

**Ghi nhớ:** Một bản Maven release được xác minh khi **POM và JAR chính**, cùng **sources/Javadoc mà chính sách yêu cầu**, đã xuất hiện trong Hosted, tải được và có nội dung hợp lệ, checksum khớp bản CI publish, đồng thời Maven consumer resolve thành công qua Group. Khi có lỗi, cần lần lượt kiểm tra **producer → Hosted → Group → quyền/metadata → consumer** để xác định đúng nguyên nhân, tránh suy luận chỉ từ kết quả `BUILD SUCCESS`.
