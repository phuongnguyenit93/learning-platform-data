# Xử lý phân trang, đa ngôn ngữ và dữ liệu sinh vô hạn

Một hệ thống thương mại điện tử có thể có 30 loại endpoint nhưng tạo ra hàng triệu URL khi kết hợp `page=...`, `sort=...`, `lang=...`, bộ lọc ngày tháng, từ khóa tìm kiếm và ID của từng sản phẩm. Nếu trình quét DAST cố truy cập **mọi URL**, nó có thể chạy vô hạn, làm quá tải môi trường, tốn hàng giờ với các trang có cấu trúc giống nhau và vẫn bỏ sót chức năng phân quyền quan trọng. Nếu ngược lại, crawler chuẩn hóa quá mạnh, nó có thể xem hai URL thực sự khác chính sách bảo mật là một và **bỏ sót lỗ hổng**.

Bài thuộc chương **Khám phá bề mặt** của module **DEVSECOPS_SAST_DAST**. Trọng tâm là thiết kế chiến lược khám phá cho **phân trang, đa ngôn ngữ và dữ liệu sinh vô hạn** khi kiểm thử động (DAST); đồng thời kết hợp kết quả với phân tích tĩnh (SAST) bằng **Semgrep, CodeQL** và dùng **OWASP ZAP** trong quy trình CI/CD có kiểm soát.

**Mục tiêu học tập:**

- Phân biệt offset/page pagination, cursor/keyset pagination, infinite scroll và các API phân trang theo connection/stream.
- Nhận diện các nguồn làm bùng nổ không gian trạng thái: ID động, locale, sort/filter, ngày tháng, cache buster, search term và liên kết vô hạn.
- Xây dựng chiến lược **khám phá đại diện** dựa trên rủi ro, route template, business journey và ranh giới quyền thay vì duyệt mọi bản ghi.
- Định nghĩa **ngân sách và điều kiện dừng** cho crawler, bảo vệ ứng dụng test khỏi vòng lặp, request trùng và trạng thái không tiến triển.
- Đảm bảo kiểm thử các biến thể đa ngôn ngữ có ý nghĩa bảo mật nhưng tránh nhân số lần quét vô ích.
- Viết kịch bản Playwright điều hướng phân trang có giới hạn, đưa kết quả vào ZAP và đo coverage đủ tin cậy cho CI/CD.

> **Giới hạn quan trọng:** Chỉ crawl hệ thống có quyền kiểm thử, ưu tiên **staging cô lập và dữ liệu giả**. Các ví dụ dưới đây mô tả chiến lược/đo lường, không phải lời mời quét công khai một website ngoài phạm vi. Ngay cả request `GET` cũng có thể tạo side effect nếu ứng dụng thiết kế sai; cần xác minh hành vi trước khi tăng tải.

## 1. Vì sao “mọi URL” không phải “mọi bề mặt tấn công”?

Phạm vi cần bảo vệ của một ứng dụng không đồng nhất với tập các URL có thể sinh ra. Ví dụ:

```text
/orders?page=1&size=20
/orders?page=2&size=20
/orders?page=999999&size=20
/orders?sort=createdAt&direction=asc
/orders?sort=createdAt&direction=desc
/vi/orders?page=1
/en/orders?page=1
/orders/1001
/orders/1002
/orders/1003
```

Đằng sau các URL này có thể chỉ là hai **nhóm chức năng**: liệt kê đơn hàng và xem chi tiết. Nhưng số lượng bản ghi/offset/locale là không có giới hạn thực tế. Đồng thời, một số biến thể vẫn **có ý nghĩa bảo mật khác nhau**: `/orders/1001` thuộc người A, `/orders/1002` thuộc người B; hoặc `/admin/orders` và `/orders` có quyền khác nhau.

Thay vì lấy URL làm đơn vị duy nhất, mô tả bề mặt tấn công bằng:

`AttackSurface = (route template, HTTP method, auth role, resource relationship, business state, parameter class, locale behavior)`

Ví dụ hai request `GET /orders/1001` và `GET /orders/1002` có thể thuộc **cùng route template** `GET /orders/{id}`, nhưng cần giữ **hai test phân quyền riêng** nếu một đơn thuộc người khác. Việc chuẩn hóa giúp giảm crawl trùng lặp; nó **không được loại bỏ những biến thể cần để xác minh quyền hoặc cách ứng dụng xử lý input**.

### Phân biệt các lớp coverage

| Lớp coverage | Đơn vị đo | Ví dụ |
|---|---|---|
| Route/API | Method + route template | `GET /api/orders/{id}` |
| Tham số | Loại tham số và điểm biên | `page=1`, `page=0`, `size=max`, cursor sai định dạng |
| Trạng thái nghiệp vụ | Tài nguyên/điều kiện | Đơn `PENDING` và `CANCELED` |
| Danh tính và quyền | Role/owner/tenant | Buyer A xem đơn A, buyer B bị từ chối xem đơn A |
| Giao diện | UI state + hành động | Tab lịch sử, bộ lọc trạng thái, menu theo role |
| Đa ngôn ngữ | Biến thể route/nội dung có ảnh hưởng hành vi | `/vi/orders` và `/en/orders` |
| Kịch bản bảo mật | Hành vi cần xác minh | Không rò dữ liệu khi vượt trang cuối hoặc đổi ID |

Một crawler thu được 10.000 URL không chắc có coverage tốt hơn crawler có 100 URL **đại diện đúng ranh giới quyền và điểm dùng dữ liệu**.

## 2. Các dạng phân trang cần nhận diện

### 2.1. Phân trang theo số trang hoặc offset

Thông dụng trên web và API:

```http
GET /api/orders?page=1&size=20
GET /api/orders?offset=20&limit=20
```

Có thể gặp `page` bắt đầu từ 0 hoặc 1, `offset` bắt đầu từ 0, `limit` là số phần tử tối đa, và `sort` chỉ thứ tự. Không tự giả định điểm bắt đầu trước khi đọc hợp đồng API hoặc kiểm tra request thật từ UI.

Các trường hợp có giá trị bảo mật: trang đầu; trang kế; trang cuối; trang sau cuối; `page=0`, số âm, quá lớn; `size` vượt giới hạn; sắp xếp theo trường không được cho phép; danh sách có bản ghi của tenant khác. **Không cần** duyệt đủ 1 đến 100.000 nếu các trang lặp một logic và cùng chính sách.

Các lỗi cần cảnh giác:

- Server **không giới hạn `size`**, gây tiêu tốn bộ nhớ/CPU.
- `offset` quá lớn khiến truy vấn chậm hoặc phát sinh lỗi; log có thể chứa thông tin nhạy cảm.
- Phân trang sau khi lọc quyền không đúng thứ tự, tạo lỗi **rò số lượng bản ghi** hoặc hiển thị dữ liệu khác tenant.
- Một trang cho phép điều khiển tham số `sort` như cú pháp SQL thô nếu server nội suy không kiểm soát.
- Dữ liệu thay đổi liên tục khiến offset pagination trùng hoặc bỏ sót bản ghi; không nên suy diễn từ số trang bất ổn rằng crawler đã sai.

### 2.2. Cursor/keyset pagination

API trả token đại diện cho vị trí tiếp theo, thường gọi là `nextCursor`, `after` hoặc `pageToken`:

