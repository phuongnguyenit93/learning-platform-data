# Cung cấp thời gian, định danh và dữ liệu bên ngoài qua abstraction khi cần

## 1. Vấn đề: quy tắc nghiệp vụ có thể vô tình phụ thuộc thế giới bên ngoài

Giả sử một hệ thống thương mại điện tử cần phát hành báo giá ưu đãi:

- Chỉ được cấp ưu đãi trong thời gian chiến dịch có hiệu lực.
- Hạng thành viên **GOLD** được giảm 10% và **STANDARD** được giảm 5%.
- Báo giá có mã định danh để lưu và tra cứu; thời gian hiệu lực tối đa 10 phút.
- Hạng thành viên do một dịch vụ khách hàng bên ngoài cung cấp và có thể hết hiệu lực.

Một cách hiện thực vội vàng là cho `PromotionQuotePolicy` tự gọi `Instant.now()`, `UUID.randomUUID()` và HTTP API thành viên. Kết quả là một class có vẻ chứa nghiệp vụ nhưng lại chịu ba loại thay đổi không thuộc chính sách: đồng hồ, phương pháp tạo ID và hợp đồng của nhà cung cấp.

```java
// Chống ví dụ: domain service tự lấy phụ thuộc từ môi trường.
public Quote issueQuote(String customerId, long subtotalVnd) {
    Instant now = Instant.now();                  // Đồng hồ ẩn
    UUID id = UUID.randomUUID();                 // Ngẫu nhiên ẩn
    String tier = httpClient.getTier(customerId); // Giao thức/SDK bên ngoài
    // Tính ưu đãi và lưu quote...
}
```

Đoạn này gây ra các khó khăn:

1. **Test không ổn định:** cùng một dữ liệu nhưng gọi vào hai thời điểm khác nhau có thể cho kết quả khác; test sát biên giờ mở/đóng chiến dịch dễ bị flakiness.
2. **Khó tái hiện quyết định:** không biết chính xác thời điểm và dữ liệu khách hàng nào đã được dùng.
3. **Phụ thuộc ngược:** domain phải biết HTTP client, SDK hoặc môi trường tạo ID, vi phạm mục tiêu tách chính sách khỏi chi tiết.
4. **Khó kiểm soát thất bại:** timeout của API thành viên có thể bị hiểu nhầm là khách hạng thấp, thay vì “chưa xác minh được điều kiện ưu đãi”.
5. **Khó thay thế:** đổi dịch vụ thành viên, thuật toán định danh hoặc cách đồng bộ thời gian sẽ chạm mã quyết định chiết khấu.

Bài học thuộc chương **Dịch vụ miền** của module `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE`. Theo mục tiêu module, ta áp dụng Clean Architecture để tách chính sách nghiệp vụ khỏi giao diện, cơ sở dữ liệu và framework bằng **Dependency Rule**, sử dụng entity, use case, boundary, adapter và composition root, đồng thời kiểm thử các phụ thuộc có chủ đích.

**Mục tiêu học tập:** Sau bài này, bạn có thể xác định khi nào nên trừu tượng hóa đồng hồ, bộ sinh định danh và nguồn dữ liệu ngoài; thiết kế port đúng tầng sở hữu; viết domain service dễ kiểm thử; tổ chức mapping của adapter và kiểm soát độ mới, lỗi nguồn dữ liệu, tính duy nhất và tính nhất quán.

## 2. Phân biệt domain service, application service và adapter

**Domain service** thực hiện một **chính sách hoặc phép tính nghiệp vụ** không thuộc trách nhiệm tự nhiên của một entity/value object riêng lẻ. Ví dụ `PromotionQuotePolicy` chọn mức giảm theo hạng thành viên, thời gian chiến dịch và hạn hiệu lực của báo giá.

**Application service/use case** điều phối **một mục tiêu ứng dụng**: đọc hạng thành viên, lấy thời gian, gọi domain policy, cấp định danh và lưu báo giá.

**Adapter** làm việc với **cơ chế cụ thể**: đồng hồ máy, bộ sinh UUID, dịch vụ khách hàng qua HTTP, SQL, queue hoặc SDK. **Composition root** chọn adapter và truyền chúng cho use case.

| Câu hỏi | Domain service | Application service / use case | Adapter / hạ tầng |
| --- | --- | --- | --- |
| Chịu trách nhiệm chính | Quyết định đúng/sai và tính toán theo chính sách miền | Thứ tự bước và kết quả của một hành động | Truy xuất và chuyển đổi chi tiết kỹ thuật |
| Ví dụ | “GOLD được giảm 10% khi hạng còn hiệu lực” | “Đọc hạng, chốt thời điểm, tính ưu đãi, cấp ID, lưu” | “GET /members/{id}/tier” hoặc “lấy `Clock.instant()`” |
| Kiểu nên biết | Domain entity, value object, snapshot nghiệp vụ | Domain types và output ports phù hợp | Types của port, HTTP/SQL/SDK |
| Lý do thay đổi | Chính sách chiết khấu/hiệu lực đổi | Luồng phát hành báo giá đổi | Nhà cung cấp, framework, schema hoặc cách tạo ID đổi |
| Test trọng tâm | Ví dụ, ngưỡng, bất biến và phép tính xác định | Điều phối, số lần gọi, lỗi và lưu | Mapping, khả dụng, tích hợp và hợp đồng nhà cung cấp |

Một **domain service thuần** nhận dữ liệu đầu vào và cho kết quả theo chính sách; nó không cần tự hỏi đồng hồ hoặc tự gọi HTTP. Khi có thể đưa dữ liệu đã xác thực vào domain service như một **tham số**, hãy ưu tiên cách đơn giản đó.

Domain service không nhất thiết là một class có hậu tố `Service`. Có thể là một hàm thuần hoặc policy object. Đừng di chuyển logic ra khỏi entity chỉ vì nó cần sử dụng thời gian: nếu quy tắc gắn chặt với trạng thái entity, entity có thể nhận `Instant now` làm tham số và bảo vệ chuyển trạng thái của mình.

## 3. Nguyên tắc chung: biến phụ thuộc ngầm thành đầu vào rõ ràng

Một quyết định nghiệp vụ thường cần:

```text
Kết quả = Chính sách(Trạng thái nghiệp vụ, Dữ liệu điều kiện, Thời điểm đánh giá)
```

Trong đó, **chính sách** nên thuộc domain; **việc lấy dữ liệu điều kiện và thời điểm** thường do use case phối hợp qua abstractions. Các quyết định về ID thường được cấp ở application trước khi tạo/lưu entity.

### 3.1. Hai mẫu thiết kế phổ biến

**Mẫu A — Đưa giá trị vào domain (thường là lựa chọn đầu tiên):**

```java
// Code domain thuần, không tự đọc đồng hồ hay gọi network.
Decision decide(Order order, CustomerTierSnapshot tier, Instant now);
```

