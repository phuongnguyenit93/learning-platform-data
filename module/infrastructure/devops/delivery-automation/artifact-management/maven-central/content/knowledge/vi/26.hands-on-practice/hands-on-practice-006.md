# Bài tập chữ ký: ký và xác minh gói thử nghiệm trong môi trường cục bộ

Bài thực hành này tạo một thư viện Java nhỏ, đóng gói thành JAR cùng POM, sources JAR và Javadoc JAR, rồi dùng GnuPG tạo chữ ký OpenPGP detached cho từng file. Cuối bài, một keyring chỉ có public key sẽ xác minh chữ ký và phát hiện một bản JAR đã bị thay đổi.

Toàn bộ bài lab chạy trên máy cục bộ. Khóa tạo ra chỉ dùng cho thực hành; không upload artifact thử nghiệm hoặc khóa này lên Maven Central. Mục tiêu là hiểu file nào được ký, file .asc liên kết với dữ liệu nào, cách xác minh độc lập và vì sao checksum không thay thế chữ ký.

## 1. Kết quả cần đạt

Sau khi hoàn thành, thư mục bài lab có các file:

```text
signature-lab/
├── signature-lab-1.0.0.pom
├── signature-lab-1.0.0.jar
├── signature-lab-1.0.0.jar.asc
├── signature-lab-1.0.0-sources.jar
├── signature-lab-1.0.0-sources.jar.asc
├── signature-lab-1.0.0-javadoc.jar
├── signature-lab-1.0.0-javadoc.jar.asc
├── training-public-key.asc
├── gpg-home/
└── verify-home/
```

Bạn sẽ thực hiện được các việc sau:

- Tạo một cặp khóa OpenPGP dành riêng cho bài tập.
- Xác định fingerprint đầy đủ của khóa.
- Tạo một JAR, sources JAR, Javadoc JAR và POM thử nghiệm.
- Ký từng file bằng chữ ký detached ASCII-armored .asc.
- Xuất public key và xác minh bằng keyring độc lập.
- Thay đổi một bản sao của JAR để chứng minh xác minh chữ ký sẽ thất bại.
- Phân biệt chữ ký OpenPGP, checksum và danh tính của người sở hữu khóa.

## 2. Chuẩn bị môi trường

Cài đặt JDK và GnuPG (GPG). Mở PowerShell trong một thư mục làm việc riêng, sau đó kiểm tra:

```powershell
java -version
javac -version
jar --version
javadoc --version
gpg --version
```

Các lệnh javac, jar và javadoc phải có trong PATH. Nếu gpg không được nhận diện, cài GnuPG rồi mở terminal mới.

Tạo thư mục bài lab:

```powershell
New-Item -ItemType Directory -Force .\signature-lab | Out-Null
Set-Location .\signature-lab
```

Bài dùng PowerShell trên Windows. Trên Linux/macOS, có thể thay lệnh tạo thư mục và ghi file bằng mkdir -p, cat > file và dùng đường dẫn home GPG riêng tương đương.

## 3. Tạo thư viện Java mẫu và bộ file Maven

Tạo source tree và lớp Java đơn giản:

```powershell
New-Item -ItemType Directory -Force .\src\com\example | Out-Null
New-Item -ItemType Directory -Force .\classes | Out-Null

@'
package com.example;

/**
 * A small class used by the local signature exercise.
 */
public final class Hello {
    private Hello() {
    }

    /**
     * Returns a fixed message for the training artifact.
     *
     * @return the training message
     */
    public static String message() {
        return "signature lab";
    }
}
'@ | Set-Content -Encoding Ascii .\src\com\example\Hello.java
```

Biên dịch class, tạo binary JAR, sources JAR và Javadoc JAR:

```powershell
javac -d .\classes .\src\com\example\Hello.java
jar --create --file .\signature-lab-1.0.0.jar -C .\classes .
jar --create --file .\signature-lab-1.0.0-sources.jar -C .\src .
javadoc -quiet -d .\javadoc .\src\com\example\Hello.java
jar --create --file .\signature-lab-1.0.0-javadoc.jar -C .\javadoc .
```

Tạo POM mẫu mang tọa độ giả lập. Namespace com.example.training và URL example.invalid chỉ dành cho bài tập, không đại diện namespace đã xác minh để publish:

```powershell
@'
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>com.example.training</groupId>
  <artifactId>signature-lab</artifactId>
  <version>1.0.0</version>
  <packaging>jar</packaging>
  <name>Local Signature Lab</name>
  <description>Training artifact for detached OpenPGP signatures.</description>
  <url>https://example.invalid/signature-lab</url>
  <licenses>
    <license>
      <name>MIT License</name>
      <url>https://opensource.org/license/mit/</url>
      <distribution>repo</distribution>
    </license>
  </licenses>
  <developers>
    <developer>
      <id>training</id>
      <name>Training User</name>
    </developer>
  </developers>
  <scm>
    <connection>scm:git:https://example.invalid/signature-lab.git</connection>
    <developerConnection>scm:git:https://example.invalid/signature-lab.git</developerConnection>
    <url>https://example.invalid/signature-lab</url>
  </scm>
</project>
'@ | Set-Content -Encoding Ascii .\signature-lab-1.0.0.pom
```

Kiểm tra bộ file đã tạo:

```powershell
Get-ChildItem -File | Select-Object Name, Length
jar --list --file .\signature-lab-1.0.0.jar
jar --list --file .\signature-lab-1.0.0-sources.jar
jar --list --file .\signature-lab-1.0.0-javadoc.jar
```

Nếu thiếu JAR hoặc POM, dừng ở đây và sửa bước đóng gói trước khi ký. Chữ ký chỉ xác nhận đúng byte của file được ký; nó không sửa được artifact đóng gói sai.

## 4. Tạo khóa OpenPGP riêng cho bài lab

Không dùng khóa production hoặc khóa cá nhân đang được dùng để ký release thật. Tạo một GnuPG home riêng để bài tập không làm thay đổi keyring mặc định:

```powershell
$gpgHome = (New-Item -ItemType Directory -Force .\gpg-home).FullName
gpg --homedir "$gpgHome" --quick-generate-key "Maven Central Training <training@example.invalid>" rsa3072 sign 1y
```

GPG sẽ mở hộp thoại hoặc yêu cầu nhập passphrase. Đặt passphrase riêng cho khóa thử nghiệm và ghi nhớ trong suốt bài lab. Không truyền passphrase qua tham số dòng lệnh.

Liệt kê khóa bí mật và fingerprint:

```powershell
gpg --homedir "$gpgHome" --list-secret-keys --keyid-format LONG
gpg --homedir "$gpgHome" --fingerprint "Maven Central Training"
```

Ghi lại fingerprint đầy đủ (thường là chuỗi hex dài 40 ký tự) và đặt vào biến:

```powershell
$fingerprint = 'PASTE_FULL_FINGERPRINT_HERE'
```

Thay nội dung mẫu bằng fingerprint vừa lấy được. Dùng fingerprint đầy đủ để chọn khóa ký, tránh chọn nhầm khi keyring có nhiều khóa cùng tên hoặc cùng email. Key ID ngắn chỉ hữu ích để hiển thị; không nên dùng nó làm căn cứ xác thực danh tính.

## 5. Ký từng file bằng detached signature

Chữ ký detached được lưu thành file riêng có đuôi .asc. Nó không chứa bản sao thay thế của JAR; khi xác minh, GPG cần cả file chữ ký và file dữ liệu gốc.

Danh sách file phải ký trong bài tập:

```powershell
$artifactFiles = @(
    '.\signature-lab-1.0.0.pom',
    '.\signature-lab-1.0.0.jar',
    '.\signature-lab-1.0.0-sources.jar',
    '.\signature-lab-1.0.0-javadoc.jar'
)
```

Tạo chữ ký ASCII-armored cho từng file:

```powershell
foreach ($file in $artifactFiles) {
    $signature = "${file}.asc"
    gpg --homedir "$gpgHome" --armor --detach-sign --local-user $fingerprint --output $signature $file
    if ($LASTEXITCODE -ne 0) {
        throw "Signing failed: $file"
    }
}
```

GPG yêu cầu passphrase để mở khóa private key. Sau khi ký, thư mục phải có cặp file tương ứng:

| File dữ liệu | File chữ ký |
| --- | --- |
| signature-lab-1.0.0.pom | signature-lab-1.0.0.pom.asc |
| signature-lab-1.0.0.jar | signature-lab-1.0.0.jar.asc |
| signature-lab-1.0.0-sources.jar | signature-lab-1.0.0-sources.jar.asc |
| signature-lab-1.0.0-javadoc.jar | signature-lab-1.0.0-javadoc.jar.asc |

Kiểm tra file đã xuất hiện:

```powershell
Get-ChildItem -File | Where-Object { $_.Name -match '\.(pom|jar)(\.asc)?$' } | Sort-Object Name | Select-Object Name, Length
```

Không sửa JAR/POM sau khi ký. Nếu byte của file thay đổi, chữ ký .asc cũ không còn hợp lệ; phải tạo chữ ký mới sau khi hoàn tất việc sửa.

## 6. Xác minh chữ ký trong keyring của người ký

Xác minh JAR và chữ ký tương ứng:

```powershell
gpg --homedir "$gpgHome" --verify .\signature-lab-1.0.0.jar.asc .\signature-lab-1.0.0.jar
```

Lặp lại với POM, sources JAR và Javadoc JAR:

```powershell
foreach ($file in $artifactFiles) {
    $signature = "${file}.asc"
    if (-not (Test-Path -LiteralPath $signature)) {
        throw "Missing signature: $signature"
    }
    gpg --homedir "$gpgHome" --verify $signature $file
    if ($LASTEXITCODE -ne 0) {
        throw "Signature verification failed: $file"
    }
}
```

Kết quả mong đợi có dòng Good signature cho từng file. Lệnh xác minh phải nhận rõ cả đường dẫn chữ ký và đường dẫn dữ liệu; không dựa vào cách GPG tự đoán tên file.

## 7. Xác minh bằng public key trên keyring độc lập

Người tiêu thụ artifact chỉ cần public key để xác minh; họ không được nhận private key hoặc passphrase.

Xuất public key từ keyring của người ký:

```powershell
gpg --homedir "$gpgHome" --armor --export $fingerprint --output .\training-public-key.asc
```

Tạo keyring mới chỉ dành cho người xác minh và import public key:

```powershell
$verifyHome = (New-Item -ItemType Directory -Force .\verify-home).FullName
gpg --homedir "$verifyHome" --import .\training-public-key.asc
gpg --homedir "$verifyHome" --fingerprint
```

So sánh fingerprint được import với fingerprint đã ghi ở bước tạo khóa. Sau đó xác minh file bằng keyring mới:

```powershell
gpg --homedir "$verifyHome" --verify .\signature-lab-1.0.0.jar.asc .\signature-lab-1.0.0.jar
```

Kết quả Good signature cho biết chữ ký hợp lệ đối với đúng byte của JAR và public key đã import. GPG có thể hiển thị cảnh báo key chưa được chứng nhận hoặc trust là unknown. Điều này không đồng nghĩa chữ ký sai; nó có nghĩa keyring mới chưa có cơ sở để khẳng định UID/email thuộc về người hoặc tổ chức nào.

Để xác thực danh tính, so sánh fingerprint đầy đủ qua một kênh độc lập đáng tin cậy, ví dụ website chính thức hoặc tài liệu phát hành của dự án. Không tin một khóa chỉ vì UID của nó hiển thị đúng tên/email mong đợi.

Trong bài lab, không gửi public key thử nghiệm lên keyserver vì UID dùng địa chỉ example.invalid. Với khóa phát hành thật, cần phân phối public key để consumer tra cứu; Sonatype hiện liệt kê keyserver.ubuntu.com, keys.openpgp.org và pgp.mit.edu. Công bố fingerprint qua kênh chính thức của dự án để consumer có thể đối chiếu trước khi tin khóa.

## 8. Thử sửa file để quan sát chữ ký thất bại

Không thay đổi JAR gốc. Tạo một bản sao và thêm dữ liệu vào bản sao:

```powershell
Copy-Item .\signature-lab-1.0.0.jar .\signature-lab-1.0.0-tampered.jar
Add-Content -Encoding Ascii -Path .\signature-lab-1.0.0-tampered.jar -Value 'tampered'
```