```json
{
  "items": [{"id": "test-101"}, {"id": "test-102"}],
  "pageInfo": {
    "hasNextPage": true,
    "endCursor": "opaque-cursor-from-server"
  }
}
```

Trình duyệt dùng cursor do server trả:

```http
GET /api/orders?limit=20&after=opaque-cursor-from-server
```

**Cursor là một phần của giao thức, không phải chỉ số trang.** Nó có thể opaque, chứa vị trí sort hoặc token có ký. Không suy ra cursor tiếp theo bằng cách cộng số, không log nguyên cursor nếu nó có thể tiết lộ ID/trạng thái hoặc mang thông tin nhạy cảm.

Để tránh vòng lặp:

1. Giới hạn **số bước** theo từng nhóm endpoint.
2. Lưu fingerprint hoặc hash cursor đã thấy ở bộ nhớ test (không đưa giá trị nhạy cảm vào báo cáo).
3. Nếu server trả lại cùng cursor hoặc chuỗi cursor lặp, dừng và báo **non-progress**.
4. Kiểm tra `hasNextPage=false` hoặc việc vắng cursor theo hợp đồng API để dừng đúng.
5. Kiểm tra điều kiện `items.length=0` kết hợp `hasNextPage=true`: có thể là lỗi API hoặc dữ liệu được lọc; không tiếp tục vô hạn.

**Bảo mật riêng của cursor:** Cursor không được tự động coi là bằng chứng quyền truy cập. Nếu user B dùng cursor của A, server vẫn phải áp dụng authorization/tenant filtering. Một số API sử dụng cursor như token vị trí có thời hạn; test phải phân biệt cursor hết hạn với quyền truy cập bị từ chối.

### 2.3. Infinite scroll, nút “Xem thêm” và tải chậm

SPA có thể tải thêm dữ liệu khi cuộn tới cuối trang mà không làm đổi URL:

- Event scroll/IntersectionObserver gọi `GET /api/items?cursor=...`.
- Nút “Load more” phát sinh request kế tiếp.
- Danh sách ảo hóa (virtualized list) chỉ render các item đang nhìn thấy trong DOM.
- Một tab ẩn chỉ tải dữ liệu sau khi người dùng click.

Nếu crawler chỉ xem DOM ban đầu, nó không thấy các endpoint hoặc bản ghi tải sau. Nếu liên tục scroll đến cuối, danh sách tin tức, log, lịch, bản ghi hoạt động hoặc kết quả tìm kiếm **có thể không bao giờ hết**.

Cách tiếp cận: scroll/click **có hạn và theo checkpoint**, quan sát **số lượng endpoint mới, loại item mới và thay đổi cursor**, rồi dừng khi đạt coverage ưu tiên hoặc không xuất hiện trạng thái mới. Không dựa đơn thuần vào tăng chiều cao trang, vì infinite scroll và virtualized list có thể tái sử dụng DOM node.

### 2.4. GraphQL connection và stream

GraphQL thường dùng một URL `POST /graphql` cho nhiều operation. Mô hình connection có thể cung cấp `edges`, `pageInfo.hasNextPage` và `endCursor`. Vì vậy **không được đếm một URL GraphQL là một operation duy nhất**. Cần ghi operation name và trường/mối quan hệ quan trọng, hạn chế lưu variables có dữ liệu nhạy cảm.

Với WebSocket/Server-Sent Events, dữ liệu có thể chảy liên tục. Đó không phải phân trang hữu hạn; cần giới hạn thời gian nhận, số message hoặc loại event cần quan sát, rồi đánh giá bằng công cụ hỗ trợ protocol tương ứng. Không ép browser spider quét đến khi stream “kết thúc”.

## 3. Đa ngôn ngữ tạo nhiều đường vào như thế nào?

Ứng dụng quốc tế hóa (i18n/l10n) có thể nhận locale qua nhiều kênh:

| Cách chọn ngôn ngữ | Ví dụ | Tác động đến khám phá |
|---|---|---|
| Prefix trong path | `/vi/orders`, `/en/orders` | Có thể tạo các URL khác nhau cho cùng chức năng |
| Subdomain/domain | `vi.example.test`, `en.example.test` | Là các host/origin khác; cần scope và quyền kiểm thử riêng |
| Query parameter | `/orders?lang=vi` | Tăng tổ hợp query; có thể đổi template, phản hồi hoặc backend |
| Header | `Accept-Language: vi-VN` | Cùng URL nhưng nội dung/trạng thái khác |
| Cookie/session/user profile | `locale=vi` hoặc thiết lập trong account | Cùng URL nhưng người dùng khác nhìn thấy giao diện khác |
| Client-side i18n | Bộ từ điển JS, route map theo locale | Có thể thay selector, URL nội bộ và hành vi lazy load |

**Hai trang trông giống nhau không có nghĩa là cùng cấu hình bảo mật.** Một locale có thể dùng route/controller cũ, template khác, phiên bản translation bundle khác hoặc sai cách encode output. Ngược lại, nếu các locale đều dùng chung endpoint API và chỉ thay chuỗi UI, quét đầy đủ mọi kết hợp trang × ngôn ngữ × page × filter thường không mang thêm giá trị tương xứng.

### Những rủi ro i18n đáng đưa vào phạm vi

1. **Encoding/escaping theo ngữ cảnh:** Bản dịch chứa rich text/HTML; một locale hiển thị nội dung bằng `innerHTML` hoặc template không encode đúng.
2. **Tham số điều khiển locale:** Giá trị `lang` không được allowlist, ảnh hưởng đường đọc file, tên template hoặc đường tải resource.
3. **Route và quyền khác nhau:** `/en/admin` có middleware khác `/vi/admin`, hoặc route localized dẫn đến phiên bản API cũ.
4. **Header/cookie cache:** Phản hồi theo locale nhưng cache key/Vary không phù hợp, dẫn đến lộ nội dung giữa các danh tính hoặc ngôn ngữ trong trường hợp triển khai sai.
5. **Redirect và fallback:** Locale không hợp lệ chuyển hướng bất thường, open redirect qua tham số chọn ngôn ngữ hoặc tạo vòng lặp redirect.
6. **Thông tin nhạy cảm trong message:** Một ngôn ngữ dùng chuỗi lỗi chi tiết hơn, hiển thị stack trace, ID nội bộ hoặc khác biệt phản hồi có giá trị suy luận.
7. **Unicode và canonicalization:** Ký tự non-ASCII, normalization Unicode, URL encoding/decoding nhiều lần và thứ tự query có thể tạo cách hiểu khác nhau giữa gateway và backend.

Không mặc định mọi khác biệt locale là lỗ hổng. Cần đối chiếu **đầu ra thực tế, chính sách quyền và dữ liệu nhạy cảm** với trạng thái mong đợi.

## 4. Ba kiểu bùng nổ không gian crawl

### Tổ hợp hữu hạn nhưng quá lớn

Giả sử một màn hình có:

- 4 locale, 6 role hoặc trạng thái tài khoản.
- 20 lựa chọn filter, 5 kiểu sort, 100 trang.
- 1.000 bản ghi có link chi tiết.

