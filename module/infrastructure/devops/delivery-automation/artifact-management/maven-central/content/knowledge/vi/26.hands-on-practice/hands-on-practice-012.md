# Bài tập tổng hợp: lập kế hoạch phát hành và kiểm chứng thư viện qua Maven Central

Trong bài thực hành này, bạn đóng vai trò release engineer của một nhóm phát triển thư viện JVM. Nhóm cần phát hành một thư viện nhỏ lên Maven Central, cung cấp metadata và bằng chứng nguồn gốc, sau đó chứng minh rằng người dùng độc lập có thể tải và sử dụng artifact bằng cả Maven lẫn Gradle.

Bạn sẽ đi qua toàn bộ vòng đời của một release: chốt GAV và namespace, chuẩn bị source/POM, tạo sources và Javadoc JAR, ký bằng GPG, tạo bundle, kiểm tra validation trên Central Portal, publish có kiểm soát, rồi kiểm thử từ consumer project với cache sạch. Cuối bài, bạn thiết kế release gate CI/CD và bàn giao hồ sơ phát hành.

Bài học thuộc chương **Thực hành** của module **DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL**. Module hướng dẫn quy trình sử dụng và xuất bản thư viện JVM lên Maven Central: định danh GAV, xác minh namespace, chuẩn bị POM, ký artifact và kiểm chứng bản phát hành. Người học thực hành tích hợp Maven, Gradle và CI/CD để phân phối thư viện có nguồn gốc rõ ràng.

## 1. Mục tiêu và sản phẩm cần bàn giao

Sau khi hoàn thành, bạn có thể:

- Lập kế hoạch release với GAV thuộc namespace đã xác minh.
- Chuẩn bị thư viện Maven có POM và dependency metadata phù hợp.
- Tạo JAR chính, sources JAR và Javadoc JAR.
- Ký artifact bằng GPG và xác minh chữ ký từ public key.
- Tạo bundle Central, kiểm tra inventory và validation.
- Publish release theo quy trình có bước review.
- Tạo consumer project độc lập để kiểm tra bằng Maven và Gradle.
- Thiết kế CI/CD release gate, quản lý token và khóa ký qua secret store.
- Lưu bằng chứng để người khác có thể kiểm tra lại release.

### Sản phẩm cuối bài

| Sản phẩm | Nội dung cần có |
|---|---|
Release plan | GAV, namespace, version, owner, thời gian, dependency và điều kiện dừng |
Producer project | Source code, test, POM, Maven Wrapper hoặc toolchain được pin |
Release bundle | JAR, POM, sources, Javadoc, chữ ký và checksum |
Validation record | Deployment ID, trạng thái Portal, kết quả validation và quyết định publish |
Consumer verification | Kết quả build/run từ project Maven và Gradle độc lập |
CI/CD plan | Trigger, protected environment, secret handling, approval và hậu kiểm |
Release evidence | Commit/tag, file inventory, SHA-256, fingerprint khóa và log kiểm chứng |

## 2. Kịch bản thực hành

Bạn được giao phát hành thư viện **Date Utils Core** cho các ứng dụng JVM. Thư viện cung cấp API tính toán khoảng ngày, không phải một ứng dụng executable. Nhóm chọn version phát hành 1.0.0.

Tọa độ ví dụ:

```text
groupId:    com.acme.training
artifactId: date-utils-core
version:    1.0.0
GAV:        com.acme.training:date-utils-core:1.0.0
```

Các tọa độ trên chỉ dùng minh họa trong bài. Khi publish thật, thay groupId bằng namespace mà organization của bạn đã xác minh và tài khoản của bạn được cấp quyền. Không upload ví dụ com.acme.training nếu bạn không sở hữu namespace đó.

Release 1.0.0 phải là version chưa từng publish. Maven Central không cho ghi đè component đã công khai; nếu cần sửa sau khi publish, bạn phải phát hành version mới.

### Hai cách hoàn thành

1. **Mô phỏng an toàn:** build, ký, tạo bundle bằng chế độ skipUpload, kiểm tra toàn bộ file tại local, sau đó dùng consumer project với một artifact public có sẵn để luyện bước resolve. Cách này không cần token hoặc namespace thật.
2. **Phát hành thật:** dùng namespace đã xác minh, Portal user token, khóa ký và version chưa từng dùng; upload lên Central Portal, kiểm tra validation và chỉ bấm Publish sau khi nhóm đã review.

Central Portal không có sandbox publishing riêng cho mọi publisher. Không dùng namespace ví dụ hoặc version giả để thử publish production. Bài mô phỏng vẫn hoàn thành phần lớn yêu cầu kỹ thuật mà không tạo component công khai.

## 3. Chuẩn bị môi trường

### Công cụ

- JDK 17 trở lên; dùng đúng phiên bản JDK mà dự án hỗ trợ.
- Apache Maven 3.x hoặc Maven Wrapper của dự án.
- GnuPG 2.x và một signing key được quản lý an toàn.
- Git để chốt commit/tag.
- Trình duyệt để dùng Central Portal nếu thực hiện publish thật.
- Gradle Wrapper để chạy consumer test bằng Gradle.
- curl và công cụ tính SHA-256.

