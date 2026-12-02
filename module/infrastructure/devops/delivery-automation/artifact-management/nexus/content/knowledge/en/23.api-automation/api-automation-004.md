# Tìm kiếm có điều kiện và xử lý continuationToken

> **Chương:** API và tự động hóa  
> **Module:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS — học vận hành Sonatype Nexus Repository để quản lý, phân phối và kiểm soát artifact trong chuỗi build/phát hành; đi sâu vào hosted/proxy/group repository, Maven, npm, Docker registry, retention, quyền truy cập, CI/CD, sao lưu và xử lý sự cố.

## Mục tiêu học tập

Sau bài này, bạn có thể:
1. Chọn đúng Nexus Search API cho truy vấn component hoặc asset.
2. Kết hợp repository, format và thuộc tính package để thu hẹp kết quả.
3. Đọc cấu trúc JSON và sử dụng `continuationToken` để lấy toàn bộ trang kết quả.
4. Viết client pagination an toàn, không lặp trang, bỏ sót kết quả hoặc làm lộ credential.
5. Phân biệt tìm kiếm nhiều kết quả với endpoint tìm kiếm và tải một asset duy nhất.
6. Xử lý khác biệt search behavior theo Nexus version, nhất là thay đổi SQL search từ 3.88.0.
7. Tích hợp truy vấn vào báo cáo inventory, CI/CD và quy trình vận hành có kiểm soát.

## 1. Search API giải quyết bài toán nào?

Nexus Repository cung cấp REST API để tìm component và asset trong các repository. API này hữu ích khi cần lập inventory, tìm artifact theo tọa độ/version, kiểm tra package đã publish, lấy download URL hoặc tự động hóa báo cáo.

Có hai khái niệm cần phân biệt:

| Đối tượng | Ý nghĩa | Ví dụ Maven |
| --- | --- | --- |
| Component | Đơn vị package logic theo format | `org.example:payment-api:2.4.1` |
| Asset | File cụ thể được lưu trong component | JAR, POM, sources JAR, checksum |

Một component Maven có thể chứa nhiều asset: binary JAR, POM, sources JAR, javadoc JAR và checksum. Vì vậy, tìm component trả cấu trúc package cùng các asset; tìm asset trả từng file phù hợp điều kiện truy vấn.

## 2. Các endpoint tìm kiếm chính

Nexus Repository 3 có các endpoint phổ biến:

| Endpoint | Mục đích | Khi dùng |
| --- | --- | --- |
| `GET /service/rest/v1/search` | Tìm component theo thuộc tính chung và format-specific | Cần package/component, version và asset liên quan |
| `GET /service/rest/v1/search/assets` | Tìm asset theo thuộc tính | Cần file cụ thể, path, checksum hoặc download URL |
| `GET /service/rest/v1/search/assets/download` | Tìm một asset và redirect tới `downloadUrl` nếu truy vấn xác định duy nhất asset | Muốn tải ngay theo điều kiện đã thu hẹp |
| `GET /service/rest/v1/search/versions` | Duyệt version riêng biệt của component | Cần danh sách version cho một package theo format |
| `GET /service/rest/v1/search/repositories` | Tìm kiếm liên quan repository theo API hỗ trợ | Cần hỗ trợ chọn repository |

Base URL ví dụ:

~~~text
https://nexus.example.com/service/rest/v1/search
https://nexus.example.com/service/rest/v1/search/assets
~~~

Endpoint và query parameters được hỗ trợ thay đổi theo Nexus version/edition. Hãy kiểm tra Swagger/OpenAPI được cung cấp bởi chính instance tại `/service/rest/swagger.json` hoặc khu vực API của giao diện Nexus. Đừng sao chép request từ một instance khác mà chưa xác minh.

## 3. Xây dựng truy vấn có điều kiện

Truy vấn tốt nên thu hẹp dữ liệu từ điều kiện tổng quát đến điều kiện đặc thù:

