# Chọn trường và mở rộng quan hệ để kiểm soát lượng dữ liệu trả về

## 1. Một URI tài nguyên, nhiều nhu cầu đọc dữ liệu

Ứng dụng di động hiển thị danh sách đơn hàng chỉ cần **mã đơn, trạng thái, tổng tiền**. Trong khi đó, trang chi tiết đơn còn cần **thông tin người nhận, các mặt hàng và tên sản phẩm**. Nếu mọi lần gọi API đều trả toàn bộ đồ thị dữ liệu, ứng dụng di động sẽ tải nhiều trường không sử dụng, còn backend có thể phải đọc và ghép hàng nghìn bản ghi liên quan.

Ví dụ một response cố định nhưng quá lớn:

```http
GET /v1/orders HTTP/1.1
Host: api.shop.example
Authorization: Bearer <access-token>
```

```json
{
  "items": [
    {
      "id": "ORD-1042",
      "status": "paid",
      "totalMinor": 125000,
      "currency": "VND",
      "createdAt": "2026-11-27T08:10:00Z",
      "customer": {
        "id": "CUS-19",
        "name": "Nguyễn An",
        "email": "an@example.org",
        "addresses": [
          {"id": "ADDR-1", "city": "Hà Nội"}
        ]
      },
      "items": [
        {
          "sku": "SKU-01",
          "quantity": 2,
          "product": {
            "id": "PROD-01",
            "name": "Sách thiết kế API",
            "description": "Nội dung dài..."
          }
        }
      ]
    }
  ],
  "page": {"limit": 20, "nextCursor": null}
}
```

Một API có thể cung cấp **chọn trường** (*field selection*, *field projection*, *sparse fieldsets*) và **mở rộng quan hệ** (*relationship expansion*, *include*) để consumer yêu cầu representation phù hợp:

```http
GET /v1/orders?fields=id,status,totalMinor,currency&limit=20 HTTP/1.1
Host: api.shop.example
Authorization: Bearer <access-token>
```

```json
{
  "items": [
    {
      "id": "ORD-1042",
      "status": "paid",
      "totalMinor": 125000,
      "currency": "VND"
    }
  ],
  "page": {"limit": 20, "nextCursor": null}
}
```

Khi cần dữ liệu liên quan, client có thể gọi một biến thể:

```text
GET /v1/orders/ORD-1042?fields=id,status,totalMinor&expand=customer,items.product
```

**Điểm cốt lõi:** đây là **cơ chế có chủ đích trong hợp đồng API**, không phải tính năng mặc định của HTTP. `fields`, `expand`, `include` và cú pháp đường dẫn quan hệ là **quy ước do từng API công bố**. Chúng phải được xác định rõ về cú pháp, phạm vi, quyền, độ sâu, chi phí và ảnh hưởng đến phân trang.

Trong chương **Thiết kế truy vấn, tập hợp và phân trang** thuộc `INTEGRATION_API_FUNDAMENTALS`, mục tiêu là giúp hệ thống tích hợp trao đổi dữ liệu đúng nhu cầu qua một hợp đồng ổn định, đồng thời cân nhắc **bảo mật, độ tin cậy, hiệu năng và khả năng tương thích**.

## 2. Phân biệt chọn trường, mở rộng quan hệ và lọc bản ghi

Ba thao tác này trả lời những câu hỏi khác nhau:

| Thao tác | Điều nó quyết định | Ví dụ | Không nên nhầm với |
| --- | --- | --- | --- |
| **Filtering (lọc)** | **Bản ghi nào** thuộc tập kết quả? | `status=paid` | Chọn cột/trường để trả. |
| **Sorting (sắp xếp)** | Các bản ghi xuất hiện theo thứ tự nào? | `sort=-createdAt,id` | Sắp xếp trường JSON bên trong object. |
| **Pagination (phân trang)** | **Bao nhiêu bản ghi** thuộc trang hiện tại, cách lấy trang tiếp? | `limit=20&cursor=...` | Giới hạn độ sâu quan hệ được mở rộng. |
| **Field selection (projection)** | **Thuộc tính nào** của từng resource có trong representation? | `fields=id,status,totalMinor` | Thêm hoặc bớt bản ghi của collection. |
| **Relationship expansion (include)** | **Tài nguyên liên quan nào** được trả kèm? | `expand=customer` | Cho phép xem dữ liệu ngoài quyền truy cập. |
| **Aggregation (tổng hợp)** | Dữ liệu được tính toán nhóm hoặc gộp như thế nào? | `groupBy=status` | Lọc hoặc chỉ chọn trường đã có. |

Ví dụ một request kết hợp:

```http
GET /v1/orders?status=paid&sort=-createdAt,id&limit=20&fields=id,status,totalMinor&expand=customer HTTP/1.1
Host: api.shop.example
```

Ý nghĩa theo **hợp đồng minh họa**:

1. Chỉ lấy đơn có trạng thái `paid`.
2. Sắp xếp theo `createdAt` giảm dần và `id` tăng dần để có thứ tự xác định.
3. Giới hạn **20 đơn ở trang chính**.
4. Với mỗi đơn, trả các trường `id`, `status`, `totalMinor`.
5. Nếu được phép, trả thêm representation của quan hệ `customer` theo quy tắc expansion.

Việc sắp xếp theo `createdAt` không bắt buộc trường đó phải xuất hiện trong response nếu hợp đồng cho phép sắp xếp theo trường không được chọn. Ngược lại, một trường được chọn không nhất thiết được phép dùng làm filter/sort vì chi phí hoặc bảo mật có thể khác nhau.

## 3. Resource, representation và relationship

Một resource `order` có thể có quan hệ với `customer` và `orderItems`. Phản hồi “mỏng” có thể chỉ chứa dữ liệu cốt lõi và link để client lấy thêm:

```json
{
  "id": "ORD-1042",
  "status": "paid",
  "totalMinor": 125000,
  "links": {
    "self": "/v1/orders/ORD-1042",
    "customer": "/v1/orders/ORD-1042/customer",
    "items": "/v1/orders/ORD-1042/items"
  }
}
```

Nếu client yêu cầu mở rộng `customer`, API có thể trả:

```json
{
  "id": "ORD-1042",
  "status": "paid",
  "totalMinor": 125000,
  "customer": {
    "id": "CUS-19",
    "displayName": "Nguyễn An"
  },
  "links": {
    "self": "/v1/orders/ORD-1042"
  }
}
```

Đây là hai **representations của cùng resource** theo yêu cầu khác nhau. Nó không có nghĩa consumer được thay đổi resource chỉ bằng việc thêm `expand` vào GET.

### 3.1. Cardinality quyết định độ nguy hiểm của expansion

| Quan hệ | Cardinality điển hình | Tác động khi mở rộng |
| --- | --- | --- |
| `order → customer` | Nhiều đơn về một customer | Mỗi order thêm một object nhỏ hoặc cùng customer được lặp. |
| `order → items` | Một đơn có nhiều item | Kích thước tăng theo số item trong từng order. |
| `item → product` | Nhiều item tham chiếu một product | Có thể xuất hiện N+1 queries và dữ liệu product lặp. |
| `customer → orders` | Một customer có thể có rất nhiều order | Mở rộng không giới hạn có thể phát nổ payload. |
| `category → parent → children` | Quan hệ có thể tạo vòng hoặc độ sâu lớn | Cần chống recursion/vòng lặp và giới hạn depth. |

**Quan hệ một-nhiều có thể quá lớn để mở rộng ngay trong danh sách.** Phân trang collection chính không tự động giới hạn số phần tử trong tất cả collection con được expand.

### 3.2. Liên kết không đồng nghĩa với embedding

Trả `links.customer` là cung cấp cách truy cập quan hệ theo hợp đồng; nhúng `customer` là trả thêm representation. Có thể cho phép cả hai, nhưng cần công bố:

- Link có ổn định, có phải URI tương đối và caller phải xác thực khi truy cập không?
- Khi quan hệ không tồn tại, server trả `null`, bỏ field hay link vẫn có?
- Quan hệ bị ẩn vì quyền truy cập được biểu diễn như thế nào?
- Expanded object có schema đầy đủ hay schema tóm tắt? Có thể dùng fieldset riêng cho nó không?