Tại thời điểm biên soạn bài (30-11-2026), ví dụ Maven dùng Central Publishing Maven Plugin 0.12.0. Đối chiếu release notes trước khi nâng plugin hoặc đổi major version Maven; tài liệu plugin hiện hành có ghi nhận giới hạn tương thích với Maven 4.x.

Kiểm tra công cụ:

```sh
java -version
mvn -version
gpg --version
git --version
```

Ghi lại JDK, Maven, GPG và hệ điều hành vào release plan. Không thay đổi toolchain giữa lần build tạo bundle và lần xác minh bundle.

### Chuẩn bị quyền Central Portal

Nếu phát hành thật, xác nhận trước:

1. Tài khoản Central Portal đăng nhập được.
2. Namespace thuộc đúng organization và có trạng thái verified.
3. User có quyền publish vào namespace đó.
4. Central Portal user token đã được tạo và lưu trong secret manager.
5. Public key ký đã được phân phối qua keyserver/kênh mà consumer có thể tra cứu.
6. Version dự kiến chưa tồn tại trên Maven Central.

Portal user token gồm token username và token password. Plugin Maven lấy hai giá trị này từ Maven settings.xml; không dùng mật khẩu đăng nhập Portal và không commit token vào repository.

## 4. Lập release plan trước khi build

Điền thông tin sau vào release record:

| Trường | Giá trị cần chốt |
|---|---|
Project | Date Utils Core |
GroupId | Namespace đã xác minh |
ArtifactId | date-utils-core |
Version | 1.0.0 hoặc version chưa từng publish |
Packaging | jar |
Java baseline | 17 |
Release owner | Người chịu trách nhiệm phát hành |
Signing key | Fingerprint của public key dùng ký |
Central organization | Organization sở hữu namespace |
Consumer matrix | Maven + Gradle, JDK được hỗ trợ |
Approval | Người review bundle và người duyệt publish |

Trả lời các câu hỏi:

- Namespace có thực sự thuộc nhóm phát hành không?
- GAV có ổn định và dễ hiểu với consumer không?
- Đây là release cố định hay bản phát triển? Release Central không được kết thúc bằng -SNAPSHOT.
- Public API có tương thích với version trước không?
- Dependency nào cần export qua POM?
- Ai chịu trách nhiệm giữ private signing key và Portal token?
- Nếu validation thất bại, ai sửa build và ai xác nhận bundle mới?

Không bắt đầu upload khi GAV, quyền namespace hoặc người chịu trách nhiệm chưa rõ.

## 5. Tạo producer project

Tạo project Maven có cấu trúc:

```text
date-utils-core/
├── pom.xml
├── src/
│   ├── main/
│   │   └── java/
│   │       └── com/acme/date/
│   │           └── DateRange.java
│   └── test/
│       └── java/
│           └── com/acme/date/
│               └── DateRangeTest.java
└── .mvn/
```

Package trong source code có thể độc lập với groupId, nhưng nên thống nhất naming convention để consumer và maintainer dễ hiểu.

Ví dụ API:

```java
package com.acme.date;

import java.time.LocalDate;
import java.time.temporal.ChronoUnit;
import java.util.Objects;

public final class DateRange {
    private final LocalDate start;
    private final LocalDate end;

    public DateRange(LocalDate start, LocalDate end) {
        this.start = Objects.requireNonNull(start, "start");
        this.end = Objects.requireNonNull(end, "end");
        if (end.isBefore(start)) {
            throw new IllegalArgumentException("end must not be before start");
        }
    }

    public LocalDate start() {
        return start;
    }

    public LocalDate end() {
        return end;
    }

    public long lengthInDays() {
        return ChronoUnit.DAYS.between(start, end);
    }
}
```

Ví dụ unit test với JUnit 5:

```java
package com.acme.date;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.time.LocalDate;
import org.junit.jupiter.api.Test;

class DateRangeTest {
    @Test
    void computesLengthInDays() {
        DateRange range = new DateRange(
            LocalDate.of(2026, 1, 1),
            LocalDate.of(2026, 1, 8)
        );
        assertEquals(7, range.lengthInDays());
    }

    @Test
    void rejectsEndBeforeStart() {
        assertThrows(IllegalArgumentException.class, () ->
            new DateRange(
                LocalDate.of(2026, 1, 8),
                LocalDate.of(2026, 1, 1)
            )
        );
    }
}
```

Viết unit test cho ít nhất ba trường hợp:

- Khoảng ngày hợp lệ.
- Hai đầu mút trùng nhau.
- Ngày kết thúc sớm hơn ngày bắt đầu.

Không dùng dữ liệu hiện tại hoặc timezone mặc định trong test nếu không cần thiết. Test phải lặp lại cho cùng kết quả trên máy developer và CI.

## 6. Hoàn thiện POM và metadata

