# Giảm tệp đính kèm trùng mà vẫn giữ đầy đủ thành phần bắt buộc

Một release Maven Central có thể chứa nhiều file hơn số artifact mà developer nhìn thấy trong POM. Ngoài POM và JAR chính, build còn tạo Sources JAR, Javadoc JAR, chữ ký OpenPGP và checksum. Một số plugin còn đính kèm archive thay thế, classifier trùng nội dung hoặc checksum của chính file chữ ký. Nếu không kiểm tra staging output, tổ chức có thể tốn file count và release size cho những file không đem lại giá trị cho consumer.

Giảm file count không có nghĩa là xóa tùy ý các file phụ. Maven Central yêu cầu một tập thành phần tối thiểu để consumer tải metadata, source, Javadoc, checksum và xác minh chữ ký. Bài học này hướng dẫn phân biệt file bắt buộc với file bổ sung, tìm nội dung trùng, cấu hình Maven/Gradle và kiểm tra bundle trước khi upload.

Bài học thuộc chương **Vận hành và hạn mức** của module **DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL**. Mục tiêu là giảm những file không cần thiết nhưng vẫn giữ đầy đủ khả năng tiêu thụ, kiểm tra tính toàn vẹn và xác minh nguồn gốc của release.

## 1. Vì sao mỗi file đính kèm đều quan trọng?

Central tính số file được publish vào publishing usage của tổ chức. Một file có thể là artifact consumer dùng trực tiếp, metadata Maven, chữ ký hoặc checksum. Vì vậy, một JAR duy nhất có thể tạo ra nhiều file trên repository.

Ví dụ một thư viện Java phát hành version 1.6.0 có:

~~~text
retry-client-1.6.0.pom
retry-client-1.6.0.jar
retry-client-1.6.0-sources.jar
retry-client-1.6.0-javadoc.jar
~~~

Bốn file nội dung trên chưa phải toàn bộ release. Với mỗi file nội dung/metadata được triển khai, cần có checksum .md5, .sha1 và chữ ký .asc tương ứng. Hai ngoại lệ là file .asc không cần checksum, còn file checksum không cần chữ ký.

Nếu một plugin thêm archive retry-client-1.6.0-all.jar chứa đúng nội dung đã có trong JAR chính, archive đó có thể làm tăng file count mà không giúp consumer thêm điều gì. Nếu build lại còn đính kèm .asc.md5 và .asc.sha1, các file checksum đó cũng không cần thiết theo yêu cầu Central.

Trước khi tối ưu, hãy mở Usage Center để xác định metric đang tăng là **file count**, **release size** hay **release count**. Bài này tập trung vào file count và các file bổ sung; giảm file count không nhất thiết giảm đáng kể release size nếu file bị bỏ vốn rất nhỏ.

## 2. Bộ file bắt buộc cho một Java library

Với component có packaging khác pom, Central yêu cầu artifact chính, POM, Sources JAR và Javadoc JAR. Mỗi file nội dung/metadata cần chữ ký và checksum theo quy tắc dưới đây; file chữ ký và file checksum có ngoại lệ riêng.

| Thành phần | Bắt buộc? | Vai trò |
| --- | --- | --- |
| POM | Có | GAV, metadata dự án và dependency để Maven/Gradle resolve. |
| Artifact chính, thường là JAR | Có | Binary chính consumer sử dụng. |
| Sources JAR | Có với packaging khác pom | Cho phép IDE và developer duyệt source. |
| Javadoc JAR | Có với packaging khác pom | Cho phép IDE và developer xem API documentation. |
| .asc cho từng file nội dung/metadata | Có | Chữ ký OpenPGP của file tương ứng. |
| .md5 và .sha1 cho từng file nội dung/metadata | Có | Checksum sidecar theo yêu cầu hiện hành của Central. |
| .sha256 và .sha512 | Không bắt buộc | Checksum bổ sung; có thể giữ nếu quy trình của tổ chức cần. |
| Classifier bổ sung | Tùy dự án | Chỉ giữ nếu có consumer thực sự cần biến thể đó. |
| Archive phân phối thay thế | Không mặc định bắt buộc | Có thể bỏ nếu lặp nội dung và không có use case riêng. |

