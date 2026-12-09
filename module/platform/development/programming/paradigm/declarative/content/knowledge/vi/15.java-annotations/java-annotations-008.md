# Khác biệt giữa annotation, cấu hình tệp và API dựng đặc tả

Trong Java, cùng một ý định có thể được mô tả bằng annotation gắn trên mã nguồn, bằng dữ liệu trong file cấu hình hoặc bằng một API dùng để dựng đối tượng đặc tả. Cả ba cách đều có thể mang tính khai báo: người viết nêu metadata, chính sách hoặc cấu trúc mong muốn để framework hay engine diễn giải. Tuy nhiên, chúng khác nhau ở nơi lưu thông tin, thời điểm được đọc, mức độ kiểm tra kiểu, khả năng thay đổi khi chương trình đang chạy và cách kiểm soát nguồn cấu hình.

Annotation phù hợp với metadata gắn chặt vào một phần tử chương trình như class, method, field hoặc parameter. File cấu hình phù hợp với dữ liệu cần thay đổi theo môi trường hoặc triển khai mà không sửa mã. API dựng đặc tả phù hợp khi cấu trúc cần được tạo bằng logic Java, kết hợp từ nhiều nguồn hoặc phụ thuộc vào dữ liệu chỉ biết lúc chạy.

Không có một cách nào luôn tốt hơn. Một hệ thống thường kết hợp cả ba: annotation mô tả điểm tích hợp và metadata ổn định; file cấu hình cung cấp giá trị theo môi trường; API chuyển dữ liệu đã kiểm tra thành đặc tả runtime mà engine có thể thực thi.

## 1. Ba cách mô tả cùng một ý định

Giả sử một dịch vụ cần chính sách retry khi gọi dịch vụ thanh toán: thử tối đa ba lần, chờ 200 mili giây giữa các lần thử và chỉ retry một số lỗi tạm thời.

### Dùng annotation

```java
@Retry(maxAttempts = 3, delayMillis = 200)
public Receipt charge(PaymentCommand command) {
    // Gọi dịch vụ thanh toán
    return paymentGateway.charge(command);
}
```

Annotation gắn chính sách vào method cụ thể. Framework có thể đọc metadata này qua reflection, interceptor hoặc cơ chế xử lý annotation khác rồi áp dụng retry khi method được gọi.

### Dùng file cấu hình

```yaml
payment:
  retry:
    maxAttempts: 3
    delay: 200ms
    retryableErrors:
      - TEMPORARY_UNAVAILABLE
      - RATE_LIMITED
```

File mô tả chính sách theo dữ liệu. Ứng dụng bind nó vào một object cấu hình có kiểu; giá trị có thể thay đổi giữa môi trường dev, staging và production mà không sửa method Java.

### Dùng API dựng đặc tả

```java
RetryPolicy policy = RetryPolicy.builder()
    .maxAttempts(3)
    .delay(Duration.ofMillis(200))
    .retryOn(Set.of(
        PaymentError.TEMPORARY_UNAVAILABLE,
        PaymentError.RATE_LIMITED))
    .build();
```

API builder tạo một object đặc tả trong Java. Ứng dụng có thể tạo policy theo tenant, theo loại giao dịch hoặc dựa trên kết quả đọc từ dịch vụ cấu hình. `RetryPolicy` và builder trong ví dụ là API minh họa, không phải lớp có sẵn trong JDK.

Ba cách trên biểu diễn một chính sách gần giống nhau, nhưng nơi lưu và vòng đời của thông tin khác nhau. Annotation gắn với method; file là dữ liệu bên ngoài; API tạo object runtime có thể được truyền cho engine.

## 2. Annotation là metadata gắn với phần tử chương trình

Annotation trong Java là một dạng metadata có cấu trúc. Annotation có thể được đặt trên declaration hoặc type use theo `@Target`; thời gian tồn tại của metadata được quy định bởi `@Retention`.

