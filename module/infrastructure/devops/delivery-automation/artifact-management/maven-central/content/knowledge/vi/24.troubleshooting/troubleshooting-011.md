# Chuẩn bị bản tái hiện lỗi và log đã che bí mật

Khi gặp lỗi trong quá trình build, ký hoặc phát hành thư viện JVM lên Maven Central, một dòng thông báo như HTTP 401, Non-resolvable parent POM hay deployment FAILED thường chưa đủ để xác định nguyên nhân. Người xử lý cần biết lệnh nào đã chạy, ở thư mục nào, với phiên bản công cụ nào, request nào thất bại và trạng thái deployment tại thời điểm đó.

Một báo cáo sự cố tốt phải giúp người khác tái hiện được vấn đề bằng một ví dụ nhỏ, có thể kiểm tra và không làm lộ credentials. Mục tiêu là **giữ lại bằng chứng kỹ thuật cần thiết, loại bỏ bí mật trước khi chia sẻ và không lặp lại thao tác publish có tác động chỉ để lấy thêm log**.

## 1. Bản tái hiện lỗi cần trả lời điều gì?

Một bản tái hiện hữu ích trả lời được sáu câu hỏi:

1. **Điều gì đã xảy ra?** Mô tả hành vi thực tế và kết quả mong đợi.
2. **Xảy ra ở đâu?** Maven hay Gradle, module nào, task/goal nào, repository/endpoint nào.
3. **Xảy ra khi nào?** Thời điểm kèm múi giờ, CI run, deployment ID hoặc request ID.
4. **Điều kiện nào gây lỗi?** Commit, GAV, version công cụ, cấu hình liên quan và bước trước lỗi.
5. **Có thể tái hiện thế nào?** Lệnh tối thiểu, input cần thiết và kết quả quan sát được.
6. **Bằng chứng nào xác nhận?** Stack trace, HTTP status/body đã che bí mật, dependency tree, Validation Results hoặc checksum.

Không cần gửi toàn bộ repository hoặc toàn bộ thư mục home của runner. Bản tái hiện nên chứa phần nhỏ nhất đủ làm lỗi xuất hiện.

## 2. Phân loại lỗi trước khi thu thập log

Xác định lỗi thuộc nhóm nào để chọn đúng bằng chứng:

| Nhóm | Ví dụ | Bằng chứng ưu tiên |
| --- | --- | --- |
| Build/model | POM sai, parent không resolve, plugin goal lỗi | Lệnh build, stack trace, effective POM đã rà soát, dependency tree |
| Dependency resolution | HTTP 404/401, checksum mismatch, version conflict | GAV, repository host, dependency tree, verification error, thời điểm |
| Signing | Không tìm thấy key, sai passphrase, chữ ký không khớp | Phiên bản GPG/plugin, key fingerprint công khai, lỗi đã che bí mật |
| Upload/authentication | HTTP 400/401/403/429, timeout | Method, endpoint đã bỏ token/query bí mật, HTTP status, request ID, response body đã lọc |
| Portal validation | Deployment FAILED, thiếu metadata/classifier/signature | Deployment ID, GAV/PURL, errors, Validation Results, danh sách file bundle |
| Publish/visibility | PUBLISHING kéo dài, PUBLISHED nhưng chưa tải được | Deployment ID/state, thời điểm, URL artifact, HTTP status và Central Status |
| Consumer resolution | Consumer không resolve được POM/JAR | POM consumer tối thiểu, GAV, repository, local cache sạch, dependency tree |

Phân biệt lỗi của request API với trạng thái deployment. Ví dụ status endpoint có thể trả HTTP 200 nhưng deploymentState là FAILED. Khi đó request truy vấn thành công, còn lần phát hành vẫn thất bại.

## 3. Ghi lại môi trường và lệnh đã gây lỗi

Trước khi chạy lại, ghi lại:

- Hệ điều hành, kiến trúc runner và loại môi trường (local, container hay CI).
- JDK vendor/version và JAVA_HOME đã được che đường dẫn cá nhân nếu cần.
- Maven Wrapper/Gradle Wrapper version và phiên bản runtime thực tế.
- Phiên bản plugin liên quan: compiler, deploy/publish, signing, Nexus compatibility hoặc plugin Portal.
- Git commit SHA, tag, branch và module bị lỗi.
- GAV/PURL và publishing type nếu có deployment.
- Repository host/endpoint, không kèm username/password/token.
- Thời điểm bắt đầu/kết thúc kèm UTC offset.
- Lệnh chính xác, thư mục chạy và exit code.

