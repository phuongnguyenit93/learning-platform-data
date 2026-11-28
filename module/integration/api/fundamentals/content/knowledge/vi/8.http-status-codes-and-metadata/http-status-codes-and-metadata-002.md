# Phân biệt 200, 201, 202 và 204 theo kết quả xử lý

## 1. Cùng thuộc nhóm 2xx nhưng không mang cùng một lời hứa

Trong **INTEGRATION_API_FUNDAMENTALS**, API được thiết kế như một **hợp đồng giao tiếp giữa các hệ thống**. Khi client gọi API, mã trạng thái HTTP là một phần quan trọng của hợp đồng: nó giúp bên gọi biết **việc gì đã hoàn tất**, **có tài nguyên nào mới được tạo**, **có cần theo dõi xử lý tiếp hay không**, và **có nên đọc response body**.

Bốn mã thường gặp trong nhóm thành công là **200 OK**, **201 Created**, **202 Accepted** và **204 No Content**. Cả bốn đều thuộc nhóm **2xx**, nhưng nếu dùng thay thế cho nhau, client sẽ hiểu sai kết quả và khó xây dựng luồng tích hợp đáng tin cậy.

Hãy bắt đầu bằng bốn câu hỏi:

1. **Server đã xử lý xong yêu cầu chưa?** Nếu mới tiếp nhận để xử lý sau, cân nhắc **202**.
2. **Server đã tạo tài nguyên mới chưa?** Nếu đã tạo thành công, thường dùng **201**.
3. **Nếu xử lý xong mà không tạo tài nguyên, có biểu diễn/kết quả cần trả trong body không?** Nếu có, thường dùng **200**.
4. **Nếu xử lý xong và không cần trả body?** **204** cho biết thành công nhưng không có nội dung phản hồi.

| Mã | Kết quả server cam kết tại thời điểm phản hồi | Có response body? | Header/metadata đáng quan tâm | Ví dụ điển hình |
| --- | --- | --- | --- | --- |
| **200 OK** | Request đã thành công; kết quả tương ứng với method đã có | Thường có; với **HEAD** không gửi body | **Content-Type**, **ETag**, **Cache-Control** nếu phù hợp | GET đơn hàng, cập nhật và trả bản ghi mới |
| **201 Created** | Đã tạo một hoặc nhiều tài nguyên mới | **Có thể có hoặc không** | **Location** chỉ URI tài nguyên chính vừa tạo; **Content-Type** nếu có body | POST tạo đơn hàng |
| **202 Accepted** | Đã nhận request để xử lý, **chưa cam kết xử lý hoàn tất** | Có thể trả thông tin theo dõi | URI theo dõi tác vụ trong body hoặc header, theo hợp đồng API | Yêu cầu xuất báo cáo, nhập dữ liệu lớn |
| **204 No Content** | Request đã thành công và **không trả response content** | **Không được có body** | Có thể có **ETag** và metadata liên quan | DELETE thành công, PATCH/PUT không trả tài nguyên |

**Điểm mấu chốt:** Mã HTTP nói về **kết quả xử lý request**, không đơn thuần mô tả việc body có tồn tại hay không. Ví dụ, **201** vẫn đúng khi server tạo tài nguyên mà không trả JSON; không nên đổi thành **204** chỉ vì response body rỗng.

## 2. Cách chọn mã theo kết quả thực tế

Quy trình sau phù hợp với nhiều API dùng HTTP để tạo, truy xuất, cập nhật và xử lý tác vụ:

~~~mermaid
flowchart TD
    A["Request hợp lệ và được phép xử lý"] --> B{"Đã hoàn thành thao tác theo hợp đồng?"}
    B -- "Chưa: đã chấp nhận để xử lý sau" --> C["202 Accepted"]
    B -- "Đã hoàn thành" --> D{"Có tạo tài nguyên mới?"}
    D -- "Có" --> E["201 Created"]
    D -- "Không" --> F{"Cần trả kết quả/biểu diễn?"}
    F -- "Có" --> G["200 OK"]
    F -- "Không" --> H["204 No Content"]
