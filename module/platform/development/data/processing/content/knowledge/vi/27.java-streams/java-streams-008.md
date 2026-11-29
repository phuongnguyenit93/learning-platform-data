# Sử dụng takeWhile và dropWhile theo thứ tự nguồn

> **Chương:** Java Stream  
> **Module:** DATA_PROCESSING  
> **Mục tiêu:** Hiểu ngữ nghĩa tiền tố của Stream.takeWhile và Stream.dropWhile trong Java 9+, phân biệt chúng với filter, limit và skip; chọn đúng theo thứ tự nguồn, event time, source offset và cutoff. Áp dụng Java 17 Collections/Stream API cho batch, streaming và xử lý phân tán, đồng thời bảo toàn dữ liệu, checkpoint và khả năng đối soát.

Một pipeline đọc các sự kiện theo thứ tự source offset. Ta cần lấy những bản ghi trước một mốc hoặc bỏ một phần đã xử lý. Java Stream API có hai phép toán **takeWhile** và **dropWhile**. Nhưng cả hai **không** lọc tất cả phần tử theo điều kiện như filter: với nguồn có thứ tự, chúng chỉ xử lý **đoạn liên tiếp ở đầu luồng** và xác định ranh giới tại phần tử đầu tiên không thỏa điều kiện.

Nếu một sự kiện cũ đến muộn sau sự kiện mới, takeWhile sẽ bỏ sót nó khi tìm tất cả sự kiện cũ; dropWhile có thể giữ nó dù mục tiêu là loại mọi sự kiện cũ. Sai lầm này dẫn đến thiếu dữ liệu, phân nhóm sai và cursor/checkpoint không nhất quán.

**Nguyên tắc:** Dùng takeWhile/dropWhile để cắt **tiền tố theo một encounter order đã xác định**. Muốn phân loại mọi bản ghi theo điều kiện, hãy dùng filter/partitioning hoặc chứng minh nguồn đã có thứ tự đơn điệu theo điều kiện ấy.

## 1. TakeWhile và dropWhile trong Java

Hai phương thức được bổ sung từ Java 9 và có sẵn trong Java 17:

~~~java
Stream<T> takeWhile(Predicate<? super T> predicate);
Stream<T> dropWhile(Predicate<? super T> predicate);
~~~

Với stream **có encounter order**:

- **takeWhile(p):** Lấy tiền tố dài nhất liên tiếp từ đầu stream, chỉ gồm các phần tử thỏa p. Dừng ở phần tử đầu tiên không thỏa và không trả phần tử đó.
- **dropWhile(p):** Bỏ tiền tố dài nhất liên tiếp từ đầu stream, chỉ gồm các phần tử thỏa p. Kể từ phần tử đầu tiên không thỏa, **giữ tất cả phần tử còn lại**, kể cả phần tử lại thỏa p về sau.

~~~java
List<Integer> numbers = List.of(2, 4, 6, 7, 8, 10);

List<Integer> taken = numbers.stream()
    .takeWhile(n -> n % 2 == 0)
    .toList();

List<Integer> dropped = numbers.stream()
    .dropWhile(n -> n % 2 == 0)
    .toList();

List<Integer> filtered = numbers.stream()
    .filter(n -> n % 2 == 0)
    .toList();

System.out.println(taken);    // [2, 4, 6]
System.out.println(dropped);  // [7, 8, 10]
System.out.println(filtered); // [2, 4, 6, 8, 10]
~~~

Phần tử **7** là ranh giới. Sau 7, takeWhile không “khởi động lại” để lấy 8 và 10; dropWhile không tiếp tục bỏ những phần tử chẵn nằm sau 7.

~~~mermaid
flowchart LR
    A["2: true"] --> B["4: true"]
    B --> C["6: true"]
    C --> D["7: false, ranh giới"]
    D --> E["8: true"]
    E --> F["10: true"]
~~~

| Thao tác | Kết quả | Ý nghĩa |
| --- | --- | --- |
| takeWhile(even) | 2,4,6 | Tiền tố đúng liên tục |
| dropWhile(even) | 7,8,10 | Hậu tố sau tiền tố đã bỏ |
| filter(even) | 2,4,6,8,10 | Tất cả phần tử chẵn |
| filter(odd) | 7 | Tất cả phần tử lẻ |

**dropWhile(even) không tương đương filter(odd).**

## 2. Encounter order: “Thứ tự nguồn” là gì?

*Encounter order* là thứ tự logic mà nguồn Stream có và các phép toán trung gian có thể giữ hoặc tạo ra. Nó không nhất thiết là thứ tự **thực thi lambda trên threads**, cũng không mặc nhiên là thứ tự **event time** của dữ liệu.

| Nguồn/thao tác | Encounter order | Ghi chú |
| --- | --- | --- |
| List.stream() | Có, theo thứ tự List | Thích hợp cắt theo vị trí nguồn |
| Arrays.stream() | Có, theo thứ tự chỉ số | Có thứ tự xác định |
| LinkedHashSet.stream() | Có, theo thứ tự duyệt | Đã loại phần tử equals nhau |
| TreeSet/SortedSet.stream() | Có, theo comparator | Comparator phải phản ánh khóa mong muốn |
| HashSet.stream() | Không được bảo đảm | Không suy từ thứ tự tình cờ của lần chạy |
| HashMap.entrySet().stream() | Không được bảo đảm | Không dùng để xác định tiền tố nghiệp vụ |
| Stream.sorted(comparator) | Tạo stream ordered theo comparator | Có chi phí và thay đổi order |
| Stream.unordered() | Bỏ ràng buộc encounter order | Có thể làm thay đổi semantic result |
| Stream từ broker/file adapter | Tùy đặc tả Spliterator | Phải kiểm tra contract của adapter |

Một List sắp theo **source offset** không có nghĩa được sắp theo **eventTime**. Một parallel stream bắt đầu từ List vẫn có encounter order logic ngay cả khi nhiều phần tử được xử lý đồng thời.

### 2.1. Không dựa vào thứ tự tình cờ của HashSet

~~~java
Set<Integer> set = new HashSet<>(List.of(1, 2, 3, 4));

List<Integer> prefix = set.stream()
    .takeWhile(n -> n < 3)
    .toList();

// Không được kết luận tiền tố luôn là [1, 2].
// HashSet không cung cấp hợp đồng encounter order.
~~~

Nếu cần thứ tự xác định, dùng một nguồn ordered hoặc áp sorted với comparator phù hợp, rồi kiểm tra xem chi phí sort và việc thay đổi thứ tự có được phép hay không.

## 3. Quy tắc tiền tố và bất biến

Với nguồn có thứ tự \(S=[x_0,x_1,\ldots,x_{n-1}]\) và predicate \(p\), gọi \(k\) là vị trí đầu tiên khiến \(p(x_k)=false\); nếu không có thì \(k=n\).

Khi đó:

\[
\operatorname{takeWhile}(S,p)=[x_0,\ldots,x_{k-1}]
\]

\[
\operatorname{dropWhile}(S,p)=[x_k,\ldots,x_{n-1}].
\]

Với một List hữu hạn, không đổi giữa hai lần đọc và predicate thuần, không có side effects:

\[
|S|=|\operatorname{takeWhile}(S,p)|+
|\operatorname{dropWhile}(S,p)|.
\]

Nếu nối theo thứ tự tiền tố + hậu tố từ cùng snapshot thì khôi phục được S. Đó là **phân cắt theo ranh giới ở đầu nguồn**, không phải phân loại toàn bộ dữ liệu theo tính đúng/sai của predicate.

### 3.1. Predicate không cần đơn điệu để API chạy

takeWhile và dropWhile vẫn có ý nghĩa khi điều kiện đúng, sai rồi đúng trở lại. Nhưng để chúng tương đương với “lấy mọi bản ghi trước cutoff” và “giữ mọi bản ghi từ cutoff”, ta cần **predicate đơn điệu theo encounter order**:

> Sau khi gặp phần tử đầu tiên không thỏa, không còn phần tử nào thỏa ở phía sau.

Nếu dữ liệu sắp theo eventTime tăng dần và điều kiện eventTime trước 09:05, tính chất này đúng. Nếu eventTime có thể lùi, tính chất không còn.

### 3.2. Những tình huống biên

| Dữ liệu | takeWhile(p) | dropWhile(p) |
| --- | --- | --- |
| List rỗng | Rỗng | Rỗng |
| Phần tử đầu tiên sai | Rỗng | Toàn bộ |
| Tất cả đúng | Toàn bộ | Rỗng |
| Đúng → sai → đúng | Chỉ phần đầu đúng | Từ phần sai đầu tiên tới hết |
| p luôn false | Rỗng | Toàn bộ |
| p luôn true | Toàn bộ | Rỗng |

Không có thao tác nào “quay lại” vùng tiền tố khi gặp một phần tử đúng sau ranh giới.

## 4. Phân biệt với filter, limit, skip, partitioningBy

| Phép toán | Mục đích | Khi nào có ích |
| --- | --- | --- |
| takeWhile(p) | Lấy một tiền tố thỏa p | Tiền tố trước cursor/cutoff trong nguồn đã sắp |
| dropWhile(p) | Bỏ tiền tố thỏa p | Bỏ một đoạn đầu theo nguồn đã sắp |
| filter(p) | Giữ tất cả phần tử thỏa p | Phân loại không yêu cầu các phần tử liên tiếp |
| limit(n) | Lấy nhiều nhất n phần tử đầu | Phân trang theo số lượng trên ordered source |
| skip(n) | Bỏ n phần tử đầu | Bỏ theo vị trí/số lượng, không theo nội dung |
| partitioningBy(p) | Chia toàn bộ đầu vào thành hai nhóm true/false | Muốn hai nhánh phân loại theo điều kiện |
| sorted(comparator) | Tạo thứ tự được xác định | Cần biến điều kiện thành tiền tố đơn điệu |

