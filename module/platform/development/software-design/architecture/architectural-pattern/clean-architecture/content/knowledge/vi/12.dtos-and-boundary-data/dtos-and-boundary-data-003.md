# Lựa chọn kiểu nguyên thủy, record và cấu trúc dữ liệu đơn giản cho hợp đồng

## 1. Vấn đề thiết kế: dữ liệu đi qua biên cần đơn giản nhưng không được mơ hồ

Một ứng dụng bán vé cần nhận yêu cầu báo giá, lấy thông tin sự kiện, tính tổng tiền và trả kết quả cho website. Khi thiết kế hợp đồng của use case, ta có thể chọn một trong các cách sau:

```java
// Cách A: nhiều tham số nguyên thủy.
long quote(String eventId, int ticketCount);

// Cách B: record diễn tả một yêu cầu có tên.
TicketQuoteResult quote(QuoteTicketsCommand command);

// Cách C: một cấu trúc mở, khó kiểm soát ngữ nghĩa.
Map<String, Object> quote(Map<String, Object> data);
```

Cả ba đều có thể mang dữ liệu từ chỗ này sang chỗ khác. Nhưng chúng khác nhau về khả năng **diễn đạt ý nghĩa**, **kiểm tra kiểu khi biên dịch**, **ổn định khi hợp đồng thay đổi** và **giới hạn phụ thuộc giữa các tầng**.

Trong **Clean Architecture**, dữ liệu đi qua boundary không được kéo chi tiết HTTP, database, ORM hay framework vào chính sách nghiệp vụ. Điều đó **không có nghĩa mọi dữ liệu phải có một interface hoặc một class phức tạp**. Đôi khi `int` là đủ. Khi dữ liệu có nhiều trường liên quan, `record` hoặc một cấu trúc đơn giản, có kiểu, bất biến sẽ giúp hợp đồng dễ hiểu hơn. Khi giá trị mang quy tắc nghiệp vụ riêng, một **Value Object** có thể thích hợp hơn DTO thuần.

Bài thuộc chương **DTO và dữ liệu biên**, module `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE`. Theo mục tiêu module, người học áp dụng Dependency Rule để tách chính sách khỏi giao diện, cơ sở dữ liệu và framework, thiết kế entity, use case, boundary, adapter, composition root và kiểm thử phụ thuộc, nhờ vậy dễ tái cấu trúc khi hệ thống thay đổi.

**Kết quả học tập:** Sau bài này, bạn có thể chọn khi nào dùng kiểu nguyên thủy, Java `record` hoặc cấu trúc dữ liệu khác; xác định bên sở hữu DTO; biết khi nào nên chuyển primitive thành Value Object; thiết kế request/response model không rò rỉ hạ tầng; kiểm soát validation, dữ liệu thiếu, tính bất biến và thay đổi phiên bản hợp đồng.

## 2. DTO và “dữ liệu biên” là gì?

**DTO** (*Data Transfer Object*) là đối tượng hoặc cấu trúc dùng để **mang dữ liệu qua một ranh giới**, thường không chứa quy trình nghiệp vụ hoặc thao tác I/O. DTO không mặc định là entity, value object, ORM entity hay API schema công khai; nó có thể là một `record` đơn giản trong application hoặc một kiểu JSON request riêng ở web adapter.

**Dữ liệu biên** (*boundary data*) là giá trị được truyền tại nơi hai thành phần có **trách nhiệm, vòng đời hoặc lý do thay đổi khác nhau** tương tác, chẳng hạn:

1. **HTTP adapter → input port:** dữ liệu từ URL/JSON được chuyển thành một command/request model của use case.
2. **Use case → domain:** những giá trị có ngữ nghĩa nghiệp vụ được dùng để ra quyết định và bảo vệ bất biến.
3. **Use case ↔ output/gateway port:** dữ liệu được yêu cầu từ persistence hoặc nhà cung cấp thông qua một hợp đồng do phía chính sách định nghĩa.
4. **Use case → presenter/output adapter:** kết quả của một hành động được chuyển thành JSON, HTML, CLI output hoặc gRPC message.
5. **Persistence adapter → domain:** SQL row, ORM projection hoặc database document được ánh xạ thành mô hình dữ liệu nội bộ.

### 2.1. “Đơn giản” là đơn giản về phụ thuộc, không phải thiếu ngữ nghĩa

Ví dụ một response model của ứng dụng:

```java
// Kiểu ứng dụng sở hữu; không cần thư viện HTTP hoặc ORM.
public record TicketQuoteResult(
        String eventId,
        int ticketCount,
        long totalVnd) {}
```

Đây là **cấu trúc dữ liệu đơn giản** vì mỗi trường có mục đích rõ ràng, kiểu cụ thể và không chứa connection, request object, persistence session hay callback của framework. Nó không cần getter tùy biến, kế thừa phức tạp hoặc truy cập database để tồn tại.

Ngược lại, `Map<String, Object>` có vẻ “đơn giản” vì chỉ cần một kiểu chung nhưng khiến việc tìm tên trường, ép kiểu và phát hiện dữ liệu thiếu chuyển sang lúc chạy. **Ít dòng khai báo không đồng nghĩa hợp đồng đơn giản để bảo trì.**

### 2.2. Hợp đồng phải có bên sở hữu

| Dữ liệu | Bên sở hữu hợp đồng | Nên chứa | Không nên mang sang tầng trong |
| --- | --- | --- | --- |
| HTTP request/response DTO | Web adapter/API contract | Tên trường JSON, định dạng chuỗi, cấu trúc công khai | `HttpServletRequest`, `ResponseEntity` trong use case |
| Input command/query | Application/use case | Tham số của một hành động ứng dụng | Annotation của framework, JSON parser |
| Use-case result/response | Application/use case | Kết quả có ý nghĩa ứng dụng | SQL row, ORM entity, HTTP status |
| Domain entity/Value Object | Domain | Bất biến, hành vi và khái niệm nghiệp vụ | Serialization, database driver, UI state |
| Persistence row/projection | Persistence adapter | Cột, khóa, mã quy ước của storage | Không trả nguyên cho input/output port |
| SDK/provider DTO | External-service adapter | Trường và enum của bên thứ ba | Không ép use case import SDK type |

**Quyền sở hữu** không có nghĩa mỗi tầng bắt buộc tạo một bản sao có trường y hệt. Hãy tạo kiểu riêng khi cần bảo vệ một ranh giới thay đổi, bảo mật dữ liệu hoặc diễn đạt ngữ nghĩa khác nhau. Nếu hai thành phần cùng một mô-đun chính sách và chia sẻ chính xác một khái niệm, có thể dùng chung Value Object hoặc record phù hợp mà không cần copy máy móc.

## 3. Cách chọn: primitive, record hay cấu trúc dữ liệu khác?

### 3.1. Bảng quyết định nhanh

