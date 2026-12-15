# Phân trang bằng liên kết next do API trả về

## 1. Mục tiêu bài học

Bitbucket Cloud REST API cho phép nhóm lập trình đọc repository, branch, commit, pull request (PR), build và thông tin phục vụ code review, Bitbucket Pipelines, webhook, runner và quy trình phát hành. Với một repository có hàng trăm PR hoặc hàng nghìn commit, **một HTTP request không trả tất cả kết quả**. API chia danh sách thành các trang và trả liên kết `next` để client lấy trang kế tiếp.

Bài học thuộc chương **REST API** trong module `COLLABORATION_BITBUCKET`. Sau khi học, bạn có thể:

- Nhận diện cấu trúc response `values` và `next`, phân biệt với `size`, `page`, `pagelen`, `previous`.
- Hiểu vì sao **phải đi theo nguyên URL trong `next`**, không tự tăng `page` hoặc ghép thêm tham số.
- Phân biệt **list-based pagination** và **iterator-based pagination**, nhất là khi liệt kê lịch sử commit.
- Lập trình vòng lặp cURL/Python/JavaScript lấy nhiều trang và dừng đúng điều kiện.
- Kết hợp `pagelen`, `q`, `sort`, `fields` mà không vô tình mất trường `next`.
- Xử lý HTTP 401/403/404, 429, 5xx, timeout, response không hợp lệ và cursor bị lặp.
- Nhận diện kết quả trùng/thiếu khi dữ liệu thay đổi trong lúc duyệt, thiết kế dedupe và reconciliation.
- Giữ token an toàn, không gửi credential sang host khác từ một URL `next` không đáng tin.

> **Phạm vi:** Bitbucket **Cloud REST API 2.0**, thường có prefix `https://api.bitbucket.org/2.0`. Bitbucket Data Center và một số endpoint đặc biệt có cơ chế phân trang riêng. Ví dụ minh họa chỉ thực hiện GET và không cập nhật mã hoặc cài đặt trên repository thật.

## 2. Tư duy phân trang: một trang không phải toàn bộ tập dữ liệu

Giả sử workspace `nhom-san-pham` có repository `api-service` với 135 PR. Client muốn thống kê PR đang mở cho nhóm review. Server không cần gửi tất cả PR một lần; thay vào đó:

```text
Client                                Bitbucket Cloud
  |                                          |
  |  GET danh sách pull requests            |
  |----------------------------------------->|
  |  {values: [PR1, PR2], next: URL_B}      |
  |<-----------------------------------------|
  |                                          |
  |  GET URL_B (giữ nguyên)                 |
  |----------------------------------------->|
  |  {values: [PR3, PR4], next: URL_C}      |
  |<-----------------------------------------|
  |                                          |
  |  GET URL_C (giữ nguyên)                 |
  |----------------------------------------->|
  |  {values: [PR5]}                        |
  |<-----------------------------------------|
  |                                          |
  v                                          v
DỪNG vì response cuối không có next, không phải vì ít mục.
```

**Quy tắc:** Đọc danh sách dữ liệu từ `values`; nếu response có `next` thì gọi đúng URL đó, nếu **không có `next`** thì dừng.

Những cách làm sau **không đáng tin cậy**:

- Chỉ gọi API một lần rồi xem 10, 20 hoặc 100 mục đầu tiên là toàn bộ.
- Tự ghép `?page=2`, `?page=3` dù chưa đọc `next`.
- Tự cộng `offset`/`page` dựa vào `size` và `pagelen`.
- Dừng chỉ vì trang hiện tại có ít mục hơn `pagelen`.
- Cho rằng `values=[]` luôn nghĩa là đã hết nếu response còn `next`.

## 3. Cấu trúc JSON của response có phân trang

Một response **minh họa**, giả sử độ dài trang là hai PR:

```json
{
  "size": 5,
  "page": 1,
  "pagelen": 2,
  "next": "https://api.bitbucket.org/2.0/repositories/nhom-san-pham/api-service/pullrequests?state=OPEN&pagelen=2&page=2",
  "values": [
    { "id": 36, "title": "API-142 Validate tokens", "state": "OPEN" },
    { "id": 37, "title": "API-151 Add regression tests", "state": "OPEN" }
  ]
}
```

**Đây không phải response thật** từ repository trên. URL `next` chỉ minh họa dạng có số trang; giá trị thực tế phải lấy trực tiếp từ API.

