# Biểu diễn tài nguyên đơn, danh sách và metadata bằng cấu trúc phù hợp

Một API có thể trả về cùng một loại dữ liệu ở nhiều ngữ cảnh: chi tiết một đơn hàng, danh sách đơn hàng và thông tin về cách danh sách đó được truy vấn. Nếu biểu diễn cả ba theo cùng một cấu trúc tùy tiện, bên tích hợp phải đoán đâu là dữ liệu nghiệp vụ, đâu là thông tin điều hướng và liệu một kết quả có phải là toàn bộ dữ liệu hay không.

Bài này tập trung vào việc **chọn hình dạng (shape) của JSON response theo ý nghĩa của tài nguyên**, định nghĩa schema để hai hệ thống hiểu giống nhau và giữ cấu trúc ổn định khi API phát triển. Ví dụ xuyên suốt là API đơn hàng phục vụ đồng bộ giữa hệ thống bán hàng và kế toán; các nguyên tắc cũng áp dụng cho khách hàng, sản phẩm, hóa đơn hoặc những tài nguyên khác.

## 1. Chọn cấu trúc từ ý nghĩa của kết quả

Trước khi quyết định tên trường, cần trả lời ba câu hỏi:

1. Kết quả mô tả **một tài nguyên xác định** hay **một tập tài nguyên**?
2. Phản hồi có cần thông tin về **phân trang, bộ lọc, thứ tự, tổng số phần tử hoặc đường dẫn trang tiếp theo** không?
3. Thông tin đang biểu diễn thuộc **bản thân tài nguyên**, **tập kết quả**, hay **giao thức HTTP**?

| Tình huống | Hình dạng thường phù hợp | Ý nghĩa |
| --- | --- | --- |
| Xem một đơn hàng theo ID | JSON object | Một thực thể với các thuộc tính có tên |
| Trả về nhiều đơn hàng, không cần thông tin bổ sung | JSON array, hoặc object chứa array theo quy ước API | Tập hợp có thể có 0, 1 hoặc nhiều phần tử |
| Trả về danh sách có phân trang, bộ lọc, liên kết | Object bao gồm array dữ liệu và các object metadata | Phân biệt phần tử với thông tin về tập kết quả |
| Trả về điều kiện truyền tải, cache, kiểu nội dung, truy vết yêu cầu | HTTP status và headers | Thông tin thuộc tầng giao thức |

**Cardinality là một phần của hợp đồng**: endpoint trả về danh sách phải giữ kiểu danh sách kể cả khi có đúng một kết quả; endpoint trả về một tài nguyên giữ kiểu object. Không nên đổi kiểu động theo số bản ghi hiện có.

Trong các ví dụ dưới đây, API thống nhất dùng object bao ngoài (envelope) với trường **"data"**: một object cho chi tiết đơn hàng, một array cho danh sách. Đây là **quy ước thiết kế minh họa**, không phải yêu cầu bắt buộc của HTTP hay JSON.

## 2. Biểu diễn một tài nguyên bằng object có ý nghĩa rõ ràng

Khi client gọi một URI xác định như:

~~~http
GET /v1/orders/ord_901 HTTP/1.1
Accept: application/json
~~~

API có thể trả về:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-901-v3"

{
  "data": {
    "id": "ord_901",
    "status": "paid",
    "customer_id": "cus_42",
    "total": {
      "amount": 125000,
      "currency": "VND"
    },
    "created_at": "2026-11-25T08:30:00Z"
  },
  "links": {
    "self": "/v1/orders/ord_901"
  }
}
~~~

Ở đây:

- **"data"** chứa biểu diễn của đúng một đơn hàng. Các trường **"id"**, **"status"**, **"customer_id"**, **"total"**, **"created_at"** đều mô tả tài nguyên.
- **"total"** là object vì số tiền cần đi cùng đơn vị tiền tệ; **"amount"** trong ví dụ được hiểu là số nguyên theo đơn vị VND. Hợp đồng API cần quy định rõ đơn vị và quy tắc làm tròn.
- **"links.self"** chỉ URI của tài nguyên; đây là thông tin điều hướng. Một API tối giản có thể bỏ trường này nếu URI đã rõ và client không cần liên kết.
- **ETag** mô tả phiên bản biểu diễn phục vụ cache hoặc yêu cầu có điều kiện, vì vậy được đặt ở HTTP header.

