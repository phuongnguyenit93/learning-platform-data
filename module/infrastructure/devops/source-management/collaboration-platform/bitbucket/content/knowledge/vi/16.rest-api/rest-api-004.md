# Liệt kê repository, nhánh, tag và commit

## Mục tiêu bài học

Trong chương **REST API** của mô-đun **COLLABORATION_BITBUCKET**, người học đã biết cách phối hợp phát triển mã bằng workspace, repository Git, branch, pull request và code review. Khi một workspace có nhiều repository, việc mở từng trang Bitbucket để kiểm kê mã nguồn, tìm nhánh phát triển, theo dõi release tag hoặc đối chiếu commit thường mất thời gian. **Bitbucket Cloud REST API 2.0** giúp truy vấn các dữ liệu này một cách có cấu trúc và có thể tự động hóa.

Các kết quả đọc qua REST API có thể hỗ trợ báo cáo DevOps, đối chiếu release, xây dựng dashboard, kiểm tra tình trạng repository trước khi cấu hình Pipelines, webhook hoặc runner, và chuẩn bị thông tin cho pull request. Bài này chỉ thực hiện **truy vấn đọc (GET)**; không tạo repository, branch, tag, commit hoặc thay đổi quyền.

Sau khi học, bạn có thể:

1. Xác định URL chính xác để liệt kê **repository trong workspace**, **branch**, **tag** và **commit** của Bitbucket Cloud.
2. Gửi yêu cầu GET qua cURL với token có quyền đọc tối thiểu, không để lộ secret.
3. Đọc dữ liệu JSON như `values`, `full_name`, `is_private`, `mainbranch`, `name`, `target.hash`, `hash`, `date` và `message`.
4. Lọc, sắp xếp, giới hạn trường trả về và xử lý **phân trang bằng liên kết `next`**.
5. Phân biệt danh sách commit toàn repository với lịch sử một nhánh, kết hợp `include`, `exclude` và `path`.
6. Viết một công cụ Python nhỏ dùng thư viện chuẩn để liệt kê dữ liệu nhiều trang một cách an toàn.
7. Chẩn đoán lỗi xác thực, thiếu scope, sai workspace/repo, repository private và lỗi API tạm thời.

> **Phạm vi:** Các endpoint được trình bày theo **Bitbucket Cloud REST API 2.0** tại `https://api.bitbucket.org/2.0`, không phải REST API của Bitbucket Data Center. Workspace `team-platform`, repository `orders-api`, branch `main`, tag `v1.2.0` và các mã hash trong ví dụ đều **giả lập**. Hãy thay bằng thông tin từ workspace sandbox mà bạn được phép truy cập. Giao diện và chính sách token có thể thay đổi; tài liệu Atlassian chính thức ở cuối bài là nguồn tham chiếu.

## 1. Từ Git đến tài nguyên của REST API

### 1.1. Các đối tượng được liệt kê

| Đối tượng | Ý nghĩa trong Git/Bitbucket | Dữ liệu thường cần |
| --- | --- | --- |
| **Workspace** | Không gian tổ chức các project, repository và thành viên | Workspace slug dùng trong URL |
| **Repository** | Kho Git chứa mã, lịch sử và cấu hình cộng tác | `full_name`, `name`, `slug`, `is_private`, `mainbranch`, `project` |
| **Branch** | Tên tham chiếu di chuyển theo commit mới | `name`, `target.hash`, link đến branch |
| **Tag** | Tên tham chiếu thường đánh dấu phiên bản hoặc mốc phát hành | `name`, `target`, thông tin tagger/message nếu có |
| **Commit** | Đối tượng Git ghi lại một trạng thái mã nguồn và quan hệ cha | `hash`, `date`, `message`, `author`, `parents` |

**Branch và tag đều là refs** trong Git, nhưng có mục đích khác nhau. Branch thường di chuyển khi có commit mới; tag thường dùng để đánh dấu một phiên bản. Một tag dạng **lightweight** và một tag **annotated** có thể cung cấp metadata khác nhau. Đừng mặc định mọi tag đều có `tagger`, `date` và `message`.

### 1.2. Sơ đồ truy vấn

~~~mermaid
flowchart LR
    A["Client: cURL / Python / dashboard"] -->|"HTTPS GET + token"| B["Bitbucket Cloud REST API 2.0"]
    B --> C["Workspace / repositories"]
    B --> D["Repository / refs / branches"]
    B --> E["Repository / refs / tags"]
    B --> F["Repository / commits"]
    C --> G["JSON: values, next"]
    D --> G
    E --> G
    F --> G
    G --> H["Báo cáo kiểm kê / release / review"]
~~~

Mỗi danh sách có thể trả về **nhiều trang**. Một response đầu tiên không mặc nhiên chứa toàn bộ repository, branch, tag hay commit.

## 2. Bốn nhóm endpoint cần nhớ

### 2.1. Bảng ánh xạ nhanh

Tất cả đường dẫn dưới đây có tiền tố `https://api.bitbucket.org/2.0`.

