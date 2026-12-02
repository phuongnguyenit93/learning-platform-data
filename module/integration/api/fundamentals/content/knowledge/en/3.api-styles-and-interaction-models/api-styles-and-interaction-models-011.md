# GraphQL ở mức khái niệm về truy vấn và lựa chọn dữ liệu

## 1. GraphQL giải quyết bài toán gì trong tích hợp API?

Khi một ứng dụng hiển thị thông tin đơn hàng, màn hình danh sách chỉ cần mã đơn và trạng thái, còn màn hình chi tiết cần thêm khách hàng, danh sách sản phẩm và tổng tiền. Nếu API chỉ cung cấp một response cố định cho mọi nhu cầu, client có thể phải nhận nhiều trường không dùng đến (**over-fetching**) hoặc gọi thêm nhiều endpoint để lấy đủ thông tin (**under-fetching** ở một lần gọi).

**GraphQL** là ngôn ngữ truy vấn cho API và mô hình thực thi phía máy chủ, cho phép **client diễn đạt chính xác những trường dữ liệu cần đọc** dựa trên một **schema có kiểu** do phía cung cấp công bố. Thay vì chỉ định một đường dẫn đại diện cho một biểu diễn cố định, client gửi một **operation** với các trường muốn lấy; server kiểm tra operation theo schema, thực thi logic tương ứng và trả về dữ liệu có hình dạng gần với cấu trúc lựa chọn của client.

Ví dụ, cùng một API GraphQL có thể phục vụ:

- **Danh sách đơn hàng:** `id`, `code`, `status`.
- **Thẻ tóm tắt đơn hàng:** thêm `total.amount` và `total.currency`.
- **Trang chi tiết:** thêm `customer.name`, `items.quantity` và `items.product.name`.

Đặc điểm nổi bật của GraphQL là **cách lựa chọn dữ liệu**, không phải lời hứa rằng “một lần gọi sẽ luôn nhanh hơn” hay “không còn cần thiết kế hợp đồng”. Một GraphQL API vẫn phải quy định xác thực, phân quyền, lỗi, hiệu năng, giới hạn truy vấn và khả năng tương thích.

Trong phạm vi **INTEGRATION_API_FUNDAMENTALS**, GraphQL là một lựa chọn về kiểu API và mô hình tương tác giữa các hệ thống. Hiểu GraphQL giúp người thiết kế so sánh nó với các API HTTP theo tài nguyên và chọn phương án phù hợp với nhu cầu tích hợp thực tế.

## 2. Ba khái niệm nền tảng: schema, operation và selection set

| Khái niệm | Trả lời câu hỏi | Ví dụ |
| --- | --- | --- |
| **Schema** | API cho phép hỏi hoặc thay đổi dữ liệu gì, kiểu dữ liệu và quan hệ giữa các đối tượng ra sao? | `Query.order(id: ID!): Order`; `Order.status: OrderStatus!` |
| **Operation** | Client đang yêu cầu thực hiện công việc gì? | `query OrderDetail($id: ID!) { ... }` |
| **Selection set** | Trong kết quả được phép truy cập, client muốn nhận các trường nào? | `order { id status customer { name } }` |

Hãy xem schema minh họa của hệ thống đơn hàng:

~~~graphql
type Query {
  order(id: ID!): Order
  orders(first: Int!, after: String): OrderConnection!
}

type Order {
  id: ID!
  code: String!
  status: OrderStatus!
  total: Money!
  customer: Customer!
  items: [OrderItem!]!
}

enum OrderStatus {
  PENDING
  CONFIRMED
  SHIPPED
  CANCELLED
}

type Money {
  amount: Int!
  currency: String!
}

type Customer {
  id: ID!
  name: String!
  email: String
}

type OrderItem {
  quantity: Int!
  product: Product!
}

type Product {
  id: ID!
  name: String!
}

type OrderConnection {
  edges: [OrderEdge!]!
  pageInfo: PageInfo!
}

type OrderEdge {
  cursor: String!
  node: Order!
}

type PageInfo {
  endCursor: String
  hasNextPage: Boolean!
}
~~~

Đây là schema **giả định phục vụ học tập**. Nó mô tả dữ liệu và khả năng truy vấn, chưa phải cam kết về quyền truy cập, tốc độ hay nguồn lưu trữ.

Một số ký hiệu quan trọng:

- `type` định nghĩa kiểu đối tượng có các trường, ví dụ `Order` có `id`, `status`, `customer`.
- `Query` là kiểu gốc công bố những truy vấn đọc mà client có thể thực hiện.
- `ID`, `String`, `Int`, `Boolean` là các kiểu scalar thường gặp; `OrderStatus` là kiểu enum.
- Dấu `!` nghĩa là **giá trị không được null** ở vị trí được đánh dấu. `String` cho phép null, `String!` không cho phép null.
- `[OrderItem!]!` biểu thị **danh sách không null**, và **các phần tử bên trong cũng không null**. Danh sách vẫn có thể rỗng.
- Một trường có thể nhận **argument**: `order(id: ID!)` yêu cầu ID; `orders(first: Int!, after: String)` nhận số lượng và cursor phân trang.

Tên `OrderConnection`, `edges` và `pageInfo` thể hiện một **quy ước phân trang kiểu connection** thường gặp, không phải GraphQL bắt buộc mọi API phải dùng quy ước này.

Lưu ý thêm: `Int` chuẩn của GraphQL là số nguyên có dấu 32 bit. Với số tiền lớn hoặc yêu cầu chính xác thập phân, API thực tế phải chọn biểu diễn thích hợp, chẳng hạn scalar tùy biến hoặc chuỗi theo quy ước, và công bố đơn vị tiền rõ ràng. Không mặc định mô hình tiền minh họa ở trên đủ cho mọi nghiệp vụ tài chính.

## 3. Selection set: client yêu cầu đúng phần dữ liệu cần dùng

### 3.1. Truy vấn ít trường cho màn hình danh sách

Với danh sách, client chỉ quan tâm vài trường:

~~~graphql
query OrderList {
  orders(first: 2) {
    edges {
      node {
        id
        code
        status
      }
    }
  }
}
~~~

Kết quả minh họa:

~~~json
{
  "data": {
    "orders": {
      "edges": [
        {
          "node": {
            "id": "ord-101",
            "code": "SO-101",
            "status": "PENDING"
          }
        },
        {
          "node": {
            "id": "ord-102",
            "code": "SO-102",
            "status": "SHIPPED"
          }
        }
      ]
    }
  }
}
~~~

Schema biết rằng `Order` còn có `total`, `customer` và `items`; những trường đó **không nằm trong selection set**, nên không xuất hiện trong phần `data` của kết quả ví dụ. Tương tự, `pageInfo` là trường hợp lệ của `OrderConnection`, nhưng client chưa chọn nên nó không xuất hiện.

Điều này cho phép những client khác nhau chọn lượng và cấu trúc dữ liệu theo nhu cầu mà không bắt buộc phía server tạo endpoint riêng cho từng màn hình.

### 3.2. Truy vấn lồng nhau cho màn hình chi tiết

Client cần thông tin khách hàng, tổng tiền và sản phẩm có thể chọn các trường lồng nhau:

~~~graphql
query OrderDetail {
  order(id: "ord-101") {
    code
    status
    total {
      amount
      currency
    }
    customer {
      name
    }
    items {
      quantity
      product {
        name
      }
    }
  }
}
~~~

Response có cấu trúc tương ứng:

~~~json
{
  "data": {
    "order": {
      "code": "SO-101",
      "status": "PENDING",
      "total": {
        "amount": 250000,
        "currency": "VND"
      },
      "customer": {
        "name": "Khách hàng mẫu"
      },
      "items": [
        {
          "quantity": 2,
          "product": {
            "name": "Sổ tay"
          }
        }
      ]
    }
  }
}
~~~

Ở đây, client **không yêu cầu `customer.email`**, nên response không có email. Với một trường kiểu đối tượng như `customer`, cần chọn tiếp các trường bên trong; client không thể chỉ viết `customer` mà bỏ selection set nếu kiểu kết quả là một object.

**Chọn đúng trường không đồng nghĩa server tự động chỉ đọc đúng cột dữ liệu.** Resolver phía server có thể vẫn truy xuất nhiều dữ liệu hơn cần thiết hoặc gọi dịch vụ phụ thuộc. GraphQL giúp diễn đạt nhu cầu của client; hiệu năng phụ thuộc vào cách thực thi.

### 3.3. Không thể hỏi trường bất kỳ ngoài schema

Nếu client yêu cầu:

~~~graphql
query OrderDetail {
  order(id: "ord-101") {
    id
    internalSecret
  }
}
~~~

trong khi `Order` không có `internalSecret`, operation sẽ **không vượt qua bước kiểm tra hợp lệ theo schema**. GraphQL không có cơ chế mặc nhiên lấy thuộc tính bất kỳ của đối tượng trong cơ sở dữ liệu. Ngược lại, việc một trường **có trong schema** cũng chưa bảo đảm mọi người gọi đều **có quyền đọc** trường đó; kiểm tra phân quyền vẫn là trách nhiệm của API.

