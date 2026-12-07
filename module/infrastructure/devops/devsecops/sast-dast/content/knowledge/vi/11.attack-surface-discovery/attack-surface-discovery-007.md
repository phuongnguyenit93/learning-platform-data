# Kiểm soát trùng URL, tham số biến động và bẫy crawler

## 1. Bài toán trong khám phá bề mặt tấn công

**DAST (Dynamic Application Security Testing)** cần tìm được các trang, API và điểm nhập liệu của ứng dụng đang chạy trước khi có thể kiểm thử nhiều loại lỗ hổng. Một crawler/spider thường đi từ các URL khởi đầu (*seed*), tải tài liệu hoặc quan sát điều hướng, trích xuất liên kết, rồi tiếp tục thăm các URL mới. Khi ứng dụng có tìm kiếm, bộ lọc, phân trang, lịch, token phiên hoặc URL được tạo theo thời gian, số URL có thể tăng rất nhanh dù số chức năng bảo mật thực sự không nhiều.

Ví dụ một website có URL:

```text
https://staging.example.test/products?page=1
https://staging.example.test/products?page=2
https://staging.example.test/products?page=3
https://staging.example.test/products?sort=price
https://staging.example.test/products?sort=price&utm_source=test
https://staging.example.test/calendar?month=2027-01
https://staging.example.test/calendar?month=2027-02
...
```

Nếu crawler coi mọi URL khác chuỗi ký tự là một trang hoàn toàn mới, nó có thể mắc **bẫy crawler (*crawl trap*)** và tiêu hết ngân sách vào các biến thể gần giống nhau. Nếu ngược lại, nó bỏ toàn bộ query string để chống trùng, nó có thể **bỏ qua tham số có ảnh hưởng đến truy vấn, quyền truy cập hoặc trạng thái nghiệp vụ**, khiến DAST không bao phủ điểm nhập liệu quan trọng.

Trong chương **Khám phá bề mặt** của mô-đun **DEVSECOPS_SAST_DAST**, trọng tâm không phải “càng ít URL càng tốt” mà là **khám phá đủ những bề mặt có ý nghĩa bảo mật, trong phạm vi và ngân sách an toàn, với báo cáo giải thích được những gì bị gộp hoặc bỏ qua**. SAST như **Semgrep/CodeQL** giúp nhìn thấy những route và luồng dữ liệu trong mã; **OWASP ZAP** cho bằng chứng về bề mặt đã tiếp cận được khi ứng dụng chạy. Hai nguồn phải được đối chiếu, không thay thế lẫn nhau.

Sau bài này, người học có thể:

1. Phân biệt **URL thô**, **URL được chuẩn hóa**, **endpoint/route pattern** và **kịch bản kiểm thử**.
2. Thiết kế khóa chống trùng (*deduplication key*) không phá ngữ nghĩa path, query, session hay chữ ký URL.
3. Phân loại **tham số thay đổi theo thời gian, tham số theo dõi, tham số nghiệp vụ và tham số nhạy cảm**.
4. Nhận biết bẫy crawler như lịch vô hạn, phân trang, tìm kiếm, tổ hợp bộ lọc, phiên trong URL và vòng lặp redirect.
5. Đặt giới hạn độ sâu, số request, tốc độ, thời gian, phạm vi và ngân sách theo route; dùng ZAP Spider đúng mục tiêu.
6. Đo coverage theo inventory, ghi rõ false positive/false negative của việc gộp URL và đưa kiểm soát discovery vào CI/CD.

## 2. Bốn loại “trùng” không nên đánh đồng

| Đơn vị | Ví dụ | Khi nào hai mục được coi giống nhau? | Cần thận trọng về |
|---|---|---|---|
| **Chuỗi URL thô** | `/products?page=1`, `/products?page=01` | Chỉ giống nếu chuỗi chính xác giống nhau | Cách server parse số có thể làm chúng tương đương, nhưng không nên tự giả định |
| **URL chuẩn hóa** | `https://EXAMPLE.test:443/a#top`, `https://example.test/a` | Tương đương theo quy tắc chuẩn hóa được chấp nhận cho mục đích cụ thể | Fragment, host, port, percent encoding, redirect và cách server phân biệt path |
| **Route pattern / endpoint** | `GET /orders/order-a`, `GET /orders/order-b` → `GET /orders/{id}` | Cùng method và cấu trúc route đã được inventory xác nhận | Hai ID có thể thuộc người dùng/tenant khác nhau |
| **Kịch bản bảo mật** | A đọc đơn A, A đọc đơn B | Chỉ gộp khi cùng mục tiêu, role, trạng thái và kỳ vọng | Không gộp các ca xác thực, phân quyền hoặc validation khác nhau |

Một crawler có thể hợp lý khi dùng **một bản đại diện** cho nhiều biến thể URL để tránh tải lặp. Nhưng DAST vẫn cần các giá trị đại diện cho **input, role và trạng thái**: ví dụ `/orders/order-a` và `/orders/order-b` có thể cùng route pattern, song cần **hai ca kiểm thử riêng** để phát hiện BOLA/IDOR.

**Nguyên tắc:** định nghĩa rõ mục đích của từng phép gộp. Gộp ở mức **network fetch** khác gộp ở mức **route inventory**, và cả hai đều khác **giảm số test case**.

### 2.1. Đừng nhầm “khác URL” với “khác tài nguyên”

```text
/products?page=1&utm_source=ci
/products?utm_source=ci&page=1
/products?page=1
```

Trên một trang **đã được xác minh** không dùng `utm_source` làm dữ liệu nghiệp vụ và không phụ thuộc thứ tự tham số, ba URL có thể được xem là cùng một biến thể để **lập kế hoạch tải trang**. Nhưng đây là **giả định theo endpoint**, không phải quy tắc toàn hệ thống: một backend có thể đọc tham số trùng lặp theo thứ tự, kiểm tra chữ ký trên chuỗi query gốc hoặc thực hiện phân nhánh dựa trên giá trị tham số.

### 2.2. Đừng nhầm “cùng route” với “cùng quyền”

```text
GET /orders/order-a    (owner = customer-a)
GET /orders/order-b    (owner = customer-b)
```

Nếu chỉ giữ một URL đại diện của `GET /orders/{id}`, scanner có thể không kiểm chứng được hành vi với **khác chủ sở hữu**. Để phân tích bảo mật, khóa nhận diện bài test còn cần tối thiểu **vai trò, tài khoản/tenant, trạng thái dữ liệu và mục tiêu kỳ vọng**.

## 3. Dòng xử lý URL: từ liên kết đến quyết định crawl

Một pipeline khám phá an toàn có thể có các bước:

```mermaid
flowchart TD
    A["Seed và liên kết đã phát hiện"] --> B["Phân tích URL bằng parser chuẩn"]
    B --> C{"Origin và path trong scope?"}
    C -- "Không" --> D["Bỏ qua + ghi lý do"]
    C -- "Có" --> E["Kiểm tra method, auth, side effects"]
    E --> F{"Được phép gửi request?"}
    F -- "Không" --> D
    F -- "Có" --> G["Tạo khóa dedup theo chính sách endpoint"]
    G --> H{"Đã xử lý khóa tương đương?"}
    H -- "Có" --> I["Ghi alias/đường dẫn tới bản đại diện"]
    H -- "Không" --> J["Kiểm tra ngân sách và độ ưu tiên"]
    J --> K{"Đủ ngân sách?"}
    K -- "Không" --> L["Ghi chưa phủ: budget/depth"]
    K -- "Có" --> M["Fetch URL gốc có kiểm soát"]
    M --> N["Ghi HTTP status, redirect và response"]
    N --> O["Trích liên kết/biểu mẫu/điểm nhập mới"]
    O --> A
```

