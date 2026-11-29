# Xác định khóa và thứ tự sắp xếp

## 1. Sắp xếp phải trả lời câu hỏi nghiệp vụ

Trong module **DATA_PROCESSING**, một pipeline thường đọc dữ liệu, chuẩn hóa, lọc, biến đổi, join, gom nhóm và tổng hợp trước khi xuất bảng kết quả hoặc lựa chọn những bản ghi cần xử lý trước. Java Collections và Stream API có `List.sort`, `Comparator`, `Stream.sorted` và `limit`; các thao tác này chỉ có ý nghĩa khi đã xác định **sắp xếp theo thuộc tính nào, theo chiều nào và xử lý những bản ghi bằng nhau ra sao**.

Ví dụ, yêu cầu “Hiển thị các đơn hàng cần giao trước” chưa phải hợp đồng kỹ thuật đủ rõ:

- “Trước” được tính theo **hạn giao đã cam kết**, thời gian tạo đơn hay điểm ưu tiên?
- Có sắp xếp **riêng cho từng khu vực** hay xếp toàn bộ đơn thành một hàng đợi chung?
- Nếu hai đơn cùng hạn giao, có ưu tiên đơn VIP hoặc điểm ưu tiên cao hơn không?
- Nếu hai đơn trùng cả hạn giao và điểm ưu tiên, có dùng mã đơn để xác định thứ tự ổn định không?
- Đơn hủy, đơn đang giữ, bản ghi lỗi hoặc thiếu hạn giao có được tham gia danh sách không?
- Bảng được phân trang hoặc chạy lại có cần cho **cùng thứ tự** và **không mất/trùng đơn** không?

Một bộ lọc đúng có thể chọn đúng 1.000 đơn, nhưng một phép sắp xếp không rõ ràng sẽ khiến **top 10**, trang tiếp theo hoặc thứ tự phân việc biến động giữa hai lần chạy. Đặc biệt khi dữ liệu được xử lý song song, thứ tự phát sinh từ nguồn hoặc từ các worker không phải là thứ tự nghiệp vụ có thể dựa vào.

**Khóa sắp xếp** (*sort key*) là tập thuộc tính quyết định vị trí tương đối của hai bản ghi. **Thứ tự sắp xếp** (*sort order*) quy định chiều tăng/giảm của từng khóa, cách so sánh, xử lý dữ liệu thiếu, quy tắc phá hòa và phạm vi áp dụng. Đầu ra mong đợi của thiết kế là một **hợp đồng sắp xếp có thể kiểm thử**, không chỉ là lời gọi `sorted()`.

## 2. Từ mục tiêu đến khóa sắp xếp

Không có một thứ tự tốt nhất cho mọi tác vụ. Cần chọn khóa dựa trên quyết định mà kết quả hỗ trợ.

| Nhu cầu | Ví dụ khóa sắp xếp | Ý nghĩa |
| --- | --- | --- |
| Danh sách giao hàng theo từng khu vực | `region ASC, due_at ASC, priority DESC, order_id ASC` | Gom theo khu vực, hạn sớm trước; khi cùng hạn, điểm cao hơn trước |
| Báo cáo doanh thu lớn nhất | `revenue DESC, customer_id ASC` | Chọn giá trị lớn nhất và phá hòa theo khóa ổn định |
| Nhật ký sự kiện theo thời gian | `event_time ASC, event_id ASC` | Hiển thị theo thời gian nghiệp vụ, xác định thứ tự khi cùng thời điểm |
| Hàng đợi xử lý theo SLA | `deadline ASC, severity DESC, ticket_id ASC` | Tôn trọng hạn xử lý trước, dùng độ nghiêm trọng khi trùng hạn |
| Danh sách tên để người dùng tìm kiếm | Quy tắc collation theo ngôn ngữ, sau đó ID | Cách sắp xếp phải thống nhất với cách đọc tiếng Việt hoặc ngôn ngữ yêu cầu |
| Truy vấn phân trang theo khóa | Bộ khóa tăng/giảm và khóa phá hòa duy nhất | Trang tiếp theo tiếp tục đúng vị trí đã trả trước |

**Chú ý phạm vi:** `region ASC` đặt trước `due_at ASC` sẽ đưa toàn bộ đơn của HCM đứng trước HN nếu HCM đứng trước HN theo comparator. Điều này phù hợp với **danh sách chia khu vực**, nhưng không phù hợp nếu mục tiêu là “chọn đơn có hạn sớm nhất trên toàn mạng”. Khi xếp hàng đợi toàn mạng, hãy đưa `due_at` lên đầu và chỉ sử dụng `region` ở vị trí khác nếu nghiệp vụ yêu cầu.

### 2.1. Khóa đơn và khóa ghép

**Khóa đơn** dùng một thuộc tính, chẳng hạn `dueAt ASC`. Nếu nhiều đơn trùng hạn, comparator chỉ dùng hạn giao sẽ trả kết quả bằng nhau cho chúng. Đầu ra sắp xếp có thể vẫn hợp lệ ở cấp “hạn giao”, nhưng chưa quy định vị trí giữa các đơn trùng hạn.

**Khóa ghép** dùng thứ tự từ trái sang phải, ví dụ:

\[
K(o)=(\text{region ASC},\ \text{dueAt ASC},\
\text{priority DESC},\ \text{orderId ASC})
\]

