# Đọc chuỗi chuyển hướng và xác định nơi phát sinh phản hồi cuối

Khi gọi `GET /account`, trình duyệt có thể kết thúc ở trang đăng nhập với mã `200 OK`. Nếu chỉ nhìn status cuối, ta dễ nghĩ API `/account` trả `200`; thực tế request ban đầu có thể trả `301`, request tiếp theo trả `302`, rồi **một máy chủ khác** mới trả `200`. Để chẩn đoán đúng, cần đọc toàn bộ **chuỗi HTTP redirect**, phân biệt **response của từng chặng**, **response cuối được client nhận** và **thành phần thực sự tạo ra response**.

Bài thuộc chương **Quan sát và chẩn đoán** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**. Nội dung vận dụng URL, HTTP method, status code, header `Location`, body, kết nối và hành vi client để xác định chính xác một thao tác HTTP đã đi qua đâu, đổi hướng ra sao và vì sao trả về kết quả cuối cùng.

## 1. Một redirect tạo ra request mới

Redirect thường là phản hồi thuộc nhóm **3xx** kèm header `Location`, chỉ nơi client có thể gửi **request tiếp theo**. Client quyết định có đi theo hay không, trong phạm vi chính sách của trình duyệt/thư viện. Vì vậy:

- Request A gửi đến URL ban đầu; server hoặc trung gian trả response A (`301`, `302`, `307`, `308`, ...).
- Nếu client đi theo `Location`, nó phát ra **request B riêng**. URL, method, header, cookie và đôi khi body của B có thể khác A.
- Response B lại có thể redirect sang request C. **Response cuối** là response mà client dừng tại đó, không nhất thiết đến từ host ban đầu và không nhất thiết mang status `200`.

```mermaid
sequenceDiagram
    participant B as Trình duyệt
    participant E as Edge / proxy của app
    participant A as Ứng dụng
    participant I as Dịch vụ định danh
    B->>E: GET http://app.example.test/account
    E-->>B: 301 Location: https://app.example.test/account
    B->>E: GET https://app.example.test/account
    E->>A: GET /account
    A-->>E: 302 Location: https://id.example.test/signin
    E-->>B: 302 Location: https://id.example.test/signin
    B->>I: GET https://id.example.test/signin
    I-->>B: 200 Content-Type: text/html
```

Trong ví dụ, thao tác **bắt đầu** ở `app.example.test/account`, nhưng **địa chỉ hiệu lực cuối** ở `id.example.test/signin`; mã `200` mô tả trang đăng nhập. Cả ba response đều quan trọng khi điều tra. Các hostname `example.test` trong bài chỉ là dữ liệu minh họa.

**Phân biệt hai câu hỏi:** “Response cuối được gửi từ URL/hop nào đến client?” có thể thấy trên Network; “thành phần nào **tạo ra nội dung** response cuối?” có thể đòi hỏi log, cache metadata hoặc distributed tracing. Một CDN có thể trả lại bản sao đã cache; proxy có thể chuyển tiếp response từ origin. Hostname hoặc header `Server` đơn lẻ chưa đủ để khẳng định nguồn tạo.

## 2. Hiểu status, `Location` và thay đổi method

Không phải mọi mã 3xx đều có nghĩa “trình duyệt phải tự động truy cập URL mới”. Các mã thường gặp:

| Status | Ý nghĩa chính | Hành vi method cần chú ý |
|---|---|---|
| `301 Moved Permanently` | Tài nguyên đã chuyển lâu dài; client hoặc cache có thể ghi nhớ redirect | Với `POST`, một số user agent lịch sử và trình duyệt đổi sang `GET`; không giả định body được giữ |
| `302 Found` | Đang ở vị trí khác, thường tạm thời | Với `POST`, trình duyệt thường chuyển thành `GET`; phải kiểm tra client thực tế |
| `303 See Other` | Truy cập một URI khác để xem kết quả, thường sau thao tác tạo/cập nhật | Request tiếp theo là `GET` (trừ trường hợp `HEAD` có thể giữ `HEAD`); body `POST` không được phát lại |
| `307 Temporary Redirect` | Tạm chuyển địa chỉ, **giữ method và body** | `POST` tiếp tục là `POST`, không tự động biến thành `GET` |
| `308 Permanent Redirect` | Chuyển lâu dài, **giữ method và body** | Giữ method và body khi client đi theo |
| `300 Multiple Choices` | Có nhiều đại diện/lựa chọn | Có thể cung cấp các lựa chọn; không mặc định là redirect tự động duy nhất |
| `304 Not Modified` | Tái xác nhận cache: dùng bản đã lưu khi phù hợp | **Không phải** chặng điều hướng sang URL khác |