## 4. Thiết kế hợp đồng chọn trường (*sparse fieldsets*)

Một quy ước dễ đọc:

```text
GET /v1/orders/ORD-1042?fields=id,status,totalMinor,currency
```

Hợp đồng có thể quy định `fields` là danh sách tên trường phân cách bởi dấu phẩy. Các tên hợp lệ được **allowlist** thay vì cho phép consumer truyền bất cứ tên cột database nào.

### 4.1. Những quyết định bắt buộc ghi trong tài liệu

| Câu hỏi | Quy tắc minh họa |
| --- | --- |
| Không gửi `fields`? | Trả **default projection** ổn định, không mặc định “mọi field”. |
| Gửi `fields` rỗng? | Trả `400` theo hợp đồng vì không thể nhận diện projection mong muốn. |
| Trường lạ? | Trả `400`/`422` và problem code `UNKNOWN_FIELD`; không lặng lẽ bỏ qua. |
| Tên trường có phân biệt case? | Có, ví dụ `totalMinor` khác `totalminor`. |
| Tên trùng trong danh sách? | Có thể deduplicate nếu được công bố; bảo đảm không thay ý nghĩa. |
| Thứ tự field trong query? | Chỉ là tập trường; thứ tự field trong JSON không được client dựa vào. |
| Có trường bắt buộc? | Ví dụ `id` luôn hiện diện để client định danh resource; nêu rõ cách áp dụng. |
| Trường chỉ dành cho admin? | **Phân quyền riêng**, không cấp chỉ vì tên nằm trong `fields`. |
| Giới hạn số trường? | Ví dụ tối đa 12 trường, đặt theo khả năng và nhu cầu thực tế. |
| Trường nested được chọn bằng gì? | Dùng quy ước riêng `fields[customer]` hoặc tập tham số khác đã công bố. |

Nếu server luôn trả `id` dù client không yêu cầu, đây là **quyết định hợp đồng** cần nói rõ. Một API khác có thể tuân thủ nghiêm kiểu “chỉ trả đúng các trường đã chọn”, kể cả `id`; hai lựa chọn không được trộn tùy tiện. Với ví dụ xuyên suốt của bài này, chúng ta chọn **`id` luôn được trả** nhằm giữ khả năng định danh tài nguyên.

### 4.2. Không tự hiểu `fields` là biểu thức tùy ý

Không nên cho phép các giá trị như:

```text
fields=*,customer.*,internalCost,expression(...)
```

nếu API không xây một ngôn ngữ truy vấn được kiểm soát riêng. Wildcard và biểu thức tùy ý có thể làm lộ trường mới thêm trong tương lai, tăng chi phí tính toán hoặc biến đầu vào thành truy vấn SQL/ORM không an toàn.

**Allowlist theo tên trường công khai** giúp tách representation API khỏi cấu trúc database. Ví dụ `totalMinor` có thể là giá trị tính từ nhiều bảng mà client không cần biết.

### 4.3. Field selection không bảo đảm chỉ đọc từng đó cột

Yêu cầu ít field hơn **có khả năng** giảm payload và công việc của backend, nhưng không đảm bảo database chỉ đọc đúng các cột ấy. Server có thể phải đọc thêm field để:

- Kiểm tra authorization/tenant.
- Tính field được yêu cầu.
- Sắp xếp và tạo cursor.
- Dùng `version`/`ETag` hoặc kiểm tra consistency.
- Ghép dữ liệu liên quan.

Đó là khác biệt giữa **giảm dữ liệu trên mạng** và **tối ưu quá trình truy vấn nội bộ**. Cần đo và tối ưu cả hai.

## 5. Mở rộng quan hệ (*expand/include*) với giới hạn rõ

Một convention:

```text
GET /v1/orders/ORD-1042?expand=customer
GET /v1/orders/ORD-1042?expand=customer,items
GET /v1/orders/ORD-1042?expand=items.product
```

Trong bài này:

- `expand=customer` trả representation của khách liên quan.
- `expand=items` trả các dòng hàng của đơn.
- `expand=items.product` mở rộng `items` rồi thêm `product` cho từng dòng hàng.

**Không phải cú pháp HTTP chuẩn.** `expand` là convention minh họa; chuẩn JSON:API có `include` để yêu cầu compound documents và `fields[TYPE]` cho sparse fieldsets, với cấu trúc representation khác ví dụ ở đây. Nếu API tuyên bố tuân thủ JSON:API, phải tuân thủ chính đặc tả đó thay vì chỉ mượn tên tham số.

### 5.1. Khai báo expansion allowlist

| Expansion | Hợp đồng ví dụ | Giá thành/giới hạn |
| --- | --- | --- |
| `customer` | Một object tóm tắt khách hàng. | Thường là một quan hệ một-đến-một theo mỗi order, vẫn phải kiểm tra quyền. |
| `items` | Danh sách dòng hàng. | Có thể lớn; tối đa theo chính sách và báo khi vượt. |
| `items.product` | Product summary cho mỗi item. | Độ sâu 2; cần batching/dedup để tránh N+1. |
| `customer.orders` | **Không hỗ trợ** trong ví dụ. | Có thể tạo một tập lớn và vòng tham chiếu. |
| `customer.paymentMethods` | **Không hỗ trợ**. | Quan hệ nhạy cảm không nên mở rộng chỉ vì có trong database. |

Server nên công bố **độ sâu tối đa**, **số relationship paths**, **cardinality được phép**, **tổng chi phí truy vấn**, **timeout/deadline** và chính sách khi vượt giới hạn. Ngưỡng như “depth ≤ 2” là **quy tắc minh họa** tùy dịch vụ, không phải tiêu chuẩn REST.

### 5.2. Chống vòng lặp và expansion bắc cầu không kiểm soát

Một mô hình `order → customer → orders → customer...` có thể tạo chu trình. Nếu client được phép yêu cầu nested expansion vô hạn, payload có thể phình ra theo cấp số nhân hoặc handler đệ quy không dừng.

Không cho client tùy ý truyền `expand=*` hay `expand=customer.orders.items.product.supplier...` trừ khi engine có giới hạn rõ. Với API tích hợp phổ thông, một **tập các đường dẫn expansion hữu hạn** dễ bảo vệ hơn một ngôn ngữ traverse tùy ý.

### 5.3. Không tự động mở rộng collection con quá lớn

Ví dụ `GET /v1/customers/C-19?expand=orders` đối với người có hàng trăm nghìn đơn. Hai lựa chọn an toàn hơn:

1. Trả summary/link đến `GET /v1/customers/C-19/orders?limit=...` để client phân trang collection con độc lập.
2. Nếu vẫn hỗ trợ bounded expansion, ghi rõ giới hạn, số item trả, cơ chế biết **đã bị giới hạn** và cách lấy phần còn lại.

**Không được âm thầm cắt 10 item rồi trình bày như một quan hệ đầy đủ.** Với dữ liệu tài chính, thiếu item có thể dẫn đến số tổng không khớp hoặc quyết định nghiệp vụ sai.

## 6. Kết hợp `fields` và `expand` mà không tạo hợp đồng nhập nhằng

Một trong những điểm dễ gây xung đột là: client chọn ít trường của order nhưng lại muốn mở rộng một quan hệ.

Ví dụ:

```text
GET /v1/orders/ORD-1042?fields=id,status&expand=customer
```

Nếu `customer` không nằm trong `fields`, server có trả `customer` không?

Có hai quy ước có thể thiết kế hợp lệ:

| Quy ước | Giải thích | Ưu/nhược |
| --- | --- | --- |
| **Expansion bổ sung field** | `expand=customer` khiến relationship được trả dù không nằm trong `fields`. | Dễ gọi; cần giải thích expansion có thể bổ sung trường. |
| **Expansion chỉ mở dữ liệu cho relationship được chọn** | Client phải chọn `customer` trong fieldset và yêu cầu expansion. | Chặt chẽ hơn; nhiều tham số, dễ sai nếu chưa hiểu contract. |

Trong ví dụ xuyên suốt, ta chọn **quy ước thứ nhất**: `fields` chỉ điều khiển các **scalar fields** của order; `expand` yêu cầu quan hệ bổ sung và các quan hệ có projection riêng.

```http
GET /v1/orders/ORD-1042?fields=id,status&expand=customer HTTP/1.1
Host: api.shop.example
```

