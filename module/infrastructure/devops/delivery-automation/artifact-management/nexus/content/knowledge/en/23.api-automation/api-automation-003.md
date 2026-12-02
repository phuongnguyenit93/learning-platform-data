# Liệt kê repository, component và asset bằng Nexus Repository REST API

## 1. Bài toán: inventory artifact bằng API

Một nhóm Platform cần tạo inventory định kỳ từ Sonatype Nexus Repository để trả lời:

- Instance đang có những repository nào?
- Repository thuộc format nào, là hosted/proxy/group?
- Một repository chứa những component nào?
- Mỗi component gồm những asset nào?
- Asset nằm ở path nào, download URL nào, kích thước và checksum ra sao?
- Có thể tiếp tục truy vấn khi kết quả quá nhiều trang không?
- Vì sao API trả về ít repository hơn số hiển thị trong UI?
- Làm sao tránh nhầm rằng danh sách component là danh sách file, hoặc ngược lại?

REST API của Nexus hỗ trợ truy vấn các lớp dữ liệu này. Tuy nhiên, **repository**, **component** và **asset** là ba đối tượng khác nhau. Inventory chính xác cần dùng endpoint phù hợp, lọc đúng repository, theo hết pagination và lưu lại danh tính/version của instance.

Bài thuộc chương **API và tự động hóa** trong module vận hành Sonatype Nexus Repository để quản lý, phân phối và kiểm soát artifact trong chuỗi build/phát hành. Đề bài trực tiếp là **liệt kê repository, component và asset**.

Sau bài này, bạn có thể:

1. Tìm REST API Reference/Swagger gắn với đúng Nexus instance.
2. Liệt kê repository và giải thích phạm vi của quyền browse.
3. Liệt kê component theo repository bằng Components API.
4. Liệt kê asset theo repository bằng Assets API.
5. Theo pagination bằng continuationToken mà không bỏ sót trang.
6. Lấy chi tiết component/asset theo ID.
7. Phân biệt component metadata, asset path, download URL và checksum.
8. Thiết kế inventory script có giới hạn, retry, logging và xử lý lỗi.
9. Kiểm tra kết quả API bằng UI, repository browser và client gốc.
10. Chẩn đoán 401/403/404, kết quả thiếu và query string không hợp lệ.

> Các endpoint và response mẫu dựa trên Nexus Repository REST API hiện hành. API và quyền có thể khác theo version, edition, format và cấu hình. Trước khi tự động hóa production, dùng Swagger/API Reference được cung cấp bởi chính instance. Tên repository, tọa độ và hostname trong bài đều là ví dụ.

## 2. Phân biệt repository, component và asset

### 2.1. Repository

Repository là vùng logic lưu hoặc proxy artifact theo một format và vai trò.

| Type | Vai trò |
| --- | --- |
| hosted | Lưu artifact do tổ chức publish |
| proxy | Truy cập và cache artifact từ upstream |
| group | Cung cấp một endpoint đọc tổng hợp nhiều repository member |

Một repository có các thuộc tính vận hành như name, format, type, URL và attributes. Với proxy, cấu hình thường chứa remote URL; với group, cấu hình có member list.

Ví dụ:

~~~text
maven-releases      maven2 / hosted
maven-central       maven2 / proxy
maven-public        maven2 / group
npm-internal        npm / hosted
raw-downloads       raw / group
~~~

Danh sách repository trả lời câu hỏi **instance có những repository nào mà identity được phép browse**. Nó không liệt kê package/file bên trong từng repository.

### 2.2. Component

Component là đơn vị package theo format. Nó thường có identity và metadata riêng:

| Format | Ví dụ component identity |
| --- | --- |
| Maven | groupId, artifactId, version |
| npm | package name, version |
| NuGet | package ID, version |
| Docker | image name/tag hoặc manifest identity |
| PyPI | project name, version |
| Raw | Có thể không có component metadata như package manager; nội dung chủ yếu là asset theo path |

Một Maven component có thể chứa nhiều asset, chẳng hạn POM, JAR, sources JAR, signatures hoặc checksum files.

### 2.3. Asset

Asset là file thực tế được lưu/phục vụ, có path, ID, download URL và thông tin checksum/kích thước khi endpoint hỗ trợ.

Ví dụ component:

~~~text
com.acme:payment-core:4.2.0
~~~

có thể có assets:

~~~text
com/acme/payment-core/4.2.0/payment-core-4.2.0.pom
com/acme/payment-core/4.2.0/payment-core-4.2.0.jar
com/acme/payment-core/4.2.0/payment-core-4.2.0-sources.jar
~~~

Một component không nhất thiết chỉ có một asset. Một asset cũng không phải lúc nào thuộc component được tạo bởi package format; Raw asset có thể được quản lý trực tiếp theo path.

### 2.4. Quan hệ tổng quát

~~~mermaid
flowchart TD
  N["Nexus Repository instance"] --> R["Repository"]
  R --> C["Component (nếu format có component model)"]
  C --> A1["Asset 1"]
  C --> A2["Asset 2"]
  C --> A3["Asset N"]
  R --> RAW["Raw assets theo path"]
