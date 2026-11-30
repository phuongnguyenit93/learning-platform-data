# Thiết kế lần chạy lại CI dựa trên deployment và tọa độ đã có

Pipeline phát hành thư viện JVM lên Maven Central thường gồm nhiều bước: build, tạo POM và JAR bổ sung, ký, đóng gói, upload, validation, publish và kiểm tra sau phát hành. Nếu một job bị timeout hoặc runner mất kết nối giữa chừng, người vận hành có thể không biết Portal đã nhận bundle hay chưa. Chạy lại toàn bộ pipeline một cách máy móc có thể tạo deployment trùng, gửi lại cùng GAV hoặc cố ghi đè một version đã được phát hành.

Một lần chạy lại an toàn phải dựa trên **trạng thái deployment đã có và tọa độ artifact đang được xử lý**. CI cần lưu deployment ID, danh sách GAV/PURL, checksum của bundle, commit/tag và publishing type; khi được chạy lại, pipeline đọc hồ sơ này rồi quyết định tiếp tục theo dõi, yêu cầu publish, sửa bundle hay kết thúc thành công.

## 1. Xem release là một quy trình có trạng thái

Một pipeline release không chỉ là chuỗi lệnh có thể chạy lại từ đầu. Nó tạo ra một deployment trên Central Portal và deployment đó có vòng đời riêng. CI cần giữ được mối liên hệ giữa:

- Source revision hoặc Git tag đã phát hành.
- Tọa độ GAV của từng component.
- Bundle thực tế đã upload.
- Deployment ID do Portal trả về.
- Publishing type: AUTOMATIC hoặc USER_MANAGED.
- Trạng thái deployment và kết quả validation.

Mô hình tổng quát:

~~~text
Release tag + danh sách GAV
           |
           v
Build và kiểm tra artifact
           |
           v
Tạo bundle + checksum + chữ ký
           |
           v
Lưu bundle và release manifest
           |
           v
Upload đúng một lần -> deployment ID
           |
           v
Truy vấn trạng thái theo deployment ID
           |
      +----+-----+----------------+
      |          |                |
      v          v                v
   FAILED    VALIDATED         PUBLISHING
      |          |                |
      v          v                v
 Sửa bundle   Approval/       Theo dõi tiếp
 và tạo ID    publish
 mới             |
                 v
             PUBLISHED
                 |
                 v
          Xác minh GAV và file
~~~

Khi pipeline chạy lại, nó cần khôi phục trạng thái từ release manifest hoặc kho lưu trạng thái bền vững. Không dựa vào biến môi trường hay file tạm của runner trước vì runner có thể đã bị hủy.

## 2. Dùng tọa độ làm khóa nhận diện lần phát hành

GAV xác định component được phát hành:

~~~text
groupId:artifactId:version
~~~

Ví dụ:

~~~text
org.example.tools:date-kit:1.2.0
~~~

Với dự án multi-module, một bundle có thể chứa nhiều tọa độ. Khi đó, release identity phải chứa toàn bộ danh sách GAV/PURL dự kiến, không chỉ tọa độ của module root.

Một khóa release nội bộ có thể được tạo từ:

~~~text
namespace + sorted(GAV list) + source revision
~~~

Ví dụ manifest nhận diện:

~~~yaml
releaseKey: "com.acme.platform:runtime-api:2.1.0"
gitTag: "runtime-api-v2.1.0"
gitCommit: "4f9a6d2..."
publishingType: "USER_MANAGED"
coordinates:
  - "com.acme.platform:runtime-api:2.1.0"
~~~

Với nhiều module, danh sách coordinates cần được sắp xếp và lưu đầy đủ. Có thể dùng releaseKey để khóa đồng thời và tra cứu hồ sơ CI. Deployment ID vẫn là định danh chính thức của deployment trên Portal; releaseKey không thay thế deployment ID.

### Không dùng deployment name làm khóa duy nhất

Deployment name là tên hiển thị giúp người vận hành nhận diện bundle. Nó không thay thế deployment ID và không nên được xem là khóa duy nhất. Hai lần upload có thể có tên gần giống nhau hoặc cùng tên.

### Không chỉ dựa vào pipeline run ID

