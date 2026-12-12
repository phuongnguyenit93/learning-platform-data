# Mảng, số phần tử và yêu cầu về thứ tự

Trong kiểm thử hợp đồng HTTP, một response JSON có thể chứa mảng đơn hàng, danh sách sản phẩm hoặc các bước xử lý. Việc provider trả “đúng kiểu mảng” chưa chắc đã bảo đảm consumer hoạt động: consumer có thể cần **ít nhất một phần tử**, **không quá một giới hạn**, **mỗi phần tử đúng cấu trúc**, hoặc **các phần tử theo một thứ tự có ý nghĩa nghiệp vụ**.

Ngược lại, nếu consumer chỉ cần duyệt danh sách sản phẩm bất kỳ, việc cố định toàn bộ mảng mẫu theo đúng hai sản phẩm và đúng vị trí sẽ làm hợp đồng quá chặt. Provider có thể bổ sung một sản phẩm hợp lệ nhưng provider verification lại thất bại. Bài học thuộc chương **Hợp đồng HTTP**, trong phạm vi tự động hóa contract testing bằng **Pact, Pact Broker và Spring Cloud Contract** cho ứng dụng Java/Spring; mục tiêu là lựa chọn các quy tắc về mảng phù hợp với nhu cầu thật của consumer.

## 1. Ví dụ xuyên suốt: một response có mảng

Giả sử ứng dụng `checkout-web` gọi `order-service` qua HTTP để lấy các dòng sản phẩm của đơn hàng đã được chuẩn bị trong môi trường kiểm thử:

```http
GET /orders/ORD-42/items HTTP/1.1
Accept: application/json
```

Response ví dụ:

```json
{
  "orderId": "ORD-42",
  "items": [
    {
      "lineNo": 1,
      "sku": "SKU-A",
      "quantity": 2
    },
    {
      "lineNo": 2,
      "sku": "SKU-B",
      "quantity": 1
    }
  ]
}
```

Từ payload này, có thể rút ra nhiều **giả thuyết** khác nhau về hợp đồng:

1. `items` là một **mảng JSON**, không phải object hoặc `null`.
2. Mỗi phần tử phải có `lineNo` dạng số nguyên, `sku` dạng chuỗi và `quantity` dạng số nguyên.
3. Mảng có đúng hai phần tử, hoặc ít nhất một phần tử, hoặc có thể rỗng — điều này phụ thuộc hành vi API và nhu cầu consumer.
4. Phần tử có `lineNo = 1` phải đứng trước `lineNo = 2`, hoặc thứ tự hoàn toàn không quan trọng — cũng phụ thuộc thỏa thuận.
5. `sku` có thể là bất kỳ mã hợp lệ, trong khi các mã `SKU-A`, `SKU-B` chỉ là **giá trị ví dụ** dùng để tạo stub.

**Không thể suy ra mọi quy tắc từ một JSON mẫu.** Để thiết kế hợp đồng, cần chuyển các giả thuyết thành kỳ vọng rõ ràng và xác định cái nào thực sự ảnh hưởng đến consumer.

## 2. Bốn câu hỏi độc lập khi thiết kế hợp đồng mảng

Nên tách việc mô tả mảng thành bốn trục kiểm tra:

| Trục | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| **Kiểu và sự hiện diện** | Trường có bắt buộc tồn tại và phải là array không? | `items` phải là `[]` hoặc một array có phần tử; không phải `null` |
| **Cấu trúc phần tử** | Từng item cần các trường và kiểu dữ liệu nào? | `sku` là chuỗi; `quantity` là số nguyên |
| **Số phần tử (cardinality)** | Chấp nhận đúng N, tối thiểu N, tối đa N hay mọi kích thước? | `minItems = 1`; `maxItems = 50` |
| **Thứ tự (ordering)** | Vị trí có là một phần của cam kết nghiệp vụ không? | Sắp xếp `lineNo` tăng dần; hoặc kết quả không cam kết thứ tự |

Bốn trục có thể được kết hợp. Một hợp đồng “danh sách sản phẩm có ít nhất một phần tử, mỗi phần tử có `sku` và `quantity` đúng kiểu, không cần thứ tự ổn định” khác hẳn “danh sách gồm chính xác hai bước phải xuất hiện theo thứ tự bắt buộc”.

Hãy giữ ranh giới giữa **hợp đồng tương thích** và **kiểm thử nghiệp vụ chi tiết**: matcher có thể kiểm tra rằng `quantity` là số nguyên, nhưng nếu nghiệp vụ yêu cầu mọi số lượng phải lớn hơn 0 thì cần thêm ràng buộc tương ứng; chỉ kiểm tra cấu trúc không bảo đảm phép tính tổng tiền đúng.

## 3. Hiểu đúng ý nghĩa của số phần tử

Trong JSON, một array có độ dài `n` với `n >= 0`. Các yêu cầu thường gặp bao gồm:

### 3.1. Đúng N phần tử

