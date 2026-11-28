# Ngữ nghĩa phương thức và các tác dụng phụ mà phía gọi quan sát được

## 1. HTTP method không chỉ là một động từ trước URL

Một ứng dụng bán hàng gọi API để đọc sản phẩm, tạo đơn, thay đổi số lượng, hủy đơn hoặc thanh toán. Trong các tình huống này, **HTTP method** thể hiện một phần ý định của request và thiết lập những kỳ vọng chung giữa client, server, proxy, cache, trình thu thập dữ liệu và thư viện HTTP.

Ví dụ:

```http
GET /v1/orders/ORD-1042 HTTP/1.1
Host: api.shop.example
Authorization: Bearer <access-token>
```

```http
DELETE /v1/orders/ORD-1042 HTTP/1.1
Host: api.shop.example
Authorization: Bearer <access-token>
```

Hai request cùng trỏ đến một URI nhưng **khác ý nghĩa**. Request đầu mong đọc thông tin, không yêu cầu xóa đơn. Request sau yêu cầu một thay đổi trạng thái theo hợp đồng. Nếu server dùng `GET` để thực hiện hành động xóa, không chỉ tên endpoint bị sai: client, browser prefetch, cache, crawler hoặc công cụ kiểm tra link có thể vô tình kích hoạt hành động không mong muốn.

Trong chương **Ngữ nghĩa phương thức HTTP và thao tác tài nguyên** thuộc `INTEGRATION_API_FUNDAMENTALS`, bài này đi vào sự khác nhau giữa **hành động mà client yêu cầu**, **hệ quả phụ của việc xử lý**, và **những thay đổi mà bên gọi hoặc các hệ thống liên quan có thể quan sát được**. Phân biệt chúng là điều kiện để thiết kế API như một **hợp đồng tích hợp** an toàn, đáng tin cậy, tương thích và có hiệu năng phù hợp.

### 1.1. Bốn câu hỏi cần hỏi trước khi chọn method

1. Client đang **đọc trạng thái** hay **yêu cầu tạo/thay đổi/xóa** tài nguyên?
2. Nếu gửi **cùng request hai hoặc nhiều lần**, hiệu ứng được yêu cầu cuối cùng có khác một lần không?
3. Có **tác động nghiệp vụ hoặc tín hiệu bên ngoài** nào xuất hiện ngoài response, như trừ tiền, gửi email, tạo event hoặc gọi webhook?
4. Nếu response bị mất, phía gọi có thể xác định **server đã thực hiện tới đâu** trước khi quyết định retry không?

HTTP có những quy tắc chung giúp trả lời một phần câu hỏi, nhưng hợp đồng API vẫn phải mô tả dữ liệu, quyền, phiên bản tài nguyên, lỗi và những tác động nghiệp vụ cụ thể.

## 2. Ba khái niệm lõi: safe, idempotent và cacheable

Đặc tả HTTP định nghĩa những thuộc tính quan trọng của method.

| Thuộc tính | Cách hiểu đúng | Không được nhầm với |
| --- | --- | --- |
| **Safe (an toàn về ngữ nghĩa thao tác)** | Client **không yêu cầu và không kỳ vọng** gây thay đổi trạng thái ở origin server như mục đích của method. | Không gây bất kỳ hoạt động ghi/log/cache nào, hoặc “an toàn bảo mật tuyệt đối”. |
| **Idempotent (lũy đẳng)** | **Hiệu ứng dự định** của nhiều request giống hệt nhau lên server tương đương một request. | Response giống hệt, chỉ chạy handler đúng một lần, không sinh audit log, không cần phân quyền. |
| **Cacheable (có thể cache)** | Giao thức và các điều kiện liên quan cho phép lưu và tái sử dụng response. | Mọi response của method đó đều được cache, hoặc cache luôn đúng với dữ liệu nhạy cảm. |

### 2.1. Safe liên quan đến điều client yêu cầu

Theo ngữ nghĩa HTTP, những hành động như đọc dữ liệu không được yêu cầu tạo ra sự thay đổi trạng thái nghiệp vụ ở origin server. Tuy vậy, một lần `GET` vẫn có thể khiến server **ghi access log, cập nhật bộ đếm giám sát, tăng cache hit count hoặc làm nóng cache**. Những việc đó là **hệ quả ngẫu nhiên/phụ trợ** của xử lý request, không phải thao tác nghiệp vụ mà client đã yêu cầu.

Vì vậy, câu “GET là safe” không có nghĩa “sau GET, không một bit nào trên server thay đổi”. Nó có nghĩa caller không phải chịu trách nhiệm vì vô tình kích hoạt một **hành động thay đổi trạng thái được API thiết kế thành mục đích của GET**.

### 2.2. Idempotent nói về hiệu ứng dự định, không về số lần chạy

Ví dụ `PUT /v1/carts/C-42/items/SKU-01` với `{"quantity":2}` có thể được gửi hai lần. Nếu mỗi lần server **đặt** số lượng về 2, trạng thái cuối của mặt hàng trong giỏ vẫn là 2.

Ngược lại, `POST /v1/carts/C-42/items/SKU-01/increments` với `{"delta":2}` có thể được định nghĩa là **cộng thêm 2**. Gửi hai lần thì số lượng tăng 4, nên hành động đó không idempotent.

Một method idempotent vẫn có thể:

- trả `201` ở lần đầu và `200`/`204` ở lần sau;
- cập nhật log, metrics hoặc lịch sử audit mỗi lần nhận request;
- tạo các phiên xử lý nội bộ có thời gian khác nhau;
- gặp lỗi quyền, lỗi mạng hoặc xung đột bất chấp tính lũy đẳng của **hiệu ứng dự định**.

**Idempotent không có nghĩa “exactly once execution”**. Đặc biệt, các side effect bên ngoài như gọi cổng thanh toán hoặc gửi email phải được thiết kế độc lập để không bị nhân đôi ngoài ý muốn.

### 2.3. Cacheability là hợp đồng sử dụng lại response

Response cho `GET` và `HEAD` thường là ứng viên tự nhiên để cache khi điều kiện HTTP cho phép. HTTP cũng cho phép cache một số response `POST` trong điều kiện cụ thể, chẳng hạn có freshness tường minh và định danh response phù hợp; thực tế hỗ trợ thường hạn chế.

Một response có `Cache-Control: no-store` không được cache lưu trữ theo chỉ thị này; `no-cache` thường cho phép lưu nhưng phải xác thực lại trước khi dùng. Tính cacheable **khác** với safe hoặc idempotent: `PUT` có tính idempotent nhưng không có nghĩa response của PUT được cache như GET.