Pipeline run ID phân biệt lần thực thi CI, nhưng không nhận diện cùng một release. Hai lần chạy lại cùng tag và GAV có thể có run ID khác nhau. Nếu dùng run ID làm khóa duy nhất, pipeline có thể tạo deployment mới mỗi khi retry dù deployment cũ vẫn đang xử lý.

## 3. Lưu release manifest sau khi tạo bundle

Trước khi upload, CI nên tạo một manifest chứa thông tin đủ để lần chạy sau tiếp tục đúng deployment. Ví dụ:

~~~yaml
schemaVersion: 1
releaseKey: "org.example.tools:date-kit:1.2.0"
source:
  gitTag: "date-kit-1.2.0"
  gitCommit: "4f9a6d2..."
build:
  mavenVersion: "3.9.9"
  javaVersion: "17"
  pipelineRun: "release-1842"
bundle:
  file: "central-bundle.zip"
  sha256: "9b3f...example"
  createdAt: "2026-11-30T08:30:00Z"
portal:
  deploymentId: "28570f16-da32-4c14-bd2e-c1acc0782365"
  deploymentName: "date-kit-1.2.0"
  publishingType: "USER_MANAGED"
  lastKnownState: "VALIDATING"
coordinates:
  - "org.example.tools:date-kit:1.2.0"
~~~

Các giá trị trong ví dụ chỉ minh họa. Manifest thực tế cần được cập nhật sau mỗi chuyển trạng thái quan trọng:

- Sau khi tạo bundle: ghi đường dẫn, SHA-256, revision và GAV.
- Sau khi upload nhận HTTP 201: ghi deployment ID và deployment name.
- Sau mỗi lần truy vấn: ghi state, thời điểm và PURL nếu API trả về.
- Sau publish: ghi thời điểm, trạng thái PUBLISHED và kết quả kiểm tra artifact.
- Khi FAILED: lưu payload errors và liên kết đến log/Validation Results.

Lưu manifest và bundle trong artifact store hoặc hệ thống lưu trữ bền vững có phân quyền. Không chỉ để trong workspace tạm của runner. Không lưu user token, private key hoặc passphrase trong manifest.

## 4. Upload một lần và giữ lại deployment ID

Portal Publisher API nhận bundle qua POST /api/v1/publisher/upload. Request multipart có phần tên bundle; khi upload thành công, API trả HTTP 201 và body dạng text là deployment ID.

Ví dụ:

~~~bash
curl --request POST \
  --header "Authorization: Bearer $CENTRAL_AUTH" \
  --form "bundle=@central-bundle.zip" \
  "https://central.sonatype.com/api/v1/publisher/upload?name=date-kit-1.2.0&publishingType=USER_MANAGED"
~~~

Trong pipeline, bước upload cần:

1. Tính SHA-256 của bundle và lưu cùng release manifest.
2. Gửi đúng bundle đã kiểm tra.
3. Chỉ khi nhận được deployment ID mới đánh dấu upload đã được xác nhận.
4. Ghi ID ngay vào kho trạng thái bền vững.
5. Chuyển sang bước theo dõi deployment bằng ID đó.

Không upload lại chỉ vì bước sau bị timeout. Nếu đã có deployment ID, dùng ID cũ để truy vấn status.

### Trường hợp response upload bị mất

Một tình huống khó xử lý là CI gửi request, Portal nhận bundle và tạo deployment, nhưng kết nối bị ngắt trước khi runner nhận được response 201. Pipeline không biết deployment ID.

Trong trường hợp này:

- Không lập tức gửi lại cùng bundle.
- Tìm deployment trong Central Portal theo deployment name, namespace, thời điểm và người phát hành.
- Đối chiếu bundle/release tag và các tọa độ dự kiến để nhận diện deployment đúng.
- Khi tìm được deployment, ghi lại ID vào manifest rồi tiếp tục status polling.
- Nếu chưa xác định được Portal đã nhận request hay chưa, dừng để điều tra; chỉ retry upload sau khi đã kiểm tra để tránh tạo deployment trùng.

Status endpoint yêu cầu deployment ID; tài liệu Publisher API không mô tả một thao tác status tra cứu trực tiếp bằng GAV. Vì vậy, không tự dựng URL status theo tọa độ. Nếu không tìm được deployment trong Portal, thu thập thời điểm, tên bundle và log request để xử lý với Central Support khi cần.

