# Vai trò của người phát hành và người sử dụng thư viện

## 1. Hai vai trò trong vòng đời một thư viện JVM

Khi một nhóm phát triển viết thư viện Java hoặc Kotlin, mã nguồn chỉ hữu ích với nhóm khác khi nó được đóng gói, công bố và có thể được công cụ build tìm thấy. **Maven Central** là kho lưu trữ artifact công khai phổ biến trong hệ sinh thái JVM; Maven và Gradle có thể tải thư viện từ đây dựa trên định danh và phiên bản.

Trong quy trình này có hai vai trò chính:

- **Người phát hành (publisher)**: cá nhân hoặc nhóm duy trì thư viện, quyết định nội dung bản phát hành và đưa artifact lên Maven Central. Người phát hành chịu trách nhiệm về danh tính, metadata, tính tương thích và khả năng kiểm chứng nguồn gốc bản phát hành.
- **Người sử dụng (consumer)**: cá nhân hoặc nhóm đưa thư viện vào ứng dụng hay thư viện khác. Người sử dụng chọn phiên bản phù hợp, khai báo dependency, giải quyết xung đột và đánh giá rủi ro của mã được đưa vào hệ thống.

Một nhóm có thể đồng thời giữ cả hai vai trò: thư viện A do nhóm phát hành có thể sử dụng thư viện B của nhóm khác. **Maven Central là bên phân phối và lưu trữ artifact**, không thay thế trách nhiệm kỹ thuật của người phát hành hoặc trách nhiệm đánh giá dependency của người sử dụng.

Sau bài này, người học có thể:

1. Phân biệt quyền hạn và trách nhiệm của publisher với consumer.
2. Giải thích cách hai phía sử dụng định danh GAV và metadata POM.
3. Mô tả các bước phát hành có xác minh namespace, ký artifact và kiểm tra bản phát hành.
4. Kiểm tra cách Maven/Gradle tải một dependency và nêu được các rủi ro khi tiêu thụ thư viện.

## 2. GAV là hợp đồng nhận diện chung

Một thư viện trên Maven Central được nhận diện chủ yếu qua bộ ba **GAV**:

| Thành phần | Ví dụ minh họa | Ý nghĩa |
| --- | --- | --- |
| `groupId` | `com.example` | Nhóm định danh của đơn vị phát hành; trên Maven Central, publisher phải có quyền đối với namespace tương ứng. |
| `artifactId` | `format-core` | Tên một thư viện hoặc thành phần trong nhóm đó. |
| `version` | `1.4.2` | Phiên bản cụ thể mà consumer muốn sử dụng. |

Tọa độ đầy đủ là `com.example:format-core:1.4.2`. Đây **chỉ là ví dụ giả định**; không có nghĩa thư viện ấy đã tồn tại hoặc namespace `com.example` thuộc về người học.

Publisher cam kết rằng tọa độ đã phát hành trỏ đến đúng bộ artifact và POM của phiên bản đó. Consumer dựa vào cùng tọa độ để yêu cầu Maven/Gradle tải đúng dependency. Trong một bản phát hành thư viện JVM thông thường, ngoài JAR chính còn có thể thấy:

```text
format-core-1.4.2.pom
format-core-1.4.2.jar
format-core-1.4.2-sources.jar
format-core-1.4.2-javadoc.jar
... các chữ ký và tệp kiểm tra tính toàn vẹn tương ứng
```

`groupId`, `artifactId` và `version` xác định dependency thông thường; `classifier` và phần mở rộng tệp giúp phân biệt những artifact bổ sung như source JAR hay Javadoc JAR.

Người phát hành **không nên cố ghi đè phiên bản đã công bố**: các kho lưu trữ như Maven Central coi bản phát hành là bất biến trong quy trình phát hành thông thường. Nếu tìm thấy lỗi trong `1.4.2`, hãy chuẩn bị phiên bản mới, chẳng hạn `1.4.3`, rồi thông báo cho người sử dụng. Chính tính ổn định của GAV giúp người dùng tái tạo bản build và kiểm tra sự cố.

## 3. Người phát hành chịu trách nhiệm những gì?

### 3.1. Xác minh danh tính và quản lý quyền phát hành

Trước khi công bố một tọa độ mới lên Maven Central, publisher cần đăng ký và **xác minh quyền sử dụng namespace** qua quy trình do Sonatype Central Portal cung cấp. Tùy namespace, bằng chứng sở hữu có thể liên quan đến tên miền hoặc tài khoản lưu trữ mã nguồn. Xác minh namespace giúp hạn chế việc một bên tự ý công bố thư viện dưới tên nhận diện của bên khác.

Quyền phát hành và thông tin xác thực phải được quản lý riêng với mã nguồn:

- Chỉ cấp quyền xuất bản cho những người và pipeline CI/CD cần thiết.
- Lưu token, khóa riêng dùng để ký và mật khẩu trong hệ thống quản lý bí mật; không đưa vào Git, POM công khai hoặc log.
- Kiểm soát ai được tạo release, ai được phê duyệt và cách thu hồi hoặc thay thế thông tin xác thực khi bị lộ.

Xác minh namespace là bằng chứng về **quyền đặt tên**. Nó không tự chứng minh rằng mã thư viện an toàn hoặc không có lỗi.

### 3.2. Chuẩn bị đúng nội dung artifact và POM

Publisher cần phát hành các tệp khớp với mã nguồn và phiên bản được công bố. Trước một release, nhóm thường phải kiểm tra biên dịch, unit test, các API công khai và khả năng tương thích với phiên bản JVM được hỗ trợ.

POM (`pom.xml`) là metadata mà consumer và công cụ build có thể đọc. Ngoài GAV, bản POM phát hành nên mô tả đủ tên, mục đích, URL dự án, giấy phép, người phát triển, vị trí mã nguồn và các dependency của thư viện. Ví dụ rút gọn:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>com.example</groupId>
  <artifactId>format-core</artifactId>
  <version>1.4.2</version>
  <name>Format Core</name>
  <description>Các tiện ích định dạng dữ liệu cho JVM</description>
  <url>https://example.com/format-core</url>
  <licenses>
    <license>
      <name>Apache License, Version 2.0</name>
      <url>https://www.apache.org/licenses/LICENSE-2.0</url>
    </license>
  </licenses>
  <developers>
    <developer>
      <id>example-team</id>
      <name>Example Team</name>
    </developer>
  </developers>
  <scm>
    <url>https://example.com/format-core/source</url>
    <connection>scm:git:https://example.com/format-core.git</connection>
  </scm>
</project>
```

Các URL và định danh trong mẫu trên chỉ để học cách đọc POM. Khi phát hành thật, phải thay bằng thông tin chính xác của dự án và thỏa mãn các yêu cầu metadata hiện hành của Maven Central.

Publisher còn phải khai báo dependency đúng phạm vi. Ví dụ, nếu thư viện cần một API ngay lúc chạy nhưng publisher lỡ khai báo nó chỉ phục vụ kiểm thử, consumer có thể nhận lỗi `ClassNotFoundException` khi chạy ứng dụng. Metadata sai có thể làm hỏng trải nghiệm sử dụng dù JAR chính đã build thành công.

### 3.3. Ký, kiểm tra và công bố bản phát hành

Quy trình phát hành thư viện JVM lên Maven Central thường bao gồm:

1. Chốt phiên bản, mã nguồn và ghi chú thay đổi.
2. Build và kiểm thử artifact từ mã nguồn đã chốt; tạo thêm source JAR và Javadoc JAR theo yêu cầu của loại bản phát hành.
3. Tạo **chữ ký mật mã** cho các tệp cần ký, thường qua OpenPGP/PGP, bằng khóa riêng do publisher kiểm soát.
4. Đưa bundle hoặc các artifact lên hệ thống xuất bản phù hợp, chẳng hạn quy trình Central Portal; xem kết quả kiểm tra và chỉ công bố khi đạt yêu cầu.
5. Từ góc nhìn của consumer, tải lại đúng GAV trên Maven Central, kiểm tra POM, chữ ký, tài liệu và chạy thử tích hợp.

Chữ ký cho phép người nhận kiểm tra rằng tệp tương ứng với khóa đã ký và không bị sửa sau khi ký. Tuy nhiên, **chỉ kiểm tra chữ ký hợp lệ là chưa đủ để xác thực người phát hành**: consumer còn cần xác minh rằng khóa công khai được tin cậy thực sự thuộc về nhà phát hành mong muốn. Tương tự, checksum có thể phát hiện thay đổi dữ liệu khi tải hoặc lưu trữ nhưng không tự chứng minh nguồn gốc hay tính an toàn của mã.

CI/CD giúp tự động hóa build, test, đóng gói, ký và gửi bản phát hành. Dù quy trình chạy tự động, **publisher vẫn chịu trách nhiệm đối với kết quả cuối cùng**: lỗi cấu hình, khóa bị lộ hoặc POM thiếu thông tin không trở thành trách nhiệm của Maven Central.

## 4. Người sử dụng chịu trách nhiệm những gì?

### 4.1. Chọn đúng nguồn, đúng phiên bản

Consumer nên xác định thư viện theo GAV từ tài liệu chính thức của dự án hoặc nguồn đáng tin cậy, đối chiếu website, repository mã nguồn, giấy phép và lịch sử phát hành. Chỉ trùng `artifactId` là chưa đủ: hai tổ chức khác nhau có thể tạo hai thư viện mang cùng tên nhưng khác `groupId`.

Đối với một thư viện công khai đã có trên Maven Central, người dùng **không cần sở hữu namespace, token phát hành hay khóa ký** để tải dependency. Họ cần kết nối mạng, cấu hình repository phù hợp và chọn tọa độ hợp lệ.

Trong một dự án Maven, consumer có thể thêm dependency:

```xml
<dependencies>
  <dependency>
    <groupId>com.example</groupId>
    <artifactId>format-core</artifactId>
    <version>1.4.2</version>
  </dependency>
