# Thay đổi phân trang và thứ tự kết quả

Phân trang và sắp xếp thường được xem là chi tiết trình bày của một API danh sách. Nhưng với consumer, chúng là một phần của **hợp đồng dữ liệu và hành vi**: cùng một request có thể trả về tập bản ghi khác, thứ tự khác, số trang khác hoặc cách tiếp tục truy vấn khác sau khi provider thay đổi.

Ví dụ, **order-service** gọi **catalog-service** để lấy danh sách sản phẩm. Ban đầu API trả kết quả theo trang, mặc định sắp xếp theo **createdAt DESC**. Sau một lần tối ưu, provider đổi sang cursor pagination và mặc định sắp xếp theo **name ASC**. Response vẫn là JSON hợp lệ, status vẫn là 200, nhưng consumer có thể hiển thị dữ liệu theo thứ tự khác, bỏ sót hoặc lặp bản ghi khi chuyển trang, không hiểu **nextCursor** mới, tính sai số trang hoặc tạo cache key không còn đại diện cho cùng một truy vấn.

Vì vậy, thay đổi phân trang và thứ tự kết quả phải được đánh giá như thay đổi contract. Bài học này trình bày cách mô tả pagination/sorting, phân biệt thay đổi tương thích và breaking, thiết kế matcher và provider verification bằng Pact hoặc Spring Cloud Contract trong Java/Spring, cùng chiến lược tiến hóa API mà không làm hỏng consumer đang hoạt động.

## 1. Phân trang và sắp xếp là một phần của contract

Một API danh sách có hai trách nhiệm: chọn **tập con dữ liệu** sẽ trả về và xác định **thứ tự ổn định** của tập dữ liệu đó. Phân trang không có thứ tự xác định có thể trả cùng một bản ghi ở hai trang hoặc bỏ sót bản ghi giữa các request. Ngược lại, thứ tự mặc định thay đổi có thể khiến consumer thấy dữ liệu khác dù request không đổi.

Ví dụ API offset pagination:

```http
GET /api/products?page=0&size=20&sort=createdAt,desc
Accept: application/json
```

Response minh họa:

```json
{
  "content": [
    {
      "id": "p-101",
      "name": "Keyboard",
      "createdAt": "2026-12-10T09:00:00Z"
    }
  ],
  "page": {
    "number": 0,
    "size": 20,
    "totalElements": 73,
    "totalPages": 4
  },
  "sort": [
    {
      "property": "createdAt",
      "direction": "DESC"
    }
  ]
}
```

Consumer có thể phụ thuộc vào:
- **content** là mảng, kể cả khi không có bản ghi.
- **page.number** bắt đầu từ 0.
- **page.size** là kích thước trang được áp dụng.
- **totalElements** là tổng số phần tử thỏa filter, không phải số phần tử trong trang hiện tại.
- **totalPages** được tính theo kích thước trang và tổng số phần tử.
- **sort** phản ánh thứ tự được áp dụng.
- Các phần tử trong **content** có thứ tự phù hợp với sort đã yêu cầu.

Nếu provider đổi **page.number** thành **pageIndex**, đổi page index từ zero-based sang one-based, hoặc trả **content: null** thay vì mảng rỗng, consumer có thể hỏng dù status vẫn là 200.

**Contract phải thể hiện những đặc điểm mà consumer thật sự sử dụng.** Nếu consumer chỉ cần mảng sản phẩm và thứ tự theo giá, không nên khóa toàn bộ metadata không liên quan. Nhưng nếu consumer tạo nút “Trang 2/4”, metadata trang là dependency cần bảo vệ.

## 2. Hai nhóm quyết định: pagination và sorting

### 2.1. Pagination xác định cách chia tập kết quả

| Tham số | Ý nghĩa thường gặp | Câu hỏi cần chốt |
|---|---|---|
| **page** | Chỉ số trang | Bắt đầu từ 0 hay 1? |
| **size** | Số phần tử tối đa trong trang | Provider giới hạn tối đa bao nhiêu? |
| **offset** | Vị trí bắt đầu | Offset lớn nhất được phép? |
| **limit** | Số phần tử tối đa | Có tương đương size không? |
| **cursor** | Mốc tiếp tục truy vấn | Opaque, có thời hạn hay gắn với filter/sort? |
| **nextCursor** | Cursor cho lần truy vấn tiếp theo | Null, absent hay rỗng khi hết dữ liệu? |
| **hasNext** | Có trang tiếp theo không | Có nhất quán với cursor không? |
| **totalElements** | Tổng số bản ghi phù hợp | Chính xác hay ước lượng? |

Không phải API nào cũng cần tất cả trường. Contract nên mô tả đúng mô hình được chọn.

### 2.2. Sorting xác định thứ tự bản ghi

Một API có thể hỗ trợ:
- Một trường sort: **sort=price,asc**.
- Nhiều trường: **sort=category,asc&sort=price,desc**.
- Thứ tự mặc định khi consumer không gửi sort.
- Quy tắc xử lý giá trị null.
- Quy tắc so sánh chữ hoa/chữ thường hoặc collation.
- Trường tie-breaker để thứ tự ổn định khi các giá trị chính bằng nhau.

