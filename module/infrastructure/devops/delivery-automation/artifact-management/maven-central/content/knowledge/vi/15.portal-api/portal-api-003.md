# Xác thực API bằng Portal user token theo giao thức được công bố

Portal Publisher API yêu cầu mỗi request được xác thực bằng **Central Portal user token**. Theo giao thức Sonatype công bố, client ghép token username và token password bằng dấu hai chấm, mã hóa chuỗi đó bằng Base64, rồi gửi trong HTTP header:

~~~http
Authorization: Bearer <base64(username:password)>
~~~

Điểm cần nhớ là scheme của header là **Bearer**. Sonatype cũng còn chấp nhận scheme không chuẩn `UserToken`, nhưng khuyến nghị dùng Bearer và cảnh báo hỗ trợ UserToken có thể bị loại bỏ trong phiên bản API tương lai. Không dùng `Basic` cho Portal Publisher API: mặc dù phần dữ liệu bên trong là cặp username/password được Base64, giao thức được công bố yêu cầu header Bearer.

Bài học thuộc chương **Portal và API** trong quy trình phân phối thư viện JVM lên Maven Central. Nội dung tập trung vào cách tạo Portal user token, tạo Authorization header đúng giao thức, gọi các endpoint upload/status/publish/drop, xử lý response và bảo vệ credentials khi tích hợp API vào CI/CD.

Sau bài học, bạn có thể:

- Tạo user token trong Central Publisher Portal và phân biệt token với mật khẩu đăng nhập.
- Tạo giá trị Base64 từ cặp username/password và đặt đúng vào Bearer Authorization header.
- Gửi deployment bundle bằng `multipart/form-data` và lưu deployment ID.
- Truy vấn trạng thái deployment, phân biệt validation với publish.
- Gọi endpoint publish hoặc drop theo trạng thái cho phép.
- Thiết kế client API có xử lý lỗi và quản lý secret an toàn.

## 1. Portal user token và phạm vi xác thực

Portal user token là cặp credentials dành cho công cụ phát hành. Token được tạo từ tài khoản Central Portal và dùng để chứng minh request API được gửi bởi publisher có quyền phù hợp.

Tạo token theo quy trình:

1. Đăng nhập Central Publisher Portal.
2. Mở trang [User Tokens](https://central.sonatype.com/usertoken).
3. Chọn **Generate User Token**.
4. Đặt tên nhận diện token và chọn thời hạn theo chính sách tài khoản.
5. Lưu lại token username và token password ở password manager hoặc secret manager được tổ chức phê duyệt.

Sonatype chỉ hiển thị credentials khi tạo token. Khi đóng hộp thoại, không thể mở lại để xem giá trị cũ; nếu mất token, cần tạo token thay thế. Hãy lưu cả hai phần username và password ngay khi tạo. [Generating a Portal Token for Publishing](https://central.sonatype.org/publish/generate-portal-token/).

| Thông tin | Vai trò | Dùng trong API? |
| --- | --- | --- |
| Central Portal account password | Mật khẩu đăng nhập giao diện web | Không |
| Portal user token username | Một nửa cặp credentials do Portal sinh | Có |
| Portal user token password | Nửa còn lại của cặp credentials do Portal sinh | Có |
| GPG/PGP private key | Ký artifact và các file phát hành | Không dùng trong Authorization header |
| Gradle Plugin Portal API key | Xác thực khi publish plugin lên Gradle Plugin Portal | Không |

User token không phải mật khẩu đăng nhập tài khoản. Không sử dụng password web thay cho token password. Nếu tổ chức có nhiều namespace hoặc nhiều người phát hành, xác nhận tài khoản tạo token có quyền publish các namespace tương ứng.

Token cũng không phải khóa ký artifact. API authentication quyết định client có quyền gửi request lên Portal; chữ ký GPG/PGP giúp consumer kiểm tra nguồn gốc và tính toàn vẹn của file phát hành. Một pipeline có thể cần cả hai, nhưng phải lưu trữ chúng như các secrets độc lập.

## 2. Giao thức Authorization header

Theo tài liệu Portal Publisher API, client thực hiện hai bước:

1. Ghép chính xác token username, dấu hai chấm và token password thành một chuỗi.
2. Mã hóa chuỗi ghép bằng Base64 rồi đặt kết quả sau tiền tố `Bearer ` trong header Authorization.

Công thức:

~~~text
token_bytes = UTF8(token_username + ":" + token_password)
token_value = Base64(token_bytes)
Authorization = "Bearer " + token_value
~~~

Ví dụ giả lập bằng dữ liệu không có giá trị xác thực:

~~~text
username: example_username
password: example_password

chuỗi trước mã hóa:
example_username:example_password

giá trị Base64:
ZXhhbXBsZV91c2VybmFtZTpleGFtcGxlX3Bhc3N3b3Jk

HTTP header:
Authorization: Bearer ZXhhbXBsZV91c2VybmFtZTpleGFtcGxlX3Bhc3N3b3Jk
~~~

Ví dụ này chỉ minh họa cách biến đổi dữ liệu. Không dùng chuỗi mẫu làm token thật.

### Vì sao không dùng Basic?

HTTP Basic thường dùng header `Authorization: Basic ...`. Portal Publisher API công bố scheme `Bearer` cho chuỗi Base64 của token username/password. Do đó:

| Header | Portal Publisher API |
| --- | --- |
| `Authorization: Bearer <base64(username:password)>` | Cách Sonatype khuyến nghị |
| `Authorization: UserToken <base64(username:password)>` | Scheme không chuẩn vẫn được API chấp nhận hiện tại; không nên chọn cho tích hợp mới |
| `Authorization: Basic <base64(username:password)>` | Không phải scheme được tài liệu Portal Publisher API hướng dẫn |

Không nhầm `Bearer` ở đây với OAuth access token hoặc JWT. Nội dung sau `Bearer` là chuỗi Base64 của user token username/password, theo giao thức riêng mà Sonatype công bố.

### Base64 không mã hóa bí mật

Base64 chỉ chuyển dữ liệu sang dạng biểu diễn ký tự; bất kỳ ai có chuỗi Base64 đều có thể giải mã lại username/password. Vì vậy:

- Luôn gọi API qua HTTPS.
- Không ghi Authorization header vào log, trace, shell history hoặc báo cáo lỗi.
- Không đưa token vào URL query string.
- Không commit token hoặc chuỗi Base64 vào source repository.
- Không xem chuỗi Base64 là một lớp mã hóa hoặc biện pháp bảo vệ secret.

Tất cả request cần được gửi tới host Portal chính thức `https://central.sonatype.com`. Không gửi token tới endpoint HTTP không mã hóa hoặc host không được xác minh.

## 3. Tạo Authorization header từ secret môi trường

Trong CI/CD, token username và password nên được cấp từ secret store dưới dạng biến môi trường. Ví dụ Bash:

~~~bash
# CI injects these variables from its secret store.
# Do not echo them or enable shell tracing (set -x).
AUTH_B64="$(printf '%s:%s' "$CENTRAL_TOKEN_USERNAME" "$CENTRAL_TOKEN_PASSWORD" | base64 | tr -d '\r\n')"
CENTRAL_AUTH_HEADER="Bearer $AUTH_B64"
~~~

`printf` không thêm newline vào chuỗi username/password. `tr -d '\r\n'` loại bỏ newline có thể được thêm bởi công cụ Base64 trên một số môi trường. Khi dùng header, giữ nguyên tiền tố `Bearer`:

~~~bash
curl --request POST \
  --header "Authorization: $CENTRAL_AUTH_HEADER" \
  "https://central.sonatype.com/api/v1/publisher/status?id=$DEPLOYMENT_ID"
~~~

Tên biến là ví dụ. Không ghi giá trị thực của chúng trong file pipeline hoặc script được commit. Sau khi hoàn tất request, giải phóng biến trong phạm vi có thể:

~~~bash
unset AUTH_B64 CENTRAL_AUTH_HEADER
~~~

Việc `unset` chỉ loại bỏ biến khỏi shell hiện tại; nó không thay thế việc bảo vệ secret store, log và runner.

### Ví dụ tạo header trên Windows PowerShell

Trên Windows, có thể tạo Base64 bằng .NET mà không cần cài lệnh `base64`:

~~~powershell
if (-not $env:CENTRAL_TOKEN_USERNAME -or -not $env:CENTRAL_TOKEN_PASSWORD) {
    throw "Central Portal token environment variables are missing."
}

$rawToken = "{0}:{1}" -f $env:CENTRAL_TOKEN_USERNAME, $env:CENTRAL_TOKEN_PASSWORD
$tokenBytes = [System.Text.Encoding]::UTF8.GetBytes($rawToken)
$encodedToken = [Convert]::ToBase64String($tokenBytes)
$authorizationHeader = "Bearer $encodedToken"

# Use $authorizationHeader for the HTTPS request.
# Do not Write-Output the value.
Remove-Variable rawToken, tokenBytes, encodedToken
~~~

Biến `$authorizationHeader` vẫn giữ header để dùng cho request tiếp theo. Sau khi request xong, xóa biến này:

~~~powershell
Remove-Variable authorizationHeader
~~~

PowerShell ví dụ dùng giá trị lấy từ environment variables. Hãy để CI hoặc secret manager cấp biến; không gõ token thật trực tiếp vào lệnh được lưu trong shell history.

## 4. Upload deployment bundle

Endpoint upload của Portal Publisher API:

~~~http
POST https://central.sonatype.com/api/v1/publisher/upload
~~~

Request dùng **multipart/form-data**, gồm một part duy nhất:

- Tên part: **bundle**
- Content type của part: **application/octet-stream**
- Filename: tên archive bundle, ví dụ **central-bundle.zip**

Có hai query parameter tùy chọn:

| Parameter | Ý nghĩa |
| --- | --- |
| **name** | Tên dễ đọc của deployment, giúp nhận diện đợt phát hành |
| **publishingType** | Chọn **AUTOMATIC** hoặc **USER_MANAGED**; mặc định là **USER_MANAGED** |

**AUTOMATIC** yêu cầu Portal tự chuyển deployment sang publish sau khi validation thành công. **USER_MANAGED** yêu cầu publisher chủ động publish deployment đã đạt trạng thái **VALIDATED** qua giao diện Portal hoặc API.

Ví dụ cURL trong Bash:

~~~bash
curl --request POST \
  --header "Authorization: $CENTRAL_AUTH_HEADER" \
  --form "bundle=@central-bundle.zip;type=application/octet-stream" \
  "https://central.sonatype.com/api/v1/publisher/upload?name=codec-release-1.4.0&publishingType=USER_MANAGED"
~~~

Không tự đặt header **Content-Type: multipart/form-data** trong lệnh cURL này. Tùy chọn **--form** cần tự tạo multipart boundary và gắn header phù hợp. Part **bundle** phải chứa file archive hợp lệ theo Maven Repository Layout.

### Response upload

Khi upload được chấp nhận, API trả HTTP **201 Created** và response body chứa deployment ID, thường là một UUID:

~~~http
HTTP/2 201
Content-Type: text/plain;charset=UTF-8

28570f16-da32-4c14-bd2e-c1acc0782365
~~~

Đây là ví dụ minh họa deployment ID. Client phải lưu ID được trả về từ request thật để sử dụng ở các bước tiếp theo. Không tự tạo ID và không dùng deployment ID của một lần upload khác.

Lưu tối thiểu các dữ liệu sau trong release record:

- Deployment ID.
- Deployment name.
- GAV hoặc danh sách PURL nếu có.
- Commit/tag hoặc build revision tạo bundle.
- Thời điểm upload và trạng thái publish.

Không lưu Authorization header trong release record.

## 5. Kiểm tra trạng thái deployment

Sau khi upload, dùng deployment ID để truy vấn trạng thái:

~~~http
POST https://central.sonatype.com/api/v1/publisher/status?id=<deploymentId>
Authorization: Bearer <base64(username:password)>
~~~

Ví dụ cURL:

~~~bash
curl --request POST \
  --header "Authorization: $CENTRAL_AUTH_HEADER" \
  "https://central.sonatype.com/api/v1/publisher/status?id=$DEPLOYMENT_ID"
~~~

Response là JSON. Ví dụ:

~~~json
{
  "deploymentId": "28570f16-da32-4c14-bd2e-c1acc0782365",
  "deploymentName": "codec-release-1.4.0",
  "deploymentState": "VALIDATED",
  "purls": [
    "pkg:maven/com.acme.codec/codec-core@1.4.0"
  ]
}
~~~

Các trường chính:

| Trường | Ý nghĩa |
| --- | --- |
| **deploymentId** | ID của deployment đã upload |
| **deploymentName** | Tên deployment |
| **deploymentState** | Trạng thái hiện tại của xử lý |
| **purls** | Package URL nhận diện component trong deployment |
| **errors** | Thông tin lỗi bổ sung khi deployment thất bại |

### Các trạng thái được công bố

| Trạng thái | Ý nghĩa | Hành động phù hợp |
| --- | --- | --- |
| **PENDING** | Đã upload và đang chờ validation xử lý | Tiếp tục kiểm tra trạng thái sau |
| **VALIDATING** | Portal đang kiểm tra bundle | Chờ validation hoàn tất |
| **VALIDATED** | Bundle đạt validation, chờ publisher publish nếu dùng USER_MANAGED | Review và publish |
| **PUBLISHING** | Deployment đã được yêu cầu publish và đang đồng bộ lên Maven Central | Chờ hoàn tất |
| **PUBLISHED** | Các component đã được publish lên Maven Central | Kiểm tra artifact từ consumer |
| **FAILED** | Deployment gặp lỗi; response có trường errors với thông tin bổ sung | Đọc lỗi, sửa bundle và tạo deployment mới |

**VALIDATED không đồng nghĩa PUBLISHED.** Đây là điểm dễ nhầm nhất khi tự động hóa. Nếu upload dùng USER_MANAGED, client cần chờ VALIDATED, sau đó thực hiện thao tác publish. Chỉ khi trạng thái chuyển thành PUBLISHED, deployment mới được công bố thành công lên Maven Central.

API reference mô tả các trạng thái này trong mục Verify Status of the Deployment của [Portal Publisher API](https://central.sonatype.org/publish/publish-portal-api/).

## 6. Publish deployment đã được validation

Với deployment USER_MANAGED đã đạt VALIDATED, gọi:

~~~http
POST https://central.sonatype.com/api/v1/publisher/deployment/<deploymentId>
Authorization: Bearer <base64(username:password)>
~~~

Ví dụ:

~~~bash
curl --request POST \
  --header "Authorization: $CENTRAL_AUTH_HEADER" \
  "https://central.sonatype.com/api/v1/publisher/deployment/$DEPLOYMENT_ID"
~~~

API có thể trả HTTP **204 No Content** khi yêu cầu publish được chấp nhận. Sau đó, tiếp tục truy vấn endpoint status cho đến khi deploymentState là PUBLISHED hoặc FAILED.

Không xem response 204 là bằng chứng cuối cùng artifact đã có thể tải xuống. Response đó xác nhận thao tác publish được chấp nhận; trạng thái PUBLISHED mới cho biết quá trình đồng bộ lên Central đã hoàn tất.

Với publishingType=AUTOMATIC, Portal tự tiến hành publish sau khi validation thành công. Trong trường hợp đó, client theo dõi trạng thái thay vì gọi lại endpoint publish thủ công.

## 7. Drop deployment khi không phát hành

API cho phép drop deployment bằng:

~~~http
DELETE https://central.sonatype.com/api/v1/publisher/deployment/<deploymentId>
Authorization: Bearer <base64(username:password)>
~~~

Ví dụ:

~~~bash
curl --request DELETE \
  --header "Authorization: $CENTRAL_AUTH_HEADER" \
  "https://central.sonatype.com/api/v1/publisher/deployment/$DEPLOYMENT_ID"
~~~

Theo tài liệu Sonatype, thao tác drop áp dụng khi deployment đang ở VALIDATED hoặc FAILED. Response thành công có thể là HTTP **204 No Content**.

Drop là thao tác xóa deployment khỏi lịch sử Portal; không gọi chỉ để dọn mọi deployment lỗi. Sonatype lưu ý không drop deployment FAILED nếu đang cần mở yêu cầu hỗ trợ, vì các file của deployment có thể hữu ích để điều tra. Không thể dùng drop để xóa component đã ở trạng thái PUBLISHED khỏi Maven Central.

Trước khi gọi DELETE:

1. Đọc status của đúng deployment ID.
2. Xác nhận deployment ở VALIDATED hoặc FAILED.
3. Xác nhận release đó không còn cần publish.
4. Nếu deployment thất bại và cần Sonatype hỗ trợ, giữ nguyên deployment và thông tin lỗi.
5. Chỉ gửi DELETE khi đã xác nhận đúng đối tượng cần drop.

## 8. Luồng API hoàn chỉnh

Luồng USER_MANAGED thông thường:

~~~mermaid
sequenceDiagram
    participant CI as CI/CD Client
    participant API as Central Publisher API
    participant Portal as Central Publisher Portal
    participant Central as Maven Central

    CI->>CI: Ghép username:password và Base64
    CI->>API: POST upload + Bearer token + bundle
    API-->>CI: 201 Created + deploymentId
    CI->>API: POST status?id=deploymentId
    API->>Portal: Kiểm tra validation
    Portal-->>API: PENDING / VALIDATING / VALIDATED / FAILED
    API-->>CI: deploymentState
    CI->>API: POST deployment/{id} (khi VALIDATED)
    API->>Portal: Yêu cầu publish
    Portal->>Central: Đồng bộ component
    CI->>API: POST status?id=deploymentId
    API-->>CI: PUBLISHED
~~~

Luồng AUTOMATIC khác ở bước publish: client truyền publishingType=AUTOMATIC lúc upload; Portal tự publish sau validation. Client vẫn cần theo dõi status để xác nhận kết quả cuối cùng.

Một client có thể được tổ chức thành các hàm riêng:

- createAuthorizationHeader(): tạo header từ secret được cấp.
- uploadBundle(): upload archive và trả deployment ID.
- getDeploymentStatus(): đọc JSON status theo ID.
- publishDeployment(): yêu cầu publish khi trạng thái là VALIDATED.
- dropDeployment(): chỉ thực hiện sau khi xác minh trạng thái và ý định drop.

Tách hàm giúp kiểm thử từng thao tác, log deployment ID và kiểm soát quyền gọi các endpoint có tác động.

## 9. Xử lý lỗi và các trường hợp cần chú ý

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| 401 Unauthorized | Header sai scheme, token username/password không đúng, token hết hạn hoặc dùng token OSSRH cũ | Tạo Portal user token mới; kiểm tra header là Bearer và Base64 được tạo từ đúng cặp token |
| 403 Forbidden | Tài khoản không có quyền publish namespace hoặc thao tác không được phép ở trạng thái hiện tại | Kiểm tra namespace đã xác minh và quyền tài khoản; đọc response body |
| Upload không tạo deployment | Archive sai định dạng, multipart part sai tên hoặc bundle không hợp lệ | Kiểm tra part tên bundle, filename và cấu trúc Maven Repository Layout |
| Upload trả deployment ID nhưng status là FAILED | Validation phát hiện lỗi POM, artifact, chữ ký, checksum hoặc component | Đọc trường errors, sửa bundle và tạo deployment mới |
| Status trả 404 | Deployment ID sai, không thuộc tài khoản/không còn tồn tại hoặc URL sai | Dùng chính xác ID từ response upload và endpoint status |
| VALIDATED nhưng artifact chưa tải được từ Central | Deployment đang chờ publish thủ công | Gọi publish endpoint hoặc publish trong Portal UI |
| PUBLISHING kéo dài | Portal đang đồng bộ deployment | Tiếp tục theo dõi trạng thái; kiểm tra Central Status nếu nghi ngờ gián đoạn |
| Publish trả lỗi sau timeout | Client không biết request đã được Portal tiếp nhận hay chưa | Truy vấn status trước khi gửi lại publish hoặc upload |
| FAILED cần Sonatype hỗ trợ | Client drop deployment quá sớm | Giữ deployment và response lỗi để hỗ trợ điều tra |

Các mã HTTP trong bảng là gợi ý chẩn đoán phổ biến; response body và trạng thái thực tế của API là căn cứ để xác định lỗi. Không suy diễn mọi lỗi 403 hoặc 404 thành một nguyên nhân duy nhất.

### Tránh tạo deployment trùng khi request timeout

Nếu upload bị timeout sau khi client gửi file, chưa chắc Portal đã từ chối request. Trước khi upload lại, kiểm tra trang Deployments của Portal và log của job để xác định liệu deployment đã được tạo hay chưa. Nếu có deployment ID, tiếp tục theo dõi ID đó.

Tương tự, khi request publish bị timeout, truy vấn trạng thái trước khi gửi lại. Không tự động lặp POST upload hoặc publish vô hạn. Thiết kế retry có giới hạn, ghi nhận request/response và có bước xử lý khi kết quả không xác định.

## 10. Bảo vệ user token trong client và CI/CD

User token có quyền thao tác phát hành theo quyền của tài khoản. Nếu token bị lộ, người khác có thể sử dụng quyền đó để gửi deployment. Áp dụng nguyên tắc least privilege và kiểm soát môi trường thực thi:

- Lưu token trong secret manager của CI/CD hoặc kho bí mật được tổ chức phê duyệt.
- Chỉ cấp token cho job release đáng tin cậy; không cấp cho pull request từ fork hoặc job chạy mã chưa kiểm duyệt.
- Không ghi Authorization header, Base64 token, username/password hoặc request debug đầy đủ vào log.
- Không đưa token vào query parameter, source code, POM, Gradle file hoặc bundle.
- Chỉ sử dụng HTTPS và kiểm tra hostname của API.
- Hạn chế người có thể đọc secret và runner có thể sử dụng secret.
- Đặt thời hạn token phù hợp, có kế hoạch tạo token thay thế và thu hồi token không còn dùng.
- Không gửi token cho bộ phận hỗ trợ hoặc đưa vào ticket. Sonatype nói rõ support không yêu cầu publisher cung cấp username/password, user token hoặc private key.

Base64 không làm token an toàn hơn nếu chuỗi đã bị lộ. Cần xem giá trị Base64 như chính credentials ban đầu.

Nếu phát hiện token trong log hoặc repository:

1. Xem token là đã bị lộ.
2. Tạo token mới từ Central Portal.
3. Cập nhật secret store và pipeline.
4. Xử lý token cũ theo chức năng quản lý token của Portal.
5. Rà soát log, build artifact, cache và repository để loại bỏ bản sao theo chính sách tổ chức.
6. Kiểm tra deployment bất thường trong Portal.

## 11. Kiểm thử bundle đã validation trước khi publish

Publisher API còn cung cấp endpoint tải file từ deployment đã validation để consumer thử nghiệm trước khi publish:

- Deployment cụ thể: /api/v1/publisher/deployment/{deploymentId}/download/{relativePath}
- Bất kỳ deployment đã validation có file đó: /api/v1/publisher/deployments/download/{relativePath}

Các endpoint này dùng cùng Authorization header Bearer. Tính năng phù hợp với quy trình CI tạo release, sau đó consumer test thủ công một deployment trước khi người có thẩm quyền bấm Publish.

Ví dụ cấu hình Gradle để đọc từ deployment testing repository:

~~~kotlin
repositories {
    maven {
        name = "centralManualTesting"
        url = uri("https://central.sonatype.com/api/v1/publisher/deployments/download/")
        credentials(HttpHeaderCredentials::class) {
            name = "Authorization"
            value = providers.gradleProperty("centralManualTestingAuthHeaderValue").get()
        }
        authentication {
            create<HttpHeaderAuthentication>("header")
        }
    }
    mavenCentral()
}
~~~

Giá trị centralManualTestingAuthHeaderValue có thể được cấp qua Gradle user properties hoặc secret store. Giá trị phải là toàn bộ header value theo dạng Bearer <base64(username:password)>, không phải chỉ Base64 token. Tên repository và URL phải khớp endpoint download được Sonatype công bố.

Với Maven, Sonatype hướng dẫn cấu hình một server có httpHeaders để gửi Authorization header và một repository trỏ tới endpoint download. Chỉ bật profile testing khi cần resolve artifact từ deployment đã validation.

Tính năng download này giúp kiểm tra consumer trước release; nó không chuyển trạng thái deployment sang PUBLISHED.

## 12. Bài thực hành: tạo header và theo dõi deployment

Bài tập dùng token giả định hoặc secret được cấp riêng trong môi trường thực hành. Không dán token thật vào tài liệu, chat hoặc hệ thống quản lý mã nguồn.

### Phần A — Tạo header

1. Tạo Portal user token theo trang User Tokens.
2. Lưu username và password trong secret manager.
3. Dùng Bash hoặc PowerShell để ghép username:password và mã hóa Base64.
4. Tạo header Authorization: Bearer <encoded-value>.
5. Kiểm tra định dạng header mà không in giá trị token ra log.
6. Giải thích vì sao Base64 không phải encryption và vì sao API yêu cầu Bearer thay cho Basic.

### Phần B — Upload và status

1. Tạo một deployment bundle hợp lệ có cấu trúc Maven Repository Layout.
2. Gửi POST tới /api/v1/publisher/upload với part bundle.
3. Chọn publishingType=USER_MANAGED để thực hành bước review thủ công.
4. Lưu deployment ID trong release record.
5. Gửi POST tới /api/v1/publisher/status?id={deploymentId}.
6. Đọc deploymentState, purls và errors nếu có.
7. Khi VALIDATED, review component trong Portal và chỉ publish nếu release được phê duyệt.
8. Tiếp tục truy vấn status đến PUBLISHED.
9. Nếu FAILED, đọc lỗi, sửa bundle và tạo deployment mới; giữ deployment thất bại nếu cần gửi yêu cầu hỗ trợ.

### Câu hỏi tự kiểm tra

1. Portal user token được ghép và Base64 như thế nào?
2. Vì sao header được gửi là Bearer thay vì Basic?
3. UserToken có phải scheme nên dùng cho client mới không?
4. Upload thành công trả về thông tin nào để client theo dõi deployment?
5. VALIDATED khác PUBLISHED như thế nào?
6. Khi nào API cho phép gọi DELETE để drop deployment?
7. Vì sao không nên drop deployment FAILED nếu cần Sonatype hỗ trợ?
8. Nếu upload timeout, vì sao cần kiểm tra Portal trước khi gửi lại bundle?
9. Endpoint download deployment đã validation hỗ trợ việc gì trong quy trình release?
10. Nếu chuỗi Base64 xuất hiện trong log, vì sao cần xem token gốc là đã bị lộ?

## 13. Checklist tích hợp Portal Publisher API

- [ ] User token được tạo từ Central Publisher Portal.
- [ ] Client dùng token username và token password, không dùng mật khẩu đăng nhập web.
- [ ] Chuỗi Base64 được tạo từ username:password theo UTF-8.
- [ ] Authorization header có dạng Bearer <base64-value>.
- [ ] Không dùng Basic hoặc scheme UserToken cho tích hợp mới.
- [ ] Tất cả request dùng HTTPS và host Portal chính thức.
- [ ] Upload dùng POST /api/v1/publisher/upload và multipart part tên bundle.
- [ ] Client lưu deployment ID trả về từ HTTP 201.
- [ ] Status dùng POST /api/v1/publisher/status?id={deploymentId}.
- [ ] Client phân biệt VALIDATED, PUBLISHING, PUBLISHED và FAILED.
- [ ] Publish chỉ gọi cho deployment USER_MANAGED ở trạng thái VALIDATED.
- [ ] Drop chỉ gọi khi deployment ở VALIDATED hoặc FAILED và đã xác nhận ý định.
- [ ] Không drop deployment lỗi đang cần lưu để Sonatype hỗ trợ.
- [ ] Client có retry giới hạn và xử lý timeout mà không tạo deployment trùng.
- [ ] Authorization header và Base64 token không xuất hiện trong log.
- [ ] Token được cấp từ secret store và chỉ có mặt trong job release đáng tin cậy.
- [ ] Consumer có thể test deployment đã validation qua download endpoint nếu cần.

## Tài liệu tham khảo chính thức

- [Sonatype Central — Publish Portal API](https://central.sonatype.org/publish/publish-portal-api/): giao thức Bearer, endpoint upload, status, publish, drop và download deployment.
- [Sonatype Central — Generating a Portal Token for Publishing](https://central.sonatype.org/publish/generate-portal-token/): tạo token, chọn thời hạn và lưu credentials.
- [Sonatype Central — Publishing by Using the Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/): lựa chọn Maven client cho quy trình phát hành thông thường.
- [Sonatype Central — Where to Find Help](https://central.sonatype.org/pages/support/): chính sách bảo vệ credentials khi liên hệ hỗ trợ.
- [Sonatype Central — OSSRH Staging API Service](https://central.sonatype.org/publish/publish-portal-ossrh-staging-api/): lựa chọn tương thích cho một số plugin và quy trình legacy.
- [Gradle — Supported Protocols and HTTP Header Authentication](https://docs.gradle.org/current/userguide/supported_repository_protocols.html): cấu hình HttpHeaderCredentials và HttpHeaderAuthentication trong Kotlin DSL.



