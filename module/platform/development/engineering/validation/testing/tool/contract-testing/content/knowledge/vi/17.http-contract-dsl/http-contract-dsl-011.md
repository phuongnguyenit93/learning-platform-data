# Mảng, phần tử lồng nhau và dữ liệu tùy chọn theo DSL

## 1. Mục tiêu và phạm vi

Phần lớn API JSON không chỉ trả một object phẳng. Một response liệt kê đơn hàng có thể chứa mảng orders; mỗi order chứa mảng items; mỗi item có object price, attributes, discounts; các trường như note, trackingCode hoặc promotion có thể vắng mặt, có giá trị null hay có một giá trị cụ thể. Một thay đổi tưởng nhỏ — ví dụ items từ mảng sang object, quantity từ integer sang string hoặc bỏ field mà consumer cần — có thể làm hỏng tích hợp dù HTTP status vẫn là 200.

Trong **HTTP Contract DSL**, cần biểu đạt chính xác những cấu trúc consumer phụ thuộc, đồng thời tránh ràng buộc các giá trị không có ý nghĩa. Nếu test chỉ so sánh nguyên mẫu một JSON lớn, provider có thể bị khóa vào đúng số phần tử, thứ tự hoặc ID trong fixture. Nếu test chỉ kiểm tra response là JSON, những lỗi cấu trúc lồng nhau có thể lọt qua.

Bài thuộc chương **DSL hợp đồng HTTP** của module **ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING**. Module hướng đến thực hành contract testing trong Java/Spring bằng Pact, Pact Broker và Spring Cloud Contract (SCC), từ consumer interaction đến provider verification, stub generation, quản lý version, cô lập dữ liệu và CI/CD.

Trọng tâm là cách mô tả **array, object lồng nhau và dữ liệu tùy chọn** bằng Spring Cloud Contract **Groovy HTTP DSL**, kết hợp JSONPath matchers, ví dụ request/response, dữ liệu fixture và tư duy tương thích. Những ví dụ Pact JVM được dùng để đối chiếu khi hữu ích; không trộn API của Pact với SCC.

Sau bài học, bạn có thể:

1. Biểu diễn array của primitive, array của object, object trong array và array lồng nhiều cấp.
2. Sử dụng JSONPath để kiểm tra field nằm sâu trong cấu trúc JSON.
3. Chọn equality, type, regex và ràng buộc số phần tử theo nhu cầu consumer.
4. Phân biệt field vắng mặt, null, chuỗi rỗng, mảng rỗng và object rỗng.
5. Thiết kế những interaction riêng khi field có thể xuất hiện hoặc không xuất hiện.
6. Viết consumer/provider tests cho Spring/Jackson mà không phụ thuộc dữ liệu ngẫu nhiên.
7. Phát hiện thay đổi breaking trong nested JSON trước khi triển khai.

## 2. Bài toán xuyên suốt: response đơn hàng

Order-service cung cấp endpoint:

~~~http
GET /api/orders/ORD-TEST-1001 HTTP/1.1
Accept: application/json
~~~

Response:

~~~json
{
  "orderId": "ORD-TEST-1001",
  "status": "CONFIRMED",
  "items": [
    {
      "sku": "SKU-123",
      "quantity": 2,
      "price": {
        "amount": 125000,
        "currency": "VND"
      },
      "attributes": {
        "color": "blue",
        "size": "M"
      }
    },
    {
      "sku": "SKU-456",
      "quantity": 1,
      "price": {
        "amount": 89000,
        "currency": "VND"
      },
      "attributes": {}
    }
  ],
  "shipping": {
    "method": "STANDARD",
    "trackingCode": null
  },
  "appliedCoupons": [],
  "note": "Giao trong giờ hành chính"
}
~~~

Tại đây có ít nhất sáu lớp cam kết có thể quan trọng:

- **items** phải là một array, không phải object hay string JSON.
- Mỗi **items[*]** là object có sku, quantity và price.
- **price.amount** có kiểu số; price.currency có ý nghĩa đơn vị.
- **attributes** là object; với item thứ hai nó rỗng.
- **appliedCoupons** là array rỗng, khác với field không có.
- **trackingCode** có giá trị null; note là trường có thể tùy chọn theo thiết kế API.

Không mặc định mọi consumer đều cần cả sáu điều. Checkout-service có thể chỉ đọc items và total; shipping-ui có thể cần trackingCode. Hợp đồng nên phản ánh đúng nhu cầu consumer, không đơn thuần sao chép DTO provider.

## 3. Cần phân biệt cấu trúc JSON và ý nghĩa dữ liệu

| Thành phần | Cấu trúc JSON | Câu hỏi hợp đồng |
| --- | --- | --- |
| items | Array | Có được rỗng không? Có cần ít nhất một phần tử không? |
| items[0] | Object | Những field nào bắt buộc đối với consumer? |
| items[0].sku | String | Cần bất kỳ string hay pattern SKU-...? |
| items[0].quantity | Number | Integer hay decimal? Có cần lớn hơn 0? |
| items[0].price | Object | Có amount và currency không? |
| items[0].price.currency | String | Chỉ cần string hay bắt buộc VND? |
| shipping.trackingCode | Null/String/Missing | Các trạng thái nào hợp lệ và consumer xử lý thế nào? |
| appliedCoupons | Array | Rỗng có nghĩa không có coupon hay provider bỏ field? |

Type matcher chỉ kiểm tra kiểu, không tự xác minh mọi business rule. Ví dụ quantity = -1 vẫn là integer; currency = "ABC" vẫn là string. Khi consumer phụ thuộc miền giá trị, cần matcher/validator thích hợp hoặc kiểm thử logic bổ sung.

## 4. Cú pháp cơ bản của Spring Cloud Contract Groovy DSL

Ví dụ contract source của order-service:

~~~groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    name "getConfirmedOrder"
    description "Lấy đơn đã xác nhận, bao gồm danh sách mặt hàng"

    request {
        method GET()
        urlPath("/api/orders/ORD-TEST-1001")
    }

    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body(
            orderId: "ORD-TEST-1001",
            status: "CONFIRMED",
            items: [
                [
                    sku: "SKU-123",
                    quantity: 2
                ]
            ]
        )
    }
}
~~~

Trong Groovy, dấu ngoặc vuông có thể đại diện cho **list** hoặc **map** tùy cú pháp. Với body ở trên:

- items: [ ... ] tạo list.
- Phần tử bên trong [sku: ..., quantity: ...] tạo map/object.
- body(...) dùng named arguments để mô tả object JSON ở cấp cao nhất.

Hãy đọc đúng mức lồng nhau; nếu dùng items: [sku: "SKU-123"], đây là **map**, không phải list gồm một map. Khác biệt chỉ vài ký tự nhưng đổi JSON type mà consumer nhận.

### Đối chiếu hai cấu trúc

Sai nếu hợp đồng cần array:

~~~groovy
body(
    items: [sku: "SKU-123", quantity: 2]
)
~~~

Kết quả khái niệm:

~~~json
{
  "items": {
    "sku": "SKU-123",
    "quantity": 2
  }
}
~~~

Đúng khi hợp đồng cần array:

~~~groovy
body(
    items: [
        [sku: "SKU-123", quantity: 2]
    ]
)
~~~

Kết quả:

~~~json
{
  "items": [
    {"sku": "SKU-123", "quantity": 2}
  ]
}
~~~

## 5. Khai báo mảng các giá trị nguyên thủy