Ví dụ ghi lệnh:

~~~text
Working directory: project-root/
Command: ./mvnw -B -ntp -e -pl library-api -am verify
Exit code: 1
OS: Ubuntu Linux x86_64
JDK: Eclipse Temurin 17.0.x
Maven Wrapper: 3.9.x
Git commit: 4f9a6d2...
Failure phase: validate
Timestamp: 2026-11-30T08:42:17Z
~~~

Các giá trị version và commit trong ví dụ chỉ minh họa. Ghi đúng giá trị thực tế của lần lỗi, không ghi giá trị dự kiến hoặc giá trị lấy từ máy khác.

Không dùng lệnh in toàn bộ environment như env, printenv hoặc Get-ChildItem Env: để tạo bằng chứng. Những lệnh này có thể xuất ra publishing token, repository password, signing passphrase hoặc biến bí mật khác.

## 4. Tạo thư mục case tối thiểu

Một case có thể được tổ chức như sau:

~~~text
case-central-publish-2026-11-30/
├── README.md
├── environment-redacted.txt
├── command.txt
├── failure.log.redacted
├── response-redacted.json
├── deployment/
│   ├── deployment-summary.json
│   └── validation-results.txt
├── project/
│   ├── pom-minimal.xml
│   ├── settings-excerpt-redacted.xml
│   ├── build.gradle.kts
│   └── gradle.properties.example
├── diagnostics/
│   ├── dependency-tree.txt
│   ├── effective-pom-redacted.xml
│   └── artifact-list.txt
└── checksums/
    └── files.sha256
~~~

Chỉ tạo những tệp liên quan đến lỗi. Ví dụ lỗi không liên quan Gradle thì không cần build.gradle.kts; lỗi Portal validation không nhất thiết cần effective POM của một consumer project.

Không đưa các tệp sau vào case chia sẻ:

- settings.xml hoặc gradle.properties nguyên bản có credentials.
- .env, file chứa biến môi trường hoặc bản dump toàn bộ CI secrets.
- PGP private key, keystore, passphrase, access token hay publisher token.
- Toàn bộ ~/.m2, ~/.gradle, credential store hoặc thư mục home của runner.
- Cache build chứa file cấu hình/credential không được rà soát.
- Log runner/debug nguyên bản chưa được kiểm tra.

Giữ bản log gốc trong kho nội bộ có phân quyền theo chính sách của tổ chức nếu cần điều tra sâu. Tạo bản đã che bí mật riêng để chia sẻ; không sửa bằng chứng gốc rồi coi đó là bản nguyên thủy.

## 5. Thu thập log Maven theo mức cần thiết

Bắt đầu bằng log batch và stack trace:

~~~bash
./mvnw -B -ntp -e verify
~~~

- -B chạy không tương tác, phù hợp CI.
- -ntp tắt tiến trình tải transfer progress làm log dễ đọc hơn.
- -e in stack trace của exception.

Nếu lỗi chưa rõ, chạy lại đúng goal trong môi trường cô lập với mức debug:

~~~bash
./mvnw -B -ntp -e -X verify
~~~

Mức -X tạo lượng log lớn và có thể làm lộ thông tin môi trường, repository hoặc cấu hình plugin. Chỉ bật khi thật sự cần, lưu trong khu vực hạn chế truy cập và rà soát kỹ trước khi chia sẻ.

Với lỗi dependency, bổ sung:

~~~bash
./mvnw -B -ntp dependency:tree -Dverbose
~~~

Với lỗi POM/model, có thể tạo effective POM:

~~~bash
./mvnw -B -ntp help:effective-pom -Doutput=effective-pom.xml
~~~

Effective POM có thể chứa URL repository nội bộ, property hoặc thông tin cấu hình nhạy cảm. Rà soát và che các trường cần thiết trước khi đưa vào case. Không đính kèm settings.xml hoặc effective-settings nguyên bản.

