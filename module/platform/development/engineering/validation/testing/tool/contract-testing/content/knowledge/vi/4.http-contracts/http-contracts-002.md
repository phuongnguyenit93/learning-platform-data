# Query parameter, tham số lặp và quy tắc mã hóa

Một endpoint HTTP có thể giữ nguyên method, path và response JSON, nhưng chỉ cần consumer và provider hiểu khác nhau một query parameter là tích hợp đã có thể hỏng. Ví dụ, consumer tìm kiếm từ khóa `C++` nhưng provider nhận thành `C  ` (chữ C theo sau là hai dấu cách); hoặc consumer gửi `tag=java&tag=spring` nhưng provider chỉ đọc một giá trị `tag`. Unit test của hai bên có thể vẫn xanh nếu mỗi bên giả lập URL theo quy ước riêng.

Trong module `ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING`, chủ đề này thuộc chương **Hợp đồng HTTP**. Mục tiêu là thiết kế chính xác yêu cầu HTTP mà consumer thực sự gửi, mô tả kỳ vọng bằng Pact trong Java/Spring, xác minh provider và liên kết hợp đồng với Pact Broker hoặc quy trình Spring Cloud Contract. Bài học tập trung vào ba vấn đề: **ngữ nghĩa query parameter**, **tham số xuất hiện nhiều lần** và **quy tắc mã hóa/giải mã URI**.

## 1. Query string có ý nghĩa gì trong hợp đồng HTTP?

Xét request:

```http
GET /v1/products/search?q=coffee&tag=java&tag=spring&page=0 HTTP/1.1
Host: catalog.example
Accept: application/json
```

Phần query là chuỗi đứng sau dấu `?` và trước fragment nếu có. Theo cú pháp URI tổng quát, query là một thành phần của URI; cách chia nó thành các cặp `name=value` bởi `&` là **quy ước phổ biến của ứng dụng web**, chứ không tự động xác định ý nghĩa nghiệp vụ của từng key.

Trong ví dụ trên, đa số framework HTTP sẽ biểu diễn:

| Key | Giá trị sau khi phân tích | Nhận xét |
|---|---|---|
| `q` | `coffee` | Một từ khóa |
| `tag` | `["java", "spring"]` | **Hai giá trị** của cùng tên |
| `page` | `0` | Giá trị dạng chuỗi trong HTTP; framework có thể chuyển thành số |

Có ba lớp cần tách rõ khi viết contract test:

1. **Giá trị ý định của consumer**: người dùng tìm `C++`, chọn tag `java` và `spring`.
2. **Biểu diễn trên đường truyền**: URL có thể chứa `q=C%2B%2B&tag=java&tag=spring`.
3. **Giá trị provider nhận sau khi parse**: `q` là `C++`; `tag` là danh sách hai phần tử.

Hợp đồng cần bảo vệ hành vi liên thông giữa ba lớp đó. Việc kiểm tra một chuỗi URL viết tay là chưa đủ nếu mã production sử dụng URI builder hoặc interceptor khác.

## 2. Phân biệt vắng mặt, không có dấu bằng, giá trị rỗng và chữ "null"

Bốn request sau có thể mang ý nghĩa khác nhau:

```http
GET /v1/products/search
GET /v1/products/search?q
GET /v1/products/search?q=
GET /v1/products/search?q=null
```

| Dạng | Ý nghĩa cú pháp | Điều consumer/provider cần thống nhất |
|---|---|---|
| Không có `q` | Query parameter vắng mặt | Dùng mặc định, trả tất cả hay báo lỗi? |
| `?q` | Có tên `q`, không có dấu `=` | Parser có thể coi như giá trị rỗng |
| `?q=` | `q` hiện diện với chuỗi rỗng | Cho phép, từ chối hay coi như vắng mặt? |
| `?q=null` | `q` có **chuỗi ký tự** `null` | Không phải JSON null |

HTTP query string **không có giá trị JSON `null` nguyên thủy**. Một biến Java null được truyền vào URI builder có thể khiến parameter bị bỏ qua hoặc được xử lý theo quy tắc riêng của thư viện. Không được tự giả định nó sẽ thành `q=null`.

Nhiều thư viện và servlet container không giữ sự khác biệt `?q` với `?q=` trong API truy cập parameter mức cao: cả hai có thể được biểu diễn bằng chuỗi rỗng. Nếu hệ thống thực sự yêu cầu phân biệt hai biểu diễn nguyên gốc, cần thỏa thuận rõ cách xử lý query thô và kiểm thử trên HTTP request thực; không chỉ dựa vào `@RequestParam`.

