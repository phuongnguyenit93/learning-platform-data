# Thiết kế thao tác thử lại an toàn và xử lý lỗi từng bước

## 1. Vì sao automation cần retry có kiểm soát?

Nexus Repository REST API cho phép CI/CD và công cụ vận hành quản lý repository, tìm kiếm component/asset, upload package, chạy task và thu thập trạng thái. Request qua mạng có thể timeout, connection reset, reverse proxy trả 502/504, server trả 429 hoặc client không nhận được response dù Nexus đã xử lý xong.

Nếu tự động retry mọi request, pipeline có thể tạo repository trùng, upload artifact với bytes khác, xóa nhầm component hoặc khởi chạy task nhiều lần. Nếu không retry, lỗi mạng tạm thời có thể làm pipeline thất bại dù thao tác phía server đã thành công.

Bài học thuộc chương **API và tự động hóa** của module vận hành Sonatype Nexus Repository. Mục tiêu là thiết kế quy trình API có thể phục hồi khi gặp lỗi nhưng vẫn bảo toàn trạng thái repository và tính toàn vẹn artifact.

Sau bài này, bạn có thể:

1. Khám phá API đúng theo Nexus version đang chạy.
2. Phân biệt request an toàn để retry với request cần xác minh trạng thái trước.
3. Thiết kế retry có exponential backoff, jitter, giới hạn lần thử và timeout tổng.
4. Xử lý 401/403/404/409/429/5xx theo đúng nguyên nhân.
5. Dùng continuationToken để phân trang không bỏ sót kết quả.
6. Upload artifact theo quy trình verify-after-write và checksum.
7. Theo dõi task bất đồng bộ, poll trạng thái và tránh khởi chạy trùng.
8. Viết script CI có log, checkpoint và khả năng resume.

> **Nguyên tắc:** Nexus REST API không cung cấp một idempotency key chung cho mọi endpoint. Hãy thiết kế idempotency ở phía caller: nhận diện tài nguyên bằng khóa ổn định, đọc trạng thái trước/sau thao tác và chỉ retry khi biết request có thể chạy lại an toàn.

## 2. Khám phá API đúng phiên bản

### 2.1. Dùng OpenAPI của chính Nexus instance

Nexus Repository cung cấp OpenAPI document tại:

~~~text
https://nexus.example.org/service/rest/swagger.json
~~~

Swagger UI nằm trong API section của giao diện Nexus:
- Nexus One UI: tab API trong navigation.
- Classic UI: Settings → System → API.

Tài liệu từ instance cho biết endpoint, request schema, response, parameters và security requirements phù hợp với version đang chạy. API Reference public giúp tra cứu nhanh nhưng phải chọn đúng product/version; không copy request schema từ instance khác mà chưa xác minh.

Trước khi tự động hóa, ghi vào repository script hoặc runbook:

| Trường | Giá trị cần ghi |
|---|---|
| Nexus base URL | Hostname và base path chính thức |
| Nexus version | Version/build từ instance |
| API specification | URL OpenAPI hoặc versioned reference |
| Authentication | Service account/user token hoặc cơ chế phù hợp |
| Role | Privilege cần cho endpoint |
| Target repositories | Tên repository và format/type |
| Client runtime | curl/PowerShell/Python/Java và version |
| Network path | Proxy, TLS trust, timeout |

### 2.2. Endpoint phổ biến

| Mục tiêu | Endpoint minh họa | Method |
|---|---|---|
| Liệt kê repository | /service/rest/v1/repositories | GET |
| Xem repository | /service/rest/v1/repositories/{name} | GET |
| Tạo repository | /service/rest/v1/repositories/{format}/{type} | POST |
| Tìm component/asset | /service/rest/v1/search | GET |
| Liệt kê component | /service/rest/v1/components?repository=... | GET |
| Liệt kê asset | /service/rest/v1/assets?repository=... | GET |
| Lấy component theo ID | /service/rest/v1/components/{id} | GET |
| Xóa component | /service/rest/v1/components/{id} | DELETE |
| Upload component | /service/rest/v1/components | POST |
| Liệt kê task | /service/rest/v1/tasks | GET |
| Invalidate proxy/group cache | /service/rest/v1/repositories/{name}/invalidate-cache | POST |
| Export configuration | /service/rest/v1/configuration | GET |

