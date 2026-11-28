# Thiết kế bộ lọc với toán tử, kiểu dữ liệu và tổ hợp điều kiện rõ ràng

Một ứng dụng quản lý đơn hàng cần tìm **những đơn đã thanh toán**, tạo trong tháng 11, có giá trị **từ 500.000 VND trở lên** và thuộc một trong hai kho. Nếu API chỉ nói “hỗ trợ `filter`”, mỗi consumer có thể tự hiểu khác nhau: dấu phẩy là **OR** hay chuỗi nguyên văn, hai tham số lặp là **AND** hay **OR**, ngày kết thúc có bao gồm hết ngày không, `500000` là số nguyên hay chuỗi, so sánh chữ hoa/chữ thường ra sao?

Khi ấy endpoint vẫn có thể trả `200 OK` và JSON hợp lệ nhưng **tập kết quả khác với ý định của người gọi**. Đặc biệt khi kết hợp phân trang, một bộ lọc mơ hồ dẫn tới bỏ sót đơn, báo cáo lệch hoặc xử lý nhầm tài nguyên.

Bài học thuộc chương **Thiết kế truy vấn, tập hợp và phân trang** của module **INTEGRATION_API_FUNDAMENTALS**. Trong module này, API là **hợp đồng giao tiếp giữa các hệ thống**, từ request–response, biểu diễn dữ liệu và HTTP đến lỗi, bảo mật, độ tin cậy, hiệu năng và tương thích. Trọng tâm ở đây là thiết kế bộ lọc như **một ngôn ngữ truy vấn nhỏ, có cú pháp và ngữ nghĩa công khai**, thay vì một tập tham số tùy tiện.

Ví dụ xuyên suốt sử dụng `GET /v1/orders`. Mọi URI, schema, trạng thái, giới hạn và mã lỗi dưới đây chỉ là **một phương án hợp đồng minh họa**, không phải cú pháp filter được HTTP mặc định chuẩn hóa.

## 1. Bộ lọc thực sự là một phần của hợp đồng

Hãy hình dung tập đơn hàng của tenant đang được cấp quyền gồm:

| Đơn hàng | Trạng thái | `createdAt` (UTC) | `totalAmount` (VND) | Kho | Nhãn |
| --- | --- | --- | --- | --- | --- |
| `ord_101` | `paid` | `2026-11-02T08:00:00Z` | `650000` | `WH-HCM` | `priority` |
| `ord_102` | `fulfilled` | `2026-11-15T11:30:00Z` | `520000` | `WH-HN` | `gift` |
| `ord_103` | `pending` | `2026-11-20T15:00:00Z` | `900000` | `WH-HCM` | `priority` |
| `ord_104` | `paid` | `2026-12-01T00:00:00Z` | `750000` | `WH-HCM` | — |
| `ord_105` | `paid` | `2026-11-25T04:00:00Z` | `300000` | `WH-DN` | — |

Yêu cầu nghiệp vụ:

> “Lấy đơn có trạng thái `paid` **hoặc** `fulfilled`, được tạo từ đầu tháng 11 đến **trước** đầu tháng 12 UTC, số tiền **không nhỏ hơn 500.000 VND**, và kho `WH-HCM` **hoặc** `WH-HN`.”

Một URL theo cú pháp ví dụ:

```http
GET /v1/orders?filter[status][in]=paid,fulfilled&filter[createdAt][gte]=2026-11-01T00%3A00%3A00Z&filter[createdAt][lt]=2026-12-01T00%3A00%3A00Z&filter[totalAmount][gte]=500000&filter[warehouseId][in]=WH-HCM,WH-HN HTTP/1.1
Host: api.sales.example
Authorization: Bearer <access-token>
Accept: application/json
```

Theo hợp đồng ví dụ, kết quả là **`ord_101` và `ord_102`**. Đơn `ord_103` không đúng trạng thái; `ord_104` ngoài khoảng thời gian; `ord_105` không đạt ngưỡng tiền và kho.

Để có kết quả ấy, cả hai phía phải thống nhất ít nhất: **các trường được phép lọc, toán tử, kiểu và cách parse giá trị, quy tắc AND/OR, xử lý null, cách so sánh, timezone, phân quyền và thứ tự phân trang**.

## 2. Chọn cú pháp filter nhất quán

HTTP không định nghĩa sẵn một ngôn ngữ filter cho API. URI query component chỉ mang dữ liệu; cách diễn giải `filter[status][eq]`, `status=paid` hay `filter=status eq 'paid'` là **quy ước của ứng dụng hoặc một chuẩn truy vấn mà API chủ động chọn**.

Trong ví dụ của bài, ta chọn dạng:

```text
filter[<field>][<operator>]=<value>
```

Ví dụ:

```text
filter[status][eq]=paid
filter[createdAt][gte]=2026-11-01T00:00:00Z
filter[totalAmount][lt]=1000000
filter[warehouseId][in]=WH-HCM,WH-HN
```

Quy ước cụ thể:

1. `field` là tên field công khai trong danh mục **allowlist** của endpoint, phân biệt hoa/thường.
2. `operator` chỉ được lấy từ danh sách được phép **cho field đó**.
3. Mỗi cặp `(field, operator)` của cú pháp GET có **đúng một giá trị**. Nếu lặp lại cùng key, server trả lỗi thay vì tự chọn giá trị đầu/cuối.
4. Nhiều điều kiện khác nhau trong một GET được kết hợp bằng **AND**.
5. `in` tạo **OR trong cùng một field** với danh sách giá trị.
6. Với ví dụ này, `in` chỉ dùng trên các field có miền giá trị **không chứa dấu phẩy**. Giá trị được phân tách bằng dấu phẩy; không hỗ trợ escape dấu phẩy bên trong một phần tử ở profile GET.
7. Những biểu thức **OR giữa hai field khác nhau**, nhóm lồng nhau hoặc các filter phức tạp dùng một cơ chế truy vấn có cấu trúc được giới thiệu ở phần sau.

Không nên để client tự suy rằng gửi `filter[status][eq]=paid` hai lần có nghĩa là `status IN (...)`. Các framework có thể chọn giá trị đầu tiên, giá trị cuối hoặc mảng; nếu API không quy định, client và gateway dễ bất đồng cách parse.

### 2.1. Tên tham số có dấu ngoặc cần encoding

`[` và `]` trong tên query nên được percent-encode khi tạo URI đúng chuẩn:

```text
Dễ đọc:
filter[status][eq]=paid

Trên URI đã encode:
filter%5Bstatus%5D%5Beq%5D=paid
```

Tương tự, dấu hai chấm trong timestamp có thể thành `%3A`. Trong chuỗi có offset thời gian `+07:00`, dấu `+` cần được encode thành `%2B` khi dùng bộ giải mã query theo quy tắc form, vì nhiều framework hiểu dấu `+` chưa encode là khoảng trắng:

```text
Giá trị thời gian:
2026-11-27T16:00:00+07:00

Giá trị query an toàn:
2026-11-27T16%3A00%3A00%2B07%3A00
```

**Không nối URL bằng chuỗi thủ công với giá trị do người dùng nhập.** Dùng URL/query builder của SDK rồi kiểm thử URI thực tế được gửi; đồng thời thống nhất cách xử lý percent-encoding và Unicode ở gateway lẫn service.

### 2.2. Vì sao không dùng một tham số `filter` không định nghĩa?

```http
GET /v1/orders?filter=paid%20and%20november HTTP/1.1
Host: api.sales.example
```

Chuỗi này khó đảm bảo hai phía hiểu như nhau. Nếu API muốn dùng một **DSL**, phải định nghĩa đầy đủ grammar, escaping, toán tử, precedence, kiểu dữ liệu, giới hạn độ sâu và lỗi cú pháp; không thể chỉ nói “filter là chuỗi”.

Một tiêu chí quan trọng: **cùng request, cùng trạng thái dữ liệu và cùng quyền truy cập phải tạo cùng kết quả logic**, bất kể thư viện parse query bên phía caller.

## 3. Danh mục toán tử cần có ý nghĩa chính xác

