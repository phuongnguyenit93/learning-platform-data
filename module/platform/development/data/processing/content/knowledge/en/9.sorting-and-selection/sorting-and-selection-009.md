# Chọn bản ghi đầu, cuối hoặc mới nhất theo định nghĩa rõ ràng

## 1. Vì sao cần định nghĩa “đầu”, “cuối” và “mới nhất”?

Trong một pipeline **DATA_PROCESSING**, nhu cầu giữ lại một bản ghi xuất hiện thường xuyên: sự kiện đầu tiên của khách hàng, lần cập nhật cuối cùng của đơn hàng, giá mới nhất của sản phẩm, hay giao dịch gần nhất trong một cửa sổ thời gian. Java Collections, Stream API và các hệ thống batch/streaming đều có công cụ hỗ trợ, nhưng việc chọn **đúng bản ghi** phụ thuộc trước hết vào định nghĩa nghiệp vụ.

Xét các sự kiện của khách hàng A, được liệt kê theo **thứ tự một bộ đọc lần lượt trả về**:

| Vị trí đọc | ID | Thời gian sự kiện (UTC) | Thời gian nhận (UTC) | Phiên bản trạng thái |
| ---: | --- | --- | --- | ---: |
| 0 | `a-2` | 10:05 | 10:06 | 2 |
| 1 | `a-1` | 10:00 | 10:07 | 1 |
| 2 | `a-3` | 10:05 | 10:08 | 3 |
| 3 | `a-old` | 09:59 | 10:09 | 0 |

Cùng bốn bản ghi, câu trả lời có thể khác nhau:

- **Đầu tiên theo thứ tự đọc:** `a-2`.
- **Cuối cùng theo thứ tự đọc:** `a-old`.
- **Sớm nhất theo thời gian sự kiện:** `a-old`.
- **Mới nhất theo thời gian sự kiện**, nếu hòa thì ưu tiên phiên bản trạng thái lớn hơn: `a-3`.
- **Nhận sau cùng:** `a-old`, nếu thời gian nhận đã được nguồn ghi nhận đáng tin cậy.
- **Trạng thái phiên bản lớn nhất:** `a-3`.

Không thể chọn một đáp án “đúng nhất” cho mọi mục đích. Nếu đang hỏi **lần tương tác gần nhất theo thời gian sự kiện**, `a-3` là ứng viên. Nếu muốn biết **bản ghi được hệ thống nhận sau cùng**, đó là `a-old`. Nếu muốn biết **trạng thái hiện hành** của đơn hàng, một `revision` tăng đơn điệu từ nguồn có thể đáng tin cậy hơn timestamp.

Sau bài học, người học có thể:

1. Phân biệt thứ tự gặp trong nguồn (*encounter order*), thứ tự theo tiêu chí, thời gian sự kiện, thời gian nhận và số phiên bản.
2. Tạo **thứ tự toàn phần** bằng khóa sắp xếp và quy tắc phá hòa (*tie-breaker*).
3. Dùng `List`, `Comparator`, `Stream.findFirst`, `min/max`, `Collectors.toMap` để chọn một bản ghi hoặc bản ghi theo từng nhóm.
4. Tránh nhầm lẫn khi đọc từ collection, tệp, truy vấn và nguồn sự kiện phân tán.
5. Thiết kế lựa chọn trong batch, streaming, cửa sổ thời gian và trạng thái có thể khôi phục.
6. Đối soát và kiểm thử kết quả khi có dữ liệu trùng, bản ghi đến muộn, timestamp bằng nhau và sự kiện xóa.

## 2. Hợp đồng lựa chọn bản ghi

Trước khi viết `sorted()` hay `max()`, cần xác định một hợp đồng đủ rõ để người khác có thể tái hiện kết quả.

| Câu hỏi | Điều phải ghi rõ | Ví dụ |
| --- | --- | --- |
| Chọn trên tập nào? | Toàn bộ nguồn, theo khách hàng, đơn hàng hoặc cửa sổ? | Chọn một bản ghi cho mỗi `customerId` |
| “Đầu/cuối” theo cái gì? | Thứ tự nguồn, thời gian hay thứ tự nghiệp vụ? | Theo `eventTime` |
| “Mới nhất” nghĩa là gì? | Event time, ingest time, update time, revision hay offset? | Theo `revision` của từng đơn |
| Khi bằng nhau? | Trường phá hòa có thứ tự xác định và đủ phân biệt | `eventTime DESC, revision DESC, eventId DESC` |
| Dữ liệu thiếu? | Null timestamp, thiếu ID, sai phiên bản xử lý ra sao? | Quarantine nếu thiếu `eventTime` |
| Bản ghi trùng? | Cùng sự kiện gửi lại có được tính là hai ứng viên? | Dedup theo `eventId` |
| Dữ liệu bị xóa/sửa? | Tombstone, bản cập nhật và phiên bản cũ có ý nghĩa gì? | Tombstone mới nhất nghĩa là đối tượng đã xóa |
| Phạm vi kết thúc? | Tập đã cố định hay luồng không giới hạn? | Snapshot lúc 10:00 hoặc cửa sổ 5 phút |
| Tính tái lập | Cần giữ metadata và phiên bản quy tắc gì? | `selectionPolicyVersion`, `snapshotId` |

**Một bản ghi đầu tiên** có thể được xác định khi nguồn có thứ tự rõ. **Một bản ghi cuối cùng** của luồng sự kiện không có điểm kết thúc tự nhiên sẽ chưa tồn tại dưới dạng kết quả cuối cùng, trừ khi ta giới hạn một khoảng, một snapshot hoặc một cửa sổ đã hoàn thành.

Tốt nhất hãy chuyển câu hỏi mơ hồ:

> Chọn đơn hàng mới nhất của từng khách hàng.

thành hợp đồng kiểm chứng được:

> Trong snapshot S, chọn một đơn hàng cho từng `customerId` theo `eventTime` giảm dần, sau đó theo `orderRevision` giảm dần và cuối cùng theo `eventId` giảm dần. Loại các bản ghi không có `eventTime` vào nhánh lỗi; cùng `eventId` bị phát lại chỉ tính một sự kiện. Nếu hai bản ghi khác nhau có cùng phiên bản trạng thái mà nội dung mâu thuẫn, báo xung đột thay vì tùy ý ghi đè.

Trong một số nghiệp vụ, tie-breaker theo `eventId` chỉ giúp **kết quả tất định**, không khẳng định rằng ID lớn hơn thực sự xảy ra sau. Cần công bố ranh giới này.

## 3. Những loại thứ tự dễ nhầm lẫn

### 3.1. Encounter order: thứ tự nguồn cung cấp cho phép duyệt

Java Collections không có một cam kết thứ tự chung cho mọi cấu trúc:

| Nguồn | Đặc tính thứ tự | Lưu ý |
| --- | --- | --- |
| `ArrayList`, `List.of(...)` | Có thứ tự phần tử theo chỉ số | `get(0)` và `get(size-1)` có nghĩa khi không rỗng |
| `LinkedHashSet` | Duyệt theo thứ tự chèn | Loại trùng theo `equals/hashCode`; xóa/chèn lại có thể đổi thứ tự |
| `TreeSet` | Duyệt theo comparator | “Đầu” theo thứ tự sắp xếp, không phải thứ tự thêm vào |
| `HashSet` | Không cam kết thứ tự duyệt | Không suy ra phần tử đầu tiên ổn định |
| `HashMap` | Không cam kết thứ tự key/value | Không lấy `values().stream().findFirst()` làm lựa chọn nghiệp vụ |
| `LinkedHashMap` | Mặc định theo thứ tự chèn; có chế độ access-order | Chọn đúng chế độ và tránh thay đổi khi duyệt |
| `PriorityQueue` | `peek()` trả về phần tử ưu tiên nhất | Iterator không duyệt theo thứ tự ưu tiên |
| `Stream` từ nguồn có thứ tự | Có thể giữ encounter order qua nhiều thao tác | `unordered()` và một số nguồn không bảo đảm thứ tự |

Trong Java Stream API:

- `findFirst()` trả về phần tử đầu tiên **nếu Stream có encounter order**; nếu không có thứ tự, bất kỳ phần tử nào cũng có thể được chọn.
- `findAny()` được phép chọn bất kỳ phần tử nào, nhất là khi xử lý song song.
- `limit(n)` trên nguồn có thứ tự lấy tiền tố theo encounter order; với nguồn không có thứ tự, không thể suy diễn đó là “n phần tử đầu tiên” theo ý nghĩa nghiệp vụ.
- `sorted(comparator)` tạo thứ tự theo comparator. Với ordered stream, phép sắp xếp ổn định giữ thứ tự tương đối của các phần tử comparator coi bằng nhau; với unordered stream, tính ổn định này không được bảo đảm.

**Không đồng nhất `stream()` với streaming sự kiện**. Java `Stream` là API duyệt/xử lý dữ liệu; nó không tự quản lý offset, checkpoint, late event hoặc tính hoàn tất của luồng không giới hạn.

### 3.2. Thứ tự thời gian: sự kiện, nhận và xử lý

Một pipeline thường có ít nhất ba mốc thời gian:

1. **Event time**: thời điểm nghiệp vụ phát sinh. Một sự kiện xảy ra lúc 09:59 có thể đến sau sự kiện 10:05.
2. **Ingest/receive time**: thời điểm hệ thống tiếp nhận; có thể phụ thuộc nguồn, độ trễ mạng và vị trí ghi timestamp.
3. **Processing/decision time**: thời điểm worker xử lý hoặc đưa ra quyết định; phụ thuộc tải, retry, backpressure và lịch chạy.

`Instant.now()` khi thực thi `map()` không chứng minh sự kiện vừa xảy ra, và sẽ thay đổi khi replay. Nếu muốn “bản ghi đến cuối” một cách tái hiện được, cần metadata tiếp nhận đã được **ghi bền vững**, cùng quy tắc phá hòa hoặc số thứ tự đáng tin cậy.

Với `ZonedDateTime` hay `LocalDateTime`, phải làm rõ timezone và trường hợp giờ địa phương lặp lại do DST. Chuẩn hóa thời điểm thực sang `Instant` trước khi so thứ tự, nếu hợp đồng nguồn cho phép xác định thời điểm duy nhất.

### 3.3. Version và vị trí trong log

`revision` có thể phản ánh thứ tự sửa một thực thể chính xác hơn event time, **nếu nguồn bảo đảm** số phiên bản tăng đơn điệu và duy nhất trong phạm vi khóa đó.

`offset` của message broker thường chỉ có ý nghĩa thứ tự **trong một partition**. Không được so offset 100 của partition A với offset 90 của partition B rồi kết luận sự kiện ở A mới hơn theo thời gian nghiệp vụ. Tương tự, tên file, thời gian sửa file và thứ tự trang truy vấn không tự tạo ra thứ tự sự kiện toàn cục.

## 4. Chọn đầu/cuối trên danh sách có thứ tự

Với `List` đã có thứ tự và không thay đổi trong khi xử lý, chọn phần tử đầu/cuối theo vị trí rất đơn giản:

~~~java
import java.util.List;
import java.util.Optional;

public class FirstLastExample {
    static <T> Optional<T> first(List<T> rows) {
        return rows.isEmpty()
            ? Optional.empty()
            : Optional.of(rows.get(0));
    }

    static <T> Optional<T> last(List<T> rows) {
        return rows.isEmpty()
            ? Optional.empty()
            : Optional.of(rows.get(rows.size() - 1));
    }

    public static void main(String[] args) {
        List<String> ids = List.of("a-2", "a-1", "a-3", "a-old");

        System.out.println(first(ids).orElse("none")); // a-2
        System.out.println(last(ids).orElse("none"));  // a-old
        System.out.println(ids.stream().findFirst().orElse("none")); // a-2
    }
}
~~~

Đây là **đầu/cuối theo vị trí trong danh sách**. Nếu danh sách chưa được sắp xếp theo thời gian, các phần tử này không nhất thiết là sớm nhất hoặc muộn nhất theo thời gian.

Khi cần chọn “cuối” của một Stream tùy ý, không nên coi `reduce((a, b) -> b)` là một hợp đồng nghiệp vụ chung, nhất là với nguồn unordered hoặc pipeline song song. Nếu nguồn cho phép truy cập chỉ số, dùng vị trí. Nếu cần thứ tự theo trường nghiệp vụ, hãy dùng comparator rõ ràng và chọn `max()`.

### 4.1. Chọn đầu/cuối theo từng khóa nhưng giữ thứ tự đọc

Giả sử một `List<Event>` chứa các bản ghi nhiều khách hàng xen kẽ. Ta muốn **lần xuất hiện đầu** và **lần xuất hiện cuối** của từng khách hàng theo đúng thứ tự duyệt danh sách.

~~~java
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

record Event(String eventId, String customerId) {}

List<Event> rows = List.of(
    new Event("a-2", "A"),
    new Event("b-1", "B"),
    new Event("a-1", "A"),
    new Event("a-3", "A")
);

Map<String, Event> firstSeen = new LinkedHashMap<>();
Map<String, Event> lastSeen = new LinkedHashMap<>();

for (Event event : rows) {
    firstSeen.putIfAbsent(event.customerId(), event);
    lastSeen.put(event.customerId(), event);
}

// firstSeen["A"] -> a-2; lastSeen["A"] -> a-3.
~~~

`putIfAbsent` giữ phần tử đầu trong lần duyệt; `put` thay giá trị mỗi lần xuất hiện, nên cuối cùng là phần tử gặp sau cùng. `LinkedHashMap` giúp giữ thứ tự xuất hiện lần đầu của **khóa khi duyệt kết quả**, nhưng không có ý nghĩa rằng `lastSeen` đã được sắp xếp theo thời gian cập nhật cuối.

Nếu dữ liệu đến từ nhiều partition và không có thứ tự tổng thể được công bố, yêu cầu “xuất hiện đầu/cuối toàn cục” chưa đủ định nghĩa để triển khai đúng.

## 5. Chọn sớm nhất hoặc mới nhất theo comparator

Thay vì sắp xếp toàn bộ rồi lấy phần tử đầu/cuối, khi chỉ cần **một phần tử** có thể dùng `min(comparator)` hoặc `max(comparator)`.

~~~java
import java.time.Instant;
import java.util.Comparator;
import java.util.List;
import java.util.Optional;