Chú ý ba điểm:

- **Kiểm tra scope trước khi gửi request**, kể cả với URL được trích xuất từ response đáng tin về mặt nguồn. Sau redirect cũng phải kiểm tra đích lại.
- **Khóa dedup là công cụ quyết định có cần tải lặp không**, không nên biến nó thành URL mới để gửi request nếu việc biến đổi có thể làm thay đổi chữ ký hoặc ngữ nghĩa.
- **Lưu lý do bỏ qua**: trùng hợp lệ, ngoài scope, không đủ quyền, vượt budget, endpoint có side effect, query không hiểu, hay lỗi công cụ. Những lý do này có ý nghĩa khác nhau khi báo cáo coverage.

### 3.1. Pseudocode quản lý hàng đợi

```python
# Pseudocode giáo dục, không phải crawler hoàn chỉnh.
queue = make_queue(approved_seeds)
seen_keys = set()

while queue and budget.remaining():
    candidate = queue.pop()
    parsed = parse_url(candidate)

    if not is_in_approved_scope(parsed):
        record_skip(candidate, "OUT_OF_SCOPE")
        continue

    if not is_request_safe_for_this_campaign(parsed):
        record_skip(candidate, "STATE_CHANGE_RISK")
        continue

    key = dedup_key(parsed, endpoint_policy)
    if key in seen_keys:
        record_alias(candidate, key)
        continue

    if not budget.allow(parsed):
        record_skip(candidate, "BUDGET_EXHAUSTED")
        continue

    seen_keys.add(key)
    response = request_with_limits(candidate)  # Dùng URL gốc, không phải key.
    record_response(candidate, key, response)

    for link in extract_links(response):
        queue.push(link)
```

Pseudocode chưa xử lý retry, URL có chữ ký, HTTP methods khác GET, redirect, authentication hoặc crawling bằng browser. Khi triển khai, **điểm dừng và lịch sử trạng thái** cần phản ánh lỗi mạng và session hết hạn, thay vì đánh dấu mọi mục trong `seen_keys` là đã kiểm thử thành công.

## 4. Chuẩn hóa URL: thao tác nào tương đối an toàn, thao tác nào rủi ro?

**URL normalization/canonicalization** là việc biến nhiều cách biểu diễn có thể tương đương thành dạng so sánh nhất quán. Không tồn tại một quy tắc “xóa hết khác biệt” đúng cho mọi ứng dụng.

| Thành phần | Cách xử lý thường có ích | Khi nào phải giữ riêng / cần xác minh |
|---|---|---|
| Scheme `http`/`https` | So sánh rõ scheme trong origin | **Không tự gộp** HTTP và HTTPS; cơ chế, cookie và redirect khác nhau |
| Host | So sánh case-insensitive theo chuẩn DNS, xem IDN/punycode | Không đổi `www` thành apex hoặc gộp subdomain nếu chưa được chứng minh |
| Default port | `https://host:443` có thể tương đương `https://host` khi so origin | Giữ phân biệt port không mặc định và những khác biệt do proxy/config |
| Fragment `#...` | Không được gửi trong HTTP request thông thường | **Hash-router của SPA** dùng fragment làm trạng thái điều hướng ở phía browser |
| Path `/a/../b` | Dùng parser/URL resolver chuẩn theo ngữ nghĩa request | Proxy/backend có thể xử lý encoded path và dấu slash khác nhau |
| Case trong path | Giữ nguyên | `/Orders` và `/orders` có thể là hai route khác |
| Trailing slash | Giữ nguyên nếu chưa xác minh redirect/tương đương | `/api/item` và `/api/item/` có thể được xử lý khác |
| Percent encoding | Parse/so sánh thận trọng, không double-decode | `%2F`, `%252F` hoặc encoded delimiters có thể đổi cấu trúc path |
| Query parameter | Chính sách theo endpoint, giữ tham số có nghĩa | Thứ tự, tham số trùng, giá trị rỗng, chữ ký URL có thể mang ngữ nghĩa |

### 4.1. Ví dụ khác chuỗi nhưng cùng HTTP target theo giả định

```text
https://STAGING.example.test:443/products#overview
https://staging.example.test/products
```

Với client HTTP thông thường và **không dùng hash-router**, hai biểu diễn này có thể cùng trỏ tới `/products` trên origin `https://staging.example.test`. Nhưng `#overview` vẫn có thể làm browser đổi giao diện; khi cần bao phủ luồng SPA, phải lưu **trạng thái điều hướng UI** riêng.

### 4.2. Ví dụ nguy hiểm khi “chuẩn hóa quá tay”

```text
/users/123                  ≠ /users/456          (khác tài nguyên và có thể khác quyền)
/api/search?q=alpha         ≠ /api/search?q=beta  (khác input)
/reports?tenant=A           ≠ /reports?tenant=B   (khác phạm vi dữ liệu)
/download?file=a&sig=abc    ≠ /download?file=a&sig=xyz  (khác chữ ký)
/path%2Fpart                ? /path/part          (không tự giả định tương đương)
/orders/                    ? /orders             (cần kiểm tra routing/redirect)
```

Đừng **lowercase toàn bộ URL**, **giải mã percent encoding nhiều lần**, **cắt sạch query** hay **tự chuyển mọi URL sang HTTPS** để tạo khóa. Những thao tác đó có thể làm thay đổi request hoặc làm mất các ca bảo mật quan trọng.

### 4.3. Scope chống vượt mục tiêu quan trọng hơn dedup

Một URL trong trang staging có thể trỏ tới host bên ngoài, địa chỉ nội bộ hoặc endpoint production. URL parser phải xác định **host thật và port**, không kiểm tra bằng chuỗi con kiểu `url.includes("example.test")` vì `staging.example.test.attacker.invalid` không phải host được phép.

Phải xác nhận **origin đúng trong allowlist** và chính sách mạng/redirect; đặc biệt thận trọng với username trong URL, mã hóa host, DNS/proxy và địa chỉ nội bộ. Crawler không được dùng để đi ra ngoài phạm vi chỉ vì URL xuất hiện trong HTML. Khi có redirect, kiểm tra lại **đích sau từng bước chuyển**; không gửi thông tin xác thực qua host ngoài scope.

## 5. Phân loại tham số query trước khi chống trùng

Không phải mọi query parameter đều có cùng vai trò. Mỗi ứng dụng cần một bảng **ý nghĩa tham số theo route**; nếu chưa rõ, mặc định **giữ riêng** và yêu cầu review, thay vì bỏ tham số đó.

