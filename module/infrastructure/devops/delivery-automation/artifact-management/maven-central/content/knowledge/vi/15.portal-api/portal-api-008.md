# Kiểm tra trạng thái thực khi tải lên lỗi hoặc mất phản hồi trước khi thử lại

## 1. Tình huống nguy hiểm: client không biết upload đã thành công hay chưa

Khi gửi bundle lên Central Publisher Portal, client có thể gặp timeout, kết nối bị ngắt hoặc tiến trình CI bị dừng ngay sau khi gửi request. Trong trường hợp này, log có thể chỉ ghi nhận lỗi mạng mà không có deployment ID.

Điều đó **không chứng minh bundle chưa được Portal nhận**. Server có thể đã nhận và tạo deployment, nhưng response chứa ID bị mất trên đường về client. Nếu pipeline lập tức gửi lại cùng bundle, Portal có thể tạo thêm một deployment khác. Nhóm sẽ khó phân biệt deployment nào là lần gửi ban đầu, deployment nào cần publish và deployment nào cần xử lý lỗi.

Vì vậy, khi upload có kết quả không rõ ràng, publisher cần **đối soát trạng thái deployment trước khi gửi lại**. Central Publisher Portal cung cấp API để liệt kê deployment và kiểm tra trạng thái bằng deployment ID. Kết hợp các API này với tên deployment có thể nhận diện được, GAV, namespace và thời điểm gửi sẽ giúp CI tìm lại lần upload có thể đã thành công.

Bài học này thuộc phần Portal và API của quy trình phát hành thư viện JVM lên Maven Central. Sau bài học, người học có thể:

1. Phân biệt lỗi upload chắc chắn bị từ chối với kết quả upload chưa xác định.
2. Ghi nhận thông tin đủ để nhận diện một lần upload.
3. Tìm deployment đã được Portal tạo dù client mất response.
4. Đọc trạng thái PENDING, VALIDATING, VALIDATED, PUBLISHING, PUBLISHED và FAILED.
5. Quyết định khi nào tiếp tục chờ, publish, sửa bundle hoặc thử lại.
6. Thiết kế CI không gửi trùng deployment chỉ vì request trước bị timeout.

## 2. Hiểu kết quả của request upload

### 2.1. Upload bundle và deployment ID

Portal Publisher API nhận bundle qua:

```http
POST https://central.sonatype.com/api/v1/publisher/upload
Content-Type: multipart/form-data
Authorization: Bearer <portal-token>
```

Request multipart có một part tên bundle, chứa archive và có filename. API hỗ trợ hai query parameter tùy chọn:

- name: tên dễ nhận diện cho deployment trong Portal.
- publishingType: AUTOMATIC hoặc USER_MANAGED; nếu bỏ qua thì mặc định là USER_MANAGED.

Khi upload được chấp nhận, API trả HTTP 201 Created và response body là deployment ID. Ví dụ minh họa:

```text
HTTP/2 201
Content-Type: text/plain;charset=UTF-8

28570f16-da32-4c14-bd2e-c1acc0782365
```

Deployment ID là khóa nhận diện cần lưu lại để truy vấn trạng thái, publish hoặc drop deployment theo API. CI nên ghi ID ngay khi nhận được, cùng với GAV, tên deployment, thời điểm, build ID và checksum bundle.

### 2.2. Vì sao timeout không đồng nghĩa thất bại?

Một request upload có nhiều giai đoạn: client kết nối, gửi headers, gửi multipart body, server nhận và xử lý bundle, server tạo deployment rồi trả response. Kết nối có thể bị ngắt ở bất kỳ giai đoạn nào.

| Điều client quan sát được | Có thể kết luận gì? | Hành động phù hợp |
| --- | --- | --- |
| DNS lookup hoặc TCP/TLS connect thất bại trước khi gửi request | Có cơ sở cho rằng request chưa tới endpoint, nếu log chứng minh body chưa được gửi | Sửa kết nối rồi gửi request |
| Client lỗi khi đang gửi multipart body | Chưa biết server đã nhận đủ body hay chưa | Đối soát deployment trước khi gửi lại |
| Client báo timeout sau khi gửi body | Server có thể đã tạo deployment nhưng response chưa về | Đối soát deployment trước khi gửi lại |
| Server trả HTTP 201 và client nhận deployment ID | Upload đã được Portal chấp nhận | Lưu ID và truy vấn trạng thái |
| Server trả HTTP 4xx có nội dung lỗi | Request bị từ chối theo phản hồi nhận được; cần đọc mã và nội dung lỗi | Sửa nguyên nhân trước khi thử lại |
| Server trả HTTP 5xx hoặc gateway timeout | Kết quả có thể chưa xác định vì lỗi xảy ra ở phía server/gateway | Đối soát trước khi thử lại |

