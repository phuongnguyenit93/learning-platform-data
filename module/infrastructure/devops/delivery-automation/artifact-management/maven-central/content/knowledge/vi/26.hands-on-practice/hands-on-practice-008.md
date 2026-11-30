# Bài tập quy trình: mô phỏng các trạng thái deployment và điểm cần kiểm soát

Một lần upload lên Central Publisher Portal có thể trải qua nhiều trạng thái trước khi artifact xuất hiện trên Maven Central. Người phát hành cần biết trạng thái nào chỉ xác nhận bundle đã được tiếp nhận, trạng thái nào xác nhận validation đạt và thời điểm nào mới được xem là phát hành hoàn tất.

Bài thực hành này mô phỏng một release thư viện JVM từ lúc chuẩn bị bundle đến khi xác minh artifact công khai. Bạn sẽ theo dõi deployment ID, đọc response API, chọn giữa phát hành thủ công và tự động, xử lý một lần validation thất bại và quyết định khi nào pipeline được phép báo thành công.

Bài học thuộc chương **Thực hành** trong module quản lý artifact Maven Central. Module hướng dẫn định danh GAV, xác minh namespace, chuẩn bị POM, ký artifact và kiểm chứng bản phát hành. Tình huống dùng dữ liệu giả lập và response mẫu; mục tiêu là luyện quyết định vận hành và điểm kiểm soát. Không cần upload artifact thật lên Maven Central để hoàn thành bài.

Sau bài học, bạn có thể:

- Mô tả luồng deployment từ upload, validation, publish đến PUBLISHED.
- Giải thích ý nghĩa và điều kiện chuyển tiếp của từng trạng thái.
- Phân biệt publishing type USER_MANAGED và AUTOMATIC.
- Dùng deployment ID để theo dõi một lần upload xuyên suốt pipeline.
- Nhận biết khi nào cần chờ, khi nào cần Publish và khi nào phải dừng release.
- Xử lý validation failure bằng cách sửa bundle và tạo deployment mới.
- Thiết kế release gate để chỉ báo thành công sau khi publish hoàn tất.
- Ghi lại bằng chứng phát hành và xác minh artifact từ repository công khai.

## 1. Kịch bản thực hành

Bạn là maintainer của thư viện JVM có thông tin release như sau:

| Thuộc tính | Giá trị mô phỏng |
| --- | --- |
| Namespace đã xác minh | `com.acme.training` |
| GroupId | `com.acme.training` |
| ArtifactId | `codec-core` |
| Version | `1.4.0` |
| GAV | `com.acme.training:codec-core:1.4.0` |
| Publishing type | `USER_MANAGED` |
| Deployment name | `codec-core-1.4.0-release` |
| CI run | `release-2026-014` |
| Bundle | `target/central-publishing/central-bundle.zip` |

Release đã qua review source và build test. Bundle dự kiến gồm POM, JAR, sources JAR, Javadoc JAR, chữ ký và checksum tương ứng. Trước khi upload, nhóm đã kiểm tra GAV, namespace, POM metadata, nội dung archive, chữ ký và danh sách file.

Để tập trung vào lifecycle, bài thực hành giả định bundle đã được chuẩn bị. Các bước tạo artifact, ký và kiểm tra file được xem là precondition; bạn vẫn phải xác nhận chúng đạt trước khi cho phép upload trong một release thật.

### Vai trò trong kịch bản

- **Maintainer:** chuẩn bị bundle, khởi tạo upload và theo dõi deployment.
- **Reviewer:** xem validation result, xác nhận release đúng GAV và cho phép publish.
- **CI pipeline:** lưu deployment ID, poll trạng thái, áp dụng timeout và ghi release evidence.

Trong một nhóm nhỏ, một người có thể đảm nhiệm nhiều vai trò. Tuy vậy, release gate vẫn cần ghi rõ ai hoặc điều kiện tự động nào đã phê duyệt thao tác publish.

## 2. Bản đồ trạng thái deployment

Central Publisher API trả về trường `deploymentState`. Các trạng thái có ý nghĩa như sau:

| Trạng thái | Ý nghĩa | Hành động phù hợp |
| --- | --- | --- |
| `PENDING` | Bundle đã được upload và đang chờ validation service xử lý | Lưu deployment ID và tiếp tục theo dõi |
| `VALIDATING` | Validation service đang kiểm tra deployment | Chờ kết quả; không upload lại chỉ vì trạng thái chưa đổi |
| `VALIDATED` | Validation đạt; deployment chờ publisher nhấn Publish nếu dùng USER_MANAGED | Review kết quả và quyết định Publish hoặc Drop |
| `PUBLISHING` | Deployment đã được publish thủ công hoặc tự động và đang được đồng bộ lên Central | Chờ hoàn tất, tiếp tục poll |
| `PUBLISHED` | Artifact đã được đưa lên Maven Central | Xác minh POM/JAR và ghi nhận release hoàn tất |
| `FAILED` | Deployment gặp lỗi; response có thể kèm trường `errors` | Đọc lỗi, sửa nguyên nhân và tạo deployment mới |

Sơ đồ luồng thông thường:

~~~mermaid
stateDiagram-v2
    [*] --> PENDING: Upload accepted
    PENDING --> VALIDATING: Validation starts
    VALIDATING --> VALIDATED: Checks pass
    VALIDATING --> FAILED: Validation error
    VALIDATED --> PUBLISHING: Manual Publish or AUTOMATIC
    PUBLISHING --> PUBLISHED: Sync completed
    PUBLISHING --> FAILED: Publishing error
    FAILED --> [*]: Diagnose and create a new deployment
    PUBLISHED --> [*]: Verify public artifacts
~~~

Không coi `PENDING` là upload đã được kiểm tra. Không coi `VALIDATED` là artifact đã công khai. Chỉ `PUBLISHED` xác nhận Central đã nhận release thành công; sau đó vẫn nên kiểm tra URL artifact mà consumer sử dụng.

