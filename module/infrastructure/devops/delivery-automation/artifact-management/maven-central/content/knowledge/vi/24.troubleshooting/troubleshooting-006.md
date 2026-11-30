# Sửa checksum sai, đường dẫn bundle sai và tọa độ không nhất quán

## 1. Vì sao ba lỗi này thường xuất hiện cùng nhau?

Khi publish thư viện JVM lên Maven Central, một deployment bundle phải mô tả chính xác artifact mà nhóm muốn phân phối. Mỗi file cần nằm đúng vị trí theo Maven Repository Layout, có tên file khớp tọa độ và có checksum/chữ ký tương ứng.

Ba nhóm lỗi thường liên quan trực tiếp:

- **Checksum sai:** file `.md5`, `.sha1`, `.sha256` hoặc `.sha512` không chứa hash của đúng byte trong file artifact.
- **Đường dẫn bundle sai:** archive ZIP/TAR có thêm thư mục gốc không cần thiết, thiếu đoạn groupId, sai artifactId/version folder hoặc đặt sidecar ở thư mục khác.
- **Tọa độ không nhất quán:** GAV trong POM, tên file, đường dẫn thư mục và tọa độ mà nhóm dự định phát hành không cùng mô tả một component/version.

Ví dụ, POM khai báo `com.example:telemetry-core:1.5.0`, nhưng bundle lại chứa file `telemetry-core-1.4.0.jar` trong thư mục `com/example/telemetry-core/1.5.0/`. Dù ZIP mở được và checksum của JAR đúng, bundle vẫn không nhất quán: tên file nói version `1.4.0`, thư mục nói `1.5.0`, còn POM có thể khai báo version thứ ba.

Trong module **DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL**, bài học này giúp người phát hành xác định lỗi nằm ở nội dung file, cấu trúc archive hay metadata GAV; sau đó sửa nguồn gây lỗi và chạy lại preflight trước khi upload.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Tính và đối chiếu checksum sidecar với file artifact.
2. Phân biệt checksum của artifact với chữ ký detached `.asc`.
3. Chuyển GAV thành đường dẫn Maven Repository Layout.
4. Kiểm tra ZIP/TAR có đúng root directory và không có thư mục wrapper.
5. Đối chiếu POM, filename, classifier, extension và version.
6. Kiểm tra nhiều module trong một deployment bundle.
7. Xử lý validation failure và tránh sửa trực tiếp release đã publish.

## 2. Ba lớp cần khớp trong một deployment bundle

Một artifact Maven được xác định qua ba lớp thông tin:

| Lớp | Ví dụ | Kiểm tra |
| --- | --- | --- |
| POM coordinates | `com.example:telemetry-core:1.5.0` | GAV trong effective POM |
| Repository path | `com/example/telemetry-core/1.5.0/` | groupId đổi dấu chấm thành thư mục |
| Artifact filename | `telemetry-core-1.5.0.jar` | artifactId, version, classifier, extension |

Sau đó, mỗi file artifact có các file đi kèm:

| File gốc | File xác minh đi kèm |
| --- | --- |
| `telemetry-core-1.5.0.pom` | `.pom.md5`, `.pom.sha1`, `.pom.asc` |
| `telemetry-core-1.5.0.jar` | `.jar.md5`, `.jar.sha1`, `.jar.asc` |
| `telemetry-core-1.5.0-sources.jar` | `.sources.jar.md5`, `.sources.jar.sha1`, `.sources.jar.asc` |
| `telemetry-core-1.5.0-javadoc.jar` | `.javadoc.jar.md5`, `.javadoc.jar.sha1`, `.javadoc.jar.asc` |

`.md5` và `.sha1` là bắt buộc theo yêu cầu Central hiện hành; `.sha256` và `.sha512` được hỗ trợ nhưng không bắt buộc. Mỗi artifact file được deploy cần chữ ký GPG/PGP `.asc`. File `.asc` không cần checksum, và file checksum không cần `.asc` riêng. https://central.sonatype.org/publish/requirements/

Không kiểm tra hash của JAR bằng sidecar POM hoặc dùng chữ ký của JAR để xác minh POM. Sidecar luôn phải đi cùng đúng file có cùng basename.

## 3. Cách Maven ánh xạ GAV thành repository path

Maven Repository Layout dùng quy tắc:

~~~text
<repository-root>/
  <groupId đổi dấu chấm thành dấu gạch chéo>/
  <artifactId>/
  <version>/
  <artifactId>-<version>[-<classifier>].<extension>
~~~

Ví dụ:

~~~text
GAV:        com.example:telemetry-core:1.5.0
groupId:    com.example
artifactId: telemetry-core
version:    1.5.0
~~~

Đường dẫn thư mục:

~~~text
com/example/telemetry-core/1.5.0/
~~~

Tên file chính:

~~~text
telemetry-core-1.5.0.jar
telemetry-core-1.5.0.pom
~~~

Tên file classifier:

~~~text
telemetry-core-1.5.0-sources.jar
telemetry-core-1.5.0-javadoc.jar
~~~

Quy tắc này cũng áp dụng cho extension khác như `war`, `zip`, `tar.gz` hoặc `pom`. Classifier được nối vào sau version bằng dấu gạch ngang; extension là phần sau dấu chấm cuối của artifact file. https://maven.apache.org/repository/layout.html

### Những lỗi ánh xạ phổ biến