Để so sánh hai đơn, xét `region` trước; chỉ khi bằng nhau mới xét `dueAt`; tiếp tục đến `priority`, rồi `orderId`. Đây là thứ tự **từ điển trên bộ khóa** (*lexicographic order over tuples*), không phải lấy trung bình hay cộng điểm các thuộc tính.

**Khóa phá hòa** (*tie-breaker*) thường là mã thực thể duy nhất, ví dụ `orderId`. Nếu bộ khóa chưa phân biệt được hai bản ghi khác nhau, thứ tự của chúng còn tùy nguồn và cách chạy. Với báo cáo, top-K hoặc phân trang cần kết quả lặp lại được, hãy chọn một khóa phá hòa đủ ổn định và duy nhất **trong phạm vi kết quả**.

Không được tùy tiện dùng UUID ngẫu nhiên sinh khi sắp xếp làm khóa phá hòa: mỗi lần chạy sẽ tạo thứ tự khác. Nếu cùng `orderId` tồn tại nhiều phiên bản sự kiện, cần xác định đơn vị quan sát (một dòng/đơn hay một dòng/sự kiện); khóa cuối có thể cần thêm `revision` hoặc `eventId`, hay phải khử trùng trước khi sort.

### 2.2. ASC/DESC áp cho từng thành phần

Quy tắc `dueAt ASC, priority DESC` nghĩa là:

- Đơn có hạn giao **sớm hơn** luôn đứng trước đơn hạn muộn hơn.
- Chỉ **khi cùng hạn giao** mới xét `priority`; giá trị cao hơn được xếp trước.
- Nếu cùng hạn và điểm ưu tiên, xét mã định danh tăng dần để phá hòa.

Không được diễn giải “priority DESC” thành ưu tiên cao hơn **mọi đơn có hạn sớm hơn**. Nếu nghiệp vụ thật sự cần ưu tiên mức độ nghiêm trọng trước hạn giao, phải đổi thứ tự khóa thành `priority DESC, dueAt ASC` sau khi xác nhận.

## 3. Hợp đồng thứ tự phải định nghĩa những gì?

| Thành phần | Câu hỏi phải trả lời | Ví dụ thống nhất |
| --- | --- | --- |
| Đơn vị bản ghi | Mỗi dòng là đơn, lần giao, hay sự kiện? | Mỗi `orderId` một dòng sau xử lý phiên bản |
| Phạm vi | Sort toàn bộ hay trong từng nhóm? | Danh sách chung nhưng nhóm theo `region` |
| Nguồn khóa | Thuộc tính lấy ở đâu và phiên bản nào? | `dueAt` từ cam kết đã chốt của đơn |
| Chiều của từng khóa | Tăng hay giảm? | Region tăng, hạn tăng, điểm giảm, ID tăng |
| Bộ so sánh | Số, chuỗi, thời điểm, đơn vị nào? | `Instant`, số nguyên, mã chuẩn hóa |
| Null và dữ liệu lỗi | Từ chối, cách ly hay đưa lên/đưa xuống? | Thiếu `dueAt` đi nhánh lỗi trước khi sort |
| Phá hòa | Dùng khóa nào để ổn định? | `orderId ASC`, duy nhất trong snapshot |
| Phiên bản và độ mới | Có cho thay đổi thứ tự khi dữ liệu cập nhật? | Snapshot và `sortRuleVersion` được chốt |
| Đầu ra | Phân trang, top-K, báo cáo hay hàng đợi xử lý? | Hàng đợi đã lọc, có thể đọc tiếp theo khóa |

Hợp đồng sắp xếp nên được chốt cùng **quy tắc lọc và chuẩn hóa**. Ví dụ nếu `dueAt` chưa được parse cùng múi giờ, so sánh chuỗi thời gian có thể xếp sai thứ tự thật. Nếu `priority` là chuỗi `"10"` và `"9"`, so sánh từ điển có thể đặt `"10"` trước `"9"` khi tăng dần, trong khi so số phải đặt 9 trước 10.

### 3.1. Xử lý null, thiếu trường và mã không hợp lệ

Bốn tình huống cần phân biệt:

1. **Thiếu khóa:** JSON không có `dueAt`.
2. **Null tường minh:** JSON có `"dueAt": null`.
3. **Chuỗi rỗng/sai định dạng:** JSON có `"dueAt": ""` hoặc thời gian không parse được.
4. **Giá trị hợp lệ:** thời điểm đã được chuẩn hóa thành `Instant`.

Đối với hàng đợi giao hàng, ba tình huống đầu thường không thể được sắp theo hạn giao một cách có ý nghĩa. Hợp đồng có thể chọn **quarantine** hoặc “chưa có hạn” với trạng thái riêng; không tự gán hạn giao là thời điểm hiện tại chỉ để ép đưa bản ghi vào danh sách.

Nếu nghiệp vụ thật sự yêu cầu bản ghi null xuất hiện ở cuối, Java có:

~~~java
Comparator<Order> byNullableDeadline =
        Comparator.comparing(
                Order::dueAt,
                Comparator.nullsLast(Comparator.naturalOrder()));
~~~

Đây chỉ là ví dụ cách khai báo comparator, với `Order` có `dueAt` kiểu `Instant`. **Null cuối** không có nghĩa “đơn ít ưu tiên nhất” trừ khi hợp đồng đã định nghĩa như thế. Khi kết quả dự định làm hàng đợi thực thi, có thể nên tách bản ghi thiếu hạn ra khỏi hàng đợi trước khi sort.

