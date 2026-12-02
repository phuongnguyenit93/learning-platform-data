# Quy ước cho query parameter lặp, danh sách và giá trị boolean

## 1. Vì sao query parameter đơn giản vẫn dễ gây lỗi tích hợp?

Một ứng dụng bán hàng muốn tìm sản phẩm theo hai trạng thái và chỉ lấy mặt hàng còn tồn kho:

~~~http
GET /v1/products?status=ACTIVE&status=BACKORDER&inStock=false HTTP/1.1
Host: api.example.com
Accept: application/json
Authorization: Bearer <access-token>
~~~

Có ít nhất bốn cách hiểu sai có thể xảy ra:

- Một thư viện client giữ **hai giá trị** `status`, nhưng framework server chỉ đọc **giá trị đầu tiên**.
- Gateway chuyển query thành map, vô tình chỉ giữ **giá trị cuối cùng**.
- Server thấy chuỗi `"false"` và coi nó là **true** vì chuỗi không rỗng.
- Một dịch vụ khác cho rằng `status=ACTIVE,BACKORDER` tương đương với hai `status` lặp, nhưng phía nhận không hỗ trợ dấu phẩy làm dấu phân cách.

Kết quả có thể là bỏ sót bản ghi, trả dữ liệu ngoài phạm vi dự kiến, làm sai bộ nhớ đệm hoặc gây bất đồng giữa các thành phần kiểm tra quyền.

Trong **INTEGRATION_API_FUNDAMENTALS**, chúng ta thiết kế API như **hợp đồng giao tiếp giữa các hệ thống**. Query string tuy là phần nhỏ của URI nhưng vẫn phải thống nhất **cú pháp, kiểu dữ liệu, giá trị mặc định, cách xử lý lỗi, bảo mật, hiệu năng và khả năng tương thích**. Bài này thuộc chương **“Tiếp nhận đầu vào, kiểm tra hợp lệ và cập nhật”**, tập trung vào ba vấn đề dễ bị bỏ qua: **tham số trùng tên, danh sách nhiều giá trị và boolean**.

Sau bài học, bạn có thể:

1. Phân biệt quy tắc của URI với quy ước riêng của API khi giải thích query parameter.
2. Thiết kế cách truyền danh sách bằng **lặp tên** hoặc **dấu phân cách** và mô tả bằng OpenAPI.
3. Xác định rõ giá trị **true/false**, trường **vắng mặt**, trường **rỗng** và những trạng thái khác biệt về nghiệp vụ.
4. Chống sự không nhất quán giữa client, gateway, framework, cache và tầng phân quyền.
5. Xây ma trận kiểm thử và cách xử lý lỗi nhất quán cho API tích hợp.

## 2. URI có query string, nhưng HTTP không định nghĩa mọi quy ước query parameter

Cấu trúc URI theo RFC 3986 cho phép một **query component** sau dấu `?`. Ví dụ:

~~~text
https://api.example.com/v1/products?status=ACTIVE&inStock=true
                                |                 |
                                |                 +-- query component
                                +-- path
~~~

Thực tế nhiều API diễn giải query theo cặp **tên–giá trị**, dùng `&` ngăn các cặp và `=` ngăn tên với giá trị:

~~~text
?name=value&name2=value2
~~~

Nhưng **RFC 3986 không bắt buộc mọi ứng dụng phải dùng cách này**. Đó là một quy ước phổ biến, trong đó cơ chế `application/x-www-form-urlencoded` cũng ảnh hưởng lớn đến cách framework parse dữ liệu.

Do đó, khi nhận:

~~~text
?tag=red&tag=blue
~~~

HTTP/URI **không tự định nghĩa** rằng đây là mảng `["red","blue"]`, rằng chỉ lấy `red` hay rằng chỉ lấy `blue`. Đây là **quy tắc giải thích thuộc hợp đồng API**.

### 2.1. Những câu hỏi cần được trả lời trong hợp đồng

Với từng query parameter, phải chốt:

| Câu hỏi | Ví dụ |
| --- | --- |
| Tên tham số có phân biệt chữ hoa/chữ thường không? | `inStock` có khác `instock` không? |
| Là scalar hay array? | `limit=20` so với `status=ACTIVE&status=PENDING` |
| Có thể lặp tên không? | `?status=A&status=B` |
| Nếu lặp scalar thì xử lý ra sao? | Từ chối hay dùng quy tắc có chủ ý? |
| Dấu phân cách danh sách là gì? | Dùng lặp khóa hay dấu phẩy? |
| Giá trị trống có nghĩa gì? | `?tag=` có phải phần tử rỗng? |
| Khi không xuất hiện thì sao? | Không lọc, dùng mặc định hay lỗi? |
| Boolean nhận những chuỗi nào? | Chỉ `true`/`false` hay thêm `1`/`0`? |
| Thứ tự, giá trị trùng có ý nghĩa không? | `sort=name&sort=-price` |
| Lỗi không hợp lệ trả gì? | 400, 422 và mã lỗi ứng dụng |
| Có giới hạn kích thước/số giá trị không? | Tối đa 20 status, tối đa 100 ID |

Chỉ viết “query params: `status`, `inStock`” là chưa đủ để client đa ngôn ngữ hoạt động nhất quán.

## 3. Một tham số xuất hiện nhiều lần: scalar và multivalue phải khác nhau

Xét ba request:

~~~http
GET /v1/products?limit=20 HTTP/1.1
GET /v1/products?limit=20&limit=50 HTTP/1.1
GET /v1/products?status=ACTIVE&status=PENDING HTTP/1.1
~~~

`limit` thường là **một số nguyên scalar**, còn `status` có thể được công bố là **array của enum**.

### 3.1. Scalar bị lặp: nên từ chối mơ hồ

Nếu API định nghĩa `limit` là scalar, câu hỏi là `limit=20&limit=50` nên dùng 20 hay 50. Các thư viện có thể khác nhau:

- Parser A lấy **giá trị đầu tiên**.
- Parser B lấy **giá trị cuối**.
- Parser C trả **mảng hai giá trị**.
- Parser D nối chúng thành chuỗi.
- Gateway có thể bỏ hoặc tái sắp xếp cặp.

Nếu không có lý do đặc biệt, lựa chọn an toàn là **phát hiện và từ chối scalar bị lặp** bằng lỗi hợp đồng rõ ràng. Không nên tự động chọn first/last theo hành vi mặc định của framework.

Ví dụ lỗi minh họa:

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/duplicate-query-parameter",
  "title": "Tham số query không hợp lệ",
  "status": 400,
  "code": "DUPLICATE_QUERY_PARAMETER",
  "parameter": "limit",
  "detail": "limit chỉ được xuất hiện một lần."
}
~~~

`code` và `parameter` là trường mở rộng **do API này tự định nghĩa**, không phải trường bắt buộc của mọi Problem Details.

### 3.2. Array được phép lặp: giữ tất cả giá trị

Nếu `status` được công bố là một array:

~~~text
?status=ACTIVE&status=PENDING
~~~

thì phía server có thể parse thành:

~~~json
{
  "status": ["ACTIVE", "PENDING"]
}
~~~

**Điều kiện:** tên tham số phải được công bố là đa giá trị. Không coi mọi tham số bị lặp là array chỉ vì parser trả được danh sách.

