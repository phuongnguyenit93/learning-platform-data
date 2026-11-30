# Kiểm tra nguồn gốc thư viện, tọa độ và tên có khả năng gây nhầm lẫn

Khi thêm một dependency JVM, một dòng khai báo như **com.acme.libs:acme-json:2.1.0** có thể đưa hàng nghìn dòng mã từ bên ngoài vào ứng dụng và cả môi trường build. Nếu chọn nhầm artifact có tên gần giống, lấy dependency từ repository không đáng tin cậy hoặc không xác minh được ai đã tạo binary, mã độc có thể chạy ngay trong CI hay đi vào sản phẩm phát hành. Rủi ro này tồn tại với thư viện trực tiếp, dependency bắc cầu và plugin build.

Trong chương **An toàn chuỗi cung ứng** của module **DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL**, bài học này hướng dẫn kiểm tra nguồn gốc thư viện, tọa độ Maven và tên có khả năng gây nhầm lẫn. Người học sẽ kiểm tra GAV và namespace, nhận diện name confusion/dependency confusion, xác định repository thực sự cung cấp artifact, xác minh checksum/chữ ký, kiểm soát dependency trong Maven và Gradle, đồng thời ghi nhận SBOM và build provenance. Mục tiêu là đưa ra quyết định có bằng chứng trước khi tin cậy một thư viện và trước khi phát hành thư viện của chính mình lên Maven Central.

## 1. Mô hình rủi ro của chuỗi cung ứng thư viện

Chuỗi cung ứng phần mềm gồm nhiều bên và nhiều điểm có thể bị can thiệp:

~~~mermaid
flowchart LR
    A["Source repository"] --> B["Maintainer / release account"]
    B --> C["CI build platform"]
    C --> D["Artifact + POM"]
    D --> E["Signing key / provenance"]
    E --> F["Maven Central or private repository"]
    F --> G["Maven / Gradle consumer"]
    G --> H["Application or downstream library"]
~~~

Một thư viện chỉ an toàn khi các mắt xích quan trọng có thể được kiểm chứng. Artifact tải về có checksum đúng vẫn có thể là package giả nếu checksum được lấy từ cùng một nguồn đã bị xâm nhập. Chữ ký PGP hợp lệ cũng chưa đủ nếu public key không thuộc publisher mà nhóm dự định tin cậy. Namespace đã xác minh quyền sở hữu không chứng minh mã nguồn không có lỗ hổng hoặc build không bị can thiệp.

| Mối đe dọa | Điều gì xảy ra? | Hệ quả |
| --- | --- | --- |
| Name confusion / typosquatting | Kẻ tấn công tạo artifact có tên gần giống thư viện phổ biến | Developer thêm nhầm dependency |
| Namespace impersonation | Publisher mạo danh tổ chức hoặc dự án khác | Người dùng tin nhầm nguồn phát hành |
| Dependency confusion | Tên package nội bộ bị lộ và có package cùng tọa độ ở public repository | Build có thể resolve package ngoài ý muốn |
| Repository shadowing | Repository không đáng tin cung cấp artifact cùng tọa độ hoặc metadata | Binary không đến từ nguồn dự kiến |
| Account/key compromise | Tài khoản maintainer, token hoặc khóa ký bị chiếm | Artifact độc hại có thể được phát hành dưới danh tính hợp lệ |
| Dependency compromise | Artifact hoặc dependency bắc cầu bị thay đổi/đưa mã độc | Mã độc đi vào build và sản phẩm |
| Build compromise | CI runner, action, plugin hoặc script build bị can thiệp | Artifact đầu ra không còn phản ánh source đã review |