record Event(String eventId, Instant eventTime, long revision) {}

Comparator<Event> byEventTime =
    Comparator.comparing(Event::eventTime)
        .thenComparingLong(Event::revision)
        .thenComparing(Event::eventId);

Optional<Event> earliest = events.stream().min(byEventTime);
Optional<Event> latest = events.stream().max(byEventTime);
~~~

Trong đoạn trên, `events` biểu thị một `List<Event>` do chương trình cung cấp. Quy tắc thực tế:

- Ưu tiên thời gian sự kiện lớn nhất khi chọn `max`.
- Nếu thời gian sự kiện bằng nhau, ưu tiên `revision` lớn hơn.
- Nếu cả hai bằng nhau, ưu tiên `eventId` theo thứ tự từ điển lớn hơn.

Điều kiện **`eventId` duy nhất và không null** cần được kiểm tra theo hợp đồng. Nếu comparator trả về 0 cho hai bản ghi khác nhau, `max()` có thể chọn một trong hai; đó không phải quyết định xác định đầy đủ trên tập dữ liệu thay đổi thứ tự.

### 5.1. Thứ tự toàn phần và quy tắc phá hòa

Hãy phân biệt:

- **Khóa tiêu chí chính**: trường trực tiếp thể hiện yêu cầu nghiệp vụ, ví dụ `eventTime`.
- **Tie-breaker mang ý nghĩa nghiệp vụ**: `revision`, ưu tiên loại trạng thái hoặc sequence number từ cùng một nguồn có thứ tự.
- **Tie-breaker kỹ thuật**: `eventId` duy nhất, dùng để xác định một kết quả cuối cùng khi tiêu chí nghiệp vụ không phân biệt.

Chọn ID lớn nhất theo từ điển sẽ giúp **tất định**, nhưng ID lớn hơn không mặc nhiên là sự kiện diễn ra muộn hơn. Nếu hợp đồng yêu cầu “mới nhất thực sự”, cần bổ sung metadata có thứ tự đáng tin cậy, hoặc đưa bản ghi hòa vào nhánh kiểm tra.

Một comparator phù hợp để dùng cho việc chọn duy nhất nên:

1. So sánh nhất quán và có tính bắc cầu.
2. Xử lý mọi field cần thiết hoặc từ chối input thiếu trước khi chọn.
3. Phân biệt được các ứng viên còn lại hoặc có quy tắc đối với các ứng viên không thể phân biệt.
4. Có cùng định nghĩa ở mọi node và giữa các lần chạy.
5. Không phụ thuộc vào thời gian hiện tại hoặc trạng thái có thể thay đổi trong lúc so sánh.

### 5.2. Đảo chiều và vị trí null

`Comparator.reversed()` đảo **toàn bộ thứ tự**, kể cả những chính sách `nullsFirst/nullsLast` nếu đã bọc trong comparator được đảo. Chọn vị trí null một cách tường minh và kiểm thử chiều sắp xếp thực tế.

Ví dụ với trường ngày tùy chọn, hai chính sách khác nhau:

- Bản ghi thiếu `eventTime` **không đủ điều kiện** xác định “mới nhất”: đưa sang quarantine hoặc REVIEW.
- Bản ghi thiếu `eventTime` được phép nhưng xếp sau tất cả bản ghi có thời gian: dùng comparator với `nullsLast` đúng chiều; cần giải thích vì sao được phép.

Trong bài toán giao dịch, lựa chọn đầu tiên thường dễ kiểm chứng hơn. `null` không có nghĩa là thời gian bằng 0 hay “rất cũ” nếu hợp đồng không nói vậy.

### 5.3. Chọn một phần tử hay sắp xếp toàn tập?

| Nhu cầu | Cách triển khai | Chi phí điển hình |
| --- | --- | --- |
| Chọn một min/max từ `n` phần tử | `stream().min/max(comparator)` | Thời gian O(n), bộ nhớ bổ sung nhỏ |
| Chọn k phần tử lớn nhất | Heap kích thước k hoặc top-k collector phù hợp | Thời gian O(n log k), bộ nhớ O(k) |
| Sắp xếp toàn bộ `n` phần tử | `List.sort` hoặc `stream().sorted` | Thời gian O(n log n), cần bộ nhớ thích hợp |
| Chọn max cho mỗi một trong k khóa | `toMap` với merge max, hoặc `groupingBy` | Thời gian O(n) trung bình, lưu O(k) ứng viên |
| Chọn bản ghi đầu/cuối có chỉ số | `get(0)`, `get(size-1)` | O(1) với `ArrayList`, tùy triển khai `List` |

Độ phức tạp là mô hình tham khảo; chi phí thật còn phụ thuộc comparator, số key, cấu trúc dữ liệu, I/O và việc xử lý phân tán. Khi chỉ cần một bản ghi mới nhất, sắp xếp toàn bộ hàng triệu bản ghi rồi lấy phần tử đầu thường không cần thiết.

## 6. Ví dụ Java 17 đầy đủ: so sánh các định nghĩa trên cùng dữ liệu

Ví dụ sau sử dụng bản ghi có `eventTime`, `receivedAt` và `revision`. Mọi trường so sánh đều được giả định không null; `eventId` duy nhất trong tập ví dụ.

~~~java
import java.time.Instant;
import java.util.Comparator;
import java.util.List;
import java.util.Map;
import java.util.function.BinaryOperator;
import java.util.function.Function;
import java.util.stream.Collectors;

public class SelectingRecordsExample {

    record Activity(
        String eventId,
        String customerId,
        Instant eventTime,
        Instant receivedAt,
        long revision
    ) {}

    // "Mới nhất theo thời gian sự kiện".
    static final Comparator<Activity> BY_EVENT_TIME =
        Comparator.comparing(Activity::eventTime)
            .thenComparingLong(Activity::revision)
            .thenComparing(Activity::eventId);

    // "Nhận sau cùng" theo timestamp tiếp nhận đã ghi nhận.
    static final Comparator<Activity> BY_RECEIVED_TIME =
        Comparator.comparing(Activity::receivedAt)
            .thenComparing(Activity::eventId);

    // "Phiên bản trạng thái lớn nhất" (chỉ hợp lệ nếu revision
    // được nguồn bảo đảm tăng đơn điệu trong phạm vi customerId).
    static final Comparator<Activity> BY_REVISION =
        Comparator.comparingLong(Activity::revision)
            .thenComparing(Activity::eventId);

    static Map<String, Activity> latestPerCustomer(
            List<Activity> rows) {
        return rows.stream()
            .collect(Collectors.toMap(
                Activity::customerId,
                Function.identity(),
                BinaryOperator.maxBy(BY_EVENT_TIME)
            ));
    }