Phù hợp khi giao diện nghiệp vụ quy định kích thước cố định, ví dụ một cặp tọa độ dạng `[latitude, longitude]` phải có **đúng hai giá trị**, hoặc API thật sự cam kết trả chính xác ba mức giá tương ứng với ba khung đã định nghĩa.

```json
{
  "coordinates": [10.75, 106.67]
}
```

Ở đây, `coordinates` có đúng hai phần tử và **vị trí** cũng mang nghĩa: vĩ độ ở index 0, kinh độ ở index 1. Chỉ sử dụng matcher “mảng các số” sẽ không bảo vệ đủ hợp đồng.

Không nên áp dụng yêu cầu `size == 2` cho danh sách đơn hàng chỉ vì fixture đang có hai đơn.

### 3.2. Ít nhất N phần tử

Phù hợp khi consumer cần tối thiểu một giá trị để thực hiện chức năng. Ví dụ: bước xác nhận thanh toán yêu cầu giỏ hàng có ít nhất một sản phẩm.

Quy tắc `minItems = 1` cho phép các mảng có một, hai hoặc nhiều phần tử. Nó **không** tự kiểm tra các trường trong phần tử, cũng không bảo đảm thứ tự hoặc ngăn giá trị trùng lặp.

Nếu một endpoint tìm kiếm có thể không tìm thấy kết quả, đừng dùng `minItems = 1` chỉ vì response mẫu chứa một kết quả. Một phản hồi `items: []` có thể là hợp lệ và cần được consumer xử lý đúng.

### 3.3. Không quá N phần tử

Quy tắc `maxItems = 50` thường xuất hiện với endpoint có giới hạn số kết quả mỗi trang. Nó có thể là một phần của cam kết API khi consumer dựa vào giới hạn đó để kiểm soát số thành phần hiển thị, bộ nhớ hoặc cách phân trang.

Cần phân biệt **giới hạn của trang hiện tại** và **tổng số bản ghi của toàn bộ tập dữ liệu**. Một response phân trang có `pageSize = 20` có thể chứa 0–20 phần tử; số `totalElements` có thể lớn hơn 20.

### 3.4. Khoảng hoặc kích thước bất kỳ

Có thể cần cả `minItems = 1` và `maxItems = 50`, hoặc cho phép mảng rỗng với độ dài bất kỳ trong mức tài nguyên ứng dụng chịu được. Quy tắc kích thước phải phản ánh hành vi được cam kết, không phải kích thước snapshot của một lần chạy.

| Response của `items` | `size = 2` | `minItems = 1` | `0 <= size <= 3` |
|---|---:|---:|---:|
| `[]` | Trượt | Trượt | Đạt |
| Một phần tử | Trượt | Đạt | Đạt |
| Hai phần tử | Đạt | Đạt | Đạt |
| Ba phần tử | Trượt | Đạt | Đạt |
| Bốn phần tử | Trượt | Đạt | Trượt |
| `null` | Trượt | Trượt | Trượt |

Bảng chỉ xét **số phần tử và kiểu mảng**. Một phần tử có trường sai kiểu vẫn có thể làm hợp đồng thất bại nếu có thêm matcher cấu trúc.

## 4. Thứ tự JSON có nghĩa ở đâu?

JSON object và JSON array có đặc điểm khác nhau:

- Với **object**, thứ tự xuất hiện của các key trong văn bản JSON thường không mang ý nghĩa dữ liệu. Hai object `{"a": 1, "b": 2}` và `{"b": 2, "a": 1}` biểu diễn cùng các cặp thuộc tính, dù cách so sánh chuỗi nguyên văn có thể coi là khác.
- Với **array**, vị trí của các phần tử là một phần của dữ liệu JSON. `["A", "B"]` và `["B", "A"]` là hai mảng khác nhau. Tuy nhiên, **consumer có cần đúng thứ tự đó hay không** là câu hỏi riêng về hợp đồng.

### 4.1. Khi thứ tự là cam kết nghiệp vụ

Thứ tự thường quan trọng với:

- Các bước của một quy trình: `[CREATED, APPROVED, PAID]` không tương đương `[PAID, CREATED, APPROVED]`.
- Điểm tọa độ: `[latitude, longitude]` không được hoán đổi thành `[longitude, latitude]`.
- Danh sách xếp hạng: phần tử đầu tiên là kết quả điểm cao nhất.
- Các dòng hóa đơn theo số dòng `lineNo`, khi API cam kết thứ tự tăng dần.
- Phân trang dựa trên thứ tự ổn định; danh sách được sắp theo `createdAt DESC, id ASC`.

Nếu UI hoặc thuật toán của consumer phụ thuộc vị trí, cần có bằng chứng kiểm thử cho cam kết đó.

### 4.2. Khi thứ tự không quan trọng

Thứ tự có thể không phải cam kết với các tập nhãn `tags`, danh sách quyền `roles` hoặc danh sách kết quả mà consumer chủ động sắp xếp trước khi hiển thị.

Ví dụ:

```json
{ "roles": ["READER", "EDITOR"] }
```

và:

```json
{ "roles": ["EDITOR", "READER"] }
```