```json
{
  "id": "ORD-1042",
  "status": "paid",
  "customer": {
    "id": "CUS-19",
    "displayName": "Nguyễn An"
  }
}
```

**Đây là convention có chủ ý của bài**, không phải một luật chung. API dùng JSON:API hoặc mô hình GraphQL có thể có ngữ nghĩa selection khác.

### 6.1. Chọn trường của resource liên quan

Khi client chỉ cần `customer.id` thay vì tên và địa chỉ:

```text
GET /v1/orders/ORD-1042?fields=id,status&expand=customer&fields[customer]=id
```

Với contract minh họa:

- `fields`: chọn scalar fields trên **order**.
- `expand`: chọn các quan hệ được nhúng.
- `fields[customer]`: chọn scalar fields trên **expanded customer**.

```json
{
  "id": "ORD-1042",
  "status": "paid",
  "customer": {"id": "CUS-19"}
}
```

Trong URL thực, dấu ngoặc vuông có thể được percent-encode (`fields%5Bcustomer%5D=id`) theo thư viện URL. Dùng URL builder thay vì tự nối chuỗi. Tên cú pháp này gợi nhớ JSON:API nhưng **schema và semantics của response ở đây vẫn là quy ước riêng**, không phải JSON:API compound document.

### 6.2. Projection thay đổi theo kiểu resource

Không phải trường của order đều hợp lệ khi chọn cho customer. `fields[customer]=totalMinor` phải bị từ chối như field không tồn tại của resource type `customer`, thay vì âm thầm tìm một cột tên giống trong database.

Nếu có nhiều kiểu expanded entity như `customer`, `items` và `product`, contract cần xác định tên fieldset theo **resource type** hay **relationship path**, tránh nhầm khi cùng một type xuất hiện qua nhiều path.

## 7. Kiểm soát payload bằng ngân sách truy vấn, không chỉ giới hạn page size

Giả sử một trang có 20 orders; mỗi order có trung bình 8 items; mỗi item expand một product summary. Tổng số object có thể lớn hơn số orders rất nhiều.

Một công thức **ước lượng**, không phải quy tắc tính dung lượng byte thực:

```text
Số object xấp xỉ
  = số order
  + số customer được nhúng
  + số item được nhúng
  + số product được nhúng

Ví dụ:
  20 orders + 20 customers + (20 x 8 items) + (20 x 8 products)
  = 360 object nếu đều nhúng và chưa khử trùng lặp.
```

Payload còn tăng theo kích thước mỗi object, độ dài text, danh sách, Unicode và metadata. `limit=20` **không** có nghĩa “trả tối đa 20 JSON object” hay “trả dưới 20 KB”.

### 7.1. Cost budget minh họa

Một API có thể dùng mô hình trọng số nội bộ:

| Thành phần | Trọng số minh họa | Vì sao |
| --- | ---: | --- |
| Mỗi order được trả | 1 | Chi phí cơ bản. |
| Mỗi customer summary | +1 | Truy vấn/lấy dữ liệu liên quan. |
| Mỗi order item | +2 | Quan hệ một-nhiều. |
| Mỗi product được expand | +2 | Truy cập dữ liệu product và serialization. |
| Trường tính tổng phức tạp | +5 | Cần truy vấn/tính toán riêng. |

Với chi phí ước tính vượt ngưỡng do sản phẩm xác định, server có thể **từ chối** hoặc đề nghị client giảm projection/expansion; không cần thực thi một truy vấn quá lớn rồi mới phát hiện response không gửi nổi.

Trọng số trong bảng chỉ để giải thích, **không phải cách tính chuẩn HTTP hoặc GraphQL**. Trong thực tế, hãy đo CPU, I/O, thời gian và byte với workload; xét các trường hợp xấu nhất và sự khác nhau về cardinality.

### 7.2. Những giới hạn nên có

- Số item tối đa trên **collection chính**.
- Tập trường được chọn và số lượng field tối đa.
- Độ sâu và số expansion paths tối đa.
- Quy mô collection con khi nhúng; nếu lớn, phải có pagination riêng.
- Kích thước response hoặc estimated cost budget.
- Deadline, timeout, database statement timeout, rate limits và concurrency limits.
- Quy tắc lỗi rõ ràng nếu không đáp ứng yêu cầu; không trả thiếu dữ liệu mà vẫn giả là đầy đủ.

## 8. N+1 queries: một request HTTP có thể tạo hàng trăm truy vấn DB

Đọc `GET /orders?limit=20&expand=customer,items.product` có thể được triển khai kém như sau:

```text
1 query: lấy 20 orders
20 queries: mỗi order lấy customer
20 queries: mỗi order lấy items
160 queries: mỗi item lấy product
------------------------------
201 queries cho một HTTP request (minh họa)
```

Đây là **N+1 query problem**: số truy vấn tăng theo số bản ghi được trả. Response có thể nhỏ nhờ chọn field, nhưng backend vẫn rất chậm nếu expansion không được tối ưu.

### 8.1. Cách tiếp cận thường dùng

| Kỹ thuật | Cách hoạt động | Điều cần lưu ý |
| --- | --- | --- |
| **Batch loading** | Thu thập customer IDs/product IDs rồi truy vấn theo nhóm. | Giới hạn kích thước batch và lọc quyền/tenant. |
| **Join có chọn lọc** | Lấy một số quan hệ cùng query có join. | Join nhiều quan hệ một-nhiều dễ tạo **row multiplication**. |
| **DataLoader/request-scoped cache** | Gộp nhiều lookup trong cùng request, có thể dedup IDs. | Cache phải scoped đúng identity/tenant; tránh rò giữa callers. |
| **Read model/denormalized projection** | Lưu sẵn dữ liệu summary tối ưu cho đọc. | Cần contract consistency và cơ chế cập nhật. |
| **Tách endpoint** | Client gọi collection chính, chỉ tải quan hệ khi cần. | Có thể tăng round trips; cân nhắc batching và latency. |
| **Giới hạn expand** | Không cho expand đường quan hệ cực lớn. | Bù bằng link và paginated related collection. |

Đừng coi “cứ JOIN tất cả” là tối ưu mặc định. Khi join hai collection một-nhiều, SQL có thể nhân số dòng theo tích cardinality; app lại phải deduplicate và dễ ảnh hưởng phân trang.

### 8.2. Phân trang phải chọn primary IDs trước khi join quan hệ nhiều phần tử

Một mẫu triển khai có thể:

1. Áp filter/sort trên orders và chọn **20 order IDs** theo cursor.
2. Dùng các IDs ấy lấy scalar fields và các relationship cho đúng tập orders.
3. Batch các customer/product IDs, tránh query theo từng dòng.
4. Ghép kết quả theo ID, kiểm tra quyền và giới hạn expansion, trả representation.

Tránh phân trang trực tiếp trên các **dòng kết quả JOIN order × items** nếu mục tiêu là 20 **orders**: một đơn có 10 items có thể chiếm 10 dòng và làm trang chứa ít hơn 20 đơn hoặc lặp đơn. Đây là lỗi *pagination semantics*, không chỉ lỗi hiệu năng.

## 9. Kết hợp projection/expansion với pagination và cursor

Giả sử:

```http
GET /v1/orders?status=paid&sort=-createdAt,id&limit=20&fields=id,status,totalMinor&expand=customer HTTP/1.1
Host: api.shop.example
```

