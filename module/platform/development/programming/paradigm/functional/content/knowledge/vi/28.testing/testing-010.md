# Kiểm thử hợp đồng cho bộ chuyển đổi và lớp tích hợp

Một ứng dụng Java có thể chứa lõi nghiệp vụ được viết bằng các hàm thuần, sử dụng record bất biến và kiểu dữ liệu rõ ràng. Tuy nhiên, nó vẫn phải **đọc database, gọi HTTP, nhận message, ghi sự kiện hoặc làm việc với thư viện bên ngoài**. Ở những ranh giới này, cách biểu diễn dữ liệu và quy tắc lỗi thường khác với quy ước của lõi nghiệp vụ. Chúng ta cần **adapter** (*bộ chuyển đổi*) để kết nối hai phía.

Nếu một adapter đang hoạt động được thay bằng adapter khác — chẳng hạn từ bộ nhớ sang PostgreSQL, từ một HTTP client cũ sang client mới hoặc từ môi trường giả lập sang dịch vụ thật — làm sao biết nó vẫn **giữ đúng những điều caller được phép trông đợi**?

Đó là mục tiêu của **kiểm thử hợp đồng** (*contract testing*): xác minh một implementation thực hiện đúng những **hành vi quan sát được** đã thống nhất ở ranh giới, thay vì chỉ kiểm tra implementation dùng công nghệ gì hoặc một vài lời gọi mock có xuất hiện.

Trong module **FUNCTIONAL_PROGRAMMING**, ta đã học cách nhìn chương trình như phép biến đổi dữ liệu qua hàm, giữ dữ liệu bất biến, hợp thành hàm bậc cao và cô lập tác dụng phụ. Những nguyên tắc ấy đặc biệt hữu ích khi kiểm thử adapter: **logic ánh xạ thuần** có thể kiểm tra như một hàm, còn **I/O và lỗi môi trường** được kiểm tra qua ranh giới tích hợp tương ứng.

Bài học thuộc chương **Kiểm thử**, chủ đề **“Kiểm thử hợp đồng cho bộ chuyển đổi và lớp tích hợp”**. Ví dụ sử dụng **Java 17** và các API của JDK. Khi nhắc đến JUnit 5, Testcontainers, WireMock hoặc công cụ consumer-driven contract, đây là các lựa chọn có thể dùng trong dự án chứ không phải dependency bắt buộc để hiểu bài. Mỗi đoạn mã có phạm vi minh họa được giải thích; chỉ các ví dụ ghi rõ là chương trình độc lập mới nên sao chép vào tệp riêng để chạy trực tiếp.

## 1. Mục tiêu và phạm vi

Sau bài học, bạn cần có thể:

- Diễn giải **port**, **adapter**, **consumer**, **provider** và **contract** trong thiết kế hướng cổng (*ports and adapters/hexagonal architecture*).
- Phân biệt kiểm thử hợp đồng của **interface trong JVM** với hợp đồng **HTTP/message/schema** giữa các tiến trình.
- Chuyển mô tả mơ hồ “adapter chạy đúng” thành bảng **đầu vào, đầu ra, lỗi, bất biến và tác dụng phụ**.
- Viết một **bộ kiểm thử tái sử dụng** cho nhiều implementation của cùng một port.
- Kiểm tra đúng khác biệt giữa **không tìm thấy**, **dữ liệu không hợp lệ**, **không được phép**, **timeout** và **lỗi hạ tầng**.
- Tách phép chuyển đổi DTO ↔ domain thành hàm dễ kiểm thử, không che lỗi mapping bằng `Optional.empty()`.
- Sử dụng fake/mock/stub đúng mục đích mà **không nhầm kiểm thử fake với kiểm thử thực sự truy cập hạ tầng**.
- Thiết kế fixture cô lập, kiểm tra thứ tự, transaction, retry, idempotency, đồng thời và thời điểm quan sát hiệu ứng.
- Hiểu vai trò của versioning và khả năng tương thích khi consumer và provider được triển khai độc lập.
- Xây dựng chiến lược kết hợp unit, contract, integration và end-to-end test để có bằng chứng đáng tin.

Trọng tâm không phải số lượng test. **Một contract test có giá trị khi thất bại của nó chỉ ra một lời hứa ở ranh giới đã bị phá vỡ.**

## 2. Hợp đồng là gì? Điều gì được phép quan sát?

Một hợp đồng là tập **quy tắc công khai** mà người dùng của một cổng hay dịch vụ có thể dựa vào.

Ví dụ một cổng tra cứu khách hàng có thể hứa:

1. Với ID hợp lệ đã có, trả thông tin đúng khách hàng.
2. Với ID hợp lệ không tồn tại, trả trạng thái **không tìm thấy**.
3. Với ID null, từ chối theo một chính sách đã công bố.
4. Lỗi hạ tầng **không bị đổi thành “không tìm thấy”**.
5. Kết quả không chứa các trường bắt buộc ở trạng thái null.
6. Tra cứu không làm phát sinh một thao tác ghi ngoài ý muốn.

Không thuộc hợp đồng nếu chưa được công bố:

- Dùng `HashMap` hay database để lưu nội bộ.
- Một lần lookup thực hiện bao nhiêu phương thức private.
- Có bao nhiêu object trung gian được cấp phát.
- Tên thread thực thi callback.
- Dữ liệu nội bộ được cache theo cấu trúc nào.

### Hai mức hợp đồng

| Mức | Ví dụ | Điều test quan sát |
| --- | --- | --- |
| **Hợp đồng của port (in-process)** | `CustomerPort.findById(id)` trả `Optional<Customer>` | Kiểu kết quả, giá trị, lỗi, bất biến, hiệu ứng |
| **Hợp đồng giao thức (out-of-process)** | `GET /customers/{id}` trả HTTP 200/404/503 | URL, method, status, header, payload, schema, lỗi mạng |

Một HTTP adapter có thể **thỏa hợp đồng port** trong khi **gửi sai header Authorization** tới server. Ngược lại, server có thể trả JSON đúng schema nhưng mapper trong Java bỏ sót một trường quan trọng. Vì vậy, cần biết **đang kiểm tra ranh giới nào**.

### Ghi hợp đồng theo hành vi, không theo implementation

~~~text
Tốt:
  "ID hợp lệ không có dữ liệu → Optional.empty()"
  "HTTP 503 → lỗi hạ tầng có thể nhận diện"

Không đủ:
  "phương thức repository.find được gọi một lần"
  "đã dùng đúng HttpClient"
  "method private parse chạy"
~~~

Đôi khi **số lần gọi** cũng là hợp đồng, ví dụ “lệnh thanh toán không được gửi lại khi response đã thành công”. Nhưng khi đó phải phát biểu rõ đó là **yêu cầu hiệu ứng** chứ không lấy việc mock ghi nhận một lời gọi làm bằng chứng cho toàn bộ correctness.

## 3. Adapter nằm ở đâu trong kiến trúc?

Một sơ đồ đơn giản:

~~~text
                         DOMAIN / FUNCTIONAL CORE
                      ┌──────────────────────────┐
                      │ Service tính toán         │
                      │ Record/kiểu miền          │
                      │ Interface CustomerPort    │
                      └────────────┬─────────────┘
                                   │ phụ thuộc abstraction
                                   ▼
                           CustomerPort
                          /      |       \
                         /       |        \
                        ▼        ▼         ▼
                 InMemory    JDBCAdapter  HttpAdapter
                   │           │            │
                   ▼           ▼            ▼
                  Map        Database      REST API
~~~

**Port** là hợp đồng hướng vào lõi nghiệp vụ. **Adapter** là implementation cụ thể kết nối port với công nghệ bên ngoài. Một test có thể thay adapter mà không sửa caller nếu các implementation giữ cùng hợp đồng.

Kiến trúc ấy gần với tư duy **functional core, imperative shell**:

~~~text
Dữ liệu ngoài ──► parse/validate/map (thuần) ──► giá trị miền
                                                      │
                                                      ▼
                                            tính quy tắc thuần
                                                      │
                                                      ▼
                                           lệnh/giá trị kết quả
                                                      │
                                                      ▼
                                                I/O adapter
~~~

Không phải mọi adapter đều thuần. Nó thường **sở hữu tác dụng phụ**: kết nối, thời gian chờ, giao dịch, retry, log vận hành. Điều ta cố gắng giữ thuần là những phần **chuyển đổi và quyết định** vốn có thể diễn đạt mà không cần I/O.

## 4. Một hợp đồng mẫu: tra cứu khách hàng bằng ID

Để tránh ví dụ trừu tượng quá mức, ta dùng một port nhỏ. Dữ liệu miền được mô hình bằng record Java 17 với các bất biến cơ bản:

~~~java
import java.util.Objects;
import java.util.Optional;

record CustomerId(String value) {
    CustomerId {
        Objects.requireNonNull(value, "value");
        if (value.isBlank()) {
            throw new IllegalArgumentException("blank id");
        }
    }
}

record Customer(CustomerId id, String displayName) {
    Customer {
        Objects.requireNonNull(id, "id");
        Objects.requireNonNull(displayName, "displayName");
        if (displayName.isBlank()) {
            throw new IllegalArgumentException("blank displayName");
        }
    }
}

@FunctionalInterface
interface CustomerPort {
    Optional<Customer> findById(CustomerId id);
}
~~~

Đây là một **read port**. Hợp đồng bổ sung bằng lời:

- `id` không được null; truyền null → `NullPointerException`.
- Nếu tìm thấy, trả `Optional.of(Customer)` và ID của customer phải khớp ID truy vấn.
- Nếu chưa có khách hàng, trả `Optional.empty()`.
- Dữ liệu không hợp lệ từ nguồn ngoài phải được báo là **lỗi dữ liệu**.
- Hạ tầng không sẵn sàng phải được báo là **lỗi hạ tầng**, không được chuyển thành empty.
- Port là **tra cứu**, không ghi/cập nhật dữ liệu nguồn.

**Lưu ý:** Java chỉ diễn đạt được một phần hợp đồng qua chữ ký. `Optional<Customer>` không tự nói null ID bị từ chối thế nào, lỗi hạ tầng sẽ được ánh xạ ra sao, hay liệu tra cứu có tác dụng phụ. Những quy định này phải được ghi trong tài liệu và phản ánh bằng test.

### Tại sao dùng record?

`CustomerId` và `Customer` có **equality theo giá trị**, hữu ích khi so kết quả của adapter. Record giúp đặt tên dữ liệu rõ ràng. Nhưng record không đảm bảo *deep immutability* nếu thành phần chứa collection hoặc đối tượng mutable; nếu có, phải thực hiện defensive copying và nêu rõ quyền sở hữu.

## 5. Viết bảng hợp đồng trước khi viết test

| Tình huống | Kết quả cần thấy | Điều không được xảy ra |
| --- | --- | --- |
| ID hợp lệ, tồn tại trong fixture | `Optional.of(Customer)` với ID và tên đúng | Trả khách hàng khác |
| ID hợp lệ, không tồn tại | `Optional.empty()` | Ném lỗi hạ tầng giả hoặc bịa dữ liệu |
| ID null | `NullPointerException` theo policy đã chọn | Âm thầm trả empty |
| Payload ngoài thiếu tên bắt buộc | Lỗi dữ liệu có thể nhận diện | Biến thành khách hàng hợp lệ giả |
| HTTP/DB không sẵn sàng | Lỗi hạ tầng có thể nhận diện | Trả empty như “không có bản ghi” |
| Gọi lặp trong một fixture tĩnh | Cùng kết quả giá trị | Tự sửa nguồn vì hành vi đọc |
| Hai instance độc lập | Không chia sẻ trạng thái fixture ngoài ý muốn | Test này làm bẩn test khác |

