# Phân tích cú pháp và chuyển kiểu trước khi kiểm tra quy tắc nghiệp vụ

Trong học phần **INTEGRATION_API_FUNDAMENTALS**, API được xem là **hợp đồng giao tiếp giữa các hệ thống**: bên gọi gửi dữ liệu theo HTTP, bên nhận giải thích dữ liệu theo một quy ước nhất quán và phản hồi có thể dự đoán. Bài này thuộc chương **Tiếp nhận đầu vào, kiểm tra hợp lệ và cập nhật**, tập trung vào ranh giới quan trọng giữa **dữ liệu nhận được trên đường truyền** và **dữ liệu đã đủ rõ nghĩa để áp dụng quy tắc nghiệp vụ**.

Một chuỗi `"20"` trong query có thể cần chuyển thành số nguyên `20`; một số `20` trong JSON đã là số nhưng vẫn phải kiểm tra có phải số nguyên hợp lệ hay không. Một ngày `"2026-12-05"` cần được phân tích thành ngày theo lịch, trong khi một timestamp `"2026-12-05T08:00:00Z"` mang ý nghĩa thời điểm tuyệt đối. Nếu API áp dụng quy tắc nghiệp vụ trước khi hiểu đúng kiểu và ngữ nghĩa dữ liệu, kết quả có thể sai, thiếu nhất quán hoặc tạo lỗ hổng bảo mật.

Sau bài học, bạn có thể:

- Phân biệt **giải mã (decode)**, **phân tích cú pháp (parse)**, **chuyển kiểu (type conversion)**, **chuẩn hóa (normalize)**, **kiểm tra theo hợp đồng (schema validation)** và **kiểm tra nghiệp vụ (business validation)**.
- Thiết kế luồng xử lý đầu vào từ path, query, header, body thành kiểu dữ liệu ổn định.
- Nhận diện các chuyển kiểu mơ hồ hoặc gây mất dữ liệu như chuỗi sang boolean, số thực sang số nguyên, ngày không có múi giờ, mã định danh dạng số.
- Tạo phản hồi lỗi rõ ràng, an toàn và có thể sử dụng bởi ứng dụng tích hợp.
- Thiết kế cập nhật tài nguyên có xác thực, kiểm tra hợp lệ và xử lý tranh chấp phiên bản.

## 1. Tại sao phải phân tích cú pháp trước khi áp dụng nghiệp vụ?

Xét API liệt kê đơn hàng:

```http
GET /v1/orders?limit=20&includeArchived=false HTTP/1.1
Host: api.example.com
Accept: application/json
```

Trên đường truyền HTTP, các giá trị trong query được biểu diễn bằng **chuỗi**:

| Giá trị nhận từ request | Sau khi diễn giải hợp đồng | Quy tắc được kiểm tra tiếp theo |
| --- | --- | --- |
| `limit="20"` | `limit: number = 20` (số nguyên) | `1 ≤ limit ≤ 100` |
| `includeArchived="false"` | `includeArchived: boolean = false` | Người dùng có quyền xem đơn đã lưu trữ hay không |
| `orderId="o_902"` trong path | `orderId` là định danh kiểu chuỗi | Đơn hàng tồn tại và thuộc phạm vi người gọi được truy cập |
| `deliveryDate="2026-12-05"` trong body | Ngày theo lịch, không có thời gian | Ngày giao nằm trong khoảng được phép |

Nếu chương trình dùng thẳng giá trị query `"false"` trong biểu thức kiểm tra truthiness của nhiều ngôn ngữ, nó có thể bị coi là **true vì là chuỗi không rỗng**. Khi đó hệ thống đọc sai ý định của client. Tương tự, chuỗi `"20abc"` không được biến thành `20` chỉ vì một hàm chuyển số chấp nhận tiền tố hợp lệ.

**Đầu ra của bước parse phải có kiểu và ngữ nghĩa xác định**. Quy tắc nghiệp vụ chỉ nên làm việc với những giá trị đã qua bước đó, hoặc từ chối request khi không thể diễn giải một cách rõ ràng.

## 2. Sáu lớp xử lý đầu vào: không nhầm lẫn trách nhiệm

Các thuật ngữ dễ bị dùng thay thế nhau, nhưng mỗi lớp trả lời một câu hỏi khác.

| Lớp | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **1. Giải mã giao thức** (*decode*) | Byte/ký tự trên đường truyền được khôi phục thế nào? | Giải mã URL percent-encoding; nhận UTF-8 của JSON |
| **2. Phân tích cú pháp** (*parse*) | Nội dung có đúng ngữ pháp không? | JSON có hợp lệ? Ngày `2026-02-30` có đúng ngày lịch? |
| **3. Chuyển kiểu** (*convert*) | Giá trị có chuyển thành kiểu miền ứng dụng một cách chính xác không? | Query `"20"` → số nguyên `20`; `"false"` → boolean `false` |
| **4. Chuẩn hóa có chủ đích** (*normalize*) | Biểu diễn có được đưa về dạng nhất quán không? | Loại khoảng trắng ở hai đầu một trường được phép; chuẩn hóa mã quốc gia thành chữ hoa |
| **5. Kiểm tra hợp đồng** (*validate schema*) | Kiểu, trường bắt buộc, giới hạn và cấu trúc có đúng schema API không? | `quantity` nguyên từ 1 đến 100; `items` không rỗng |
| **6. Kiểm tra nghiệp vụ** (*validate business*) | Dữ liệu đúng cấu trúc có hợp lệ trong trạng thái hệ thống và quyền hiện tại không? | Chỉ được đổi số lượng khi đơn hàng chưa giao; số lượng không vượt tồn kho |

