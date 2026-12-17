# Xử lý phân trang, giới hạn truy cập và lỗi kết nối

## 1. Bối cảnh: vì sao tích hợp dữ liệu có thể sai dù API vẫn hoạt động?

Trong Business Intelligence (BI), dữ liệu thường được lấy từ ERP, CRM, phần mềm kế toán, hệ thống vận hành và nền tảng số qua API, cơ sở dữ liệu hoặc tệp định kỳ. Một API có thể trả về dữ liệu chính xác cho **một yêu cầu** nhưng luồng tích hợp vẫn tạo báo cáo thiếu hoặc trùng vì chưa lấy hết các trang, gửi quá nhiều yêu cầu, bỏ qua lỗi mạng hoặc lưu sai trạng thái đồng bộ.

Ví dụ, API bán hàng có 8 đơn và chỉ trả tối đa 3 đơn mỗi lần. Nếu chương trình chỉ đọc trang đầu, dashboard ghi nhận 3/8 đơn. Nếu trang thứ hai gặp HTTP `429 Too Many Requests` rồi chương trình chuyển ngay sang trang thứ ba, báo cáo thiếu 3 đơn dù lần chạy cuối có thông báo “thành công”. Nếu đã tải được dữ liệu nhưng mạng ngắt trước khi xác nhận kết quả, chạy lại không an toàn có thể tạo bản ghi trùng.

Bài học thuộc chương **Tích hợp dữ liệu** của module **BUSINESS_INTELLIGENCE** tập trung vào cách vận hành việc lấy dữ liệu đầy đủ, kiểm soát tốc độ và phục hồi có kiểm chứng. Những nguyên tắc này giúp chuẩn hóa dữ liệu đầu vào cho mô hình phân tích, bảng tính Excel và dashboard Power BI, Tableau hoặc Looker, đồng thời bảo đảm lịch cập nhật và chất lượng số liệu phục vụ quyết định kinh doanh.

Sau bài học, người học có thể:

- Phân biệt phân trang **offset/page**, **cursor/token** và **keyset**, chọn cách đọc theo hợp đồng API.
- Lấy đủ các trang mà không bỏ sót, nhân đôi hoặc vô tình thay đổi thứ tự dữ liệu khi nguồn đang cập nhật.
- Tôn trọng hạn mức số yêu cầu, số kết nối đồng thời và tín hiệu `429`/`Retry-After`.
- Phân loại lỗi kết nối, timeout, xác thực và lỗi máy chủ để quyết định dừng, thử lại hoặc chuyển người phụ trách.
- Thiết kế checkpoint, upsert, kiểm tra tổng số bản ghi và giám sát để phục hồi sau lỗi mà vẫn giữ dữ liệu đúng.

## 2. Khảo sát hợp đồng API trước khi viết chương trình lấy dữ liệu

Đừng suy ra hành vi API chỉ từ một lần gọi thử. Trước khi xây pipeline, phải xác minh tài liệu hoặc kết quả kiểm tra từ hệ thống nguồn:

| Nội dung khảo sát | Câu hỏi cần trả lời | Ví dụ minh họa |
| --- | --- | --- |
| Endpoint và quyền | Endpoint nào chứa đơn/dòng hàng? Tài khoản được phép đọc những trường nào? | `GET /v1/orders`, quyền chỉ đọc |
| Grain và khóa | Một phần tử trả về là đơn hay dòng hàng? Khóa duy nhất trong phạm vi nào? | Một dòng/`order_id`, khóa ghép `tenant_id + order_id` khi có nhiều công ty |
| Kích thước trang | `limit`, `page_size` tối đa; số thứ tự trang bắt đầu từ 0 hay 1? | Tối đa 100 bản ghi/trang, `page` từ 1 |
| Kiểu phân trang | `page`/`offset`, `next_cursor`, đường dẫn `next` hay khóa sắp xếp? | Response có `next_cursor` |
| Điều kiện kết thúc | Hết dữ liệu khi nào? Có trả trang rỗng với token tiếp không? | Dừng khi `next_cursor = null` |
| Thứ tự và tính nhất quán | Có `ORDER BY` ổn định, snapshot hay bản ghi thay đổi trong lúc đọc không? | Sắp theo `updated_at, id` tăng dần |
| Lọc gia tăng | Có `updated_since`, khoảng thời gian hay CDC? Hỗ trợ cập nhật/xóa ra sao? | Lọc theo `updated_at` có biên thời gian |
| Hạn mức | Quota theo token, tài khoản, tenant, endpoint hay IP? Có giới hạn đồng thời? | 120 request/phút/tài khoản; tối đa 3 yêu cầu đồng thời |
| Tín hiệu lỗi | API trả `429`, `Retry-After`, mã lỗi nội bộ nào? Token có hết hạn? | `Retry-After: 15` giây |
| Vận hành và bảo mật | Dữ liệu giữ lại bao lâu, ai trực lỗi, thông tin nào không được ghi log? | Không ghi token hay thông tin nhận diện cá nhân vào log |

