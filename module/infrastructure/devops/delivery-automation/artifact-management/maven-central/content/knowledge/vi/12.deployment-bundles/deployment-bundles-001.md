# Deployment bundle là gì và chứa những thành phần nào?

## 1. Deployment bundle nằm ở đâu trong quy trình phát hành?

Khi phát hành một thư viện JVM lên Maven Central qua **Central Publisher Portal**, người phát hành cần gửi một tập hợp artifact và metadata để Portal kiểm tra. Tập hợp này được đóng gói thành **deployment bundle**.

Deployment bundle thường là một tệp ZIP chứa các file theo cấu trúc repository Maven. Bên trong có thể có một hoặc nhiều tọa độ artifact (GAV), mỗi tọa độ gồm POM và file phân phối tương ứng, cùng chữ ký và các file kiểm tra tính toàn vẹn theo cấu hình công cụ xuất bản.

Ví dụ, nhóm phát hành thư viện `com.example:telemetry-core:1.5.0`. Bundle có thể chứa:

- POM mô tả GAV, license, SCM, developers và dependency.
- JAR chính chứa class và resource của thư viện.
- Sources JAR và Javadoc JAR cho người dùng và IDE.
- Chữ ký OpenPGP/PGP dạng file `.asc` cho các file được ký.
- Checksum được công cụ xuất bản tạo theo cấu hình.

**Bundle không phải là một JAR duy nhất.** JAR là một artifact nằm trong bundle; bundle là đơn vị đóng gói được gửi lên Portal để tạo deployment.

Trong module **DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL**, hiểu đúng bundle giúp người phát hành chuẩn bị đúng cấu trúc file, ký artifact, kiểm tra POM và xác nhận một release có thể được Maven/Gradle tiêu thụ với nguồn gốc rõ ràng.

### Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích deployment bundle là gì và phân biệt bundle, artifact, deployment và release.
2. Nhận diện các file và thư mục thường có trong một bundle theo Maven repository layout.
3. Xác định vai trò của POM, JAR, sources/Javadoc, chữ ký và checksum.
4. Đóng gói nhiều artifact hoặc nhiều module trong một bundle mà không sai đường dẫn GAV.
5. Kiểm tra bundle trước khi upload và hiểu các bước Portal validation, publish.

## 2. Phân biệt bundle, artifact, deployment và release

Các khái niệm liên quan nhưng không đồng nghĩa:

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Artifact** | Một file được phân phối, ví dụ JAR, POM, sources hoặc Javadoc | `telemetry-core-1.5.0.jar` |
| **GAV** | Tọa độ định danh Maven: groupId, artifactId, version | `com.example:telemetry-core:1.5.0` |
| **Deployment bundle** | Tệp ZIP chứa các artifact và metadata theo repository layout | `telemetry-release-1.5.0.zip` |
| **Deployment** | Bản upload được Portal tiếp nhận và theo dõi trạng thái validation/publish | Deployment ID do Portal trả về |
| **Release trên Maven Central** | Artifact đã được publish và phân phối công khai | GAV có thể resolve từ Maven Central |

Một bundle có thể chứa nhiều GAV, ví dụ thư viện lõi, module exporter và BOM được phát hành cùng đợt. Sau khi upload, Portal tạo một deployment để xử lý bundle đó. Deployment chỉ trở thành release công khai sau khi validation và bước publish hoàn tất.

~~~mermaid
flowchart LR
    A["Maven/Gradle build"] --> B["JAR + POM + sources/Javadoc"]
    B --> C["Ký và tạo checksum"]
    C --> D["Deployment bundle ZIP"]
    D --> E["Central Publisher Portal"]
    E --> F["Deployment: validate"]
    F --> G{"Validation đạt?"}
    G -->|Không| H["Đọc lỗi, sửa và tạo bundle mới"]
    H --> B
    G -->|Có| I["Publish"]
    I --> J["Maven Central: release công khai"]
~~~

Bundle là đầu vào của Portal; trạng thái deployment là kết quả xử lý đầu vào; release là kết quả được công bố.

## 3. Cấu trúc bundle theo Maven repository layout

Maven repository lưu file theo đường dẫn được suy ra từ GAV. Với:

~~~text
groupId    = com.example
artifactId = telemetry-core
version    = 1.5.0
~~~

Đường dẫn thư mục của version là:

~~~text
com/example/telemetry-core/1.5.0/
~~~