1. Chọn repository, chẳng hạn `maven-releases` hoặc `npm-internal`.
2. Chọn format nếu endpoint/API yêu cầu hoặc hỗ trợ lọc.
3. Thêm package identity: group/name, package name, component name hoặc thuộc tính tương đương.
4. Thêm version hoặc khoảng điều kiện được endpoint hỗ trợ.
5. Thêm thuộc tính đặc thù format để phân biệt classifier, extension, architecture hoặc package type.
6. Kiểm tra số item trả về trước khi dùng kết quả cho tác vụ tự động.

Ví dụ tìm component Maven theo repository và group:

~~~bash
curl --fail --silent --show-error \
  --user "$NEXUS_USER:$NEXUS_PASSWORD" \
  --get "https://nexus.example.com/service/rest/v1/search" \
  --data-urlencode "repository=maven-releases" \
  --data-urlencode "group=org.example"
~~~

Ví dụ tìm asset Maven cụ thể:

~~~bash
curl --fail --silent --show-error \
  --user "$NEXUS_USER:$NEXUS_PASSWORD" \
  --get "https://nexus.example.com/service/rest/v1/search/assets" \
  --data-urlencode "repository=maven-releases" \
  --data-urlencode "maven.groupId=org.example" \
  --data-urlencode "maven.artifactId=payment-api" \
  --data-urlencode "version=2.4.1" \
  --data-urlencode "maven.extension=jar"
~~~

Query parameter format-specific có thể khác theo loại repository. Xem OpenAPI của instance để xác định tên tham số được hỗ trợ. Dùng `--data-urlencode` hoặc HTTP client's `params` để mã hóa ký tự đặc biệt đúng chuẩn URL.

### 3.1. Component search hay asset search?

Chọn component search khi báo cáo cần package/version và tập asset của package. Chọn asset search khi cần tìm một file cụ thể hoặc phải xử lý từng file trong repository.

| Nhu cầu | API phù hợp | Lý do |
| --- | --- | --- |
| Kiểm tra component/version đã publish | `/search` | Trả thông tin component và asset liên quan |
| Tìm mọi JAR của group/artifact | `/search/assets` | Mỗi kết quả là asset riêng |
| Lập inventory checksum từng file | `/search/assets` | Trả metadata asset/checksum |
| Tìm đúng một file rồi download | `/search/assets/download` | Có redirect nếu kết quả là duy nhất |

Không đếm số asset như số component. Một component có thể chứa nhiều asset, vì vậy inventory theo component và inventory theo file trả số lượng khác nhau.

## 4. Hiểu cấu trúc response

Response của Search API thường có `items` và `continuationToken`. Component item có thể bao gồm ID, repository, format, group/name/version và danh sách assets. Asset item thường có download URL, path, ID, repository, format và checksum nếu được cung cấp.

Ví dụ response rút gọn:

~~~json
{
  "items": [
    {
      "id": "<component-id>",
      "repository": "maven-releases",
      "format": "maven2",
      "group": "org.example",
      "name": "payment-api",
      "version": "2.4.1",
      "assets": [
        {
          "id": "<asset-id>",
          "path": "org/example/payment-api/2.4.1/payment-api-2.4.1.jar",
          "downloadUrl": "https://nexus.example.com/repository/maven-releases/org/example/payment-api/2.4.1/payment-api-2.4.1.jar",
          "checksum": {
            "sha1": "<sha1>",
            "md5": "<md5>"
          }
        }
      ]
    }
  ],
  "continuationToken": "<opaque-token>"
}
~~~

Đây là response minh họa, không phải schema đầy đủ áp dụng cho mọi format. Field nào có mặt phụ thuộc repository format và endpoint.

### 4.1. Ý nghĩa continuationToken

- Token khác `null`: còn trang tiếp theo.
- Token là `null`: đã đến trang cuối.
- Không có field hoặc response sai schema: xử lý như lỗi API/schema, không tự suy đoán đã hết trang.
- Token là giá trị opaque: không giải mã, không tự tạo, không dùng lại cho query khác.

Token tiếp theo phải được gửi cùng các điều kiện tìm kiếm ban đầu. Ví dụ:

~~~http
GET /service/rest/v1/search?repository=maven-releases&group=org.example&continuationToken=<token>
~~~

