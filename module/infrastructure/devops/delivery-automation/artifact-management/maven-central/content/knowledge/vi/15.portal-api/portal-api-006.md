# Theo dõi trạng thái và đọc chi tiết lỗi validation

Sau khi upload deployment bundle, Central Publisher Portal tiếp nhận yêu cầu và đưa bundle qua quy trình validation. Việc upload thành công chỉ xác nhận Portal đã nhận bundle và tạo deployment; nó chưa chứng minh artifact đã đạt validation hoặc đã được công bố trên Maven Central.

Để theo dõi một lần phát hành, cần lưu deployment ID, gọi endpoint status bằng đúng ID đó, đọc trường deploymentState và kiểm tra errors khi trạng thái FAILED. Nếu cần biết chính xác quy tắc nào thất bại, mở deployment tương ứng trên Central Publisher Portal và đọc phần Validation Results. API cung cấp trạng thái và ngữ cảnh lỗi; giao diện Portal hiển thị các kiểm tra thất bại để người phát hành sửa bundle.

Bài học thuộc chương **Portal và API** trong quy trình xuất bản thư viện JVM lên Maven Central. Người học sẽ thực hành theo dõi trạng thái từ lúc upload đến khi publish, phân biệt lỗi HTTP với lỗi validation, đọc phản hồi JSON, xử lý lỗi theo loại artifact và tích hợp thông báo trạng thái vào CI/CD.

Sau bài học, bạn có thể:

- Lưu và sử dụng deployment ID để theo dõi đúng lần phát hành.
- Gọi POST status và đọc các trạng thái PENDING, VALIDATING, VALIDATED, PUBLISHING, PUBLISHED, FAILED.
- Phân biệt upload được chấp nhận, validation thành công và publish hoàn tất.
- Đọc trường errors mà không giả định cấu trúc JSON cố định.
- Đối chiếu lỗi API với Validation Results trên Portal và tìm file/component liên quan.
- Sửa lỗi bundle, tạo deployment mới và giữ lại dữ liệu cần thiết để điều tra.
- Thiết kế polling hoặc webhook để theo dõi release trong CI/CD.

## 1. Vòng đời của một deployment

Central Publisher Portal xử lý deployment theo các giai đoạn. Sau khi upload được chấp nhận, API trả deployment ID. ID này là khóa tham chiếu cho các request status tiếp theo.

| Trạng thái | Ý nghĩa | Việc nên làm |
| --- | --- | --- |
| PENDING | Bundle đã upload và đang chờ validation service xử lý | Chờ và truy vấn status lại |
| VALIDATING | Portal đang kiểm tra bundle | Tiếp tục theo dõi, chưa publish |
| VALIDATED | Bundle đã vượt qua validation và chờ publish thủ công nếu dùng USER_MANAGED | Review kết quả và thực hiện publish theo quy trình release |
| PUBLISHING | Deployment đã được yêu cầu publish và đang được chuyển lên Maven Central | Chờ trạng thái cuối cùng |
| PUBLISHED | Deployment đã được upload thành công lên Maven Central | Lưu kết quả và chạy kiểm tra consumer |
| FAILED | Deployment gặp lỗi; API cung cấp thêm ngữ cảnh trong trường errors | Đọc lỗi, xác định giai đoạn và sửa nguyên nhân |

Sơ đồ vòng đời phổ biến:

~~~mermaid
stateDiagram-v2
    [*] --> PENDING: Upload được chấp nhận
    PENDING --> VALIDATING
    VALIDATING --> VALIDATED: Validation đạt
    VALIDATING --> FAILED: Validation lỗi
    VALIDATED --> PUBLISHING: Publish thủ công
    VALIDATED --> [*]: Chưa publish
    PUBLISHING --> PUBLISHED: Đồng bộ thành công
    PUBLISHING --> FAILED: Publish lỗi
    PUBLISHED --> [*]
    FAILED --> [*]: Giữ để điều tra hoặc drop khi phù hợp
~~~

Với publishingType=AUTOMATIC, Portal tự chuyển sang publish sau khi validation thành công. Với USER_MANAGED, deployment dừng ở VALIDATED cho đến khi người phát hành chủ động publish. Vì vậy, một pipeline không nên xem VALIDATED là trạng thái hoàn tất của release nếu mục tiêu là công bố artifact.