## 5. Truy vấn deployment hiện có thay vì tạo deployment mới

Khi manifest đã có deployment ID, CI gọi POST /api/v1/publisher/status với query parameter id:

~~~bash
curl --request POST \
  --header "Authorization: Bearer $CENTRAL_AUTH" \
  "https://central.sonatype.com/api/v1/publisher/status?id=$DEPLOYMENT_ID"
~~~

Response thường chứa deploymentId, deploymentName, deploymentState và purls. Khi FAILED, response có thêm errors để cung cấp ngữ cảnh.

Ví dụ response:

~~~json
{
  "deploymentId": "28570f16-da32-4c14-bd2e-c1acc0782365",
  "deploymentName": "date-kit-1.2.0",
  "deploymentState": "VALIDATED",
  "purls": [
    "pkg:maven/org.example.tools/date-kit@1.2.0"
  ]
}
~~~

CI cần xác nhận deploymentId trong response đúng với ID đang được resume. Nếu có purls, đối chiếu chúng với danh sách GAV trong manifest. Nếu danh sách không khớp, không publish tự động; chuyển sang review vì deployment có thể chứa module khác hoặc bundle không đúng release.

## 6. Ma trận quyết định khi chạy lại CI

Trạng thái deployment quyết định bước tiếp theo. Không dùng một lệnh deploy chung cho mọi trường hợp.

| Trạng thái hiện tại | Ý nghĩa | Hành động khi rerun |
| --- | --- | --- |
| Chưa có deployment ID, build chưa upload | Chưa có bằng chứng Portal đã nhận bundle | Tiếp tục build/kiểm tra; upload khi đã có bundle hợp lệ |
| Upload có kết quả không rõ, chưa lưu ID | Request có thể đã tạo deployment nhưng response bị mất | Tìm deployment trong Portal; không upload lại mù quáng |
| PENDING | Portal đã nhận deployment, đang chờ validation | Tiếp tục polling cùng ID |
| VALIDATING | Portal đang kiểm tra bundle | Tiếp tục polling cùng ID |
| VALIDATED + USER_MANAGED | Validation thành công, chờ xác nhận publish | Review GAV/bundle; sau approval, publish deployment ID hiện tại |
| VALIDATED + AUTOMATIC | Validation thành công trong luồng tự động | Tiếp tục polling; không gửi lệnh publish thủ công |
| PUBLISHING | Portal đang đồng bộ artifact lên Maven Central | Tiếp tục polling cùng ID; không upload lại |
| PUBLISHED | Deployment đã phát hành thành công | Xác minh artifact và kết thúc thành công; không phát hành lại cùng GAV |
| FAILED do validation | Bundle không đạt kiểm tra | Lưu errors, sửa build, tạo bundle mới và upload thành deployment mới |
| FAILED trong hoặc sau publishing | Có lỗi ở bước chuyển artifact | Giữ bằng chứng, kiểm tra trạng thái artifact và liên hệ support khi cần; không tự động upload lại |

Điểm quan trọng: **FAILED không phải lúc nào cũng có cùng cách xử lý**. Validation failure có thể được khắc phục bằng bundle mới; publishing failure cần xác định artifact đã được chuyển một phần hay chưa và có cần Sonatype hỗ trợ hay không.

## 7. Tiếp tục từ VALIDATED và PUBLISHING

### VALIDATED với USER_MANAGED

Nếu deployment được upload với publishingType USER_MANAGED và state là VALIDATED, có thể yêu cầu publish bằng:

~~~bash
curl --request POST \
  --header "Authorization: Bearer $CENTRAL_AUTH" \
  "https://central.sonatype.com/api/v1/publisher/deployment/$DEPLOYMENT_ID"
~~~

API trả HTTP 204 khi yêu cầu publish được chấp nhận. Sau đó CI tiếp tục truy vấn status đến PUBLISHED.

Trước khi gửi lệnh publish, nên kiểm tra:

- Deployment ID khớp manifest.
- GAV/PURL khớp danh sách dự kiến.
- Bundle checksum khớp bản đã được review.
- Validation Results không còn lỗi.
- Người có thẩm quyền đã phê duyệt release.