Một rủi ro khác: ở Spring MVC, `@RequestParam(defaultValue = "...")` có thể áp dụng mặc định khi parameter **thiếu hoặc rỗng**. Nếu hai trường hợp mang ý nghĩa nghiệp vụ khác nhau, tránh cấu hình khiến chúng bị gộp mà không có chủ đích.

## 3. Tham số lặp: một tên, nhiều giá trị

Request:

```http
GET /v1/products/search?tag=java&tag=spring
```

có hai cặp query mang tên `tag`. Đây là kiểu **repeated query parameter** hoặc **multi-valued parameter**. Nó khác những biểu diễn sau:

```http
GET /v1/products/search?tag=java,spring
GET /v1/products/search?tag[]=java&tag[]=spring
GET /v1/products/search?tag[0]=java&tag[1]=spring
```

Các cách viết này **không mặc nhiên tương đương**.

| Dạng | Biểu diễn thông thường | Điều phải thỏa thuận |
|---|---|---|
| `tag=java&tag=spring` | Hai lần xuất hiện của key `tag` | Cách giữ đủ giá trị, thứ tự và giá trị trùng |
| `tag=java,spring` | Một key, một chuỗi có dấu phẩy | Có chia CSV hay coi nguyên chuỗi? Escape dấu phẩy ra sao? |
| `tag[]=java&tag[]=spring` | Key `tag[]` lặp lại | Provider có hỗ trợ quy ước bracket không? |
| `tag[0]=java&tag[1]=spring` | Hai key khác nhau | Provider có nhận chỉ số và bảo toàn thứ tự không? |

Khi người dùng chọn nhiều bộ lọc, hãy chọn **một quy ước giao thức** và dùng nhất quán trong client, tài liệu API, hợp đồng và server.

### 3.1. Cách xử lý giá trị trùng

Cần làm rõ `tag=java&tag=java` có nghĩa gì:

- Nếu tag là **tập hợp**, provider có thể gộp thành `java`; thứ tự không quan trọng.
- Nếu parameter mô tả **danh sách có thứ tự**, hai phần tử giống nhau vẫn có thể cần giữ nguyên.
- Nếu một key chỉ cho phép **một giá trị**, hai lần xuất hiện nên được định nghĩa là lỗi, hoặc có quy tắc chọn rõ ràng.

Đừng mặc định framework sẽ lấy “giá trị đầu tiên” hay “giá trị cuối cùng”: cơ chế binding khác nhau có thể cho kết quả khác nhau. Đối với parameter scalar quan trọng như `page` hoặc `sortDirection`, tốt hơn là định nghĩa cách xử lý duplicate thay vì để server tự quyết định.

### 3.2. Thứ tự các key và thứ tự giá trị không giống nhau

Hai URL:

```http
GET /v1/products/search?tag=java&tag=spring&q=test
GET /v1/products/search?q=test&tag=java&tag=spring
```

thường được ứng dụng hiểu tương đương nếu thứ tự **tên key** không có ý nghĩa. Tuy nhiên, nếu provider xử lý `tag` như danh sách ưu tiên, `tag=java&tag=spring` có thể khác `tag=spring&tag=java`.

Một HTTP query có thứ tự ký tự cụ thể, nhưng ngữ nghĩa thứ tự thuộc về **hợp đồng của endpoint**. Khi lựa chọn matcher, hãy giữ ràng buộc thứ tự nơi consumer thật sự cần và tránh khóa vị trí key tùy tiện. Trường hợp URL được ký bằng HMAC, dùng chữ ký hay làm khóa cache, thứ tự và chuẩn hóa query còn có thể ảnh hưởng đến byte-level representation; phải tuân theo quy tắc canonicalization được các bên thống nhất.

## 4. Percent-encoding và form encoding

Query chứa ký tự có thể mang ý nghĩa đặc biệt với URI và với bộ phân tích query, do đó cần mã hóa đúng.

**Percent-encoding** thay byte cần mã hóa bằng `%HH`, trong đó `HH` là hai chữ số thập lục phân. Với Unicode, các ký tự thường được chuyển sang byte UTF-8 trước rồi mã hóa từng byte cần thiết.