~~~java
List<Integer> source = List.of(1, 2, 3, 4, 5, 6);

System.out.println(source.stream()
    .takeWhile(n -> n < 4).toList()); // [1,2,3]

System.out.println(source.stream()
    .dropWhile(n -> n < 4).toList()); // [4,5,6]

System.out.println(source.stream()
    .limit(3).toList()); // [1,2,3]

System.out.println(source.stream()
    .skip(3).toList()); // [4,5,6]
~~~

Các kết quả trùng nhau ở ví dụ này vì dữ liệu đã sắp. Nếu thêm số 0 ở cuối, filter(n<4) lấy thêm 0, còn takeWhile(n<4) vẫn dừng ở 4.

### 4.1. Thứ tự các phép toán có ý nghĩa

~~~java
List<Integer> values = List.of(4, 9, 1, 2);

// Filter trước takeWhile đã đổi thành phần tử
// được dùng để xác định ranh giới.
List<Integer> a = values.stream()
    .filter(n -> n < 5)
    .takeWhile(n -> n < 3)
    .toList(); // []

// takeWhile trước filter dùng cả phần tử 9
// để xác định điểm dừng của tiền tố.
List<Integer> b = values.stream()
    .takeWhile(n -> n < 5)
    .filter(n -> n < 3)
    .toList(); // []
~~~

Hai dòng vừa rồi cho kết quả rỗng nhưng **lý do khác nhau**: trong a, phần tử đầu được filter giữ là 4 và đã không đạt n<3; trong b, takeWhile nhận 4 rồi dừng ở 9, filter sau đó loại 4. Đừng hoán đổi thứ tự phép toán nếu chưa chứng minh tương đương trên mọi dữ liệu.

Một ví dụ tạo kết quả khác:

~~~java
List<Integer> x = List.of(1, 9, 2, 3);

// Filter trước: [1,2,3] -> takeWhile(<3) => [1,2]
List<Integer> c = x.stream()
    .filter(n -> n < 5)
    .takeWhile(n -> n < 3)
    .toList();

// Take trước: [1] -> filter(<5) => [1]
List<Integer> d = x.stream()
    .takeWhile(n -> n < 3)
    .filter(n -> n < 5)
    .toList();
~~~

**Lưu ý quan trọng:** Predicate nên thuần, không gọi external API hay dùng mutable counters trong filter/takeWhile. Số lần callback chạy có thể bị tối ưu hoặc thay đổi với parallel evaluation.

## 5. Source offset và event time là hai thứ tự khác nhau

Trong pipeline xử lý dữ liệu, người học rất dễ hiểu “thứ tự nguồn” thành “thứ tự thời gian sự kiện”.

Một log partition có offsets tăng nhưng eventTime không nhất thiết tăng:

~~~text
offset 100 -> eventTime 09:00
offset 101 -> eventTime 09:02
offset 102 -> eventTime 09:04
offset 103 -> eventTime 09:05
offset 104 -> eventTime 09:03  (event cũ đến sau)
offset 105 -> eventTime 09:07
offset 106 -> eventTime 09:04  (event cũ đến sau)
~~~

Với điều kiện eventTime nhỏ hơn 09:05:

- takeWhile theo **offset order** dừng tại offset 103.
- dropWhile theo **offset order** giữ offset 103 và cả offsets 104,106, dù chúng có eventTime cũ.
- filter theo eventTime xem từng phần tử, không bỏ sót offsets 104,106.
- Nếu sorted theo eventTime trước takeWhile, thứ tự được thay đổi và ranh giới được xác định theo một trục khác.

### 5.1. Không dùng eventTime để suy ra offset commit

Một phép sorted có thể đưa offset 108 lên trước offset 101 vì timestamp sớm hơn. Không lấy **max offset đã nhìn thấy** sau khi sort để làm cursor nguồn: các offset nhỏ hơn vẫn có thể chưa xử lý hoặc chưa commit.

Offset dùng để quản lý tiến độ đọc/khôi phục theo **source partition**, còn eventTime dùng để gán cửa sổ thời gian nghiệp vụ. Chúng phải được theo dõi và đối soát **riêng**.

### 5.2. Không dùng offset làm event-time watermark

Broker có thể bảo đảm thứ tự message trong mỗi partition nhưng không bảo đảm thứ tự eventTime trên mọi partition. Producer mạng chậm, cập nhật lịch sử và backfill đều có thể gửi sự kiện cũ ở offset mới.

Một event cũ tới muộn không mặc nhiên là poison. Nó có thể cần được chấp nhận trong allowed lateness, chuyển late side output hoặc tạo correction theo hợp đồng window.

## 6. Điều kiện để cắt bằng takeWhile/dropWhile an toàn

Muốn dùng takeWhile(e -> e.key() < boundary) làm tương đương với “mọi bản ghi trước mốc”, cần kiểm tra:

1. Nguồn **có encounter order được bảo đảm**.
2. Predicate là **đơn điệu theo thứ tự đó**: sau phần tử false đầu tiên, không có phần tử true.
3. Ranh giới **inclusive/exclusive** rõ, đặc biệt tại timestamp bằng cutoff.
4. Timezone, precision và normalize của khóa thời gian cố định.
5. Nếu timestamp bằng nhau, comparator dùng tiebreak có ngữ nghĩa hoặc trình bày ổn định.
6. Predicate thuần, không gọi clock/random/lookup mutable.
7. Cùng input snapshot/range được dùng cho hai nhánh so sánh.
8. Không thay đổi thứ tự bằng unordered, shuffle, HashSet hoặc nguồn không có ordering contract.
9. Bộ dữ liệu hữu hạn nếu chọn sort toàn bộ bằng Stream.sorted.
10. Nếu cần commit nguồn, luôn dùng **progress an toàn** độc lập với thứ tự eventTime.

Ví dụ: một List chứa records của **một partition**, đã sắp tăng theo offset:

~~~java
List<Event> beforeCursor = records.stream()
    .takeWhile(e -> e.offset() < 104L)
    .toList();

List<Event> atOrAfterCursor = records.stream()
    .dropWhile(e -> e.offset() < 104L)
    .toList();
~~~

Ở đây offset là khóa đơn điệu theo encounter order. Nhưng trên các partitions khác nhau, offset 104 ở partition A không so trực tiếp với 104 ở partition B để lập một cursor chung.

## 7. Fixture: Một snapshot, hai kiểu thứ tự và một cutoff

Bộ dữ liệu gồm **9 event duy nhất** của cùng một partition, offsets 100–108. Mỗi event có amount USD đúng hai chữ số. Mốc sự kiện là **2026-11-28T09:05:00Z**; “trước cutoff” nghĩa là eventTime **nhỏ hơn** mốc đó, không lấy giá trị bằng.

| Offset | eventId | eventTime (UTC) | Amount USD | Trước cutoff? |
| ---: | --- | --- | ---: | --- |
| 100 | E01 | 09:00 | 10.00 | Có |
| 101 | E02 | 09:02 | 20.00 | Có |
| 102 | E03 | 09:04 | 30.00 | Có |
| 103 | E04 | 09:05 | 40.00 | Không, bằng cutoff |
| 104 | E05 | 09:03 | 50.00 | Có, đến sau |
| 105 | E06 | 09:07 | 60.00 | Không |
| 106 | E07 | 09:04 | 70.00 | Có, đến sau |
| 107 | E08 | 09:08 | 80.00 | Không |
| 108 | E09 | 09:01 | 90.00 | Có, đến sau |

### 7.1. Kết quả theo source offset encounter order

- **takeWhile(eventTime trước 09:05):** E01, E02, E03 = **3 events**, tổng **60.00 USD**.
- **dropWhile(eventTime trước 09:05):** E04, E05, E06, E07, E08, E09 = **6 events**, tổng **390.00 USD**.
- **filter(eventTime trước 09:05):** E01, E02, E03, E05, E07, E09 = **6 events**, tổng **270.00 USD**.
- **filter(eventTime từ 09:05 trở đi):** E04, E06, E08 = **3 events**, tổng **180.00 USD**.

Ba sự kiện E05, E07, E09 có eventTime trước cutoff nhưng nằm **sau điểm dừng đầu tiên** trong source order. Tổng của chúng là **50+70+90=210.00 USD**. Cả ba được dropWhile giữ lại dù chúng thỏa predicate ban đầu.

### 7.2. Sắp theo eventTime rồi mới cắt

Với snapshot hữu hạn được sorted theo (eventTime,offset), thứ tự trở thành:

~~~text
E01 09:00 offset100
E09 09:01 offset108
E02 09:02 offset101
E05 09:03 offset104
E03 09:04 offset102
E07 09:04 offset106
E04 09:05 offset103
E06 09:07 offset105
E08 09:08 offset107
~~~

- takeWhile trước cutoff: **6 events, 270.00 USD**.
- dropWhile trước cutoff: **3 events, 180.00 USD**.

Đây là phân đôi đúng **theo eventTime đã sắp** trên snapshot. Nhưng không nên dùng thứ tự này để commit source offsets; đồng thời sort toàn bộ dữ liệu của stream vô hạn không phải một lựa chọn khả thi.

