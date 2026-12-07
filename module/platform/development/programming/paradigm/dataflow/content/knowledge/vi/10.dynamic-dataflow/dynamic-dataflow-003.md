# Sự hiện diện hoặc vắng mặt của token

## Mục tiêu học tập

Sau bài này, người học có thể:

- Giải thích vai trò của **sự hiện diện (presence)** và **vắng mặt (absence)** của token trong mô hình dynamic dataflow.
- Phân biệt token vắng mặt đã được xác nhận với channel đang rỗng, dữ liệu chưa đến, giá trị `null` và tín hiệu kết thúc luồng.
- Mô tả cách điều kiện hiện diện kích hoạt actor, điều khiển nhánh và tạo đầu ra tùy chọn.
- Thiết kế quy tắc xử lý khi một hoặc nhiều đầu vào vắng mặt: chờ, bỏ qua, phát kết quả mặc định, phát kết quả từng phần hoặc báo lỗi.
- Phân tích cách tag/epoch, join, timeout và watermark giúp xác định sự vắng mặt trong luồng bất đồng bộ.
- Hiện thực ví dụ Java biểu diễn trạng thái pending/present/absent/error và tránh nhầm lẫn giữa “chưa biết” với “không có”.
- Nhận diện các vấn đề về tiến triển, buffer, backpressure, replay và tính xác định khi dữ liệu xuất hiện không đồng đều.

Trong **Dataflow Programming**, token là đơn vị dữ liệu được truyền giữa các actor qua channel. Với luồng động, không phải mọi nhánh đều phát token cho mọi đầu vào: một actor có thể phát kết quả khi điều kiện đúng, bỏ qua một phần tử khi điều kiện sai hoặc chỉ phát khi có sự kiện mới. Vì vậy, **sự hiện diện hoặc vắng mặt của token có thể mang ý nghĩa điều khiển** chứ không chỉ biểu diễn giá trị dữ liệu.

Ví dụ, một pipeline giám sát chỉ phát cảnh báo khi nhiệt độ vượt ngưỡng. Nếu nhiệt độ bình thường, nhánh cảnh báo không phát token. Nhưng “không phát cảnh báo” có thể mang nhiều ý nghĩa: đã kiểm tra và xác nhận không cần cảnh báo, cảm biến chưa gửi dữ liệu, cảm biến bị lỗi, hoặc luồng đã kết thúc. Nếu không phân biệt những trạng thái này, operator downstream có thể chờ vô hạn hoặc đưa ra quyết định sai.

## 1. Token hiện diện và token vắng mặt

Ở mức đơn giản, một token hiện diện mang một giá trị:

\[
Present(v)
\]

Một token vắng mặt biểu thị rằng **tại ngữ cảnh tính toán đang xét, không có giá trị hợp lệ được phát ra**:

\[
Absent
\]

Ngữ cảnh tính toán có thể là một lượt yêu cầu, một tick logic, một iteration, một cửa sổ hoặc một khóa dữ liệu. Absence chỉ có ý nghĩa khi biết **đang nói về ngữ cảnh nào**.

### 1.1. Ví dụ: nhánh cảnh báo tùy điều kiện

Một nguồn phát mẫu nhiệt độ. Actor `Threshold` chỉ phát token khi nhiệt độ từ 80 độ trở lên:

```mermaid
flowchart LR
    SOURCE["Temperature sample"] --> CHECK{"temperature >= 80?"}
    CHECK -->|"Có"| ALERT["Present(Alert)"]
    CHECK -->|"Không"| ABSENT["Absent trong tick hiện tại"]
    ALERT --> SINK["Alert sink"]
```

Với chuỗi đầu vào:

```text
Tick 1: 65  -> không có token cảnh báo
Tick 2: 82  -> Present(Alert(82))
Tick 3: 77  -> không có token cảnh báo
Tick 4: 91  -> Present(Alert(91))
```

Luồng cảnh báo có thể chỉ chứa hai token ở tick 2 và tick 4. Đây là **luồng thưa (sparse stream)**. Không phát token ở tick 1 không nhất thiết là lỗi; đó có thể là kết quả đúng của phép lọc.

Tuy nhiên, nếu một actor downstream cần biết **mỗi tick** có cảnh báo hay không, chỉ gửi các cảnh báo hiện diện là chưa đủ. Nó cần thêm thông tin để biết tick 1 và tick 3 đã được đánh giá và không có cảnh báo, thay vì vẫn đang chờ kết quả.

### 1.2. Absence có phạm vi

Một trạng thái `Absent` luôn cần được hiểu trong một phạm vi cụ thể:

| Phạm vi | Ý nghĩa của absence | Ví dụ |
| --- | --- | --- |
| Một request | Request đã hoàn tất đánh giá nhưng không tạo giá trị ở nhánh này | Không có cảnh báo cho `R-101` |
| Một tick logic | Trong tick này, tín hiệu không xuất hiện | Cảm biến không có mẫu ở tick 12 |
| Một iteration | Vòng lặp này không phát kết quả | Điều kiện dừng làm nhánh cập nhật không phát token |
| Một cửa sổ | Cửa sổ đã đóng nhưng không có sự kiện phù hợp | Không có giao dịch trong phút 10:00 |
| Một khóa | Đã xác nhận không có bản ghi tương ứng trong snapshot/version được xét | Không có hồ sơ của `customer-17` trong batch đã chốt |

Không nên dùng một `Absent` không có tag, key hoặc thời điểm nếu downstream cần biết absence thuộc lượt nào.

## 2. Phân biệt absence với những trạng thái dễ nhầm

Đây là phần quan trọng nhất khi thiết kế luồng động. **Không có token trong queue tại thời điểm hiện tại không đồng nghĩa với token vắng mặt trong ngữ nghĩa dữ liệu.**

| Trạng thái | Ý nghĩa | Có thể xuất hiện dữ liệu sau đó không? |
| --- | --- | --- |
| **Present(value)** | Đã có token mang giá trị | Không áp dụng cho cùng một slot đã được chốt; có thể có token khác ở slot khác |
| **Absent** | Đã xác định slot/ngữ cảnh này không có giá trị | Không, nếu slot đã được chốt theo hợp đồng |
| **Pending / unknown** | Chưa biết có token hay không; dữ liệu có thể đang trên đường đến | Có |
| **Null value** | Có token, nhưng payload của token là `null` nếu giao thức cho phép | Giá trị đã hiện diện; `null` là nội dung chứ không phải thiếu token |
| **End-of-stream** | Nguồn đã kết thúc, không phát token mới trong tương lai trên luồng đó | Không, theo hợp đồng kết thúc |
| **Error** | Không thể xác định kết quả do lỗi xử lý/nguồn | Có thể có retry hoặc phục hồi nếu chính sách cho phép |

Ví dụ, một queue rỗng lúc 10:00:00 có thể chỉ có nghĩa producer chưa phát phần tử tiếp theo. Nếu consumer kết luận `Absent` ngay tại thời điểm đó, nó có thể bỏ qua một token đến lúc 10:00:01. Đây là lỗi suy luận từ **trạng thái vận chuyển tạm thời** sang **ý nghĩa dữ liệu**.

### 2.1. Queue rỗng không phải absence

```mermaid
flowchart LR
    P["Producer"] --> Q["FIFO channel"]
    Q --> C["Consumer"]
    Q --> STATE{"Queue đang rỗng?"}
    STATE -->|"Đúng"| WAIT["Pending: chờ token"]
    STATE -->|"Sai"| READ["Đọc token"]
```

Nếu producer vẫn hoạt động, queue rỗng chỉ cho biết **chưa có dữ liệu sẵn sàng để đọc**. Consumer cần chờ, nhận tín hiệu điều khiển hoặc áp dụng timeout; không thể tự suy ra rằng producer đã quyết định không phát dữ liệu.

### 2.2. Null là giá trị, absence là không có giá trị

Giả sử một token biểu diễn trường `middleName` của hồ sơ:

```text
Present("An")  -> Có token, tên đệm là An
Present(null)   -> Có token, payload null (nếu schema cho phép)
Absent          -> Slot tên đệm đã được xác nhận không có giá trị
Pending         -> Chưa nhận được thông tin tên đệm
```

Trong Java, nhiều API stream không cho phép phát `null` như một phần tử. Dù vậy, mô hình dữ liệu vẫn nên phân biệt `null` trong domain với absence hoặc pending bằng kiểu dữ liệu tường minh, thay vì dựa vào quy ước ngầm.

### 2.3. End-of-stream không phải token absent cuối cùng

`End-of-stream` (EOS) là tín hiệu điều khiển về **vòng đời của cả luồng**: producer đã kết thúc. `Absent` chỉ nói về một slot/ngữ cảnh cụ thể. Ví dụ một luồng sự kiện có thể không phát cảnh báo ở nhiều tick nhưng vẫn hoạt động; đến khi source đóng, nó mới phát completion.

Nếu gộp EOS với absence, downstream có thể nghĩ chỉ một tick không có dữ liệu đồng nghĩa nguồn đã kết thúc, rồi ngừng nhận những sự kiện sau đó.

## 3. Sự hiện diện điều khiển việc kích hoạt actor

Trong dataflow động, actor có thể có quy tắc firing khác nhau. Một số actor chỉ cần một token; một số cần đủ mọi đầu vào; một số được kích hoạt bởi sự hiện diện của tín hiệu điều khiển.

### 3.1. Strict join: phải có mọi đầu vào