Use case lấy `tier` từ port, chốt `now` từ clock rồi truyền vào chính sách. Lợi ích: quyết định có thể chạy lại với đúng đầu vào; test không phải mock HTTP hoặc clock bên trong domain.

**Mẫu B — Domain phụ thuộc một abstraction khi thật sự cần:**

```java
// Ví dụ khái niệm: port do domain sở hữu, không phụ thuộc SDK.
interface DomainCalendar {
    boolean isBusinessDay(LocalDate date, Market market);
}
```

Khi một thuật toán domain thật sự phải truy vấn một năng lực ổn định do bên ngoài cung cấp trong lúc tính toán, domain có thể **định nghĩa interface theo ngôn ngữ miền** rồi adapter hiện thực. Tuy nhiên, hãy cân nhắc trước việc thu thập dữ liệu ở use case và đưa vào một snapshot thuần. Đừng để domain service biến thành lớp điều phối I/O qua hàng chục port.

### 3.2. Khi nào abstraction có ích?

| Nhu cầu | Cách đơn giản thường đủ | Khi nên có port/adapter riêng |
| --- | --- | --- |
| Quy tắc so sánh với thời điểm | Truyền `Instant now` vào entity/policy | Use case cần lấy “hiện tại” theo cách thay thế được, chạy test có thời gian cố định, hoặc phải kiểm soát nguồn thời gian |
| Một value object cần ID được cấp từ trước | Truyền `OrderId` vào constructor | Use case phải tự sinh ID, có nhiều chiến lược hoặc muốn test ID xác định |
| Tính chiết khấu với hạng đã biết | Truyền `CustomerTierSnapshot` vào policy | Hạng phải đọc từ HTTP/DB/cache theo một hợp đồng do ứng dụng sở hữu |
| Phép tính thuần không cần I/O | Hàm hoặc domain service nhận tham số | **Không cần** tạo abstraction mới chỉ để “đủ tầng” |
| Hỏi nguồn tỷ giá bên ngoài | Truyền `ExchangeRate` có đơn vị và hiệu lực vào policy | Port để lấy tỷ giá, adapter kiểm soát nhà cung cấp, độ mới và lỗi |

**Không phải mọi lời gọi `Instant.now()` hay `UUID.randomUUID()` đều phải tạo interface mới.** Có thể dùng `java.time.Clock` có sẵn ở Java và `Clock.fixed(...)` trong test; cũng có thể cấp ID tại composition root nếu thao tác nhỏ. Mục tiêu là **làm rõ sự phụ thuộc tại nơi cần thay thế và kiểm thử**, không phải số lượng abstraction.

## 4. Ví dụ xuyên suốt: phát hành báo giá ưu đãi

Ta dùng những giả định cụ thể để theo dõi ba nguồn dữ liệu bên ngoài:

1. Chiến dịch có hiệu lực trong khoảng **[thời điểm bắt đầu, thời điểm kết thúc)**.
2. GOLD giảm **10%**, STANDARD giảm **5%** trên thành tiền trước giảm.
3. Hạng khách hàng phải còn hiệu lực tại **thời điểm đánh giá**.
4. Báo giá được sử dụng tối đa **10 phút**, nhưng không vượt quá thời gian kết thúc chiến dịch hoặc hết hạn dữ liệu hạng thành viên.
5. Use case lưu báo giá kèm ID và thời điểm phát hành.

Ví dụ dùng **VNĐ nguyên** và chia nguyên để làm tròn giảm giá xuống. Một hệ thống đa tiền tệ hoặc chiết khấu phức tạp nên dùng `Money` và chính sách làm tròn rõ ràng. Bản thân các ngưỡng 5%/10% là **giả định học tập**, không phải quy định chung.

### 4.1. Kiến trúc và chiều phụ thuộc

```mermaid
flowchart TB
    subgraph Entry["Tầng ngoài"]
      API["HTTP Controller"]
      CLOCK["SystemTimeSource / Clock"]
      UUID["UuidQuoteIdGenerator"]
      LOYAL["LoyaltyTierAdapter / HTTP SDK"]
      SQL["SqlQuoteWriter / Database"]
      ROOT["Composition Root"]
    end
    subgraph Application["Application / Use Case"]
      UC["CreatePromotionQuote"]
      TIMEPORT["TimeSource (port)"]
      IDPORT["QuoteIdGenerator (port)"]
      TIERPORT["CustomerTierReader (port)"]
      WRITEPORT["QuoteWriter (port)"]
    end
    subgraph Domain["Domain / Entity & Domain Service"]
      POLICY["PromotionQuotePolicy"]
      TYPES["CampaignWindow / TierSnapshot / PromotionQuote"]
    end
    API --> UC
    UC --> TIMEPORT
    UC --> IDPORT
    UC --> TIERPORT
    UC --> WRITEPORT
    UC --> POLICY
    UC --> TYPES
    POLICY --> TYPES
    CLOCK -.->|"implements"| TIMEPORT
    UUID -.->|"implements"| IDPORT
    LOYAL -.->|"implements"| TIERPORT
    SQL -.->|"implements"| WRITEPORT
    ROOT --> UC
    ROOT --> CLOCK
    ROOT --> UUID
    ROOT --> LOYAL
    ROOT --> SQL
```

**Chiều import:** application phụ thuộc domain và các interface thuộc application; adapter phụ thuộc interface để hiện thực. Domain chỉ biết kiểu nghiệp vụ và Java core, không import Spring, HTTP client, `DataSource` hoặc UUID generator.

**Khi chạy:** use case gọi các port; adapter thật được truyền vào qua constructor. Luồng gọi ra ngoài **không có nghĩa** hướng phụ thuộc mã nguồn bị đảo sai.

## 5. Thiết kế domain trước: mô hình hóa dữ liệu có ý nghĩa

Các đoạn code dùng Java 17 trở lên, mỗi block đánh dấu một tệp logic. Phần domain không cần framework để biên dịch và kiểm thử.

### 5.1. Kiểu định danh khác nhau cho khách hàng và báo giá

```java
// example/domain/CustomerId.java
package example.domain;

import java.util.Objects;
import java.util.UUID;

public record CustomerId(UUID value) {
    public CustomerId {
        Objects.requireNonNull(value, "value");
    }
}
```

```java
// example/domain/QuoteId.java
package example.domain;

import java.util.Objects;
import java.util.UUID;

public record QuoteId(UUID value) {
    public QuoteId {
        Objects.requireNonNull(value, "value");
    }
}
```

Hai VO có cùng kiểu lưu trữ `UUID` nhưng khác **ngữ nghĩa**. Compiler giúp ngăn truyền nhầm `CustomerId` vào chỗ nhận `QuoteId`. ID là một **giá trị**; còn báo giá có ID đó là đối tượng nghiệp vụ có vòng đời và quyền sở hữu riêng.

### 5.2. Khoảng hiệu lực và snapshot hạng thành viên