Một số HTTP client chỉ ghi timeout mà không cho biết request body đã được gửi đến đâu. Nếu không thể chứng minh request chưa được gửi, hãy coi kết quả là **ambiguous outcome** (kết quả chưa xác định).

### 2.3. Không giả định upload có tính idempotent

API upload dùng HTTP POST và tài liệu Portal không công bố cơ chế idempotency key cho endpoint này. Query parameter name chỉ là tên dễ nhận diện; không được xem là khóa chống trùng hoặc cam kết rằng hai request cùng tên sẽ được gộp thành một deployment.

Do đó:

- Không tự động retry POST upload khi timeout.
- Không coi cùng filename, cùng deployment name hoặc cùng checksum là bảo đảm Portal chỉ tạo một deployment.
- Trước khi gửi lại, phải kiểm tra danh sách deployment và trạng thái của lần gửi trước.

## 3. Ghi nhận thông tin trước khi upload

Đối soát sẽ khó nếu mọi deployment đều có tên chung như Deployment hoặc release. Trước khi upload, hãy tạo một tên dễ tìm và lưu một bản ghi của lần phát hành.

### 3.1. Đặt deployment name có thể truy vết

Có thể dùng cấu trúc:

```text
<project>-<version>-<ci-run>-<attempt>

Ví dụ:
report-core-1.4.0-build-582-attempt-1
```

Tên này giúp người vận hành phân biệt nhiều lần thử trong cùng một release. Tên deployment không phải idempotency key; nó chỉ là một thuộc tính để nhận diện và tìm kiếm.

Tránh đưa token, email cá nhân, đường dẫn nội bộ hoặc thông tin nhạy cảm vào tên deployment. Tên cần đủ ngắn để đọc được trong Portal và log.

### 3.2. Lưu release attempt record

Trước khi gửi, CI nên ghi lại tối thiểu:

| Trường | Ví dụ | Mục đích |
| --- | --- | --- |
| Namespace / groupId | com.example | Giới hạn phạm vi tìm deployment |
| GAV | com.example:report-core:1.4.0 | Đối chiếu component trong deployment |
| Deployment name | report-core-1.4.0-build-582-attempt-1 | Tìm deployment trong danh sách |
| Publishing type | USER_MANAGED | Biết deployment cần publish thủ công hay tự động |
| CI run/build ID | 582 | Truy vết job đã tạo bundle |
| Upload attempt | 1 | Phân biệt lần gửi trong một release |
| Bundle SHA-256 | Giá trị checksum của archive | So sánh bundle dự định gửi với bundle của lần thử |
| Thời điểm bắt đầu upload | UTC timestamp | Thu hẹp khoảng thời gian tìm kiếm |
| Deployment ID | Ghi ngay khi nhận HTTP 201 | Truy vấn trạng thái chính xác |
| Trạng thái cuối | PUBLISHED, FAILED... | Ghi nhận kết quả thực tế |

Không ghi bearer token hoặc giá trị bí mật vào release attempt record. Chỉ lưu tham chiếu secret name/version nếu cần truy vết cấu hình xác thực.

### 3.3. Lưu response và log an toàn

Khi gọi API, CI nên lưu:

- HTTP status code.
- Thời gian gửi request và thời gian nhận response.
- Deployment name và tên file bundle.
- Deployment ID nếu response có body.
- Request/correlation ID nếu hệ thống trung gian cung cấp.
- Thông báo lỗi đã được lọc bí mật.

Không bật log có thể in header Authorization, token, mật khẩu hoặc nội dung private signing key. Có thể giữ stdout/stderr của curl hoặc HTTP client sau khi kiểm tra đã che credential.

## 4. Tìm deployment khi response upload bị mất

### 4.1. Dùng API liệt kê deployments

Central Publisher API cung cấp endpoint:

```http
GET https://central.sonatype.com/api/v1/publisher/deployments
Authorization: Bearer <portal-token>
```

