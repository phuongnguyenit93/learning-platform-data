# Lọc, sắp xếp và giới hạn trường phản hồi khi endpoint hỗ trợ

> **Mô-đun:** `COLLABORATION_BITBUCKET` — học cộng tác phát triển trên Bitbucket qua workspace, Git repository, phân quyền, branch, pull request và code review; sử dụng merge checks, Bitbucket Pipelines, webhook, runner và bảo mật để quản lý mã nguồn và phát hành theo nhóm.  
> **Chương:** REST API  
> **Phạm vi:** **Bitbucket Cloud REST API 2.0**. Không áp dụng nguyên xi cho Bitbucket Data Center. Ví dụ sử dụng workspace `acme-engineering` và repository `checkout-api-training` **giả định**. Tùy endpoint, không phải mọi tham số đều được hỗ trợ.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **lọc đối tượng** bằng `q`, **sắp xếp** bằng `sort` và **chọn trường JSON** bằng `fields`.
2. Viết truy vấn Bitbucket Query Language (BBQL) với `=`, `!=`, `~`, `!~`, so sánh, `IN`, `NOT IN` và điều kiện logic.
3. Sắp xếp tăng/giảm theo một trường và biết giới hạn không hỗ trợ sort nhiều trường trong một truy vấn.
4. Sử dụng ba chế độ `fields`: loại trường, bổ sung trường và chỉ lấy những trường liệt kê.
5. Phân biệt tên thuộc tính của object trong `q` với đường dẫn thuộc tính response dạng `values[]` trong `fields`.
6. Kết hợp `q`, `sort`, `fields`, `pagelen` và đọc hết các trang qua `next`.
7. Hiểu mặc định chỉ lấy PR OPEN và cách lặp tham số `state` khi cần các trạng thái khác.
8. Tránh lỗi URL encoding, dấu `+`, dữ liệu thiếu và query trên endpoint không hỗ trợ.
9. Xây dựng truy vấn có xác thực an toàn, xử lý lỗi HTTP và báo cáo cộng tác Git có thể kiểm chứng.

## 1. Tại sao phải lọc, sắp xếp và thu gọn phản hồi?

Giả sử repository có 3.000 pull requests (PR). Một dashboard của nhóm chỉ cần PR **OPEN** nhắm vào `main`, tiêu đề chứa “timeout”, sắp theo cập nhật gần đây, hiển thị ID, title, state và hai tên branch. Tải tất cả dữ liệu về máy rồi tự xử lý dễ dẫn đến:

- Truyền JSON có nhiều trường và link không dùng tới.
- Tốn thời gian parse, lưu bộ nhớ và tăng số requests.
- Chỉ đọc trang đầu rồi nhầm đó là toàn bộ kết quả.
- Bỏ qua giới hạn quyền riêng tư hoặc vô tình in metadata không cần thiết.
- Sai thứ tự hoặc sai thống kê nếu dữ liệu thay đổi khi đang quét.

Ba tham số trọng tâm:

| Tham số | Mục đích | Ví dụ |
| --- | --- | --- |
| `q` | **Lọc những đối tượng phù hợp** | `q=state = "OPEN"` |
| `sort` | **Sắp xếp các đối tượng** | `sort=-updated_on` |
| `fields` | **Chọn/bỏ trường trong JSON phản hồi** | `fields=values.id,values.title,next` |
| `pagelen` | Đề xuất số phần tử mỗi trang trong giới hạn API | `pagelen=20` |

```mermaid
flowchart LR
  A["Dữ liệu repository"] --> B["q: lọc các object"]
  B --> C["sort: chọn thứ tự"]
  C --> D["Pagination: chia trang"]
  D --> E["fields: JSON gọn"]
  E --> F["Bot / dashboard / script"]
  F --> G["Lấy next nếu còn trang"]
  G --> D
```

Sơ đồ chỉ mô tả các bước logic ở phía sử dụng, không cam kết thứ tự tính toán nội bộ của Bitbucket.

**Lưu ý:** `q` không quyết định field nào xuất hiện; `fields` không lọc bớt PR; `sort` không làm giảm số lượng PR khớp điều kiện. Mọi thao tác đều cần được **endpoint cụ thể hỗ trợ**.

## 2. Chọn đúng REST endpoint và quyền

Base URL Bitbucket Cloud:

```text
https://api.bitbucket.org/2.0
```

Các endpoint cộng tác thường gặp:

| Nhu cầu | Endpoint GET | Ghi chú |
| --- | --- | --- |
| Danh sách pull requests | `/repositories/{workspace}/{repo_slug}/pullrequests` | Lọc/sort; có tham số `state` riêng |
| Danh sách nhánh | `/repositories/{workspace}/{repo_slug}/refs/branches` | `q`, `sort` |
| Danh sách tags | `/repositories/{workspace}/{repo_slug}/refs/tags` | `q`, `sort` |
| Danh sách branches và tags | `/repositories/{workspace}/{repo_slug}/refs` | Collection, có phân trang |
| Repositories một workspace | `/repositories/{workspace}` | Xem query parameters trong API reference |
| Danh sách file trong source directory | `/repositories/{workspace}/{repo_slug}/src/{commit}/{path}` | Có filtering/sorting khi trả danh sách; không áp dụng như list cho raw file |
| Một PR cụ thể | `/repositories/{workspace}/{repo_slug}/pullrequests/{pull_request_id}` | Một object; `q` và `sort` không có tập phần tử để xử lý |

Trước khi tạo query phải xem phần **Query parameters** của endpoint. Có endpoint nhận bộ lọc riêng hoặc cú pháp khác; đừng giả định vì API cùng dùng `/2.0` mà đều có `q`, `sort` và `fields` giống nhau.

### Quyền truy cập

- Đọc PR có thể cần `read:pullrequest:bitbucket` với API token/Forge, hoặc scope `pullrequest` với OAuth/Connect theo loại ứng dụng.
- Đọc refs và repository có thể cần `read:repository:bitbucket` hoặc scope `repository` tương ứng.
- Tài khoản/ứng dụng vẫn phải có quyền đọc repository private.
- `fields` **không cấp quyền mới**; trường bị ẩn do quyền không xuất hiện chỉ nhờ viết `fields=*`.