| Sai | Đúng | Nguyên nhân |
| --- | --- | --- |
| `com.example/telemetry-core/1.5.0/` | `com/example/telemetry-core/1.5.0/` | groupId phải tách theo dấu chấm |
| `com/example/telemetry-core/1.5/` | `com/example/telemetry-core/1.5.0/` | version folder không khớp |
| `telemetry-core-1.5.0-sources-jar.jar` | `telemetry-core-1.5.0-sources.jar` | classifier/extension bị ghép sai |
| `telemetry-core-1.5.0.jar` trong thư mục `1.4.0/` | File và thư mục cùng version | Version path khác filename |
| `telemetry-core-1.5.0.jar` trong `target/` | File trực tiếp trong version directory | Không giữ thư mục build nội bộ |

Không tự đoán path từ tên thư mục source project. Hãy lấy GAV của effective POM và áp dụng quy tắc repository layout.

## 4. Cấu trúc ZIP đúng: không thêm thư mục wrapper

Central Publisher Portal yêu cầu archive bung ra theo Maven Repository Layout. Ví dụ một bundle chỉ chứa `telemetry-core` phải có cấu trúc:

~~~text
central-bundle.zip
└── com/
    └── example/
        └── telemetry-core/
            └── 1.5.0/
                ├── telemetry-core-1.5.0.pom
                ├── telemetry-core-1.5.0.pom.asc
                ├── telemetry-core-1.5.0.pom.md5
                ├── telemetry-core-1.5.0.pom.sha1
                ├── telemetry-core-1.5.0.jar
                ├── telemetry-core-1.5.0.jar.asc
                ├── telemetry-core-1.5.0.jar.md5
                ├── telemetry-core-1.5.0.jar.sha1
                ├── telemetry-core-1.5.0-sources.jar
                ├── telemetry-core-1.5.0-sources.jar.asc
                ├── telemetry-core-1.5.0-sources.jar.md5
                ├── telemetry-core-1.5.0-sources.jar.sha1
                ├── telemetry-core-1.5.0-javadoc.jar
                ├── telemetry-core-1.5.0-javadoc.jar.asc
                ├── telemetry-core-1.5.0-javadoc.jar.md5
                └── telemetry-core-1.5.0-javadoc.jar.sha1
~~~

Khi giải nén, thư mục đầu tiên phải là `com/`, không phải:

~~~text
central-bundle/
  com/example/...
~~~

hoặc:

~~~text
target/central-staging/
  com/example/...
~~~

Đây là lỗi wrapper directory: người tạo ZIP đã chọn thư mục cha thay vì chọn các thư mục groupId ở bên trong làm root archive. Portal sẽ nhìn thấy `central-bundle/com/...` hoặc `target/central-staging/com/...` thay vì `com/...`, khiến path không được ánh xạ theo tọa độ.

### Multi-module bundle

Một archive có thể chứa nhiều component. Mỗi GAV có version directory riêng:

~~~text
com/example/
├── telemetry-core/
│   └── 1.5.0/
│       ├── telemetry-core-1.5.0.pom
│       └── telemetry-core-1.5.0.jar
├── telemetry-http/
│   └── 1.5.0/
│       ├── telemetry-http-1.5.0.pom
│       └── telemetry-http-1.5.0.jar
└── telemetry-bom/
    └── 1.5.0/
        └── telemetry-bom-1.5.0.pom
~~~

Đây chỉ là phần rút gọn của cây thư mục; khi publish cần thêm các sidecar bắt buộc cho từng artifact file. Không đặt tất cả JAR vào một thư mục chung chỉ vì chúng thuộc cùng repository Git.

Sonatype cho phép một archive chứa nhiều component, nhưng mỗi publishing request chỉ upload một archive. Archive phải giải nén được và không vượt giới hạn upload hiện hành. https://central.sonatype.org/publish/publish-portal-upload/

## 5. Kiểm tra cấu trúc archive trước khi upload

### Linux/macOS

Kiểm tra archive có thể giải nén:

~~~bash
unzip -t central-bundle.zip
~~~

Liệt kê các entry:

~~~bash
unzip -Z1 central-bundle.zip
~~~

Kiểm tra root path:

~~~bash
unzip -Z1 central-bundle.zip | head -30
~~~

Nếu dòng đầu là `com/example/...`, cấu trúc có thể đúng. Nếu bắt đầu bằng `central-bundle/`, `target/` hoặc một thư mục workspace khác, kiểm tra lại cách tạo ZIP.

Với archive tar.gz:

~~~bash
tar -tzf central-bundle.tar.gz | head -30
~~~

### Windows PowerShell

Kiểm tra danh sách entry mà không giải nén:

~~~powershell
tar -tf .\central-bundle.zip
~~~

Hoặc giải nén vào thư mục tạm rồi kiểm tra:

~~~powershell
$inspect = Join-Path $env:TEMP ("central-bundle-" + [guid]::NewGuid().ToString("N"))
Expand-Archive -LiteralPath .\central-bundle.zip -DestinationPath $inspect
Get-ChildItem -LiteralPath $inspect -Force
Get-ChildItem -LiteralPath $inspect -Recurse -File | Select-Object -ExpandProperty FullName
~~~

Không giải nén trực tiếp đè lên thư mục staging cũ khi chưa kiểm tra. File cũ có thể còn sót và khiến bundle có thêm version hoặc sidecar không liên quan.

## 6. Kiểm tra GAV thực tế trong POM

POM có thể không khai báo trực tiếp cả ba tọa độ. Nếu `groupId` hoặc `version` được kế thừa từ parent, cần đọc **effective POM** để biết giá trị Maven sử dụng sau inheritance và profile.

Chạy trong project/module:

~~~bash
mvn -q help:evaluate -Dexpression=project.groupId -DforceStdout
mvn -q help:evaluate -Dexpression=project.artifactId -DforceStdout
mvn -q help:evaluate -Dexpression=project.version -DforceStdout
mvn help:effective-pom -Doutput=effective-pom.xml
~~~

Kiểm tra trong `effective-pom.xml`:

- `project/groupId`.
- `project/artifactId`.
- `project/version`.
- `project/packaging`.
- Parent GAV nếu project kế thừa parent.
- Profile có thay version/property theo environment hay không.

Ví dụ POM nguồn:

~~~xml
<parent>
    <groupId>com.example</groupId>
    <artifactId>telemetry-parent</artifactId>
    <version>1.5.0</version>
</parent>

<artifactId>telemetry-core</artifactId>
<packaging>jar</packaging>
~~~

POM này không ghi `groupId` và `version` ở cấp project, nhưng effective GAV có thể là `com.example:telemetry-core:1.5.0` do kế thừa parent. Không kết luận POM thiếu GAV chỉ bằng cách tìm chuỗi `<groupId>` hoặc `<version>` ở cấp đầu file.

### Version release không phải SNAPSHOT

Maven Central không chấp nhận version kết thúc bằng `-SNAPSHOT` cho release. Nếu effective POM trả về `1.5.0-SNAPSHOT` trong khi bundle path dùng `1.5.0`, pipeline đang build sai profile/version hoặc bundle được tạo từ output của build khác. https://central.sonatype.org/publish/requirements/

## 7. Kiểm tra POM, filename và classifier có cùng tọa độ không

Với mỗi component, lập một bảng kiểm tra trước khi đóng gói:

| Trường | Nguồn chuẩn | Ví dụ | Nơi phải khớp |
| --- | --- | --- | --- |
| groupId | Effective POM | `com.example` | Đường dẫn `com/example/` |
| artifactId | Effective POM | `telemetry-core` | Tên file và thư mục artifact |
| version | Effective POM | `1.5.0` | Version folder và filename |
| packaging/extension | POM và artifact được build | `jar` | Extension của file chính |
| classifier | Plugin tạo artifact | `sources`, `javadoc` | Filename của artifact phụ |

Ví dụ với `packaging=jar`, artifact chính là:

~~~text
telemetry-core-1.5.0.jar
~~~

Các classifier chuẩn là:

~~~text
telemetry-core-1.5.0-sources.jar
telemetry-core-1.5.0-javadoc.jar
~~~

Với POM-only artifact như parent hoặc BOM, file chính là:

~~~text
telemetry-bom-1.5.0.pom
~~~

Không tạo một JAR giả cho POM packaging chỉ để khớp mẫu library JAR. Sonatype yêu cầu POM artifact; yêu cầu sources/Javadoc JAR áp dụng cho project có packaging khác `pom`. https://central.sonatype.org/publish/requirements/

### Những trường hợp tọa độ lệch thường gặp

- POM được tạo từ version `1.5.0`, nhưng file được copy từ build cũ `1.4.9`.
- Parent cung cấp version qua property, nhưng profile CI override thành `1.5.0-SNAPSHOT`.
- Một module con có artifactId riêng nhưng script dùng chung filename của root project.
- Sources/Javadoc được tạo từ module khác hoặc gắn nhầm classifier.
- Bundle path dùng groupId mới, trong khi POM vẫn giữ groupId cũ.
- POM file được rename thủ công nhưng nội dung project coordinates chưa thay đổi.
- Multi-module build có một module dùng version riêng nhưng script giả định mọi module cùng version.

Đừng sửa lỗi bằng cách rename file cho khớp path nếu POM bên trong vẫn khai báo tọa độ khác. Hãy sửa nguồn phát sinh GAV hoặc cấu hình build, build lại và tạo lại toàn bộ artifact phụ thuộc.

## 8. Checksum sidecar phải được tính từ đúng byte cuối cùng

Checksum là giá trị băm của nội dung file. Sidecar có tên nối thêm thuật toán:

~~~text
telemetry-core-1.5.0.jar.md5
telemetry-core-1.5.0.jar.sha1
telemetry-core-1.5.0.jar.sha256
telemetry-core-1.5.0.jar.sha512
~~~

Giá trị trong sidecar phải là chuỗi hex của đúng file đứng trước phần mở rộng checksum. Ví dụ `telemetry-core-1.5.0.jar.sha1` chứa hash của `telemetry-core-1.5.0.jar`, không phải hash của file `.asc`, ZIP hoặc POM.

### Độ dài hex tham chiếu

| Thuật toán | Độ dài hex |
| --- | ---: |
| MD5 | 32 ký tự |
| SHA-1 | 40 ký tự |
| SHA-256 | 64 ký tự |
| SHA-512 | 128 ký tự |

Độ dài sai thường báo hiệu sidecar bị cắt, chứa output log thay vì hash, hoặc tính nhầm thuật toán. Dù đúng độ dài, vẫn phải so sánh giá trị với hash tính lại từ file.

### Thứ tự xử lý đúng

1. Hoàn tất build và tạo file artifact cuối cùng.
2. Không chỉnh sửa, repackage hoặc ghi lại file sau thời điểm này.
3. Tính checksum từ file cuối cùng.
4. Ký chính file cuối cùng bằng GPG/PGP để tạo `.asc`.
5. Kiểm tra lại checksum và chữ ký.
6. Đặt file gốc cùng sidecar trong đúng version directory.
7. Đóng gói ZIP từ cây repository đã kiểm tra.
8. Không giải nén, sửa hoặc tái tạo nội dung file trong bundle sau khi tính checksum/chữ ký.

Nếu JAR bị chỉnh sửa sau khi checksum/signature đã tạo, cả hai bằng chứng có thể không còn khớp. Khi đó cần tạo lại checksum và chữ ký từ file mới, không sửa nội dung sidecar bằng tay.

## 9. Tính và đối chiếu checksum trên Linux/macOS

### Tính hash từ file artifact

~~~bash
FILE="telemetry-core-1.5.0.jar"

md5sum "$FILE"
sha1sum "$FILE"
sha256sum "$FILE"
sha512sum "$FILE"
~~~

