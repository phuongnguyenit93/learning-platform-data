# Kiểm thử endpoint tùy chỉnh cho tham số hợp lệ, thiếu và sai kiểu

Một endpoint Actuator tùy chỉnh có thể trả kết quả đúng khi được gọi trực tiếp bằng Java nhưng vẫn thất bại qua HTTP vì tên tham số không được giữ khi biên dịch, tham số bắt buộc bị thiếu hoặc chuỗi đầu vào không chuyển được sang kiểu cần thiết. Kiểm thử input cần đi qua lớp ánh xạ và chuyển đổi của Actuator, bên cạnh việc kiểm tra logic nghiệp vụ.

Bài này dùng Spring Boot 3.5, Spring MVC, JUnit Jupiter và `TestRestTemplate` làm mốc. Mục tiêu là kiểm tra ba nhóm input: hợp lệ, thiếu và sai kiểu; đồng thời xác nhận input bị từ chối không đi tiếp vào service. Những operation ghi hoặc có selector được trình bày như phần mở rộng của cùng cách kiểm thử.

## 1. Hiểu ranh giới chuyển đổi của Actuator

Một request đi qua nhiều lớp:

```text
HTTP request
    |
    v
Quyền truy cập và mapping endpoint
    |
    v
Lấy giá trị từ query / JSON / selector
    |
    v
Kiểm tra tham số bắt buộc và chuyển kiểu
    |
    v
Gọi operation method
    |
    v
Kiểm tra nghiệp vụ và gọi service
    |
    v
Tạo HTTP response
```