Chỉ các tổ hợp `4 × 6 × 20 × 5 × 100` đã là **1.200.000 trạng thái danh sách**, chưa tính từng bản ghi, modal và dữ liệu biến đổi. Phần lớn trạng thái có thể đi qua cùng code path. DAST cần **lựa chọn đại diện dựa trên rủi ro** thay vì sản xuất mọi tổ hợp.

### Giá trị vô hạn hoặc không có giới hạn nhỏ

Các giá trị như `q=...`, khoảng ngày, timestamp, cursor, object ID, giá trị sort tự do, kết quả tìm kiếm, calendar ngày/tháng hoặc `page` có thể tạo vô số URL dù ứng dụng chỉ có vài route template. Một crawler “theo mọi next” có thể bị mắc bẫy (crawler trap).

### Trạng thái thay đổi khi đang khám phá

Danh sách sản phẩm/đơn hàng thay đổi theo thời gian; polling, live notifications, cache buster hoặc access token mới làm request liên tục có dạng khác. Nếu crawler coi query timestamp hay cursor mới là một endpoint mới, kết quả coverage có thể tăng vô hạn mà **không thêm loại hành vi bảo mật mới**.

Ví dụ các bẫy phổ biến:

```text
/reports?page=1
/reports?page=2
/reports?page=3
...
/events?since=2026-01-01T00:00:00
/events?since=2026-01-01T00:00:01
...
/search?q=a
/search?q=aa
/search?q=aaa
...
/calendar/2026/12
/calendar/2027/01
/calendar/2027/02
...
/api/items?cursor=<new-opaque-token>
```

Crawler phải phân biệt **đã gặp trạng thái mới thực sự** với **chỉ gặp một giá trị mới trên cùng route**.

## 5. Xây dựng route template và canonicalization an toàn

**Canonicalization để điều phối crawl** nghĩa là biến nhiều request cùng cấu trúc thành một khóa nhóm. Nó không được dùng thay thế kiểm thử giá trị input hoặc kiểm thử quyền.

Ví dụ:

| URL hoặc request | Khóa nhóm gợi ý | Điều vẫn phải giữ để kiểm thử |
|---|---|---|
| `GET /api/orders?page=1` | `GET /api/orders?page={page}` | Trang đầu, cuối, ngoài biên |
| `GET /api/orders?page=2` | Như trên | Kiểm tra chuyển trang đúng, không lặp |
| `GET /api/orders/1001` | `GET /api/orders/{id}` | Chủ sở hữu/tenant của 1001 |
| `GET /api/orders/1002` | Như trên | Chủ sở hữu/tenant của 1002 |
| `GET /vi/products` | `GET /{locale}/products` | So sánh locale và route policy |
| `GET /en/products` | Như trên | Kiểm tra escape, redirect, fallback |
| `GET /search?q=coffee` | `GET /search?q={search-term}` | Một chuỗi bình thường + trường hợp biên được chọn |
| `POST /graphql`, operation `Orders` | `POST /graphql#Orders` | Tên operation và quyền theo field |
| `POST /graphql`, operation `AdminExport` | `POST /graphql#AdminExport` | Phân quyền khác; không gộp với `Orders` |

**Không loại bừa mọi query parameter.** Các tham số `tenantId`, `ownerId`, `role`, `path`, `redirect`, `template`, `includeSensitive` hoặc lựa chọn trường GraphQL có thể ảnh hưởng quyết định bảo mật. Nếu coi chúng là “noise” và bỏ hẳn trong cả phân tích/testing, bạn có thể mất chính đường đi lỗi.

### Tách hai mục đích: crawl dedup và security test

- **Crawl dedup key** giúp không mở cùng một cấu trúc hàng nghìn lần. Nó có thể nhóm giá trị `id`, `page` hoặc locale vào template để tiết kiệm.
- **Security test cases** vẫn cố ý chọn các giá trị đại diện và biên. Thay ID là một phép kiểm tra quyền quan trọng; thay `lang` có thể tìm path traversal, cache issue hoặc khác biệt encode.
- **Evidence key** phải đủ xác định các test khác nhau theo role/tenant/state để tránh gộp một ALLOW với một DENY.

Một khóa khám phá hợp lý có thể gồm `method + routeTemplate + parameterShape + role + localeClass + UIStateClass`. Không dùng riêng `pathname` để suy diễn mọi request là tương đương.

### Chuẩn hóa giá trị nào?

Phân nhóm nên dựa vào đặc tả API và hành vi:

1. Chuẩn hóa UUID/số ID **chỉ tại các vị trí là resource ID**; không thay tất cả số trong path (ví dụ version `/v2`, mã trạng thái hay số lượng có thể mang ngữ nghĩa).
2. Đưa `page`/`offset`/`cursor` vào **lớp tham số phân trang**, nhưng giữ điểm biên/điều kiện dừng cho security tests.
3. Giữ lại tên bộ lọc và nhóm giá trị có ý nghĩa: trạng thái `PENDING` khác `CANCELED`; query `includeDeleted=true` có thể đổi quyền.
4. Với `lang`/locale, nhóm cùng code path sau khi xác minh nhưng vẫn lấy mẫu các biến thể rủi ro.
5. Loại/nhóm cache buster kiểu `_ts` hoặc tracking parameter **chỉ khi đã xác nhận không ảnh hưởng handler/security**.
6. Chuẩn hóa thứ tự tham số cho key khi server coi chúng tương đương; không tự bỏ duplicate query keys vì cách xử lý `?role=user&role=admin` có thể khác giữa proxy/framework.

**Khác biệt thường gây lỗi:** Unicode normalization, chữ hoa/thường trong path, dấu gạch chéo cuối, URL decoding và redirect có thể bị xử lý khác giữa gateway/backend. Khóa dedup không phải bằng chứng hai request có cùng hành vi.

## 6. Đặt ngân sách khám phá và điều kiện dừng

Một crawler đáng tin cần **ngân sách cấp toàn phiên** và **ngân sách riêng theo route/nhóm trạng thái**. Mọi giới hạn sau đều là **ví dụ để học**, không phải ngưỡng mặc định phù hợp mọi hệ thống.

| Ngân sách | Ví dụ khởi đầu | Lý do |
|---|---|---|
| Thời gian toàn phiên | 10–20 phút staging | Tránh chạy không giới hạn |
| Tổng request | 500–2.000 request được phép | Kiểm soát tải và dữ liệu log |
| Tốc độ/concurrency | Bắt đầu thấp, tăng theo SLO và giấy phép test | Tránh ảnh hưởng dịch vụ |
| Số trang mỗi route + role | Trang đầu, vài trang giữa/tiếp theo, trang cuối nếu xác định được | Không duyệt hàng nghìn trang tương đương |
| Số lần dùng cursor | Tối đa 3–5 bước hoặc dừng sớm theo trạng thái | Tránh chuỗi token vô hạn |
| Số locale chuyên sâu | 1 locale chuẩn + các locale khác được chọn theo rủi ro | Không nhân toàn bộ test suite lên số ngôn ngữ |
| Số record mẫu | Chủ sở hữu, người khác, tenant khác, từng trạng thái quan trọng | Vẫn kiểm tra được ranh giới authorization |
| Số lần scroll/load-more | 2–4 vòng có quan sát delta | Tránh infinite scroll trap |
| Số lần không tiến triển | Dừng nếu liên tiếp không có route/state/operation mới | Tập trung vào coverage thay vì số URL |
| Thử lại sau lỗi | Số lần hạn chế, backoff khi `429`/`503` | Tránh tạo load amplification |