Ví dụ định nghĩa annotation:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Target(ElementType.METHOD)
@Retention(RetentionPolicy.RUNTIME)
public @interface Retry {
    int maxAttempts() default 3;
    long delayMillis() default 200;
}
```

Annotation khai báo tên và kiểu của các phần tử metadata. Giá trị annotation phải tuân theo giới hạn của Java annotation: primitive, `String`, `Class`, enum, annotation hoặc mảng của các kiểu được phép; giá trị mặc định phải là biểu thức hằng hợp lệ. Không thể truyền trực tiếp một object `Duration`, một service hoặc một lambda tùy ý vào annotation.

### Annotation mô tả quan hệ với mã nguồn

Vị trí đặt annotation mang ý nghĩa: method nào được retry, field nào cần validation, class nào là controller hoặc parameter nào được inject. Điều này làm metadata dễ tìm ngay cạnh phần tử mà nó mô tả.

### Annotation không tự thực thi

Annotation không tự gọi interceptor, không tự mở transaction và không tự validate object. Cần có thành phần đọc metadata và định nghĩa hành vi tương ứng: annotation processor, framework scanner, reflection-based engine, proxy hoặc code được sinh trong build.

Nếu một method có `@Retry` nhưng ứng dụng không cài framework hiểu annotation đó, lời gọi method vẫn chạy như Java thông thường. Annotation chỉ trở thành hợp đồng có tác dụng khi có bộ thực thi hỗ trợ nó.

## 3. Retention quyết định metadata tồn tại đến đâu

`@Retention` xác định thời gian lưu annotation:

| Retention | Metadata tồn tại ở đâu | Trường hợp thường gặp |
|---|---|---|
| `SOURCE` | Chỉ trong mã nguồn; không được giữ trong file class | Annotation dành cho compiler hoặc annotation processor |
| `CLASS` | Được ghi vào bytecode nhưng không bắt buộc có sẵn qua reflection runtime | Metadata phục vụ công cụ hoặc xử lý bytecode |
| `RUNTIME` | Có thể được đọc bằng reflection khi chương trình chạy | Framework cần quét annotation lúc khởi động hoặc runtime |

Nếu framework cần gọi `method.getAnnotation(Retry.class)`, annotation phải có retention `RUNTIME`. Nếu chỉ cần annotation processor xử lý lúc compile, `SOURCE` có thể đủ. Chọn retention cao hơn không làm annotation tự có thêm hành vi; nó chỉ thay đổi khả năng quan sát metadata ở các giai đoạn.

`@Target` cũng quan trọng: nó giới hạn annotation có thể đặt ở đâu, ví dụ `TYPE`, `FIELD`, `METHOD`, `PARAMETER`, `CONSTRUCTOR`, `TYPE_USE` hoặc các vị trí khác. Thiết kế target hẹp giúp tránh dùng metadata sai ngữ cảnh.

## 4. Annotation processor và framework runtime là hai bộ thực thi khác nhau

Annotation có thể được đọc ở build time hoặc runtime.

**Annotation processor** chạy trong quá trình biên dịch. Nó đọc các annotation và thông tin kiểu, có thể kiểm tra quy tắc, phát sinh source code hoặc báo lỗi compile. Ví dụ, processor có thể phát hiện một declaration thiếu metadata bắt buộc và dừng build.

**Runtime framework** đọc annotation khi ứng dụng khởi động hoặc khi xử lý một yêu cầu. Nó có thể đăng ký route, tạo dependency graph, tạo proxy, gọi validation hoặc áp dụng interceptor.

Hai cách này khác nhau về thời điểm và quyền hạn. Processor không cần annotation tồn tại ở runtime nếu đã hoàn thành công việc khi build. Runtime scanner cần metadata còn hiện diện trong bytecode. Một framework có thể kết hợp cả hai, ví dụ processor sinh metadata tĩnh để runtime khởi động nhanh hơn.

Không nên nhầm annotation với annotation processor. Annotation là dữ liệu; processor là chương trình xử lý dữ liệu đó.

## 5. File cấu hình là dữ liệu bên ngoài mã nguồn

File cấu hình thường dùng YAML, JSON, properties, TOML hoặc định dạng riêng. Nó lưu các giá trị mà ứng dụng đọc và chuyển thành object có kiểu.

Ví dụ Java record cho cấu hình retry:

```java
import java.time.Duration;
import java.util.Set;