## 4. Arguments, variables, alias và fragment

Những cơ chế này giúp client diễn đạt truy vấn rõ ràng, tái sử dụng được và tránh tạo chuỗi truy vấn thủ công.

### 4.1. Argument và variable

Trong schema, `order` nhận argument `id`. Khi gọi thật, nên tách **tài liệu truy vấn** và **giá trị đầu vào**:

~~~graphql
query OrderById($orderId: ID!) {
  order(id: $orderId) {
    id
    code
    status
  }
}
~~~

Variables gửi riêng:

~~~json
{
  "orderId": "ord-101"
}
~~~

`$orderId: ID!` khai báo biến không được null; `order(id: $orderId)` truyền biến vào argument. Cách này giúp chương trình sử dụng lại cùng operation cho nhiều ID mà không cần nối giá trị trực tiếp vào chuỗi GraphQL. Server vẫn phải **xác thực quyền đọc đơn tương ứng**, bất kể ID được truyền bằng variable hay ghi cố định.

### 4.2. Alias: đặt tên khác khi chọn cùng một trường

Ví dụ màn hình so sánh hai đơn:

~~~graphql
query CompareOrders {
  left: order(id: "ord-101") {
    id
    status
  }
  right: order(id: "ord-102") {
    id
    status
  }
}
~~~

Phần `data` sẽ có các khóa `left` và `right`, đúng tên alias. Aliases hữu ích khi cùng một field cần được gọi với argument khác nhau trong một operation.

### 4.3. Fragment: dùng lại tập trường

~~~graphql
fragment OrderSummary on Order {
  id
  code
  status
}

query RecentOrders {
  orders(first: 5) {
    edges {
      node {
        ...OrderSummary
      }
    }
  }
}
~~~

`fragment OrderSummary on Order` định nghĩa tập trường có thể tái sử dụng ở những vị trí trả về kiểu `Order` phù hợp. Fragment giúp nhiều màn hình dùng cùng nhóm trường mà không nhân bản văn bản; nó **không tự tạo thêm quyền truy cập** hoặc giảm chi phí lấy dữ liệu.

### 4.4. Directive: chọn trường theo điều kiện

GraphQL có các directive dựng sẵn như `@include` và `@skip`:

~~~graphql
query OrderOptionalItems($id: ID!, $withItems: Boolean!) {
  order(id: $id) {
    id
    code
    items @include(if: $withItems) {
      quantity
    }
  }
}
~~~

Khi `withItems` bằng `false`, trường `items` không xuất hiện trong response của operation đó. Directives điều khiển việc chọn trường trong truy vấn; chúng không thay thế kiểm tra quyền hoặc logic nghiệp vụ trên server.

## 5. Client gửi truy vấn và đọc response như thế nào?

GraphQL định nghĩa ngôn ngữ truy vấn và ngữ nghĩa thực thi. GraphQL **không bắt buộc chỉ có một endpoint HTTP**; tuy vậy, nhiều hệ thống đặt một HTTP endpoint như `POST /graphql` để nhận các operation khác nhau.

Ví dụ gửi operation `OrderById` bằng HTTP POST với body JSON:

~~~http
POST /graphql HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
Content-Type: application/json
Accept: application/graphql-response+json, application/json

{
  "query": "query OrderById($orderId: ID!) { order(id: $orderId) { id code status } }",
  "variables": {
    "orderId": "ord-101"
  },
  "operationName": "OrderById"
}
~~~

Một response minh họa:

~~~http
HTTP/1.1 200 OK
Content-Type: application/graphql-response+json

{
  "data": {
    "order": {
      "id": "ord-101",
      "code": "SO-101",
      "status": "PENDING"
    }
  }
}
~~~

Với GraphQL qua HTTP, nội dung request/response và chính sách status có thể phụ thuộc phiên bản quy ước giao thức mà server hỗ trợ; một số triển khai vẫn dùng `application/json`. Client phải đọc **hợp đồng HTTP cụ thể** của API đang tích hợp, không mặc định mọi GraphQL server đều dùng cùng media type.

Về mặt khái niệm, quá trình xử lý gồm:

1. **Parse:** phân tích văn bản operation và cú pháp GraphQL.
2. **Validate:** kiểm tra trường, kiểu dữ liệu, argument và selection set có phù hợp schema không.
3. **Execute:** đi qua các trường được chọn, gọi logic lấy dữ liệu tương ứng.
4. **Serialize:** trả kết quả có trường `data` và, khi có lỗi, trường `errors` hoặc thông tin bổ sung theo hợp đồng.