Ngoài ra, `201 Created` có thể chứa `Location` chỉ URI của tài nguyên mới **nhưng không phải redirect**. Khi đọc chuỗi, hãy dựa đồng thời vào **status + `Location` + hành vi client**, thay vì chỉ thấy header `Location` rồi tự suy ra đã đổi hướng.

### Đọc `Location` theo URL của response vừa nhận

```http
GET /users/me?lang=vi HTTP/1.1
Host: api.example.test

HTTP/1.1 302 Found
Location: /login?next=%2Fusers%2Fme
Content-Length: 0
```

Với request ban đầu đến `https://api.example.test/users/me?lang=vi`, `Location: /login?next=%2Fusers%2Fme` là **URL tương đối**. Client phân giải nó thành `https://api.example.test/login?next=%2Fusers%2Fme`. Không được đoán rằng redirect vẫn giữ query `lang=vi`: URL mới phụ thuộc chính xác giá trị `Location`. Nếu `Location` là URL tuyệt đối như `https://id.example.test/signin`, host mới có thể khác.

Một response redirect vẫn là response HTTP bình thường, có status line, headers, có thể có body giải thích và có thể bị cache theo quy tắc riêng. Nhưng body của chặng redirect **không phải** body của response cuối nếu client tiếp tục đi theo.

## 3. Đọc một chuỗi cụ thể: từ `/account` đến trang đăng nhập

Giả sử trình duyệt điều hướng toàn trang với `GET http://app.example.test/account` (không phải `fetch`):

| Chặng | URL request | Method | Response | `Location` hoặc kết quả | Giả thiết về thành phần |
|---:|---|---|---|---|---|
| 1 | `http://app.example.test/account` | `GET` | `301` | `https://app.example.test/account` | Edge nâng cấp HTTP lên HTTPS |
| 2 | `https://app.example.test/account` | `GET` | `302` | `https://id.example.test/signin?next=%2Faccount` | Middleware xác thực yêu cầu đăng nhập |
| 3 | `https://id.example.test/signin?next=%2Faccount` | `GET` | `200` | `Content-Type: text/html`; body là trang đăng nhập | Dịch vụ định danh trả trang HTML |

Đây là **ba HTTP request** và **ba response**. Mã `200` ở chặng 3 không chứng minh `/account` hoạt động đúng về mặt nghiệp vụ: người dùng chưa đăng nhập, nên ứng dụng dẫn tới trang đăng nhập. Nếu ứng dụng mong đợi JSON của `/account`, phải kiểm tra cả URL cuối và `Content-Type`, không chỉ status.

Trong ví dụ, vị trí được xác nhận từ request/response là:

- **URL bắt đầu:** `http://app.example.test/account`.
- **Chặng redirect:** response `301` và `302` là **hai kết quả riêng**; mỗi `Location` cho biết hướng đi tiếp.
- **URL hiệu lực cuối:** `https://id.example.test/signin?next=%2Faccount`.
- **Response cuối:** `200`, `text/html`; body thuộc trang đăng nhập.
- **Thành phần tạo response cuối:** *giả thuyết* là dịch vụ định danh. Muốn khẳng định, đối chiếu gateway/IdP log, trạng thái cache và request ID đúng chặng 3.

Nếu hop 3 thực ra được CDN trả từ cache HIT, nơi **phục vụ response cho lần truy cập này** là cache, dù nội dung có thể đã được origin tạo trước đó. Khi điều tra, cần ghi rõ đang hỏi “nơi phục vụ” hay “nơi tạo nguyên bản”.

## 4. Đọc redirect bằng Developer Tools

Với browser, mở **Developer Tools → Network** trước khi tái hiện lỗi, bật **Preserve log** để giữ request qua các lần điều hướng, rồi thực hiện lại thao tác. Nếu đang phân tích ảnh hưởng cache, có thể thử thêm một lượt với **Disable cache** trong DevTools và ghi lại điều kiện này; không trộn hai lượt đo.

