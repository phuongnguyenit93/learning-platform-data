# Xác định ranh giới nghiệp vụ và hệ thống sở hữu dữ liệu

## 1. Vì sao phải xác định ranh giới trước khi thiết kế API?

Một doanh nghiệp bán hàng sử dụng nhiều hệ thống: CRM lưu thông tin khách hàng, OMS quản lý đơn hàng, WMS quản lý kho, hệ thống thanh toán ghi nhận giao dịch và ứng dụng di động phục vụ người mua. Khi ứng dụng cần hiển thị đơn hàng cùng trạng thái thanh toán, tồn kho và địa chỉ giao hàng, câu hỏi đầu tiên thường là “Cần gọi endpoint nào?”. Tuy nhiên, nếu chưa trả lời được **dữ liệu nào thuộc trách nhiệm của hệ thống nào** và **ai có quyền thay đổi nó**, API dễ trở thành tập hợp các lệnh ghi chéo, các bản sao mâu thuẫn và các quy tắc nghiệp vụ phân tán.

Ví dụ: OMS được thiết kế để quản lý vòng đời đơn hàng, nhưng một API ở CRM lại cho phép cập nhật trực tiếp `orders.status`. Khi CRM tự đổi đơn thành `SHIPPED` mà WMS chưa xác nhận xuất kho, các hệ thống cùng hiển thị trạng thái khác nhau; không ai biết đâu là kết quả đáng tin để xử lý khiếu nại.

Vì vậy, trước khi định nghĩa đường dẫn HTTP, cấu trúc JSON hoặc mã lỗi, nhóm tích hợp cần xác định:

1. **Ranh giới nghiệp vụ:** mỗi miền chịu trách nhiệm cho quy tắc và quyết định nào?
2. **Hệ thống có thẩm quyền:** hệ thống nào xác lập giá trị chính thức của từng loại dữ liệu ở từng giai đoạn?
3. **Quyền đọc và quyền ghi:** ai được yêu cầu hành động, ai kiểm tra quy tắc, ai thực hiện thay đổi?
4. **Hợp đồng tích hợp:** API trao đổi những dữ kiện và hành động gì; cách xử lý lỗi, độ trễ, đồng bộ và tương thích ra sao?

Bài học nằm trong mạch **xác định nhu cầu tích hợp và phạm vi hợp đồng** của `INTEGRATION_API_FUNDAMENTALS`: xây nền tảng xem API như hợp đồng giao tiếp giữa các hệ thống, cân nhắc cả bảo mật, độ tin cậy, hiệu năng và nhu cầu sử dụng thực tế. Sau bài này, người học có thể xây bản đồ ranh giới nghiệp vụ, lập ma trận quyền sở hữu dữ liệu, phân biệt bản ghi nguồn với bản sao phục vụ đọc, và chuyển các quyết định đó thành hợp đồng API rõ trách nhiệm.

## 2. Phân biệt ranh giới nghiệp vụ, ranh giới kỹ thuật và hệ thống sở hữu

### 2.1. Ranh giới nghiệp vụ nói về trách nhiệm và quy tắc

Một **ranh giới nghiệp vụ** xác định tập khái niệm, quy tắc và quyết định mà một đơn vị nghiệp vụ chịu trách nhiệm. Trong Domain-Driven Design, khái niệm *bounded context* giúp phân định một mô hình và ngôn ngữ có ý nghĩa nhất quán bên trong phạm vi nhất định. Không bắt buộc mỗi bounded context tương ứng một microservice, một database hoặc một team.

Ví dụ, từ “trạng thái” có các ý nghĩa khác nhau:

- **Đơn hàng (Order Management):** `CREATED`, `CONFIRMED`, `CANCELLED` là vòng đời thương mại của đơn.
- **Thanh toán (Payments):** `AUTHORIZED`, `CAPTURED`, `REFUNDED` mô tả giao dịch tiền.
- **Hoàn tất đơn (Fulfillment):** `PICKED`, `PACKED`, `HANDED_OVER` mô tả việc xử lý hàng.
- **Giao vận (Delivery):** `IN_TRANSIT`, `DELIVERED`, `FAILED_DELIVERY` mô tả việc vận chuyển.

Việc mọi hệ thống đều có trường `status` không đồng nghĩa chúng chia sẻ một máy trạng thái. Nếu gộp tất cả vào một `orders.status` rồi cho nhiều hệ thống sửa, hợp đồng sẽ mất ý nghĩa. Thiết kế tốt giữ các trạng thái theo ngữ cảnh, sau đó xác định cách tổng hợp chúng thành thông tin hiển thị cho người dùng.

### 2.2. Ranh giới kỹ thuật không tự quyết định quyền sở hữu dữ liệu

