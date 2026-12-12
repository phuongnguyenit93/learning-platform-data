# Chọn dữ liệu mẫu đại diện cho nhu cầu tích hợp

## Mục tiêu bài học

Trong contract testing, một Pact có thể được viết đúng cú pháp, provider verification có thể PASS, nhưng bằng chứng vẫn yếu nếu **dữ liệu mẫu không đại diện cho những điều consumer thực sự cần**. Một fixture chỉ chứa chuỗi ngắn, giá trị mặc định và một trạng thái duy nhất có thể bỏ sót lỗi về tiền tệ, ngày giờ, quan hệ dữ liệu, trạng thái nghiệp vụ, giá trị rỗng hoặc dữ liệu biên.

Bài học thuộc module **Thực hành tự động hóa kiểm thử hợp đồng trong Java/Spring bằng Pact, Pact Broker và Spring Cloud Contract**. Trọng tâm là chọn dữ liệu mẫu có chủ đích cho các tương tác tích hợp, giữ dữ liệu xác định và dễ cô lập, đồng thời tránh đưa dữ liệu production hoặc dữ liệu giả tạo quá đơn giản vào kiểm thử.

Sau bài này, bạn có thể:

- Xác định dữ liệu nào thực sự đại diện cho nhu cầu tích hợp của consumer.
- Phân biệt **test fixture**, **provider state**, **Pact example** và **matching rule**.
- Chọn giá trị mẫu có ý nghĩa cho kiểu dữ liệu, quy tắc nghiệp vụ và các ranh giới của API.
- Tạo bộ dữ liệu đủ nhỏ để hiểu nhưng đủ đa dạng để phát hiện lỗi tương thích.
- Dùng builder/factory trong Java để tạo fixture nhất quán cho Pact provider tests.
- Cô lập dữ liệu giữa interactions, test cases và CI workers.
- Tránh phụ thuộc dữ liệu production, dữ liệu ngẫu nhiên không kiểm soát hoặc fixture chỉ khớp với mock.
- Kết hợp contract tests với unit, repository và integration tests để kiểm tra cả hình dạng lẫn ý nghĩa dữ liệu.

## 1. Vì sao dữ liệu mẫu quyết định chất lượng contract test?

Giả sử Checkout gọi Pricing để lấy giá một sản phẩm. Một Pact interaction có thể mô tả:

~~~http
GET /api/v1/prices/sku-42 HTTP/1.1
Accept: application/json
~~~

~~~json
{
  "sku": "sku-42",
  "priceMinor": 199000,
  "currency": "VND",
  "available": true
}
~~~

Nếu provider state luôn seed đúng một bản ghi với SKU đơn giản, giá nguyên dương và availability là true, test có thể PASS trong khi provider vẫn có lỗi với những tình huống consumer thật sự gặp:

- Giá bằng 0 cho sản phẩm miễn phí.
- Giá lớn gần giới hạn kiểu số.
- SKU có chữ hoa, dấu gạch nối hoặc độ dài tối đa.
- Sản phẩm không khả dụng.
- Currency khác VND.
- Sản phẩm không tồn tại.
- Giá có thời điểm hiệu lực hoặc chương trình khuyến mãi.
- Dữ liệu có quan hệ với tenant, region hoặc catalog.

Một bộ dữ liệu mẫu tốt không cần mô phỏng toàn bộ production. Nó cần đại diện **đúng các điều kiện và giá trị mà consumer phụ thuộc tại ranh giới tích hợp**.

Dữ liệu quá đơn giản tạo cảm giác an toàn sai. Dữ liệu quá phức tạp khiến test khó hiểu, chậm và dễ phụ thuộc. Mục tiêu là một tập ví dụ **có lý do, xác định, tối thiểu và đủ phân biệt các trường hợp quan trọng**.

## 2. Bốn thành phần liên quan nhưng khác nhau

| Thành phần | Vai trò | Ví dụ |
| --- | --- | --- |
| **Pact example** | Giá trị cụ thể minh họa request/response của interaction | SKU sku-42, price 199000, currency VND |
| **Matching rule** | Quy định verifier chấp nhận giá trị actual như thế nào | priceMinor phải là số nguyên |
| **Provider state** | Đưa provider vào điều kiện để xử lý request | SKU sku-42 tồn tại và có giá 199000 VND |
| **Test fixture** | Dữ liệu/đối tượng được tạo trong test để thiết lập state | PriceEntity lưu trong database test |

Không nên đồng nhất chúng:

- Pact example là dữ liệu consumer dùng để diễn đạt kỳ vọng.
- Matching rule quyết định **độ chặt** của việc so khớp.
- Provider state mô tả điều kiện nghiệp vụ trước interaction.
- Fixture là cách triển khai state trong test.

Ví dụ Pact yêu cầu giá phải là số nguyên, provider state seed giá 199000, và repository fixture tạo entity tương ứng. Nếu fixture seed 199000 nhưng service trả giá 0, provider verification phải phát hiện theo matcher/expectation đã chọn.

### 2.1. Ví dụ và matcher có mục đích khác nhau

Một matcher kiểu số:

~~~java
new PactDslJsonBody()
    .numberType("priceMinor", 199000);
~~~

có ví dụ là 199000, nhưng mục đích chính là yêu cầu giá trị actual thuộc kiểu số được matcher hỗ trợ. Nó **không tự yêu cầu** actual phải đúng bằng 199000.

Nếu consumer phụ thuộc chính xác vào giá trong tình huống test, dùng expectation exact phù hợp:

~~~java
new PactDslJsonBody()
    .numberValue("priceMinor", 199000);
~~~

Tên matcher/API cụ thể phụ thuộc phiên bản Pact JVM DSL. Hãy xác minh DSL đang dùng và ý nghĩa matcher của nó. Điều quan trọng là đừng nhìn example rồi suy ra mức ràng buộc mà matcher không thực hiện.