Thay đổi **price ASC** thành **price DESC** không làm thay đổi schema JSON nhưng thay đổi hành vi. Đây vẫn là thay đổi contract nếu consumer phụ thuộc thứ tự.

## 3. Offset pagination: đơn giản nhưng nhạy với dữ liệu thay đổi

Offset pagination thường dùng **page** và **size** hoặc **offset** và **limit**.

```http
GET /api/orders?page=1&size=10&sort=createdAt,desc
```

Nếu page bắt đầu từ 0, **page=1&size=10** yêu cầu phần tử từ vị trí 10 đến 19 của tập đã sắp xếp.

Ưu điểm:
- Dễ triển khai và dễ hiểu.
- Consumer có thể nhảy tới một trang cụ thể.
- Phù hợp với giao diện có tổng số trang và điều hướng trực tiếp.
- Dễ biểu diễn trong request/response contract.

Giới hạn: nếu dữ liệu thay đổi giữa hai request, offset có thể làm consumer thấy bản ghi lặp hoặc bị bỏ qua. Giả sử trang đầu chứa A–J. Trước khi tải trang tiếp theo, một bản ghi mới X được chèn vào đầu danh sách. Khi provider tính lại offset 10 trên dữ liệu mới, bản ghi cuối trang trước có thể xuất hiện lại hoặc một bản ghi bị đẩy qua khỏi vị trí dự kiến.

Offset pagination không tự bảo đảm snapshot nhất quán giữa nhiều request. Nếu consumer yêu cầu snapshot consistency, contract và API cần cơ chế bổ sung như snapshot token, thời điểm truy vấn hoặc cursor.

Contract nên chốt:
- Index trang zero-based hay one-based.
- Kích thước mặc định và tối đa.
- Hành vi khi **page** âm, **size** bằng 0 hoặc vượt giới hạn.
- Trang vượt tổng số trang trả mảng rỗng hay lỗi.
- Tổng số phần tử tính trước hay sau filter.
- Thứ tự mặc định và tie-breaker.
- Kiểu dữ liệu, presence và ý nghĩa metadata.

Không để consumer tự đoán các quy tắc này từ một response mẫu.

## 4. Cursor pagination: tiếp tục từ một vị trí ổn định

Cursor pagination thường dùng một giá trị opaque để tiếp tục sau bản ghi cuối cùng của trang hiện tại.

Request đầu:

```http
GET /api/products?limit=20&sort=createdAt,desc
```

Response:

```json
{
  "items": [
    {
      "id": "p-101",
      "name": "Keyboard",
      "createdAt": "2026-12-10T09:00:00Z"
    }
  ],
  "pageInfo": {
    "nextCursor": "opaque-cursor-example",
    "hasNext": true
  }
}
```

Request tiếp theo gửi nguyên cursor:

```http
GET /api/products?limit=20&cursor=opaque-cursor-example&sort=createdAt,desc
```

Cursor có thể mã hóa giá trị sort và tie-breaker. Consumer không nên tự giải mã hay tạo cursor nếu contract quy định cursor là opaque; nó chỉ chuyển nguyên giá trị nhận được sang request tiếp theo.

Contract cần làm rõ:
- Cursor là string opaque hay cấu trúc có thể đọc?
- Cursor có gắn với filter, tenant, sort order và page size không?
- Cursor hết hạn khi nào?
- Cursor không hợp lệ trả status/code nào?
- Khi hết trang, **nextCursor** là null, vắng mặt hay chuỗi rỗng?
- **hasNext** có nhất quán với **nextCursor**?
- Consumer có được thay sort hoặc filter giữa hai request không?

Nếu provider đổi encoding cursor nhưng consumer chỉ coi nó là opaque và chuyển tiếp nguyên vẹn, thay đổi có thể tương thích. Nếu consumer đang parse nội dung cursor, encoding đó đã trở thành dependency và đổi nó có thể breaking.

Cursor pagination có thể giảm vấn đề dịch chuyển offset, nhưng không tự bảo đảm snapshot consistency. Bản ghi vẫn có thể được cập nhật, xóa hoặc thay đổi sort key giữa các request. Nếu nghiệp vụ cần snapshot, provider phải định nghĩa và thực thi semantics đó.

## 5. Thứ tự ổn định: cần tie-breaker

Một lỗi tinh vi là sort theo trường không duy nhất:

```sql
ORDER BY created_at DESC
```

Nhiều bản ghi có thể cùng **created_at**. Database không bắt buộc trả các bản ghi đồng giá trị theo một thứ tự cố định nếu không có thêm sort key. Hai request giống nhau có thể nhận thứ tự khác, đặc biệt khi query plan hoặc dữ liệu thay đổi.

Để tạo thứ tự xác định:

```sql
ORDER BY created_at DESC, id DESC
```

Ở đây **id** là tie-breaker duy nhất. Contract không nhất thiết phải yêu cầu consumer biết SQL, nhưng phải định nghĩa behavior nếu consumer phụ thuộc tính ổn định.

Giả sử page size là 2 và ba bản ghi A, B, C cùng timestamp. Nếu provider không có tie-breaker, lần gọi trang đầu có thể trả A, B; lần gọi trang tiếp theo có thể sắp lại thành B, C. Consumer có thể nhận B hai lần và bỏ sót bản ghi.

