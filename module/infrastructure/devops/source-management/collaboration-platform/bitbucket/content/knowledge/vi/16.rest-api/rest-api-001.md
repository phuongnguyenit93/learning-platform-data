# Nhận diện REST API 2.0 của Cloud và API riêng của Data Center

Trong các nhóm dùng Bitbucket, REST API giúp tự động hóa việc đọc repository, liệt kê branch, theo dõi pull request (PR), lấy commit, quản trị webhook và hỗ trợ quy trình kiểm tra mã. Tuy nhiên, **Bitbucket Cloud** và **Bitbucket Data Center** không dùng cùng một hợp đồng REST API. Chúng có điểm chung là trao đổi qua HTTP(S) và JSON, nhưng **hostname, tiền tố đường dẫn, định danh repository, cách phân trang, xác thực và cấu trúc dữ liệu** khác nhau. Việc chép nguyên URL của Cloud vào Data Center — hoặc ngược lại — thường gây lỗi, thậm chí dẫn đến thao tác nhầm trên môi trường không mong muốn.

Bài học thuộc chương **REST API** của mô-đun **`COLLABORATION_BITBUCKET`**. Trong bối cảnh tổ chức workspace, repository Git, phân quyền, branch, PR, code review, merge checks, Bitbucket Pipelines, webhook, runner và bảo mật, người học cần **nhận diện đúng sản phẩm trước khi gọi API**, chọn endpoint và quyền tương ứng, kiểm tra phản hồi có kiểm soát.

> **Phạm vi:** Các ví dụ tham chiếu tài liệu REST **Bitbucket Cloud API 2.0** và **Bitbucket Data Center API** của Atlassian. Phiên bản Data Center thực tế phải được đối chiếu với bản đang vận hành; một số module REST bổ sung có tiền tố khác `/rest/api/...`. Đừng nhầm con số `1.0` trong đường dẫn API Data Center với **Cloud API 1.0** hoặc với phiên bản ứng dụng Data Center.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt Bitbucket Cloud và Bitbucket Data Center qua **base URL**, đường dẫn và định danh repository.
2. Nhận biết API 2.0 Cloud ở tiền tố `https://api.bitbucket.org/2.0` và API Data Center theo hostname riêng, thường ở `/rest/api/1.0` hoặc `/rest/api/latest`.
3. Chuyển đổi **mục tiêu nghiệp vụ**, không chuyển đổi máy móc URL, khi triển khai cùng một tích hợp cho hai sản phẩm.
4. Gọi thử API **chỉ đọc** để lấy repository hoặc PR trên từng nền tảng.
5. Phân biệt xác thực OAuth 2.0, Cloud API tokens và HTTP access tokens Data Center.
6. Xử lý đúng phân trang `next` của Cloud và `isLastPage/nextPageStart` của Data Center.
7. Hiểu sự khác biệt về JSON, phạm vi quyền, lỗi HTTP và các endpoint mở rộng như branch permissions.
8. Thiết kế bộ kiểm thử trước khi kết nối bot, webhook, scanner hoặc pipeline với repository thật.

## 2. REST API là gì trong Bitbucket?

REST API là giao diện HTTP(S) để ứng dụng ngoài truy cập tài nguyên và thao tác được cho phép. Một request thường có:

~~~text
METHOD  BASE_URL / RESOURCE_PATH ? QUERY
Authorization: <the scheme supported by this product and credential>
Accept: application/json
Content-Type: application/json   # Khi gửi JSON
~~~

Ví dụ thao tác:

| HTTP method | Ý nghĩa thường gặp | Ví dụ |
| --- | --- | --- |
| **GET** | Đọc trạng thái tài nguyên hoặc danh sách. | Lấy thông tin repository, PR, branch. |
| **POST** | Tạo tài nguyên hoặc kích hoạt hành động. | Tạo PR, thêm comment, trigger thao tác được hỗ trợ. |
| **PUT** | Cập nhật hoặc tạo/cập nhật ở endpoint có hợp đồng hỗ trợ. | Cập nhật cài đặt, Code Insights report Cloud. |
| **PATCH** | Cập nhật một phần nếu endpoint hỗ trợ. | Không mặc định Bitbucket nào cũng hỗ trợ PATCH cho cùng tài nguyên. |
| **DELETE** | Xóa/hủy tài nguyên nếu có quyền và endpoint hỗ trợ. | Xóa webhook trong môi trường được phê duyệt. |

**Chú ý:** Ý nghĩa thực tế của từng method do **tài liệu endpoint** quyết định. Không tự giả định POST và PUT có thể thay nhau hoặc mọi request GET đều hoàn toàn vô hại về phạm vi dữ liệu. Một script có quyền đọc vẫn có thể làm lộ metadata nhạy cảm nếu log kết quả sai nơi.

### 2.1. Không nhầm ba loại URL

- **Git clone URL:** ví dụ `git@bitbucket.org:acme-engineering/payments-api.git`, dùng để trao đổi dữ liệu Git qua SSH.
- **Trang web repository:** ví dụ `https://bitbucket.org/acme-engineering/payments-api`, dùng giao diện trình duyệt.
- **REST API URL:** ví dụ `https://api.bitbucket.org/2.0/repositories/acme-engineering/payments-api`, dùng yêu cầu HTTP có schema API.

Một đường dẫn trang PR trong trình duyệt không nhất thiết là REST endpoint; thay hostname bằng `api.bitbucket.org` mà không sửa path chưa chắc đúng. Cần lấy đường dẫn từ tài liệu API của **đúng sản phẩm**.

## 3. Nhận diện nhanh Cloud và Data Center