Nguồn: [Sonatype — Portal Publisher API](https://central.sonatype.org/publish/publish-portal-api/).

## 3. Hai cách điều khiển thời điểm phát hành

Khi upload qua Publisher API, query parameter `publishingType` chọn cách Portal xử lý deployment:

| Publishing type | Cách hoạt động | Điểm kiểm soát |
| --- | --- | --- |
| `USER_MANAGED` | Mặc định. Sau validation đạt, deployment ở `VALIDATED` và chờ publisher chủ động Publish trong Portal hoặc qua API | Có một bước phê duyệt rõ ràng trước khi phát hành |
| `AUTOMATIC` | Portal tự chuyển deployment sang publish sau khi validation đạt | Release gate phải hoàn tất trước khi upload; pipeline theo dõi tới PUBLISHED |

Chọn USER_MANAGED khi nhóm cần một người kiểm tra validation result, xác nhận version, nội dung bundle hoặc thời điểm công bố. Chọn AUTOMATIC khi các kiểm tra và phê duyệt cần thiết đã được thực hiện trước upload, và tổ chức chấp nhận phát hành tự động ngay khi Portal validation đạt.

Không dùng AUTOMATIC để bỏ qua review. Nếu bật tự động phát hành, các kiểm tra về source revision, GAV, namespace, POM, chữ ký, nội dung file và quyền phân phối phải hoàn tất trước khi job upload bắt đầu.

Maven Central Publishing Maven Plugin cũng hỗ trợ cấu hình tự động phát hành qua `autoPublish`. Khi cần pipeline đợi tới trạng thái cuối, có thể cấu hình `waitUntil` là `published`. Nếu chỉ đợi `validated`, build có thể kết thúc trong khi deployment vẫn cần thao tác Publish thủ công hoặc đang chờ publish tùy publishing type.

Nguồn: [Sonatype — Publisher API](https://central.sonatype.org/publish/publish-portal-api/) và [Central Publishing Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/).

## 4. Điểm kiểm soát trước khi upload

Trước khi gửi bundle, maintainer phải chứng minh release đủ điều kiện được Portal tiếp nhận. Dùng bảng sau làm preflight gate:

| Kiểm tra | Bằng chứng cần có | Nếu không đạt |
| --- | --- | --- |
| Namespace | Namespace `com.acme.training` ở trạng thái Verified và publisher có quyền | Dừng; xử lý quyền namespace |
| GAV/version | GroupId nằm trong namespace; version đúng release dự kiến, không phải version thử nghiệm ngoài ý muốn | Sửa metadata và build lại |
| POM | Name, description, URL, license, developers, SCM và dependency metadata hợp lệ | Sửa POM, tạo lại bundle |
| Binary/source docs | JAR, sources JAR và Javadoc JAR đúng module/version | Sửa publication configuration |
| Signature | Chữ ký GPG/PGP hợp lệ; public key có thể được consumer xác minh | Ký lại bằng signing key đúng |
| Checksums | File checksum hợp lệ theo yêu cầu Central | Tạo lại checksum từ file cuối cùng |
| Archive contents | Bundle mở được; không thiếu file hoặc chứa file ngoài release manifest | Assemble bundle lại |
| Security/content | Không có secret, private key, dữ liệu khách hàng hoặc endpoint nội bộ chưa được phép công bố | Dừng release và remediation |
| Approval | Release candidate và commit được reviewer chấp thuận | Chờ phê duyệt |

### Tạo bundle nhưng chưa upload

Với Central Publishing Maven Plugin, có thể dùng `skipUpload` để tạo bundle và dừng trước upload. Ví dụ:

~~~bash
mvn clean deploy -DskipUpload=true
~~~

Bundle mặc định được tạo tại:

~~~text
target/central-publishing/central-bundle.zip
~~~

Tên và thư mục output có thể được thay đổi trong plugin configuration. Hãy đọc log build để lấy đúng đường dẫn thực tế.

Dùng bước này để:

1. Liệt kê nội dung ZIP.
2. Xác nhận POM/JAR/sources/Javadoc có cùng GAV và version.
3. Xác minh chữ ký và checksum.
4. Quét nội dung archive theo release policy.
5. Lưu checksum của chính bundle và commit SHA trong release record.
6. Chuyển bundle đã review sang bước upload.

`skipUpload` tạo bundle nhưng không chứng minh Portal đã tiếp nhận hoặc validate nó.

Nguồn: [Sonatype — Maven Plugin, skipUpload](https://central.sonatype.org/publish/publish-portal-maven/).

## 5. Thực hành A: mô phỏng USER_MANAGED

Trong bài tập này, dùng deployment ID giả lập:

`dpl-2026-014-codec-core`

Đây là mã minh họa để điền vào phiếu thực hành, không phải ID do Portal cấp.

### Bước 1: gửi bundle

Publisher API nhận một POST multipart/form-data tới endpoint upload. Request có một part tên `bundle` chứa archive và có thể có `name` cùng `publishingType`.

Mẫu request minh họa:

~~~bash
curl --request POST \
  --header "Authorization: Bearer $PORTAL_BEARER_TOKEN" \
  --form "bundle=@target/central-publishing/central-bundle.zip" \
  "https://central.sonatype.com/api/v1/publisher/upload?name=codec-core-1.4.0-release&publishingType=USER_MANAGED"
~~~

`PORTAL_BEARER_TOKEN` trong ví dụ là giá trị Base64 của chuỗi Portal token username, dấu hai chấm và Portal token password; header có dạng `Authorization: Bearer <base64-value>`. Tạo giá trị này theo tài liệu xác thực của Sonatype và cấp qua secret manager hoặc môi trường bảo vệ. Không dùng password thuần, không ghi token thật vào source, shell history, build log hoặc báo cáo. Không chạy lệnh này trong bài mô phỏng.

Nếu upload được tiếp nhận, API trả về deployment ID. Trong hệ thống thật, phải lưu đúng ID trả về; không tự tạo ID. Response ví dụ:

~~~text
HTTP/2 201
dpl-2026-014-codec-core
~~~

Trong bài tập, gán ID minh họa này vào release record và liên kết nó với GAV, commit SHA, CI run và bundle checksum.

### Bước 2: theo dõi trạng thái

Gửi POST tới endpoint status với deployment ID:

~~~bash
curl --request POST \
  --header "Authorization: Bearer $PORTAL_BEARER_TOKEN" \
  "https://central.sonatype.com/api/v1/publisher/status?id=dpl-2026-014-codec-core"
~~~

Mô phỏng các response theo thời gian:

**Response 1 — đang chờ xử lý**

~~~json
{
  "deploymentId": "dpl-2026-014-codec-core",
  "deploymentName": "codec-core-1.4.0-release",
  "deploymentState": "PENDING",
  "purls": []
}
~~~

Quyết định: tiếp tục chờ. Không gửi lại bundle chỉ vì response đầu tiên là PENDING.

**Response 2 — đang validation**

~~~json
{
  "deploymentId": "dpl-2026-014-codec-core",
  "deploymentName": "codec-core-1.4.0-release",
  "deploymentState": "VALIDATING",
  "purls": []
}
~~~

Quyết định: tiếp tục poll theo khoảng thời gian có giới hạn. Không thay đổi bundle đang được validation.

**Response 3 — validation đạt**

~~~json
{
  "deploymentId": "dpl-2026-014-codec-core",
  "deploymentName": "codec-core-1.4.0-release",
  "deploymentState": "VALIDATED",
  "purls": [
    "pkg:maven/com.acme.training/codec-core@1.4.0"
  ]
}
~~~

Quyết định: kiểm tra GAV/PURL, tên deployment và validation result. Nếu tất cả khớp release candidate đã duyệt, reviewer mới cho phép Publish.

### Bước 3: quyết định Publish

Với USER_MANAGED, deployment đã VALIDATED có thể được publish qua Portal UI hoặc Publisher API. API dùng POST tới deployment resource:

~~~bash
curl --request POST \
  --header "Authorization: Bearer $PORTAL_BEARER_TOKEN" \
  "https://central.sonatype.com/api/v1/publisher/deployment/dpl-2026-014-codec-core"
~~~

Response thành công thường là HTTP 204 No Content. Điều này xác nhận yêu cầu publish đã được chấp nhận; cần tiếp tục kiểm tra trạng thái.

### Bước 4: chờ publish hoàn tất

Response tiếp theo có thể là:

~~~json
{
  "deploymentId": "dpl-2026-014-codec-core",
  "deploymentName": "codec-core-1.4.0-release",
  "deploymentState": "PUBLISHING",
  "purls": [
    "pkg:maven/com.acme.training/codec-core@1.4.0"
  ]
}
~~~

Chưa báo release hoàn tất. Tiếp tục poll tới khi nhận:

~~~json
{
  "deploymentId": "dpl-2026-014-codec-core",
  "deploymentName": "codec-core-1.4.0-release",
  "deploymentState": "PUBLISHED",
  "purls": [
    "pkg:maven/com.acme.training/codec-core@1.4.0"
  ]
}
~~~

Khi PUBLISHED, chuyển sang kiểm tra POM/JAR trên repository endpoint và consumer test ở mục 9.

## 6. Thực hành B: mô phỏng AUTOMATIC

Dùng cùng release candidate, nhưng lần này chọn `AUTOMATIC`. Trong hệ thống thật, query parameter upload là:

~~~text
publishingType=AUTOMATIC
~~~

Sau khi Portal nhận bundle, luồng trạng thái có thể được mô phỏng như sau:

~~~mermaid
sequenceDiagram
    participant CI
    participant Portal
    participant Central
    CI->>Portal: Upload bundle (AUTOMATIC)
    Portal-->>CI: 201 Created + deploymentId
    Portal->>Portal: PENDING
    Portal->>Portal: VALIDATING
    Portal->>Portal: Validation passes
    Portal->>Portal: PUBLISHING
    Portal->>Central: Sync artifacts
    Central-->>Portal: Sync complete
    Portal-->>CI: PUBLISHED
~~~

Điền kết quả vào bảng:

| Mốc | Trạng thái mô phỏng | Việc CI phải làm |
| --- | --- | --- |
| Upload được tiếp nhận | PENDING | Lưu deployment ID |
| Validation bắt đầu | VALIDATING | Poll, áp dụng timeout |
| Validation đạt | VALIDATED hoặc chuyển tiếp sang publish | Không yêu cầu thao tác Publish thủ công |
| Portal đồng bộ | PUBLISHING | Tiếp tục poll |
| Phát hành hoàn tất | PUBLISHED | Xác minh URL artifact, lưu release evidence |

Tùy thời điểm poll, CI có thể không quan sát được mọi trạng thái trung gian. Ví dụ, deployment có thể chuyển từ VALIDATING sang PUBLISHING giữa hai lần gọi status. Điều quan trọng là xác định trạng thái cuối và xử lý đúng các lỗi được trả về.

Với AUTOMATIC, nếu validation đạt thì Portal tự tiếp tục publish. Vì vậy, phê duyệt release phải được đặt trước upload hoặc được thực hiện bằng release gate trong CI. Không chờ một người nhấn Publish sau khi upload như luồng USER_MANAGED.

## 7. Thực hành C: xử lý validation thất bại

Giả sử deployment thứ hai được tạo với bundle có POM thiếu thông tin SCM hoặc chữ ký không hợp lệ. Portal trả:

~~~json
{
  "deploymentId": "dpl-2026-014-codec-core-failed",
  "deploymentName": "codec-core-1.4.0-release",
  "deploymentState": "FAILED",
  "errors": [
    {
      "message": "Invalid signature for codec-core-1.4.0.jar"
    },
    {
      "message": "Missing required SCM metadata in POM"
    }
  ]
}
~~~

Đây là response minh họa để luyện cách đọc lỗi; nội dung và cấu trúc chi tiết của trường `errors` phụ thuộc lỗi thực tế.

### Cách xử lý

1. Dừng pipeline release; không gọi publish endpoint.
2. Lưu deployment ID và toàn bộ validation result trong incident/release record.
3. Xác định lỗi thuộc chữ ký, POM, file layout hay metadata.
4. Sửa cấu hình build hoặc nguồn tạo artifact.
5. Build lại từ cùng commit nếu chỉ sửa cấu hình phát hành; nếu sửa source, ghi lại commit mới và review lại.
6. Tạo bundle mới và kiểm tra lại toàn bộ file.
7. Upload thành một deployment mới.
8. Theo dõi deployment mới tới trạng thái phù hợp.
9. Chỉ cho phép publish khi validation đạt và reviewer xác nhận GAV, version, commit và bundle đúng.

Không sửa hoặc ghi đè nội dung của deployment đã upload. Khi bundle có lỗi, tạo deployment mới từ bundle đã sửa. Một release đã PUBLISHED trên Central có tính bất biến; nếu phát hiện lỗi sau publish, cần xử lý theo quy trình phát hành version mới và remediation tương ứng.

### Khi nào Drop deployment?

Publisher API cho phép xóa deployment ở trạng thái VALIDATED hoặc FAILED bằng DELETE tới deployment resource. Việc Drop phù hợp khi deployment không còn được dự định phát hành và không cần giữ làm bằng chứng điều tra.

Nếu đang mở yêu cầu hỗ trợ cho một deployment FAILED, không Drop trước khi Sonatype xem xét vì file của deployment có thể hữu ích cho quá trình hỗ trợ. Giữ deployment ID và validation errors để truy vết.

Nguồn: [Sonatype — Publisher API, Publish or Drop the Deployment](https://central.sonatype.org/publish/publish-portal-api/).

## 8. Thiết kế release gate và polling trong CI

Một pipeline không nên xem HTTP 201 sau upload là release thành công. HTTP 201 chỉ xác nhận deployment được tạo và trả deployment ID. Pipeline cần giữ ID, theo dõi trạng thái, áp dụng timeout và quyết định bước tiếp theo theo publishing type.

### Logic điều khiển ở mức khái niệm

~~~text
preflight_release()
deployment_id = upload_bundle(bundle, publishing_type)

if deployment_id is empty:
    fail("Upload was not accepted")

repeat until timeout:
    status = get_deployment_status(deployment_id)

    if status == PENDING or status == VALIDATING:
        wait_with_bounded_interval()
        continue

    if status == FAILED:
        collect_errors()
        fail("Validation or publishing failed")

    if status == VALIDATED:
        if publishing_type == USER_MANAGED:
            require_approval()
            publish_deployment(deployment_id)
        else:
            # AUTOMATIC: Portal proceeds to publishing
            wait_for_next_state()
        continue

    if status == PUBLISHING:
        wait_with_bounded_interval()
        continue

    if status == PUBLISHED:
        verify_public_artifacts()
        record_release_evidence()
        succeed()

fail("Deployment did not reach PUBLISHED before timeout")
~~~

Đây là pseudocode để thiết kế pipeline, không phải script có thể chạy trực tiếp. Cần xử lý lỗi HTTP, network retry, xác thực, timeout và response schema trong implementation thật.

### Các điểm kiểm soát bắt buộc

- **Preflight:** chỉ upload sau khi source, GAV, namespace, POM, JAR, sources/Javadoc, signature, checksum và approval đã đạt.
- **Identity:** lưu deployment ID ngay sau response upload.
- **Polling:** dùng khoảng chờ có giới hạn; không gọi status liên tục gây tải không cần thiết.
- **Timeout:** nếu chưa đạt trạng thái cuối trong thời gian cho phép, chuyển pipeline sang trạng thái chờ điều tra hoặc thất bại có kiểm soát.
- **USER_MANAGED:** chỉ gọi Publish sau khi validation đạt và reviewer chấp thuận.
- **AUTOMATIC:** không yêu cầu thao tác Publish sau upload; vẫn phải theo dõi PUBLISHING và PUBLISHED.
- **Failure:** lưu errors, không tiếp tục publish, sửa bundle và tạo deployment mới.
- **Success:** chỉ báo release thành công khi PUBLISHED và xác minh artifact từ Central.

### Thời gian chờ và retry

API status có thể trả lại cùng một trạng thái trong nhiều lần poll. Đây không phải lỗi. Chọn polling interval phù hợp với SLA của pipeline, có giới hạn tổng thời gian chờ và tránh vòng lặp gọi API liên tục.

Chỉ retry request status khi gặp lỗi mạng hoặc lỗi tạm thời theo chính sách retry của client. Nếu request upload timeout và client không biết Portal đã nhận bundle hay chưa, hãy kiểm tra Deployments trong Portal hoặc truy vấn theo thông tin đã lưu trước khi upload lại. Upload lặp có thể tạo nhiều deployment cho cùng một release candidate.

Không retry mù quáng một thao tác publish hoặc upload khi chưa xác định request trước đã được xử lý hay chưa.

## 9. Xác minh sau khi PUBLISHED

Trạng thái PUBLISHED là điều kiện cần để pipeline ghi nhận Portal đã phát hành deployment. Vẫn cần kiểm tra artifact từ góc nhìn consumer.

Với GAV mô phỏng `com.acme.training:codec-core:1.4.0`, Maven repository path là:

~~~text
com/acme/training/codec-core/1.4.0/
~~~

Kiểm tra POM và JAR trên Central:

~~~bash
curl --fail --head \
  https://repo.maven.apache.org/maven2/com/acme/training/codec-core/1.4.0/codec-core-1.4.0.pom

curl --fail --head \
  https://repo.maven.apache.org/maven2/com/acme/training/codec-core/1.4.0/codec-core-1.4.0.jar
~~~

Kiểm tra thêm sources/Javadoc nếu release có publish các file này. Nếu vừa chuyển sang PUBLISHED nhưng URL chưa phản hồi ngay, chờ đồng bộ và thử lại có giới hạn; không upload lại cùng version chỉ vì một lần kiểm tra quá sớm.

Sau đó chạy một consumer test trong môi trường sạch:

- Dùng Maven local repository mới hoặc Gradle User Home sạch.
- Không thêm `mavenLocal()` vào repository list của consumer.
- Resolve đúng GAV và version vừa phát hành.
- Chạy compile/test tối thiểu để xác nhận consumer lấy được dependency.
- Lưu command, timestamp và kết quả.

Central Search có thể cập nhật chậm hơn trạng thái deployment. Ưu tiên kiểm tra POM/JAR trực tiếp qua repository endpoint và consumer resolution; không chỉ dựa vào việc search result đã xuất hiện hay chưa.

## 10. Phiếu thực hành: ghi nhận quyết định theo trạng thái

Dùng bảng này để ghi lại kịch bản USER_MANAGED:

| Lần quan sát | deploymentState | Bằng chứng nhận được | Quyết định |
| --- | --- | --- | --- |
| 1 | PENDING | Deployment ID đã lưu | Chờ |
| 2 | VALIDATING | Portal đang kiểm tra | Chờ |
| 3 | VALIDATED | PURL và validation result khớp GAV | Yêu cầu reviewer phê duyệt |
| 4 | VALIDATED | Reviewer đã phê duyệt | Gọi Publish |
| 5 | PUBLISHING | Portal đang đồng bộ | Chờ |
| 6 | PUBLISHED | POM/JAR trả HTTP thành công | Ghi nhận release hoàn tất |

Với kịch bản AUTOMATIC, điền bảng tương ứng:

| Lần quan sát | deploymentState | Bằng chứng nhận được | Quyết định |
| --- | --- | --- | --- |
| 1 | PENDING | Deployment ID đã lưu | Chờ |
| 2 | VALIDATING | Portal đang kiểm tra | Chờ |
| 3 | PUBLISHING | Validation đạt và Portal tự phát hành | Chờ |
| 4 | PUBLISHED | POM/JAR truy cập được | Ghi nhận release hoàn tất |

Nếu một lần poll không quan sát thấy VALIDATED, không tự kết luận Portal bỏ qua validation. Deployment có thể chuyển trạng thái giữa hai lần lấy mẫu.

### Bài tập quyết định

Đọc mỗi tình huống và ghi hành động phù hợp:

1. Upload API trả HTTP 201 và deployment ID, nhưng chưa gọi status. Pipeline có được báo Published không?
2. Status trả PENDING ba lần liên tiếp. Có nên upload lại bundle không?
3. USER_MANAGED đạt VALIDATED. Pipeline có được tự báo release hoàn tất không?
4. AUTOMATIC đạt VALIDATED rồi chuyển PUBLISHING. Có cần người nhấn Publish không?
5. Deployment FAILED do chữ ký không hợp lệ. Có được gọi Publish endpoint không?
6. Upload request timeout trước khi client nhận deployment ID. Cần làm gì trước khi upload lại?
7. Deployment PUBLISHED nhưng Central URL trả 404 ngay ở lần kiểm tra đầu tiên. Cần phân biệt những khả năng nào?
8. Một deployment FAILED đang được Sonatype Support điều tra. Có nên Drop deployment để dọn danh sách không?

## 11. Đáp án và giải thích

1. **Không.** HTTP 201 và deployment ID chỉ xác nhận upload được tiếp nhận. Cần poll trạng thái.
2. **Không.** PENDING là trạng thái hợp lệ trong quá trình chờ validation. Tiếp tục theo dõi với interval và timeout có giới hạn.
3. **Không.** USER_MANAGED cần thao tác Publish sau khi validation đạt và reviewer phê duyệt. Sau đó chờ PUBLISHING rồi PUBLISHED.
4. **Không.** AUTOMATIC tự chuyển sang publish sau validation đạt. CI tiếp tục poll tới PUBLISHED.
5. **Không.** FAILED là trạng thái lỗi. Thu thập errors, sửa bundle, tạo deployment mới và chạy lại validation.
6. Kiểm tra Deployments trong Portal và dữ liệu client/log đã lưu để xác định request có được tiếp nhận hay chưa. Tránh upload lặp tạo deployment trùng cho cùng release candidate.
7. Có thể cần thêm thời gian đồng bộ, URL/path/GAV có thể sai, hoặc artifact chưa thực sự được publish đúng. Đối chiếu deployment ID, PURL, central path và thử lại có giới hạn trước khi quyết định remediation.
8. **Không nên.** Giữ deployment và errors để hỗ trợ điều tra. Chỉ Drop khi không còn cần deployment đó và không có yêu cầu giữ bằng chứng.

## 12. Checklist release và evidence

### Trước upload

- [ ] Namespace đã Verified và publisher có quyền.
- [ ] GAV, version và commit SHA đã được review.
- [ ] POM metadata hợp lệ.
- [ ] JAR, sources/Javadoc và classifier đúng release manifest.
- [ ] Chữ ký và checksum đã được xác minh.
- [ ] Bundle mở được và có danh sách file dự kiến.
- [ ] Security/content scan đạt.
- [ ] Reviewer phê duyệt release candidate.
- [ ] Publishing type USER_MANAGED hoặc AUTOMATIC đã được chọn có chủ đích.

### Trong deployment

- [ ] API upload trả deployment ID.
- [ ] Deployment ID được lưu trong CI run và release record.
- [ ] Publishing type được ghi nhận.
- [ ] Pipeline poll status với interval/timeout có giới hạn.
- [ ] VALIDATED chỉ được xem là validation pass.
- [ ] USER_MANAGED chỉ Publish sau khi reviewer phê duyệt.
- [ ] AUTOMATIC được theo dõi đến PUBLISHED.
- [ ] FAILED dừng release và lưu validation errors.
- [ ] Không upload lại hoặc Publish lại mù quáng khi kết quả request trước chưa rõ.

### Sau publish

- [ ] Deployment đạt PUBLISHED.
- [ ] PURL/GAV đúng release candidate.
- [ ] POM/JAR truy cập được trên Maven Central.
- [ ] Sources/Javadoc và classifier cần thiết có thể tải.
- [ ] Consumer test từ môi trường sạch resolve đúng version.
- [ ] Release record lưu deployment ID, GAV, version, commit SHA, bundle checksum, publishing type, validation result, người phê duyệt và thời điểm PUBLISHED.

### Mẫu release record

~~~yaml
release:
  gav: com.acme.training:codec-core:1.4.0
  commit: "<commit-sha>"
  ci_run: release-2026-014
  bundle: target/central-publishing/central-bundle.zip
  bundle_sha256: "<sha256>"
  publishing_type: USER_MANAGED
  deployment_id: "<deployment-id-returned-by-portal>"
  validation_state: VALIDATED
  publish_state: PUBLISHED
  approved_by: "<reviewer>"
  published_at: "<timestamp-with-timezone>"
  verification:
    pom_http: 200
    jar_http: 200
    clean_consumer_test: PASS
~~~

Các giá trị trong mẫu là placeholder hoặc dữ liệu mô phỏng. Không ghi Portal token, private key hay secret vào release record.

## 13. Tài liệu tham khảo chính thức

- [Sonatype — Portal Publisher API](https://central.sonatype.org/publish/publish-portal-api/): upload bundle, deployment ID, trạng thái, publish và drop deployment.
- [Sonatype — Central Publisher Portal Guide](https://central.sonatype.org/publish/publish-portal-guide/): validation, validation results và publish component.
- [Sonatype — Publishing by Using the Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/): skipUpload, autoPublish, waitUntil và output bundle.
- [Sonatype — Publishing Requirements](https://central.sonatype.org/publish/requirements/): POM, sources/Javadoc, signatures và checksums.
- [Sonatype — What Happened to My Deployments?](https://central.sonatype.org/faq/what-happened-to-my-deployments/): deployment history và thời hạn lưu trên Portal.

