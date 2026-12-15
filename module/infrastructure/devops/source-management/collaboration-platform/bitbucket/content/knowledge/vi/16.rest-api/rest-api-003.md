# Đọc định danh workspace, repository slug và UUID trong Bitbucket Cloud REST API

Khi một nhóm tích hợp **Bitbucket Cloud REST API** với công cụ quản lý thay đổi, hệ thống báo cáo hoặc quy trình CI/CD, câu hỏi quan trọng không chỉ là “repository có tên gì?”, mà còn là **“chúng ta đang tham chiếu đúng workspace và đúng repository hay chưa?”**. Tên hiển thị có thể trùng hoặc thay đổi; đường dẫn URL có thể đổi khi đổi tên; trong khi **UUID** giúp nhận diện một đối tượng ổn định hơn.

Bài thuộc chương **REST API** của mô-đun **COLLABORATION_BITBUCKET**. Kỹ năng đọc định danh là nền tảng để gọi API của workspace, repository, branch, pull request, code review, merge checks, Bitbucket Pipelines, webhook và runner đúng phạm vi, đặc biệt khi tổ chức có nhiều workspace hoặc repository tên gần giống nhau.

> **Phạm vi:** Bài nói về **Bitbucket Cloud REST API 2.0** tại `https://api.bitbucket.org/2.0`, không áp dụng nguyên xi cho Bitbucket Data Center. Các UUID, workspace, repository, project và JSON bên dưới đều là **dữ liệu giả lập**. Lệnh ví dụ chỉ dùng để **GET/đọc**, không tạo, sửa hoặc xóa tài nguyên.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **workspace name**, **workspace ID/slug**, **workspace UUID**, **repository name**, **repository slug**, **repository UUID** và **repository full_name**.
2. Xác định hai thành phần đường dẫn `{workspace}/{repo_slug}` trong URL trang Bitbucket và REST API.
3. Đọc phản hồi JSON của `GET /workspaces/{workspace}` và `GET /repositories/{workspace}/{repo_slug}`.
4. Lấy đúng định danh từ danh sách workspaces/repositories có **phân trang**.
5. Chọn **slug để hiển thị/điều hướng** và **UUID để ghi nhớ danh tính ổn định**, tránh nhầm sau khi đổi tên.
6. Hiểu dấu ngoặc nhọn bao quanh UUID của Bitbucket và cách mã hóa chúng khi đặt trong URL.
7. Đọc các biến định danh được Bitbucket Pipelines cung cấp và đối chiếu webhook/API khi cần tích hợp.
8. Phát hiện lỗi phổ biến: nhầm project key với workspace ID, nhầm tên repo với slug, thiếu quyền hoặc dùng dữ liệu cũ.

## 2. Cấu trúc tổ chức: workspace → project → repository

Trong Bitbucket Cloud:

- **Workspace** là không gian cộng tác chứa project, repository và những cài đặt/phân quyền liên quan.
- **Project** nhóm các repository theo sản phẩm hoặc miền công việc. Project có **key** và có thể có **UUID** riêng.
- **Repository** chứa Git history, nhánh, commit, pull request và những cấu hình như Pipelines/webhook.

```mermaid
flowchart TD
    W["Workspace\nname: ACME Development\nslug: acme-dev\nUUID: {workspace-uuid}"]
    W --> P["Project\nkey: ORD\nname: Order Platform"]
    P --> R1["Repository\nname: Orders API\nslug: orders-api\nUUID: {repo-uuid-1}"]
    P --> R2["Repository\nname: Orders Web\nslug: orders-web\nUUID: {repo-uuid-2}"]
    W --> P2["Project khác\nkey: OPS"]
    P2 --> R3["Repository\nname: Deploy Scripts\nslug: deploy-scripts"]
```

Ví dụ, URL repository:

```text
https://bitbucket.org/acme-dev/orders-api
                     └──┬───┘ └───┬───┘
                 workspace slug  repository slug
```

**Project key `ORD` không nằm trong hai đoạn đường dẫn này.** Không tạo URL `https://bitbucket.org/ORD/orders-api` chỉ vì repo thuộc project ORD. Tương tự, hai repository ở hai workspace khác nhau có thể cùng slug `orders-api`; vì vậy một slug riêng lẻ **không đủ nhận diện repository trên toàn Bitbucket Cloud**.

## 3. Bảng phân biệt các định danh quan trọng

