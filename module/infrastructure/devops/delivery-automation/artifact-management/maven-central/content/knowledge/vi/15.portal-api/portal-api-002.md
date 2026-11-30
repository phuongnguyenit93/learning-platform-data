# Vai trò của Publisher API trong tích hợp công cụ và pipeline

## 1. Publisher API giải quyết bài toán nào?

Khi một thư viện JVM được chuẩn bị để phát hành lên Maven Central, công cụ build phải tạo artifact, POM, sources/Javadoc, chữ ký và checksum. Sau đó, các file này được đóng thành deployment bundle và gửi tới **Central Publisher Portal** để validation rồi publish.

**Portal Publisher API** cung cấp giao diện HTTP để một công cụ hoặc pipeline tự động thực hiện các thao tác với deployment:

- Upload deployment bundle.
- Nhận deployment ID để theo dõi đúng lần upload.
- Truy vấn trạng thái validation và publish.
- Publish một deployment đã được validation nếu chọn chế độ người quản lý.
- Drop deployment chưa phát hành khi phù hợp.
- Truy cập bundle đã validation để kiểm thử consumer trước khi công bố.

API đóng vai trò **cầu nối giữa công cụ phát hành và Central Publisher Portal**. Nó không biên dịch mã nguồn, không tự tạo POM, không ký JAR và không thay thế quy trình kiểm tra nội dung bundle. Các việc đó thuộc build tool và bước chuẩn bị release.

Sonatype hướng dẫn rằng tài liệu Publisher API dành cho người muốn xây dựng client tích hợp với Portal. Nếu chỉ cần xuất bản component của chính dự án Maven, nhóm phát triển có thể ưu tiên Maven client/plugin do Sonatype cung cấp. API phù hợp khi cần tự điều phối luồng phát hành, tích hợp hệ thống nội bộ hoặc xây dựng một công cụ publish dùng chung.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vai trò của Publisher API trong kiến trúc phát hành thư viện.
2. Phân biệt trách nhiệm của Maven/Gradle, Portal UI và Publisher API.
3. Chọn endpoint phù hợp để upload, kiểm tra trạng thái, publish hoặc drop deployment.
4. Tổ chức pipeline bất đồng bộ dựa trên deployment ID và trạng thái Portal.
5. Dùng deployment đã validation để thử nghiệm consumer trước khi publish.
6. Thiết kế retry, lưu vết, quản lý secret và xử lý lỗi trong một tích hợp an toàn.

## 2. Phân chia trách nhiệm giữa build tool, API và Portal

Một quy trình phát hành có ba lớp chính:

| Thành phần | Trách nhiệm | Ví dụ |
| --- | --- | --- |
| **Build tool** | Biên dịch, kiểm thử, tạo JAR/POM/sources/Javadoc, ký và chuẩn bị bundle | Maven, Gradle, JReleaser hoặc script build |
| **Publisher API** | Nhận bundle, trả deployment ID, cung cấp trạng thái và thao tác deployment | HTTP client, curl, integration service |
| **Central Publisher Portal** | Xác thực quyền publisher/namespace, validation, điều phối publish và hiển thị deployment | Portal UI và dịch vụ phía Sonatype |

API chỉ có thể upload một bundle đã được chuẩn bị đúng yêu cầu. Nếu bundle thiếu POM, chữ ký, checksum hoặc artifact cần thiết, Portal có thể nhận upload nhưng validation vẫn thất bại.

### API, Maven plugin và Portal UI có vai trò khác nhau

| Cách tích hợp | Khi nào phù hợp | Đặc điểm |
| --- | --- | --- |
| Maven Central Publishing Plugin | Dự án Maven muốn publish từ lifecycle build | Plugin tạo bundle, upload và có thể chờ trạng thái theo cấu hình |
| Portal Publisher API | Nhóm xây client riêng hoặc tích hợp sâu vào CI/CD | Chủ động điều phối request, deployment ID, polling và publish |
| Portal UI | Duyệt thủ công, xem validation result, thao tác publish/drop | Phù hợp với điểm kiểm soát của con người và xử lý sự cố |
| Upload bundle qua UI | Build tool không có tích hợp trực tiếp | Công cụ tự tạo archive, người phát hành tải lên |