Endpoint này liệt kê các deployment của tài khoản và hỗ trợ bộ lọc tùy chọn. Cấu trúc bộ lọc và phân trang hiện hành được mô tả trong OpenAPI tại:

https://central.sonatype.com/api-doc

Khi cần tìm deployment bị mất ID, dùng API list để giới hạn theo namespace, tên hoặc trạng thái nếu các bộ lọc tương ứng có trong phiên bản API đang sử dụng; nếu không, lấy danh sách rồi đối chiếu cục bộ. Kiểm tra tất cả các trang kết quả khi API trả dữ liệu phân trang.

Ví dụ gọi endpoint không truyền bộ lọc:

```bash
curl --silent --show-error \
  --header "Authorization: Bearer $CENTRAL_BEARER" \
  "https://central.sonatype.com/api/v1/publisher/deployments"
```

CENTRAL_BEARER là secret đã được tạo từ Central Portal user token và inject vào môi trường CI. Không ghi giá trị của biến này ra terminal hoặc log.

### 4.2. Đối chiếu deployment candidate

Không chọn deployment chỉ vì tên gần giống. Đối chiếu nhiều dấu hiệu:

1. Namespace có khớp groupId dự kiến không?
2. Deployment name có khớp tên đã gửi trong request không?
3. createTimestamp và updateTimestamp có nằm gần thời điểm upload không?
4. Deployment components hoặc PURLs có chứa đúng artifact/version không?
5. Deployment state có phù hợp với thời điểm và publishing type không?
6. Nếu API cho phép xem file deployment, danh sách tệp có khớp bundle mong đợi không?

Một deployment list item có thể cung cấp deploymentId, deploymentName, namespace, deploymentState, thời điểm tạo/cập nhật và thông tin component. Dùng các trường này để tìm candidate, sau đó truy vấn trạng thái chi tiết bằng deployment ID.

Nếu có nhiều deployment cùng namespace hoặc tên tương tự, không đoán deployment nào là lần upload vừa rồi. So sánh thời điểm, GAV/PURL và thành phần bundle. Nếu vẫn chưa phân biệt được, giữ nguyên các deployment và nhờ người phụ trách release hoặc Central Support xác minh.

### 4.3. Kiểm tra trên Central Publisher Portal UI

API list là cách thuận tiện để tự động hóa; giao diện Portal là kênh đối chiếu bổ sung:

1. Mở https://central.sonatype.com/publishing/deployments.
2. Đăng nhập bằng tài khoản có quyền xem namespace.
3. Tìm deployment theo tên và khoảng thời gian upload.
4. Kiểm tra namespace, trạng thái, tên deployment và validation result.
5. Ghi lại deployment ID tìm được vào CI release record.

Nếu API và giao diện chưa hiển thị deployment ngay sau timeout, đợi một khoảng ngắn rồi truy vấn lại. Không suy ra “không tồn tại” từ một lần tìm kiếm tức thời ngay sau request.

## 5. Truy vấn trạng thái bằng deployment ID

Khi đã tìm được ID, dùng endpoint status:

```http
POST https://central.sonatype.com/api/v1/publisher/status?id=<deployment-id>
Authorization: Bearer <portal-token>
```

Ví dụ:

```bash
curl --silent --show-error \
  --request POST \
  --header "Authorization: Bearer $CENTRAL_BEARER" \
  "https://central.sonatype.com/api/v1/publisher/status?id=$DEPLOYMENT_ID"
```

Response minh họa:

```json
{
  "deploymentId": "28570f16-da32-4c14-bd2e-c1acc0782365",
  "deploymentName": "report-core-1.4.0-build-582-attempt-1",
  "deploymentState": "VALIDATING",
  "purls": [
    "pkg:maven/com.example/report-core@1.4.0"
  ]
}
```

Đây là response minh họa. Dữ liệu thực tế có thể có thêm trường errors hoặc thông tin khác tùy trạng thái.

## 6. Diễn giải trạng thái deployment

Central Publisher Portal API sử dụng các trạng thái chính sau:

| Trạng thái | Ý nghĩa | Hành động tiếp theo |
| --- | --- | --- |
| PENDING | Bundle đã được upload và đang chờ validation service xử lý | Chờ và truy vấn lại; không upload trùng |
| VALIDATING | Validation service đang kiểm tra bundle | Chờ kết quả; nếu kéo dài bất thường, kiểm tra trạng thái dịch vụ |
| VALIDATED | Bundle đã qua validation và chờ publisher bấm publish khi dùng USER_MANAGED | Kiểm tra GAV và deployment, sau đó publish đúng deployment nếu release được duyệt |
| PUBLISHING | Deployment đã được yêu cầu publish và đang được đồng bộ lên Maven Central | Chờ trạng thái cuối; không gửi lại bundle |
| PUBLISHED | Deployment đã được tải lên Maven Central thành công | Xác minh artifact bằng GAV và ghi nhận release hoàn tất |
| FAILED | Deployment gặp lỗi; response status có thể có trường errors chứa chi tiết | Đọc lỗi, sửa nguyên nhân; giữ deployment nếu cần hỗ trợ |

### 6.1. PENDING, VALIDATING hoặc PUBLISHING

Đây là các trạng thái đang xử lý. Khi nhận một trong các trạng thái này:

- Giữ deployment ID.
- Tiếp tục polling status với khoảng chờ hợp lý và tăng dần nếu cần.
- Không gửi lại upload chỉ vì trạng thái chưa đổi.
- Nếu pipeline có giới hạn thời gian, kết thúc job ở trạng thái đang chờ nhưng giữ deployment ID để workflow khác tiếp tục theo dõi.

Status request là thao tác đọc trạng thái; nó khác với POST upload tạo deployment mới.

### 6.2. VALIDATED

VALIDATED có nghĩa bundle đã qua kiểm tra. Với USER_MANAGED (mặc định), deployment vẫn chờ thao tác publish thủ công trong Portal. Nếu quy trình dùng API, có thể gọi:

```http
POST https://central.sonatype.com/api/v1/publisher/deployment/<deployment-id>
Authorization: Bearer <portal-token>
```

Chỉ thực hiện publish khi đã xác nhận deployment chứa đúng GAV, đúng phiên bản và được phê duyệt. Không upload lại chỉ vì trạng thái đang là VALIDATED.

Với AUTOMATIC, Portal tự chuyển sang publish sau khi validation thành công. Không gọi publish thủ công như thể deployment là USER_MANAGED; tiếp tục theo dõi tới PUBLISHED hoặc FAILED.

### 6.3. FAILED

Đọc trường errors trong status response và validation result trong Portal. Phân loại nguyên nhân, ví dụ:

- Thiếu artifact, POM hoặc metadata bắt buộc.
- Chữ ký .asc thiếu hoặc không hợp lệ.
- Checksum không khớp.
- GAV/namespace hoặc version không phù hợp.
- Bundle sai cấu trúc hoặc có tệp không hợp lệ.

Sửa ở build/publishing configuration, tạo bundle mới và gửi một deployment mới sau khi đã hiểu kết quả lần trước. Ghi nhận deployment ID cũ và deployment ID mới trong cùng release record để truy vết.

Nếu cần mở yêu cầu hỗ trợ Sonatype, **không drop deployment FAILED trước khi support xem xét**, vì các tệp gắn với deployment có thể hữu ích cho điều tra. Chỉ drop deployment ở trạng thái được API cho phép khi đã xác định không cần giữ lại để hỗ trợ và có quyết định cleanup rõ ràng.

### 6.4. PUBLISHED

PUBLISHED xác nhận deployment đã được tải lên Maven Central. Publisher vẫn nên kiểm tra từ góc nhìn consumer:

1. Đối chiếu PURL/GAV trong status response.
2. Kiểm tra artifact có thể truy cập theo tọa độ đã phát hành.
3. Tạo consumer Maven hoặc Gradle để resolve dependency.
4. Xác minh POM, JAR và chữ ký bằng public key đã công bố.
5. Lưu deployment ID, trạng thái, thời điểm và checksum trong release record.

Không gửi lại bundle khi deployment đã ở trạng thái PUBLISHED. Maven Central không cho sửa hoặc ghi đè một release đã công bố; nếu phát hiện lỗi nội dung, cần xử lý theo chính sách version mới và quy trình hỗ trợ phù hợp.

## 7. Quy trình xử lý timeout trước khi retry

Đây là playbook có thể áp dụng cho CI/CD khi POST upload không trả deployment ID.

### Bước 1 — dừng retry tự động

