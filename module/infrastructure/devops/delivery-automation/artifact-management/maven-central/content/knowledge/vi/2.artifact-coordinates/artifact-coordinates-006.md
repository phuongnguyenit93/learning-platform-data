# Quy ước phiên bản và ý nghĩa của release so với SNAPSHOT

## 1. Phiên bản là một phần của định danh artifact

Trong hệ sinh thái JVM, một thư viện được xác định bằng tọa độ **GAV** (*groupId:artifactId:version*):

~~~text
groupId : artifactId : version
com.example : telemetry-core : 1.4.0
~~~

**groupId** cho biết phạm vi sở hữu, **artifactId** là tên thành phần, còn **version** xác định một phiên bản cụ thể. Ví dụ:

- `com.example:telemetry-core:1.4.0-SNAPSHOT` là phiên bản đang phát triển.
- `com.example:telemetry-core:1.4.0` là bản phát hành được chốt.
- `com.example:telemetry-core:1.5.0` là phiên bản mới hơn, có GAV riêng.

Hai chuỗi version khác nhau tạo ra hai định danh artifact riêng. Trong repository tương thích Maven, phần đường dẫn cũng có thư mục version:

~~~text
com/example/telemetry-core/1.4.0/telemetry-core-1.4.0.jar
com/example/telemetry-core/1.4.0-SNAPSHOT/...
~~~

Thư mục `1.4.0-SNAPSHOT` có thể chứa nhiều bản build được gắn timestamp. Cách tổ chức này quan trọng khi nhóm phát triển muốn thử code mới trước khi công bố thư viện lên Maven Central.

Chủ đề thuộc chương **Định danh artifact**: hiểu ý nghĩa version giúp xác định **đúng thư viện, đúng bản build, đúng thời điểm**, và giúp thiết kế quy trình phát hành qua Maven, Gradle và CI/CD có thể kiểm chứng nguồn gốc.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt release, SNAPSHOT và các phiên bản ứng viên như `-rc.1`.
2. Đặt version theo một chính sách rõ ràng mà không nhầm quy ước SemVer với quy tắc bắt buộc của Maven.
3. Hiểu cách metadata, repository và cache quyết định nội dung được tải cho một dependency SNAPSHOT.
4. Thiết kế các bước chuyển từ bản phát triển sang bản release bất biến trên Maven Central.
5. Chẩn đoán lỗi về version, khả năng tái lập và ghi đè artifact.

## 2. Release khác SNAPSHOT ở điểm nào?

**Release** là một phiên bản được người phát hành chốt và công bố cho người dùng. **SNAPSHOT** thể hiện một phiên bản đang phát triển; trong snapshot repository, bản build mới có thể xuất hiện dưới cùng version logic mà phía người dùng khai báo.

| Tiêu chí | Release `1.4.0` | SNAPSHOT `1.4.0-SNAPSHOT` |
| --- | --- | --- |
| Ý nghĩa | Phiên bản đã được chốt để phân phối | Dòng phát triển hướng tới bản `1.4.0` |
| Nội dung theo GAV | Phải ổn định, không ghi đè bản đã publish | Có thể được cập nhật bằng bản build mới |
| Kho phù hợp | Repository release; Maven Central là kho release công khai | Repository hỗ trợ snapshot riêng |
| Cơ chế tiêu thụ | Cùng GAV trỏ tới bản đã phát hành | GAV logic có thể được resolve đến bản snapshot mới |
| Cache | Có thể giữ lâu nhờ tính bất biến | Phụ thuộc metadata và chính sách kiểm tra cập nhật |
| Ứng dụng chính | Phát hành chính thức, build cần ổn định | Tích hợp sớm, kiểm thử chức năng mới |
| Xuất bản lên Maven Central | Được khi đáp ứng đầy đủ yêu cầu | Không publish bản `-SNAPSHOT` như release trên Central |

Từ **release** chủ yếu diễn tả **cam kết về danh tính và tính bất biến**, không phải lời bảo đảm rằng mã nguồn không có lỗi. Một SNAPSHOT cũng có thể vượt qua toàn bộ test; điểm khác biệt là nó chưa được chốt thành bản phát hành cố định.

### SNAPSHOT, release candidate và release

~~~text
1.4.0-SNAPSHOT   Đang phát triển cho 1.4.0; có thể có nhiều bản dựng
1.4.0-rc.1       Ứng viên phát hành được đặt version riêng
1.4.0            Bản phát hành 1.4.0 đã được chốt
~~~