Không tạo deployment mới chỉ vì lần chạy trước dừng sau khi validation thành công. Deployment đã VALIDATED chính là đối tượng cần tiếp tục publish.

### VALIDATED với AUTOMATIC

Với publishingType AUTOMATIC, Portal tự tiếp tục publish sau khi validation thành công. Nếu CI chạy lại khi state đang VALIDATED, trước hết kiểm tra publishingType trong manifest và tiếp tục polling. Không gọi endpoint publish thủ công theo thói quen của luồng USER_MANAGED.

### PUBLISHING

Khi state là PUBLISHING, lệnh publish đã được chấp nhận hoặc Portal đang tự động publish. Tiếp tục truy vấn status với cùng deployment ID. Nếu thời gian xử lý vượt timeout của pipeline, lưu ID và kết thúc job theo trạng thái pending/resumable; lần chạy tiếp theo sẽ tiếp tục kiểm tra ID cũ.

Không coi timeout của CI là bằng chứng deployment thất bại. Timeout có thể chỉ có nghĩa runner đã hết thời gian chờ trong khi Portal vẫn đang làm việc.

## 8. Xử lý FAILED mà không làm mất bằng chứng

Khi status trả FAILED, lưu nguyên payload errors và mở Validation Results trong Portal. Không tự giả định errors luôn là một chuỗi hoặc một cấu trúc JSON con cố định; client nên giữ nguyên dữ liệu API trả về.

### Validation failure

Nếu lỗi xảy ra ở validation:

1. Lưu deployment ID, bundle checksum, errors và ảnh/chụp nội dung Validation Results nếu quy trình nội bộ cho phép.
2. Phân loại lỗi: namespace/GAV, POM metadata, source/Javadoc, checksum, chữ ký, Maven Repository Layout hoặc archive.
3. Sửa cấu hình/build tại source repository.
4. Tạo bundle mới từ revision được duyệt.
5. Kiểm tra checksum, POM, artifact và chữ ký trước khi upload.
6. Upload bundle sửa lỗi để tạo deployment ID mới.
7. Ghi ID mới vào manifest và theo dõi độc lập.

Sonatype hướng dẫn sửa các lỗi trong local build rồi gửi một deployment mới với ZIP đã cập nhật. Giữ deployment FAILED cũ trong hồ sơ để truy vết; nếu đang cần Central Support điều tra, không drop deployment đó vì các tệp gắn với deployment có thể hữu ích.

### Publishing failure

Nếu deployment đã ở PUBLISHING rồi chuyển FAILED, không áp dụng máy móc quy trình validation failure. Trước khi gửi lại:

- Lưu errors và deployment ID.
- Kiểm tra đường dẫn Central của từng PURL/GAV xem artifact đã xuất hiện hay chưa.
- Đối chiếu trạng thái trên Portal và Central Status.
- Nếu không rõ kết quả hoặc có khả năng publish một phần, giữ deployment và liên hệ Central Support.
- Chỉ tạo deployment thay thế khi đã xác định trạng thái và cách xử lý phù hợp.

Không drop deployment FAILED nếu đang cần Sonatype hỗ trợ; API documentation nêu rõ các tệp đính kèm có thể hữu ích cho yêu cầu hỗ trợ.

## 9. Tọa độ đã PUBLISHED là bất biến

Maven Central không cho phép sửa, xóa hoặc thay nội dung component sau khi đã release/publish. Nếu artifact có lỗi, nhà phát hành phải tạo một version mới.

Ví dụ:

~~~text
Đã phát hành:
org.example.tools:date-kit:1.2.0

Không được upload lại nội dung khác dưới:
org.example.tools:date-kit:1.2.0

Phát hành bản sửa:
org.example.tools:date-kit:1.2.1
~~~

Do đó, trước khi chạy lại CI cho một GAV:

1. Kiểm tra manifest và deployment ID trước.
2. Nếu state là PUBLISHED, xem release đã hoàn tất; không upload lại.
3. Nếu không có deployment ID, kiểm tra repository theo đường dẫn GAV và Portal Deployments để phát hiện lần phát hành trước.
4. Nếu GAV đã tồn tại trên Central, dừng release với kết quả duplicate/immutable; không retry upload.
5. Nếu cần sửa nội dung đã publish, tăng version và tạo release mới.

