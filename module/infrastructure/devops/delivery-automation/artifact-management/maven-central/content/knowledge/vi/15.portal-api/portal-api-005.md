# Phân biệt USER_MANAGED với AUTOMATIC khi gửi deployment

Central Publisher Portal nhận một deployment bundle, kiểm tra cấu trúc và metadata, sau đó đưa component lên Maven Central nếu bundle hợp lệ. Khi gửi bundle qua Portal Publisher API, publisher có thể chọn một trong hai chế độ:

- **USER_MANAGED**: Portal kiểm tra deployment rồi chờ người phát hành chủ động xác nhận publish.
- **AUTOMATIC**: Portal kiểm tra deployment rồi tự chuyển sang publish nếu validation thành công.

Cả hai chế độ đều chạy validation. Khác biệt nằm ở **điểm kiểm soát trước khi công bố**: USER_MANAGED giữ một bước phê duyệt sau validation; AUTOMATIC bỏ bước chờ xác nhận thủ công sau khi bundle đã được chấp nhận để upload. Lựa chọn này ảnh hưởng trực tiếp tới cách thiết kế CI/CD, quyền phê duyệt và xử lý release lỗi.

## 1. Hai chế độ điều khiển cùng một quy trình validation

Tham số `publishingType` của endpoint upload nhận hai giá trị viết hoa:

| Chế độ | Hành vi sau upload | Ai quyết định publish? | Giá trị mặc định |
| --- | --- | --- | --- |
| `USER_MANAGED` | Bundle được validation; khi đạt `VALIDATED`, deployment chờ bước publish riêng | Người có quyền phát hành, qua Portal UI hoặc lệnh publish API | **Có** |
| `AUTOMATIC` | Bundle được validation; nếu đạt yêu cầu, Portal tự chuyển deployment sang publish | Quy tắc tự động của Portal sau validation; không chờ nút Publish | Không |

Không có chế độ nào bỏ qua validation. `AUTOMATIC` **không** có nghĩa upload xong là phát hành ngay, và cũng không có nghĩa Portal chấp nhận bundle không hợp lệ. Nó chỉ tự động tiếp tục khi validation đã thành công.

### USER_MANAGED: giữ cổng phê duyệt sau validation

Với `USER_MANAGED`, quá trình thường đi theo trình tự:

1. CI tạo bundle và gửi lên Portal.
2. Portal tiếp nhận deployment và chạy validation.
3. Nếu hợp lệ, trạng thái chuyển sang `VALIDATED`.
4. Deployment nằm chờ người phát hành kiểm tra và xác nhận.
5. Người phát hành chọn **Publish** trong Portal UI hoặc gọi endpoint publish API.
6. Portal chuyển sang `PUBLISHING`, sau đó `PUBLISHED`.

Cách này hữu ích khi tổ chức muốn xem kết quả validation, kiểm tra GAV, đối chiếu release notes, xác nhận đúng commit/tag và duyệt thay đổi trước khi công bố. Nó cũng phù hợp trong giai đoạn mới thiết lập pipeline hoặc khi release cần người chịu trách nhiệm xác nhận cuối cùng.

### AUTOMATIC: tiếp tục publish ngay sau validation thành công

Với `AUTOMATIC`, trình tự là:

1. CI tạo bundle từ một commit/tag đã được kiểm tra và phê duyệt.
2. CI gửi bundle với `publishingType=AUTOMATIC`.
3. Portal tiếp nhận và chạy validation như bình thường.
4. Nếu validation thành công, Portal tự bắt đầu publish.
5. Deployment chuyển sang `PUBLISHING`, sau đó `PUBLISHED`.

Nếu validation thất bại, deployment ở `FAILED` và không được publish. Cần xem lỗi, sửa bundle hoặc cấu hình, rồi gửi một deployment mới. `AUTOMATIC` phù hợp với pipeline đã có các cổng kiểm soát trước upload, ví dụ tag release được bảo vệ, test bắt buộc, phê duyệt môi trường và kiểm tra artifact.