Bảng này là **test oracle**: từ hợp đồng, ta biết kỳ vọng cụ thể trước khi chạy implementation. Nếu kỳ vọng được suy ra bằng cách đọc kết quả của chính adapter đang test, ta có thể vô tình **hợp thức hóa một bug**.

Ví dụ không nên làm:

~~~java
// Sai ý tưởng: expected phụ thuộc chính implementation được kiểm thử.
Customer expected = port.findById(id).orElseThrow();
Customer actual = port.findById(id).orElseThrow();
assertEquals(expected, actual);
~~~

Hai lần gọi cùng trả sai một giá trị vẫn có thể qua test. Hãy có **fixture đầu vào và expected độc lập**, hoặc đối chiếu với một invariant/luật được xác định trước.

## 6. Unit, contract, integration và end-to-end khác nhau ở phạm vi

| Loại test | Đối tượng kiểm chứng | Ví dụ |
| --- | --- | --- |
| **Unit** | Một hàm/lớp nhỏ, phụ thuộc được kiểm soát | Mapping `CustomerRow → Customer` |
| **Contract (port)** | Nhiều implementation thỏa cùng hành vi công khai | In-memory và JDBC đều trả empty khi không có ID |
| **Contract (wire/consumer-provider)** | Hai bên thống nhất giao thức trao đổi | GET 404 là không tìm thấy, JSON có trường `id` |
| **Integration** | Adapter thật tương tác với thành phần hạ tầng | JDBC với DB thử nghiệm, HTTP client với server test |
| **End-to-end** | Luồng từ điểm vào đến kết quả ngoài hệ thống | Request API tạo đơn, commit và phản hồi |

**Đây không phải các nhãn loại trừ nhau.** Một contract test chạy trên adapter JDBC thật trong container database cũng chính là một integration test. “Contract” nhấn mạnh **bộ hành vi chung**, còn “integration” nhấn mạnh **thành phần thật được ghép với nhau**.

### Không đồng nhất mock với contract test

~~~text
Mock trả Customer("c-1", "An") → chứng minh caller xử lý kết quả đó.
JDBC adapter đọc DB thật          → chứng minh đường SQL/mapping có hoạt động.
Shared contract suite             → chứng minh các adapter giữ cùng kỳ vọng.
HTTP protocol verification        → chứng minh giao thức của hai tiến trình khớp.
~~~

Một mock có giá trị khi kiểm thử **lõi ứng dụng dùng port**. Nó **không chứng minh** adapter HTTP gửi đúng request hay adapter JDBC ánh xạ row chính xác.

## 7. Adapter in-memory để minh họa một implementation

Ta xây một adapter đơn giản từ `Map`, giữ trạng thái bên trong không bị sửa sau khi tạo:

~~~java
import java.util.Map;
import java.util.Objects;
import java.util.Optional;

final class InMemoryCustomerAdapter implements CustomerPort {
    private final Map<CustomerId, Customer> customers;

    InMemoryCustomerAdapter(
        Map<CustomerId, Customer> customers
    ) {
        this.customers = Map.copyOf(
            Objects.requireNonNull(customers, "customers")
        );
    }

    @Override
    public Optional<Customer> findById(CustomerId id) {
        Objects.requireNonNull(id, "id");
        return Optional.ofNullable(customers.get(id));
    }
}
~~~

Sử dụng:

~~~java
import java.util.Map;

CustomerId anId = new CustomerId("c-1");
Customer an = new Customer(anId, "An");

CustomerPort adapter = new InMemoryCustomerAdapter(
    Map.of(anId, an)
);

System.out.println(
    adapter.findById(anId).orElseThrow().displayName()
); // An

System.out.println(
    adapter.findById(new CustomerId("missing")).isEmpty()
); // true
~~~

`Map.copyOf` giúp adapter có snapshot cấu trúc map độc lập với việc sửa map nguồn, đồng thời từ chối null key/value. `Customer` ở đây chỉ chứa record và `String` bất biến, nên không có state mutable bên trong bị chia sẻ qua tham chiếu.

**Đừng coi in-memory adapter là bằng chứng SQL hoặc HTTP đúng.** Nó chỉ cho ta một implementation dễ hiểu để kiểm tra bộ hợp đồng chung và làm test double cho caller.

## 8. Bộ kiểm thử hợp đồng tái sử dụng cho mọi implementation

Ý tưởng là viết **một hàm kiểm tra hành vi**, nhận factory có thể tạo một adapter với **dữ liệu fixture được biết trước**. Khi thay công nghệ lưu trữ, chạy lại **cùng những kỳ vọng**.

~~~java
import java.util.Objects;
import java.util.Optional;
import java.util.function.Supplier;

final class CustomerPortContract {
    private CustomerPortContract() {}

    static void check(
        Supplier<? extends CustomerPort> makeSeededPort
    ) {
        Objects.requireNonNull(makeSeededPort, "makeSeededPort");
        CustomerPort port = makeSeededPort.get();

        CustomerId anId = new CustomerId("c-1");
        Customer expected = new Customer(anId, "An");

        Optional<Customer> found = port.findById(anId);
        if (!found.equals(Optional.of(expected))) {
            throw new AssertionError(
                "found value violates CustomerPort contract"
            );
        }

        Optional<Customer> missing =
            port.findById(new CustomerId("missing"));
        if (!missing.isEmpty()) {
            throw new AssertionError("missing id must be empty");
        }

        if (!port.findById(anId).equals(found)) {
            throw new AssertionError(
                "read must be stable in a fixed fixture"
            );
        }

        boolean rejectedNull = false;
        try {
            port.findById(null);
        } catch (NullPointerException expectedException) {
            rejectedNull = true;
        }

        if (!rejectedNull) {
            throw new AssertionError("null id must be rejected");
        }
    }
}
~~~

Chạy bộ kiểm thử trên implementation in-memory:

~~~java
import java.util.Map;

CustomerPortContract.check(() -> {
    CustomerId key = new CustomerId("c-1");
    return new InMemoryCustomerAdapter(
        Map.of(key, new Customer(key, "An"))
    );
});
~~~

Đây là ví dụ **không cần JUnit**: dùng `AssertionError` để chứng minh cơ chế test. Trong dự án dùng JUnit 5, có thể chuyển các điều kiện thành `assertEquals`, `assertTrue`, `assertThrows`, đồng thời dùng parameterized tests hoặc abstract test class để áp dụng cho nhiều adapter.

### Tái sử dụng cùng contract không có nghĩa dùng cùng fixture setup

- Với **Map**, fixture có thể là `Map.of(...)`.
- Với **JDBC**, fixture cần tạo schema/bảng, chèn dữ liệu, và dọn dẹp.
- Với **HTTP**, fixture có thể là mock HTTP server cho test giao thức hoặc một môi trường provider test được reset.

Hàm `check` chỉ thể hiện **các assert chung về hành vi**. Factory phải thiết lập một **trạng thái đầu vào tương ứng**. Nếu adapter sở hữu kết nối hoặc resource cần đóng, hãy dùng fixture có `AutoCloseable` và dọn tài nguyên trong `finally`/`try-with-resources`; `Supplier<CustomerPort>` đơn thuần chưa truyền đạt đầy đủ trách nhiệm đóng tài nguyên.

## 9. Contract test cần kiểm soát dữ liệu và tính cô lập

Một contract suite chạy lại trên adapter thật có thể tạo **false failure** nếu fixture không được cô lập.

Ví dụ: test A chèn `c-1`, test B xóa `c-1`, test C mong `c-1` vẫn tồn tại. Nếu chạy song song trên cùng database, kết quả phụ thuộc thứ tự chạy test thay vì đúng/sai của adapter.

### Chính sách fixture nên công khai

| Quy tắc fixture | Mục đích |
| --- | --- |
| Tạo dữ liệu cố định bằng mã/test seed | Expected không phụ thuộc random ngoài dự kiến |
| Mỗi test có ID/namespace riêng hoặc DB riêng | Tránh tranh chấp giữa các test |
| Dọn dữ liệu dù test thất bại | Không gây ô nhiễm lần chạy sau |
| Freeze clock hoặc truyền `Clock` | Không phụ thuộc thời gian thật |
| Không dùng endpoint production | Không tạo tác dụng phụ nguy hiểm |
| Không chia sẻ transaction mutable giữa thread | Tránh lỗi dữ liệu và visibility |
| Thêm timeout hợp lý cho test tích hợp | Tránh test treo vô hạn |

Nếu cần dữ liệu thời gian, có thể tiêm clock:

~~~java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

Clock fixed = Clock.fixed(
    Instant.parse("2026-01-01T00:00:00Z"),
    ZoneOffset.UTC
);

Instant at = Instant.now(fixed);
System.out.println(at); // 2026-01-01T00:00:00Z
~~~

Một hàm lấy `Instant.now()` trực tiếp có thể đúng ở production nhưng khó kiểm thử thời hạn hiệu lực. Tiêm `Clock` giúp biến **phụ thuộc thời gian** thành input rõ ràng, đúng tinh thần **functional core**.

## 10. Điều gì được coi là thay thế hợp lệ hai adapter?

Cho `P` là hợp đồng của một port, và hai implementation `A`/`B`. Ta muốn:

\[
\forall x\in D_{\text{hợp lệ}},
\quad
\operatorname{observe}(A(x))
\simeq_P
\operatorname{observe}(B(x))
\]

Trong đó `≃_P` nghĩa là **tương đương theo những gì hợp đồng P yêu cầu**, không nhất thiết đồng nhất mọi chi tiết nội bộ.

Ví dụ, port có thể **không hứa thứ tự iteration của map**; hai adapter trả map khác thứ tự vẫn tương đương theo hợp đồng. Nhưng nếu port hứa **danh sách có thứ tự tăng dần theo ID**, một adapter trả danh sách cùng phần tử nhưng đảo thứ tự là sai.

### Khi nào không nên yêu cầu kết quả giống tuyệt đối?

- Timestamp do database phát sinh có thể khác nhau, trừ khi hợp đồng xác định cách tạo/chụp thời gian.
- ID random có thể khác nếu contract chỉ yêu cầu **định dạng/duy nhất**, không yêu cầu giá trị cố định.
- Map/Set không cam kết thứ tự có thể được duyệt khác nhau.
- Thông báo lỗi dành cho con người có thể thay đổi nếu API chỉ ổn định **mã lỗi**.
- Kết quả `double` của phép gộp song song có thể sai khác làm tròn trong phạm vi đã quy định.

**Contract test phải đủ nghiêm để bắt regression nhưng không khóa cứng chi tiết không thuộc hợp đồng.**

## 11. Xác định chính sách lỗi có kiểu

`Optional.empty()` thể hiện **không có khách hàng**, chứ không phải mọi loại thất bại. Ta có thể đặt các exception có tên cho hạ tầng và dữ liệu ngoài:

~~~java
final class ExternalDataException extends RuntimeException {
    ExternalDataException(String message) {
        super(message);
    }
}

final class DirectoryUnavailableException
    extends RuntimeException {

    DirectoryUnavailableException(String message) {
        super(message);
    }

    DirectoryUnavailableException(
        String message,
        Throwable cause
    ) {
        super(message, cause);
    }
}