Đánh dấu attempt là UPLOAD_OUTCOME_UNKNOWN. Giữ bundle, checksum, deployment name, namespace, GAV, build ID và log đã lọc secret. Không khởi chạy lại task upload trong cùng nhánh xử lý lỗi.

### Bước 2 — tìm deployment theo metadata đã ghi

Gọi GET /api/v1/publisher/deployments bằng cùng Central Portal account/token. Lọc hoặc đối chiếu theo namespace, deployment name, thời điểm và GAV. Nếu có nhiều trang, đọc hết các trang phù hợp.

### Bước 3 — xác minh candidate

Nếu tìm thấy một candidate phù hợp, lấy deploymentId và gọi POST /api/v1/publisher/status?id=... Đối chiếu PURLs/components và trạng thái trước khi quyết định bước tiếp theo.

### Bước 4 — xử lý theo trạng thái

- PENDING, VALIDATING, PUBLISHING: chờ và polling.
- VALIDATED: nếu USER_MANAGED, kiểm tra rồi publish deployment hiện có.
- PUBLISHED: ghi nhận thành công, không upload lại.
- FAILED: đọc lỗi, giữ deployment nếu cần support, sửa bundle rồi tạo attempt mới theo quy trình release.

### Bước 5 — nếu chưa tìm thấy candidate

Nếu lần truy vấn đầu không thấy deployment:

1. Đợi một khoảng ngắn để Portal hoàn tất việc ghi nhận.
2. Truy vấn lại danh sách deployment với đúng namespace và khoảng thời gian.
3. Kiểm tra Deployments tab trên Portal.
4. Xác minh client có thực sự gửi hết multipart body hay lỗi xảy ra trước khi gửi.
5. Nếu vẫn không có kết quả nhưng request có thể đã tới server, giữ attempt ở trạng thái chưa xác định và hỏi Central Support hoặc người phụ trách release trước khi gửi lại.

Chỉ retry khi có đủ bằng chứng lần upload trước không tạo deployment, hoặc có quyết định vận hành chấp nhận rủi ro tạo thêm deployment. Mỗi lần retry cần có attempt number và deployment name mới để không nhầm với lần trước.

Không có deployment trong một lần list ngay sau timeout không phải bằng chứng tuyệt đối rằng server chưa nhận request.

## 8. Ví dụ xử lý bằng curl

Các lệnh sau minh họa cách dùng API. Chúng dùng biến môi trường cho bearer token; không thay bằng token thật trong tài liệu hoặc commit.

### 8.1. Tìm deployment

```bash
curl --silent --show-error \
  --header "Authorization: Bearer $CENTRAL_BEARER" \
  "https://central.sonatype.com/api/v1/publisher/deployments"
```

Dùng OpenAPI tại https://central.sonatype.com/api-doc để xem bộ lọc và phân trang hiện hành của endpoint list. Nếu lấy danh sách đầy đủ, đối chiếu các trường namespace, deploymentName, createTimestamp, deploymentState và component.

### 8.2. Kiểm tra deployment ID đã tìm được

```bash
curl --silent --show-error \
  --request POST \
  --header "Authorization: Bearer $CENTRAL_BEARER" \
  "https://central.sonatype.com/api/v1/publisher/status?id=$DEPLOYMENT_ID"
```

Nếu response có deploymentState là FAILED, lưu errors và validation result trước khi sửa bundle.

### 8.3. Publish deployment đã VALIDATED

Chỉ dùng với deployment USER_MANAGED đã được xác nhận đúng và đã qua phê duyệt:

```bash
curl --silent --show-error \
  --request POST \
  --header "Authorization: Bearer $CENTRAL_BEARER" \
  "https://central.sonatype.com/api/v1/publisher/deployment/$DEPLOYMENT_ID"
```

API có thể trả HTTP 204 No Content khi yêu cầu publish được chấp nhận. Tiếp tục truy vấn status cho tới khi deployment đạt trạng thái cuối.

## 9. Tránh các lỗi vận hành khi tự động hóa

