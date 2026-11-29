# Quản lý EvaluationContext khi cần truy vấn SpEL có tham số

Spring Data KeyValue có thể dùng Spring Expression Language (SpEL) để đánh giá điều kiện truy vấn. Khi biểu thức cần tham chiếu giá trị thay đổi theo từng lần gọi, chẳng hạn họ tên, độ tuổi tối thiểu hoặc tenant hiện tại, biểu thức cần một **EvaluationContext** chứa các biến và đối tượng mà nó được phép truy cập.

EvaluationContext quyết định SpEL có thể nhìn thấy gì khi chạy: đối tượng gốc, biến, thuộc tính, hàm và các cơ chế truy cập liên quan. Spring Data cung cấp EvaluationContextProvider cùng các extension để tạo ngữ cảnh nhất quán. Với truy vấn tự xây dựng qua KeyValueTemplate, ta cũng có thể tạo EvaluationContext riêng và truyền nó cùng SpEL expression qua SpelCriteria.

Cần phân biệt ba thành phần:

- **SpEL expression** mô tả điều kiện cần đánh giá.
- **EvaluationContext** cung cấp dữ liệu và quyền truy cập cho biểu thức.
- **QueryEngine** thực thi điều kiện trên dữ liệu mà KeyValueAdapter quản lý.

Với KeyValueTemplate, truy vấn mặc định thường được xử lý bởi SpELQueryEngine. KeyValueAdapter cung cấp dữ liệu, còn query engine đánh giá điều kiện. Khi cần tham số động, hãy đưa giá trị vào context thay vì ghép trực tiếp vào chuỗi SpEL.

## 1. Vai trò của EvaluationContext

SpEL expression có thể truy cập đối tượng gốc và các biến được đặt trong EvaluationContext. Ví dụ:

```text
lastname == #lastName
```

Trong biểu thức này:

- `lastname` là thuộc tính của đối tượng đang được đánh giá.
- `#lastName` là biến có tên `lastName` trong EvaluationContext.

Nếu context không có biến `lastName`, biểu thức không thể đánh giá theo mong muốn và có thể phát sinh lỗi hoặc cho kết quả không phù hợp tùy cách truy cập và cấu hình.

Một context có thể chứa:

| Thành phần | Vai trò | Ví dụ |
|---|---|---|
| Root object | Đối tượng gốc mà biểu thức đang thao tác | Entity Person hiện tại |
| Variable | Giá trị có tên được tham chiếu bằng dấu `#` | `#lastName`, `#minAge` |
| Property | Thuộc tính được cung cấp bởi root object hoặc extension | `tenantId` |
| Function | Hàm được đăng ký để SpEL gọi | `normalizeName(...)` |
| Property accessor / method resolver | Quy tắc đọc thuộc tính hoặc gọi phương thức | Truy cập getter được cho phép |

EvaluationContext không phải nơi lưu entity và cũng không phải bộ nhớ của adapter. Nó chỉ cung cấp ngữ cảnh đánh giá biểu thức tại thời điểm truy vấn.

## 2. SpELQueryEngine và SpelCriteria trong Spring Data KeyValue

KeyValueTemplate thực thi truy vấn thông qua QueryEngine. Nếu không cấu hình query engine khác, Spring Data KeyValue có thể sử dụng SpELQueryEngine để xử lý SpEL-based KeyValueQuery.

Luồng xử lý khái quát:

```mermaid
flowchart TD
    A["Service tạo điều kiện truy vấn"]
    B["SpEL expression"]
    C["EvaluationContext"]
    D["SpelCriteria: expression + context"]
    E["KeyValueQuery"]
    F["KeyValueTemplate.find(...)"]
    G["SpELQueryEngine"]
    H["KeyValueAdapter"]
    I["Danh sách entity phù hợp"]

    A --> B
    A --> C
    B --> D
    C --> D
    D --> E --> F --> G
    G --> H --> I
```

