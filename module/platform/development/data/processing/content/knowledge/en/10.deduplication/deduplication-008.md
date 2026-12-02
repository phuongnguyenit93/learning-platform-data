# Bảo toàn thứ tự khi loại bỏ bản ghi trùng

> **Chương:** Khử trùng lặp  
> **Module:** `DATA_PROCESSING` — Thiết kế pipeline xử lý dữ liệu qua chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp bằng Java Collections và Stream API; phân biệt batch, streaming và xử lý phân tán, đồng thời giải quyết trạng thái, cửa sổ thời gian, điều tiết tải, lỗi và kiểm chứng kết quả.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phát biểu chính xác thế nào là **bản ghi trùng**, **thứ tự đầu vào**, **bản ghi được giữ** và **thứ tự đầu ra**.
2. Phân biệt ba chính sách: giữ **lần xuất hiện đầu**, giữ **lần xuất hiện cuối**, và dùng **giá trị cuối nhưng vị trí đầu**.
3. Chọn đúng Java Collections (`LinkedHashSet`, `LinkedHashMap`) hoặc Stream API `distinct()` cho loại trùng mà vẫn duy trì thứ tự đã cam kết.
4. Triển khai hàm khử trùng theo khóa nghiệp vụ bằng Java 17, kiểm chứng kết quả và những ca biên như trùng khóa nhưng khác payload.
5. Hiểu giới hạn của `HashSet`, `HashMap`, `unordered()`, parallel stream, và phép loại trùng trên từng lô độc lập.
6. Thiết kế trạng thái khử trùng trong batch, streaming và xử lý phân tán, với quy tắc thứ tự, checkpoint, TTL, dữ liệu trễ và đối soát rõ ràng.

## 2. Vì sao loại trùng còn phải quan tâm đến thứ tự?

Một nguồn sự kiện đơn hàng có thể phát lại bản ghi do retry, mất xác nhận hay đọc lại file. Cũng có thể có nhiều bản cập nhật hợp lệ của **cùng đơn hàng**. Hai tình huống đều tạo ra nhiều hàng cùng khóa, nhưng không nhất thiết được xử lý giống nhau.

Giả sử các bản cập nhật đến theo thứ tự nguồn:

| Vị trí nguồn | `orderId` | `status` | `amountVnd` |
|---:|---|---|---:|
| 1 | `o-01` | PAID | 100 |
| 2 | `o-02` | PAID | 80 |
| 3 | `o-01` | PAID | 130 |
| 4 | `o-03` | PENDING | 20 |
| 5 | `o-02` | PAID | 90 |

Với khóa trùng là `orderId`, kết quả có thể khác nhau tùy quy tắc:

| Chính sách | Bản ghi được giữ, theo thứ tự xuất | Diễn giải |
|---|---|---|
| **First wins** | `o-01@1:100` → `o-02@2:80` → `o-03@4:20` | Chọn lần xuất hiện đầu, giữ thứ tự các lần đầu |
| **Last wins, last-position order** | `o-01@3:130` → `o-03@4:20` → `o-02@5:90` | Chọn lần xuất hiện cuối, xuất theo vị trí cuối |
| **Last value, first-position order** | `o-01@3:130` → `o-02@5:90` → `o-03@4:20` | Giá trị được cập nhật từ lần cuối, nhưng các khóa nằm tại thứ tự xuất hiện đầu |

Ký hiệu `o-01@3:130` nghĩa là bản ghi của đơn `o-01` tại vị trí nguồn 3, số tiền 130. Ba hàng kết quả khác nhau đều chứa **ba khóa** nhưng không cùng giá trị hoặc cùng thứ tự.

Nếu giao diện hiển thị đơn theo lần xuất hiện đầu, `first-position order` có ý nghĩa. Nếu báo cáo muốn các bản cập nhật cuối xuất theo thời điểm cập nhật, `last-position order` phù hợp hơn. Nếu đây là **các sự kiện thanh toán độc lập**, tuyệt đối không gộp theo `orderId` khi nghiệp vụ cho phép nhiều giao dịch của một đơn; có thể cần `paymentId` hoặc `eventId`.

Vì thế, khử trùng đúng bắt đầu bằng **hợp đồng dữ liệu**, chứ không bắt đầu từ việc chọn `HashSet`.

## 3. Bốn quyết định trước khi viết code

### 3.1. Khóa nào xác định trùng?

Các khái niệm thường bị nhầm:

| Quy tắc trùng | Hai bản ghi được xem là trùng khi | Trường hợp sử dụng |
|---|---|---|
| Trùng toàn bộ bản ghi | Mọi trường tham gia `equals` đều bằng nhau | Loại bản sao dữ liệu không thay đổi |
| Trùng `eventId` | Cùng mã sự kiện | Chống xử lý lại **một sự kiện** khi nguồn gửi lặp |
| Trùng `paymentId` | Cùng mã giao dịch thanh toán | Tránh cộng lại cùng khoản thanh toán |
| Trùng `orderId` | Cùng đơn hàng | Chọn một đại diện hoặc phiên bản hiện tại của đơn |
| Trùng khóa tổng hợp | Cùng `(customerId, orderId)` hoặc bộ khóa được xác định | Khóa chỉ duy nhất trong một phạm vi |

Nếu nguồn chứa `(customerId=A, orderId=001)` và `(customerId=B, orderId=001)`, chỉ so `orderId` sẽ loại nhầm một bản ghi. Dùng một `record Key(String customerId, String orderId)` hoặc khóa có kiểu tương đương; không nối chuỗi tùy tiện khi các thành phần có thể chứa delimiter.

### 3.2. “Đầu” và “cuối” theo thứ tự nào?

**Encounter order** là thứ tự phần tử được gặp khi duyệt nguồn: trong `List` là thứ tự phần tử, trong một file thường là thứ tự dòng, trong một Kafka partition thường là offset tăng dần. Nó **không mặc nhiên bằng** `eventTime`, `ingestionTime` hoặc phiên bản nghiệp vụ.