Các dấu chấm trong `groupId` được đổi thành dấu gạch chéo. Bên trong thư mục version là các file được đặt tên theo artifactId, version, classifier (nếu có) và extension.

Ví dụ bundle ZIP cho một thư viện:

~~~text
telemetry-release-1.5.0.zip
├── com/
│   └── example/
│       └── telemetry-core/
│           └── 1.5.0/
│               ├── telemetry-core-1.5.0.pom
│               ├── telemetry-core-1.5.0.jar
│               ├── telemetry-core-1.5.0-sources.jar
│               ├── telemetry-core-1.5.0-javadoc.jar
│               ├── telemetry-core-1.5.0.pom.asc
│               ├── telemetry-core-1.5.0.jar.asc
│               ├── telemetry-core-1.5.0-sources.jar.asc
│               ├── telemetry-core-1.5.0-javadoc.jar.asc
│               └── ... checksum files nếu công cụ tạo
~~~

Đây là cấu trúc minh họa. Tập file chính xác phụ thuộc packaging, classifier, cấu hình build và yêu cầu Portal tại thời điểm phát hành.

### Quy tắc đường dẫn quan trọng

- ZIP phải chứa các đường dẫn repository ở **ngay gốc archive**. Tránh đặt tất cả bên trong một thư mục bao ngoài như `telemetry-release-1.5.0/com/example/...` nếu công cụ nhận bundle yêu cầu root repository layout.
- Đường dẫn phải khớp GAV; không đặt nhầm groupId, artifactId hoặc version.
- Tên file phải khớp quy tắc Maven: `artifactId-version[-classifier].extension`.
- Các file của cùng một version nằm trong cùng thư mục version.
- Không trộn file của một release với file SNAPSHOT.
- Không đưa project source ZIP, thư mục `target/` hoặc `build/` nguyên trạng vào bundle.

Nếu bundle chứa nhiều artifact, mỗi GAV có thư mục riêng theo cùng cấu trúc.

## 4. Các thành phần chính bên trong bundle

### POM: mô tả artifact và dependency

POM là metadata Maven của artifact. Nó cho biết GAV, packaging, thông tin dự án, giấy phép, SCM, developers và dependency. Consumer Maven đọc POM để hiểu artifact cần tải gì thêm.

Ví dụ tên POM:

~~~text
telemetry-core-1.5.0.pom
~~~

POM phải phản ánh đúng artifact được phát hành. Nếu POM khai báo dependency sai hoặc tham chiếu parent POM chưa được công bố, consumer có thể gặp lỗi resolve dù JAR chính đã tải được.

### JAR chính: bytecode và resource

Với library packaging `jar`, file chính thường là:

~~~text
telemetry-core-1.5.0.jar
~~~

Đây là archive class/resource được consumer thêm vào classpath. Cần xác minh nó là library JAR phù hợp, không phải executable Spring Boot JAR chứa class lồng trong `BOOT-INF/classes` nếu mục tiêu là cung cấp API cho dự án khác.

### Sources JAR và Javadoc JAR

Hai file thường được cung cấp cho thư viện Java:

~~~text
telemetry-core-1.5.0-sources.jar
telemetry-core-1.5.0-javadoc.jar
~~~

- **Sources JAR** chứa mã nguồn để IDE hiển thị implementation và hỗ trợ debug.
- **Javadoc JAR** chứa tài liệu API được tạo từ Javadoc để IDE và người dùng tra cứu.

Đối với artifact có packaging JAR phát hành lên Central, sources và Javadoc là những thành phần cần chuẩn bị theo yêu cầu xuất bản. Nếu dự án dùng ngôn ngữ hoặc cấu hình tài liệu khác, phải xem cách tạo artifact tương ứng và yêu cầu hiện hành của Portal.

### Chữ ký PGP

Chữ ký detached OpenPGP thường có phần mở rộng `.asc` và nằm cạnh file được ký:

~~~text
telemetry-core-1.5.0.jar
telemetry-core-1.5.0.jar.asc
~~~

Chữ ký giúp người tiêu thụ kiểm tra file có khớp với chữ ký tạo từ khóa riêng của người phát hành hay không. File chữ ký không chứa private key. **Không đưa private key hoặc passphrase vào bundle.**

Public key tương ứng phải có thể được người kiểm tra tìm và xác minh theo quy trình tin cậy của dự án. Chỉ có file `.asc` không tự chứng minh khóa ký thuộc đúng tác giả; người tiêu thụ còn phải xác minh fingerprint và nguồn công bố public key.

### Checksum