Đọc theo thứ tự thời gian:

1. **Tìm request gốc:** đối chiếu tên host, path, query, method và thời điểm phát sinh. Chú ý request do click, JavaScript, iframe hoặc preflight có thể xen kẽ.
2. **Mở từng response 3xx:** xem **Status Code**, **Request URL**, **Location** trong Response Headers; tìm request tiếp theo thực sự có được gửi không.
3. **Dựng chuỗi:** lấy URL đích sau khi phân giải `Location`, đối chiếu method tiếp theo, origin/host, Initiator và quan hệ điều hướng. Không ghép nhầm các request cùng tên phát sinh độc lập.
4. **Mở chặng cuối:** đọc **Request URL**, status, `Content-Type`, Response/Preview, kích thước body, Timing; kiểm tra chặng cuối có phải trang đăng nhập, HTML lỗi, JSON mong đợi hay response từ cache/service worker.
5. **Kiểm tra mỗi hop đã đi đâu:** xem Remote Address nếu công cụ cung cấp, protocol (`h2`, `h3`, ...), cache/timing và header nhận dạng. Các thông tin này là manh mối, không phải bằng chứng độc lập về origin sinh nội dung.

Một số DevTools gộp redirect vào giao diện timing hoặc hiển thị status cuối nổi bật hơn; khi đó cần mở chi tiết **Redirects**, **Headers** hoặc xuất HAR để xem các chặng. HAR có thể chứa cookie, token, query nhạy cảm: xóa/ẩn dữ liệu trước khi chia sẻ.

**Phân biệt redirect thực và redirect nội bộ của browser:** Ví dụ Chromium có thể hiện `307 Internal Redirect` do HSTS/HTTPS upgrade. Loại này có thể do trình duyệt xử lý **trước khi phát request ra mạng**, nên không tương đương response `307` do server gửi. Kiểm tra `Non-Authoritative-Reason` (nếu có), thông tin connection/remote address và log edge để tránh đổ lỗi nhầm cho máy chủ.

## 5. Kiểm tra bằng `curl`: theo một chặng và theo toàn chuỗi

Lệnh bên dưới minh họa theo cú pháp shell kiểu Linux/macOS. Với Windows PowerShell, dùng `curl.exe` (thay vì alias `curl` ở các phiên bản cũ) và chỉnh ký tự xuống dòng theo cú pháp PowerShell. Thay URL ví dụ bằng endpoint thực tế được phép thử.

**Bước A — không tự động đi theo redirect** để nhìn đúng response đầu tiên:

```bash
curl -sS -D - -o /dev/null \
  -w '\nstatus=%{http_code}\nnext=%{redirect_url}\n' \
  'http://app.example.test/account'
```

Nếu gặp `301`, các Response Headers in ra sẽ có thể chứa `Location: https://app.example.test/account`; `redirect_url` là URL `curl` xác định cho bước tiếp theo. Không phải mọi response 3xx đều có URL đích hợp lệ.

**Bước B — tự động đi theo tối đa 10 chặng** và in mọi tập response headers:

```bash
curl -sS -L --max-redirs 10 -D - -o /dev/null \
  -w '\nfinal_status=%{http_code}\nfinal_url=%{url_effective}\nredirects=%{num_redirects}\nredirect_time_s=%{time_redirect}\ntotal_time_s=%{time_total}\n' \
  'http://app.example.test/account'
```

- `-L` cho phép đi theo redirect; `--max-redirs 10` giới hạn số lần để tránh vòng lặp kéo dài.
- `-D -` in **headers của các response đi qua**, theo thứ tự. Mỗi nhóm status line + headers ứng với một response. `-o /dev/null` bỏ nội dung body khi chỉ cần kiểm tra headers.
- `%{http_code}` là **status cuối mà curl nhận**; `%{url_effective}` là **URL hiệu lực cuối**; `%{num_redirects}` là số redirect đã theo.
- `%{time_redirect}` đo thời gian dành cho các bước redirect trước transfer cuối; `%{time_total}` đo tổng thời gian transfer (bao gồm redirect). **Không cộng** hai số này với nhau.