## 2. Khi nào chọn chế độ nào?

| Tình huống | Lựa chọn phù hợp | Lý do |
| --- | --- | --- |
| Đang thiết lập lần đầu Portal Publisher API | `USER_MANAGED` | Có thời gian xem validation result và kiểm tra bundle trước publish |
| Release cần người duyệt sau khi CI build xong | `USER_MANAGED` | Giữ bước xác nhận cuối cùng trong Portal hoặc qua API |
| Thư viện quan trọng, thay đổi API cần release manager kiểm tra | `USER_MANAGED` | Cho phép rà soát tọa độ, version, nội dung và kế hoạch phát hành |
| Pipeline release đã được bảo vệ bằng tag, test và approval trước upload | `AUTOMATIC` | Không cần thêm thao tác Publish sau validation |
| Phát hành định kỳ từ CI đã ổn định | `AUTOMATIC` | Giảm thao tác thủ công và rút ngắn thời gian chờ |
| Chưa chắc bundle có đúng version hoặc đúng nội dung | `USER_MANAGED` | Có thể dừng sau validation để điều tra trước khi publish |

Một nguyên tắc vận hành hữu ích:

- Nếu cần **phê duyệt sau validation**, chọn `USER_MANAGED`.
- Nếu đã **phê duyệt trước khi upload** và muốn Portal tiếp tục sau validation, chọn `AUTOMATIC`.

Không nên chọn `AUTOMATIC` chỉ để làm pipeline nhanh hơn khi chưa có cổng kiểm soát release. Khi một component đã được publish trên Maven Central, nội dung version đó không thể sửa hoặc xóa; lỗi cần được khắc phục bằng version mới.

## 3. Upload endpoint và tham số publishingType

Endpoint nhận bundle:

```http
POST https://central.sonatype.com/api/v1/publisher/upload
```

Request sử dụng `multipart/form-data` với một part tên `bundle`, có nội dung là archive bundle (ví dụ ZIP) và filename xác định. Hai query parameter tùy chọn:

| Parameter | Ý nghĩa |
| --- | --- |
| `name` | Tên dễ đọc để nhận diện deployment trong Portal |
| `publishingType` | `USER_MANAGED` hoặc `AUTOMATIC` |

Nếu không truyền `publishingType`, API dùng `USER_MANAGED`. Trong pipeline production, nên truyền rõ chế độ để tránh phụ thuộc vào giá trị mặc định và giúp reviewer đọc được ý định release ngay trong workflow.

`name` nên có tọa độ hoặc release tag, ví dụ `com.example:payment-client:2.4.0`. Tên này giúp tìm deployment trong Portal; nó không thay thế GAV được khai báo trong POM.

## 4. Xác thực bằng Portal User Token

Publisher API sử dụng user token được tạo từ tài khoản Central Portal. Token gồm username và password do Portal cấp. API yêu cầu ghép hai giá trị bằng dấu `:` rồi Base64 encode chuỗi đó; kết quả được gửi trong header chuẩn:

```http
Authorization: Bearer <BASE64(username:password)>
```

Tài liệu API cũng đề cập scheme `UserToken`, nhưng khuyến nghị dùng chuẩn `Bearer`; không nên xây tích hợp mới dựa vào scheme không chuẩn đó.

Ví dụ tạo giá trị bearer trong Bash từ CI secrets:

```bash
CENTRAL_TOKEN="$(printf '%s:%s' \
  "$CENTRAL_TOKEN_USERNAME" \
  "$CENTRAL_TOKEN_PASSWORD" | base64 | tr -d '\r\n')"
```

`CENTRAL_TOKEN_USERNAME` và `CENTRAL_TOKEN_PASSWORD` phải được cấp từ secret manager của CI. Không ghi token thật vào source code, log, artifact, build cache hoặc file cấu hình được commit. Chỉ tài khoản có quyền publish namespace tương ứng mới có thể gửi deployment hợp lệ.

