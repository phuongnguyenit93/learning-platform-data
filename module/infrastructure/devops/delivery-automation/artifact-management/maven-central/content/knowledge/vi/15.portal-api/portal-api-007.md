# Yêu cầu công khai deployment đã hợp lệ hoặc hủy deployment chưa công khai

Central Publisher Portal cung cấp Publisher API để tự động hóa việc quản lý deployment sau khi một bundle được tải lên. Với deployment ở chế độ quản lý thủ công, publisher có thể yêu cầu Portal **công khai (publish) deployment đã vượt qua validation** hoặc **hủy (drop) deployment chưa được công khai**. Hai thao tác có tác động khác nhau và chỉ hợp lệ ở một số trạng thái nhất định.

Trong chương **Portal và API** của module **DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL**, bài học này tập trung vào hai thao tác **POST /api/v1/publisher/deployment/{deploymentId}** và **DELETE /api/v1/publisher/deployment/{deploymentId}**. Người học sẽ hiểu vòng đời deployment, điều kiện trạng thái, xác thực user token, kiểm tra trạng thái trước khi gọi API, đọc phản hồi và xây dựng quy trình an toàn trong CI/CD. Mục tiêu là kiểm soát việc đưa một bản phát hành hợp lệ lên Maven Central và xử lý deployment chưa công khai khi không còn ý định phát hành.

## 1. Publish và drop là hai quyết định khác nhau

Trong Central Publisher Portal, một deployment đại diện cho một lần upload bundle. Sau khi upload, Portal xử lý validation để kiểm tra bundle có đáp ứng yêu cầu Maven Central hay không. Với publishing type **USER_MANAGED**, khi validation thành công, deployment chuyển sang **VALIDATED** và chờ publisher quyết định có công khai hay không.

- **Publish** yêu cầu Portal bắt đầu đưa deployment đã VALIDATED lên Maven Central. Sau khi hoàn tất, trạng thái là PUBLISHED và component trở nên khả dụng trên Central.
- **Drop** loại bỏ deployment chưa được công khai khỏi danh sách deployment đang quản lý. API cho phép drop khi deployment ở trạng thái VALIDATED hoặc FAILED.
- **Không thể dùng drop để thu hồi một release đã PUBLISHED.** Artifact đã phát hành lên Maven Central tuân theo chính sách bất biến; API này không phải endpoint xóa hoặc sửa component công khai.

Đừng gọi publish chỉ vì upload trả về thành công. HTTP 201 ở bước upload chỉ cho biết Portal đã nhận bundle và tạo deployment ID; cần theo dõi validation trước khi quyết định publish.

## 2. Các endpoint cần biết

Publisher API có base URL:

~~~text
https://central.sonatype.com/api/v1/publisher
~~~

Các endpoint liên quan trực tiếp đến vòng đời:

| Hành động | HTTP method và path | Mục đích |
| --- | --- | --- |
| Upload bundle | POST /upload | Gửi bundle và nhận deployment ID |
| Đọc trạng thái | POST /status?id={deploymentId} | Lấy trạng thái validation/publishing của deployment |
| Publish | POST /deployment/{deploymentId} | Yêu cầu publish deployment đã VALIDATED |
| Drop | DELETE /deployment/{deploymentId} | Hủy deployment ở trạng thái VALIDATED hoặc FAILED |
| Liệt kê deployment | GET /deployments | Tra cứu deployment theo bộ lọc API hỗ trợ |

Base URL đầy đủ của endpoint publish:

~~~text
POST https://central.sonatype.com/api/v1/publisher/deployment/{deploymentId}
~~~

Base URL đầy đủ của endpoint drop:

~~~text
DELETE https://central.sonatype.com/api/v1/publisher/deployment/{deploymentId}
~~~

**deploymentId** là UUID được trả về khi upload bundle. Mỗi lần upload tạo một deployment riêng; hãy lưu ID gắn với release, GAV, tên bundle và commit tương ứng. Không dùng GAV hoặc tên file thay cho deployment ID.

## 3. Xác thực bằng Central Portal user token