Với ví dụ retry-client-1.6.0, bộ file chuẩn tối thiểu theo quy tắc checksum/signature gồm:

~~~text
retry-client-1.6.0.pom
retry-client-1.6.0.pom.asc
retry-client-1.6.0.pom.md5
retry-client-1.6.0.pom.sha1

retry-client-1.6.0.jar
retry-client-1.6.0.jar.asc
retry-client-1.6.0.jar.md5
retry-client-1.6.0.jar.sha1

retry-client-1.6.0-sources.jar
retry-client-1.6.0-sources.jar.asc
retry-client-1.6.0-sources.jar.md5
retry-client-1.6.0-sources.jar.sha1

retry-client-1.6.0-javadoc.jar
retry-client-1.6.0-javadoc.jar.asc
retry-client-1.6.0-javadoc.jar.md5
retry-client-1.6.0-javadoc.jar.sha1
~~~

Đây là 4 file nội dung và 12 file đi kèm, tổng cộng 16 file cho một component JAR tiêu chuẩn. Con số này chưa tính checksum SHA-256/SHA-512 tùy chọn hoặc classifier bổ sung.

### Ngoại lệ cho POM-only component

Parent POM và BOM thường có packaging pom. Theo yêu cầu Central, project có packaging pom không cần Sources JAR và Javadoc JAR. POM vẫn là file triển khai, do đó vẫn cần chữ ký .asc, checksum .md5 và .sha1.

Một BOM không chứa JAR không nên tạo ra JAR giả chỉ để đủ bộ file của Java library. Hãy kiểm tra packaging thực tế trong POM và áp dụng đúng nhóm yêu cầu tương ứng.

Nếu dự án không thể cung cấp source hoặc documentation, Sonatype cho phép placeholder JAR để qua validation và khuyến nghị đặt README hướng người dùng tới nơi lấy thông tin. Đây là ngoại lệ để đáp ứng validation, không phải lý do để bỏ Sources/Javadoc một cách âm thầm.

## 3. Quy tắc checksum và chữ ký: không xóa nhầm file bắt buộc

Có ba nhóm file cần phân biệt:

1. **File nội dung/metadata:** POM, JAR, Sources JAR, Javadoc JAR và các artifact bổ sung được publish.
2. **File chữ ký:** file .asc tương ứng với từng file triển khai.
3. **File checksum:** .md5, .sha1 và có thể có .sha256, .sha512 tương ứng với file triển khai.

Quy tắc Central:

- Mỗi file nội dung/metadata triển khai cần checksum .md5 và .sha1 hợp lệ.
- .sha256 và .sha512 được hỗ trợ nhưng không bắt buộc.
- Mỗi file nội dung/metadata triển khai cần chữ ký GPG/PGP .asc.
- File .asc không cần file checksum.
- File checksum không cần file .asc.

Ví dụ hợp lệ:

~~~text
retry-client-1.6.0.jar
retry-client-1.6.0.jar.asc
retry-client-1.6.0.jar.md5
retry-client-1.6.0.jar.sha1
~~~

Các file sau là phần dư thừa nếu được tạo chỉ để checksum chữ ký:

~~~text
retry-client-1.6.0.jar.asc.md5
retry-client-1.6.0.jar.asc.sha1
retry-client-1.6.0.jar.asc.sha256
retry-client-1.6.0.jar.asc.sha512
~~~

Không xóa retry-client-1.6.0.jar.md5 hoặc .sha1 vì nhìn thấy chữ ký .asc bên cạnh. Checksum của JAR và chữ ký của JAR phục vụ hai phép kiểm tra khác nhau. Tương tự, không tạo .asc cho file .md5/.sha1.