Trên macOS, có thể dùng `md5 -q` và `shasum`:

~~~bash
md5 -q "$FILE"
shasum -a 1 "$FILE"
shasum -a 256 "$FILE"
shasum -a 512 "$FILE"
~~~

### So sánh với sidecar chỉ chứa hash

~~~bash
FILE="telemetry-core-1.5.0.jar"
EXPECTED="$(tr -d '[:space:]' < "$FILE.sha1" | tr '[:upper:]' '[:lower:]')"
ACTUAL="$(sha1sum "$FILE" | awk '{print tolower($1)}')"

if [ -z "$EXPECTED" ] || [ "$EXPECTED" != "$ACTUAL" ]; then
  echo "SHA-1 mismatch: $FILE"
  exit 1
fi

echo "SHA-1 OK: $FILE"
~~~

Đoạn script trên giả định sidecar chỉ chứa hash hex. Nếu sidecar được tạo theo dạng `HASH filename`, hãy lấy token đầu tiên thay vì xóa toàn bộ whitespace:

~~~bash
EXPECTED="$(awk '{print tolower($1)}' "$FILE.sha1")"
~~~

Không dùng hai cách parse lẫn lộn mà không biết format thực tế của sidecar. Với file do plugin Maven tạo, kiểm tra nội dung sidecar trước khi chọn parser.

## 10. Tính và đối chiếu checksum trên Windows PowerShell

Tính hash:

~~~powershell
$file = "telemetry-core-1.5.0.jar"

Get-FileHash -Algorithm MD5 -LiteralPath $file
Get-FileHash -Algorithm SHA1 -LiteralPath $file
Get-FileHash -Algorithm SHA256 -LiteralPath $file
Get-FileHash -Algorithm SHA512 -LiteralPath $file
~~~

Đối chiếu SHA-1 khi sidecar chỉ chứa hash:

~~~powershell
$file = "telemetry-core-1.5.0.jar"
$expected = (Get-Content -Raw -LiteralPath "$file.sha1").Trim().ToLowerInvariant()
$actual = (Get-FileHash -Algorithm SHA1 -LiteralPath $file).Hash.ToLowerInvariant()

if ([string]::IsNullOrWhiteSpace($expected) -or $expected -ne $actual) {
    throw "SHA-1 checksum mismatch: $file"
}

Write-Output "SHA-1 OK: $file"
~~~

Nếu sidecar có cả hash và filename, lấy token đầu tiên:

~~~powershell
$expected = (
    (Get-Content -Raw -LiteralPath "$file.sha1").Trim() -split "\s+"
)[0].ToLowerInvariant()
~~~

Có thể dùng `certutil` để chẩn đoán trên máy không có PowerShell mới:

~~~powershell
certutil -hashfile telemetry-core-1.5.0.jar SHA1
certutil -hashfile telemetry-core-1.5.0.jar SHA256
~~~

Không copy hash từ file build cũ vào sidecar mới. Luôn tính lại trên chính file đang được đưa vào bundle.

## 11. Xử lý checksum mismatch theo từng nguyên nhân

| Dấu hiệu | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Hash khác ngay sau build | Sidecar được tạo từ file khác/version khác | Tính lại từ file artifact trong staging hiện tại |
| Hash đúng ở build output nhưng sai trong bundle | File bị thay khi copy, rename nhầm hoặc đóng gói nhầm | So sánh hash trước và sau copy; tái tạo staging |
| SHA-1 đúng nhưng SHA-256 sai | Sidecar SHA-256 cũ, sai thuật toán hoặc sai parser | Tính lại SHA-256 và kiểm tra sidecar |
| Tất cả hash đều sai | File artifact thay đổi sau khi sidecar được tạo | Rebuild/repackage rồi tạo lại mọi checksum và signature |
| Chỉ một classifier sai | Sources/Javadoc lấy từ module hoặc version khác | Kiểm tra classifier và source module |
| Sidecar rỗng hoặc có log text | Redirect output sai hoặc command thất bại | Kiểm tra exit code và tạo lại sidecar |
| Sidecar có độ dài không đúng | Bị cắt, newline/encoding lạ hoặc lấy nhầm output | Tạo lại bằng công cụ chuẩn và kiểm tra hex length |
| Hash đúng local nhưng Portal báo invalid | Upload bundle cũ, sidecar nằm sai path hoặc archive chứa bản duplicate | Kiểm tra ZIP entry và upload đúng bundle mới |

### Cô lập lỗi bằng hash ở ba thời điểm

Ghi hash tại:

1. Build output.
2. Staging directory ngay trước khi ZIP.
3. File được giải nén từ ZIP cuối cùng.

Ba hash phải giống nhau cho cùng artifact. Nếu build output và staging khác nhau, lỗi ở bước copy/rename. Nếu staging và file giải nén khác nhau, lỗi ở bước đóng gói hoặc đang kiểm tra nhầm ZIP. Nếu cả ba giống nhau nhưng sidecar không khớp, sidecar được tạo sai hoặc đã cũ.

## 12. Chữ ký PGP là bằng chứng riêng với checksum

Checksum sidecar giúp phát hiện nội dung file khác với giá trị hash công bố. Chữ ký detached `.asc` giúp xác minh file được ký bởi private key tương ứng với public key.

Ví dụ:

~~~text
telemetry-core-1.5.0.jar
telemetry-core-1.5.0.jar.asc
~~~

Xác minh:

~~~bash
gpg --verify telemetry-core-1.5.0.jar.asc telemetry-core-1.5.0.jar
~~~