có thể tương đương về **tập quyền** nếu consumer chỉ kiểm tra membership. Khi đó, một kỳ vọng cứng về vị trí sẽ khiến provider verification dễ thất bại không cần thiết.

Nhưng “không cần thứ tự” không có nghĩa là “không cần kiểm tra nội dung”. Consumer có thể vẫn cần phần tử đúng loại, một tập giá trị bắt buộc, số lượng tối đa hoặc không cho phép lặp. Những điều kiện đó cần được biểu đạt riêng bằng matcher thích hợp và/hoặc kiểm thử bổ sung.

## 5. Ví dụ cụ thể khác với quy tắc chấp nhận mảng

Giả sử stub dùng ví dụ:

```json
{
  "items": [
    { "sku": "SKU-A", "quantity": 2 },
    { "sku": "SKU-B", "quantity": 1 }
  ]
}
```

Có ba cách thiết kế với phạm vi chấp nhận rất khác nhau:

| Cách định nghĩa | Điều hợp đồng có thể yêu cầu | Rủi ro khi dùng sai |
|---|---|---|
| So khớp toàn bộ mảng theo giá trị cụ thể | Hai phần tử, đúng thứ tự, đúng các giá trị ví dụ | Phá vỡ khi provider thêm sản phẩm hợp lệ |
| Matcher danh sách gồm phần tử cùng cấu trúc | Mọi phần tử đáp ứng mẫu cấu trúc; độ dài theo matcher | Không tự kiểm tra thứ tự hoặc membership cụ thể |
| Matcher mảng kết hợp kích thước và quy tắc vị trí | Số lượng, cấu trúc, và vị trí theo yêu cầu | Có thể quá chặt nếu consumer không phụ thuộc thứ tự |

**Một ví dụ gồm hai phần tử không đồng nghĩa với yêu cầu “luôn có hai phần tử”.** Cũng vậy, ví dụ `SKU-A` đứng trước `SKU-B` không tự làm rõ liệu thứ tự này có phải là hợp đồng hay chỉ là dữ liệu mẫu.

Một thiết kế tốt bắt đầu từ câu hỏi: *Nếu provider đổi thứ tự hoặc thêm/bớt phần tử mà vẫn giữ cấu trúc đúng, mã consumer có còn chạy chính xác không?* Nếu có, hợp đồng nên tránh ràng buộc thừa. Nếu không, hãy đưa ra điều kiện đủ cụ thể để phát hiện thay đổi.

## 6. Khai báo mảng với Pact JVM trong Java

Pact cho phép consumer mô tả tương tác HTTP và tạo **Pact file** để provider xác minh. Với JSON body, Pact JVM có các DSL helper để tạo ví dụ và matcher cho phần tử mảng, bao gồm dạng lặp lại (`eachLike`) và các biến thể yêu cầu số phần tử tối thiểu (`minArrayLike`, tùy API/phiên bản được sử dụng).

Đoạn mã dưới minh họa một Pact DSL cho danh sách có **ít nhất một item** và mỗi item có các trường cùng kiểu. Đây là phần định nghĩa interaction; consumer test thực tế còn cần JUnit, mock server và lời gọi mã client.

```java
@Pact(consumer = "checkout-web", provider = "order-service")
RequestResponsePact getOrderItems(PactDslWithProvider builder) {
    PactDslJsonBody response = new PactDslJsonBody()
        .stringValue("orderId", "ORD-42")
        .minArrayLike("items", 1)
            .integerType("lineNo", 1)
            .stringType("sku", "SKU-A")
            .integerType("quantity", 2)
        .closeObject()
        .closeArray();

    return builder
        .given("order ORD-42 contains at least one item")
        .uponReceiving("request order items")
        .path("/orders/ORD-42/items")
        .method("GET")
        .willRespondWith()
        .status(200)
        .body(response)
        .toPact();
}
```

Ý nghĩa chính:

1. `"ORD-42"` là giá trị cụ thể của `orderId` cho tương tác fixture này.
2. `minArrayLike("items", 1)` yêu cầu danh sách có **ít nhất một phần tử** theo quy tắc của DSL.
3. `integerType` và `stringType` mô tả **kiểu dữ liệu** của trường trong item. Giá trị `1`, `SKU-A`, `2` giúp mock provider tạo response có thật.
4. Matcher kiểu cho `lineNo`, `sku` và `quantity` **không bảo đảm** `lineNo` tăng dần, `sku` duy nhất hoặc `quantity` lớn hơn 0.

Với nhu cầu chấp nhận danh sách rỗng, không được giữ `minArrayLike(..., 1)` chỉ vì test mẫu tiện dùng một phần tử. Cần dùng matcher phù hợp cho array cho phép 0 phần tử hoặc một tương tác khác tùy phiên bản Pact, và kiểm thử nhánh `[]` ở consumer.

### Pact kiểm tra mảng có đúng thứ tự không?

Không có một câu trả lời “luôn có” cho mọi matcher. Khi so khớp một **mảng cụ thể theo giá trị** và không có quy tắc làm lỏng tương ứng, vị trí và số phần tử thường là một phần của kỳ vọng. Nhưng các matcher như `eachLike` hoặc `minArrayLike` được thiết kế để kiểm tra các phần tử lặp cùng cấu trúc, nên **không tự chứng minh một quy tắc sắp xếp nghiệp vụ**.

