# Tạo, truy vấn và cập nhật pull request bằng Bitbucket Cloud REST API

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Xác định đúng endpoint **Bitbucket Cloud REST API 2.0** để tạo, liệt kê, đọc chi tiết và cập nhật một **pull request (PR)** trong repository.
2. Sử dụng xác thực phù hợp, hiểu quyền truy cập repository và các scope đọc/ghi pull request; không đưa token vào mã nguồn, PR description hoặc log.
3. Tạo PR bằng **`POST`** với `title`, `source` và `destination`; thêm `description`, `reviewers`, `draft` hoặc `close_source_branch` khi được hỗ trợ.
4. Truy vấn PR bằng **`GET`**, lọc với `q`, sắp xếp với `sort`, duyệt phân trang và đọc các trường `id`, `state`, `source`, `destination`, `author`, `reviewers`, `links`.
5. Cập nhật PR **đang mở** bằng **`PUT`**; phân biệt cập nhật metadata với push code, review, approval, merge và decline.
6. Viết một quy trình automation an toàn: kiểm tra trạng thái hiện tại, tránh tạo PR trùng, xử lý lỗi HTTP, xác minh kết quả sau thao tác và phát hiện nguy cơ cập nhật đồng thời.
7. Liên hệ PR API với **code review, merge checks, branch restrictions, Bitbucket Pipelines, webhook, runner và bảo mật** trong quy trình DevOps cộng tác.

Bài thuộc chương **REST API** của mô-đun **COLLABORATION_BITBUCKET**. Người học đang quản lý cộng tác Git trên Bitbucket qua workspace, repository, quyền truy cập, branch, pull request và code review. API hữu ích khi cần tạo PR theo mẫu, lập dashboard các PR đang mở, cập nhật mô tả theo Jira work item hoặc tích hợp PR vào hệ thống nội bộ. **Tự động hóa không có nghĩa bỏ qua reviewer hay quyền kiểm soát phát hành.**

> **Phạm vi:** Các ví dụ sử dụng **Bitbucket Cloud REST API v2.0** tại `https://api.bitbucket.org/2.0`, **không phải** API Bitbucket Data Center `/rest/api/latest/projects/...`. Mọi workspace/repo, branch, PR ID, UUID, SHA và trạng thái minh họa là giả định. Đường dẫn, scope, khả năng cập nhật và thông báo lỗi có thể đổi theo sản phẩm/gói/quyền; đối chiếu tài liệu Atlassian hiện hành trước khi áp dụng lên môi trường thật. **Chỉ gửi POST/PUT trong sandbox hoặc tài nguyên đã được phê duyệt.**

## 1. REST API giúp quản lý pull request ở những đâu?

### 1.1. Tình huống cụ thể

Giả sử workspace `acme-engineering` có project `COMMERCE` và repository `checkout-api`. Một developer push branch `feature/PAY-142-validate-quantity` và muốn đề nghị merge vào `main`.

Với giao diện Bitbucket, người đó bấm **Create pull request**. Với REST API, có thể thực hiện tương đương bằng JSON và HTTPS:

```mermaid
flowchart TD
    A["Git: push feature branch"] --> B["POST /pullrequests<br/>Tạo PR ở repository đích"]
    B --> C["GET /pullrequests<br/>Theo dõi danh sách/trạng thái"]
    C --> D["GET /pullrequests/{id}<br/>Đọc PR và revision"]
    D --> E["PUT /pullrequests/{id}<br/>Sửa title/description khi cần"]
    E --> F["Code review + Pipelines<br/>merge checks"]
    F --> G{"Đủ điều kiện theo policy?"}
    G -- "Chưa" --> H["Sửa mã hoặc hoàn thiện review"]
    H --> D
    G -- "Rồi" --> I["Merge qua quy trình được phép"]
```

**POST tạo PR không push source branch giúp bạn**, còn **PUT mô tả PR không sửa nội dung Git**. Muốn thay mã, developer phải làm việc với Git, push commit, rồi review lại diff mới.

### 1.2. Địa chỉ REST API Cloud

Base URL:

```text
https://api.bitbucket.org/2.0
```

Các thao tác cốt lõi:

| Mục đích | HTTP method | Endpoint tương đối | Thành công điển hình |
| --- | --- | --- | --- |
| **Liệt kê PR** | `GET` | `/repositories/{workspace}/{repo_slug}/pullrequests` | `200 OK`, JSON phân trang |
| **Tạo PR** | `POST` | `/repositories/{workspace}/{repo_slug}/pullrequests` | `201 Created`, PR JSON và thường có header `Location` |
| **Đọc PR cụ thể** | `GET` | `/repositories/{workspace}/{repo_slug}/pullrequests/{pull_request_id}` | `200 OK` |
| **Cập nhật PR** | `PUT` | `/repositories/{workspace}/{repo_slug}/pullrequests/{pull_request_id}` | `200 OK`, PR JSON đã cập nhật |

**Không nhầm `pullrequests` với `pull-requests`**: endpoint Cloud v2 dùng `pullrequests` liền chữ. Trong Cloud, `workspace` và `repo_slug` nhận diện repository; không chèn Jira project key hoặc repository UUID vào những vị trí URL chỉ chấp nhận workspace/slug theo hợp đồng API.

### 1.3. Repository trong URL là repository đích

Giả sử PR lấy mã từ fork `mai-labs/checkout-api` và đề nghị vào repository gốc `acme-engineering/checkout-api`. Lời gọi **tạo PR** phải gửi tới:

```text
POST /2.0/repositories/acme-engineering/checkout-api/pullrequests
```

**Không** gửi đến URL fork chỉ vì nhánh nguồn nằm ở đó. JSON sẽ khai báo repository nguồn trong `source.repository`. Với PR cùng repo, chỉ cần `source.branch.name` và repository đích trên URL.

## 2. Chuẩn bị quyền truy cập và xác thực

### 2.1. Điều kiện cần có

Trước khi gọi API:

- Có repository thật, branch nguồn đã push và branch đích tồn tại.
- Đã xác định chính xác **workspace ID**, **repository slug** và tên các branch.
- Tài khoản hoặc service identity có quyền repository/PR phù hợp.
- Token đủ **scope** cho thao tác định làm; không dùng tài khoản Admin nếu chỉ cần quyền hạn chế.
- PR dự kiến được tạo trong repo sandbox hoặc đã có sự đồng ý theo quy trình.
- Không dùng token người khác; secret phải được cấp và quản trị hợp lệ.

### 2.2. Quyền và scopes

Theo tài liệu Atlassian Bitbucket Cloud cho PR endpoints:

| Thao tác | OAuth 2.0 / Connect scope | Forge / Atlassian API token scopes được tài liệu nêu |
| --- | --- | --- |
| `GET` list/chi tiết | `pullrequest` | `read:pullrequest:bitbucket` |
| `POST` create | `pullrequest:write` | `read:pullrequest:bitbucket` và `write:pullrequest:bitbucket` |
| `PUT` update | `pullrequest:write` | `read:pullrequest:bitbucket` và `write:pullrequest:bitbucket` |

Các scope **không tự cấp quyền xem/sửa mọi private repository**. Danh tính cấp token vẫn phải có quyền truy cập phù hợp. Những endpoint liên quan tới commits/branches/build statuses có thể yêu cầu thêm scopes khác. Kiểm tra loại token cụ thể trong tài liệu Authentication methods.

### 2.3. Chọn đúng phương thức xác thực

Có nhiều loại credential Bitbucket Cloud; **không dùng một cách xác thực cho mọi loại token**:

- **OAuth 2.0 access token** hoặc loại access token được cấp hỗ trợ Bearer: dùng header `Authorization: Bearer <token>`.
- **Atlassian API token có scopes** theo hướng dẫn của Atlassian: có thể dùng **Basic authentication** với email Atlassian + API token theo hợp đồng xác thực phù hợp.
- Token của workspace/repository hoặc cơ chế app có thể có yêu cầu riêng; cần đọc tài liệu tương ứng.

Ví dụ dưới đây mặc định biến môi trường `BB_ACCESS_TOKEN` chứa **Bearer access token hợp lệ** đã được nạp từ secret manager hoặc môi trường CI. Nếu bạn chỉ có API token dạng Basic, **đổi phương thức auth**, không chép token dạng Basic vào header Bearer rồi chẩn đoán sai.

### 2.4. Chuẩn bị biến môi trường trong Bash