Nếu muốn thấy method gửi ở mỗi hop, chạy với `-v` và xem các dòng request (ví dụ `> GET /... HTTP/...`) cùng headers response; chỉ dùng trong môi trường được phép và che token/cookie trước khi chia sẻ log. Khi test POST, tránh ép `-X POST` một cách không cần thiết: `-X` thay chuỗi method gửi đi và có thể làm kết quả khi kết hợp `-L` khác mong đợi. Dùng `--data` để mô tả request POST tự nhiên, rồi kiểm tra hành vi redirect thực tế.

**Không dùng `curl -I` làm đại diện mặc định cho GET.** `-I` gửi `HEAD`; ứng dụng có thể trả status/header/redirect khác GET. Nếu cần kiểm tra hành trình của GET, dùng GET và bỏ body bằng `-o /dev/null` như trên.

Trong trường hợp redirect loop hoặc quá giới hạn, `curl` có thể dừng với lỗi **too many redirects**. Khi đó **không có response cuối thành công**: phải đọc các chặng đã nhận và tìm URL/status lặp lại. Redirect cũng có thể dừng ở `3xx` nếu thiếu `Location`, client không hỗ trợ hoặc chính sách ngăn đi theo.

## 6. Xác định response cuối do ai tạo

Một hệ thống có thể có trình duyệt/service worker, CDN, WAF, load balancer, reverse proxy, API gateway, dịch vụ ứng dụng và identity provider. Các thành phần này đều có thể sinh response hoặc chỉ **chuyển tiếp** response do nơi khác tạo.

| Bằng chứng quan sát | Có thể giúp biết gì? | Giới hạn |
|---|---|---|
| Request URL và `Location` của từng hop | Client đã/được chỉ định đi tới hostname, path nào | Hostname có thể trỏ tới proxy/CDN; không nhận diện process tạo body |
| Status, `Content-Type`, response body | Phân biệt login HTML, JSON, trang lỗi hoặc redirect | Cùng `200` có thể mang nội dung sai kỳ vọng |
| `Age`, `Cache-Status`, `Via`, `X-Cache` (nếu có) | Gợi ý cache HIT/MISS, đường đi qua các trung gian | Không phải nơi nào cũng gửi; header có thể bị sửa/ẩn và `X-Cache` là header riêng |
| `Server`, `X-Request-ID`, `traceparent`, `Server-Timing` | Gợi ý stack xử lý, đầu mối tra log hoặc phân rã thời gian | `Server` có thể phản ánh proxy; request ID/trace chỉ có giá trị khi backend có log tương ứng |
| Gateway log: `upstream_status`, `upstream_time`, `cache_status` | Phân biệt gateway trả trực tiếp, lấy cache hay nhận response từ upstream | Tên và cách đo field phụ thuộc gateway; cần xem cấu hình thực tế |
| Origin/IdP log và tracing của đúng request | Có thể xác nhận handler nào tạo status/body, request có tới origin không | Log có thể bị sampling, thiếu nhánh hoặc khác ID giữa các hop |

Đối chiếu có hệ thống:

1. **Với mỗi chặng**, ghi `timestamp`, host/path, method, status, `Location`, ID phía edge và ID phía upstream (nếu có).
2. **Tra edge/gateway log của đúng chặng:** nếu `301` được phát ngay tại edge và không có upstream tương ứng, khả năng cao edge tạo redirect. Nếu edge ghi upstream `302`, truy tới service sinh `302`.
3. **Tra chặng cuối riêng:** nếu gateway chặng cuối báo cache HIT, nó phục vụ body từ cache; nếu MISS rồi nhận upstream `200`, truy origin để xác nhận thành phần đã tạo nội dung.
4. **Xem trace quan hệ cha–con** trong từng HTTP request và xác thực với log. Các request sau redirect là request mới; browser hoặc `curl` **không bảo đảm tự giữ cùng một trace ID qua mọi redirect**.
5. **Kết luận với mức bằng chứng rõ ràng:** “client nhận `200` từ URL X”, “edge phục vụ từ cache” hay “handler Y tại origin tạo response” là ba nhận định khác nhau, mỗi nhận định cần dữ liệu tương ứng.

Ví dụ log giả định:

```text
edge  request=e1 host=app.example.test path=/account scheme=http
      status=301 upstream_status=- location=https://app.example.test/account

edge  request=e2 host=app.example.test path=/account scheme=https
      status=302 upstream_status=302 upstream_request=a2
app   request=a2 route=/account authenticated=false
      status=302 location=https://id.example.test/signin?next=%2Faccount

edge  request=e3 host=id.example.test path=/signin
      status=200 cache_status=MISS upstream_status=200 upstream_request=i3
idp   request=i3 route=/signin status=200 content_type=text/html
```

Từ log **nếu đáng tin cậy và đúng thời điểm**, có thể kết luận edge sinh chặng 1; ứng dụng sinh redirect chặng 2 và edge chuyển tiếp; dịch vụ định danh sinh HTML chặng 3, sau đó edge chuyển tới client. Không lấy việc có `Server: nginx` trong response để thay thế bằng chứng này.

## 7. Phân tích thời gian và lỗi trong chuỗi

Đừng chỉ nhìn thời gian của response cuối. Mỗi request sau redirect có DNS/kết nối, gửi request, chờ response và tải body riêng; kết nối có thể được tái sử dụng nếu phù hợp. Chuyển sang host khác có thể đòi DNS/TLS mới. Từ một thao tác duy nhất, có thể phát sinh nhiều round-trip.

Giả sử:

| Chặng | Status | Thời gian client đo |
|---:|---:|---:|
| 1: HTTP → HTTPS | `301` | 110 ms |
| 2: App → IdP | `302` | 240 ms |
| 3: Trang IdP | `200` | 490 ms |
| **Tổng các request nối tiếp** | | **840 ms** |

Nếu công cụ báo **840 ms** cho cả hành trình và **490 ms** cho chặng cuối, chênh lệch **350 ms** đến từ hai chặng trước theo phép đo minh họa. Không được quy toàn bộ 350 ms cho mạng: các chặng còn chứa xử lý edge/app và có thể có hàng đợi. Trên waterfall, tìm cụ thể redirect nào có TTFB lớn và đối chiếu `Server-Timing` hoặc upstream log; phân biệt `time_redirect` với `time_total` khi đọc `curl`.

Các trường hợp thường gây nhầm:

- **Redirect loop:** A → B → A hoặc URL thay đổi liên tục do cookie/path/scheme; browser báo quá nhiều redirect. Xem chính xác `Location` và `Set-Cookie` theo từng lượt.
- **Phản hồi cuối không mong đợi:** client mong JSON nhưng nhận `200 text/html` vì trang login, captive portal hoặc lớp trung gian; đối chiếu final URL và body trước khi debug JSON parser.
- **Status cuối là lỗi:** chuỗi `301 → 302 → 404`, `302 → 500` hoặc timeout không trở thành thành công vì có redirect trước đó. Ghi rõ lỗi xảy ra ở hop nào.
- **Auth/cookie khi đổi origin:** cookie chịu ràng buộc domain, path, `Secure`, `SameSite`; credential/header nhạy cảm có thể không được chuyển sang host khác. Đừng suy ra mọi hop dùng chung phiên đăng nhập.
- **CORS và `fetch`:** điều hướng trang (navigation) khác request JavaScript. `fetch` thường tự theo redirect, nhưng khi đi sang origin khác, CORS có thể khiến JavaScript không đọc được kết quả; browser có thể báo lỗi thay vì cung cấp body final. `response.url` và `response.redirected` chỉ hữu ích nếu response truy cập được theo chính sách; với `redirect: 'manual'`, một số redirect được che bằng `opaqueredirect`.
- **Cache hoặc redirect cũ:** `301`/`308` có thể được lưu cache; lượt sau không nhất thiết tới origin. Thử cả cấu hình cache thích hợp rồi ghi chú khác biệt.
- **HSTS/HTTPS upgrade nội bộ:** một `307 Internal Redirect` nhìn thấy trong DevTools có thể không phải response thực của server, vì vậy phải phân biệt với `307 Temporary Redirect` nhận trên mạng.
- **Rò rỉ dữ liệu nhạy cảm:** URL trong `Location`, query và log redirect có thể chứa token/ID; kiểm soát dữ liệu được ghi hoặc chia sẻ. Không thử cách “sửa” redirect bằng cách chuyển tiếp cookie hoặc Authorization sang host không tin cậy.

