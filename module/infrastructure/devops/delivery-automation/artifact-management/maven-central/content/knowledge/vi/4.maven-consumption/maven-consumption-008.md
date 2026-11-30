# Xác minh dự án dùng được artifact ngoài môi trường máy người phát hành

Một thư viện JVM có thể biên dịch và chạy tốt trên máy tác giả nhưng vẫn không dùng được ở máy khác. Nguyên nhân thường là dependency chỉ tồn tại trong Maven local repository (`~/.m2/repository`), artifact chưa thực sự có trên Maven Central, POM được công bố thiếu dependency bắc cầu, hoặc dự án tiêu thụ cần cấu hình riêng mà nhà phát hành không nhận ra. Vì vậy, **bước kiểm chứng quan trọng sau xuất bản là cho một dự án độc lập tải và sử dụng artifact từ repository công khai trong môi trường sạch**.

Bài học thuộc chương **Sử dụng với Maven** của module `DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL`. Mục tiêu là kiểm chứng một bản phát hành thư viện JVM đã có tọa độ GAV, namespace, POM và bộ tệp phân phối phù hợp, sau đó đưa phép thử vào CI/CD để xác định người dùng bên ngoài có thể tiêu thụ nó.

## 1. Vì sao build thành công trên máy phát hành chưa đủ?

Trong quá trình phát triển, nhóm tác giả thường chạy:

```bash
mvn clean install
```

Pha `install` chép artifact của dự án vào **local repository** của người chạy Maven. Một dự án khác trên chính máy đó có thể khai báo dependency và resolve thành công ngay cả khi phiên bản ấy **chưa được upload lên Maven Central**. Tình huống tương tự xảy ra khi Maven tìm thấy artifact từ một repository riêng của doanh nghiệp, một Maven mirror nội bộ hoặc một module cùng reactor.

Ví dụ giả định: nhóm xuất bản thư viện `dev.example:invoice-client:1.4.0`. Máy tác giả đã chạy `mvn install` và có đường dẫn:

```text
~/.m2/repository/dev/example/invoice-client/1.4.0/
    invoice-client-1.4.0.pom
    invoice-client-1.4.0.jar
```

Đó chỉ là bằng chứng thư viện nằm trong **cache/kho cục bộ**. Muốn chứng minh người dùng bên ngoài có thể sử dụng, phải xác nhận Maven trên một môi trường khác tải được tọa độ ấy từ repository mà người dùng sẽ truy cập.

| Phép kiểm tra | Chứng minh được | Chưa chứng minh được |
| --- | --- | --- |
| `mvn package` trong dự án thư viện | Mã nguồn build được và tạo artifact ở `target/`. | Artifact đã công bố hay đã tải được từ bên ngoài. |
| `mvn install` trên máy phát hành | Có bản cục bộ để dự án khác cùng máy sử dụng. | Repository công khai chứa bản phát hành. |
| `mvn deploy` / tác vụ publish báo thành công | Có thao tác chuyển bản phát hành lên đích được cấu hình. | Artifact đã được phát hành công khai, POM đúng, người dùng tải và dùng được. |
| Kiểm tra URL POM/JAR trong kho đích | Các tệp chỉ định truy cập được từ kho ấy. | Dependency bắc cầu resolve đủ hoặc ứng dụng chạy được. |
| Dự án consumer độc lập, Maven repository trống, build và test qua Central | Tọa độ, POM, download, compile và một số hành vi runtime hoạt động từ nguồn được cấu hình. | Mọi môi trường Java, mọi tính năng hay mọi trường hợp sử dụng đều tương thích. |

Một test tốt vì vậy phải nêu rõ **repository nguồn**, **tọa độ và version**, **môi trường tiêu thụ** và **mức kiểm chứng** (tải được, biên dịch được, chạy được).

## 2. Điều kiện cần trước khi chạy bài thử

Chuẩn bị thông tin cho một release thực tế:

- GAV cần kiểm tra, ví dụ `dev.example:invoice-client:1.4.0` (chỉ là tên giả định).
- URL repository mà người dùng sẽ sử dụng: khi kiểm tra bản phát hành Maven Central, dùng `https://repo.maven.apache.org/maven2/` hoặc cấu hình `mavenCentral()` tương ứng trong công cụ build.
- JDK và phiên bản Maven tương thích với thư viện; ghi rõ mức Java tối thiểu được hỗ trợ.
- Một API nhỏ ổn định của thư viện để viết bài test gọi thật.
- Điều kiện POM/dependency: những dependency chạy, dependency được công bố, classifier và packaging cần thiết.