`SpelCriteria` là cầu nối quan trọng: nó giữ SpEL expression cùng EvaluationContext để query processor sử dụng. Việc tách expression khỏi context giúp cùng một biểu thức có thể được đánh giá với ngữ cảnh khác nhau.

Ví dụ query không có tham số động:

```java
KeyValueQuery<String> query =
        new KeyValueQuery<>("lastname == 'targaryen'");

Iterable<Person> people = operations.find(query, Person.class);
```

Khi điều kiện cần nhận giá trị từ tham số của service, hãy tạo EvaluationContext và đưa giá trị vào đó.

## 3. Tạo truy vấn có tham số bằng SpelCriteria

Giả sử entity Person có thuộc tính lastname và age. Ta muốn tìm người có họ khớp với tham số đầu vào và tuổi lớn hơn hoặc bằng một ngưỡng.

Biểu thức:

```text
lastname == #lastName and age >= #minAge
```

Tạo context cho một lần truy vấn:

```java
import org.springframework.expression.spel.support.StandardEvaluationContext;

StandardEvaluationContext context = new StandardEvaluationContext();
context.setVariable("lastName", "targaryen");
context.setVariable("minAge", 18);
```

Phân tích expression, tạo SpelCriteria và thực thi:

```java
import org.springframework.data.keyvalue.core.SpelCriteria;
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.query.KeyValueQuery;
import org.springframework.expression.spel.SpelExpression;
import org.springframework.expression.spel.standard.SpelExpressionParser;

SpelExpressionParser parser = new SpelExpressionParser();

SpelExpression expression = (SpelExpression) parser.parseExpression(
        "lastname == #lastName and age >= #minAge"
);

SpelCriteria criteria = new SpelCriteria(expression, context);
KeyValueQuery<SpelCriteria> query = new KeyValueQuery<>(criteria);

Iterable<Person> result = operations.find(query, Person.class);
```

Trong ví dụ này, context cung cấp hai biến có kiểu cụ thể. SpELQueryEngine sử dụng SpelCriteria để đánh giá điều kiện trên các entity thuộc keyspace của Person.

Không nên nối chuỗi như sau:

```java
// Không an toàn: dữ liệu đầu vào được ghép trực tiếp vào mã SpEL.
String queryText =
        "lastname == '" + lastName + "' and age >= " + minAge;
```

Ghép chuỗi làm biểu thức khó kiểm soát, dễ lỗi khi giá trị chứa dấu nháy và có thể mở ra rủi ro expression injection nếu dữ liệu không đáng tin cậy. Đưa giá trị vào biến giúp giữ cấu trúc biểu thức cố định và dữ liệu nằm riêng trong EvaluationContext.

## 4. Đóng gói việc tạo context trong một service

Trong ứng dụng thực tế, không nên lặp lại logic parse expression và thêm biến ở nhiều nơi. Có thể đóng gói thành một thành phần truy vấn:

```java
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.SpelCriteria;
import org.springframework.data.keyvalue.core.query.KeyValueQuery;
import org.springframework.expression.spel.SpelExpression;
import org.springframework.expression.spel.standard.SpelExpressionParser;
import org.springframework.expression.spel.support.StandardEvaluationContext;
import org.springframework.stereotype.Repository;

@Repository
public class PersonSearchStore {

    private final KeyValueOperations operations;
    private final SpelExpression expression;

    public PersonSearchStore(KeyValueOperations operations) {
        this.operations = operations;

        SpelExpressionParser parser = new SpelExpressionParser();
        this.expression = (SpelExpression) parser.parseExpression(
                "lastname == #lastName and age >= #minAge"
        );
    }

    public Iterable<Person> findByLastNameAndMinimumAge(
            String lastName,
            int minAge) {

        StandardEvaluationContext context =
                new StandardEvaluationContext();

        context.setVariable("lastName", lastName);
        context.setVariable("minAge", minAge);

        SpelCriteria criteria = new SpelCriteria(expression, context);
        KeyValueQuery<SpelCriteria> query = new KeyValueQuery<>(criteria);

        return operations.find(query, Person.class);
    }
}
```