Không chạy lại deploy/release goal trên GAV production chỉ để thu thập log. Nếu lỗi xảy ra ở bước upload, trước tiên kiểm tra deployment hiện có và dùng một version thử nghiệm riêng cho lần tái hiện có tác động.

## 6. Thu thập log Gradle theo mức cần thiết

Bắt đầu bằng stack trace:

~~~bash
./gradlew publishToMavenLocal --stacktrace
~~~

Thay task bằng task thực tế gây lỗi. Với lỗi publish Central, không chạy lại task upload vào production chỉ để lấy thêm log.

Nếu cần hiểu thứ tự task hoặc dependency resolution, dùng --info:

~~~bash
./gradlew publishToMavenLocal --stacktrace --info
~~~

Chỉ bật --debug khi đã đánh giá rủi ro và có thể lưu log trong khu vực hạn chế. Gradle cảnh báo DEBUG có thể ghi ra environment variables, credentials của private repository, build cache hoặc plugin publishing. Log DEBUG không nên được tải lên issue công khai hay gửi nguyên bản cho bên ngoài.

Khi dependency resolution thất bại, bổ sung:

~~~bash
./gradlew dependencyInsight \
  --dependency runtime-api \
  --configuration runtimeClasspath
~~~

Với lỗi cấu hình task, lấy phần Where, What went wrong, Try và Exception is trong báo cáo Gradle. Ghi lại tên task và project path chính xác; tránh chỉ gửi một dòng BUILD FAILED.

Build Scan có thể chứa stack trace, console log, task timeline, test result và thông tin môi trường. Trước khi tạo hoặc chia sẻ scan, kiểm tra chính sách dữ liệu và quyền truy cập của tổ chức; không mặc định rằng đường dẫn scan có thể công khai an toàn.

## 7. Lấy bằng chứng từ Central Publisher Portal

Với lỗi release, ghi lại các thông tin không bí mật:

- Deployment ID và deployment name.
- Namespace, GAV/PURL và version.
- Publishing type: USER_MANAGED hoặc AUTOMATIC.
- Deployment state và timestamp khi truy vấn.
- HTTP status của request upload/status/publish.
- Request/correlation ID nếu response có cung cấp.
- Response body đã che bí mật, gồm errors nếu deployment FAILED.
- Validation Results trong Central Portal.
- Tên bundle và SHA-256 của bundle đã upload.
- Plugin/version và đoạn cấu hình publish đã loại credentials.

Status API:

~~~text
POST https://central.sonatype.com/api/v1/publisher/status?id=<deploymentId>
~~~

Khi gửi response cho người khác, giữ deploymentId, deploymentState, purls và nội dung lỗi hữu ích. Loại bỏ Authorization header, token, dữ liệu cá nhân hoặc thông tin nội bộ không liên quan.

Nếu upload request timeout trước khi nhận deployment ID, không lập tức upload lại cùng bundle. Tìm deployment theo tên, namespace và thời điểm trên Portal; khi tìm được, ghi lại ID rồi tiếp tục theo dõi. Việc upload lại mù quáng có thể tạo deployment trùng.

### Không xóa deployment FAILED cần điều tra

Nếu đang cần Central Support điều tra deployment FAILED, giữ deployment và cung cấp deployment ID. Các tệp gắn với deployment có thể hữu ích cho hỗ trợ. Không drop chỉ để dọn giao diện trước khi lưu bằng chứng hoặc khi chưa xác định đối tượng cần drop.

## 8. Nhận diện dữ liệu bí mật trong log

Trước khi chia sẻ, tìm và rà soát ít nhất các nhóm sau:

| Loại dữ liệu | Dạng thường gặp | Cách xử lý |
| --- | --- | --- |
| HTTP authorization | Authorization: Basic ..., Authorization: Bearer ... | Thay toàn bộ credential bằng [REDACTED] |
| Central Portal token | Token username/password hoặc Base64(username:password) | Che toàn bộ giá trị; không gửi token mã hóa |
| Repository credentials | username/password trong settings, Gradle properties hoặc URL | Che username nếu định danh nội bộ và luôn che password |
| API key/access token | apiKey, access_token, token, secret | Che giá trị, giữ tên trường nếu hữu ích |
| Signing secret | PGP private key block, passphrase, keystore password | Loại bỏ hoàn toàn; không gửi file khóa riêng |
| Environment | CENTRAL_AUTH, OSSRH_PASSWORD, GPG_PASSPHRASE và giá trị tương tự | Không xuất toàn bộ environment; che giá trị cụ thể |
| URL có credentials | https://user:password@host/path | Giữ scheme/host/path cần thiết, bỏ user:password |
| Query parameter nhạy cảm | ?token=..., ?password=..., ?key=... | Che giá trị parameter |
| Dữ liệu nội bộ | hostname, proxy, IP, đường dẫn home, email nội bộ | Đánh giá theo chính sách; thay bằng placeholder nhất quán nếu cần |