```java
// example/domain/CampaignWindow.java
package example.domain;

import java.time.Instant;
import java.util.Objects;

public record CampaignWindow(
        Instant startInclusive, Instant endExclusive) {
    public CampaignWindow {
        Objects.requireNonNull(startInclusive, "start");
        Objects.requireNonNull(endExclusive, "end");
        if (!startInclusive.isBefore(endExclusive)) {
            throw new IllegalArgumentException("Khoảng chiến dịch không hợp lệ");
        }
    }

    public boolean contains(Instant now) {
        Objects.requireNonNull(now, "now");
        return !now.isBefore(startInclusive)
                && now.isBefore(endExclusive);
    }
}
```

```java
// example/domain/CustomerTierSnapshot.java
package example.domain;

import java.time.Instant;
import java.util.Objects;

public record CustomerTierSnapshot(
        Tier tier, Instant validUntilExclusive) {

    public enum Tier { STANDARD, GOLD }

    public CustomerTierSnapshot {
        Objects.requireNonNull(tier, "tier");
        Objects.requireNonNull(validUntilExclusive, "validUntilExclusive");
    }

    public boolean isValidAt(Instant now) {
        return Objects.requireNonNull(now, "now")
                .isBefore(validUntilExclusive);
    }
}
```

`CustomerTierSnapshot` không chứa kiểu `LoyaltySdk.Response` hoặc cấu trúc JSON của provider. Nó phát biểu một sự thật nghiệp vụ đã được adapter quy đổi: **hạng và thời điểm hết hiệu lực**. Trong sản phẩm thật có thể cần thêm `observedAt`, nguồn xác thực, phiên bản chính sách và mức độ tin cậy; chỉ bổ sung khi quy tắc có nhu cầu thực.

Lưu ý: `validUntilExclusive` **không tự chứng minh** dữ liệu đáng tin; adapter cần kiểm tra nguồn và ngữ nghĩa của trường mà provider trả về. Một snapshot do client tùy ý gửi lên không đủ để quyết định khách đủ điều kiện ưu đãi.

### 5.3. Domain service chỉ tính trên đầu vào được cung cấp

```java
// example/domain/PromotionQuotePolicy.java
package example.domain;

import java.time.Duration;
import java.time.Instant;
import java.util.Objects;

public final class PromotionQuotePolicy {
    private static final Duration QUOTE_TTL = Duration.ofMinutes(10);

    public record Decision(long discountVnd, Instant expiresAtExclusive) {}

    public Decision decide(
            long subtotalVnd,
            CustomerTierSnapshot tierSnapshot,
            Instant now,
            CampaignWindow campaign) {
        Objects.requireNonNull(tierSnapshot, "tierSnapshot");
        Objects.requireNonNull(now, "now");
        Objects.requireNonNull(campaign, "campaign");

        if (subtotalVnd <= 0) {
            throw new IllegalArgumentException("Thành tiền phải dương");
        }
        if (!campaign.contains(now)) {
            throw new IllegalStateException("Chiến dịch chưa hoặc không còn hiệu lực");
        }
        if (!tierSnapshot.isValidAt(now)) {
            throw new IllegalStateException("Hạng thành viên đã hết hiệu lực");
        }

        int percent = tierSnapshot.tier()
                == CustomerTierSnapshot.Tier.GOLD ? 10 : 5;
        // VNĐ nguyên; làm tròn xuống và phát hiện tràn số.
        long discountVnd = Math.multiplyExact(subtotalVnd, percent) / 100L;

        Instant expires = now.plus(QUOTE_TTL);
        if (expires.isAfter(campaign.endExclusive())) {
            expires = campaign.endExclusive();
        }
        if (expires.isAfter(tierSnapshot.validUntilExclusive())) {
            expires = tierSnapshot.validUntilExclusive();
        }
        return new Decision(discountVnd, expires);
    }
}
```

Domain service này:

- Nhận **một giá trị `now` cụ thể** chứ không tự gọi `Instant.now()`.
- Nhận **snapshot nghiệp vụ** thay vì SDK response hay HTTP client.
- Không tạo ID hoặc lưu database — đó không phải nhiệm vụ tính mức ưu đãi.
- Xác định mức giảm, xử lý điểm biên và tính hạn sử dụng theo **chính sách nghiệp vụ**.
- Có thể tính lại với cùng dữ liệu đầu vào để tái hiện kết quả, không phụ thuộc giờ chạy test.

Quy tắc `validUntilExclusive` dùng khoảng nửa mở: nếu `now` **bằng đúng** thời điểm hết hạn, dữ liệu đã hết hiệu lực. Tương tự, chiến dịch không còn hiệu lực tại `endExclusive`.

### 5.4. Báo giá được phát hành có dữ liệu truy vết

```java
// example/domain/PromotionQuote.java
package example.domain;

import java.time.Instant;
import java.util.Objects;

public record PromotionQuote(
        QuoteId id,
        CustomerId customerId,
        long subtotalVnd,
        long discountVnd,
        Instant issuedAt,
        Instant expiresAtExclusive) {

    public PromotionQuote {
        Objects.requireNonNull(id, "id");
        Objects.requireNonNull(customerId, "customerId");
        Objects.requireNonNull(issuedAt, "issuedAt");
        Objects.requireNonNull(expiresAtExclusive, "expiresAtExclusive");
        if (subtotalVnd <= 0 || discountVnd < 0
                || discountVnd > subtotalVnd) {
            throw new IllegalArgumentException("Giá trị báo giá không hợp lệ");
        }
        if (!issuedAt.isBefore(expiresAtExclusive)) {
            throw new IllegalArgumentException("Báo giá đã hết hiệu lực");
        }
    }

    public long payableVnd() {
        return subtotalVnd - discountVnd;
    }
}
```

`PromotionQuote` ở ví dụ là **snapshot bất biến của báo giá đã phát hành**, có `QuoteId` để truy vết. Record so sánh theo toàn bộ thành phần; nếu mô hình phát triển thành aggregate có vòng đời cập nhật, hãy cân nhắc entity class có hành vi chuyển trạng thái và ngữ nghĩa danh tính thay vì mặc định dùng record.

Để phục vụ kiểm toán hoặc tính lại sau khi chính sách thay đổi, có thể cần lưu thêm **policy version** và **hạng/snapshot đã dùng**, theo yêu cầu dữ liệu và bảo mật. Chỉ có `issuedAt` không đủ tái dựng chính xác quyết định nếu dịch vụ thành viên hoặc chính sách về sau đã đổi.

## 6. Application sở hữu các abstraction theo nhu cầu use case

Use case cần ba năng lực có thể thay thế: lấy thời gian, sinh ID, đọc hạng thành viên. Nó còn cần một port để lưu kết quả. Các hợp đồng được đặt **trong application**, vì domain policy thuần chỉ cần dữ liệu đã được cung cấp.

### 6.1. Port cho thời gian

```java
// example/application/TimeSource.java
package example.application;

import java.time.Instant;

@FunctionalInterface
public interface TimeSource {
    Instant now();
}
```