```bash
# Workspace/repo giả định; thay bằng sandbox được cấp quyền.
export BB_WORKSPACE="acme-engineering"
export BB_REPO="checkout-api"
export BB_API="https://api.bitbucket.org/2.0"
export BB_PRS="${BB_API}/repositories/${BB_WORKSPACE}/${BB_REPO}/pullrequests"

# BB_ACCESS_TOKEN đã được nạp an toàn từ môi trường/secret manager.
# KHÔNG viết token trực tiếp vào file, câu lệnh minh họa hay commit.
test -n "${BB_ACCESS_TOKEN:-}" || echo "Thiếu token trong môi trường"
```

Để kiểm tra quyền đọc:

```bash
curl --fail-with-body --silent --show-error \
  -H "Authorization: Bearer ${BB_ACCESS_TOKEN}" \
  -H "Accept: application/json" \
  "${BB_PRS}"
```

**Chú ý:** `--fail-with-body` cần phiên bản curl phù hợp; nếu không có, dùng `-fS` và xem HTTP status một cách an toàn. Ở Windows PowerShell, dùng `curl.exe` để tránh alias `curl` trong một số phiên bản; biến môi trường là `$env:BB_ACCESS_TOKEN`.

### 2.5. Bảo vệ token và dữ liệu

- Không commit `.env` chứa credential; dùng secret manager/Pipelines **secured variables**.
- Không bật `set -x` hoặc log đầy đủ HTTP Authorization.
- Không gửi token trong URL/query string hoặc copy raw request chứa secret lên Jira/PR.
- Khi dùng Basic auth, tránh chia sẻ câu lệnh mang token và cân nhắc rủi ro process list.
- Định kỳ rotate/revoke token; giới hạn scope, repository, thời hạn và người quản lý.
- Không lấy một `403` làm lý do để cấp Admin rộng hơn; phải xác định quyền thiếu thật sự.

## 3. Hiểu đối tượng JSON của một pull request

### 3.1. Các trường chính

| Trường | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| `id` | `84` | Số PR **trong repository đích**. |
| `title` | `PAY-142 Validate quantity` | Tiêu đề cho reviewer. |
| `description` | Mục đích, phạm vi, test, rủi ro | Bối cảnh code review; không phải script. |
| `state` | `OPEN`, `MERGED`, `DECLINED` | Trạng thái PR hiện tại. |
| `draft` | `true/false` nếu trường khả dụng | PR đang nháp/chưa sẵn sàng review. |
| `source.branch.name` | `feature/PAY-142-validate-quantity` | Branch đề xuất thay đổi. |
| `source.commit.hash` | SHA Git | Revision nguồn tại lúc đọc PR. |
| `source.repository` | Repo cùng hoặc khác repo đích | Phân biệt PR đến từ fork. |
| `destination.branch.name` | `main` | Branch nhận thay đổi. |
| `destination.repository` | `acme-engineering/checkout-api` | Repository đích. |
| `author` | Đối tượng tài khoản | Tác giả tạo PR. |
| `reviewers[]` | Các tài khoản được mời | Không tự chứng minh đủ approval. |
| `created_on, updated_on` | Timestamp ISO-8601 | Đối chiếu thời gian thay đổi; không phải khóa concurrency nguyên tử. |
| `links.html.href` | URL trang PR | Đường dẫn giao diện. |
| `links.self.href` | API URL | Truy cập tài nguyên qua API. |

Schema có thể có thêm `participants`, `close_source_branch`, `merge_commit` và các trường khác. **Đừng mặc định list endpoint trả toàn bộ nội dung chi tiết**: một số phần tử tốn kém, ví dụ reviewer list, có thể vắng trong response collection dù có ở endpoint GET một PR.

### 3.2. PR ID không duy nhất toàn bộ workspace

Hai repository có thể đều có PR `#84`:

```text
acme-engineering/checkout-api  PR #84
acme-engineering/catalog-web  PR #84
```

Lưu một PR bằng khóa tổng hợp như **`repository UUID + pullrequest.id`** khi có repository UUID, hoặc ít nhất full repository name + PR ID trong ứng dụng. Không gộp dữ liệu chỉ vì hai PR cùng số.

### 3.3. Source và destination không được đảo

```text
source      = feature/PAY-142-validate-quantity  # nhánh có thay đổi
destination = main                               # nhánh muốn nhận thay đổi
```

Nếu đảo source/destination, PR có thể đề nghị hướng merge **ngược mong muốn**, thậm chí chứa diff bất ngờ. Trong automation, đọc lại cả hai branch trước khi POST/PUT.

### 3.4. Snapshot không phải trạng thái bất biến

PR `source.commit.hash` có thể đổi khi tác giả push commit/rebase. `destination.commit.hash` cũng có thể đổi vì PR khác vừa merge. Hành động review, merge checks, Pipelines và CI/CD phải xét **revision hiện tại**; một JSON đọc từ vài phút trước chưa chắc là trạng thái cuối.

## 4. Tạo pull request bằng POST

### 4.1. Endpoint và dữ liệu tối thiểu

```http
POST https://api.bitbucket.org/2.0/repositories/{workspace}/{repo_slug}/pullrequests
Content-Type: application/json
Accept: application/json
```

Theo tài liệu Atlassian, tối thiểu cần **`title`** và **`source.branch.name`**. Nếu bỏ `destination`, mặc định là **nhánh chính của repository đích** (`repository.mainbranch`), nhưng nên khai báo tường minh khi dùng automation để tránh sai hướng merge nếu main branch thay đổi.

JSON:

```json
{
  "title": "PAY-142 Fix checkout quantity validation",
  "source": {
    "branch": {
      "name": "feature/PAY-142-validate-quantity"
    }
  },
  "destination": {
    "branch": {
      "name": "main"
    }
  }
}
```

Body này giả định branch nguồn và đích cùng nằm trong repository nhận PR. **Không thể tạo PR từ branch chưa được push lên Bitbucket chỉ bằng endpoint này.**

### 4.2. POST bằng curl

Người học có thể đặt JSON minh họa ở file `pr-create.json` **trong sandbox của mình** rồi gọi:

```bash
# KHÔNG chạy trên repository thật khi chưa có phê duyệt.
curl --fail-with-body --silent --show-error \
  --request POST \
  --url "${BB_PRS}" \
  -H "Authorization: Bearer ${BB_ACCESS_TOKEN}" \
  -H "Accept: application/json" \
  -H "Content-Type: application/json" \
  --data-binary @pr-create.json
```

Nếu thành công, server trả **`201 Created`** với PR object và có thể có header `Location`. Ghi lại **`id`, `state`, `links.html.href`**, source/destination và thời điểm tạo. **Không dùng `201` một mình làm bằng chứng reviewer đã xem**.

### 4.3. Body đầy đủ hơn

```json
{
  "title": "PAY-142 Fix checkout quantity validation",
  "description": "Muc dich: tu choi quantity <= 0.\nPham vi: validator, unit tests.\nTest: xem Pipelines run va commit SHA thuc te.\nNgoai pham vi: payment gateway.",
  "source": {
    "branch": {"name": "feature/PAY-142-validate-quantity"}
  },
  "destination": {
    "branch": {"name": "main"}
  },
  "reviewers": [
    {"uuid": "{11111111-1111-4111-8111-111111111111}"}
  ],
  "draft": true,
  "close_source_branch": false
}
```

Ý nghĩa các trường bổ sung:

- `description`: mục đích, phạm vi, bằng chứng kiểm tra, rủi ro, Jira key.
- `reviewers`: mảng các **user object**. Atlassian có ví dụ chỉ định reviewer bằng `uuid`; UUID cần lấy từ hệ thống hợp lệ, không dùng tên hiển thị.
- `draft`: tạo PR nháp nếu tính năng đang hỗ trợ trong môi trường.
- `close_source_branch`: chỉ định mong muốn đóng nhánh nguồn **khi merge**; không xóa branch ngay lúc tạo.

Không mặc định thêm reviewer đã được chọn nghĩa là họ bắt buộc approve: yêu cầu bắt buộc thuộc lớp **merge checks/required reviewers** và quyền được cấu hình riêng.

### 4.4. PR từ fork: URL đích, JSON nguồn

Với source branch thuộc fork `mai-labs/checkout-api` và đích `acme-engineering/checkout-api`, vẫn POST vào `BB_PRS` của **repository đích** nhưng khai báo nguồn riêng:

```json
{
  "title": "PAY-142 Improve validation from fork",
  "source": {
    "branch": {"name": "feature/PAY-142-validate-quantity"},
    "repository": {"full_name": "mai-labs/checkout-api"}
  },
  "destination": {
    "branch": {"name": "main"}
  }
}
```