## 3. Bảng tổng quan về ngữ nghĩa các HTTP method

| Method | Safe? | Idempotent? | Mục đích thường gặp | Ghi chú về side effect |
| --- | --- | --- | --- | --- |
| **GET** | Có | Có | Lấy representation hiện tại của tài nguyên. | Không dùng để kích hoạt tạo đơn, thanh toán, hủy tài nguyên hoặc thay đổi trạng thái theo yêu cầu. |
| **HEAD** | Có | Có | Nhận metadata tương ứng với GET nhưng không nhận content. | Không yêu cầu thay đổi nghiệp vụ; không có response content. |
| **OPTIONS** | Có | Có | Hỏi lựa chọn giao tiếp/khả năng cho tài nguyên hoặc server. | Có thể dùng trong CORS preflight; không phải lệnh ghi tài nguyên. |
| **TRACE** | Có | Có | Kiểm tra đường đi request theo ngữ nghĩa chẩn đoán của HTTP. | Nhiều hệ thống vô hiệu hóa vì rủi ro bảo mật; không phải method quản lý nghiệp vụ. |
| **PUT** | Không | Có | Tạo hoặc thay thế trạng thái của **target resource** theo representation gửi lên. | Có chủ đích thay đổi; hiệu ứng dự định của cùng PUT lặp lại là tương đương. |
| **DELETE** | Không | Có | Yêu cầu xóa liên kết/chức năng được định danh tại URI đích theo hợp đồng. | Có chủ đích thay đổi; không đồng nghĩa “xóa cứng database”. |
| **POST** | Không | Không mặc định | Yêu cầu target resource xử lý representation theo semantics riêng. | Có thể tạo tài nguyên, thực hiện lệnh, khởi chạy job hoặc tác động nghiệp vụ. |
| **PATCH** | Không | Không mặc định | Áp dụng tập thay đổi cho tài nguyên đã định danh. | Có thể idempotent **nếu** nội dung patch và xử lý nghiệp vụ được thiết kế như vậy. |
| **CONNECT** | Không | Không mặc định | Yêu cầu intermediary thiết lập tunnel đến đích. | Không phải phương thức CRUD tài nguyên thông thường. |

Các thuộc tính safe/idempotent trong bảng dựa trên **ngữ nghĩa chuẩn của method**, không bảo đảm mọi server ngoài đời đều triển khai đúng. Một `GET` được code để trừ tiền vẫn có side effect thực tế, nhưng chính endpoint đó đang vi phạm kỳ vọng safe của GET.

**Lưu ý:** `PATCH` được chuẩn hóa trong RFC 5789; bảng nêu thuộc tính mặc định của PATCH, không cấm một thao tác PATCH cụ thể có hành vi lũy đẳng. Về caching, không nên biến bảng method thành luật “mã nào luôn được cache”; cần xét status, header và quy tắc HTTP tương ứng.

## 4. Quan sát “tác dụng phụ” từ đâu?

Trong thiết kế API, *side effect* là một thuật ngữ rộng. Để không tranh luận nhập nhằng, hãy chia hệ quả thành ba tầng:

| Nhóm tác động | Ví dụ | Consumer có cần xem là phần hợp đồng? |
| --- | --- | --- |
| **Hiệu ứng nghiệp vụ được yêu cầu** | Đổi địa chỉ giao hàng, ghi thanh toán, đặt số lượng sản phẩm, hủy đơn. | **Có.** Đây là điều method + target + payload yêu cầu thực hiện. |
| **Hệ quả nghiệp vụ được công bố** | Phát `OrderCreated`, gửi email xác nhận, tạo hóa đơn, gọi webhook, cập nhật số tồn. | **Có khi được cam kết.** Cần nêu rõ thời điểm, số lần, thất bại và độ trễ có thể có. |
| **Hệ quả phụ trợ/ngẫu nhiên** | Access log, trace span, metrics, cache warming, chi phí CPU, lần truy cập được thống kê nội bộ. | Thường **không phải thao tác nghiệp vụ** mà caller yêu cầu; có thể vẫn quan trọng cho quyền riêng tư, audit, hiệu năng hoặc tuân thủ. |

Ví dụ một `GET /v1/products/SKU-01` làm tăng metrics `product_reads_total` là hiện tượng thông thường. Nhưng nếu GET đồng thời **trừ 10.000 VND** từ ví của người dùng vì “phí xem sản phẩm”, việc trừ tiền đã trở thành hiệu ứng nghiệp vụ mà caller quan sát được và **không nên bị ẩn trong một method safe**.

Một `POST /v1/orders` có thể tạo đơn, giữ hàng, gửi sự kiện và trả `201` hoặc `202` theo quy trình. Nếu email xác nhận là yêu cầu nghiệp vụ, server phải làm rõ email được gửi **trước hay sau khi công bố thành công**, gửi lại sau lỗi theo cách nào, và có thể trùng hay không.

### 4.1. “Caller quan sát được” không chỉ là HTTP response

Phía gọi có thể phát hiện hệ quả bằng:

- **Đọc lại tài nguyên:** `GET /orders/{id}` thấy trạng thái thay đổi.
- **Dữ liệu tiền và tồn kho:** số dư giảm, hàng đã giữ, phiên bản tài nguyên đổi.
- **Sự kiện và callback:** subscriber nhận `OrderPaid`, webhook thông báo hoàn thành.
- **Thông báo cho người dùng:** email, SMS, push notification.
- **Kiểm toán và tích hợp khác:** một hệ thống thứ ba ghi nhận giao dịch hoặc phát sinh hóa đơn.
- **Status/headers trong response:** `201 Created`, `Location`, `ETag`, `202 Accepted` và operation ID.

Tác động có thể xuất hiện **sau** khi HTTP response được gửi, hoặc đã hoàn thành **trước** khi client nhận response. Đây là nguyên nhân quan trọng khiến timeout và retry cần được thiết kế cẩn thận.

### 4.2. Sơ đồ minh họa

```mermaid
flowchart LR
    C["Consumer"] -->|"POST /orders"| API["Orders API"]
    API --> DB[("Orders DB")]
    API --> MQ["Event / Queue"]
    MQ --> MAIL["Notification Service"]
    MQ --> INV["Inventory Service"]
    API -->|"201 / 202 + ID"| C
    C -->|"GET /orders/{id}"| API
```

Trạng thái đơn hàng trong database là tài nguyên chính; các event, thông báo và giữ hàng có thể là **hệ quả liên hệ nghiệp vụ**. Không được coi toàn bộ chuỗi trên đã hoàn tất chỉ vì một API trả `202 Accepted`. Phải có hợp đồng về trạng thái cuối cùng và cơ chế phục hồi.