| Trường/khái niệm | Ví dụ giả định | Ở đâu và dùng để làm gì? | Có thể thay đổi? |
| --- | --- | --- | --- |
| Workspace **name** | `ACME Development` | Tên dễ đọc cho thành viên trong giao diện. | Có thể đổi; không dùng làm path API. |
| Workspace **slug** / **Workspace ID** | `acme-dev` | Đoạn đầu trong URL repo; thường là giá trị path parameter `{workspace}`. | Có thể đổi, ảnh hưởng URL. |
| Workspace **UUID** | `{6b4e89a1-52d4-4c87-9b61-d2a5fcae7281}` | Định danh riêng của workspace, thích hợp lưu trong tích hợp. | Được thiết kế là định danh bất biến của đối tượng. |
| Repository **name** | `Orders API` | Tên hiển thị của repository. | Có thể đổi. |
| Repository **slug** | `orders-api` | Đoạn cuối URL repository, path parameter `{repo_slug}`. | Có thể đổi khi đổi tên repository. |
| Repository **UUID** | `{82bead2c-85cd-4f92-bc86-4a3abbbde451}` | Định danh riêng của repository, hữu ích khi rename/move. | Ổn định theo vòng đời của cùng đối tượng repository. |
| Repository **full_name** | `acme-dev/orders-api` | Tên đầy đủ gồm workspace slug và repository slug. | Thay đổi khi một trong hai slug đổi. |
| Project **key** | `ORD` | Phân loại các repository trong workspace. | Không phải workspace slug hay repo slug. |
| Git **commit hash** | `f2a90bc...` | Định danh một Git commit, không phải định danh repository. | Đối tượng khác với workspace/repository UUID. |

**Quy tắc nhanh:** `name` để đọc, `slug` để lập URL, `full_name` để nhìn rõ cặp workspace/repo, `uuid` để lưu danh tính đối tượng. Với việc gọi API, ưu tiên sử dụng các `links.*.href` mà phản hồi cung cấp thay vì tự đoán địa chỉ.

### Workspace ID là gì?

Trong giao diện Bitbucket Cloud, **Workspace ID** là cách gọi quen thuộc cho **workspace slug**. Nó **không phải** chuỗi UUID trong JSON. Ví dụ Workspace ID `acme-dev` tương ứng `workspace.slug = "acme-dev"`, trong khi `workspace.uuid` là một giá trị khác.

### Repository slug khác repository name thế nào?

**Slug** là dạng tên phù hợp URL mà Bitbucket sinh từ repository name. Ví dụ:

```text
Repository name:  Orders API
Repository slug:  orders-api
Repository URL:   https://bitbucket.org/acme-dev/orders-api
```

Tên có dấu cách, chữ hoa hoặc một số ký tự đặc biệt có thể được chuyển đổi khi tạo slug. **Không tự viết hàm “lowercase rồi thay dấu cách” để đoán slug:** các trường hợp Unicode và quy tắc đặt tên có thể khác cách suy đoán. Hãy đọc slug từ **đường dẫn thực tế** hoặc `full_name`/link được API trả về.

## 4. Đọc đường dẫn trên trình duyệt và Git remote

Người mới thường thấy một trong các địa chỉ:

```text
# Trang web
https://bitbucket.org/acme-dev/orders-api

# HTTPS Git remote
https://bitbucket.org/acme-dev/orders-api.git

# SSH Git remote
git@bitbucket.org:acme-dev/orders-api.git

# REST API 2.0
https://api.bitbucket.org/2.0/repositories/acme-dev/orders-api
```

Trong cả bốn ví dụ, **workspace slug** là `acme-dev` và **repository slug** là `orders-api`. Tiền tố `api.bitbucket.org/2.0` là tên miền/phiên bản dịch vụ REST, **không phải workspace**.

Từ bản clone Git đã được cấp quyền, bạn có thể kiểm tra:

```bash
git remote -v
```

Kết quả cho biết URL của remote (thường `origin`). Tuy nhiên:

- Một bản clone có thể có `origin` trỏ tới **fork**, còn `upstream` mới là repository của tổ chức.
- URL remote có thể lỗi thời sau rename/move; đường dẫn trong Git **không đủ chứng minh** đối tượng hiện tại.
- `git config user.name` hoặc `user.email` là metadata tác giả commit, **không liên quan** workspace/repository UUID.
- Không suy ra UUID bằng cách chuyển đổi chuỗi slug; UUID phải được lấy từ Bitbucket.

## 5. Đọc thông tin workspace từ REST API

Endpoint cơ bản:

```http
GET https://api.bitbucket.org/2.0/workspaces/{workspace}
```

Ở vị trí `{workspace}`, dùng **workspace slug** (ví dụ `acme-dev`) hoặc định danh mà endpoint hỗ trợ. Dưới đây là một phản hồi **giả lập, rút gọn**:

```json
{
  "type": "workspace",
  "name": "ACME Development",
  "slug": "acme-dev",
  "uuid": "{6b4e89a1-52d4-4c87-9b61-d2a5fcae7281}",
  "links": {
    "self": {
      "href": "https://api.bitbucket.org/2.0/workspaces/acme-dev"
    },
    "html": {
      "href": "https://bitbucket.org/acme-dev"
    }
  }
}
```

Đọc JSON:

- `name` là nhãn hiển thị `ACME Development`, có thể chứa dấu cách.
- `slug` là `acme-dev`, dùng để tạo URL REST và URL giao diện cho workspace.
- `uuid` là định danh bền hơn, dùng trong dữ liệu tích hợp.
- `links.self.href` chỉ đến API resource; `links.html.href` chỉ đến giao diện web.

Không nhầm `links.self.href` của **workspace** với API của **repository**. Mỗi loại tài nguyên có URL và định danh riêng.

### Đọc bằng curl + jq trên Bash

