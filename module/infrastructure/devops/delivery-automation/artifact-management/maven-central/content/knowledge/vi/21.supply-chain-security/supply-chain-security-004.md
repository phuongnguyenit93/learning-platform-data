# Phân biệt khóa phụ thuộc với xác minh nội dung tệp

## 1. Vì sao khóa dependency chưa đủ để bảo vệ chuỗi cung ứng?

Một dependency Maven thường được nhận diện bằng tọa độ GAV: `groupId`, `artifactId` và `version`. Build tool dùng tọa độ cùng metadata repository để tìm POM, JAR và các artifact liên quan. Khi nhóm muốn build có thể tái lập, họ thường cố định version hoặc ghi lại đồ thị dependency đã resolve bằng lockfile.

Khóa dependency giải quyết câu hỏi: **build cần dùng phiên bản module nào?** Nó giúp ngăn dependency graph tự đổi khi repository xuất hiện version mới, version range được resolve khác hoặc dependency bắc cầu thay đổi.

Nhưng khóa dependency không tự trả lời câu hỏi: **các byte mà build vừa tải có đúng là nội dung đã được kiểm tra và chấp thuận không?** Nếu một JAR tại cùng tọa độ GAV bị thay thế, một lockfile chỉ ghi version vẫn có thể cho phép build dùng tệp mới. Tọa độ không đổi, nhưng nội dung đã đổi.

Để bảo vệ dependency cần kết hợp các cơ chế khác nhau:

- **Dependency version/lock:** cố định phiên bản và đồ thị module được resolve.
- **Checksum verification:** tính hash của tệp tải về và so sánh với giá trị kỳ vọng đã được tin cậy.
- **Signature verification:** xác minh tệp được ký bằng khóa phát hành được tổ chức tin cậy.
- **Provenance/attestation:** cung cấp bằng chứng về source, builder, workflow và quy trình đã tạo artifact.

Các cơ chế này bổ sung cho nhau. Lockfile không thay checksum; checksum không chứng minh danh tính publisher; chữ ký không chứng minh mã nguồn an toàn; provenance không thay kiểm thử và review dependency.

Trong module quản lý artifact Maven Central, người học cần hiểu sự khác biệt này để kiểm soát cả thư viện trực tiếp, dependency bắc cầu, Maven/Gradle plugin và artifact được tải trong CI/CD.

Sau bài học, người học có thể:

1. Phân biệt version locking với kiểm tra byte-level integrity.
2. Giải thích vì sao cùng GAV có thể trả về nội dung khác nhau nếu repository hoặc metadata bị thay đổi.
3. Cấu hình Gradle dependency locking và dependency verification đúng mục đích.
4. Dùng Maven version management, dependency tree và checksum policy mà không nhầm chúng với lockfile hoặc checksum pinning.
5. Xác minh checksum và chữ ký từ nguồn đáng tin cậy.
6. Quản lý thay đổi verification metadata qua review.
7. Thiết kế pipeline dừng build khi phát hiện dependency không đúng phiên bản hoặc nội dung.

## 2. Phân biệt bốn lớp kiểm soát

| Cơ chế | Dữ liệu được ràng buộc | Phát hiện được | Không tự phát hiện được |
| --- | --- | --- | --- |
| Version declaration / BOM | Version được khai báo hoặc quản lý | Version range, version động hoặc version xung đột nếu có rule phù hợp | JAR khác byte nhưng vẫn cùng GAV |
| Dependency lock | Phiên bản module đã resolve, thường gồm dependency bắc cầu | Đồ thị resolve thay đổi ngoài lock state | Tệp JAR/POM bị thay nội dung tại cùng version |
| Checksum verification | Hash của từng artifact/metadata file | Byte tải về khác hash kỳ vọng | Publisher thật là ai nếu hash được lấy từ nguồn không đáng tin |
| Signature verification | Chữ ký và khóa công khai được tin cậy | Tệp không khớp chữ ký hoặc chữ ký từ khóa không được tin cậy | Chất lượng, an toàn hoặc hành vi đúng đắn của code đã ký |

Một pipeline có thể dùng lockfile mà không xác minh checksum. Khi đó nó có thể resolve đúng version nhưng nhận binary đã bị thay đổi. Ngược lại, pipeline có checksum nhưng không khóa version có thể tải một version mới hợp lệ về chữ ký/hash, dù nhóm chưa review thay đổi dependency graph.

### 2.1. Ví dụ cùng GAV nhưng khác nội dung