Các request cần có HTTP header Authorization. Sonatype cấp user token từ Central Publisher Portal. Token có hai phần username và password; API yêu cầu Base64 của hai giá trị ghép bằng dấu hai chấm:

~~~text
base64(username:password)
~~~

Header theo dạng chuẩn:

~~~http
Authorization: Bearer <base64-encoded-username-and-password>
~~~

Ví dụ chuỗi minh họa:

~~~text
username: example_username
password: example_password
Base64: ZXhhbXBsZV91c2VybmFtZTpleGFtcGxlX3Bhc3N3b3Jk
Authorization: Bearer ZXhhbXBsZV91c2VybmFtZTpleGFtcGxlX3Bhc3N3b3Jk
~~~

Các giá trị trên chỉ minh họa định dạng, không phải credential có thể sử dụng. Base64 là encoding, không phải mã hóa; người có chuỗi này có thể khôi phục username/password. Không ghi header vào log, shell history, file bundle, POM hay output của CI. Không bật HTTP wire logging hoặc curl verbose khi request chứa thông tin xác thực.

Sonatype cũng ghi nhận header UserToken không chuẩn, nhưng khuyến nghị dùng dạng Bearer; không nên xây tích hợp mới phụ thuộc vào header không chuẩn có thể bị loại bỏ trong tương lai. Xem [Portal Publisher API](https://central.sonatype.org/publish/publish-portal-api/) và [Generate a Portal Token](https://central.sonatype.org/publish/generate-portal-token/).

## 4. Hiểu vòng đời deployment trước khi gọi API

Khi upload bundle với publishingType=USER_MANAGED (mặc định), deployment đi qua các trạng thái sau:

~~~mermaid
stateDiagram-v2
    [*] --> PENDING: Upload accepted
    PENDING --> VALIDATING: Validation starts
    VALIDATING --> VALIDATED: All checks pass
    VALIDATING --> FAILED: Validation error
    VALIDATED --> PUBLISHING: POST publish
    PUBLISHING --> PUBLISHED: Sync completed
    VALIDATED --> [*]: DELETE drop
    FAILED --> [*]: DELETE drop
~~~

| Trạng thái | Ý nghĩa | Có thể publish bằng API? | Có thể drop bằng API? |
| --- | --- | --- | --- |
| PENDING | Bundle đã upload, chờ validation | Chưa | Không |
| VALIDATING | Portal đang kiểm tra bundle | Chưa | Không |
| VALIDATED | Validation thành công, chờ quyết định publish | Có | Có |
| PUBLISHING | Portal đang đồng bộ component lên Central | Không gọi lại như một bước mới | Không |
| PUBLISHED | Component đã được công khai thành công | Không cần | Không |
| FAILED | Deployment gặp lỗi; response có thể chứa trường errors | Không | Có, nếu không cần giữ deployment để hỗ trợ điều tra |

Các trạng thái là dữ liệu do Portal trả về. Không tự suy ra VALIDATED từ HTTP status của request upload hoặc từ việc file đã xuất hiện trong danh sách deployment.

**Quy tắc quyết định:** chỉ gọi publish khi trạng thái là VALIDATED; chỉ gọi drop khi trạng thái là VALIDATED hoặc FAILED. Nếu đang PENDING hoặc VALIDATING, tiếp tục kiểm tra trạng thái. Nếu đang PUBLISHING, chờ kết quả. Nếu PUBLISHED, quy trình đã hoàn tất.

## 5. Đọc trạng thái deployment

Sau khi upload, API trả về một deploymentId. Dùng ID đó để đọc trạng thái bằng POST /status với query parameter id:

~~~http
POST /api/v1/publisher/status?id=28570f16-da32-4c14-bd2e-c1acc0782365
Authorization: Bearer <base64-token>
~~~

Phản hồi minh họa:

~~~json
{
  "deploymentId": "28570f16-da32-4c14-bd2e-c1acc0782365",
  "deploymentName": "central-bundle.zip",
  "deploymentState": "VALIDATED",
  "purls": [
    "pkg:maven/com.example/vector-core@1.2.0"
  ]
}
~~~

Các trường quan trọng:

- **deploymentId:** định danh deployment; dùng giá trị này trong publish/drop.
- **deploymentName:** tên hiển thị khi upload, hữu ích để nhận diện lần phát hành.
- **deploymentState:** trạng thái hiện tại trong vòng đời.
- **purls:** package URLs của các component trong deployment.
- **errors:** ngữ cảnh lỗi bổ sung khi deployment FAILED (nếu response có trường này).

Nếu trạng thái là FAILED, hãy đọc toàn bộ lỗi trước khi quyết định drop. Lỗi validation thường chỉ ra component hoặc tệp cần sửa; có thể cần giữ deployment để Sonatype Support điều tra. Nếu trạng thái là VALIDATED, hãy đối chiếu PURL/GAV với release dự kiến trước khi publish.

## 6. Yêu cầu publish deployment đã VALIDATED

Với deployment được upload theo USER_MANAGED, sau khi status trả về VALIDATED, gửi request:

~~~http
POST /api/v1/publisher/deployment/{deploymentId}
Authorization: Bearer <base64-token>
~~~

Ví dụ ID minh họa:

~~~bash
curl --request POST \
  --header "Authorization: Bearer <base64-token>" \
  "https://central.sonatype.com/api/v1/publisher/deployment/28570f16-da32-4c14-bd2e-c1acc0782365"
~~~

Phản hồi thành công theo tài liệu là HTTP 204 No Content. Không có response body là bình thường. Sau đó deployment chuyển sang PUBLISHING, rồi PUBLISHED khi Portal hoàn tất đồng bộ lên Maven Central.

Publish không phải một thao tác sửa metadata. Nếu POM, version, chữ ký hoặc nội dung artifact sai, quay lại bước build và validation; không publish một deployment chỉ vì muốn dọn trạng thái FAILED.

Trước khi gửi request, kiểm tra:

1. deploymentId thuộc đúng lần upload và đúng release.
2. deploymentState hiện tại là VALIDATED.
3. purls chứa đúng tọa độ dự kiến.
4. Validation Results không còn lỗi.
5. Nhánh/tag phát hành đã được phê duyệt theo quy trình release.
6. Đây là quyết định công khai artifact có chủ đích, vì release sau khi publish không thể sửa/xóa như một deployment chưa công khai.

Sau phản hồi 204, đọc status lại cho tới khi thấy PUBLISHED. HTTP 204 cho biết request publish đã được chấp nhận, không nhất thiết có nghĩa tất cả file đã xuất hiện ngay lập tức ở mọi mirror/cache của Central.

## 7. Hủy deployment chưa công khai bằng DROP

Nếu deployment không còn được dự định phát hành, API cho phép hủy deployment bằng DELETE:

~~~http
DELETE /api/v1/publisher/deployment/{deploymentId}
Authorization: Bearer <base64-token>
~~~

Ví dụ:

~~~bash
curl --request DELETE \
  --header "Authorization: Bearer <base64-token>" \
  "https://central.sonatype.com/api/v1/publisher/deployment/28570f16-da32-4c14-bd2e-c1acc0782365"
~~~

Phản hồi thành công theo tài liệu là HTTP 204 No Content. API cho phép thao tác này khi deployment đang ở VALIDATED hoặc FAILED.

Drop phù hợp trong các trường hợp:

- Bundle đã validate nhưng nhóm quyết định không phát hành phiên bản đó.
- Deployment FAILED là một lần thử cũ và không cần giữ để điều tra/hỗ trợ.
- Nhóm đã tạo deployment trùng hoặc nhầm release, xác định đúng ID cần hủy và xác nhận deployment chưa được publish.

**Không drop deployment FAILED nếu đang cần Sonatype Support điều tra.** Tài liệu API nêu rõ các file liên quan deployment có thể hữu ích khi yêu cầu hỗ trợ; drop sẽ làm mất dữ liệu phục vụ quá trình đó. Hãy lưu deployment ID, lỗi và bằng chứng cần thiết, rồi liên hệ Support trước khi dọn.

Drop không phải thao tác rollback release đã công khai. Nếu deployment đã PUBLISHING hoặc PUBLISHED, endpoint DELETE này không phải cách dừng/xóa component. Với artifact đã xuất bản, cần tuân thủ chính sách bất biến của Maven Central và quy trình hỗ trợ chính thức.

## 8. Chọn USER_MANAGED hay AUTOMATIC khi upload

Publishing type được chọn ở bước upload, không phải ở bước publish/drop:

| Publishing type | Hành vi |
| --- | --- |
| USER_MANAGED | Mặc định. Portal validation rồi chờ publisher chủ động publish deployment ở trạng thái VALIDATED |
| AUTOMATIC | Portal tự tiếp tục publish sau khi validation thành công |

Nếu upload với USER_MANAGED, bạn cần bước kiểm tra trạng thái và quyết định publish hoặc drop. Nếu upload với AUTOMATIC, không gửi thêm POST publish như thể deployment vẫn đang chờ quyết định; theo dõi trạng thái để biết kết quả. Khi dùng automatic, nếu deployment thất bại validation, đọc errors và tạo bundle mới sau khi sửa.

Đối với pipeline cần cổng phê duyệt thủ công, USER_MANAGED giúp tách validation khỏi quyết định công khai. Đối với quy trình release đã có kiểm soát phê duyệt trước upload và muốn tự động hóa hoàn toàn, AUTOMATIC có thể phù hợp hơn. Việc chọn mode cần khớp chính sách phát hành và mức độ tin cậy của pipeline.

## 9. Ví dụ luồng API từ upload đến quyết định

Luồng điển hình với USER_MANAGED:

~~~text
1. Build và kiểm tra deployment bundle
2. POST /publisher/upload?publishingType=USER_MANAGED
3. Nhận deploymentId
4. POST /publisher/status?id=<deploymentId>
5. Nếu PENDING/VALIDATING: chờ và kiểm tra lại
6. Nếu VALIDATED:
      - đối chiếu PURL/GAV và phê duyệt release
      - POST /publisher/deployment/<deploymentId> để publish
        hoặc DELETE /publisher/deployment/<deploymentId> để drop
7. Nếu PUBLISHING: chờ và kiểm tra lại
8. Nếu PUBLISHED: ghi nhận hoàn tất
9. Nếu FAILED: đọc errors, giữ deployment nếu cần hỗ trợ
~~~

Ví dụ upload tạo deployment ID:

~~~bash
curl --request POST \
  --form "bundle=@central-bundle.zip;type=application/octet-stream" \
  "https://central.sonatype.com/api/v1/publisher/upload?publishingType=USER_MANAGED&name=vector-core-1.2.0"
~~~

Trong request thật, thêm Authorization header theo mục 3. Endpoint yêu cầu multipart/form-data, một part có tên bundle, nội dung application/octet-stream và filename xác định. Response thành công là HTTP 201; body chứa deployment ID để dùng ở các bước tiếp theo.

### 9.1. Ví dụ gọi an toàn từ Bash/curl

Đoạn sau minh họa cách dùng biến môi trường trong runner Linux/macOS. Secret store cấp CENTRAL_TOKEN_USERNAME và CENTRAL_TOKEN_PASSWORD; không đặt giá trị thật trực tiếp trong script hoặc đối số dòng lệnh:

~~~bash
set +x
CENTRAL_AUTH="$(printf '%s' "${CENTRAL_TOKEN_USERNAME}:${CENTRAL_TOKEN_PASSWORD}" | base64 | tr -d '\r\n')"
export CENTRAL_AUTH
unset CENTRAL_TOKEN_USERNAME CENTRAL_TOKEN_PASSWORD

BASE_URL="https://central.sonatype.com/api/v1/publisher"

DEPLOYMENT_ID="$(
  curl --silent --show-error --fail \
    --config <(printf 'header = "Authorization: Bearer %s"\n' "$CENTRAL_AUTH") \
    --form "bundle=@central-bundle.zip;type=application/octet-stream" \
    "$BASE_URL/upload?publishingType=USER_MANAGED&name=vector-core-1.2.0"
)"