| Mục tiêu | HTTP method và đường dẫn |
| --- | --- |
| Liệt kê repository của workspace | `GET /repositories/{workspace}` |
| Lấy chi tiết một repository | `GET /repositories/{workspace}/{repo_slug}` |
| Liệt kê cả branch và tag | `GET /repositories/{workspace}/{repo_slug}/refs` |
| Liệt kê branch | `GET /repositories/{workspace}/{repo_slug}/refs/branches` |
| Liệt kê tag | `GET /repositories/{workspace}/{repo_slug}/refs/tags` |
| Liệt kê commit trong toàn repository | `GET /repositories/{workspace}/{repo_slug}/commits` |
| Liệt kê commit reachable từ một revision/branch | `GET /repositories/{workspace}/{repo_slug}/commits/{revision}` |
| Lấy chi tiết một commit | `GET /repositories/{workspace}/{repo_slug}/commit/{commit}` |

**Chú ý sự khác nhau giữa `commit` và `commits`:** endpoint chi tiết **một** commit dùng `/commit/{commit}` (số ít), còn endpoint **liệt kê** dùng `/commits` (số nhiều). Đây là lỗi đánh máy phổ biến.

### 2.2. Chọn workspace và repo slug đúng

Giả sử trang repository trên trình duyệt có URL:

~~~text
https://bitbucket.org/team-platform/orders-api
~~~

Khi đó:

- Workspace slug: `team-platform`.
- Repository slug: `orders-api`.
- API base: `https://api.bitbucket.org/2.0/repositories/team-platform/orders-api`.
- Branch mặc định cần đọc từ metadata `mainbranch.name`; **không giả định tất cả repo dùng `main`**.

Nếu tên hiển thị của repository có khoảng trắng hoặc chữ hoa, URL/API vẫn dùng **repo slug**, không đoán slug từ tên hiển thị. Tên branch chứa dấu gạch chéo, ví dụ `feature/payment-retry`, phải được mã hóa đúng khi dùng trong một **path segment**. Các ví dụ ban đầu dùng `main` để đơn giản hóa.

## 3. Xác thực và quyền đọc tối thiểu

### 3.1. Token dùng cho bài thực hành

Với các API đọc repository, branch, tag và commit, tài liệu Bitbucket Cloud công bố:

| Cách tích hợp | Quyền/scope đọc tham khảo |
| --- | --- |
| **Atlassian API token có scopes** | `read:repository:bitbucket` |
| **OAuth 2.0 / Connect app** | `repository` |
| **Repository/project/workspace access token** | Quyền đọc repository tương ứng theo loại token và tài nguyên được cấp |

Token chỉ mang scope đọc vẫn không thể xem một **private repository mà danh tính/token không có quyền truy cập**. **Scope là điều kiện cần**, còn quyền trên tài nguyên là điều kiện độc lập.

Với nhiều repository cần kiểm kê, nên dùng danh tính/tích hợp được quản trị, cấp đúng các repository cần truy vấn. Không tăng scope lên Write/Admin chỉ để giải quyết lỗi GET.

**Lưu ý hiện hành:** Bitbucket Cloud đã ngừng hỗ trợ app passwords cũ từ **09/06/2026**; dùng API token có scope hoặc cơ chế xác thực hiện hành được Atlassian hỗ trợ. Không dùng mật khẩu đăng nhập Atlassian để thay cho API token.

### 3.2. Hai kiểu xác thực API token

Theo hướng dẫn của Atlassian, API token cho Bitbucket Cloud REST API hỗ trợ:

- **Bearer:** HTTP header `Authorization: Bearer TOKEN`. Không cần gửi email Atlassian kèm token.
- **Basic:** email tài khoản Atlassian và API token, ví dụ cURL `--user EMAIL:TOKEN`. Đây là **email Atlassian account**, không phải Bitbucket username dùng trong Git URL.

Ví dụ HTTP request dạng Bearer:

~~~http
GET /2.0/repositories/team-platform HTTP/1.1
Host: api.bitbucket.org
Authorization: Bearer <SCOPED_API_TOKEN>
Accept: application/json
~~~

Token trong ví dụ chỉ là placeholder. Không dùng token thực trong tài liệu, ảnh chụp, commit, issue, URL hoặc log.

### 3.3. Cấu hình token cho cURL trong Bash

Với máy Linux/macOS/Git Bash, có thể nhập token bằng lời nhắc không hiển thị ký tự:

~~~bash
# Nhập token bằng prompt; không gõ token ngay trong câu lệnh.
read -r -s -p "Bitbucket scoped API token: " BB_TOKEN
printf '\n'
export BB_TOKEN

# Kiểm tra biến đã có dữ liệu mà không in token:
test -n "$BB_TOKEN" && printf 'Token available\n'
~~~

Các ví dụ bên dưới dùng header `Authorization: Bearer $BB_TOKEN`. Kết thúc phiên làm việc, chạy:

~~~bash
unset BB_TOKEN
~~~

Nếu dùng PowerShell trên Windows, có thể nhập token theo cơ chế bí mật của PowerShell hoặc secret store của tổ chức và sử dụng `curl.exe` thay vì alias `curl` trong Windows PowerShell 5.1. Không dán token trực tiếp vào file script dùng chung.