Ví dụ, cả hai response sau đều có thể đáp ứng matcher “ít nhất một item, mỗi item có `lineNo` dạng số nguyên và `sku` dạng chuỗi”:

```json
{
  "items": [
    { "lineNo": 1, "sku": "SKU-A", "quantity": 2 },
    { "lineNo": 2, "sku": "SKU-B", "quantity": 1 }
  ]
}
```

```json
{
  "items": [
    { "lineNo": 2, "sku": "SKU-B", "quantity": 1 },
    { "lineNo": 1, "sku": "SKU-A", "quantity": 2 }
  ]
}
```

Nếu consumer cần sắp xếp theo `lineNo`, một matcher chỉ kiểm tra cấu trúc sẽ không đủ. Có thể mô tả những vị trí chính xác trên một fixture cố định trong hợp đồng hoặc bổ sung kiểm thử phía provider về quy tắc sắp xếp cho mọi trường hợp. Tránh tự khẳng định Pact đã kiểm tra `lineNo` tăng dần chỉ vì body mẫu đang tăng dần.

### Cách dùng `eachLike` và `minArrayLike`

Về ý định kiểm thử:

- `eachLike`: diễn tả rằng các phần tử của mảng có cấu trúc lặp lại theo mẫu và quy định số phần tử tối thiểu mặc định theo helper/phiên bản.
- `minArrayLike`: diễn đạt rõ giới hạn tối thiểu; rất hữu ích khi consumer không xử lý được `[]`.
- Các helper cho mảng với giới hạn trên hoặc số lượng cụ thể có thể được dùng khi thư viện và phiên bản hỗ trợ; cần chọn đúng API thay vì đoán từ tên helper.

Đọc matcher được sinh trong Pact file, vì **giá trị ví dụ**, **số phần tử mẫu** và **quy tắc cardinality** có thể khác nhau. Consumer test thường chạy với response ví dụ từ mock server; provider verification mới so response thật với matching rules.

## 7. Spring Cloud Contract: mẫu response và kiểm tra độ dài

Spring Cloud Contract (SCC) cho phép mô tả contract bằng Groovy DSL hoặc YAML, rồi **sinh test provider** và **stub** để consumer kiểm thử. Với một response mảng, có thể bắt đầu từ mẫu đơn giản:

```groovy
Contract.make {
    request {
        method GET()
        urlPath('/orders/ORD-42/items')
    }
    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body(
            orderId: 'ORD-42',
            items: [
                [lineNo: 1, sku: 'SKU-A', quantity: 2],
                [lineNo: 2, sku: 'SKU-B', quantity: 1]
            ]
        )
    }
}
```

Đoạn trên đưa ra một response **cụ thể**; nếu không thêm matcher phù hợp, các giá trị và vị trí có thể bị kiểm tra quá chặt. Khi `items` là danh sách biến động, việc khai báo quy tắc theo **kiểu phần tử** và **số lượng** thường phù hợp hơn.

Trong SCC Groovy DSL, một dạng matcher về số lượng có thể được biểu diễn theo mẫu sau (cần ghép với các matcher cho phần tử và kiểm tra cú pháp theo phiên bản SCC của dự án):

```groovy
bodyMatchers {
    jsonPath('$.items', byType {
        minOccurrence(1)
    })
}
```

Ở đây, `minOccurrence(1)` diễn đạt ngưỡng số phần tử của giá trị tại JSONPath trong ngữ cảnh matcher phù hợp. Nó **không tự kiểm tra thứ tự** hay toàn bộ kiểu/trường của mọi phần tử. Mẫu body cùng matcher phải được thiết kế nhất quán cho hướng kiểm tra response: test provider được sinh cần chấp nhận đúng response mà consumer có thể xử lý, còn stub vẫn phải có payload ví dụ cụ thể.

Nếu API được phép trả `[]`, ví dụ với trang tìm kiếm không có kết quả, phải thiết kế hợp đồng/test phản ánh trường hợp đó; không áp một minimum 1 chỉ vì response mẫu có dữ liệu.

## 8. Kiểm tra thứ tự theo hợp đồng mà không làm test mong manh

Giả sử API tuyên bố:

> `GET /orders/ORD-42/items?sort=lineNo,asc` trả các dòng hàng theo `lineNo` tăng dần.

Nếu UI hiển thị và đánh số dòng theo thứ tự do provider trả, đây là phụ thuộc cần bảo vệ. Tuy nhiên, cách kiểm tra có thể tùy thuộc dữ liệu:

### Cách A: cố định vị trí trên một fixture nhỏ

Khi provider state tạo đúng ba dòng với `lineNo` = 3, 1, 2, kỳ vọng response là:

```json
{
  "items": [
    { "lineNo": 1 },
    { "lineNo": 2 },
    { "lineNo": 3 }
  ]
}
```