| Loại | Ví dụ | Cách quản lý đề xuất |
|---|---|---|
| **Nghiệp vụ/kiểm soát dữ liệu** | `tenant`, `owner`, `status`, `q`, `filter` | Giữ trong khóa; chọn giá trị đại diện theo rủi ro và quyền |
| **Phân trang** | `page`, `offset`, `cursor` | Có giới hạn trang/độ sâu và kiểm tra điểm dừng; không gộp mọi trang |
| **Sắp xếp** | `sort`, `order`, `direction` | Kiểm tra danh sách hợp lệ; giữ một số tổ hợp có giá trị bảo mật |
| **Theo dõi/phân tích** | `utm_source`, `utm_campaign`, `gclid` | Chỉ loại khỏi khóa nếu đã xác minh không ảnh hưởng định tuyến, quyền hay chữ ký |
| **Cache-buster hoặc timestamp** | `_`, `t`, `cacheBust` | Có thể là nhiễu; chỉ bỏ theo policy route cụ thể và kiểm tra source |
| **Session hoặc định danh nhạy cảm** | `sid`, `session`, `token` | Tránh đưa vào URL; không log giá trị; dùng session test và quy trình redaction |
| **Chữ ký và hết hạn** | `sig`, `signature`, `expires` | **Không xóa, không sắp xếp bừa hoặc biến đổi**; việc thay đổi có thể làm chữ ký không hợp lệ |
| **Feature flag / biến thể** | `mode`, `variant`, `locale` | Giữ hoặc lập nhóm có kiểm soát, vì có thể thay đổi code path và ngôn ngữ |

### 5.1. Tham số biến động không nhất thiết vô nghĩa

Ví dụ:

```text
/products?sort=price&_ts=1730000000
/products?sort=price&_ts=1730000001
```

Nếu `_ts` chỉ dùng tránh cache và không tham gia logic/bảo mật, nó có thể được bỏ khỏi **khóa dedup** để tránh tải lặp. Tuy nhiên cần kiểm chứng từ code, tài liệu API hoặc hành vi staging. Một tham số tên `timestamp` khác có thể là **điều kiện chọn dữ liệu** hoặc **thành phần chữ ký**, vì vậy không nên loại trên toàn site theo tên gọi.

### 5.2. Thứ tự query và tham số trùng

```text
/search?tag=red&tag=blue
/search?tag=blue&tag=red
/search?role=user&role=admin
/search?role=admin&role=user
```

Tùy framework, backend có thể dùng giá trị đầu tiên, cuối cùng, danh sách nhiều giá trị hoặc từ chối tham số trùng. Chữ ký request cũng có thể dựa trên một canonical form cụ thể. Do đó **không tự sắp xếp/loại tham số trùng** trên những endpoint chưa được xác minh là *order-insensitive*. Trường hợp tham số lặp thậm chí có thể là một bài test bảo mật riêng về HTTP parameter pollution.

### 5.3. Giá trị có entropy cao

Session ID, UUID, nonce, timestamp và token có thể tạo hàng nghìn URL gần giống. Một chuỗi ngẫu nhiên dài **không đủ để kết luận nó vô nghĩa**. Cần hỏi: nó là **khóa quyền truy cập**, cursor phân trang, tham số chọn bản ghi, cache-buster hay token chống CSRF? Mỗi loại đòi hỏi chính sách crawl khác nhau.

**Đừng ghi raw token vào danh sách duplicate URLs.** Trong báo cáo nên lưu tên trường, route, nhãn phân loại và định danh đã làm sạch; nếu cần đối chiếu hai token có giống nhau không, dùng cơ chế kiểm soát dữ liệu phù hợp chính sách bảo mật nội bộ, không công bố giá trị gốc.

## 6. Xây khóa dedup theo mục đích và phạm vi đã xác minh

Một cấu trúc hợp lý của **khóa tải lại tài liệu** có thể gồm:

```text
dedup_key = (
  request_method,
  normalized_origin,
  path_without_unnecessary_changes,
  retained_query_pairs,
  session_scope_or_role_if_relevant,
  representative_state_class
)
```

**Không nhét body hay cookie thô vào khóa để lưu ra artifact**; nếu đang đánh giá request POST/PUT, cần một mô hình request riêng và kiểm soát dữ liệu nhạy cảm. Với traditional spider khám phá GET, khóa URL đơn giản thường đủ cho vòng lặp fetch, nhưng **không đủ đại diện cho mọi trường hợp API hoặc phân quyền**.

### 6.1. Ví dụ Python: tạo khóa, không sửa URL gửi đi

Đoạn code dùng **thư viện chuẩn Python** để minh họa chính sách *từng endpoint*. Nó không tải tài nguyên, không ghi log token và không thay đổi URL gốc. Ví dụ giới hạn ở HTTPS, host staging đã phê duyệt và request GET.

```python
from urllib.parse import urlsplit, parse_qsl

# Cấu hình minh họa: chỉ route này đã được review để bỏ tham số đo lường.
IGNORABLE_PARAMS_BY_PATH = {
    "/products": {"utm_source", "utm_campaign"},
}

# Chỉ dùng khi đã kiểm tra backend không phụ thuộc thứ tự query.
ORDER_INSENSITIVE_PATHS = {"/products"}
ALLOWED_ORIGINS = {("https", "staging.example.test", 443)}


def canonical_fetch_key(raw_url: str, role: str):
    parts = urlsplit(raw_url)
    if parts.username is not None or parts.password is not None:
        raise ValueError("URL có userinfo không được phép")

    scheme = parts.scheme.lower()
    host = parts.hostname  # urllib.parse chuẩn hóa hostname thành chữ thường.
    if host is None:
        raise ValueError("URL thiếu hostname")

    # Truy cập .port có thể gây ValueError nếu port sai định dạng.
    port = parts.port or (443 if scheme == "https" else None)
    origin = (scheme, host, port)
    if origin not in ALLOWED_ORIGINS:
        raise ValueError("URL ngoài origin được phép")

    path = parts.path or "/"
    pairs = parse_qsl(parts.query, keep_blank_values=True)

    # Chỉ bỏ các trường đã được review trên path cụ thể.
    noise = IGNORABLE_PARAMS_BY_PATH.get(path, set())
    if any(k in {"sig", "signature", "token", "sid"} for k, _ in pairs):
        # Không chuẩn hóa query nhạy cảm/đã ký bằng policy đơn giản này.
        raise ValueError("Cần quy trình riêng cho URL có chữ ký/credential")

    retained = [(k, v) for k, v in pairs if k not in noise]

    # Nếu chưa biết ngữ nghĩa thứ tự, giữ nguyên thứ tự và bản ghi trùng.
    if path in ORDER_INSENSITIVE_PATHS:
        retained = sorted(retained)

    return ("GET", origin, path, tuple(retained), role)


u1 = "https://staging.example.test/products?page=1&utm_source=ci"
u2 = "https://staging.example.test/products?utm_source=mail&page=1"
assert canonical_fetch_key(u1, "anonymous") == canonical_fetch_key(
    u2, "anonymous"
)
assert canonical_fetch_key(u1, "customer-a") != canonical_fetch_key(
    u1, "anonymous"
)
```

Điều kiện quan trọng:

- `IGNORABLE_PARAMS_BY_PATH` và `ORDER_INSENSITIVE_PATHS` phải được **review theo route**. Đừng áp dụng toàn bộ domain chỉ vì một endpoint hoạt động đúng.
- `parse_qsl` là parser minh họa; nó có thể diễn giải encoding theo quy tắc URL form. **Không dùng khóa đã parse rồi serialize lại làm URL thực gửi đi**, đặc biệt với chữ ký và các query encoding đặc thù.
- `role` chỉ là nhãn ngữ cảnh kiểm thử, **không phải credential**. Nếu hai người cùng role nhưng quyền sở hữu khác nhau, test BOLA vẫn cần phân biệt tài khoản và tài nguyên.
- `urlsplit`/`hostname` chưa thay thế đầy đủ kiểm tra **redirect, DNS, proxy, địa chỉ IP và chính sách mạng**. Crawler thực tế phải kiểm tra mục tiêu mạng trước khi gửi request và sau mỗi redirect.
- Ví dụ không xử lý toàn bộ trường hợp fragment SPA, encoded path đặc biệt, retry, HTTP method khác GET hoặc body. Chỉ dùng nó như **mẫu thảo luận khóa chống trùng**, không xem là implementation crawler production.

