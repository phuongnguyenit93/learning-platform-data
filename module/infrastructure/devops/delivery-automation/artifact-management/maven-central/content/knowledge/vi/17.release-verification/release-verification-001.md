# Xác nhận trạng thái công khai trước khi thông báo phát hành

Một lệnh upload thành công chưa đủ để thông báo rằng thư viện đã có trên Maven Central. Quy trình phát hành qua Central Publisher Portal có nhiều mốc: bundle được tiếp nhận, validation hoàn tất, deployment được publish, artifact được chuyển lên repository công khai và dữ liệu tìm kiếm được lập chỉ mục. Nhóm phát hành cần kiểm tra đúng các mốc này trước khi gửi thông báo cho consumer.

**Điều kiện tối thiểu để xác nhận một release đã công khai:** deployment có trạng thái `PUBLISHED`, các URL Maven Central của đúng GAV trả về đúng tệp phát hành và consumer có thể resolve phiên bản đó từ một môi trường sạch. Central Search là kênh khám phá hữu ích, nhưng chỉ thấy deployment trong Portal hoặc thấy tên artifact trong search chưa thay thế được việc tải và kiểm tra tệp thực tế.

Bài học thuộc chương **Kiểm chứng phát hành** trong module quản lý artifact Maven Central. Module hướng dẫn quy trình sử dụng và xuất bản thư viện JVM, từ định danh GAV, xác minh namespace, chuẩn bị POM, ký artifact đến kiểm chứng bản phát hành bằng Maven, Gradle và CI/CD.

Sau bài học, bạn có thể:

- Phân biệt trạng thái upload, validation, publish và khả năng truy cập công khai.
- Kiểm tra deployment ID trong Central Portal hoặc Publisher API.
- Tạo URL repository từ GAV và xác minh POM, JAR, sources/Javadoc cùng chữ ký.
- Đối chiếu checksum với bộ artifact đã ký và tải lên.
- Dùng Central Search và một consumer build sạch để xác nhận khả năng khám phá và sử dụng.
- Quyết định khi nào có thể thông báo release, khi nào cần chờ đồng bộ hoặc liên hệ Central Support.

## 1. Phân biệt các tín hiệu phát hành

Các tín hiệu sau trả lời những câu hỏi khác nhau:

| Tín hiệu | Điều nó xác nhận | Điều chưa thể kết luận |
|---|---|---|
Lệnh upload trả thành công hoặc có deployment ID | Portal đã tiếp nhận bundle và tạo deployment | Bundle đã qua validation hoặc đã công khai |
Deployment ở `VALIDATED` | Bundle đã qua validation | Artifact đã được publish lên Maven Central |
Deployment ở `PUBLISHING` | Portal đang chuyển publication lên Central | Tất cả tệp đã có thể tải từ repository công khai |
Deployment ở `PUBLISHED` | Publisher API ghi nhận deployment đã được upload thành công lên Maven Central | Mọi cache, index tìm kiếm hoặc môi trường consumer đều đã cập nhật |
URL trực tiếp của POM/JAR tải được | Tệp ở đường dẫn Maven Central có thể được truy cập | Tệp đúng nội dung nếu chưa so sánh checksum/chữ ký |
Central Search tìm thấy đúng GAV/version | Component đã xuất hiện trong chỉ mục tìm kiếm chính thức | Mọi classifier hoặc tệp đính kèm đều đầy đủ |
Consumer build sạch resolve thành công | Dependency có thể được sử dụng qua luồng Maven thực tế | API có tương thích với mọi phiên bản consumer hoặc mọi nền tảng |

Publisher API định nghĩa `PUBLISHED` là deployment đã được tải lên Maven Central thành công. Với chế độ `USER_MANAGED`, deployment phải được publish sau khi validation đạt; với `AUTOMATIC`, Portal tự chuyển sang publish sau validation. Cần kiểm tra trạng thái cuối cùng thay vì suy ra từ HTTP response của thao tác upload.

## 2. Chốt danh tính release trước khi kiểm tra

Trước khi mở Portal hoặc chạy lệnh kiểm tra, ghi lại bộ thông tin release đã được duyệt:

| Trường | Ví dụ |
|---|---|
Group ID | `com.acme.platform` |
Artifact ID | `date-utils` |
Version | `1.2.0` |
Deployment ID | UUID do Central Publisher Portal trả về |
PURL | `pkg:maven/com.acme.platform/date-utils@1.2.0` |
Commit/tag nguồn | `v1.2.0` và commit tương ứng |
Bundle | Tên file bundle cuối cùng đã upload |
Fingerprint khóa ký | Fingerprint public key được dự án công bố |

Các giá trị trên là minh họa. Khi xác minh release thật, dùng đúng GAV và deployment ID từ pipeline/Portal. Không tìm theo mỗi `artifactId`, vì nhiều namespace có thể chứa artifact trùng tên.

Với Maven Repository Layout, dấu chấm trong `groupId` được chuyển thành dấu `/`:

```text
groupId:    com.acme.platform
artifactId: date-utils
version:    1.2.0

repository path:
com/acme/platform/date-utils/1.2.0/
```

Đường dẫn của release cố định không chứa `-SNAPSHOT`. Nếu release có classifier, tên file cũng phải bao gồm classifier tương ứng, ví dụ `date-utils-1.2.0-sources.jar`.

## 3. Kiểm tra deployment trong Central Publisher Portal

Sau khi upload, lưu deployment ID và mở deployment tương ứng trong Central Portal. Xác nhận:

- Deployment name đúng với release đang kiểm tra.
- Deployment ID trùng với ID trong log pipeline.
- Các PURL/component trong bundle có đúng groupId, artifactId và version.
- Validation Results không còn lỗi.
- Deployment đã qua bước Publish theo chế độ phát hành đã chọn.
- Trạng thái cuối là `PUBLISHED`.

Nếu dùng Publisher API, có thể lấy trạng thái bằng:

```sh
curl --request POST \
  --header "Authorization: Bearer $CENTRAL_AUTH_B64" \
  "https://central.sonatype.com/api/v1/publisher/status?id=$DEPLOYMENT_ID"
```

`CENTRAL_AUTH_B64` và `DEPLOYMENT_ID` là biến ví dụ. Tạo authorization từ user token theo hướng dẫn Sonatype và lấy từ secret store; không in token vào log. API trả về `deploymentState`, `deploymentId`, `deploymentName` và PURL của component khi có.

Các trạng thái thường gặp:

| Trạng thái | Quyết định |
|---|---|
`PENDING` | Chờ Portal xử lý |
`VALIDATING` | Chờ validation hoàn tất |
`VALIDATED` | Review deployment; với `USER_MANAGED`, chỉ publish sau khi được phê duyệt |
`PUBLISHING` | Tiếp tục theo dõi, chưa thông báo là đã công khai |
`PUBLISHED` | Chuyển sang kiểm tra URL, checksum, chữ ký và consumer |
`FAILED` | Dừng release, đọc `errors`, sửa nguyên nhân và tạo deployment mới |

HTTP `201` của upload chỉ cho biết Portal tiếp nhận bundle và tạo deployment. HTTP `204` của thao tác publish chỉ xác nhận yêu cầu publish được chấp nhận; vẫn cần theo dõi trạng thái tới `PUBLISHED`.

## 4. Tạo URL trực tiếp từ GAV

Với ví dụ `com.acme.platform:date-utils:1.2.0`, URL thư mục trên Maven Central là:

```text
https://repo.maven.apache.org/maven2/com/acme/platform/date-utils/1.2.0/
```

Các URL tệp cơ bản:

```text
https://repo.maven.apache.org/maven2/com/acme/platform/date-utils/1.2.0/date-utils-1.2.0.pom
https://repo.maven.apache.org/maven2/com/acme/platform/date-utils/1.2.0/date-utils-1.2.0.jar
https://repo.maven.apache.org/maven2/com/acme/platform/date-utils/1.2.0/date-utils-1.2.0-sources.jar
https://repo.maven.apache.org/maven2/com/acme/platform/date-utils/1.2.0/date-utils-1.2.0-javadoc.jar
```