Giả sử project khai báo:

```text
com.example:report-core:1.4.0
```

Build đầu tải JAR có SHA-256:

```text
6b9f...a210
```

Sau đó một mirror hoặc repository bị cấu hình sai trả về JAR khác nhưng vẫn ở đường dẫn:

```text
com/example/report-core/1.4.0/report-core-1.4.0.jar
```

JAR mới có SHA-256:

```text
bd31...8c42
```

Nếu lock chỉ ghi com.example:report-core:1.4.0, version vẫn khớp và lock không có thông tin để phân biệt hai bộ byte. Checksum verification với hash kỳ vọng 6b9f...a210 sẽ phát hiện sai lệch và làm build thất bại.

Nếu attacker có thể thay cả JAR và checksum file được tải từ cùng repository, phép so sánh checksum đó có thể vẫn thành công. Khi có chữ ký, consumer còn phải xác minh chữ ký với public key/fingerprint đã được xác thực độc lập.

## 3. Version management và dependency locking

### 3.1. Cố định version trực tiếp

Khai báo version rõ ràng giúp giảm thay đổi ngoài dự kiến:

```kotlin
dependencies {
    implementation("org.apache.commons:commons-lang3:3.17.0")
}
```

Khai báo version cụ thể cho biết project muốn module version nào. Nhưng chỉ khai báo version trực tiếp chưa chắc đã cố định toàn bộ dependency graph: dependency bắc cầu có thể có version riêng, version range hoặc xung đột được giải quyết theo quy tắc của build tool.

### 3.2. BOM và dependencyManagement

BOM tập trung quản lý phiên bản của một nhóm dependency:

```xml
<dependencyManagement>
  <dependencies>
    <dependency>
      <groupId>org.springframework</groupId>
      <artifactId>spring-framework-bom</artifactId>
      <version>6.2.3</version>
      <type>pom</type>
      <scope>import</scope>
    </dependency>
  </dependencies>
</dependencyManagement>
```

Project có thể khai báo các dependency thuộc BOM mà không lặp lại version ở từng dependency. BOM giúp đồng bộ version theo một release train và làm diff cập nhật dễ review.

Tuy nhiên, BOM là metadata quản lý version, không phải danh sách hash của từng JAR. Nếu nội dung artifact bị thay tại cùng tọa độ, BOM không phát hiện được. BOM cũng chỉ quản lý các module mà nó bao phủ; cần kiểm tra các dependency còn lại trong dependency tree.

### 3.3. Dependency locking trong Gradle

Gradle dependency locking lưu các version đã resolve cho những configuration được bật locking. Lock state thường được lưu trong file `gradle.lockfile` và nên được commit vào source control.

Ví dụ Kotlin DSL:

```kotlin
dependencyLocking {
    lockAllConfigurations()
}
```

Tạo hoặc cập nhật lock state bằng cách resolve các configuration cần khóa:

```bash
./gradlew dependencies --write-locks
```

Ví dụ rút gọn một file `gradle.lockfile`:

```text
org.apache.commons:commons-lang3:3.17.0=compileClasspath,runtimeClasspath
org.slf4j:slf4j-api:2.0.16=compileClasspath,runtimeClasspath
```

Lock file ghi module và version đã resolve, thường cả dependency bắc cầu. Khi build sau resolve ra version hoặc dependency graph khác với lock state, Gradle có thể báo lỗi thay vì âm thầm đổi graph.

Dependency locking đặc biệt hữu ích khi project dùng dynamic version như 1.+ hoặc version range. Tuy nhiên, không nên dùng locking để làm cho dependency changing như -SNAPSHOT trở nên bất biến. Gradle cảnh báo rằng changing version có thể giữ nguyên tọa độ nhưng thay đổi nội dung; cần dùng chiến lược riêng cho snapshot.

Lưu ý về phạm vi: `dependencyLocking { lockAllConfigurations() }` khóa các configuration của project, nhưng không tự động khóa `buildscript.classpath`. Nếu build dùng script plugin qua buildscript block và cần khóa các dependency đó, cấu hình riêng:

```kotlin
buildscript {
    configurations.classpath {
        resolutionStrategy.activateDependencyLocking()
    }
}
```

Plugin khai báo qua `plugins { }` vẫn cần được kiểm soát version và nguồn tải; không giả định lock state của application runtime đã bao phủ mọi code chạy trong build.

### 3.4. Cập nhật lock state có kiểm soát

Khi nâng version, hãy tạo diff rõ ràng:

```bash
./gradlew dependencies --update-locks org.apache.commons:commons-lang3
```

Sau đó:

1. Xem thay đổi trong gradle.lockfile.
2. Xác định dependency trực tiếp và bắc cầu nào đã đổi.
3. Đọc release note/changelog và kiểm tra compatibility.
4. Chạy test, static analysis và integration test.
5. Cập nhật checksum/signature metadata ở bước riêng.
6. Review lockfile và verification metadata cùng thay đổi dependency.

Không chấp nhận lockfile mới chỉ vì lệnh Gradle tạo ra nó. Lockfile chứng minh version được resolve trong lần cập nhật; người review vẫn cần xác nhận version mới được phép sử dụng.

### 3.5. Maven quản lý version và dependency graph

Maven dùng version trong POM, `dependencyManagement`, parent POM và BOM để quản lý dependency. Có thể dùng dependency plugin để xem đồ thị thực tế:

```bash
mvn dependency:tree
mvn dependency:tree -Dverbose
mvn help:effective-pom
```

dependency:tree cho biết version được Maven resolve và đường dẫn dependency bắc cầu. help:effective-pom giúp xem kết quả sau khi áp dụng parent, properties và dependency management.

Với release, ưu tiên version cụ thể và tránh version range/dynamic version nếu không có lý do rõ ràng. Có thể dùng Maven Enforcer Plugin để áp dụng rule như cấm dependency version không được chỉ định hoặc kiểm soát dependency convergence.

Maven dependencyManagement và BOM giúp quản lý version; output dependency:tree là bằng chứng đồ thị đã resolve. Chúng không phải hash pinning cho nội dung artifact. Maven core không dùng gradle.lockfile hoặc verification-metadata.xml làm định dạng xác minh dependency; nếu tổ chức dùng plugin/extension bên ngoài để tạo lock hoặc verify, phải quản lý và review cơ chế đó như một thành phần build riêng.

## 4. Checksum verification: xác minh byte tải về

### 4.1. Checksum là gì?

Checksum là giá trị hash được tính từ byte của một tệp. Với SHA-256, chỉ cần thay đổi một byte của JAR thì hash gần như chắc chắn thay đổi.

Checksum trả lời câu hỏi: **tệp hiện tại có giống tệp được đại diện bởi hash kỳ vọng hay không?**

Checksum không trả lời trực tiếp:

- Ai đã tạo artifact?
- Artifact có được tạo từ source code đã review không?
- Dependency có an toàn hay có lỗ hổng không?
- Hash kỳ vọng có được lấy từ nguồn đáng tin cậy không?

Với dependency quan trọng, hãy lấy hash kỳ vọng từ nguồn độc lập đáng tin cậy, chẳng hạn trang release chính thức, release manifest đã ký hoặc metadata verification được tổ chức review và commit. Hash tải cùng lúc từ cùng repository có thể phát hiện lỗi truyền tải nhưng không đủ để chống một repository bị kiểm soát hoàn toàn.

### 4.2. Tính hash của JAR

Linux:

```bash
sha256sum report-core-1.4.0.jar
```

macOS:

```bash
shasum -a 256 report-core-1.4.0.jar
```

Windows PowerShell:

```powershell
Get-FileHash .\report-core-1.4.0.jar -Algorithm SHA256
```

So sánh giá trị với hash đã được xác minh. Không chỉ so sánh hai hash tải từ cùng một repository nếu mục tiêu là xác minh chống giả mạo.

### 4.3. Phạm vi file cần xác minh

Một module có thể tải nhiều tệp:

- POM hoặc Gradle Module Metadata.
- JAR chính.
- Sources JAR và Javadoc JAR.
- Native artifact hoặc classifier theo nền tảng.
- Plugin marker/metadata và plugin JAR.
- Parent POM, BOM và dependency bắc cầu.

Chỉ xác minh JAR chính là chưa đủ nếu build còn tải plugin hoặc metadata có khả năng thay đổi dependency graph. Gradle dependency verification có thể kiểm tra artifact và metadata file; cần giữ verify-metadata bật trừ khi có lý do đã được đánh giá.

## 5. Gradle dependency verification

Gradle có cơ chế dependency verification riêng, sử dụng file `gradle/verification-metadata.xml`. Cơ chế này kiểm tra nội dung artifact và metadata khi Gradle tải dependency/plugin.

### 5.1. Tạo metadata ban đầu

Có thể tạo checksum SHA-256 cho các dependency được resolve:

```bash
./gradlew --write-verification-metadata sha256
```

Nếu artifact có chữ ký PGP và nhóm đã xác định cách tin cậy public key, có thể tạo cả checksum và chữ ký:

```bash
./gradlew --write-verification-metadata sha256,pgp
```

Gradle ghi dữ liệu vào:

```text
gradle/verification-metadata.xml
```

Khi file này tồn tại, Gradle bật dependency verification trong build. Artifact hoặc metadata không có entry hợp lệ sẽ khiến verification thất bại theo chế độ strict mặc định.

Dependency verification bảo vệ các artifact Gradle tải từ repository. Nó không tự xác minh JAR mà chính project đang build tạo ra; artifact nội bộ vẫn cần test, checksum, signing và provenance trong quy trình phát hành riêng.

### 5.2. Ví dụ verification metadata

Ví dụ rút gọn:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<verification-metadata
    xmlns="https://schema.gradle.org/dependency-verification">
  <configuration>
    <verify-metadata>true</verify-metadata>
    <verify-signatures>true</verify-signatures>
  </configuration>
  <components>
    <component group="com.example" name="report-core" version="1.4.0">
      <artifact name="report-core-1.4.0.jar">
        <sha256 value="REPLACE_WITH_REVIEWED_SHA256"/>
        <pgp value="FULL_TRUSTED_KEY_FINGERPRINT"/>
      </artifact>
      <artifact name="report-core-1.4.0.pom">
        <sha256 value="REPLACE_WITH_REVIEWED_POM_SHA256"/>
      </artifact>
    </component>
  </components>
</verification-metadata>
```

Các giá trị trong ví dụ là placeholder, không dùng trực tiếp. Cần tạo giá trị thật từ artifact đã được xác minh, sau đó review và commit file metadata.

Gradle có thể kiểm tra chữ ký PGP .asc và checksum. Khi chữ ký hợp lệ, public key vẫn phải nằm trong danh sách trusted keys. Một chữ ký hợp lệ từ khóa chưa được xác thực không tự động làm artifact đáng tin.

### 5.3. Xác minh metadata cũng quan trọng

POM và Gradle Module Metadata có thể khai báo dependency bắc cầu, version constraints, variant và repository information. Nếu attacker sửa metadata, họ có thể khiến build tải thêm dependency ngoài dự kiến dù JAR trực tiếp chưa bị thay.

Vì vậy, giữ:

```xml
<verify-metadata>true</verify-metadata>
```

Khi metadata verification bị tắt, build có thể không phát hiện POM hoặc .module đã bị thay đổi. Chỉ tắt khi có đánh giá rủi ro cụ thể và có biện pháp thay thế.

### 5.4. Bootstrapping không phải là review bảo mật

Lệnh --write-verification-metadata lấy dữ liệu từ các artifact hiện được repository trả về. Nếu repository đã bị compromise trước khi bootstrap, Gradle có thể ghi hash của artifact độc hại vào metadata.

Sau khi sinh file:

1. Review toàn bộ diff.
2. Kiểm tra nguồn hash, chữ ký và fingerprint của dependency quan trọng.
3. Đối chiếu với release page hoặc kênh chính thức của upstream.
4. Kiểm tra các entry có origin Generated by Gradle.
5. Không tự động chuyển entry sang trạng thái đã xác minh nếu chưa kiểm tra độc lập.
6. Commit metadata và keyring cùng thay đổi dependency đã được review.

Bootstrap giúp tạo bản nháp nhanh; nó không xác nhận nguồn gốc của artifact.

### 5.5. SNAPSHOT và changing dependencies

SNAPSHOT có thể thay đổi byte trong khi GAV giữ nguyên. Nếu verification metadata chứa checksum cũ, build sẽ thất bại khi snapshot mới được tải. Điều này là hành vi đúng: nhóm phải quyết định chấp nhận snapshot mới và cập nhật metadata sau review, hoặc dùng cơ chế trust riêng cho repository nội bộ có kiểm soát.

Không dùng lockfile như cách biến SNAPSHOT thành immutable. Với release production, ưu tiên version cố định, checksum và signature đã được review.

## 6. Maven checksum policy và xác minh thủ công

### 6.1. Repository checksum policy

Maven repository có thể cung cấp checksum file bên cạnh artifact. Maven checksumPolicy điều khiển phản ứng khi checksum bị thiếu hoặc không khớp:

- fail: dừng build khi checksum verification thất bại.
- warn: cảnh báo nhưng tiếp tục.
- ignore: bỏ qua lỗi checksum.

Trong Maven 3, mặc định thường là warn; Maven 4 đặt mặc định là fail. Để hành vi rõ ràng giữa môi trường, có thể khai báo tường minh:

```xml
<repositories>
  <repository>
    <id>central</id>
    <url>https://repo.maven.apache.org/maven2</url>
    <releases>
      <enabled>true</enabled>
      <checksumPolicy>fail</checksumPolicy>
    </releases>
    <snapshots>
      <enabled>false</enabled>
    </snapshots>
  </repository>