Không cần gọi API trực tiếp nếu Maven plugin đã đáp ứng đầy đủ quy trình của dự án. Ngược lại, chỉ dùng plugin Maven sẽ khó đáp ứng một số workflow yêu cầu hệ thống phát hành nội bộ quản lý nhiều loại build tool hoặc cần tự tích hợp vào cổng release.

## 3. Vị trí của Publisher API trong pipeline

Một pipeline phát hành điển hình:

~~~mermaid
flowchart TD
    A["Git tag / release commit"] --> B["Build Maven hoặc Gradle"]
    B --> C["Unit test và kiểm tra metadata"]
    C --> D["Tạo JAR, POM, sources/Javadoc"]
    D --> E["Ký artifact và tạo checksum"]
    E --> F["Đóng deployment bundle"]
    F --> G["Publisher API: upload"]
    G --> H["Nhận deployment ID"]
    H --> I["Lưu release record"]
    I --> J["Publisher API: status"]
    J --> K{"Deployment state"}
    K -->|PENDING / VALIDATING| J
    K -->|FAILED| L["Lưu lỗi, dừng và điều tra"]
    K -->|VALIDATED| M["Kiểm thử consumer và duyệt release"]
    M --> N["Publish qua API hoặc Portal UI"]
    N --> O["Theo dõi tới PUBLISHED"]
    O --> P["Consumer smoke test trên Maven Central"]
~~~

Publisher API giúp nối các bước này bằng deployment ID. CI không phải giữ một phiên terminal chạy xuyên suốt toàn bộ quá trình; nó có thể upload, lưu ID rồi giao cho job theo dõi hoặc bước duyệt release tiếp tục.

## 4. Xác thực request bằng Portal user token

Mọi request Publisher API cần xác thực bằng **Portal user token**. Token gồm username và password được tạo từ trang user tokens của Central Publisher Portal.

Client ghép hai giá trị theo dạng:

~~~text
username:password
~~~

sau đó mã hóa Base64. HTTP header theo chuẩn được khuyến nghị:

~~~http
Authorization: Bearer <BASE64(username:password)>
~~~

API cũng từng chấp nhận scheme không chuẩn `UserToken`, nhưng Sonatype khuyến nghị dùng `Bearer`; hỗ trợ scheme cũ có thể bị loại bỏ trong tương lai.

### Lưu và truyền token

- Lưu username/password trong secret manager hoặc CI secrets.
- Tạo header trong runtime của job, không ghi giá trị thật vào source code.
- Không in token hoặc Authorization header ra log.
- Không dùng mật khẩu đăng nhập Portal thay cho Portal user token.
- Không nhầm Portal token với khóa riêng PGP/GPG dùng ký artifact.
- Giới hạn pipeline và người có quyền đọc secret.

Ví dụ dưới đây giả định CI đã cấp biến `CENTRAL_AUTH_HEADER` chứa chuỗi `Bearer ...`:

~~~bash
curl --silent --show-error --fail-with-body \
  --header "Authorization: $CENTRAL_AUTH_HEADER" \
  "https://central.sonatype.com/api/v1/publisher/status?id=$DEPLOYMENT_ID"
~~~

Đây là ví dụ gọi API status; `CENTRAL_AUTH_HEADER` và `DEPLOYMENT_ID` phải được cung cấp bởi pipeline. Tránh bật `curl -v` trong job có secret vì verbose log có thể để lộ header xác thực.

## 5. Các endpoint cốt lõi

Publisher API có một nhóm endpoint nhỏ để quản lý vòng đời deployment.