`1.4.0-rc.1` không phải SNAPSHOT chỉ vì nó chưa phải bản cuối cùng. Nếu bản `-rc.1` được publish như một **release**, GAV đó cũng phải bất biến. Tên `rc` (*release candidate*), `beta` hoặc `alpha` thể hiện mức độ sẵn sàng theo chính sách của nhóm; chúng không tự cho phép ghi đè một release đã công bố.

## 3. Cách đặt version và quy ước SemVer

Nhiều nhóm phát triển thư viện áp dụng **Semantic Versioning (SemVer)**:

~~~text
MAJOR.MINOR.PATCH

2.5.3
│ │ └─ PATCH: sửa lỗi, giữ tương thích với API công khai
│ └─── MINOR: thêm khả năng mới, vẫn giữ tương thích ngược
└───── MAJOR: thay đổi có thể phá vỡ khả năng tương thích
~~~

| Thay đổi ví dụ | Version cũ | Version dự kiến | Giải thích |
| --- | --- | --- | --- |
| Sửa lỗi tính toán, không đổi API | `1.4.0` | `1.4.1` | Tăng PATCH |
| Thêm API mới vẫn chạy với ứng dụng cũ | `1.4.1` | `1.5.0` | Tăng MINOR |
| Xóa một phương thức công khai đang được dùng | `1.5.0` | `2.0.0` | Tăng MAJOR |
| Bắt đầu triển khai khả năng của 1.6.0 | `1.5.0` | `1.6.0-SNAPSHOT` | Mở chu kỳ phát triển |

Đây là **quy ước do nhóm tự cam kết**. Maven không so sánh API trước và sau để tự xác định MAJOR/MINOR/PATCH. Nếu một bản `1.5.0` phá vỡ API, Maven vẫn có thể tải nó; nhóm phát hành phải kiểm tra khả năng tương thích và chịu trách nhiệm về version.

Những chi tiết cần nhớ:

- `1.4`, `1.4.0` và `v1.4.0` là các chuỗi khai báo khác nhau. Nên thống nhất định dạng, thường là `MAJOR.MINOR.PATCH`. Ký tự `v` thường dùng trong Git tag (ví dụ `v1.4.0`), không nhất thiết xuất hiện trong POM.
- `1.4.0-SNAPSHOT` và `1.4.0` là hai tọa độ khác nhau dù cùng bộ ba số.
- Hậu tố `alpha`, `beta`, `rc` cần chính sách nhóm nhất quán, kèm ghi chú phát hành rõ ràng.
- **Quy tắc so sánh qualifier của Maven và SemVer không hoàn toàn giống nhau**. Không tự suy luận thứ tự các phiên bản phức tạp bằng cách so sánh chuỗi văn bản.
- Với phiên bản `0.y.z`, SemVer có quy ước riêng về API đang phát triển; nhóm nên mô tả rõ mức độ ổn định.

Việc thay một chuỗi version trong POM **không tạo hoặc công bố** release: vẫn cần build, kiểm thử, tạo metadata, ký artifact và thực hiện quy trình xuất bản.

## 4. Khai báo version trong dự án Maven

Ví dụ POM tối giản trong giai đoạn phát triển:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>com.example</groupId>
    <artifactId>telemetry-core</artifactId>
    <version>1.4.0-SNAPSHOT</version>
    <packaging>jar</packaging>
</project>
~~~

POM này chỉ minh họa định danh và cấu trúc, **chưa đủ metadata để xuất bản lên Maven Central**. Khi phát hành thật phải bổ sung tên, mô tả, URL, giấy phép, nhà phát triển, SCM, sources/Javadoc, chữ ký và các tệp theo yêu cầu.

Ví dụ thao tác cục bộ:

~~~bash
mvn clean verify
mvn install
~~~

- `verify` thực hiện lifecycle build và các bước kiểm tra tương ứng với cấu hình dự án.
- `install` đưa artifact vào **local Maven repository** của máy chạy lệnh, thường là `~/.m2/repository`.
- Cả hai lệnh **không tự đưa artifact lên Maven Central**.

Khi nhóm chốt release, thay version dự án thành:

~~~xml
<version>1.4.0</version>
~~~

Từ đó, các lần build tạo artifact có tọa độ release `com.example:telemetry-core:1.4.0`. Muốn người khác tải được phiên bản ấy từ Maven Central, nhóm phải thực hiện đúng các bước publish.