public record RetryConfig(
    int maxAttempts,
    Duration delay,
    Set<String> retryableErrors
) {}
```

File cấu hình có thể được parse thành map hoặc cây dữ liệu, sau đó binder chuyển thành `RetryConfig`. Ứng dụng nên kiểm tra kiểu và miền giá trị trước khi sử dụng, chẳng hạn `maxAttempts` phải lớn hơn hoặc bằng 1 và `delay` không âm.

### Ưu điểm

- Thay đổi giá trị theo môi trường mà không cần sửa source code.
- Người vận hành có thể quản lý cấu hình qua deployment hoặc secret/config service.
- Có thể dùng profile, biến môi trường, tham số dòng lệnh và precedence.
- Có thể lưu cấu hình theo version, review và audit thay đổi.

### Giới hạn

- File có thể sai cú pháp, thiếu trường hoặc chứa giá trị sai kiểu.
- Kiểu dữ liệu thường chỉ được kiểm tra khi parse/bind hoặc validation runtime, không phải lúc biên dịch Java.
- Một file có thể không biểu diễn thuận tiện logic tạo cấu hình phức tạp hoặc phụ thuộc dữ liệu runtime.
- Cần quản lý schema, version, secret, nguồn gốc và quyền chỉnh sửa.

File cấu hình là dữ liệu. Nó không nên trở thành nơi nhúng mã Java tùy ý rồi thực thi bằng `eval` hoặc script không kiểm soát.

## 6. API dựng đặc tả tạo cấu trúc bằng Java

Một API dựng đặc tả (programmatic specification API) cho phép ứng dụng tạo object biểu diễn điều mong muốn. API có thể dùng constructor, builder, fluent DSL, factory method hoặc một object graph bất biến.

Ví dụ đặc tả truy vấn:

```java
QuerySpec query = QuerySpec.from("orders")
    .where(allOf(
        equal("status", OrderStatus.PAID),
        greaterThan("total", Money.vnd(500_000))))
    .orderBy(desc("createdAt"))
    .limit(50)
    .build();