Không nên coi các ví dụ 500 request hay 5 trang là “tiêu chuẩn”. Môi trường thực cần ngưỡng theo **quy mô, chính sách vận hành, rate limit, đặc tính endpoint và mức rủi ro**; scanner phải tôn trọng giới hạn đã được cấp phép.

### Điều kiện dừng tích cực

Dừng khám phá nhánh khi:

- API báo `hasNext=false` hoặc không còn link `rel=next` theo hợp đồng.
- Nút “Tiếp” bị disabled và không có trigger tải dữ liệu hợp lệ khác.
- Cursor mới đã gặp hoặc server trả cùng nội dung/next pointer lặp lại theo cách bất thường.
- Liên tiếp nhiều bước không xuất hiện **route template/API operation/UI state** mới.
- Đã đạt ngân sách request/thời gian/scroll cho nhóm endpoint.
- Xuất hiện `429 Too Many Requests` hoặc lỗi hệ thống; giảm tốc/dừng và báo tình trạng.
- Crawler sắp theo link ra ngoài scope hoặc gặp thao tác ghi chưa được phép.
- Session hết hạn và không thể khôi phục bằng cơ chế test hợp lệ.
- Dữ liệu fixture không còn đủ hoặc đã bị thay đổi ngoài kế hoạch.

**Dừng vì đạt coverage** khác **dừng vì lỗi**. Nếu API chỉ trả `401` do login thất bại, không được báo “đã quét hết 5 trang và không có lỗ hổng”. Hệ thống báo cáo phải phân biệt `COMPLETED`, `PARTIAL`, `BLOCKED_BY_AUTH`, `RATE_LIMITED`, `OUT_OF_SCOPE` và `FAILED` theo quy ước của nhóm.

## 7. Quy trình chọn các biến thể đại diện dựa trên rủi ro

Một chiến lược kiểm thử có thể áp dụng **ma trận phân tầng**:

### Tầng A — Phủ chức năng trước

Lập danh mục route/API theo nguồn đáng tin: menu nghiệp vụ, tài liệu OpenAPI/GraphQL, các trang được phát hiện, route router và API inventory. Bảo đảm mỗi nhóm quan trọng có ít nhất **một trường hợp hợp lệ** đi tới handler/operation tương ứng.

### Tầng B — Phủ ranh giới quyền

Với mỗi nhóm resource nhạy cảm, chọn dữ liệu **cùng owner**, **khác owner cùng tenant**, **khác tenant**, role khác và tài nguyên không tồn tại. Ví dụ `GET /api/orders/{id}` chỉ cần một vài ID có chủ đích để đánh giá BOLA, không cần duyệt 10.000 ID.

### Tầng C — Phủ biên phân trang và bộ lọc

Kiểm tra trang đầu, trang cuối (khi biết), ngoài biên, `size` lớn hơn giới hạn, cursor lỗi/hết hạn, thứ tự sort khác nhau và filter có khả năng thay đổi quyền hoặc hiệu suất. Khi API không công khai total count, không cần cố tìm trang cuối bằng tăng offset vô hạn; dùng fixture có tổng số nhỏ hoặc căn cứ `hasNext`/next link.

### Tầng D — Phủ biến thể locale

Chọn locale chuẩn cho các ca bảo mật phổ biến và những locale có **khác biệt đáng kể**: route tách riêng, script phải xử lý ký tự non-ASCII, HTML có dịch, right-to-left layout, fallback path hoặc service/backend khác. Kiểm tra ít nhất sự nhất quán của auth/authorization và cache khi locale thay đổi.

### Tầng E — Phủ các điểm sinh dữ liệu vô hạn

Kiểm tra vòng lặp infinite scroll, calendar, search, event stream bằng ngân sách cứng và phát hiện không tiến triển. Tập trung xác minh có **một đường tới logic mới** hay chỉ tạo thêm bản ghi trên cùng handler.

### Ví dụ ma trận test

| Nhóm | Ca đại diện | Điều muốn chứng minh |
|---|---|---|
| `GET /api/orders` | `page=1` và `page=2`, buyer A | Nút “Tiếp”/response tạo page khác hợp lệ |
| `GET /api/orders` | `page` quá lớn, `size` vượt max | Server giới hạn, xử lý lỗi rõ, không lộ dữ liệu |
| `GET /api/orders` | sort theo trường cho phép và trường không cho phép | Không nội suy tùy ý vào truy vấn; input được validate |
| `GET /api/orders/{id}` | A xem đơn A; B xem đơn A | ALLOW/DENY đúng quyền |
| `GET /api/orders` | Admin T1 với tenant T2 | Không rò dữ liệu hoặc total count khác tenant |
| `GET /{locale}/orders` | `vi`, `en`, locale không hỗ trợ | Route/auth/fallback nhất quán |
| Cursor API | Cursor hợp lệ, lặp, hết hạn/sai, cursor khác role | Không có vòng lặp, không lộ dữ liệu qua cursor |
| Infinite scroll | 3 lần scroll có dữ liệu giả | Route/API mới được ghi, dừng đúng ngân sách |
| GraphQL connection | `Orders` với `first/after`, `AdminExport` riêng | Không gộp các operation cùng URL |

## 8. Thực hành với ZAP: chống spider trap mà vẫn giữ coverage

**OWASP ZAP** có thể khám phá bằng traditional spider, browser-based spider (tên như AJAX Spider/Client Spider tùy phiên bản hoặc add-on) và nhập API definition. Đối với vấn đề phân trang/đa ngôn ngữ, thách thức là **kiểm soát hướng khám phá** và **đánh giá kết quả**, không phải chỉ tăng thời gian crawl.

### Bước 1 — Xác nhận scope và seed

- Tạo context chỉ gồm host/origin staging đã được cấp phép, có tài khoản test và dữ liệu fixture.
- Cấu hình seeds ưu tiên các route có logic mới: danh sách, chi tiết, search, export, profile, admin.
- Tách từng role hoặc ít nhất ghi rõ session nào tạo request; tránh dùng một session rồi suy ra coverage mọi quyền.
- Exclude logout, delete, payment, form submit gây side effect và origin ngoài scope.
- Đặt thời gian, depth và giới hạn crawl theo tính năng công cụ/phiên bản; nếu không có đúng loại ngân sách trong scanner, thực thi bằng **kịch bản điều phối** hoặc wrapper được phép, không giả vờ công cụ có hỗ trợ.

### Bước 2 — Khoanh vùng bẫy

Theo dõi `History/Sites` và nhóm request:

- `/calendar/YYYY/MM` tăng tháng liên tục;
- `page=N` không dừng;
- `?t=timestamp` thay đổi mỗi request;
- `?q=...` tự sinh nhiều từ khóa;
- `/items/{id}` cùng handler cho hàng nghìn bản ghi;
- link chuyển locale rồi chuyển ngược hoặc redirect loop.

Điều chỉnh exclusion/parameter handling và seed: **không quét thêm các giá trị vô hạn** nếu chúng không tạo chức năng mới, nhưng giữ test riêng cho giá trị có ý nghĩa bảo mật. Không exclude cả `/api/orders` vì thấy nhiều trang; như vậy sẽ làm mất handler quan trọng.