| Thao tác | HTTP method | Endpoint | Kết quả chính |
| --- | --- | --- | --- |
| Upload bundle | POST | `/api/v1/publisher/upload` | Trả deployment ID |
| Kiểm tra trạng thái | POST | `/api/v1/publisher/status?id=<deploymentId>` | Trả deployment state, PURL và lỗi nếu có |
| Publish deployment | POST | `/api/v1/publisher/deployment/<deploymentId>` | Chuyển deployment đã validated sang publishing |
| Drop deployment | DELETE | `/api/v1/publisher/deployment/<deploymentId>` | Xóa deployment ở trạng thái được phép |
| Tải file từ một deployment đã validation | Repository request | `/api/v1/publisher/deployment/<deploymentId>/download/<relativePath>` | Trả artifact trong deployment cụ thể |
| Tải file từ deployment đã validation bất kỳ | Repository request | `/api/v1/publisher/deployments/download/<relativePath>` | Trả artifact khớp đường dẫn từ deployment đã validation |

API upload/status/publish/drop dùng Portal user token. Hai download URL được sử dụng như repository khi Maven/Gradle resolve dependency để thử nghiệm; chúng không thay thế Maven Central công khai.

## 6. Upload bundle và nhận deployment ID

Endpoint upload:

~~~text
POST https://central.sonatype.com/api/v1/publisher/upload
~~~

Request dùng `multipart/form-data` với **một part duy nhất**:

- Tên part: `bundle`.
- Content type của part: `application/octet-stream`.
- Part có filename xác định.
- Nội dung là deployment bundle đã tuân theo Maven Repository Layout.

Hai query parameter tùy chọn:

| Parameter | Giá trị | Ý nghĩa |
| --- | --- | --- |
| `name` | Tên dễ đọc | Hiển thị tên deployment trong Portal |
| `publishingType` | `USER_MANAGED` hoặc `AUTOMATIC` | Chọn chờ người publish hay tự publish sau validation |

Mặc định `publishingType` là `USER_MANAGED`.

### Ví dụ upload bằng curl

~~~bash
curl --silent --show-error --fail-with-body \
  --request POST \
  --header "Authorization: $CENTRAL_AUTH_HEADER" \
  --form "bundle=@central-bundle.zip;type=application/octet-stream" \
  "https://central.sonatype.com/api/v1/publisher/upload?name=telemetry-core-1.5.0&publishingType=USER_MANAGED"
~~~

Ví dụ dùng tên deployment `telemetry-core-1.5.0`. Trong pipeline, có thể tạo tên từ GAV và CI run để dễ tìm. Không đưa token vào URL query string vì URL có thể bị ghi trong access log hoặc proxy log.

### Response upload

Khi upload thành công, API trả HTTP `201 Created` và body dạng text chứa deployment ID:

~~~text
28570f16-da32-4c14-bd2e-c1acc0782365
~~~

Đây là UUID minh họa. Body trả về là **plain text**, không phải JSON object. Client cần đọc body, loại bỏ newline/whitespace thừa rồi xác minh ID có dạng UUID trước khi lưu.

Ngay sau khi nhận ID, CI nên lưu nó vào release record. Không chờ tới khi validation hoàn tất mới ghi ID, vì job có thể bị ngắt trong lúc Portal tiếp tục xử lý deployment.

## 7. Truy vấn trạng thái deployment

Endpoint status:

~~~text
POST https://central.sonatype.com/api/v1/publisher/status?id=<deploymentId>
~~~

Ví dụ:

~~~bash
curl --silent --show-error --fail-with-body \
  --request POST \
  --header "Authorization: $CENTRAL_AUTH_HEADER" \
  "https://central.sonatype.com/api/v1/publisher/status?id=$DEPLOYMENT_ID"
~~~

Response JSON có thể tương tự:

~~~json
{
  "deploymentId": "28570f16-da32-4c14-bd2e-c1acc0782365",
  "deploymentName": "telemetry-core-1.5.0",
  "deploymentState": "VALIDATED",
  "purls": [
    "pkg:maven/com.example/telemetry-core@1.5.0"
  ]
}
~~~

Các trường cần quan tâm:

- `deploymentId`: định danh lần upload.
- `deploymentName`: tên dễ đọc.
- `deploymentState`: trạng thái hiện tại.
- `purls`: Package URL của component trong deployment.
- `errors`: chi tiết lỗi nếu deployment gặp lỗi.

### Các trạng thái

| State | Ý nghĩa | Việc pipeline nên làm |
| --- | --- | --- |
| `PENDING` | Đã upload và đang chờ validation service | Chờ, sau đó truy vấn lại |
| `VALIDATING` | Portal đang validation | Chờ, không upload lại cùng bundle chỉ vì chưa có kết quả |
| `VALIDATED` | Validation đạt; chờ publish thủ công nếu `USER_MANAGED` | Chạy consumer test, yêu cầu duyệt hoặc publish theo chính sách |
| `PUBLISHING` | Đã bắt đầu công bố lên Maven Central | Tiếp tục theo dõi |
| `PUBLISHED` | Đã publish thành công | Ghi nhận trạng thái cuối và chạy consumer smoke test |
| `FAILED` | Validation hoặc publish gặp lỗi | Lưu `errors`, dừng pipeline và điều tra |

`VALIDATED` không đồng nghĩa artifact đã công khai. `PUBLISHED` mới xác nhận Portal hoàn tất công bố.

## 8. Publish hoặc drop deployment

### Publish deployment

Với deployment được upload bằng `USER_MANAGED`, sau khi state là `VALIDATED`, có thể publish bằng:

~~~text
POST https://central.sonatype.com/api/v1/publisher/deployment/<deploymentId>
~~~

Ví dụ:

~~~bash
curl --silent --show-error --fail-with-body \
  --request POST \
  --header "Authorization: $CENTRAL_AUTH_HEADER" \
  "https://central.sonatype.com/api/v1/publisher/deployment/$DEPLOYMENT_ID"
~~~

API thường trả HTTP `204 No Content` khi nhận thao tác. Response 204 chỉ xác nhận request publish được chấp nhận; tiếp tục gọi status cho tới `PUBLISHED` hoặc `FAILED`.

Chỉ thực hiện publish sau khi đã kiểm tra đúng deployment ID, GAV/PURL và kết quả validation. Nếu chính sách yêu cầu phê duyệt thủ công, endpoint này là một hành động phát hành cần được bảo vệ bằng approval gate trong CI.

### Drop deployment

Deployment ở trạng thái `VALIDATED` hoặc `FAILED` có thể được drop bằng:

~~~text
DELETE https://central.sonatype.com/api/v1/publisher/deployment/<deploymentId>
~~~

Drop hữu ích khi deployment không được dự định phát hành và cần dọn lịch sử. Đây là thao tác xóa có tác động; chỉ thực hiện sau khi xác định đúng ID và có quyền phù hợp.

**Nếu đang yêu cầu Sonatype hỗ trợ một deployment `FAILED`, đừng drop deployment đó.** Các file của deployment có thể cần cho việc điều tra. Giữ deployment, `errors`, ID và log để hỗ trợ.

## 9. Kiểm thử artifact đã validation trước khi publish

Một khả năng hữu ích của Publisher API là dùng deployment đã `VALIDATED` như một repository tạm để thử nghiệm. Điều này cho phép CI build release candidate, upload và validation, sau đó một consumer project tải đúng artifact từ deployment trước khi người phát hành bấm Publish.

Có hai dạng URL:

~~~text
/api/v1/publisher/deployment/<deploymentId>/download/<relativePath>
/api/v1/publisher/deployments/download/<relativePath>
~~~

- URL thứ nhất lấy file từ **một deployment cụ thể**.
- URL thứ hai lấy file từ **một deployment đã validation bất kỳ** có đường dẫn tương ứng.

### Ví dụ Gradle consumer

~~~groovy
def deploymentId = providers.gradleProperty("centralDeploymentId").get()