### 3.2. Chuỗi, locale và Unicode

`String.compareTo` trong Java so sánh theo thứ tự từ điển trên các đơn vị UTF-16, không phải quy tắc xếp chữ mà người dùng mong đợi ở mọi ngôn ngữ. Ví dụ chữ hoa/chữ thường, dấu tiếng Việt, Unicode tổ hợp và cách xử lý số trong tên hiển thị có thể cần chính sách riêng.

Với **mã kỹ thuật** như `HCM`, `HN`, `DN`, có thể chuẩn hóa về một dạng mã nhất quán rồi dùng `String.compareTo`. Với **tên hiển thị theo ngôn ngữ**, có thể cân nhắc `Collator` với locale phù hợp, cấu hình mức so sánh và có thêm ID phá hòa nếu các tên được xem là tương đương. Cần cố định quy tắc collation và phiên bản dữ liệu/thuật toán liên quan nếu yêu cầu tái lập giữa các môi trường. Không chia sẻ một đối tượng `Collator` có cấu hình thay đổi giữa các luồng mà không có cơ chế đồng bộ.

### 3.3. Thời gian và số liệu

Thứ tự thời gian cần quyết định đang so **thời điểm thực tế** hay **giờ địa phương theo lịch**. Nếu các chuỗi có offset khác nhau, hãy parse về `Instant` trước khi so thời điểm thực tế; so thẳng chuỗi ISO có offset khác nhau không luôn cho thứ tự thời gian đúng.

Với tiền tệ hoặc trọng lượng, chuẩn hóa **đơn vị** trước khi sort. Không so giá trị tiền từ hai loại tiền tệ như thể chúng trực tiếp so sánh được. Với số thực, cần xử lý rõ `NaN`, vô cực, âm/dương zero và chính sách làm tròn; các giá trị đó có thể khiến kết quả sắp xếp khác kỳ vọng nghiệp vụ. Với số cần chính xác, sử dụng số nguyên đơn vị nhỏ nhất hoặc `BigDecimal` theo hợp đồng.

## 4. Ví dụ xuyên suốt: danh sách xử lý giao hàng theo khu vực

Giả sử dữ liệu đã được chuẩn hóa thành một dòng cho mỗi đơn, có các trường `orderId`, `region`, `dueAt`, `priority` và `active`. Hợp đồng quy định:

> Chỉ lấy đơn đang hoạt động, vùng thuộc danh mục hợp lệ và hạn giao hợp lệ. Sắp theo **region tăng**, trong từng vùng theo **dueAt tăng**, nếu trùng hạn theo **priority giảm**, nếu còn trùng thì theo **orderId tăng**. Mỗi `orderId` là duy nhất trong dữ liệu đầu vào đã được khử trùng.

Bộ dữ liệu minh họa:

| orderId | region | dueAt (UTC) | priority | active |
| --- | --- | --- | ---: | --- |
| DH01 | HCM | 30/11/2026 03:00 | 8 | true |
| DH02 | HCM | 30/11/2026 03:00 | 10 | true |
| DH03 | HCM | 30/11/2026 02:30 | 6 | true |
| DH04 | HN | 30/11/2026 02:30 | 10 | true |
| DH05 | HCM | 30/11/2026 03:00 | 10 | true |
| DH06 | HN | 30/11/2026 01:00 | 5 | true |
| DH07 | HCM | 30/11/2026 01:00 | 10 | false |

`DH07` bị loại do không hoạt động. Thứ tự của sáu đơn còn lại là:

| Vị trí | orderId | Vì sao nằm ở đây? |
| ---: | --- | --- |
| 1 | DH03 | Trong HCM, có hạn sớm nhất |
| 2 | DH02 | Cùng hạn với DH05 và DH01, ưu tiên 10; ID nhỏ hơn DH05 |
| 3 | DH05 | Cùng hạn và mức ưu tiên với DH02, đứng sau theo ID |
| 4 | DH01 | Cùng hạn nhưng ưu tiên 8 |
| 5 | DH06 | Sang nhóm HN; hạn 01:00 sớm nhất trong HN |
| 6 | DH04 | Trong HN, hạn 02:30 |

Thứ tự này **không** cho biết DH03 có hạn sớm hơn DH06 trên toàn mạng; nó ưu tiên gom nhóm vùng. Nếu muốn chọn ba đơn có hạn giao sớm nhất trên toàn mạng, phải dùng một comparator khác có `dueAt` đứng đầu. Việc thay comparator là thay đổi **ý nghĩa đầu ra**, không chỉ thay cách trình bày.

## 5. Cài đặt với Java 17 Collections và Stream API

Ví dụ dùng `record` để tạo dữ liệu đầu vào bất biến và `Comparator` để thể hiện khóa. Phần đọc/parse đã chuẩn hóa `dueAt` thành `Instant`, `priority` thành `int`; các bản ghi lặp ID cần được giải quyết theo quy tắc nguồn trước khi xếp hạng.

~~~java
import java.time.Instant;
import java.util.*;
import java.util.stream.Collectors;

public final class SortingSelection {
    private SortingSelection() {}

    public record Order(
            String orderId,
            String region,
            Instant dueAt,
            int priority,
            boolean active) {}

    private static final Set<String> REGIONS =
            Set.of("HCM", "HN", "DN");