Đây là danh sách định hướng; endpoint và request schema phụ thuộc format, Nexus version và edition. Repository create endpoint thường là format/type-specific; không gửi một JSON body chung cho mọi format.

### 2.3. API không phải contract bất biến

Nexus 3.81.0 chuyển sang Jetty 12 và parsing URL nghiêm ngặt hơn. Request sai chuẩn RFC 3986 có thể nhận 404 dù trước đây từng được chấp nhận. Ví dụ dấu quote kép trong query cần percent-encode thành %22 nếu endpoint yêu cầu giá trị có quote; thường có thể bỏ quote không cần thiết.

Search behavior cũng thay đổi ở Nexus 3.88.0 khi chuyển hoàn toàn sang SQL search và loại bỏ Elasticsearch. Một số wildcard pattern từng hoạt động có thể không còn được hỗ trợ. Do đó:

- Kiểm tra OpenAPI của instance trước khi nâng cấp script.
- Dùng query parameter đúng chuẩn URL encoding.
- Không dựa vào wildcard search cũ nếu chưa test trên version hiện tại.
- Khi nâng Nexus, chạy contract/smoke tests cho endpoint automation quan trọng.

## 3. Authentication và quyền tối thiểu

Tạo tài khoản/service account riêng cho từng automation workload. Không dùng tài khoản admin trong pipeline.

| Công việc | Quyền cần xem xét |
|---|---|
| Đọc repository config | Repository read/view privilege phù hợp |
| Search/list asset | Search và browse/read theo API |
| Upload component | nx-component-upload và repository edit privilege phù hợp |
| Xem asset sau upload | Repository browse/read |
| Xóa component | Delete privilege giới hạn đúng repository |
| Quản lý repository | Repository admin privilege tương ứng |
| Quản lý task | Privilege cho thao tác xem/chạy task |
| Export configuration | Configuration read privilege phù hợp |

Sonatype nêu upload component cần nx-component-upload và repository edit; để xem kết quả upload, caller cần browse/read tương ứng. Chỉ cấp đúng repository/format thay vì wildcard toàn instance.

### 3.1. Basic hoặc Bearer

API client có thể dùng HTTP Basic hoặc Bearer tùy token/client/version. Ví dụ Bearer:

~~~bash
curl --fail --show-error \
  -H "Authorization: Bearer $NEXUS_TOKEN" \
  -H "Accept: application/json" \
  "https://nexus.example.org/service/rest/v1/repositories"
~~~

Ví dụ Basic:

~~~bash
curl --fail --show-error \
  --user "$NEXUS_USER:$NEXUS_PASSWORD" \
  -H "Accept: application/json" \
  "https://nexus.example.org/service/rest/v1/repositories"
~~~

Dùng HTTPS. Không ghi Authorization header, password hoặc token vào log. Secret lấy từ CI secret store; không hardcode trong YAML pipeline hay commit file settings.

Nếu API request thay đổi dữ liệu được xác thực qua reverse proxy thay vì Nexus, CSRF protection có thể yêu cầu header và cookie khớp nhau. Kiểm tra tài liệu Nexus/API của deployment và proxy flow; không tắt CSRF để né lỗi.

## 4. Idempotency: hiểu request có thể chạy lại hay không

### 4.1. Idempotency là gì?

Một thao tác là idempotent nếu thực hiện lại cùng yêu cầu nhiều lần vẫn đưa hệ thống về cùng trạng thái như thực hiện một lần.