| Tình huống | Lựa chọn thường hợp lý | Vì sao |
| --- | --- | --- |
| Một giá trị có ý nghĩa đơn nhất, đã rõ ngữ cảnh | `int`, `boolean`, `String`, `Instant` | Không cần object riêng nếu không tạo nhập nhằng |
| Nhiều giá trị cùng tạo thành **một yêu cầu hoặc kết quả** | Java `record` / immutable DTO | Có tên, rõ trường và type-safe |
| Một giá trị có **bất biến hoặc phép toán miền** | Value Object (có thể là record) | Bảo vệ ngữ nghĩa thay vì dùng primitive tùy ý |
| Dữ liệu cần bất biến nhưng chứa collection | Record/class với defensive copy | Tránh caller sửa dữ liệu sau khi tạo |
| Cấu trúc rất lớn, có quy tắc khởi tạo hoặc API đặc biệt | Class bất biến và factory/builder | Linh hoạt cho construction và invariants phức tạp |
| Dữ liệu động thật sự, tên thuộc tính chưa biết trước | `Map<String, String>` / cấu trúc có schema | Hợp với metadata extensible có giới hạn và validation |
| Truy vấn có danh sách item và cursor | `List<Item>` + page/cursor record | Diễn đạt rõ ngữ nghĩa phân trang |
| Hợp đồng phụ thuộc `Pageable`/`ResultSet`/`ResponseEntity` | **Thiết kế lại** thành kiểu do phía chính sách sở hữu | Cô lập framework/database |

Không có một lựa chọn tuyệt đối tốt nhất. Nên hỏi theo thứ tự:

1. Dữ liệu này thuộc **ngôn ngữ nghiệp vụ** hay **giao thức kỹ thuật**?
2. Có thể bị **nhầm đơn vị, nhầm loại định danh hoặc nhầm ý nghĩa** không?
3. Nhiều trường có cùng vòng đời và luôn được dùng như **một thông điệp** không?
4. Có cần **bất biến, validation hay phép toán** mà primitive không tự bảo vệ được không?
5. Nếu HTTP hoặc database đổi tên trường, phía chính sách có buộc đổi theo không?
6. Có cần thêm interface/lớp mới thật không, hay chỉ tạo thêm mapping không có ý nghĩa?

### 3.2. Sơ đồ quyết định

```mermaid
flowchart TD
    A["Giá trị cần đi qua biên"] --> B{"Có bất biến hay ngữ nghĩa miền riêng?"}
    B -->|Có| C["Value Object hoặc domain type phù hợp"]
    B -->|Không| D{"Một giá trị đơn giản, rõ ý nghĩa?"}
    D -->|Có| E["Primitive / standard value type"]
    D -->|Không| F{"Tập trường có schema xác định?"}
    F -->|Có| G["Record / immutable DTO"]
    F -->|Không| H["Cấu trúc mở có schema và validation"]
    C --> I["Mapping tại adapter, test ngữ nghĩa"]
    E --> I
    G --> I
    H --> I
```

Quy trình này là **gợi ý**, không phải thuật toán tạo file. Một `record Money` là Value Object, còn một `record QuoteTicketsCommand` là application DTO. `record` mô tả **hình thức biểu diễn**, trong khi DTO/Value Object mô tả **trách nhiệm và ngữ nghĩa**.

## 4. Khi kiểu nguyên thủy là lựa chọn phù hợp

Primitive như `int`, `long`, `boolean` và các giá trị chuẩn như `String`, `Instant` là lựa chọn tốt khi **ngữ nghĩa đã rõ và có ít nguy cơ nhầm lẫn**.

```java
// Các tham số có ý nghĩa rõ trong một ngữ cảnh nhỏ.
boolean hasEnoughSeats(int requested, int available) {
    return requested > 0 && requested <= available;
}
```

Trong một domain method có tên rõ, không nhất thiết tạo `RequestedSeats` và `AvailableSeats` cho mọi đối số. Trái lại, khi nhiều `String` cùng xuất hiện:

```java
// Dễ vô tình đảo thứ tự, Java vẫn biên dịch.
void transfer(String fromAccountId, String toAccountId, long amount);

transfer(toAccountId, fromAccountId, amount); // Hậu quả có thể nghiêm trọng.
```

Nên cân nhắc Value Object `AccountId` và một command record có trường mang tên. Nếu cả nguồn và đích cùng loại `AccountId`, record giúp **làm rõ vị trí** nhưng không tự bảo đảm không đảo hai giá trị; có thể cần các kiểu vai trò khác nhau, factory theo tên hoặc test chính sách.

### 4.1. Đặc biệt thận trọng với tiền và thời gian

- `long amount` thiếu đơn vị: là VNĐ, cent hay đơn vị chính?
- `double price` có thể gây lỗi biểu diễn thập phân nếu cần tính tiền chính xác.
- `long timestamp` thiếu đơn vị và quy ước epoch.
- `String date` không cho biết là ngày nghiệp vụ, giờ địa phương hay một thời điểm UTC.

Nếu ứng dụng chỉ hỗ trợ **VNĐ nguyên**, `long amountVnd` có thể là hợp đồng đủ rõ. Nếu xử lý nhiều tiền tệ, hãy dùng `Money(amountMinor, currency)` hoặc một Value Object tương đương. Nếu cần thời điểm tuyệt đối, `Instant` thường tốt hơn một `String` tùy ý; nếu cần ngày sinh hoặc ngày kế toán, `LocalDate` có ngữ nghĩa khác `Instant`.

### 4.2. Quy tắc “primitive obsession”

**Primitive obsession** là việc dùng kiểu nền tảng cho một khái niệm cần **quy tắc hợp lệ hoặc hành vi riêng**, khiến các kiểm tra bị lặp ở nhiều nơi. Dấu hiệu gồm:

- Năm use case tự kiểm tra `amount >= 0` hoặc tự đổi đơn vị tiền.
- Những biến `orderId`, `customerId` và `paymentId` đều là `String`, thường bị truyền nhầm.
- Mọi adapter tự parse ngày giờ theo format riêng.
- Mã trạng thái nghiệp vụ được truyền bằng các chuỗi tùy ý như `"PENDING"`, `"PAID"` và `"OK"`.

**Đừng chữa primitive obsession bằng một lớp wrapper cho mọi biến.** Chỉ tạo Value Object khi có giá trị thực: ngăn nhầm kiểu, tập trung invariant hoặc đưa hành vi về đúng domain.

## 5. Java record: thích hợp cho thông điệp có schema rõ

Java `record` (ổn định từ Java 16; ví dụ dùng Java 17+) là cách khai báo ngắn một lớp dữ liệu có **các thành phần xác định**.

```java
// example/application/QuoteTicketsCommand.java
package example.application;

public record QuoteTicketsCommand(String eventId, int quantity) {
    public QuoteTicketsCommand {
        if (eventId == null || eventId.isBlank()) {
            throw new IllegalArgumentException("Thiếu mã sự kiện");
        }
        if (quantity <= 0) {
            throw new IllegalArgumentException("Số vé phải dương");
        }
        eventId = eventId.strip();
    }
}
```