Một service có thể triển khai nhiều chức năng của cùng miền; một miền có thể được hiện thực qua nhiều service; một database có thể chứa nhiều schema của những miền khác nhau. **Quyền sở hữu nghiệp vụ không được suy ra chỉ từ vị trí lưu trữ, tên bảng hoặc đường dẫn URL.**

Ví dụ: kho dữ liệu phân tích (data warehouse) chứa bản sao của đơn hàng từ OMS. Warehouse lưu trữ dữ liệu vật lý nhưng không vì thế có quyền sửa trạng thái đơn hàng trong OMS. Ngược lại, một hệ thống hiện hành có thể đang giữ dữ liệu lịch sử của nhiều miền; cần làm rõ thẩm quyền theo từng đối tượng và trường dữ liệu trước khi tách hệ thống.

### 2.3. Bốn khái niệm dễ bị nhầm

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| **Business owner** | Vai trò/nhóm quyết định chính sách và quy tắc của dữ liệu | Bộ phận tài chính sở hữu quy tắc ghi nhận thanh toán. |
| **System of record** | Hệ thống ghi nhận hồ sơ chính thức theo phạm vi đã thỏa thuận | Ledger thanh toán lưu bản ghi giao dịch tài chính chính thức. |
| **Authoritative source** | Nguồn được các bên công nhận là nơi quyết định giá trị đúng của một dữ kiện | OMS quyết định trạng thái hủy đơn; WMS quyết định số lượng tồn thực tế. |
| **Read model/replica/cache** | Bản sao để truy vấn, tìm kiếm, báo cáo hoặc tăng tốc đọc | Search index có tên và giá sản phẩm được đồng bộ từ danh mục. |

Trong nhiều trường hợp, system of record và nguồn có thẩm quyền là một hệ thống, nhưng không phải mọi quyết định đều đơn giản như vậy. Một đơn hàng có thể giữ *snapshot* địa chỉ giao nhận lúc đặt đơn, trong khi CRM là nguồn có thẩm quyền cho **địa chỉ liên hệ hiện tại**. Hai giá trị khác nhau không mặc nhiên là lỗi đồng bộ: chúng mô tả hai sự thật nghiệp vụ khác nhau. Phải xác định dữ kiện, thời điểm hiệu lực và mục đích sử dụng trước khi gắn nhãn “nguồn sự thật”.

## 3. Tìm ranh giới từ hành vi nghiệp vụ, không bắt đầu từ bảng dữ liệu

Để khám phá ranh giới, chọn một luồng nghiệp vụ cụ thể và hỏi **ai thực sự chịu trách nhiệm quyết định** trong từng bước. Ví dụ luồng mua hàng:

```mermaid
flowchart LR
    A[Người mua đặt hàng] --> B[OMS tiếp nhận đơn]
    B --> C[Inventory xác nhận khả dụng]
    B --> D[Payments xử lý thanh toán]
    C --> E[Fulfillment chuẩn bị hàng]
    D --> B
    E --> F[Delivery giao hàng]
    F --> B
```

Sơ đồ biểu diễn các tương tác ở mức nghiệp vụ, chưa xác định giao thức. Mũi tên từ Payments về OMS có thể là API response hoặc event tùy yêu cầu; điều quan trọng là **Payments quyết định kết quả giao dịch tiền, OMS dùng kết quả đó để quyết định bước tiếp theo của đơn hàng**.

Khi khảo sát, thực hiện lần lượt:

1. **Liệt kê năng lực nghiệp vụ:** quản lý khách hàng, nhận đơn, tính giá, giữ tồn kho, thu tiền, giao hàng, hoàn tiền.
2. **Xác định sự kiện và quyết định:** “đơn được xác nhận” dựa vào điều kiện nào; ai cho phép hủy; ai xác nhận đã giao?
3. **Phân biệt dữ kiện gốc và dữ kiện tổng hợp:** trạng thái thanh toán do Payments xác lập, còn “đủ điều kiện giao hàng” có thể do OMS tổng hợp theo chính sách riêng.
4. **Nhận diện bất biến nghiệp vụ (*invariant*):** không thu tiền hai lần cho cùng một lệnh; không giao quá số lượng đã cấp phát; đơn đã hủy không tiếp tục đi qua luồng xử lý bình thường.
5. **Gán nơi thực thi bất biến:** hệ thống chịu trách nhiệm phải kiểm soát thay đổi, kể cả khi yêu cầu xuất phát từ bên ngoài.
6. **Đối chiếu tổ chức và hệ thống hiện hữu:** ghi lại nơi dữ liệu đang được lưu, bộ phận phụ trách và các luồng trao đổi đang chạy; xác định các chỗ trách nhiệm chồng chéo để cần quyết định rõ hơn.