    // Một thứ tự được chốt cho hàng đợi hiển thị theo vùng.
    public static final Comparator<Order> QUEUE_ORDER =
            Comparator.comparing(Order::region)                // ASC
                    .thenComparing(Order::dueAt)                // ASC
                    .thenComparing(
                            Comparator.comparingInt(
                                    (Order o) -> o.priority()).reversed()) // DESC
                    .thenComparing(Order::orderId);             // ASC

    public static Order validate(Order o) {
        Objects.requireNonNull(o, "order");
        if (o.orderId() == null || o.orderId().isBlank()
                || o.region() == null || !REGIONS.contains(o.region())
                || o.dueAt() == null
                || o.priority() < 0 || o.priority() > 10) {
            throw new IllegalArgumentException("Invalid order: " + o);
        }
        return o;
    }

    public static List<Order> sortActive(List<Order> input) {
        Objects.requireNonNull(input, "input");
        return input.stream()
                .map(SortingSelection::validate)
                .filter(Order::active)
                .sorted(QUEUE_ORDER)
                .toList();
    }

    // Top-K theo cùng thứ tự đã chốt, dùng heap giữ ứng viên xấu nhất
    // ở đầu. Dữ liệu phải đã có một dòng duy nhất cho mỗi orderId.
    public static List<Order> firstK(List<Order> input, int k) {
        Objects.requireNonNull(input, "input");
        if (k < 0) throw new IllegalArgumentException("k must be >= 0");
        if (k == 0) return List.of();

        PriorityQueue<Order> worstFirst =
                new PriorityQueue<>(QUEUE_ORDER.reversed());
        for (Order raw : input) {
            Order o = validate(raw);
            if (!o.active()) continue;

            if (worstFirst.size() < k) {
                worstFirst.add(o);
            } else if (QUEUE_ORDER.compare(o, worstFirst.peek()) < 0) {
                worstFirst.poll();
                worstFirst.add(o);
            }
        }
        return worstFirst.stream().sorted(QUEUE_ORDER).toList();
    }

    public static void main(String[] args) {
        Instant t0300 = Instant.parse("2026-11-30T03:00:00Z");
        Instant t0230 = Instant.parse("2026-11-30T02:30:00Z");
        Instant t0100 = Instant.parse("2026-11-30T01:00:00Z");

        List<Order> orders = List.of(
                new Order("DH01", "HCM", t0300, 8, true),
                new Order("DH02", "HCM", t0300, 10, true),
                new Order("DH03", "HCM", t0230, 6, true),
                new Order("DH04", "HN", t0230, 10, true),
                new Order("DH05", "HCM", t0300, 10, true),
                new Order("DH06", "HN", t0100, 5, true),
                new Order("DH07", "HCM", t0100, 10, false));

        List<String> orderedIds = sortActive(orders).stream()
                .map(Order::orderId).toList();
        System.out.println(orderedIds);
        // [DH03, DH02, DH05, DH01, DH06, DH04]

        List<String> selected = firstK(orders, 3).stream()
                .map(Order::orderId).toList();
        System.out.println(selected);
        // [DH03, DH02, DH05]

        Map<String, List<Order>> byRegion = sortActive(orders).stream()
                .collect(Collectors.groupingBy(
                        Order::region,
                        TreeMap::new,
                        Collectors.toList()));
        byRegion.forEach((region, queue) -> System.out.println(
                region + ": " + queue.stream()
                        .map(Order::orderId).toList()));
    }
}
~~~

Lệnh `sortActive` lọc các đơn đang hoạt động **trước** khi sắp. Biểu thức `thenComparing(Comparator.comparingInt(...).reversed())` chỉ đảo chiều **khóa priority**, không đảo toàn bộ bộ khóa. Đặt `.reversed()` sau khi ghép đủ comparator có thể vô tình đảo cả region, dueAt lẫn orderId.

Hàm `firstK` giữ một heap mà phần tử đầu là **ứng viên xấu nhất trong K ứng viên tốt nhất hiện có** theo `QUEUE_ORDER`. Khi gặp đơn tốt hơn đỉnh heap, thay đỉnh. Cuối cùng sắp lại K phần tử để xuất đúng thứ tự. Với K nhỏ, cách này dùng thêm khoảng `O(K)` bộ nhớ cho heap thay vì sắp toàn bộ dữ liệu, và xử lý n bản ghi trong khoảng `O(n log K + K log K)` thời gian. Dữ liệu nguồn đã có trong `List` của ví dụ, nên đây là chi phí **bổ sung** cho phép lựa chọn; đọc stream trực tiếp từ nguồn có thể giảm nhu cầu nạp toàn bộ vào RAM.

**Điều kiện của ví dụ:** `REGIONS` là danh mục minh họa; hệ thống thực phải chốt phiên bản bảng mã. `validate` kiểm tra các trường trọng yếu nhưng **không tự khử trùng orderId**, nên đầu vào phải được giải quyết bản ghi trùng trước. Nếu input có cùng mã đơn nhiều lần, kết quả có thể đếm nhiều lần ngay cả khi comparator đúng.

## 6. Những đặc tính bắt buộc của Comparator

Một comparator nhất quán cần cho ra quan hệ thứ tự phù hợp với quy tắc, và đặc biệt phải có tính **đối xứng về dấu** và **bắc cầu**:

- Nếu `compare(a, b) < 0` thì `compare(b, a) > 0`.
- Nếu `a < b` và `b < c`, phải có `a < c`.
- Nếu `compare(a, b) == 0`, hai đối tượng được comparator xem là ngang hàng trong thứ tự đó; điều này **không nhất thiết** đồng nghĩa `a.equals(b)`.