Trong một framework, chuyển kiểu và kiểm tra schema có thể được gộp trong cùng một thư viện. **Ranh giới logic vẫn cần rõ ràng**: lỗi định dạng không nên bị coi là lỗi tồn kho; lỗi trạng thái đơn hàng không nên bị che giấu thành “JSON sai”.

Một luồng minh họa:

```mermaid
flowchart TD
    A["HTTP request: path, query, headers, body"] --> B["Giới hạn kích thước, định tuyến, giải mã an toàn"]
    B --> C["Xác thực và xác định ngữ cảnh truy cập"]
    C --> D["Parse cú pháp và media type"]
    D --> E["Chuyển kiểu, chuẩn hóa theo hợp đồng"]
    E --> F["Kiểm tra schema, field được phép ghi"]
    F --> G["Kiểm tra quyền tài nguyên, trạng thái và bất biến nghiệp vụ"]
    G --> H["Thực thi atomically, ghi nhận và phản hồi"]
    B --> X["Lỗi HTTP phù hợp"]
    C --> X
    D --> X
    E --> X
    F --> X
    G --> X
```

Thứ tự giữa kiểm tra xác thực, định tuyến và một số bước parse có thể khác nhau theo hệ thống; mục tiêu là **không thực hiện tác động nghiệp vụ khi đầu vào chưa đạt các điều kiện bắt buộc**. Với thao tác cập nhật có tranh chấp, kiểm tra điều kiện phiên bản và ghi dữ liệu phải được bảo đảm nhất quán ở tầng lưu trữ, tránh race condition.

## 3. Path và query: từ chuỗi URL đến kiểu rõ ràng

### 3.1. Path parameter là định danh, không mặc định là số

Giả sử endpoint:

```http
GET /v1/accounts/000123 HTTP/1.1
Host: api.example.com
```

Nếu hệ thống chuyển `"000123"` thành số `123`, các số 0 đầu bị mất. Với tài khoản, mã khách hàng, mã bưu chính, ISBN, số điện thoại hoặc ID có thể chứa số 0 đầu, **số chỉ là ký tự tạo nên định danh**, không phải đại lượng để tính toán. Vì vậy nên khai báo dạng chuỗi và kiểm tra pattern/độ dài.

Quy trình path:

1. Router nhận diện template, ví dụ `/v1/accounts/{accountId}`.
2. Thành phần HTTP xử lý percent-encoding theo một quy tắc rõ ràng và nhất quán với proxy.
3. Kiểm tra `accountId` theo **ngữ pháp định danh**, chẳng hạn chỉ chữ/số/`_`/`-`, từ 1 đến 64 ký tự.
4. Sử dụng mã đã xác thực để tra cứu tài nguyên bằng phương thức an toàn; không ghép mã vào đường dẫn tệp hoặc truy vấn SQL.
5. Kiểm tra tài nguyên và quyền truy cập trong ngữ cảnh của người gọi.

Không giải mã lặp đi lặp lại một đoạn URL và không tin rằng path an toàn chỉ vì router đã khớp route. Những chuỗi có dấu `/` mã hóa, `..`, ký tự điều khiển hoặc biểu diễn Unicode bất thường cần xử lý nhất quán ở các lớp.

### 3.2. Query parameter cần quy tắc parse tường minh

Ví dụ:

```http
GET /v1/products?limit=20&available=false&minPrice=100000 HTTP/1.1
Host: api.example.com
```

Một hợp đồng có thể quy định:

| Query | Kiểu sau parse | Quy tắc parse | Kiểm tra tiếp theo |
| --- | --- | --- | --- |
| `limit` | Số nguyên | Chỉ nhận chữ số thập phân, không nhận số mũ, số thực, ký hiệu lạ | 1–100, mặc định 20 khi thiếu |
| `available` | Boolean | Chỉ nhận chính xác `true` hoặc `false` | Có thể có hoặc không, mặc định tùy hợp đồng |
| `minPrice` | Số nguyên biểu diễn VND | Chuỗi số nguyên không âm; không tự hiểu dấu phẩy/chấm theo locale | Phù hợp giới hạn giá được cho phép |
| `sort` | Enum | Chỉ nhận giá trị có trong danh sách công bố | Trường được phép sắp xếp |
| `tags` | Mảng chuỗi | Xác định dạng `tags=a&tags=b` hoặc danh sách phân cách dấu phẩy | Giới hạn số phần tử, loại trùng nếu hợp đồng yêu cầu |

Không thể suy ra từ chuỗi `"false"` rằng nó là boolean nếu framework chỉ dùng logic “chuỗi khác rỗng là true”. Hãy parse theo từ điển giá trị hợp lệ:

```text
"true"  -> true
"false" -> false
""      -> lỗi (trừ khi hợp đồng định nghĩa khác)
"0"     -> lỗi (hoặc false nếu hợp đồng công bố rõ)
"yes"   -> lỗi (hoặc true nếu hợp đồng công bố rõ)
```

