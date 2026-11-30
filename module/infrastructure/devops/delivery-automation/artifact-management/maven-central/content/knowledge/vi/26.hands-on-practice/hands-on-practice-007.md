# Bài tập bundle: kiểm tra layout, tọa độ và bộ tệp trước khi tải lên

## 1. Mục tiêu thực hành

Trong bài lab này, bạn sẽ tạo một release candidate cho thư viện JVM `bundle-lab:1.0.0`, để Central Publishing Maven Plugin tạo bundle ZIP ở máy local, rồi kiểm tra cấu trúc, tọa độ Maven (GAV), classifier, POM, chữ ký và checksum trước khi upload.

Mục tiêu là chứng minh bundle đã sẵn sàng theo Maven Repository Layout. Lab dùng namespace minh họa `org.example.training` và bật `skipUpload=true`, vì vậy không cần Central User Token, không tạo deployment trên Portal và không phát hành artifact thật. Khi áp dụng vào dự án, thay namespace minh họa bằng groupId thuộc namespace đã xác minh và thực hiện bước phê duyệt riêng.

Sau bài lab, bạn có thể:

- Tạo một bundle release bằng Maven với các artifact cần thiết.
- Giải thích quan hệ giữa GAV và đường dẫn thư mục trong bundle.
- Kiểm tra tên file, classifier và thành phần cho từng GAV.
- Xác minh POM khớp tọa độ trên đường dẫn.
- Kiểm tra chữ ký OpenPGP và checksum của payload.
- Phát hiện file thừa, file thiếu, thư mục gốc ZIP sai và metadata Maven không mong muốn.
- Đưa ra quyết định pass/fail trước khi upload.

**Thời lượng tham khảo:** 60–90 phút, tùy việc chuẩn bị JDK, Maven và GnuPG.

## 2. Phạm vi và điều kiện đầu vào

Lab này chỉ tạo và kiểm tra bundle local. Không upload lên Central Publisher Portal. Dùng một signing key dành riêng cho thực hành; không dùng private key publisher thật nếu không cần thiết.

| Thành phần | Yêu cầu |
| --- | --- |
| JDK | JDK 17 hoặc phiên bản tương thích với project |
| Maven | Maven 3.9+ và Maven Wrapper nếu project có |
| GnuPG | GnuPG CLI và một secret key có thể ký |
| Project | Một Maven JAR project có source Java và POM metadata |
| Plugin | Source Plugin, Javadoc Plugin, GPG Plugin và Central Publishing Maven Plugin |
| Kết nối | Truy cập repository để tải plugin/dependency khi build |

Kiểm tra công cụ:

```bash
java -version
mvn -version
gpg --version
```

Nếu chưa có khóa GPG cho lab, tạo một khóa local. Ví dụ sau tạo một khóa ký RSA 3072 bit có thời hạn một năm; GnuPG sẽ hỏi thông tin khóa và passphrase:

```bash
gpg --quick-generate-key "Bundle Lab Local <bundle-lab@example.invalid>" rsa3072 sign 1y
gpg --list-secret-keys --keyid-format LONG
```

Chỉ dùng khóa này để kiểm tra bundle local. Khi phát hành thật, dùng khóa publisher đã công bố và xác minh fingerprint theo quy trình của tổ chức.

## 3. Tạo project thực hành

Tạo thư mục `bundle-lab` với cấu trúc:

```text
bundle-lab/
├── pom.xml
└── src/
    └── main/
        └── java/
            └── org/
                └── example/
                    └── training/
                        └── BundleLab.java
```

### 3.1. Tạo lớp Java

Tạo file `src/main/java/org/example/training/BundleLab.java`:

```java
package org.example.training;

/**
 * Small library used to practise Maven Central bundle inspection.
 */
public final class BundleLab {

    private BundleLab() {
    }

    /**
     * Returns a greeting for the supplied name.
     *
     * @param name recipient name
     * @return greeting text
     */
    public static String greet(String name) {
        return "Hello, " + name;
    }
}
```

Javadoc comments giúp task tạo Javadoc có nội dung API để đóng gói. Đây là project minh họa; có thể thêm unit test nếu muốn kiểm tra behavior của thư viện.

### 3.2. Tạo POM