## 4. Liệt kê repository của một workspace

### 4.1. Yêu cầu GET cơ bản

~~~bash
curl --fail --silent --show-error \
  --header "Authorization: Bearer $BB_TOKEN" \
  --header "Accept: application/json" \
  "https://api.bitbucket.org/2.0/repositories/team-platform"
~~~

Endpoint chỉ trả repository **thuộc workspace đã nêu**, dựa trên tài nguyên mà danh tính có thể truy cập. Không nên xem kết quả của một token có quyền hạn chế là danh mục tuyệt đối của toàn tổ chức.

Ví dụ **JSON minh họa** (đã rút gọn, không phải phản hồi live):

~~~json
{
  "pagelen": 2,
  "values": [
    {
      "type": "repository",
      "name": "Orders API",
      "full_name": "team-platform/orders-api",
      "is_private": true,
      "mainbranch": {"name": "main"},
      "project": {"key": "BACKEND"},
      "links": {"html": {"href": "https://bitbucket.org/team-platform/orders-api"}}
    },
    {
      "type": "repository",
      "name": "Developer Docs",
      "full_name": "team-platform/developer-docs",
      "is_private": true,
      "mainbranch": {"name": "main"}
    }
  ],
  "next": "https://api.bitbucket.org/2.0/repositories/team-platform?page=2"
}
~~~

Ý nghĩa:

- `values`: danh sách repository trên **trang hiện tại**.
- `full_name`: định danh `workspace/repo_slug`.
- `name`: tên hiển thị.
- `is_private`: trạng thái riêng tư của repository.
- `mainbranch.name`: tên branch mặc định khi repo có nhánh.
- `project.key`: project chứa repo khi metadata này được trả về.
- `links.html.href`: đường dẫn mở repository trên Bitbucket.
- `next`: trang kế tiếp nếu còn kết quả.

Một số trường có thể vắng mặt hoặc null, ví dụ repository mới chưa có branch mặc định. Khi viết code, nên xử lý trường thiếu thay vì truy cập sâu mà không kiểm tra.

### 4.2. Lọc repository theo vai trò

Tham số `role` được tài liệu hỗ trợ. Ví dụ chỉ liệt kê repository mà token/danh tính đang sử dụng có quyền **Write trở lên**:

~~~bash
curl --fail --silent --show-error \
  --header "Authorization: Bearer $BB_TOKEN" \
  "https://api.bitbucket.org/2.0/repositories/team-platform?role=contributor"
~~~

`role=contributor` theo tài liệu lọc repository có quyền ghi, bao gồm cả quyền Admin do Admin hàm ý Write. Nó **không có nghĩa** mọi người được liệt kê đều là contributor; đây là bộ lọc theo quyền của **danh tính gọi API**.

### 4.3. Lọc và sắp xếp repository

Các collection endpoint cho phép `q` và `sort` khi được hỗ trợ. Ví dụ lấy repository private:

~~~bash
curl --fail --silent --show-error --get \
  --header "Authorization: Bearer $BB_TOKEN" \
  --data-urlencode 'q=is_private=true' \
  --data-urlencode 'sort=-updated_on' \
  "https://api.bitbucket.org/2.0/repositories/team-platform"
~~~

- `q=is_private=true`: chỉ chọn repository private nếu trường và cú pháp được endpoint hỗ trợ.
- `sort=-updated_on`: sắp xếp cập nhật gần đây trước theo `updated_on`.
- `--data-urlencode`: cURL tự mã hóa ký tự truy vấn, tránh tự ghép dấu cách/dấu nháy.

Có thể kết hợp phân trang, ví dụ thêm `--data-urlencode 'pagelen=50'`. Cần đọc `next` để lấy đủ các trang, ngay cả khi trang đầu có vẻ đầy đủ.

## 5. Liệt kê branch

### 5.1. Endpoint dành riêng cho branch

~~~bash
curl --fail --silent --show-error \
  --header "Authorization: Bearer $BB_TOKEN" \
  --header "Accept: application/json" \
  "https://api.bitbucket.org/2.0/repositories/team-platform/orders-api/refs/branches"
~~~

Endpoint `/refs/branches` trả các branch theo tài liệu Bitbucket Cloud. Có thể truy vấn `/refs` nếu cần danh sách tổng hợp gồm cả branch lẫn tag; khi đó trường `type` giúp phân biệt.

JSON minh họa:

~~~json
{
  "pagelen": 2,
  "values": [
    {
      "type": "branch",
      "name": "main",
      "target": {"hash": "a1b2c3d4e5f6"},
      "links": {"html": {"href": "https://bitbucket.org/team-platform/orders-api/branch/main"}}
    },
    {
      "type": "branch",
      "name": "feature/payment-retry",
      "target": {"hash": "b7c8d9e0f1a2"}
    }
  ],
  "next": "https://api.bitbucket.org/2.0/repositories/team-platform/orders-api/refs/branches?page=2"
}
~~~

- `name`: tên branch Git.
- `target.hash`: hash commit mà branch đang trỏ tới tại thời điểm gọi API.
- `links.html.href`: link giao diện nếu response cung cấp.