| Trường | Ý nghĩa | Lưu ý quan trọng |
| --- | --- | --- |
| **`values`** | Mảng đối tượng trong trang hiện tại | Đọc từng đối tượng, không phải một mảng chứa toàn bộ collection. |
| **`next`** | Liên kết tới trang kế tiếp | **Vắng mặt ở trang cuối**; là điều kiện dừng chuẩn. |
| `pagelen` | Độ dài trang hiện tại / mức tối đa | Có thể khác mặc định theo endpoint. |
| `size` | Tổng số đối tượng nếu API có thể xác định | **Tùy chọn**, không phải endpoint nào cũng trả. |
| `page` | Số trang đối với kiểu phân trang có hỗ trợ | **Tùy chọn**, đặc biệt không có ở một số iterator. |
| `previous` | Liên kết về trang trước | **Tùy chọn**; không phải collection nào cũng hỗ trợ duyệt lùi. |

Ví dụ trang cuối:

```json
{
  "pagelen": 2,
  "values": [
    { "id": 40, "title": "API-170 Improve audit logs", "state": "OPEN" }
  ]
}
```

Không có `next` nghĩa là **kết thúc lượt duyệt**. Trang cuối có thể có ít mục, đủ `pagelen` mục hoặc thậm chí không có mục; đừng biến kích thước mảng thành điều kiện dừng chính.

**Hai điểm cần nhớ:** (1) `size`, `page` và `previous` có thể không tồn tại; (2) `next` là địa chỉ server cung cấp, không phải gợi ý để client tự sửa chuỗi truy vấn.

## 4. List-based và iterator-based pagination

### 4.1. List-based: trang thường có số

Với một số danh sách như repository/PR, response có thể kèm `page`, `previous` và URL `next` trông như:

```text
https://api.bitbucket.org/2.0/repositories/nhom-san-pham/api-service/pullrequests?pagelen=20&page=2
```

Nhưng **kể cả khi nhìn thấy `page=2`**, client vẫn nên dùng **nguyên URL** trong `next`. Không tự đoán trang tiếp theo là `page=3`, bởi server có thể đổi cách tính trang hoặc thêm các tham số điều hướng riêng.

### 4.2. Iterator-based: trang tiếp theo có thể là cursor khó đoán

Một số collection không phải mảng hữu hạn, bất biến, có thể truy cập tùy ý. **Lịch sử commit** của Bitbucket Cloud là ví dụ điển hình dùng **iterator-based pagination**. Response có thể chỉ chứa `pagelen`, `values`, `next`, mà không có `size`, `page`, `previous`.

```json
{
  "pagelen": 10,
  "values": [
    { "hash": "a1b2c3d", "message": "API-142 Add token tests" }
  ],
  "next": "https://api.bitbucket.org/2.0/repositories/nhom-san-pham/api-service/commits?pagelen=10&page=opaque-token-from-server"
}
```

Ở ví dụ này, `opaque-token-from-server` **không phải cursor thật**. Client không cần hiểu tham số và không nên thay đổi nó; chỉ chuyển tiếp URL như một **opaque location**.

| Đặc điểm | List-based | Iterator-based |
| --- | --- | --- |
| URL thường thấy | Có `page`/offset | Có cursor/token hoặc vị trí không đoán được |
| `size`, `page`, `previous` | Có thể được cung cấp | Có thể vắng mặt |
| Duyệt ngược | Một số endpoint hỗ trợ | Có thể chỉ duyệt tiến |
| Tự tạo `next` bằng cách tăng số? | **Không** | **Không** |
| Ví dụ thực tế | Nhiều danh sách repository/PR | **Commits** |
| Thuật toán client | `values` rồi `next` | **Chính thuật toán đó** |

Đối với Git, commit history là đồ thị DAG và refs có thể thay đổi do merge/rebase/force-push; đừng đối xử với nó như mảng số trang ổn định.

## 5. Thuật toán đúng: làm theo `next`

### 5.1. Pseudocode tối giản

```text
url = first_collection_url

while url is not empty:
    response = GET(url, with_authentication)
    page = parse_json(response)

    process(page["values"])
    url = page.get("next")  # không còn -> dừng
```

**Chỉ URL đầu tiên** do client tự xây dựng theo endpoint và bộ lọc mong muốn. Những URL sau đến từ `next` của response trước.

### 5.2. Mở rộng cho production

Một client tin cậy cần:

1. **Timeout** cho connect/read; không để HTTP request treo vô thời hạn.
2. **HTTP error handling:** 401/403/404 thường phải điều tra, 429 và 5xx tạm thời có thể retry.
3. **Retry có giới hạn:** Exponential backoff và jitter; không bỏ trang lỗi.
4. **Kiểm tra schema:** `values` phải là mảng; `next` nếu tồn tại phải là URL hợp lệ.
5. **Giới hạn số trang:** `max_pages` hoặc deadline, để phát hiện job quá lớn/bị kẹt.
6. **Chống lặp URL:** Lưu tập `visited_urls`, dừng nếu gặp lại cùng `next`.
7. **Bảo vệ token:** Chỉ gửi Authorization đến API host được tin cậy qua HTTPS.
8. **Theo dõi tiến độ:** Ghi số trang, số mục, lỗi và commit/PR liên quan nhưng **không log token**.
9. **Xử lý từng trang:** Với tập dữ liệu lớn, lưu hoặc upsert vào database; không giữ tất cả đối tượng trong RAM.

**Chú ý:** “`next` là opaque” nghĩa là không đoán/tự dựng cursor. Nó **không** có nghĩa phải gửi Bearer token tới bất kỳ URL nào xuất hiện: luôn xác minh **host, HTTPS và đường dẫn API** trước khi request.

## 6. Thử thủ công bằng cURL

Giả sử bạn đã được cấp một token phù hợp để đọc repository private. Token được cung cấp qua biến môi trường `BITBUCKET_TOKEN` bởi secret manager hoặc shell đã cấu hình an toàn.

```bash
# Ví dụ trong Bash, không đặt giá trị token trực tiếp trong script.
curl --silent --show-error --fail \
  --header "Authorization: Bearer $BITBUCKET_TOKEN" \
  --header "Accept: application/json" \
  "https://api.bitbucket.org/2.0/repositories/nhom-san-pham/api-service/pullrequests?state=OPEN&pagelen=20"
```

Ở JSON nhận được:

1. Đọc `values` và xác nhận các PR thực tế.
2. Tìm `next`.
3. Nếu có, **sao chép nguyên URL** vào request kế tiếp (cùng cơ chế xác thực, sau khi xác minh URL).
4. Lặp cho tới khi response không còn `next`.

**Không tự điền** `page=2` nếu JSON không cung cấp liên kết đó; trong bài, mọi URL trang sau chỉ mang tính minh họa. Với shell khác như PowerShell, cách khai báo biến môi trường và cú pháp cURL có thể khác.

## 7. Ví dụ Python có retry, timeout và chống vòng lặp

Ví dụ dưới dùng thư viện `requests` và chỉ gọi GET, không thay đổi repository. Token Bearer hợp lệ nằm trong biến môi trường `BITBUCKET_TOKEN`. Để chạy thực tế cần cài `requests` trong môi trường ứng dụng và thay tên workspace/repository bằng tài nguyên được phép.