Lỗi 403 hoặc thông báo không cho phép cập nhật artifact có thể cho thấy pipeline đang cố phát hành lại một tọa độ đã tồn tại. Đây không phải lỗi mạng có thể giải quyết bằng retry liên tục.

## 10. Thiết kế pipeline có bước resume

Một thiết kế thực tế có thể tách pipeline thành các job:

| Job | Đầu vào | Đầu ra bền vững |
| --- | --- | --- |
| prepare | Git tag, commit, version, danh sách module | POM và danh sách GAV dự kiến |
| build | Revision và môi trường đã ghim | JAR, sources, Javadoc, test report |
| package | Artifact đã kiểm tra | Bundle, SHA-256, manifest chưa có deployment ID |
| upload | Bundle và publishing type | Deployment ID được ghi vào manifest |
| monitor | Deployment ID | State, PURL, errors, thời điểm kiểm tra |
| approve/publish | Deployment VALIDATED và USER_MANAGED | Kết quả lệnh publish |
| verify | Deployment PUBLISHED | Kết quả kiểm tra URL artifact và release record |

### Quy tắc khi trigger lại

Khi một người bấm rerun hoặc CI tự retry:

1. Tìm release manifest theo releaseKey.
2. Nếu đã có deployment ID, truy vấn status ID đó.
3. Nếu state còn xử lý, resume monitor.
4. Nếu VALIDATED/USER_MANAGED, chờ approval hoặc tiếp tục publish theo chính sách.
5. Nếu PUBLISHED, chạy verify nếu bước này chưa hoàn tất rồi kết thúc.
6. Nếu FAILED, phân loại lỗi trước khi quyết định tạo bundle mới.
7. Chỉ build/upload lại khi chưa có deployment đang hoạt động hoặc đã có quyết định sửa bundle rõ ràng.

Một tham số RESUME_DEPLOYMENT_ID có thể được dùng cho thao tác vận hành thủ công, nhưng CI phải đối chiếu nó với release manifest và GAV dự kiến. Không chấp nhận một deployment ID bất kỳ chỉ vì người gọi cung cấp.

## 11. Pseudocode cho lần chạy tiếp theo

Ví dụ logic điều phối:

~~~text
release = loadManifest(releaseKey)

if release is missing:
    buildAndValidate()
    bundle = createBundle()
    saveManifest(bundleChecksum, coordinates, sourceRevision)
    deploymentId = upload(bundle)
    saveManifest(deploymentId)

status = queryStatus(release.deploymentId)

if status.deploymentId != release.deploymentId:
    stop("Deployment identity mismatch")

if status.purls do not match release.coordinates:
    stop("Unexpected coordinates; require review")

switch status.deploymentState:
    case PENDING:
    case VALIDATING:
    case PUBLISHING:
        scheduleResume(release.deploymentId)

    case VALIDATED:
        if release.publishingType == USER_MANAGED:
            requireApproval()
            publish(release.deploymentId)
            scheduleResume(release.deploymentId)
        else:
            scheduleResume(release.deploymentId)

    case PUBLISHED:
        verifyPublishedCoordinates(release.coordinates)
        markComplete()

    case FAILED:
        saveRawErrors(status.errors)
        classifyFailure()
        requireDecisionBeforeNewUpload()
~~~

Đây là pseudocode, không phải API client có thể chạy trực tiếp. Cần bổ sung xử lý lỗi HTTP, timeout, retry/backoff, lock, lưu trạng thái nguyên tử và xác thực người phê duyệt.

## 12. Ngăn hai lần chạy đồng thời phát hành cùng GAV

Hai pipeline có thể được kích hoạt gần như cùng lúc bởi tag, retry tự động hoặc thao tác thủ công. Nếu cả hai đều thấy chưa có deployment ID, chúng có thể cùng upload một bundle.

Nên tạo khóa đồng thời theo tập tọa độ release:

~~~text
lock key = namespace + sorted(GAV coordinates)
~~~

Quy trình:

1. Lấy distributed lock trước khi kiểm tra manifest và deployment.
2. Đọc lại trạng thái mới nhất sau khi lấy lock.
3. Nếu đã có deployment ID, resume deployment đó.
4. Nếu chưa có, chỉ một pipeline được tạo bundle/upload.
5. Ghi deployment ID bền vững trước khi nhả lock.
6. Các lần chạy sau đọc manifest đã cập nhật và không upload lần nữa.