Trong tương tác này, các vị trí ở index 0, 1, 2 và số phần tử có thể được kiểm tra chặt, miễn fixture bảo đảm dữ liệu xác định. Cách này thuận tiện để chứng minh một kịch bản cụ thể, nhưng không thay thế kiểm thử về thuật toán sắp xếp với nhiều dữ liệu khác nhau.

### Cách B: kiểm thử ngữ nghĩa sắp xếp ở provider

Provider có thể bổ sung component test chạy trên ứng dụng Spring thật:

```java
@Test
void sortsOrderItemsByLineNumberAscending() {
    // Test fixture tạo các dòng hàng với lineNo: 3, 1, 2.
    List<OrderItemDto> items = orderApiClient.getItems(
        "ORD-42", "lineNo,asc"
    );

    assertThat(items)
        .extracting(OrderItemDto::lineNo)
        .containsExactly(1, 2, 3);
}
```

`orderApiClient` và `OrderItemDto` trong đoạn trên là lớp minh họa của ứng dụng. Provider chịu trách nhiệm chuẩn bị fixture và kiểm tra sắp xếp. Nếu contract dùng matcher mảng linh hoạt, **component test này bảo vệ ngữ nghĩa thứ tự mà matcher chỉ kiểm tra hình dạng không nắm bắt được**.

Không nên ghi rằng provider verification đã bao phủ đầy đủ sorting nếu hợp đồng chỉ dùng `eachLike`; CI nên chạy cả kiểm thử giao diện và kiểm thử sắp xếp khi đây là cam kết quan trọng.

### Cách C: consumer chủ động sắp xếp

Nếu hợp đồng **không cam kết thứ tự**, consumer có thể sắp xếp theo `lineNo` trước khi hiển thị. Khi đó, contract test chỉ nên xác minh cấu trúc cần thiết; unit/component test consumer kiểm tra thuật toán sort. Cách này giảm ràng buộc với provider nhưng consumer phải tự chịu trách nhiệm cho phép dữ liệu biến thiên.

**Không tự động sort response trong assertion** khi chính mục tiêu là kiểm tra thứ tự provider cam kết: làm vậy có thể che giấu lỗi sorting thực sự.

## 9. Phân biệt thứ tự với tính duy nhất và tập hợp

Hai mảng có thể chứa cùng các mã nhưng khác thứ tự:

```json
["SKU-A", "SKU-B"]
```

```json
["SKU-B", "SKU-A"]
```

Nếu consumer chỉ cần biết cả hai SKU xuất hiện, thứ tự không quan trọng. Nhưng điều này đặt ra hai câu hỏi khác:

- **Cho phép phần tử lặp không?** `["SKU-A", "SKU-A"]` có hai phần tử nhưng chỉ một mã phân biệt.
- **Cần đủ những phần tử nào?** Mảng có đúng hai chuỗi chưa bảo đảm chứa cả `SKU-A` và `SKU-B`.

Có thể phân biệt:

| Loại kiểm tra | Kỳ vọng | Mảng `["A", "A"]` |
|---|---|---|
| Cardinality | Có đúng 2 phần tử | Đạt |
| Type | Mọi phần tử là chuỗi | Đạt |
| Uniqueness | Không có phần tử trùng | Trượt |
| Membership | Chứa cả `A` và `B` | Trượt |
| Exact order | Chính xác `["A", "B"]` | Trượt |

Một matcher lặp phần tử cùng kiểu không tự kiểm tra uniqueness hay membership theo tập yêu cầu. Nếu consumer cần những điều kiện này, phải biểu đạt bằng matcher hỗ trợ hoặc kiểm thử thích hợp. Không nên tráo khái niệm “mảng không quan trọng thứ tự” thành “mọi mảng cùng kích thước là tương đương”.

Với các tập mà thứ tự không quan trọng, consumer unit test có thể chuyển sang `Set` để so sánh membership, **chỉ khi** nghiệp vụ cho phép bỏ qua số lần xuất hiện. Việc đổi danh sách thành `Set` làm mất thông tin về duplicate, nên không áp dụng khi số lần xuất hiện có ý nghĩa.

## 10. Mảng rỗng, trường thiếu và `null`

Xét bốn response:

```json
{ "items": [] }
```

```json
{ "items": null }
```

```json
{}
```

```json
{ "items": {} }
```

Chúng không tương đương:

- `[]`: trường có mặt và là mảng rỗng. Java DTO có thể ánh xạ thành `List.of()` hoặc một list rỗng tùy kiểu và cấu hình.
- `null`: trường có mặt nhưng không mang giá trị array; mã truy cập list không kiểm tra `null` có thể lỗi.
- Thiếu `items`: tùy deserializer, trường có thể giữ giá trị mặc định, trở thành `null` hoặc bị từ chối.
- `{}`: là JSON object, sai kiểu nếu giao diện yêu cầu array.

Nếu API cho phép danh sách rỗng, hợp đồng nên ghi nhận `[]` là giá trị hợp lệ. Consumer cần kiểm thử đường hiển thị “chưa có dữ liệu” hoặc xử lý tương đương.