| Toán tử minh họa | Nghĩa | Ví dụ | Ghi chú |
| --- | --- | --- | --- |
| `eq` | Bằng | `filter[status][eq]=paid` | So sánh theo **kiểu và quy tắc chuẩn hóa** của field. |
| `ne` | Khác | `filter[status][ne]=cancelled` | Cần công bố cách xử lý field thiếu/null. |
| `gt` | Lớn hơn **nghiêm ngặt** | `filter[totalAmount][gt]=500000` | Không bao gồm giá trị 500000. |
| `gte` | Lớn hơn hoặc bằng | `filter[totalAmount][gte]=500000` | Bao gồm 500000. |
| `lt` | Nhỏ hơn **nghiêm ngặt** | `filter[createdAt][lt]=2026-12-01T00:00:00Z` | Thường dùng làm cận trên của khoảng thời gian. |
| `lte` | Nhỏ hơn hoặc bằng | `filter[totalAmount][lte]=1000000` | Bao gồm 1000000. |
| `in` | Giá trị thuộc một tập | `filter[status][in]=paid,fulfilled` | OR trong **cùng field**, phần tử phải hợp kiểu và không rỗng. |
| `nin` | Giá trị **không thuộc** tập | `filter[status][nin]=cancelled,failed` | Không tự suy null/missing được bao gồm. |
| `contains` | Chuỗi chứa chuỗi con | `filter[displayName][contains]=Minh` | Phải nêu case sensitivity, Unicode và cách escape. |
| `startsWith` | Chuỗi bắt đầu bằng tiền tố | `filter[orderCode][startsWith]=WEB-` | Không tự là truy vấn regex. |
| `has` | Collection/nhãn chứa một phần tử | `filter[tags][has]=priority` | Phân biệt với `contains` trên string. |
| `isNull` | Giá trị null hoặc không, theo schema | `filter[archivedAt][isNull]=true` | Không đồng nghĩa với field vắng mặt nếu API phân biệt hai trường hợp. |
| `exists` | Thuộc tính có hiện diện không | `filter[optionalNote][exists]=false` | Chỉ hữu ích nếu data model phân biệt missing và null. |

**Không phải field nào cũng hỗ trợ mọi toán tử.** Ví dụ `status` chỉ hỗ trợ `eq`/`in`/`ne`/`nin`, `totalAmount` hỗ trợ so sánh thứ tự, `createdAt` hỗ trợ khoảng thời gian, còn `tags` hỗ trợ `has`. Nếu API cho `gt` với một mã ID không có thứ tự nghiệp vụ, người dùng có thể suy ra một ý nghĩa không tồn tại.

### 3.1. So sánh số: `gt` khác `gte`

Giả sử `totalAmount` là `500000`:

```text
totalAmount > 500000    => false
totalAmount >= 500000   => true
totalAmount < 500000    => false
totalAmount <= 500000   => true
```

Hai ký tự thêm/bớt ở toán tử có thể quyết định một đơn hàng có được đưa vào báo cáo hay không. Contract phải ghi cả **cận có bao gồm hay không** và giá trị được so sánh theo đơn vị nào.

### 3.2. `in` không phải so khớp chuỗi chứa dấu phẩy

Theo profile GET của bài:

```text
filter[status][in]=paid,fulfilled
```

có nghĩa:

```text
status = "paid" OR status = "fulfilled"
```

không có nghĩa `status = "paid,fulfilled"`. Với field có giá trị chuỗi **có thể chứa dấu phẩy** như tên sản phẩm, không dùng cú pháp CSV này: hãy dùng biểu diễn **mảng có cấu trúc** trong request search riêng hoặc một kiểu query được định nghĩa khác.

Client phải biết danh sách rỗng bị xử lý thế nào. Ví dụ API này **từ chối** `filter[status][in]=` và `filter[status][in]=paid,,fulfilled`, thay vì âm thầm hiểu thành “tất cả” hoặc loại phần tử rỗng.

### 3.3. `contains`, `startsWith` và so khớp văn bản

`contains=Minh` có thể được hiểu theo nhiều cách: phân biệt chữ hoa/thường, bỏ dấu, chuẩn hóa Unicode, so theo locale hay full-text search theo token. Đây là các **hành vi khác nhau**.

Trong hợp đồng ví dụ:

- `displayName[contains]` là **substring match** trên một dạng Unicode được server chuẩn hóa.
- API phải công bố có phân biệt hoa/thường và dấu tiếng Việt không; không tự mặc định tìm “Minh” sẽ khớp “Mình”.
- `%` và `_` trong giá trị filter là **ký tự dữ liệu**, không phải wildcard SQL do client điều khiển.
- Nếu cần tìm kiếm toàn văn theo relevance, stemming hoặc fuzzy matching, nên có tham số `q` hoặc API search riêng với semantics rõ, không tự biến `contains` thành full-text search.

Lựa chọn chuẩn hóa/ngôn ngữ có thể ảnh hưởng kết quả và thứ tự sắp xếp, nên là phần của hợp đồng cần quản lý tương thích.

## 4. Kiểu dữ liệu là điều kiện bắt buộc của phép so sánh

### 4.1. Danh mục field có thể lọc

| Field công khai | Kiểu/đơn vị | Toán tử cho phép | Ví dụ hợp lệ | Ví dụ không hợp lệ |
| --- | --- | --- | --- | --- |
| `status` | enum: `pending`, `paid`, `fulfilled`, `cancelled` | `eq`, `ne`, `in`, `nin` | `paid,fulfilled` cho `in` | `PAID` nếu enum phân biệt hoa/thường |
| `createdAt` | instant RFC 3339 có offset | `eq`, `gt`, `gte`, `lt`, `lte` | `2026-11-27T09:00:00Z` | `27/11/2026 09:00` |
| `totalAmount` | decimal không âm, đơn vị VND | `eq`, `gt`, `gte`, `lt`, `lte` | `500000.00` | `500k` |
| `warehouseId` | chuỗi định danh | `eq`, `in` | `WH-HCM` | `gt=WH-HCM` |
| `customerId` | chuỗi định danh | `eq` | `cust_872` | `contains=872` theo ví dụ này |
| `isGift` | boolean | `eq` | `true` hoặc `false` | `1` hoặc `yes` |
| `orderCode` | string | `eq`, `startsWith` | `WEB-` | pattern regex tùy ý |
| `tags` | tập chuỗi đã chuẩn hóa | `has` | `priority` | `gt=priority` |
| `archivedAt` | instant hoặc null | `isNull`, và so sánh thời gian khi không null | `isNull=true` | `eq=null` nếu hợp đồng không cho phép |

Không cho client chọn một đường dẫn tùy ý tới các trường nội bộ như `paymentCardNumber`, `internalCost` hay `tenantId`. **Schema của response có thể chứa nhiều trường hơn danh mục field được phép lọc.**

### 4.2. Boolean không phải truthy/falsy

Với `isGift`, quy ước minh họa chỉ nhận **hai chuỗi chính xác** sau khi giải mã URI:

```text
filter[isGift][eq]=true
filter[isGift][eq]=false
```

Không âm thầm coi `"false"` là true vì đó là chuỗi không rỗng trong một số ngôn ngữ lập trình. Không nhận `yes`, `1`, `FALSE` hoặc khoảng trắng nếu hợp đồng chưa nói rõ cách chuẩn hóa.

Nếu client gửi `filter[isGift][eq]=`, đó là **giá trị rỗng không hợp lệ**, không phải “không lọc”.

### 4.3. Decimal, integer và phép so sánh

Với tiền, phải xác định:

- `totalAmount` là tổng trước hay sau thuế, hoàn tiền, phí vận chuyển, khuyến mại?
- Đơn vị là VND, đơn vị nhỏ nhất hay cấu trúc `amount/currency`?
- `500000.00` và `500000` có được coi bằng nhau theo numeric decimal không?
- Có chấp nhận dấu âm, ký hiệu tiền tệ, dấu phân cách hàng nghìn hoặc số mũ không?
- Có giới hạn số chữ số, scale, phạm vi không? Chuyển đổi có gây tràn số hoặc mất độ chính xác không?