Nếu bạn được cấp **OAuth 2.0 access token** có quyền đọc cần thiết và token đang được cấp qua cơ chế bí mật của môi trường, ví dụ:

```bash
# BB_OAUTH_ACCESS_TOKEN được cung cấp an toàn từ môi trường/secret manager.
# Không gõ giá trị token thật vào tài liệu hoặc commit.
curl --fail --silent --show-error \
  --header "Authorization: Bearer $BB_OAUTH_ACCESS_TOKEN" \
  --header "Accept: application/json" \
  "https://api.bitbucket.org/2.0/workspaces/acme-dev" \
  | jq '{name, slug, uuid, api_url: .links.self.href}'
```

Chỉ chạy khi workspace thật tồn tại, token hợp lệ và có quyền. Lệnh ví dụ **không được thực thi trong bài học**. `jq` là công cụ lọc JSON tùy chọn; nếu chưa cài, có thể xem JSON đầy đủ hoặc dùng parser tương đương.

**Xác thực:** Bearer trên dùng **OAuth 2.0 access token**. Atlassian API token có thể dùng **HTTP Basic với Atlassian email + token** theo hướng dẫn cụ thể; không mặc định mọi token đều dùng được dưới dạng Bearer. Quyền/scope và khả năng xem repository private phải được kiểm tra theo loại credential.

## 6. Đọc repository slug và UUID từ REST API

Endpoint:

```http
GET https://api.bitbucket.org/2.0/repositories/{workspace}/{repo_slug}
```

Ví dụ:

```text
GET https://api.bitbucket.org/2.0/repositories/acme-dev/orders-api
```

Phản hồi **giả lập, giản lược**:

```json
{
  "type": "repository",
  "name": "Orders API",
  "uuid": "{82bead2c-85cd-4f92-bc86-4a3abbbde451}",
  "full_name": "acme-dev/orders-api",
  "is_private": true,
  "scm": "git",
  "workspace": {
    "type": "workspace",
    "slug": "acme-dev",
    "uuid": "{6b4e89a1-52d4-4c87-9b61-d2a5fcae7281}"
  },
  "project": {
    "type": "project",
    "key": "ORD"
  },
  "links": {
    "self": {
      "href": "https://api.bitbucket.org/2.0/repositories/acme-dev/orders-api"
    },
    "html": {
      "href": "https://bitbucket.org/acme-dev/orders-api"
    }
  }
}
```

### Cần lấy trường nào?

| Mục đích | Trường khuyến nghị | Lý do |
| --- | --- | --- |
| Hiển thị tên repository cho con người | `name` | Thân thiện và dễ hiểu. |
| Xác định repository duy nhất trong hệ thống tích hợp | `uuid` | Không phụ thuộc tên hiển thị/slug. |
| Biết repository thuộc workspace nào | `workspace.uuid` và `workspace.slug` nếu được trả về | Có cả danh tính ổn định và đường dẫn dễ đọc. |
| Tạo đường dẫn giao diện hiện hành | `links.html.href` | Dùng link được server cung cấp. |
| Gọi tiếp API repo | `links.self.href` | Tránh ghép URL sai. |
| Hiển thị cặp workspace/repository | `full_name` | Dạng `workspace-slug/repo-slug`. |
| Lấy repo slug khi cần | Phần sau dấu `/` của `full_name`, hoặc path/field có sẵn phù hợp | Không dùng `name` để tự suy ra slug. |

**Chú ý về schema:** Tên path parameter `repo_slug` trong tài liệu REST không đồng nghĩa phản hồi repository **luôn có field top-level `slug`**. Trong những response được tối giản hoặc object được lồng vào PR/webhook, có thể chỉ có `full_name`, `uuid`, `links` hoặc một số trường. Nếu cần thông tin đầy đủ, gọi **GET repository resource** và xem `fields` được yêu cầu.

### Lọc kết quả với jq

```bash
curl --fail --silent --show-error \
  --header "Authorization: Bearer $BB_OAUTH_ACCESS_TOKEN" \
  --header "Accept: application/json" \
  "https://api.bitbucket.org/2.0/repositories/acme-dev/orders-api" \
  | jq '{name, full_name, uuid, workspace_uuid: .workspace.uuid, html: .links.html.href}'
```

Nếu bạn chỉ biết repository name hiển thị `Orders API`, cách an toàn là **mở repository trên Bitbucket** hoặc liệt kê repository qua API và đối chiếu `name`, `full_name`, `uuid`; không chỉ thử đoán `Orders-API` rồi kết luận không tồn tại nếu bị 404.

## 7. Lấy danh sách workspaces và repositories

### 7.1. Workspaces mà tài khoản có thể truy cập

Endpoint:

```http
GET https://api.bitbucket.org/2.0/user/workspaces
```

Đây là **danh sách có phân trang**. Một phần response giả lập:

```json
{
  "pagelen": 25,
  "values": [
    {
      "type": "workspace_access",
      "administrator": false,
      "workspace": {
        "type": "workspace",
        "slug": "acme-dev",
        "uuid": "{6b4e89a1-52d4-4c87-9b61-d2a5fcae7281}"
      }
    }
  ],
  "next": "https://api.bitbucket.org/2.0/user/workspaces?page=2"
}
```