~~~

| Câu hỏi inventory | Đối tượng/API |
| --- | --- |
| Có những kho nào? | Repositories API |
| Kho có package/component nào? | Components API hoặc Search API |
| Có những file nào, nằm ở path nào? | Assets API hoặc Search Assets |
| Asset này thuộc repository/path nào? | Asset detail |
| Component này có những file nào? | Component detail |

Không cộng số component với số asset. Một component có thể có nhiều asset; tổng asset thường lớn hơn tổng component.

## 3. Khám phá API đúng với Nexus instance

### 3.1. Dùng Swagger/OpenAPI trên instance

Nexus cung cấp REST API specification tại:

~~~text
https://nexus.example.internal/service/rest/swagger.json
~~~

URL trên là ví dụ; thay hostname, scheme và base path phù hợp deployment thực tế. Tài liệu Sonatype cho biết có thể xem Swagger UI trong Nexus One UI ở API tab hoặc trong Classic UI tại Settings → System → API. Quyền nx-settings-read có thể cần để mở trang API UI; endpoint specification và từng operation có quyền riêng.

Trước khi viết script:

1. Ghi Nexus version/build và deployment type.
2. Mở API tab/Swagger của chính instance.
3. Tìm operation theo path hoặc tên mô tả.
4. Đọc query parameters, response schema và security requirements.
5. Kiểm tra endpoint có trong version đó không.
6. Dùng một account read-only thử request.
7. Lưu specification/phiên bản tham chiếu cùng source code của script.