Mảng không bắt buộc chứa object. Một API có thể trả tags, supportedCurrencies hoặc ids:

~~~json
{
  "tags": ["priority", "fragile"],
  "retryDelaysSeconds": [1, 2, 5],
  "eligible": [true, false]
}
~~~

Khai báo bằng DSL:

~~~groovy
body(
    tags: ["priority", "fragile"],
    retryDelaysSeconds: [1, 2, 5],
    eligible: [true, false]
)
~~~

Cần phân biệt:

- Array chỉ gồm string so với array có number.
- Integer 2 so với string "2".
- Array có thứ tự với tập hợp không có thứ tự về nghiệp vụ.
- Mảng rỗng [] với field vắng mặt.

Nếu consumer dùng tag như một tập giá trị không có thứ tự, việc cố định thứ tự example có thể làm contract quá chặt. Các rule về thứ tự, số phần tử và kiểu phải được chọn dựa trên nhu cầu consumer và khả năng matcher của phiên bản SCC đang dùng.

## 6. Mảng các object có nhiều phần tử

~~~groovy
Contract.make {
    name "listOrderItems"
    description "Đơn hàng có thể chứa nhiều mặt hàng"

    request {
        method GET()
        urlPath("/api/orders/ORD-TEST-1001/items")
    }

    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body(
            items: [
                [sku: "SKU-123", quantity: 2],
                [sku: "SKU-456", quantity: 1]
            ]
        )
    }
}
~~~

Đây là example có **hai object**. Nếu không bổ sung matching rule thích hợp, generated test có thể yêu cầu những giá trị, phần tử hoặc kích thước cụ thể theo cách DSL mặc định của toolchain. Không nên suy rằng array example gồm hai phần tử có nghĩa provider luôn được trả bất kỳ số phần tử nào.

### Khi nào giữ danh sách cố định?

Danh sách cố định phù hợp nếu contract thật sự cam kết đúng phần tử, ví dụ endpoint liệt kê hai trạng thái cấu hình được định nghĩa sẵn. Không phù hợp nếu endpoint trả một danh sách đơn hàng phụ thuộc database.

Với dữ liệu động, dùng:

- Example ngắn nhưng có ý nghĩa.
- Matcher cho kiểu và format của field.
- Ràng buộc số phần tử nếu consumer cần.
- Fixture phía provider tạo dữ liệu đúng điều kiện.

## 7. Object lồng trong object

Giả sử mỗi item có price và price có currency:

~~~json
{
  "sku": "SKU-123",
  "price": {
    "amount": 125000,
    "currency": "VND"
  }
}
~~~

Groovy DSL:

~~~groovy
body(
    sku: "SKU-123",
    price: [
        amount: 125000,
        currency: "VND"
    ]
)
~~~

Ở đây price là **map**, không phải array. Việc nhầm price: [[amount: ...]] sẽ đổi price thành array gồm một object, phá consumer DTO Java như:

~~~java
record Price(long amount, String currency) {}
record Item(String sku, Price price) {}
~~~

Nếu price là object trong JSON, Jackson có thể deserialize vào Price. Nếu price chuyển thành array, cùng DTO thường không đọc được trừ khi dự án có custom deserializer rất cụ thể.

## 8. Object lồng trong phần tử của mảng

Đây là mẫu phổ biến trong các API thương mại:

~~~groovy
body(
    orderId: "ORD-TEST-1001",
    items: [
        [
            sku: "SKU-123",
            quantity: 2,
            price: [
                amount: 125000,
                currency: "VND"
            ],
            attributes: [
                color: "blue",
                size: "M"
            ]
        ]
    ]
)
~~~

Kết quả khái niệm:

~~~json
{
  "orderId": "ORD-TEST-1001",
  "items": [
    {
      "sku": "SKU-123",
      "quantity": 2,
      "price": {
        "amount": 125000,
        "currency": "VND"
      },
      "attributes": {
        "color": "blue",
        "size": "M"
      }
    }
  ]
}
~~~

Từ góc nhìn contract, đường dẫn price.amount ở phần tử đầu là items[0].price.amount. JSONPath giúp chỉ rõ một field trong cấu trúc lồng nhau khi viết matcher.

## 9. Mảng lồng trong object và mảng lồng trong mảng

### Object có mảng con

~~~json
{
  "shipment": {
    "packageIds": ["PKG-01", "PKG-02"],
    "carrier": "LOCAL"
  }
}
~~~

Groovy:

~~~groovy
body(
    shipment: [
        packageIds: ["PKG-01", "PKG-02"],
        carrier: "LOCAL"
    ]
)
~~~

### Mảng của mảng

Một API thống kê có thể trả ma trận:

~~~json
{
  "dailyQuantities": [
    [2, 3, 5],
    [1, 0, 4]
  ]
}
~~~

Groovy:

~~~groovy
body(
    dailyQuantities: [
        [2, 3, 5],
        [1, 0, 4]
    ]
)
~~~

Không nên dùng array lồng nhau chỉ vì dữ liệu mẫu được tạo tiện lợi; cấu trúc ma trận có semantics về vị trí hàng/cột. Nếu consumer cần biết mỗi số đại diện ngày nào, object có field tên có thể dễ tiến hóa hơn. Contract testing bảo vệ schema hiện tại, không tự chứng minh rằng schema đó là thiết kế tốt nhất.

## 10. JSONPath cho phần tử lồng nhau

Trong bodyMatchers của SCC, JSONPath chỉ vị trí cần áp dụng matching rule. Ví dụ với response Order:

| JSONPath | Trỏ tới |
| --- | --- |
| $.orderId | ID đơn hàng |
| $.items | Mảng items |
| $.items[0] | Phần tử đầu của mảng |
| $.items[0].sku | SKU của phần tử đầu |
| $.items[0].price.amount | Amount trong price object |
| $.items[*].sku | SKU của các phần tử trong array |
| $.shipping.trackingCode | Tracking code trong shipping |
| $.items[0].attributes.color | Màu của item đầu tiên |

Ký hiệu:

- $ là gốc JSON.
- Dấu chấm đi vào property của object.
- [0] chọn một phần tử cụ thể theo vị trí.
- [*] chọn các phần tử phù hợp trong array.

Không dùng JSONPath đến index 0 nếu API có thể hợp lệ với mảng rỗng và bạn muốn verification pass trong trường hợp đó. Một expression chọn phần tử không tồn tại không tương đương với một assertion chấp nhận mảng rỗng.

### Dùng wildcard có chủ đích

Matcher với $.items[*].sku có thể kiểm tra SKU ở nhiều phần tử, tùy engine và matcher. Nhưng wildcard không tự bảo vệ số phần tử tối thiểu hoặc việc mảng phải tồn tại đúng cách. Khi yêu cầu là "có ít nhất một mặt hàng", cần ràng buộc occurrence/size riêng hoặc có kịch bản test thể hiện điều kiện đó.

## 11. Matching rules cho field lồng nhau

Ví dụ SCC response matcher:

~~~groovy
response {
    status OK()
    headers {
        contentType(applicationJson())
    }
    body(
        orderId: "ORD-TEST-1001",
        items: [
            [
                sku: "SKU-123",
                quantity: 2,
                price: [
                    amount: 125000,
                    currency: "VND"
                ]
            ]
        ]
    )
    bodyMatchers {
        jsonPath('$.items[0].sku', byRegex('SKU-[A-Z0-9-]+'))
        jsonPath('$.items[0].quantity', byType())
        jsonPath('$.items[0].price.amount', byType())
        jsonPath('$.items[0].price.currency', byEquality())
    }
}
~~~

