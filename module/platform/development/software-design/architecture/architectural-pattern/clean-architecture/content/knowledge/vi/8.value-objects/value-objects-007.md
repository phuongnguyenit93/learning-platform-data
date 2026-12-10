# Chuyển đổi Value Object tại biên API và lưu trữ mà không làm lộ chi tiết miền

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **Value Object (VO)** với dữ liệu truyền qua API, DTO của use case và biểu diễn dữ liệu trong cơ sở dữ liệu.
2. Giải thích lý do cần **ánh xạ tại boundary/adapter** thay vì truyền trực tiếp đối tượng HTTP, ORM hoặc database vào domain.
3. Thiết kế chuyển đổi hai chiều giữa JSON, Money/Value Object và bản ghi lưu trữ mà vẫn bảo toàn bất biến, đơn vị đo và ý nghĩa nghiệp vụ.
4. Xác định trách nhiệm xác thực cấu trúc, kiểm tra bất biến, phân quyền, chuẩn hóa dữ liệu và biểu diễn lỗi ở từng lớp.
5. Đề xuất kiểm thử round-trip, trường hợp biên, dữ liệu lưu trữ không hợp lệ và kiểm thử Dependency Rule để giữ lõi độc lập với framework.

## 1. Vấn đề: cùng một giá trị nhưng nhiều cách biểu diễn

Trong một ứng dụng quản lý ngân sách cá nhân, người dùng có thể cập nhật **hạn mức chi tiêu tháng**. Mức tiền 2.500.000 VND có thể đi qua hệ thống với nhiều hình dạng:

- **JSON của API:** đối tượng có hai trường amount và currency.
- **Đầu vào của use case:** một BudgetId cùng với Money do ứng dụng sở hữu.
- **Domain Value Object:** Money bất biến, chỉ đại diện số tiền hợp lệ theo quy tắc miền.
- **Dữ liệu lưu trữ:** một cột limit_vnd kiểu BIGINT trong bảng budgets.
- **JSON trả ra:** một cấu trúc ổn định, được quyết định theo hợp đồng API.

Nếu sử dụng một class duy nhất cho tất cả các vai trò, domain có thể phải chứa annotation JSON, kiểu của ORM, tên cột hoặc quy tắc định dạng do client yêu cầu. Mỗi lần đổi giao thức, database hay framework, lớp miền có nguy cơ phải thay đổi.

**Clean Architecture giải quyết điều này bằng ranh giới chuyển đổi:** phần bên ngoài hiểu định dạng kỹ thuật; phần bên trong chỉ hiểu giá trị có ý nghĩa nghiệp vụ. Adapter chuyển đổi trước khi gọi use case và sau khi nhận kết quả.

Đây là một ứng dụng trực tiếp của **Dependency Rule**: phụ thuộc mã nguồn hướng từ interface adapter và infrastructure vào application/domain. Domain không cần import HTTP request, JSON parser, JDBC ResultSet hoặc JPA entity.

## 2. Value Object và các mô hình ở hai phía boundary

Một **Value Object** được định danh bằng **giá trị/ngữ nghĩa của nó**, không bằng identity độc lập như entity. Nó thường bất biến, có quy tắc hợp lệ ngay từ lúc tạo và công bố các phép toán theo ngôn ngữ miền.

| Loại mô hình | Ai sở hữu? | Mục đích | Ví dụ |
| --- | --- | --- | --- |
| **Domain VO** | Domain | Biểu diễn giá trị, bất biến, phép toán nghiệp vụ | Money, EmailAddress, DateRange |
| **Entity** | Domain | Giữ danh tính và vòng đời; có thể chứa VO | Budget với BudgetId và Money |
| **Input/output model** | Application | Hợp đồng một use case cụ thể | ChangeBudgetLimit.Input, ChangeBudgetLimit.Output |
| **Transport DTO** | Inbound/outbound adapter | Hợp đồng REST, GraphQL, message, CLI | MoneyJson, BudgetLimitRequest |
| **Persistence record/entity** | Persistence adapter | Hợp đồng với schema, ORM, driver | BudgetRow, cột limit_vnd BIGINT |

**Có thể có thông tin giống nhau giữa các mô hình, nhưng chúng thay đổi vì lý do khác nhau.** Domain Money thay đổi khi nghiệp vụ cho phép thêm đơn vị tiền hoặc cách làm tròn; MoneyJson thay đổi nếu API cần tương thích client cũ; BudgetRow thay đổi khi schema được migration.

Không phải lúc nào cũng cần tạo đủ mọi loại DTO. Ranh giới có ích khi dữ liệu đi qua các bên có quyền thay đổi độc lập hoặc nơi một framework có thể làm rò rỉ phụ thuộc. Không nên tạo lớp chỉ để chuyền dữ liệu qua nhiều tầng mà không bảo vệ hợp đồng nào.

### Ba dạng “rò rỉ” cần phân biệt

1. **Rò rỉ phụ thuộc:** domain import ResponseEntity, JsonNode, ResultSet, JpaRepository hoặc annotation của framework.
2. **Rò rỉ cấu trúc:** API trực tiếp serialize entity/VO, để tên property nội bộ và quan hệ aggregate trở thành hợp đồng công khai.
3. **Rò rỉ thông tin:** API/log trả những trường nội bộ, dữ liệu nhạy cảm, thông điệp exception hoặc chi tiết database không cần thiết.