repositories {
    maven {
        name = "centralDeploymentTest"
        url = uri(
            "https://central.sonatype.com/api/v1/publisher/deployment/" +
            deploymentId + "/download/"
        )
        credentials(HttpHeaderCredentials) {
            name = "Authorization"
            value = providers.gradleProperty("centralAuthHeader").get()
        }
        authentication {
            header(HttpHeaderAuthentication)
        }
    }
    mavenCentral()
}

dependencies {
    implementation("com.example:telemetry-core:1.5.0")
}
~~~

Trong ví dụ, `centralDeploymentId` là Gradle property do pipeline cung cấp; `centralAuthHeader` là Gradle property chứa `Bearer ...`. Cấu hình cả hai trong user-level `gradle.properties` hoặc truyền từ CI; giữ header xác thực trong secret store và không commit token hay header Base64 vào project.

Consumer test nên kiểm tra:

1. Resolve đúng GAV từ deployment URL.
2. Compile được khi import API public.
3. Chạy được test tích hợp với dependency graph đã phát hành.
4. Kiểm tra metadata và classifier cần thiết.

Sau khi consumer test đạt, pipeline có thể chuyển deployment sang bước phê duyệt/publish. Repository tạm này phục vụ pre-release test; sau publish, consumer production vẫn nên dùng Maven Central.

## 10. Kiến trúc tích hợp cho các loại pipeline

### Pipeline Maven đơn giản

Nếu dự án dùng Maven và không cần một service điều phối riêng, ưu tiên `central-publishing-maven-plugin`. Plugin tạo bundle, upload và có thể chờ `uploaded`, `validated` hoặc `published` theo cấu hình. Nó cũng quản lý một số chi tiết như checksum.

### Pipeline đa công cụ

Nếu tổ chức có dự án Maven, Gradle và các công cụ build khác, có thể xây một **publisher service** dùng chung:

1. Build job tạo bundle theo chuẩn.
2. Publisher service nhận bundle và metadata release.
3. Service upload qua Publisher API.
4. Service lưu deployment ID và trạng thái.
5. Workflow duyệt release yêu cầu publish khi phù hợp.
6. Service cập nhật release record và gửi kết quả về CI.

Kiến trúc này tách logic Portal khỏi từng repository build. Tuy nhiên, publisher service phải quản lý credentials, phân quyền, lưu trữ bundle và lịch sử release cẩn thận.

### Pipeline cần phê duyệt thủ công

Chọn `USER_MANAGED`. Sau validation, pipeline dừng ở bước chờ duyệt. Người có quyền kiểm tra deployment trong Portal hoặc hệ thống nội bộ, sau đó thực hiện publish qua Portal UI/API.

### Pipeline tự động phát hành

Chọn `AUTOMATIC` chỉ khi release đã qua toàn bộ kiểm tra bắt buộc và tổ chức cho phép tự công bố sau validation. Dù tự động, vẫn phải theo dõi tới `PUBLISHED` và xác minh consumer.

## 11. Thiết kế polling, retry và xử lý timeout

Validation và publish là tác vụ bất đồng bộ. Request upload không chờ toàn bộ quá trình phân phối hoàn tất; nó trả deployment ID để client theo dõi riêng.

### Polling có giới hạn

Một client nên:

- Lưu deployment ID ngay sau upload.
- Truy vấn status theo khoảng thời gian hợp lý.
- Dùng backoff có giới hạn thay vì gọi liên tục.
- Đặt timeout tổng thể cho job theo SLA nội bộ.
- Dừng polling khi state là `PUBLISHED` hoặc `FAILED`.
- Nếu timeout, giữ ID và chuyển sang job tiếp tục theo dõi; không mặc định deployment thất bại.

Tài liệu API mô tả trạng thái và endpoint, nhưng không quy định một lịch polling bắt buộc cho mọi client. Khoảng thời gian phải được chọn theo nhu cầu vận hành và phản hồi của Portal.

### Cẩn trọng khi retry upload

Không giả định endpoint upload có idempotency key nếu tài liệu API không nêu. Trường hợp client timeout sau khi gửi bundle nhưng trước khi nhận response, Portal có thể đã tạo deployment dù client chưa lưu được ID.