Ví dụ:
- GET repository details: không thay đổi trạng thái.
- PUT cấu hình với cùng payload: thường có semantics đặt trạng thái thành giá trị mong muốn, nhưng phải kiểm tra endpoint.
- POST create repository: có thể tạo tài nguyên hoặc trả conflict nếu tên đã tồn tại.
- POST upload component: endpoint có thể upload/redeploy theo policy; retry cần kiểm tra kết quả lần trước.
- DELETE component: lần đầu có thể xóa thành công, lần sau có thể trả 404; caller phải coi trạng thái cuối là mục tiêu đã đạt hay lỗi nghiệp vụ tùy contract.

**HTTP method một mình không đủ để kết luận idempotency.** API thực tế, deployment policy và tác động phụ của endpoint mới quyết định cách retry.

### 4.2. Ma trận retry

| Loại request | Retry tự động? | Điều kiện |
|---|---|---|
| GET/HEAD đọc config/search/asset | Có, khi lỗi tạm thời | Query giống nhau, có giới hạn và backoff |
| PUT đặt cấu hình | Có điều kiện | Cùng payload, kiểm tra version/state và side effects |
| POST create repository | Không retry mù | Sau timeout phải GET kiểm tra tên đã tồn tại chưa |
| POST upload component | Không retry mù | Xác minh asset/path/checksum trước khi gửi lại |
| POST chạy task | Không retry mù | Tìm task/run đang tồn tại hoặc kiểm tra state trước |
| POST invalidate cache/rebuild index | Có điều kiện | Kiểm tra task/state và tác động lặp |
| DELETE asset/component | Có điều kiện | Xác định trạng thái mong muốn và phân biệt 404 với lỗi quyền |
| PATCH update một phần | Theo endpoint | Đọc lại resource và xác minh update trước retry |

### 4.3. Caller-side idempotency key

Nếu endpoint không hỗ trợ header Idempotency-Key, tạo khóa ổn định trong pipeline:

~~~text
operationKey = pipelineRunId + repository + artifactCoordinate + sha256
~~~

Lưu operation key cùng trạng thái:
- planned
- submitted
- verified
- failed
- needs-investigation

Trước khi gửi lại:
1. Tìm operation key trong state store.
2. Nếu đã verified, bỏ qua.
3. Nếu submitted nhưng client mất response, kiểm tra Nexus bằng component/asset path và checksum.
4. Nếu artifact đúng đã có, đánh dấu verified.
5. Nếu chưa có và không có request đang xử lý, gửi lại.
6. Nếu bytes khác với artifact cùng path/version, dừng và yêu cầu quyết định; không overwrite mù.

State store có thể là pipeline artifact, database nhỏ hoặc release manifest được kiểm soát. Không dùng biến trong một job ephemeral làm nguồn duy nhất nếu pipeline có thể resume ở runner khác.

## 5. Retry policy: exponential backoff và jitter

Retry quá nhanh có thể làm Nexus/upstream quá tải, nhất là khi nhiều pipeline cùng gặp lỗi. Một policy cơ bản:

- Chỉ retry lỗi transient: connection reset, timeout, HTTP 429, 502, 503, 504.
- Không retry tự động lỗi request/auth/permission như 400, 401, 403.
- Với 404, kiểm tra endpoint/path/resource; chỉ retry nếu tài liệu xác nhận eventual consistency hoặc task chưa hoàn tất.
- Với 409, đọc lại state trước khi quyết định.
- Sử dụng exponential backoff với jitter.
- Có số lần thử tối đa và deadline tổng.
- Nếu response có Retry-After, tôn trọng giá trị hợp lệ.
- Không giữ kết nối/worker vô hạn.

Ví dụ:
- Attempt 1: đợi khoảng 1 giây.
- Attempt 2: khoảng 2 giây.
- Attempt 3: khoảng 4 giây.
- Các lần tiếp theo tăng theo exponential nhưng có cap.
- Thêm random jitter để pipeline không đồng loạt request lại.

Không hardcode một thời gian chờ duy nhất cho mọi endpoint. Search GET có thể retry nhanh hơn task hay upload lớn.