Giữ nguyên repository, format và các filter khác giữa các trang. Nếu đổi điều kiện mà dùng token cũ, kết quả có thể thiếu, trùng hoặc không còn hợp lệ.

## 5. Pagination hoạt động như thế nào?

Giả sử truy vấn có nhiều kết quả hơn một response:

~~~mermaid
flowchart TD
    A["Tạo query filters"] --> B["GET trang đầu"]
    B --> C["Đọc items và continuationToken"]
    C --> D["Xử lý hoặc ghi items"]
    D --> E{"Token khác null?"}
    E -->|Có| F["Gửi lại query + continuationToken"]
    F --> C
    E -->|Không| G["Hoàn tất truy vấn"]
~~~

API quyết định ranh giới trang và phát token tiếp tục. Client không nên tự tăng `offset` hoặc đoán trang kế tiếp trừ khi endpoint cụ thể công bố cơ chế đó.

### 5.1. Vì sao cần pagination?

- Giảm kích thước response và memory pressure.
- Tránh một request quá lớn làm timeout hoặc reverse proxy đóng kết nối.
- Cho phép xử lý kết quả theo luồng.
- Hỗ trợ retry/restart từ checkpoint ở tầng client.
- Giảm tải đột biến lên Nexus khi inventory repository lớn.

Tài liệu Sonatype hiện hành mô tả continuation token cho các API trả tập kết quả lớn. Page size mặc định và behavior có thể phụ thuộc API/release; không hard-code giả định một con số chung cho mọi endpoint.

## 6. Gọi trang tiếp theo an toàn

Ví dụ dùng Python `requests` để lặp Search API. Script giữ nguyên filter, chỉ bổ sung `continuationToken`, xử lý HTTP error, kiểm tra response và ngăn token lặp vô hạn:

~~~python
import os
import requests
from urllib.parse import urljoin

BASE_URL = "https://nexus.example.com/"
SEARCH_PATH = "service/rest/v1/search/assets"

query = {
    "repository": "maven-releases",
    "maven.groupId": "org.example",
    "maven.artifactId": "payment-api",
    "version": "2.4.1",
    "maven.extension": "jar",
}

session = requests.Session()
session.auth = (os.environ["NEXUS_USER"], os.environ["NEXUS_PASSWORD"])
session.headers.update({"Accept": "application/json"})

url = urljoin(BASE_URL, SEARCH_PATH)
token = None
seen_tokens = set()
page_number = 0
total_items = 0

while True:
    params = dict(query)
    if token is not None:
        params["continuationToken"] = token

    response = session.get(url, params=params, timeout=(5, 60))
    response.raise_for_status()
    payload = response.json()

    if not isinstance(payload, dict) or not isinstance(payload.get("items"), list):
        raise ValueError("Unexpected Nexus Search API response schema")
    if "continuationToken" not in payload:
        raise ValueError("Response is missing continuationToken")

    items = payload["items"]
    page_number += 1
    total_items += len(items)

    for item in items:
        print(item.get("repository"), item.get("path"), item.get("downloadUrl"))

    next_token = payload["continuationToken"]
    if next_token is None:
        break
    if not isinstance(next_token, str) or not next_token:
        raise ValueError("Invalid continuationToken")
    if next_token in seen_tokens:
        raise RuntimeError("Repeated continuationToken; stopping to avoid an infinite loop")

    seen_tokens.add(next_token)
    token = next_token

print(f"Completed: {page_number} pages, {total_items} assets")
~~~

Ví dụ chỉ in thông tin asset; production có thể ghi JSONL/CSV hoặc xử lý từng item. Không lưu password trong source code, command history hoặc log. Dùng secret manager/CI variables và giới hạn quyền account ở read trên repository cần tìm.

### 6.1. Ghi kết quả theo trang

Với inventory lớn, nên lưu kết quả từng trang sau khi nhận response thành công. Một checkpoint có thể chứa:

- Query filters đã chuẩn hóa.
- Repository và Nexus instance.
- Token tiếp theo (nếu cần resume và được policy cho phép lưu).
- Số trang, số item và thời điểm truy vấn.
- Phiên bản client/script và phiên bản Nexus.