Một dấu hiệu đáng chú ý là hai hệ thống cùng tuyên bố “quản lý khách hàng”. Không vội chọn một bên làm nguồn cho *mọi trường*. Thay vào đó, tách thành thông tin định danh, địa chỉ liên hệ, mức độ thành viên, hạn mức tín dụng, sự đồng ý nhận quảng cáo. Mỗi nhóm dữ liệu có thể thuộc thẩm quyền khác nhau.

## 4. Lập ma trận sở hữu dữ liệu và quyền ra quyết định

Một ma trận cụ thể giúp chuyển thảo luận mơ hồ thành hợp đồng có thể kiểm tra. Dưới đây là ví dụ giả định cho hệ sinh thái bán hàng; cần hiệu chỉnh theo tổ chức thật.

| Dữ liệu hoặc quyết định | Nguồn có thẩm quyền | Được phép yêu cầu thay đổi | Ai áp dụng quy tắc và ghi kết quả | Bên tiêu thụ/bản sao |
|---|---|---|---|---|
| Hồ sơ liên hệ hiện tại | CRM | Khách hàng, nhân viên hỗ trợ được ủy quyền | CRM | OMS, marketing, ứng dụng |
| Danh mục và giá niêm yết | Catalog/Pricing | Nhóm sản phẩm/định giá | Catalog/Pricing | Web, POS, search index |
| Đơn hàng và quyền hủy đơn | OMS | Người mua, CS, hệ thống xử lý được ủy quyền | OMS | CRM, ứng dụng, báo cáo |
| Tồn khả dụng hoặc kết quả giữ hàng | Inventory | OMS yêu cầu giữ/giải phóng theo chính sách | Inventory | OMS, storefront |
| Kết quả thu tiền, hoàn tiền | Payments | OMS yêu cầu thu; bộ phận liên quan yêu cầu hoàn | Payments | OMS, kế toán, ứng dụng |
| Hành trình giao hàng | Delivery | Hãng vận chuyển hoặc nhân viên giao nhận được ủy quyền | Delivery | OMS, CS, ứng dụng |
| Tình trạng giao hàng tổng hợp của đơn | OMS, theo quy tắc tổng hợp được công bố | Dữ kiện từ Delivery và các hệ thống liên quan | OMS | Giao diện và báo cáo |

**Tách người có quyền ra lệnh và hệ thống được quyền ghi** là bước thiết yếu. Ứng dụng người mua có thể gửi `POST /orders` để *yêu cầu* tạo đơn nhưng không được tự chèn hàng vào database OMS. Tương tự, OMS có thể yêu cầu Payments hoàn tiền, nhưng Payments phải kiểm tra chính sách tiền và quyết định kết quả chính thức. Một yêu cầu được xác thực không đồng nghĩa tự động được chấp nhận về mặt nghiệp vụ.

Ma trận cần mô tả thêm khi có trường hợp đặc biệt:

- **Thời điểm hiệu lực:** giá hiện tại khác giá đã chốt ở dòng đơn; địa chỉ CRM khác snapshot giao hàng của đơn.
- **Chủ sở hữu phụ thuộc vòng đời:** trước khi thanh toán, một trường có thể sửa bởi người mua; sau khi xác nhận, chỉ luồng nghiệp vụ kiểm soát mới được thay đổi.
- **Nguồn ngoài doanh nghiệp:** dữ liệu địa chỉ từ nhà vận chuyển hoặc tỷ giá từ nhà cung cấp có thể là dữ kiện tham khảo, không nhất thiết là giá trị cuối cùng doanh nghiệp dùng để hạch toán.
- **Dữ liệu dẫn xuất:** `order.totalAmount` do OMS tính từ dòng đơn, chiết khấu và thuế; không nên cho client sửa trực tiếp như dữ liệu nhập tự do.

## 5. Chuyển quyền sở hữu thành hợp đồng API

Khi đã rõ trách nhiệm, định nghĩa API theo **hành động được phép tại đúng ranh giới**. Hợp đồng chỉ cấp cho client năng lực yêu cầu, còn hệ thống sở hữu vẫn giữ quyền kiểm tra và quyết định thay đổi.

### 5.1. Truy vấn từ bên ngoài ranh giới: đọc dữ liệu được công bố

Một ứng dụng chăm sóc khách hàng cần biết trạng thái đơn và thông tin thanh toán:

```http
GET /v1/orders/o_204 HTTP/1.1
Host: orders.example.test
Authorization: Bearer <access_token>
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "id": "o_204",
  "orderStatus": "CONFIRMED",
  "paymentSummary": {
    "status": "CAPTURED",
    "lastSyncedAt": "2026-11-26T02:40:00Z"
  },
  "totalAmount": 350000,
  "currency": "VND"
}
```