Maven Central yêu cầu POM có GAV và metadata dự án. POM cũng là nơi mô tả dependency để consumer resolve dependency bắc cầu.

Ví dụ POM:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>com.acme.training</groupId>
    <artifactId>date-utils-core</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <name>Date Utils Core</name>
    <description>Reusable date range utilities for JVM applications.</description>
    <url>https://example.org/date-utils-core</url>

    <licenses>
        <license>
            <name>Apache License, Version 2.0</name>
            <url>https://www.apache.org/licenses/LICENSE-2.0.txt</url>
            <distribution>repo</distribution>
        </license>
    </licenses>

    <developers>
        <developer>
            <id>acme-maintainers</id>
            <name>Acme Maintainers</name>
            <organization>Acme</organization>
            <organizationUrl>https://example.org</organizationUrl>
        </developer>
    </developers>

    <scm>
        <connection>scm:git:https://example.org/scm/date-utils-core.git</connection>
        <developerConnection>scm:git:ssh://git@example.org/date-utils-core.git</developerConnection>
        <url>https://example.org/scm/date-utils-core</url>
        <tag>v1.0.0</tag>
    </scm>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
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

Thay groupId, project URL, license, developer và SCM bằng dữ liệu thật. Không giữ metadata giả trong release production. Nếu dự án có dependency runtime/compile, khai báo chúng trong POM; không yêu cầu consumer tự thêm dependency mà thư viện cần.

### Tự kiểm tra POM

```sh
mvn --batch-mode help:effective-pom
mvn --batch-mode validate
```

Đối chiếu:

- GroupId nằm dưới namespace đã xác minh.
- ArtifactId và version đúng release plan.
- Name, description và URL có ý nghĩa.
- License đúng với quyền phân phối source/binary.
- Developer và SCM phản ánh nhóm sở hữu dự án.
- Dependency và scope đúng với public API/runtime.

## 7. Tạo sources JAR và Javadoc JAR

Các project có packaging khác pom cần cung cấp sources và Javadoc JAR tương ứng với artifact chính. POM ở mục trước đã có phần build/plugins cho compiler và Surefire. Chèn hai plugin dưới đây vào cùng danh sách plugins đó, không tạo thêm một phần build thứ hai:

```xml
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
```

Chạy:

```sh
mvn --batch-mode clean verify
```

Kiểm tra trong thư mục target:

```text
date-utils-core-1.0.0.jar
date-utils-core-1.0.0-sources.jar
date-utils-core-1.0.0-javadoc.jar
```

Mở từng archive và xác nhận chúng có nội dung. Sources JAR phải chứa source tương ứng với bytecode; Javadoc JAR phải chứa API documentation. Không dùng archive rỗng chỉ để vượt validation nếu dự án có thể tạo tài liệu thật.

## 8. Tạo và kiểm tra GPG signing key

Maven Central yêu cầu mỗi file được publish phải có chữ ký GPG/PGP tương ứng. Public key phải có thể được consumer tìm thấy và fingerprint phải được công bố qua kênh đáng tin cậy.

### Kiểm tra signing key

```sh
gpg --list-secret-keys --keyid-format LONG
gpg --fingerprint
```

Ghi lại fingerprint đầy đủ của key dùng ký. Đối chiếu fingerprint với release plan và public key đã phân phối. Không chỉ dựa vào short key ID.

Nếu cần tạo key mới, thực hiện trên máy ký được bảo vệ theo chính sách tổ chức. Lưu private key/passphrase trong secret manager, hardware token hoặc signer được kiểm soát. Phân phối public key theo hướng dẫn GPG hiện hành của Sonatype; tuyệt đối không upload private key.

### Cấu hình Maven GPG Plugin

Thêm plugin ký artifact vào cùng danh sách build/plugins của POM:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-gpg-plugin</artifactId>
    <version>3.2.8</version>
    <executions>
        <execution>
            <id>sign-artifacts</id>
            <phase>verify</phase>
            <goals>
                <goal>sign</goal>
            </goals>
        </execution>
    </executions>
</plugin>
```

Plugin được gắn vào phase verify, sau khi JAR chính, sources và Javadoc đã được tạo. Cấu hình GPG agent, pinentry và passphrase theo môi trường máy ký; không ghi passphrase vào POM hoặc Git.

Chạy build và kiểm tra các file chữ ký:

```sh
mvn --batch-mode clean verify
```

Bundle cần có chữ ký .asc cho POM, JAR chính, sources JAR và Javadoc JAR. Nếu một artifact có classifier bổ sung được publish, file đó cũng phải được ký.

### Xác minh chữ ký

```sh
gpg --verify target/date-utils-core-1.0.0.jar.asc target/date-utils-core-1.0.0.jar
gpg --verify target/date-utils-core-1.0.0.pom.asc target/date-utils-core-1.0.0.pom
```

Lặp lại với sources và Javadoc JAR. Kết quả phải cho biết chữ ký hợp lệ và key fingerprint đúng với release plan. Chữ ký hợp lệ nhưng fingerprint sai vẫn là lỗi release.

## 9. Cấu hình Central Publishing Maven Plugin

Central Publishing Maven Plugin tạo bundle theo Maven Repository Layout, upload lên Central Portal và chờ validation. Tại thời điểm biên soạn, ví dụ dùng phiên bản 0.12.0.

Thêm plugin sau vào cùng danh sách build/plugins của POM:

```xml
<plugin>
    <groupId>org.sonatype.central</groupId>
    <artifactId>central-publishing-maven-plugin</artifactId>
    <version>0.12.0</version>
    <extensions>true</extensions>
    <configuration>
        <publishingServerId>central</publishingServerId>
        <autoPublish>false</autoPublish>
        <deploymentName>date-utils-core-1.0.0</deploymentName>
    </configuration>