Các giá trị `"01"`, `"+1"`, `"1e3"`, `"1.5"`, `"Infinity"` không phải số nguyên thập phân chuẩn cho mọi API. **Không mở rộng tập đầu vào được chấp nhận một cách ngầm định** chỉ vì ngôn ngữ lập trình có hàm ép kiểu.

Ví dụ TypeScript thuần minh họa cách parse `limit` bằng hợp đồng chặt chẽ:

```typescript
type Parsed<T> =
  | { ok: true; value: T }
  | { ok: false; code: string };

function parseLimit(params: URLSearchParams): Parsed<number> {
  const values = params.getAll("limit");

  if (values.length === 0) return { ok: true, value: 20 };
  if (values.length !== 1) return { ok: false, code: "duplicate_parameter" };

  const raw = values[0];

  // Chọn chỉ nhận các số từ 1 tới 3 chữ số, không có số 0 đầu.
  if (!/^[1-9][0-9]{0,2}$/.test(raw)) {
    return { ok: false, code: "invalid_integer" };
  }

  const limit = Number(raw);
  if (limit > 100) return { ok: false, code: "out_of_range" };

  return { ok: true, value: limit };
}
```

Đây là **ví dụ về một chính sách cụ thể**, không phải quy tắc bắt buộc của HTTP. API khác có thể chọn cho phép số 0 đầu; khi đó phải mô tả và kiểm thử đồng nhất. Tham số lặp `?limit=10&limit=50` có thể biểu diễn một mảng đối với một số tên field, nhưng nếu `limit` được định nghĩa là scalar thì cần quyết định rõ cách xử lý, không dựa vào mặc định tình cờ của framework.

## 4. Header: parse theo cú pháp giao thức riêng

Header cũng chứa giá trị ký tự, nhưng **không áp dụng parser query chung cho mọi header**. Mỗi loại header có ngữ nghĩa HTTP riêng:

- `Content-Type: application/json` thông báo media type của request body; server phải so sánh với các media type hỗ trợ. Nếu không hỗ trợ, thông thường trả `415 Unsupported Media Type`.
- `Accept: application/json` mô tả kiểu phản hồi client có thể xử lý; nếu server không đáp ứng, có thể trả `406 Not Acceptable`.
- `Authorization: Bearer <token>` được cơ chế xác thực xử lý; không tự coi token là ID người dùng.
- `If-Match: "v8"` là điều kiện cập nhật dựa trên ETag; không tự bóc mọi dấu ngoặc kép rồi so sánh như một chuỗi tùy ý. Ngữ nghĩa so khớp ETag phải theo HTTP, trong đó `If-Match` dùng **so sánh mạnh**.
- `Idempotency-Key` chỉ có tác dụng khi API thực sự hỗ trợ cơ chế khử trùng lặp request; cần kiểm tra cú pháp, phạm vi, thời hạn và quan hệ giữa khóa và payload.

Khi parse header cần lưu ý: tên header không phân biệt hoa/thường; dữ liệu có thể bị hệ thống trung gian gộp hoặc chuyển tiếp; **nhiều giá trị** và **giá trị trùng** phải được xử lý theo ngữ nghĩa riêng của từng header, không được áp dụng một quy tắc cho tất cả. Giới hạn kích thước header và chặn ký tự điều khiển bất hợp lệ là trách nhiệm quan trọng ở tầng HTTP.

## 5. Body: phân tích JSON chưa phải là hợp lệ nghiệp vụ

Một request tạo đơn hàng:

```http
POST /v1/orders HTTP/1.1
Host: api.example.com
Authorization: Bearer <access_token>
Content-Type: application/json
Accept: application/json

{
  "customerId": "c_100",
  "items": [
    { "productId": "p_42", "quantity": 2 }
  ],
  "shippingAddress": {
    "city": "Da Nang"
  }
}
```

Đọc body cần phân biệt các bước:

1. **Nhận đúng media type và giới hạn kích thước:** request có `Content-Type` được hỗ trợ không, body có vượt giới hạn byte hoặc độ sâu lồng nhau không?
2. **Parse cú pháp:** JSON có đúng dấu ngoặc, dấu phẩy, encoding và chuỗi literal không?
3. **Kiểm tra kiểu sau parse:** `items` có phải mảng? `quantity` có phải số nguyên? `customerId` có phải chuỗi?
4. **Kiểm tra cấu trúc/schema:** mảng `items` có phần tử? `shippingAddress.city` có bắt buộc? Có field lạ hoặc chỉ đọc?
5. **Kiểm tra nghiệp vụ:** khách hàng được quyền đặt hàng, sản phẩm còn bán, số lượng và tồn kho đáp ứng chính sách?

Ví dụ, cả ba body dưới đều tạo tình huống khác nhau:

| Body | Nhận định |
| --- | --- |
| `{"quantity": 2}` | JSON hợp lệ, `quantity` là số; vẫn phải kiểm tra là số nguyên và nằm trong khoảng |
| `{"quantity": "2"}` | JSON hợp lệ, nhưng `quantity` là **chuỗi**; nếu schema yêu cầu số nguyên thì thường từ chối, không tự ép kiểu |
| `{"quantity": 2,}` | **Sai cú pháp JSON** do dấu phẩy cuối; chưa đến bước schema hoặc nghiệp vụ |