Nếu tổ chức muốn giữ SHA-256/SHA-512 để đáp ứng policy nội bộ, có thể tiếp tục publish chúng. Tối ưu file count phải dựa trên yêu cầu consumer, Central và policy bảo mật của tổ chức, không chỉ dựa vào số lượng file.

## 4. Nhận diện file bổ sung và nội dung trùng

Một file chỉ nên được publish nếu nó có mục đích phân phối rõ ràng. Các nhóm thường cần rà soát:

| File bổ sung | Khi nào có thể bỏ? | Khi nào cần giữ? |
| --- | --- | --- |
| *-all.jar, *-uber.jar, *-shaded.jar | Khi nội dung trùng JAR chính hoặc không có consumer dùng biến thể đó. | Khi đây là binary phân phối được tài liệu hóa và consumer cần dependency đã shade. |
| *-bin.zip, *-dist.zip, *.tar.gz | Khi archive chỉ đóng gói lại JAR/POM đã có và không có kịch bản tải riêng. | Khi dự án cung cấp distribution package độc lập có launcher, config hoặc runtime cần thiết. |
| Classifier như tests, test-fixtures, integration | Khi chỉ dùng nội bộ trong build và không có consumer bên ngoài. | Khi các dự án khác thực sự phụ thuộc vào test fixtures hoặc test API đó. |
| Nhiều JAR có classifier khác nhau nhưng byte giống nhau | Khi chỉ khác tên classifier và không biểu diễn biến thể có ý nghĩa. | Khi classifier biểu thị biến thể tương thích khác nhau dù nội dung có thể giống tại một release cụ thể. |
| Archive source/documentation bổ sung | Khi trùng Sources JAR/Javadoc JAR hoặc chỉ là bản ZIP lặp lại. | Khi có định dạng hoặc tài liệu bổ sung mà consumer đã được hướng dẫn sử dụng. |
| Checksum .asc.md5, .asc.sha1, .asc.sha256, .asc.sha512 | Có thể bỏ; không cần cho Central. | Chỉ giữ nếu một hệ thống nội bộ cụ thể yêu cầu và chấp nhận thêm file count. |
| Checksum .sha256, .sha512 của file triển khai | Có thể bỏ nếu policy chỉ cần .md5/.sha1 theo Central. | Giữ khi consumer hoặc policy bảo mật của tổ chức yêu cầu. |
| Log, report, test result, build cache, temporary archive | Không publish nếu không dành cho consumer. | Lưu trong CI/evidence store nội bộ thay vì Maven Central nếu cần audit. |

Không xóa file chỉ vì tên chứa sources, javadoc, tests hoặc classifier. Xác định liệu file đó có được consumer dùng, có được POM/Gradle metadata tham chiếu và có được cam kết trong tài liệu sản phẩm hay không.

### Cùng checksum không phải lúc nào cũng có nghĩa là dư thừa

Hai artifact có SHA-256 giống nhau có cùng byte nội dung tại thời điểm kiểm tra. Tuy nhiên, nếu hai classifier có ý nghĩa hợp đồng khác nhau hoặc consumer đang phụ thuộc vào cả hai tọa độ, việc xóa một classifier có thể phá compatibility.

Dùng checksum để tìm ứng viên trùng; quyết định bỏ file cần dựa trên chức năng, classifier, metadata và consumer usage. Không tự động xóa mọi file có digest trùng nhau.

## 5. Lập allowlist trước khi build bundle

Cách dễ kiểm soát nhất là định nghĩa file nào được phép xuất hiện trong release. Với một Java library đơn giản, allowlist có thể gồm:

- POM.
- JAR chính.
- Sources JAR.
- Javadoc JAR.
- .asc, .md5, .sha1 tương ứng với bốn file trên.

Với dự án có nhiều module/classifier, tạo allowlist theo GAV và artifact type. Ví dụ:

| GAV | Artifact | Classifier | Lý do giữ |
| --- | --- | --- | --- |
| com.acme.platform:retry-client:1.6.0 | JAR | (none) | Binary chính |
| com.acme.platform:retry-client:1.6.0 | JAR | sources | Bắt buộc theo Central |
| com.acme.platform:retry-client:1.6.0 | JAR | javadoc | Bắt buộc theo Central |
| com.acme.platform:retry-client:1.6.0 | JAR | tests | Không phát hành nếu chỉ dùng nội bộ |
| com.acme.platform:retry-client:1.6.0 | ZIP | bin | Chỉ giữ nếu là distribution package được hỗ trợ |

Allowlist nên được review cùng release notes và dependency metadata. Khi thay đổi file được publish, kiểm tra lại các tài liệu hướng dẫn, Gradle module metadata, Maven POM và pipeline downstream có đang dùng classifier đó hay không.

## 6. Tìm nội dung trùng bằng SHA-256

Tên file khác nhau không chứng minh nội dung khác nhau. Có thể tính SHA-256 của các artifact nội dung để tìm archive lặp lại.

Ví dụ Linux/macOS, bỏ qua sidecar checksum và chữ ký để tập trung so sánh payload:

~~~bash
STAGING="build/central-staging"

find "$STAGING" -type f \
  ! -name "*.md5" \
  ! -name "*.sha1" \
  ! -name "*.sha256" \
  ! -name "*.sha512" \
  ! -name "*.asc" \
  -print0 |
  sort -z |
  xargs -0 sha256sum |
  sort -k1,1
~~~

Các dòng có cùng digest là ứng viên có nội dung giống nhau. Kiểm tra nhóm trùng theo tên, classifier và mục đích trước khi loại bỏ một file.

PowerShell:

~~~powershell
$staging = "build/central-staging"

Get-ChildItem -LiteralPath $staging -File -Recurse |
    Where-Object {
        $_.Name -notmatch '\.(md5|sha1|sha256|sha512|asc)$'
    } |
    Get-FileHash -Algorithm SHA256 |
    Group-Object Hash |
    Where-Object { $_.Count -gt 1 } |
    ForEach-Object {
        Write-Output ("DUPLICATE HASH: " + $_.Name)
        $_.Group | ForEach-Object { Write-Output ("  " + $_.Path) }
    }
~~~

Script chỉ báo cáo nhóm có cùng hash; không tự xóa file. Với JAR được nén lại hoặc archive chứa timestamp khác nhau, nội dung logic có thể giống nhưng SHA-256 không trùng. Khi cần so sánh sâu, kiểm tra nội dung archive đã giải nén và xác nhận khác biệt có ý nghĩa hay không.

## 7. Kiểm tra inventory của Maven Repository Layout

Sau khi build và staging, tạo danh sách file:

~~~bash
find build/central-staging -type f -printf '%P\n' | sort \
  > release-evidence/published-files.txt
~~~

Xem inventory:

~~~bash
cat release-evidence/published-files.txt
~~~

Với mỗi GAV, nhóm release nên xác nhận:

1. Có POM đúng tọa độ.
2. Có artifact chính.
3. Có Sources JAR và Javadoc JAR nếu packaging khác pom.
4. Có .asc, .md5, .sha1 cho từng file triển khai.
5. Không có checksum sidecar cho .asc.
6. Không có chữ ký .asc cho file checksum.
7. Không có archive/classifier trùng mà không có use case.
8. Không có file tạm, log, report hoặc build cache.
9. Không có file cùng tên bị ghi đè hoặc component version đã publish trước đó bị gửi lại.
10. Các file còn lại đúng với allowlist và tài liệu consumer.

Có thể lưu inventory cùng checksum SHA-256 nội bộ để so sánh trước và sau khi đóng bundle. Inventory không thay thế checksum sidecar bắt buộc; nó giúp release reviewer biết chính xác file nào được đưa vào archive.

## 8. Giảm file dư thừa trong Maven

Maven thường tạo artifact qua nhiều plugin:

- maven-jar-plugin tạo JAR chính.
- maven-source-plugin tạo Sources JAR.
- maven-javadoc-plugin tạo Javadoc JAR.
- maven-assembly-plugin tạo archive phân phối.
- maven-shade-plugin tạo shaded/uber JAR.
- build-helper-maven-plugin có thể attach thêm artifact/classifier.