Đây là URL minh họa. Thay groupId path, artifactId và version bằng GAV thật. Chỉ kiểm tra các classifier mà publication đã khai báo; một POM-only artifact như BOM hoặc parent POM không có JAR chính, nên không được đánh dấu lỗi chỉ vì URL JAR không tồn tại.

### Kiểm tra HTTP và tải tệp

Có thể kiểm tra một URL bằng `curl`:

```sh
curl --fail --location --output /dev/null \
  --write-out "HTTP %{http_code}\n" \
  "https://repo.maven.apache.org/maven2/com/acme/platform/date-utils/1.2.0/date-utils-1.2.0.pom"
```

Mã HTTP `200` cho biết endpoint trả nội dung thành công. Để kiểm tra nội dung thực, tải file về:

```sh
mkdir -p release-check/downloaded

curl --fail --location \
  --output release-check/downloaded/date-utils-1.2.0.pom \
  "https://repo.maven.apache.org/maven2/com/acme/platform/date-utils/1.2.0/date-utils-1.2.0.pom"

curl --fail --location \
  --output release-check/downloaded/date-utils-1.2.0.jar \
  "https://repo.maven.apache.org/maven2/com/acme/platform/date-utils/1.2.0/date-utils-1.2.0.jar"
```

Trên Windows PowerShell, có thể dùng `curl.exe` hoặc `Invoke-WebRequest`. Không chỉ dựa vào việc thư mục version mở được; phải kiểm tra đúng các file trong inventory publication.

### Inventory cần xác minh

| Tệp | Kiểm tra |
|---|---|
POM | GAV, packaging, dependencies, scope, parent/BOM và metadata |
JAR chính | Đúng bytecode/tài nguyên và đúng version |
Sources JAR | Có mã nguồn tương ứng với JAR chính nếu publication cung cấp |
Javadoc JAR | Có HTML API và nội dung hiển thị được nếu publication cung cấp |
Gradle Module Metadata (`.module`) | Đúng variants/dependencies nếu dự án publish file này |
Chữ ký `.asc` | Có chữ ký tương ứng với từng artifact cần ký |
Checksum | Có thể đối chiếu với checksum/manifest của release |

## 5. Đối chiếu checksum và chữ ký

Mục tiêu là xác nhận file tải từ Maven Central giống hệt file đã được kiểm tra và ký trong staging.

Trước khi upload, dự án nên lưu manifest SHA-256 của từng artifact:

```sh
sha256sum release-staging/date-utils-1.2.0.pom
sha256sum release-staging/date-utils-1.2.0.jar
sha256sum release-staging/date-utils-1.2.0-sources.jar
sha256sum release-staging/date-utils-1.2.0-javadoc.jar
```

Sau khi tải file từ Central, tính lại:

```sh
sha256sum release-check/downloaded/date-utils-1.2.0.pom
sha256sum release-check/downloaded/date-utils-1.2.0.jar
```

Hai hash phải khớp với manifest của đúng artifact. Trên Windows:

```powershell
Get-FileHash .\release-check\downloaded\date-utils-1.2.0.jar -Algorithm SHA256
```

Nếu có chữ ký detached, tải cả `.asc` và xác minh bằng public key đã được xác thực:

```sh
gpg --verify \
  release-check/downloaded/date-utils-1.2.0.jar.asc \
  release-check/downloaded/date-utils-1.2.0.jar
```

Lặp lại với POM và các artifact đính kèm cần ký. `Good signature` chỉ xác nhận chữ ký khớp với nội dung và khóa đang dùng; vẫn phải đối chiếu fingerprint public key với kênh tin cậy của dự án. Checksum và chữ ký bổ sung cho nhau: checksum so sánh byte, chữ ký gắn nội dung với khóa phát hành.

Nếu hash khác staging hoặc chữ ký thất bại, dừng thông báo release. Kiểm tra URL, GAV, classifier, file ký và bước upload; không tự sửa artifact đã công khai vì Maven Central không cho phép thay đổi component sau khi phát hành.

## 6. Tìm release trong Central Search

Central Search tại `https://central.sonatype.com` là công cụ tìm kiếm chính thức của Maven Central. Tìm theo groupId, artifactId và version cụ thể; xác nhận kết quả trỏ tới đúng component và version, không chỉ một phiên bản khác cùng artifactId.