Record tự sinh các accessor `eventId()`, `quantity()`, `equals`, `hashCode` và `toString`, cùng constructor theo các thành phần. Compact constructor giúp kiểm tra và chuẩn hóa dữ liệu **trước khi trạng thái record được gán**.

### 5.1. Record cung cấp gì và không cung cấp gì?

| Đặc tính | Record giúp | Cần chú ý |
| --- | --- | --- |
| Tính bất biến | Các field thành phần `private final`, không có setter mặc định | **Bất biến nông**; một `List`/array vẫn có thể bị sửa qua tham chiếu |
| So sánh giá trị | `equals`/`hashCode` dựa trên các thành phần | Thích hợp cho DTO/VO; không tự thay thế semantics của entity |
| Ngắn gọn | Ít boilerplate, accessor có tên | Không thích hợp cho mọi hierarchy hoặc đối tượng có trạng thái biến đổi |
| Validation | Compact constructor cho điều kiện đơn giản | Không tự phân biệt validation HTTP/application/domain |
| Giao tiếp qua biên | Rõ tên và kiểu field | Đổi tên/thêm field có thể ảnh hưởng API/constructor/các adapter |
| Logging | `toString` tự sinh | Có thể làm lộ PII/token nếu log nguyên object |

### 5.2. Record không đồng nghĩa “an toàn để chia sẻ mọi nơi”

```java
// Chống ví dụ: record giữ một tham chiếu List có thể sửa từ ngoài.
public record CartDraft(java.util.List<String> skuList) {}

var list = new java.util.ArrayList<String>();
list.add("SKU-1");
var draft = new CartDraft(list);
list.clear(); // draft.skuList() cũng bị thay đổi.
```

Cách sửa là tạo **bản sao phòng vệ** và từ chối dữ liệu không hợp lệ:

```java
// example/application/CartDraft.java
package example.application;

import java.util.List;
import java.util.Objects;

public record CartDraft(List<String> skuList) {
    public CartDraft {
        Objects.requireNonNull(skuList, "skuList");
        if (skuList.stream().anyMatch(
                sku -> sku == null || sku.isBlank())) {
            throw new IllegalArgumentException("SKU không hợp lệ");
        }
        skuList = List.copyOf(skuList);
    }
}
```

`List.copyOf` tạo collection không sửa được và loại bỏ `null`. Nó **không tự sao chép sâu** những object có thể sửa bên trong. Nếu là `List<MutableAddress>`, cần dùng phần tử bất biến hoặc sao chép từng phần tử.

### 5.3. Không dùng record cho một entity chỉ vì muốn giảm code

Một entity có danh tính, vòng đời và hành vi chuyển trạng thái thường cần encapsulation khác với record dữ liệu. `Order` có thể cần `confirm()` và từ chối thay đổi khi đã xác nhận. Dùng record cho entity có hành vi là lựa chọn có thể nhưng phải cân nhắc semantics và state transitions; record **không tự bảo vệ quy trình nghiệp vụ**.

Một **domain Value Object** như `Money` có thể là record vì bằng nhau theo giá trị và bất biến phù hợp. Một **application DTO** như `QuoteTicketsCommand` cũng có thể là record, nhưng không nên chứa truy vấn SQL hay phép tính nghiệp vụ cốt lõi chỉ vì constructor hỗ trợ validation.

## 6. Khi cấu trúc dữ liệu đơn giản không phải record

### 6.1. Immutable class

Một class bất biến vẫn phù hợp nếu cần factory có tên, construction nhiều lựa chọn, validation phức tạp hoặc muốn che một số field:

```java
// Ví dụ giá trị có API riêng, không bắt buộc dùng record.
public final class PageCursor {
    private final String encoded;

    private PageCursor(String encoded) {
        if (encoded == null || encoded.isBlank()) {
            throw new IllegalArgumentException("Cursor không hợp lệ");
        }
        this.encoded = encoded;
    }

    public static PageCursor fromEncoded(String raw) {
        return new PageCursor(raw);
    }

    public String encoded() {
        return encoded;
    }
}
```

Class này là ví dụ về constructor private và factory. Nó **chưa kiểm tra cú pháp thật của cursor**, vì định dạng cursor tùy hệ thống; không nên suy diễn rằng chỉ kiểm tra không rỗng đã đủ bảo vệ một cursor dùng để phân trang an toàn. Đừng dùng object này để tự giải mã/đọc database nếu không thuộc trách nhiệm của nó.

### 6.2. Collection chuẩn và record bọc kết quả

`List<T>` là cấu trúc đơn giản hợp lý cho một danh sách có thứ tự. Nhưng một kết quả phân trang cần thêm thông tin:

```java
// example/application/PageSlice.java
package example.application;

import java.util.List;
import java.util.Objects;

public record PageSlice<T>(List<T> items, String nextCursor) {
    public PageSlice {
        Objects.requireNonNull(items, "items");
        items = List.copyOf(items);
        if (nextCursor != null && nextCursor.isBlank()) {
            throw new IllegalArgumentException("Cursor không hợp lệ");
        }
    }
}
```

Hợp đồng này nói rõ `nextCursor == null` có nghĩa **không có trang tiếp theo**. Không nên trộn `null`, chuỗi rỗng và một cursor đặc biệt mà không tài liệu hóa. Với API công khai, quy ước null/vắng mặt và cách serialization phải thống nhất.

Một số framework có `Pageable`, `Page` hoặc `Slice` riêng, nhưng use case không nhất thiết phải import chúng. Adapter chuyển chúng sang kiểu `PageSlice` do phía ứng dụng sở hữu. Hợp đồng còn cần nói rõ **thứ tự ổn định**, kích thước trang tối đa và cách cursor xử lý khi dữ liệu thay đổi.

### 6.3. Map cho metadata động, không thay DTO có schema

`Map<String, String> metadata` hợp lý khi hệ thống nhận **thuộc tính mở rộng có tên chưa biết trước**. Tuy nhiên phải giới hạn khóa được phép, độ dài, kích thước, kiểu giá trị và chính sách bảo mật.

```java
// Chỉ nên dùng khi dữ liệu thực sự là metadata mở rộng.
public record ImportAttachment(
        String filename, java.util.Map<String, String> labels) {
    public ImportAttachment {
        if (filename == null || filename.isBlank()) {
            throw new IllegalArgumentException("Thiếu tên tệp");
        }
        labels = java.util.Map.copyOf(
                java.util.Objects.requireNonNull(labels, "labels"));
    }
}
```

Đối với nghiệp vụ có những trường `orderId`, `quantity` và `currency` đã biết, truyền `Map<String, Object>` thay DTO chỉ đẩy lỗi tên trường và ép kiểu từ compiler sang runtime. Chỉ dùng cấu trúc động khi **hợp đồng thật sự động và đã có schema/validation**.

## 7. Quyền sở hữu DTO theo Dependency Rule

### 7.1. Không để kiểu hạ tầng xuất hiện trong hợp đồng phía trong

Một lỗi quen thuộc là đặt interface trong application nhưng dùng kiểu của JPA hoặc Spring:

```java
// Sai: interface tuy ở application nhưng chữ ký rò rỉ chi tiết.
public interface EventReader {
    org.springframework.data.domain.Page<EventJpaEntity> search(
            org.springframework.data.domain.Pageable pageable);
}
```

Use case bị khóa vào `Pageable`, `Page` và `EventJpaEntity`. Cần xem **toàn bộ chữ ký**, không chỉ package chứa interface.

### 7.2. Dữ liệu đi qua biên theo chiều nào?

```mermaid
flowchart TB
    subgraph Outer["Adapter / Framework / Driver"]
       HTTP["HTTP Controller: transport DTO"]
       DB["JDBC Reader: SQL rows"]
       ROOT["Composition Root"]
    end
    subgraph App["Application / Use Case"]
       COMMAND["QuoteTicketsCommand (record)"]
       USECASE["QuoteTickets"]
       PORT["EventPricingReader (port)"]
       RESULT["QuoteTicketsResult (record)"]
    end
    subgraph Domain["Domain"]
       PRICING["EventPricing / chính sách báo giá"]
    end
    HTTP --> COMMAND
    COMMAND --> USECASE
    USECASE --> PORT
    DB -.->|"implements"| PORT
    DB -->|"mapping"| PRICING
    USECASE --> PRICING
    USECASE --> RESULT
    HTTP -->|"mapping output"| RESULT
    ROOT --> USECASE
    ROOT --> DB
```

**Hướng import mã nguồn:** web/JDBC adapters có thể import application/domain; application có thể import domain; domain không import application, controller, ORM hoặc SQL driver. Dữ liệu đi về cả hai hướng khi chạy nhưng **chiều phụ thuộc cấu trúc vẫn hướng vào chính sách**.

Một HTTP adapter thường tạo command từ URL/JSON và tạo HTTP response từ result. Không cần tự tạo interface `IQuoteTicketsCommand` cho record chỉ mang dữ liệu.

## 8. Ví dụ xuyên suốt: hợp đồng báo giá vé sự kiện

Giả định nghiệp vụ:

- Một sự kiện có mã, đơn giá **VNĐ nguyên**, số ghế còn và giới hạn vé cho một lần báo giá.
- Số vé đặt phải **dương**, không vượt giới hạn mỗi đơn và không vượt số chỗ còn.
- Tổng tiền là **đơn giá nhân số vé**, tính chính xác và phát hiện tràn số.
- Use case tìm thông tin giá qua output port rồi trả kết quả; HTTP adapter quyết định đường dẫn và tên field JSON.
- Đây chỉ là **báo giá**, chưa giữ chỗ; trạng thái ghế có thể đổi sau khi trả kết quả. Hệ thống đặt vé thật phải xác nhận lại khi đặt mua và kiểm soát đồng thời.

Ví dụ dùng Java 17, mỗi code block tương ứng một tệp logic; domain/application không phụ thuộc Spring hoặc JDBC.

### 8.1. Domain: giá và giới hạn là quy tắc nghiệp vụ

```java
// example/domain/EventPricing.java
package example.domain;

public record EventPricing(
        String eventId,
        long unitPriceVnd,
        int seatsAvailable,
        int maxTicketsPerOrder) {

    public EventPricing {
        if (eventId == null || eventId.isBlank()) {
            throw new IllegalArgumentException("Mã sự kiện không hợp lệ");
        }
        if (unitPriceVnd < 0 || seatsAvailable < 0
                || maxTicketsPerOrder <= 0) {
            throw new IllegalArgumentException("Dữ liệu sự kiện không hợp lệ");
        }
    }

    public long quoteTotalVnd(int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("Số vé phải dương");
        }
        if (quantity > maxTicketsPerOrder) {
            throw new QuoteNotPossible("Vượt giới hạn mỗi đơn");
        }
        if (quantity > seatsAvailable) {
            throw new QuoteNotPossible("Không còn đủ ghế");
        }
        return Math.multiplyExact(unitPriceVnd, quantity);
    }

    public static final class QuoteNotPossible extends RuntimeException {
        public QuoteNotPossible(String message) {
            super(message);
        }
    }
}
```

`EventPricing` là **snapshot bất biến về giá và khả dụng** phục vụ tính toán. Trong hệ thống thật, sự kiện có thể là một entity có danh tính và trạng thái phong phú hơn; ở đây snapshot có các quy tắc miền đủ để minh họa việc chọn kiểu dữ liệu qua boundary.

Domain không quan tâm SQL schema, HTTP JSON hay `ResponseEntity`. Trạng thái ghế từ database được truyền thành dữ liệu miền sau khi adapter mapping.

### 8.2. Application: record command, result và port đọc dữ liệu

```java
// example/application/QuoteTicketsCommand.java
package example.application;

public record QuoteTicketsCommand(String eventId, int quantity) {
    public QuoteTicketsCommand {
        if (eventId == null || eventId.isBlank()) {
            throw new IllegalArgumentException("Thiếu mã sự kiện");
        }
        if (quantity <= 0) {
            throw new IllegalArgumentException("Số vé phải dương");
        }
        eventId = eventId.strip();
    }
}
```

```java
// example/application/QuoteTicketsResult.java
package example.application;

public record QuoteTicketsResult(
        String eventId, int quantity, long totalVnd) {}
```

```java
// example/application/EventPricingReader.java
package example.application;

import example.domain.EventPricing;
import java.util.Optional;

@FunctionalInterface
public interface EventPricingReader {
    Optional<EventPricing> findById(String eventId);
}
```

`QuoteTicketsCommand` là một tập tham số đi cùng nhau nên record có tên rõ hơn hai primitive trôi nổi. `QuoteTicketsResult` chứa **đúng dữ liệu mà use case quyết định công bố**, không chứa kết nối database, đối tượng serializer hoặc tên cột SQL. `EventPricingReader` dùng kiểu domain và `Optional` của Java core; nếu không tìm thấy sự kiện thì `Optional.empty()`, **không** dùng empty để che lỗi mất kết nối.

Trùng lặp kiểm tra `quantity > 0` ở command và domain **có chủ đích khác nhau**: command từ chối input không phù hợp use case sớm; domain vẫn bảo vệ phép tính nếu được gọi từ một luồng khác. Các kiểm tra không nhất thiết giống nhau hoàn toàn trong mọi ứng dụng.

### 8.3. Use case: điều phối nhưng không biết công nghệ

```java
// example/application/QuoteTickets.java
package example.application;

import example.domain.EventPricing;
import java.util.Objects;

public final class QuoteTickets {
    private final EventPricingReader events;

    public QuoteTickets(EventPricingReader events) {
        this.events = Objects.requireNonNull(events, "events");
    }

    public QuoteTicketsResult execute(QuoteTicketsCommand command) {
        Objects.requireNonNull(command, "command");
        EventPricing pricing = events.findById(command.eventId())
                .orElseThrow(() -> new EventNotFound(command.eventId()));
        long total = pricing.quoteTotalVnd(command.quantity());
        return new QuoteTicketsResult(
                pricing.eventId(), command.quantity(), total);
    }

    public static final class EventNotFound extends RuntimeException {
        public EventNotFound(String eventId) {
            super("Không tìm thấy sự kiện: " + eventId);
        }
    }
}
```