### Bước 3 — Kết hợp browser-guided crawl

Một SPA có thể không có link `next` trong HTML; nút “Tải thêm” do JS tạo hoặc API gọi khi scroll. Dùng trình duyệt tự động có kịch bản để đi qua vài bước, đưa request/response thuộc scope vào ZAP proxy. Kiểm tra traffic thực được ghi nhận; nếu ZAP không thấy request dù browser mở trang, cần xem cấu hình proxy, TLS, subdomain API và service worker.

### Bước 4 — Đánh giá và quét theo chính sách

Từ route/template đã chuẩn hóa, chọn kịch bản security testing thay vì active scan tất cả URL sinh ra. **Passive scan** có thể phân tích traffic đã thu được; **active scan** gửi thêm request kiểm thử, có khả năng gây side effect và phải được cấp phép riêng, giới hạn tải/đối tượng. Với API nhiều role, cần test ALLOW/DENY độc lập theo owner/tenant; spider không thể chứng minh authorization đúng chỉ vì thấy trang.

### Bước 5 — Ghi dấu vết giới hạn

Báo cáo nên có: route/API tìm thấy; những query/cursor/locale được chọn; ngân sách đã dùng; điểm dừng; tỷ lệ route trọng yếu đã đi qua; các vùng chưa khám phá và lý do. Một lần quét kết thúc vì timeout nhưng chỉ thăm 1 trong 20 route phải được ghi là **PARTIAL**, không phải “không có lỗ hổng”.

## 9. Ví dụ Playwright: điều hướng phân trang có giới hạn

Giả sử SPA staging hiển thị danh sách đơn hàng qua các locale `vi` và `en`, có nút “Trang tiếp”. Ví dụ TypeScript sau minh họa việc **giới hạn số bước**, quan sát **route API đã phát sinh**, không click thao tác ghi và xác minh mỗi bước tiến triển.

**Giả định:** Test runner đã có phiên của tài khoản buyer test trong browser context an toàn; dữ liệu staging có ít nhất hai trang danh sách. Tên accessible label và đường dẫn phải điều chỉnh theo UI thực. Không chạy kịch bản trên production.

```typescript
// tests/security/discover-pagination.spec.ts
import { test, expect } from '@playwright/test';

const MAX_PAGES_PER_LOCALE = 4;
const LOCALES = ['vi', 'en'];

test('crawl danh sách đọc-only có giới hạn', async ({ page }) => {
  const baseUrl = process.env.DAST_BASE_URL;
  if (!baseUrl) throw new Error('Thiếu staging URL');

  const allowedOrigin = new URL(baseUrl).origin;
  const apiTemplates = new Set<string>();
  let apiRequests = 0;
  const MAX_API_REQUESTS = 80;

  page.on('request', request => {
    const parsed = new URL(request.url());
    if (parsed.origin !== allowedOrigin) return;
    if (!parsed.pathname.startsWith('/api/')) return;
    apiRequests += 1;

    // Chỉ lưu method + pathname, không thu token, query hoặc body.
    // Trong môi trường thật cần sanitize ID/PII có thể có trong path.
    apiTemplates.add(request.method() + ' ' + parsed.pathname);
  });

  for (const locale of LOCALES) {
    // Xác minh đường dẫn cho locale này đã nằm trong scope được phép.
    const target = new URL('/' + locale + '/orders', baseUrl);
    if (target.origin !== allowedOrigin) {
      throw new Error('URL vượt scope');
    }

    await page.goto(target.toString(), { waitUntil: 'domcontentloaded' });
    await expect(page.getByRole('heading', { name: /đơn hàng|orders/i }))
      .toBeVisible();

    let previousMarker = '';
    let reachedEnd = false;

    for (let pageNumber = 1; pageNumber <= MAX_PAGES_PER_LOCALE; pageNumber++) {
      if (apiRequests > MAX_API_REQUESTS) {
        throw new Error('Vượt ngân sách request API');
      }

      // Marker dựa trên ID của dòng đầu tiên trong bộ dữ liệu thử nghiệm.
      // Ở UI thật, dùng data-testid/response marker ổn định.
      const marker = await page.locator('[data-testid="first-order-id"]')
        .textContent();

      if (!marker) throw new Error('Thiếu fixture hoặc danh sách trống');
      if (pageNumber > 1 && marker === previousMarker) {
        throw new Error('Trang không tiến triển; dừng tránh vòng lặp');
      }
      previousMarker = marker;

      // Nút tiếp được phép vì chỉ điều hướng danh sách.
      const next = page.getByRole('button', {
        name: /trang tiếp|next page/i
      });

      if (!(await next.isVisible()) || !(await next.isEnabled())) {
        reachedEnd = true;
        break;
      }

      // Nếu đã đạt ngân sách, dừng mà không click thêm.
      if (pageNumber === MAX_PAGES_PER_LOCALE) break;

      await next.click();
      await expect(page.locator('[data-testid="first-order-id"]'))
        .not.toHaveText(marker);
    }

    console.log('Locale', locale, 'reachedEnd:', reachedEnd);
  }

  console.log('Number of API path observations:', apiTemplates.size);
});
```

**Giới hạn của ví dụ:**

- Dùng `marker` là dòng đầu tiên phù hợp với **fixture cố định**; nếu nhiều trang hợp lệ bắt đầu bằng cùng ID do dữ liệu thay đổi, test có thể báo non-progress giả. Với cursor API, kiểm tra thêm next pointer và response metadata.
- Biến `apiRequests` tăng khi request bắt đầu; một số request có thể vẫn đang xử lý. Mẫu chỉ phát hiện vượt ngưỡng **sau một số bước**, không phải bộ rate limiter thời gian thực. Để đảm bảo ngưỡng cứng, dùng cơ chế điều phối proxy/network hoặc guard trước mỗi action và theo dõi toàn bộ traffic.
- Code không tự đăng nhập. Test phải được cung cấp session hợp lệ bằng fixture/setup an toàn; nếu không, trang login có thể làm assertion fail và kết quả phải ghi **AUTH_FAILURE**.
- Mẫu chỉ quan sát API cùng origin và có prefix `/api/`. Nếu API ở subdomain riêng, cần thêm origin được cấp quyền; không mở rộng wildcard mọi host.
- Ví dụ chỉ ghi số path đã quan sát, nhưng khi cần lưu route templates trong báo cáo phải **ẩn ID, email, token trong pathname**, không chỉ bỏ query. Nếu có GraphQL, thêm operation name được xử lý riêng.
- Locale được lấy trong danh sách cố định; không lặp qua mọi giá trị `lang` có thể tạo ra trên UI.
- Mỗi lần test có thể dùng fixture/role khác; đừng so sánh số lượng endpoint giữa role khi dữ liệu bị quyền che giấu mà chưa hiểu chính sách.

### Thử nghiệm infinite scroll có giới hạn

Đối với giao diện dùng cuộn vô hạn, thay logic “click next” bằng vòng lặp có số vòng tối đa, chờ checkpoint response hoặc item mới có ý nghĩa rồi dừng nếu nhiều vòng liên tiếp không tiến triển. Tránh chỉ dựa trên `scrollHeight` hoặc sleep cố định, vì virtualized lists có thể thay DOM mà chiều cao không đổi, còn polling có thể tăng request nhưng không tăng coverage.