Nếu không có thứ tự nguồn xác định, “giữ bản ghi đầu” không phải một phép chọn xác định. Ví dụ duyệt trực tiếp một `HashSet`/`HashMap` hay gom dữ liệu từ nhiều worker mà không có quy tắc hợp nhất thì không nên gán nhãn thứ tự xuất hiện đầu theo toàn hệ thống.

### 3.3. Giữ đại diện nào và đặt đại diện ở đâu?

Quyết định **chọn giá trị** (first/last/latest version) và **vị trí đầu ra** (theo lần đầu/lần cuối, theo thời gian hay theo khóa) là hai quyết định riêng. `LinkedHashMap.put(k, newValue)` cập nhật giá trị nhưng **không di chuyển vị trí khóa** trong chế độ thứ tự chèn mặc định. Khi cần di chuyển khóa đến vị trí lần xuất hiện cuối, phải xử lý riêng.

### 3.4. Phạm vi và thời gian tồn tại của trạng thái?

Khử trùng trong **một file**, **một ngày**, **một partition**, **một cửa sổ 5 phút** hay **toàn bộ lịch sử** là các hợp đồng khác nhau. Một `Set` chỉ biết các khóa đã thấy trong bộ nhớ hiện tại; khi job khởi động lại hoặc khi TTL xóa khóa, bản sao cũ có thể được chấp nhận trở lại.

## 4. Bảo toàn thứ tự với Java Collections

### `HashSet` và `HashMap` không cam kết thứ tự duyệt

`HashSet` và `HashMap` phục vụ tra cứu hiệu quả theo hash, nhưng **không bảo đảm thứ tự duyệt tương ứng với thứ tự chèn**. Không dùng `new ArrayList<>(hashSet)` hay `hashMap.values()` để đòi hỏi đầu ra theo thứ tự nguồn.

Tuy nhiên, vẫn có thể dùng `HashSet` **chỉ để kiểm tra membership** và thêm các bản ghi được giữ vào một `ArrayList` theo lúc đọc:

```java
Set<String> seen = new HashSet<>();
List<Order> kept = new ArrayList<>();
for (Order order : source) {
    if (seen.add(order.orderId())) {
        kept.add(order); // Chính List này giữ thứ tự lần đầu xuất hiện.
    }
}
```

Ở đây, kết quả có thứ tự nhờ **`List` được thêm tuần tự**, không nhờ `HashSet`. `seen.add(key)` trả `true` khi khóa chưa có và đã được thêm. Đoạn minh họa giả định `Order`, `source` có sẵn và được duyệt tuần tự; trong ví dụ Java hoàn chỉnh ở mục sau sẽ dùng kiểu bản ghi cụ thể.

### `LinkedHashSet`: duyệt theo thứ tự chèn, loại trùng theo `equals/hashCode`

`LinkedHashSet` bảo toàn thứ tự chèn của những phần tử duy nhất:

```java
List<String> rawIds = List.of("o-01", "o-02", "o-01", "o-03", "o-02");
List<String> firstIds = new ArrayList<>(new LinkedHashSet<>(rawIds));
System.out.println(firstIds); // [o-01, o-02, o-03]
```

Thêm lại phần tử trùng không làm nó chuyển về cuối trong `LinkedHashSet`. Vì vậy cấu trúc này phù hợp khi **chính phần tử cần giữ** là khóa, hoặc khi chỉ muốn danh sách ID duy nhất theo lần xuất hiện đầu.

Nếu đưa toàn bộ đối tượng vào `LinkedHashSet<Order>`, Java dùng `equals/hashCode` của `Order`. Với `record Order(String orderId, BigDecimal amount)`, hai đối tượng có cùng ID nhưng khác số tiền **không bằng nhau**. Khi mục tiêu là trùng theo một trường, nên lưu khóa trong `Set` hoặc sử dụng `Map<Key, Order>`.

### `LinkedHashMap`: vừa chọn bản ghi theo khóa vừa giữ thứ tự

`LinkedHashMap` ở chế độ thứ tự chèn mặc định cung cấp ba chính sách:

| Chính sách | Thao tác với mỗi khóa `k`, bản ghi `v` | Thứ tự khi duyệt `values()` |
|---|---|---|
| First wins | `putIfAbsent(k, v)` | Theo lần xuất hiện đầu |
| Last value, first-position order | `put(k, v)` | Theo lần xuất hiện đầu; giá trị là bản ghi cuối |
| Last wins, last-position order | `remove(k)` rồi `put(k, v)` | Theo lần xuất hiện cuối |

Những thao tác trên giả định **không nhận giá trị null** làm dữ liệu đại diện. `putIfAbsent` có thể thay giá trị `null` đang tồn tại, nên nên kiểm tra hợp đồng dữ liệu trước nếu muốn “first wins” tuyệt đối.

Không cấu hình `LinkedHashMap` với `accessOrder=true` cho các chính sách trên. Khi đó hoạt động `get` cũng có thể làm thay đổi thứ tự duyệt; rất dễ vô tình biến thứ tự đầu vào thành thứ tự truy cập.

## 5. Ví dụ Java 17 hoàn chỉnh: ba chính sách, ba kết quả

Chương trình sau dùng **một tập cập nhật có thứ tự xác định**, chọn đại diện theo `orderId` và in cả ba chính sách. Đầu vào nhỏ để dễ quan sát; thuật toán có thể đọc từng bản ghi từ file hay cursor thay vì giữ một `List` toàn bộ nguồn.