Ở đây:

- sku có pattern SKU-...; provider không cần trả đúng SKU-123 nếu dữ liệu thực khác nhưng vẫn theo format cam kết.
- quantity phải có kiểu phù hợp example (integer).
- amount được kiểm tra theo kiểu số tương ứng.
- currency dùng equality do consumer có thể xử lý riêng VND.

**Matcher chỉ áp dụng tại đường dẫn được chỉ ra.** Một matcher tại $.items[0].quantity không tự bảo vệ mọi items[*].quantity. Khi danh sách có nhiều phần tử, hãy dùng matcher và cardinality đúng với toàn bộ collection theo khả năng DSL/version đang áp dụng.

### Chú ý hàm matcher theo phiên bản

Spring Cloud Contract cung cấp nhiều dạng matcher như byEquality, byType và byRegex; cú pháp chi tiết hoặc cách generator chuyển chúng thành assertion có thể khác giữa các bản. Trong bài, code minh họa ý tưởng phổ biến; tại dự án thực tế cần ghim SCC plugin version và xác minh test/stub được sinh tương ứng trong giai đoạn thực thi của pipeline.

## 12. Cố định value hay chỉ kiểm tra type?

Trong array items, không phải field nào cũng cần equality:

| Field | Example | Matcher gợi ý | Lý do |
| --- | --- | --- | --- |
| sku | SKU-123 | Regex hoặc string type | SKU thực có thể thay đổi. |
| quantity | 2 | Integer type, thêm miền giá trị nếu cần | Giá trị phụ thuộc đơn hàng. |
| price.amount | 125000 | Numeric type | Giá thay đổi, nhưng cần đúng biểu diễn. |
| price.currency | VND | Equality khi chỉ hỗ trợ VND | Đơn vị tiền ảnh hưởng cách tính. |
| status | CONFIRMED | Equality khi consumer phân nhánh | Discriminator quan trọng. |
| shipping.method | STANDARD | Equality nếu kịch bản cần phương thức này | Không phải mọi string hợp lệ. |

Type matcher không chứng minh quantity > 0. Regex cho sku không chứng minh SKU tồn tại trong database. Các quy tắc liên quan business consistency, ví dụ sum(itemTotals) bằng totalAmount, thường cần test nghiệp vụ riêng hoặc custom assertion phù hợp.

## 13. Số lượng phần tử của array là một phần hợp đồng khi nào?

Các trường hợp thường gặp:

1. **Danh sách phải có ít nhất một phần tử.** Ví dụ order được xác nhận bắt buộc có items.
2. **Danh sách có thể rỗng.** Ví dụ appliedCoupons = [] nếu không có coupon.
3. **Danh sách tối đa N phần tử.** Ví dụ API chỉ trả tối đa 20 records cho mỗi trang.
4. **Danh sách phải có đúng N phần tử.** Chỉ khi consumer phụ thuộc số lượng cụ thể; ví dụ cặp min/max dạng tuple.

Trong các phiên bản SCC hỗ trợ matcher occurrence, có thể dùng dạng tương tự:

~~~groovy
bodyMatchers {
    jsonPath('$.items', byType {
        minOccurrence(1)
    })
}
~~~

Mục đích là mô tả ràng buộc số phần tử ngoài việc kiểm tra kiểu collection. Cú pháp và khả năng áp dụng occurrence phải được xác minh trên SCC version cụ thể của dự án; không xem ví dụ như bảo đảm cho mọi DSL engine hoặc mọi loại JSONPath.

### Một lỗi phổ biến

Chỉ viết:

~~~groovy
jsonPath('$.items[0].sku', byType())
~~~

không diễn đạt đầy đủ contract rằng mọi phần tử đều có sku và có ít nhất một phần tử. Kịch bản rỗng cần được mô tả/kiểm thử có chủ đích, không trông chờ JSONPath index 0 có hành vi bạn không xác định.

## 14. Mảng rỗng là một giá trị có nghĩa

Giả sử đơn hàng chưa áp dụng coupon:

~~~json
{
  "orderId": "ORD-TEST-1001",
  "appliedCoupons": []
}
~~~

Trong DSL:

~~~groovy
body(
    orderId: "ORD-TEST-1001",
    appliedCoupons: []
)
~~~

Không nhầm những trường hợp:

~~~json
{"appliedCoupons": []}
~~~

~~~json
{"appliedCoupons": null}
~~~

~~~json
{}
~~~

Chúng có thể được consumer xử lý khác nhau:

- []: có collection, hiện không có phần tử.
- null: property có mặt nhưng không có một collection value.
- Vắng mặt: producer không gửi property.

Java DTO có thể dùng List<String>, nhưng việc Jackson map missing và null ra sao còn phụ thuộc constructor, null handling, default values và validation. Một test chỉ chạy với [] không chứng minh consumer xử lý an toàn trường hợp null hoặc missing.

## 15. Null, missing, empty string và empty object

Bốn trường hợp dưới đây khác nhau:

~~~json
{"trackingCode": null}
~~~

~~~json
{}
~~~

~~~json
{"trackingCode": ""}
~~~

~~~json
{"tracking": {}}
~~~

SCC example có thể biểu diễn giá trị null:

~~~groovy
body(
    trackingCode: null
)
~~~

Nếu muốn field **vắng mặt**, không khai báo key đó trong body:

~~~groovy
body(
    shippingMethod: "STANDARD"
)
~~~

Nếu muốn object rỗng:

~~~groovy
body(
    attributes: [:]
)
~~~

Nếu muốn array rỗng:

~~~groovy
body(
    appliedCoupons: []
)
~~~

Các ví dụ trên mô tả dữ liệu mong muốn; với response matchers và việc serializer bỏ qua null, phải kiểm tra JSON thực sự được tạo bởi provider và generated test có xác minh key hiện diện hay không. Không suy rằng JSON null, null Java và absent key tương đương.

## 16. Dữ liệu tùy chọn: hai nghĩa phải phân biệt

Một field được gọi là "optional" có thể có ít nhất hai nghĩa:

**Ý nghĩa A — request không bắt buộc gửi field.**

~~~json
{
  "sku": "SKU-123",
  "quantity": 2
}
~~~

Hoặc:

~~~json
{
  "sku": "SKU-123",
  "quantity": 2,
  "note": "Gói quà"
}
~~~

**Ý nghĩa B — response provider đôi lúc có field và đôi lúc không.**

~~~json
{
  "shipmentId": "SHIP-01",
  "status": "PENDING"
}
~~~

Hoặc:

~~~json
{
  "shipmentId": "SHIP-01",
  "status": "SHIPPED",
  "trackingCode": "TRK-1001"
}
~~~

Hai ý nghĩa này cần cách thử khác nhau. Ở request, một stub có thể cần chấp nhận cả trường hợp note không có và có. Ở response, provider phải được xác minh bằng các trạng thái/interaction thích hợp, tránh giả định cú pháp optional request có thể áp nguyên xi cho response.

## 17. Optional trong request của Spring Cloud Contract

Trong các phiên bản Groovy DSL hỗ trợ optional request matcher, có thể đánh dấu một property ở **phía consumer/request** với optional(regex(...)). Ví dụ khái niệm:

~~~groovy
Contract.make {
    name "reserveWithOptionalNote"
    description "Checkout có thể gửi hoặc không gửi ghi chú đặt hàng"

    request {
        method POST()
        url("/api/reservations")
        headers {
            contentType(applicationJson())
        }
        body(
            sku: "SKU-123",
            quantity: 2,
            note: $(consumer(optional(regex('[A-Za-z ]+'))),
                    producer("Handle with care"))
        )
    }

    response {
        status CREATED()
    }
}
~~~

Trong ví dụ:

- **consumer side** của request xác định request nào stub chấp nhận.
- **producer side** đưa một giá trị mẫu xác định để generated provider test có thể gửi request cụ thể.
- optional đánh dấu trường có thể không xuất hiện trong request stub matching, theo DSL/version hỗ trợ.

Tên hàm optional và vị trí áp dụng phải được xác minh với phiên bản Spring Cloud Contract đang dùng; không mặc định mọi kiểu DSL/matcher có cùng tính năng. Đặc biệt, **không dùng một response optional matcher chỉ vì request có hỗ trợ optional()**.

Nếu provider cần phân biệt hai behavior khi note vắng mặt và có mặt, cách dễ review nhất thường là hai contract interactions có tên riêng, cùng với tests xác minh logic default của provider.

## 18. Response optional: không áp dụng mù quáng matcher request

Giả sử endpoint /api/shipments/SHIP-01 có hai trạng thái:

Khi đang chờ vận chuyển:

~~~json
{
  "shipmentId": "SHIP-01",
  "status": "PENDING"
}
~~~

Khi đã được giao cho đơn vị vận chuyển:

~~~json
{
  "shipmentId": "SHIP-01",
  "status": "SHIPPED",
  "trackingCode": "TRK-1001"
}
~~~

Một lựa chọn rõ ràng là viết **hai hợp đồng** thể hiện hai trường hợp:

| Hợp đồng | Trạng thái dữ liệu test | Response |
| --- | --- | --- |
| getShipmentPending | Shipment chưa được giao | status=PENDING, không có trackingCode |
| getShipmentShipped | Shipment đã được giao | status=SHIPPED, có trackingCode |

Ví dụ trường hợp shipped:

~~~groovy
Contract.make {
    name "getShipmentShipped"
    description "Khi shipment đã giao cho carrier, trả trackingCode"

    request {
        method GET()
        urlPath("/api/shipments/SHIP-SHIPPED")
    }
    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body(
            shipmentId: "SHIP-SHIPPED",
            status: "SHIPPED",
            trackingCode: "TRK-1001"
        )
    }
}
~~~

Ví dụ trường hợp pending:

~~~groovy
Contract.make {
    name "getShipmentPending"
    description "Khi shipment còn pending, response không có trackingCode"

    request {
        method GET()
        urlPath("/api/shipments/SHIP-PENDING")
    }
    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body(
            shipmentId: "SHIP-PENDING",
            status: "PENDING"
        )
    }
}
~~~

**Lưu ý quan trọng:** body không khai báo trackingCode ở kịch bản pending không tự bảo đảm generated provider test sẽ bác bỏ mọi field bổ sung. Một matcher JSON object có thể cho phép key ngoài kỳ vọng tùy generator/cấu hình. Nếu tính **không hiện diện** của field là quy tắc bắt buộc, hãy kiểm tra generated assertions và bổ sung test explicit absence bằng JSONPath hoặc Jackson JSON node trong test phù hợp.

Điều thiết yếu là consumer có thể phân biệt hai trạng thái bằng status; test consumer cũng phải chạy cả hai payload, không chỉ provider contract.

## 19. Khi nào dùng một contract, khi nào tách nhiều contract?

Tách contract khi consumer cần xử lý **hành vi khác nhau**:

- Phản hồi rỗng và phản hồi có dữ liệu.
- Shipment PENDING không có trackingCode và SHIPPED có trackingCode.
- Một request không gửi optional field kích hoạt default, request có field kích hoạt lựa chọn riêng.
- Kết quả có cấu trúc validation errors khác nhau.

Cân nhắc giữ một contract khi:

- Khác biệt chỉ ở giá trị dữ liệu động, matcher đã mô tả chính xác miền cho phép.
- Một mảng có 1, 2 hay 20 phần tử đều cùng shape và consumer không phụ thuộc số lượng cụ thể.
- SKU, orderId hoặc timestamp chỉ thay giá trị nhưng kiểu/format không đổi.

Không nhân đôi mỗi tổ hợp field optional thành một contract nếu chúng không mang hành vi khác biệt. Với N field độc lập, có thể có đến 2^N tổ hợp; contract suite cần tập kịch bản đại diện theo nhu cầu consumer, còn property-based tests hoặc unit tests kiểm tra thêm tổ hợp.

### Quy tắc quyết định nhanh

~~~text
Sự khác biệt có đổi điều consumer quan sát hoặc xử lý?
    |
    +-- Có --> Viết interaction riêng hoặc matcher/constraint rõ.
    |
    +-- Không --> Dùng một shape contract và matcher thích hợp.
~~~

Không sử dụng "tùy chọn" như cách bỏ qua một field đang có ý nghĩa nghiệp vụ đối với consumer.

## 20. Trường tùy chọn nằm trong từng phần tử của mảng

Giả sử items có thể có discount:

~~~json
{
  "items": [
    {
      "sku": "SKU-123",
      "quantity": 2,
      "discount": {
        "amount": 10000,
        "reason": "LOYALTY"
      }
    },
    {
      "sku": "SKU-456",
      "quantity": 1
    }
  ]
}
~~~

Điều này khác với toàn bộ array items tùy chọn. Cấu trúc items luôn là array, nhưng **mỗi phần tử** có thể có hoặc không có discount.

Trong Groovy, một example có thể viết:

~~~groovy
body(
    items: [
        [
            sku: "SKU-123",
            quantity: 2,
            discount: [
                amount: 10000,
                reason: "LOYALTY"
            ]
        ],
        [
            sku: "SKU-456",
            quantity: 1
        ]
    ]
)
~~~

Ví dụ này minh họa **hai biến thể phần tử**. Nó không mặc nhiên tạo ra quy tắc "discount có thể hiện diện hoặc vắng mặt trên bất kỳ phần tử nào" trong mọi DSL matcher. Nếu consumer cần cả hai dạng, hãy chọn strategy rõ:

1. Hai interaction có dữ liệu fixture đại diện cho từng tình huống, nếu ảnh hưởng behavior.
2. Matcher cho shape của phần tử và trường discount ở trường hợp có discount.
3. Consumer deserializer/handler tests xử lý cả phần tử có discount và không có discount.

Đừng để test chỉ assert items[0].discount rồi kết luận mọi phần tử trong mảng được bảo vệ.

## 21. Mảng rỗng và mảng không có phần tử hợp lệ

Một API phân trang có thể trả:

~~~json
{
  "page": 0,
  "size": 20,
  "totalElements": 0,
  "items": []
}
~~~

Trong khi API tìm thấy kết quả trả:

~~~json
{
  "page": 0,
  "size": 20,
  "totalElements": 1,
  "items": [
    {"sku": "SKU-123", "available": 7}
  ]
}
~~~

Cần hai contract khi consumer thực sự phải xử lý khác nhau: màn hình empty state vs danh sách kết quả. Việc đặt ví dụ items=[] có ý nghĩa **có array nhưng không có dữ liệu**, không đồng nghĩa API thất bại hay HTTP 404.

### Contract trang rỗng