Object thích hợp vì thuộc tính có tên, loại dữ liệu và ngữ nghĩa riêng. Trả về array một phần tử như **[{"id": "ord_901", ...}]** sẽ khiến client phải xử lý tập hợp ngay cả khi endpoint cam kết một tài nguyên.

Không cần nhúng toàn bộ khách hàng vào từng đơn hàng. Việc chỉ dùng **"customer_id"**, nhúng một object **"customer"**, hoặc cung cấp liên kết đến khách hàng phụ thuộc nhu cầu truy cập, khối lượng dữ liệu, quyền xem và vòng đời tài nguyên liên quan. Quan trọng là **không thay đổi tùy tiện giữa ID dạng string và object cho cùng một trường**.

Nếu ID không tồn tại hoặc caller không được phép biết tài nguyên đó tồn tại, API có thể dùng **404 Not Found** theo chính sách công bố tài nguyên; không nên giả lập thành một đơn hàng rỗng hoặc array rỗng.

## 3. Biểu diễn danh sách: array và object bao ngoài

Một tập tài nguyên thường có thứ tự hiển thị hoặc thứ tự truy vấn, vì vậy **array** là cách tự nhiên để biểu diễn các phần tử:

~~~json
[
  {"id": "ord_901", "status": "paid"},
  {"id": "ord_902", "status": "paid"}
]
~~~

Array ở cấp cao nhất có ưu điểm là ngắn, dễ duyệt. Nó có thể phù hợp cho endpoint nhỏ, không phân trang và không có metadata. Tuy nhiên, nếu sau này cần trả thêm cursor, tổng số kết quả hay liên kết, việc chuyển cấp cao nhất từ array sang object sẽ là thay đổi hợp đồng có thể làm hỏng client cũ.

Với API tích hợp thường phải truy vấn dữ liệu theo đợt, một **envelope** rõ ràng có thể hữu ích:

~~~http
GET /v1/orders?status=paid&limit=2 HTTP/1.1
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "data": [
    {
      "id": "ord_901",
      "status": "paid",
      "customer_id": "cus_42",
      "total": {"amount": 125000, "currency": "VND"},
      "created_at": "2026-11-25T08:30:00Z"
    },
    {
      "id": "ord_902",
      "status": "paid",
      "customer_id": "cus_77",
      "total": {"amount": 86000, "currency": "VND"},
      "created_at": "2026-11-25T09:00:00Z"
    }
  ],
  "meta": {
    "returned_count": 2,
    "pagination": {
      "limit": 2,
      "has_more": true,
      "next_cursor": "cur_example_02"
    }
  },
  "links": {
    "self": "/v1/orders?status=paid&limit=2",
    "next": "/v1/orders?status=paid&limit=2&cursor=cur_example_02"
  }
}
~~~

Client đọc từng phần tử ở **"data"**, kiểm tra **"meta.pagination.has_more"** hoặc **"links.next"**, rồi yêu cầu trang tiếp theo. Cursor ở đây chỉ là chuỗi minh họa; với hệ thống thực, client phải xem cursor như **giá trị opaque**, không giải mã hay tự suy diễn vị trí từ cấu trúc bên trong.

Các phần của response đảm nhiệm vai trò khác nhau:

| Thành phần | Phạm vi | Quy tắc |
| --- | --- | --- |
| **data** | Các tài nguyên thuộc trang hiện tại | Luôn là array trong endpoint danh sách; từng phần tử tuân theo schema đơn hàng |
| **meta.returned_count** | Trang hiện tại | Số phần tử thực tế trong **data**, có thể nhỏ hơn **limit** |
| **meta.pagination.limit** | Trang hiện tại | Giới hạn số phần tử áp dụng cho yêu cầu |
| **meta.pagination.has_more** | Điều hướng | Cho biết API dự kiến còn trang kế tiếp |
| **meta.pagination.next_cursor** | Điều hướng | Token dùng cho lần truy vấn tiếp theo; **null** khi không có |
| **links.self / links.next** | Điều hướng bằng URI | URI của truy vấn hiện tại và trang kế tiếp; giữ bộ lọc cần thiết |