```java
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Objects;

public class StableDedupExample {
    enum Policy {
        FIRST_VALUE_FIRST_POSITION,
        LAST_VALUE_FIRST_POSITION,
        LAST_VALUE_LAST_POSITION
    }

    record OrderUpdate(
        long sourcePosition,
        String orderId,
        String status,
        BigDecimal amountVnd
    ) {}

    static List<OrderUpdate> dedup(
            Iterable<OrderUpdate> source, Policy policy) {
        Objects.requireNonNull(source, "source");
        Objects.requireNonNull(policy, "policy");

        // Mặc định: giữ thứ tự chèn của KEY.
        LinkedHashMap<String, OrderUpdate> chosen = new LinkedHashMap<>();

        for (OrderUpdate item : source) {
            Objects.requireNonNull(item, "item");
            if (item.orderId() == null || item.orderId().isBlank()
                    || item.status() == null || item.amountVnd() == null
                    || item.amountVnd().signum() < 0) {
                throw new IllegalArgumentException("INVALID_ORDER_UPDATE");
            }

            String key = item.orderId();
            switch (policy) {
                case FIRST_VALUE_FIRST_POSITION ->
                    chosen.putIfAbsent(key, item);

                case LAST_VALUE_FIRST_POSITION ->
                    chosen.put(key, item); // Thay value, key giữ chỗ ban đầu.

                case LAST_VALUE_LAST_POSITION -> {
                    chosen.remove(key);   // Bỏ vị trí trước của key.
                    chosen.put(key, item); // Chèn key lại ở cuối.
                }
            }
        }

        // values() duyệt theo thứ tự key đã được duy trì bởi LinkedHashMap.
        return List.copyOf(chosen.values());
    }

    static List<String> describe(List<OrderUpdate> rows) {
        return rows.stream()
            .map(r -> r.orderId() + "@" + r.sourcePosition()
                + ":" + r.amountVnd().toPlainString())
            .toList();
    }

    public static void main(String[] args) {
        List<OrderUpdate> input = List.of(
            new OrderUpdate(1, "o-01", "PAID", new BigDecimal("100")),
            new OrderUpdate(2, "o-02", "PAID", new BigDecimal("80")),
            new OrderUpdate(3, "o-01", "PAID", new BigDecimal("130")),
            new OrderUpdate(4, "o-03", "PENDING", new BigDecimal("20")),
            new OrderUpdate(5, "o-02", "PAID", new BigDecimal("90"))
        );

        List<OrderUpdate> first = dedup(
            input, Policy.FIRST_VALUE_FIRST_POSITION);
        List<OrderUpdate> lastInFirstOrder = dedup(
            input, Policy.LAST_VALUE_FIRST_POSITION);
        List<OrderUpdate> lastInLastOrder = dedup(
            input, Policy.LAST_VALUE_LAST_POSITION);

        System.out.println("First: " + describe(first));
        System.out.println("Last values, first order: "
            + describe(lastInFirstOrder));
        System.out.println("Last values, last order: "
            + describe(lastInLastOrder));
    }
}
```

Kết quả dự kiến:

```text
First: [o-01@1:100, o-02@2:80, o-03@4:20]
Last values, first order: [o-01@3:130, o-02@5:90, o-03@4:20]
Last values, last order: [o-01@3:130, o-03@4:20, o-02@5:90]
```

Các bản ghi `OrderUpdate` ở đây là **cập nhật của cùng đơn hàng**, không phải các sự kiện độc lập cần cộng tiền. Nếu áp dụng `first wins` hay `last wins` cho giao dịch thanh toán thực tế, trước hết phải xác định liệu một đơn có thể có nhiều khoản thanh toán. Quy tắc khử trùng theo `orderId` có thể làm mất doanh thu hợp lệ nếu chọn sai khóa.

### Vì sao `put` không biến “last wins” thành “last-position order”?

Sau lần đầu gặp `o-01` và `o-02`, thứ tự khóa là `[o-01, o-02]`. Cập nhật `o-01` bằng `put` chỉ thay giá trị của khóa đã tồn tại; khóa vẫn ở vị trí đầu. Muốn thứ tự phản ánh **lần xuất hiện cuối**, cần bỏ khóa khỏi vị trí hiện tại rồi chèn lại.

Nếu chỉ muốn giữ bản ghi **có phiên bản lớn nhất**, không được dùng “lần đến cuối” thay cho quy tắc version: một cập nhật cũ có thể đến muộn. Hợp đồng phải quy định so theo `version`, thời gian sự kiện, sequence trong khóa, và tie-break khi cùng version.

## 6. Java Stream API: `distinct()` và giới hạn của nó

Với một **ordered stream**, `Stream.distinct()` duy trì phần tử **xuất hiện đầu tiên** trong mỗi nhóm bằng nhau theo `equals`. Ví dụ:

```java
List<String> ids = List.of("o-01", "o-02", "o-01", "o-03", "o-02");
List<String> stable = ids.stream().distinct().toList();
System.out.println(stable); // [o-01, o-02, o-03]
```

Điều kiện **ordered stream** rất quan trọng: `List.stream()` có thứ tự encounter order, còn stream từ một nguồn không có thứ tự như `HashSet` không cam kết “lần đầu” theo nguồn ban đầu. `unordered()` cho phép từ bỏ ràng buộc thứ tự; `findAny()`, `Collectors.toSet()` và duyệt `HashMap` cũng không phù hợp để yêu cầu thứ tự xác định.

### `distinct()` dùng toàn bộ `equals/hashCode` của đối tượng

Giả sử:

```java
record PaymentEvent(String eventId, String status) {}
var events = List.of(
    new PaymentEvent("e-01", "PENDING"),
    new PaymentEvent("e-01", "PAID")
);
System.out.println(events.stream().distinct().count()); // 2
```

Hai `record` khác `status` nên `equals` trả `false`; `distinct()` **không** loại trùng theo riêng `eventId`. Nếu chỉ muốn ID đầu xuất hiện, có thể `map(PaymentEvent::eventId).distinct()`, nhưng sẽ mất thông tin các trường khác. Để giữ một bản ghi đại diện theo khóa nghiệp vụ, dùng `LinkedHashMap` hoặc một bộ chọn có hợp đồng rõ.