Central Search index thường được cập nhật trong vòng vài phút sau khi component được publish. Vì vậy:

- Nếu deployment `PUBLISHED` và URL trực tiếp của POM/JAR tải được, nhưng kết quả tìm kiếm chưa xuất hiện, có thể index chưa cập nhật.
- Nếu search đã hiển thị version mới, vẫn phải kiểm tra URL trực tiếp và nội dung file.
- Nếu search hiển thị sai GAV/version hoặc metadata không khớp, lưu bằng chứng và xử lý trước khi thông báo.

Có thể dùng giao diện Central Search để kiểm tra thủ công. REST API tìm kiếm cũng có thể dùng cho automation; tài liệu Sonatype cung cấp ví dụ truy vấn theo groupId, artifactId và version. Không nhầm kết quả tìm kiếm với kết quả tải file: search index là lớp khám phá, repository URL mới là nơi consumer tải artifact.

## 7. Thử resolve bằng một consumer sạch

Một consumer build độc lập giúp xác nhận Maven có thể resolve POM, dependency và JAR từ Central. Dùng local repository mới để tránh kết quả cũ trong cache làm kiểm tra sai.

Ví dụ POM consumer tối giản:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>com.acme.releasecheck</groupId>
    <artifactId>consumer-smoke-test</artifactId>
    <version>1.0.0</version>

    <dependencies>
        <dependency>
            <groupId>com.acme.platform</groupId>
            <artifactId>date-utils</artifactId>
            <version>1.2.0</version>
        </dependency>
    </dependencies>
</project>
```

Chạy trong môi trường có kết nối Maven Central:

```sh
mvn --batch-mode --update-snapshots \
  -Dmaven.repo.local=release-check/m2-clean \
  -f release-check/consumer/pom.xml \
  dependency:tree
