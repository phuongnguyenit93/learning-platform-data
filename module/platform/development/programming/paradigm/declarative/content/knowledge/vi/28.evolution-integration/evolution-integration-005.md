# Giá trị mặc định mới và nguy cơ làm thay đổi hành vi cũ

Giá trị mặc định (default) giúp một hệ thống khai báo có thể hoạt động khi người dùng không cung cấp mọi thông tin. Một cột SQL có thể có DEFAULT, một trường cấu hình có thể có giá trị khởi tạo, một thuộc tính trong DSL có thể được suy ra, và một API có thể áp dụng page size nếu client bỏ qua tham số.

Default thường được xem là tiện ích nhỏ, nhưng thực tế nó là một phần của hợp đồng ngữ nghĩa. Khi default thay đổi, cùng một đầu vào cũ có thể tạo ra kết quả khác dù không có dòng code nào của người gọi thay đổi. Một lần nâng phiên bản có thể làm truy vấn trả về tập hàng khác, transaction chờ lâu hơn, rule áp dụng rộng hơn hoặc cấu hình bảo mật yếu đi.

Vì vậy, thay đổi default cần được xem như thay đổi hành vi của sản phẩm. Cần xác định ai chịu ảnh hưởng, default được áp dụng ở lớp nào, dữ liệu cũ được diễn giải ra sao, các phiên bản chạy đồng thời tương tác thế nào và có thể quay lui bằng cách nào.

## 1. Default là một phần của hợp đồng

Một thao tác có thể nhận đầu vào gồm nhiều trường tùy chọn. Nếu một trường không được cung cấp, hệ thống phải quyết định ý nghĩa của sự vắng mặt đó.

Ví dụ một API tìm đơn hàng:

~~~http
GET /orders
~~~

Client không truyền page size, sort order hoặc trạng thái lọc. Server có thể tự chọn:

- Page size mặc định là 20.
- Sort mặc định theo createdAt DESC.
- Chỉ lấy đơn hàng thuộc phạm vi tenant hiện tại.

Những quyết định này ảnh hưởng trực tiếp đến kết quả và tài nguyên. Nếu page size đổi từ 20 thành 100, client cũ có thể nhận nhiều dữ liệu hơn, response lớn hơn và truy vấn nặng hơn. Nếu sort đổi từ mới nhất sang cũ nhất, trang đầu tiên có nội dung khác dù request không đổi.

### 1.1. Default khác với giá trị bắt buộc

Một trường bắt buộc yêu cầu caller cung cấp giá trị. Một trường có default cho phép caller bỏ qua và chấp nhận chính sách của hệ thống.

| Khai báo | Khi caller bỏ qua |
|---|---|
| Required | Từ chối hoặc báo lỗi validation |
| Optional, no default | Giữ trạng thái vắng mặt hoặc dùng semantics riêng |
| Optional with default | Áp dụng giá trị mặc định |
| Nullable | Cho phép giá trị null nếu hợp đồng quy định |

Không nên coi optional và nullable là cùng một khái niệm. Một trường có thể được bỏ qua nhưng không cho phép null; hoặc có thể được cung cấp rõ ràng với null để biểu thị xóa giá trị.

### 1.2. Default làm đầu vào trở nên ngầm định

Với cùng một request:

~~~json
{
  "amount": 500000
}
~~~

hai phiên bản server có thể áp dụng hai mức phí khác nhau vì default feeRate thay đổi. Người gọi không gửi trường feeRate, nhưng nó vẫn tham gia vào phép tính.

Khi một giá trị mặc định ảnh hưởng kết quả nghiệp vụ, cần ghi nhận nó như một input có ý nghĩa. Điều này giúp giải thích vì sao cùng một request ở hai thời điểm lại tạo kết quả khác.

## 2. Phân biệt absent, null và explicit value

Một trong những nguyên nhân phổ biến gây lỗi tương thích là gộp ba trạng thái thành một:

1. **Absent:** caller không gửi trường.
2. **Explicit null:** caller gửi trường với giá trị null.
3. **Explicit value:** caller gửi một giá trị cụ thể, kể cả giá trị 0, false hoặc chuỗi rỗng nếu kiểu cho phép.

Ba trạng thái có thể mang ý nghĩa khác nhau.

Ví dụ cấu hình:

| Trạng thái timeout | Ý nghĩa có thể chọn |
|---|---|
| Absent | Dùng default của ứng dụng |
| null | Không hợp lệ hoặc vô hiệu hóa timeout theo hợp đồng |
| 0 | Từ chối ngay, không chờ |
| 5000 | Timeout 5.000 mili giây |

Nếu code dùng phép kiểm tra truthy/falsy hoặc chỉ kiểm tra null không đúng cách, giá trị 0 có thể bị hiểu nhầm là absent và bị thay bằng default.

### 2.1. JSON và PATCH

Với một API cập nhật một phần tài nguyên, absent và null thường cần được phân biệt:

~~~json
{
  "displayName": null
}
~~~

Request có thể mang ý nghĩa xóa displayName. Nếu client bỏ hẳn trường displayName, ý nghĩa có thể là giữ nguyên giá trị hiện tại.

Một DTO Java dùng trường nullable đơn thuần có thể không phân biệt được hai trạng thái này sau khi deserialize. Có thể cần một kiểu biểu diễn presence riêng, JSON Merge Patch semantics hoặc wrapper có cờ isPresent.

Không nên áp dụng default cho mọi trường absent trong PATCH một cách máy móc. Làm vậy có thể ghi đè dữ liệu hiện tại bằng default chỉ vì client không gửi trường.

### 2.2. Giá trị rỗng không nhất thiết là absent

Các giá trị sau có thể là input tường minh:

- 0 cho số lượng hoặc mức phí.
- false cho cờ bật/tắt.
- Chuỗi rỗng cho chuỗi.
- [] cho danh sách rỗng.
- {} cho object rỗng.

Default chỉ nên được áp dụng khi trạng thái vắng mặt được xác định rõ. Tránh dùng phép kiểm tra truthy/falsy như value || defaultValue trong JavaScript nếu 0, false hoặc chuỗi rỗng là giá trị hợp lệ.

## 3. Các lớp có thể áp dụng default

Trong một ứng dụng, default có thể xuất hiện ở nhiều lớp:

~~~text
Client request
     |
     v
API / deserialization default
     |
     v
Application configuration default
     |
     v
Domain model default
     |
     v
Database column default
     |
     v
Runtime / engine default
~~~

Nếu nhiều lớp cùng áp dụng default, cần xác định thứ tự ưu tiên và nguồn sự thật. Một default trong database không nhất thiết được áp dụng nếu ORM gửi giá trị NULL tường minh. Một default trong constructor có thể chạy trước khi dữ liệu được lưu. Một config server có thể override giá trị từ file.

### 3.1. Default tại API boundary

API có thể điền default khi deserialize hoặc validate request. Cách này giúp application service nhận object đã chuẩn hóa, nhưng cần phân biệt request create với update/patch.

Ưu điểm:

- Hợp đồng API rõ nếu default được công bố.
- Client cũ có thể tiếp tục bỏ qua trường mới.
- Validation diễn ra sớm.

Rủi ro:

- Default bị áp dụng trước khi biết ngữ cảnh nghiệp vụ.
- Client không thể biểu đạt absent và null riêng nếu DTO không hỗ trợ presence.
- Thay đổi default ở API có thể ảnh hưởng mọi consumer cùng lúc.

### 3.2. Default trong domain model

Domain model có thể đặt giá trị mặc định cho invariant hoặc chính sách thuộc miền nghiệp vụ.

~~~java
public final class OrderOptions {
    private final boolean giftWrapped;
    private final int priority;

    public OrderOptions(Boolean giftWrapped, Integer priority) {
        this.giftWrapped = giftWrapped != null && giftWrapped;
        this.priority = priority == null ? 3 : priority;
    }
}
~~~

Ví dụ minh họa cách chuẩn hóa đầu vào, nhưng việc gộp null thành false chỉ đúng nếu domain xác định null và absent có cùng ý nghĩa. Nếu caller cần ba trạng thái, constructor phải nhận kiểu biểu diễn presence thay vì Boolean nullable.

Default trong domain có lợi thế là được áp dụng nhất quán qua nhiều adapter. Tuy nhiên, không nên đặt default môi trường như hostname database hoặc timeout triển khai vào domain model.

### 3.3. Default trong database

SQL cho phép khai báo default ở cột:

~~~sql
CREATE TABLE orders (
    id BIGINT PRIMARY KEY,
    status VARCHAR(20) NOT NULL DEFAULT 'PENDING',
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);
~~~

Khi INSERT bỏ qua cột status, database áp dụng default. Nếu INSERT truyền NULL tường minh, default thường không thay thế NULL; ràng buộc NOT NULL có thể làm thao tác thất bại.

~~~sql
INSERT INTO orders (id) VALUES (1001);

INSERT INTO orders (id, status)
VALUES (1002, NULL);
~~~

Hai câu lệnh có ý nghĩa khác nhau. Câu đầu dùng default PENDING; câu sau yêu cầu ghi NULL và sẽ bị NOT NULL từ chối.

Thay đổi DEFAULT của cột thường ảnh hưởng các lần INSERT sau đó khi cột bị bỏ qua. Nó không tự động chuyển mọi hàng cũ sang giá trị mới. Việc thêm cột có default và cách database vật lý hóa giá trị cho hàng cũ phụ thuộc hệ quản trị và phiên bản; migration phải kiểm tra trên engine mục tiêu.

### 3.4. Default trong cấu hình framework

Spring Boot có thể cung cấp default trong file cấu hình:

~~~yaml
checkout:
  timeout: 3s
  maximum-items: 20