Nếu vừa upload qua Central Portal hoặc quy trình phát hành, cần phân biệt trạng thái **đã upload/đã chấp nhận** với **đã có trên kho Maven Central để tải công khai**. Chỉ thực hiện kết luận về người dùng bên ngoài khi có bằng chứng từ kho phát hành đích. Khi có độ trễ phân phối, phép thử có thể được thử lại có giới hạn; không được coi log upload thành công là bằng chứng đã phân phối xong.

Với release `dev.example:invoice-client:1.4.0`, đường dẫn dự kiến theo Maven Repository Layout là:

```text
dev/example/invoice-client/1.4.0/invoice-client-1.4.0.pom
dev/example/invoice-client/1.4.0/invoice-client-1.4.0.jar
```

Thư mục phiên bản có thể còn chứa `-sources.jar`, `-javadoc.jar`, chữ ký `.asc` và checksum. Nhưng nếu artifact có `packaging=pom`, chẳng hạn BOM hoặc parent POM, không nhất thiết có JAR chính. Đừng kết luận thiếu artifact chỉ vì thiếu `*.jar` mà chưa đọc packaging.

## 3. Thiết kế bài kiểm chứng bằng một dự án consumer độc lập

Tạo một dự án Maven **mới, nằm ngoài source tree/reactor** của thư viện. Dự án này phải khai báo bản release giống hệt cách người dùng khai báo từ tài liệu phát hành. Không dùng module của thư viện trong reactor, `systemPath`, một JAR cài thủ công hoặc `mvn install` trước đó để thay thế dependency.

Ví dụ sau sử dụng tọa độ đã biết trong hệ sinh thái Java `org.slf4j:slf4j-api:2.0.16` làm dependency minh họa để người học có thể thực hành. **Khi kiểm tra thư viện do mình phát hành, thay GAV và bài test bằng API thật của thư viện đó.** Mục tiêu của ví dụ là minh họa phép thử từ Maven Central, không phải xác nhận tình trạng mạng theo thời gian thực.

Cấu trúc tối thiểu:

```text
consumer-smoke/
├── pom.xml
├── settings-clean.xml
└── src/
    └── test/
        └── java/
            └── demo/
                └── consumer/
                    └── DependencySmokeTest.java
```

Nội dung `consumer-smoke/pom.xml`:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>

  <groupId>demo.consumer</groupId>
  <artifactId>central-consumption-smoke</artifactId>
  <version>1.0.0</version>

  <properties>
    <maven.compiler.release>17</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
  </properties>

  <dependencies>
    <dependency>
      <groupId>org.slf4j</groupId>
      <artifactId>slf4j-api</artifactId>
      <version>2.0.16</version>
    </dependency>

    <dependency>
      <groupId>org.junit.jupiter</groupId>
      <artifactId>junit-jupiter</artifactId>
      <version>5.11.4</version>
      <scope>test</scope>
    </dependency>
  </dependencies>

  <build>
    <plugins>
      <plugin>
        <groupId>org.apache.maven.plugins</groupId>
        <artifactId>maven-compiler-plugin</artifactId>
        <version>3.13.0</version>
      </plugin>
      <plugin>
        <groupId>org.apache.maven.plugins</groupId>
        <artifactId>maven-surefire-plugin</artifactId>
        <version>3.5.2</version>
      </plugin>
    </plugins>
  </build>
</project>
```

Ở đây Maven Compiler Plugin được cấu hình biên dịch theo Java 17, còn Maven Surefire Plugin thực thi test JUnit 5. Dự án consumer chỉ khai báo **dependency phát hành ngoài**; nó không khai báo source path hay module của thư viện phát hành. Khi thay dependency bằng thư viện mới, hãy chọn JDK phù hợp và kiểm tra API thật bằng một test có ý nghĩa.

Nội dung `src/test/java/demo/consumer/DependencySmokeTest.java`:

```java
package demo.consumer;

import org.junit.jupiter.api.Test;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertEquals;