| Dữ liệu cần truyền như **giá trị** | Biểu diễn an toàn trong query | Vì sao? |
|---|---|---|
| Dấu cách ` ` | `%20` | Không đưa dấu cách thô vào URI |
| Dấu cộng `+` | `%2B` | Tránh bị bộ giải mã kiểu form coi là dấu cách |
| Ampersand `&` | `%26` | Tránh bị tách thành cặp query mới |
| Dấu bằng `=` | `%3D` | Giữ nó như dữ liệu, không phải phần phân cách key/value |
| Dấu thăng `#` | `%23` | Tránh bắt đầu fragment của URI |
| Dấu phần trăm `%` | `%25` | Tránh bị hiểu là mở đầu chuỗi `%HH` |
| Dấu hỏi `?` | `%3F` | An toàn khi là dữ liệu trong query value |
| Chữ `à` | `%C3%A0` | Byte UTF-8 `C3 A0` |
| Chữ `đ` | `%C4%91` | Byte UTF-8 `C4 91` |

Bảng đưa ra **cách mã hóa an toàn cho dữ liệu động**; nó không khẳng định mọi ký tự trong bảng đều bị cấm ở mọi vị trí của URI. Ví dụ `/` và `?` có thể xuất hiện theo ngữ pháp thành phần query, nhưng mã hóa chúng khi là dữ liệu động thường giảm nguy cơ parser trung gian xử lý sai.

### 4.1. Vì sao `+` dễ gây lỗi?

Theo cú pháp URI tổng quát, dấu `+` có thể là ký tự bình thường trong query. Nhưng khi query được phân tích theo quy ước **`application/x-www-form-urlencoded`**, dấu `+` thường được giải mã thành dấu cách. Vì vậy:

```text
Giá trị mong muốn: C++
Query an toàn:    q=C%2B%2B
Query dễ lỗi:     q=C++
```

Nếu provider dùng parser theo kiểu form, `q=C++` có thể trở thành chuỗi `C  `. Không dựa vào việc dấu `+` “hợp lệ trong URI” để khẳng định giá trị sẽ còn nguyên sau parse. Hãy **percent-encode literal plus thành `%2B`**.

Khi encode theo form, dấu cách thường trở thành `+`; khi mã hóa URI theo hướng percent-encoding thông thường, dấu cách thường là `%20`. Cả hai biểu diễn có thể tương đương **sau khi parser theo form giải mã**. Hợp đồng nên diễn đạt giá trị consumer cần nhận, và chỉ khóa biểu diễn byte nếu giao thức thực sự phụ thuộc vào nó.

Ví dụ từ khóa `C++ & cà phê` có thể gửi như:

```http
GET /v1/products/search?q=C%2B%2B%20%26%20c%C3%A0%20ph%C3%AA
```

Sau parse đúng một lần, `q` phải bằng chính xác `C++ & cà phê`.

### 4.2. Encode đúng một lần

Hai trường hợp thường bị nhầm:

```text
Dữ liệu gốc:  C++
Encode đúng:  C%2B%2B
Encode lặp:   C%252B%252B
```

Ở trường hợp encode lặp, ký tự `%` của chuỗi `%2B` bị mã hóa thành `%25`. Một lần giải mã sẽ thu được `C%2B%2B`, không phải `C++`. Việc tiếp tục decode thêm lần nữa có thể che lỗi hoặc tạo khác biệt nguy hiểm giữa proxy và ứng dụng.

Quy tắc thực hành:

1. Giữ giá trị nghiệp vụ ở dạng chưa mã hóa trong code.
2. Truyền giá trị đó vào API của URI builder được thiết kế để encode **giá trị**.
3. Không nối chuỗi query đã percent-encode vào vị trí mà builder sẽ encode lần nữa.
4. Kiểm thử cả URI gửi đi và giá trị server nhận sau parse.

### 4.3. Encoding không chỉ là vấn đề hiển thị

Hai request sau **khác nhau**:

```http
GET /v1/products/search?q=a%26b
GET /v1/products/search?q=a&b
```

Ở request thứ nhất, giá trị `q` dự kiến là `a&b`. Ở request thứ hai, các parser dạng `name=value` thường coi `q=a` và `b` là hai thành phần query riêng. Vì vậy lỗi mã hóa có thể làm thay đổi **cấu trúc request**, chứ không chỉ làm từ khóa hiển thị sai.

## 5. Xây dựng request an toàn trong Java/Spring

Trong ứng dụng Spring Boot, mã production nên dùng URI builder với dữ liệu đầu vào **chưa encode**. Ví dụ `catalog-search-consumer` cần gửi nhiều tag và một từ khóa chứa dấu cộng.