Một cách ngắn gọn bằng collector **trong luồng tuần tự có thứ tự**:

```java
LinkedHashMap<String, PaymentEvent> firstById =
    events.stream().collect(
        LinkedHashMap::new,
        (map, event) -> map.putIfAbsent(event.eventId(), event),
        LinkedHashMap::putAll
    );
List<PaymentEvent> firstEvents =
    new ArrayList<>(firstById.values());
```

Đây là ví dụ về một mutable reduction tuần tự, không phải lời khuyên dùng nguyên collector trên trong parallel stream. Khi chạy song song, cách chia phần tử, kết hợp các map và chính sách khi khóa trùng cần được thiết kế riêng để giữ ý nghĩa “first” của toàn nguồn; biểu thức gộp đơn giản có thể không chứng minh được điều đó cho mọi collector hay thay đổi triển khai.

### Parallel stream và `unordered()`

`distinct()` trên **ordered parallel stream** vẫn có bảo đảm ổn định theo encounter order của Stream API, nhưng có thể cần đồng bộ/buffer và tốn chi phí. Nếu thêm `unordered()`, không còn bảo đảm giữ đại diện đầu tiên. Một `HashSet` chia sẻ trong `filter(e -> seen.add(key))` cũng không an toàn khi chạy song song và có tác dụng phụ làm kết quả phụ thuộc lịch thực thi.

Vì vậy, đừng dùng `parallel()` hoặc `unordered()` chỉ để tăng tốc khi **điều kiện nghiệp vụ yêu cầu thứ tự đầu/ cuối**. Nếu muốn phân tán, cần định nghĩa khóa vị trí toàn cục và cách hợp nhất các đại diện.

## 7. Thứ tự “theo lần cuối” khác “giá trị mới nhất theo version”

Trong ví dụ `LinkedHashMap`, “last” nghĩa là **bản ghi đến sau trong nguồn đang duyệt**. Trong hệ thống phân tán, mạng có thể làm cập nhật cũ đến sau cập nhật mới:

| Vị trí nhận | `orderId` | `version` | `status` |
|---:|---|---:|---|
| 1 | `o-01` | 7 | PAID |
| 2 | `o-01` | 5 | PENDING |

Nếu dùng `put` theo thứ tự nhận, trạng thái cuối là `PENDING` (version 5), **sai** nếu yêu cầu giữ version lớn nhất. Khi chọn version lớn nhất, cần:

- So sánh `version` có ngữ nghĩa tăng dần và phạm vi duy nhất theo khóa.
- Xác định xử lý hai bản ghi có cùng version nhưng payload mâu thuẫn: báo xung đột hoặc dùng tie-break đã công bố.
- Chốt **thứ tự xuất** riêng: theo lần đầu nhận, theo version, theo thời điểm sự kiện hay theo vị trí cuối.
- Ghi trạng thái đã chọn và metadata version để replay, backfill hay retry vẫn cho cùng kết quả.

`last observed` và `latest logical version` chỉ tương đương khi nguồn bảo đảm sắp theo version và không có bản ghi đến muộn vượt quy tắc đó.

## 8. Dedupe phải đặt đúng vị trí trong pipeline

Một pipeline `DATA_PROCESSING` có thể gồm giải mã, chuẩn hóa, lọc, biến đổi, join, gom nhóm và tổng hợp. Vị trí khử trùng ảnh hưởng trực tiếp kết quả:

```mermaid
flowchart LR
    S[(Nguồn)] --> V["Giải mã / validate"]
    V --> N["Chuẩn hóa khóa"]
    N --> D["Khử trùng theo hợp đồng"]
    D --> F["Lọc nghiệp vụ"]
    F --> G["Join / groupBy / tổng hợp"]
    G --> O[(Sink kết quả)]
    V -->|Sai| Q[(Quarantine)]
    D --> A[(Bản ghi trùng / audit)]
```

### Chuẩn hóa khóa trước khi so trùng

Nếu `" C-01 "` và `"c-01"` biểu diễn cùng một khách hàng theo hợp đồng, cần `strip()`, `toLowerCase(Locale.ROOT)` hoặc quy tắc định danh được thống nhất **trước** khử trùng. Nhưng không được tự ý đổi kiểu chữ nếu `"A1"` và `"a1"` là hai khóa khác nhau. Cùng logic cũng áp dụng cho timezone, Unicode normalization và khóa ghép.

### Khử trùng trước hay sau lọc?

Giả sử với cùng `orderId`:

```text
1. o-01, PENDING
2. o-01, PAID
```

Nếu **giữ lần đầu theo `orderId` rồi lọc `PAID`**, ta không còn bản ghi nào. Nếu **lọc `PAID` trước rồi giữ lần đầu theo `orderId`**, ta giữ bản ghi thứ hai. Cả hai đều có lý khi mục tiêu khác nhau:

- “Chỉ nhận một sự kiện đầu tiên của mỗi đơn rồi phân loại trạng thái” → dedup trước filter.
- “Lấy sự kiện thanh toán thành công đầu tiên của mỗi đơn” → filter trước dedup, nếu hợp đồng cho phép và đơn chỉ có một khoản thanh toán cần tính.

Không hoán đổi `filter` và dedup có trạng thái chỉ vì một bước có thể giảm số dòng sớm hơn.

### Khử trùng trước tổng hợp khi bản sao làm tăng số liệu

Nếu một khoản thanh toán 100.000 VND xuất hiện hai lần do replay, việc cộng trực tiếp cả hai sẽ tạo 200.000 VND. Khi khóa dedup xác định đúng cùng **khoản thanh toán**, cần loại trùng trước `groupBy`/`sum`. Nhưng nếu cùng đơn có hai khoản thanh toán hợp lệ, dedup theo `orderId` sẽ làm mất tiền; nên dùng khóa giao dịch thanh toán hay cơ chế xác định bản ghi điều chỉnh.