Một chính sách ví dụ: chấp nhận decimal ở dạng số thập phân thông thường, không có dấu phân nhóm hoặc đơn vị trong chuỗi, so theo **giá trị số decimal** thay vì thứ tự từ điển. Nếu API quản lý nhiều loại tiền, phải **quy định currency của phép so sánh**, không cộng/so số tiền ở các currency khác nhau như thể cùng một đơn vị.

Không so `"1000000" < "500000"` theo chuỗi; lexicographical ordering có thể đưa ra kết quả sai với số.

### 4.4. Thời gian, timezone và khoảng ngày

Muốn lấy đơn được tạo trong **tháng 11/2026 UTC**, dùng khoảng nửa mở:

```text
createdAt >= 2026-11-01T00:00:00Z
createdAt <  2026-12-01T00:00:00Z
```

Tương ứng:

```http
GET /v1/orders?filter%5BcreatedAt%5D%5Bgte%5D=2026-11-01T00%3A00%3A00Z&filter%5BcreatedAt%5D%5Blt%5D=2026-12-01T00%3A00%3A00Z HTTP/1.1
Host: api.sales.example
```

Khoảng `[start, end)` (bao gồm cận đầu, không bao gồm cận cuối) tránh lỗi “23:59:59.999” khi backend có độ phân giải cao hơn millisecond. Nếu yêu cầu “tháng 11 theo giờ Việt Nam”, hai mốc phải được đổi đúng sang instant tương ứng, ví dụ tháng 11 bắt đầu `2026-10-31T17:00:00Z` và tháng 12 bắt đầu `2026-11-30T17:00:00Z`, **không tự lấy hai mốc UTC của tháng 11**.

Một field có kiểu **calendar date** như `businessDate=2026-11-27` khác instant `createdAt=2026-11-27T00:00:00Z`. Ngày lịch không chứa timezone; nếu ánh xạ sang instant phải xác định múi giờ, quy tắc DST và ngày kinh doanh. Contract không nên nhận chuỗi ngày mơ hồ rồi tự dùng timezone của server.

### 4.5. Null, không tồn tại và chuỗi rỗng

Có ba tình trạng khác nhau:

```json
{"archivedAt": null}
```

```json
{}
```

```json
{"archivedAt": ""}
```

Trường `archivedAt` lần lượt **có mặt với null**, **vắng mặt**, **có chuỗi rỗng**. API có thể chuẩn hóa hai tình huống đầu thành cùng trạng thái nếu schema dữ liệu được thiết kế như vậy, nhưng không được mặc định vì JSON và database có thể phân biệt.

Trong profile minh họa, đối với field `archivedAt` luôn có trong representation:

- `isNull=true` chọn đối tượng có giá trị `null`.
- `isNull=false` chọn đối tượng có giá trị timestamp hợp lệ.
- `eq=null` không được nhận.
- `exists` chỉ dành cho những trường có thể thật sự **vắng mặt**, và quy tắc khi field missing phải được công bố riêng.

Phép so `ne=paid` không mặc định làm các bản ghi `status=null` được chọn, tương tự các phép phủ định theo SQL ba giá trị. **Không suy ra hành vi null của mọi backend từ ký hiệu toán tử**; server phải công bố và chuẩn hóa cách xử lý bất kể lưu ở SQL, NoSQL hay search engine.

## 5. Tổ hợp điều kiện: AND, OR, NOT và độ ưu tiên

### 5.1. AND giữa các tham số khác nhau

Theo profile GET:

```text
filter[status][eq]=paid
filter[totalAmount][gte]=500000
```

được hiểu là:

```text
status = "paid"
AND totalAmount >= 500000
```

Không có ngầm định “OR vì hai tham số xuất hiện cùng cấp” hay “server chọn một trong hai”. Thứ tự tham số trên URL cũng **không làm thay đổi ý nghĩa logic**.

### 5.2. OR trong cùng một field thông qua `in`

```text
filter[status][in]=paid,fulfilled
filter[warehouseId][in]=WH-HCM,WH-HN
```

có nghĩa:

```text
(status = "paid" OR status = "fulfilled")
AND
(warehouseId = "WH-HCM" OR warehouseId = "WH-HN")
```

**Không** có nghĩa “đơn paid trong WH-HCM **hoặc** đơn fulfilled trong WH-HN”, bởi hai tập `in` được tổ hợp bằng AND theo từng field.

### 5.3. Nhiều điều kiện cho cùng một field

```text
filter[totalAmount][gte]=500000
filter[totalAmount][lt]=1000000
```

được hiểu là:

```text
totalAmount >= 500000 AND totalAmount < 1000000
```

Nếu gửi hai điều kiện mâu thuẫn như `gte=1000000` và `lt=500000`, một lựa chọn hợp đồng là trả **`200 OK` với danh sách rỗng**, vì biểu thức hợp lệ nhưng không thể thỏa; lựa chọn khác là **`422`** để phản hồi mâu thuẫn logic mà API chủ động kiểm tra. Cần công bố nhất quán; bài này chọn **`200 []` cho phạm vi hợp lệ nhưng không có kết quả**, và **`422` cho cú pháp/giá trị/điều kiện không hợp lệ**.

### 5.4. NOT không thể chỉ là dấu `!` mơ hồ

```text
filter[status][nin]=cancelled,failed
```

là phép **phủ định thuộc một tập** trong cùng field theo quy ước bài học. Nhưng khi dữ liệu có null, missing hoặc enum mới, cần công bố cách xử lý trường không có giá trị; tránh ngầm chuyển mọi điều kiện NOT thành một phép “không phải X” có hành vi khác trên mỗi storage engine.

Với biểu thức hỗn hợp:

```text
(status = paid OR status = fulfilled)
AND NOT (warehouseId = WH-DN OR isGift = true)
```

cú pháp GET đơn giản của bài **không đủ để diễn đạt tất cả nhóm NOT/OR**. Không cố ép client ghép chuỗi query dài với dấu ngoặc và hy vọng parser hiểu. Nếu cần, chọn một grammar có cấu trúc rõ.

### 5.5. OR giữa nhiều field: sử dụng filter tree có cấu trúc

Một lựa chọn thiết kế cho truy vấn phức tạp là endpoint search:

```http
POST /v1/orders/search HTTP/1.1
Host: api.sales.example
Authorization: Bearer <access-token>
Content-Type: application/json
Accept: application/json

{
  "filter": {
    "and": [
      {
        "or": [
          {"field": "status", "op": "eq", "value": "paid"},
          {"field": "status", "op": "eq", "value": "fulfilled"}
        ]
      },
      {"field": "totalAmount", "op": "gte", "value": "500000.00"},
      {"field": "createdAt", "op": "gte", "value": "2026-11-01T00:00:00Z"},
      {"field": "createdAt", "op": "lt", "value": "2026-12-01T00:00:00Z"}
    ]
  },
  "sort": [{"field": "createdAt", "direction": "desc"}],
  "pageSize": 50
}
```

Trong profile JSON này:

- Mỗi node là **`and`**, **`or`**, **`not`** hoặc một điều kiện `field/op/value`; server từ chối node có nhiều loại cùng lúc.
- `and` đòi tất cả nhánh đúng; `or` đòi ít nhất một nhánh đúng; `not` phủ định **một node**.
- Cấu trúc cây định nghĩa **độ ưu tiên rõ ràng**, không phụ thuộc vào quy tắc đoán ngầm của dấu ngoặc.
- Cần giới hạn **độ sâu, số node và tổng số phần tử tập** để tránh truy vấn quá nặng.
- `value` có kiểu do schema của từng field xác định; ví dụ `totalAmount` dùng decimal string, `createdAt` dùng RFC 3339 instant.

`POST /search` ở đây dùng làm **truy vấn chỉ đọc về mặt ứng dụng** nhưng vẫn là HTTP `POST`, **không phải phương thức safe theo HTTP** và không được hưởng mặc định cơ chế cache/prefetch của `GET`. Nếu hệ thống muốn dùng một chuẩn query khác như OData, hãy chọn và tài liệu hóa **phiên bản cùng grammar cụ thể**, không pha trộn cú pháp tùy ý.