Đồng thời cần thống nhất **kỳ dữ liệu và độ mới yêu cầu**: ví dụ doanh thu hôm trước phải nạp và đối soát xong trước 07:30 để dashboard cập nhật trước 08:00. Không nên hứa báo cáo theo thời gian thực khi quota chỉ cho phép đọc một phần dữ liệu trong mỗi khoảng thời gian.

### 2.1. Phân biệt lỗi lấy dữ liệu với lỗi nghiệp vụ

**Lỗi kỹ thuật** gồm timeout, lỗi DNS/TLS, HTTP `500`, token hết hạn hoặc kết nối bị đóng. **Lỗi dữ liệu** gồm thiếu khóa, trạng thái đơn không được định nghĩa, tiền tệ sai hoặc bản ghi không thuộc khoảng thời gian yêu cầu. **Lỗi nghiệp vụ** xuất hiện khi số đơn trong ERP và số doanh thu kế toán khác nhau vì ngày ghi nhận hoặc chính sách khác nhau.

Ba loại lỗi cần có xử lý khác nhau. Retry có thể giúp yêu cầu timeout thành công, nhưng không sửa được mã cửa hàng không tồn tại hoặc một công thức KPI sai. Ngược lại, khóa xử lý lỗi dữ liệu không được biến toàn bộ lỗi nguồn thành số `0` rồi công bố như dữ liệu đầy đủ.

## 3. Xử lý phân trang để lấy đầy đủ dữ liệu

Một API phân trang chia một tập kết quả thành nhiều phần. Chương trình phải hiểu chính xác **cách lấy trang tiếp theo**, **cách nhận biết đã hết**, **thứ tự dữ liệu** và **điều gì xảy ra khi dữ liệu nguồn thay đổi**.

| Cơ chế | Cách gọi minh họa | Ưu điểm | Rủi ro và điều kiện sử dụng |
| --- | --- | --- | --- |
| **Page/offset** | `?page=1&page_size=100` hoặc `?offset=100&limit=100` | Dễ hiểu; thuận tiện cho danh sách tương đối tĩnh | Chèn/xóa bản ghi trong lúc quét dễ làm lệch vị trí, bỏ sót/trùng; offset lớn có thể chậm |
| **Cursor/next token** | Gửi `cursor` do response trang trước cấp | Phù hợp API có trạng thái quét nhất quán; không tự tính vị trí | Token có thể hết hạn; phải dùng đúng token và quy tắc kết thúc của API |
| **Keyset/seek** | Lấy phần tử có `(updated_at, id)` lớn hơn khóa đã xử lý | Ổn định với khóa sắp xếp duy nhất; thích hợp duyệt dữ liệu lớn | Phải có thứ tự cố định, khóa so sánh đầy đủ, chính sách với dữ liệu sửa/xóa và ranh giới |
| **Phân vùng thời gian** | Duyệt từng khoảng `[start, end)` rồi phân trang bên trong | Dễ nạp bù, đối soát và kiểm soát độ lớn mỗi đợt | Không thay thế phân trang; cần xử lý dữ liệu đến muộn, cập nhật hồi tố |

### 3.1. Page/offset: dễ làm nhưng phải coi chừng dữ liệu biến động

Ví dụ API trả trang theo `created_at DESC`, mỗi trang 3 đơn. Lần đầu trang 1 là `O108, O107, O106`; trước khi lấy trang 2, một đơn `O109` mới được thêm ở đầu danh sách. Yêu cầu `offset=3` lúc này có thể trả lại `O106` cùng các đơn cũ, gây **trùng**, và một số trường hợp chèn/xóa có thể gây **thiếu**.

Khi chỉ có offset, nên yêu cầu API hỗ trợ **snapshot tại một thời điểm**, hoặc chốt phạm vi thời gian và sắp xếp ổn định có khóa phụ duy nhất. Vẫn cần xử lý chạy lại và đối soát, vì chỉ cố định điều kiện lọc không nhất thiết đóng băng nguồn nếu bản ghi bên trong khoảng có thể thay đổi.

Không mặc định `page=0` hoặc `page=1`; không mặc định API luôn trả đúng `page_size`; không coi số lượng dòng ít hơn giới hạn là dấu hiệu kết thúc nếu tài liệu yêu cầu đi theo trường `has_more` hoặc liên kết `next`.

### 3.2. Cursor: đi theo token do nguồn trả về

Một response giả định:

```json
{
  "items": [
    {"order_id": "O101", "amount_vnd": 500000},
    {"order_id": "O102", "amount_vnd": 200000},
    {"order_id": "O103", "amount_vnd": 300000}
  ],
  "next_cursor": "cursor-page-2"
}
```

Chương trình gửi `cursor-page-2` ở lần gọi kế tiếp. Nếu trang sau có `next_cursor = null`, kết thúc theo hợp đồng đã thống nhất. **Không tự chế token**, không giả định token có thể giải mã thành số thứ tự, và không tự nối đường dẫn lạ nếu API trả về URL `next`: phải kiểm tra URL thuộc máy chủ/dịch vụ đã được cho phép trước khi gửi thông tin xác thực.