Cũng phải quy định trường hợp:

~~~text
?status=ACTIVE&status=ACTIVE
~~~

Các lựa chọn gồm:

- **Giữ hai phần tử** nếu số lần và thứ tự là một phần ý nghĩa.
- **Loại trùng** nếu đây là bộ lọc tập hợp, hai giá trị lặp không bổ sung ý nghĩa.
- **Từ chối giá trị trùng** để phát hiện lỗi client.

Không có lựa chọn phổ quát đúng cho mọi field. Ví dụ `status` dùng như tập hợp có thể loại trùng, nhưng `sort=priority&sort=-createdAt` cần **giữ thứ tự** vì mức ưu tiên sắp xếp có ý nghĩa.

### 3.3. Lặp tên không phải lặp giá trị trong một chuỗi

Hai request sau không tự động tương đương:

~~~text
?status=ACTIVE&status=PENDING
?status=ACTIVE,PENDING
~~~

Chúng chỉ tương đương nếu hợp đồng định nghĩa cả hai kiểu serialization và parser thực thi tương ứng. **Khuyến nghị:** chọn **một biểu diễn chính thức** cho từng tham số và không cho phép trộn lẫn tùy tiện.

## 4. Danh sách trong query: lặp tên hay phân tách bằng ký tự?

Các cách biểu diễn thường gặp:

~~~text
# Lặp cùng một tên parameter
?ids=101&ids=102&ids=103

# Nối bằng dấu phẩy
?ids=101,102,103

# Dấu cách được percent-encode
?ids=101%20102%20103

# Dấu gạch đứng
?ids=101%7C102%7C103
~~~

Đây là bốn phương án **serialization** khác nhau. Không có quy tắc HTTP nói server phải hiểu tất cả cùng lúc.

| Phương án | Điểm mạnh | Rủi ro |
| --- | --- | --- |
| **Repeated keys** | Ít va chạm khi phần tử chứa dấu phẩy; nhiều thư viện hỗ trợ multimap | Framework chỉ giữ một giá trị; cần quy định duplicate |
| **Comma-separated** | URI ngắn, dễ đọc với ID/enum đơn giản | Giá trị thật có dấu phẩy; cần quy tắc escaping nhất quán |
| **Space-delimited** | Có thể phù hợp một schema định nghĩa riêng | Giá trị có dấu cách và cách percent-decode dễ gây mơ hồ |
| **Pipe-delimited** | Dễ nhận ra delimiter trong mắt người đọc | Phải percent-encode `|` trong URI; vẫn cần escape giá trị |

**Đối với ID và enum lọc trong API tích hợp**, repeated keys thường là mặc định thực dụng khi client/framework hỗ trợ đầy đủ. Nhưng chọn comma-separated cũng hợp lệ nếu hợp đồng công bố rõ, phần tử phù hợp và parser đã được kiểm thử.

### 4.1. Giá trị có ký tự phân tách

Giả sử API lọc theo tên nhãn, một nhãn hợp lệ là `New York, NY`. Với comma-separated:

~~~text
?labels=New%20York%2C%20NY,Boston
~~~

Trong đó dấu phẩy **trong giá trị đầu tiên** được mã hóa thành `%2C`, còn dấu phẩy ngăn hai phần tử là delimiter. Để phân biệt đúng, parser phải xử lý cú pháp ở đúng tầng, tránh percent-decode cả chuỗi thành `New York, NY,Boston` rồi split mù bằng dấu phẩy.

Nếu framework đã decode trước và làm mất thông tin về dấu phẩy được escape, cần thư viện parse có khả năng giữ ngữ nghĩa, hoặc **chọn repeated keys**:

~~~text
?labels=New%20York%2C%20NY&labels=Boston
~~~

Khi đó, sau khi tách đúng từng cặp và decode giá trị, hai phần tử là `New York, NY` và `Boston`, ít mơ hồ hơn.

### 4.2. Mảng rỗng có biểu diễn như thế nào?

Với repeated keys, **không gửi tham số** thường biểu diễn không có giá trị:

~~~text
GET /v1/products
~~~

Nhưng “không gửi tham số” không nhất thiết đồng nghĩa “gửi một mảng rỗng”. API có thể muốn phân biệt:

- **Không có `status`** → không áp dụng bộ lọc trạng thái.
- **Mảng rỗng** → yêu cầu lọc với tập rỗng, kết quả có thể là không bản ghi.
- **`?status=`** → một tham số có giá trị chuỗi rỗng, thường không phải enum hợp lệ.

Nếu nghiệp vụ thực sự cần phân biệt mảng rỗng và không truyền bộ lọc, query representation thông thường có thể chưa đủ. Cần một quy ước riêng được công bố hoặc cân nhắc body JSON ở endpoint tìm kiếm phù hợp; **không tự suy ra `status=` là mảng rỗng**.

### 4.3. Giá trị trùng và thứ tự mảng

- Với lọc theo tập hợp: `?category=A&category=B` có thể có ý nghĩa “A hoặc B”, và thứ tự không quan trọng.
- Với ưu tiên sắp xếp: `?sort=priority&sort=-createdAt` có ý nghĩa thứ tự ưu tiên; đảo vị trí có thể cho kết quả khác.
- Với chuỗi thao tác, tham số query đa giá trị thường không phải cách biểu diễn phù hợp nếu thứ tự và kiểu từng bước phức tạp; có thể cần body có schema.

Trong hợp đồng, nên tách **serialization array** khỏi **ngữ nghĩa phần tử**: trật tự, số lượng tối đa, unique, lọc OR/AND và trường hợp giá trị không hợp lệ.

## 5. OpenAPI 3.1 mô tả mảng query như thế nào?

OpenAPI có các thuộc tính `style` và `explode` cho query parameters. Với `in: query`, `style: form` là lựa chọn phổ biến.

### 5.1. form + explode: true — lặp tên

~~~yaml
parameters:
  - name: status
    in: query
    required: false
    style: form
    explode: true
    schema:
      type: array
      items:
        type: string
        enum: [ACTIVE, PENDING, BACKORDER]
      maxItems: 10
      uniqueItems: true
~~~

Request tương ứng:

~~~text
?status=ACTIVE&status=PENDING
~~~

Ở đây, OpenAPI có thể mô tả rằng `status` là **một array**, được serialize thành **nhiều cặp cùng tên**. `uniqueItems: true` nêu yêu cầu không trùng phần tử, nhưng server vẫn phải thực sự validate, không giả định chỉ khai báo là framework tự kiểm soát.

### 5.2. form + explode: false — dấu phẩy

~~~yaml
parameters:
  - name: status
    in: query
    required: false
    style: form
    explode: false
    schema:
      type: array
      items:
        type: string
        enum: [ACTIVE, PENDING, BACKORDER]
~~~

Request tương ứng:

~~~text
?status=ACTIVE,PENDING
~~~

**Chỉ cần khác `explode` là cách biểu diễn mảng đã khác.** Client được sinh từ OpenAPI và server phải cùng hiểu. Không đổi `explode: true` thành `false` mà coi đó chỉ là thay đổi tài liệu: nhiều client có thể gửi URL khác và parser không còn hiểu đúng.