## 5. Gửi deployment ở chế độ USER_MANAGED

Ví dụ gửi bundle `central-bundle.zip` và giữ bước phê duyệt sau validation:

```bash
curl --fail-with-body --request POST \
  --header "Authorization: Bearer $CENTRAL_TOKEN" \
  --form "bundle=@central-bundle.zip;type=application/octet-stream" \
  "https://central.sonatype.com/api/v1/publisher/upload?name=com.example:payment-client:2.4.0&publishingType=USER_MANAGED"
```

Khi upload thành công, API trả HTTP `201 Created` và phần thân chứa **deployment ID** (UUID), ví dụ dạng:

```text
28570f16-32da-4c14-bd2e-c1acc0782365
```

Đây là ID của deployment trong Portal, không phải mã version hay GAV. Lưu ID này trong CI job output hoặc release record để truy vấn trạng thái ở các bước sau. Không đưa token vào log; deployment ID không phải credential nhưng vẫn hữu ích để truy vết release.

Sau khi validation thành công, người có quyền có thể publish bằng Portal UI. Nếu muốn điều khiển bằng API, dùng endpoint:

```bash
curl --fail-with-body --request POST \
  --header "Authorization: Bearer $CENTRAL_TOKEN" \
  "https://central.sonatype.com/api/v1/publisher/deployment/$DEPLOYMENT_ID"
```

API publish endpoint chỉ áp dụng khi deployment ở trạng thái `VALIDATED`. Phản hồi thành công thường là HTTP `204 No Content`; sau đó tiếp tục truy vấn trạng thái tới khi `PUBLISHED`.

Lưu ý: nếu mục tiêu là có người duyệt thật sự, không gọi lệnh publish ngay trong cùng job upload mà chưa có approval gate. Có thể để CI upload và chờ, rồi một release manager xác nhận trong Portal hoặc kích hoạt job publish riêng sau bước phê duyệt.

## 6. Gửi deployment ở chế độ AUTOMATIC

Request giống chế độ USER_MANAGED, chỉ khác giá trị `publishingType`:

```bash
curl --fail-with-body --request POST \
  --header "Authorization: Bearer $CENTRAL_TOKEN" \
  --form "bundle=@central-bundle.zip;type=application/octet-stream" \
  "https://central.sonatype.com/api/v1/publisher/upload?name=com.example:payment-client:2.4.0&publishingType=AUTOMATIC"
```

Khi API trả deployment ID, hãy lưu ID và truy vấn trạng thái. Không xem HTTP `201` là bằng chứng đã phát hành. HTTP `201` chỉ cho biết yêu cầu upload đã tạo deployment thành công; validation và publish vẫn đang diễn ra.

Khi validation đạt, Portal tự tiếp tục. Không cần gọi endpoint `POST /api/v1/publisher/deployment/{deploymentId}` cho deployment đã chọn `AUTOMATIC`. Endpoint đó dùng để publish deployment `USER_MANAGED` đang chờ ở `VALIDATED`.

Nếu CI cần đợi tới khi artifact có trên Central, hãy tiếp tục poll tới `PUBLISHED` thay vì kết thúc job ngay sau upload. Nếu chỉ đợi `VALIDATED`, job có thể thành công trong khi component vẫn chưa được công bố.

## 7. Theo dõi deploymentState

Sau khi nhận deployment ID, truy vấn endpoint status:

```bash
curl --fail-with-body --request POST \
  --header "Authorization: Bearer $CENTRAL_TOKEN" \
  "https://central.sonatype.com/api/v1/publisher/status?id=$DEPLOYMENT_ID"
```

Response là JSON có các trường như `deploymentId`, `deploymentName`, `deploymentState`, `purls` và `errors` khi có lỗi. Các trạng thái chính:

| Trạng thái | Ý nghĩa | Hành động tiếp theo |
| --- | --- | --- |
| `PENDING` | Bundle đã upload và chờ validation service xử lý | Tiếp tục chờ và kiểm tra trạng thái |
| `VALIDATING` | Portal đang chạy validation | Chờ kết quả; chưa publish |
| `VALIDATED` | Validation thành công; deployment chờ người publish | Với USER_MANAGED, kiểm tra và phê duyệt |
| `PUBLISHING` | Portal đang chuyển artifact lên Maven Central | Tiếp tục theo dõi |
| `PUBLISHED` | Artifact đã publish thành công | Xác minh GAV/tệp từ repository |
| `FAILED` | Deployment gặp lỗi; response có thể kèm trường `errors` | Đọc lỗi, sửa bundle/build và tạo deployment mới |

Với `USER_MANAGED`, trạng thái `VALIDATED` là điểm chờ phê duyệt. Với `AUTOMATIC`, sau validation thành công Portal tự chuyển sang bước publish; khi poll, trạng thái có thể đã tiến tới `PUBLISHING` trước khi client quan sát được trạng thái trung gian.

Một response rút gọn có thể trông như sau:

```json
{
  "deploymentId": "28570f16-32da-4c14-bd2e-c1acc0782365",
  "deploymentName": "com.example:payment-client:2.4.0",
  "deploymentState": "VALIDATED",
  "purls": [
    "pkg:maven/com.example/payment-client@2.4.0"
  ]
}
```

`purls` là Package URLs mà Portal nhận diện từ component. Hãy đối chiếu GAV trong `purls` với release dự định để phát hiện nhầm groupId/artifactId/version trước khi publish thủ công.

## 8. Thiết kế CI/CD cho từng chế độ

### Pipeline USER_MANAGED

Một pipeline có cổng phê duyệt sau validation có thể tổ chức như sau:

```mermaid
flowchart TD
  A["Tag release được bảo vệ"] --> B["Build + test + kiểm tra metadata"]
  B --> C["Đóng gói checksum và chữ ký"]
  C --> D["Upload publishingType=USER_MANAGED"]
  D --> E["Lưu deploymentId"]
  E --> F["Poll status"]
  F --> G{"deploymentState"}
  G -->|"PENDING / VALIDATING"| F
  G -->|"FAILED"| H["Đọc errors, sửa và tạo deployment mới"]
  G -->|"VALIDATED"| I["Release manager kiểm tra GAV và validation"]
  I --> J{"Phê duyệt?"}
  J -->|"Không"| K["Drop deployment nếu không cần giữ để Support điều tra"]
  J -->|"Có"| L["Publish trong Portal hoặc gọi publish API"]
  L --> M["Poll đến PUBLISHED"]
  M --> N["Xác minh artifact trên Maven Central"]
```

Bước phê duyệt có thể bao gồm:

- Đối chiếu `groupId:artifactId:version` với tag release.
- Xác nhận đúng branch/commit và changelog.
- Kiểm tra POM, dependencies, sources/Javadoc, checksum và chữ ký.
- Xem validation result và lý do cảnh báo (nếu có).
- Xác nhận release manager chịu trách nhiệm cho version sắp công bố.

### Pipeline AUTOMATIC

Với `AUTOMATIC`, approval phải được thực hiện **trước bước upload**, hoặc nằm trong điều kiện bảo vệ của CI:

```mermaid
flowchart TD
  A["Tag release được bảo vệ"] --> B["Build + test + kiểm tra metadata"]
  B --> C["Approval environment / release gate"]
  C --> D["Đóng gói checksum và chữ ký"]
  D --> E["Upload publishingType=AUTOMATIC"]
  E --> F["Lưu deploymentId"]
  F --> G["Poll status"]
  G --> H{"deploymentState"}
  H -->|"PENDING / VALIDATING"| G
  H -->|"FAILED"| I["Đọc errors, sửa và tạo deployment mới"]
  H -->|"PUBLISHING"| G
  H -->|"PUBLISHED"| J["Xác minh artifact trên Maven Central"]
```