Vì cursor có thể hết hạn hoặc phụ thuộc phiên truy vấn, cần ghi nhận thời điểm và chính sách hết hạn. Nếu checkpoint chứa cursor cũ không còn hợp lệ, không được âm thầm bỏ qua phần dữ liệu còn lại. Có thể **khởi động lại cửa sổ đọc bằng khóa/điểm mốc ổn định và upsert**, hoặc dùng chiến lược nạp bù do hệ thống nguồn hỗ trợ.

### 3.3. Keyset và khóa đồng hạng thời gian

Nếu API hoặc cơ sở dữ liệu hỗ trợ sắp tăng theo hai cột `updated_at` và `id`, truy vấn minh họa:

```sql
SELECT id, updated_at, amount_vnd, status
FROM source_orders
WHERE updated_at < :window_end
  AND (
      updated_at > :last_updated_at
      OR (updated_at = :last_updated_at AND id > :last_id)
  )
ORDER BY updated_at, id
LIMIT :page_size;
```

`last_updated_at` và `last_id` là khóa của **bản ghi cuối cùng đã lưu thành công**, không phải khóa vừa nhận được qua mạng. Phải có quy tắc rõ cho lần đầu chưa có checkpoint và dạng thời gian/độ chính xác của timestamp; `id` phải so sánh được nhất quán trong cùng phạm vi tenant.

Nếu chỉ dùng `updated_at > last_updated_at`, các đơn có cùng timestamp với bản ghi cuối trang có thể bị **bỏ sót**. Nếu chỉ dùng `>=` mà không có khóa phụ và dedupe, một phần trang có thể bị lặp mãi. Với nguồn thường xuyên sửa bản ghi, cần chốt `window_end`, lưu quy tắc nạp lại vùng chồng lấn và xử lý xóa; keyset không tự bảo đảm ảnh chụp nhất quán khi dữ liệu thay đổi trong quá trình duyệt.

### 3.4. Trang rỗng, trang lặp và kết thúc luồng

Quy tắc kết thúc phải lấy từ **hợp đồng API**. Với API cursor, một trang rỗng đôi khi vẫn có `next_cursor`; với API page, `has_more=false` có thể là cờ kết thúc chính xác hơn việc so số dòng. Cần thêm các chốt an toàn:

- Không xử lý hai lần cùng `event_id`/`order_id` trong bảng đích nếu KPI yêu cầu một bản ghi hiện hành trên khóa đó.
- Phát hiện `next_cursor` không đổi, token lặp hoặc đường đi phân trang xoay vòng; báo lỗi thay vì lặp vô hạn.
- Giới hạn số trang/số bản ghi/thời lượng hợp lý cho một đợt và cảnh báo khi vượt ngưỡng bất thường.
- Kiểm tra số trang, số dòng tải, số dòng duy nhất và số dòng lỗi sau khi kết thúc; không đồng nhất số dòng nhận về với số đơn hợp lệ.

## 4. Giới hạn truy cập: kiểm soát nhịp gửi yêu cầu

API thường áp **rate limit** để bảo vệ hệ thống nguồn. Có dịch vụ giới hạn request/phút, có dịch vụ giới hạn theo ngày, theo quota token, theo tenant hoặc theo số kết nối đồng thời. Các giới hạn này **có thể áp đồng thời**, nên tăng `page_size` hoặc thêm nhiều worker chưa chắc làm nạp nhanh hơn.

Ví dụ nguồn cho phép **60 request/phút trên cùng tài khoản** và tối đa **2 request đồng thời**. Nếu hai pipeline báo cáo và một ứng dụng vận hành cùng sử dụng tài khoản đó, cả ba cùng chia quota. Cấu hình mỗi pipeline chạy 60 request/phút sẽ gây `429`, kể cả khi từng pipeline tự tin rằng mình nằm trong hạn mức riêng.

### 4.1. Phòng ngừa 429 ngay từ phía client

Một bộ điều tiết (*rate limiter*) dùng chung theo đúng phạm vi quota nên:

1. Lập lịch lấy trang theo ngân sách request được phép, tính cả yêu cầu retry và các endpoint khác cùng chia hạn mức.
2. Khống chế số yêu cầu đồng thời; không tạo nhiều kết nối vượt giới hạn chỉ vì có nhiều trang.
3. Đọc các header quota/resets nếu API cung cấp, nhưng xem chúng theo ý nghĩa riêng của dịch vụ thay vì giả định mọi API dùng chung định dạng.
4. Dành một phần khả năng xử lý cho thao tác nghiệp vụ quan trọng nếu hệ thống nguồn và đơn vị vận hành yêu cầu.
5. Giám sát số `429`, thời gian đợi, tỷ lệ retry và thời gian hoàn thành đợt so với SLA báo cáo.

**Throttle** là chủ động giảm tốc để không vượt quota. **Backpressure** là khiến các bước trước chậm lại hoặc tạm ngừng khi bước sau (ghi vào kho, hàng đợi, API) không theo kịp. Nếu chỉ tải thật nhanh vào bộ nhớ mà không kiểm soát khả năng ghi, pipeline có thể hết RAM dù nguồn API hoàn toàn bình thường.