**Hash target là một ảnh chụp tại thời điểm truy vấn.** Branch có thể được cập nhật ngay sau khi API trả dữ liệu. Đối với báo cáo release nghiêm ngặt, nên lưu cả thời gian truy vấn và hash để đối chiếu, thay vì chỉ giữ tên branch.

### 5.2. Tìm branch theo tên

Theo ví dụ trong tài liệu, API `/refs/branches` hỗ trợ lọc bằng `q`:

~~~bash
curl --fail --silent --show-error --get \
  --header "Authorization: Bearer $BB_TOKEN" \
  --data-urlencode 'q=name ~ "release/"' \
  --data-urlencode 'sort=name' \
  "https://api.bitbucket.org/2.0/repositories/team-platform/orders-api/refs/branches"
~~~

Toán tử `~` kiểm tra chứa chuỗi, hữu ích để tìm branch như `release/1.2`. `sort=name` dùng sắp xếp tự nhiên cho tên ref, phù hợp hơn sắp xếp thuần chữ khi có số như `release/2` và `release/10`.

### 5.3. Không nhầm branch hiện tại với mặc định

- `mainbranch.name` lấy từ metadata repository, chỉ ra branch mặc định.
- `/refs/branches` trả nhiều branch.
- `target.hash` cho biết commit tại đầu một branch.
- `/commits/main` liệt kê **lịch sử commit reachable** từ `main`, khác với chỉ lấy hash đầu branch.

Các API đọc này không tạo branch hoặc merge PR. Nếu cần kiểm soát ai được push/merge, phải cấu hình **Branch restrictions** và **Merge checks** trong Bitbucket riêng; endpoint liệt kê branch không phản ánh đầy đủ chính sách ghi.

## 6. Liệt kê tag

### 6.1. Endpoint tags

~~~bash
curl --fail --silent --show-error \
  --header "Authorization: Bearer $BB_TOKEN" \
  "https://api.bitbucket.org/2.0/repositories/team-platform/orders-api/refs/tags"
~~~

JSON minh họa:

~~~json
{
  "values": [
    {
      "type": "tag",
      "name": "v1.2.0",
      "target": {"hash": "c1d2e3f4a5b6"},
      "message": "Release 1.2.0",
      "date": "2026-12-10T08:00:00+00:00"
    },
    {
      "type": "tag",
      "name": "v1.1.0",
      "target": {"hash": "d7e8f9a0b1c2"}
    }
  ]
}
~~~

Các trường `message`, `tagger` hoặc `date` có thể có/không tùy loại tag và dữ liệu trả về. `target` có thể đại diện đối tượng Git liên quan; với annotated tag, cần hiểu quá trình trỏ qua đối tượng tag trước khi suy ra commit cuối cùng.

### 6.2. Lọc tag phát hành

~~~bash
curl --fail --silent --show-error --get \
  --header "Authorization: Bearer $BB_TOKEN" \
  --data-urlencode 'q=name ~ "v1."' \
  --data-urlencode 'sort=name' \
  "https://api.bitbucket.org/2.0/repositories/team-platform/orders-api/refs/tags"
~~~

Lưu ý: `sort=name` hỗ trợ sắp xếp tự nhiên theo tên; đây **không phải** bộ so sánh SemVer đầy đủ. Nếu nhóm có tag `v1.2.0-rc.1`, `v1.2.0`, `v1.10.0` và tag không theo SemVer, hãy dùng thư viện SemVer khi cần xác định bản phát hành mới nhất theo quy tắc phiên bản.

### 6.3. Tag là mốc release, không phải lịch sử độc lập

Một release tag thường trỏ đến một commit trong đồ thị Git; tag không tự nói được:

- Pipeline triển khai đã thành công hay chưa.
- Artifact nào đã xuất bản.
- Môi trường production đang chạy phiên bản nào.
- PR review đã đạt các merge checks nào.

Muốn có báo cáo phát hành đáng tin cậy, cần đối chiếu thêm Pipelines, deployments, artifact và quy trình release. Không suy ra trạng thái triển khai chỉ từ việc một tag tồn tại.

## 7. Liệt kê commit

### 7.1. Tất cả commit reachable trong repository

~~~bash
curl --fail --silent --show-error \
  --header "Authorization: Bearer $BB_TOKEN" \
  "https://api.bitbucket.org/2.0/repositories/team-platform/orders-api/commits"
~~~

Theo tài liệu, endpoint này trả lịch sử commit từ các refs (tương tự `git log --all`), theo quan hệ Git và thường đưa commit mới trước. **Không xem đây là danh sách commit chỉ của branch mặc định.**

Ví dụ response rút gọn:

~~~json
{
  "values": [
    {
      "hash": "a1b2c3d4e5f6",
      "date": "2026-12-12T09:30:00+00:00",
      "message": "fix: handle retry backoff\n",
      "author": {"raw": "Mai <mai@example.invalid>"},
      "parents": [{"hash": "0f1e2d3c4b5a"}]
    }
  ],
  "next": "https://api.bitbucket.org/2.0/repositories/team-platform/orders-api/commits?pagelen=20&next=opaque"
}
~~~