Nếu API cam kết **luôn có ít nhất một phần tử**, provider verification nên loại `[]`. Không dựa vào việc body mẫu tình cờ chứa một phần tử để chứng minh quy tắc đó.

Lưu ý rằng một matcher kiểu chung cho collection có thể chấp nhận mảng rỗng tùy cách cấu hình. Để bảo vệ ràng buộc “bắt buộc có phần tử”, cần matcher/cardinality rõ ràng.

## 11. Phân trang: số phần tử của trang không phải tổng số kết quả

Một endpoint thực tế thường trả:

```http
GET /orders?status=PAID&page=1&size=2&sort=createdAt,desc
```

Response:

```json
{
  "items": [
    { "id": "ORD-20", "createdAt": "2026-12-12T10:00:00Z" },
    { "id": "ORD-19", "createdAt": "2026-12-11T10:00:00Z" }
  ],
  "page": 1,
  "size": 2,
  "totalElements": 9
}
```

Trong ví dụ này:

- `items.length = 2` là số bản ghi trên **trang hiện tại**.
- `size = 2` là kích thước trang yêu cầu hoặc giá trị mà API trả để mô tả giới hạn; điều này phụ thuộc hợp đồng cụ thể.
- `totalElements = 9` là tổng số bản ghi phù hợp bộ lọc, **không phải** số phần tử của `items`.
- Một trang cuối hoặc một trang ngoài phạm vi có thể chứa ít hơn hai phần tử hoặc rỗng, nếu API cho phép.
- `createdAt DESC` là cam kết về thứ tự nếu đã được đặc tả; cần xác định quy tắc phụ khi hai bản ghi có cùng `createdAt`.

### Những quy tắc nên phân biệt

| Yêu cầu | Ví dụ cách hiểu |
|---|---|
| Giới hạn trang | `0 <= items.length <= size` |
| Số bản ghi tổng | `totalElements` không âm; có thể lớn hơn `items.length` |
| Tính ổn định thứ tự | Dùng `createdAt DESC` và có thể thêm `id ASC` làm tie-breaker |
| Trang rỗng | Không tự coi `items: []` là lỗi |
| Không trùng giữa các trang | Cần cơ chế phân trang và kiểm thử tích hợp thích hợp, không suy ra từ matcher kiểu array |

Một nguồn gây flakiness là dữ liệu được thêm, xóa hoặc cập nhật trong lúc lấy nhiều trang. **Offset pagination** trên dữ liệu biến động có thể làm bản ghi dịch trang; việc có tie-breaker ổn định giải quyết bất định giữa những phần tử đồng hạng, nhưng không tự ngăn dữ liệu thay đổi giữa hai request. Với những yêu cầu mạnh hơn, có thể cần cursor pagination, snapshot hoặc chính sách nhất quán tương ứng.

Đối với contract test, nên dùng dữ liệu fixture xác định. Kiểm tra các ràng buộc tổng thể giữa nhiều trang bằng integration/component test riêng nếu một tương tác đơn lẻ không thể chứng minh chúng.

## 12. Thứ tự, field nội bộ và dữ liệu thời gian

Không phải mọi yêu cầu sorting đều đơn giản:

### 12.1. Sắp theo ngày tạo

Nếu provider cam kết `createdAt DESC`, hai giá trị thời gian có thể giống hệt nhau. Không có tie-breaker, thứ tự giữa hai phần tử đồng thời điểm có thể thay đổi giữa các lần chạy. Khi consumer thực sự cần thứ tự xác định, cả hai bên nên thống nhất điều kiện phụ, ví dụ `createdAt DESC, id ASC`.

### 12.2. Sắp theo một giá trị số

Nếu `lineNo` là số nguyên, kiểm thử cần bảo đảm client và provider cùng hiểu kiểu dữ liệu. Sắp chuỗi `"10"` và `"2"` theo thứ tự chữ cái có thể cho kết quả khác sắp số `2`, `10`.

### 12.3. Thứ tự quan hệ cha–con

Với mảng `steps` chứa các bước phụ thuộc nhau, việc kiểm tra chỉ số tăng dần có thể chưa đủ nếu logic yêu cầu “bước APPROVED chỉ được theo sau bởi PAID”. Khi đó thứ tự có ý nghĩa nghiệp vụ mạnh hơn matcher cấu trúc; cần chọn tập kiểm thử có thể phát hiện trường hợp đảo bước hoặc bỏ bước.

### 12.4. Thứ tự do database trả

Một truy vấn SQL không có `ORDER BY` không cam kết một thứ tự kết quả ổn định. Nếu API không công bố thứ tự, consumer không nên dựa vào trật tự từng quan sát được trong môi trường kiểm thử. Nếu API công bố thứ tự, provider cần thể hiện điều đó rõ trong truy vấn hoặc logic sắp xếp.

## 13. Cô lập dữ liệu và provider state cho kiểm thử mảng

Mảng đặc biệt dễ tạo lỗi kiểm thử không ổn định khi độ dài phụ thuộc dữ liệu chung. Ví dụ, một test đòi đúng hai dòng hàng nhưng một test khác thêm dòng thứ ba vào cùng đơn `ORD-42`.