class DependencySmokeTest {
    @Test
    void externalLibraryIsAvailableAtRuntime() {
        Logger logger = LoggerFactory.getLogger(DependencySmokeTest.class);

        assertNotNull(logger);
        assertEquals("org.slf4j.Logger", Logger.class.getName());
    }
}
```

Test buộc JVM nạp và gọi các lớp từ thư viện đã resolve. Ví dụ SLF4J có thể thông báo chưa cấu hình logging provider; điều đó không đồng nghĩa API JAR không sử dụng được, vì SLF4J API và logging provider là hai thành phần khác nhau. Với thư viện thật, bài test nên khởi tạo đối tượng hoặc thực hiện một thao tác tiêu biểu có thể kiểm chứng được, ví dụ phân tích dữ liệu đầu vào nhỏ và so sánh đầu ra mong đợi.

**Giới hạn của ví dụ:** một test nạp lớp chưa kiểm thử hết hành vi thư viện, cấu hình runtime hoặc tương thích nhị phân. Những API quan trọng của người dùng cần được bổ sung test và có thể cần chạy trên nhiều phiên bản JDK được hỗ trợ.

## 4. Bảo đảm Maven không vô tình dùng cache hoặc repository nội bộ

Một build mới vẫn có thể đọc `~/.m2/repository` và `~/.m2/settings.xml` mặc định. Muốn phép thử thể hiện chính xác môi trường bên ngoài, hãy cô lập cả **local repository** lẫn **cấu hình repository**.

Tệp `consumer-smoke/settings-clean.xml` tối giản:

```xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.0.0"/>
```

Trong dự án ví dụ không định nghĩa thêm `<repositories>` hoặc `<pluginRepositories>`; Maven sẽ sử dụng Maven Central theo cấu hình mặc định từ Super POM. Khi chỉ rõ cả user settings (`-s`) và global settings (`-gs`) bằng một tệp tối giản, ta tránh kế thừa các mirror/repository được khai báo trong hai tệp settings mặc định. Vẫn cần bảo đảm CI hoặc môi trường thực thi không tiêm cấu hình qua Maven wrapper, `.mvn/`, lệnh gọi ngoài hay proxy có hành vi thay thế repository.

Chạy trong thư mục `consumer-smoke`:

```bash
mvn -B -ntp -U \
  -s settings-clean.xml \
  -gs settings-clean.xml \
  -Dmaven.repo.local=.m2-isolated \
  clean verify
```

Các tùy chọn có ý nghĩa:

| Thành phần | Vì sao dùng |
| --- | --- |
| `-B` | Chạy theo batch mode, thích hợp cho CI. |
| `-ntp` | Giảm log tiến trình tải xuống không cần thiết. |
| `-U` | Yêu cầu Maven kiểm tra cập nhật metadata/snapshot phù hợp; **không có nghĩa mọi release JAR đã cache đều bị tải lại**. |
| `-s settings-clean.xml` | Chỉ rõ user settings không có mirror hay repository riêng. |
| `-gs settings-clean.xml` | Chỉ rõ global settings để tránh mirror mặc định của hệ thống. |
| `-Dmaven.repo.local=.m2-isolated` | Dùng một local repository riêng, trước lần chạy đầu phải còn trống. |
| `clean verify` | Biên dịch consumer, chạy test và hoàn thành các bước của vòng đời đến `verify`. |

Đây là cú pháp nhiều dòng dành cho shell Unix/macOS/Linux; trong PowerShell hoặc `cmd.exe`, dùng **một dòng**:

```text
mvn -B -ntp -U -s settings-clean.xml -gs settings-clean.xml -Dmaven.repo.local=.m2-isolated clean verify
```

Chỉ chạy với `.m2-isolated` **chưa từng có dữ liệu**. Nếu thư mục đó đã được sử dụng từ lần trước, tạo một vị trí mới, trống cho lần kiểm chứng độc lập kế tiếp. `mvn clean` chỉ làm sạch kết quả build của dự án; lệnh này không tự xóa local Maven repository đã chọn.

Khi dùng `settings-clean.xml` và một dự án mới, Maven phải tải cả plugin và dependency chưa có về local repository đã chọn. Sau khi hoàn thành, hãy xem log có dòng tải từ `central` tương ứng với POM/JAR của thư viện và kiểm tra version thực tế trong dependency tree. Nếu môi trường công ty buộc phải đi qua Maven mirror, hãy ghi nhận điều đó: bài thử khi ấy chứng minh khả năng dùng qua **mirror đó**. Để xác minh bản phát hành truy cập trực tiếp từ Maven Central, cần một môi trường có thể kết nối kho Central công khai theo URL dự kiến.

## 5. Đọc kết quả: không chỉ dựa vào chữ BUILD SUCCESS

Thành công của `mvn verify` là điều kiện quan trọng, nhưng cần xác minh **đúng dependency đã được chọn**. Chạy trong chính consumer project với cùng môi trường repository:

```bash
mvn -B -ntp \
  -s settings-clean.xml \
  -gs settings-clean.xml \
  -Dmaven.repo.local=.m2-isolated \
  dependency:tree -Dincludes=org.slf4j:slf4j-api