    public static void main(String[] args) {
        List<Activity> rows = List.of(
            new Activity("a-2", "A",
                Instant.parse("2026-11-29T10:05:00Z"),
                Instant.parse("2026-11-29T10:06:00Z"), 2),
            new Activity("b-1", "B",
                Instant.parse("2026-11-29T10:02:00Z"),
                Instant.parse("2026-11-29T10:06:10Z"), 1),
            new Activity("a-1", "A",
                Instant.parse("2026-11-29T10:00:00Z"),
                Instant.parse("2026-11-29T10:07:00Z"), 1),
            new Activity("a-3", "A",
                Instant.parse("2026-11-29T10:05:00Z"),
                Instant.parse("2026-11-29T10:08:00Z"), 3),
            new Activity("a-old", "A",
                Instant.parse("2026-11-29T09:59:00Z"),
                Instant.parse("2026-11-29T10:09:00Z"), 0)
        );

        System.out.println(rows.get(0).eventId()); // a-2
        System.out.println(rows.get(rows.size() - 1).eventId());
        // a-old (cuối theo vị trí đọc)

        System.out.println(rows.stream()
            .min(BY_EVENT_TIME).orElseThrow().eventId());
        // a-old (sớm nhất theo eventTime)

        System.out.println(rows.stream()
            .max(BY_EVENT_TIME).orElseThrow().eventId());
        // a-3 (eventTime 10:05, thắng hòa theo revision=3)

        System.out.println(rows.stream()
            .max(BY_RECEIVED_TIME).orElseThrow().eventId());
        // a-old (receivedAt 10:09)

        System.out.println(rows.stream()
            .max(BY_REVISION).orElseThrow().eventId());
        // a-3 (revision=3)

        Map<String, Activity> selected = latestPerCustomer(rows);
        System.out.println(selected.get("A").eventId()); // a-3
        System.out.println(selected.get("B").eventId()); // b-1
    }
}
~~~

Trong bài toán thực tế, hàm `latestPerCustomer` sẽ dùng sau bước **parse → normalize → validate → dedup**. Nếu nguồn gửi lại cùng một `eventId` với hai payload khác nhau, đó là xung đột dữ liệu cần điều tra; không nên chỉ trông chờ comparator `eventId` giải quyết.

### 6.1. Tại sao chọn theo group không cần group tất cả bản ghi?

`Collectors.toMap(keyMapper, valueMapper, mergeFunction)` giữ một giá trị cho mỗi khóa và dùng `mergeFunction` khi gặp ứng viên mới. Hàm `BinaryOperator.maxBy(BY_EVENT_TIME)` giữ bản ghi lớn nhất theo thứ tự đã công bố.

Lợi ích là không cần tạo `Map<String, List<Activity>>` rồi duyệt lại từng danh sách. Tuy nhiên:

- Cần bảo đảm comparator tạo kết quả tất định hoặc xử lý hòa.
- Số khóa nhóm có thể rất lớn; bộ nhớ vẫn tăng theo **số khách hàng duy nhất**.
- Với `parallelStream()`, merge operator phải kết hợp được một cách đúng đắn. Phép chọn max theo thứ tự toàn phần cố định là phù hợp về mặt toán học, còn xử lý các phần tử comparator coi bằng nhau có thể làm kết quả không ổn định nếu payload khác nhau.
- `Map` trả về không cam kết thứ tự hiển thị của khóa. Nếu cần báo cáo đã sắp xếp, hãy có bước sắp xếp riêng.

### 6.2. Cách khác: sắp xếp rồi chọn

Trong một tập nhỏ, việc sắp xếp có thể dễ đọc hơn:

~~~java
List<Activity> sorted = rows.stream()
    .sorted(BY_EVENT_TIME.reversed())
    .toList();

Activity latest = sorted.get(0);
~~~

Nếu `rows` rỗng, `get(0)` ném ngoại lệ; cần xử lý `Optional` hoặc kiểm tra kích thước. Ngoài ra, phép sắp xếp cả tập có chi phí cao hơn `max()` nếu chỉ cần một phần tử. Dùng `sorted()` khi **cần cả danh sách theo thứ tự**, phân trang theo thứ tự hoặc dùng thêm nhiều phần tử đứng đầu.

## 7. Chọn bản ghi mới nhất theo phiên bản trạng thái

Đối với **thay đổi trạng thái** của một đơn hàng, thứ tự thời gian sự kiện và thứ tự phiên bản có thể khác nhau. Nếu nguồn phát bản ghi cập nhật v3 rồi một bản ghi v2 đến muộn, chọn theo “vừa đến” sẽ ghi đè trạng thái mới bằng dữ liệu cũ.

Giả sử mỗi thay đổi đơn hàng có:

- `orderId` là khóa thực thể.
- `revision` tăng đơn điệu theo từng `orderId`.
- `deleted` đánh dấu trạng thái đã xóa.
- `eventId` để nhận diện thông điệp và khử trùng lặp.

Ta cần giữ **revision cao nhất**; nếu cùng một revision có nội dung mâu thuẫn, báo xung đột.

~~~java
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

public class LatestStateExample {
    record OrderUpdate(
        String orderId,
        long revision,
        boolean deleted,
        String status
    ) {}

    static OrderUpdate choose(OrderUpdate oldValue,
                              OrderUpdate incoming) {
        if (incoming.revision() > oldValue.revision()) {
            return incoming;
        }
        if (incoming.revision() < oldValue.revision()) {
            return oldValue;
        }
        if (!oldValue.equals(incoming)) {
            throw new IllegalStateException(
                "Conflicting updates for " + oldValue.orderId()
                + " revision " + oldValue.revision()
            );
        }
        return oldValue; // Cùng revision, cùng payload: retry idempotent.
    }

    static Map<String, OrderUpdate> latest(List<OrderUpdate> rows) {
        Map<String, OrderUpdate> result = new HashMap<>();
        for (OrderUpdate row : rows) {
            Objects.requireNonNull(row.orderId(), "orderId");
            result.merge(row.orderId(), row,
                LatestStateExample::choose);
        }
        return result;
    }

    public static void main(String[] args) {
        List<OrderUpdate> rows = List.of(
            new OrderUpdate("o-1", 1, false, "CREATED"),
            new OrderUpdate("o-1", 3, true, "DELETED"),
            new OrderUpdate("o-1", 2, false, "PAID")
        );

        OrderUpdate state = latest(rows).get("o-1");
        System.out.println(state.revision()); // 3
        System.out.println(state.deleted());  // true
    }
}
~~~

**Điểm quan trọng:** để biết trạng thái hiện hành, phải chọn bản cập nhật mới nhất **trước khi** loại bỏ bản ghi `deleted=true`. Nếu lọc tombstone trước rồi mới tìm max, hệ thống có thể khôi phục nhầm một bản ghi trạng thái cũ, trong khi thực thể đã bị xóa.

Đoạn mã trên chỉ minh họa `status` dạng chuỗi; sản xuất cần schema trạng thái, quyền cập nhật và kiểm tra chuyển trạng thái hợp lệ. Đặc biệt, cùng revision nhưng payload khác nhau phải được xử lý như xung đột dữ liệu, thay vì ngầm chọn phần tử theo encounter order.

### 7.1. Sự kiện nghiệp vụ khác với snapshot trạng thái

Trong một hệ thống thanh toán, nhiều sự kiện đều hợp lệ và phải được ghi nhận: `PAYMENT_CREATED`, `PAYMENT_CAPTURED`, `PAYMENT_REFUNDED`. Chọn **một bản ghi mới nhất** để thay thế mọi sự kiện lịch sử có thể làm mất ý nghĩa kế toán.

Cần phân biệt:

- **Event log**: lưu từng sự kiện nghiệp vụ, thường dùng cho audit, replay, tính toán các biến đổi.
- **Latest-state projection**: hình chiếu trạng thái cuối được suy ra từ event log hoặc snapshot có revision.
- **Latest-event query**: truy vấn chọn một sự kiện gần nhất theo tiêu chí cụ thể.

Chỉ áp dụng phép chọn một bản ghi khi mục tiêu thực sự là latest-state hoặc latest-event; không dùng nó thay cho bước tổng hợp sự kiện có quy tắc cộng/trừ riêng.

## 8. Xử lý trường hợp hòa và khóa thiếu

### 8.1. Timestamp bằng nhau không hiếm

Timestamp có thể bị làm tròn đến giây hoặc mili giây. Một khách hàng có thể phát nhiều giao dịch trong cùng một đơn vị thời gian; khi đọc từ nhiều nguồn, các clock cũng có độ chính xác và độ lệch khác nhau.

Nếu chỉ dùng:

~~~java
Comparator<Activity> byTime =
    Comparator.comparing(Activity::eventTime);
~~~

thì hai bản ghi cùng `eventTime` có thể bị comparator xem là bằng nhau. Tùy thứ tự duyệt và cách gom, `max(byTime)` có thể trả kết quả khác nhau. Cần công bố một **tie-breaker ổn định** hoặc trả một tập ứng viên hòa để nghiệp vụ quyết định.

Các tie-breaker có thể phù hợp, tùy hợp đồng:

| Tie-breaker | Điều kiện để dùng | Giới hạn |
| --- | --- | --- |
| `revision` | Tăng đơn điệu trong cùng thực thể | Không nhất thiết so được giữa các thực thể |
| `sourceSequence` | Cùng nguồn/partition có thứ tự đáng tin | Không so trực tiếp across partition |
| `eventId` | Duy nhất, ổn định | Đảm bảo tính tất định, không biểu thị độ mới |
| `receivedAt` | Ghi bền vững khi ingest và có chính sách clock | Có thể phản ánh độ trễ thay vì thời gian xảy ra |
| Vị trí dòng | Tập batch có thứ tự được cam kết và bất biến | Thay file/chia partition có thể làm thay đổi kết quả |

Một quy tắc chọn “ID lớn nhất” phải được trình bày như **quy tắc phá hòa**, không gán cho nó ý nghĩa “sự kiện xảy ra sau” nếu chưa có bảo đảm.

### 8.2. Khóa null và dữ liệu sai hợp đồng

Bản ghi không có `customerId`, `eventTime` hoặc `revision` cần được xử lý theo hợp đồng nguồn:

- **REJECTED** nếu thiếu trường bắt buộc và không thể định nghĩa thứ tự.
- **REVIEW** nếu có thể bổ sung timestamp/khóa từ nguồn đáng tin cậy.
- **Default** chỉ khi nghiệp vụ xác nhận ý nghĩa, ví dụ một loại sự kiện không có revision nhưng có một thứ tự nguồn riêng.

Không nên dùng `Instant.now()` làm mặc định `eventTime`, bởi kết quả “mới nhất” có thể đổi sau mỗi replay. Tương tự, tự chuyển `null` revision thành 0 có thể làm sai thứ tự nếu 0 là một phiên bản hợp lệ.

### 8.3. Chuẩn hóa khóa trước khi chọn theo nhóm

Nếu `customerId` đến từ nhiều nguồn với Unicode NFC/NFD khác nhau hoặc khác quy ước hoa/thường, `Collectors.toMap(Activity::customerId,...)` có thể tạo hai nhóm cho cùng khách hàng được nghiệp vụ xác nhận. Cần có **canonical key** được công bố và áp dụng ở ranh giới chuẩn hóa.

Nhưng không tùy tiện bỏ dấu hoặc lower-case mọi khóa vì có thể gộp hai định danh khác nhau. Việc chọn bản ghi mới nhất theo từng nhóm chỉ đúng khi **định nghĩa nhóm** cũng đúng.

## 9. Batch: cố định tập đầu vào và đối soát lựa chọn

Khi xử lý batch từ file, bảng hoặc collection, cần xác định **snapshot đầu vào**. Nếu đọc file đang được ghi dở hoặc truy vấn nhiều trang trên bảng đang thay đổi, tập ứng viên có thể khác nhau giữa hai lượt chạy.

Quy trình tham khảo:

~~~mermaid
flowchart TD
    A["Nguồn batch: file / query / collection"] --> B["Cố định snapshot và phạm vi"]
    B --> C["Parse + validate + normalize key"]
    C --> D["Khử trùng lặp theo hợp đồng"]
    D --> E["Chọn theo comparator + tie-break"]
    E --> F["Đối soát và ghi kết quả"]
    F --> G["Commit tiến độ batch"]
    C --> X["Quarantine + reason"]
~~~

Trong batch với tệp hoặc truy vấn:

- Tệp cần quy ước commit/manifest; không suy thứ tự nghiệp vụ từ thứ tự liệt kê thư mục.
- Truy vấn cần **`ORDER BY` đủ cột để tạo thứ tự xác định** nếu yêu cầu chọn theo thứ tự query.
- Nếu phân trang, nên có snapshot/ranh giới và khóa phân trang duy nhất để không bỏ sót hoặc đọc lặp trong lúc dữ liệu thay đổi.
- Nếu chọn bản ghi mới nhất tại một thời điểm, cần công bố **as-of timestamp** hoặc snapshot ID, tránh sử dụng “dữ liệu hiện tại” mơ hồ.
- Khi tính lại, giữ cùng `selectionPolicyVersion`, schema version và thông tin nguồn.

### 9.1. Cách làm bằng SQL

Với bảng `events(customer_id, event_id, event_time, revision, ...)`, để chọn bản ghi mới nhất của từng khách hàng theo `event_time DESC`, `revision DESC`, `event_id DESC`, có thể dùng window function (trong hệ quản trị hỗ trợ `ROW_NUMBER`):

~~~sql
WITH ranked AS (
    SELECT e.*,
           ROW_NUMBER() OVER (
               PARTITION BY customer_id
               ORDER BY event_time DESC,
                        revision DESC,
                        event_id DESC
           ) AS rn
    FROM events e
    WHERE event_time IS NOT NULL
)
SELECT *
FROM ranked
WHERE rn = 1;
~~~

Điều kiện lọc `event_time IS NOT NULL` chỉ hợp lệ nếu **chính sách công bố loại/cách ly timestamp thiếu**; đoạn SQL chỉ minh họa phần chọn, chưa ghi dữ liệu lỗi vào quarantine. `event_id` phải ổn định và duy nhất trong phạm vi hòa nếu muốn chọn đúng một dòng tất định.

Các lỗi SQL thường gặp:

- `SELECT ... LIMIT 1` không `ORDER BY`: kết quả không được bảo đảm.
- `GROUP BY customer_id, MAX(event_time)` rồi chọn các cột khác không theo đúng hàng có timestamp đó: có thể lấy giá trị không tương ứng; cần join lại hoặc dùng window function.
- Chỉ sắp theo `event_time DESC` khi nhiều hàng cùng timestamp: vẫn có hòa không xác định.
- Sử dụng `ORDER BY` nhưng phân trang theo `OFFSET` trên dữ liệu thay đổi: các trang có thể trùng hoặc bỏ sót.