### 5.6. Hạn chế độ phức tạp của cây điều kiện

Nếu hỗ trợ filter tree, hợp đồng có thể chọn:

| Giới hạn minh họa | Giá trị | Mục đích |
| --- | --- | --- |
| Độ sâu lớn nhất | 4 | Chặn cây logic lồng quá sâu. |
| Số node điều kiện | 20 | Giới hạn chi phí parse và thực thi. |
| Số phần tử `in` | 20 | Tránh danh sách rất lớn. |
| Độ dài chuỗi filter | 200 ký tự/giá trị | Kiểm soát bộ nhớ và truy vấn. |
| `contains` tối thiểu | 2 ký tự | Giảm truy vấn quá rộng, tùy nghiệp vụ. |
| Thời gian truy vấn | Có timeout/budget theo endpoint | Tránh làm nghẽn nguồn dữ liệu. |

Đây là giới hạn **ví dụ**, không phải các ngưỡng chuẩn. Không nên chỉ đặt maximum URL length mà bỏ qua **chi phí biểu thức**; một filter ngắn với điều kiện full-text/regex không giới hạn cũng có thể rất tốn.

## 6. Lọc trên mảng hoặc đối tượng lồng nhau: “cùng phần tử” hay “phần tử bất kỳ”?

Một đơn có hai dòng hàng:

```json
{
  "id": "ord_106",
  "items": [
    {"sku": "SKU-A", "quantity": 1},
    {"sku": "SKU-B", "quantity": 10}
  ]
}
```

Yêu cầu:

> “Tìm đơn **có một dòng hàng** vừa là `SKU-A` **vừa** có `quantity >= 5`.”

Nếu API tách hai điều kiện:

```text
items.sku = "SKU-A"
AND items.quantity >= 5
```

và thực hiện mỗi điều kiện theo kiểu “tồn tại bất kỳ phần tử”, nó có thể trả `ord_106` vì **dòng thứ nhất** khớp SKU, **dòng thứ hai** khớp số lượng. Đây là **false positive** vì **không có dòng nào đáp ứng cả hai điều kiện**.

Nếu hỗ trợ lọc mảng, hãy phân biệt:

- **`any` với một predicate chung:** có **ít nhất một phần tử** đáp ứng **toàn bộ** điều kiện.
- **`all`:** **mọi phần tử** đáp ứng điều kiện; phải nêu kết quả với mảng rỗng.
- **`none`:** không có phần tử nào đáp ứng.
- **`has`:** array/set có chứa một giá trị cụ thể.

Ví dụ filter tree minh họa:

```json
{
  "filter": {
    "any": {
      "path": "items",
      "where": {
        "and": [
          {"field": "sku", "op": "eq", "value": "SKU-A"},
          {"field": "quantity", "op": "gte", "value": 5}
        ]
      }
    }
  }
}
```

Biểu thức trên **không khớp `ord_106`**. Nó sẽ khớp đơn có một phần tử `{"sku":"SKU-A","quantity":5}` hoặc hơn, theo quy tắc đã công bố.

Đừng mặc định đường dẫn dạng dấu chấm `items.sku` luôn có ngữ nghĩa “cùng phần tử”. JSONPath, SQL JOIN, document database và search index có thể diễn giải khác nhau. **Hợp đồng API phải đứng trên chi tiết backend**, đặc biệt khi thay đổi công nghệ lưu trữ.

## 7. Tham số không có, rỗng, trùng hoặc không được hỗ trợ

### 7.1. Bốn tình huống khác nhau

| Request | Ý nghĩa theo hợp đồng minh họa |
| --- | --- |
| `GET /v1/orders` | Không có bộ lọc tùy chọn; trả tập đơn **được phép xem** theo default. |
| `GET /v1/orders?filter[status][eq]=paid` | Lọc chính xác trạng thái `paid`. |
| `GET /v1/orders?filter[status][eq]=` | **Lỗi validation**; không coi như không lọc. |
| `GET /v1/orders?filter[unknown][eq]=x` | **Lỗi field không hỗ trợ**; không tự bỏ qua. |

Tại sao không âm thầm bỏ qua filter sai? Vì người gọi có thể tin kết quả đã bị giới hạn nhưng server thực tế **trả một tập rộng hơn**, gây lỗi hiển thị, xử lý nhầm tài nguyên hoặc lộ dữ liệu nếu phân quyền cũng sai.

### 7.2. Duplicate query parameters

```http
GET /v1/orders?filter[status][eq]=paid&filter[status][eq]=cancelled HTTP/1.1
Host: api.sales.example
```

Trong profile ví dụ, đây là **lỗi duplicate condition key**. Không có quy tắc HTTP mặc định rằng hai key như vậy là `paid OR cancelled`, `paid AND cancelled` hoặc “chọn giá trị cuối”. Gateway, framework và backend cần **cùng một cách giải mã** và test những request có key lặp.

Nếu muốn hỗ trợ nhiều giá trị cho một trường, dùng toán tử `in` với danh sách hợp lệ; không trộn với lặp key để tránh hành vi không đồng nhất.

### 7.3. Unknown operator và kiểu giá trị sai

```text
filter[createdAt][after]=2026-11-01
filter[totalAmount][gte]=five-hundred
filter[status][gt]=paid
```

Cả ba có thể bị từ chối: `after` không nằm trong vocabulary toán tử của profile, `five-hundred` không phải decimal hợp lệ, và `gt` không được phép với enum `status`. API nên trả **mã lỗi ổn định** và **đường dẫn field/operator** cho máy xử lý, thay vì `200 []` khiến caller tưởng “không có đơn phù hợp”.

### 7.4. Điều kiện hợp lệ nhưng không có kết quả

```http
GET /v1/orders?filter[status][eq]=paid&filter[totalAmount][gte]=999999999 HTTP/1.1
Host: api.sales.example
```

Nếu dữ liệu không có đơn thỏa điều kiện, phản hồi phù hợp là `200 OK` với danh sách rỗng theo schema collection:

```json
{
  "data": [],
  "page": {
    "nextCursor": null,
    "hasMore": false
  }
}
```

**Không tự trả `404 Not Found` chỉ vì tập kết quả sau lọc rỗng**. `404` phù hợp hơn khi tài nguyên đích không tồn tại/không được công bố; collection tồn tại nhưng truy vấn cho không kết quả là tình huống bình thường.

## 8. Filter phải thống nhất với sort và pagination

Lọc chỉ xác định **những phần tử được chọn**; để các trang nhất quán, API còn cần xác định **thứ tự** và **ranh giới trang**.

### 8.1. Thứ tự ổn định và tie-breaker

Nếu sort chỉ dùng `createdAt desc`, hai đơn cùng timestamp có thể đổi chỗ giữa các lần gọi. Với cursor pagination, nên thêm khóa duy nhất như `id desc`:

```text
ORDER BY createdAt DESC, id DESC
```

`createdAt` phải có ý nghĩa và kiểu thời gian rõ; `id` là tie-breaker ổn định. Thứ tự trong SQL chỉ là **cách triển khai gợi ý**, không phải API cho phép client tự gửi SQL.

Ví dụ:

```http
GET /v1/orders?filter%5Bstatus%5D%5Beq%5D=paid&sort=-createdAt,-id&pageSize=2 HTTP/1.1
Host: api.sales.example
Authorization: Bearer <access-token>
```

