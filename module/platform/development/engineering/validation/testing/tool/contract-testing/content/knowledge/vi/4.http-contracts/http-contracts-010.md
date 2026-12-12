# Phân trang, bộ lọc và thông tin sắp xếp

Một endpoint trả về danh sách thường có vẻ đơn giản: consumer gọi `GET /orders`, provider trả về các đơn hàng. Nhưng khi dữ liệu tăng lên, tích hợp bắt đầu phụ thuộc vào **cách chọn bản ghi, chia trang và xác định thứ tự**. Nếu provider âm thầm đổi cách đánh số trang từ 0 sang 1, bỏ qua bộ lọc hoặc trả dữ liệu không đúng thứ tự, response vẫn có thể là JSON hợp lệ và HTTP 200, trong khi consumer hiển thị sai kết quả, trùng dòng hoặc bỏ sót đơn hàng.

Trong contract testing cho Java/Spring, Pact và Spring Cloud Contract giúp chuyển các kỳ vọng đó thành tương tác kiểm thử được. Pact Broker lưu và đối chiếu bằng chứng xác minh giữa những phiên bản consumer-provider trước khi triển khai. Bài học thuộc chương **Hợp đồng HTTP**, tập trung vào việc mô tả và kiểm tra **phân trang (pagination), bộ lọc (filtering), thông tin sắp xếp (sorting)** trong cả request và response.

## 1. Bối cảnh: một endpoint danh sách có nhiều cam kết ngầm

Giả sử `order-dashboard` là consumer của `orders-api`. Dashboard cần hiển thị hai đơn hàng đã xác nhận mới nhất và cho phép chuyển đến trang tiếp theo:

```http
GET /orders?status=CONFIRMED&page=0&size=2&sort=createdAt,desc HTTP/1.1
Accept: application/json
```

Response minh họa:

```json
{
  "items": [
    {
      "id": "ord-103",
      "status": "CONFIRMED",
      "createdAt": "2026-11-12T10:30:00Z"
    },
    {
      "id": "ord-102",
      "status": "CONFIRMED",
      "createdAt": "2026-11-11T08:00:00Z"
    }
  ],
  "page": 0,
  "size": 2,
  "totalElements": 3,
  "totalPages": 2,
  "hasNext": true,
  "sort": "createdAt,desc"
}
```

Trong ví dụ, provider có ba đơn hàng thỏa bộ lọc; trang đầu (đếm từ 0) chứa hai đơn mới nhất; trang thứ hai còn một đơn. Đây là **hợp đồng thiết kế cho ví dụ**, không phải định dạng chuẩn bắt buộc của mọi ứng dụng Spring. Dự án có thể dùng tên `content` thay cho `items`, dùng metadata riêng hoặc biểu diễn liên kết trang tiếp theo bằng `links.next`. Contract phải ghi đúng thỏa thuận mà hai ứng dụng thực sự sử dụng.

Một consumer có thể phụ thuộc đồng thời vào nhiều chi tiết:

| Phần giao diện | Ví dụ | Ý nghĩa đối với consumer |
|---|---|---|
| Bộ lọc | `status=CONFIRMED` | Chỉ lấy đơn hàng thỏa trạng thái đã yêu cầu |
| Chỉ số trang | `page=0` | Trang đầu tiên có số 0 |
| Kích thước trang | `size=2` | Tối đa hai dòng trên một trang |
| Thứ tự | `sort=createdAt,desc` | Các đơn mới hơn đứng trước |
| Nội dung trang | `items` | Danh sách bản ghi theo đúng bộ lọc và thứ tự |
| Thông tin vị trí | `page`, `size` | Hiểu trang hiện tại và số lượng yêu cầu |
| Thông tin tiếp tục | `hasNext` hoặc `nextCursor` | Quyết định có cho phép tải tiếp |
| Tổng số | `totalElements`, `totalPages` | Hiển thị thông tin số trang, nếu API cam kết cung cấp |

Hợp đồng hiệu quả phải chỉ rõ **điều gì được kiểm tra ở request**, **điều gì được kiểm tra trong dữ liệu response** và **điều gì là ngữ nghĩa nghiệp vụ**. Chỉ assert HTTP 200 và kiểu array chưa đủ chứng minh provider đã lọc và sắp xếp đúng.

## 2. Thiết kế query parameters của request

Query string là một phần của giao diện HTTP, cùng với method, path, headers và body. Các tham số phổ biến:

```text
GET /orders
  ?status=CONFIRMED
  &createdFrom=2026-11-01T00%3A00%3A00Z
  &page=0
  &size=20
  &sort=createdAt%2Cdesc
```

Ví dụ URI trên đã percent-encode dấu hai chấm trong timestamp và dấu phẩy trong giá trị sắp xếp. Ở tầng HTTP, URI có thể hiển thị theo các cách encode tương đương; contract nên bảo vệ **giá trị tham số sau khi được giải mã theo quy tắc URL**, tránh kiểm tra biểu diễn chuỗi thô một cách không cần thiết.

Một bảng quy ước nên được thống nhất trước khi viết Pact:

| Tham số | Kiểu/miền giá trị | Giá trị mặc định ví dụ | Quy tắc cần xác định |
|---|---|---|---|
| `page` | Integer không âm | `0` | Đếm từ 0 hay 1; xử lý trang vượt giới hạn |
| `size` | Integer dương | `20` | Giá trị tối đa và phản hồi khi vượt mức |
| `status` | Enum như `NEW`, `CONFIRMED`, `CANCELLED` | Không lọc | Có phân biệt hoa/thường không; có hỗ trợ nhiều trạng thái không |
| `createdFrom` | Timestamp ISO 8601 có timezone | Không có cận dưới | Cận có bao gồm dấu bằng không |
| `createdTo` | Timestamp ISO 8601 có timezone | Không có cận trên | Cận có bao gồm dấu bằng không |
| `sort` | Tên trường và chiều sắp xếp | `createdAt,desc` | Các trường được hỗ trợ; cách xử lý giá trị sai |

Các giá trị mặc định ở bảng là lựa chọn **minh họa**. Nếu provider hiện tại mặc định `page=1` hoặc `size=50`, contract phải phản ánh đúng quy tắc đó. Không nên dựa vào giá trị mặc định ngầm từ framework rồi mong consumer đoán được.

### 2.1. Phân biệt không gửi, gửi rỗng và gửi giá trị cụ thể

Các request sau có thể có ý nghĩa khác nhau:

```text
GET /orders
GET /orders?status=
GET /orders?status=CONFIRMED
GET /orders?status=CONFIRMED&status=CANCELLED
GET /orders?status=CONFIRMED,CANCELLED
```

Provider cần quy định: thiếu `status` nghĩa là không lọc hay trả lỗi? `status=` là giá trị rỗng hợp lệ hay không hợp lệ? Nhiều giá trị được biểu diễn bằng tham số lặp hay CSV? Nếu dùng Spring MVC `@RequestParam List<String>`, việc parse và binding có thể phụ thuộc kiểu khai báo và cấu hình; không nên xem cả hai dạng lặp và CSV là tương đương khi chưa thống nhất API.

Nếu consumer chỉ hỗ trợ một trạng thái, Pact nên mô tả đúng `status=CONFIRMED` thay vì vô tình mở rộng thành tất cả cách biểu diễn khác.

### 2.2. Quy tắc phối hợp các bộ lọc

Khi có nhiều tham số, provider phải quyết định cách kết hợp:

- `status=CONFIRMED&customerId=cus-7`: thường được hiểu là giao của hai điều kiện (AND), nhưng cần quy định rõ.
- Nhiều giá trị của cùng một filter, ví dụ hai `status`: thường có thể được hiểu là OR; phải có quy ước.
- `createdFrom` và `createdTo`: cần thống nhất cận trên/dưới đóng hay mở, timezone, độ chính xác đến giây/millisecond.
- Giá trị không hợp lệ hoặc xung đột, ví dụ `createdFrom` sau `createdTo`: nên có response lỗi đã thiết kế, không âm thầm thay đổi phạm vi.

Nếu bộ lọc có thể tác động tới phân trang, **tổng số bản ghi và khả năng có trang tiếp theo phải được tính trên tập dữ liệu đã lọc**. Nếu thay bộ lọc nhưng giữ cursor từ tập cũ, API cần xác định rõ hành vi (thường nên yêu cầu khởi tạo lại phân trang).

## 3. Offset/page pagination: request và metadata

Một cơ chế phổ biến là **page/size** hoặc **offset/limit**:

```text
GET /orders?page=0&size=2
GET /orders?offset=0&limit=2
```

Với đánh số trang từ 0, offset tương ứng thường là:

```text
offset = page * size
```

Hai kiểu không nên bị coi là hai tên thay thế mặc định. Nếu provider công bố `page/size`, consumer cần gửi đúng các tham số đó. Một backend có thể hỗ trợ cả hai, nhưng điều này là tính năng riêng phải được công bố và kiểm thử.

Một response page-based có thể đưa:

```json
{
  "items": [
    { "id": "ord-103" },
    { "id": "ord-102" }
  ],
  "page": 0,
  "size": 2,
  "totalElements": 3,
  "totalPages": 2,
  "hasNext": true
}
```

Các trường metadata cần được định nghĩa chính xác:

- `page`: chỉ số trang thực tế hay chỉ số trang được yêu cầu? Nếu `page=100` vượt giới hạn, provider sẽ giữ `100` hay trả trang cuối?
- `size`: kích thước trang **được yêu cầu** hay **được áp dụng** sau khi giới hạn tối đa?
- `totalElements`: số bản ghi phù hợp bộ lọc tại thời điểm truy vấn hay số lượng trên toàn hệ thống?
- `totalPages`: được tính như thế nào khi không có bản ghi? Với size dương, công thức phổ biến là làm tròn lên `totalElements / size` và trường hợp tổng bằng 0 có 0 trang; cần chốt convention.
- `hasNext`: phản ánh còn bản ghi trong cùng tập đã lọc và sắp xếp hay chỉ dựa vào số phần tử của trang hiện tại?

Không phải API nào cũng có tổng chính xác: việc đếm bản ghi có thể đắt hoặc kết quả biến đổi theo thời gian. Có thể chỉ công bố `hasNext`/`next`. Nếu consumer không cần tổng, không nên buộc provider cam kết `totalElements` và `totalPages` bằng cách sao chép nguyên cấu trúc framework.

### 3.1. Trang đầu, trang giữa, trang cuối và trang rỗng

