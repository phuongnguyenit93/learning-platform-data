# Sử dụng Set hoặc Map để theo dõi khóa đã gặp

Trong một pipeline **DATA_PROCESSING**, một sự kiện có thể xuất hiện nhiều lần vì nguồn gửi lại, kết nối bị ngắt, consumer khởi động lại từ checkpoint cũ, batch được chạy lại hoặc dữ liệu được hợp nhất từ nhiều nguồn. Nếu mỗi lần đọc đều ghi thêm một giao dịch, doanh thu, số lượng hay số lần cảnh báo có thể bị **đếm trùng**. Cách xử lý nền tảng là lưu **khóa của những bản ghi đã gặp**, rồi dùng khóa đó quyết định bản ghi mới nên được tiếp nhận, bỏ qua hay chuyển sang nhánh kiểm tra.

Bài thuộc chương **Khử trùng lặp** này tập trung vào hai cấu trúc trong Java Collections: **`Set<K>`** để biết một khóa đã xuất hiện hay chưa và **`Map<K,V>`** để vừa ghi nhớ khóa vừa lưu thông tin về bản ghi/phiên bản cần giữ. Chúng liên hệ trực tiếp với Stream API, các bước chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp; khi mở rộng sang batch, streaming và xử lý phân tán, cần bổ sung giới hạn trạng thái, thứ tự đến, checkpoint, xử lý lỗi và kiểm chứng kết quả.

## 1. Trước khi dùng Set hoặc Map: “trùng” nghĩa là gì?

Không tồn tại một khái niệm trùng lặp đúng cho mọi dữ liệu. Một số khả năng:

| Loại trùng lặp | Khóa hoặc tiêu chí | Ví dụ | Hành động thường gặp |
|---|---|---|---|
| **Cùng một sự kiện được gửi lại** | `source + eventId` ổn định | Broker phát lại `payment-123` | Bỏ qua bản phát lại sau khi đã xử lý an toàn |
| **Cùng bản ghi trong một snapshot** | Khóa dòng hoặc tổ hợp trường nghiệp vụ | File CSV có hai dòng cùng `invoiceId` | Giữ một, báo lỗi hoặc đối soát tùy hợp đồng |
| **Nhiều phiên bản của một thực thể** | `customerId` và `version` | Khách hàng được cập nhật lần 2 | Chọn phiên bản đúng theo quy tắc, không xem mọi bản cập nhật là trùng |
| **Hai bản ghi có nội dung bằng nhau** | Nội dung đã chuẩn hóa hoặc fingerprint | Hai đơn cùng giá trị 100 | **Chưa đủ** để kết luận cùng một đơn |
| **Trùng sau khi tách dữ liệu** | Khóa cha và ID phần tử con | Một đơn có nhiều dòng sản phẩm | Chống phát lại từng dòng, không xóa các dòng hợp lệ |
| **Trùng trong một cửa sổ** | `(windowId, eventKey)` | Một sự kiện gửi hai lần trong cửa sổ 1 phút | Loại trùng theo phạm vi thời gian đã định |

Cần trả lời ít nhất bốn câu hỏi trước khi triển khai:

1. **Khóa nào đại diện cho sự đồng nhất?** Dùng `eventId`, khóa nghiệp vụ, ID bản ghi con, hay khóa tổng hợp?
2. **Phạm vi kiểm tra là gì?** Trong một trang dữ liệu, một batch, mỗi ngày, từng cửa sổ, một partition hay toàn bộ hệ thống?
3. **Giữ bản nào khi hai khóa bằng nhau?** Bản đến đầu tiên, bản mới nhất theo phiên bản, bản có thời điểm nghiệp vụ lớn nhất, hay báo lỗi vì nội dung mâu thuẫn?
4. **Đã gặp nghĩa là đã xử lý an toàn chưa?** Đã đọc vào bộ nhớ, đã biến đổi, đã ghi sink, hay đã commit cùng checkpoint?

**Phân biệt hai nghiệp vụ:** *deduplication* loại bản sao của **cùng một sự kiện**; *latest-state selection* chọn **trạng thái gần nhất của cùng một thực thể**. Chúng đều có thể dùng `Map` nhưng không được áp dụng cùng một chính sách giữ bản.

## 2. Ví dụ: trùng sự kiện khác với cập nhật đơn hàng

Giả sử dữ liệu đầu vào đến theo thứ tự dưới đây:

| Lượt | source | eventId | orderId | version | amount | Nhận xét |
|---:|---|---|---|---:|---:|---|
| 1 | A | evt-001 | O10 | 1 | 100 | Sự kiện hợp lệ đầu tiên |
| 2 | A | evt-001 | O10 | 1 | 100 | **Phát lại giống hệt** lượt 1 |
| 3 | A | evt-002 | O10 | 2 | 120 | **Sự kiện cập nhật mới**, phải giữ |
| 4 | A | evt-003 | O11 | 1 | 200 | Sự kiện của đơn khác |
| 5 | B | evt-001 | O20 | 1 | 50 | Trùng ID thô nhưng **khác source**, có thể hợp lệ |
| 6 | A | evt-001 | O10 | 1 | 999 | **Cùng event key nhưng nội dung khác**, cần điều tra |

Nếu hợp đồng xác định khóa sự kiện là `(source, eventId)`:

- Có **4 khóa khác nhau**.
- Lượt 2 là **1 bản phát lại giống hệt**.
- Lượt 6 là **1 trường hợp xung đột dữ liệu**: cùng khóa nhưng payload khác.
- Lượt 3 **không phải bản sao** của lượt 1 dù cùng `orderId` vì đó là sự kiện/phiên bản khác.

Nếu chỉ dùng `orderId` trong một `Set`, hệ thống sẽ bỏ mất cập nhật ở lượt 3. Nếu chỉ dùng `eventId`, hệ thống sẽ coi sự kiện của nguồn B ở lượt 5 là bản sao của nguồn A. Khóa phải phản ánh hợp đồng dữ liệu thực tế; ví dụ này **giả định namespace event ID chỉ duy nhất bên trong mỗi source**.

### Bất biến đối soát

Nếu mỗi bản ghi đầu vào thuộc đúng một trong bốn nhóm: hợp lệ mới, phát lại giống hệt, xung đột khóa hoặc dữ liệu không hợp lệ:

```text
input_count
  = unique_count
  + identical_duplicate_count
  + conflicting_duplicate_count
  + invalid_count

6 = 4 + 1 + 1 + 0
```

Đối soát này chỉ đúng nếu pipeline có nhánh phân loại rõ ràng. Một phép `filter` chỉ giữ bản ghi đầu tiên mà không lưu reason có thể cho đúng số dòng cuối nhưng **che giấu** tình trạng khóa trùng mang hai nội dung khác nhau.

## 3. Cơ chế hoạt động của Set

`Set<K>` đại diện cho tập các khóa không trùng theo quy tắc bình đẳng của cấu trúc. Với `HashSet`, thao tác quan trọng nhất là:

```java
Set<String> seen = new HashSet<>();

boolean first = seen.add("evt-001");   // true: khóa chưa có
boolean again = seen.add("evt-001");   // false: khóa đã có
```

Giá trị trả về của `add` giúp kết hợp hai việc **kiểm tra và thêm khóa** trong một lời gọi, thuận tiện cho xử lý tuần tự. Với `HashSet` bình thường, đây **không phải thao tác an toàn giữa nhiều thread**; cần chọn cấu trúc đồng thời nếu nhiều thread thật sự cùng cập nhật.

### Các Set phổ biến

| Cấu trúc | Điều kiện nhận diện “trùng” | Tính chất | Khi nào phù hợp |
|---|---|---|---|
| `HashSet<K>` | `equals/hashCode` | Không cam kết thứ tự duyệt; `add/contains` thường O(1) trung bình | Kiểm tra khóa đã gặp, không cần duyệt theo thứ tự |
| `LinkedHashSet<K>` | `equals/hashCode` | Giữ thứ tự chèn khi duyệt | Cần tập khóa duy nhất và thứ tự gặp đầu tiên |
| `TreeSet<K>` | `Comparator` hoặc `Comparable` | Khóa được sắp thứ tự; thao tác thường O(log N) | Cần duyệt có thứ tự, với comparator được định nghĩa chặt |
| `ConcurrentHashMap.newKeySet()` | `equals/hashCode` | Hỗ trợ thêm/kiểm tra an toàn giữa nhiều thread | Nhiều thread cần một tập khóa dùng chung trong **một tiến trình** |

Độ phức tạp phụ thuộc việc triển khai và phân bố hash; `HashSet` không có thời gian O(1) tuyệt đối trong mọi trường hợp. `TreeSet` đặc biệt cần chú ý: nếu comparator trả `0` cho hai khóa khác nhau theo `equals` (ví dụ bỏ qua hoa–thường), tập có thể **coi chúng là một khóa**. Đó có thể là điều mong muốn, nhưng phải được ghi rõ trong hợp đồng khử trùng lặp.

### Tính đúng của khóa Java

Với `HashSet` và `HashMap`:

- Nếu `a.equals(b)` là `true` thì **bắt buộc** `a.hashCode() == b.hashCode()`.
- Khóa nên là giá trị **bất biến** trong suốt thời gian nằm trong Set/Map. Nếu sửa một trường tham gia hash sau khi thêm, `contains` có thể không tìm được khóa.
- `HashSet` cho phép tối đa một phần tử `null`. Điều này là khả năng kỹ thuật, **không** phải chính sách tốt cho event ID bắt buộc. `ConcurrentHashMap` không cho khóa/giá trị `null`.
- Với composite key, Java `record` thường giúp có `equals`/`hashCode` theo các thành phần một cách nhất quán.

Ví dụ khóa kết hợp tên nguồn và ID:

```java
record EventKey(String source, String eventId) {}

EventKey a = new EventKey("A", "evt-001");
EventKey b = new EventKey("A", "evt-001");
EventKey c = new EventKey("B", "evt-001");

System.out.println(a.equals(b)); // true
System.out.println(a.equals(c)); // false
```

Khóa được chuẩn hóa theo quy tắc nào cũng cần xác định trước. Chẳng hạn `" abc "` và `"abc"` có cùng ID hay không? `"ABC"` và `"abc"` có phân biệt chữ hoa không? **Không** mặc định `trim`, chuyển chữ thường hoặc bỏ dấu khi ID do nguồn cung cấp có ý nghĩa phân biệt.

## 4. Java 17: dùng HashSet giữ lần xuất hiện đầu tiên

Đây là ví dụ chạy độc lập với Java 17. Nó dùng khóa `(source,eventId)`, giữ nguyên thứ tự bản ghi đầu vào đã được chấp nhận, tính số lần trùng khóa và không tự biến cập nhật theo `orderId` thành bản sao.

```java
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Objects;
import java.util.Set;

public final class DeduplicateWithSet {
    record Event(
            String source,
            String eventId,
            String orderId,
            int version,
            long amountCents) {
        Event {
            Objects.requireNonNull(source, "source");
            Objects.requireNonNull(eventId, "eventId");
            Objects.requireNonNull(orderId, "orderId");
            if (source.isBlank() || eventId.isBlank() || orderId.isBlank()) {
                throw new IllegalArgumentException("IDs must be nonblank");
            }
        }
    }

    record EventKey(String source, String eventId) {}

    record Result(List<Event> unique, int duplicateKeyCount) {}

    static Result keepFirst(List<Event> input) {
        Set<EventKey> seen = new HashSet<>();
        List<Event> output = new ArrayList<>();
        int duplicateCount = 0;

        for (Event event : input) {
            EventKey key = new EventKey(event.source(), event.eventId());
            if (seen.add(key)) {
                output.add(event);
            } else {
                duplicateCount++;
            }
        }
        return new Result(List.copyOf(output), duplicateCount);
    }

    public static void main(String[] args) {
        List<Event> input = List.of(
                new Event("A", "evt-001", "O10", 1, 100),
                new Event("A", "evt-001", "O10", 1, 100),
                new Event("A", "evt-002", "O10", 2, 120),
                new Event("A", "evt-003", "O11", 1, 200),
                new Event("B", "evt-001", "O20", 1, 50),
                new Event("A", "evt-001", "O10", 1, 999)
        );

        Result result = keepFirst(input);
        System.out.println("Input: " + input.size());
        System.out.println("Unique: " + result.unique().size());
        System.out.println("Repeated keys: " + result.duplicateKeyCount());
        result.unique().forEach(System.out::println);
    }
}
```

Kết quả đếm:

```text
Input: 6
Unique: 4
Repeated keys: 2
```