Điều kiện trước upload nên được bảo vệ bằng branch/tag policy, required checks, quyền chạy workflow, môi trường production có approval và secret chỉ cấp cho job release. Khi bundle đã được gửi bằng `AUTOMATIC`, Portal sẽ tự publish nếu validation đạt; vì vậy không đặt bước phê duyệt thủ công sau upload với kỳ vọng nó sẽ chặn được publication.

## 9. Phân biệt API trực tiếp với Maven Publishing Plugin

Portal Publisher API phù hợp khi nhóm muốn xây dựng client hoặc tích hợp quy trình upload riêng. Tài liệu Sonatype lưu ý nếu mục tiêu chỉ là publish component của dự án lên Maven Central, publisher có thể thích dùng Maven client/plugin hơn.

Với `central-publishing-maven-plugin`, tùy chọn `autoPublish` ánh xạ tới lựa chọn vận hành tương tự:

| Maven plugin | Hành vi gần tương ứng |
| --- | --- |
| `autoPublish=false` (mặc định) | `USER_MANAGED` |
| `autoPublish=true` | `AUTOMATIC` |

Ví dụ:

```xml
<plugin>
  <groupId>org.sonatype.central</groupId>
  <artifactId>central-publishing-maven-plugin</artifactId>
  <version>0.12.0</version>
  <extensions>true</extensions>
  <configuration>
    <publishingServerId>central</publishingServerId>
    <autoPublish>false</autoPublish>
    <waitUntil>validated</waitUntil>
  </configuration>
</plugin>
```

Với cấu hình trên, `mvn deploy` upload bundle, đợi validation và để người phát hành hoàn tất publish. Nếu đổi `autoPublish` thành `true`, plugin yêu cầu Portal tự publish sau validation. Để Maven build đợi đến khi publication hoàn tất, cấu hình `waitUntil=published`; tùy chọn này cần automatic publishing.

Không nhầm `waitUntil` với `publishingType`: `waitUntil=validated` chỉ nói client chờ tới trạng thái nào rồi kết thúc; nó không biến deployment thành USER_MANAGED nếu `autoPublish=true`. Tương tự, `waitUntil=uploaded` chỉ xác nhận bundle đã upload, không xác nhận validation thành công.

## 10. Xử lý FAILED, hủy deployment và retry

Khi deployment ở `FAILED`, đọc trường `errors` trong response status và validation details trên Portal. Lỗi có thể đến từ:

- Thiếu POM metadata, source/Javadoc JAR, checksum hoặc chữ ký.
- Maven Repository Layout hoặc tên tệp/classifier sai.
- GAV không thuộc namespace publisher được quyền phát hành.
- Version đã được publish trước đó hoặc artifact bị trùng.
- POM/metadata không đáp ứng yêu cầu của Central.

Sửa nguồn build, tạo bundle mới và gửi deployment mới. Không sửa thủ công sidecar mà bỏ qua bước tái tạo/chữ ký trên payload cuối cùng.

### Drop deployment

API cho phép `DELETE /api/v1/publisher/deployment/{deploymentId}` khi deployment đang ở `VALIDATED` hoặc `FAILED`. Đây là thao tác xóa deployment khỏi lịch sử Portal, thường dùng khi bundle không còn ý định phát hành.

```bash
curl --fail-with-body --request DELETE \
  --header "Authorization: Bearer $CENTRAL_TOKEN" \
  "https://central.sonatype.com/api/v1/publisher/deployment/$DEPLOYMENT_ID"
```

Không drop một deployment `FAILED` nếu đang cần nhờ Central Support điều tra; dữ liệu bundle có thể hữu ích cho việc hỗ trợ. Không dùng DELETE để xử lý một component đã `PUBLISHED`.

### Retry sau timeout

