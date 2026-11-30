# Tải bundle và lưu deployment id do dịch vụ trả về

Khi tự động hóa phát hành Maven Central bằng Portal Publisher API, lệnh upload không trả về GAV hay toàn bộ trạng thái release. Nó trả về một **deployment ID** để client tiếp tục theo dõi deployment vừa tạo. Vì vậy, quy trình phải giữ lại ID này ngay sau upload và dùng nó cho các thao tác kiểm tra trạng thái, publish hoặc điều tra lỗi.

Một lần upload thành công thường trả HTTP `201 Created`, header nội dung `text/plain` và body là UUID của deployment. Phản hồi này **không phải JSON**. Sau đó client gọi endpoint status với deployment ID để nhận JSON gồm `deploymentState`, tên deployment, PURL và thông tin lỗi nếu có.

Bài học thuộc chương **Portal và API** của dịch vụ quản lý vòng đời thư viện JVM. Trọng tâm là chuẩn bị bundle đúng cấu trúc, xác thực request, gửi multipart upload, đọc và lưu deployment ID, truy vấn trạng thái và thiết kế xử lý lỗi trong CI/CD.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích bundle là gì và vì sao phải tuân theo Maven Repository Layout.
2. Chuẩn bị archive chứa một hoặc nhiều component cùng POM, artifact, chữ ký và checksum.
3. Tạo Portal user token và gửi header Bearer đúng định dạng.
4. Gửi request multipart đến endpoint upload với part tên `bundle`.
5. Đọc HTTP status và body trả về để lấy deployment ID.
6. Lưu deployment ID thành metadata của lần phát hành và liên kết nó với GAV, Git tag, commit và bundle.
7. Gọi endpoint status bằng deployment ID và đọc các trạng thái deployment.
8. Xử lý timeout, response lỗi, upload trùng và các tình huống CI bị ngắt giữa chừng.

## 2. Bundle là gì?

Central Publisher Portal nhận một archive chứa các component và file đi kèm để công bố lên Maven Central. Archive có thể là `.zip` hoặc `.tar.gz`; bên trong phải tuân theo **Maven Repository Layout**.

Với tọa độ:

```text
groupId:    com.acme.platform
artifactId: telemetry-core
version:    1.4.0
```

Đường dẫn trong bundle bắt đầu từ groupId đã đổi dấu chấm thành dấu gạch chéo:

```text
com/
  acme/
    platform/
      telemetry-core/
        1.4.0/
          telemetry-core-1.4.0.pom
          telemetry-core-1.4.0.pom.asc
          telemetry-core-1.4.0.pom.md5
          telemetry-core-1.4.0.pom.sha1
          telemetry-core-1.4.0.jar
          telemetry-core-1.4.0.jar.asc
          telemetry-core-1.4.0.jar.md5
          telemetry-core-1.4.0.jar.sha1
          telemetry-core-1.4.0-sources.jar
          telemetry-core-1.4.0-sources.jar.asc
          telemetry-core-1.4.0-sources.jar.md5
          telemetry-core-1.4.0-sources.jar.sha1
          telemetry-core-1.4.0-javadoc.jar
          telemetry-core-1.4.0-javadoc.jar.asc
          telemetry-core-1.4.0-javadoc.jar.md5
          telemetry-core-1.4.0-javadoc.jar.sha1
```

Ví dụ trên là một thư viện JAR thông thường. Bundle thực tế phải chứa đúng những file cần thiết cho packaging và yêu cầu phát hành của từng component. POM, JAR chính, sources/Javadoc, chữ ký và checksum phải có tên tương ứng, cùng nằm trong thư mục version của tọa độ.

### 2.1. Một bundle có thể chứa nhiều component

Một archive có thể chứa nhiều GAV, ví dụ:

```text
com/acme/platform/telemetry-core/1.4.0/...
com/acme/platform/telemetry-json/1.4.0/...
com/acme/platform/telemetry-bom/1.4.0/...
```

Mỗi component có thư mục riêng theo GAV. Không tạo một ZIP cho từng file POM/JAR rồi upload từng file rời; API nhận **một archive trong một publishing request**, và archive có thể gom nhiều component.