Tạo `pom.xml` với GAV cố định, metadata và các plugin cần thiết:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>org.example.training</groupId>
    <artifactId>bundle-lab</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <name>Bundle Lab</name>
    <description>Local practice project for inspecting a Maven Central publishing bundle.</description>
    <url>https://example.org/bundle-lab</url>

    <licenses>
        <license>
            <name>Apache License, Version 2.0</name>
            <url>https://www.apache.org/licenses/LICENSE-2.0.txt</url>
        </license>
    </licenses>
    <developers>
        <developer>
            <name>Bundle Lab Training Team</name>
            <email>bundle-lab@example.invalid</email>
        </developer>
    </developers>
    <scm>
        <connection>scm:git:https://example.org/training/bundle-lab.git</connection>
        <developerConnection>scm:git:ssh://git@example.org/training/bundle-lab.git</developerConnection>
        <url>https://example.org/training/bundle-lab</url>
    </scm>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
    </properties>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-source-plugin</artifactId>
                <version>3.4.0</version>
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
                <version>3.12.0</version>
                <executions>
                    <execution>
                        <id>attach-javadocs</id>
                        <goals>
                            <goal>jar</goal>
                        </goals>
                    </execution>
                </executions>
            </plugin>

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
                        <configuration>
                            <bestPractices>true</bestPractices>
                        </configuration>
                    </execution>
                </executions>
            </plugin>

            <plugin>
                <groupId>org.sonatype.central</groupId>
                <artifactId>central-publishing-maven-plugin</artifactId>
                <version>0.12.0</version>
                <extensions>true</extensions>
                <configuration>
                    <publishingServerId>central</publishingServerId>
                    <autoPublish>false</autoPublish>
                    <skipUpload>true</skipUpload>
                    <deploymentName>bundle-lab-1.0.0-local-check</deploymentName>
                </configuration>
            </plugin>
        </plugins>
    </build>
</project>
```

**Lưu ý:** `org.example.training` và thông tin website/SCM/email là dữ liệu minh họa. Không upload project này. Khi phát hành thật, groupId phải thuộc namespace đã xác minh; POM phải chứa metadata thật của publisher.

`skipUpload=true` yêu cầu Central Publishing Maven Plugin tạo staging và ZIP như bình thường rồi dừng trước khi upload. Với plugin 0.12.0, bundle mặc định được ghi tại `target/central-publishing/central-bundle.zip`. Cấu hình này giúp thực hành kiểm tra đúng file mà plugin chuẩn bị nhưng không cần Central token.

## 4. Build và tạo bundle local

Từ thư mục chứa `pom.xml`, chạy:

```bash
mvn --batch-mode clean deploy
```

Lệnh đi qua lifecycle Maven:

1. `compile`: biên dịch lớp Java.
2. `package`: tạo JAR chính, sources JAR và Javadoc JAR.
3. `verify`: GPG Plugin ký POM và các artifact đã attach.
4. `deploy`: Central Publishing Maven Plugin stage file, tạo checksum và bundle ZIP; `skipUpload=true` ngăn gửi bundle lên Portal.

Nếu GnuPG hỏi passphrase, nhập passphrase của khóa local. Trong CI, cấp secret qua cơ chế an toàn được plugin hỗ trợ; không ghi passphrase vào POM hoặc command line.

Kết quả mong đợi:

```text
target/
├── bundle-lab-1.0.0.jar
├── bundle-lab-1.0.0-sources.jar
├── bundle-lab-1.0.0-javadoc.jar
├── central-staging/
│   └── org/example/training/bundle-lab/1.0.0/
└── central-publishing/
    └── central-bundle.zip
```

Plugin có thể tạo thêm file trung gian hoặc sidecar checksum tùy cấu hình và phiên bản. Không kết luận bundle đạt chỉ từ việc Maven in `BUILD SUCCESS`; cần mở ZIP và kiểm tra nội dung.

Nếu build thất bại:

- Lỗi compile: kiểm tra JDK và `maven.compiler.release`.
- Lỗi Javadoc: chạy `mvn javadoc:jar` để cô lập lỗi source/doclint/classpath.
- Lỗi GPG: kiểm tra `gpg --list-secret-keys`, agent và fingerprint của khóa.
- Không có bundle: kiểm tra Central plugin version, extension và log ở phase deploy.

## 5. Hiểu GAV chuyển thành Maven Repository Layout

Với:

| Thuộc tính | Giá trị |
| --- | --- |
| `groupId` | `org.example.training` |
| `artifactId` | `bundle-lab` |
| `version` | `1.0.0` |

GroupId được chuyển thành các thư mục theo từng dấu chấm:

```text
org.example.training
        ↓