Kiểm tra phần **Scopes** của đúng endpoint, sử dụng credential loại được hỗ trợ, không xin quyền Admin nếu nhiệm vụ chỉ cần GET.

## 3. Bitbucket Query Language (BBQL): cú pháp q

BBQL cho phép lọc nhiều collection endpoints của API 2.0 theo cú pháp gần SQL. Toàn bộ biểu thức nằm trong **một** tham số `q`.

Ví dụ:

```text
destination.branch.name = "main" AND title ~ "timeout"
```

Đây là biểu thức dễ đọc; khi gửi URL thực phải encode.

### 3.1. Toán tử

| Toán tử | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `=` | Bằng | `state = "OPEN"` |
| `!=` | Khác | `is_private != true` |
| `~` | Text chứa chuỗi, **không phân biệt hoa/thường** | `title ~ "timeout"` |
| `!~` | Text không chứa chuỗi | `description !~ "deprecated"` |
| `>` | Lớn hơn | `id > 100` |
| `>=` | Lớn hơn hoặc bằng | `updated_on >= 2026-12-01` |
| `<` | Nhỏ hơn | `id < 500` |
| `<=` | Nhỏ hơn hoặc bằng | `updated_on <= 2026-12-14` |
| `IN` | Thuộc tập giá trị | `state IN ("OPEN", "MERGED")` |
| `NOT IN` | Không thuộc tập | `state NOT IN ("DECLINED")` |

`~` là **case-insensitive contains**, không có nghĩa Bitbucket cho phép mọi biểu thức regular expression. Đừng dùng `LIKE` của SQL hoặc regex như một cú pháp BBQL mặc định.

### 3.2. Kiểu dữ liệu

| Kiểu | Cách viết | Ví dụ |
| --- | --- | --- |
| Chuỗi | Bao bằng **nháy kép** | `"main"`, `"OPEN"` |
| Số | Không nháy | `10`, `-3.5` |
| Boolean | `true` hoặc `false` | `is_private = true` |
| Null | `null` | `assignee = null` |
| Datetime | ISO 8601, có thể có offset timezone | `updated_on > 2026-12-01T00:00:00+07:00` |
| List | Các phần tử trong ngoặc | `("OPEN", "MERGED")` |

Nếu ngày giờ không có timezone, API có thể mặc định UTC; phải chỉ rõ khi báo cáo cần ranh giới ngày Việt Nam. Không dùng format địa phương `15/12/2026` thay ISO 8601.

### 3.3. AND, OR và nhóm ngoặc

```text
(state = "OPEN" OR state = "MERGED") AND destination.branch.name = "main"
```

```text
(title ~ "retry" OR title ~ "timeout") AND destination.branch.name = "main"
```

Dùng ngoặc cho các nhóm điều kiện, tránh hiểu sai precedence.

### 3.4. Thuộc tính lồng nhau

```text
destination.branch.name = "main"
source.repository.full_name != "acme-engineering/checkout-api-training"
author.uuid = "{11111111-2222-3333-4444-555555555555}"
```

UUID ở đây là **placeholder**, không phải người dùng thật. Tài liệu Atlassian lưu ý **filter theo username đã deprecated** vì thay đổi quyền riêng tư; hãy dùng định danh hiện được endpoint hỗ trợ.

### 3.5. Sai và đúng

| Không đúng | Vì sao | Nên viết |
| --- | --- | --- |
| `values.state = "OPEN"` | `values` là response envelope | `state = "OPEN"` |
| `state = OPEN` | Chuỗi cần nháy kép | `state = "OPEN"` |
| `state == "OPEN"` | BBQL dùng `=` | `state = "OPEN"` |
| `title ~ timeout` | Text thiếu nháy | `title ~ "timeout"` |
| `title LIKE "%timeout%"` | Không phải SQL thuần | `title ~ "timeout"` |
| `state = "OPEN" && title ~ "timeout"` | Dùng `AND`, không dùng JavaScript operator | `state = "OPEN" AND title ~ "timeout"` |
| `is_private = "true"` | String không phải Boolean | `is_private = true` |

## 4. Các bộ lọc thực tế

### 4.1. PR có title “timeout” vào main

```text
q=destination.branch.name = "main" AND title ~ "timeout"
```

### 4.2. PR OPEN được cập nhật trong kỳ

```text
q=state = "OPEN" AND updated_on >= 2026-12-01T00:00:00+07:00
```

**Cẩn thận:** `updated_on` có thể thay đổi do comment hoặc metadata, không nhất thiết là thời điểm code được push hoặc PR merge.

### 4.3. PR có title “retry” hoặc “timeout”

```text
q=(title ~ "retry" OR title ~ "timeout") AND destination.branch.name = "main"
```

### 4.4. PR từ repository khác (chẳng hạn fork)

```text
q=source.repository.full_name != "acme-engineering/checkout-api-training" AND destination.branch.name = "main"
```

Một PR từ fork không mặc nhiên đáng nghi; phải xét nguồn và quyền.

### 4.5. Branch theo tiền tố feature/

```text
GET /repositories/acme-engineering/checkout-api-training/refs/branches
q=name ~ "feature/"
```

### 4.6. Directory listing theo kích thước

Với API source **trả về danh sách thư mục**, tài liệu Atlassian có ví dụ:

```text
q=size > 1024 AND attributes = "binary"
sort=-size
```

Không dùng `q`/`sort` như trên để biến endpoint tải một **file raw** thành danh sách JSON.

## 5. Sắp xếp bằng sort

| Tham số | Ý nghĩa |
| --- | --- |
| `sort=updated_on` | Cập nhật cũ trước |
| `sort=-updated_on` | Cập nhật mới trước |
| `sort=created_on` | Tạo cũ trước |
| `sort=-created_on` | Tạo mới trước |
| `sort=name` | Tên tăng dần nếu được hỗ trợ |
| `sort=-name` | Tên giảm dần |

Dấu trừ `-` là ký tự ASCII đứng ngay trước tên field. Đừng nhầm dấu trừ với Unicode dash.

### 5.1. Chỉ một field