Portal hỗ trợ các định dạng archive phổ biến như ZIP và TAR.GZ. Tài liệu upload hiện hành quy định archive tối đa **1 GB**. Nếu upload lỗi hoặc không tạo deployment, kiểm tra kích thước và xác nhận archive giải nén được trước khi điều tra token hay API. [Sonatype — Uploading a Bundle](https://central.sonatype.org/publish/publish-portal-upload/)

### 2.2. Kiểm tra archive trước khi upload

Linux:

```bash
unzip -t central-bundle.zip
unzip -l central-bundle.zip
```

Nếu dùng TAR.GZ:

```bash
tar -tzf central-bundle.tar.gz
```

PowerShell:

```powershell
tar -tf .\central-bundle.zip
```

Kiểm tra danh sách file để bảo đảm:

- Root của archive bắt đầu bằng các thư mục groupId như `com/acme/platform/...`.
- Không có thư mục bọc thừa như `central-bundle/com/acme/platform/...` nếu điều đó làm sai repository layout.
- Tên file khớp artifactId, version và classifier.
- Mỗi file được deploy có chữ ký/checksum cần thiết.
- Không có file tạm, log, source nội bộ hoặc artifact ngoài phạm vi release.
- Tổng kích thước không vượt giới hạn upload.

Một archive giải nén được chưa chắc đã hợp lệ để publish. Portal vẫn kiểm tra tọa độ, metadata, chữ ký, checksum và yêu cầu khác sau khi upload.

## 3. Xác thực với Portal Publisher API

API yêu cầu **Portal user token**. Token được tạo từ trang Account của Central Publisher Portal bằng thao tác Generate User Token. Portal hiển thị một username và password dành cho publishing; đây không phải mật khẩu đăng nhập thông thường.

Để gọi API, ghép username và password theo dạng:

```text
username:password
```

Sau đó mã hóa chuỗi này bằng Base64 và gửi trong header:

```http
Authorization: Bearer <BASE64_USERNAME_COLON_PASSWORD>
```

Ví dụ minh họa từ tài liệu Sonatype:

```bash
printf '%s' 'example_username:example_password' | base64
```

Kết quả Base64 được đưa vào header Bearer. API vẫn có hỗ trợ header `UserToken` kiểu cũ, nhưng Sonatype khuyến nghị dùng `Bearer` chuẩn vì hỗ trợ UserToken có thể bị loại bỏ trong phiên bản API tương lai. [Sonatype — Portal Publisher API](https://central.sonatype.org/publish/publish-portal-api/)

### 3.1. Bảo vệ token trong CI/CD

- Tạo user token từ đúng tài khoản có quyền publish namespace cần dùng.
- Lưu username/password trong secret manager hoặc CI secret variables.
- Không commit token vào POM, source code, workflow hoặc file bundle.
- Không bật shell trace hoặc in header Authorization ra log.
- Không dùng token đăng nhập Portal thông thường thay cho user token.
- Có lịch hết hạn, luân chuyển và thu hồi token khi thành viên hoặc pipeline thay đổi.

Deployment ID không phải credential. Nó là định danh để tham chiếu deployment; vẫn nên lưu cùng release record để truy vết, nhưng không được nhầm nó với token xác thực.

## 4. Upload bundle qua HTTP multipart

Endpoint upload:

```text
POST https://central.sonatype.com/api/v1/publisher/upload
```

Request cần:

- Method: `POST`.
- Content type: `multipart/form-data`.
- Một part duy nhất tên `bundle`.
- Part có media type `application/octet-stream` và filename được xác định.
- Header Authorization dùng Bearer token hợp lệ.

Có hai query parameter tùy chọn:

| Tham số | Ý nghĩa |
| --- | --- |
| `name` | Tên dễ đọc để nhận diện deployment trong Portal |
| `publishingType` | Chọn `USER_MANAGED` hoặc `AUTOMATIC` |

`USER_MANAGED` là mặc định: deployment được upload và validation, sau đó người dùng chủ động publish trên Portal UI. `AUTOMATIC` cho Portal tự publish nếu validation đạt.

Ví dụ upload chế độ quản lý thủ công:

```bash
curl --request POST \
  --header "Authorization: Bearer <BASE64_USERNAME_COLON_PASSWORD>" \
  --form "bundle=@central-bundle.zip;type=application/octet-stream" \
  "https://central.sonatype.com/api/v1/publisher/upload?name=telemetry-core-1.4.0&publishingType=USER_MANAGED"
```

`curl --form` tự tạo boundary cần thiết cho multipart. Không tự đặt header `Content-Type: multipart/form-data` bằng tay, vì nếu thiếu boundary đúng thì server có thể không phân tách được phần dữ liệu. Không gửi bundle như JSON hay raw body.

Ví dụ dùng tự động publish:

```bash
curl --request POST \
  --header "Authorization: Bearer <BASE64_USERNAME_COLON_PASSWORD>" \
  --form "bundle=@central-bundle.zip;type=application/octet-stream" \
  "https://central.sonatype.com/api/v1/publisher/upload?name=telemetry-core-1.4.0&publishingType=AUTOMATIC"
```

Dù chọn loại publishing nào, Portal vẫn chạy validation. Khác biệt là điều xảy ra sau khi validation thành công. [Sonatype — Portal Publisher API](https://central.sonatype.org/publish/publish-portal-api/)

## 5. Phản hồi upload chứa deployment ID

Khi upload thành công, API trả về HTTP **201 Created**. Ví dụ phản hồi:

```http
HTTP/2 201
Content-Type: text/plain;charset=UTF-8
Content-Length: 36

28570f16-da32-4c14-bd2e-c1acc0782365
```

Chuỗi UUID ở body chính là `deploymentId`. Đây là dữ liệu quan trọng để client thao tác tiếp với deployment.

**Không parse body upload như JSON.** Body chỉ là chuỗi ID thuần, không có object `deploymentId` bao quanh. Nếu dùng `jq -r .deploymentId` trên phản hồi này, thao tác parse sẽ thất bại.

### 5.1. Phân biệt HTTP status với deployment state

| Giá trị | Lớp nào? | Ý nghĩa |
| --- | --- | --- |
| HTTP `201` | HTTP response | Request upload đã tạo deployment |
| `PENDING` | Deployment state | Deployment đang chờ validation service |
| `VALIDATING` | Deployment state | Portal đang validation |
| `VALIDATED` | Deployment state | Validation đạt, chờ người dùng publish nếu là USER_MANAGED |
| `PUBLISHING` | Deployment state | Đang đưa artifact lên Maven Central |
| `PUBLISHED` | Deployment state | Đã công khai thành công |
| `FAILED` | Deployment state | Deployment lỗi; response status có thể chứa `errors` |

HTTP 201 chỉ xác nhận việc tạo deployment. Nó không chứng minh validation đã đạt hoặc artifact đã công khai. Muốn biết tiến trình, phải lưu ID và gọi endpoint status.

### 5.2. Tên deployment giúp nhận diện, ID mới dùng để thao tác

`name` là tên người đọc được, ví dụ `telemetry-core-1.4.0-release`. Tên có thể được dùng để tìm deployment trong Portal UI, nhưng không thay thế deployment ID khi gọi status, publish hoặc drop API.

Không tự tạo ID bằng cách nối GAV, Git SHA hoặc timestamp. ID do dịch vụ trả về; client phải giữ nguyên chính xác chuỗi UUID đó.

## 6. Lưu deployment ID ngay sau upload

Sau khi nhận HTTP 201, lưu body UUID vào một biến và một release record bền vững. Không đợi đến khi validation xong mới ghi ID, vì CI có thể bị hủy hoặc timeout trong lúc Portal đang xử lý.

Ví dụ shell minh họa:

```bash
set +x

HTTP_STATUS=$(curl --silent --show-error \
  --output upload-response.txt \
  --write-out '%{http_code}' \
  --request POST \
  --header "Authorization: Bearer $CENTRAL_AUTH" \
  --form "bundle=@central-bundle.zip;type=application/octet-stream" \
  "https://central.sonatype.com/api/v1/publisher/upload?name=telemetry-core-1.4.0&publishingType=USER_MANAGED")

if [ "$HTTP_STATUS" != "201" ]; then
  echo "Upload did not return HTTP 201. Inspect upload-response.txt and Portal."
  exit 1
fi

DEPLOYMENT_ID=$(tr -d '\r\n' < upload-response.txt)
printf '%s\n' "$DEPLOYMENT_ID" > deployment-id.txt
```

Trong ví dụ, `CENTRAL_AUTH` là giá trị Bearer đã tạo từ Portal user token và được nạp từ secret store. `upload-response.txt` chứa body của server; `deployment-id.txt` lưu UUID đã chuẩn hóa bỏ ký tự xuống dòng. Script thực tế nên kiểm tra thêm UUID có đúng định dạng trước khi sử dụng.

Nếu chạy trong CI, có thể đưa ID thành job output hoặc artifact metadata để các job tiếp theo truy vấn status. Không đưa token vào output hoặc artifact record.

### 6.1. Nên lưu những trường nào?

Ví dụ release record:

```json
{
  "deploymentId": "28570f16-da32-4c14-bd2e-c1acc0782365",
  "deploymentName": "telemetry-core-1.4.0",
  "publishingType": "USER_MANAGED",
  "gav": [
    "com.acme.platform:telemetry-core:1.4.0"
  ],
  "gitTag": "v1.4.0",
  "commitSha": "0123456789abcdef",
  "bundleSha256": "<sha256-of-central-bundle.zip>",
  "uploadedAt": "2026-11-30T10:00:00Z"
}
```

Các giá trị trong ví dụ chỉ minh họa. Ghi lại tối thiểu:

- Deployment ID và deployment name.
- GAV của từng component trong bundle.
- Git tag và commit SHA tạo release.
- Publishing type.
- Checksum của bundle đã upload.
- Thời điểm upload, HTTP status và kết quả status gần nhất.

Deployment ID giúp nối log CI với deployment trên Portal và artifact cuối cùng. Nếu một bundle có nhiều GAV, lưu toàn bộ GAV thay vì chỉ lưu một tọa độ đại diện.

## 7. Truy vấn trạng thái bằng deployment ID

Sau khi upload, gọi:

```text
POST https://central.sonatype.com/api/v1/publisher/status?id=<DEPLOYMENT_ID>
```

Ví dụ:

```bash
curl --request POST \
  --header "Authorization: Bearer <BASE64_USERNAME_COLON_PASSWORD>" \
  "https://central.sonatype.com/api/v1/publisher/status?id=28570f16-da32-4c14-bd2e-c1acc0782365"
```

Đây là request `POST` dù mục đích là đọc trạng thái. Tham số `id` nằm trong query string và chứa UUID lấy từ body upload.

Phản hồi JSON có thể có dạng:

```json
{
  "deploymentId": "28570f16-da32-4c14-bd2e-c1acc0782365",
  "deploymentName": "central-bundle.zip",
  "deploymentState": "PUBLISHED",
  "purls": [
    "pkg:maven/com.acme.platform/telemetry-core@1.4.0"
  ]
}
```

Các trường chính:

| Trường | Ý nghĩa |
| --- | --- |
| `deploymentId` | ID của deployment đang được truy vấn |
| `deploymentName` | Tên hiển thị của deployment |
| `deploymentState` | Trạng thái hiện tại |
| `purls` | Package URL của các component được nhận diện |
| `errors` | Thông tin lỗi bổ sung khi deployment FAILED |

`purls` hữu ích khi một bundle chứa nhiều component: client có thể kiểm tra Portal nhận diện những package nào thay vì chỉ dựa vào tên ZIP. Nếu `deploymentState` là `FAILED`, đọc `errors` để biết validation hoặc publish gặp vấn đề gì. [Sonatype — Portal Publisher API](https://central.sonatype.org/publish/publish-portal-api/)

## 8. Theo dõi các trạng thái deployment

API trả về các giá trị `deploymentState` sau:

| Trạng thái | Ý nghĩa | Hành động |
| --- | --- | --- |
| `PENDING` | Đã upload và chờ validation service | Chờ và truy vấn lại |
| `VALIDATING` | Đang kiểm tra bundle | Chờ kết quả validation |
| `VALIDATED` | Validation đạt; nếu USER_MANAGED thì chờ publish | Review và publish qua Portal/API |
| `PUBLISHING` | Đang phân phối artifact lên Maven Central | Chờ hoàn tất |
| `PUBLISHED` | Đã công khai thành công | Lưu kết quả và kiểm tra consumer |
| `FAILED` | Validation hoặc publish thất bại | Đọc errors, lưu bằng chứng và điều tra |

```mermaid
stateDiagram-v2
    [*] --> PENDING: Upload HTTP 201
    PENDING --> VALIDATING
    VALIDATING --> VALIDATED: Validation passed
    VALIDATING --> FAILED: Validation failed
    VALIDATED --> PUBLISHING: Publish
    PUBLISHING --> PUBLISHED: Sync completed
    PUBLISHING --> FAILED: Publish failed
    FAILED --> [*]: Investigate
    PUBLISHED --> [*]
```

Với `USER_MANAGED`, trạng thái `VALIDATED` là điểm dừng chờ người dùng. Với `AUTOMATIC`, Portal tự bắt đầu publish khi validation đạt nên deployment có thể chuyển nhanh sang `PUBLISHING`.

Không coi `VALIDATED` là đã công khai. Chỉ `PUBLISHED` mới cho biết Portal đã phân phối thành công lên Maven Central. Sau đó vẫn nên tải artifact bằng GAV và thử trong consumer project.

## 9. Publish hoặc drop deployment bằng ID

Nếu upload dùng `USER_MANAGED` và deployment đã đạt `VALIDATED`, có thể publish qua endpoint:

```text
POST /api/v1/publisher/deployment/<deploymentId>
```

Ví dụ:

```bash
curl --request POST \
  --header "Authorization: Bearer <BASE64_USERNAME_COLON_PASSWORD>" \
  "https://central.sonatype.com/api/v1/publisher/deployment/28570f16-da32-4c14-bd2e-c1acc0782365"
```

API trả HTTP `204 No Content` khi request publish được chấp nhận. Sau đó truy vấn status cho đến khi `PUBLISHED` hoặc `FAILED`.

Deployment ở trạng thái `VALIDATED` hoặc `FAILED` có thể được drop bằng:

```bash
curl --request DELETE \
  --header "Authorization: Bearer <BASE64_USERNAME_COLON_PASSWORD>" \
  "https://central.sonatype.com/api/v1/publisher/deployment/28570f16-da32-4c14-bd2e-c1acc0782365"
```

Không drop deployment FAILED nếu đang cần Sonatype hỗ trợ điều tra, vì file của deployment có thể hữu ích cho quá trình hỗ trợ. Không dùng thao tác drop với deployment đã publish. [Sonatype — Publish or Drop a Deployment](https://central.sonatype.org/publish/publish-portal-api/)

## 10. Xử lý timeout và lỗi upload

### 10.1. Upload trả lỗi HTTP

Nếu API không trả HTTP 201:

1. Giữ lại HTTP status và response body.
2. Kiểm tra user token, namespace permission và quyền publish.
3. Xác nhận archive nhỏ hơn 1 GB và giải nén được.
4. Kiểm tra tên part là `bundle`, media type và filename.
5. Kiểm tra cấu trúc Maven Repository Layout.
6. Đọc thông báo lỗi trước khi sửa hoặc upload lại.

Một response lỗi không có nghĩa lúc nào cũng là lỗi token. Lỗi có thể nằm ở archive, request multipart, quyền namespace hoặc dịch vụ. Dùng status/body và log đã loại bỏ secret để xác định đúng lớp lỗi.

### 10.2. Client timeout sau khi gửi hết bundle

Đây là tình huống khó: client đã gửi dữ liệu nhưng bị ngắt kết nối trước khi nhận body chứa deployment ID. Không thể chỉ dựa vào timeout để kết luận server chưa tạo deployment.

Quy trình an toàn:

1. Lưu thời điểm request, deployment name, GAV và checksum bundle.
2. Mở Deployments trong Central Publisher Portal để kiểm tra có deployment vừa được tạo không.
3. Đối chiếu tên, thời điểm và nội dung release; nếu tìm thấy, ghi lại deployment ID hiển thị/tra cứu được.
4. Nếu chưa xác định được request trước có tạo deployment hay không, không retry upload mù quáng.
5. Nếu vẫn không xác định được, cung cấp request time, deployment name, checksum, HTTP/client log đã lọc secret cho Central Support.

Tài liệu Publisher API mô tả endpoint upload và các endpoint thao tác theo deployment ID; không công bố một idempotency key để client gửi lại request mà bảo đảm không tạo deployment thứ hai. Vì vậy hãy xử lý timeout theo hướng **xác định kết quả lần gửi trước trước khi thử lại**.

### 10.3. Không nhận được ID do pipeline bị hủy

Nếu upload response đã được nhận nhưng job bị hủy trước khi ghi ID, có thể mất liên kết giữa build và deployment. Để tránh:

- Ghi response body ngay sau HTTP 201.
- Lưu deployment ID thành CI output hoặc artifact metadata.
- Tách bước upload và bước polling để job polling có thể tiếp tục từ ID đã lưu.
- Không chỉ giữ ID trong biến bộ nhớ của một tiến trình dài.
- Lưu cả deployment name, GAV, tag và checksum để tìm lại deployment khi cần.

### 10.4. Status API trả FAILED

Đọc trường `errors`, ghi lại deployment ID và không xóa deployment nếu cần hỗ trợ. Sửa bundle trong workspace, tạo archive mới, upload thành deployment mới và lưu ID mới. Không dùng lại ID cũ để đại diện cho bundle đã sửa.

## 11. Thiết kế luồng CI/CD có thể tiếp tục sau khi upload

Một pipeline nên chia thành các bước có thể khôi phục:

```mermaid
flowchart TD
    A["Build và test"] --> B["Tạo bundle theo Maven layout"]
    B --> C["Kiểm tra ZIP, chữ ký, checksum"]
    C --> D["POST multipart upload"]
    D --> E["Nhận HTTP 201"]
    E --> F["Lưu deploymentId + release record"]
    F --> G["POST status?id=deploymentId"]
    G --> H{"deploymentState"}
    H -->|"PENDING / VALIDATING"| I["Chờ, polling có giới hạn"]
    I --> G
    H -->|"VALIDATED"| J{"USER_MANAGED?"}
    J -->|"Có"| K["Chờ người duyệt / Publish"]
    J -->|"Không"| L["Theo dõi publish tự động"]
    K --> G
    L --> G
    H -->|"PUBLISHING"| G
    H -->|"PUBLISHED"| M["Lưu kết quả, consumer smoke test"]
    H -->|"FAILED"| N["Lưu errors, điều tra, deployment mới"]
```

Trong pipeline, nên có hai pha:

- **Upload job:** build, kiểm tra bundle, upload, lưu deployment ID và release metadata.
- **Monitor/release job:** dùng ID đã lưu để poll trạng thái, chờ approval nếu USER_MANAGED, hoặc chờ PUBLISHED nếu AUTOMATIC.

Điều này giúp job theo dõi có thể chạy lại mà không phải upload bundle lần nữa. Nếu một pipeline được khởi chạy lại, kiểm tra release record cũ trước khi gọi endpoint upload.

## 12. Checklist trước và sau upload

**Trước upload:**

- [ ] Namespace đã Verified và tài khoản có quyền publish.
- [ ] Portal user token hợp lệ, được lưu trong secret manager.
- [ ] Bundle là ZIP/TAR.GZ hợp lệ, nhỏ hơn hoặc bằng 1 GB.
- [ ] Root archive theo Maven Repository Layout, không có thư mục bọc sai.
- [ ] Mỗi component có POM, artifact và file đi kèm theo yêu cầu.
- [ ] Chữ ký và checksum khớp với đúng từng file.
- [ ] Đã chọn deployment name dễ nhận diện và publishingType phù hợp.

**Ngay sau upload:**

- [ ] HTTP response là `201 Created`.
- [ ] Body `text/plain` được đọc như UUID, không parse JSON.
- [ ] Deployment ID được lưu bền vững trước khi polling.
- [ ] Release record có GAV, Git tag, commit SHA, bundle checksum và deployment ID.
- [ ] Token và header Authorization không xuất hiện trong log.

**Khi theo dõi:**

- [ ] Status request dùng `POST /api/v1/publisher/status?id=<deploymentId>`.
- [ ] Polling có giới hạn, không gửi request liên tục.
- [ ] `VALIDATED` được phân biệt với `PUBLISHED`.
- [ ] Khi `FAILED`, lưu `errors` và deployment ID để điều tra.
- [ ] Khi timeout upload, xác định request trước đã tạo deployment chưa trước khi retry.
- [ ] Sau `PUBLISHED`, thử tải artifact theo GAV trong consumer độc lập.

## 13. Bài thực hành: upload và lưu deployment ID

**Bối cảnh:** Nhóm Acme chuẩn bị phát hành:

```text
com.acme.platform:telemetry-core:1.4.0
com.acme.platform:telemetry-json:1.4.0
com.acme.platform:telemetry-bom:1.4.0
```

Ba component được đóng gói vào một file `central-bundle.zip` theo Maven Repository Layout. Portal user token đã được lưu trong secret manager.

**Yêu cầu:**

1. Kiểm tra archive có giải nén được và đúng layout.
2. Gửi POST upload với part `bundle` và query `name`.
3. Chọn `USER_MANAGED` cho lần thử đầu.
4. Xác nhận HTTP 201 và lưu body UUID vào file release metadata.
5. Dùng UUID gọi POST status.
6. Ghi lại deployment state và PURLs trả về.
7. Khi trạng thái VALIDATED, xác định người có quyền Publish và ghi lại deployment ID trong biên bản release.
8. Sau khi Publish, tiếp tục truy vấn cho đến PUBLISHED.
9. Tạo consumer project sạch để kiểm tra ba GAV có thể resolve.
10. Mô phỏng trường hợp client timeout sau upload và viết cách tìm deployment trước khi retry.

**Mẫu release record:**

```json
{
  "deploymentId": "<UUID-returned-by-upload>",
  "deploymentName": "acme-platform-1.4.0",
  "publishingType": "USER_MANAGED",
  "components": [
    "com.acme.platform:telemetry-core:1.4.0",
    "com.acme.platform:telemetry-json:1.4.0",
    "com.acme.platform:telemetry-bom:1.4.0"
  ],
  "gitTag": "v1.4.0",
  "commitSha": "<commit-sha>",
  "bundleSha256": "<bundle-sha256>",
  "deploymentState": "VALIDATED"
}
```

### Câu hỏi đánh giá

1. Vì sao HTTP 201 không đồng nghĩa deployment đã PUBLISHED?
2. Upload response có phải JSON chứa trường deploymentId không?
3. Vì sao status endpoint dùng POST và query parameter `id`?
4. Nếu body upload có UUID nhưng job chết trước khi lưu, cần kiểm tra đâu để tìm lại deployment?
5. Nếu một bundle có ba GAV, có cần ba lần upload không?
6. Nếu upload timeout sau khi gửi hết file, vì sao không nên retry ngay?
7. Khi status trả FAILED, trường nào giúp điều tra lỗi?
8. Vì sao deployment ID nên lưu cùng Git tag và bundle checksum?

**Đáp án gợi ý:**

| Câu | Đáp án |
| --- | --- |
| 1 | HTTP 201 chỉ cho biết deployment đã được tạo; validation và publish là các bước sau. |
| 2 | Không. API trả UUID dạng text/plain trong body. |
| 3 | Đây là giao thức Publisher API được Sonatype công bố; ID được truyền qua query parameter để đọc trạng thái deployment cụ thể. |
| 4 | Kiểm tra Deployments trên Portal theo tên/thời điểm, đối chiếu GAV và log upload; nếu cần thì liên hệ Central Support. |
| 5 | Không. Một archive có thể chứa nhiều component theo Maven Repository Layout. |
| 6 | Request đầu có thể đã tạo deployment dù client mất response; retry có thể tạo deployment thứ hai. |
| 7 | Trường `errors` trong response status. |
| 8 | Để nối deployment với source, nội dung bundle và release tương ứng, phục vụ audit/điều tra. |

## 14. Tài liệu tham khảo chính thức

- [Sonatype — Portal Publisher API](https://central.sonatype.org/publish/publish-portal-api/): xác thực Bearer, upload multipart, body deployment ID, status, publish và drop.
- [Sonatype — Uploading a Bundle](https://central.sonatype.org/publish/publish-portal-upload/): Maven Repository Layout, archive formats, giới hạn kích thước và bundle nhiều component.
- [Sonatype — Generating a Portal Token](https://central.sonatype.org/publish/generate-portal-token/): tạo user token dùng để xác thực API.
- [Sonatype — Publishing Requirements](https://central.sonatype.org/publish/requirements/): POM, sources/Javadoc, checksum và chữ ký cần có trong bundle.
- [Apache Maven — Maven Repository Layout](https://maven.apache.org/repositories/layout.html): quy tắc ánh xạ GAV thành đường dẫn artifact trong repository.

Các UUID, GAV, tên deployment và token trong bài là ví dụ giả định. Khi vận hành thật, dùng Portal user token của tài khoản được cấp quyền, giữ nguyên deployment ID do API trả về và đối chiếu tài liệu Sonatype trước khi thay đổi request hoặc retry.