Expression được parse một lần trong constructor và được tái sử dụng; mỗi lần gọi tạo context mới với tham số riêng. Cách làm này tránh parse lại biểu thức và tránh chia sẻ biến giữa các request đồng thời.

Expression có thể được cache để giảm chi phí parse. EvaluationContext chứa dữ liệu theo từng lần gọi thì nên được tạo riêng, trừ khi ứng dụng có một thiết kế đồng bộ và vòng đời context được kiểm soát rõ ràng.

## 5. EvaluationContextProvider

Spring Data Commons cung cấp interface `EvaluationContextProvider` để tạo EvaluationContext từ một root object. Interface này cho phép ứng dụng dùng một chính sách tạo context tập trung.

Provider mặc định là `EvaluationContextProvider.DEFAULT`. Nó tạo StandardEvaluationContext với root object được truyền vào. Khi cần bổ sung biến riêng cho truy vấn, có thể tạo context riêng hoặc cung cấp một implementation phù hợp.

Ví dụ provider tùy chỉnh:

```java
import org.springframework.data.spel.EvaluationContextProvider;
import org.springframework.expression.EvaluationContext;
import org.springframework.expression.spel.support.StandardEvaluationContext;

public class TenantEvaluationContextProvider
        implements EvaluationContextProvider {

    private final TenantContext tenantContext;

    public TenantEvaluationContextProvider(TenantContext tenantContext) {
        this.tenantContext = tenantContext;
    }

    @Override
    public EvaluationContext getEvaluationContext(Object rootObject) {
        StandardEvaluationContext context =
                new StandardEvaluationContext(rootObject);

        context.setVariable(
                "tenantId",
                tenantContext.getRequiredTenantId()
        );

        return context;
    }
}
```

Provider nhận root object, tạo context và thêm biến tenantId. Expression có thể sử dụng biến đó:

```text
tenantId == #tenantId
```

Đây là ví dụ minh họa cách tạo context có biến theo tenant. Khi gắn provider vào repository infrastructure hoặc query component, hãy dùng extension point mà phiên bản Spring Data đang sử dụng hỗ trợ. Không phải mọi constructor của KeyValueTemplate đều nhận EvaluationContextProvider; API template trực tiếp có thể nhận SpelCriteria đã chứa context.

Không nên giữ một StandardEvaluationContext dùng chung rồi liên tục gọi setVariable() cho request khác nhau. Nhiều request đồng thời có thể ghi đè biến của nhau. Provider nên tạo context phù hợp với vòng đời của lần đánh giá hoặc sử dụng cơ chế bất biến/an toàn luồng.

## 6. Mở rộng context bằng EvaluationContextExtension

Khi nhiều biểu thức cần dùng chung một số thuộc tính hoặc hàm, Spring Data Commons cung cấp SPI `EvaluationContextExtension`. Extension có thể bổ sung:

- Root object cho biểu thức.
- Các property có tên.
- Các function có tên để SpEL gọi.

`ExtensionAwareEvaluationContextProvider` có thể tập hợp các extension được đăng ký trong ApplicationContext thông qua ListableBeanFactory. Đây là cách phù hợp khi cần chia sẻ một nhóm biến hoặc hàm dùng chung cho các value expression/repository expression được hạ tầng hỗ trợ.

Ví dụ extension cung cấp thông tin tenant:

```java
import java.util.Map;

import org.springframework.data.spel.spi.EvaluationContextExtension;
import org.springframework.stereotype.Component;

@Component
public class TenantEvaluationContextExtension
        implements EvaluationContextExtension {

    private final TenantContext tenantContext;

    public TenantEvaluationContextExtension(TenantContext tenantContext) {
        this.tenantContext = tenantContext;
    }

    @Override
    public String getExtensionId() {
        return "tenant";
    }

    @Override
    public Object getRootObject() {
        return new TenantVariables(
                tenantContext.getRequiredTenantId()
        );
    }

    @Override
    public Map<String, Object> getProperties() {
        return Map.of(
                "tenantId",
                tenantContext.getRequiredTenantId()
        );
    }

    public record TenantVariables(String tenantId) {
    }
}
```

Trong ví dụ, TenantContext là thành phần ứng dụng chịu trách nhiệm lấy tenant hiện tại. Extension đưa tenantId vào context để biểu thức có thể tham chiếu.

Khi extension được phát hiện bởi ExtensionAwareEvaluationContextProvider, thuộc tính được cung cấp có thể được dùng trong biểu thức theo cơ chế extension. Ví dụ expression tham chiếu property tenantId:

```text
tenantId == 'tenant-42'
```

Cú pháp expression chính xác phụ thuộc cách extension đưa property hoặc root object vào context. Với extension property, Spring Data cho phép truy cập thuộc tính đã expose; với biến được đặt trực tiếp trên StandardEvaluationContext, dùng cú pháp `#variableName`. Không nên nhầm hai cơ chế này.

Chỉ expose dữ liệu cần thiết. Không đưa toàn bộ ApplicationContext, service quản trị hoặc object có quyền cao vào root object. Extension được dùng trong nhiều expression có thể mở rộng phạm vi truy cập nếu thiết kế quá rộng.

## 7. Root object, biến và extension property khác nhau thế nào?

Các cách truy cập có cú pháp khác nhau:

| Nguồn dữ liệu | Cách đưa vào context | Cách tham chiếu thường dùng |
|---|---|---|
| Root object | Truyền vào StandardEvaluationContext hoặc provider | `name`, `#root.name`, `#this.name` tùy vị trí đánh giá |
| Biến cục bộ | `context.setVariable("minAge", 18)` | `#minAge` |
| Extension property | Trả về từ `EvaluationContextExtension.getProperties()` | Property được expose, ví dụ `tenantId` |
| Extension root object | Trả về từ `getRootObject()` | Thuộc tính/phương thức của root object |
| Extension function | Đăng ký trong `getFunctions()` | Hàm được expose trong SpEL |

Root object trong truy vấn KeyValue thường là entity đang được query engine đánh giá. Biến là dữ liệu bổ sung được truyền vào expression. Extension property là dữ liệu chung được thêm bởi extension provider.

Khi một expression sử dụng cả property của entity và tham số, hãy viết rõ hai nguồn:

```text
age >= #minAge and tenantId == #tenantId
```

Ở đây age là thuộc tính của entity, còn minAge và tenantId là biến được cung cấp trong context của lần truy vấn.

## 8. Tham số repository và EvaluationContext

Với query method được sinh từ tên phương thức, Spring Data KeyValue sử dụng cơ chế query derivation và ParameterAccessor để lấy giá trị tham số. Ví dụ:

```java
import java.util.List;

import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface PersonRepository
        extends KeyValueRepository<Person, String> {

    List<Person> findByLastnameAndAgeGreaterThanEqual(
            String lastname,
            int age
    );
}
```

Trong trường hợp này, không cần tự tạo EvaluationContext chỉ để bind hai tham số cho query derived. Hạ tầng repository phân tích tên method và chuyển các giá trị tham số vào query creator.

EvaluationContext trở nên quan trọng khi biểu thức SpEL hoặc value expression cần thêm biến, root object, function hay context extension. Với repository query annotation, cú pháp tham số theo tên hoặc chỉ số phụ thuộc module và cơ chế query cụ thể. Hãy xác minh cú pháp của Spring Data KeyValue đang dùng thay vì sao chép cú pháp từ Spring Data JPA hoặc một module khác.