Nếu checksum khớp nhưng GPG báo `BAD signature`, có thể file `.asc` thuộc bản JAR khác hoặc key ký không đúng. Nếu GPG báo `Good signature` nhưng fingerprint không phải key đã xác minh của dự án, chữ ký hợp lệ về mặt mật mã nhưng danh tính signer chưa được tin cậy.

Không tạo checksum của file `.asc`, và không tạo chữ ký `.asc` cho các file checksum sidecar. Sonatype quy định các ngoại lệ này trong publishing requirements. https://central.sonatype.org/publish/requirements/

### Nếu dùng central-publishing-maven-plugin

Plugin Maven Central có thể tạo checksum cần thiết cho các file trong bundle; tài liệu plugin cho biết mặc định tạo các thuật toán được hỗ trợ như MD5, SHA1, SHA256 và SHA512. Tuy nhiên, plugin không tự tạo tất cả điều kiện xuất bản: sources/Javadoc JAR, chữ ký GPG và các trường metadata POM vẫn cần được chuẩn bị đúng. https://central.sonatype.org/publish/publish-portal-maven/

Nếu plugin tạo checksum mà Portal vẫn báo mismatch:

1. Xác nhận plugin đang đóng gói đúng file cuối.
2. Kiểm tra plugin không chạy trước bước repackage/relocation/shading.
3. Kiểm tra có bước copy/rename thay file sau khi plugin tạo sidecar không.
4. Tạo staging output mới theo quy trình build của dự án.
5. Chạy lại build và kiểm tra sidecar bên trong ZIP, không chỉ trong target của module.

## 13. Tính đường dẫn mong đợi từ GAV để so với ZIP

Với GAV `com.example:telemetry-core:1.5.0`, path phải bắt đầu bằng:

~~~text
com/example/telemetry-core/1.5.0/
~~~

Có thể tạo path prefix bằng shell:

~~~bash
GROUP_ID="com.example"
ARTIFACT_ID="telemetry-core"
VERSION="1.5.0"

GROUP_PATH="$(printf '%s' "$GROUP_ID" | tr '.' '/')"
EXPECTED_DIR="$GROUP_PATH/$ARTIFACT_ID/$VERSION/"
EXPECTED_JAR="$EXPECTED_DIR$ARTIFACT_ID-$VERSION.jar"

printf 'Expected directory: %s\n' "$EXPECTED_DIR"
printf 'Expected JAR: %s\n' "$EXPECTED_JAR"
~~~

So sánh với entry trong ZIP:

~~~bash
unzip -Z1 central-bundle.zip > bundle-entries.txt
grep -F "$EXPECTED_JAR" bundle-entries.txt
grep -F "$EXPECTED_DIR$ARTIFACT_ID-$VERSION.pom" bundle-entries.txt
~~~

Nếu lệnh `grep` không tìm thấy file mong đợi, kiểm tra path thực tế. Nếu tìm thấy nhiều file cùng GAV/version nhưng có nội dung khác, tìm nguồn tạo duplicate trước khi upload.

### Tạo ZIP đúng root trên Linux/macOS

Giả sử staging directory có dạng:

~~~text
staging/
└── com/
    └── example/
        └── telemetry-core/
            └── 1.5.0/
~~~

Chạy lệnh từ bên trong `staging`:

~~~bash
cd staging
zip -r ../central-bundle.zip com
~~~

Archive sẽ chứa `com/...` ở root. Tránh chạy từ thư mục cha với lệnh nén cả `staging/`, vì khi đó entry đầu tiên có thể thành `staging/com/...`.

### Tạo ZIP đúng root trên Windows PowerShell

Chạy tại thư mục staging có thư mục `com`:

~~~powershell
Compress-Archive -Path .\com -DestinationPath ..\central-bundle.zip -Force
~~~

Sau đó kiểm tra lại:

~~~powershell
tar -tf ..\central-bundle.zip | Select-Object -First 30
~~~

Không chỉ tin vào command đã chạy; luôn kiểm tra entry thực tế trong archive cuối cùng.

## 14. Preflight checksum và bundle cho một artifact

Ví dụ shell dưới đây kiểm tra file chính và POM đã có sidecar bắt buộc. Danh sách file cần được điều chỉnh theo artifact/classifier thực tế:

~~~bash
set -eu

VERSION_DIR="staging/com/example/telemetry-core/1.5.0"
FILES="
telemetry-core-1.5.0.pom
telemetry-core-1.5.0.jar
telemetry-core-1.5.0-sources.jar
telemetry-core-1.5.0-javadoc.jar
"

for name in $FILES; do
  file="$VERSION_DIR/$name"
  test -s "$file"
  test -s "$file.md5"
  test -s "$file.sha1"
  test -s "$file.asc"

  expected="$(awk '{print tolower($1)}' "$file.sha1")"
  actual="$(sha1sum "$file" | awk '{print tolower($1)}')"
  if [ "$expected" != "$actual" ]; then
    echo "SHA-1 mismatch: $file"
    exit 1
  fi

  gpg --verify "$file.asc" "$file"
done

echo "Artifact files, SHA-1 sidecars and signatures passed"
~~~

Ví dụ này giả định sidecar có hash ở token đầu tiên và public key signer đã được import/đối chiếu fingerprint. Trong release pipeline đầy đủ, kiểm tra MD5 sidecar và SHA-256/SHA-512 nếu có; xác minh POM, JAR, sources và Javadoc riêng. Nếu component có packaging `pom`, không yêu cầu JAR/classifier của library.

### Preflight path và file tồn tại trên PowerShell

~~~powershell
$groupId = "com.example"
$artifactId = "telemetry-core"
$version = "1.5.0"
$groupPath = $groupId.Replace(".", "/")
$versionDir = Join-Path "staging" (Join-Path $groupPath (Join-Path $artifactId $version))