org/example/training
```

Đường dẫn phiên bản phải là:

```text
org/example/training/bundle-lab/1.0.0/
```

Không dùng một thư mục tùy ý như `org.example.training` hoặc `bundle-lab-1.0.0` để thay cho các cấp path này. `artifactId` và `version` cũng phải khớp với basename của file.

### 5.1. Danh sách file mong đợi

Các payload chính:

| Loại | File |
| --- | --- |
| POM | `bundle-lab-1.0.0.pom` |
| JAR chính | `bundle-lab-1.0.0.jar` |
| Sources | `bundle-lab-1.0.0-sources.jar` |
| Javadoc | `bundle-lab-1.0.0-javadoc.jar` |

Chữ ký detached tương ứng:

```text
bundle-lab-1.0.0.pom.asc
bundle-lab-1.0.0.jar.asc
bundle-lab-1.0.0-sources.jar.asc
bundle-lab-1.0.0-javadoc.jar.asc
```

Checksum bắt buộc cho mỗi payload:

```text
bundle-lab-1.0.0.pom.md5
bundle-lab-1.0.0.pom.sha1
bundle-lab-1.0.0.jar.md5
bundle-lab-1.0.0.jar.sha1
bundle-lab-1.0.0-sources.jar.md5
bundle-lab-1.0.0-sources.jar.sha1
bundle-lab-1.0.0-javadoc.jar.md5
bundle-lab-1.0.0-javadoc.jar.sha1
```

`.sha256` và `.sha512` được hỗ trợ nhưng không bắt buộc. Không nhầm checksum với chữ ký: checksum xác nhận digest; `.asc` xác minh chữ ký OpenPGP của payload.

## 6. Giải nén và kiểm tra cấu trúc ZIP

### 6.1. Giải nén bundle

Trên Windows PowerShell:

```powershell
$bundle = "target/central-publishing/central-bundle.zip"
$inspect = "target/bundle-inspect"

if (Test-Path $inspect) {
    Remove-Item -LiteralPath $inspect -Recurse -Force
}

Expand-Archive -LiteralPath $bundle -DestinationPath $inspect
Get-ChildItem -LiteralPath $inspect -Recurse -File |
    Select-Object -ExpandProperty FullName
```

Trên Linux/macOS:

```bash
rm -rf target/bundle-inspect
mkdir -p target/bundle-inspect
unzip -q target/central-publishing/central-bundle.zip -d target/bundle-inspect
find target/bundle-inspect -type f | sort
```

### 6.2. Kiểm tra ZIP root

Sau khi giải nén, đường dẫn tương đối phải bắt đầu từ `org/example/training/...`. Không được có một thư mục wrapper thừa như:

```text
central-staging/org/example/training/bundle-lab/1.0.0/...
bundle-lab/central-staging/org/example/training/bundle-lab/1.0.0/...
```

Bundle upload thủ công phải giải nén trực tiếp ra Maven Repository Layout. Một thư mục staging lồng bên ngoài khiến Portal không tìm được POM tại vị trí mong đợi.

### 6.3. Kiểm tra thư mục GAV

Trên PowerShell:

```powershell
$versionDir = Join-Path $inspect "org\example\training\bundle-lab\1.0.0"
if (-not (Test-Path -LiteralPath $versionDir)) {
    throw "Missing Maven layout for org.example.training:bundle-lab:1.0.0"
}

Get-ChildItem -LiteralPath $versionDir -File |
    Select-Object -ExpandProperty Name |
    Sort-Object