Continuation token là giá trị phục vụ pagination, không phải credential; tuy nhiên nên xem nó là state tạm gắn với query/instance. Không chia sẻ token tùy tiện hoặc coi nó là checkpoint lâu dài qua các lần thay đổi repository/index. Khi không còn hợp lệ, chạy lại truy vấn từ đầu và xử lý trùng lặp có kiểm soát.

## 7. Tìm component và asset theo format

Search API cung cấp thuộc tính chung và thuộc tính đặc thù theo format. Ví dụ minh họa:

| Format | Điều kiện thường gặp | Ghi chú |
| --- | --- | --- |
| Maven | `group`, `name`, `version`, `maven.extension`, `maven.classifier` | Component có thể chứa nhiều asset như main JAR và sources JAR |
| npm | Tên package/version, repository | Package scope có ký tự `@`; cần URL encode khi truyền query |
| NuGet | Package ID/version | Phân biệt package component với `.nupkg` asset |
| Docker | Repository/image/version hoặc thuộc tính API hỗ trợ | Image tag/digest có semantics riêng; không coi tag là version SemVer mặc định |
| PyPI | Tên project/version | Wheel và sdist có thể là nhiều asset |
| Raw | Repository/path hoặc thuộc tính tìm kiếm được hỗ trợ | Không có package coordinate chuẩn chung như Maven |

Không giả định mọi filter trong bảng được hỗ trợ trên mọi endpoint hoặc Nexus version. Mở Swagger `/service/rest/swagger.json` của instance để xem query parameter và kiểu dữ liệu chính xác.

### 7.1. Lọc asset Maven không classifier

Một Maven component có thể có `artifact.jar` và `artifact-sources.jar`. Chỉ lọc extension `jar` có thể vẫn trả nhiều asset. Trong Search API, một số format-specific parameters chấp nhận giá trị rỗng để biểu thị thuộc tính đó không có giá trị. Ví dụ classifier rỗng giúp chọn main JAR:

~~~bash
curl --fail --silent --show-error \
  --user "$NEXUS_USER:$NEXUS_PASSWORD" \
  --get "https://nexus.example.com/service/rest/v1/search/assets" \
  --data-urlencode "repository=maven-releases" \
  --data-urlencode "maven.groupId=org.example" \
  --data-urlencode "maven.artifactId=payment-api" \
  --data-urlencode "version=2.4.1" \
  --data-urlencode "maven.extension=jar" \
  --data-urlencode "maven.classifier="
~~~

Ý nghĩa chính xác của tham số rỗng cần kiểm tra theo format/endpoint. Tài liệu Search API nêu ví dụ `maven.classifier` rỗng để chọn asset không có classifier; trong API, giá trị rỗng được phân biệt với việc bỏ hẳn tham số.

## 8. Tìm một asset và tải trực tiếp

`GET /service/rest/v1/search/assets/download` tìm asset theo query và redirect tới download URL nếu điều kiện xác định được một asset duy nhất.

Ví dụ:

~~~bash
curl --fail --location \
  --user "$NEXUS_USER:$NEXUS_PASSWORD" \
  --get "https://nexus.example.com/service/rest/v1/search/assets/download" \
  --data-urlencode "repository=maven-releases" \
  --data-urlencode "maven.groupId=org.example" \
  --data-urlencode "maven.artifactId=payment-api" \
  --data-urlencode "version=2.4.1" \
  --data-urlencode "maven.extension=jar" \
  --data-urlencode "maven.classifier=" \
  --output payment-api-2.4.1.jar
~~~

Yêu cầu quan trọng: truy vấn phải đủ hẹp để chỉ tìm thấy đúng một asset. Nếu kết quả còn nhiều file, ví dụ main JAR và sources JAR, hãy thêm classifier hoặc thuộc tính phù hợp. Nếu không có kết quả, kiểm tra repository, version và path; không thay bằng query rộng hơn trong pipeline production mà không có kiểm soát.

### 8.1. Tìm version cao nhất

Search and Download Asset hỗ trợ `sort=version` cho các trường hợp được endpoint hỗ trợ. Tài liệu Sonatype có ví dụ chọn version SemVer cao nhất cho một tọa độ Maven bằng cách kết hợp repository, groupId, artifactId và extension.