## 3. Bắt đầu từ nhu cầu tích hợp, không bắt đầu từ fixture đang có

Trước khi tạo dữ liệu, đọc interaction từ góc nhìn consumer:

1. Consumer gửi những input nào?
2. Consumer đọc trường nào trong response?
3. Consumer phụ thuộc vào giá trị cụ thể hay chỉ kiểu/định dạng?
4. Có trạng thái nào làm thay đổi HTTP status hoặc response shape?
5. Dữ liệu có quy tắc liên quan như đơn vị tiền, timezone, tenant hay quyền truy cập?
6. Trường nào có thể vắng mặt, null hoặc mang giá trị biên?
7. Những trường hợp nào consumer cần xử lý khác nhau?

Ví dụ Checkout chỉ hiển thị giá và tiền tệ. Nó không quan tâm Pricing lưu giá trong bảng nào hoặc dùng cache nào. Pact không cần chứa dữ liệu database nội bộ; provider state cần seed đủ dữ liệu để Pricing tạo response phù hợp.

### 3.1. Bản đồ nhu cầu → dữ liệu

| Nhu cầu của Checkout | Dữ liệu mẫu nên có | Bằng chứng cần thu |
| --- | --- | --- |
| Hiển thị đúng SKU | SKU cụ thể, định dạng hợp lệ | Response giữ đúng định danh |
| Hiển thị giá | Số nguyên theo đơn vị nhỏ nhất | Kiểu và/hoặc giá trị đúng |
| Hiển thị tiền tệ | Currency code được hỗ trợ | Đúng mã hoặc format đã thỏa thuận |
| Ẩn sản phẩm hết hàng | Availability false | Field/status thể hiện đúng trạng thái |
| Xử lý SKU không tồn tại | Không có bản ghi | Status/error response phù hợp |
| Hiển thị giá khuyến mãi | Giá gốc, discount và giá cuối | Ngữ nghĩa và quan hệ giá rõ |
| Lọc theo tenant | Bản ghi thuộc tenant cụ thể | Không rò dữ liệu tenant khác |

Bảng này giúp chọn dữ liệu theo **hành vi consumer** thay vì sao chép nguyên database schema của provider.

## 4. Dữ liệu đại diện không đồng nghĩa dữ liệu production

Có ba nguồn dữ liệu thường gặp:

### 4.1. Dữ liệu tổng hợp do test tạo

Ví dụ:

~~~text
sku = sku-42
priceMinor = 199000
currency = VND
available = true
~~~

Đây thường là lựa chọn tốt cho Pact provider states vì:

- Có thể tạo lại ở mọi môi trường.
- Không chứa thông tin cá nhân thật.
- Dễ biết giá trị kỳ vọng.
- Dễ reset sau interaction.
- Có thể tạo các trường hợp biên có chủ đích.

### 4.2. Snapshot đã khử nhận dạng

Có thể cần một tập dữ liệu gần thực tế để kiểm tra mapping phức tạp hoặc quan hệ nhiều bảng. Khi đó phải có quy trình khử nhận dạng, kiểm soát quyền truy cập, giới hạn lưu giữ và rà soát dữ liệu nhạy cảm.

Snapshot production đã khử nhận dạng vẫn có thể chứa thông tin nhạy cảm suy ra được, khóa định danh hoặc tổ hợp thuộc tính có khả năng nhận diện. **Không coi việc đổi tên khách hàng là đã ẩn danh đầy đủ.**

Đối với contract tests thường xuyên, snapshot lớn thường không cần thiết. Ưu tiên fixture nhỏ, tổng hợp, có mục đích rõ.

### 4.3. Dữ liệu ngẫu nhiên

Dữ liệu ngẫu nhiên có thể giúp property-based testing hoặc fuzzing, nhưng không phải mặc định tốt cho Pact interaction cố định.

Nếu dùng random data:

- Seed random generator để có thể tái hiện.
- Ghi seed khi test fail.
- Không để giá trị ngẫu nhiên đi vào Pact publication theo cách làm thay đổi contract mỗi lần build.
- Giữ matching rules phù hợp với biến thiên được chấp nhận.
- Không dùng random identifier khiến provider state và request không còn liên kết với nhau.

**Pact cần interaction ổn định có thể được lưu, publish và verify lại.** Ngẫu nhiên không kiểm soát làm mất tính tái lập.

## 5. Chọn giá trị theo kiểu dữ liệu và ý nghĩa nghiệp vụ

### 5.1. Chuỗi định danh

Đừng luôn dùng abc hoặc 1 cho mọi ID. Hãy chọn chuỗi phản ánh format thực tế:

~~~text
sku-42
order-2026-0042
tenant-hcm-01
partner_acme_01
~~~

Nếu hệ thống cho phép chữ hoa, ký tự gạch dưới hoặc Unicode, cần quyết định consumer có phụ thuộc các dạng đó không. Nếu chỉ một format được hỗ trợ, Pact example và validation nên phản ánh format hợp lệ.

Một bộ dữ liệu có thể gồm:

| Trường hợp | Ví dụ | Mục đích |
| --- | --- | --- |
| ID phổ biến | sku-42 | Luồng thường |
| ID gần độ dài tối đa | sku- cộng chuỗi định danh dài hợp lệ | Giới hạn input |
| ID có chữ hoa | SKU-42 | Kiểm tra quy tắc case sensitivity nếu có |
| ID không tồn tại | sku-missing | Nhánh not found |
| ID sai format | sku 42 | Validation nếu API có contract cho lỗi này |

Không cần đưa tất cả vào cùng một interaction. Mỗi interaction nên đại diện một tình huống có ý nghĩa riêng.

### 5.2. Số tiền và số lượng