```

Nếu thư mục không tồn tại, kiểm tra groupId, artifactId, version, staging root và cấu hình exclude. Không sửa tên thư mục bằng tay để che một GAV sai trong POM.

## 7. Đối chiếu POM với GAV và đường dẫn

POM nằm trong thư mục `org/example/training/bundle-lab/1.0.0/` phải khai báo đúng:

```xml
<groupId>org.example.training</groupId>
<artifactId>bundle-lab</artifactId>
<version>1.0.0</version>
```

Kiểm tra bằng PowerShell:

```powershell
$pomPath = Join-Path $versionDir "bundle-lab-1.0.0.pom"
[xml]$pom = Get-Content -LiteralPath $pomPath -Raw
$ns = New-Object System.Xml.XmlNamespaceManager($pom.NameTable)
$ns.AddNamespace("m", "http://maven.apache.org/POM/4.0.0")

$groupId = $pom.SelectSingleNode("/m:project/m:groupId", $ns).InnerText
$artifactId = $pom.SelectSingleNode("/m:project/m:artifactId", $ns).InnerText
$version = $pom.SelectSingleNode("/m:project/m:version", $ns).InnerText

if ($groupId -ne "org.example.training") { throw "groupId mismatch: $groupId" }
if ($artifactId -ne "bundle-lab") { throw "artifactId mismatch: $artifactId" }
if ($version -ne "1.0.0") { throw "version mismatch: $version" }
if ($version.EndsWith("-SNAPSHOT")) { throw "Snapshot version is not a release" }

"GAV PASS: {0}:{1}:{2}" -f $groupId, $artifactId, $version
```

Nếu POM kế thừa `groupId` hoặc `version` từ parent, XPath cần đọc giá trị effective từ Maven thay vì chỉ nhìn node trực tiếp. Trong lab này, ba tọa độ được khai báo trực tiếp để dễ kiểm tra.

Đối với release thật, groupId phải thuộc namespace đã xác minh trên Central Portal. `org.example.training` chỉ là tọa độ minh họa, không phải quyền publish được cấp.

## 8. Kiểm tra bộ file và classifier

Chạy kiểm tra tên file bắt buộc trên PowerShell:

```powershell
$required = @(
    "bundle-lab-1.0.0.pom",
    "bundle-lab-1.0.0.jar",
    "bundle-lab-1.0.0-sources.jar",
    "bundle-lab-1.0.0-javadoc.jar"
)

foreach ($name in $required) {
    $path = Join-Path $versionDir $name
    if (-not (Test-Path -LiteralPath $path -PathType Leaf)) {
        throw "Missing payload: $name"
    }
}

"Required payloads: PASS"
```

Kiểm tra classifier:

- `bundle-lab-1.0.0.jar` là artifact chính, không có classifier.
- `bundle-lab-1.0.0-sources.jar` có classifier `sources`.
- `bundle-lab-1.0.0-javadoc.jar` có classifier `javadoc`.

Các tên như `bundle-lab-1.0.0-test-sources.jar` hoặc `bundle-lab-1.0.0-tests.jar` không thay thế source/Javadoc JAR của main component.

Mở nội dung JAR:

```bash
jar tf target/bundle-lab-1.0.0.jar
jar tf target/bundle-lab-1.0.0-sources.jar
jar tf target/bundle-lab-1.0.0-javadoc.jar
```

Kết quả cần thể hiện:

- JAR chính có `org/example/training/BundleLab.class`.
- Sources JAR có `org/example/training/BundleLab.java`.
- Javadoc JAR có trang API cho `org.example.training.BundleLab` và resource HTML liên quan.

File có đúng tên nhưng rỗng hoặc chứa sai nội dung vẫn là bundle lỗi.

## 9. Xác minh chữ ký và checksum

### 9.1. Xác minh chữ ký OpenPGP

Từ thư mục project hoặc dùng đường dẫn đầy đủ:

```bash
gpg --verify target/bundle-inspect/org/example/training/bundle-lab/1.0.0/bundle-lab-1.0.0.pom.asc target/bundle-inspect/org/example/training/bundle-lab/1.0.0/bundle-lab-1.0.0.pom
gpg --verify target/bundle-inspect/org/example/training/bundle-lab/1.0.0/bundle-lab-1.0.0.jar.asc target/bundle-inspect/org/example/training/bundle-lab/1.0.0/bundle-lab-1.0.0.jar
gpg --verify target/bundle-inspect/org/example/training/bundle-lab/1.0.0/bundle-lab-1.0.0-sources.jar.asc target/bundle-inspect/org/example/training/bundle-lab/1.0.0/bundle-lab-1.0.0-sources.jar
gpg --verify target/bundle-inspect/org/example/training/bundle-lab/1.0.0/bundle-lab-1.0.0-javadoc.jar.asc target/bundle-inspect/org/example/training/bundle-lab/1.0.0/bundle-lab-1.0.0-javadoc.jar
```

Mỗi lệnh phải báo chữ ký hợp lệ. Đối chiếu fingerprint của public key với khóa đã dùng để ký. Chữ ký hợp lệ bằng khóa lab chỉ chứng minh bundle nhất quán với khóa lab; nó không chứng minh danh tính publisher thật.

### 9.2. Kiểm tra checksum

Với mỗi payload, cần có `.md5` và `.sha1` hợp lệ. Ví dụ PowerShell kiểm tra SHA-1:

```powershell
$payloadNames = @(
    "bundle-lab-1.0.0.pom",
    "bundle-lab-1.0.0.jar",
    "bundle-lab-1.0.0-sources.jar",
    "bundle-lab-1.0.0-javadoc.jar"
)