~~~

Đây là **cây quyết định thực hành**, không phải quy tắc thay thế toàn bộ chuẩn HTTP. Cần xét thêm **method**, ngữ nghĩa thao tác và hợp đồng cụ thể. Chẳng hạn, GET thường trả **200** cùng representation, còn HEAD thành công trả **200** nhưng **không có body**. Các mã **206 Partial Content** hoặc **205 Reset Content** phục vụ những ngữ nghĩa riêng nằm ngoài bốn mã đang xét.

Nếu request không hợp lệ, chưa xác thực, xung đột hoặc server gặp lỗi, cần chọn mã thuộc nhóm **4xx/5xx** phù hợp thay vì cố dùng một trong bốn mã trên.

## 3. 200 OK — Đã hoàn tất và trả kết quả theo method

**200 OK** xác nhận request đã thành công. Nội dung body, khi có, phụ thuộc vào method:

- **GET:** thông thường trả representation của tài nguyên được yêu cầu.
- **POST:** có thể trả kết quả xử lý một hành động, phép tính hoặc thao tác không nhất thiết tạo tài nguyên mới.
- **PUT/PATCH:** có thể trả representation sau khi cập nhật.
- **HEAD:** có ý nghĩa thành công tương ứng với GET nhưng response **không chứa body**.

Ví dụ GET một đơn hàng:

~~~http
GET /v1/orders/ORD-742 HTTP/1.1
Host: api.example.com
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-742-v4"
Cache-Control: private, max-age=30

{
  "id": "ORD-742",
  "status": "paid",
  "total": 350000
}
~~~

Server đã cung cấp representation hiện tại của đơn hàng. Client đọc **Content-Type** để parse body và có thể dùng **ETag** cho lần truy xuất hoặc cập nhật có điều kiện sau này.

Một ví dụ khác là POST để **tính toán và trả kết quả tức thời**, không tạo một tài nguyên mới:

~~~http
POST /v1/shipping/quotes HTTP/1.1
Host: api.example.com
Content-Type: application/json

{"postalCode":"700000","weightKg":2.5}

HTTP/1.1 200 OK
Content-Type: application/json

{"fee":32000,"currency":"VND","estimatedDays":2}
~~~

Vì thao tác tính phí đã kết thúc và API trả kết quả, **200** hợp lý. Không phải mọi POST đều phải trả **201**. Điều kiện quyết định là **kết quả thực sự**, không chỉ method.

**Lưu ý về body:** 200 thường đi cùng body, nhưng **không thể dùng việc có body làm định nghĩa của 200**. HEAD là ngoại lệ rõ ràng; một phản hồi 200 cũng có thể mang nội dung độ dài bằng 0 theo ngữ nghĩa phù hợp. Nếu chủ đích của API là xác nhận thao tác đã xong và hoàn toàn không trả response content, **204** thường diễn đạt ý đó rõ hơn.

## 4. 201 Created — Tài nguyên mới đã được tạo thành công

**201 Created** cho biết request đã được thực hiện thành công **và đã tạo ra một hoặc nhiều tài nguyên mới**. Đây là lời cam kết mạnh hơn 202: tài nguyên được nói đến **đã tồn tại** ở thời điểm server trả response.

Ví dụ client tạo đơn hàng:

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.com
Content-Type: application/json
Accept: application/json

{
  "customerId": "CUS-81",
  "items": [{"sku":"BK-01","quantity":2}]
}

HTTP/1.1 201 Created
Location: /v1/orders/ORD-743
Content-Type: application/json

{
  "id": "ORD-743",
  "status": "new",
  "items": [{"sku":"BK-01","quantity":2}]
}
~~~