Tiền tệ cần thống nhất đơn vị. Ví dụ priceMinor là đơn vị nhỏ nhất theo quy ước của API:

~~~json
{
  "priceMinor": 199000,
  "currency": "VND"
}
~~~

Đừng dùng 1990.00 trong khi contract nói số nguyên minor units. Các lỗi thường gặp:

- Nhầm đơn vị chính với đơn vị nhỏ nhất.
- Dùng floating-point cho tiền.
- Làm tròn ở một tầng nhưng không ở tầng khác.
- Dùng cùng số tiền cho mọi currency dù số chữ số thập phân khác nhau.
- Không test giá bằng 0 hoặc giá gần giới hạn.

Với Java, logic tiền thường nên dùng BigDecimal trong domain/persistence khi cần decimal precision, rồi chuyển đổi sang integer minor units theo quy ước rõ ràng:

~~~java
long toMinorUnits(BigDecimal amount, int scale) {
    return amount.movePointRight(scale).longValueExact();
}
~~~

Đoạn code là minh họa; scale phải theo currency/domain rule, không được mặc định mọi currency đều có cùng số chữ số thập phân.

Bộ dữ liệu nên phản ánh các trường hợp mà consumer cần xử lý:

- Giá dương thông thường.
- Giá bằng 0 nếu nghiệp vụ cho phép.
- Giá khuyến mãi bằng giá gốc.
- Giá khuyến mãi nhỏ hơn giá gốc.
- Giá gần giới hạn cho phép.
- Giá trị không hợp lệ như âm nếu API không chấp nhận.

### 5.3. Ngày giờ và timezone

Ngày giờ là nguồn lỗi phổ biến khi dữ liệu test chỉ dùng ngày không có timezone.

Ví dụ API trả thời điểm ISO-8601:

~~~json
{
  "effectiveAt": "2026-12-12T09:30:00+07:00"
}
~~~

Hãy xác định consumer cần:

- Instant UTC hay local date-time?
- Offset có được giữ không?
- Ngày hết hạn là inclusive hay exclusive?
- Thời điểm đúng ranh giới có còn hiệu lực không?
- Server và consumer có dùng timezone khác nhau không?

Dữ liệu đại diện nên có ít nhất:

- Một thời điểm thông thường.
- Một thời điểm ở offset khác nếu API hỗ trợ.
- Trường hợp ngay trước, đúng tại và ngay sau mốc hiệu lực nếu consumer phân nhánh theo thời gian.
- Trường hợp field bị bỏ trống/null nếu hợp đồng cho phép.

Không dùng now() làm fixture nếu test phụ thuộc chính xác vào giá trị. Thời gian hiện tại làm kết quả thay đổi theo ngày và timezone. Dùng clock cố định hoặc timestamp cố định trong provider state.

### 5.4. Boolean và trạng thái

Một fixture chỉ có available=true không kiểm tra được consumer xử lý false. Hãy tạo các state có ý nghĩa:

| State | Dữ liệu | Kỳ vọng consumer |
| --- | --- | --- |
| Available | available=true | Có thể thêm vào giỏ |
| Unavailable | available=false | Hiển thị không còn hàng |
| Suspended | Status SUSPENDED nếu API có enum này | Không cho giao dịch |
| Unknown status | Giá trị mới chưa biết | Fallback hoặc xử lý an toàn |

Đừng tạo trạng thái không tồn tại trong domain chỉ để tăng coverage. Dữ liệu phải phản ánh hợp đồng và quy tắc thực.

### 5.5. Null, omitted và empty

Ba trường hợp này không đồng nghĩa:

~~~json
{}
~~~

~~~json
{ "description": null }
~~~

~~~json
{ "description": "" }
~~~

Consumer có thể diễn giải:

- Omitted: provider không cung cấp thông tin.
- Null: thông tin được biết là không có hoặc chưa xác định, tùy semantics.
- Empty string: có trường nhưng giá trị rỗng.

Nếu consumer chỉ phụ thuộc vào description khi có nội dung, cần xác định hợp đồng cho cả ba trạng thái. Đừng để fixture builder mặc định biến tất cả thành chuỗi rỗng vì dễ tạo ra một hành vi khác production.

## 6. Dữ liệu có quan hệ: mô hình hóa đúng invariant

Nhiều API response không phải một object độc lập. Một đơn hàng có dòng hàng, địa chỉ, thanh toán và vận chuyển. Fixture phải giữ các quan hệ hợp lệ.

Ví dụ:

~~~json
{
  "orderId": "order-42",
  "currency": "VND",
  "items": [
    {
      "sku": "sku-42",
      "quantity": 2,
      "unitPriceMinor": 199000,
      "lineTotalMinor": 398000
    }
  ],
  "totalMinor": 398000
}
~~~

Các invariant:

- quantity phải dương.
- lineTotalMinor = quantity × unitPriceMinor theo quy tắc làm tròn.
- totalMinor bằng tổng các dòng cộng/trừ điều chỉnh theo domain.
- Currency của các dòng phải phù hợp với currency đơn hàng.
- SKU phải tồn tại trong catalog nếu state yêu cầu sản phẩm hợp lệ.

Một fixture không nhất quán — ví dụ quantity 2, unit price 199000 nhưng line total 1000 — có thể làm provider state phi thực tế. Nó có thể hữu ích cho một test lỗi validation riêng, nhưng không nên là fixture mặc định của luồng thành công.

### 6.1. Dữ liệu quan hệ trong provider state

Nếu Pricing đọc PriceEntity và CatalogEntity, provider state cần tạo quan hệ hợp lệ:

~~~java
@State("sku-42 has a VND price")
void skuHasPrice() {
    CatalogEntity catalog = catalogRepository.save(
        new CatalogEntity("catalog-main", "VND")
    );

    priceRepository.save(
        new PriceEntity(
            "sku-42",
            catalog,
            new BigDecimal("1990.00"),
            true
        )
    );
}
~~~