**JSON phân biệt chuỗi, số, boolean và `null`**, nhưng parser JSON không biết “số lượng phải dương”, “giá chỉ được phép trong khoảng nào”, “người dùng có được sửa trường này không”. Các điều đó nằm ở những lớp tiếp theo.

### Không tự chuyển kiểu body nếu schema đã công bố kiểu

Với hợp đồng `quantity: integer`, nhận `{"quantity":"2"}` rồi tự chuyển thành `2` có thể có vẻ tiện lợi, nhưng dẫn đến câu hỏi: `"2.0"`, `"02"`, `"2e0"`, `" 2 "` có được chấp nhận hay không? Một client gửi sai schema có thể hoạt động tình cờ rồi vỡ khi đổi framework hoặc ngôn ngữ backend.

Khuyến nghị mặc định: **query/path là chuỗi trên đường truyền nên cần parse sang kiểu miền ứng dụng; JSON body nên được kiểm tra đúng kiểu mà schema đã công bố**. Chỉ cho phép chuyển kiểu trong body khi đó là một lựa chọn có chủ đích, được mô tả và kiểm thử rõ ràng.

## 6. Các kiểu dữ liệu dễ gây lỗi khi chuyển đổi

### 6.1. Số nguyên, số thực và tiền tệ

Một API quản lý số lượng không nên dùng kiểu số thực tùy ý:

- `2` hợp lệ cho số lượng nếu quy tắc từ 1 đến 100.
- `2.5` không hợp lệ nếu đơn vị hàng hóa không chia nhỏ.
- `0` có thể hợp lệ cho tồn kho nhưng không hợp lệ cho số lượng đặt mua; đây là **quy tắc của field**, không phải tính chất của parser.
- `"2"` là chuỗi JSON, không tự động trở thành số nguyên.

Với tiền tệ, tránh dùng số thực nhị phân để tính trực tiếp số tiền nếu yêu cầu chính xác. Có thể biểu diễn giá theo **đơn vị nhỏ nhất có ý nghĩa trong hợp đồng** như số nguyên VND, hoặc dùng kiểu decimal với quy tắc về số chữ số thập phân và làm tròn. Không chấp nhận `"1,500.50"` nếu API chưa định nghĩa locale, dấu phân cách và đơn vị.

Một số ngôn ngữ sử dụng kiểu số có giới hạn chính xác nguyên (ví dụ JavaScript `Number`). Định danh tài chính hoặc integer rất lớn phải được xử lý theo kiểu và schema phù hợp, không âm thầm chuyển thành giá trị bị làm tròn. Với đại lượng quá giới hạn, từ chối request theo hợp đồng thay vì chấp nhận giá trị sai.

### 6.2. Boolean

Kiểu boolean chỉ có hai giá trị logic. Dữ liệu đầu vào từ query cần map chính xác; body JSON `true` và `false` vốn là boolean thực. Không viết logic ép kiểu bằng truthiness cho chuỗi query:

```javascript
Boolean("false"); // true: chuỗi không rỗng
Boolean("0");     // true: chuỗi không rỗng
```

Nếu client gửi thiếu `includeArchived`, default có thể là `false`; nhưng **thiếu**, `false`, `null` và chuỗi rỗng không nhất thiết có cùng ngữ nghĩa. Quy tắc default phải được chỉ rõ ở mức field.

### 6.3. Ngày và thời gian

Phân biệt rõ:

| Dữ liệu | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Ngày theo lịch** | Ngày giao hàng hoặc ngày sinh, chưa gắn giờ/múi giờ | `2026-12-05` |
| **Thời điểm tuyệt đối** | Sự kiện xảy ra tại một instant xác định | `2026-12-05T08:00:00Z` |
| **Thời gian địa phương** | Giờ hẹn tại một vùng giờ cụ thể | `2026-12-05T15:00:00` cùng `Asia/Ho_Chi_Minh` |

Một timestamp thiếu offset/múi giờ có thể bị mỗi server diễn giải khác nhau. Với timestamp truyền qua API, ưu tiên định dạng theo RFC 3339 có `Z` hoặc offset rõ ràng, ví dụ `2026-12-05T15:00:00+07:00`. Với ngày theo lịch, giữ kiểu date-only; đừng tự động cộng hoặc trừ offset để biến nó thành một thời điểm rồi làm lệch ngày.

Lệnh chuyển ngày trong thư viện không luôn bảo đảm ngày tồn tại: `2026-02-30` phải bị từ chối thay vì được “cuộn” sang tháng 3. Khi nghiệp vụ so sánh ngày giao với ngày hiện tại, phải xác định múi giờ quy chiếu và cách xử lý giờ mùa hè nếu có.

### 6.4. Chuỗi, Unicode và khoảng trắng

Các chuỗi phải có chính sách rõ về độ dài, bộ ký tự, chuẩn hóa và khoảng trắng.