Một VO bất biến vẫn có thể gây rò rỉ dạng (2) hoặc (3) nếu bị serialize trực tiếp. Việc VO “an toàn để đọc” không có nghĩa mọi trường của nó nên được công bố cho mọi client.

## 3. Ví dụ xuyên suốt: cập nhật hạn mức chi tiêu bằng Money

Giả sử hệ thống hiện chỉ hỗ trợ **VND nguyên đơn vị**, không hỗ trợ tiền lẻ và không quy đổi ngoại tệ. Chính sách giả định: hạn mức chi tiêu tháng phải từ **10.000 VND đến 100.000.000 VND**, kể cả hai đầu.

API bên ngoài nhận:

~~~http
PUT /v1/budgets/B-42/limit
Content-Type: application/json

{
  "limit": {
    "amount": "2500000",
    "currency": "VND"
  }
}
~~~

API trả về khi thành công:

~~~json
{
  "budgetId": "B-42",
  "limit": {
    "amount": "2500000",
    "currency": "VND"
  }
}
~~~

Trường amount được biểu diễn bằng **chuỗi chữ số thập phân không dấu**, vì JSON number và một số runtime client (đặc biệt JavaScript Number) có giới hạn chính xác số nguyên. Quy ước nhận chuỗi còn làm rõ việc API không chấp nhận ký hiệu khoa học hoặc dấu phân tách hàng nghìn. Hợp đồng này là **lựa chọn ở API**; domain không phải lưu số tiền bằng String.

Đây là chính sách giả định để minh họa kiến trúc; trong dự án thật cần xác nhận đơn vị tiền, giới hạn, quy tắc làm tròn, phiên bản hợp đồng và cách client xử lý dữ liệu.

### Dòng dữ liệu và hướng phụ thuộc

~~~mermaid
flowchart TB
    CLIENT["Client: JSON amount + currency"]
    HTTP["HTTP controller và MoneyJsonMapper"]
    UC["ChangeBudgetLimit use case"]
    DOMAIN["Money VO và Budget entity"]
    PORT["BudgetRepository port"]
    DBADAPTER["JDBC/JPA adapter và BudgetRow mapper"]
    DB[("budgets: limit_vnd BIGINT")]

    CLIENT --> HTTP
    HTTP -->|"BudgetId + Money"| UC
    UC --> DOMAIN
    UC --> PORT
    DBADAPTER -->|"implements"| PORT
    DBADAPTER --> DB
    HTTP -->|"JSON response"| CLIENT
~~~

Các mũi tên request cho thấy **luồng thực thi**. Về **phụ thuộc mã nguồn**, HTTP adapter import kiểu application/domain; database adapter triển khai BudgetRepository do application sở hữu. Use case, entity và VO không import các adapter. Composition root ghép controller, use case và repository thực tế.

## 4. Domain: Money là giá trị, không phải JSON hay hàng dữ liệu

Trong ví dụ VND-only, Money đại diện số VND không âm. Hạn mức tối thiểu/tối đa là chính sách của Budget, không phải giới hạn áp cho mọi Money; ví dụ phí 0 VND hoặc số dư 0 VND vẫn là giá trị hợp lệ ở một ngữ cảnh khác.

~~~java
// domain/Money.java — Java 17+
package domain;

import java.util.Objects;

public record Money(long amountVnd) {
    public Money {
        if (amountVnd < 0) {
            throw new IllegalArgumentException("NEGATIVE_AMOUNT");
        }
    }

    public static Money vnd(long amount) {
        return new Money(amount);
    }

    public Money plus(Money other) {
        Objects.requireNonNull(other, "other");
        try {
            return new Money(Math.addExact(amountVnd, other.amountVnd()));
        } catch (ArithmeticException ex) {
            throw new IllegalArgumentException("AMOUNT_OVERFLOW", ex);
        }
    }
}
~~~

Những thuộc tính quan trọng của Money:

- **Bất biến:** không có setter. Record lưu long bất biến; phép plus trả đối tượng mới.
- **Value equality:** hai Money có cùng amountVnd bằng nhau theo equals/hashCode của record.
- **Hợp lệ ngay khi tạo:** không tồn tại Money âm thông qua constructor hợp lệ.
- **Đúng đơn vị:** ở thiết kế này, Money chỉ đại diện VND, nên tên amountVnd làm rõ ngữ nghĩa.
- **Không phụ thuộc kỹ thuật:** không có import Spring, Jackson, JPA, SQL hay API DTO.

Nếu mở rộng đa tiền tệ, cần thiết kế Money chứa Currency và số đơn vị nhỏ nhất, hoặc dùng decimal với quy tắc scale/rounding rõ ràng. Không được cộng 100 USD với 100 VND hay giả định tất cả tiền tệ có hai chữ số thập phân. Việc thêm khả năng đó là **thay đổi phạm vi miền**, không chỉ đổi kiểu cột.

### Entity sở hữu điều kiện của hạn mức

~~~java
// domain/BudgetId.java
package domain;

public record BudgetId(String value) {
    public BudgetId {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("INVALID_BUDGET_ID");
        }
    }
}
~~~

~~~java
// domain/Budget.java
package domain;

import java.util.Objects;

public final class Budget {
    private static final long MIN_LIMIT_VND = 10_000;
    private static final long MAX_LIMIT_VND = 100_000_000;

    private final BudgetId id;
    private Money limit;