Logic thực thi trường thường được gọi là **resolver**. Ví dụ `Query.order` có thể tra đơn hàng trong cơ sở dữ liệu; `Order.customer` có thể gọi dịch vụ khách hàng. Đó là chi tiết phía server: **GraphQL không yêu cầu một cơ sở dữ liệu đặc biệt**, và truy vấn GraphQL không phải câu lệnh SQL.

## 6. Query, mutation và subscription: ba dạng operation

Trong GraphQL, **selection set** không chỉ dùng để đọc. Các loại operation có mục đích khác nhau:

| Operation | Dùng để làm gì? | Ví dụ trong tích hợp |
| --- | --- | --- |
| **query** | Đọc hoặc lấy dữ liệu | Tra cứu đơn hàng, phân trang danh sách |
| **mutation** | Thực hiện thao tác có thể thay đổi trạng thái | Tạo đơn, hủy đơn theo điều kiện |
| **subscription** | Nhận các cập nhật theo cơ chế đăng ký sự kiện nếu API hỗ trợ | Theo dõi trạng thái đơn theo thời gian |

Ví dụ schema minh họa bổ sung mutation:

~~~graphql
type Mutation {
  cancelOrder(id: ID!): CancelOrderResult!
}

type CancelOrderResult {
  accepted: Boolean!
  order: Order
}
~~~

Client thực hiện:

~~~graphql
mutation CancelOrder($id: ID!) {
  cancelOrder(id: $id) {
    accepted
    order {
      id
      status
    }
  }
}
~~~

**Mutation không mặc nhiên idempotent.** Nếu client không nhận được response vì timeout, có thể thao tác đã được xử lý; cách gửi lại cần tuân theo quy tắc của dịch vụ, dùng khóa idempotency hoặc tra cứu kết quả khi thích hợp. GraphQL cũng không tự quyết định một thao tác hủy đơn hợp lệ ở những trạng thái nào; đó là điều kiện nghiệp vụ phải công bố.

**Subscription** là mô hình nhận dữ liệu khi có cập nhật, nhưng cơ chế truyền tải cụ thể (chẳng hạn WebSocket hoặc phương án streaming phù hợp) phụ thuộc triển khai. Không nên giả định mọi GraphQL API hỗ trợ subscription, hoặc subscription luôn thay thế được webhook/hệ thống sự kiện cho tích hợp giữa các doanh nghiệp.

## 7. Trả lỗi và dữ liệu một phần: khác biệt cần hiểu

Với REST API phổ biến, client thường đọc HTTP status rồi phân tích body lỗi. GraphQL có đặc điểm: khi thực thi một operation, **một số trường có thể thành công trong khi trường khác bị lỗi**. Do đó response GraphQL có thể chứa **cả `data` và `errors`**.

Giả sử schema cho phép `Customer.email: String` (nullable), client yêu cầu:

~~~graphql
query CustomerContact($id: ID!) {
  order(id: $id) {
    code
    customer {
      name
      email
    }
  }
}
~~~

Nếu API từ chối đọc email theo chính sách quyền ở mức trường, response minh họa có thể là:

~~~json
{
  "data": {
    "order": {
      "code": "SO-101",
      "customer": {
        "name": "Khách hàng mẫu",
        "email": null
      }
    }
  },
  "errors": [
    {
      "message": "Không thể truy cập trường email.",
      "path": ["order", "customer", "email"],
      "extensions": {
        "code": "FIELD_ACCESS_DENIED"
      }
    }
  ]
}
~~~

Ví dụ này cho thấy:

- `data` vẫn có những trường thực thi thành công.
- `errors[].path` giúp xác định trường đã xảy ra lỗi.
- `extensions.code` là **quy ước mở rộng của API minh họa**, không phải mã lỗi được mọi GraphQL server bảo đảm giống nhau.
- Vì `email` được khai báo **nullable**, nó có thể trở thành `null` khi có lỗi thực thi ở trường đó.

Nếu lỗi xảy ra ở một trường **non-null** (có `!`), GraphQL thực hiện cơ chế **lan truyền null** lên trường cha phù hợp, có thể làm mất một nhánh dữ liệu hoặc làm `data` thành `null` nếu không có điểm nullable để dừng. Vì thế thiết kế nullable/non-null là một **cam kết của schema** và ảnh hưởng trực tiếp khả năng nhận dữ liệu một phần.