</plugin>
```

publishingServerId phải khớp với server ID trong Maven settings.xml. autoPublish=false giữ bước Publish thủ công sau validation để release owner có thể review.

Plugin tự tạo checksum cho các file trong bundle theo cấu hình mặc định. Plugin không tự tạo tất cả prerequisites: bạn vẫn phải tạo sources/Javadoc JAR, chữ ký GPG và POM metadata đúng.

### Cấu hình Maven settings.xml

Trong Maven user settings, thêm server:

```xml
<settings>
    <servers>
        <server>
            <id>central</id>
            <username>PORTAL_TOKEN_USERNAME</username>
            <password>PORTAL_TOKEN_PASSWORD</password>
        </server>
    </servers>
</settings>
```

Thay placeholder bằng Portal token username/password. File settings có credential phải được bảo vệ và không commit vào repository. Trong CI, sinh settings từ secret store trong workspace tạm và xóa theo quy trình sau job.

## 10. Tạo bundle ở chế độ không upload

Trước khi gửi bundle lên Portal, hãy tạo bundle local để review. Plugin 0.12.0 có tùy chọn skipUpload: plugin vẫn stage và tạo archive nhưng dừng trước khi upload.

Tạo Maven profile riêng:

```xml
<profiles>
    <profile>
        <id>bundle-only</id>
        <build>
            <plugins>
                <plugin>
                    <groupId>org.sonatype.central</groupId>
                    <artifactId>central-publishing-maven-plugin</artifactId>
                    <configuration>
                        <skipUpload>true</skipUpload>
                    </configuration>
                </plugin>
            </plugins>
        </build>
    </profile>
</profiles>
```

Chạy:

```sh
mvn --batch-mode -Pbundle-only clean deploy
```

Plugin tạo bundle nhưng không gửi lên Central. Mặc định bundle nằm tại:

```text
target/central-publishing/central-bundle.zip
```

Nếu đường dẫn thay đổi do cấu hình outputDirectory/outputFilename, ghi lại vị trí thực tế trong release record.

### Kiểm tra bundle

Giải nén bundle vào thư mục tạm và kiểm tra layout:

```text
com/acme/training/date-utils-core/1.0.0/
    date-utils-core-1.0.0.jar
    date-utils-core-1.0.0.jar.asc
    date-utils-core-1.0.0.jar.md5
    date-utils-core-1.0.0.jar.sha1
    date-utils-core-1.0.0.pom
    date-utils-core-1.0.0.pom.asc
    date-utils-core-1.0.0.pom.md5
    date-utils-core-1.0.0.pom.sha1
    date-utils-core-1.0.0-sources.jar
    date-utils-core-1.0.0-sources.jar.asc
    date-utils-core-1.0.0-javadoc.jar
    date-utils-core-1.0.0-javadoc.jar.asc
