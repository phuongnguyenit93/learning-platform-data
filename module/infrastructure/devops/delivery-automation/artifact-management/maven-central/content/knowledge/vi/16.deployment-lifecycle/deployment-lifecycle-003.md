# Hiểu các trạng thái PUBLISHING, PUBLISHED và FAILED

Khi Central Publisher Portal nhận một bundle Maven, việc upload chưa đồng nghĩa artifact đã được phát hành. Portal tiếp tục kiểm tra bundle, chờ quyết định publish nếu dùng chế độ thủ công, rồi phân phối các tệp lên Maven Central. Trong chuỗi đó, ba trạng thái **PUBLISHING**, **PUBLISHED** và **FAILED** cho biết deployment đang được phân phối, đã hoàn tất hay gặp lỗi.

Hiểu đúng ba trạng thái này giúp nhóm phát hành điều khiển pipeline CI/CD chính xác: không báo release hoàn tất khi Portal còn đang xử lý, không upload lặp khi client timeout, và có đủ thông tin để điều tra deployment thất bại. Bài học thuộc chương **Vòng đời triển khai** của module **DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL**, tập trung vào cách đọc trạng thái, truy vấn deployment, xử lý lỗi và ghi nhận bằng chứng phát hành.

## 1. Deployment đi qua những giai đoạn nào?

Central Publisher Portal quản lý mỗi lần upload bằng một deployment ID. ID này được trả về khi upload bundle thành công và dùng để truy vấn trạng thái, publish hoặc drop deployment.

Các trạng thái được Publisher API trả về trong trường deploymentState:

| Trạng thái | Ý nghĩa | Hành động thường làm |
| --- | --- | --- |
| **PENDING** | Bundle đã được upload và đang chờ validation service xử lý. | Lưu deployment ID và chờ trạng thái tiếp theo. |
| **VALIDATING** | Validation service đang kiểm tra bundle. | Theo dõi kết quả; chưa publish. |
| **VALIDATED** | Bundle đã vượt qua validation và chờ người dùng publish thủ công nếu dùng USER_MANAGED. | Review deployment và publish nếu được phê duyệt. |
| **PUBLISHING** | Deployment đã được publish theo chế độ thủ công hoặc tự động và đang được upload/phân phối lên Maven Central. | Tiếp tục theo dõi; chưa đánh dấu release hoàn tất. |
| **PUBLISHED** | Deployment đã được upload thành công lên Maven Central. | Ghi nhận release hoàn tất và kiểm tra artifact công khai. |
| **FAILED** | Deployment gặp lỗi; Portal cung cấp thông tin bổ sung trong trường errors. | Đọc lỗi, giữ deployment ID, xử lý nguyên nhân và quyết định bước tiếp theo. |

Luồng tổng quát:

~~~mermaid
stateDiagram-v2
    [*] --> PENDING: Bundle accepted
    PENDING --> VALIDATING: Validation starts
    VALIDATING --> VALIDATED: Validation passed
    VALIDATING --> FAILED: Validation error
    VALIDATED --> PUBLISHING: Manual Publish or auto-publish
    PUBLISHING --> PUBLISHED: Distribution completed
    PUBLISHING --> FAILED: Publishing error
    FAILED --> [*]
    PUBLISHED --> [*]
~~~

Không phải mọi trạng thái đều xuất hiện trong log client theo cùng thời điểm. Một deployment có thể chuyển trạng thái nhanh, và một lần truy vấn chỉ trả về trạng thái hiện tại tại thời điểm Portal xử lý request.

**PUBLISHING không phải PUBLISHED.** Trạng thái đầu cho biết Portal đã bắt đầu phát hành và còn đang phân phối. Chỉ trạng thái sau mới xác nhận deployment đã được đưa lên Maven Central thành công.

## 2. PUBLISHING: Portal đang phân phối release

Deployment đi vào **PUBLISHING** sau khi được chấp thuận publish. Điều này có thể xảy ra theo hai cách:

- **USER_MANAGED:** người có quyền mở Central Publisher Portal và chọn Publish sau khi deployment đạt VALIDATED.
- **AUTOMATIC:** Portal tự bắt đầu publish sau khi validation thành công.

Với Publisher API, một deployment USER_MANAGED ở trạng thái VALIDATED có thể được publish bằng request POST tới endpoint deployment:

~~~text
POST https://central.sonatype.com/api/v1/publisher/deployment/<deploymentId>
Authorization: Bearer <encoded-user-token>
~~~

Request này khởi động hành động publish. Phản hồi HTTP thành công chỉ xác nhận yêu cầu đã được chấp nhận; client vẫn cần truy vấn trạng thái để biết Portal đã phân phối xong hay chưa.

Khi deployment đang PUBLISHING:

- Không gửi lại cùng bundle chỉ vì trạng thái chưa đổi.
- Không tạo một version mới chỉ để xử lý độ trễ ngắn của bước phân phối.
- Lưu deployment ID, thời điểm bắt đầu PUBLISHING và log liên quan.
- Tiếp tục kiểm tra trạng thái theo chu kỳ có giới hạn.
- Nếu trạng thái kéo dài bất thường, xem trang status của Central và thông tin hỗ trợ trước khi thực hiện hành động khác.

PUBLISHING có thể kéo dài hơn validation vì Portal đang đưa các tệp lên hệ thống repository. Không nên đặt kỳ vọng rằng mọi release đều hoàn tất trong một số giây cố định; thời gian phụ thuộc số lượng/kích thước tệp và tình trạng dịch vụ.

## 3. PUBLISHED: deployment đã được phát hành

**PUBLISHED** là trạng thái Portal xác nhận deployment đã được upload thành công lên Maven Central. Đây là trạng thái hoàn tất của quá trình publication trên Portal.

Khi nhận PUBLISHED, pipeline có thể:

1. Ghi release record với GAV, deployment ID, thời điểm và người/automation đã publish.
2. Lưu checksum và kết quả kiểm tra chữ ký của các tệp phát hành.
3. Lấy URL artifact từ PURL hoặc Maven Repository Layout.
4. Kiểm tra POM/JAR bằng HTTP GET từ repository công khai.
5. Chạy consumer smoke test từ một môi trường độc lập.
6. Đánh dấu release là Published nếu các kiểm tra hậu phát hành theo chính sách đều đạt.

Ví dụ GAV:

~~~text
com.acme.platform:retry-client:1.6.0
~~~

URL POM và JAR theo Maven Repository Layout:

~~~text
https://repo.maven.apache.org/maven2/com/acme/platform/retry-client/1.6.0/retry-client-1.6.0.pom
https://repo.maven.apache.org/maven2/com/acme/platform/retry-client/1.6.0/retry-client-1.6.0.jar
~~~

Các URL trên là ví dụ theo GAV giả định. Khi kiểm tra release thật, hãy dùng đúng groupId, artifactId và version trong deployment.

### PUBLISHED và khả năng tìm kiếm là hai việc khác nhau

Trạng thái PUBLISHED xác nhận Portal đã phân phối deployment lên Maven Central. Tuy nhiên, kết quả tìm kiếm trên giao diện hoặc chỉ mục Central Search có thể cập nhật trễ hơn khả năng tải artifact trực tiếp. Vì vậy:

- Ưu tiên kiểm tra URL POM/JAR trực tiếp trong repository.
- Có thể retry GET với backoff nếu tệp chưa phản hồi ngay sau khi Portal báo PUBLISHED.
- Không upload lại cùng release chỉ vì kết quả tìm kiếm chưa xuất hiện.
- Nếu sau khoảng thời gian hợp lý artifact vẫn không tải được hoặc URL trả về nội dung không đúng, lưu deployment ID, URL và thời điểm rồi liên hệ Central Support.

Một consumer độc lập có thể xác nhận Maven/Gradle resolve đúng GAV, dependency bắc cầu và API runtime. PUBLISHED xác nhận publication ở Portal; consumer test xác nhận một kịch bản tiêu thụ cụ thể hoạt động.

## 4. FAILED: deployment gặp lỗi

**FAILED** có nghĩa Portal không hoàn tất được deployment. Trường errors trong response status cung cấp ngữ cảnh bổ sung về lỗi. Cần đọc chi tiết lỗi thay vì chỉ ghi nhận một trạng thái FAILED chung.

Lỗi có thể phát sinh ở các giai đoạn khác nhau:

| Giai đoạn | Ví dụ vấn đề | Hướng điều tra |
| --- | --- | --- |
| Upload | Bundle không đọc được, archive sai định dạng hoặc request bị gián đoạn. | Kiểm tra file archive, kích thước, content type và phản hồi upload. |
| Validation | Thiếu POM, checksum/chữ ký, sai cấu trúc Maven layout hoặc metadata không đạt yêu cầu. | Đọc Validation Results, sửa bundle và kiểm tra lại trước khi gửi deployment mới. |
| Publishing | Portal gặp lỗi khi phân phối sau khi đã chấp thuận publish. | Giữ deployment ID, đọc errors và kiểm tra trạng thái dịch vụ; cân nhắc liên hệ Central Support. |
| Authentication/authorization | Token không hợp lệ hoặc account không có quyền namespace. | Kiểm tra user token, namespace Verified và publisher permission. |
| Artifact consistency | Các tệp trong bundle không cùng version hoặc POM tham chiếu thành phần không có. | So khớp GAV, file list, dependency và checksum. |

Không nên suy đoán nguyên nhân chỉ từ HTTP status của request upload. HTTP 201 có thể cho biết Portal đã tạo deployment, còn trạng thái FAILED xuất hiện sau đó khi validation hoặc publishing xử lý bundle. Tương tự, lỗi mạng ở client không nhất thiết có nghĩa Portal đã không nhận bundle.

### Giữ bằng chứng trước khi dọn deployment

Nếu cần nhờ Sonatype hỗ trợ một deployment FAILED, **không drop deployment trước khi gửi yêu cầu hỗ trợ**. Tài liệu Publisher API lưu ý các tệp liên quan có thể hữu ích cho quá trình điều tra.

Giữ lại:

- Deployment ID và deployment name.
- GAV/component PURLs nếu response có cung cấp.
- Trạng thái cuối và nội dung trường errors.
- Thời điểm upload, validation hoặc publish.
- Build log, commit, phiên bản plugin và Maven/Gradle.
- Bundle ZIP đã gửi cùng checksum của bundle.
- Kết quả kiểm tra POM, chữ ký và checksum trước upload.

Không đưa user token, Authorization header, GPG private key hoặc passphrase vào log hỗ trợ.

## 5. Truy vấn trạng thái bằng Publisher API

Sau khi upload bundle thành công, API trả về deployment ID. Dùng ID đó để truy vấn status bằng HTTP POST:

~~~text
POST https://central.sonatype.com/api/v1/publisher/status?id=<deploymentId>
Authorization: Bearer <encoded-user-token>
~~~

Ví dụ Bash với token được cấp từ secret store:

~~~bash
set +x

curl --silent --show-error --fail \
  --request POST \
  --header "Authorization: Bearer $CENTRAL_AUTH" \
  "https://central.sonatype.com/api/v1/publisher/status?id=$CENTRAL_DEPLOYMENT_ID"
~~~

Biến CENTRAL_AUTH chứa giá trị Bearer đã tạo theo hướng dẫn Portal từ cặp token username/password; không in giá trị này ra log. CENTRAL_DEPLOYMENT_ID là ID trả về ở bước upload, không phải GAV.

Response minh họa khi deployment đã hoàn tất:

~~~json
{
  "deploymentId": "28570f16-da32-4c14-bd2e-c1acc0782365",
  "deploymentName": "retry-client-1.6.0",
  "deploymentState": "PUBLISHED",
  "purls": [
    "pkg:maven/com.acme.platform/retry-client@1.6.0"
  ]
}
~~~

Khi FAILED, response có trường errors chứa thông tin bổ sung. Cấu trúc chi tiết phụ thuộc lỗi; hãy giữ nguyên response để điều tra thay vì chỉ trích một thông báo ngắn.

Nếu API trả lỗi xác thực hoặc lỗi HTTP, phân biệt lỗi gọi API với trạng thái deployment. Một request status thất bại không làm deployment tự chuyển sang FAILED; cần thử lại có giới hạn hoặc xem Portal UI.

## 6. Publish thủ công và drop deployment

Đối với deployment có publishingType USER_MANAGED, Portal chờ người dùng publish sau khi state đạt VALIDATED. Có thể thực hiện qua Portal UI hoặc Publisher API.

Publish bằng API:

~~~bash
set +x

curl --silent --show-error --fail \
  --request POST \
  --header "Authorization: Bearer $CENTRAL_AUTH" \
  "https://central.sonatype.com/api/v1/publisher/deployment/$CENTRAL_DEPLOYMENT_ID"