| Cách làm sai | Rủi ro | Cách làm phù hợp |
| --- | --- | --- |
| Tự động retry mọi POST khi timeout | Tạo nhiều deployment cho cùng bundle | Reconcile bằng deployment list và status trước khi retry |
| Dùng tên deployment chung như Deployment | Khó nhận diện attempt | Đặt tên có project, version, CI run và attempt |
| Chỉ kiểm tra HTTP status từ client | Bỏ sót trường hợp server đã nhận nhưng response mất | Kiểm tra trạng thái thực trên Portal |
| Coi VALIDATED là đã public | Consumer chưa tải được artifact | Publish nếu USER_MANAGED rồi đợi PUBLISHED |
| Coi PUBLISHING là thất bại | Có thể tạo deployment trùng | Tiếp tục polling status |
| Drop deployment FAILED ngay lập tức | Mất dữ liệu cần cho support | Giữ deployment khi cần điều tra |
| Chỉ dựa vào webhook | Webhook có thể thiếu hoặc trùng notification theo điều kiện Portal | Dùng API status làm nguồn xác minh, webhook chỉ hỗ trợ thông báo |
| Không lưu deployment ID | Mất dấu release sau khi job kết thúc | Ghi ID vào release record và build artifact metadata |
| In toàn bộ request headers vào log | Lộ bearer token | Che Authorization và secret trong log |

### 9.1. Webhook là tín hiệu bổ sung

Central Publisher Portal hỗ trợ webhook gửi thông báo về deployment ID, deployment name, timestamp, trạng thái và package URL. Webhook hữu ích để đánh thức workflow theo dõi hoặc thông báo cho nhóm release.

Tuy nhiên, webhook không nên là nguồn duy nhất để kết luận trạng thái. Tài liệu Sonatype nêu một số giới hạn: notification VALIDATED không được gửi khi autoPublish bật trong Maven plugin; notification PUBLISHED có thể bị lặp hoặc thiếu tùy điều kiện publish. Khi cần quyết định retry hoặc xác nhận release, hãy truy vấn API status/list hoặc kiểm tra Portal.

### 9.2. Lưu deployment history

Central Publisher Portal dọn các deployment cũ khỏi tab Deployments sau một khoảng thời gian. Vì vậy, CI cần lưu deployment ID, GAV, checksum, timestamp, trạng thái cuối và build ID trong hệ thống lưu trữ release của tổ chức. Không phụ thuộc vào việc Portal giữ lịch sử deployment vô thời hạn.

## 10. Phân biệt Publisher API với OSSRH Staging API tương thích

Một số plugin cũ có thể gửi artifact qua dịch vụ tương thích OSSRH Staging API thay vì gọi trực tiếp Portal Publisher API. Đây là hai đường tích hợp khác nhau.

- **Portal Publisher API:** upload bundle qua POST /api/v1/publisher/upload, nhận deployment ID và truy vấn bằng POST /api/v1/publisher/status.
- **OSSRH Staging API compatibility service:** plugin cũ có thể upload theo cấu trúc Maven repository; publisher cần gọi các manual endpoint theo hướng dẫn Sonatype để chuyển deployment vào Portal.

Với luồng OSSRH compatibility, tài liệu Sonatype mô tả GET /manual/search/repositories để tìm repository key; kết quả có portal_deployment_id có thể dùng với Portal status API. Khi upload qua manual endpoint, có thể chọn publishing_type=portal_api để upload vào Portal rồi tiếp tục truy vấn status bằng Portal Publisher API.

Không dùng repository key của OSSRH compatibility service làm deployment ID. Nếu pipeline đang dùng plugin cũ, hãy xác định rõ endpoint và quy trình chuyển staging trước khi thực hiện đối soát.

## 11. Checklist trước khi cho phép retry

Trước khi gửi lại một bundle có kết quả upload chưa rõ:

- [ ] Attempt trước đã được đánh dấu UPLOAD_OUTCOME_UNKNOWN.
- [ ] Bundle, SHA-256, GAV, namespace, deployment name và CI run ID đã được lưu.
- [ ] Không còn request upload cũ đang chạy ở background.
- [ ] Đã truy vấn GET /api/v1/publisher/deployments.
- [ ] Đã kiểm tra các trang/filter phù hợp và đối chiếu tên, namespace, thời điểm, component.
- [ ] Đã kiểm tra Deployments tab trên Central Publisher Portal.
- [ ] Nếu tìm thấy candidate, đã lấy deployment ID và gọi status API.
- [ ] Nếu status là PENDING/VALIDATING/PUBLISHING, đã chọn tiếp tục chờ thay vì upload mới.
- [ ] Nếu status là VALIDATED, đã xác nhận publishing type và quyết định publish đúng deployment.
- [ ] Nếu status là PUBLISHED, đã dừng upload và xác minh artifact từ phía consumer.
- [ ] Nếu status là FAILED, đã lưu errors và validation result trước khi sửa.
- [ ] Nếu chưa tìm thấy deployment, đã thực hiện truy vấn lại và xác minh request có thể đã tới server hay không.
- [ ] Quyết định retry đã được ghi nhận; attempt mới có tên và số lần thử riêng.