```

Danh sách trên là các file chính để review; plugin có thể tạo thêm checksum .sha256 và .sha512. Chữ ký .asc không cần checksum riêng. Kiểm tra tất cả file có đúng version và không chứa -SNAPSHOT.

Tính SHA-256 cho bundle và lưu vào release evidence:

```sh
sha256sum target/central-publishing/central-bundle.zip
```

Trên Windows PowerShell:

```powershell
Get-FileHash target/central-publishing/central-bundle.zip -Algorithm SHA256
```

Review inventory, POM, chữ ký, checksum và dung lượng archive. Nếu có file thừa, thiếu hoặc sai GAV, sửa build rồi tạo bundle mới. Không sửa thủ công archive sau khi đã ký.

## 11. Upload và validation trên Central Portal

Chỉ thực hiện bước này khi nhóm có namespace thật, token hợp lệ và đã review bundle. Nếu đang ở nhánh mô phỏng, dừng ở bundle-only và chuyển sang consumer test.

### Upload bằng Maven

Khi bỏ profile bundle-only, lệnh sau sẽ upload bundle tới Central Portal:

```sh
mvn --batch-mode clean deploy
```

Với cấu hình autoPublish=false, plugin upload và chờ validation; release vẫn cần thao tác Publish thủ công trên Portal sau khi validation thành công.

Ghi lại:

- Deployment ID.
- Deployment name.
- GAV/PURL.
- Thời điểm upload.
- Kết quả validation.

### Kiểm tra trạng thái

Đăng nhập Central Portal → Publishing → Deployments. Mở deployment vừa tạo và đọc Validation Results.

| Trạng thái | Ý nghĩa | Hành động |
|---|---|---|
PENDING | Deployment đang chờ xử lý | Chờ Portal cập nhật |
VALIDATING | Central đang kiểm tra bundle | Theo dõi validation results |
VALIDATED | Bundle vượt qua validation | Review GAV/file inventory rồi mới Publish |
PUBLISHING | Central đang phân phối release | Chờ trạng thái cuối |
PUBLISHED | Release đã công khai | Bắt đầu consumer verification |
FAILED | Upload/validation/publish thất bại | Đọc lỗi, sửa source build và tạo deployment mới |

Không bấm Publish khi chưa kiểm tra GAV, version, namespace, file inventory và fingerprint chữ ký. Khi đã công khai, release là bất biến.

### Xử lý validation failure

| Lỗi | Việc cần kiểm tra |
|---|---|
Missing sources/Javadoc | Kiểm tra plugin attach-sources/attach-javadocs và file classifier |
Missing signature | Kiểm tra GPG plugin, phase verify và key có sẵn trong môi trường build |
Invalid signature | Xác minh file .asc khớp đúng artifact và public key/fingerprint |
Missing POM metadata | Kiểm tra name, description, URL, license, developer, SCM |
Namespace/groupId mismatch | Đối chiếu groupId với namespace đã verified |
Version đã tồn tại | Chọn version mới; không sửa hoặc upload đè release cũ |
Missing checksum | Kiểm tra plugin checksum và bundle inventory |

Sau khi sửa, build lại bundle từ source/tag đã review và tạo deployment mới. Không sửa file bên trong deployment cũ rồi giả định Portal sẽ tự nhận bản mới.

## 12. Consumer verification bằng Maven

Tạo project consumer bên ngoài producer workspace. Consumer chỉ khai báo GAV; không dùng mavenLocal(), mvn install hoặc file JAR được copy thủ công.

Ví dụ POM consumer:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>demo.consumer</groupId>
    <artifactId>date-utils-consumer-maven</artifactId>
    <version>1.0.0</version>
    <properties>
        <maven.compiler.release>17</maven.compiler.release>
    </properties>
    <dependencies>
        <dependency>
            <groupId>com.acme.training</groupId>
            <artifactId>date-utils-core</artifactId>
            <version>1.0.0</version>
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

Tạo file test consumer để xác nhận API tải từ Central:

```java
package demo;

import static org.junit.jupiter.api.Assertions.assertEquals;

import com.acme.date.DateRange;
import java.time.LocalDate;
import org.junit.jupiter.api.Test;

class ConsumerTest {
    @Test
    void usesDateUtilsCoreFromCentral() {
        DateRange range = new DateRange(
            LocalDate.of(2026, 1, 1),
            LocalDate.of(2026, 1, 8)
        );
        assertEquals(7, range.lengthInDays());
    }
}
```

Thay GAV ví dụ bằng tọa độ thật đã publish. Test này buộc Maven compile và chạy code gọi API của artifact đã tải.

Tạo local repository mới:

```sh
mvn --batch-mode \
  -U \
  -Dmaven.repo.local="$PWD/.verification/m2" \
  clean verify
```

Kiểm tra dependency tree:

```sh
mvn --batch-mode \
  -Dmaven.repo.local="$PWD/.verification/m2" \
  dependency:tree
```

Kết quả mong đợi:

- Maven tải POM/JAR từ Central hoặc repository consumer được cấu hình.
- GAV resolve đúng version.
- Consumer compile được khi gọi public API.
- Dependency bắc cầu được resolve đúng.
- Không phụ thuộc vào artifact cài trong Maven local repository của maintainer.

## 13. Consumer verification bằng Gradle

Tạo project Gradle độc lập, không khai báo mavenLocal():

```kotlin
plugins {
    id("java")
}

repositories {
    mavenCentral()
}

dependencies {
    implementation("com.acme.training:date-utils-core:1.0.0")
    testImplementation("org.junit.jupiter:junit-jupiter:5.11.4")
}

tasks.test {
    useJUnitPlatform()
}
```

Tạo file test tại đường dẫn consumer project `src/test/java/demo/ConsumerTest.java`:

```java
package demo;

import static org.junit.jupiter.api.Assertions.assertEquals;

import com.acme.date.DateRange;
import java.time.LocalDate;
import org.junit.jupiter.api.Test;

class ConsumerTest {
    @Test
    void usesDateUtilsCoreFromCentral() {
        DateRange range = new DateRange(
            LocalDate.of(2026, 1, 1),
            LocalDate.of(2026, 1, 8)
        );
        assertEquals(7, range.lengthInDays());
    }
}
```

Thay GAV ví dụ bằng release thật. Test buộc Gradle resolve dependency, compile API và chạy test từ repository đã cấu hình.

Chạy với Gradle user home mới:

```sh
GRADLE_USER_HOME="$PWD/.verification/gradle-home" \
  ./gradlew --no-daemon \
  --refresh-dependencies \
  --no-build-cache \
  --rerun-tasks \
  clean test