- `trim()` phù hợp với một số trường tên hiển thị hoặc mã nhập tay nếu hợp đồng cho phép; **không** được mặc nhiên `trim` mật khẩu, chữ ký số, token hay dữ liệu mà khoảng trắng có ý nghĩa.
- Chuyển chữ hoa/thường cho mã phân loại có thể hợp lý, nhưng thay đổi chữ hoa/thường của một ID hoặc mã bí mật có thể làm sai định danh.
- Unicode có thể có nhiều cách biểu diễn ký tự nhìn giống nhau. Nếu cần chuẩn hóa Unicode, phải chọn quy tắc và áp dụng nhất quán ở khâu ghi, tìm kiếm và so sánh; không tự ý sửa chuỗi trong đường dẫn hoặc chữ ký.
- Giới hạn độ dài phải nói rõ đơn vị đo (byte, Unicode code point hay ký tự hiển thị theo thư viện) khi điều này ảnh hưởng đến tính tương thích.

### 6.5. Mảng, enum, đối tượng và các giá trị đặc biệt

- Query nhiều giá trị: `?tag=a&tag=b` chỉ nên được chấp nhận khi `tag` được khai báo là mảng. Có API dùng `tag=a,b`, nhưng không có định dạng đúng cho mọi API.
- Enum: `status=paid` hợp lệ nếu `paid` được công bố; `status=PAID` có hợp lệ hay không tùy chính sách phân biệt chữ hoa/thường.
- Object lồng nhau: kiểm tra cả cấu trúc lẫn field con, giới hạn số lượng phần tử, độ sâu JSON và tổng byte.
- `null` khác với thiếu field: trên endpoint `PATCH` dùng JSON Merge Patch, `null` mang ý nghĩa **xóa thuộc tính** theo định dạng; trên schema khác, `null` có thể là giá trị nghiệp vụ hợp lệ hoặc bị cấm.
- JSON với khóa trùng, chẳng hạn `{"quantity":2,"quantity":1000}`, có thể bị các parser diễn giải khác nhau; cần chính sách rõ, ưu tiên từ chối khi phát hiện, đặc biệt với field ảnh hưởng đến quyền và thanh toán.

## 7. Thiếu, rỗng, null và giá trị mặc định

Đây là nhóm tình huống thường gây lỗi khi cập nhật từng phần. Xét một trường `phoneNumber` trên yêu cầu `PATCH`:

| Đầu vào | Cách diễn giải **có thể** thiết kế | Điểm cần chú ý |
| --- | --- | --- |
| Không xuất hiện `phoneNumber` | Không thay đổi số điện thoại | Thông dụng với cập nhật từng phần |
| `"phoneNumber": null` | Xóa số điện thoại hoặc từ chối | Phụ thuộc loại patch và hợp đồng |
| `"phoneNumber": ""` | Gán chuỗi rỗng hoặc từ chối | Không tự coi tương đương `null` |
| `"phoneNumber": "   "` | Có thể từ chối sau kiểm tra hoặc chuẩn hóa đã công bố | Không mặc định biến thành chuỗi rỗng |
| `"phoneNumber": "0901234567"` | Chấp nhận nếu đúng quy tắc định dạng và quyền | Phải kiểm tra điều kiện nghiệp vụ |

Đặc biệt với **JSON Merge Patch** (`application/merge-patch+json`), đối tượng thiếu field giữ nguyên field đó, còn `null` biểu thị loại bỏ field. Với **JSON Patch** (`application/json-patch+json`), thao tác thay đổi nằm trong các phần tử có `op`, `path`, `value`; `null` có thể là giá trị được ghi khi dùng một thao tác thay thế phù hợp. Không áp dụng một ngữ nghĩa `null` cho mọi loại body.

**Chỉ đặt default khi thiếu field**, nếu hợp đồng quy định như vậy; không nên tự dùng default cho `null`, `0` hay `false` bởi có thể làm thay đổi ý định của client.

Ví dụ sai trong JavaScript:

```javascript
const limit = input.limit || 20;
// Sai nếu 0 là giá trị cần phát hiện và báo lỗi,
// hoặc false/chuỗi rỗng cần được xử lý riêng.
```

Một cách diễn đạt rõ hơn là phân biệt “có xuất hiện hay không”, sau đó parse và validate:

```typescript
const rawLimit = params.get("limit");
const limit = rawLimit === null ? 20 : parseStrictInteger(rawLimit);
// parseStrictInteger là hàm parser được định nghĩa theo hợp đồng API.
```

Đây không phải yêu cầu dùng thư viện cụ thể; mục tiêu là giữ nguyên sự khác biệt giữa **vắng mặt** và **có mặt nhưng không hợp lệ**.

## 8. Ví dụ xuyên suốt: cập nhật số lượng của dòng hàng

Giả sử hệ thống cho phép nhân viên bán hàng đổi số lượng trong đơn **chưa hoàn tất**. Endpoint sử dụng JSON Merge Patch và cập nhật có điều kiện:

```http
PATCH /v1/orders/o_902/items/it_18 HTTP/1.1
Host: api.example.com
Authorization: Bearer <access_token>
Accept: application/json
Content-Type: application/merge-patch+json
If-Match: "v8"

{
  "quantity": 3
}
```

**Hợp đồng đầu vào** của endpoint:

| Nguồn | Trường | Điều kiện parse/schema |
| --- | --- | --- |
| Path | `orderId` | Chuỗi khớp pattern ID đơn hàng, không tự ép thành số |
| Path | `itemId` | Chuỗi khớp pattern ID dòng hàng |
| Header | `Authorization` | Cú pháp và xác thực Bearer token theo cơ chế được hỗ trợ |
| Header | `Content-Type` | Phải là media type Merge Patch mà API chấp nhận |
| Header | `If-Match` | ETag mạnh hợp lệ, được so khớp với phiên bản tài nguyên đích |
| Body | `quantity` | Kiểu số nguyên JSON, từ 1 đến 100; field được phép cập nhật |
| Body | Field khác | Bị từ chối nếu không nằm trong schema cập nhật |

**Quy tắc nghiệp vụ sau validation:**

- Nhân viên được phân quyền sửa đơn `o_902` và dòng hàng `it_18`.
- Dòng hàng thuộc chính đơn hàng được chỉ định.
- Đơn hàng chưa chuyển sang trạng thái mà hợp đồng cấm sửa.
- Sản phẩm còn đáp ứng số lượng hoặc quy tắc đặt trước đã công bố.
- Phiên bản mà client nhìn thấy chưa bị cập nhật bởi giao dịch khác.

**Trình tự minh họa:**

1. Nhận request, giới hạn kích thước và định tuyến đúng method/path.
2. Kiểm tra credentials và xác định phạm vi quyền; kiểm tra media type.
3. Parse body theo JSON Merge Patch, bảo đảm cú pháp hợp lệ.
4. Kiểm tra `quantity` là số nguyên theo JSON, không nhận chuỗi `"3"`, số thực `3.5` hoặc `null` nếu không được phép xóa.
5. Kiểm tra khoảng `1..100` và field được phép ghi.
6. Đọc trạng thái liên quan, kiểm tra quyền cụ thể của tài nguyên và quy tắc nghiệp vụ.
7. Kiểm tra `If-Match` và cập nhật theo điều kiện phiên bản **một cách nguyên tử**.
8. Trả kết quả thành công hoặc lỗi đúng loại; không ghi một phần khi toàn bộ giao dịch cập nhật yêu cầu tính nguyên tử.

Ví dụ phản hồi thành công:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "v9"

{
  "id": "it_18",
  "orderId": "o_902",
  "quantity": 3
}
```

Một số biến thể của request và cách phân loại:

| Trường hợp | Lớp phát hiện | Phản hồi ví dụ |
| --- | --- | --- |
| JSON body là `{"quantity": 3,}` | Parse cú pháp | `400 Bad Request` |
| Body là `{"quantity": "3"}` | Kiểm tra schema/kiểu | `422 Unprocessable Content` hoặc `400` theo chính sách API |
| Body là `{"quantity": 101}` | Kiểm tra khoảng | `422` hoặc `400` theo chính sách API |
| Body có field `"unitPrice": 1` nhưng client không được sửa giá | Kiểm tra field được phép ghi | Lỗi validation hoặc quyền phù hợp |
| Header `Content-Type: text/plain` | Media type | `415 Unsupported Media Type` |
| Nhân viên không có quyền cập nhật | Xác thực/ủy quyền | `401` hoặc `403` tùy nguyên nhân |
| Đơn đã giao, nghiệp vụ cấm sửa | Nghiệp vụ/trạng thái | `409 Conflict` hoặc mã nghiệp vụ được đặc tả |
| ETag trong `If-Match` không khớp | Điều kiện cập nhật | `412 Precondition Failed` |
| Endpoint bắt buộc `If-Match` nhưng không có | Tiền điều kiện | `428 Precondition Required` |

Phân loại giữa `400` và `422`, hoặc giữa `409` và `422`, không phải lúc nào cũng được mọi API chọn giống nhau. **Hợp đồng phải chỉ rõ cách phân loại nhất quán**, nhưng ý nghĩa lỗi vẫn phải giúp client xác định nên sửa cú pháp, sửa dữ liệu hay đọc lại trạng thái.

## 9. Thiết kế phản hồi lỗi chính xác và dễ sử dụng

Một lỗi tốt cần nói cho client biết **trường nào, nằm ở đâu, sai quy tắc nào**, mà không làm lộ dữ liệu nhạy cảm hoặc chi tiết triển khai. Có thể dùng Problem Details cho HTTP APIs (`application/problem+json`):

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/input-validation",
  "title": "Input validation failed",
  "status": 422,
  "detail": "One or more request fields are invalid.",
  "errors": [
    {
      "in": "body",
      "field": "quantity",
      "code": "expected_integer",
      "message": "quantity must be an integer."
    }
  ]
}
```

Các trường `type`, `title`, `status`, `detail` là những thành phần của Problem Details. Mảng `errors` là **extension của API**, cần được định nghĩa trong tài liệu; thuộc tính `in` cho biết lỗi đến từ `path`, `query`, `header` hoặc `body`. Với payload lớn, nên giới hạn số lỗi trả về, ưu tiên mã lỗi ổn định và thông báo không làm lộ credential, câu lệnh SQL, stack trace hay nội dung nhạy cảm.

Nên giữ **bản đồ lỗi** theo loại:

- **Malformed request:** cú pháp HTTP/URI/JSON không hợp lệ hoặc không thể diễn giải → thường là `400`.
- **Unsupported media type:** không xử lý được loại body đã khai báo → `415`.
- **Schema/field/value:** cấu trúc hiểu được nhưng sai kiểu hoặc ràng buộc → thường `422` hoặc `400` theo hợp đồng.
- **Authentication/authorization:** thiếu xác thực hoặc không được phép → `401`/`403`, đôi khi `404` để tránh lộ sự tồn tại tài nguyên theo chính sách.
- **Business conflict:** trạng thái tài nguyên không cho phép thao tác → có thể `409`.
- **Conditional update:** `If-Match` không thỏa → `412`; yêu cầu điều kiện mà thiếu → `428`.

Không “bắt mọi exception rồi trả 400”: lỗi hệ thống, timeout cơ sở dữ liệu hoặc dependency hỏng có thể là lỗi `5xx` và cần cơ chế quan sát, xử lý riêng. Trả sai loại lỗi khiến client tích hợp khó quyết định nên sửa request, xin lại quyền hay thử lại.

## 10. Bảo mật và độ tin cậy của quá trình parse

Đầu vào không đáng tin cậy ở **mọi vị trí**: path, query, header và body. Parse đúng kiểu là cần thiết nhưng chưa đủ bảo mật.

**Bảo vệ ranh giới đầu vào**

- Giới hạn tổng kích thước request, số lượng header/query parameter, độ sâu JSON, số phần tử trong mảng và thời gian xử lý parser để tránh quá tải.
- Chọn chính sách với tham số hoặc key trùng. Các lớp proxy, API gateway và server có thể khác nhau khi xử lý giá trị lặp; không để bất đồng cách parse trở thành lỗ hổng.
- Giải mã URL và Unicode nhất quán; tránh double decode, path traversal, ký tự điều khiển hoặc xử lý sai dấu phân cách.
- Dùng truy vấn SQL có tham số và API thao tác tệp an toàn; **giá trị đã qua parse vẫn không được ghép thẳng vào SQL hoặc đường dẫn hệ thống**.
- Kiểm tra danh sách field cho phép ghi, chống *mass assignment*: client không được tự đặt `isAdmin`, `createdAt` hoặc `unitPrice` nếu chúng là trường chỉ đọc.
- Kiểm tra quyền trên từng tài nguyên, không dựa vào việc ID có đúng định dạng để suy ra người gọi được phép xem/sửa nó.

**Bảo đảm cập nhật đáng tin cậy**

- Sử dụng `If-Match` hoặc cơ chế phiên bản phù hợp để phòng ghi đè cập nhật đồng thời khi nghiệp vụ yêu cầu.
- Nếu API nhận nhiều thay đổi trong một request, xác định ranh giới giao dịch và bảo đảm trạng thái không bị ghi dở nếu bước kiểm tra sau thất bại.
- Với request có thể bị thử lại, thiết kế semantics idempotent hoặc cơ chế idempotency key khi cần. Đừng nhầm idempotency của method với việc server luôn không tạo tác dụng phụ ngoài ý muốn trong mọi trường hợp.
- Quan sát tỷ lệ lỗi parse/validation theo endpoint và mã lỗi, nhưng **không ghi đầy đủ token, thông tin cá nhân hoặc payload nhạy cảm vào log**.

## 11. Kiểm thử hợp đồng chuyển kiểu và validation

Không chỉ kiểm tra một request hợp lệ; cần kiểm tra các **ranh giới mà client khác ngôn ngữ có thể diễn giải khác**.

| Loại dữ liệu | Trường hợp nên kiểm thử | Điều cần xác nhận |
| --- | --- | --- |
| Số nguyên query | `limit=1`, `limit=100`, `limit=0`, `limit=101`, `limit=1.5`, `limit=abc`, `limit=01` | Giá trị chấp nhận/từ chối và default ổn định |
| Boolean query | `true`, `false`, `0`, `yes`, vắng mặt, tham số lặp | Không dùng truthiness mơ hồ |
| JSON number | `3`, `3.0`, `3.5`, `"3"`, `null`, số cực lớn | Parser và schema xử lý như đã định nghĩa |
| Ngày | Ngày hợp lệ, `2026-02-30`, timestamp thiếu offset | Không đổi sai ngày hoặc phụ thuộc timezone mặc định |
| Chuỗi/ID | Số 0 đầu, khoảng trắng, Unicode, ký tự URL-encoded | Không làm mất định danh và không giải mã hai lần |
| Cấu trúc JSON | Sai dấu phẩy, key trùng, field lạ, object sâu, mảng rất lớn | Không nhận âm thầm, giới hạn tài nguyên |
| Cập nhật | Thiếu field, `null`, field chỉ đọc, ETag khớp/không khớp | Không ghi ngoài ý định; xung đột được phát hiện |
| Quyền và trạng thái | ID hợp lệ nhưng không có quyền, tài nguyên khóa, trạng thái đã giao | Phân biệt parse đúng với được phép thực thi |

Trong test tích hợp, gửi **HTTP request thật** qua những thành phần dự kiến sử dụng (gateway/router/server), vì chính các thành phần đó quyết định cách nhận query lặp, percent-encoding, header và body. Đối với client SDK, kiểm thử serialization để chắc chắn client gửi đúng kiểu JSON và đúng biểu diễn trên URI.

Một bộ kiểm thử tốt cần chứng minh: cùng một request hợp lệ luôn cho cùng cách diễn giải; request không hợp lệ luôn bị từ chối nhất quán; và request bị từ chối không tạo ra tác động ghi dữ liệu ngoài ý muốn.