Response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "data": [
    {"id": "ord_105", "status": "paid", "createdAt": "2026-11-25T04:00:00Z"},
    {"id": "ord_101", "status": "paid", "createdAt": "2026-11-02T08:00:00Z"}
  ],
  "page": {
    "pageSize": 2,
    "nextCursor": null,
    "hasMore": false
  }
}
```

Kết quả minh họa chỉ dựa trên tập dữ liệu nhỏ ở đầu bài. Trong tập thực lớn hơn, `nextCursor` có thể là opaque token thể hiện vị trí sau phần tử cuối. API cần công bố `pageSize` tối đa, sort mặc định và những trường được phép sort.

### 8.2. Cursor phải gắn với bộ lọc và sắp xếp

Giả sử client truy vấn trang đầu với:

```text
filter[status][eq]=paid
sort=-createdAt,-id
pageSize=50
```

Sau đó dùng `nextCursor` nhưng đổi filter thành `status=cancelled`. Cursor từ tập `paid` **không được tùy tiện tái sử dụng** cho tập `cancelled`. Provider có thể:

- Gói **filter chuẩn hóa, sort, tenant và snapshot/version cần thiết** vào token có cơ chế chống giả mạo/phân quyền phù hợp; hoặc
- Lưu trạng thái cursor phía server và liên kết nó với request ban đầu.

Khi mismatch, nên trả lỗi có mã rõ như `CURSOR_FILTER_MISMATCH` hoặc `INVALID_CURSOR` theo hợp đồng, không đưa client tới một vị trí bất kỳ trong tập mới. Không để caller sửa token cursor để vượt scope quyền.

### 8.3. Cập nhật đồng thời có thể làm thay đổi tập kết quả

`sort=-createdAt,-id` và cursor đúng không tự tạo **snapshot cố định**. Nếu giữa hai trang, một đơn chuyển `pending → paid` hoặc bị xóa, tập lọc đã thay đổi. Tùy mô hình nhất quán, kết quả có thể không giống một báo cáo ở một thời điểm duy nhất.

Hợp đồng phải chọn:

1. **Live pagination:** mỗi trang dựa vào trạng thái hiện tại, có thể xuất hiện khác biệt khi dữ liệu biến đổi; nêu giới hạn rõ.
2. **Snapshot pagination:** gắn truy vấn với snapshot/transaction hoặc phiên bản đọc trong thời hạn công bố để các trang cùng nhìn một tập nhất quán, có chi phí lưu trữ/tính toán.

Nếu nghiệp vụ cần đối soát tài chính, tính tất cả đơn đúng một lần, nên cân nhắc snapshot/export job hoặc endpoint được thiết kế cho tính nhất quán thay vì cho rằng mọi API cursor đều ổn định tuyệt đối.

### 8.4. Total count có thể tốn kém hoặc không chính xác tức thời

`totalCount` khi có filter phức tạp có thể đòi một truy vấn đếm tốn tài nguyên, đặc biệt với dữ liệu lớn hoặc search index eventual consistency. API nên quy định nó là **exact, approximate, optional hay không hỗ trợ**. Đừng trả `totalCount=1000` như chính xác nếu chỉ là ước lượng.

Số trang kiểu offset cũng có thể thay đổi khi có insert/delete trước vị trí offset. Với collection lớn và thứ tự ổn định, **keyset/cursor pagination** thường phù hợp hơn cho duyệt tiếp, nhưng phải đánh giá nhu cầu nhảy trang, truy cập ngẫu nhiên và mô hình dữ liệu.

## 9. Bộ lọc và bảo mật: dữ liệu hợp lệ không có nghĩa truy cập hợp lệ

### 9.1. Mọi truy vấn đều phải bị giới hạn bởi quyền server xác minh

Giả sử người dùng thuộc tenant `tenant-A` gửi:

```http
GET /v1/orders?filter%5BtenantId%5D%5Beq%5D=tenant-B HTTP/1.1
Host: api.sales.example
Authorization: Bearer <access-token>
```

Nếu API không hỗ trợ lọc `tenantId` công khai, cần từ chối field đó; dù hỗ trợ ở nội bộ, server **không được tin giá trị tenantId do caller gửi làm nguồn phân quyền**. Scope tài nguyên phải xuất phát từ thông tin xác thực và quy tắc authorization:

```text
authorizedScope(caller)
AND validatedClientFilters
```

Không được để filter phức tạp với OR/NOT làm **vô hiệu hóa** điều kiện scope:

```text
SAI (do precedence):
tenant = A AND status = paid OR status = fulfilled

ĐÚNG:
tenant = A AND (status = paid OR status = fulfilled)
```

Với bản SQL tương đương, phép nhóm điều kiện phải giữ đúng để không trả đơn `fulfilled` của tenant khác. Scope quyền phải được áp dụng ở mọi đường thực thi, kể cả truy vấn search JSON, count, export, cache và cursor.

### 9.2. Không cho client chèn SQL hoặc tên cột bất kỳ

Anti-pattern:

```javascript
// Minh họa nguy hiểm: nối thẳng field/operator/value vào SQL
const sql = "SELECT * FROM orders WHERE " +
  req.query.field + " " + req.query.operator + " '" + req.query.value + "'";
```

Thiết kế đúng là **parse rồi validate thành cấu trúc trung gian có kiểu** và ánh xạ tên field/toán tử từ allowlist; giá trị được truyền bằng **parameter binding**. Không chỉ dựa vào parameterization của value nếu tên cột và toán tử vẫn được nối từ input không kiểm soát.

Ví dụ **mang tính khái niệm**:

```text
Input: filter[totalAmount][gte]=500000
Validate field: totalAmount -> orders.total_amount (allowlist)
Validate operator: gte -> >= (allowlist)
Parse value: Decimal("500000")
Authorization: tenant từ verified identity
Parameterized predicate:
  WHERE tenant_id = :authorizedTenant
    AND total_amount >= :minimumAmount
```

Không cho client truy cập mọi thuộc tính của database thông qua đường dẫn `filter[anything]`. Những field nhạy cảm có thể được phép hiển thị ở một vai trò nhưng không được phép lọc vì chúng tạo nguy cơ suy luận thông tin nhờ kết quả rỗng/số lượng.

### 9.3. Chi phí truy vấn là một ranh giới bảo mật

`contains` trên chuỗi dài, wildcard đầu, regex tùy ý, OR quá nhiều nhánh, `in` hàng nghìn giá trị hoặc sort trên cột không có index có thể tốn CPU/I/O và gây từ chối dịch vụ.

Nên có:

- Allowlist field và operator theo endpoint/role.
- Giới hạn `pageSize`, độ dài URL, số filter, kích thước `in`, độ sâu cây và tổng số node.
- Timeout, ngân sách thực thi, rate limit và giám sát truy vấn chậm.
- Index thích hợp cho những filter + sort phổ biến; không hứa mọi tổ hợp đều có cùng độ trễ.
- Chính sách hạn chế full scan/export, đặc biệt cho caller đa tenant.

URL query có thể xuất hiện trong access log, lịch sử trình duyệt và hệ thống analytics. **Không gửi token, thông tin định danh nhạy cảm hoặc bí mật dưới dạng filter trong URL** nếu không có biện pháp kiểm soát thích hợp. Dùng POST body cho truy vấn nhạy cảm có thể giảm một số kênh lộ URL, nhưng **không tự bảo đảm riêng tư**: log body, quyền truy cập và lưu giữ vẫn cần kiểm soát.

## 10. Tách các bước: parse, kiểm tra, biên dịch và thực thi

Một pipeline có thể được thiết kế:

```mermaid
flowchart TD
    A["GET /v1/orders?..."]
    B["Giải mã URI & parse<br/>query keys/values"]
    C{"Cú pháp và key<br/>có đúng profile?"}
    D["400 / 422<br/>Invalid filter syntax"]
    E["Validate allowlist<br/>field, operator, type"]
    F{"Giá trị/độ phức tạp<br/>có hợp lệ?"}
    G["400 / 422<br/>Invalid filter value"]
    H["Xây AST có kiểu<br/>AND / IN / comparison"]
    I["Gắn authorization scope<br/>và sort/page policy"]
    J["Biên dịch predicate có tham số<br/>và thực thi có budget"]
    K["Response collection + cursor<br/>hoặc lỗi có mã ổn định"]
    A --> B --> C
    C -->|"Không"| D
    C -->|"Có"| E --> F
    F -->|"Không"| G
    F -->|"Có"| H --> I --> J --> K