### 5.3. Các kiểu serialization khác

OpenAPI còn có những kiểu như `spaceDelimited`, `pipeDelimited` cho mảng query trong những cấu hình thích hợp, và `deepObject` cho object phẳng theo tên thuộc tính. Ví dụ tham số object:

~~~text
?filter[status]=ACTIVE&filter[region]=SOUTH
~~~

Có thể mô tả theo `style: deepObject`, `explode: true` và schema object phù hợp. Tuy nhiên, **hành vi với object lồng sâu hoặc array lồng trong deepObject không được chuẩn hóa đầy đủ theo cách mọi parser đều hiểu như nhau**. Không giả định cú pháp `filter[a][b]` tương thích giữa mọi framework.

Một API chỉ cần nhiều bộ lọc scalar có thể chọn `status`, `region`, `inStock` riêng thay vì thêm một grammar query object phức tạp không cần thiết.

### 5.4. OpenAPI không thay thế quy tắc nghiệp vụ

OpenAPI có thể xác định **cách truyền** và **kiểu dữ liệu**, nhưng vẫn cần mô tả:

- Nhiều `status` được kết hợp bằng **OR** hay **AND**.
- Nếu danh sách chứa cả `ACTIVE` và `DISABLED`, có hợp lệ không?
- Nếu không có `status`, dùng mặc định hay không lọc?
- Có chấp nhận giá trị không nằm trong enum không?
- Các tham số lạ bị từ chối hay bỏ qua?
- Có giới hạn tổng độ dài URI và số cặp query không?
- Những tham số scalar bị lặp được xử lý ra sao?
- Kết quả có phân trang/giới hạn mặc định nào?

Đừng dùng một OpenAPI schema đúng cú pháp như bằng chứng rằng hai bên đã thống nhất mọi ngữ nghĩa lọc.

## 6. Boolean query parameter: giá trị là chuỗi trước khi được parse

Xét:

~~~text
?inStock=true
?inStock=false
~~~

Ở tầng URI, `true` và `false` là **chuỗi ký tự**. Để trở thành boolean, server phải parse chúng theo quy tắc được công bố.

**Quy ước khuyến nghị cho API mới:**

- Chấp nhận **`true`** → boolean true.
- Chấp nhận **`false`** → boolean false.
- Mỗi tham số boolean scalar xuất hiện **tối đa một lần**.
- Giá trị khác như `1`, `0`, `yes`, `no`, `on`, `off`, `TRUE` chỉ được chấp nhận nếu hợp đồng **chủ động cho phép**.
- Nếu không được phép, trả lỗi validation thay vì đoán ý người gọi.

Bảng minh họa cho chính sách chỉ chấp nhận chữ thường:

| Query | Kết quả parse | Ghi chú |
| --- | --- | --- |
| `?inStock=true` | `true` | Hợp lệ |
| `?inStock=false` | `false` | Hợp lệ |
| Không có `inStock` | *absent* | Áp dụng chính sách vắng mặt |
| `?inStock=` | Lỗi | Chuỗi rỗng, không phải false |
| `?inStock` | Lỗi theo quy ước này | Giá trị vắng sau tên, không phải true |
| `?inStock=1` | Lỗi | Không tự coi 1 là true |
| `?inStock=0` | Lỗi | Không tự coi 0 là false |
| `?inStock=TRUE` | Lỗi | Không hỗ trợ chữ hoa nếu chưa công bố |
| `?inStock=yes` | Lỗi | Không hỗ trợ alias |
| `?inStock=false&inStock=true` | Lỗi | Scalar boolean bị lặp |

Một API khác có thể chấp nhận `TRUE` không phân biệt hoa/thường; **điều quan trọng là một quy tắc duy nhất được công bố và áp dụng ở mọi thành phần**.

### 6.1. Bẫy boolean trong JavaScript và nhiều ngôn ngữ khác

Ví dụ JavaScript:

~~~javascript
Boolean("false") === true
~~~

Vì `"false"` là một **chuỗi không rỗng**, biểu thức trên trả true. Do đó cách parse sau là sai:

~~~javascript
const inStock = Boolean(query.inStock); // Sai: "false" thành true
~~~

Nên parse tường minh theo hợp đồng:

~~~javascript
function parseBooleanScalar(values) {
  if (values === undefined) return undefined; // absent
  if (!Array.isArray(values) || values.length !== 1) {
    throw new Error("BOOLEAN_MUST_APPEAR_ONCE");
  }
  if (values[0] === "true") return true;
  if (values[0] === "false") return false;
  throw new Error("INVALID_BOOLEAN");
}
~~~

Ví dụ giả định `values` là **mảng giá trị đã được parser query bảo toàn đầy đủ**. Nếu framework chỉ giữ giá trị đầu/cuối, cần sửa bước đọc query từ trước, không thể khắc phục sau khi đã mất thông tin.

### 6.2. Boolean là giá trị, không phải công tắc “có tên thì bật”

Một số giao diện dùng quy tắc presence flag như `?debug` nghĩa là bật. Quy ước đó có thể phù hợp cho một ứng dụng cụ thể nhưng **khác với tham số boolean scalar có giá trị rõ ràng**.

Nếu API đã chọn `?includeArchived=true`, không nên đồng thời coi `?includeArchived`, `?includeArchived=` và `?includeArchived=1` là true mà không tài liệu hóa. Mỗi alias làm tăng nhánh parse, kiểm thử, tương thích và nguy cơ không nhất quán qua gateway.

## 7. Không gửi, gửi rỗng, gửi false và gửi null có thể khác nhau

Đây là khác biệt có ảnh hưởng nghiệp vụ, không chỉ kỹ thuật:

~~~text
GET /v1/products
GET /v1/products?inStock=false
GET /v1/products?inStock=true
GET /v1/products?inStock=
GET /v1/products?inStock
~~~

Một hợp đồng có thể quy định:

| Tình huống | Ngữ nghĩa ví dụ |
| --- | --- |
| **Không có `inStock`** | Không lọc theo tồn kho: có thể trả cả còn/hết |
| **`inStock=true`** | Chỉ trả sản phẩm đang có hàng |
| **`inStock=false`** | Chỉ trả sản phẩm không có hàng |
| **`inStock=`** | Lỗi vì giá trị rỗng |
| **`inStock` không có `=`** | Lỗi theo hợp đồng này |

Một hợp đồng khác có thể quy định **vắng mặt đồng nghĩa mặc định true** nếu muốn chỉ hiển thị hàng còn tồn. Cả hai mô hình đều có thể hợp lý, nhưng không được thay đổi mặc định âm thầm vì ảnh hưởng trực tiếp số bản ghi client nhận.

### 7.1. Null không tự tồn tại như một kiểu trong query string

Trong JSON, `null` là giá trị có kiểu:

~~~json
{
  "inStock": null
}
~~~

Trong query, `?inStock=null` chỉ là **chuỗi `"null"`**; `?inStock=` chỉ là chuỗi rỗng theo mô hình tham số thông thường. HTTP không định nghĩa một dạng query duy nhất tương ứng JSON null.