**Điểm dễ nhầm:** Ở endpoint `/user/workspaces`, định danh nằm trong `values[].workspace.slug` và `values[].workspace.uuid`, **không phải** `values[].slug` ở cấp ngoài. `administrator` cho biết quyền quản trị workspace của tài khoản trên kết quả đó; nó không tự cho biết tất cả quyền với từng repository.

```bash
# Ví dụ với OAuth token được cấu hình hợp lệ
curl --fail --silent --show-error \
  --header "Authorization: Bearer $BB_OAUTH_ACCESS_TOKEN" \
  "https://api.bitbucket.org/2.0/user/workspaces" \
  | jq '.values[] | {slug: .workspace.slug, uuid: .workspace.uuid, administrator}'
```

Lệnh trên **chỉ đọc trang đầu**. Nếu có `next`, hệ thống tích hợp phải đi theo link đó (với cùng xác thực) đến khi không còn trang tiếp theo. Không hard-code rằng tài khoản chỉ có 25 workspace hoặc rằng trang 2 luôn tồn tại.

### 7.2. Liệt kê repositories thuộc workspace

```http
GET https://api.bitbucket.org/2.0/repositories/{workspace}
```

Ví dụ truy vấn `acme-dev`:

```bash
curl --fail --silent --show-error \
  --header "Authorization: Bearer $BB_OAUTH_ACCESS_TOKEN" \
  "https://api.bitbucket.org/2.0/repositories/acme-dev" \
  | jq '.values[] | {name, full_name, uuid}'
```

Kết quả có thể có nhiều repository trùng **name** với tên khác ở workspace khác, nhưng `uuid` phải gắn với đúng đối tượng. Danh sách trả theo **quyền truy cập**, có thể không hiển thị repository private mà token không được phép đọc.

### 7.3. Lưu ý khi xử lý danh sách qua API

- Phản hồi danh sách thường có `values`, `pagelen`, `next` và các metadata khác; chỉ đọc trang đầu có thể bỏ sót repository cần tìm.
- Hãy dùng **URL `next` do API trả về**, không tự ghép `page=2` cho mọi endpoint và không bỏ `Authorization` khi theo trang.
- Kiểm soát rate limits và mã `429 Too Many Requests` theo hướng dẫn dịch vụ; không retry vô hạn.
- Với JSON lớn, có thể dùng query `fields=` để chỉ trả các trường cần thiết, nhưng cần hiểu các field lồng nhau trước khi lọc.
- Khi lưu danh sách vào DB, dùng UUID làm khóa nhận diện; lưu thêm slug/full_name mới nhất như **thuộc tính có thể cập nhật**.

## 8. UUID trong JSON và trong URL

UUID của Bitbucket Cloud được biểu diễn dạng chuỗi có **dấu ngoặc nhọn**:

```text
Workspace UUID:  {6b4e89a1-52d4-4c87-9b61-d2a5fcae7281}
Repository UUID: {82bead2c-85cd-4f92-bc86-4a3abbbde451}
```

Đây **không phải** hai giá trị giống nhau; workspace và repository là hai tài nguyên khác loại, có UUID riêng. Đừng bỏ dấu ngoặc nhọn khi so sánh tùy tiện nếu hệ thống đang lưu dạng Bitbucket trả về; nếu chuẩn hóa, phải thống nhất quy tắc ở mọi nguồn.

### Gọi API bằng UUID

Tài liệu Bitbucket Cloud REST API giới thiệu cách dùng UUID để nhận diện repository mà không lệ thuộc tên. Trong URL, ký tự `{` và `}` cần được mã hóa thành `%7B` và `%7D`.

```text
# Workspace theo UUID (endpoint hỗ trợ)
GET https://api.bitbucket.org/2.0/workspaces/%7B6b4e89a1-52d4-4c87-9b61-d2a5fcae7281%7D

# Repository theo UUID trong vị trí repo_slug, với workspace slug hiện hành
GET https://api.bitbucket.org/2.0/repositories/acme-dev/%7B82bead2c-85cd-4f92-bc86-4a3abbbde451%7D
```

Khi thay đổi workspace slug hoặc repo slug, một định danh UUID ổn định giúp tích hợp tìm lại đối tượng. **Không mặc định mọi endpoint đều chấp nhận UUID ở mọi path parameter**; hãy đọc tài liệu của endpoint cụ thể hoặc ưu tiên `links.self.href` từ phản hồi đầy đủ. Các ví dụ UUID trên chỉ là chuỗi minh họa, không thể gọi thành công ngoài đời.

### Phân biệt UUID của các đối tượng khác nhau

| Giá trị | Đối tượng | Không nhầm với |
| --- | --- | --- |
| `workspace.uuid` | Workspace | Account ID của một người dùng, project UUID, repo UUID. |
| `repository.uuid` | Repository Git | Commit SHA, repo slug hoặc pull request ID. |
| `project.uuid` | Project trong workspace | `project.key` như `ORD`. |
| `BITBUCKET_PIPELINE_UUID` | Một lần chạy Pipeline | Repository UUID hoặc commit hash. |
| `BITBUCKET_COMMIT` | Git commit SHA | UUID của repository hoặc Pipeline. |