Với multi-module, lock phải bao phủ toàn bộ tọa độ trong bundle để tránh một pipeline khác phát hành một phần cùng release set. Lock trong bộ nhớ của runner không đủ nếu CI có nhiều worker hoặc nhiều máy.

## 13. Retry theo loại lỗi

Retry chỉ phù hợp với lỗi tạm thời. Không retry mọi lỗi theo cùng một chính sách.

| Loại lỗi | Có nên retry tự động? | Cách xử lý |
| --- | --- | --- |
| Timeout khi truy vấn status | Có, có giới hạn | Gọi lại cùng deployment ID với exponential backoff |
| HTTP 429 hoặc 5xx tạm thời | Có, có giới hạn | Tôn trọng Retry-After nếu có; backoff và giữ deployment ID |
| HTTP 401 | Không lặp vô hạn | Kiểm tra Portal token, header và secret mapping |
| HTTP 403 | Không lặp vô hạn | Kiểm tra quyền namespace, GAV và khả năng tọa độ đã được phát hành |
| HTTP 400 do bundle/request | Không gửi lại nguyên request | Sửa cấu trúc request hoặc bundle rồi tạo deployment mới khi phù hợp |
| FAILED do validation | Không retry cùng bundle không đổi | Đọc errors, sửa build, tạo bundle mới |
| PENDING/VALIDATING/PUBLISHING | Không upload lại | Tiếp tục status polling cùng ID |
| PUBLISHED | Không retry publish/upload | Xác minh artifact và kết thúc |
| Mất response upload, không biết ID | Không upload lại ngay | Tra cứu Portal theo tên/thời điểm và khôi phục deployment ID |

Exponential backoff có thể bắt đầu bằng vài giây, tăng dần và có giới hạn tối đa; con số cụ thể phụ thuộc timeout và giới hạn API. Luôn đặt tổng thời gian chờ để job không giữ runner vô thời hạn. Nếu hết thời gian, ghi trạng thái resumable và kết thúc job có kiểm soát.

## 14. Xác minh sau khi deployment PUBLISHED

PUBLISHED là trạng thái cuối mà Portal báo deployment đã được upload thành công lên Maven Central. CI vẫn nên kiểm tra nội dung thực tế:

- PURL trong response khớp GAV dự kiến.
- POM ở đường dẫn Maven Repository Layout trả về nội dung đúng.
- JAR chính, source JAR và Javadoc JAR có thể tải nếu publication yêu cầu.
- Chữ ký và checksum khớp các artifact đã lưu trong bundle.
- Không thiếu module trong release set.
- Release manifest được đánh dấu hoàn tất với deployment ID, thời điểm và checksum.

Không dùng kết quả tìm kiếm Maven Central làm tín hiệu duy nhất vì chỉ mục tìm kiếm có thể cập nhật chậm hơn repository. Kiểm tra URL repository trực tiếp theo GAV và ghi nhận kết quả tải.

## 15. Lưu hồ sơ và thời hạn deployment

Central Portal dọn các deployment cũ trong tab Deployments sau 90 ngày. CI không nên dựa vào giao diện Portal như kho lưu lịch sử lâu dài.

Release record nên giữ:

| Trường | Giá trị |
| --- | --- |
| releaseKey | Khóa release nội bộ dựa trên namespace/GAV |
| deploymentId | ID do Portal trả về |
| coordinates/PURLs | Danh sách module trong bundle |
| source revision | Git tag và commit |
| bundle checksum | SHA-256 của bundle đã upload |
| publishingType | AUTOMATIC hoặc USER_MANAGED |
| trạng thái cuối | PUBLISHED hoặc FAILED |
| validation errors | Payload lỗi nguyên bản khi thất bại |
| publish approval | Người duyệt và thời điểm, nếu dùng USER_MANAGED |
| verification result | Kết quả kiểm tra URL, checksum và chữ ký sau publish |

Không lưu token, private key hoặc passphrase. Nếu cần điều tra sau thời hạn Portal dọn deployment, hồ sơ CI giúp cung cấp deployment ID và dữ liệu cho Central Support.

## 16. Tình huống minh họa