```

Trong dự án thực tế, có thể thêm một lớp Java gọi API công khai của thư viện và chạy `mvn verify`. Mục tiêu là kiểm tra consumer độc lập có thể tải đúng GAV và dùng được artifact.

Với Gradle, tạo một consumer test mới, khai báo `mavenCentral()` và dependency theo GAV vừa phát hành; chạy bằng Gradle user home/cache mới nếu cần loại trừ cache cũ. Không dùng repository nội bộ hoặc `mavenLocal()` trong smoke test, vì chúng có thể che việc artifact chưa có trên Central.

## 8. Phân biệt độ trễ repository và độ trễ search index

Sau khi Portal báo `PUBLISHED`, có thể quan sát hai luồng:

1. **Repository content:** các file POM/JAR/chữ ký xuất hiện và tải được tại đường dẫn Maven Central.
2. **Search index:** component xuất hiện trong Central Search và có thể tìm theo GAV.

Hai luồng có thể cập nhật lệch thời điểm. Hãy kiểm tra URL trực tiếp trước, sau đó kiểm tra search. Central Search thường cập nhật trong vài phút; nếu release chưa xuất hiện trên Central Search sau **4 giờ kể từ khi được publish**, hoặc dữ liệu có sự không nhất quán, tài liệu Sonatype hướng dẫn publisher liên hệ Central Support.

Trước khi mở yêu cầu hỗ trợ, kiểm tra:

- Deployment đã thực sự ở `PUBLISHED`, không còn `PUBLISHING`.
- Không có sự cố dịch vụ trên Central Repository Status Page.
- URL trực tiếp có đúng repository host, GAV, version và classifier.
- Thời điểm publish và thời điểm kiểm tra được ghi theo UTC.
- Đã thử tải lại với một client/mạng khác nếu có thể.

Nếu URL trả `404` ngay sau publish, không kết luận component bị mất ngay lập tức. Kiểm tra lại deployment, đường dẫn Maven layout và trạng thái đồng bộ; thử lại theo khoảng chờ hợp lý, tránh gửi request dồn dập.

## 9. Khi nào được thông báo release?

Trước khi gửi thông báo công khai, dùng bảng go/no-go:

| Điều kiện | GO khi |
|---|---|
Central Portal | Deployment ID đúng và `deploymentState=PUBLISHED` |
GAV | POM tải về chứa đúng groupId, artifactId và version |
Repository | URL trực tiếp của các artifact bắt buộc trả nội dung thành công |
Integrity | SHA-256 khớp manifest staging; chữ ký xác minh với fingerprint tin cậy |
Classifiers | Sources/Javadoc và metadata có trong inventory đều tải được |
Search | Central Search tìm thấy đúng component/version, hoặc nhóm đã ghi nhận rõ độ trễ index trong phạm vi chấp nhận |
Consumer | Build thử từ cache sạch resolve được dependency |
Release notes | Nội dung, hướng dẫn nâng cấp, compatibility và link tài liệu đã được review |
Approval | Người có trách nhiệm đã chấp thuận thông báo theo quy trình tổ chức |

Nếu một điều kiện bắt buộc chưa đạt, hoãn thông báo. Đặc biệt, không dùng các câu như "đã có trên Maven Central" khi deployment chỉ ở `VALIDATED` hoặc `PUBLISHING`.

### Nội dung thông báo nên có

Khi các kiểm tra đạt, thông báo release nên cung cấp:

- Tên thư viện và version.
- Tọa độ Maven dependency (GAV).
- Link Central Search hoặc trang component.
- Hướng dẫn khai báo dependency cho Maven/Gradle.
- Release notes và thay đổi đáng chú ý.
- Link nguồn, license và kênh hỗ trợ.

Chỉ công bố checksum/fingerprint đã được kiểm tra và lấy từ nguồn release đáng tin cậy. Không đưa deployment token, publishing credential hoặc private key vào thông báo.

## 10. Xử lý khi release chưa thể xác nhận

| Triệu chứng | Việc cần làm |
|---|---|
Portal vẫn `VALIDATED` | Hoàn tất bước review và Publish nếu được phê duyệt |
Portal vẫn `PUBLISHING` | Tiếp tục theo dõi; chưa thông báo là đã công khai |
Portal `FAILED` | Đọc lỗi, lưu deployment ID và validation result; sửa build và tạo deployment mới |
Portal `PUBLISHED`, URL trực tiếp chưa có | Kiểm tra GAV/path/host, trạng thái dịch vụ và độ trễ đồng bộ; thử lại có khoảng chờ |
URL trực tiếp tải được, Central Search chưa có | Theo dõi index; nếu quá 4 giờ từ lúc publish thì liên hệ Central Support |
URL tải được nhưng hash sai | Dừng thông báo, so sánh file staging, classifier và file remote |
Chữ ký tải về không hợp lệ | Kiểm tra đúng cặp `.asc`/artifact, public key và nội dung file; lưu bằng chứng |
Consumer build thất bại | Kiểm tra POM, dependency scope, parent/BOM và repository resolution |

Khi liên hệ Central Support, cung cấp deployment ID, GAV/PURL, thời điểm publish, URL trực tiếp, kết quả HTTP, trạng thái deployment và thông báo lỗi. Không gửi password, publishing token, private key hoặc passphrase; Sonatype không yêu cầu các bí mật này để hỗ trợ.

## 11. Lưu bằng chứng phát hành

Central Portal dọn các deployment cũ khỏi tab Deployments sau 90 ngày. Nhóm nên lưu hồ sơ release ở hệ thống nội bộ để có thể truy xuất sau khi lịch sử trên Portal không còn hiển thị.

Một hồ sơ nên gồm:

| Bằng chứng | Nội dung |
|---|---|
Release identity | GAV, PURL, tag và commit |
Portal | Deployment ID, deployment name, publishing type, trạng thái cuối |
Timing | Thời điểm upload, validation, publish và hậu kiểm (UTC) |
Artifacts | Inventory file, URL công khai, classifier và kích thước |
Integrity | SHA-256 manifest, kết quả GPG verify và fingerprint public key |
Consumer test | Log smoke test Maven/Gradle, môi trường và kết quả |
Search | Link Central Search và thời điểm component xuất hiện |
Approval | Người review, người phê duyệt và thông báo đã gửi |

Lưu log đã loại bỏ token và dữ liệu bí mật. Có thể lưu bundle cuối và manifest theo chính sách lưu trữ, nhưng không lưu publishing credential, private key hoặc passphrase trong hồ sơ.

## 12. Bài tập tự kiểm tra

**Bài 1.** Central Publisher API trả `PUBLISHED`. Có thể gửi thông báo ngay mà không kiểm tra file trên repository không?

**Đáp án:** Chưa nên. `PUBLISHED` là tín hiệu quan trọng từ Portal, nhưng cần kiểm tra URL trực tiếp của POM/JAR và các artifact bắt buộc, xác minh checksum/chữ ký và thử resolve từ consumer sạch trước khi thông báo.

**Bài 2.** Deployment đã `PUBLISHED`, URL JAR tải được nhưng Central Search chưa tìm thấy version mới sau hai phút. Có thể kết luận release thất bại không?

**Đáp án:** Không. Search index thường cập nhật trong vài phút. Kiểm tra repository trực tiếp, tiếp tục theo dõi index và chỉ liên hệ hỗ trợ nếu kết quả chưa xuất hiện sau ngưỡng 4 giờ hoặc có dữ liệu không nhất quán.

**Bài 3.** Central Search hiển thị đúng version nhưng URL Javadoc JAR trả `404`. Điều kiện phát hành đã đạt chưa?

**Đáp án:** Chưa nếu Javadoc JAR nằm trong inventory bắt buộc của publication. Search result không chứng minh mọi classifier đều có thể tải. Cần kiểm tra publication và đường dẫn classifier.

**Bài 4.** Consumer test resolve được dependency từ `mavenLocal()`. Có thể dùng kết quả này để chứng minh Maven Central đã công khai release không?

**Đáp án:** Không. `mavenLocal()` có thể chứa artifact từ máy build. Hãy dùng Maven Central làm repository duy nhất và local repository cache mới để xác nhận tải từ xa.

**Bài 5.** Release đã công khai nhưng POM sai. Có thể upload lại cùng GAV để sửa không?

**Đáp án:** Không. Component đã publish trên Maven Central là bất biến. Cần sửa nội dung và phát hành version mới theo chính sách versioning của dự án.

## 13. Quy trình xác nhận trước khi thông báo

1. **Chốt release identity.** Ghi GAV, deployment ID, PURL, tag/commit và inventory.
2. **Xác nhận Portal.** Đợi `PUBLISHED`; lưu trạng thái và thời điểm.
3. **Kiểm tra repository trực tiếp.** Tạo URL từ GAV, tải POM/JAR và các classifier bắt buộc.
4. **Kiểm tra tính toàn vẹn.** So SHA-256 với staging và xác minh chữ ký bằng public key tin cậy.
5. **Kiểm tra khám phá.** Tìm đúng component/version trong Central Search; phân biệt độ trễ index với lỗi repository.
6. **Thử consumer sạch.** Resolve dependency từ Maven Central bằng Maven hoặc Gradle, không dùng cache/local repository cũ.
7. **Phê duyệt thông báo.** Review release notes, link và tọa độ dependency; chỉ gửi thông báo sau khi các cổng bắt buộc đạt.
8. **Lưu hồ sơ.** Lưu deployment ID, URL, hash, fingerprint, log kiểm tra và approval để audit.

## Tài liệu tham khảo

- [Sonatype — Publisher API: verify deployment status](https://central.sonatype.org/publish/publish-portal-api/)
- [Sonatype — Central Publisher Portal Guide](https://central.sonatype.org/publish/publish-portal-guide/)
- [Sonatype — Central Search](https://central.sonatype.org/search/)
- [Sonatype — Central Search REST API](https://central.sonatype.org/search/rest-api-guide/)
- [Sonatype — Support and the four-hour publishing-results threshold](https://central.sonatype.org/pages/support/)
- [Sonatype — Maven Central component immutability](https://central.sonatype.org/publish/requirements/immutability/)

Chỉ thông báo release khi có đủ bằng chứng rằng đúng version đã được Portal publish, đúng tệp đang được phục vụ từ Maven Central và consumer có thể resolve nó. Cách kiểm tra này giúp nhóm công bố một bản phát hành có thể tải, xác minh và sử dụng được.