`EventNotFound` là tình huống có ý nghĩa với use case; HTTP adapter có thể ánh xạ thành 404, CLI có thể in thông báo khác. `QuoteNotPossible` của domain biểu diễn việc không thể báo giá với số lượng yêu cầu; cách thể hiện thành HTTP 409 hay một phản hồi khác thuộc API adapter.

Trong các hệ thống cần kiểm soát lỗi bằng kiểu thay vì exception, có thể dùng **result type** của application, chẳng hạn sealed interface với các record `Success`, `NotFound`, `Unavailable`. Đó là một lựa chọn hợp đồng, không bắt buộc cho mọi use case; quan trọng là không đưa `SQLException`, `HttpStatus` hay loại lỗi vendor vào logic use case.

### 8.4. Persistence adapter: SQL row không phải kiểu của use case

```java
// example/adapter/jdbc/JdbcEventPricingReader.java
package example.adapter.jdbc;

import example.application.EventPricingReader;
import example.domain.EventPricing;
import java.sql.SQLException;
import java.util.Optional;
import javax.sql.DataSource;

public final class JdbcEventPricingReader implements EventPricingReader {
    private final DataSource source;

    public JdbcEventPricingReader(DataSource source) {
        this.source = source;
    }

    @Override
    public Optional<EventPricing> findById(String eventId) {
        String sql = """
                SELECT id, unit_price_vnd, available_seats, max_per_order
                FROM events
                WHERE id = ?
                """;
        try (var connection = source.getConnection();
             var statement = connection.prepareStatement(sql)) {
            statement.setString(1, eventId);
            try (var rows = statement.executeQuery()) {
                if (!rows.next()) return Optional.empty();

                long price = rows.getLong("unit_price_vnd");
                if (rows.wasNull()) {
                    throw new IllegalStateException("Đơn giá bị NULL");
                }
                int available = rows.getInt("available_seats");
                if (rows.wasNull()) {
                    throw new IllegalStateException("Số ghế bị NULL");
                }
                int maxPerOrder = rows.getInt("max_per_order");
                if (rows.wasNull()) {
                    throw new IllegalStateException("Giới hạn vé bị NULL");
                }
                return Optional.of(new EventPricing(
                        rows.getString("id"), price,
                        available, maxPerOrder));
            }
        } catch (SQLException ex) {
            throw new IllegalStateException("Không đọc được giá vé", ex);
        }
    }
}
```

Adapter biết bảng, cột, JDBC và cách ánh xạ `NULL`. Use case chỉ nhận `EventPricing`. Nếu schema đổi tên cột hoặc thay JDBC bằng REST/gRPC, phần thực hiện mapping có thể thay đổi mà **không cần sửa chính sách tính tổng tiền**, miễn ngữ nghĩa của hợp đồng vẫn tương thích.

Mã mẫu dùng `IllegalStateException` để minh họa lỗi kỹ thuật. Nếu use case cần phân biệt timeout, lỗi dữ liệu và nguồn không khả dụng, hãy tạo loại lỗi hoặc result model thuộc application rồi để adapter mapping sang; không để use case phải bắt `SQLException`.

### 8.5. Web adapter: transport DTO có thể khác record của application

```java
// example/adapter/web/TicketQuoteController.java
package example.adapter.web;

import example.application.QuoteTickets;
import example.application.QuoteTicketsCommand;
import example.application.QuoteTicketsResult;
import example.domain.EventPricing;
import java.util.Objects;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/events")
public final class TicketQuoteController {
    private final QuoteTickets useCase;

    public TicketQuoteController(QuoteTickets useCase) {
        this.useCase = Objects.requireNonNull(useCase, "useCase");
    }

    public record TicketQuoteHttpRequest(int quantity) {}
    public record TicketQuoteHttpResponse(
            String eventId, int tickets, long totalMinor, String currency) {}
    public record ErrorHttpResponse(String code) {}

    @PostMapping("/{id}/ticket-quotes")
    public TicketQuoteHttpResponse quote(
            @PathVariable("id") String id,
            @RequestBody TicketQuoteHttpRequest body) {
        Objects.requireNonNull(body, "body");
        QuoteTicketsResult result = useCase.execute(
                new QuoteTicketsCommand(id, body.quantity()));
        return new TicketQuoteHttpResponse(
                result.eventId(), result.quantity(),
                result.totalVnd(), "VND");
    }

    @ExceptionHandler(QuoteTickets.EventNotFound.class)
    public ResponseEntity<ErrorHttpResponse> notFound() {
        return ResponseEntity.status(HttpStatus.NOT_FOUND)
                .body(new ErrorHttpResponse("EVENT_NOT_FOUND"));
    }

    @ExceptionHandler(EventPricing.QuoteNotPossible.class)
    public ResponseEntity<ErrorHttpResponse> unavailable() {
        return ResponseEntity.status(HttpStatus.CONFLICT)
                .body(new ErrorHttpResponse("QUOTE_NOT_POSSIBLE"));
    }

    @ExceptionHandler(IllegalArgumentException.class)
    public ResponseEntity<ErrorHttpResponse> invalidRequest() {
        return ResponseEntity.badRequest()
                .body(new ErrorHttpResponse("INVALID_REQUEST"));
    }
}
```

Controller có DTO riêng: `TicketQuoteHttpRequest` chứa trường từ JSON; `TicketQuoteHttpResponse` dùng tên trường `tickets`, `totalMinor` và `currency` theo API. Use case chỉ biết `QuoteTicketsCommand` và `QuoteTicketsResult`. Việc API chọn tên `totalMinor` **không ép** application đổi trường `totalVnd`.

**Phạm vi ví dụ:** HTTP adapter giả định backend chỉ hỗ trợ VND nguyên nên `totalMinor` tương ứng VNĐ nguyên. Nếu thêm USD với đơn vị nhỏ nhất theo cents, cần thiết kế lại domain Money và hợp đồng số tiền; không được đổi nội dung trường `currency` mà giữ phép tính đơn vị VND.

Ví dụ mapping lỗi cho API giả định; sản phẩm thật cần thống nhất error contract, xử lý payload sai kiểu, authentication/authorization, giới hạn request và tránh lộ thông tin nội bộ. `@RequestBody` có thể bị lỗi parse trước khi vào method, nên xử lý lỗi serialization cần có exception handler thích hợp ở tầng HTTP.

### 8.6. Composition root nối use case với adapter

```java
// example/bootstrap/TicketQuoteConfiguration.java
package example.bootstrap;

import example.adapter.jdbc.JdbcEventPricingReader;
import example.application.EventPricingReader;
import example.application.QuoteTickets;
import javax.sql.DataSource;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class TicketQuoteConfiguration {
    @Bean
    public EventPricingReader eventPricingReader(DataSource source) {
        return new JdbcEventPricingReader(source);
    }

    @Bean
    public QuoteTickets quoteTickets(EventPricingReader events) {
        return new QuoteTickets(events);
    }
}
```