Ở đây `duplicateKeyCount=2` bao gồm **cả** bản sao giống hệt và bản ghi **xung đột** có cùng khóa nhưng số tiền khác. `Set` chỉ lưu “khóa đã gặp”, không lưu payload để đối chiếu. Vì vậy ví dụ phù hợp khi nguồn đảm bảo rằng **một event ID không thể đổi nội dung**, hoặc đã có bước phát hiện xung đột trước đó.

Nếu nguồn có thể gửi hai nội dung khác nhau với cùng khóa, phải chọn cơ chế giám sát/chặn xung đột; dùng `Map` thường hợp lý hơn.

**Thứ tự đầu ra** ở ví dụ do vòng lặp tuần tự và `ArrayList`, không phải do `HashSet` có thứ tự. Không dựa vào thứ tự duyệt trực tiếp của `HashSet`.

## 5. Khi nào dùng Map thay cho Set?

`Map<K,V>` lưu khóa cùng **giá trị đại diện**. Nó trả lời nhiều câu hỏi hơn “đã thấy chưa?”:

- Bản ghi trước đó có **payload giống** hay khác?
- Bản nào là **phiên bản mới nhất**?
- Khóa xuất hiện **bao nhiêu lần**?
- Bản ghi được gặp ở **thời điểm nào** để phục vụ TTL?
- Đã xử lý đến **stage hoặc checkpoint** nào?
- Cần giữ trạng thái gì để quyết định replay?

| Nhu cầu | Cấu trúc tham khảo | Ghi chú |
|---|---|---|
| Chỉ biết đã gặp khóa | `Set<EventKey>` | Gọn về mô hình, không giữ payload |
| Giữ sự kiện đầu tiên | `LinkedHashMap<EventKey,Event>` | Giữ thứ tự chèn và bản ghi gốc |
| Chọn bản mới nhất theo version | `Map<EntityKey,VersionedValue>` | Phải có quy tắc xử lý bằng phiên bản/xung đột |
| Đếm số lần xuất hiện | `Map<Key,Long>` | Phân biệt số lần đến và số sự kiện duy nhất |
| Lưu hạn hết trạng thái | `Map<Key,ExpiryMetadata>` | Cần cơ chế dọn và điều kiện TTL |
| Chia sẻ trong nhiều thread | `ConcurrentHashMap<K,V>` | Chỉ bảo vệ trạng thái trong một JVM; không thay thế transaction đầu ra |

Lưu payload toàn bộ trong Map tiêu thụ nhiều bộ nhớ hơn chỉ giữ khóa. Nếu chỉ cần phát hiện xung đột, có thể lưu fingerprint có độ tin cậy phù hợp cộng metadata; hash không tránh hoàn toàn khả năng collision và có thể không giữ đủ bằng chứng phục vụ điều tra.

## 6. Java 17: dùng Map tách bản sao thật với khóa xung đột

Ví dụ độc lập dưới đây khai báo lại hai record `Event` và `EventKey` để có thể sao chép vào tệp `DeduplicateWithMap.java` và chạy thử mà không cần phụ thuộc vào lớp `DeduplicateWithSet` ở mục 4.

```java
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

public final class DeduplicateWithMap {
    record Event(
            String source,
            String eventId,
            String orderId,
            int version,
            long amountCents) {}

    record EventKey(String source, String eventId) {}

    record Conflict(EventKey key, Event first, Event conflicting) {}

    record AuditResult(
            List<Event> accepted,
            int identicalDuplicates,
            List<Conflict> conflicts) {}

    static AuditResult classify(List<Event> input) {
        Map<EventKey, Event> firstByKey = new LinkedHashMap<>();
        List<Conflict> conflicts = new ArrayList<>();
        int identicalCount = 0;

        for (Event event : input) {
            EventKey key = new EventKey(event.source(), event.eventId());

            Event first = firstByKey.putIfAbsent(key, event);
            if (first == null) {                 // Khóa mới
                continue;
            }
            if (first.equals(event)) {          // Phát lại giống hệt
                identicalCount++;
            } else {                            // Cùng khóa, payload khác
                conflicts.add(new Conflict(key, first, event));
            }
        }
        return new AuditResult(
                List.copyOf(firstByKey.values()),
                identicalCount,
                List.copyOf(conflicts));
    }

    public static void main(String[] args) {
        List<Event> input = List.of(
                new Event("A", "evt-001", "O10", 1, 100),
                new Event("A", "evt-001", "O10", 1, 100),
                new Event("A", "evt-002", "O10", 2, 120),
                new Event("A", "evt-003", "O11", 1, 200),
                new Event("B", "evt-001", "O20", 1, 50),
                new Event("A", "evt-001", "O10", 1, 999)
        );
        AuditResult result = classify(input);
        System.out.println("Accepted: " + result.accepted().size());
        System.out.println("Exact repeats: "
                + result.identicalDuplicates());
        System.out.println("Conflicts: " + result.conflicts().size());
    }
}
```

Kết quả với 6 sự kiện ở mục 4:

```text
accepted.size()        = 4
identicalDuplicates    = 1
conflicts.size()       = 1
```

**Tại sao dùng `LinkedHashMap`?** Nó giữ thứ tự chèn của các khóa để có thể xuất các bản ghi đầu tiên theo thứ tự đầu vào trong xử lý tuần tự. Tuy nhiên xử lý phân tán không tự có thứ tự đầu vào toàn cục; lúc đó “giữ bản đến trước” có thể không xác định giữa các worker.

**Lưu ý API:** `Map.putIfAbsent(key, value)` có thể trả `null` khi khóa chưa có hoặc đang map tới giá trị `null`. Ví dụ bảo đảm **không lưu giá trị null**; nếu cho phép null, phải xử lý `containsKey` hoặc chọn giao thức khác. `LinkedHashMap` không thread-safe, nên không dùng phương thức này để khẳng định thao tác nguyên tử trên nhiều thread.

### Xung đột phải được quyết định theo chính sách

Với khóa `(A,evt-001)`, có hai payload số tiền khác nhau. Các cách xử lý có thể là:

1. **Fail/quarantine** cả xung đột, ghi raw payload và event ID để đối soát với nguồn.
2. **Giữ bản đầu tiên** và đánh dấu xung đột nghiêm trọng; chỉ hợp lý nếu bản đầu tiên được coi là nguồn chân lý theo hợp đồng.
3. **Chọn bản có version hợp lệ cao nhất** nếu đây thực sự là một luồng phiên bản và khóa/phiên bản được định nghĩa cho việc đó.
4. **Chạy sửa dữ liệu/compensating event** có định danh mới nếu nguồn phát hành một sự kiện điều chỉnh có chủ đích.

Không mặc định dùng `Map.put(key, event)` để bản đến sau ghi đè bản trước. Khi arrival order thay đổi do retry hoặc partition, trạng thái cuối có thể khác mà không ai biết nguyên nhân.

## 7. Map để chọn phiên bản thực thể: bài toán khác với dedup sự kiện

Một đơn hàng `O10` có thể có `OrderCreated`, `OrderPaid` và `OrderCancelled`. Chúng chia sẻ `orderId` nhưng **khác sự kiện**. Nếu mục tiêu là dựng **trạng thái mới nhất của đơn**, dùng Map theo `orderId` và một hợp đồng version:

```java
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;

public final class LatestStateByMap {
    record OrderState(
            String orderId,
            long version,
            String status) {
        OrderState {
            Objects.requireNonNull(orderId);
            Objects.requireNonNull(status);
            if (version < 0) {
                throw new IllegalArgumentException("Negative version");
            }
        }
    }

    static Map<String, OrderState> latestState(
            Iterable<OrderState> updates) {

        Map<String, OrderState> result = new HashMap<>();

        for (OrderState incoming : updates) {
            result.merge(incoming.orderId(), incoming, (old, next) -> {
                if (next.version() > old.version()) {
                    return next;
                }
                if (next.version() < old.version()) {
                    return old;
                }
                if (!next.equals(old)) {
                    throw new IllegalStateException(
                            "Conflicting payload for equal version: "
                            + old.orderId() + "/" + old.version());
                }
                return old;   // Replay cùng version, cùng nội dung.
            });
        }
        return result;
    }
}
```

Nếu hai bản cập nhật cùng `orderId` nhưng `version=3` có trạng thái khác nhau, ví dụ **không tự chọn theo arrival order**. Nó dừng để yêu cầu hợp đồng nguồn xử lý xung đột.

Điểm cần chú ý:

- Version phải có ý nghĩa so sánh đáng tin; timestamp từ các đồng hồ lệch có thể không đại diện đúng thứ tự sự kiện.
- Nếu cập nhật là **delta** (“cộng thêm 5”, “trừ đi 2”) thì không thể chỉ lấy bản version lớn nhất thay cho việc áp dụng đúng chuỗi thay đổi.
- Nếu event mang thông tin xóa, cần định nghĩa tombstone hoặc trạng thái deleted; không được âm thầm vứt.
- Nếu nhận `version=5` trước `version=3`, một snapshot đầy đủ phiên bản 5 có thể giữ nguyên; nhưng với delta, thiếu 3 và 4 có thể làm trạng thái sai.
- Việc ghi trạng thái theo `orderId` chưa loại bản sao của **event ID**; nhiều hệ thống cần cả hai lớp.

## 8. Java Stream API: `distinct()` và `filter(seen::add)` khác nhau

### `distinct()` khử trùng lặp theo chính phần tử

```java
List<String> ids = List.of("E1", "E2", "E1", "E3");

List<String> unique = ids.stream()
        .distinct()
        .toList(); // [E1, E2, E3]
```

`Stream.distinct()` dùng quy tắc `equals`/`hashCode` của đối tượng đầu vào. Nếu gọi `events.stream().distinct()` trên record `Event` ở mục 4, Java sẽ so sánh **toàn bộ các trường của record**, không chỉ `source + eventId`. Vì vậy bản ghi xung đột có cùng event ID nhưng khác `amountCents` **không** bị loại.

Nếu muốn khử theo khóa, cần xử lý keyed dedup rõ ràng, ví dụ vòng lặp `HashSet` ở mục 4 hoặc Map ở mục 6.

### Bộ lọc có Set bên ngoài

```java
Set<EventKey> seen = new HashSet<>();

List<Event> unique = events.stream()
        .filter(e -> seen.add(new EventKey(
                e.source(), e.eventId())))
        .toList();
```

Đoạn mã này có thể dùng trong ví dụ **stream tuần tự, một lần chạy**, nhưng cần thận trọng:

- `seen.add(...)` thay đổi state bên ngoài trong một `Predicate`, không phù hợp với giả định thông thường về **stateless/non-interfering** behavior của Stream API.
- Không tự chuyển thành `parallelStream()`. `HashSet` không an toàn giữa các thread; ngay cả khi dùng Concurrent Set, lựa chọn “bản đầu tiên” theo thứ tự xử lý song song có thể thay đổi.
- Kết quả phụ thuộc lịch sử sử dụng Set; tái sử dụng `seen` cho lần xử lý khác có thể khiến dữ liệu hợp lệ bị bỏ.
- Nếu sink lỗi ở giữa, một Set đã ghi dấu “seen” có thể làm mất bản ghi khi retry nếu không rollback/khởi tạo lại theo checkpoint.

Với pipeline cần kiểm toán và phục hồi, vòng lặp tường minh hoặc một stage có state/checkpoint do framework quản lý thường dễ kiểm soát hơn. **`distinct()` không tự giải quyết exactly-once khi ghi ra hệ thống ngoài.**

### Collector với Map

Trong batch hữu hạn, có thể dùng `Collectors.toMap` với merge function:

```java
Map<EventKey, Event> firstById = events.stream()
        .collect(java.util.stream.Collectors.toMap(
                e -> new EventKey(e.source(), e.eventId()),
                java.util.function.Function.identity(),
                (first, later) -> first,
                java.util.LinkedHashMap::new));
```

Ở **ordered sequential stream**, ví dụ này giữ giá trị đầu tiên theo encounter order. Nó **không** phân loại xung đột payload; và nếu yêu cầu “lần đến đầu tiên” nhất quán xuyên worker, merge policy theo order không phù hợp cho distributed/parallel processing. Nên có quy tắc dựa trên version/ID ổn định hoặc xác định thứ tự trước khi chọn.

## 9. Chọn khóa khử trùng lặp sao cho không xóa dữ liệu hợp lệ

### Event ID và khóa nghiệp vụ

