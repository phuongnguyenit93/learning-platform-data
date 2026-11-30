# Bài tập đa-mô-đun: kiểm chứng POM cha hoặc BOM bằng dự án tiêu thụ độc lập

## 1. Mục tiêu thực hành

Trong bài này, bạn xây dựng một Maven reactor có nhiều module, deploy POM/JAR vào một Maven repository dạng thư mục trên máy, rồi tạo hai dự án consumer nằm ngoài reactor:

- Consumer thứ nhất khai báo một **parent POM** đã deploy và kế thừa properties, dependency management cùng plugin management.
- Consumer thứ hai **import BOM** đã deploy qua `dependencyManagement`, sau đó khai báo dependency mà không ghi version.

Hai consumer dùng local repository riêng và một repository file-based được cấu hình từ `settings.xml`. Parent consumer khai báo `<relativePath/>` để Maven không đọc nhầm POM trong cây thư mục. Cách làm này chứng minh consumer lấy POM theo tọa độ Maven từ repository, thay vì vô tình build thành công nhờ file parent nằm cạnh project.

Bạn sẽ thực hành trên Maven trước. Cuối bài có phần mở rộng kiểm tra BOM bằng Gradle.

Kết quả mong đợi:

1. Reactor producer build và deploy thành công tất cả module.
2. Repository thực hành có POM của parent, BOM và các JAR.
3. Parent consumer build độc lập và nhận được cấu hình từ parent đã deploy.
4. BOM consumer build độc lập và resolve đúng version của các dependency không khai báo version.
5. `help:effective-pom` và `dependency:tree` cho thấy version/configuration đến từ đúng POM đã xuất bản.
6. Bạn có thể giải thích khác biệt giữa aggregation, parent inheritance và BOM import.

**Phạm vi an toàn:** bài thực hành dùng groupId giả `io.acme.training` và repository file-based trên máy. Không publish các tọa độ ví dụ này lên Maven Central. Khi chuyển sang Central Publisher Portal, chỉ dùng namespace bạn sở hữu và version release chưa từng được publish.

## 2. Hiểu ba vai trò trước khi dựng project

Parent POM, aggregator POM và BOM đều thường có `<packaging>pom</packaging>`, nhưng chúng giải quyết các vấn đề khác nhau.

| Thành phần | Cách sử dụng | Điều consumer nhận được |
| --- | --- | --- |
| Aggregator POM | Khai báo `<modules>` để Maven build nhiều module trong cùng reactor | Không tự động làm consumer bên ngoài trở thành module con |
| Parent POM | Consumer khai báo `<parent>` để kế thừa properties, dependency management, plugin management và các cấu hình được Maven merge | Cấu hình và metadata được kế thừa |
| BOM | Consumer import POM qua dependency có `type=pom`, `scope=import` trong `dependencyManagement` | Các dependency version constraints được quản lý; không kế thừa plugin configuration hoặc properties như parent |

Một POM có thể đồng thời là aggregator và parent. Ví dụ trong bài, `platform-parent` làm cả hai vai trò: quản lý reactor producer và cung cấp cấu hình cho `audit-api`/`audit-core`. Consumer bên ngoài chỉ kế thừa nó khi khai báo `<parent>`.

BOM trong bài là module độc lập, không kế thừa `platform-parent`. Cách này giúp BOM có thể được import mà không buộc consumer phải kế thừa build parent. BOM chỉ quản lý version của dependency được liệt kê trong `dependencyManagement`.

Một điểm quan trọng: POM của `audit-core` vẫn tham chiếu `platform-parent`. Khi consumer tải `audit-core`, Maven phải phân giải parent POM đó để dựng model của dependency. Vì vậy, parent POM cũng phải có trong repository và consumer phải có đường truy cập tới nó.