```java
record SearchSummary(int total) {}

final class CatalogSearchClient {
    private final RestClient http;

    CatalogSearchClient(String baseUrl) {
        DefaultUriBuilderFactory factory =
            new DefaultUriBuilderFactory(baseUrl);

        factory.setEncodingMode(
            DefaultUriBuilderFactory.EncodingMode.TEMPLATE_AND_VALUES
        );

        this.http = RestClient.builder()
            .uriBuilderFactory(factory)
            .build();
    }

    SearchSummary search(String term, List<String> tags) {
        return http.get()
            .uri(builder -> builder
                .path("/v1/products/search")
                .queryParam("tag", tags.toArray())
                .queryParam("q", "{term}")
                .build(Map.of("term", term)))
            .accept(MediaType.APPLICATION_JSON)
            .retrieve()
            .body(SearchSummary.class);
    }
}
```

Ví dụ sử dụng `RestClient` của Spring Framework 6.1+; cần bổ sung import, cấu hình dependency, kiểm tra input và xử lý lỗi theo dự án. Gọi:

```java
client.search("C++", List.of("java", "spring"));
```

Mục đích của đoạn code:

- `.queryParam("tag", tags.toArray())` đưa từng giá trị vào cùng tên `tag` thay vì tự ghép dấu phẩy.
- `.queryParam("q", "{term}")` đặt một **URI template variable**.
- `.build(Map.of("term", term))` cung cấp giá trị gốc `C++`.
- `TEMPLATE_AND_VALUES` trong `DefaultUriBuilderFactory` mã hóa giá trị template variable nghiêm ngặt, bao gồm literal `+` thành `%2B`.

Request trên đường truyền kỳ vọng có ý nghĩa tương đương:

```http
GET /v1/products/search?tag=java&tag=spring&q=C%2B%2B
Accept: application/json
```

Cần chú ý: hành vi encode chi tiết tùy API builder và cấu hình encoding mode. Không phải mọi chỗ truyền trực tiếp `"C++"` vào `queryParam` đều bảo đảm mã hóa dấu cộng theo cách consumer mong muốn, nhất là khi thư viện phân biệt **URI template** và **giá trị được expand**. Trong hợp đồng, hãy dùng chính HTTP client cấu hình thật và kiểm tra kết quả thực.

### 5.1. Khi danh sách tag rỗng

Nếu `tags` là danh sách rỗng, có ít nhất hai quyết định khác nhau:

- **Bỏ parameter `tag`**: không gửi bộ lọc tag.
- **Gửi `tag=`**: tag hiện diện nhưng rỗng, có thể bị server hiểu là một tag rỗng.

Một API tốt phải quy định rõ cách consumer gửi “không chọn tag” và provider phân tích trường hợp đó. Đừng dùng `queryParam("tag")` với không giá trị để tự suy rằng nó tương đương với việc không có `tag`; builder có thể tạo parameter không có dấu bằng tùy cách dùng.

### 5.2. Khi tag tự chứa dấu phẩy hoặc dấu cộng

Ví dụ tag thực sự là `C++` hoặc `data,science`:

```text
tag=C%2B%2B
tag=data%2Cscience
```

Truyền theo repeated parameter có thể tránh nhập nhằng của quy ước CSV, nhưng **chỉ khi cả consumer và provider thực sự chấp nhận repeated parameter**. Nếu endpoint định nghĩa CSV, phải có quy tắc escape rõ ràng cho giá trị chứa dấu phẩy và có test tương ứng.

## 6. Provider Spring MVC cần đọc đủ các giá trị

Một controller Spring MVC có thể nhận nhiều giá trị `tag`:

```java
@RestController
@RequestMapping("/v1/products")
class ProductSearchController {

    @GetMapping("/search")
    SearchSummary search(
            @RequestParam(name = "tag", required = false)
            List<String> tags,
            @RequestParam(name = "q", required = false)
            String query) {

        List<String> effectiveTags =
            tags == null ? List.of() : tags;

        return searchService.search(query, effectiveTags);
    }
}
```

Với binding sang `List<String>`, Spring MVC có thể tập hợp các giá trị của parameter lặp. Tuy nhiên, một số cấu hình conversion còn hỗ trợ **tách một chuỗi bằng dấu phẩy** khi bind collection. Vì thế không nên suy luận từ kiểu `List<String>` rằng provider phân biệt chính xác `tag=java&tag=spring` với `tag=java,spring` trong mọi cấu hình.

Nếu cần quan sát rõ danh sách giá trị gốc đã parse theo từng key, có thể dùng `MultiValueMap`:

```java
@GetMapping("/search/raw")
SearchSummary inspect(
        @RequestParam MultiValueMap<String, String> params) {

    List<String> tags =
        params.getOrDefault("tag", List.of());

    String query = params.getFirst("q");
    return searchService.search(query, tags);
}
```