### 9.2. Chọn mới nhất rồi lọc, hay lọc rồi chọn?

Thứ tự các bước thay đổi nghĩa kết quả.

Ví dụ một sản phẩm có hai phiên bản:

| Revision | Trạng thái | Giá |
| ---: | --- | ---: |
| 4 | ACTIVE | 100 |
| 5 | DELETED | — |

- Nếu muốn biết **sản phẩm còn hoạt động hiện tại**, phải chọn revision 5 trước, sau đó xác định rằng sản phẩm đã xóa.
- Nếu lọc `status=ACTIVE` trước rồi chọn revision lớn nhất, sẽ thấy revision 4 và “hồi sinh” sản phẩm đã xóa.
- Nếu bài toán thực sự là **phiên bản ACTIVE mới nhất trong lịch sử**, thì lọc ACTIVE trước khi chọn là đúng.

Vì vậy, trong hợp đồng cần ghi rõ chọn **trong toàn bộ lịch sử** hay **trong tập con thỏa điều kiện**.

## 10. Streaming: “cuối cùng” chỉ có ý nghĩa trong một phạm vi

Luồng sự kiện có thể đến mãi. Một bản ghi mới nhất lúc 10:00 có thể bị thay thế lúc 10:01. Không có “bản ghi cuối cùng vĩnh viễn” của một topic đang tiếp tục phát trừ khi có tín hiệu kết thúc hợp lệ.

Ba yêu cầu thường gặp:

1. **Latest-so-far**: giữ ứng viên mới nhất đã thấy tới thời điểm hiện tại, có thể cập nhật/retract khi sự kiện mới đến.
2. **Latest trong cửa sổ**: chọn một bản ghi cho từng key và cửa sổ thời gian, công bố khi cửa sổ hoàn thành theo watermark/allowed lateness.
3. **Trạng thái hiện hành theo revision**: dùng phiên bản trạng thái, chấp nhận sự kiện đến muộn nhưng không để revision cũ ghi đè revision mới.

### 10.1. Cập nhật trạng thái theo khóa

Một bộ xử lý streaming có thể lưu:

~~~text
state[customerId] = bản ghi đã chọn + khóa so sánh + policyVersion
~~~

Khi nhận ứng viên mới:

~~~text
nếu input không hợp lệ:
    đưa sang nhánh lỗi hoặc kiểm tra
nếu chưa có state:
    lưu ứng viên
ngược lại nếu comparator(input, state) > 0:
    thay state bằng input và phát cập nhật nếu cần
ngược lại nếu comparator(input, state) == 0 mà payload mâu thuẫn:
    cảnh báo hoặc cách ly theo chính sách
ngược lại:
    giữ state hiện tại
~~~

Đây là **ý tưởng thuật toán**, không phải API cụ thể của Kafka Streams, Flink hoặc Spark Structured Streaming. Các framework khác nhau về checkpoint, state store, transaction và cách phát thay đổi.

Nếu dùng `maxBy(eventTime)`, một sự kiện đến muộn có timestamp nhỏ hơn sẽ không thay state; tuy nhiên nó vẫn có thể quan trọng cho audit hoặc tổng hợp khác. Đừng đồng nhất việc **không trở thành latest** với việc **được phép bỏ hoàn toàn**.

### 10.2. Watermark và allowed lateness

Giả sử chọn sự kiện cuối theo `eventTime` trong cửa sổ 5 phút:

- `[10:00, 10:05)` là một cửa sổ, có cận trái gồm và cận phải không gồm.
- Sự kiện tại 10:04:59 có thể đến worker lúc 10:07.
- Nếu watermark chưa vượt ngưỡng hoàn tất của cửa sổ theo chính sách, sự kiện muộn vẫn có thể thay đổi ứng viên.
- Nếu đã đóng cửa sổ, cần chính sách **cập nhật lại, phát bản sửa (retraction/upsert), lưu vào side output hoặc loại có ghi nhận**.

Watermark không phải một timestamp được mọi nguồn cung cấp tự động. Nó là tín hiệu tiến độ thời gian sự kiện của hệ xử lý, với chiến lược cụ thể và khả năng chịu dữ liệu đến muộn. Không thể suy ra kết quả cuối của một cửa sổ chỉ từ `Instant.now()` trong Java.

Nếu cần kết quả “latest-so-far” theo từng khách hàng trên luồng vô hạn, keyed state có thể tăng theo số khách hàng. Cần chính sách **TTL, dọn state và phục hồi**. TTL cũng thay đổi ngữ nghĩa: sau khi state hết hạn, sự kiện cũ đến muộn có thể trở thành “latest” sai nếu không có ranh giới phiên bản hoặc cửa sổ đủ chắc chắn.

### 10.3. Partition, thứ tự và xử lý phân tán

Trong broker phân partition, cần phân biệt **thứ tự trong partition** với **thứ tự giữa partition**. Nếu tất cả sự kiện của một `customerId` cùng vào một partition và nguồn bảo đảm thứ tự, có thể dùng vị trí log để suy thứ tự phát trong phạm vi đó. Nếu thay khóa partition hoặc tăng số partition làm phân bố key thay đổi, cần xem xét lại giả định.

Khi cần chọn max toàn cục theo timestamp, hệ thống phân tán có thể gộp max cục bộ của từng partition **nếu comparator là một thứ tự nhất quán và đủ phá hòa**. Nhưng chọn “bản ghi cuối cùng theo thời điểm worker xử lý” không thể tái hiện chắc chắn vì các worker có lịch chạy và độ trễ khác nhau.

### 10.4. Checkpoint, replay và idempotency

Nếu sink lưu latest-state bằng `upsert`, cần dùng khóa ổn định và quy tắc chống ghi đè bằng revision nhỏ hơn. Một thao tác upsert chỉ dựa trên “gói nào đến cuối” vẫn có thể làm trạng thái đi lùi sau retry.

Ví dụ ý tưởng cập nhật có điều kiện:

~~~sql
UPDATE order_state
SET revision = :new_revision,
    status = :new_status
WHERE order_id = :order_id
  AND revision < :new_revision;
~~~

Đoạn SQL này **chỉ minh họa thao tác trên hàng đã tồn tại**. Trong hệ thống thực tế, cần xử lý trường hợp chưa có hàng, duplicate cùng revision, xung đột cùng version và transaction/cạnh tranh ghi theo cơ chế DB hỗ trợ. Có thể dùng `INSERT ... ON CONFLICT ... DO UPDATE` với điều kiện version nếu hệ quản trị hỗ trợ.

Checkpoint/offset nên được commit sau khi việc ghi kết quả tương ứng bền vững theo cơ chế đã chọn. Nếu replay tạo lại cùng bản cập nhật, sink cần idempotent; nếu phiên bản mới đã ghi, replay bản cũ không được thay thế.

## 11. Xử lý xóa, sửa và dữ liệu trùng

### 11.1. Bản ghi xóa vẫn là ứng viên

Trong CDC, sự kiện xóa có thể được biểu diễn bằng **tombstone** hoặc thao tác `DELETE`. Không nên lọc bỏ mọi sự kiện xóa trước khi tìm latest-state. Bản ghi DELETE ở revision lớn nhất có thể chứng minh thực thể **không còn tồn tại**.