~~~

Request publish chuyển deployment từ VALIDATED sang PUBLISHING. Sau đó truy vấn status đến PUBLISHED hoặc FAILED.

Một deployment ở VALIDATED hoặc FAILED có thể được drop bằng HTTP DELETE:

~~~bash
curl --silent --show-error --fail \
  --request DELETE \
  --header "Authorization: Bearer $CENTRAL_AUTH" \
  "https://central.sonatype.com/api/v1/publisher/deployment/$CENTRAL_DEPLOYMENT_ID"
~~~

Drop là thao tác loại deployment khỏi quy trình Portal; nó không phải thao tác sửa artifact đã publish. Chỉ drop deployment không còn ý định phát hành hoặc deployment FAILED sau khi đã lưu bằng chứng cần thiết. Nếu cần hỗ trợ điều tra FAILED, giữ deployment và liên hệ Central Support trước.

Không dùng DELETE cho deployment đang PUBLISHING hoặc đã PUBLISHED. Không nhầm drop một deployment chưa phát hành với xóa version đã công bố trên Maven Central. Release đã publish tuân theo chính sách bất biến của Central.

## 7. Xử lý timeout và tránh gửi trùng deployment

Client có thể timeout trong lúc Portal đang xử lý. Ví dụ Maven job dừng chờ sau 30 phút nhưng Portal vẫn đang PUBLISHING. Timeout của client chỉ nói rằng client chưa nhận được kết quả trong giới hạn thời gian; nó không chứng minh deployment đã FAILED hoặc chưa được upload.

Quy trình xử lý:

1. Nếu upload response đã trả deployment ID, lưu ID đó ngay.
2. Khi job timeout, gọi status API bằng deployment ID cũ.
3. Nếu state là PENDING, VALIDATING hoặc PUBLISHING, tiếp tục poll theo chính sách.
4. Nếu state là VALIDATED, kiểm tra publishingType và thực hiện manual approval nếu cần.
5. Nếu state là PUBLISHED, hoàn tất release record và chạy consumer verification.
6. Nếu state là FAILED, đọc errors và phân loại nguyên nhân.
7. Chỉ upload bundle mới sau khi xác định deployment trước đó không còn có thể hoàn tất và đã xử lý nguyên nhân.

Không viết retry logic gửi lại upload liên tục mỗi khi client không nhận response. Một lần upload đã được Portal tiếp nhận có thể tạo deployment trong khi client bị ngắt kết nối trước khi nhận ID. Khi không có ID, kiểm tra trang Deployments theo tên/thời gian hoặc liên hệ hỗ trợ trước khi thử lại. Retry quá dày có thể tạo nhiều deployment trùng và làm tăng nguy cơ bị hệ thống phát hiện lạm dụng.

### Ví dụ logic quyết định trong CI

~~~text
if upload returns deploymentId:
    persist deploymentId
    poll status

    if state == PUBLISHED:
        mark publication complete
        verify public artifact
    else if state == FAILED:
        mark release failed
        preserve errors and deployment evidence
    else if state == VALIDATED and publishingType == USER_MANAGED:
        request approval
        publish deployment
        continue polling
    else:
        keep job pending or hand off to status monitor
else:
    inspect upload result and Portal deployments
    do not blindly submit the same bundle again
~~~

Với pipeline bất đồng bộ, có thể tách job upload/validation khỏi job theo dõi/publish. Điều kiện bắt buộc là deployment ID phải được lưu ở một nơi bền vững để các job sau tiếp tục cùng một deployment, không tạo bản mới.

## 8. Dùng webhook để nhận thông báo trạng thái

Central Publisher Portal có thể gửi webhook khi deployment thay đổi trạng thái. Payload webhook có thể bao gồm:

- deploymentId.
- deploymentName.
- timestamp.
- status.
- packageUrls.
- centralPaths.

Các trạng thái webhook được tài liệu mô tả gồm VALIDATED, PUBLISHING, PUBLISHED và FAILED. Webhook giúp kích hoạt bước tiếp theo hoặc thông báo tới hệ thống CI/chatops.

Tuy nhiên, webhook có các giới hạn cần lưu ý:

- Thông báo VALIDATED không được gửi khi autoPublish đang bật trong central-publishing-maven-plugin.
- Thông báo PUBLISHED có thể bị gửi trùng hoặc không xuất hiện trong một số điều kiện publishing.
- Endpoint nhận webhook có thể tạm thời không khả dụng; client phải xử lý retry/idempotency ở phía nhận.

Vì vậy, webhook nên là tín hiệu để kích hoạt công việc, không phải nguồn duy nhất xác nhận trạng thái cuối. Dùng Publisher API status endpoint để đối chiếu khi cần; xử lý event trùng bằng deployment ID và trạng thái đã ghi nhận.

Nếu webhook báo PUBLISHING, tiếp tục chờ. Nếu báo FAILED, lưu payload và truy vấn status để lấy chi tiết errors. Nếu không nhận webhook, không kết luận deployment thất bại; truy vấn trạng thái trực tiếp bằng deployment ID.

## 9. Tổ chức pipeline theo trạng thái

Một pipeline nên biểu diễn trạng thái Portal rõ ràng thay vì chỉ có một bước “Deploy” chung.

~~~mermaid
flowchart TD
    A[Build, test, sign và tạo bundle] --> B[Upload bundle]
    B --> C{Có deployment ID?}
    C -- Không --> D[Điều tra upload response và Portal]
    C -- Có --> E[Lưu deployment ID]
    E --> F[Poll status]
    F --> G{deploymentState}
    G -- PENDING / VALIDATING --> F
    G -- VALIDATED --> H{USER_MANAGED?}
    H -- Có --> I[Approval và Publish]
    I --> F
    H -- Không --> F
    G -- PUBLISHING --> F
    G -- PUBLISHED --> J[GET POM/JAR và consumer test]
    J --> K[Mark release complete]
    G -- FAILED --> L[Preserve errors và evidence]
    L --> M[Điều tra, sửa và tạo deployment mới khi phù hợp]
~~~

Có thể đặt tên stage theo mốc thật:

| Stage CI | Điều kiện thành công |
| --- | --- |
| Build | Maven/Gradle build và test đạt. |
| Bundle upload | Portal tiếp nhận bundle và trả deployment ID. |
| Validation | deploymentState là VALIDATED hoặc đã qua validation trên đường automatic. |
| Publish | deploymentState là PUBLISHED. |
| Consumer verification | POM/JAR tải được và consumer test đạt. |

Nếu pipeline kết thúc sau validation trong chế độ manual, trạng thái tổng thể nên là “Validated – awaiting approval”, không phải “Published”. Nếu job đã chuyển sang PUBLISHING nhưng hết timeout, ghi “Publication pending/unknown”, không đánh dấu FAILED khi chưa có lỗi từ Portal.

## 10. Bài thực hành: điều tra ba deployment

Một nhóm Acme có ba deployment trong Portal:

| Deployment | Trạng thái hiện tại | Dữ kiện |
| --- | --- | --- |
| A — retry-client 1.6.0 | PUBLISHING | Đã được người duyệt publish; Maven job timeout sau 30 phút. |
| B — report-client 2.2.0 | PUBLISHED | Portal trả PUBLISHED nhưng Central Search chưa hiển thị kết quả. |
| C — metrics-agent 4.0.0 | FAILED | Trường errors báo thiếu file POM trong bundle. |

**Câu hỏi:**

1. Có nên upload lại A ngay không?
2. B đã được Portal xác nhận điều gì và cần kiểm tra tiếp ra sao?
3. C cần giữ hay drop deployment trước khi điều tra?
4. Có thể dùng một trạng thái duy nhất “BUILD SUCCESS” cho cả ba tình huống không?
5. Nếu deployment C cần được sửa và gửi lại, nên làm thế nào?

**Hướng giải:**

1. Không. Timeout không chứng minh deployment thất bại. Dùng deployment ID của A truy vấn status và tiếp tục theo dõi PUBLISHING đến PUBLISHED hoặc FAILED.
2. PUBLISHED xác nhận Portal đã upload deployment thành công lên Maven Central. Kiểm tra URL POM/JAR trực tiếp và chạy consumer test; Search index có thể cập nhật trễ.
3. Giữ deployment C trong lúc điều tra, đặc biệt nếu cần gửi yêu cầu hỗ trợ. Publisher API cho phép drop FAILED, nhưng không nên drop trước khi đã lưu bằng chứng và xác định có cần Sonatype hỗ trợ không.
4. Không. A đang phân phối, B đã publish nhưng cần hậu kiểm, C đã thất bại. CI phải phản ánh từng trạng thái riêng.
5. Sửa quy trình tạo bundle để có POM đúng Maven Repository Layout, kiểm tra lại archive và tạo deployment mới. Giữ GAV/version theo chính sách nếu lần trước chưa được publish; nếu có bất kỳ nghi ngờ nào về trạng thái phát hành, xác minh với Portal trước khi gửi lại.