### Tình huống A: CI timeout khi deployment đang VALIDATING

Lần chạy đầu upload thành công, lưu deployment ID rồi timeout trong bước polling. Lần chạy thứ hai tìm thấy manifest và gọi status bằng ID cũ.

**Hành động:** Tiếp tục polling cùng deployment ID. Không build/upload lại cùng bundle chỉ vì job đầu đã timeout.

### Tình huống B: CI dừng sau VALIDATED

Deployment dùng USER_MANAGED và đã qua validation. Job bị hủy trước bước publish.

**Hành động:** Rerun đọc manifest, xác nhận GAV/PURL và bundle checksum, yêu cầu approval nếu chính sách cần, sau đó POST publish với deployment ID cũ. Tiếp tục polling đến PUBLISHED.

### Tình huống C: Validation FAILED do thiếu Javadoc

Deployment thất bại vì bundle thiếu Javadoc JAR. Nhóm sửa build và tạo lại bundle.

**Hành động:** Lưu errors của deployment cũ, tạo deployment mới từ bundle đã sửa và ghi deployment ID mới. Chỉ dùng lại GAV nếu component chưa được publish và không có deployment khác đang phát hành tọa độ đó.

### Tình huống D: Upload timeout trước khi nhận deployment ID

Runner gửi bundle nhưng mất kết nối trước khi đọc response. Không biết Portal đã nhận hay chưa.

**Hành động:** Tra cứu tab Deployments bằng tên bundle, thời điểm và namespace; đối chiếu nội dung release. Khi xác định được deployment, ghi ID và resume. Không retry upload mù quáng.

### Tình huống E: Rerun sau khi PUBLISHED

Người vận hành bấm rerun vì muốn xác nhận pipeline xanh. Manifest cho biết deployment đã PUBLISHED.

**Hành động:** Chạy lại bước verify artifact nếu cần, sau đó kết thúc thành công. Không gọi upload hoặc publish lần nữa cho cùng GAV.

### Tình huống F: Cùng GAV đã được phát hành từ pipeline khác

Manifest cục bộ không có deployment ID nhưng URL repository đã chứa tọa độ GAV dự kiến.

**Hành động:** Dừng upload. Đối chiếu POM, artifact và release record của tổ chức. Nếu GAV đã phát hành, không ghi đè; dùng version mới cho nội dung thay đổi.

## 17. Checklist thiết kế CI rerun

- [ ] Mỗi release có releaseKey gắn với namespace và toàn bộ GAV.
- [ ] Bundle được lưu bền vững cùng SHA-256 và source revision.
- [ ] Deployment ID được ghi ngay sau response upload HTTP 201.
- [ ] Lần rerun đọc manifest và truy vấn ID cũ trước khi upload.
- [ ] Khi mất response upload, CI tra cứu Portal trước khi retry.
- [ ] Trạng thái deployment quyết định hành động tiếp theo.
- [ ] USER_MANAGED có approval gate trước publish.
- [ ] AUTOMATIC tiếp tục polling, không gửi publish thủ công.
- [ ] FAILED được phân loại validation hay publishing trước khi tạo deployment mới.
- [ ] FAILED cần support được giữ nguyên, không drop.
- [ ] PUBLISHED được xác minh và không upload lại cùng GAV.
- [ ] Có distributed lock cho các release set trùng tọa độ.
- [ ] Retry chỉ áp dụng cho lỗi tạm thời; có backoff và timeout.
- [ ] Release manifest lưu ngoài runner và không chứa secrets.
- [ ] Hồ sơ deployment được lưu lâu hơn thời hạn hiển thị trên Portal nếu tổ chức cần kiểm toán.

## 18. Bài tập thực hành

### Bài tập 1: Timeout khi đang VALIDATING

Pipeline upload bundle nhận HTTP 201 và lưu deployment ID. Job timeout khi status API vẫn trả VALIDATING.

**Câu hỏi:** Lần chạy lại nên bắt đầu từ bước nào?

**Đáp án:** Đọc manifest, truy vấn status bằng deployment ID đã lưu và tiếp tục polling. Không tạo bundle/upload mới chỉ vì job trước timeout.

### Bài tập 2: Mất response upload

CI gửi request upload nhưng mất kết nối trước khi nhận deployment ID.