## 12. Bài thực hành và câu hỏi tự đánh giá

### Bài 1 — response bị mất sau upload

Một pipeline gửi bundle com.example:report-core:1.4.0, đặt deployment name report-core-1.4.0-build-582-attempt-1. Client timeout sau khi gửi multipart body và không nhận deployment ID.

Hãy mô tả các bước tìm deployment trong Portal API, đối chiếu namespace/name/time/PURL, lấy deployment ID và kiểm tra trạng thái. Giải thích vì sao không được gửi lại bundle ngay.

### Bài 2 — xử lý các trạng thái

Với mỗi trạng thái dưới đây, hãy quyết định hành động tiếp theo:

- PENDING
- VALIDATING
- VALIDATED với publishing type USER_MANAGED
- VALIDATED với publishing type AUTOMATIC
- PUBLISHING
- PUBLISHED
- FAILED

Nêu rõ trạng thái nào cần chờ, trạng thái nào cần publish, trạng thái nào cần sửa bundle và trạng thái nào không được upload lại.

### Bài 3 — thiết kế retry an toàn

Thiết kế pseudo workflow cho CI gồm các nhánh: upload trả 201, timeout sau khi gửi body, 4xx, 5xx, deployment tìm thấy, không tìm thấy và có nhiều candidate. Mỗi nhánh phải ghi rõ deployment ID, status và điều kiện retry.

### Câu hỏi tự đánh giá

1. Vì sao timeout sau khi gửi request không chứng minh Portal chưa nhận bundle?
2. HTTP 201 response cung cấp thông tin nào cần lưu ngay?
3. Deployment name có phải idempotency key không? Vì sao?
4. Endpoint nào liệt kê deployments và endpoint nào truy vấn status theo ID?
5. VALIDATED khác PUBLISHED ở điểm nào?
6. Khi nào cần giữ deployment FAILED để gửi Central Support?
7. Vì sao nên kiểm tra nhiều trường như namespace, thời điểm, GAV/PURL thay vì chỉ deployment name?
8. Vì sao webhook nên bổ sung chứ không thay thế status API?
9. Điểm khác nhau giữa Portal Publisher API và OSSRH Staging API compatibility service là gì?

Một pipeline phát hành đáng tin cậy phải biết deployment nào đã được Portal nhận, deployment nào đang xử lý và deployment nào đã công khai. Đối soát trạng thái trước khi retry giúp tránh upload trùng, giữ được dấu vết release và xử lý lỗi có căn cứ.

## 13. Tài liệu tham khảo chính thức

- [Sonatype — Publishing By Using the Portal Publisher API](https://central.sonatype.org/publish/publish-portal-api/): endpoint upload, deployment ID, status, publish/drop và kiểm tra deployment.
- [Sonatype — Central Publisher API OpenAPI](https://central.sonatype.com/api-doc): danh sách endpoint, bộ lọc, schema và tham số API hiện hành.
- [Sonatype — Central Publisher Portal Guide](https://central.sonatype.org/publish/publish-portal-guide/): validation, deployment UI và webhook notification.
- [Sonatype — Publishing By Using the Portal OSSRH Staging API](https://central.sonatype.org/publish/publish-portal-ossrh-staging-api/): luồng tương thích plugin cũ, tìm repository key và chuyển deployment vào Portal.
- [Sonatype — What Happened To My Deployments?](https://central.sonatype.org/faq/what-happened-to-my-deployments/): chính sách dọn deployment history và cách yêu cầu thông tin lịch sử.

API, bộ lọc và giao diện có thể được cập nhật. Khi triển khai client thực tế, hãy kiểm tra OpenAPI hiện hành và giữ nguyên nguyên tắc: nếu kết quả POST upload chưa xác định, đối soát deployment trước khi gửi lại.