Tài liệu Publisher API liệt kê sáu giá trị deploymentState trên. Khi FAILED, response status có thêm trường errors để cung cấp ngữ cảnh lỗi. [Publish Portal API](https://central.sonatype.org/publish/publish-portal-api/).

## 2. Lưu deployment ID ngay sau khi upload

Endpoint upload trả HTTP 201 Created và phần thân response chứa deployment ID. Hãy lưu giá trị thực được trả về; không tự sinh UUID, không tái sử dụng ID từ release cũ và không chỉ dựa vào deployment name vì tên có thể không duy nhất.

Ví dụ response upload:

~~~http
HTTP/2 201
Content-Type: text/plain;charset=UTF-8

28570f16-da32-4c14-bd2e-c1acc0782365
~~~

Ví dụ này minh họa hình dạng ID. Trong pipeline, ghi nhận tối thiểu:

| Trường release record | Mục đích |
| --- | --- |
| deploymentId | Truy vấn status, tra cứu Portal và hỗ trợ điều tra |
| deploymentName | Nhận diện release trong danh sách Deployments |
| publishingType | Biết deployment tự động publish hay chờ người dùng |
| commit hoặc tag | Xác định source revision tạo bundle |
| GAV/PURL | Đối chiếu các component nằm trong deployment |
| upload timestamp | Ghép sự kiện API với log CI/CD |
| deploymentState cuối cùng | Ghi nhận kết quả phát hành |

Không lưu Authorization header hoặc Base64 token trong release record. Deployment ID không phải secret xác thực, nhưng cần được giữ trong log phát hành để tra cứu và audit.

## 3. Truy vấn trạng thái qua Publisher API

Endpoint status dùng HTTP POST và query parameter id:

~~~http
POST https://central.sonatype.com/api/v1/publisher/status?id=<deploymentId>
Authorization: Bearer <base64(username:password)>
~~~

Ví dụ cURL:

~~~bash
curl --silent --show-error --fail-with-body \
  --request POST \
  --header "Authorization: $CENTRAL_AUTH_HEADER" \
  "https://central.sonatype.com/api/v1/publisher/status?id=$DEPLOYMENT_ID"
~~~

Header phải dùng Portal user token theo giao thức Bearer đã công bố. Không đưa token vào query string hoặc in header ra log. Nếu request thành công, API trả JSON mô tả deployment.

Ví dụ response trạng thái PUBLISHED:

~~~json
{
  "deploymentId": "28570f16-da32-4c14-bd2e-c1acc0782365",
  "deploymentName": "codec-release-1.4.0",
  "deploymentState": "PUBLISHED",
  "purls": [
    "pkg:maven/com.acme.codec/codec-core@1.4.0"
  ]
}
~~~

Các trường thường gặp:

- deploymentId: ID của deployment.
- deploymentName: tên dễ đọc được gán khi upload.
- deploymentState: trạng thái hiện tại.
- purls: danh sách Package URL của các component trong deployment.
- errors: ngữ cảnh bổ sung khi deployment gặp lỗi.

PURL giúp đối chiếu component mà không phải suy luận chỉ từ tên file. Ví dụ PURL trên tương ứng với groupId com.acme.codec, artifactId codec-core và version 1.4.0.

## 4. Đọc trường errors đúng cách

Tài liệu Publisher API xác nhận response FAILED có trường errors chứa ngữ cảnh bổ sung. Tuy nhiên, phần hướng dẫn API công khai không quy định một schema chi tiết, ổn định cho mọi nội dung của trường này. Vì vậy, client nên giữ nguyên giá trị errors do API trả về và không mặc định nó luôn là một chuỗi, một object hoặc một mảng có cùng các khóa.

Có thể dùng jq để in riêng trường lỗi:

~~~bash
printf '%s' "$STATUS_JSON" | jq '.errors // empty'
~~~

Hoặc lưu toàn bộ response status để đối chiếu:

~~~bash
printf '%s' "$STATUS_JSON" | jq . > deployment-status.json
~~~

Ví dụ phần response cần quan tâm:

~~~json
{
  "deploymentId": "deployment-id-from-upload",
  "deploymentName": "codec-release-1.4.0",
  "deploymentState": "FAILED",
  "purls": [
    "pkg:maven/com.acme.codec/codec-core@1.4.0"
  ],
  "errors": "<nội dung bổ sung do Portal trả về>"
}
~~~

Giá trị errors ở ví dụ chỉ là placeholder giải thích, không phải thông báo lỗi hay schema mẫu của Sonatype. Khi triển khai client:

1. Đọc deploymentState trước.
2. Nếu FAILED, trích xuất errors và giữ nguyên JSON gốc.
3. Đối chiếu purls để xác định component liên quan.
4. Mở deployment cùng ID trên Portal và đọc Validation Results.
5. Ghi lại lỗi, component, file và cách sửa vào báo cáo release.
6. Chỉ tạo bundle/deployment mới sau khi đã sửa nguyên nhân.

Không nên chỉ lưu dòng tóm tắt FAILED. Phần errors và Validation Results thường chứa manh mối để tìm đúng file hoặc quy tắc bị vi phạm.

## 5. Đọc Validation Results trên Central Publisher Portal

Khi bundle được upload, Portal bắt đầu validation. Mở trang Deployments, tìm deployment bằng deployment ID hoặc deployment name, sau đó đọc khu vực **Validation Results** ở thẻ deployment. Cột bên phải của deployment card cho biết các validation đã thất bại.

Quy trình đọc kết quả:

1. Xác nhận deployment ID trên Portal trùng với ID trong log CI.
2. Kiểm tra trạng thái hiện tại là FAILED hay VALIDATED.
3. Mở Validation Results và ghi lại từng validation không đạt.
4. Đối chiếu component/GAV hoặc tên file được nêu trong kết quả với danh sách file của bundle.
5. Xác định lỗi đến từ POM, artifact, checksum, chữ ký, tọa độ hoặc cấu trúc archive.
6. Sửa build ở source project, tạo bundle mới và gửi một deployment mới.
7. Theo dõi ID mới đến trạng thái cuối cùng.

Validation Results là nơi giải thích các quy tắc cụ thể bị vi phạm. Trạng thái FAILED của API chỉ là tín hiệu tổng quát; nó không thay thế việc đọc từng kết quả validation trên Portal.

Sonatype mô tả quy trình này trong [Central Publisher Portal Guide — Component Validation](https://central.sonatype.org/publish/publish-portal-guide/): sau khi upload được chấp nhận, Portal kiểm tra các yêu cầu Maven Central; nếu có lỗi, Deployment card hiển thị các validation thất bại. Sau khi sửa local build, người phát hành gửi lại bundle đã cập nhật bằng một deployment mới.

## 6. Những nhóm lỗi validation thường gặp

Các yêu cầu Maven Central bao gồm POM metadata, sources/Javadoc, checksum và chữ ký. Khi đọc Validation Results, hãy nhóm lỗi theo thành phần để xác định bước sửa.

| Nhóm lỗi | Dấu hiệu cần kiểm tra | Cách khắc phục |
| --- | --- | --- |
| POM metadata | Thiếu POM hoặc thiếu GAV, name, description, URL, license, developer hay SCM | Sửa POM của đúng component, sinh lại và kiểm tra POM trong bundle |
| Sources/Javadoc | Artifact chính không có file sources hoặc Javadoc tương ứng | Tạo sources JAR và Javadoc JAR cho từng artifact áp dụng |
| Checksum | Thiếu hoặc checksum không khớp file | Tạo checksum hợp lệ cho từng file được triển khai |
| GPG/PGP signature | Thiếu file .asc hoặc chữ ký không hợp lệ | Ký lại từng file bằng khóa phù hợp và kiểm tra file chữ ký |
| Coordinates/namespace | groupId không thuộc namespace đã xác minh, GAV không hợp lệ hoặc version không phù hợp loại release | Kiểm tra namespace, tọa độ và quy tắc version |
| Maven layout/bundle | File nằm sai đường dẫn GAV hoặc archive có cấu trúc không đúng | Tạo lại bundle theo Maven Repository Layout |
| Component đã phát hành | Gửi lại GAV đã có trên Central với nội dung khác | Tạo version mới; không cố ghi đè component đã publish |

### POM metadata

Mỗi component cần POM có tọa độ chính xác và metadata mô tả dự án. Các trường thường phải kiểm tra:

- groupId, artifactId và version.
- name, description và url.
- licenses.
- developers.
- scm.

Nếu bundle có nhiều component, không chỉ kiểm tra root POM. Mở POM của từng GAV để bảo đảm metadata khớp component đó. Một module có thể build thành công nhưng vẫn bị validation từ chối vì POM được publish thiếu trường bắt buộc.

### Sources và Javadoc

Với project có packaging khác pom, mỗi JAR chính cần có sources JAR và Javadoc JAR tương ứng. Ví dụ:

~~~text
codec-core-1.4.0.jar
codec-core-1.4.0-sources.jar
codec-core-1.4.0-javadoc.jar
~~~

Nếu có nhiều artifact/classifier, kiểm tra từng artifact chính và file tài liệu tương ứng. BOM packaging pom không có JAR chính như library thông thường.

### Checksums

Theo requirements hiện hành của Sonatype, mỗi file được triển khai cần checksum hợp lệ:

- .md5 và .sha1 là bắt buộc.
- .sha256 và .sha512 được hỗ trợ nhưng không bắt buộc.

Ví dụ:

~~~text
codec-core-1.4.0.jar
codec-core-1.4.0.jar.md5
codec-core-1.4.0.jar.sha1
~~~

Checksum phải được tính từ đúng nội dung file sẽ upload. Nếu file được thay đổi sau khi tính checksum, cần tạo lại checksum.

### Chữ ký GPG/PGP

Mỗi file được triển khai cần chữ ký GPG/PGP tương ứng với file .asc. Ví dụ:

~~~text
codec-core-1.4.0.pom
codec-core-1.4.0.pom.asc
codec-core-1.4.0.jar
codec-core-1.4.0.jar.asc
~~~

File .asc không cần checksum; file checksum cũng không cần file .asc. Khi validation báo chữ ký thiếu hoặc không hợp lệ, kiểm tra public key đã được công bố, private key được dùng khi ký và file thực tế trong bundle. Không thay đổi file sau khi ký mà không ký lại.

### Coordinates và namespace

groupId phải nằm trong namespace mà tài khoản/tổ chức đã xác minh và được phép publish. Kiểm tra chính tả groupId, artifactId và version trong từng POM, rồi đối chiếu với thư mục Maven Repository Layout. Với release thông thường, không dùng hậu tố -SNAPSHOT; Central có quy trình riêng cho snapshot.

### Maven Repository Layout

Trong archive, đường dẫn component được tạo từ groupId, artifactId và version. Dấu chấm trong groupId chuyển thành dấu gạch chéo thư mục. Ví dụ:

~~~text
com/acme/codec/codec-core/1.4.0/
    codec-core-1.4.0.pom
    codec-core-1.4.0.jar
    codec-core-1.4.0.jar.asc
~~~

Kiểm tra archive bằng cách liệt kê nội dung trước khi upload:

~~~bash
unzip -l central-bundle.zip
~~~

Nếu archive có thêm một thư mục workspace bao ngoài, Portal có thể không tìm thấy đường dẫn component ở vị trí mong đợi. Hãy bảo đảm groupId path nằm ở root của archive.

Các yêu cầu chi tiết được mô tả trong [Sonatype Central — Requirements](https://central.sonatype.org/publish/requirements/).

## 7. Phân biệt lỗi HTTP với lỗi validation

Một request status có thể thất bại ở tầng HTTP trước khi Portal trả trạng thái deployment. Cần phân biệt hai loại lỗi:

| Loại lỗi | Dấu hiệu | Hướng xử lý |
| --- | --- | --- |
| HTTP/API error | Request trả mã HTTP lỗi, không có response status hợp lệ | Kiểm tra token, quyền, endpoint, deployment ID và response body |
| Validation failure | Request status thành công, JSON có deploymentState=FAILED và errors | Đọc errors và Validation Results, sửa bundle |
| Publish failure | Deployment đã qua validation nhưng chuyển FAILED trong giai đoạn publish | Kiểm tra errors, trạng thái Portal và thông báo hỗ trợ nếu cần |
| Pending/processing | PENDING, VALIDATING hoặc PUBLISHING | Tiếp tục theo dõi trong giới hạn thời gian đã đặt |

Ví dụ, 401 Unauthorized là vấn đề xác thực request API. Nó không phải validation failure của POM hoặc JAR. Tương tự, 404 khi status có thể là deployment ID sai hoặc deployment không còn truy cập được; đừng xử lý bằng cách sửa POM.

Nếu API trả lỗi HTTP, giữ mã trạng thái và response body đã loại bỏ thông tin nhạy cảm. Nếu API trả JSON trạng thái FAILED, giữ deployment ID, purls và errors để phục vụ điều tra.

## 8. Polling có giới hạn trong CI/CD

Một pipeline có thể định kỳ gọi status endpoint cho đến khi deployment đạt trạng thái cuối. Tần suất polling không nên quá dày; đặt khoảng nghỉ, giới hạn số lần thử và timeout tổng thể. Nếu hết thời gian mà deployment vẫn đang xử lý, báo trạng thái chưa hoàn tất để người vận hành tiếp tục theo dõi.

Ví dụ Bash dưới đây minh họa polling tối đa 60 lần, mỗi lần cách nhau 10 giây:

~~~bash
set -euo pipefail

for attempt in $(seq 1 60); do
  status_json="$(curl --silent --show-error --fail-with-body \
    --request POST \
    --header "Authorization: $CENTRAL_AUTH_HEADER" \
    "https://central.sonatype.com/api/v1/publisher/status?id=$DEPLOYMENT_ID")"

  state="$(printf '%s' "$status_json" | jq -r '.deploymentState // empty')"
  printf 'Attempt %s: deployment state is %s\n' "$attempt" "$state"

  case "$state" in
    PENDING|VALIDATING|PUBLISHING)
      sleep 10
      ;;
    VALIDATED)
      printf 'Deployment passed validation and awaits manual publish.\n'
      printf '%s' "$status_json" | jq .
      exit 0
      ;;
    PUBLISHED)
      printf 'Deployment is published.\n'
      exit 0
      ;;
    FAILED)
      printf 'Deployment failed. API error details:\n' >&2
      printf '%s' "$status_json" | jq '.errors // empty' >&2
      exit 1
      ;;
    *)
      printf 'Unexpected or missing deployment state: %s\n' "$state" >&2
      exit 1
      ;;
  esac