Nếu API cần tri-state `true`, `false`, `null` phải **định nghĩa một grammar riêng** hoặc chuyển mô hình lọc sang request body JSON có schema phù hợp. Trong nhiều trường hợp, đơn giản hơn là để **absent** nghĩa “không lọc”, rồi chỉ chấp nhận true/false.

### 7.2. Boolean default phải thể hiện trong hợp đồng

Ví dụ trường `includeDeleted` có mặc định **false** vì lý do an toàn:

~~~text
GET /v1/orders                  -> includeDeleted=false mặc định
GET /v1/orders?includeDeleted=true  -> yêu cầu bao gồm dữ liệu đã xóa mềm
~~~

Tuy nhiên, `includeDeleted=true` **không tạo quyền truy cập**. Server vẫn phải kiểm tra người gọi có quyền xem dữ liệu đã xóa mềm hay không.

Không nên gộp ba khái niệm thành một: **default value**, **quyền dữ liệu**, và **filter syntax**. Một người gọi thiếu quyền không được vượt bảo vệ chỉ bằng cách đặt true trong query.

## 8. Cú pháp percent-encoding và dấu phân tách

Các ký tự `?`, `&`, `=`, `,`, `+`, dấu cách và ký tự Unicode có ý nghĩa khác nhau tùy vị trí trong URI và quy ước encoding.

### 8.1. Giá trị chứa ampersand hoặc dấu bằng

Nếu cần lọc theo một giá trị `R&D=A`, giá trị này **không được nối nguyên xi**:

~~~text
# Dễ bị parse sai thành nhiều cặp
?name=R&D=A
~~~

Phải encode đúng thành phần giá trị:

~~~text
?name=R%26D%3DA
~~~

Server theo quy ước các cặp `name=value` sẽ nhận một giá trị `R&D=A`, miễn bước parse tách cặp **trước khi giải mã percent-encoding ở giá trị**.

Để tránh lỗi, client nên dùng **URI builder/query encoder chuẩn** thay vì tự ghép chuỗi. Bên nhận cần **decode đúng một lần** và thống nhất cùng grammar với gateway.

### 8.2. Dấu cộng và dấu cách

Trong biểu diễn `application/x-www-form-urlencoded`, dấu **`+`** được dùng để biểu diễn dấu cách. Nhưng trong cú pháp URI tổng quát, dấu `+` không tự đồng nghĩa với dấu cách ở mọi nơi.

Ví dụ khi muốn tìm chính chuỗi `C++`, giá trị nên được encode rõ ràng:

~~~text
?q=C%2B%2B
~~~

Nếu tự nối `?q=C++`, một parser theo form encoding có thể hiểu thành `C  ` và làm sai bộ lọc. Với dấu cách, quy ước thông dụng là `%20` hoặc `+` trong ngữ cảnh form; API nên dùng thư viện thống nhất và kiểm thử cách tương tác client–server.

### 8.3. Unicode và normalization

Ví dụ `Hà Nội` phải được chuyển đúng thành byte UTF-8 rồi percent-encode các byte cần thiết trong URI. Ngoài ra, hai chuỗi nhìn giống nhau có thể có **dạng chuẩn hóa Unicode khác nhau** (ký tự dựng sẵn so với ký tự cơ sở + dấu kết hợp).

Nếu filter là định danh, slug, mã hoặc chuỗi dùng để so sánh chính xác, cần công bố cách xử lý **normalization, chữ hoa/thường, khoảng trắng**. Không tự thay đổi chuỗi đã ký số hoặc giá trị nhạy cảm trước khi xác minh chữ ký theo đúng hợp đồng.

### 8.4. Không percent-decode toàn bộ query trước khi phân tách

Trình tự khái niệm đáng tin cậy khi xử lý `name=value` theo quy ước phổ biến:

~~~text
Raw query:
?name=R%26D%3DA&tag=C%2B%2B&tag=Go

1. Xác định các cặp ở tầng query syntax:
   name=R%26D%3DA
   tag=C%2B%2B
   tag=Go

2. Tách tên và giá trị của từng cặp.

3. Percent-decode từng thành phần theo quy ước đã chọn:
   name -> "R&D=A"
   tag  -> "C++", "Go"

4. Bảo toàn nhiều giá trị cùng tên; validate theo schema.
~~~

Nếu decode `%26` thành `&` trước khi phân tách, giá trị `R&D=A` có thể bị hiểu nhầm là **hai parameter**. Trong triển khai, hãy ưu tiên một thư viện query parser đúng chuẩn và tránh tự xử lý encode/decode nhiều lần.

## 9. Ngữ nghĩa kết hợp bộ lọc: OR, AND và danh sách rỗng

Biểu diễn mảng đúng chưa đủ để tạo kết quả đúng. Xét:

~~~http
GET /v1/products?status=ACTIVE&status=PENDING&region=NORTH&inStock=true HTTP/1.1
~~~

Một hợp đồng có thể định nghĩa:

- **Nhiều giá trị cùng `status`** → `status IN (ACTIVE, PENDING)`, tức **OR** trong cùng một field.
- **Nhiều field khác nhau** → kết hợp bằng **AND**.
- **`inStock=true`** → chỉ trả những sản phẩm còn tồn.
- **`region=NORTH`** → giới hạn theo vùng được phép truy cập.

Cách hiểu tương đương:

~~~text
(status == ACTIVE OR status == PENDING)
AND region == NORTH
AND inStock == true
AND caller_is_authorized_for_product
~~~

**Điều kiện phân quyền** không phải một query filter tùy ý để client có thể bỏ đi. Nó luôn do server áp dụng theo credential và tài nguyên.

### 9.1. Bộ lọc theo tập hợp khác với điều kiện tất cả phần tử

Với tags:

~~~text
?tag=sale&tag=imported
~~~

hai quy tắc có thể hợp lý:

- **ANY/OR:** sản phẩm có ít nhất một tag trong danh sách.
- **ALL/AND:** sản phẩm phải có cả hai tag.

Không thể suy ra chắc chắn từ dấu `&` trong URL; `&` ở tầng query chỉ phân cách **cặp tham số**, không mang nghĩa logic AND cho bộ lọc nghiệp vụ.

Một API có thể thêm `tagMatch=ANY|ALL` với schema và validation phù hợp, hoặc công bố một quy tắc cố định.

### 9.2. Giá trị lạ, giá trị trùng và filter xung đột

- `status=DELETED` khi enum chỉ cho `ACTIVE`, `PENDING`: trả lỗi validation, không tự bỏ qua nếu hợp đồng nghiêm.
- `status=ACTIVE&status=ACTIVE`: từ chối hoặc loại trùng theo chính sách.
- `minPrice=500&maxPrice=100`: hai scalar hợp lệ nhưng kết hợp **sai ràng buộc nghiệp vụ**.
- `status=ACTIVE&inStock=false`: có thể hợp lệ và cho kết quả rỗng; không phải cứ mâu thuẫn với kỳ vọng người dùng là lỗi request.

Những quy tắc này thuộc **validation sau parse**, không phải quy tắc HTTP tự động.

## 10. Thứ tự xử lý và kiểm tra đầu vào ở server

Một pipeline khái niệm:

~~~text
URI + raw query
    |
    v
Kiểm tra cấu trúc URI, giới hạn kích thước/số cặp
    |
    v