## 5. GET và HEAD: đọc tài nguyên, không ra lệnh thay đổi

### 5.1. GET nên biểu đạt việc lấy representation

Ví dụ đúng tinh thần safe:

```http
GET /v1/orders/ORD-1042 HTTP/1.1
Host: api.shop.example
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-v7"

{"id":"ORD-1042","status":"paid"}
```

Client yêu cầu đọc dữ liệu. Server có thể ghi access log, tính lại cache hoặc tăng metrics nội bộ, nhưng **không coi GET là lệnh** tạo/cập nhật/xóa tài nguyên. Khi nhiều người dùng, proxy hoặc crawler gọi cùng URL, mục đích nghiệp vụ vẫn là đọc.

### 5.2. GET có thể vô tình nguy hiểm nếu bị dùng sai

Một thiết kế sai:

```http
GET /v1/orders/ORD-1042/cancel HTTP/1.1
Host: api.shop.example
```

Nếu server thực sự hủy đơn khi nhận GET, tác động sẽ có thể được kích hoạt bởi trình duyệt xem trước link, crawler, công cụ kiểm tra URL, hệ thống cache/prefetch hoặc người nhấn nhầm. Nó cũng làm sai kỳ vọng của các client tự động retry các request safe.

Thiết kế thay thế cần **thao tác có ngữ nghĩa thay đổi trạng thái** theo domain:

```http
POST /v1/orders/ORD-1042/cancellations HTTP/1.1
Host: api.shop.example
Content-Type: application/json
Idempotency-Key: cancel-ord-1042-attempt-1

{"reason":"customer_request"}
```

Hoặc server có thể mô hình hóa trạng thái tài nguyên và cho phép `PATCH /orders/ORD-1042` với điều kiện version, nếu phù hợp workflow. Chọn cách nào phụ thuộc contract; **điểm mấu chốt là không dùng GET làm lệnh hủy**.

Một trang có đường link `GET /unsubscribe?token=...` cũng có thể bị hệ thống quét link trong email truy cập trước người nhận. Với hành động có tác động thật, nên sử dụng một bước **xác nhận** qua thao tác không-safe phù hợp, đồng thời bảo vệ token và chống yêu cầu giả mạo.

### 5.3. HEAD là GET không truyền nội dung response

Với `HEAD`, server xử lý tương tự GET về mặt ý nghĩa đọc tài nguyên nhưng **không gửi response content**. Ví dụ:

```http
HEAD /v1/reports/R-91 HTTP/1.1
Host: reports.example.org
```

```http
HTTP/1.1 200 OK
ETag: "report-v3"
Content-Type: application/pdf
Content-Length: 128000
```

`Content-Length` trong HEAD có thể mô tả kích thước content mà GET tương ứng sẽ gửi (nếu được cung cấp theo quy tắc HTTP), **không có nghĩa HEAD gửi 128.000 byte body**. HEAD là safe và idempotent; không nên dùng nó để ngầm “khởi chạy render báo cáo”.

### 5.4. Cache và GET không làm thay đổi tính safe

```http
GET /v1/products/SKU-01 HTTP/1.1
Host: api.shop.example
If-None-Match: "product-v4"
```

Server có thể trả `304 Not Modified` không có body nếu điều kiện revalidation thỏa. Kết quả này vẫn là **đọc/kiểm tra representation**, không phải cập nhật dữ liệu nghiệp vụ. Cache có thể cập nhật metadata của mình; đó không phải lý do gọi GET là method không-safe.

## 6. POST: giao việc cho tài nguyên đích và làm rõ tác động

POST yêu cầu target resource **xử lý representation** theo semantics do tài nguyên đó công bố. Nó thường được dùng để tạo resource trong collection, thực hiện một hành động nghiệp vụ hoặc khởi chạy tác vụ lâu.

### 6.1. Tạo đơn với server-assigned ID

```http
POST /v1/orders HTTP/1.1
Host: api.shop.example
Authorization: Bearer <access-token>
Content-Type: application/json

{
  "externalOrderId": "WEB-1042",
  "items": [{"sku":"SKU-01","quantity":2}]
}
```

```http
HTTP/1.1 201 Created
Location: /v1/orders/ORD-1042
Content-Type: application/json

{"id":"ORD-1042","status":"created"}
```

**Hiệu ứng dự định:** tạo một tài nguyên đơn hàng. Những hệ quả được công bố có thể gồm phát event, giữ hàng hoặc gửi thông báo. Nếu gửi **cùng POST thêm lần nữa** mà không có hợp đồng chống trùng, server có thể tạo một đơn mới. POST **không được HTTP định nghĩa là idempotent theo mặc định**.

Việc sử dụng `201 Created` cần tương ứng với việc tài nguyên đã được tạo; `Location` có thể cung cấp URI tài nguyên được tạo. Không nên trả `201` nếu server chỉ nhận công việc vào hàng đợi nhưng chưa tạo resource như contract mô tả.

### 6.2. Tác vụ bất đồng bộ và 202 Accepted

```http
POST /v1/report-jobs HTTP/1.1
Host: reports.example.org
Content-Type: application/json

{"month":"2026-10"}
```

```http
HTTP/1.1 202 Accepted
Location: /v1/report-jobs/JOB-17
Content-Type: application/json

{"jobId":"JOB-17","status":"queued"}
```

`202 Accepted` chỉ nói request **đã được chấp nhận để xử lý**, không nói báo cáo sẽ hoàn thành. Caller cần một tài nguyên trạng thái như `GET /v1/report-jobs/JOB-17` hoặc cơ chế callback đã công bố. Mã `200` khi GET job chỉ thể hiện lần đọc thành công; body `{"status":"failed"}` vẫn có thể mô tả **công việc đã thất bại**.

### 6.3. Tác động nhạy cảm không được che trong response thành công giả

Một endpoint `POST /v1/payments` cần ghi rõ thao tác **authorize**, **capture** hay **refund** vì mỗi việc có hệ quả tài chính khác nhau. Không nên chỉ đặt một `POST /do` rồi buộc consumer dự đoán hiệu ứng từ JSON tùy ý. Với tiền, số lần thực hiện phải được kiểm soát ở lớp nghiệp vụ; HTTP `200`/ `201` hoặc một idempotency key không được thực thi đúng chưa đủ.

## 7. PUT: thay thế trạng thái đích và ý nghĩa của idempotency