Với Pact, consumer có thể khai báo state:

```text
given: "order ORD-42 has three items in unsorted insertion order"
request: GET /orders/ORD-42/items?sort=lineNo,asc
expected: items sorted by lineNo
```

Provider chịu trách nhiệm hiện thực state handler chuẩn bị fixture. Với Spring Boot, có thể dùng test repository hoặc fixture, đồng thời:

1. Xóa và tạo dữ liệu liên quan trước từng tương tác, hoặc dùng kho dữ liệu cô lập.
2. Tạo các phần tử với `lineNo` có chủ đích như `3, 1, 2` để lỗi sorting có thể lộ ra.
3. Không dựa vào thứ tự được tạo trong database làm “thứ tự đúng”; nên kiểm tra đầu ra HTTP.
4. Bảo đảm cleanup/rollback phù hợp với luồng request được xử lý ở thread hoặc tiến trình khác.
5. Khi test chạy song song, dùng ID hoặc schema riêng để không tranh chấp fixture.

Nếu consumer chỉ quan tâm cấu trúc và không cần số lượng chính xác, không nhất thiết phải khóa fixture luôn có đúng ba phần tử. Nhưng khi kiểm tra cam kết sorting với kịch bản xác định, fixture có dữ liệu phân biệt sẽ giúp phát hiện lỗi đảo thứ tự.

## 14. Trách nhiệm consumer, provider và CI/CD

Trong mô hình Pact consumer-driven:

1. **Consumer** mô tả contract tương tác, bao gồm kỳ vọng array, matcher phần tử, cardinality và ordering nếu thực sự phụ thuộc. Consumer test chạy với mock provider, kiểm tra mã client xử lý response mẫu.
2. **Consumer** publish Pact với **consumer version xác định** lên Pact Broker.
3. **Provider** khởi động ứng dụng thật trong môi trường kiểm thử, chuẩn bị provider state và chạy provider verification với các hợp đồng liên quan.
4. **Provider** publish kết quả verification gắn với **provider version xác định**.
5. **CI/CD** đánh giá khả năng triển khai tổ hợp phiên bản, chẳng hạn bằng `can-i-deploy` khi Pact Broker đã có dữ liệu phiên bản, deployment và verification phù hợp.

Trong Spring Cloud Contract, hợp đồng có thể được quản lý gần provider; SCC có thể sinh provider test và stub cho consumer. Dù quản lý ở đâu, **stub trả danh sách mẫu thành công không đồng nghĩa provider thật trả đúng độ dài hoặc thứ tự**. Phải chạy các test provider tương ứng và những kiểm thử bổ sung cho quy tắc nghiệp vụ mà matcher không bao phủ.

Nếu thay `minItems = 0` thành `minItems = 1`, hoặc thay danh sách không cam kết thứ tự thành thứ tự cố định, **tập response được chấp nhận đã thay đổi** dù JSON ví dụ có thể giống hệt. Vì vậy, thay đổi matcher mảng cũng cần review, versioning và verification như các thay đổi path hoặc field quan trọng.

### Tình huống thay đổi phá vỡ

Giả sử consumer nhận danh sách `steps` theo thứ tự `[CREATED, APPROVED, PAID]` để vẽ tiến trình thanh toán. Provider đổi thành `[PAID, APPROVED, CREATED]` nhưng các phần tử vẫn đúng kiểu.

- Nếu hợp đồng chỉ dùng matcher “mảng chuỗi”, provider verification có thể **pass** dù consumer hiển thị sai.
- Nếu hợp đồng thể hiện vị trí hoặc thứ tự phù hợp, provider verification có thể phát hiện thay đổi.
- Nếu yêu cầu thứ tự phức tạp không được matcher hiện tại diễn tả, provider cần thêm test nghiệp vụ/component về sorting, đồng thời hai bên phải thống nhất cách đưa bằng chứng đó vào pipeline.

Không nên hiểu “contract test xanh” là bằng chứng tuyệt đối cho một quy tắc chưa được mã hóa thành kỳ vọng kiểm thử.

## 15. Các lỗi thường gặp và cách khắc phục

| Sai lầm | Hậu quả | Cách tiếp cận |
|---|---|---|
| So sánh nguyên JSON mảng ví dụ khi dữ liệu biến động | Thêm item hợp lệ vẫn làm fail | Dùng matcher cấu trúc và cardinality phù hợp |
| Dùng `minItems = 1` cho API tìm kiếm có thể rỗng | Đánh dấu sai một response hợp lệ | Cho phép `[]` và test nhánh không có kết quả |
| Dùng matcher kiểu phần tử và cho rằng đã kiểm tra sorting | Bỏ lọt kết quả đảo thứ tự | Thêm cam kết vị trí hoặc test sorting riêng |
| Không phân biệt `[]`, `null` và trường thiếu | Consumer có thể gặp NullPointerException | Nêu rõ kiểu và khả năng vắng mặt/null |
| Dùng `contains` theo tập khi duplicate có ý nghĩa | Bỏ lọt phần tử lặp hoặc mất số lượng | Kiểm tra multiplicity/uniqueness riêng |
| So khớp `size` của trang với `totalElements` | Fail với nhiều trang | Phân biệt page size, page content và tổng bản ghi |
| Dùng fixture có thứ tự đã đúng sẵn | Sorting bị hỏng vẫn có thể pass | Tạo dữ liệu đầu vào cố ý đảo thứ tự |
| Chỉ chạy test với mock/stub | Không biết provider thật đã thay đổi | Chạy provider verification đúng version |
| Chỉ so metadata JSON mà bỏ URL và query sort | Không xác minh chế độ sắp xếp đã yêu cầu | Ghi rõ request `sort` và kết quả được cam kết |
| Coi thứ tự từ DB không có `ORDER BY` là hợp đồng | Kết quả thay đổi giữa lần chạy | Thỏa thuận và triển khai sort rõ ràng |