Parser theo grammar công bố: tách cặp, decode đúng tầng
    |
    v
Multimap: tên -> danh sách các chuỗi
    |
    v
Kiểm tra tên hợp lệ và số lần xuất hiện
    |
    v
Deserialize theo OpenAPI: scalar/array/boolean/integer
    |
    v
Validate schema: enum, range, maxItems, uniqueItems...
    |
    v
Validate quan hệ nghiệp vụ: min <= max, phạm vi lọc...
    |
    v
Xác thực và phân quyền + áp dụng filter được phép
    |
    v
Query dữ liệu / trả response và metadata
~~~

**Ghi chú:** authentication có thể diễn ra sớm ở gateway hoặc trước nhiều bước parse để giảm tải và hạn chế rò rỉ; thứ tự chi tiết tùy kiến trúc. Nhưng hệ thống phải đảm bảo **không dữ liệu nào được trả chỉ vì query “hợp lệ” mà bỏ qua authorization**.

### 10.1. Pseudocode parse với chính sách nghiêm

~~~text
rawPairs = parseQueryPreservingDuplicates(request.rawQuery)
          # Bảo toàn (name, value) sau xử lý encoding đúng quy ước
          # Không chuyển sớm thành map chỉ có một giá trị.

assert count(rawPairs) <= MAX_QUERY_PAIRS
assert every parameter name belongs to API schema

params = groupValuesByName(rawPairs)

# limit: scalar integer
assert count(params["limit"]) <= 1
limit = parseIntegerStrict(params["limit"][0]) if present else 20
assert 1 <= limit <= 100

# status: repeated array, form + explode=true
statuses = params["status"] if present else []
assert count(statuses) <= 10
assert each status in {"ACTIVE", "PENDING", "BACKORDER"}
assert no duplicate statuses if uniqueItems=true

# inStock: scalar boolean, explicit false differs from absent
assert count(params["inStock"]) <= 1
if absent("inStock"):
    inStockFilter = NONE
else if params["inStock"][0] == "true":
    inStockFilter = TRUE
else if params["inStock"][0] == "false":
    inStockFilter = FALSE
else:
    reject INVALID_BOOLEAN

# Chỉ sau validation mới áp dụng truy vấn đã kiểm tra quyền.
queryProducts(statuses, inStockFilter, limit, callerPermissions)
~~~

Trong môi trường thật, parser phải an toàn với percent-encoding, Unicode và giới hạn tài nguyên. Không triển khai đoạn pseudocode này như một trình xử lý URI tự viết nếu nền tảng có thư viện đúng chuẩn.

### 10.2. Tránh ép kiểu ngầm

Các ví dụ ép kiểu thiếu an toàn:

- `parseInt("20abc")` trong một số runtime trả 20, dù input không phải số nguyên thuần.
- `Boolean("false")` trả true trong JavaScript.
- `Number("")` có thể thành 0, dù tham số rỗng không được phép.
- Framework đọc `req.query.status` có thể trả string hoặc array tùy số lần xuất hiện.

Nên kiểm tra **toàn bộ chuỗi** khớp cú pháp mong muốn trước khi chuyển kiểu và dùng parser an toàn với tràn số. `limit=00020`, `limit=+20` hay `limit=20.0` cần chính sách rõ nếu hệ thống muốn chấp nhận hoặc từ chối.

## 11. Lỗi query validation: phân biệt cú pháp, kiểu và nghiệp vụ

| Đầu vào | Lỗi phát hiện | Status minh họa | Cách sửa |
| --- | --- | --- | --- |
| `?inStock=maybe` | Boolean không hợp lệ | 400 hoặc 422 theo hợp đồng | Dùng `true` hoặc `false` |
| `?limit=20&limit=50` | Scalar bị lặp | 400 | Chỉ gửi một limit |
| `?limit=abc` | Không parse được integer | 400 hoặc 422 | Gửi số nguyên |
| `?limit=5000` | Vượt giới hạn | 422 hoặc 400 | Giảm limit |
| `?status=UNKNOWN` | Không thuộc enum | 422 hoặc 400 | Dùng giá trị enum hợp lệ |
| `?status=ACTIVE&status=ACTIVE` | Trùng phần tử khi uniqueItems | 422 hoặc 400 | Loại trùng |
| `?minPrice=500&maxPrice=100` | Quan hệ nghiệp vụ sai | 422 | Sửa khoảng |
| `?unknown=x` | Tham số không được khai báo nếu API nghiêm | 400 | Bỏ tham số |
| Query quá dài | Vượt giới hạn URI/server | **414 URI Too Long** khi phù hợp | Giảm danh sách, chuyển chiến lược |
| Quá nhiều request | Hạn mức/tải, không phải lỗi parse | **429 Too Many Requests** | Giảm tốc và theo `Retry-After` nếu có |

HTTP không ép mọi API phải dùng 400 hay 422 cho đúng một kiểu lỗi validation. Quan trọng là **quy tắc nhất quán, được công bố và kiểm thử**.

Ví dụ response dùng RFC 9457 Problem Details:

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/invalid-query",
  "title": "Query parameter không hợp lệ",
  "status": 400,
  "code": "INVALID_QUERY_PARAMETER",
  "invalidParams": [
    {
      "name": "inStock",
      "reason": "Chỉ chấp nhận true hoặc false.",
      "value": "maybe"
    }
  ],
  "requestId": "req-71a"
}
~~~

Trong hệ thống thật, không nên phản hồi lại raw input nhạy cảm. `invalidParams`, `code`, `requestId` là các trường mở rộng do API tự thiết kế. Client nên xử lý **mã lỗi ổn định**, không phân nhánh theo câu văn có thể được dịch.

## 12. Bảo mật: HTTP Parameter Pollution và khác biệt giữa các parser

**HTTP Parameter Pollution (HPP)** là nhóm vấn đề xảy ra khi nhiều thành phần diễn giải tham số query trùng tên **không giống nhau**. Ví dụ:

~~~http
GET /v1/invoices?accountId=acct-a&accountId=acct-b HTTP/1.1
Authorization: Bearer <access-token>
~~~

Một cấu hình không an toàn có thể:

1. Gateway kiểm tra quyền với **accountId đầu tiên** (`acct-a`).
2. Backend chọn **accountId cuối cùng** (`acct-b`).
3. Backend trả dữ liệu theo account B dù gateway chỉ kiểm tra A.

Đây không phải một tính năng của HTTP, mà là **lỗi do bất đồng cách parse và phân quyền**.

### 12.1. Biện pháp phòng vệ thiết yếu

- **Từ chối lặp** cho các scalar, đặc biệt các field nhạy cảm như `accountId`, `tenantId`, `userId`, `limit`, `includeDeleted`.
- Dùng cùng **đặc tả parse/query schema** ở gateway và backend, hoặc đưa dữ liệu đã parse/validate qua ranh giới có kiểu và kiểm tra phù hợp.
- **Phân quyền theo tài nguyên thực** ở nơi thực thi thao tác; không chỉ tin vào kiểm tra sơ bộ ở gateway.
- Không tin `tenantId` hay `accountId` trong query như chứng minh quyền; lấy phạm vi từ credential đáng tin.
- Hạn chế **số lượng parameter**, **số lần lặp**, **độ dài tên/giá trị**, **danh sách quá lớn** và percent-encoding sai.
- Tránh **decode nhiều lần**, đặc biệt với ký tự `%26` và `%3D`, để các lớp không nhìn thấy cấu trúc query khác nhau.
- Dùng truy vấn dữ liệu được parameterize/bind biến, không nối string từ query vào SQL hoặc biểu thức tìm kiếm.
- Không đưa token, mật khẩu hoặc dữ liệu riêng tư vào URL; URL dễ xuất hiện trong logs, browser history, analytics và proxy.