PUT yêu cầu tạo hoặc thay thế **trạng thái của target resource** bằng representation gửi lên, theo các quy tắc phù hợp với resource và media type. Client biết URI đích:

```http
PUT /v1/carts/C-42/items/SKU-01 HTTP/1.1
Host: api.shop.example
Content-Type: application/json

{"quantity":2}
```

Hai lần gửi đúng request này, trong điều kiện không có thay đổi cạnh tranh từ bên khác, đều thể hiện **ý định đặt số lượng ở giá trị 2**. Server có thể trả `201 Created` khi item mới được tạo, hoặc `200 OK`/`204 No Content` khi thay thế/cập nhật resource đã có theo ngữ nghĩa PUT.

### 7.1. Ví dụ sai: PUT nhưng lại cộng dồn

```http
PUT /v1/carts/C-42/items/SKU-01 HTTP/1.1
Content-Type: application/json

{"incrementBy":2}
```

Nếu server diễn giải là **tăng thêm 2** mỗi lần, cùng request lặp sẽ làm tăng 4, 6... Đây **không phải** hiệu ứng dự định idempotent mà client và HTTP infrastructure trông đợi từ PUT. Nên dùng representation trạng thái đích `{"quantity":2}`, hoặc thiết kế operation riêng và chống lặp như một lệnh có hiệu ứng tích lũy.

### 7.2. PUT không có nghĩa tự động được phép upsert

HTTP hỗ trợ semantics tạo tại URI cụ thể qua PUT, nhưng server có quyền từ chối thao tác theo quy tắc của resource. Với tài nguyên chỉ được tạo sau khi kiểm tra nghiệp vụ, API có thể yêu cầu POST tạo và dùng PUT chỉ để thay thế một representation đã tồn tại.

Khi muốn **chỉ tạo nếu chưa tồn tại**, client có thể dùng:

```http
PUT /v1/external-documents/DOC-19 HTTP/1.1
Host: documents.example.org
If-None-Match: *
Content-Type: application/json

{"title":"Báo cáo tháng 10"}
```

Nếu resource đã có representation hiện tại, điều kiện không thỏa và server có thể trả `412 Precondition Failed`. Khi muốn chỉ ghi nếu phiên bản chưa thay đổi, dùng `If-Match` với validator thích hợp. **Precondition và phân quyền là hai việc khác nhau**: một precondition thỏa không cấp quyền ghi cho caller.

### 7.3. Idempotency của PUT không bảo đảm side effect tùy ý

Nếu một PUT bị cài thêm “mỗi lần nhận request đều gửi một email xác nhận và cộng điểm thưởng”, hiệu ứng phụ nghiệp vụ đó có thể bị lặp. Phải quyết định email/điểm thưởng gắn với **sự chuyển trạng thái thành công** hay với **mỗi request**, và áp dụng transaction/dedup thích hợp. Đừng coi nhãn `PUT` là đủ để loại bỏ trùng tác động bên ngoài.

## 8. PATCH: một tập thay đổi có thể idempotent hoặc không

PATCH biểu diễn **cách sửa đổi** resource thay vì thay thế toàn bộ representation như PUT. Ngữ nghĩa chi tiết phụ thuộc media type và API contract.

### 8.1. Ví dụ PATCH thường có thể thiết kế idempotent

Với JSON Merge Patch (RFC 7396):

```http
PATCH /v1/orders/ORD-1042 HTTP/1.1
Host: api.shop.example
Content-Type: application/merge-patch+json

{"shippingNote":"Giao sau 18:00"}
```

Nếu server chỉ thiết lập `shippingNote` thành chuỗi đã cho và không có side effect khác phụ thuộc số lần gọi, gửi lại cùng patch sẽ hướng đến cùng trạng thái cuối. Dù thế, **PATCH không được HTTP bảo đảm idempotent trong mọi trường hợp**.

Với JSON Patch (RFC 6902), operation `replace` có thể có hiệu ứng idempotent trong bối cảnh phù hợp:

```http
PATCH /v1/orders/ORD-1042 HTTP/1.1
Content-Type: application/json-patch+json

[
  {"op":"replace","path":"/shippingNote","value":"Giao sau 18:00"}
]
```

Các operation khác như `add` vào array tại `/-`, hoặc semantics tùy chỉnh kiểu `increment`, có thể cho kết quả khác khi lặp. Không đánh đồng **tên method PATCH** với một tính chất lũy đẳng bắt buộc.

### 8.2. Bảo vệ thay đổi khi có cạnh tranh

Hai client cùng đọc `ETag: "order-v7"`. Nếu một bên đã cập nhật, request còn lại cần tránh ghi đè trạng thái mới:

```http
PATCH /v1/orders/ORD-1042 HTTP/1.1
Host: api.shop.example
If-Match: "order-v7"
Content-Type: application/merge-patch+json

{"shippingNote":"Giao sau 18:00"}
```

Nếu validator không còn khớp, server có thể trả:

```http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json

{"title":"Phiên bản tài nguyên đã thay đổi","status":412}
```

Điều kiện `If-Match` kiểm tra **phiên bản representation**; việc còn được phép chuyển trạng thái nghiệp vụ hay không có thể cần thêm validation và trả lỗi thích hợp như `409 Conflict`.

## 9. DELETE: idempotent không đồng nghĩa lần nào cũng trả 204

DELETE yêu cầu server xóa **mối liên hệ giữa target URI và chức năng/tài nguyên tương ứng** theo ngữ nghĩa của dịch vụ; cách triển khai có thể là xóa mềm, đánh dấu hủy, thu hồi quyền hoặc loại bỏ hẳn dữ liệu.

Lần đầu:

```http
DELETE /v1/drafts/D-91 HTTP/1.1
Host: documents.example.org
```

```http
HTTP/1.1 204 No Content
```

Lần thứ hai cho cùng URI:

```http
HTTP/1.1 404 Not Found
```

Trong hợp đồng minh họa này, sau cả một lần hay hai lần DELETE, **bản nháp không còn tồn tại ở URI đó**. DELETE vẫn có **hiệu ứng dự định idempotent** dù response lần hai khác lần đầu.

Server cũng có thể được thiết kế trả `204` cho cả hai lần nếu phù hợp; phải công bố quy tắc. Một DELETE được nhận để xử lý bất đồng bộ có thể trả `202 Accepted`, khi đó cần theo dõi trạng thái cuối.

### 9.1. Audit trail và hệ quả sau xóa