```python
import os
import random
import time
from urllib.parse import quote, urlencode, urlsplit

import requests

API_ROOT = "https://api.bitbucket.org"
WORKSPACE = "nhom-san-pham"
REPO_SLUG = "api-service"


def check_api_url(url: str) -> None:
    """Không gửi credential tới URL không thuộc Bitbucket API."""
    parts = urlsplit(url)
    if (parts.scheme != "https"
            or parts.netloc.lower() != "api.bitbucket.org"
            or not parts.path.startswith("/2.0/")):
        raise ValueError("Refusing untrusted next URL")


def fetch_page(session: requests.Session, url: str):
    check_api_url(url)
    max_attempts = 5

    for attempt in range(max_attempts):
        try:
            response = session.get(
                url, timeout=(5, 30), allow_redirects=False
            )
        except requests.RequestException:
            if attempt == max_attempts - 1:
                raise
            time.sleep(min(30, 2 ** attempt) + random.random())
            continue

        # Không tự động follow HTTP redirect khi đang dùng token.
        if 300 <= response.status_code < 400:
            raise RuntimeError("Unexpected redirect")

        if response.status_code in (429, 500, 502, 503, 504):
            if attempt == max_attempts - 1:
                response.raise_for_status()

            # Retry-After có thể vắng mặt; ví dụ này nhận giá trị giây.
            try:
                delay = float(response.headers.get("Retry-After", ""))
                if not (0 <= delay <= 300):
                    raise ValueError("Invalid delay")
            except ValueError:
                delay = min(60, 2 ** attempt)

            time.sleep(delay + random.random())
            continue

        # Với 401/403/404, không retry mãi; cần kiểm tra quyền.
        response.raise_for_status()
        return response.json()

    raise RuntimeError("Retry budget exhausted")


def iter_pages(session: requests.Session, first_url: str,
               max_pages: int = 200):
    next_url = first_url
    visited = set()
    count = 0

    while next_url:
        if count >= max_pages:
            raise RuntimeError("Maximum pages reached; scan incomplete")

        check_api_url(next_url)
        if next_url in visited:
            raise RuntimeError("Detected loop in pagination URLs")
        visited.add(next_url)

        page = fetch_page(session, next_url)
        if not isinstance(page, dict):
            raise ValueError("Unexpected JSON envelope")

        values = page.get("values")
        if not isinstance(values, list):
            raise ValueError("Missing/invalid values array")

        for item in values:
            yield item

        count += 1
        candidate = page.get("next")
        if candidate is not None and (
                not isinstance(candidate, str) or not candidate):
            raise ValueError("Invalid next link")
        next_url = candidate  # GIỮ NGUYÊN, không thay page/cursor.


def main():
    token = os.environ["BITBUCKET_TOKEN"]
    path = (
        "/2.0/repositories/"
        + quote(WORKSPACE, safe="")
        + "/"
        + quote(REPO_SLUG, safe="")
        + "/pullrequests"
    )
    # Chỉ dựng URL đầu tiên với filters mong muốn.
    first_url = (
        API_ROOT + path + "?"
        + urlencode({"state": "OPEN", "pagelen": 50})
    )

    with requests.Session() as session:
        session.headers.update({
            "Authorization": "Bearer " + token,
            "Accept": "application/json",
        })

        seen_ids = set()
        for pr in iter_pages(session, first_url):
            pr_id = pr.get("id")
            if pr_id is None:
                raise ValueError("PR missing id")
            if pr_id in seen_ids:
                continue
            seen_ids.add(pr_id)
            print(pr_id, pr.get("title"), pr.get("state"))

        print("Unique PRs:", len(seen_ids))


if __name__ == "__main__":
    main()
```

### 7.1. Các quyết định kỹ thuật trong ví dụ

| Thành phần | Lý do |
| --- | --- |
| `requests.Session` | Giữ kết nối và các header xác thực qua các request. |
| `urlencode` | Tạo đúng query của **URL đầu tiên**. |
| `page.get("next")` | Đi theo liên kết server cấp, không tự tăng page. |
| `check_api_url` | Không gửi Bearer token sang host hoặc giao thức lạ. |
| `allow_redirects=False` | Không vô tình follow redirect khi đang gửi token. |
| `timeout=(5,30)` | Giới hạn thời gian connect và read. |
| Retry `429/5xx` | Chờ trước khi thử lại cùng trang; không bỏ qua trang lỗi. |
| `max_pages` | Tránh vòng lặp vô hạn hoặc scan quá lớn. |
| `visited` | Phát hiện `next` bị trả lặp lại. |
| `seen_ids` | Giảm duplicate khi PR thay đổi vị trí giữa các trang. |

**Giới hạn:** Script dùng RAM tỉ lệ với số PR được ghi trong `seen_ids`. Với dữ liệu rất lớn, nên xử lý theo batch và lưu vào database có unique key. `Retry-After` có thể dùng HTTP-date thay vì số giây; code minh họa dùng backoff mặc định khi không parse được. Khi hết `max_pages`, phải coi lượt quét **chưa hoàn tất**, không giả vờ đã thu thập toàn bộ.

### 7.2. Đọc endpoint đúng quyền và scope

Một Bitbucket REST API token cần phương thức xác thực và scope phù hợp. Ví dụ dùng **Bearer access token**; API token người dùng, OAuth hoặc token scoped repository có các yêu cầu riêng.

- Có Bitbucket **Read** trên repository private chưa chắc API token có đủ scope đọc pull request.
- Scope `read:repository:bitbucket` dành cho một số API đọc repository; endpoint khác có thể yêu cầu scope riêng.
- Không gửi access token trong query của URL, commit, bình luận PR hoặc log Pipelines.
- HTTP 401/403 cần kiểm tra xác thực và quyền thực tế, không mặc định cấp Admin.

## 8. Ví dụ JavaScript: cùng logic `next`

Một chương trình Node.js hiện đại dùng `fetch` có thể áp dụng thuật toán tương đương:

```javascript
async function* allPages(firstUrl, accessToken, maxPages = 100) {
  let url = firstUrl;
  const visited = new Set();
  let pages = 0;

  while (url) {
    if (pages >= maxPages) throw new Error("Too many pages");
    const parsed = new URL(url);

    if (parsed.protocol !== "https:" ||
        parsed.host !== "api.bitbucket.org" ||
        !parsed.pathname.startsWith("/2.0/")) {
      throw new Error("Untrusted next URL");
    }
    if (visited.has(url)) throw new Error("Repeated next URL");
    visited.add(url);

    const response = await fetch(url, {
      headers: {
        Authorization: "Bearer " + accessToken,
        Accept: "application/json"
      },
      redirect: "manual",
      signal: AbortSignal.timeout(30000)
    });

    if (!response.ok) {
      throw new Error("Bitbucket HTTP " + response.status);
    }

    const page = await response.json();
    if (!Array.isArray(page.values)) {
      throw new Error("Invalid page.values");
    }
    for (const value of page.values) yield value;

    pages += 1;
    url = page.next ?? null; // Giữ nguyên URL, không tự tạo page.
  }
}
```

Đoạn này minh họa **đi trang**, chưa có retry/backoff `429/5xx`. Khi triển khai production, phải bổ sung retry có giới hạn, telemetry, validation `next` khi không phải string và chính sách giới hạn tài nguyên. Cách xử lý cùng một tập dữ liệu không thay đổi giữa Python và JavaScript: **`values` → `next` → dừng khi không có `next`**.

## 9. Kết hợp phân trang với `pagelen`, `q`, `sort` và `fields`

### 9.1. Tham số trên trang đầu

| Tham số | Mục đích | Thận trọng |
| --- | --- | --- |
| `pagelen` | Điều chỉnh số mục muốn nhận mỗi trang. | Hướng dẫn chung thường cho khoảng 10–100, nhưng **endpoint có thể quy định khác**. |
| `q` | Lọc dữ liệu bằng cú pháp API hỗ trợ. | Không phải mọi endpoint/field đều hỗ trợ; URL-encode đúng. |
| `sort` | Sắp xếp, ví dụ `-updated_on` với endpoint phù hợp. | Sắp xếp không tự tạo snapshot bất biến. |
| `fields` | Chọn field để giảm lượng JSON. | Nếu include-only, phải giữ **`next` và `values`**. |

Ví dụ dạng đọc dễ hiểu, minh họa truy vấn PR có lọc, sort và giới hạn trang:

```text
GET /2.0/repositories/nhom-san-pham/api-service/pullrequests
    ?q=state%3D%22OPEN%22
    &sort=-updated_on
    &pagelen=50
```

Request thật phải là **một URL đã URL-encode**. Chỉ URL đầu tiên được client cấu hình các tham số này; khi đi trang sau **dùng nguyên `next`**, không nối lại `q`, `sort` hoặc `pagelen`.

### 9.2. Cẩn thận với partial responses

Khi chỉ chọn một số field bằng `fields`, có thể vô tình loại mất metadata phân trang:

```text
# Dễ gây mất next:
fields=values.id,values.title

# Lấy dữ liệu cần thiết và giữ next:
fields=next,values.id,values.title,values.state
```

Nếu server trả `values` nhưng `next` bị loại bởi `fields`, client sẽ dừng sớm. Vì vậy sau khi thêm tối ưu partial response, **phải kiểm tra cấu trúc JSON thực tế** và xác nhận `next` vẫn hiện ở các trang chưa cuối.

### 9.3. Chọn kích thước trang phù hợp

Tăng `pagelen` có thể giảm số request, nhưng làm JSON lớn hơn. Nếu đang lấy dữ liệu về code review và Pipelines, nên cân bằng:

- Bắt đầu với `pagelen=50` hoặc `100` **nếu endpoint hỗ trợ**.
- Chỉ lấy các field cần với `fields`.
- Xử lý từng trang ngay, không tải vô hạn dữ liệu vào RAM.
- Không cố song song hóa các trang iterator bằng cursor tự đoán.
- Có thể xử lý nhiều repository độc lập với giới hạn concurrency/rate limit.

Giá trị `pagelen` và rate limits có thể thay đổi theo endpoint/gói dịch vụ, không phải hợp đồng bất biến.

## 10. Ba tình huống thực tế trong Bitbucket

### 10.1. Tổng hợp PR cần review

```text
GET /2.0/repositories/{workspace}/{repo_slug}/pullrequests?state=OPEN&pagelen=50
```