`MultiValueMap` giúp giữ **nhiều giá trị của cùng một key** ở tầng binding; nó không giữ lại nguyên văn percent-encoding trước khi servlet container giải mã. Muốn kiểm tra byte/chuỗi query gốc, cần test ở tầng HTTP thích hợp.

### 6.1. Test provider ở mức binding

Một bài kiểm tra với MockMvc có thể bảo vệ việc nhận hai giá trị:

```java
@Test
void acceptsTwoTags() throws Exception {
    mockMvc.perform(
            get("/v1/products/search")
                .param("tag", "java", "spring")
                .param("q", "C++"))
        .andExpect(status().isOk());

    verify(searchService).search(
        eq("C++"),
        eq(List.of("java", "spring")));
}
```

Ví dụ giả định service được mock để xác minh tham số đến controller. **MockMvc `.param()` truyền giá trị đã giải mã**; test này hữu ích cho binding, nhưng **không chứng minh** cách dấu `+`, `%2B` hay Unicode đi qua mạng thật. Để kiểm tra percent-encoding, dùng test khởi chạy HTTP server và gọi bằng chính client production hoặc dùng một test capture HTTP request đã gửi.

## 7. Từ mã consumer đến Pact interaction

Trong consumer-driven contract testing, ta viết hợp đồng theo những tham số mà **mã consumer thực sự sử dụng**. Giả sử consumer phụ thuộc vào hai tag và từ khóa `C++`, Pact cần mô tả interaction có request tương ứng.

Ví dụ minh họa Pact JVM/JUnit 5:

```java
@ExtendWith(PactConsumerTestExt.class)
@PactTestFor(providerName = "catalog-service")
class CatalogSearchPactTest {

    @Pact(consumer = "catalog-search-consumer")
    RequestResponsePact searchWithTwoTags(
            PactDslWithProvider pact) {

        return pact
            .given("catalog contains matching products")
            .uponReceiving(
                "a search for C++ with java and spring tags")
            .path("/v1/products/search")
            .method("GET")
            .query("tag=java&tag=spring&q=C%2B%2B")
            .willRespondWith()
            .status(200)
            .headers(Map.of(
                "Content-Type", "application/json"))
            .body(new PactDslJsonBody()
                .integerType("total", 2))
            .toPact();
    }

    @Test
    @PactTestFor(pactMethod = "searchWithTwoTags")
    void searchesWithProductionClient(MockServer server) {
        CatalogSearchClient client =
            new CatalogSearchClient(server.getUrl());

        SearchSummary response = client.search(
            "C++",
            List.of("java", "spring"));

        assertEquals(2, response.total());
    }
}
```

Đây là ví dụ sử dụng DSL dạng `.query(String)` phổ biến trong Pact JVM; cách cấu hình matcher và biểu diễn query trong pact file phụ thuộc phiên bản Pact được dự án sử dụng. Các import, dependency và cấu hình provider state được lược bỏ. Khi triển khai thực tế, cần chạy consumer test với đúng phiên bản thư viện để xác nhận cách DSL xử lý query lặp và percent-encoding.

Điểm thiết kế cần ghi nhớ:

- Consumer test gọi **`CatalogSearchClient.search()` thật**, vì chính nó tạo URI cần bảo vệ.
- Hai lần `tag` được đưa vào kỳ vọng. Không được chuyển vô ý thành một giá trị CSV.
- Dữ liệu nghiệp vụ `C++` có biểu diễn URI an toàn là `C%2B%2B`.
- Kết quả response chỉ mô tả `total` mà consumer test này cần.
- Provider state mô tả dữ liệu cần có trước khi provider verification, không yêu cầu consumer biết cách provider lưu dữ liệu.

### 7.1. Cách nhìn query trong pact specification

Ở các phiên bản Pact specification hỗ trợ cấu trúc query theo từng key, một tương tác có thể được diễn giải ở mức ý tưởng như:

```json
{
  "request": {
    "method": "GET",
    "path": "/v1/products/search",
    "query": {
      "tag": ["java", "spring"],
      "q": ["C++"]
    }
  }
}
```

Đây là **minh họa cấu trúc dữ liệu đã parse**, không phải hướng dẫn sửa pact file được sinh ra bằng tay. Pact specification và pact JVM version có thể khác nhau về cách lưu, parse, matching rule và hiển thị query. Tốt nhất để thư viện sinh pact từ consumer test và dùng provider verification để chứng minh provider đáp ứng cùng kỳ vọng.

### 7.2. Matcher cho query parameter

Chỉ dùng matcher rộng khi consumer thật sự không phụ thuộc vào giá trị chính xác. Ví dụ:

- `page=0`: nếu client luôn gửi trang đầu trong kịch bản này, giá trị `0` là một phần của interaction.
- `q=C++`: dùng giá trị cụ thể để bắt các lỗi encoding thường gặp.
- `tag`: số lượng, giá trị và thứ tự phải phù hợp với hành vi bộ lọc của consumer.
- `requestId`: có thể là giá trị biến đổi theo mỗi lần gọi; nếu nó không ảnh hưởng chức năng, tránh khóa một UUID cố định.

Nếu dùng `regex` để chấp nhận mọi chuỗi cho `q`, hợp đồng có thể bỏ lọt lỗi `C++` bị biến thành `C  `. Vì vậy, trường hợp dành để bảo vệ encoding nên có **assertion giá trị chính xác** hoặc kiểm tra ở tầng HTTP.

## 8. Những biến thể query cần kiểm tra riêng

Một contract test cho “happy path” không đủ để kiểm chứng cách xử lý những ranh giới quan trọng. Hãy thiết kế test matrix dựa trên hành vi thật của consumer.

| ID | Giá trị nghiệp vụ | Query mong muốn | Rủi ro được phát hiện |
|---|---|---|---|
| Q1 | Một tag `java` | `tag=java` | Cấu trúc cơ bản |
| Q2 | Hai tag `java`, `spring` | `tag=java&tag=spring` | Mất giá trị do bind scalar |
| Q3 | Hai tag giống nhau | `tag=java&tag=java` | Tự ý gộp duplicate nếu thứ tự/số lượng có ý nghĩa |
| Q4 | Không có tag | Không gửi `tag` | Phân biệt absence với `tag=` |
| Q5 | Từ khóa `C++` | `q=C%2B%2B` | Dấu cộng bị đổi thành dấu cách |
| Q6 | Từ khóa `a&b` | `q=a%26b` | Dấu `&` bị hiểu thành separator |
| Q7 | Từ khóa `cà phê` | `q=c%C3%A0%20ph%C3%AA` hoặc biến thể form tương đương | UTF-8 và dấu cách |
| Q8 | Từ khóa rỗng | `q=` nếu API cho phép | Rỗng bị đổi thành missing/default |
| Q9 | Từ khóa `100%` | `q=100%25` | Lỗi percent-encoding |
| Q10 | Page `0` | `page=0` | 0 bị bỏ như “falsy” hoặc áp dụng sai default |

Không cần viết đủ mười case nếu hệ thống không sử dụng các giá trị đó. Chỉ đưa vào hợp đồng các kịch bản consumer có phụ thuộc hoặc các trường hợp biên có rủi ro đáng kể. Các trường hợp còn lại có thể được kiểm tra ở mức unit/integration test của URI builder, parser và controller.

### 8.1. Test với cURL để quan sát URL

Khi thử endpoint thực, có thể dùng `curl` với `--data-urlencode`:

```bash
curl -G "http://localhost:8080/v1/products/search" \
  --data-urlencode "tag=java" \
  --data-urlencode "tag=spring" \
  --data-urlencode "q=C++ & cà phê"
```

Mỗi `--data-urlencode` thêm một cặp query; cURL chịu trách nhiệm mã hóa value. Lệnh này hữu ích để khám phá provider nhận các ký tự đặc biệt ra sao. Tuy nhiên, **request của cURL không thay thế contract test gọi client production**: nếu cURL encode đúng nhưng ứng dụng encode sai, lỗi vẫn tồn tại.

## 9. Spring Cloud Contract và bài toán query lặp

Spring Cloud Contract có thể định nghĩa request với query parameter và sinh provider test, cùng stub phục vụ consumer. Với một parameter đơn, contract Groovy có thể mô tả:

```groovy
Contract.make {
    description "Search by keyword"

    request {
        method 'GET'
        urlPath('/v1/products/search') {
            queryParameters {
                parameter 'q': 'C++'
            }
        }
    }

    response {
        status 200
        headers {
            contentType(applicationJson())
        }
        body([total: 2])
    }
}
```

Đây là ví dụ cú pháp mức ý tưởng cần đặt trong dự án Spring Cloud Contract tương ứng để plugin sinh test và stub. Một contract nên được kiểm tra cả request mà provider test so khớp lẫn request mà consumer gửi khi dùng stub.

Với tham số lặp, cần xác minh **version-specific DSL và matcher**: nếu map/query-parameter DSL hoặc công cụ chuyển đổi ghi đè key trùng nhau, hợp đồng có thể vô tình chỉ giữ một `tag`. Không viết hai key `tag` trong một map Groovy rồi giả định chúng sẽ được giữ như hai phần tử. Hãy chọn cấu trúc multi-value mà phiên bản Spring Cloud Contract hỗ trợ, và bổ sung provider HTTP test để xác nhận việc nhận đủ giá trị.