Một bộ tương tác có ý nghĩa nên kiểm tra:

| Tình huống | Request | Response mong đợi minh họa |
|---|---|---|
| Trang đầu có trang tiếp theo | `page=0&size=2` | Hai bản ghi, `hasNext=true` |
| Trang cuối | `page=1&size=2` | Một bản ghi, `hasNext=false` |
| Tập rỗng sau lọc | `status=CANCELLED&page=0&size=2` | `items=[]`, `hasNext=false` |
| Vượt số trang | `page=20&size=2` | Trả trang rỗng hoặc lỗi theo thỏa thuận |
| Giá trị âm | `page=-1&size=2` | Lỗi validation theo chính sách API |
| Vượt kích thước tối đa | `size=10000` | Báo lỗi hoặc giới hạn lại theo chính sách API |

Không có một response mặc định áp dụng cho tất cả trường hợp. Ví dụ Spring Data `Page` có cấu trúc và metadata riêng; việc serialize thẳng kiểu `Page<T>` có thể khiến consumer phụ thuộc vào chi tiết framework. Một DTO response được thiết kế và version hóa rõ ràng thường giúp hợp đồng ổn định hơn.

### 3.2. Hạn chế của offset khi dữ liệu thay đổi

Page/offset dễ hiểu nhưng không đảm bảo không trùng hoặc thiếu bản ghi nếu dữ liệu được thêm/xóa giữa các lần gọi. Giả sử consumer tải trang đầu gồm `ord-103` và `ord-102`, rồi một đơn mới được thêm trước khi tải trang thứ hai. Offset có thể dịch chuyển, khiến `ord-102` xuất hiện lại.

Contract test có thể xác minh response trong **một trạng thái dữ liệu xác định**, nhưng không chứng minh tính nhất quán của chuỗi nhiều request khi dữ liệu biến động. Nếu luồng yêu cầu phân trang bền vững, hãy cân nhắc cursor/keyset pagination và kiểm thử bổ sung ở tầng integration hoặc nghiệp vụ.

## 4. Cursor pagination và token tiếp tục

Thay vì chỉ số trang, API có thể trả về cursor đại diện cho vị trí tiếp tục:

```http
GET /orders?status=CONFIRMED&limit=2&sort=createdAt,desc
```

Response minh họa:

```json
{
  "items": [
    { "id": "ord-103", "createdAt": "2026-11-12T10:30:00Z" },
    { "id": "ord-102", "createdAt": "2026-11-11T08:00:00Z" }
  ],
  "nextCursor": "eyJwYWdlIjoyfQ",
  "hasMore": true
}
```

Consumer gửi cursor vào request kế tiếp:

```http
GET /orders?status=CONFIRMED&limit=2&sort=createdAt,desc&cursor=eyJwYWdlIjoyfQ
```

Ví dụ token là giá trị giả. Trong thực tế, cursor nên được coi là **opaque**: consumer lưu và truyền lại nguyên vẹn, không giải mã rồi tự xây dựng token theo định dạng nội bộ. Token có thể gắn với điều kiện lọc, chiều sắp xếp, snapshot hoặc thời hạn; nếu provider đổi định dạng, consumer không nên phụ thuộc vào cấu trúc token.

Contract cần định nghĩa:

1. **Tên tham số và trường response:** `cursor`, `nextCursor`, `limit`, `hasMore`.
2. **Trạng thái kết thúc:** `nextCursor=null`, không có field hay chuỗi rỗng? Cách phân biệt phải nhất quán.
3. **Giá trị ràng buộc:** có được thay `status`, `limit` hay `sort` khi sử dụng cursor cũ không?
4. **Cursor không hợp lệ/hết hạn:** lỗi nào được trả về và consumer nên làm gì?
5. **Tính nhất quán:** cursor cung cấp điều hướng theo snapshot hay chỉ vị trí tương đối trong tập đang biến động?

Với cursor, contract test thường kiểm tra **có token hợp lệ theo kiểu dữ liệu và dùng lại được trong kịch bản**, không khóa mọi request vào một chuỗi token ngẫu nhiên cụ thể. Để chứng minh token của response trang một thực sự sử dụng được cho trang hai, có thể cần test tích hợp nhiều bước ngoài một interaction đơn lẻ.

### 4.1. Liên kết trang tiếp theo

Một API cũng có thể cung cấp:

```json
{
  "items": [
    { "id": "ord-103" }
  ],
  "links": {
    "next": "/orders?status=CONFIRMED&cursor=abc123"
  }
}
```

Consumer có thể theo `links.next` thay vì tự dựng query. Nếu đây là hành vi đã thỏa thuận, contract nên kiểm tra dạng liên kết (relative hay absolute URI), query parameters cần được bảo toàn và trường hợp hết trang. Không nên chỉ kiểm tra `items` mà quên `links.next` khi UI dựa vào link đó để hoạt động.

## 5. Bộ lọc: xác minh hiệu lực, không chỉ xác minh tham số

Xét các request:

```text
GET /orders?status=CONFIRMED
GET /orders?status=CANCELLED
GET /orders?customerId=cus-7&status=CONFIRMED
GET /orders?createdFrom=2026-11-01T00%3A00%3A00Z
```

Nếu provider chấp nhận query `status=CONFIRMED` nhưng trả cả đơn `CANCELLED`, request vẫn được parse thành công. Vì vậy, contract nên thể hiện ít nhất một tình huống có **fixture mang dữ liệu đối chứng**:

- Có các đơn phù hợp bộ lọc.
- Có ít nhất một đơn không phù hợp bộ lọc.
- Response chỉ chứa đơn phù hợp trong trang được yêu cầu.

Ví dụ provider state `three confirmed orders and one cancelled order exist` làm rõ rằng test đang kiểm tra việc lọc, không phải chỉ một database vô tình chỉ chứa các đơn confirmed. Nếu mọi bản ghi đều confirmed, provider bỏ qua bộ lọc cũng có thể trả response giống kỳ vọng.

Khi filter có thể đi qua nhiều điều kiện, nên có tình huống AND và boundary riêng. Ví dụ `createdFrom` có thể là cận bao gồm thời điểm bắt đầu; nếu consumer phụ thuộc vào quy tắc này, fixture cần có bản ghi **ngay tại cận**, **trước cận** và **sau cận**. Tránh dùng thời gian hiện tại của máy chạy CI làm dữ liệu chuẩn vì test sẽ biến động.

### 5.1. Lỗi nhập liệu và chính sách response

Một hợp đồng có thể quy định:

```http
GET /orders?status=UNKNOWN&page=-1 HTTP/1.1
Accept: application/json
```

Response lỗi minh họa:

```json
{
  "code": "INVALID_QUERY_PARAMETER",
  "message": "page must be non-negative"
}
```

Có thể dùng HTTP 400 cho trường hợp này, nhưng mã trạng thái và schema lỗi phải được thống nhất theo API thực tế. Nếu nhiều tham số đều sai, contract cần quyết định provider chỉ trả lỗi đầu tiên hay tập lỗi. Consumer phụ thuộc vào `code` để hiển thị thông báo phải kiểm tra mã đó; không nên khóa toàn bộ `message` mang tính diễn giải nếu chỉ cần `code`.

## 6. Sắp xếp: tên trường, chiều và thứ tự ổn định

Sort parameter không chỉ là “cho phép sắp xếp”. Nó phải có ngữ nghĩa xác định. Chẳng hạn:

```text
sort=createdAt,desc
sort=createdAt,asc
sort=totalAmount,desc
```

Hợp đồng cần chốt:

- Tên trường client được phép sử dụng: `createdAt`, `totalAmount`, `status`... Đây là **tên public API**, không nhất thiết trùng cột SQL.
- Cú pháp chiều: `asc`/`desc` có phân biệt hoa thường không; thiếu chiều thì mặc định là gì?
- Mặc định khi không gửi `sort`.
- Có hỗ trợ nhiều trường sắp xếp hoặc nhiều `sort` hay không.
- Quy tắc đối với giá trị `null`, tên có dấu, phân biệt hoa/thường, timezone.
- Cách trả lỗi khi trường sắp xếp không được hỗ trợ.

### 6.1. Vì sao cần khóa phụ để tránh trùng/thất lạc trang?

Nếu nhiều đơn có cùng `createdAt`, lệnh `ORDER BY created_at DESC` không đảm bảo thứ tự giữa những bản ghi bằng nhau. Khi lấy `page=0` và `page=1`, thứ tự không ổn định có thể gây trùng hoặc bỏ sót.

Thiết kế an toàn hơn là thứ tự quyết định hoàn toàn, ví dụ:

```sql
ORDER BY created_at DESC, id DESC
```

Trong trường hợp đó, `sort=createdAt,desc` có thể mang quy ước **ngầm** rằng provider dùng `id DESC` làm khóa phụ. Quy ước này cần được thống nhất và bảo vệ bằng test có nhiều bản ghi trùng `createdAt`. Không nhất thiết phơi bày `id` như một sort parameter công khai, nhưng consumer cần có kết quả ổn định khi phân trang.

Khi hỗ trợ nhiều sort keys từ client, cần quy định thứ tự ưu tiên. Ví dụ `sort=createdAt,desc&sort=id,asc` không nhất thiết giống `sort=id,asc&sort=createdAt,desc`. Nhiều server có thể xử lý tham số lặp theo danh sách có thứ tự; contract và test phải đi theo cú pháp chính thức.

### 6.2. Sort trả về trong metadata

Provider có thể trả `sort` dưới dạng chuỗi, object hoặc danh sách tiêu chí:

```json
{
  "sort": [
    { "property": "createdAt", "direction": "DESC" },
    { "property": "id", "direction": "DESC" }
  ]
}
```

Nếu consumer chỉ dùng `items` theo thứ tự đã trả về, metadata chi tiết có thể không cần đưa vào hợp đồng. Nếu consumer hiển thị chỉ báo “Mới nhất trước” dựa vào `sort` của response, đường dẫn và giá trị metadata đó trở thành một phần hợp đồng. Không nên kiểm tra metadata chỉ vì Spring Data tự serialize nó ở một thời điểm.

## 7. Tạo Pact consumer interaction cho phân trang, lọc và sắp xếp

Ví dụ sau dùng Pact JVM với JUnit 5. Dữ liệu cố định trong response tương ứng với provider state đã xác định: có ba đơn `CONFIRMED` và một đơn `CANCELLED`; sắp xếp theo `createdAt DESC` tạo ra thứ tự `ord-103`, `ord-102`, `ord-101`.