final class DirectoryAccessDeniedException
    extends RuntimeException {

    DirectoryAccessDeniedException(String message) {
        super(message);
    }
}
~~~

Đây là **một chính sách ví dụ**. Một hệ thống cũng có thể dùng `Result<Customer, CustomerLookupError>` hoặc một sealed interface để biến các lỗi dự kiến thành **dữ liệu có kiểu**, thay vì exception. Điều quan trọng là thống nhất **ranh giới và ý nghĩa**.

### Không nuốt lỗi hạ tầng thành “không tìm thấy”

~~~java
// Cách viết dễ gây sai nghĩa:
Optional<Customer> findById(CustomerId id) {
    try {
        return callRemote(id);
    } catch (RuntimeException ex) {
        return Optional.empty(); // Nuốt cả lỗi mạng và lỗi dữ liệu.
    }
}
~~~

Đoạn trên chỉ là phản ví dụ với `callRemote` giả định, không phải phần thân dùng chung cho mọi class. Nếu database timeout, caller sẽ tưởng khách hàng **không tồn tại** và có thể đưa ra quyết định nghiệp vụ sai.

Một adapter đúng cần phân biệt **absence** với **failure**, kể cả khi cả hai khiến bước tiếp theo không thể dùng dữ liệu.

## 12. Tách mapping thuần khỏi I/O để kiểm thử biên dữ liệu

Dữ liệu ngoài không nhất thiết cùng kiểu với domain:

~~~java
// DTO hoặc row từ nguồn ngoài:
record CustomerRow(
    String id,
    String displayName
) {}

final class CustomerMapper {
    private CustomerMapper() {}

    static Customer fromRow(CustomerRow row) {
        if (row == null ||
            row.id() == null ||
            row.id().isBlank() ||
            row.displayName() == null ||
            row.displayName().isBlank()) {
            throw new ExternalDataException(
                "customer row is invalid"
            );
        }

        return new Customer(
            new CustomerId(row.id()),
            row.displayName()
        );
    }
}
~~~

`CustomerMapper.fromRow` **không gọi database, network hay clock**. Với một input cố định, nó trả cùng giá trị hoặc cùng loại lỗi, nên có thể kiểm tra trực tiếp:

~~~java
Customer actual = CustomerMapper.fromRow(
    new CustomerRow("c-1", "An")
);

if (!actual.equals(
        new Customer(new CustomerId("c-1"), "An")
)) {
    throw new AssertionError("mapping changed customer fields");
}

boolean rejected = false;
try {
    CustomerMapper.fromRow(new CustomerRow("c-2", ""));
} catch (ExternalDataException expected) {
    rejected = true;
}

if (!rejected) {
    throw new AssertionError("blank name must be rejected");
}
~~~

### Contract mapping nên kiểm tra những nhóm dữ liệu nào?

- **Trường bắt buộc:** null, chuỗi rỗng, whitespace.
- **Định dạng:** ID, email, enum, trạng thái bên ngoài không nhận diện.
- **Giới hạn:** số nguyên cực lớn, số âm bất hợp lệ, overflow.
- **Đơn vị:** tiền là cent hay đơn vị tiền chính, thời gian là millisecond hay second.
- **Thời gian:** timezone, epoch, ISO-8601, offset, độ chính xác.
- **Unicode:** ký tự đa byte, dấu tiếng Việt, chuẩn hóa nếu là yêu cầu.
- **Tương thích:** trường ngoài được thêm/bớt hoặc đổi cách đặt tên.

**Không tự coi chuẩn hóa dữ liệu là vô hại.** Nếu hợp đồng nói display name giữ nguyên dấu cách hợp lệ, adapter không được tự gọi `trim()` trên mọi chuỗi chỉ vì tên “đẹp” hơn. Nếu cần canonical form, hãy quy định rõ ở contract.

## 13. Adapter JDBC: cùng port, một ranh giới I/O khác

Một implementation JDBC có thể giữ nguyên hợp đồng `CustomerPort`:

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Objects;
import java.util.Optional;
import javax.sql.DataSource;

final class JdbcCustomerAdapter implements CustomerPort {
    private final DataSource dataSource;

    JdbcCustomerAdapter(DataSource dataSource) {
        this.dataSource =
            Objects.requireNonNull(dataSource, "dataSource");
    }

    @Override
    public Optional<Customer> findById(CustomerId id) {
        Objects.requireNonNull(id, "id");

        String sql = """
            SELECT customer_id, display_name
              FROM customers
             WHERE customer_id = ?
            """;

        try (
            Connection connection = dataSource.getConnection();
            PreparedStatement statement =
                connection.prepareStatement(sql)
        ) {
            statement.setString(1, id.value());

            try (ResultSet rows = statement.executeQuery()) {
                if (!rows.next()) {
                    return Optional.empty();
                }

                CustomerRow row = new CustomerRow(
                    rows.getString("customer_id"),
                    rows.getString("display_name")
                );

                Customer customer = CustomerMapper.fromRow(row);

                if (!customer.id().equals(id)) {
                    throw new ExternalDataException(
                        "row id differs from requested id"
                    );
                }

                if (rows.next()) {
                    throw new ExternalDataException(
                        "duplicate customer id in query result"
                    );
                }

                return Optional.of(customer);
            }
        } catch (SQLException ex) {
            throw new DirectoryUnavailableException(
                "customer database operation failed", ex
            );
        }
    }
}
~~~

Các cam kết đáng kiểm thử:

1. **Có row:** ánh xạ qua `CustomerMapper`, trả đúng ID và tên.
2. **Không có row:** trả `Optional.empty()`.
3. **SQL/connection lỗi:** chuyển thành `DirectoryUnavailableException`, **không phải empty**.
4. **Row sai định dạng:** ném `ExternalDataException` thay vì chế tạo dữ liệu miền.
5. **Nhiều row cho một ID:** báo vi phạm ràng buộc theo chính sách ví dụ.
6. **Tài nguyên JDBC:** `Connection`, `PreparedStatement`, `ResultSet` được đóng bằng `try-with-resources`.
7. **Giá trị đầu vào:** dùng parameter binding `setString`, không nối ID trực tiếp vào SQL.

Ví dụ cố ý kiểm tra `rows.next()` lần hai. Nếu schema đã có unique constraint, đó có thể là phép kiểm bổ sung theo chính sách; **không thay thế việc tạo ràng buộc duy nhất trong database**.

### Điều mà unit test mapper không thể chứng minh

Unit test `CustomerMapper.fromRow(...)` không cho biết:

- Tên cột trong SQL đúng hay sai.
- Driver JDBC có trả giá trị null bất ngờ không.
- Bảng có tồn tại, cột có kiểu tương thích hay không.
- Kết nối có cấu hình timeout, quyền và transaction đúng hay không.
- Resource có được đóng đúng trong các trường hợp lỗi I/O thực tế hay không.

Vì vậy, ngoài test mapping thuần, cần có **integration contract test** chạy `JdbcCustomerAdapter` với một database kiểm thử tương thích.

## 14. Kiểm thử adapter JDBC trên database thật của môi trường test

Một harness có thể cung cấp database tạm thời, thực hiện migrations, seed dữ liệu rồi gọi lại `CustomerPortContract.check(...)`:

~~~text
Khởi tạo môi trường DB test
       │
       ▼
Chạy schema/migrations cần thiết
       │
       ▼
Chèn fixture:
  customer_id = "c-1", display_name = "An"
       │
       ▼
Tạo JdbcCustomerAdapter(DataSource)
       │
       ▼
Chạy CustomerPortContract.check(...)
       │
       ▼
Dọn dữ liệu / đóng DB / reset môi trường
~~~

Một skeleton test JUnit 5 (minh họa cấu trúc, không phải mã độc lập):

~~~java
// @Test
// void jdbcAdapterRespectsPortContract() {
//     try (CustomerDbFixture fixture = startIsolatedDatabase()) {
//         fixture.seed("c-1", "An");
//         CustomerPortContract.check(
//             () -> new JdbcCustomerAdapter(fixture.dataSource())
//         );
//     }
// }
~~~

`CustomerDbFixture` và `startIsolatedDatabase()` là abstraction test do dự án cần triển khai. Công cụ như Testcontainers có thể tạo database thật trong container; hoặc dùng database tạm đủ tương thích theo hạ tầng. Không mặc định một in-memory database khác loại có cùng **kiểu dữ liệu, isolation level và hành vi SQL** với production.

### Rollback và dọn dữ liệu có thực sự bao phủ mọi kết nối?

Nếu test mở một transaction trên **Connection A**, còn adapter tự lấy **Connection B** từ `DataSource`, rollback Connection A không nhất thiết hoàn tác những thay đổi qua B. Một test framework dùng `@Transactional` cũng có giới hạn khi code chạy trên thread/connection khác.

Do đó, chiến lược cô lập phải dựa trên **ranh giới connection và transaction thật**:

- Dùng database/schema/container riêng cho test.
- Seed và cleanup theo khóa được cấp riêng.
- Có transaction được chia sẻ đúng cách nếu kiến trúc thực sự hỗ trợ.
- Không chạy song song các test ghi cùng fixture mà không có namespace.

**Một test pass vì dữ liệu còn sót từ lần trước là test không đáng tin.** Hãy kiểm tra môi trường sạch và tính lặp lại.

## 15. Adapter HTTP: tách transport, decode và mapping

Một HTTP client có ít nhất ba trách nhiệm:

1. **Transport:** gửi request và nhận status, header, body.
2. **Decode:** chuyển bytes/body thành DTO có cấu trúc.
3. **Mapping:** đổi DTO thành giá trị miền.

Ta mô hình hóa ranh giới bằng các kiểu đơn giản:

~~~java
record RemoteReply(int status, String body) {}

@FunctionalInterface
interface RemoteCustomerClient {
    RemoteReply fetch(CustomerId id);
}

@FunctionalInterface
interface CustomerPayloadDecoder {
    CustomerRow decode(String body);
}
~~~

Adapter triển khai port:

~~~java
import java.util.Objects;
import java.util.Optional;

final class HttpCustomerAdapter implements CustomerPort {
    private final RemoteCustomerClient client;
    private final CustomerPayloadDecoder decoder;

    HttpCustomerAdapter(
        RemoteCustomerClient client,
        CustomerPayloadDecoder decoder
    ) {
        this.client = Objects.requireNonNull(client);
        this.decoder = Objects.requireNonNull(decoder);
    }

    @Override
    public Optional<Customer> findById(CustomerId id) {
        Objects.requireNonNull(id, "id");
        RemoteReply reply = Objects.requireNonNull(
            client.fetch(id), "remote reply"
        );

        return switch (reply.status()) {
            case 200 -> {
                CustomerRow row = decoder.decode(reply.body());
                Customer customer = CustomerMapper.fromRow(row);

                if (!customer.id().equals(id)) {
                    throw new ExternalDataException(
                        "remote customer id mismatch"
                    );
                }
                yield Optional.of(customer);
            }
            case 404 -> Optional.empty();
            case 401, 403 -> throw new DirectoryAccessDeniedException(
                "customer API access denied"
            );
            default -> throw new DirectoryUnavailableException(
                "unexpected customer API status: " +
                reply.status()
            );
        };
    }
}
~~~