Client có thể lưu ID và URI trả về để theo dõi đơn hàng. **Location** là header quan trọng: khi có, nó xác định tài nguyên chính được tạo; nếu không có, định danh tài nguyên chính theo ngữ nghĩa của chuẩn có thể là URI đích của request. Trong thực hành thiết kế API tạo tài nguyên, **nên trả Location khi có URI mới riêng biệt**, giúp bên gọi tích hợp dễ dàng.

Không bắt buộc phải có body trong một phản hồi **201**. Ví dụ sau **vẫn là 201**, không phải 204:

~~~http
HTTP/1.1 201 Created
Location: /v1/orders/ORD-744
~~~

### 201 không chỉ dành cho POST

**PUT** đôi khi tạo tài nguyên tại URI mà client đã chọn. Nếu URI trước đó chưa có tài nguyên và PUT thành công tạo mới, server trả **201**:

~~~http
PUT /v1/preferences/CUS-81 HTTP/1.1
Host: api.example.com
Content-Type: application/json

{"emailNotifications":true}

HTTP/1.1 201 Created
Location: /v1/preferences/CUS-81
~~~

Ngược lại, nếu PUT **thay thế/cập nhật tài nguyên đã tồn tại** thành công, phản hồi thường là **200** (có representation) hoặc **204** (không trả nội dung). Cùng một method có thể dẫn đến mã khác nhau tùy **tài nguyên đã tồn tại hay mới được tạo**.

### Một nhầm lẫn trong hệ thống nghiệp vụ

Tạo một đơn hàng với trạng thái **new**, **pending_payment** hoặc **awaiting_fulfillment** vẫn có thể trả **201** nếu **bản ghi đơn hàng đã được tạo**. Những trạng thái nghiệp vụ đó không có nghĩa request HTTP còn đang xử lý.

Ngược lại, nếu server chỉ đưa **yêu cầu tạo đơn hàng** vào hàng đợi và **chưa tạo bản ghi đơn hàng**, **202** phản ánh trạng thái tiếp nhận chính xác hơn. Cần phân biệt:

- **Hoàn tất tạo tài nguyên đơn hàng** và đơn hàng còn chờ các bước nghiệp vụ sau đó → **201**.
- **Chỉ tiếp nhận công việc để tạo tài nguyên sau này** → **202**.

## 5. 202 Accepted — Đã tiếp nhận nhưng kết quả cuối chưa xác định

**202 Accepted** nói rằng server đã nhận request để xử lý nhưng công việc **chưa hoàn tất**, thậm chí có thể **chưa bắt đầu**. Sau đó, tác vụ có thể **thành công hoặc thất bại**. HTTP không tự động gửi phản hồi cuối cùng bổ sung cho request đã nhận 202.

Ví dụ gửi yêu cầu nhập 50.000 sản phẩm:

~~~http
POST /v1/product-imports HTTP/1.1
Host: api.example.com
Content-Type: application/json

{"sourceUri":"s3://imports.example.com/catalog-2026-11.csv"}

HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /v1/operations/IMP-91

{
  "operationId": "IMP-91",
  "state": "queued",
  "statusUrl": "/v1/operations/IMP-91"
}
~~~

Phản hồi này xác nhận **yêu cầu nhập dữ liệu đã được ghi nhận để xử lý**; nó **không** xác nhận tất cả sản phẩm đã được nhập. Trong ví dụ, hợp đồng API quy định **Location** và **statusUrl** trỏ tới tài nguyên theo dõi tác vụ. Đây là **quy ước của API cụ thể**, không có nghĩa chuẩn HTTP bắt buộc mọi phản hồi 202 phải có Location.

Client có thể truy vấn:

~~~http
GET /v1/operations/IMP-91 HTTP/1.1
Host: api.example.com
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json

{
  "operationId": "IMP-91",
  "state": "running",
  "processed": 12000,
  "total": 50000
}
~~~

Ở đây **GET tác vụ trả 200**, vì **lệnh truy vấn trạng thái** đã được xử lý thành công. Trường **state: running** là trạng thái của **tác vụ nghiệp vụ**, không phải dấu hiệu GET phải trả 202. Hai tầng trạng thái không nên trộn lẫn.