Checksum là giá trị băm của file để kiểm tra tính toàn vẹn khi truyền và lưu trữ. Tùy công cụ và cấu hình, có thể gặp các file như:

~~~text
telemetry-core-1.5.0.jar.sha256
telemetry-core-1.5.0.jar.sha512
~~~

Checksum không thay thế chữ ký PGP: checksum giúp phát hiện file khác với giá trị băm đã biết; chữ ký liên kết nội dung với khóa ký. Dùng công cụ xuất bản để tạo checksum đúng định dạng và kiểm tra yêu cầu hiện hành của Portal, không tự thêm file checksum có nội dung sai hoặc không khớp artifact.

## 5. Bundle nhiều artifact và multi-module

Một lần phát hành có thể gồm nhiều artifact thuộc cùng một thư viện hoặc nhiều module. Ví dụ:

- `telemetry-core`: API và model cơ bản.
- `telemetry-exporter`: tích hợp xuất dữ liệu.
- `telemetry-bom`: BOM quản lý version dependency.
- `telemetry-parent`: parent POM chia sẻ cấu hình build.

Một bundle minh họa:

~~~text
telemetry-suite-1.5.0.zip
└── com/example/
    ├── telemetry-core/1.5.0/
    │   ├── telemetry-core-1.5.0.pom
    │   ├── telemetry-core-1.5.0.jar
    │   ├── telemetry-core-1.5.0-sources.jar
    │   ├── telemetry-core-1.5.0-javadoc.jar
    │   └── ... signatures/checksums
    ├── telemetry-exporter/1.5.0/
    │   ├── telemetry-exporter-1.5.0.pom
    │   ├── telemetry-exporter-1.5.0.jar
    │   └── ... sources, javadoc, signatures/checksums
    ├── telemetry-bom/1.5.0/
    │   ├── telemetry-bom-1.5.0.pom
    │   └── ... signature/checksum
    └── telemetry-parent/1.5.0/
        ├── telemetry-parent-1.5.0.pom
        └── ... signature/checksum
~~~

Ví dụ trên minh họa nhiều GAV trong một bundle. BOM và parent POM có packaging `pom` nên không có JAR chính như module thư viện thông thường. Nếu POM của module con tham chiếu parent POM, phải bảo đảm parent đó có thể được consumer resolve từ repository công khai; đưa parent vào cùng đợt phát hành là một cách tổ chức phù hợp khi nó cũng là artifact mới.

### Classifier và artifact phụ

Classifier phân biệt các biến thể của cùng GAV, ví dụ:

~~~text
telemetry-core-1.5.0.jar
telemetry-core-1.5.0-sources.jar
telemetry-core-1.5.0-javadoc.jar
telemetry-core-1.5.0-tests.jar
~~~

`sources` và `javadoc` thường là các artifact bổ trợ được consumer IDE sử dụng. `tests` chỉ nên được phát hành nếu dự án có mục đích rõ ràng và metadata mô tả đúng. Không đưa executable archive, file debug hoặc artifact nội bộ vào bundle chỉ vì chúng nằm trong thư mục build.

## 6. Điều kiện của một bundle release hợp lệ

Trước khi upload, cần kiểm tra:

1. **Không có SNAPSHOT:** version phát hành phải là release cụ thể, không có hậu tố `-SNAPSHOT`.
2. **GAV hợp lệ:** groupId nằm trong namespace đã xác minh; artifactId và version nhất quán ở mọi file.
3. **POM đầy đủ:** metadata dự án, license, developers, SCM và dependency phản ánh đúng nguồn phát hành.
4. **Artifact phù hợp:** JAR chính đúng mục tiêu; sources và Javadoc được chuẩn bị cho JAR library theo yêu cầu hiện hành.
5. **Chữ ký:** các file phải ký có detached signature đúng với file tương ứng; không đưa private key vào bundle.
6. **Checksum:** checksum do công cụ tạo phải khớp với nội dung file.
7. **Repository layout:** đường dẫn và tên file đúng Maven layout; ZIP không có lớp thư mục bọc sai.
8. **Không chứa secret hoặc file ngoài phạm vi:** không có token, settings, private key, log, cache hay source archive không liên quan.

Các yêu cầu chi tiết có thể thay đổi theo loại artifact và chính sách Portal. Trước mỗi đợt phát hành, đối chiếu trang **Publishing Requirements** của Sonatype thay vì dùng một danh sách cũ như hợp đồng bất biến.

## 7. Tạo bundle bằng công cụ build