Pact và Spring Cloud Contract có thể khác cách biểu diễn matcher và chia sẻ artifact, nhưng cùng cần thỏa thuận: consumer gửi giá trị gì, provider parse ra sao, bộ lọc phụ thuộc thứ tự hay không và URL được encode theo quy tắc nào.

## 10. Hệ quả của query parameter đối với versioning và CI/CD

Các thay đổi nhỏ trong query cũng có thể là **breaking change**:

| Thay đổi ở provider | Ảnh hưởng có thể xảy ra | Điều cần kiểm tra |
|---|---|---|
| Chỉ nhận `tag=java,spring` thay vì `tag` lặp | Consumer cũ gửi multi-value không còn được hiểu | Provider verification với pact cũ |
| Đổi `page` từ đánh số bắt đầu tại 0 sang 1 | Phân trang lệch hoặc bỏ sót dữ liệu | Query `page=0` và response liên quan |
| Biến `q` thành bắt buộc | Request cũ thiếu `q` bị từ chối | Interaction không có `q` |
| Đổi cách parse dấu `+` | Từ khóa `C++` bị tìm sai | Interaction có `q=C%2B%2B` |
| Chỉ đọc giá trị `tag` đầu tiên | Mất bộ lọc thứ hai | Repeated-parameter verification |
| Đổi quy tắc với `q=` | Consumer cần tìm kiếm rỗng không còn tương thích | Case empty query |

Một pipeline consumer tạo pact từ test của ứng dụng và publish lên Pact Broker cùng phiên bản build. Pipeline provider lấy các pact đang được hỗ trợ, xác minh trên provider thật với dữ liệu được cô lập, rồi publish kết quả. Bước trước deploy có thể dùng `can-i-deploy` để đánh giá tính tương thích của phiên bản sắp triển khai với các phiên bản đang ở môi trường đích.

Điều kiện tiên quyết là **hợp đồng chứa đúng ràng buộc về query**. Pact Broker không thể suy ra một lỗi mất tham số lặp nếu consumer test chưa từng mô tả trường hợp đó.

### 10.1. Hạn chế test đơn lẻ

- **Consumer unit test** kiểm tra mã dựng URI, trường hợp rỗng và dấu đặc biệt.
- **Consumer contract test** tạo request qua client thật đến Pact mock server và sinh hợp đồng.
- **Provider verification** gửi request từ pact đến provider thật và kiểm tra response theo interaction.
- **Provider HTTP integration test** hữu ích khi cần quan sát trực tiếp việc percent-decode, bind multi-value, chuẩn hóa query hoặc bảo toàn thứ tự.
- **E2E test có chọn lọc** phát hiện khác biệt của proxy, API gateway, CDN, service mesh hoặc hệ thống ký URL mà mock/provider local không tái hiện.

Không giao toàn bộ rủi ro encode cho một bài test duy nhất nếu các tầng mạng có thể tự chuẩn hóa URL.

## 11. Những lỗi thiết kế và kiểm thử thường gặp

**Tự nối query bằng string concatenation.** Ví dụ `"/search?q=" + term` có thể để `&`, `#`, `+` thay đổi cấu trúc request. Dùng URI builder với giá trị chưa encode.

**Encode trước rồi lại đưa vào builder.** `C%2B%2B` có thể thành `C%252B%252B`. Chọn đúng một điểm chịu trách nhiệm mã hóa.

**Dùng một map scalar để biểu diễn query lặp.** `Map<String, String>` không thể lưu hai giá trị độc lập cho cùng key. Dùng `MultiValueMap`, list hoặc cấu trúc multi-value mà DSL hỗ trợ.

**Coi CSV và repeated parameter là giống nhau.** `tag=java,spring` chỉ được chia thành hai tag khi API và parser định nghĩa rõ như vậy.

**Tự ý sắp xếp hoặc loại giá trị trùng.** Nếu thứ tự hay số lượng có ý nghĩa, thao tác `sorted()` hoặc `distinct()` trước khi gửi có thể đổi hành vi nghiệp vụ.

**Chỉ assert `200 OK`.** Provider có thể trả 200 nhưng lọc sai khi chỉ đọc tag đầu tiên. Với case quan trọng, phải xác minh dữ liệu phản hồi hoặc luồng nghiệp vụ chứng minh bộ lọc thực sự được áp dụng.