Các bí mật có thể xuất hiện ở nhiều dạng: plain text, Base64, URL-encoded, JSON/XML, dòng lệnh, stack trace hoặc biến môi trường. Che chuỗi token gốc chưa chắc che được dạng đã mã hóa hoặc bản sao ở nơi khác.

## 9. Ví dụ trước và sau khi che bí mật

Ví dụ log chưa an toàn:

~~~text
Authorization: Bearer eyJhbGciOi...
server password: actual-publisher-token
https://publisher:secret-value@repo.internal.example/maven/
GPG_PASSPHRASE=actual-passphrase
~~~

Bản chia sẻ đã che:

~~~text
Authorization: Bearer [REDACTED]
server password: [REDACTED]
https://[REDACTED]@repo.internal.example/maven/
GPG_PASSPHRASE=[REDACTED]
~~~

Ví dụ JSON response:

~~~json
{
  "deploymentId": "28570f16-da32-4c14-bd2e-c1acc0782365",
  "deploymentState": "FAILED",
  "errors": [
    {
      "message": "Missing required metadata in artifact POM"
    }
  ],
  "authorization": "[REDACTED]"
}
~~~

Deployment ID và lỗi validation được giữ lại vì chúng giúp tra cứu sự cố. Authorization được che. Nếu lỗi hoặc payload có email, URL nội bộ hoặc dữ liệu khách hàng không cần thiết, tiếp tục loại bỏ hoặc thay bằng placeholder.

### Dùng placeholder nhất quán

Khi nhiều dòng tham chiếu cùng một giá trị, dùng cùng placeholder:

~~~text
Repository host: [REPO_HOST_1]
Server id: central
Request endpoint: https://[REPO_HOST_1]/api/v1/publisher/upload
Authorization: Bearer [CENTRAL_TOKEN_REDACTED]
~~~

Nhờ vậy người đọc vẫn hiểu các dòng liên quan cùng một repository hoặc token mà không biết giá trị thật.

## 10. Không dựa hoàn toàn vào tính năng mask của CI

Một số CI có chức năng che secret trong log. Ví dụ GitHub Actions hỗ trợ lệnh add-mask để đánh dấu một giá trị cần che. Tuy nhiên, masking chỉ là lớp bảo vệ bổ sung:

- Đăng ký giá trị cần mask trước khi nó có thể xuất hiện trong log.
- Không echo secret để “kiểm tra” masking.
- Mask thường dựa trên chuỗi đã đăng ký; biến thể đã mã hóa hoặc cắt đoạn có thể không được che.
- Không giả định log tải xuống, artifact, test report hoặc Build Scan cũng được mask như console.
- Rà soát file được upload làm artifact riêng biệt.

Ví dụ GitHub Actions:

~~~yaml
- name: Register a generated secret for masking
  shell: bash
  env:
    TEMP_SECRET: SECRET_INJECTED_BY_CI
  run: |
    echo "::add-mask::$TEMP_SECRET"
    ./ci/run-private-step.sh
~~~

Không in TEMP_SECRET ra log. Nếu secret đã được xuất hiện trong log công khai, masking sau đó không làm bản log cũ biến mất.

## 11. Mẫu script che log để tạo bản chia sẻ

Có thể dùng một bộ lọc tự động như bước đầu, nhưng phải kiểm tra thủ công sau khi chạy. Ví dụ Python dưới đây chỉ minh họa một số mẫu phổ biến; nó không thay thế secret scanner hoặc review:

~~~python
import re
from pathlib import Path

source = Path("failure.log").read_text(encoding="utf-8", errors="replace")