Tài liệu Atlassian nêu rõ khi tạo PR từ repository khác phải xác định **source repository** trong JSON, vì URL POST luôn là **destination repository**. Cần thêm:

1. Chính sách workspace có cho phép fork/cross-repository PR không?
2. Danh tính của token có quyền xem source fork và đích không?
3. Reviewer có thể đọc diff và kiểm tra mã không?
4. CI có cho chạy PR từ fork, và có **giấu secret** trước code chưa đáng tin không?
5. Repository nào chịu **branch restrictions và merge checks** của nhánh đích?

Không dùng bot token có quyền production để tự chạy mã từ fork công khai.

### 4.5. Những điều API không làm khi tạo PR

Một `201 Created` chỉ cho biết tài nguyên PR đã tạo. Nó không có nghĩa:

- Git branch đã được push hoặc commit đã được merge.
- PR đã được review/approve.
- Bitbucket Pipelines đã chạy test.
- Merge checks đã đạt hoặc đã được cưỡng chế.
- Source branch được xóa ngay.
- Jira work item đã Done, hoặc code đã deploy staging/production.

Đây là các bước, đối tượng hoặc hệ thống riêng. Đừng đánh đồng **tạo PR qua API** với **hoàn tất thay đổi**.

## 5. Liệt kê pull request bằng GET

### 5.1. Lấy danh sách

```http
GET https://api.bitbucket.org/2.0/repositories/{workspace}/{repo_slug}/pullrequests
Accept: application/json
```

Ví dụ:

```bash
curl --fail-with-body --silent --show-error \
  -H "Authorization: Bearer ${BB_ACCESS_TOKEN}" \
  -H "Accept: application/json" \
  "${BB_PRS}"
```

Kết quả là một object **phân trang**, chứa `values[]` (danh sách PR) và khi có nhiều trang thì có `next`. Một số trường như `size`, `page` hoặc `previous` không phải lúc nào cũng có.

### 5.2. JSON list response minh họa

```json
{
  "pagelen": 2,
  "values": [
    {
      "type": "pullrequest",
      "id": 84,
      "title": "PAY-142 Fix checkout quantity validation",
      "state": "OPEN",
      "source": {
        "branch": {"name": "feature/PAY-142-validate-quantity"}
      },
      "destination": {
        "branch": {"name": "main"}
      },
      "links": {
        "html": {
          "href": "https://bitbucket.org/acme-engineering/checkout-api/pull-requests/84"
        }
      }
    },
    {
      "type": "pullrequest",
      "id": 83,
      "title": "PAY-130 Update order API docs",
      "state": "MERGED"
    }
  ],
  "next": "https://api.bitbucket.org/2.0/repositories/acme-engineering/checkout-api/pullrequests?page=2"
}
```

**Đây là JSON minh họa**; `pagelen:2` và nội dung trang không phải dữ liệu thật. Client phải xử lý trường `next` như URL do API trả, **không giả định luôn có `page=2`**: một số API dùng cursor/iterator khó dự đoán.

### 5.3. Lọc với `q`

Bitbucket Cloud API hỗ trợ ngôn ngữ lọc qua query parameter `q`. Ví dụ lấy PR đang mở hướng vào `main`:

```bash
curl --fail-with-body --silent --show-error \
  --get \
  -H "Authorization: Bearer ${BB_ACCESS_TOKEN}" \
  -H "Accept: application/json" \
  --data-urlencode 'q=state = "OPEN" AND destination.branch.name = "main"' \
  --data-urlencode 'sort=-updated_on' \
  --data-urlencode 'pagelen=20' \
  "${BB_PRS}"
```

`--data-urlencode` giúp curl mã hóa khoảng trắng, dấu ngoặc kép và ký tự đặc biệt trong `q`. Không tự nối query string chứa dữ liệu người dùng mà chưa encode. `sort=-updated_on` yêu cầu sắp xếp từ lần cập nhật gần nhất theo cú pháp `sort` được API hỗ trợ.

Các ví dụ filter:

```text
state = "OPEN"
state = "MERGED"
state = "DECLINED"
destination.branch.name = "main"
title ~ "PAY-142"
state = "OPEN" AND destination.branch.name = "main"
```

Trường và toán tử phải phù hợp schema của resource thực tế. Với tài khoản/tác giả, ưu tiên **UUID/account ID** nếu API hỗ trợ; việc lọc theo username đã chịu thay đổi về quyền riêng tư, không nên hardcode username như một khóa ổn định.

### 5.4. Phân trang: đọc `values[]` và theo `next`

Một dashboard muốn thống kê mọi PR đang mở **không được dừng ở trang đầu**. Nguyên tắc:

1. GET trang đầu với filter và `pagelen` thích hợp.
2. Đọc từng phần tử trong `values[]`.
3. Lấy URL `next` nếu có.
4. Gọi tiếp URL đó với **cùng quyền truy cập**, sau khi xác minh nó thuộc API Bitbucket Cloud tin cậy.
5. Dừng khi `next` vắng mặt.
6. Có timeout, retry có giới hạn với lỗi tạm thời và xử lý thay đổi dữ liệu giữa các trang.

Ví dụ Python dùng access token Bearer đã nạp từ môi trường, chỉ đọc dữ liệu:

```python
import os
from urllib.parse import urlparse
import requests

token = os.environ["BB_ACCESS_TOKEN"]
workspace = "acme-engineering"
repo = "checkout-api"
base = "https://api.bitbucket.org/2.0"
url = f"{base}/repositories/{workspace}/{repo}/pullrequests"
session = requests.Session()
session.headers.update({
    "Authorization": f"Bearer {token}",
    "Accept": "application/json",
})

params = {
    "q": 'state = "OPEN"',
    "sort": "-updated_on",
    "pagelen": 20,
}

while url:
    parsed = urlparse(url)
    if parsed.scheme != "https" or parsed.netloc != "api.bitbucket.org":
        raise RuntimeError("Untrusted pagination URL")
    if not parsed.path.startswith("/2.0/repositories/"):
        raise RuntimeError("Unexpected pagination path")

    response = session.get(url, params=params, timeout=20)
    response.raise_for_status()
    data = response.json()

    for pr in data.get("values", []):
        print(pr.get("id"), pr.get("state"), pr.get("title"))

    url = data.get("next")
    params = None   # URL 'next' đã chứa tham số của trang sau
```

Mẫu chỉ phục vụ một repository giả định. Để production hóa, cần chặn redirect sang host không tin cậy (requests có thể tự theo redirect), giới hạn tổng số trang, xử lý `429`, theo dõi cursor đã gặp và đảm bảo quyền token. Không in description hoặc email/PII vào log nếu không cần thiết.

### 5.5. Partial responses với `fields`

Để giảm payload của dashboard, có thể yêu cầu chỉ một số trường:

```bash
curl --fail-with-body --silent --show-error \
  --get \
  -H "Authorization: Bearer ${BB_ACCESS_TOKEN}" \
  --data-urlencode 'q=state = "OPEN"' \
  --data-urlencode 'fields=next,values.id,values.title,values.state,values.links.html.href' \
  "${BB_PRS}"
```

Theo tài liệu Bitbucket Cloud, API hỗ trợ **`fields` projection**; với collection, nên giữ `next` nếu cần phân trang. Một số trường như `reviewers` có thể không có trong collection mặc định; muốn xem đầy đủ, gọi GET từng PR hoặc yêu cầu trường phù hợp khi API cho phép.

**Không để việc tối ưu response khiến ứng dụng kết luận “không có reviewer” chỉ vì trường reviewer bị lược bỏ.**

## 6. Đọc chi tiết một pull request

### 6.1. GET theo ID

Giả sử PR số `84` trong repository đích:

```bash
export BB_PR_ID="84"

curl --fail-with-body --silent --show-error \
  -H "Authorization: Bearer ${BB_ACCESS_TOKEN}" \
  -H "Accept: application/json" \
  "${BB_PRS}/${BB_PR_ID}"
```

Phản hồi `200 OK` chứa PR object. Xem tối thiểu:

- `id`, `title`, `description`, `state`, `draft` nếu có.
- `source.repository`, `source.branch.name`, `source.commit.hash`.
- `destination.repository`, `destination.branch.name`, `destination.commit.hash`.
- `author`, `reviewers` và các thông tin cần thiết cho audit.
- `created_on`, `updated_on`, `links.html.href`.

### 6.2. Vì sao cần GET chi tiết trước PUT?

Giả sử một automation đọc danh sách, thấy PR `84` còn `OPEN`, rồi muốn sửa description. Nhưng một người khác có thể vừa merge PR hoặc đổi nhánh đích. Việc gọi **GET /pullrequests/84** ngay trước update giúp giảm nguy cơ sửa PR sai trạng thái.