printf 'Deployment created: %s\n' "$DEPLOYMENT_ID"
~~~

Ví dụ dùng Bash process substitution; không chạy với mọi shell. Trong CI, không bật shell tracing (set -x), không in biến CENTRAL_AUTH, không dùng curl verbose, và không upload environment hoặc file tạm làm artifact. Nếu nền tảng không hỗ trợ process substitution, dùng HTTP client trong tiến trình hoặc cơ chế cấu hình header an toàn tương đương.

Đọc trạng thái:

~~~bash
curl --silent --show-error --fail \
  --config <(printf 'header = "Authorization: Bearer %s"\n' "$CENTRAL_AUTH") \
  --request POST \
  "$BASE_URL/status?id=$DEPLOYMENT_ID"
~~~

Khi đã xác nhận trạng thái VALIDATED, yêu cầu publish:

~~~bash
curl --silent --show-error --fail \
  --config <(printf 'header = "Authorization: Bearer %s"\n' "$CENTRAL_AUTH") \
  --request POST \
  "$BASE_URL/deployment/$DEPLOYMENT_ID"
~~~

Hoặc nếu quyết định hủy deployment đủ điều kiện:

~~~bash
curl --silent --show-error --fail \
  --config <(printf 'header = "Authorization: Bearer %s"\n' "$CENTRAL_AUTH") \
  --request DELETE \
  "$BASE_URL/deployment/$DEPLOYMENT_ID"