Ví dụ minh họa:

~~~text
/service/rest/v1/search/assets/download?sort=version&repository=maven-releases&maven.groupId=org.example&maven.artifactId=payment-api&maven.extension=jar
~~~

Đừng dùng `sort=version` như một phép so sánh version chung cho mọi format. Với Maven SNAPSHOT, cần điều kiện base version thích hợp; với Docker tag, Raw path hoặc npm dist-tag, semantics khác nhau. Production release nên pin version/digest đã duyệt thay vì tải `latest` không xác định.

## 9. Search behavior và thay đổi từ Nexus 3.88.0

Sonatype ghi nhận Nexus Repository 3.88.0 chuyển hoàn toàn sang SQL search và loại bỏ Elasticsearch. Thay đổi này làm search chính xác hơn, đồng thời một số wildcard patterns từng hoạt động có thể không còn hoạt động.

Các điểm cần nhớ:

- Giá trị query rỗng được xem là **không có giá trị**, không phải wildcard.
- `repository` và `format` là thông tin bắt buộc trong ngữ cảnh component search vì mọi component thuộc một repository và format.
- Wildcard behavior tuân theo SQL search rules của Nexus UI.
- Hỗ trợ positional wildcard cho một số trường như group/name/version phụ thuộc cấu hình `nexus.search.multi.wildcard.regex.enabled` và giới hạn được tài liệu nêu.
- Không mặc định `*` hoặc chuỗi rỗng sẽ trả mọi kết quả.

Khi chuyển từ version cũ lên 3.88.0 trở lên, hãy chạy regression tests với query thực tế của automation. Thay query wildcard cũ bằng điều kiện explicit hoặc cơ chế search được phiên bản hiện tại hỗ trợ.

## 10. Xử lý lỗi và tính bền vững của client

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| `400 Bad Request` | Query parameter sai, format-specific filter không hợp lệ, URL encoding sai | Đối chiếu Swagger và encode query đúng |
| `401 Unauthorized` | Thiếu/sai credential hoặc token hết hạn | Kiểm tra auth realm, credential và secret injection |
| `403 Forbidden` | Account không có browse/read privilege | Cấp quyền read tối thiểu cho repository cần tìm |
| `404 Not Found` | Base path sai, endpoint không có ở version hiện tại hoặc repository/path không tồn tại | Kiểm tra instance API reference và repository name |
| `5xx`/timeout | Nexus quá tải, DB/search chậm hoặc network/proxy lỗi | Retry có backoff, giảm concurrency và xem server logs |
| Có item nhưng thiếu asset kỳ vọng | Component có nhiều file hoặc filter quá hẹp | Dùng asset search và kiểm tra classifier/extension |
| Chỉ nhận trang đầu | Client không gửi continuationToken | Duy trì token và lặp cho đến `null` |
| Bỏ sót/trùng item giữa trang | Thay đổi filter/token, client xử lý sai hoặc repository thay đổi trong lúc scan | Giữ query cố định, ghi ID/digest và deduplicate |
| Token lặp vô hạn | Client bug hoặc response bất thường | Chặn token đã thấy, dừng và lưu response để điều tra |
| Query wildcard trả ít/không có kết quả sau upgrade | SQL search behavior khác | Review query theo rules của Nexus 3.88.0+ |
| Download endpoint trả nhiều kết quả | Điều kiện không xác định asset duy nhất | Bổ sung classifier/extension/path filter |

### 10.1. Retry và resume

- Retry lỗi mạng/429/5xx có backoff và giới hạn số lần; không retry vô hạn.
- Không retry 401/403 như lỗi transient trước khi xử lý credential/privilege.
- Khi response không phải JSON hoặc thiếu `items`/`continuationToken`, ghi lỗi schema và dừng.
- Chỉ commit checkpoint sau khi trang đã được ghi bền vững.
- Khi resume, dùng lại đúng base URL và query; nếu token không còn hợp lệ, chạy lại từ đầu và loại trùng bằng asset ID/digest.
- Giới hạn concurrency để không gây tải lớn lên Nexus database/search.

