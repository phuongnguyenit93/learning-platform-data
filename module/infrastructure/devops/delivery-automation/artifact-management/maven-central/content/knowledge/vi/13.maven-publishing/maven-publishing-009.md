# Đọc kết quả triển khai và lưu deployment id phục vụ đối chiếu

## 1. Vì sao cần lưu deployment ID?

Khi phát hành thư viện JVM lên Maven Central qua **Central Publisher Portal**, mỗi lần upload deployment bundle tạo ra một **deployment** có mã định danh riêng. Mã đó là **deployment ID**, thường có dạng UUID, ví dụ:

~~~text
9590fb21-a026-4451-9722-a7216b258f4d
~~~

Đây là mã minh họa. Deployment ID giúp liên kết log build, bundle đã gửi, trạng thái validation/publish và các artifact được công bố. Khi cần điều tra một release, người vận hành có thể dùng ID để hỏi trạng thái qua Publisher API hoặc đối chiếu với deployment trong Portal.

**Không được nhầm deployment ID với GAV, Git commit hay deployment name.**

- **GAV** xác định artifact Maven: `groupId:artifactId:version`.
- **Git commit/tag** xác định mã nguồn được build.
- **Deployment name** là tên dễ đọc do publisher đặt cho lần gửi.
- **Deployment ID** là định danh duy nhất Portal trả về cho deployment.

Một GAV có thể xuất hiện trong các quy trình build khác nhau, còn mỗi lần upload có deployment ID riêng. Do đó, chỉ lưu GAV hoặc tên deployment là chưa đủ để truy vết chính xác lần upload.

Bài học thuộc chương **Xuất bản với Maven** trong module DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL. Người học sẽ đọc kết quả từ `central-publishing-maven-plugin`, theo dõi trạng thái bằng Publisher API và lưu ID cùng metadata release để đối chiếu sau này.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Tìm deployment ID trong log của Maven Central Publishing Plugin.
2. Phân biệt upload thành công, validation thành công và publish hoàn tất.
3. Đọc response của Publisher API và giải thích từng trạng thái deployment.
4. Truy vấn deployment theo ID và xử lý trường hợp trạng thái chưa terminal hoặc thất bại.
5. Lưu deployment ID cùng GAV, commit, CI run và checksum bundle thành release record.
6. Dùng deployment ID để hỗ trợ audit, đối chiếu và yêu cầu hỗ trợ sau khi Portal dọn lịch sử cũ.

## 2. Deployment ID xuất hiện ở bước nào?

Với Maven, `central-publishing-maven-plugin` tạo staging repository, chuẩn bị bundle, upload bundle lên Portal và nhận deployment ID. Log của plugin có thể hiển thị tương tự:

~~~text
[INFO] Going to create .../central-bundle.zip
[INFO] Created bundle successfully .../central-bundle.zip
[INFO] Going to upload .../central-bundle.zip
[INFO] Uploaded bundle successfully, deployment name: telemetry-core-1.5.0, deploymentId: 9590fb21-a026-4451-9722-a7216b258f4d. Deployment will require manual publishing
[INFO] Waiting until Deployment 9590fb21-a026-4451-9722-a7216b258f4d is validated
[INFO] Deployment 9590fb21-a026-4451-9722-a7216b258f4d has been validated. To finish publishing visit https://central.sonatype.com/publishing/deployments
~~~

Đây là log minh họa theo định dạng được Sonatype công bố. Giá trị `deploymentId` trong dòng upload là mã cần lưu. Plugin cũng có thể in `deploymentName`, đường dẫn bundle và trạng thái đã chờ tới.

### Cấu hình tên deployment dễ đối chiếu

Tên mặc định của plugin là `Deployment`. Nên đặt tên có ý nghĩa để người vận hành tìm nhanh trong Portal:

~~~xml
<plugin>
    <groupId>org.sonatype.central</groupId>
    <artifactId>central-publishing-maven-plugin</artifactId>
    <version>0.12.0</version>
    <extensions>true</extensions>
    <configuration>
        <publishingServerId>central</publishingServerId>
        <deploymentName>${project.artifactId}-${project.version}</deploymentName>
        <autoPublish>false</autoPublish>
        <waitUntil>validated</waitUntil>
    </configuration>