~~~groovy
Contract.make {
    name "searchStockReturnsEmptyPage"
    description "Tìm kiếm không có kết quả vẫn trả HTTP 200 và items rỗng"

    request {
        method GET()
        urlPath("/api/stocks?query=NO-MATCH")
    }
    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body(
            page: 0,
            size: 20,
            totalElements: 0,
            items: []
        )
    }
}
~~~

Với Spring MVC, lưu ý DSL request URL có cả query string có thể được xử lý khác so với urlPath và queryParameters; cần chọn đúng cú pháp cho phiên bản SCC khi dùng query matching thực tế. Điểm cần học ở đây là body schema và empty collection.

### Bẫy của matchers cardinality

Không dùng minOccurrence(1) nếu items=[] là trạng thái hợp lệ. Ngược lại, đừng chỉ dùng byType() cho items rồi tự suy rằng API bảo đảm có ít nhất một item. Yêu cầu số phần tử phải được công bố rõ theo từng endpoint/interaction.

## 22. Phân trang, giới hạn kích thước và thứ tự mảng

Response trang dữ liệu:

~~~json
{
  "page": 1,
  "size": 10,
  "totalElements": 27,
  "items": [
    {"id": "ORD-101", "createdAt": "2026-12-10T08:00:00Z"},
    {"id": "ORD-100", "createdAt": "2026-12-09T08:00:00Z"}
  ]
}
~~~

Có ba loại cam kết khác nhau:

1. **Shape:** items là array, từng item có id và createdAt.
2. **Cardinality:** items có thể có 0..size phần tử, tùy trang.
3. **Ordering:** items có thể được sắp xếp theo createdAt giảm dần.

Type matcher và occurrence matcher có thể bảo vệ hai phần đầu. Chúng không tự đảm bảo mọi item được sắp đúng thời gian. Nếu thứ tự là contract quan trọng, cần test kiểm tra ordering bằng fixture thích hợp hoặc assertion bổ sung.

Ví dụ, response example hai phần tử theo một thứ tự không chứng minh mọi production response đều theo thứ tự đó khi matcher chỉ kiểm tra kiểu. Ngược lại, khóa equality toàn bộ list có thể làm test khó duy trì khi dữ liệu được phân trang động.

## 23. Response matcher và hai mặt consumer/producer trong SCC

SCC có khái niệm hai phía của giá trị động: consumer side và producer side. Ý nghĩa áp dụng phụ thuộc vị trí request/response.

| Vị trí | Consumer side thường phục vụ | Producer side thường phục vụ |
| --- | --- | --- |
| Request | Matcher mà stub dùng để nhận request từ consumer | Ví dụ request cụ thể generated provider test sẽ gửi |
| Response | Giá trị mẫu mà stub trả cho consumer | Matcher mà generated provider test áp lên provider response |

Ví dụ minh họa cho **response**:

~~~groovy
body(
    sku: $(consumer("SKU-123"),
           producer(regex('SKU-[A-Z0-9-]+')))
)
~~~

Ý nghĩa: stub có một SKU ổn định để consumer test dùng, còn phía provider verification được phép trả giá trị khác nếu đáp ứng pattern SKU-...

Ví dụ minh họa cho **request**:

~~~groovy
body(
    sku: $(consumer(regex('SKU-[A-Z0-9-]+')),
           producer("SKU-123"))
)
~~~

Ý nghĩa: stub chấp nhận request có SKU theo pattern, còn generated provider test gửi example SKU-123.

Đây là một điểm đảo chiều dễ nhầm. Không copy một expression giữa request và response mà không xem lại bên nào gửi dữ liệu, bên nào kiểm tra. Groovy DSL hỗ trợ các cú pháp tương đương như value hoặc $ theo version; dùng một quy ước thống nhất trong dự án.

## 24. Java/Spring DTO cho dữ liệu lồng nhau

Giả sử consumer dùng Java records:

~~~java
import java.util.List;
import java.util.Map;

public record OrderView(
    String orderId,
    String status,
    List<LineItem> items,
    ShippingView shipping,
    List<String> appliedCoupons,
    String note
) {}

public record LineItem(
    String sku,
    Integer quantity,
    PriceView price,
    Map<String, String> attributes
) {}

public record PriceView(
    Long amount,
    String currency
) {}

public record ShippingView(
    String method,
    String trackingCode
) {}
~~~

Để bảo vệ contract, consumer test nên deserialize JSON từ stub qua **ObjectMapper/client thực tế**, sau đó chạy logic sử dụng các field đó. Không chỉ tạo new OrderView(...) trực tiếp trong test, vì như vậy bỏ qua lỗi JSON field name, nested structure và null behavior.

### Ví dụ consumer test về cấu trúc

~~~java
OrderView order = objectMapper.readValue(
    exampleResponseBody,
    OrderView.class
);

assertEquals("ORD-TEST-1001", order.orderId());
assertNotNull(order.items());
assertFalse(order.items().isEmpty());
assertEquals("SKU-123", order.items().get(0).sku());
assertEquals("VND", order.items().get(0).price().currency());
~~~

Đây là ví dụ assertion trong consumer test, không thay cho Pact provider verification hoặc SCC-generated provider test. Consumer test bảo vệ khả năng **đọc và sử dụng response**, provider verification bảo vệ khả năng **provider sinh response đúng contract**.

## 25. Bean Validation cho list và phần tử bên trong

Với Spring Boot sử dụng Jakarta Validation, có thể diễn đạt yêu cầu request:

~~~java
import jakarta.validation.Valid;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotEmpty;
import jakarta.validation.constraints.NotNull;
import java.util.List;

public record ReserveRequest(
    @NotEmpty List<@Valid ReserveItem> items,
    String note
) {}

public record ReserveItem(
    @NotBlank String sku,
    @NotNull @Min(1) Integer quantity
) {}
~~~

Điểm cần nhớ:

- @NotEmpty trên List yêu cầu list không null và không rỗng.
- @Valid yêu cầu thực thi nested validation cho phần tử khi validation được kích hoạt.
- @Min(1) bảo vệ miền dữ liệu của quantity, không chỉ kiểu integer.
- note không có ràng buộc bắt buộc trong ví dụ và có thể null.

Validation constraints là quy tắc của ứng dụng. SCC DSL cần mô tả những trường hợp request/response tương ứng, đặc biệt request thiếu items hoặc items=[] trả lỗi gì. Đừng cho rằng Bean Validation tự tạo HTTP contract/stub cho tất cả nhánh.

Nếu request items=[] bị Bean Validation bác bỏ, response HTTP có thể là 400 với error body theo global exception handler. Contract phải khai báo **status và shape** mà consumer được bảo đảm, không nêu tên exception Java nội bộ làm cam kết.

## 26. Jackson: missing, null và default ở boundary

Một Java record:

~~~java
public record ShipmentView(
    String shipmentId,
    String trackingCode
) {}
~~~

Khi deserialize:

~~~json
{"shipmentId":"SHIP-01"}
~~~

và:

~~~json
{"shipmentId":"SHIP-01","trackingCode":null}
~~~

đều có thể dẫn tới trackingCode null trong cấu hình Jackson thông thường, nhưng đây không phải cơ sở để kết luận chúng tương đương về mặt HTTP contract. Các cài đặt như required creator properties, null handling, custom deserializer, validation, JsonNode inspection hoặc serialization inclusion có thể làm khác biệt đáng kể.

### Phân biệt ngay ở JSON node

~~~java
JsonNode root = objectMapper.readTree(json);