foreach ($name in $payloadNames) {
    $payload = Join-Path $versionDir $name
    foreach ($algorithm in @("MD5", "SHA1")) {
        $sidecar = Join-Path $versionDir ($name + "." + $algorithm.ToLowerInvariant())
        if (-not (Test-Path -LiteralPath $sidecar -PathType Leaf)) {
            throw "Missing checksum: $sidecar"
        }

        $expected = ((Get-Content -LiteralPath $sidecar -Raw).Trim() -split "\s+")[0].ToLowerInvariant()
        $actual = (Get-FileHash -LiteralPath $payload -Algorithm $algorithm).Hash.ToLowerInvariant()
        if ($expected -ne $actual) {
            throw "$algorithm mismatch for $name"
        }
    }
}

"MD5 and SHA-1 checksums: PASS"
```

Nếu cấu hình plugin tạo thêm `.sha256` hoặc `.sha512`, có thể thêm các thuật toán tương ứng vào danh sách để xác minh.

Chữ ký `.asc` không cần checksum để đáp ứng yêu cầu Central; checksum sidecar không cần chữ ký `.asc`. Một số cấu hình có thể tạo thêm checksum cho file chữ ký; đây là file bổ sung, không phải điều kiện thay thế chữ ký cho payload.

## 10. Kiểm tra file thừa và metadata không mong muốn

Liệt kê toàn bộ file trong version directory:

```powershell
Get-ChildItem -LiteralPath $versionDir -File |
    Select-Object -ExpandProperty Name |
    Sort-Object