Nên ghi lại:

```text
Repository: acme-engineering/checkout-api
PR ID:      84
State:      OPEN
Source:     feature/PAY-142-validate-quantity @ <source_SHA>
Target:     main @ <destination_SHA>
Updated:    <updated_on ISO-8601>
Reviewers:  <danh sách tài khoản trong response>
```

Các trường trên là **giá trị cần đọc thực tế**, không tự điền “OPEN” hoặc “test xanh” chỉ theo thông tin từ lần trước.

### 6.3. Link PR khác với nội dung dữ liệu

`links.html.href` cho người dùng mở UI; `links.self.href` là đường dẫn API nếu được trả. Cả hai cần được xem trong **ngữ cảnh repo và quyền đúng**. Không giả định một URL HTML có thể dùng trực tiếp làm API hoặc một URL từ payload bên ngoài luôn an toàn để server tự fetch.

### 6.4. Đọc commit/diff để xác nhận PR

API cung cấp các endpoint liên quan:

```text
GET /pullrequests/{id}/commits
GET /pullrequests/{id}/diff
GET /pullrequests/{id}/diffstat
GET /pullrequests/{id}/activity
GET /pullrequests/{id}/statuses
```

Khi muốn kết luận một PR đã được kiểm thử và review đúng revision, cần xem thêm các endpoint này hoặc UI Bitbucket/Pipelines. **GET metadata PR không thay cho đọc diff và CI run**.

## 7. Cập nhật pull request bằng PUT

### 7.1. Đúng method, đúng trạng thái

Bitbucket Cloud dùng:

```http
PUT https://api.bitbucket.org/2.0/repositories/{workspace}/{repo_slug}/pullrequests/{pull_request_id}
Content-Type: application/json
Accept: application/json
```

Tài liệu Atlassian ghi: **chỉ PR đang mở (`OPEN`) mới được cập nhật qua endpoint này**. Không dùng PUT này để biến PR đã merged thành open hoặc để tự “approve”/“merge” PR.

### 7.2. Cập nhật title và description

Giả sử người dùng được phép thay mô tả cho PR `84` sau vòng feedback. Body chỉ chứa những trường muốn sửa:

```json
{
  "title": "PAY-142 Validate quantity and cover edge cases",
  "description": "Muc dich: chan so luong am/0.\nPham vi: order-validator va unit tests.\nTest: pipeline run moi nhat can duoc kiem tra truoc merge.\nRui ro: anh huong client cu gui quantity=0."
}
```

Ví dụ dùng file `pr-update.json` trong **sandbox**:

```bash
# Kiểm tra lại PR vẫn OPEN và đúng repo/branch trước khi chạy.
curl --fail-with-body --silent --show-error \
  --request PUT \
  --url "${BB_PRS}/${BB_PR_ID}" \
  -H "Authorization: Bearer ${BB_ACCESS_TOKEN}" \
  -H "Accept: application/json" \
  -H "Content-Type: application/json" \
  --data-binary @pr-update.json
```

Phản hồi thành công `200 OK` với PR object mới. Đọc lại `title`/`description` **và những trường không định sửa** để chắc chắn không có tác động ngoài ý muốn.

**Lưu ý semantics:** Không tự giả định mọi nested field, mảng reviewer hoặc giá trị `null` hoạt động như `PATCH` kiểu JSON Merge Patch. Khi thay trường phức tạp, phải kiểm tra hợp đồng endpoint và thử trên sandbox; ví dụ trên chủ động chỉ thay các trường văn bản đơn giản.

### 7.3. Cập nhật branch đích

Nếu PR cần đổi từ `main` sang `release/1.4` theo quyết định của nhóm, có thể dùng đối tượng `destination` nếu endpoint và quyền tại thời điểm thực hiện cho phép:

```json
{
  "destination": {
    "branch": {
      "name": "release/1.4"
    }
  }
}
```

**Đổi destination branch có thể thay đổi toàn bộ diff, điều kiện merge, reviewer phù hợp và Pipelines**. Chỉ thực hiện sau phê duyệt, GET trước/sau, xem lại commits/diff và thông báo reviewer. Không dùng đổi nhánh đích để né branch restrictions của `main`.

### 7.4. Cập nhật reviewers

Khi cần thay đổi reviewer, trường `reviewers` liên quan danh sách **user objects**. Ví dụ hình thức đối tượng:

```json
{
  "reviewers": [
    {"uuid": "{11111111-1111-4111-8111-111111111111}"},
    {"uuid": "{22222222-2222-4222-8222-222222222222}"}
  ]
}
```

**Không chạy mẫu này trên PR thật nếu chưa xác minh ngữ nghĩa cập nhật danh sách:** gửi `reviewers` có thể có hiệu lực trên **toàn bộ danh sách**, không phải “append một người” theo mong muốn. Đọc reviewer hiện tại, bảo toàn người bắt buộc, kiểm tra default/required reviewers, thử trên sandbox và GET lại sau PUT.

Không tự sửa `participants`/`approval` bằng cách gửi JSON reviewer. Approval và comment là các sự kiện/code-review resources khác.

### 7.5. Sự khác biệt với sửa code và đóng PR

| Mong muốn | Cách thực hiện thích hợp |
| --- | --- |
| Sửa tiêu đề, mô tả, nhánh PR theo khả năng endpoint | `PUT /pullrequests/{id}` |
| Sửa một file code trên feature branch | Git commit + push, PR cập nhật diff |
| Mời reviewer đúng quy trình | Reviewer field/thiết lập PR, kiểm tra permission |
| Gửi comment hoặc task review | Endpoint comments/tasks riêng |
| Approve/Unapprove | Endpoint review approval riêng, người có quyền |
| Request changes | Endpoint review riêng |
| Decline PR | `POST /pullrequests/{id}/decline` |
| Merge PR | `POST /pullrequests/{id}/merge` với đủ quyền và checks |

**PUT không phải API “đặt `state` tùy ý”.** Không viết script gửi `{"state":"MERGED"}` rồi coi như merge thành công; thao tác merge có endpoint, chính sách và hậu quả riêng.

## 8. Xử lý cập nhật đồng thời và tránh thao tác trùng

### 8.1. Hai automation có thể sửa cùng một PR

Tình huống:

1. Bot A GET PR `84`, thấy description cũ.
2. Tác giả cập nhật thủ công description và thêm hướng dẫn test.
3. Bot A dùng bản dữ liệu cũ để PUT, vô tình **ghi đè** thông tin mới.

API có thể không cung cấp cơ chế khóa như ứng dụng mong muốn. **Đừng giả định hỗ trợ `If-Match`/ETag để chống ghi đè nếu endpoint không công bố rõ**.

### 8.2. Quy trình giảm rủi ro

- Mỗi bot sở hữu **một mục rõ ràng** trong description nếu có thể, thay vì ghi lại toàn bộ nội dung.
- GET ngay trước PUT và xác nhận `state=OPEN`, repo, source/destination và `updated_on`.
- Nếu dữ liệu khác bản snapshot mà bot dùng tính toán, **hủy hoặc tính lại** thay đổi.
- Chỉ gửi trường được phép cập nhật, tránh gửi full object chứa field server-managed.
- Sau PUT, GET lại để xác minh; nếu phát hiện cập nhật đè thông tin người khác, dừng automation và báo owner.
- Ghi correlation ID, PR ID, old/new metadata và người/automation thực hiện, không log token.
- Với tác vụ quan trọng, dùng **single writer/queue** hoặc cơ chế điều phối nội bộ.

GET so `updated_on` rồi PUT chỉ **giảm** rủi ro, không biến thao tác thành compare-and-swap nguyên tử. Cần cơ chế kiểm soát thực tế nếu nhiều client cùng cập nhật liên tục.

### 8.3. Tránh tạo hai PR từ một source/destination

`POST` là một hành động tạo tài nguyên; gửi lại một lần nữa khi mạng lỗi có thể tạo PR trùng hoặc nhận lỗi business tùy chính sách Bitbucket. **Không coi POST tự idempotent.**

Quy trình:

1. Xác định khóa nghiệp vụ như **repository đích + repository nguồn + branch nguồn + branch đích + mục tiêu Jira**.
2. Trước POST, GET danh sách PR **đang OPEN** và lọc source/destination.
3. Nếu thấy PR phù hợp, dùng PR đó, không tạo thêm.
4. Nếu POST timeout, **GET lại** trước khi retry; có thể server đã tạo thành công nhưng response bị mất.
5. Nếu nhiều job có thể chạy đồng thời, dùng khóa/queue/lock trong hệ thống nội bộ.
6. Lưu PR ID và URL được server trả, không đoán ID tiếp theo.