Một DELETE có thể tạo audit record mỗi lần được gọi; điều này **không tự động phá vỡ** tính idempotent theo định nghĩa HTTP về hiệu ứng dự định. Tuy nhiên, nếu mỗi DELETE lại **hoàn tiền một lần**, **gửi một yêu cầu hủy đến bên vận chuyển**, hoặc **cộng điểm thưởng**, những tác động nghiệp vụ được nhìn thấy từ bên ngoài phải được bảo vệ trước việc gửi lặp.

DELETE có thể thất bại với `403`, `404`, `409` hoặc `412` tùy quyền, trạng thái và precondition. Không giả định DELETE sẽ “thành công vì xóa được là xong”, đặc biệt với đơn đã thanh toán hoặc đang giao.

## 10. Các method còn lại và vì sao không nên sử dụng tùy tiện

### 10.1. OPTIONS

`OPTIONS` hỏi các khả năng giao tiếp với target resource hoặc server. Browser có thể gửi **CORS preflight**:

```http
OPTIONS /v1/orders HTTP/1.1
Host: api.shop.example
Origin: https://app.shop.example
Access-Control-Request-Method: POST
Access-Control-Request-Headers: authorization, content-type
```

Server/gateway có thể phản hồi các header CORS theo chính sách. OPTIONS là safe và idempotent; không nên dùng để chạy batch cập nhật dữ liệu. CORS là cơ chế bảo vệ của trình duyệt và **không thay thế** xác thực/phân quyền API.

### 10.2. TRACE

`TRACE` phục vụ mục tiêu chẩn đoán vòng lặp thông điệp HTTP và theo ngữ nghĩa chuẩn là safe/idempotent. Nhiều triển khai **tắt TRACE** nhằm giảm khả năng lộ hoặc phản chiếu thông tin nhạy cảm. Không nên mở TRACE trong production chỉ để cung cấp một endpoint debug chung, hoặc nhét thao tác nghiệp vụ vào TRACE.

### 10.3. CONNECT

`CONNECT` yêu cầu một intermediary thiết lập tunnel đến authority đích; không mang ý nghĩa “tạo tài nguyên REST”. Có rủi ro nếu proxy cho phép tunnel tới đích hoặc port tùy ý. CONNECT không phải method safe/idempotent mặc định và cần được quản trị riêng trong hệ thống proxy.

## 11. Request thành công, response bị mất: ranh giới lỗi mạng

Một trường hợp thường gây lỗi tích hợp:

```mermaid
sequenceDiagram
    participant C as Consumer
    participant A as Orders API
    participant D as Database
    C->>A: POST /orders (request R-1)
    A->>D: Tạo order ORD-1042
    D-->>A: Commit thành công
    A--xC: 201 + Location bị mất trên mạng
    Note over C: Client chỉ thấy timeout
    C->>A: Gửi lại R-1?
```

**Timeout ở client không chứng minh server chưa thực hiện request.** Server có thể đã commit tạo đơn, trừ tiền hoặc gửi event trước khi kết nối bị ngắt. Tương tự, `504 Gateway Timeout` là HTTP response do gateway phát khi không nhận upstream response kịp thời; backend **vẫn có thể đã thực hiện thao tác**.

Do đó, quyết định retry không thể chỉ dựa vào “client chưa nhận `201`”:

| Request | Cách xử lý retry khi không rõ kết quả |
| --- | --- |
| `GET`/ `HEAD` được triển khai safe | Có thể retry có giới hạn theo deadline/backoff; lưu ý tải server. |
| `PUT`/ `DELETE` đúng semantics idempotent | Có cơ sở retry hiệu ứng dự định; vẫn phải kiểm tra quyền, concurrency, side effect bên ngoài và trạng thái cuối. |
| `POST` tạo đơn/thanh toán | Không retry mù quáng; dùng idempotency key, operation ID, business reference hoặc tra cứu/đối soát. |
| `PATCH` | Xem patch có idempotent không; với thay đổi tích lũy phải có chống trùng hoặc truy vấn trạng thái. |
| `429`/`503` | Tôn trọng `Retry-After` khi có, giới hạn số lần, exponential backoff và jitter; không tự động vượt qua quy tắc idempotency. |

HTTP `500` cũng có thể được phát sau khi một side effect đã được commit nhưng việc tạo response gặp lỗi. Vì vậy, **status code chỉ nói điều client quan sát ở cấp HTTP**; kết quả nghiệp vụ cuối phải được xác định qua contract, state hoặc đối soát.

### 11.1. Chống gửi lặp POST bằng Idempotency-Key

Một API tạo thanh toán có thể công bố:

```http
POST /v1/payments HTTP/1.1
Host: payments.example.org
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: order-1042-payment-attempt-1

{
  "orderId": "ORD-1042",
  "amount": 125000,
  "currency": "VND"
}
```

Provider cần **thực sự triển khai** quy tắc chống trùng ở nơi chịu trách nhiệm tạo payment, không chỉ đọc header. Contract nên nêu:

1. **Phạm vi key:** theo tenant, operation, endpoint hoặc business transaction nào.
2. **TTL:** kết quả/key được lưu bao lâu; retry sau TTL có thể trở thành thao tác mới.
3. **Cùng key + cùng payload:** trả lại kết quả đã xác định hoặc operation ID tương ứng, không thực hiện lại tác động nghiệp vụ.
4. **Cùng key + payload khác:** từ chối có mã lỗi nhất quán; không âm thầm sử dụng payload khác.
5. **Đến đồng thời:** hai request cùng key phải được phối hợp atomically để không cùng tạo side effect.
6. **Kết quả vẫn đang xử lý:** trả thông tin theo dõi, không tự tạo thêm payment.
7. **Bên thứ ba:** nếu có cổng thanh toán, cần tận dụng cơ chế idempotency/đối soát của cổng; local key không tự bảo đảm giao dịch bên ngoài đúng một lần.

**Phân biệt:** `resourceId` định danh tài nguyên; `externalOrderId` phục vụ đối soát; `Idempotency-Key` nhận diện một yêu cầu có thể lặp. Các khóa có thể liên quan nhưng không mặc định thay thế được cho nhau.

### 11.2. Ví dụ mô hình xử lý an toàn hơn

```text
Consumer gửi POST /payments + key K
   |
   v
Server kiểm tra quyền và tính hợp lệ
   |
   v
Đặt hoặc tra cứu trạng thái idempotency của K bằng cơ chế atomic
   |--- Đã hoàn tất -> trả kết quả/operation ID đã gắn với K
   |--- Đang xử lý -> trả trạng thái đang xử lý theo contract
   |--- Chưa có    -> ghi nhận thao tác mới, thực hiện nghiệp vụ
                           |
                           v
                  Lưu kết quả bền vững + phục vụ retry/đối soát
```