Tùy nguồn, tombstone Kafka dạng `null` payload còn có tác dụng compaction khác với thông điệp thay đổi dữ liệu CDC. Cần hiểu hợp đồng log, không tự mặc định `null` là bản ghi sai định dạng.

### 11.2. Duplicate, retry và xung đột

Một sự kiện có thể được gửi lại do at-least-once delivery hoặc batch rerun. Quy tắc:

- **Cùng eventId và cùng payload**: có thể coi là retry tương đương, không tạo thêm thay đổi.
- **Cùng eventId nhưng payload khác**: lỗi tính toàn vẹn hoặc dữ liệu mâu thuẫn, cần ghi nhận và điều tra.
- **Khác eventId nhưng cùng revision của cùng thực thể**: có thể là duplicate logic hoặc xung đột; phải tuân theo hợp đồng revision.
- **Revision mới nhưng eventTime cũ**: mới theo trạng thái nhưng không mới theo thời gian sự kiện. Không trộn hai định nghĩa.

Đừng dùng `distinct()` trên toàn bộ record nếu mục tiêu là dedup theo `eventId`: `distinct()` dựa trên `equals/hashCode` của toàn đối tượng, có thể giữ hai record khác payload nhưng cùng ID mà hợp đồng coi là xung đột.

### 11.3. Sửa lùi thời gian sự kiện

Nguồn có thể phát bản hiệu chỉnh timestamp của một sự kiện sau khi báo cáo đã tính. Nếu “latest” theo `eventTime`, một lần hiệu chỉnh có thể khiến ứng viên được chọn thay đổi theo cả hai chiều. Cần thiết kế correction cho materialized view và truy vết `selectionPolicyVersion`.

Không giả định việc lấy max khi ingest đủ để đảm bảo mọi báo cáo lịch sử luôn đúng. Nếu có **backfill**, sửa dữ liệu cũ và thay đổi hợp đồng, phải có khả năng tái tính trên tập nguồn đã được xác định.

## 12. Tính đúng đắn và hiệu năng trong pipeline DATA_PROCESSING

### 12.1. Đặt bước chọn ở đúng vị trí

Một chuỗi xử lý tham khảo:

~~~mermaid
flowchart LR
    A["Nguồn: file / query / collection / event"] --> B["Parse và validate"]
    B --> C["Normalize ID + timestamp"]
    C --> D["Dedup / phát hiện xung đột"]
    D --> E["Chọn đầu, cuối, mới nhất"]
    E --> F["Filter / join / transform"]
    F --> G["Group / aggregate / sink"]
    E --> H["Metrics + lineage"]
    B --> X["Quarantine"]
    C --> X
    D --> X
~~~

Thứ tự có thể khác tùy bài toán:

- Nếu muốn **bản ghi hợp lệ mới nhất**, kiểm tra hợp lệ trước khi chọn.
- Nếu muốn biết **trạng thái hiện tại của thực thể** có bản ghi DELETE, chọn theo revision trước rồi mới quyết định giữ hay loại.
- Nếu muốn **giao dịch gần nhất có amount > 0**, lọc amount trước khi chọn là một phần của định nghĩa.
- Nếu muốn **tất cả giao dịch** để tính doanh thu, chọn latest-event có thể làm mất những giao dịch hợp lệ; chỉ nên chọn trạng thái/snapshot cần thiết.

Thay đổi thứ tự filter/select mà không đổi mô tả nghiệp vụ rất dễ tạo lỗi khó phát hiện.

### 12.2. Ổn định khi chạy song song

`parallelStream()` không phải cách bảo đảm “đầu” hay “cuối” toàn cục nếu nguồn chưa có thứ tự. Nếu cần latest-by-comparator, việc lựa chọn theo toán tử max có thể kết hợp khi:

1. Mọi worker dùng cùng phiên bản comparator.
2. Comparator có thứ tự nhất quán và xử lý hòa một cách xác định.
3. Không có side effect phụ thuộc thứ tự duyệt.
4. Các bản ghi bị lỗi hoặc cần review không biến mất khỏi thống kê.

Ở các nền tảng phân tán, kết quả có thể hợp nhất từ max cục bộ khi tiêu chí lựa chọn thuộc dạng gộp được. Cần chú ý dữ liệu trạng thái và checkpoint riêng của mỗi framework; Java Stream API không tự quản lý chúng.

### 12.3. Kiểm soát bộ nhớ và backpressure

Một truy vấn chọn max trên `List` đã nằm trong RAM không tiết kiệm được bộ nhớ đã dùng để lưu `List`. Khi input lớn, có thể đọc từng hàng từ JDBC hoặc từng dòng từ tệp và cập nhật ứng viên đang giữ:

~~~text
candidate = null
for mỗi row đọc được:
    validate/normalize row
    nếu candidate chưa có hoặc compare(row, candidate) > 0:
        candidate = row
return candidate
~~~

Để chọn theo từng key, cần một ứng viên cho mỗi key, tức bộ nhớ thường tăng theo số key; nếu cardinality lớn cần state store, sharding, spill hoặc aggregation phía database.

Khi streaming có sink chậm, giới hạn bản ghi đang xử lý, khả năng buffer, retry và lag. “Chỉ lưu một ứng viên” vẫn có thể tốn nhiều state khi có hàng triệu key hoặc khi cần giữ nhiều cửa sổ thời gian đồng thời.

## 13. Kiểm thử định nghĩa và đối soát lựa chọn

Kiểm thử không chỉ kiểm tra “có một bản ghi được trả về”. Cần xác minh **đúng nghĩa của thứ tự** trên các tình huống đối kháng.

| Ca kiểm thử | Đầu vào / điều kiện | Kỳ vọng |
| --- | --- | --- |
| Tập rỗng | `List.of()` | Trả `Optional.empty()` hoặc xử lý rỗng rõ ràng |
| Một bản ghi | Chỉ có `a-1` | First, last, min và max đều chọn nó |
| Encounter order | `[a-2, a-1, a-3, a-old]` | First = `a-2`, last = `a-old` |
| Event time lệch arrival | `a-old` đến sau nhưng eventTime cũ | Latest event time không chọn `a-old` |
| Timestamp hòa | `a-2` và `a-3` cùng 10:05 | Chọn `a-3` khi tie bằng revision |
| Không có tie-breaker | Hai bản ghi khác nhau cùng timestamp | Từ chối hoặc dùng chính sách phá hòa đã công bố |
| Bản ghi không có `eventTime` | Null | Quarantine/REVIEW theo hợp đồng, không dùng `now()` |
| Dữ liệu trùng | Cùng eventId gửi lại | Không tạo quyết định hoặc sink trùng ngoài chính sách |
| Xung đột revision | Cùng orderId/revision nhưng payload khác | Phát hiện conflict, không ngẫu nhiên lấy một bản |
| Xóa hiện hành | v4 ACTIVE, v5 DELETE | Latest-state biểu diễn deleted |
| Trễ sự kiện | v3 đến trước v2 | State vẫn là v3 khi chọn theo revision |
| Nhiều partition | Offset khác nhau giữa partition | Không so offset như thứ tự toàn cục |
| Nhiều key | A và B xen kẽ | Mỗi key có ứng viên đúng |
| Nhiều phiên bản schema | Timestamp dạng giây/mili giây | Chuẩn hóa đúng đơn vị trước comparator |
| Database không `ORDER BY` | Query chỉ có `LIMIT 1` | Không dùng như kết quả xác định |
| Watermark và late event | Event thuộc cửa sổ đã đóng | Correction/side output theo hợp đồng |
| Replay batch | Cùng snapshot + policyVersion | Kết quả chọn giống nhau |
| Đổi policy | Từ eventTime sang revision | So sánh có chủ đích và ghi version mới |