~~~

Hoặc trong class cấu hình:

~~~java
@ConfigurationProperties(prefix = "checkout")
public record CheckoutProperties(
    Duration timeout,
    Integer maximumItems
) {
    public CheckoutProperties {
        timeout = timeout == null ? Duration.ofSeconds(3) : timeout;
        maximumItems = maximumItems == null ? 20 : maximumItems;
    }
}
~~~

Ví dụ constructor trên chỉ minh họa cơ chế: giá trị null được chuẩn hóa thành default, còn 0 được giữ nguyên để validation có thể từ chối nếu không hợp lệ. Cách bind này vẫn gộp absent và explicit null; nếu hợp đồng cần phân biệt hai trạng thái, phải dùng kiểu biểu diễn presence hoặc xử lý request trước bước binding thông thường.

Default cấu hình phải được phân biệt với override từ environment, command line, profile hoặc secret store. Giá trị cuối cùng cần có thể truy nguyên nguồn.

## 4. Thứ tự ưu tiên giữa các nguồn default

Một hệ thống có thể nhận giá trị từ:

- Built-in default của ứng dụng.
- File cấu hình chung.
- File cấu hình theo profile.
- Environment variable.
- System property hoặc command-line argument.
- Remote configuration service.
- Request hoặc tenant setting.

Không có một thứ tự ưu tiên phổ quát cho mọi framework. Thứ tự phải được định nghĩa trong hợp đồng và kiểm tra bằng test.

### 4.1. Một ví dụ cấu hình nhiều tầng

Giả sử timeout mặc định trong ứng dụng là 3 giây:

~~~text
Built-in default:      3s
application.yml:       5s
application-prod.yml:  8s
Environment variable:  10s
Command line:          12s
~~~

Nếu framework ưu tiên command line cao hơn các nguồn còn lại, giá trị cuối cùng là 12 giây. Khi vận hành, chỉ nhìn file YAML sẽ không đủ để giải thích giá trị runtime.

### 4.2. Tránh default trùng lặp không đồng nhất

Nếu cùng một trường có default 3 giây trong code, 5 giây trong YAML và 8 giây trong Helm chart, người bảo trì khó biết giá trị nào là hợp đồng thật.

Nên:

- Chọn một nơi làm nguồn mặc định chuẩn.
- Chỉ override ở môi trường có lý do rõ.
- Công bố nguồn và precedence.
- Có test xác minh giá trị cuối trong từng profile quan trọng.
- Log tên nguồn cấu hình nếu framework hỗ trợ, nhưng không log secret.

### 4.3. Default của tenant và người dùng

Tenant có thể override một số chính sách, người dùng có thể override một số tùy chọn cá nhân. Cần xác định ranh giới:

~~~text
Platform default
      |
      v
Tenant policy override
      |
      v
User preference override
      |
      v
Effective value
~~~

Không phải trường nào cũng cho phép override ở mọi tầng. Giới hạn bảo mật, transaction timeout tối đa hoặc data retention có thể là platform policy và không được hạ thấp bởi tenant hoặc người dùng.

## 5. Vì sao thay đổi default có thể phá hành vi cũ?

Một thay đổi default có thể làm thay đổi đầu ra dù source caller không đổi. Một số tình huống thường gặp:

| Default thay đổi | Hành vi có thể đổi |
|---|---|
| Page size 20 → 100 | Tăng dữ liệu trả về, tải database và payload |
| Sort ASC → DESC | Thay đổi bản ghi xuất hiện ở trang đầu |
| Timeout 30s → 5s | Request cũ có thể timeout sớm |
| Retry 1 → 3 | Tăng số lần gọi và nguy cơ lặp side effect |
| Cache TTL 0 → 60s | Dữ liệu có thể cũ trong một khoảng thời gian |
| Status PENDING → DRAFT | Quy trình xử lý đơn hàng thay đổi |
| TLS verification bật → tắt | Giảm mức bảo vệ kết nối |
| Access policy mặc định allow → deny | Consumer cũ có thể mất quyền |
| Rule fallback đổi | Một tập dữ liệu trước đây được chấp nhận có thể bị từ chối |

Default có thể ảnh hưởng cả correctness, hiệu năng, bảo mật và chi phí vận hành.

### 5.1. Thay đổi hành vi mà không thay đổi schema

Một API vẫn nhận cùng JSON, một bảng vẫn có cùng cột, một DSL vẫn parse thành công. Nhưng nếu default mới được áp dụng, ý nghĩa thực thi đã thay đổi.

Đây là lý do chỉ kiểm tra compile, schema compatibility hoặc parser compatibility chưa đủ. Cần kiểm tra behavioral compatibility với các input cũ, đặc biệt là input thiếu trường.

### 5.2. Default mới có thể làm thay đổi side effect

Ví dụ retry mặc định tăng từ 1 lên 3. Với một thao tác đọc, retry có thể chỉ tăng tải. Với thao tác thanh toán hoặc gửi email, retry có thể tạo side effect trùng nếu không có idempotency.