Nếu client mất kết nối sau khi upload, chưa chắc Portal đã từ chối request. Trước khi gửi lại:

1. Kiểm tra response/log xem đã nhận deployment ID chưa.
2. Mở Deployments trong Portal hoặc dùng API liệt kê deployments để tìm deployment vừa tạo theo tên và thời điểm.
3. Nếu tìm thấy, dùng deployment ID đó để truy vấn status.
4. Chỉ gửi lại khi đã xác định request trước không tạo deployment.

Tài liệu Publisher API không mô tả idempotency key cho upload. Vì vậy, không giả định gửi lại cùng bundle sẽ tự động được khử trùng lặp. Lưu `deploymentId` ngay sau HTTP 201 và gắn nó với release run để tránh upload lặp do retry mù.

## 11. Thử nghiệm bundle đã VALIDATED trước khi publish

Portal có endpoint tải file từ deployment đã validation. Nhờ đó, nhóm có thể cấu hình Maven hoặc Gradle dùng bundle staging như một repository để chạy consumer smoke test trước khi publish.

Hai endpoint được tài liệu cung cấp:

- `/api/v1/publisher/deployment/{deploymentId}/download/{relativePath}`: lấy file từ một deployment cụ thể.
- `/api/v1/publisher/deployments/download/{relativePath}`: lấy file từ một deployment đã validated có chứa đường dẫn tương ứng.

Quy trình này hữu ích với `USER_MANAGED`: CI upload và validation, consumer test tải dependency từ deployment staging, rồi release manager mới quyết định publish. Với `AUTOMATIC`, nếu muốn test consumer trước publication, hãy chạy test trên bundle cục bộ hoặc staging trước bước upload; khi đã upload AUTOMATIC và validation đạt, Portal có thể publish ngay.

## 12. Các lỗi thường gặp

| Hiện tượng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Upload thành công nhưng chưa thấy artifact trên Central | HTTP 201 chỉ trả deployment ID, chưa có nghĩa đã publish | Poll deployment status tới `PUBLISHED` |
| `VALIDATED` nhưng component chưa công khai | Deployment dùng `USER_MANAGED` và đang chờ publish | Duyệt trong Portal hoặc gọi publish endpoint |
| `AUTOMATIC` vẫn báo `FAILED` | Bundle không qua validation | Đọc `errors`, sửa bundle và tạo deployment mới |
| Dùng `AUTOMATIC` nhưng mong người duyệt sau upload | Chọn sai điểm kiểm soát | Dùng USER_MANAGED hoặc đặt approval gate trước upload |
| `USER_MANAGED` bị publish ngay | CI gọi publish API ngay sau validation hoặc người khác bấm Publish | Kiểm tra workflow, quyền Portal và deployment audit/history |
| Poll status mãi không thấy `PUBLISHED` | Deployment đang `VALIDATING`/`PUBLISHING`, hoặc lỗi ở Portal | Poll có khoảng nghỉ hợp lý, kiểm tra Portal và `errors` |
| Lệnh publish API bị từ chối | Deployment chưa ở `VALIDATED`, sai ID hoặc tài khoản không có quyền | Kiểm tra status, deployment ID và quyền publisher |
| CI báo upload thành công sau đó job kết thúc quá sớm | Job chỉ chờ `uploaded` hoặc không poll trạng thái | Chờ `validated` hoặc `published` tùy chế độ |
| Upload retry tạo nhiều deployment | Retry mù sau timeout mà không kiểm tra lịch sử | Tìm deployment hiện có theo name/time trước khi upload lại |
| Bundle được publish nhầm version | Không đối chiếu GAV với tag/commit trước upload | Thêm kiểm tra POM và release tag trong CI gate |
| Muốn thay JAR sau khi `PUBLISHED` | Hiểu nhầm Central cho phép sửa release | Publish version mới; artifact đã công bố là bất biến |

## 13. Bài tập tình huống có đáp án