**"limit" không phải tổng số bản ghi**; **"returned_count" không phải tổng số bản ghi khớp điều kiện lọc**. Nếu cần cung cấp **"total_count"**, phải chỉ rõ đó là tổng số phần tử khớp bộ lọc tại thời điểm nào, có tính chính xác hay ước lượng, và chi phí truy vấn. Nhiều hệ thống lớn cố ý không trả tổng số vì việc đếm tốn kém hoặc dữ liệu liên tục thay đổi.

Không phải collection nào cũng cần envelope. Quyết định dựa vào nhu cầu thật, nhưng **mỗi endpoint cần một hình dạng phản hồi được tài liệu hóa và duy trì nhất quán**.

## 4. Phân biệt metadata của tài nguyên, tập kết quả và HTTP

Từ *metadata* thường được dùng chung cho những thông tin rất khác nhau. Đặt đúng nơi sẽ giúp client đọc hợp đồng chính xác:

| Nhóm | Ví dụ | Nơi đặt khuyến nghị |
| --- | --- | --- |
| Thuộc tính nghiệp vụ của tài nguyên | **created_at**, **updated_at**, trạng thái đơn hàng, người tạo | Bên trong object tài nguyên ở **data** |
| Thông tin về tập kết quả | **returned_count**, phân trang, giới hạn áp dụng, tổng số nếu có | **meta** của collection |
| Liên kết điều hướng | URI tự thân, URI trang tiếp theo | **links** hoặc theo một chuẩn hypermedia đã chọn |
| Thông tin giao thức | **Content-Type**, **ETag**, **Last-Modified**, **Cache-Control**, **Retry-After** | HTTP headers theo ngữ nghĩa từng header |
| Thông tin theo dõi yêu cầu | Request ID, trace context | Header thống nhất như **X-Request-Id** theo quy ước riêng hoặc **traceparent** theo tiêu chuẩn |

Ví dụ, **created_at** cho biết đơn hàng được tạo lúc nào nên là dữ liệu nghiệp vụ. **ETag** hỗ trợ kiểm tra tính mới của biểu diễn nên thuộc giao thức. **returned_count** chỉ mô tả *trang kết quả*, không phải bất kỳ đơn hàng nào.

Có thể đặt liên kết phân trang trong HTTP **Link** header theo RFC 8288, trong body, hoặc cả hai nếu có lý do rõ ràng. Nếu cùng một thông tin xuất hiện ở nhiều nơi, phải quy định nguồn sự thật và bảo đảm các giá trị không mâu thuẫn.

Metadata không phải nơi lưu tùy ý những thứ không thuộc mô hình: thông tin bí mật, khóa truy cập, dữ liệu nội bộ khó bảo vệ hay toàn bộ truy vấn cơ sở dữ liệu đều không nên được đưa ra chỉ để tiện debug.

## 5. Trường hợp biên cần ổn định ngay từ đầu

### 5.1. Danh sách không có kết quả vẫn là danh sách

Khi bộ lọc hợp lệ nhưng không khớp đơn hàng nào:

~~~http
GET /v1/orders?status=cancelled&limit=2 HTTP/1.1
~~~

~~~json
{
  "data": [],
  "meta": {
    "returned_count": 0,
    "pagination": {
      "limit": 2,
      "has_more": false,
      "next_cursor": null
    }
  },
  "links": {
    "self": "/v1/orders?status=cancelled&limit=2",
    "next": null
  }
}
~~~

Trạng thái HTTP thông thường là **200 OK**. Array rỗng có nghĩa là *truy vấn hợp lệ, tập kết quả hiện không có phần tử*. Nó khác với **404** của endpoint tìm một ID cụ thể, và khác với **204 No Content** vì 204 không có response body để client đọc.

### 5.2. Một phần tử trong danh sách không biến thành object đơn

~~~json
{
  "data": [{"id": "ord_901", "status": "paid"}],
  "meta": {"returned_count": 1}
}
~~~

Ví dụ rút gọn này minh họa nguyên tắc **data vẫn là array** khi danh sách có một phần tử. Với API dùng envelope ở phần trước, response thực tế vẫn cần tuân thủ đầy đủ các trường phân trang và liên kết đã cam kết trong schema.