`TimeSource` mô tả nhu cầu “thời điểm đánh giá”. Không nên bắt use case import một container, NTP SDK hoặc lớp tiện ích `GlobalClock`.

Một ứng dụng Java đơn giản cũng có thể **tiêm trực tiếp `java.time.Clock`**, vốn đã là abstraction trong thư viện chuẩn, và dùng `Clock.fixed(...)` cho test. Tạo interface `TimeSource` riêng hữu ích khi muốn có ngôn ngữ hợp đồng thuộc application, che lựa chọn thư viện, hoặc bổ sung các nguồn thời gian khác. Đừng tạo cả hai lớp nếu không có lợi ích.

### 6.2. Port cho định danh

```java
// example/application/QuoteIdGenerator.java
package example.application;

import example.domain.QuoteId;

@FunctionalInterface
public interface QuoteIdGenerator {
    QuoteId nextId();
}
```

Use case yêu cầu **một mã báo giá**, không yêu cầu cách tạo ngẫu nhiên nào. Một adapter có thể dùng UUID, ID phân tán có thứ tự hoặc cơ chế cấp số của doanh nghiệp, miễn bảo toàn hợp đồng.

Sinh ID không bảo đảm tuyệt đối tính duy nhất: **persistence vẫn cần ràng buộc unique**, xử lý va chạm và có thể áp dụng idempotency key khi client retry một yêu cầu. Cần phân biệt ID được cấp cho entity với mã hiển thị cho người dùng; hai giá trị có thể có yêu cầu bảo mật hoặc định dạng khác nhau.

### 6.3. Port cho dữ liệu thành viên bên ngoài

```java
// example/application/CustomerTierReader.java
package example.application;

import example.domain.CustomerId;
import example.domain.CustomerTierSnapshot;

@FunctionalInterface
public interface CustomerTierReader {
    CustomerTierSnapshot readFor(CustomerId customerId);
}
```

Hợp đồng trả **`CustomerTierSnapshot` của domain**, không trả JSON hoặc đối tượng của nhà cung cấp. Port nên nói bằng nhu cầu use case: “đọc trạng thái hạng thành viên có hiệu lực”, chứ không sao chép hàng chục endpoint của một loyalty SDK.

Khi provider timeout, trả mã hạng không biết hoặc không thể chứng minh hiệu lực, adapter nên đưa ra **lỗi tường minh**. Tự mặc định thành `STANDARD` có thể khiến hệ thống phát hành báo giá không đúng chính sách và che giấu sự cố tích hợp.

### 6.4. Port để lưu báo giá

```java
// example/application/QuoteWriter.java
package example.application;

import example.domain.PromotionQuote;

@FunctionalInterface
public interface QuoteWriter {
    void save(PromotionQuote quote);
}
```

`QuoteWriter` che chi tiết SQL/ORM. Nếu nghiệp vụ yêu cầu phiên bản, transaction hay kiểm soát trùng lặp, phải thể hiện rõ trong hợp đồng hoặc phối hợp tại boundary thích hợp; không mặc định một `void save` đơn giản đã giải quyết các vấn đề đó.

## 7. Use case điều phối việc lấy dữ liệu, chốt thời điểm và lưu

```java
// example/application/CreatePromotionQuote.java
package example.application;

import example.domain.CampaignWindow;
import example.domain.CustomerId;
import example.domain.CustomerTierSnapshot;
import example.domain.PromotionQuote;
import example.domain.PromotionQuotePolicy;
import example.domain.QuoteId;
import java.time.Instant;
import java.util.Objects;

public final class CreatePromotionQuote {
    public record Command(CustomerId customerId, long subtotalVnd) {
        public Command {
            Objects.requireNonNull(customerId, "customerId");
            if (subtotalVnd <= 0) {
                throw new IllegalArgumentException("Thành tiền phải dương");
            }
        }
    }

    public record Result(
            QuoteId id, long discountVnd,
            long payableVnd, Instant expiresAtExclusive) {}

    private final TimeSource time;
    private final QuoteIdGenerator ids;
    private final CustomerTierReader tiers;
    private final QuoteWriter writer;
    private final PromotionQuotePolicy policy;
    private final CampaignWindow campaign;

    public CreatePromotionQuote(
            TimeSource time,
            QuoteIdGenerator ids,
            CustomerTierReader tiers,
            QuoteWriter writer,
            PromotionQuotePolicy policy,
            CampaignWindow campaign) {
        this.time = Objects.requireNonNull(time, "time");
        this.ids = Objects.requireNonNull(ids, "ids");
        this.tiers = Objects.requireNonNull(tiers, "tiers");
        this.writer = Objects.requireNonNull(writer, "writer");
        this.policy = Objects.requireNonNull(policy, "policy");
        this.campaign = Objects.requireNonNull(campaign, "campaign");
    }

    public Result execute(Command command) {
        Objects.requireNonNull(command, "command");

        // Đọc dữ liệu ngoài trước, sau đó lấy thời gian để tránh
        // đánh giá trên thời điểm quá cũ khi lời gọi network chậm.
        CustomerTierSnapshot tier = tiers.readFor(command.customerId());
        Instant now = time.now();

        PromotionQuotePolicy.Decision decision = policy.decide(
                command.subtotalVnd(), tier, now, campaign);

        // Chỉ tạo ID khi các điều kiện nghiệp vụ đã được chấp nhận.
        QuoteId id = ids.nextId();
        PromotionQuote quote = new PromotionQuote(
                id, command.customerId(), command.subtotalVnd(),
                decision.discountVnd(), now,
                decision.expiresAtExclusive());
        writer.save(quote);
        return new Result(
                id, decision.discountVnd(),
                quote.payableVnd(), decision.expiresAtExclusive());
    }
}
```

Các quyết định ở use case có chủ đích:

1. **Đọc dữ liệu qua port** `CustomerTierReader`, thay vì để policy tự gọi HTTP.
2. **Chốt một `now` duy nhất** sau thao tác đọc để các kiểm tra về thời gian dùng cùng mốc. Nếu gọi `now()` nhiều lần, hai lần kiểm tra sát biên có thể mâu thuẫn.
3. **Gọi domain policy** với toàn bộ dữ liệu rõ ràng. Kết quả phụ thuộc input, không phụ thuộc trạng thái ẩn.
4. **Chỉ cấp ID sau khi tính chính sách thành công**, tránh tiêu thụ ID cho những yêu cầu bị từ chối; đây là lựa chọn luồng, không phải quy tắc của mọi hệ thống.
5. **Lưu báo giá qua port**, trả một response model của application mà HTTP/gRPC/CLI adapter có thể ánh xạ.

**Giới hạn:** Chốt thời gian một lần không làm network, đồng hồ và database trở thành một giao dịch nguyên tử. Nếu việc lưu kéo dài tới sau `expiresAtExclusive`, hoặc nhà cung cấp thu hồi hạng ngay sau khi đọc, nghiệp vụ có thể cần kiểm tra lại tại thời điểm commit, snapshot có phiên bản, khóa, transaction hoặc cơ chế thu hồi. Yêu cầu nhất quán phải được xác định trước khi chọn giải pháp.

