# Thử tải lên lại khi chưa kiểm tra deployment trước có được tiếp nhận hay không

## 1. Tình huống: client báo lỗi nhưng server có thể đã nhận bundle

Một pipeline build thư viện JVM, tạo bundle và gửi request upload lên Central Publisher Portal. Sau khi gửi gần hết dữ liệu, kết nối bị reset, runner timeout hoặc job bị hủy. Log chỉ cho thấy lệnh curl/Maven/Gradle thất bại; deployment ID không được ghi vào output.

Phản ứng thường gặp là chạy lại ngay bước upload. Đây là một sai lầm nguy hiểm vì lỗi ở client không chứng minh request chưa được Portal tiếp nhận. Server có thể đã lưu bundle và tạo deployment, nhưng response chứa deployment ID bị mất trên đường về.

Nếu gửi lại cùng bundle, pipeline có thể tạo thêm deployment cho cùng một release candidate. Hai deployment có thể cùng được validation, cùng chờ publish hoặc cùng được publish tự động nếu request dùng automatic publishing. Người vận hành sau đó khó xác định deployment nào là bản chuẩn.

Trong Central Publisher API, upload bundle là một request POST tới /api/v1/publisher/upload. Khi upload được chấp nhận, Portal trả HTTP 201 và deployment ID. ID này được dùng để tra trạng thái, publish hoặc drop deployment. Tài liệu API không mô tả một Idempotency-Key hay cam kết tự khử trùng lặp khi client gửi lại cùng bundle. Vì vậy, không được coi thao tác upload là idempotent. [Sonatype — Portal Publisher API](https://central.sonatype.org/publish/publish-portal-api/).

Bài học này tập trung vào một quy tắc vận hành: **khi kết quả upload chưa rõ, phải đối soát deployment trước khi gửi request upload mới.**

Sau bài học, người học có thể:

1. Phân biệt upload bị từ chối với upload có kết quả không xác định.
2. Tạo release identity để liên kết bundle, GAV, CI run và deployment.
3. Tra deployment hiện có bằng Portal UI hoặc Publisher API.
4. Quyết định tiếp tục polling, chờ approval, publish, giữ FAILED để điều tra hay upload lại.
5. Thiết kế CI không retry mù sau timeout hoặc HTTP 5xx.
6. Tránh publish hai lần cùng một GAV và giữ bằng chứng audit.

## 2. Vì sao retry ngay sau timeout không an toàn?

### 2.1. Mất response không đồng nghĩa mất request

Một lần upload có hai chiều độc lập:

- **Request:** runner gửi bundle qua mạng tới Portal.
- **Response:** Portal trả HTTP status và deployment ID về runner.

Kết nối có thể hỏng sau khi server đã nhận và xử lý request nhưng trước khi runner nhận được response. Log ở phía client khi đó không đủ để xác định server đã tạo deployment hay chưa.

Ví dụ:

1. Runner gửi bundle report-core-1.4.0.zip.
2. Portal nhận bundle và tạo deployment D-123.
3. Portal gửi HTTP 201 cùng ID D-123.
4. Proxy hoặc runner mất kết nối trước khi lưu response.
5. Pipeline kết thúc với timeout.
6. Người vận hành chạy lại upload và Portal có thể tạo deployment thứ hai D-456.

Ở bước 5, client không biết D-123 đã tồn tại. Retry không kiểm tra sẽ biến một kết quả mơ hồ thành hai lần gửi.

### 2.2. POST upload không có bảo đảm exactly-once trong tài liệu API

Tài liệu Portal mô tả POST upload nhận một bundle và trả về deployment ID khi được chấp nhận. Nó cũng mô tả các API list deployments và status theo deployment ID. Tài liệu không công bố cơ chế idempotency key để cùng một lần gửi có thể retry an toàn sau khi response bị mất.

Do đó:

- Không giả định cùng file name hoặc cùng deployment name sẽ được deduplicated.
- Không giả định cùng SHA-256 sẽ khiến Portal trả lại deployment ID cũ.
- Không giả định HTTP client tự retry POST là an toàn.
- Không coi việc runner chưa ghi được deployment ID là bằng chứng deployment chưa tồn tại.

Tên deployment là nhãn dễ đọc để người vận hành nhận diện. Nó hỗ trợ đối soát, nhưng không phải khóa idempotency.

### 2.3. Có thể tạo hai deployment cho cùng GAV

Hai bundle giống nhau hoặc gần giống nhau có thể được gửi thành hai deployment record riêng. Điều này tạo ra các rủi ro:

- Reviewer có thể publish nhầm deployment.
- Một deployment có thể VALIDATED trong khi deployment còn lại vẫn VALIDATING.
- Một job automatic có thể tiếp tục publish trong lúc operator đang xử lý job khác.
- Log CI ghi deployment ID khác nhau cho cùng một version.
- Nếu một deployment đã PUBLISHED, Maven Central không cho ghi đè nội dung của cùng release version.

Central Publisher Portal không phải kho staging để cập nhật nội dung của một release đã công bố. Nếu artifact đã PUBLISHED nhưng phát hiện sai, cần phát hành version mới theo chính sách versioning. [Sonatype — Central Publisher Portal Guide](https://central.sonatype.org/publish/publish-portal-guide/).

## 3. Phân loại kết quả upload trước khi quyết định retry

| Kết quả phía client | Điều có thể kết luận | Hành động |
| --- | --- | --- |
| Nhận HTTP 201 và deployment ID | Portal đã chấp nhận upload và trả ID | Lưu ID bền vững rồi tra status theo ID |
| Kết nối lỗi trước khi gửi request body | Có thể request chưa đến Portal | Xác nhận log/network; nếu chắc chắn chưa gửi thì có thể thử lại |
| Request body đã gửi nhưng response timeout/mất kết nối | Kết quả không xác định | Dừng retry, đối soát deployment trước |
| HTTP 502/503/504 hoặc lỗi gateway sau khi gửi body | Có thể backend đã xử lý trước khi gateway lỗi | Đối soát Portal/API trước khi upload lại |
| HTTP 400/401/403 có response rõ ràng | Request thường bị từ chối do payload, xác thực hoặc quyền | Sửa nguyên nhân; không lặp lại nguyên request |
| HTTP 413 | Bundle vượt giới hạn request/upload | Kiểm tra kích thước và cách đóng bundle |
| HTTP 429 | Request vượt giới hạn tần suất hoặc quota | Tôn trọng thời gian chờ/chính sách; kiểm tra deployment trước khi gửi lại nếu request đã được gửi |
| CI bị hủy sau khi upload nhưng trước khi lưu ID | Không biết upload đã được tiếp nhận hay chưa | Dùng deployment name, GAV và thời điểm để tìm deployment |
| Plugin báo timeout khi chờ validation | Upload có thể đã thành công; bước chờ trạng thái hết thời gian | Kiểm tra Portal và tiếp tục theo dõi deployment hiện có |

Không phải mọi lỗi HTTP đều có cùng ý nghĩa. Nếu server trả response 4xx rõ ràng, xử lý nguyên nhân tương ứng. Với timeout, mất response hoặc gateway 5xx sau khi gửi dữ liệu, hãy coi trạng thái là **unknown** cho tới khi đã đối soát.

## 4. Chuẩn bị release identity trước khi upload

Muốn tìm đúng deployment sau timeout, pipeline cần tạo thông tin đối soát trước khi gửi bundle.

### 4.1. Lưu thông tin candidate

Một release record tối thiểu nên chứa:

| Trường | Ví dụ | Mục đích |
| --- | --- | --- |
| GAV | com.example:report-core:1.4.0 | Xác định component/version |
| Bundle name | report-core-1.4.0 | Tìm deployment trong Portal |
| Bundle SHA-256 | Hash của ZIP trước upload | Phân biệt bundle nào đã gửi |
| CI run ID | release-1842 | Liên kết deployment với pipeline |
| Run attempt | 1 | Phân biệt lần chạy lại cùng workflow |
| Git commit | SHA của source đã build | Xác định nội dung source |
| Trigger | Tag hoặc manual request | Truy vết lý do phát hành |
| Publishing type | USER_MANAGED hoặc AUTOMATIC | Xác định luồng publish |
| Upload start time | UTC timestamp | Khoanh vùng deployment theo thời gian |
| Deployment ID | UUID do Portal trả về | Tra cứu và điều khiển deployment |
| Deployment state | PENDING đến PUBLISHED/FAILED | Xác định bước tiếp theo |

Với multi-module release, ghi toàn bộ GAV hoặc PURL của các component trong bundle. Không chỉ dựa vào tên một module nếu bundle chứa nhiều artifact.

### 4.2. Đặt deployment name có thể đối soát

Portal cho phép truyền query parameter name để đặt tên dễ đọc cho deployment. Hãy đưa vào tên:

- Tên project hoặc release train.
- Version release.
- CI run ID hoặc change request ID.

Ví dụ:

```text
report-core-1.4.0-run-1842
platform-libraries-2026.11.30-run-1842
```

Không đưa token, password, private repository URL hoặc thông tin nhạy cảm vào deployment name. Tên chỉ là nhãn đối soát; vẫn phải kiểm tra GAV, thời điểm và trạng thái.

### 4.3. Tính checksum trước upload

Linux/macOS:

```bash
sha256sum central-bundle.zip
```

Windows PowerShell:

```powershell
Get-FileHash .\central-bundle.zip -Algorithm SHA256
```

Lưu hash cùng release record trước khi gửi request. Hash giúp xác nhận file local mà pipeline định gửi; nó không tự chứng minh Portal đã nhận file. Nếu API/Portal không cung cấp hash bundle để đối chiếu, dùng deployment name, GAV, PURL, timestamp và CI log để xác định candidate.

## 5. Quy trình upload an toàn

### 5.1. Chặn hai pipeline phát hành cùng GAV chạy đồng thời

Thiết lập concurrency/lock ở CI theo project và version. Ví dụ GitHub Actions:

```yaml
concurrency:
  group: maven-central-report-core-1.4.0
  cancel-in-progress: false
```

Trong hệ thống nhiều repository hoặc nhiều workflow, dùng một cơ chế lock chung hoặc release coordinator để tránh hai pipeline độc lập cùng upload một GAV.

Concurrency chỉ ngăn các job cùng chạy song song theo cùng key. Nó không giải quyết một deployment đã được nhận trong lần chạy trước, cũng không thay thế bước reconciliation sau timeout.

### 5.2. Kiểm tra trước khi gửi

Trước upload:

1. Xác nhận GAV và version release.
2. Xác nhận namespace thuộc tài khoản Portal.
3. Xác nhận bundle đã được tạo đầy đủ và có thể giải nén.
4. Kiểm tra POM, JAR, Sources, Javadoc, checksum và signature.
5. Tính SHA-256 và lưu release record.
6. Kiểm tra Portal có deployment trước đó cho cùng candidate không.
7. Ghi deployment name có run ID.
8. Chọn USER_MANAGED trong pilot hoặc khi cần approval; chỉ dùng AUTOMATIC khi policy cho phép.

### 5.3. Upload và lưu ID ngay lập tức

Ví dụ dùng Portal Publisher API:

```bash
curl --request POST \
  --header "Authorization: Bearer $PORTAL_BEARER" \
  --form "bundle=@central-bundle.zip" \
  "https://central.sonatype.com/api/v1/publisher/upload?name=report-core-1.4.0-run-1842&publishingType=USER_MANAGED"
```

Khi upload được chấp nhận, response thành công là HTTP 201 và body chứa deployment ID. Hãy ghi ID vào release record ngay sau khi nhận được, trước khi chạy bước polling hoặc bước publish. [Sonatype — Uploading a Deployment Bundle](https://central.sonatype.org/publish/publish-portal-api/).

Không chỉ lưu ID trong biến môi trường của process. Lưu vào CI output/artifact hoặc hệ thống release record tồn tại sau khi job kết thúc. Không lưu token vào record.

## 6. Quy trình xử lý khi timeout hoặc mất response

Khi client không nhận được deployment ID, chuyển sang trạng thái nội bộ UPLOAD_OUTCOME_UNKNOWN. Không chạy lại upload ở nhánh xử lý lỗi.

### Bước 1 — Dừng retry tự động

- Dừng retry policy mặc định của HTTP client cho request POST upload.
- Không bấm lại job release trước khi kiểm tra Portal.
- Giữ nguyên bundle, SHA-256, log và CI run ID.
- Ghi thời điểm bắt đầu/kết thúc request theo UTC.
- Nếu request có thể đã gửi body, coi kết quả là chưa xác định.

### Bước 2 — Kiểm tra log và response đã lưu

Tìm trong:

- Log curl/Maven/Gradle quanh thời điểm upload.
- CI step output hoặc output variable.
- Artifact/log archive của job.
- Release record hoặc deployment ID được ghi trước khi job timeout.
- Reverse proxy/API gateway log nếu tổ chức quản lý lớp trung gian.

Nếu tìm thấy HTTP 201 và deployment ID, dùng ID đó để tra status. Không cần tìm deployment bằng tên nữa, trừ khi muốn xác minh chéo.

### Bước 3 — Liệt kê deployments của đúng tài khoản

Central Publisher API có endpoint:

```http
GET https://central.sonatype.com/api/v1/publisher/deployments
```

Endpoint này liệt kê deployments và hỗ trợ các bộ lọc tùy chọn theo API reference. Gửi request bằng Portal token của đúng publisher account:

```bash
curl --request GET \
  --header "Authorization: Bearer $PORTAL_BEARER" \
  "https://central.sonatype.com/api/v1/publisher/deployments"
```

Có thể kiểm tra cùng danh sách trong Central Publisher Portal, tab Deployments. Tìm theo deployment name, khoảng thời gian upload, account và component/GAV nếu response có PURL. Khi dùng filter, kiểm tra query parameter được hỗ trợ trong OpenAPI hiện hành; không tự đoán tên filter. [Central Publisher API reference](https://central.sonatype.com/api-doc).

### Bước 4 — Đối soát candidate

Không chọn deployment chỉ vì tên giống nhau. So sánh tối thiểu:

- Deployment name đã ghi trước upload.
- Thời điểm tạo gần với upload start time.
- Tài khoản publisher đúng.
- PURL/GAV của component khớp candidate.
- CI run ID hoặc mô tả nếu được đưa vào deployment name.
- Trạng thái hiện tại.

Nếu có nhiều deployment cùng khớp, dừng và điều tra. Không publish bất kỳ candidate nào cho tới khi xác định deployment đúng.

Nếu danh sách chưa hiển thị deployment ngay sau timeout, đợi một khoảng ngắn rồi truy vấn lại. Một lần tìm không thấy chưa đủ để chứng minh request chưa được tiếp nhận.

### Bước 5 — Tra trạng thái bằng deployment ID

Khi tìm được deployment ID, gọi:

```bash
curl --request POST \
  --header "Authorization: Bearer $PORTAL_BEARER" \
  "https://central.sonatype.com/api/v1/publisher/status?id=$DEPLOYMENT_ID"
```

Response status cung cấp deployment ID, deployment name, state, PURLs và trường errors nếu deployment thất bại. Dùng deployment ID để tiếp tục theo dõi; không upload lại bundle chỉ vì client cũ đã timeout. [Sonatype — Verify Status of the Deployment](https://central.sonatype.org/publish/publish-portal-api/).

### Bước 6 — Quyết định theo deployment state

| State | Diễn giải | Hành động |
| --- | --- | --- |
| PENDING | Portal đã tạo deployment và đang chờ validation | Tiếp tục polling cùng deployment ID |
| VALIDATING | Portal đang kiểm tra bundle | Chờ kết quả; không upload lại |
| VALIDATED | Bundle hợp lệ và đang chờ publish thủ công | Kiểm tra GAV/bundle, chờ approval rồi publish deployment này |
| PUBLISHING | Portal đang đồng bộ lên Maven Central | Tiếp tục polling; không gửi deployment thứ hai |
| PUBLISHED | Release đã được publish | Dừng upload, hậu kiểm artifact trên Maven Central |
| FAILED | Deployment đã được tạo nhưng validation/publish thất bại | Đọc errors, giữ bằng chứng, sửa bundle rồi quyết định tạo deployment mới |

FAILED không có nghĩa request upload chưa được tiếp nhận. Nó có nghĩa Portal đã có deployment record và quá trình xử lý thất bại. Nếu cần Sonatype Support điều tra, giữ deployment FAILED vì file và lỗi có thể cần cho hỗ trợ. Chỉ drop FAILED sau khi đã lưu bằng chứng và xác nhận không cần điều tra.

## 7. Nếu không tìm thấy deployment

Không thấy deployment trong lần truy vấn đầu tiên vẫn chưa đủ để retry. Kiểm tra theo thứ tự:

1. Đã dùng đúng Portal account/token chưa?
2. Có đang truy vấn nhầm môi trường hoặc endpoint không?
3. Deployment name trong request có đúng với release record không?
4. Có filter hoặc pagination nào làm bỏ sót kết quả không?
5. Khoảng thời gian tìm có bao gồm upload attempt không?
6. Log có chứng minh request body chưa từng được gửi không?
7. Có webhook, Portal UI hoặc API list nào cho thấy deployment đã được tạo không?

Nếu không có deployment sau nhiều lần đối soát hợp lý, log chứng minh request chưa gửi body hoặc kết nối thất bại trước khi gửi request, và không có bằng chứng server nhận request, có thể thực hiện một lần upload mới. Tạo run/attempt ID mới và tiếp tục theo dõi deployment ID.

Nếu không thể xác định request đã tới server hay chưa, giữ trạng thái unknown và chuyển cho release operator/Central Support với timestamp, deployment name, GAV, run ID và log đã loại bỏ credential. Không tạo deployment mới chỉ để thử xem có chạy được hay không.

Lưu ý: deployments hiển thị trong Portal được dọn sau 90 ngày. Đối với release cũ, dựa vào deployment ID đã lưu trong release record hoặc yêu cầu Central Support tra cứu; không dùng danh sách Portal như kho audit vĩnh viễn. [Sonatype — What Happened To My Deployments?](https://central.sonatype.org/faq/what-happened-to-my-deployments/).

## 8. Phân biệt upload, validation và publish

Một số lần retry sai xuất phát từ việc coi mọi trạng thái chưa PUBLISHED là upload thất bại.

| Giai đoạn | Bằng chứng | Có gửi bundle mới không? |
| --- | --- | --- |
| Chưa gửi request | Log chứng minh chưa có request body được gửi | Có thể gửi lần đầu |
| Upload accepted | HTTP 201 và deployment ID | Không |
| PENDING/VALIDATING | Deployment đã tồn tại, Portal đang xử lý | Không |
| VALIDATED | Validation đã thành công, đang chờ publish | Không; publish deployment hiện tại sau approval |
| PUBLISHING | Portal đang đưa artifact lên Central | Không |
| PUBLISHED | Artifact đã công bố | Không; release version bất biến |
| FAILED | Deployment có lỗi | Chỉ tạo deployment mới sau khi hiểu lỗi và sửa candidate |

Nếu publishingType=USER_MANAGED, deployment sau VALIDATED cần thao tác publish. Nếu publishingType=AUTOMATIC, Portal tự publish sau khi validation thành công. Trong cả hai trường hợp, một deployment đang VALIDATING hoặc PUBLISHING không cần upload lại.

Đối với release đã PUBLISHED, không thử gửi lại cùng GAV để sửa nội dung. Central yêu cầu component đã publish là bất biến; tạo version mới nếu cần sửa artifact.

## 9. Lỗi timeout khi dùng Central Publishing Maven Plugin

Central Publishing Maven Plugin có thể tạo bundle, upload và chờ một trạng thái deployment theo cấu hình. Mặc định autoPublish là false và waitUntil mặc định là validated. Plugin cũng có waitMaxTime để giới hạn thời gian chờ.

Nếu lệnh Maven kết thúc vì timeout trong giai đoạn chờ:

1. Kiểm tra log trước lỗi timeout để tìm deployment name/ID nếu plugin đã in ra.
2. Mở Portal Deployments và tìm deployment theo name, version và thời gian.
3. Nếu có ID, tra status hoặc tiếp tục theo dõi trong Portal.
4. Nếu state VALIDATED, thực hiện approval/publish theo quy trình.
5. Nếu state PUBLISHED, chạy hậu kiểm và đánh dấu release hoàn tất.
6. Chỉ tạo deployment mới nếu deployment trước FAILED hoặc không được tiếp nhận và đã xác minh rõ.

Không chạy lại mvn deploy chỉ vì Maven process hết thời gian chờ. Timeout ở bước wait không đồng nghĩa upload thất bại.

Ví dụ cấu hình đợi đến khi publish:

```xml
<plugin>
  <groupId>org.sonatype.central</groupId>
  <artifactId>central-publishing-maven-plugin</artifactId>
  <version>0.12.0</version>
  <extensions>true</extensions>
  <configuration>
    <publishingServerId>central</publishingServerId>
    <autoPublish>true</autoPublish>
    <waitUntil>published</waitUntil>
  </configuration>
</plugin>
```

waitUntil=published yêu cầu plugin chờ đến khi deployment đã upload, validation và publish. Nếu wait hết thời gian, vẫn phải kiểm tra Portal state trước khi chạy lại lệnh deploy. Kiểm tra version plugin và cấu hình hiện hành trong tài liệu Sonatype. [Sonatype — Maven Publishing Plugin](https://central.sonatype.org/publish/publish-portal-maven/).

## 10. Webhook không phải nguồn sự thật duy nhất

Central Publisher Portal hỗ trợ webhook thông báo deployment state. Webhook có thể giúp CI hoặc hệ thống release nhận biết deployment đã VALIDATED, PUBLISHING, PUBLISHED hoặc FAILED.

Tuy nhiên, tài liệu Sonatype nêu rõ có trường hợp webhook PUBLISHED bị gửi trùng hoặc không được gửi, tùy điều kiện publish. Vì vậy:

- Xem webhook là tín hiệu để kích hoạt kiểm tra.
- Lưu deployment ID trong webhook payload.
- Khi nhận webhook, gọi API status để xác nhận state hiện tại.
- Có cơ chế polling/reconciliation nếu webhook bị mất.
- Không publish lại hoặc upload lại chỉ vì chưa nhận webhook.

Webhook trùng cũng không có nghĩa có hai deployment; webhook thiếu cũng không có nghĩa deployment thất bại. API status theo deployment ID mới là nơi xác nhận trạng thái hiện tại. [Sonatype — Webhook request details](https://central.sonatype.org/publish/publish-portal-guide/).

## 11. Ví dụ xử lý upload bằng Bash mà không retry mù

Đoạn shell sau minh họa cách phân biệt HTTP 201, lỗi truyền tải và các status HTTP khác. Nó không tự retry khi kết quả không rõ:

```bash
#!/usr/bin/env bash
set -euo pipefail

BUNDLE="central-bundle.zip"
DEPLOYMENT_NAME="report-core-1.4.0-run-1842"
UPLOAD_URL="https://central.sonatype.com/api/v1/publisher/upload"
RESPONSE_FILE="$(mktemp)"

cleanup() {
  rm -f "$RESPONSE_FILE"
}
trap cleanup EXIT

HTTP_CODE="000"
set +e
HTTP_CODE="$(curl --silent --show-error \
  --output "$RESPONSE_FILE" \
  --write-out '%{http_code}' \
  --request POST \
  --header "Authorization: Bearer $PORTAL_BEARER" \
  --form "bundle=@$BUNDLE" \
  "$UPLOAD_URL?name=$DEPLOYMENT_NAME&publishingType=USER_MANAGED")"
CURL_EXIT=$?
set -e

if [ "$CURL_EXIT" -ne 0 ] || [ "$HTTP_CODE" = "000" ]; then
  echo "Upload outcome unknown. Reconcile Portal deployments before retry."
  exit 20
fi

if [ "$HTTP_CODE" = "201" ]; then
  DEPLOYMENT_ID="$(tr -d '\r\n' < "$RESPONSE_FILE")"
  if [ -z "$DEPLOYMENT_ID" ]; then
    echo "HTTP 201 received but deployment ID is missing. Reconcile before retry."
    exit 21
  fi
  printf '%s\n' "$DEPLOYMENT_ID" > deployment-id.txt
  echo "Upload accepted. Deployment ID saved."
  exit 0
fi

case "$HTTP_CODE" in
  4*)
    echo "Portal returned HTTP $HTTP_CODE. Inspect response and fix request/permissions."
    ;;
  5*)
    echo "Portal/gateway returned HTTP $HTTP_CODE. Reconcile deployments before retry."
    ;;
  *)
    echo "Unexpected HTTP $HTTP_CODE. Inspect response and reconcile before retry."
    ;;
esac
exit 22
```

Đây là ví dụ kiểm soát luồng, không phải client hoàn chỉnh cho production. Trong production:

- Lưu deployment-id.txt vào CI artifact/output bền vững.
- Ghi bundle SHA-256, GAV, run ID và deployment name cùng ID.
- Kiểm tra response body và UUID format trước khi dùng ID.
- Không in nội dung header Authorization.
- Nếu API trả 5xx hoặc curl mất kết nối sau khi gửi body, gọi quy trình reconciliation.
- Không bật retry cho POST upload nếu chưa có cơ chế đối soát trạng thái.

## 12. Thiết kế retry policy cho CI

Một retry policy an toàn cần phân biệt thao tác có thể lặp lại và thao tác tạo side effect.

| Thao tác | Có thể retry tự động? | Điều kiện |
| --- | --- | --- |
| GET danh sách deployments | Có, với backoff | Cùng account/token, giới hạn tần suất |
| POST status theo deployment ID | Có, với backoff | Chỉ đọc trạng thái của ID đã biết |
| POST upload bundle | Không retry mù | Chỉ upload mới sau khi đối soát chứng minh lần trước chưa được tiếp nhận hoặc deployment trước đã FAILED và candidate đã được xử lý |
| POST publish deployment ID | Không gửi lặp mù | Đọc status trước; chỉ gọi khi state VALIDATED và đúng approval |
| DELETE deployment | Không retry mù | Chỉ khi state cho phép, đúng ID và đã lưu evidence |

Thiết lập exponential backoff cho thao tác đọc trạng thái, tránh polling liên tục. Ví dụ lịch 5, 10, 20, 40 giây có thể phù hợp với hệ thống nội bộ, nhưng phải tôn trọng rate limit và timeout policy của Portal. Không dùng lịch polling để thay thế kiểm tra trạng thái deployment.

### 12.1. Tách upload task khỏi wait task

Thiết kế pipeline thành các bước có thể tiếp tục:

1. prepare: tạo bundle, checksum và release manifest.
2. upload: gửi đúng một lần và lưu deployment ID.
3. reconcile: nếu upload outcome unknown, tìm deployment trước.
4. wait-validation: polling theo deployment ID.
5. approve: người có quyền duyệt deployment VALIDATED.
6. publish: publish deployment hiện có.
7. verify: kiểm tra trạng thái PUBLISHED và artifact trên Maven Central.

Nếu job bị hủy ở bước wait-validation, lần chạy tiếp theo chỉ cần đọc lại deployment ID và tiếp tục polling. Không chạy lại prepare/upload theo mặc định.

### 12.2. Lưu trạng thái ngoài vòng đời runner

CI runner có thể bị hủy, mất disk hoặc bị thay thế. Vì vậy, release record phải tồn tại ngoài process:

- CI artifacts hoặc job outputs có retention đủ dài.
- Release database hoặc deployment registry nội bộ.
- Change record gắn với run ID.
- Secret manager chỉ giữ credential; không dùng nó làm nơi lưu deployment state.

Tối thiểu cần lưu deployment ID ngay khi nhận HTTP 201. Nếu ID chưa được nhận, lưu trạng thái UPLOAD_OUTCOME_UNKNOWN và dữ liệu đối soát.

## 13. Những điều không nên làm

- Không tự động chạy lại POST upload khi curl trả lỗi timeout.
- Không coi deploymentName là idempotency key.
- Không publish deployment chỉ vì tên khớp; phải kiểm tra GAV/PURL và thời điểm.
- Không gửi cùng release qua nhiều runner hoặc workflow đồng thời mà không có concurrency control.
- Không dùng webhook làm nguồn duy nhất để quyết định retry.
- Không drop deployment FAILED trước khi lưu errors/log nếu có thể cần hỗ trợ điều tra.
- Không xóa deployment VALIDATED chỉ để thử upload lại.
- Không upload cùng GAV sau khi đã PUBLISHED để cố ghi đè artifact.
- Không để token xuất hiện trong command echo, debug log hoặc release manifest.
- Không xóa bundle/log ngay sau timeout; đó là bằng chứng cần cho reconciliation.

## 14. Ma trận quyết định sau sự cố

| Tình huống | Deployment tìm thấy? | State | Quyết định |
| --- | --- | --- | --- |
| Client nhận HTTP 201 và ID | Có | PENDING/VALIDATING | Tiếp tục theo dõi ID đó |
| Client nhận HTTP 201 và ID | Có | VALIDATED | Review và publish deployment đó |
| Client nhận HTTP 201 và ID | Có | PUBLISHING | Chờ hoàn tất |
| Client nhận HTTP 201 và ID | Có | PUBLISHED | Hậu kiểm; không upload lại |
| Client timeout sau khi gửi body | Có một candidate khớp | Bất kỳ state nào | Gắn release record với ID; xử lý theo state |
| Client timeout sau khi gửi body | Có nhiều candidate khớp | Nhiều state | Dừng, so sánh GAV/name/time/run; chưa publish |
| Client timeout sau khi gửi body | Chưa thấy | Chưa rõ | Truy vấn lại, kiểm tra account/filter/log; chưa retry |
| Request bị từ chối rõ ràng | Không | Không có | Sửa nguyên nhân rồi gửi request mới |
| Deployment trước FAILED | Có | FAILED | Giữ evidence, sửa candidate; tạo deployment mới theo quyết định đã duyệt |
| Deployment trước PUBLISHED | Có | PUBLISHED | Không thể thay nội dung cùng version; tạo version mới nếu cần sửa |

## 15. Checklist vận hành

### Trước upload

- [ ] GAV/version đã được xác nhận.
- [ ] Bundle đã được kiểm tra và có thể giải nén.
- [ ] SHA-256 của bundle đã được lưu.
- [ ] Deployment name chứa project/version và CI run ID.
- [ ] Release record có source commit, trigger và publishing type.
- [ ] Không có pipeline khác đang upload cùng GAV.
- [ ] Đã kiểm tra deployment trước đó nếu đây là rerun.

### Khi upload

- [ ] POST upload không được tự retry mù.
- [ ] HTTP status được ghi lại.
- [ ] HTTP 201 body deployment ID được lưu ngay.
- [ ] Token không xuất hiện trong log.
- [ ] Nếu mất response, job chuyển sang UPLOAD_OUTCOME_UNKNOWN.

### Khi đối soát

- [ ] Dùng đúng Portal account và token.
- [ ] Đã kiểm tra API deployments hoặc Portal UI.
- [ ] Đã đối chiếu deployment name, GAV/PURL, timestamp và CI run.
- [ ] Đã lấy status bằng deployment ID.
- [ ] Đã xử lý theo state hiện tại.
- [ ] Không publish candidate mơ hồ hoặc nhiều candidate trùng.

### Sau publish

- [ ] State đạt PUBLISHED.
- [ ] Artifact công khai có thể tải từ Maven Central.
- [ ] POM/JAR/classifier đúng.
- [ ] Checksum/signature được kiểm tra.
- [ ] Deployment ID và release evidence được lưu lâu dài.
- [ ] Rerun của pipeline có thể tiếp tục từ deployment ID đã lưu.

## 16. Bài thực hành và câu hỏi tự đánh giá

### Bài 1 — response bị mất sau upload

Một job gửi bundle lên Portal, log kết thúc bằng connection reset và không có deployment ID. Thiết kế các bước xác định Portal đã tạo deployment hay chưa. Liệt kê trường cần so sánh trước khi gắn deployment tìm được với release candidate.

### Bài 2 — hai deployment cùng GAV

Một operator retry upload sau timeout. Portal hiển thị hai deployment có cùng PURL nhưng tên khác nhau và một deployment đang VALIDATING. Nêu cách xác định deployment nào được tạo từ CI run đầu, deployment nào từ lần retry, và vì sao chưa được publish cả hai.

### Bài 3 — Maven plugin timeout

Maven Central Publishing Plugin kết thúc vì quá thời gian chờ validated. Kiểm tra log và Portal để xác định upload đã được nhận chưa. Giải thích vì sao chạy lại mvn deploy ngay có thể tạo deployment trùng.

### Bài 4 — webhook bị gửi trùng hoặc thiếu

Một hệ thống release nhận hai webhook PUBLISHED cho cùng deployment ID; một deployment khác không nhận webhook PUBLISHED. Thiết kế cơ chế gọi Publisher API status để đồng bộ trạng thái thay vì dựa vào số lượng webhook.

### Bài 5 — xây retry state machine

Thiết kế trạng thái nội bộ gồm PREPARED, UPLOADING, UPLOAD_OUTCOME_UNKNOWN, ACCEPTED, VALIDATING, VALIDATED, PUBLISHING, PUBLISHED, FAILED và RECONCILIATION_REQUIRED. Xác định sự kiện chuyển trạng thái và điều kiện cho phép tạo upload mới.

### Câu hỏi tự đánh giá

1. Vì sao timeout phía client không chứng minh Portal chưa nhận bundle?
2. HTTP 201 và deployment ID cho biết điều gì?
3. Vì sao không nên coi deployment name là idempotency key?
4. Cần lưu thông tin gì trước khi gửi POST upload?
5. API nào dùng để liệt kê deployments và API nào tra trạng thái theo ID?
6. Khi tìm thấy deployment VALIDATED, bước tiếp theo là gì?
7. Vì sao không upload lại khi deployment đang PUBLISHING?
8. Nếu deployment FAILED, khi nào nên giữ lại để hỗ trợ điều tra?
9. Vì sao webhook không nên là nguồn sự thật duy nhất?
10. Vì sao concurrency control không thay thế reconciliation?
11. Nếu deployment đã PUBLISHED nhưng artifact sai, cách xử lý version là gì?
12. Điều kiện nào đủ mạnh để cho phép một upload mới sau timeout?

## 17. Tài liệu tham khảo chính thức

- [Sonatype — Portal Publisher API](https://central.sonatype.org/publish/publish-portal-api/): upload bundle, response deployment ID, status, publish và drop.
- [Sonatype — Central Publisher API OpenAPI](https://central.sonatype.com/api-doc): danh sách deployments, status, published check và các endpoint điều khiển.
- [Sonatype — Central Publisher Portal Guide](https://central.sonatype.org/publish/publish-portal-guide/): validation, publish, tính bất biến sau publish và webhook.
- [Sonatype — Maven Publishing](https://central.sonatype.org/publish/publish-portal-maven/): cấu hình autoPublish, waitUntil và thời gian chờ của Maven plugin.
- [Sonatype — What Happened To My Deployments?](https://central.sonatype.org/faq/what-happened-to-my-deployments/): deployment record được dọn sau 90 ngày và cách yêu cầu thông tin audit.

Tài liệu API và plugin có thể thay đổi. Khi triển khai retry/reconciliation trong production, kiểm tra OpenAPI và release notes theo phiên bản hiện hành. Nếu API không cung cấp idempotency guarantee cho upload, giữ nguyên nguyên tắc: đối soát trạng thái trước khi gửi lại request tạo deployment.
