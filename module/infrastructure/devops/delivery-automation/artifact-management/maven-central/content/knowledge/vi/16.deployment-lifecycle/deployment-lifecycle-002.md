# Hiểu các trạng thái PENDING, VALIDATING và VALIDATED

## 1. Deployment state thể hiện điều gì?

Khi gửi một deployment bundle lên Central Publisher Portal, hệ thống tạo một **deployment** có mã định danh riêng (*deployment ID*) và xử lý bundle qua các bước kiểm tra. Trạng thái deployment cho biết Portal đang ở bước nào đối với bundle đó.

Ba trạng thái cần hiểu rõ:

- **PENDING:** bundle đã được upload và đang chờ validation service xử lý.
- **VALIDATING:** validation service đang kiểm tra bundle.
- **VALIDATED:** bundle đã vượt qua validation. Với chế độ phát hành do người dùng quản lý, deployment đang chờ người dùng quyết định Publish trên Portal.

Đây là trạng thái của **deployment**, không phải trạng thái build Maven/Gradle. Một bundle có thể chứa nhiều component; Portal theo dõi tiến trình của lần upload đó bằng một deployment ID.

Điểm dễ nhầm là **upload thành công không có nghĩa validation đã chạy xong**, và **VALIDATED không có nghĩa artifact đã công khai trên Maven Central**. Sau VALIDATED vẫn có bước publish, trừ trường hợp deployment được cấu hình tự động phát hành sau khi validation đạt.

~~~mermaid
flowchart TD
    A["Upload deployment bundle"] --> B["PENDING<br/>Đã nhận, chờ validation"]
    B --> C["VALIDATING<br/>Đang kiểm tra bundle"]
    C --> D{"Validation result"}
    D -->|Đạt, USER_MANAGED| E["VALIDATED<br/>Chờ người dùng Publish"]
    D -->|Đạt, AUTOMATIC| F["PUBLISHING<br/>Tự động đồng bộ"]
    D -->|Không đạt| X["FAILED<br/>Có errors"]
    E -->|Publish thủ công| F
    E -->|Drop| Z["Deployment bị loại bỏ"]
    F --> G["PUBLISHED<br/>Có trên Maven Central"]
~~~