```

`QuerySpec`, `allOf`, `equal`, `greaterThan` và các builder trong ví dụ là API minh họa. Object `query` mô tả bảng nguồn, điều kiện, thứ tự và giới hạn. Query engine có thể kiểm tra và biên dịch đặc tả thành SQL hoặc kế hoạch truy vấn khác.

### Ưu điểm

- Tận dụng kiểu Java, generic, enum và IDE completion.
- Có thể dựng đặc tả theo điều kiện, vòng lặp hoặc dữ liệu runtime.
- Dễ chia nhỏ, tái sử dụng và kết hợp các phần đặc tả.
- Có thể cung cấp API bất biến để xác nhận đặc tả trước khi thực thi.
- Không cần parser riêng cho một file DSL nếu API Java đã đủ biểu đạt.

### Giới hạn

- Đặc tả có thể bị trộn với logic xây dựng, làm khó nhìn ra ý định cuối cùng.
- Cấu trúc tạo bằng Java cần biên dịch và triển khai lại khi logic dựng thay đổi.
- Một số API builder cho phép tạo tổ hợp không hợp lệ, phải kiểm tra ở `build()` hoặc bước validation tiếp theo.
- Cấu hình theo môi trường có thể bị phân tán trong code nếu không tách dữ liệu ra ngoài.

API dựng đặc tả không mặc nhiên là mệnh lệnh. Nếu API tạo một object mô tả “truy vấn cần điều kiện nào” rồi engine thực thi sau đó, phần mô tả vẫn mang tính khai báo. Nếu code lần lượt mở kết nối, chạy câu lệnh và sửa trạng thái theo từng bước, đó là quy trình mệnh lệnh.

## 7. So sánh theo nơi lưu và thời điểm đọc

| Tiêu chí | Annotation | File cấu hình | API dựng đặc tả |
|---|---|---|---|
| Nơi lưu | Trên declaration/type trong mã hoặc bytecode | File hoặc config service | Java code tạo object |
| Thời điểm đọc | Compile time hoặc runtime tùy processor/retention | Startup hoặc runtime/reload | Khi đoạn code xây dựng được gọi |
| Gắn với phần tử code | Rất chặt | Thường gián tiếp qua key/path | Theo object và lời gọi API |
| Thay đổi theo môi trường | Hạn chế nếu annotation gắn cứng; có thể kết hợp config | Thuận tiện | Có thể, nếu code nhận dữ liệu môi trường |
| Kiểm tra kiểu | Kiểu annotation được compiler kiểm tra; semantics phụ thuộc processor/framework | Thường kiểm tra khi parse/bind/validate | Java compiler hỗ trợ kiểu; semantics vẫn cần kiểm tra |
| Logic điều kiện runtime | Hạn chế trong giá trị annotation | Phụ thuộc định dạng và engine, thường thiên về dữ liệu | Mạnh, có thể dùng logic Java để dựng |
| Tooling | IDE, compiler, reflection, annotation processor | Schema, editor, parser, config inspector | IDE, debugger, type checker, unit test |
| Audit và quyền chỉnh sửa | Gắn với thay đổi mã | Có thể giao cho vận hành/config platform | Thường theo quy trình thay đổi mã |
| Khả năng reload | Metadata code thường cố định trong phiên bản triển khai | Có thể hỗ trợ reload nếu ứng dụng thiết kế | Có thể tạo object mới, nhưng cần cơ chế thay thế |

Không nên đọc bảng như xếp hạng tuyệt đối. Framework có thể cache annotation metadata, config engine có thể compile file thành typed object, còn API có thể nhận dữ liệu file rồi tạo đặc tả. Điều quan trọng là biết dữ liệu bắt nguồn từ đâu và ai chịu trách nhiệm kiểm tra, áp dụng.

## 8. Type safety: compiler giúp đến đâu?

Annotation có kiểu phần tử rõ ràng. Nếu `maxAttempts` được định nghĩa là `int`, viết `maxAttempts = "three"` sẽ bị compiler từ chối. Nhưng compiler không tự biết `maxAttempts` phải lớn hơn 0 trừ khi có processor hoặc kiểm tra bổ sung.

File cấu hình thường bắt đầu từ chuỗi hoặc cây dữ liệu động. Parser có thể nhận `maxAttempts: three` như string rồi binder báo lỗi vì không chuyển được thành `int`. Nếu file chứa `maxAttempts: -3`, bind có thể thành công nhưng validation miền giá trị vẫn phải từ chối.

API dựng đặc tả tận dụng Java type system. Enum tránh nhập sai tên trạng thái; generic giới hạn loại biểu thức; `Duration` rõ đơn vị hơn số nguyên. Tuy nhiên, một object `RetryPolicy` vẫn có thể chứa `maxAttempts = -3` nếu constructor/builder cho phép. Type safety không thay thế semantic validation.

Một thiết kế tốt dùng kiểu để loại bỏ lỗi có thể phát hiện sớm và dùng validation để kiểm tra quan hệ hoặc miền giá trị mà type system không diễn đạt được.

## 9. Ví dụ kết hợp annotation và file cấu hình

Annotation có thể đánh dấu method cần áp dụng một chính sách, còn file cung cấp tham số theo môi trường.

```java
@RetryPolicyRef("payment-default")
public Receipt charge(PaymentCommand command) {
    return paymentGateway.charge(command);
}
```

```yaml
retryPolicies:
  payment-default:
    maxAttempts: 4
    delay: 250ms
    retryableErrors:
      - TEMPORARY_UNAVAILABLE
      - RATE_LIMITED