Không được hiểu `200 OK` luôn là operation thành công hoàn toàn. Trong nhiều triển khai GraphQL qua HTTP, lỗi khi thực thi một trường vẫn có thể đi kèm HTTP 200 và body chứa `data` cùng `errors`. Lỗi cú pháp/validation, lỗi xác thực ở tầng HTTP, lỗi gateway hoặc lỗi transport có thể dùng các status khác tùy giao thức và chính sách được triển khai. Client nên:

1. Kiểm tra **HTTP status, media type và lỗi kết nối**.
2. Parse response GraphQL theo hợp đồng và kiểm tra sự hiện diện của **`errors`**.
3. Xác định dữ liệu trong `data` có đủ cho mục đích hiện tại hay cần xử lý trường hợp thiếu dữ liệu.
4. Dùng `extensions.code` nếu API công bố danh mục mã ổn định; không tự suy luận hành động từ chuỗi `message`.

Không trả thông tin nội bộ, dữ liệu khác tenant hoặc stack trace trong lỗi GraphQL. Cơ chế trả lỗi một phần cũng không thay thế kiểm tra phân quyền phía resolver.

## 8. GraphQL và API HTTP theo tài nguyên khác nhau ở đâu?

GraphQL và REST thường được so sánh, nhưng cần nhớ **GraphQL là ngôn ngữ truy vấn và mô hình thực thi**, còn **REST là phong cách kiến trúc**. Một API HTTP theo tài nguyên có thể dùng JSON; GraphQL cũng thường chạy qua HTTP. Lựa chọn không đơn giản là “cái nào tốt hơn tuyệt đối”.

| Tiêu chí | API HTTP theo tài nguyên thường gặp | GraphQL thường gặp |
| --- | --- | --- |
| **Mô tả dữ liệu cần nhận** | Endpoint xác định biểu diễn; có thể có `fields`, `include` tùy thiết kế | Client viết selection set theo schema |
| **Tài nguyên và thao tác** | Phân biệt qua method và path, ví dụ `GET /orders/{id}` | Operation và các trường gốc như `order(id: ...)` |
| **Lấy dữ liệu có quan hệ** | Có thể gọi nhiều endpoint hoặc dùng endpoint tổng hợp | Chọn trường lồng nhau trong một operation |
| **Mô tả hợp đồng** | Thường dùng OpenAPI cho endpoint, schema, status | Dùng GraphQL schema, mô tả type, field và argument |
| **Xử lý lỗi** | Thường dựa chủ yếu vào HTTP status và body lỗi | Cần xét HTTP và `errors`, có thể có `data` một phần |
| **Caching HTTP** | Thường thuận lợi với các `GET` thích hợp | Cần thiết kế cụ thể cho operation, transport và chính sách cache |
| **Độ phức tạp server** | Có thể tăng số endpoint/biểu diễn | Resolver, giới hạn độ sâu/chi phí truy vấn và điều phối nguồn dữ liệu |
| **Kiểm soát quyền** | Thường theo endpoint và tài nguyên | Cần theo operation, đối tượng và trường dữ liệu khi thích hợp |

GraphQL có lợi khi nhiều giao diện hoặc đối tác cần **những tập trường khác nhau trên cùng mô hình dữ liệu** và phải điều hướng nhiều quan hệ. Nhưng nếu tích hợp chỉ có một vài thao tác ổn định, endpoint HTTP rõ ràng có thể dễ xây dựng, kiểm thử và vận hành hơn.

**Một operation GraphQL không nhất thiết tương đương một truy cập dữ liệu.** Chọn lồng nhau sâu có thể kích hoạt nhiều lời gọi tới các dịch vụ hoặc cơ sở dữ liệu. Vì vậy số lượng request HTTP thấp hơn chưa chắc tổng độ trễ hoặc chi phí vận hành cũng thấp hơn.

## 9. Bảo mật, độ tin cậy và hiệu năng khi cho client chọn dữ liệu

Khả năng tùy chọn nhiều trường giúp API linh hoạt hơn, đồng thời mở rộng bề mặt cần kiểm soát.

### 9.1. Phân quyền trên dữ liệu được chọn

Một schema cho phép truy vấn `customer.email` không có nghĩa mọi tài khoản đều được phép lấy email. Server phải kiểm tra:

- Danh tính và quyền của người/bên tích hợp thực hiện operation.
- Quyền đối với **đơn hàng, khách hàng và tenant cụ thể**.
- Quyền ở **mức trường** với dữ liệu nhạy cảm như email, số điện thoại, dữ liệu tài chính.

Không được chỉ ẩn nút giao diện hoặc bỏ trường khỏi truy vấn ở một client rồi coi là đã bảo vệ dữ liệu. Một client khác có thể tự soạn query. Các thao tác truy cập dữ liệu phải được kiểm tra ở server.