Ví dụ filter tham khảo:

```text
state = "OPEN" AND source.branch.name = "feature/PAY-142-validate-quantity"
  AND destination.branch.name = "main"
```

Nếu làm cross-repository, phải đối chiếu cả `source.repository.full_name`/UUID, không chỉ tên branch vì fork cũng có thể có branch trùng tên.

### 8.4. Không tự sửa nội dung PR để che lỗi CI

Automation chỉ nên cập nhật các trường **thuộc phạm vi trách nhiệm** như PR description hoặc nhãn do bot quản lý nếu sản phẩm hỗ trợ. Khi Pipelines báo fail, script không nên xóa liên kết build hay tự thay nhánh đích để làm merge checks trông đạt.

## 9. Đọc response, HTTP status và xử lý lỗi

### 9.1. Bảng trạng thái thường gặp

| HTTP status | Ý nghĩa thường gặp | Hướng chẩn đoán |
| --- | --- | --- |
| `200 OK` | GET/PUT thành công | Kiểm tra JSON trả về đúng PR/repo/field. |
| `201 Created` | POST tạo PR thành công | Lấy PR ID, Location/link và GET lại khi cần. |
| `400 Bad Request` | JSON/field/branch không hợp lệ | Xem `error.message`, `error.fields` và chi tiết lỗi. |
| `401 Unauthorized` | Xác thực sai, token hết hạn/thiếu | Kiểm tra **loại token**, phương thức Bearer/Basic và thời hạn. |
| `403 Forbidden` | Thiếu quyền/scope hoặc chính sách cấm | Xác minh repo access, scope và branch/repo policy. |
| `404 Not Found` | Sai URL/repo/PR ID hoặc tài nguyên bị ẩn bởi quyền | Đối chiếu workspace/slug/ID và quyền private repo. |
| `409 Conflict` | Trạng thái hoặc hành động xung đột trong một số flow | GET lại trạng thái/nhánh/PR, không retry mù. |
| `429 Too Many Requests` | Vượt rate limit | Đọc `Retry-After` nếu có, backoff có giới hạn. |
| `5xx` | Lỗi phía server hoặc sự cố tạm | Ghi correlation info, retry **an toàn** sau khi xác minh tác động của POST/PUT. |

Không có lời hứa tất cả các endpoint trả đủ mọi status trong bảng. Một lỗi business có thể dùng status khác tùy tình huống; **đọc code và body thực tế** thay vì dựa duy nhất vào suy đoán.

### 9.2. Response lỗi chuẩn của Bitbucket Cloud

Theo tài liệu REST 2.0, nhiều lỗi có JSON:

```json
{
  "type": "error",
  "error": {
    "message": "Bad request",
    "fields": {
      "source": ["The source branch is invalid."]
    },
    "detail": "Check the source branch and repository.",
    "id": "sample-correlation-id"
  }
}
```

Đây là ví dụ minh họa; field `message`/`fields`/`detail`/`id` có thể xuất hiện tùy API và tình huống. **Không giả định `error.fields.source` luôn tồn tại**; parser cần xử lý các trường optional.

### 9.3. Xem HTTP status và response body bằng curl

```bash
# Lệnh chỉ đọc, dùng để kiểm tra status và JSON:
curl --silent --show-error \
  --output /dev/null \
  --write-out "HTTP=%{http_code}\n" \
  -H "Authorization: Bearer ${BB_ACCESS_TOKEN}" \
  "${BB_PRS}/${BB_PR_ID}"
```

Khi cần debug, lưu response **đã loại thông tin nhạy cảm** và kiểm tra `Content-Type`/status. Không dùng `curl -v` trong CI log công khai vì có thể làm lộ header/credential tùy phiên bản/cấu hình.

### 9.4. Retry phải tùy method

- **GET** thường an toàn để retry khi lỗi mạng tạm thời, nhưng phải có giới hạn số lần, timeout và backoff.
- **POST tạo PR** có side effect. Nếu timeout sau request, phải **GET xem PR đã tồn tại** trước khi gửi lại.
- **PUT cập nhật PR** có thể ghi đè metadata trong lúc người khác sửa. Khi timeout, GET lại bản hiện tại rồi quyết định có cần PUT nữa hay không.
- **429**: tôn trọng thông tin rate limit và `Retry-After` khi được trả; không tạo vòng lặp dồn dập.
- **401/403**: không thử đi thử lại với cùng thông tin và cũng không mở quyền rộng vô cớ.

### 9.5. Checklist phân tích lỗi theo thứ tự

1. URL có thật sự là `api.bitbucket.org/2.0` cho **Cloud**, không phải Data Center?
2. Workspace và repo slug có đúng **repository đích**?
3. Bearer hoặc Basic auth có phù hợp loại token đang dùng?
4. Tài khoản có repository permission và scopes đúng endpoint?
5. Branch nguồn đã push, đích có tồn tại và flow fork được phép?
6. JSON có `Content-Type: application/json` và các trường đúng cấu trúc?
7. PR còn `OPEN` khi PUT hay đã merged/declined?
8. Có automation khác đã tạo hoặc cập nhật PR trong lúc request đang chạy?
9. Có rate limit/timeout/network issue không?
10. Sau khi sửa lỗi, GET lại để xác minh **đúng tài nguyên**; không tự dựa vào cảm giác lệnh đã “chạy qua”.

## 10. Các endpoint liên quan đến review và merge: biết nhưng không dùng nhầm

### 10.1. Cập nhật PR metadata không phải phê duyệt

Tài liệu REST Cloud liệt kê các thao tác riêng:

| Mục đích | Endpoint liên quan | Điều cần kiểm chứng |
| --- | --- | --- |
| Đọc activity | `GET /pullrequests/{id}/activity` | Timeline comment, approval, thay đổi. |
| Đọc commits | `GET /pullrequests/{id}/commits` | Những commit thuộc PR theo revision hiện tại. |
| Đọc diff | `GET /pullrequests/{id}/diff` | Diff code thực sự cần review. |
| Đọc diffstat | `GET /pullrequests/{id}/diffstat` | File nào và mức thay đổi. |
| Đọc statuses | `GET /pullrequests/{id}/statuses` | Build/commit statuses liên quan. |
| Kiểm tra mergeability | `GET /pullrequests/{id}/mergeability/checks` | Những kiểm tra khả dụng/điều kiện merge theo cấu hình. |
| Thêm comment | `POST /pullrequests/{id}/comments` | Phản hồi review có nội dung, quyền phù hợp. |
| Approve | `POST /pullrequests/{id}/approve` | Hành động reviewer, **không phải** sửa mô tả. |
| Gỡ approval | `DELETE /pullrequests/{id}/approve` | Thao tác đánh giá riêng. |
| Request changes | `POST /pullrequests/{id}/request-changes` | Dấu hiệu cần thay đổi; chính sách tùy hệ thống. |
| Decline | `POST /pullrequests/{id}/decline` | Đóng PR theo luồng decline, không phải merge. |
| Merge | `POST /pullrequests/{id}/merge` | Hợp nhất theo quyền/strategy và merge checks. |

Đường dẫn trong bảng là **đuôi sau `/repositories/{workspace}/{repo_slug}`**, chỉ để nhận diện API, không có ví dụ thực thi approve/merge vì đây là các hành động cần trách nhiệm/phê duyệt riêng.

### 10.2. Merge checks và branch restrictions

Trước khi merge, nhóm có thể yêu cầu:

- Reviewer thích hợp và số lượng approval theo policy.
- Không còn task blocking chưa xử lý.
- Bitbucket Pipelines hoặc commit status đạt với **revision cần kiểm chứng**.
- Không có conflict và nhánh đích cho phép merge.
- Merge strategy phù hợp: merge commit, squash hoặc fast-forward tùy repository.
- Quyền của người/automation merge vào `main` đã được cấp đúng.

**Tạo hoặc cập nhật PR qua REST API không bỏ qua các kiểm soát này.** Nếu một merge check chỉ cảnh báo hay cưỡng chế còn tùy gói/tính năng; phải xác minh chính sách và hiệu lực thực tế.

### 10.3. Default reviewers không phải required approvals

`reviewers[]` trong POST có thể mời những người review ban đầu, nhưng không bảo đảm:

1. Họ còn quyền vào repository private.
2. Họ đã đọc diff của **source SHA hiện tại**.
3. Họ đã approve.
4. Approval của họ là bắt buộc cho nhánh đích.
5. PR đủ điều kiện merge.