Dùng chữ ký của JAR gốc để xác minh file đã bị sửa:

```powershell
gpg --homedir "$verifyHome" --verify .\signature-lab-1.0.0.jar.asc .\signature-lab-1.0.0-tampered.jar
if ($LASTEXITCODE -eq 0) {
    throw 'Unexpected result: tampered file passed verification.'
}
else {
    'PASS: GPG rejected the modified file.'
}
```

Kết quả mong đợi là BAD signature hoặc thông báo xác minh thất bại. Đây là kết quả thành công của bài kiểm tra: chỉ cần một byte thay đổi, chữ ký cũ không còn khớp.

Nếu file gốc cũng không xác minh được, kiểm tra bạn có đang dùng đúng cặp .asc và dữ liệu hay không. Một chữ ký của sources.jar không thể dùng để xác minh file binary JAR, dù chúng thuộc cùng một version.

## 9. So sánh checksum với chữ ký OpenPGP

Tính SHA-256 cho JAR:

```powershell
Get-FileHash .\signature-lab-1.0.0.jar -Algorithm SHA256
Get-FileHash .\signature-lab-1.0.0-tampered.jar -Algorithm SHA256
```

Hai hash phải khác nhau vì nội dung file đã thay đổi. Tuy nhiên, checksum và chữ ký giải quyết hai câu hỏi khác nhau:

| Cơ chế | Câu hỏi trả lời | Điều không chứng minh |
| --- | --- | --- |
| SHA-256 checksum | File hiện tại có cùng nội dung với digest tham chiếu không? | Không chứng minh ai tạo file nếu digest được lấy từ cùng nguồn không đáng tin |
| OpenPGP detached signature | File có khớp chữ ký được tạo bằng private key tương ứng với public key này không? | Không tự xác minh danh tính chủ sở hữu key nếu fingerprint chưa được xác thực độc lập |

Một kẻ tấn công có thể thay JAR rồi tính SHA-256 mới. Nếu consumer tải cả JAR và checksum mới từ cùng một nguồn đã bị chiếm quyền, checksum không chứng minh được nguồn gốc. Chữ ký số tạo bằng private key cung cấp bằng chứng mật mã bổ sung; consumer vẫn cần xác thực fingerprint public key.

## 10. Đối chiếu yêu cầu ký của Maven Central

Với release thông thường có POM, binary JAR, sources JAR và Javadoc JAR, mỗi file dữ liệu cần một file chữ ký .asc tương ứng:

- artifact-version.pom và artifact-version.pom.asc
- artifact-version.jar và artifact-version.jar.asc
- artifact-version-sources.jar và artifact-version-sources.jar.asc
- artifact-version-javadoc.jar và artifact-version-javadoc.jar.asc