Actor `Combine` cần `Price` và `Risk`. Nó chỉ firing khi cả hai token đã có và cùng tag:

```mermaid
flowchart LR
    PRICE["Price(token R-1)"] --> J["Strict join"]
    RISK["Risk(token R-1)"] --> J
    J --> OUT["Decision(R-1)"]
```

Nếu `Risk(R-1)` vắng mặt đã được xác nhận, strict join không thể tạo `Decision` theo hợp đồng “cần cả hai giá trị”. Hệ thống phải có nhánh xử lý absence, ví dụ phát trạng thái `INCOMPLETE`, dùng fallback đã được chấp thuận hoặc kết thúc request bằng kết quả không đủ dữ liệu.

### 3.2. Presence-aware actor: nhận biết cả present và absent

Một actor có thể chờ đến khi **mọi đầu vào đã được phân giải**. Mỗi slot có một trong các trạng thái `Present`, `Absent`, `Error`; khi chưa nhận đủ thông tin thì vẫn `Pending`.

```mermaid
flowchart TD
    A["Slot A"] --> J["Presence-aware join"]
    B["Slot B"] --> J
    J --> CHECK{"Mọi slot đã resolved?"}
    CHECK -->|"Chưa"| WAIT["Chờ / Pending"]
    CHECK -->|"Rồi"| ROUTE{"Có đủ giá trị?"}
    ROUTE -->|"Có"| VALUE["Tính kết quả"]
    ROUTE -->|"Không"| PARTIAL["Absent policy"]
```

Ví dụ, `Price` hiện diện nhưng `Coupon` absent. Một actor presence-aware có thể tính giá không dùng coupon, vì nó đã biết coupon không tồn tại trong request này. Nếu coupon chỉ đang pending, nó phải chờ vì coupon có thể vẫn đến.

### 3.3. Event-driven actor: firing khi có sự kiện

Một actor có thể firing mỗi khi một trong các cổng nhận token, chẳng hạn `Merge` hoặc một bộ xử lý sự kiện độc lập. Trong trường hợp này, nó không nhất thiết chờ mọi cổng. Điều này phù hợp với luồng sự kiện thưa, nhưng nếu kết quả cần kết hợp các nguồn, actor phải giữ state và correlation key để ghép đúng.

### 3.4. Guarded firing và nhánh điều kiện

Một actor có thể chỉ firing khi token điều khiển thỏa guard:

\[
fire = present(control) \land guard(control.value)
\]

Ví dụ, token `Approved(orderId)` kích hoạt bước gửi xác nhận; token `Rejected(orderId)` kích hoạt bước hoàn tiền. Nếu không có token điều khiển vì quyết định chưa hoàn tất, hai nhánh đều chưa được kích hoạt. Nếu quyết định đã hoàn tất nhưng không phát nhánh nào, đó có thể là lỗi của hợp đồng hoặc một trạng thái `Absent` cần xử lý.

## 4. Chính sách khi token vắng mặt

Không có một hành vi mặc định phù hợp cho mọi operator. Chính sách phụ thuộc ý nghĩa nghiệp vụ và khả năng chờ dữ liệu.

| Chính sách | Hành vi | Khi phù hợp |
| --- | --- | --- |
| **Wait** | Giữ trạng thái pending đến khi có token hoặc tín hiệu giải quyết | Dữ liệu có thể đến trễ và chưa có deadline |
| **Skip / no output** | Không phát đầu ra cho slot absent | Phép lọc, nhánh chỉ phát khi guard đúng |
| **Default** | Dùng giá trị mặc định đã định nghĩa | Thiếu trường có default hợp lệ trong nghiệp vụ |
| **Partial result** | Phát kết quả kèm cờ thiếu dữ liệu | Dashboard hoặc quyết định tạm thời được phép |
| **Fallback** | Chuyển sang nguồn hoặc cách tính thay thế | Dịch vụ dự phòng, nguồn dữ liệu phụ |
| **Error / reject** | Kết thúc xử lý bằng lỗi rõ ràng | Thiếu dữ liệu bắt buộc hoặc vi phạm schema |
| **Compensate** | Kích hoạt hành động bù cho bước đã thực hiện | Workflow nhiều side effect |

### 4.1. Skip khác với phát token chứa absence

Hai cách sau có ngữ nghĩa khác nhau:

```text
Filter:
  input -> nếu điều kiện đúng: phát Present(value)
          nếu sai: không phát token

Presence-aware transform:
  input -> phát Present(value) hoặc Absent(reason) cho từng tick
```

Ở cách thứ nhất, luồng đầu ra thưa; downstream không nhận bất kỳ token nào cho các phần tử bị lọc. Ở cách thứ hai, downstream nhận một kết quả đã phân giải cho từng ngữ cảnh, bao gồm cả absence. Cách thứ hai hữu ích khi cần biết một slot đã được đánh giá xong, nhưng tạo thêm token/metadata và yêu cầu quản lý tag.