Provider test cần fixture có hai hoặc nhiều bản ghi trùng sort key chính để kiểm tra tie-breaker. Một test chỉ dùng timestamp khác nhau không thể phát hiện provider bỏ quy tắc phụ.

Với cursor pagination, cursor phải chứa đủ sort tuple để tiếp tục sau đúng vị trí, ví dụ **(createdAt, id)**, không chỉ **createdAt** nếu timestamp không duy nhất.

## 6. Thay đổi tương thích và breaking change

Không thể kết luận một thay đổi pagination có tương thích chỉ từ việc JSON schema còn hợp lệ. Cần xét request consumer gửi, response consumer đọc và semantics mà consumer phụ thuộc.

| Thay đổi provider | Khả năng tương thích | Điều kiện |
|---|---|---|
| Thêm field metadata tùy chọn | Thường tương thích | Consumer bỏ qua field lạ |
| Thêm sort option mới | Thường tương thích | Không đổi behavior hiện có |
| Giữ sort cũ, thêm alias query param | Có thể tương thích | Alias có semantics giống và không xung đột |
| Đổi default sort | Có thể breaking | Consumer không gửi sort nhưng phụ thuộc thứ tự cũ |
| Đổi sort direction mặc định | Có thể breaking | Thứ tự quan sát thay đổi |
| Đổi zero-based sang one-based page | Breaking | Consumer gửi page index theo quy ước cũ |
| Đổi response **content** thành **items** | Breaking | Consumer đọc content |
| Bỏ **totalElements** | Breaking với consumer dùng tổng số | Phụ thuộc field |
| Đổi offset sang cursor-only | Thường breaking | Request/response model và điều hướng thay đổi |
| Thêm **nextCursor** nhưng giữ page/size | Có thể tương thích | Consumer cũ bỏ qua field mới |
| Đổi **nextCursor: null** thành field vắng mặt | Có thể breaking | Consumer phân biệt null và absent |
| Bỏ tie-breaker | Có thể breaking về behavior | Consumer cần thứ tự ổn định |
| Giảm max size | Có thể breaking | Consumer đang yêu cầu size lớn hơn |
| Thay total chính xác bằng ước lượng | Breaking về semantics | Consumer cần số chính xác |

Một field có thể optional về cấu trúc nhưng bắt buộc về hành vi đối với consumer. Ví dụ **sort** không bắt buộc trong request, nhưng consumer dựa vào default sort cụ thể. Contract cần bảo vệ cả default behavior nếu đó là dependency.

## 7. Consumer-driven contract cho pagination bằng Pact

Giả sử **search-service** là consumer của **catalog-service**, cần danh sách sản phẩm sắp theo **price ASC** và metadata trang.

Request:

```http
GET /api/products?page=0&size=2&sort=price,asc
```

Response kỳ vọng:

```json
{
  "content": [
    {"id": "p-2", "price": 100},
    {"id": "p-1", "price": 200}
  ],
  "page": {
    "number": 0,
    "size": 2,
    "totalElements": 3,
    "totalPages": 2
  }
}
```

Pact DSL minh họa:

```java
@Pact(consumer = "search-service", provider = "catalog-service")
public RequestResponsePact firstProductPage(PactDslWithProvider builder) {
    return builder
        .given("three products are available")
        .uponReceiving("the first page sorted by price ascending")
        .path("/api/products")
        .query("page=0&size=2&sort=price%2Casc")
        .method("GET")
        .willRespondWith()
        .status(200)
        .body(new PactDslJsonBody()
            .minArrayLike("content", 1)
                .stringType("id")
                .integerType("price")
            .closeObject()
            .closeArray()
            .object("page")
                .integerType("number", 0)
                .integerType("size", 2)
                .integerType("totalElements", 3)
                .integerType("totalPages", 2)
            .closeObject())
        .toPact();
}
```

Đây là ví dụ DSL minh họa cho Pact JVM; builder methods/import và cách khai báo body có thể khác theo version. Matcher kiểu integer kiểm tra kiểu và ví dụ, không tự chứng minh các phần tử thật sự tăng dần theo price. Nếu thứ tự là dependency quan trọng, consumer test phải kiểm tra hành vi của client đối với thứ tự và provider-side verification phải dùng fixture có giá trị phân biệt. Không nên giả định matcher kiểu JSON tự xác minh mọi quan hệ giữa các phần tử trong mảng.

Consumer test cần gọi client thật và xác minh nó:
- Gửi đúng page, size, sort.
- Ánh xạ response sang model nội bộ.
- Giữ nguyên thứ tự nếu logic hiển thị phụ thuộc thứ tự API.
- Xử lý trang rỗng hoặc không có nextCursor.
- Không tự giả định totalPages luôn có mặt nếu contract cho phép thiếu.

## 8. Provider verification phải có fixture làm lộ lỗi sort/page

Một provider test chỉ có một sản phẩm không thể phát hiện provider bỏ qua sort. Cần fixture được thiết kế để kết quả khác nhau nếu implementation sai.

```text
id   name       price
p-1  Keyboard   200
p-2  Mouse      100
p-3  Monitor    300
```

Với request **sort=price,asc**, thứ tự mong đợi:

```text
p-2 (100)
p-1 (200)
p-3 (300)
```

Nếu provider bỏ qua sort và trả thứ tự insert, test có thể phát hiện mismatch.