Default của retry, timeout, concurrency hoặc batch size cần được đánh giá cùng semantics của thao tác được thực hiện.

### 5.3. Default bảo mật cần fail closed

Nếu thiếu policy hoặc cấu hình, default allow có thể tạo quyền ngoài dự kiến. Với quyền truy cập, xác thực, TLS verification hoặc tenant isolation, cần chọn hành vi an toàn khi cấu hình thiếu hoặc không hợp lệ.

Tuy vậy, đổi default từ allow sang deny vẫn là breaking change về vận hành. Cần công bố, quan sát consumer bị ảnh hưởng và cung cấp migration path thay vì âm thầm thay đổi trong một bản nâng cấp nhỏ.

## 6. Default tĩnh và default động

Default tĩnh là giá trị cố định, ví dụ page size 20 hoặc status PENDING. Default động được tính tại thời điểm áp dụng, ví dụ thời gian hiện tại, locale, tenant policy hoặc một giá trị ngẫu nhiên.

### 6.1. Default tĩnh

~~~java
int pageSize = request.pageSize() == null
    ? 20
    : request.pageSize();
~~~

Với cùng request và cùng phiên bản chính sách, kết quả chuẩn hóa giống nhau.

### 6.2. Default động

~~~java
Instant effectiveAt = request.effectiveAt() == null
    ? clock.instant()
    : request.effectiveAt();
~~~

Hai lần xử lý cùng request ở hai thời điểm khác nhau có thể có effectiveAt khác nhau. Điều này có thể đúng với nghiệp vụ, nhưng cần ghi nhận giá trị đã áp dụng.

### 6.3. Materialize default khi cần tái lập

Nếu default động ảnh hưởng quyết định lâu dài, hãy tính một lần và lưu giá trị đã áp dụng:

- Lưu effectiveAt vào bản ghi.
- Lưu exchange rate hoặc policy version đã dùng.
- Lưu timezone hoặc locale có ảnh hưởng định dạng.
- Lưu random seed nếu kết quả cần tái lập.
- Lưu default policy version trong audit hoặc event.

Khi đọc lại lịch sử, dùng giá trị đã materialize thay vì tính default mới theo môi trường hiện tại.

### 6.4. Tránh phụ thuộc ngầm vào môi trường

Các giá trị như timezone mặc định của máy, locale của process, encoding hoặc system clock có thể khác giữa laptop, container và production. Nếu chúng ảnh hưởng semantics, cần truyền hoặc cấu hình tường minh.

## 7. Default trong SQL và schema evolution

Database default có thể bảo vệ các writer cũ khi thêm cột mới. Nhưng nó không giải quyết mọi vấn đề tương thích.

### 7.1. Thêm cột có default

Giả sử phiên bản mới cần cột priority:

~~~sql
ALTER TABLE orders
ADD COLUMN priority INTEGER NOT NULL DEFAULT 3;
~~~

Writer cũ không biết cột priority vẫn có thể INSERT nếu database áp dụng default cho cột bị bỏ qua. Điều này giúp schema mở rộng tương thích trong một số rollout.

Tuy nhiên, cần kiểm tra:

- Database có áp dụng default cho INSERT từ writer cũ không?
- ORM có gửi cột priority với NULL tường minh không?
- Dữ liệu cũ được backfill như thế nào?
- Có check constraint hoặc trigger nào ảnh hưởng không?
- Chi phí migration trên bảng lớn là bao nhiêu?

### 7.2. Default của database và application default

Nếu application luôn gửi priority=0, database không có cơ hội áp dụng DEFAULT 3. Nếu application bỏ trường và ORM loại cột khỏi INSERT, database có thể áp dụng default. Hành vi phụ thuộc mapping và câu SQL thực tế.

Nên chọn rõ nơi chịu trách nhiệm:

- Application chịu trách nhiệm chuẩn hóa giá trị trước khi persist; hoặc
- Database chịu trách nhiệm default khi cột bị bỏ qua.

Nếu cần cả hai để bảo vệ nhiều writer, phải giữ cùng semantics và có test tích hợp xác minh.

### 7.3. Thay đổi default không phải backfill

Lệnh thay đổi DEFAULT thường chỉ đổi hành vi insert tương lai:

~~~sql
ALTER TABLE orders
ALTER COLUMN priority SET DEFAULT 5;
~~~

Các hàng đã lưu có thể vẫn mang priority cũ. Nếu muốn dữ liệu cũ cũng chuyển sang 5, cần migration UPDATE có điều kiện và đánh giá tác động nghiệp vụ.

Không nên cập nhật mọi giá trị bằng nhau với default cũ nếu không biết người dùng có chủ ý chọn giá trị đó hay không. Cần phân biệt giá trị được hệ thống gán trước đây với giá trị do người dùng nhập tường minh.

### 7.4. Schema migration theo nhiều giai đoạn