done

printf 'Timed out while waiting for deployment %s\n' "$DEPLOYMENT_ID" >&2
exit 1
~~~

Script phân biệt VALIDATED và PUBLISHED. Với USER_MANAGED, VALIDATED có nghĩa validation đạt nhưng deployment vẫn chờ publish. Pipeline có thể kết thúc bước validation ở đây để chuyển sang approval gate; không được báo release đã public. Với AUTOMATIC, pipeline thường tiếp tục chờ PUBLISHED.

Trong nhánh FAILED, script chỉ in trường errors từ response status. Trong CI thật, cũng nên lưu status JSON đã được kiểm tra để phục vụ audit; bảo đảm không lưu Authorization header hoặc secret môi trường cùng artifact log.

## 9. Dùng webhook để nhận thông báo trạng thái

Central Publisher Portal hỗ trợ cấu hình webhook để gửi thông báo khi deployment thay đổi trạng thái. Webhook giúp CI/CD hoặc hệ thống vận hành nhận sự kiện mà không cần chỉ dựa vào polling.

Trong Portal, mở khu vực quản lý tài khoản và chọn **View Webhooks**, nhập URL nhận sự kiện và thông tin xác thực nếu endpoint webhook của tổ chức yêu cầu. Portal gửi HTTP POST tới URL đã cấu hình với JSON body.