patterns = [
    (r"(?im)(Authorization\s*:\s*(?:Basic|Bearer)\s+)[^\s]+",
     r"\1[REDACTED]"),
    (r"(?im)^(\s*(?:password|passwd|passphrase|token|api[_-]?key|secret)\s*[:=]\s*).+$",
     r"\1[REDACTED]"),
    (r"(?is)<(password|passphrase)>\s*.*?\s*</\1>",
     r"<\1>[REDACTED]</\1>"),
    (r"(?i)(https?://)[^/\s:@]+:[^/@\s]+@",
     r"\1[REDACTED]@"),
    (r"(?ims)(-----BEGIN PGP PRIVATE KEY BLOCK-----).*?(-----END PGP PRIVATE KEY BLOCK-----)",
     r"\1\n[REDACTED PRIVATE KEY]\n\2"),
    (r"(?i)([?&](?:token|password|secret|api[_-]?key)=)[^&\s]+",
     r"\1[REDACTED]"),
]

for pattern, replacement in patterns:
    source = re.sub(pattern, replacement, source)

Path("failure.log.redacted").write_text(source, encoding="utf-8")
~~~

Đây là bộ lọc minh họa, không bảo đảm nhận diện mọi loại bí mật. Nó có thể bỏ sót tên trường tùy biến, JSON lồng nhau, token bị chia dòng, chuỗi Base64, credential được plugin mã hóa hoặc dữ liệu nằm trong binary attachment. Không dùng bản output làm tài liệu chia sẻ trước khi review bằng mắt và secret scanner được tổ chức phê duyệt.

Không chạy script trên log chứa bí mật rồi gửi cả log gốc và log đã lọc vào cùng một ticket. Giữ bản gốc trong kho nội bộ hạn chế truy cập; chỉ đưa bản đã rà soát vào gói tái hiện.

## 12. Tái hiện lỗi trong môi trường sạch

Mục đích là loại bỏ yếu tố ẩn như cache, file cài đặt cũ, Maven local repository hoặc Gradle daemon.

### Maven

Tạo local repository mới:

~~~bash
rm -rf /tmp/m2-repro
./mvnw -f repro/pom.xml \
  -Dmaven.repo.local=/tmp/m2-repro \
  -B -ntp -e verify
~~~

Phép thử này hữu ích với lỗi dependency, parent POM và consumer resolution. Nếu lỗi chỉ xuất hiện trong CI, tái hiện bằng cùng JDK, Maven Wrapper, settings đã làm sạch và repository mirror của CI.

Không đính kèm settings.xml thật. Nếu cần chứng minh cấu hình server ID, tạo settings excerpt đã bỏ credentials và giữ nguyên các ID/URL không nhạy cảm cần thiết.

### Gradle

Với lỗi cache/dependency resolution, dùng Gradle user home tạm:

~~~bash
GRADLE_USER_HOME=/tmp/gradle-repro-home \
  ./gradlew --no-daemon --stacktrace --info build
~~~

Trên Windows PowerShell:

~~~powershell
$env:GRADLE_USER_HOME = Join-Path $env:TEMP "gradle-repro-home"
.\gradlew.bat --no-daemon --stacktrace --info build
~~~

Nếu lỗi chỉ xảy ra khi dùng daemon hoặc cache hiện có, so sánh lần chạy sạch và lần chạy bình thường. Ghi rõ sự khác biệt thay vì xóa cache của runner production khi chưa lưu bằng chứng.

## 13. Thu nhỏ ví dụ tái hiện

Sau khi thu thập bằng chứng ban đầu, giảm project về phần tối thiểu:

1. Giữ module có lỗi và các module cần thiết để build.
2. Loại bỏ source không liên quan, test fixture lớn và generated output không cần thiết.
3. Giữ POM hoặc build script có thể tái hiện lỗi.
4. Giữ đúng plugin/version liên quan.
5. Thay dependency nội bộ bằng artifact công khai hoặc placeholder nếu lỗi không phụ thuộc dependency đó.
6. Giữ parent/BOM tối thiểu nếu chính quan hệ đó gây lỗi.
7. Viết README với lệnh chạy và kết quả mong đợi/thực tế.
8. Chạy lại ví dụ sau khi thu nhỏ để xác nhận lỗi vẫn xuất hiện.