Khi tác vụ hoàn tất, cùng endpoint theo dõi có thể trả:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "operationId": "IMP-91",
  "state": "succeeded",
  "processed": 50000,
  "failed": 0,
  "resultUrl": "/v1/import-results/IMP-91"
}
~~~

Hoặc khi thất bại:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "operationId": "IMP-91",
  "state": "failed",
  "error": {
    "code": "SOURCE_UNAVAILABLE",
    "message": "The import source could not be accessed."
  }
}
~~~

**Vì sao trạng thái tác vụ failed vẫn có thể đi với HTTP 200?** Bởi request **GET /operations/IMP-91** đã thành công trong việc trả về trạng thái. **HTTP status của lần đọc** và **business status của công việc đang được đọc** là hai điều khác nhau. Nếu chính lần GET đó gặp lỗi, server mới cần trả mã lỗi HTTP phù hợp.

### Hợp đồng 202 cần mô tả những gì?

Để một API bất đồng bộ sử dụng được, nên quy định rõ:

1. **Điều kiện tiếp nhận:** request được kiểm tra tới đâu trước khi trả 202; các lỗi đầu vào nào trả ngay **400/422/409**.
2. **Cách theo dõi:** URI trạng thái, phương thức truy vấn, các trạng thái như **queued**, **running**, **succeeded**, **failed**, **cancelled**.
3. **Cách nhận kết quả:** URI kết quả, webhook/callback nếu dùng, hoặc trường mô tả kết quả khi hoàn tất.
4. **Độ bền và vòng đời:** trạng thái tác vụ tồn tại trong bao lâu, cách xử lý tác vụ bị mất/hết hạn và thời hạn chờ tối đa.
5. **An toàn khi gửi lại:** request trùng có tạo tác vụ mới không, có dùng **Idempotency-Key** hay định danh nghiệp vụ để chống lặp không.
6. **Nhịp truy vấn:** client cần áp dụng polling có giới hạn và backoff để tránh tạo tải không cần thiết.

**202 không có nghĩa “server chắc chắn sẽ thực hiện thành công”.** Nếu không có đường theo dõi kết quả, bên gọi khó biết công việc đã hoàn tất hay bị lỗi.

## 6. 204 No Content — Đã xong và cố ý không trả nội dung

**204 No Content** xác nhận server đã đáp ứng thành công request và **không có response content**. Đây là lựa chọn phổ biến khi client chỉ cần biết thao tác thành công.

Ví dụ cập nhật trạng thái đơn hàng:

~~~http
PATCH /v1/orders/ORD-743 HTTP/1.1
Host: api.example.com
Content-Type: application/json

{"note":"Deliver during business hours"}

HTTP/1.1 204 No Content
ETag: "order-743-v5"
~~~

Tài nguyên đã được cập nhật và server không gửi lại JSON. Header **ETag**, nếu được hỗ trợ, có thể cung cấp thông tin về phiên bản biểu diễn sau cập nhật.

Ví dụ DELETE:

~~~http
DELETE /v1/orders/ORD-743 HTTP/1.1
Host: api.example.com

HTTP/1.1 204 No Content
~~~

**204 không có nghĩa server bắt buộc phải xóa vật lý bản ghi.** Hợp đồng nghiệp vụ có thể dùng xóa mềm hoặc ẩn tài nguyên; điều mà 204 nói chắc chắn là **request đã thành công và không có nội dung phản hồi**. Nếu xóa chỉ được đưa vào hàng đợi và chưa hoàn tất theo ý nghĩa API, **202** có thể phù hợp hơn.

### Quy tắc kỹ thuật quan trọng

- Response **204 không được chứa message body**. Không gửi JSON rỗng **{}**, chuỗi **null** hay thông điệp **{"success":true}** trong body.
- Không dùng **Content-Length** để khai báo độ dài body cho 204; theo chuẩn HTTP, server **không được** gửi trường này trong 204.
- **Content-Type: application/json** thường không có ý nghĩa khi không có representation để parse; client không nên gọi hàm giải mã JSON trên phản hồi 204.
- **204 vẫn có thể chứa response headers** hữu ích, như **ETag** hoặc **Cache-Control**, tùy ngữ nghĩa.