**Không dùng tên chủ sở hữu hoặc username cũ thay workspace slug.** Bitbucket Cloud đã chuyển từ các endpoint cũ về team/user sang tài nguyên workspace; tích hợp mới nên đọc `workspace` chứ không phụ thuộc `owner.username` hoặc `/2.0/teams/*`.

## 9. Dùng định danh đúng trong một hệ thống tích hợp

Một tích hợp thực tế thường phải lưu quan hệ “một repository trong Bitbucket ↔ một bản ghi trong hệ thống nội bộ”. Nếu chỉ lưu `"acme-dev/orders-api"`, rename workspace/repo sẽ khiến job hoặc URL cũ không còn đúng.

### Mô hình dữ liệu đề xuất

```json
{
  "provider": "bitbucket-cloud",
  "workspace_uuid": "{6b4e89a1-52d4-4c87-9b61-d2a5fcae7281}",
  "workspace_slug": "acme-dev",
  "repository_uuid": "{82bead2c-85cd-4f92-bc86-4a3abbbde451}",
  "repository_slug": "orders-api",
  "repository_full_name": "acme-dev/orders-api",
  "html_url": "https://bitbucket.org/acme-dev/orders-api"
}
```

**Nguyên tắc lưu trữ:**

1. **Khóa nhận diện lâu dài:** dùng `repository_uuid` (và `workspace_uuid` khi cần phân quyền/định tuyến theo workspace).
2. **Thông tin đọc được:** giữ `workspace_slug`, `repository_slug`, `full_name`, URL hiện hành để hiển thị và điều hướng.
3. **Đồng bộ định kỳ hoặc khi nhận sự kiện:** khi metadata đổi, cập nhật slug/full_name/links mà **không tạo bản ghi repository mới** chỉ vì tên mới.
4. **Kiểm tra quyền:** API token có thể mất quyền xem repo dù UUID không đổi. UUID không phải credential.
5. **Phân biệt fork:** một bản fork là một repository riêng, có UUID riêng dù tên hoặc commit giống repository gốc.

### Thuật toán đọc định danh đơn giản

```text
Input: workspaceSlug = "acme-dev", repositorySlug = "orders-api"
1. GET /2.0/repositories/acme-dev/orders-api
2. Kiểm tra response.type = "repository".
3. Lấy repository.uuid và workspace.uuid (nếu được trả về).
4. Lấy full_name và links.self/html hiện hành.
5. Lưu uuid làm key; lưu slug/URL làm metadata.
6. Những lần đồng bộ sau: tìm bản ghi theo uuid trước rồi cập nhật metadata.
7. Nếu endpoint trả lỗi: kiểm tra quyền, workspace và tình trạng rename trước khi kết luận repo bị xóa.
```

**Trường hợp response thiếu `workspace.uuid`:** object lồng trong PR, webhook hoặc response có `fields` giới hạn có thể chỉ chứa vài trường. Có thể gọi `GET /workspaces/{workspace}` để lấy thêm thông tin thay vì tự sinh UUID từ slug.

## 10. Định danh trong Bitbucket Pipelines và webhook

Nếu công cụ chạy **bên trong Bitbucket Pipelines**, môi trường có sẵn một số biến:

| Biến môi trường | Nội dung | Dùng để làm gì? |
| --- | --- | --- |
| `BITBUCKET_WORKSPACE` | Định danh/tên workspace do Pipelines cung cấp. | Xác định ngữ cảnh workspace; đối chiếu với slug/API khi cần. |
| `BITBUCKET_WORKSPACE_UUID` | Workspace UUID. | Tham chiếu workspace ổn định khi đồng bộ hệ thống. |
| `BITBUCKET_REPO_SLUG` | Repository slug thân thiện URL. | Tạo URL hoặc xác định repository trong workspace. |
| `BITBUCKET_REPO_UUID` | Repository UUID. | Nhận diện repository không phụ thuộc slug. |
| `BITBUCKET_REPO_FULL_NAME` | `workspace/repo-slug`. | Hiển thị và điều hướng đúng cặp. |
| `BITBUCKET_COMMIT` | Commit hash tạo ra lần chạy. | Truy vết bản build tới Git commit, **không phải repo UUID**. |
| `BITBUCKET_PIPELINE_UUID` | UUID của lần chạy Pipeline. | Theo dõi đúng job/build, không dùng làm repository key. |

Ví dụ lệnh chỉ đọc trong Pipeline:

```bash
# Lưu ý: không echo token hoặc biến chứa secret.
printf 'workspace=%s\nrepo_slug=%s\nrepo_uuid=%s\ncommit=%s\n' \
  "$BITBUCKET_WORKSPACE" \
  "$BITBUCKET_REPO_SLUG" \
  "$BITBUCKET_REPO_UUID" \
  "$BITBUCKET_COMMIT"
```