Response minh họa:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "items": [
    {
      "id": "ORD-1042",
      "status": "paid",
      "totalMinor": 125000,
      "customer": {"id": "CUS-19", "displayName": "Nguyễn An"}
    }
  ],
  "page": {
    "limit": 20,
    "nextCursor": "opaque-cursor-abc"
  },
  "links": {
    "next": "/v1/orders?status=paid&sort=-createdAt%2Cid&limit=20&fields=id%2Cstatus%2CtotalMinor&expand=customer&cursor=opaque-cursor-abc"
  }
}
```

`nextCursor` là một **token minh họa**, không phải một thuật toán cursor thực. URI `links.next` được phép encode dấu phẩy dưới dạng `%2C`. Client nên dùng link đã được công bố nếu có, thay vì tự tách cursor hoặc xây lại URL theo phỏng đoán.

### 9.1. Truy vấn trang sau phải giữ nguyên ngữ cảnh

Pagination link hoặc cursor nên duy trì hoặc ràng buộc những yếu tố quyết định tập kết quả:

- Filter, sort và giới hạn trang nếu contract cho phép.
- Projection và expansion, để trang sau không bất ngờ trở thành response khác schema.
- Namespace/tenant và quyền đã xác thực.
- Quy tắc nhất quán và thời hạn hiệu lực của cursor.

Nếu client thay `status` hoặc `sort` giữa hai lần dùng cursor, API có thể từ chối cursor cũ hoặc coi đó là một truy vấn mới theo hợp đồng. Không mặc định cursor có thể dùng cho mọi query.

### 9.2. Sort ổn định với tie-breaker

`sort=-createdAt` một mình không bảo đảm thứ tự xác định khi nhiều orders có cùng `createdAt`. Thêm `id` làm tie-breaker có thể hỗ trợ phân trang ổn định:

```text
sort=-createdAt,id
```

Kể cả vậy, nếu dữ liệu được thêm/xóa/cập nhật trong lúc phân trang, kết quả có thể thay đổi tùy mô hình consistency. Cursor/keyset pagination thường giảm một số lỗi trùng/bỏ sót so với offset trên tập dữ liệu thay đổi, nhưng **không tự cung cấp snapshot nhất quán**. Muốn snapshot cần thêm cơ chế/version hoặc snapshot token được hệ thống hỗ trợ.

### 9.3. Cursor không phải dữ liệu đáng tin từ client

Một cursor có thể mã hóa vị trí, filter hoặc metadata. Không nên để lộ dữ liệu nhạy cảm trong token đọc được; không tin tenant/permission chỉ vì cursor chứa chúng. Nếu cursor được ký, cần kiểm tra tính toàn vẹn, expiry và ràng buộc scope. Dù token có vẻ “opaque”, server vẫn phải authorize mỗi request.

### 9.4. Expansion không thay thế phân trang collection con

Trang có 20 orders, mỗi order có 5.000 items: trả tất cả items có thể phá vỡ SLO dù `limit=20` hợp lệ. Với quan hệ lớn, API có thể trả `itemsCount` và `links.items`, yêu cầu consumer phân trang riêng. Nếu có embedded preview, nên gắn cờ `hasMore` và link tiếp; **không gọi preview là toàn bộ items**.

## 10. Bảo mật: fields và expand là yêu cầu, không phải giấy phép

Client có thể hỏi:

```text
GET /v1/orders/ORD-1042?fields=id,totalMinor,internalMargin
GET /v1/orders/ORD-1042?expand=customer.paymentMethods
```

Nhưng tên trường/quan hệ do client truyền **không cấp thêm quyền truy cập**. Server phải kiểm tra cả:

1. **Object-level authorization:** caller có được đọc `ORD-1042` không?
2. **Field/property-level authorization:** caller có được đọc `internalMargin` không?
3. **Relationship authorization:** caller có được xem customer/địa chỉ/dữ liệu liên quan không?
4. **Nested object authorization:** từng tài nguyên expanded có thuộc phạm vi hợp lệ không?
5. **Tenant boundaries:** filter/query và batch-loading phải luôn ràng buộc tenant tin cậy.

Đây là trọng tâm bảo mật chống **Broken Object Property Level Authorization**. Một field bị ẩn khỏi response mặc định **không** có nghĩa nó được phép xuất hiện nếu client thêm tên field vào query.

### 10.1. Từ chối hay lược bỏ trường không được phép?

Có hai chính sách có thể gặp:

- **Từ chối** request chọn field bị cấm, dùng lỗi an toàn như `403` hoặc lỗi truy vấn đã được công bố, không tiết lộ giá trị của field.
- **Lược bỏ** field bị cấm nhưng vẫn trả những dữ liệu được phép, nếu API đã cam kết behavior đó.

Hãy chọn nhất quán theo threat model. Trả một số thông điệp khác nhau cho field “có tồn tại nhưng bị cấm” và “không tồn tại” có thể làm lộ schema nhạy cảm. Với một API chặt chẽ, thường dễ hiểu hơn khi chỉ công bố **allowlist các field có thể chọn** và từ chối truy vấn ngoài danh sách đó.

### 10.2. Bảo vệ dữ liệu qua các đường gián tiếp

Ngay cả khi `customer.email` không được trả trực tiếp, dữ liệu có thể bị lộ thông qua:

- Lọc/sắp xếp trên field nhạy cảm rồi quan sát thứ tự hoặc số lượng kết quả.
- Metadata `totalCount` hoặc aggregate được tính từ bản ghi ngoài quyền.
- `links` hoặc IDs của các related resources ngoài phạm vi.
- Cache/key dùng chung giữa users/tenants.
- Thông báo lỗi quá chi tiết, `expand` path enumeration hoặc timing differences.

Vì vậy, bảo mật phải xem **toàn bộ query semantics**, không chỉ những trường xuất hiện trong JSON body.

### 10.3. Không dùng tên trường đầu vào để dựng SQL tùy ý

Một anti-pattern:

```javascript
// KHÔNG dùng nguyên danh sách fields do client gửi để tạo câu SQL:
const sql = "SELECT " + userFields.join(",") + " FROM orders";
```

Parameterized queries giúp ràng buộc **giá trị**, nhưng tên cột/biểu thức SQL động cần **mapping qua allowlist cấu trúc**. Không nối raw field names hoặc sort expressions vào SQL. Tương tự, các expansion paths phải map đến các quan hệ được code định nghĩa, không được chuyển trực tiếp thành ORM path tùy ý mà không kiểm soát.

## 11. Cache và ETag với nhiều biến thể representation

Hai request:

```text
GET /v1/orders/ORD-1042?fields=id,status
GET /v1/orders/ORD-1042?fields=id,status,totalMinor&expand=customer
```

có thể tạo **hai representations khác nhau** của cùng order. Cache cần phân biệt những response này; origin phải sinh validator/ETag theo semantics được công bố.

### 11.1. Query string là một phần URI và cache key

Với HTTP caching, target URI gồm query, nên hai URL có query khác nhau thường là các cache entries khác nhau. **`Vary` dùng cho những request header fields** ảnh hưởng lựa chọn representation, chẳng hạn `Accept-Language`; không dùng `Vary: fields` để thay việc phân biệt `fields` trong URI.

Nếu gateway “chuẩn hóa” hoặc bỏ query parameters khi tạo cache key, response có thể bị trả **sai projection hoặc expansion**. Với dữ liệu phân quyền riêng từng người, rủi ro còn lớn hơn: có thể lộ dữ liệu cross-tenant.

### 11.2. Auth và shared caching

Response theo người dùng/tenant cần lựa chọn chính sách cache rõ ràng:

```http
Cache-Control: private, no-store
```

Đây là lựa chọn bảo thủ cho dữ liệu đơn hàng nhạy cảm: `no-store` ngăn cache lưu theo chỉ thị. Một API khác có thể cho phép `private` caching cục bộ khi phù hợp. Shared cache có quy tắc riêng đối với request có `Authorization` và response directives; không tự bật `public` chỉ vì projection chỉ chọn vài trường.

### 11.3. ETag phụ thuộc representation

Nếu hai projections có content khác nhau, origin phải tránh sử dụng **cùng một strong ETag** cho hai representations khác byte mà client có thể so sánh như một representation duy nhất. ETag là validator opaque; cách sinh theo representation, content coding, version và những biến thể có liên quan phải tuân theo HTTP semantics.

Conditional GET có thể trả `304 Not Modified` cho request với `If-None-Match` phù hợp. `304` không mang representation mới; cache/client dùng lại **đúng biến thể đã lưu**. Không dùng ETag của `fields=id,status` để khẳng định nội dung `fields=id,status,totalMinor` chưa đổi nếu contract và cơ chế validator không cho phép.

### 11.4. Canonical query cho cache là con dao hai lưỡi

Nếu `fields=id,status` và `fields=status,id` được hợp đồng coi là tương đương, server có thể canonicalize để tăng cache hit. Tuy nhiên phải giữ đúng semantics: với sort, thứ tự trường thường có ý nghĩa; với query có parameter lặp hoặc chữ ký, thay đổi thứ tự/encoding tùy tiện có thể sai hoặc làm chữ ký thất bại.

## 12. Nhất quán dữ liệu: expanded relation không luôn là một snapshot

Giả sử server lấy order trước, rồi lấy customer sau đó 50 ms. Trong khoảng này customer cập nhật display name; response có thể kết hợp các dữ liệu ghi nhận ở thời điểm khác nhau. Với ứng dụng hiển thị, điều đó có thể chấp nhận; với **báo cáo tài chính hoặc quyết định nghiệp vụ**, nó có thể là vấn đề.

Các mức cam kết cần cân nhắc:

- **Best-effort current view:** trả dữ liệu tại các lần đọc, không hứa snapshot nguyên tử.
- **Transactionally consistent read:** nếu hệ quản trị và kiến trúc hỗ trợ, đọc các phần liên quan trong một snapshot phù hợp.
- **Precomputed/read-model snapshot:** dùng bản dựng cho nghiệp vụ cần một mốc nhất quán.
- **Versioned representation:** trả version/timestamp có thẩm quyền để consumer biết trạng thái đã được đọc.

Không phải HTTP GET có `expand` sẽ tự biến nhiều microservices thành một distributed transaction. Phải ghi rõ giới hạn consistency và liệu relation được expand là **hiện tại** hay **snapshot theo thời điểm order được tạo** (ví dụ địa chỉ giao hàng đã chốt).

### 12.1. Quan hệ lịch sử khác quan hệ hiện tại

Trong một đơn hàng, `customer.currentAddress` có thể khác `order.shippingAddressSnapshot`. Mở rộng `customer` không nên tự thay địa chỉ giao hàng lịch sử bằng địa chỉ hiện tại, vì hai giá trị có ngữ nghĩa khác nhau. Cần chọn resource relationship phù hợp domain trước khi nghĩ đến giảm payload.

## 13. Hợp đồng lỗi cho fields/expand

Mọi tham số truy vấn mới đều cần một error contract.

| Tình huống | Status có thể phù hợp | Problem code minh họa | Cách xử lý |
| --- | --- | --- | --- |
| `fields` chứa tên không hỗ trợ | `400` hoặc `422` theo contract | `UNKNOWN_FIELD` | Sửa fieldset. |
| `expand` chứa quan hệ không hỗ trợ | `400`/`422` | `UNKNOWN_EXPANSION` | Chỉ dùng relationship allowlist. |
| Độ sâu expansion quá lớn | `400`/`422` | `EXPANSION_DEPTH_EXCEEDED` | Giảm depth hoặc truy vấn quan hệ riêng. |
| Vượt cost budget được công bố | `400`/`422`, hoặc chính sách rate-limit riêng khi thích hợp | `QUERY_COST_EXCEEDED` | Giảm projection/expansion/page size. |
| Field/quan hệ bị cấm | `403` hoặc lỗi an toàn theo chính sách | `FIELD_NOT_ALLOWED` | Không thử đoán/khám phá field trái quyền. |
| Cursor không hợp lệ/hết hạn | `400`/`422`, theo contract | `INVALID_CURSOR` | Khởi động lại truy vấn theo hướng dẫn. |
| Tham số `limit` sai | `400`/`422` | `INVALID_PAGE_LIMIT` | Dùng range được hỗ trợ. |
| Phụ thuộc backend lỗi | `500`/`502`/`503`/`504` theo nguồn lỗi | `UPSTREAM_UNAVAILABLE` nếu app phát | Retry giới hạn theo method và deadline. |

**Không dùng `413 Content Too Large` một cách mặc định cho “response quá lớn”**: `413` mô tả tình huống request content lớn hơn mức server sẵn sàng xử lý. Khi query cost vượt chính sách, cần một lỗi/query contract thích hợp; cách chọn status phải được công bố và áp dụng nhất quán.

Problem Details theo RFC 9457:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.shop.example/problems/unsupported-expansion",
  "title": "Quan hệ yêu cầu mở rộng không được hỗ trợ",
  "status": 400,
  "code": "UNKNOWN_EXPANSION",
  "invalidParams": [
    {"name": "expand", "reason": "Đường dẫn quan hệ không hợp lệ."}
  ]
}
```