### 10.2. Giữ kết quả nhất quán

Pagination không nhất thiết là snapshot bất biến của repository. Nếu artifact được thêm/xóa trong khi client đang quét nhiều trang, tập kết quả có thể thay đổi theo thời gian. Với báo cáo kiểm toán, ghi thời điểm bắt đầu/kết thúc, query và version Nexus; cân nhắc tạo inventory theo cửa sổ ổn định hoặc đối chiếu lại bằng asset ID/digest.

Không dùng một lần paginated scan như bằng chứng giao dịch snapshot tuyệt đối nếu API không cam kết snapshot semantics.

## 11. Bảo mật và hiệu năng khi tự động hóa

1. Dùng service account read-only cho search/inventory; không dùng admin.
2. Chỉ cấp browse/read trên repository cần truy vấn.
3. Đặt HTTPS và xác minh certificate; không dùng `curl -k` để né TLS.
4. Lấy credential từ secret manager hoặc CI secret variables; không viết vào script/repository.
5. Không log Authorization header, password, bearer token hoặc toàn bộ URL chứa secret.
6. Chỉ truy vấn các repository và filter cần thiết; giới hạn concurrency.
7. Xử lý kết quả theo trang thay vì giữ toàn bộ inventory trong RAM nếu tập dữ liệu lớn.
8. Lưu audit metadata: query, thời điểm, instance, page count, item count và script version.
9. Tránh tự động xóa hoặc thay đổi artifact dựa trên kết quả search nếu chưa có bước review/approval riêng.

Search API chủ yếu là discovery/read operation; quyền cần thiết phải xác nhận theo endpoint và Nexus version. Không cấp quyền delete chỉ để chạy inventory.

## 12. Ứng dụng vào CI/CD và vận hành

Search API hỗ trợ các tác vụ như:

- Xác minh component/version đã xuất hiện trong hosted sau publish.
- Đối chiếu asset/checksum trước bước promote.
- Lập inventory theo repository/format cho báo cáo release.
- Tìm package cũ phục vụ cleanup planning (quyết định xóa phải qua policy riêng).
- Kiểm tra artifact cần thiết có sẵn trước khi triển khai.
- Tạo release report chứa URL, asset ID, version và digest.

Luồng publish verification ví dụ:

~~~mermaid
flowchart TD
    A["CI publish component vào hosted"] --> B["Search API theo repository + tọa độ + version"]
    B --> C{"Tìm thấy component?"}
    C -->|Không| D["Retry có giới hạn / fail pipeline"]
    C -->|Có| E["Search assets hoặc đọc asset list"]
    E --> F["Kiểm tra path, checksum và số lượng asset"]
    F --> G{"Kết quả đúng policy?"}
    G -->|Không| H["Fail và lưu evidence"]
    G -->|Có| I["Cho phép bước promote tiếp theo"]
~~~

Đối với publish bất đồng bộ hoặc index/search chưa cập nhật ngay, có thể retry với khoảng chờ có giới hạn. Không dùng polling vô hạn; phân biệt lỗi index/search, lỗi upload và quyền truy cập.

## 13. Bài thực hành: inventory toàn bộ asset theo continuationToken

**Bối cảnh:** Nhóm Platform cần tạo inventory asset của `maven-releases` để đối chiếu release manifest. Repository có nhiều nghìn file và mỗi response chỉ chứa một phần kết quả.

### Nhiệm vụ A — tạo truy vấn
1. Chọn endpoint `/service/rest/v1/search/assets`.
2. Bắt buộc giới hạn repository là `maven-releases`.
3. Thêm group hoặc artifact filters nếu bài toán chỉ cần một sản phẩm.
4. Xác minh tham số bằng Swagger của đúng Nexus instance.
5. Dùng read-only service account.

### Nhiệm vụ B — lấy đủ trang
1. Gọi trang đầu và đọc `items`, `continuationToken`.
2. Ghi asset ID, path, format, repository, download URL và checksum có sẵn.
3. Nếu token khác null, gửi lại đúng query cùng token đó.
4. Lặp tới khi token bằng null.
5. Kiểm tra token lặp, response thiếu field, HTTP error và JSON lỗi.
6. Ghi item count/page count và thời gian scan.