</repositories>
```

Checksum policy của Maven xác minh checksum do repository cung cấp. Nó không tương đương một file lock/hash pin đã được nhóm kiểm tra độc lập và commit vào source control. Nếu attacker thay được cả artifact và checksum trên cùng repository, checksum policy đơn lẻ không chứng minh được publisher.

### 6.2. Tải và xác minh artifact cụ thể

Có thể tải artifact, checksum và chữ ký:

```bash
curl --fail --location --output report-core-1.4.0.jar \
  https://repo.maven.apache.org/maven2/com/example/report-core/1.4.0/report-core-1.4.0.jar

curl --fail --location --output report-core-1.4.0.jar.asc \
  https://repo.maven.apache.org/maven2/com/example/report-core/1.4.0/report-core-1.4.0.jar.asc

sha256sum report-core-1.4.0.jar
gpg --verify report-core-1.4.0.jar.asc report-core-1.4.0.jar
```

Ví dụ dùng tọa độ giả định. Sau khi GPG xác minh chữ ký, so sánh fingerprint của public key với fingerprint đã công bố qua kênh độc lập. Good signature chỉ chứng minh chữ ký khớp public key đang dùng; nó không chứng minh key thuộc đúng publisher nếu chưa xác thực fingerprint.

### 6.3. Maven dependency tree là bằng chứng version, không phải file integrity

Lệnh:

```bash
mvn dependency:tree -Dverbose
```

cho biết các dependency và version được resolve. Có thể lưu output trong CI release record để so sánh các build. Nhưng output này không chứa hash byte của từng artifact, nên không thể thay checksum verification.

Để kiểm tra nội dung, cần tải artifact hoặc dùng cơ chế verification bổ sung phù hợp với Maven build. Không nhầm dependency convergence hoặc exact version với kiểm tra integrity.

## 7. Chữ ký số và độ tin cậy của public key

### 7.1. Chữ ký chứng minh điều gì?

Publisher dùng private key để ký artifact hoặc digest của artifact. Consumer dùng public key để xác minh chữ ký. Nếu tệp thay đổi sau khi ký, phép xác minh thất bại.

Chữ ký giúp xác nhận artifact được ký bằng private key tương ứng với public key. Muốn kết luận đó là khóa của publisher mong đợi, consumer phải xác minh fingerprint và nguồn công bố khóa.

### 7.2. Kiểm tra fingerprint

Ví dụ với GnuPG:

```bash
gpg --fingerprint KEY_ID
gpg --verify report-core-1.4.0.jar.asc report-core-1.4.0.jar
```

So sánh fingerprint đầy đủ với thông tin do publisher công bố qua website chính thức, release documentation hoặc kênh độc lập đã được xác thực. Không chỉ dựa vào tên UID, email hay short key ID.

### 7.3. Chữ ký không phải bằng chứng code an toàn

Một maintainer có thể ký một artifact có lỗi hoặc chứa code độc hại. Chữ ký chỉ ràng buộc nội dung với khóa ký. Nó không xác nhận:

- Source code đã được review.
- Build process không bị compromise.
- Dependency bắc cầu không có lỗ hổng.
- Artifact không chứa hành vi không mong muốn.

Muốn tăng độ tin cậy, kết hợp chữ ký với provenance/attestation, source review, CI isolation, dependency scanning và consumer test.

## 8. Phân biệt lock, checksum, signature và provenance trong tình huống thực tế

| Tình huống | Lock | Checksum | Signature | Provenance |
| --- | --- | --- | --- | --- |
| Dependency range resolve sang version mới | Có thể phát hiện khi lock state thay đổi | Không tự phát hiện nếu hash mới được chấp nhận | Không tự phát hiện nếu artifact mới được ký hợp lệ | Có thể mô tả build/source tương ứng |
| JAR bị thay byte nhưng GAV giữ nguyên | Không | Có, nếu hash kỳ vọng đáng tin | Có, nếu chữ ký và khóa được xác minh | Có thể hỗ trợ truy vết artifact chính |
| Attacker thay JAR và checksum cùng repository | Không | Có thể không | Có, nếu attacker không có private key được tin cậy | Có thể phát hiện sai lệch với build attestation |
| Artifact ký bằng khóa lạ | Không | Hash vẫn có thể đúng | Có, nếu trust policy yêu cầu key được duyệt | Có thể liên kết builder/source |
| Artifact ký bằng khóa hợp lệ nhưng chứa lỗ hổng | Không | Không | Không | Provenance không tự chứng minh an toàn |
| POM bị sửa để thêm dependency độc hại | Không nhất thiết | Có, nếu metadata file được hash pin | Có, nếu POM có chữ ký đáng tin | Có thể ghi nhận metadata/build inputs |
| Build dùng plugin version khác | Lock/build plugin resolution có thể phát hiện nếu được bao phủ | Có thể xác minh plugin bytes | Có thể xác minh publisher của plugin | Có thể ghi workflow/toolchain |

Ví dụ, khi report-core:1.4.0 vẫn có cùng GAV nhưng SHA-256 thay đổi, pipeline phải dừng và điều tra. Không tự cập nhật checksum metadata để làm build xanh. Trước tiên xác minh nguồn artifact, repository, signature và release record; chỉ cập nhật giá trị kỳ vọng khi thay đổi là có chủ đích và được duyệt.

## 9. Quy trình thay đổi dependency an toàn

Một pull request nâng dependency nên thay đổi version lock và verification metadata trong cùng một thay đổi có review, nhưng hai file cần được đánh giá theo mục tiêu riêng.

Quy trình gợi ý:

1. Chọn version mới và đọc release note/changelog.
2. Kiểm tra GAV, repository và dependency bắc cầu.
3. Resolve graph mới trong môi trường sạch.
4. Cập nhật Gradle lock state hoặc version/BOM Maven.
5. Tải artifact mới và xác minh checksum từ nguồn đáng tin.
6. Xác minh chữ ký và fingerprint nếu upstream phát hành .asc.
7. Cập nhật verification-metadata.xml bằng giá trị đã review.
8. Chạy test, static analysis, vulnerability/license scan.
9. Review diff của lockfile, verification metadata, POM/BOM và dependency tree.
10. Commit các thay đổi cùng lý do nâng version và nguồn xác minh.

### 9.1. Khi checksum thay đổi bất ngờ

Không chạy ngay lệnh bootstrap để chấp nhận hash mới. Trước tiên:

- Dừng pipeline đang tiêu thụ artifact.
- Xác minh URL, repository mirror và GAV.
- Tải artifact từ nguồn chính thức hoặc repository độc lập.
- Tính hash nhiều lần trên bản tải về sạch.
- Kiểm tra chữ ký và fingerprint.
- So sánh với release manifest/provenance nếu có.
- Báo maintainer/repository operator nếu nghi ngờ bị thay nội dung.

Nếu cùng version release trên Maven Central trả về nội dung khác so với bản đã kiểm tra, xem đó là sự cố supply chain cần điều tra. Không ghi đè hash pin để bỏ qua cảnh báo.

### 9.2. Khi chữ ký thay đổi hoặc key rotation

Publisher có thể thay khóa ký vì rotation, hết hạn hoặc sự cố bảo mật. Khi đó:

1. Xác minh thông báo key rotation từ kênh chính thức.
2. Xác thực fingerprint khóa mới qua một kênh độc lập.
3. Kiểm tra thời điểm hiệu lực và trạng thái khóa cũ.
4. Review thay đổi trusted-keys/keyring.
5. Xác minh lại signature của artifact.
6. Giữ audit record về lý do thay đổi trust anchor.

Không thêm public key mới chỉ vì build báo untrusted key. Đó là tín hiệu cần điều tra, không phải chỉ dẫn tự động tin cậy.

## 10. Tích hợp vào CI/CD

### 10.1. Gradle pipeline

Một pipeline Gradle có thể:

```bash
./gradlew --dependency-verification strict check
```

Lock state cần được commit và cấu hình cho các configuration được resolve. Verification metadata cũng cần commit. Khi có verification failure, CI nên dừng build và lưu report để điều tra.

Không bật lenient hoặc off trong release pipeline chỉ để bỏ qua lỗi. Nếu cần điều tra tạm thời ở môi trường phát triển, ghi rõ ngoại lệ và không dùng kết quả đó để phát hành.

### 10.2. Maven pipeline

Maven có thể:

```bash
mvn -B -C clean verify
mvn -B dependency:tree -Dverbose
```

Tùy phiên bản Maven, -C bật strict checksum policy cho việc tải artifact. Đồng thời cấu hình checksumPolicy fail rõ ràng cho repository mà build sử dụng.

Lưu ý: checksum policy của Maven vẫn dựa vào checksum repository cung cấp. Đối với dependency quan trọng, cần bổ sung signature verification và/hoặc quy trình pin hash đã được xác minh độc lập.

### 10.3. Cả hai build tool đều cần bảo vệ plugin

Plugin là code chạy trên máy build và có thể thực thi task/script. Vì vậy:

- Khai báo version cụ thể cho Maven plugin và Gradle plugin.
- Kiểm soát nguồn plugin repository.
- Xác minh checksum/chữ ký plugin nếu cơ chế hỗ trợ.
- Pin Maven Wrapper distribution checksum và Gradle Wrapper distribution checksum.
- Hạn chế quyền token/signing key của build job.
- Tách pull request không tin cậy khỏi release credential.

Chỉ khóa thư viện runtime nhưng bỏ qua build plugin sẽ để lại một đường cung cấp code có quyền chạy trên CI.

## 11. Các lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Lockfile không đổi nhưng JAR có hash khác | Lock chỉ ghi version, không ghi byte | Bật checksum/signature verification |
| Build đổi dependency bắc cầu | Chưa khóa graph hoặc có dynamic version | Tạo/kiểm tra lock state, cố định version/BOM |
| Gradle báo missing verification metadata | Dependency mới hoặc artifact chưa có entry | Xác minh artifact trước rồi cập nhật metadata |
| Gradle báo checksum mismatch | Tệp đổi, cache hỏng, repository khác trả binary khác hoặc bị compromise | Dừng build, kiểm tra source/hash/signature trước khi trust |
| Gradle báo untrusted PGP key | Chữ ký hợp lệ nhưng key chưa được tin cậy | Xác minh fingerprint độc lập rồi mới thêm trusted key |
| Maven chỉ cảnh báo checksum | Maven 3 có thể dùng mặc định warn | Đặt checksumPolicy fail hoặc dùng strict checksum option |
| Checksum repository pass nhưng nghi ngờ mirror | Artifact và checksum có thể cùng bị thay | Xác minh hash/signature từ nguồn độc lập |
| SNAPSHOT verification thất bại | Nội dung cùng GAV thay đổi | Dùng policy snapshot riêng, không hạ strict verification cho release |
| Plugin chưa được xác minh | Plugin nằm ngoài phạm vi lock/verification được cấu hình | Bao phủ plugin/buildscript và wrapper distribution |

## 12. Checklist bảo vệ dependency

### Version và dependency graph

- [ ] Version trực tiếp được khai báo rõ ràng.
- [ ] Dependency bắc cầu đã được kiểm tra.
- [ ] Dynamic version/range có lý do và policy cụ thể.
- [ ] Gradle lock state bao phủ các configuration cần thiết.
- [ ] Maven BOM/dependencyManagement được review.
- [ ] Dependency tree được lưu trong CI release record.
- [ ] SNAPSHOT/changing dependency không bị dùng ngoài môi trường được phép.

### Nội dung tệp

- [ ] Checksum được tính từ đúng artifact đã tải.
- [ ] Hash kỳ vọng đến từ nguồn đáng tin cậy.
- [ ] POM/Gradle Module Metadata được xác minh khi có thể.
- [ ] Gradle verification metadata đã được review và commit.
- [ ] Maven checksum policy không ở chế độ ignore.
- [ ] Checksum mismatch làm CI thất bại.

### Danh tính và provenance

- [ ] Chữ ký được xác minh bằng public key phù hợp.
- [ ] Fingerprint được xác thực qua kênh độc lập.
- [ ] Key rotation có approval/audit record.
- [ ] Build plugin và wrapper distribution được kiểm soát.
- [ ] Source commit, workflow, builder và artifact được liên kết trong provenance.
- [ ] Không tự động tin key/hash mới khi bootstrap.

## 13. Bài thực hành và câu hỏi tự đánh giá

### Bài 1 — lockfile không phát hiện thay đổi byte

Một Gradle project có gradle.lockfile khóa com.example:report-core:1.4.0. Repository trả về JAR mới tại cùng GAV. Giải thích vì sao build vẫn có thể resolve version đó, và cách thêm checksum verification để phát hiện thay đổi nội dung.

### Bài 2 — bootstrap verification metadata

Tạo project Gradle có dependency trực tiếp và bắc cầu. Chạy --write-verification-metadata sha256, đọc gradle/verification-metadata.xml, sau đó xác minh hash của một artifact từ nguồn chính thức. Giải thích vì sao không được tự động tin mọi entry Generated by Gradle.

### Bài 3 — Maven checksum policy

Tạo Maven project sử dụng repository có checksum. Cấu hình checksumPolicy là fail, tải một dependency và quan sát hành vi khi checksum không khớp. So sánh checksum policy với việc pin hash độc lập và xác minh .asc.

### Bài 4 — sự cố repository bị thay nội dung

Một dependency cùng GAV có SHA-256 thay đổi, nhưng repository checksum vẫn khớp. Lập các bước điều tra repository mirror, official release page, chữ ký, fingerprint và provenance trước khi chấp nhận artifact.

### Bài 5 — review pull request nâng dependency

Một pull request cập nhật version, Gradle lockfile và verification metadata. Viết checklist review để xác nhận version mới được chấp thuận, hash có nguồn tin cậy, chữ ký đúng khóa và test/security scan đạt.

### Câu hỏi tự đánh giá

1. Dependency locking giải quyết vấn đề gì trong dependency resolution?
2. Vì sao lockfile không chứng minh JAR đúng nội dung?
3. Checksum khác chữ ký số như thế nào?
4. Vì sao checksum lấy từ cùng repository có thể không đủ chống attacker?
5. Gradle gradle.lockfile và verification-metadata.xml có nhiệm vụ khác nhau ra sao?
6. Vì sao phải xác minh public key fingerprint trước khi tin chữ ký?
7. Maven checksumPolicy=fail kiểm tra điều gì và còn thiếu điều gì?
8. Vì sao POM và Gradle Module Metadata cũng cần được xác minh?
9. Vì sao không nên dùng dependency locking để kiểm soát SNAPSHOT?
10. Khi hash thay đổi bất ngờ, vì sao không được bootstrap ngay hash mới?

Khóa dependency giữ cho build sử dụng đúng phiên bản đã được lựa chọn. Xác minh nội dung tệp bảo đảm byte tải về khớp với giá trị đã được tin cậy; chữ ký xác nhận khóa phát hành và provenance hỗ trợ truy vết quy trình tạo artifact. Kết hợp các lớp này giúp kiểm soát dependency graph và nội dung thực tế mà CI/CD đưa vào phần mềm.

## 14. Tài liệu tham khảo chính thức

- [Gradle — Dependency Locking](https://docs.gradle.org/current/userguide/dependency_locking.html): lock version trực tiếp và bắc cầu, vị trí lockfile, cách tạo và cập nhật lock state.
- [Gradle — Dependency Verification](https://docs.gradle.org/current/userguide/dependency_verification.html): checksum, PGP signatures, trusted keys và verification metadata.
- [Gradle — Securing Dependencies](https://docs.gradle.org/current/userguide/securing_dependencies.html): verification modes, bootstrap và giới hạn của việc sinh metadata tự động.
- [Apache Maven — POM Reference](https://maven.apache.org/pom.html): dependencyManagement, version requirements và BOM.
- [Apache Maven — Settings Reference](https://maven.apache.org/settings.html): checksumPolicy và updatePolicy cho repository.
- [Apache Maven — Repository Policy API](https://maven.apache.org/ref/4-LATEST/api/maven-api-settings/settings.html): giá trị mặc định checksumPolicy khác nhau giữa Maven 3 và Maven 4.
- [Apache Maven — Dependency Plugin Usage](https://maven.apache.org/plugins/maven-dependency-plugin/usage.html): dependency:tree và build classpath.
- [Apache Maven Resolver — How Resolver Works](https://maven.apache.org/components/resolver/how-resolver-works.html): dependency graph collection, conflict resolution và artifact resolution.
- [Apache Maven — Reproducible Builds](https://maven.apache.org/guides/mini/guide-reproducible-builds.html): tạo artifact có thể tái tạo từ source và build environment.

Các phiên bản Maven/Gradle có thể có khác biệt về mặc định và tính năng. Khi áp dụng vào pipeline, kiểm tra tài liệu của phiên bản wrapper đang dùng và ghi rõ checksum/signature policy thay vì dựa vào mặc định.