### 5.1. Tránh retry nhân đôi giữa các lớp

Nếu curl wrapper retry 5 lần, pipeline retry 4 lần và job được restart 3 lần, một thao tác có thể bị gửi tới 60 lần. Chọn một lớp chịu trách nhiệm retry, truyền deadline/correlation ID qua các lớp và ghi số attempt.

## 6. Phân loại lỗi theo HTTP response

| Status | Ý nghĩa phổ biến | Hành động |
|---|---|---|
| 200/201 | Thành công đồng bộ/tạo mới | Kiểm tra response/body khi endpoint trả |
| 202 | Đã nhận request, xử lý bất đồng bộ | Poll task/resource state |
| 204 | Thành công không có response body | Không parse JSON |
| 400 | Payload/query không hợp lệ | Sửa request, không retry |
| 401 | Credential/token/realm không hợp lệ | Kiểm tra secret, expiry, auth scheme |
| 403 | Thiếu privilege hoặc CSRF | Kiểm tra role/endpoint/CSRF |
| 404 | Sai route hoặc resource chưa có | Kiểm tra version/path/id/URL encoding |
| 409 | Conflict/trạng thái đã tồn tại | GET resource/state và đối chiếu |
| 413 | Body quá lớn ở proxy/gateway | Điều chỉnh upload/proxy limit |
| 429 | Rate limit/throttling | Đọc Retry-After, backoff và giảm concurrency |
| 500 | Lỗi phía server | Lấy request/correlation log; retry có giới hạn nếu transient |
| 502/503/504 | Proxy/upstream/service tạm thời không sẵn sàng | Backoff, kiểm tra backend và network |

Không xử lý mọi status khác 2xx giống nhau. Giữ status code, response body đã redacted và endpoint trong log để phân loại.

## 7. Pagination: luôn theo continuationToken

Nhiều API list/search dùng pagination. Response thường có:

~~~json
{
  "items": [
    { "id": "asset-or-component-id" }
  ],
  "continuationToken": "opaque-token"
}
~~~

Nếu continuationToken khác null, gửi request tiếp theo với cùng query và token đó. Lặp đến khi token null.

Không tự tăng offset nếu endpoint không hỗ trợ; không giả định page size cố định giữa API/version; không bỏ continuationToken sau một trang; không thay filter giữa các trang; không dùng token của query này cho query khác.

Ví dụ Bash/curl với jq:

~~~bash
set -euo pipefail

BASE="https://nexus.example.org"
REPO="maven-releases"
TOKEN=""

while :; do
  if [ -n "$TOKEN" ]; then
    RESPONSE="$(curl --fail --silent --show-error \
      --user "$NEXUS_USER:$NEXUS_PASSWORD" \
      --get "$BASE/service/rest/v1/components" \
      --data-urlencode "repository=$REPO" \
      --data-urlencode "continuationToken=$TOKEN")"
  else
    RESPONSE="$(curl --fail --silent --show-error \
      --user "$NEXUS_USER:$NEXUS_PASSWORD" \
      --get "$BASE/service/rest/v1/components" \
      --data-urlencode "repository=$REPO")"
  fi

  printf '%s\n' "$RESPONSE" | jq -c '.items[]'
  TOKEN="$(printf '%s\n' "$RESPONSE" | jq -r '.continuationToken // empty')"
  [ -n "$TOKEN" ] || break
done
~~~

Trong production, không để response chứa secret hoặc dữ liệu nhạy cảm tràn vào console. Ghi item vào output có cấu trúc, checkpoint token nếu cần resume và bảo vệ file kết quả.

## 8. Upload an toàn: verify-after-write

Upload dễ gây lỗi khi client timeout sau khi Nexus đã nhận đủ bytes.