Provider state trong Spring Cloud Contract/Pact nên tạo dữ liệu ổn định:

```java
@BeforeEach
void setUpProducts() {
    repository.deleteAll();
    repository.saveAll(List.of(
        new Product("p-1", "Keyboard", 200),
        new Product("p-2", "Mouse", 100),
        new Product("p-3", "Monitor", 300)
    ));
}
```

Đây là mã minh họa; entity constructor và repository phụ thuộc dự án. Trong thực tế, cần transaction/commit semantics phù hợp vì request HTTP có thể chạy ở thread khác. Nếu cleanup chạy trong transaction test chưa commit, application request có thể không nhìn thấy fixture.

Với tie-breaker, fixture cần các bản ghi có cùng timestamp và ID khác nhau. Ví dụ nếu contract yêu cầu **createdAt DESC, id DESC**, thứ tự phải là **p-12, p-10, p-11** khi hai bản ghi đầu có timestamp bằng nhau. Một fixture chỉ có timestamp khác nhau không thể phát hiện provider bỏ tie-breaker.

## 9. Spring Cloud Contract: mô tả request và response pagination

Spring Cloud Contract thường dùng provider-managed DSL để mô tả interaction và sinh provider tests/stubs.

```groovy
Contract.make {
    description "First product page sorted by price ascending"

    request {
        method GET()
        urlPath("/api/products") {
            queryParameters {
                parameter("page", "0")
                parameter("size", "2")
                parameter("sort", "price,asc")
            }
        }
    }

    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body(
            content: [
                [id: "p-2", price: 100],
                [id: "p-1", price: 200]
            ],
            page: [
                number: 0,
                size: 2,
                totalElements: 3,
                totalPages: 2
            ]
        )
    }
}
```

Đây là contract minh họa; syntax chính xác và matcher DSL phải phù hợp Spring Cloud Contract version. Provider verifier sinh test để gửi request và so khớp response theo contract.

**Một response mẫu cố định không tự chứng minh thuật toán sort tổng quát.** Nếu generated test chỉ thiết lập fixture theo một thứ tự tình cờ và provider trả đúng mẫu, cần kiểm tra test base/state setup có tạo dữ liệu đủ phân biệt để lỗi sort lộ ra. Contract cần kết hợp fixture có chủ đích hoặc integration tests bổ sung.

## 10. Thay đổi default sort: breaking dù request không đổi

Một API có default sort:

```text
GET /api/products?page=0&size=20
Default: createdAt DESC
```

Consumer không truyền sort, nhưng UI hiển thị “Sản phẩm mới nhất” và dựa vào default behavior. Provider đổi default thành **name ASC**. Request và response schema vẫn giống, nhưng kết quả có ý nghĩa khác.

Consumer contract có thể mô tả request không có sort parameter và kỳ vọng behavior mặc định. Provider verification chạy interaction này với fixture có thứ tự khác nhau theo createdAt và name, để mismatch bộc lộ.

Lộ trình an toàn:
- Giữ default sort cũ và yêu cầu consumer gửi sort mới tường minh.
- Hoặc thêm query parameter/versioned endpoint để opt-in default mới.
- Chuyển consumer sang behavior mới, publish Pact mới và xác minh provider.
- Chỉ đổi default toàn cục sau khi consumer versions còn hoạt động đã chuyển hoặc chấp nhận semantics mới.

Không đổi default âm thầm chỉ vì provider cho rằng sort là chi tiết nội bộ.

## 11. Thay đổi offset pagination sang cursor pagination

Đây thường là thay đổi lớn vì request và response model khác nhau.

Trước:

```http
GET /api/orders?page=2&size=50
```

Sau:

```http
GET /api/orders?limit=50&cursor=opaque-token
```

Response trước:

```json
{
  "content": [],
  "page": {
    "number": 2,
    "size": 50,
    "totalPages": 10
  }
}
```

Response sau:

```json
{
  "items": [],
  "pageInfo": {
    "nextCursor": null,
    "hasNext": false
  }
}
```

Đây không chỉ là rename query parameter. Consumer có thể phụ thuộc vào khả năng nhảy tới trang bất kỳ, tổng số trang, bookmark URL, retry một trang, cache key và tiến độ tải dữ liệu. Cursor pagination có thể không cung cấp totalPages hoặc random access. Nếu consumer cần các chức năng đó, migration đòi hỏi thay đổi nghiệp vụ phía consumer.

Chiến lược chuyển đổi:
1. **Versioned endpoint:** giữ **/api/v1/orders** cho offset và thêm **/api/v2/orders** cho cursor.
2. **Hỗ trợ song song:** tạm hỗ trợ cả page/size và cursor/limit, nhưng định nghĩa rõ không cho phép gửi cả hai nhóm hoặc ưu tiên nào khi xung đột.
3. **Adapter phía consumer:** duy trì giao diện offset cho consumer cũ, nhưng phải xử lý trung thực giới hạn random access và total count.

Trong cả ba phương án, Pact/Spring Cloud Contract cần mô tả contract cũ và mới trong giai đoạn overlap.

## 12. Thay đổi page size và giới hạn tối đa