Các quy tắc cần nhớ:

- Dùng query derivation khi điều kiện có thể biểu đạt bằng tên method.
- Dùng SpelCriteria khi tự xây dựng SpEL query ở tầng KeyValueTemplate.
- Dùng extension khi nhiều expression cần chung thuộc tính/hàm.
- Dùng tham số method thông qua cơ chế binding mà repository module hỗ trợ.
- Không tự ghép giá trị tham số vào chuỗi SpEL.

## 9. Value Expressions và ValueEvaluationContext

Các phiên bản Spring Data mới có API Value Expressions để kết hợp SpEL với property placeholder. Value expression có thể dùng biểu thức dạng `#{...}`, placeholder dạng `${app.keyvalue.suffix}`, hoặc chuỗi kết hợp hai dạng đó.

Ví dụ:

```text
#{tenantService.getCurrentTenant()}
${app.keyvalue.default-tenant}
orders-${app.keyvalue.region}
```

Trong đó:

- SpEL `#{...}` đánh giá biểu thức.
- Placeholder dạng dollar-brace đọc giá trị từ Environment/PropertySource.
- Biểu thức kết hợp có thể chứa literal, SpEL và placeholder.

`ValueEvaluationContext` kết hợp Environment và EvaluationContext để cung cấp đủ thông tin cho quá trình đánh giá. `ValueEvaluationContextProvider` tạo context phù hợp cho lần đánh giá; trong query method, accessor chuyên biệt có thể thêm tham số method vào context.

Ví dụ sử dụng ValueExpressionParser ở mức API:

```java
import org.springframework.data.expression.ValueEvaluationContext;
import org.springframework.data.expression.ValueExpression;
import org.springframework.data.expression.ValueExpressionParser;
import org.springframework.data.expression.ValueParserConfiguration;
import org.springframework.expression.spel.standard.SpelExpressionParser;

ValueParserConfiguration configuration = SpelExpressionParser::new;

ValueExpressionParser parser =
        ValueExpressionParser.create(configuration);

ValueExpression expression =
        parser.parse("#{2 + 3}-${app.keyvalue.suffix}");

ValueEvaluationContext context =
        ValueEvaluationContext.of(environment, evaluationContext);

Object result = expression.evaluate(context);
```

Đây là ví dụ về Value Expressions API trong Spring Data Commons. Nó không thay thế KeyValueQuery hoặc KeyValueTemplate.find(); ứng dụng cần nối kết quả expression với thao tác cụ thể theo mục đích. API và package cần được kiểm tra theo phiên bản Spring Data Commons trong dependency management của dự án.

ValueExpression có thể được parse và cache vì bản thân expression là thread-safe. Context chứa dữ liệu theo request vẫn cần được tạo theo đúng vòng đời và không chia sẻ biến mutable giữa các request.

## 10. Giới hạn và an toàn khi mở rộng EvaluationContext

SpEL có khả năng truy cập property, gọi method và thực thi logic. Một EvaluationContext quá rộng có thể cho phép expression làm nhiều việc hơn mức truy vấn cần thiết.

Một số nguyên tắc an toàn:

1. Chỉ đánh giá expression đến từ nguồn tin cậy, chẳng hạn annotation hoặc cấu hình do nhóm phát triển kiểm soát.
2. Không nhận chuỗi SpEL trực tiếp từ HTTP request, người dùng cuối hoặc dữ liệu không tin cậy.
3. Không ghép tham số người dùng vào chuỗi expression.
4. Chỉ expose các property và function thực sự cần thiết.
5. Không expose service có quyền quản trị, file system, process hoặc truy cập mạng tùy tiện.
6. Tạo EvaluationContext riêng cho từng lần truy vấn khi context chứa biến theo request.
7. Xác thực tham số trước khi đặt vào context.
8. Giới hạn độ phức tạp của expression và tránh gọi method tốn tài nguyên.
9. Không ghi dữ liệu nhạy cảm từ context vào log.
10. Kiểm thử cả trường hợp thiếu biến, kiểu dữ liệu sai và expression không hợp lệ.