```

Framework đọc `@RetryPolicyRef`, tra policy có tên `payment-default` trong cấu hình hiệu lực, validate policy rồi đăng ký interceptor. Annotation chỉ giữ một định danh ổn định; giá trị có thể thay đổi giữa staging và production.

Thiết kế này tránh nhúng mọi con số vào annotation, nhưng vẫn có ràng buộc: tên policy phải tồn tại và có kiểu đúng. Nếu policy không tồn tại, hệ thống nên báo lỗi lúc khởi động hoặc lúc tạo execution plan thay vì âm thầm bỏ qua retry.

`RetryPolicyRef` là annotation minh họa. Một framework thực tế cần định nghĩa annotation, cơ chế đọc, resolver, validator và cách tích hợp method invocation.

## 10. Ví dụ kết hợp file cấu hình và API dựng đặc tả

File cấu hình phù hợp để lưu dữ liệu chính sách; API phù hợp để chuyển dữ liệu thành cấu trúc runtime có kiểu.

```yaml
search:
  defaultLimit: 50
  maxLimit: 200
  allowedSortFields:
    - createdAt
    - total
```

Ứng dụng đọc cấu hình rồi tạo policy:

```java
SearchPolicy policy = SearchPolicy.builder()
    .defaultLimit(config.defaultLimit())
    .maxLimit(config.maxLimit())
    .allowedSortFields(Set.copyOf(config.allowedSortFields()))
    .build();
```

Sau đó, mỗi request tạo query spec từ policy đã kiểm tra:

```java
QuerySpec query = QuerySpec.from("orders")
    .where(buildFilters(request.filters()))
    .orderBy(validateSort(request.sort(), policy))
    .limit(clamp(request.limit(), policy.defaultLimit(), policy.maxLimit()))
    .build();
```

File cung cấp giá trị thay đổi theo môi trường; API tạo object policy; logic request dùng policy đó để dựng đặc tả cụ thể. Các lớp có trách nhiệm riêng nên dễ kiểm thử và quan sát hơn.

## 11. Khi nào annotation phù hợp?

Annotation phù hợp khi metadata:

- Gắn chặt với class, method, field, parameter hoặc type.
- Tương đối ổn định theo phiên bản ứng dụng.
- Có cấu trúc nhỏ, kiểu giá trị giới hạn và được compiler hỗ trợ.
- Cần được framework hoặc processor phát hiện tự động.
- Có lợi khi đặt ngay cạnh phần tử được mô tả.

Ví dụ thường gặp:

- `@NotNull`, `@Size` và các constraint validation.
- `@Entity`, `@Column` và metadata mapping persistence.
- `@Controller`, `@GetMapping` và metadata định tuyến web.
- `@Transactional` để framework áp dụng transaction boundary.
- Annotation tùy chỉnh đánh dấu một method hoặc loại component.

Không nên dùng annotation cho dữ liệu thay đổi thường xuyên theo tenant hoặc môi trường nếu mỗi lần đổi lại phải biên dịch và triển khai ứng dụng. Annotation cũng không phù hợp để chứa cấu trúc lớn, danh sách động hoặc object runtime phức tạp.

## 12. Khi nào file cấu hình phù hợp?

File hoặc config service phù hợp khi dữ liệu:

- Thay đổi theo môi trường triển khai hoặc theo tenant.
- Cần được vận hành hoặc quản trị thay đổi mà không sửa source code.
- Là giá trị, danh sách, map hoặc policy data có schema rõ.
- Cần version, review, audit, rollout hoặc rollback độc lập với binary.
- Có thể được parse, bind và validate trước khi ứng dụng dùng.

Ví dụ:

- Endpoint, timeout, connection pool và retry limits.
- Feature flags và giới hạn quota.
- Danh sách loại tệp được phép hoặc ngưỡng upload.
- Mapping mã vùng, mức thuế hoặc chính sách theo môi trường.
- Desired state hoặc thông số của controller.

Không nên để file cấu hình chứa logic tùy ý hoặc secret dạng plaintext trong repository. Với cấu hình nhạy cảm, nên lưu reference đến secret manager hoặc dùng cơ chế secret injection có kiểm soát.

## 13. Khi nào API dựng đặc tả phù hợp?

API dựng đặc tả phù hợp khi:

- Đặc tả được tạo từ dữ liệu runtime hoặc từ nhiều nguồn.
- Cần composition, abstraction, tái sử dụng và kiểm tra kiểu Java.
- Cấu trúc có điều kiện hoặc lặp mà file dữ liệu thuần khó biểu diễn.
- Cần tạo nhiều biến thể đặc tả theo user, tenant, request hoặc capability.
- Engine nhận một object model ổn định và có thể validate trước khi thực thi.

Ví dụ:

- Criteria API để dựng truy vấn theo bộ lọc người dùng.
- Builder tạo HTTP client hoặc retry policy.
- Specification pattern để kết hợp điều kiện domain.
- API tạo constraint model cho solver.
- Fluent API tạo route, workflow hoặc kế hoạch xử lý.

Không nên để API dựng đặc tả biến thành một chuỗi thao tác phụ thuộc thứ tự khó quan sát. Nếu builder cho phép gọi `execute()` giữa chừng hoặc sửa object sau khi engine đã dùng, cần quy định lifecycle rõ. Đặc tả thường nên bất biến sau khi build để tránh kết quả thay đổi âm thầm.

## 14. Đặc tả khai báo và code mệnh lệnh có thể nằm trong cùng API

Một fluent API không tự động làm code trở thành khai báo. Hãy xem object mà API tạo ra và cách nó được dùng.

Đoạn này mang tính khai báo:

```java
QuerySpec spec = query()
    .from("orders")
    .where(equal("status", PAID))
    .orderBy(desc("createdAt"))
    .build();