Ngoài ra, use case thực tế cần lấy `CustomerId` từ nguồn danh tính đáng tin cậy, kiểm tra quyền của người gọi và chống tạo báo giá trùng khi client retry. Các điểm này là **điều phối/boundary**, không phải lý do để domain import HTTP request.

## 8. Adapter: nơi công nghệ cụ thể được phép xuất hiện

### 8.1. Đồng hồ thực dùng Java Clock

```java
// example/adapter/time/SystemTimeSource.java
package example.adapter.time;

import example.application.TimeSource;
import java.time.Clock;
import java.time.Instant;
import java.util.Objects;

public final class SystemTimeSource implements TimeSource {
    private final Clock clock;

    public SystemTimeSource(Clock clock) {
        this.clock = Objects.requireNonNull(clock, "clock");
    }

    @Override
    public Instant now() {
        return clock.instant();
    }
}
```

Ở production có thể truyền `Clock.systemUTC()`. Trong test truyền `Clock.fixed(...)` hoặc triển khai `TimeSource` bằng lambda. `Instant` không gắn múi giờ hiển thị; nếu nghiệp vụ yêu cầu “09:00 theo giờ của chi nhánh”, use case/domain cần cả quy tắc lịch địa phương và `ZoneId` thích hợp, không chỉ trừu tượng hóa đồng hồ.

Đừng đánh đồng đồng hồ hệ thống với đồng hồ database hoặc nguồn thời gian được đồng bộ chính xác tuyệt đối. Những hệ thống yêu cầu đảm bảo về độ lệch, tính đơn điệu, thời điểm phát sinh sự kiện hoặc tính nhất quán nhiều máy cần lựa chọn nguồn thời gian theo đặc tính nghiệp vụ.

### 8.2. Sinh ID bằng UUID ở tầng ngoài

```java
// example/adapter/id/UuidQuoteIdGenerator.java
package example.adapter.id;

import example.application.QuoteIdGenerator;
import example.domain.QuoteId;
import java.util.UUID;

public final class UuidQuoteIdGenerator implements QuoteIdGenerator {
    @Override
    public QuoteId nextId() {
        return new QuoteId(UUID.randomUUID());
    }
}
```

Nếu muốn thay UUID bằng ULID hoặc ID do database cấp, phần cần đánh giá là **hợp đồng `QuoteId` và vị trí cấp ID**, cùng tính duy nhất, thứ tự, quyền truy cập và đặc tính retry. Không phải mọi thay đổi thuật toán tạo ID đều vô hình với domain: nếu biểu diễn ID chuyển từ UUID sang chuỗi có cấu trúc khác, `QuoteId` cũng có thể cần thay đổi một cách chủ đích.

### 8.3. Adapter dịch dữ liệu của nhà cung cấp thành snapshot miền

Ví dụ bên ngoài trả `tierCode = "VIP"` và thời điểm hết hạn. Adapter chuyển `VIP` thành `GOLD` theo quy ước tích hợp. Đầu tiên là hợp đồng của client kỹ thuật do tầng adapter sở hữu:

```java
// example/adapter/loyalty/ExternalLoyaltyClient.java
package example.adapter.loyalty;

import java.time.Instant;

public interface ExternalLoyaltyClient {
    ExternalTierReply fetchTier(String customerId);

    record ExternalTierReply(String tierCode, Instant validUntil) {}
}
```

Sau đó, adapter hiện thực port của application và chuyển đổi phản hồi:

```java
// example/adapter/loyalty/LoyaltyTierAdapter.java
package example.adapter.loyalty;

import example.application.CustomerTierReader;
import example.domain.CustomerId;
import example.domain.CustomerTierSnapshot;
import example.domain.CustomerTierSnapshot.Tier;
import java.util.Objects;

public final class LoyaltyTierAdapter implements CustomerTierReader {
    private final ExternalLoyaltyClient client;

    public LoyaltyTierAdapter(ExternalLoyaltyClient client) {
        this.client = Objects.requireNonNull(client, "client");
    }

    @Override
    public CustomerTierSnapshot readFor(CustomerId customerId) {
        ExternalLoyaltyClient.ExternalTierReply reply;
        try {
            reply = client.fetchTier(customerId.value().toString());
        } catch (RuntimeException ex) {
            throw new TierSourceUnavailable(
                    "Không lấy được hạng thành viên", ex);
        }

        if (reply == null || reply.tierCode() == null
                || reply.validUntil() == null) {
            throw new TierSourceUnavailable(
                    "Nguồn thành viên trả dữ liệu thiếu");
        }

        Tier tier = switch (reply.tierCode()) {
            case "VIP" -> Tier.GOLD;
            case "BASIC" -> Tier.STANDARD;
            default -> throw new TierSourceUnavailable(
                    "Mã hạng thành viên chưa được hỗ trợ");
        };
        return new CustomerTierSnapshot(tier, reply.validUntil());
    }
}

// Lỗi kỹ thuật của adapter; loại lỗi có thể được chuyển thành
// application error model tùy hợp đồng xử lý thất bại của use case.
final class TierSourceUnavailable extends RuntimeException {
    TierSourceUnavailable(String message) { super(message); }
    TierSourceUnavailable(String message, Throwable cause) {
        super(message, cause);
    }
}
```

Trong ví dụ, class lỗi nằm ở adapter và được ném ra ngoài. **Nếu use case cần phân biệt một nguồn đang không khả dụng để retry, trả kết quả chưa xác minh hoặc báo lỗi riêng**, nên định nghĩa một lỗi ứng dụng hoặc kiểu `Result` do application sở hữu, để use case không phải import `TierSourceUnavailable` của adapter. Không nên bắt use case xử lý trực tiếp lỗi HTTP 429/503, response của SDK hay status code của provider.

Không thể tùy tiện chuyển `VIP` thành `GOLD` nếu hai hệ thống định nghĩa khác nhau. Mapping này là một **quy ước giả định của ví dụ** cần được thống nhất với bên sở hữu nghiệp vụ. Adapter cần có contract test cho mã hạng chưa biết, trường thiếu, ngày hết hạn và lỗi timeout.

### 8.4. Composition root lắp ghép cả ba nguồn

```java
// Ví dụ những thao tác wiring tại bootstrap/entry point:
TimeSource time = new SystemTimeSource(Clock.systemUTC());
QuoteIdGenerator ids = new UuidQuoteIdGenerator();
CustomerTierReader tiers = new LoyaltyTierAdapter(externalLoyaltyClient);
QuoteWriter writer = sqlQuoteWriter;

CampaignWindow campaign = new CampaignWindow(
        Instant.parse("2026-12-01T00:00:00Z"),
        Instant.parse("2027-01-01T00:00:00Z"));

CreatePromotionQuote useCase = new CreatePromotionQuote(
        time, ids, tiers, writer, new PromotionQuotePolicy(), campaign);
```