Ví dụ định hướng ngắn:

```typescript
const MAX_SCROLLS = 3;
let noProgress = 0;
let previousCount = await page.locator('[data-testid="order-row"]').count();

for (let i = 0; i < MAX_SCROLLS; i++) {
  await page.locator('[data-testid="orders-scroll-container"]')
    .evaluate(element => element.scrollTop = element.scrollHeight);

  // Chờ một sự kiện/response riêng của ứng dụng trong test thật.
  // Nếu virtualized list giữ số DOM node cố định, dùng item key/cursor.
  const currentCount =
    await page.locator('[data-testid="order-row"]').count();

  noProgress = currentCount > previousCount ? 0 : noProgress + 1;
  previousCount = currentCount;
  if (noProgress >= 2) break;
}
```

Mẫu trên **chưa phải một test hoàn chỉnh cho infinite scroll**: cần chờ việc tải dữ liệu bất đồng bộ để tránh đếm quá sớm; DOM count có thể không tăng trong list ảo hóa. Nó minh họa hai ý chính: **ngân sách cứng** và **tín hiệu không tiến triển**. Khi đưa vào CI, chọn checkpoint phù hợp với implementation hoặc dùng `pageInfo`/cursor trên API test được phép.

## 10. Phân trang và đa ngôn ngữ ảnh hưởng đến kiểm thử bảo mật ra sao?

Một cơ chế khám phá tốt cần chỉ ra những **giá trị đại diện có rủi ro**, không chỉ tìm hết trang.

### 10.1. Rò dữ liệu khi phân trang

Giả sử user A và B thuộc hai tenant. API `GET /api/orders?page=N` phải lọc tenant/owner **trên server** trước khi trả kết quả, không lọc ở UI sau khi tải dữ liệu. Cần kiểm tra:

- Có bản ghi của tenant khác bị lẫn vào trang thứ hai khi sort/filter không?
- `totalCount`, thống kê `hasNext` hoặc cursor có tiết lộ số lượng bản ghi không thuộc quyền không?
- Khi B dùng cursor của A, server áp dụng quyền theo người gọi hay “tin” vị trí đã mã hóa trong cursor?
- Truy vấn `size` lớn có trả thừa dữ liệu hoặc bỏ qua kiểm tra quyền không?
- Export/all pages có dùng một đường API với chính sách khác list view không?

Đừng chỉ test `page=1`: lỗi logic lọc/ghép dữ liệu có thể lộ ở trang sau hoặc khi có sort khác.

### 10.2. Lỗ hổng từ tham số sort/filter/search

SAST có thể phát hiện nơi code nội suy input vào truy vấn, template, filename hoặc URL. DAST xác minh request tương ứng ở runtime. Ví dụ server cho phép `sort=createdAt` hoặc `sort=name`, nhưng lại ghép `sort` trực tiếp thành cú pháp SQL; cần dùng **allowlist tên trường và hướng sắp xếp** thay vì dùng parameter binding cho identifier (placeholder SQL thường chỉ bind giá trị).

Với `q`, chọn input hợp lệ, rỗng, dài theo ngưỡng test, Unicode và các ký tự đặc biệt phù hợp chính sách; không tạo từ khóa ngẫu nhiên vô hạn. Các thử nghiệm có khả năng gây ảnh hưởng hạ tầng phải chạy trong môi trường được phép, có rate limit.

### 10.3. Lỗi khác nhau giữa locale

Ví dụ cùng một mô tả sản phẩm được hiển thị tại `/vi/products/123` và `/en/products/123`. DAST cần kiểm tra output encode theo từng template nếu renderer khác nhau; SAST giúp tìm DOM sinks, render raw HTML, cách xử lý locale từ request. Nếu hai locale dùng đúng cùng component và API nhưng khác text, có thể dùng **một bộ test đầy đủ ở locale chuẩn** cộng **bộ kiểm tra chéo cho locale còn lại**, thay vì nhân toàn bộ kịch bản lên gấp đôi mà không có lý do.

Các tình huống cần test riêng:

- Locale trong path/query không nằm trong allowlist; fallback có an toàn và không tạo redirect loop không?
- Header `Accept-Language` chứa nhiều lựa chọn; server có lấy một giá trị hợp lệ theo hợp đồng không?
- Các route localized giữ cùng yêu cầu auth/authorization và CSRF không?
- Cache có phân biệt **user/tenant** khi nội dung có tính riêng tư, bên cạnh locale không?
- Các giá trị Unicode hoặc URL-encoded có bị xử lý khác giữa gateway và backend không?

Không coi khác biệt câu chữ thuần túy là lỗ hổng; phải xem **tác động bảo mật**.

### 10.4. Tác động tới hiệu năng và tính sẵn sàng

Phân trang vô hạn, không giới hạn kích thước hoặc cho phép sort/filter tùy ý có thể dẫn đến DoS ứng dụng/database. Tuy nhiên, **không sử dụng DAST như stress test ngoài phạm vi**. Kiểm thử giới hạn bằng giá trị biên hợp lý trên staging, có quan sát response time, status code và truy vấn; các bài load test có mục tiêu riêng và phải được vận hành phối hợp.

## 11. Kết hợp SAST, DAST và triage kết quả

**Semgrep/CodeQL:** đọc source để tìm đường dùng input rủi ro, validate thiếu hoặc code path khó thấy ở UI. Ví dụ:

- `pageSize`/`limit` được dùng trong query mà không có giới hạn rõ.
- `sort` đi vào API dựng truy vấn dưới dạng SQL text.
- `locale` hoặc `templateName` được ghép vào đường file/template.
- Authorization chỉ được thực hiện sau khi đã truy vấn/trả danh sách.
- Xử lý cursor/token không ràng buộc với tenant/user hoặc thiếu kiểm tra giới hạn.

Không mặc định scanner sẽ tìm đủ các lỗi này chỉ nhờ tên biến: chất lượng phát hiện phụ thuộc rule/query, mô hình thư viện, ngôn ngữ và độ bao phủ source.

**ZAP và browser-guided DAST:** khám phá luồng thực với những biến thể đại diện đã chọn, quan sát response/cursor/redirect và gửi request test phù hợp. Nó có thể chỉ ra vấn đề về config/runtime mà SAST không biết; ngược lại DAST không chạm hết một nhánh không chứng minh nhánh đó an toàn.

### Ví dụ luồng xử lý finding

Một rule SAST cảnh báo `sort` được nối vào SQL tại `OrderRepository.findPage`.

1. Xác định source: query parameter do người gọi kiểm soát hay chỉ enum nội bộ?
2. Kiểm tra controller có allowlist hoặc map `sort=createdAt` thành cột đã định nghĩa không.
3. Kiểm tra wrapper repository và driver xem tham số được xử lý thế nào.
4. Dùng staging với fixture nhỏ để so behavior của giá trị được phép và không được phép, không cần thử mọi chuỗi sinh ra.
5. Nếu code còn raw SQL và endpoint tiếp cận được, ghi nhận nguy cơ và sửa allowlist.
6. Thêm regression test cho sort hợp lệ/không hợp lệ, rồi chạy lại SAST và DAST/API tests.
7. Gắn bằng chứng với commit/artifact/role/locale, không ghi dữ liệu nhạy cảm.