`switch expression` và `yield` được Java 17 hỗ trợ. Việc dùng switch theo **status** làm chính sách lỗi tường minh:

| HTTP response | Kết quả port trong ví dụ |
| --- | --- |
| 200 + payload hợp lệ | `Optional.of(Customer)` |
| 200 + payload sai | `ExternalDataException` hoặc lỗi decoder có kiểu tương đương |
| 404 | `Optional.empty()` |
| 401/403 | `DirectoryAccessDeniedException` |
| 429/500/503 hoặc status không định nghĩa | `DirectoryUnavailableException` theo chính sách đơn giản |

Trong hệ thống thật, **429** có thể cần một loại lỗi *rate limited* riêng cùng thông tin `Retry-After`; 400/409/422 có thể mang ý nghĩa nghiệp vụ tùy API. Bảng này là một **hợp đồng giả định của ví dụ**, không phải luật chung áp dụng cho mọi dịch vụ HTTP.

### Decoder là một dependency có thể kiểm thử riêng

~~~java
CustomerPayloadDecoder decoder = body -> {
    // Test double: chỉ nhận đúng một payload fixture.
    if ("fixture:c-1:An".equals(body)) {
        return new CustomerRow("c-1", "An");
    }
    throw new ExternalDataException("invalid test payload");
};
~~~

Hàm trên **không phải JSON parser**. Nó chỉ là decoder giả cho unit test nhằm cô lập hành vi chọn status/ánh xạ của adapter. Một integration test thật phải sử dụng **decoder JSON/Protobuf/Avro thực tế** và xác minh trường, encoding, schema theo giao thức.

Nếu test mock cả transport lẫn decoder để luôn trả DTO đúng, không thể kết luận parser JSON production đúng. Tên test nên thể hiện rõ nó đang kiểm tra **logic điều phối adapter** hay **giao thức thực**.

## 16. Kiểm thử quy tắc status của HTTP adapter

Ta có thể tiêm một transport giả phản hồi theo kịch bản:

~~~java
import java.util.Optional;

class HttpAdapterContractChecks {
    static CustomerPayloadDecoder decoder() {
        return body -> {
            if (!"fixture:c-1:An".equals(body)) {
                throw new ExternalDataException("bad payload");
            }
            return new CustomerRow("c-1", "An");
        };
    }

    static void run() {
        CustomerId id = new CustomerId("c-1");

        CustomerPort ok = new HttpCustomerAdapter(
            ignored -> new RemoteReply(
                200, "fixture:c-1:An"
            ),
            decoder()
        );

        if (!ok.findById(id).equals(
                Optional.of(new Customer(id, "An"))
        )) {
            throw new AssertionError("HTTP 200 mapping wrong");
        }

        CustomerPort missing = new HttpCustomerAdapter(
            ignored -> new RemoteReply(404, ""),
            decoder()
        );

        if (!missing.findById(id).isEmpty()) {
            throw new AssertionError("HTTP 404 must be empty");
        }

        CustomerPort unavailable = new HttpCustomerAdapter(
            ignored -> new RemoteReply(503, ""),
            decoder()
        );

        boolean failed = false;
        try {
            unavailable.findById(id);
        } catch (DirectoryUnavailableException expected) {
            failed = true;
        }

        if (!failed) {
            throw new AssertionError("HTTP 503 must fail");
        }
    }
}
~~~

**Kết quả mà test này chứng minh:** `HttpCustomerAdapter` có điều kiện status phù hợp cho ba kịch bản. **Điều nó chưa chứng minh:** client gửi request tới đúng URL, cấu hình header đúng, thời hạn kết nối hợp lệ, JSON được parse đúng, hoặc server thật trả những status đã cam kết.

### Hãy thử một phản ví dụ quan trọng

~~~java
CustomerPort corrupt = new HttpCustomerAdapter(
    ignored -> new RemoteReply(200, "invalid"),
    HttpAdapterContractChecks.decoder()
);

// corrupt.findById(new CustomerId("c-1"))
// phải thất bại vì dữ liệu ngoài sai.
// Không được tự biến thành Optional.empty().
~~~

Điều kiện **200 nhưng payload hỏng** là một hợp đồng khác với **404 hợp lệ**. Nếu implementation bắt mọi lỗi decoder rồi trả empty, contract test phải đánh dấu thất bại.

## 17. Kiểm thử HTTP thật ở ranh giới giao thức

Một adapter có thể vượt qua toàn bộ test với `RemoteCustomerClient` giả mà vẫn gửi request sai. Ở tầng transport, hợp đồng có thể quy định:

~~~http
GET /customers/c-1 HTTP/1.1
Accept: application/json
Authorization: Bearer <token>
~~~

Phản hồi thành công giả định:

~~~json
{
  "id": "c-1",
  "displayName": "An"
}
~~~

Các điểm cần test với **server test thật qua HTTP socket** hoặc HTTP mock server triển khai giao thức:

- Method thật là `GET`, đúng path và path-encoding.
- Query string và base URL được ghép đúng.
- Header `Accept`, `Authorization` hoặc trace ID được gửi theo hợp đồng.
- Response code 200/404/401/503 được xử lý đúng.
- Content type và character encoding đúng.
- JSON decoder thật đọc đúng trường, từ chối dữ liệu thiếu/sai kiểu theo policy.
- Timeout, connection reset và body lỗi dẫn đến loại lỗi mong muốn.

### Ví dụ tạo request bằng JDK HttpClient

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.time.Duration;

URI endpoint = URI.create(
    "https://example.org/customers/c-1"
);

HttpClient client = HttpClient.newBuilder()
    .connectTimeout(Duration.ofSeconds(2))
    .build();

HttpRequest request = HttpRequest.newBuilder(endpoint)
    .timeout(Duration.ofSeconds(5))
    .header("Accept", "application/json")
    .GET()
    .build();
~~~

Đoạn mã trên chỉ **tạo HTTP client và request**, không gửi request thật tới Internet. `example.org` là URL minh họa, không phải endpoint kiểm thử được cấp quyền. Khi dùng ID động, cần **mã hóa đúng từng path segment**, không nối trực tiếp chuỗi chứa ký tự đặc biệt thành URL và cho rằng mọi giá trị ID đều an toàn.

Nếu muốn test toàn bộ đường đi, hãy cho transport gọi **HTTP server kiểm thử trong môi trường tách biệt**, kiểm tra những gì server nhận được rồi trả những response có chủ đích. Không dùng credential production hay ghi dữ liệu thật chỉ để chạy contract tests.

### Phân biệt stub transport và HTTP mock server

| Mức test | Có HTTP protocol thật? | Bắt được lỗi nào? |
| --- | --- | --- |
| Tiêm lambda `RemoteCustomerClient` | Không | Logic ánh xạ status và DTO ở adapter |
| HTTP mock server qua loopback | Có | URL, header, method, status, encoding, JSON decoder |
| Provider trong môi trường test | Có | Tính tương thích với server/API thật và cấu hình |
| End-to-end | Có, qua nhiều dịch vụ | Tính đúng đắn cả luồng nghiệp vụ và hạ tầng |

Một test có thể dùng nhiều lớp fixture, nhưng **không nên gọi mọi test dùng fake là “integration test”** rồi tin chúng phủ hết lỗi kết nối thực.

## 18. Hợp đồng hai chiều: consumer và provider

Đối với dịch vụ ngoài tiến trình, có ít nhất hai bên:

- **Consumer:** code cần sử dụng API.
- **Provider:** dịch vụ cung cấp API.

Một bộ contract thông thường trả lời hai câu:

1. **Consumer có gửi request đúng và hiểu response đúng không?**
2. **Provider có thật sự có thể trả các response thỏa điều mà consumer dựa vào không?**

Đây là nền tảng của **consumer-driven contract testing**: consumer mô tả những interaction và dữ liệu tối thiểu mình cần; provider xác minh nó đáp ứng được hợp đồng đó. Các công cụ như Pact có thể hỗ trợ trao đổi/publish contract và xác minh phiên bản, nhưng cách thiết kế tương thích không phụ thuộc vào tên công cụ.

~~~text
Consumer tests
   │
   ├── mô tả request GET /customers/{id}
   ├── mô tả response 200 và các trường yêu cầu
   └── tạo/publish contract
                    │
                    ▼
              Contract artifact
                    │
                    ▼
Provider verification
   │
   ├── tạo provider state: customer "c-1" tồn tại
   ├── gửi request theo interaction
   └── đối chiếu response với contract
~~~

### Contract artifacts không tự là bằng chứng end-to-end

Provider verification chứng minh những interaction được định nghĩa **có thể đáp ứng** trên cấu hình kiểm thử. Nó không chứng minh mọi phiên bản consumer trong production đã kết nối đúng, mọi tuyến mạng hoạt động, hay luồng nhiều dịch vụ có transaction nhất quán.

Ngược lại, một smoke test end-to-end thành công trên một trường hợp không chứng minh API đáp ứng **mọi kỳ vọng của nhiều consumer**. Các loại kiểm thử bổ trợ cho nhau.

### Provider state phải tái tạo được

Nếu contract cần “khách hàng c-1 tồn tại”, môi trường provider test phải có cơ chế **thiết lập dữ liệu đó**. Không nên phụ thuộc một khách hàng tồn tại sẵn trong staging và có thể bị xóa bởi một test khác. Những interaction về “không tìm thấy”, “hết quyền” và “lỗi tạm thời” cũng cần fixture/provider state phù hợp.

## 19. Tương thích khi API thay đổi phiên bản

Giả sử provider trước đây trả:

~~~json
{
  "id": "c-1",
  "displayName": "An"
}
~~~

Sau đó provider thêm:

~~~json
{
  "id": "c-1",
  "displayName": "An",
  "preferredLocale": "vi-VN"
}
~~~

Nếu consumer chỉ cần `id` và `displayName` và decoder cho phép **trường bổ sung không làm thay đổi ý nghĩa các trường cũ**, thay đổi này có thể **tương thích ngược**. Nhưng nếu consumer dùng decoder “strict, từ chối mọi trường lạ”, việc thêm trường cũng có thể phá consumer.

Ngược lại, đổi `displayName` thành `name` hoặc đổi `id` từ string sang number có thể khiến consumer cũ không còn đọc được.

### Ma trận thay đổi cần xem theo contract thực

| Thay đổi | Rủi ro | Cần xác minh |
| --- | --- | --- |
| Thêm trường optional | Có thể tương thích | Decoder của consumer có bỏ qua trường không cần không? |
| Bỏ trường bắt buộc | Thường phá vỡ | Consumer có phụ thuộc trường đó? |
| Đổi tên/kiểu trường | Thường phá vỡ | Mapping và schema có còn hợp đồng cũ không? |
| Thêm giá trị enum | Có thể phá consumer dùng switch exhaustive | Consumer xử lý giá trị chưa biết thế nào? |
| Đổi 404 thành 200 + null payload | Đổi ý nghĩa thiếu dữ liệu | Port adapter có phân biệt absence không? |
| Đổi định dạng thời gian/đơn vị | Có thể sai dữ liệu dù parse thành công | Có kiểm thử epoch/timezone/đơn vị? |
| Thêm trường chứa dữ liệu nhạy cảm | Rủi ro bảo mật/riêng tư | Consumer có log hoặc lưu thừa không? |
| Đổi yêu cầu xác thực | Có thể phá request | Credential/scope/header có còn phù hợp? |