### 13.1. Bất biến cần theo dõi

Nếu chọn tối đa một phần tử cho mỗi key trong tập hợp đã xác định:

\[
0 \le N_{\mathrm{selected}} \le N_{\mathrm{distinctKeys}} \le N_{\mathrm{validInput}}
\]

Nếu mọi key hợp lệ đều có ít nhất một ứng viên và không bị loại bởi quy tắc sau bước chọn, ta có:

\[
N_{\mathrm{selected}} = N_{\mathrm{distinctKeys}}
\]

Với `max(comparator)`, bất biến cốt lõi là không tồn tại ứng viên hợp lệ cùng phạm vi có thứ tự **lớn hơn** bản ghi đã chọn. Nếu có bản ghi hòa nhưng payload khác nhau, cần chính sách xung đột/tie-break riêng.

Nên theo dõi:

- `input_records`, `invalid_records`, `duplicate_event_ids`, `conflicting_revisions`.
- `distinct_keys`, `selected_records`, `tie_count`, `missing_order_fields`.
- `late_events`, `state_updates`, `state_evictions`, `watermark_lag`.
- `replay_count`, `checkpoint_failures`, `sink_upsert_conflicts`.
- `schemaVersion`, `selectionPolicyVersion`, `snapshotId` và nguồn/partition.

Metric theo số lần xử lý (*attempt*) cần tách với số sự kiện logic duy nhất để retry không làm tăng sai thống kê.

## 14. Bài tập vận dụng

### Tình huống A: lần thanh toán gần nhất

Một sàn thương mại điện tử có tệp giao dịch lịch sử và sự kiện mới từ broker. Mỗi record có `paymentId`, `customerId`, `eventTime`, `receivedAt`, `amount` và `currency`. Có sự kiện đến muộn và giao dịch bị phát lại.

Yêu cầu:

1. Định nghĩa chính xác **“thanh toán gần nhất của từng khách hàng”** bằng event time.
2. Thiết kế tie-breaker khi hai thanh toán có cùng timestamp và cách xử lý khi timestamp thiếu.
3. Viết hàm Java chọn một bản ghi cho từng `customerId` mà không sort toàn bộ dữ liệu.
4. Bảo đảm không trộn USD và EUR khi từ bản ghi được chọn tính thêm số tiền báo cáo.
5. Thiết kế kiểm thử cho kết quả bất biến khi đổi thứ tự bản ghi và replay.

Gợi ý: chuẩn hóa schema, timestamp và ID trước, dedup theo `paymentId`, dùng `Collectors.toMap` với phép chọn max theo comparator có tie-breaker. Nếu muốn chọn “lần thanh toán thành công gần nhất”, cần **lọc trạng thái thành công trước khi chọn**, và công bố quy tắc khi giao dịch đó bị đảo trạng thái hoặc hoàn tiền.

### Tình huống B: trạng thái đơn hàng hiện hành

Nguồn CDC phát các bản ghi cho một đơn theo thứ tự nhận: revision 1 CREATED, revision 3 DELETED, revision 2 SHIPPED. Vào một thời điểm khác, revision 3 có thể được gửi lại do retry.

Yêu cầu:

1. Chọn trạng thái hiện hành theo `revision`, bất kể thứ tự nhận.
2. Giải thích vì sao lọc DELETE trước khi chọn là sai.
3. Thiết kế cách nhận diện duplicate cùng revision và xung đột cùng revision khác payload.
4. Đưa trạng thái vào sink có upsert/idempotency; mô tả checkpoint khi tiến trình dừng sau ghi.
5. Xây dựng test cho revision đến muộn, retry và khôi phục từ state store.

**Kết quả tham khảo:** trạng thái cuối là **DELETED, revision 3**. Revision 2 đến muộn không được hồi sinh đơn hàng. Nếu có hai payload khác nhau cho cùng revision 3, bộ xử lý cần báo conflict theo hợp đồng.

### Tình huống C: sự kiện cuối trong cửa sổ 5 phút

Một luồng đo nhiệt độ phát sự kiện theo `deviceId`; yêu cầu chọn phép đo mới nhất theo **event time** trong từng cửa sổ `[10:00,10:05)`, `[10:05,10:10)`, v.v.

Hãy mô tả cách định nghĩa khóa `(deviceId, windowStart)`, chọn max với tie-breaker `measurementId`, watermark, allowed lateness và hành vi khi sự kiện đến sau khi cửa sổ được công bố. Phân biệt việc **phát kết quả tạm** với **xác nhận kết quả cuối**.

## 15. Checklist trước khi triển khai

- [ ] Đã xác định chính xác tập ứng viên và phạm vi chọn: toàn bộ, theo khóa, snapshot hay cửa sổ.
- [ ] “Đầu”, “cuối”, “mới nhất” có trường thứ tự, chiều và ý nghĩa nghiệp vụ rõ.
- [ ] Có tie-breaker ổn định hoặc chính sách xử lý hòa/xung đột.
- [ ] Đã xác định cách xử lý null, dữ liệu sai schema, timestamp sai đơn vị và ID trùng.
- [ ] Đã phân biệt eventTime, receivedAt, processingTime và revision.
- [ ] Không phụ thuộc thứ tự duyệt của HashMap/HashSet hoặc truy vấn SQL thiếu ORDER BY.
- [ ] Dùng cùng canonical key và comparator ở mọi worker; đã đánh giá collision và partition.
- [ ] Đã xác định lựa chọn diễn ra trước hay sau filter, tombstone, join và dedup.
- [ ] Đã có chính sách snapshot, watermark, late event, TTL/state và replay phù hợp batch/streaming.
- [ ] Đã kiểm soát chi phí sort, state theo key, backpressure và tải sink.
- [ ] Đã kiểm thử những trường hợp hòa, đến muộn, dữ liệu xóa/sửa và kết quả đa partition.
- [ ] Đã có metric đối soát, nguồn gốc quyết định và phiên bản selection policy.

**Kết luận:** “Bản ghi đầu”, “bản ghi cuối” và “bản ghi mới nhất” là **ba yêu cầu có thể khác nhau**. Trong DATA_PROCESSING, việc lựa chọn đúng đòi hỏi chỉ rõ thứ tự nguồn hoặc tiêu chí nghiệp vụ, tie-breaker, phạm vi dữ liệu và hành vi khi bản ghi đến muộn hoặc bị sửa/xóa. Java Collections và Stream API cung cấp `findFirst`, `min/max`, `Comparator` và các collector để triển khai, còn batch/streaming phân tán đòi hỏi thêm snapshot, keyed state, watermark, checkpoint và idempotency để kết quả vừa đúng vừa tái hiện được.