$required = @(
    "$artifactId-$version.pom",
    "$artifactId-$version.jar",
    "$artifactId-$version-sources.jar",
    "$artifactId-$version-javadoc.jar"
)

foreach ($name in $required) {
    $file = Join-Path $versionDir $name
    foreach ($suffix in @("", ".md5", ".sha1", ".asc")) {
        $candidate = "$file$suffix"
        if (-not (Test-Path -LiteralPath $candidate -PathType Leaf)) {
            throw "Missing bundle file: $candidate"
        }
    }

    $expected = (Get-Content -Raw -LiteralPath "$file.sha1").Trim().Split()[0].ToLowerInvariant()
    $actual = (Get-FileHash -Algorithm SHA1 -LiteralPath $file).Hash.ToLowerInvariant()
    if ($expected -ne $actual) {
        throw "SHA-1 mismatch: $file"
    }
}

Write-Output "Required files and SHA-1 checks passed"
~~~

Đây là mẫu cho một JAR library thông thường. Với nhiều module, lặp lại kiểm tra theo danh sách GAV riêng của từng module; đừng dùng một artifactId/version chung cho toàn bộ repository nếu các module có tọa độ khác nhau.

## 15. Bảng chẩn đoán validation error thường gặp

| Dấu hiệu/validation error | Nguyên nhân thường gặp | Việc kiểm tra đầu tiên |
| --- | --- | --- |
| Checksum missing | Thiếu `.md5` hoặc `.sha1` cho artifact file | Kiểm tra sidecar trong đúng version directory |
| Checksum invalid/mismatch | Sidecar băm file khác hoặc file đổi sau khi tạo sidecar | Tính lại hash trên file nằm trong ZIP |
| Signature missing | Thiếu `.asc` cho POM/JAR/classifier | Kiểm tra từng artifact file và signature tương ứng |
| Signature invalid | `.asc` không thuộc đúng file hoặc ký bằng key sai | Chạy GPG verify với đúng file; xác minh signer fingerprint |
| Invalid repository layout/path | ZIP có wrapper directory hoặc groupId path sai | Xem `unzip -Z1` và entry root |
| Missing POM | Không có POM trong version directory | Kiểm tra POM đã được tạo và copy vào bundle |
| Incorrect coordinates | POM GAV không khớp directory/filename | Đọc effective POM và so với bundle path |
| Snapshot version rejected | Version kết thúc `-SNAPSHOT` | Kiểm tra release profile và version property |
| Sources/Javadoc missing | Thiếu classifier bắt buộc cho JAR project | Kiểm tra plugin source/javadoc và output file |
| Duplicate/conflicting component | Bundle có nhiều bản cùng GAV hoặc file bị copy trùng | Kiểm tra toàn bộ ZIP entries và staging |
| Parent POM cannot resolve | POM con tham chiếu parent chưa được publish/không đúng version | Kiểm tra parent GAV và availability |
| POM metadata incomplete | Thiếu name/description/url/license/developer/SCM theo yêu cầu | Kiểm tra POM cuối trong bundle |

Đây là cách phân loại để điều tra; nội dung validation thực tế của Portal có thể thay đổi. Ưu tiên đọc nguyên văn lỗi, tên file/path được nêu và deployment ID. Không sửa theo phỏng đoán khi Portal đã chỉ ra file cụ thể.

## 16. Xử lý tọa độ không nhất quán trong multi-module release

Một repository có thể có root aggregator, parent POM, nhiều JAR module và BOM. Mỗi published component có GAV riêng:

| Component | GAV ví dụ | File chính |
| --- | --- | --- |
| Parent | `com.example:telemetry-parent:1.5.0` | `telemetry-parent-1.5.0.pom` |
| Core | `com.example:telemetry-core:1.5.0` | `telemetry-core-1.5.0.jar` và POM |
| HTTP | `com.example:telemetry-http:1.5.0` | `telemetry-http-1.5.0.jar` và POM |
| BOM | `com.example:telemetry-bom:1.5.0` | `telemetry-bom-1.5.0.pom` |

Một bảng release manifest trước khi ZIP nên có:

| GAV | Path prefix | File chính | Parent/BOM reference |
| --- | --- | --- | --- |
| `com.example:telemetry-parent:1.5.0` | `com/example/telemetry-parent/1.5.0/` | POM | Không |
| `com.example:telemetry-core:1.5.0` | `com/example/telemetry-core/1.5.0/` | JAR + POM | Parent `telemetry-parent:1.5.0` |
| `com.example:telemetry-http:1.5.0` | `com/example/telemetry-http/1.5.0/` | JAR + POM | Parent và dependency core |
| `com.example:telemetry-bom:1.5.0` | `com/example/telemetry-bom/1.5.0/` | POM | Parent nếu BOM kế thừa |

Kiểm tra từng module:

1. Đọc effective GAV của module.
2. Tạo path prefix từ groupId/artifactId/version.
3. Xác nhận POM có đúng GAV và parent reference.
4. Xác nhận tên file JAR/POM/classifier đúng version.
5. Xác nhận sidecar và signature đúng từng file.
6. Kiểm tra dependency giữa các module dùng đúng release version, không còn SNAPSHOT.
7. Kiểm tra parent/BOM được publish cùng bundle hoặc đã tồn tại ở repository mà consumer có thể resolve.

Không giả định mọi module có cùng version chỉ vì cùng một release tag. Nếu versioning độc lập, manifest và script phải lấy GAV thực tế từng module.

## 17. Kiểm tra bundle do Maven plugin tạo trước khi upload

Nếu dùng `central-publishing-maven-plugin`, plugin có thể tạo staging directory và ZIP bundle. Có thể cấu hình `skipUpload=true` để chỉ tạo bundle rồi dừng trước khi upload; mặc định bundle nằm tại:

~~~text
target/central-publishing/central-bundle.zip
~~~

Đây là cách kiểm tra output của chính plugin trong CI trước khi gửi lên Portal:

1. Chạy build và các bước package cần thiết.
2. Bật `skipUpload=true` cho lần preflight.
3. Kiểm tra log để lấy đường dẫn ZIP thực tế.
4. Chạy `unzip -t` hoặc `tar -tf` để kiểm tra archive.
5. Liệt kê root entry và đối chiếu path với effective GAV.
6. Kiểm tra sidecar checksum/signature trong ZIP.
7. Chỉ sau khi preflight đạt mới chạy bước upload thật.

Plugin tạo checksum cho file trong bundle, nhưng không thay thế việc chuẩn bị sources/Javadoc, chữ ký GPG và POM metadata bắt buộc. Nếu dùng plugin version khác, kiểm tra đúng tên option và output directory trong tài liệu phiên bản đã pin. https://central.sonatype.org/publish/publish-portal-maven/

### Tránh kiểm tra nhầm bundle cũ

Một số pipeline lưu artifact giữa các job. Nếu ZIP của run trước vẫn tồn tại, log có thể trỏ tới bundle cũ. Lưu cùng bundle:

- CI run ID và commit SHA.
- Thời điểm tạo bundle.
- SHA-256 của ZIP.
- GAV dự kiến và danh sách file.

Trước upload, xác nhận checksum ZIP và file name trùng với artifact do run hiện tại tạo. Nếu cần, tạo output directory riêng cho mỗi run để tránh ghi đè hoặc reuse staging.

## 18. Kiểm tra tọa độ khi build bằng Gradle

Với Gradle, tọa độ Maven được cấu hình trong publication. Không giả định `project.name` hoặc `rootProject.name` luôn bằng artifactId được publish.

Ví dụ:

~~~kotlin
publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            groupId = "com.example"
            artifactId = "telemetry-core"
            version = "1.5.0"
            from(components["java"])
        }
    }
}
~~~

Trong multi-project build, mỗi subproject có thể khai báo publication riêng. Hãy kiểm tra `groupId`, `artifactId`, `version` của từng publication thay vì chỉ đọc root project properties.

Có thể tạo POM của publication để kiểm tra:

~~~bash
./gradlew generatePomFileForMavenJavaPublication
~~~

Tên task phụ thuộc publication name; với publication tên khác, task thường có dạng `generatePomFileFor<PublicationName>Publication`. Mở POM được sinh ra và đối chiếu GAV, packaging, dependency và parent/BOM metadata với bundle path.

Các điểm dễ sai trong Gradle:

- `artifactId` lấy từ tên project trong khi release script dùng tên module khác.
- `version` được lấy từ CI environment nhưng task tạo bundle dùng property cũ.
- Classifier của sources/Javadoc khác với tên file script đang mong đợi.
- Publication attach artifact tùy chỉnh nhưng ZIP script chỉ lấy JAR mặc định.
- POM được tạo đúng nhưng copy nhầm file từ một publication khác.

Sửa cấu hình `MavenPublication` hoặc artifact attachment ở nguồn; không rename file thủ công để che mismatch.

## 19. Quy trình xử lý khi Portal validation thất bại

Khi deployment chuyển sang `FAILED`:

1. Lưu deployment ID, deployment name, thời điểm và toàn bộ validation errors.
2. Ghi lại path/file cụ thể Portal nêu trong từng lỗi.
3. Nhóm lỗi thành checksum, signature, layout, GAV/POM metadata hoặc dependency/parent.
4. Tải/giữ lại bundle đã upload để đối chiếu với bundle local.
5. Kiểm tra đúng file trong ZIP, không chỉ file trong thư mục build.
6. Sửa cấu hình build/staging ở nguồn.
7. Tạo bundle mới và chạy lại toàn bộ preflight.
8. Tạo deployment mới theo quy trình Portal và theo dõi trạng thái.

Không thay sidecar hoặc rename file trong một archive đã upload rồi cho rằng deployment cũ tự cập nhật. Một deployment gắn với nội dung bundle đã gửi; cần upload bundle đã sửa theo một deployment phù hợp.

### Ưu tiên xử lý theo thứ tự phụ thuộc

| Thứ tự | Kiểm tra | Vì sao |
| ---: | --- | --- |
| 1 | Effective GAV và version | Sai GAV làm mọi path/filename phía sau sai |
| 2 | Repository path và ZIP root | Portal phải tìm được file ở đúng vị trí |
| 3 | POM filename và nội dung | POM xác định component và metadata |
| 4 | Artifact filename/classifier | Xác định đúng binary được phát hành |
| 5 | Checksum sidecar | Hash phải được tính từ đúng file |
| 6 | PGP signature | Chữ ký phải thuộc đúng file cuối cùng |
| 7 | Dependency/parent availability | Consumer phải resolve được effective model |

Nếu path sai, không mất thời gian sửa checksum của file đang nằm sai thư mục. Nếu GAV sai, hãy sửa GAV trước rồi tạo lại path, filename, checksum và signature.

## 20. Nếu phát hiện sai sau khi đã publish

Maven Central giữ tính bất biến của component đã công khai. Sonatype không sửa hoặc xóa release đã publish theo quy trình thông thường. Nếu một version đã publish có checksum, POM hoặc nội dung artifact sai:

1. Không cố upload lại file khác cùng GAV/version.
2. Xác định phạm vi ảnh hưởng: POM, JAR, classifier, dependency hay metadata.
3. Chuẩn bị một version mới theo versioning policy của dự án.
4. Sửa build/POM/bundle và chạy đầy đủ preflight.
5. Publish version mới và kiểm tra consumer.
6. Thông báo cho người dùng về version bị ảnh hưởng và version thay thế.