Đây là code minh họa; entity, constructor và scale phụ thuộc dự án. Điều quan trọng là state tạo đủ dữ liệu để đường xử lý thật hoạt động. Nếu chỉ mock PriceRepository trả một entity không hợp lệ, test có thể bỏ sót constraint hoặc mapping lỗi.

### 6.2. Tạo tập dữ liệu theo scenario

Nên đặt tên state theo điều kiện nghiệp vụ, không theo cách lưu dữ liệu:

Tốt:

~~~text
"sku-42 has an available VND price"
"order-42 contains two valid items"
"customer has no active subscription"
~~~

Kém rõ:

~~~text
"insert row 1"
"table price has three records"
"mock repository returns object"
~~~

Provider state là mô tả **điều kiện ban đầu của interaction**. Chi tiết insert, transaction hoặc mock là triển khai nội bộ của test.

## 7. Chọn tập dữ liệu nhỏ nhưng có độ bao phủ ý nghĩa

Không cần hàng trăm fixture cho mỗi Pact. Hãy phân loại theo **equivalence partitions** và boundary conditions.

Ví dụ cho endpoint đọc giá:

| Nhóm dữ liệu | Ví dụ | Mục tiêu |
| --- | --- | --- |
| Happy path | SKU tồn tại, giá dương, available | Xác minh tương tác chính |
| Giá trị biên hợp lệ | Giá 0 nếu domain cho phép | Bảo vệ xử lý zero |
| Giá trị lớn hợp lệ | Giá gần giới hạn API | Bắt overflow/serialization |
| Không tồn tại | SKU không có bản ghi | Status/error behavior |
| Không khả dụng | SKU tồn tại nhưng disabled | Phân biệt not found và unavailable |
| Sai input | SKU format không hợp lệ | Validation behavior |
| Field optional | Description omitted/null | Optional semantics |
| Locale/currency | VND hoặc currency khác được hỗ trợ | Đơn vị và format |

Mỗi nhóm chỉ cần đủ ví dụ để chứng minh hành vi. Không nên nhân bản mọi tổ hợp của tất cả field nếu chúng không tạo ra nhánh nghiệp vụ mới.

### 7.1. Tránh combinatorial explosion

Giả sử response có:

- 3 currency.
- 4 availability state.
- 5 price boundary.
- 3 description state.
- 4 customer segment.

Tổ hợp toàn phần là 720 trường hợp. Không phải tất cả đều cần Pact interaction riêng.

Chọn theo:

1. Các trường hợp consumer thực sự phân nhánh.
2. Các trường hợp có rủi ro phá vỡ integration cao.
3. Giá trị biên cho kiểu/format.
4. Các cặp field có invariant liên quan.
5. Các trường hợp cần bảo vệ compatibility giữa version cũ và mới.

Phần tổ hợp rộng có thể dùng unit/property-based tests hoặc data-driven tests ở tầng thích hợp. Pact tập trung vào **các tương tác consumer cần provider đáp ứng**.

## 8. Matching rule phải phản ánh ý nghĩa của dữ liệu

Matcher quá lỏng có thể cho phép dữ liệu sai; matcher quá chặt có thể khóa provider vào giá trị fixture không quan trọng.

| Kiểu expectation | Ví dụ | Khi phù hợp |
| --- | --- | --- |
| Exact value | currency = VND | Consumer phụ thuộc giá trị cụ thể trong scenario |
| Type matcher | priceMinor là integer | Consumer chỉ cần kiểu số |
| Regex | SKU theo pattern | Consumer chấp nhận tập format xác định |
| Array matcher | Các phần tử có cấu trúc tương tự | Consumer cần danh sách có schema phần tử |
| Date/time matcher | Timestamp theo format | Consumer phụ thuộc định dạng thời gian |
| Null/optional rule | Field có thể null hoặc vắng mặt theo contract | Semantics optional đã được xác định |

Ví dụ Pact DSL:

~~~java
PactDslJsonBody body = new PactDslJsonBody()
    .stringValue("sku", "sku-42")
    .numberType("priceMinor", 199000)
    .stringValue("currency", "VND")
    .booleanType("available", true);
~~~

Nếu currency là giá trị quan trọng vì consumer dùng để định dạng tiền, exact value VND hợp lý. Nếu consumer xử lý nhiều currency và chỉ cần một mã hợp lệ, có thể mô tả bằng matcher phù hợp hơn, nhưng cần test business/format bổ sung cho tập currency được hỗ trợ.

### 8.1. Ví dụ matcher không đủ mạnh

Nếu dùng:

~~~java
.numberType("totalMinor", 398000)
~~~

provider có thể trả 0 mà vẫn thỏa điều kiện kiểu số. Nếu consumer cần đúng tổng tiền trong scenario này, hãy dùng exact expectation hoặc một test nghiệp vụ riêng xác minh công thức.

Ngược lại, nếu dùng exact priceMinor=199000 trong mọi Pact consumer, một thay đổi giá hợp lệ có thể làm contract thất bại dù consumer chỉ cần một số nguyên. Hãy chọn độ chặt theo **điều consumer thực sự quan tâm**, không theo việc fixture đang có giá nào.

### 8.2. Matcher không kiểm tra quan hệ giữa field một cách tự động

Matcher cho quantity, unitPriceMinor và lineTotalMinor có thể kiểm tra kiểu hoặc giá trị mẫu từng field, nhưng không tự suy ra:

~~~text
lineTotalMinor == quantity * unitPriceMinor
~~~

Invariant này cần unit/business test hoặc một expectation cụ thể cho scenario. Dữ liệu fixture nên nhất quán để provider state đại diện nghiệp vụ, còn logic tính toán cần được kiểm tra ở lớp thích hợp.