### Version của dự án khác version của dependency

Một ứng dụng phiên bản `2.7.0` có thể sử dụng thư viện phiên bản `1.4.0`:

~~~xml
<dependencies>
    <dependency>
        <groupId>com.example</groupId>
        <artifactId>telemetry-core</artifactId>
        <version>1.4.0</version>
    </dependency>
</dependencies>
~~~

`<version>` của `<project>` là version **sản phẩm đang build**, còn `<version>` bên trong `<dependency>` là version **thư viện cần tải**. Không nhất thiết hai giá trị này phải bằng nhau.

## 5. Cơ chế unique SNAPSHOT: một định danh logic, nhiều bản dựng

Trong repository hỗ trợ **unique snapshot**, tên file của bản build snapshot thường chứa **timestamp** và **build number**. Ví dụ minh họa:

~~~text
com/example/telemetry-core/1.4.0-SNAPSHOT/
├── maven-metadata.xml
├── telemetry-core-1.4.0-20261130.053000-1.jar
├── telemetry-core-1.4.0-20261130.053000-1.pom
├── telemetry-core-1.4.0-20261130.081500-2.jar
├── telemetry-core-1.4.0-20261130.081500-2.pom
└── ... chữ ký, checksum và tệp liên quan
~~~

Ngày giờ và số thứ tự chỉ có tính minh họa. Timestamp trong Maven snapshot thường theo dạng `yyyyMMdd.HHmmss`. Tệp `maven-metadata.xml` cho phép Maven/Gradle và repository xác định snapshot cụ thể tương ứng với version logic, loại artifact và classifier.

Ứng dụng khai báo dependency:

~~~xml
<dependency>
    <groupId>com.example</groupId>
    <artifactId>telemetry-core</artifactId>
    <version>1.4.0-SNAPSHOT</version>
</dependency>
~~~

Cùng dependency trên có thể resolve tới bản build `...053000-1` lúc đầu rồi tới `...081500-2` khi repository được cập nhật và công cụ kiểm tra metadata mới. **Không đổi POM ứng dụng vẫn có thể đổi nội dung thư viện được tải.**

Điều đó giúp nhóm tiêu thụ kiểm thử tính năng mới nhanh chóng, nhưng làm giảm **tính tái lập của build**. Hai máy có cùng mã nguồn và cùng chuỗi version SNAPSHOT có thể nhận artifact khác nhau. Repository cũng có thể xóa snapshot cũ theo chính sách lưu giữ, khiến khó tái tạo một lỗi về sau.

Đối với thử nghiệm quan trọng, nên lưu lại commit nguồn thư viện, định danh bản build CI, timestamp/build number snapshot và checksum JAR thực tế.

## 6. Repository và cache quyết định SNAPSHOT nào được tải

Các build tool dùng cache để tránh tải dependency liên tục. Với artifact có thể thay đổi, chúng cần quy tắc xác định **khi nào kiểm tra lại metadata và lấy bản snapshot mới**.

### Maven: cấu hình snapshot repository và update policy

Ví dụ cấu hình repository chỉ dùng cho snapshots:

~~~xml
<repositories>
    <repository>
        <id>team-snapshots</id>
        <url>https://repo.example.org/snapshots</url>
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

Địa chỉ `https://repo.example.org/snapshots` chỉ là **placeholder**; phải thay bằng repository thật của tổ chức. `updatePolicy` điều khiển thời điểm Maven kiểm tra cập nhật metadata; các giá trị thường gặp là `always`, `daily`, `interval:N` và `never`.

Khi cần buộc Maven kiểm tra cập nhật snapshot trong lần chạy hiện tại:

~~~bash
mvn -U clean verify
~~~

`-U` thúc đẩy kiểm tra cập nhật từ repository. Nó **không bảo đảm** có snapshot mới, không khắc phục thiếu quyền truy cập và không biến Maven Central thành một snapshot repository.

### Gradle: repository riêng và dependency thay đổi

Ví dụ Kotlin DSL cho nhóm ứng dụng thử nghiệm:

~~~kotlin
repositories {
    mavenCentral()
    maven {
        url = uri("https://repo.example.org/snapshots")
        mavenContent {
            snapshotsOnly()
        }
    }
}

dependencies {
    implementation("com.example:telemetry-core:1.4.0-SNAPSHOT") {
        isChanging = true
    }
}