| Khóa đề xuất | Điều có thể đúng | Nguy cơ |
|---|---|---|
| `eventId` | ID toàn cục duy nhất theo hợp đồng nguồn | Trùng ID giữa các nguồn |
| `(source,eventId)` | ID chỉ duy nhất bên trong nguồn | Không phát hiện cùng một sự kiện đến từ hai kênh nếu nguồn không chia sẻ định danh |
| `orderId` | Chọn một bản đại diện cho đơn | Xóa mất các cập nhật, thanh toán, hủy đơn |
| `(orderId,version)` | Chọn một bản của phiên bản đơn | Hai sự kiện khác loại ở cùng version cần phân biệt |
| `(orderId,lineId)` | Nhận diện dòng hàng trong một phiên bản | Nếu dòng được sửa, cần thêm version hoặc chính sách upsert |
| Hash của payload | Phát hiện nội dung giống nhau | Hai giao dịch độc lập có nội dung giống; collision và khác biệt serialization |

Ví dụ hai khách đều mua một quyển sách giá 100 trong cùng giây. Nếu lấy `(sku,amount,second)` làm khóa, pipeline có thể gộp **hai giao dịch hợp lệ**. Khóa dựa trên dữ liệu có thể giống nhau cần được kiểm chứng về độ duy nhất theo nghiệp vụ.

### Null và giá trị thiếu

`HashSet` có thể nhận null, nhưng trong dedup sự kiện, nếu `eventId` thiếu mà mọi bản ghi đều mang khóa `null`, các bản ghi khác nhau có thể bị gộp thành một. Đề xuất:

1. Parse và kiểm tra schema/phiên bản.
2. Kiểm tra `source`, `eventId` và thành phần khóa bắt buộc có mặt, không null, đúng kiểu và đúng định dạng.
3. Chuẩn hóa khóa **chỉ theo quy tắc được công bố**.
4. Với khóa không hợp lệ, chuyển sang `QUARANTINE` hoặc nhánh lỗi có lý do.
5. Chỉ dùng Set/Map cho bản ghi có khóa đã được xác nhận.

Nếu khóa có chứa email hoặc số điện thoại, cần cân nhắc dữ liệu nhạy cảm, thay đổi định danh và quy tắc chuẩn hóa; không mặc định dùng chuỗi này thay cho event ID do hệ thống phát hành.

### Tách một bản ghi thành nhiều phần tử

Nếu một đơn hàng tạo ba dòng sản phẩm, khử trùng lặp theo `orderId` **sau khi tách** sẽ giữ một dòng và làm mất hai dòng. Cần:

- Khử bản sao của sự kiện cha trước khi tách, **hoặc**
- Gán ID bền vững cho từng phần tử con (ví dụ `(orderId,orderVersion,lineId)`) rồi dedup theo **khóa con**.

Phải xác định liệu thứ tự phần tử con có ổn định hay không. `lineIndex` không an toàn làm ID lâu dài nếu mảng có thể được reorder giữa các lần gửi lại.

## 10. Tài nguyên của Set/Map và giới hạn trạng thái

Với `N` bản ghi và `U` khóa duy nhất được giữ lại:

- Duyệt một lần, thêm vào `HashSet`/`HashMap` thường có chi phí thời gian trung bình xấp xỉ **O(N)** khi hash phân bố hợp lý.
- Bộ nhớ cho state tăng khoảng **O(U)**, chưa tính payload, buffer, cấu trúc tập hợp, garbage collection và thông tin phụ.
- `LinkedHashMap` lưu thêm liên kết để giữ thứ tự; `TreeMap` dùng cấu trúc cây và so sánh theo khóa.

Đó là lý do **Set/Map trong bộ nhớ không thể lưu mọi khóa của một stream vô hạn** nếu không có cơ chế dọn hoặc lưu trạng thái bên ngoài. Ví dụ một triệu khóa duy nhất với chi phí thực đo khoảng **150 byte/khóa** tiêu thụ khoảng **150 MB** chỉ cho cấu trúc liên quan; đây là phép ước lượng minh họa, không phải mức tiêu thụ cố định của JVM.

### Hướng giới hạn bộ nhớ

| Cách làm | Khi nào áp dụng | Đánh đổi |
|---|---|---|
| Dedup trong từng batch/chunk | Khóa chỉ cần duy nhất trong phạm vi chunk hoặc đã sắp xếp/partition phù hợp | Bản sao nằm ở hai chunk có thể không được phát hiện |
| Sắp xếp theo khóa rồi loại các phần tử kề nhau | Batch hữu hạn; có external sort khi dữ liệu quá RAM | Chi phí sort/O(N log N), I/O và đĩa tạm |
| Lưu trạng thái trong hệ thống có TTL | Streaming cần nhớ trong một khoảng hữu hạn | Replay sau TTL có thể được xem là mới |
| Dedup bằng index/unique constraint ở sink | Cần tính duy nhất bền vững theo khóa | Tốn I/O, phụ thuộc transaction/retention |
| Partition ổn định theo khóa | Chia state theo worker trong hệ phân tán | Cần xử lý rebalance và checkpoint |
| Cấu trúc xác suất như Bloom filter | Chấp nhận xác suất dương tính giả cho **ứng dụng phù hợp** | Không được dùng để âm thầm loại giao dịch quan trọng nếu không thể chấp nhận mất dữ liệu |

Khi chỉ cần **gợi ý bản ghi có thể đã xuất hiện**, Bloom filter có thể giảm số lần tra cứu kho bền vững. Nhưng Bloom filter thông thường có thể báo “đã thấy” cho khóa mới (false positive), vì vậy không nên coi nó là bằng chứng tuyệt đối để xóa sự kiện tài chính.

### Khi quá ngân sách

Khi state vượt RAM, đĩa hoặc giới hạn thời gian, pipeline nên có backpressure, chuyển sang state store có khả năng spill, chia partition, hoặc fail rõ ràng; không tự xóa ngẫu nhiên khóa đã gặp chỉ để tiếp tục báo rằng dedup vẫn đầy đủ. Nếu chính sách có TTL/eviction, đầu ra phải được hiểu là **dedup trong một khoảng** đã khai báo.

## 11. Streaming: theo dõi khóa đã gặp trong bao lâu?

Trong streaming liên tục, cơ chế giữ state phải trả lời **dedup horizon** — khoảng thời gian một khóa được xem là đã gặp. Ví dụ:

```text
Dedup key:            (source, eventId)
Time basis:           event time hoặc processing time
Retention:            24 giờ theo chính sách
Late-event handling:  side output / update / reject theo ngưỡng
Checkpoint:           lưu state cùng tiến độ input
```

Ví dụ về retry:

```text
10:00  Nhận E-100 -> ghi kết quả -> ghi key vào state
10:05  Nhận E-100 lần nữa -> loại bản sao
Ngày hôm sau, state đã hết TTL -> nhận E-100 lần nữa
```

Ở lần cuối, nếu key đã bị loại khỏi state, pipeline **không thể biết chỉ bằng Set hiện tại** rằng đây là sự kiện cũ. Muốn chống trùng bền vững lâu hơn TTL, cần unique constraint, index bền vững hoặc chính sách lưu khóa đủ lâu.

### TTL theo processing time và event time

- **Processing-time TTL:** giữ khóa trong một khoảng tính từ lúc worker cập nhật state. Dễ triển khai hơn ở nhiều hệ thống, nhưng replay dữ liệu lịch sử sau khi state hết hạn có thể được tính như mới.
- **Event-time retention:** gắn phạm vi dedup với thời điểm nghiệp vụ và tiến độ watermark. Cần quyết định dữ liệu late, timestamp thiếu/không tin cậy và lúc được phép xóa state.
- **Window-scoped dedup:** khóa thực chất là `(windowId,eventKey)`; cùng event key xuất hiện ở cửa sổ khác **có thể** được coi là mới. Chỉ dùng khi nghiệp vụ cho phép.

**Watermark** chỉ biểu thị tiến độ event time theo chính sách engine; nó không chứng minh chắc chắn không còn sự kiện cũ. Dọn state ở watermark là một quyết định trade-off giữa tính đầy đủ và tài nguyên. Allowed lateness và TTL phải tương thích với nhau: nếu state bị xóa trước khi hết khoảng nhận late, một bản phát lại có thể lọt qua.

### Cửa sổ và kết quả tổng hợp

Giả sử một đơn hàng phát sinh 10:00:58 nhưng đến 10:01:12. Nó thuộc cửa sổ [10:00,10:01) khi tổng hợp theo **event time**. Nếu sự kiện bị phát lại lúc 10:03, cả hai bản phải chia sẻ cùng ID và event time gốc để dedup đúng.

Nếu chỉ dedup sau khi đã cộng vào aggregate, bản sao có thể làm tăng tổng tạm thời hoặc đòi hỏi retraction. Thường nên dedup trước khi tổng hợp **khi quy tắc chính xác là cùng event ID chỉ được tính một lần**, đồng thời ghi checkpoint/state để tránh tính lại sau crash.

## 12. Gián đoạn, checkpoint và bảo đảm đầu ra

Một Set trong RAM chỉ trả lời “trong tiến trình hiện tại đã từng thấy khóa này”. Nó không bảo đảm dữ liệu đã được ghi bền vững hay sẽ sống qua restart.

### Trình tự lỗi A: mất khóa nhưng sink đã ghi

```text
Nhận E-100
  -> ghi sink thành công
  -> worker crash trước khi commit checkpoint/state
Restart
  -> đọc lại E-100 từ checkpoint cũ
  -> state không thấy E-100
  -> có nguy cơ ghi sink lần hai
```

Nếu sink có **unique key/upsert idempotent** hoặc source-state-sink giao dịch nhất quán, có thể ngăn ghi trùng. Nếu sink dùng câu lệnh “cộng thêm 100” mỗi lần thấy event thì retry có thể cộng gấp đôi.

### Trình tự lỗi B: ghi dấu đã thấy quá sớm

```text
Nhận E-100
  -> thêm key vào state đã checkpoint
  -> ghi sink thất bại
Restart
  -> key đã tồn tại nên bỏ E-100
  -> mất kết quả hợp lệ
```

Cần thiết kế giao thức xác nhận tiến độ:

1. Nhận bản ghi và xác định key.
2. Kiểm tra trạng thái đã gặp/đã commit theo chính sách.
3. Biến đổi, lọc, join, tổng hợp và ghi đầu ra.
4. **Chỉ coi đã xử lý thành công** khi đầu ra và trạng thái dedup/checkpoint được lưu phù hợp mức bảo đảm cần đạt.
5. Khi một phần commit thất bại, replay phải an toàn.

Nếu state store, sink và source có cơ chế transaction/checkpoint phối hợp được, có thể đạt mức bảo đảm mạnh hơn. Nếu chúng độc lập, thiết kế phổ biến là **at-least-once delivery + idempotent sink**. Chỉ dùng `Set.add` không tạo exactly-once.

### Bảng lựa chọn theo mục tiêu

| Mục tiêu | Thành phần cần có |
|---|---|
| Không tính trùng trong một lần chạy batch | Set/Map theo khóa, phạm vi input rõ, đối soát |
| Khởi động lại batch an toàn | Snapshot/offset, ghi kết quả idempotent, checkpoint sau commit |
| Streaming dedup trong 24 giờ | State store/TTL, watermark nếu event time, checkpoint, chính sách late/replay |
| Không chấp nhận ghi trùng xuyên restart | Sink unique constraint hoặc giao thức transaction/idempotency bền vững |
| Chọn trạng thái thực thể cuối cùng | Map theo entity ID + version và quy tắc xung đột |
| Xác minh không mất dữ liệu | Count, audit/side output, retry, so sánh nguồn và sink |

## 13. Phân tán: Set cục bộ không phải Set toàn cục

Giả sử một sự kiện `(A,evt-001)` đến **worker 1**, rồi bản sao đến **worker 2**. Nếu hai worker có hai `HashSet` riêng, cả hai đều thấy khóa mới và có thể cùng ghi kết quả.

```text
Source event(A,evt-001)
              |
          chia tải
         /       \
     Worker 1   Worker 2
     seen={}    seen={}
     add -> OK  add -> OK     => cùng ghi, bị trùng
```

Một hướng triển khai là **partition theo khóa dedup ổn định** để các bản sao cùng khóa đến một owner state, rồi checkpoint state đó. Hệ thống phân tán vẫn cần xử lý rebalance, crash, trễ và dữ liệu đang in-flight. Một hướng khác là tra cứu/ghi khóa trong kho chia sẻ với primitive nguyên tử hoặc unique constraint bền vững.

### Các mối nguy khi mở rộng