Nếu muốn trả trạng thái hoặc representation sau thao tác, dùng **200** kèm body sẽ rõ ràng hơn. **204** cũng khác **205 Reset Content**: 205 mang ngữ nghĩa yêu cầu user agent đặt lại giao diện nhập liệu, không chỉ báo thiếu nội dung.

## 7. Một hệ thống đơn hàng, bốn kết quả khác nhau

Đặt bài toán: một nền tảng bán hàng tích hợp với hệ thống kho. Cùng nhóm API đơn hàng nhưng mỗi thao tác có điểm hoàn tất khác nhau.

| Yêu cầu nghiệp vụ | Mức hoàn tất ở thời điểm trả response | Mã nên dùng | Client làm gì tiếp? |
| --- | --- | --- | --- |
| GET /v1/orders/ORD-742 | Đã đọc và có representation đơn hàng | **200** | Parse JSON; có thể lưu ETag |
| POST /v1/orders | Đã tạo bản ghi đơn hàng mới | **201** | Lưu ID/Location; có thể GET đơn hàng |
| POST /v1/large-order-imports | Mới nhận công việc nhập hàng loạt để xử lý sau | **202** | Theo dõi URI tác vụ đến khi có kết quả |
| PATCH /v1/orders/ORD-742 | Đã cập nhật ghi chú, không cần trả lại đơn hàng | **204** | Xác nhận thành công; không parse body |

### Cùng một thao tác cập nhật có thể trả 200 hoặc 204

Giả sử PATCH được hỗ trợ hai chế độ theo hợp đồng:

**Trả representation cập nhật:**

~~~http
PATCH /v1/orders/ORD-742 HTTP/1.1
Host: api.example.com
Content-Type: application/json
Prefer: return=representation

{"note":"Leave at reception"}

HTTP/1.1 200 OK
Preference-Applied: return=representation
Content-Type: application/json

{"id":"ORD-742","status":"paid","note":"Leave at reception"}
~~~

**Chỉ xác nhận cập nhật thành công:**

~~~http
PATCH /v1/orders/ORD-742 HTTP/1.1
Host: api.example.com
Content-Type: application/json
Prefer: return=minimal

{"note":"Leave at reception"}

HTTP/1.1 204 No Content
Preference-Applied: return=minimal
~~~

Ở đây **Prefer: return=representation** và **Prefer: return=minimal** là cơ chế tùy chọn trong HTTP (RFC 7240); client và server **phải cùng hỗ trợ** nếu muốn áp dụng. API cũng có thể chọn một kiểu phản hồi cố định. Điều quan trọng là **status và body phải khớp**, được tài liệu hóa ổn định để client dựa vào.

### Vì sao không đổi 201 thành 202 chỉ vì đơn hàng còn chờ giao?

Hãy tách hai ranh giới:

1. **Request tạo đơn hàng:** đã tạo bản ghi mới thành công → **201**.
2. **Quy trình giao hàng:** đơn hàng có thể ở trạng thái **waiting_for_pickup** nhiều giờ sau đó.

Quy trình nghiệp vụ chưa kết thúc không tự động khiến request HTTP trở thành **202**. Chỉ dùng 202 khi **chính công việc mà request giao cho server** vẫn chưa hoàn tất theo hợp đồng, và server hiện chỉ xác nhận **đã tiếp nhận**.

## 8. Kết hợp method và trạng thái tài nguyên

Method cho biết mục đích request; status code cho biết server thực sự đã làm được gì. Vì vậy không thể gán một mã 2xx cố định cho mỗi method.