    public Budget(BudgetId id, Money initialLimit) {
        this.id = Objects.requireNonNull(id, "id");
        changeLimit(initialLimit);
    }

    public BudgetId id() {
        return id;
    }

    public Money limit() {
        return limit;
    }

    public void changeLimit(Money proposed) {
        Objects.requireNonNull(proposed, "proposed");
        long value = proposed.amountVnd();
        if (value < MIN_LIMIT_VND || value > MAX_LIMIT_VND) {
            throw new LimitOutOfRange();
        }
        limit = proposed;
    }

    public static final class LimitOutOfRange
            extends RuntimeException {}
}
~~~

Budget thay hạn mức qua hành vi **changeLimit**. Controller không có setLimitVnd để gán bất kỳ dữ liệu nào; domain kiểm tra miền giá trị. Kiểu Money được dùng trong entity như một phần của mô hình nghiệp vụ, không bị trộn với JSON hoặc cấu trúc bảng.

**Điểm cần suy xét khi khôi phục dữ liệu cũ:** constructor kiểm tra giới hạn hiện hành. Nếu bản ghi trước đây hợp lệ theo chính sách cũ nhưng hiện nằm ngoài khoảng này, quá trình tải có thể thất bại. Nhóm phải quyết định chính sách lịch sử/migration thay vì lén bỏ qua validation hoặc mở setter để ép nạp dữ liệu không hợp lệ.

## 5. Application: use case và port không biết HTTP hoặc SQL

Use case nhận những kiểu có ý nghĩa đối với ứng dụng. Input/output model có thể dùng VO của domain vì application được phép phụ thuộc vào domain.

~~~java
// application/BudgetRepository.java
package application;

import domain.Budget;
import domain.BudgetId;
import java.util.Optional;

public interface BudgetRepository {
    Optional<Budget> findById(BudgetId id);
    void save(Budget budget);
}
~~~

~~~java
// application/ChangeBudgetLimit.java
package application;

import domain.Budget;
import domain.BudgetId;
import domain.Money;
import java.util.Objects;

public final class ChangeBudgetLimit {
    private final BudgetRepository repository;

    public ChangeBudgetLimit(BudgetRepository repository) {
        this.repository = Objects.requireNonNull(repository);
    }

    public record Input(BudgetId budgetId, Money newLimit) {}
    public record Output(BudgetId budgetId, Money limit) {}

    public static final class NotFound extends RuntimeException {}

    public Output execute(Input input) {
        Objects.requireNonNull(input, "input");
        Budget budget = repository.findById(input.budgetId())
            .orElseThrow(NotFound::new);

        budget.changeLimit(input.newLimit());
        repository.save(budget);

        return new Output(budget.id(), budget.limit());
    }
}
~~~

Repository port nêu **ứng dụng cần tìm và lưu Budget**; nó không nhận JdbcConnection, EntityManager, Pageable hoặc BudgetRow. Use case biết Money và hành vi changeLimit, nhưng không biết API nhận amount là String hay database lưu BIGINT.

Ví dụ rút gọn giả định quyền cập nhật đã được use case bảo đảm ở phạm vi ứng dụng. Trong sản phẩm thật, use case cần kiểm tra người dùng có quyền sửa đúng Budget, có thể thông qua một port đọc quyền sở hữu; HTTP adapter chỉ cung cấp danh tính đã được xác thực. Cơ chế lưu cũng cần bảo vệ cập nhật đồng thời, được xét ở phần sau.

## 6. API adapter: DTO là hợp đồng giao tiếp, mapper là cổng chuyển đổi

Controller HTTP không nên nhận domain Money trực tiếp bằng cơ chế deserialize tự động rồi để Jackson quyết định cách khởi tạo, lỗi và tên property. Hãy dùng DTO thể hiện rõ hợp đồng bên ngoài:

~~~java
// adapters/http/MoneyJson.java
package adapters.http;

public record MoneyJson(String amount, String currency) {}
~~~

~~~java
// adapters/http/ChangeLimitRequest.java
package adapters.http;

public record ChangeLimitRequest(MoneyJson limit) {}
~~~

~~~java
// adapters/http/ChangeLimitResponse.java
package adapters.http;

public record ChangeLimitResponse(
    String budgetId,
    MoneyJson limit
) {}
~~~

Các DTO nằm trong HTTP adapter. Domain không biết tên JSON amount, currency hay ý nghĩa version của API. Nếu client tương lai cần thêm formattedAmount hoặc đổi cách biểu diễn, nhóm có thể điều chỉnh DTO/mapper mà vẫn giữ Money nếu ngữ nghĩa số tiền không đổi.

### Mapper đầu vào/đầu ra cho VND

~~~java
// adapters/http/MoneyJsonMapper.java
package adapters.http;

import domain.Money;

public final class MoneyJsonMapper {
    public static final class InvalidMoneyPayload
            extends RuntimeException {}

    public Money toDomain(MoneyJson source) {
        if (source == null
                || !"VND".equals(source.currency())
                || source.amount() == null
                || !source.amount().matches("0|[1-9][0-9]*")) {
            throw new InvalidMoneyPayload();
        }

        final long parsed;
        try {
            parsed = Long.parseLong(source.amount());
        } catch (NumberFormatException ex) {
            throw new InvalidMoneyPayload();
        }
        return Money.vnd(parsed);
    }