**Không có một quy tắc “thêm trường luôn an toàn” áp dụng cho mọi wire format.** Tính tương thích phụ thuộc schema, decoder, chính sách unknown fields và lời hứa của cả hai bên.

## 20. Contract test cho schema, null và dữ liệu ngoài không tin cậy

Ranh giới tích hợp phải giả định **dữ liệu ngoài có thể không đúng như kỳ vọng**:

~~~json
{
  "id": "c-1",
  "displayName": null
}
~~~

Với domain `Customer` hiện tại, `displayName` không được null. Adapter nên:

1. Từ chối dữ liệu sai với lỗi nhận diện được.
2. Hoặc áp dụng quy tắc phục hồi đã được **hợp đồng công bố rõ**, ví dụ dữ liệu ngoài cho phép fallback cụ thể.

Không nên âm thầm tạo `Customer(c-1, "UNKNOWN")` chỉ vì một parser trả null nếu business logic cần biết nguồn bị lỗi. Một giá trị default có thể khiến dữ liệu bị hỏng đi sâu vào pipeline và gây quyết định sai.

### Bảng edge cases cho parser/mapping

| Kiểu dữ liệu | Input test | Kỳ vọng tùy hợp đồng |
| --- | --- | --- |
| String | null, rỗng, whitespace, Unicode | Chấp nhận/chuẩn hóa/từ chối theo quy tắc cụ thể |
| Number | quá giới hạn `long`, số âm, decimal | Kiểm tra overflow, scale, giới hạn |
| Date/time | `Z`, offset `+07:00`, local time thiếu zone | Chuyển về `Instant` hoặc loại có ngữ nghĩa rõ |
| Enum | giá trị mới chưa biết | Từ chối có kiểu hoặc dùng `UNKNOWN` đã định nghĩa |
| Collection | null, rỗng, phần tử null, trùng, đảo thứ tự | Giữ/loại/lỗi theo contract |
| Object | thiếu trường, sai kiểu, trường lạ | Xác định required/optional và policy unknown |
| Identifier | dấu cách, dấu `/`, Unicode, ký tự cần URL encode | Validation và encoding đúng ranh giới |

Đặc biệt, **serialization/deserialization là phép chuyển đổi có thể mất thông tin**. Contract test nên có một số ca **round-trip** khi hợp đồng yêu cầu:

\[
\operatorname{decode}(\operatorname{encode}(x)) \simeq x
\]

Dấu `≃` cho phép những khác biệt được nêu rõ như thứ tự key trong JSON hoặc định dạng chuẩn hóa, không cho phép mất ID hoặc sai tiền tệ.

## 21. Hợp đồng cho thao tác ghi: không chỉ kiểm tra kết quả trả về

Tra cứu `findById` tương đối đơn giản. Với thao tác ghi như **lưu đơn, trừ tồn kho hoặc tạo giao dịch**, hợp đồng phải có thêm **tác dụng phụ và tính nhất quán**.

Giả sử:

~~~java
record ReservationRequest(
    String requestKey,
    String sku,
    int quantity
) {
    ReservationRequest {
        java.util.Objects.requireNonNull(requestKey);
        java.util.Objects.requireNonNull(sku);
        if (requestKey.isBlank() || sku.isBlank() ||
            quantity <= 0) {
            throw new IllegalArgumentException(
                "invalid reservation"
            );
        }
    }
}

record ReservationReceipt(
    String reservationId,
    String requestKey
) {}

@FunctionalInterface
interface ReservationPort {
    ReservationReceipt reserve(ReservationRequest request);
}
~~~

Một số điều **có thể** được quy định trong hợp đồng:

- Với request hợp lệ, tạo một reservation hoặc trả kết quả đã tồn tại theo chính sách.
- Gửi lại **cùng `requestKey` và cùng nội dung** không tạo một reservation thứ hai.
- Gửi lại **cùng `requestKey` nhưng nội dung khác** phải báo xung đột.
- Không có giao dịch thành công nào khi validation thất bại.
- Lỗi tạm thời không được báo thành “đã reserve” khi chưa có bằng chứng commit.

**Idempotency** không phải tính năng tự động của `Supplier`, `Stream` hay `Optional`. Nó là hợp đồng giữa caller, adapter và storage/provider, thường cần cơ chế lưu khóa, unique constraint hoặc transaction.

### Kiểm tra số lần gọi không thay thế kiểm tra trạng thái cuối

~~~text
assert repository.reserve(...) được gọi 1 lần
                    ≠
assert hệ thống đã tạo đúng 1 reservation
~~~

Một lời gọi có thể timeout sau khi server đã commit; một lần retry có thể gây trùng nếu không có idempotency. Để kiểm chứng hợp đồng ghi, cần **truy vấn trạng thái cuối qua một đường quan sát độc lập**, hoặc kiểm tra log sự kiện/transaction theo chính sách đã định nghĩa.

## 22. Contract test cho transaction và tính nguyên tử

Giả sử một bước lưu cần:

1. Tạo reservation.
2. Ghi ledger event.
3. Chỉ báo thành công khi cả hai bền vững.

Nếu hai bước thuộc **cùng một transaction DB**, hợp đồng có thể yêu cầu:

\[
\text{commit cả hai}
\quad\lor\quad
\text{không commit bước nào}
\]

Để test:

~~~text
Fixture: DB sạch
  │
  ▼
Cấu hình bước ledger cố ý thất bại
  │
  ▼
Gọi application service/adapter
  │
  ├── nhận lỗi đã định nghĩa
  │
  ▼
Đọc DB bằng connection độc lập
  ├── reservation không tồn tại
  └── ledger event không tồn tại
~~~

Nếu hệ thống ghi vào **hai hệ khác nhau** (DB và message broker), thường **không thể suy ra tính nguyên tử xuyên hệ thống** từ một transaction JDBC. Khi đó kiến trúc có thể dùng **transactional outbox, saga hoặc cơ chế bù trừ**. Contract test phải bám **bảo đảm thực sự của thiết kế**; không đòi tính nguyên tử chưa được hệ thống hứa.

### Kiểm tra trạng thái thay vì chỉ verify thứ tự phương thức

Test mock:

~~~java
// verify(repository).save(...);
// verify(eventPublisher).publish(...);
~~~

chỉ chứng minh code cố gắng gọi hai dependency trong một lần chạy. Nó không chứng minh database đã commit hoặc broker đã nhận event. Bằng chứng tích hợp phải quan sát **trạng thái tồn tại, rollback hoặc message thực sự được gửi** theo boundary.

### Đừng cho test tác động production

Test ghi, xóa, publish hoặc thanh toán chỉ được chạy trên tài nguyên test **được cô lập và có quyền thích hợp**. Không dùng “dữ liệu giả” trong production DB rồi hy vọng xóa lại là đủ.

## 23. Hợp đồng cho message adapter và xử lý lặp

Một adapter đọc message có thể nhận dữ liệu theo mô hình **at-least-once delivery**, nghĩa là một thông điệp có thể được giao lại. Nếu handler tính toán thuần nhưng sau đó ghi database, tính đúng đắn phụ thuộc cách kết hợp **decode → validate → decide → persist → acknowledge**.

~~~text
Broker message
    │
    ▼
Decode payload
    │
    ▼
Validate schema, messageId, version
    │
    ▼
Pure decision
    │
    ▼
Idempotent persistence / transaction
    │
    ▼
Ack hoặc retry theo kết quả
~~~

Contract tests cần thống nhất:

- Tên topic/queue và routing key.
- Header về schema version, correlation ID, tenant/context nếu cần.
- Kiểu dữ liệu, encoding và trường bắt buộc.
- Message trùng ID được xử lý theo chính sách idempotency.
- Lỗi tạm thời được retry với giới hạn; lỗi payload vĩnh viễn có chính sách reject/dead-letter.
- Ack diễn ra ở thời điểm nào so với commit.
- Có bảo đảm thứ tự theo partition/key hay không.

Một fake queue giữ mọi message đúng một lần **không đủ** để xác minh adapter xử lý duplicate/redelivery. Cần fixture cố ý phát **cùng message hai lần**, thay đổi thứ tự hoặc chèn failure ở đúng giai đoạn.

### “Exactly once” phải được định nghĩa ở ranh giới quan sát

Một broker/framework có thể cung cấp một số bảo đảm giao message/transaction, nhưng không tự chứng minh một callback gửi email hay gọi API bên ngoài **chỉ gây hiệu ứng đúng một lần**. Contract nên nói rõ điều cần bảo đảm là **một bản ghi tồn tại, một charge hợp lệ hay một event ID được xử lý idempotent**, không chỉ dùng nhãn “exactly-once” mơ hồ.

## 24. Timeout, retry và cancellation cũng là một phần hợp đồng

Hợp đồng của một adapter không chỉ gồm kết quả khi mọi thứ hoạt động tốt. Khi tài nguyên ngoài bị chậm hoặc ngắt kết nối, caller phải biết:

1. Bao lâu thì một lời gọi được coi là quá thời hạn?
2. Adapter trả exception nào hoặc biến thể lỗi nào?
3. Có tự retry không, tối đa bao nhiêu lần?
4. Retry có an toàn với **thao tác ghi** không?
5. Khi caller hủy, việc đang chạy có dừng hoặc giải phóng resource không?

Ví dụ contract về deadline:

~~~text
findById(id)
  ├── có kết quả trước deadline → Customer
  ├── 404 trước deadline         → Empty
  ├── HTTP 500/connection reset  → Unavailable
  └── không hoàn thành kịp      → Timeout/Unavailable có phân loại
~~~

Không nên coi “mỗi lần request HTTP có timeout 5 giây” tương đương với “cả service có deadline 5 giây”. Nếu bước lấy connection, retry hoặc queue cũng tốn thời gian, tổng có thể lớn hơn.

### Retry phải dựa trên tính chất thao tác

| Thao tác | Retry có thể phù hợp? | Cần lưu ý |
| --- | --- | --- |
| Đọc dữ liệu idempotent | Thường có thể, nếu lỗi tạm thời | Giới hạn số lần, deadline và backoff |
| Ghi bằng idempotency key | Có thể khi server thực thi đúng hợp đồng | Test request trùng và xung đột payload |
| Gửi email không có deduplication | Có nguy cơ gửi trùng | Không retry mù khi không biết server đã nhận chưa |
| Thanh toán | Chỉ với giao thức/idempotency rõ | Timeout có thể xảy ra sau khi đã commit |
| Message acknowledgment | Phụ thuộc delivery semantics | Cần xét xử lý lặp và thời điểm ack |

### Cách test mà không chờ mạng thật

Một test có thể cung cấp **fake transport** trả lỗi tạm thời theo thứ tự:

~~~java
import java.util.concurrent.atomic.AtomicInteger;

AtomicInteger attempts = new AtomicInteger();

RemoteCustomerClient flaky = id -> {
    if (attempts.incrementAndGet() < 3) {
        throw new DirectoryUnavailableException(
            "temporary outage"
        );
    }
    return new RemoteReply(200, "fixture:c-1:An");
};
~~~

Đây là **fixture cho policy retry**, không phải bảo đảm `HttpCustomerAdapter` đã tự có retry. Nếu service điều phối retry tối đa ba lần, test có thể xác minh nó dừng sau lần thành công và không thử lần thứ tư. Để test **delay/backoff** mà không ngủ thật, tiêm scheduler/clock hoặc một abstraction delay có thể điều khiển.

### Test hủy không nên giả định mọi I/O phản hồi interruption