| Method và tình huống | Mã phổ biến | Giải thích |
| --- | --- | --- |
| **GET** lấy representation có sẵn | **200** | Request đọc hoàn tất; trả dữ liệu |
| **HEAD** truy vấn metadata thành công | **200** | Giống ngữ nghĩa GET nhưng không trả body |
| **POST** tính phí, tìm kiếm có body hoặc chạy hành động trả kết quả ngay | **200** | Đã hoàn tất và trả kết quả; không nhất thiết tạo tài nguyên |
| **POST** tạo bản ghi mới | **201** | Tài nguyên đã được tạo |
| **POST** nhận công việc chạy sau | **202** | Chưa hoàn tất công việc |
| **PUT** vào URI chưa có, tạo tài nguyên mới | **201** | Tạo tài nguyên tại URI đã chỉ định |
| **PUT** cập nhật tài nguyên đã có, trả representation | **200** | Cập nhật hoàn tất và có body |
| **PUT** cập nhật tài nguyên đã có, không trả nội dung | **204** | Cập nhật hoàn tất và không có body |
| **PATCH** cập nhật, trả representation | **200** | Client có thể dùng kết quả ngay |
| **PATCH** cập nhật, không trả nội dung | **204** | Client chỉ nhận xác nhận thành công |
| **DELETE** đã thực hiện xóa, không có body | **204** | Thành công, không có nội dung phản hồi |
| **DELETE** trả kết quả mô tả việc xóa | **200** | Thành công và trả representation kết quả |
| **DELETE** được nhận để thực hiện bất đồng bộ | **202** | Chưa hoàn tất thao tác xóa theo hợp đồng |

Bảng này nêu các trường hợp thường gặp, **không thay thế việc xem xét chuẩn HTTP, điều kiện tiền đề, lỗi và đặc điểm tài nguyên**. Ví dụ, PUT có điều kiện với **If-Match** thất bại có thể nhận **412 Precondition Failed**, không phải 2xx.

## 9. Những sai lầm khiến hệ thống tích hợp hiểu sai

### Sai lầm 1: Mọi response thành công đều trả 200

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"id":"ORD-743","created":true}
~~~

Response này có thể đọc được, nhưng nếu endpoint thực sự vừa **tạo tài nguyên**, **201 + Location** diễn đạt rõ hơn và giúp các client/gateway nhận biết ngữ nghĩa tạo mới. Không nên coi 200, 201, 202, 204 chỉ là bốn kiểu trình bày dữ liệu tương đương.

### Sai lầm 2: Nhận job vào hàng đợi nhưng trả 201 cho kết quả chưa được tạo

~~~http
HTTP/1.1 201 Created
Content-Type: application/json

{"reportId":null,"state":"queued"}
~~~

Nếu **báo cáo chưa tồn tại** và request mới được chấp nhận để tạo báo cáo, **202** phù hợp hơn. Tuy nhiên, nếu API thực sự đã tạo một **tài nguyên job** ngay lập tức, 201 có thể mô tả việc tạo job. Cần xác định chính xác tài nguyên mà endpoint cam kết tạo, rồi thiết kế trạng thái và URI một cách nhất quán. Đừng dùng 201 khiến client hiểu nhầm **báo cáo cuối đã sẵn sàng** khi nó chưa có.

### Sai lầm 3: Trả 202 nhưng không cho client biết kết quả cuối

Client cần một đường để biết tác vụ **succeeded/failed**. Nếu chỉ trả **{"accepted":true}** và không quy định URI trạng thái, webhook hoặc callback, hệ thống gọi sẽ không có cách đáng tin cậy để hoàn thành quy trình.

### Sai lầm 4: Trả 204 nhưng vẫn gửi JSON

~~~http
HTTP/1.1 204 No Content
Content-Type: application/json

{"success":true}
~~~

Đây là ví dụ **sai**: 204 không cho phép response body. Nếu muốn gửi JSON, chọn **200** với body tương ứng; nếu không cần body, trả 204 và bỏ phần JSON.

### Sai lầm 5: Dùng 200 để che lỗi thực sự

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"success":false,"error":"INVALID_QUANTITY"}
~~~