    public MoneyJson toJson(Money money) {
        return new MoneyJson(
            Long.toString(money.amountVnd()), "VND"
        );
    }
}
~~~

Lưu ý những quyết định ở adapter:

- Chuỗi **"2500000"** hợp lệ; các dạng **"2,500,000"**, **"2500000.00"**, **"2.5e6"**, **"02500000"** bị từ chối theo hợp đồng đã chọn.
- Số quá giới hạn long bị từ chối ngay khi parse; không để tràn số hoặc âm thầm làm tròn.
- Currency phải khớp **VND**, không suy đoán đơn vị khi field thiếu.
- Mapper chuyển dữ liệu **cú pháp** thành Money; Budget tiếp tục kiểm tra **quy tắc nghiệp vụ** từ 10.000 đến 100.000.000 VND.
- Chiều ngược lại chủ động chọn field JSON, không serialize nguyên đối tượng miền.

Quy ước không nhận số 0 đứng đầu là **lựa chọn API**, không phải bất biến của Money: Money.vnd(2500000) chỉ quan tâm giá trị. Nếu muốn thân thiện với các client khác, có thể nới định dạng ở mapper mà không sửa entity/use case.

### Controller nối DTO với use case

~~~java
// adapters/http/ChangeLimitHandler.java
package adapters.http;

import application.ChangeBudgetLimit;
import domain.BudgetId;
import domain.Money;

public final class ChangeLimitHandler {
    private final ChangeBudgetLimit useCase;
    private final MoneyJsonMapper mapper;

    public ChangeLimitHandler(
            ChangeBudgetLimit useCase, MoneyJsonMapper mapper) {
        this.useCase = useCase;
        this.mapper = mapper;
    }

    // Framework cụ thể có thể gọi phương thức này từ một route.
    public ChangeLimitResponse handle(
            String budgetId, ChangeLimitRequest request) {
        if (request == null) {
            throw new MoneyJsonMapper.InvalidMoneyPayload();
        }
        BudgetId id = new BudgetId(budgetId);
        Money money = mapper.toDomain(request.limit());

        ChangeBudgetLimit.Output result = useCase.execute(
            new ChangeBudgetLimit.Input(id, money)
        );
        return new ChangeLimitResponse(
            result.budgetId().value(),
            mapper.toJson(result.limit())
        );
    }
}
~~~

Handler chỉ cần các kiểu thuộc application/domain và DTO của HTTP adapter. Một controller Spring hay handler Express cụ thể có thể được tạo ở vòng ngoài để gắn route, parse body, lấy danh tính và chuyển exception thành HTTP response. **Không đưa annotation framework vào ChangeBudgetLimit hoặc Money.**

### Ranh giới lỗi phải rõ

| Tình huống | Nơi phát hiện | Cách biểu diễn hợp lý ở HTTP |
| --- | --- | --- |
| JSON không parse được; thiếu limit | HTTP adapter / validation | 400 Bad Request |
| Amount sai định dạng, quá miền biểu diễn long hoặc currency không hỗ trợ | MoneyJsonMapper | 400 Bad Request |
| Amount đúng định dạng nhưng ngoài giới hạn hạn mức | Budget.changeLimit | 422 Unprocessable Content (hoặc mã 4xx đã thống nhất) |
| Budget không tồn tại | ChangeBudgetLimit | 404 Not Found |
| Không có quyền sửa ngân sách | Chính sách ứng dụng, dựa trên danh tính xác thực | 403 hoặc phản hồi được quy định để tránh tiết lộ tồn tại tài nguyên |
| Bản ghi database lỗi, mất kết nối | Persistence adapter | Lỗi máy chủ/khả năng retry; không lộ SQL/stack trace |

Ví dụ phản hồi lỗi công khai có thể là:

~~~json
{
  "code": "LIMIT_OUT_OF_RANGE",
  "message": "Hạn mức phải nằm trong khoảng cho phép."
}
~~~

Không nên tự động gửi class name, stack trace, SQL, tên cột hoặc toàn bộ thuộc tính domain ra API. **Mã lỗi bên ngoài** là một hợp đồng có thể phiên bản hóa, không bắt buộc trùng nguyên văn tên exception trong domain.

## 7. Persistence adapter: chuyển VO thành hàng dữ liệu và ngược lại

Giả sử schema đơn giản:

~~~sql
CREATE TABLE budgets (
    id VARCHAR(64) PRIMARY KEY,
    limit_vnd BIGINT NOT NULL
);
~~~

Một bản ghi lưu trữ có thể được biểu diễn tại adapter bằng:

~~~java
// adapters/persistence/BudgetRow.java
package adapters.persistence;

record BudgetRow(String id, long limitVnd) {}
~~~

Mapper dữ liệu thuộc adapter:

~~~java
// adapters/persistence/BudgetRowMapper.java
package adapters.persistence;

import domain.Budget;
import domain.BudgetId;
import domain.Money;

final class BudgetRowMapper {
    Budget toDomain(BudgetRow row) {
        return new Budget(
            new BudgetId(row.id()),
            Money.vnd(row.limitVnd())
        );
    }

    BudgetRow toRow(Budget budget) {
        return new BudgetRow(
            budget.id().value(),
            budget.limit().amountVnd()
        );
    }
}
~~~

Ví dụ này cho thấy hai chiều:

1. **Đọc:** row.id và row.limitVnd → BudgetId, Money → Budget có bất biến hợp lệ.
2. **Ghi:** BudgetId và Money → chuỗi ID và số nguyên → lệnh lưu của driver.

Lớp application không nhìn thấy BudgetRow hay cột limit_vnd. Repository adapter có thể dùng JDBC, JPA, jOOQ hoặc thư viện khác, miễn là thực hiện đúng BudgetRepository. Nếu đổi BIGINT thành NUMERIC, việc đọc/ghi bằng BigDecimal và chuyển đổi exact nằm ở adapter; domain Money vẫn có thể giữ long nếu yêu cầu nghiệp vụ VND nguyên đơn vị không thay đổi.

### Cẩn thận khi đọc dữ liệu từ driver

Khi đọc BIGINT có thể null từ ResultSet, gọi getLong có thể trả 0; cần kiểm tra wasNull() hoặc lấy nullable object trước khi tạo VO. Dù schema đặt NOT NULL, dữ liệu cũ, view hoặc truy vấn khác vẫn phải được đánh giá theo hợp đồng thực tế. **Không được biến NULL thành 0 một cách âm thầm** nếu giá trị 0 có ý nghĩa nghiệp vụ khác.

Tương tự, nếu dùng NUMERIC:

~~~java
// Trong persistence adapter, nơi đọc một giá trị NUMERIC:
java.math.BigDecimal fromDb = resultSet.getBigDecimal("limit_vnd");
if (fromDb == null) {
    throw new IllegalStateException("MISSING_LIMIT");
}
long exactVnd = fromDb.longValueExact();
Money amount = Money.vnd(exactVnd);
~~~

longValueExact tránh làm tròn âm thầm khi database chứa giá trị lẻ hoặc quá miền của long. Adapter cần phân loại dữ liệu hỏng, lỗi schema hoặc lỗi chuyển đổi thành sự cố lưu trữ có thể quan sát được, **không biến chúng thành lỗi nhập liệu 400 của người dùng**.

### Database constraint không thay thế domain invariant

Có thể bổ sung CHECK (limit_vnd >= 0) để bảo vệ dữ liệu lưu trữ khỏi giá trị âm. Tuy nhiên, **chính sách hạn mức 10.000–100.000.000 VND vẫn được diễn đạt trong Budget**. Nếu nhân bản cả hai giới hạn vào database để chống dữ liệu sai khi có nhiều writer, thay đổi chính sách cần cập nhật đồng bộ và triển khai migration có kiểm soát.

Không dùng trigger hoặc stored procedure làm nơi duy nhất xác định quy tắc nghiệp vụ mà ứng dụng không biết. Nếu có writer khác, cần xác định cách bảo đảm cùng bất biến ở mọi luồng.

### ORM entity là biểu diễn lưu trữ

Với JPA, có thể dùng lớp BudgetJpaEntity riêng chứa @Entity/@Table, id và limitVnd rồi ánh xạ thành Budget qua BudgetRowMapper hoặc mapper tương ứng. Những annotation và proxy/lazy loading nên ở persistence adapter. Không cần gắn @Entity lên Money hoặc khiến Money kế thừa lớp của ORM.

AttributeConverter của JPA có thể giúp chuyển Money ↔ Long tại tầng persistence. Nó là một **tiện ích adapter**, không phải lý do để domain import AttributeConverter. Cần cân nhắc mapping này có áp dụng đúng cho mọi nơi Money xuất hiện không, đặc biệt khi đơn vị tiền và quy tắc lưu trữ khác nhau.

## 8. Bảo toàn ngữ nghĩa trong chuyển đổi

Một phép chuyển đổi đúng cần giữ những điều nghiệp vụ thực sự quan tâm: **giá trị, đơn vị, độ chính xác, tính hợp lệ và ý nghĩa của việc thiếu dữ liệu**.

| Khía cạnh | Rủi ro khi chuyển đổi | Cách bảo vệ |
| --- | --- | --- |
| **Đơn vị tiền** | Client gửi USD nhưng backend mặc định VND | Trường currency rõ ràng, validate, không chuyển đổi ngầm |
| **Độ chính xác** | Dùng double khiến mất chính xác khi cộng/lưu | Số nguyên đơn vị nhỏ nhất hoặc decimal có quy tắc scale rõ |
| **Tràn số** | Chuỗi lớn bị cắt hoặc chuyển thành số xấp xỉ | Parse exact, kiểm tra overflow |
| **Null / thiếu field** | NULL bị coi là 0 hoặc là “giữ nguyên” | Tách rõ absent, null và giá trị hợp lệ |
| **Chuẩn hóa** | Đổi chữ hoa/thường, dấu cách làm thay đổi danh tính giá trị | Chọn chính sách chuẩn hóa theo miền và loại dữ liệu |
| **Làm tròn** | Adapter tự làm tròn 99,5 thành 100 | Dùng quy tắc làm tròn được nghiệp vụ xác nhận |
| **Vòng đời dữ liệu** | Hàng dữ liệu lịch sử không còn hợp lệ theo quy tắc mới | Migration/phiên bản hóa, báo lỗi dữ liệu, không nới bất biến âm thầm |
| **Lộ thông tin** | JSON serialize cả dữ liệu nội bộ, log ghi EmailAddress | DTO tối thiểu, lọc trường nhạy cảm, log an toàn |

### Không áp dụng một công thức cho mọi VO