Đây là một **read model tổng hợp** do OMS công bố. Trường `paymentSummary.status` là bản phản ánh dữ kiện từ Payments, không mặc nhiên chứng minh OMS sở hữu trạng thái giao dịch gốc. `lastSyncedAt` báo độ trễ của bản sao; nếu nghiệp vụ đòi hỏi xác nhận thanh toán tức thời, client cần hợp đồng phù hợp hơn với Payments hoặc endpoint OMS có cam kết đọc đã kiểm chứng. Không nên giả định một response HTTP tổng hợp là phép đọc nhất quán tức thời trên tất cả hệ thống.

### 5.2. Thay đổi phải đi qua hệ thống chịu trách nhiệm

Ví dụ, người mua muốn hủy đơn:

```http
POST /v1/orders/o_204/cancellation-requests HTTP/1.1
Host: orders.example.test
Authorization: Bearer <access_token>
Content-Type: application/json
Idempotency-Key: cancel-o_204-req_108

{
  "reason": "CHANGED_MIND"
}
```

OMS kiểm tra trạng thái đơn, quyền hủy, thời hạn cho phép và những bước đã thực hiện ở Inventory, Fulfillment hoặc Payments. Ví dụ có thể trả `202 Accepted` cùng ID yêu cầu để khách theo dõi nếu xử lý bất đồng bộ:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /v1/orders/o_204/cancellation-requests/cr_108

{
  "requestId": "cr_108",
  "status": "PENDING"
}
```

`202 Accepted` chỉ có nghĩa yêu cầu được tiếp nhận để xử lý, **không bảo đảm đơn đã hủy thành công**. API phải công bố nơi kiểm tra trạng thái, các kết quả có thể xảy ra, cách chống lặp qua `Idempotency-Key` và cách thông báo khi nghiệp vụ từ chối. Không để CRM hoặc ứng dụng tự ghi `orderStatus = CANCELLED` vào bất kỳ kho dữ liệu OMS nào.

### 5.3. Quy định rõ phần thuộc phạm vi và ngoài phạm vi

Hợp đồng `Orders API` có thể công bố: đọc đơn, tạo yêu cầu tạo/hủy đơn, xem yêu cầu hủy và phát sự kiện thay đổi đơn. Hợp đồng đó **không trực tiếp cung cấp chức năng thu tiền, sửa số dư ví, điều chỉnh tồn kho vật lý hoặc đổi địa chỉ liên hệ toàn cục của khách**. Những yêu cầu này chuyển đến các miền chịu trách nhiệm bằng các hợp đồng riêng, dù giao diện cuối cùng thể hiện trong cùng một quy trình trải nghiệm.

Phần ngoài phạm vi cần được ghi cụ thể, vì thiếu nó thường dẫn đến việc các bên tự suy luận trách nhiệm từ URL hoặc từ tên microservice.

## 6. Sở hữu dữ liệu không đồng nghĩa cấm sao chép dữ liệu

Hệ thống tìm kiếm cần bản sao của sản phẩm để trả kết quả nhanh; báo cáo tài chính cần dữ liệu đơn hàng để đối soát; màn hình chăm sóc khách hàng cần tổng hợp đơn, giao hàng và hoàn tiền. Sao chép dữ liệu là một nhu cầu tích hợp hợp lệ, miễn là phân biệt được **ai được quyền quyết định bản ghi chính thức** và **ai chỉ giữ dữ liệu để đọc**.

Một luồng đồng bộ điển hình:

```mermaid
flowchart LR
    P[Catalog/Pricing<br/>Nguồn có thẩm quyền] -->|ProductUpdated event| E[Message broker]
    E -->|Consumer đồng bộ| S[Search index<br/>Bản sao chỉ đọc]
    S -->|Search API| W[Ứng dụng mua hàng]
    W -->|Tạo đơn theo giá được kiểm tra lại| O[OMS]
    O -->|Xác nhận chính sách giá| P