Giả sử consumer gửi **size=100**. Provider giảm max size từ 100 xuống 50. Provider có thể trả lỗi 400 khi size vượt giới hạn hoặc âm thầm clamp về 50 và trả metadata **size=50**. Cả hai cách đều có thể làm consumer thay đổi behavior: số request tăng, UI hoặc batch job mất giả định về lượng dữ liệu mỗi lần tải.

Contract cần xác định:
- Giá trị mặc định và tối đa.
- Hành vi với size âm, bằng 0 hoặc quá lớn.
- Metadata phản ánh requested size hay effective size.
- Có warning/header khi clamp không.
- Consumer có thể dựa vào giá trị size response để tiếp tục không.

Matcher integerType chỉ xác nhận size là số nguyên, không tự biểu đạt mọi quan hệ **1 <= size <= 50**. Cần provider tests cho boundary values và negative cases nếu consumer phụ thuộc.

## 13. Multi-sort và quy tắc precedence

API có thể cho phép nhiều sort keys:

```http
GET /api/products?sort=category,asc&sort=price,desc
```

Ý nghĩa:
1. Sắp xếp theo category tăng dần.
2. Trong cùng category, sắp xếp theo price giảm dần.
3. Nếu vẫn bằng nhau, dùng tie-breaker ổn định như id.

Thay đổi precedence thành **price DESC, category ASC** làm kết quả khác dù các field và direction vẫn tồn tại. Contract cần thể hiện cách consumer gửi nhiều sort keys và provider xử lý chúng. Nếu Spring nhận nhiều query params, cần test repeated parameter đúng, tránh vô tình chỉ nhận giá trị cuối.

Provider có thể whitelist sort fields. Request **sort=password,asc** cần bị từ chối hoặc xử lý theo policy rõ ràng. Contract có thể có interaction cho sort hợp lệ và interaction lỗi cho field không hỗ trợ. Không để consumer gửi tên field tùy ý làm lộ thuộc tính nội bộ hoặc tạo query nguy hiểm.

## 14. Null handling, collation và timezone ảnh hưởng thứ tự

Hai provider có thể cùng trả **sort=lastName,asc** nhưng kết quả khác do:
- Null đứng đầu hay cuối.
- So sánh chữ hoa/chữ thường.
- Collation theo locale.
- Dấu tiếng Việt được normalize thế nào.
- Timestamp chuyển timezone hoặc độ chính xác mili/micro/nano.
- Chuỗi có khoảng trắng hoặc Unicode được so sánh ra sao.

Nếu consumer phụ thuộc vào quy tắc chuẩn hóa cụ thể, cần ghi rõ semantics. Ví dụ API sắp xếp tên theo tiếng Việt có thể cần collation phù hợp, không nên dựa vào default database collation khác nhau giữa môi trường.

Consumer thường không cần biết provider dùng PostgreSQL NULLS LAST hay comparator Java. Nhưng nếu nó phụ thuộc null order hoặc collation, contract cần mô tả kết quả quan sát được, không khóa cách provider triển khai nội bộ.

## 15. Empty page, out-of-range và response envelope

Các trường hợp biên dễ bị bỏ qua.

Danh sách rỗng:

```json
{
  "content": [],
  "page": {
    "number": 0,
    "size": 20,
    "totalElements": 0,
    "totalPages": 0
  }
}
```

Một số API có thể trả totalPages=1 dù không có phần tử; điều quan trọng là semantics được xác định nhất quán và consumer hiểu đúng.

Trang vượt phạm vi, ví dụ **page=99** khi chỉ có 4 trang, có thể trả **content=[]** cùng metadata trang 99 hoặc trả lỗi. Không có behavior bắt buộc chung cho mọi API; contract phải chốt điều provider cam kết.

Cursor API khi hết trang có thể trả:

```json
{
  "items": [],
  "pageInfo": {
    "hasNext": false,
    "nextCursor": null
  }
}
```

Nếu consumer phân biệt **nextCursor: null** với field vắng mặt, matcher phải bảo vệ chính xác sự khác biệt đó. Nếu consumer chỉ kiểm tra **hasNext**, đừng tạo dependency không cần thiết vào cách provider serialize null.

## 16. Metadata total count và chi phí truy vấn

**totalElements** có thể tốn chi phí khi dữ liệu lớn. Provider có thể muốn bỏ tổng số chính xác hoặc thay bằng **totalCountEstimate**. Đây là thay đổi semantics, không chỉ schema:
- UI có thể mất số trang cuối.
- Batch consumer có thể dùng total để xác định đã tải hết chưa.
- Analytics có thể so sánh tổng số kết quả.
- Consumer có thể phân biệt không có dữ liệu và chưa tính được tổng.

Nếu cần bỏ total count, nên thêm API/response version hoặc chế độ query tường minh. Có thể giữ field cũ trong giai đoạn chuyển tiếp, hoặc cung cấp **countMode=none|exact|estimate** với semantics rõ. Không đổi giá trị chính xác thành ước lượng mà vẫn giữ tên totalElements nếu consumer hiểu đó là số chính xác.

## 17. Contract cho chuỗi pagination, không chỉ một trang đơn lẻ

Một interaction cho trang đầu có thể xác minh cấu trúc response, nhưng chưa chắc chứng minh consumer tiếp tục đúng.