### 4.2. Đọc đúng HTTP 429 và Retry-After

`429 Too Many Requests` là tín hiệu phải **chờ trước khi gọi lại**. Header `Retry-After` có thể là **số giây** hoặc **một thời điểm HTTP-date**. Ví dụ:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 15
```

Trong ví dụ, client cần trì hoãn lần thử tiếp ít nhất theo chỉ dẫn của dịch vụ, đồng thời vẫn tôn trọng hạn mức chung. Nếu response không có `Retry-After`, dùng chính sách retry có giới hạn với **exponential backoff** và *jitter* (thời gian ngẫu nhiên) để nhiều worker không đồng loạt gửi lại. Nếu có cả thời gian chờ từ rate limiter và `Retry-After`, phải chờ đủ **cả hai điều kiện**, không chọn thời gian ngắn hơn để cố vượt rào.

Ví dụ chính sách minh họa: thời gian nền `1 giây`, tăng theo `2^(attempt−1)`, tối đa `30 giây`, nhân thêm một hệ số ngẫu nhiên phù hợp. Đây chỉ là **giới hạn thử lại cục bộ**; header của máy chủ và hạn mức/deadline toàn đợt vẫn có quyền quyết định thời điểm tiếp tục. Không retry mãi: đặt số lần thử tối đa, ngân sách thời gian và cơ chế báo lỗi khi hết ngân sách.

## 5. Phân loại lỗi và lựa chọn hành động

Một lỗi HTTP hay lỗi socket không nên được chuyển thành “không có dữ liệu”. Phải phân biệt yêu cầu cần sửa cấu hình với lỗi tạm thời có thể thử lại.

| Tín hiệu | Ý nghĩa thường gặp | Hành động khuyến nghị |
| --- | --- | --- |
| `200 OK` nhưng JSON thiếu khóa/trang | Response không đáp ứng hợp đồng dữ liệu | Cách ly payload, báo lỗi schema; không tự đánh dấu hoàn thành trang |
| `204 No Content` | Response không có body | Chỉ coi là hết dữ liệu nếu endpoint quy định như vậy; nếu không, báo bất thường |
| `400 Bad Request` / `422` | Tham số lọc, format hoặc quy tắc validate không hợp lệ | Dừng và sửa yêu cầu/hợp đồng; retry nguyên xi thường vô ích |
| `401 Unauthorized` | Token hết hạn hoặc thiếu xác thực | Làm mới token theo cơ chế được phép rồi thử lại có giới hạn; thất bại thì dừng |
| `403 Forbidden` | Không đủ quyền hoặc policy chặn | Dừng, báo chủ nguồn/quản trị; không vòng lặp retry |
| `404 Not Found` | Endpoint/tài nguyên không tồn tại | Kiểm tra đường dẫn và nghiệp vụ; chỉ bỏ qua khi API định nghĩa rõ |
| `408 Request Timeout`, `502`, `503`, `504` | Gateway/máy chủ tạm thời không phản hồi | Retry có backoff, jitter và ngân sách; tôn trọng `Retry-After` nếu có |
| `429 Too Many Requests` | Vượt quota truy cập | Chờ theo chính sách máy chủ và rate limiter, rồi thử lại **cùng trang** |
| `500 Internal Server Error` | Lỗi nguồn, đôi khi tạm thời | Retry hạn chế với yêu cầu đọc an toàn; nếu lặp lại, cảnh báo chủ nguồn |
| DNS, kết nối reset, TLS, timeout client | Không kết nối được hoặc không hoàn thành yêu cầu | Retry có điều kiện với lỗi mạng tạm thời; lỗi chứng chỉ/cấu hình cần sửa, không bỏ qua TLS |
| `409 Conflict` hoặc mã riêng của dịch vụ | Xung đột phiên, phiên bản hoặc trạng thái tài nguyên | Đọc hợp đồng API; có thể cần đồng bộ lại mốc hoặc dừng để xử lý |

`Retry-After` cũng có thể xuất hiện ở phản hồi `503`, không chỉ ở `429`. Một phản hồi HTTP thành công nhưng chỉ trả một phần dữ liệu theo quy ước riêng của API vẫn cần xử lý theo hợp đồng. Đừng coi tất cả mã `2xx` là bằng chứng rằng **toàn bộ lô** đã được lấy đầy đủ.

### 5.1. Thiết lập timeout theo từng giai đoạn

Một yêu cầu có thể gặp lỗi trong giai đoạn **kết nối** hoặc lúc **đọc phản hồi**. Có thể cấu hình connect timeout và read timeout riêng; ví dụ minh họa `5 giây` để kết nối, `30 giây` để chờ dữ liệu, tùy đặc điểm API. Timeout không chứng minh máy chủ chưa xử lý yêu cầu: client chỉ biết mình chưa nhận được kết quả hoàn chỉnh.

Với **GET chỉ đọc** và cùng bộ lọc/cursor, retry thường an toàn về mặt tác động nguồn, nhưng kết quả có thể thay đổi nếu nguồn không cung cấp snapshot nhất quán. Với thao tác ghi như **POST tạo đối tượng**, không tự động retry sau timeout nếu API không hỗ trợ **idempotency key** hoặc cơ chế kiểm tra kết quả, vì yêu cầu đầu có thể đã thành công ở máy chủ.

### 5.2. Khi hết ngân sách thử lại

Nếu trang thứ hai vẫn lỗi sau số lần thử cho phép, pipeline cần lưu **trạng thái FAILED/PARTIAL**, trang/cursor chưa hoàn thành, nguyên nhân và thông tin để chạy lại. Không xuất bản dashboard như dữ liệu đầy đủ. Có thể giữ bản báo cáo cuối cùng đã xác minh, ghi ngày dữ liệu đã chốt và cảnh báo cập nhật trễ; lựa chọn này cần phù hợp chính sách công bố của tổ chức.

Lỗi phân trang hay giới hạn kéo dài cũng là tín hiệu kiến trúc: có thể cần giảm tần suất, yêu cầu bulk export, áp dụng incremental sync hoặc tăng quota qua chủ nguồn thay vì cố tăng số lần retry.

## 6. Checkpoint và idempotency: chạy lại không bỏ sót, không nhân dòng

**Checkpoint** lưu vị trí đã xử lý an toàn để tiếp tục sau khi bị gián đoạn. **Idempotency** nghĩa là xử lý lại cùng dữ liệu vẫn tạo ra trạng thái đích như chỉ xử lý một lần. Hai thuộc tính này quan trọng hơn việc ghi nhanh từng trang.

### 6.1. Quy tắc thứ tự đúng

Đối với một trang dữ liệu:

1. Gửi yêu cầu với cùng bộ lọc, cửa sổ thời gian và cursor của trang cần đọc.
2. Kiểm tra HTTP status, cấu trúc JSON, grain, khóa định danh và bản ghi bất thường.
3. Ghi dữ liệu vào vùng raw/staging và **merge/upsert theo khóa** hoặc áp chính sách sự kiện/phiên bản đã quy định.
4. Chỉ **sau khi ghi bền vững thành công** mới cập nhật checkpoint sang trang/khóa tiếp theo.
5. Lặp lại đến khi tín hiệu kết thúc đúng hợp đồng; sau đó chạy đối soát và đánh dấu **COMPLETE** cho cửa sổ dữ liệu.

Nếu bảng đích và checkpoint cùng nằm trong cơ sở dữ liệu hỗ trợ giao dịch, nên commit chúng trong **cùng transaction**. Nếu chúng ở hai hệ thống khác nhau, không được giả định có atomic transaction xuyên hệ thống: thiết kế ghi idempotent và cho phép đọc lại trang cuối khi phục hồi.

**Sai thứ tự nguy hiểm:** lưu `next_cursor` **trước khi** ghi trang hiện tại. Nếu hệ thống ngắt ngay sau checkpoint, lần chạy sau sẽ bắt đầu ở trang kế tiếp và **mất vĩnh viễn trang chưa lưu**. Ngược lại, ghi trang thành công nhưng checkpoint chưa cập nhật có thể dẫn đến tải lại trang đó; nếu upsert an toàn, kết quả cuối không bị trùng.

### 6.2. Minh họa logic điều phối bằng pseudocode

```text
window = load_or_create_fixed_window()
cursor = load_checkpoint(window)       # null nếu là lần đầu
status = RUNNING