OWASP gọi một nhóm rủi ro là **Name Confusion Attacks**: tên package có thể bị làm giống tên hợp pháp, giả mạo tác giả hoặc lợi dụng quy ước tên giữa các hệ sinh thái. Gradle cũng cảnh báo về name squatting và repository shadowing trong tài liệu bảo vệ dependency. Xem [OWASP — Top 10 Risks for Open Source Software](https://owasp.org/projects/top-10-risks-for-open-source-software) và [Gradle — Securing Dependencies](https://docs.gradle.org/current/userguide/securing_dependencies.html).

## 2. Đọc đúng GAV, không tin vào tên hiển thị

Maven nhận diện component bằng ba tọa độ:

- **groupId:** namespace tổ chức hoặc dự án.
- **artifactId:** tên component trong namespace.
- **version:** phiên bản cụ thể của component.

Ví dụ:

~~~text
com.acme.libs:acme-json:2.1.0
~~~

Tọa độ GAV được ánh xạ vào Maven Repository Layout:

~~~text
com/acme/libs/acme-json/2.1.0/
    acme-json-2.1.0.pom
    acme-json-2.1.0.jar
    acme-json-2.1.0-sources.jar
    acme-json-2.1.0-javadoc.jar
~~~

groupId có dấu chấm được chuyển thành các thư mục khi tạo đường dẫn repository. Consumer cần kiểm tra đủ ba trường, không chỉ artifactId. Nhiều tổ chức có thể phát hành component có tên json, http-client hoặc logging; cùng tên artifact không có nghĩa cùng publisher hay cùng API.

POM là metadata mô tả component. Khi kiểm tra một thư viện, đối chiếu:

- groupId, artifactId, version có đúng tọa độ đã yêu cầu không?
- name, description, url có mô tả đúng dự án không?
- licenses có nêu license phù hợp không?
- scm có trỏ tới source repository chính thức và tag release tương ứng không?
- developers hoặc thông tin maintainer có hợp lý với dự án không?
- Dependencies trong POM có phù hợp với tài liệu và chức năng dự kiến không?
- Artifact classifier như sources, javadoc có thuộc cùng component/version không?

Không coi tên hiển thị, logo, mô tả hay URL trong POM là bằng chứng độc lập. Metadata có thể được khai báo bởi chính publisher; cần đối chiếu nó với website, source repository và thông tin phát hành của dự án.

## 3. Phân biệt groupId với namespace Maven Central

groupId là một phần của GAV mà consumer dùng để chọn component. **Namespace** trong Central Publisher Portal là phạm vi quyền publish được quản lý cho publisher. Hai khái niệm liên quan nhưng không đồng nghĩa.

Sonatype yêu cầu publisher xác minh quyền kiểm soát namespace, thường thông qua domain DNS hoặc tài khoản trên dịch vụ lưu trữ source code. Cơ chế này giúp ngăn người khác tự nhận một namespace đại diện cho tổ chức hoặc dự án mà họ không kiểm soát.

Ví dụ, một tổ chức sở hữu acme.example có thể sử dụng namespace phù hợp với domain đã xác minh theo hướng dẫn của Central Portal. Với namespace dựa trên hosting provider, publisher phải chứng minh quyền kiểm soát repository/account theo bước xác minh mà Portal cung cấp. Không tự suy ra rằng chỉ cần viết com.acme vào POM là đã có quyền publish.

Cần hiểu giới hạn của namespace verification:

- Nó chứng minh publisher có quyền sử dụng namespace theo cơ chế xác minh của Portal.
- Nó giúp consumer phân biệt artifact first-party với component bên thứ ba.
- Nó không chứng minh source code an toàn, không có vulnerability hoặc build không bị xâm nhập.
- Nó không thay thế chữ ký PGP, checksum hay build provenance.
- Quyền truy cập namespace và quyền quản trị tài khoản vẫn cần được bảo vệ bằng MFA, phân quyền và quy trình offboarding.

Trước khi tin cậy một component, so sánh groupId với namespace đã xác minh của dự án và kiểm tra đường dẫn source repository có khớp. Tài liệu: [Sonatype — Register a Namespace](https://central.sonatype.org/register/namespace/) và [Sonatype — GroupId vs Namespace](https://central.sonatype.org/faq/namespaces-vs-groupids/).

## 4. Nhận diện tên có khả năng gây nhầm lẫn

Một tên package đáng ngờ có thể chỉ khác một vài ký tự hoặc một cấp namespace. Ví dụ minh họa:

| Tọa độ dự kiến | Tọa độ dễ gây nhầm lẫn | Điểm cần kiểm tra |
| --- | --- | --- |
| com.acme.libs:acme-json:2.1.0 | com.acrne.libs:acme-json:2.1.0 | Chữ m bị thay bằng rn |
| com.acme.libs:acme-http:1.4.0 | com.acme.lib:acme-http:1.4.0 | Khác một cấp groupId |
| org.example:date-utils:3.0.0 | org.example:date-util:3.0.0 | Tên singular/plural gần giống |
| com.acme.libs:acme-json:2.1.0 | Cùng GAV nhưng được lấy từ repository khác | Kiểm tra repository origin và digest |

Các ví dụ trên là giả định, không phải cáo buộc đối với một package thực tế.

Khi review dependency mới:

1. So sánh nguyên văn groupId:artifactId:version với tọa độ từ tài liệu chính thức của dự án.
2. Kiểm tra dấu chấm, dấu gạch nối, số nhiều, chữ hoa/thường và thứ tự từ.
3. Cảnh giác với tên chứa từ official, secure, patched hoặc tên tổ chức nếu không có xác nhận từ tổ chức đó.
4. Ưu tiên tên ASCII đơn giản cho artifact mới; nếu gặp ký tự Unicode hoặc ký tự trông giống nhau, kiểm tra code point và nguồn công bố.
5. Mở source repository từ website chính thức; không chọn kết quả chỉ vì package có số lượt tải hoặc mô tả đẹp.
6. Kiểm tra lịch sử release, maintainer, issue, pull request và cách dự án công bố security advisory.
7. Xác minh chữ ký bằng khóa đã được xác nhận qua kênh độc lập.

Số lượt tải, ngày tạo package, tên người duy trì hoặc POM đầy đủ có thể hỗ trợ đánh giá, nhưng từng yếu tố riêng lẻ đều có thể bị giả mạo hoặc thao túng. OWASP khuyến nghị kiểm tra cả đặc điểm code và đặc điểm dự án, đồng thời xác minh chữ ký từ một bên đáng tin cậy nếu hệ sinh thái hỗ trợ.

## 5. Dependency confusion và repository shadowing

Dependency confusion xảy ra khi build tìm một component nội bộ qua public repository hoặc lấy nhầm một component có cùng tên từ nguồn không mong muốn. Ví dụ, tổ chức sử dụng dependency nội bộ:

~~~text
com.acme.internal:billing-client:1.0.0
~~~

Nếu build công khai tọa độ này tới nhiều repository và một public repository có component trùng tên, build có thể truy vấn hoặc resolve sai nguồn. Việc để lộ tên dependency nội bộ cũng giúp attacker biết package nào có thể bị nhắm tới.

Repository shadowing có thể xảy ra khi một repository được khai báo trước hoặc cấu hình không chặt cung cấp metadata/artifact cho cùng tọa độ. Thứ tự repository, mirror, plugin repository và cấu hình ở cấp user/máy build đều có thể làm kết quả khác với điều developer nghĩ.

Không dùng tên package bí mật làm biện pháp bảo vệ. Hãy giới hạn nguồn resolve bằng cấu hình repository và chính sách của repository manager.

## 6. Kiểm soát repository trong Maven

Maven có thể lấy repository từ nhiều nơi: settings.xml, POM của project, parent POM, Super POM và dependency path. Hãy xem effective configuration thay vì chỉ đọc file pom.xml đang mở.

Các lệnh kiểm tra:

~~~bash
./mvnw help:effective-settings
./mvnw help:effective-pom -Dverbose
./mvnw dependency:tree -Dverbose
~~~

Trong môi trường tổ chức, có thể buộc Maven đi qua một repository manager nội bộ bằng mirror mirrorOf=*:

~~~xml
<settings>
    <mirrors>
        <mirror>
            <id>acme-repository-manager</id>
            <name>Approved Maven proxy</name>
            <url>https://repo.acme.example/repository/maven-public/</url>
            <mirrorOf>*</mirrorOf>
        </mirror>
    </mirrors>
</settings>
~~~

URL trong ví dụ là placeholder. Repository manager cần được cấu hình để proxy các nguồn được phê duyệt, quản lý private repositories, kiểm tra policy và ghi lại nguồn tải. Mirror * khiến Maven dùng một mirror phù hợp cho mọi repository request; nó không hợp nhất nhiều mirror. Vì vậy, endpoint nội bộ phải cung cấp/proxy toàn bộ artifact và plugin mà build được phép sử dụng.

Các nguyên tắc vận hành:

- Chỉ dùng HTTPS cho repository từ xa.
- Hạn chế repository và pluginRepositories khai báo tùy ý trong POM.
- Kiểm tra cả repository dùng resolve plugin vì plugin và dependency của plugin cũng chạy mã trong build.
- Không nhúng username/password vào POM; dùng server credentials trong settings.xml hoặc secret store.
- Xem xét help:effective-settings và help:effective-pom khi CI resolve một tọa độ từ nguồn bất ngờ.
- Repository manager nên có chính sách allow/deny theo group, audit log và quy trình xử lý artifact bị quarantine.

Maven áp dụng mirror configuration trước khi tải artifact và có quy tắc chọn mirror theo mirrorOf; mirrorOf=* thường được dùng để chuyển tất cả request qua một repository manager nội bộ. Xem [Maven — Using Mirrors for Repositories](https://maven.apache.org/guides/mini/guide-mirror-settings.html) và [Maven — Setting up Multiple Repositories](https://maven.apache.org/guides/mini/guide-multiple-repositories.html).

## 7. Kiểm soát repository trong Gradle

Gradle tìm dependency trong các repository đã khai báo. Nếu nhiều repository cùng có thể phục vụ một tọa độ, build cần quy định repository nào được phép cung cấp group đó. Không chỉ dựa vào thứ tự khai báo.

Với private namespace, exclusiveContent có thể buộc group nội bộ chỉ được resolve từ repository nội bộ:

~~~kotlin
// settings.gradle.kts
dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)

    repositories {
        exclusiveContent {
            forRepository {
                maven {
                    name = "acmeInternal"
                    url = uri("https://repo.acme.example/maven")
                }
            }
            filter {
                includeGroupAndSubgroups("com.acme.internal")
            }
        }

        mavenCentral()
    }
}
~~~

Ví dụ này giả định tổ chức sở hữu toàn bộ group com.acme.internal và repository nội bộ cung cấp các module trong group đó. Với một group khác hoặc một số module riêng, hãy điều chỉnh filter đúng phạm vi. exclusiveContent có nghĩa tọa độ khớp filter chỉ được tìm ở repository đã chỉ định; Gradle sẽ không hỏi các repository khác về các tọa độ đó.

content { includeGroup(...) } thông thường chỉ lọc nội dung của một repository; nó không tự tạo tính độc quyền. Khi cần bảo đảm một group không bao giờ được lấy từ public fallback, hãy dùng exclusive content hoặc cấu hình tương đương được kiểm thử.

Cũng cần quản lý repository cho plugin trong pluginManagement.repositories ở settings.gradle(.kts). Plugin build là code thực thi trong quá trình cấu hình/build; kiểm soát dependency mà bỏ qua plugin repository sẽ để lại một đường vào khác.

Tài liệu: [Gradle — Securing Repositories](https://docs.gradle.org/current/userguide/securing_repositories.html) và [Gradle — Filtering Repository Content](https://docs.gradle.org/current/userguide/filtering_repository_content.html).

## 8. Pin version và khóa kết quả dependency resolution

Không dùng version động cho dependency quan trọng trong release build nếu cần tái lập kết quả. Các dạng như 1.+, latest.release hoặc version range có thể resolve ra version khác ở lần build sau. SNAPSHOT cũng có thể thay đổi nội dung dù tọa độ không đổi.

Với Maven:

- Khai báo version cụ thể hoặc quản lý qua BOM/dependencyManagement.
- Kiểm tra dependency tree và effective POM trong CI.
- Không dùng version range/dynamic version trong release path nếu chưa có chính sách kiểm soát.
- Quản lý version plugin Maven cụ thể; plugin cũng là dependency có thể thực thi mã.

Với Gradle, dependency locking ghi lại version đã resolve cho configuration:

~~~kotlin
// build.gradle.kts
configurations.configureEach {
    resolutionStrategy.activateDependencyLocking()
}
~~~

Tạo/cập nhật lock state trong build:

~~~bash
./gradlew test --write-locks
~~~

Commit các lockfile được sinh và review diff khi cập nhật dependency. Locking cố định **version đã resolve**; nó không chứng minh byte của artifact đúng hoặc publisher đáng tin. Cần kết hợp với dependency verification.

Gradle mô tả dependency locking tại [Locking Versions](https://docs.gradle.org/current/userguide/dependency_locking.html).

## 9. Xác minh checksum và chữ ký của dependency

Hai phép kiểm tra này trả lời hai câu hỏi khác nhau:

| Bằng chứng | Câu hỏi | Giới hạn |
| --- | --- | --- |
| SHA-256 checksum | File tải về có đúng byte so với digest kỳ vọng không? | Nếu artifact và checksum cùng bị thay thế, checksum không xác minh được publisher |
| PGP signature | File có chữ ký hợp lệ của khóa đã chọn tin cậy không? | Chữ ký hợp lệ không chứng minh khóa đó thực sự thuộc dự án nếu fingerprint chưa được xác minh |
| Provenance attestation | Builder nào đã tạo artifact, từ source/input nào và theo quy trình nào? | Chỉ có giá trị nếu tin cậy builder và xác minh các trường theo policy |

Đối với artifact Maven Central, publisher phải cung cấp PGP signatures theo yêu cầu phát hành. Consumer có thể tải artifact và signature rồi xác minh:

~~~bash
gpg --verify acme-json-2.1.0.jar.asc acme-json-2.1.0.jar
gpg --verify acme-json-2.1.0.pom.asc acme-json-2.1.0.pom
~~~

Trước đó, lấy public key và đối chiếu **full fingerprint** qua một kênh độc lập, ví dụ trang phát hành chính thức hoặc thông báo khóa được ký bởi maintainer đã tin cậy. Không tự tin cậy khóa chỉ vì keyserver trả về một khóa có cùng tên hoặc email. Khi nhóm publisher thay khóa, phải có quy trình xác minh và công bố fingerprint mới.

Tính SHA-256 của artifact:

~~~bash
sha256sum acme-json-2.1.0.jar
~~~

Trên macOS có thể dùng:

~~~bash
shasum -a 256 acme-json-2.1.0.jar
~~~

So sánh digest với giá trị được lưu trong release record hoặc nguồn độc lập đáng tin cậy. Nếu chỉ lấy artifact và checksum sidecar từ cùng một repository đang bị nghi ngờ, hai file có thể đã bị thay đồng thời.

Maven Central yêu cầu PGP signature cho các file phát hành (ngoại trừ file checksum) và công bố checksum để hỗ trợ kiểm tra tính toàn vẹn. Không coi checksum là bằng chứng danh tính; kiểm tra chữ ký cùng fingerprint mới giúp xác minh publisher. Xem [Maven — Guide to Uploading Artifacts to the Central Repository](https://maven.apache.org/repository/guide-central-repository-upload) và [Sonatype — Publishing Requirements](https://central.sonatype.org/publish/requirements/).

## 10. Bật Gradle dependency verification

Gradle có cơ chế xác minh checksum và PGP signature cho dependency được tải trong build. Khi file gradle/verification-metadata.xml tồn tại ở root project, Gradle áp dụng verification theo nội dung file đó cho artifact/metadata được dependency management engine resolve, gồm cả plugin và dependency bắc cầu.

Khởi tạo metadata cho build đã được kiểm tra:

~~~bash
./gradlew --write-verification-metadata sha256,pgp help
~~~

Lệnh tạo hoặc cập nhật:

~~~text
gradle/verification-metadata.xml
~~~

Sau khi sinh file:

1. Review từng component/version và artifact name.
2. Đối chiếu checksum quan trọng với nguồn độc lập.
3. Đối chiếu PGP fingerprint với publisher đã xác minh.
4. Kiểm tra key không rõ nguồn, key bị bỏ qua hoặc signature bất thường.
5. Commit metadata vào version control.
6. Khi nâng version dependency, review thay đổi metadata cùng với thay đổi dependency.

Một phần file có thể có dạng:

~~~xml
<component group="com.acme.libs" name="acme-json" version="2.1.0">
    <artifact name="acme-json-2.1.0.jar">
        <sha256 value="REPLACE_WITH_VERIFIED_SHA256"/>
        <pgp value="REPLACE_WITH_TRUSTED_FULL_FINGERPRINT"/>
    </artifact>
</component>
~~~

Các giá trị REPLACE_WITH_... chỉ là placeholder, không phải checksum hoặc fingerprint có thể dùng. Gradle yêu cầu full fingerprint 40 ký tự cho PGP key trong verification metadata. Không chấp nhận tự động tất cả giá trị được bootstrap chỉ vì Gradle vừa tải chúng; metadata được tạo từ một dependency đã bị xâm nhập có thể ghi nhận luôn artifact độc hại.

Gradle hỗ trợ checksum SHA-256/SHA-512 và PGP verification. Checksum kiểm tra nội dung; signature kiểm tra artifact có được ký bằng khóa được tin cậy không. Tài liệu: [Gradle — Dependency Verification](https://docs.gradle.org/current/userguide/dependency_verification.html).

## 11. Kiểm tra dependency graph, plugin và mã thực thi lúc build

Một dependency trực tiếp có thể kéo theo hàng chục dependency bắc cầu. Plugin Maven/Gradle, annotation processor, compiler plugin, build script và action CI cũng có thể chạy mã trong môi trường build.

Lệnh kiểm tra hữu ích:

~~~bash
# Maven: xem dependency graph
./mvnw dependency:tree -Dverbose

# Maven: lọc một tọa độ cụ thể
./mvnw dependency:tree -Dincludes=com.acme.libs:acme-json

# Gradle: xem runtime dependency graph
./gradlew dependencies --configuration runtimeClasspath

# Gradle: giải thích vì sao một module/version được chọn
./gradlew dependencyInsight --dependency acme-json --configuration runtimeClasspath
~~~

Review các câu hỏi:

- Artifact nào được resolve trực tiếp và artifact nào đến từ dependency bắc cầu?
- Có hai thư viện khác nhau nhưng cùng package/class name không?
- Có version cũ, không còn bảo trì hoặc có security advisory không?
- Có dependency/plugin đến từ repository không được phê duyệt không?
- Có dynamic version, SNAPSHOT hoặc version range trong release build không?
- Plugin nào có quyền truy cập file, network, environment variables hoặc secrets?
- Có dependency không cần thiết nào có thể loại bỏ không?

Với plugin và build extension, xác minh publisher, version, source, chữ ký và repository giống như dependency runtime. Không chỉ kiểm tra JAR cuối cùng; mã độc có thể chạy ở build time rồi chèn nội dung vào JAR.

## 12. SBOM: ghi lại những gì có trong artifact

Software Bill of Materials (SBOM) là danh mục các component và dependency tạo nên phần mềm. Với thư viện JVM, SBOM có thể ghi:

- Tên component và tọa độ GAV.
- Phiên bản dependency trực tiếp và bắc cầu.
- Package URL (PURL) hoặc định danh component tương ứng.
- Supplier/author nếu biết và nguồn dữ liệu.
- License, checksum và quan hệ dependency.
- Thông tin cần thiết để đối chiếu vulnerability advisory.

Hai định dạng thường gặp là **CycloneDX** và **SPDX**. SBOM giúp nhóm trả lời “artifact này chứa những dependency nào?” và hỗ trợ rà soát lỗ hổng, license, component bị thu hồi hoặc dependency lỗi thời.

SBOM có giới hạn:

- Nó không chứng minh artifact không có mã độc.
- Nó không chứng minh dependency đã được lấy từ repository đúng.
- Nó không chứng minh binary được build từ source đã review.
- Nó có thể thiếu dependency nếu công cụ sinh SBOM không quan sát được toàn bộ build/runtime graph.
- SBOM cần gắn với digest của artifact cụ thể; không dùng một SBOM chung cho mọi version.

Hãy sinh SBOM từ dependency graph đã resolve của đúng release build, review các component bất thường và lưu SBOM cùng release record. Nếu SBOM được phân phối riêng, ký hoặc đưa digest của nó vào attestation để consumer biết nó mô tả artifact nào.

## 13. Build provenance và nguồn gốc của artifact

Build provenance là thông tin có thể xác minh về **artifact được tạo ở đâu, khi nào, bằng quy trình nào và từ input nào**. Với một thư viện Maven, provenance hữu ích nên liên kết:

- Repository và commit SHA của source.
- Git tag hoặc release reference.
- Builder/CI platform và workflow identity.
- Build type, toolchain, parameters và dependencies đã resolve.
- Digest của JAR, POM, sources/Javadoc hoặc các output được phát hành.
- Thời điểm build và các metadata cần để tái dựng quy trình.

SLSA định nghĩa build provenance như một dạng attestation liên kết output với build definition, builder và resolved dependencies. Các mức Build của SLSA tăng dần yêu cầu về sự tồn tại, tính xác thực, tính đầy đủ của provenance và khả năng chống can thiệp của build platform. Không nên tự tuyên bố một mức SLSA nếu chưa đáp ứng các yêu cầu tương ứng.

Khi xác minh provenance, đừng chỉ kiểm tra rằng file attestation tồn tại. Hãy kiểm tra:

1. Subject digest trong attestation có bằng SHA-256 của JAR đã tải không?
2. Source repository và commit có đúng dự án và tag release không?
3. Builder identity có nằm trong danh sách builder được chấp nhận không?
4. Workflow và event có đúng release workflow được bảo vệ không?
5. Các external parameters có đúng với cấu hình release mong đợi không?
6. Dependencies đầu vào có đầy đủ theo mức bảo đảm của builder không?
7. Attestation signature có xác minh được và gắn với đúng identity không?

Provenance không thay thế test, code review, vulnerability scan hay chữ ký artifact. Nó cho consumer bằng chứng để so sánh artifact thực tế với artifact mà tổ chức kỳ vọng. Tài liệu: [SLSA — Build Provenance](https://slsa.dev/spec/v1.2/build-provenance) và [SLSA — Build Requirements](https://slsa.dev/spec/v1.2/build-requirements).

## 14. Bảo vệ CI/CD và quyền phát hành

Build pipeline là một phần của chuỗi cung ứng. Nếu attacker sửa workflow, chiếm runner hoặc lấy được publishing token, họ có thể phát hành artifact độc hại ngay cả khi Git tag và POM trông hợp lệ.

Các kiểm soát nên áp dụng:

- Pin Maven/Gradle Wrapper và kiểm tra distribution checksum; pin phiên bản plugin build.
- Pin GitHub Actions hoặc CI actions theo commit SHA được tổ chức phê duyệt.
- Chỉ cấp publishing token và signing capability cho job release cần dùng.
- Không cấp secret cho build chạy từ pull request hoặc source không tin cậy.
- Dùng runner ngắn hạn/ephemeral và giới hạn quyền truy cập network, filesystem, cache.
- Bảo vệ branch, tag release và environment; yêu cầu approval trước publish.
- Tách build/test khỏi job ký và upload; chỉ nhận artifact đã được tạo và kiểm tra trong pipeline tin cậy.
- Không in token, private key, passphrase hoặc toàn bộ environment vào log.
- Dùng token có quyền tối thiểu, luân chuyển khi maintainer rời nhóm hoặc nghi ngờ lộ.
- Theo dõi thay đổi bất thường ở dependency, plugin, workflow, release key và repository configuration.

Đối với ký artifact, private key không nên nằm trong repository hoặc file cấu hình build. Dùng secret manager, signing service hoặc cơ chế key management được tổ chức phê duyệt; giới hạn job có thể yêu cầu ký. Khi có thể, dùng danh tính workload/short-lived credential thay cho token dài hạn.

## 15. Quy trình review một dependency mới

Một quy trình review thực tế có thể thực hiện theo thứ tự:

~~~mermaid
flowchart TD
    A["Yêu cầu thêm dependency"] --> B["Xác minh GAV chính xác"]
    B --> C["Đối chiếu namespace và source chính thức"]
    C --> D["Kiểm tra repository origin"]
    D --> E["Review POM, release history và maintainers"]
    E --> F["Kiểm tra checksum và PGP fingerprint"]
    F --> G["Review dependency graph và vulnerabilities"]
    G --> H["Cập nhật lock / verification metadata"]
    H --> I["Cập nhật SBOM và build evidence"]
    I --> J["Review thay đổi trước khi merge"]
    J --> K["Theo dõi advisory và phát hành mới"]
~~~

Checklist review:

- [ ] GAV lấy từ tài liệu chính thức của publisher.
- [ ] groupId nằm trong namespace phù hợp và publisher có quyền sử dụng.
- [ ] artifactId không phải tên gần giống một package khác.
- [ ] Version cụ thể, không phải dynamic version hoặc SNAPSHOT trong release.
- [ ] Repository cung cấp artifact đã được phê duyệt.
- [ ] POM/SCM/source repository khớp dự án.
- [ ] Release history và maintainer activity hợp lý.
- [ ] Checksum được lấy từ nguồn đáng tin cậy.
- [ ] PGP signature hợp lệ và fingerprint đã được xác nhận độc lập.
- [ ] Dependency bắc cầu, plugin và license đã được review.
- [ ] Lockfile/verification metadata và SBOM đã được cập nhật.
- [ ] Lý do thêm dependency và người phê duyệt được ghi lại.

Nếu thiếu một bằng chứng quan trọng, ghi rõ phần nào chưa xác minh và không coi dependency đó đã được duyệt chỉ vì build thành công.

## 16. Phản ứng khi phát hiện artifact hoặc dependency đáng ngờ

Nếu một dependency có tên gây nhầm lẫn, checksum thay đổi bất thường, chữ ký không hợp lệ hoặc provenance không khớp:

1. Dừng release hoặc build đang sử dụng dependency đó.
2. Không tự động chấp nhận checksum mới hoặc thêm key mới vào danh sách trusted.
3. Ghi lại tọa độ đầy đủ, repository URL, version, digest, signature fingerprint và thời điểm resolve.
4. Giữ log CI, lockfiles, verification metadata, SBOM và provenance để điều tra.
5. Kiểm tra dependency cache và build runner; nếu nghi ngờ artifact đã được thực thi, xem xét runner/credential có thể bị ảnh hưởng.
6. Thông báo maintainer và repository manager qua kênh chính thức; theo quy trình nội bộ để quarantine tọa độ.
7. Nếu publishing token hoặc signing key có thể bị lộ, thu hồi/luân chuyển và kiểm tra các release liên quan.
8. Tạo bản sửa từ source đã xác minh, phát hành version mới và cập nhật BOM/consumer guidance.

Maven Central không sửa hoặc xóa tùy ý component đã công khai. Nếu version đã phát hành có lỗi, publisher thường phải tạo version mới có bản sửa, công bố thông tin ảnh hưởng và hướng dẫn người dùng nâng cấp. Đừng cố ghi đè cùng GAV để thay file vì consumer cần artifact đã tải hôm qua giống artifact được cung cấp ngày mai. Xem [Sonatype — Immutability of Published Components](https://central.sonatype.org/publish/requirements/immutability/).

## 17. Bài tập thực hành và câu hỏi tự kiểm tra

**Bài tập.** Một ứng dụng JVM cần thêm dependency để gọi dịch vụ thanh toán. Developer nhận được hai tọa độ gần giống nhau:

~~~text
com.acme.payments:payment-client:1.4.0
com.acrne.payments:payment-client:1.4.0
~~~

Nhóm cũng có dependency nội bộ com.acme.internal:billing-contract:2.0.0 được phục vụ từ repository riêng. Hãy:

1. Xác định các nguồn chính thức cần kiểm tra để chọn đúng tọa độ payment client.
2. So sánh namespace, POM SCM URL, source repository, maintainer và release notes của hai tọa độ.
3. Xác minh repository nào thực sự cung cấp artifact.
4. Thiết kế Gradle exclusiveContent cho com.acme.internal.
5. Mô tả cách cấu hình Maven mirror mirrorOf=* qua repository manager nội bộ.
6. Kiểm tra checksum SHA-256 và PGP signature bằng fingerprint đã xác nhận.
7. Xem dependency graph và cập nhật lock/verification metadata.
8. Sinh SBOM cho release build và lưu digest.
9. Mô tả phản ứng nếu artifact tải về có checksum khác release record.

**Câu 1.** Vì sao artifactId giống nhau không có nghĩa hai dependency là cùng một thư viện?

**Đáp án:** Component được định danh bằng cả groupId, artifactId và version. Hai groupId khác nhau tạo ra hai tọa độ GAV khác nhau, có thể thuộc hai publisher và source khác nhau.

**Câu 2.** Namespace được xác minh trong Central Portal có thay thế PGP signature không?

**Đáp án:** Không. Namespace verification kiểm tra quyền publish đối với một namespace. PGP signature giúp xác minh file khớp với khóa ký; hai cơ chế bổ sung cho nhau.

**Câu 3.** Checksum SHA-256 khớp có chứng minh publisher hợp lệ không?

**Đáp án:** Không. Nó chứng minh file khớp với digest đã biết. Nếu digest đến từ cùng nguồn đã bị xâm nhập, artifact và checksum có thể bị thay cùng nhau. Cần nguồn checksum đáng tin cậy và chữ ký để xác minh danh tính.

**Câu 4.** Vì sao nên dùng exclusiveContent cho group nội bộ trong Gradle?

**Đáp án:** Nó buộc các tọa độ thuộc group được chỉ định chỉ được resolve từ repository nội bộ, ngăn public repository trở thành nguồn thay thế cho dependency nội bộ.

**Câu 5.** Dependency locking có thay thế dependency verification không?

**Đáp án:** Không. Locking ghi lại version đã resolve; verification kiểm tra checksum/chữ ký của artifact và metadata. Cần cả hai nếu muốn kiểm soát version lẫn nội dung tải về.

**Câu 6.** SBOM có chứng minh artifact được build từ commit release không?

**Đáp án:** Không. SBOM liệt kê component/dependency có trong sản phẩm. Build provenance mới liên kết output digest với source, builder, workflow và build inputs.

**Câu 7.** Nếu PGP signature hợp lệ nhưng fingerprint không thuộc publisher dự kiến, có nên chấp nhận artifact không?

**Đáp án:** Không. Chữ ký chỉ chứng minh file được ký bởi khóa tương ứng; phải xác minh khóa thuộc publisher mong đợi qua kênh độc lập trước khi tin cậy.

---

## Tài liệu tham khảo chính thức

- [Sonatype — Register a Namespace](https://central.sonatype.org/register/namespace/)
- [Sonatype — GroupId vs Namespace](https://central.sonatype.org/faq/namespaces-vs-groupids/)
- [Sonatype — Publishing Requirements](https://central.sonatype.org/publish/requirements/)
- [Sonatype — Immutability of Published Components](https://central.sonatype.org/publish/requirements/immutability/)
- [Apache Maven — Using Mirrors for Repositories](https://maven.apache.org/guides/mini/guide-mirror-settings.html)
- [Apache Maven — Setting up Multiple Repositories](https://maven.apache.org/guides/mini/guide-multiple-repositories.html)
- [Gradle — Securing Repositories](https://docs.gradle.org/current/userguide/securing_repositories.html)
- [Gradle — Filtering Repository Content](https://docs.gradle.org/current/userguide/filtering_repository_content.html)
- [Gradle — Dependency Verification](https://docs.gradle.org/current/userguide/dependency_verification.html)
- [Gradle — Dependency Locking](https://docs.gradle.org/current/userguide/dependency_locking.html)
- [OWASP — Top 10 Risks for Open Source Software](https://owasp.org/projects/top-10-risks-for-open-source-software)
- [SLSA — Build Provenance](https://slsa.dev/spec/v1.2/build-provenance)
- [SLSA — Build Requirements](https://slsa.dev/spec/v1.2/build-requirements)

Các ví dụ GAV, domain, repository và fingerprint trong bài là dữ liệu giả định. Khi áp dụng, lấy thông tin từ Central Portal, website/source repository chính thức và chính sách trust của tổ chức. Tài liệu Maven, Gradle, Sonatype, OWASP và SLSA có thể thay đổi theo phiên bản; hãy đối chiếu tài liệu hiện hành trước khi triển khai.

**Nguyên tắc áp dụng:** Kiểm tra đúng GAV và quyền sở hữu namespace trước khi thêm thư viện; giới hạn repository có thể cung cấp tọa độ; xác minh checksum và chữ ký bằng nguồn tin cậy; khóa dependency graph; lưu SBOM và provenance gắn với digest artifact. Không để một tên package hợp lý hoặc một lần build thành công thay thế cho bằng chứng về nguồn gốc.