Trình tự an toàn:

1. Ghi lại request context, tên deployment, GAV, thời điểm và checksum bundle trước upload.
2. Nếu nhận HTTP 201, lưu ID ngay.
3. Nếu timeout hoặc mất kết nối mà không biết server đã nhận request chưa, kiểm tra Deployments trong Portal và log của client.
4. Chỉ upload lại sau khi xác định request trước không tạo deployment hoặc đã có quyết định xử lý rõ ràng.
5. Không tự động lặp POST upload vô hạn vì có thể tạo nhiều deployment trùng lặp.

### Phân loại lỗi

| Tình huống | Cách xử lý |
| --- | --- |
| 401 Unauthorized | Kiểm tra Portal token, Bearer header và secret store |
| 403 Forbidden | Kiểm tra quyền tài khoản và namespace |
| Upload request thất bại | Kiểm tra định dạng, dung lượng, multipart part và kết nối |
| Status trả `PENDING`/`VALIDATING` | Chờ và poll lại |
| Status trả `FAILED` | Đọc `errors`, giữ bundle/checksum/log và điều tra |
| Publish request trả lỗi | Truy vấn status trước khi quyết định gọi lại |
| Client timeout | Dùng deployment ID nếu đã nhận; nếu chưa, đối chiếu Portal trước khi upload lại |
| `PUBLISHED` nhưng consumer chưa resolve | Kiểm tra GAV, repository, đường dẫn artifact và thời gian đồng bộ |

## 12. Bảo mật và khả năng truy vết

Publisher API có thể tạo ra hành động phát hành công khai. Vì vậy, cần kiểm soát:

- **Authentication:** Portal user token lưu trong secret manager; không log Bearer header.
- **Authorization:** chỉ job release được phê duyệt mới có quyền đọc secret và gọi publish.
- **Approval gate:** bảo vệ endpoint publish trong luồng `USER_MANAGED`.
- **Artifact integrity:** ký PGP và tạo checksum trước upload; API không thay thế các bước này.
- **Audit:** lưu deployment ID, deployment name, GAV/PURL, Git tag/commit, CI run, bundle checksum, thời điểm upload và trạng thái cuối.
- **Retention:** lưu release record ngoài Portal vì deployment history trên giao diện có thể được dọn sau 90 ngày.
- **Failure handling:** giữ deployment `FAILED` nếu đang yêu cầu Sonatype hỗ trợ; không drop làm mất dữ liệu điều tra.

Ví dụ release record tối thiểu:

~~~json
{
  "deploymentName": "telemetry-core-1.5.0",
  "deploymentId": "<deployment-uuid>",
  "publishingType": "USER_MANAGED",
  "gav": [
    "com.example:telemetry-core:1.5.0"
  ],
  "gitTag": "v1.5.0",
  "gitCommit": "<commit-sha>",
  "ciRun": "<ci-run-id>",
  "bundleSha256": "<bundle-checksum>",
  "lastObservedState": "VALIDATED",
  "purls": [
    "pkg:maven/com.example/telemetry-core@1.5.0"
  ]
}
~~~

Không lưu Portal username/password, token, khóa riêng PGP hoặc passphrase trong record.

## 13. Những giới hạn cần hiểu trước khi tự xây client

Publisher API là API quản lý deployment, không phải một hệ thống CI/CD đầy đủ:

- API không thay thế build tool để biên dịch, kiểm thử hoặc tạo artifact.
- API yêu cầu bundle hợp lệ theo Maven repository layout.
- API không thay thế ký PGP và metadata POM.
- `VALIDATED` không tự có nghĩa release đã công khai nếu dùng `USER_MANAGED`.
- API không cung cấp bảo đảm idempotency upload trong tài liệu được tham chiếu; client phải xử lý timeout cẩn trọng.
- Deployment ID và trạng thái cần được lưu ngoài log tạm của runner.
- Một deployment có thể chứa nhiều component, vì vậy phải lưu toàn bộ PURL/GAV được trả về.
- Việc publish thành công không thay thế consumer test và kiểm tra khả năng resolve artifact.