### Maven Central Publishing Plugin

Với dự án Maven, `central-publishing-maven-plugin` có thể điều phối việc chuẩn bị deployment và gửi bundle tới Central Publisher Portal. Ví dụ cấu hình:

~~~xml
<build>
    <plugins>
        <plugin>
            <groupId>org.sonatype.central</groupId>
            <artifactId>central-publishing-maven-plugin</artifactId>
            <version>0.12.0</version>
            <extensions>true</extensions>
            <configuration>
                <publishingServerId>central</publishingServerId>
                <autoPublish>false</autoPublish>
            </configuration>
        </plugin>
    </plugins>
</build>
~~~

Version `0.12.0` chỉ là ví dụ; cần chọn phiên bản plugin hiện hành và tương thích với Maven của dự án. Server ID `central` phải khớp phần credentials trong `settings.xml`. Plugin hỗ trợ chuẩn bị bundle và upload; cách sinh sources, Javadoc, ký và cấu hình metadata vẫn cần được dự án chuẩn bị đúng.

Lệnh:

~~~bash
mvn clean deploy
~~~

có thể chạy lifecycle và bước xuất bản theo cấu hình plugin. Nếu `autoPublish=false`, deployment chờ thao tác Publish sau khi validation đạt. Việc lệnh Maven kết thúc không tự chứng minh release đã công khai; cần xem trạng thái deployment trên Portal.

### Gradle

Gradle có thể tạo publication Maven bằng `maven-publish`, nhưng cần một cơ chế xuất bản tích hợp với Central Publisher Portal. Không đồng nhất một thư mục `build/publications` hoặc một POM được sinh ra với deployment bundle hoàn chỉnh.

Tùy giải pháp được chọn, Gradle có thể:

- Sinh JAR, sources JAR và Javadoc JAR.
- Tạo Maven POM và Gradle Module Metadata.
- Ký artifact.
- Đóng gói Maven repository layout thành ZIP.
- Gửi ZIP đến Publisher API và theo dõi deployment.

Sonatype hiện chưa cung cấp Gradle publishing plugin chính thức cho Central Publisher Portal; các giải pháp cộng đồng hoặc tích hợp API cần được đánh giá riêng về cách tạo bundle, truyền token và xử lý trạng thái.

### Upload thủ công hoặc qua Publisher API

Portal Publisher API nhận deployment bundle dạng ZIP. Client tự tích hợp phải đảm bảo bundle tuân theo Maven repository layout và request xác thực đúng bằng Portal user token. API trả về deployment ID để theo dõi trạng thái.

Không nên tự tạo ZIP bằng cách nén toàn bộ thư mục dự án. Hãy tạo staging directory chỉ chứa file phát hành cần thiết theo đường dẫn GAV, kiểm tra nội dung, rồi nén **nội dung của staging directory** sao cho đường dẫn groupId nằm ở gốc ZIP.

## 8. Kiểm tra nội dung bundle trước khi upload

Trước hết, liệt kê nội dung ZIP. Ví dụ với công cụ có lệnh `unzip`:

~~~bash
unzip -l telemetry-release-1.5.0.zip
~~~

Kiểm tra:

- Đường dẫn bắt đầu bằng `com/example/...` chứ không có một thư mục dự án bọc ngoài.
- Mỗi version folder có POM và artifact tương ứng.
- Tên file phản ánh đúng GAV/classifier.
- Sources/Javadoc có mặt khi cần.
- Các file `.asc` nằm cạnh đúng file đã ký.
- Không có token, private key, `settings.xml` hoặc file build không liên quan.

### Kiểm tra chữ ký và checksum

Với GPG đã cài trên máy, có thể xác minh chữ ký detached:

~~~bash
gpg --verify telemetry-core-1.5.0.jar.asc telemetry-core-1.5.0.jar
~~~

Kết quả xác minh chữ ký cần đối chiếu fingerprint của public key với nguồn tin cậy mà dự án công bố. Thông báo chữ ký hợp lệ chỉ nói file khớp với khóa tương ứng, không tự chứng minh danh tính chủ khóa nếu fingerprint chưa được xác minh.

Nếu bundle chứa checksum SHA-256:

~~~bash
sha256sum telemetry-core-1.5.0.jar
~~~

So sánh kết quả với nội dung file checksum do công cụ tạo. Trên hệ điều hành không có `sha256sum`, dùng công cụ checksum tương đương và kiểm tra cùng thuật toán.

### Kiểm tra POM