## 9. Thiết kế fixture builder trong Java

Một fixture builder tốt giúp tái sử dụng giá trị mặc định có ý nghĩa nhưng vẫn cho phép mỗi test thay đổi đúng phần liên quan.

Ví dụ:

~~~java
public final class PriceFixture {

    private String sku = "sku-42";
    private long priceMinor = 199000L;
    private String currency = "VND";
    private boolean available = true;

    public static PriceFixture standard() {
        return new PriceFixture();
    }

    public PriceFixture withSku(String value) {
        this.sku = value;
        return this;
    }

    public PriceFixture withPrice(long value) {
        this.priceMinor = value;
        return this;
    }

    public PriceFixture withCurrency(String value) {
        this.currency = value;
        return this;
    }

    public PriceFixture unavailable() {
        this.available = false;
        return this;
    }

    public PriceEntity toEntity() {
        return new PriceEntity(
            sku, priceMinor, currency, available
        );
    }
}
~~~

Cách sử dụng:

~~~java
PriceEntity price = PriceFixture.standard()
    .withSku("sku-42")
    .withPrice(199000L)
    .withCurrency("VND")
    .toEntity();

repository.save(price);
~~~

Fixture builder có lợi khi:

- Giá trị mặc định đại diện một happy path hợp lệ.
- Test chỉ override field cần thay đổi.
- Có thể tạo scenario có tên như unavailable, freeProduct hoặc expiredPrice.
- Cấu trúc fixture thay đổi ở một nơi, giảm sao chép.
- Test đọc được ý định nghiệp vụ thay vì hàng loạt constructor arguments.

### 9.1. Không biến builder thành một framework dữ liệu phức tạp

Tránh builder có hàng chục tùy chọn không dùng, logic ngầm tự tạo nhiều bảng hoặc tự động gọi service ngoài. Khi fixture khó hiểu hơn scenario đang test, nó đã đi quá xa.

Một nguyên tắc thực tế:

- Builder tạo object hoặc dữ liệu cần thiết.
- Provider state điều phối setup cho interaction.
- Repository/database test lưu fixture khi cần.
- Cleanup dọn đúng tài nguyên mà setup tạo.
- Test assertion xác nhận kết quả quan sát được.

### 9.2. Tên scenario nên diễn đạt nghiệp vụ

~~~java
@State("sku-42 is available for checkout")
void availableSku() {
    priceFixtureRepository.resetSku("sku-42");
    priceFixtureRepository.save(
        PriceFixture.standard().toEntity()
    );
}

@State("sku-99 exists but is unavailable")
void unavailableSku() {
    priceFixtureRepository.resetSku("sku-99");
    priceFixtureRepository.save(
        PriceFixture.standard()
            .withSku("sku-99")
            .unavailable()
            .toEntity()
    );
}
~~~

Tên state phải khớp chính xác với provider state trong Pact. Các helper repository ở đây là abstraction của dự án, không phải API Pact.

## 10. Tính xác định và tái lập của fixture

Một test contract nên cho kết quả lặp lại khi chạy:

- Trên máy developer.
- Trên CI worker khác.
- Khi retry sau lỗi hạ tầng.
- Khi verifier lấy lại cùng Pact vào ngày khác.

Tránh:

- Dùng ngày giờ hiện tại trực tiếp.
- Dùng random UUID không seed nhưng lại đưa vào exact matcher.
- Dựa vào ID tăng tự động từ database đang có dữ liệu.
- Phụ thuộc thứ tự interaction.
- Đọc một record production hoặc shared staging có thể bị sửa.
- Gọi dịch vụ ngoài để lấy giá trị fixture.
- Chọn dữ liệu dựa trên timezone của máy chạy.

### 10.1. Dùng clock cố định

Ví dụ domain service có thể nhận Clock:

~~~java
@Bean
Clock contractTestClock() {
    return Clock.fixed(
        Instant.parse("2026-12-12T02:30:00Z"),
        ZoneOffset.UTC
    );
}
~~~

Trong ứng dụng thật, clock có thể được cấu hình khác; test profile dùng clock cố định để provider state có hiệu lực nhất quán. Không dùng thời gian thực cho interaction có điều kiện hết hạn nếu kết quả cần deterministic.

### 10.2. Định danh fixture ổn định nhưng không chia sẻ xung đột

SKU sku-42 dễ đọc và tốt cho một database riêng của test. Nếu nhiều CI workers dùng chung database, cùng SKU có thể gây xung đột. Khi đó:

- Dùng database/schema riêng cho từng job.
- Hoặc namespace ID theo run/worker nếu request và state có thể cùng dùng ID đó.
- Dùng transaction/cleanup đúng với thread và connection thực tế.
- Không chỉ đổi ID ở seed mà quên đổi ID trong Pact request.

Đối với Pact artifact đã publish, dữ liệu example trong contract phải ổn định. Provider state có thể ánh xạ state đó sang fixture cô lập trong môi trường verifier.

## 11. Cô lập dữ liệu giữa interactions

Provider verifier có thể chạy nhiều interaction, đôi khi theo thứ tự khác hoặc song song tùy runner/configuration. Một interaction không được phụ thuộc dữ liệu interaction trước.

Ví dụ rủi ro:

~~~text
Interaction A:
  seed sku-42 available

Interaction B:
  expects sku-42 missing
~~~

Nếu cleanup của A thất bại, B có thể nhận 200 thay vì 404. Ngược lại, nếu B xóa dữ liệu dùng chung khi A đang chạy, A có thể fail ngẫu nhiên.

Quy tắc:

1. Mỗi provider state phải tự chuẩn bị đủ dữ liệu.
2. Setup idempotent: chạy nhiều lần vẫn đưa hệ thống về cùng trạng thái.
3. Cleanup chỉ xóa dữ liệu do test tạo.
4. Không dựa vào thứ tự interactions.
5. Tách database/schema hoặc namespace khi chạy song song.
6. Không giả định rollback ở test thread sẽ rollback transaction của HTTP server thread.
7. Reset cache, message stub và external fake cùng với database khi chúng ảnh hưởng response.

### 11.1. Setup trước, cleanup sau

Một helper có thể thể hiện rõ vòng đời:

~~~java
final class ContractPriceFixture {

    private final PriceRepository repository;

    ContractPriceFixture(PriceRepository repository) {
        this.repository = repository;
    }

    void reset(String sku) {
        repository.deleteBySku(sku);
    }

    void seedAvailableVndPrice(String sku, long priceMinor) {
        reset(sku);
        repository.save(
            new PriceEntity(sku, priceMinor, "VND", true)
        );
    }

    void cleanup(String sku) {
        reset(sku);
    }
}
~~~

Provider state:

~~~java
@State("sku-42 has an available VND price")
void seedPrice() {
    fixture.seedAvailableVndPrice("sku-42", 199000L);
}
~~~

Cleanup cần được gọi theo lifecycle mà test framework hỗ trợ, kể cả khi verification fail. Nếu cleanup có thể lỗi, ghi log đủ để phát hiện fixture bị rò; không nuốt lỗi rồi tiếp tục chạy state khác trên dữ liệu không xác định.

## 12. Dữ liệu test và quyền riêng tư

Contract tests thường được chạy ở nhiều nơi: laptop developer, CI runner, môi trường verifier và đôi khi trong hệ thống đối tác. Dữ liệu mẫu cần an toàn để publish hoặc lưu trữ lâu dài cùng Pact.

Không dùng:

- Email, số điện thoại hoặc địa chỉ khách hàng thật.
- Access token, session cookie hoặc API key.
- Số thẻ/thông tin thanh toán thật.
- Địa chỉ nhà hoặc định danh cá nhân có thể nhận diện.
- Dữ liệu có thể tái dựng danh tính sau khi ghép với nguồn công khai.
- Nội dung production log được copy nguyên vẹn vào Pact example.

Dùng dữ liệu tổng hợp có cấu trúc hợp lệ:

~~~json
{
  "customerId": "customer-test-42",
  "email": "checkout-test@example.invalid",
  "displayName": "Test Customer",
  "orderId": "order-test-2026-0042"
}
~~~

Tên miền .invalid được dành cho mục đích không phân giải; không dùng email này để gửi thông điệp thật. Nếu test cần địa chỉ/phone có format, chọn giá trị dành riêng cho test theo quy ước của tổ chức.

**Pact có thể được publish lên Broker và lưu như artifact lâu dài.** Vì vậy mọi ví dụ trong contract cần được xem như dữ liệu có khả năng lan truyền ra ngoài test runner.

## 13. Khi nào dùng fixture tổng hợp, snapshot hay mock?

| Cách tạo dữ liệu | Phù hợp khi | Giới hạn |
| --- | --- | --- |
| Fixture tổng hợp nhỏ | Provider state, happy path, boundary và error scenario | Phải tự duy trì invariant |
| Snapshot đã khử nhận dạng | Mapping phức tạp hoặc cấu trúc gần thực tế | Nặng, cần privacy review và quản lý lifecycle |
| Mock/stub dependency | Cô lập downstream nằm ngoài contract boundary | Không kiểm tra adapter thật nếu mock quá sâu |
| Testcontainers database | Repository, SQL, migration và transaction | Chậm hơn in-memory test |
| Property-based data | Tìm lỗi trong nhiều tổ hợp input | Cần seed/shrinking và không nên làm Pact artifact biến động |
| Static Pact example | Contract phải ổn định và dễ review | Một example không đại diện toàn bộ domain |

Một lựa chọn cân bằng:

- Pact consumer tests dùng example nhỏ, ổn định và matcher phản ánh nhu cầu consumer.
- Provider verification dùng fixture tổng hợp để tạo điều kiện cho implementation thật.
- Repository/integration tests dùng database tương thích production khi persistence có rủi ro.
- Unit/property-based tests kiểm tra nhiều giá trị và invariant.
- Adapter tests dùng WireMock/MockWebServer cho HTTP dependency nếu cần.

## 14. Kết hợp Pact với Spring Cloud Contract

Pact và Spring Cloud Contract đều có thể tham gia vào quy trình kiểm thử hợp đồng trong hệ Java/Spring, nhưng workflow và cách mô tả contract khác nhau.

- Với **Pact**, consumer thường tạo Pact từ interaction mà client cần; provider verification dùng provider state để thiết lập dữ liệu.
- Với **Spring Cloud Contract**, contract DSL có thể mô tả request/response hoặc message interaction và sinh test/stub theo cấu hình dự án.
- Trong cả hai, dữ liệu mẫu cần phản ánh scenario có ý nghĩa và phải được tái tạo ổn định.
- Stub được sinh ra không thay thế provider integration tests nếu mục tiêu là kiểm tra database, mapping hoặc business logic thật.

Một contract Spring Cloud Contract có thể chứa response sample cố định:

~~~groovy
response {
    status OK()
    headers {
        contentType(applicationJson())
    }
    body(
        sku: "sku-42",
        priceMinor: 199000,
        currency: "VND"
    )
}
~~~

Đây là ví dụ DSL rút gọn; cú pháp đầy đủ phụ thuộc phiên bản và loại contract. Dữ liệu 199000 phải được hiểu theo đơn vị tiền đã định nghĩa. Nếu stub chỉ trả dữ liệu này, consumer có thể test cách parse nhưng provider vẫn cần test để chứng minh logic tạo response từ dữ liệu thực.