Nếu comparator không bắc cầu, một số phép sort có thể phát hiện và ném ngoại lệ, hoặc kết quả không đáng tin. Ví dụ comparator phụ thuộc vào `Instant.now()`, giá trị random hoặc dữ liệu có thể thay đổi trong lúc so sánh sẽ khiến cùng cặp phần tử được đánh giá khác nhau ở các thời điểm khác nhau.

### 6.1. Những lỗi triển khai phổ biến

**Dùng phép trừ để so số nguyên:**

~~~java
// Không nên: có thể tràn int ở các giá trị cực trị.
Comparator<Integer> unsafe = (a, b) -> a - b;

// Nên dùng:
Comparator<Integer> safe = Integer::compare;
~~~

Trong ví dụ `priority` có giới hạn 0–10 nên tràn không xảy ra, nhưng dùng `comparingInt` hoặc `Integer.compare` vẫn rõ ràng và tái sử dụng an toàn.

**Cho comparator trả 0 khi khác khóa ID:** comparator chỉ xét `priority` sẽ trả 0 cho nhiều đơn khác nhau. `List.sort` và `Stream.sorted` trên nguồn có thứ tự có thể giữ trật tự tương đối ban đầu của các phần tử ngang hàng, nhưng **không nên dựa vào điều đó** để có thứ tự ổn định qua nguồn phân tán hoặc các lần truy vấn khác nhau. Hãy thêm khóa phá hòa duy nhất.

**Đưa đối tượng có thứ tự ngang hàng vào TreeSet:** `TreeSet` dựa vào comparator để quyết định các phần tử được xem là trùng nhau. Hai đơn khác ID nhưng comparator trả 0 có thể bị giữ lại như **một phần tử**, làm mất bản ghi. Với `TreeMap`, cũng phải đảm bảo khóa so sánh có ý nghĩa đúng với tính duy nhất mong muốn. Khi cần giữ tất cả bản ghi, dùng `List` rồi sort hoặc thiết kế comparator phân biệt được chúng.

**Dùng comparator không thống nhất với equals trong cấu trúc tập hợp có thứ tự:** Java cho phép comparator không nhất quán với `equals`, nhưng hành vi chứa phần tử trong tập hợp có thứ tự sẽ khác kỳ vọng của `Set` thông thường. Phải chốt rõ muốn “duy nhất theo orderId”, “duy nhất theo khóa sort” hay “cho phép nhiều sự kiện có cùng timestamp”.

**Sửa khóa khi đang sort:** dữ liệu hoặc bảng tham chiếu biến đổi trong quá trình so sánh sẽ phá vỡ điều kiện nhất quán. Nên dùng record/đối tượng bất biến, cố định snapshot và chuyển tất cả khóa sang dạng chuẩn trước khi sort.

## 7. Lọc, join, groupBy và lựa chọn kết quả

### 7.1. Lọc trước hay sau?

Trong ví dụ, `active` là điều kiện tư cách. Nếu nghiệp vụ muốn “ba đơn đang hoạt động đầu tiên”, phải **lọc active trước khi `limit(3)`**:

~~~java
List<Order> top3Active = orders.stream()
        .filter(Order::active)
        .sorted(SortingSelection.QUEUE_ORDER)
        .limit(3)
        .toList();
~~~

Nếu lấy 3 đơn đầu tiên rồi mới lọc active, một đơn không hoạt động có thể chiếm một vị trí và đầu ra chỉ còn 2 đơn. Lưu ý đoạn trên giả định dữ liệu đã hợp lệ; mã đầy đủ gọi `validate` trước khi so sánh.

### 7.2. Sort và groupBy

Thứ tự bản ghi trong tập nguồn **không tự động tạo ra thứ tự giữa các nhóm** sau `groupingBy` vì `HashMap` thông thường không đảm bảo thứ tự duyệt khóa. Nếu cần xuất các nhóm theo mã vùng tăng, có thể dùng `TreeMap::new` như ví dụ Java ở trên.

Khi mục tiêu là “chọn top 3 **trong mỗi khu vực**”, quy tắc khác “top 3 **trên toàn bộ**”. Cần nhóm theo khu vực rồi sort bằng bộ khóa **nội bộ** của nhóm:

~~~java
Comparator<Order> withinRegion =
        Comparator.comparing(Order::dueAt)
                .thenComparing(
                        Comparator.comparingInt(
                                (Order o) -> o.priority()).reversed())
                .thenComparing(Order::orderId);

Map<String, List<Order>> top3ByRegion =
        SortingSelection.sortActive(orders).stream()
                .collect(Collectors.groupingBy(
                        Order::region,
                        TreeMap::new,
                        Collectors.collectingAndThen(
                                Collectors.toList(),
                                group -> group.stream()
                                        .sorted(withinRegion)
                                        .limit(3)
                                        .toList())));
~~~

Kết quả top-K theo vùng là kết quả **từng nhóm**, không phải cứ chia danh sách toàn mạng thành nhiều đoạn có kích thước K. Khi join với danh mục hoặc trạng thái giao hàng, phải giải quyết quan hệ một-nhiều và các bản ghi hiệu lực trước khi sort, nếu không một orderId có thể xuất hiện nhiều lần trong top-K.

### 7.3. Sort trước hay sau aggregate?

Với báo cáo “5 khu vực có doanh thu lớn nhất”, thứ tự đúng là:

1. Chuẩn hóa, lọc đơn hợp lệ và giải quyết trùng/hoàn trả theo hợp đồng.
2. **Gom nhóm và cộng doanh thu** cho từng khu vực.
3. **Sắp tổng doanh thu giảm**, thêm mã khu vực làm khóa phá hòa.
4. **Lấy 5 khu vực đầu tiên**.

Nếu sắp các đơn hàng theo số tiền rồi lấy 5 đơn trước khi nhóm, đó là bài toán **5 đơn giá trị cao nhất**, không phải 5 khu vực doanh thu cao nhất. Phép sort và phép aggregate không được tráo vị trí tùy ý khi mục tiêu nghiệp vụ khác nhau.

## 8. Chọn top-K và phân trang đúng quy tắc

### 8.1. Sort toàn bộ và heap

| Chiến lược | Ý tưởng | Chi phí điển hình | Khi phù hợp |
| --- | --- | --- | --- |
| Sort toàn bộ rồi lấy K | `sorted(comparator).limit(K)` | `O(n log n)` thời gian; có thể cần lưu nhiều phần tử | Danh sách nhỏ, cần toàn bộ thứ tự |
| Heap giữ K ứng viên | Duy trì K phần tử tốt nhất | `O(n log K + K log K)`; thêm `O(K)` bộ nhớ | K nhỏ so với n, nguồn lớn |
| Top-K theo nhóm | Mỗi nhóm có heap/top-K riêng | Phụ thuộc số nhóm và K | Xếp hạng theo từng khu vực |
| Cơ sở dữ liệu với index | `ORDER BY ... LIMIT K` trên chỉ mục phù hợp | Phụ thuộc kế hoạch truy vấn và độ chọn lọc | Dữ liệu đã nằm trong database |

Lựa chọn thuật toán **không được thay đổi kết quả cuối cùng** theo hợp đồng. Nếu comparator chưa có khóa phá hòa, hai thuật toán có thể chọn hai bản ghi khác nhau tại ranh giới K mà cả hai đều “bằng nhau” theo các khóa đầu; đây là lý do cần xác định thứ tự toàn phần.

### 8.2. Phân trang: ổn định trước, chọn cursor sau

Sử dụng `OFFSET` để lấy trang thứ hai trong tập dữ liệu có thể thay đổi dễ gây trùng hoặc bỏ sót bản ghi khi có bản ghi mới được thêm vào đầu danh sách. Phân trang theo khóa (*keyset pagination*) có thể tiếp tục từ bộ khóa của phần tử cuối trang trước.

Ví dụ với `region ASC, due_at ASC, priority DESC, order_id ASC`, cursor không thể chỉ lưu `due_at`; cần **đủ cả bốn khóa**, cùng phiên bản hợp đồng và bộ lọc. Để lấy phần sau cursor khi tất cả các trường đều không-null và có thứ tự xác định, điều kiện tiếp nối có thể mô tả như sau:

~~~sql
SELECT order_id, region, due_at, priority
FROM orders
WHERE active = TRUE
  AND (
       region > :last_region
       OR (region = :last_region AND due_at > :last_due_at)
       OR (region = :last_region AND due_at = :last_due_at
           AND priority < :last_priority)
       OR (region = :last_region AND due_at = :last_due_at
           AND priority = :last_priority AND order_id > :last_order_id)
  )
ORDER BY region ASC, due_at ASC, priority DESC, order_id ASC
LIMIT 50;
~~~

Đây là dạng SQL minh họa dùng các giá trị đã chuẩn hóa và cùng quy tắc so sánh của database; khác biệt về collation, null hay kiểu thời gian có thể làm SQL và Java xếp khác nhau. Hợp đồng phân trang phải chốt cả **snapshot/as-of** hoặc chính sách chấp nhận thay đổi dữ liệu giữa hai trang. Keyset không tự ngăn việc bản ghi có khóa sort bị sửa hoặc được chèn mới phía trước cursor.

**Cẩn trọng:** khóa tăng/giảm được trộn trong `ORDER BY` thì điều kiện tiếp nối cũng phải đổi dấu so sánh đúng theo từng thành phần. Trong ví dụ, `priority DESC` nên điều kiện tiếp tục là `priority < :last_priority` khi các khóa đứng trước bằng nhau.

## 9. Batch, streaming và xử lý phân tán

### 9.1. Batch: sort trên tập kết quả đã chốt

Batch phù hợp với báo cáo định kỳ, xuất tệp hoặc tính top-K trên snapshot dữ liệu có điểm kết thúc. Để chạy lại cho kết quả tương đương, cần cố định **source snapshot**, phiên bản schema, luật chuẩn hóa, comparator, bảng tham chiếu và các điều kiện lọc. Nếu cài đặt thay đổi khóa sort hoặc cách xử lý null, nên tăng `sortRuleVersion` hay phiên bản hợp đồng kết quả.

Khi dữ liệu không vừa bộ nhớ, dùng **external sort**: đọc từng phần, sort các run trên đĩa rồi merge theo cùng comparator. Việc chia nhỏ hay đổi số luồng không được làm thay đổi thứ tự theo khóa đã chốt. Có thể dùng index của database hoặc các thư viện chuyên dụng thay vì đưa toàn bộ nguồn vào `List`.

### 9.2. Streaming: thứ tự đọc khác thứ tự sự kiện