Các plugin tạo output bổ sung không nhất thiết sai. Cần kiểm tra mỗi execution có thực sự tạo file consumer cần không.

### Giữ bộ file chuẩn

Ví dụ cấu hình tạo Sources/Javadoc:

~~~xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-source-plugin</artifactId>
            <version>3.3.1</version>
            <executions>
                <execution>
                    <id>attach-sources</id>
                    <goals>
                        <goal>jar-no-fork</goal>
                    </goals>
                </execution>
            </executions>
        </plugin>

        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-javadoc-plugin</artifactId>
            <version>3.11.2</version>
            <executions>
                <execution>
                    <id>attach-javadocs</id>
                    <goals>
                        <goal>jar</goal>
                    </goals>
                </execution>
            </executions>
        </plugin>
    </plugins>
</build>
~~~

Đây là các artifact bổ trợ tiêu chuẩn cần cho release library. Đừng bỏ hai plugin này để giảm file count nếu project có packaging jar.

### Rà soát archive và classifier bổ sung

Nếu maven-assembly-plugin tạo ZIP/TAR chỉ chứa JAR đã publish, hãy xác định liệu consumer có thực sự tải archive đó hay không. Nếu không, bỏ execution attach archive khỏi release lifecycle hoặc chỉ chạy nó trong profile distribution riêng không publish lên Central.

Nếu maven-shade-plugin tạo shaded JAR, quyết định dựa trên API và dependency model: shaded artifact có thể là sản phẩm chính hoặc biến thể consumer cần. Nếu chỉ dùng để chạy integration test nội bộ, không attach nó vào publication.

Kiểm tra build-helper-maven-plugin để tránh attach lại cùng file với classifier khác. Một artifact được gắn classifier khác vẫn là một file publish riêng và làm tăng file count.

### Giảm checksum dư thừa bằng Central Publishing Maven Plugin

Central Publishing Maven Plugin có cấu hình checksums:

~~~xml
<plugin>
    <groupId>org.sonatype.central</groupId>
    <artifactId>central-publishing-maven-plugin</artifactId>
    <version>0.12.0</version>
    <extensions>true</extensions>
    <configuration>
        <publishingServerId>central</publishingServerId>
        <checksums>required</checksums>
    </configuration>
</plugin>
~~~

Các giá trị:

| Giá trị | Kết quả |
| --- | --- |
| all | Tạo MD5, SHA-1, SHA-256 và SHA-512. |
| required | Chỉ tạo MD5 và SHA-1 theo yêu cầu Central. |
| none | Plugin không tạo checksum. Chỉ dùng nếu một công cụ khác tạo đủ checksum bắt buộc trước validation. |

Mặc định hiện tại là all. Nếu tổ chức không yêu cầu SHA-256/SHA-512 sidecar trong repository, required giảm số file checksum mà vẫn đáp ứng mức tối thiểu của Central. Không chọn none trừ khi pipeline đã có bước khác tạo và xác minh .md5/.sha1 cho mọi file triển khai.

## 9. Giảm file dư thừa trong Gradle

Gradle Java component có thể tự gắn Sources/Javadoc khi cấu hình:

~~~kotlin
plugins {
    id("java-library")
    id("maven-publish")
    id("signing")
}

group = "com.acme.platform"
version = "1.6.0"

java {
    withSourcesJar()
    withJavadocJar()
}

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
        }
    }
}

signing {
    sign(publishing.publications["mavenJava"])
}
~~~

from(components["java"]) xuất bản component Java; withSourcesJar() và withJavadocJar() gắn hai artifact bổ trợ cần thiết; Signing Plugin ký publication và tự thêm chữ ký vào publication. Nếu component đã đưa một artifact vào publication, không attach lại cùng task output bằng artifact(...) lần nữa.

### Không tự đính kèm file chữ ký hoặc archive lần thứ hai