**Câu hỏi:** Có nên gửi lại POST upload ngay không?

**Đáp án:** Không. Kiểm tra tab Deployments theo tên bundle, namespace và thời điểm để tìm deployment đã được tạo. Khi khôi phục được ID, lưu vào manifest. Chỉ retry sau khi xác định không có deployment tương ứng.

### Bài tập 3: VALIDATED với USER_MANAGED

Deployment đã VALIDATED, publishingType là USER_MANAGED, nhưng job dừng trước khi gọi publish.

**Câu hỏi:** Rerun có cần upload bundle mới không?

**Đáp án:** Không. Sau khi đối chiếu deployment ID, GAV và bundle checksum, tiếp tục bước approval/publish trên deployment hiện tại rồi theo dõi đến PUBLISHED.

### Bài tập 4: FAILED do validation

Validation báo thiếu sources JAR. Nhóm đã sửa cấu hình tạo source archive.

**Câu hỏi:** Có thể thay file trong deployment FAILED cũ không?

**Đáp án:** Không nên giả định có thể thay nội dung deployment đã upload. Tạo bundle mới, kiểm tra nội dung và upload thành deployment mới. Lưu deployment FAILED cũ để truy vết hoặc hỗ trợ.

### Bài tập 5: Deployment đã PUBLISHED

Một người vận hành rerun release job cho GAV đã PUBLISHED vì muốn chạy lại bước kiểm tra.

**Câu hỏi:** Pipeline nên làm gì?

**Đáp án:** Chạy bước verify sau publish nếu chưa hoàn tất, cập nhật release record rồi kết thúc thành công. Không upload lại hoặc sửa artifact dưới cùng GAV.

### Bài tập 6: Hai pipeline chạy đồng thời

Hai runner nhận cùng Git tag và cùng danh sách GAV; cả hai đều đọc manifest trước khi có deployment ID.

**Câu hỏi:** Cần cơ chế gì để tránh hai lần upload?

**Đáp án:** Dùng distributed lock theo namespace và tập GAV. Pipeline lấy lock trước khi kiểm tra trạng thái, chỉ một runner được tạo bundle/upload; runner còn lại đọc deployment ID đã được lưu và resume.

### Bài tập 7: FAILED sau PUBLISHING

Deployment chuyển từ PUBLISHING sang FAILED. Pipeline tự động định upload lại bundle.

**Câu hỏi:** Vì sao cần dừng quyết định tự động này?

**Đáp án:** Đây là lỗi ở giai đoạn publishing, có thể cần xác định trạng thái artifact trên Central hoặc yêu cầu Sonatype hỗ trợ. Lưu errors, kiểm tra PURL/đường dẫn repository và giữ deployment để điều tra trước khi quyết định tạo deployment thay thế.

Một lần chạy lại CI an toàn phải **tiếp tục deployment đã có khi trạng thái còn hiệu lực, chỉ tạo deployment mới khi bundle thực sự cần sửa và không phát hành lại GAV đã PUBLISHED**. Lưu deployment ID, tọa độ, checksum và trạng thái trong release manifest giúp pipeline có thể resume sau timeout, tránh upload trùng và giữ được lịch sử phát hành để điều tra.

## Tài liệu tham khảo chính thức

- [Sonatype: Publishing by Using the Portal Publisher API](https://central.sonatype.org/publish/publish-portal-api/) — upload, deployment ID, status, publish và drop.
- [Sonatype: Central Publisher Portal Guide](https://central.sonatype.org/publish/publish-portal-guide/) — validation, publish và thời hạn hiển thị deployment.
- [Sonatype: Can I Change, Modify, Delete, Remove, or Update a Component on Central?](https://central.sonatype.org/faq/can-i-change-a-component/) — tính bất biến của component đã phát hành.
- [Sonatype: Requirements](https://central.sonatype.org/publish/requirements/) — metadata POM, sources/Javadoc, checksum và chữ ký.
- [Sonatype: What Happened to My Deployments?](https://central.sonatype.org/faq/what-happened-to-my-deployments/) — dọn deployment cũ sau 90 ngày.

Kiểm tra tài liệu/API chính thức trước khi triển khai client vì trạng thái, giới hạn và response schema có thể được cập nhật.