```

Kiểm tra dependency graph:

```sh
GRADLE_USER_HOME="$PWD/.verification/gradle-home" \
  ./gradlew dependencies --configuration runtimeClasspath
```

Kết quả mong đợi:

- Gradle tải module từ Maven Central.
- Compile/runtime dependency graph đúng.
- Không có dependency bị thiếu do POM/Gradle metadata sai.
- Build không lấy artifact từ Maven local repository.

Maven consumer kiểm tra POM; Gradle consumer có thể kiểm tra thêm Gradle Module Metadata và variant. Cả hai cần chạy trên project độc lập.

## 14. Hậu kiểm artifact trực tiếp từ Central

Sau khi deployment có trạng thái PUBLISHED, kiểm tra repository path:

```text
https://repo.maven.apache.org/maven2/com/acme/training/date-utils-core/1.0.0/
```

Đổi groupId thành path với dấu chấm được thay bằng dấu gạch chéo. Tải các file:

- POM.
- JAR chính.
- Sources JAR.
- Javadoc JAR.
- Chữ ký .asc.
- Checksum.

Tải JAR và kiểm tra SHA-256:

```sh
curl --fail --location \
  --output date-utils-core-1.0.0.jar \
  https://repo.maven.apache.org/maven2/com/acme/training/date-utils-core/1.0.0/date-utils-core-1.0.0.jar

sha256sum date-utils-core-1.0.0.jar
```

So digest tải về với release evidence được tạo từ bundle đã review. Xác minh chữ ký bằng public key đã tin cậy:

```sh
gpg --verify date-utils-core-1.0.0.jar.asc date-utils-core-1.0.0.jar
```

Nếu Portal đã báo PUBLISHED nhưng URL mới trả 404, xác nhận groupId path/version, chờ propagation trong khoảng hợp lý và thử lại có giới hạn. Không upload lại cùng GAV để xử lý độ trễ.

## 15. Thiết kế release gate CI/CD

Tổ chức pipeline theo các giai đoạn:

```text
Protected release tag
        |
        v
Checkout exact commit + setup pinned JDK/Maven
        |
        v
Unit tests + static checks + metadata validation
        |
        v
Build sources/Javadoc + GPG signing
        |
        v
Create bundle + inspect inventory + verify signatures
        |
        v
Consumer Maven/Gradle tests (release candidate/staging)
        |
        v
Protected environment approval
        |
        v
Upload to Central Portal (autoPublish=false)
        |
        v
Validation review + manual Publish approval
        |
        v
Wait for PUBLISHED + direct Central verification
        |
        v
Archive release evidence
```

### Pipeline checklist

1. Chỉ tag release được bảo vệ mới kích hoạt job publish.
2. Checkout đúng commit/tag và ghi lại commit SHA.
3. Dùng JDK/Maven/plugin version đã pin.
4. Lấy Central Portal token và GPG key từ secret store.
5. Không in environment, Maven settings hoặc HTTP Authorization header vào log.
6. Chạy test, package, Javadoc và GPG signing trước khi upload.
7. Tạo bundle và lưu file inventory/hash.
8. Dùng environment approval trước bước upload.
9. Để autoPublish=false nếu tổ chức cần người duyệt thủ công sau validation.
10. Chỉ hoàn tất pipeline khi Portal xác nhận PUBLISHED và consumer test tải được artifact.

### Pseudocode pipeline

```yaml
release:
  trigger: protected-tag-v*
  environment: central-production
  steps:
    - checkout_exact_tag
    - setup_pinned_jdk_and_maven
    - restore_gpg_signing_key_from_secret_store
    - create_maven_settings_from_portal_token_secrets
    - run: mvn --batch-mode clean verify
    - run: mvn --batch-mode -Pbundle-only clean deploy
    - inspect_bundle_and_verify_signatures
    - require_release_approval
    - run: mvn --batch-mode clean deploy
    - wait_for_portal_validation
    - require_publish_approval
    - publish_in_central_portal
    - verify_public_repository_and_consumers
    - archive_release_evidence