boolean hasField = root.has("trackingCode");
boolean isNull = root.path("trackingCode").isNull();
boolean isMissing = root.path("trackingCode").isMissingNode();
~~~

Với JsonNode:

- has("trackingCode") cho biết property có tồn tại hay không, kể cả nếu value là JSON null.
- path(...).isNull() xác định JSON null.
- path(...).isMissingNode() xác định property không có ở vị trí truy vấn.

Nếu quy tắc "PENDING không bao giờ gửi trackingCode" quan trọng, kiểm tra key thực sự vắng mặt thay vì chỉ assert Java String == null.

Không thêm default ngẫu nhiên để làm contract test pass. Nếu consumer tự thay missing quantity bằng 0, lỗi provider bỏ field quantity có thể bị che giấu. Default chỉ an toàn khi contract quy định rõ ý nghĩa của missing và consumer chấp nhận nó.

## 27. Khi provider trả field optional bằng @JsonInclude

Ví dụ provider DTO:

~~~java
import com.fasterxml.jackson.annotation.JsonInclude;

@JsonInclude(JsonInclude.Include.NON_NULL)
public record ShipmentResponse(
    String shipmentId,
    String status,
    String trackingCode
) {}
~~~

Với NON_NULL, một trackingCode null thường không được serialize thành field trong JSON response:

~~~json
{
  "shipmentId": "SHIP-PENDING",
  "status": "PENDING"
}
~~~

Nếu thay bằng cấu hình luôn serialize null:

~~~json
{
  "shipmentId": "SHIP-PENDING",
  "status": "PENDING",
  "trackingCode": null
}
~~~

đó là thay đổi representation, có thể ảnh hưởng consumer strict schema hoặc code dựa trên tính hiện diện của property.

Đối với list, NON_NULL không tự làm array rỗng biến mất, vì [] là giá trị không null. Những inclusion policies khác như NON_EMPTY có thể bỏ cả collection rỗng; phải kiểm tra cấu hình ObjectMapper thực tế.

Nếu contract yêu cầu items=[] thì serializer bỏ items khi list rỗng có thể tạo breaking change. Test provider nên dùng đúng ObjectMapper và web layer thực, không mock JSON body cứng thay implementation cần xác minh.

## 28. Provider fixture cho danh sách và cấu trúc lồng nhau

Để xác minh response có array lồng nhau, provider cần dữ liệu test tạo lại được:

~~~text
Order:
  orderId = ORD-TEST-1001
  status = CONFIRMED
  items:
    - SKU-123, quantity=2, amount=125000, currency=VND
    - SKU-456, quantity=1, amount=89000, currency=VND
~~~

Một setup minh họa:

~~~java
@BeforeEach
void prepareOrder() {
    orderFixture.replaceOrder(
        "ORD-TEST-1001",
        List.of(
            new ItemFixture("SKU-123", 2, 125000L, "VND"),
            new ItemFixture("SKU-456", 1, 89000L, "VND")
        )
    );
}
~~~

Các helper như replaceOrder và ItemFixture là code ứng dụng thử nghiệm cần được triển khai trong project. Ý tưởng là một state xác định, không phụ thuộc database production, random IDs hoặc dữ liệu của test chạy trước.

**Nếu order của hai test có chung ID mà chạy đồng thời trên database dùng chung, chúng có thể ghi đè nhau.** Có thể dùng database/schema riêng, transaction isolation, unique fixture namespaces hoặc Testcontainers cho từng job. Cố định example trong contract không yêu cầu mọi test chạy trên cùng một bảng dùng chung.

## 29. Giữ response example ổn định nhưng không khóa dữ liệu động

Một example hợp đồng:

~~~json
{
  "items": [
    {
      "sku": "SKU-123",
      "quantity": 2,
      "price": {
        "amount": 125000,
        "currency": "VND"
      }
    }
  ]
}
~~~

có thể được tái tạo trong mọi lần chạy consumer test. Nhưng provider thực có thể trả SKU-456 và quantity=1, miễn matcher phản ánh đúng phạm vi consumer chấp nhận.

Tách hai câu hỏi:

1. **Giá trị ví dụ có ổn định để sinh stub/contract artifact không?**
2. **Giá trị provider thật cần tương thích như thế nào?**

Matching rules giải quyết câu thứ hai. Không dùng random UUID, Instant.now() hoặc collection shuffle trực tiếp trong contract builder nếu khiến artifact thay đổi không cần thiết giữa các build.

Với response cần date/time hoặc UUID, dùng example ổn định và matcher format tương ứng; nếu consumer phụ thuộc chính giá trị thì mới yêu cầu equality. Không đóng băng dữ liệu runtime chỉ để generated provider test pass.

## 30. JSONPath và cấu trúc lỗi validation lồng nhau

Một API trả lỗi nhiều trường:

~~~json
{
  "code": "VALIDATION_ERROR",
  "details": [
    {
      "path": "items[0].quantity",
      "messages": ["must be greater than or equal to 1"]
    },
    {
      "path": "items[1].sku",
      "messages": ["must not be blank"]
    }
  ]
}
~~~

Ví dụ SCC:

~~~groovy
response {
    status BAD_REQUEST()
    headers {
        contentType(applicationJson())
    }
    body(
        code: "VALIDATION_ERROR",
        details: [
            [
                path: "items[0].quantity",
                messages: ["must be greater than or equal to 1"]
            ]
        ]
    )
    bodyMatchers {
        jsonPath('$.code', byEquality())
        jsonPath('$.details[0].path', byType())
    }
}
~~~

Nếu consumer chỉ cần code và field path, không nên khóa cứng câu chữ message có thể được bản địa hóa. Nếu consumer hiển thị đúng message từ provider và coi đó là contract, cần quyết định matcher chặt hơn cho message hoặc quy định contract địa phương hóa rõ.

Các chi tiết như thứ tự errors có thể không ổn định. Test chỉ cần array với các phần tử đúng shape không nên giả định lỗi ở index 0 luôn là quantity nếu nghiệp vụ không cam kết thứ tự.

## 31. Cùng một endpoint nhưng nhiều biến thể array request

Với POST /api/reservations:

Request thành công:

~~~json
{
  "items": [
    {"sku":"SKU-123","quantity":2}
  ]
}
~~~

Request items rỗng:

~~~json
{
  "items": []
}
~~~

Request items bị bỏ:

~~~json
{}
~~~

Request có phần tử invalid:

~~~json
{
  "items": [
    {"sku":"SKU-123","quantity":0}
  ]
}
~~~

Không nhập bốn trường hợp thành một matcher quá rộng rồi hy vọng mọi nhánh trả đúng status. Nếu consumer phụ thuộc behavior:

| Kịch bản | Contract name gợi ý | Response |
| --- | --- | --- |
| Một item hợp lệ | createReservationWithItems | 201 |
| Mảng rỗng | rejectReservationWithEmptyItems | 400 |
| Thiếu items | rejectReservationWithoutItems | 400 |
| quantity = 0 | rejectReservationWithInvalidQuantity | 400 |

Nếu API không phân biệt missing và empty array, có thể vẫn cần hai interaction để bảo vệ cả hai input hợp lệ/không hợp lệ; còn nếu chỉ một trường hợp là nhu cầu consumer, ưu tiên contract theo nhu cầu thật và đưa các trường hợp khác vào validation/unit/integration tests.

## 32. So sánh với Pact JVM cho nested array