### 7.3. Cắt theo cursor offset 104

Vẫn trên List nguồn theo offset tăng dần:

- takeWhile(offset < 104): offsets 100–103 = **4 events, 100.00 USD**.
- dropWhile(offset < 104): offsets 104–108 = **5 events, 350.00 USD**.

Đây là **ranh giới vị trí nguồn** chứ không phải ranh giới eventTime. Trong 100.00 USD đầu có E04 đúng bằng cutoff thời gian, nên không gọi tổng đó là doanh thu “trước 09:05”.

### 7.4. Các bất biến đối soát

\[
N_{\mathrm{raw}}=9,\qquad T_{\mathrm{raw}}=450.00\ \mathrm{USD}.
\]

Theo tiền tố source order:

\[
3+6=9,\qquad 60.00+390.00=450.00.
\]

Theo phân loại thời gian toàn snapshot:

\[
6+3=9,\qquad 270.00+180.00=450.00.
\]

Theo cursor offset:

\[
4+5=9,\qquad 100.00+350.00=450.00.
\]

**Tổng toàn cục giống nhau chưa đủ để kết luận các nhánh đúng nghiệp vụ.** Phải đối chiếu cả tập eventIds/offsets và mốc thời gian.

## 8. Java 17: Chạy cùng dữ liệu qua takeWhile, dropWhile, filter và sorted

Chương trình dưới đây là ví dụ **đầy đủ, tự chứa** để học viên lưu thành TakeDropWhileSourceOrderDemo.java và chạy bằng Java 17. Nó dùng List làm snapshot đầu vào theo offset. Các khoản tiền là BigDecimal để giữ giá trị chính xác, không dùng double.

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.Instant;
import java.util.Comparator;
import java.util.List;
import java.util.Map;
import java.util.function.Predicate;
import java.util.stream.Collectors;
import java.util.stream.Stream;

public class TakeDropWhileSourceOrderDemo {
    record Event(
        long offset,
        String eventId,
        Instant eventTime,
        BigDecimal amount
    ) {}

    static Event e(
            long offset,
            String eventId,
            String clockTime,
            String amount) {
        Instant time = Instant.parse(
            "2026-11-28T" + clockTime + ":00Z"
        );
        BigDecimal value = new BigDecimal(amount)
            .setScale(2, RoundingMode.UNNECESSARY);

        if (value.signum() <= 0) {
            throw new IllegalArgumentException(
                "Expected positive amount"
            );
        }

        return new Event(offset, eventId, time, value);
    }

    static List<String> ids(List<Event> events) {
        return events.stream()
            .map(Event::eventId)
            .toList();
    }

    static BigDecimal sum(List<Event> events) {
        return events.stream()
            .map(Event::amount)
            .reduce(
                new BigDecimal("0.00"),
                BigDecimal::add
            );
    }

    static void check(
            List<Event> actual,
            String expectedTotal,
            String... expectedIds) {
        List<String> expected = List.of(expectedIds);
        BigDecimal expectedMoney =
            new BigDecimal(expectedTotal);

        if (!ids(actual).equals(expected)
                || sum(actual).compareTo(expectedMoney) != 0) {
            throw new AssertionError(
                "Expected " + expected + " / "
                + expectedMoney + " but got "
                + ids(actual) + " / " + sum(actual)
            );
        }
    }

    static void print(String name, List<Event> events) {
        System.out.println(
            name + "=" + ids(events)
            + " count=" + events.size()
            + " amount=" + sum(events)
        );
    }

    public static void main(String[] args) {
        // Cùng một partition: source offsets tăng liên tục.
        List<Event> source = List.of(
            e(100, "E01", "09:00", "10.00"),
            e(101, "E02", "09:02", "20.00"),
            e(102, "E03", "09:04", "30.00"),
            e(103, "E04", "09:05", "40.00"),
            e(104, "E05", "09:03", "50.00"),
            e(105, "E06", "09:07", "60.00"),
            e(106, "E07", "09:04", "70.00"),
            e(107, "E08", "09:08", "80.00"),
            e(108, "E09", "09:01", "90.00")
        );

        for (int i = 1; i < source.size(); i++) {
            if (source.get(i - 1).offset()
                    >= source.get(i).offset()) {
                throw new AssertionError(
                    "Input must be ordered by offset"
                );
            }
        }

        Instant cutoff = Instant.parse(
            "2026-11-28T09:05:00Z"
        );
        Predicate<Event> beforeCutoff = event ->
            event.eventTime().isBefore(cutoff);

        // A: Cắt theo tiền tố source-offset order.
        List<Event> sourceTake = source.stream()
            .takeWhile(beforeCutoff)
            .toList();

        List<Event> sourceDrop = source.stream()
            .dropWhile(beforeCutoff)
            .toList();

        // B: Phân loại trên TOÀN BỘ snapshot.
        List<Event> filteredBefore = source.stream()
            .filter(beforeCutoff)
            .toList();

        List<Event> filteredAtOrAfter = source.stream()
            .filter(beforeCutoff.negate())
            .toList();

        // Những event cũ mà dropWhile vẫn giữ lại.
        List<Event> oldInDrop = sourceDrop.stream()
            .filter(beforeCutoff)
            .toList();

        // C: Sắp theo eventTime, có tie-break bằng offset.
        List<Event> byEventTime = source.stream()
            .sorted(
                Comparator.comparing(Event::eventTime)
                    .thenComparingLong(Event::offset)
            )
            .toList();

        List<Event> sortedTake = byEventTime.stream()
            .takeWhile(beforeCutoff)
            .toList();

        List<Event> sortedDrop = byEventTime.stream()
            .dropWhile(beforeCutoff)
            .toList();

        // D: Cursor theo OFFSET, không phải eventTime.
        long nextOffset = 104L;
        List<Event> cursorTake = source.stream()
            .takeWhile(e -> e.offset() < nextOffset)
            .toList();

        List<Event> cursorDrop = source.stream()
            .dropWhile(e -> e.offset() < nextOffset)
            .toList();

        // E: partitioningBy phân loại mọi phần tử.
        Map<Boolean, List<Event>> partitions =
            source.stream().collect(
                Collectors.partitioningBy(beforeCutoff)
            );
        if (!partitions.get(true).equals(filteredBefore)
                || !partitions.get(false).equals(
                    filteredAtOrAfter)) {
            throw new AssertionError(
                "Partitioning mismatch"
            );
        }

        // F: Chứng minh hai nhánh prefix/suffix ghép
        // lại đúng source trên cùng snapshot bất biến.
        List<Event> reconstructed = Stream.concat(
            sourceTake.stream(),
            sourceDrop.stream()
        ).toList();

        if (!reconstructed.equals(source)
                || sourceTake.size() + sourceDrop.size()
                    != source.size()
                || sum(sourceTake).add(sum(sourceDrop))
                    .compareTo(sum(source)) != 0) {
            throw new AssertionError(
                "Prefix/suffix invariant failed"
            );
        }

        // Golden fixture: xác nhận cả ID, thứ tự và số tiền.
        check(sourceTake, "60.00",
            "E01", "E02", "E03");
        check(sourceDrop, "390.00",
            "E04", "E05", "E06",
            "E07", "E08", "E09");

        check(filteredBefore, "270.00",
            "E01", "E02", "E03",
            "E05", "E07", "E09");
        check(filteredAtOrAfter, "180.00",
            "E04", "E06", "E08");

        check(oldInDrop, "210.00",
            "E05", "E07", "E09");

        check(sortedTake, "270.00",
            "E01", "E09", "E02",
            "E05", "E03", "E07");
        check(sortedDrop, "180.00",
            "E04", "E06", "E08");

        check(cursorTake, "100.00",
            "E01", "E02", "E03", "E04");
        check(cursorDrop, "350.00",
            "E05", "E06", "E07", "E08", "E09");

        check(source, "450.00",
            "E01", "E02", "E03", "E04", "E05",
            "E06", "E07", "E08", "E09");

        System.out.println(
            "raw=" + source.size()
            + " total=" + sum(source)
        );
        print("sourceTake", sourceTake);
        print("sourceDrop", sourceDrop);
        print("filterBefore", filteredBefore);
        print("filterAtOrAfter", filteredAtOrAfter);
        print("oldInDrop", oldInDrop);
        print("sortedTake", sortedTake);
        print("sortedDrop", sortedDrop);
        print("cursorTake", cursorTake);
        print("cursorDrop", cursorDrop);
        System.out.println("checks=PASS");
    }
}
~~~

### 8.1. Đầu ra dự kiến

~~~text
raw=9 total=450.00
sourceTake=[E01, E02, E03] count=3 amount=60.00
sourceDrop=[E04, E05, E06, E07, E08, E09] count=6 amount=390.00
filterBefore=[E01, E02, E03, E05, E07, E09] count=6 amount=270.00
filterAtOrAfter=[E04, E06, E08] count=3 amount=180.00
oldInDrop=[E05, E07, E09] count=3 amount=210.00
sortedTake=[E01, E09, E02, E05, E03, E07] count=6 amount=270.00
sortedDrop=[E04, E06, E08] count=3 amount=180.00
cursorTake=[E01, E02, E03, E04] count=4 amount=100.00
cursorDrop=[E05, E06, E07, E08, E09] count=5 amount=350.00
checks=PASS
~~~

### 8.2. Điều quan trọng không nằm ở tổng tiền duy nhất