Ví dụ, nếu `1.5.0` đã publish nhưng JAR thực tế sai, phát hành bản sửa như `1.5.1` khi phù hợp với Semantic Versioning. Không sửa sidecar trên máy local rồi kỳ vọng repository công khai thay thế nội dung cũ. https://central.sonatype.org/publish/requirements/immutability/

## 21. Checklist cuối trước khi upload bundle

Đánh dấu từng mục cho mọi component trong release:

- [ ] Effective `groupId`, `artifactId`, `version` đúng.
- [ ] Version không kết thúc bằng `-SNAPSHOT`.
- [ ] Parent POM/BOM reference có GAV đúng và có thể resolve.
- [ ] GroupId được chuyển thành directory path đúng.
- [ ] ArtifactId/version folder đúng với GAV.
- [ ] POM filename là `<artifactId>-<version>.pom`.
- [ ] JAR/classifier/extension khớp publication thực tế.
- [ ] Sources/Javadoc có cho library packaging theo yêu cầu.
- [ ] Mỗi artifact file có `.md5` và `.sha1` hợp lệ.
- [ ] Có `.sha256`/`.sha512` nếu policy yêu cầu hoặc build đã tạo.
- [ ] Mỗi artifact file có `.asc` tương ứng.
- [ ] Hash được tính từ đúng byte cuối cùng.
- [ ] GPG verify thành công và fingerprint signer đã được xác minh.
- [ ] ZIP giải nén được và không có wrapper directory.
- [ ] ZIP entries không chứa file cũ, duplicate hoặc module ngoài release.
- [ ] SHA-256 của artifact trong build, staging và ZIP giải nén khớp nhau.
- [ ] SHA-256 của ZIP và CI run/commit được lưu.

Nếu một mục chưa đạt, dừng trước upload. Không dùng validation Portal như một phép thử thay cho preflight local.

## 22. Bài tập tự kiểm tra

**Câu 1.** POM khai báo `com.example:telemetry-core:1.5.0`. Đường dẫn version directory nào đúng?

*Đáp án:* `com/example/telemetry-core/1.5.0/`.

**Câu 2.** ZIP bung ra thành `central-bundle/com/example/...`. Lỗi nằm ở đâu?

*Đáp án:* Có thư mục wrapper `central-bundle` ở root. Cần tạo ZIP để `com/` nằm trực tiếp ở root archive.

**Câu 3.** SHA-1 sidecar đúng ở `target/classes` nhưng sai trong ZIP. Nên kiểm tra gì?

*Đáp án:* File có bị thay/copy nhầm sau khi tạo checksum không, staging có giữ file cũ không và ZIP có lấy đúng staging directory không.

**Câu 4.** POM module không khai báo groupId/version trực tiếp. Có thể kết luận POM sai không?

*Đáp án:* Không. Giá trị có thể được kế thừa từ parent. Cần kiểm tra effective POM.

**Câu 5.** Sidecar `.sha1` có hash 32 ký tự. Có gì đáng nghi?

*Đáp án:* SHA-1 cần 40 ký tự hex; 32 ký tự là độ dài thường gặp của MD5. Kiểm tra sidecar có bị đặt nhầm thuật toán hoặc lấy nhầm output không.

**Câu 6.** Có cần tạo `.sha1.asc` cho file `.sha1` không?

*Đáp án:* Không. Checksum sidecar không cần chữ ký `.asc`; file `.asc` cũng không cần checksum sidecar.

**Câu 7.** Một module `telemetry-http` dùng version riêng `1.5.2`, còn core dùng `1.5.0`. Có thể đặt cả hai trong folder version `1.5.0` không?

*Đáp án:* Không. Mỗi component phải nằm trong version directory và filename tương ứng với GAV thực tế của nó.

**Câu 8.** Portal báo checksum mismatch dù sidecar đúng trong build output. Nên kiểm tra đâu tiếp?

*Đáp án:* Staging directory và file được giải nén từ ZIP; xác nhận upload đúng bundle hiện tại và không có bước thay file sau khi checksum được tạo.

**Câu 9.** Release `1.5.0` đã publish nhưng JAR có nội dung sai. Có thể upload lại cùng GAV để thay thế không?

*Đáp án:* Không. Release đã publish là bất biến; cần phát hành version mới và hướng dẫn consumer nâng cấp.

## 23. Tài liệu tham khảo chính thức

- Sonatype Central — Publishing Requirements (checksums, GPG signatures, POM coordinates): https://central.sonatype.org/publish/requirements/
- Sonatype Central — Uploading a Deployment Bundle (ZIP root and Maven repository layout): https://central.sonatype.org/publish/publish-portal-upload/
- Sonatype Central — Publishing with the Maven Plugin (skipUpload, staging, checksums): https://central.sonatype.org/publish/publish-portal-maven/
- Sonatype Central — Immutability of Published Components: https://central.sonatype.org/publish/requirements/immutability/
- Apache Maven — Maven Repository Layout (groupId path, artifact filename, classifier, extension): https://maven.apache.org/repository/layout.html
- Apache Maven — Maven Artifacts and Coordinates: https://maven.apache.org/repositories/artifacts.html
- Apache Maven — Naming Conventions of Maven Coordinates: https://maven.apache.org/guides/mini/guide-naming-conventions.html

**Điều cần ghi nhớ:** Chẩn đoán theo thứ tự GAV → repository path → filename/classifier → checksum → chữ ký → consumer resolution. Bundle phải bung ra trực tiếp theo Maven Repository Layout; checksum và chữ ký phải được tạo từ đúng file cuối cùng; POM, path và filename phải cùng mô tả một tọa độ. Khi release đã công khai, phát hành version mới để sửa sai thay vì tìm cách ghi đè artifact cũ.