```

Kiểm tra các dấu hiệu:

- File `maven-metadata.xml` hoặc `maven-metadata-local.xml` không thuộc release payload của GAV đang kiểm tra.
- File `_remote.repositories`, `.lastUpdated` hoặc metadata cục bộ của Maven lọt vào staging.
- File build log, temporary file, file source không liên quan hoặc archive trùng lặp.
- Classifier bị lặp với nội dung giống nhau.
- POM hoặc file có version khác với version directory.
- Một module trong multi-module build bị exclude ngoài ý muốn.

Central Publishing Maven Plugin 0.12.0 có xử lý một số metadata cục bộ được Maven tạo trong staging trước khi bundle. Dù vậy, vẫn cần kiểm tra ZIP cuối cùng; không dựa vào giả định rằng mọi build tool hoặc plugin đều dọn đúng file trung gian.

Không xóa file chỉ vì tên lạ nếu chưa biết nó có phải artifact được project chủ đích publish hay không. Đối chiếu file list với publication và cấu hình plugin trước khi loại bỏ.

## 11. Kiểm tra ZIP và giới hạn upload

Central Publisher Portal nhận archive theo Maven Repository Layout. Một archive có thể chứa nhiều component/GAV, nhưng một publishing request chỉ upload một ZIP. Kích thước archive tối đa là 1 GB. Archive phải giải nén được bằng công cụ phổ biến và không có thư mục wrapper thừa.

Trên PowerShell, xem dung lượng:

```powershell
$bundle = Get-Item -LiteralPath "target/central-publishing/central-bundle.zip"
"Bundle size (bytes): $($bundle.Length)"
if ($bundle.Length -ge 1GB) {
    throw "Bundle must be smaller than 1 GB"
}
```

Trên Linux/macOS:

```bash
ls -lh target/central-publishing/central-bundle.zip
unzip -t target/central-publishing/central-bundle.zip
```

Nếu ZIP không mở được, có kích thước vượt giới hạn hoặc cấu trúc sai, sửa bundle local rồi tạo deployment mới. Không thử upload nhiều lần một archive đã biết là sai.

## 12. Bài tập lỗi có chủ đích

Sau khi hoàn tất bundle hợp lệ, tạo bản sao của thư mục `target/bundle-inspect` để thử các lỗi. Không sửa bản bundle gốc.

| Thử nghiệm | Thay đổi | Kết quả mong đợi |
| --- | --- | --- |
| Sai GAV path | Đổi thư mục `org/example/training` thành `org/example/train` | POM và directory không còn khớp namespace |
| Sai artifactId trong POM | Đổi `bundle-lab` thành `bundle-lab-core` | GAV check thất bại |
| Sai version | Đổi POM thành `1.0.1` nhưng giữ directory `1.0.0` | GAV/version mismatch |
| Snapshot release | Đổi POM version thành `1.0.0-SNAPSHOT` | Release candidate không hợp lệ |
| Thiếu sources | Xóa `*-sources.jar` | Required payload check thất bại |
| Sai classifier | Đổi tên sources thành `*-test-sources.jar` | Main sources classifier bị thiếu |
| Thiếu signature | Xóa `*-javadoc.jar.asc` | Signature check thất bại |
| Payload bị sửa | Thêm byte vào JAR sau khi ký | GPG verify và checksum verify thất bại |
| Sai checksum | Thay nội dung `.sha1` | Checksum verification thất bại |
| ZIP có wrapper folder | Đóng gói thêm thư mục `bundle-lab/` ở root | Layout check thất bại |
| File thừa | Thêm log hoặc file `_remote.repositories` | Bundle audit yêu cầu review/remove |

Ghi lại lỗi nào được phát hiện bằng kiểm tra tự động và lỗi nào cần reviewer đọc nội dung. Một quy trình tốt không chỉ kiểm tra file tồn tại mà còn kiểm tra tọa độ, nội dung và tính toàn vẹn.

## 13. Tiêu chí nghiệm thu

Bundle được xem là đạt bài lab khi tất cả điều kiện sau đúng:

- [ ] ZIP tạo được bằng Central Publishing Maven Plugin với `skipUpload=true`.
- [ ] ZIP giải nén thành công và root là Maven Repository Layout.
- [ ] Đường dẫn `groupId/artifactId/version` khớp GAV trong POM.
- [ ] Version là release version, không kết thúc bằng `-SNAPSHOT`.
- [ ] Có POM, JAR chính, sources JAR và Javadoc JAR.
- [ ] Classifier `sources` và `javadoc` đúng tên.
- [ ] Nội dung ba JAR đúng loại artifact.
- [ ] POM, JAR chính, sources và Javadoc có chữ ký `.asc` hợp lệ.
- [ ] Mỗi payload có `.md5` và `.sha1` khớp nội dung.
- [ ] Không có metadata Maven cục bộ hoặc file tạm không mong muốn.
- [ ] Bundle nhỏ hơn 1 GB và không có thư mục wrapper thừa.
- [ ] `skipUpload=true` vẫn bật; chưa có deployment được gửi lên Portal.

Nếu bất kỳ điều kiện bắt buộc nào fail, sửa project/build, chạy lại từ `clean` và kiểm tra bundle mới. Không sửa trực tiếp ZIP cũ rồi coi đó là kết quả của build có thể tái lập.

## 14. Chuẩn bị cho lần upload thật

Sau khi lab pass, để chuyển sang release thật:

1. Thay GAV minh họa bằng groupId thuộc namespace đã xác minh và version release chính thức.
2. Thay POM metadata minh họa bằng website, SCM, license và developer contact thật.
3. Dùng signing key của publisher; xác minh fingerprint và quyền kiểm soát private key.
4. Xác nhận bundle được tạo từ tag/commit đã review và đúng artifact đã test.
5. Lưu ZIP, digest, file manifest và build log làm release record.
6. Chỉ sau khi được phê duyệt mới thay `skipUpload=true` bằng quy trình upload phù hợp và cấp Central User Token từ secret store.
7. Theo dõi deployment tới `VALIDATED`; với `USER_MANAGED`, publish sau khi reviewer kiểm tra.
8. Sau publish, xác minh GAV và tải artifact công khai để kiểm tra checksum/chữ ký.

Maven Central không cho phép thay thế hoặc xóa nội dung của release đã publish như file thông thường. Nếu bundle phát hành sai, tạo version mới sau khi sửa và kiểm tra lại.

## 15. Câu hỏi tự kiểm tra

1. Vì sao groupId `org.example.training` trở thành path `org/example/training`?
2. Nếu POM ghi version `1.0.1` nhưng thư mục là `1.0.0`, điều gì sai?
3. Vì sao `*-test-sources.jar` không thay thế `*-sources.jar`?
4. `skipUpload=true` của Central Publishing Maven Plugin giúp ích gì cho lab?
5. Vì sao ZIP phải giải nén trực tiếp ra thư mục groupId mà không có wrapper folder?
6. Checksum và chữ ký `.asc` xác minh hai điều gì khác nhau?
7. Nếu GPG verify pass nhưng SHA-1 fail, cần điều tra gì?
8. Vì sao phải kiểm tra file list sau khi plugin đã tạo ZIP?
9. Những file Maven metadata cục bộ nào cần được nhận diện trước upload?
10. Vì sao namespace minh họa trong lab không được dùng để upload thật?
11. Nếu một multi-module ZIP chứa ba GAV, mỗi component cần được kiểm tra như thế nào?
12. Nếu bundle pass nhưng chưa được reviewer phê duyệt, bước tiếp theo là gì?

**Gợi ý trả lời:** (1) Maven Repository Layout chuyển từng dấu chấm trong groupId thành một cấp thư mục. (2) Tọa độ trong POM không khớp path; consumer có thể resolve sai hoặc validation từ chối. (3) Classifier `test-sources` mô tả test code, không phải source của main artifact. (4) Plugin tạo staging/ZIP nhưng dừng trước upload, không cần token. (5) Portal mong đợi Maven Repository Layout ngay tại archive root. (6) Checksum xác nhận digest; chữ ký xác nhận payload được ký bằng khóa tương ứng. (7) File có thể thay đổi sau khi ký, sidecar sai hoặc kiểm tra nhầm file; đối chiếu cả digest và signature trên cùng payload. (8) File có trong `target/` chưa chắc đã được attach/stage; ZIP mới là thứ sẽ upload. (9) `maven-metadata.xml`, `maven-metadata-local.xml`, `_remote.repositories`, `.lastUpdated`. (10) Namespace phải được xác minh và thuộc quyền publisher. (11) Kiểm tra từng path/GAV, POM, payload, signatures và checksums độc lập. (12) Giữ bundle local, chờ phê duyệt; chưa upload/publish.

## 16. Tài liệu tham khảo chính thức

- [Sonatype Central — Publishing by Uploading a Bundle](https://central.sonatype.org/publish/publish-portal-upload/): Maven Repository Layout, archive format, giới hạn dung lượng và upload bundle.
- [Sonatype Central — Publishing Requirements](https://central.sonatype.org/publish/requirements/): GAV, POM metadata, sources/Javadoc, signatures và checksums.
- [Sonatype Central — Publishing by Using the Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/): cấu hình Central Publishing Maven Plugin, `skipUpload`, staging và output bundle.
- [Sonatype Central — Publisher API](https://central.sonatype.org/publish/publish-portal-api/): upload bundle, deployment ID và truy vấn trạng thái.
- [Sonatype Central — Immutability of Published Components](https://central.sonatype.org/publish/requirements/immutability/): release đã publish không thể bị thay thế hoặc xóa.

Hoàn tất bài lab khi ZIP local có đúng Maven Repository Layout, mọi GAV và classifier khớp, POM có metadata phù hợp, payload có chữ ký/checksum hợp lệ và không có file staging ngoài ý muốn. Khi đó reviewer có thể kiểm tra một candidate cụ thể trước khi cho phép upload.