Tài liệu Maven giải thích riêng về [project inheritance](https://maven.apache.org/guides/introduction/introduction-to-the-pom.html), [POM dependency management](https://maven.apache.org/pom.html) và [BOM import](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html).

## 3. Cấu trúc thư mục của bài thực hành

Tạo một thư mục làm việc, ví dụ `maven-parent-bom-lab`, với cấu trúc:

```text
maven-parent-bom-lab/
├── pom.xml
├── platform-bom/
│   └── pom.xml
├── audit-api/
│   ├── pom.xml
│   └── src/main/java/io/acme/training/api/ReportFormatter.java
├── audit-core/
│   ├── pom.xml
│   └── src/main/java/io/acme/training/core/DefaultReportService.java
├── consumer-parent/
│   ├── pom.xml
│   └── src/main/java/io/acme/consumer/ParentConsumer.java
├── consumer-bom/
│   ├── pom.xml
│   └── src/main/java/io/acme/consumer/BomConsumer.java
└── target/
    ├── staging-repo/
    ├── consumer-settings.xml
    ├── consumer-parent-m2/
    └── consumer-bom-m2/
```

Producer reactor gồm bốn project:

- `platform-parent`: aggregator và parent POM.
- `platform-bom`: BOM độc lập quản lý các version của thư viện.
- `audit-api`: JAR chứa interface.
- `audit-core`: JAR triển khai interface và sử dụng SLF4J.

Hai consumer được đặt ngoài danh sách `<modules>`. Chúng là project độc lập, không được Maven reactor build cùng producer.

## 4. Tạo parent POM kiêm aggregator

Tạo file `pom.xml` ở thư mục gốc:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>io.acme.training</groupId>
  <artifactId>platform-parent</artifactId>
  <version>1.0.0</version>
  <packaging>pom</packaging>
  <name>ACME Training Platform Parent</name>
  <description>Parent POM and reactor aggregator for the training libraries</description>
  <modules>
    <module>platform-bom</module>
    <module>audit-api</module>
    <module>audit-core</module>
  </modules>
  <properties>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    <maven.compiler.release>17</maven.compiler.release>
  </properties>
  <dependencyManagement>
    <dependencies>
      <dependency>
        <groupId>io.acme.training</groupId>
        <artifactId>audit-api</artifactId>
        <version>1.0.0</version>
      </dependency>
      <dependency>
        <groupId>io.acme.training</groupId>
        <artifactId>audit-core</artifactId>
        <version>1.0.0</version>
      </dependency>
      <dependency>
        <groupId>org.slf4j</groupId>
        <artifactId>slf4j-api</artifactId>
        <version>2.0.16</version>
      </dependency>
    </dependencies>
  </dependencyManagement>
  <build>
    <pluginManagement>
      <plugins>
        <plugin>
          <groupId>org.apache.maven.plugins</groupId>
          <artifactId>maven-compiler-plugin</artifactId>
          <version>3.13.0</version>
          <configuration><release>17</release></configuration>
        </plugin>
        <plugin>
          <groupId>org.apache.maven.plugins</groupId>
          <artifactId>maven-surefire-plugin</artifactId>
          <version>3.5.2</version>
        </plugin>
        <plugin>
          <groupId>org.apache.maven.plugins</groupId>
          <artifactId>maven-deploy-plugin</artifactId>
          <version>3.1.3</version>
        </plugin>
      </plugins>
    </pluginManagement>
  </build>
</project>
```

Các phần cần quan sát:

- `packaging=pom` cho biết artifact này là POM, không phải JAR.
- `<modules>` chỉ điều khiển reactor producer.
- `maven.compiler.release` và plugin compiler được khai báo ở parent để child module kế thừa.
- `dependencyManagement` quản lý version nhưng không tự thêm dependency vào classpath. Module con vẫn phải khai báo dependency mình thực sự sử dụng.
- `pluginManagement` quản lý version/cấu hình plugin. Nó không có nghĩa mọi plugin bất kỳ đều được thêm vào build của consumer.

Version `1.0.0` được cố định để bài thực hành dễ theo dõi. Trong dự án thực tế, cần có quy tắc đồng bộ version parent, BOM và các module, đồng thời kiểm tra effective POM trước khi phát hành.

## 5. Tạo BOM độc lập

Tạo `platform-bom/pom.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>io.acme.training</groupId>
  <artifactId>platform-bom</artifactId>
  <version>1.0.0</version>
  <packaging>pom</packaging>
  <name>ACME Training Platform BOM</name>
  <description>Dependency versions for the ACME training libraries</description>
  <dependencyManagement>
    <dependencies>
      <dependency>
        <groupId>io.acme.training</groupId>
        <artifactId>audit-api</artifactId>
        <version>1.0.0</version>
      </dependency>
      <dependency>
        <groupId>io.acme.training</groupId>
        <artifactId>audit-core</artifactId>
        <version>1.0.0</version>
      </dependency>
      <dependency>
        <groupId>org.slf4j</groupId>
        <artifactId>slf4j-api</artifactId>
        <version>2.0.16</version>
      </dependency>
    </dependencies>
  </dependencyManagement>
  <build>
    <plugins>
      <plugin>
        <groupId>org.apache.maven.plugins</groupId>
        <artifactId>maven-deploy-plugin</artifactId>
        <version>3.1.3</version>
      </plugin>
    </plugins>
  </build>
</project>
```

BOM này không có `<parent>`. Nó tự mô tả các version cần quản lý. Khi consumer import BOM, các version trên trở thành dependency management của consumer.

BOM không tự đưa `audit-api`, `audit-core` hoặc `slf4j-api` vào dependency graph. Consumer phải khai báo các dependency cần dùng trong `<dependencies>`.

Vì BOM không kế thừa `platform-parent`, nó cũng không nhận plugin management từ parent. Bài thực hành pin riêng Maven Deploy Plugin 3.1.3 ngay trong BOM để lệnh `altDeploymentRepository=id::url` có cùng cú pháp trên mọi module, kể cả POM độc lập.

## 6. Tạo module API

Tạo `audit-api/pom.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <parent>
    <groupId>io.acme.training</groupId>
    <artifactId>platform-parent</artifactId>
    <version>1.0.0</version>
    <relativePath>../pom.xml</relativePath>
  </parent>
  <artifactId>audit-api</artifactId>
  <name>ACME Audit API</name>
</project>
```

Tạo `audit-api/src/main/java/io/acme/training/api/ReportFormatter.java`:

```java
package io.acme.training.api;

@FunctionalInterface
public interface ReportFormatter {
    String format(String message);
}
```

Module này không khai báo version riêng vì version được kế thừa từ parent. Nó cũng không khai báo compiler plugin; cấu hình Java 17 đến từ parent POM.

## 7. Tạo module core

Tạo `audit-core/pom.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <parent>
    <groupId>io.acme.training</groupId>
    <artifactId>platform-parent</artifactId>
    <version>1.0.0</version>
    <relativePath>../pom.xml</relativePath>
  </parent>
  <artifactId>audit-core</artifactId>
  <name>ACME Audit Core</name>
  <dependencies>
    <dependency>
      <groupId>io.acme.training</groupId>
      <artifactId>audit-api</artifactId>
    </dependency>
    <dependency>
      <groupId>org.slf4j</groupId>
      <artifactId>slf4j-api</artifactId>
    </dependency>
  </dependencies>
</project>
```

Không có version ở hai dependency vì parent `dependencyManagement` quản lý chúng. Nếu bỏ parent hoặc bỏ dependency management, Maven sẽ yêu cầu version hoặc nhận lỗi model tùy trường hợp.

Tạo `audit-core/src/main/java/io/acme/training/core/DefaultReportService.java`:

```java
package io.acme.training.core;

import io.acme.training.api.ReportFormatter;
import java.util.Objects;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public final class DefaultReportService {
    private static final Logger LOG =
            LoggerFactory.getLogger(DefaultReportService.class);
    private final ReportFormatter formatter;

    public DefaultReportService(ReportFormatter formatter) {
        this.formatter = Objects.requireNonNull(formatter);
    }

    public String generate(String message) {
        LOG.debug("Generating an audit report");
        return formatter.format(message);
    }
}
```

`audit-core` phụ thuộc `audit-api` và `slf4j-api`. Parent quản lý version, còn module khai báo đúng các thư viện nó cần.

## 8. Build reactor và deploy vào repository file-based

Repository file-based mô phỏng một remote Maven repository. Cách này giúp kiểm tra layout, POM cha, BOM và dependency resolution mà không tạo release công khai hoặc cần credential Maven Central.

Từ thư mục gốc producer, xác nhận Maven và JDK:

```powershell
mvn -version
```

Build và deploy toàn bộ reactor vào `target/staging-repo`:

```powershell
$stagePath = Join-Path (Get-Location).Path "target\staging-repo"
$stageUri = ([System.Uri]$stagePath).AbsoluteUri
mvn -B clean deploy -DdeployAtEnd=true "-DaltDeploymentRepository=practice-stage::$stageUri"
```

Lệnh sử dụng Maven Deploy Plugin 3.1.3 đã được pin trong parent. Với plugin này, `altDeploymentRepository` dùng định dạng `id::url`. `file:` URI trỏ tới thư mục staging trên máy. `deployAtEnd=true` trì hoãn bước deploy đến cuối reactor để tránh ghi một phần module vào repository nếu build module khác thất bại.

Sau khi lệnh thành công, repository phải có các đường dẫn tương tự:

```text
target/staging-repo/
└── io/acme/training/
    ├── platform-parent/1.0.0/platform-parent-1.0.0.pom
    ├── platform-bom/1.0.0/platform-bom-1.0.0.pom
    ├── audit-api/1.0.0/
    │   ├── audit-api-1.0.0.pom
    │   └── audit-api-1.0.0.jar
    └── audit-core/1.0.0/
        ├── audit-core-1.0.0.pom
        └── audit-core-1.0.0.jar
```

Repository có thể còn chứa `maven-metadata.xml` và checksum files. Tên file phải theo Maven repository layout: groupId được đổi dấu chấm thành dấu gạch chéo, sau đó là artifactId, version và tên artifact.

Nếu deploy thất bại:

1. Đọc lỗi đầu tiên trong reactor, không chỉ nhìn lỗi tổng kết ở cuối.
2. Kiểm tra module nào chưa build hoặc chưa deploy.
3. Xác nhận `altDeploymentRepository` có `practice-stage::file:` và URI đúng.
4. Kiểm tra quyền ghi vào `target/staging-repo`.
5. Chạy lại sau khi sửa nguyên nhân.

Không dùng `mvn install` ở bước này. Mục tiêu là tạo một repository có layout như remote repository để consumer tra parent/BOM qua URL repository.

## 9. Tạo settings để consumer truy cập repository thực hành

Maven cần biết repository file-based ngay từ lúc phân giải parent POM hoặc BOM. Đặt repository trong `settings.xml` giúp nó có mặt trong model resolution trước khi Maven hoàn tất đọc POM của consumer.

Từ thư mục gốc producer, tạo file `target/consumer-settings.xml`:

```powershell
$stagePath = Join-Path (Get-Location).Path "target\staging-repo"
$stageUri = ([System.Uri]$stagePath).AbsoluteUri
$settings = @"
<?xml version="1.0" encoding="UTF-8"?>
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0"
          xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
          xsi:schemaLocation="http://maven.apache.org/SETTINGS/1.2.0 https://maven.apache.org/xsd/settings-1.2.0.xsd">
  <profiles>
    <profile>
      <id>practice-stage</id>
      <repositories>
        <repository>
          <id>practice-stage</id>
          <url>$stageUri</url>
          <releases><enabled>true</enabled></releases>
          <snapshots><enabled>false</enabled></snapshots>
        </repository>
      </repositories>
    </profile>
  </profiles>
  <activeProfiles>
    <activeProfile>practice-stage</activeProfile>
  </activeProfiles>
</settings>
"@
$settings | Set-Content -Path .\target\consumer-settings.xml -Encoding UTF8
```

File này chỉ dùng cho bài thực hành. Trong môi trường thực tế, cấu hình repository có thể nằm trong settings do CI quản lý hoặc trong repository manager nội bộ. Không đưa credential vào file settings nếu không cần xác thực.

Kiểm tra URI và file parent:

```powershell
Write-Output $stageUri
Test-Path .\target\staging-repo\io\acme\training\platform-parent\1.0.0\platform-parent-1.0.0.pom
```

Lệnh `Test-Path` phải trả về `True`.

## 10. Consumer A: kế thừa parent POM từ repository

Consumer A nằm trong thư mục `consumer-parent`, ngoài reactor producer. Tạo `consumer-parent/pom.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <parent>
    <groupId>io.acme.training</groupId>
    <artifactId>platform-parent</artifactId>
    <version>1.0.0</version>
    <relativePath/>
  </parent>
  <artifactId>consumer-parent-demo</artifactId>
  <name>Consumer Using Published Parent</name>
  <dependencies>
    <dependency>
      <groupId>io.acme.training</groupId>
      <artifactId>audit-api</artifactId>
    </dependency>
    <dependency>
      <groupId>io.acme.training</groupId>
      <artifactId>audit-core</artifactId>
    </dependency>
  </dependencies>
</project>
```

`<relativePath/>` rỗng yêu cầu Maven không tìm parent POM theo đường dẫn tương đối mặc định `../pom.xml`. Maven phải tìm `io.acme.training:platform-parent:1.0.0` trong local repository hoặc remote repository được cấu hình.

Hai dependency không khai báo version. Chúng nhận version từ `dependencyManagement` của parent đã publish.

Tạo `consumer-parent/src/main/java/io/acme/consumer/ParentConsumer.java`:

```java
package io.acme.consumer;

import io.acme.training.core.DefaultReportService;

public final class ParentConsumer {
    public static void main(String[] args) {
        var service = new DefaultReportService(
                message -> "PARENT-CONSUMER: " + message
        );
        System.out.println(service.generate("parent POM resolved"));
    }
}
```

Project này không khai báo `maven.compiler.release` hoặc compiler plugin. Nếu build thành công bằng JDK 17 và effective POM hiển thị cấu hình compiler từ `platform-parent`, bạn đã kiểm chứng parent inheritance.

## 11. Consumer B: import BOM đã publish

Consumer B không kế thừa `platform-parent`. Nó chỉ import BOM trong `dependencyManagement`.

Tạo `consumer-bom/pom.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>io.acme.consumer</groupId>
  <artifactId>consumer-bom-demo</artifactId>
  <version>1.0.0</version>
  <name>Consumer Importing Published BOM</name>
  <properties>
    <maven.compiler.release>17</maven.compiler.release>
  </properties>
  <dependencyManagement>
    <dependencies>
      <dependency>
        <groupId>io.acme.training</groupId>
        <artifactId>platform-bom</artifactId>
        <version>1.0.0</version>
        <type>pom</type>
        <scope>import</scope>
      </dependency>
    </dependencies>
  </dependencyManagement>
  <dependencies>
    <dependency>
      <groupId>io.acme.training</groupId>
      <artifactId>audit-api</artifactId>
    </dependency>
    <dependency>
      <groupId>io.acme.training</groupId>
      <artifactId>audit-core</artifactId>
    </dependency>
    <dependency>
      <groupId>org.slf4j</groupId>
      <artifactId>slf4j-api</artifactId>
    </dependency>
  </dependencies>
  <build>
    <plugins>
      <plugin>
        <groupId>org.apache.maven.plugins</groupId>
        <artifactId>maven-compiler-plugin</artifactId>
        <version>3.13.0</version>
        <configuration>
          <release>17</release>
        </configuration>
      </plugin>
    </plugins>
  </build>
</project>
```

Ở đây:

- BOM được khai báo với `type=pom` và `scope=import`.
- BOM phải có version cụ thể vì chính dependency import cần biết BOM nào sẽ được dùng.
- Các dependency trong `<dependencies>` không cần version vì BOM quản lý chúng.
- Consumer không kế thừa properties hoặc plugin management của parent POM.

Vì BOM không truyền build configuration, consumer tự khai báo compiler plugin 3.13.0 và Java release 17 trong POM của mình. So sánh với Consumer A: project đó nhận compiler configuration từ parent mà không cần khai báo lại.

Tạo `consumer-bom/src/main/java/io/acme/consumer/BomConsumer.java`:

```java
package io.acme.consumer;

import io.acme.training.core.DefaultReportService;

public final class BomConsumer {
    public static void main(String[] args) {
        var service = new DefaultReportService(
                message -> "BOM-CONSUMER: " + message
        );
        System.out.println(service.generate("BOM dependencies resolved"));
    }
}
```

Nếu BOM được import đúng, Maven sẽ chọn version `1.0.0` của `audit-api` và `audit-core`, cùng `2.0.16` của `slf4j-api`, dù consumer không khai báo các version này.

## 12. Build hai consumer bằng local repository cô lập

Đây là bước kiểm chứng quan trọng nhất. Không dùng local repository mặc định đang có thể chứa parent/BOM do lần build producer trước đó cài vào.

Từ thư mục gốc `maven-parent-bom-lab`, chạy consumer A:

```powershell
$parentCache = Join-Path (Get-Location).Path "target\consumer-parent-m2"
mvn -B -s .\target\consumer-settings.xml "-Dmaven.repo.local=$parentCache" -f .\consumer-parent\pom.xml clean verify
```

Sau đó chạy consumer B bằng một local repository khác:

```powershell
$bomCache = Join-Path (Get-Location).Path "target\consumer-bom-m2"
mvn -B -s .\target\consumer-settings.xml "-Dmaven.repo.local=$bomCache" -f .\consumer-bom\pom.xml clean verify
```

Hai lệnh phải kết thúc với `BUILD SUCCESS`. Chúng không gọi `install` trên producer và không phụ thuộc vào parent/BOM đã được cài sẵn trong local repository mặc định.

Nếu consumer A lỗi `Non-resolvable parent POM`:

1. Kiểm tra parent POM có trong `target/staging-repo` không.
2. Kiểm tra URI trong `consumer-settings.xml`.
3. Kiểm tra profile `practice-stage` có được kích hoạt không.
4. Kiểm tra `relativePath` đã rỗng chưa.
5. Xác nhận local repository của consumer là cache riêng.

Nếu consumer B lỗi `Non-resolvable import POM` hoặc thiếu version dependency:

1. Kiểm tra `platform-bom-1.0.0.pom` đã deploy chưa.
2. Kiểm tra `type=pom` và `scope=import`.
3. Kiểm tra GAV của BOM trong consumer có chính xác không.
4. Kiểm tra BOM có khai báo các dependency version cần thiết không.
5. Kiểm tra parent POM của `audit-core` có trong staging repository vì POM của `audit-core` tham chiếu parent đó.

## 13. Xem bằng chứng trong effective POM và dependency tree

### 13.1. Consumer dùng parent

Chạy:

```powershell
mvn -B -s .\target\consumer-settings.xml "-Dmaven.repo.local=$parentCache" -f .\consumer-parent\pom.xml help:effective-pom -Doutput=target\consumer-parent-effective-pom.xml
```

Mở file `consumer-parent/target/consumer-parent-effective-pom.xml` và tìm:

- `maven.compiler.release` có giá trị `17`.
- `maven-compiler-plugin` có version `3.13.0`.
- Dependency `audit-api` và `audit-core` có version `1.0.0`.

Các giá trị này đến từ parent POM đã được consumer resolve. Nếu consumer chỉ có `<parent>` nhưng không có các giá trị trong effective POM, kiểm tra POM đã publish và inheritance merge.

### 13.2. Consumer import BOM

Chạy:

```powershell
mvn -B -s .\target\consumer-settings.xml "-Dmaven.repo.local=$bomCache" -f .\consumer-bom\pom.xml help:effective-pom -Doutput=target\consumer-bom-effective-pom.xml
mvn -B -s .\target\consumer-settings.xml "-Dmaven.repo.local=$bomCache" -f .\consumer-bom\pom.xml dependency:tree -Dverbose
```

Trong effective POM và dependency tree, xác nhận:

- `audit-api` có version `1.0.0`.
- `audit-core` có version `1.0.0`.
- `slf4j-api` có version `2.0.16`.
- Dependency `audit-api` bắc cầu của `audit-core` không tạo version xung đột ngoài dự kiến.

Nếu BOM không được import, Maven có thể báo dependency thiếu version. Đây là lỗi hữu ích để xác nhận consumer đang thật sự phụ thuộc vào BOM.

## 14. Kiểm tra âm: chứng minh consumer không dùng file cục bộ

Thực hiện kiểm tra sau khi hai consumer đã build thành công:

1. Đưa consumer sang một thư mục riêng hoặc checkout độc lập không chứa `pom.xml` producer.
2. Giữ nguyên repository `target/staging-repo` và `consumer-settings.xml`.
3. Dùng local repository consumer mới, ví dụ `target/consumer-parent-negative-m2`.
4. Chạy lại consumer A.

Consumer A vẫn phải resolve parent từ staging repository. Nếu build chỉ thành công khi file `../pom.xml` tồn tại, `relativePath` chưa được vô hiệu hóa hoặc consumer vẫn nằm trong cây thư mục khiến Maven tìm thấy parent cục bộ.

Có thể kiểm tra tương tự với BOM consumer: BOM phải được resolve theo tọa độ repository, không được đưa vào reactor consumer.

Không xóa repository staging hoặc cache đang dùng để làm kiểm tra âm. Dùng một thư mục cache mới và chỉ thay đổi đường dẫn parent cục bộ trong một bản sao thử nghiệm.

## 15. Đối chiếu repository layout và POM đã deploy

Kiểm tra các file:

```powershell
Get-ChildItem .\target\staging-repo\io\acme\training -Recurse -File | Select-Object FullName, Length
```

Kiểm tra ít nhất:

- `platform-parent/1.0.0/platform-parent-1.0.0.pom`
- `platform-bom/1.0.0/platform-bom-1.0.0.pom`
- `audit-api/1.0.0/audit-api-1.0.0.pom`
- `audit-api/1.0.0/audit-api-1.0.0.jar`
- `audit-core/1.0.0/audit-core-1.0.0.pom`
- `audit-core/1.0.0/audit-core-1.0.0.jar`

Mở `audit-core-1.0.0.pom` đã deploy và xác nhận nó tham chiếu:

```xml
<parent>
  <groupId>io.acme.training</groupId>
  <artifactId>platform-parent</artifactId>
  <version>1.0.0</version>
</parent>
```

Đây là lý do parent POM cần được deploy cùng thư viện con. Consumer cần parent để dựng model POM của `audit-core`.

Mở `platform-bom-1.0.0.pom` và xác nhận các dependency version nằm trong `dependencyManagement`. BOM không cần khai báo các dependency đó trong `<dependencies>`.

## 16. So sánh parent POM và BOM qua kết quả

| Kiểm tra | Parent consumer | BOM consumer |
| --- | --- | --- |
| Cú pháp POM | `<parent>...</parent>` | Dependency `type=pom`, `scope=import` trong `dependencyManagement` |
| Cần khai báo version parent/BOM | Có, khai báo version parent | Có, khai báo version BOM |
| Kế thừa properties | Có | Không |
| Kế thừa plugin management | Có | Không |
| Nhận dependency version management | Có | Có, theo BOM import |
| Tự thêm dependency vào classpath | Chỉ khi parent có dependency trong `<dependencies>`; bài này không làm vậy | Không |
| Có thể dùng mà không đổi parent của consumer | Không, consumer có một parent trực tiếp | Có |
| Mục đích điển hình | Chuẩn hóa build, compiler, plugin, metadata và dependency policy | Đồng bộ version dependency cho nhiều ứng dụng/thư viện |

Không chọn BOM chỉ vì muốn chia sẻ plugin configuration. Không chọn parent chỉ để quản lý version dependency khi các consumer cần import nhiều BOM hoặc đã có parent riêng.

## 17. Mở rộng: kiểm tra BOM bằng Gradle

Gradle có thể import Maven BOM bằng `platform(...)`. Tạo một project Gradle độc lập và khai báo repository file-based cùng Maven Central:

```kotlin
repositories {
    maven {
        url = uri("../target/staging-repo")
    }
    mavenCentral()
}

dependencies {
    implementation(platform("io.acme.training:platform-bom:1.0.0"))
    implementation("io.acme.training:audit-api")
    implementation("io.acme.training:audit-core")
}
```

Chạy:

```bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency audit-core --configuration runtimeClasspath
```

Gradle phải chọn `audit-api:1.0.0` và `audit-core:1.0.0` từ BOM. Trên Windows:

```powershell
.\gradlew.bat dependencies --configuration runtimeClasspath
.\gradlew.bat dependencyInsight --dependency audit-core --configuration runtimeClasspath
```

Đường dẫn `../target/staging-repo` giả định Gradle project nằm trong thư mục con trực tiếp của `maven-parent-bom-lab`. Điều chỉnh relative path nếu đặt project ở vị trí khác.

Gradle coi Maven POM có `dependencyManagement` như một platform variant. Xem [Gradle Platforms](https://docs.gradle.org/current/userguide/platforms.html) và [Dependency Version Alignment](https://docs.gradle.org/current/userguide/dependency_version_alignment.html).

## 18. Mở rộng: chuẩn bị bundle cho Central Publisher Portal

Repository file-based chỉ kiểm tra Maven deploy và consumer resolution. Nó không kiểm tra toàn bộ quy trình validation của Central Publisher Portal.

Khi muốn chuẩn bị release thật:

1. Thay `io.acme.training` bằng namespace đã được xác minh và thuộc quyền publish của nhóm.
2. Chọn version release mới, chưa từng được publish.
3. Hoàn thiện POM metadata: name, description, URL, license, developers và SCM.
4. Tạo Sources JAR và Javadoc JAR cho artifact cần phát hành.
5. Ký các artifact theo yêu cầu Maven Central và xác minh chữ ký/fingerprint.
6. Thêm Central Publishing Maven Plugin với `publishingServerId` trỏ tới Portal token trong Maven `settings.xml`.
7. Trong lần chuẩn bị đầu, có thể dùng `skipUpload=true` để tạo bundle và kiểm tra file trước khi gửi Portal.
8. Chỉ upload và publish khi người chịu trách nhiệm release đã duyệt candidate.
9. Sau khi Portal validation thành công, publish deployment và kiểm tra trạng thái `PUBLISHED`.
10. Dùng consumer project độc lập để resolve artifact từ Maven Central sau publish.

Central Publishing Maven Plugin tạo bundle và checksum, nhưng không tự tạo mọi điều kiện cần thiết như Sources/Javadoc JAR, chữ ký GPG và metadata bắt buộc trong POM. Đọc [Sonatype — Publishing By Using the Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/) trước khi cấu hình release thật.

Không dùng version `1.0.0` và namespace giả trong bài thực hành để publish công khai. Maven Central release là bất biến; không thể dùng lại cùng GAV để thay nội dung đã công bố.

## 19. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| `Non-resolvable parent POM` | Parent chưa deploy, sai GAV hoặc settings không có repository | Kiểm tra parent POM trong staging repo và settings profile |
| Parent consumer build thành công chỉ khi chạy từ producer tree | Maven tìm thấy parent qua relative path | Đặt `<relativePath/>` rỗng và dùng consumer độc lập |
| `Non-resolvable import POM` | BOM chưa deploy hoặc sai tọa độ | Kiểm tra `platform-bom` và `type=pom`/`scope=import` |
| Dependency báo thiếu version | Parent/BOM không quản lý dependency đó | Kiểm tra `dependencyManagement` và effective POM |
| `audit-core` không resolve parent khi consumer tải | POM của `audit-core` tham chiếu parent chưa có trong repository | Deploy parent cùng module con |
| Consumer resolve version khác dự kiến | Có dependency management khác, profile hoặc version mediation | Xem `help:effective-pom` và `dependency:tree -Dverbose` |
| Producer reactor build sai thứ tự | Module dependency hoặc cấu trúc reactor không đúng | Kiểm tra `<modules>` và dependency giữa module |
| `altDeploymentRepository` không được nhận | Sai cú pháp theo version Maven Deploy Plugin | Pin Deploy Plugin 3.1.3 và dùng `id::url` |
| Consumer vẫn build khi staging repo bị thiếu | Local repository cũ đã chứa parent/BOM | Dùng local repository mới cho từng consumer |
| Gradle không tìm thấy BOM | Repository file path sai hoặc BOM chưa deploy | Kiểm tra URI repository và file POM của BOM |

## 20. Checklist hoàn thành bài thực hành

### Producer reactor

- [ ] `platform-parent` có `packaging=pom`.
- [ ] Parent có aggregator `<modules>` và cấu hình dùng chung.
- [ ] `platform-bom` là POM độc lập, có `dependencyManagement`.
- [ ] `audit-api` và `audit-core` kế thừa parent.
- [ ] `audit-core` khai báo dependency không version được parent quản lý.
- [ ] `mvn clean deploy` tạo repository file-based thành công.

### Consumer độc lập

- [ ] Parent consumer nằm ngoài `<modules>` của producer.
- [ ] Parent consumer khai báo `<relativePath/>` rỗng.
- [ ] BOM consumer import BOM với `type=pom`, `scope=import`.
- [ ] Cả hai consumer dùng local Maven repository riêng.
- [ ] Cả hai consumer build thành công từ staging repository.
- [ ] Effective POM chứng minh parent inheritance.
- [ ] Dependency tree chứng minh BOM version alignment.
- [ ] POM của `audit-core` tham chiếu parent POM đã deploy.

### Đối chiếu và release readiness

- [ ] Repository layout có đủ POM/JAR.
- [ ] Không dùng `mvn install` để giả lập remote publication.
- [ ] Đã thử consumer trong cache sạch.
- [ ] Đã phân biệt kết quả kiểm tra file repository với Portal validation.
- [ ] Nếu chuẩn bị publish thật, namespace/version/metadata/signature đã được kiểm tra và có approval.

## 21. Bài tập nâng cao và câu hỏi tự đánh giá

### Bài 1 — thay đổi version trong parent

Đổi version `audit-api` trong parent `dependencyManagement` nhưng không đổi BOM. Build lại producer và hai consumer. Giải thích vì sao parent consumer và BOM consumer có thể resolve version khác nhau.

### Bài 2 — bỏ parent khỏi repository

Trong một bản sao repository thử nghiệm, loại bỏ file POM của `platform-parent` rồi chạy BOM consumer với local repository mới. Quan sát lỗi khi Maven đọc POM của `audit-core`. Giải thích vì sao BOM import không thay thế vai trò parent của dependency POM.

### Bài 3 — BOM không tự thêm dependency

Xóa `audit-core` khỏi `<dependencies>` của BOM consumer nhưng giữ nó trong BOM `dependencyManagement`. Chạy `dependency:tree`. Giải thích vì sao BOM không tự thêm `audit-core` vào classpath.

### Bài 4 — parent không phải BOM

Tạo consumer có parent khác và import `platform-bom`. Kiểm tra consumer có thể dùng plugin management từ parent riêng và dependency version từ BOM cùng lúc hay không.

### Bài 5 — kiểm tra Gradle

Import `platform-bom` bằng `platform(...)`, bỏ version khỏi dependency `audit-core`, rồi chạy `dependencyInsight`. Giải thích vai trò của BOM đối với version alignment trong Gradle.

### Câu hỏi tự đánh giá

1. Aggregator POM khác parent POM như thế nào?
2. Vì sao `<modules>` của parent không làm consumer bên ngoài trở thành module con?
3. `<relativePath/>` rỗng có tác dụng gì trong consumer parent?
4. Vì sao parent POM cần được deploy cùng POM của module con?
5. BOM import cần những giá trị `type` và `scope` nào?
6. Vì sao BOM không truyền plugin management và properties như parent?
7. `dependencyManagement` khác `<dependencies>` như thế nào?
8. Vì sao dùng local repository sạch giúp kiểm tra publication đáng tin cậy hơn?
9. `help:effective-pom` chứng minh điều gì trong parent consumer?
10. `dependency:tree` giúp xác nhận điều gì trong BOM consumer?
11. Vì sao local file repository chưa chứng minh Central Publisher Portal đã validation?
12. Nếu release đã publish nhưng POM sai, tại sao không thể deploy lại cùng GAV để ghi đè?

## 22. Tài liệu tham khảo chính thức

- [Apache Maven — Introduction to the POM](https://maven.apache.org/guides/introduction/introduction-to-the-pom.html): parent inheritance và cấu trúc POM.
- [Apache Maven — POM Reference](https://maven.apache.org/pom.html): `dependencyManagement`, properties, build và plugin management.
- [Apache Maven — Introduction to the Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html): dependency management và import BOM.
- [Apache Maven — Introduction to Repositories](https://maven.apache.org/guides/introduction/introduction-to-repositories.html): local/remote repository và cách Maven resolve artifact.
- [Apache Maven Deploy Plugin 3.1.3](https://maven.apache.org/plugins-archives/maven-deploy-plugin-3.1.3/deploy-mojo.html): `altDeploymentRepository`, `deployAtEnd` và deploy goal.
- [Gradle — Platforms](https://docs.gradle.org/current/userguide/platforms.html): import Maven BOM và dependency constraints.
- [Gradle — Dependency Version Alignment](https://docs.gradle.org/current/userguide/dependency_version_alignment.html): dùng published platform để đồng bộ version.
- [Sonatype — Publishing By Using the Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/): tạo bundle, checksum, skip upload và yêu cầu trước khi publish.

Hoàn thành bài khi hai consumer độc lập đều resolve được artifact từ repository file-based, bằng chứng effective POM/dependency tree khớp mong đợi, và bạn giải thích được POM cha, aggregator và BOM đang đảm nhận vai trò nào.