Không dùng cùng một fixture vì nó có sẵn nếu fixture đó không đại diện nhu cầu consumer. Chia sẻ fixture helper giữa nhiều test suite chỉ hữu ích khi nó làm rõ invariant và không tạo coupling không cần thiết.

## 15. Ví dụ hoàn chỉnh: chọn fixture cho ba interaction

Checkout cần ba hành vi:

1. Đọc giá sản phẩm có sẵn.
2. Đọc SKU không tồn tại.
3. Đọc sản phẩm tồn tại nhưng không khả dụng.

### 15.1. Dữ liệu mẫu

| Scenario | SKU | Price | Currency | Available | Kết quả |
| --- | --- | ---: | --- | --- | --- |
| Available price | sku-42 | 199000 | VND | true | 200 + PriceResponse |
| Missing SKU | sku-missing | — | — | — | 404 + error body |
| Unavailable product | sku-99 | 199000 | VND | false | 200 hoặc status đã quy định |

Đừng mặc định unavailable phải là 404. Nếu API phân biệt “sản phẩm tồn tại nhưng hết hàng” với “không tồn tại”, contract cần giữ đúng semantics đó.

### 15.2. Provider state

~~~java
@State("sku-42 has an available VND price")
void availablePrice() {
    fixture.seedAvailableVndPrice("sku-42", 199000L);
}

@State("sku-missing does not exist")
void missingSku() {
    fixture.reset("sku-missing");
}

@State("sku-99 exists but is unavailable")
void unavailablePrice() {
    fixture.seedUnavailableVndPrice("sku-99", 199000L);
}
~~~

seedUnavailableVndPrice là helper do dự án định nghĩa. Mỗi state có tên mô tả điều kiện, và tự đưa dữ liệu về trạng thái cần thiết.

### 15.3. Consumer Pact interactions

Ví dụ khái niệm:

~~~java
@Pact(consumer = "checkout", provider = "pricing")
RequestResponsePact availablePrice(PactDslWithProvider builder) {
    return builder
        .given("sku-42 has an available VND price")
        .uponReceiving("checkout reads an available price")
        .path("/api/v1/prices/sku-42")
        .method("GET")
        .willRespondWith()
        .status(200)
        .headers(Map.of("Content-Type", "application/json"))
        .body(new PactDslJsonBody()
            .stringValue("sku", "sku-42")
            .numberValue("priceMinor", 199000)
            .stringValue("currency", "VND")
            .booleanValue("available", true))
        .toPact();
}
~~~

Các interaction còn lại mô tả request tương ứng và response/error theo API. Mỗi scenario nên chỉ đưa vào Pact khi consumer có hành vi phụ thuộc hoặc cần bảo vệ tương thích.

### 15.4. Vì sao không gom tất cả vào một Pact body?

Một body có thể chứa nhiều ví dụ không cùng trạng thái, nhưng Pact interaction là một tình huống cụ thể. Tách interactions giúp:

- Provider state dễ hiểu.
- Lỗi verification chỉ ra scenario nào thất bại.
- Matcher đúng với nhu cầu của từng scenario.
- Không tạo response vừa có dữ liệu vừa thể hiện not found.
- Có thể chạy và cô lập fixture độc lập.

## 16. Chẩn đoán khi fixture không đại diện hoặc verification không ổn định

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Pact PASS nhưng lỗi với dữ liệu thật | Fixture chỉ chứa happy path đơn giản | Bổ sung scenario có ý nghĩa và integration tests |
| Provider verification lúc PASS lúc FAIL | Dữ liệu dùng chung hoặc random/time dependency | Fixture deterministic, seed/reset và clock cố định |
| Test fail do unique constraint | ID fixture trùng giữa CI workers | Database/schema riêng hoặc namespace |
| Giá response sai nhưng Pact PASS | Matcher chỉ kiểm tra type | Exact expectation khi consumer phụ thuộc giá; thêm business test |
| Response có null trong production nhưng fixture luôn non-null | Thiếu scenario optional/null | Bổ sung case theo semantics API |
| Provider state không tìm thấy bản ghi | Setup chưa commit hoặc dùng transaction khác | Kiểm tra transaction/thread và persistence |
| State A ảnh hưởng State B | Cleanup thiếu hoặc thứ tự phụ thuộc | Setup idempotent, cleanup theo fixture ownership |
| Snapshot làm Pact khó review | Dữ liệu quá lớn và chứa field không liên quan | Thu nhỏ fixture theo consumer need |
| Test lộ dữ liệu cá nhân | Copy payload production vào example | Thay bằng synthetic data và rà soát artifact |
| Consumer strict với field mới | Chưa kiểm tra unknown-field policy | Test parser/client thật với response mở rộng |
| Enum value mới gây lỗi | Fixture chỉ dùng enum phổ biến | Thêm unknown/fallback scenario nếu consumer cần |
| Timestamp lệch theo timezone | Dùng system clock/local timezone | Clock cố định, ISO-8601 có offset rõ |

## 17. Quy trình chọn dữ liệu mẫu cho một interaction mới

Có thể áp dụng quy trình ngắn sau khi thiết kế Pact:

1. **Viết hành vi consumer:** ghi rõ consumer gửi request gì và đọc trường nào.
2. **Xác định scenario:** happy path, not found, unavailable, optional field hoặc boundary mà consumer cần phân biệt.
3. **Chọn giá trị đại diện:** ID có format thật, số theo đúng đơn vị, timestamp cố định, enum hợp lệ.
4. **Liệt kê invariant:** quan hệ giữa quantity/price/total, currency, tenant, trạng thái hoặc thời gian.
5. **Chọn matcher:** exact khi consumer phụ thuộc giá trị; type/regex khi cần chấp nhận một tập giá trị.
6. **Thiết kế provider state:** mô tả điều kiện nghiệp vụ, không gắn tên state với chi tiết database.
7. **Tạo fixture deterministic:** seed đúng dữ liệu, idempotent và có cleanup.
8. **Chạy consumer test:** đảm bảo Pact được sinh từ client behavior và examples ổn định.
9. **Chạy provider verification:** gọi provider implementation thật qua boundary, không mock chính logic tạo response.
10. **Bổ sung test khác:** unit/business, repository, schema, serialization hoặc adapter khi dữ liệu chạm đến các rủi ro ngoài Pact.
11. **Kiểm tra privacy:** không đưa dữ liệu production hoặc secret vào Pact.
12. **Review khả năng đọc:** người review phải hiểu fixture đại diện điều gì và tại sao matcher có độ chặt đó.

~~~mermaid
flowchart TD
    A["Consumer need"] --> B["Scenario and invariants"]
    B --> C["Representative example values"]
    C --> D["Pact matching rules"]
    C --> E["Provider state + fixture"]
    E --> F["Run real provider verification"]
    D --> F
    F --> G{"Evidence sufficient?"}
    G -- "No" --> H["Add targeted scenario or complementary test"]
    H --> B
    G -- "Yes" --> I["Publish Pact / verification with immutable versions"]
~~~

## 18. Checklist review fixture trước khi merge

### Ý nghĩa dữ liệu

- [ ] Mỗi giá trị mẫu có lý do gắn với một nhu cầu consumer.
- [ ] ID và format giống quy ước API thực tế.
- [ ] Số tiền, đơn vị và currency nhất quán.
- [ ] Timestamp có timezone/offset rõ và không phụ thuộc đồng hồ hiện tại.
- [ ] Null, omitted, empty và default được phân biệt.
- [ ] Enum/status đại diện các nhánh consumer cần xử lý.
- [ ] Quan hệ giữa các entity và các trường tổng hợp giữ invariant.
- [ ] Có trường hợp lỗi/biên khi consumer cần phân biệt.

### Chất lượng fixture

- [ ] Dữ liệu nhỏ, dễ đọc, không có field thừa không cần thiết.
- [ ] Fixture có tên scenario theo ngôn ngữ nghiệp vụ.
- [ ] Setup deterministic và idempotent.
- [ ] Cleanup chỉ xóa dữ liệu do test tạo.
- [ ] Không phụ thuộc thứ tự interactions.
- [ ] Không xung đột giữa CI workers hoặc test chạy song song.
- [ ] Không dùng dữ liệu cá nhân, token hoặc snapshot production chưa được xử lý.

### Pact và provider verification

- [ ] Example không bị nhầm với matcher.
- [ ] Matcher phản ánh điều consumer thật sự phụ thuộc.
- [ ] Provider state tạo điều kiện, không giả lập response hoàn chỉnh.
- [ ] Provider implementation chạy qua boundary cần xác minh.
- [ ] Consumer Pact và provider verification gắn đúng version bất biến.
- [ ] Các invariant nghiệp vụ ngoài matcher có test bổ sung.

## 19. Bài tập thực hành

Bạn cần tạo Pact cho Checkout gọi Pricing:

~~~text
GET /api/v1/prices/{sku}

Response thành công:
  sku
  priceMinor
  currency
  available
~~~

### Phần A — Thiết kế dữ liệu đại diện

1. Chọn một SKU happy path, một SKU không tồn tại và một SKU tồn tại nhưng không khả dụng.
2. Đưa ra giá và currency theo đơn vị đã quy ước.
3. Bổ sung một case giá bằng 0 nếu domain cho phép và một case giá lớn gần giới hạn.
4. Định nghĩa null/omitted behavior cho một trường optional nếu consumer phụ thuộc.
5. Viết invariant cho giá, số lượng, currency và availability.

### Phần B — Pact và provider state

6. Viết interaction cho happy path với matcher đúng mức.
7. Viết interaction not found và unavailable riêng biệt nếu consumer xử lý khác nhau.
8. Tạo provider state theo tên scenario, không theo tên bảng.
9. Dùng fixture builder Java tạo dữ liệu và cleanup idempotent.
10. Chạy provider verification với database test hoặc dependency boundary phù hợp.
11. Cố ý đổi giá trị response hoặc xóa fixture để quan sát matcher phát hiện.

### Phần C — Tính ổn định và an toàn

12. Chạy test hai lần và đảo thứ tự interactions; kết quả phải giống nhau.
13. Chạy song song hai worker hoặc mô phỏng database riêng; không được xung đột fixture.
14. Thay clock hệ thống nhưng giữ clock test cố định; response thời gian vẫn deterministic.
15. Kiểm tra Pact example không chứa dữ liệu cá nhân, token hoặc dữ liệu production.
16. Ghi rõ test nào chứng minh contract, test nào chứng minh business invariant và test nào chứng minh persistence.

**Tiêu chí hoàn thành:** dữ liệu mẫu đại diện rõ nhu cầu consumer, matcher có chủ đích, provider state tái lập được, interactions độc lập và không đưa dữ liệu nhạy cảm vào Pact.

## Tổng kết

**Dữ liệu mẫu tốt bắt đầu từ nhu cầu tích hợp của consumer.** Hãy chọn giá trị có ý nghĩa cho ID, tiền, ngày giờ, trạng thái, nullability và quan hệ dữ liệu; xác định matcher đủ chặt; dùng provider state để tạo điều kiện nghiệp vụ bằng fixture nhỏ, tổng hợp và deterministic. Pact example, matcher, provider state và fixture có vai trò khác nhau, nên cần phối hợp thay vì dùng một mock response để đại diện cho mọi lớp. Kết hợp provider verification với unit, repository, serialization và integration tests giúp phát hiện cả lỗi contract lẫn lỗi dữ liệu mà một interaction happy path đơn giản có thể bỏ sót.