```

Trong pipeline này, **AST** (*abstract syntax tree*) là mô hình biểu thức đã parse và chuẩn hóa trước khi dịch sang câu lệnh của database/search engine. Ví dụ:

```json
{
  "and": [
    {"field": "status", "op": "in", "values": ["paid", "fulfilled"]},
    {"field": "totalAmount", "op": "gte", "value": "500000"},
    {"field": "createdAt", "op": "lt", "value": "2026-12-01T00:00:00Z"}
  ]
}
```

AST là **mô hình nội bộ minh họa**, không nhất thiết xuất hiện trong response. Tầng biên dịch cần giữ đúng toán tử và null semantics kể cả khi triển khai từ SQL sang document database hoặc search index.

### 10.1. Đừng để lỗi parser bị biến thành truy vấn “lấy tất cả”

Sai:

```text
try parse filter
catch:
  filters = []
execute GET /orders (unfiltered)
```

Nếu caller truyền filter vì muốn giới hạn đơn hàng, lỗi parse mà bị bỏ qua có thể tạo một truy vấn rộng không mong muốn. Đúng hơn là **fail fast** với lỗi có cấu trúc, không áp dụng filter một phần nếu toàn bộ biểu thức cần được xử lý như một đơn vị.

### 10.2. Những điều kiện mâu thuẫn với authorization

Không chỉ apply authorization trên kết quả sau khi lấy toàn bộ dữ liệu về bộ nhớ: điều này có thể tạo truy vấn rất rộng, tốn tài nguyên hoặc lộ dữ liệu qua logging. Phải áp scope ở tầng truy vấn/nguồn dữ liệu đáng tin và kiểm thử các trường hợp OR/NOT, nested array, aggregation, count, page cursor.

## 11. Hợp đồng lỗi khi bộ lọc không hợp lệ

Một API có thể chọn `400 Bad Request` cho cú pháp query không hợp lệ và `422 Unprocessable Content` cho giá trị/điều kiện đúng cú pháp nhưng không được phép theo profile. Đây là **quy ước của API ví dụ**; một số API chọn `400` cho cả hai. Điều quan trọng là mapping nhất quán, có mã lỗi và path để consumer sửa request.

Ví dụ sai kiểu:

```http
GET /v1/orders?filter%5BtotalAmount%5D%5Bgte%5D=abc HTTP/1.1
Host: api.sales.example
Accept: application/problem+json
```

Response:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.sales.example/problems/invalid-filter",
  "title": "Bộ lọc không hợp lệ",
  "status": 422,
  "code": "INVALID_FILTER_VALUE",
  "invalidParams": [
    {
      "name": "filter[totalAmount][gte]",
      "reason": "Giá trị phải là decimal hợp lệ.",
      "expectedType": "decimal"
    }
  ]
}
```

Đây là ví dụ **Problem Details (RFC 9457)**; `code`, `invalidParams`, `name`, `reason` và `expectedType` là trường mở rộng do API định nghĩa. Consumer nên xử lý theo `code` và cấu trúc đã công bố, **không parse chuỗi `reason` bằng tiếng Việt**.

### 11.1. Danh mục lỗi cần phân biệt

| Mã ứng dụng minh họa | Tình huống | Hướng xử lý của client |
| --- | --- | --- |
| `INVALID_FILTER_SYNTAX` | Tên tham số/grammar sai hoặc ngoặc không cân bằng | Sửa cách serialize query. |
| `UNKNOWN_FILTER_FIELD` | Field không có trong allowlist | Sửa tên hoặc nâng cấp contract. |
| `UNSUPPORTED_FILTER_OPERATOR` | Toán tử không được field hỗ trợ | Chọn toán tử hợp lệ theo tài liệu. |
| `INVALID_FILTER_VALUE` | Giá trị sai kiểu, enum lạ, timestamp không hợp lệ | Sửa giá trị trước khi gửi lại. |
| `DUPLICATE_FILTER_KEY` | Cùng field+operator xuất hiện lặp | Dùng `in` hoặc một biểu thức hợp lệ. |
| `FILTER_TOO_COMPLEX` | Quá giới hạn node/độ sâu/`in` | Đơn giản hóa query hoặc dùng export workflow. |
| `INVALID_DATE_RANGE` | Khoảng không hợp lệ theo chính sách | Điều chỉnh cận; phân biệt khoảng rỗng hợp lệ nếu contract cho phép. |
| `INVALID_CURSOR` | Cursor bị hỏng/hết hạn/sai scope | Bắt đầu lại truy vấn hoặc tải cursor mới. |
| `CURSOR_FILTER_MISMATCH` | Thay filter/sort khi dùng cursor cũ | Gửi lại đúng filter hoặc bắt đầu từ trang đầu. |

HTTP status và error code phải **được ghi vào tài liệu hợp đồng**. Không trả stack trace, SQL, tên bảng hoặc chi tiết tenant khác để giải thích lỗi filter; phần chi tiết hỗ trợ có thể tra bằng request ID theo phân quyền.

### 11.2. Unknown field không được bỏ qua rồi trả 200

```text
filter[sttaus][eq]=paid   # sai chính tả
```

Nếu server không nhận ra `sttaus`, kết quả “trả tất cả đơn” là nguy hiểm. Với profile strict, phải trả `UNKNOWN_FILTER_FIELD`, không xem lỗi chính tả là tham số tùy chọn vô hại. Đặc biệt với hệ thống báo cáo, client có thể dùng kết quả để tính tổng tiền hoặc tự động xuất dữ liệu.

## 12. Thể hiện hợp đồng trong OpenAPI và tài liệu

Không phải mọi công cụ OpenAPI đều biểu diễn tốt grammar query **lồng ngoặc tùy ý**. Với profile GET giới hạn, có thể khai báo **từng tham số cụ thể** thay vì dựa vào một object mơ hồ.

Ví dụ OpenAPI 3.1 rút gọn:

```yaml
paths:
  /v1/orders:
    get:
      summary: Liệt kê đơn hàng theo bộ lọc được hỗ trợ
      parameters:
        - in: query
          name: filter[status][in]
          required: false
          description: >
            Danh sách enum phân tách bằng dấu phẩy; OR trong cùng field.
            Ví dụ: paid,fulfilled. Không nhận phần tử rỗng.
          schema:
            type: string
            pattern: '^(pending|paid|fulfilled|cancelled)(,(pending|paid|fulfilled|cancelled))*$'
        - in: query
          name: filter[createdAt][gte]
          required: false
          description: Cận thời gian bắt đầu, bao gồm; RFC 3339 instant.
          schema:
            type: string
            format: date-time
        - in: query
          name: filter[createdAt][lt]
          required: false
          description: Cận thời gian kết thúc, không bao gồm; RFC 3339 instant.
          schema:
            type: string
            format: date-time
        - in: query
          name: filter[totalAmount][gte]
          required: false
          description: Decimal VND; so theo giá trị số.
          schema:
            type: string
            pattern: '^[0-9]+([.][0-9]{1,2})?$'
        - in: query
          name: sort
          required: false
          description: Ví dụ -createdAt,-id; field được phép do API công bố.
          schema:
            type: string
        - in: query
          name: pageSize
          required: false
          schema:
            type: integer
            minimum: 1
            maximum: 100
      responses:
        '200':
          description: Collection với phân trang.
        '400':
          description: Cú pháp bộ lọc không hợp lệ.
        '422':
          description: Giá trị hoặc toán tử bộ lọc không hợp lệ.
```

Đoạn trên chỉ khai báo **một phần các filter** đã ví dụ trong bài. Để xuất bản endpoint hoàn chỉnh, phải bổ sung mọi tham số hỗ trợ, response schema, Problem Details, bảo mật, pagination, giới hạn độ dài và các quy tắc tổ hợp. **Tên tham số có `[`/`]` phải được client percent-encode khi tạo URI**; các tool code generation cần được kiểm thử với tên query như vậy.

### 12.1. Dữ liệu mẫu dùng để thử bằng cURL

```bash
curl --get 'https://api.sales.example/v1/orders' \
  --header 'Authorization: Bearer <access-token>' \
  --header 'Accept: application/json' \
  --data-urlencode 'filter[status][in]=paid,fulfilled' \
  --data-urlencode 'filter[createdAt][gte]=2026-11-01T00:00:00Z' \
  --data-urlencode 'filter[createdAt][lt]=2026-12-01T00:00:00Z' \
  --data-urlencode 'filter[totalAmount][gte]=500000'
```