Thu thập `id`, `title`, source/destination và reviewer nếu response có. Đi theo `next` cho đến cuối; không kết luận “chỉ có 50 PR” khi trang đầu trả đủ 50. Nếu dùng cho dashboard, nên upsert theo **repo UUID + PR ID** và đồng bộ định kỳ.

### 10.2. Truy vết lịch sử commit

```text
GET /2.0/repositories/{workspace}/{repo_slug}/commits/main?pagelen=50
```

Lịch sử commit dùng iterator-based pagination; `size`, `page` và `previous` có thể vắng mặt. Không tự dựng `page=2`. Nếu mục tiêu là kiểm toán một release cố định, dùng commit/tag phù hợp thay vì giả định nhánh `main` không thay đổi trong quá trình quét.

### 10.3. Kiểm kê các branch

```text
GET /2.0/repositories/{workspace}/{repo_slug}/refs/branches
```

Danh sách branch có thể phân trang. Dùng `next` để thu thập toàn bộ rồi đối chiếu quy tắc đặt tên hoặc chính sách bảo vệ branch. Quyền đọc API không thay thế quyền push/merge, branch restrictions hoặc merge checks.

## 11. Lỗi phổ biến và cách chẩn đoán

| Hiện tượng | Nguyên nhân khả dĩ | Hành động phù hợp |
| --- | --- | --- |
| Chỉ nhận 10/20/50/100 kết quả | Chỉ đọc trang đầu. | Lặp theo `next` đến cuối. |
| Lấy commits trang 2 thất bại | Tự dựng `page=2` cho iterator. | Dùng nguyên `next` do server trả. |
| Không có `previous` | Endpoint chỉ hỗ trợ đi tới. | Không tự suy ra URL trang trước. |
| `values` ngắn hơn `pagelen` | Trang ít đối tượng. | Vẫn xem `next` trước khi dừng. |
| `size` không xuất hiện | API không cung cấp metadata tổng. | Dừng theo `next`, không phụ thuộc size. |
| `next` biến mất sau khi bật `fields` | Partial response đã bỏ field này. | Giữ `next` trong danh sách field chọn. |
| `next` lặp lại một URL cũ | Lỗi phân trang hoặc proxy/cache. | Phát hiện bằng `visited` và dừng có cảnh báo. |
| JSON lỗi/không có `values` | Response lỗi hoặc endpoint khác. | Kiểm tra status, schema và content type. |
| HTTP 401 | Credential hết hạn/sai loại. | Kiểm tra token và cách auth. |
| HTTP 403 | Thiếu quyền hoặc scope. | Xác minh repo access và scope. |
| HTTP 404 | Sai repo/slug/URL, tài nguyên private. | Kiểm tra URL và quyền, không tự tăng page. |
| HTTP 429 | Vượt rate limit. | Backoff, chờ quota hồi phục, giảm requests. |
| HTTP 5xx | Lỗi server/tạm thời. | Retry GET có giới hạn và jitter. |
| Ảnh hưởng RAM khi quét | Dùng mảng tích lũy toàn bộ items. | Batch/stream vào DB, giới hạn số trang. |
| Có duplicate PR | Tập dữ liệu đổi giữa các lần lấy trang. | Dedupe theo repo+PR ID và upsert. |
| Thiếu PR khi scan liên tục thay đổi | Item nhảy vị trí giữa trang. | Đối soát định kỳ và giới hạn phạm vi quét. |
| `next` trỏ host ngoài | URL bất thường hoặc bị can thiệp. | Không gửi Bearer token đến host lạ. |

## 12. Xử lý rate limit và tính nhất quán

### 12.1. Không bỏ qua một trang bị lỗi

Nếu đã lấy hai trang và request trang ba trả HTTP 429:

1. **Giữ nguyên URL trang ba**.
2. Đọc thông tin rate limit/`Retry-After` **nếu có**.
3. Chờ có backoff và jitter, retry **chính URL đó**.
4. Nếu hết ngân sách thử lại, ghi rõ lượt quét **chưa hoàn tất**.
5. Không chuyển sang URL “trang bốn” tự chế hoặc giả vờ rằng hai trang đã đủ.

Bitbucket Cloud rate limits được tính trên cửa sổ trượt và có thể khác theo resource/authentication. Đừng tạo vòng retry nhanh liên tục khi đã bị giới hạn.

### 12.2. `next` không bảo đảm snapshot bất biến

Giả sử client quét danh sách PR sắp xếp theo thời gian cập nhật:

```text
10:00 Trang 1: PR-50, PR-49, PR-48
10:01 PR-45 được bình luận -> nhảy lên đầu danh sách
10:02 Trang 2: kết quả đã thay đổi vị trí
```

Ngay cả khi đi đúng `next`, dữ liệu nguồn thay đổi có thể khiến client nhận **trùng hoặc thiếu đối tượng** giữa các trang; kiểu list-based và cursor có các đặc điểm khác nhau, nhưng không nên mặc định toàn bộ collection có snapshot transaction.

Để giảm rủi ro:

- Ghi kết quả bằng **unique key** (`repoUUID + prID` hoặc commit hash tùy đối tượng).
- Với sync định kỳ, đặt bộ lọc thời gian/sort có thể kiểm soát nếu API hỗ trợ.
- Dùng **watermark và khoảng quét gối đầu** khi cần phát hiện cập nhật mới.
- Kết hợp webhook với **reconciliation** qua API đối với dashboard/CI.
- Nếu cần cố định bản release, chọn commit/tag phù hợp thay vì branch đang di động.
- Không dùng `size` để khẳng định mọi kết quả luôn ổn định.

### 12.3. Checkpoint khi cần tiếp tục

Có thể ghi lại **URL `next` đã được API cấp**, các item đã lưu và trạng thái xử lý. Tuy nhiên, không mặc định cursor tồn tại mãi. Nếu token đã hết hạn hoặc dữ liệu nguồn đổi mạnh, có thể phải **quét lại từ đầu với upsert/idempotency**.

Luồng batch an toàn:

```text
GET current URL
   -> validate JSON and values
   -> write/upsert records in DB
   -> commit records + next checkpoint atomically
   -> GET next URL
```

Nếu job crash trước checkpoint, xử lý lại cùng trang không được tạo tác dụng phụ trùng. Nếu job tạo email, task Jira hoặc CI job từ mỗi PR, cần thêm **idempotency key** cho tác vụ downstream: dedupe dữ liệu đọc là chưa đủ.

## 13. Bài thực hành: quét ba trang PR

Giả sử Bitbucket Cloud trả các response **giả lập** sau.

**Trang 1:**

```json
{
  "pagelen": 2,
  "values": [
    { "id": 11, "state": "OPEN" },
    { "id": 12, "state": "OPEN" }
  ],
  "next": "https://api.bitbucket.org/2.0/repositories/nhom-san-pham/api-service-lab/pullrequests?pagelen=2&page=2"
}
```

**Trang 2:**

```json
{
  "pagelen": 2,
  "values": [
    { "id": 13, "state": "OPEN" },
    { "id": 14, "state": "OPEN" }
  ],
  "next": "https://api.bitbucket.org/2.0/repositories/nhom-san-pham/api-service-lab/pullrequests?pagelen=2&page=opaque-token-3"
}
```

**Trang 3:**

```json
{
  "pagelen": 2,
  "values": [
    { "id": 15, "state": "OPEN" }
  ]
}
```

### Nhiệm vụ A — Đọc response

1. Có bao nhiêu trang? **3 trang**, vì trang 1 và 2 có `next`, trang 3 không có.
2. Tổng số PR duy nhất? **5 PR**, ID từ 11 đến 15.
3. Vì sao không tự tạo `page=3`? Vì URL thứ ba là liên kết **opaque do API cấp**.
4. Vì sao không cần `size` hoặc `page`? Chúng là metadata tùy chọn.
5. Nếu trang 2 trả 429? Phải retry **URL trang 2**, không tự bỏ qua.

### Nhiệm vụ B — Thực hành client đọc API

1. Chọn repository **thử nghiệm** mà bạn được cấp quyền Read và token đúng scope.
2. Dùng client Python ở mục 7, thay `WORKSPACE` và `REPO_SLUG` bằng giá trị được phép.
3. Ghi số PR duy nhất và kết quả dừng khi response không còn `next`.
4. Mô phỏng một response trả cùng URL `next` hai lần trong **mock test**; xác nhận client báo vòng lặp.
5. Mô phỏng 429, 5xx, 403 và body thiếu `values`; xác nhận retry/abort đúng trường hợp.
6. Kiểm tra token không hiện trong log, lỗi hoặc dashboard.

### Nhiệm vụ C — Thiết kế đồng bộ dashboard

Một PR được cập nhật trong lúc client đang duyệt. Hãy đề xuất cơ chế ngăn duplicate và phục hồi record bị bỏ lỡ.