Đây là đoạn minh họa **wiring**, không phải một tệp Java tự biên dịch độc lập: entry point đã có `externalLoyaltyClient`, `sqlQuoteWriter` và các import tương ứng. Một IoC container như Spring cũng có thể nối chúng, nhưng **DI không yêu cầu container** và container không tự bảo đảm hướng phụ thuộc đúng.

## 9. Kiểm thử: cùng input thì cùng kết quả

### 9.1. Unit test domain policy bằng thời gian cố định

```java
// example/domain/PromotionQuotePolicyTest.java — JUnit 5
package example.domain;

import java.time.Instant;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class PromotionQuotePolicyTest {
    private final PromotionQuotePolicy policy = new PromotionQuotePolicy();
    private final CampaignWindow campaign = new CampaignWindow(
            Instant.parse("2026-12-01T00:00:00Z"),
            Instant.parse("2027-01-01T00:00:00Z"));

    @Test
    void goldTierGetsTenPercentAndExpiresAtSnapshotLimit() {
        Instant now = Instant.parse("2026-12-10T09:00:00Z");
        var tier = new CustomerTierSnapshot(
                CustomerTierSnapshot.Tier.GOLD,
                Instant.parse("2026-12-10T09:05:00Z"));

        var decision = policy.decide(200_000L, tier, now, campaign);

        assertEquals(20_000L, decision.discountVnd());
        assertEquals(Instant.parse("2026-12-10T09:05:00Z"),
                decision.expiresAtExclusive());
    }

    @Test
    void expiredTierIsNotAcceptedAtExactBoundary() {
        Instant now = Instant.parse("2026-12-10T09:00:00Z");
        var tier = new CustomerTierSnapshot(
                CustomerTierSnapshot.Tier.GOLD, now);

        assertThrows(IllegalStateException.class,
                () -> policy.decide(100_000L, tier, now, campaign));
    }

    @Test
    void campaignEndIsExclusive() {
        Instant atEnd = campaign.endExclusive();
        var tier = new CustomerTierSnapshot(
                CustomerTierSnapshot.Tier.STANDARD,
                Instant.parse("2027-01-02T00:00:00Z"));

        assertThrows(IllegalStateException.class,
                () -> policy.decide(100_000L, tier, atEnd, campaign));
    }
}
```

Những bài test này không sử dụng `Instant.now()`, database hoặc HTTP. Ta có thể kiểm tra thời điểm **đúng bằng** biên kết thúc mà không chạy test vào “giờ thật” tương ứng.

### 9.2. Unit test use case với các port giả

```java
// example/application/CreatePromotionQuoteTest.java — JUnit 5
package example.application;

import example.domain.*;
import java.time.Instant;
import java.util.UUID;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class CreatePromotionQuoteTest {
    @Test
    void usesProvidedTimeAndIdAndPersistsCalculatedQuote() {
        Instant fixedNow = Instant.parse("2026-12-10T09:00:00Z");
        AtomicInteger clockCalls = new AtomicInteger();
        TimeSource time = () -> {
            clockCalls.incrementAndGet();
            return fixedNow;
        };

        QuoteId quoteId = new QuoteId(
                UUID.fromString("b3d8422d-53e0-43a2-b910-c6dafc049f8c"));
        QuoteIdGenerator ids = () -> quoteId;
        CustomerTierReader tiers = customerId ->
                new CustomerTierSnapshot(
                        CustomerTierSnapshot.Tier.GOLD,
                        Instant.parse("2026-12-10T09:05:00Z"));

        class FakeWriter implements QuoteWriter {
            PromotionQuote saved;
            @Override
            public void save(PromotionQuote quote) {
                saved = quote;
            }
        }
        FakeWriter writer = new FakeWriter();

        var useCase = new CreatePromotionQuote(
                time, ids, tiers, writer,
                new PromotionQuotePolicy(),
                new CampaignWindow(
                        Instant.parse("2026-12-01T00:00:00Z"),
                        Instant.parse("2027-01-01T00:00:00Z")));
        CustomerId customerId = new CustomerId(
                UUID.fromString("17ad404b-c217-4a87-b147-49fe7bd95fb5"));

        var result = useCase.execute(
                new CreatePromotionQuote.Command(customerId, 200_000L));

        assertEquals(quoteId, result.id());
        assertEquals(20_000L, result.discountVnd());
        assertEquals(180_000L, result.payableVnd());
        assertEquals(Instant.parse("2026-12-10T09:05:00Z"),
                result.expiresAtExclusive());
        assertEquals(1, clockCalls.get()); // Một thời điểm đánh giá.
        assertNotNull(writer.saved);
        assertEquals(fixedNow, writer.saved.issuedAt());
        assertEquals(customerId, writer.saved.customerId());
    }

    @Test
    void doesNotGenerateIdOrWriteWhenPolicyRejects() {
        Instant fixedNow = Instant.parse("2026-12-10T09:00:00Z");
        TimeSource time = () -> fixedNow;
        CustomerTierReader tiers = id ->
                new CustomerTierSnapshot(
                        CustomerTierSnapshot.Tier.STANDARD, fixedNow);
        QuoteIdGenerator ids = () -> {
            throw new AssertionError("Không được cấp ID");
        };
        QuoteWriter writer = quote -> {
            throw new AssertionError("Không được lưu");
        };

        var useCase = new CreatePromotionQuote(
                time, ids, tiers, writer,
                new PromotionQuotePolicy(),
                new CampaignWindow(
                        Instant.parse("2026-12-01T00:00:00Z"),
                        Instant.parse("2027-01-01T00:00:00Z")));
        CustomerId customerId = new CustomerId(
                UUID.fromString("17ad404b-c217-4a87-b147-49fe7bd95fb5"));

        assertThrows(IllegalStateException.class,
                () -> useCase.execute(
                        new CreatePromotionQuote.Command(
                                customerId, 100_000L)));
    }
}
```

Các test chứng minh:

- **Thời gian** có thể cố định và use case chỉ đọc một lần.
- **ID** có thể định trước để assert mà không phải đoán UUID ngẫu nhiên.
- **Dữ liệu ngoài** có thể thay bằng snapshot xác định.
- Khi chính sách từ chối, use case không yêu cầu lưu hoặc cấp ID theo luồng hiện tại.

Vẫn cần **integration test** cho `LoyaltyTierAdapter`, `SqlQuoteWriter` và composition root. Unit test không chứng minh mapping nhà cung cấp, xử lý lỗi HTTP, transaction hoặc ràng buộc unique trong database đúng.

### 9.3. Kiểm tra hành vi khi nguồn ngoài không khả dụng

Ngoài “thành viên không đủ điều kiện”, cần test **“không xác minh được hạng”** là một tình huống riêng:

```text
Hạng STANDARD hợp lệ -> chính sách áp dụng 5%.
Hạng GOLD hợp lệ     -> chính sách áp dụng 10%.
Hạng hết hạn         -> không được phát báo giá theo snapshot đó.
Provider timeout     -> lỗi nguồn/không thể xác minh; không mặc định hạng.
Provider trả mã lạ   -> lỗi mapping/contract; không đoán tier.
```