Tham khảo [Sonatype Automation](https://help.sonatype.com/en/automation.html) và [Nexus Repository API Reference](https://help.sonatype.com/en/api-reference.html).

### 3.2. API Reference online và instance Swagger

Sonatype API Reference online thuận tiện tra cứu tổng quan. Swagger trên instance là nguồn quan trọng để xác nhận API thực sự được expose ở bản đang chạy và schema phù hợp.

Không copy request từ blog cũ rồi giả định endpoint còn giống nhau. Nexus Repository 3.81.0 chuyển sang Jetty 12, áp dụng parsing URL chặt hơn; request query sai encoding có thể trả 404 dù từng hoạt động ở bản cũ. Ví dụ dấu ngoặc kép trong query phải được percent-encode theo RFC 3986 nếu thực sự cần, hoặc tốt hơn là bỏ dấu ngoặc kép không cần thiết.

### 3.3. Base URL và path

Ví dụ base URL:

~~~text
https://nexus.example.internal
~~~

API path thường có prefix:

~~~text
/service/rest/v1/
~~~

Các endpoint inventory chính:

| Mục tiêu | Method và path |
| --- | --- |
| Liệt kê repository | GET /service/rest/v1/repositories |
| Liệt kê repository settings đầy đủ | GET /service/rest/v1/repositorySettings |
| Lấy repository theo tên | GET /service/rest/v1/repositories/{repositoryName} |
| Liệt kê component | GET /service/rest/v1/components |
| Lấy component theo ID | GET /service/rest/v1/components/{id} |
| Liệt kê asset | GET /service/rest/v1/assets |
| Lấy asset theo ID | GET /service/rest/v1/assets/{id} |
| Search repository | GET /service/rest/v1/search/repositories |
| Search asset | GET /service/rest/v1/search/assets |
| Search asset và download | GET /service/rest/v1/search/assets/download |
| Search component/asset | GET /service/rest/v1/search |
 
Endpoint và schema chính thức: [API Reference](https://help.sonatype.com/en/api-reference.html), [Repositories API](https://help.sonatype.com/en/repositories-api.html), [Components API](https://help.sonatype.com/en/components-api.html), [Assets API](https://help.sonatype.com/en/assets-api.html).

## 4. Liệt kê repository

### 4.1. Endpoint cơ bản

Request:

~~~http
GET /service/rest/v1/repositories
~~~

Ví dụ curl:

~~~bash
curl --fail --silent --show-error \
  --user "$NEXUS_USER:$NEXUS_TOKEN" \
  --header "Accept: application/json" \
  "https://nexus.example.internal/service/rest/v1/repositories"
~~~

Đây là mẫu Basic authentication. Cách xác thực thực tế phụ thuộc Nexus realm và cơ chế được phép. Không ghi token/password trực tiếp trong script hoặc shell history; lấy từ secret store và tránh bật shell tracing.

Endpoint generic trả danh sách repository mà authenticated user có quyền **browse**. Kết quả thường có name, format, type, URL, size và attributes. Danh sách có thứ tự ổn định giữa các query theo tài liệu, nhưng không đảm bảo alphabetical và không có pagination ở endpoint này.

### 4.2. Response minh họa

~~~json
[
  {
    "name": "maven-central",
    "format": "maven2",
    "type": "proxy",
    "url": "https://nexus.example.internal/repository/maven-central",
    "attributes": {
      "proxy": {
        "remoteUrl": "https://repo1.maven.org/maven2/"
      }
    }
  },
  {
    "name": "maven-releases",
    "format": "maven2",
    "type": "hosted",
    "url": "https://nexus.example.internal/repository/maven-releases",
    "attributes": {}
  },
  {
    "name": "maven-public",
    "format": "maven2",
    "type": "group",
    "url": "https://nexus.example.internal/repository/maven-public",
    "attributes": {}
  }
]
~~~

Response thực tế có thể khác theo format/version. Không tự giả định mọi repository đều có trường size/attributes giống nhau hoặc URL public truy cập được từ mọi network segment.

### 4.3. Vì sao API trả về ít repository hơn UI?

Endpoint list generic giới hạn kết quả theo quyền browse của identity đang gọi. Nếu role chỉ browse một số repository, API có thể không hiển thị repository khác.

Khi inventory phục vụ audit:
- Dùng identity read-only có quyền browse đúng phạm vi audit.
- Không dùng admin chỉ để làm danh sách trông đầy đủ.
- Ghi principal và thời điểm truy vấn vào inventory.
- Ghi rõ phạm vi quyền nếu danh sách cần được hiểu là toàn instance.
- So sánh với repository catalog/expected list do operator quản lý.

Danh sách API trả về không chứng minh instance không có repository khác nếu account không có quyền browse các repository đó.

### 4.4. Lấy cấu hình repository chi tiết

Endpoint:

~~~http
GET /service/rest/v1/repositorySettings
~~~

Endpoint này liệt kê repository cùng settings đầy đủ hơn endpoint generic. Tuy nhiên, quyền và schema trả về cần kiểm tra với Swagger của instance. Dùng khi cần inventory cấu hình, không phải endpoint thay thế mặc định cho mọi client consumer.

Để lấy chi tiết một repository theo name:

~~~http
GET /service/rest/v1/repositories/{repositoryName}
~~~

Để lấy đầy đủ tham số theo format/type, cấu trúc thường là:

~~~text
GET /service/rest/v1/repositories/{format}/{type}/{repositoryName}
~~~

Ví dụ Maven group:

~~~http
GET /service/rest/v1/repositories/maven/group/maven-public
~~~

Response format/type-specific có thể gồm member list cho group hoặc remoteUrl cho proxy. Không hardcode một schema duy nhất cho mọi format.

### 4.5. Lọc inventory

Sau khi lấy danh sách, có thể nhóm theo format/type:

| Format | Type | Câu hỏi quản trị |
| --- | --- | --- |
| maven2 | hosted | Có bao nhiêu nơi publish release/snapshot? |
| maven2 | proxy | Có những upstream Maven nào? |
| maven2 | group | Consumer đang dùng group nào? |
| npm | hosted | Package nội bộ publish vào đâu? |
| docker | proxy | Image nguồn nào được cache? |
| raw | group | Endpoint đọc tổng hợp nào đang public? |

Nếu script chỉ cần tên, format, type và URL, lưu tối thiểu. Nếu cần remote URL/member list, lấy chi tiết theo format/type thay vì dựa vào trường attributes rỗng của endpoint generic.

## 5. Liệt kê component trong repository

### 5.1. Endpoint và tham số repository

Request:

~~~http
GET /service/rest/v1/components?repository=maven-central
~~~

Ví dụ:

~~~bash
curl --fail --silent --show-error \
  --user "$NEXUS_USER:$NEXUS_TOKEN" \
  --header "Accept: application/json" \
  "https://nexus.example.internal/service/rest/v1/components?repository=maven-central"
~~~

Repository parameter là điều kiện quan trọng. Endpoint dùng để iterate component trong một repository. Chọn chính xác repository name, không truyền URL consumer/group nếu mục tiêu audit là từng member riêng.

### 5.2. Response component

Response có dạng phân trang:

~~~json
{
  "items": [
    {
      "id": "bWF2ZW4tY2VudHJhbDo4ODQ5MWNk",
      "repository": "maven-central",
      "format": "maven2",
      "group": "org.apache.httpcomponents",
      "name": "httpcomponents-client",
      "version": "4.3.5",
      "assets": [
        {
          "downloadUrl": "https://nexus.example.internal/repository/maven-central/org/apache/httpcomponents/httpcomponents-client/4.3.5/httpcomponents-client-4.3.5.jar",
          "path": "org/apache/httpcomponents/httpcomponents-client/4.3.5/httpcomponents-client-4.3.5.jar",
          "id": "asset-id-example",
          "repository": "maven-central",
          "format": "maven2",
          "checksum": {
            "sha1": "example-sha1",
            "md5": "example-md5"
          }
        }
      ]
    }
  ],
  "continuationToken": "opaque-next-page-token"
}
~~~

ID và checksum là ví dụ minh họa, không phải giá trị có thể dùng để truy vấn thật. Field tùy theo format. Component Maven có thể chứa group/name/version; format khác có schema riêng.

### 5.3. Liệt kê component có phân trang

Response thường chứa:
- items: các component của trang hiện tại.
- continuationToken: token opaque để lấy trang tiếp.
- Khi không còn trang tiếp, continuationToken có thể không xuất hiện hoặc rỗng tùy response/version.

Không tự tạo token và không giả định token là số trang. Truyền nguyên giá trị token do server trả vào request tiếp theo theo parameter continuationToken.

Ví dụ:

~~~text
GET /service/rest/v1/components?repository=maven-central
GET /service/rest/v1/components?repository=maven-central&continuationToken=<token>
~~~

Mỗi trang cần được xử lý trước khi gọi trang kế tiếp. Script nên kiểm soát số trang và số item tối đa để tránh chạy vô hạn khi response lỗi hoặc token bất thường.

### 5.4. Component ID

Component ID là ID opaque được trả về bởi Nexus. Hãy lưu nguyên chuỗi và dùng URL encoding khi đưa vào path/query nếu cần. Không tự giải mã, tự dựng hoặc coi ID là tọa độ component có thể tính được.

Lấy component detail:

~~~http
GET /service/rest/v1/components/{id}
~~~

Detail có thể trả các thông tin component và assets liên quan. Đây là cách lấy một component đã biết; để inventory toàn repository, dùng list endpoint và pagination.

## 6. Liệt kê asset trong repository

### 6.1. Endpoint cơ bản

~~~http
GET /service/rest/v1/assets?repository=maven-central
~~~

Ví dụ:

~~~bash
curl --fail --silent --show-error \
  --user "$NEXUS_USER:$NEXUS_TOKEN" \
  --header "Accept: application/json" \
  "https://nexus.example.internal/service/rest/v1/assets?repository=maven-central"
~~~

Assets API dùng để iterate các asset trong repository. Nó phù hợp khi cần inventory từng file thay vì chỉ package/component identity.

### 6.2. Response asset minh họa

~~~json
{
  "items": [
    {
      "downloadUrl": "https://nexus.example.internal/repository/maven-central/asm/asm/3.1/asm-3.1.jar",
      "path": "asm/asm/3.1/asm-3.1.jar",
      "id": "asset-id-example",
      "repository": "maven-central",
      "format": "maven2",
      "checksum": {
        "sha1": "example-sha1",
        "md5": "example-md5"
      },
      "contentType": "application/java-archive",
      "fileSize": 43012
    }
  ],
  "continuationToken": "opaque-next-page-token"
}
~~~

Các field cụ thể phụ thuộc asset/format/version. Chỉ dùng field được Swagger công bố cho endpoint đang chạy; không giả định SHA-256 luôn có mặt trong response. Nếu cần SHA-256 mà endpoint không trả, tải file hoặc dùng API/metadata phù hợp rồi tính độc lập theo policy.

### 6.3. Component listing và asset listing khác nhau thế nào?

| Nhu cầu | Components API | Assets API |
| --- | --- | --- |
| Đếm package/version | Tốt hơn | Phải suy từ asset/path |
| Lấy Maven group/name/version | Có metadata component | Không phải trọng tâm |
| Liệt kê từng file | Component kèm asset hoặc asset list | Mục đích chính |
| Raw repository | Format có thể không có component model tương tự Maven | Phù hợp liệt kê asset/path |
| Checksum/file size | Qua asset info | Trực tiếp theo asset schema |
| Một file độc lập | Có thể không tạo component | Có |

Nếu mục tiêu là inventory phần mềm theo package/version, dùng Components API. Nếu mục tiêu là đối chiếu file, path, checksum và dung lượng, dùng Assets API. Với một số format, cả hai endpoint đều hữu ích.

### 6.4. Lấy asset detail

~~~http
GET /service/rest/v1/assets/{id}
~~~

Dùng ID được trả về trong danh sách asset. Detail giúp kiểm tra một asset đã biết. Không cần gọi detail cho mọi asset nếu list response đã có đủ field; làm như vậy sẽ tạo lượng request lớn không cần thiết.

## 7. Pagination bằng continuationToken

### 7.1. Vì sao pagination bắt buộc?

Repository lớn có thể chứa hàng chục nghìn hoặc hàng triệu asset. Một response không đại diện cho toàn bộ repository nếu có continuationToken. Nếu script chỉ đọc items của trang đầu, inventory sẽ thiếu dữ liệu nhưng vẫn có vẻ hợp lệ.

Quy tắc:
1. Gửi request đầu không có continuationToken.
2. Xử lý toàn bộ items.
3. Đọc continuationToken.
4. Nếu token tồn tại, gửi request kế với token đó.
5. Lặp đến khi không còn token.
6. Lưu tổng số item/trang và trạng thái hoàn tất.

### 7.2. Ví dụ curl lấy trang tiếp

Trang đầu:

~~~bash
curl --fail --silent --show-error \
  --user "$NEXUS_USER:$NEXUS_TOKEN" \
  "https://nexus.example.internal/service/rest/v1/assets?repository=raw-downloads"
~~~

Trang tiếp:

~~~bash
curl --fail --silent --show-error --get \
  --user "$NEXUS_USER:$NEXUS_TOKEN" \
  --data-urlencode "repository=raw-downloads" \
  --data-urlencode "continuationToken=$NEXT_TOKEN" \
  "https://nexus.example.internal/service/rest/v1/assets"
~~~

data-urlencode giúp encode token đúng query string. Không cắt, sửa hoặc tự URL decode rồi ghép lại token bằng tay.

### 7.3. Ví dụ Python requests có pagination

~~~python
import os
import time
from typing import Any
import requests

BASE_URL = os.environ["NEXUS_URL"].rstrip("/")
USERNAME = os.environ["NEXUS_USER"]
PASSWORD = os.environ["NEXUS_PASSWORD"]
REPOSITORY = "maven-central"

session = requests.Session()
session.auth = (USERNAME, PASSWORD)
session.headers.update({"Accept": "application/json"})
session.verify = True

def iterate_items(endpoint: str, repository: str, max_pages: int = 10000):
    continuation_token = None
    seen_tokens = set()
    page_count = 0
    item_count = 0

    while True:
        params: dict[str, str] = {"repository": repository}
        if continuation_token:
            if continuation_token in seen_tokens:
                raise RuntimeError("Nexus returned a repeated continuation token")
            seen_tokens.add(continuation_token)
            params["continuationToken"] = continuation_token

        response = session.get(
            f"{BASE_URL}/service/rest/v1/{endpoint}",
            params=params,
            timeout=(10, 60),
        )
        response.raise_for_status()
        payload: dict[str, Any] = response.json()

        items = payload.get("items")
        if not isinstance(items, list):
            raise ValueError("Unexpected Nexus response: items is not a list")

        page_count += 1
        item_count += len(items)

        for item in items:
            yield item

        next_token = payload.get("continuationToken")
        if not next_token:
            break

        if page_count >= max_pages:
            raise RuntimeError("Maximum page limit reached; inventory is incomplete")

        continuation_token = str(next_token)
        time.sleep(0.05)

    print(f"Completed {endpoint}: pages={page_count}, items={item_count}")

if __name__ == "__main__":
    for component in iterate_items("components", REPOSITORY):
        print(component.get("id"), component.get("name"), component.get("version"))

    for asset in iterate_items("assets", REPOSITORY):
        print(asset.get("id"), asset.get("path"), asset.get("downloadUrl"))
~~~

Đây là khung tham khảo; bổ sung output writer/CSV/JSON, structured logging và secret manager theo môi trường. Không in password. Với repository lớn, ghi từng trang ra file/DB thay vì giữ toàn bộ kết quả trong RAM.

### 7.4. Những lỗi pagination thường gặp

- Quên truyền repository ở request trang kế.
- Dùng sai tên parameter hoặc sai chữ hoa/thường.
- Tự tăng page number thay vì dùng continuationToken.
- Không encode token có ký tự đặc biệt.
- Dừng sau trang đầu.
- Token lặp nhưng script không phát hiện.
- Một trang lỗi nhưng script vẫn báo inventory completed.
- Process bị dừng giữa chừng nhưng file output vẫn được coi là hoàn chỉnh.

Chỉ đánh dấu inventory hoàn tất sau khi đã nhận trang cuối và ghi trạng thái thành công. Nếu lỗi ở trang giữa, ghi checkpoint/token theo cách bảo mật hoặc chạy lại toàn bộ theo kế hoạch; không âm thầm bỏ trang.

## 8. Search API hay list API?

### 8.1. Khi nào dùng list?

Dùng Components API và Assets API khi mục tiêu là duyệt toàn bộ component/asset trong một repository cụ thể. Đây là cách phù hợp cho inventory định kỳ, đối soát số lượng và kiểm kê path.

### 8.2. Khi nào dùng Search?

Search API phù hợp tìm kiếm có điều kiện như component theo repository/format/group/name/version, asset theo repository/path/name, version riêng biệt của component, gợi ý autocomplete hoặc tìm asset có thể tải qua endpoint search/download.

Các endpoint thường gặp:

~~~text
GET /service/rest/v1/search
GET /service/rest/v1/search/assets
GET /service/rest/v1/search/assets/download
GET /service/rest/v1/search/repositories
GET /service/rest/v1/search/versions
GET /service/rest/v1/search/suggest
~~~

Search response có thể có pagination theo continuation token. Xem schema từng endpoint trong Swagger. Không coi Search là sự thay thế hoàn toàn cho list endpoint: tiêu chí tìm kiếm và giới hạn kết quả khác nhau.

### 8.3. Search không đồng nghĩa quyền download

User có thể có quyền search/browse metadata nhưng không có read artifact; hành vi phụ thuộc version và privilege. Một kết quả tìm thấy không có nghĩa client được tải file. Nếu automation chỉ cần metadata, dùng identity có quyền phù hợp và không cấp read rộng nếu không cần.

### 8.4. Search index và dữ liệu repository

Search phụ thuộc metadata/index và khả năng của repository format. Nếu artifact vừa publish nhưng search chưa thấy, kiểm tra trạng thái upload, repository browse, metadata/index task và endpoint direct. Tránh chạy rebuild-index liên tục như biện pháp mặc định; đây là thao tác quản trị có tác động và cần theo hướng dẫn vận hành.

## 9. Kết hợp API để tạo inventory hoàn chỉnh

### 9.1. Inventory cấp repository

Cho mỗi repository, lưu name, format, type, URL, remoteUrl nếu proxy, member list nếu group, identity đã query và thời điểm query, Nexus version/instance ID nếu có.

### 9.2. Inventory cấp component

Cho mỗi component, lưu repository, format, component ID, group/name/version hoặc identity theo format, danh sách asset IDs, asset count và thời điểm lấy dữ liệu.

Không giả định mọi format đều có group/name/version như Maven. Dùng field-specific schema.

### 9.3. Inventory cấp asset

Cho mỗi asset, lưu asset ID, repository, format, path, downloadUrl, contentType nếu có, fileSize nếu có, checksum algorithm/value nếu có, component ID nếu response liên kết và queriedAt/query identity.

### 9.4. Ví dụ cấu trúc output tổng hợp

~~~json
{
  "instance": "nexus-prod-a",
  "nexusVersion": "3.x",
  "queriedAt": "2026-11-30T10:00:00Z",
  "principal": "inventory-readonly",
  "repositories": [
    {
      "name": "maven-releases",
      "format": "maven2",
      "type": "hosted",
      "componentsCount": 120,
      "assetsCount": 310
    }
  ],
  "complete": true
}
~~~

Giá trị số/version chỉ minh họa. Trường complete chỉ được đặt true khi tất cả repository trong scope đã được query hết pagination và không có lỗi. Nếu principal chỉ browse được một phần repository, ghi scope/coverage để không đánh đồng với toàn instance.

## 10. Quyền truy cập và bảo vệ inventory

### 10.1. API inventory cần privilege phù hợp

Một số yêu cầu thường gặp:
- Repository list: browse privilege trên repository.
- Component/asset list: quyền đọc metadata/repository theo API và version.
- Detail/download: read hoặc quyền tương ứng.
- Repository settings: privilege quản lý/cấu hình phù hợp.
- Search: search privilege có thể khác browse/read theo version.

Không dựa vào tên endpoint để đoán quyền. Kiểm tra security requirements trong Swagger và thử account có scope tối thiểu.

### 10.2. Dùng read-only service identity

Tạo identity riêng cho inventory:
- Không dùng admin mặc định.
- Chỉ cấp browse/read cần thiết cho repository được kiểm kê.
- Không cấp add/edit/delete.
- Không cấp repository administration.
- Lưu credential trong secret manager.
- Định kỳ rotate và audit Last Used.
- Có owner và lịch chạy rõ.

Nếu nhiệm vụ cần toàn instance, quyền browse phải bao phủ mọi repository trong scope. Ghi rõ quyền này có thể cho phép xem metadata mà consumer thông thường không thấy.

### 10.3. Bảo vệ output inventory

Inventory có thể tiết lộ package nội bộ, version, path, hostname, download URL và upstream. Vì vậy:
- Phân loại output như dữ liệu nội bộ.
- Không publish file CSV/JSON lên website public.
- Không đưa credential hoặc Authorization header vào output.
- Giới hạn thời gian lưu và người truy cập.
- Loại bỏ query parameters có secret nếu URL upstream chứa token.
- Cẩn trọng khi gửi log hoặc báo cáo ra ngoài.

### 10.4. TLS và authentication

Dùng HTTPS và xác minh certificate bằng trust store. Không bật verify=False, curl -k hoặc --insecure trong production để chữa lỗi certificate. Sửa CA chain, hostname hoặc reverse proxy certificate.

HTTP Basic qua TLS vẫn cần bảo vệ secret; Bearer token cũng là credential bearer và phải được giữ bí mật. API có thể trả 401 khi thiếu credential, 403 khi identity thiếu quyền, nhưng reverse proxy/security policy có thể thay đổi response. Đối chiếu log trước khi kết luận.

## 11. Hiệu năng và vận hành inventory lớn

### 11.1. Giảm số request

- Dùng list response nếu đã đủ trường cần thiết.
- Không gọi detail endpoint cho từng item khi không cần.
- Query theo repository và chỉ lấy field thật sự cần.
- Tránh download asset binary chỉ để tạo inventory metadata.
- Lập lịch ngoài thời điểm build cao điểm nếu repository rất lớn.
- Giới hạn concurrency và thêm delay/backoff theo tải instance.

### 11.2. Retry an toàn

Retry lỗi mạng tạm thời, timeout, 429 hoặc 5xx theo exponential backoff và giới hạn số lần. Không retry vô hạn 401/403/404 vì thường cần sửa credential, permission hoặc request.

Khi retry pagination, tránh ghi trùng item hoặc làm mất continuation state. Có thể deduplicate theo repository + item ID. Ghi page number nội bộ, token fingerprint (không token gốc) và trạng thái retry; không log continuation token nếu nó được xem là dữ liệu nhạy cảm trong môi trường.

### 11.3. Inventory là snapshot, không phải transaction

Repository có thể thay đổi trong khi script đang phân trang: component mới được upload, asset bị xóa hoặc proxy cache thêm nội dung. API pagination không mặc nhiên tạo snapshot transaction nhất quán cho toàn repository.

Vì vậy:
- Ghi thời điểm bắt đầu/kết thúc.
- Không diễn giải inventory là trạng thái tại một instant nếu không có snapshot guarantee.
- Với audit quan trọng, chạy trong cửa sổ ổn định hoặc lặp lại/đối soát.
- Lưu số trang và trạng thái complete.
- Xử lý duplicate/missing có thể phát sinh trong lúc dữ liệu thay đổi.

### 11.4. Lịch chạy và checkpoint

Một job vận hành có thể query repositories, lấy components/assets từng repository, ghi vào staging dataset, xác minh pagination complete, kiểm tra số lượng bất thường, promote dữ liệu staging thành inventory snapshot và ghi job status/timestamp.

Nếu một repository lỗi, giữ snapshot gần nhất và đánh dấu lần chạy mới incomplete; đừng ghi đè inventory tốt bằng danh sách thiếu.

## 12. Xử lý lỗi và kiểm tra kết quả

| Triệu chứng | Nguyên nhân có thể | Cách xác minh |
| --- | --- | --- |
| 401 Unauthorized | Credential thiếu/sai, realm hoặc auth scheme không đúng | Test auth, kiểm tra identity và realm |
| 403 Forbidden | Thiếu browse/read/search privilege | Kiểm tra role hiệu lực và repository |
| Repository list thiếu kho | Identity không browse được một số repository | So role và expected scope |
| Components trả items rỗng | Repository rỗng, sai repository name hoặc format | Kiểm tra Browse/UI và repository status |
| Assets trả items rỗng nhưng component có | Format/index/permission hoặc API scope khác | Kiểm tra detail component và Assets API |
| Chỉ có một trang | Script không xử lý continuationToken | Kiểm tra response token và số page |
| Trang thứ hai 404 | Query encoding sai hoặc token/path bị biến đổi | Dùng params encoder và Swagger |
| 404 sau Nexus 3.81 upgrade | Jetty 12 URL parsing chặt hơn, query malformed | Kiểm tra RFC 3986/percent encoding |
| Search không thấy artifact vừa publish | Index/metadata chưa cập nhật hoặc điều kiện search sai | Direct path, Browse, search params |
| Component count khác asset count | Một component có nhiều asset hoặc Raw không có component model tương tự | So schema và mục tiêu đếm |
| Checksum field thiếu | Format/API response không cung cấp trường đó | Kiểm tra schema; tải/tính riêng nếu cần |
| Download URL không truy cập từ runner | Hostname/network/reverse proxy khác | Test route, DNS và TLS |
| API chạy lâu | Repository lớn, nhiều request/detail, concurrency cao | Đo page size, latency, giảm N+1 calls |
| Inventory thay đổi giữa trang | Repository bị ghi/xóa trong lúc query | Lưu thời gian, chạy lại và đối soát |
| JSON parse lỗi | Proxy trả HTML login/error hoặc response không phải JSON | Ghi status/content-type, không log secret |

### 12.1. Quy trình khoanh vùng

1. Xác nhận base URL, Nexus version và endpoint có trong Swagger.
2. Gửi request nhỏ bằng identity read-only.
3. Kiểm tra HTTP status và Content-Type.
4. Kiểm tra repository name và quyền browse/read.
5. Xử lý một trang rồi xác nhận continuationToken.
6. So kết quả với Browse/API UI hoặc asset URL đã biết.
7. Nếu Search khác List, kiểm tra index/criteria.
8. Nếu lỗi chỉ xảy ra trên trang kế, kiểm tra URL encoding/token handling.
9. Ghi status cuối, số page/item và repository scope.
10. Chỉ đánh dấu inventory complete khi tất cả repository trong scope thành công.

### 12.2. Không để lỗi bị che bởi script

Không dùng script chỉ ghi warning rồi trả exit code 0 khi một repository không query được. Job inventory phải có trạng thái:
- complete: tất cả repository trong scope đã được xử lý đến trang cuối.
- partial: một hoặc nhiều repository lỗi hoặc bị bỏ qua.
- failed: không thể xác định inventory đáng tin cậy.
- empty: repository hợp lệ nhưng không có item, đã xác minh.

Phân biệt một repository rỗng với request thất bại.

## 13. Bài thực hành: tạo inventory repository/component/asset

### 13.1. Bối cảnh lab

Nexus lab có:

~~~text
maven-releases (hosted)
maven-central (proxy)
maven-public (group)
npm-internal (hosted)
raw-downloads (group)
~~~

Tạo identity inventory-readonly chỉ có quyền browse/read phù hợp với phạm vi lab. Không dùng administrator cho bài thực hành.

### 13.2. Phần A — Repository list

1. Gửi GET /service/rest/v1/repositories.
2. Lưu name, format, type, URL.
3. Lấy settings chi tiết cho proxy và group.
4. Ghi remoteUrl/member list nếu API trả về.
5. Thử bằng identity không có browse một repository để thấy phạm vi kết quả thay đổi.
6. Ghi rõ inventory bao phủ repository nào.

### 13.3. Phần B — Components

1. Chọn maven-central.
2. Gọi Components API với repository parameter.
3. Lưu items trang đầu.
4. Truyền continuationToken và đọc đến trang cuối.
5. Lưu component ID, group/name/version và asset summary.
6. Gọi component detail cho một ID đại diện.
7. Kiểm tra component count không bị nhầm với asset count.

### 13.4. Phần C — Assets

1. Gọi Assets API cho maven-central.
2. Lặp hết continuationToken.
3. Lưu asset ID, repository, path, downloadUrl, checksum và size nếu response có.
4. Gọi asset detail cho một asset đại diện.
5. Lặp tương tự với raw-downloads.
6. So sánh số asset với số component và giải thích chênh lệch.

### 13.5. Phần D — Search và đối soát

1. Tìm component theo một tọa độ Maven đã biết bằng Search API.
2. Tìm asset theo repository/path.
3. So kết quả search với Components/Assets list.
4. Chọn một downloadUrl, kiểm tra HTTP status và quyền truy cập.
5. Ghi lại khi search và list có khác biệt do scope/index/update timing.

### 13.6. Phần E — Kiểm thử lỗi

Trong lab:
- Dùng credential sai để nhận diện 401.
- Dùng identity thiếu privilege để kiểm tra 403.
- Truyền sai repository name.
- Bỏ continuationToken ở trang hai và quan sát trùng/thiếu dữ liệu trong script.
- Giả lập timeout hoặc ngắt kết nối sau một trang.
- Đảm bảo job không báo complete khi chưa đến trang cuối.
- Kiểm tra query encoding trên Nexus version đang dùng.

Không thay đổi quyền hoặc xóa repository production để tạo lỗi.

### 13.7. Phiếu bằng chứng

~~~text
Nexus URL / version:
Principal / role:
Inventory scope:
Repository endpoint:
Repository count:
Repository names and formats:
Component endpoint:
Component repository:
Component pages:
Component item count:
Asset endpoint:
Asset repository:
Asset pages:
Asset item count:
Continuation completed:
Representative component ID:
Representative asset ID:
Asset path/download URL:
Checksum/size fields:
Search cross-check:
HTTP status:
Permission negative test:
Partial/failed repository:
Snapshot start/end time:
Complete flag:
Reviewer/owner:
~~~

### 13.8. Checklist nghiệm thu

| Hạng mục | Bằng chứng đạt |
| --- | --- |
| Đúng API instance | Swagger/version đã được kiểm tra |
| Repository inventory | Có name/format/type/URL và scope identity |
| Browse scope | Biết repository list bị giới hạn theo quyền |
| Component inventory | Query theo repository và có component identity |
| Asset inventory | Có path/downloadUrl/ID và field được hỗ trợ |
| Pagination | Duyệt đến trang cuối bằng continuationToken |
| ID usage | Detail dùng ID lấy từ response |
| Component/asset được phân biệt | Giải thích được quan hệ một-nhiều |
| Search đối soát | Search và list được so sánh |
| Least privilege | Inventory identity không có write/delete |
| Error handling | 401/403/404, timeout và partial state được ghi |
| Output integrity | Không có token/password; incomplete không bị ghi complete |
| Repeatability | Có Nexus version, timestamp và script revision |

## 14. Câu hỏi tự đánh giá

1. Repository, component và asset khác nhau như thế nào?
2. Vì sao repository list endpoint chỉ có thể trả repository identity được quyền browse?
3. Endpoint nào liệt kê component và cần query parameter nào?
4. Endpoint nào liệt kê asset?
5. Một Maven component có thể chứa những asset nào?
6. Raw repository khác Maven repository về component model ra sao?
7. continuationToken có ý nghĩa gì và vì sao không được tự dựng token?
8. Tại sao script chỉ đọc trang đầu có thể tạo inventory sai nhưng không báo lỗi?
9. Khi nào dùng Components API, khi nào dùng Assets API?
10. Detail endpoint nhận component ID hoặc asset ID từ đâu?
11. Search API khác list endpoint ở mục đích nào?
12. Vì sao HTTP 200 từ search không chứng minh consumer được phép download?
13. Nexus 3.81 thay đổi điều gì liên quan URL parsing?
14. Làm sao ghi nhận inventory có phạm vi quyền hạn chế mà không tuyên bố toàn instance?
15. Vì sao inventory cần trạng thái complete/partial/failed thay vì chỉ lưu file kết quả?

**Tiêu chí hoàn thành:** người học dùng được Nexus REST API để liệt kê repository, component và asset; hiểu repository scope và quyền browse; duyệt hết pagination bằng continuationToken; lưu được ID/path/download URL/checksum theo schema thật; và tạo inventory có xử lý lỗi, bảo vệ credential, ghi nhận phạm vi cùng trạng thái hoàn thành có thể kiểm chứng.