```

Search index có thể đọc nhanh, nhưng có độ trễ sau sự kiện cập nhật. Khi người mua chốt đơn, OMS phải kiểm tra điều kiện giá/tồn với nơi có thẩm quyền theo hợp đồng nghiệp vụ; không lấy giá hiển thị trong search index làm kết quả thanh toán bất biến.

### 6.1. Những thuộc tính cần công bố khi đồng bộ

| Câu hỏi | Ví dụ điều khoản trong hợp đồng |
|---|---|
| Dữ liệu nguồn nào? | Catalog/Pricing sở hữu `productId`, `listPrice`, `currency`. |
| Đẩy hay kéo dữ liệu? | Consumer nhận sự kiện `ProductPriceChanged`, hoặc gọi `GET /v1/products/{id}`. |
| Bản sao có được ghi ngược không? | Search index chỉ đọc, không gửi thao tác chỉnh giá. |
| Dữ liệu mới chậm tối đa bao lâu? | Mục tiêu cập nhật trong 30 giây với 99% sự kiện trong điều kiện bình thường (chỉ là ví dụ cần đo và thỏa thuận). |
| Làm gì khi sự kiện đến trễ hoặc lặp? | Consumer xử lý idempotent theo `eventId` và phiên bản của thực thể. |
| Làm gì khi mất sự kiện? | Có cơ chế phát lại từ log hoặc chạy đối soát định kỳ dựa vào nguồn có thẩm quyền. |
| Quyền truy cập bản sao? | Bản sao chỉ chứa trường được phép; truy vấn vẫn được phân quyền. |

**Đồng bộ một chiều** thường dễ kiểm soát hơn đồng bộ ghi hai chiều, đặc biệt với dữ liệu có quy tắc mạnh. Nếu nhiều hệ thống đều cần sửa, phải định nghĩa mô hình phân quyền theo trường, chủ sở hữu của từng thao tác và chính sách giải quyết xung đột. Đừng mặc định dùng chiến lược “bản ghi cập nhật cuối thắng” (*last-write-wins*) cho tiền, tồn kho hay quyền truy cập: nó có thể làm mất một quyết định nghiệp vụ hợp lệ.

### 6.2. Command, query và event mang ý nghĩa khác nhau

| Hình thức | Ý nghĩa | Ví dụ | Điều cần làm rõ |
|---|---|---|---|
| **Query** | Hỏi trạng thái hoặc biểu diễn hiện tại | `GET /v1/orders/o_204` | Quyền xem, độ mới, filter, cache, schema, lỗi. |
| **Command** | Yêu cầu hệ thống sở hữu thực hiện hành động | `POST /v1/payments` | Ai được yêu cầu, bất biến, idempotency, kết quả. |
| **Event** | Thông báo một sự kiện đã xảy ra ở nguồn phát | `PaymentCaptured` | Nguồn phát đáng tin, version, thứ tự, replay, xử lý trùng. |

Event không nên bị hiểu là lời ra lệnh cho các bên sửa dữ liệu gốc tùy ý. Một event `PaymentCaptured` do Payments phát có thể khiến OMS cập nhật trạng thái đơn *theo chính sách của OMS*; bản thân sự kiện không chuyển quyền sở hữu giao dịch tiền sang OMS. Tương tự, sự kiện `OrderCreated` không có nghĩa Inventory phải trừ tồn ngay lập tức khi còn bước giữ hàng hoặc kiểm tra điều kiện.

## 7. Ranh giới giao dịch và tính nhất quán xuyên hệ thống

Một yêu cầu mua hàng thường đi qua nhiều miền: OMS tiếp nhận đơn, Inventory giữ hàng, Payments thu tiền, Fulfillment giao hàng. Mỗi miền có giao dịch và quy tắc riêng. Không nên thiết kế một API để ghi trực tiếp vào database của tất cả miền rồi giả định mọi thay đổi cùng thành công hoặc cùng rollback, đặc biệt trong kiến trúc phân tán.

Ví dụ luồng xử lý:

```mermaid
sequenceDiagram
    participant C as Client
    participant O as OMS
    participant I as Inventory
    participant P as Payments
    C->>O: POST /orders
    O-->>C: 202 Accepted + orderId
    O->>I: Yêu cầu giữ hàng
    alt Giữ hàng thành công
        I-->>O: ReservationConfirmed
        O->>P: Yêu cầu thanh toán
        alt Thanh toán thành công
            P-->>O: PaymentCaptured
            Note over O: Xác nhận đơn theo quy tắc OMS
        else Thanh toán thất bại
            P-->>O: PaymentFailed
            O->>I: Yêu cầu giải phóng giữ hàng
        end
    else Không đủ hàng
        I-->>O: ReservationRejected
        Note over O: Từ chối/đóng đơn theo chính sách
    end