Mở POM trong bundle và đối chiếu:

- GAV với thư mục version.
- License và URL với file LICENSE trong source repository.
- SCM URL và tag với Git repository/tag thực tế.
- Parent POM và dependency có thể resolve sau khi publish.
- Packaging/classifier với loại archive trong cùng thư mục.
- Không có URL nội bộ, thông tin xác thực hoặc giá trị chỉ đúng trên máy build.

## 9. Portal xử lý bundle như thế nào?

Sau khi upload bundle, Central Publisher Portal tạo một **deployment**. Quy trình thường có các trạng thái:

| Trạng thái | Ý nghĩa |
| --- | --- |
| `PENDING` | Deployment đã được nhận và chờ xử lý |
| `VALIDATING` | Portal đang kiểm tra nội dung bundle |
| `VALIDATED` | Validation đạt; deployment sẵn sàng để publish nếu chế độ yêu cầu thao tác thủ công |
| `PUBLISHING` | Portal đang thực hiện công bố/đồng bộ |
| `PUBLISHED` | Release đã được công bố |
| `FAILED` | Deployment gặp lỗi; cần đọc chi tiết validation hoặc response |

Tên và trình tự hiển thị có thể khác tùy giao diện/API. Cần dựa vào trạng thái thực tế và thông báo lỗi của deployment.

### Validation kiểm tra điều gì?

Portal có thể kiểm tra:

- Cấu trúc và quy tắc tên file theo Maven repository layout.
- GAV, version release và tính hợp lệ của POM.
- Các file artifact bắt buộc cho loại packaging.
- Chữ ký và checksum theo yêu cầu.
- Namespace và quyền phát hành.
- Các điều kiện metadata và policy xuất bản của Central.

Một bundle upload thành công vẫn có thể **validation failed**. Upload chỉ xác nhận Portal đã tiếp nhận dữ liệu; validation mới xác nhận bundle đáp ứng các quy tắc kiểm tra. Nếu lỗi, cần sửa nguồn build hoặc bundle rồi gửi deployment mới theo hướng dẫn Portal.

### Publish thủ công và tự động

Với kiểu `USER_MANAGED`, sau khi validation đạt, người phát hành chủ động chọn Publish trong Portal hoặc qua thao tác API tương ứng. Với kiểu `AUTOMATIC`, Portal tự tiếp tục publish sau khi validation đạt.

Lựa chọn này là chính sách vận hành release, không phải một thuộc tính của ZIP. Hãy chọn theo quy trình duyệt phát hành của nhóm và kiểm tra trạng thái cuối là `PUBLISHED`.

## 10. Các lỗi thường gặp khi chuẩn bị deployment bundle

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Portal không tìm thấy POM | ZIP thiếu thư mục GAV hoặc POM đặt sai đường dẫn | Kiểm tra root ZIP và Maven repository layout |
| Sai artifact/version trong deployment | Tên file hoặc thư mục không khớp GAV | Tạo lại staging directory từ tọa độ release chuẩn |
| Validation báo thiếu sources/Javadoc | JAR library chưa tạo artifact bổ trợ theo yêu cầu | Cấu hình plugin tạo sources/Javadoc và đóng gói lại |
| Signature invalid | File bị thay sau khi ký, sai key hoặc chữ ký không khớp | Build lại, ký đúng file cuối cùng, xác minh lại fingerprint |
| Thiếu file signature | Chưa ký một hoặc nhiều file cần thiết | Kiểm tra danh sách file và bước ký trong pipeline |
| Checksum không khớp | File bị thay đổi sau khi tạo checksum hoặc tạo checksum sai | Sinh checksum sau bước cuối cùng thay đổi nội dung |
| Bundle có thư mục bao ngoài | Nén thư mục staging thay vì nén nội dung của nó | Tạo ZIP với groupId path nằm ở root |
| Parent POM không resolve sau publish | POM con tham chiếu parent chưa công bố hoặc tọa độ sai | Đưa parent POM vào release phù hợp hoặc sửa tham chiếu |
| Upload thành công nhưng validation fail | Bundle nhận được nhưng vi phạm policy | Đọc chi tiết lỗi trong Portal, sửa và upload deployment mới |
| Validation đạt nhưng chưa có release công khai | Deployment đang chờ Publish hoặc đang đồng bộ | Thực hiện Publish nếu USER_MANAGED và chờ trạng thái cuối |
| Consumer tải nhầm artifact | Bundle chứa nhầm classifier hoặc executable JAR | Kiểm tra danh sách artifact và thử consumer độc lập |