Nếu request bị từ chối vì số lượng không hợp lệ, cần một status lỗi thích hợp, chẳng hạn **422 Unprocessable Content** theo quy ước API. Trả 200 khiến monitoring và client HTTP hiểu request đã thành công. Phân biệt với trường hợp **GET thông tin tác vụ** trả 200 và body nói tác vụ trước đó **failed**: lần GET đó vẫn thực hiện thành công.

## 10. Retry, tính idempotent và tính đúng đắn của hệ thống

Việc chọn giữa **201** và **202** ảnh hưởng trực tiếp đến cách client xác nhận kết quả và xử lý khi kết nối gặp sự cố.

### Khi không nhận được phản hồi, không suy diễn request thất bại

Giả sử client gửi **POST /orders**, server đã tạo đơn và chuẩn bị trả **201**, nhưng kết nối bị cắt. Client chỉ thấy timeout. Nếu gửi POST lại ngay, có thể tạo **hai** đơn hàng.

Một phương án là hỗ trợ **Idempotency-Key** theo hợp đồng riêng của API:

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.com
Content-Type: application/json
Idempotency-Key: 9d6a1fe2-6c12-4d92-965d-774693ff4d3d

{"customerId":"CUS-81","items":[{"sku":"BK-01","quantity":2}]}
~~~

Server lưu quan hệ giữa khóa và kết quả xử lý trong khoảng thời gian được công bố, kiểm tra cùng khóa có đi với cùng payload hay không và tránh tạo trùng nếu client gửi lại. **Idempotency-Key** trong ví dụ là một cơ chế cần được cả hai phía thỏa thuận, **không tự động có ở mọi API HTTP**.

Với tác vụ **202**, retry khi mất phản hồi cũng có thể tạo **hai job** nếu server không có cơ chế nhận diện trùng. API nên định nghĩa cách truy vấn theo request ID hoặc idempotency key.

### Một số quy tắc thực hành

- **GET** thường có tính idempotent theo ngữ nghĩa method, nhưng vẫn cần tuân thủ timeout, cache và giới hạn lưu lượng.
- **PUT** có tính idempotent theo định nghĩa method; gửi lại cùng thao tác có cùng hiệu ứng mong muốn trên tài nguyên, dù response code giữa lần đầu tạo (**201**) và lần sau cập nhật (**200/204**) có thể khác.
- **POST** mặc định không có bảo đảm idempotent; cần cơ chế chống lặp cho những thao tác có thể gây tác dụng phụ như tạo đơn, thanh toán hoặc xếp tác vụ.
- **202** không phải chỉ dẫn “hãy gửi lại POST để kiểm tra tiến độ”; client cần dùng **endpoint trạng thái** hoặc cơ chế do API công bố.
- **204** là xác nhận thành công ngay tại thời điểm phản hồi; client không cần chờ thêm JSON. Nếu phải đọc bản ghi cập nhật, gửi **GET** theo URI đã biết hoặc dùng cách trả **200** theo hợp đồng.

Với các lỗi tạm thời như **503/504**, retry nên có giới hạn, backoff và jitter; đặc biệt với POST, cần xác minh kết quả hoặc chống trùng trước khi gửi lại. Status 2xx chỉ phản ánh phần request đã đi đến kết quả như mô tả, không loại bỏ nhu cầu thiết kế an toàn cho tình huống **không nhận được response**.

## 11. Mô tả hợp đồng response rõ ràng

Một API nên tài liệu hóa status **theo từng operation và từng kết quả**, thay vì ghi chung “2xx = success”. Ví dụ minh họa một phần tài liệu OpenAPI:

~~~yaml
paths:
  /v1/orders:
    post:
      summary: Create a new order
      responses:
        '201':
          description: Order created
          headers:
            Location:
              description: URI of the newly created order
              schema:
                type: string
          content:
            application/json:
              schema:
                type: object
                properties:
                  id:
                    type: string
                  status:
                    type: string
        '400':
          description: Invalid request syntax
        '409':
          description: Conflict with existing order state

  /v1/orders/{orderId}:
    patch:
      summary: Update an existing order without returning a body
      parameters:
        - name: orderId
          in: path
          required: true
          schema:
            type: string
      responses:
        '204':
          description: Order updated; no response content
        '404':
          description: Order not found

  /v1/product-imports:
    post:
      summary: Queue a product import
      responses:
        '202':
          description: Import accepted; poll the operation status URL
          content:
            application/json:
              schema:
                type: object
                properties:
                  operationId:
                    type: string
                  statusUrl:
                    type: string
~~~

Trong tài liệu chính thức, cần bổ sung **requestBody**, định nghĩa schema đầy đủ, authentication, lỗi và ví dụ theo chuẩn OpenAPI mà dự án sử dụng. Điểm cần chú ý: phản hồi **204** không định nghĩa **content**, trong khi **201** và **202** thể hiện đúng dữ liệu mà client cần để tiếp tục quy trình.

### Checklist trước khi triển khai

1. Có phân biệt rõ **tạo tài nguyên hoàn tất (201)** với **mới nhận yêu cầu để xử lý (202)** không?
2. Khi tạo mới, client có nhận được **URI/ID tài nguyên** ở vị trí được quy định rõ không?
3. Khi trả 202, client có cách nhận biết **đang chạy**, **thành công**, **thất bại** và truy xuất **kết quả cuối** không?
4. Khi trả 204, server có thật sự **không gửi body**, và client có xử lý response rỗng đúng cách không?
5. Khi trả 200, body có đúng **schema và Content-Type** mà hợp đồng mô tả không?
6. Khi response bị mất do timeout, client có cơ chế **kiểm tra trạng thái/chống gửi trùng** trước khi retry các thao tác có tác dụng phụ không?

## 12. Bài tập tình huống

**Tình huống A:** Client POST tạo khách hàng. Server đã ghi thành công khách hàng **CUS-99** và trả URI **/v1/customers/CUS-99**, nhưng không cần trả JSON. Chọn mã nào?

**Tình huống B:** Client POST khởi tạo báo cáo tháng. Server chỉ ghi yêu cầu vào hàng đợi; báo cáo có thể mất 10 phút và có thể thất bại. Chọn mã nào? Cần cung cấp thông tin gì?

**Tình huống C:** Client PATCH thay đổi tên hiển thị và server trả lại object đã cập nhật. Chọn mã nào?

**Tình huống D:** Client DELETE một tài nguyên thành công, API chỉ cần xác nhận, không trả body. Chọn mã nào?

**Tình huống E:** Client GET trạng thái job, truy vấn thành công và thấy trường **state = failed**. Mã HTTP của **lần GET** nên là gì?

**Đáp án và lý do:**

- **A — 201 Created:** tài nguyên khách hàng đã tạo; body là tùy chọn, URI nên ở **Location**.
- **B — 202 Accepted:** công việc chưa xong; cần cung cấp cách theo dõi kết quả, trạng thái lỗi và hướng dẫn kiểm tra tiến độ.
- **C — 200 OK:** cập nhật hoàn tất và trả representation.
- **D — 204 No Content:** thao tác hoàn tất, cố ý không trả response content.
- **E — 200 OK:** GET trạng thái đã thành công; **failed** là trạng thái của job trước đó, được thể hiện trong body.

---

**Ghi nhớ:** Chọn **200** khi request thành công và trả kết quả theo ngữ nghĩa method; **201** khi đã tạo tài nguyên mới; **202** khi mới tiếp nhận công việc chưa hoàn tất; **204** khi đã hoàn tất nhưng không có nội dung phản hồi. Xác định đúng **ranh giới hoàn tất** và mô tả rõ **status + headers + body** giúp hai hệ thống tích hợp hiểu cùng một hợp đồng, xử lý an toàn và dễ vận hành.
