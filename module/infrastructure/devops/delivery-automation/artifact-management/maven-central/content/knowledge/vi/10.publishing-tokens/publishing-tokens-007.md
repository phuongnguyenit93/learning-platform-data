# Ngăn token xuất hiện trong log, lệnh chẩn đoán và gói artifact

Token xuất bản Maven Central cho phép một quy trình tự động tải deployment bundle lên Central Publisher Portal. Nếu token xuất hiện trong log CI, lịch sử shell, đối số dòng lệnh hoặc file được đóng gói, người có quyền đọc những dữ liệu đó có thể sử dụng token để thực hiện hành động xuất bản trong phạm vi tài khoản được cấp. Việc che token ở giao diện log không đủ để bảo vệ nó nếu giá trị gốc vẫn được ghi vào file, cache, process argument hoặc artifact.

Trong chương **Token xuất bản** của module **DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL**, bài học này tập trung vào việc bảo vệ token trong toàn bộ vòng đời build và release: tạo token, cấp cho Maven/Gradle, chạy CI, chẩn đoán lỗi, tạo bundle và xử lý khi nghi ngờ rò rỉ. Mục tiêu là để pipeline có thể xuất bản thư viện JVM mà không đưa thông tin xác thực vào dữ liệu đầu ra hoặc nơi người không có nhiệm vụ phát hành có thể đọc được.

## 1. Token xuất bản là gì và cần bảo vệ những gì?