Atlassian xác nhận API sorting hỗ trợ **một field**, không hỗ trợ composite sort như:

```text
sort=state,updated_on
sort=-state,-updated_on
```

Muốn sort theo state rồi updated time, chia dữ liệu thành nhóm hoặc lấy **đủ các trang** về client rồi sort thêm. Sort trên **một trang đầu** không chứng minh bạn đã tìm được top toàn repository.

### 5.2. Natural sorting của refs

Trên endpoint refs, thứ tự mặc định có thể như `git show-ref`: `branch1`, `branch10`, `branch2`. Tài liệu Atlassian nêu khi dùng `?sort=name`, các refs có thể được sắp theo natural ordering: `branch1`, `branch2`, `branch10`. Đây là đặc điểm của endpoint phù hợp, không nên suy ra mọi endpoint đều có cách sắp đó.

### 5.3. Dữ liệu thay đổi trong khi quét

Nếu một PR được comment trong lúc chương trình tải trang 1 rồi trang 2, `updated_on` có thể thay đổi thứ tự. Nên ghi thời điểm truy vấn, deduplicate bằng khóa `workspace/repository/PR ID` và đối soát nếu cần thống kê nghiêm ngặt. Không mặc định một lần quét nhiều trang là snapshot giao dịch bất biến.

## 6. Giới hạn JSON phản hồi bằng fields

`fields` là **partial responses**, không phải BBQL. Có ba chế độ:

| Chế độ | Ví dụ | Hành vi |
| --- | --- | --- |
| Loại field | `fields=-links` | Lấy dữ liệu mặc định trừ `links` |
| Bổ sung field | `fields=+reviewers` | Giữ dữ liệu mặc định và bổ sung thuộc tính nếu endpoint hỗ trợ |
| Chỉ chọn field | `fields=values.id,values.title,next` | Chỉ giữ trường được liệt kê |

### 6.1. q không có values, fields của collection có values

Lọc từng PR:

```text
q=state = "OPEN" AND destination.branch.name = "main"
```

Chọn dữ liệu trên response wrapper:

```text
fields=values.id,values.title,values.state,values.destination.branch.name,next,pagelen
```

Vì collection response có `values[]`, tham số `fields` cần prefix `values.` để chọn từng trường của item. Nhưng trong `q`, server đang đánh giá **một PR object**, nên **không** viết `values.state`.

Với **GET một PR cụ thể** không có `values[]`, sử dụng `fields=id,title,state` thay vì `values.id`.

### 6.2. Ví dụ JSON đã thu gọn

```json
{
  "pagelen": 20,
  "values": [
    {"id": 58, "title": "COM-142: Add timeout", "state": "OPEN"},
    {"id": 54, "title": "COM-133: Retry on 429", "state": "OPEN"}
  ],
  "next": "https://api.bitbucket.org/2.0/repositories/.../pullrequests?...opaque..."
}
```

JSON trên **giả định** và đã rút gọn `values`. Field `next` chỉ có khi còn trang; `size` và `page` có thể không xuất hiện.

### 6.3. Bổ sung nested fields không trả mặc định

Một số object trong collection là dạng **condensed**, chỉ chứa subset thuộc tính. Atlassian đưa ví dụ:

```text
fields=+values.destination.repository.owner
```

**Đặc biệt:** dấu `+` ở URL cần encode **`%2B`**:

```text
?fields=%2Bvalues.destination.repository.owner
```

Nếu viết raw `?fields=+values.destination.repository.owner`, query parser có thể hiểu `+` thành khoảng trắng và không chọn được thuộc tính.

### 6.4. Wildcards

```text
fields=*
fields=-links.*
fields=-*,+foo,+bar
```

Theo tài liệu, `fields=*` có thể giúp khám phá fields không trả trong bản mặc định nhưng gây thêm tải; `-links.*` có thể để lại `links: {}`. Chỉ dùng wildcard có chủ đích ở lab và **không dùng `fields=*` mặc định production**.

### 6.5. Phân trang dễ bị mất next

Nếu chọn:

```text
fields=values.id,values.title
```

bạn có thể vô tình **loại `next`** khỏi JSON. Chương trình không thấy `next` sẽ ngừng dù còn trang. Khi duyệt danh sách, hãy chọn:

```text
fields=values.id,values.title,next,pagelen
```

Nếu cần `size`, kiểm tra endpoint có cung cấp hay không; **không** lấy sự vắng mặt của `size` làm lỗi tự động.

## 7. Kết hợp q, sort, fields và pagelen bằng cURL

Nhu cầu: lấy PR **OPEN**, nhắm `main`, title chứa “timeout”, mới cập nhật trước và chỉ trả những trường cần cho dashboard.

### 7.1. Xác thực và chuẩn bị

Ví dụ dành cho **OAuth access token** hỗ trợ Bearer; với loại API token khác phải dùng phương thức authentication đúng tài liệu. Token được inject từ secure CI variable hoặc secret manager, **không ghi cứng** trong code.

```bash
BB_WORKSPACE="acme-engineering"
BB_REPO="checkout-api-training"

test -n "$BB_OAUTH_ACCESS_TOKEN" || {
  echo "Missing secure OAuth access token" >&2
  exit 1
}
```

### 7.2. Request hoàn chỉnh

```bash
curl --fail --silent --show-error \
  --get \
  --url "https://api.bitbucket.org/2.0/repositories/$BB_WORKSPACE/$BB_REPO/pullrequests" \
  --header "Accept: application/json" \
  --header "Authorization: Bearer $BB_OAUTH_ACCESS_TOKEN" \
  --data-urlencode 'state=OPEN' \
  --data-urlencode 'q=destination.branch.name = "main" AND title ~ "timeout"' \
  --data-urlencode 'sort=-updated_on' \
  --data-urlencode 'fields=values.id,values.title,values.state,values.updated_on,values.source.branch.name,values.destination.branch.name,next,pagelen' \
  --data-urlencode 'pagelen=20'
```