**EmailAddress:** API có thể nhận chuỗi email, domain chuẩn hóa/kiểm tra theo quy tắc được xác nhận, database lưu canonical form. Không tự động đổi mọi phần email về chữ thường nếu điều đó chưa được xác nhận phù hợp; khi biểu diễn ra UI phải lưu ý PII và tránh để log mặc định in toàn bộ địa chỉ.

**DateRange:** API có thể nhận ngày ISO 8601; domain bảo đảm start ≤ end; database có thể lưu DATE hoặc TIMESTAMP. Phải xác định phạm vi là ngày lịch địa phương hay thời điểm trên trục thời gian. Chuyển Date sang Timestamp mà không có timezone rõ ràng có thể làm sai chính sách.

**Percentage:** API có thể nhận "12.5", domain lưu một giá trị tỷ lệ với chính sách precision; database có thể dùng DECIMAL. Không nhầm 12,5% với 0,125 hoặc tự động chia 100 ở nhiều nơi.

**PostalAddress:** đối tượng miền có thể gồm các phần hợp lệ và mã vùng đã chuẩn hóa; API hiển thị địa chỉ có thể rút gọn tùy vai trò. DTO trả về không cần công bố mọi thông tin nội bộ.

Kỹ thuật mapping tương tự nhau, nhưng **ngữ nghĩa và phép chuyển đổi hợp lệ là của từng miền**. Không nên viết một mapper “chuyển mọi thứ thành String” rồi bỏ qua những khác biệt này.

## 9. Trường hợp cập nhật một phần, thay đổi API và phiên bản hóa

Giả sử API hỗ trợ PATCH hạn mức. Cần phân biệt rõ:

- Trường limit **vắng mặt**: giữ nguyên hạn mức hay trả lỗi?
- Trường limit xuất hiện với **null**: xóa giá trị hay trả lỗi?
- Trường limit có amount "0": là số 0 hợp lệ với Money nhưng **không hợp lệ** với quy tắc của Budget.
- Currency bị bỏ trống: yêu cầu client gửi lại hay mặc định VND?

**Không đánh đồng absent/null/zero** khi đưa request vào domain. Nếu use case không có hành vi “xóa hạn mức”, không nên tạo Money null hoặc dùng 0 để biểu diễn xóa. Adapter phải diễn đạt đúng *ý định nghiệp vụ* thành command rõ ràng.

Trong quá trình đổi API từ:

~~~json
{ "limitVnd": 2500000 }
~~~

sang:

~~~json
{ "limit": { "amount": "2500000", "currency": "VND" } }
~~~

có thể dùng hai DTO/mapper ở hai phiên bản endpoint cùng gọi ChangeBudgetLimit. Domain Money và Budget không buộc phải thay đổi. Bất kỳ thay đổi nào đối với đơn vị hoặc giới hạn nghiệp vụ vẫn phải được xử lý ở miền theo yêu cầu, độc lập với việc versioning JSON.

Điều tương tự đúng cho migration database: adapter có thể tạm đọc hai schema và ghi theo chiến lược migration đã được kiểm soát. Việc tương thích là trách nhiệm boundary/hạ tầng; không để entity biết tên cột cũ và mới.

## 10. Kiểm thử tại mỗi ranh giới

Để xác minh việc chuyển đổi không làm sai ý nghĩa nghiệp vụ, nên có các nhóm kiểm thử khác nhau.

### 10.1. Unit test cho Value Object và entity

~~~java
// Minh họa kiểm thử JUnit 5, không cần Spring hoặc database.
import domain.Budget;
import domain.BudgetId;
import domain.Money;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class BudgetDomainTest {
    @Test
    void moneyUsesValueEquality() {
        assertEquals(Money.vnd(120_000), Money.vnd(120_000));
        assertNotEquals(Money.vnd(120_000), Money.vnd(130_000));
    }

    @Test
    void rejectedLimitDoesNotChangeBudget() {
        Budget budget = new Budget(
            new BudgetId("B-42"), Money.vnd(500_000)
        );

        assertThrows(
            Budget.LimitOutOfRange.class,
            () -> budget.changeLimit(Money.vnd(9_999))
        );
        assertEquals(Money.vnd(500_000), budget.limit());
    }

    @Test
    void limitsIncludeBothBoundaries() {
        Budget budget = new Budget(
            new BudgetId("B-42"), Money.vnd(10_000)
        );
        budget.changeLimit(Money.vnd(100_000_000));
        assertEquals(Money.vnd(100_000_000), budget.limit());
    }
}
~~~

Những kiểm thử này không quan tâm JSON hoặc kiểu cột. Chúng xác nhận bất biến, equality và quy tắc hạn mức. Có thể bổ sung kiểm thử Money.plus khi tổng bị tràn, Money âm và entity nhận null.

### 10.2. Unit test cho API mapper

~~~java
// Minh họa kiểm thử MoneyJsonMapper tại adapter HTTP.
import adapters.http.MoneyJson;
import adapters.http.MoneyJsonMapper;
import domain.Money;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class MoneyJsonMapperTest {
    private final MoneyJsonMapper mapper = new MoneyJsonMapper();

    @Test
    void mapsDecimalTextToMoneyAndBack() {
        Money money = mapper.toDomain(
            new MoneyJson("2500000", "VND")
        );
        assertEquals(Money.vnd(2_500_000), money);
        assertEquals(
            new MoneyJson("2500000", "VND"),
            mapper.toJson(money)
        );
    }

    @Test
    void rejectsUnsupportedCurrencyAndFormat() {
        assertThrows(
            MoneyJsonMapper.InvalidMoneyPayload.class,
            () -> mapper.toDomain(new MoneyJson("1000", "USD"))
        );
        assertThrows(
            MoneyJsonMapper.InvalidMoneyPayload.class,
            () -> mapper.toDomain(new MoneyJson("1e3", "VND"))
        );
    }
}
~~~