**Đáp án gợi ý:** (a) unique key theo repo+PR ID; (b) upsert trạng thái mới nhất và quét gối đầu khi API hỗ trợ filter thời gian; (c) reconciliation định kỳ hoặc kết hợp webhook thay vì coi một lượt phân trang là snapshot hoàn hảo.

### Biên bản kết quả

| Trường | Nội dung cần ghi |
| --- | --- |
| Workspace/repository | Tên tài nguyên được cấp quyền |
| Endpoint đầu | URL, filter/sort/pagelen |
| Auth | Loại token/scope, **không ghi token thật** |
| Số trang duyệt | Số response thành công |
| Dừng | Response cuối vắng `next` |
| Số item duy nhất | Đếm sau dedupe |
| HTTP lỗi | 429/5xx và cách retry |
| Tính nhất quán | Duplicate/missing và kế hoạch đối soát |
| Kết luận | Lượt quét hoàn tất hay chưa |

## 14. Câu hỏi tự kiểm tra

1. Vì sao không nên tự tăng `page` trên mọi endpoint Bitbucket Cloud?
2. Trường nào chứa dữ liệu của một trang, trường nào chỉ vị trí trang tiếp?
3. Khi nào vòng lặp phân trang dừng?
4. Vì sao `size` và `previous` có thể không được trả về?
5. Tại sao danh sách commit phù hợp với iterator-based pagination?
6. Nếu `values` rỗng nhưng `next` vẫn có, client nên làm gì?
7. Vì sao `fields` có thể làm client dừng quá sớm?
8. Khi API trả 429 ở trang bốn, client phải thử lại URL nào?
9. Tại sao kiểm tra HTTPS và host trước khi gửi Bearer token đến `next`?
10. Một lần quét `next` đúng có bảo đảm danh sách PR là snapshot bất biến không?
11. Vì sao nên dùng unique key và reconciliation cho dashboard?
12. Trường hợp nào nên dùng commit hash/tag cố định thay cho branch di động?

## 15. Checklist hoàn thành

- [ ] Tôi giải thích được `values` và `next` trong response phân trang.
- [ ] Tôi biết không tự dựng `next` hoặc tăng `page` để đi trang.
- [ ] Tôi hiểu `size`, `page`, `previous` có thể vắng mặt.
- [ ] Tôi biết lịch sử commit là ví dụ iterator-based pagination.
- [ ] Tôi dừng khi **không còn `next`**, không dựa vào `pagelen` hoặc `size`.
- [ ] Tôi biết dùng đúng URL từ API qua HTTPS và xác minh host.
- [ ] Tôi xử lý timeout, lỗi xác thực/quyền, 429 và 5xx mà không bỏ trang lỗi.
- [ ] Tôi biết dùng `pagelen`, `q`, `sort`, `fields` ở request đầu.
- [ ] Tôi có thể duyệt bằng Python hoặc JavaScript, có giới hạn số trang và chống URL lặp.
- [ ] Tôi biết cách dedupe và đối soát khi dữ liệu PR/commit biến động.
- [ ] Tôi không in token, không đọc repo ngoài quyền và không coi read API là quyền merge.
- [ ] Tôi giải được bài thực hành ba trang và báo cáo kết quả chính xác.

**Kết luận:** `next` là **liên kết tiếp tục truy vấn do Bitbucket Cloud cấp**, không đơn thuần là gợi ý số trang. Khi client giữ nguyên URL, dừng đúng điều kiện, kiểm soát token/rate limit và đối soát dữ liệu biến động, các workflow thống kê PR, truy vết commit, kiểm toán branch và tích hợp CI của nhóm mới có nền tảng đáng tin cậy.

## Tài liệu tham khảo chính thức

- [Bitbucket Cloud REST API — Pagination — Atlassian Developer](https://developer.atlassian.com/cloud/bitbucket/rest/intro/#pagination)
- [Bitbucket Cloud REST API — Partial responses — Atlassian Developer](https://developer.atlassian.com/cloud/bitbucket/rest/intro/#partial-responses)
- [Bitbucket Cloud REST API — Commits — Atlassian Developer](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-commits/)
- [Bitbucket Cloud REST API — Pull requests — Atlassian Developer](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-pullrequests/)
- [Bitbucket Cloud REST API — Refs — Atlassian Developer](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-refs/)
- [Bitbucket Cloud REST API — Repositories — Atlassian Developer](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-repositories/)
- [API request limits — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/api-request-limits/)
- [Bitbucket Cloud rate limit troubleshooting — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/kb/bitbucket-cloud-rate-limit-troubleshooting/)