Central yêu cầu mọi file được deploy phải có chữ ký GPG/PGP. File .asc không cần checksum; checksum file cũng không cần chữ ký .asc. Theo requirements hiện hành, .md5 và .sha1 là checksum bắt buộc; .sha256 và .sha512 được hỗ trợ nhưng không bắt buộc. [Sonatype — Requirements: Sign Files with GPG/PGP](https://central.sonatype.org/publish/requirements/).

Central Publishing Maven Plugin tạo checksum cho các file trong bundle, nhưng không tự tạo mọi prerequisite như sources/Javadoc JAR hoặc chữ ký GPG. Vì vậy, pipeline cần có bước ký artifact trước khi upload bundle. [Sonatype — Publishing with Maven](https://central.sonatype.org/publish/publish-portal-maven/).

## 11. Tích hợp ký tự động với Maven

Đây là phần tích hợp tham khảo cho một project Maven có pom.xml riêng. Bài lab đóng gói thủ công ở các bước trước đã hoàn tất bằng GPG CLI; không cần chạy mvn verify trong thư mục lab để hoàn thành bài tập. Khi làm việc trên workstation, Maven GPG Plugin có thể gọi GnuPG và để gpg-agent/pinentry lấy passphrase. Ví dụ cấu hình plugin:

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
  <configuration>
    <bestPractices>true</bestPractices>
    <homedir>${project.basedir}/gpg-home</homedir>
  </configuration>
</plugin>
```

Goal gpg:sign ký project artifact, POM và các attached artifacts. Mặc định goal gắn với phase verify. Sau khi cấu hình khóa trong GnuPG home, chạy:

```powershell
mvn verify
```

Nếu build ở chế độ tương tác trên workstation, để gpg-agent xử lý passphrase. Ví dụ trên trỏ tới GPG home riêng của bài lab; trong project thật, đặt GPG home ở vùng cá nhân không được commit vào source control. Với batch CI không có pinentry tương tác, Maven GPG Plugin từ 3.2.0 hỗ trợ biến môi trường MAVEN_GPG_PASSPHRASE (hoặc tên biến được cấu hình bằng passphraseEnvName). Cấu hình CI có thể dùng useAgent=false cùng passphraseEnvName, rồi cấp biến qua secret manager:

```xml
<configuration>
  <bestPractices>true</bestPractices>
  <useAgent>false</useAgent>
  <passphraseEnvName>MAVEN_GPG_PASSPHRASE</passphraseEnvName>
</configuration>
```

Chạy batch build trong CI sau khi secret được inject vào environment. Không ghi passphrase vào POM, settings.xml, tham số -Dgpg.passphrase hoặc shell history. bestPractices=true giúp plugin từ chối các cách truyền secret không an toàn. [Apache Maven GPG Plugin — Usage](https://maven.apache.org/plugins/maven-gpg-plugin/usage.html) và [gpg:sign parameters](https://maven.apache.org/plugins/maven-gpg-plugin/sign-mojo.html).

Sau khi chạy mvn verify, tìm các file .asc trong thư mục output được cấu hình bởi plugin (mặc định là target/gpg). Kiểm tra tên file và xác minh ít nhất một artifact bằng GPG CLI. Cấu hình Maven plugin giúp tự động ký; nó không thay thế việc kiểm tra bundle trước publish.

## 12. Tích hợp ký publication với Gradle

Gradle Signing Plugin hỗ trợ OpenPGP và có thể ký toàn bộ Maven publication. Ví dụ Kotlin DSL:

```kotlin
plugins {
    id("java-library")
    id("maven-publish")
    signing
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
```

Cấu hình signatory bằng key ID, private key và passphrase theo tài liệu Gradle; hoặc dùng useGpgCmd() để gọi GnuPG/GPG agent trên máy. Với CI, Gradle hỗ trợ in-memory ASCII-armored key qua ORG_GRADLE_PROJECT_signingKey và ORG_GRADLE_PROJECT_signingPassword, nên secret có thể được cấp từ CI secret store thay vì lưu trong repository.

Chạy task ký publication:

```powershell
.\gradlew signMavenJavaPublication
```

Gradle tạo chữ ký cạnh các artifact của publication và tự gắn signature artifacts vào publication khi publish. Hãy xác minh file .asc đầu ra bằng GPG CLI với public key độc lập trước khi gửi publication lên repository. [Gradle — The Signing Plugin](https://docs.gradle.org/current/userguide/signing_plugin.html).

## 13. Lỗi thường gặp và cách xử lý

| Thông báo hoặc hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| gpg: signing failed: No secret key | Keyring hiện tại không có private key hoặc chọn sai fingerprint | Kiểm tra homedir, list-secret-keys và fingerprint |
| Passphrase sai hoặc pinentry không hoạt động | Passphrase không đúng hoặc pinentry không hoạt động | Thử ký thủ công trong terminal tương tác; kiểm tra gpg-agent |
| gpg: Can't check signature: No public key | Keyring xác minh chưa import public key | Import file public key rồi chạy lại gpg --verify |
| BAD signature | File bị thay đổi sau khi ký hoặc dùng nhầm chữ ký | So sánh tên file, checksum và ký lại sau khi hoàn tất sửa đổi |
| Good signature nhưng trust là unknown | Keyring chưa xác thực UID/fingerprint | So fingerprint với nguồn độc lập đáng tin cậy |
| Không có file .asc trong bundle | Chưa chạy goal sign hoặc artifact chưa được attach | Kiểm tra Maven phase verify, Gradle publication và file list |
| Chỉ JAR chính có chữ ký | POM, sources hoặc Javadoc chưa được ký | Ký từng file được deploy; kiểm tra bộ .asc trước upload |
| Chữ ký không khớp sau khi build lại | Artifact được rebuild hoặc chỉnh sửa sau bước ký | Tạo bundle cuối cùng trước, ký sau cùng |
| Maven batch không bật pinentry | GPG agent chưa có passphrase trong cache | Prime gpg-agent trên workstation hoặc cấp passphrase qua env trong CI |
| Nhiều khóa cùng nằm trong keyring | GPG chọn default key khác dự kiến | Chọn bằng fingerprint đầy đủ hoặc cấu hình key name rõ ràng |

## 14. Bài tập mở rộng và tiêu chí hoàn thành

Thực hiện các nhiệm vụ sau:

- [ ] Tạo được JAR, sources JAR, Javadoc JAR và POM mẫu.
- [ ] Tạo khóa OpenPGP trong gpg-home riêng.
- [ ] Ghi lại fingerprint đầy đủ và chọn đúng khóa ký.
- [ ] Có đủ bốn file .asc tương ứng với bốn file dữ liệu.
- [ ] Xác minh cả bốn chữ ký trong keyring của người ký.
- [ ] Xuất public key, import vào verify-home mới và xác minh lại JAR.
- [ ] Sửa bản sao JAR và nhận được kết quả BAD signature.
- [ ] Tính SHA-256 cho file gốc và file đã sửa, giải thích vì sao checksum không xác thực danh tính.
- [ ] Chỉ ra file nào cần chữ ký và file nào không cần chữ ký trong một Maven Central bundle.
- [ ] Giải thích vì sao không được đưa private key hoặc passphrase vào source control.

Câu hỏi tự kiểm tra:

1. Vì sao chữ ký detached được lưu cạnh file dữ liệu thay vì thay thế file dữ liệu?
2. Nếu POM được sửa sau khi ký, file .pom.asc cũ còn hợp lệ không?
3. Good signature có đủ chứng minh key thuộc dự án phát hành không? Vì sao?
4. Vì sao .sha256 không thể thay thế .asc?
5. Nếu sources JAR và Javadoc JAR được deploy, chúng có cần chữ ký riêng không?
6. Khi CI build ở chế độ non-interactive, nên cấp passphrase bằng cách nào?
7. Nếu chỉ upload JAR và chữ ký của JAR, bundle đã đáp ứng toàn bộ yêu cầu ký của Central chưa?

**Điều kiện hoàn thành:** xác minh thành công các chữ ký bằng keyring chỉ chứa public key; bản JAR đã sửa bị từ chối; người học giải thích được khác biệt giữa checksum, chữ ký và xác thực fingerprint. Không cần upload bất kỳ file nào lên Central để hoàn thành bài lab.

## 15. Tài liệu tham khảo chính thức

- [Sonatype — Working with PGP Signatures](https://central.sonatype.org/publish/requirements/gpg/): tạo khóa, ký file, xác minh và phân phối public key.
- [Sonatype — Requirements](https://central.sonatype.org/publish/requirements/): file checksum, chữ ký cho từng file và yêu cầu POM.
- [Apache Maven GPG Plugin — Usage](https://maven.apache.org/plugins/maven-gpg-plugin/usage.html): ký project artifact và attached artifacts trong Maven lifecycle.
- [Apache Maven GPG Plugin — gpg:sign](https://maven.apache.org/plugins/maven-gpg-plugin/sign-mojo.html): bestPractices, passphraseEnvName, key selection và GPG agent.
- [Gradle — The Signing Plugin](https://docs.gradle.org/current/userguide/signing_plugin.html): OpenPGP keys, ký Maven publication và in-memory keys.
- [GNU Privacy Guard — Operational GPG Commands](https://www.gnupg.org/documentation/manuals/gnupg/Operational-GPG-Commands.html): detach-sign và verify.

Một chữ ký có giá trị khi nó được tạo sau khi artifact đã hoàn tất và được xác minh bằng public key có fingerprint được tin cậy. Trong quy trình phát hành thật, hãy giữ private key ở nơi kiểm soát, phân phối public key qua kênh công khai đáng tin cậy và kiểm tra chữ ký của mọi file trước khi gửi bundle lên Central Publisher Portal.