### 6.2. Kiểm tra cặp URL dương tính và âm tính

Một test policy phải có cả **“nên gộp”** và **“không được gộp”**:

| Cặp URL | Kỳ vọng đối với policy ví dụ | Lý do |
|---|---|---|
| `/products?page=1&utm_source=ci` và `/products?utm_source=mail&page=1` | **Gộp** | `utm_source` đã được review là nhiễu trên `/products` |
| `/products?page=1` và `/products?page=2` | **Giữ riêng** | Trang có thể khác sản phẩm hoặc điểm nhập |
| `/products?sort=price` và `/products?sort=name` | **Giữ riêng** | Thay đổi thứ tự hiển thị và nhánh xử lý |
| `/reports?tenant=A` và `/reports?tenant=B` | **Giữ riêng** | Khác phạm vi dữ liệu/quyền |
| `/orders/order-a` và `/orders/order-b` | **Giữ riêng** ở fetch/test; có thể cùng route pattern | Khác tài nguyên; quan trọng cho BOLA |
| `/download?sig=...` với hai chữ ký khác nhau | **Chuyển review riêng** | Không được tự xóa hoặc chuẩn hóa chữ ký |
| `/search?tag=a&tag=b` so với `tag=b&tag=a` | **Giữ riêng mặc định** | Thứ tự và tham số lặp có thể có nghĩa |

Việc policy có **đơn vị test** giúp thay đổi cấu hình một cách có kiểm soát. Nếu một rule mới tăng mạnh số URL bị gộp, cần so sánh với endpoint inventory và các kịch bản bảo mật trước khi chấp nhận.

## 7. Nhận diện bẫy crawler (crawl traps)

*Crawl trap* là cấu trúc liên kết/trạng thái khiến crawler liên tục tạo mục mới hoặc đi lặp không hữu ích, làm tăng tải, thời gian và che khuất bề mặt quan trọng. Không phải bẫy nào cũng do tấn công; nhiều bẫy chỉ là chức năng hợp lệ của ứng dụng.

| Dạng bẫy | Ví dụ | Tín hiệu quan sát | Biện pháp giới hạn |
|---|---|---|---|
| **Lịch vô hạn** | `/calendar?month=2027-01` rồi tăng mãi | Mỗi trang lại sinh tháng mới | Khoảng ngày đã phê duyệt, page/depth budget |
| **Phân trang không có điểm dừng** | `?page=1,2,3,...` | Trang rỗng nhưng vẫn có link Next | Giới hạn số trang và xác minh stop condition |
| **Bộ lọc tổ hợp** | `?color=...&size=...&brand=...` | Số URL tăng theo tích các lựa chọn | Pairwise/representative values theo risk |
| **Tìm kiếm tự do** | `/search?q=...` | Mỗi giá trị tạo URL mới | Tập query thử cố định, không mở rộng từ kết quả vô hạn |
| **Session/token trong URL** | `?sid=random` | Mỗi lần request sinh giá trị mới | Dùng cookie/session test; không log secret; chính sách riêng |
| **Timestamp/cache-buster** | `?_ts=...` | Nội dung giống nhưng URL đổi liên tục | Bỏ khỏi key chỉ sau khi review |
| **Redirect loop** | `/a → /b → /a` | Chuỗi redirect lặp | Giới hạn redirect và nhận diện chu trình |
| **Path động vô hạn** | `/item/next/next/...` | Độ sâu path tăng đều | Giới hạn depth và quy tắc route |
| **Liên kết ngoài domain** | Staging trỏ payment/CDN | Frontier mở rộng sang hệ thống ngoài | Allowlist origin và chặn sau redirect |
| **Hash-router/SPA** | `/#/orders?page=...` | Nhiều trạng thái UI | Quản lý state trong browser crawler, không coi fragment là HTTP target mới |

### 7.1. Ví dụ bẫy tổ hợp

Một trang có **8 màu × 6 kích cỡ × 10 thương hiệu × 20 trang** có thể tạo:

\[
8 \times 6 \times 10 \times 20 = 9{,}600
\]

biến thể URL chỉ trong một loại route, chưa tính thứ tự tham số và giá trị tracking. Không nhất thiết gửi 9.600 request để có hiểu biết về nguy cơ SQL Injection, XSS hoặc kiểm tra quyền. Hãy giữ các **điểm biên, giá trị không hợp lệ, tổ hợp có ý nghĩa bảo mật và kết quả đặc biệt**, thay vì khảo sát toàn bộ tích Descartes.

### 7.2. Phân biệt bẫy với tính năng thật

Phân trang và lịch là tính năng hợp lệ. Nếu crawler cắt toàn bộ `page` hoặc `month`, nó có thể bỏ lỡ lỗi chỉ xuất hiện tại trang xa, quyền truy cập theo tháng hoặc boundary condition. Chính sách nên nói: **kiểm tra một số biến thể đại diện rồi dừng theo budget**, không nói “tham số này không tồn tại”.

## 8. Phát hiện bẫy bằng số đo và hành vi

Có thể theo dõi một số dấu hiệu ngay trong run, không đợi hàng nghìn request:

| Chỉ số | Cách tính/quan sát | Khi nào đáng điều tra |
|---|---|---|
| **Raw-to-key ratio** | Số URL thô / số khóa dedup | Tăng mạnh: nhiều biến thể hoặc tham số nhiễu |
| **New-route rate** | Route pattern mới / số request gần nhất | Tiếp tục crawl nhiều nhưng gần như không tìm route mới |
| **Queue growth** | Số URL thêm vào frontier so với URL xử lý | Hàng đợi tăng nhanh hoặc không ổn định |
| **Repeated content** | Nội dung sau chuẩn hóa có vẻ trùng | Nhiều URL khác nhau trả kết quả gần giống nhau |
| **Redirect/auth error rate** | Tỷ lệ `3xx`, `401`, `403` | Mất session, redirect loop hoặc sai scope |
| **Rate limit/server errors** | `429`, `5xx` và timeout | Nguy cơ quá tải; cần giảm tốc độ/dừng |
| **High-variation parameter** | Một key có nhiều giá trị thay đổi nhanh | Timestamp, session, cursor hoặc biến thể có nghĩa |
| **Increasing path depth** | Đường dẫn có thêm segment liên tục | Vòng lặp path hoặc cấu trúc điều hướng bất thường |

Không có một ngưỡng số học đúng cho mọi ứng dụng. Ví dụ, một catalog lớn có thể có nhiều trang sản phẩm hợp lệ, còn một ứng dụng ngân hàng có vài endpoint nhưng yêu cầu kiểm thử rất sâu. Chọn **ngưỡng dựa trên baseline, ngân sách và phân loại endpoint**, không tự áp một tỷ lệ cố định làm tiêu chí PASS/FAIL.