| Thành phần | Vai trò |
| --- | --- |
| `state=OPEN` | Chọn trạng thái PR theo tham số riêng của list PR |
| `q=...` | Lọc thêm theo đích và tiêu đề |
| `sort=-updated_on` | Mới cập nhật trước |
| `fields=...` | Thu gọn JSON, **giữ next** |
| `pagelen=20` | Yêu cầu kích thước trang trong giới hạn cho phép |
| `Authorization` | Quyền truy cập hợp lệ cho repository |

**Vì sao dùng `--get` và `--data-urlencode`?** Chúng giúp encode biểu thức BBQL, khoảng trắng, nháy kép và các ký tự đặc biệt trong URL. Không cần tự viết một chuỗi `%22`, `%3D` và `%20` dài.

### 7.3. Gỡ lỗi từng tham số

Nếu request đầy đủ bị HTTP 400:

1. Thử GET list không `q`/`sort`/`fields`.
2. Thêm `state=OPEN` rồi kiểm tra.
3. Thêm `q=title ~ "timeout"`.
4. Thêm điều kiện nested `destination.branch.name`.
5. Thêm `sort=-updated_on`.
6. Cuối cùng thêm `fields` và `pagelen`, kiểm tra JSON shape.

Một query trả 200 nhưng `values` rỗng có thể đơn giản là không có PR khớp; cần kiểm tra data và state mặc định trước khi báo lỗi sản phẩm.

## 8. URL encoding: dấu &, dấu + và ký tự đặc biệt

Một biểu thức BBQL:

```text
state = "OPEN"
```

Có thể được encode thành:

```text
q=state%20%3D%20%22OPEN%22
```

| Ký tự | Dạng trong query string sau encode |
| --- | --- |
| Khoảng trắng | `%20` hoặc `+` theo form encoding |
| Nháy kép `"` | `%22` |
| `=` trong giá trị | `%3D` |
| `~` | `%7E` nếu encoder encode |
| `&` trong giá trị | `%26` |
| `+` mang nghĩa include field | **`%2B`** |
| `/` trong giá trị | `%2F` khi cần |

### 8.1. Text chứa dấu &

```bash
curl --get \
  --url "https://api.bitbucket.org/2.0/repositories/$BB_WORKSPACE/$BB_REPO/pullrequests" \
  --header "Authorization: Bearer $BB_OAUTH_ACCESS_TOKEN" \
  --data-urlencode 'state=OPEN' \
  --data-urlencode 'q=title ~ "retry & timeout"'
```

Nếu viết raw `?q=title ~ "retry & timeout"`, dấu `&` có thể bị hiểu là tách tham số, làm `q` bị cắt. Nên dùng encoder của HTTP client.

### 8.2. Dấu cộng trong fields

```text
Đúng sau encoding: fields=%2Bvalues.reviewers
Rủi ro viết raw:   fields=+values.reviewers
```

Nhiều URL parsers giải `+` thành dấu cách; khi đó cú pháp bổ sung trường không còn đúng.

### 8.3. Tránh encode hai lần

Nếu đã encode `"` thành `%22` rồi đưa qua encoder một lần nữa, `%` có thể thành `%25` và API nhận sai ký tự. Trong ứng dụng hãy dùng `URLSearchParams`, `urllib.parse.urlencode` hoặc HTTP client `params` **một lần**.

`workspace` và `repo_slug` nằm trong **path**, không phải trong `q`; hãy validate và encode path segments theo quy tắc URL nếu nhận từ input động.

## 9. Pagination: lấy hết dữ liệu bằng next

Đa số collection endpoints trả một JSON envelope kiểu:

```json
{
  "pagelen": 20,
  "size": 130,
  "page": 1,
  "values": [
    {"id": 58, "title": "COM-142: Add timeout"},
    {"id": 54, "title": "COM-133: Retry on 429"}
  ],
  "next": "https://api.bitbucket.org/2.0/repositories/.../pullrequests?...opaque..."
}
```

Đây là **response minh họa rút gọn**, không phải dữ liệu thật. `size`, `page` và `previous` là những trường có thể **không xuất hiện** tùy endpoint.

| Trường | Ý nghĩa |
| --- | --- |
| `values` | Danh sách đối tượng trên trang |
| `pagelen` | Độ dài trang, theo giới hạn endpoint |
| `size` | Tổng số đối tượng, tùy chọn |
| `page` | Số trang, tùy chọn |
| `next` | URL trang tiếp theo nếu còn |
| `previous` | URL trang trước nếu có, không đảm bảo |

Theo tài liệu tổng quan Atlassian, `pagelen` thường có min 10 và max 100, nhưng endpoint có thể quy định khác. Không yêu cầu `pagelen=100000` để bỏ pagination.

### 9.1. Quy trình đúng

1. Gọi request trang đầu với `q`, `sort`, `fields` và `pagelen`.
2. Đọc `values`.
3. Nếu có `next`, dùng **chính URL đó** cho request tiếp theo.
4. Không có `next` thì dừng.
5. Retry có giới hạn cho 429/5xx; không bỏ qua trang thất bại.
6. Deduplicate bằng ID nếu dữ liệu có thể cập nhật trong lúc quét.

**Không tự tăng `page=page+1`.** URL `next` là opaque; Bitbucket Cloud có cả page-based và iterator/cursor pagination, một số API không có `size`, `page` hay `previous`.

### 9.2. Cạm bẫy khi fields loại next

```text
fields=values.id,values.title
```

có thể khiến `next` **không còn trong JSON**, vòng lặp sẽ dừng sớm. Với báo cáo quét nhiều trang:

```text
fields=values.id,values.title,next,pagelen
```

Đừng dùng `values.length` của trang đầu làm tổng số PR. Nếu `size` không có, cần đếm các mục sau khi duyệt đủ trang hoặc dùng giải pháp thống kê phù hợp.

### 9.3. Dữ liệu thay đổi khi quét

Nếu đang `sort=-updated_on` và có PR nhận comment, kết quả có thể di chuyển giữa các trang. Ghi thời điểm lấy dữ liệu, deduplicate theo `workspace/repo/id` và đối soát nếu yêu cầu audit. Không mặc định một lần quét nhiều trang là snapshot bất biến.

## 10. Pull requests có tham số state riêng

Endpoint:

```http
GET /2.0/repositories/{workspace}/{repo_slug}/pullrequests
```

**Mặc định chỉ trả PR OPEN.** Để lấy nhiều trạng thái, tài liệu Atlassian hướng dẫn **lặp lại tham số `state`**:

```text
?state=OPEN
?state=MERGED
?state=DECLINED
?state=OPEN&state=MERGED
?state=OPEN&state=MERGED&state=DECLINED
```

Không suy rằng `state=OPEN,MERGED` sẽ được API tách thành hai trạng thái. Để báo cáo rõ ràng, dùng `state` riêng rồi dùng `q` cho nhánh/title/time.

### 10.1. PR MERGED được cập nhật sau một thời điểm

```bash
curl --fail --silent --show-error \
  --get \
  --url "https://api.bitbucket.org/2.0/repositories/$BB_WORKSPACE/$BB_REPO/pullrequests" \
  --header "Authorization: Bearer $BB_OAUTH_ACCESS_TOKEN" \
  --data-urlencode 'state=MERGED' \
  --data-urlencode 'q=updated_on >= 2026-12-01T00:00:00+07:00' \
  --data-urlencode 'sort=-updated_on' \
  --data-urlencode 'fields=values.id,values.title,values.state,values.updated_on,next,pagelen'
```

**Quan trọng:** điều kiện trên đo PR `MERGED` có `updated_on` trong kỳ, **không nhất thiết được merge trong kỳ**. Để đo merge throughput, xác định đúng timestamp merge trên schema và kiểm tra endpoint có cho query trường đó.

### 10.2. Lấy cả OPEN và MERGED

```bash
curl --fail --silent --show-error \
  --get \
  --url "https://api.bitbucket.org/2.0/repositories/$BB_WORKSPACE/$BB_REPO/pullrequests" \
  --header "Authorization: Bearer $BB_OAUTH_ACCESS_TOKEN" \
  --data-urlencode 'state=OPEN' \
  --data-urlencode 'state=MERGED' \
  --data-urlencode 'sort=-updated_on' \
  --data-urlencode 'fields=values.id,values.title,values.state,next,pagelen'
```

Khi PR đến từ fork, phân biệt `source.repository.full_name` với `destination.repository.full_name`, và `source.branch.name` với `destination.branch.name`.

## 11. Script tham khảo: Python 3 đọc nhiều trang an toàn

Script này **chỉ GET**, dùng thư viện chuẩn Python 3 và OAuth token đưa qua environment. Nó không được chạy khi đọc bài; để dùng thật phải thay repo lab và token có quyền hợp lệ.

```python
import json
import os
from urllib.parse import urlencode, urlparse
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.error import HTTPError, URLError

class NoRedirect(HTTPRedirectHandler):
    # Không tự chuyển Authorization header tới URL redirect.
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

opener = build_opener(NoRedirect())

workspace = "acme-engineering"
repo_slug = "checkout-api-training"
token = os.environ.get("BB_OAUTH_ACCESS_TOKEN")
if not token:
    raise SystemExit("Missing secure OAuth token")

base = (
    "https://api.bitbucket.org/2.0/repositories/"
    + workspace + "/" + repo_slug + "/pullrequests"
)
params = [
    ("state", "OPEN"),
    ("q", 'destination.branch.name = "main"'),
    ("sort", "-updated_on"),
    ("fields", "values.id,values.title,values.state,values.updated_on,next,pagelen"),
    ("pagelen", "20"),
]
next_url = base + "?" + urlencode(params)
seen = set()
pages = 0

while next_url:
    parsed = urlparse(next_url)
    # Không gửi bearer token sang domain hoặc scheme khác.
    if (
        parsed.scheme != "https"
        or parsed.hostname != "api.bitbucket.org"
        or parsed.port not in (None, 443)
        or not parsed.path.startswith("/2.0/repositories/")
    ):
        raise RuntimeError("Unsafe next URL")

    req = Request(
        next_url,
        headers={
            "Authorization": "Bearer " + token,
            "Accept": "application/json",
        },
        method="GET",
    )
    try:
        with opener.open(req, timeout=20) as response:
            payload = json.load(response)
    except HTTPError as exc:
        raise SystemExit("API HTTP error: " + str(exc.code))
    except URLError as exc:
        raise SystemExit("Bitbucket network error") from exc

    pages += 1
    for pr in payload.get("values", []):
        key = pr.get("id")
        if key in seen:
            continue
        seen.add(key)
        print(key, pr.get("state"), pr.get("updated_on"), pr.get("title"))

    next_url = payload.get("next")

print("Pages:", pages, "Unique PRs:", len(seen))
```

### Giới hạn ví dụ

- `urlencode` encode query đúng cách và `next` được dùng nguyên URL sau khi kiểm tra host.
- Client từ chối HTTP redirects để không tự chuyển header `Authorization` sang URL bất ngờ; nếu gặp 3xx, kiểm tra endpoint và redirect theo chính sách.
- `fields` giữ `next`; nếu bỏ trường đó script sẽ không quét hết.
- Deduplicate theo ID tránh một số trùng lặp, không tạo ra snapshot hoàn hảo.
- Chưa có retry/backoff HTTP 429/5xx, checkpoint hoặc logging/audit production.
- Nếu nhận workspace/repo từ người dùng, validate path segments/allowlist.
- Header Bearer phù hợp OAuth token; token loại khác phải tuân thủ hướng dẫn authentication riêng.

## 12. Các dashboard có thể tận dụng truy vấn

### 12.1. Dashboard PR OPEN vào main

```text
Endpoint: GET .../pullrequests
state: OPEN
q: destination.branch.name = "main"
sort: -updated_on
fields: values.id,values.title,values.state,values.updated_on,
        values.source.branch.name,values.destination.branch.name,next,pagelen
```

Dữ liệu này chỉ giúp tìm PR cần xem; `OPEN` không có nghĩa PR đang chờ reviewer nào cụ thể. Nếu cần reviewers/participants, lấy thêm fields hoặc GET detail theo API reference và quyền tương ứng.

### 12.2. Kiểm kê feature branches