List<Order> result = queryEngine.execute(spec);
```

`spec` mô tả truy vấn; engine quyết định kế hoạch thực thi.

Đoạn này mang tính mệnh lệnh hơn:

```java
Connection connection = dataSource.getConnection();
PreparedStatement statement = connection.prepareStatement(sql);
statement.setString(1, "PAID");
ResultSet rows = statement.executeQuery();
```

Code trực tiếp điều khiển các bước làm việc với JDBC. Cả hai cách đều hợp lệ; chúng giải quyết các mức trừu tượng khác nhau. Một ứng dụng có thể dùng API khai báo ở tầng truy vấn và vẫn dùng lệnh mệnh lệnh trong phần adapter thực thi.

## 15. Validation và lỗi cần được phát hiện ở đúng giai đoạn

Ba cách mô tả có các lớp lỗi khác nhau:

| Cách mô tả | Lỗi có thể phát hiện sớm | Lỗi cần kiểm tra khi chạy |
|---|---|---|
| Annotation | Sai target, sai kiểu giá trị, lỗi processor nếu có | Thiếu provider, metadata không được đọc, semantics không hợp lệ |
| File cấu hình | Schema lint hoặc kiểm tra CI nếu có | Parse/bind lỗi, thiếu key, sai miền, secret không truy cập được |
| API dựng đặc tả | Lỗi cú pháp Java và nhiều lỗi kiểu | Tổ hợp đặc tả sai, tham chiếu không tồn tại, điều kiện runtime không hợp lệ |

Không nên chờ tới request đầu tiên mới phát hiện file cấu hình thiếu endpoint hoặc annotation tham chiếu một policy không tồn tại. Có thể kiểm tra lúc build, lúc khởi động hoặc lúc tạo đặc tả, tùy vòng đời và yêu cầu reload.

Đối với đặc tả runtime, nên có bước `validate()` hoặc `build()` kiểm tra invariant trước khi engine thực thi. Với annotation, framework nên báo rõ class/method và annotation không được hỗ trợ. Với file, diagnostic nên chỉ ra path, source và lỗi chuyển kiểu.

## 16. Thứ tự ưu tiên và nguồn sự thật

Khi annotation, file cấu hình và API cùng mô tả một thuộc tính, cần quy định nguồn nào có thẩm quyền. Ví dụ annotation đánh dấu method dùng policy `payment-default`, file cấu hình định nghĩa số lần retry, API tạo policy runtime sau khi kiểm tra.

Tránh có ba giá trị cạnh tranh cho cùng một thông số:

- Annotation khai báo `maxAttempts = 3`.
- File cấu hình khai báo `maxAttempts: 5`.
- Builder trong code ghi đè thành `maxAttempts(4)`.

Nếu không có precedence, người vận hành không biết giá trị nào sẽ thắng. Có thể chọn một trong các thiết kế:

1. Annotation chỉ đánh dấu áp dụng policy; file cấu hình là nguồn duy nhất của giá trị.
2. Annotation cung cấp default, file cấu hình override, API tạo effective policy cuối cùng.
3. API dựng đặc tả là nguồn có thẩm quyền; annotation chỉ cung cấp metadata để chọn factory.

Nên giữ một nguồn sự thật cho mỗi thuộc tính. Nếu có override, ghi nhận provenance để giải thích giá trị hiệu lực đến từ đâu.

## 17. Reload và vòng đời thay đổi

Annotation gắn với phiên bản code hoặc bytecode. Thay đổi annotation thường đòi hỏi biên dịch và triển khai lại, trừ khi metadata được tạo hoặc biến đổi bởi một cơ chế riêng.

File cấu hình có thể hỗ trợ reload nóng. Nhưng đọc lại file không đủ: ứng dụng phải tạo snapshot mới, parse, bind, validate và chỉ công bố snapshot khi hợp lệ. Nếu cấu hình mới sai, có thể giữ snapshot cũ và báo lỗi. Thành phần đang xử lý request cũng cần biết chúng dùng snapshot nào.

API dựng đặc tả có thể tạo object mới bất cứ khi nào dữ liệu đầu vào thay đổi. Tuy nhiên, engine có thể cache hoặc giữ tham chiếu đến object cũ; cần xác định thời điểm thay thế, tính bất biến và cách request đang chạy tiếp tục dùng policy cũ hay mới.

| Loại thay đổi | Annotation | File cấu hình | API dựng đặc tả |
|---|---|---|---|
| Sửa metadata tĩnh | Thường cần build/deploy | Không nhất thiết cần build | Sửa logic Java thường cần build/deploy |
| Đổi giá trị theo môi trường | Không thuận tiện nếu gắn cứng | Tự nhiên | Có thể nhận config rồi dựng lại |
| Thay đổi theo request | Không phù hợp để ghi giá trị request | Không nên sửa file cho mỗi request | Rất phù hợp để tạo object đặc tả riêng |
| Reload | Theo phiên bản code/framework | Có thể hỗ trợ hot reload | Tạo và thay object mới theo lifecycle |

## 18. Bảo mật và quyền thay đổi

Ba nguồn mô tả cũng có rủi ro khác nhau:

- Annotation được review cùng code, nhưng một annotation nguy hiểm có thể bật hành vi framework trên nhiều method.
- File cấu hình dễ thay đổi khi vận hành, nên cần xác thực nguồn, phân quyền, audit và bảo vệ secret.
- API dựng đặc tả có thể nhận dữ liệu không tin cậy; không được biến input thành tên class, method, SQL hoặc biểu thức tùy ý rồi thực thi không kiểm soát.

Nếu người dùng cuối được phép gửi filter hoặc rule, hãy giới hạn ngôn ngữ và kiểu node được chấp nhận. Query builder nên dùng parameter binding; policy builder nên kiểm tra miền giá trị; annotation processor hoặc framework scanner không nên mở quyền truy cập chỉ dựa vào tên metadata không được xác thực.

## 19. Kiểm thử riêng từng nguồn và kiểm thử kết quả kết hợp

Một bộ kiểm thử tốt nên xác nhận cả metadata riêng lẻ lẫn đặc tả hiệu lực cuối cùng:

| Lớp kiểm thử | Nội dung |
|---|---|
| Annotation tests | Target, retention, default values, metadata reflection hoặc processor output |
| Config tests | Parse, binding, default, precedence, null, profile và validation |
| Builder/API tests | Các tổ hợp hợp lệ, tổ hợp bị từ chối, immutability và composition |
| Resolution tests | Annotation reference được ánh xạ đúng policy; nguồn override được áp dụng đúng |
| Engine tests | Đặc tả cuối cùng tạo hành vi đúng trên engine |
| Reload tests | Cấu hình sai không thay snapshot tốt; cấu hình hợp lệ được công bố nhất quán |
| Security tests | Nguồn không được phép không thể override policy hoặc thực thi biểu thức tùy ý |

Ví dụ, nếu annotation chọn `payment-default` và file cấu hình khai báo bốn lần retry, test nên xác nhận effective policy có `maxAttempts = 4`. Nếu file thiếu policy được tham chiếu, test startup phải xác nhận lỗi chỉ rõ method và tên policy.

## 20. Những cách phối hợp thường gặp

### Annotation + config

Dùng annotation đánh dấu nơi áp dụng hành vi, file cung cấp tham số theo môi trường. Phù hợp với retry, transaction policy, routing metadata hoặc validation groups.

### Config + API

Đọc dữ liệu từ file hoặc config service, bind thành kiểu, validate rồi chuyển thành object đặc tả bất biến. Phù hợp với query policy, feature rules, giới hạn quota hoặc cấu hình solver.

### Annotation + API

Annotation đánh dấu loại component hoặc method; framework dùng reflection/processor để tìm declaration rồi gọi factory API tạo runtime object. Phù hợp với plugin registry, route registration hoặc dependency injection.

### Cả ba

Annotation cung cấp metadata gắn với code; file cung cấp giá trị vận hành; API hợp nhất chúng thành một specification mà engine hiểu. Mô hình này mạnh nhưng cần quy định rõ precedence, validation, provenance và lifecycle.

## 21. Bảng quyết định lựa chọn

| Câu hỏi | Lựa chọn thường phù hợp |
|---|---|
| Metadata gắn với method/class cụ thể và ít đổi? | Annotation |
| Giá trị cần thay theo môi trường mà không build lại? | File/config service |
| Cấu trúc được tạo từ request hoặc dữ liệu runtime? | API dựng đặc tả |
| Cần compiler kiểm tra tên và kiểu metadata? | Annotation có kiểu hoặc API Java |
| Người vận hành cần quản lý độc lập với source code? | File/config service có schema và audit |
| Cần kết hợp nhiều điều kiện Java hoặc tái sử dụng object? | API builder/DSL |
| Cần framework tự phát hiện component hoặc method? | Annotation hoặc metadata build-time |
| Cần đặc tả bất biến để engine tối ưu? | API tạo typed specification |

Nếu câu trả lời thuộc nhiều hàng, hãy phối hợp các cách thay vì ép một nguồn làm mọi việc. Điều quan trọng là từng nguồn có một trách nhiệm rõ ràng và kết quả cuối được kiểm tra trước khi thực thi.

## 22. Câu hỏi để đọc một hệ thống Java dùng metadata

Khi gặp annotation, file cấu hình hoặc API builder, hãy hỏi:

1. Thông tin đang nằm trong mã nguồn, bytecode, file hay object runtime?
2. Thành phần nào đọc và diễn giải thông tin đó: compiler, annotation processor, framework scanner, binder hay engine?
3. Metadata được đọc ở compile time, startup hay mỗi lần request?
4. Kiểu và miền giá trị được kiểm tra ở giai đoạn nào?
5. Có default, override hoặc precedence giữa các nguồn không?
6. Object đặc tả sau cùng có bất biến và được validate trước khi dùng không?
7. Thay đổi có cần build/deploy, reload hay chỉ tạo object mới?
8. Có thể biết provenance và nguồn có quyền thay đổi giá trị không?
9. Nếu metadata hoặc config sai, lỗi được báo ở đâu và có đủ ngữ cảnh không?
10. Engine nhận được ý định khai báo hay ứng dụng đang tự điều khiển từng bước thực thi?

Annotation, file cấu hình và API dựng đặc tả đều có thể hỗ trợ lập trình khai báo, nhưng chúng giải quyết những phần khác nhau. Annotation gắn metadata với code, file cấu hình đưa dữ liệu ra khỏi binary, còn API dựng đặc tả tạo object runtime bằng kiểu và khả năng composition của Java. Khi chọn đúng nơi lưu, đúng bộ thực thi và đúng thời điểm validation, ứng dụng có thể giữ ý định khai báo rõ ràng, kiểm soát thay đổi theo môi trường và để engine thực thi đặc tả một cách nhất quán.