**Content similarity** chỉ là tín hiệu: phản hồi có nonce CSRF, thời gian, ID ngẫu nhiên hoặc thông tin cá nhân giả khác nhau có thể làm hash khác dù cấu trúc giống nhau. Ngược lại, hai trang có cùng HTML shell SPA có thể tải **dữ liệu API khác nhau**, nên cùng hash không có nghĩa cùng bề mặt bảo mật.

## 9. Hạn chế ngân sách theo nguồn và mức độ ưu tiên

Thay vì một giới hạn “crawl tối đa 1 triệu URL”, nên đặt nhiều giới hạn phối hợp:

- **Global request/time budget:** số request, thời gian và tải tối đa cho toàn run.
- **Per-origin/per-path budget:** một route phân trang không tiêu hết ngân sách của các route khác.
- **Depth and redirect limit:** giới hạn độ sâu và số redirect.
- **Concurrency/rate limit:** tránh làm nghẽn dịch vụ, tôn trọng `429` và tín hiệu quá tải.
- **Parameter variation budget:** giới hạn số giá trị khác nhau của `page`, `month`, `sort`, `q`.
- **Role/session budget:** tách lượt crawl cho public, customer và admin test; không dùng chung credential.
- **Coverage priority:** ưu tiên các endpoint có dữ liệu nhạy cảm, role/tenant, state-changing action hoặc input quan trọng.

```mermaid
flowchart LR
    A["Frontier có nhiều URL"] --> B["Phân loại theo route, role, tham số"]
    B --> C["Ngân sách toàn run"]
    C --> D["Ngân sách theo route/biến thể"]
    D --> E{"Có ý nghĩa bảo mật và còn quota?"}
    E -- "Có" --> F["Crawl trong scope"]
    E -- "Không" --> G["Ghi skipped/review"]
    F --> H["Ghi coverage và bẫy"]
    H --> B
```

### 9.1. Không bỏ qua trạng thái và phương thức HTTP

Một endpoint `GET /orders/{id}` có thể chỉ đọc, nhưng cũng có hệ thống cũ dùng GET để xóa dữ liệu. Với `POST/PUT/DELETE` hoặc form, nguy cơ thay đổi trạng thái thường rõ hơn. **Crawler truyền thống không mặc nhiên “chỉ đọc”**: cả GET có thể có side effect nếu ứng dụng thiết kế sai, và công cụ có thể gửi form tùy cấu hình.

Trước khi quét, loại khỏi phạm vi các chức năng có tác dụng phá hủy, gửi email/SMS thật, thanh toán hoặc thay đổi mật khẩu; dùng staging cô lập, dữ liệu tổng hợp và cơ chế reset. Không tăng ngân sách chỉ để “bao phủ đủ” khi có dấu hiệu thay đổi trạng thái trái phép.

### 9.2. Lựa chọn giá trị đại diện có chủ đích

| Tham số | Giá trị mẫu | Mục tiêu |
|---|---|---|
| `page` | 1, 2, trang cuối đã biết, trang quá giới hạn | Phát hiện phân trang và xử lý giới hạn |
| `sort` | name, price, giá trị không hợp lệ | Xem allowlist và phản hồi lỗi |
| `status` | created, paid, cancelled, unknown | Phủ nhánh nghiệp vụ |
| `q` | từ khóa giả, chuỗi trống, chuỗi dài hợp lệ | Validation và phản hồi tìm kiếm |
| `tenant` | tenant-blue, tenant-red theo tài khoản thử | Kiểm tra ranh giới dữ liệu qua test riêng |
| `cursor` | Giá trị do API staging cấp trong phiên thử | Kiểm tra phân trang có trạng thái; không đoán token thật |

Các giá trị bất thường phải được kiểm tra theo chính sách và môi trường được phép. Một crawler dùng để discovery không cần phát sinh payload tấn công hoặc thử vô hạn giá trị; kiểm thử injection/authorization là giai đoạn riêng có kế hoạch và giới hạn.

## 10. Session, role và quyền truy cập trong khóa chống trùng

**Một URL có thể cho kết quả khác nhau tùy session.** Nếu crawler lưu `/orders` là “đã thăm” khi chưa đăng nhập rồi dùng cùng khóa cho một phiên customer, nó có thể bỏ qua trang đơn hàng thật sau login.

```text
GET /orders  | anonymous   -> 302 /login
GET /orders  | customer-a  -> 200 danh sách của A
GET /orders  | customer-b  -> 200 danh sách của B
GET /orders  | admin-test  -> có thể là giao diện quản trị khác
```

Những lượt này **không được gộp thành một bằng chứng coverage duy nhất**. Thực hành phù hợp:

1. Tạo context riêng cho từng role/tenant được kiểm thử.
2. Kiểm tra phiên hợp lệ bằng request xác thực trước khi spider.
3. Ghi rõ request mất phiên, bị redirect login hoặc bị từ chối, không tính là crawl thành công nội dung.
4. Không chia sẻ session token giữa job hoặc account.
5. Với BOLA/IDOR, chạy **bài test cross-owner** có tài khoản A và dữ liệu B; spider không tự suy ra quyền chỉ từ các link xuất hiện.

Cookie, `Authorization` và token **không nên được dùng làm chuỗi key hiển thị trong báo cáo**. Thay bằng nhãn test context như `customer-a/tenant-blue`; những nhãn này chỉ đại diện phạm vi kiểm thử, không phải giá trị credential.

## 11. Bẫy redirect, signed URL và nguồn ngoài scope

Các tình huống dễ làm dedup hoặc scope sai:

### 11.1. Redirect loop và đổi host

```text
GET /old          -> 302 /new
GET /new          -> 302 /old
GET /checkout     -> 302 https://payment.example.invalid/...
```

Crawler cần giới hạn redirect, phát hiện chu trình và **kiểm tra host đích trước khi tự theo**. Không đưa cookie/token staging sang host bên ngoài. Nếu URL thanh toán nằm ngoài phạm vi, ghi `OUT_OF_SCOPE_REDIRECT` và dừng; không tự mở rộng quyền kiểm thử.

### 11.2. URL có chữ ký

```text
/download?file=report-a&expires=...&sig=...
```

Thay đổi thứ tự, cách encoding, trường `expires` hoặc `sig` có thể làm chữ ký không hợp lệ. Chữ ký có thể là **quyền truy cập tạm thời**; lưu raw URL vào báo cáo là rủi ro. Nên dùng fixture/signed URL **chỉ dành cho môi trường thử**, giới hạn thời gian sống và chính sách riêng cho việc trích xuất bằng chứng. Không gộp các signed URL chỉ vì cùng `file` mà không hiểu cơ chế ủy quyền.

### 11.3. Địa chỉ nằm trong tài liệu không đồng nghĩa được phép truy cập

Ngay cả khi trang staging trả `href` tới một domain thứ ba, địa chỉ nội bộ hoặc URL redirect, crawler chỉ được phép theo **đúng scope phê duyệt**. Kiểm tra ở cấp URL và, khi hệ thống yêu cầu, cấp mạng sau DNS resolution. Đây là kiểm soát an toàn vận hành, không chỉ tối ưu hiệu năng.

## 12. Thực hành với OWASP ZAP Spider

**OWASP ZAP** hỗ trợ **Traditional Spider** để khám phá liên kết/URL và có thêm cách khám phá dựa trên browser/AJAX tùy phiên bản. Trong ZAP, phần kiểm soát trùng và bẫy liên quan tới **context, include/exclude, depth, giới hạn spider, session và phạm vi các URL seed**. Tên option và khả năng cụ thể có thể đổi theo phiên bản; xác nhận trong phiên bản đang dùng.