## 8. Checklist khi sự cố xảy ra

Khi nhận báo cáo “API trả `200` nhưng vẫn bị chuyển trang”, “`POST` bị mất body sau redirect” hoặc “request đột nhiên chậm”, hãy hoàn thành bảng điều tra tối thiểu:

| Cần ghi | Câu hỏi phải trả lời |
|---|---|
| Request gốc | Ai kích hoạt, URL/method/header/body nào, có cache hoặc service worker không? |
| Từng chặng 3xx | Status nào, `Location` nguyên văn là gì, URL đã phân giải ra sao, method tiếp theo là gì? |
| Response cuối | URL hiệu lực, status, `Content-Type`, body/error là gì, client có thật sự nhận/đọc được không? |
| Nguồn response | Hop nào gửi tới client? Cache, proxy hay origin nào tạo nội dung? Bằng chứng từ log/trace nào? |
| Thời gian | Mỗi hop mất bao lâu, TTFB ở đâu cao, các redirect đóng góp bao nhiêu vào tổng? |
| Chính sách client | Có giới hạn redirect, thay đổi method, cookie, CORS, HSTS hoặc chặn host khác không? |

Một cách mô tả kết luận có thể kiểm chứng:

> “Lần điều hướng `GET /account` tạo ba request. Edge phát `301` sang HTTPS; ứng dụng phát `302` sang IdP vì chưa đăng nhập. Request cuối `GET /signin` nhận `200 text/html` từ IdP qua edge, được xác nhận bằng upstream log. Phần login trả về đúng HTTP status nhưng không phải JSON của `/account`.”

## 9. Tự kiểm tra

**Tình huống 1.** Browser gọi `POST /orders`, nhận `303 See Other` và `Location: /orders/123`. Request tiếp theo thường dùng method nào? Có phát lại body POST không?

**Đáp án:** Client đi theo bằng `GET /orders/123` (trường hợp gốc là POST), không phát lại body POST. Đây là mẫu Post/Redirect/Get.

**Tình huống 2.** `POST /upload` nhận `307 Temporary Redirect` với `Location: https://uploads.example.test/upload`. Có thể tự suy ra client sẽ gửi `GET` không?

**Đáp án:** Không. `307` giữ method và body nếu client thực hiện redirect. Cần kiểm tra policy client, việc body có thể phát lại hay không và không vô tình gửi dữ liệu nhạy cảm đến host không mong muốn.

**Tình huống 3.** Một request ban đầu nhận `302`, sau khi `curl -L` thì thấy `final_status=200` và `final_url=https://id.example.test/signin`. Nên kết luận endpoint gốc đã thành công chưa?

**Đáp án:** Chưa. `200` là response tại trang đăng nhập. Cần nhìn body/`Content-Type`, lý do chuyển hướng và yêu cầu nghiệp vụ của endpoint gốc.

**Tình huống 4.** Gateway trả `200`, có `Cache-Status` cho thấy HIT; origin log không ghi nhận request cùng thời điểm. Ai đã phục vụ response cuối?

**Đáp án:** Gateway hoặc cache tầng trước đã phục vụ bản cache trong lượt này. Không thể kết luận origin vừa thực thi handler tạo `200`; muốn biết nguồn tạo nội dung ban đầu phải xem dữ liệu cache/origin phù hợp.

**Tình huống 5.** Network có `307 Internal Redirect` nhưng không thấy lượt HTTP ở proxy log. Có chắc server trả `307` không?

**Đáp án:** Không. Đó có thể là redirect nội bộ của browser do HSTS hoặc chính sách nâng cấp HTTPS; cần đối chiếu lý do nội bộ và request thực phát ra mạng.

**Ghi nhớ:** Để đọc đúng một chuỗi chuyển hướng, hãy đánh dấu **request–response của từng chặng**, phân giải `Location`, theo dõi **URL/method/status cuối**, rồi dùng **cache metadata, log hoặc trace** để xác nhận nơi phục vụ và nơi tạo phản hồi cuối. Một mã `200` ở điểm kết thúc không thay thế lịch sử các redirect trước đó.