Composition root được phép biết Spring, JDBC adapter và use case vì nó có nhiệm vụ **lắp ghép chi tiết vào abstraction**. `QuoteTickets` không tự tạo `JdbcEventPricingReader` và không cần DI container để biên dịch hoặc kiểm thử. DI thủ công cũng được, miễn giữ hướng phụ thuộc mã nguồn.

### 8.7. Theo dõi dữ liệu qua các biên

| Bước | Kiểu dữ liệu | Ý nghĩa | Bên sở hữu |
| --- | --- | --- | --- |
| HTTP nhận `{"quantity":2}` cùng path `EV-01` | `TicketQuoteHttpRequest` + `String id` | Giao thức, tên field JSON và URL | HTTP adapter |
| Gọi use case | `QuoteTicketsCommand("EV-01", 2)` | Mục đích báo giá hai vé | Application |
| Use case đọc giá | `EventPricingReader.findById("EV-01")` | Nhu cầu giá và ghế | Application port |
| Adapter đọc SQL | `unit_price_vnd=100000`, `available_seats=20`, `max_per_order=4` | Dạng lưu trữ | JDBC adapter |
| Mapping vào domain | `EventPricing("EV-01", 100000, 20, 4)` | Snapshot hợp lệ để tính toán | Domain |
| Use case trả kết quả | `QuoteTicketsResult("EV-01", 2, 200000)` | Tổng tiền theo ứng dụng | Application |
| Controller trả JSON | `{"eventId":"EV-01","tickets":2,"totalMinor":200000,"currency":"VND"}` | Hợp đồng công khai của API | HTTP adapter |

Hệ thống chỉ báo giá theo snapshot. Giữa lúc báo giá và lúc khách mua, số ghế có thể đã thay đổi; **record bất biến không phải khóa giao dịch**. Khi đặt vé, cần kiểm tra lại tồn kho và dùng transaction/locking/constraint hoặc cơ chế nhất quán phù hợp.

## 9. Validation ở ba cấp: syntax, use case và bất biến miền

Một hợp đồng dữ liệu tốt mô tả **bên nào có quyền áp đặt quy tắc**:

| Cấp | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Transport/input adapter | Payload có đọc được, đúng định dạng, kích thước và giới hạn giao thức? | JSON có `quantity` là số nguyên, path có chuỗi, payload không quá lớn |
| Application request model/use case | Lệnh có đủ dữ liệu và hợp lệ để thực hiện hành động? | `eventId` không rỗng, `quantity` dương, người dùng có quyền xem giá |
| Domain entity/VO/policy | Trạng thái và phép tính có đúng chính sách nghiệp vụ? | Không vượt số vé tối đa, không vượt ghế còn, tiền không âm |

Không cần sao chép mọi điều kiện y hệt nhau ở cả ba tầng. Tuy nhiên, **việc controller từ chối số vé âm không thay thế việc domain bảo vệ phép tính** khi một batch job hoặc use case khác gọi domain trực tiếp.

### 9.1. Null, trường vắng mặt và giá trị mặc định

Đây là một trong những nguồn thay đổi hợp đồng nguy hiểm:

- `quantity = 0` có nghĩa muốn mua không vé hay do parser dùng mặc định khi thiếu field?
- `couponCode = null` có nghĩa không dùng mã hay chưa được người dùng nhập?
- `discountVnd = 0` có nghĩa được tính bằng 0 hay chưa tính?
- `nextCursor = null` là hết dữ liệu hay query thất bại?

**Phải phân biệt trạng thái có ý nghĩa nghiệp vụ.** Khi có ba trạng thái “không gửi”, “gửi rỗng” và “gửi giá trị”, cần thiết kế kiểu/serialization hoặc các trạng thái tường minh tương ứng; không nên gộp chúng nếu hành vi khác nhau.

`Optional<T>` có ích cho **giá trị trả về có thể vắng** của một port, như `Optional<EventPricing>` khi không tìm thấy sự kiện. Việc đưa `Optional` làm field trong mọi HTTP DTO có thể gây rắc rối với thư viện serialize/deserialize và không tự giải quyết vấn đề “vắng” khác “null”; hãy chọn quy ước phù hợp framework tại **adapter**, còn use case hiểu một mô hình thống nhất.

### 9.2. Bất biến nông, collection và dữ liệu nhạy cảm

Một `record` chứa `List<MutableUserProfile>` có thể bị sửa bên ngoài dù field `final`. Hãy cân nhắc immutable element, defensive copy hoặc chỉ mang projection cần thiết.

Record tự sinh `toString` với các thành phần; nếu chứa địa chỉ, token truy cập hoặc số tài khoản, logging nguyên object có thể rò rỉ dữ liệu. **DTO không tự cung cấp bảo mật**, cần kiểm soát quyền truy cập, trường được công bố và logging/redaction.

## 10. Hợp đồng thay đổi theo thời gian: đừng thiết kế record như schema vĩnh viễn

Record rút ngắn code nhưng **không tự bảo đảm tương thích phiên bản**:

- Thêm một thành phần vào constructor của record có thể làm các lời gọi `new` cũ không biên dịch.
- Đổi tên component có thể đổi accessor trong Java và tên field khi serialization, tùy framework.
- Đổi `long amountVnd` thành `BigDecimal` hoặc `Money` tác động đến mapping và hợp đồng người gọi.
- Dùng chung một DTO cho web, database và event queue có thể khiến một thay đổi nhỏ lan ra nhiều hệ thống.

### 10.1. Phân biệt ba loại tương thích

| Phạm vi | Điều cần kiểm soát | Ví dụ |
| --- | --- | --- |
| **Java source compatibility** | Constructor, accessor và kiểu mà code khác đang dùng | Thêm trường vào record yêu cầu sửa caller |
| **Wire/API compatibility** | Tên JSON, enum, định dạng tiền/ngày, trường bắt buộc | API client cũ không hiểu trường mới hoặc nhận sai đơn vị |
| **Storage/data compatibility** | Schema database, dữ liệu cũ, migration | Cột `unit_price_vnd` được tách thành amount/currency |

Ở hợp đồng Java nội bộ cùng một repository, thay đổi record và sửa đồng thời các caller có thể hoàn toàn chấp nhận được. Ở API công khai hoặc message event được nhiều dịch vụ tiêu thụ độc lập, cần **versioning và quy tắc tiến hóa** có chủ đích, không mặc định thêm trường là luôn tương thích.

### 10.2. Khi nào có thể dùng chung DTO?

Có thể dùng chung kiểu nếu **cùng ngữ nghĩa, cùng chủ sở hữu và cùng lý do thay đổi**. Ví dụ hai use case nội bộ thực sự cần cùng `Money` domain VO thì không nên tạo `MoneyUseCaseA` và `MoneyUseCaseB` chỉ để né import domain.

Nên tách kiểu nếu:

- API công khai cần trường/tên khác với kết quả use case.
- ORM entity mang lazy proxy, annotation, quan hệ hoặc trường không được phép công bố.
- Event queue cần hợp đồng có version và phát hành độc lập.
- Hai bounded context hiểu cùng từ “đơn hàng” theo nghĩa khác.