Với offset pagination:
1. Gọi page 0, size 2.
2. Gọi page 1, size 2.
3. Xác nhận không có bản ghi trùng trong fixture snapshot.
4. Xác nhận thứ tự toàn bộ chuỗi đúng sort.

Với cursor pagination:
1. Gọi request đầu không có cursor.
2. Lấy nextCursor.
3. Gửi nguyên cursor vào request kế tiếp.
4. Xác nhận trang tiếp theo bắt đầu sau sort tuple của trang trước.
5. Khi hasNext=false, không gửi cursor tiếp theo.
6. Kiểm tra cursor invalid/expired theo error contract nếu consumer xử lý.

Pact interactions có thể mô hình hóa từng request/message, nhưng không phải lúc nào một Pact cũng đảm bảo state giữa nhiều interactions giống một session xuyên request. Nếu cần kiểm tra tính chất chuỗi, bổ sung integration test hoặc workflow test có snapshot fixture.

Test chống duplicate/skip nên tải toàn bộ trang từ fixture ổn định và xác nhận:
- Tổng số ID nhận được bằng số ID fixture.
- Mỗi ID xuất hiện đúng một lần.
- Thứ tự toàn bộ ID đúng comparator đã định.
- Trang cuối không báo next page.
- Không có bản ghi ngoài filter.

## 18. Cache key, link và bookmark là dependency thường bị quên

Consumer có thể cache theo:

```text
/products?page=1&size=20&sort=price,asc
```

Nếu provider đổi default sort mà consumer không đưa sort vào URL, cache key không còn phản ánh thứ tự dữ liệu thực tế. Cùng một URL có thể trả dữ liệu với semantics khác sau rollout.

Cursor cũng có thể gắn với sort/filter. Nếu consumer đổi filter nhưng giữ cursor cũ, provider có thể trả lỗi hoặc kết quả không mong đợi. Contract cần xác định cursor có hợp lệ chỉ cho truy vấn gốc hay không.

Một số API trả links:

```json
{
  "links": {
    "self": "/api/products?page=0&size=20",
    "next": "/api/products?page=1&size=20"
  }
}
```

Nếu consumer dùng links thay vì tự tạo query, cấu trúc và ý nghĩa của next là dependency. Đổi next thành nextPage hoặc thay relative URL thành absolute URL có thể ảnh hưởng parser, proxy và security policy.

## 19. Spring MVC: request DTO và sort mapping

Một controller Spring có thể nhận Pageable:

```java
@GetMapping("/api/products")
public Page<ProductResponse> list(
        @PageableDefault(
            size = 20,
            sort = "createdAt",
            direction = Sort.Direction.DESC
        )
        Pageable pageable) {
    return productService.findProducts(pageable)
        .map(ProductResponse::from);
}
```

Đây là ví dụ minh họa Spring Data Web. Behavior thực tế phụ thuộc resolver configuration, sort property mapping và serializer của dự án.

Những điều cần lưu ý:
- Pageable có thể áp dụng mặc định page/size/sort.
- Sort field cần map tới property được phép; không nhất thiết trùng tên cột DB.
- Page serialization có thể thay đổi theo Spring Data/Jackson version hoặc DTO wrapper.
- Không nên để framework-generated serialization mặc định trở thành contract công khai mà không kiểm soát.
- Nếu muốn response ổn định, map Page sang DTO công khai với field rõ ràng.

Ví dụ DTO:

```java
public record ProductPageResponse(
    List<ProductItem> content,
    PageMetadata page,
    List<SortMetadata> sort
) {}

public record PageMetadata(
    int number,
    int size,
    long totalElements,
    int totalPages
) {}

public record SortMetadata(
    String property,
    String direction
) {}
```

DTO làm rõ contract hơn việc trả trực tiếp object nội bộ của Spring Data. Khi nâng framework, provider ít có nguy cơ vô tình thay response envelope do serialization defaults.

### Validate sort fields

Không nên truyền trực tiếp tên sort property tùy ý vào query nếu chưa whitelist. Có thể map public sort key sang domain property:

```java
private static final Map<String, String> SORT_FIELDS = Map.of(
    "name", "normalizedName",
    "price", "priceMinor",
    "createdAt", "createdAt"
);
```

Ví dụ chỉ minh họa mapping; cần validate direction, duplicate sort fields và fallback/error behavior. Public contract nên dùng tên ổn định, không phơi bày tên property persistence nội bộ.

## 20. Tiến hóa contract theo expand-and-migrate

Khi cần thay pagination, tiến hóa theo các bước có thể quan sát:

1. **Khảo sát dependency:** xác định consumer nào dùng page index, total count, default sort, cursor hoặc links.
2. **Định nghĩa contract mới:** request/response shape, boundary values, ordering và error semantics.
3. **Mở rộng provider:** hỗ trợ behavior mới mà vẫn giữ contract cũ.
4. **Công bố và verify:** consumer publish Pact mới; provider verify cả Pact cũ và mới hoặc Spring Cloud Contract giữ các contract versions cần hỗ trợ.
5. **Triển khai provider tương thích:** rollout provider trước nếu nó có thể phục vụ cả consumer cũ và mới.
6. **Chuyển consumer:** từng consumer chuyển sang pagination/sort mới, publish Pact tương ứng và chạy compatibility gate.
7. **Theo dõi versions deployed:** không xóa contract cũ khi consumer version cũ vẫn hoạt động.
8. **Ngừng behavior cũ:** chỉ sau khi consumer được hỗ trợ đã chuyển và deployment records/telemetry xác nhận không còn dependency.