</dependencies>
```

Với Gradle Kotlin DSL:

```kotlin
repositories {
    mavenCentral()
}

dependencies {
    implementation("com.example:format-core:1.4.2")
}
```

Hai đoạn trên minh họa **cú pháp sử dụng một GAV giả định**, không phải ví dụ có thể tải thành công nếu publisher chưa phát hành tọa độ đó.

### 4.2. Hiểu dependency kéo theo dependency khác

Thư viện A có thể phụ thuộc B, C; khi consumer thêm A, Maven hoặc Gradle còn phải xử lý **dependency bắc cầu (transitive dependency)**. POM do publisher phát hành góp phần quyết định đồ thị này, nhưng consumer phải kiểm soát phiên bản được chọn cuối cùng, đặc biệt khi nhiều thư viện yêu cầu các phiên bản khác nhau của cùng một thành phần.

Các lệnh kiểm tra thực tế trong dự án:

```bash
# Chạy tại thư mục của một dự án Maven
mvn dependency:tree

# Chạy tại thư mục của một dự án Gradle
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency slf4j-api --configuration runtimeClasspath
```

Trên Windows có thể dùng `gradlew.bat` thay cho `./gradlew`. Cấu hình `runtimeClasspath` áp dụng cho các dự án Gradle JVM thông thường; tên configuration có thể thay đổi theo plugin và kiểu dự án.

Consumer cần đọc cảnh báo xung đột, kiểm thử thời điểm chạy, đánh giá các thay đổi API và kiểm tra những dependency có lỗ hổng đã biết. Chọn một bản phát hành có thể tải được không đồng nghĩa với việc nó phù hợp hoặc an toàn cho mọi ứng dụng.

### 4.3. Xác minh tính toàn vẹn và quản lý nâng cấp

Sau khi chọn bản phát hành, consumer có thể:

- Xem POM, license, mã nguồn và release notes; đối chiếu GAV với kênh công bố chính thức.
- Kiểm tra checksum để phát hiện tệp bị thay đổi; kiểm tra chữ ký và **danh tính khóa ký** khi mô hình rủi ro yêu cầu xác thực nguồn gốc cao hơn.
- Khóa hoặc kiểm soát phiên bản dependency trong build; rà soát và thử nghiệm trước khi nâng cấp.
- Kiểm tra tương thích JDK, dependency bắc cầu và tác động đến ứng dụng; lưu thông tin phiên bản được triển khai để truy vết sự cố.
- Báo lỗi cho publisher kèm phiên bản, stack trace và ví dụ tái hiện nếu phát hiện vấn đề.

Ví dụ, để lấy một artifact **có thật** từ Maven Central trong môi trường có Maven và kết nối mạng, người học có thể chạy:

```bash
mvn dependency:get -Dartifact=org.slf4j:slf4j-api:2.0.16
```

Lệnh dùng một tọa độ thư viện SLF4J đã được phát hành, nhằm minh họa hành động của consumer. Nó chỉ tải artifact vào kho cache cục bộ của Maven; nó không cấp quyền xuất bản và không tạo release mới.

## 5. Ranh giới trách nhiệm trong một luồng phát hành

```mermaid
flowchart LR
    A["Publisher: mã nguồn, GAV, POM"] --> B["CI/CD: build, test, ký"]
    B --> C["Maven Central: kiểm tra và phân phối"]
    C --> D["Consumer: Maven/Gradle resolve"]
    D --> E["Ứng dụng: kiểm thử, triển khai"]
    E -. "Báo lỗi và nhu cầu nâng cấp" .-> A