- **Thay đổi số partition hoặc chiến lược hash:** cùng khóa có thể chuyển sang worker khác; nếu state không được chuyển/khôi phục, dedup bị mất lịch sử.
- **Hai worker cùng sở hữu tạm thời:** cần fencing/transaction hoặc đảm bảo quyền sở hữu partition để tránh ghi trùng.
- **Định nghĩa khóa không nhất quán:** worker A chuẩn hóa `eventId` thành chữ thường, worker B giữ nguyên; dẫn tới kết quả khác nhau.
- **TTL khác nhau giữa worker:** một bản sao có thể bị loại ở partition này nhưng được nhận ở partition khác.
- **Đồng hồ không đồng bộ:** so sánh event time/expiry giữa máy có thể sai nếu dựa vào timestamp không đáng tin.
- **Join nhân bản kết quả:** một bản ghi input đã dedup vẫn có thể phát nhiều bản ghi sau join 1–N; không được đếm tất cả đó là “bị trùng” nếu hợp đồng join cho phép.

### Concurrent Set trong một JVM giải quyết đến đâu?

```java
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;

Set<EventKey> sharedSeen = ConcurrentHashMap.newKeySet();

boolean first = sharedSeen.add(
        new EventKey("A", "evt-001"));
```

Thao tác trên Set đồng thời có thể xác định một thread đầu tiên thêm khóa **trong tiến trình đó**. Nó không xử lý lịch sử bị mất sau restart, không đồng bộ state giữa nhiều JVM và không tự làm cho **ghi sink + cập nhật Set** thành một giao dịch.

## 14. Nơi nên đặt dedup trong pipeline

Ví dụ tuyến xử lý sự kiện thanh toán:

```mermaid
flowchart TD
    A[Đọc nguồn và nhận offset] --> B[Parse, validate schema và ID]
    B -->|Sai dữ liệu hoặc thiếu key| Q[Quarantine có lý do]
    B -->|Hợp lệ| C[Chuẩn hóa các trường theo hợp đồng]
    C --> D{Key đã thấy?}
    D -->|Chưa| E[Biến đổi, lọc và join]
    D -->|Đã thấy giống hệt| F[Ghi duplicate metric/audit]
    D -->|Cùng key, nội dung khác| X[Conflict cần điều tra]
    E --> G[Gom nhóm/tổng hợp theo event time]
    G --> H[Ghi/commit sink chính]
    Q --> I[Commit side output]
    X --> J[Commit conflict output]
    F --> K[Hoàn tất bản phát lại theo chính sách]
    H --> L[Checkpoint state và offset nhất quán]
    I --> L
    J --> L
    K --> L
```

Sơ đồ là luồng logic; **kiểm tra khóa trước khi ghi** chỉ an toàn khi cập nhật dedup state và sink được phối hợp với checkpoint hoặc có idempotency bền vững. Không suy ra atomicity từ mũi tên trong sơ đồ.

Một vài quy tắc theo thứ tự xử lý:

- **Validate khóa trước dedup:** để không gộp mọi bản ghi thiếu ID vào một khóa null.
- **Chuẩn hóa khóa trước dedup** khi quy tắc nghiệp vụ đã định nghĩa tương đương; không tự đổi ID theo cảm tính.
- **Dedup trước phép tổng hợp không idempotent** để tránh double count của cùng sự kiện.
- **Dedup theo cấp cha hoặc cấp con đúng grain** khi dùng `flatMap`.
- **Dedup trước/sau join theo thiết kế:** loại bản sao sự kiện nguồn trước join, nhưng đừng xóa các hàng hợp lệ phát sinh từ quan hệ 1–N.
- **Giữ thông tin nguồn và lỗi:** không xóa dấu vết của bản sao/xung đột khiến kiểm toán không biết dữ liệu đến bao nhiêu lần.

## 15. Đo lường và kiểm chứng kết quả

### Metric tham khảo

| Metric | Vai trò |
|---|---|
| `records_received_total` | Tổng số bản ghi đã nhận |
| `records_valid_total` | Bản ghi có khóa/schema hợp lệ |
| `records_unique_total` | Số bản ghi lần đầu theo dedup horizon |
| `duplicate_identical_total` | Số lần nhận lại cùng khóa và cùng payload |
| `duplicate_conflict_total` | Số lần cùng khóa nhưng dữ liệu mâu thuẫn |
| `records_quarantined_total` | Khóa thiếu/không hợp lệ hoặc lỗi dữ liệu |
| `dedup_state_entries` | Số khóa/giá trị đang giữ |
| `dedup_state_bytes` | Dung lượng thực tế state |
| `dedup_evictions_total` | Số khóa bị xóa do TTL/quota theo chính sách |
| `dedup_lookup_latency_seconds` | Độ trễ kiểm tra khóa |
| `replay_records_total` | Bản ghi được đọc lại khi restart/retry |
| `sink_idempotency_conflict_total` | Ghi trùng/xung đột bị sink từ chối hoặc ghi nhận |
| `checkpoint_age_seconds` | Độ cũ checkpoint và rủi ro backlog |

Không gắn từng `eventId`, `orderId` vào label metric vì cardinality cao; dùng log/trace/audit riêng có kiểm soát để điều tra từng khóa. Cần phân biệt đếm **số lần nhận** với **số khóa duy nhất**. Một event có thể được đọc 5 lần nhưng chỉ được commit một lần theo hợp đồng.

### Bộ ca thử tối thiểu