Nếu nhu cầu chỉ là publish một dự án Maven, plugin Maven thường giảm lượng mã tích hợp phải tự bảo trì. Nếu dùng Gradle, `maven-publish` tạo publication metadata; để gửi bundle qua Portal cần một integration phù hợp như giải pháp cộng đồng hoặc client gọi Publisher API. Sonatype không cung cấp Gradle publishing plugin chính thức cho Portal tại thời điểm tài liệu tham chiếu này.

## 14. Bài tập tự kiểm tra

**Câu 1.** Vì sao Publisher API không thể tự tạo deployment bundle từ mã nguồn Java?

*Đáp án:* API nhận bundle đã được build và chuẩn bị. Biên dịch, tạo POM/JAR/sources/Javadoc, ký và checksum thuộc build tool hoặc công cụ đóng gói.

**Câu 2.** Upload endpoint trả HTTP 201 và UUID. Điều gì đã được xác nhận?

*Đáp án:* Portal đã nhận bundle và tạo deployment. Chưa chứng minh validation hoặc publish hoàn tất.

**Câu 3.** Khi nào dùng `USER_MANAGED`, khi nào dùng `AUTOMATIC`?

*Đáp án:* `USER_MANAGED` khi cần người dùng kiểm tra và bấm Publish; `AUTOMATIC` khi muốn Portal tự publish sau validation thành công theo chính sách đã duyệt.

**Câu 4.** Tại sao client cần lưu deployment ID trước khi polling?

*Đáp án:* Status endpoint yêu cầu deployment ID để truy vấn đúng lần upload; ID còn liên kết log, GAV và release record.

**Câu 5.** Status trả `VALIDATED`. Consumer có thể test artifact trước khi publish không?

*Đáp án:* Có. Dùng deployment-specific download URL hoặc validated-deployments download URL làm repository tạm cho Maven/Gradle.

**Câu 6.** Client upload timeout và không nhận ID. Có nên lập tức gửi lại POST upload?

*Đáp án:* Không. Trước tiên kiểm tra Portal và request context để xác định lần gửi trước có tạo deployment hay chưa; API không được giả định có idempotency key.

**Câu 7.** Deployment `FAILED` và nhóm đang mở yêu cầu hỗ trợ Sonatype. Có nên gọi DELETE để dọn?

*Đáp án:* Không. Giữ deployment và file liên quan để hỗ trợ điều tra.

**Câu 8.** Vì sao `PUBLISHED` vẫn cần consumer smoke test?

*Đáp án:* `PUBLISHED` xác nhận Portal đã công bố; consumer test xác nhận tọa độ, metadata, dependency và API có thể được dự án sử dụng như mong đợi.

## 15. Tài liệu tham khảo chính thức

- Sonatype Central — Publishing by Using the Portal Publisher API: https://central.sonatype.org/publish/publish-portal-api/
- Sonatype Central — Publishing by Using the Maven Plugin: https://central.sonatype.org/publish/publish-portal-maven/
- Sonatype Central — Uploading a Deployment Bundle: https://central.sonatype.org/publish/publish-portal-upload/
- Sonatype Central — Generating a Portal Token for Publishing: https://central.sonatype.org/publish/generate-portal-token/
- Sonatype Central — What Happened to My Deployments?: https://central.sonatype.org/faq/what-happened-to-my-deployments/
- Sonatype Central — OSSRH Sunset and Migration: https://central.sonatype.org/publish/publish-maven/

**Điều cần ghi nhớ:** Publisher API là lớp điều phối deployment cho các công cụ và pipeline. Build tool tạo bundle; API upload và trả deployment ID; client theo dõi trạng thái, chạy consumer test, rồi publish theo chính sách. Hãy lưu ID cùng GAV, commit và checksum, bảo vệ Portal token, xử lý timeout trước khi retry upload và chỉ coi release hoàn tất khi trạng thái là `PUBLISHED` cùng consumer test đạt.