### Khử trùng và join

Join một-nhiều có thể tạo nhiều bản ghi kết quả có cùng ID từ phía trái mà **không phải bản sao**. Khử trùng theo `orderId` sau join sẽ làm mất các dòng join hợp lệ. Cần chọn đúng đơn vị dữ liệu để dedup trước hoặc sau join, và xác định khóa gồm các thành phần nào.

## 9. Bộ nhớ và độ phức tạp

Với `N` bản ghi, `U` khóa duy nhất:

| Phương pháp | Thời gian kỳ vọng | Bộ nhớ phụ | Thứ tự đầu ra |
|---|---|---|---|
| `HashSet` + `ArrayList` (first wins) | Khoảng `O(N)` với hash phân bố tốt | `O(U)` cho khóa + danh sách kết quả | Theo lần đầu trong List |
| `LinkedHashSet` | Khoảng `O(N)` với hash phân bố tốt | `O(U)` | Theo lần đầu |
| `LinkedHashMap` + `putIfAbsent` | Khoảng `O(N)` trung bình | `O(U)` | Bản ghi đầu theo vị trí đầu |
| `LinkedHashMap` + `put` | Khoảng `O(N)` trung bình | `O(U)` | Bản ghi cuối theo vị trí đầu |
| `LinkedHashMap` + `remove/put` | Khoảng `O(N)` trung bình | `O(U)` | Bản ghi cuối theo vị trí cuối |
| `Stream.distinct()` trên ordered stream | Phụ thuộc triển khai và dữ liệu; thông thường dựa trên hash/state | Có thể tăng theo `U` | Giữ đại diện đầu theo `equals` |
| `sort(key, position)` + chọn đại diện | Thường `O(N log N)` | Có thể cần lưu/spill toàn nguồn | Có thể phục hồi thứ tự nguồn bằng sắp theo position |

Độ phức tạp của cấu trúc hash là **trung bình**, không phải bảo đảm thời gian tuyệt đối cho mọi phân bố khóa và mọi loại `hashCode`. `LinkedHashMap` cũng cần giữ các tham chiếu đến U bản ghi đại diện; với hàng trăm triệu khóa, nó có thể vượt RAM dù đọc nguồn theo dòng.

Nếu source đã nằm trong `List` N phần tử thì bộ nhớ cho toàn bộ nguồn vẫn là `O(N)`. Dùng `BufferedReader` hoặc `Files.lines` để đọc dần có thể giảm bộ nhớ **đọc**, nhưng vẫn phải quản lý bộ nhớ **trạng thái dedup** tăng theo số khóa.

### Tại sao chỉ dùng hash của payload không đủ?

Một giá trị hash có thể va chạm: hai bản ghi khác nhau có thể tạo cùng hash. `HashSet`/`HashMap` sử dụng cả `hashCode` và `equals` theo hợp đồng Java; không nên thay `equals` bằng việc so duy nhất `hashCode()`. Khi dùng hash fingerprint để tiết kiệm bộ nhớ, cần chính sách xử lý collision hoặc chấp nhận xác suất sai rõ ràng.

## 10. Đọc theo lô: tránh chỉ dedup bên trong từng batch

Giả sử nguồn 5 bản ghi ở mục 2 được chia hai lô:

```text
Batch 1: o-01@1, o-02@2, o-01@3
Batch 2: o-03@4, o-02@5
```

Nếu tạo `new LinkedHashSet/LinkedHashMap` **mỗi lô**, lô 2 không biết đã có `o-02` ở lô 1. Kết quả gộp hai lô vẫn chứa `o-02` trùng. Dùng lô để giới hạn bộ nhớ đọc là hợp lý, nhưng **phạm vi dedup** phải được duy trì xuyên các lô theo yêu cầu nghiệp vụ.

Một thiết kế batch lớn có thể:

1. Duyệt nguồn theo dòng/lô; duy trì `seenKeys` hoặc bảng trạng thái bền vững chung cho phạm vi job.
2. Chỉ ghi bản ghi đại diện sau khi xác định chắc chính sách: `first wins` có thể phát ngay khi thấy khóa đầu; `last wins` thường phải chờ kết thúc phạm vi, lưu kết quả tạm hoặc phát cập nhật có cơ chế thay thế.
3. Ghi checkpoint gồm ranh giới đọc cùng trạng thái dedup/sink phù hợp. Khi restart, không được đơn giản đánh mất `seenKeys` trong khi giữ nguyên dữ liệu đã ghi.
4. Đối soát số bản ghi đọc, lỗi, khóa mới, lần lặp và số đại diện cuối.

Nếu một job ghi bản ghi đầu vào sink rồi bị lỗi **trước khi xác nhận tiến độ**, replay có thể gửi lại cùng khóa. Sink cần hỗ trợ upsert/idempotency hoặc giao thức transaction/checkpoint thích hợp; việc dùng `LinkedHashSet` trong một lần chạy không bảo đảm exactly-once từ đầu đến cuối.

## 11. Streaming: trạng thái, TTL và dữ liệu đến trễ

Trong luồng sự kiện liên tục, nếu giữ mọi `eventId` từng thấy mãi mãi, tập `seen` có thể tăng không giới hạn. Một hệ thống streaming thường sử dụng **thời hạn ghi nhớ** (TTL hoặc window) hoặc một kho khóa bền vững có chính sách lưu giữ.

| Quy tắc | Trạng thái tối thiểu | Giới hạn và hệ quả |
|---|---|---|
| Dedupe mãi mãi theo `eventId` | Tập khóa đã thấy hoặc sink có khóa duy nhất | Tăng theo số khóa của toàn lịch sử |
| Dedupe trong 24 giờ | Khóa + mốc hết hạn | Bản sao đến sau 24 giờ có thể được nhận lại |
| Dedupe trong cửa sổ event time | Khóa + thông tin window/time | Cần watermark và quy tắc sự kiện đến trễ |
| Chọn version lớn nhất mỗi `orderId` | Version + bản ghi đại diện | Cần xử lý cập nhật, xóa và xung đột version |
| First wins theo từng partition | Khóa + đại diện đầu của partition | Không tự bảo đảm duy nhất trên các partition khác |