~~~

Các request publish/drop không cần body. Sau khi nhận HTTP 204, gọi status lại để xác nhận trạng thái cuối. Đoạn script chỉ minh họa giao thức; pipeline thực tế nên kiểm tra UUID, mã HTTP, JSON và trạng thái trước khi thực hiện thao tác thay đổi.

## 10. Tự động hóa quyết định trong CI/CD

Một job release nên tách thành các bước có mục đích rõ ràng:

- Upload bundle và lưu deployment ID như output của job.
- Poll status với khoảng chờ tăng dần hợp lý, tránh gọi liên tục không cần thiết.
- Chỉ chuyển sang publish khi deploymentState == VALIDATED và GAV/PURL khớp release đã phê duyệt.
- Nếu FAILED, giữ deployment và log lỗi để điều tra; chỉ drop khi đã xác định không cần hỗ trợ và có quyết định dọn.
- Nếu PUBLISHING, tiếp tục chờ.
- Nếu PUBLISHED, đánh dấu release hoàn tất và lưu PURL/URL artifact.

Pseudo-code:

~~~text
state = getStatus(deploymentId)

while state in [PENDING, VALIDATING]:
    wait(backoff)
    state = getStatus(deploymentId)

if state == VALIDATED:
    verifyExpectedCoordinates()
    if releaseApprovalGranted:
        publish(deploymentId)
        pollUntil(PUBLISHED or FAILED)
    else:
        dropOnlyAfterExplicitCleanupDecision(deploymentId)