```text
Endpoint: GET .../refs/branches
q: name ~ "feature/"
sort: name
fields: values.name,values.target.hash,next,pagelen
```

Không coi nhánh có tên `feature/` là stale chỉ từ tên: cần đối chiếu PR, commit, owner và release policy trước khi dọn.

### 12.3. Danh sách repository private

```text
Endpoint: GET /2.0/repositories/{workspace}
q: is_private = true
sort: -updated_on
fields: values.name,values.slug,values.is_private,next,pagelen
```

Đây là mẫu để **kiểm tra tính tương thích với endpoint thực tế**; đừng đưa thông tin repo private ra nơi công khai hay dùng token quyền rộng quá mức.

## 13. Hiệu năng, bảo mật và độ tin cậy

### 13.1. Thứ tự tối ưu truy vấn

Để xây dựng script/bot bền vững:

1. Chọn **endpoint hẹp nhất** đáp ứng câu hỏi.
2. Đọc **Query parameters** của endpoint, không tự giả định hỗ trợ.
3. Lọc server-side bằng `q` khi có thể.
4. Sắp xếp server-side theo **một field rõ ràng**.
5. Giới hạn `fields` chỉ những trường thực sự cần, **giữ `next`**.
6. Chọn `pagelen` hợp lệ, không tối đa hóa vô điều kiện.
7. Theo `next` đến cuối khi cần thống kê toàn bộ.
8. Dùng caching/đối soát hợp lý nếu nhiều dashboard gọi dữ liệu giống nhau.
9. Xử lý HTTP 429 và lỗi tạm thời với retry/backoff **có giới hạn**.
10. Bảo vệ token, log và dữ liệu private xuyên suốt đường đi.

### 13.2. Vì sao không dùng fields=* trên mọi request?

`fields=*` có thể trả các trường verbose hoặc đắt để tính mà endpoint mặc định không trả, ví dụ các object lồng sâu. Hãy dùng nó có giới hạn trong lab để khám phá schema, sau đó chuyển sang danh sách field cụ thể.

Đây là tối ưu **dữ liệu trả về** chứ không thay thế phân quyền. Nếu ứng dụng không được phép đọc repository private, viết thêm `fields` không thể vượt kiểm soát đó.

### 13.3. Tránh sai dữ liệu khi nhiều người cập nhật PR

PR có thể đổi state, title, reviewers, tasks và timestamp trong khi script đang đọc. Một cách thực hành:

- Ghi `fetched_at` và timezone trong hệ thống của bạn, không giả làm một trường sẵn có nếu API không có.
- Deduplicate theo ID hoặc UUID ổn định có ngữ cảnh repo.
- Nếu báo cáo tuần cần tính chính xác, dùng quy tắc ranh giới thời gian và đối soát sau.
- Định nghĩa rõ “mới cập nhật”, “mới merge”, “đang chờ review” là các chỉ số **khác nhau**.
- Không chỉ lấy một trang `sort=-updated_on` rồi suy rằng đã biết toàn bộ lịch sử.

### 13.4. Bảo vệ credentials và metadata

- Không commit OAuth token, API token hoặc app passwords.
- Không đặt token trong query string, URL clone, source code hoặc tài liệu Markdown.
- Dùng secret manager/secured variables; cấp scope đọc theo công việc.
- Không bật debug in nguyên `Authorization` header hoặc response chứa dữ liệu không cần thiết.
- Khi client theo `next`, không gửi bearer token sang domain/scheme không tin cậy.
- Không đăng output liệt kê repo private, reviewers, branch nội bộ lên nơi chưa được phép.
- Nếu token lộ, thu hồi/rotate; xóa dòng log không bảo đảm mọi bản sao được xóa.
- Quản lý giới hạn truy cập của bot và người được xem dashboard kết quả.

### 13.5. HTTP errors thường gặp

| Phản hồi | Diễn giải thực hành | Hành động |
| --- | --- | --- |
| `200 OK` | API trả JSON | Xem `values`, shape và `next` |
| `400 Bad Request` | BBQL sai, field không hợp lệ hoặc tham số không hỗ trợ | Thử query nhỏ hơn, đối chiếu endpoint |
| `401 Unauthorized` | Credential thiếu/hết hạn/không đúng cơ chế | Kiểm tra OAuth/token type |
| `403 Forbidden` | Thiếu scope hoặc quyền repo | Xem permissions và Scopes |
| `404 Not Found` | Workspace/repo/path sai hoặc tài nguyên không hiển thị | Xác minh URL và quyền |
| `429 Too Many Requests` | Rate limit | Dùng `Retry-After` nếu có, exponential backoff |
| `5xx` | Lỗi dịch vụ tạm thời | Retry có giới hạn, ghi mã lỗi/time |
| `200` với `values=[]` | Không có đối tượng khớp, hoặc tập state mặc định hẹp | Kiểm tra dữ liệu, filter, state |

Nếu lỗi 400, **không nên retry vô hạn**; thường cần sửa query. Nếu 403, không tăng quyền lên workspace Admin chỉ để lấy số liệu đọc bình thường.

## 14. Bảng xử lý lỗi lọc, sort và fields