`next` ở đây chỉ là ví dụ minh họa: URL thật của Bitbucket có thể chứa cursor/hash khác. **Không tự tạo URL trang tiếp theo** từ ví dụ hoặc tăng `page` thủ công.

### 7.2. Lịch sử riêng một branch hoặc revision

Để lấy commit reachable từ `main`:

~~~bash
curl --fail --silent --show-error \
  --header "Authorization: Bearer $BB_TOKEN" \
  "https://api.bitbucket.org/2.0/repositories/team-platform/orders-api/commits/main"
~~~

Đối với repository dùng `master` hoặc `develop` làm nhánh mặc định, thay `main` bằng tên thực tế. Có thể dùng tag hoặc commit hash làm `revision` phù hợp.

**Lưu ý:** Nếu branch có dấu `/` trong tên, hãy mã hóa tên khi dùng trong đường dẫn API. Ví dụ `feature/payment-retry` cần được encode như một revision path parameter; trong Python dùng `urllib.parse.quote(name, safe="")`.

### 7.3. So sánh commit reachable bằng include/exclude

Tài liệu hỗ trợ các tham số có thể lặp lại:

~~~text
GET /2.0/repositories/team-platform/orders-api/commits?include=feature%2Fpayment-retry&exclude=main
~~~

Ý nghĩa: liệt kê các commit reachable từ branch `feature/payment-retry` **nhưng chưa reachable** từ `main`, tương tự cách so sánh tham chiếu bằng Git. Đây có thể là thông tin hỗ trợ xem những commit mà PR sắp đưa vào nhánh đích.

Có thể truyền nhiều tham số:

~~~bash
curl --fail --silent --show-error --get \
  --header "Authorization: Bearer $BB_TOKEN" \
  --data-urlencode "include=feature/payment-retry" \
  --data-urlencode "include=feature/refactor" \
  --data-urlencode "exclude=main" \
  "https://api.bitbucket.org/2.0/repositories/team-platform/orders-api/commits"
~~~

`include` và `exclude` liên quan đến **reachability trên đồ thị Git**, không phải lọc tên commit message. Nếu nhiều tên ref vượt giới hạn độ dài URL, Bitbucket có **POST /commits** với body dạng form để gửi include/exclude dài; endpoint POST này **vẫn chỉ liệt kê**, không tạo commit mới.

### 7.4. Lọc lịch sử theo tệp hoặc thư mục

Muốn xem commit có ảnh hưởng đến một tệp:

~~~bash
curl --fail --silent --show-error --get \
  --header "Authorization: Bearer $BB_TOKEN" \
  --data-urlencode "path=README.md" \
  "https://api.bitbucket.org/2.0/repositories/team-platform/orders-api/commits/main"
~~~

Muốn xem lịch sử trong một thư mục:

~~~bash
curl --fail --silent --show-error --get \
  --header "Authorization: Bearer $BB_TOKEN" \
  --data-urlencode "path=src/orders/" \
  "https://api.bitbucket.org/2.0/repositories/team-platform/orders-api/commits/main"
~~~

Với `path`, kết quả có thể bỏ qua các commit cha không thay đổi tệp/thư mục đó; **danh sách không còn là toàn bộ đồ thị commit**. Vì vậy không dùng output đã lọc `path` để tái dựng nguyên vẹn parent/child DAG.

### 7.5. Lấy chi tiết một commit

Để tra cứu một hash cụ thể:

~~~bash
curl --fail --silent --show-error \
  --header "Authorization: Bearer $BB_TOKEN" \
  "https://api.bitbucket.org/2.0/repositories/team-platform/orders-api/commit/a1b2c3d4e5f6"
~~~

Lưu ý endpoint dùng `/commit/` **số ít**. Với báo cáo cần đối chiếu chính xác mã nguồn, nên lưu full hash thật mà API trả về thay vì một hash rút gọn giả lập.

## 8. Phân trang và dữ liệu JSON

### 8.1. Cấu trúc kết quả dạng collection

Các endpoint liệt kê thường trả object dạng:

~~~json
{
  "pagelen": 20,
  "size": 135,
  "page": 1,
  "values": [
    {"name": "example-item-1"},
    {"name": "example-item-2"}
  ],
  "next": "https://api.bitbucket.org/2.0/repositories/example?page=2"
}
~~~

- `values`: dữ liệu của trang hiện tại.
- `pagelen`: số lượng mục trên trang hiện tại hoặc kích thước trang.
- `next`: liên kết tuyệt đối đến trang tiếp theo, **có thể không có ở trang cuối**.
- `size`, `page` và `previous`: các trường tùy chọn, không phải response nào cũng có.

**Quy tắc quan trọng nhất:** Luôn đi theo **giá trị `next` do server trả về**, coi đó là opaque URL; không tự tính `page+1` hoặc dựng cursor, đặc biệt đối với endpoint commits dùng phân trang kiểu iterator.

### 8.2. Giới hạn số mục một trang

Có thể yêu cầu `pagelen` nếu endpoint hỗ trợ:

~~~bash
curl --fail --silent --show-error --get \
  --header "Authorization: Bearer $BB_TOKEN" \
  --data-urlencode "pagelen=50" \
  "https://api.bitbucket.org/2.0/repositories/team-platform"