Các tình huống khác cần có: amount rỗng, null, dấu âm, số lẻ, số có dấu cộng, số 0 đầu, chuỗi vượt Long.MAX_VALUE, currency thiếu hoặc viết khác chữ hoa. Kiểm thử controller riêng cần bảo đảm lỗi domain không bị lộ nguyên stack trace.

### 10.3. Integration test cho persistence adapter

Với database kiểm thử, thực hiện ít nhất các tình huống:

1. Lưu Budget với hạn mức 2.500.000 VND, đọc lại bằng repository và xác nhận Money tương đương.
2. Thay hạn mức hợp lệ, đọc lại và xác nhận giá trị chính xác.
3. Nạp dữ liệu có limit_vnd NULL, âm hoặc ngoài khoảng (khi có dữ liệu cũ/bỏ constraint) và xác nhận xử lý lỗi dữ liệu rõ ràng.
4. Nếu dùng NUMERIC, kiểm tra số có phần thập phân hoặc vượt miền long phải bị phát hiện, không âm thầm làm tròn.
5. Khi có nhiều request cập nhật đồng thời, kiểm tra cơ chế version/locking hoặc transaction theo yêu cầu nhất quán.

Kiểm thử mapping trong bộ nhớ không thay thế integration test cho driver/ORM, vì các lỗi như precision, NULL, column mapping và transaction chỉ xuất hiện khi truy cập storage thật.

### 10.4. Thuộc tính round-trip và giới hạn của nó

Với một Money hợp lệ trong miền mà adapter hỗ trợ, ta mong:

~~~text
Money -> MoneyJson -> Money == Money ban đầu
Money -> BudgetRow -> Money == Money ban đầu
~~~

Equality là equality theo **giá trị**, không phải cùng tham chiếu object. Có thể dùng property-based test sinh nhiều giá trị không âm trong khoảng cho phép và kiểm tra round-trip.

Tuy nhiên, **không phải mọi biểu diễn đều phải round-trip tuyệt đối**: nếu API chỉ trả email đã ẩn bớt ký tự hoặc địa chỉ đã rút gọn, kết quả cố ý không đủ thông tin để tạo lại VO gốc. Khi đó kiểm thử phải xác minh hợp đồng bảo mật/hiển thị, chứ không ép round-trip cho dữ liệu đã che.

### 10.5. Kiểm thử Dependency Rule

Có thể dùng ArchUnit hoặc kiểm tra dependency của build/module để bảo đảm package domain/application không import:

- HTTP types, JSON parser hoặc annotation thuộc adapter.
- JDBC/JPA/ORM entity, repository implementation hay SQL driver.
- Các class trong package adapters, infrastructure hoặc bootstrap.

Ví dụ quy tắc bằng ArchUnit:

~~~java
// Giả sử đã cấu hình ArchUnit và importedClasses trong test.
noClasses()
    .that().resideInAnyPackage("..domain..", "..application..")
    .should().dependOnClassesThat()
    .resideInAnyPackage(
        "..adapters..",
        "org.springframework..",
        "jakarta.persistence..",
        "java.sql.."
    )
    .check(importedClasses);
~~~

Các pattern cần được điều chỉnh theo package thực tế. Kiểm tra tự động giúp phát hiện một annotation hoặc kiểu generic lẻn vào hợp đồng lõi sau này, ngay cả khi unit test nghiệp vụ vẫn chạy đúng.

## 11. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Trả domain Money trực tiếp từ controller và phụ thuộc serialize mặc định | API vô tình gắn với tên field nội bộ | Mapping sang MoneyJson/response DTO |
| Để use case nhận HttpServletRequest hoặc JsonNode | Application phụ thuộc framework và giao thức | Adapter parse/validate trước, truyền input model |
| Cho repository port trả BudgetJpaEntity | Lõi biết ORM, thay database ảnh hưởng use case | Port dùng entity/VO của domain |
| Lưu Money bằng double hoặc ép kiểu làm tròn ngầm | Mất chính xác hoặc sai đơn vị | Dùng biểu diễn exact, kiểm tra overflow/scale |
| Đưa tên cột và SQL vào Money | Thay schema buộc sửa domain | Mapping/SQL ở persistence adapter |
| Áp dụng regex JSON như bất biến của Money | Quy tắc giao thức làm méo mô hình miền | Regex ở adapter; domain xác thực giá trị |
| Bỏ qua NULL, dữ liệu lỗi hoặc bản ghi lịch sử | Tạo VO sai hoặc lỗi khó chẩn đoán | Khôi phục có kiểm tra, migration/giám sát |
| Trả thẳng exception nội bộ ra API | Rò rỉ chi tiết kỹ thuật, hợp đồng lỗi thiếu ổn định | Ánh xạ lỗi công khai tại adapter |
| Xem thử nghiệm mapper là đủ | Bỏ sót lỗi database thực, transaction và concurrency | Thêm integration test và kiểm thử hợp đồng |