**TTL là một thay đổi ngữ nghĩa:** cùng một bản ghi có thể bị nhận là trùng lúc trạng thái còn tồn tại nhưng được chấp nhận khi trạng thái đã hết hạn. Vì vậy thời hạn TTL nên được liên kết với bảo đảm thời gian phát lại của source và yêu cầu nghiệp vụ, không chỉ chọn theo lượng RAM muốn tiết kiệm.

### “Đầu tiên” theo event time khác “nhận đầu tiên”

Nếu một sự kiện có `eventTime` sớm hơn nhưng đến muộn, **first by arrival** vẫn giữ bản ghi đã gặp trước. **First by event time** có thể cần chờ đến khi đủ ngưỡng thời gian/watermark, rồi chọn bản ghi có timestamp nhỏ nhất. Nếu đã phát kết quả và sau đó gặp bản ghi sớm hơn, sink có thể cần cập nhật/retract bản ghi cũ.

Để kết quả xác định, chỉ `eventTime` là chưa đủ khi hai sự kiện bằng timestamp. Cần tie-break ổn định như sequence, partition+offset (nếu phạm vi cho phép) hoặc ID có quy tắc so sánh nhất quán.

### Sliding window và trạng thái hết hạn

Nếu yêu cầu “một bản ghi cho mỗi khóa trong 10 phút gần nhất”, khi đại diện cũ rời cửa sổ, bản ghi đã bị loại trước đó **có thể trở thành đại diện hợp lệ**. Chỉ giữ một đại diện và xóa toàn bộ thông tin khác có thể không đủ để tính chính xác các cửa sổ trượt. Cần thiết kế state theo cách định nghĩa cửa sổ, thời điểm đóng và chính sách cập nhật kết quả.

## 12. Phân tán: thứ tự tổng thể không tự xuất hiện

Trong Kafka, thứ tự message thường được bảo đảm **trong từng partition**, không có encounter order tổng thể có ý nghĩa giữa nhiều partition nếu không bổ sung quy tắc. Khi các worker nhận phần dữ liệu khác nhau, mỗi worker có thể chọn “first wins” theo thứ tự cục bộ nhưng vẫn xuất hiện cùng một khóa ở các partition khác.

```mermaid
flowchart LR
    P1[(Partition A)] --> D1["Dedupe cục bộ"]
    P2[(Partition B)] --> D2["Dedupe cục bộ"]
    D1 --> M["Hợp nhất theo khóa + quy tắc thứ tự"]
    D2 --> M
    M --> O[(Sink kết quả duy nhất)]
```

Có hai hướng thường dùng:

- **Định tuyến cùng khóa về cùng nơi quản lý trạng thái:** phân vùng theo `eventId`/khóa nghiệp vụ, dùng state store và checkpoint phù hợp. Khi đã cố định thứ tự trong mỗi khóa, lựa chọn first/last có thể được quản lý tại một nơi. Tuy nhiên, thứ tự xuất của **các khóa khác nhau** vẫn cần quy tắc riêng.
- **Dedup cục bộ rồi hợp nhất toàn cục:** mỗi worker đưa ra đại diện cùng metadata thứ tự toàn cục, bước hợp nhất chọn đúng đại diện. Nếu cần output theo thứ tự nguồn, có thể phải sắp theo vị trí toàn cục đã được định nghĩa.

Để có thứ tự toàn cục **thật sự**, nguồn phải cung cấp sequence duy nhất có nghĩa trên toàn phạm vi hoặc hệ thống phải thiết kế cơ chế tuần tự hóa tương ứng. Ghép các offset của hai partition vào một chuỗi tùy tiện không tự tạo thứ tự thời gian nghiệp vụ. `eventTime` chỉ cung cấp một tiêu chí so sánh nếu hợp đồng giải quyết đồng thời và các trường hợp trùng timestamp.

Việc sắp xếp toàn cục có chi phí truyền dữ liệu và bộ nhớ/đĩa; trong hệ thống phân tán, chỉ yêu cầu **thứ tự trong từng khóa** thường khả thi hơn yêu cầu thứ tự toàn bộ bản ghi.

## 13. SQL: chọn đại diện và sắp lại theo vị trí nguồn

`SELECT DISTINCT` hay `GROUP BY` không tự bảo đảm thứ tự xuất. Nếu lưu dữ liệu trong bảng có một cột `source_sequence` **duy nhất và có thứ tự trong phạm vi job**, có thể chọn bản ghi đầu tiên theo `order_id` bằng cửa sổ:

```sql
WITH ranked AS (
    SELECT
        order_id,
        status,
        amount_vnd,
        source_sequence,
        ROW_NUMBER() OVER (
            PARTITION BY order_id
            ORDER BY source_sequence ASC
        ) AS rn
    FROM order_updates
)
SELECT
    order_id, status, amount_vnd, source_sequence
FROM ranked
WHERE rn = 1
ORDER BY source_sequence ASC;
```

Phép `ROW_NUMBER()` chọn **một đại diện** trong mỗi nhóm khóa; `ORDER BY source_sequence` ở truy vấn ngoài mới làm đầu ra theo thứ tự xuất hiện đầu. Nếu chọn **bản ghi cuối** và sắp theo lần cuối, thay thứ tự **bên trong** `ROW_NUMBER` thành `DESC` nhưng vẫn sắp `source_sequence ASC` ở ngoài.

Nếu `source_sequence` không duy nhất, thêm khóa phụ ổn định trong cả tiêu chí chọn và thứ tự đầu ra; nếu không, khi bằng sequence, đại diện có thể không xác định. Khi dữ liệu có nhiều snapshot hoặc nhiều phiên bản song song, phải xác định phạm vi job, tính nhất quán của snapshot và cách xử lý bản ghi mới trong lúc truy vấn.