~~~

Một request `pagelen=50` không có nghĩa tất cả kết quả đều nằm trong một response. API có giới hạn kích thước trang và có thể áp dụng quy định riêng theo endpoint. Không viết script chỉ xử lý `values` của response đầu tiên nếu cần thống kê toàn bộ workspace.

### 8.3. Giảm payload bằng fields

Bitbucket Cloud REST API hỗ trợ **partial responses** qua query parameter `fields`. Ví dụ chỉ lấy tên repository và dấu hiệu riêng tư, đồng thời giữ `next` để phân trang:

~~~bash
curl --fail --silent --show-error --get \
  --header "Authorization: Bearer $BB_TOKEN" \
  --data-urlencode "fields=next,values.full_name,values.is_private" \
  "https://api.bitbucket.org/2.0/repositories/team-platform"
~~~

Nếu bạn lược bỏ `next` khỏi partial response, logic phân trang có thể ngừng sau trang đầu. Với dashboard, nên chọn các trường thật cần dùng và **giữ đủ metadata để đọc hết các trang**.

## 9. Ví dụ Python liệt kê nhiều trang

Dưới đây là ví dụ sử dụng **Python 3 và thư viện chuẩn**, không cần cài thêm package. Chương trình yêu cầu token tại prompt không hiển thị, lấy dữ liệu đọc từ Bitbucket, kiểm tra host `api.bitbucket.org` trước khi dùng `next` và in một bảng gọn trên terminal.

Chương trình hỗ trợ bốn lựa chọn: `repos`, `branches`, `tags` và `commits`. Hãy nhập workspace slug và repo slug của sandbox.

~~~python
import getpass
import json
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlsplit
from urllib.request import Request, urlopen

BASE = "https://api.bitbucket.org/2.0"
workspace = input("Workspace slug: ").strip()
mode = input("Mode (repos/branches/tags/commits): ").strip().lower()

if not workspace or mode not in {"repos", "branches", "tags", "commits"}:
    raise SystemExit("Workspace or mode is invalid")

repo = ""
if mode != "repos":
    repo = input("Repository slug: ").strip()
    if not repo:
        raise SystemExit("Repository slug is required")

token = getpass.getpass("Scoped API token (read repository): ")
if not token:
    raise SystemExit("Token is required")

base_url = BASE + "/repositories/" + quote(workspace, safe="")
if repo:
    base_url += "/" + quote(repo, safe="")

suffix = {
    "repos": "",
    "branches": "/refs/branches",
    "tags": "/refs/tags",
    "commits": "/commits",
}[mode]

next_url = base_url + suffix + "?pagelen=50"
count = 0

while next_url:
    parsed = urlsplit(next_url)
    if parsed.scheme != "https" or parsed.netloc != "api.bitbucket.org":
        raise SystemExit("Unexpected pagination host; request stopped")

    request = Request(
        next_url,
        headers={
            "Authorization": "Bearer " + token,
            "Accept": "application/json",
        },
        method="GET",
    )

    try:
        with urlopen(request, timeout=20) as response:
            payload = json.load(response)
    except HTTPError as exc:
        raise SystemExit("Bitbucket HTTP status: " + str(exc.code))
    except URLError as exc:
        raise SystemExit("Network error: " + str(exc.reason))

    for item in payload.get("values", []):
        if mode == "repos":
            label = item.get("full_name", "<unknown>")
            detail = "private=" + str(item.get("is_private"))
        elif mode in {"branches", "tags"}:
            label = item.get("name", "<unknown>")
            target = item.get("target") or {}
            detail = str(target.get("hash", "<no hash>"))
        else:
            label = str(item.get("hash", "<unknown>"))
            detail = str(item.get("message", "")).splitlines()[0:1]
            detail = detail[0] if detail else ""

        print(label, "|", detail)
        count += 1

    next_url = payload.get("next")

print("Total items returned:", count)
~~~

**Ví dụ này chỉ đọc**, không ghi dữ liệu về Bitbucket. Nếu danh sách lớn, tổng thời gian phụ thuộc số trang và hạn mức API; có thể dừng chạy sau một vài trang trong bài tập. Khi dùng trong production, cần bổ sung xử lý HTTP 429, retry/backoff có giới hạn, logging đã loại secret và lưu checkpoint. Không in `Authorization` header.

**Vấn đề tên branch có dấu slash:** Script trên chỉ liệt kê. Nếu bổ sung mode lấy commit của một branch cụ thể, phải dùng `quote(branch_name, safe="")` khi đặt tên branch trong path segment.

## 10. Các lỗi thường gặp và cách xử lý