### 10.3. Khi payload lớn

Record không giải quyết chi phí memory của một danh sách hàng triệu phần tử. Có thể thiết kế `PageSlice<T>`, cursor hoặc streaming **theo nhu cầu use case**, rồi adapter ánh xạ sang cơ chế paging của database.

Đừng truyền `ResultSet` hoặc một ORM stream còn mở vào domain chỉ để tránh mapping: như vậy use case phải biết vòng đời connection, transaction và lỗi driver. Nếu cần streaming thật, hợp đồng phải nêu rõ vòng đời, cancellation, backpressure và giới hạn tài nguyên.

## 11. Kiểm thử hợp đồng và khả năng thay adapter

### 11.1. Unit test request record và domain

```java
// example/application/QuoteTicketsCommandTest.java — JUnit 5
package example.application;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class QuoteTicketsCommandTest {
    @Test
    void normalizesEventIdAndRejectsInvalidQuantity() {
        var command = new QuoteTicketsCommand(" EV-01 ", 2);
        assertEquals("EV-01", command.eventId());
        assertThrows(IllegalArgumentException.class,
                () -> new QuoteTicketsCommand("EV-01", 0));
        assertThrows(IllegalArgumentException.class,
                () -> new QuoteTicketsCommand(" ", 2));
    }
}
```

```java
// example/domain/EventPricingTest.java — JUnit 5
package example.domain;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class EventPricingTest {
    @Test
    void calculatesValidQuote() {
        var pricing = new EventPricing("EV-01", 100_000L, 20, 4);
        assertEquals(200_000L, pricing.quoteTotalVnd(2));
    }

    @Test
    void rejectsTooManyTickets() {
        var pricing = new EventPricing("EV-01", 100_000L, 20, 4);
        assertThrows(EventPricing.QuoteNotPossible.class,
                () -> pricing.quoteTotalVnd(5));
    }

    @Test
    void rejectsOverflowInsteadOfReturningWrongMoney() {
        var pricing = new EventPricing("EV-01", Long.MAX_VALUE, 3, 3);
        assertThrows(ArithmeticException.class,
                () -> pricing.quoteTotalVnd(2));
    }
}
```

Test record ứng dụng xác nhận **hợp đồng input**. Test domain xác nhận **nghiệp vụ và phép tính**. Không cần web framework hoặc database cho các kiểm tra này.

### 11.2. Unit test use case với fake port

```java
// example/application/QuoteTicketsTest.java — JUnit 5
package example.application;

import example.domain.EventPricing;
import java.util.Optional;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class QuoteTicketsTest {
    @Test
    void returnsTypedResultWithoutJdbcOrHttp() {
        EventPricingReader fake = id -> Optional.of(
                new EventPricing("EV-01", 100_000L, 20, 4));
        var useCase = new QuoteTickets(fake);

        QuoteTicketsResult result =
                useCase.execute(new QuoteTicketsCommand("EV-01", 2));

        assertEquals("EV-01", result.eventId());
        assertEquals(2, result.quantity());
        assertEquals(200_000L, result.totalVnd());
    }

    @Test
    void usesApplicationErrorWhenEventIsMissing() {
        EventPricingReader fake = id -> Optional.empty();
        var useCase = new QuoteTickets(fake);

        assertThrows(QuoteTickets.EventNotFound.class,
                () -> useCase.execute(
                        new QuoteTicketsCommand("missing", 1)));
    }
}
```

Thử thay fake bằng adapter SQL, API đối tác hoặc in-memory adapter: các test use case không cần sửa nếu `EventPricingReader` tiếp tục đáp ứng cùng hợp đồng.

### 11.3. Integration/contract test cho adapter

Vẫn phải kiểm tra những việc không nằm trong unit test:

- JDBC mapping đúng `unit_price_vnd`, `available_seats` và `max_per_order`; NULL/giá trị bất hợp lệ không lặng lẽ trở thành số 0.
- HTTP request body sai kiểu được từ chối; response sử dụng đúng tên `tickets`, `totalMinor` và mã tiền `VND` theo API.
- Lỗi `EventNotFound` được ánh xạ 404; từ chối bởi chính sách không bị hiểu nhầm thành lỗi database.
- SQL/HTTP adapter không đưa `ResultSet`, `Pageable`, `ResponseEntity` hay loại của nhà cung cấp vào chữ ký application.
- Composition root nối đúng `EventPricingReader`; thay adapter không làm thay đổi thuật toán domain.
- API/consumer phát hành độc lập có contract test về schema, trường tùy chọn và phiên bản.

### 11.4. Kiểm tra import bằng ranh giới package

Một luật kiến trúc có thể diễn đạt:

```text
domain:
    không phụ thuộc application, web, jdbc, ORM, HTTP SDK

application:
    được phụ thuộc domain
    không phụ thuộc adapter, Spring MVC, JPA/JDBC types

adapter:
    được phụ thuộc application/domain và thư viện kỹ thuật cần dùng

bootstrap/composition root:
    được biết các adapter, use case, framework để lắp ghép
```

Cần review cả **các kiểu xuất hiện trong public signatures**. Một port ở application không import class trong `adapter` nhưng lại trả `org.springframework.data.domain.Page` vẫn mang coupling với framework.

## 12. Những lựa chọn sai phổ biến

### 12.1. “Cứ là dữ liệu thì dùng Map cho linh hoạt”

`Map<String,Object>` làm mất an toàn kiểu, chuyển lỗi sai chính tả field sang runtime và khiến refactor thiếu hỗ trợ của IDE. Dùng record cho schema ổn định; giữ Map cho metadata thực sự mở, với giới hạn và validation rõ ràng.

### 12.2. “Cứ có hai trường là tạo lớp domain”

Một `QuoteTicketsCommand` có hai thành phần nhưng chỉ mô tả input của use case; không nên ép nó thành entity domain. Trách nhiệm/ý nghĩa quyết định vị trí, không phải số trường hoặc việc dùng `record`.

### 12.3. “Record tự động làm mọi thứ bất biến”

Record chỉ bất biến nông. Một `List` hoặc đối tượng thành viên có thể thay đổi từ ngoài. Dùng `List.copyOf` và immutable elements hoặc defensive copy phù hợp; kiểm thử rằng người gọi không thể sửa dữ liệu trong DTO bằng tham chiếu đã giữ.

### 12.4. “Cùng tên trường thì chia sẻ một DTO toàn hệ thống”

Hợp đồng HTTP, application và ORM có những lý do thay đổi khác nhau. Một DTO dùng chung có thể đưa annotation serializer và cột database vào use case, hoặc khiến một trường nội bộ bị công bố cho khách. Chấp nhận một lượng mapping có ý nghĩa ở biên.

### 12.5. “Nhân tiền bằng double vì JSON trả số”