### 12.1. Chuẩn bị chính sách trước khi chạy

| Kiểm soát | Cấu hình/đầu việc | Lý do |
|---|---|---|
| **Target** | Chỉ `https://staging.example.test` thuộc quyền kiểm thử | Không đánh nhầm production hoặc bên thứ ba |
| **Include / exclude scope** | Include route cần kiểm tra; exclude logout, reset, xóa/thanh toán | Chặn side effect ngoài mục tiêu |
| **Seed list** | `/`, `/products`, `/help` và route có login nếu cho phép | Tránh thiếu những vùng không liên kết |
| **Authentication context** | Account tổng hợp theo role | Giữ phân biệt coverage công khai và sau login |
| **Spider limits** | Max depth, child URLs, thời gian, request/rate theo policy | Ngăn lịch/phân trang/query làm quá tải |
| **Query policy** | Tham số nào giữ, bỏ hoặc cần review | Không làm mất bề mặt quan trọng |
| **Report security** | Che URL chứa token/cookie; giới hạn artifact | Tránh lộ credential và dữ liệu thử nhạy cảm |
| **Stop conditions** | `429`, nhiều `5xx`, redirect loop, mất session | Dừng trước khi gây tác động xấu |

Khi áp dụng biểu thức chính quy để exclude, phải kiểm tra kỹ **ranh giới host/path**. Ví dụ một rule exclude `/orders/delete` không tự bảo vệ trước những route có side effect khác; việc loại path là biện pháp bổ trợ cho **scope đã duyệt và staging an toàn**.

### 12.2. Ví dụ chạy ZAP Baseline trên staging

Lệnh sau **minh họa** một baseline run trong Docker, dùng URL không phải dịch vụ thật. Thư mục hiện tại phải có quyền ghi report và Docker host phải truy cập được staging:

```bash
docker run --rm \
  -v "$PWD:/zap/wrk/:rw" \
  ghcr.io/zaproxy/zaproxy:stable \
  zap-baseline.py \
  -t https://staging.example.test \
  -m 2 \
  -r zap-baseline.html \
  -J zap-baseline.json
```

Ở ZAP Baseline, `-m 2` là thời lượng spider minh họa tính bằng phút; hãy kiểm tra ý nghĩa tùy phiên bản script. Baseline có thể dùng traditional spider để thu URL và **passive scan** trên các response. Nó **không thay thế** kiểm thử API có account, AJAX spider hoặc active scan đã được phê duyệt. Việc spider gửi request vẫn có rủi ro side effect trên endpoint GET thiết kế không chuẩn.

Lệnh minh họa **không có context xác thực hoặc exclude path**; chỉ dùng khi **toàn bộ nội dung có thể tiếp cận từ seed đã được xác nhận an toàn để spider**. Với ứng dụng có path nguy hiểm, phải **cấu hình context/exclude trước hoặc dùng workflow có kiểm soát phù hợp**, không chạy nguyên lệnh rồi trông chờ crawler tự nhận diện chức năng phá hủy.

**Không mặc định rằng ZAP đã tự loại mọi query nhiễu hoặc tự xử lý signed URL theo chính sách của nhóm.** Cần đọc cấu hình đã dùng, thử trên fixture, xem Sites/History và xác minh các URL bị bỏ qua. Nếu cần điều khiển tinh vi, sử dụng scope, seed, discovery inventory và các tiện ích/script được tổ chức quản lý theo khả năng ZAP phiên bản hiện tại.

### 12.3. Kết hợp traditional và AJAX spider khi cần

Traditional spider chủ yếu theo liên kết và response HTML. Một **SPA** có thể chỉ sinh đường dẫn khi JavaScript chạy hoặc người dùng click. Khi đó URL quá ít không nhất thiết là do dedup quá mạnh; có thể là **thiếu browser crawling**. Bổ sung AJAX Spider/browser E2E và OpenAPI/API test collection được phép, rồi đối chiếu kết quả theo **method + route pattern + role**.

## 13. Đối chiếu với SAST để giảm bỏ sót route và điểm nhập

**Semgrep** và **CodeQL** không thay thế crawler, nhưng có thể hỗ trợ nhóm DevSecOps rà soát source code:

- Xác định controller/router có các route chưa được spider tìm thấy.
- Tìm điểm lấy input như `@RequestParam`, `@RequestBody` hoặc `req.query`, để thiết kế bộ giá trị đại diện.
- Review code tạo link phân trang, cursor, redirect và signed URL, giúp quyết định tham số nào là nhiễu/thực chất.
- Tìm anti-pattern có thể gây side effect qua GET và chức năng thiếu kiểm tra quyền.
- Xác minh nguồn–sink trên những endpoint đã khám phá mà DAST chưa hiểu logic nội bộ.

Ví dụ Spring controller:

```java
@RestController
@RequestMapping("/api/orders")
class OrderController {
    @GetMapping
    List<OrderDto> list(@RequestParam(defaultValue = "1") int page) {
        return orderService.listVisibleOrders(page);
    }

    @GetMapping("/{id}")
    OrderDto detail(@PathVariable String id) {
        return orderService.getVisibleOrder(id);
    }
}
```

SAST có thể cho thấy hai route `GET /api/orders` và `GET /api/orders/{id}`, trong khi traditional spider chỉ thấy `/orders` của giao diện hoặc không thấy API nào. Điều đó là tín hiệu cần **bổ sung inventory/OpenAPI và integration test**, không đủ để kết luận route thực tế có tồn tại trên staging (còn phụ thuộc build/config). Ngược lại, các URL do proxy hoặc service khác sinh ra có thể không có trong repository đang quét.

### 13.1. Cách đưa phát hiện vào kế hoạch

| Nguồn | Bằng chứng | Hành động phù hợp |
|---|---|---|
| ZAP Spider | URL và response đã thấy | Ghi coverage, status, route pattern |
| OpenAPI / API inventory | Endpoint/method dự kiến | So sánh route chưa được thử |
| Semgrep | Vị trí pattern và API nhạy cảm | Review mã, tạo ca test theo đầu vào |
| CodeQL | Đường data/control flow nếu query hỗ trợ | Review source–sink, điều kiện và model |
| Integration test | Behavior trên bản staging | Xác nhận quyền, validation và trạng thái dữ liệu |
| AJAX/browser crawler | URL/hành động sau JS | Bổ sung bề mặt SPA bị traditional spider bỏ sót |

Đừng dùng SAST “không có cảnh báo” để tuyên bố URL crawling đầy đủ; đừng dùng DAST “0 findings” để kết luận source code không có lỗ hổng.

## 14. Đo coverage và hiệu quả chống trùng

Một báo cáo có ích cần nhiều mẫu số, thay vì một con số “URL đã quét”.

### 14.1. Các công thức minh họa

\[
\text{Dedup ratio} = 1 - \frac{\text{số khóa fetch duy nhất}}{\text{số URL thô trong frontier}}
\]

\[
\text{Route coverage} = \frac{\text{số route bắt buộc đã kiểm tra theo tiêu chí}}{\text{tổng route bắt buộc trong inventory}}
\]

\[
\text{Auth coverage}_{role} = \frac{\text{số route cần role đã thử với session hợp lệ}}{\text{tổng route trong phạm vi role}}
\]