### 9.2. Giới hạn độ sâu, độ phức tạp và lưu lượng

Một query có thể truy vấn nhiều nhánh lồng nhau hoặc yêu cầu quá nhiều kết quả. Vì vậy server thường cần cơ chế giới hạn:

| Biện pháp | Mục đích |
| --- | --- |
| **Phân trang và giới hạn `first`** | Không cho lấy danh sách quá lớn trong một lần gọi |
| **Giới hạn độ sâu** | Hạn chế query lồng quá nhiều tầng gây tăng chi phí |
| **Tính chi phí query** | Ước lượng và chặn operation có chi phí vượt ngân sách |
| **Timeout và rate limit** | Bảo vệ tài nguyên khi nhiều client cùng gọi |
| **Operation được đăng ký trước/allowlist** khi phù hợp | Kiểm soát những operation được chạy trong tích hợp có phạm vi cố định |
| **Logging và tracing an toàn** | Nhận diện truy vấn tốn tài nguyên và truy vết lỗi mà không lộ dữ liệu nhạy cảm |

Ngưỡng cụ thể cần đo theo workload thực tế; GraphQL không có một giới hạn độ sâu hay chi phí mặc định áp dụng cho mọi hệ thống.

### 9.3. Hiện tượng N+1 và cách giảm

Giả sử query lấy 30 đơn cùng tên khách hàng. Một cách triển khai thiếu tối ưu có thể:

1. Truy vấn danh sách 30 đơn **một lần**.
2. Với mỗi đơn lại truy vấn khách hàng **một lần**.
3. Tổng cộng thực hiện khoảng **31 lượt truy cập** thay vì xử lý theo lô phù hợp.

Đây là hiện tượng **N+1**. Các kỹ thuật gộp/batch truy cập, cache trong phạm vi request, thiết kế resolver hợp lý hoặc điều phối nguồn dữ liệu có thể giảm chi phí. GraphQL không tự loại bỏ N+1.

Cache cũng cần được cân nhắc ở nhiều tầng: cache kết quả query, cache đối tượng phía client, cache trong một request hoặc cache HTTP khi transport hỗ trợ. Bất kỳ hình thức cache nào chứa dữ liệu theo tài khoản/tenant đều phải bảo đảm **không làm lộ kết quả giữa các bên gọi**.

### 9.4. Độ tin cậy và retry

Với **query đọc**, retry có thể phù hợp khi lỗi tạm thời và chính sách dịch vụ cho phép. Với **mutation ghi**, timeout không chứng minh thao tác chưa diễn ra. Hợp đồng cần nói rõ:

- Cách dùng idempotency key hoặc định danh nghiệp vụ để chống ghi trùng.
- Cách tra cứu trạng thái sau khi mất phản hồi.
- Loại lỗi nào có thể retry, timeout và giới hạn retry.
- Khả năng có `data` một phần và cách client xử lý.

Không nên tự retry mọi response có `errors`: một lỗi `FIELD_ACCESS_DENIED` không biến mất chỉ vì gọi lại; một lỗi validation phải được sửa đầu vào.

## 10. Schema là hợp đồng cần quản lý khi API thay đổi

GraphQL cho phép client chỉ chọn trường nó cần, nhưng những trường đó trở thành **phụ thuộc hợp đồng**. Ví dụ, một đối tác dùng `order.status` để hiển thị quy trình vận chuyển: nếu phía cung cấp xóa hoặc đổi kiểu trường này, operation của đối tác có thể không còn hợp lệ.

Một số thay đổi thường gặp:

| Thay đổi schema | Khả năng tương thích cần xem xét |
| --- | --- |
| **Thêm trường mới** vào type | Thường an toàn với operation cũ vì client chỉ nhận trường đã chọn |
| **Xóa hoặc đổi tên trường** đang được dùng | Thường là breaking change: query cũ không còn validate |
| **Đổi kiểu `String` thành `Int`** | Có thể làm hỏng query hoặc logic parse kết quả |
| **Đổi nullability** của trường | Có thể thay đổi hành vi lỗi và khả năng nhận dữ liệu một phần; cần phân tích theo hướng thay đổi và cách dùng |
| **Thêm giá trị enum** | Client giả định enum đóng có thể không xử lý được giá trị mới |
| **Thêm argument bắt buộc** vào field cũ | Có thể phá vỡ operation cũ không truyền argument |

Một số GraphQL API chọn **mở rộng schema dần dần** thay vì phiên bản hóa toàn bộ endpoint. Khi chuẩn bị bỏ một trường, có thể đánh dấu nó là deprecated trong schema:

~~~graphql
type Order {
  id: ID!
  code: String!
  oldStatus: String @deprecated(reason: "Dùng trường status")
  status: OrderStatus!
}
~~~

Đánh dấu deprecated chỉ là **thông báo và hỗ trợ chuyển đổi**; không làm việc xóa trường trở nên tương thích. Cần xác định client nào đang dùng, lộ trình chuyển đổi và thời điểm ngừng hỗ trợ theo thỏa thuận.

Ngoài schema, hợp đồng còn phải ghi **ngữ nghĩa nghiệp vụ**: `PENDING` nghĩa là gì, dữ liệu có thể trễ bao lâu, trường tiền dùng đơn vị nào, quyền truy cập được kiểm tra ra sao, khi nào trả lỗi và chính sách retry. Schema có kiểu là nền tảng cần thiết nhưng chưa mô tả toàn bộ hành vi tích hợp.

## 11. Tình huống thực hành: chọn dữ liệu cho ba nhu cầu

Giả sử hệ thống bán hàng **A** gọi API GraphQL của hệ thống xử lý đơn **B**. Nhóm A cần xây ba màn hình:

| Màn hình/tác vụ | Dữ liệu cần thiết | Cách chọn với GraphQL |
| --- | --- | --- |
| Danh sách đơn | `id`, `code`, `status` | Chọn các trường này trong `orders` và phân trang |
| Chi tiết đơn | `code`, `total`, `customer.name`, `items` | Chọn các nhánh con tương ứng trong `order(id: ...)` |
| Thông báo tiến độ | `id`, `status` theo thời gian | Polling query; subscription nếu B có hỗ trợ và thỏa thuận |

### 11.1. Thiết kế query phù hợp màn hình danh sách

Muốn hỗ trợ tải trang kế tiếp, client cần yêu cầu cả **`pageInfo`**:

~~~graphql
query OrderPage($count: Int!, $cursor: String) {
  orders(first: $count, after: $cursor) {
    edges {
      cursor
      node {
        id
        code
        status
      }
    }
    pageInfo {
      endCursor
      hasNextPage
    }
  }
}
~~~

Variables minh họa:

~~~json
{
  "count": 20,
  "cursor": null
}
~~~

`pageInfo.hasNextPage` cho biết có thể còn dữ liệu kế tiếp; `endCursor` dùng để yêu cầu trang tiếp theo theo quy ước của API. Client không nên tự đoán cursor từ ID hoặc giả định thứ tự luôn ổn định khi dữ liệu thay đổi. Bên B phải công bố giới hạn `count`, cách xử lý cursor không hợp lệ và quy tắc nhất quán giữa các trang.

### 11.2. Các kiểm tra trước khi đưa vào tích hợp thật

- **Đúng hợp đồng:** các trường có trong schema, argument hợp lệ, truy vấn lấy đủ dữ liệu giao diện cần.
- **Không lộ dữ liệu:** không chọn trường không cần thiết; server vẫn kiểm tra quyền từng đơn, khách hàng và trường nhạy cảm.
- **Có kiểm soát hiệu năng:** giới hạn `count`, theo dõi truy vấn lồng nhau, tránh N+1 ở resolver.
- **Đọc lỗi đúng:** client xét cả HTTP status, `data`, `errors` và trường có thể null.
- **Dữ liệu có ngữ nghĩa rõ:** trạng thái đơn, đơn vị tiền, thời gian cập nhật và mã định danh không mơ hồ.
- **Tương thích:** khi schema thay đổi, có kiểm thử để phát hiện operation không hợp lệ hoặc enum mới chưa được xử lý.

## 12. Các ngộ nhận dễ gặp về GraphQL

| Ngộ nhận | Cách hiểu chính xác hơn |
| --- | --- |
| “GraphQL là cơ sở dữ liệu.” | GraphQL là lớp truy vấn/API; dữ liệu có thể đến từ database, service, cache hoặc nhiều nguồn |
| “GraphQL luôn chỉ có một URL.” | Một endpoint HTTP là cách triển khai phổ biến, không phải đặc tính bắt buộc của ngôn ngữ |
| “Một query bằng một truy vấn database.” | Một operation có thể kích hoạt nhiều resolver và nhiều lượt truy cập dữ liệu |
| “Có schema thì tự động an toàn.” | Schema mô tả trường/kiểu; phân quyền và giới hạn chi phí cần triển khai riêng |
| “Client được chọn mọi trường thì không cần thiết kế response.” | Cần thiết kế schema, quan hệ, nullability và cách diễn giải lỗi |
| “GraphQL loại bỏ mọi over-fetching.” | Client chọn trường response; server vẫn có thể lấy nhiều dữ liệu hơn nếu resolver chưa tối ưu |
| “HTTP 200 nghĩa là GraphQL không lỗi.” | Operation có thể có `data` một phần và `errors` |
| “Mutation là POST nên gọi lại tùy ý.” | Mutation không mặc nhiên idempotent; phải có hợp đồng retry |
| “Thêm trường là không bao giờ ảnh hưởng client.” | Thường ít phá vỡ, nhưng vẫn phải xét quyền, hiệu năng và phần thay đổi ngữ nghĩa liên quan |