```

Đây là pseudocode để thiết kế pipeline, không phải workflow YAML có thể chạy nguyên trạng. Thay các bước placeholder bằng action/task của nền tảng CI đang dùng. Không đưa token hoặc private key literal vào file workflow.

Với pipeline tự động publish hoàn toàn, có thể bật autoPublish=true và cấu hình waitUntil=published. Chỉ áp dụng sau khi tổ chức đã có protected tag, environment approval, quyền secret tối thiểu và quy trình review bundle đáng tin cậy.

## 16. Tình huống lỗi để thực hành chẩn đoán

### Tình huống A: Bundle validation báo thiếu sources JAR

**Dấu hiệu:** JAR chính có mặt nhưng deployment không vượt validation.

**Cách xử lý:**

1. Kiểm tra maven-source-plugin có được gắn vào đúng module không.
2. Kiểm tra file sources JAR trong target.
3. Kiểm tra file trong bundle đã giải nén.
4. Tạo bundle mới và so inventory trước khi upload lại.

### Tình huống B: Signature có nhưng fingerprint không đúng

**Dấu hiệu:** gpg --verify báo chữ ký hợp lệ nhưng fingerprint không thuộc release plan.

**Cách xử lý:**

1. Kiểm tra keyring và signing key mặc định của runner.
2. So fingerprint đầy đủ với release record.
3. Xác nhận public key tương ứng đã được phân phối.
4. Ký lại toàn bộ bundle từ source/tag đã chốt.
5. Không publish bundle có nguồn gốc chữ ký không rõ.

### Tình huống C: Maven consumer PASS nhưng Gradle consumer FAIL

**Dấu hiệu:** Maven resolve dependency bắc cầu nhưng Gradle không tìm thấy variant hoặc dependency.

**Cách xử lý:**

1. Kiểm tra POM được tải từ Central.
2. Kiểm tra Gradle Module Metadata nếu publication có phát hành .module.
3. Kiểm tra variant attributes và dependency scope.
4. Dùng Gradle user home mới và chạy --refresh-dependencies.
5. Chạy consumer test ngoài multi-module reactor.

### Tình huống D: Portal đã PUBLISHED nhưng consumer nhận 404

**Dấu hiệu:** Deployment hoàn tất nhưng URL repository chưa trả file.

**Cách xử lý:**

1. Xác nhận deployment ID và trạng thái PUBLISHED.
2. Kiểm tra groupId path, artifactId và version.
3. Chờ propagation và retry có giới hạn.
4. Thử từ một runner/mạng độc lập.
5. Nếu kéo dài, gửi deployment ID và request details cho Central Support.

## 17. Release evidence và báo cáo bàn giao

Lưu một thư mục hồ sơ cho mỗi version:

```text
release-evidence/
└── 1.0.0/
    ├── release-plan.md
    ├── commit-and-toolchain.txt
    ├── bundle-inventory.txt
    ├── bundle.sha256
    ├── signing-fingerprint.txt
    ├── deployment-id.txt
    ├── portal-validation.txt
    ├── maven-consumer-result.txt
    ├── gradle-consumer-result.txt
    └── public-artifact-checksums.txt