Lưu ý rằng thứ tự tự nhiên của bảng quan hệ **không tồn tại như một cam kết trả kết quả** nếu truy vấn ngoài không có `ORDER BY`. Tránh dùng ID tự tăng làm timestamp nghiệp vụ khi hợp đồng nguồn không xác nhận mối quan hệ đó.

## 14. Kiểm chứng thứ tự và các bất biến

Một kết quả dedup cần được kiểm tra cả **danh tính bản ghi** lẫn **thứ tự bản ghi**. Đối với đầu vào đã được validate, các bất biến thường dùng:

| Bất biến | First wins | Last wins theo vị trí cuối |
|---|---|---|
| Mỗi khóa xuất nhiều nhất một lần | Có | Có |
| Số bản ghi đầu ra bằng số khóa phân biệt | Có | Có |
| Mỗi bản ghi kết quả xuất phát từ một bản ghi nguồn | Có | Có |
| Bản ghi giữ là lần đầu / lần cuối của khóa | Lần đầu | Lần cuối |
| Vị trí nguồn của kết quả tăng dần | Theo vị trí đầu | Theo vị trí cuối |
| Chạy dedup lần nữa với cùng chính sách | Kết quả giữ nguyên | Kết quả giữ nguyên |
| Hoán đổi thứ tự nguồn có thể đổi kết quả | Có | Có |

Với **last value, first-position order**, bản ghi mang vị trí **cuối** nhưng thứ tự đầu ra dựa trên vị trí **đầu**, nên không thể kiểm tra bằng cách đòi `sourcePosition` của các đại diện tăng dần. Phải kiểm tra một bản đồ `firstPositionByKey` độc lập với `lastRecordByKey`.

Một bộ ca kiểm thử tối thiểu:

| Trường hợp | Đầu vào | Điều cần xác minh |
|---|---|---|
| Nguồn rỗng | `[]` | Đầu ra rỗng |
| Không trùng | `[A, B, C]` | Giữ đủ A, B, C cùng thứ tự |
| Một khóa lặp nhiều lần | `[A1, A2, A3]` | First giữ A1; last giữ A3 |
| Nhiều khóa xen kẽ | `[A1, B1, A2, C1, B2]` | Ba thứ tự được mô tả ở mục 2 |
| Cùng ID khác payload | `[A(amount=100), A(amount=130)]` | Theo chính sách, hoặc báo xung đột nếu ID phải bất biến |
| ID thiếu/null | `[A, null]` | Từ chối rõ ràng, không âm thầm gộp các null |
| Khóa ghép | `[(x,1), (y,1), (x,1)]` | Không gộp nhầm `(x,1)` với `(y,1)` |
| Bản ghi trùng qua ranh giới batch | Cuối lô 1 = A, đầu lô 2 = A | Chỉ một đại diện trong toàn phạm vi |
| Bản ghi trễ | Version cũ đến sau | Chọn đúng khi hợp đồng là newest version |
| Replay sau checkpoint | Lặp cùng event/offset | Không tạo bản ghi đúp ở sink |
| Nhiều partition | Khóa trùng ở hai worker | Kết quả toàn cục theo quy tắc đã định |

Đối soát một bước dedup thuần túy có thể dùng:

\[
\text{validRecordsSeen}=\text{uniqueKeys}+\text{duplicateOccurrences}
\]

Ở đây `duplicateOccurrences` là **số lần xuất hiện vượt quá lần đầu** của mỗi khóa, không phải số khóa có trùng. Với đầu vào năm bản ghi, ba khóa duy nhất và hai lần xuất hiện thừa: `5 = 3 + 2`. Nếu có bản ghi lỗi validation, đếm chúng riêng: `recordsRead = recordsRejected + validRecordsSeen` theo ranh giới thống nhất.

Với chính sách last wins, cùng một số liệu khử trùng vẫn có thể đúng về **số lượng** nhưng sai về **thứ tự hoặc đại diện**. Do đó cần kiểm tra chuỗi `(key, sourcePosition, value)` của đầu ra, không chỉ so `Set` các khóa.

## 15. Các lỗi thường gặp và cách tránh

| Lỗi | Hệ quả | Cách sửa |
|---|---|---|
| Dùng `HashSet`/`HashMap.values()` như danh sách đầu ra | Thứ tự không được cam kết | Dùng `List` kết quả hoặc `LinkedHashSet/LinkedHashMap` theo hợp đồng |
| Gọi `distinct()` trên `record` với các trường khác nhau | Không loại trùng theo khóa nghiệp vụ | Chọn khóa rõ và dùng map/set để giữ đại diện |
| `put(k, lastValue)` nhưng kỳ vọng khóa chuyển về cuối | Output theo vị trí đầu, dù giá trị đã cập nhật | `remove` rồi `put` nếu yêu cầu vị trí lần cuối |
| Dùng `accessOrder=true` không chủ ý | `get` làm đổi thứ tự | Dùng insertion-order mặc định |
| Dedupe riêng mỗi lô, xóa `seen` sau mỗi batch | Khóa trùng giữa các lô lọt qua | Giữ state xuyên batch theo phạm vi yêu cầu |
| Dedupe theo `orderId` khi mỗi đơn có nhiều payment | Mất khoản thanh toán hợp lệ | Dùng `paymentId` hoặc quy tắc nghiệp vụ phù hợp |
| Dùng arrival-last thay newest-version | Cập nhật cũ đến trễ ghi đè cập nhật mới | So version/event time và tie-break |
| Dùng `unordered()/parallel` khi cần first-by-source | Đại diện hoặc thứ tự có thể thay đổi | Giữ ordered semantics hoặc thiết kế hợp nhất xác định |
| Quên TTL/state khi streaming | Hết bộ nhớ hoặc nhận trùng lại sau hết hạn | Xác định cửa sổ bảo đảm và state store phù hợp |
| Bỏ `ORDER BY` cuối trong SQL | Thứ tự output không được cam kết | Chọn đại diện bằng window rồi sắp ở truy vấn ngoài |