### 5.3. Thiếu trường và giá trị null không đồng nghĩa

Với mỗi trường, hợp đồng phải phân biệt:

- **Không xuất hiện**: trường không được trả trong biểu diễn này hoặc là tùy chọn.
- **null**: trường xuất hiện nhưng hiện không có giá trị theo ngữ nghĩa được định nghĩa.
- **[]**: một collection hợp lệ và hiện không có phần tử.
- **{}**: một object hợp lệ không có thuộc tính; không thay thế tùy tiện cho tài nguyên không tìm thấy.

Chẳng hạn **"next_cursor": null** có thể được quy định là kết thúc phân trang; còn trường **"customer_id"** vắng mặt và **"customer_id": null** có thể mang ý nghĩa khác nhau trong một API cho phép khách vãng lai. Schema phải định nghĩa rõ trường nào bắt buộc và kiểu nào được phép là null.

### 5.4. Trạng thái HTTP vẫn mang ngữ nghĩa riêng

Một số quy tắc cần giữ khi lựa chọn body:

| Tình huống | HTTP status thường dùng | Body |
| --- | --- | --- |
| Đọc được tài nguyên đơn | 200 OK | Object tài nguyên hoặc envelope chứa object |
| Đọc collection thành công, kể cả rỗng | 200 OK | Array hoặc envelope chứa array |
| Tạo tài nguyên thành công đồng bộ | 201 Created | Có thể trả biểu diễn tài nguyên; **Location** thường chỉ URI mới |
| Thành công nhưng không trả body | 204 No Content | Không có body |
| Tài nguyên theo ID không tồn tại | 404 Not Found | Theo hợp đồng lỗi của API |

Không nên chỉ nhìn vào JSON để đoán thành công hay thất bại: HTTP status và cấu trúc lỗi cũng thuộc hợp đồng giao tiếp.

## 6. Dùng JSON Schema để khóa chặt ý nghĩa cấu trúc

Ví dụ response danh sách ở mục 3 có thể được mô tả bằng JSON Schema Draft 2020-12 dưới đây. Phần **$defs.order** định nghĩa biểu diễn đơn hàng và có thể tái sử dụng trong schema cho endpoint tài nguyên đơn.

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "OrdersListResponse",
  "type": "object",
  "required": ["data", "meta", "links"],
  "properties": {
    "data": {
      "type": "array",
      "items": {"$ref": "#/$defs/order"}
    },
    "meta": {
      "type": "object",
      "required": ["returned_count", "pagination"],
      "properties": {
        "returned_count": {"type": "integer", "minimum": 0},
        "pagination": {
          "type": "object",
          "required": ["limit", "has_more", "next_cursor"],
          "properties": {
            "limit": {"type": "integer", "minimum": 1},
            "has_more": {"type": "boolean"},
            "next_cursor": {"type": ["string", "null"]}
          }
        }
      }
    },
    "links": {
      "type": "object",
      "required": ["self", "next"],
      "properties": {
        "self": {"type": "string"},
        "next": {"type": ["string", "null"]}
      }
    }
  },
  "$defs": {
    "order": {
      "type": "object",
      "required": ["id", "status", "customer_id", "total", "created_at"],
      "properties": {
        "id": {"type": "string"},
        "status": {"type": "string"},
        "customer_id": {"type": "string"},
        "total": {
          "type": "object",
          "required": ["amount", "currency"],
          "properties": {
            "amount": {"type": "integer", "minimum": 0},
            "currency": {"type": "string", "pattern": "^[A-Z]{3}$"}
          }
        },
        "created_at": {"type": "string", "format": "date-time"}
      }
    }
  }
}
~~~

Schema trên xác định **kiểu và sự hiện diện** của các trường: **data** phải là array, **returned_count** là số nguyên không âm, **has_more** là boolean, và **next_cursor** có thể là string hoặc null. **format: date-time** dùng cách biểu diễn ngày giờ theo RFC 3339; hệ thống kiểm thử cần bật kiểm tra format nếu bộ xác thực schema không mặc định kiểm tra.

Một số **ràng buộc quan hệ** chưa được biểu đạt trong schema này và cần được kiểm thử bằng logic nghiệp vụ:

- **returned_count** phải bằng số phần tử trong **data**.
- **returned_count** không vượt quá **limit** đã áp dụng, nếu hợp đồng quy định limit là kích thước trang tối đa.
- Khi **has_more = false**, **next_cursor** và **links.next** phải là **null** theo quy ước ví dụ.
- Khi **has_more = true**, API phải cung cấp cách lấy trang tiếp theo; ở đây cả cursor và liên kết tiếp theo đều phải có giá trị.

Schema cho endpoint **GET /v1/orders/{id}** sẽ định nghĩa **data** là object tham chiếu tới **order**, thay vì array. Trong dự án thật, các schema nên được công bố qua OpenAPI hoặc tài liệu hợp đồng tương đương để client, server và bộ kiểm thử cùng sử dụng. Khi phát triển schema, cần đánh giá tương thích trước khi thêm trường bắt buộc, đổi kiểu, đổi tên hoặc chuyển đổi hình dạng envelope.

## 7. Các lựa chọn thiết kế và hệ quả đối với hệ thống tích hợp

| Lựa chọn | Khi phù hợp | Điều cần cân nhắc |
| --- | --- | --- |
| Array cấp cao nhất | Kết quả ngắn, cấu trúc đơn giản, ít thay đổi | Khó bổ sung metadata cấp response mà không đổi hình dạng |
| Object bao ngoài gồm **data**, **meta**, **links** | Danh sách cần phân trang, điều hướng, metadata | Có thêm một lớp lồng; cần quy ước tên trường nhất quán |
| Array các object tài nguyên | Danh sách có thứ tự, cần duyệt, lọc hoặc phân trang | Cần xác định khóa nhận diện, thứ tự và cách lấy trang kế tiếp |
| Object dạng bản đồ theo ID | Nhu cầu chính là tra cứu trực tiếp theo khóa | Khóa động khó mô tả một số ràng buộc schema, không thay thế được thứ tự danh sách |
| Nhúng tài nguyên liên quan | Client thường cần dữ liệu liên quan ngay trong một request | Payload lớn hơn, vấn đề phân quyền và độ mới dữ liệu phức tạp hơn |
| Trả ID hoặc liên kết đến tài nguyên liên quan | Giữ biểu diễn gọn, tách vòng đời tài nguyên | Client có thể cần thêm request hoặc cơ chế batch |

Một vấn đề thường gặp là thiết kế các endpoint tương tự nhưng đặt tên khác nhau: nơi dùng **items**, nơi dùng **records**, nơi dùng **results**, dù tất cả đều biểu diễn danh sách. Những biến thể như vậy làm tăng số nhánh xử lý ở bên tích hợp. Hãy chọn quy ước theo phạm vi API và chỉ dùng ngoại lệ khi ngữ nghĩa thực sự khác.

Với phân trang, cần công bố ít nhất:

- Cách xác định thứ tự ổn định (ví dụ theo **created_at**, sau đó theo **id** để xử lý giá trị trùng).
- Ý nghĩa của **limit**, giới hạn tối đa và hành vi khi client yêu cầu vượt giới hạn.
- Cursor hoặc offset được dùng như thế nào, thời hạn hiệu lực nếu có, và cách kết thúc.
- Bộ lọc và thứ tự có được giữ nguyên khi đi đến trang sau hay không.
- Dữ liệu thay đổi trong lúc duyệt có thể gây lặp hoặc bỏ sót phần tử không; nếu cần một ảnh chụp nhất quán thì API phải cung cấp cơ chế phù hợp.

Ví dụ, trong quá trình đồng bộ 30.000 đơn hàng, client **không được suy ra rằng một trang gồm 100 phần tử là toàn bộ kết quả**. Client nên đi theo **links.next** tới khi giá trị là null, ghi nhận ID đã xử lý theo nhu cầu đồng bộ và áp dụng chiến lược chống xử lý trùng nếu dữ liệu có thể thay đổi giữa các trang.

~~~js
let nextUrl = "/v1/orders?status=paid&limit=100";