Đặc biệt, không coi việc dùng EvaluationContextProvider là một cơ chế sandbox đầy đủ. Provider chỉ quyết định context được tạo như thế nào; mức quyền thực thi còn phụ thuộc root object, property accessor, method resolver và function được đăng ký.

## 11. Hiệu năng và tái sử dụng expression

Phân tích SpEL có chi phí. Nếu cùng một truy vấn được chạy nhiều lần, nên parse expression một lần rồi tái sử dụng instance expression khi API cho phép.

Có thể bật SpEL compiler ở chế độ IMMEDIATE bằng system property:

```bash
java -Dspring.expression.compiler.mode=IMMEDIATE -jar app.jar
```

Tài liệu Spring Data KeyValue khuyến nghị xem xét compiled SpEL expressions vì lợi ích hiệu năng. Tuy nhiên, cần đo trên workload thực tế và kiểm tra biểu thức đang dùng tương thích với compiler. Không phải mọi expression đều được tối ưu giống nhau.

Cũng cần chú ý getter/setter của entity. Khi SpELQueryEngine truy vấn hoặc sắp xếp thuộc tính entity, Spring Data KeyValue yêu cầu getter và setter tương ứng theo tài liệu Template API. Thiếu accessor có thể khiến query hoặc sort không hoạt động như dự kiến.

Hiệu năng không chỉ phụ thuộc expression. Map adapter, kiểu cấu trúc Map, số lượng entity và cách query engine duyệt dữ liệu đều ảnh hưởng thời gian truy vấn. Tối ưu expression không tự biến Map adapter thành một database có chỉ mục.

## 12. Kiểm thử EvaluationContext

Nên kiểm tra độc lập ba điều:

- Expression được parse đúng.
- Context có đủ biến cần thiết.
- Truy vấn thực tế trả về đúng entity.

Ví dụ kiểm thử expression và context:

```java
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;
import org.springframework.expression.spel.SpelExpression;
import org.springframework.expression.spel.standard.SpelExpressionParser;
import org.springframework.expression.spel.support.StandardEvaluationContext;

class PersonSpelContextTest {

    @Test
    void evaluatesQueryWithParameters() {
        SpelExpression expression = (SpelExpression)
                new SpelExpressionParser().parseExpression(
                        "lastname == #lastName and age >= #minAge"
                );

        StandardEvaluationContext context =
                new StandardEvaluationContext(
                        new Person("p-1", "Aegon", "targaryen", 21)
                );

        context.setVariable("lastName", "targaryen");
        context.setVariable("minAge", 18);

        Boolean matches = expression.getValue(context, Boolean.class);

        assertTrue(Boolean.TRUE.equals(matches));
    }
}
```

Trong test này, Person được đặt làm root object và hai tham số được đặt thành biến. Test xác nhận biểu thức trả về true cho dữ liệu mẫu. Khi dùng SpelCriteria với KeyValueTemplate, cần có thêm integration test lưu một số Person qua adapter rồi gọi operations.find() với criteria đó.

Các trường hợp nên kiểm thử:

| Trường hợp | Kết quả mong đợi |
|---|---|
| Đủ biến và đúng kiểu | Expression được đánh giá thành công |
| Thiếu biến | Phát hiện lỗi context rõ ràng |
| Giá trị null | Tuân theo quy tắc null đã thiết kế |
| Giá trị sai kiểu | Phát hiện lỗi chuyển đổi hoặc so sánh |
| Không có entity khớp | Trả collection rỗng |
| Tenant thay đổi giữa hai request | Mỗi lần đánh giá dùng tenant tương ứng |
| Hai request chạy đồng thời | Không dùng chung biến mutable |
| Expression không hợp lệ | Lỗi được phát hiện ở bước parse/khởi tạo |