### 4.2. Default phải được định nghĩa theo domain

Giả sử hệ thống tính phí giao hàng:

- `Present(0)` có nghĩa phí đã được tính và bằng 0.
- `Absent` có thể có nghĩa không áp dụng phí giao hàng cho loại đơn này.
- `Pending` có nghĩa dịch vụ vận chuyển chưa trả kết quả.
- `Error` có nghĩa không thể tính phí do lỗi dịch vụ.

Không nên biến mọi trạng thái thành `0`. Nếu `Pending` được chuyển thành `0`, đơn hàng có thể được báo giá thấp sai. Nếu `Error` bị xem là `Absent`, hệ thống sẽ che giấu lỗi vận hành.

## 5. Tag và thời điểm xác nhận absence

Trong luồng động, token thường mang `requestId`, `key`, `iteration`, `epoch` hoặc `windowId`. Absence cũng phải gắn với cùng ngữ cảnh để downstream không suy luận nhầm.

Ví dụ với mỗi tick giám sát:

```text
(device-7, tick=10, Present(temperature=82))
(device-7, tick=11, Absent(reason="no sample in tick"))
(device-7, tick=12, Present(temperature=77))
```

Nếu tick 11 chỉ đơn giản không có token đến channel, consumer chưa thể biết đó là absence đã xác nhận hay dữ liệu bị trễ. Một tín hiệu `TickClosed(device-7, 11)` hoặc watermark có thể cho phép chốt rằng tick 11 không còn mẫu hợp lệ theo chính sách.

### 5.1. Presence/absence theo logical tick

Một mô hình đồng bộ có thể định nghĩa tại mỗi logical tick, một tín hiệu hoặc hiện diện hoặc vắng mặt. Khi tick đã đóng, actor có thể sử dụng absence như một giá trị điều khiển. Đây là ngữ nghĩa khác với queue bất đồng bộ chỉ báo “hiện tại chưa có phần tử”.

```mermaid
sequenceDiagram
    participant S as Sensor source
    participant T as Tick coordinator
    participant A as Alert actor
    S->>T: Sample(tick=20, value=84)
    T->>A: Present(84, tick=20)
    S-->>T: Không có sample cho tick=21
    T->>A: TickClosed(21)
    Note over A: Slot tick=21 được chốt Absent
```

Trong một triển khai thực tế, coordinator cần biết điều kiện đóng tick: nguồn đã xác nhận hoàn tất, watermark đã vượt ngưỡng hoặc deadline đã đến. Nếu chỉ dựa vào im lặng trong một khoảng ngắn, một thông điệp chậm có thể bị coi nhầm là absence.

### 5.2. Event time và watermark

Với stream phân tán, event có thể đến trễ hoặc sai thứ tự. Watermark biểu diễn tiến độ event-time theo quy ước của runtime. Khi watermark vượt qua ranh giới cửa sổ, engine có thể quyết định cửa sổ đủ điều kiện phát kết quả hoặc chốt absence cho một khóa/cửa sổ theo chính sách.

Watermark không phải bằng chứng tuyệt đối rằng không còn sự kiện cũ hơn. Một event đến sau watermark có thể được:

- Đưa vào late-data stream.
- Dùng để phát correction/retraction cho kết quả trước đó.
- Bỏ theo chính sách được công bố.
- Chuyển sang nhánh lỗi hoặc lưu để xử lý thủ công.

Vì vậy, absence được suy ra từ watermark luôn gắn với **mức trễ được chấp nhận** và chính sách late data.

### 5.3. Timeout không đồng nghĩa absence nghiệp vụ

Timeout chỉ cho biết hệ thống đã đợi quá thời hạn. Nó không tự chứng minh dữ liệu không tồn tại. Ví dụ, API tra cứu khách hàng không trả lời trong 2 giây có thể do mạng chậm; không được mặc nhiên coi khách hàng không có hồ sơ.

Có thể biểu diễn riêng:

```text
Pending -> chưa có câu trả lời
Timeout -> hết thời gian chờ
Absent  -> đã xác nhận không có bản ghi theo hợp đồng
Error   -> không thể xác định do lỗi
```

Một chính sách có thể chuyển `Timeout` thành kết quả `Unknown` hoặc `Error`; chỉ chuyển thành `Absent` khi nghiệp vụ chấp nhận timeout như một bằng chứng đủ mạnh và điều đó được nêu rõ trong hợp đồng.

## 6. Kết hợp nhiều đầu vào khi một nhánh có thể vắng mặt

Xét một quyết định đơn hàng cần `Price` và `Coupon`:

```mermaid
flowchart LR
    ORDER["Order"] --> PRICE["Price service"]
    ORDER --> COUPON["Coupon lookup"]
    PRICE --> JOIN["Presence-aware combine"]
    COUPON --> JOIN
    JOIN --> RESULT["Final quote"]
```

Có ba trường hợp:

1. `Price=Present`, `Coupon=Present`: tính giá có áp dụng coupon.
2. `Price=Present`, `Coupon=Absent`: tính giá không có coupon, nếu absence đã được xác nhận.
3. `Price=Present`, `Coupon=Pending`: chờ, vì coupon có thể vẫn đến.

Nếu `Price=Absent` trong khi giá là bắt buộc, kết quả có thể là `Rejected` thay vì một giá mặc định.

### 6.1. Truth table cho hai đầu vào

Giả sử operator cần cả hai slot được phân giải; nếu một slot absent thì phát `NoResult`, nếu một slot error thì phát lỗi:

| A | B | Kết quả của operator |
| --- | --- | --- |
| Pending | Present | Pending |
| Present | Pending | Pending |
| Pending | Absent | Pending |
| Present | Present | Tính kết quả |
| Present | Absent | NoResult hoặc fallback theo hợp đồng |
| Absent | Present | NoResult hoặc fallback theo hợp đồng |
| Absent | Absent | NoResult |
| Error | Present | Error |
| Present | Error | Error |

Một số operator có thể **short-circuit**: nếu A đã absent và hợp đồng nói rằng thiếu A chắc chắn không tạo kết quả, nó có thể kết thúc mà không đợi B. Nhưng nếu cần báo cáo trạng thái đầy đủ của mọi nhánh, nó phải tiếp tục thu thập B hoặc nhận tín hiệu kết thúc. Quyết định này ảnh hưởng thời gian giữ state và tài nguyên.

### 6.2. Không ghép absence từ hai lượt khác nhau

Nếu `Price(R-1)` hiện diện và `Coupon(R-2)` vắng mặt, không thể kết luận `R-1` không có coupon. Mỗi slot phải được ghép theo cùng `requestId`/`orderVersion`/`tick`. Tag là phần của hợp đồng dữ liệu, không chỉ metadata để log.

## 7. Java 17: biểu diễn Pending, Present, Absent và Error

Không nên dùng một `Optional<T>` duy nhất để biểu diễn mọi trạng thái của luồng bất đồng bộ. `Optional.empty()` có thể phù hợp cho **kết quả đã hoàn tất nhưng không có giá trị**, nhưng nó không nói rõ dữ liệu đang pending, đã kết thúc, hay lỗi. Ví dụ sau dùng kiểu dữ liệu tường minh cho từng slot của một request.

```java
import java.util.Objects;

public class PresenceDataflowDemo {
    sealed interface PriceSlot permits PricePending, PricePresent,
            PriceAbsent, PriceFailed {}
    record PricePending() implements PriceSlot {}
    record PricePresent(long cents) implements PriceSlot {}
    record PriceAbsent(String reason) implements PriceSlot {}
    record PriceFailed(String message) implements PriceSlot {}

    sealed interface CouponSlot permits CouponPending, CouponPresent,
            CouponAbsent, CouponFailed {}
    record CouponPending() implements CouponSlot {}
    record CouponPresent(long discountCents) implements CouponSlot {}
    record CouponAbsent(String reason) implements CouponSlot {}
    record CouponFailed(String message) implements CouponSlot {}

    sealed interface Outcome permits Waiting, Quote, NoQuote, Rejected {}
    record Waiting() implements Outcome {}
    record Quote(long finalCents) implements Outcome {}
    record NoQuote(String reason) implements Outcome {}
    record Rejected(String reason) implements Outcome {}

    static Outcome combine(PriceSlot price, CouponSlot coupon) {
        if (price instanceof PricePending || coupon instanceof CouponPending) {
            return new Waiting();
        }
        if (price instanceof PriceFailed failed) {
            return new Rejected("Price: " + failed.message());
        }
        if (coupon instanceof CouponFailed failed) {
            return new Rejected("Coupon: " + failed.message());
        }
        if (price instanceof PriceAbsent absent) {
            return new NoQuote("Missing required price: " + absent.reason());
        }
        if (coupon instanceof CouponAbsent) {
            // Coupon absence is an accepted, resolved state: no discount.
            return new Quote(((PricePresent) price).cents());
        }

        long amount = ((PricePresent) price).cents();
        long discount = ((CouponPresent) coupon).discountCents();
        if (discount < 0 || discount > amount) {
            return new Rejected("Invalid coupon discount");
        }
        return new Quote(Math.subtractExact(amount, discount));
    }

    public static void main(String[] args) {
        Outcome pending = combine(
            new PricePresent(125_000), new CouponPending());
        Outcome absent = combine(
            new PricePresent(125_000), new CouponAbsent("no matching coupon"));
        Outcome present = combine(
            new PricePresent(125_000), new CouponPresent(15_000));

        System.out.println(pending); // Waiting[]
        System.out.println(absent);  // Quote[finalCents=125000]
        System.out.println(present); // Quote[finalCents=110000]
    }
}
```