`Future.cancel(true)` có thể yêu cầu interrupt task, nhưng JDBC/HTTP client hoặc native I/O có thể cần cách hủy riêng. Với `CompletableFuture.cancel(true)`, không được suy ra callback đang chạy chắc chắn nhận interrupt.

Contract nên nói **điều caller quan sát được** khi hủy (future báo hủy, request không được tiếp tục gửi phản hồi thành công, cleanup được khởi động), đồng thời có integration test cho hành vi resource thật nếu cần.

## 25. Tạo failure có kiểm soát thay vì dựa vào lỗi ngẫu nhiên

Một test cần xác minh “khi repository thất bại, adapter phải báo lỗi hạ tầng” không nên hy vọng mạng tình cờ mất kết nối trong CI.

Ta có thể:

- Dùng fake repository ném exception rõ ràng cho **unit test** ánh xạ lỗi.
- Dùng mock HTTP server trả 500, 429, body hỏng hoặc đóng socket để kiểm thử transport.
- Dùng database test không có bảng hoặc user thiếu quyền để kiểm tra lỗi SQL.
- Giới hạn thời gian phản hồi server test để kiểm tra timeout.
- Tạo sự kiện trùng và out-of-order ở message test.
- Chèn một lỗi **sau khi bước A đã commit** để kiểm tra khả năng phục hồi/đền bù.

### Không dùng sleep làm bằng chứng thứ tự

~~~java
// Không đáng tin nếu chỉ dựa vào scheduler:
Thread.sleep(100);
assertTrue(backgroundTaskHasRun);
~~~

Thời gian scheduler, GC, máy CI bận và network có thể khiến test flaky. Với tác vụ trong JVM, dùng `CountDownLatch`, `Phaser`, `CompletableFuture` và timeout hữu hạn để **điều phối trạng thái có thể quan sát**.

Ví dụ chạy task được giữ lại có kiểm soát:

~~~java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

ExecutorService executor = Executors.newSingleThreadExecutor();
CountDownLatch started = new CountDownLatch(1);
CountDownLatch release = new CountDownLatch(1);

try {
    Future<String> task = executor.submit(() -> {
        started.countDown();
        release.await();
        return "DONE";
    });

    if (!started.await(2, TimeUnit.SECONDS)) {
        throw new AssertionError("task did not start");
    }

    if (task.isDone()) {
        throw new AssertionError("task finished too early");
    }

    release.countDown();

    String result = task.get(2, TimeUnit.SECONDS);
    if (!"DONE".equals(result)) {
        throw new AssertionError("unexpected result");
    }
} finally {
    release.countDown();
    executor.shutdownNow();
}
~~~

Ví dụ là một **đoạn dùng bên trong một phương thức có khai báo/ xử lý checked exceptions**, không phải nội dung đặt trực tiếp ở top-level file Java. Nó minh họa việc kiểm soát điều kiện bắt đầu và kết thúc. Với test tích hợp mạng, fake server cũng cần readiness signal phù hợp thay vì chỉ ngủ một khoảng rồi hy vọng server đã listen.

## 26. Eventual consistency: không nhầm độ trễ nhìn thấy với sai hợp đồng

Không phải mọi hệ thống ghi xong là tất cả reader lập tức nhìn thấy dữ liệu. Một cache, search index hoặc replica có thể tuân theo mô hình **eventual consistency**.

Hợp đồng cần phân biệt:

- **Strong read-after-write:** đọc sau commit phải thấy ngay thay đổi ở đường đọc được quy định.
- **Eventual visibility:** thay đổi sẽ xuất hiện sau một khoảng theo điều kiện/giới hạn đã công bố.
- **Không có cam kết độ trễ cố định:** test phải kiểm soát kỳ vọng thực tế, tránh tự đặt deadline tùy ý rồi coi đó là bug chức năng.

Nếu contract có giới hạn “dữ liệu phải xuất hiện trong 3 giây ở môi trường test”, có thể dùng polling có deadline:

~~~java
import java.time.Duration;
import java.time.Instant;

static void awaitVisible(
    CustomerPort port,
    CustomerId id,
    Duration budget
) throws InterruptedException {

    Instant deadline = Instant.now().plus(budget);

    while (Instant.now().isBefore(deadline)) {
        if (port.findById(id).isPresent()) {
            return;
        }
        Thread.sleep(25);
    }

    throw new AssertionError(
        "customer not visible before deadline"
    );
}
~~~

Đây là **hàm kiểm thử tích hợp minh họa**, không phải vòng lặp polling production. Nó sử dụng đồng hồ thật và sleep rất ngắn nên vẫn chịu nhiễu scheduler; trong unit test, nên tiêm clock/scheduler điều khiển được. Ngoài ra, bản thân `port.findById` phải có **timeout riêng** nếu có thể chặn vô hạn, nếu không deadline của vòng while không bảo đảm test kết thúc.

Quan trọng: **đừng dùng eventual-consistency polling để che lỗi mapping**. Nếu dữ liệu luôn trả sai ID hoặc thiếu trường, retry thêm nhiều lần không khiến kết quả đúng.

## 27. Kiểm thử đồng thời và thứ tự ở adapter

Một port tra cứu bất biến có thể được gọi đồng thời nếu implementation thread-safe, nhưng **interface không tự tạo ra thread safety**. Ví dụ `InMemoryCustomerAdapter` dùng bản sao Map bất biến với record bất biến nên việc đọc đồng thời đơn giản; JDBC adapter lấy connection riêng cho mỗi lời gọi, nhưng `DataSource` và transaction policy phải được kiểm tra theo cấu hình thực.

### Hợp đồng nào cần kiểm thử concurrency?

- Hai request cùng ID có thể đọc cùng dữ liệu hợp lệ.
- Cache/memoization không trả object chưa được khởi tạo đầy đủ.
- Nhiều lời gọi cập nhật cùng một entity không gây lost update nếu contract hứa optimistic locking/version.
- Ghi có idempotency key không tạo bản ghi trùng dưới cạnh tranh.
- Không quá `N` lời gọi đồng thời tới provider nếu adapter hứa bulkhead giới hạn.
- Cancellation/timeout của request này không đóng connection dùng bởi request khác.

**Không nên áp một test song song vào mọi port chỉ để tăng coverage.** Nếu port không hứa thứ tự kết quả khi hai thao tác ghi đồng thời, test không được khẳng định một thứ tự tùy ý là bắt buộc.

### Tránh dùng counter không đồng bộ trong test concurrency

~~~java
// Không dùng bộ đếm shared int++ để khẳng định số task:
int[] unsafeCount = {0};
// callbacks.parallelStream().forEach(x -> unsafeCount[0]++);
~~~

Nếu cần quan sát số lời gọi, dùng `AtomicInteger` hoặc một test double thread-safe; nhưng atomic counter **không tự làm các logic nghiệp vụ khác an toàn**.

### Có thể kiểm tra tính chất bằng hàng rào đồng thời

Đối với update có race condition, một fixture có thể dùng `CountDownLatch` cho hai worker bắt đầu từ một mốc chung, sau đó quan sát database. Đừng dùng `Thread.sleep` để “tăng xác suất race” rồi coi một lần test pass là bằng chứng chính xác.

Một số thuộc tính concurrency cần thử **nhiều lần/đa cấu hình**; nếu test vẫn nondeterministic, nên bổ sung invariant ở storage (unique constraint, optimistic lock) và test trực tiếp cơ chế đó.

## 28. Kiểm thử xác thực, phân quyền và bảo vệ dữ liệu

Một adapter có thể trả giá trị đúng nhưng vi phạm hợp đồng bảo mật:

- Không gửi credential cần thiết.
- Gửi credential vào URL/query string thay vì header.
- Log toàn bộ access token hoặc dữ liệu nhạy cảm.
- Bỏ qua tenant ID, khiến dữ liệu của tenant A bị trả cho tenant B.
- Đổi 403 thành 404 không theo chính sách đã thống nhất.
- Cho phép user không có quyền đọc bản ghi của user khác.

Contract test cần phản ánh những gì API **công khai cam kết**:

~~~text
Request có quyền đúng        → kết quả hợp lệ
Request không có credential  → lỗi xác thực
Request có credential sai    → lỗi xác thực
Request có quyền thiếu       → lỗi phân quyền
Request khác tenant          → bị từ chối/ẩn dữ liệu theo policy
~~~

Không in token thật trong báo cáo test. Dùng token thử nghiệm, chứng thư/cấu hình giả hoặc dịch vụ auth trong môi trường tách biệt; log nên được kiểm tra theo dạng **không lộ secret**.

### Hợp đồng lỗi và quyền riêng tư có thể tương tác

Một hệ thống có thể chọn trả 404 cho resource không có quyền truy cập để không tiết lộ sự tồn tại. Khi đó không được áp cứng quy tắc “403 luôn là access denied” từ ví dụ trên sang mọi API. **Hợp đồng bảo mật thực tế của provider là nguồn quyết định**, và adapter phải diễn đạt nó chính xác trong kiểu kết quả/lỗi của port.

## 29. Cách chạy contract test trong CI/CD

Một pipeline kiểm thử hợp lý có thể chia thành các tầng:

~~~text
Thay đổi code
   │
   ▼
Unit tests
   ├── mapper / pure function / validation
   └── service với fake port
   │
   ▼
Shared port contract suite
   ├── in-memory adapter
   └── adapter ứng dụng đã triển khai
   │
   ▼
Integration contract tests
   ├── JDBC + database test
   ├── HTTP client + mock server thật
   └── message adapter + broker test
   │
   ▼
Consumer-provider verification
   ├── hợp đồng đang được consumer dùng
   └── provider state có thể tái tạo
   │
   ▼
Smoke / end-to-end phù hợp
   │
   ▼
Cho phép phát hành khi các cổng cần thiết đạt
~~~

Không phải dự án nào cũng cần từng tầng ở mỗi commit. Nhưng test **quan trọng cho compatibility** phải chạy ở thời điểm có thể ngăn bản phát hành phá consumer, và không nên chỉ chạy khi sự cố đã xảy ra.

### Gắn kết với versioning

Khi nhiều consumer triển khai độc lập:

- Biết **consumer phiên bản nào đang sử dụng provider**.
- Xác minh provider mới với các contract còn hiệu lực.
- Không xóa trường/endpoint khi consumer cũ vẫn còn phụ thuộc.
- Phân biệt thay đổi **tương thích** với thay đổi yêu cầu migration.
- Lưu artifact contract cùng thông tin version, branch hoặc build ID.

Một file contract lỗi thời mà không còn consumer nào dùng có thể gây cản trở vô ích; ngược lại, chỉ xác minh hợp đồng của phiên bản consumer mới nhất có thể bỏ sót consumer cũ đang chạy. Chiến lược verify phải bám **ma trận phiên bản triển khai thực**.

### Không làm green build bằng cách bỏ qua test thiếu môi trường

Nếu không có database test hoặc provider state cần thiết, đừng tự đổi test tích hợp thành mock rồi báo tất cả đã qua. Có thể:

1. Tách rõ suite không chạy vì môi trường chưa sẵn sàng.
2. Ghi trạng thái **not executed/infrastructure unavailable**, không gộp thành pass.
3. Quy định suite nào là điều kiện release.
4. Khôi phục môi trường hoặc chặn release cho những thay đổi phụ thuộc contract.