Đối với extension, nên kiểm tra extension được ApplicationContext phát hiện và các property/function xuất hiện trong context như mong muốn. Không nên chỉ kiểm tra class extension được tạo bean mà bỏ qua việc query infrastructure thực sự sử dụng provider có nhận extension đó hay không.

## 13. Lỗi thường gặp khi quản lý context

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Expression không tìm thấy biến | Chưa gọi setVariable hoặc extension chưa được đăng ký | Kiểm tra tên biến và context được truyền |
| Dùng #tenantId nhưng chỉ expose property tenantId | Nhầm biến với extension property | Dùng cú pháp truy cập property hoặc đăng ký biến |
| Biểu thức truy vấn không đọc được thuộc tính entity | Root object không đúng hoặc entity thiếu getter/setter cần thiết | Kiểm tra root object và accessor |
| Hai request thấy cùng giá trị biến | Chia sẻ EvaluationContext mutable | Tạo context mới cho mỗi lần truy vấn |
| Extension không xuất hiện | Provider không phát hiện extension bean hoặc context được tạo riêng không dùng extension | Kiểm tra ApplicationContext và provider thực tế |
| Expression lỗi khi chạy | Cú pháp sai, thiếu property hoặc kiểu dữ liệu không tương thích | Parse và test expression riêng |
| Truy vấn bị chậm | Parse lặp lại, expression phức tạp hoặc duyệt nhiều dữ liệu | Cache expression, đo hiệu năng, cân nhắc query engine phù hợp |
| Người dùng có thể điều khiển expression | Nhận trực tiếp SpEL từ đầu vào không tin cậy | Chỉ dùng expression tin cậy, bind giá trị riêng |
| Nhầm cú pháp tham số giữa module | Sao chép query expression từ JPA/MongoDB sang KeyValue | Xác minh cú pháp binding của đúng module |

Khi debug, hãy ghi nhận expression template, tên các biến cần có và provider nào tạo context. Không ghi giá trị nhạy cảm của biến. Cách này giúp xác định lỗi thuộc expression, context hay adapter mà không làm lộ dữ liệu.

## 14. Quy trình xây dựng truy vấn SpEL có tham số

1. Xác định điều kiện nghiệp vụ và các thuộc tính entity cần truy vấn.
2. Chọn query derivation nếu điều kiện phù hợp với tên method.
3. Nếu cần SpEL tùy chỉnh, viết expression cố định và kiểm tra cú pháp.
4. Xác định dữ liệu nào là thuộc tính root object, biến cục bộ hoặc extension property.
5. Tạo EvaluationContext theo từng lần truy vấn và đưa giá trị tham số vào đúng tên biến.
6. Tạo SpelCriteria từ SpEL expression và EvaluationContext.
7. Đóng gói criteria trong KeyValueQuery và gọi KeyValueOperations/KeyValueTemplate.
8. Nếu cần biến/hàm dùng chung, triển khai EvaluationContextExtension và xác minh provider phát hiện extension.
9. Không nhận expression tùy ý từ người dùng; chỉ bind dữ liệu đầu vào vào context.
10. Kiểm thử expression, context, kết quả truy vấn và truy cập đồng thời.
11. Parse/cache expression khi phù hợp và đo hiệu năng với adapter thực tế.
12. Kiểm tra getter/setter của entity và giới hạn query engine/backend.

EvaluationContext là phần quyết định dữ liệu nào có thể được SpEL tham chiếu khi truy vấn. Với Spring Data KeyValue, SpelCriteria kết hợp expression và context, còn SpELQueryEngine thực thi điều kiện trên dữ liệu do adapter cung cấp. Khi tách biểu thức khỏi tham số, tạo context theo đúng vòng đời và chỉ expose quyền truy cập cần thiết, truy vấn SpEL dễ kiểm soát, kiểm thử và bảo trì hơn.