### Sự đánh đổi khi thêm mapper

Mapper/DTO làm tăng số lớp và mã chuyển đổi. Đổi lại, chúng cho phép hợp đồng API, mô hình miền và schema thay đổi độc lập. Nếu ứng dụng rất nhỏ, việc thêm một mapper đơn giản có thể đủ; không cần áp dụng framework mapping phức tạp hoặc tạo DTO trùng lặp ở tất cả các tầng. **Lựa chọn dựa trên ranh giới thay đổi có thật**, không dựa vào mục tiêu tăng số lượng abstraction.

## 12. Quy trình thiết kế chuyển đổi Value Object

1. **Xác định ngữ nghĩa miền:** VO đại diện điều gì, có đơn vị nào, equality và bất biến nào, khi nào được phép thiếu?
2. **Chốt hợp đồng ngoài:** API nhận/trả hình dạng, định dạng, phiên bản và mã lỗi gì; dữ liệu nào được phép công bố?
3. **Định nghĩa VO và use case độc lập:** dùng kiểu của domain/application, không đưa tên JSON, database hoặc annotation framework vào chữ ký.
4. **Viết mapper đầu vào:** kiểm tra cấu trúc/định dạng, chuyển đổi exact, tạo VO; phân biệt lỗi parse với lỗi nghiệp vụ.
5. **Viết mapper đầu ra:** chủ động chọn field và định dạng, ẩn dữ liệu không cần thiết, không phụ thuộc serialize mặc định của domain.
6. **Viết mapper lưu trữ:** chuyển VO ↔ row/entity, xử lý NULL, overflow, dữ liệu lỗi và chính sách migration.
7. **Lắp ghép tại composition root:** controller/handler gọi use case, persistence adapter triển khai output port, domain không biết hạ tầng.
8. **Kiểm thử theo từng lớp:** domain invariants, API contract, round-trip, persistence integration, concurrency và Dependency Rule.
9. **Đánh giá tình huống thay đổi:** thử đổi REST sang CLI, BIGINT sang NUMERIC, Spring sang framework khác; nếu domain phải sửa chỉ vì định dạng, hãy xem lại ranh giới.

## 13. Bài tập vận dụng: EmailAddress trong đăng ký tài khoản

Hệ thống có API đăng ký:

~~~json
{
  "fullName": "Nguyễn An",
  "email": "An@example.com"
}
~~~

Ứng dụng muốn dùng **EmailAddress Value Object**. Database hiện lưu cột email_address dạng VARCHAR; một phiên bản API khác cần trả email dạng che bớt ký tự cho người không có quyền xem thông tin cá nhân.

Hãy thực hiện:

1. Phân loại email dạng JSON, EmailAddress, input của RegisterAccount và bản ghi database theo chủ sở hữu.
2. Nêu bất biến và chính sách chuẩn hóa cần xác nhận trước khi tạo EmailAddress. Có nên tự động lowercase toàn bộ email không?
3. Thiết kế inbound mapper từ String thành EmailAddress và persistence mapper từ EmailAddress thành cột email_address.
4. Đề xuất hai outbound DTO: một dành cho chính chủ và một phiên bản che bớt thông tin cho người xem có quyền hạn hạn chế.
5. Đưa ra ít nhất năm test: email thiếu, định dạng lỗi, round-trip giá trị đã chuẩn hóa, dữ liệu lưu trữ hỏng, không lộ email đầy đủ trong response hạn chế.
6. Giải thích vì sao không nên đưa annotation Jackson/JPA hoặc logic che email theo vai trò người xem vào EmailAddress.

### Hướng trả lời tham khảo

EmailAddress được thiết kế ở domain, với chính sách hợp lệ và so sánh giá trị được làm rõ cùng nghiệp vụ. API adapter nhận String, kiểm tra payload và tạo EmailAddress; persistence adapter ghi/đọc canonical value qua cột database. Không nên tự động lowercase toàn bộ email khi chưa xác nhận cách xử lý local-part, Unicode và yêu cầu tương thích; chuẩn hóa phải nhất quán ở nơi có quyền quyết định ngữ nghĩa.

Application có thể trả thông tin tài khoản phù hợp với ca sử dụng, nhưng **adapter/presenter** chọn cách định dạng và che dữ liệu theo chính sách truy cập đã được xác định. Các response DTO không nhất thiết giống nhau; HTTP adapter không serialize mặc định toàn bộ entity chứa EmailAddress. Log và thông báo lỗi cũng cần tránh ghi lộ giá trị nhạy cảm.

## Ghi nhớ

**Value Object là hợp đồng về ý nghĩa và bất biến của dữ liệu miền, không phải cấu trúc JSON hay database.** Phần trong định nghĩa Money, EmailAddress và những hành vi dùng chúng; application diễn đạt use case/port; adapter ánh xạ dữ liệu HTTP và lưu trữ sang các kiểu đó rồi ánh xạ kết quả ra ngoài theo hợp đồng công khai. Khi chuyển đổi đúng đơn vị, độ chính xác, null, lỗi và phạm vi thông tin được phép công bố, hệ thống vừa giữ được tính đúng đắn nghiệp vụ vừa tuân thủ **Dependency Rule**, giúp thay API, cơ sở dữ liệu hoặc framework mà không buộc sửa chính sách miền.