Với hệ thống chạy nhiều phiên bản đồng thời, có thể dùng quy trình expand-migrate-contract:

1. **Expand:** thêm cột hoặc cấu trúc mới theo cách writer cũ vẫn hoạt động.
2. **Deploy compatible code:** phiên bản mới đọc được cả dữ liệu cũ và mới.
3. **Backfill:** chuyển dữ liệu cũ theo batch, có thể chạy lặp an toàn.
4. **Switch behavior:** bật default hoặc logic mới sau khi quan sát đủ.
5. **Contract:** chỉ bỏ cấu trúc cũ khi không còn consumer cũ.

Không thay default và bắt buộc dữ liệu mới trong cùng một bước nếu phiên bản ứng dụng cũ vẫn có thể ghi dữ liệu không phù hợp.

## 8. Default trong DSL và rule engine

DSL thường cho phép bỏ qua một số thuộc tính để mô tả ngắn gọn:

~~~text
rule "high-value-order" {
    when order.total >= 500000
    then requireReview()
}
~~~

Nếu priority, scope hoặc effective date bị bỏ qua, engine phải áp dụng default. Thay đổi default có thể làm rule cũ được ưu tiên khác, chạy trên tập dữ liệu khác hoặc có hiệu lực ở thời điểm khác.

### 8.1. Default ngữ nghĩa của DSL

Ví dụ:

- Thiếu priority → 100.
- Thiếu scope → chỉ áp dụng trong tenant hiện tại.
- Thiếu effective date → bắt đầu khi publish.
- Thiếu action fallback → từ chối hoặc yêu cầu review.

Đây là các quyết định ngữ nghĩa, không chỉ là giá trị khởi tạo object.

### 8.2. Default của grammar khác default của domain

Parser có thể cung cấp default cú pháp như danh sách rỗng khi một phần tùy chọn bị bỏ qua. Domain model có thể có default nghiệp vụ như mức phê duyệt hoặc thời hạn.

Không nên trộn hai loại:

- Grammar default giúp parse cấu trúc.
- Domain default quyết định ý nghĩa nghiệp vụ.

Khi domain policy thay đổi, không nhất thiết phải đổi grammar. Tách riêng giúp migration và versioning rõ hơn.

### 8.3. Version hóa semantics của DSL

Một rule cũ có thể được parse bằng grammar mới nhưng được đánh giá với default mới. Để tránh đổi nghĩa âm thầm, có thể:

- Gắn languageVersion hoặc policyVersion vào rule.
- Giữ default semantics theo version đã tạo.
- Yêu cầu migration tường minh để nâng rule.
- Compile rule thành artifact có metadata version.
- Cung cấp báo cáo khác biệt trước khi publish phiên bản mới.

Ví dụ:

~~~text
ruleVersion: 1
missingPriority: 100
~~~

Nếu version 2 đổi missingPriority thành 50, rule version 1 vẫn giữ ý nghĩa cũ cho đến khi được migrate hoặc re-approve.

## 9. Default trong Java API và thư viện

Một thư viện có thể thêm tham số hoặc đổi default mà không làm source caller cũ mất khả năng biên dịch. Tuy nhiên, runtime behavior vẫn có thể đổi.

### 9.1. Overload và default argument

Java không có default argument theo cú pháp ngôn ngữ. Thư viện thường dùng overload:

~~~java
public Result search(Query query) {
    return search(query, 20);
}

public Result search(Query query, int pageSize) {
    // Execute search.
}
~~~

Nếu phiên bản mới đổi overload đầu thành:

~~~java
public Result search(Query query) {
    return search(query, 100);
}
~~~

caller cũ vẫn biên dịch và chạy, nhưng nhận nhiều kết quả hơn. Đây là thay đổi tương thích ở mức source/binary nhưng không tương thích hành vi.

### 9.2. Builder defaults

Builder có thể cung cấp giá trị mặc định:

~~~java
SearchOptions options = SearchOptions.builder()
    .query("invoice")
    .build();
~~~

Nếu builder thay pageSize mặc định, mọi caller bỏ qua field đó bị ảnh hưởng. Cần công bố default trong API documentation và test compatibility cho builder.

### 9.3. Serialization và deserialization

Thêm một field mới vào JSON hoặc event có thể tương thích cú pháp nếu consumer cũ bỏ qua field lạ. Nhưng consumer mới cần default khi đọc message cũ không có field đó.

Không phải serializer nào cũng tự áp dụng default giống nhau. Cần xác định rõ:

- Field vắng mặt được gán giá trị nào?
- Field null có được chấp nhận không?
- Default có được ghi ngược vào dữ liệu không?
- Default nằm trong annotation, constructor hay custom deserializer?
- Consumer cũ có hiểu giá trị mới không?

Với JSON Schema, keyword default thường là annotation mô tả giá trị gợi ý; validator thông thường không tự sửa instance để điền giá trị đó. Nếu cần materialize default, ứng dụng phải có bước xử lý rõ ràng hoặc dùng công cụ có hành vi bổ sung được xác định.