Không tự thay danh sách reviewer theo tên hiển thị hoặc xóa reviewer blocking chỉ để hoàn thành một PUT. Cần tách **người được mời** với **điều kiện được phép merge**.

## 11. Tích hợp PR API với Git, Jira, Pipelines và webhook

### 11.1. Một chuỗi truy vết đáng tin

```mermaid
flowchart TD
    J["Jira PAY-142<br/>yêu cầu + tiêu chí"] --> G["Git branch/commit<br/>feature/PAY-142-..."]
    G --> A["POST: tạo PR"]
    A --> B["GET: kiểm tra trạng thái,<br/>diff, commit và reviewer"]
    B --> C["PUT: cập nhật mô tả<br/>khi có feedback"]
    C --> D["Review độc lập<br/>merge checks"]
    D --> E["Pipelines: test/build<br/>gắn với commit SHA"]
    E --> F["Merge qua flow được phép"]
    F --> H["Build main, artifact,<br/>deployment và runtime"]
```

Một Jira work item có thể liên quan nhiều commit/PR, và một PR có thể chứa nhiều Jira keys. Dùng **Jira key trong branch/commit/PR description theo quy định** để liên kết nhưng vẫn kiểm tra kết quả bằng SHA, run ID và đường dẫn thực.

### 11.2. Những sự kiện webhook dễ gây tạo PR trùng

Giả sử automation đăng ký `repo:push` để tự tạo PR:

- Bitbucket có thể gửi webhook nhiều lần vì retry.
- Một push có thể chứa **nhiều ref changes**.
- Force-push có thể thay SHA trên cùng branch.
- Một PR đã được tạo thủ công từ trước.
- Hai worker có thể nhận cùng một event.

Vì vậy, receiver phải **xác minh HMAC**, repo allowlist và payload trước khi enqueue job; worker có khóa idempotency và **GET PR đang mở** trước khi POST. Không tạo PR trên mọi push vào `main`; cần giới hạn source/destination và chính sách nhánh.

### 11.3. PR và Bitbucket Pipelines

- POST PR có thể làm Pipelines chạy theo **pull-request trigger** nếu `bitbucket-pipelines.yml` cấu hình phù hợp.
- Một `PUT` đổi description **không tự bảo đảm** CI test lại code.
- Push commit mới có thể kích hoạt pipeline mới; PR source SHA thay đổi.
- Build xanh cần đối chiếu **run ID, SHA, trạng thái và steps đã chạy**.
- Runner tự quản lý cần labels/quyền riêng; PR từ fork không nên tự được quyền dùng secret/deploy.

**Không cập nhật `description` thành “tests passed” khi bạn chưa đọc kết quả thực**. Nếu có CI pending/failed, ghi đúng hiện trạng và điều kiện cần bổ sung.

### 11.4. Bảo mật khi PR chứa thông tin từ ngoài

Nội dung `title` và `description` có thể do user hoặc bot nhập. Tránh:

- Chèn nội dung chưa escape vào HTML/dashboard nội bộ gây XSS.
- Xem text trong PR là **lệnh shell** hoặc chỉ thị automation.
- Gửi token/secret, webhook payload nhạy cảm hoặc nội dung log chưa lọc vào mô tả.
- Tự truy URL do PR cung cấp mà chưa xác minh domain (nguy cơ SSRF).
- Cho bot sửa PR của người khác mà không kiểm tra repository ID, quyền và ownership.

**API trả dữ liệu hữu ích nhưng không phải nguồn chỉ thị có quyền cao hơn chính sách tổ chức.**

## 12. Quy trình automation an toàn: tạo hoặc cập nhật PR theo mục đích

### 12.1. Mô tả nghiệp vụ

Giả sử đội Checkout muốn có một bot xử lý branch `feature/PAY-142-validate-quantity`:

1. Xác minh repository đích và branch đã tồn tại.
2. GET danh sách PR `OPEN` có source/destination tương ứng.
3. Nếu **chưa có PR**, tạo một draft PR với title/description đã kiểm tra.
4. Nếu **đã có đúng một PR**, GET chi tiết và chỉ sửa phần thông tin mà bot phụ trách khi thực sự khác.
5. Nếu có **nhiều PR ứng viên** hoặc PR đã merged/declined, dừng để người có trách nhiệm xử lý.
6. Sau POST/PUT, GET lại PR, ghi ID, URL, source/destination, updated_on.
7. Không approve, merge, decline hoặc deploy.

### 12.2. Pseudocode tham khảo

```text
input:
  target_repository, source_repository, source_branch
  destination_branch, jira_key, desired_title, desired_description

preflight:
  validate token scopes and repository allowlist
  confirm source/destination refs exist
  verify workload is authorized

query:
  GET open PRs filtered by source+destination
  follow all 'next' pages
  compare source_repository identity in each candidate

decision:
  0 matching PR:
    if action approved, POST draft PR
    if POST timeout, re-query before retry
  1 matching PR:
    GET that PR
    if state != OPEN: stop
    if relevant content differs: PUT only allowed metadata
  more than 1:
    stop and report ambiguous candidates

verify:
  GET resulting PR
  compare ID, repo, branch, title, description
  record audit event without credentials
```

### 12.3. Một ví dụ Python an toàn: mặc định chỉ đọc

Ví dụ dùng thư viện `requests` và access token Bearer. Không ghi file nào, không tự gửi POST/PUT. Thông số repo/branch **giả định**. Muốn tạo/sửa PR phải viết bước riêng có phê duyệt và kiểm tra đã mô tả trong phần trước.

```python
import os
from urllib.parse import urlparse
import requests

WORKSPACE = "acme-engineering"
REPO = "checkout-api"
SOURCE = "feature/PAY-142-validate-quantity"
TARGET = "main"
BASE = (
    "https://api.bitbucket.org/2.0"
    f"/repositories/{WORKSPACE}/{REPO}/pullrequests"
)

session = requests.Session()
session.headers.update({
    "Authorization": f"Bearer {os.environ['BB_ACCESS_TOKEN']}",
    "Accept": "application/json",
})

def get_pages(url, params=None, maximum=50):
    for _ in range(maximum):
        parsed = urlparse(url)
        if (parsed.scheme != "https"
                or parsed.netloc != "api.bitbucket.org"
                or not parsed.path.startswith(
                    f"/2.0/repositories/{WORKSPACE}/{REPO}/pullrequests")):
            raise ValueError("Unexpected URL")
        # Vô hiệu redirect để tránh gửi Authorization sang host khác.
        response = session.get(
            url, params=params, timeout=20, allow_redirects=False
        )
        response.raise_for_status()
        page = response.json()
        for obj in page.get("values", []):
            yield obj
        url = page.get("next")
        params = None
        if not url:
            return
    raise RuntimeError("Reached pagination safety limit")

filter_expr = (
    'state = "OPEN" AND '
    f'source.branch.name = "{SOURCE}" AND '
    f'destination.branch.name = "{TARGET}"'
)

candidates = list(get_pages(
    BASE,
    params={"q": filter_expr, "pagelen": 20},
))
for pr in candidates:
    print(pr["id"], pr.get("state"), pr.get("title"))

print("DRY RUN: no pull request was created or changed")
```

**Giới hạn ví dụ:** Một bot thật cần escape/validate input trước khi tạo filter `q`, đối chiếu source repository (nhất là fork), kiểm soát số lượng kết quả, retry `429` có backoff và khóa chống chạy song song. Một script đọc dữ liệu **không tự cấp quyền** hay thay thế review.

### 12.4. Khi nào không nên tự động tạo PR?

- Không biết chính xác source/destination hoặc repository sở hữu.
- Branch nguồn chưa có commit hợp lệ/không được push.
- Tính năng draft/default reviewers đang có chính sách chưa được kiểm chứng.
- Jira ticket chưa được chấp thuận hoặc có dữ liệu nhạy cảm.
- CI của branch chưa đủ điều kiện và chính sách yêu cầu tiền kiểm.
- PR đã có sẵn nhưng automation không xác định được có phải cùng mục tiêu.
- Token cấp quá rộng, không được phép truy cập private repository.

Một automation tốt **dừng khi không chắc**, thay vì đoán rồi tạo PR hoặc sửa PR của người khác.

## 13. Case study: tạo PR từ Jira và cập nhật sau vòng feedback

### 13.1. Bối cảnh

Nhóm Checkout quản lý repository private `acme-engineering/checkout-api`. Jira work item `PAY-142` yêu cầu từ chối `quantity <= 0` trước khi ghi đơn hàng. Nhánh `feature/PAY-142-validate-quantity` đã được developer push lên remote, và team muốn tạo PR bằng REST API thay vì thao tác UI.