```

Đây là một **quy trình nhiều bước có điều phối và hành động bù** (*compensation*), không phải một giao dịch ACID chung giữa các hệ thống. Hoàn tác nghiệp vụ không luôn là phép đảo ngược tuyệt đối: thanh toán đã thu có thể cần hoàn tiền với bản ghi kế toán mới; không thể xóa lịch sử giao dịch rồi xem như chưa từng xảy ra.

Những câu hỏi cần thống nhất trong hợp đồng:

- **Tính nguyên tử ở đâu?** Bên nào bảo đảm giao dịch cục bộ và quy tắc bất biến của miền mình?
- **Kết quả đồng bộ hay bất đồng bộ?** `201 Created`, `202 Accepted`, trạng thái `PENDING`, `CONFIRMED`, `FAILED` có ý nghĩa gì?
- **Khi timeout thì sao?** Khách không biết server đã xử lý xong hay chưa; cần khóa idempotency hoặc truy vấn trạng thái trước khi phát lệnh ghi lại.
- **Trùng lặp và sai thứ tự?** Consumer có khóa loại bỏ event trùng và quy tắc áp dụng phiên bản nào?
- **Thất bại từng phần?** Ai chịu trách nhiệm retry, dead-letter, cảnh báo, đối soát và hành động bù?
- **Dữ liệu đọc sau khi ghi:** Có yêu cầu *read-your-writes* hay chấp nhận độ trễ eventual consistency?

Độ tin cậy còn phụ thuộc vào khả năng vận hành: correlation ID để lần theo giao dịch, metric đo độ trễ event, bảng trạng thái đồng bộ, nhật ký audit và cơ chế đối soát. Những hạng mục này nên xuất hiện trong yêu cầu tích hợp khi liên quan đến tính đúng đắn nghiệp vụ.

## 8. Ranh giới bảo mật và trách nhiệm dữ liệu

Quyền sở hữu dữ liệu phải đi cùng giới hạn truy cập. Một hệ thống có thể cần biết đơn hàng đã thanh toán, nhưng không có lý do nhận thông tin thẻ hoặc toàn bộ lịch sử giao dịch. Nguyên tắc **quyền tối thiểu** (*least privilege*) cần áp dụng ở cả đối tượng và trường dữ liệu.

Ví dụ, hợp đồng OMS → CS có thể trả:

```json
{
  "orderId": "o_204",
  "paymentStatus": "CAPTURED",
  "deliveryStatus": "IN_TRANSIT"
}
```

Trong khi đó, số thẻ, token thanh toán nhạy cảm và dữ liệu chống gian lận thuộc các phạm vi chuyên biệt của Payments và không xuất hiện chỉ vì CS cần xem trạng thái. Nếu API gateway tổng hợp dữ liệu, gateway vẫn phải thực thi chính sách truy cập đã thống nhất; nó không trở thành nguồn có thẩm quyền chỉ vì đứng ở phía trước các API.

Đặc biệt chú ý:

1. **Xác thực và phân quyền theo đối tượng:** token hợp lệ không đủ; người gọi phải có quyền với `orderId` hoặc `customerId` cụ thể.
2. **Giới hạn công bố trường:** API chỉ trả dữ liệu cần thiết, có chính sách ẩn/làm mờ thông tin định danh cá nhân theo mục đích sử dụng.
3. **Bảo vệ khi truyền và lưu:** HTTPS, kiểm soát secret, chính sách mã hóa và hạn chế ghi dữ liệu nhạy cảm vào log.
4. **Lưu giữ và xóa dữ liệu:** hệ thống có thẩm quyền quyết định chính sách xóa hoặc ẩn; replica, cache và data warehouse phải có cơ chế tuân theo nghĩa vụ lưu giữ/xóa thích hợp.
5. **Kiểm toán thay đổi:** biết ai phát lệnh, ai chấp thuận, hành động nào đã diễn ra và dữ kiện nghiệp vụ nào làm căn cứ.

Sở hữu dữ liệu là cả **quyền quyết định và trách nhiệm về chất lượng, an toàn, vòng đời dữ liệu**. Việc một team được giao quản lý database chưa đủ để họ tự định nghĩa chính sách truy cập cho toàn doanh nghiệp.

## 9. Anti-pattern thường gặp và cách xử lý

| Dấu hiệu | Tác hại | Hướng thiết kế |
|---|---|---|
| Nhiều service cùng `UPDATE orders` trên một database | Quy tắc bị phân tán, khó kiểm toán, gây xung đột trạng thái | Chỉ hệ thống sở hữu ghi; các bên khác dùng command API hoặc event. |
| CRM sửa giá sản phẩm để khớp màn hình của mình | Giá niêm yết lệch giữa các kênh | Chuyển yêu cầu chỉnh giá đến Pricing; CRM chỉ giữ bản sao được đồng bộ. |
| API tổng hợp lấy dữ liệu từ nhiều nguồn nhưng không công bố độ mới | Người dùng nhầm dữ liệu trễ thành dữ liệu tức thời | Ghi rõ `lastSyncedAt`, độ trễ kỳ vọng và đường xử lý khi cần dữ liệu hiện hành. |
| Bản sao đồng bộ hai chiều, xung đột giải bằng timestamp | Có thể mất cập nhật hoặc đảo sai thứ tự quyết định | Chọn hệ thống có thẩm quyền theo loại thao tác/trường; định nghĩa xử lý xung đột có chủ đích. |
| Event nhận được bị coi là lệnh cập nhật trực tiếp mọi bảng | Trạng thái phụ thuộc thứ tự đến, không kiểm tra bất biến | Consumer áp dụng event theo mô hình và quy tắc của miền mình, xử lý trùng và sai thứ tự. |
| API trả toàn bộ object từ database nguồn | Lộ dữ liệu nhạy cảm, phụ thuộc schema nội bộ | Thiết kế DTO/hợp đồng công khai theo nhu cầu thực tế, versioning và quyền xem. |
| Mỗi hệ thống tự duy trì một bản định nghĩa “khách hàng hiện tại” | Báo cáo và hỗ trợ khách hàng không nhất quán | Xác định quyền sở hữu theo dữ kiện cụ thể, ví dụ địa chỉ hiện tại và địa chỉ snapshot đơn hàng. |
| Xử lý lỗi phân tán bằng retry liên tục không giới hạn | Tạo trùng lặp, gây quá tải và làm lỗi lan rộng | Idempotency, giới hạn retry/backoff, trạng thái xử lý và đối soát. |

Một lưu ý thực tế: không cần áp dụng microservices để sửa các vấn đề này. Một ứng dụng dạng monolith vẫn có thể tách mô-đun và quyền ghi rõ ràng. Ngược lại, việc chia nhỏ thành nhiều service mà không phân định nghiệp vụ có thể khiến sở hữu dữ liệu kém rõ hơn.

## 10. Từ khảo sát đến tài liệu phạm vi tích hợp có thể phê duyệt

Kết quả của bước xác định ranh giới nên là **tài liệu quyết định rõ ràng**, đủ để backend, client, security, QA và vận hành cùng xây dựng và đánh giá API. Mỗi luồng tích hợp tối thiểu nên có:

| Hạng mục | Cần mô tả | Ví dụ |
|---|---|---|
| Mục tiêu nghiệp vụ | Tại sao cần trao đổi dữ liệu | CS xem trạng thái đơn để hỗ trợ khách. |
| Nguồn và đích | Hệ thống nào là nguồn có thẩm quyền, hệ thống nào tiêu thụ | OMS → CS; Payments → OMS. |
| Phạm vi dữ liệu | Trường, định danh, ý nghĩa và thời điểm hiệu lực | `paymentStatus` là bản phản ánh; `lastSyncedAt` là thời điểm đồng bộ. |
| Trách nhiệm thay đổi | Ai có quyền ra lệnh, ai thực thi bất biến | OMS gửi yêu cầu refund, Payments quyết định kết quả hoàn tiền. |
| Hợp đồng giao tiếp | API/event, schema, status và ý nghĩa lỗi | `GET /orders/{id}`, `PaymentCaptured` v1. |
| Bảo mật | Authn/authz, dữ liệu nhạy cảm, logging, retention | Chỉ vai trò CS được phép xem đơn được phân công. |
| Tính nhất quán | Nhu cầu độ mới, ordering, idempotency, retry | Dashboard chấp nhận trễ 30 giây; chốt thanh toán cần kiểm tra lại. |
| Hiệu năng | Tần suất, latency, phân trang, cache, rate limit | 95% GET dưới 300 ms ở mức tải mục tiêu đã thỏa thuận. |
| Chất lượng vận hành | Metric, trace, cảnh báo và đối soát | Alert khi backlog đồng bộ quá ngưỡng; quy trình xử lý lệch dữ liệu. |
| Phiên bản và tương thích | Phạm vi thay đổi được phép, thông báo deprecation | Thêm trường tùy chọn; không đổi nghĩa trường đang sử dụng. |
| Ngoài phạm vi | Những hành động dữ liệu mà API không chịu trách nhiệm | CS API không cho ghi giao dịch thanh toán. |

Các con số như “trễ 30 giây” hoặc “p95 dưới 300 ms” chỉ là **ví dụ về chỉ tiêu cần thỏa thuận và kiểm chứng**, không phải bảo đảm phổ quát của HTTP hay của kiến trúc API. Cần chọn mức đáp ứng theo rủi ro nghiệp vụ, năng lực hệ thống và chi phí triển khai.

### Mẫu rút gọn của một hợp đồng tích hợp

```yaml
integration: customer-service-order-view
purpose: Cho phép CS tra cứu đơn hàng được phân quyền
sourceOfAuthority:
  orderLifecycle: OMS
  paymentTransaction: Payments