### Nhiệm vụ C — kiểm tra kết quả
1. Deduplicate theo asset ID; ghi nhận nếu ID hoặc checksum trùng bất thường.
2. Đối chiếu một số asset với UI hoặc endpoint `/assets/{id}`.
3. Thử truy vấn component và asset để chứng minh số lượng khác nhau.
4. Thử thay đổi query giữa trang trong lab và giải thích vì sao không được làm như vậy.
5. Mô phỏng lỗi 401/403, timeout, token lặp và query không hợp lệ.

### Nhiệm vụ D — xác minh một asset duy nhất
1. Chọn một Maven component có main JAR và sources JAR.
2. Tìm bằng `/search/assets` với group/name/version/extension.
3. Bổ sung classifier rỗng để chọn main JAR.
4. Dùng `/search/assets/download` với cùng điều kiện.
5. Theo redirect, kiểm tra file tải được và checksum khớp response.

### Biên bản nghiệm thu

| Trường | Dữ liệu cần ghi |
| --- | --- |
| Nexus version/edition | Phiên bản thực tế |
| Instance/API base | Hostname và `/service/rest/v1` |
| Endpoint | Component search hoặc asset search |
| Query | Repository, format và filters |
| Identity | Service account read-only |
| Pagination | Số trang, token cuối null, token loop check |
| Inventory | Item count, unique asset IDs, checksum |
| Download | Asset ID, download URL và kết quả hash |
| Performance | Thời gian, retry, concurrency |
| Evidence | Query/config/log đã loại secret |

### Câu hỏi tự đánh giá
1. Component và asset khác nhau như thế nào?
2. Khi nào nên dùng `/search` và khi nào dùng `/search/assets`?
3. `continuationToken` khác page number/offset ra sao?
4. Vì sao phải giữ nguyên filter khi gọi trang tiếp theo?
5. Khi nào vòng pagination kết thúc?
6. Vì sao không được giải mã hoặc tự tạo token?
7. Tại sao chỉ tìm extension `jar` có thể trả cả main JAR và sources JAR?
8. Tham số classifier rỗng biểu thị điều gì trong ví dụ Maven?
9. `/search/assets/download` cần điều kiện gì để tải an toàn?
10. Thay đổi SQL search trong Nexus 3.88.0 ảnh hưởng wildcard thế nào?
11. Vì sao paginated scan không mặc nhiên là snapshot bất biến?
12. Làm thế nào chứng minh inventory không dừng ở trang đầu?

## 14. Ghi nhớ

- Search API có endpoint riêng cho **component** (`/search`) và **asset** (`/search/assets`); chọn theo đơn vị dữ liệu cần xử lý.
- Query nên giới hạn repository và thêm format-specific filters; tham số cụ thể phải đối chiếu OpenAPI của instance.
- Response thường có `items` và `continuationToken`. Token khác null nghĩa là còn trang; null nghĩa là hết.
- Gửi token tiếp theo cùng query gốc; không đổi filter, tự tạo token hoặc giả định offset.
- Dùng asset search khi cần path, download URL và checksum từng file. Component có thể chứa nhiều asset.
- Dùng search-and-download chỉ khi query xác định đúng một asset; bổ sung classifier/extension khi cần.
- Nexus 3.88.0 chuyển sang SQL search; wildcard và empty-value behavior có thay đổi, nên chạy regression tests sau upgrade.
- Dùng read-only identity, HTTPS, retry có giới hạn, phát hiện token lặp và ghi inventory theo trang để tự động hóa tin cậy.

## Tài liệu tham khảo

- [Sonatype — Search API](https://help.sonatype.com/en/search-api.html)
- [Sonatype — Pagination](https://help.sonatype.com/en/pagination.html)
- [Sonatype — Assets API](https://help.sonatype.com/en/assets-api.html)
- [Sonatype — Nexus Repository API Reference](https://help.sonatype.com/en/api-reference.html)
- [Sonatype — Automation](https://help.sonatype.com/en/automation.html)