Use case có thể trả một kết quả chưa xác minh, yêu cầu thử lại hoặc từ chối tạm thời tùy chính sách sản phẩm. Quan trọng là **không biến lỗi kỹ thuật thành sự thật nghiệp vụ sai**. Với nguồn nhạy cảm như điểm tín dụng, quyền sử dụng ưu đãi hoặc cờ chống gian lận, cách fallback cần được phê duyệt rõ thay vì áp dụng một mặc định tùy tiện.

## 10. Các bẫy thường gặp khi dùng thời gian, ID và dữ liệu ngoài

### 10.1. Gọi đồng hồ nhiều lần trong cùng một quyết định

```java
// Không tốt: hai lần đọc thời gian có thể nằm hai phía của biên.
if (Instant.now().isBefore(campaign.endExclusive())) {
    return new Quote(Instant.now().plusSeconds(600));
}
```

Trong nhiều tình huống, hãy **chốt một `now` và truyền xuống**. Nếu yêu cầu cần xác minh thời điểm lưu thực tế, hãy thực hiện một bước kiểm tra riêng tại ranh giới transaction, thay vì giả định `now` bất biến đã đại diện cho mọi thời điểm tương lai.

### 10.2. Dùng thời gian có múi giờ lẫn lộn

`Instant` phù hợp để so sánh các thời điểm đã xác định. Nhưng “chiến dịch bắt đầu 09:00 sáng ngày 1/1 theo giờ cửa hàng” là **quy tắc lịch địa phương**, cần `ZoneId` và chính sách xử lý giờ DST khi chuyển thành `Instant`. Không thay thế các khái niệm `LocalDate`, `LocalTime` hoặc `ZoneId` bằng một UTC timestamp duy nhất nếu làm mất ngữ nghĩa.

### 10.3. Để entity tự sinh ID trong constructor không kiểm soát

```java
// Khó test và khó kiểm soát retry nếu constructor tự tạo ID ẩn.
public Order() {
    this.id = UUID.randomUUID();
}
```

Nếu hệ thống có nhiều đường tạo entity, cấp `OrderId` từ use case/factory với `IdGenerator` có thể làm chính sách rõ hơn. Tuy nhiên với entity đơn giản, ID có thể được cấp trực tiếp ở application bằng một thư viện chuẩn mà không cần interface mới. Không có một cách bắt buộc cho mọi mô hình.

### 10.4. Domain import HTTP/ORM/SDK qua một “interface”

```java
// Interface mang kiểu vendor vẫn làm domain phụ thuộc vendor.
interface TierReader {
    LoyaltySdk.CustomerResponse findTier(String id);
}
```

Port đúng nghĩa phải trả dữ liệu mang ngôn ngữ của phía chính sách, như `CustomerTierSnapshot`. Interface tự thân **không** bảo đảm hướng phụ thuộc; cả chữ ký tham số và kiểu trả về đều cần kiểm tra.

### 10.5. Đọc dữ liệu cũ nhưng giả vờ là dữ liệu hiện tại

Cache có thể trả hạng thành viên đã hết hạn. Một snapshot nên thể hiện `validUntil` hoặc hợp đồng độ mới rõ ràng; use case/domain policy kiểm tra tại thời điểm phù hợp. Nếu provider không có thông tin hiệu lực, adapter và application phải áp dụng **chính sách TTL được thống nhất**, không tự bịa thời hạn không có căn cứ.

### 10.6. Bỏ qua idempotency, uniqueness và retry

Sinh hai UUID khác nhau không ngăn hai báo giá cho cùng một yêu cầu do client retry. Nếu nghiệp vụ yêu cầu “mỗi yêu cầu chỉ tạo một báo giá”, cần **idempotency key**, chính sách nhận diện yêu cầu và cơ chế lưu nhất quán. Unique constraint ngăn trùng **ID**, nhưng không tự ngăn trùng **ý định nghiệp vụ**.

### 10.7. Đẩy mọi dịch vụ ra thành port dù không có nhu cầu

`DiscountCalculator` chỉ nhận `subtotalVnd` và `percent` rồi chia cho 100 không cần một `IDiscountCalculatorProviderFactory` phức tạp. Nếu đầu vào đã có, một hàm thuần/domain policy rõ ràng và có test thường tốt hơn. Tạo abstraction khi có **ranh giới, nguồn biến thiên hoặc mục tiêu kiểm thử** cụ thể.

## 11. Một số quyết định mở rộng trong hệ thống thật

### 11.1. Giờ đánh giá và giờ ghi dữ liệu

`issuedAt` trong ví dụ được lấy từ application clock; database có thể lưu `created_at` theo giờ của database. Hai mốc có thể khác nhau vì network, scheduling hoặc clock skew. Hãy xác định:

- Mốc nào là **thời gian hiệu lực nghiệp vụ**?
- Mốc nào chỉ để **quan sát hệ thống** (audit log, tracing)?
- Có cần nguồn thời gian duy nhất cho nhiều node hoặc cần bảo đảm thứ tự sự kiện không?

Một port `TimeSource` giúp thay đổi cách lấy thời gian; nó **không tự giải quyết độ chính xác, tính đơn điệu hoặc đồng bộ giữa máy**. Với tiền tệ/đấu giá/đặt chỗ, cần phân tích tính nhất quán và nguồn sự thật theo nghiệp vụ.

### 11.2. Dữ liệu ngoài nên được chuyển thành snapshot có ý nghĩa

Không phải lúc nào một `String tier` là đủ. Nếu quyết định cần dựa trên tỷ giá, snapshot có thể bao gồm `baseCurrency`, `quoteCurrency`, giá trị tỷ giá, `observedAt`, `validUntil` và nguồn. Domain policy chỉ nên nhận những trường cần thiết để ra quyết định, còn adapter chịu trách nhiệm mapping.

Khi dữ liệu ngoài đến từ provider bất định, cần xác định **mức độ tin cậy**, TTL, chính sách retry, circuit breaker và xử lý trạng thái không rõ kết quả. Đây là vấn đề của integration/application, không nên nhét nguyên client kỹ thuật vào domain service.

### 11.3. Một số domain service thật sự cần boundary miền

Có những chính sách không thể đơn giản chuyển toàn bộ thành input trước mỗi lần gọi, chẳng hạn bài toán giá với nhiều nguồn quy tắc, hoặc lịch làm việc doanh nghiệp lớn. Khi đó có thể định nghĩa domain-level interface theo ngữ nghĩa miền, ví dụ:

```java
// Abstraction của miền, nếu chính sách thực sự cần năng lực này.
public interface BusinessCalendar {
    boolean isOpenForSettlement(
            java.time.LocalDate date, MarketId marketId);
}
```