Với việc ghi database và phát event, có thể cần **transactional outbox** để tránh tình huống transaction thành công nhưng event không được phát. Với consumer event, cần idempotency/deduplication để tránh xử lý lặp khi broker giao lại. Những cơ chế này bảo vệ **hiệu ứng đầu cuối**, không thay đổi định nghĩa gốc của HTTP method.

## 12. Ngữ nghĩa method liên quan trực tiếp đến bảo mật

### 12.1. Tránh state-changing GET

Việc dùng GET để tạo/xóa/chuyển tiền có thể khiến bot, crawler, trình duyệt prefetch, proxy hoặc người dùng truy cập link kích hoạt tác động ngoài ý muốn. Cũng dễ tạo rủi ro CSRF với các ứng dụng dựa trên cookie, vì một số thao tác xem link đơn giản có thể được gửi trong ngữ cảnh trình duyệt.

Không xem việc “đổi sang POST” là toàn bộ biện pháp CSRF. Khi dùng cookie/session, vẫn phải đánh giá **CSRF token, SameSite, Origin/Referer checks, content type và quy tắc xác thực** phù hợp. Phân quyền theo người dùng và tài nguyên vẫn luôn cần.

### 12.2. Không đặt tác động tài chính sau một URI dễ bị gọi tự động

Ví dụ URL `GET /purchase?product=SKU-01` có thể bị một công cụ preview, một plugin hoặc một lần refresh gọi lại. Nếu hành động kinh doanh có hiệu ứng “mua hàng”, hãy thiết kế một thao tác không-safe với xác nhận cần thiết, định danh nghiệp vụ rõ ràng và chống tạo trùng.

Đừng gửi số thẻ, access token, secret hay dữ liệu nhạy cảm qua query string chỉ để “tiện gọi GET”. URL thường xuất hiện trong log, history, trace và tài liệu giám sát.

### 12.3. Idempotent không đồng nghĩa an toàn về quyền

`DELETE /v1/users/U-19` có thể idempotent về hiệu ứng xóa, nhưng tuyệt đối không phải thao tác “an toàn” đối với user không có quyền. Ràng buộc **authentication, authorization, object-level access control, audit** hoàn toàn độc lập với thuộc tính safe/idempotent của HTTP.

### 12.4. GET vẫn có thể gây tải lớn

GET safe không có nghĩa GET rẻ. Truy vấn báo cáo phức tạp có thể tiêu thụ CPU, memory, database I/O, gọi dịch vụ phụ thuộc và làm nghẽn hệ thống. Dùng pagination, query limits, cache hợp lý, rate limit và chuyển sang job bất đồng bộ nếu công việc dài. **Không biến GET thành lệnh tạo job không kiểm soát** chỉ để tránh quản lý một API xử lý lâu.

## 13. Method, status code và representation phải nhất quán

Khi thiết kế API như hợp đồng, hãy mô tả **kết quả dự định** và **những thay đổi có thể quan sát** theo từng operation.

| Operation | Response thường phù hợp | Điều client cần hiểu |
| --- | --- | --- |
| `GET /products/{sku}` | `200` + representation, `304` cho conditional GET, `404` khi không tìm thấy. | Read-only; có thể cache theo policy. |
| `POST /orders` | `201 Created` + `Location` khi đã tạo; `202` khi chỉ nhận xử lý. | Có thể tạo tác động; cần cơ chế chống trùng khi retry. |
| `PUT /items/{sku}` | `201` khi tạo, `200`/`204` khi thay thế thành công. | Đặt trạng thái resource theo representation đích; có thể dùng precondition. |
| `PATCH /orders/{id}` | `200`/`204` khi áp dụng, `412` nếu `If-Match` không thỏa. | Tác động phụ thuộc phép thay đổi; không tự coi là idempotent. |
| `DELETE /drafts/{id}` | `204` khi đã xóa; lần sau có thể `404`. | Hiệu ứng dự định idempotent dù status khác. |
| `POST /payments` | Status theo contract, body chứa operation/payment ID. | Không được thực hiện trùng giao dịch tiền khi retry. |

**Ngữ nghĩa phải được thực thi**, không chỉ viết trong tài liệu. Nếu API công bố PUT idempotent nhưng handler lại gửi hai invoice khi nhận request lặp, consumer sẽ bị ảnh hưởng bởi một phá vỡ hành vi dù JSON response vẫn đúng schema.

### 13.1. Mô tả với OpenAPI

Đoạn OpenAPI 3.1 rút gọn minh họa ba operation và status tương ứng:

```yaml
openapi: 3.1.0
info:
  title: Orders Integration API
  version: 1.0.0
servers:
  - url: https://api.shop.example/v1
paths:
  /orders:
    post:
      summary: Tạo đơn mới
      description: >
        Có side effect tạo đơn. Nếu gửi lại sau timeout,
        client phải tuân theo chính sách idempotency của API.
      responses:
        "201":
          description: Đã tạo đơn
          headers:
            Location:
              schema:
                type: string
        "409":
          description: Xung đột nghiệp vụ hoặc định danh theo hợp đồng
  /orders/{orderId}:
    get:
      summary: Đọc trạng thái đơn, không yêu cầu thay đổi nghiệp vụ
      parameters:
        - name: orderId
          in: path
          required: true
          schema:
            type: string
      responses:
        "200":
          description: Chi tiết đơn hàng
        "404":
          description: Không tìm thấy hoặc không thể tiết lộ tài nguyên
    delete:
      summary: Yêu cầu xóa/hủy tài nguyên khi nghiệp vụ cho phép
      parameters:
        - name: orderId
          in: path
          required: true
          schema:
            type: string
      responses:
        "204":
          description: Đã thực hiện thành công và không trả content
        "409":
          description: Trạng thái nghiệp vụ không cho phép xóa
```

Ví dụ trên **chưa phải đặc tả production đầy đủ**: cần request schemas, authentication/security schemes, response bodies, headers, chính sách gửi lặp, timeout, consistency và error formats. Riêng phần **side effect không trực tiếp biểu diễn được bằng JSON Schema**, nên cần có `description`, tài liệu hành vi, ví dụ và **kiểm thử hợp đồng**.

## 14. Kiểm thử ngữ nghĩa: không chỉ so status và JSON

Một API có thể trả đúng `204` và schema, nhưng làm sai nghiệp vụ do side effect trùng. Kiểm thử chất lượng cần tác động có thể quan sát được ở cả hệ thống:

| Phép thử | Hành vi nên được xác minh |
| --- | --- |
| GET lặp và GET từ crawler | Không tạo/xóa tài nguyên hay thực hiện hành động thanh toán do GET. |
| HEAD | Response không có content; không kích hoạt thay đổi nghiệp vụ. |
| PUT lặp cùng request | Trạng thái đích giống hiệu ứng của một lần; audit/log lặp không làm nhân đôi tác động ngoài ý muốn. |
| DELETE lặp | Resource được coi là đã xóa theo contract; status có thể khác giữa các lần. |
| POST tạo đơn retry cùng idempotency key | Không xuất hiện hai đơn trong phạm vi cam kết. |
| Hai POST đồng thời cùng key | Atomic deduplication; một business operation được thực hiện theo contract. |
| POST cùng key nhưng payload khác | Bị từ chối hoặc xử lý theo quy tắc đã công bố; không trộn kết quả. |
| PATCH `increment` gửi lặp | Nếu operation không idempotent, client được cảnh báo và có chống trùng hoặc cơ chế tra cứu. |
| Mất response sau DB commit | Client truy tìm được kết quả, không tạo thao tác mới khi retry theo quy tắc. |
| Gateway timeout sau side effect | Có trace, operation ID hoặc đối soát để phân biệt tình huống mơ hồ. |
| Event/webhook phát lặp | Subscriber xử lý idempotently, không gửi trùng tác động nghiệp vụ không mong muốn. |

Các test cần kiểm tra **trạng thái tài nguyên, số lần side effect nghiệp vụ thật, event/callback và audit phù hợp**. Mock HTTP client trả `201` chỉ chứng minh test fixture, không tự chứng minh database và các dịch vụ phụ trợ không bị tác động lặp.

### 14.1. Đo độ tin cậy và hiệu năng

Ngoài correctness, nên theo dõi:

- Tỷ lệ `GET` cache hit và latency p95/p99; tránh cache dữ liệu sai quyền/tenant.
- Số lượng retries, thời điểm timeout, nguồn `502/503/504` từ proxy và upstream.
- Tỷ lệ duplicate được phát hiện bởi `Idempotency-Key`, số request cùng key đang chạy.
- Số lần side effect thực (giao dịch tiền, email, event) so với số operation nghiệp vụ độc nhất.
- Số lần `409`, `412` do xung đột dữ liệu/version; thời gian giải quyết.
- Tỷ lệ job `202` cuối cùng chuyển thành `completed/failed`, không chỉ số request “accepted”.

Không đánh đồng **tỷ lệ HTTP 2xx cao** với **tỷ lệ hoàn thành nghiệp vụ cao**. Một API trả `202` cho mọi yêu cầu nhưng phần lớn job thất bại không phải một hệ thống tích hợp đáng tin cậy.

## 15. Case study: thao tác đặt hàng bị nhân đôi

### 15.1. Bối cảnh

Đối tác A gửi một đơn bằng:

```http
POST /v1/orders HTTP/1.1
Host: api.shop.example
Content-Type: application/json

{"externalOrderId":"WEB-1042","items":[{"sku":"SKU-01","quantity":2}]}
```

API tạo `ORD-1042`, giữ hàng và gửi email. Khi server đang trả `201 Created`, mạng đứt. Đối tác A nhận lỗi timeout rồi tự động POST lại cùng payload. Server tạo `ORD-1043`, giữ hàng thêm và gửi email lần hai.

### 15.2. Nguyên nhân gốc

**Không phải đơn thuần do mạng chậm.** Tích hợp đã thiếu quy tắc phục hồi khi response bị mất. POST không idempotent theo mặc định; gửi lại cùng body không bảo đảm trả cùng tài nguyên. Việc gửi email và giữ hàng được buộc vào “mỗi lần xử lý request” thay vì một **business operation duy nhất**.

### 15.3. Thiết kế sửa

1. Đối tác gửi `Idempotency-Key` ổn định cho một yêu cầu tạo đơn.
2. Provider quy định namespace key theo tenant + operation, TTL, cách so sánh payload và xử lý key trùng đồng thời.
3. Trong transaction bền vững, provider tạo đơn và ràng buộc operation/key vào kết quả; thực thi uniqueness cho business reference nếu nghiệp vụ yêu cầu.
4. Các tác động không đồng bộ như gửi event/email được liên kết với **operation ID** và xử lý chống lặp; có thể dùng outbox.
5. Khi retry hoặc điều tra, đối tác có thể dùng cùng key hay tra cứu theo `externalOrderId` để tìm **đúng tài nguyên đã tạo**.
6. Hệ thống đối soát phát hiện số đơn/email/hàng giữ chỗ không tương ứng với số business operation.

### 15.4. Bài học rút ra

**Ngữ nghĩa method là điểm xuất phát, không phải hàng rào tự động bảo vệ nghiệp vụ.** Chọn POST cho việc tạo đơn là hợp lý; nhưng muốn API đáng tin cậy trước lỗi mạng, phải định nghĩa idempotency và cách xác minh kết quả. Nếu dùng GET để tạo đơn nhằm “dễ retry hơn”, lỗi còn nghiêm trọng hơn vì vi phạm safe semantics và dễ bị kích hoạt bởi các thành phần tự động.

## 16. Bài tập tự kiểm tra

**Bài 1 – GET có thật sự safe?** Server trả thông tin sản phẩm qua GET. Mỗi request ghi một access log, tăng một metrics counter và làm nóng cache. Method này có tự động mất tính safe không? Tại sao?

**Bài 2 – PUT lặp và status khác nhau.** Lần đầu `PUT /v1/users/U-19/preferences` đặt `{"theme":"dark"}` trả `201`. Lần thứ hai gửi cùng request trả `204`. Có vi phạm idempotency không?

**Bài 3 – PATCH tăng điểm.** API `PATCH /v1/customers/C-1/points` với `{"incrementBy":100}` được áp dụng hai lần. Có thể mặc định retry sau read timeout không? Đề xuất cách an toàn hơn.

**Bài 4 – Xóa nhưng gửi email.** `DELETE /v1/drafts/D-1` được gọi hai lần. Resource bị xóa sau lần đầu, nhưng mỗi lần API đều gửi một email “Tài liệu đã xóa”. Phân biệt trạng thái tài nguyên và side effect quan sát được; đề xuất cách sửa.

**Bài 5 – POST bị timeout.** Client gửi `POST /payments`, server đã capture tiền nhưng response mất. Điều gì khiến việc retry nguy hiểm? Cần những cơ chế nào để phục hồi?

**Bài 6 – Câu lệnh hủy qua GET.** Một nhóm đề xuất `GET /orders/ORD-1/cancel?confirmed=true`. Tại sao dù có `confirmed=true` vẫn nguy hiểm?