`code` và `invalidParams` là **extensions của API**, không phải required members của Problem Details. Không tiết lộ schema nội bộ hoặc thông tin riêng tư thông qua danh sách error details, nhất là với field bị cấm.

## 14. Thiết kế phiên bản và khả năng tương thích

Chọn trường và mở rộng quan hệ giúp bớt tải dữ liệu nhưng tăng số biến thể response. Điều đó làm **hợp đồng thay đổi phức tạp hơn**, không đơn giản hơn.

| Thay đổi API | Rủi ro với client cũ |
| --- | --- |
| Thêm field mới vào default projection | Payload lớn hơn; client strict parser có thể lỗi nếu không cho phép field lạ. |
| Đổi default projection bỏ field cũ | Client không gửi `fields` mất dữ liệu đang sử dụng. |
| Đổi tên field được chọn | Request `fields=...` cũ báo lỗi hoặc trả thiếu dữ liệu. |
| Đổi `expand` mặc định từ tắt sang bật | Tăng chi phí và dữ liệu được trả; có thể thay cache/authorization. |
| Đổi kiểu `customer` từ object thành array | Client cũ parse sai schema; cardinality thay đổi. |
| Thêm field nhạy cảm vào wildcard | Có thể lộ dữ liệu nếu `fields=*` được cho phép. |
| Giảm độ sâu tối đa không thông báo | Request hợp lệ trước đây bắt đầu thất bại. |
| Đổi format cursor/TTL | Client dùng next link/cursor cũ có thể thất bại. |
| Đổi quy tắc unknown fields từ lỗi sang bỏ qua | Client không còn biết request sai, có thể thiếu trường cần thiết. |

Nên ưu tiên **default projection ổn định**, **allowlist rõ**, metadata phiên bản/khấu hao (*deprecation*) khi thay behavior; contract tests phải kiểm cả response mặc định và từng field/expansion được dùng bởi consumer quan trọng.

### 14.1. Khi nào tạo endpoint/representation mới?

Nếu các nhu cầu có semantics khác biệt lớn, đôi khi nên tạo **resource hoặc read model riêng** thay vì một endpoint có hàng chục switch:

- `GET /v1/orders`: summary list.
- `GET /v1/orders/{id}`: chi tiết đơn.
- `GET /v1/orders/{id}/items`: collection con phân trang.
- `GET /v1/order-reports`: dữ liệu tổng hợp cho báo cáo.

Không nên coi lựa chọn field là lý do gom toàn bộ nghiệp vụ báo cáo, tìm kiếm và command vào một URL với ngôn ngữ truy vấn không giới hạn.

## 15. So sánh với JSON:API và GraphQL

### 15.1. JSON:API

JSON:API quy định các cấu trúc resource objects, relationships, compound documents và các tham số như:

```text
GET /articles?include=author,comments.author&fields[articles]=title,body&fields[people]=name
```

Cú pháp `include` và `fields[TYPE]` trong JSON:API được định nghĩa trong chính đặc tả, bao gồm tương tác với representation. Không nên gọi một API trả JSON object tùy ý là “JSON:API” chỉ vì nó dùng tên `include` hoặc `fields`.

### 15.2. GraphQL

GraphQL cho client chọn field và nested selections trong query document:

```graphql
query OrderSummary($id: ID!) {
  order(id: $id) {
    id
    status
    totalMinor
    customer {
      id
      displayName
    }
  }
}
```

GraphQL có hệ kiểu và cơ chế field selection riêng, có thể giúp tránh trả field không cần thiết. Tuy nhiên, **không tự giải quyết** N+1, data-level authorization, query depth/cost, caching hoặc over-fetching từ bên trong resolver. Cần schema, resolver, batching, authorization và resource limits phù hợp.

### 15.3. REST-style fields/expand có đủ không?