Interface này không trả `HttpResponse` hay `DatabaseRow`. Nó diễn đạt một **năng lực nghiệp vụ**. Một adapter bên ngoài hiện thực bằng bảng ngày nghỉ hoặc dịch vụ lịch; có thể cấp fake cho test. Nếu dữ liệu cần chụp snapshot để đảm bảo nhất quán giữa nhiều quyết định, vẫn nên cân nhắc đọc ở use case rồi truyền snapshot theo giao dịch.

## 12. Quy trình thiết kế khi gặp một dependency mới

Khi đang viết một phương thức domain và định gọi `now()`, `randomUUID()` hoặc truy vấn API, thực hiện các bước sau:

1. **Đặt tên quyết định nghiệp vụ.** Ví dụ “xác định chiết khấu và hạn báo giá”.
2. **Liệt kê dữ liệu quyết định cần.** Hạng, thời điểm, cửa sổ chiến dịch, thành tiền.
3. **Xác định dữ liệu nào là ngoại sinh.** Thời điểm, ID, hạng thành viên từ provider.
4. **Ưu tiên truyền dữ liệu thuần vào domain.** Domain service chỉ áp dụng chính sách trên input đã được xác định.
5. **Định nghĩa port ở phía cần năng lực.** Application sở hữu `TimeSource`, `QuoteIdGenerator` và `CustomerTierReader` nếu nó là bên điều phối; domain sở hữu port khi bản thân chính sách thật sự cần abstraction miền.
6. **Tạo adapter và composition root.** Chỉ phía ngoài biết Clock thật, UUID generator, HTTP/SDK và JDBC.
7. **Thiết kế lỗi, độ mới và tính nhất quán.** Phân biệt không đủ điều kiện với không xác minh được, xác định TTL, transaction, uniqueness và retry.
8. **Test theo tầng.** Domain test input cố định; application test fake ports; adapter integration/contract test; kiểm tra import để ngăn phụ thuộc sai chiều.

Khi review, một dấu hiệu tích cực là có thể đọc toàn bộ `PromotionQuotePolicy` để hiểu chính sách mà **không biết provider tên gì, ứng dụng chạy lúc mấy giờ hay ID được cấp theo thuật toán nào**.

## 13. Bài tập tự đánh giá

### Bài tập A — Làm cho quyết định theo thời gian có thể kiểm thử

Một entity có method:

```java
public void activate() {
    if (Instant.now().isBefore(startDate)) {
        throw new IllegalStateException("Chưa đến ngày hiệu lực");
    }
    status = ACTIVE;
}
```

**Yêu cầu:** Đổi method để nhận `Instant now`. Chỉ ra nơi lấy `now` và viết test cho các mốc trước, bằng và sau `startDate`.

*Gợi ý:* Use case tiêm `TimeSource` hoặc `Clock`, lấy một mốc rồi gọi `entity.activate(now)`. Entity giữ quy tắc chuyển trạng thái, không biết đồng hồ thật.

### Bài tập B — Cấp định danh và xử lý retry

Client gọi `POST /orders` hai lần vì timeout ở lần đầu. Mỗi lần use case tạo một UUID khác.

**Yêu cầu:** Giải thích tại sao UUID unique không giải quyết việc tạo trùng đơn, rồi đề xuất `IdGenerator`, `idempotencyKey` và trách nhiệm của persistence adapter.

*Gợi ý:* Định danh entity, tính duy nhất storage và tính duy nhất của **một ý định nghiệp vụ** là ba vấn đề khác nhau. Có thể lưu idempotency key cùng kết quả trong transaction và trả lại kết quả cũ khi retry hợp lệ.

### Bài tập C — Mapping dữ liệu nhà cung cấp

Dịch vụ hạng thành viên chuyển mã `VIP` sang `PREMIUM` và thêm trạng thái `SUSPENDED`. Domain policy chỉ hiểu GOLD và STANDARD.

**Yêu cầu:** Xác định phần nào cần sửa, trường hợp nào phải báo lỗi, và câu hỏi nghiệp vụ nào cần làm rõ trước khi map `PREMIUM` sang GOLD.

*Gợi ý:* Kiểm tra hợp đồng provider tại adapter; xác minh ý nghĩa `PREMIUM` và `SUSPENDED` với bên nghiệp vụ. Không mặc định `SUSPENDED` thành STANDARD; cần định nghĩa chính sách rõ và test tích hợp.

### Bài tập D — Độ mới của dữ liệu và biên thời gian

Hạng GOLD hết hiệu lực tại `2026-12-10T09:05:00Z`. Use case chốt `now = 09:04:59Z`, nhưng database lưu xong lúc `09:05:02Z`.

**Yêu cầu:** Theo chính sách ví dụ, `PromotionQuotePolicy` trả thời điểm hết hạn nào? Báo giá có thể được dùng ở `09:05:02Z` không? Nếu nghiệp vụ cấm **phát hành** sau khi hạng hết hạn, cần bổ sung biện pháp gì?

*Gợi ý:* Domain policy giới hạn `expiresAtExclusive` ở `09:05:00Z`; báo giá không còn dùng được sau mốc đó. Nếu thời điểm commit phải nằm trước hết hạn, cần kiểm tra lại/cơ chế nhất quán tại transaction hoặc trước khi chấp nhận phát hành, chứ không chỉ dùng `now` cũ.

### Bài tập E — Phân tầng một dịch vụ thanh toán

Một `PaymentPolicy` gọi thẳng `StripeClient` để đọc tỷ giá, gọi `UUID.randomUUID()`, rồi quyết định có hoàn tiền không.

**Yêu cầu:** Vẽ lại chiều import và luồng chạy khi tách `ExchangeRateProvider`, `RefundIdGenerator` và `RefundPolicy`.

*Gợi ý:* Use case lấy tỷ giá qua port và cấp ID qua port; domain policy nhận `Money`, tỷ giá có đơn vị/hiệu lực và trạng thái hoàn tiền để quyết định; adapter hiện thực Stripe/ID/storage; composition root nối các hiện thực.

## 14. Ghi nhớ

**Thời gian, định danh và dữ liệu ngoài là những nguồn biến thiên cần được kiểm soát khi chúng ảnh hưởng đến quyết định nghiệp vụ.** Hãy tách việc **lấy** dữ liệu khỏi việc **diễn giải** nó: application/use case thường điều phối các port, adapter lấy và mapping từ môi trường, còn domain service/ entity ra quyết định trên những giá trị có ý nghĩa nghiệp vụ.

**Abstraction là công cụ, không phải mục tiêu tự thân.** Truyền `Instant`, `QuoteId` hay `CustomerTierSnapshot` trực tiếp vào chính sách thường đủ để có tính xác định và dễ test. Chỉ thêm port nơi thật sự có nhu cầu thay thế, giao tiếp qua ranh giới hoặc kiểm soát lỗi. Khi kết hợp Dependency Rule, composition root, unit test với fake và integration/contract test cho adapter, chính sách cốt lõi có thể giữ ổn định khi đồng hồ, công nghệ sinh ID, nguồn dữ liệu hay framework thay đổi.