### 12.2. Query filter không được quyết định quyền

Ví dụ:

~~~text
?includeDeleted=true
?tenantId=tenant-b
?ownerId=user-99
~~~

Đây là **đề nghị lọc hoặc chọn phạm vi dữ liệu** theo hợp đồng, không phải quyền. Server phải giới hạn kết quả trong những tài nguyên người gọi được phép xem. Không được coi query gửi lên là chính sách authorization.

### 12.3. Dấu phân cách đặc biệt và parser confusion

Các khác biệt như `;` so với `&`, `+` so với `%20`, chữ hoa/thường trong tên tham số, ký tự mã hóa hai lần, tên dạng `foo[]`, hoặc query object lồng có thể khiến gateway và backend hiểu không đồng nhất. **Không tự chấp nhận mọi biến thể chỉ vì một framework nào đó hỗ trợ**.

## 13. Cache, chữ ký request và URI chuẩn hóa

Hai URI có thể biểu diễn cùng ý định nghiệp vụ nhưng không mặc nhiên là cùng một cache key:

~~~text
/v1/products?status=ACTIVE&status=PENDING
/v1/products?status=PENDING&status=ACTIVE
/v1/products?status=ACTIVE,PENDING
~~~

Nếu `status` được coi là tập hợp không thứ tự, **kết quả nghiệp vụ có thể tương đương**, nhưng các chuỗi URI khác nhau có thể tạo **nhiều cache key** và hành vi CDN khác nhau. Nếu tham số là danh sách có thứ tự, đảo vị trí có thể làm kết quả khác.

### 13.1. Quy tắc canonicalization cần được công bố

Khi API cần URI chuẩn để cache, ký số request hoặc sinh liên kết, có thể cân nhắc:

- Sắp xếp **tên tham số** theo quy tắc cố định.
- Với danh sách **không thứ tự**, chuẩn hóa thứ tự phần tử nếu hợp đồng cho phép.
- Với danh sách **có thứ tự**, bảo toàn thứ tự.
- Mã hóa nhất quán các ký tự Unicode, dấu cách và ký tự reserved.
- Quy định tham số mặc định được **bỏ qua** hay **xuất hiện tường minh** trong dạng chuẩn.
- Quy định cách xử lý trùng tên, trùng giá trị và phần tử rỗng.

**Không tự áp dụng canonicalization ở một tầng mà tầng khác không biết.** Đặc biệt với **chữ ký HMAC hoặc signed URLs**, chuỗi canonical được ký phải được định nghĩa chính xác và đồng nhất giữa bên ký và bên kiểm tra. Decode/sort/re-encode sai có thể làm chữ ký không khớp hoặc làm mất những khác biệt cần bảo vệ.

### 13.2. Cache có thể làm sai quyền nếu dùng thiếu ngữ cảnh

Một response chịu ảnh hưởng credential, tenant, phân quyền, ngôn ngữ hoặc header chọn representation không thể được coi là cùng một bản dùng chung chỉ vì query string giống nhau.

- Dùng `Cache-Control` thích hợp với dữ liệu cá nhân.
- Xét `Vary` khi representation phụ thuộc request headers.
- Không dựa vào việc tham số query “khó đoán” để giữ bí mật.
- Thống nhất cách cache key và cách origin diễn giải repeated parameters.

Nếu gateway/cache hiểu `?role=user&role=admin` khác backend, đó có thể là rủi ro **cache poisoning** hoặc rò rỉ dữ liệu. Cần giới hạn và parse nhất quán ở mọi tầng.

## 14. Độ tin cậy và hiệu năng khi query có danh sách dài

URI là phần của request target, đi qua trình duyệt, proxy, gateway và server; những thành phần này có thể áp dụng giới hạn độ dài khác nhau. Một request:

~~~text
GET /v1/products?ids=101&ids=102&ids=103&...&ids=9999
~~~

có thể vượt giới hạn request line/URI, khiến server trả 414 hoặc bị một proxy từ chối trước khi đến ứng dụng.

### 14.1. Đặt giới hạn cho số phần tử và kích thước

Nên xác định:

| Giới hạn | Ví dụ chính sách |
| --- | --- |
| Số `ids` trong một request | Tối đa 100 |
| Độ dài một ID | Tối đa 64 ký tự |
| Số query key tổng | Tối đa 50 |
| `limit` phân trang | Từ 1 đến 100 |
| Độ dài query component | Có giới hạn cấu hình phù hợp proxy/server |
| Số lần lặp scalar | Tối đa 1 |
| Độ phức tạp filter | Giới hạn để tránh truy vấn tốn tài nguyên |

Các con số chỉ là **ví dụ thiết kế**, không phải giới hạn tiêu chuẩn HTTP. Cần xác định theo nhu cầu nghiệp vụ và hạ tầng thật.

### 14.2. Khi nên chuyển sang request body

Nếu danh sách ID hàng nghìn phần tử hoặc bộ lọc nhiều nhóm AND/OR lồng nhau, có thể thiết kế endpoint tìm kiếm với **POST và JSON body**:

~~~http
POST /v1/products/search HTTP/1.1
Content-Type: application/json
Authorization: Bearer <access-token>

{
  "filters": {
    "ids": ["101", "102", "103"],
    "inStock": false
  },
  "page": {
    "limit": 50
  }
}
~~~

Đây là **một lựa chọn thiết kế API**, không phải một cú pháp GET bắt buộc phải thay đổi. POST có ngữ nghĩa HTTP/cache và retry khác GET, nên hợp đồng cần mô tả rõ: tìm kiếm này **không tự tạo tài nguyên nghiệp vụ**, có thể xử lý nhiều lần, và cache/retry được hỗ trợ thế nào. Không chuyển toàn bộ GET sang POST chỉ để tránh việc phải thiết kế query string.

### 14.3. Pagination và danh sách là hai khái niệm khác

`?status=ACTIVE&status=PENDING` chọn **tập kết quả**, còn `?cursor=abc&limit=20` chọn **một trang** trong tập đó.

Các vấn đề cần mô tả:

- `cursor` có phải token opaque không? Client không nên tự sửa nội dung.
- Khi đổi filter thì cursor cũ còn hợp lệ không?
- `limit` bị lặp phải bị từ chối hay có quy tắc riêng?
- Thứ tự mặc định có ổn định qua các trang không?
- Query dài ảnh hưởng hiệu năng và giới hạn tốc độ như thế nào?

Một URL đã được parse chính xác vẫn có thể tạo truy vấn tốn kém. Server cần giới hạn tải và bảo vệ backend.

## 15. Hợp đồng OpenAPI 3.1 mẫu cho lọc sản phẩm

Ví dụ đầy đủ vừa đủ để thấy cách khai báo serialization:

~~~yaml
openapi: 3.1.0
info:
  title: Product Integration API
  version: 1.0.0
paths:
  /v1/products:
    get:
      summary: Lọc danh sách sản phẩm
      description: >
        Lặp status để chọn nhiều trạng thái. Các status kết hợp OR;
        status và inStock kết hợp AND. Không truyền inStock thì
        không áp dụng bộ lọc tồn kho. Scalar bị lặp bị từ chối.
      parameters:
        - name: status
          in: query
          required: false
          style: form
          explode: true
          schema:
            type: array
            minItems: 1
            maxItems: 10
            uniqueItems: true
            items:
              type: string
              enum: [ACTIVE, PENDING, BACKORDER]
        - name: inStock
          in: query
          required: false
          schema:
            type: boolean
          description: >
            Chỉ true hoặc false viết thường; vắng mặt nghĩa là không lọc.
        - name: limit
          in: query
          required: false
          schema:
            type: integer
            minimum: 1
            maximum: 100
            default: 20
        - name: cursor
          in: query
          required: false
          schema:
            type: string
      responses:
        "200":
          description: Danh sách sản phẩm đã được lọc
        "400":
          description: Query không hợp lệ hoặc scalar bị lặp
        "422":
          description: Bộ lọc không thỏa ràng buộc nghiệp vụ
        "429":
          description: Vượt hạn mức truy vấn
~~~

Đây là **đặc tả rút gọn phục vụ học tập**, chưa có response schema, security scheme và mọi lỗi. Trong OpenAPI, `schema.type: boolean` mô tả kiểu logic; để cưỡng chế **chỉ nhận chuỗi chữ thường `true`/`false` trên wire** và **từ chối scalar lặp**, server còn cần parser/validation tương ứng, nhất là khi framework có quy ước coercion rộng hơn.

Một request hợp lệ theo quy ước này:

~~~http
GET /v1/products?status=ACTIVE&status=BACKORDER&inStock=false&limit=20 HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
Accept: application/json
~~~

Response minh họa:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "items": [
    {
      "id": "p-105",
      "status": "ACTIVE",
      "inStock": false
    }
  ],
  "nextCursor": null
}
~~~

Client không nên suy ra rằng `inStock=false` đồng nghĩa “đã ngừng kinh doanh”: tồn kho và trạng thái bán là hai thuộc tính nghiệp vụ khác nhau.

## 16. Tình huống tích hợp: cùng một URL nhưng hai hệ thống hiểu khác

Giả sử hệ thống A là client của API danh mục B. A yêu cầu hai trạng thái sản phẩm và bộ lọc “không còn tồn kho”:

~~~text
/v1/products?status=ACTIVE&status=BACKORDER&inStock=false
~~~

### 16.1. Các sự cố có thể xảy ra

**Sự cố A — mất giá trị lặp:** một lớp reverse proxy parse query thành map đơn trị, làm `status=ACTIVE` biến mất và chỉ còn `BACKORDER`.

**Sự cố B — boolean bị ép sai:** backend viết `Boolean(query.inStock)`, khiến `"false"` thành true. API trả sản phẩm còn hàng thay vì hết hàng.

**Sự cố C — client đổi serializer:** phiên bản thư viện mới bắt đầu gửi `status=ACTIVE,BACKORDER` thay vì repeated keys; backend coi cả chuỗi là enum không hợp lệ.

**Sự cố D — default thay đổi:** trước đây thiếu `inStock` nghĩa không lọc; sau khi cập nhật, server mặc định `true`, khiến các client cũ nhận ít sản phẩm hơn.

### 16.2. Quyết định hợp đồng để khắc phục

1. `status` là array `form + explode=true`, mỗi giá trị dùng một cặp `status=value`.
2. `status` là tập hợp enum; phần tử không trùng, tối đa 10.
3. `inStock` là scalar, chỉ chấp nhận chữ thường `true`/`false`; vắng mặt nghĩa không lọc.
4. `limit` là integer scalar, mặc định 20, cho phép 1–100, bị lặp là lỗi.
5. Trường lạ hoặc scalar lặp bị trả lỗi 400 có mã ổn định.
6. Mọi tầng phải truyền nguyên vẹn danh sách giá trị đến bước validation/authorization.
7. Response, cache và phân quyền phải dựa trên **filter đã parse hợp lệ và đúng nghĩa**, không dựa trên một cách hiểu query khác.

### 16.3. Ma trận kiểm thử tích hợp

| Request query | Kết quả mong đợi |
| --- | --- |
| Không có query | Không lọc theo trạng thái/tồn kho; dùng limit mặc định |
| `status=ACTIVE` | Một trạng thái |
| `status=ACTIVE&status=BACKORDER` | Hai trạng thái OR |
| `status=ACTIVE,BACKORDER` | Lỗi vì không dùng serialization đã công bố |
| `status=ACTIVE&status=ACTIVE` | Lỗi trùng nếu uniqueItems được cưỡng chế |
| `inStock=true` | Boolean true |
| `inStock=false` | Boolean false, không phải true |
| `inStock=` | Lỗi |
| `inStock` | Lỗi |
| `inStock=1` hoặc `inStock=TRUE` | Lỗi theo chính sách nghiêm |
| `inStock=false&inStock=true` | Lỗi scalar lặp |
| `limit=20&limit=50` | Lỗi scalar lặp |
| `limit=101` | Lỗi vượt giới hạn |
| `status=UNKNOWN` | Lỗi enum |
| `q=C%2B%2B` nếu có field q | Giá trị `C++` sau decode |
| `q=R%26D%3DA` nếu có field q | Một giá trị `R&D=A`, không tách thành cặp |
| Nhiều query keys bất thường | Chặn theo giới hạn, không tiêu tốn tài nguyên vô hạn |

**Ghi chú:** hai hàng `q` chỉ áp dụng nếu endpoint thật sự khai báo hỗ trợ tham số `q`; không mâu thuẫn với chính sách từ chối tham số lạ của hợp đồng mẫu.

## 17. Những ngộ nhận cần tránh

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| “Có `&` thì hai filter là AND nghiệp vụ.” | `&` tách cặp query; logic lọc do API định nghĩa |
| “Hai key giống nhau chắc chắn thành mảng.” | HTTP/URI không định nghĩa xử lý duplicate; cần hợp đồng |
| “Scalar bị lặp thì lấy giá trị cuối là đủ.” | Có thể khác giữa các tầng và gây HPP |
| “`status=A,B` luôn giống `status=A&status=B`.” | Đây là hai serialization khác nhau |
| “OpenAPI `type: array` tự giải quyết mọi khác biệt.” | Cần `style`, `explode`, validation và ngữ nghĩa bộ lọc |
| “`false` trong URL là boolean false ở mọi runtime.” | Trên wire là chuỗi; phải parse nghiêm |
| “Không có parameter tương đương `false`.” | Absent và false có thể có ý nghĩa khác nhau |
| “`?flag` và `?flag=true` là như nhau.” | Chỉ đúng nếu hợp đồng quy định |
| “`?flag=null` là JSON null.” | Đây là chuỗi `"null"` khi chưa có quy tắc riêng |
| “Phần tử danh sách trống luôn là mảng rỗng.” | `?ids=` có thể là một giá trị chuỗi rỗng |
| “Percent-encoding làm mất rủi ro injection.” | Còn phải validate và dùng parameterized query |
| “URI có tenantId thì không cần phân quyền.” | Quyền dựa vào credential và tài nguyên, không phải query |
| “Hai URL tương đương về filter luôn có cache key giống nhau.” | Cache/key có thể phân biệt raw URI và biến thể |
| “Query dài là vấn đề frontend, backend không cần quan tâm.” | Proxy/server có giới hạn và chi phí xử lý |
| “GET với nhiều ID phải dùng body.” | Query vẫn phù hợp nếu danh sách nhỏ, rõ schema; body GET có ngữ nghĩa/interoperability không phổ quát |
| “Đổi serializer không phá client.” | Thay repeated keys sang comma-separated có thể là breaking change |