| Tiêu chí | REST-style HTTP với fields/expand | GraphQL |
| --- | --- | --- |
| Mức độ chủ động chọn field | Theo allowlist/param conventions của API. | Theo selection set trong schema. |
| Nested relationships | Theo danh sách expansion được cho phép. | Theo graph/schema được cho phép và query limits. |
| HTTP caching | Tận dụng GET URI/query và cache directives khi phù hợp. | Có thể cần thiết kế cache riêng theo operation/query/transport. |
| Độ đơn giản hợp đồng | Dễ quản trị nếu các projection/expansion hữu hạn. | Mạnh cho nhu cầu dữ liệu đa dạng nhưng cần quản lý query complexity. |
| Bảo mật & N+1 | Cần kiểm soát tại backend. | **Cũng cần** kiểm soát tại resolvers/backend. |

Chọn API style theo mục tiêu tích hợp, yêu cầu client và khả năng vận hành. **Đừng chọn vì tin rằng một framework hay giao thức tự động bảo vệ hiệu năng và quyền.**

## 16. Client: tạo request và xử lý response đúng schema

Ví dụ JavaScript:

```javascript
async function listPaidOrders(apiBase, token, cursor = null) {
  const url = new URL("/v1/orders", apiBase);
  url.searchParams.set("status", "paid");
  url.searchParams.set("sort", "-createdAt,id");
  url.searchParams.set("limit", "20");
  url.searchParams.set("fields", "id,status,totalMinor");
  url.searchParams.set("expand", "customer");
  if (cursor !== null) {
    url.searchParams.set("cursor", cursor);
  }

  const response = await fetch(url, {
    headers: {
      Authorization: "Bearer " + token,
      Accept: "application/json, application/problem+json"
    }
  });

  if (!response.ok) {
    // Production: kiểm tra Content-Type và parse Problem Details an toàn.
    throw new Error("HTTP " + response.status);
  }

  const data = await response.json();
  if (!Array.isArray(data.items) || !data.page) {
    throw new Error("Response không khớp collection contract");
  }
  return data;
}
```

**Điểm cần chú ý:**

- `URL` và `URLSearchParams` đảm nhiệm encoding query, tránh tự nối chuỗi hoặc double encoding.
- Không bắt client phải tự xây next cursor từ dữ liệu bên trong token; ưu tiên `links.next` nếu API cung cấp.
- Trường không được chọn sẽ **vắng mặt** trong representation: client phải dùng schema phù hợp, không tự giả định `null` hay `0`.
- Dù `customer` được yêu cầu expand, vẫn cần xét contract cho quan hệ không tồn tại hoặc bị từ chối theo quyền.
- Giới hạn retry, timeout, memory và lượng trang được quét; không gọi phân trang vô hạn khi UI chỉ cần vài bản ghi.

### 16.1. Không nhầm partial representation với partial update

Response `GET ...?fields=id,status` chỉ mô tả dữ liệu được đọc. Nếu client lấy object thiếu các trường khác rồi gửi nguyên làm `PUT /orders/{id}`, server có thể diễn giải PUT là thay thế representation và làm mất thông tin. **Field selection chỉ là tối ưu đọc, không phải cơ chế bảo đảm patch an toàn.** Khi cập nhật một phần, dùng PATCH đúng media type/contract hoặc PUT với representation đầy đủ đã được xác định, kèm precondition `If-Match` khi cần.

## 17. Server: mô hình triển khai allowlist và kiểm soát quyền

Pseudo-code TypeScript minh họa, không phải thư viện chạy production:

```typescript
const ORDER_FIELDS = new Set([
  "id", "status", "totalMinor", "currency", "createdAt", "customerId"
]);
const EXPANSIONS = new Set([
  "customer", "items", "items.product"
]);

function parseCommaList(raw: string | undefined): string[] | null {
  if (raw === undefined) return null;
  if (raw.trim() === "") throw badRequest("EMPTY_QUERY_PARAMETER");
  const values = raw.split(",").map((s) => s.trim());
  if (values.some((s) => !s)) throw badRequest("INVALID_QUERY_LIST");
  return [...new Set(values)];
}

async function listOrders(query: Query, auth: AuthContext) {
  const requestedFields = parseCommaList(query.fields)
    ?? ["id", "status", "totalMinor", "currency"];
  const expansions = parseCommaList(query.expand) ?? [];

  for (const field of requestedFields) {
    if (!ORDER_FIELDS.has(field)) throw badRequest("UNKNOWN_FIELD");
    if (!canReadOrderField(auth, field)) throw forbidden("FIELD_NOT_ALLOWED");
  }
  for (const expansion of expansions) {
    if (!EXPANSIONS.has(expansion)) throw badRequest("UNKNOWN_EXPANSION");
    if (!canExpandRelation(auth, expansion)) {
      throw forbidden("RELATION_NOT_ALLOWED");
    }
  }

  enforceQueryLimits({
    requestedFields, expansions, limit: query.limit
  });

  // Luôn ràng buộc tenant từ auth, không lấy tenantId tự khai trong query.
  const page = await orderRepository.findPage({
    tenantId: auth.tenantId,
    filter: validateFilter(query),
    sort: validateSort(query),
    limit: validateLimit(query.limit),
    cursor: validateCursor(query.cursor, auth)
  });

  // Triển khai thực: batch load related data, bảo vệ quyền từng object.
  const related = await loadPermittedRelationsBatched(
    page.items, expansions, auth
  );

  return {
    items: page.items.map((order) => projectOrder({
      order,
      fields: requestedFields,
      expansions,
      related,
      alwaysIncludeId: true
    })),
    page: {
      limit: page.limit,
      nextCursor: page.nextCursor
    }
  };
}
```

Đoạn mã nêu các **ranh giới kiểm soát**, chưa triển khai toàn bộ các function, truy vấn SQL, transactions, cursor signing, kiểm tra schema và nested fieldsets. Trong ứng dụng thật, cần:

- Validate query parameters trước khi sử dụng; quy định xử lý parameter lặp.
- Áp quyền trên resource **và trên thuộc tính/quan hệ**.
- Không đưa raw field names vào SQL; map qua những expressions được duyệt.
- Áp pagination vào **resource chính** trước khi ghép quan hệ một-nhiều.
- Giải quyết cùng một related ID xuất hiện nhiều lần bằng batching/dedup.
- Cân nhắc trường hợp relation biến mất/đổi trong lúc dựng response.
- Giới hạn kích thước kết quả và timeout; không chỉ giới hạn request body.

### 17.1. Tránh việc tự động “bù dữ liệu thiếu” ở server

Nếu client chọn `fields=id,status`, server không nên tùy tiện trả thêm `internalNotes` hoặc toàn bộ customer vì “ORM đã fetch sẵn”. **Projection phải thực sự kiểm soát những gì được serialize ra ngoài**; optimization tầng lưu trữ và quyền đọc là hai trách nhiệm khác nhau.

## 18. Mô tả fields/expand bằng OpenAPI 3.1

Đoạn minh họa dưới đây dùng comma-separated query arrays theo cách mô tả `style: form` và `explode: false` trong OpenAPI. Phần response thể hiện **projection có thể thay đổi**, nên các scalar fields tùy chọn không thể đều được khai báo `required`.

```yaml
openapi: 3.1.0
info:
  title: Orders Query API
  version: 1.0.0
servers:
  - url: https://api.shop.example/v1
paths:
  /orders:
    get:
      summary: Truy vấn danh sách đơn hàng
      description: >
        fields chọn scalar fields của order; expand yêu cầu nhúng
        các quan hệ được hỗ trợ. Server luôn trả id của order.
        limit áp dụng cho số orders, không áp cho expanded items.
        Caller phải có quyền đọc từng field và relationship.
      parameters:
        - name: fields
          in: query
          required: false
          style: form
          explode: false
          description: >
            Comma-separated sparse fieldset. Nếu bỏ qua,
            server dùng default projection. Trường không hợp lệ trả 400.
          schema:
            type: array
            uniqueItems: true
            maxItems: 12
            items:
              type: string
              enum: [id, status, totalMinor, currency, createdAt, customerId]
        - name: expand
          in: query
          required: false
          style: form
          explode: false
          description: >
            Comma-separated relationship paths; depth tối đa
            theo contract. items.product hàm ý items.
          schema:
            type: array
            uniqueItems: true
            items:
              type: string
              enum: [customer, items, items.product]
        - name: limit
          in: query
          schema:
            type: integer
            minimum: 1
            maximum: 100
            default: 20
        - name: cursor
          in: query
          schema:
            type: string
          description: Opaque cursor từ page.nextCursor/links.next.
      responses:
        "200":
          description: Trang kết quả, có thể không chứa đơn nào
          content:
            application/json:
              schema:
                type: object
                required: [items, page]
                properties:
                  items:
                    type: array
                    items:
                      $ref: "#/components/schemas/OrderProjection"
                  page:
                    type: object
                    required: [limit, nextCursor]
                    properties:
                      limit:
                        type: integer
                      nextCursor:
                        type: [string, "null"]
        "400":
          description: Field, expansion hoặc cursor không hợp lệ
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/Problem"
        "403":
          description: Không được phép truy vấn trường/quan hệ được yêu cầu
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/Problem"
components:
  schemas:
    OrderProjection:
      type: object
      required: [id]
      properties:
        id:
          type: string
        status:
          type: string
        totalMinor:
          type: integer
        currency:
          type: string
        createdAt:
          type: string
          format: date-time
        customerId:
          type: string
        customer:
          type: object
          properties:
            id:
              type: string
            displayName:
              type: string
        items:
          type: array
          items:
            type: object
            properties:
              sku:
                type: string
              quantity:
                type: integer
    Problem:
      type: object
      properties:
        type:
          type: string
          format: uri-reference
        title:
          type: string
        status:
          type: integer
        detail:
          type: string
        code:
          type: string
```