Ví dụ offset sang cursor, giai đoạn đầu provider hỗ trợ cả:

```text
GET /api/v1/orders?page=0&size=50
GET /api/v2/orders?limit=50&cursor=...
```

Consumer A tiếp tục dùng v1. Consumer B chuyển sang v2. Provider verification phải chứng minh cả hai contract đều được đáp ứng trong giai đoạn overlap. Khi consumer A không còn deployed/released theo policy, provider mới có thể ngừng v1.

## 21. Pact Broker và Spring Cloud Contract hỗ trợ tiến hóa ra sao?

### Pact

- Consumer tests tạo Pact cho interaction pagination/sorting.
- Pact Broker lưu Pact theo consumer version/branch.
- Provider verification kiểm tra response API với từng Pact được chọn.
- Provider publish verification result theo provider version.
- can-i-deploy đánh giá candidate với consumer versions đang được ghi nhận ở environment.

Nếu consumer cũ đang deployed yêu cầu page/totalPages, còn consumer mới trên main dùng cursor, provider cần hỗ trợ cả hai hoặc có chiến lược rollout/versioning phù hợp.

### Spring Cloud Contract

- Contract DSL mô tả request/response pagination và sort.
- Contract Verifier sinh provider tests.
- Stub artifacts cho consumer tests có thể được publish với version.
- Consumer dùng Stub Runner để kiểm tra client.
- CI quản lý compatibility giữa contract/stub versions theo chính sách dự án.

Hai công cụ không tự chuyển offset thành cursor hoặc tự biết consumer nào đã bỏ dependency cũ. Nhóm phải định nghĩa contract versions, rollout order và retirement criteria.

## 22. Những thay đổi nên có contract test riêng

| Nhóm | Interaction đề xuất |
|---|---|
| Default behavior | Không gửi sort; xác minh default order |
| Explicit sorting | Gửi một sort key và direction |
| Multi-sort | Gửi nhiều sort keys, kiểm tra precedence |
| Pagination | Trang đầu, trang kế tiếp, page size |
| Empty result | Mảng rỗng và metadata |
| Out of range | Page vượt phạm vi theo behavior đã chốt |
| Invalid page/size | Giá trị âm, 0, quá giới hạn |
| Stable order | Các bản ghi trùng sort key chính |
| Cursor continuation | Gửi next cursor sang request kế tiếp |
| Cursor invalid/expired | Error response nếu consumer xử lý |
| Null/collation | Chỉ khi consumer phụ thuộc semantics này |
| Total count | Chính xác/ước lượng/không cung cấp theo contract |
| Filter + sort | Filter không làm mất hoặc đổi thứ tự ngoài quy tắc |
| Backward compatibility | Behavior cũ trong giai đoạn migration |

Không nhất thiết đưa tất cả vào một Pact. Chia interactions theo dependency thực tế của consumer và giữ provider fixtures độc lập.

## 23. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách phòng tránh |
|---|---|---|
| Chỉ kiểm tra status 200 và schema field | Không phát hiện sort đổi | Fixture phân biệt thứ tự, kiểm tra consumer behavior |
| Sort theo field không duy nhất | Trùng/bỏ bản ghi giữa các trang | Thêm tie-breaker ổn định |
| Đổi default sort âm thầm | Consumer thấy thứ tự khác dù request không đổi | Contract cho default behavior, version/opt-in |
| Chuyển offset sang cursor mà không versioning | Consumer cũ không tạo được request mới | Hỗ trợ song song hoặc versioned endpoint |
| Giả định cursor là page number mã hóa | Consumer tự parse, phụ thuộc implementation | Định nghĩa cursor opaque nếu đó là chủ ý |
| Bỏ total count nhưng giữ tên field cũ | Consumer hiểu sai semantics | Đổi contract rõ hoặc thêm chế độ count |
| Đổi null thành absent | Consumer có thể lỗi khi deserialize/logic | Contract presence/null rõ ràng |
| Chỉ test một trang | Không phát hiện duplicate/skip | Test chuỗi trang/cursor và snapshot fixture |
| Fixture có thứ tự tình cờ giống sort | Sort sai vẫn PASS | Seed dữ liệu có thứ tự ngược hoặc tie values |
| Xóa contract cũ ngay khi main chuyển | Version production cũ bị phá | Theo dõi deployed/released consumers |
| Dùng framework Page trực tiếp làm API contract | Serialization framework đổi ngoài ý muốn | DTO response công khai ổn định |
| Không validate sort field | Query không mong muốn hoặc lộ field nội bộ | Whitelist public sort keys |

## 24. Checklist review thay đổi pagination và sorting