**Ví dụ minh họa**, frontier nhận 240 URL thô, sau chính sách dedup còn 100 khóa fetch duy nhất:

\[
\text{Dedup ratio} = 1 - 100/240 \approx 58.3\%
\]

Nếu inventory có 20 route GET bắt buộc và chỉ 12 route đã có request + response hợp lệ trên bản staging:

\[
\text{Route coverage} = 12/20 = 60\%
\]

**58,3%** cho biết mức độ loại trùng theo **chính sách khóa đã chọn**, không tự đánh giá chính sách đúng hay sai. **60%** là mức bao phủ route theo inventory xác định, **không phải 60% lỗ hổng đã tìm thấy hoặc 60% mức độ an toàn**.

### 14.2. Cần phân biệt trạng thái discovery

| Trạng thái | Ý nghĩa | Có tính là đạt coverage chức năng? |
|---|---|---|
| `FETCHED_2XX_HTML` | Đã nhận tài liệu mong đợi | Có thể, nếu khớp điều kiện test |
| `REDIRECT_LOGIN` | Chưa vào vùng cần phiên | Không cho coverage vùng đăng nhập |
| `UNAUTHORIZED_401_403` | Không được truy cập trong context hiện tại | Có bằng chứng về từ chối, không phải coverage nội dung |
| `SKIPPED_DUPLICATE` | Gộp vào khóa đại diện | Chỉ có thể kế thừa coverage nếu policy tương đương đã được kiểm chứng |
| `SKIPPED_OUT_OF_SCOPE` | Không thuộc quyền kiểm thử | Không tính vào mẫu số trong phạm vi đã duyệt |
| `SKIPPED_TRAP_BUDGET` | Dừng do bẫy hoặc giới hạn | **Chưa bao phủ**, cần ghi trade-off |
| `FETCH_ERROR` | Lỗi DNS/TLS/timeout/`5xx` | `BLOCKED/INCOMPLETE` tùy chính sách |
| `NEEDS_MANUAL_REVIEW` | Query/signed URL không thể gộp chắc chắn | Không tự tính là PASS |

Các nhãn là **quy ước nội bộ minh họa**, không phải các mã trạng thái mặc định của ZAP.

## 15. Xử lý cảnh báo sai và bỏ sót do chính sách dedup

### 15.1. False positive: URL khác nhưng không mở thêm bề mặt

Crawler phát hiện hàng trăm link khác nhau chỉ bởi `utm_source`. Nếu đã chứng minh trên `/products` rằng đây chỉ là metadata theo dõi và không ảnh hưởng server, chúng có thể là **trùng cho mục tiêu fetch**. Cần ghi: route, lý do loại param, cách kiểm chứng và phiên bản policy. Không cần thử mọi giá trị tracking như một test case.

### 15.2. False negative: gộp mất biến thể có tác động bảo mật

Nếu policy xóa mọi `tenant`, `role` hoặc `status`, scanner có thể **không thử** nhánh phân quyền hoặc trạng thái nghiệp vụ quan trọng. Ví dụ hai URL `/reports?tenant=blue` và `/reports?tenant=red` có thể chỉ khác một tham số, nhưng lại là **hai ranh giới tin cậy cần kiểm tra**. Gộp chúng vì “cùng path” là sai mục tiêu.

### 15.3. Khóa giống nhau nhưng nội dung khác vì phiên

Một session `anonymous` nhận redirect login, trong khi `customer-a` nhận trang đơn hàng. Nếu khóa dedup không chứa **test context/role**, kết quả có thể bị ghi nhận sai là đã phủ. Chỉ cần thay role context không bảo đảm kiểm tra đủ BOLA; cần **test hai user và hai tài nguyên**.

### 15.4. Không tái hiện không đủ để đóng cảnh báo

Nếu ZAP không tìm một route có trong mã hoặc inventory, nguyên nhân có thể là scope, session, seed, JavaScript, budget hoặc môi trường; không tự gọi route đó “không tồn tại”. Hãy phân loại `NEEDS_REVIEW/BLOCKED` kèm điều kiện còn thiếu, bổ sung test phù hợp rồi đánh giá lại.

## 16. Đưa chính sách crawler vào CI/CD

Một pipeline có thể bố trí các bước để **phát hiện khoảng trống coverage mà không đẩy công cụ vào bẫy**:

```mermaid
flowchart TD
    A["Commit / pull request"] --> B["SAST Semgrep/CodeQL + test"]
    B --> C["Build và deploy staging có synthetic data"]
    C --> D["Kiểm tra origin, scope, auth, ngân sách"]
    D --> E["ZAP Traditional Spider / browser test theo kế hoạch"]
    E --> F["Dedup & trap metrics + request log đã redact"]
    F --> G["Đối chiếu route + method + role inventory"]
    G --> H{"Đủ coverage bắt buộc?"}
    H -- "Không" --> I["Review skip reasons, thêm seed/API/E2E test"]
    I --> E
    H -- "Có" --> J["DAST/passive checks và test bảo mật mục tiêu"]
    J --> K["Triage findings và evidence"]
    K --> L["Security release decision"]
```

| Stage | Tiêu chí kiểm tra | Nếu không đạt |
|---|---|---|
| **Preflight** | Origin staging hợp lệ, exclude path, session và reset fixture sẵn sàng | **BLOCKED**: không gửi request |
| **Discovery** | Hoàn tất trong budget, không vượt scope, không gây side effect | Dừng, lưu nguyên nhân, phân loại **INCOMPLETE** |
| **Dedup validation** | Test cặp URL “nên gộp/không được gộp” đạt | Chặn thay đổi policy làm mất route quan trọng |
| **Coverage** | Các route/method/role bắt buộc có bằng chứng phù hợp | Bổ sung crawler/browser/API test; không tính PASS tự động |
| **Security verification** | Các ca authz, validation, injection đã chọn chạy với dữ liệu thử | Triage và sửa lỗi đã xác minh |
| **Release gate** | Không còn lỗi thuộc mức chặn, khoảng trống được xử lý/chấp nhận theo policy | **FAIL/NEEDS_REVIEW/BLOCKED** có owner và thời hạn |

### 16.1. Tránh “pipeline xanh giả”

Đảm bảo job không báo thành công chỉ vì ZAP thoát với mã không lỗi hoặc đã tạo file HTML. Nếu không vào được vùng đăng nhập, nếu crawler chỉ duyệt 5 URL vì scope quá hẹp, hay nếu timeout trước route bắt buộc, cần ghi **coverage không đạt**. Một run `0 alerts` không chứng minh `0 vulnerabilities`.

### 16.2. Lưu bằng chứng không làm rò dữ liệu

Nên lưu `commit SHA`, build/image digest, phiên bản ZAP, phiên bản dedup policy, seed URLs, allowed/excluded paths, ngân sách, các nhãn role, danh sách route/HTTP status được làm sạch, các trường tham số bị bỏ và lý do, coverage theo inventory, và job status. **Không lưu raw signed URLs, session cookies, Authorization headers, token hoặc dữ liệu cá nhân thực** vào artifact phổ biến của CI.

Nếu chấp nhận ngoại lệ cho một route chưa bao phủ, ghi rõ **owner, lý do, phương án bù trừ, phạm vi và ngày hết hạn**. Không dùng ngoại lệ vô thời hạn để giấu bẫy crawler hoặc URL nhạy cảm.