Giả sử một yêu cầu báo cáo là “tổng tất cả events trước 09:05”. Nếu dùng sourceTake, kết quả chỉ 60.00 trong khi filterBefore là 270.00. Đó không phải lỗi rounding hay BigDecimal: đó là lỗi **chọn sai phép toán** trên dữ liệu không được sắp theo eventTime.

Ngược lại, nếu yêu cầu là “tiếp tục từ offset 104 của partition đã được xử lý bền vững đến offset 103”, cursorDrop mới là biểu diễn đúng cho việc **đọc phần còn lại của danh sách**. Nó không nên được dùng để quyết định offset đã được ACK trên broker nếu chưa có bằng chứng side effects và checkpoint bền vững.

### 8.3. Vì sao mã dùng nhiều stream mới?

Một đối tượng Stream được thiết kế để tiêu thụ **một lần**. Chẳng hạn:

~~~java
Stream<Integer> once = List.of(1, 2, 3).stream();
List<Integer> first = once.takeWhile(n -> n < 3).toList();

// Không được tiếp tục gọi once.dropWhile(...).
// Stream đã bị vận hành qua terminal operation.
// Muốn có nhánh khác, tạo stream mới từ List.
~~~

Ví dụ tạo stream mới mỗi lần từ **cùng một List bất biến**. Nếu nguồn là file động hoặc consumer từ broker, gọi lại nguồn lần hai có thể đọc snapshot khác, phát sinh side effects hoặc thay vị trí nguồn. Cần materialize snapshot, dùng hai nhánh có hợp đồng hoặc thiết kế một lần duyệt ghi cả prefix/suffix.

### 8.4. Không thay List bằng một streaming engine

Java Stream API trong ví dụ chạy trên **collection hữu hạn**, không tự có:
- Broker polling, offset commit, consumer group và rebalance.
- Keyed state, event-time watermark hoặc allowed lateness.
- Durable checkpoint, retry queue, transactional sink hay DLQ.
- Tính đúng một lần của output khi process crash.
- Điều tiết backpressure của nguồn sự kiện không giới hạn.

Cần kết hợp Stream API với hợp đồng hệ thống bên ngoài khi xây pipeline batch, streaming hoặc phân tán.

## 9. Những trường hợp biên phải thử

### 9.1. Không phần tử nào thỏa

~~~java
List<Integer> a = List.of(5, 6, 7);

System.out.println(
    a.stream().takeWhile(n -> n < 5).toList()
); // []

System.out.println(
    a.stream().dropWhile(n -> n < 5).toList()
); // [5, 6, 7]
~~~

Phần tử đầu tiên chính là ranh giới; dropWhile không bỏ gì.

### 9.2. Mọi phần tử đều thỏa

~~~java
List<Integer> b = List.of(1, 2, 3);

System.out.println(
    b.stream().takeWhile(n -> n < 5).toList()
); // [1, 2, 3]

System.out.println(
    b.stream().dropWhile(n -> n < 5).toList()
); // []
~~~

Với nguồn không giới hạn và predicate luôn true, dropWhile có thể **không bao giờ phát ra phần tử** hoặc hoàn tất; takeWhile cũng không tự kết thúc nếu không gặp false. Không dùng chúng để bảo đảm một job streaming vô hạn sẽ hoàn thành.

### 9.3. Phần tử bằng cutoff

~~~java
List<Integer> c = List.of(4, 5, 6);

System.out.println(
    c.stream().takeWhile(n -> n < 5).toList()
); // [4]

System.out.println(
    c.stream().dropWhile(n -> n < 5).toList()
); // [5,6]
~~~

Nếu dùng điều kiện nhỏ hơn hoặc bằng, giá trị 5 có thể thuộc tiền tố. Trong xử lý cửa sổ, dùng khoảng **[start,end)** là một hợp đồng phổ biến để event đúng end thuộc cửa sổ sau; không thay < thành <= tùy tiện.

### 9.4. Predicate có thể ném lỗi

Nếu eventTime là null, predicate e.eventTime().isBefore(cutoff) sẽ gây NullPointerException. Không bắt mọi exception rồi coi kết quả takeWhile rỗng. Nên decode/validate ở stage trước, có reason và source identity cho record lỗi; với strict data contract có thể fail batch.

### 9.5. Một stream không thể tự chia thành hai nhánh bền vững

Nếu muốn cả prefix và suffix từ nguồn đọc một lần, có thể dùng vòng for trên List để xác định chỉ số ranh giới, rồi subList hai phần. Nhưng subList là view vào List gốc; nếu List có thể bị chỉnh sửa, cần tạo bản sao hoặc snapshot bất biến trước khi phát kết quả.

~~~java
List<Integer> ordered = List.of(1, 2, 3, 8, 2, 4);
int boundary = 0;
while (boundary < ordered.size()
        && ordered.get(boundary) < 5) {
    boundary++;
}

List<Integer> prefix = List.copyOf(
    ordered.subList(0, boundary)
);
List<Integer> suffix = List.copyOf(
    ordered.subList(boundary, ordered.size())
);

// prefix = [1,2,3]; suffix = [8,2,4]
~~~

Vòng này minh họa cùng semantics, không tự tạo checkpoint/transaction khi xử lý nguồn ngoài.

## 10. sorted, Comparator và tính đơn điệu

Một cách biến điều kiện eventTime < cutoff thành tiền tố là sắp toàn bộ snapshot tăng theo eventTime rồi dùng takeWhile. Nhưng **sort chỉ đúng nếu có thứ tự cần thiết, dữ liệu có thể sort và kết quả thay đổi thứ tự được chấp nhận**.

~~~java
Comparator<Event> byTimeThenOffset =
    Comparator.comparing(Event::eventTime)
        .thenComparingLong(Event::offset);

List<Event> ordered = events.stream()
    .sorted(byTimeThenOffset)
    .toList();

List<Event> early = ordered.stream()
    .takeWhile(e -> e.eventTime().isBefore(cutoff))
    .toList();
~~~

Với fixture cùng một partition, offset là tiebreak đầy đủ vì mỗi offset chỉ có một source record. Với nhiều partitions, offset một mình **không định danh toàn cục**; comparator có thể cần eventTime, topic, partition, offset hoặc business sequence theo hợp đồng.

### 10.1. Tiebreak nào là đủ?

| Nhu cầu | Khóa thứ tự gợi ý | Lưu ý |
| --- | --- | --- |
| Phân loại tất cả events trước cutoff | eventTime, tiebreak để trình bày | filter có thể đơn giản hơn sort |
| Giữ stable display order | eventTime + source identity đầy đủ | Không dùng random UUID phát sinh lúc xử lý |
| Xử lý cập nhật entity theo thứ tự | Source sequence/version authoritative | eventTime trùng không đủ phân giải |
| Cắt source partition để resume | Source offset tăng | Không đảo theo eventTime |
| Tạo file canonical cho hash | Business key + source identity | Cần serialization version |

Nếu chỉ cần chia events thành trước/sau cutoff, **filter** thường phù hợp và tránh chi phí sort. Dùng takeWhile sau sort nếu cần chính **tiền tố đã sắp** cho xử lý tiếp, chẳng hạn chọn bản đầu theo một trật tự đã xác định.

### 10.2. Không dùng max eventTime để chứng minh toàn bộ dữ liệu đủ

Một sorted snapshot hiện tại có thể đủ trong batch, nhưng một nguồn streaming tiếp tục nhận late events. Việc đã thấy eventTime 09:10 không chứng minh **không bao giờ** còn eventTime 09:03 đến từ producer khác.

Một hệ streaming cần **watermark/allowed lateness/completeness contract**. Việc sort một micro-batch hiện tại không tự làm các micro-batches tương lai có eventTime tăng.

### 10.3. Chi phí của việc sắp xếp

Với N phần tử cần giữ để sắp:

- Sorting trên collection hữu hạn thường có độ phức tạp thời gian cỡ \(O(N\log N)\).
- Có thể cần bộ nhớ đệm đáng kể hoặc external sort cho dataset lớn.
- Source cursor và memory/state pressure là các vấn đề khác phép sort.
- Không sort toàn bộ một stream vô hạn bằng Stream.sorted rồi trông đợi kết quả trả dần.

Đối với nguồn đã được bảo đảm sắp tăng, takeWhile có thể giúp dừng một pipeline hữu hạn sau ranh giới; nếu không, việc sort bổ sung có thể đắt hơn filter.

## 11. Ngữ nghĩa trên unordered streams

Khi stream không có encounter order, khái niệm “tiền tố dài nhất” không còn một kết quả duy nhất.

Với **takeWhile** của unordered stream:

- Nếu chỉ một số phần tử thỏa predicate, một implementation được phép chọn **một tập con không xác định** của các phần tử thỏa.
- Không được kỳ vọng đó là “ba phần tử xuất hiện đầu tiên”, vì không có “đầu tiên” theo encounter order được bảo đảm.
- Với dữ liệu cần đầy đủ, không dùng nó như một cách thay thế filter.

Với **dropWhile** trên unordered stream:

- Implementation được phép bỏ **một tập con không xác định** của các phần tử thỏa predicate; những phần tử không thỏa vẫn thuộc kết quả.
- Một số phần tử thỏa predicate có thể còn lại trong kết quả.
- Không dùng dropWhile để khẳng định mọi bản ghi cũ đã bị loại.

~~~java
Set<Integer> unordered = new HashSet<>(
    List.of(1, 2, 3, 4, 5, 6)
);

List<Integer> taken = unordered.stream()
    .takeWhile(n -> n < 4)
    .toList();