Central Publisher Portal yêu cầu **user token** để xuất bản artifact. Khi tạo token, publisher đặt tên hiển thị và thời hạn; Portal hiển thị thông tin xác thực trong hộp thoại tạo token. Sau khi đóng hộp thoại, không thể xem lại cùng bộ credentials; nếu thất lạc, cần tạo token thay thế. Bộ token gồm thông tin username và password dùng cho cơ chế xác thực của Portal. Cả hai giá trị đều phải được xem là bí mật. Xem [hướng dẫn tạo Portal token của Sonatype](https://central.sonatype.org/publish/generate-portal-token/).

Không nhầm token xuất bản với các thành phần sau:

| Thành phần | Mục đích | Có được công bố trong POM/JAR không? |
| --- | --- | --- |
| Central Portal user token | Xác thực publisher khi upload bundle | Không |
| PGP private key/passphrase | Ký artifact và metadata | Không |
| PGP public key/fingerprint | Cho phép người khác xác minh chữ ký | Có thể công bố theo quy trình xác minh |
| GAV và namespace | Định danh artifact và phạm vi publisher | Có |
| Verification key DNS | Chứng minh quyền kiểm soát domain khi xác minh namespace | Không đưa vào build/publish credentials; chỉ dùng cho yêu cầu xác minh |
| Deployment ID | Định danh một lần upload trong Portal | Thường không phải credential; vẫn cần quản lý như thông tin vận hành |

Token là một **bí mật có quyền thực hiện hành động**. Nếu token bị lộ, kẻ khác có thể thử xác thực và upload vào namespace mà tài khoản/token đó được phép sử dụng. Namespace đã Verified, chữ ký PGP hay checksum không làm token trở nên vô hại.

## 2. Các nơi token có thể bị lộ

Một token có thể đi qua nhiều lớp từ lúc lấy secret đến khi job kết thúc. Cần kiểm soát toàn bộ đường đi, không chỉ một file cấu hình.

| Bề mặt | Cách rò rỉ thường gặp | Ví dụ |
| --- | --- | --- |
| Lịch sử shell | Gõ giá trị trực tiếp vào lệnh | `mvn -Dtoken=... deploy` |
| Process arguments | Truyền bí mật qua `-D`, `-P`, `--password`, `-u` hoặc header command-line | `curl -H "Authorization: Bearer ..."` |
| Log/console | In biến môi trường, file settings hoặc request header | `echo $CENTRAL_TOKEN`, `env`, `mvn -X` |
| Log debug/build scan | Công cụ hoặc plugin ghi chi tiết cấu hình, request và environment | Gradle `--debug` |
| File cấu hình | Commit `settings.xml`, `gradle.properties` hoặc `.env` có giá trị thật | File trong repository |
| Cache/daemon | Task capture token vào Configuration Cache hoặc daemon dùng chung | Task property giữ giá trị token |
| Artifact/bundle | Đóng gói nhầm file settings, log, `.env`, cache hoặc script tạm | JAR, ZIP, distribution |
| CI artifacts | Upload toàn bộ workspace, `target`, `build`, home directory hoặc diagnostic archive | Artifact của workflow |
| Hệ thống quan sát | Gửi header, environment hoặc exception context tới log tập trung | Build scan, APM, telemetry |

Cần phân biệt **che hiển thị** với **loại bỏ dữ liệu nhạy cảm**. CI có thể thay một chuỗi bí mật bằng `***` trong log, nhưng giá trị vẫn có thể tồn tại trong process list, file artifact, cache, log từ plugin bên thứ ba hoặc dữ liệu đã được biến đổi. Nền tảng CI thường chỉ nhận diện chính xác giá trị đã đăng ký làm secret; chuỗi mã hóa, chia nhỏ hoặc thêm tiền tố/hậu tố có thể không được che tự động.

## 3. Tạo token và quản lý vòng đời

### 3.1. Tạo token trong Central Portal

Quy trình hiện hành:

1. Đăng nhập Central Publisher Portal.
2. Mở trang quản lý user token tại `https://central.sonatype.com/usertoken`.
3. Chọn **Generate User Token**.
4. Đặt display name để nhận diện mục đích sử dụng, ví dụ `release-ci-production`.
5. Chọn expiration phù hợp với chính sách tổ chức.
6. Lưu cặp credentials trực tiếp vào secret manager được phê duyệt.
7. Đóng hộp thoại sau khi đã xác nhận nơi lưu an toàn.

Không chụp màn hình token, dán vào issue, chat, email thường, file README hoặc ghi vào ghi chú không được bảo vệ. Nếu đóng hộp thoại trước khi lưu, hãy tạo token thay thế theo quy trình Portal; không tìm token cũ trong log hoặc cố khôi phục từ lịch sử lệnh.

### 3.2. Quyền tối thiểu và thời hạn

- Tạo token riêng cho môi trường phát hành cần quản lý; tránh chia sẻ một token cá nhân giữa nhiều dự án và nhiều người.
- Đặt tên token gắn với workflow/môi trường để dễ xác định khi rà soát.
- Chọn thời hạn ngắn nhất mà lịch phát hành và quy trình gia hạn có thể đáp ứng.
- Chỉ cấp secret cho job phát hành từ tag/nhánh đã bảo vệ và môi trường CI đã được kiểm soát.
- Giới hạn người có thể xem, thay thế hoặc sử dụng secret trong CI.
- Lập lịch kiểm tra token sắp hết hạn; thử gia hạn trong môi trường kiểm soát trước khi token hiện tại hết hạn.

Token có thời hạn giúp giới hạn thời gian sử dụng nếu bị thất lạc. Nó không thay thế việc thu hồi token khi có sự cố hoặc loại bỏ secret khỏi các nơi đã sao chép.

## 4. Đưa token vào Maven mà không ghi trong POM

Central Publishing Maven Plugin dùng một `publishingServerId` để lấy credentials từ `settings.xml`. ID của server trong settings phải trùng với ID được cấu hình trong plugin. Sonatype hướng dẫn đặt username/password token trong phần `servers` của Maven settings, không đặt trong POM. Xem [Sonatype — Publishing by Using the Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/).

### 4.1. Cấu hình plugin trong POM

Ví dụ phần plugin (phiên bản chỉ minh họa theo tài liệu Sonatype hiện hành; hãy pin và nâng cấp có kiểm soát):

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
            </configuration>
        </plugin>
    </plugins>
</build>
~~~

POM chỉ chứa ID `central`, không chứa token username/password. POM là file được phân phối cùng artifact; mọi secret ghi ở đây có thể bị đưa vào source repository, POM phát hành, cache và bundle.

### 4.2. Cấu hình user-level `settings.xml`

Tạo hoặc cấu hình file Maven settings tại vị trí user-level, thường là `~/.m2/settings.xml`. Có thể tham chiếu biến môi trường bằng cú pháp Maven hỗ trợ:

~~~xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
    <servers>
        <server>
            <id>central</id>
            <username>${env.CENTRAL_TOKEN_USERNAME}</username>
            <password>${env.CENTRAL_TOKEN_PASSWORD}</password>
        </server>
    </servers>
</settings>
~~~

Các chuỗi `CENTRAL_TOKEN_USERNAME` và `CENTRAL_TOKEN_PASSWORD` là tên biến môi trường, không phải token mẫu. CI secret store cấp giá trị cho tiến trình Maven khi chạy job phát hành. File settings chỉ chứa tham chiếu biến môi trường; không chèn giá trị thật vào XML.

Ví dụ lệnh publish không truyền secret trên command line:

~~~bash
mvn -B -ntp deploy
~~~

Maven tìm server có ID `central` từ user settings và dùng credentials khi plugin cần upload. Lệnh không cần `-Dusername=...`, `-Dpassword=...` hoặc `-Dtoken=...`.

**Lưu ý về vị trí:** không đặt user settings trong thư mục được đóng gói hoặc upload làm CI artifact. Trên runner dùng một home riêng, hạn chế quyền đọc file và dọn file tạm sau job. Nếu pipeline tạo settings động, chỉ tạo XML có placeholder `${env...}`; không mở rộng secret vào nội dung file bằng lệnh `echo`/`Write-Output`.

### 4.3. Vì sao không dựa hoàn toàn vào mã hóa password của Maven?

Maven có cơ chế mã hóa password trong settings. Tuy nhiên, tài liệu Apache nêu rõ cơ chế mã hóa của Maven 3.x ở mức **obfuscation**, không chống được người có chủ đích truy cập dữ liệu mã hóa và file master. Nó không thay thế secret manager hoặc quyền truy cập file phù hợp. Nếu dùng Maven 3, coi file settings và settings-security như dữ liệu nhạy cảm; ưu tiên secret store của CI. Xem [Apache Maven — Password Encryption](https://maven.apache.org/guides/mini/guide-encryption.html).

Maven settings cũng hỗ trợ interpolation biến môi trường. Không cần đặt password thật vào lệnh `mvn --encrypt-password <secret>`; làm vậy có thể để lại giá trị trong shell history hoặc process arguments. Nếu buộc phải dùng tính năng mã hóa cục bộ, đọc hướng dẫn đúng phiên bản Maven và nhập theo cách tương tác được hỗ trợ, không truyền bí mật trực tiếp làm đối số.

## 5. Đưa token vào Gradle đúng cách

Tài liệu Sonatype hiện nêu **chưa có Gradle plugin chính thức** cho Central Publisher Portal; có các plugin cộng đồng như JReleaser và các lựa chọn khác. Vì vậy, cấu hình credential cụ thể phụ thuộc plugin publisher được dự án chọn. Không sao chép tên property hoặc DSL từ plugin này sang plugin khác. Xem [Sonatype — Publishing by Using a Gradle Plugin](https://central.sonatype.org/publish/publish-portal-gradle/).

Dù dùng plugin nào, các nguyên tắc sau vẫn áp dụng:

- Lấy giá trị từ secret store của CI hoặc credential store phù hợp.
- Dùng `providers.environmentVariable()` hoặc API credentials mà plugin/Gradle hỗ trợ để đọc giá trị theo cách trì hoãn.
- Không hard-code token trong `build.gradle(.kts)`, `settings.gradle(.kts)` hay version catalog.
- Không truyền token qua `-P`, `-D` hoặc đối số task.
- Không in biến môi trường, token, Authorization header hoặc object chứa credentials.
- Không đọc secret ở configuration phase rồi giữ chuỗi thật trong task field nếu có thể dùng Provider/lazy property.

Ví dụ cách lấy biến môi trường trong Kotlin DSL:

~~~kotlin
val centralTokenUsername =
    providers.environmentVariable("CENTRAL_TOKEN_USERNAME")

val centralTokenPassword =
    providers.environmentVariable("CENTRAL_TOKEN_PASSWORD")
~~~

Đây mới là hai Provider, chưa phải cấu hình hoàn chỉnh cho một publisher plugin cụ thể. Ánh xạ chúng vào đúng thuộc tính credentials theo tài liệu của plugin đã chọn. Không gọi `get()` quá sớm trong giai đoạn cấu hình rồi gán chuỗi bí mật trực tiếp vào task state.

Ví dụ repository Maven thông thường trong Gradle có thể dùng `PasswordCredentials` hoặc `HttpHeaderCredentials` tùy giao thức. Cấu hình đó **không tự biến `maven-publish` thành Central Portal publisher**; nó chỉ minh họa cách Gradle cung cấp credentials cho một repository được bảo vệ. Hãy dùng hướng dẫn plugin Central Portal cụ thể cho thao tác publish.

### 5.1. Bảo vệ Gradle User Home và Configuration Cache

Gradle có thể lưu `gradle.properties` ở project hoặc Gradle User Home. Nội dung chứa token trong các file này là plain text đối với tiến trình/người dùng có quyền đọc file. Không commit project-level `gradle.properties` có secret. Nếu dùng file cục bộ, giới hạn quyền đọc; trên POSIX, ví dụ `chmod 600` cho file và `chmod 700` cho thư mục home phù hợp.

Gradle Configuration Cache có mã hóa dữ liệu trên đĩa, nhưng nếu code build lấy giá trị secret quá sớm rồi giữ trong task state, giá trị plaintext vẫn có thể được lưu bên trong cache đã mã hóa. Gradle khuyến nghị dùng Provider/lazy wiring và giới hạn quyền đọc cache cùng khóa mã hóa. Daemon Gradle là tiến trình JVM sống lâu, có thể giữ dữ liệu trong bộ nhớ sau build; runner CI nên dùng Gradle User Home riêng cho từng job hoặc không tái sử dụng daemon qua các ranh giới tin cậy. Xem [Gradle — Securing the Build Tool](https://docs.gradle.org/current/userguide/securing_build_tool.html) và [Configuration Cache Requirements](https://docs.gradle.org/current/userguide/configuration_cache_requirements.html).

## 6. Cấp secret trong CI theo đúng phạm vi job

Secret chỉ nên được cấp cho bước thực sự cần publish. Không đặt token ở cấp workflow hoặc toàn bộ job nếu các bước checkout, test, lint và đóng gói không cần truy cập nó.

Ví dụ GitHub Actions dưới đây minh họa cấu trúc cho một job Maven. Các secret có tên `CENTRAL_TOKEN_USERNAME` và `CENTRAL_TOKEN_PASSWORD` cần được tạo trong GitHub Environment `maven-central-release`. File settings chỉ chứa tham chiếu biến môi trường, không ghi giá trị secret:

~~~yaml
name: Publish to Maven Central

on:
  push:
    tags:
      - "v*"

jobs:
  publish:
    runs-on: ubuntu-latest
    environment: maven-central-release
    permissions:
      contents: read

    steps:
      - uses: actions/checkout@v4

      - name: Set up JDK
        uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: "17"

      - name: Configure Maven settings
        shell: bash
        run: |
          install -d -m 700 "$HOME/.m2"
          cat > "$HOME/.m2/settings.xml" <<'EOF'
          <settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
            <servers>
              <server>
                <id>central</id>
                <username>${env.CENTRAL_TOKEN_USERNAME}</username>
                <password>${env.CENTRAL_TOKEN_PASSWORD}</password>
              </server>
            </servers>
          </settings>
          EOF
          chmod 600 "$HOME/.m2/settings.xml"

      - name: Publish
        shell: bash
        env:
          CENTRAL_TOKEN_USERNAME: ${{ secrets.CENTRAL_TOKEN_USERNAME }}
          CENTRAL_TOKEN_PASSWORD: ${{ secrets.CENTRAL_TOKEN_PASSWORD }}
        run: mvn -B -ntp deploy

      - name: Remove temporary Maven settings
        if: always()
        shell: bash
        run: rm -f "$HOME/.m2/settings.xml"
~~~

Đây là ví dụ minh họa; trước khi dùng, cần pin action theo SHA được tổ chức phê duyệt và áp dụng quy tắc bảo vệ tag/environment phù hợp. Có thể tách bước tạo settings và publish vào cùng một bước có secret scope hẹp hơn nếu chính sách CI hỗ trợ. Quan trọng là không in file settings, không dùng `set -x`, không upload thư mục home hoặc `.m2` như artifact.

Các nguyên tắc với CI:

- Chỉ job release từ tag/branch được bảo vệ mới nhận secret publish.
- Pull request từ fork và workflow không tin cậy không được nhận publishing token.
- Dùng Environment protection/reviewer nếu nền tảng CI hỗ trợ.
- Cấp token ở bước publish, không cấp cho job chạy test từ mã nguồn bên ngoài.
- Không cache thư mục chứa settings, `gradle.properties`, file secret hoặc cấu hình publisher có thông tin xác thực.
- Không upload log debug, workspace snapshot hoặc home directory khi job kết thúc.

GitHub Actions có cơ chế redaction cho secret đã đăng ký, nhưng tài liệu cũng khuyến nghị tránh đưa secret qua command-line và cảnh báo redaction không bao phủ mọi dạng dữ liệu. Nếu cần che một giá trị nhạy cảm khác không được khai báo là GitHub Secret, `::add-mask::` phải được gọi trước khi giá trị xuất hiện trong log. Không xem masking là lý do để in secret. Xem [GitHub Actions — Using secrets](https://docs.github.com/en/actions/how-tos/write-workflows/choose-what-workflows-do/use-secrets).

## 7. Lệnh chẩn đoán không được làm lộ token

Khi publish thất bại, phản xạ thường gặp là bật log chi tiết, in environment hoặc hiển thị settings. Đây là thời điểm token dễ bị lộ nhất.

### 7.1. Các thao tác cần tránh

| Thao tác | Rủi ro |
| --- | --- |
| `mvn -Dcentral.password=... deploy` | Secret xuất hiện trong history, process arguments và có thể trong log |
| `./gradlew -PcentralToken=... publish` | Secret nằm trong command-line arguments |
| `curl -H "Authorization: Bearer ..." --verbose ...` | Header xác thực có thể được in ra console/log |
| `echo "$CENTRAL_TOKEN"` hoặc `printenv` | In trực tiếp secret hoặc toàn bộ môi trường |
| `cat ~/.m2/settings.xml` / `Get-Content settings.xml` | Hiển thị credentials hoặc cấu hình nhạy cảm |
| `set -x`, PowerShell transcript hoặc command tracing | Có thể ghi lại lệnh đã mở rộng biến |
| `./gradlew --debug` | Gradle cảnh báo DEBUG có thể lộ environment variables và repository credentials |
| `mvn -X` khi đang có secret | Tăng lượng chi tiết cấu hình/transport cần rà soát trước khi chia sẻ |
| Upload toàn bộ log/build directory để nhờ hỗ trợ | Có thể gửi kèm settings, cache, request header hoặc file tạm |

Gradle công bố rõ rằng DEBUG log có thể chứa environment variables, private repository credentials và publishing credentials; redaction của CI không tuyệt đối. Vì vậy, không bật `--debug` trên job công khai hoặc job có quyền publish chỉ để thử vận may. Xem [Gradle — Logging Sensitive Information](https://docs.gradle.org/current/userguide/logging.html).

### 7.2. Cách chẩn đoán an toàn hơn

1. Bắt đầu bằng log mặc định hoặc mức `INFO` nếu cần; không bật DEBUG trước khi đánh giá rủi ro.
2. Kiểm tra mã lỗi HTTP, deployment ID, server ID và tên task mà không in giá trị credentials.
3. Xác nhận biến môi trường có tồn tại bằng kiểm tra boolean/độ dài nếu chính sách cho phép; không in giá trị, không in một phần token để "xem có đúng không".
4. Kiểm tra `publishingServerId` có khớp `<server><id>` trong Maven settings không.
5. Kiểm tra secret có được cấp vào đúng job/environment, chưa hết hạn và không rỗng; thao tác trên UI secret store thay vì in ra console.
6. Nếu cần gửi log cho người khác, tạo bản đã rà soát và loại bỏ Authorization header, token username/password, URL có credential, environment dump và file cấu hình.
7. Dùng deployment ID hoặc thông báo lỗi đã được Portal trả về để tra cứu trạng thái, không cần chia sẻ token.

Đừng dùng phép kiểm tra như `echo $TOKEN | wc -c` trên log công khai nếu nó không thực sự cần thiết; độ dài cũng có thể là thông tin không cần công bố. Một kiểm tra có/không như `test -n "$CENTRAL_TOKEN_PASSWORD"` chỉ trả kết quả boolean và an toàn hơn, nhưng vẫn cần tránh shell tracing.

## 8. Ngăn token lọt vào gói artifact và file phân phối

Maven Central bundle thường chứa POM, JAR, sources/Javadoc và chữ ký/checksum. Token publish không phải thành phần của bundle. Nó chỉ cần tồn tại trong môi trường tiến trình upload.

Các lỗi cấu hình có thể đưa secret vào artifact:

- Đặt `settings.xml`, `.env`, `gradle.properties` hoặc file cấu hình có token bên trong thư mục `src/main/resources`.
- Dùng `maven-resources-plugin`, assembly, shade hoặc task Copy gom toàn bộ workspace thay vì chọn đúng file.
- Tạo file `release.properties`, `debug.txt`, `env.txt` hoặc dump request trong `target/` hay `build/`, sau đó đóng gói thư mục đó.
- Đưa `~/.m2`, `~/.gradle`, cache, logs hoặc home directory vào CI artifact.
- Đóng gói settings hoặc token trong Docker image layer, build context hoặc distribution ZIP.
- Ghi credentials vào generated POM, Gradle Module Metadata, manifest, build-info hoặc metadata của publication.

### 8.1. Giữ secret ngoài vùng staging

Nên giữ credentials ở secret store, environment của job hoặc user-level settings bên ngoài project. Maven Central plugin có staging/output directory để tạo bundle; cấu hình đó chỉ nên chứa artifact dự kiến. Không đặt file settings hoặc `.env` trong staging directory.

Với Gradle, chỉ đưa file cần phân phối vào `jar`, `sourcesJar`, `javadocJar`, `distribution` hoặc publication. Không dùng `from(projectDir)` hay copy toàn bộ thư mục project một cách không kiểm soát.

### 8.2. Kiểm tra nội dung trước khi upload

Trước khi upload, kiểm tra danh sách file trong bundle:

~~~bash
jar tf target/vector-core-1.2.0.jar
unzip -l target/central-bundle.zip
~~~

Các lệnh này liệt kê nội dung để rà soát. Tìm những tên file không nên xuất hiện như:

~~~text
settings.xml
gradle.properties
.env
*.log
*.dump
*.tmp
credentials*
secrets*
~~~

Tên file chỉ là dấu hiệu ban đầu; secret có thể bị ghi vào một file có tên hoàn toàn bình thường như `application.properties`, `pom.xml` hoặc `META-INF/MANIFEST.MF`. Cần dùng secret-scanning tool được tổ chức phê duyệt trên source, staging directory và bundle trước khi upload. Cấu hình scanner để báo tên file/vị trí đã che giá trị, không in token đầy đủ. Không truyền giá trị token thật làm đối số `grep` hoặc lệnh scan nếu việc đó khiến nó xuất hiện trong process list hoặc log.

Sau khi tạo bundle, chỉ upload khi:

- Không có settings/credential file ngoài dự kiến.
- Không có token, Authorization header hoặc dữ liệu môi trường trong POM, manifest, resource và metadata.
- Log không bị đóng gói vào artifact.
- Danh sách file khớp với thành phần release dự kiến.
- Secret scanner không phát hiện giá trị nhạy cảm.

## 9. Đặc biệt lưu ý khi gọi Publisher API trực tiếp

Central Publisher API xác thực bằng user token. Tài liệu API mô tả cách ghép username và password rồi Base64-encode để tạo giá trị dùng trong Authorization header. **Base64 chỉ là encoding, không phải mã hóa bảo mật**; bất kỳ ai lấy được chuỗi đã encode đều có thể giải mã cặp credentials gốc. Xem [Sonatype — Portal Publisher API](https://central.sonatype.org/publish/publish-portal-api/).

Do đó:

- Không đưa chuỗi `Bearer ...` thật vào shell command hoặc file script.
- Không dùng `curl --verbose` khi request chứa Authorization header.
- Không log HTTP request headers hoặc cấu hình HTTP client ở chế độ wire/debug.
- Không lưu chuỗi Base64 vào POM, `gradle.properties`, file artifact hoặc workflow output.
- Đọc token từ secret store/environment vào HTTP client trong tiến trình, cấu hình logger loại bỏ Authorization header và chỉ ghi status/deployment ID.
- Nếu dùng một wrapper script, review để chắc chắn script không echo command hoặc in header khi lỗi.

Tài liệu API có thể dùng ví dụ `curl` để giải thích giao thức; khi áp dụng vào CI, phải thay bằng cách cấp secret an toàn và tắt logging header. Không copy nguyên lệnh minh họa có token vào lịch sử terminal.

## 10. Xử lý khi token đã bị lộ

Khi nghi ngờ token xuất hiện trong log, command history, artifact hoặc cache, hãy xem đó là sự cố credential. Xóa dòng log hoặc file bị lộ không làm token cũ mất hiệu lực.

Quy trình phản ứng:

1. **Dừng sử dụng token nghi bị lộ.** Tạm ngừng job publish nếu cần để tránh token tiếp tục được dùng.
2. **Thu hồi/disable token theo khả năng quản lý trong Central Portal** hoặc liên hệ Central Support nếu không thể thu hồi trực tiếp. Không chờ xác minh có ai đã sử dụng hay chưa.
3. **Tạo token thay thế** với display name, expiration và quyền cần thiết; lưu trực tiếp vào secret manager.
4. **Cập nhật CI secret store** và xác nhận job publish dùng token mới. Không dán token mới vào issue hoặc log để kiểm tra.
5. **Rà soát dấu vết:** workflow logs, audit trail khả dụng, deployment history, artifact storage, build scans, cache, shell history và các bản backup liên quan.
6. **Xử lý bản sao đã lộ:** hạn chế quyền truy cập/xóa log hoặc artifact theo chính sách retention, thông báo chủ sở hữu hệ thống và ghi nhận phạm vi ảnh hưởng.
7. **Xác minh lại pipeline:** chạy kiểm tra không in secret, rà soát artifact và log sau khi thay token.
8. **Ghi nhận sự cố:** thời điểm phát hiện, nơi lộ, token nào bị ảnh hưởng theo tên định danh (không ghi giá trị), hành động thu hồi và kết quả kiểm tra.

Nếu token bị đưa vào artifact đã upload lên Central, cần xử lý đồng thời credential và artifact theo quy trình hỗ trợ/chính sách của Central; không mặc định có thể sửa hoặc ghi đè một release đã công bố. Token bị lộ cần được thay thế ngay cả khi artifact sau đó được gỡ khỏi nơi lưu trữ khác.

## 11. Checklist bảo vệ token trong pipeline

**Trước khi cấp token**

- [ ] Token được tạo từ Central Portal, có tên và expiration phù hợp.
- [ ] Token được lưu trực tiếp vào secret manager.
- [ ] Không lưu token trong ticket, chat, email thường hoặc file trong repository.
- [ ] Quyền đọc secret chỉ cấp cho người và workflow cần thiết.

**Trước khi chạy publish**

- [ ] Job chỉ chạy từ tag/branch release được bảo vệ.
- [ ] Secret chỉ được cấp cho bước publish.
- [ ] Maven dùng `settings.xml` user-level và `publishingServerId` khớp server ID.
- [ ] Gradle dùng API credential của publisher plugin đã chọn và Provider/lazy access.
- [ ] Không truyền token bằng `-D`, `-P`, `--password` hoặc HTTP header trên command line.
- [ ] Không bật `set -x`, `mvn -X`, Gradle `--debug` hay log HTTP wire khi có secret.
- [ ] Không có bước in environment, settings hoặc credentials.

**Trước khi upload bundle**

- [ ] Token nằm ngoài staging directory và thư mục artifact.
- [ ] POM, JAR, sources/Javadoc, manifest và metadata không chứa token.
- [ ] Không đóng gói `.env`, `settings.xml`, `gradle.properties`, logs, cache hoặc dump.
- [ ] Secret scanner đã kiểm tra source và bundle; báo cáo không hiển thị giá trị bí mật.
- [ ] Chỉ lưu artifact/log đã được rà soát vào CI artifacts.

**Sau khi release**

- [ ] Log và artifact được lưu theo retention policy.
- [ ] Không lưu token trong cache hoặc output dùng chung.
- [ ] Token có kế hoạch hết hạn/thay thế.
- [ ] Quy trình thu hồi và cập nhật secret đã được nhóm release biết rõ.

## 12. Bài tập thực hành và câu hỏi tự kiểm tra

**Bài tập.** Một nhóm có Maven project dùng `central-publishing-maven-plugin`. Pipeline hiện tại gọi:

~~~bash
mvn deploy -Dcentral.username=USERNAME -Dcentral.password=PASSWORD -X
~~~

Giá trị `PASSWORD` được thay bằng token thật trong CI. Job sau đó upload toàn bộ thư mục `target/` thành artifact để lưu lại.

Hãy sửa thiết kế:

1. Chuyển credentials sang user-level `settings.xml` với `<server><id>central</id>...`.
2. Dùng tên biến môi trường trong settings thay vì chèn token vào XML.
3. Lưu hai biến vào CI secret store và chỉ cấp cho bước publish.
4. Bỏ `-D` chứa credentials và bỏ `-X`.
5. Giới hạn artifact upload chỉ còn các báo cáo đã rà soát, không upload toàn bộ staging/log/settings.
6. Liệt kê bundle và chạy secret scan trước khi upload.
7. Mô tả cách thu hồi và thay token nếu một log cũ đã chứa giá trị thật.

**Câu 1.** Vì sao không nên truyền Central token qua `-Dtoken=...` hoặc `-Ptoken=...`?

**Đáp án:** Giá trị có thể xuất hiện trong shell history, process arguments, log và dữ liệu chẩn đoán. Hãy dùng secret store/environment và API credential phù hợp của Maven/Gradle.

**Câu 2.** CI đã tự động mask secret. Có thể bật Gradle `--debug` và in environment để chẩn đoán không?

**Đáp án:** Không. Gradle cảnh báo DEBUG có thể hiển thị environment variables và repository credentials; masking không đảm bảo che mọi dạng dữ liệu hoặc mọi biến thể của secret.

**Câu 3.** Token được lưu trong `~/.m2/settings.xml`, vậy nó có thể bị đưa vào JAR không?

**Đáp án:** Không tự động, vì user settings nằm ngoài project. Nhưng nếu pipeline copy home directory, staging nhầm file hoặc dùng đường dẫn settings trong project rồi đóng gói toàn bộ workspace, token có thể lọt vào artifact. Cần giữ settings ngoài staging và kiểm tra bundle.

**Câu 4.** Base64-encode cặp username/password thành Bearer token có khiến nó an toàn để ghi log không?

**Đáp án:** Không. Base64 chỉ chuyển biểu diễn, không mã hóa; người có chuỗi đó có thể giải mã credentials. Không log Authorization header.

**Câu 5.** POM không có token nhưng `central-bundle.zip` chứa file `settings.xml`. Release có thể coi là an toàn không?

**Đáp án:** Không. Bundle là dữ liệu phát hành có thể được chia sẻ và lưu trữ; phải kiểm tra file settings và mọi nội dung nhạy cảm trước upload. Nếu chứa credentials, dừng upload và xử lý token nếu đã bị lộ.

**Câu 6.** Khi token đã xuất hiện trong log public, xóa log có đủ không?

**Đáp án:** Không. Token có thể đã được sao chép hoặc cache. Cần thu hồi/disable token, tạo token thay thế, cập nhật secret store, rà soát các bản sao và lịch sử deployment, rồi xác minh lại pipeline.

---

## Tài liệu tham khảo chính thức

- [Sonatype — Generating a Portal Token for Publishing](https://central.sonatype.org/publish/generate-portal-token/)
- [Sonatype — Publishing by Using the Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/)
- [Sonatype — Publishing by Using a Gradle Plugin](https://central.sonatype.org/publish/publish-portal-gradle/)
- [Sonatype — Portal Publisher API](https://central.sonatype.org/publish/publish-portal-api/)
- [Apache Maven — Password Encryption](https://maven.apache.org/guides/mini/guide-encryption.html)
- [Gradle — Logging and Output](https://docs.gradle.org/current/userguide/logging.html)
- [Gradle — Securing the Build Tool](https://docs.gradle.org/current/userguide/securing_build_tool.html)
- [Gradle — Configuration Cache Requirements](https://docs.gradle.org/current/userguide/configuration_cache_requirements.html)
- [GitHub Actions — Using secrets](https://docs.github.com/en/actions/how-tos/write-workflows/choose-what-workflows-do/use-secrets)

**Nguyên tắc áp dụng:** Token chỉ nên tồn tại trong secret store và tiến trình publish cần nó. Đừng đưa giá trị vào command line, log, build scan, file cấu hình được commit hoặc bundle phát hành. Hãy cấp secret trong phạm vi job hẹp, kiểm tra artifact trước upload và thay token ngay khi nghi ngờ bị lộ.