**Tình huống A.** Một request upload không truyền `publishingType`. Portal validation thành công và deployment ở `VALIDATED`. Hệ thống đang dùng chế độ nào?

**Đáp án:** `USER_MANAGED`, vì đây là giá trị mặc định của Publisher API. Deployment chờ người phát hành xác nhận publish trong Portal hoặc qua publish API.

**Tình huống B.** CI upload với `publishingType=AUTOMATIC` và nhận HTTP 201 cùng deployment ID. Release manager có thể coi version đã xuất hiện trên Maven Central chưa?

**Đáp án:** Chưa. HTTP 201 chỉ xác nhận bundle đã được tiếp nhận và tạo deployment. Cần theo dõi `deploymentState` đến `PUBLISHED` mới xác nhận publish hoàn tất.

**Tình huống C.** Deployment `USER_MANAGED` đạt `VALIDATED`. CI gọi `POST /api/v1/publisher/deployment/{id}` ngay lập tức mà không có approval gate. Có còn ý nghĩa phê duyệt thủ công không?

**Đáp án:** Không. Chế độ USER_MANAGED tạo điểm chờ publish riêng, nhưng nếu CI tự gọi endpoint publish không qua phê duyệt thì pipeline đã bỏ qua mục tiêu kiểm soát. Đặt job publish sau approval gate hoặc để release manager thao tác trong Portal.

**Tình huống D.** Bundle gửi `AUTOMATIC` bị `FAILED` do thiếu Javadoc JAR. Portal có tự thử publish lại khi nhóm bổ sung file vào workspace không?

**Đáp án:** Không. Deployment đã gửi là một bundle cụ thể; thay đổi workspace không sửa bundle đã upload. Cần build lại, tạo bundle đầy đủ, upload deployment mới và theo dõi trạng thái mới.

**Tình huống E.** Một job mất kết nối ngay sau khi gửi upload request nên không nhận được deployment ID. Có nên chạy lại upload ngay không?

**Đáp án:** Chưa. Trước hết kiểm tra Deployments trong Portal hoặc API liệt kê deployments để xem request trước có tạo deployment hay không. Nếu tìm được, tiếp tục theo dõi deployment ID đó; tránh tạo deployment trùng do retry mù.

**Tình huống F.** Team muốn test một consumer Maven với bundle đã validation nhưng chưa phát hành. Chế độ nào thuận tiện hơn?

**Đáp án:** `USER_MANAGED`. Khi deployment đạt `VALIDATED`, team có thể dùng endpoint tải artifact từ deployment staging để chạy smoke test. Chỉ publish sau khi consumer test và bước phê duyệt hoàn tất.

## 14. Tài liệu tham khảo chính thức

- [Sonatype — Publish Portal API](https://central.sonatype.org/publish/publish-portal-api/): xác thực, upload bundle, `publishingType`, deployment ID, trạng thái, publish/drop và endpoint kiểm thử.
- [Sonatype — Maven Publishing Plugin](https://central.sonatype.org/publish/publish-portal-maven/): `autoPublish`, `waitUntil`, mặc định và luồng tự động publish.
- [Sonatype — Uploading a Bundle](https://central.sonatype.org/publish/publish-portal-upload/): cấu trúc bundle và Maven Repository Layout.
- [Central Publisher API OpenAPI](https://central.sonatype.com/api-doc): danh sách endpoint và mô hình request/response.
- [Sonatype — Immutability of Published Components](https://central.sonatype.org/publish/requirements/immutability/): chính sách không sửa/xóa artifact sau khi publish.

Khi chọn `USER_MANAGED`, giữ quyết định công bố ở một bước riêng sau validation. Khi chọn `AUTOMATIC`, đặt toàn bộ kiểm soát release trước upload và theo dõi deployment tới `PUBLISHED`. Cả hai đều cần bundle hợp lệ, credential được bảo vệ và một bản ghi deployment ID để truy vết.