```

Không lưu Portal token, private key hoặc passphrase trong hồ sơ này. Chỉ lưu fingerprint, secret reference/identifier nếu chính sách cho phép và bằng chứng không chứa credential.

### Mẫu báo cáo release

```text
Project:
GAV:
Namespace:
Source commit:
Release tag:
JDK / Maven:
Central plugin version:
GPG fingerprint:
Bundle SHA-256:
Deployment ID:
Portal validation:
Portal publish state:
Maven consumer:
Gradle consumer:
Public artifact verification:
Release owner:
Approver:
Open issues:
```

## 18. Tiêu chí đánh giá bài thực hành

| Hạng mục | Điểm | Điều kiện đạt |
|---|---:|---|
GAV và namespace | 10 | Đúng namespace, version và release plan |
POM metadata | 15 | Có đủ thông tin dự án, license, developer, SCM và dependencies |
Build artifacts | 10 | JAR, sources và Javadoc được tạo đúng |
GPG signing | 15 | Chữ ký hợp lệ và fingerprint khớp |
Bundle validation | 15 | Inventory, checksum, layout và POM chính xác |
Portal release flow | 10 | Deployment ID, validation và publish state được ghi nhận |
Maven/Gradle consumer | 15 | Hai consumer độc lập resolve, compile và chạy được |
CI/CD và evidence | 10 | Có approval gate, secret handling và release record |
**Tổng** | **100** | |

### Điều kiện không đạt

- Publish bằng namespace không thuộc quyền quản lý.
- Version đã tồn tại nhưng cố upload đè.
- Có token/private key/passphrase trong Git hoặc log công khai.
- Bundle thiếu chữ ký hoặc dùng fingerprint không được phê duyệt.
- Chỉ kiểm thử bằng mvn install, mavenLocal() hoặc cache cũ.
- Không có consumer verification từ repository công khai sau publish.

## 19. Checklist hoàn tất

### Trước upload

- [ ] Namespace đã verified và account có quyền publish.
- [ ] GAV/version đã được chốt và chưa từng publish.
- [ ] POM có metadata và dependency chính xác.
- [ ] Unit test và build pass.
- [ ] JAR, sources JAR, Javadoc JAR có trong output.
- [ ] Tất cả file đã được ký và chữ ký được xác minh.
- [ ] Public key/fingerprint được phân phối và ghi nhận.
- [ ] Bundle có checksum và inventory.
- [ ] Bundle đã được review; không có file thừa hoặc sai GAV.

### Trong Portal

- [ ] Deployment ID được ghi lại.
- [ ] Validation Results không còn lỗi.
- [ ] Người review xác nhận GAV, namespace, version và fingerprint.
- [ ] Publish chỉ được thực hiện sau approval.
- [ ] Portal hiển thị trạng thái PUBLISHED.

### Sau publish

- [ ] POM/JAR/classifiers tải được từ Central.
- [ ] SHA-256 khớp release evidence.
- [ ] Chữ ký GPG hợp lệ.
- [ ] Maven consumer sạch resolve và chạy được.
- [ ] Gradle consumer sạch resolve và chạy được.
- [ ] CI job và deployment ID được lưu.
- [ ] Release report đã bàn giao cho maintainer.

## 20. Bài tập tự kiểm tra

**Bài 1.** Tại sao cần xác minh namespace trước khi build release?

**Đáp án:** Namespace là ranh giới quyền publish. Nếu groupId không nằm dưới namespace đã xác minh hoặc tài khoản không có quyền, Central sẽ từ chối upload. Xác minh sớm tránh tạo bundle với GAV không hợp lệ.

**Bài 2.** Central Publishing Maven Plugin có tự tạo sources JAR, Javadoc JAR và GPG signature không?

**Đáp án:** Không. Plugin tạo bundle và checksum theo cấu hình, nhưng producer vẫn phải tạo sources/Javadoc và ký từng file. POM metadata cũng cần được khai báo đúng.

**Bài 3.** Vì sao bài thực hành dùng skipUpload=true trước khi upload thật?

**Đáp án:** Chế độ này tạo bundle local nhưng dừng trước khi gửi lên Portal. Nhóm có thể kiểm tra GAV, file inventory, checksum và chữ ký trước khi tạo deployment.

**Bài 4.** Portal validation thành công có đồng nghĩa artifact đã public chưa?

**Đáp án:** Chưa. Với autoPublish=false, deployment ở trạng thái VALIDATED vẫn cần người có quyền bấm Publish. Sau đó chờ trạng thái PUBLISHED.

**Bài 5.** Có thể sửa JAR của version đã publish rồi upload lại cùng GAV không?

**Đáp án:** Không. Maven Central coi release đã công khai là bất biến. Phải sửa source và phát hành version mới.

**Bài 6.** Vì sao cần cả Maven và Gradle consumer test?

**Đáp án:** Maven chủ yếu resolve POM, còn Gradle có thể dùng Gradle Module Metadata và variant. Một publication có thể hoạt động với Maven nhưng sai metadata/variant cho Gradle.

**Bài 7.** Release CI cần lưu token và private key vào release evidence để có thể tái hiện không?

**Đáp án:** Không. Chỉ lưu fingerprint, deployment ID, digest, commit/tag và kết quả kiểm chứng. Token/private key/passphrase phải ở secret manager.

## 21. Quy trình vận hành đề xuất

1. **Chốt GAV và quyền.** Xác minh namespace, organization, version và owner.
2. **Build producer.** Chạy unit test, compile và package từ commit/tag cố định.
3. **Tạo metadata.** Kiểm tra POM, dependencies, license, developer và SCM.
4. **Tạo file phụ trợ.** Sinh sources/Javadoc và GPG signatures.
5. **Tạo bundle-only.** Dùng skipUpload để tạo bundle local và review inventory.
6. **Upload có kiểm soát.** Dùng Portal token từ secret store và giữ manual publish approval.
7. **Validation.** Sửa mọi lỗi từ Portal trước khi Publish.
8. **Publish.** Chỉ người được duyệt thực hiện thao tác Publish.
9. **Consumer verification.** Dùng Maven local repository mới và Gradle user home mới.
10. **Hậu kiểm.** Tải file từ Central, xác minh SHA-256/chữ ký và lưu evidence.
11. **Bàn giao.** Cập nhật release record, thông báo maintainer và lưu hồ sơ.

## Tài liệu tham khảo

- [Sonatype — Publishing with the Central Publishing Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/)
- [Sonatype — Maven Central Publishing Requirements](https://central.sonatype.org/publish/requirements/)
- [Sonatype — GPG Signing Requirements](https://central.sonatype.org/publish/requirements/gpg/)
- [Sonatype — Namespace Registration](https://central.sonatype.org/register/namespace/)
- [Sonatype — Generating a Portal Token](https://central.sonatype.org/publish/generate-portal-token/)
- [Sonatype — Uploading a Bundle](https://central.sonatype.org/publish/publish-portal-upload/)
- [Sonatype — Publisher API and Deployment Status](https://central.sonatype.org/publish/publish-portal-api/)
- [Sonatype — Component Immutability](https://central.sonatype.org/publish/requirements/immutability/)
- [Apache Maven — Maven GPG Plugin](https://maven.apache.org/plugins/maven-gpg-plugin/)
- [Gradle — Declaring Dependencies](https://docs.gradle.org/current/userguide/declaring_dependencies.html)

Một release hoàn chỉnh không dừng ở việc upload thành công. Nhóm phải chứng minh được namespace hợp lệ, bundle có metadata/chữ ký/checksum đầy đủ, Central đã công khai đúng version và consumer độc lập có thể resolve, compile, chạy thư viện bằng Maven lẫn Gradle.