elif state == FAILED:
    preserveForDiagnosis()
    failPipelineWithValidationErrors()

elif state == PUBLISHING:
    pollUntil(PUBLISHED or FAILED)

elif state == PUBLISHED:
    recordReleaseSuccess()
~~~

Không dùng FAILED -> DELETE làm phản xạ mặc định trong pipeline. Nếu lỗi validation cần hỗ trợ, deployment files là bằng chứng điều tra. Tách quyền publish/drop khỏi các job test không tin cậy; chỉ job release đã được bảo vệ mới được cấp token.

## 11. Xử lý timeout, lỗi và thao tác lặp

Một request có thể timeout ở phía client sau khi Portal đã nhận hoặc xử lý thao tác. Khi đó, không nên gửi lặp publish/drop ngay lập tức chỉ vì client không nhận được response.

Quy trình an toàn:

1. Giữ nguyên deployment ID của lần upload.
2. Gọi POST /status?id=... để đọc trạng thái hiện tại.
3. Nếu PUBLISHING hoặc PUBLISHED, không gửi thêm publish.
4. Nếu vẫn VALIDATED, xác minh lại quyết định và chỉ gửi thao tác cần thiết.
5. Nếu FAILED, đọc errors và giữ deployment khi cần điều tra.
6. Nếu API trả lỗi xác thực hoặc quyền, kiểm tra token/account/namespace ở secret store và Portal; không in Authorization header để chẩn đoán.
7. Ghi lại HTTP status, response body đã loại dữ liệu nhạy cảm, deployment ID và thời điểm request.