Một số build script vừa dùng sign(publishing.publications["mavenJava"]) vừa tự thêm file .asc vào publication. Cấu hình như vậy có thể làm signature bị khai báo hai lần hoặc tạo tên file không đúng. Hãy để Signing Plugin tự thêm chữ ký cho publication, sau đó kiểm tra output staging.

Tương tự, nếu dùng withSourcesJar() và withJavadocJar(), không thêm lại sourcesJar/javadocJar vào publication nếu component đã đưa chúng vào. Kiểm tra inventory cuối để chắc chắn chỉ có một bản cho mỗi tên artifact.

### Gradle và checksum của chữ ký

Một số cấu hình hoặc phiên bản Gradle/plugin cũ tạo checksum cho cả file .asc, ví dụ .asc.md5 và .asc.sha1. Central không yêu cầu các file đó. Gradle 9.7 trở lên đã thay đổi hành vi Maven/Ivy publishing để không tạo checksum cho file chữ ký .asc/.sig; signature file vẫn được publish nguyên vẹn.

Nếu build vẫn sinh checksum cho .asc, kiểm tra phiên bản Gradle Wrapper và plugin publishing đang dùng. Một plugin cộng đồng có thể có cấu hình checksum riêng; chỉ sử dụng DSL theo tài liệu của đúng plugin/version đó. Không xóa checksum của POM/JAR/Sources/Javadoc trong khi chưa xác nhận các file .md5 và .sha1 bắt buộc vẫn còn.

## 10. Không làm mất file bắt buộc khi dọn staging

Tránh dùng lệnh xóa hàng loạt theo pattern như:

~~~bash
find build/central-staging -type f -name "*.sha1" -delete
find build/central-staging -type f -name "*.asc" -delete
~~~

Các lệnh trên có thể xóa checksum hoặc chữ ký bắt buộc. Không xóa tất cả file *.asc, *.md5 hay *.sha1 để giảm count.

Quy trình an toàn:

1. Xác định file dư từ inventory và hash report.
2. Sửa cấu hình plugin hoặc bước attach để build không tạo file dư ngay từ đầu.
3. Build lại từ staging sạch.
4. Sinh lại chữ ký và checksum sau khi artifact cuối cùng đã ổn định.
5. Kiểm tra lại allowlist và inventory.
6. Tạo bundle mới từ cây staging đã kiểm tra.
7. Giải nén bundle để xác nhận nội dung đúng trước upload.
8. Lưu inventory/checksum nội bộ để truy vết.

Nếu phải xóa file từ staging thủ công, chỉ xóa theo danh sách đã review và trước khi tạo checksum/signature cuối cùng. Sau khi thay đổi payload, mọi chữ ký/checksum liên quan cần được tạo lại; không giữ sidecar cũ cho nội dung đã đổi.

## 11. So sánh trước và sau tối ưu

Ví dụ một release có bốn file nội dung tiêu chuẩn:

- POM.
- JAR chính.
- Sources JAR.
- Javadoc JAR.

Với mỗi file có .asc, .md5, .sha1, tổng là 16 file. Build cũ còn đính kèm:

- retry-client-1.6.0-all.jar và bộ signature/checksum của nó.
- retry-client-1.6.0-bin.zip và bộ signature/checksum của nó.
- .asc.md5 và .asc.sha1 cho mỗi file chữ ký.
- SHA-256 và SHA-512 cho các file triển khai.

Nếu hai artifact bổ sung không được consumer dùng, bỏ chúng sẽ loại cả artifact lẫn sidecar tương ứng. Nếu pipeline ngừng tạo checksum cho .asc, mỗi chữ ký sẽ không còn kéo theo hai file checksum dư. Nếu policy không cần SHA-256/SHA-512 sidecar, có thể chỉ tạo MD5/SHA-1 bắt buộc.