## 10. Default trong desired state và controller

Trong hệ thống desired state, người dùng mô tả trạng thái mong muốn. Controller so sánh desired state với actual state rồi thực hiện hành động để hội tụ.

Một field bị bỏ qua có thể được API server hoặc controller default trước khi reconciliation:

~~~yaml
spec:
  image: example/orders:1.4
~~~

Nếu trước đây replicas mặc định là 1 và phiên bản mới mặc định là 3, tài nguyên cũ không khai báo replicas có thể thay đổi số instance sau khi được xử lý lại, tùy cơ chế lưu và defaulting của nền tảng.

### 10.1. Defaulting và persisted object

Một hệ thống có thể:

- Lưu nguyên trạng thái người dùng gửi rồi default lúc đọc.
- Default trước khi lưu.
- Default trong controller mỗi lần reconcile.

Ba cách có hành vi nâng cấp khác nhau. Nếu default được materialize vào object đã lưu, thay đổi default trong phiên bản sau có thể không ảnh hưởng object cũ. Nếu default chỉ được áp dụng lúc đọc hoặc reconcile, object cũ có thể đổi hành vi sau nâng cấp.

### 10.2. Idempotent reconciliation

Controller nên hội tụ về cùng desired state khi chạy lặp lại. Nếu default động phụ thuộc thời gian hoặc random được tính lại ở mỗi vòng reconcile, controller có thể liên tục tạo thay đổi.

Hãy materialize giá trị cần ổn định vào spec/status hoặc một nguồn dữ liệu có version. Reconciliation không nên tự sinh default mới ở mỗi lần chạy nếu nghiệp vụ mong muốn giá trị cố định.

### 10.3. API version và conversion

Khi API có nhiều version, conversion layer cần xác định cách biểu diễn trường vắng mặt và default giữa các version. Nếu version cũ hiểu absent là 1 còn version mới hiểu absent là 3, conversion phải bảo toàn ý nghĩa theo hợp đồng hoặc có bước migration rõ.

## 11. Chiến lược thay đổi default an toàn

Thay đổi default nên được triển khai theo từng giai đoạn thay vì đổi ngay trong một lần phát hành.

### 11.1. Xác định tác động trước khi đổi

Lập danh sách:

- Consumer nào bỏ qua trường?
- Bao nhiêu bản ghi cũ không có giá trị?
- Có client hoặc service phiên bản cũ đang chạy không?
- Default có ảnh hưởng side effect hoặc quyền bảo mật không?
- Có dữ liệu được deserialize lại trong tương lai không?
- Có job, event hoặc workflow lưu trạng thái thiếu trường không?

Nếu không biết có bao nhiêu consumer đang dựa vào default cũ, chưa nên giả định thay đổi là an toàn.

### 11.2. Quan sát mức sử dụng default cũ

Có thể instrument để ghi nhận:

- Tỷ lệ request bỏ qua field.
- Tỷ lệ cấu hình dùng built-in default.
- Số rule cũ không khai báo thuộc tính mới.
- Số message thiếu field.
- Số bản ghi được gán default khi đọc.

Không cần ghi toàn bộ payload. Chỉ ghi metadata đủ để đo mức phụ thuộc mà không lộ dữ liệu nhạy cảm.

### 11.3. Introduce, warn, migrate, switch

Một lộ trình có thể là:

1. Thêm khả năng cấu hình default mới nhưng giữ default cũ.
2. Cảnh báo khi consumer bỏ qua trường sắp thay đổi.
3. Cung cấp công cụ hoặc migration để materialize giá trị mong muốn.
4. Cho một nhóm tenant hoặc môi trường opt-in.
5. Theo dõi kết quả và lỗi.
6. Chuyển default chung ở phiên bản đã công bố.
7. Giữ override hoặc rollback path trong thời gian chuyển tiếp.

Với thay đổi bảo mật khẩn cấp, có thể cần chuyển nhanh hơn, nhưng vẫn phải đánh giá ảnh hưởng đến consumer và vận hành.

### 11.4. Feature flag và staged rollout

Feature flag cho phép bật default mới theo tenant, nhóm người dùng hoặc phần trăm traffic. Cần đảm bảo flag được đánh giá nhất quán trong một request/transaction và được audit khi ảnh hưởng quyết định nghiệp vụ.

Không để cùng một bản ghi được tính với hai default khác nhau trong một workflow nếu điều đó làm mất tính nhất quán.

### 11.5. Rollback

Rollback code không nhất thiết khôi phục dữ liệu đã được materialize hoặc side effect đã xảy ra. Trước khi đổi default, xác định:

- Giá trị nào đã được ghi vào database?
- Có thể phân biệt giá trị do default cũ gán với giá trị người dùng chọn không?
- Event đã phát có chứa giá trị hiệu lực chưa?
- Có thể phục hồi policy version cũ không?
- Cần migration ngược hay chỉ đổi cấu hình?