while (nextUrl !== null) {
  const response = await fetch(nextUrl);
  if (!response.ok) throw new Error("Không thể tải danh sách đơn hàng");

  const body = await response.json();
  for (const order of body.data) {
    await syncOrder(order); // Hàm xử lý nghiệp vụ do client định nghĩa
  }

  nextUrl = body.links.next;
}
~~~

Đoạn mã minh họa giả định **links.next** dùng URI cùng origin và API trả đúng hợp đồng đã định nghĩa; client thực tế cần xử lý xác thực, giới hạn tốc độ, timeout và retry theo chính sách tích hợp.

## 8. Những lỗi biểu diễn cần tránh

| Cách biểu diễn dễ gây lỗi | Hậu quả | Cách sửa |
| --- | --- | --- |
| Endpoint chi tiết đôi khi trả object, đôi khi trả array | Client phải đoán kiểu theo dữ liệu | Cam kết một schema cho mỗi loại phản hồi |
| Danh sách rỗng trả **null** hoặc **{}** | Mất ngữ nghĩa collection | Trả **[]** trong trường dữ liệu danh sách |
| Đặt **total_count** bằng số phần tử của trang | Client nhầm số bản ghi khớp truy vấn | Dùng **returned_count** và chỉ trả tổng khi tính được, có định nghĩa rõ |
| Đưa **has_more** vào từng phần tử đơn hàng | Metadata trang bị nhân bản, dễ mâu thuẫn | Đặt metadata của tập kết quả ở cấp collection |
| Đổi số tiền từ integer sang string tùy đơn hàng | Client khó kiểm tra và tính toán chính xác | Định nghĩa kiểu, đơn vị, precision và quy ước nhất quán |
| Trả **next_cursor** nhưng không xác định điều kiện kết thúc | Client dễ truy vấn mãi hoặc mất dữ liệu | Định nghĩa **has_more**, cursor null và liên kết trang sau rõ ràng |
| Đưa **ETag** hoặc **Cache-Control** thành thuộc tính nghiệp vụ | Mơ hồ giữa nội dung và cơ chế HTTP | Dùng HTTP headers theo đúng chức năng |

## 9. Quy trình chọn cấu trúc cho một endpoint mới

1. **Xác định cardinality:** một tài nguyên, danh sách, hay kết quả tổng hợp?
2. **Xác định object nghiệp vụ:** các thuộc tính nào thực sự thuộc tài nguyên, quan hệ nào biểu diễn bằng ID, liên kết hoặc object nhúng?
3. **Xác định metadata cần thiết:** phân trang, tổng số, bộ lọc, liên kết; thông tin nào nên chuyển qua HTTP headers?
4. **Chọn shape cố định:** trực tiếp hay envelope; tên trường thống nhất, không phụ thuộc số phần tử.
5. **Mô tả bằng schema:** kiểu, trường bắt buộc, nullability, định dạng ngày giờ và đơn vị số.
6. **Thử các trường hợp biên:** 0/1/n phần tử, không tìm thấy ID, trang cuối, cursor hết hạn, giá trị tùy chọn, lỗi và thay đổi dữ liệu giữa các trang.
7. **Kiểm tra khả năng tiến hóa:** client cũ có tiếp tục xử lý được khi thêm metadata hoặc trường tùy chọn không?

### Câu hỏi tự kiểm tra

Một API cung cấp **GET /v1/products** để đồng bộ sản phẩm. Kết quả hiện tại trả về array ở cấp cao nhất, nhưng yêu cầu mới đòi hỏi phân trang bằng cursor và cho biết số bản ghi trả về trong từng trang. Bạn sẽ chọn giữ array cấp cao nhất và chuyển metadata vào headers, hay chuyển sang envelope có **data**, **meta**, **links**? Hãy nêu tác động tới client hiện hữu, cách mô tả schema mới và cách phân biệt một trang rỗng với sản phẩm không tồn tại theo ID.

**Điểm cần ghi nhớ:** Hình dạng JSON là một phần của API contract. Object đại diện một tài nguyên, array đại diện tập phần tử, metadata mô tả phạm vi kết quả hoặc điều hướng, còn HTTP headers truyền thông tin giao thức. Cấu trúc rõ ràng và ổn định giúp các hệ thống tích hợp xử lý đúng dữ liệu mà không phải suy đoán từ từng response.