`--data-urlencode` kết hợp `--get` giúp truyền các query value có dấu hai chấm và key có ngoặc mà không nối URL thủ công. Đây chỉ là ví dụ; host và token không thực.

### 12.2. Tài liệu prose vẫn cần thiết

JSON Schema/OpenAPI có thể xác minh **kiểu, enum, pattern** của từng tham số, nhưng không tự nói hết:

- AND/OR giữa các tham số khác nhau và nhiều toán tử trên cùng field.
- Cách xử lý null và missing, string collation, case sensitivity, timezone.
- Giới hạn complexity, quyền truy cập, tính nhất quán với cursor.
- Chi phí truy vấn, tổng đếm chính xác hay ước lượng.
- Hành vi khi filter hợp lệ cho tập rỗng và khi client gửi filter sai.

Hãy viết ví dụ kết quả mong đợi trên tập dữ liệu nhỏ và bổ sung contract test tương ứng.

## 13. Tương thích khi thêm toán tử hoặc đổi ngữ nghĩa

### 13.1. Thêm hỗ trợ có thể thuận lợi nhưng không luôn an toàn

Ví dụ server v1 chỉ nhận `eq` và `in` trên `status`, server v2 thêm `nin`. Nếu consumer cũ không gửi toán tử mới, đó thường là mở rộng không phá vỡ. Nhưng **đổi mặc định** từ “AND giữa các field” sang “OR” là thay đổi hành vi lớn, dù tên parameter không đổi.

Một số thay đổi cần đánh giá cẩn thận:

| Thay đổi | Nguy cơ tương thích | Hướng xử lý |
| --- | --- | --- |
| Thêm field cho phép lọc | Thường ít ảnh hưởng client không dùng field mới | Công bố semantics, quyền và chi phí truy vấn. |
| Thêm toán tử mới | Thường ít ảnh hưởng nếu key cũ không đổi | Khóa syntax và giới hạn theo field. |
| `gte` chuyển thành `gt` | **Breaking**: thay tập kết quả ở ranh giới | Không đổi nghĩa toán tử cũ; cần toán tử/phiên bản khác. |
| Đổi `createdAt` từ UTC instant sang ngày địa phương | **Breaking** với filter thời gian | Thêm field/chế độ có timezone tường minh. |
| Đổi `in` từ OR thành AND | **Breaking** rõ ràng | Không tái định nghĩa; tạo toán tử mới. |
| Bắt đầu bỏ qua unknown filter | Có thể làm các request lỗi thành truy vấn rộng | Giữ strict error contract. |
| Đổi tìm kiếm từ case-sensitive sang insensitive | Thay tập kết quả | Công bố chế độ/field khác hoặc version. |
| Thay default sort | Ảnh hưởng pagination và client so trang | Cân nhắc version hoặc cam kết sort tường minh. |
| Thay định nghĩa `totalAmount` | Thay bản chất số được lọc | Cần quản lý phiên bản semantics nghiệp vụ. |

### 13.2. Duy trì bộ test tương thích

Một cách hữu ích là chạy cùng bộ dữ liệu cố định với server phiên bản trước và sau để so:

1. **Tập ID kết quả** theo điều kiện đã công bố.
2. **Thứ tự** khi sort giống nhau.
3. **Lỗi** đối với giá trị sai/unknown field.
4. **Phạm vi quyền** và khả năng lộ dữ liệu.
5. **Hành vi cursor** khi dùng cùng filter và dữ liệu không đổi.

Thay đổi một tối ưu index không nên làm thay logic boolean hoặc lựa chọn ranh giới. Khi thay backend, contract test phải chạy trên **engine mới**, đặc biệt các trường hợp `NULL`, Unicode, mảng và decimal.

## 14. Ma trận kiểm thử bộ lọc

| ID | Request/điều kiện | Kết quả mong đợi |
| --- | --- | --- |
| FIL-01 | `status[eq]=paid` | Chỉ có đơn `paid`, trong phạm vi quyền của caller. |
| FIL-02 | `status[in]=paid,fulfilled` | OR đúng trong cùng field, không hiểu là một chuỗi có dấu phẩy. |
| FIL-03 | `status[in]=paid,,fulfilled` | Lỗi giá trị danh sách không hợp lệ. |
| FIL-04 | `status[eq]` cùng `totalAmount[gte]` | AND giữa các field. |
| FIL-05 | `totalAmount[gt]=500000` khi amount bằng 500000 | Không chọn bản ghi ở đúng cận. |
| FIL-06 | `totalAmount[gte]=500000` khi amount bằng 500000 | Chọn bản ghi ở đúng cận. |
| FIL-07 | `createdAt[gte]=2026-11-01T00:00:00Z` và `createdAt[lt]=2026-12-01T00:00:00Z` | Bao gồm đầu tháng 11, loại đúng mốc đầu tháng 12 UTC. |
| FIL-08 | Timestamp có `+07:00` đã percent-encode | Parse cùng instant mong đợi, không bị chuyển `+` thành khoảng trắng. |
| FIL-09 | `totalAmount[gte]=abc` | `INVALID_FILTER_VALUE`, không trả tập mặc định. |
| FIL-10 | `status[gt]=paid` | `UNSUPPORTED_FILTER_OPERATOR`. |
| FIL-11 | `sttaus[eq]=paid` (typo) | `UNKNOWN_FILTER_FIELD`, không bỏ qua. |
| FIL-12 | `isGift[eq]=false` | So boolean false thực, không truthy theo chuỗi. |
| FIL-13 | `isGift[eq]=yes` | Validation thất bại. |
| FIL-14 | `archivedAt[isNull]=true` | Phân biệt đúng null với timestamp; xử lý missing theo policy. |
| FIL-15 | `archivedAt[eq]=null` không được hỗ trợ | Lỗi, không tự ép chuỗi `null`. |
| FIL-16 | Gửi cùng `filter[status][eq]` hai lần | `DUPLICATE_FILTER_KEY`, không chọn ngầm giá trị đầu/cuối. |
| FIL-17 | `status=paid` nhưng không có đơn trong khoảng tiền yêu cầu | `200` với `data=[]`, không trả `404`. |
| FIL-18 | String `contains` có dấu tiếng Việt và Unicode | So theo quy tắc chuẩn hóa/case đã công bố. |
| FIL-19 | `items.any(sku=SKU-A AND quantity>=5)` trên hai item khớp rời nhau | Không trả đơn nếu không có một item khớp cả hai. |
| FIL-20 | Filter tree có `and/or/not` | Tôn trọng đúng cây và precedence. |
| FIL-21 | Filter tree vượt độ sâu/số node | `FILTER_TOO_COMPLEX`; không chạy truy vấn không giới hạn. |
| FIL-22 | Caller tenant A cố filter tenant B | Không trả bản ghi tenant B, kể cả với OR/NOT. |
| FIL-23 | Giá trị filter chứa chuỗi giống SQL injection | Được xử lý như giá trị, không thay đổi cú pháp truy vấn. |
| FIL-24 | Sort `createdAt` có nhiều bản ghi cùng thời điểm | Tie-breaker tạo thứ tự xác định. |
| FIL-25 | Cursor cũ nhưng filter/sort mới | Lỗi `CURSOR_FILTER_MISMATCH` hoặc policy tương đương. |
| FIL-26 | Trang 1 và 2 trên collection thay đổi liên tục | Hành vi live/snapshot khớp cam kết; không giả định tuyệt đối nhất quán. |
| FIL-27 | API tính `totalCount` bằng ước lượng | Trường count được gắn nhãn approximate, không giả dạng exact. |
| FIL-28 | Filter trùng hoặc sai cú pháp qua gateway khác nhau | Gateway và service phân tích nhất quán, không mở rộng kết quả ngoài ý định. |

### 14.1. Kiểm thử Given–When–Then