Quy trình:
1. Tính SHA-256 file local.
2. Tạo release operation key từ repository, coordinate/path, version và digest.
3. Kiểm tra artifact/path đã tồn tại chưa.
4. Nếu tồn tại, lấy metadata/digest và so sánh.
5. Nếu chưa tồn tại, upload một lần.
6. Nếu response timeout/mất kết nối, không upload ngay lần hai.
7. Search/list asset hoặc GET path để xác minh.
8. So checksum server-side nếu API trả checksum; nếu không, download lại và tự tính.
9. Chỉ đánh dấu verified khi artifact và metadata khớp.
10. Nếu cùng coordinate/path có digest khác, dừng pipeline và mở conflict.

### 8.1. Upload component qua Components API

Endpoint tổng quát:

~~~text
POST /service/rest/v1/components
~~~

Body thường là multipart/form-data và fields phụ thuộc repository format. Maven cần coordinates; npm/PyPI/NuGet và format khác có fields riêng. Xem Swagger của instance để xác định field names, content types và required metadata.

Ví dụ Maven minh họa; field cụ thể phải theo API format:

~~~bash
curl --fail --show-error \
  --user "$NEXUS_USER:$NEXUS_PASSWORD" \
  --form "maven2.groupId=com.acme" \
  --form "maven2.artifactId=network-client" \
  --form "maven2.version=1.4.0" \
  --form "maven2.asset1=@target/network-client-1.4.0.jar" \
  --form "maven2.asset1.extension=jar" \
  "https://nexus.example.org/service/rest/v1/components?repository=maven-releases"
~~~

Không copy field từ format khác. Kiểm tra response và sau upload dùng Search/Assets API để verify. Một số endpoint có thể redirect hoặc trả body khác theo version; không giả định luôn có JSON response.

### 8.2. Raw upload

Raw thường dùng PUT tới repository path thay vì Components API generic:

~~~text
PUT /repository/raw-hosted/path/to/file
~~~

Khi timeout:
- GET/HEAD path để kiểm tra file.
- Nếu file có, tải về hoặc đọc metadata và so SHA-256.
- Nếu file không có, xác định request trước đã kết thúc hay còn đang xử lý rồi mới gửi lại.
- Nếu deployment policy cấm redeploy, không thay path/file; phát hành version path mới.

## 9. Tạo repository an toàn khi POST timeout

Tạo repository thường là POST và có thể mất response sau khi server đã tạo xong.

Quy trình caller-side idempotency:

1. Chọn tên repository ổn định, duy nhất.
2. GET danh sách repository hoặc GET theo tên nếu API hỗ trợ.
3. Nếu đã tồn tại, so format, type và cấu hình quan trọng.
4. Nếu chưa có, POST create.
5. Nếu POST thành công, GET lại để xác nhận.
6. Nếu timeout, GET theo tên trước khi POST lần nữa.
7. Nếu repository tồn tại và config đúng, coi operation đã đạt mục tiêu.
8. Nếu cùng tên nhưng config khác, dừng và yêu cầu review; không tự PUT đè.
9. Nếu chưa có, retry POST theo policy giới hạn.

~~~yaml
desiredRepository:
  name: "maven-team-a"
  format: "maven2"
  type: "hosted"
  versionPolicy: "RELEASE"
  deploymentPolicy: "DISABLE_REDEPLOY"
~~~

So sánh các field có ý nghĩa; không so JSON theo byte vì server có thể trả default fields hoặc thứ tự khác. Không coi HTTP 409 là chắc chắn thành công: phải GET resource và so desired state.

## 10. Task bất đồng bộ: start một lần, poll nhiều lần

Một số API tạo task hoặc khởi chạy hoạt động dài. Khi nhận HTTP 202 hoặc response chứa task ID, coi request đã được chấp nhận; không gửi POST start lần nữa chỉ vì task chưa hoàn tất.

Quy trình:
1. Gửi lệnh start đúng một lần.
2. Lưu task ID/operation ID và correlation ID.
3. GET task list hoặc task detail theo API có sẵn.
4. Poll trạng thái với backoff.
5. Tiếp tục đến trạng thái terminal hoặc deadline.
6. Nếu client mất response ở bước start, tìm task theo tên/type/time window trước khi gửi lại.
7. Nếu không thể xác định request đã chạy hay chưa, dừng và yêu cầu operator kiểm tra.