Các trường webhook được tài liệu hóa:

| Trường | Ý nghĩa |
| --- | --- |
| deploymentId | UUID của deployment |
| deploymentName | Tên deployment |
| timestamp | Thời điểm phát sự kiện, dạng Unix timestamp milliseconds |
| status | Trạng thái deployment |
| packageUrls | Danh sách PURL của component |
| centralPaths | URL artifact trên repo1 Maven Central |

Ví dụ payload:

~~~json
{
  "deploymentId": "abcdefgh-1234-abcd-1234-abcdefghijkl",
  "deploymentName": "codec-release-1.4.0",
  "timestamp": 1710000000000,
  "status": "VALIDATED",
  "packageUrls": [
    "pkg:maven/com.acme.codec/codec-core@1.4.0"
  ],
  "centralPaths": [
    "https://repo1.maven.org/maven2/com/acme/codec/codec-core/1.4.0/codec-core-1.4.0.pom"
  ]
}
~~~

Webhook status thường gồm VALIDATED, PUBLISHING, PUBLISHED và FAILED. Nó không cung cấp toàn bộ trạng thái trung gian PENDING và VALIDATING như endpoint status API.

### Các giới hạn cần biết

Sonatype ghi nhận một số giới hạn của webhook:

- Khi central-publishing-maven-plugin bật autoPublish, webhook VALIDATED không được gửi.
- Thông báo PUBLISHED có thể bị gửi trùng hoặc không được gửi, tùy điều kiện publish.