Pact là consumer-driven: consumer mô tả request sẽ gửi và response cần đọc. SCC thường dùng contract DSL được quản lý ở provider hoặc shared contract repository, rồi sinh provider tests và stub.

Ví dụ Pact DSL cho một response có array items:

~~~java
@Pact(consumer = "checkout-service", provider = "order-service")
RequestResponsePact orderPact(PactDslWithProvider builder) {
    return builder
        .given("ORD-TEST-1001 tồn tại")
        .uponReceiving("Checkout lấy một đơn có item")
        .path("/api/orders/ORD-TEST-1001")
        .method("GET")
        .willRespondWith()
        .status(200)
        .body(new PactDslJsonBody()
            .stringValue("orderId", "ORD-TEST-1001")
            .array("items")
                .object()
                    .stringType("sku", "SKU-123")
                    .integerType("quantity", 2)
                .closeObject()
            .closeArray())
        .toPact();
}
~~~

Đoạn trên cho thấy cách Pact tạo object bên trong array và type matchers. DSL method chaining/cú pháp chi tiết cần phù hợp phiên bản Pact JVM. Trong Pact, có những API như eachLike/minArrayLike tùy phiên bản để diễn đạt mảng có cấu trúc phần tử lặp; không coi example một phần tử là yêu cầu luôn đúng một phần tử khi matcher đã quy định khác.

| Nhu cầu | SCC Groovy HTTP DSL | Pact JVM |
| --- | --- | --- |
| Nested JSON example | Groovy maps/lists trong body | PactDslJsonBody với array/object |
| Matcher field lồng | bodyMatchers + JSONPath | Type/regex/array matcher của Pact DSL |
| Optional request | Request-side optional matcher tùy DSL/version | Consumer interaction hoặc matcher theo Pact specification |
| Optional response | Biến thể interaction/response, kiểm tra generated assertions | Mô tả các response consumer cần và hành vi deserializer |
| Tập contract | File dưới contracts trong provider project | Pact theo consumer/provider và version |
| Provider verification | Generated tests từ SCC contract | Pact verifier tải pact |

Không dùng cú pháp SCC như bodyMatchers { jsonPath(...) } trực tiếp trong Pact DSL và không dùng Pact eachLike như hàm mặc định của SCC.

## 33. Các thay đổi tiến hóa nested schema có thể gây breaking change

Giả sử contract hiện tại:

~~~json
{
  "items": [
    {
      "sku": "SKU-123",
      "quantity": 2
    }
  ]
}
~~~

| Thay đổi | Nguy cơ |
| --- | --- |
| items array thành object | Breaking JSON type. |
| Đổi items[].sku thành items[].productCode | Consumer cũ không đọc được path. |
| Đổi quantity integer thành string | DTO và logic số học có thể lỗi. |
| Xóa field price.currency trong nested object | Consumer tính/hiển thị tiền có thể lỗi. |
| Bỏ items khi rỗng thay vì trả [] | Consumer có thể không xử lý missing. |
| Đổi discount null thành missing | Có thể breaking nếu consumer phân biệt. |
| Thêm field object vào item | Thường ít rủi ro nếu consumer bỏ qua unknown field, nhưng strict deserializer có thể lỗi. |
| Đổi thứ tự array | Breaking nếu consumer dựa vào thứ tự. |
| Mảng có thể rỗng thay vì luôn >=1 | Breaking nếu consumer giả định luôn có item. |

Chiến lược chuyển đổi:

1. Xác định consumer nào phụ thuộc field/path.
2. Thêm field hoặc shape mới theo hướng tương thích nếu có thể.
3. Giữ shape cũ trong thời gian consumer versions cũ còn được hỗ trợ.
4. Cập nhật consumer tests/stubs và contract.
5. Chạy provider verification với toàn bộ tập hợp đồng/versions cần thiết.
6. Chỉ xóa field/shape cũ sau migration và theo support policy.

Khi không thể duy trì song song hai shape, cân nhắc API/media type version mới thay vì đổi cùng path một cách đột ngột.

## 34. CI/CD: mảng và optional dữ liệu cần được xác minh ở cả hai đầu

Một quy trình hợp lý:

~~~mermaid
flowchart TD
    A["Viết DSL cho array/nested/optional scenarios"] --> B["Lưu examples ổn định"]
    B --> C["Sinh provider tests và stubs bằng SCC"]
    C --> D["Consumer test đọc JSON qua client thật"]
    D --> E["Provider tests chạy trên implementation thật"]
    E --> F["Kiểm tra case empty/missing/null/present"]
    F --> G["Publish versioned stub artifact"]
    G --> H["Deploy theo compatibility policy"]
~~~

Nếu tổ chức dùng Pact Broker song song:

~~~text
Consumer Pact test
    -> publish pact với consumer version
    -> provider verifier chọn pact versions
    -> verify provider code
    -> publish verification với provider version
    -> can-i-deploy cho environment đích
~~~

SCC-generated stub artifact và Pact Broker verification results là **hai luồng dữ liệu khác nhau**; cần version và ownership riêng. Việc một SCC contract trong provider test pass không tự chứng minh Pact của một consumer độc lập đã được verify.

### Kiểm tra các phiên bản consumer còn hoạt động

Provider mới trả items=[] hoặc bỏ trackingCode có thể pass contract mới nhưng làm consumer cũ lỗi. Nếu dùng Pact, provider CI cần chọn pacts của các consumer versions còn deployed/released và hỗ trợ, không chỉ main branch mới nhất. Nếu dùng SCC, cần quản lý contract/stub versions theo chính sách tương thích và kiểm tra với consumer versions liên quan.

## 35. Lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| Provider test báo expected array nhưng actual object | Dùng map thay list trong Groovy body, hoặc provider serializer đổi shape | Kiểm tra body items: [[...]] và JSON thực. |
| JSONPath không tìm thấy items[0] | Array rỗng hoặc missing | Tách empty case và cardinality rule. |
| Test PASS dù một item thiếu sku | Matcher chỉ trỏ index 0 hoặc chỉ kiểm tra ví dụ đầu | Kiểm tra wildcard/element rules và generated assertions. |
| Test FAIL khi list có thêm item | Equality hoặc size constraint quá chặt | Dùng type/occurrence matcher phù hợp. |
| Mảng [] biến mất ở runtime | Jackson inclusion policy bỏ empty values | Kiểm tra ObjectMapper config và DTO. |
| trackingCode null và missing bị đối xử như nhau | DTO che mất khác biệt presence | Kiểm tra JsonNode.has/isMissingNode/isNull. |
| Request thiếu note bị từ chối | Stub matcher yêu cầu field, optional request chưa được cấu hình | Dùng optional request DSL khi được hỗ trợ hoặc hai interactions. |
| Optional response không được bảo vệ | Chỉ khai báo một response có field, không có case absent | Bổ sung interaction/state và consumer deserializer test. |
| Provider fixture gây list có thứ tự khác | Truy vấn DB không ORDER BY hoặc dữ liệu dùng chung | Cố định fixture, nêu rõ ordering policy. |
| quantity=0 được chấp nhận dù nghiệp vụ cấm | byType chỉ bảo vệ integer | Thêm validation test và matcher miền giá trị phù hợp. |
| Response contract khác stub | Consumer/producer sides được đảo nhầm | Đối chiếu request vs response matching semantics. |
| Test local PASS, CI FAIL | Timezone, random data, database state hoặc plugin version khác | Dùng fixture xác định, ghim versions và kiểm tra generated tests. |
| Provider trả thêm field và consumer strict parser lỗi | Chỉ verify provider, chưa test consumer decoder | Chạy consumer deserialization tests với stub thật. |