| Triệu chứng | Nguyên nhân khả dĩ | Cách sửa |
| --- | --- | --- |
| `q` báo lỗi parser | Cú pháp BBQL sai | Kiểm tra nháy kép, `AND`/`OR`, ngoặc |
| Dùng `values.state` trong `q` | Nhầm response wrapper | `q=state = "OPEN"` |
| Dùng `state = OPEN` | Thiếu nháy String | `state = "OPEN"` |
| Dùng `title LIKE "%retry%"` | SQL syntax không được hỗ trợ | `title ~ "retry"` |
| `q` text có `&` không chạy | Query chưa được URL-encode | `--data-urlencode` |
| Ngày giờ lệch một ngày | UTC và +07:00 hoặc biên thời gian sai | Dùng ISO 8601 và offset |
| Lọc theo username không chạy | Username filter deprecated | Dùng UUID/id hiện được endpoint hỗ trợ |
| `sort=-values.updated_on` sai | Dùng wrapper path trong sort | `sort=-updated_on` |
| `sort=state,-updated_on` không đúng | Sort chỉ một field | Chọn một field, sort client sau khi tải đủ |
| Branch sort tên không tự nhiên | Thứ tự Git refs mặc định | Thử `sort=name` trên refs |
| `fields=state` trên PR list không ra | Thiếu `values.` | `fields=values.state,next` |
| `fields=values.state` trên PR detail không ra | Detail không có wrapper `values` | `fields=state` |
| `fields=+values.reviewers` không có tác dụng | Dấu `+` chưa encode | Encode thành `%2B` hoặc dùng encoder |
| Chỉ thấy trang đầu | Bỏ `next` bởi partial response | Thêm `next,pagelen` |
| Không có `size`/`page` | Iterator pagination, field tùy chọn | Điều khiển bằng `next` |
| Không thấy PR MERGED | List PR mặc định OPEN | Thêm `state=MERGED` |
| `state=OPEN,MERGED` không có kết quả đúng | Không đúng cú pháp nhiều state | Lặp `state=OPEN&state=MERGED` |
| `pagelen=5000` không được | Vượt giới hạn endpoint | Hạ giá trị và phân trang |
| GET trả JSON khác cấu trúc dự kiến | Chọn fields không giữ object lồng | Kiểm tra shape thực trong response |
| `fields=*` quá chậm | Trả nhiều fields tốn tài nguyên | Chọn field tối thiểu |
| Dữ liệu dashboard lặp | Collection thay đổi trong lúc quét | Deduplicate và đối soát |
| PR OPEN nhưng không biết ai review | Thiếu review data | Xem `reviewers`/`participants` có hỗ trợ và scopes |
| HTTP 429 lặp lại | Polling quá dày, không backoff | Theo `Retry-After` và giảm tần suất |
| Token hợp lệ nhưng repo private không thấy | Quyền repo không đủ | Kiểm tra permission của account/app |

### Quy trình debug an toàn

1. Dùng một endpoint **GET** trên repository lab bạn được quyền đọc.
2. Bỏ `q`/`sort`/`fields`, đọc schema của một response bình thường.
3. Thêm từng thành phần, kiểm tra HTTP status sau mỗi bước.
4. Xem một item JSON để xác nhận tên field (không đoán theo UI).
5. Với `fields`, thử phản hồi có `values` và `next`.
6. Nếu nhiều trang, theo `next` thực tế.
7. Ghi lại mã HTTP, thời gian và query đã **redact secrets**.
8. Chỉ áp dụng production sau khi đã kiểm tra quyền, lượng dữ liệu và điều kiện dừng.

## 15. Kịch bản thực tế: dashboard review cuối sprint

**Bối cảnh:** nhóm Commerce có repository `acme-engineering/checkout-api-training`. Tech lead cần danh sách PR OPEN vào `main`, title liên quan “timeout” hoặc “retry”, mới cập nhật nhất.

### 15.1. Thiết kế query

```text
Endpoint:
GET /2.0/repositories/acme-engineering/checkout-api-training/pullrequests

state:
OPEN

q:
destination.branch.name = "main" AND
(title ~ "timeout" OR title ~ "retry")

sort:
-updated_on

fields:
values.id,values.title,values.state,values.updated_on,
values.source.branch.name,values.destination.branch.name,
values.links.html.href,next,pagelen

pagelen:
20
```

### 15.2. Dữ liệu kết quả (giả định)

| PR | Title | State | Destination | Updated (UTC) | Việc tiếp theo |
| --- | --- | --- | --- | --- | --- |
| #58 | COM-142: Add timeout | OPEN | main | 2026-12-10 08:00 | Reviewer kiểm tra CI/tasks |
| #54 | COM-133: Retry on 429 | OPEN | main | 2026-12-09 10:30 | Author cập nhật test |
| #49 | COM-121: Retry backoff | OPEN | main | 2026-12-07 09:00 | Xác định người review |

Bảng này là **ví dụ học tập**, không phải kết quả API thật. Dù state là OPEN, không tự suy reviewer nào đang chờ hoặc công việc đã bị chậm. Phải đối chiếu approvals, tasks, build và tình trạng source commit bằng dữ liệu phù hợp.

### 15.3. Kiểm tra chất lượng báo cáo

- PR ID thuộc đúng repository và URL?
- `destination.branch.name` thật sự là `main`?
- Tiêu đề chứa ít nhất một từ khóa phù hợp?
- Thứ tự `updated_on` giảm dần giữa các trang?
- Có bỏ sót `next` do partial response không?
- Có PR bị lặp khi quét không?
- Thời điểm xuất dữ liệu/timezone đã ghi rõ?
- Có trường nào chỉ là suy diễn (ví dụ “review overdue”) mà API không chứng minh trực tiếp?

### 15.4. Từ metadata tới quyết định

REST API giúp tìm **ứng viên cần xem**, nhưng quyết định merge phải dựa vào review, merge checks và CI trên commit hiện hành. Một dashboard gọn không nên biến `updated_on` thành thước đo năng suất hay chất lượng cá nhân thiếu ngữ cảnh.

## 16. Bài thực hành theo cấp độ

**Môi trường:** repository Bitbucket Cloud lab có quyền hợp lệ. Không cần thực hiện request thật nếu chưa có token; có thể dùng dữ liệu JSON giả lập để giải thích logic. Không đưa credential vào báo cáo.

### 16.1. Bài A — Viết BBQL

Hãy viết `q` cho:

1. PR có title chứa “security”.
2. PR nhắm vào `main` và title chứa “timeout”.
3. PR state thuộc OPEN/MERGED, khi endpoint hỗ trợ điều kiện.
4. PR được cập nhật sau một thời điểm ISO 8601 có timezone.
5. Branch name chứa `feature/`.
6. Repository có `is_private = true` nếu endpoint hỗ trợ.

Đối với mỗi biểu thức, ghi rõ **endpoint** và không dùng `values.` trong `q`.

### 16.2. Bài B — Sắp xếp

1. Sắp PR gần đây trước bằng `-updated_on`.
2. Sắp branches theo `name` và so với thứ tự refs mặc định.
3. Giải thích vì sao `sort=state,-updated_on` không phải compound sort được hỗ trợ.
4. Nếu cần hai tiêu chí, mô tả cách lấy toàn bộ trang rồi xử lý phía client.