Task API có thể liệt kê task ID, name, type, currentState, lastRunResult, nextRun và lastRun. Kiểm tra OpenAPI version của instance để xác nhận endpoint detail/run phù hợp; không giả định mọi task type có cùng lifecycle.

## 11. Script mẫu: retry GET với giới hạn

Ví dụ shell function dưới đây chỉ dành cho GET đọc dữ liệu. Nó retry lỗi mạng hoặc status transient đã chọn; lỗi 4xx khác được trả về ngay.

~~~bash
api_get() {
  local url="$1"
  local attempt=1
  local max_attempts=5
  local delay=1
  local body_file
  body_file="$(mktemp)"

  while [ "$attempt" -le "$max_attempts" ]; do
    local status
    status="$(curl --silent --show-error \
      --output "$body_file" \
      --write-out '%{http_code}' \
      --user "$NEXUS_USER:$NEXUS_PASSWORD" \
      --header 'Accept: application/json' \
      "$url" || true)"

    case "$status" in
      200)
        cat "$body_file"
        rm -f "$body_file"
        return 0
        ;;
      429|500|502|503|504|000)
        if [ "$attempt" -eq "$max_attempts" ]; then
          cat "$body_file" >&2
          rm -f "$body_file"
          return 1
        fi
        sleep "$delay"
        delay=$((delay * 2))
        ;;
      *)
        printf 'Non-retryable HTTP status: %s\n' "$status" >&2
        cat "$body_file" >&2
        rm -f "$body_file"
        return 1
        ;;
    esac
    attempt=$((attempt + 1))
  done
}
~~~

Mẫu tối giản này chưa xử lý Retry-After, jitter, TLS options, timeout tổng hoặc JSON error schema. Dùng làm minh họa phân loại request; bổ sung điều kiện production và không tái sử dụng cho POST upload/create/delete.

## 12. Logging, correlation và checkpoint

Mỗi operation automation nên ghi:

| Field | Mục đích |
|---|---|
| operationKey | Nhận diện thao tác giữa các lần chạy |
| pipelineRunId | Liên kết CI run |
| attempt | Số lần request |
| method/endpoint | Request thực hiện |
| repository | Phạm vi dữ liệu |
| artifact coordinate/path | Đối tượng thao tác |
| request timestamp | Tương quan log |
| HTTP status | Phân loại kết quả |
| elapsed time | Phát hiện timeout/latency |
| task ID | Theo dõi tác vụ bất đồng bộ |
| artifact digest | Kiểm tra integrity |
| final state | verified/failed/needs-investigation |

Không ghi credential, Authorization header, cookie hoặc multipart body chứa artifact nhạy cảm.

### 12.1. Resume sau khi job bị hủy

1. Load operation state.
2. Nếu verified, skip.
3. Nếu submitted/unknown, GET state từ Nexus.
4. So metadata/checksum với desired state.
5. Nếu khớp, cập nhật verified.
6. Nếu không tồn tại, thực hiện lại theo retry policy.
7. Nếu tồn tại nhưng khác expected state, chuyển needs-investigation.

Đây là cách tránh biến pipeline retry thành thao tác duplicate hoặc overwrite ngoài ý muốn.

## 13. Troubleshooting theo từng nhóm lỗi