configurations.configureEach {
    resolutionStrategy.cacheChangingModulesFor(10, "minutes")
}
~~~

Repository vẫn là ví dụ và cần được thay bằng địa chỉ thực. `isChanging = true` đánh dấu rõ dependency có nội dung có thể đổi; `cacheChangingModulesFor` đặt thời hạn cache cho các changing modules. Giảm cache quá ngắn trên mọi build CI có thể làm tăng tải mạng và giảm tính ổn định, cần cân nhắc mục đích.

Chỉ khai báo `mavenCentral()` thường không đủ để tải version `-SNAPSHOT` chưa có trên snapshot repository thích hợp. Nơi **lưu** snapshot và nơi **tiêu thụ** snapshot phải được cấu hình tương ứng.

## 7. Release bất biến và Maven Central

Maven Central là repository công khai dành cho các **release**. Quy trình xuất bản hiện đại sử dụng **Central Publisher Portal** để xác minh quyền sở hữu namespace, tiếp nhận artifact, kiểm tra metadata/chữ ký và publish.

Có ba quy tắc quan trọng về version:

1. **Không đưa `-SNAPSHOT` lên Maven Central như một bản release.** Bản phát triển cần snapshot repository riêng.
2. **GAV của release đã publish phải bất biến.** Khi `com.example:telemetry-core:1.4.0` đã được công bố, không thể sửa nội dung rồi upload đè dưới cùng GAV. Hãy tăng version, chẳng hạn `1.4.1`.
3. **Upload, validation và publish là ba giai đoạn khác nhau.** Một deployment được Portal nhận chưa chắc đã đạt kiểm tra; một deployment đạt validation cũng chưa chắc đã công bố nếu vẫn đang chờ Publish.

Ví dụ: nhóm đã phát hành `1.4.0` nhưng phát hiện lỗi xử lý số âm. Cần sửa, chạy kiểm tra, chốt `1.4.1`, ký và phát hành artifact mới. Không được thay trực tiếp JAR của `1.4.0` trên Maven Central. Người dùng có thể chủ động nâng cấp sang `1.4.1` trong ứng dụng của họ.

### Một bản RC có phải SNAPSHOT không?

Không. Nếu nhóm dùng `1.5.0-rc.1` như bản ứng viên phát hành, phiên bản đó có tên riêng. Nếu thực sự được xuất bản như một release công khai, nó cũng mang tính bất biến. Việc chưa đạt chất lượng cuối cùng là **ý nghĩa về quy trình thử nghiệm**, không phải quyền để sửa một release đã publish.

## 8. Dòng thời gian của một chu kỳ phát hành

~~~mermaid
flowchart TD
    A["Phát triển mã nguồn"] --> B["1.4.0-SNAPSHOT"]
    B --> C["CI: build và test"]
    C --> D["Deploy snapshot repository"]
    D --> E["Dự án khác tích hợp và thử nghiệm"]
    E --> F{"Đã sẵn sàng release?"}
    F -->|Chưa| A
    F -->|Có| G["Chốt commit / version 1.4.0"]
    G --> H["Build release, tạo POM và JAR đi kèm"]
    H --> I["Ký artifact và upload lên Central Publisher Portal"]
    I --> J{"Validation đạt?"}
    J -->|Không| K["Xem lỗi, sửa và tạo deployment mới"]
    K --> H
    J -->|Có| L["Publish"]
    L --> M["Maven Central: 1.4.0 bất biến"]
    M --> N["Ứng dụng độc lập thử resolve GAV"]
    N --> O["Mở chu kỳ 1.4.1-SNAPSHOT hoặc 1.5.0-SNAPSHOT"]
~~~

Luồng này giúp tách bạch việc phân phối bản thử nghiệm qua snapshot repository và việc phát hành bản ổn định trên Maven Central. Tùy chính sách, có thể thêm giai đoạn `alpha`, `beta` hoặc `rc`. Nếu đã publish chúng dưới dạng release, mỗi version phải được bảo toàn.

### Dữ liệu cần lưu để truy vết bản phát hành