</plugin>
~~~

Phiên bản `0.12.0` là phiên bản được tài liệu plugin hiện hành liệt kê tại thời điểm biên soạn. Khi áp dụng, kiểm tra lại release notes và tương thích Maven của dự án. Có thể thêm mã CI run vào tên nếu tổ chức có quy ước, nhưng tên phải ngắn gọn, không chứa token hoặc dữ liệu bí mật.

`deploymentName` giúp con người nhận diện lần gửi. **Deployment ID mới là khóa đối chiếu chính xác** cho Publisher API.

## 3. Đọc kết quả mvn deploy cho đúng

Sau khi cấu hình plugin, chạy:

~~~bash
mvn clean deploy
~~~

Plugin thực hiện các bước build, staging, tạo bundle, upload và chờ theo cấu hình `waitUntil`. Kết quả cuối của Maven cần được diễn giải cùng trạng thái deployment.

### Ba mốc cần phân biệt

| Mốc | Điều đã xảy ra | Có nghĩa artifact đã công khai trên Central? |
| --- | --- | --- |
| **Uploaded** | Portal đã nhận bundle và tạo deployment | Chưa |
| **Validated** | Bundle đã vượt qua validation | Chưa, nếu deployment đang chờ publish thủ công |
| **Published** | Portal đã hoàn tất công bố lên Maven Central | Có; vẫn nên kiểm tra consumer sau đó |

Ví dụ, cấu hình mặc định của plugin có `autoPublish=false` và `waitUntil=validated`. Khi Maven báo `BUILD SUCCESS`, có thể deployment đã upload và validation thành công, nhưng vẫn đang chờ người dùng bấm **Publish** trong Portal. Không được báo release hoàn tất chỉ dựa trên dòng `BUILD SUCCESS`.

### Cấu hình waitUntil

Plugin hỗ trợ các giá trị:

| Giá trị | Plugin chờ tới khi | Lỗi nào được phản ánh trong kết quả console? |
| --- | --- | --- |
| `uploaded` | Bundle được upload lên Central | Lỗi upload; validation phải kiểm tra riêng |
| `validated` | Bundle đã upload và validation hoàn tất | Lỗi upload và validation |
| `published` | Bundle đã upload, validation và publish | Lỗi upload, validation hoặc publish |

`waitUntil` mặc định là `validated`. Để dùng `waitUntil=published`, phải bật `autoPublish=true`; plugin sẽ chờ quá trình publish hoàn tất:

~~~xml
<configuration>
    <publishingServerId>central</publishingServerId>
    <deploymentName>${project.artifactId}-${project.version}</deploymentName>
    <autoPublish>true</autoPublish>
    <waitUntil>published</waitUntil>
</configuration>
~~~

Chỉ bật tự động publish khi chính sách phát hành cho phép. Nếu cần người duyệt release, giữ chế độ thủ công và coi `VALIDATED` là mốc chờ phê duyệt, không phải mốc đã phát hành.

### Thời gian chờ và timeout

Plugin có các cấu hình `waitMaxTime` và `waitPollingInterval`:

- `waitMaxTime` là thời gian tối đa chờ một trạng thái; mặc định 1800 giây.
- `waitPollingInterval` là khoảng cách giữa các lần kiểm tra; mặc định 5 giây.

Nếu job bị hủy hoặc hết thời gian chờ, **không suy luận rằng deployment đã thất bại hoặc bị xóa**. Lấy deployment ID từ log đã lưu rồi truy vấn trạng thái hiện tại qua API/Portal.

## 4. Các trạng thái deployment trong Portal

Publisher API trả về trường `deploymentState`. Các trạng thái được tài liệu Sonatype mô tả:

| Trạng thái | Ý nghĩa | Hành động tiếp theo |
| --- | --- | --- |
| `PENDING` | Bundle đã upload và đang chờ validation service xử lý | Chờ và truy vấn lại |
| `VALIDATING` | Portal đang kiểm tra bundle | Chờ kết quả validation |
| `VALIDATED` | Validation thành công, chờ người dùng publish nếu dùng `USER_MANAGED` | Kiểm tra release record và thực hiện Publish theo quy trình duyệt |
| `PUBLISHING` | Deployment đã được publish thủ công/tự động và đang được chuyển lên Maven Central | Chờ tới trạng thái cuối |
| `PUBLISHED` | Deployment đã được công bố thành công lên Maven Central | Lưu kết quả và kiểm tra consumer |
| `FAILED` | Deployment gặp lỗi; response có thể có trường `errors` | Đọc lỗi, giữ ID và log để điều tra |

Không phải mọi trạng thái đều là kết quả cuối. `PENDING`, `VALIDATING` và `PUBLISHING` cho biết công việc vẫn đang diễn ra. `VALIDATED` là trạng thái chờ publish trong luồng `USER_MANAGED`; `PUBLISHED` mới xác nhận công bố thành công.

### Mô hình trạng thái

~~~mermaid
stateDiagram-v2
    [*] --> PENDING: Upload bundle
    PENDING --> VALIDATING
    VALIDATING --> VALIDATED: Validation đạt
    VALIDATING --> FAILED: Validation lỗi
    VALIDATED --> PUBLISHING: Publish thủ công hoặc tự động
    PUBLISHING --> PUBLISHED: Công bố thành công
    PUBLISHING --> FAILED: Publish lỗi
~~~

Nếu trạng thái là `FAILED`, response API có thể kèm chi tiết lỗi. Lưu thông tin lỗi liên quan deployment vào release record hoặc hệ thống log có kiểm soát; không đưa credentials hay Authorization header vào bản ghi.

## 5. Truy vấn trạng thái bằng Publisher API

Sau khi upload, API trả về deployment ID. Dùng ID đó để gọi:

~~~text
POST https://central.sonatype.com/api/v1/publisher/status?id=<deploymentId>
~~~

Request cần Portal user token trong HTTP header:

~~~http
Authorization: Bearer <BASE64(username:password)>
~~~

Token phải được lấy từ secret store. Không đặt giá trị thật vào ví dụ, source code, log hoặc tài liệu release.

Ví dụ response:

~~~json
{
  "deploymentId": "9590fb21-a026-4451-9722-a7216b258f4d",
  "deploymentName": "telemetry-core-1.5.0",
  "deploymentState": "PUBLISHED",
  "purls": [
    "pkg:maven/com.example/telemetry-core@1.5.0"
  ]
}
~~~

Đây là response giả định. Những trường quan trọng:

- `deploymentId`: mã định danh cần lưu và dùng cho các lần đối chiếu.
- `deploymentName`: tên dễ đọc của lần triển khai.
- `deploymentState`: trạng thái hiện tại.
- `purls`: danh sách Package URL của component trong deployment.
- `errors`: thông tin lỗi bổ sung khi deployment thất bại, nếu response cung cấp.

Một deployment có thể chứa nhiều component, vì vậy cần lưu toàn bộ danh sách PURL thay vì chỉ giữ một GAV đại diện.

### Ví dụ truy vấn bằng curl

Giả sử CI đã cung cấp biến môi trường `CENTRAL_AUTH_HEADER` chứa giá trị Bearer header:

~~~bash
DEPLOYMENT_ID="9590fb21-a026-4451-9722-a7216b258f4d"

curl --fail-with-body --silent --show-error \
  --request POST \
  --header "Authorization: ${CENTRAL_AUTH_HEADER}" \
  "https://central.sonatype.com/api/v1/publisher/status?id=${DEPLOYMENT_ID}" \
  | jq .
~~~

UUID ở ví dụ chỉ để minh họa. Không bật `curl -v` trong job có credentials vì verbose output có thể ghi header xác thực. Nếu không có `jq`, lưu response JSON nguyên vẹn vào file release record rồi dùng công cụ JSON phù hợp để đọc.

## 6. Khi nào cần publish thủ công?

Nếu upload dùng `publishingType=USER_MANAGED` (mặc định của Publisher API) hoặc Maven plugin để `autoPublish=false`, deployment có thể dừng ở `VALIDATED`.

Trình tự:

1. Lấy deployment ID từ Maven log hoặc response upload.
2. Gọi status endpoint để xác nhận `deploymentState=VALIDATED`.
3. Kiểm tra deployment name, PURL/GAV, kết quả validation và nội dung bundle.
4. Người có thẩm quyền mở Central Publisher Portal và chọn Publish cho deployment đúng ID/name.
5. Theo dõi tới `PUBLISHING`, sau đó `PUBLISHED`.
6. Cập nhật release record với trạng thái cuối và thời điểm quan sát.

Publisher API cũng hỗ trợ thao tác publish cho deployment đã `VALIDATED` bằng:

~~~text
POST https://central.sonatype.com/api/v1/publisher/deployment/<deploymentId>
~~~

Thao tác này có thể công bố deployment. Chỉ gọi khi release đã được duyệt và đúng deployment cần phát hành; không dùng endpoint publish như một bước thử nghiệm.

Nếu deployment được gửi với `AUTOMATIC`, Portal tự tiếp tục publish sau khi validation đạt. Dù vậy, vẫn cần kiểm tra trạng thái cuối và lưu deployment ID.

## 7. Lưu deployment ID thành release record

Không nên chỉ để deployment ID trong console output của một job CI ngắn hạn. Log có thể hết hạn, bị xoay vòng hoặc không còn quyền truy cập khi cần audit. Hãy lưu một **release record** cùng metadata của lần phát hành.

Ví dụ file JSON:

~~~json
{
  "service": "DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL",
  "gav": [
    "com.example:telemetry-core:1.5.0"
  ],
  "deploymentName": "telemetry-core-1.5.0",
  "deploymentId": "9590fb21-a026-4451-9722-a7216b258f4d",
  "publishingType": "USER_MANAGED",
  "gitTag": "v1.5.0",
  "gitCommit": "<commit-sha>",
  "ciRun": "<ci-run-url-or-id>",
  "bundleFile": "central-bundle.zip",
  "bundleSha256": "<sha256-of-exact-uploaded-bundle>",
  "uploadedAt": "<UTC-timestamp>",
  "lastObservedState": "VALIDATED",
  "purls": [
    "pkg:maven/com.example/telemetry-core@1.5.0"
  ]
}
~~~

Đây là mẫu minh họa; thay placeholder bằng dữ liệu thật của release. Nếu bundle có nhiều GAV, đưa tất cả vào danh sách `gav` và lưu toàn bộ `purls` từ response status.

### Các trường nên lưu

| Trường | Mục đích đối chiếu |
| --- | --- |
| `deploymentId` | Khóa truy vấn deployment qua API |
| `deploymentName` | Tìm nhanh bằng giao diện Portal |
| GAV/PURL | Xác định component được công bố |
| `gitTag`, `gitCommit` | Xác định chính xác mã nguồn |
| CI run URL/ID | Truy lại log, test và người thực hiện |
| Bundle filename và SHA-256 | Xác định đúng archive đã upload |
| Thời điểm upload | Hỗ trợ điều tra khi không còn deployment history |
| `publishingType` | Biết deployment cần publish thủ công hay tự động |
| `lastObservedState` và timestamp | Ghi lại trạng thái gần nhất đã xác nhận |
| PURL/central path | Liên kết deployment với package đã publish |

**Không lưu** Portal username/password, Bearer token, private key hoặc passphrase trong release record. Deployment ID không phải token xác thực, nhưng vẫn nên giữ trong hệ thống hồ sơ release có quyền truy cập và lịch sử thay đổi.

### Nơi lưu phù hợp

- CI artifact có thời hạn lưu đủ dài theo chính sách release.
- Release manifest được đính kèm GitHub/GitLab release.
- Hệ thống quản lý thay đổi hoặc release register của tổ chức.
- Kho lưu trữ audit có versioning và quyền truy cập phù hợp.

Không chỉ lưu trong workspace tạm của runner hoặc trong một file log sẽ bị xóa sau khi job hoàn tất.

## 8. Tự động trích deployment ID từ Maven log

Plugin in dòng upload có trường `deploymentId`. Pipeline có thể thu log Maven, tìm UUID trong dòng này và ghi vào release record. Khi tự động hóa, cần:

1. Chỉ chấp nhận đúng một deployment ID cho một lần chạy publish dự kiến.
2. Xác minh chuỗi ID có định dạng UUID.
3. Ghi ID cùng deployment name, GAV và CI run.
4. Nếu không tìm thấy hoặc có nhiều ID, dừng bước tạo release record và yêu cầu kiểm tra log; không tự chọn ID bất kỳ.
5. Giữ log gốc trong nơi có quyền truy cập phù hợp, nhưng không đưa token hoặc secret vào log.

Ví dụ trích bằng PowerShell sau khi lệnh Maven đã ghi log vào file:

~~~powershell
$logText = Get-Content -LiteralPath ".\maven-publish.log" -Raw
$pattern = 'deploymentId:\s*([0-9a-fA-F]{8}-(?:[0-9a-fA-F]{4}-){3}[0-9a-fA-F]{12})'
$idMatches = [regex]::Matches($logText, $pattern)

if ($idMatches.Count -ne 1) {
    throw "Expected exactly one deployment ID in Maven publish log."
}

$deploymentId = $idMatches[0].Groups[1].Value
Write-Output "Deployment ID captured."
~~~

Đoạn mã chỉ in thông báo đã thu được ID, không in giá trị xác thực. Trong pipeline thực tế, ghi `$deploymentId` vào JSON release record cùng các trường GAV, commit và CI run. Nếu một lần chạy multi-module tạo nhiều deployment, cần ghi một record cho từng ID thay vì giả định chỉ có một.

Có thể tạo một record tối giản bằng PowerShell:

~~~powershell
$record = [ordered]@{
    gav = @("com.example:telemetry-core:1.5.0")
    deploymentName = "telemetry-core-1.5.0"
    deploymentId = $deploymentId
    gitTag = "v1.5.0"
    gitCommit = "<commit-sha>"
    ciRun = "<ci-run-url-or-id>"
    lastObservedState = "UPLOADED"
}

$record | ConvertTo-Json -Depth 5 |
    Set-Content -LiteralPath ".\deployment-record.json" -Encoding UTF8
~~~

Thay các placeholder bằng giá trị của pipeline. Sau khi truy vấn API, cập nhật `lastObservedState` và bổ sung `purls`, `observedAt`; lưu file JSON như CI artifact hoặc release manifest theo chính sách lưu trữ.

## 9. Đối chiếu deployment bằng API sau khi có ID

Khi đã lưu ID, có thể dùng lại trong các tình huống:

- CI job bị hủy sau upload và không biết Portal đã validation hay chưa.
- Người phát hành cần xác nhận deployment đã được publish sau thao tác thủ công.
- Consumer test báo không resolve được artifact và nhóm cần biết Portal đang ở trạng thái nào.
- Cần nối GAV với bundle checksum, commit và pipeline tạo ra release.
- Nhóm audit cần chứng minh release nào được gửi và kết quả xử lý ra sao.

Quy trình đối chiếu:

~~~mermaid
flowchart TD
    A["Release record chứa deployment ID"] --> B["POST /publisher/status?id=..."]
    B --> C["Đọc deploymentState và PURLs"]
    C --> D{"Trạng thái"}
    D -->|PENDING / VALIDATING| E["Chờ và truy vấn lại"]
    E --> B
    D -->|VALIDATED| F["Kiểm tra và chờ Publish/duyệt"]
    F --> G["Publish theo chính sách"]
    G --> B
    D -->|PUBLISHING| H["Chờ Portal hoàn tất"]
    H --> B
    D -->|PUBLISHED| I["Lưu trạng thái cuối, kiểm tra consumer"]
    D -->|FAILED| J["Lưu errors, log và điều tra"]
~~~

Mỗi lần truy vấn, cập nhật `lastObservedState` và `observedAt` vào release record. Không ghi đè lịch sử trạng thái cũ nếu tổ chức cần audit tiến trình; có thể lưu một danh sách sự kiện gồm timestamp, state và error summary.

### Nếu deployment ID bị thất lạc

Có thể tìm trong:

1. Log CI đã lưu.
2. Release record hoặc artifact manifest.
3. Trang Deployments của Central Publisher Portal, dùng deployment name và thời điểm upload để thu hẹp kết quả.
4. Publisher API deployments listing nếu client đang dùng API và có thể đối chiếu các trường trả về.

Không ghép ID từ GAV hoặc tự tạo UUID. Deployment ID do Portal sinh.

Sonatype tự dọn deployment history cũ hơn **90 ngày** khỏi danh sách Portal. Nếu cần tra cứu một deployment cũ để audit, Sonatype hướng dẫn liên hệ Central Support và cung cấp deployment ID; nếu không còn ID thì cung cấp thời điểm deployment. Đây là lý do cần lưu ID và timestamp trong hệ thống hồ sơ của tổ chức ngay khi upload thành công.

## 10. Xử lý lỗi và tình huống bất thường

| Tình huống | Diễn giải | Cách xử lý |
| --- | --- | --- |
| Maven báo upload thành công nhưng không thấy `deploymentId` | Log bị cắt, lọc mất dòng hoặc plugin output không được lưu | Kiểm tra log đầy đủ, Portal Deployments và release run |
| `BUILD SUCCESS` nhưng trạng thái chỉ `VALIDATED` | Plugin chờ tới validation; publish thủ công còn đang chờ | Kiểm tra `autoPublish` và thực hiện Publish sau phê duyệt |
| CI timeout khi plugin đang chờ | Job dừng chờ, deployment có thể vẫn tiếp tục ở Portal | Dùng deployment ID đã ghi để truy vấn trạng thái |
| API status trả `PENDING`/`VALIDATING` | Portal đang xử lý | Chờ một khoảng hợp lý rồi truy vấn lại |
| API status trả `FAILED` | Validation hoặc publish có lỗi | Lưu `errors`, deployment ID, bundle checksum và log; không xóa deployment nếu cần hỗ trợ |
| API trả 401 | Token thiếu/sai/hết hạn | Kiểm tra Portal user token và secret store; không ghi token vào log |
| API trả 403 | Tài khoản không có quyền hoặc namespace chưa hợp lệ | Kiểm tra quyền namespace và tài khoản publisher |
| API status trả 404 | ID sai, không thuộc tài khoản hoặc deployment history không còn | Kiểm tra ID, tài khoản, thời điểm; xem chính sách lưu lịch sử |
| Deployment đã `PUBLISHED` nhưng consumer chưa resolve | Có thể còn độ trễ phân phối/index, sai GAV hoặc cấu hình repository | Kiểm tra PURL, central path, tọa độ và thử consumer độc lập |
| Có nhiều ID trong log multi-module | Một lần build có thể tạo nhiều deployment hoặc log gộp nhiều lượt | Tạo mapping rõ từng ID với GAV, tên deployment và run |

### Không xóa deployment FAILED khi cần hỗ trợ

Publisher API cho phép drop deployment ở trạng thái `VALIDATED` hoặc `FAILED`. Tuy nhiên, nếu đang yêu cầu Sonatype hỗ trợ một deployment thất bại, tài liệu API khuyến cáo **không drop deployment đó**, vì các file liên quan có thể hữu ích cho việc điều tra.

Chỉ drop deployment khi đã xác định không cần giữ dữ liệu phục vụ hỗ trợ/audit và thao tác được người có thẩm quyền chấp thuận.

## 11. Tình huống thực hành: một release Maven có thể truy vết

Nhóm chuẩn bị phát hành `com.example:telemetry-core:1.5.0` từ Git tag `v1.5.0`.

1. CI checkout đúng tag và ghi lại commit SHA.
2. Maven chạy `clean deploy` với `central-publishing-maven-plugin`; `deploymentName` có GAV và CI run.
3. Plugin in dòng upload thành công kèm `deploymentId`. CI trích ID, xác minh UUID và ghi vào release record.
4. Plugin chờ `validated`; nếu validation đạt và cấu hình manual, release record ghi trạng thái `VALIDATED`.
5. Người phát hành kiểm tra deployment trong Portal và bấm Publish.
6. CI hoặc một job hậu kiểm dùng deployment ID gọi Publisher API status cho tới `PUBLISHED`.
7. Release record được cập nhật `PUBLISHED`, lưu PURLs, thời điểm xác nhận và URL CI.
8. Consumer Maven/Gradle độc lập resolve GAV, chạy test API và ghi kết quả kiểm chứng.