| Mã lỗi / hiện tượng | Khả năng thường gặp | Cách kiểm tra |
| --- | --- | --- |
| **401 Unauthorized** | Token sai/hết hạn, nhầm loại token, thiếu Authorization header | Tạo/đổi token hợp lệ; kiểm tra Bearer hoặc email + token với Basic |
| **403 Forbidden** | Thiếu scope hoặc quyền truy cập repository, bị policy chặn | Kiểm tra `read:repository:bitbucket` và quyền Read thực tế |
| **404 Not Found** | Sai workspace/repo_slug/revision, hoặc tài nguyên private không hiển thị cho danh tính | So URL trong Bitbucket, kiểm tra tên branch và quyền |
| **429 Too Many Requests** | Chạm rate limit | Tôn trọng `Retry-After` nếu có, dùng retry/backoff có giới hạn |
| **5xx** | Lỗi tạm thời phía dịch vụ | Retry số lần giới hạn và xem trạng thái dịch vụ |
| **200 nhưng `values` rỗng** | Không có mục phù hợp, bộ lọc quá hẹp hoặc quyền hạn chế | Bỏ `q`/`role` để kiểm tra và so quyền người gọi |
| Chỉ thấy một phần danh sách | Chưa đi theo `next` | Xử lý hết các trang |
| Lọc branch không thấy kết quả | `q` chưa encode đúng, branch thực tế có tên khác | Dùng cURL `--data-urlencode` và xem danh sách không filter |
| Commit không thấy trong `/commits/main` | Commit chỉ nằm trên branch khác | Kiểm tra `/commits` hoặc `/commits/TEN_BRANCH` |
| Không tìm được trường `mainbranch.name` | Repo chưa khởi tạo hoặc partial response đã lược trường | Kiểm tra JSON thật và xử lý null/thiếu |
| Tag thiếu `tagger`/`message` | Dạng lightweight tag hoặc dữ liệu không có | Xử lý optional fields |
| Dùng URL `/commit/...` để liệt kê | Nhầm endpoint số ít/số nhiều | `/commits` để liệt kê; `/commit/{hash}` để lấy một |
| Chạy `curl` trên Windows PowerShell 5.1 khác kỳ vọng | `curl` có thể là alias của Invoke-WebRequest | Dùng `curl.exe` hoặc lệnh PowerShell phù hợp |

Không dùng lệnh DELETE, POST tạo tài nguyên hoặc ghi lại token chỉ để thử xem lỗi đã hết chưa. Đối với request GET, có thể kiểm tra response headers và HTTP status mà không in secret, ví dụ:

~~~bash
curl --silent --show-error --output /dev/null \
  --write-out 'HTTP %{http_code}\n' \
  --header "Authorization: Bearer $BB_TOKEN" \
  "https://api.bitbucket.org/2.0/repositories/team-platform/orders-api"
~~~

Dòng trên dành cho Bash/Linux/macOS. Windows PowerShell dùng `curl.exe` và cách xử lý đầu ra phù hợp; không cần gõ token thực trực tiếp trong command line.

## 11. Bài thực hành: kiểm kê một repository sandbox

### 11.1. Yêu cầu chuẩn bị

- Tài khoản Atlassian hoặc access token có quyền **Read** với workspace/repository sandbox.
- Token có scope đọc phù hợp; không sử dụng token sản xuất nếu không cần.
- cURL và công cụ đọc JSON (tùy chọn `jq`).
- Một repository chứa ít nhất hai branch, một tag và vài commit để quan sát.

### 11.2. Phần A — Liệt kê repository

1. Gọi `GET /repositories/{workspace}`.
2. Ghi lại `full_name`, `is_private` và `mainbranch.name` của repository cần học.
3. Dùng `role=contributor` và giải thích vì sao số kết quả có thể giảm.
4. Thử `pagelen` nhỏ và quan sát `next`; đi theo các trang cho đến khi hết.

### 11.3. Phần B — Liệt kê branch/tag

1. Gọi `GET /refs/branches` của repo đã chọn.
2. Ghi lại tên và `target.hash` của hai branch.
3. Dùng `q=name ~ "feature/"` hoặc một tiền tố có thật trong repo.
4. Gọi `GET /refs/tags` và ghi lại hai tag nếu tồn tại.
5. So sánh `target` giữa branch và tag; giải thích vì sao tag không phản ánh trạng thái deploy.

### 11.4. Phần C — Lấy commit

1. Gọi `GET /commits`, ghi lại ba hash đầu.
2. Gọi `GET /commits/{default_branch}` để quan sát lịch sử riêng nhánh mặc định.
3. Thử `include=TEN_FEATURE_BRANCH&exclude=TEN_DEFAULT_BRANCH` khi có nhánh feature phù hợp.
4. Gọi `GET /commits/{default_branch}?path=README.md` nếu tệp đó tồn tại.
5. Mở `GET /commit/{hash}` cho một hash và đối chiếu metadata với trang Commits trên Bitbucket.

### 11.5. Phần D — Chạy script và đánh giá an toàn

1. Nhập token qua prompt ẩn của script Python tại mục 9.
2. Chạy lần lượt modes `repos`, `branches`, `tags`, `commits`.
3. Xác minh script có đọc toàn bộ `next` và in đúng số mục đã truy xuất.
4. Kiểm tra không có token trong stdout, log, file Markdown hoặc Git history.
5. Xóa token khỏi môi trường shell khi kết thúc.

### 11.6. Bảng nghiệm thu