while true:
    rate_limiter.acquire()
    response = request_same_page_with_bounded_retry(
        window=window,
        cursor=cursor,
        timeout=(connect_timeout, read_timeout),
        respect_retry_after=true
    )

    if response.failed:
        save_failure(window, cursor, response.reason)
        stop_without_marking_complete()

    page = validate_response_contract(response)
    next_cursor = page.next_cursor
    assert_no_pagination_loop(cursor, next_cursor)

    transaction_or_idempotent_commit:
        validate_and_upsert(page.items, business_key_and_version)
        save_checkpoint(window, next_cursor, page_metadata)

    if page.has_finished_according_to_api_contract:
        break
    cursor = next_cursor

reconcile_counts_and_quality(window)
if every_required_check_passes:
    mark_window_complete_and_publish_refresh_signal()
else:
    mark_window_blocked_and_alert()
```

Pseudocode này thể hiện **trật tự trách nhiệm**, không phải thư viện chạy được trực tiếp. Trong triển khai thực tế, cần cố định snapshot/bộ lọc, xử lý token hết hạn, xác định khóa gồm tenant khi cần, và bảo đảm trang có `next_cursor = null` chỉ được đánh dấu hoàn thành **sau** khi dữ liệu của trang cuối đã lưu và kiểm tra.

### 6.3. Incremental sync phải xét cập nhật hồi tố

Nhiều bảng CRM/ERP có `created_at` và `updated_at`; nếu chỉ lấy các bản ghi có `created_at` mới hơn lần nạp trước, sẽ bỏ sót đơn cũ vừa thay đổi trạng thái hoặc nhận khoản hoàn tiền. Thường cần:

- Chốt cửa sổ xử lý **`[window_start, window_end)`** theo `updated_at` hoặc quy tắc CDC đã được nguồn hỗ trợ.
- Giữ `window_end` cố định trong toàn bộ lần quét; tránh để dữ liệu mới chen vào ngay lúc phân trang.
- Dùng một khoảng chồng lấn có kiểm soát khi nạp lại (ví dụ đọc lại một khoảng cập nhật gần đây) và upsert để tránh mất thay đổi đến muộn.
- Xử lý **xóa mềm, tombstone hoặc sự kiện xóa** nếu API cung cấp, thay vì chỉ chèn/sửa rồi giữ mãi bản ghi đã bị xóa khỏi nguồn.
- Lưu watermark và cursor sau khi trang cuối của khoảng đọc được ghi thành công, đồng thời có kế hoạch nạp bù khi nguồn chỉnh sửa sâu vào lịch sử.

Không phải API nào cũng bảo đảm `updated_at` chính xác hoặc trả dữ liệu theo snapshot. Nếu không có cách lấy thay đổi đáng tin cậy, cân nhắc chạy lại theo vùng thời gian có đối soát, đối chiếu snapshot hoặc yêu cầu hệ thống nguồn cung cấp bulk export/CDC.

## 7. Ví dụ chạy thực tế: API đơn hàng bị 429 và 503

**Dữ liệu giả định để học tập:** API ERP có **8 đơn hàng** trong một cửa sổ dữ liệu đã chốt, mỗi đơn có `order_id` duy nhất, mỗi trang tối đa **3 đơn**, dùng cursor. Mục tiêu của pipeline là lấy đủ đơn để làm bảng doanh thu theo ngày trong dashboard; tất cả số tiền minh họa đều bằng **VND**.

| Đơn | Doanh thu thuần đã chuẩn hóa (VND) |
| --- | ---: |
| O101 | 100.000 |
| O102 | 200.000 |
| O103 | 300.000 |
| O104 | 400.000 |
| O105 | 500.000 |
| O106 | 600.000 |
| O107 | 700.000 |
| O108 | 800.000 |

Diễn biến yêu cầu và checkpoint:

| Bước | Phản hồi | Hành động đúng | Checkpoint sau bước |
| --- | --- | --- | --- |
| 1. Lấy trang đầu | `200`: O101–O103; `next_cursor=C2` | Validate, upsert 3 đơn, lưu `C2` | `C2` |
| 2. Gọi `C2` lần đầu | `429`, `Retry-After: 15` | Chờ đủ hạn mức; **không đổi cursor** | `C2` |
| 3. Thử lại `C2` | `200`: O104–O106; `next_cursor=C3` | Upsert 3 đơn, rồi lưu `C3` | `C3` |
| 4. Gọi `C3` lần đầu | `503 Service Unavailable` | Retry có backoff, giới hạn số lần | `C3` |
| 5. Thử lại `C3` | `200`: O107–O108; `next_cursor=null` | Upsert 2 đơn và lưu dấu trang cuối | Kết thúc phân trang |
| 6. Đối soát cửa sổ | 8 đơn duy nhất; tổng `3.600.000` VND | Đánh dấu COMPLETE, cho phép cập nhật báo cáo | COMPLETE |

Kiểm tra phép cộng: `100.000 + 200.000 + 300.000 + 400.000 + 500.000 + 600.000 + 700.000 + 800.000 = 3.600.000 VND`. Tổng trên chỉ là **kết quả mong đợi của dữ liệu mẫu**, trong hệ thống thật phải đối chiếu nguồn/số kiểm soát đã thống nhất. Lần thử thất bại `429` hoặc `503` **không tạo thêm đơn**, vì chương trình chỉ commit trang có dữ liệu hợp lệ và upsert theo khóa.

Nếu chương trình nhảy qua trang `C2` sau `429`, sẽ chỉ lưu **5 đơn** và tổng doanh thu thiếu `1.500.000 VND` (`O104–O106`). Nếu checkpoint sang `C3` trước khi ghi O104–O106 rồi hệ thống ngắt, lần phục hồi cũng có thể bỏ qua đúng ba đơn này. Hai lỗi này thường chỉ được phát hiện khi có đối soát theo **khóa duy nhất, số lượng và tổng tiền**.

### 7.1. Ví dụ truy vấn kiểm tra sau khi nạp

Giả sử `stg_orders` đã là bảng **một dòng cho một `order_id` hiện hành** và `batch_id` xác định cửa sổ nạp. Có thể dùng truy vấn kiểm tra tổng quát:

```sql
SELECT
    COUNT(*) AS row_count,
    COUNT(DISTINCT order_id) AS unique_order_count,
    SUM(CASE WHEN order_id IS NULL THEN 1 ELSE 0 END) AS missing_key_count,
    SUM(net_revenue_vnd) AS net_revenue_vnd