**Giới hạn mô hình hóa:** OpenAPI/JSON Schema mô tả tập field **có thể xuất hiện**, nhưng không tự chứng minh “nếu fields chứa X thì response chắc chắn có X”, cũng không tự kiểm tra allowlist theo quyền, độ sâu expansion, giới hạn SQL query hoặc không bị N+1. Những điều này cần `description`, ví dụ, rules nghiệp vụ và **contract/integration tests**.

Nếu API chọn `fields[customer]` hoặc nested fieldsets, cần khai báo tương ứng (có thể dùng thêm parameter name literal `fields[customer]`), không mặc định tooling hiểu từ `fields`. Với expansion `items.product`, schema production cần mô tả đầy đủ product summaries, nullability, giới hạn collection con và consistency — phần rút gọn trên tập trung vào nguyên tắc.

## 19. Kiểm thử hợp đồng từ client đến database

| Tình huống | Request/điều kiện | Kỳ vọng |
| --- | --- | --- |
| Default projection | Không có `fields`/`expand` | Chỉ trả các trường mặc định được công bố, không leak relationship. |
| Sparse fieldset | `fields=id,status` | Có `id`, `status`; những scalar fields khác không tự xuất hiện. |
| Field lạ | `fields=id,unknown` | Lỗi query có mã ổn định, không bỏ qua âm thầm. |
| Field nhạy cảm | `fields=internalMargin` | Không truy cập trái quyền, dù có tên field đúng nội bộ. |
| Expand một quan hệ | `expand=customer` | Schema customer summary và quyền đúng. |
| Expand nested | `expand=items.product` | Không lặp query N+1 ngoài giới hạn thiết kế, dữ liệu đúng. |
| Expand quá sâu | `expand=customer.orders.items.product` | Bị từ chối theo allowlist/depth, không recursion tùy ý. |
| One-to-many lớn | Order có hàng nghìn items | Không âm thầm cắt dữ liệu; trả lỗi/chuyển sang pagination riêng theo contract. |
| Pagination chính | `limit=20&expand=items` | **20 orders** theo limit, không bị nhân bản vì JOIN. |
| Trang rỗng | Query hợp lệ không có order | `200` + `{"items":[]}` theo schema. |
| Query đổi giữa trang | Cursor tạo với filter A, dùng với filter B | Bị ràng buộc/từ chối theo policy; không trộn hai tập kết quả. |
| Stable ordering | Nhiều orders cùng `createdAt` | Thứ tự phân trang có tie-breaker và test concurrency. |
| Cache biến thể | Hai fieldsets khác nhau | Cache/ETag không trả representation nhầm. |
| Tenant separation | Batch expand nhiều related IDs | Không leak customer hoặc item của tenant khác. |
| Proxy decode | `fields[customer]` và query lặp | Gateway và API hiểu thống nhất hoặc từ chối input mơ hồ. |
| Backward compatibility | Thêm field/đổi default projection | Các consumer quan trọng vẫn đáp ứng contract. |

### 19.1. Đo hiệu năng qua nhiều cấp tải

Không chỉ test một order. Cần đo trang 1/20/100 orders, số items trung bình và trường hợp xấu nhất, lựa chọn expand phổ biến. Theo dõi:

- Response payload bytes sau nén và trước nén.
- Số SQL queries, rows đọc, CPU, memory và thời gian serialization.
- Latency p50/p95/p99 theo nhóm fields/expands.
- Cache hit rate, hit ratio theo canonical query variants.
- Tỷ lệ `UNKNOWN_EXPANSION`, `QUERY_COST_EXCEEDED` và deadline exceeded.
- Số request/trang client cần để hoàn tất tác vụ giao diện.
- Mức độ dữ liệu bị over-fetching hoặc under-fetching qua telemetry được bảo vệ quyền riêng tư.

Giảm byte nhưng tăng gấp 10 số round trips hoặc CPU backend có thể làm trải nghiệm tổng thể **chậm hơn**, dù response đơn lẻ trông nhỏ hơn.

## 20. Case study: danh sách đơn nhanh nhưng trang chi tiết bị nghẽn

### 20.1. Vấn đề

Ứng dụng quản trị thêm một màn hình hiển thị 100 orders và tên sản phẩm của tất cả items. Đội phát triển thay request từ:

```text
GET /v1/orders?limit=100
```

thành:

```text
GET /v1/orders?limit=100&expand=customer,items.product
```

Backend triển khai expansion bằng ORM lazy loading: lấy 100 orders, lần lượt lấy customer, items và product cho từng item. Với trung bình 10 items mỗi order, request có thể sinh hàng nghìn database operations và payload cực lớn. Ở giờ cao điểm, API latency tăng, gateway trả `504`, client retry và tiếp tục gây tải.

### 20.2. Vì sao chỉ giảm fields chưa đủ?

Client đổi tiếp sang `fields=id,status` nhưng vẫn yêu cầu `expand=items.product`. Payload của order root giảm, song các collection con vẫn lớn, N+1 không biến mất. Ngoài ra, `limit=100` chỉ giới hạn orders, không giới hạn items.

### 20.3. Thiết kế lại

1. Xác định màn hình thực sự cần **summary** hay mọi item chi tiết. Nếu chỉ cần “top 3 sản phẩm”, tạo read model/summary có nghĩa nghiệp vụ, không giả dạng toàn bộ items.
2. Công bố allowlist `fields`/`expand`, default projection nhỏ và max depth.
3. Đặt page size và **cost budget** có giới hạn theo SLO; từ chối query không hỗ trợ.
4. Chọn primary order IDs trước khi batch loading customer/items/product.
5. Cung cấp `GET /orders/{id}/items` phân trang cho đơn có nhiều dòng hàng.
6. Giữ nguyên filter/sort/fields/expand trong `links.next` và ràng buộc cursor với đúng query/tenant.
7. Kiểm tra field-level/relationship authorization, cache policy và ETag theo projection.
8. Đo p95/p99, payload bytes, số SQL queries và tỷ lệ client phải gọi nhiều request.

**Kết quả kỳ vọng:** trang danh sách chỉ tải dữ liệu cần; trang chi tiết tải thêm theo yêu cầu; hệ thống tránh N+1 và không âm thầm trả thiếu quan hệ. Đây là sự kết hợp giữa **thiết kế hợp đồng** và **quản trị chi phí truy vấn**.

## 21. Bài tập thực hành

**Bài 1 — Phân biệt filter và projection.** Request `GET /orders?status=paid&fields=id,totalMinor` quyết định hai yếu tố nào? Nó có yêu cầu trả chỉ các đơn mang `status=paid` và chỉ hai field không?

**Bài 2 — Quan hệ một-nhiều.** Một trang trả 20 orders, mỗi order có 500 items. Client gửi `expand=items`. Vì sao `limit=20` chưa đủ để bảo đảm payload nhỏ? Bạn đề xuất contract gì?

**Bài 3 — Field không được phép.** Client bình thường thêm `fields=internalMargin` vào query. Nếu field có thật trong database thì API có được trả nó không? Cần kiểm tra những quyền nào?