Nếu hai bản ghi có **cùng `eventId` nhưng payload khác nhau**, cần quyết định có xem đó là lỗi nguồn hay không. Trong một hợp đồng sự kiện bất biến, đây thường là xung đột cần điều tra; chọn bản ghi đầu hoặc cuối trong im lặng có thể che lỗi dữ liệu. Tương tự, nếu một event mang thao tác **xóa/hoàn tiền/cập nhật**, chỉ giữ bản ghi “gần nhất” không tự tạo ra trạng thái đúng nếu chưa mô hình hóa phép chuyển trạng thái.

## 16. Quy trình thiết kế dedup giữ thứ tự

1. **Định nghĩa đối tượng và khóa trùng:** event, payment, order version, hay khóa kết hợp; chốt chính sách `null`, chuẩn hóa, mối quan hệ với phép join.
2. **Định nghĩa thứ tự:** encounter order từ nguồn nào; có sequence/version toàn cục không; thứ tự theo lần đầu, lần cuối hay timestamp nghiệp vụ.
3. **Chọn đại diện:** first, last by arrival, max-version hoặc một quy tắc giải quyết xung đột khác; xác định trường hợp cùng khóa khác payload.
4. **Quyết định thứ tự đầu ra riêng:** insertion order của khóa, vị trí đại diện, thời gian hay comparator khác; viết ví dụ nhỏ có khóa xen kẽ.
5. **Chọn cấu trúc:** `LinkedHashSet` nếu phần tử chính là khóa; `LinkedHashMap` nếu giữ bản ghi theo khóa; state store nếu số khóa lớn hoặc cần khôi phục.
6. **Đặt đúng vị trí trong pipeline:** validate/normalize khóa trước; phân tích quan hệ với filter, join, groupBy, aggregate, routing và audit.
7. **Chốt phạm vi dedup:** theo file/job/partition/window hay toàn lịch sử, TTL và bảo đảm phát lại; đồng bộ tiến độ đọc với ghi sink khi có retry.
8. **Kiểm chứng và đo:** so tập khóa, đại diện, thứ tự, số lần trùng, lỗi, memory/state size, thời gian xử lý, dữ liệu đến trễ và kết quả replay.

Đầu ra thiết kế nên gồm bảng khóa và đại diện, sơ đồ luồng hợp lệ/lỗi/trùng, quy tắc thứ tự, phạm vi trạng thái, bộ ví dụ có cập nhật xen kẽ và các bất biến kiểm chứng.

## 17. Bài tập vận dụng

**Bài 1 — Phân biệt ba chính sách.** Với nguồn `[A@1:10, B@2:20, A@3:30, C@4:40, B@5:50]`, hãy viết kết quả của first wins, last wins theo vị trí cuối và last value theo vị trí đầu. Sau đó sửa input để mỗi khóa chỉ xuất hiện một lần và giải thích vì sao cả ba chính sách đều cho cùng kết quả.

**Bài 2 — Kiểm thử Java.** Mở rộng `StableDedupExample` để tạo 100.000 bản ghi có nhiều khóa trùng, đổi thứ tự input rồi chạy cả ba policy. Viết phép đối chiếu độc lập dựa trên vị trí đầu/cuối của từng khóa; đếm số khóa duy nhất, số bản ghi trùng và xác nhận các bất biến ở mục 14.

**Bài 3 — Dữ liệu thanh toán.** Nguồn có `orderId`, `paymentId`, `eventId`, trạng thái và số tiền. Một đơn có thể thanh toán hai đợt, mỗi message có thể được phát lại. Hãy xác định khóa để chống cộng tiền trùng mà không làm mất hai khoản thanh toán hợp lệ. Thiết kế luồng xử lý khi cùng `eventId` xuất hiện hai payload mâu thuẫn.

**Bài 4 — Batch, checkpoint và replay.** Job đọc file theo lô 1.000 dòng. Một mã khách hàng xuất hiện ở cuối lô thứ nhất và đầu lô thứ ba. Thiết kế cách giữ trạng thái dedup xuyên lô, ghi sink và lưu checkpoint để sau restart không chấp nhận lại bản ghi đã xử lý. Nêu điều gì xảy ra nếu sink đã ghi nhưng checkpoint chưa hoàn tất.

**Bài 5 — Streaming và phân tán.** Hai partition cùng gửi cập nhật của `orderId=o-01`, version 8 và version 7 theo thứ tự đến ngược. Hãy chọn chính sách đại diện, tie-break, nơi lưu state và cách xử lý late event. Nếu yêu cầu xuất **thứ tự toàn cục**, bạn cần thêm metadata hoặc ràng buộc nguồn nào?

**Bài 6 — SQL.** Viết truy vấn dùng `ROW_NUMBER()` để giữ lần xuất hiện cuối theo `source_sequence` và sắp đầu ra theo vị trí lần cuối. Sau đó giải thích vì sao `SELECT DISTINCT order_id, status, amount_vnd` không thực hiện đúng cùng yêu cầu.

### Ghi nhớ

Loại bỏ bản ghi trùng **không tự động bảo toàn thứ tự**. Hãy phân biệt khóa trùng, bản ghi đại diện và thứ tự xuất trước khi chọn thuật toán. Với dữ liệu tuần tự, `LinkedHashSet` và `LinkedHashMap` giúp giữ thứ tự rõ ràng; `Stream.distinct()` giữ đại diện đầu theo `equals` khi stream có encounter order. Trong batch, streaming và xử lý phân tán, kết quả còn phụ thuộc phạm vi state, thứ tự nguồn, version, dữ liệu đến muộn và cách khôi phục sau lỗi.