```java
@ExtendWith(PactConsumerTestExt.class)
@PactTestFor(providerName = "orders-api")
class OrdersListPactTest {

    @Pact(consumer = "order-dashboard")
    RequestResponsePact firstConfirmedPage(PactDslWithProvider builder) {
        return builder
            .given("three confirmed orders and one cancelled order exist")
            .uponReceiving("dashboard requests first confirmed orders page newest first")
                .method("GET")
                .path("/orders")
                .query("status", "CONFIRMED")
                .query("page", "0")
                .query("size", "2")
                .query("sort", "createdAt,desc")
            .willRespondWith()
                .status(200)
                .headers(Map.of("Content-Type", "application/json"))
                .body("""
                    {
                      "items": [
                        {"id": "ord-103", "status": "CONFIRMED"},
                        {"id": "ord-102", "status": "CONFIRMED"}
                      ],
                      "page": 0,
                      "size": 2,
                      "totalElements": 3,
                      "hasNext": true
                    }
                    """)
            .toPact();
    }

    @Test
    @PactTestFor(pactMethod = "firstConfirmedPage")
    void showsFirstPageInExpectedOrder(MockServer mockServer) {
        OrdersClient client = new OrdersClient(mockServer.getUrl());

        OrderPage page = client.findOrders("CONFIRMED", 0, 2, "createdAt,desc");

        assertEquals(List.of("ord-103", "ord-102"),
                     page.items().stream().map(OrderItem::id).toList());
        assertEquals(3, page.totalElements());
        assertTrue(page.hasNext());
    }
}
```

Đây là ví dụ minh họa, sử dụng Java text block (Java 15+) và giả định ứng dụng có `OrdersClient`, `OrderPage`, `OrderItem`. Dự án cần cấu hình đúng Pact JVM và lớp client. Điểm thiết kế:

1. `@Pact(consumer = "order-dashboard")` và `@PactTestFor(providerName = "orders-api")` giữ danh tính participant ổn định.
2. `query(...)` mô tả từng tham số mà consumer phải gửi. Khi URI có percent-encoding, client nên dựa vào URI builder chuẩn thay vì tự nối chuỗi.
3. `given(...)` yêu cầu một provider state có cả bản ghi phù hợp và không phù hợp bộ lọc.
4. `uponReceiving(...)` mô tả đầy đủ mục đích: trang đầu, confirmed, mới nhất trước.
5. Body mẫu khóa các ID, thứ tự và metadata của fixture này. Điều đó thích hợp cho một kịch bản có dữ liệu xác định; không nên khóa các giá trị bất định của môi trường thật.
6. Test dùng mã client thực, kiểm tra danh sách IDs theo thứ tự, tổng và trạng thái còn trang. Nó bảo vệ cách consumer tạo query và đọc response.

Pact có nhiều matcher cho kiểu, giá trị và array. Trong ví dụ, raw JSON được dùng để nhấn mạnh một kịch bản cần **thứ tự và nội dung trang cụ thể**. Với các endpoint có ID động hoặc trường mở rộng, dùng matcher để kiểm tra cấu trúc/kiểu của những field consumer thực sự dùng; vẫn cần tương tác hoặc test với fixture xác định để khẳng định ngữ nghĩa lọc và sắp xếp.

### 7.1. Thêm interaction trang cuối và kết quả rỗng

Không nên giả định tương tác trang đầu bao phủ mọi logic. Hai interaction bổ sung hợp lý:

| Interaction description | Provider state | Query | Điểm cần khẳng định |
|---|---|---|---|
| `dashboard requests final confirmed orders page` | Cùng bộ dữ liệu ba đơn confirmed | `page=1&size=2` | Một đơn cuối, `hasNext=false` |
| `dashboard filters orders with no matches` | Không có đơn nào ở trạng thái `CANCELLED` trong fixture tương ứng | `status=CANCELLED&page=0&size=2` | Array rỗng, tổng bằng 0 theo giao thức |
| `dashboard rejects an invalid page number` | Không cần dữ liệu đặc biệt | `page=-1` | Lỗi validation đúng status/schema |

Mỗi interaction cần test consumer sử dụng mock server, đồng thời provider phải tạo đúng state khi verify. Nếu tiêu đề interaction nói “no matches” mà fixture vẫn có đơn bị filter trùng trạng thái, test không còn có ý nghĩa.

### 7.2. Test cách client tạo URL

Trong Spring, có thể dùng `RestClient` hoặc `WebClient` với URI builder để truyền query parameters. Ví dụ minh họa với `RestClient`:

```java
OrderPage findOrders(String status, int page, int size, String sort) {
    return restClient.get()
        .uri(builder -> builder
            .path("/orders")
            .queryParam("status", status)
            .queryParam("page", page)
            .queryParam("size", size)
            .queryParam("sort", sort)
            .build())
        .retrieve()
        .body(OrderPage.class);
}
```

Bộ test Pact sẽ kiểm tra request thực tế của client có chứa đúng query parameters hay không. Khi filter tùy chọn, client cần phân biệt `null` (không gửi tham số nếu đã thống nhất) và chuỗi rỗng (gửi tham số rỗng); hai hành vi khác nhau. Code client thật phải phản ánh quy tắc đã chọn.

## 8. Provider verification: cô lập fixture và xác minh nghiệp vụ