List<Integer> kept = unordered.stream()
    .dropWhile(n -> n < 4)
    .toList();

// Không có một tiền tố business cố định nào
// được HashSet bảo đảm ở hai phép toán trên.
~~~

### 11.1. Gọi unordered() trên List không tương đương shuffle

~~~java
List<Integer> values = List.of(1, 2, 3, 4, 5);

List<Integer> result = values.stream()
    .unordered()
    .takeWhile(n -> n < 4)
    .toList();
~~~

Java có thể tình cờ trả [1,2,3] trong một lần chạy. Điều đó **không tạo guarantee** rằng các run khác, cách chia partition khác hoặc JDK khác sẽ giữ kết quả này. Khi đã bỏ ràng buộc order, kết quả không thích hợp làm báo cáo “toàn bộ records trước cutoff”.

### 11.2. Khi nào unordered có thể chấp nhận?

Có thể chấp nhận khi sản phẩm **không cần đúng một tiền tố hoặc tập xác định**, và nghiệp vụ thực sự cho phép chọn một tập con bất kỳ theo API. Đây là tình huống hiếm trong xử lý dữ liệu cần đối soát.

Ví dụ xử lý mang tính *best effort* có thể quan tâm giới hạn tài nguyên hơn tính đầy đủ. Nhưng nếu yêu cầu là “mọi sự kiện PAID trong ngày” hoặc “mọi event trước 09:05”, **không nên dùng unordered takeWhile** để tiết kiệm thời gian rồi vẫn tuyên bố coverage 100%.

## 12. Parallel streams và chi phí giữ thứ tự

Parallel Stream **không đồng nghĩa unordered Stream**. Một List có encounter order khi được parallelStream xử lý vẫn có order logic; nhiều operations phải bảo đảm kết quả theo order dù các worker đánh giá predicate ở những thời điểm khác nhau.

~~~java
List<Integer> values = List.of(1, 2, 3, 4, 5, 6);

List<Integer> prefix = values.parallelStream()
    .takeWhile(n -> n < 4)
    .toList();

// Với ordered source, kết quả logic phải là [1,2,3].
~~~

Tuy vậy, để tìm **tiền tố dài nhất** trên nhiều partition song song, hệ thống có thể phải biết partition nào chứa false đầu tiên, chờ những phần trước và phối hợp kết quả. Vì vậy takeWhile/dropWhile có thể **đắt đáng kể** trên ordered parallel streams, nhất là khi phải giữ thứ tự nghiêm ngặt và dữ liệu rất lớn.

### 12.1. Bỏ order để tăng tốc có thể đổi kết quả

Một số tài liệu Java khuyến nghị bỏ ràng buộc encounter order trong trường hợp nghiệp vụ cho phép, nhằm cải thiện hiệu năng song song. Nhưng với use case phân đoạn theo offset hoặc sự kiện trước cutoff, **bỏ order là thay đổi semantics**, không phải tối ưu tương đương.

Đo throughput/goodput, CPU, memory, thời gian đến ranh giới và tính đúng. Không chỉ so thời gian chạy rồi bỏ qua những events bị thiếu.

### 12.2. forEach và forEachOrdered

~~~java
values.parallelStream().forEach(
    n -> System.out.print(n + " ")
);

// Thứ tự in có thể khác encounter order.

values.parallelStream().forEachOrdered(
    n -> System.out.print(n + " ")
);

// Action theo encounter order của ordered source;
// không có nghĩa các lambda upstream luôn chạy tuần tự.
~~~

forEachOrdered có thể tốn chi phí phối hợp và **không thể sửa đầu vào vốn không có thứ tự**. Không dùng kết quả in log của forEach để suy vị trí boundary của takeWhile.

### 12.3. Đừng đặt side effect trong predicate

~~~java
// Anti-pattern: không lấy số lần predicate được gọi
// làm số records đã xử lý và ACK.
AtomicInteger inspected = new AtomicInteger();

List<Integer> p = values.parallelStream()
    .takeWhile(n -> {
        inspected.incrementAndGet();
        return n < 4;
    })
    .toList();
~~~

Trong parallel stream, số lần đánh giá predicate không phải giao thức commit: engine có thể cần kiểm tra thêm phần tử ngoài tiền tố, đánh giá không theo thời gian nguồn và thay chiến lược thực thi. Số inspected **không** đồng nghĩa số source offsets đã ghi sink bền vững.

Nếu cần đếm records đầu vào/ra cho audit, dùng nguồn và sink có quyết định xử lý rõ; không biến peek/predicate thành chỗ ghi business side effects.

## 13. Lazy execution, short circuit và giới hạn stream vô hạn

takeWhile là một phép toán trung gian **stateful, short-circuiting**: với nguồn có thứ tự, nó có thể ngừng tạo thêm kết quả khi đã gặp phần tử false đầu tiên. dropWhile cũng stateful nhưng, sau khi bỏ tiền tố, **tiếp tục trả phần còn lại**. Vì vậy dropWhile không phải một cách dừng đọc toàn stream ở ranh giới ấy.

Một pipeline không chạy ngay khi khai báo:

~~~java
Stream<Integer> pipeline = Stream.of(1, 2, 3, 9, 2)
    .takeWhile(n -> n < 5);

// Chỉ khi gọi terminal operation mới thực thi.
List<Integer> result = pipeline.toList();
// [1, 2, 3]
~~~

### 13.1. Nguồn vô hạn có thể khác nhau rõ rệt

~~~java
List<Integer> firstFive = Stream.iterate(
        1, n -> n + 1)
    .takeWhile(n -> n <= 5)
    .toList();
// [1,2,3,4,5]

List<Integer> afterFive = Stream.iterate(
        1, n -> n + 1)
    .dropWhile(n -> n <= 5)
    .limit(3)
    .toList();
// [6,7,8]
~~~

Nếu bỏ limit ở pipeline thứ hai và gọi toList trên Stream.iterate vô hạn, kết quả không hoàn tất trong trường hợp bình thường. Nếu predicate của takeWhile luôn true trên nguồn vô hạn, nó cũng không tự tạo mốc kết thúc.

### 13.2. Short-circuit không phải xác nhận xử lý bền vững

Ngay cả khi takeWhile trả một List với ba events, những điều sau **không tự xảy ra**:

- Không ghi payment fact vào database.
- Không commit broker offsets.
- Không lưu checkpoint hoặc trạng thái dedup.
- Không ack side outputs/quarantine.
- Không xác minh tất cả events trước event-time cutoff đã đến.

Nó chỉ tạo kết quả **trên chuỗi phần tử thực sự được đọc theo ngữ nghĩa Stream**. Việc một phần tử không được trả không chứng minh nó chưa bị upstream nhìn tới hoặc rằng nguồn an toàn để advance cursor.

### 13.3. Tránh phụ thuộc mutable state trong predicate

~~~java
// Không nên:
int[] counter = {0};
List<Integer> unstable = values.stream()
    .takeWhile(n -> counter[0]++ < 3)
    .toList();
~~~

Đây là cách lạm dụng predicate làm limit theo số lượng, làm semantics phụ thuộc side effects và khó duy trì nếu chuyển sang parallel. Dùng limit(3) nếu muốn lấy ba phần tử, hoặc một phép phân đoạn có trạng thái/cursor tường minh khi business logic yêu cầu.

Nếu predicate đọc giá trị cấu hình thay đổi trong lúc stream chạy, hai phần tử có thể được đánh giá dưới hai chính sách khác nhau. Cần pin config/ruleVersion cho một input snapshot.

## 14. Batch và xử lý file: Cắt header, phạm vi và con trỏ

Trong một batch hữu hạn, takeWhile/dropWhile có thể hữu ích khi file hoặc List có **thứ tự vật lý/logic rõ**. Tuy nhiên, bản thân file có nhiều loại thứ tự: thứ tự dòng, source sequence, ngày nghiệp vụ và thời gian nhập vào kho có thể khác nhau.

### 14.1. Bỏ một tiền tố header

~~~java
List<String> fileLines = List.of(
    "# schema=payments-v2",
    "# snapshot=S42",
    "eventId,amount",
    "E01,100.00",
    "# note embedded in data section",
    "E02,20.00"
);

List<String> afterHeader = fileLines.stream()
    .dropWhile(line -> line.startsWith("#"))
    .toList();

// Bỏ hai dòng metadata đầu, giữ lại header CSV,
// dữ liệu và cả dòng note ở sau.
~~~

dropWhile chỉ bỏ **các dòng comment liên tiếp ở đầu**. Nếu cần loại mọi comment bất cứ vị trí nào, dùng filter phù hợp; nhưng khi parse CSV chuẩn, không tự động loại mọi dòng bắt đầu bằng ký tự # nếu nội dung có thể hợp lệ. Hợp đồng file quyết định.

### 14.2. Lấy vùng trước một sentinel

~~~java
List<String> rows = List.of(
    "row-001",
    "row-002",
    "END_OF_SECTION",
    "row-003"
);

List<String> section = rows.stream()
    .takeWhile(line -> !line.equals("END_OF_SECTION"))
    .toList();

// [row-001,row-002]
~~~

Dùng khi sentinel là mốc kết thúc chính thức theo file format, không phải dữ liệu bình thường xuất hiện tình cờ. Nếu muốn phần sau sentinel **không bao gồm chính sentinel**, cần thêm xử lý riêng: dropWhile giữ phần tử false đầu tiên (chính END_OF_SECTION).

### 14.3. Resume batch theo source row index