Với **webhook**, payload event thường có thông tin repository như `uuid` hoặc `full_name`, nhưng đối tượng có thể bị rút gọn tùy loại event. Không giả định mọi event đều mang đủ `workspace.uuid`; xác thực webhook bằng **HMAC secret**, kiểm tra nguồn/loại event, rồi bổ sung metadata bằng API khi cần.

**UUID không chứng minh tính hợp lệ của request.** Bất kỳ ai cũng có thể gửi JSON chứa một UUID trông hợp lý; receiver phải xác thực nguồn webhook trước khi dùng nó để kích hoạt Pipelines, deploy hoặc cập nhật quyền.

## 11. Khi workspace hoặc repository được đổi tên

Giả sử repository ban đầu:

```text
Workspace slug: acme-dev
Repository name: Orders API
Repository slug: orders-api
Repository UUID: {82bead2c-85cd-4f92-bc86-4a3abbbde451}
Full name: acme-dev/orders-api
```

Sau khi quản trị viên đổi repository name thành `Order Service`, slug và URL có thể đổi:

```text
Repository name: Order Service
Repository slug: order-service
Repository UUID: {82bead2c-85cd-4f92-bc86-4a3abbbde451}
Full name: acme-dev/order-service
```

**Repository UUID giữ nguyên** vì đây vẫn là cùng repository; `full_name` và URL thay đổi. Nếu workspace ID đổi từ `acme-dev` thành `acme-platform`, thành phần đầu URL cũng đổi, còn workspace UUID là định danh của cùng workspace.

### Các nơi cần rà soát sau rename/move

- Git remote URL trên máy phát triển và cấu hình CI bên ngoài (`git remote -v`).
- Webhook receivers có allowlist dựa trên slug hoặc `full_name`.
- Tài liệu README, Jira/Confluence và các link PR/repository đang hard-code.
- Dashboard thống kê dùng `workspace_slug + repo_slug` làm khóa DB.
- Pipeline scripts và công cụ triển khai tự ghép URL hoặc kiểm tra tên repo.
- Quyền service token/ứng dụng tích hợp nếu repository chuyển phạm vi quản lý.

**Không nên coi HTTP 404 tại URL cũ là chứng cứ repository đã bị xóa.** Trước tiên xác minh rename, move, quyền truy cập và URL hiện hành. Trong các tình huống này, UUID lưu từ trước hoặc liên kết do API cung cấp giúp đối chiếu danh tính đúng hơn.

### Quyết định: khi nào dùng slug, khi nào dùng UUID?

| Nhu cầu | Ưu tiên | Lý do |
| --- | --- | --- |
| URL hiển thị trong README/PR | Slug hoặc `links.html.href` | Dễ đọc và phù hợp trình duyệt. |
| Log phục vụ con người | `full_name` **kèm** UUID | Người đọc dễ tìm, máy đối chiếu chính xác. |
| Khóa chính trong database tích hợp | Repository UUID | Ít bị ảnh hưởng khi rename. |
| Thiết lập theo workspace | Workspace UUID **kèm** slug hiện hành | Tránh nhầm hai workspace có tên gần giống. |
| Gọi API ở endpoint sử dụng path slug | Slug hiện hành hoặc `links.self.href` | Phù hợp endpoint; không giả định mọi path hỗ trợ UUID. |
| Phân quyền và xác thực | Token + quyền/scopes + chính sách repository | UUID/slug chỉ là định danh, không phải quyền truy cập. |

## 12. Xử lý lỗi khi đọc định danh qua REST API

| Hiện tượng | Khả năng | Cách chẩn đoán |
| --- | --- | --- |
| `401 Unauthorized` | Thiếu hoặc sai credential, token hết hạn. | Kiểm tra loại token, cách dùng Bearer/Basic và thời hạn; không dán token vào ticket. |
| `403 Forbidden` | Token hoặc tài khoản thiếu quyền/scope cho endpoint. | Kiểm tra quyền Read workspace/repository và scopes phù hợp. |
| `404 Not Found` | Sai workspace ID, repo slug cũ, repo bị xóa hoặc không thể xem bằng quyền hiện tại. | Đối chiếu URL Bitbucket, UUID lưu trước đó và quyền. |
| `429 Too Many Requests` | Vượt giới hạn gọi API. | Giảm tốc, đọc `Retry-After` nếu có, cache và dùng phân trang. |
| `workspace.name` khác giá trị trong URL | Nhầm tên hiển thị với slug. | Dùng `workspace.slug` thay vì `name`. |
| Không có `repository.slug` trong JSON | Schema response không chứa field top-level tên `slug` hoặc response rút gọn. | Đọc `full_name`, links hoặc GET repo resource. |
| Chỉ lưu `orders-api`, lấy sai repo | Nhiều workspace có repo cùng slug. | Luôn đối chiếu workspace slug/UUID và repo UUID. |
| Parse `values[].uuid` từ `/user/workspaces` cho ra null | UUID nằm trong `values[].workspace.uuid`. | Kiểm tra cấu trúc JSON endpoint. |
| So sánh UUID không khớp | Có/không có `{` `}`, chữ hoa/chữ thường hoặc dữ liệu cũ. | Chuẩn hóa có kiểm soát, lưu cả giá trị nguyên gốc nếu cần. |
| URL API có `{uuid}` không hoạt động | Dấu ngoặc chưa được mã hóa hoặc endpoint không hỗ trợ UUID. | Mã hóa `%7B`/`%7D`, xem docs endpoint và link self. |
| Danh sách thiếu repository | Chỉ lấy trang đầu, token không có quyền hoặc scope workspace sai. | Đi theo `next`, kiểm tra người dùng và phạm vi token. |
| UUID repo khác sau fork | Fork tạo repository mới. | So sánh `uuid`, `parent`/fork links và nguồn Git theo API. |