Streaming thường nhận dữ liệu bất đồng bộ. Sự kiện đến trước theo **processing time** chưa chắc xảy ra trước theo **event time**. Nếu cần sắp theo thời gian sự kiện, phải quyết định:

- Hệ thống có giữ state để đợi các sự kiện đến muộn không?
- Cửa sổ nào được sắp: 1 phút, 5 phút hay một phiên giao hàng?
- **Watermark** và độ trễ cho phép có ý nghĩa gì khi công bố kết quả?
- Khi sự kiện đến trễ sau khi đã công bố top-K, có phát bản điều chỉnh hoặc thu hồi xếp hạng cũ không?
- Nếu xếp hạng dựa trên trạng thái mới nhất của đơn, mỗi event đính chính có cập nhật đúng vị trí của đơn trong nhóm hay không?

Một stream vô hạn **không thể chờ nhận mọi sự kiện để sort toàn bộ một lần** như danh sách hữu hạn. Thường phải sort trên cửa sổ đã xác định, duy trì top-K theo khóa/trạng thái hoặc xuất kết quả với phiên bản cập nhật.

Ví dụ trong cửa sổ 10 phút, một đơn sự kiện mới có hạn giao sớm hơn đơn đang đứng thứ ba sẽ đẩy một đơn khỏi top 3. Nếu sink chỉ append mỗi lần cập nhật, danh sách sẽ chứa các bản ghi cũ lẫn mới. Cần định nghĩa output theo snapshot/cửa sổ và cập nhật bằng khóa, retract hoặc giao dịch tương ứng.

### 9.3. Phân tán: local sort chưa phải global sort

Trong hệ thống phân tán, mỗi partition có thể được sort cục bộ nhưng khi hợp nhất nhiều partition, đầu ra chưa chắc có **thứ tự toàn cục**. Ví dụ partition A chứa hạn 09:00 và 11:00; partition B chứa 08:00 và 10:00. Nối hai kết quả đã sort sẽ tạo 09:00, 11:00, 08:00, 10:00, **không phải thứ tự tăng toàn cục**. Cần dùng merge theo comparator, phân vùng theo khoảng khóa, hoặc một bước sort toàn cục phù hợp engine.

Một bài toán top-K toàn cục có thể lấy top-K **cục bộ của từng partition** theo cùng comparator rồi merge để chọn top-K toàn cục, miễn là không lọc sai ứng viên, dữ liệu được phân hoạch và tập khóa đã cố định. Nếu comparator chỉ xác định thứ tự từng phần và thiếu khóa phá hòa, các partition có thể chọn các phần tử ranh giới khác nhau khi retry. Bổ sung ID ổn định giúp kết quả nhất quán.

Backpressure và giới hạn tài nguyên cần được tính đến: buffer sort/window lớn có thể tiêu thụ nhiều bộ nhớ, dữ liệu đến nhanh hơn xử lý khiến độ trễ tăng. Có thể dùng heap K, quản lý trạng thái theo cửa sổ, spill ra đĩa, checkpoint và giới hạn cửa sổ. Khi lỗi hoặc rebalance, checkpoint phải lưu đủ tiến độ và trạng thái top-K để không mất ứng viên hoặc cộng lặp.

## 10. Kiểm chứng thứ tự và điều kiện kết quả tương đương

Một phép sort có thể trả đủ số bản ghi nhưng sai thứ tự. Cần kiểm tra ít nhất ba nhóm điều kiện:

1. **Tính đúng của tập đầu vào:** số lượng bản ghi đủ điều kiện, số bị loại và khóa duy nhất sau dedup phải khớp hợp đồng.
2. **Tính đúng của thứ tự:** với mọi cặp kề nhau `a_i`, `a_{i+1}` trong kết quả, `compare(a_i, a_{i+1}) <= 0`; các khóa phá hòa đúng miền.
3. **Tính ổn định và tái lập:** cùng snapshot, comparator và tham số cho cùng thứ tự ID; đổi thứ tự đầu vào hoặc partition không thay đổi kết quả theo hợp đồng.

### 10.1. Ma trận kiểm thử

| Tình huống | Kỳ vọng |
| --- | --- |
| Hai đơn khác region | So theo region trước, bất kể hạn ở nhóm khác |
| Cùng region, khác hạn | Hạn sớm đứng trước |
| Cùng region và hạn, khác priority | Priority cao đứng trước |
| Cùng region, hạn và priority | orderId tăng quyết định thứ tự |
| Điểm ưu tiên bằng 0 hoặc 10 | Xử lý đúng miền, không đảo do phép trừ |
| orderId trùng trong đầu vào | Phát hiện/giải quyết theo hợp đồng, không âm thầm đưa hai dòng |
| Thiếu dueAt hoặc sai schema | Được xử lý trước khi sort, không tự đặt hạn giả |
| Chuỗi thời gian có offset khác nhưng cùng instant | So theo cùng thời điểm sau chuẩn hóa |
| String mã vùng khác hoa/thường | Chuẩn hóa theo hợp đồng trước khi so |
| Chuỗi priority `"10"` và `"9"` | Parse số, không so từ điển |
| Đảo thứ tự input | Chuỗi orderId sau sort không đổi |
| Chia dữ liệu qua nhiều partition | Merge cho cùng thứ tự toàn cục nếu yêu cầu |
| Lấy top-K | Cùng K phần tử tốt nhất theo thứ tự đã chốt |
| Trang kế tiếp ở keyset | Không lặp/bỏ sót trong snapshot tĩnh |
| Thay rule version hoặc bảng tham chiếu | Báo thay đổi hợp đồng, không so như cùng phiên bản |