**Khả năng quan sát chất lượng của pipeline cũng là một phần độ tin cậy.**

## 30. Khi nào nên dùng mock, fake, stub hoặc service thật?

Các tên gọi có thể được dùng khác nhau giữa framework, nhưng cách phân loại thực dụng:

| Test double / môi trường | Vai trò | Không chứng minh |
| --- | --- | --- |
| **Stub** | Trả kết quả đã định sẵn cho lời gọi | Request trên wire có đúng không |
| **Mock** | Ghi nhận/verify interaction cụ thể | DB đã commit hoặc HTTP server thật chấp nhận |
| **Fake** | Implementation đơn giản nhưng chạy được, ví dụ Map | SQL, driver, schema và network hoạt động |
| **Mock HTTP server** | Chạy giao thức thật với response lập trình sẵn | Provider production đang tương thích |
| **Database test** | Kiểm tra JDBC + SQL + schema + transaction | Toàn bộ hạ tầng production giống hệt |
| **Provider test instance** | Kiểm tra API thật của provider có đáp ứng contract | Mọi kịch bản end-to-end đều đúng |
| **Staging/E2E** | Kiểm tra nhiều thành phần kết hợp | Mọi ca biên đều đã được bao phủ |

### Nguyên tắc chọn mức gần thật

**Đặt test ở mức thấp nhất vẫn bắt được loại lỗi cần tìm.**

Nếu muốn test mapper đổi `CustomerRow("c-1","An")` thành `Customer`, không cần database. Nếu muốn bắt lỗi tên cột SQL, **phải đi qua JDBC/DB**. Nếu muốn biết consumer gửi đúng header, **phải đi qua transport HTTP**. Nếu muốn chắc provider đáp ứng giao thức, phải **verify với provider**.

Thêm một mock không bù được việc thiếu test đúng ranh giới.

## 31. Một chiến lược kiểm thử theo hợp đồng cho adapter mới

Khi thêm một adapter, thực hiện theo trình tự:

1. **Chốt contract port:** input hợp lệ, trạng thái không tìm thấy, lỗi, bất biến, thứ tự và hiệu ứng.
2. **Đặt kiểu miền có tên:** record, sealed result hoặc exception có nghĩa; không để null nhập nhằng lan vào lõi.
3. **Tách converter thuần:** DTO/row ↔ domain, kiểm tra ca biên trước.
4. **Viết suite chung:** tái sử dụng expected hành vi của port.
5. **Lập fixture cho implementation:** nguồn test có thể tạo lại, reset và dọn.
6. **Chạy suite trên in-memory/fake:** giúp kiểm tra chính bộ test có kỳ vọng hợp lý.
7. **Chạy suite trên adapter thật:** JDBC/HTTP/message integration cần đi đúng đường hạ tầng.
8. **Test giao thức riêng:** path, schema, header, error code, version.
9. **Test tác dụng phụ và lỗi:** retry, timeout, partial failure, idempotency/transaction.
10. **Test compatibility:** consumer đang chạy, provider mới và phiên bản schema liên quan.
11. **Tích hợp CI:** không bỏ qua suite bắt buộc nếu thay đổi boundary.
12. **Quan sát production:** metrics/log an toàn để phát hiện hành vi môi trường mà test chưa thể tái hiện.

### Chỗ nào cần tách trách nhiệm?

~~~text
CustomerPort interface      ← hợp đồng nghiệp vụ
CustomerMapper              ← phép chuyển đổi thuần
JdbcCustomerAdapter         ← SQL + connection + mapping
HttpCustomerAdapter         ← status policy + decode + mapping
CustomerPortContract        ← assert hành vi chung của port
HttpProtocolContract        ← assert wire schema/request/response
InfrastructureFixture       ← DB/HTTP/broker test + cleanup
~~~

Không nhất thiết tạo một lớp Java cho mỗi tên trong sơ đồ. Đây là **phân chia trách nhiệm**, giúp mỗi test thất bại chỉ về một loại hợp đồng cụ thể.

## 32. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách sửa |
| --- | --- | --- |
| Chỉ test implementation fake rồi kết luận adapter JDBC đúng | Bỏ sót lỗi SQL/connection | Chạy cùng contract trên DB test |
| Chỉ verify method mock được gọi | Không kiểm tra trạng thái hay tác dụng phụ thực | Dùng assert kết quả/state phù hợp |
| Expected lấy từ chính adapter đang test | Hai giá trị cùng sai vẫn pass | Fixture/expected độc lập |
| Trộn 404 với timeout thành `Optional.empty()` | Caller quyết định sai về dữ liệu thiếu | Phân loại absence và failure |
| Tạo default khi payload lỗi mà không quy định | Che dữ liệu ngoài hỏng | Quy tắc mapping/validation rõ |
| Không reset fixture giữa test | Test phụ thuộc thứ tự, flaky | Môi trường/data tách biệt |
| Tin rollback transaction của test luôn bao phủ adapter | Adapter có thể dùng connection khác | Kiểm soát scope transaction thật |
| Mock cả decoder và transport rồi khẳng định JSON đúng | Không kiểm tra parser thật | Test wire/schema với decoder thật |
| Chỉ chạy producer verification với một consumer mới nhất | Có thể phá consumer cũ | Ma trận contract theo version đang dùng |
| Dùng schema strict nhưng tưởng thêm trường luôn tương thích | Consumer fail khi provider bổ sung | Kiểm tra unknown-field policy |
| Chỉ test happy path 200 | Không biết lỗi 401/404/503 | Ma trận lỗi và edge cases |
| Dùng sleep để đợi async | Flaky ở CI | Latch, polling deadline, fixture có kiểm soát |
| Bỏ qua deadline của phép I/O bị chặn | Test treo dù vòng polling có deadline | Timeout ở transport và test harness |
| Bọc retry vô hạn quanh lỗi dữ liệu | Không thể phục hồi, tốn tài nguyên | Phân biệt lỗi vĩnh viễn/tạm thời |
| Xem timeout là chưa commit | Retry có thể ghi trùng | Idempotency và trạng thái quan sát |
| Verify publish một lần rồi khẳng định exactly-once | Broker/provider có thể giao lại | Test duplicate/redelivery + state cuối |
| Dùng database production làm fixture test | Rủi ro mất dữ liệu và bảo mật | DB/test resource tách biệt |
| Ghi secret vào log assertion | Rò thông tin nhạy cảm | Fake credentials, kiểm tra redaction |
| Assert thứ tự Map/Set không cam kết | Test khóa vào implementation | Chỉ assert điều hợp đồng yêu cầu |
| Xem lần test pass là bằng chứng hiệu năng | Không đo latency, contention hoặc tải | Thử tải/metrics riêng |
| Bỏ test không chạy do thiếu hạ tầng và báo PASS | Hiểu sai mức độ xác minh | Phân loại skipped/not executed, release gate |
| Nhầm “port contract” với “protocol contract” | Một lớp đúng nhưng wire sai | Kiểm thử cả hai ranh giới |

Mẫu số chung: **một test chỉ chứng minh được điều mà môi trường và assertion của nó thực sự quan sát**. Độ tin cậy của contract testing đến từ việc gọi tên chính xác phạm vi ấy.

## 33. Property-based và metamorphic testing cho hợp đồng

Kiểm thử với một fixture `c-1 → An` cần thiết nhưng chưa đủ. Khi số lượng trường hợp đầu vào lớn, có thể dùng **property-based testing** để tạo nhiều dữ liệu và kiểm tra **bất biến chung** thay vì so từng giá trị bằng tay.

Ví dụ, với converter `CustomerMapper.fromRow`, một thuộc tính là:

\[
\forall\ id,name\ \text{hợp lệ}:
\quad
\operatorname{fromRow}(id,name).id.value = id
\]

\[
\operatorname{fromRow}(id,name).displayName = name
\]

Một phép thử giản lược chỉ dùng JDK:

~~~java
import java.util.List;

class MapperProperties {
    static void run() {
        List<String> ids = List.of(
            "c-1", "USER_20", "khach-03"
        );
        List<String> names = List.of(
            "An", "Bình", "Tên có dấu"
        );

        for (String id : ids) {
            for (String name : names) {
                Customer customer = CustomerMapper.fromRow(
                    new CustomerRow(id, name)
                );

                if (!customer.id().value().equals(id)) {
                    throw new AssertionError("id changed");
                }
                if (!customer.displayName().equals(name)) {
                    throw new AssertionError("name changed");
                }
            }
        }
    }
}
~~~

Đoạn này là **enumeration của một tập ca nhỏ**, không tự trở thành một framework property-based testing. Các công cụ sinh dữ liệu như jqwik hoặc QuickTheories có thể mở rộng tập input và thu nhỏ phản ví dụ, nhưng các luật cần kiểm tra vẫn do tác giả thiết kế.

### Metamorphic relations: kiểm tra quan hệ giữa các lần chạy

Khi không dễ biết trước toàn bộ kết quả, có thể kiểm tra **quan hệ phải đúng**:

- Tra cùng ID trên fixture read-only hai lần phải cho **cùng giá trị**.
- Thay thứ tự các row đầu vào khi contract không phụ thuộc thứ tự **không làm thay đổi tập kết quả**.
- Thêm một customer độc lập vào fixture không được làm thay đổi kết quả tra ID cũ, nếu port không hứa side effect khác.
- Encode rồi decode một giá trị hợp lệ phải tái tạo **cùng ý nghĩa miền** theo hợp đồng.
- Lặp request ghi có idempotency key không làm tăng số reservation khi nội dung giữ nguyên.

Nhưng phải cẩn thận với các tiền đề: một search API **có ranking**, một cache đang có TTL hoặc một endpoint **trả thời gian mới nhất** có thể **không** có tính bất biến theo thứ tự/thời gian như ví dụ trên. Luật test phải là một phần của hợp đồng, không phải giả định xuất phát từ mong muốn của người kiểm thử.

### Mutation testing giúp kiểm tra chất lượng bộ hợp đồng

Một cách đánh giá suite là chủ động thay một quy tắc:

- Đổi ánh xạ HTTP 404 từ `Optional.empty()` thành exception.
- Bỏ bước kiểm tra ID không khớp.
- Đổi thứ tự trường `id` và `displayName` khi map.
- Nuốt `SQLException` thành empty.

Nếu suite **vẫn pass**, các assertion có thể chưa bảo vệ đúng điểm cần thiết. Mutation testing có thể có công cụ hỗ trợ, nhưng ngay cả một phản ví dụ thực hiện thủ công khi review cũng giúp phát hiện test thiếu chiều sâu.

## 34. Bài tập thực hành

Các bài dùng **Java 17**. Hãy xác định rõ **input, output, lỗi, hiệu ứng, ranh giới quan sát** trước khi viết code. Với test HTTP/DB/broker, dùng tài nguyên thử nghiệm tách biệt; không cần thực sự kết nối Internet hoặc production để làm phần phân tích.

### Bài 1 — Viết hợp đồng cho một cổng tra cứu

Định nghĩa `ProductPort.findBySku(ProductSku)` trả `Optional<Product>`. Viết bảng gồm: SKU tồn tại, SKU không tồn tại, null input, dữ liệu ngoài thiếu giá, database timeout. Phân loại cái nào là **absence** và cái nào là **failure**.

### Bài 2 — Shared contract suite