Ví dụ release record sau publish:

~~~json
{
  "gav": ["com.example:telemetry-core:1.5.0"],
  "deploymentName": "telemetry-core-1.5.0",
  "deploymentId": "9590fb21-a026-4451-9722-a7216b258f4d",
  "gitTag": "v1.5.0",
  "gitCommit": "<commit-sha>",
  "ciRun": "<ci-run-url-or-id>",
  "lastObservedState": "PUBLISHED",
  "observedAt": "<UTC-timestamp>",
  "purls": ["pkg:maven/com.example/telemetry-core@1.5.0"]
}
~~~

Khi có sự cố nhiều tháng sau, nhóm có thể tìm lại release bằng GAV, xác định commit nguồn, mở CI run, lấy deployment ID và hỏi trạng thái/chi tiết từ Sonatype. Record này cũng giúp phân biệt một lần upload bị lỗi với một release đã được công bố thành công.

## 12. Bài tập tự kiểm tra

**Câu 1.** Maven log ghi `Uploaded bundle successfully` và `deploymentId`. Điều này chứng minh điều gì?

*Đáp án:* Portal đã nhận bundle và tạo deployment. Chưa chứng minh validation hoặc publish đã hoàn tất.

**Câu 2.** Plugin kết thúc với `BUILD SUCCESS`, `autoPublish=false`, `waitUntil=validated`. Release đã công khai chưa?

*Đáp án:* Chưa. Deployment đã validation và đang chờ người dùng Publish.

**Câu 3.** Trường nào trong status response cho biết kết quả hiện tại?

*Đáp án:* `deploymentState`; cần đọc cùng `deploymentId`, `purls` và `errors` nếu có.

**Câu 4.** Vì sao không thể dùng GAV thay deployment ID để truy vấn status?

*Đáp án:* API status nhận deployment ID. GAV định danh component; deployment ID định danh một lần upload cụ thể.

**Câu 5.** Tại sao cần lưu deployment ID ngoài Portal?

*Đáp án:* Portal dọn deployment history cũ hơn 90 ngày. ID và thời điểm upload giúp audit và hỗ trợ truy vết về sau.

**Câu 6.** Một deployment có ba PURL. Release record nên lưu bao nhiêu?

*Đáp án:* Lưu cả ba PURL và mapping với các GAV; không chỉ lưu một component đại diện.

**Câu 7.** Khi deployment FAILED và nhóm đang mở ticket với Sonatype, có nên drop deployment ngay không?

*Đáp án:* Không. Giữ deployment để Sonatype có thể kiểm tra file liên quan; chỉ drop khi đã xác định không cần hỗ trợ/audit.

## 13. Tài liệu tham khảo chính thức

- Sonatype Central — Publishing by Using the Maven Plugin: https://central.sonatype.org/publish/publish-portal-maven/
- Sonatype Central — Publishing by Using the Portal Publisher API: https://central.sonatype.org/publish/publish-portal-api/
- Sonatype Central — What Happened to My Deployments?: https://central.sonatype.org/faq/what-happened-to-my-deployments/
- Sonatype Central — Maven Central Publishing Plugin: https://central.sonatype.org/artifact/org.sonatype.central/central-publishing-maven-plugin/

**Điều cần ghi nhớ:** Deployment ID được Portal cấp khi bundle được upload thành công. Maven plugin hiển thị ID trong log; Publisher API upload trả ID và endpoint status dùng ID đó để lấy `deploymentState`, PURL và lỗi. Hãy lưu ID cùng GAV, Git commit/tag, CI run, bundle checksum và thời điểm upload trong release record bên ngoài Portal. `BUILD SUCCESS` hoặc `VALIDATED` chưa đồng nghĩa release đã công khai; chỉ xác nhận hoàn tất khi trạng thái là `PUBLISHED` và consumer độc lập resolve được artifact.