### 10.2. Ví dụ kiểm thử bằng Java

~~~java
import java.util.List;

// Đặt trong phương thức kiểm thử với danh sách orders ở ví dụ trên.
List<SortingSelection.Order> result =
        SortingSelection.sortActive(orders);

List<String> ids = result.stream()
        .map(SortingSelection.Order::orderId).toList();

if (!ids.equals(List.of(
        "DH03", "DH02", "DH05", "DH01", "DH06", "DH04"))) {
    throw new AssertionError("Unexpected order: " + ids);
}

for (int i = 1; i < result.size(); i++) {
    if (SortingSelection.QUEUE_ORDER.compare(
            result.get(i - 1), result.get(i)) > 0) {
        throw new AssertionError("Not sorted at index " + i);
    }
}

List<String> top3 = SortingSelection.firstK(orders, 3).stream()
        .map(SortingSelection.Order::orderId).toList();
if (!top3.equals(ids.subList(0, 3))) {
    throw new AssertionError("Top-K differs from full sort");
}
~~~

Đoạn test minh họa cần đặt trong phương thức có biến `orders`; trong dự án thực nên dùng framework kiểm thử như JUnit. Test `compare(a, b) <= 0` là điều kiện cần cho danh sách đã xếp; cần **kiểm thêm tập ID** để bảo đảm không thiếu bản ghi, không chỉ đúng thứ tự của những dòng còn lại.

### 10.3. Các bất biến vận hành

- Cùng tập bản ghi và comparator cố định, chuỗi `orderId` sau sort là xác định khi khóa phá hòa duy nhất.
- Sắp xếp **không** tự thêm, xóa, khử trùng hoặc thay đổi giá trị từng bản ghi.
- `firstK` trả không quá K dòng và trùng tiền tố K phần tử của danh sách sort toàn bộ, khi dùng cùng phạm vi đầu vào.
- Nếu thực hiện top-K theo từng nhóm, số lượng ở mỗi nhóm không vượt K và mọi bản ghi được gán đúng nhóm.
- Thứ tự được công bố không bị thay đổi ngầm bởi locale mặc định, múi giờ, phiên bản danh mục hay số worker.
- Với phân trang trên snapshot bất biến, hợp các trang theo cursor cho ra đúng tập kết quả, không lặp hoặc bỏ sót khóa.

## 11. Bài tự kiểm tra: chọn khóa nào là đúng?

Một hệ thống theo dõi việc xử lý hồ sơ. Yêu cầu: **“Trong mỗi phòng ban, hồ sơ đến hạn trước được xử lý trước; nếu hai hồ sơ cùng hạn thì hồ sơ khẩn cấp hơn trước; nếu vẫn hòa thì mã hồ sơ tăng dần. Chỉ xếp hồ sơ chưa hoàn tất.”**

**Câu hỏi 1.** Hãy viết bộ khóa: `department ASC, deadline ASC, urgency DESC, caseId ASC`, sau khi lọc `completed = false`. Trong đó department được dùng để nhóm/xuất theo phòng ban; nếu mỗi phòng ban có hàng đợi riêng, comparator bên trong nhóm không cần chứa department.

**Câu hỏi 2.** Nếu một hồ sơ HN có hạn sớm hơn hồ sơ HCM, bộ khóa trên có luôn đưa HN lên trước HCM không? **Không.** Đây là danh sách theo phòng ban; khóa department đứng đầu. Muốn hàng đợi chung với hạn sớm nhất toàn công ty, phải đổi thứ tự khóa.

**Câu hỏi 3.** Hai hồ sơ cùng phòng ban, cùng hạn, cùng độ khẩn nhưng khác `caseId` thì cần làm gì? **Sắp theo caseId tăng** để top-K và phân trang có kết quả xác định.

**Câu hỏi 4.** Hồ sơ thiếu deadline có nên được xem như hạn ngày mai? **Chỉ khi** có quy tắc nghiệp vụ cho phép và ghi được nguồn gốc của hạn mặc định. Nếu không, phải đưa vào nhánh lỗi/chờ bổ sung thay vì tự tạo một thứ tự giả.

**Câu hỏi 5.** Lấy top 5 hồ sơ toàn công ty rồi tách theo phòng ban có tương đương top 5 của **mỗi** phòng ban không? **Không.** Top-K toàn cục và top-K theo nhóm là hai kết quả khác nhau.

**Câu hỏi 6.** Một job phân tán sort từng partition nhưng chỉ ghép các tệp kết quả liên tiếp có tạo thứ tự toàn cục không? **Không đảm bảo.** Cần merge hoặc range partition theo cùng bộ khóa sắp xếp, hoặc sử dụng chức năng global sort của engine.

Khi thiết kế bước **sắp xếp và lựa chọn**, hãy xác định rõ **đối tượng được xét, thứ tự ưu tiên giữa các khóa, chiều của từng khóa, quy tắc phá hòa, xử lý dữ liệu không hợp lệ, phạm vi toàn cục hay theo nhóm và sự ổn định giữa các lần chạy**. Sau khi những điều kiện này được kiểm thử, Java Comparator, Stream.sorted, top-K, phân trang và cơ chế xử lý batch/streaming/phân tán mới trả lại danh sách đúng với quyết định nghiệp vụ.