Không giả định endpoint publish/drop có semantics idempotent chỉ vì cùng một request có thể được gửi nhiều lần. Tài liệu API mô tả điều kiện trạng thái và kết quả HTTP, không đưa ra cam kết chung rằng mọi request lặp đều vô hại. **Đọc trạng thái trước khi retry** là cách tránh quyết định sai khi response đầu tiên bị mất.

Các mã HTTP cần được xử lý theo response thực tế và OpenAPI schema hiện hành. Không coi mọi HTTP 2xx là PUBLISHED: POST publish có thể trả 204 trong khi deployment mới ở PUBLISHING; cần poll status để xác nhận.

## 12. Những giới hạn quan trọng của publish/drop

| Tình huống | Điều cần hiểu |
| --- | --- |
| Deployment VALIDATED | Có thể publish hoặc drop; phải chọn một quyết định |
| Deployment FAILED | Có thể drop, nhưng nên giữ nếu cần Sonatype Support điều tra |
| Deployment PENDING/VALIDATING | Chưa đủ điều kiện cho publish/drop theo API |
| Deployment PUBLISHING | Đã bắt đầu đồng bộ; chờ trạng thái, không coi như deployment chưa công khai |
| Deployment PUBLISHED | Release đã được công khai; DELETE drop không phải cơ chế xóa artifact |
| Bundle sai sau validation | Sửa build và tạo deployment mới; không chỉnh nội dung một deployment đã được upload |
| Upload nhầm version đã phát hành | Tuân theo chính sách bất biến và quy trình hỗ trợ; không thể dùng drop để ghi đè |

Maven Central áp dụng chính sách bất biến cho component đã công bố. Sau khi PUBLISHED, không thể cập nhật hoặc xóa component như một file trong repository nội bộ. Vì vậy, cổng phê duyệt trước publish cần kiểm tra GAV, POM, license, chữ ký, checksum và consumer verification.

## 13. Checklist trước khi publish hoặc drop

**Trước khi gọi publish**

- [ ] Đã lưu đúng deploymentId của lần upload.
- [ ] Status mới nhất là VALIDATED.
- [ ] PURL/GAV khớp release dự kiến.
- [ ] Validation không còn lỗi.
- [ ] Có phê duyệt công khai từ người/quy trình có thẩm quyền.
- [ ] Request dùng POST /deployment/{deploymentId} với Bearer token hợp lệ.
- [ ] Sau HTTP 204, tiếp tục poll tới PUBLISHED.

**Trước khi gọi drop**

- [ ] Đã xác nhận deployment chưa PUBLISHED và không ở PUBLISHING.
- [ ] Status hiện tại là VALIDATED hoặc FAILED.
- [ ] Đã xác nhận đây đúng deployment cần hủy, không nhầm ID.
- [ ] Đã xem lỗi và xác định không cần giữ deployment để Sonatype Support điều tra.
- [ ] Có quyết định dọn deployment theo quy trình nội bộ.
- [ ] Sau HTTP 204, kiểm tra trạng thái/lịch sử theo khả năng Portal.

**Sau khi hoàn tất**

- [ ] Ghi deployment ID, GAV/PURL, thời điểm và trạng thái cuối.
- [ ] Lưu response/log đã loại token và thông tin xác thực.
- [ ] Nếu PUBLISHED, kiểm tra artifact từ Maven Central.
- [ ] Nếu FAILED, giữ bằng chứng và tạo deployment mới sau khi sửa lỗi.
- [ ] Nếu drop, ghi lý do hủy để audit.

## 14. Bài tập thực hành và câu hỏi tự kiểm tra

**Bài tập.** Một nhóm đã upload bundle vector-core-1.2.0.zip với publishingType=USER_MANAGED. API trả deployment ID 28570f16-da32-4c14-bd2e-c1acc0782365. Hãy lập quy trình:

1. Gọi status endpoint và đọc deploymentState, purls, errors.
2. Nếu state là VALIDATING, mô tả cách chờ và poll lại.
3. Nếu state là VALIDATED và PURL đúng com.acme.libs:vector-core:1.2.0, soạn request POST publish.
4. Nếu state là VALIDATED nhưng nhóm quyết định không phát hành, soạn request DELETE drop.
5. Nếu state là FAILED và nhóm cần mở ticket hỗ trợ, giải thích vì sao chưa nên drop.
6. Nếu POST publish timeout nhưng status đã là PUBLISHING, giải thích vì sao không gửi lại POST.
7. Ghi lại kết quả cuối cùng và bằng chứng cần lưu cho audit.

**Câu 1.** Upload trả HTTP 201 có nghĩa component đã được công khai trên Maven Central chưa?

**Đáp án:** Chưa. HTTP 201 cho biết upload đã tạo deployment và trả deployment ID. Cần theo dõi validation; deployment có thể đang PENDING, VALIDATING, VALIDATED hoặc FAILED.

**Câu 2.** Khi nào gọi POST /deployment/{deploymentId}?

**Đáp án:** Khi deployment dùng USER_MANAGED và status hiện tại là VALIDATED. Sau request, trạng thái chuyển sang PUBLISHING, rồi PUBLISHED nếu hoàn tất.

**Câu 3.** Có thể gọi DELETE khi deployment đang VALIDATING không?

**Đáp án:** Không theo điều kiện API được tài liệu hóa. Drop được hỗ trợ ở VALIDATED hoặc FAILED; khi đang PENDING/VALIDATING, tiếp tục theo dõi trạng thái.

**Câu 4.** Tại sao không nên drop deployment FAILED ngay khi pipeline kết thúc?

**Đáp án:** Các file của deployment có thể cần cho Sonatype Support điều tra. Giữ deployment, ID và lỗi cho tới khi xác định không cần hỗ trợ.

**Câu 5.** API trả HTTP 204 sau POST publish. Có thể đánh dấu release PUBLISHED ngay không?

**Đáp án:** Không. 204 cho biết request được chấp nhận, còn deployment có thể đang PUBLISHING. Gọi status endpoint cho tới khi state là PUBLISHED hoặc FAILED.

**Câu 6.** Có thể dùng DELETE drop để xóa version đã xuất bản vì phát hiện POM sai không?

**Đáp án:** Không. Endpoint drop chỉ áp dụng cho deployment chưa công khai ở trạng thái được phép. Component đã PUBLISHED tuân theo chính sách bất biến của Central; cần theo quy trình hỗ trợ và phát hành version sửa phù hợp.

---

## Tài liệu tham khảo chính thức

- [Sonatype — Publishing by Using the Portal Publisher API](https://central.sonatype.org/publish/publish-portal-api/)
- [Sonatype — Central Publisher API OpenAPI/Swagger](https://central.sonatype.com/api-doc)
- [Sonatype — Generating a Portal Token for Publishing](https://central.sonatype.org/publish/generate-portal-token/)
- [Sonatype — Publishing Requirements and Immutability](https://central.sonatype.org/publish/requirements/immutability/)
- [Sonatype — Uploading a Deployment Bundle](https://central.sonatype.org/publish/publish-portal-upload/)

API endpoint, response schema và trạng thái có thể được Sonatype cập nhật. Khi triển khai client thật, hãy đối chiếu OpenAPI hiện hành và tài liệu Portal, kiểm tra status trước các thao tác thay đổi trạng thái và giữ lại deployment ID cho mục đích audit/hỗ trợ.

**Nguyên tắc áp dụng:** Chỉ publish deployment VALIDATED sau khi xác nhận đúng GAV và có phê duyệt release; chỉ drop deployment VALIDATED hoặc FAILED khi đã xác định không cần giữ bằng chứng hỗ trợ. Sau mỗi request, đọc status để xác nhận trạng thái thực tế. PUBLISHED là điểm công khai không thể đảo ngược bằng endpoint drop.