Chạy với JDK 17 trở lên:

```bash
javac PresenceDataflowDemo.java
java PresenceDataflowDemo
```

Ví dụ cho thấy `CouponPending` và `CouponAbsent` dẫn đến kết quả khác nhau: pending khiến operator chờ, còn absence đã được xác nhận cho phép tính giá không giảm. `PriceAbsent` bị từ chối vì giá là đầu vào bắt buộc.

**Giới hạn:** đây là hàm quyết định cho các slot của một request đã có tag ở bên ngoài. Nó không tự quản lý queue, timeout, watermark, retry hoặc vòng đời request. Runtime phải bảo đảm không gọi `combine` với hai slot thuộc hai request khác nhau và phải giải phóng state sau khi request hoàn tất.

## 8. Presence/absence và các operator luồng động

### 8.1. Filter: bỏ token khi guard sai

`Filter` phát token chỉ khi predicate đúng:

\[
filter(x)=\begin{cases}Present(x),& predicate(x)=true\\NoOutput,& predicate(x)=false\end{cases}
\]

Ví dụ:

```java
static boolean isHighTemperature(int celsius) {
    return celsius >= 80;
}
```

Filter thường không phát một token `Absent` cho mỗi phần tử bị loại. Do đó số token đầu ra có thể ít hơn đầu vào và downstream không thể suy ra số phần tử đã bị bỏ nếu không có counter hoặc tín hiệu khác.

### 8.2. Switch/route: presence ở nhánh được chọn

Một actor có thể phát token đến đúng một nhánh theo guard:

```mermaid
flowchart TD
    IN["Order"] --> CHECK{"amount > limit?"}
    CHECK -->|"Có"| REVIEW["Present tại nhánh Review"]
    CHECK -->|"Không"| AUTO["Present tại nhánh AutoApprove"]
    REVIEW --> R["Manual review"]
    AUTO --> A["Auto approve"]
```

Nhánh không được chọn không nhận token cho lượt đó. Nếu downstream cần biết nhánh nào đã được chọn, có thể phát một token điều khiển chứa route/decision hoặc một completion marker, thay vì để các nhánh khác chờ vô thời hạn.

### 8.3. Merge: nhận token từ nhánh đang hoạt động

`Merge` chuyển tiếp token từ bất kỳ nhánh nào phát. Nó không yêu cầu token ở mọi nhánh. Nếu một nhánh im lặng, merge vẫn có thể chuyển token từ nhánh còn lại. Thứ tự output giữa các nhánh có thể phụ thuộc lịch và thời điểm đến.

### 8.4. Optional input và default

Một actor có thể khai báo đầu vào tùy chọn. Khi slot đã được xác nhận absent, actor dùng giá trị mặc định theo hợp đồng:

```text
basePrice = Present(100000)
coupon    = Absent

finalPrice = basePrice - 0
```

Đầu vào optional không có nghĩa **không bao giờ phải chờ**. Nếu coupon có thể đến muộn, actor cần tín hiệu chốt absence, deadline hoặc watermark trước khi áp dụng default.

## 9. Tính xác định và lựa chọn theo sự hiện diện

Một process có thể vẫn xác định nếu quy tắc presence/absence được xác định từ token đầu vào và ngữ cảnh. Ví dụ:

```text
Nếu Present(temperature >= 80) -> phát Alert
Nếu Present(temperature < 80)  -> phát NoAlert
Nếu Absent(tick đã đóng)        -> phát SensorMissing
```

Với cùng chuỗi token/tag và cùng quy tắc, process tạo cùng chuỗi output. Nhưng nếu process kiểm tra **kênh nào hiện đang có dữ liệu** rồi chọn nhánh theo thứ tự đến, kết quả có thể phụ thuộc lịch.

### 9.1. Không đồng nhất “đến trước” với “hiện diện đúng ngữ nghĩa”

Giả sử hai nguồn A và B cùng cung cấp tín hiệu cho tick `T-10`:

```text
A(T-10) đến lúc 10:00:00.010
B(T-10) đến lúc 10:00:00.200
```

Nếu actor coi B absent ngay lúc 10:00:00.050 vì chưa thấy token, nó có thể phát kết quả thiếu B. Khi B đến sau, hệ thống phải sửa kết quả hoặc bỏ token. Một cách đúng hơn là giữ B ở trạng thái pending cho đến khi nhận được completion signal, watermark hoặc timeout theo hợp đồng.