## 16. Bài tập thiết kế hợp đồng

Một API cho phép:

```http
GET /products?category=book&page=0&size=3&sort=price,asc
```

Response mẫu:

```json
{
  "items": [
    { "id": "BK-1", "price": 80000 },
    { "id": "BK-3", "price": 95000 }
  ],
  "page": 0,
  "size": 3,
  "totalElements": 2
}
```

Yêu cầu đã thống nhất: kết quả có thể rỗng; mỗi sản phẩm có `id` là chuỗi và `price` là số nguyên không âm; mỗi trang có tối đa ba sản phẩm; danh sách phải sắp theo `price` tăng dần, nếu bằng giá thì theo `id` tăng dần. Consumer không yêu cầu luôn trả chính xác hai sản phẩm.

**Hãy tự xác định:**

1. Có nên dùng `minItems = 1` vì ví dụ có hai sản phẩm không?
2. Có nên yêu cầu `items.length = totalElements` không?
3. Chỉ kiểm tra kiểu mảng và kiểu `price` có đủ bảo vệ yêu cầu `sort=price,asc` không?
4. Provider state nào giúp test sort có khả năng phát hiện lỗi?
5. Nếu provider bổ sung một sách mới nhưng vẫn đúng giới hạn trang và thứ tự, có nhất thiết là breaking change không?

**Gợi ý giải đáp:**

1. **Không.** API cho phép trang rỗng, nên `items: []` phải là một trường hợp hợp lệ.
2. **Không.** `totalElements` là tổng bản ghi theo bộ lọc; số phần tử của trang chỉ bị giới hạn bởi `size`.
3. **Không.** Matcher kiểu không chứng minh giá được sắp tăng dần. Cần kỳ vọng vị trí phù hợp hoặc provider component test kiểm tra thứ tự và tie-breaker.
4. Tạo ít nhất ba sách có giá theo thứ tự chèn cố ý bị đảo, bao gồm hai sách bằng giá và ID khác nhau, để kiểm tra cả `price ASC` và `id ASC`.
5. **Không nhất thiết.** Thay đổi có thể tương thích nếu consumer chấp nhận số kết quả biến động và API vẫn duy trì các ràng buộc đã cam kết.

## 17. Checklist trước khi chốt hợp đồng mảng

- [ ] Xác định rõ trường phải là array, có được `null` hoặc vắng mặt không.
- [ ] Tách **cấu trúc mỗi phần tử** khỏi **số phần tử**; không suy hai điều từ một ví dụ.
- [ ] Chỉ dùng exact size khi nghiệp vụ thật sự yêu cầu; nếu danh sách biến động, cân nhắc min/max thích hợp.
- [ ] Có test cho `[]` nếu API cho phép rỗng; có test cho `null`/missing khi cần phân biệt.
- [ ] Nếu thứ tự quan trọng, ghi rõ key sort, chiều sắp và tie-breaker; bảo đảm có kiểm thử thực sự chứng minh quy tắc.
- [ ] Nếu thứ tự không quan trọng, tránh phụ thuộc vị trí tình cờ trong response mẫu.
- [ ] Không nhầm cardinality với uniqueness, membership hoặc tính đúng đắn nghiệp vụ.
- [ ] Với API phân trang, tách giới hạn trang, số phần tử trang, tổng bản ghi và cam kết ổn định thứ tự.
- [ ] Provider state độc lập, xác định, hỗ trợ chạy song song và dọn dẹp hợp lý.
- [ ] Consumer test với mock/stub và provider verification đều nằm trong CI/CD, gắn kết quả với đúng phiên bản hợp đồng và ứng dụng.

**Ghi nhớ:** Một hợp đồng mảng tốt phải làm rõ **phần tử nào hợp lệ, bao nhiêu phần tử được chấp nhận và thứ tự có phải cam kết hay không**. Một response JSON chỉ cung cấp ví dụ; matching rules và các kiểm thử bổ sung mới thể hiện đúng ranh giới tương thích mà consumer phụ thuộc. Trong Pact và Spring Cloud Contract, lựa chọn đúng quy tắc giúp giảm kiểm thử mong manh đồng thời phát hiện các thay đổi có thể phá vỡ tích hợp Java/Spring.