## 17. Bài thực hành: thiết kế khóa gộp và kế hoạch crawl

Một nhóm chạy Traditional Spider trên staging và nhận các URL:

```text
A. /products?page=1&utm_source=ci
B. /products?utm_source=mail&page=1
C. /products?page=2
D. /products?page=2&sort=price
E. /products?page=2&sort=name
F. /calendar?month=2027-01
G. /calendar?month=2027-02
H. /calendar?month=2035-10
I. /orders/order-a
J. /orders/order-b
K. /download?file=report-a&expires=...&sig=...
L. /search?tag=red&tag=blue
M. /search?tag=blue&tag=red
```

Nhóm biết thêm:

- Trên `/products`, `utm_source` đã được xác minh chỉ dùng đo lường; thứ tự query không ảnh hưởng kết quả. Các tham số khác chưa có chính sách bỏ.
- Trang `/calendar` tạo link tháng trước/sau không giới hạn.
- `order-a` thuộc `customer-a` và `order-b` thuộc `customer-b`.
- `/download` là URL ký ngắn hạn; `sig` không được log hoặc chỉnh sửa.
- Backend của `/search` chưa được xác minh cách xử lý tham số `tag` lặp.

### 17.1. Nhiệm vụ

1. Chọn những URL có thể **gộp ở mức fetch key** với bằng chứng hiện có. Vì sao?
2. Chỉ ra các cặp **không được gộp** do tham số có nghĩa hoặc chưa rõ ngữ nghĩa.
3. Đề xuất giới hạn riêng cho `/calendar` sao cho vừa có ca đại diện vừa không duyệt vô hạn.
4. Giải thích tại sao `I` và `J` cần giữ riêng khi kiểm thử phân quyền, dù có thể cùng route pattern `/orders/{id}`.
5. Đề xuất cách xử lý `K` mà không đưa chữ ký vào log hoặc làm sai URL.
6. Quy định khi nào `L` và `M` có thể gộp, và nếu chưa biết thì nên làm gì.
7. Viết ít nhất ba tiêu chí CI theo dạng **Given–When–Then** hoặc bảng PASS/FAIL/BLOCKED.

### 17.2. Gợi ý lời giải

- **A/B:** có thể gộp theo **policy của riêng `/products`**; giữ URL gốc làm yêu cầu fetch đại diện, không build URL mới từ khóa.
- **C/D/E:** giữ các giá trị `page` và `sort` có ý nghĩa; có thể chọn mẫu đại diện để tiết kiệm budget nhưng **phải ghi các nhánh chưa thử**.
- **F/G/H:** không duyệt mọi tháng; chọn tháng hiện tại theo fixture test, tháng lân cận và một trường hợp biên đã phê duyệt, rồi dừng theo ngân sách. Không tự khẳng định các tháng ngoài mẫu vô nghĩa.
- **I/J:** khác tài nguyên/chủ sở hữu; test owner và cross-owner bắt buộc cho chính sách phân quyền.
- **K:** chuyển quy trình cho URL ký của staging, giữ nguyên ý nghĩa chữ ký khi gửi request, **không lưu raw query**; không dùng rule bỏ `expires`/`sig`.
- **L/M:** giữ riêng mặc định cho tới khi có bằng chứng backend xử lý thứ tự tham số lặp không khác nhau; đây cũng có thể là ca test HTTP parameter pollution phù hợp.

Ví dụ acceptance criteria:

```gherkin
Feature: Kiểm soát URL trong discovery staging

  Scenario: Gộp đúng tham số tracking được phê duyệt
    Given route /products có policy bỏ utm_source khỏi fetch key
    When crawler nhận URL A và URL B
    Then chúng cùng một fetch key
    And báo cáo ghi cả hai URL nguồn dưới dạng đã làm sạch

  Scenario: Giữ ranh giới giữa hai chủ sở hữu
    Given order-a thuộc customer-a và order-b thuộc customer-b
    When tạo kế hoạch kiểm thử GET /orders/{id}
    Then có ca owner và cross-owner riêng biệt
    And không dùng một URL đại diện thay cho cả hai phép kiểm

  Scenario: Bẫy lịch vượt ngân sách
    Given calendar liên tục sinh tháng tiếp theo
    When số biến thể vượt giới hạn đã phê duyệt
    Then crawler dừng theo chính sách
    And ghi lý do SKIPPED_TRAP_BUDGET
    And trạng thái phần chưa kiểm tra không được tính PASS
```

## 18. Checklist thực hành

- [ ] Đã xác định phạm vi **origin/path/method/role** và môi trường staging được phép.
- [ ] Có endpoint inventory và phân biệt URL thô, fetch key, route pattern, test case.
- [ ] Chính sách chuẩn hóa **không** tự lower-case path, xóa query hoặc double-decode.
- [ ] Tham số được phân loại theo từng route: nghiệp vụ, pagination, tracking, token, chữ ký, biến thể.
- [ ] Không sắp xếp hoặc gộp tham số lặp nếu chưa biết ngữ nghĩa backend.
- [ ] Signed URL và credential trong query không bị đưa ra log/report công khai.
- [ ] Session, role và tenant được tách trong kế hoạch discovery và kiểm thử quyền.
- [ ] Có giới hạn request/time/depth/redirect, per-route và variation budget.
- [ ] Có phát hiện crawl trap: lịch, search, phân trang, faceted filters, session và redirect loops.
- [ ] Các URL ngoài scope bị chặn trước request và sau redirect; không chia sẻ credential qua host khác.
- [ ] Đã kiểm tra endpoint GET có side effect và form có thể gây thay đổi trạng thái.
- [ ] Có kiểm thử dương tính/âm tính cho rule dedup, đặc biệt các route nhạy cảm.
- [ ] ZAP Spider được cấu hình đúng context và loại trừ vùng nguy hiểm; không nhầm baseline với active scan.
- [ ] Endpoint thiếu đã được bổ sung bằng OpenAPI, browser crawler hoặc API test khi phù hợp.
- [ ] Báo cáo có coverage theo **method + route pattern + role** và lý do mọi mục chưa phủ.
- [ ] CI ghi `PASS/FAIL/BLOCKED/NEEDS_REVIEW` đúng nghĩa, kèm artifact đã redact.

## 19. Tổng kết

**Kiểm soát trùng URL, tham số biến động và bẫy crawler** là một bài toán cân bằng giữa **độ bao phủ bề mặt tấn công** và **an toàn, chi phí kiểm thử**. Một crawler hiệu quả không chỉ biết dừng trước lịch vô hạn hoặc hàng nghìn URL tracking, mà còn phải biết **không được gộp những URL khác nhau về quyền, dữ liệu, tham số nghiệp vụ hoặc chữ ký**.

Trong **DEVSECOPS_SAST_DAST**, hãy sử dụng ZAP Spider với scope, session và ngân sách được quản trị; chuẩn hóa và chống trùng dựa trên **ngữ nghĩa từng endpoint**, đối chiếu kết quả với route inventory cùng **Semgrep/CodeQL**, rồi tạo các test DAST/API theo những ranh giới bảo mật quan trọng. Kết quả CI/CD đáng tin phải nói rõ **đã thăm gì, đã gộp gì, đã bỏ qua gì, vì sao và rủi ro nào còn cần xác minh** — không đánh đồng số URL thấp hay một báo cáo không có cảnh báo với việc ứng dụng đã an toàn.