Vì vậy, webhook phù hợp để đánh thức workflow hoặc gửi thông báo cho nhóm, nhưng nên đối chiếu lại status API khi cần xác nhận kết quả cuối cùng. Webhook receiver cũng nên xử lý sự kiện lặp an toàn: lưu deploymentId và status, không thực hiện hành động phát hành nhiều lần chỉ vì nhận cùng một notification.

Tài liệu: [Central Publisher Portal Guide — Adding a Webhook and Webhook Request Details](https://central.sonatype.org/publish/publish-portal-guide/).

## 10. Giữ dữ liệu điều tra và xử lý deployment FAILED

Khi deployment FAILED, không vội drop ngay. Tài liệu Publisher API khuyến nghị giữ deployment FAILED nếu cần yêu cầu hỗ trợ Sonatype vì các file liên quan có thể hữu ích cho điều tra.

Trước khi tạo deployment mới, lưu lại:

- deployment ID và deployment name.
- JSON status response, đặc biệt trường errors.
- ảnh/chụp hoặc nội dung Validation Results.
- danh sách PURL/component bị ảnh hưởng.
- danh sách file và checksum trong bundle.
- commit/tag tạo bundle.
- log build liên quan, đã loại bỏ token và secret.

Sau đó sửa source/build configuration, tạo bundle mới và upload thành deployment mới. Không chỉnh sửa archive đã upload rồi kỳ vọng Portal tự chạy validation lại. Một lần upload mới tạo deployment ID mới, nên cần theo dõi ID mới từ đầu.

Nếu deployment FAILED do lỗi publish sau khi validation đã đạt, không nên giả định POM hoặc chữ ký là nguyên nhân. Đọc trạng thái, errors và thông báo Portal để xác định giai đoạn lỗi. Khi lỗi không giải thích được hoặc cần hỗ trợ, giữ deployment cùng dữ liệu liên quan và gửi yêu cầu qua kênh hỗ trợ chính thức.

Deployment trên tab Deployments được dọn sau 90 ngày. Vì vậy, hệ thống phát hành nên lưu deployment ID, trạng thái và dữ liệu điều tra trong hệ thống release record của tổ chức thay vì phụ thuộc vào lịch sử Portal vô thời hạn.

## 11. Bài thực hành: theo dõi deployment và phân tích validation

Bài tập sử dụng deployment thử nghiệm và Portal user token được cấp riêng. Không đưa token thật vào file, chat hoặc log.

### Phần A — Theo dõi status

1. Upload một bundle thử nghiệm bằng publishingType=USER_MANAGED.
2. Lưu deployment ID từ response HTTP 201.
3. Gọi POST /api/v1/publisher/status?id=<deploymentId>.
4. Ghi lại deploymentState và purls ở mỗi lần kiểm tra.
5. Tiếp tục polling cho đến VALIDATED hoặc FAILED.
6. Giải thích vì sao VALIDATED chưa đồng nghĩa PUBLISHED.

### Phần B — Đọc lỗi validation

1. Dùng một bundle thử nghiệm thiếu một artifact tài liệu hoặc metadata bắt buộc trong môi trường được phép.
2. Chờ Portal validation và truy vấn status.
3. Khi FAILED, lưu response JSON và trích xuất trường errors.
4. Mở đúng deployment ID trong Portal, đọc Validation Results.
5. Đối chiếu component/PURL, tên file và validation thất bại.
6. Kiểm tra POM, sources/Javadoc, checksum, chữ ký và Maven Repository Layout.
7. Sửa build, tạo bundle mới và upload deployment mới.
8. Xác nhận deployment mới đạt VALIDATED; chỉ publish khi release được phê duyệt.

### Phần C — Tích hợp CI/CD

1. Tạo một job upload và lưu deployment ID làm output của job.
2. Tạo job status polling dùng cùng ID.
3. Với FAILED, lưu status JSON và hiển thị errors đã lọc secret.
4. Với VALIDATED, chuyển sang approval gate nếu dùng USER_MANAGED.
5. Với PUBLISHED, ghi nhận trạng thái release thành công và chạy consumer smoke test.
6. Thử nhận webhook, sau đó truy vấn API để đối chiếu trạng thái.

### Câu hỏi tự kiểm tra

1. HTTP 201 từ upload chứng minh điều gì và không chứng minh điều gì?
2. Khác biệt giữa VALIDATED và PUBLISHED là gì?
3. Vì sao client không nên giả định errors luôn là một mảng hoặc một object?
4. Validation Results trên Portal bổ sung thông tin gì so với deploymentState?
5. Sources/Javadoc, checksum và chữ ký cần kiểm tra như thế nào?
6. Nếu API trả 401, có nên sửa POM để xử lý không? Vì sao?
7. Vì sao nên lưu deployment ID trong release record?
8. Khi nào webhook có thể bỏ qua VALIDATED hoặc gửi trùng PUBLISHED?
9. Vì sao cần giữ deployment FAILED khi đang yêu cầu hỗ trợ?
10. Khi sửa bundle, vì sao phải tạo deployment mới?

## 12. Checklist theo dõi trạng thái và validation

- [ ] Deployment ID được lưu ngay sau HTTP 201.
- [ ] Mỗi request status dùng đúng deployment ID.
- [ ] Status endpoint được gọi bằng POST và user token header Bearer.
- [ ] Client nhận diện đủ sáu trạng thái deployment.
- [ ] VALIDATED được phân biệt với PUBLISHED.
- [ ] FAILED dẫn đến đọc trường errors và mở Validation Results trên Portal.
- [ ] Client giữ nguyên giá trị errors, không giả định schema chưa được tài liệu hóa.
- [ ] PURL được dùng để xác định component/GAV liên quan.
- [ ] POM metadata được kiểm tra trên từng component.
- [ ] Sources/Javadoc, .md5/.sha1 và .asc được kiểm tra theo yêu cầu.
- [ ] Namespace và Maven Repository Layout được xác nhận.
- [ ] HTTP/API error được phân biệt với validation failure.
- [ ] Polling có khoảng nghỉ, giới hạn lần thử và timeout.
- [ ] Webhook receiver xử lý sự kiện lặp và đối chiếu status API.
- [ ] Không drop deployment FAILED khi cần Sonatype hỗ trợ.
- [ ] Bundle đã sửa được upload thành deployment mới.
- [ ] Deployment ID và kết quả được lưu trong release record dài hạn.

## Tài liệu tham khảo chính thức

- [Sonatype Central — Publish Portal API](https://central.sonatype.org/publish/publish-portal-api/): endpoint status, deploymentState và trường errors.
- [Sonatype Central — Central Publisher Portal Guide](https://central.sonatype.org/publish/publish-portal-guide/): Validation Results, webhook và payload thông báo.
- [Sonatype Central — Requirements](https://central.sonatype.org/publish/requirements/): POM metadata, sources/Javadoc, checksum và GPG/PGP signature.
- [Sonatype Central — Maven Repository Layout / Upload Bundle](https://central.sonatype.org/publish/publish-portal-upload/): cấu trúc archive và component trong bundle.
- [Sonatype Central — Generating a Portal Token for Publishing](https://central.sonatype.org/publish/generate-portal-token/): tạo credentials cho API.
- [Sonatype Central — What Happened to My Deployments?](https://central.sonatype.org/faq/what-happened-to-my-deployments/): thời hạn lưu deployment trên Portal và cách yêu cầu hỗ trợ truy xuất thông tin cũ.