| Dấu hiệu | **Bitbucket Cloud** | **Bitbucket Data Center** |
| --- | --- | --- |
| Hệ thống | Dịch vụ Cloud do Atlassian vận hành. | Server/cluster do tổ chức triển khai và quản trị. |
| API base URL | **`https://api.bitbucket.org/2.0`**. | **`https://<your-bitbucket-host>/<context>/rest/api/1.0`** hoặc **`.../rest/api/latest`**. |
| Host | `api.bitbucket.org`. | Host của tổ chức, ví dụ `bitbucket.example.org`. |
| Phân cấp repository | `workspace` và `repo_slug`. | `projectKey` và `repositorySlug`, thường dưới `projects/{projectKey}/repos/{repositorySlug}`. |
| Danh sách repo | `GET /repositories/{workspace}`. | `GET /rest/api/latest/projects/{projectKey}/repos`. |
| PR | `.../pullrequests` (không gạch nối). | `.../pull-requests` (có gạch nối). |
| JSON phân trang | `values` + liên kết `next` nếu còn trang. | `values` + `isLastPage` và `nextPageStart` nếu còn trang. |
| Xác thực | OAuth 2.0 Bearer, Cloud API token, resource access token hoặc luồng được endpoint hỗ trợ. | HTTP access tokens, Basic/OAuth/cookie theo bản triển khai và cấu hình. |
| Quyền | Scope của credential và quyền trên workspace/repository. | Global/project/repository permissions, scope token và cấu hình hệ thống. |
| Tài liệu | `developer.atlassian.com/cloud/bitbucket/rest/`. | `developer.atlassian.com/server/bitbucket/rest/...`. |

**Lưu ý về context path:** Data Center có thể chạy ở gốc domain (khi đó không có `/bitbucket`) hoặc dưới một context path như `/bitbucket`. Vì vậy URL thực tế có thể là:

~~~text
https://bitbucket.example.org/rest/api/1.0/projects/PAY/repos/payments-api
https://git.example.org/bitbucket/rest/api/1.0/projects/PAY/repos/payments-api
~~~

Hai URL là **ví dụ cùng kiểu Data Center**, không phải một host công khai để thử trực tiếp. Không hard-code `/bitbucket` nếu reverse proxy đã cấu hình context khác.

## 4. Ý nghĩa của 2.0, 1.0 và latest

Các con số dễ tạo nhầm lẫn nhất:

1. **Cloud API 2.0**: API chính của Bitbucket Cloud, tiền tố `https://api.bitbucket.org/2.0`.
2. **Cloud API 1.0**: họ endpoint Cloud cũ từng xuất hiện trong tài liệu lịch sử. Nó **không phải** API Data Center. Tính khả dụng của từng endpoint cũ thay đổi theo vòng đời sản phẩm.
3. **Data Center `/rest/api/1.0`**: phiên bản module REST chuẩn của Data Center, dù **ứng dụng Data Center** thực tế có thể là bản 8.x, 9.x, 10.x hay 11.x.
4. **Data Center `/rest/api/latest`**: bí danh tới phiên bản REST được triển khai hiện hành của module đó; có thể thuận tiện, nhưng vẫn cần xác nhận tương thích khi nâng cấp ứng dụng.
5. **Tài liệu Data Center `/rest/v1100/...` trên website Developer**: con số này chọn **bản tài liệu tham khảo** (ví dụ 11.0.0), **không có nghĩa** API của server phải bắt đầu bằng `/rest/v1100`.

Ví dụ:

~~~text
# Cloud API:
https://api.bitbucket.org/2.0/repositories/acme-engineering/payments-api

# Data Center API:
https://bitbucket.example.org/rest/api/1.0/projects/PAY/repos/payments-api

# Data Center cùng tài nguyên, alias:
https://bitbucket.example.org/rest/api/latest/projects/PAY/repos/payments-api
~~~

**Nguyên tắc kỹ thuật:** Không “nâng cấp” API Data Center từ `1.0` lên `2.0` chỉ vì tài liệu Cloud dùng 2.0. Tương tự, không đưa `/rest/api/latest` vào URL Cloud. Mọi thay đổi phiên bản cần dựa trên reference cụ thể của từng sản phẩm và endpoint.