consumers:
  - CustomerService
readContract:
  method: GET
  path: /v1/orders/{orderId}
  representation: application/json
  paymentStatus: read-only summary synchronized from Payments
writeContract:
  orderStatus: changes only through OMS business commands
security:
  authentication: access token
  authorization: order-level access control
consistency:
  paymentSummary: eventually consistent; expose lastSyncedAt
outOfScope:
  - Change payment ledger entries
  - Modify physical stock directly
```

Đây là **mẫu tài liệu thiết kế minh họa**, không phải schema YAML chuẩn của một công cụ API cụ thể. Khi triển khai, nhóm có thể chuyển phần giao tiếp HTTP thành OpenAPI và phần event thành AsyncAPI hoặc một định dạng hợp đồng tương đương, đồng thời lưu các quyết định sở hữu nghiệp vụ trong tài liệu kiến trúc.

## 11. Bài tập: hai hệ thống cùng muốn sửa địa chỉ khách hàng

Doanh nghiệp có CRM và OMS. CRM lưu `customer.currentAddress`; OMS lưu `order.deliveryAddress` cho từng đơn. Ứng dụng hỗ trợ khách hàng yêu cầu endpoint `PATCH /customers/{id}/address` và muốn tất cả đơn đã đặt tự động đổi theo địa chỉ mới.

**Câu hỏi:**

1. Hai trường `currentAddress` và `deliveryAddress` có cùng ý nghĩa không? Hệ thống nào có thẩm quyền cho mỗi trường?
2. Có nên để CRM tự cập nhật bảng đơn hàng OMS không? Nếu không, khách muốn đổi địa chỉ của đơn đang giao thì làm thế nào?
3. Điều gì phải được công bố trong hợp đồng nếu OMS chấp nhận đổi địa chỉ trước một mốc xử lý, nhưng từ chối sau khi hãng vận chuyển đã nhận hàng?
4. Nếu OMS giữ một bản sao `currentAddress` để gợi ý nhập liệu, làm sao tránh nhầm bản sao đó với địa chỉ giao hàng đã chốt?

**Gợi ý giải quyết:**

- CRM có thẩm quyền với **địa chỉ liên hệ hiện tại**; OMS có thẩm quyền với **địa chỉ giao hàng gắn với đơn cụ thể** tại thời điểm xử lý. Hai trường có thể khác nhau có chủ đích.
- `PATCH /customers/{id}/address` tác động đến CRM và chỉ cập nhật hồ sơ liên hệ. Đổi địa chỉ giao hàng của **một đơn** phải được yêu cầu qua hành động/endpoint của OMS, chẳng hạn `POST /v1/orders/{orderId}/delivery-address-change-requests`.
- OMS kiểm tra quyền truy cập, trạng thái xử lý, khả năng đổi địa chỉ của đơn vị vận chuyển và chính sách thu phí. Nếu xử lý cần phối hợp bất đồng bộ, trả trạng thái yêu cầu (`PENDING`, `APPROVED`, `REJECTED`) với cơ chế theo dõi; không hứa rằng nhận `202` nghĩa là đổi thành công.
- Bản sao địa chỉ CRM cần trường phân biệt (`suggestedCurrentAddress`, `lastSyncedAt`) và không tự ghi đè `order.deliveryAddress`. Event cập nhật CRM có thể làm mới gợi ý nhập liệu, nhưng không sửa snapshot giao hàng đã chốt nếu không có yêu cầu hợp lệ qua OMS.

Qua tình huống này, ta thấy **“khác dữ liệu” không nhất thiết là “lỗi dữ liệu”**: giá trị có thể thuộc hai ngữ nghĩa và hai thời điểm hiệu lực khác nhau. Bài toán tích hợp là thống nhất các ngữ nghĩa đó và giao tiếp qua đúng ranh giới.

## 12. Những điều cần nhớ

**Ranh giới nghiệp vụ xác định ai chịu trách nhiệm cho quy tắc và quyết định; hệ thống có thẩm quyền xác định nơi công nhận giá trị chính thức của từng dữ kiện.** Nơi lưu dữ liệu, nơi hiển thị dữ liệu và nơi được quyền thay đổi dữ liệu có thể là ba hệ thống khác nhau. Việc bản sao tồn tại ở nhiều nơi không làm mất quyền sở hữu nếu hợp đồng nêu rõ nguồn, hướng đồng bộ, độ mới và quyền ghi.

Thiết kế API xuất phát từ ranh giới đã thống nhất: **query đọc thông tin được công bố; command yêu cầu hệ thống sở hữu quyết định một hành động; event thông báo sự kiện đã xảy ra**. Khi giao dịch đi qua nhiều hệ thống, phải xác định rõ tính nhất quán, xử lý thất bại từng phần và cơ chế đối soát. Cuối cùng, tài liệu phạm vi tích hợp cần thể hiện cả bảo mật, hiệu năng, lỗi, phiên bản và giới hạn trách nhiệm để các hệ thống có thể phát triển độc lập mà vẫn tương thích.

**Tham khảo để học tiếp:** Eric Evans, *Domain-Driven Design* (bounded contexts và mô hình miền); Martin Fowler, *Bounded Context* và *CQRS*; [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) (ngữ nghĩa request-response và phương thức); [OpenAPI Specification](https://spec.openapis.org/oas/latest.html) (mô tả hợp đồng HTTP); [AsyncAPI Specification](https://www.asyncapi.com/docs/reference/specification/latest) (mô tả giao tiếp bất đồng bộ).