Một API có thể mã hóa giá bằng số nguyên đơn vị nhỏ nhất hoặc chuỗi decimal. Quyết định miền về tiền phải rõ đơn vị/độ chính xác. Adapter kiểm tra format và mapping; domain tính theo mô hình tiền phù hợp. Không mặc định tất cả loại tiền đều có hai chữ số thập phân.

### 12.6. “Output DTO bằng toàn bộ domain entity”

Entity có thể mang thông tin không được phép xem hoặc cấu trúc thay đổi theo domain refactor. Use-case result và output adapter nên công bố **đúng dữ liệu cần**, tránh lộ thông tin nội bộ và tránh API coupling vào ORM/lazy loading.

### 12.7. “Nhiều DTO mới là Clean Architecture”

Nếu ba record trùng toàn bộ trường, cùng bên sở hữu và cùng vòng đời thay đổi, việc mapping ba lần có thể chỉ tăng chi phí. Tách kiểu **khi ranh giới có ý nghĩa**; dùng chung domain Value Object nếu hợp đồng thực sự chia sẻ cùng semantics.

## 13. Quy trình thực hành khi thiết kế một hợp đồng mới

1. **Viết tình huống sử dụng bằng ngôn ngữ nghiệp vụ.** Ví dụ “báo giá vé theo mã sự kiện và số lượng”.
2. **Xác định ranh giới và bên sở hữu.** HTTP DTO thuộc web adapter; command/result thuộc application; entity/value object thuộc domain; row/SDK DTO thuộc adapter.
3. **Chọn hình thức nhỏ nhất đủ rõ.** Một primitive cho một giá trị đơn; record cho nhóm trường có schema; VO khi có invariants/behavior; Map khi metadata thật sự động.
4. **Định nghĩa đơn vị và giá trị thiếu.** Tiền VNĐ hay cent, số lượng 0 có hợp lệ không, `null` hoặc field vắng nghĩa là gì, thời gian có zone không.
5. **Chỉ đưa trường cần thiết qua biên.** Loại thông tin nhạy cảm, proxy, connection, state và framework types không có vai trò.
6. **Mapping tại adapter theo chiều phụ thuộc đúng.** Controller xây command; persistence adapter dựng domain snapshot; presenter chuyển result sang JSON.
7. **Xác định lỗi và vòng đời dữ liệu.** Phân biệt không tìm thấy với nguồn lỗi, kết quả snapshot với trạng thái đang thay đổi, cách xử lý retry hoặc phân trang.
8. **Viết test cho hợp đồng và mapping.** Test record/VO, use case fake port, integration/contract test cho adapter.
9. **Xem xét thay đổi tương lai.** Nếu schema API hoặc database đổi, các lớp domain/use case có thực sự cần đổi không? Nếu chỉ mapping đổi, biên đã phát huy tác dụng.

## 14. Bài tập tự đánh giá

### Bài tập A — Primitive hay Value Object?

Một use case nhận `String fromAccountId`, `String toAccountId`, `long amount`, `String currency`.

**Yêu cầu:** Chọn kiểu cho từng thành phần và giải thích cách ngăn nhầm tài khoản nguồn/đích, sai đơn vị tiền và số âm. Khi nào có thể giữ primitive?

*Gợi ý:* Có thể tạo `AccountId`, `Money` và một command record cho ý định chuyển tiền. Domain kiểm tra điều kiện giao dịch và số dư; use case kiểm tra quyền, điều phối truy cập dữ liệu. Primitive chỉ đủ khi ngữ nghĩa rất rõ và ít rủi ro nhầm.

### Bài tập B — Record có List mutable

Cho:

```java
record CartRequest(java.util.List<String> items) {}
```

**Yêu cầu:** Viết compact constructor tạo defensive copy, từ chối danh sách `null` và SKU rỗng. Thử sửa `List` đầu vào sau khi tạo để kiểm chứng DTO không đổi.

*Gợi ý:* Dùng `Objects.requireNonNull`, `List.copyOf` và kiểm tra từng item. Với phần tử là object mutable, cần giải quyết tính bất biến sâu.

### Bài tập C — Quyền sở hữu hợp đồng

Một repository port trong application có phương thức:

```java
Page<TicketJpaEntity> findAll(Pageable pageable);
```

**Yêu cầu:** Thiết kế lại kiểu query/result đơn giản của application và chỉ ra adapter nào chịu trách nhiệm chuyển đổi sang API JPA.

*Gợi ý:* `TicketSearchQuery(limit, cursor)`, `PageSlice<TicketSummary>`; persistence adapter chuyển `Pageable`/ORM projection sang kiểu application. Nêu rõ ngữ nghĩa thứ tự và cursor.

### Bài tập D — Versioning và thay đổi tên trường

Web API v1 trả `{"totalMinor":200000,"currency":"VND"}`; ứng dụng muốn chuyển sang `{"amount":{"value":"200000","unit":"VND"}}`.

**Yêu cầu:** Nêu phần nào cần đổi trong HTTP adapter, phần nào của use case/domain không nhất thiết phải đổi, và lựa chọn versioning/contract test để không phá client cũ.

*Gợi ý:* Tách hợp đồng wire/API khỏi `QuoteTicketsResult`; nếu ngữ nghĩa tổng tiền vẫn là VNĐ nguyên, use case không cần đổi. API v1/v2 có thể cùng được hỗ trợ tùy cam kết tương thích.

### Bài tập E — Số vé báo giá và số vé giữ chỗ

Hệ thống trả báo giá khi còn 2 ghế, nhưng hai khách cùng đặt 2 ghế trong thời gian gần nhau.

**Yêu cầu:** Giải thích vì sao `record EventPricing` bất biến và port có kiểu đúng vẫn chưa bảo đảm không bán quá số ghế. Cần ranh giới giao dịch và kiểm thử nào khi chuyển từ báo giá sang đặt mua?

*Gợi ý:* Cần recheck/lock/constraint ở persistence và use case đặt vé, kiểm soát version hoặc transaction; unit test record chỉ chứng minh phép tính trên một snapshot.

## 15. Ghi nhớ

**Dữ liệu biên nên đơn giản về phụ thuộc nhưng rõ ràng về ngữ nghĩa.** Kiểu nguyên thủy phù hợp cho giá trị nhỏ, ít nhập nhằng; `record` phù hợp cho một nhóm trường có schema rõ và vòng đời cùng nhau; Value Object thích hợp khi một giá trị có invariant hoặc hành vi nghiệp vụ; immutable class, collection hoặc Map có thể phù hợp ở những trường hợp cụ thể.

Trong Clean Architecture, **chọn kiểu đi đôi với xác định bên sở hữu hợp đồng**. Application sở hữu command/result và các port phục vụ use case; domain sở hữu chính sách, entity và value object; adapter chuyển đổi HTTP/SQL/SDK thành dữ liệu mà phía chính sách hiểu. Khi bảo vệ chiều phụ thuộc, dữ liệu thiếu, đơn vị, tính bất biến và khả năng tiến hóa hợp đồng, ta có thể thay giao diện, database hoặc framework mà không buộc các quy tắc nghiệp vụ không liên quan phải thay đổi.