| Tiêu chí | Kết quả mong đợi |
| --- | --- |
| HTTP status | GET tài nguyên hợp lệ trả 200 |
| Workspace | Đúng slug, không nhầm với tên hiển thị |
| Repository | Đọc được `full_name`, `is_private` và branch mặc định nếu có |
| Branch | Đọc được `name` và `target.hash` |
| Tag | Đọc được tên; xử lý metadata optional |
| Commit | Đọc được hash, date, message, parents |
| Phân trang | Đi theo `next` cho đến hết |
| Bộ lọc | Tìm repo/branch/tag phù hợp và phân biệt include/exclude |
| Token | Chỉ có scope đọc, không bị đưa vào URL/log |
| An toàn | Không tạo, sửa hoặc xóa tài nguyên Bitbucket |

## 12. Câu hỏi tự kiểm tra

1. Tại sao endpoint `/repositories/{workspace}` không thể mặc nhiên đại diện cho mọi repository trong toàn tổ chức?
2. Khác nhau giữa `/refs`, `/refs/branches` và `/refs/tags` là gì?
3. Trường `target.hash` của branch nói lên điều gì, và tại sao giá trị có thể thay đổi?
4. Vì sao cần đọc `mainbranch.name` trước khi gọi `/commits/{revision}`?
5. `/commits` khác `/commits/main` như thế nào?
6. `include=feature&exclude=main` biểu thị điều gì trên đồ thị Git?
7. Tại sao bộ lọc `path` có thể làm kết quả không còn là toàn bộ DAG?
8. Vì sao phải theo `next` thay vì tự tăng tham số `page`?
9. Khi dùng `fields`, cần giữ trường nào để tiếp tục phân trang?
10. API token có `read:repository:bitbucket` nhưng không thấy repo private: còn phải kiểm tra điều gì?
11. Vì sao tag `v1.2.0` chưa đủ để chứng minh production đã triển khai release 1.2.0?
12. Trong Bitbucket Cloud REST API, vì sao `/commit/{hash}` và `/commits` không thể dùng thay thế nhau?

## 13. Checklist trước khi đưa vào automation nhóm

- [ ] Tôi đang dùng **Bitbucket Cloud API 2.0**, đúng workspace và repo slug.
- [ ] Token có scope **Read** tối thiểu và danh tính có quyền đọc tài nguyên đích.
- [ ] Tôi không viết token vào file, log, URL, commit hoặc ảnh chụp.
- [ ] Tôi dùng `GET` cho mục tiêu liệt kê; không gọi nhầm endpoint ghi.
- [ ] Tôi xử lý JSON với `values` và `next`, không giả định `page`/`size` luôn có.
- [ ] Tôi mã hóa tham số `q`, `sort` và revision có ký tự đặc biệt.
- [ ] Tôi đọc `mainbranch.name` thay vì mặc định mọi repo dùng `main`.
- [ ] Tôi phân biệt branch, tag và commit, cùng các trường optional trong kết quả.
- [ ] Tôi hiểu `include`, `exclude` và `path` là bộ lọc lịch sử Git.
- [ ] Tôi xử lý status 401/403/404/429/5xx hợp lý và không mở rộng quyền không cần thiết.
- [ ] Tôi đã đối chiếu kết quả với sandbox trong Bitbucket UI.
- [ ] Tôi biết dữ liệu refs là ảnh chụp tại thời điểm truy vấn; báo cáo release cần thêm bằng chứng từ Pipelines, PR và deployment.

## Tài liệu tham khảo chính thức

- [Atlassian Developer — Bitbucket Cloud REST API: Repositories](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-repositories/): `GET /repositories/{workspace}`, role, q, sort, metadata repository.
- [Atlassian Developer — Bitbucket Cloud REST API: Refs](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-refs/): liệt kê branches/tags, `q` và `sort`.
- [Atlassian Developer — Bitbucket Cloud REST API: Commits](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-commits/): `/commits`, `/commits/{revision}`, include/exclude/path và `/commit/{commit}`.
- [Atlassian Developer — Bitbucket Cloud REST API Reference](https://developer.atlassian.com/cloud/bitbucket/rest/intro/): authentication, filtering, sorting, pagination và partial responses.
- [Atlassian Support — Using API tokens](https://support.atlassian.com/bitbucket-cloud/docs/using-api-tokens/): Basic/Bearer và cách gửi token cho API Bitbucket Cloud.
- [Atlassian Support — API tokens](https://support.atlassian.com/bitbucket-cloud/docs/api-tokens/): scope, giới hạn và quản lý vòng đời API token.
- [Atlassian Support — API token permissions](https://support.atlassian.com/bitbucket-cloud/docs/api-token-permissions/): phạm vi quyền `read:repository:bitbucket` và các quyền khác.

> **Ghi nhớ:** Trong Bitbucket Cloud, dùng `/repositories/{workspace}` để kiểm kê repository, `/refs/branches` để đọc branch, `/refs/tags` để đọc tag, và `/commits` hoặc `/commits/{revision}` để xem lịch sử. Luôn cấp quyền đọc tối thiểu, xử lý đủ các trang bằng `next` và đối chiếu dữ liệu Git với quy trình review, pipeline và phát hành của nhóm.