**Bài 7 – 202 Accepted.** `POST /report-jobs` trả `202` nhưng job sau đó thất bại. Client nên dựa vào tín hiệu nào để kết luận kết quả cuối?

**Bài 8 – Kiểm tra nhận định.** Đúng hay sai, kèm giải thích ngắn:

1. “Idempotent nghĩa là server chỉ chạy handler một lần.”
2. “Mọi HTTP 2xx đều cho biết một quy trình bất đồng bộ đã hoàn tất.”
3. “DELETE có thể idempotent dù lần thứ hai nhận `404`.”
4. “GET có thể tự động trừ tiền nếu HTTP server vẫn trả `200`.”
5. “Safe có nghĩa một method không tạo bất kỳ log nào.”
6. “PATCH luôn không idempotent, kể cả khi chỉ thay một trường bằng giá trị cố định.”

<details>
<summary>Gợi ý đáp án</summary>

1. Không. Log, metrics và cache có thể là hệ quả phụ trợ, không phải thay đổi nghiệp vụ mà client yêu cầu. GET vẫn không được dùng như một lệnh thay đổi tài nguyên.
2. Không. Trạng thái đích và hiệu ứng dự định là như nhau; idempotency không bắt response mỗi lần giống nhau.
3. Không, vì cộng thêm 100 hai lần thành 200. Có thể dùng operation ID/idempotency key, hoặc mô hình thao tác đặt trạng thái đích với version/precondition khi hợp lý.
4. DELETE có thể idempotent đối với việc loại bỏ resource, nhưng email gửi hai lần là tác động quan sát được cần thiết kế. Chỉ gửi email khi có **chuyển trạng thái xóa thực sự**, hoặc deduplicate theo business operation ID.
5. Caller không biết giao dịch đã capture và gửi lại có thể capture trùng. Cần idempotency được provider/cổng thanh toán thực thi, operation/payment ID để truy vấn, lưu kết quả và đối soát.
6. GET phải safe theo ngữ nghĩa. Query `confirmed=true` không thay đổi thuộc tính method; crawler, prefetch, quét link vẫn có thể gọi URL. Dùng thao tác không-safe có xác thực, xác nhận và bảo vệ chống lặp.
7. `202` chỉ xác nhận tiếp nhận. Client cần kiểm tra job resource, webhook hoặc event đã công bố và đọc trạng thái cuối `completed/failed`.
8. (1) Sai: hiệu ứng dự định, không phải số lần thực thi. (2) Sai: `202` chưa hoàn tất. (3) Đúng. (4) Sai về thiết kế HTTP: đó là endpoint vi phạm kỳ vọng safe của GET. (5) Sai. (6) Sai: PATCH có thể được thiết kế idempotent trong bối cảnh cụ thể.

</details>

## 17. Checklist công bố hợp đồng method và side effect

Trước khi công bố API, nhóm provider và consumer nên thống nhất:

1. **Ý định**: mỗi endpoint là đọc, thiết lập/thay thế, thay đổi một phần, xóa hay thực hiện một hành động nghiệp vụ?
2. **Đúng method**: có thao tác làm thay đổi nghiệp vụ bị giấu sau GET/HEAD/OPTIONS không?
3. **Tính lũy đẳng**: cùng request lặp có cùng hiệu ứng dự định không? Nếu không, client được hướng dẫn phục hồi thế nào?
4. **Side effect liên quan**: event, webhook, email, thanh toán, tồn kho, hóa đơn được khởi tạo lúc nào và ai chịu trách nhiệm bảo đảm không trùng?
5. **Response/status**: `201`, `202`, `204`, `409`, `412`, `429`, `503` có phản ánh ngữ nghĩa đã công bố không?
6. **Mạng không chắc chắn**: khi timeout/`502`/`504`, client tra cứu operation hoặc resource nào trước khi retry?
7. **Điều kiện ghi**: có dùng `ETag`, `If-Match`, `If-None-Match` và quy tắc xung đột phù hợp không?
8. **Bảo mật**: authentication, object-level authorization, CSRF, token trong URL/log, và quyền truy cập resource có được xử lý độc lập với method không?
9. **Hiệu năng/cache**: GET có an toàn để prefetch/cache? Response nào không được cache? Tác vụ quá nặng cần job bất đồng bộ không?
10. **Tương thích và kiểm thử**: thay phương thức, mã lỗi, trạng thái resource hoặc semantics gửi lặp có làm các consumer hiện hữu thực hiện sai nghiệp vụ không?

Đừng chỉ kiểm thử “gọi một lần được `200`”. Các hệ thống tích hợp thật sẽ gặp **request lặp, response mất, mạng chậm, xử lý bất đồng bộ và nhiều caller đồng thời**. Hợp đồng method phải vẫn giữ đúng ý nghĩa trong những trường hợp đó.

## 18. Tài liệu tham khảo và kết luận

- [RFC 9110 — HTTP Semantics, mục 9](https://www.rfc-editor.org/rfc/rfc9110): phương thức, safe/idempotent semantics, GET, HEAD, POST, PUT, DELETE, CONNECT, OPTIONS và TRACE.
- [RFC 5789 — PATCH Method for HTTP](https://www.rfc-editor.org/rfc/rfc5789): ngữ nghĩa PATCH, trường hợp idempotency và điều kiện áp dụng thay đổi.
- [RFC 7396 — JSON Merge Patch](https://www.rfc-editor.org/rfc/rfc7396): patch bằng biểu diễn hợp nhất JSON.
- [RFC 6902 — JavaScript Object Notation (JSON) Patch](https://www.rfc-editor.org/rfc/rfc6902): thao tác patch theo `add`, `remove`, `replace`, `test`...
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): quy tắc sử dụng lại HTTP responses.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457): biểu diễn lỗi HTTP có cấu trúc.
- [OpenAPI Specification 3.1](https://spec.openapis.org/oas/v3.1.0.html): khai báo method, request, response và schema của hợp đồng API.

**Điểm ghi nhớ:** `safe` nghĩa là caller không yêu cầu thay đổi nghiệp vụ; `idempotent` nghĩa là lặp cùng request có hiệu ứng **dự định** tương đương một lần; `cacheable` nghĩa là response có thể được tái sử dụng theo điều kiện HTTP. Nhưng **hiệu ứng nghiệp vụ quan sát được** còn gồm các thay đổi tài nguyên, thanh toán, email, event và webhook. Một API đáng tin cậy phải mô tả và kiểm soát các hệ quả này, nhất là khi response bị mất hoặc caller thử lại.