## 12. Bài tập vận dụng

### Bài tập A: Phân biệt parse và nghiệp vụ

Cho request:

```http
PATCH /v1/orders/o_902/items/it_18 HTTP/1.1
Content-Type: application/merge-patch+json
If-Match: "v8"
Authorization: Bearer <access_token>

{
  "quantity": "5"
}
```

Giả sử hợp đồng yêu cầu `quantity` là số nguyên JSON, từ 1 đến 100; đơn hàng phải chưa giao. Hỏi: hệ thống có cần truy vấn trạng thái đơn hàng trước khi quyết định trường `quantity` hợp lệ không?

**Gợi ý đáp án:** Không. JSON parse thành công, nhưng `"5"` là chuỗi, vi phạm schema ngay tại lớp kiểm tra kiểu. Server có thể từ chối trước khi chạy quy tắc “đơn hàng đã giao hay chưa”. Sau khi sửa body thành `{"quantity":5}` mới xem xét giá trị, quyền và trạng thái nghiệp vụ tương ứng.

### Bài tập B: Chọn cách chuyển kiểu

Với endpoint `GET /v1/products?available=false&limit=20`, chọn đúng/sai và giải thích:

1. Có thể dùng `Boolean("false")` để parse `available`.
2. `limit=20.5` nên được làm tròn thành `20` để client không bị lỗi.
3. Nếu thiếu `limit`, server có thể dùng default `20` khi hợp đồng có công bố.
4. `available` có thể là query string trên HTTP nhưng trở thành boolean sau parse.
5. Nếu `limit=2&limit=50`, framework muốn chọn giá trị nào cũng được vì HTTP đã quy định duy nhất.

**Đáp án:** (1) Sai, vì chuỗi không rỗng có thể thành true; (2) Sai, nếu yêu cầu số nguyên thì không tự làm tròn; (3) Đúng; (4) Đúng; (5) Sai, hợp đồng phải quy định cách diễn giải hay từ chối tham số lặp.

### Bài tập C: Thiết kế phản hồi lỗi

Một client gửi `{"quantity":0}` đúng cú pháp JSON và đúng kiểu số nguyên, nhưng hợp đồng yêu cầu `quantity ≥ 1`. Hãy đề xuất mã HTTP và nội dung lỗi.

**Đáp án tham khảo:** Sử dụng `422 Unprocessable Content` nếu hợp đồng phân loại lỗi ràng buộc nội dung vào `422` (hoặc `400` nếu đó là chính sách thống nhất). Trả mã lỗi ổn định như `out_of_range`, `in=body`, `field=quantity`, giới hạn cho phép là `1..100`, và không ghi dữ liệu.

## 13. Ghi nhớ và checklist trước khi công bố API

**Parse trả lời “dữ liệu có diễn giải đúng được không”; validate schema trả lời “dữ liệu có tuân hợp đồng không”; validate nghiệp vụ trả lời “thao tác có hợp lệ trong trạng thái và quyền hiện tại không”.** Ba câu hỏi này phải được phân biệt, dù hệ thống có thể thực hiện chúng trong một pipeline chung.

Trước khi công bố một endpoint, hãy xác nhận:

- Mỗi field nằm ở path, query, header hay body; schema ghi rõ kiểu, tính bắt buộc, định dạng và giới hạn.
- Giá trị thiếu, `null`, chuỗi rỗng, `0`, `false`, field lạ và tham số/key trùng có hành vi được công bố.
- Quy tắc giải mã và chuyển kiểu tường minh, không phụ thuộc ép kiểu ngầm hoặc múi giờ mặc định.
- Kiểm tra quyền, trạng thái và bất biến nghiệp vụ xảy ra sau khi đầu vào đã đủ nghĩa; cập nhật cần thiết được bảo vệ khỏi tranh chấp.
- Phản hồi lỗi có HTTP status, vị trí field và mã lỗi ổn định; không làm rò rỉ thông tin nội bộ.
- Có kiểm thử cả đầu vào hợp lệ lẫn biên, lỗi parse, lỗi schema, lỗi quyền và lỗi nghiệp vụ.

Khi thực hiện đúng chuỗi này, API trở nên **dễ tích hợp hơn**, giảm sai lệch giữa client và server, đồng thời bảo vệ tốt hơn tính nhất quán dữ liệu, bảo mật và hiệu năng khi hệ thống mở rộng.

### Chuẩn tham khảo

- **RFC 9110 — HTTP Semantics:** phương thức, header, điều kiện cập nhật và ý nghĩa status code.
- **RFC 3986 — Uniform Resource Identifier (URI): Generic Syntax:** cú pháp URI và percent-encoding.
- **RFC 8259 — The JavaScript Object Notation (JSON) Data Interchange Format:** cú pháp, kiểu giá trị và lưu ý về tên thuộc tính trùng.
- **RFC 3339 — Date and Time on the Internet: Timestamps:** định dạng timestamp và offset.
- **RFC 7396 — JSON Merge Patch:** ngữ nghĩa cập nhật và giá trị `null`.
- **RFC 6902 — JSON Patch:** danh sách thao tác cập nhật.
- **RFC 9457 — Problem Details for HTTP APIs:** cấu trúc biểu diễn lỗi.