```

Trong một ví dụ không có xung đột version, cây phụ thuộc nên thể hiện dòng tương ứng:

```text
org.slf4j:slf4j-api:jar:2.0.16:compile
```

Khi kiểm tra thư viện thực, thay giá trị `-Dincludes` bằng `groupId:artifactId` của thư viện. Nếu dependency bị điều chỉnh bởi `dependencyManagement`, BOM hoặc phụ thuộc bắc cầu, phiên bản được resolve có thể khác với điều người học kỳ vọng. Kiểm tra cây phụ thuộc thay vì chỉ nhìn XML ban đầu.

Tìm thêm bằng chứng kỹ thuật:

1. **POM truy cập được:** repository trả về POM theo đúng GAV; thông tin tọa độ và packaging trong POM nhất quán với artifact.
2. **Artifact cần thiết tải được:** với thư viện `jar`, có tệp JAR chính của đúng version; với `packaging=pom`, đích tiêu thụ có thể chỉ cần POM.
3. **Dependency bắc cầu resolve được:** những dependency được POM khai báo và cần cho hoạt động của thư viện có thể tải từ repository đã cấu hình.
4. **Compile/test thành công:** consumer thực sự tham chiếu API và thực thi phép thử nhỏ; không sử dụng `systemPath` hoặc lớp nằm trong reactor thư viện gốc.
5. **Nguồn tải đã kiểm tra:** log hoặc cấu hình cho biết Maven tải từ nguồn mong muốn, không phải kho thử nghiệm/private repository ngoài dự kiến.
6. **Runtime/JDK hợp lệ:** chạy với phiên bản Java được công bố hỗ trợ; test có ý nghĩa với điều kiện người dùng thực tế.

Nếu cần kiểm tra tệp POM trực tiếp, URL release minh họa với thư viện giả định là:

```text
https://repo.maven.apache.org/maven2/dev/example/invoice-client/1.4.0/invoice-client-1.4.0.pom
```

Địa chỉ này chỉ minh họa quy tắc ghép URL; một artifact giả định thường trả về `404`. Với một release thật, hãy tính URL từ GAV thật và kiểm tra ở repository chính thức. HTTP `200` cho POM không tự chứng minh dependency bắc cầu hay API runtime hoạt động; đó là nhiệm vụ của consumer smoke test.

## 6. Tự động hóa phép thử trên một runner CI độc lập

Trong quy trình phân phối thư viện JVM, hãy đặt bước consumer verification **sau khi bản release đã có thể tải từ repository đích**. Chạy trên runner mới giúp giảm nguy cơ artifact cục bộ của máy tác giả che lấp lỗi xuất bản.

Ví dụ một workflow GitHub Actions cho thư mục `consumer-smoke/`. Đây là đoạn minh họa; cần thay trigger, GAV và bài test theo repository thực tế:

```yaml
name: Verify Maven Central consumption

on:
  workflow_dispatch:

jobs:
  external-consumer:
    runs-on: ubuntu-latest
    steps:
      - name: Check out consumer project
        uses: actions/checkout@v4

      - name: Install Java 17
        uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '17'

      - name: Resolve and test released artifact
        working-directory: consumer-smoke
        run: |
          mvn -B -ntp -U \
            -s settings-clean.xml \
            -gs settings-clean.xml \
            -Dmaven.repo.local=.m2-isolated \
            clean verify
```

Workflow này dùng một runner độc lập, không cấu hình cache Maven, và dùng local repository riêng `.m2-isolated` trong checkout. `actions/setup-java` chỉ cài JDK theo ví dụ. Nếu tổ chức thêm cấu hình Maven cache, proxy, corporate mirror hoặc private settings, cần xem lại điều kiện độc lập của bài thử.

Trong CI/CD thực tế, có thể thực hiện các mức sau:

```mermaid
flowchart TD
    A[Build, test và chuẩn bị release] --> B[Ký và xuất bản artifact]
    B --> C[Repository đích cho phép tải công khai]
    C --> D[Khởi tạo runner và consumer sạch]
    D --> E[Tải đúng GAV từ repository đích]
    E --> F{Resolve POM, JAR và dependency thành công?}
    F -- Không --> G[Điều tra trạng thái phát hành, tọa độ, POM, mirror]
    F -- Có --> H[Biên dịch và chạy smoke test]
    H --> I{Test đạt?}
    I -- Không --> J[Điều tra API, dependency runtime và JDK]
    I -- Có --> K[Ghi nhận bằng chứng và hoàn tất xác minh]