Không loại bỏ phần cấu hình khiến lỗi biến mất rồi gửi ví dụ đã bị thay đổi như một bản tái hiện. Ghi rõ mọi thay đổi đã thực hiện khi rút gọn.

### Mẫu README cho reproduction

~~~markdown
# Reproduction: [short issue title]

## Expected
Describe the expected result.

## Actual
Describe the observed result and include the sanitized error excerpt.

## Environment
- OS:
- JDK:
- Maven/Gradle:
- Plugin:
- CI run:
- Commit:

## Coordinates
- GAV/PURL:
- Namespace:
- Deployment ID (if applicable):

## Steps
1. Clone or unpack this reproduction.
2. Run the exact command below.
3. Observe the failure.

## Command
Paste the exact command without credentials.

## Attachments
- Sanitized log
- Sanitized response/validation errors
- Dependency tree or effective POM if relevant
- Checksums of included files

## Redaction
List the categories of information removed from shared files.
~~~

## 14. Lập gói bằng chứng cho lỗi release

Với lỗi Portal release, gói tái hiện nên có:

- Deployment ID, deployment name, namespace và GAV/PURL.
- Publishing type và trạng thái deployment cuối cùng.
- Thời điểm upload, status poll và publish request.
- HTTP status, request ID/correlation ID nếu có.
- Response errors đã che bí mật.
- Validation Results đã sao chép hoặc chụp lại sau khi rà soát thông tin nhạy cảm.
- File list của bundle, checksum và tên archive.
- Plugin/version và đoạn cấu hình publish đã loại credentials.
- CI run URL hoặc log đã phân quyền phù hợp.

Không gửi PGP private key hoặc publishing token. Sonatype Support nêu rõ họ không yêu cầu username/password, publisher token hoặc PGP private key; nếu gửi các credential đó, chúng được xem là đã bị compromise.

Nếu một deployment FAILED đang cần hỗ trợ, không drop deployment chỉ để làm sạch danh sách. Giữ deployment ID và bằng chứng gắn với deployment để Support có thể điều tra.

## 15. Chọn kênh chia sẻ và quyền truy cập

Trước khi gửi case cho đồng nghiệp hoặc nhà cung cấp:

- Dùng hệ thống ticket/repository nội bộ có phân quyền.
- Kiểm tra người nhận và phạm vi visibility của ticket.
- Đặt thời hạn lưu/xóa file đính kèm theo chính sách tổ chức.
- Chỉ chia sẻ source tối thiểu; rà soát license và dữ liệu khách hàng.
- Đặt tên file thể hiện đã được che, ví dụ failure.log.redacted.
- Ghi người tạo bản redacted và thời điểm.
- Giữ bản gốc trong kho điều tra hạn chế truy cập.
- Không dán log vào issue công khai nếu chưa có review.

Nếu phải chia sẻ Build Scan hoặc CI run URL, kiểm tra quyền truy cập của đường dẫn. URL không có token trong chuỗi vẫn có thể tiết lộ source, task, environment hoặc log.

## 16. Nếu phát hiện bí mật đã bị lộ

Che log sau khi phát hành không thu hồi được credential đã lộ. Nếu token, password, private key hoặc passphrase xuất hiện trong log đã được chia sẻ:

1. Xác định chính xác loại credential và hệ thống bị ảnh hưởng.
2. Thu hồi/rotate token hoặc password qua hệ thống quản lý tương ứng.
3. Nếu PGP private key bị lộ, thực hiện quy trình thu hồi khóa và phát hành key mới theo chính sách ký của tổ chức.
4. Kiểm tra lịch sử truy cập, publish và hoạt động bất thường kể từ thời điểm lộ.
5. Xóa hoặc hạn chế bản log/ticket/artifact có chứa bí mật nếu có thể.
6. Ghi lại incident và cập nhật quy trình logging/masking.

Không chỉ xóa dòng log rồi tiếp tục dùng credential cũ. Cần đánh giá credential như đã bị compromise cho đến khi được rotate/revoke.

## 17. Bảng chẩn đoán nhanh