Pact consumer test chứng minh client làm việc với mock response, **chưa chứng minh provider thật** đang lọc hoặc sắp xếp đúng. Ở phía Spring provider, cần chạy verification với ứng dụng và dữ liệu đã chuẩn bị trước.

Khung test Pact provider:

```java
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@Provider("orders-api")
@PactBroker
class OrdersProviderPactTest {

    @LocalServerPort
    int port;

    @Autowired
    OrderRepository orders;

    @BeforeEach
    void setTarget(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @State("three confirmed orders and one cancelled order exist")
    void ordersForPagingAndSorting() {
        // Chỉ thao tác trên database kiểm thử cô lập.
        orders.deleteAll();
        orders.saveAll(List.of(
            order("ord-103", "CONFIRMED", "2026-11-12T10:30:00Z"),
            order("ord-102", "CONFIRMED", "2026-11-11T08:00:00Z"),
            order("ord-101", "CONFIRMED", "2026-11-10T07:00:00Z"),
            order("ord-099", "CANCELLED", "2026-11-13T12:00:00Z")
        ));
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verifyInteraction(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
```

Hàm `order(...)` là factory fixture minh họa, cần được khai báo theo entity của dự án. Broker URL, credentials và selector cho consumer version phải được cấu hình riêng trong môi trường test/CI. Spring Boot sử dụng cổng ngẫu nhiên để tránh xung đột; Pact target được trỏ đến cổng thực tế.

Fixture cố ý đặt đơn `CANCELLED` có `createdAt` **mới hơn** đơn confirmed. Nếu provider quên lọc theo `status`, kết quả trang đầu có thể xuất hiện `ord-099` và test phát hiện ngay. Nếu fixture chỉ chứa confirmed, provider bỏ qua filter có thể vẫn trả response đúng một cách tình cờ.

Với yêu cầu kiểm tra thứ tự ổn định, bổ sung một fixture khác có hai bản ghi cùng `createdAt` nhưng ID khác nhau; xác minh khóa phụ đã thỏa thuận. Không dùng dữ liệu người dùng thật, đồng hồ hệ thống hoặc thứ tự tạo bản ghi không xác định làm cơ sở cho expected response.

Một số trường hợp cần kiểm soát riêng:

- **Tổng số và số trang:** dữ liệu fixture phải xác định số bản ghi sau khi lọc, không phụ thuộc vào các test trước.
- **Phân trang qua nhiều trang:** test các page index khác nhau với cùng tập dữ liệu được reset.
- **Thời gian:** dùng timestamp UTC cố định; nếu lọc theo khoảng thời gian, làm rõ cận và precision.
- **Giá trị null và enum:** chuẩn bị state có null/giá trị biên nếu API cho phép.
- **Các phụ thuộc ngoài:** nếu provider tìm kiếm qua search service hoặc database khác, sử dụng môi trường kiểm thử/tài nguyên cô lập hoặc test double phù hợp.
- **Thứ tự chạy:** mỗi interaction phải tự chuẩn bị state; không dựa vào interaction trước đã tạo dữ liệu.

## 9. Spring Cloud Contract: mô tả query, response page và stub

Với Spring Cloud Contract (SCC), nhóm provider có thể viết hợp đồng dưới dạng Groovy DSL. Contract dưới đây mô tả chính request với filter, page, size, sort và response mẫu cố định:

```groovy
Contract.make {
    description "dashboard retrieves first confirmed orders page newest first"

    request {
        method GET()
        urlPath("/orders") {
            queryParameters {
                parameter("status", "CONFIRMED")
                parameter("page", "0")
                parameter("size", "2")
                parameter("sort", "createdAt,desc")
            }
        }
    }

    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body(
            items: [
                [id: "ord-103", status: "CONFIRMED"],
                [id: "ord-102", status: "CONFIRMED"]
            ],
            page: 0,
            size: 2,
            totalElements: 3,
            hasNext: true
        )
    }
}
```

Đây là một ví dụ Groovy DSL; build thực tế cần plugin Spring Cloud Contract Verifier, cách khởi động ứng dụng/test base class và phiên bản thư viện tương ứng. Từ hợp đồng, SCC có thể sinh provider test và stub artifact. Consumer dùng Spring Cloud Contract Stub Runner để thử luồng gọi API với stub đã công bố.

**Điểm cần chú ý khi sinh stub:** các contract có cùng method và path nhưng khác query không được trở thành những mapping mơ hồ. Ví dụ `GET /orders?status=CONFIRMED` và `GET /orders?status=CANCELLED` phải phân biệt được bằng query parameters hoặc quy tắc matcher phù hợp; tên file/description không làm thay đổi cách stub server so khớp request. Nếu hai request hoàn toàn trùng nhau nhưng muốn response khác chỉ dựa trên trạng thái database, một stub tĩnh cần thêm cơ chế scenario/state hoặc thiết kế kịch bản khác để mô phỏng hành vi đó.

Với metadata động, DSL hỗ trợ body matchers, ví dụ dùng `jsonPath` để kiểm tra kiểu dữ liệu của `totalElements` hoặc `hasNext`. Nhưng khi mục tiêu là kiểm tra **chính xác trang nào và thứ tự nào** trong fixture xác định, đừng nới lỏng matcher đến mức một response sai trang vẫn được xem là đạt.