## 36. Bài tập thực hành có đáp án

Provider inventory-service trả:

~~~json
{
  "sku": "SKU-123",
  "warehouses": [
    {
      "warehouseId": "WH-01",
      "bins": [
        {"binId": "B-01", "available": 5},
        {"binId": "B-02", "available": 2}
      ]
    }
  ],
  "note": null
}
~~~

### Nhiệm vụ A — phân tích shape

Xác định:

- warehouses là array.
- warehouses[0] là object.
- warehouses[0].bins là array.
- bins[0].available là integer.
- note hiện diện với giá trị null.

### Nhiệm vụ B — viết body Groovy

~~~groovy
body(
    sku: "SKU-123",
    warehouses: [
        [
            warehouseId: "WH-01",
            bins: [
                [binId: "B-01", available: 5],
                [binId: "B-02", available: 2]
            ]
        ]
    ],
    note: null
)
~~~

### Nhiệm vụ C — viết JSONPath

| Yêu cầu | JSONPath |
| --- | --- |
| Danh sách kho | $.warehouses |
| ID kho đầu tiên | $.warehouses[0].warehouseId |
| Danh sách bin trong kho đầu | $.warehouses[0].bins |
| Số lượng ở bin đầu | $.warehouses[0].bins[0].available |
| Số lượng ở các bin của các kho | $.warehouses[*].bins[*].available |
| Ghi chú | $.note |

### Nhiệm vụ D — thay đổi quy tắc

Provider muốn không trả note khi null, và đôi khi trả warehouses=[]. Hãy quyết định:

1. Consumer có phân biệt note null với missing hay không?
2. Consumer có thể xử lý warehouses rỗng hay không?
3. Contract nên có case empty/present riêng không?
4. Matcher nào cần sửa, còn validator/business test nào phải bổ sung?

**Đáp án định hướng:** Nếu consumer cần một mảng không rỗng, chuyển sang [] là breaking change; phải có migration. Nếu note không được dùng và decoder bỏ qua sự khác nhau, thay đổi có thể tương thích, nhưng vẫn cần kiểm tra. Nên có empty case khi UI hoặc nghiệp vụ có nhánh tương ứng. Type matcher không tự chứng minh available >= 0.

### Nhiệm vụ E — code review

Đoạn nào đúng với yêu cầu warehouses là array?

~~~groovy
// A
body(warehouses: [warehouseId: "WH-01"])

// B
body(warehouses: [[warehouseId: "WH-01"]])
~~~

**Đáp án:** B. A tạo map/object; B tạo list gồm một map/object.

### Câu hỏi tự kiểm tra

1. Vì sao items: [sku: "..."] khác items: [[sku: "..."]]?
2. Wildcard $.items[*].sku có tự chứng minh items không rỗng không?
3. JSON null và field vắng mặt có giống nhau không?
4. Vì sao optional request matcher không nên dùng mặc định cho response?
5. Matcher byType cho quantity có bảo đảm quantity dương không?
6. Có nên test cả consumer decoder khi provider verification PASS không?
7. Khi nào việc đổi thứ tự array trở thành breaking change?

**Đáp án:** (1) Một bên là object, bên kia là array. (2) Không tự đảm bảo cardinality. (3) Không. (4) Hai chiều dữ liệu và semantics matchers khác nhau. (5) Không. (6) Có, nhất là nullable/strict DTO. (7) Khi consumer phụ thuộc vị trí hoặc thứ tự phần tử.

## 37. Checklist thiết kế contract cho arrays, nested fields và optional data

- [ ] Xác định rõ root object hay root array.
- [ ] Dùng Groovy list cho JSON array, map cho JSON object.
- [ ] Kiểm tra từng cấp nesting đúng kiểu JSON.
- [ ] Chỉ đưa vào contract những field consumer thực sự cần.
- [ ] Ví dụ SKU, ID và timestamp ổn định giữa các lần sinh artifact.
- [ ] Phân biệt equality, type, regex và validation miền giá trị.
- [ ] JSONPath trỏ đúng field lồng sâu hoặc đúng các phần tử cần kiểm tra.
- [ ] Không nhầm index 0 với yêu cầu kiểm tra mọi phần tử.
- [ ] Khi cần ràng buộc số lượng, có rule occurrence/size rõ ràng.
- [ ] Mảng rỗng là một kịch bản được cân nhắc riêng.
- [ ] Có quyết định rõ với null, missing, empty string, empty array và empty object.
- [ ] Không áp optional request semantics sang response mà không kiểm chứng.
- [ ] Nếu một nested field optional, consumer được test cả trường hợp có và không có.
- [ ] Jackson/ObjectMapper production xử lý đúng những representation đã cam kết.
- [ ] Bean Validation cho list và nested items được kích hoạt khi cần.
- [ ] Provider fixture tạo được state và số phần tử xác định.
- [ ] Test không phụ thuộc thứ tự từ database nếu contract không cam kết ordering.
- [ ] Consumer dùng client/decoder thật với stub/response.
- [ ] Provider verification chạy trên implementation thật, không dùng mock body thay provider.
- [ ] Generated SCC tests/stubs được kiểm tra theo phiên bản toolchain của dự án.
- [ ] Nếu dùng Pact, consumer/provider identities và verification results gắn đúng versions.
- [ ] CI có những case empty/missing/null/present mà consumer cần.
- [ ] Breaking changes trong nested field được xử lý qua migration/version policy.

## 38. Tổng kết

**Mảng, object lồng nhau và dữ liệu tùy chọn là một phần của HTTP contract, không chỉ là chi tiết serialize JSON.** Trong Spring Cloud Contract Groovy DSL, cấu trúc list/map cho phép mô tả shape, còn bodyMatchers và JSONPath giúp chọn ràng buộc áp dụng lên phần tử/field cụ thể. Nhưng cấu trúc ví dụ, matcher, số phần tử và semantics của optional phải được thiết kế cùng nhau.

Một lộ trình kiểm thử:

~~~text
Nhu cầu thật của consumer
     |
     v
JSON shape và trường bắt buộc
     |
     v
SCC body: map, list, nested structures
     |
     v
JSONPath + matchers + cardinality policy
     |
     v
Explicit cases: empty / missing / null / present
     |
     v
Consumer decoder test + provider verification
     |
     v
CI/CD, versioned stubs hoặc Pact verification
~~~

Ba nguyên tắc then chốt:

1. **Đúng cấu trúc trước, matcher sau.** Một cặp ngoặc đặt sai có thể đổi array thành object, và matcher không thể sửa hộ schema sai.
2. **Optional không có nghĩa "bỏ qua kiểm tra".** Phải nêu rõ trạng thái nào hợp lệ và consumer xử lý missing/null/empty khác nhau ra sao.
3. **Không dùng example thay business rule.** Dữ liệu ví dụ ổn định giúp sinh stub và review; matcher, validation và behavioral tests mới bảo vệ kiểu, số phần tử, miền giá trị và ngữ nghĩa thật.

Khi kết hợp DSL biểu đạt đúng nested JSON, fixture cô lập và các kịch bản optional có chủ đích, nhóm Java/Spring có thể phát hiện sớm lỗi tích hợp, sinh stub đáng tin cậy và tiến hóa API mà không vô tình phá consumer đang được hỗ trợ.