Trước khi merge thay đổi provider:
- [ ] Đã xác định consumer nào dùng page/size, offset/limit hoặc cursor.
- [ ] Đã ghi rõ zero-based/one-based page semantics.
- [ ] Default page size và max size không thay đổi âm thầm.
- [ ] Default sort và direction được bảo vệ bằng test.
- [ ] Thứ tự multi-sort và precedence được xác định.
- [ ] Có tie-breaker để kết quả ổn định khi sort key trùng.
- [ ] Null handling, collation và timestamp precision rõ nếu có dependency.
- [ ] Response envelope, field names và null/absent semantics được giữ hoặc version hóa.
- [ ] totalElements/totalPages giữ đúng ý nghĩa hoặc có migration.
- [ ] Cursor được định nghĩa là opaque/structured và có rules về expiry/filter/sort.
- [ ] Empty page, out-of-range và invalid request có behavior rõ.
- [ ] Consumer Pact test gọi client thật và xác minh request parameters.
- [ ] Provider verification dùng fixture có thể phát hiện sort/pagination sai.
- [ ] Có kiểm thử chuỗi trang nếu cần chống duplicate/skip.
- [ ] Contract cũ vẫn được verify khi consumer cũ còn deployed/released.
- [ ] CI dùng đúng consumer/provider versions và compatibility gate.
- [ ] Chỉ loại bỏ behavior cũ sau khi consumer versions được hỗ trợ đã chuyển.

## 25. Bài tập tình huống

### Tình huống A — Đổi default sort

API trước đây mặc định **createdAt DESC**. Provider đổi thành **name ASC**, không thay response schema. Consumer không gửi sort và hiển thị “mới nhất”.

**Phân tích:** Có thể là breaking về behavior vì consumer phụ thuộc thứ tự mặc định. Cần contract cho request không có sort, fixture có thứ tự khác nhau giữa createdAt và name, và lộ trình chuyển consumer nếu muốn đổi default.

### Tình huống B — Bỏ totalPages

Provider bỏ **totalPages** vì query count tốn chi phí. Consumer dùng nó để hiển thị “Trang 2/8”.

**Phân tích:** Đây là breaking với consumer đó. Có thể thêm chế độ count, endpoint mới hoặc cursor UI; không nên xóa field khi consumer còn dùng.

### Tình huống C — Sort key trùng nhau

Provider sort theo **createdAt DESC**, nhưng nhiều sản phẩm cùng timestamp. Consumer tải hai trang và nhận một sản phẩm lặp.

**Phân tích:** Cần tie-breaker duy nhất như **id DESC** và kiểm tra chuỗi trang với fixture có timestamp trùng. Contract đơn trang chỉ assert status/body type có thể không phát hiện lỗi.

### Tình huống D — Offset chuyển sang cursor

Provider chỉ còn **limit** và **cursor**, bỏ **page** và **totalPages**. Một consumer cũ cần nhảy trực tiếp tới trang thứ 5.

**Phân tích:** Cursor không nhất thiết hỗ trợ random access. Consumer cần thay đổi UI/logic hoặc dùng adapter/versioned endpoint. Phải verify contract cũ trong thời gian consumer cũ còn chạy.

### Tình huống E — Cursor null thành absent

Provider trước trả **nextCursor: null** khi hết trang. Sau tối ưu serializer, field bị bỏ hoàn toàn. Consumer deserialize thành kiểu bắt buộc presence.

**Phân tích:** Có thể breaking dù field là nullable. Pact cần phản ánh đúng dependency về presence/null hoặc consumer cần được sửa để xử lý cả hai theo policy.

### Tình huống F — Page size bị clamp

Consumer yêu cầu **size=100**, provider trả tối đa 50 nhưng metadata **size=50**. Consumer batch job vẫn cho rằng mỗi request lấy 100 phần tử.

**Phân tích:** Phải định nghĩa rõ requested/effective size và kiểm tra consumer dùng metadata thực. Thay giới hạn tối đa có thể ảnh hưởng số request, throughput và timeout.

### Tình huống G — Pact xanh nhưng sort sai

Pact chỉ kiểm tra content là array và price là number. Provider trả danh sách giảm dần dù request yêu cầu tăng dần.

**Phân tích:** Matcher kiểu không thể chứng minh thứ tự. Consumer test cần xác minh hành vi thực; provider test cần fixture phân biệt và assertion thứ tự phù hợp. Nếu cần, bổ sung integration test cho toàn chuỗi pagination.

### Tình huống H — Consumer cũ còn ở release branch

Main đã chuyển sang cursor API, nhưng một bản consumer cũ từ release/1.x vẫn deployed và gọi page/size.

**Phân tích:** Không được xóa offset contract chỉ vì Pact main không còn dùng nó. Phải xét deployed/released versions trong Broker và retire behavior cũ sau khi version cũ không còn được hỗ trợ.

## Kết luận

**Phân trang và thứ tự kết quả là behavior của API, không chỉ là cách hiển thị dữ liệu.** Thay đổi page indexing, page size, total count, cursor, default sort, multi-sort, null order hoặc tie-breaker đều có thể phá vỡ consumer ngay cả khi response vẫn là JSON hợp lệ và status vẫn là 200.

Để tiến hóa an toàn, hãy mô tả rõ semantics trong contract, dùng Pact consumer tests và provider verification hoặc Spring Cloud Contract Verifier, tạo fixture đủ làm lộ lỗi sort/duplicate/skip, và giữ contract cũ trong giai đoạn nhiều consumer versions cùng hoạt động. Chỉ chuyển hoặc loại bỏ pagination/sorting behavior sau khi có bằng chứng từ consumer versions đang được triển khai và CI/CD compatibility gate.