Với custom endpoint, tham số operation mặc định là bắt buộc. Có thể dùng nullable annotation phù hợp để chỉ định tham số tùy chọn. Nếu thiếu tham số bắt buộc hoặc không chuyển được sang kiểu yêu cầu, Actuator không gọi operation method và trả HTTP 400 trong đường HTTP được xử lý tương ứng. [Spring Boot: Receiving Input](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html#actuator.endpoints.implementing-custom.receiving-input).

HTTP 400 không phải bằng chứng duy nhất cần kiểm tra. Nếu mục tiêu là ngăn input sai làm thay đổi hệ thống, phải biết service nghiệp vụ có bị gọi hay không.

Cũng cần phân biệt lỗi input với 401/403 do quyền, 404 do sai đường và lỗi server. Một request chưa qua được security không kiểm tra được bộ chuyển kiểu chỉ vì nó có query sai.

## 2. Định nghĩa hợp đồng input rõ ràng

Giả sử có endpoint đọc dung lượng pool:

```text
GET /actuator/capacity
```

Hợp đồng của operation:

| Tham số | Kiểu Java | Bắt buộc? | Ý nghĩa trong ví dụ |
|---|---|---|---|
| `pool` | `String` | Có | Tên pool cần đọc. |
| `maxEntries` | `int` | Có | Giới hạn mục muốn đọc, sẽ được kiểm tra nghiệp vụ ở lớp thích hợp. |
| `includeInactive` | `Boolean` nullable | Không | Nếu không có thì dùng false theo mã operation. |

Một request hợp lệ:

```http
GET /actuator/capacity?pool=orders&maxEntries=3&includeInactive=true
```

Những câu hỏi cần được trả lời trước khi viết test:

- Thiếu tham số tùy chọn dùng giá trị mặc định nào?
- Chuỗi rỗng có được chấp nhận không?
- Số 0, số âm hoặc số quá lớn có ý nghĩa nghiệp vụ không?
- Tham số không được biết hoặc bị lặp xử lý thế nào?
- Input sai có được bảo đảm không gọi service không?
- Người gọi nào được phép sử dụng endpoint?

“Chuyển được sang int” và “số này hợp lệ theo nghiệp vụ” là hai điều khác nhau. Bộ chuyển kiểu có thể nhận `-1` là một int hợp lệ, nhưng nghiệp vụ vẫn có thể cấm nó.

## 3. Operation mẫu và service phía sau

Interface nghiệp vụ minh họa:

```java
import java.util.Map;

public interface CapacityReader {

    Map<String, Object> read(
            String pool,
            int maxEntries,
            boolean includeInactive);
}
```

Endpoint adapter:

```java
import java.util.Map;

import org.springframework.boot.actuate.endpoint.annotation.Endpoint;
import org.springframework.boot.actuate.endpoint.annotation.ReadOperation;
import org.springframework.lang.Nullable;

@Endpoint(id = "capacity")
public final class CapacityEndpoint {

    private final CapacityReader reader;

    public CapacityEndpoint(CapacityReader reader) {
        this.reader = reader;
    }

    @ReadOperation
    public Map<String, Object> read(
            String pool,
            int maxEntries,
            @Nullable Boolean includeInactive) {
        return reader.read(
                pool,
                maxEntries,
                Boolean.TRUE.equals(includeInactive));
    }
}
```

`@Nullable Boolean` cho phép phân biệt việc không nhận được giá trị ở đầu vào. Mã operation chủ động quy đổi thành false khi không có true; không phải Actuator tự đoán mặc định false cho mọi tham số.

Endpoint phải được đăng ký làm Spring bean, chẳng hạn qua một phương thức `@Bean` của cấu hình ứng dụng. Mẫu integration test dưới đây dùng `@Import` để đăng ký trực tiếp lớp endpoint. Nếu ứng dụng đã có bean này, giữ một cơ chế đăng ký nhất quán thay vì tạo thêm endpoint trùng ID.

Ví dụ chưa định nghĩa miền giá trị hợp lệ của `maxEntries`. Đó là chủ ý tách bài kiểm tra binding khỏi bài kiểm tra nghiệp vụ; khi triển khai thật phải có chính sách giới hạn tài nguyên phù hợp.

## 4. Giữ tên tham số khi biên dịch

Actuator cần tên như `pool` và `maxEntries` để ánh xạ input vào operation. Java endpoint cần được biên dịch với `-parameters`. Dùng Spring Boot Maven parent hoặc Gradle plugin đúng cách thường đã cung cấp thiết lập tương ứng, nhưng build tùy chỉnh phải xác nhận điều này. [Spring Boot: Custom Endpoint Parameters](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html#actuator.endpoints.implementing-custom.receiving-input).

Một cấu hình compiler Maven minh họa khi dự án cần đặt rõ:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-compiler-plugin</artifactId>
    <configuration>
        <parameters>true</parameters>
    </configuration>
</plugin>
```

Không coi debug symbols là một thay thế chắc chắn cho hợp đồng parameter names. Nếu ứng dụng chỉ lỗi trong artifact CI, hãy so sánh cách build endpoint thật chứ không chỉ cách IDE biên dịch test.

Các operation công nghệ trung lập của Actuator không phải controller MVC thông thường. Đừng thêm `@RequestParam` hoặc `@RequestBody` rồi mặc định sẽ có mọi quy tắc binding giống một `@RestController`.

## 5. Ma trận ca kiểm thử tối thiểu

| Nhóm | Input minh họa | Kỳ vọng của operation trong bài |
|---|---|---|
| Đủ tham số | `pool=orders&maxEntries=3&includeInactive=true` | 200; service nhận `orders`, 3, true. |
| Thiếu tùy chọn | `pool=orders&maxEntries=3` | 200; service nhận false ở tham số cuối. |
| Thiếu pool | `maxEntries=3` | 400; service không được gọi. |
| Thiếu maxEntries | `pool=orders` | 400; service không được gọi. |
| Thiếu cả hai bắt buộc | Không có query | 400; service không được gọi. |
| Sai số nguyên | `maxEntries=abc` | 400; service không được gọi. |
| Vượt miền int | `maxEntries=2147483648` | 400; service không được gọi. |
| Sai boolean | `includeInactive=maybe` | 400; service không được gọi. |

Những ví dụ sai đều giữ các tham số còn lại hợp lệ để cô lập nguyên nhân. Nếu một request vừa thiếu pool vừa có maxEntries sai kiểu, HTTP 400 chưa cho biết nhánh nào thật sự được kiểm tra.

Không mặc định mọi chuỗi boolean ngoài true/false đều bị từ chối. Conversion service có thể chấp nhận những biểu diễn khác theo quy tắc của nó. Chọn giá trị chắc chắn không thuộc hợp đồng cần kiểm tra, rồi định nghĩa riêng nếu API yêu cầu một định dạng boolean nghiêm ngặt hơn.

## 6. Integration test đi qua HTTP thật

Cần dependency Actuator, web và `spring-boot-starter-test` của cùng bộ Spring Boot. Đặt test ở package tìm được `@SpringBootApplication`, hoặc chỉ rõ lớp ứng dụng trên `@SpringBootTest`.

Mẫu dưới đây giả định HTTP caller được phép gọi endpoint đọc theo cấu hình kiểm thử. Nếu dự án có security, gửi danh tính hợp lệ bằng HTTP; không tắt toàn bộ filter để làm bài kiểm tra binding chạy qua.

```java
import java.net.URI;
import java.util.Map;

import com.fasterxml.jackson.databind.JsonNode;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.parallel.Execution;
import org.junit.jupiter.api.parallel.ExecutionMode;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.boot.test.web.server.LocalManagementPort;
import org.springframework.context.annotation.Import;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.BDDMockito.given;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;

@SpringBootTest(
        webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT,
        properties = {
                "management.server.port=0",
                "management.endpoints.web.base-path=/actuator",
                "management.endpoints.web.exposure.include=capacity",
                "management.endpoint.capacity.access=read-only"
        })
@Import(CapacityEndpoint.class)
@Execution(ExecutionMode.SAME_THREAD)
class CapacityEndpointBindingHttpTest {

    @Autowired
    TestRestTemplate http;

    @LocalManagementPort
    int managementPort;

    @MockitoBean
    CapacityReader reader;

    @Test
    void bindsValidParameters() {
        given(reader.read("orders", 3, true))
                .willReturn(Map.of("pool", "orders", "available", 7));

        ResponseEntity<JsonNode> response = http.getForEntity(
                endpoint("?pool=orders&maxEntries=3&includeInactive=true"),
                JsonNode.class);

        assertThat(response.getStatusCode()).isEqualTo(HttpStatus.OK);
        assertThat(response.getBody()).isNotNull();
        assertThat(response.getBody().path("pool").asText())
                .isEqualTo("orders");
        assertThat(response.getBody().path("available").asInt())
                .isEqualTo(7);
        verify(reader).read("orders", 3, true);
    }

    @Test
    void appliesDefaultWhenOptionalParameterIsAbsent() {
        given(reader.read("orders", 3, false))
                .willReturn(Map.of("pool", "orders", "available", 7));

        ResponseEntity<JsonNode> response = http.getForEntity(
                endpoint("?pool=orders&maxEntries=3"),
                JsonNode.class);

        assertThat(response.getStatusCode()).isEqualTo(HttpStatus.OK);
        verify(reader).read("orders", 3, false);
    }

    @ParameterizedTest
    @ValueSource(strings = {
            "",
            "?pool=orders",
            "?maxEntries=3"
    })
    void rejectsMissingRequiredParameters(String query) {
        ResponseEntity<String> response = http.getForEntity(
                endpoint(query), String.class);

        assertThat(response.getStatusCode())
                .isEqualTo(HttpStatus.BAD_REQUEST);
        verifyNoInteractions(reader);
    }

    @ParameterizedTest
    @ValueSource(strings = {
            "?pool=orders&maxEntries=abc",
            "?pool=orders&maxEntries=2147483648",
            "?pool=orders&maxEntries=3&includeInactive=maybe"
    })
    void rejectsValuesThatCannotBeConverted(String query) {
        ResponseEntity<String> response = http.getForEntity(
                endpoint(query), String.class);

        assertThat(response.getStatusCode())
                .isEqualTo(HttpStatus.BAD_REQUEST);
        verifyNoInteractions(reader);
    }

    private URI endpoint(String query) {
        return URI.create("http://127.0.0.1:"
                + managementPort + "/actuator/capacity" + query);
    }
}
```

`@MockitoBean` thay hoặc tạo bean service trong test context. Endpoint adapter thật vẫn chạy, nên mock không thay thế phần binding đang cần kiểm tra. Nếu có nhiều bean cùng kiểu, phải chỉ rõ bean hoặc qualifier phù hợp. [Spring Framework: MockitoBean](https://docs.spring.io/spring-framework/reference/6.2/testing/annotations/integration-spring/annotation-mockitobean.html).

Các ca input sai dùng response dạng chuỗi để kiểm tra status mà không khóa schema error body. Body lỗi có thể bị chi phối bởi error handler hoặc cấu hình server. Mục tiêu chính là HTTP 400 và không gọi service.

Mỗi test cần mock ở trạng thái sạch theo cấu hình reset của framework. Không chạy đồng thời các test cùng sửa mock hoặc trạng thái ứng dụng mà chưa có cơ chế cô lập.

## 7. Vì sao gọi Java trực tiếp chưa đủ?

Một lời gọi như sau bỏ qua cơ chế chuyển query sang int:

```java
endpoint.read("orders", 3, true);
```

Java compiler đã bảo đảm kiểu đối số khi gọi trực tiếp. Cách này không kiểm tra được request `maxEntries=abc`, cũng không kiểm tra metadata tên tham số, đường HTTP hoặc expose endpoint.

Unit test vẫn hữu ích cho những việc như:

- Tham số tùy chọn được operation chuyển thành mặc định nào.
- Service nhận đúng đối số đã được xác định.
- Lỗi nghiệp vụ được adapter xử lý theo thiết kế.

Integration test cần đi qua request thật để kiểm tra những lớp còn lại. Đừng tạo một controller giả chỉ để nhận query thay endpoint rồi kết luận Actuator đã bind đúng.

## 8. Phân biệt thiếu, rỗng, null và sai kiểu

Những đầu vào này không tương đương:

```text
Không có query key pool
pool=
pool=%20%20
```

Một tham số `String` bắt buộc nói rằng phải có giá trị theo cơ chế binding; nó không tự tạo quy tắc nghiệp vụ “không được rỗng hoặc chỉ có khoảng trắng”. Cần kiểm tra thực tế cách transport và converter biểu diễn các trường hợp biên, rồi áp dụng chính sách rõ ràng.

Tương tự, với JSON:

```json
{}
```

khác với:

```json
{
  "pool": null
}
```

và khác với:

```json
{
  "pool": ""
}
```

Không gộp cả ba vào một test tên “missing” nếu chúng cần hợp đồng khác nhau. Với primitive như int, việc không có giá trị, null hoặc không chuyển được đều cần được kiểm tra theo đường input thật; không suy rằng primitive sẽ tự nhận 0 từ HTTP chỉ vì đó là giá trị mặc định của field Java.

Với số, chia thêm các nhóm:

- Không phân tích được thành số nguyên.
- Vượt miền biểu diễn của int.
- Phân tích được nhưng vi phạm miền nghiệp vụ, như âm hoặc vượt giới hạn cho phép.

Chỉ hai nhóm đầu thuộc bài kiểm tra chuyển kiểu của ví dụ. Nhóm cuối cần quy tắc validation được thực hiện và test riêng.

## 9. Kiểm tra nghiệp vụ không phải tự động có từ chữ ký operation

Ví dụ, yêu cầu nghiệp vụ có thể quy định:

```text
pool phải nằm trong danh sách được hỗ trợ
maxEntries phải từ 1 tới 100
```

Một `String` và một `int` trong chữ ký chưa thể hiện đầy đủ hai điều này. Cần đặt validation ở adapter hoặc service theo thiết kế và định nghĩa lỗi được xuất thành HTTP thế nào.

Không mặc định ném `IllegalArgumentException` từ service sẽ luôn tạo HTTP 400 như lỗi binding. Ngoại lệ nghiệp vụ đã đi qua operation là nhánh khác với việc Actuator từ chối input trước lúc gọi method. Mapping lỗi cần được kiểm tra rõ ràng.

Nếu dùng Bean Validation, method validation, converter hoặc web-specific extension, phải xác nhận cơ chế đó thật sự được áp dụng cho bean và đường invocation hiện tại. Không suy mọi annotation của MVC controller có hiệu lực tương tự trên một `@Endpoint` công nghệ trung lập.

Test validation nên nêu thêm tác động:

- Có được gọi dependency ngoài không?
- Có ghi thay đổi trước khi phát hiện input sai không?
- Thông tin lỗi có tiết lộ tên tài nguyên hoặc nội dung nhạy cảm không?

Một lỗi 400 trả sau khi đã thay đổi cấu hình không đáp ứng hợp đồng “từ chối mà không có side effect”.

## 10. Mở rộng sang @WriteOperation và JSON body

Một write operation có thể nhận những tham số đơn giản từ thuộc tính gốc của JSON:

```java
@WriteOperation
public Map<String, Object> configure(
        String pool,
        int maxEntries,
        @Nullable Boolean includeInactive) {
    // Gọi service thay đổi cấu hình theo hợp đồng đã thiết kế.
    return Map.of("accepted", true);
}
```

Đây là đoạn minh họa mapping, không phải implementation nghiệp vụ hoàn chỉnh. Request tương ứng:

```http
POST /actuator/capacity
Content-Type: application/json

{
  "pool": "orders",
  "maxEntries": 3,
  "includeInactive": true
}
```

Không bọc các field trong một object `request` rồi kỳ vọng nó tự được trải thành tham số của operation. Custom endpoint công nghệ trung lập không hỗ trợ tùy ý một DTO phức tạp như mô hình controller MVC; cần tuân theo kiểu input mà Actuator hỗ trợ. [Spring Boot: Custom Endpoint Input](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html#actuator.endpoints.implementing-custom.receiving-input).

Ma trận write cần thêm:

| Trường hợp | Mục tiêu assertion |
|---|---|
| JSON đủ field, đúng kiểu | Operation được gọi với đối số đúng và trả status/body theo hợp đồng. |
| Thiếu field bắt buộc | 400, service thay đổi không được gọi. |
| Field số là chuỗi không hợp lệ | 400, không có side effect. |
| Body JSON lỗi cú pháp | Bị từ chối trước nghiệp vụ, theo đường parser HTTP. |
| Content-Type không được hỗ trợ | Lỗi media type theo mapping thực tế, không gọi nhầm là sai kiểu tham số. |
| Không có quyền hoặc CSRF không hợp lệ | Lỗi security, kiểm tra riêng với bài binding. |

Với operation không trả giá trị, write có thể dùng HTTP 204 thay vì 200 theo quy tắc response của Actuator. Vì vậy, assertion phải dựa trên chữ ký và hợp đồng, không dùng một status cố định cho mọi operation.

Khi kiểm tra POST qua HTTP thật, `@WithMockUser` ở thread test không tự tạo authentication cho request mạng. Cần gửi credentials, token hoặc session và CSRF phù hợp. Không disable toàn bộ security để che một lỗi quyền truy cập trong test.

## 11. Mở rộng sang selector trong đường dẫn

Giả sử operation có một tham số selector:

```java
@ReadOperation
public Map<String, Object> read(
        @Selector String pool,
        int maxEntries) {
    return reader.read(pool, maxEntries, false);
}
```

Đường request có thể là:

```text
GET /actuator/capacity/orders?maxEntries=3
```

`pool` lúc này đến từ path segment. Thiếu đoạn `orders` có thể là không khớp route của operation, khác với thiếu một query parameter trên route đã được chọn.

Vì vậy, phân biệt:

- Path không khớp selector: kiểm tra routing và endpoint path.
- Query bắt buộc thiếu sau khi route đã khớp: kiểm tra binding.
- Giá trị selector có kiểu cần chuyển đổi nhưng không chuyển được: kiểm tra converter tương ứng.

Nếu endpoint có nhiều operation hoặc fallback khác, status khi thiếu path phải được xác nhận theo tập mapping thực tế. Không mặc định mọi loại “thiếu tham số” đều trả 400.

## 12. Các ca biên cần chọn theo hợp đồng thực tế

Sau ma trận chính, có thể chọn thêm những ca có nguy cơ thực tế:

- Tham số bị lặp trong query.
- Tham số không được operation nhận biết.
- Khoảng trắng, Unicode hoặc ký tự cần URL encoding.
- Số ở ranh giới miền int hoặc miền nghiệp vụ.
- Tham số enum hoặc kiểu riêng có converter.
- Giá trị null cho tham số tùy chọn trong JSON.
- Nhiều input sai cùng lúc và chính sách thông báo lỗi.

Không giả định tham số thừa tự bị từ chối. Nếu hợp đồng yêu cầu strict input, phải có cơ chế thực thi và test riêng. Tương tự, một conversion service hỗ trợ biểu diễn linh hoạt không tự là lỗi nếu API chưa quy định định dạng hẹp hơn.

Khi tạo URL từ dữ liệu không cố định, dùng URI builder hoặc công cụ encoding đúng cách. Nối chuỗi chỉ phù hợp các query ASCII đã biết trong ví dụ. Ký tự `&`, `+` hoặc `/` có thể đổi nghĩa request nếu không được encode theo đúng vị trí.

Nếu có converter tùy chỉnh, kiểm tra chính converter ở unit test và có một vài HTTP test chứng minh converter được đăng ký cho endpoint. Một bean converter chung không nhất thiết được chọn theo cách mong muốn nếu endpoint cần cấu hình conversion riêng.

## 13. Làm assertion đủ mạnh và ổn định

Một assertion tốt cho input hợp lệ cần kiểm tra cả kết quả và đối số mà service nhận. Việc nhận 200 nhưng service được gọi với mặc định sai vẫn là lỗi.

Một assertion tốt cho input thiếu hoặc sai kiểu cần:

```text
Đúng HTTP status theo hợp đồng
+
Không gọi service gây tác động
+
Không rò rỉ chi tiết nội bộ không được phép
```

Không cần khóa nguyên văn mọi thông báo exception của framework nếu đó không phải API công khai đã cam kết. Thông báo có thể thay đổi theo phiên bản trong khi status và hành vi từ chối vẫn đúng.

Nếu ứng dụng có error envelope riêng cho đường này, có thể assert mã lỗi ổn định và những field bắt buộc. Trước hết phải xác nhận error handler đó thật sự xử lý endpoint Actuator; một `@ControllerAdvice` cho controller nghiệp vụ không tự là bằng chứng cho mọi hạ tầng endpoint.

Không dùng một assertion chấp nhận cả 400, 404 và 500 để làm test ít lỗi. Những status đó thường biểu thị các lớp lỗi khác nhau và cần được chẩn đoán riêng.

## 14. Chẩn đoán khi test không như kỳ vọng

| Hiện tượng | Hướng kiểm tra |
|---|---|
| Input hợp lệ cũng bị từ chối | Tên tham số giữ được chưa, đúng query/body, đúng kiểu và đúng chữ hoa/thường không? |
| 404 thay vì 400 | Endpoint có tồn tại, expose, đúng management port và route selector không? |
| 401/403 thay vì 400 | Request đã có quyền và CSRF thích hợp chưa? |
| Sai kiểu nhưng service vẫn được gọi | Có thật sự đi qua Actuator binding, converter có chấp nhận giá trị đó không? |
| Không có input tùy chọn nhưng lỗi | Nullable annotation và kiểu wrapper đã được dùng đúng chưa? |
| Test chạy riêng đậu, chạy chung lỗi | Mock interaction hoặc state còn từ test khác, chạy song song, context cache. |
| POST luôn thất bại dù field đúng | HTTP method, Content-Type, JSON shape và security. |
| Chỉ artifact CI lỗi binding | Cấu hình compiler của endpoint thật có giữ parameter names không? |
| Nhận 200 nhưng không thấy body | Operation hoặc service có trả null, bị stub thiếu hoặc return type khác không? |

Mỗi lần chẩn đoán nên bắt đầu bằng request thực và response status. Không đổi implementation để chấp nhận input sai chỉ vì một test đang gọi nhầm đường hoặc nhầm cổng.

## 15. Tự kiểm tra cách hiểu

**Vì sao test gọi trực tiếp method bằng int không kiểm tra được request maxEntries=abc?**

Vì lời gọi Java đã bỏ qua lớp lấy input HTTP và chuyển kiểu. Cần gửi request qua endpoint thật để kiểm tra ranh giới đó.

**Tham số Boolean có tự tùy chọn chỉ vì là wrapper không?**

Không nên suy vậy. Cần nullable annotation được Actuator nhận biết theo phiên bản và định nghĩa mặc định rõ trong mã.

**Một request trả 400 đã đủ để chứng minh không có side effect chưa?**

Chưa. Cần kiểm tra service hoặc trạng thái bị tác động. Một lỗi được tạo ở sau operation không giống lỗi từ chối trước invocation.

**Số -1 có phải lỗi sai kiểu int không?**

Không. Nó có thể chuyển thành int bình thường. Việc có cho phép -1 hay không thuộc validation nghiệp vụ.

**Thiếu selector path có luôn giống thiếu query bắt buộc không?**

Không. Thiếu path có thể khiến route không khớp; thiếu query trên operation đã chọn là một lỗi binding khác.

**Có thể dùng response error body của framework làm chuỗi cố định cho mọi phiên bản không?**

Không nên, trừ khi đó là hợp đồng được ứng dụng chủ động quản lý. Ưu tiên status, mã lỗi ổn định và bằng chứng không gọi nghiệp vụ.

Kiểm thử input của custom Actuator endpoint cần đi từ hợp đồng tham số tới request thật. Giữ riêng lỗi mapping, lỗi chuyển kiểu và lỗi nghiệp vụ giúp bộ test chỉ ra đúng lớp sai, đồng thời bảo đảm dữ liệu bị từ chối không âm thầm đi vào operation quản trị.