| Dấu hiệu | Bằng chứng nên lấy | Kiểm tra tiếp theo |
| --- | --- | --- |
| Maven báo Non-resolvable parent POM | POM con, GAV parent, stack trace, URL POM | Kiểm tra parent có publish và resolve từ local repo sạch |
| Maven trả HTTP 401 | Repository host, server ID, status code, log đã che | Kiểm tra token, settings server ID và quyền |
| Maven trả HTTP 403 | GAV, namespace, endpoint, response body đã lọc | Kiểm tra quyền namespace và GAV đã tồn tại/immutable |
| Gradle checksum mismatch | Artifact coordinate, repository, expected/actual digest | Giữ nguyên bằng chứng, kiểm tra nguồn tải và verification metadata |
| GPG verify thất bại | Artifact path, public fingerprint, thông báo verify | Xác minh artifact có bị sửa sau ký và khóa công khai có đúng |
| Portal deployment FAILED | Deployment ID, errors, Validation Results, bundle file list | Phân loại metadata, classifier, checksum, signature hoặc layout |
| PUBLISHING kéo dài | Deployment ID, timestamp, status poll, Central Status | Tiếp tục polling có giới hạn; không upload trùng |
| PUBLISHED nhưng artifact chưa thấy | Deployment ID, GAV, thời điểm, URL và HTTP status | Kiểm tra URL trực tiếp; nếu sau 4 giờ vẫn không có hoặc không nhất quán, liên hệ Support |
| SNAPSHOT không có Validation Results | Namespace, endpoint, GAV-SNAPSHOT, repository metadata | Xác nhận đây là snapshot repository flow; kiểm tra artifact và consumer |
| Lỗi chỉ xảy ra trên CI | Toolchain, runner, env names (không có values), command, sanitized log | So sánh JDK, wrapper, profiles, proxy và repository config |

## 18. Checklist trước khi gửi bản tái hiện

- [ ] Có mô tả expected và actual behavior.
- [ ] Có lệnh chính xác, working directory và exit code.
- [ ] Có timestamp kèm múi giờ, commit/tag và CI run.
- [ ] Có OS, JDK, Maven/Gradle và plugin versions.
- [ ] Có GAV/PURL, namespace và deployment ID nếu liên quan.
- [ ] Có stack trace hoặc log ở mức cần thiết.
- [ ] Có HTTP status/response errors đã che bí mật nếu lỗi API.
- [ ] Có dependency tree/effective POM đã rà soát nếu lỗi model/dependency.
- [ ] Có bundle file list/checksum nếu lỗi publish artifact.
- [ ] Đã kiểm tra Authorization, token, password, passphrase, private key và URL credentials.
- [ ] Đã loại settings.xml/gradle.properties/environment dump nguyên bản.
- [ ] Đã kiểm tra log debug, test report, Build Scan và file đính kèm.
- [ ] Bản reproduction đã được thu nhỏ và chạy lại xác nhận.
- [ ] Bản gốc được lưu riêng với quyền truy cập hạn chế.
- [ ] Kênh chia sẻ có đúng người nhận và visibility.
- [ ] Nếu credential từng bị lộ, đã rotate/revoke và ghi nhận incident.

## 19. Bài tập thực hành

### Bài tập 1: Gửi settings.xml để chứng minh lỗi 401

Một pipeline Maven trả HTTP 401. Người xử lý định gửi toàn bộ ~/.m2/settings.xml cho đội hỗ trợ.

**Câu hỏi:** Nên chuẩn bị bằng chứng nào thay thế?

**Đáp án:** Gửi server ID, repository host, lệnh Maven, HTTP status, stack trace và settings excerpt đã bỏ username/password. Không gửi settings.xml nguyên bản hoặc publishing token. Kiểm tra server ID trong settings có khớp repository ID không.

### Bài tập 2: Bật Gradle DEBUG trên CI công khai

Gradle build thất bại và nhóm thêm --debug vào workflow public để lấy log.

**Câu hỏi:** Rủi ro là gì?

**Đáp án:** DEBUG có thể ghi ra environment variables, private repository credentials, build cache hoặc plugin publishing credentials. Bắt đầu với --stacktrace/--info; nếu cần DEBUG, chạy trong môi trường hạn chế, rà soát và che log trước khi chia sẻ.

### Bài tập 3: Deployment FAILED nhưng HTTP 200

Status API trả HTTP 200 và JSON có deploymentState FAILED.