Nguồn: [Bitbucket Cloud REST API](https://developer.atlassian.com/cloud/bitbucket/rest/) và [Bitbucket Data Center REST API](https://developer.atlassian.com/server/bitbucket/rest/v1100/intro/).

## 5. So sánh tài nguyên qua ví dụ cụ thể

Giả sử cùng một nhóm Payments có:

- Cloud workspace: `acme-engineering`.
- Cloud repository slug: `payments-api`.
- Data Center project key: `PAY`.
- Data Center repository slug: `payments-api`.
- Data Center hostname: `bitbucket.example.org`.

| Nhiệm vụ | Cloud API 2.0 | Data Center REST API |
| --- | --- | --- |
| Danh sách repository theo phạm vi | `GET /repositories/acme-engineering` | `GET /rest/api/latest/projects/PAY/repos` |
| Thông tin một repository | `GET /repositories/acme-engineering/payments-api` | `GET /rest/api/latest/projects/PAY/repos/payments-api` |
| Danh sách PR | `GET /repositories/acme-engineering/payments-api/pullrequests` | `GET /rest/api/latest/projects/PAY/repos/payments-api/pull-requests` |
| Chi tiết PR | `GET /repositories/acme-engineering/payments-api/pullrequests/42` | `GET /rest/api/latest/projects/PAY/repos/payments-api/pull-requests/42` |
| Danh sách branch | `GET /repositories/acme-engineering/payments-api/refs/branches` | `GET /rest/api/latest/projects/PAY/repos/payments-api/branches` |
| Danh sách commit | `GET /repositories/acme-engineering/payments-api/commits` | `GET /rest/api/latest/projects/PAY/repos/payments-api/commits` |
| Webhook repository | `GET /repositories/acme-engineering/payments-api/hooks` | `GET /rest/api/latest/projects/PAY/repos/payments-api/webhooks` |

**Cách đọc bảng:** Các đường dẫn Cloud trong bảng được nối vào `https://api.bitbucket.org/2.0`; Data Center được nối vào **hostname + context path** của hệ thống. Đường dẫn chỉ mang ý nghĩa tương đương về mục tiêu, không chứng minh **payload, filter, quyền hay hành vi trả về** giống hệt nhau.

### 5.1. Trường hợp khác module REST

Một số chức năng Data Center nằm ở **module REST riêng**, chẳng hạn branch permissions:

~~~text
# Bitbucket Data Center - branch permissions module:
https://bitbucket.example.org/rest/branch-permissions/latest/projects/PAY/repos/payments-api/restrictions
~~~

Không phải mọi endpoint Data Center đều nằm dưới `/rest/api/1.0`. Với Cloud, branch restrictions là chức năng riêng trong API Cloud và phải tra nhóm endpoint tương ứng. Những tính năng tích hợp như **Code Insights**, build statuses, merge checks, webhook hoặc runner có thể khác đáng kể về mô hình sản phẩm và phiên bản.

**Đừng chuyển đổi bằng phép thay chuỗi** kiểu “Cloud `/repositories` → DC `/projects`” rồi gửi tất cả body giống nhau. Hãy đối chiếu từng thao tác.

## 6. Xác thực: cùng HTTP nhưng khác hệ thống token

### 6.1. Bitbucket Cloud

Các cách phổ biến trong tài liệu Cloud:

- **OAuth 2.0 access token:** gửi `Authorization: Bearer <access-token>` tới `https://api.bitbucket.org`.
- **Atlassian API token** cho Bitbucket Cloud: tài liệu hiện hành hướng dẫn **HTTP Basic Authentication**, username là **email Atlassian**, password là API token. Loại này khác OAuth Bearer.
- **Repository/project/workspace access tokens:** credential gắn với tài nguyên, có scope/phạm vi riêng; cách xác thực và giới hạn endpoint phải theo tài liệu của **chính loại token** đó.
- **App passwords:** đã bị Atlassian đánh dấu **deprecated**; nên ưu tiên API tokens và phương thức hiện hành thay vì xây tích hợp mới phụ thuộc app password.

Ví dụ đọc một repository bằng **OAuth 2.0 Bearer token** đã được cấp quyền thích hợp:

~~~bash
CLOUD_API="https://api.bitbucket.org/2.0"
WORKSPACE="acme-engineering"
REPO="payments-api"

# CLOUD_OAUTH_TOKEN được cấp qua luồng OAuth hợp lệ và truyền từ secret store.
curl --fail --silent --show-error \
  --request GET \
  --url "$CLOUD_API/repositories/$WORKSPACE/$REPO" \
  --header "Authorization: Bearer $CLOUD_OAUTH_TOKEN" \
  --header "Accept: application/json"
~~~

Nếu dùng Cloud **API token cá nhân** thay cho OAuth, cần sử dụng **Basic HTTP** theo hướng dẫn API token, chứ không chỉ đổi tên biến nhưng giữ Bearer. Khi triển khai, tránh đưa token vào command line/log nếu runner có thể để lộ trong process list hoặc trace; sử dụng secret manager và cơ chế client bảo mật được duyệt.

**Lưu ý cập nhật 2026:** Tài liệu Cloud hiện ghi nhận từ **04/05/2026**, các lời gọi API sử dụng OAuth 2.0 phải gửi access token dạng Bearer tới `https://api.bitbucket.org`. Không áp dụng ví dụ OAuth qua host khác trong bài viết cũ mà không kiểm tra thông báo hiện hành.

Nguồn: [Bitbucket Cloud — Authentication methods](https://developer.atlassian.com/cloud/bitbucket/rest/).

### 6.2. Bitbucket Data Center

Data Center sử dụng cơ chế xác thực của **instance được triển khai**. Tài liệu hiện hành mô tả **HTTP access tokens**, ngoài các lựa chọn Basic/OAuth/session tùy cấu hình. Token có thể gắn với user, project hoặc repository theo khả năng phiên bản và giới hạn của quản trị viên.

Ví dụ đọc repository với **HTTP access token hỗ trợ Bearer**:

~~~bash
DC_BASE="https://bitbucket.example.org"
PROJECT_KEY="PAY"
REPO="payments-api"

# DC_HTTP_TOKEN là token hợp lệ do hệ thống Data Center cấp, không phải Cloud token.
curl --fail --silent --show-error \
  --request GET \
  --url "$DC_BASE/rest/api/latest/projects/$PROJECT_KEY/repos/$REPO" \
  --header "Authorization: Bearer $DC_HTTP_TOKEN" \
  --header "Accept: application/json"
~~~

Nếu Data Center dùng context path `/bitbucket`, đặt `DC_BASE` thành `https://git.example.org/bitbucket`. Cần xác minh loại token hỗ trợ Bearer ở phiên bản/cấu hình hiện tại; một số môi trường yêu cầu Basic hoặc phương thức do quản trị viên chấp thuận. **Token Cloud không tự dùng được tại Data Center và token DC không có quyền tại Cloud.**

Theo tài liệu Data Center, nếu dùng **Basic Auth** với token cấp ở **project/repository**, username thường là `x-token-auth`. Không giả định username email Atlassian của Cloud dùng được cho instance DC.

Nguồn: [Bitbucket Data Center — HTTP access tokens](https://confluence.atlassian.com/bitbucketserver/http-access-tokens-939515499.html).

### 6.3. Quyền truy cập và scope

| Nhu cầu | Cloud | Data Center |
| --- | --- | --- |
| Đọc repository private | Token có **scope đọc phù hợp** và quyền truy cập vào repo. | Token/user có **REPO_READ** hoặc quyền được cấu hình tương đương. |
| Đọc PR | Scope/permission truy cập PR theo reference endpoint. | Quyền đọc repo/PR theo reference DC. |
| Viết comment PR | Scope ghi PR/comment được endpoint yêu cầu. | Quyền theo repo/PR và chính sách người dùng. |
| Cài webhook | Scope/permission quản lý hook, thường cần quyền cao hơn chỉ đọc. | Quyền quản trị repo/project theo API webhook. |
| Merge PR | Quyền merge + branch restrictions + merge checks. | Quyền và hook/merge checks/branch permissions trên DC. |

Không chỉ nhìn thấy HTTP 200 ở endpoint đọc rồi kết luận token có thể tạo PR hoặc merge. **Scope credential và quyền của danh tính** cùng quyết định một hành động. Hãy dùng một credential riêng cho mỗi tích hợp và loại tài nguyên khi phù hợp; không cấp admin workspace/project để chạy một báo cáo chỉ đọc.

## 7. Khác biệt định dạng phản hồi JSON

Cả hai đều trả JSON với nhiều trường quen thuộc như `id`, `name`, `slug`, `links`, `values`, nhưng **schema không giống nhau**.

### 7.1. Ví dụ Cloud (rút gọn)

~~~json
{
  "type": "repository",
  "uuid": "{example-repository-uuid}",
  "name": "Payments API",
  "slug": "payments-api",
  "full_name": "acme-engineering/payments-api",
  "is_private": true,
  "links": {
    "html": { "href": "https://bitbucket.org/acme-engineering/payments-api" }
  }
}
~~~

Đây là cấu trúc minh họa một số trường tiêu biểu, **không phải payload đầy đủ** của response thực tế. Trường `uuid`/`full_name` là các đặc điểm thuận tiện của Cloud; không thay chúng máy móc bằng `project.key` ở DC.

### 7.2. Ví dụ Data Center (rút gọn)

~~~json
{
  "id": 123,
  "slug": "payments-api",
  "name": "Payments API",
  "scmId": "git",
  "project": {
    "key": "PAY",
    "name": "Payments"
  },
  "links": {
    "self": [
      { "href": "https://bitbucket.example.org/projects/PAY/repos/payments-api" }
    ]
  }
}
~~~

Data Center thường có **project key, repository numeric ID, project object**, và `links.self` có thể ở dạng mảng trong một số tài nguyên. Không nên giả định `links.html.href` luôn có hoặc cùng cách biểu diễn.

### 7.3. Hợp đồng của client

Khi viết code dùng chung cho hai nền tảng, nên có **hai adapter**:

~~~text
BitbucketService
  ├── CloudAdapter
  │     GET /2.0/repositories/{workspace}/{repo_slug}
  │     parse: full_name, uuid, links, ...
  └── DataCenterAdapter
        GET /rest/api/latest/projects/{projectKey}/repos/{slug}
        parse: id, project.key, links, ...
~~~

Bộ xử lý nên chuyển response thành một **mô hình nội bộ tối giản**:

~~~json
{
  "provider": "bitbucket-cloud-or-datacenter",
  "repositoryKey": "internal-repository-id",
  "displayName": "Payments API",
  "webUrl": "https://trusted-host.example/path-to-repository",
  "private": true
}
~~~

Các giá trị của ví dụ trên là **hợp đồng nội bộ do đội thiết kế**, không phải JSON của API Bitbucket. Với trường thiếu hoặc khác loại, hãy xử lý rõ ràng thay vì ép mọi response vào một schema Cloud.

## 8. Khác biệt phân trang: Cloud `next`, Data Center `nextPageStart`

Dữ liệu repository/PR/commit thường vượt quá một trang. Hai sản phẩm dùng phương pháp phân trang khác nhau; đây là một trong những lỗi tích hợp phổ biến nhất.

### 8.1. Cloud: đi theo URL `next`

Ví dụ phản hồi Cloud (rút gọn):

~~~json
{
  "pagelen": 10,
  "values": [
    { "slug": "payments-api" },
    { "slug": "payments-web" }
  ],
  "next": "https://api.bitbucket.org/2.0/repositories/acme-engineering?page=2"
}
~~~

**Quy tắc:** Khi response có `next`, client gửi request GET đến **chính URL mà server trả về**; khi không còn `next`, dừng.

- Không tự tăng `page` vì một số API Cloud dùng phân trang kiểu iterator với token/định danh không đoán trước.
- `size`, `page` và `previous` có thể **không có** trong một số response.
- `pagelen` là giới hạn/phạm vi một trang, không chứng minh đã lấy đủ dữ liệu.
- Nếu người dùng có quyền xem thêm repository hoặc dữ liệu thay đổi giữa các trang, cần thiết kế tính nhất quán phù hợp.

~~~text
url = first_cloud_url
while url exists:
    response = GET(url, cloud_credentials)
    process(response.values)
    url = response.next if present else null
~~~

**Bảo mật:** Khi tự động theo `next`, client cần kiểm tra URL thực sự thuộc API host/HTTPS được phép và không vô tình chuyển Bearer token sang một host ngoài danh sách tin cậy. Với client HTTP an toàn, tránh tự động gửi Authorization trên redirect sang domain lạ.

### 8.2. Data Center: dùng `start` và `nextPageStart`

Ví dụ Data Center (rút gọn):

~~~json
{
  "size": 2,
  "limit": 25,
  "isLastPage": false,
  "values": [
    { "slug": "payments-api" },
    { "slug": "payments-web" }
  ],
  "start": 0,
  "nextPageStart": 25
}
~~~

**Quy tắc:** Nếu `isLastPage: false`, lấy **`nextPageStart` của server** rồi gửi request tiếp theo với `?start=<nextPageStart>`. Khi `isLastPage: true`, dừng.

~~~text
start = 0
loop:
    response = GET(dc_endpoint with query start=start, dc_credentials)
    process(response.values)
    if response.isLastPage:
        break
    start = response.nextPageStart
~~~

Không dùng phép tính `start + limit` hoặc `start + size` để tìm trang kế tiếp. Tài liệu Atlassian nhấn mạnh các giá trị `nextPageStart` **không nhất thiết liên tục**, và server có thể áp dụng giới hạn `limit` thấp hơn yêu cầu do chính sách tài nguyên.

### 8.3. Bảng so sánh phân trang

| Thuộc tính | Cloud | Data Center |
| --- | --- | --- |
| Mảng kết quả | `values` | `values` |
| Dấu hiệu còn trang | Có `next`. | `isLastPage: false`. |
| Cách lấy trang tiếp | Đi theo URL `next`. | `start=<nextPageStart>`. |
| Điều không nên làm | Tự tạo `?page=N+1`. | Tự tính `start + limit`. |
| Trường có thể thiếu | `size`, `page`, `previous`. | `nextPageStart` không có khi là trang cuối. |
| Ghi chú | Có list-based và iterator-based pagination. | Có `limit` có thể bị server giới hạn. |

Nguồn: [Cloud REST — Pagination](https://developer.atlassian.com/cloud/bitbucket/rest/intro/) và [Data Center REST — Paged APIs](https://developer.atlassian.com/server/bitbucket/rest/v1100/intro/).

## 9. Query, filter và giới hạn dữ liệu

### 9.1. Cloud hỗ trợ `q`, `sort`, `fields` trên nhiều endpoint

Ví dụ:

~~~text
GET /2.0/repositories/acme-engineering?q=is_private=true
GET /2.0/repositories/acme-engineering?sort=-updated_on
GET /2.0/repositories/acme-engineering?fields=values.slug,next
~~~

Những biểu thức chỉ minh họa ý tưởng lọc/sắp xếp/giảm trường; cú pháp và field cần tham khảo từng API operation. Query string phải được **URL-encode** khi chứa dấu cách hoặc ký tự đặc biệt. Không mặc định mọi endpoint Cloud đều hỗ trợ cùng một trường.

### 9.2. Data Center có query parameter theo từng operation

Data Center có các tham số như `start`, `limit`, `filter`, `state` hoặc `order` **tùy endpoint**. Không thể mặc nhiên đưa `q`/`sort`/`fields` theo kiểu Cloud sang DC và mong nhận kết quả giống nhau.

Nếu cần chỉ các PR đang mở, hãy tìm đúng tham số trong tài liệu **Get pull requests for repository** của phiên bản Data Center đang vận hành. Không tự xây query từ ví dụ Cloud mà chưa xem hợp đồng endpoint.

## 10. Ví dụ đọc PR an toàn trên hai nền tảng

### 10.1. Cloud

~~~bash
CLOUD_BASE="https://api.bitbucket.org/2.0"
WORKSPACE="acme-engineering"
REPO="payments-api"

curl --fail --silent --show-error \
  --request GET \
  --url "$CLOUD_BASE/repositories/$WORKSPACE/$REPO/pullrequests" \
  --header "Authorization: Bearer $CLOUD_OAUTH_TOKEN" \
  --header "Accept: application/json"
~~~

Kết quả là danh sách PR Cloud có phân trang. Với một PR cụ thể, dùng `.../pullrequests/42`; không tự dùng `pull-requests` như Data Center.

### 10.2. Data Center

~~~bash
DC_BASE="https://bitbucket.example.org"
PROJECT_KEY="PAY"
REPO="payments-api"

curl --fail --silent --show-error \
  --request GET \
  --url "$DC_BASE/rest/api/latest/projects/$PROJECT_KEY/repos/$REPO/pull-requests?start=0&limit=25" \
  --header "Authorization: Bearer $DC_HTTP_TOKEN" \
  --header "Accept: application/json"
~~~

Data Center dùng đường dẫn `pull-requests` và phân trang `start`/`limit` theo hợp đồng. Với một PR cụ thể, thêm `/42` sau `pull-requests`. Đừng tự suy rằng thông tin reviewer, approvals và merge status trong JSON có cùng field, giá trị và cấu trúc giữa hai nền tảng.

## 11. API của các tính năng cộng tác cũng khác nhau

### 11.1. Branch restrictions và merge checks

- **Cloud:** kiểm tra nhóm endpoint branch restrictions, repository permissions và pull requests trong REST API 2.0.
- **Data Center:** branch permissions có module `/rest/branch-permissions/latest/...`, các hạn chế và điều kiện merge/hook có các endpoint Data Center tương ứng.
- **Không được** mang nguyên body tạo branch restriction từ Cloud sang DC. Một hệ thống có thể biểu diễn pattern/actor/permission khác và đòi role khác.

Việc một API trả `200` khi đọc restrictions không đủ chứng minh mọi lệnh push/merge được chặn như dự kiến. Sau khi đổi chính sách, cần thử bằng tài khoản đại diện trong repository thử nghiệm.

### 11.2. Webhook

- **Cloud:** các endpoint repository hooks dưới `/2.0/repositories/{workspace}/{repo_slug}/hooks`.
- **Data Center:** webhook repository thường dưới `/rest/api/latest/projects/{projectKey}/repos/{slug}/webhooks`.
- Payload event, tên event, header chữ ký, cách cấu hình secret và retry có thể khác. Receiver phải có **provider-specific parser và signature verification**, không chỉ dựa vào một JSON schema chung.

Một webhook gửi thành công không tự cấp quyền sửa mã hoặc triển khai. Hãy xác thực nguồn, idempotency/event ID và quyền của hành động tiếp theo.

### 11.3. Code Insights và build status

- Cloud Code Insights dùng API Cloud, ví dụ `/2.0/repositories/{workspace}/{repo_slug}/commit/{commit}/reports/{reportId}`.
- Data Center Insights có hợp đồng REST và định danh report riêng theo phiên bản/module.
- Report `PASSED` không tự thay thế Bitbucket Pipelines/build status hoặc merge checks; phải kiểm tra policy gating thực tế.

### 11.4. Jira integration và deployment

Khi tích hợp Jira hoặc công cụ phát hành:
- Không suy ra một work item Jira được chuyển `Done` chỉ vì PR đã merge.
- Không dùng token được cấp cho Jira Cloud như credential Data Center Bitbucket.
- Không coi branch name như `release/prod` là bằng chứng đã phê duyệt production.
- Kiểm tra API của Bitbucket và Jira **riêng theo nền tảng**; đây là các sản phẩm có auth/URL khác nhau.

## 12. Thiết kế client hỗ trợ cả hai sản phẩm

Một ứng dụng tổ chức có thể cần đọc PR từ các repository Cloud và một cluster DC. Thiết kế an toàn là tách **driver/adapter theo provider**.

~~~mermaid
flowchart TD
    U["Job: list pull requests"] --> S{"Provider đã cấu hình?"}
    S -->|"bitbucket-cloud"| C["Cloud adapter"]
    S -->|"bitbucket-datacenter"| D["Data Center adapter"]
    C --> C1["api.bitbucket.org/2.0"]
    D --> D1["server-host/rest/api/latest"]
    C1 --> P1["parse Cloud JSON; follow next"]
    D1 --> P2["parse DC JSON; follow nextPageStart"]
    P1 --> N["Normalize into internal PR model"]
    P2 --> N
    N --> X["Policy / reporting / audit"]
~~~

### 12.1. Provider được cấu hình rõ, không suy luận mơ hồ

Ví dụ cấu hình nội bộ, **không phải file Bitbucket tự nhận**:

~~~yaml
integrations:
  - name: payments-cloud
    provider: bitbucket-cloud
    api_base_url: https://api.bitbucket.org/2.0
    workspace: acme-engineering
    credential_ref: secret-manager/bitbucket/cloud-payments-read
  - name: payments-dc
    provider: bitbucket-datacenter
    api_base_url: https://bitbucket.example.org/rest/api/latest
    project_key: PAY
    credential_ref: secret-manager/bitbucket/dc-payments-read
~~~

Không dùng địa chỉ do request không tin cậy cung cấp để tùy ý thay `api_base_url` rồi gửi token vào đó; phải có **allowlist hostname, TLS và credential binding cho từng provider**. Mỗi adapter kiểm tra response schema, phân trang, auth và lỗi HTTP của mình.

### 12.2. Không tự động đoán hệ thống bằng hostname duy nhất

Hostname Cloud API là tín hiệu mạnh, nhưng doanh nghiệp có thể đặt **reverse proxy, gateway hoặc DNS alias** cho Data Center. Vì vậy ứng dụng nên được **cấu hình provider tường minh**, xác minh bằng tài liệu instance và một GET read-only thành công. Không tự thử một loạt endpoint có quyền ghi để “dò xem” server là loại nào.

## 13. Xử lý lỗi HTTP, quota và retry

| Mã hoặc tình huống | Ý nghĩa phổ biến | Hướng xử lý an toàn |
| --- | --- | --- |
| **200 OK** | GET hoặc thao tác hợp lệ trả dữ liệu. | Xác minh schema và đúng tài nguyên. |
| **201 Created** | Tài nguyên mới được tạo. | Ghi nhận ID/link chính thức. |
| **202 Accepted** | Hệ thống đã nhận việc nhưng có thể xử lý bất đồng bộ. | Kiểm tra trạng thái theo contract; không coi đã hoàn tất. |
| **204 No Content** | Thành công không có body, tùy endpoint. | Không cố parse body thành JSON. |
| **400 Bad Request** | Tham số/body không hợp lệ. | Đối chiếu method, field, kiểu dữ liệu và API reference đúng sản phẩm. |
| **401 Unauthorized** | Thiếu/sai xác thực, token hết hạn. | Kiểm tra auth scheme, expiration; không ghi token vào log. |
| **403 Forbidden** | Không có quyền hoặc policy từ chối. | Kiểm tra token scope, quyền repo, branch/hook policy. |
| **404 Not Found** | Sai URL/tài nguyên, bị ẩn bởi quyền hoặc sai context. | Kiểm tra host, path, project/workspace, slug và quyền. |
| **409 Conflict** | Trạng thái tài nguyên xung đột (nếu endpoint báo). | Đọc lại trạng thái trước khi retry. |
| **429 Too Many Requests** | Bị giới hạn tốc độ nếu nền tảng trả mã này. | Tôn trọng header retry và dùng backoff. |
| **5xx** | Sự cố server/gateway tạm thời. | Thử lại có giới hạn và có theo dõi. |
| **TLS/certificate error** | Chứng chỉ sai, CA chưa được tin cậy, proxy lỗi. | Cấu hình CA/hostname đúng; **không dùng `-k` để tắt kiểm tra TLS**. |

**Quy tắc retry:** GET read-only thường dễ thử lại hơn thao tác POST tạo PR hoặc kích hoạt merge. Với lệnh ghi, kiểm tra trạng thái server, dùng idempotency khi API hỗ trợ và tránh tạo trùng tài nguyên. Chỉ thử lại khi hiểu việc xảy ra với request trước đó. Phân trang và các request có nhiều kết quả cần giới hạn số trang/tổng số bản ghi để không tạo tải không cần thiết lên server.

### 13.1. Bảo vệ dữ liệu khi debug

Không gửi vào ticket/log:
- Authorization header, Bearer token, Basic encoded credential.
- Cookie/session ID, webhook secret hoặc mật khẩu.
- Response chứa code private hoặc thông tin người dùng vượt phạm vi cần thiết.

Thay bằng metadata an toàn: provider, endpoint path **đã bỏ token/query nhạy cảm**, HTTP status, request ID nếu có, timestamp, workspace/project key, và thông báo lỗi đã khử bí mật.

## 14. Bài tập thực hành: cùng mục tiêu, hai API khác nhau

### 14.1. Bối cảnh

Nhóm Payments có:
- Một Bitbucket Cloud workspace `acme-engineering` với repository `payments-api`.
- Một Bitbucket Data Center cluster nội bộ tại `bitbucket.example.org`, project `PAY`, repository `payments-api`.
- Hai credential **chỉ đọc** được cấp hợp lệ, lưu riêng theo từng provider.

Yêu cầu: **liệt kê repository và PR**, không sửa quyền, không merge, không tạo webhook.

### 14.2. Các bước

1. **Xác định provider:** Ghi hai giá trị `bitbucket-cloud` và `bitbucket-datacenter` vào bảng cấu hình.
2. **Xác nhận base URL:** Cloud phải dùng `api.bitbucket.org/2.0`; DC dùng hostname tổ chức và `/rest/api/latest` hoặc `/rest/api/1.0` theo phiên bản.
3. **Đối chiếu credential:** Cloud OAuth Bearer hoặc phương thức Cloud được duyệt; DC HTTP access token của instance. Không tráo token.
4. **GET repository:** Gửi lệnh đọc một repo theo từng URL đã xác minh và kiểm tra code HTTP.
5. **Quan sát JSON:** So sánh `uuid/full_name` Cloud với `project.key/id` DC; ghi danh sách trường client thật sự cần.
6. **GET danh sách PR:** Cloud `pullrequests`, DC `pull-requests`; so sánh state, reviewers và links.
7. **Kiểm tra phân trang:** Tạo/quan sát đủ số PR trên môi trường test để Cloud xuất hiện `next`; Data Center có `isLastPage` và `nextPageStart`. Lấy đủ các trang.
8. **Kiểm tra read-only:** Dùng token chỉ đọc, không thử các thao tác POST/PUT/DELETE trên kho production.
9. **Thử lỗi có kiểm soát:** Gọi sai slug **trên repository test** để ghi nhận 404; dùng credential test thiếu quyền nếu có phê duyệt để quan sát 401/403.
10. **Ghi kết quả:** URL đã khử dữ liệu nhạy cảm, provider, status, schema rút gọn, số bản ghi và điểm khác biệt.
11. **Thiết kế adapter:** Viết mô hình nội bộ `RepositorySummary` và `PullRequestSummary` không phụ thuộc hoàn toàn JSON Cloud.
12. **Kiểm tra bảo mật:** Không có token trong shell history, log, ảnh hoặc tệp nộp bài; mọi host ngoài danh sách tin cậy bị từ chối.

### 14.3. Bảng đánh giá

| Tiêu chí | Kết quả mong đợi |
| --- | --- |
| Nhận diện URL | Biết `api.bitbucket.org/2.0` khác `<host>/rest/api/1.0`. |
| Nhận diện repo | Phân biệt `workspace/repo_slug` và `projectKey/repositorySlug`. |
| PR endpoint | Cloud `pullrequests`, DC `pull-requests`. |
| Xác thực | Mỗi token dùng đúng provider và auth scheme. |
| JSON | Không parse Cloud và DC bằng một schema cứng. |
| Phân trang | Cloud theo `next`; DC theo `nextPageStart`. |
| An toàn | Không lộ credential, không thực hiện lệnh ghi thật. |
| Khả năng mở rộng | Adapter có thể bổ sung branch/commit/webhook theo từng nền tảng. |

## 15. Chẩn đoán nhanh khi API không hoạt động

| Hiện tượng | Nguyên nhân khả dĩ | Cách kiểm tra |
| --- | --- | --- |
| Cloud trả 404 khi dùng `/rest/api/1.0`. | Đang dùng path Data Center trên hostname Cloud. | Kiểm tra product và base URL `/2.0`. |
| DC trả 404 với `/2.0/repositories/...`. | Đang dùng Cloud path trên hostname DC. | Đối chiếu `/rest/api/latest/projects/.../repos/...`. |
| DC trả 404 dù project key có thật. | Sai context path, chữ hoa project key hoặc repo slug. | Kiểm tra URL của instance và reference version. |
| Cloud token bị 401. | Dùng sai scheme, token hết hạn hoặc gửi sai host. | Kiểm tra OAuth Bearer vs API token Basic và expiry. |
| DC token bị 403. | Scope/quyền project/repo không đủ. | Kiểm tra HTTP token và permission trên DC. |
| Chỉ lấy một phần PR. | Không phân trang hoặc dừng sớm. | Cloud theo `next`, DC theo `isLastPage/nextPageStart`. |
| Client parse lỗi `links`. | JSON Cloud/DC khác kiểu mảng/object. | Dùng model/adapter riêng, kiểm tra schema. |
| Filter Cloud không hoạt động ở DC. | Tham số `q`/`fields` không được endpoint DC hỗ trợ. | Tra reference của operation DC. |
| Code Insights không hiện. | Dùng endpoint/payload sai sản phẩm hoặc commit. | Xác minh API module và commit SHA. |
| Thao tác merge thất bại dù có write. | Branch restrictions, merge checks hoặc permission. | Đọc trạng thái PR và chính sách, không bypass admin. |
| Webhook không đến nơi. | Event/schema, network, signature khác provider. | Xác minh event type, secret, proxy, log an toàn. |
| Lệnh hoạt động trên test nhưng fail production. | Phiên bản DC, quyền hoặc reverse proxy khác. | Ghi rõ host/version/base path và so sánh cài đặt. |

Thứ tự chẩn đoán nên là: **provider → hostname/context → API family/version → path/ID → auth/scope → params → JSON/pagination → policy và hạ tầng**.

## 16. Checklist trước khi viết tích hợp Bitbucket

**Nhận diện sản phẩm**
- [ ] Đã ghi rõ tích hợp với Bitbucket Cloud hay Data Center.
- [ ] Đã lưu base URL của đúng sản phẩm và đúng instance.
- [ ] Đã phân biệt Cloud API 2.0 với Data Center `/rest/api/1.0`/`latest`.
- [ ] Đã xác minh workspace/repo slug hoặc project key/repository slug.

**Gọi API**
- [ ] Đã xem reference endpoint và HTTP method đúng phiên bản.
- [ ] Credential có đúng scheme và quyền, lưu trong secret manager.
- [ ] Các biến URL/query được mã hóa an toàn.
- [ ] Có xử lý response lỗi, timeout, retry có giới hạn.
- [ ] Phân trang Cloud theo `next`, Data Center theo `nextPageStart`.
- [ ] Có adapter parse JSON riêng và test schema.

**Bảo mật và vận hành**
- [ ] Không hard-code hostname tùy ý hoặc gửi token theo redirect không tin cậy.
- [ ] Không có password/token trong source, log, URL hoặc artifact.
- [ ] Chỉ dùng quyền cần thiết; phân tách credential đọc, review, webhook, deployment.
- [ ] Không tự suy quyền merge từ HTTP GET hoặc trạng thái Jira.
- [ ] Đã kiểm thử trên repository/instance thử nghiệm được cấp quyền.
- [ ] Có owner theo dõi vòng đời API, thay đổi phiên bản và tài liệu Atlassian.
- [ ] Nếu tích hợp cả hai provider, không dùng phép thay chuỗi URL thay cho hai adapter.

## 17. Tài liệu tham khảo Atlassian

1. [Bitbucket Cloud REST APIs — Overview, authentication, pagination](https://developer.atlassian.com/cloud/bitbucket/rest/): base URL `/2.0`, token/API token, OAuth, fields, `next`.
2. [Bitbucket Cloud — Repositories REST endpoints](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-repositories/): thao tác với workspace/repository và schema.
3. [Bitbucket Cloud — Pullrequests REST endpoints](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-pullrequests/): `pullrequests` và các thao tác PR.
4. [Bitbucket Data Center REST API — Intro (v11.0 reference)](https://developer.atlassian.com/server/bitbucket/rest/v1100/intro/): URI `/rest/api/1.0`, xác thực và pagination `nextPageStart`.
5. [Bitbucket Data Center — Project API](https://developer.atlassian.com/server/bitbucket/rest/v1100/api-group-project/): `projects/{projectKey}/repos`.
6. [Bitbucket Data Center — Repository API](https://developer.atlassian.com/server/bitbucket/rest/v1100/api-group-repository/): branch, commit, webhook, dữ liệu repository và module hỗ trợ.
7. [Bitbucket Data Center — HTTP access tokens](https://confluence.atlassian.com/bitbucketserver/http-access-tokens-939515499.html): cách xác thực, quyền và bảo quản token.

## 18. Ghi nhớ

**Bitbucket Cloud API 2.0** bắt đầu từ **`https://api.bitbucket.org/2.0`** và thường nhận diện repository theo **workspace + repo_slug**, PR qua **`pullrequests`**, phân trang qua **`next`**. **Bitbucket Data Center API** nằm ở **hostname/context riêng**, thường là **`/rest/api/1.0`** hoặc **`/rest/api/latest`**, nhận diện repository theo **projectKey + repositorySlug**, PR qua **`pull-requests`**, phân trang qua **`isLastPage/nextPageStart`**. Con số `1.0` ở Data Center **không phải Cloud 1.0** và `latest` không phải URL Cloud. Khi viết tích hợp, hãy xác nhận đúng sản phẩm và phiên bản, dùng credential riêng theo quyền tối thiểu, parse schema đúng, theo dõi lỗi và kiểm thử các thao tác trên môi trường được phép. **Không thể thay thế việc hiểu hai API bằng thao tác đổi hostname hoặc đổi một đoạn path.**