Trạng thái được trả về bởi trường `deploymentState` trong Portal Publisher API. Tài liệu chính thức định nghĩa `PENDING`, `VALIDATING`, `VALIDATED`, `PUBLISHING`, `PUBLISHED` và `FAILED`. Xem [Publish Portal API — Verify Status of the Deployment](https://central.sonatype.org/publish/publish-portal-api/).

## 2. Ý nghĩa cụ thể của từng trạng thái

| Trạng thái | Ý nghĩa | Có thể kết luận gì? | Hành động phù hợp |
| --- | --- | --- | --- |
| `PENDING` | Bundle đã upload và đang chờ validation service xử lý | Portal đã tạo deployment; việc kiểm tra nội dung chưa được xác nhận hoàn tất | Lưu deployment ID và chờ; theo dõi lại trạng thái |
| `VALIDATING` | Validation service đang xử lý bundle | Hệ thống đang kiểm tra các yêu cầu của Central | Chờ validation; xem kết quả sau khi trạng thái thay đổi |
| `VALIDATED` | Bundle đã qua validation | Các kiểm tra tự động của Portal đã đạt; chưa đồng nghĩa component đã public trong chế độ manual | Review deployment; Publish nếu dùng `USER_MANAGED` |
| `PUBLISHING` | Deployment đã được yêu cầu phát hành và đang được đồng bộ lên Maven Central | Validation đã qua và quá trình publish đang diễn ra | Chờ kết quả cuối; không upload lại cùng release |
| `PUBLISHED` | Deployment đã được tải lên Maven Central thành công | Portal xác nhận publish hoàn tất | Kiểm tra repository URL và thử consumer |
| `FAILED` | Deployment gặp lỗi; API trả thêm thông tin trong trường `errors` | Upload, validation hoặc publish đã không hoàn tất bình thường | Đọc lỗi, sửa bundle và tạo deployment mới; giữ deployment nếu cần gửi support |

### 2.1. PENDING: đã nhận deployment, chưa có kết quả validation

`PENDING` là trạng thái chờ xử lý. Sau khi upload thành công, Portal trả về deployment ID. Validation service có thể chưa bắt đầu xử lý bundle ngay tại thời điểm client nhận ID.

Ví dụ, API upload trả HTTP `201 Created` và nội dung response là một UUID. Điều này cho biết Portal đã tạo deployment; nó không chứng minh POM, checksum, chữ ký hay Maven Repository Layout đã được kiểm tra thành công.

Khi thấy `PENDING`:

- Lưu deployment ID, deployment name, GAV và thời điểm upload.
- Chờ một khoảng ngắn rồi kiểm tra lại.
- Không upload lặp cùng bundle chỉ vì trạng thái chưa đổi ngay.
- Nếu trạng thái kéo dài bất thường, kiểm tra Central Status và log upload trước khi liên hệ support.

### 2.2. VALIDATING: validation service đang kiểm tra

Khi chuyển sang `VALIDATING`, Portal đang xử lý bundle để xác nhận các component đáp ứng yêu cầu phát hành.

Các kiểm tra có thể phát hiện vấn đề như:

- Maven Repository Layout sai hoặc thiếu file theo tọa độ GAV.
- POM thiếu metadata bắt buộc hoặc khai báo tọa độ không phù hợp.
- Thiếu sources/Javadoc JAR khi loại component yêu cầu.
- Thiếu checksum bắt buộc hoặc checksum không khớp nội dung.
- Thiếu chữ ký `.asc` hoặc chữ ký không hợp lệ.
- Namespace/groupId không nằm trong phạm vi publisher được phép.

Đây là những ví dụ về nhóm yêu cầu cần đạt; chi tiết lỗi cụ thể được thể hiện trong Validation Results hoặc trường `errors` của API khi deployment thất bại.

Trong thời gian `VALIDATING`, không nên sửa file trên máy rồi giả định Portal đang kiểm tra file mới. Portal đang xử lý bundle đã upload. Nếu phát hiện lỗi, sửa nguồn/bundle ở local và tạo một deployment khác sau khi validation kết thúc.

### 2.3. VALIDATED: đã qua validation, chưa chắc đã public

`VALIDATED` có nghĩa bundle đã vượt qua các kiểm tra của Portal. Đây là mốc tốt để review trước khi phát hành, nhưng cần xem loại publishing đã chọn.

- Với `USER_MANAGED` (mặc định), deployment chờ người có quyền bấm **Publish** trên Portal hoặc gọi API publish.
- Với `AUTOMATIC`, tài liệu upload API cho biết deployment sẽ tự tiếp tục publish sau khi validation đạt. Vì thế, `VALIDATED` có thể chỉ xuất hiện ngắn hoặc không phải trạng thái mà người vận hành cần chờ để bấm nút.

Trước khi publish thủ công, hãy kiểm tra deployment name, GAV, danh sách component và quyết định release. Nếu cần kiểm thử thêm, có thể dùng chức năng manual testing của deployment đã validated trước khi phát hành công khai.

## 3. Luồng trạng thái đầy đủ sau khi upload

Thông thường, một deployment được xử lý theo luồng:

~~~text
PENDING
   |
   v
VALIDATING
   |----------------------|
   |                      |
   v                      v
VALIDATED                FAILED
   |
   | USER_MANAGED: người dùng Publish
   | AUTOMATIC: Portal tự tiếp tục publish
   v
PUBLISHING
   |
   v
PUBLISHED
~~~

Không phải mọi client đều quan sát được mọi trạng thái trung gian. Ví dụ, nếu validation nhanh hoặc polling thưa, lần đọc đầu có thể thấy `VALIDATING`, lần tiếp theo đã là `VALIDATED`. Với `AUTOMATIC`, Portal có thể chuyển tiếp nhanh từ validation đạt sang `PUBLISHING`.

Do đó, không nên viết logic CI giả định rằng mỗi trạng thái sẽ luôn xuất hiện đúng một lần hoặc tồn tại trong một khoảng thời gian cố định. Hãy xử lý giá trị `deploymentState` hiện tại và các trạng thái kết thúc.

## 4. Tạo deployment và nhận deployment ID

### 4.1. Upload bundle qua Publisher API

Publisher API nhận deployment bundle tại endpoint:

~~~text
POST https://central.sonatype.com/api/v1/publisher/upload
~~~

Request dùng `multipart/form-data`, với một phần tên `bundle` chứa archive. API hỗ trợ tham số tùy chọn `name` để đặt tên deployment và `publishingType` để chọn cách phát hành:

| `publishingType` | Ý nghĩa |
| --- | --- |
| `USER_MANAGED` | Mặc định; sau validation cần người dùng publish thủ công trên Portal |
| `AUTOMATIC` | Nếu validation đạt, Portal tự tiếp tục publish lên Maven Central |

Ví dụ Bash minh họa. Biến `CENTRAL_AUTH_B64` cần được cấp từ secret store, chứa giá trị Base64 của `username:password` của Portal user token:

~~~bash
curl --fail-with-body --silent --show-error \
  --request POST \
  --header "Authorization: Bearer $CENTRAL_AUTH_B64" \
  --form "bundle=@central-bundle.zip" \
  "https://central.sonatype.com/api/v1/publisher/upload?name=slugify-core-1.2.0&publishingType=USER_MANAGED"
~~~

Không in token hoặc giá trị Base64 ra log. API khuyến nghị dùng scheme `Bearer` trong header `Authorization`; không đưa user token vào URL hay commit vào script.

### 4.2. Đọc response và lưu ID

Khi upload được chấp nhận, API trả HTTP `201` và deployment ID, ví dụ:

~~~text
28570f16-da32-4c14-bd2e-c1acc0782365
~~~

UUID ở trên chỉ là ví dụ minh họa. Trong quy trình thật, phải lưu đúng ID nhận được từ response. ID này cần cho việc truy vấn trạng thái, publish hoặc drop deployment.

Nên ghi nhận cùng ID:

- Deployment name và publishing type.
- GAV hoặc danh sách PURL/component trong bundle.
- Commit/tag đã tạo artifact.
- Thời điểm upload và người/pipeline khởi tạo.
- Link tới log build và release record.

Nếu chỉ lưu dòng `BUILD SUCCESS` mà bỏ deployment ID, việc truy vết trạng thái sau đó sẽ khó hơn.

## 5. Theo dõi deployment bằng Portal Publisher API

### 5.1. Endpoint kiểm tra trạng thái

Sau khi có deployment ID, gửi request `POST` tới:

~~~text
https://central.sonatype.com/api/v1/publisher/status?id=<deploymentId>
~~~

Ví dụ:

~~~bash
curl --fail-with-body --silent --show-error \
  --request POST \
  --header "Authorization: Bearer $CENTRAL_AUTH_B64" \
  "https://central.sonatype.com/api/v1/publisher/status?id=$DEPLOYMENT_ID"
~~~

Lưu ý endpoint trạng thái dùng **POST**, không phải GET. API yêu cầu user token trong header `Authorization`.

### 5.2. Đọc JSON response

Một response minh họa:

~~~json
{
  "deploymentId": "28570f16-da32-4c14-bd2e-c1acc0782365",
  "deploymentName": "slugify-core-1.2.0",
  "deploymentState": "VALIDATED",
  "purls": [
    "pkg:maven/com.example.libs/slugify-core@1.2.0"
  ]
}
~~~

Các trường thường cần quan tâm:

| Trường | Ý nghĩa |
| --- | --- |
| `deploymentId` | Mã định danh duy nhất của deployment |
| `deploymentName` | Tên dễ đọc đã gán cho lần upload |
| `deploymentState` | Trạng thái hiện tại |
| `purls` | Package URL của các component trong deployment |
| `errors` | Thông tin lỗi bổ sung khi deployment thất bại |

Ví dụ dùng `jq` để chỉ lấy trạng thái:

~~~bash
curl --fail-with-body --silent --show-error \
  --request POST \
  --header "Authorization: Bearer $CENTRAL_AUTH_B64" \
  "https://central.sonatype.com/api/v1/publisher/status?id=$DEPLOYMENT_ID" \
  | jq -r '.deploymentState'
~~~

Nếu trạng thái là `FAILED`, hãy đọc toàn bộ response thay vì chỉ lấy `deploymentState`, vì thông tin trong `errors` giúp xác định nguyên nhân cần sửa.

### 5.3. Polling có kiểm soát

Một client có thể kiểm tra trạng thái định kỳ, nhưng không nên gọi API liên tục trong vòng lặp không có thời gian chờ.

Một cách vận hành hợp lý:

1. Gọi status sau khi nhận deployment ID.
2. Nếu là `PENDING` hoặc `VALIDATING`, chờ một khoảng ngắn trước lần kiểm tra tiếp theo.
3. Dùng khoảng chờ tăng dần nếu validation kéo dài.
4. Dừng polling khi gặp `VALIDATED`, `FAILED` hoặc trạng thái publish cuối.
5. Lưu response và timestamp để phục vụ audit.

Không giả định validation luôn hoàn tất trong một số giây cố định. Hướng dẫn Portal nói validation thường mất vài phút; thời gian thực tế có thể thay đổi theo kích thước bundle và tình trạng dịch vụ.

## 6. Theo dõi bằng giao diện Central Publisher Portal

Nếu upload bằng Maven/Gradle hoặc API, bạn vẫn có thể theo dõi cùng deployment trên Portal UI.

1. Đăng nhập [Central Publisher Portal](https://central.sonatype.com/).
2. Mở **Publishing Settings → Deployments** hoặc khu vực Deployments.
3. Tìm deployment theo tên, ID hoặc thời điểm upload.
4. Bấm **Refresh** để lấy trạng thái mới nhất.
5. Quan sát trạng thái và mở **Validation Results** nếu deployment thất bại.
6. Khi deployment là `VALIDATED` và không có lỗi, review rồi bấm **Publish** nếu dùng `USER_MANAGED`.

`Refresh` chỉ cập nhật thông tin đang hiển thị; nó không khởi động lại validation và cũng không publish deployment. Nếu trang vẫn hiển thị trạng thái cũ, kiểm tra lại deployment ID hoặc truy vấn Publisher API để đối chiếu.

## 7. Điều gì xảy ra sau VALIDATED?

### 7.1. USER_MANAGED: chờ quyết định phát hành

Đây là chế độ mặc định. Khi trạng thái là `VALIDATED`, người phát hành có thể:

- Review GAV, deployment name và danh sách component.
- Dùng deployment đã validated để kiểm thử thủ công.
- Bấm **Publish** trên Portal khi đã sẵn sàng.
- Drop deployment nếu không muốn phát hành.

Publisher API cũng hỗ trợ thao tác publish bằng:

~~~text
POST https://central.sonatype.com/api/v1/publisher/deployment/<deploymentId>
~~~

Khi request được chấp nhận, deployment chuyển sang `PUBLISHING` rồi tiến tới `PUBLISHED`. Response thành công có thể là HTTP `204 No Content`; điều đó chỉ xác nhận yêu cầu publish được tiếp nhận, cần tiếp tục theo dõi trạng thái.

### 7.2. AUTOMATIC: Portal tự tiếp tục sau validation

Khi upload với `publishingType=AUTOMATIC`, Portal tự tiếp tục quá trình publish nếu validation đạt. Pipeline không cần đợi người dùng bấm nút Publish thủ công.

Dù vậy, client vẫn phải theo dõi deployment ID đến trạng thái cuối. Không dừng pipeline ngay khi upload trả HTTP `201`, vì validation hoặc publish vẫn có thể thất bại sau đó.

### 7.3. FAILED: xem lỗi và tạo deployment mới

Khi `FAILED`, API có thể trả thêm trường `errors`. Cần đọc nội dung lỗi, xác định component và file liên quan, rồi sửa ở nguồn build.

Ví dụ nhóm nguyên nhân:

| Nhóm lỗi | Ví dụ | Hướng xử lý |
| --- | --- | --- |
| Layout | GAV path sai hoặc archive thiếu thư mục version | Sửa Maven Repository Layout |
| Metadata | POM thiếu trường bắt buộc hoặc version không hợp lệ | Sửa POM và build lại |
| Artifact | Thiếu JAR, sources hoặc Javadoc | Cấu hình task/plugin tạo artifact cần thiết |
| Checksum | Thiếu `.md5`/`.sha1` hoặc hash không khớp | Tạo lại checksum từ bytes cuối |
| Signature | Thiếu `.asc` hoặc chữ ký không xác minh được | Ký lại từng file nội dung và verify |
| Namespace | groupId ngoài namespace được cấp quyền | Kiểm tra namespace và publisher permission |

Không chỉnh trực tiếp file đã upload và không giả định deployment FAILED có thể được thay nội dung. Sửa bundle tại local, tạo archive mới và upload để nhận deployment ID mới.

Nếu cần gửi yêu cầu hỗ trợ cho deployment FAILED, giữ deployment lại. Tài liệu Sonatype lưu ý không nên Drop deployment thất bại khi đang yêu cầu support vì các file liên quan có thể hữu ích cho việc điều tra.

## 8. Kiểm thử deployment đã VALIDATED trước khi publish

Một deployment đã validated có thể được dùng như repository tạm để thử dependency trước khi công bố rộng rãi. Đây là cách kiểm tra consumer từ CI hoặc máy phát triển trong khi artifact vẫn chưa được publish công khai.

API có hai dạng endpoint tải file:

~~~text
https://central.sonatype.com/api/v1/publisher/deployment/<deploymentId>/download/<relativePath>
https://central.sonatype.com/api/v1/publisher/deployments/download/<relativePath>
~~~

- Endpoint có `<deploymentId>` lấy file từ một deployment cụ thể.
- Endpoint không có ID lấy file từ một deployment validated có chứa relative path tương ứng.

Maven hoặc Gradle có thể khai báo repository này cùng HTTP header authentication theo tài liệu [Manually Testing a Deployment Bundle](https://central.sonatype.org/publish/publish-portal-api/). Dùng Portal user token từ secret store; không đưa credential vào project file được commit.

Thực hiện smoke test:

1. Tạo project consumer riêng.
2. Khai báo GAV của component trong deployment validated.
3. Resolve dependency qua repository kiểm thử của Portal.
4. Compile và chạy một đoạn mã sử dụng API public.
5. Kiểm tra dependency bắc cầu và resource runtime.
6. Chỉ publish sau khi consumer test đạt và người có thẩm quyền chấp thuận.

Kiểm thử deployment validated không làm thay đổi trạng thái thành `PUBLISHED`; nó chỉ cung cấp cơ hội thử artifact trước khi phát hành công khai.

## 9. Các nhầm lẫn thường gặp

| Nhầm lẫn | Thực tế |
| --- | --- |
| HTTP `201` khi upload nghĩa là artifact đã public | HTTP `201` cho biết deployment đã được tạo và trả deployment ID; validation/publish vẫn còn |
| `PENDING` nghĩa là validation đã bắt đầu | `PENDING` nghĩa là đang chờ validation service xử lý |
| `VALIDATING` nghĩa là bundle chắc chắn sẽ đạt | Validation đang diễn ra; kết quả có thể là `VALIDATED` hoặc `FAILED` |
| `VALIDATED` nghĩa là component đã có trên Maven Central | `VALIDATED` chỉ xác nhận validation đạt; với `USER_MANAGED` còn phải Publish |
| Bấm Refresh sẽ chạy lại validation | Refresh chỉ tải trạng thái mới nhất |
| `AUTOMATIC` vẫn phải bấm Publish | `AUTOMATIC` tự tiếp tục publish sau validation đạt |
| `PUBLISHED` đồng nghĩa kết quả Search xuất hiện ngay | Repository sync và chỉ mục tìm kiếm có thể có độ trễ khác nhau |
| Upload lại sẽ sửa deployment cũ | Mỗi lần upload tạo deployment mới; sửa bundle rồi upload lại sẽ có ID mới |
| `FAILED` nên Drop ngay để dọn lịch sử | Nếu cần Central Support điều tra, giữ deployment FAILED để bảo toàn bằng chứng |

## 10. Checklist theo dõi deployment

### Sau upload

- [ ] Ghi nhận HTTP response và deployment ID.
- [ ] Lưu deployment name, publishing type và GAV/PURL.
- [ ] Không coi upload response là kết quả validation.
- [ ] Đưa token vào secret store và không in vào log.

### Khi PENDING hoặc VALIDATING

- [ ] Kiểm tra đúng deployment ID.
- [ ] Chờ và poll có kiểm soát; không upload trùng chỉ vì đang chờ.
- [ ] Dùng Portal Refresh hoặc Publisher API để đối chiếu.
- [ ] Nếu kéo dài bất thường, kiểm tra Central Status và log.

### Khi VALIDATED

- [ ] Xác nhận GAV, component và deployment name.
- [ ] Xem lại validation result.
- [ ] Xác định deployment dùng `USER_MANAGED` hay `AUTOMATIC`.
- [ ] Với `USER_MANAGED`, hoàn tất review/consumer test rồi mới Publish.
- [ ] Với `AUTOMATIC`, tiếp tục theo dõi đến PUBLISHING/PUBLISHED.

### Khi FAILED hoặc PUBLISHED

- [ ] FAILED: đọc `errors`, sửa bundle và tạo deployment mới.
- [ ] Giữ deployment FAILED nếu cần gửi support.
- [ ] PUBLISHED: kiểm tra POM/JAR qua repository path.
- [ ] Chạy consumer smoke test từ Maven/Gradle.
- [ ] Lưu deployment ID, trạng thái cuối và release evidence.

## 11. Bài tập thực hành

1. Upload một bundle thử nghiệm bằng Publisher API và lưu deployment ID trả về.
2. Gọi status endpoint ngay sau upload. Ghi nhận `deploymentState` và giải thích vì sao HTTP `201` chưa chứng minh validation đạt.
3. Poll status đến khi deployment chuyển sang `VALIDATED` hoặc `FAILED`. Ghi lại timestamp cho từng lần quan sát.
4. So sánh `PENDING` và `VALIDATING`: trạng thái nào đang chờ xử lý, trạng thái nào đang được validation service xử lý?
5. Upload một deployment với `USER_MANAGED`, quan sát `VALIDATED`, sau đó publish thủ công và theo dõi `PUBLISHING` đến `PUBLISHED`.
6. Đọc tài liệu `publishingType=AUTOMATIC` và giải thích cách luồng publish khác `USER_MANAGED`.
7. Tạo một deployment candidate có lỗi validation trong môi trường thử nghiệm. Đọc trường `errors`, sửa bundle và upload thành deployment mới.
8. Dùng endpoint manual testing để resolve một component đã validated từ project Maven hoặc Gradle trước khi publish.

## 12. Câu hỏi tự đánh giá

1. `PENDING` khác `VALIDATING` ở điểm nào?
2. Vì sao `VALIDATED` chưa đồng nghĩa với `PUBLISHED`?
3. Sau HTTP `201` từ upload endpoint, cần lưu thông tin gì để tiếp tục theo dõi?
4. Publisher API dùng method nào và endpoint nào để kiểm tra deployment status?
5. `USER_MANAGED` và `AUTOMATIC` khác nhau ra sao sau khi validation đạt?
6. Khi deployment ở `FAILED`, trường nào chứa thông tin lỗi bổ sung?
7. Vì sao không nên upload lại cùng bundle khi deployment còn `VALIDATING`?
8. Có thể kiểm thử dependency từ deployment đã validated trước khi publish bằng cách nào?
9. Nếu Portal UI hiển thị trạng thái cũ, cần kiểm tra gì để phân biệt lỗi hiển thị và trạng thái thật?
10. Sau khi `PUBLISHED`, những kiểm tra consumer nào vẫn cần thực hiện?

## Tài liệu tham khảo

- Sonatype — [Publish Portal API](https://central.sonatype.org/publish/publish-portal-api/): định nghĩa deployment states, upload, truy vấn status, publish/drop và manual testing.
- Sonatype — [Central Publisher Portal Guide](https://central.sonatype.org/publish/publish-portal-guide/): validation, Refresh, Validation Results và thao tác Publish.
- Sonatype — [Publishing by Uploading a Bundle](https://central.sonatype.org/publish/publish-portal-upload/): chuẩn bị bundle và theo dõi deployment qua giao diện.
- Sonatype — [Maven Publishing Plugin](https://central.sonatype.org/publish/publish-portal-maven/): tự động hóa upload, autoPublish và waitUntil.
- Sonatype — [Central Repository Publishing Requirements](https://central.sonatype.org/publish/requirements/): yêu cầu artifact, POM, checksum và chữ ký.
- Sonatype — [What Happened to My Deployments?](https://central.sonatype.org/faq/what-happened-to-my-deployments/): deployment cũ được dọn khỏi giao diện sau 90 ngày.
- Sonatype — [Support](https://central.sonatype.org/pages/support/): trạng thái dịch vụ và kênh hỗ trợ publishing.