| Dữ liệu | Ví dụ | Lợi ích |
| --- | --- | --- |
| GAV chính thức | `com.example:telemetry-core:1.4.0` | Xác định artifact công khai |
| Git tag | `v1.4.0` | Đánh dấu commit được chốt |
| Commit ID | Hash commit của tag | Biết chính xác mã nguồn |
| CI run | Job ID, trạng thái test | Biết pipeline nào tạo artifact |
| Hash và chữ ký | SHA-256 và PGP theo quy trình | Hỗ trợ kiểm chứng tính toàn vẹn/chữ ký |
| Trạng thái Portal | Validated, Published | Xác nhận đã đi qua quy trình release |
| Kiểm chứng tải | Resolve GAV từ ứng dụng độc lập | Xác nhận artifact thật sự sẵn sàng |

Git tag hữu ích cho truy vết nhưng **không thay thế** việc build, ký, xác minh namespace hay publish thông qua Portal.

## 9. Version động, SNAPSHOT và tính tái lập trong CI/CD

Maven hỗ trợ **version range**; ví dụ:

~~~xml
<dependency>
    <groupId>com.example</groupId>
    <artifactId>telemetry-core</artifactId>
    <version>[1.4.0,2.0.0)</version>
</dependency>
~~~

Gradle cũng có dạng version động như `1.+`. Các biểu thức này không xác định một phiên bản duy nhất mãi mãi. Khi repository xuất hiện bản mới và cache cập nhật, phiên bản được chọn có thể thay đổi **mà mã nguồn ứng dụng không đổi**.

Với bản phát hành cần tái lập, nên:

- **Chốt GAV cụ thể** cho các dependency trong ứng dụng và thư viện.
- Hạn chế phụ thuộc trực tiếp vào `-SNAPSHOT`, version range hoặc version động trong bản build sản xuất.
- Kiểm thử khi nâng version, kể cả thay đổi PATCH, thay vì chỉ dựa vào tên version.
- Dùng dependency locking hoặc cơ chế tương đương nếu cần kiểm soát dependency gián tiếp.
- Lưu thông tin commit, CI, toolchain, checksum và artifact thực tế của bản đã phát hành.
- Thiết kế CI chặn release khi dependency còn ở trạng thái SNAPSHOT ngoài chủ đích hoặc metadata/chữ ký không đạt yêu cầu.

**Chốt version là điều kiện quan trọng nhưng chưa đủ để build tái lập hoàn toàn**: phiên bản JDK, plugin build, biến môi trường, cấu hình repository và những input khác vẫn có thể ảnh hưởng đầu ra.

### Tình huống: hai nhóm tích hợp thư viện trước ngày release

Giả sử nhóm A chuẩn bị thư viện `telemetry-core` bản `1.5.0`, nhóm B cần kiểm thử sớm:

1. Nhóm A build và deploy `1.5.0-SNAPSHOT` lên snapshot repository của tổ chức.
2. Nhóm B khai báo `com.example:telemetry-core:1.5.0-SNAPSHOT` và repository tương ứng.
3. Khi nhóm A deploy lại, nhóm B cập nhật metadata/cache để nhận bản mới khi cần.
4. Nếu thử nghiệm thất bại, nhóm B ghi lại timestamp snapshot, checksum JAR và CI run của nhóm A.
5. Nhóm A chốt code, build và publish `1.5.0` lên Maven Central.
6. Nhóm B thay dependency thành `com.example:telemetry-core:1.5.0`, kiểm tra hồi quy và dùng version cố định trong bản phát hành.

Chỉ ghi “đã test `1.5.0-SNAPSHOT`” mà thiếu bản dựng cụ thể sẽ khó tái hiện lỗi khi version logic ấy được deploy nhiều lần.

## 10. Chẩn đoán các lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| `mvn install` thành công nhưng đồng nghiệp chưa thấy version | Chỉ mới lưu vào local repository | Kiểm tra repository từ xa và bước deploy |
| Không tải được `1.5.0-SNAPSHOT` khi chỉ có `mavenCentral()` | Maven Central là repository release | Cấu hình snapshot repository phù hợp |
| Hai máy cùng dùng `1.5.0-SNAPSHOT` nhưng chạy khác nhau | Đã resolve hai snapshot khác nhau hoặc giữ cache khác nhau | So sánh metadata, timestamp snapshot và hash JAR |
| CI chưa thấy snapshot mới | Client chưa kiểm tra lại metadata | Xem update policy Maven, `-U` và cache Gradle |
| Upload release bị từ chối do version đã tồn tại | GAV đã publish, không thể ghi đè | Tăng version và tạo deployment mới |
| Portal nhận bundle nhưng không tải được trên Central | Chưa validate/publish hoặc chưa sẵn sàng phân phối | Kiểm tra trạng thái deployment, thử resolve GAV |
| Phiên bản MINOR mới làm ứng dụng cũ lỗi | Nhóm không tuân thủ cam kết tương thích | Đánh giá SemVer, test tương thích, release notes |
| Git tag giống nhưng JAR khác | Build có input thay đổi hoặc thiếu truy vết | Đối chiếu commit, toolchain, checksum và CI |