| Triệu chứng | Nguyên nhân thường gặp | Hành động |
|---|---|---|
| GET trả 401 | Token/realm/credential sai hoặc hết hạn | Kiểm tra secret, auth scheme, realm |
| GET trả 403 | Thiếu privilege search/read | Kiểm tra role và repository scope |
| POST create trả 409 | Repository name đã tồn tại | GET và so config |
| POST timeout nhưng repository đã có | Response mất sau khi server commit | Không POST lại; GET verify |
| Upload timeout, asset tồn tại | Server đã nhận bytes | So checksum rồi đánh dấu verified |
| Upload timeout, asset chưa thấy | Request chưa hoàn tất hoặc đang xử lý | Đợi bounded interval, kiểm tra lại rồi retry |
| 400 trên query có quote | URL encoding sai | Dùng RFC 3986 percent-encoding hoặc bỏ quote |
| 404 search query | URL malformed, endpoint/version sai hoặc resource không tồn tại | So OpenAPI, URL encode và query semantics |
| Search bỏ sót dữ liệu | Dừng pagination sớm hoặc wildcard không còn hỗ trợ | Theo continuationToken và test SQL search |
| 429 | Quá nhiều request | Tôn trọng Retry-After, giảm concurrency |
| 502/504 | Proxy/Nexus/upstream timeout | Correlate reverse proxy và Nexus logs |
| Task chạy trùng | Retry POST start sau timeout | Tìm task hiện hữu trước khi start lại |
| Delete lần hai trả 404 | Resource đã bị xóa trước đó | GET/list xác nhận desired state |
| Pipeline fail dù upload thành công | Không có verify step | Thêm search/download/checksum verification |
| Secret xuất hiện trong log | Debug/verbose hoặc in env | Redact, rotate secret, kiểm tra access |

## 14. Quy trình triển khai một automation workflow

1. **Discover:** lấy OpenAPI, version, endpoint và privilege.
2. **Define desired state:** repository/artifact identity và config mong muốn.
3. **Plan:** tạo operation key, timeout tổng, retry policy và checkpoint.
4. **Preflight:** xác minh auth, repository và artifact đã tồn tại chưa.
5. **Execute:** gửi request với timeout phù hợp.
6. **Classify:** đọc HTTP status và response; quyết định retry hay dừng.
7. **Verify:** GET/search/list và checksum sau write.
8. **Persist:** lưu operation state, task ID, digest và pipeline run.
9. **Resume safely:** khi job restart, đọc lại trạng thái trước khi thực thi.
10. **Review:** log, rate, error count và credential exposure.

Không đưa thao tác create/upload/delete vào một script monolithic mà không có checkpoint. Chia bước để mỗi trạng thái có thể quan sát và phục hồi.

## 15. Bài thực hành: thiết kế retry và idempotency

### Bài A — GET repository list

1. Gọi GET repositories.
2. Mô phỏng timeout và 503.
3. Cấu hình retry 5 lần, exponential backoff và jitter.
4. Xác nhận 401/403 không bị retry.
5. Ghi số attempt và elapsed time.

### Bài B — Pagination assets

1. Gọi Assets API cho hosted repository có nhiều asset.
2. Theo continuationToken đến null.
3. Lưu toàn bộ asset ID/path.
4. Đếm số item duy nhất và so sánh với Search/Browse.
5. Resume từ checkpoint token trong lab.

### Bài C — POST create repository bị timeout

1. Gửi POST tạo repository lab.
2. Mô phỏng client mất response sau request.
3. GET repository theo tên/list.
4. Nếu tồn tại và config khớp, đánh dấu verified.
5. Nếu chưa tồn tại, retry.
6. Nếu config khác, dừng và ghi review record.

### Bài D — Upload artifact và verify-after-write

1. Tạo file test và SHA-256 local.
2. Upload qua Components API hoặc Raw PUT theo format.
3. Mô phỏng timeout sau request.
4. Search asset/component.
5. Download file và tính lại hash.
6. Chỉ upload lại nếu asset không tồn tại hoặc được xác minh chưa hoàn tất.
7. Nếu path tồn tại nhưng hash khác, dừng.

### Bài E — Task bất đồng bộ

1. Khởi chạy task lab.
2. Lưu task ID.
3. Poll state bằng GET và backoff.
4. Mô phỏng mất response của lệnh start.
5. Tìm task hiện hữu trước khi gửi lệnh start lại.
6. Ghi final state và thời gian thực thi.