**False positive** có thể do scanner không hiểu một allowlist mạnh ở wrapper. **False negative** có thể do query đi qua builder/API nội bộ mà rule chưa model. Ghi rõ bằng chứng, cập nhật rule/summary khi thích hợp; không kết luận một scanner “sai” chỉ vì scanner khác không báo.

## 12. Đo coverage và tích hợp vào CI/CD

### Trước khi chạy

Xây **inventory kỳ vọng** từ hợp đồng API, luồng nghiệp vụ, frontend router và người sở hữu sản phẩm. Gán cho mỗi nhóm route:

- Mức rủi ro, chủ sở hữu và dữ liệu cần kiểm tra.
- Phân trang: loại, tham số, quy tắc dừng, giới hạn size.
- Biến thể locale, ngôn ngữ dùng chung/dùng template riêng.
- Những state/role/tenant và fixture quan trọng.
- Ngân sách crawl, exclusion, origin cho phép và action policy.

### Chuỗi xử lý gợi ý

```mermaid
flowchart LR
    A["Pull request / thay đổi API, locale"] --> B["SAST: Semgrep / CodeQL"]
    B --> C["Build + test input/authorization"]
    C --> D["Deploy staging + seed fixture"]
    D --> E["ZAP + browser journeys có ngân sách"]
    E --> F["Normalize + route/state inventory"]
    F --> G["Test biên, role, locale đại diện"]
    G --> H{"Coverage + security gates đạt?"}
    H -->|Không| I["Sửa code/scope/fixture hoặc triage"]
    I --> B
    H -->|Có| J["Promote theo quy trình"]
```

### Các chỉ số cần tách riêng

| Chỉ số | Cách đọc |
|---|---|
| Số request thực hiện | Đo chi phí/tải, **không phải coverage** |
| Số URL duy nhất | Chỉ số thô, dễ tăng do ID/page/locale |
| Số method + route template | Đo phạm vi API có ý nghĩa hơn URL |
| Số business states/role được đi qua | Xác định lỗ hổng về quyền/trạng thái có thể được thử |
| Số locale/route behavior có kiểm chứng | Đo i18n theo tính năng, không nhân vô hạn |
| Số endpoint rủi ro cao có ALLOW/DENY tests | Kết nối discovery với security coverage |
| Tỷ lệ quét bị dừng do budget/timeout | Phân biệt chiến lược chủ động với thiếu coverage |
| Số vòng non-progress và duplicate cursor | Tín hiệu crawler trap hoặc lỗi pagination |
| Số finding đã được xác minh | Ưu tiên chất lượng phát hiện hơn số alert thô |
| Tỷ lệ regression test đạt | Khả năng ngăn lỗi tái phát |

**Chỉ số coverage có mẫu số rõ:**

`Coverage_API = số nhóm method + route template quan trọng đã quan sát/test / tổng số nhóm quan trọng trong phạm vi`

`Coverage_Security = số ca ALLOW/DENY và biên quan trọng đã chạy / tổng số ca quan trọng được thiết kế`

Nếu crawler chỉ biết 20 trong 30 API, việc quét “100% những API đã tìm được” **không** phải 100% coverage toàn ứng dụng.

### Quality gate theo trạng thái

| Kết quả | Cách xử lý |
|---|---|
| Crawl hoàn tất trong budget và đạt phạm vi trọng yếu | Lưu metrics và tiếp tục security gate |
| Đạt budget nhưng còn route rủi ro cao chưa khám phá | **PARTIAL**; bổ sung seed/guided test, không báo sạch |
| Session hết hạn, login fail, response chỉ còn `401` | **BLOCKED_BY_AUTH**; sửa môi trường/test |
| Crawler ra ngoài scope hoặc click thao tác ghi | Dừng, điều tra, sửa policy trước khi chạy lại |
| Cursor lặp và không tiến triển | Dừng nhánh, ghi evidence, kiểm tra API/crawler |
| Có `429`/`503` do tải | Giảm tốc/dừng, phối hợp vận hành; không tăng concurrency |
| SAST/DAST không chạy hoặc report hỏng | **SCAN_FAILED**, không được hiểu là 0 finding |
| Có lỗi rò dữ liệu/authorization đã xác minh | Sửa và thêm regression test trước promote theo policy |
| Test đạt và finding chấp nhận có hạn | Ghi owner, lý do, biện pháp bù, ngày hết hạn |

### Bảo vệ dữ liệu thu thập

Báo cáo ZAP, HAR, screenshot, Playwright trace có thể chứa cookie, token, cursor nhạy cảm, URL ký, email và dữ liệu người dùng. Phải:

- Dùng account và fixture giả, quyền tối thiểu; không đưa production credentials vào crawler.
- Chỉ lưu **method, route template, locale class, trạng thái, status code, counters** khi đủ cho coverage.
- Redact cả **path** và query: một ID hoặc token có thể nằm trong path.
- Không chia sẻ raw HAR/report công khai; phân quyền, mã hóa và đặt hạn lưu.
- Không tăng quyền hoặc mở API khác origin để “đạt coverage” nếu chưa được cấp phép.

## 13. Bài thực hành: thiết kế khám phá hữu hạn cho hệ thống nhiều locale

**Bối cảnh:** Staging của một cửa hàng có:

- Hai locale `vi` và `en` qua path prefix.
- Trang danh sách `/{locale}/orders` dùng `page` và `size`; trang hoạt động dùng cursor; trang sản phẩm dùng infinite scroll.
- API `GET /api/orders/{id}`; buyer A có đơn riêng, buyer B có đơn khác, admin T1 chỉ quản lý tenant T1.
- Một bộ lọc `status`, `sort`; một trang `/calendar/YYYY/MM` có nút “Tháng tiếp” chạy không có điểm cuối tự nhiên.
- Hệ thống chỉ được phép **đọc** dữ liệu trong discovery; thao tác xóa/hủy/duyệt bị cấm.

### Nhiệm vụ 1 — Phân nhóm route

Tạo inventory ít nhất gồm `GET /{locale}/orders`, `GET /api/orders`, `GET /api/orders/{id}`, `GET /api/orders/{id}/events`, `GET /api/products`, `GET /calendar/{year}/{month}`. Ghi thêm HTTP method/operation thực được quan sát; không suy ra rằng mọi URL giao diện đều là API.

### Nhiệm vụ 2 — Chọn dữ liệu đại diện

Chọn dữ liệu giả cho trang đầu, trang tiếp theo, trạng thái `PENDING`/`CANCELED`, đơn của A/B, tenant T1/T2. Kiểm tra page 1/2, `size` hợp lệ và vượt giới hạn, cursor hợp lệ/lặp/sai; không quét đến page một triệu.

### Nhiệm vụ 3 — Ma trận locale

Dùng `vi` làm locale chính cho hành trình đọc danh sách/chi tiết; dùng `en` để xác minh route, auth/authorization, encoding/fallback và một số trạng thái UI đặc thù. Nếu phát hiện hai locale dùng backend khác nhau, mở rộng test security cho từng backend thay vì mặc định tương đương.

### Nhiệm vụ 4 — Budget chống vô hạn