**Bỏ qua query rỗng và vắng mặt.** `q=`, không có `q` và `q=null` cần được xử lý theo đúng quy ước; không giả định chúng cùng nghĩa.

**Kiểm tra chỉ bằng MockMvc `.param()`.** Nó giúp kiểm tra binding, nhưng không chứng minh client encode URL đúng trên đường truyền.

**Dùng matcher quá rộng cho từ khóa chứa dấu cộng.** Nếu matcher chấp nhận mọi string, bài test có thể không thấy `C++` bị giải mã thành dấu cách.

**Khóa thứ tự query key không cần thiết.** Khác biệt vị trí `q` và `tag` trong URL có thể không ảnh hưởng provider. Chỉ ràng buộc thứ tự khi giao thức thật sự yêu cầu, đặc biệt trong danh sách giá trị hoặc quy trình ký request.

## 12. Bài tập thực hành: thiết kế hợp đồng tìm kiếm đơn hàng

Một consumer Spring gọi API:

```http
GET /v1/orders?status=PAID&status=SHIPPED&keyword=R%26D&page=0
```

Yêu cầu nghiệp vụ:

- Lọc các đơn có status `PAID` hoặc `SHIPPED`.
- Tìm từ khóa đúng bằng `R&D`.
- Trang đầu được đánh số `0`.
- Không truyền `status` nghĩa là không lọc trạng thái.
- Nếu một status xuất hiện hai lần, provider loại trùng về mặt lọc nhưng consumer vẫn phải phát request đúng như danh sách nhận được ở adapter.

Hãy trả lời:

1. `status` là scalar, CSV hay repeated parameter?
2. Tại sao `keyword=R&D` là sai nếu muốn tìm chuỗi `R&D`?
3. `page=0` có thể bị mất khi mã consumer kiểm tra `if (page > 0)` không?
4. Nếu `status` rỗng, nên dùng `status=` hay bỏ hẳn key theo quy ước trên?
5. Contract test cần gọi code nào để phát hiện thay đổi của URI builder?
6. Provider verification nên chuẩn bị provider state ra sao để phân biệt lọc theo hai trạng thái với lọc một trạng thái?

**Gợi ý:** `status` là repeated parameter. Ký tự `&` trong từ khóa cần percent-encode thành `%26`; `keyword=R%26D` mới giữ trọn giá trị `R&D`. `page=0` là tham số có ý nghĩa, nên không thể đơn giản bỏ khi bằng 0 nếu đây là quy ước bắt buộc. Danh sách status rỗng phải dẫn đến việc không gửi key. Consumer contract test gọi adapter HTTP thật; provider state nên tạo dữ liệu cho cả `PAID`, `SHIPPED` và một trạng thái khác để chứng minh kết quả lọc.

## 13. Checklist khi chốt hợp đồng query

- [ ] Đã xác định chính xác method, path và từng query key consumer gửi.
- [ ] Đã phân biệt key vắng mặt, key không có dấu bằng, giá trị rỗng và chuỗi `"null"`.
- [ ] Đã quy định tham số có một giá trị hay nhiều giá trị; không làm mất duplicate.
- [ ] Đã xác định thứ tự nhiều giá trị có quan trọng không.
- [ ] Đã thống nhất repeated, CSV hay bracket syntax; không coi chúng mặc nhiên tương đương.
- [ ] Đã kiểm tra dấu `+`, dấu cách, `&`, `=`, `#`, `%` và dữ liệu UTF-8.
- [ ] Đã chỉ định cách mã hóa và tránh double encoding; consumer truyền giá trị thô qua builder phù hợp.
- [ ] Đã gọi client production trong consumer contract test, kiểm tra request và các giá trị đặc biệt.
- [ ] Đã kiểm tra provider parse/bind multi-value và không làm mất giá trị.
- [ ] Đã chọn matcher theo giá trị nghiệp vụ, nhất là trường hợp `C++`, bộ lọc lặp và trang `0`.
- [ ] Đã chuẩn bị dữ liệu provider state độc lập để test kết quả lọc có ý nghĩa.
- [ ] Đã gắn hợp đồng và kết quả verification với phiên bản build trong CI/CD.

Khi thiết kế query contract, phải xem **giá trị nghiệp vụ, biểu diễn URI và kết quả parse** như ba mặt của cùng một giao tiếp. Chỉ khi consumer và provider thống nhất cả tham số lặp lẫn quy tắc mã hóa, Pact hoặc Spring Cloud Contract mới phản ánh chính xác cách hai service tương tác và phát hiện kịp thời những thay đổi có thể phá vỡ tích hợp.