## 11. Bằng chứng cần lưu và thời hạn lưu lịch sử

Mỗi lần release nên lưu một bản ghi có thể kiểm tra lại:

| Trường | Ví dụ |
| --- | --- |
| GAV | com.acme.platform:retry-client:1.6.0 |
| Deployment ID | UUID do Portal trả về |
| Deployment name | retry-client-1.6.0 |
| Publishing type | USER_MANAGED hoặc AUTOMATIC |
| Trạng thái cuối | PUBLISHED hoặc FAILED |
| Thời điểm | Upload, validation, publish và lần kiểm tra cuối |
| Artifact paths | POM, JAR, sources, Javadoc và chữ ký |
| Checksum | SHA-256/SHA-512 của bundle và artifact theo chính sách |
| Build provenance | Commit, CI run, JDK, Maven/Gradle và plugin version |
| Validation/errors | Kết quả Portal và thông tin lỗi nếu có |
| Consumer test | URL repository, toolchain và kết quả resolve/test |
| Người chịu trách nhiệm | Publisher/approver hoặc service account được cấp quyền |

Central Portal tự dọn các deployment cũ trên tab Deployments sau một khoảng thời gian (tài liệu FAQ nêu chính sách dọn deployment cũ hơn 90 ngày từ 25-10-2024). Vì vậy, không dùng giao diện Portal làm nơi lưu trữ audit lâu dài duy nhất. Hãy lưu deployment ID, log, checksum và release evidence trong hệ thống quản lý phát hành của tổ chức.

## 12. Checklist xử lý trạng thái

| Trạng thái | Việc cần làm | Điều kiện chuyển tiếp |
| --- | --- | --- |
| PUBLISHING | Poll bằng deployment ID, theo dõi lỗi dịch vụ và giữ bằng chứng. | PUBLISHED hoặc FAILED. |
| PUBLISHED | Lưu release record, kiểm tra URL artifact, consumer test. | Hậu kiểm đạt thì đóng release. |
| FAILED | Đọc errors, lưu bundle/log, phân loại lỗi và quyết định hỗ trợ hoặc sửa. | Deployment mới sau khi sửa; drop deployment cũ chỉ khi không cần giữ cho điều tra. |
| Timeout phía client | Truy vấn lại deployment hiện có; không upload lặp. | Tiếp tục theo trạng thái Portal. |
| Không có webhook | Gọi status API trực tiếp. | Ghi trạng thái xác thực từ API. |
| Search chưa có kết quả | Kiểm tra URL repository trực tiếp và chờ index cập nhật. | Consumer resolve thành công. |

Một quy trình phát hành đáng tin cậy cần tách bạch **PUBLISHING** là đang phân phối, **PUBLISHED** là Portal đã hoàn tất phát hành, và **FAILED** là deployment gặp lỗi cần điều tra. Dùng deployment ID để theo dõi, lưu errors và bằng chứng, xử lý timeout như trạng thái chưa có kết luận, rồi kiểm tra artifact trực tiếp từ Maven Central sẽ giúp pipeline phản ánh đúng kết quả và tránh gửi trùng release.

## Tài liệu chính thức

- [Sonatype – Publisher API](https://central.sonatype.org/publish/publish-portal-api/) — định nghĩa deploymentState, truy vấn status, publish và drop deployment.
- [Sonatype – Central Publisher Portal Guide](https://central.sonatype.org/publish-ea/publish-ea-guide/) — validation, publish thủ công, webhook và các lưu ý về thông báo trạng thái.
- [Sonatype – What Happened to My Deployments?](https://central.sonatype.org/faq/what-happened-to-my-deployments/) — chính sách dọn deployment lịch sử và cách yêu cầu hỗ trợ audit.
- [Sonatype – Support](https://central.sonatype.org/pages/support/) — hỗ trợ publisher khi validation, publishing hoặc khả năng phân phối artifact gặp vấn đề.