Stub test cũng chưa đủ để khẳng định provider runtime thực hiện đúng lọc và sắp xếp; bằng chứng đó đến từ generated provider tests chạy trên ứng dụng thật. Nếu consumer dùng phiên bản stub đã cũ, test có thể đạt trong khi provider đã thay đổi. Nên ghim version stub và gắn publication với kết quả build.

## 10. Contract tests cần bảo vệ ngữ nghĩa nào?

Chỉ kiểm tra response schema (`items` là array, `page` là integer) có thể bỏ sót lỗi quan trọng. Hãy tách **kiểm tra hình dạng dữ liệu** và **kiểm tra ý nghĩa của dữ liệu**:

| Lỗi có thể xảy ra | Chỉ kiểm tra kiểu/schema có phát hiện? | Kỳ vọng cần thêm |
|---|---|---|
| Provider bỏ qua `status=CONFIRMED` | Thường không | Fixture có dữ liệu đối chứng; item IDs/status chính xác |
| Provider dùng `page=1` làm trang đầu | Có thể không | Test `page=0`, `page=1` và IDs tương ứng |
| Provider trả `size=20` dù yêu cầu `size=2` | Có thể không | Số lượng item và metadata có ý nghĩa |
| Provider đảo `desc` thành `asc` | Thường không | Thứ tự IDs/createdAt có thể xác định |
| Provider dùng sort không ổn định với timestamps bằng nhau | Thường không | Fixture có giá trị trùng và khóa phụ rõ |
| Provider tính `totalElements` trước khi lọc | Không | Tổng chính xác trên tập lọc |
| Provider báo `hasNext=true` ở trang cuối | Không | Kịch bản trang cuối |
| Provider trả `nextCursor` không dùng được | Kiểm tra kiểu không đủ | Test chuỗi request/response dùng token thực |
| Provider đổi tên `items` thành `content` | Có | Contract kiểm tra đúng trường consumer dùng |
| Provider đổi `totalElements` từ number sang string | Có | Matcher kiểu number |

Việc lựa chọn mức kiểm tra tùy giá trị nghiệp vụ. Không cần khóa từng trường phụ của mọi item nếu consumer không phụ thuộc vào chúng. Nhưng nếu consumer cần đúng thứ tự để phân trang liên tục, đừng chỉ dùng matcher “array chứa object bất kỳ”.

### 10.1. Lỗi thường thấy khi request có cùng path nhưng query khác

Hai interaction có cùng `GET /orders` nhưng filter khác nhau phải có mô tả và provider state rõ ràng. Nếu tên cả hai chỉ là `get orders`, việc debug thất bại khó hơn. Nên dùng:

- `dashboard requests first confirmed orders page newest first`.
- `dashboard requests final confirmed orders page newest first`.
- `dashboard filters cancelled orders with no matches`.
- `dashboard rejects an unsupported sort field`.

Đây là các **tình huống hành vi**, không phải sự thay thế cho request matcher. Một description khác không có nghĩa server sẽ trả response khác; request thực tế và provider state vẫn phải làm rõ sự khác biệt.

## 11. Thay đổi nào có nguy cơ phá vỡ consumer?

Khi provider thay đổi query conventions hoặc response pagination, hãy đánh giá theo các consumer đang thực sự sử dụng giao diện.

| Thay đổi provider | Nguy cơ tương thích | Cách chuyển đổi |
|---|---|---|
| Mặc định `page=0` thành `page=1` | Breaking với consumer không gửi `page` | Giữ mặc định cũ hoặc phát hành version giao diện mới |
| Đổi `size` thành `limit`, bỏ `size` | Breaking về request | Hỗ trợ song song tham số cũ và mới trong giai đoạn chuyển tiếp |
| Đổi `items` thành `content` | Breaking về response | Trả hai trường tạm thời hoặc phối hợp nâng cấp consumer |
| Đổi `hasNext` thành `nextCursor` | Breaking với consumer điều hướng theo `hasNext` | Bổ sung cursor nhưng giữ `hasNext` đến khi chuyển đổi xong |
| Đổi thứ tự mặc định | Có thể breaking về hành vi | Công bố rõ sort, hỗ trợ chọn sort tường minh |
| Thay field sort `createdAt` thành `created_on` | Breaking với client gửi sort cũ | Chấp nhận alias hoặc chuẩn bị versioned API |
| Thêm bộ lọc tùy chọn mới | Thường tương thích | Bảo đảm request cũ vẫn giữ hành vi cũ |
| Giới hạn `size` từ 100 xuống 20 | Có thể breaking | Thông báo và kiểm tra các consumer hiện dùng size lớn |
| Đổi `totalElements` thành count xấp xỉ | Có thể breaking về ngữ nghĩa | Đổi tên/metadata hoặc version rõ ràng |
| Thêm field `appliedSort` | Thường tương thích | Consumer cũ cần chịu được field lạ |

Một chiến lược thay đổi phổ biến là **mở rộng trước, thu hẹp sau**: provider hỗ trợ cả tham số cũ và mới, consumer nâng cấp, provider verify các pact cũ/mới, rồi chỉ gỡ bỏ sau khi phiên bản consumer còn hoạt động không phụ thuộc vào đường cũ.