Giả sử một file snapshot đã được pin checksum và processor xác nhận bền vững mọi source rows trước index 500. Trên List đã sắp theo row index:

~~~java
List<Row> remaining = snapshotRows.stream()
    .dropWhile(row -> row.rowIndex() < 500L)
    .toList();
~~~

Điều kiện sử dụng:

- File không bị thay đổi giữa lần đầu và lần resume; có snapshot ID/checksum.
- Row index thực sự tăng dần trong stream.
- Quyết định của mọi row trước 500 đã được commit hoặc handoff an toàn.
- Nếu row 498 chưa có quyết định bền vững, **không** được tự lấy max processed index 499 làm cursor 500.
- Kết quả đã ghi của rows sau cursor phải idempotent khi replay, nhất là khi một số chunks chạy song song.

### 14.4. Chunking khác tìm cutoff

limit(500) cắt theo số lượng, takeWhile(rowIndex < 500) cắt theo nội dung key. Nếu có gaps trong rowIndex, hai thao tác cho ranh giới khác nhau. Phải xác định cursor là “số hàng đã xử lý”, “row index kế tiếp” hay “source offset kế tiếp”.

### 14.5. Dòng lỗi trong phần đầu

Một record parse lỗi có thể đứng ở offset 102. Nếu pipeline dùng takeWhile đến cutoff để đọc 100–103 nhưng bỏ qua record lỗi mà vẫn đánh dấu entire range done, sẽ làm mất nguồn. Hãy lưu quyết định QUARANTINED/RETRY_DEFERRED hoặc fail chunk theo hợp đồng trước khi tiến progress.

**Stream API không ghi metadata commit hộ ta.** Nó chỉ tạo chuỗi con trên một lần duyệt.

## 15. Streaming: Event time, watermark và late data

Trong streaming, không có tập đóng tự nhiên. Một mốc eventTime chỉ xác định phân loại nếu có chính sách về **event đến muộn** và **window finality**.

Giả sử cửa sổ [09:00,09:05) gom thanh toán PAID. Một eventTime=09:03 xuất hiện ở source offset 104, tức sau một eventTime=09:05 tại offset 103.

Nếu dùng:

~~~java
sourceByOffset.stream()
    .takeWhile(e -> e.eventTime().isBefore(cutoff))
~~~

thì E05 lúc 09:03 **không được nhận** bởi takeWhile, dù thuộc cửa sổ theo event time. Stream API không bảo đảm nguồn đã ngừng gửi events cũ khi thấy một event mới.

### 15.1. Watermark khác gặp một event tại cutoff

Một watermark thể hiện chính sách tiến độ event-time của engine, không phải phép so đơn lẻ trên event đầu tiên vượt cutoff. Có thể có:

- Event đúng giờ được đưa vào window.
- Event muộn nhưng vẫn trong allowed lateness được cập nhật window.
- Event quá muộn được đưa vào late side output hoặc correction workflow.
- Window phát provisional rồi phát revision mới/final theo chính sách.

Không dùng takeWhile để tự thay thế bộ quản lý watermark và stateful windows.

### 15.2. Khi nào được phép dùng takeWhile trong streaming?

Có thể dùng trên **micro-batch hữu hạn** đã được sắp theo một khóa business đủ mạnh, nếu nghiệp vụ cần đúng tiền tố đó. Ví dụ chọn một tập window keys đã sort để tạo báo cáo tạm.

Nhưng stream input giữa các micro-batches vẫn có thể không đơn điệu theo eventTime. Sort micro-batch hiện tại không chứng minh không còn late events ở micro-batch kế tiếp.

### 15.3. DropWhile không tự phân loại late events

Giả sử cần tách hai nhánh:

- Nhánh xử lý events trước cutoff.
- Nhánh xử lý events từ cutoff trở đi.

Nếu nguồn không sắp theo eventTime, dùng hai filter bổ sung với cùng snapshot/definition thường diễn đạt ý định rõ hơn:

~~~java
List<Event> before = microBatch.stream()
    .filter(e -> e.eventTime().isBefore(cutoff))
    .toList();

List<Event> atOrAfter = microBatch.stream()
    .filter(e -> !e.eventTime().isBefore(cutoff))
    .toList();
~~~

Để xử lý một nguồn vô hạn, phải thêm keyed state, lateness policy, watermark, backpressure và checkpoint phù hợp. Hai List hữu hạn không là một streaming operator đầy đủ.

### 15.4. Event time và join enrichment

Nếu hai luồng Orders và Catalog được JOIN theo eventTime, việc chọn prefix của Orders theo source offset không chứng minh catalog counterpart đã đến. Một event thiếu dimension có thể cần pending state/deferred join, không phải dropWhile bỏ qua mọi event trước cutoff.

Với temporal/as-of JOIN, xác định validFrom/validTo của dimension theo eventTime và reference snapshot. Đừng nhầm một bản đến sai thứ tự với dữ liệu sai schema.

### 15.5. Provisional và final output

Một window có thể từng phát sum=60.00 rồi sửa thành 270.00 khi các late events hợp lệ đến. Nếu output là changelog, phải dùng window key/outputRevision hoặc retraction để cập nhật materialized view; không append thêm 270.00 vào 60.00 như một khoản thanh toán mới.

**Nội dung cửa sổ và trạng thái đã công bố phải có revision/lineage**, không suy từ takeWhile rằng dữ liệu đã final.

## 16. Phân tán và nhiều partitions: Không có một offset toàn cục

Trong hệ phân tán, mỗi partition thường có thứ tự riêng. Một topic hai partitions có thể có:

~~~text
Partition P0:
  offset 100 -> E01
  offset 101 -> E03
  offset 102 -> E05

Partition P1:
  offset 100 -> E02
  offset 101 -> E04
  offset 102 -> E06
~~~

Offset 101/P0 không xảy ra “trước” hay “sau” offset 101/P1 theo một thứ tự total order mặc định. Nếu dữ liệu được hợp nhất tùy completion order của worker rồi dùng takeWhile trên kết quả, ranh giới có thể không ổn định giữa hai lần chạy.

### 16.1. Tách cursor theo từng partition

Một cấu trúc đúng hơn là:

~~~text
committedNextOffset:
  P0 -> 103
  P1 -> 101
~~~

Mỗi partition có cursor kế tiếp riêng và cần bảo đảm tất cả offsets trước cursor đó có quyết định bền vững. Khi một offset bị retry/deferred chưa handoff, frontier của **partition liên quan** không được nhảy qua.

### 16.2. Nếu cần một thứ tự toàn cục

Có thể:

- Dùng một nguồn sequencer authoritative.
- Định nghĩa comparator theo eventTime + source identity đầy đủ cho **snapshot hữu hạn**.
- Dùng keyed processing để chỉ cần thứ tự trong cùng business key.
- Dùng watermark/completeness barrier cho event-time windows.

Mỗi lựa chọn có tradeoff về latency, buffering, throughput và dữ liệu đến muộn. Không giả định scheduler hay mạng tự tạo trật tự nghiệp vụ.

### 16.3. Parallel stream từ List vẫn khác hệ distributed

~~~java
List<Event> prefix = orderedList.parallelStream()
    .takeWhile(e -> e.offset() < cursor)
    .toList();
~~~

Nếu orderedList thật sự có encounter order theo offset, kết quả logic vẫn là đúng tiền tố theo offset. Nhưng đây là **song song trên một List trong JVM**, không có consumer rebalance, keyed ownership hay distributed checkpoint.

Khi một worker khác được giao lại shard cũ, một source event có thể xử lý hai lần. Business sink cần stable eventId/taskKey, idempotency và fencing/epoch hoặc transaction phù hợp. Việc takeWhile đã lấy đúng phần tử không tự chống duplicate effects.

### 16.4. Cắt trước hay sau shuffle?

Trước khi shuffle, mỗi source partition có thể dùng offset cursor riêng để quyết định phạm vi đọc. Sau shuffle theo productId, encounter order ban đầu có thể không còn, nên không tiếp tục dùng takeWhile trên per-partition offset nếu các records đã được nhóm/chuyển vị trí.

Nếu cần cắt theo product group, hãy xác định thứ tự mới và rule riêng, ví dụ sort theo sourceVersion của entity trước khi lấy một prefix theo business threshold.

## 17. Kiểm chứng phục hồi: Stream result khác durable processing decision

Trong ví dụ Java, ta có sourceTake=[E01,E02,E03]. Điều đó **không** cho phép mặc nhiên commit source offset 103.

Một flow hoàn chỉnh cần:

~~~mermaid
flowchart TD
    A["Fetch source with position"] --> B["Decode/validate"]
    B --> C["Compute prefix / classify"]
    C --> D["Dedup and transform"]
    D --> E["Idempotent sink or durable side output"]
    E --> F["Checkpoint state and safe source progress"]
    F --> G["Ack/commit according to protocol"]
~~~

Các engines khác nhau có commit order và atomicity khác nhau; sơ đồ chỉ nhấn mạnh **các trách nhiệm phải phối hợp**, không khẳng định mọi hệ đều commit sink trước source theo một thứ tự duy nhất.

### 17.1. Contiguous frontier

Giả sử offsets 100–103 đã được đọc:

| Offset | Quyết định | Bền vững? |
| ---: | --- | --- |
| 100 | COMMITTED | Có |
| 101 | COMMITTED | Có |
| 102 | RETRY_DEFERRED | Chưa handoff |
| 103 | COMMITTED | Có |