**Mục tiêu:** Có một PR đúng hướng vào `main`, reviewer phù hợp, mô tả có bằng chứng kiểm tra và không bị tạo trùng khi webhook gửi lại event.

### 13.2. Bước 1 — Preflight Git và repository

Developer xác minh bằng Git:

```bash
git status -sb
git remote -v
git fetch origin
git branch -a
git log -1 --format="%H %s" origin/feature/PAY-142-validate-quantity
git log -1 --format="%H %s" origin/main
```

Nếu remote ref chưa tồn tại, cần push theo quyền được cấp. Không dùng POST tạo PR như cách thay cho `git push`.

### 13.3. Bước 2 — Kiểm tra PR chưa tồn tại

Bot GET các PR đang mở, lọc source/destination và **duyệt hết các trang**. Nếu đã có PR `#84` đúng source/target thì sử dụng PR đó; không tạo `#85` chỉ vì webhook bị retry.

Nếu nguồn là fork, so `source.repository` với danh tính fork thật. Nếu thấy hai PR giống nhau hoặc trạng thái không rõ, dừng và chuyển maintainer.

### 13.4. Bước 3 — POST một PR nháp

JSON đề xuất:

```json
{
  "title": "PAY-142 Validate checkout quantity",
  "description": "Muc dich: tu choi quantity am/0.\nPham vi: order validator va test.\nReview: can xac minh API error contract.\nCI: chua ghi PASS, cho run moi nhat.",
  "source": {
    "branch": {"name": "feature/PAY-142-validate-quantity"}
  },
  "destination": {
    "branch": {"name": "main"}
  },
  "draft": true,
  "close_source_branch": false
}
```

Khi server trả `201`, bot lưu PR ID/URL và GET lại. PR có thể được tác giả đưa ra khỏi chế độ draft theo quy trình khi đủ test và mô tả.

### 13.5. Bước 4 — Nhận feedback

Reviewer yêu cầu thêm test cho `-1`, `0` và dữ liệu không phải số nguyên. Tác giả sửa code, push một commit mới; PR tự cập nhật diff do source branch đổi. Bot **không cần POST PR mới**. Nếu cần cập nhật mô tả test:

1. GET PR ID đã lưu, xác nhận `OPEN`.
2. Xem source SHA mới và pipeline run mới.
3. So mô tả hiện tại với phần bot muốn chỉnh, giữ nội dung của con người.
4. PUT title/description hợp lệ nếu được phép.
5. GET lại PR và kiểm tra không mất nội dung khác.
6. Nhắc reviewer xem lại diff mới, không coi approval cũ là bằng chứng mã mới đã được đọc.

### 13.6. Bước 5 — PR đã sẵn sàng

Khi developer xác nhận các test cần thiết đã chạy và reviewer kiểm tra source SHA mới:

- Đọc status PR và reviews.
- Đọc build/Pipelines run gắn SHA đúng.
- Kiểm tra merge checks và branch restrictions.
- Chỉ người có quyền thực hiện **merge qua flow riêng**.
- Sau merge, đối chiếu commit đích, build main và deployment; **REST PUT không dùng để chuyển `state` sang MERGED**.

### 13.7. Đánh giá kết quả

| Câu hỏi | Bằng chứng cần có |
| --- | --- |
| Đã tạo đúng PR chưa? | `201` + GET xác nhận ID, source/destination, title. |
| Có bị tạo trùng không? | GET toàn bộ PR ứng viên trước/sau POST. |
| Mô tả được cập nhật đúng chưa? | `200` + GET so before/after; không mất nội dung khác. |
| Mã mới có được review? | Review/timeline và source SHA hiện tại, không chỉ danh sách reviewer. |
| Test đã đạt chưa? | Pipelines run/commit status phù hợp revision. |
| Code đã lên production chưa? | Deployment và runtime evidence riêng, không suy từ PR Merged. |

## 14. Bài thực hành có kiểm soát

**Bối cảnh lab:** Workspace sandbox `devops-lab`, repository `pr-api-practice` và hai nhánh `main`, `feature/SHOP-27-input-check`. Người học có tài khoản Bitbucket Cloud hợp lệ. Nếu không có quyền ghi, làm bài **chỉ đọc/mô phỏng POST/PUT**, không xin credential của người khác.

### Phần A — Tìm hiểu REST API

1. Xác định host và endpoint list PR cho repository sandbox.
2. Viết lệnh curl GET dùng access token có quyền đọc.
3. Giải thích scope `read:pullrequest:bitbucket` khác `write:pullrequest:bitbucket`.
4. Tạo bảng những trường bạn sẽ cần đọc trong một PR: `id`, `state`, `source`, `destination`, `author`, `reviewers`.
5. Phân biệt GET collection và GET PR cụ thể; nêu lý do collection có thể thiếu trường chi tiết.

### Phần B — Thiết kế POST

1. Đảm bảo branch `feature/SHOP-27-input-check` tồn tại trên remote của sandbox.
2. Soạn JSON có `title`, `description`, `source.branch.name`, `destination.branch.name`.
3. Thêm `draft=true` nếu flow cho phép và giải thích ý nghĩa.
4. Tùy quyền, thêm reviewer qua UUID đã được cấp; không tự điền danh tính giả khi thao tác thật.
5. Trước POST, GET PR đang mở để kiểm tra trùng.
6. **Chỉ khi được cho phép**, thực hiện POST vào repository sandbox.
7. Ghi HTTP status thực, PR ID, URL và GET lại kiểm tra.

### Phần C — Truy vấn và phân trang

1. GET danh sách PR theo filter `state = "OPEN"`.
2. Thêm filter `destination.branch.name = "main"`.
3. Sắp xếp `-updated_on` và đặt `pagelen` nhỏ để quan sát pagination.
4. Nếu response có `next`, theo URL đó đến khi hết, tránh đếm trùng.
5. Thử `fields` để lấy `id`/`state`/`title`, nhưng giữ `next`.
6. Nếu list không có reviewer chi tiết, dùng GET PR ID để đối chiếu.

### Phần D — PUT mô tả PR

1. Chọn PR `OPEN` do bạn được phép chỉnh trong sandbox.
2. GET và ghi `title`, `description`, `updated_on`, source/destination và reviewers trước khi sửa.
3. Soạn JSON đổi mô tả test, **không sửa code bằng REST metadata**.
4. Nếu được phép, PUT lên đúng PR ID.
5. GET lại, so mô tả mới và các trường không định sửa.
6. Thảo luận nếu một người khác sửa description ngay giữa GET và PUT.

### Phần E — Tình huống lỗi

Người hướng dẫn đưa bốn tình huống giả định:

- **Tình huống 1:** POST trả 401 — token loại gì, phương thức auth có đúng không?
- **Tình huống 2:** POST trả 400 — `source.branch.name` sai hoặc branch chưa tồn tại.
- **Tình huống 3:** PUT trả lỗi vì PR đã `MERGED` — tại sao không tạo lại PR tự động?
- **Tình huống 4:** POST timeout — phải GET lại trước khi retry vì sao?

Học viên ghi nguyên nhân có thể, dữ liệu cần kiểm tra và cách xử lý an toàn. Không thay quyền repository hoặc branch restrictions chỉ để làm thử nghiệm thành công.

### Phần F — Đánh giá liên hệ DevOps

1. PR created có tự chạy pipeline không? Điều kiện gì trong `bitbucket-pipelines.yml`?
2. Reviewer được thêm qua API có bắt buộc phải approve không?
3. Nếu source SHA thay đổi sau push, kết quả CI trước đó còn đủ không?
4. Vì sao bot không được dùng `PUT {"state":"MERGED"}`?
5. Khi nhận webhook retry, dùng khóa/idempotency nào để không tạo PR trùng?
6. Nếu PR từ fork, cần kiểm tra repository nào trong URL và trong `source` JSON?

### Tiêu chí nghiệm thu

| Tiêu chí | Dấu hiệu đạt |
| --- | --- |
| Đúng Cloud API | Sử dụng host `api.bitbucket.org/2.0` và `pullrequests`. |
| Xác thực an toàn | Token đúng loại/scope/quyền, không lộ credential. |
| Tạo PR đúng | Có title, source, destination, đúng repo đích; POST được duyệt. |
| Truy vấn đủ | Có `GET` list/detail, `q`/`sort`, phân trang `next`. |
| Cập nhật có kiểm soát | Chỉ PUT PR OPEN, kiểm tra before/after và tránh ghi đè. |
| Chống trùng | GET trước POST, re-query khi timeout, xử lý concurrent jobs. |
| Code review | Không coi reviewer list = approval hoặc PR created = merge. |
| CI/CD | Biết đối chiếu source SHA, pipeline run và quyền triển khai. |
| Audit | Có PR ID/link, HTTP status, timestamp và mô tả kết quả thật hoặc ghi mô phỏng. |