## 18. Câu hỏi tự kiểm tra

**Câu 1.** API khai báo `status` là array `style: form`, `explode: true`. URL nào đúng cho hai trạng thái?

**Trả lời:** `?status=ACTIVE&status=PENDING`, lặp tên parameter. `?status=ACTIVE,PENDING` thuộc `explode: false`, không được tự dùng thay.

**Câu 2.** Server nhận `?includeArchived=false`. Có thể dùng `Boolean("false")` để parse không?

**Trả lời:** Không. Trong JavaScript, chuỗi không rỗng có truthiness true. Cần so sánh chính xác `"true"`/`"false"` theo hợp đồng.

**Câu 3.** Thiếu `inStock` và gửi `inStock=false` có bắt buộc giống nhau không?

**Trả lời:** Không. Một API có thể dùng absent là “không lọc” và false là “chỉ hàng hết tồn”; mặc định phải được công bố.

**Câu 4.** Client gửi `?accountId=A&accountId=B` nhưng gateway kiểm tra A, backend đọc B. Vấn đề là gì?

**Trả lời:** Đây là bất đồng xử lý tham số lặp, có thể dẫn tới HTTP Parameter Pollution và lỗi phân quyền. Nên từ chối scalar lặp và kiểm tra quyền trên tài nguyên thực.

**Câu 5.** Tại sao `?name=R%26D%3DA` cần được parse theo từng thành phần?

**Trả lời:** Vì `%26` đại diện cho dấu `&` trong **giá trị**. Nếu decode trước khi tách các cặp, nó có thể bị hiểu nhầm thành dấu phân cách tham số.

**Câu 6.** Một mảng tag có ý nghĩa ưu tiên thứ tự. Server có thể tự sort các giá trị trước khi xử lý không?

**Trả lời:** Không nên. Chỉ chuẩn hóa thứ tự nếu hợp đồng xác định mảng là tập hợp không thứ tự; với các giá trị theo ưu tiên, phải giữ thứ tự.

**Câu 7.** Bộ lọc có 5.000 ID khiến query rất dài. Nên tiếp tục nối thêm ID không giới hạn?

**Trả lời:** Không. Cần giới hạn số phần tử/kích thước; cân nhắc batch nhỏ, phương án POST với body JSON cho tìm kiếm phức tạp hoặc cơ chế tải danh sách ID theo hợp đồng.

**Câu 8.** OpenAPI mô tả boolean nhưng server vẫn chấp nhận `yes` và `1`. Điều đó có tự động phù hợp với client khác không?

**Trả lời:** Không. Parser coercion của runtime không thay thế quy ước trên wire; những giá trị được phép phải được công bố và kiểm thử đồng nhất.

## 19. Checklist thiết kế query parameter an toàn và tương thích

- [ ] Mỗi parameter có **tên, kiểu, required/default và ngữ nghĩa khi absent**.
- [ ] Mỗi scalar có quy tắc xử lý khi **bị lặp**, ưu tiên từ chối nếu không có lý do chấp nhận.
- [ ] Mỗi array có serialization chính thức: **repeated keys**, comma hoặc kiểu khác.
- [ ] Với OpenAPI array query, `style` và `explode` được khai báo rõ.
- [ ] Giá trị rỗng, mảng rỗng, phần tử trùng và thứ tự phần tử được định nghĩa.
- [ ] Boolean có tập chuỗi được chấp nhận rõ ràng; `false` không bị coi thành true.
- [ ] **Absent**, `?flag=`, `?flag`, `?flag=false` và `?flag=null` không bị đánh đồng ngoài ý muốn.
- [ ] Parser bảo toàn các cặp lặp, decode đúng tầng và không phụ thuộc first/last của framework.
- [ ] `%26`, `%3D`, `%2C`, `%2B`, dấu cách và Unicode được kiểm thử.
- [ ] AND/OR giữa các bộ lọc và phạm vi quyền được tài liệu hóa.
- [ ] Có validation enum, range, `maxItems`, `uniqueItems`, quan hệ giữa field.
- [ ] Response lỗi 400/422/414 có mã và hướng sửa rõ ràng, không lộ bí mật.
- [ ] Gateway, cache, backend và thư viện client **diễn giải cùng query**.
- [ ] Có giới hạn độ dài URI, số cặp, số phần tử và độ phức tạp truy vấn.
- [ ] Dùng parameterized query, kiểm tra quyền theo credential và tài nguyên.
- [ ] Khi ký request hoặc cache, quy tắc canonicalization được định nghĩa thống nhất.
- [ ] Chuyển cách serialize query hoặc đổi default được xem là **thay đổi hợp đồng** và kiểm thử client cũ.
- [ ] Có ma trận kiểm thử cho boolean false, scalar lặp, array nhiều giá trị, ký tự reserved và trường rỗng.

## 20. Ghi nhớ

**Query parameter trên URI là chuỗi được biểu diễn theo quy ước; nó không tự mang kiểu array hay boolean.** Cùng một tên lặp lại có thể là một mảng hợp lệ **nếu hợp đồng quy định**, nhưng với scalar nên phát hiện và xử lý rõ ràng để tránh bất đồng giữa client, gateway và server.

Với danh sách, phải chọn serialization như `status=A&status=B` hoặc `status=A,B`, đồng thời quy định **thứ tự, giá trị trùng, phần tử rỗng và logic OR/AND**. Với boolean, cần phân biệt **`true`**, **`false`**, **không có tham số** và **chuỗi rỗng**; tuyệt đối không dựa vào truthiness của string để parse.

Một hợp đồng tích hợp chất lượng kết hợp **OpenAPI, parsing và validation nhất quán, giới hạn tải, phân quyền theo tài nguyên, xử lý lỗi có thể lập trình và kiểm thử các trường hợp biên**. Những chi tiết nhỏ này giúp request–response đáng tin cậy và tránh lỗi phá vỡ tương thích khi hai hệ thống phát triển độc lập.

**Tài liệu tham khảo định hướng:** RFC 3986 (*Uniform Resource Identifier: Generic Syntax*); RFC 9110 (*HTTP Semantics*); OpenAPI Specification 3.1 (Parameter Object, `style`, `explode`); RFC 9457 (*Problem Details for HTTP APIs*). Các endpoint, mã lỗi mở rộng và chính sách trong bài đều là ví dụ học tập, cần xác nhận với hợp đồng API thực tế.