### 16.3. Bài C — Partial response

1. Lấy `values.id`, `values.title`, `values.state` và `next`.
2. Bỏ `links` khi không cần.
3. Bổ sung một nested field bằng `+`, encode `%2B` đúng.
4. Cho biết khi nào `fields=id,title` đúng và khi nào cần `values.id`.
5. Giải thích vì sao `fields=*` không nên là mặc định production.

### 16.4. Bài D — Kết hợp

1. Gọi list PR lab với `state=OPEN`, `q` theo destination, `sort=-updated_on`.
2. Giữ `next` và yêu cầu `pagelen=20`.
3. Theo `next` nếu có trang hai, không tự tăng page.
4. Lặp `state=OPEN` và `state=MERGED` trên một request khác để so với mặc định.
5. Chỉ in ID, state, title và updated time; không in token.
6. Ghi chú khi lab chỉ có một trang: pagination chưa được kiểm tra ở thực tế đủ nhiều trang.
7. Xác minh mã HTTP, scopes và các giới hạn quyền.

### 16.5. Rubric đánh giá

| Tiêu chí | Bằng chứng |
| --- | --- |
| Chọn đúng API | Có API reference xác nhận endpoint hỗ trợ |
| BBQL hợp lệ | Toán tử, quotes, nested fields đúng |
| Sort hợp lệ | Một field, dấu `-` giảm dần |
| Fields hợp lệ | `values.` đúng với collection, có `next` |
| URL encoding | `q` được encode, `+` thành `%2B` |
| PR states | Phân biệt mặc định OPEN và state lặp |
| Pagination | Theo opaque `next` và kiểm tra kết thúc |
| Bảo mật | Token qua secure variable, không lộ log |
| Độ chính xác | Không đánh đồng updated time với merge time |
| Vận hành | Có phương án 400/401/403/404/429 và retry |

### 16.6. Câu hỏi tự kiểm tra

1. `q`, `sort`, `fields` khác nhau như thế nào?
2. Vì sao phải kiểm tra endpoint hỗ trợ trước khi dùng `q`?
3. Vì sao `q=values.state = "OPEN"` không đúng với PR collection?
4. Toán tử chứa chuỗi không phân biệt hoa/thường là gì?
5. Dùng `AND` và `OR` với ngoặc giúp tránh lỗi gì?
6. `sort=-updated_on` có nghĩa gì?
7. Bitbucket Cloud hỗ trợ sort cùng lúc hai trường qua `sort` không?
8. Vì sao `sort=name` của refs có thể khác thứ tự mặc định?
9. `fields=-links` và `fields=+reviewers` khác nhau ra sao?
10. Vì sao `fields=values.id,values.title` có thể làm mất trang tiếp?
11. Khi nào dùng `fields=state` thay vì `fields=values.state`?
12. Tại sao `+` trong URL phải mã hóa thành `%2B`?
13. Response không có `size` có chắc chắn API lỗi không?
14. Vì sao phải dùng URL `next` của server?
15. List PR mặc định trả những trạng thái nào?
16. Viết query thế nào để lấy cả PR OPEN và MERGED?
17. Vì sao `updated_on` chưa chứng minh thời điểm merge?
18. Vì sao filter theo username không còn nên được sử dụng?
19. Làm sao tránh gửi Bearer token sang host không tin cậy khi theo `next`?
20. Nếu response 200 nhưng `values=[]`, cần kiểm tra gì?
21. Gặp 429 nên phản ứng ra sao?
22. `fields` có cho phép xem repo private khi thiếu quyền không?
23. Nếu chỉ sort trang đầu, có chắc là top 20 của toàn repo không?
24. Nếu PR đổi metadata trong lúc phân trang, nên đối soát thế nào?

## 17. Tài liệu tham khảo chính thức

- [Atlassian Developer — Bitbucket Cloud REST API: Filter and sort API objects](https://developer.atlassian.com/cloud/bitbucket/rest/intro/#filtering): BBQL, toán tử, nested fields, `q` và một sort key.
- [Atlassian Developer — Bitbucket Cloud REST API: Partial responses](https://developer.atlassian.com/cloud/bitbucket/rest/intro/#partial-responses): `fields`, chế độ `-`, `+`, select-only, wildcard và encode `%2B`.
- [Atlassian Developer — Bitbucket Cloud REST API: Pagination](https://developer.atlassian.com/cloud/bitbucket/rest/intro/#pagination): `values`, `pagelen`, `size`/`page` tùy chọn, `next` opaque.
- [Atlassian Developer — Pullrequests API](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-pullrequests/): list PR default OPEN, repeated `state` và scope đọc PR.
- [Atlassian Developer — Refs API](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-refs/): list branches/tags, `q`/`sort`, natural sorting tên ref.
- [Atlassian Developer — Repositories API](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-repositories/): repository listing, metadata và quyền.
- [Atlassian Developer — Source API](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-source/): source directory listing có q/sort nếu là collection.
- [Atlassian Developer — Authentication methods](https://developer.atlassian.com/cloud/bitbucket/rest/intro/#authentication): OAuth, scopes và các loại credential.
- [Atlassian Support — API token permissions](https://support.atlassian.com/bitbucket-cloud/docs/api-token-permissions/): scopes hiện hành cho pull request/repository.
- [cURL manual — --data-urlencode](https://curl.se/docs/manpage.html#--data-urlencode): mã hóa query parameters đúng cách.
- [Python documentation — urllib.parse.urlencode](https://docs.python.org/3/library/urllib.parse.html#urllib.parse.urlencode): encode từ danh sách key-value.

> **Ghi nhớ:** Trong Bitbucket Cloud, **`q` lọc các đối tượng**, **`sort` sắp xếp theo một trường**, còn **`fields` thu gọn JSON phản hồi**. Với list objects, `q` không có `values.` nhưng `fields` cần `values.`. Luôn encode query, giữ `next` nếu phân trang và chỉ sử dụng các tham số endpoint có hỗ trợ; không tiết lộ token hoặc dữ liệu private.