### Kiểm tra nhanh khi nghi sai repo

1. Xác nhận **workspace slug** ở thanh địa chỉ Bitbucket và từ `GET /workspaces/{workspace}`.
2. Mở đúng repository trong workspace đó; ghi lại URL và **`full_name`**.
3. Gọi `GET /repositories/{workspace}/{repo_slug}`, lấy **repo UUID**.
4. Đối chiếu với UUID hệ thống tích hợp lưu trước đây.
5. Nếu không khớp, kiểm tra fork/repository mới; nếu UUID khớp nhưng slug khác, xem lịch sử rename/move.
6. Ghi nhận kết luận kèm nguồn API và thời điểm đọc; không cập nhật production config chỉ từ tên hiển thị.

## 13. Bảo mật và vận hành khi đọc định danh

Các endpoint GET là **chỉ đọc**, nhưng dữ liệu trả về vẫn có thể tiết lộ tên sản phẩm nội bộ, project và repository private. Vì vậy:

- Chỉ dùng token của người dùng hoặc ứng dụng **được tổ chức cho phép**; cấp quyền tối thiểu. Các scope chính thức có thể khác theo loại credential: ví dụ API token/Forge có `read:workspace:bitbucket`, `read:repository:bitbucket`; OAuth dùng bộ scope tương ứng theo tài liệu.
- **Không** gắn token vào URL, commit, README, PR description hoặc log. Trong CI, lấy từ secret manager/secured variables, tránh in header `Authorization`.
- Đừng coi biết UUID là có quyền đọc repository private. API vẫn kiểm tra người gọi.
- Không đưa tên repository nhạy cảm vào hệ thống giám sát hoặc dashboard công khai nếu chưa được duyệt.
- Khi cache metadata, có cơ chế cập nhật slug/full_name/links và xóa quyền truy cập khi cần.
- Với tích hợp nhận webhook, xác minh chữ ký HMAC rồi mới tin repository ID; so sánh UUID với allowlist nội bộ.
- Khi xử lý lỗi mạng/API, dùng retry/backoff có giới hạn, thông báo đủ ngữ cảnh nhưng che credential.

## 14. Bài thực hành: phân biệt workspace, repo slug và UUID

### Phần A — Đọc JSON giả lập

Cho hai object:

```json
{
  "workspace": {
    "name": "ACME Development",
    "slug": "acme-dev",
    "uuid": "{6b4e89a1-52d4-4c87-9b61-d2a5fcae7281}"
  },
  "repository": {
    "name": "Orders API",
    "full_name": "acme-dev/orders-api",
    "uuid": "{82bead2c-85cd-4f92-bc86-4a3abbbde451}",
    "project": { "key": "ORD" }
  }
}
```

Hãy điền bảng:

| Câu hỏi | Câu trả lời của bạn |
| --- | --- |
| Workspace name là gì? | ... |
| Workspace ID/slug là gì? | ... |
| Workspace UUID là gì? | ... |
| Repository name là gì? | ... |
| Repository slug là gì? | ... |
| Repository full_name là gì? | ... |
| Repository UUID là gì? | ... |
| Project key là gì, có dùng thay workspace slug không? | ... |
| URL trang web repository là gì? | ... |
| GET API repository có path nào? | ... |

### Phần B — Thực hành API trên sandbox

Chỉ dùng **workspace/repository bạn được phép đọc**. Nếu không có credential hoặc tài nguyên thực hành, hãy viết các URL và phân tích JSON giả lập trên giấy, **không cần gọi API thật**.

1. Mở repo từ giao diện Bitbucket và ghi cặp `workspace-slug/repo-slug`.
2. Gọi `GET /workspaces/{workspace}`, ghi `name`, `slug`, `uuid`.
3. Gọi `GET /repositories/{workspace}/{repo_slug}`, ghi `name`, `full_name`, `uuid`, `links.self.href`.
4. Gọi endpoint liệt kê repositories và kiểm tra có `next` không; không cho rằng trang đầu luôn chứa repo bạn cần.
5. Giả lập rename `orders-api → order-service`: cho biết trường nào cần cập nhật và trường nào cần giữ để nhận diện repo.
6. Giả lập `acme-dev/orders-api` và `acme-labs/orders-api`: chứng minh tại sao cùng repo slug không có nghĩa là cùng repository.

### Phần C — Câu hỏi tự kiểm tra