### Tiêu chí PASS

| Tiêu chí | PASS khi... |
|---|---|
| API contract | Dùng OpenAPI đúng instance/version |
| Auth | Dùng service account và quyền tối thiểu |
| Retry | Chỉ retry transient và có giới hạn |
| Idempotency | POST/upload/task không chạy trùng khi kết quả chưa rõ |
| Pagination | Đọc hết continuationToken tới null |
| Upload | Có checksum/metadata verification |
| Task | Poll task ID, không start lại mù |
| Logging | Có operation key, attempt, status và digest |
| Secret | Không xuất hiện trong log |
| Resume | Job restart đọc state và tiếp tục an toàn |

## 16. Câu hỏi tự kiểm tra

1. **Nexus có idempotency key chung cho mọi REST endpoint không?** Không; caller cần thiết kế kiểm tra trạng thái và operation key.
2. **GET có nên retry khi timeout không?** Có, với giới hạn và backoff.
3. **POST create repository timeout thì làm gì?** GET kiểm tra tên và config trước khi POST lại.
4. **Upload timeout nhưng asset đã tồn tại thì sao?** So metadata/hash rồi đánh dấu verified, không upload lại mù.
5. **HTTP 429 cần xử lý thế nào?** Tôn trọng Retry-After, giảm concurrency và backoff.
6. **HTTP 409 có nghĩa thao tác đã thành công không?** Không; đọc lại resource và so desired state.
7. **HTTP 202 nên xử lý thế nào?** Poll task/resource state thay vì gửi lại lệnh start.
8. **Pagination kết thúc khi nào?** continuationToken trả null.
9. **Có nên giả định page size cố định?** Không; theo response/token và contract API.
10. **Wildcard search cũ có thể hỏng sau upgrade không?** Có; Search đổi sang SQL ở 3.88.0 và một số wildcard không còn hỗ trợ.
11. **Nexus 3.81.0 thay đổi gì liên quan URL?** Jetty 12 parsing nghiêm ngặt hơn, request malformed có thể trả 404.
12. **Upload component cần quyền gì?** nx-component-upload và repository edit phù hợp; browse/read để xem kết quả.
13. **Vì sao phải verify-after-write?** Response có thể mất dù server đã commit, hoặc artifact không đúng expected state.
14. **Vì sao tránh retry ở nhiều layer?** Retry nhân lên tạo tải lớn và thao tác lặp ngoài dự kiến.
15. **Khi nào dừng và điều tra?** State không xác định, identity có digest/config khác hoặc retry vượt deadline.

## Tài liệu tham khảo chính thức

- [Nexus Repository API Reference](https://help.sonatype.com/en/api-reference.html): OpenAPI, endpoint và schema theo version.
- [Automation](https://help.sonatype.com/en/automation.html): REST API, OpenAPI tại instance, URL parsing và API UI.
- [Pagination](https://help.sonatype.com/en/pagination.html): continuationToken và page traversal.
- [Components API](https://help.sonatype.com/en/components-api.html): list, get, delete và upload component.
- [Assets API](https://help.sonatype.com/en/assets-api.html): list/get asset, checksum và pagination.
- [Search API](https://help.sonatype.com/en/search-api.html): search component/asset, pagination và thay đổi SQL search ở 3.88.0.
- [Repositories API](https://help.sonatype.com/en/repositories-api.html): create/update/get repository theo format/type.
- [Tasks API](https://help.sonatype.com/en/tasks-api.html): list và theo dõi task.
- [Uploading Components](https://help.sonatype.com/en/uploading-components.html): privilege và hosted repository upload.

*Endpoint, request fields, authentication và behavior có thể khác theo Nexus version/edition. Script là ví dụ cần điều chỉnh cho shell/client thực tế; xác minh OpenAPI trên đúng instance, dùng repository lab và kiểm thử timeout sau khi server đã xử lý trước khi đưa retry logic vào production.*