Nếu không thể đảo ngược dữ liệu, hãy dùng rollout có thể dừng và forward-fix thay vì giả định rollback nhị phân luôn an toàn.

## 12. Kiểm thử tương thích khi thay đổi default

Test cần bao phủ trạng thái absent, null và explicit value ở từng ranh giới.

### 12.1. Ma trận input

| Trường hợp | Câu hỏi cần xác minh |
|---|---|
| Field absent | Default nào được áp dụng? |
| Field null | Bị từ chối, giữ null hay dùng default? |
| Giá trị 0 | Có được giữ nguyên không? |
| Giá trị false | Có bị coi là thiếu không? |
| Chuỗi rỗng | Là giá trị hợp lệ hay validation error? |
| Giá trị hợp lệ tường minh | Có override default không? |
| Giá trị ngoài miền | Có fail fast không? |
| Dữ liệu cũ | Có giữ semantics đã cam kết không? |

### 12.2. Golden test và characterization test

Characterization test ghi nhận hành vi hiện tại trước khi thay đổi. Golden test lưu kết quả mong đợi của các input đại diện.

Trước khi đổi default:

1. Chạy test với input cũ không có field.
2. Ghi nhận kết quả và side effect hiện tại.
3. Xác định trường hợp nào cần giữ tương thích.
4. Cập nhật expectation chỉ ở trường hợp đã được phê duyệt.

Không cập nhật hàng loạt snapshot chỉ để test qua nếu chưa đánh giá vì sao kết quả thay đổi.

### 12.3. Test theo phiên bản producer và consumer

Với API, event hoặc file được lưu lâu dài, cần kiểm tra ma trận:

| Producer | Consumer | Trường hợp |
|---|---|---|
| Cũ | Mới | Message thiếu field mới |
| Mới | Cũ | Consumer bỏ qua field mới hoặc không hiểu giá trị |
| Cũ | Cũ | Hành vi hiện tại cần tiếp tục được hỗ trợ |
| Mới | Mới | Default và schema mới |

Đặc biệt kiểm tra message được lưu trữ rồi replay sau khi hệ thống nâng phiên bản. Replay không nên âm thầm áp dụng default mới làm thay đổi quyết định lịch sử.

### 12.4. Test cấu hình cuối cùng

Khởi động application context với từng profile và nguồn override quan trọng. Xác minh effective value, không chỉ đọc một file YAML.

Test cần bao gồm:

- Built-in default.
- File cấu hình chung.
- Profile-specific config.
- Environment variable hoặc system property.
- Test override.
- Giá trị sai hoặc thiếu.

### 12.5. Test migration và database default

Chạy migration trên đúng database engine, sau đó kiểm tra:

- INSERT bỏ qua cột.
- INSERT truyền NULL.
- INSERT truyền giá trị tường minh.
- Hàng cũ trước migration.
- Backfill chỉ tác động hàng dự kiến.
- Writer cũ và writer mới cùng hoạt động trong giai đoạn rollout.

## 13. Theo dõi default đã thực sự áp dụng

Khi xảy ra lỗi, chỉ biết request không có field là chưa đủ. Cần biết hệ thống đã áp dụng default nào.

Có thể ghi metadata trong audit hoặc event:

~~~json
{
  "effectivePageSize": 20,
  "defaultPolicyVersion": "orders-v3",
  "defaultSource": "application-default"
}
~~~

Chỉ lưu các trường cần cho giải thích và tái lập. Không nhất thiết ghi mọi default vào mọi log; ưu tiên các default ảnh hưởng kết quả nghiệp vụ, quyền, tiền, thời gian hoặc side effect.

### 13.1. Explainability

Một hệ thống có thể cung cấp lý do:

~~~text
pageSize = 20
source = application default
policyVersion = orders-v3
callerProvided = false
~~~

Điều này giúp support phân biệt giá trị do client gửi với giá trị hệ thống áp dụng.

### 13.2. Default trong event và lịch sử

Nếu event chỉ lưu input ban đầu mà không lưu giá trị hiệu lực, replay có thể áp dụng default mới và tạo kết quả khác.

Với event cần tái lập, nên lưu:

- Giá trị hiệu lực sau chuẩn hóa.
- Policy/default version.
- Thời điểm áp dụng nếu default động.
- Schema hoặc contract version.

Consumer có thể dùng giá trị đã materialize thay vì tính lại default hiện tại.

## 14. Quy tắc thiết kế default

Một số nguyên tắc giúp default dễ hiểu và an toàn:

1. **Default phải có lý do nghiệp vụ.** Không chọn giá trị chỉ vì tiện cho code.
2. **Default phải được công bố.** API, DSL và cấu hình cần tài liệu hóa hành vi khi field vắng mặt.
3. **Absent và null phải có semantics rõ.** Không suy diễn hai trạng thái là một.
4. **Default nên ổn định và xác định.** Nếu là động, materialize khi cần tái lập.
5. **Không đặt default ở nhiều lớp tùy tiện.** Xác định nguồn sự thật và precedence.
6. **Bảo mật nên fail closed.** Thiếu policy không được tự mở quyền.
7. **Thay đổi default cần versioning hoặc migration.** Đặc biệt với dữ liệu và rule lưu lâu dài.
8. **Kiểm thử consumer cũ.** Source compatibility không chứng minh behavioral compatibility.
9. **Theo dõi giá trị thực tế được áp dụng.** Có thể giải thích và điều tra.
10. **Có kế hoạch rollback hoặc forward-fix.** Đánh giá dữ liệu đã materialize và side effect.

## 15. Những lỗi thường gặp

**Coi thay đổi default là refactor nội bộ.** Caller cũ có thể nhận kết quả khác dù không thay đổi request.

**Gộp absent và null.** API update có thể xóa hoặc ghi đè dữ liệu ngoài ý muốn.

**Dùng truthy/falsy để áp dụng default.** Giá trị 0, false hoặc chuỗi rỗng hợp lệ có thể bị thay thế.

**Đặt default trùng lặp ở code, YAML và database.** Các lớp có thể lệch nhau theo thời gian.

**Cho rằng SQL DEFAULT áp dụng khi INSERT gửi NULL.** Default thường chỉ được dùng khi cột bị bỏ qua hoặc yêu cầu DEFAULT rõ ràng.

**Cho rằng đổi column default cập nhật hàng cũ.** Thay đổi default và backfill là hai thao tác khác nhau.

**Dùng default động mà không lưu kết quả.** Replay hoặc retry có thể tạo kết quả khác.

**Đổi retry hoặc concurrency default mà không xét side effect.** Tăng retry có thể tạo thao tác trùng.

**Đổi default bảo mật mà không có migration.** Có thể khóa consumer cũ hoặc làm phát sinh hành vi vận hành bất ngờ.

**Parse dữ liệu cũ bằng semantics mới.** Rule, event hoặc cấu hình lịch sử có thể đổi nghĩa.

**Chỉ test cấu hình file mà không test effective value.** Environment hoặc command line có thể override giá trị.

**Rollback code nhưng bỏ qua dữ liệu đã materialize.** Hệ thống vẫn có thể giữ hành vi mới sau khi code quay lại.

## 16. Quy trình thay đổi một default

Một quy trình thực tế có thể gồm:

1. Xác định trường, default hiện tại và default dự kiến.
2. Xác định semantics của absent, null và explicit value.
3. Tìm consumer, dữ liệu cũ, rule và message không khai báo trường.
4. Xác định lớp áp dụng default và precedence.
5. Đánh giá ảnh hưởng correctness, performance, security và side effect.
6. Viết characterization test cho hành vi cũ.
7. Thiết kế versioning, migration hoặc opt-in.
8. Triển khai warning và telemetry.
9. Rollout theo giai đoạn và theo dõi kết quả.
10. Materialize giá trị cần tái lập.
11. Chuyển default chung khi consumer đã sẵn sàng.
12. Xác minh rollback hoặc forward-fix.

## 17. Nhìn theo lập trình khai báo

Trong hệ thống khai báo, người gọi mô tả phần họ quan tâm và thường bỏ qua những chi tiết có thể được hệ thống tự suy ra. Default chính là một phần của cơ chế suy ra đó. Nó làm đặc tả ngắn gọn hơn nhưng cũng đưa thêm chính sách ngầm vào quá trình thực thi.

Khi default thay đổi, ý nghĩa của đặc tả thiếu trường có thể thay đổi theo. Do đó, cần coi default là một phần versioned của contract, xác định rõ nơi áp dụng, phân biệt absent với null và explicit value, đồng thời ghi nhận giá trị hiệu lực khi cần tái lập.

Một thay đổi an toàn giữ được hành vi cũ cho consumer chưa migrate, cho phép opt-in hoặc chuyển đổi có kiểm soát, và chỉ loại bỏ default cũ khi đã có bằng chứng rằng dữ liệu cùng consumer đã sẵn sàng.

## 18. Kết luận

Giá trị mặc định mới có thể làm thay đổi hành vi cũ mà không cần thay đổi request, công thức hoặc source của caller. Rủi ro xuất hiện ở mọi lớp: API, domain model, database, framework configuration, DSL, event contract và desired-state controller.

Muốn thay đổi an toàn, phải phân biệt absent, null và explicit value; thống nhất nguồn default và thứ tự override; version hóa semantics khi dữ liệu tồn tại lâu dài; kiểm thử cả producer/consumer cũ; và rollout qua quan sát, migration, opt-in cùng kế hoạch quay lui. Default khi đó vẫn giúp đặc tả gọn gàng mà không trở thành một thay đổi ngầm ngoài dự kiến.
