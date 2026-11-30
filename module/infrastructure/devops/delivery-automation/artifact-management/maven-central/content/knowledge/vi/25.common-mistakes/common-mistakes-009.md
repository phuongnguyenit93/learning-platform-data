# Cho rằng có thể sửa hoặc xóa release công khai để dùng lại cùng phiên bản

## 1. Quy tắc bất biến của release trên Maven Central

Một release đã được publish lên Maven Central là **bất biến**. Publisher không thể sửa nội dung JAR, thay POM, cập nhật sources/Javadoc, ghi đè checksum/chữ ký hoặc xóa component đã công khai để dùng lại cùng tọa độ GAV và version.

Ví dụ component:

~~~text
com.acme.platform:slugify-core:1.2.0
~~~

Khi version 1.2.0 đã ở trạng thái PUBLISHED, các file thuộc release đó phải tiếp tục đại diện cho đúng nội dung đã được công bố. Nếu phát hiện bug hoặc metadata sai, cần phát hành version mới, chẳng hạn 1.2.1, thay vì upload lại nội dung khác dưới 1.2.0.

Quy tắc này áp dụng cả khi phát hiện lỗi chỉ vài phút sau khi publish. Sonatype giải thích rằng người dùng có thể đã tải artifact, lưu trong local cache hoặc dùng nó trong một bản build; thay đổi bytes phía repository sẽ khiến cùng một GAV/version có nội dung khác nhau tùy thời điểm và nơi tải. Xem [FAQ về sửa hoặc xóa component đã publish](https://central.sonatype.org/faq/can-i-change-a-component/).

~~~mermaid
flowchart TD
    A["Release candidate"] --> B["Upload deployment"]
    B --> C["PENDING / VALIDATING"]
    C --> D{"Validation"}
    D -->|FAILED| E["Sửa bundle và tạo deployment mới"]
    D -->|VALIDATED| F{"Đã Publish?"}
    F -->|Chưa| G["Có thể Drop deployment"]
    F -->|Có| H["PUBLISHED: bất biến"]
    H --> I["Sửa source và metadata"]
    I --> J["Tăng version"]
    J --> K["Build, ký, kiểm tra"]
    K --> L["Publish version mới"]
    L --> M["Thông báo consumer nâng cấp"]
~~~

## 2. Vì sao Maven Central giữ nguyên release đã publish?

Tính bất biến bảo vệ khả năng build lặp lại và độ tin cậy của dependency.

### 2.1. Cùng GAV phải trả về cùng nội dung

Consumer khai báo:

~~~xml
<dependency>
  <groupId>com.acme.platform</groupId>
  <artifactId>slugify-core</artifactId>
  <version>1.2.0</version>
</dependency>
~~~

Maven, Gradle và repository manager có thể tải artifact rồi lưu trong cache. Một consumer khác có thể đã tải cùng version vào ngày hôm trước. Nếu publisher thay JAR ở Central hôm nay, hai consumer dùng cùng dependency declaration có thể nhận hai bộ bytes khác nhau.

Điều đó gây ra các vấn đề:

- Build không còn tái lập được từ cùng dependency coordinates.
- Kết quả kiểm tra checksum có thể khác giữa các lần tải.
- Chữ ký GPG/PGP không còn khớp với file nếu bytes bị thay.
- Repository proxy, mirror và local cache có thể giữ bản cũ trong khi nguồn gốc trả bản mới.
- Việc điều tra lỗi production khó xác định chính xác binary mà một hệ thống đã chạy.

### 2.2. Checksum và chữ ký cần có giá trị ổn định

Checksum giúp phát hiện nội dung file thay đổi. Chữ ký GPG/PGP giúp kiểm tra file có khớp với chữ ký của publisher hay không. Nếu một version có thể bị thay đổi sau khi publish, ý nghĩa của các bằng chứng này sẽ suy yếu.

Vì vậy, một release version cần được xem là một bản ghi bất biến: nếu nội dung thay đổi, tạo một version mới với POM, artifact, checksum và chữ ký mới.

### 2.3. Release đã publish vẫn có thể nằm trong cache của người dùng

Xóa một file khỏi một nơi phân phối không thể đảm bảo mọi bản sao đã biến mất khỏi:

- Local Maven repository như ~/.m2/repository.
- Gradle dependency cache.
- Nexus/Artifactory proxy hoặc mirror của tổ chức.
- Cache trong CI runner.
- Image/container hoặc sản phẩm đã đóng gói dependency.
- Các hệ thống downstream đã tải và lưu artifact.

Đây là một lý do quan trọng khiến việc xóa release công khai không phải cơ chế sửa lỗi phù hợp.

## 3. Phân biệt deployment chưa publish và component đã PUBLISHED

Không được nhầm nút **Drop deployment** trong Central Publisher Portal với việc xóa một component đã công khai.

| Trạng thái | Ý nghĩa | Có thể Drop? | Hành động phù hợp |
| --- | --- | --- | --- |
| PENDING | Deployment đã upload, đang chờ xử lý | API không mô tả Drop cho trạng thái này | Chờ trạng thái tiếp theo, không upload trùng |
| VALIDATING | Portal đang kiểm tra bundle | API không mô tả Drop cho trạng thái này | Chờ validation |
| VALIDATED | Bundle hợp lệ nhưng chưa publish | Có | Nếu không muốn phát hành, Drop deployment |
| FAILED | Deployment validation/publishing thất bại | Có | Giữ bằng chứng nếu cần Support; sau đó Drop khi phù hợp |
| PUBLISHING | Đang đồng bộ ra Maven Central | API không nêu đây là trạng thái Drop | Theo dõi đến trạng thái cuối |
| PUBLISHED | Component đã công khai | Không | Phát hành version mới để sửa |

Theo Publisher API, Drop được hỗ trợ cho deployment ở trạng thái VALIDATED hoặc FAILED. Đây là thao tác dọn một deployment chưa trở thành release công khai. Nó không phải API xóa artifact đã PUBLISHED. Nếu deployment FAILED cần Sonatype Support điều tra, không Drop trước khi Support yêu cầu vì file của deployment có thể hữu ích cho việc phân tích. Xem [Publisher API](https://central.sonatype.org/publish/publish-portal-api/).

### 3.1. Khi bundle chưa publish nhưng phát hiện sai

Ví dụ:

- Upload nhầm version.
- POM sai artifactId.
- Sources JAR thuộc module khác.
- Chữ ký không hợp lệ.
- JAR chứa file không được phép phát hành.

Cách xử lý:

1. Xem deployment state trong Portal.
2. Nếu PENDING hoặc VALIDATING, chờ kết quả; không giả định có thể xóa ngay.
3. Nếu VALIDATED và không muốn publish, Drop deployment.
4. Nếu FAILED, lưu Validation Results/log trước khi Drop; giữ deployment nếu cần Support.
5. Sửa source/build configuration.
6. Tạo bundle mới và upload thành deployment mới.
7. Chỉ Publish sau khi kiểm tra đúng GAV và toàn bộ file.

Portal Guide cũng hướng dẫn sửa lỗi trong local build rồi tạo một deployment mới với ZIP đã cập nhật. Xem [Central Publisher Portal Guide](https://central.sonatype.org/publish/publish-portal-guide/).

### 3.2. Khi component đã PUBLISHED

Sau khi deployment đạt PUBLISHED, không thể Drop để thu hồi component, sửa POM hoặc thay JAR. Hãy giữ nguyên release cũ và chuẩn bị version mới.

Không gửi yêu cầu upload cùng GAV/version với nội dung đã sửa. Việc đó không phải cơ chế cập nhật release và có thể bị từ chối vì chính sách không cho redeploy release.

## 4. Cách sửa bug bằng version mới

Giả sử release hiện tại:

~~~text
com.acme.platform:slugify-core:1.2.0
~~~

Sau publish, nhóm phát hiện hàm slugify() xử lý Unicode sai trong một số trường hợp. Bản sửa tương thích ngược được phát hành thành:

~~~text
com.acme.platform:slugify-core:1.2.1
~~~

POM mới:

~~~xml
<groupId>com.acme.platform</groupId>
<artifactId>slugify-core</artifactId>
<version>1.2.1</version>
~~~

Quy trình:

1. Tạo issue và ghi rõ lỗi ảnh hưởng đến release nào.
2. Sửa source code và bổ sung regression test.
3. Cập nhật version của module và các module liên quan nếu cần.
4. Kiểm tra POM, sources/Javadoc, checksum và chữ ký.
5. Build consumer test để xác nhận API và dependency.
6. Publish version mới.
7. Xác nhận deployment đạt PUBLISHED.
8. Cập nhật release notes, tài liệu và thông báo cho consumer.

### 4.1. Chọn version theo mức độ thay đổi

Nếu dự án dùng Semantic Versioning:

| Thay đổi | Ví dụ từ 1.2.0 | Version thường phù hợp |
| --- | --- | --- |
| Sửa bug, giữ tương thích API | 1.2.1 | Patch |
| Thêm chức năng tương thích ngược | 1.3.0 | Minor |
| Thay đổi breaking API | 2.0.0 | Major |

Đây là quy tắc lựa chọn theo SemVer của dự án. Nếu dự án có versioning policy riêng, hãy áp dụng policy đã công bố và giải thích migration cho consumer.

Không chọn một version đã từng publish, kể cả khi version đó được xem là "nháp" trong nội bộ. Release coordinates công khai phải được coi là đã sử dụng vĩnh viễn.

## 5. Những loại lỗi không thể sửa bằng cách upload lại cùng version

| Lỗi phát hiện sau publish | Cách xử lý |
| --- | --- |
| Bug trong bytecode/JAR | Sửa code, test và publish version mới |
| Sai POM dependency hoặc scope | Sửa POM và publish version mới |
| Thiếu hoặc sai sources/Javadoc | Tạo lại sources/Javadoc và publish version mới |
| Sai license, developers, SCM hoặc description | Sửa metadata và publish version mới |
| JAR chứa nhầm file hoặc secret | Xử lý sự cố, phát hành bản sạch với version mới; đánh giá tác động bảo mật |
| Sai classifier hoặc artifact phụ | Publish version mới có bộ classifier đúng |
| Sai GAV hoặc namespace coordinate | Xác định tọa độ đúng, publish component tại coordinate hợp lệ và lập kế hoạch migration |
| Chữ ký không khớp hoặc checksum sai | Tạo lại artifact/sidecar và publish version mới |
| Consumer không tương thích | Sửa API hoặc dependency rồi phát hành version mới phù hợp |

Nếu chỉ có lỗi trong tài liệu bên ngoài repository artifact, có thể sửa website, README hoặc release notes trong source repository rồi phát hành tài liệu cập nhật ở kênh đó. Tuy nhiên, POM và file đã publish trên Central vẫn không đổi.

## 6. Cập nhật BOM và dự án đa module

Với dự án nhiều module, phát hành version mới cần đồng bộ các tọa độ liên quan.

Ví dụ release cũ:

~~~text
platform-bom: 4.2.0
platform-core: 4.2.0
platform-json: 4.2.0
~~~

Bản sửa:

~~~text
platform-bom: 4.2.1
platform-core: 4.2.1
platform-json: 4.2.1
~~~

BOM mới cần quản lý version mới:

~~~xml
<dependencyManagement>
  <dependencies>
    <dependency>
      <groupId>com.acme.platform</groupId>
      <artifactId>platform-core</artifactId>
      <version>4.2.1</version>
    </dependency>
    <dependency>
      <groupId>com.acme.platform</groupId>
      <artifactId>platform-json</artifactId>
      <version>4.2.1</version>
    </dependency>
  </dependencies>
</dependencyManagement>
~~~

Không sửa BOM version 4.2.0 đã publish để trỏ sang 4.2.1. Publish BOM version 4.2.1 và hướng dẫn consumer import BOM mới.

Nếu parent POM hoặc module khác cũng có thay đổi, xác định rõ GAV nào cần phát hành mới. Không bắt buộc mọi module tăng version nếu component đó không đổi và chính sách versioning của dự án cho phép tái sử dụng dependency đã publish; nhưng mọi POM/BOM mới phải tham chiếu chính xác các version đã tồn tại.

## 7. Hướng dẫn consumer nâng cấp

Sau khi version mới đã được publish, consumer cần chủ động đổi dependency.

Trước:

~~~xml
<dependency>
  <groupId>com.acme.platform</groupId>
  <artifactId>slugify-core</artifactId>
  <version>1.2.0</version>
</dependency>
~~~

Sau:

~~~xml
<dependency>
  <groupId>com.acme.platform</groupId>
  <artifactId>slugify-core</artifactId>
  <version>1.2.1</version>
</dependency>
~~~

Với Gradle Kotlin DSL:

~~~kotlin
dependencies {
    implementation("com.acme.platform:slugify-core:1.2.1")
}
~~~

Nếu consumer dùng BOM, cập nhật version BOM:

~~~xml
<dependencyManagement>
  <dependencies>
    <dependency>
      <groupId>com.acme.platform</groupId>
      <artifactId>platform-bom</artifactId>
      <version>4.2.1</version>
      <type>pom</type>
      <scope>import</scope>
    </dependency>
  </dependencies>
</dependencyManagement>
~~~

Không cần sửa cache để biến 1.2.0 thành 1.2.1. Hai version là hai dependency coordinates riêng. Có thể xóa cache local để chẩn đoán một lỗi tải xuống, nhưng hành động đó không thay đổi nội dung trên Central và không phải cách sửa release.

## 8. Deprecation, advisory và thông báo release lỗi

Không thể xóa release cũ, nhưng maintainer có thể giúp consumer tránh tiếp tục dùng nó.

Các biện pháp hữu ích:

- Đánh dấu version lỗi trong release notes và trang tài liệu.
- Công bố version thay thế và nêu rõ lỗi đã được sửa.
- Mô tả mức độ ảnh hưởng, điều kiện kích hoạt bug và cách kiểm tra hệ thống có bị ảnh hưởng không.
- Cập nhật README, website, changelog và thông báo bảo mật.
- Nếu có CVE/GHSA hoặc advisory, liên kết advisory với các version bị ảnh hưởng và version đã sửa.
- Cập nhật BOM hoặc dependency constraints trong những project do cùng tổ chức duy trì.
- Thông báo cho các downstream maintainers nếu thư viện được dùng rộng rãi.

Không nói rằng version cũ đã bị thu hồi hoặc không còn tải được nếu nó vẫn tồn tại trên Central. Dùng cách diễn đạt chính xác như "1.2.0 có lỗi X; khuyến nghị nâng cấp lên 1.2.1".

### 8.1. Ví dụ release note

~~~markdown
## 1.2.1

- Fixed Unicode normalization for supplementary characters.
- Recommended upgrade for users of 1.2.0 affected by issue #123.

## Affected release

Version 1.2.0 remains available on Maven Central and is immutable.
Applications affected by this issue should upgrade to 1.2.1.
~~~

Đây là ví dụ nội dung; thay bằng lỗi, issue và version thực tế.

## 9. Xử lý khi release chứa secret hoặc có rủi ro bảo mật

Nếu JAR, sources, POM hoặc classifier đã public chứa token, private key, mật khẩu hoặc dữ liệu nhạy cảm, hãy xử lý như một sự cố bảo mật.

1. **Thu hồi hoặc rotate secret ngay.** Giả định secret đã bị lộ; không chờ artifact biến mất.
2. Xác định component/version/file bị ảnh hưởng và thời gian công khai.
3. Kiểm tra code, CI logs, package contents và các nơi secret có thể đã được tái sử dụng.
4. Xây dựng bản sạch không chứa secret.
5. Publish version mới với checksum và chữ ký mới.
6. Thông báo rõ version bị ảnh hưởng và version thay thế.
7. Nếu có nghĩa vụ pháp lý hoặc dữ liệu cá nhân, liên hệ Sonatype Support và bộ phận pháp lý/bảo mật để hỏi quy trình phù hợp. Không cam kết rằng artifact công khai sẽ bị xóa.

Việc rotate credential bảo vệ hệ thống sử dụng secret; phát hành version mới sửa nội dung package. Hai việc này cần thực hiện song song.

## 10. Nếu groupId hoặc artifactId đã publish bị chọn sai

Nếu release đã public dưới tọa độ không mong muốn, không thể sửa tọa độ cũ bằng cách thay POM cùng version.

Ví dụ:

~~~text
Coordinate đã public:
org.example:slugify-core:1.2.0

Coordinate đúng dự định:
com.acme.platform:slugify-core:1.2.1
~~~

Cần xem đây là migration giữa các tọa độ:

- Xác nhận namespace mới thuộc quyền publisher.
- Publish component tại tọa độ hợp lệ.
- Chọn version mới theo lịch sử release của tọa độ mới.
- Cập nhật mọi dependency declaration, BOM, parent và tài liệu.
- Thông báo rõ tọa độ cũ vẫn tồn tại và consumer cần chuyển sang tọa độ mới.
- Không cố upload POM thay thế cho org.example:slugify-core:1.2.0.

Nếu dự án muốn cung cấp cơ chế chuyển hướng Maven bằng POM relocation, hãy xem đó là một release mới được publish ở version mới của tọa độ cũ, sau khi kiểm tra hành vi consumer và yêu cầu Central. Nó không sửa được version cũ đã công khai và không đảm bảo mọi build tool hoặc repository mirror sẽ tự chuyển đổi ngay.

## 11. Ngoại lệ khẩn cấp không phải quyền tự sửa release

Sonatype có công bố một trang **Central Approved Remediation for Emergencies (CARE)**, nhưng trang này hiện được ghi rõ là **draft policy** để lấy ý kiến; nội dung có thể được sửa lớn hoặc không được triển khai.

Bản dự thảo mô tả cơ chế Central có thể phê duyệt một release khắc phục khẩn cấp mới dưới coordinate hiện có trong một số tình huống rủi ro hệ sinh thái nghiêm trọng, ví dụ vulnerability ảnh hưởng rộng trong dự án bỏ hoang hoặc maintainer không thể phản hồi kịp thời. Cơ chế này:

- Không sửa hoặc xóa release cũ.
- Không tạo quyền publish chung cho bên thứ ba.
- Yêu cầu Central phê duyệt và kiểm chứng.
- Giới hạn cho remediation khẩn cấp, không dùng cho feature hoặc bảo trì thông thường.
- Có thể yêu cầu provenance, source, patch, SBOM, VEX và bằng chứng build.

Không tự dùng suffix -care hoặc tự publish vào namespace của maintainer khác. Bản dự thảo nêu suffix CARE là reserved và chỉ được dùng nếu Central phê duyệt theo chương trình. Với sự cố bảo mật nghiêm trọng, liên hệ Sonatype và phối hợp với maintainer/security team; không coi CARE là cách ghi đè release version thông thường.

## 12. Phân biệt lỗi release với lỗi cache hoặc Search index

Đôi khi người phát hành tưởng artifact đã bị xóa hoặc cần upload lại vì không tìm thấy trong giao diện Search. Hãy xác định đúng trạng thái trước khi hành động.

| Dấu hiệu | Có thể là | Cách kiểm tra |
| --- | --- | --- |
| Deployment PUBLISHED, Search chưa hiển thị | Search index chưa cập nhật | Kiểm tra repository path trực tiếp và chờ index |
| Repository URL trả file, local Maven vẫn dùng bytes cũ | Local cache hoặc mirror đang giữ bản đã tải | Kiểm tra cache/mirror; không republish cùng GAV |
| Upload lần hai cùng GAV/version bị từ chối | Release đã tồn tại | Kiểm tra lịch sử release và chọn version mới |
| Portal chỉ hiển thị deployment cũ trong Deployments tab | Deployment history, không phải danh sách component công khai | Kiểm tra deployment state và repository path |
| Deployment FAILED | Bundle chưa được publish thành công | Đọc Validation Results, sửa bundle và tạo deployment mới |
| Deployment VALIDATED | Bundle đã qua validation, chưa nhất thiết public | Review rồi Publish hoặc Drop nếu không phát hành |

Trang Deployments của Portal có thể dọn lịch sử deployment sau 90 ngày. Điều đó không đồng nghĩa artifact đã publish bị xóa; hai hệ thống lưu trữ có mục đích khác nhau.

## 13. Quy trình release an toàn để tránh phải sửa version đã public

### Trước khi Publish

- Khóa release tag và commit SHA.
- Kiểm tra GAV và version.
- Kiểm tra POM metadata, dependencies và scope.
- Kiểm tra JAR, sources/Javadoc và classifier.
- Xác minh checksum và chữ ký GPG/PGP.
- Chạy consumer project độc lập với đúng GAV/version.
- Review nội dung bundle và deployment validation.
- Với USER_MANAGED, chỉ Publish sau approval.

### Sau khi Publish

- Xác nhận deployment đạt PUBLISHED.
- Tải POM/JAR từ repository path và kiểm tra digest.
- Lưu deployment ID, commit, bundle hash và release record.
- Cập nhật release notes và BOM nếu có.
- Chạy consumer smoke test từ Maven Central.
- Theo dõi báo cáo lỗi và chuẩn bị version tiếp theo nếu cần.

### Nếu phát hiện sai trước Publish

- Giữ deployment ID và đọc trạng thái.
- Nếu deployment VALIDATED hoặc FAILED, Drop nếu không cần giữ bằng chứng cho Support.
- Sửa build/bundle.
- Tạo deployment mới.
- Chỉ publish candidate đã được kiểm tra.

### Nếu phát hiện sai sau Publish

- Không thử sửa/xóa cùng version.
- Sửa source và metadata.
- Tăng version theo versioning policy.
- Build, ký, checksum và kiểm tra lại.
- Publish version mới.
- Công bố hướng dẫn nâng cấp và advisory nếu cần.

## 14. Checklist tránh sai lầm "release đã public vẫn sửa được"

### Nhận diện trạng thái

- [ ] Phân biệt deployment Portal với component đã publish.
- [ ] Kiểm tra deploymentState trước khi thao tác.
- [ ] Không nhầm Drop deployment với xóa component public.
- [ ] Không nhầm dọn deployment history sau 90 ngày với xóa artifact.

### Khi phát hiện lỗi

- [ ] Xác định lỗi trong code, POM, classifier, signature hay metadata.
- [ ] Nếu chưa publish, xử lý deployment theo trạng thái được hỗ trợ.
- [ ] Nếu đã PUBLISHED, giữ nguyên GAV/version cũ.
- [ ] Chọn version mới theo SemVer hoặc versioning policy.
- [ ] Cập nhật BOM/parent và các module liên quan.
- [ ] Tạo lại checksum và chữ ký cho file mới.

### Consumer và thông báo

- [ ] Có release notes mô tả lỗi và version thay thế.
- [ ] Consumer dependency được cập nhật sang version mới.
- [ ] Advisory được công bố nếu có ảnh hưởng bảo mật.
- [ ] Không tuyên bố version cũ đã bị xóa/thu hồi nếu nó vẫn public.
- [ ] Lưu bằng chứng release và deployment để truy vết.

## 15. Bài tập thực hành

1. Publish một component thử nghiệm version 1.0.0 trong môi trường phù hợp. Sau khi đạt PUBLISHED, thử upload một JAR khác cùng GAV/version và ghi lại kết quả.
2. Tạo deployment VALIDATED nhưng chưa Publish. Dùng Portal hoặc Publisher API Drop deployment và giải thích vì sao thao tác này không giống xóa release đã công khai.
3. Tạo deployment FAILED, lưu Validation Results rồi Drop; so sánh với trường hợp cần giữ deployment để gửi Support.
4. Giả sử version 1.2.0 có bug Unicode. Thiết kế patch release 1.2.1 và liệt kê những file cần tạo lại.
5. Giả sử BOM 4.2.0 quản lý core/json 4.2.0. Tạo BOM 4.2.1 quản lý các module đã sửa và cập nhật consumer.
6. Viết release note thông báo version cũ còn tồn tại nhưng có lỗi và version mới là bản thay thế.
7. Mô phỏng secret bị đóng gói trong JAR. Viết incident checklist gồm rotate secret, xác định ảnh hưởng, phát hành bản sạch và thông báo.
8. Tạo hai consumer project: một dùng version cũ và một dùng version mới. So sánh GAV và dependency resolution.
9. Đọc draft CARE policy của Sonatype. Phân biệt remediation khẩn cấp được Central phê duyệt với quyền publish thông thường của maintainer.
10. Viết runbook xử lý lỗi phát hiện trước Publish và lỗi phát hiện sau PUBLISHED.

## 16. Câu hỏi tự đánh giá

1. Vì sao Maven Central không cho sửa hoặc xóa component đã publish?
2. Tính bất biến giúp checksum, chữ ký và build reproducibility như thế nào?
3. Vì sao cùng GAV/version không được trả về các bytes khác nhau theo thời điểm?
4. Drop một deployment VALIDATED khác gì xóa component PUBLISHED?
5. Trạng thái nào của deployment được Publisher API hỗ trợ Drop?
6. Nếu phát hiện bug sau khi publish 1.2.0, nên chọn version nào theo SemVer khi fix tương thích ngược?
7. Vì sao không nên upload lại cùng version dù chỉ sửa một trường POM?
8. Consumer cần thay đổi gì để sử dụng version mới?
9. Nếu release cũ chứa secret, vì sao phải rotate secret thay vì chỉ publish JAR mới?
10. Việc Portal dọn deployment history sau 90 ngày có làm artifact public biến mất không?
11. CARE là gì và vì sao maintainer không thể tự dùng suffix CARE?
12. Nếu sai groupId đã public, cần lập kế hoạch migration như thế nào?

## Tài liệu tham khảo

- Sonatype — [Can I change, modify, delete, remove, or update a component on Central?](https://central.sonatype.org/faq/can-i-change-a-component/): chính sách bất biến và yêu cầu phát hành version mới khi có bug.
- Sonatype — [Immutability of Published Components](https://central.sonatype.org/publish/requirements/immutability/): lý do bảo vệ build reproducibility, checksum, chữ ký và cách khắc phục bằng patch release.
- Sonatype — [Publish Portal API](https://central.sonatype.org/publish/publish-portal-api/): trạng thái deployment và điều kiện Drop cho VALIDATED/FAILED.
- Sonatype — [Central Publisher Portal Guide](https://central.sonatype.org/publish/publish-portal-guide/): Validation Results, tạo deployment mới sau khi sửa bundle và dọn deployment history.
- Sonatype — [Central Approved Remediation for Emergencies (CARE) — Draft Policy](https://central.sonatype.org/policies/care-policy/): cơ chế dự thảo cho remediation khẩn cấp, phạm vi, phê duyệt và versioning.
- Apache Maven — [Guide to uploading artifacts to the Central Repository](https://maven.apache.org/repository/guide-central-repository-upload.html): release chỉ được publish như bản phát hành và Central không thay thế release đã publish.
- Apache Maven — [Maven Artifacts](https://maven.apache.org/repositories/artifacts.html): tọa độ artifact và cách Maven định danh dependency.