**Câu hỏi:** Báo cáo sự cố phải ghi thế nào?

**Đáp án:** Ghi request status thành công ở mức HTTP, nhưng deployment thất bại ở mức nghiệp vụ. Đính kèm deployment ID, state, errors và Validation Results đã che bí mật.

### Bài tập 4: Token xuất hiện trong log đã gửi

Một developer phát hiện Central Portal token xuất hiện trong file log đã đính kèm vào ticket bên ngoài.

**Câu hỏi:** Chỉ xóa file đính kèm có đủ không?

**Đáp án:** Không. Xem token là đã bị compromise, thu hồi/rotate trong Central Portal, hạn chế hoặc xóa log đã chia sẻ nếu có thể, kiểm tra hoạt động bất thường và ghi nhận incident.

### Bài tập 5: Lỗi parent chỉ xuất hiện trên CI

Build local thành công nhưng CI báo Non-resolvable parent POM.

**Câu hỏi:** Những bằng chứng nào giúp tìm khác biệt?

**Đáp án:** Ghi Maven/JDK/Wrapper version, active profiles, repository/mirror host, parent GAV, lệnh chạy và effective POM đã rà soát. Thử consumer ngoài checkout với local repository mới để loại ảnh hưởng parent trong reactor hoặc ~/.m2.

### Bài tập 6: Upload timeout trước khi có deployment ID

CI timeout khi gửi bundle và không nhận được response.

**Câu hỏi:** Có nên chạy upload lại ngay trong reproduction không?

**Đáp án:** Không. Tra cứu Portal theo namespace, tên bundle và thời điểm để tìm deployment đã được tạo. Lưu deployment ID nếu tìm thấy; chỉ dùng version thử nghiệm mới sau khi xác định lần trước chưa tạo deployment.

### Bài tập 7: Gửi Build Scan công khai

Một Build Scan có stack trace đầy đủ và môi trường build. Nhóm muốn dán URL scan vào issue công khai.

**Câu hỏi:** Cần kiểm tra gì trước?

**Đáp án:** Kiểm tra visibility/access của scan, console log, environment, task và dữ liệu source. Rà soát chính sách tổ chức và chia sẻ qua kênh có phân quyền; không mặc định URL scan an toàn chỉ vì không chứa token trong URL.

Một bản tái hiện tốt không cần chứa thật nhiều file. Nó cần **lệnh chính xác, môi trường có thể so sánh, bằng chứng gắn với GAV/deployment và log đã được rà soát**. Giữ bản gốc có kiểm soát, tạo bản redacted để chia sẻ và rotate ngay credential đã lộ giúp nhóm vừa điều tra được lỗi Maven Central vừa bảo vệ chuỗi cung ứng phát hành.

## Tài liệu tham khảo chính thức

- [Sonatype: Support](https://central.sonatype.org/pages/support/) — cách yêu cầu hỗ trợ publisher/consumer và quy tắc không gửi credentials, publishing token hoặc PGP private key.
- [Sonatype: Portal Publisher API](https://central.sonatype.org/publish/publish-portal-api/) — upload, status, deployment ID, errors, publish và drop.
- [Apache Maven: Command Line](https://maven.apache.org/ref/current/maven-embedder/cli.html) — các tùy chọn batch, error và debug.
- [Apache Maven: Settings Reference](https://maven.apache.org/settings.html) — server credentials, mirrors, profiles và settings.
- [Apache Maven: Password Encryption](https://maven.apache.org/guides/mini/guide-encryption.html) — bảo vệ password trong Maven settings và giới hạn của mã hóa Maven 3.
- [Gradle: Troubleshooting Builds](https://docs.gradle.org/current/userguide/troubleshooting.html) — stacktrace, info/debug và Build Scan.
- [Gradle: Logging and Output](https://docs.gradle.org/current/userguide/logging.html) — log levels và cảnh báo dữ liệu nhạy cảm ở DEBUG.
- [GitHub Actions: Workflow Commands](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-commands) — add-mask và giới hạn masking.

Các ví dụ lệnh và cấu trúc case là mẫu tham khảo. Điều chỉnh theo Maven/Gradle version, CI provider và chính sách lưu trữ log của tổ chức; luôn review bản redacted trước khi chia sẻ.