```

Nếu bản phát hành vừa được chấp nhận nhưng chưa xuất hiện trên Central, một số quy trình có thể kiểm tra lại với **số lần và khoảng thời gian giới hạn**, rồi báo rõ trạng thái chưa phân phối. Không nên thực thi lại bước `deploy` của cùng một release để chữa lỗi truy cập tạm thời; một release version công bố lên Central được kỳ vọng là bất biến. Nếu phát hiện lỗi nội dung sau phát hành, thường cần sửa nguồn và chuẩn bị version mới theo quy trình phát hành hiện hành.

## 7. Phân loại lỗi khi môi trường ngoài không tiêu thụ được

| Triệu chứng | Khả năng thường gặp | Cách xác minh hoặc khắc phục |
| --- | --- | --- |
| Consumer ở máy tác giả thành công, CI báo `Could not find artifact` | Dependency chỉ có sau `mvn install`; phát hành chưa tới Central; sai GAV. | Kiểm tra POM/JAR ở URL chính thức, thử local repository trống và so khớp GAV. |
| URL POM/JAR `404` sau khi publish | Chưa đồng bộ/public, sai đường dẫn hoặc phiên bản chưa được phát hành đúng đích. | Đối chiếu trạng thái release và Maven Repository Layout, thử lại có giới hạn. |
| POM tải được nhưng JAR chính không tải được | Sai `packaging`, artifact chính bị thiếu hoặc loại artifact không phải JAR. | Đọc `<packaging>`, phân biệt BOM/parent POM và thư viện JAR. |
| Maven tải được JAR nhưng consumer không compile | API không tương thích, import sai hoặc dependency không nằm trên compile classpath. | Đọc API thực, phiên bản được resolve và scope/transitive dependency. |
| Compile thành công nhưng runtime có `NoClassDefFoundError` | Dependency runtime chưa được khai báo hoặc chỉ hiện diện ở máy phát hành. | Chạy test trên runner sạch, kiểm tra runtime dependency, optional/exclusion và packaging. |
| `UnsupportedClassVersionError` | Thư viện được biên dịch cho Java cao hơn JDK của consumer. | Kiểm tra JDK, release target của thư viện và dải Java được hỗ trợ. |
| `NoSuchMethodError` / `NoSuchFieldError` | Runtime dùng phiên bản phụ thuộc không tương thích với lúc compile. | Xem dependency tree, dependencyManagement/BOM và đường dẫn classpath. |
| Consumer tải nhầm snapshot hoặc bản khác | Sai version, repository mirror, cache hoặc dependency management. | Kiểm tra version resolved, cấu hình repositories và nguồn tải. |
| Artifact có trên Central nhưng máy CI bị lỗi `401`, `403`, TLS/proxy | Môi trường mạng, auth hoặc mirror không phù hợp. | Đọc HTTP status/log ở CI, so cấu hình proxy/mirror và kho công khai. |
| Lỗi `Failed to execute goal` khi tải Maven plugin | Plugin build chưa tải được; không nhất thiết do thư viện. | Phân biệt plugin repository với dependency repository; thử lại từ môi trường mạng hoạt động. |

Khi chẩn đoán, cần phân biệt **lỗi tải artifact**, **lỗi POM/dependency**, **lỗi compile**, và **lỗi runtime**. Mỗi loại yêu cầu bằng chứng khác nhau. Tránh sửa phiên bản dependency tùy tiện khi vấn đề thực tế là CI dùng mirror riêng hoặc tải JAR chưa được công bố.

### Các ngộ nhận cần tránh

- **`mvn clean` không xóa `~/.m2/repository`**: nó dọn output dự án, không đảm bảo tiêu thụ từ bên ngoài.
- **`mvn -U` không có nghĩa bỏ qua mọi artifact trong cache**: dùng repository trống khi cần chứng minh lần tải đầu.
- **`dependency:get -Dtransitive=false` chỉ xác minh một phần**: nó có thể lấy được artifact chính nhưng chưa chứng minh các dependency bắc cầu cần thiết đều resolve và dùng được.
- **Thấy chữ `BUILD SUCCESS` chưa đủ**: nếu dự án consumer không thật sự tham chiếu API của thư viện, build vẫn có thể thành công dù đường đi runtime chưa được kiểm tra đầy đủ.
- **Có tệp `.asc` chưa đồng nghĩa đã xác minh nguồn gốc**: chữ ký cần được xác minh bằng khóa tin cậy và nội dung tệp tương ứng khi quy trình phát hành yêu cầu kiểm chứng chữ ký.
- **Đọc được artifact từ staging/private repository khác với Maven Central công khai**: kết luận phải ghi chính xác repository đã được thử.

## 8. Bài thực hành: kiểm tra một release mà máy tác giả dùng được nhưng CI không dùng được

Giả sử nhóm A phát triển `com.acme.payments:payment-sdk:2.1.0`. Máy phát hành đã chạy `mvn install` và một dự án consumer khác trên cùng máy test thành công. Sau đó, công việc triển khai mới chạy trong CI độc lập thất bại:

```text
Could not find artifact
com.acme.payments:payment-sdk:jar:2.1.0
in central (https://repo.maven.apache.org/maven2)
```

Nhóm xác minh thấy repository public có thư mục `com/acme/payments/payment-sdk/2.0.9/`, nhưng chưa thấy `2.1.0/`.

**Câu hỏi:**

1. Vì sao consumer trên máy tác giả có thể thành công dù Maven Central chưa có `2.1.0`?
2. Trong trường hợp này, bước kiểm tra đầu tiên nên là sửa API Java hay xem trạng thái publish và đường dẫn GAV?
3. Sau khi xác nhận `2.1.0` đã phân phối công khai, cần chạy những phép thử nào để chắc chắn người dùng ngoài tải và sử dụng được?
4. Nếu POM của `2.1.0` tham chiếu một dependency riêng mà người dùng không được phép truy cập, điều gì có thể xảy ra?

**Hướng giải:**

1. `mvn install` đã đặt `2.1.0` vào Maven local repository nên cùng máy resolve được mà không cần Central.
2. Kiểm tra tình trạng phát hành, GAV và URL POM/JAR của `2.1.0` trên repository đích. Lỗi hiện tại nằm ở bước resolve từ Central, chưa có cơ sở kết luận API sai.
3. Khởi tạo dự án consumer độc lập trên runner sạch, chỉ dùng Central, local repository trống, rồi chạy `mvn verify`; test phải gọi API thật và xem dependency tree để chắc version được chọn là `2.1.0`.
4. POM có thể tải được nhưng việc resolve dependency bắc cầu thất bại hoặc runtime thiếu lớp cần thiết. Phải sửa cấu hình công bố dependency hoặc cách phân phối theo phạm vi truy cập thực tế; không thể yêu cầu người dùng tự có kho riêng nếu thư viện được quảng bá là dùng công khai từ Central.

## 9. Tiêu chí chấp nhận cho bước kiểm chứng tiêu thụ

Một biên bản xác minh ngắn có thể ghi:

| Thông tin | Ví dụ nội dung ghi nhận |
| --- | --- |
| Tọa độ phát hành | `com.acme.payments:payment-sdk:2.1.0` (tình huống giả định). |
| Repository nguồn | Maven Central release URL chính thức. |
| Môi trường | Runner Linux sạch, JDK 17, phiên bản Maven được ghi trong log. |
| Local repository | Thư mục riêng, trống trước khi chạy. |
| Cấu hình repository | Settings kiểm soát rõ, không lấy từ máy phát hành. |
| Kết quả resolve | POM và artifact tải thành công, dependency tree có đúng version. |
| Kết quả sử dụng | Consumer compile, smoke test gọi API và `mvn verify` thành công. |
| Bằng chứng | Log CI, commit consumer test, GAV, URL repository và thời điểm xác minh. |

Nếu một mục không đạt, hãy báo rõ phần nào chưa được xác minh; tránh gộp lỗi phân phối và lỗi tương thích vào cùng thông báo mơ hồ. Khi test thành công, kết quả chứng minh **phiên bản đã kiểm tra dùng được trong môi trường và kịch bản được ghi lại**. Để hỗ trợ nhiều JDK, hệ điều hành hoặc cách tích hợp, mở rộng ma trận thử nghiệm tương ứng.

Chìa khóa của bài học là **tách máy tạo artifact khỏi máy tiêu thụ artifact**: một release JVM đủ tin cậy khi dự án độc lập có thể lấy đúng phiên bản từ repository mong muốn, đọc được POM/dependency và thực thi API thật trong môi trường sạch. Phép kiểm tra ấy nên là một bước có bằng chứng rõ ràng trong quy trình xuất bản Maven Central và CI/CD.