Dù offset 103 đã xong, **safeNextOffset vẫn là 102** nếu offset 102 chưa có quyết định bền vững hoặc chưa được chuyển cho retry subsystem an toàn. Không tính cursor từ số phần tử mà takeWhile trả, không dùng max processed offset.

Nếu offset 102 được handoff vào durable retry queue bằng protocol bảo đảm phục hồi, source có thể advance theo chính sách, nhưng đó là **chuyển trách nhiệm**, không phải nghiệp vụ 102 đã ghi thành công.

### 17.2. Crash trước/sau khi ghi sink

Một event E02 được đọc, tính qua takeWhile, rồi database commit; ACK mất và source giao lại. Nếu xử lý bằng một lệnh cộng tổng mỗi lần nhận, E02 có thể bị tính hai lần.

Giữ eventId/operationId ổn định, dùng inbox/unique constraint, transactional state hoặc idempotent upsert theo đúng phạm vi. Stream transformation deterministic vẫn **không bảo đảm exactly-once effect**.

### 17.3. Rerun trên snapshot khác

Nếu một file được thay sau lần chạy đầu mà code vẫn dùng row index/cursor cũ, dropWhile theo index có thể bỏ nhầm dữ liệu mới. Pin snapshot checksum/schema/ruleVersion và xác định lúc nào phải rebuild thay vì resume.

### 17.4. Không dùng peek để làm audit/ACK

~~~java
List<Event> result = source.stream()
    .peek(e -> System.out.println(e.eventId()))
    .takeWhile(beforeCutoff)
    .toList();
~~~

peek chủ yếu phục vụ quan sát/debug; không bảo đảm được gọi cho mọi phần tử nguồn trong mọi tối ưu hóa, không thể là nơi ghi transaction hoặc ack offset. Log có thể cho thấy một event đã được nhìn tới nhưng business effect chưa commit. Cần audit decisions tại ranh giới xử lý và lưu trữ phù hợp.

## 18. Giám sát, đối soát và kiểm thử tính đúng

Một phép cắt tiền tố có thể trả kết quả hợp lệ theo Stream API nhưng sai yêu cầu nghiệp vụ. Vì vậy cần đo **số records của input scope**, **số records ở từng nhánh** và **số bản vẫn thỏa predicate sau ranh giới đầu tiên**, thay vì chỉ kiểm tra chương trình không ném exception.

### 18.1. Metrics theo giai đoạn

| Metric | Ý nghĩa | Điều cần tránh |
| --- | --- | --- |
| input_snapshot_records_total | Records thuộc snapshot/dải nguồn | Không lẫn delivery attempts với unique events |
| prefix_records_total | Phần tử trả bởi takeWhile | Không gọi là toàn bộ records thỏa p |
| suffix_records_total | Phần tử trả bởi dropWhile | Có thể chứa các records vẫn thỏa p |
| predicate_true_total | Số records thỏa p trong toàn input | Đòi hỏi phân loại đầy đủ |
| predicate_false_total | Số records không thỏa p | Không luôn bằng suffix count |
| true_after_first_false_total | Số phần tử lại thỏa p sau ranh giới | Phát hiện predicate không đơn điệu |
| source_safe_next_offset | Cursor bền vững của từng partition | Không dùng max fetched/processed |
| source_partition_lag | Tiến độ xử lý theo partition | Không gộp offsets thành thứ tự toàn cục |
| event_time_min/max | Khoảng eventTime đã nhận | Không chứng minh đã nhận hết sự kiện cũ |
| late_event_total | Events đến muộn theo watermark policy | Không suy chỉ từ offset |
| cutoff_equal_event_total | Events đúng bằng cutoff | Kiểm tra < so với <= |
| invalid_timestamp_total | Records không parse được eventTime | Có reason/source identity |
| ordered_parallel_latency | Chi phí giữ encounter order | Benchmark cùng dataset và độ đúng |
| committed_business_effect_total | Events đã được ghi nghiệp vụ | Không lẫn với số phần tử Stream trả |
| checkpoint_failures_total | Lỗi commit state/source positions | Không ACK khi chưa đủ điều kiện |

### 18.2. Bất biến trên bộ dữ liệu mẫu

Với 9 events:

\[
N_{\mathrm{sourceTake}}=3,\quad
N_{\mathrm{sourceDrop}}=6,\quad
3+6=9.
\]

\[
T_{\mathrm{sourceTake}}=60.00,\quad
T_{\mathrm{sourceDrop}}=390.00,\quad
60.00+390.00=450.00.
\]

Khi phân loại toàn snapshot theo eventTime:

\[
N_{\mathrm{beforeCutoff}}=6,\quad
N_{\mathrm{atOrAfterCutoff}}=3,
\]

\[
T_{\mathrm{beforeCutoff}}=270.00,\quad
T_{\mathrm{atOrAfterCutoff}}=180.00.
\]

Có ba sự kiện có eventTime trước cutoff nhưng lại nằm trong hậu tố của dropWhile trên offset order:

\[
N_{\mathrm{trueAfterBoundary}}=3,\quad
T_{\mathrm{trueAfterBoundary}}=210.00.
\]

Đó là bằng chứng trực tiếp rằng eventTime predicate **không đơn điệu** theo source encounter order.

### 18.3. Kiểm tra tính đơn điệu với một List

Với snapshot hữu hạn và predicate thuần, có thể kiểm tra liệu điều kiện đã chuyển false rồi lại true hay chưa:

~~~java
static <T> boolean truePrefixOnly(
        List<T> source,
        Predicate<T> predicate) {
    boolean sawFalse = false;

    for (T item : source) {
        boolean matches = predicate.test(item);

        if (!matches) {
            sawFalse = true;
        } else if (sawFalse) {
            return false;
        }
    }
    return true;
}
~~~

Trên List fixture theo offset, hàm này trả false do E05 xuất hiện sau E04 nhưng có eventTime trước cutoff. Trên List sorted theo eventTime, nó trả true. Đây là kiểm tra **một input snapshot** chứ không bảo đảm những micro-batches sau sẽ không có late events.

### 18.4. Ma trận kiểm thử

| Test | Input/tình huống | Kỳ vọng |
| --- | --- | --- |
| Nguồn ordered | [2,4,6,7,8,10] | take [2,4,6], drop [7,8,10] |
| Mọi phần tử thỏa | [1,2,3], p < 5 | take toàn bộ, drop rỗng |
| Không phần tử thỏa | [5,6,7], p < 5 | take rỗng, drop toàn bộ |
| Sau false lại true | [2,7,4], p even | take [2], drop [7,4] |
| Empty List | [] | Cả hai rỗng |
| Bằng cutoff | 04:59,05:00 với p < 05:00 | 05:00 vào drop |
| Dùng <= thay < | Event đúng cutoff | Kết quả đổi theo contract |
| Source offset tăng | 100..108, cursor 104 | take 100..103, drop 104..108 |
| Offset có gaps | 100,102,105 | Cắt theo key không bằng cắt theo count |
| Nhiều partitions | P0/101 và P1/101 | Không có một global cursor từ offset |
| EventTime không sắp | E05,E07,E09 đến sau E04 | True-after-false = 3 |
| takeWhile trên fixture | Offset order | Sum 60.00 |
| dropWhile trên fixture | Offset order | Sum 390.00 |
| filter theo eventTime | Toàn snapshot | Before sum 270.00 |
| filter complement | Toàn snapshot | At/after sum 180.00 |
| sorted by eventTime | Tie-break offset | take sum 270.00 |
| HashSet stream | Không encounter order | Không assert một prefix cố định |
| List.unordered() | Bỏ order guarantee | Không assert business prefix |
| Parallel ordered List | 9 records | Giữ prefix logic, đo chi phí |
| forEach song song | Threads khác lịch | Log không tạo business order |
| Predicate có side effects | Mutable counter | Dùng limit/cursor đúng, không side effect |
| Timezone không nhất quán | UTC và local time | Chuẩn hóa Instant/cutoff |
| Timestamp null | Invalid source | Validate, không bỏ record âm thầm |
| Rerun file đã thay | Checksum khác | Không resume theo cursor cũ |
| Stream terminal hai lần | Dùng lại một Stream | Không hợp lệ; tạo Stream mới |
| Snapshot bất biến hai nhánh | take/drop cùng predicate | Concat khôi phục input |
| Infinite all-true | take/drop + toList | Không bảo đảm hoàn tất |
| Early false | takeWhile dừng prefix | Không suy source ACK |
| Broker redelivery | EventId được gửi lại | Dedup/idempotent business sink |
| Deferred offset giữa dải | Offset102 chưa durable | Safe frontier 102 |
| Micro-batch sorted | Late event ở batch sau | Chưa đủ để final window |
| Window đã final | Event cũ đến muộn | Correction/side output theo policy |
| JOIN thiếu reference | Dimension tới sau | Pending/deferred phù hợp |
| Worker rebalance | Stale writer | Fencing hoặc idempotency |
| Performance benchmark | Ordered parallel vs sequential | So cả latency, memory và correctness |

### 18.5. Kiểm thử tính chất

Trên một List hữu hạn không đổi và predicate thuần, tạo nhiều chuỗi đúng/sai bằng seed rồi kiểm tra:

1. Prefix nối suffix theo đúng thứ tự phải bằng List gốc.
2. Mọi phần tử takeWhile trả ra đều thỏa predicate.
3. Nếu suffix không rỗng, **phần tử đầu** của suffix không thỏa predicate.
4. Tổng count hai nhánh bằng count nguồn.
5. Nếu predicate đơn điệu trên nguồn đã sắp, takeWhile(p) bằng filter(p) về membership và order.
6. Với dữ liệu không đơn điệu, suffix có thể chứa true; đây là hành vi API hợp lệ.
7. Test riêng cutoff equality, timestamps trùng và comparator tie-break.
8. Dùng BigDecimal/currency đúng contract để đối soát tiền.
9. Với nhiều partitions, kiểm tra frontier từng partition độc lập.
10. Với redelivery, phân biệt source delivery count và unique business effects.

### 18.6. Fault injection: Prefix đúng nhưng commit sai vẫn thất bại

Gây lỗi tại:

1. Sau fetch, trước decode.
2. Sau normalize, trước takeWhile.
3. Sau khi takeWhile trả List, trước sink write.
4. Sau sink COMMIT, trước source ACK.
5. Khi một offset giữa dải DEFERRED chưa handoff.
6. Trong consumer rebalance.
7. Khi worker cũ gửi output sau revoke.
8. Khi file snapshot bị đổi trước resume.
9. Khi late event đến sau window final.
10. Khi output provisional đã publish rồi cần correction.

**PASS** không chỉ là số phần tử trả đúng. Cần cùng business result theo snapshot/ruleVersion, source progress an toàn và không có duplicate effects.

## 19. Bài thực hành theo độ khó tăng dần

### Bài 1 — Tính đầu ra bằng tay

Cho [2,4,6,7,8,10] và predicate chẵn. Dự đoán kết quả của takeWhile, dropWhile, filter và filter(predicate.negate()).

**Đạt khi:** Giải thích vì sao dropWhile vẫn giữ 8,10 còn filter odd không giữ.

### Bài 2 — Kiểm tra ranh giới

Cho [], [1,2,3] và [5,6,7] với predicate n < 5. Tính hai nhánh và nêu kết quả tại phần tử đúng bằng cutoff.

**Đạt khi:** Xử lý đúng empty/all-match/none-match, không nhầm < với <=.

### Bài 3 — Phát hiện predicate không đơn điệu

Với List [1,2,9,3,4], predicate n<5, triển khai truePrefixOnly và so takeWhile với filter.

**Đạt khi:** Phát hiện true xuất hiện sau false, không cho hai kết quả được coi là tương đương.

### Bài 4 — Chạy Java 17 fixture

Chạy TakeDropWhileSourceOrderDemo trên List offsets 100–108.

**Đạt khi:** 9 events, 450.00 USD; sourceTake=60.00, sourceDrop=390.00, filterBefore=270.00 và oldInDrop=210.00.

### Bài 5 — Đổi điều kiện tại cutoff

Thay isBefore bằng điều kiện chấp nhận thời điểm bằng cutoff, quan sát E04=40.00 và đối chiếu tập eventIds theo hai nhánh.

**Đạt khi:** Biết boundary contract ảnh hưởng membership, không chỉ thay grand total.

### Bài 6 — Đảo source order

Đổi vị trí E04 và E05 trong List nhưng giữ nguyên từng eventTime, so takeWhile, dropWhile và filterBefore.

**Đạt khi:** Biết prefix đổi theo encounter order, còn tập thỏa predicate không đổi khi input multiset giữ nguyên.

### Bài 7 — Comparator đủ chặt

Sắp theo eventTime/offset, rồi thêm event ở partition khác có timestamp và offset bằng nhau. Bổ sung partition vào comparator.

**Đạt khi:** Có thứ tự trình bày ổn định mà không gọi nó là business sequence authoritative.

### Bài 8 — HashSet và unordered

Thử một HashSet, sau đó List.stream().unordered().parallel(), áp takeWhile và dropWhile.

**Đạt khi:** Không khẳng định một prefix nhất định cho unordered; phân biệt một lần chạy tình cờ đúng với guarantee.

### Bài 9 — So hiệu năng có kiểm chứng

Sinh một triệu số tăng dần, so sequential/parallel takeWhile, filter và sorted+takeWhile. Ghi elapsed time, memory và kết quả.

**Đạt khi:** Không kết luận từ một lần benchmark, không đổi semantics chỉ để tăng tốc.

### Bài 10 — Cắt file theo cursor

File có 1.000 rows, safe next index=500. Dùng dropWhile chọn 500..999, rồi mô phỏng row 498 chưa durable.

**Đạt khi:** Biết cursor phải phản ánh contiguous safe progress; không nhảy qua 498.

### Bài 11 — Late event trong streaming

Window [09:00,09:05) đã phát provisional. EventTime 09:03 xuất hiện ở offset mới. Thiết kế accepted/late/correction flow.

**Đạt khi:** Phân biệt eventTime, source offset và watermark, có output revision.

### Bài 12 — Hai partitions và checkpoint

P0 safe next offset 103, P1 safe next offset 101. Thiết kế resume hai nguồn và recovery khi source redelivery.

**Đạt khi:** Không dùng max global offset; có idempotency cho effects.

### Bài 13 — Một Stream chỉ tiêu thụ một lần

Gọi toList rồi cố dùng Stream object lần nữa; sửa bằng hai Stream mới từ cùng immutable snapshot.

**Đạt khi:** Hiểu nguồn động có thể khác snapshot khi tạo Stream lần sau.

### Bài 14 — Quality gate cho báo cáo

Báo cáo yêu cầu mọi payment trước 09:05, nhưng sourceTake chỉ trả 60.00. Đối soát với filterBefore=270.00.

**Đạt khi:** Xác định thiếu E05/E07/E09 tổng 210.00, không đổ lỗi cho rounding hoặc retry.

## 20. Checklist dùng takeWhile/dropWhile đúng theo thứ tự nguồn

- [ ] Xác định nhu cầu là **tiền tố** hay **mọi phần tử thỏa predicate**.
- [ ] Kiểm tra encounter order của nguồn.
- [ ] Không coi HashSet/HashMap stream có thứ tự nghiệp vụ bảo đảm.
- [ ] Không nhầm execution order với encounter order.
- [ ] Với ordered stream, takeWhile lấy tiền tố đúng liên tiếp.
- [ ] Với ordered stream, dropWhile bỏ tiền tố đúng liên tiếp, giữ hậu tố.
- [ ] Không coi dropWhile(p) bằng filter(not p).
- [ ] Không coi takeWhile(p) bằng filter(p) nếu predicate không đơn điệu theo source order.
- [ ] Kiểm tra true-after-first-false trong snapshot khi định cắt theo cutoff.
- [ ] Dùng filter/partitioningBy khi cần phân loại toàn bộ input.
- [ ] Dùng limit/skip cho mục đích đếm phần tử, không dùng mutable counter trong predicate.
- [ ] Quy định rõ < hay <= và timestamp đúng bằng cutoff.
- [ ] Chuẩn hóa eventTime/ZoneId và precision theo hợp đồng.
- [ ] Nếu dùng sorted, có comparator đủ chặt và tiebreak ổn định.
- [ ] Không dùng thứ tự eventTime đã sort làm source offset cursor.
- [ ] Không sort toàn bộ stream vô hạn rồi mong hoàn tất.
- [ ] Không dùng unordered() để tối ưu khi vẫn cần một prefix chính xác.
- [ ] Benchmark parallel ordered takeWhile/dropWhile cùng output quality gate.
- [ ] Không ghi business side effects, source ACK hoặc checkpoint trong predicate/peek.
- [ ] Không dùng số lần predicate chạy để suy số records đã commit.
- [ ] Không tái sử dụng Stream đã qua terminal operation.
- [ ] Khi tạo hai nhánh, dùng cùng immutable input snapshot hoặc protocol phân phối rõ.
- [ ] Phân biệt header prefix với comments có thể xuất hiện giữa file body.
- [ ] Với batch resume, tiến cursor sau durable decisions, không dựa vào max fetched.
- [ ] Với streaming, phân biệt eventTime, processingTime, watermark và source offset.
- [ ] Late events có allowed lateness/correction/side output theo policy.
- [ ] Không coi max eventTime đã thấy là bằng chứng nhận đủ events cũ.
- [ ] Với nhiều partitions, giữ safe next offset riêng.
- [ ] Không commit vượt offset DEFERRED chưa được handoff an toàn.
- [ ] Phân biệt source redelivery và logical business replay.
- [ ] JOIN/reference đến muộn cần pending/deferred policy thích hợp.
- [ ] Đối soát count, amount, IDs và offsets của prefix, suffix và toàn input.
- [ ] Test empty/all-match/none-match, true-after-false và cutoff equality.
- [ ] Dùng BigDecimal/minor units đúng currency khi so số tiền.
- [ ] Test source replay, crash sau sink commit, checkpoint và rebalance.
- [ ] Ghi snapshot/ruleVersion/comparator/cutoff khi kiểm chứng kết quả.

**Điểm cốt lõi:** Trong Java Streams, **takeWhile và dropWhile là phép xử lý tiền tố theo encounter order**, không phải hai cách viết khác của filter. Với dữ liệu đã sắp theo khóa phù hợp, chúng hữu ích để chia một lô tại ranh giới; với eventTime đến sai thứ tự, nhiều partitions hoặc nguồn unordered, dùng chúng như phép lọc tổng quát có thể làm sai dữ liệu. Một pipeline DATA_PROCESSING đúng phải hiểu **thứ tự nguồn, tính đơn điệu của điều kiện, snapshot, watermark và tiến độ commit**, rồi kiểm chứng các bất biến khi mở rộng từ Java Collections sang batch, streaming và xử lý phân tán.