Viết một hàm `verify(Supplier<? extends ProductPort> fixture)` chạy cùng bộ assert với hai implementation: `InMemoryProductAdapter` và một implementation khác. Mỗi fixture có một SKU tồn tại và một SKU không tồn tại; expected phải được định nghĩa **không phụ thuộc kết quả trả từ SUT**.

### Bài 3 — Chỉ test fake thì còn thiếu gì?

Giả sử suite ở Bài 2 pass với `InMemoryProductAdapter`. Nêu **ít nhất năm** lỗi mà test này không thể bắt trong `JdbcProductAdapter`: gợi ý schema, SQL, transaction, connection và null mapping. Đề xuất môi trường test để phát hiện chúng.

### Bài 4 — Mapper thuần

Cho `ProductRow(String sku,String name,long priceCents)`. Viết `ProductMapper.fromRow` bảo vệ bất biến: SKU/tên không blank, giá không âm. Kiểm thử các ca hợp lệ, giá âm, null và tiếng Việt. Thảo luận vì sao adapter **không nên tự đổi giá từ cent sang đồng** nếu contract không quy định.

### Bài 5 — JDBC hợp đồng lỗi

Viết skeleton `JdbcProductAdapter` dùng `PreparedStatement` và `try-with-resources`. Xác định kỳ vọng khi không có row, nhiều row cùng SKU, mất connection và row sai dữ liệu. Không dùng SQL nối chuỗi trực tiếp từ SKU.

### Bài 6 — Contract ở hai mức khác nhau

Với một endpoint `GET /products/{sku}`, hãy lập hai bộ test:

1. Port contract cho `Optional<Product> findBySku(ProductSku)`.
2. HTTP protocol contract cho method, path, header, status, body JSON.

Nêu một lỗi mà port contract có thể không bắt và một lỗi mà wire test có thể không bắt.

### Bài 7 — Status 404 và 503

Tạo `RemoteClient` giả trả HTTP 200, 404, 401, 503. Kiểm thử adapter chọn giá trị hoặc exception đúng theo hợp đồng đã công bố. Thêm ca 200 nhưng payload hỏng; kiểm tra lỗi decoder **không bị đổi thành empty**.

### Bài 8 — Trường JSON bổ sung

Provider thêm trường `preferredLocale` vào response. Consumer cũ chỉ dùng `id` và `displayName`. Viết hai trường hợp: decoder bỏ qua trường lạ và decoder từ chối trường lạ. Giải thích vì sao không thể phát biểu “thêm trường luôn tương thích”.

### Bài 9 — Consumer-driven contract

Mô tả consumer dùng endpoint tìm sản phẩm. Viết ba interaction: sản phẩm tồn tại, không tồn tại và unauthorized. Xác định provider state phải được tạo thế nào. Nếu provider mới đổi trường `priceCents` thành `price`, consumer nào cần được verify trước khi deploy?

### Bài 10 — Fixture và transaction

Một test JUnit chèn dữ liệu bằng connection A trong transaction, nhưng adapter lấy connection B từ `DataSource`. Hãy giải thích vì sao rollback của A có thể **không** xóa những thay đổi do B commit. Đề xuất cách cô lập và cleanup không phụ thuộc thứ tự test.

### Bài 11 — Tính nguyên tử khi ghi

Ứng dụng cần lưu order và ledger record. Dùng môi trường test để gây lỗi tại bước ghi ledger. Viết test quan sát database sau lỗi: nếu contract cam kết atomic transaction, order và ledger phải cùng không tồn tại. Nếu hệ thống dùng transactional outbox, hãy thay đổi kỳ vọng để phù hợp.

### Bài 12 — Idempotency dưới retry

Thiết kế `ReservationPort.reserve(request)` với `requestKey`. Gửi hai request cùng key/cùng nội dung rồi kiểm tra chỉ có một reservation. Sau đó gửi cùng key nhưng số lượng khác và kiểm tra lỗi xung đột. Giải thích vì sao verify mock gọi `reserve` một lần **không chứng minh** idempotency của provider.

### Bài 13 — Message bị giao lại

Một consumer nhận cùng `messageId` hai lần do broker redelivery. Viết contract cho bước decode, validate, lưu trạng thái, ack. Xác định **khi nào** hệ thống được phép ack và cách bảo đảm cùng message không tạo hiệu ứng lưu trùng.

### Bài 14 — Timeout và failure classification

Tạo fake transport trả lỗi tạm ở hai lần đầu, thành công ở lần thứ ba. Viết service retry có giới hạn; kiểm tra số lần thử và không retry trên lỗi dữ liệu hỏng. Bổ sung deadline và giải thích vì sao timeout ở `CompletableFuture` không tự hủy underlying HTTP/DB operation.

### Bài 15 — Đồng hồ giả và dữ liệu hết hạn

Thiết kế một adapter tra token có trường `expiresAt`. Tiêm `Clock.fixed(...)` và kiểm thử token còn hạn, đúng thời điểm hết hạn, đã hết hạn. Xác định hợp đồng biên `expiresAt == now` và không dùng sleep để đi qua ranh giới thời gian.

### Bài 16 — Eventual consistency

Giả sử provider hứa dữ liệu mới sẽ nhìn thấy trong một deadline định nghĩa. Viết test polling có timeout hữu hạn. Phân biệt việc **chưa nhìn thấy tạm thời** với **đã nhìn thấy nhưng mapping sai giá trị**. Vì sao retry không chữa được lỗi converter sai?

### Bài 17 — Kiểm thử concurrency

Hai worker cùng gửi một request với idempotency key giống nhau. Dùng `CountDownLatch` tạo điểm xuất phát chung, rồi kiểm tra trạng thái cuối trong storage. Vì sao dùng `AtomicInteger` để đếm số callback không đủ chứng minh unique constraint hay correctness của transaction?

### Bài 18 — Hợp đồng bảo mật

Thiết kế test cho endpoint yêu cầu authentication và phân quyền theo tenant. Có ca credential đúng, thiếu, sai và truy cập khác tenant. Nêu cách test **không làm lộ credential**, và giải thích vì sao một API có thể cố ý trả 404 thay cho 403 theo chính sách bảo mật.

### Bài 19 — Kiểm tra năng lực của bộ test

Một suite luôn pass trên adapter hiện tại. Hãy cố ý tạo bốn mutation: sai 404, sai mapping ID, nuốt SQLException và trả cache mutable. Chỉ ra test nào bắt từng mutation. Nếu thiếu, bổ sung assertion theo **hợp đồng quan sát được**.

### Bài 20 — Lập kế hoạch CI

Một nhóm có adapter in-memory, JDBC, HTTP và message; provider HTTP triển khai độc lập. Thiết kế các tầng test theo thời điểm PR, nightly, pre-release. Xác định suite nào bắt buộc để cho phép release, cách xử lý **test không chạy do hạ tầng thiếu** và cách verify provider với các consumer version vẫn đang hoạt động.

## 35. Checklist trước khi chấp nhận một adapter

1. **Port đang hứa gì?** Đã ghi input, output, lỗi, thứ tự, hiệu ứng và đặc tính nhất quán chưa?
2. **Ai là consumer?** Có nhiều phiên bản consumer hoặc dịch vụ khác dùng chung hợp đồng không?
3. **Hợp đồng chỉ là Java interface hay còn là wire schema?** Đã test cả những boundary có liên quan?
4. **Mapping có tách khỏi I/O không?** Có unit test thuần cho DTO/row/domain?
5. **Nullable/empty/error có phân biệt rõ không?** Không nuốt lỗi hạ tầng thành không tìm thấy.
6. **Giá trị ngoài có bất biến miền không?** Có bảo vệ ID, dữ liệu bắt buộc, giá, thời gian, enum?
7. **Có shared contract suite không?** Các implementation cùng chịu những kỳ vọng công khai?
8. **Expected độc lập với SUT không?** Không tự gọi implementation để làm oracle cho chính nó.
9. **Adapter thật đã được test chưa?** JDBC với DB, HTTP với socket/schema, broker với message thật theo phạm vi?
10. **Test double có đúng vai trò không?** Không coi fake/mock là bằng chứng cho network/schema thật.
11. **Fixture có tái tạo và dọn sạch không?** Test không phụ thuộc thứ tự hoặc dữ liệu cũ.
12. **Có kiểm thử trường hợp lỗi không?** 404, 401/403, 429/503, timeout, payload hỏng, DB failure?
13. **Có giới hạn thời gian test không?** Không treo vì chờ vô hạn hoặc sleep vô căn cứ.
14. **Thao tác ghi có bảo đảm cụ thể không?** Transaction, rollback, idempotency, duplicate key?
15. **Message có thể bị giao lại không?** Đã test redelivery, ack, retry và dead-letter?
16. **Có yêu cầu nhất quán theo thời gian không?** Strong read, eventual, TTL, clock, deadline?
17. **Có concurrency và resource ownership không?** Không chia fixture/connection không an toàn?
18. **Có chính sách compatibility không?** Unknown field, enum mới, version, schema migration?
19. **Có kiểm thử bảo mật không?** Authentication, authorization, multi-tenant, redaction?
20. **Test chạy ở CI lúc nào?** Suite bắt buộc không bị âm thầm skip, contract versions còn sống được verify?
21. **Báo cáo pass có nói đúng phạm vi không?** Phân biệt unit, fake, integration, provider và E2E.
22. **Có theo dõi production không?** Metrics, trace, lỗi mapping/timeout giúp phát hiện trường hợp test chưa thấy.

## 36. Ghi nhớ

**Kiểm thử hợp đồng bảo vệ những hành vi quan sát được tại ranh giới, thay vì bảo vệ cách implementation được viết bên trong.** Một adapter JDBC, HTTP hay in-memory có thể dùng cơ chế hoàn toàn khác nhưng vẫn phải đáp ứng cùng một `CustomerPort`: với dữ liệu hợp lệ trả đúng giá trị, không tìm thấy thì trả empty, còn lỗi dữ liệu và lỗi hạ tầng phải được phân biệt rõ.

Trong kiến trúc **ports and adapters**, một bộ kiểm thử chung giúp kiểm tra **khả năng thay thế implementation**. Tuy nhiên, test fake không chứng minh SQL hoạt động, test mock transport không chứng minh URL/header/schema đúng và test hợp đồng HTTP ở consumer không chứng minh provider thật đáp ứng. Cần kiểm chứng **đúng ranh giới** bằng môi trường phù hợp và hiểu mỗi loại test có thể — hoặc không thể — quan sát điều gì.

Với những thao tác ghi hoặc giao tiếp bất đồng bộ, hợp đồng còn bao gồm **transaction, retry, idempotency, timeout, message redelivery và dữ liệu nhất quán theo thời gian**. Những cam kết này không tự xuất hiện từ một interface Java hay một lambda. Chúng đòi hỏi cơ chế hạ tầng, fixture đáng tin và assertion về **trạng thái cuối cùng**.

Tư duy **FUNCTIONAL_PROGRAMMING** giúp làm việc đó rõ ràng hơn: **tách phép ánh xạ/kiểm tra thuần khỏi I/O, dùng kiểu dữ liệu có tên để mô hình hóa lỗi và giá trị thiếu, giữ nguồn phụ thuộc tường minh, rồi kiểm thử hiệu ứng ở ranh giới được điều phối**. Khi hợp đồng được viết rõ và xác minh ở nhiều mức, việc thay công nghệ tích hợp sẽ ít làm thay đổi ý nghĩa nghiệp vụ mà các phần còn lại của chương trình dựa vào.