Khi dùng Pact, mỗi consumer publish pact của phiên bản mình; provider verify các pact còn liên quan. Pact Broker giúp trả lời phiên bản provider mới có thể triển khai mà không phá vỡ consumer đang hoạt động hay không. Tuy nhiên, quy tắc lọc/sắp xếp cần được thể hiện trong những interaction có dữ liệu xác định; nếu hợp đồng quá lỏng, Broker chỉ lưu kết quả kiểm tra chưa đủ sức phát hiện sai lệch.

## 12. Đưa bằng chứng vào Pact Broker và CI/CD

Một pipeline kiểm thử hợp đồng cho endpoint danh sách có thể tổ chức:

```mermaid
sequenceDiagram
    participant C as Consumer CI
    participant B as Pact Broker
    participant P as Provider CI
    participant D as Deploy
    C->>C: Test query và decode trang qua mock server
    C->>B: Publish pact + consumer version
    P->>B: Chọn pact còn liên quan
    P->>P: Seed fixture lọc, phân trang, sắp xếp
    P->>P: Verify các interaction trên provider
    P->>B: Publish verification + provider version
    D->>B: can-i-deploy theo môi trường
    B-->>D: Kết quả tương thích
```

Bước triển khai provider có thể kiểm tra:

```bash
pact-broker can-i-deploy \
  --pacticipant orders-api \
  --version "$GIT_SHA" \
  --to-environment production \
  --broker-base-url "$PACT_BROKER_URL" \
  --broker-token "$PACT_BROKER_TOKEN"
```

Để cổng này có ý nghĩa:

1. Consumer phải thực sự chạy Pact test và publish pact với **participant name, version bất biến và branch** chính xác.
2. Provider phải xác minh tập pact phù hợp, gồm pact của các consumer version đang triển khai/phát hành ở môi trường cần bảo vệ và pact mới đáng kiểm tra.
3. Provider verification cần chạy trên build xác định, fixture tái lập được và publish kết quả đúng provider version.
4. Pipeline phải ghi nhận deployment sau khi triển khai thành công để Broker biết phiên bản nào đang chạy trong môi trường.
5. Khi một pact thất bại, cần xem **interaction**, request, response và provider state cụ thể; không sửa hoặc nới matcher chỉ để có màu xanh.

Nếu dùng SCC, pipeline cần sinh/chạy provider tests và xuất bản stub artifact đúng version, sau đó consumer tích hợp với stub được ghim version. SCC không tự thay thế cơ chế ma trận consumer-provider theo phiên bản mà Pact Broker cung cấp; quy trình triển khai cần phù hợp với công cụ và nguồn hợp đồng mà tổ chức chọn.

## 13. Checklist thiết kế hợp đồng danh sách bền vững

- [ ] Mọi query parameter (`page`, `size`, `sort` và filters) có tên, kiểu và miền giá trị được công bố.
- [ ] Đã thống nhất đánh số trang từ 0 hay 1, mặc định và giới hạn kích thước.
- [ ] Có quy tắc rõ về bộ lọc vắng mặt, rỗng, lặp giá trị và nhiều bộ lọc kết hợp.
- [ ] Bộ lọc ngày/giờ quy định timezone, cận bao gồm/không bao gồm và độ chính xác.
- [ ] Provider phân biệt rõ filter đúng với filter sai bằng fixture có bản ghi đối chứng.
- [ ] Sắp xếp có mặc định, trường cho phép, chiều `asc`/`desc` và khóa phụ ổn định.
- [ ] Test có ít nhất một trang đầu, trang cuối, tập rỗng và giá trị query không hợp lệ.
- [ ] Response có các trường item/metadata chính xác mà consumer thực sự dùng.
- [ ] Quy tắc `hasNext`, `totalElements`, `totalPages` hoặc `nextCursor` được định nghĩa rõ.
- [ ] Nếu dùng cursor, consumer không giải mã token và có kịch bản kết thúc/hết hạn hoặc không hợp lệ theo API.
- [ ] Pact consumer test kiểm tra request mà client thực sự gửi và cách đọc response.
- [ ] Provider verification dùng state độc lập, dữ liệu cố định, không phụ thuộc thứ tự chạy hoặc môi trường production.
- [ ] Spring Cloud Contract stub phân biệt request theo filter/page/sort khi có nhiều mapping cùng path.
- [ ] Contract không chỉ kiểm tra schema; các tình huống quan trọng còn kiểm tra đúng tập bản ghi và thứ tự.
- [ ] Pact/verification result hoặc stub artifact gắn với version bất biến; CI/CD kiểm tra tương thích trước triển khai.
- [ ] Thay đổi query hoặc response pagination được lập kế hoạch chuyển đổi cho các consumer còn hoạt động.

**Phân trang, bộ lọc và thông tin sắp xếp** là một phần của hợp đồng HTTP chứ không chỉ là tùy chọn truy vấn. Consumer phụ thuộc vào những quy tắc xác định dữ liệu nào xuất hiện, xuất hiện ở trang nào và theo thứ tự nào. Pact giúp viết các tương tác từ phía consumer và xác minh chúng trên provider; Spring Cloud Contract giúp sinh provider test cùng stub; Pact Broker giúp liên kết bằng chứng với các phiên bản ứng dụng trong CI/CD. Khi query, metadata, fixture và thứ tự được mô tả rõ, nhóm có thể thay đổi API danh sách mà giảm nguy cơ phát sinh lỗi tích hợp âm thầm.