**Bài 4 — Nested expansion.** So sánh `expand=customer` với `expand=items.product`. Tình huống nào dễ gây N+1 hoặc payload lớn hơn, và cần giới hạn gì?

**Bài 5 — Fieldset và expansion.** Với contract bài học, `GET /orders/O-1?fields=id,status&expand=customer` có thể trả thêm `customer` dù nó không nằm trong `fields` không? Nếu API khác dùng quy tắc chặt hơn thì sao?

**Bài 6 — Phân trang với JOIN.** SQL JOIN orders và order_items rồi `LIMIT 20` trên số dòng JOIN. Vì sao trang có thể trả ít hơn 20 orders? Đề xuất thứ tự truy vấn.

**Bài 7 — Cursor.** Client nhận cursor khi dùng `sort=-createdAt,id` và `status=paid`. Sau đó gửi cursor với `status=cancelled`. Server nên làm gì?

**Bài 8 — Cache.** Response A có `fields=id,status`; response B có `fields=id,status,totalMinor&expand=customer`. Một gateway bỏ query khi tạo cache key. Rủi ro gì? `Vary` có tự sửa lỗi không?

**Bài 9 — Strong ETag.** Hai projections có bytes khác nhau nhưng server phát cùng một strong ETag. Có vấn đề gì nếu client tái sử dụng validator sai biến thể?

**Bài 10 — Bảo mật gián tiếp.** Một field nhạy cảm không được trả trong body nhưng client vẫn được sort và lọc theo field đó. Có thể xảy ra rò rỉ thông tin không?

**Bài 11 — Query quá đắt.** Client yêu cầu expansion depth 5 trong khi contract tối đa 2. Server có nên âm thầm bỏ các bước từ depth 3 rồi trả `200` không? Đề xuất lỗi.

**Bài 12 — GraphQL.** Chuyển endpoint sang GraphQL có tự loại bỏ vấn đề N+1 và quyền đọc nested customer không? Tại sao?

<details>
<summary>Gợi ý đáp án</summary>

1. `status=paid` lọc **bản ghi**; `fields=id,totalMinor` chọn **trường**. Theo contract đã cho, server luôn thêm `id` và trả tập orders phù hợp filter, mỗi order chỉ có các scalar fields đã chọn.
2. Một trang vẫn có thể nhúng 10.000 items. Giới hạn/chia trang collection con, dùng link tới `/orders/{id}/items` hoặc bounded preview có `hasMore`; không tự cắt rồi giả là đầy đủ.
3. Không. Phải kiểm tra quyền đọc order, quyền trên property `internalMargin`, tenant và các quan hệ liên quan. Trường không public có thể bị từ chối bất kể tên có thật trong DB.
4. `items.product` có thể mở rộng nhiều items và nhiều products; dễ tạo N+1 hơn quan hệ customer đơn, nhưng còn phụ thuộc dữ liệu/triển khai. Giới hạn path/depth/cardinality/cost và dùng batching.
5. Có, vì **contract minh họa chọn expansion bổ sung field**. API khác có thể yêu cầu relationship thuộc fieldset; hai lựa chọn phải được mô tả rõ, không được suy từ HTTP.
6. Một order có thể chiếm nhiều dòng JOIN nên LIMIT 20 giới hạn **dòng**, không phải 20 orders. Chọn 20 order IDs trước theo filter/sort/cursor, sau đó batch load các quan hệ cho đúng tập ID.
7. Nên từ chối cursor hoặc coi là query mới theo policy, không tiếp tục một chuỗi phân trang có filter bị đổi. Cursor phải gắn với ngữ cảnh query và quyền.
8. Gateway có thể trả sai projection/quan hệ, thậm chí lộ dữ liệu. Query là một phần của target URI/cache key; `Vary` liên quan request headers, không thay thế việc giữ các query parameters.
9. Strong validator biểu thị cùng representation theo luật HTTP; hai representations khác byte không nên bị xem như một strong entity tag tương đương. Sinh/cấu hình validator theo đúng variants và kiểm thử `304`.
10. Có. Bằng cách so sánh thứ tự, số kết quả hoặc timing, client có thể suy dữ liệu nhạy cảm. Authorization phải bảo vệ cả filter/sort/aggregate/query results.
11. Không nên tự cắt thiếu mà không báo. Trả lỗi query có cấu trúc như `400`/`422` với `EXPANSION_DEPTH_EXCEEDED` theo contract, đồng thời chỉ ra cách giảm yêu cầu an toàn.
12. Không. GraphQL chỉ cung cấp selection syntax và schema; resolver, batching, depth/cost limits và object/field-level authorization vẫn cần được xây đúng.

</details>

## 22. Checklist cho provider và consumer

1. **Định nghĩa mục tiêu:** client cần những field và relationship nào cho từng màn hình/quy trình tích hợp?
2. **Tách khái niệm:** filtering, sorting, pagination, field projection và expansion có quy tắc riêng, không được nhập nhằng.
3. **Default projection:** không có `fields` sẽ trả gì; trường nào luôn hiện diện; response rỗng dùng schema nào?
4. **Field allowlist:** tên/kiểu, case, field lạ, field trùng, fieldset nested và giới hạn số trường được công bố?
5. **Expansion allowlist:** quan hệ nào được phép, depth/cardinality/cost tối đa bao nhiêu; có cơ chế phát hiện vòng?
6. **Quan hệ lớn:** một-nhiều có pagination riêng hay preview với dấu hiệu rõ ràng? Không âm thầm cắt dữ liệu.
7. **Quyền:** object/field/relationship/nested authorization kiểm tra dựa vào tenant/identity tin cậy, không chỉ request query?
8. **Chi phí thực:** backend có N+1, join multiplication, tải quá mức hoặc read model phù hợp không?
9. **Phân trang:** `limit` là số resource chính; cursor/next link giữ filter, sort, projection, expansion và scope?
10. **Tính nhất quán:** các related representations là snapshot chung hay current best-effort; việc này có ảnh hưởng nghiệp vụ không?
11. **Cache:** query được giữ đúng trong cache key; `ETag`, `Vary` và `Cache-Control` theo biến thể và quyền?
12. **Lỗi:** unknown fields, forbidden expansions, invalid cursor, depth/cost limit có mã và hướng xử lý rõ?
13. **Tương thích:** thay default projection, field names, expansion shapes/limits có ảnh hưởng client cũ không?
14. **Kiểm thử:** xác minh schema, bảo mật, hiệu năng, pagination dưới cạnh tranh và hoạt động thực qua gateway/database?

## 23. Tài liệu tham khảo và kết luận

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): GET, representation, status, validators và conditional requests.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): cache key, freshness, `Vary` và việc tái sử dụng representations.
- [RFC 3986 — URI Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986): URI/query, encoding và cách diễn giải request target.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457): lỗi truy vấn có cấu trúc với `application/problem+json`.
- [OpenAPI Specification 3.1](https://spec.openapis.org/oas/v3.1.0.html): query parameters, `style: form`, `explode: false`, response schemas.
- [JSON:API — Fetching Includes](https://jsonapi.org/format/#fetching-includes) và [Sparse Fieldsets](https://jsonapi.org/format/#fetching-sparse-fieldsets): ví dụ chuẩn có ngữ nghĩa cụ thể cho `include` và `fields[TYPE]`.
- [GraphQL Specification](https://spec.graphql.org/October2021/): selection sets và fields trong một mô hình API khác.
- [OWASP API Security Top 10 (2023) — Broken Object Property Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa3-broken-object-property-level-authorization/): rủi ro đọc/ghi thuộc tính không được cấp quyền.

**Điểm ghi nhớ:** **Chọn trường** quyết định *những thuộc tính nào* được trả; **mở rộng quan hệ** quyết định *những tài nguyên liên quan nào* được nhúng. Cả hai có thể giảm round trips và dữ liệu thừa, nhưng cũng có thể tạo N+1, payload bùng nổ, rò quyền và sai pagination nếu thiếu giới hạn. Một API tích hợp đáng tin cậy phải công bố **allowlist, semantics, ngân sách truy vấn, phân trang, quyền, lỗi và quy tắc tương thích** — không chỉ thêm tham số `fields` hoặc `expand` vào URL.