```text
AC-FILTER-01: AND giữa các field và OR của in
Given tập dữ liệu ord_101, ord_102, ord_103, ord_104, ord_105
When  client GET /v1/orders với:
      status[in]=paid,fulfilled
      createdAt[gte]=2026-11-01T00:00:00Z
      createdAt[lt]=2026-12-01T00:00:00Z
      totalAmount[gte]=500000
      warehouseId[in]=WH-HCM,WH-HN
Then  tập ID kết quả là {ord_101, ord_102}
And   không có đơn ngoài phạm vi quyền

AC-FILTER-02: Không bỏ qua field sai
Given API chỉ hỗ trợ field status
When  client GET với filter[sttaus][eq]=paid
Then  nhận 4xx cùng code UNKNOWN_FILTER_FIELD
And   API không âm thầm truy vấn tất cả đơn

AC-FILTER-03: Cursor gắn với query
Given trang đầu được lấy với status[eq]=paid và sort=-createdAt,-id
When  client dùng cursor ấy nhưng đổi status[eq]=cancelled
Then  nhận lỗi cursor/filter mismatch theo contract
And   server không trả dữ liệu theo một tập phân trang mơ hồ
```

Test này phải sử dụng dữ liệu chuẩn bị được, quyền xác định, các mốc thời gian cố định và kiểm tra **tập ID thực tế**, không chỉ xác nhận HTTP `200` hoặc kích thước danh sách.

## 15. Tình huống thực hành có hướng giải

### Tình huống A — “Từ ngày 1 đến hết ngày 30”

Frontend gửi `createdAt[lte]=2026-11-30T23:59:59Z` để lọc cả tháng 11.

**Hướng giải:** Có thể bỏ sót bản ghi ở `23:59:59.500Z`. Với instant, ưu tiên khoảng nửa mở `gte=2026-11-01T00:00:00Z` và `lt=2026-12-01T00:00:00Z`, điều chỉnh theo múi giờ nghiệp vụ nếu cần.

### Tình huống B — Hai lần `status=paid` và `status=cancelled`

Gateway dùng parser chọn giá trị đầu tiên, service dùng parser chọn giá trị cuối.

**Hướng giải:** Không dựa vào hành vi parser ngầm. Công bố duplicate key là lỗi; nếu cần nhiều trạng thái dùng `status[in]=paid,cancelled` theo grammar đã thống nhất.

### Tình huống C — Filter sai bị bỏ qua

Ứng dụng gửi `filter[customerld][eq]=cust_872` (chữ `l` thường thay chữ `I` hoa) và server trả toàn bộ đơn.

**Hướng giải:** Đây là lỗi thiết kế nghiêm trọng. Trả `UNKNOWN_FILTER_FIELD`, không mặc định lọc rộng. Đồng thời mọi truy vấn vẫn phải kiểm tra quyền để không lộ đơn khác.

### Tình huống D — Dấu phẩy nằm trong tên

Khách hàng có tên hiển thị `"Nguyễn, Minh"`, client gửi `displayName[in]=Nguyễn, Minh`.

**Hướng giải:** Không thể dùng CSV đơn giản để biểu diễn một chuỗi có dấu phẩy nếu không có quy tắc escape rõ. Profile GET của bài chỉ cho CSV với miền giá trị không chứa phẩy; dùng filter tree JSON, hoặc một cơ chế mảng có schema riêng cho tên.

### Tình huống E — OR phá vỡ scope tenant

Backend biên dịch `tenant=A AND status=paid OR status=fulfilled`.

**Hướng giải:** Phải nhóm `tenant=A AND (status=paid OR status=fulfilled)`. Authorization là điều kiện bất biến áp dụng cho toàn bộ cây, không là một filter mà client có thể xóa hoặc phủ định.

### Tình huống F — Lọc số tiền như chuỗi

Database chứa `"900"` và `"1200"` dưới dạng chuỗi; API so lexicographic với `>= 1000`.

**Hướng giải:** So sánh theo **numeric decimal** với đơn vị được công bố; lọc chuỗi sẽ cho kết quả sai. Kiểm tra quy tắc parse/scale và index phù hợp.

### Tình huống G — Hai điều kiện trên mảng dòng hàng

Đơn có dòng `SKU-A, quantity=1` và `SKU-B, quantity=10`; filter đòi `SKU-A` có quantity ít nhất 5 nhưng API trả đơn.

**Hướng giải:** Đã áp hai phép tồn tại độc lập. Phải cho phép `any(items, sku=SKU-A AND quantity>=5)` trên **cùng phần tử** hoặc giới hạn API không hỗ trợ kiểu query này.

### Tình huống H — Trang tiếp theo dùng filter mới

Client lấy cursor cho đơn `paid` nhưng bấm sang bộ lọc `cancelled` và vẫn dùng token cũ.

**Hướng giải:** Cursor thuộc bộ filter/sort/scope ban đầu. Client phải bắt đầu lại từ trang đầu; server kiểm tra và trả lỗi nếu token không tương thích thay vì trả trang sai.

### Tình huống I — Trường hiển thị được nhưng không được lọc

API response có `customerEmail`; consumer thử `filter[customerEmail][contains]=@example.com` để dò tài khoản.

**Hướng giải:** Có thể từ chối dù response có field ấy. Danh mục filter là **allowlist riêng** được xét theo quyền, nguy cơ suy luận và chi phí; không mở toàn bộ field của representation.

## 16. Checklist thiết kế bộ lọc trước khi công bố API

1. **Ngữ nghĩa resource:** collection nào được lọc, scope mặc định và quyền dữ liệu được áp ở đâu?
2. **Cú pháp:** tên tham số, encoding, lặp key, danh sách `in` và trường hợp rỗng có được quy định chính xác?
3. **Field allowlist:** mỗi field có tên, kiểu, đơn vị, giá trị hợp lệ và khả năng lọc riêng?
4. **Toán tử:** `eq/ne/gt/gte/lt/lte/in/contains/isNull` có ý nghĩa và tính bao gồm cận rõ?
5. **Kiểu dữ liệu:** boolean, decimal, enum, timestamp, timezone và Unicode có parse/so sánh nhất quán?
6. **Null/missing:** field absent, null và chuỗi rỗng có được phân biệt và kiểm thử?
7. **Tổ hợp logic:** AND/OR/NOT, precedence, `in`, cùng field nhiều cận và nested array có mô tả rõ?
8. **Lỗi:** unknown field, unknown operator, duplicate key, sai kiểu và filter quá phức tạp có bị từ chối thay vì bỏ qua?
9. **Sắp xếp/phân trang:** có thứ tự ổn định, tie-breaker, cursor gắn filter/sort và quy tắc consistency?
10. **Bảo mật:** tenant scope, quyền theo field, SQL injection, privacy và log URL đã được xử lý?
11. **Hiệu năng:** page size, index, query budget, timeout, rate limit và chính sách count đã công bố?
12. **Tương thích:** thêm field/operator, đổi case/collation, timezone hoặc default sort có được quản lý qua contract test/versioning?
13. **Ví dụ:** có request được encode đúng, response thực tế, lỗi Problem Details và data set kiểm chứng?
14. **Kiểm thử:** có boundary tests, boolean composition, null, array, duplicate key, concurrency và gateway parsing nhất quán?

## Ghi nhớ

**Bộ lọc không chỉ là vài query parameter; nó là một ngôn ngữ truy vấn có hợp đồng.** Hãy công bố **field nào được phép lọc, toán tử nào hợp lệ, kiểu và đơn vị của từng giá trị, cách kết hợp AND/OR/NOT, quy tắc null và giới hạn chi phí**. Filter sai phải bị từ chối với lỗi rõ ràng thay vì âm thầm bỏ qua để trả tập dữ liệu rộng hơn.

Khi kết hợp với phân trang, filter còn phải gắn với **sort ổn định, cursor, phạm vi quyền và mức nhất quán của dữ liệu**. Một contract đủ chính xác giúp các client khác ngôn ngữ lập trình, gateway khác parser và backend khác công nghệ vẫn chọn **cùng tập tài nguyên đúng mục đích**, đồng thời kiểm soát bảo mật, hiệu năng và khả năng nâng cấp lâu dài.