### Câu hỏi tự kiểm tra

**Câu 1:** Nếu màn hình chỉ cần `order.code` và `order.status`, có cần chọn `customer`, `items` và `total` không?

**Trả lời:** Không. Selection set chỉ cần hai trường; đây là lợi ích chính của GraphQL khi nhiều client có nhu cầu dữ liệu khác nhau.

**Câu 2:** Response HTTP 200 chứa `data.order.customer.email = null` và một lỗi ở `errors`. Client có nên coi mọi dữ liệu đã đầy đủ không?

**Trả lời:** Không. Phải xem `errors` và xác định trường bị thiếu có quan trọng cho tác vụ hiện tại không; field nullable có thể null do dữ liệu hoặc do lỗi, nên phải đọc contract và thông tin lỗi.

**Câu 3:** Một query yêu cầu 50 đơn và với mỗi đơn lấy thông tin khách hàng. Chỉ có một HTTP request thì chắc chắn nhanh?

**Trả lời:** Không. Server có thể thực hiện nhiều lượt truy cập dữ liệu (N+1), nên cần phân trang, tối ưu resolver và giới hạn chi phí.

**Câu 4:** Client không hỏi trường email nhạy cảm; như vậy server có thể bỏ qua phân quyền trường email?

**Trả lời:** Không. Client khác có thể yêu cầu trường đó. Server phải kiểm tra quyền mỗi khi có yêu cầu truy cập.

## 13. Checklist thiết kế GraphQL cho tích hợp

- [ ] Xác định liệu client thực sự cần lựa chọn linh hoạt nhiều tập trường hay không.
- [ ] Schema mô tả rõ loại dữ liệu, quan hệ, argument, enum, nullable/non-null và quy tắc nghiệp vụ.
- [ ] Query có selection set vừa đủ, dùng variables thay cho ghép chuỗi giá trị đầu vào.
- [ ] Danh sách có phân trang, giới hạn số lượng và quy tắc cursor được công bố.
- [ ] Mutation có kiểm tra quyền, validation và chính sách chống ghi trùng phù hợp.
- [ ] Client phân biệt lỗi HTTP/transport với lỗi GraphQL; xử lý `data` một phần và `errors`.
- [ ] Phía server áp dụng authentication, authorization theo tenant/tài nguyên/trường và giới hạn độ phức tạp truy vấn.
- [ ] Resolver được đo hiệu năng, xử lý N+1 và cache theo phạm vi an toàn.
- [ ] Có quy trình deprecation, thông báo schema change và kiểm thử operation của client.
- [ ] Hợp đồng nêu rõ SLA/giới hạn vận hành nếu có, ngữ nghĩa trạng thái, retry và các điều kiện tương thích.

## 14. Ghi nhớ

GraphQL cho phép client **mô tả dữ liệu muốn lấy bằng selection set** trên một **schema có kiểu**, từ đó dùng cùng mô hình dữ liệu cho nhiều màn hình hoặc bên tích hợp có nhu cầu khác nhau. `query` dùng cho truy vấn đọc, `mutation` cho thao tác thay đổi trạng thái, và `subscription` cho mô hình nhận cập nhật nếu được triển khai. GraphQL không tự bảo đảm hiệu năng hay bảo mật: **schema, quyền truy cập, chi phí truy vấn, xử lý lỗi, nullability, retry và tính tương thích** vẫn là các thành phần của hợp đồng API. Chỉ nên chọn GraphQL khi mức độ linh hoạt dữ liệu mang lại giá trị đủ lớn so với chi phí thiết kế và vận hành.

**Tài liệu tham khảo:** *GraphQL Specification* (ngôn ngữ truy vấn, schema và thực thi), tài liệu học GraphQL tại graphql.org/learn, tài liệu *GraphQL over HTTP* cho các quy ước truyền tải. Các endpoint, dữ liệu và quy tắc nghiệp vụ trong bài là ví dụ minh họa.