| Tình huống | Đầu vào | Kỳ vọng |
|---|---|---|
| Trùng hoàn toàn | Hai sự kiện có cùng `source,eventId` và payload | Chấp nhận một; duplicate counter tăng 1 |
| Cùng key, payload khác | Hai sự kiện cùng key nhưng amount khác | Phát hiện conflict, không im lặng ghi đè |
| Khác nguồn, cùng eventId | `A/evt-001` và `B/evt-001` | Hai khóa nếu namespace theo source |
| Cập nhật thực thể | Cùng `orderId`, event ID/version khác | Không xóa cập nhật hợp lệ |
| Khóa thiếu/null | Một bản ghi không có `eventId` | Quarantine; không gộp vô cớ với bản ghi khác |
| Chuỗi khác case/dấu cách | `ID-01` và `id-01` | Theo chính sách chuẩn hóa key đã khai báo |
| Bản sao qua chunk | Một bản ở chunk 1, bản kia chunk 2 | Bị phát hiện nếu phạm vi dedup toàn batch |
| Replay sau checkpoint | Nguồn đọc lại bản đã commit | Không ghi trùng ở sink |
| Sink lỗi sau đánh dấu seen | Lỗi ghi đầu ra | Không làm mất bản ghi khi retry |
| TTL hết hạn | Bản sao xuất hiện sau cửa sổ nhớ | Đúng chính sách horizon; không quảng bá bảo đảm dài hạn sai |
| Event đến muộn | Event time cũ hơn watermark | Chuyển side output/update/drop theo hợp đồng |
| Phân tán | Hai bản sao tới các partition khác nhau | Global/keyed dedup vẫn nhất quán |
| Hot key | Một key có lưu lượng duplicate rất cao | Không làm nghẽn worker vượt tài nguyên |
| Nhiều khóa duy nhất | Cardinality tăng nhanh | State size và eviction/backpressure trong giới hạn |
| Dữ liệu sau `flatMap` | Một cha chứa nhiều con | Không xóa các con hợp lệ do chung parent ID |

Với batch có 6 bản ghi như ví dụ, kết quả mong đợi: **4 khóa duy nhất + 1 bản sao giống hệt + 1 conflict**. Kiểm chứng không chỉ bằng số dòng đầu ra: cần so payload, reason code và trạng thái lưu bền vững của mỗi nhánh.

### Kiểm tra trạng thái sau lỗi

Khi thử ngắt worker ở các điểm nhạy cảm, cần so sánh **trạng thái cuối của sink** và **checkpoint/state dedup**. Một test chỉ xác nhận `Set.contains(key)==true` có thể bỏ sót việc sink thực tế chưa nhận dữ liệu. Thử crash sau khi sink ghi nhưng trước checkpoint, và sau khi checkpoint nhưng trước khi ghi (nếu thiết kế cho phép), để chứng minh cơ chế idempotency/transaction hoạt động đúng.

## 16. Các lỗi triển khai phổ biến

1. **Dùng khóa quá rộng:** khử theo `orderId` rồi xóa mất sự kiện thanh toán/hủy/cập nhật.
2. **Dùng khóa quá hẹp:** `eventId` trùng giữa các namespace nhưng bị gộp vì quên `source`.
3. **Dùng nội dung giống nhau làm bằng chứng duy nhất:** có thể gộp hai giao dịch độc lập hợp lệ.
4. **Dùng Set nhưng không phát hiện key conflict:** cùng ID với hai amount bị coi như một bản sao bình thường.
5. **Không hiểu `equals/hashCode`:** mutable key, record thiếu thành phần, comparator của `TreeSet` gộp sai.
6. **Cho mọi khóa thiếu bằng null:** nhiều bản ghi lỗi thành một khóa duy nhất trong `HashSet`.
7. **Dùng `distinct()` trên toàn record khi nghiệp vụ dedup theo event key:** bỏ sót bản sao có payload thay đổi.
8. **Dùng `filter(seen::add)` trong parallel stream:** side effect, cạnh tranh thread, “first” không ổn định.
9. **Giữ Set/Map vô hạn trong stream liên tục:** state lớn dần, quá RAM/checkpoint.
10. **Cho rằng TTL vẫn đảm bảo duy nhất mãi mãi:** bản sao sau eviction có thể lọt qua.
11. **Chỉ có Set cục bộ trên mỗi worker:** không phát hiện bản sao ở partition/worker khác.
12. **Đánh dấu đã thấy trước khi ghi an toàn:** gặp lỗi có thể bỏ qua bản ghi chưa commit.
13. **Tin rằng đã dedup input thì output chắc chắn không trùng:** join, expand, retry sink có thể làm tăng số dòng.
14. **Chọn bản “cuối cùng” theo arrival order không có quy tắc:** retry và mạng làm trạng thái khác nhau giữa lần chạy.
15. **Không đối soát nhánh duplicate/conflict/quarantine:** số kết quả nhìn đúng nhưng lỗi nguồn không được nhận diện.

## 17. Checklist thiết kế sử dụng Set hoặc Map

- [ ] Có định nghĩa chính xác **khóa** và **phạm vi trùng lặp**; phân biệt event dedup với chọn latest state của thực thể.
- [ ] Đã kiểm tra missing/null/sai kiểu và chuẩn hóa khóa theo schema, không tạo khóa sai.
- [ ] Đã chọn chính sách giữ bản đầu tiên, bản mới nhất theo version hoặc phát hiện xung đột.
- [ ] Khóa bất biến, có `equals/hashCode` đúng; nếu dùng sorted set/map, comparator có ngữ nghĩa tương đương phù hợp.
- [ ] Biết `Set` chỉ nhớ khóa, `Map` có thể lưu payload/version/TTL/audit và đánh đổi bộ nhớ.
- [ ] Với Java Stream API, biết `distinct()` theo toàn phần tử và hạn chế side effect `seen::add`.
- [ ] Có dự toán cardinality, memory, độ trễ, backpressure, TTL và chính sách vượt hạn mức.
- [ ] Với batch, có snapshot/chunk scope, đối soát và xử lý rerun.
- [ ] Với streaming, có dedup horizon, watermark/late event và checkpoint state gắn với tiến độ nguồn.
- [ ] Với phân tán, có partition theo key hoặc kho chia sẻ đủ mạnh, xử lý rebalancing và worker failover.
- [ ] Đã thiết kế idempotent sink hoặc transaction phù hợp; không suy diễn exactly-once chỉ từ Set/Map.
- [ ] Có metric, log/audit và kịch bản crash/retry/late/conflict để xác minh kết quả thực tế.

**Ghi nhớ:** `Set` phù hợp khi chỉ cần hỏi **“khóa này đã gặp chưa?”**, còn `Map` phù hợp khi cần biết **“đã gặp khóa nào, với nội dung/phiên bản/trạng thái gì?”**. Trong DATA_PROCESSING, lựa chọn Set hay Map chỉ là bước đầu: khử trùng lặp đúng còn đòi hỏi **khóa ổn định, phạm vi nhớ rõ ràng, quy tắc xung đột, giới hạn state và sự phối hợp giữa dedup, ghi kết quả, checkpoint** để batch, streaming và pipeline phân tán không làm mất hoặc nhân đôi dữ liệu.