FROM stg_orders
WHERE batch_id = 'ERP_WINDOW_SAMPLE';
```

Với dữ liệu mẫu, mong đợi `row_count = 8`, `unique_order_count = 8`, `missing_key_count = 0`, `net_revenue_vnd = 3.600.000`. Nếu bảng chứa nhiều **phiên bản** cùng đơn hoặc nhiều tenant, cần thay điều kiện/kết cấu khóa trước khi áp kiểm tra. **Lưu ý:** không chỉ dựa vào `COUNT(DISTINCT)`; dữ liệu có thể thiếu một đơn và thừa một đơn khác nhưng vẫn có số lượng bằng nhau. Nên đối chiếu danh sách khóa hoặc checksum/tổng kiểm soát phù hợp với nguồn khi có điều kiện.

## 8. Giám sát chất lượng và độ mới của luồng tích hợp

Một pipeline kết thúc không lỗi kỹ thuật chưa đủ để công bố số liệu. Nên theo dõi cả **chất lượng dữ liệu** lẫn **sức khỏe kết nối**:

| Nhóm theo dõi | Chỉ số/log nên ghi | Cách dùng |
| --- | --- | --- |
| Phân trang | Số trang, token/cursor tham chiếu an toàn, số bản ghi từng trang, kết thúc theo hợp đồng | Phát hiện bỏ trang, trang lặp, số lượng bất thường |
| Rate limit | Số `429`, thời gian chờ, quota còn lại nếu có, request/phút, concurrency | Điều chỉnh lịch gọi và chia quota giữa các pipeline |
| Lỗi mạng | Timeout, lỗi DNS/TLS, số lần thử, mã HTTP, tỷ lệ thất bại | Phân biệt lỗi cấu hình với nguồn tạm thời không sẵn sàng |
| Dữ liệu | Dòng tải, dòng duy nhất, upsert mới/sửa, bản ghi lỗi, khóa thiếu | Đối soát trước khi xuất bản KPI |
| Thời gian | `window_start`, `window_end`, `source_data_as_of`, `last_successful_refresh` | Biết số liệu thực tế đã bao phủ tới đâu |
| Trạng thái đợt | `RUNNING`, `PARTIAL`, `FAILED`, `COMPLETE`, thời gian bắt đầu/kết thúc | Ngăn dashboard hiểu lầm đợt lỗi thành thành công |

Nên có **correlation ID/job ID** xuyên suốt để tìm các lần gọi cùng một đợt, nhưng log không chứa token, mật khẩu, toàn bộ URL có query bí mật hoặc dữ liệu nhận diện cá nhân không cần thiết. Dùng tài khoản dịch vụ với quyền tối thiểu và kênh mã hóa TLS. Khi token hết hạn, làm mới theo cơ chế được cấp phép; không tắt kiểm tra chứng chỉ để tránh lỗi kết nối.

### 8.1. Khi nào có thể cho dashboard làm mới?

Ví dụ báo cáo phải sẵn sàng **08:00 mỗi ngày**: luồng đơn hàng cần lấy xong các trang, upsert và đối soát trước giờ phát hành. Nếu đợt hôm nay gặp `429` quá lâu hoặc lỗi nguồn liên tục, có thể:

1. Tiếp tục dùng **bản dữ liệu đã xác minh gần nhất** theo chính sách công bố, hiển thị rõ ngày/giờ dữ liệu và cảnh báo độ trễ.
2. Ngừng cập nhật các KPI phụ thuộc nguồn chưa hoàn tất, ghi trạng thái **chưa cập nhật đủ**, gửi cảnh báo cho người vận hành.
3. Chỉ nâng `last_successful_refresh` và tín hiệu công bố khi mọi kiểm tra bắt buộc của đợt được đánh dấu **COMPLETE**.

Excel, Power BI, Tableau và Looker có thể truy vấn hoặc làm mới từ các bảng đã chuẩn hóa. Dù công cụ trình bày có chức năng tự refresh, **refresh thành công không đồng nghĩa API nguồn đã được quét hết**. Cần cho lớp hiển thị biết thời gian bao phủ và trạng thái tính đầy đủ của nguồn.

## 9. Checklist triển khai và kiểm thử các trường hợp ranh giới

Trước khi chạy định kỳ, nên kiểm thử ít nhất những tình huống dưới đây với dữ liệu mẫu hoặc API thử nghiệm được phép:

| Tình huống | Kết quả kỳ vọng |
| --- | --- |
| Tổng 8 bản ghi, `page_size=3` | Lấy 3 trang chứa 3, 3, 2 bản ghi; lưu đủ 8 khóa duy nhất |
| Trang cuối không đủ số lượng; có hoặc không có next token | Tuân thủ cờ kết thúc chính thức của API |
| Trang rỗng nhưng API còn `next_cursor` | Không tự coi là kết thúc nếu hợp đồng yêu cầu theo cursor |
| Cursor lặp hoặc không tiến | Dừng có cảnh báo, không vòng lặp vô hạn |
| `429` với `Retry-After` | Chờ đúng hạn mức rồi gọi lại **cùng trang** |
| `503`/timeout rồi phục hồi | Retry có ngân sách, không nhảy trang; dữ liệu cuối không trùng |
| Token hết hạn, `401`, hoặc thiếu quyền `403` | Xử lý xác thực theo chính sách hoặc dừng; không bỏ qua dữ liệu |
| Mất kết nối sau khi ghi nhưng trước checkpoint | Tải lại an toàn bằng upsert; tổng dòng không tăng sai |
| Checkpoint cũ với cursor đã hết hạn | Có chiến lược khởi động lại/nạp bù, không giả vờ tiếp tục thành công |
| Nguồn thêm/sửa/xóa khi đang phân trang | Kiểm thử snapshot, sắp xếp và chính sách xử lý thay đổi hồi tố |
| Join dữ liệu lên KPI có nhiều bảng | Số đơn và tổng tiền sau join vẫn theo grain và phạm vi đúng |
| Kết thúc nhưng thiếu một khóa, thừa khóa khác | Kiểm tra đối chiếu khóa/tổng nguồn, không chỉ so số dòng |

**Tiêu chí nghiệm thu tổng quát:** Mỗi cửa sổ dữ liệu phải có điểm bắt đầu/kết thúc cố định, quy tắc phân trang minh bạch, retry có giới hạn, checkpoint phục hồi được, bộ kiểm tra dữ liệu và người chịu trách nhiệm khi đợt thất bại. Không đánh dấu **COMPLETE** khi chỉ mới thực hiện được một phần các yêu cầu.

## 10. Bài thực hành và phần tự đối chiếu

**Tình huống giả định:** Nhóm BI lấy dữ liệu khách hàng từ API CRM để tính số lead mới theo ngày. API trả tối đa **4 lead/trang** bằng `next_cursor`; toàn bộ cửa sổ ngày hôm qua có **10 lead duy nhất**. Tài khoản được phép tối đa **30 yêu cầu/phút** chia sẻ với một pipeline khác. Lần tải gặp `429` ở trang hai (`Retry-After: 20`), sau đó trang ba gặp timeout. Một worker đã ghi xong trang hai nhưng ngắt ngay **trước khi lưu checkpoint**. Một số lead cũ có thể đổi trạng thái sau khi được tạo.

Hãy giải quyết các nhiệm vụ:

1. Vẽ các bước lấy **4, 4, 2** lead và nêu điều kiện kết thúc dựa trên `next_cursor`.
2. Chỉ rõ cần làm gì khi nhận `429` và timeout; đâu là lỗi có thể thử lại và đâu là tín hiệu phải dừng.
3. Thiết kế checkpoint tại từng trang để phục hồi khi trang hai đã ghi nhưng cursor vẫn trỏ về trang hai.
4. Đề xuất khóa upsert, cách phát hiện lead trùng và quy tắc nạp gia tăng để không bỏ sót lead cũ vừa đổi trạng thái.
5. Nêu tối thiểu năm chỉ số/kiểm tra cần có trước khi làm mới dashboard và cách xử lý khi đợt lỗi sau giờ chốt.

**Gợi ý tự đối chiếu (xem sau khi tự làm):**

- Nếu API theo cursor, đọc từng trang 4, 4, 2, đi theo token tiếp; chỉ kết thúc khi tín hiệu API quy định đã hết và **trang cuối được ghi thành công**.
- Với `429`, tôn trọng `Retry-After: 20` cùng quota chung; với timeout, gọi lại cùng trang theo retry có giới hạn và backoff, không tự bỏ trang. `403` hoặc tham số truy vấn không hợp lệ thường yêu cầu sửa cấu hình/quyền thay vì retry nguyên xi.
- Trang hai đã ghi nhưng checkpoint chưa tiến phải được đọc lại; **upsert theo `lead_id` trong phạm vi tenant** khiến trạng thái sau phục hồi vẫn có 10 lead duy nhất, không thành 14.
- `updated_at` hoặc sự kiện thay đổi có kiểm soát giúp lấy cả lead cũ thay đổi giai đoạn. Cần xử lý cùng timestamp bằng khóa phụ và quy tắc cửa sổ/chồng lấn phù hợp API.
- Kiểm tra số trang, số khóa duy nhất (10), null khóa, dấu thời gian/kỳ dữ liệu, mã lỗi/retry, đối soát nguồn và `last_successful_refresh`. Nếu chưa đạt, báo dữ liệu tạm tính hoặc giữ bản chốt cuối theo chính sách, không báo đợt hiện tại đã hoàn tất.

**Ghi nhớ:** Trong tích hợp dữ liệu phục vụ BI, **đọc đủ trang**, **gọi API đúng hạn mức**, **thử lại đúng loại lỗi** và **lưu checkpoint sau khi dữ liệu đã bền vững** là bốn điều kiện phối hợp. Chỉ khi đối soát được số liệu của cả cửa sổ, hệ thống mới nên công bố kết quả để Excel hoặc dashboard hỗ trợ ra quyết định kinh doanh.