## 11. Tình huống thực tế: phát hành hai module cùng một bundle

Nhóm phát hành hai thư viện `telemetry-core` và `telemetry-exporter` cùng version `1.5.0`. Exporter phụ thuộc vào core.

Trước khi upload, nhóm cần:

1. Build hai module từ cùng commit release.
2. Sinh POM riêng cho mỗi GAV; POM exporter khai báo dependency đến core đúng version.
3. Tạo JAR chính, sources/Javadoc và các artifact phụ cần thiết cho từng module.
4. Ký từng file sau khi nội dung đã hoàn tất; tạo checksum sau bước cuối cùng làm thay đổi file.
5. Tạo staging tree có hai nhánh GAV dưới cùng Maven repository root.
6. Nén thành một bundle ZIP, kiểm tra không có thư mục bao ngoài.
7. Upload một deployment lên Portal, chờ validation, đọc lỗi nếu có và publish theo chính sách.
8. Sau publish, tạo một consumer sạch khai báo dependency exporter; xác nhận Maven/Gradle resolve được cả exporter và core.

Ví dụ dependency ở consumer:

~~~xml
<dependency>
    <groupId>com.example</groupId>
    <artifactId>telemetry-exporter</artifactId>
    <version>1.5.0</version>
</dependency>
~~~

Nếu POM exporter khai báo đúng dependency core, Maven sẽ resolve core theo dependency graph. Vì vậy, chỉ kiểm tra exporter JAR có trên Central là chưa đủ; phải kiểm tra metadata và dependency gián tiếp bằng consumer thật.

## 12. Bài tập tự kiểm tra

**Câu 1.** Deployment bundle khác JAR như thế nào?

*Gợi ý:* JAR là một artifact; bundle là ZIP chứa các artifact, POM, chữ ký và metadata theo Maven repository layout để gửi tới Portal.

**Câu 2.** Với GAV `com.example:telemetry-core:1.5.0`, đường dẫn thư mục version trong bundle là gì?

*Đáp án:* `com/example/telemetry-core/1.5.0/`.

**Câu 3.** Vì sao bundle không nên có một thư mục dự án bao ngoài trước groupId?

*Đáp án:* Portal cần nhận diện repository layout từ gốc archive; thư mục bao ngoài có thể làm sai đường dẫn artifact.

**Câu 4.** File `.asc` có phải khóa riêng PGP không?

*Đáp án:* Không. Đây là chữ ký detached; private key và passphrase phải được giữ bí mật, không đóng vào bundle.

**Câu 5.** Upload thành công nhưng Portal báo validation failed. Release đã có trên Central chưa?

*Đáp án:* Chưa. Phải sửa lỗi, gửi deployment hợp lệ, hoàn tất publish và xác nhận trạng thái cuối.

**Câu 6.** Một bundle có thể chứa nhiều module GAV không?

*Đáp án:* Có. Mỗi GAV có thư mục riêng theo Maven repository layout; cần bảo đảm POM và dependency giữa các module nhất quán.

**Câu 7.** Nếu consumer tải được JAR nhưng không resolve dependency gián tiếp, cần xem phần nào?

*Đáp án:* POM của artifact, dependency scope/version, parent POM và việc các artifact liên quan đã được publish hay chưa.

## 13. Tài liệu tham khảo chính thức

- Sonatype Central — Publishing Requirements: https://central.sonatype.org/publish/requirements/
- Sonatype Central — Central Publisher Portal Guide: https://central.sonatype.org/publish/publish-portal-guide/
- Sonatype Central — Publishing by Using the Portal Publisher API: https://central.sonatype.org/publish/publish-portal-api/
- Sonatype Central — Publishing by Using the Maven Plugin: https://central.sonatype.org/publish/publish-portal-maven/
- Apache Maven — Maven Repository Layout: https://maven.apache.org/repositories/layout.html
- Apache Maven — POM Reference: https://maven.apache.org/pom.html

**Điều cần ghi nhớ:** Deployment bundle là ZIP theo Maven repository layout, chứa một hoặc nhiều GAV với POM, artifact và các file hỗ trợ phát hành như chữ ký/checksum. Portal nhận bundle thành deployment, thực hiện validation rồi mới publish. Hãy kiểm tra đường dẫn, tên file, metadata, chữ ký và dependency graph trước upload; sau khi publish, xác minh bằng consumer Maven/Gradle độc lập.