Đặt giới hạn ví dụ 4 page mỗi route/role, 3 lần cuộn, 3 bước cursor, 2 tháng lịch và giới hạn request toàn phiên theo staging SLO. Khi cursor lặp hoặc không có endpoint mới, dừng nhánh. Khi bị rate limit hoặc mất auth, báo **PARTIAL/FAILED**, không tăng tải để bù.

### Nhiệm vụ 5 — Triển khai và kiểm chứng

Chạy browser-guided test trong scope ZAP proxy; xác minh traffic xuất hiện đúng role, locale và handler. Chuẩn hóa route để loại trùng nhưng giữ ca thử B đọc ID đơn của A. Dùng Semgrep/CodeQL tìm sink nghi ngờ với `sort`/`locale`/`size` và đối chiếu test runtime có kiểm soát.

### Nhiệm vụ 6 — Lập báo cáo

Báo cáo nên có bảng:

| Mục | Ví dụ |
|---|---|
| Artifact/môi trường | Commit SHA + staging image digest |
| Role/locale | Buyer A, buyer B, tenant admin; vi/en |
| Endpoint trọng yếu | Danh mục dự kiến và số nhóm đã quan sát |
| Phân trang | Page đầu/tiếp theo/biên; cursor hợp lệ/sai |
| Trạng thái vô hạn | Infinite scroll, calendar và lý do dừng |
| Ngân sách | Số request/thời gian/scroll đã sử dụng |
| Security tests | ALLOW/DENY, giới hạn `size`, sort allowlist, locale fallback |
| Finding | Rule/query ID, evidence, trạng thái triage |
| Gaps | Route chưa đi qua, role/locale chưa xác minh |
| Quyết định | Đạt / thiếu coverage / scanner lỗi / cần sửa |

### Đáp án định hướng

- Đọc đủ 100 trang danh sách của buyer A nhưng không kiểm tra buyer B truy cập đơn A là **thiếu coverage authorization**.
- Chuyển từ `page=1` sang `page=2` làm số URL tăng nhưng không chắc tạo một **endpoint** mới; vẫn cần kiểm tra một vài biên của phân trang.
- Nếu cursor kế tiếp lặp vô hạn, crawler phải dừng và báo sự kiện này; không tự coi response lặp là “đã kiểm thử đủ”.
- Đường `/vi/orders` và `/en/orders` có thể được nhóm về cùng route template khi chung handler; vẫn nên test consistency của auth, fallback, encoding và cache nếu khác biệt bảo mật có thể tồn tại.
- `/calendar/2030/01`, `/calendar/2030/02` không cần mở đến năm 2100 để chứng minh date picker hoạt động; dùng số bước hữu hạn và test biên được xác định.
- Số URL/alert càng nhiều không đương nhiên tốt; tiêu chí là **route/state quan trọng được bao phủ và rủi ro đã được xác minh**.

### Câu hỏi tự kiểm tra

1. **Vì sao URL count không đủ đo attack surface?** Vì phân trang, ID, locale và query có thể tạo vô số URL trên cùng handler; thiếu test quyền vẫn có thể xảy ra.
2. **Có nên xóa tham số `tenantId` khỏi mọi crawl key và cả security tests?** Không. Có thể chuẩn hóa để dedup nhưng phải giữ các biến thể tenant cho kiểm thử quyền.
3. **Tại sao `nextCursor` cần được xử lý khác `page=N`?** Cursor opaque phải lấy từ server, có thể có tính toàn vẹn/thời hạn; crawler không nên tự suy ra giá trị kế tiếp.
4. **Khi infinite scroll tiếp tục sinh request, khi nào dừng?** Khi đạt budget, không có trạng thái mới, cursor lặp, rate limit hoặc điểm dừng theo hợp đồng; ghi rõ lý do.
5. **Chỉ chạy toàn bộ test ở locale `vi` là đủ?** Chưa chắc. Cần đánh giá khác biệt route/template/auth/cache ở locale khác và chọn mẫu theo rủi ro.
6. **Scanner đã hết ngân sách và không có alert, báo trạng thái gì?** Nếu còn khoảng trống quan trọng, báo PARTIAL, không phải “không có lỗ hổng”.
7. **ZAP chưa phát hiện lỗi nhưng CodeQL cảnh báo `sort` đi vào SQL raw. Có thể đóng alert không?** Không. Cần xác minh handler, allowlist, ngữ cảnh build/runtime và thêm test phù hợp.
8. **Nút “Trang tiếp” của UI làm thay đổi dữ liệu ở server do thiết kế lỗi. Có được xem là đọc-only?** Không. Hành vi thực tế mới quyết định mức an toàn; phải sửa scope/kịch bản và điều tra side effect.

## 14. Checklist trước khi kết thúc khám phá

- [ ] Đã có danh mục method + route template và hành trình nghiệp vụ quan trọng với mẫu số coverage rõ.
- [ ] Đã phân biệt page/offset, cursor, infinite scroll, GraphQL connection và stream.
- [ ] Có ngân sách thời gian, request, depth, số trang/cursor/scroll, tốc độ và điều kiện dừng.
- [ ] Đã định nghĩa route/crawl key để giảm trùng mà vẫn giữ test quyền, filter và giá trị biên.
- [ ] Đã nhận diện các bẫy: calendar, search terms, timestamp, cache buster, ID động, redirect loop, polling.
- [ ] Đã chọn locale chuẩn và locale bổ sung theo khác biệt route/template/auth/cache/encoding.
- [ ] Session/login và fixture test đã được xác minh; không trộn role trong một coverage bucket.
- [ ] Crawl có scope/allowlist hành động rõ, không bấm các nút ghi dữ liệu ngoài kế hoạch.
- [ ] Có ca kiểm thử ALLOW/DENY theo owner và tenant, ngoài việc duyệt các trang danh sách.
- [ ] Có bằng chứng về trang đầu/sau/biên, cursor hợp lệ/sai/lặp và trạng thái vô hạn được dừng đúng.
- [ ] Đã đối chiếu Semgrep/CodeQL với các endpoint/parameters thực có từ DAST; triage alert theo code và runtime.
- [ ] Mọi vùng chưa quét được báo là gap, không biến thành zero finding.
- [ ] Report/trace đã được ẩn token, cursor, ID nhạy cảm và dữ liệu cá nhân; artifact có phân quyền và thời hạn.
- [ ] CI/CD có quality gates cho scanner health, coverage trọng yếu, lỗi đã xác minh và ngoại lệ có hạn.

**Kết luận:** Khi khám phá bề mặt tấn công của ứng dụng có phân trang, đa ngôn ngữ và dữ liệu sinh liên tục, điều cần tối ưu không phải **số URL tối đa**, mà là **độ bao phủ hành vi bảo mật trên các nhóm chức năng quan trọng**. Kết hợp route template, mẫu giá trị theo rủi ro, ngân sách hữu hạn và cơ chế nhận biết không tiến triển giúp ZAP/browser crawler không mắc bẫy. SAST bằng Semgrep/CodeQL bổ sung góc nhìn code path và điểm sử dụng tham số, còn DAST và các ca ALLOW/DENY xác minh hành vi của hệ thống đang chạy. Quy trình CI/CD nên ghi rõ điều đã kiểm tra, điều chưa kiểm tra và bằng chứng của từng kết luận.