## 15. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách đúng |
| --- | --- | --- |
| Dùng endpoint `/rest/api/latest/projects/...` cho Bitbucket Cloud | Sai API và schema | Dùng Cloud `/2.0/repositories/.../pullrequests`. |
| Nhầm repository trong URL là source fork | PR không đúng đích | URL phải là destination, source repo nằm trong JSON. |
| Tạo PR trước khi push branch | 400/branch invalid | Push source ref, rồi xác minh branch tồn tại. |
| Quên khai báo destination | PR về default branch ngoài ý muốn | Khai báo branch đích rõ trong automation. |
| Dùng display name cho reviewer | Chọn sai người, vi phạm privacy | Dùng UUID hợp lệ khi API hỗ trợ. |
| Cho rằng `201` = đủ approval | Bỏ qua code review | Xem reviewers, approval/merge checks và CI riêng. |
| Chỉ lấy trang đầu từ GET list | Bỏ sót PR | Theo `next` đến hết. |
| Cho rằng list không trả reviewers nghĩa không có reviewers | Báo cáo sai | GET chi tiết hoặc dùng `fields` đúng. |
| Tự nối `q` không URL encode | Query lỗi hoặc lọc nhầm | Dùng `--data-urlencode`/HTTP client params. |
| PUT full object từ bản đọc cũ | Ghi đè mô tả/người review | Chỉ đổi trường cần thiết, so dữ liệu mới nhất. |
| PUT PR đã Merged | Lỗi trạng thái | Chỉ PUT PR `OPEN`; không tự mở lại bằng state. |
| POST lại ngay sau timeout | Tạo PR trùng | GET kiểm tra trước retry, dùng idempotency. |
| Cho rằng PUT metadata đã thay code | PR chưa có sửa đổi Git | Git commit/push riêng. |
| Dùng `403` làm lý do cấp Admin | Mở quyền quá rộng | Xác minh scope, repo access và chính sách. |
| Tắt merge checks khi bot báo lỗi | Rủi ro đưa mã chưa review vào main | Xử lý điều kiện blocking đúng nguyên nhân. |
| Ghi token, raw description hoặc log nhạy cảm | Rò rỉ secret/PII | Secret manager, masking và log tối thiểu. |
| Dùng URL API do người lạ cung cấp làm mục tiêu fetch | Nguy cơ SSRF/exfiltration | Allowlist host/path và kiểm tra redirect. |

## 16. Câu hỏi tự kiểm tra

**1. Endpoint Cloud để tạo PR là gì?**  
`POST https://api.bitbucket.org/2.0/repositories/{workspace}/{repo_slug}/pullrequests`, trong đó repository ở URL là **đích** của PR.

**2. Hai trường tối thiểu trong JSON tạo PR là gì?**  
`title` và `source.branch.name`. Có thể khai báo `destination.branch.name` để chọn nhánh đích rõ ràng.

**3. Nếu không truyền destination, Bitbucket Cloud mặc định gì?**  
Nhánh chính của repository đích (`repository.mainbranch`) theo tài liệu tạo PR; automation vẫn nên khai báo tường minh.

**4. Khi tạo PR từ fork, đặt repository nguồn ở đâu?**  
Trong `source.repository` của JSON; URL POST luôn trỏ repository đích.

**5. `reviewers[]` có bảo đảm đủ approval để merge không?**  
Không. Đây là danh sách người được mời; việc approve và merge checks là cơ chế khác.

**6. Tại sao cần `read:pullrequest:bitbucket` và `write:pullrequest:bitbucket` cho token ghi theo tài liệu?**  
API token scopes có thể yêu cầu cả hai; scope không thay thế quyền repository của danh tính cấp token.

**7. Làm sao lấy mọi PR trong một repository?**  
GET collection, đọc `values[]` và theo URL `next` đến khi hết, không chỉ trang đầu.

**8. `q` và `sort` dùng để làm gì?**  
`q` lọc dữ liệu theo trường/biểu thức được hỗ trợ; `sort` sắp xếp kết quả, ví dụ `-updated_on`.

**9. Vì sao `fields` cần giữ `next` khi lọc response?**  
Vì nếu loại bỏ URL trang tiếp, ứng dụng có thể không lấy được tất cả kết quả.

**10. Khi nào được PUT một PR?**  
Theo API Cloud, chỉ **PR đang mở** mới được cập nhật; quyền và field thay đổi phải phù hợp.

**11. PUT title/description có tự tạo commit mới không?**  
Không. Metadata PR khác mã Git; muốn sửa code phải commit/push.

**12. Vì sao thay reviewers qua PUT cần kiểm tra thận trọng?**  
Vì đây là danh sách tài khoản, thao tác có thể tác động toàn bộ danh sách và vô tình mất người review cần thiết.

**13. Có thể merge PR bằng `PUT {"state":"MERGED"}` không?**  
Không. Merge có endpoint `POST /pullrequests/{id}/merge`, đi kèm quyền và merge checks.

**14. POST bị timeout thì nên làm gì?**  
GET lại xem PR đã được tạo chưa; không POST lại ngay vì request đầu có thể đã thành công ở server.

**15. Tại sao không dùng mỗi PR ID trong cơ sở dữ liệu tập trung?**  
Vì PR ID có ý nghĩa trong một repository; cần ghép repo identity và PR ID.

**16. Một PR có state OPEN và pipeline xanh cũ có chắc sẵn sàng merge không?**  
Không. Cần kiểm tra source SHA hiện tại, reviewer/approval, merge checks, quyền và trạng thái build áp dụng cho revision cần merge.

**17. Vì sao phải validate URL `next` trước khi server tự gọi?**  
Để tránh chuyển credential tới host không tin cậy qua URL/redirect; chỉ chấp nhận API URL hợp lệ.

**18. Khi nào nên dừng automation thay vì tự sửa PR?**  
Khi repo/branch không rõ, thiếu quyền, có nhiều PR ứng viên, state không phù hợp, nội dung bị thay đổi đồng thời hoặc CI/security policy chưa thỏa.

## Tài liệu tham khảo

1. [Bitbucket Cloud REST API — Pullrequests](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-pullrequests/) — Endpoint tạo, list, get, update và các thao tác review/merge liên quan.
2. [Bitbucket Cloud REST API — Introduction](https://developer.atlassian.com/cloud/bitbucket/rest/intro/) — `q`, `sort`, `fields`, pagination, dữ liệu JSON và API conventions.
3. [Bitbucket Cloud REST API — Authentication methods](https://developer.atlassian.com/cloud/bitbucket/rest/intro/#authentication) — Hướng dẫn xác thực/token, chọn đúng loại credential.
4. [Pull request and merge settings — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/pull-request-and-merge-settings/) — Cấu hình PR, chiến lược merge và các điều kiện liên quan.
5. [Suggest or require checks before a merge — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/) — Merge checks và cách kiểm soát merge.
6. [Use pull requests for code review — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/use-pull-requests-for-code-review/) — Vai trò reviewer và vòng đời PR.
7. [Bitbucket Cloud REST API — Repositories](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-repositories/) — Đọc repository, ref và quyền liên quan khi chuẩn bị tạo PR.

## Tóm tắt

Bitbucket Cloud REST API v2.0 cho phép **POST tạo**, **GET liệt kê/đọc** và **PUT cập nhật** pull request trong repository đích. Tạo PR tối thiểu dùng **`title`** và **`source.branch.name`**; automation nên khai báo **`destination`** để tránh sai nhánh. Khi truy vấn, phải xử lý **`q`, `sort`, `fields` và phân trang `next`**; khi cập nhật, chỉ thao tác trên **PR đang mở**, đọc lại dữ liệu hiện tại, tránh ghi đè đồng thời và xác minh kết quả sau PUT. Token phải đúng loại/scope, có quyền repository hợp lệ và không bị lộ. Cuối cùng, **API PR không thay thế Git push, code review, merge checks, Pipelines hay deployment**: mã muốn phát hành cần được kiểm tra theo commit SHA, reviewer, CI và quy trình merge/phát hành riêng. Thực hành theo các nguyên tắc này giúp đội nhóm tự động hóa cộng tác trên Bitbucket **có truy vết và an toàn**.