```

| Tình huống | Ai chủ động xử lý? | Hành động phù hợp |
| --- | --- | --- |
| Namespace chưa được xác minh nên không thể phát hành | Publisher | Hoàn thành bước xác minh quyền sử dụng namespace trên hệ thống xuất bản. |
| POM thiếu metadata hoặc bộ artifact thiếu thành phần bắt buộc | Publisher | Sửa cấu hình build/phát hành và kiểm tra lại trước khi công bố. |
| Chữ ký artifact không khớp với tệp được tải | Publisher và consumer | Publisher kiểm tra quá trình ký/tải lên; consumer dừng sử dụng tệp nghi vấn và xác minh lại. |
| GAV được khai báo nhưng Maven/Gradle báo không tìm thấy | Consumer kiểm tra trước; publisher hỗ trợ nếu tài liệu sai | Đối chiếu chính tả, repository và phiên bản đã thật sự được công bố. |
| Hai dependency bắc cầu đưa đến xung đột phiên bản | Consumer, với dữ liệu từ publisher | Xem dependency tree, điều chỉnh phiên bản hoặc cấu hình quản lý dependency và chạy lại kiểm thử. |
| Thư viện có lỗi tương thích ở phiên bản mới | Cả hai | Consumer tạm giữ phiên bản đã kiểm thử hoặc áp dụng biện pháp khắc phục; publisher sửa lỗi, phát hành bản mới và ghi rõ thay đổi. |

Điểm quan trọng: **publisher đảm bảo khả năng phát hành và cung cấp thông tin đáng tin cậy về thư viện; consumer chịu trách nhiệm quyết định có đưa thư viện đó vào sản phẩm của mình hay không**. Kho lưu trữ giúp hai phía trao đổi artifact nhưng không tự kiểm chứng mọi thuộc tính như độ an toàn, hiệu năng hay tính tương thích nghiệp vụ.

## 6. Ví dụ xuyên suốt: phát hành bản sửa lỗi

Giả sử nhóm A duy trì `com.example:format-core` và nhóm B đang sử dụng phiên bản `1.4.2` trong ứng dụng.

1. Nhóm B phát hiện lỗi xử lý ký tự Unicode, tạo báo cáo tái hiện và chỉ rõ phiên bản `1.4.2`.
2. Nhóm A sửa mã, bổ sung kiểm thử hồi quy và quyết định phát hành `1.4.3`. Nhóm A kiểm tra metadata, build, ký và công bố bản mới bằng thông tin xác thực của publisher.
3. Khi bản mới đã truy cập được qua Maven Central, nhóm A thông báo thay đổi và cách nâng cấp.
4. Nhóm B đổi GAV sang `com.example:format-core:1.4.3`, chạy lại test và kiểm tra dependency tree trước khi triển khai.

Trong ví dụ này, nhóm B không thể sửa lỗi chỉ bằng cách đổi POM của nhóm A; nhóm A cũng không thể bảo đảm rằng ứng dụng của nhóm B chắc chắn hoạt động đúng sau khi nâng cấp. Hai bên phối hợp thông qua **phiên bản bất biến, metadata rõ ràng, thông báo thay đổi và kiểm thử tích hợp**.

## 7. Bài thực hành và tiêu chí tự kiểm tra

**Bài thực hành A — góc nhìn publisher:** Hãy phác thảo một bản phát hành cho thư viện nội bộ muốn công khai trên Maven Central. Ghi rõ GAV dự kiến, cách chứng minh quyền sử dụng namespace, những trường POM cần chuẩn bị, cách sinh source/Javadoc, cách quản lý khóa ký, các bước CI/CD và cách xác nhận artifact có thể tải được sau công bố. Chưa cần gửi bất kỳ artifact nào lên kho thật.

**Bài thực hành B — góc nhìn consumer:** Trong một dự án Maven hoặc Gradle thử nghiệm, thêm dependency công khai `org.slf4j:slf4j-api:2.0.16`. Chạy lệnh hiển thị dependency tree, tìm GAV trong kết quả, xem POM đã tải trong cache và ghi lại có dependency bắc cầu nào không. Sau đó nêu những điều cần kiểm tra trước khi đưa dependency ấy vào hệ thống sản xuất.

Người học hoàn thành bài khi giải thích được:

- Vì sao publisher phải xác minh namespace và kiểm soát thông tin xác thực, trong khi consumer chỉ cần tọa độ dependency công khai.
- POM, GAV và chữ ký giúp những việc gì, cũng như giới hạn của từng cơ chế.
- Vì sao việc Maven/Gradle tải thành công một JAR chưa đủ để kết luận ứng dụng sẽ tương thích và an toàn.
- Khi bản phát hành đã công bố có lỗi, mỗi bên cần làm gì để đưa bản sửa vào ứng dụng mà vẫn truy vết được phiên bản cũ.

Mối quan hệ publisher–consumer là nền tảng cho các bước tiếp theo của quy trình Maven Central: định danh GAV, xác minh namespace, hoàn thiện POM, ký artifact, tự động hóa phát hành và kiểm chứng chất lượng bản phát hành.