## 11. Những hiểu lầm phổ biến

**“SNAPSHOT luôn chỉ có một bản build.”** Sai: một version logic có thể tương ứng với nhiều bản dựng có timestamp khác nhau.

**“Release bảo đảm phần mềm không có lỗi.”** Sai: release là cam kết chốt và phân phối một định danh; chất lượng phụ thuộc vào kiểm thử và quy trình kỹ thuật.

**“`1.4.0-rc.1` sẽ tự chuyển thành `1.4.0` khi có bản chính thức.”** Sai nếu người dùng khai báo một version chính xác; hai GAV tách biệt.

**“Mỗi lần chạy CI phải tăng version release.”** Không bắt buộc: giai đoạn phát triển có thể dùng cùng version `-SNAPSHOT` cho nhiều build; version release chỉ được chốt khi sẵn sàng publish.

**“JAR cục bộ có tên `telemetry-core-1.4.0.jar` là đã có trên Maven Central.”** Sai: tên file không nói lên trạng thái upload, validation hay publish.

**“Cùng GAV release thì có thể tải JAR khác ở các lần build.”** Không đúng với cam kết bất biến của bản release trên Maven Central. Để thay nội dung phải công bố version mới.

## 12. Bài tập vận dụng

**Bài 1.** Thư viện `com.example:telemetry-core:2.1.0` đã phát hành. Nhóm phát hiện lỗi nhỏ, không thay đổi API. Nên làm gì?

*Gợi ý:* Sửa, test, tạo và publish `2.1.1`; không ghi đè `2.1.0`.

**Bài 2.** CI có cùng commit ứng dụng nhưng dùng `2.2.0-SNAPSHOT` và cho kết quả khác nhau giữa hai ngày. Hãy nêu ba dữ liệu cần đối chiếu.

*Gợi ý:* Bản snapshot cụ thể đã resolve, checksum JAR và cache/metadata của repository. Nên đối chiếu thêm commit thư viện và CI deploy.

**Bài 3.** Người phát hành muốn upload `3.0.0-SNAPSHOT` qua Central Publisher Portal như bản chính thức. Kế hoạch này có đúng không?

*Gợi ý:* Không. SNAPSHOT thuộc repository hỗ trợ snapshot. Để publish release lên Maven Central, chốt `3.0.0`, chuẩn bị POM/tệp cần thiết và chữ ký, validate rồi publish.

**Bài 4.** Thư viện đổi từ `1.8.2` lên `1.9.0` nhưng xóa một API mà người dùng đang gọi. Ai chịu trách nhiệm về quy ước?

*Gợi ý:* Người phát hành cần xem lại chính sách SemVer và kiểm thử tương thích; Maven không tự ngăn việc vi phạm.

## 13. Tài liệu tham khảo chính thức

- Apache Maven — POM Reference: https://maven.apache.org/pom.html
- Apache Maven — Maven Repository Metadata Model: https://maven.apache.org/ref/current/maven-repository-metadata/
- Apache Maven — Multiple Repositories: https://maven.apache.org/guides/mini/guide-multiple-repositories.html
- Gradle — Dependency Caching: https://docs.gradle.org/current/userguide/dependency_caching.html
- Semantic Versioning 2.0.0: https://semver.org/spec/v2.0.0.html
- Sonatype Central — Publishing Requirements: https://central.sonatype.org/publish/requirements/
- Sonatype Central — Publisher Portal Guide: https://central.sonatype.org/publish/publish-portal-guide/

**Kết luận:** Version là một phần của danh tính GAV. `-SNAPSHOT` phục vụ trao đổi các bản dựng đang phát triển thông qua snapshot repository, còn release như `1.4.0` là phiên bản được chốt và giữ bất biến trên Maven Central. Quy ước tăng version, quản lý cache và kiểm chứng đầu ra CI/CD giúp thư viện JVM được phân phối rõ nguồn gốc và có thể truy vết.