### 9.2. Lịch chạy có thể đổi, ngữ nghĩa slot không đổi

Trong dynamic dataflow, hai request có thể chạy xen kẽ:

```text
R-1: Price Present, Coupon Pending -> chờ
R-2: Price Present, Coupon Absent  -> phát Quote
R-1: Coupon Present               -> phát Quote
```

Việc `R-2` hoàn tất trước `R-1` không làm thay đổi kết quả logic của từng request nếu tag và slot được giữ riêng. Nếu join dùng một biến `latestCoupon` dùng chung mà không khóa theo request, hai lượt có thể trộn dữ liệu và kết quả phụ thuộc lịch.

## 10. Bộ đệm, backpressure và vòng đời slot absent

Absence đã được xác nhận có thể giúp giải phóng state chờ, nhưng chỉ khi runtime biết **slot nào đã hoàn tất**. Nếu một join lưu pending state cho hàng triệu request và không có completion signal, timeout hoặc watermark, bộ nhớ có thể tăng không giới hạn.

Các biện pháp:

- Giới hạn số request/slot đang chờ.
- Dùng timeout phù hợp cho request có deadline.
- Dùng watermark hoặc close marker cho cửa sổ/partition.
- Phân biệt lỗi nguồn với absence hợp lệ.
- Giải phóng token và state sau khi phát kết quả hoặc chốt lỗi.
- Áp dụng backpressure khi downstream không xử lý kịp các slot đã resolved.
- Theo dõi số slot `Pending`, `Present`, `Absent`, `Error` và tuổi slot pending.

**Backpressure không tự tạo ra absence.** Nó điều tiết tốc độ phát/nhận. Khi publisher không phát vì demand bằng 0, consumer không được kết luận rằng dữ liệu cho slot hiện tại là absent; publisher có thể chỉ đang chờ demand.

### 10.1. Timeout, watermark và close marker

| Cơ chế | Có thể xác nhận điều gì? | Giới hạn |
| --- | --- | --- |
| Timeout | Đã chờ quá thời gian quy định | Không chứng minh dữ liệu không tồn tại |
| Watermark | Tiến độ event-time đã vượt mốc theo chính sách | Event rất trễ vẫn có thể xuất hiện |
| Close marker | Producer/partition xác nhận kết thúc phạm vi | Phải tin cậy và gắn đúng tag/partition |
| Explicit Absent token | Slot cụ thể được xác nhận không có giá trị | Cần đảm bảo marker không bị mất hoặc đến sai phiên |
| End-of-stream | Cả stream không còn phát token mới | Không đồng nghĩa mọi key/window đã có kết quả nếu state chưa được đóng đúng |

## 11. Kiểm thử và quan sát

Các kiểm thử nên tập trung vào sự khác biệt giữa **chưa đến** và **đã xác nhận không có**:

1. **Pending kéo dài:** không có token tạm thời; operator không được phát absence sớm.
2. **Absence tường minh:** nhận marker absent cho đúng tag; operator áp dụng chính sách đã định.
3. **Token đến trễ:** token present đến trước/sau deadline hoặc watermark; kiểm tra late-data policy.
4. **Nhánh điều kiện:** guard đúng chỉ phát nhánh được chọn; nhánh còn lại được đóng hoặc không bị join bắt buộc chờ.
5. **Null payload:** nếu schema cho phép null, kiểm tra null không bị hiểu nhầm thành không có token.
6. **End-of-stream:** nguồn kết thúc được xử lý riêng với slot absent.
7. **Error và retry:** lỗi nguồn không bị biến thành absence hợp lệ; retry không tạo side effect trùng.
8. **Tag isolation:** absence của request A không ảnh hưởng request B đang chạy đồng thời.
9. **State cleanup:** sau khi slot được chốt, pending state được giải phóng và không nhận token cũ vào lượt mới.

Các metric hữu ích:

| Metric | Ý nghĩa |
| --- | --- |
| `tokens_present_total` | Số token giá trị được phát |
| `slots_absent_total` | Số slot được xác nhận absent |
| `slots_pending` | Số slot chưa được phân giải |
| `slot_resolution_latency` | Thời gian từ lúc mở slot đến lúc present/absent/error |
| `late_tokens_total` | Token đến sau khi slot/cửa sổ đã chốt |
| `join_unmatched_slots` | Số slot đang đợi đầu vào tương ứng |
| `default_applied_total` | Số lần dùng giá trị mặc định |
| `branch_skipped_total` | Số lần nhánh không được kích hoạt |

Đây là tên metric minh họa. Tránh dùng từng `requestId` hoặc `deviceId` duy nhất làm label nếu cardinality có thể tăng không giới hạn; ID cụ thể nên được ghi ở log/trace.

## 12. Bài tập thực hành

### Bài 1: phân biệt trạng thái