| Thay đổi | File được giữ | File có thể giảm |
| --- | --- | --- |
| Bỏ archive trùng nội dung | JAR/POM/Sources/Javadoc chuẩn | Archive bổ sung và sidecar của nó |
| Bỏ classifier nội bộ không dùng | Artifact công khai cần thiết | Classifier và sidecar của classifier |
| Bỏ checksum của .asc | Chữ ký .asc | .asc.md5, .asc.sha1 và biến thể checksum khác |
| Chọn checksums=required trong Maven plugin | .md5, .sha1 của file triển khai | .sha256, .sha512 nếu policy không cần |
| Giữ Sources/Javadoc | Sources/Javadoc và sidecar bắt buộc | Không giảm file count ở nhóm này vì đây là yêu cầu chuẩn |
| Giữ POM và JAR chính | POM/JAR và sidecar bắt buộc | Không giảm file count ở nhóm này vì đây là yêu cầu chuẩn |

Không có một con số tiết kiệm cố định cho mọi dự án. File count phụ thuộc số module, classifier, artifact, checksum variant và plugin. Đo lại Usage Center sau release để xác nhận thay đổi có tác động tới metric đang cần tối ưu.

## 12. Release đã publish thì không thể dọn file thừa khỏi version cũ

Maven Central giữ nguyên component đã công bố để consumer có thể tải lại đúng nội dung ban đầu. Không thể upload lại cùng GAV để thay JAR, xóa classifier hoặc xóa checksum sidecar khỏi release đã publish.

Nếu phát hiện file thừa sau khi phát hành:

- Giữ nguyên version cũ.
- Điều chỉnh cấu hình cho release kế tiếp.
- Không phát hành lại cùng GAV với nội dung đã bị lược bỏ.
- Nếu thay đổi ảnh hưởng API/consumer, phát hành version mới theo chính sách tương thích.
- Cập nhật tài liệu để consumer biết artifact/classifier nào còn được hỗ trợ.

Vì vậy, review inventory trước upload có giá trị hơn việc tìm cách dọn repository sau đó.

## 13. Bài thực hành: giảm file count cho retry-client

Nhóm Acme chuẩn bị phát hành com.acme.platform:retry-client:1.6.0. Staging inventory có:

~~~text
retry-client-1.6.0.pom
retry-client-1.6.0.jar
retry-client-1.6.0-sources.jar
retry-client-1.6.0-javadoc.jar
retry-client-1.6.0-all.jar
retry-client-1.6.0-bin.zip
retry-client-1.6.0.jar.asc
retry-client-1.6.0.jar.asc.md5
retry-client-1.6.0.jar.asc.sha1
retry-client-1.6.0.jar.md5
retry-client-1.6.0.jar.sha1
~~~

Sau khi kiểm tra:

- all.jar có SHA-256 giống hệt JAR chính.
- bin.zip chỉ chứa JAR chính, không có launcher hoặc cấu hình riêng.
- Consumer chỉ khai báo GAV chính, không dùng classifier all.
- Pipeline tạo .asc.md5 và .asc.sha1 cho mọi chữ ký.
- POM/JAR/Sources/Javadoc đã có chữ ký và checksum bắt buộc.

**Câu hỏi:**

1. Có thể bỏ những file nào mà không ảnh hưởng consumer?
2. Có được xóa Sources JAR và Javadoc JAR để giảm file count không?
3. Có được xóa .jar.md5 và .jar.sha1 vì đã có .jar.asc không?
4. Nếu dùng Central Publishing Maven Plugin, cấu hình nào chỉ tạo checksum bắt buộc?
5. Sau khi bỏ file dư, có thể tái sử dụng chữ ký/checksum cũ không?
6. Nếu release 1.6.0 đã publish, có thể xóa all.jar khỏi version đó không?

**Hướng giải:**