1. Workspace ID được gọi trong giao diện Bitbucket Cloud là slug hay UUID?
2. Vì sao `full_name` chưa phải là định danh bất biến?
3. Nếu repository display name là `Orders API`, có nên luôn dùng `Orders-API` trong URL không? Vì sao?
4. `/2.0/user/workspaces` trả workspace UUID ở `values[].uuid` hay `values[].workspace.uuid`?
5. Có thể lấy UUID repository bằng cách băm chuỗi `acme-dev/orders-api` không?
6. Khi một repo đổi tên, nên dùng gì làm khóa đối chiếu dữ liệu của integration?
7. Có thể dùng project key `ORD` thay `acme-dev` trong `/repositories/{workspace}/{repo_slug}` không?
8. Vì sao `BITBUCKET_COMMIT` không thể thay `BITBUCKET_REPO_UUID`?
9. Tại sao webhook payload chứa repo UUID vẫn cần được xác thực?
10. Khi một GET trả 404, có nên kết luận chắc chắn repo đã bị xóa không?

**Gợi ý:** (1) Workspace ID là slug; (2) có thể đổi khi rename/move; (3) không, phải dùng slug chính xác; (4) `values[].workspace.uuid`; (5) không, UUID do Bitbucket cấp; (6) repository UUID; (7) không; (8) commit SHA nhận diện commit, UUID nhận diện repo; (9) UUID không phải chữ ký xác thực; (10) không, có thể sai slug hoặc thiếu quyền.

## 15. Checklist sử dụng khi tích hợp

- [ ] Tôi phân biệt được **workspace name, slug và UUID**.
- [ ] Tôi biết URL repo có dạng `workspace-slug/repo-slug`, **không** dùng project key thay workspace.
- [ ] Tôi đã lấy repo UUID bằng API thay vì tự sinh từ tên/slug.
- [ ] Tôi lưu UUID cho khóa nội bộ và slug/full_name cho hiển thị/URL.
- [ ] Tôi không mặc định mọi response đều chứa cùng tập trường hoặc có `repository.slug`.
- [ ] Tôi dùng `links.self.href` hoặc endpoint được tài liệu hóa để gọi tiếp.
- [ ] Tôi xử lý phân trang `values` / `next` khi liệt kê workspace/repository.
- [ ] Tôi phân biệt Git commit SHA, Pipeline UUID, project UUID với repository UUID.
- [ ] Tôi kiểm tra ảnh hưởng của rename/move tới Git remote, webhook và CI.
- [ ] Tôi dùng credential đúng loại, scope tối thiểu và không ghi secret vào log.
- [ ] Tôi đối chiếu đúng quyền trên repository private trước khi giải thích 403/404.
- [ ] Tôi xác minh định danh từ API/webhook trong ngữ cảnh thay đổi mã và chính sách nhóm.

## 16. Tài liệu tham khảo chính thức

- [Atlassian Developer — Bitbucket Cloud REST API: Workspaces](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-workspaces/): đọc workspace, cấu trúc `slug`, `name`, `uuid`, phân trang `/user/workspaces`.
- [Atlassian Developer — Bitbucket Cloud REST API: Repositories](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-repositories/): GET repository, liệt kê repositories, đối tượng repository và `full_name`/`uuid`.
- [Atlassian Developer — REST API introduction: UUID, URI, fields](https://developer.atlassian.com/cloud/bitbucket/rest/intro/): dạng UUID có ngoặc, mã hóa URI, cách dùng repository UUID, `fields` và quyền API.
- [Atlassian Developer — Deprecating teams API endpoints](https://developer.atlassian.com/cloud/bitbucket/bitbucket-api-teams-deprecation/): dùng workspace slug hoặc UUID thay các định danh team/owner cũ.
- [Atlassian Support — What is a workspace?](https://support.atlassian.com/bitbucket-cloud/docs/what-is-a-workspace/): Workspace ID, tên hiển thị và ảnh hưởng của đổi Workspace ID.
- [Atlassian Support — What is a repository slug?](https://support.atlassian.com/bitbucket-cloud/kb/what-is-a-repository-slug/): cách slug được tạo từ repository name.
- [Atlassian Support — Consequences of renaming a repository](https://support.atlassian.com/bitbucket-cloud/kb/consequences-and-considerations-of-renaming-a-repository/): ảnh hưởng URL, Git remote, CI và webhook.
- [Atlassian Support — Variables and secrets in Pipelines](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/): biến workspace/repository slug, UUID, full_name và commit.

## Tổng kết

Khi đọc Bitbucket Cloud REST API, hãy phân biệt **tên hiển thị** với **slug trong URL** và **UUID của đối tượng**. Workspace được nhận diện bằng `workspace.slug` hoặc `workspace.uuid`; repository có `full_name` dạng `workspace-slug/repo-slug` và `repository.uuid` riêng. Slug giúp con người tìm và mở repository; **UUID phù hợp hơn cho dữ liệu tích hợp cần bền vững khi đổi tên**. Trước khi dùng định danh để gọi API, phân quyền, xử lý webhook hoặc ghép kết quả Pipelines, hãy xác minh **đúng workspace, đúng repository, đúng credential** và đọc các `links` mà Bitbucket cung cấp.