Một consumer đọc channel lúc 10:00:00 nhưng queue đang rỗng. Producer vẫn hoạt động và phát token lúc 10:00:01.

1. Trạng thái lúc 10:00:00 là `Absent` hay `Pending`?
2. Điều gì cần xảy ra để consumer có thể kết luận slot của tick đã absent?
3. Vì sao timeout không nhất thiết chứng minh bản ghi không tồn tại?

### Bài 2: chọn chính sách absence

Một đơn hàng có `Price` bắt buộc và `Coupon` tùy chọn. `Price` đã có; `Coupon` lookup trả về một trong ba trạng thái: pending, absent, error.

Hãy mô tả hành vi hợp lý của actor kết hợp cho từng trạng thái. Vì sao không nên dùng `0` làm giá trị thay thế cho mọi trạng thái?

### Bài 3: presence theo tick

Nguồn cảm biến phát:

```text
tick 1: Present(70)
tick 2: không có token
tick 3: Present(85)
```

Nếu hệ thống cần tạo một trạng thái cho mỗi tick, hãy đề xuất một giao thức để phân biệt tick 2 absent với pending. Vai trò của tick-close marker hoặc watermark là gì?

### Bài 4: join nhiều request

Hai request `R-1`, `R-2` chạy xen kẽ. `Price(R-1)` present, `Coupon(R-2)` absent, `Coupon(R-1)` present và `Price(R-2)` present.

1. Vì sao không thể dùng một biến `couponAbsent` chung cho hai request?
2. Tag hoặc key nào cần được giữ trong state join?
3. Trạng thái của mỗi request được phân giải như thế nào?

### Bài 5: phân biệt operator

Cho một luồng nhiệt độ. Yêu cầu:

1. Chỉ phát phần tử khi nhiệt độ từ 80 trở lên.
2. Với mỗi tick, phát rõ `Alert` hoặc `NoAlert`.
3. Chờ hai nguồn đều được chốt present/absent rồi mới tạo một snapshot.

Hãy chọn giữa `filter`, presence-aware transform và join; giải thích khác biệt về số token và điều kiện kích hoạt.

### Đáp án tham khảo

- **Bài 1:** Lúc 10:00:00 là `Pending`: queue rỗng chỉ nói chưa có token sẵn sàng. Consumer chỉ chốt absent khi nhận marker đóng tick, watermark vượt mốc hoặc giao thức nguồn xác nhận slot đã hoàn tất. Timeout là giới hạn chờ, không phải bằng chứng dữ liệu không tồn tại.
- **Bài 2:** `Pending` thì chờ; `Absent` đã xác nhận thì tính giá không giảm coupon; `Error` thì báo lỗi hoặc dùng fallback được nghiệp vụ cho phép. Giá trị `0` có thể là một coupon giảm 0 hợp lệ, nhưng không thể biểu diễn đồng thời pending, absence và lỗi.
- **Bài 3:** Nguồn/coordinator phát `TickClosed(2)` hoặc watermark cho biết tick 2 đã hoàn tất trong giới hạn trễ; consumer khi đó tạo `Absent(tick=2)`. Trước marker, slot vẫn pending. Watermark xác định tiến độ event-time theo chính sách chứ không bảo đảm không có event cực trễ.
- **Bài 4:** Biến chung có thể làm absence của R-2 ảnh hưởng R-1. State join cần key như `(requestId, version)` và lưu slot Price/Coupon riêng cho từng key. R-1 ghép hai giá trị present; R-2 ghép Price present với Coupon absent rồi áp dụng quy tắc không giảm.
- **Bài 5:** (1) `filter` tạo luồng thưa và bỏ token khi guard sai; (2) presence-aware transform phát một trạng thái present/absent cho từng tick; (3) join chờ slot của cả hai nguồn đã được phân giải theo cùng tick/tag rồi mới phát snapshot.

## Tổng kết

Trong dynamic dataflow, **sự hiện diện hoặc vắng mặt của token có thể điều khiển việc actor firing và nhánh xử lý**. Điều quan trọng là phân biệt absence đã được xác nhận với pending, null, error và end-of-stream. Một queue rỗng chỉ cho biết chưa có dữ liệu sẵn sàng; muốn kết luận một slot không có token cần tag/ngữ cảnh cùng tín hiệu chốt như completion marker, watermark hoặc hợp đồng nguồn. Khi ghép nhiều đầu vào, mỗi slot phải được phân giải đúng request/tick/epoch và áp dụng chính sách wait, skip, default, partial result hoặc error rõ ràng. Những quy tắc đó giúp luồng động xử lý dữ liệu thưa, nhánh điều kiện và đầu vào không đồng đều mà không nhầm lẫn dữ liệu chưa đến với dữ liệu thực sự vắng mặt.