1. Có thể bỏ all.jar vì nội dung trùng và không có consumer dùng; có thể bỏ bin.zip nếu nó chỉ lặp lại JAR và không có use case phân phối riêng. Bỏ cả sidecar của những artifact bị loại.
2. Không. Với packaging jar, Sources JAR và Javadoc JAR là yêu cầu chuẩn của Central. Chỉ project packaging pom không cần hai JAR này.
3. Không. .jar.asc là chữ ký; .jar.md5 và .jar.sha1 là checksum bắt buộc của JAR.
4. Đặt checksums required để plugin tạo MD5 và SHA-1. Không dùng none nếu chưa có công cụ khác tạo đủ sidecar.
5. Không nếu payload đã thay đổi. Tạo lại chữ ký và checksum từ các file cuối cùng sau khi đã chốt inventory.
6. Không. Release đã publish là bất biến. Áp dụng thay đổi cho version phát hành tiếp theo.

## 14. Checklist trước khi upload bundle

| Hạng mục | Điều kiện đạt |
| --- | --- |
| Inventory | Có danh sách toàn bộ file sẽ được upload theo Maven Repository Layout. |
| GAV | Mỗi artifact có groupId, artifactId, version và classifier đúng. |
| POM | Có POM đúng metadata và dependency. |
| Artifact chính | JAR chính có mặt và đúng nội dung. |
| Sources/Javadoc | Có Sources JAR và Javadoc JAR cho packaging khác pom. |
| POM-only | Parent/BOM packaging pom không bị tạo JAR giả không cần thiết. |
| Signatures | Mỗi file triển khai có .asc hợp lệ. |
| Checksums | Mỗi file triển khai có .md5 và .sha1 hợp lệ. |
| Signature sidecars | Không có .asc.md5, .asc.sha1 hoặc checksum của chữ ký không cần thiết. |
| Optional checksums | SHA-256/SHA-512 chỉ được giữ khi policy/consumer cần. |
| Classifiers | Mỗi classifier có use case consumer rõ ràng. |
| Duplicate content | Các nhóm cùng SHA-256 đã được review; không tự xóa chỉ dựa vào hash. |
| Alternate archives | ZIP/TAR/uber JAR trùng nội dung đã được loại khỏi publication nếu không cần. |
| Build plugins | Không có execution attach artifact lặp hoặc output tạm. |
| Bundle | Archive giải nén được và chứa đúng inventory đã duyệt. |
| Immutability | Version chưa publish trước đó; không cố sửa release cũ. |

Giảm file đính kèm hiệu quả bắt đầu từ việc hiểu từng file được tạo ra vì lý do gì. Giữ POM, artifact chính, Sources/Javadoc, checksum và chữ ký theo yêu cầu; loại archive/classifier trùng, file tạm và checksum của chữ ký không cần thiết. Audit staging bằng inventory và digest trước upload giúp giảm publishing usage mà vẫn giữ khả năng resolve, kiểm tra tính toàn vẹn và xác minh nguồn gốc của component.

## Tài liệu chính thức

- [Sonatype – Reducing Publishing Usage](https://central.sonatype.org/publish/reducing-publishing-usage/) — giảm file count, bỏ archive/classifier trùng, checksum dư và artifact không dành cho consumer.
- [Sonatype – Requirements](https://central.sonatype.org/publish/requirements/) — Sources/Javadoc, checksum .md5/.sha1, chữ ký .asc và ngoại lệ cho checksum/signature.
- [Sonatype – Maven Publishing Plugin](https://central.sonatype.org/publish/publish-portal-maven/) — tùy chọn checksums=all|required|none và cách plugin tạo checksum.
- [Gradle – The Maven Publish Plugin](https://docs.gradle.org/current/userguide/publishing_maven.html) — publication, component, artifact và checksum.
- [Gradle – The Signing Plugin](https://docs.gradle.org/current/userguide/signing_plugin.html) — ký publication và tự gắn signature vào artifact được publish.
- [Gradle – Upgrading within Gradle 9.x](https://docs.gradle.org/current/userguide/upgrading_version_9.html) — thay đổi từ Gradle 9.7: không publish checksum cho file chữ ký .asc/.sig.
- [Sonatype – Immutability of Published Components](https://central.sonatype.org/publish/requirements/immutability/) — không sửa/xóa component sau khi đã công bố.
