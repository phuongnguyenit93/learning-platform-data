# Parallel Stream, phân chia công việc và vai trò của Spliterator

Khi một ứng dụng cần tính tổng trên hàng triệu bản ghi, biến đổi một tập lớn các đối tượng hoặc phân loại dữ liệu, Java Stream API cho phép chuyển một pipeline tuần tự thành pipeline **song song** bằng `parallelStream()` hoặc `parallel()`. Việc đổi cú pháp chỉ một dòng có thể rất hấp dẫn: nhiều lõi CPU cùng làm việc, vậy kết quả sẽ nhanh hơn? **Không nhất thiết.**

Đằng sau một Parallel Stream là bài toán **chia nguồn dữ liệu thành những phần có thể xử lý riêng**, chạy các tác vụ trên các luồng thực thi, rồi **kết hợp kết quả đúng ngữ nghĩa**. `Spliterator` là giao diện quan trọng giúp Stream framework duyệt và **chia tách nguồn**. Nếu nguồn khó chia, mỗi bước xử lý quá rẻ, phép gộp sai luật kết hợp, hoặc callback sửa trạng thái chung, song song hóa có thể chậm hơn hoặc thậm chí tạo kết quả sai.

Bài thuộc chương **Đồng thời và song song** của module **FUNCTIONAL_PROGRAMMING**. Nội dung liên hệ các ý tưởng thuần hàm, dữ liệu bất biến, hàm bậc cao, phép gấp (*fold/reduce*), tính kết hợp (*associativity*) và việc cô lập tác dụng phụ. Các ví dụ sử dụng Java 17 trở lên và thư viện chuẩn JDK. Chúng giúp hiểu **hợp đồng ngữ nghĩa**, không giả định mọi phiên bản JDK có chiến lược lập lịch hay tốc độ giống nhau.

**Sau bài học**, bạn có thể: phân biệt concurrency và parallelism; mô tả pipeline song song được chia và gộp; giải thích `Spliterator.trySplit`, `tryAdvance`, `estimateSize` và các characteristics; tự viết một `Spliterator.OfInt` cho dải số; chọn reduction/collector hợp lệ; tránh race condition; hiểu thứ tự phần tử và short-circuit; đánh giá khi nào nên hoặc không nên dùng Parallel Stream.

> **Trọng tâm:** Parallel Stream chỉ có cơ hội chạy hiệu quả khi **nguồn có thể phân chia**, **các thao tác đủ độc lập** và **phép kết hợp kết quả hợp lệ**. `Spliterator` hỗ trợ việc phân chia; nó **không** tự bảo đảm mọi phép tính thuần, mọi callback thread-safe hay tốc độ luôn tăng.

## 1. Concurrency, parallelism và mục tiêu của Parallel Stream

**Concurrency (đồng thời)** nói về tổ chức nhiều công việc có thể tiến triển trong cùng một khoảng thời gian; các tác vụ có thể xen kẽ trên một lõi hoặc thực sự chạy trên nhiều lõi.

**Parallelism (song song)** nói về nhiều phần công việc thực sự được thực thi cùng lúc, thường nhờ nhiều lõi CPU hoặc tài nguyên xử lý.

~~~text
Concurrency (có thể xen kẽ):
Thời gian  ---->
CPU #1     A1 | B1 | A2 | B2

Parallelism (có thể đồng thời):
Thời gian  ---->
CPU #1     A1 | A2 | A3
CPU #2     B1 | B2 | B3
~~~

Một Parallel Stream **đề nghị** Stream runtime tổ chức pipeline theo cách song song. Nó **không phải** lời hứa rằng mọi phần tử đều chạy trên luồng riêng hoặc mọi máy đều đạt tốc độ nhanh hơn.

Ví dụ:

~~~java
import java.util.List;

List<Integer> numbers = List.of(1, 2, 3, 4, 5, 6);

int sequential = numbers.stream()
        .mapToInt(n -> n * n)
        .sum();

int parallel = numbers.parallelStream()
        .mapToInt(n -> n * n)
        .sum();

System.out.println(sequential); // 91
System.out.println(parallel);   // 91
~~~

Cả hai đoạn mô tả cùng phép tính: bình phương rồi cộng. Dữ liệu nhỏ như sáu số **không phải** tình huống nên mặc định chọn song song; chi phí phân công và gộp có thể lớn hơn công việc thực tế.

## 2. `stream()`, `parallelStream()`, `parallel()` và `sequential()`

Ba cách phổ biến để thể hiện chế độ thực thi:

~~~java
import java.util.List;
import java.util.stream.Stream;

List<Integer> numbers = List.of(1, 2, 3, 4);

Stream<Integer> a = numbers.stream();
Stream<Integer> b = numbers.parallelStream();
Stream<Integer> c = numbers.stream().parallel();

System.out.println(a.isParallel()); // false
System.out.println(b.isParallel()); // true
System.out.println(c.isParallel()); // true
~~~

`parallel()` đặt pipeline vào chế độ song song, còn `sequential()` chuyển về tuần tự:

~~~java
long count = numbers.parallelStream()
        .filter(n -> n > 1)
        .sequential()
        .count();
~~~

`isParallel()` cho biết **chế độ hiện hành của Stream**, không đo số luồng đã hoạt động hoặc tốc độ. Các thao tác `parallel()` và `sequential()` **không tự kích hoạt một terminal operation**.

Một Stream vẫn có vòng đời **dùng một lần**. Sau `sum()`, `collect()`, `count()` hoặc một terminal operation khác, không được lấy cùng đối tượng Stream ra dùng lại cho một terminal operation thứ hai. Nếu cần so sánh sequential/parallel, hãy **tạo hai Stream mới từ nguồn có thể đọc lại**, không dùng lại một đối tượng Stream.

~~~java
List<Integer> source = List.of(1, 2, 3, 4);

int x = source.stream().mapToInt(Integer::intValue).sum();
int y = source.parallelStream().mapToInt(Integer::intValue).sum();
~~~

Trong ví dụ `source` là `List` bất biến nên có thể mở nhiều Stream; với nguồn I/O dùng một lần, việc lặp lại nguồn là vấn đề khác cần thiết kế riêng.

## 3. Từ một pipeline tới nhiều tác vụ

Trong chế độ tuần tự, một pipeline `map → filter → reduce` thường đưa từng phần tử qua các stage theo nhu cầu của terminal operation. Trong chế độ song song, Stream framework có thể **chia nguồn** và tạo nhiều tác vụ con.

~~~text
Nguồn: [1, 2, 3, 4, 5, 6, 7, 8]
                    |
              chia nguồn
              /         \
     [1, 2, 3, 4]     [5, 6, 7, 8]
        /    \            /    \
     [1,2]  [3,4]      [5,6]  [7,8]
       |      |          |      |
    map/sum map/sum   map/sum map/sum
       |      |          |      |
       +--+---+          +--+---+
          |                 |
       kết hợp           kết hợp
          +--------+--------+
                   |
               tổng cuối
~~~

Mỗi tác vụ thường xử lý **một đoạn dữ liệu riêng**, rồi kết quả cục bộ được kết hợp. Cấu trúc thực tế không phải lúc nào cũng chia làm hai phần bằng nhau hoặc tạo một task cho mỗi phần tử. Java có thể chọn ngưỡng chia theo kích thước và thông tin của nguồn.

Ba điều kiện then chốt:

1. **Có thể chia:** nguồn có thể tạo các phần độc lập để nhiều task tiếp tục xử lý.
2. **Có thể xử lý độc lập:** callback không phụ thuộc một biến mutable chung hoặc thứ tự thực thi ngầm.
3. **Có thể gộp:** phép gộp là phép hợp lệ cho cách phân nhóm kết quả do runtime lựa chọn.

Đó là lý do một pipeline mang tính khai báo và chứa callback thuần thường dễ chạy song song đúng hơn một vòng lặp có nhiều cập nhật trạng thái chung.

## 4. Spliterator là gì và vì sao nó có mặt?

`java.util.Spliterator<T>` kết hợp hai ý tưởng:

- **Duyệt** các phần tử của một nguồn, gần như một iterator.
- **Chia** phần còn lại của nguồn thành các phần có thể xử lý độc lập.

Tên gọi gợi ý *split + iterator*. Nó không phải một danh sách, một thread hay một executor; nó là giao diện **duyệt và chia nguồn** để Stream runtime có thể tổ chức công việc.

Một số phương thức quan trọng:

~~~java
// Mô tả chữ ký cốt lõi của java.util.Spliterator<T>:
boolean tryAdvance(
        java.util.function.Consumer<? super T> action
);

void forEachRemaining(
        java.util.function.Consumer<? super T> action
);

java.util.Spliterator<T> trySplit();

long estimateSize();

int characteristics();
~~~

Các phương thức phụ trợ gồm `getExactSizeIfKnown()`, `hasCharacteristics(int)` và `getComparator()` khi nguồn khai báo `SORTED`.

| Phương thức | Vai trò |
| --- | --- |
| `tryAdvance(action)` | Nếu còn phần tử, đưa **một phần tử** cho action và trả `true`; hết thì `false` |
| `forEachRemaining(action)` | Đưa các phần tử còn lại cho action theo hợp đồng |
| `trySplit()` | Thử tách một phần phần tử chưa duyệt, trả Spliterator mới hoặc `null` |
| `estimateSize()` | Ước lượng số phần tử còn lại; có thể không chính xác nếu nguồn không `SIZED` |
| `characteristics()` | Cung cấp các đặc tính của nguồn để runtime lập kế hoạch an toàn |

`trySplit()` **không tạo một thread**. Nó chỉ tạo khả năng có hai tập công việc; runtime quyết định có lập lịch các phần ấy cùng lúc hay không.

## 5. `tryAdvance`: duyệt phần tử theo nhu cầu

Một Spliterator có thể được lấy trực tiếp từ một Collection:

~~~java
import java.util.List;
import java.util.Spliterator;

List<String> names = List.of("An", "Bình", "Chi");
Spliterator<String> cursor = names.spliterator();

boolean first = cursor.tryAdvance(
        value -> System.out.println("Nhận: " + value)
);

System.out.println(first); // true

cursor.forEachRemaining(System.out::println);
// In các phần tử còn lại từ vị trí hiện tại.
~~~

`tryAdvance` **tiến trạng thái duyệt** của Spliterator. Không được hiểu nó như phép đọc ngẫu nhiên không làm thay đổi vị trí.

Trên một nguồn có thứ tự như `List`, ví dụ tuần tự này cho thấy thứ tự gặp phần tử. Với một nguồn không khai báo `ORDERED`, API không hứa thứ tự giống thứ tự hiển thị khi in hoặc thứ tự một tập hợp bất kỳ.

`forEachRemaining` là cách tiêu thụ các phần tử còn lại; nó **không làm Spliterator quay về đầu**. Giống Stream, một Spliterator đang duyệt **không phải cơ chế reset để đọc lại**.

## 6. `trySplit`: tách công việc, không sao chép mọi phần tử

Ví dụ thao tác trực tiếp trên Spliterator của danh sách:

~~~java
import java.util.List;
import java.util.Spliterator;

Spliterator<Integer> right =
        List.of(10, 20, 30, 40, 50, 60, 70, 80)
                .spliterator();

Spliterator<Integer> left = right.trySplit();

if (left != null) {
    System.out.println("Prefix:");
    left.forEachRemaining(System.out::println);
}

System.out.println("Remainder:");
right.forEachRemaining(System.out::println);
~~~

Với `List` có thứ tự, Spliterator trả về từ `trySplit` đại diện cho một **phần đầu (prefix)** của các phần tử chưa duyệt, còn Spliterator gốc được giữ lại cho phần còn lại. Chính xác số phần tử thuộc mỗi phía phụ thuộc cách nguồn triển khai `trySplit`; **không được giả định tỉ lệ 50/50 cho mọi nguồn**.

Sơ đồ:

~~~text
Trước split:
  right -> [10,20,30,40,50,60,70,80]

Sau split (minh họa một cách chia):
  left  -> [10,20,30,40]
  right -> [50,60,70,80]
~~~

Nếu `trySplit()` trả `null`, nguồn cho biết **không tách thêm được hoặc không muốn tách thêm tại thời điểm đó**. Runtime vẫn có thể duyệt tuần tự phần còn lại.

**Không tự dùng hai Spliterator đã chia để sửa cùng một nguồn trong khi duyệt**, trừ khi nguồn thực sự có hợp đồng concurrency phù hợp. Việc chia công việc không tự khiến `ArrayList` an toàn trước sửa đồng thời.

## 7. `estimateSize` và khả năng lập kế hoạch

`estimateSize()` cho Stream framework thông tin về **lượng dữ liệu còn lại**. Với nguồn biết chính xác số phần tử, giá trị có thể được cập nhật sau khi split và sau khi duyệt.

~~~java
import java.util.List;
import java.util.Spliterator;

Spliterator<Integer> s =
        List.of(1, 2, 3, 4).spliterator();

System.out.println(s.estimateSize()); // 4

s.tryAdvance(n -> {});
System.out.println(s.estimateSize()); // 3
~~~

Với `List` chuẩn có characteristic `SIZED`, kích thước phần còn lại được biết chính xác theo hợp đồng ổn định của nguồn. Với nguồn khác như generator hoặc kết nối streaming, `estimateSize()` có thể chỉ là ước lượng lớn, thậm chí dùng `Long.MAX_VALUE` để báo kích thước không biết.

Thông tin kích thước giúp runtime quyết định **có nên chia tiếp** và có thể giúp terminal operation tối ưu tính toán. Nhưng nó không cho biết toàn bộ chi phí: hai đoạn cùng 100 phần tử có thể có thời gian xử lý rất khác nhau nếu một đoạn chứa công việc nặng.

### Kích thước không thay thế phép đo hiệu năng

Một nguồn biết kích thước \(N\) rất lớn nhưng các phần tử chỉ cộng một số nguyên có thể vẫn chạy tuần tự nhanh hơn, vì tốn chi phí chia/gộp lớn hơn lợi ích của phân luồng.

## 8. Characteristics: hợp đồng mà Spliterator công bố

`Spliterator` định nghĩa những cờ đặc tính (*characteristics*) giúp runtime biết cách xử lý nguồn.

| Characteristic | Nội dung cần hiểu |
| --- | --- |
| `ORDERED` | Nguồn có *encounter order* được định nghĩa |
| `DISTINCT` | Các phần tử theo quan hệ bằng nhau của nguồn không trùng theo hợp đồng |
| `SORTED` | Các phần tử được sắp xếp theo một comparator hoặc thứ tự tự nhiên thích hợp |
| `SIZED` | Kích thước phần còn lại được biết chính xác theo hợp đồng |
| `SUBSIZED` | Spliterator và các Spliterator sinh ra khi split đều có `SIZED` |
| `NONNULL` | Nguồn không chứa phần tử `null` |
| `IMMUTABLE` | Nguồn của Spliterator không thể bị sửa cấu trúc theo cách phá hỏng việc duyệt |
| `CONCURRENT` | Nguồn được thiết kế cho việc sửa đồng thời theo hợp đồng của nó |

Một số lưu ý quan trọng:

- `ORDERED` là **thứ tự gặp phần tử**, không phải cam kết callback trên parallel stream chạy tuần tự.
- `SORTED` có những quy tắc riêng về comparator; Spliterator khai báo `SORTED` phải đáp ứng hợp đồng `getComparator()`.
- `SIZED` không có nghĩa “nguồn cố định theo mọi nghĩa” hoặc “được phép sửa tùy ý giữa lúc duyệt”.
- `SUBSIZED` là thông tin mạnh hơn `SIZED`: **mọi Spliterator sau khi chia** cũng biết kích thước đúng.
- `IMMUTABLE` nói về ổn định cấu trúc nguồn, **không tự làm các đối tượng phần tử bất biến sâu**.
- `CONCURRENT` nói về nguồn có thể xử lý sửa đồng thời, **không đồng nghĩa mọi callback và container kết quả đều thread-safe**.

Cờ phải **đúng với hành vi thật** của nguồn. Nếu một Spliterator tùy biến khai báo `SIZED` sai, những tối ưu hóa của Stream có thể tạo kết quả không đúng; nếu khai `SORTED` sai, runtime có thể bỏ qua thao tác sắp xếp cần thiết.

## 9. Kiểm tra đặc tính của một Spliterator

Ví dụ đối với một danh sách:

~~~java
import java.util.List;
import java.util.Spliterator;

Spliterator<Integer> spliterator =
        List.of(5, 10, 15).spliterator();

System.out.println(
        spliterator.hasCharacteristics(Spliterator.ORDERED)
);

System.out.println(
        spliterator.hasCharacteristics(Spliterator.SIZED)
);

System.out.println(
        spliterator.getExactSizeIfKnown()
);
~~~

Trên nguồn `List` chuẩn của ví dụ, `ORDERED` và `SIZED` là những thông tin phù hợp, `getExactSizeIfKnown()` trả `3`.

Một lưu ý thực hành: `Stream.spliterator()` cũng là **terminal operation** theo nghĩa lấy quyền duyệt từ Stream. Không gọi thêm `toList()` trên **cùng Stream** sau khi lấy Spliterator của nó; nếu cần thao tác riêng, tạo Stream mới từ Collection.

~~~java
var stream = List.of("a", "b").stream();
var cursor = stream.spliterator();

// Không tái sử dụng stream.toList() ở đây.
// Có thể dùng cursor để duyệt theo hợp đồng Spliterator.
~~~

Và không được kết luận mọi Spliterator từ mọi Collection có cùng tập cờ: `List`, `HashSet`, `ConcurrentHashMap` và các collection khác có hợp đồng khác nhau.

## 10. Cài đặt `Spliterator.OfInt` cho một khoảng số

Để thấy rõ cách chia nguồn, ta tự cài `Spliterator.OfInt` biểu diễn dải nguyên **`[startInclusive, endExclusive)`**. Mỗi Spliterator sở hữu một khoảng chưa được duyệt, không cần lưu toàn bộ phần tử trong mảng.

Ví dụ Java 17 **hoàn chỉnh, tự chứa**:

~~~java
import java.util.Objects;
import java.util.Spliterator;
import java.util.function.IntConsumer;
import java.util.stream.IntStream;
import java.util.stream.StreamSupport;

public class RangeSplitDemo {

    static final class RangeSpliterator
            implements Spliterator.OfInt {

        private int next;
        private final int endExclusive;

        RangeSpliterator(
                int startInclusive,
                int endExclusive
        ) {
            if (startInclusive < 0
                    || endExclusive < startInclusive) {
                throw new IllegalArgumentException(
                        "Khoảng phải không âm và hợp lệ");
            }

            this.next = startInclusive;
            this.endExclusive = endExclusive;
        }

        @Override
        public boolean tryAdvance(IntConsumer action) {
            Objects.requireNonNull(action);

            if (next >= endExclusive) {
                return false;
            }

            action.accept(next++);
            return true;
        }

        @Override
        public Spliterator.OfInt trySplit() {
            int remaining = endExclusive - next;
            if (remaining <= 1) {
                return null;
            }

            int mid = next + remaining / 2;

            // Spliterator mới nhận phần đầu chưa duyệt.
            Spliterator.OfInt prefix =
                    new RangeSpliterator(next, mid);

            // Đối tượng hiện tại giữ phần còn lại.
            next = mid;
            return prefix;
        }

        @Override
        public long estimateSize() {
            return (long) endExclusive - next;
        }

        @Override
        public int characteristics() {
            return Spliterator.ORDERED
                    | Spliterator.SIZED
                    | Spliterator.SUBSIZED
                    | Spliterator.IMMUTABLE
                    | Spliterator.NONNULL
                    | Spliterator.DISTINCT;
        }
    }

    public static void main(String[] args) {
        Spliterator.OfInt cursor =
                new RangeSpliterator(0, 16);

        IntStream stream =
                StreamSupport.intStream(cursor, true);

        int sum = stream.sum();
        System.out.println(sum); // 120

        // Tạo nguồn mới để chạy một pipeline khác.
        int evenSquares = StreamSupport
                .intStream(new RangeSpliterator(0, 8), true)
                .filter(n -> n % 2 == 0)
                .map(n -> n * n)
                .sum();

        System.out.println(evenSquares); // 56
    }
}
~~~

Đoạn mã `evenSquares` tính \(0^2+2^2+4^2+6^2=56\). Dữ liệu nhỏ chỉ để minh họa cách ghép Stream, không phải một benchmark.

### Những lựa chọn cài đặt có chủ đích

- `next` là trạng thái duyệt của **riêng một Spliterator**.
- `endExclusive` là cận trên không đổi.
- `trySplit` tạo một **prefix không chồng lấn** và cập nhật Spliterator gốc thành phần còn lại.
- `tryAdvance` chỉ đưa **một số** cho `IntConsumer`.
- `estimateSize` tính đúng số lượng còn lại vì cận khoảng được biết chính xác.
- `SIZED` và `SUBSIZED` đúng vì **mọi đoạn sau khi split** vẫn biết kích thước.
- `ORDERED` đúng vì các số được duyệt tăng theo thứ tự.
- `IMMUTABLE` đúng vì phạm vi số logic không thể bị sửa cấu trúc bên ngoài.
- `DISTINCT` đúng vì mỗi số trong đoạn chỉ xuất hiện một lần.
- `NONNULL` đúng vì primitive `int` không có `null`.

Ví dụ **không khai báo `SORTED`** mặc dù khoảng số thực sự tăng dần. Làm vậy để không phải bổ sung hợp đồng `getComparator` của `SORTED`; cờ này là một tối ưu tùy chọn khi cài đặt đúng. Không công bố một characteristic thường kém tối ưu hơn, nhưng **công bố sai có thể phá kết quả**.

## 11. Vì sao phần chia phải không trùng, không mất và đúng thứ tự khi ORDERED?

Với khoảng \([0,16)\), một lần `trySplit()` có thể tạo:

~~~text
Trước:
  current: [0,16)

Sau:
  prefix : [0, 8)
  current: [8,16)

Chia tiếp:
  [0,4) + [4,8) + [8,12) + [12,16)
~~~

Ta cần giữ bất biến **phân hoạch**:

\[
\operatorname{elements}(S)
=
\operatorname{elements}(S_{\text{prefix}})
\mathbin{+\!\!+}
\operatorname{elements}(S_{\text{remainder}}),
\]

trong đó \(+\!\!+\) là **nối dãy theo encounter order** khi nguồn khai báo `ORDERED`. Không phần tử nào bị mất hoặc bị đếm hai lần do thao tác split.

Một cài đặt `trySplit` sai có thể:

- Trả phần đầu `[0,8)` nhưng **không cập nhật** đoạn còn lại: phần tử `0..7` bị lặp.
- Cập nhật cận sai khiến `7` hoặc `8` không được xử lý.
- Trả một đoạn phía sau thay vì prefix nhưng vẫn khai `ORDERED`, gây sai thứ tự khi framework gộp.
- Công bố kích thước sai so với số phần tử còn duyệt.
- Chia các cursor cùng trỏ vào một trạng thái cập nhật không đồng bộ.

**Một Spliterator cụ thể không nên được nhiều thread gọi `tryAdvance` đồng thời** như một concurrent queue. Chiến lược thông thường là **split trước thành những vùng độc lập**, sau đó mỗi tác vụ dùng phần của mình. Tính an toàn đến từ phân hoạch, không phải từ việc mọi phép đọc đều phải khóa chung một cursor.

## 12. `StreamSupport`: nối Spliterator tùy biến với Stream

`java.util.stream.StreamSupport` tạo Stream từ một Spliterator:

~~~java
import java.util.Spliterator;
import java.util.stream.IntStream;
import java.util.stream.StreamSupport;

Spliterator.OfInt source =
        new RangeSplitDemo.RangeSpliterator(0, 100);

IntStream parallel =
        StreamSupport.intStream(source, true);

long total = parallel.asLongStream().sum();

System.out.println(total); // 4950
~~~

Tham số `true` chỉ định chế độ song song. `false` yêu cầu tuần tự. Nếu nguồn không thể chia hiệu quả, gắn cờ `parallel` **không tự tạo ra công việc song song cân bằng**.

Ngoài overload nhận Spliterator trực tiếp, `StreamSupport` có overload nhận **Supplier tạo Spliterator** và characteristic được khai báo, cho phép kiểm soát hơn về thời điểm lấy nguồn. Đây là thiết kế hữu ích với nguồn có tính *late binding*, nhưng phải bảo đảm các cờ được cung cấp **trùng với đặc tính thực tế** của Spliterator mà Supplier trả về.

Không nên dùng `StreamSupport` tùy biến khi `IntStream.range`, `Collection.stream` hoặc một nguồn chuẩn đã đáp ứng yêu cầu. Với dãy số nguyên, `IntStream.range(0, 100)` đơn giản và thường được tối ưu hơn việc tự cài lại Spliterator.

## 13. Fork/Join và các luồng thực thi: điều được biết và điều không được cam kết

Một implementation Parallel Stream thường sử dụng cơ chế **fork/join**: một tác vụ lớn được tách thành tác vụ nhỏ, các worker thực hiện chúng và kết quả được gộp. Trong OpenJDK thông dụng, nhiều pipeline song song mặc định dùng các worker của `ForkJoinPool.commonPool()`, đôi khi có cả thread gọi tham gia xử lý.

Tuy nhiên, **không nên viết nghiệp vụ dựa trên**:

- Đúng một số lượng thread cố định.
- Mỗi phần tử chạy trên thread riêng.
- Một phần dữ liệu luôn được gán cho cùng worker.
- Một thứ tự cụ thể của `System.out.println` trong callback.
- Việc chỉnh pool mặc định sẽ luôn cải thiện hiệu năng.
- Mọi JDK/triển khai đều dùng cùng chiến lược phân công.

Một thử nghiệm quan sát tên thread:

~~~java
import java.util.stream.IntStream;

IntStream.range(0, 12)
        .parallel()
        .map(n -> {
            System.out.println(
                    Thread.currentThread().getName() + ": " + n
            );
            return n * n;
        })
        .sum();
~~~

Có thể thấy nhiều thread trong một số lần chạy, nhưng với nguồn nhỏ, JVM và môi trường cụ thể, không nên đòi đúng số worker hoặc thứ tự log. Đoạn này **chỉ phục vụ quan sát**, không phải API lấy lịch phân công được bảo đảm.

**Chú ý:** nếu callback chặn lâu vì HTTP hoặc database, việc sử dụng parallel stream có thể chiếm worker của pool. Đối với công việc I/O chặn cần độ tin cậy, cân nhắc executor được quản lý tường minh hoặc mô hình bất đồng bộ phù hợp; không giả định parallel stream là scheduler chung cho mọi loại tác vụ.

## 14. Encounter order khác với thứ tự chạy callback

Một `List` là nguồn có **encounter order**. Parallel Stream có thể xử lý phần tử bất kỳ thứ tự thời gian nào, nhưng một số terminal operations vẫn giữ kết quả theo encounter order.

~~~java
import java.util.List;

List<Integer> doubled = List.of(1, 2, 3, 4)
        .parallelStream()
        .map(n -> n * 2)
        .toList();

System.out.println(doubled); // [2, 4, 6, 8]
~~~

`toList()` với nguồn có thứ tự cho kết quả giữ thứ tự gặp phần tử theo hợp đồng. **Điều này không buộc các lần `map` thực thi từ 1 tới 4 theo thời gian.**

So sánh hai terminal operations:

~~~java
List.of("A", "B", "C", "D")
        .parallelStream()
        .forEach(System.out::print);

// Thứ tự in không được bảo đảm.

List.of("A", "B", "C", "D")
        .parallelStream()
        .forEachOrdered(System.out::print);

// Giữ thứ tự A, B, C, D của nguồn có thứ tự.
~~~

`forEachOrdered` áp đặt thứ tự cho **hành động kết thúc**, do đó có thể hạn chế lợi ích song song hoặc tăng chi phí điều phối. Nó **không** có nghĩa mọi intermediate callback trước đó bắt buộc đã chạy tuần tự theo thứ tự.

### `unordered()` không phải lệnh xáo trộn

`unordered()` bỏ yêu cầu duy trì encounter order ở những nơi có thể, giúp một số thao tác triển khai linh hoạt hơn. Nó **không tự tạo thứ tự ngẫu nhiên** và không hứa nhanh hơn trong mọi pipeline.

Chỉ dùng `unordered()` khi nghiệp vụ thực sự không cần thứ tự, ví dụ đếm số phần tử hoặc tính tổng với phép gộp hợp lệ; không dùng khi thứ tự có ý nghĩa như “lấy ba thông báo đầu tiên theo thời gian”.

## 15. `findFirst`, `findAny` và short-circuit trong song song

Một short-circuit terminal operation có thể dừng khi đã đủ thông tin:

- `findFirst()`: chọn phần tử đầu theo encounter order khi nguồn có thứ tự.
- `findAny()`: có thể chọn **bất kỳ** phần tử phù hợp.
- `anyMatch()`: đủ nếu thấy một phần tử thỏa điều kiện.
- `allMatch()`: đủ nếu thấy một phần tử không thỏa điều kiện.
- `noneMatch()`: đủ nếu thấy một phần tử thỏa điều kiện.

~~~java
import java.util.OptionalInt;
import java.util.stream.IntStream;

OptionalInt first = IntStream.range(1, 100)
        .parallel()
        .filter(n -> n % 7 == 0)
        .findFirst();

System.out.println(first); // OptionalInt[7]
~~~

Trong một ordered stream, `findFirst` phải tôn trọng thứ tự. Ngược lại:

~~~java
OptionalInt any = IntStream.range(1, 100)
        .parallel()
        .filter(n -> n % 7 == 0)
        .findAny();

// Có thể là một số chia hết cho 7 bất kỳ trong miền.
~~~

**Short-circuit không đồng nghĩa “chỉ xử lý đúng từng ấy phần tử”.** Trong chế độ song song, một số task khác có thể đã bắt đầu hoặc đã tính nhiều phần tử trước khi tác vụ tìm được kết quả. Vì vậy, không đặt các tác dụng phụ không thể hoàn nguyên như thu tiền hay gửi email vào `map` rồi dựa vào `findAny`/`anyMatch` để nghĩ rằng chỉ một hành động xảy ra.

## 16. `limit`, `skip`, `distinct`, `sorted` và rào cản khi song song

Một số thao tác dễ song song hơn các thao tác khác.

| Thao tác | Đặc điểm | Cảnh báo hiệu năng |
| --- | --- | --- |
| `map` thuần | Ánh xạ độc lập từng phần tử | Thường dễ phân chia |
| `filter` thuần | Chọn phần tử độc lập | Số kết quả không còn cố định từ kích thước nguồn |
| `mapToLong(...).sum()` | Ánh xạ và giảm bằng tổng | Hợp với phân đoạn và gộp |
| `distinct()` | Cần loại trùng trên toàn luồng | Có thể tốn bộ nhớ/đồng bộ, đặc biệt khi ordered |
| `sorted()` | Cần tổ chức dữ liệu theo thứ tự so sánh | Có thể cần đệm, sắp xếp và phối hợp |
| `limit(n)` trên ordered stream | Phải chọn **n phần tử đầu** | Có thể đắt khi song song phải bảo toàn thứ tự |
| `skip(n)` trên ordered stream | Bỏ đúng tiền tố | Có thể tốn chi phí phối hợp |
| `takeWhile` trên ordered stream | Chọn tiền tố theo predicate | Có thể hạn chế tự do song song |

Ví dụ hai pipeline **khác nghĩa**:

~~~java
import java.util.List;

List<Integer> a = List.of(8, 3, 9, 1).parallelStream()
        .sorted()
        .limit(2)
        .toList(); // [1, 3]

List<Integer> b = List.of(8, 3, 9, 1).parallelStream()
        .limit(2)
        .sorted()
        .toList(); // [3, 8]
~~~

Đổi vị trí stage không chỉ tối ưu tốc độ; nó có thể **đổi kết quả**. Phép viết lại pipeline phải giữ luật ngữ nghĩa.

Với nguồn có thứ tự và một `limit` lớn, có thể cân nhắc chế độ tuần tự nếu chi phí giữ thứ tự vượt lợi ích phân luồng. Nếu nghiệp vụ không cần thứ tự, `unordered()` có thể tạo thêm không gian tối ưu, nhưng phải xác định rõ hậu quả đối với giá trị được chọn.

## 17. Phép gộp song song cần tính kết hợp

Trong toán học và lập trình hàm, phép toán \(\oplus\) có tính **kết hợp** khi:

\[
(a\oplus b)\oplus c
=
a\oplus(b\oplus c).
\]

Vì Parallel Stream có thể chia dữ liệu và gộp các kết quả theo nhiều cách, một phép reduce phải đáp ứng những điều kiện như **giá trị đơn vị** và **tính kết hợp**.

Ví dụ cộng số nguyên nhỏ:

~~~java
import java.util.List;

int sum = List.of(1, 2, 3, 4)
        .parallelStream()
        .reduce(0, Integer::sum);

System.out.println(sum); // 10
~~~

Giá trị `0` là đơn vị của phép cộng:

\[
0+x=x=x+0.
\]

Phép cộng số nguyên theo số học thông thường có tính kết hợp. Với `int` Java, cộng dùng số học cố định theo modulo nên kết quả vẫn theo ngữ nghĩa wraparound; tuy nhiên **tràn số có thể không phù hợp với nghiệp vụ**. Nếu cần phát hiện tràn hoặc số lớn hơn giới hạn, chọn miền số/chiến lược kiểm tra phù hợp.

### Phản ví dụ: trừ không có tính kết hợp

~~~java
int result = List.of(10, 3, 2)
        .parallelStream()
        .reduce(0, (a, b) -> a - b);

// KHÔNG suy luận đây là "10 - 3 - 2".
// Phép trừ không có tính kết hợp phù hợp cho reduce song song.
~~~

Vì:

\[
(10-3)-2=5,\qquad 10-(3-2)=9,
\]

các cách nhóm khác nhau có thể tạo kết quả khác nhau. Thậm chí `0` không phải một **đơn vị hai phía** của phép trừ (\(x-0=x\), nhưng \(0-x\neq x\)).

**Không dùng phép reduce song song khi hàm gộp phụ thuộc thứ tự nhóm**, chẳng hạn trừ, chia hoặc nối chuỗi mà lại giả định một thứ tự không được bảo đảm.

## 18. Giảm dữ liệu thuần: ưu tiên primitive stream khi phù hợp

Nếu đang xử lý số lượng lớn giá trị số, `IntStream`, `LongStream` và `DoubleStream` giúp tránh boxing/unboxing không cần thiết.

~~~java
import java.util.List;

record Invoice(long amountCents, boolean settled) {}

List<Invoice> invoices = List.of(
        new Invoice(50_000L, true),
        new Invoice(40_000L, false),
        new Invoice(70_000L, true)
);

long totalSettled = invoices.parallelStream()
        .filter(Invoice::settled)
        .mapToLong(Invoice::amountCents)
        .sum();

System.out.println(totalSettled); // 120000
~~~

Mẫu này phù hợp nếu `Invoice` là dữ liệu bất biến, nguồn không bị sửa khi duyệt, predicate không có hiệu ứng, và miền số không vượt giới hạn `long`.

Một phép tính thuần có thể diễn đạt bằng `mapToLong(...).sum()`, thay vì sử dụng một biến `long sum` bên ngoài để tăng qua `forEach`.

### Không lạm dụng `parallel()` cho bộ dữ liệu nhỏ

Ví dụ ba hóa đơn ở trên dùng song song chỉ để minh họa cú pháp. Với dữ liệu nhỏ, thường không có đủ công việc để bù chi phí phân đoạn, lập lịch và kết hợp.

## 19. Số thực: phép toán có vẻ kết hợp nhưng tính toán máy có sai khác

Với `double`, phép cộng dấu phẩy động **không hoàn toàn có tính kết hợp** do làm tròn:

\[
(a+b)+c \neq a+(b+c)
\]

cho một số giá trị `a,b,c`.

Ví dụ:

~~~java
double a = 1e16;
double b = -1e16;
double c = 1.0;

System.out.println((a + b) + c); // 1.0
System.out.println(a + (b + c)); // 0.0
~~~

Do Parallel Stream có thể nhóm phép cộng theo cấu trúc khác, `DoubleStream.sum()` có thể cho khác biệt nhỏ về kết quả số học so với một thứ tự cộng tuần tự cụ thể. Java có thể áp dụng thuật toán bù sai số ở một số reduction, nhưng **không được xem một phép tổng song song là phép toán đại số chính xác tuyệt đối**.

Khi nghiệp vụ đòi tính toán chính xác với tiền, hãy dùng số nguyên đơn vị tiền, `BigDecimal` hoặc một chiến lược số học được định nghĩa rõ. Khi kiểm thử số thực, cân nhắc sai số cho phép và tính ổn định giữa các thứ tự gộp.

## 20. `collect` và vai trò của accumulator/combiner

Một reduction song song không chỉ áp dụng một hàm cho các phần tử; nó còn phải gộp **kết quả cục bộ**.

Với `Collector<T,A,R>`, những thành phần quan trọng là:

- **Supplier:** tạo một accumulator mới.
- **Accumulator:** thêm một phần tử vào accumulator.
- **Combiner:** gộp hai accumulator.
- **Finisher:** chuyển trạng thái tích lũy sang kết quả cuối nếu cần.
- **Characteristics:** mô tả tính chất như `CONCURRENT`, `UNORDERED`, `IDENTITY_FINISH`.

Ví dụ collector tiêu chuẩn:

~~~java
import java.util.List;
import java.util.stream.Collectors;

List<Integer> squares = List.of(1, 2, 3, 4)
        .parallelStream()
        .map(n -> n * n)
        .collect(Collectors.toList());

System.out.println(squares); // [1, 4, 9, 16]
~~~

Người gọi không cần tự tạo một `ArrayList` dùng chung và không cần khóa cho từng lần thêm. Framework có thể dùng các accumulator cục bộ và combiner phù hợp với Collector.

**Không nên suy ra `Collectors.toList()` luôn tạo `ArrayList` hoặc luôn trả danh sách mutable.** API không cam kết lớp triển khai hay khả năng sửa kết quả. `Stream.toList()` (Java 16+) trả danh sách không sửa được qua API.

### Collector tùy biến: phép gộp là một phần của hợp đồng

Một ví dụ thu thập các số nguyên vào danh sách:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.stream.Collector;

Collector<Integer, List<Integer>, List<Integer>> toList =
        Collector.of(
                ArrayList::new,
                List::add,
                (left, right) -> {
                    left.addAll(right);
                    return left;
                }
        );

List<Integer> output = List.of(1, 2, 3, 4)
        .parallelStream()
        .collect(toList);

System.out.println(output); // [1, 2, 3, 4]
~~~

Đây là ví dụ cho thấy **combiner không được bỏ quên dữ liệu của vế phải**. Nó không có characteristic `CONCURRENT`: framework phải tôn trọng cách tổ chức những accumulator cục bộ khi chạy song song.

Nếu thêm `Collector.Characteristics.CONCURRENT` một cách tùy tiện trong khi accumulator dùng `ArrayList` không thread-safe, code có thể sai khi framework tích lũy đồng thời vào **cùng một container**. Characteristics là **cam kết hành vi**, không phải cờ yêu cầu “chạy nhanh hơn”.

## 21. Lỗi phổ biến: sửa danh sách chung trong `forEach`

Một phản ví dụ rất thường gặp:

~~~java
import java.util.ArrayList;
import java.util.List;

List<Integer> result = new ArrayList<>();

List.of(1, 2, 3, 4, 5, 6)
        .parallelStream()
        .forEach(n -> result.add(n * n));

// KHÔNG AN TOÀN: ArrayList không hỗ trợ add đồng thời
// không đồng bộ vào cùng một instance.
~~~

Kết quả có thể sai số lượng, mất phần tử, hoặc sinh lỗi khó lặp lại tùy điều kiện chạy. Trên tập dữ liệu nhỏ, chương trình **có thể tình cờ chạy đúng**, nhưng điều đó không làm thiết kế an toàn.

Cách phù hợp:

~~~java
List<Integer> result = List.of(1, 2, 3, 4, 5, 6)
        .parallelStream()
        .map(n -> n * n)
        .toList();

System.out.println(result); // [1, 4, 9, 16, 25, 36]
~~~

Điểm mạnh không chỉ là “danh sách được khóa đúng” mà là **logic ánh xạ không cần trạng thái chia sẻ ở nơi gọi**.

### AtomicInteger không biến ý nghĩa thành thuần

~~~java
import java.util.concurrent.atomic.AtomicInteger;

AtomicInteger counter = new AtomicInteger();

List.of(1, 2, 3, 4)
        .parallelStream()
        .map(n -> counter.incrementAndGet())
        .toList();
~~~

Mỗi lần tăng của `AtomicInteger` là nguyên tử, nhưng **giá trị gắn với từng phần tử phụ thuộc thứ tự lịch chạy**. Kết quả đầu ra có thể mang các số đếm khác nhau theo vị trí. Atomicity của một phép cập nhật **không phải** tính xác định hoặc tính thuần.

Nếu muốn gán số thứ tự theo encounter order, hãy dùng nguồn có chỉ số rõ như `IntStream.range(0, size)` và ánh xạ index sang dữ liệu; không tạo chỉ số từ side effect của một counter chia sẻ.

## 22. `reduce` có accumulator mutable là bẫy

Ví dụ sai:

~~~java
// KHÔNG AN TOÀN / KHÔNG HỢP ĐỒNG REDUCTION:
//
// List<Integer> items = List.of(1, 2, 3, 4);
// List<Integer> output = items.parallelStream().reduce(
//     new ArrayList<Integer>(),
//     (acc, n) -> {
//         acc.add(n);
//         return acc;
//     },
//     (left, right) -> {
//         left.addAll(right);
//         return left;
//     }
// );
~~~

Trong overload `reduce(identity, accumulator, combiner)`, identity được coi là một giá trị **đơn vị** cho phép gộp. Nếu nó là một container mutable dùng chung và bị accumulator sửa trực tiếp, các task có thể ảnh hưởng nhau và vi phạm hợp đồng kết hợp/identity.

Nếu muốn thu thập vào một đối tượng mutable, dùng `collect` với supplier tạo container riêng, accumulator và combiner:

~~~java
List<Integer> output = List.of(1, 2, 3, 4)
        .parallelStream()
        .collect(
                ArrayList::new,
                List::add,
                List::addAll
        );
~~~

Đây là overload ba tham số của `Stream.collect`. Nó cho phép framework tạo nhiều accumulator riêng và kết hợp chúng theo hợp đồng; không yêu cầu người gọi tự đồng bộ một danh sách chia sẻ.

**Quy tắc:** dùng `reduce` cho phép gộp giá trị thuần với đơn vị đúng; dùng `collect` khi cần tích lũy trạng thái mutable trong các container do framework quản lý.

## 23. Song song hóa nguồn nào thường thuận lợi?

Khả năng chia nguồn ảnh hưởng đáng kể đến hiệu năng.

| Nguồn | Khả năng chia khái quát | Ghi chú |
| --- | --- | --- |
| Mảng / `ArrayList` | Thường tốt | Có truy cập theo đoạn/chỉ số và biết kích thước |
| `IntStream.range` / `LongStream.range` | Thường tốt | Biết khoảng số, tránh boxing |
| `HashSet` | Có thể chia | Thứ tự gặp không được bảo đảm |
| `LinkedList` | Có thể khó cân bằng bằng chỉ số | Không có truy cập ngẫu nhiên O(1); phải xem Spliterator thực tế |
| Stream từ generator vô hạn | Phụ thuộc nguồn | Không phải mọi nguồn đều có kích thước/điểm chia hữu ích |
| Dòng từ `Files.lines` | Phụ thuộc charset/file/cách duyệt | I/O và quản lý đóng nguồn có thể chi phối chi phí |
| Iterator tùy biến không biết kích thước | Thường khó chia cân bằng | Có thể cần buffering hoặc custom Spliterator |

Đây là đánh giá **khái quát**, không phải bảng kết luận hiệu năng cho tất cả JDK. Một Spliterator có `trySplit()` tốt và các cờ đúng giúp framework lập lịch tốt hơn, nhưng **nó không biến I/O chặn thành phép tính CPU thuần**.

Nguồn `Files.lines` giữ tài nguyên cần đóng:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.stream.Stream;

static long countMatches(Path file) throws IOException {
    try (Stream<String> lines = Files.lines(file)) {
        return lines.parallel()
                .filter(line -> line.contains("ERROR"))
                .count();
    }
}
~~~

Đoạn này minh họa cú pháp và trách nhiệm `try-with-resources`, **không khẳng định `parallel()` đọc file nhanh hơn**. Với nhiều nguồn I/O, nút thắt có thể là tốc độ đĩa, bộ giải mã, mạng, số file descriptor hoặc khả năng chia. Chọn parallel sau khi đo trên dữ liệu thật.

## 24. Đo hiệu năng: chi phí chia, lịch chạy và gộp

Một mô hình tư duy đơn giản:

\[
T_{\text{parallel}}
\approx
T_{\text{split}}+
T_{\text{schedule}}+
T_{\text{work}}+
T_{\text{combine}}+
T_{\text{coordination}}.
\]

Nếu thời gian công việc trên mỗi phần tử rất nhỏ, phần split/schedule/combine có thể chi phối. Nếu công việc nặng và độc lập, chia đều cho nhiều lõi có thể hữu ích.

Giả sử một tỷ lệ \(p\) của công việc có thể song song hóa và một tỷ lệ \(1-p\) bắt buộc tuần tự. Một mô hình lý tưởng kiểu **định luật Amdahl** cho mức tăng tốc trên \(k\) bộ xử lý là:

\[
S(k)\le
\frac{1}{(1-p)+p/k}.
\]

Đây là mô hình giới hạn, **không phải dự báo tốc độ chính xác** cho Java Stream. Nó chưa kể chi phí phân đoạn, lock, GC, bộ nhớ, phân phối tải không đều hoặc tranh chấp với tác vụ khác.

### Thử nghiệm so sánh sơ bộ

~~~java
import java.util.stream.LongStream;

static long computeSequential(long n) {
    return LongStream.range(0, n)
            .map(x -> x % 1000)
            .sum();
}

static long computeParallel(long n) {
    return LongStream.range(0, n)
            .parallel()
            .map(x -> x % 1000)
            .sum();
}
~~~

Hai hàm có thể dùng để **đặt ra giả thuyết** đo lường, không nên chạy một lần rồi kết luận nhanh/chậm. JVM có JIT, tối ưu máy, warm-up, GC, biến thiên tải và hiệu ứng cache.

Để benchmark đáng tin hơn:

1. Dùng **JMH** hoặc phương pháp đo phù hợp có warm-up và nhiều lượt.
2. Đo trên dữ liệu, kích thước và cấu hình lõi CPU sát production.
3. Kiểm tra **kết quả giống nhau theo hợp đồng**, không đổi nghĩa chỉ để tăng tốc.
4. Đo throughput, latency và phân phối p95/p99 nếu nghiệp vụ liên quan.
5. Theo dõi CPU, GC, cấp phát bộ nhớ, blocking, common pool contention.
6. Xem tác động lên **các request đồng thời khác**, không chỉ một phép tính riêng lẻ.
7. Cân nhắc so sánh với vòng lặp thuần và thuật toán tuần tự được tối ưu trước khi chọn song song.

**Tốc độ đúng một phép tính không đồng nghĩa throughput toàn hệ thống tốt hơn.** Một parallel stream đơn lẻ có thể tranh worker với các request khác.

## 25. Khi nào Parallel Stream không phải công cụ phù hợp?

Những trường hợp cần cân nhắc công cụ khác:

- **I/O chặn có độ trễ cao**: HTTP, database, file remote; cần giới hạn concurrency, timeout, retry và bulkhead rõ.
- **Tác vụ có trạng thái phức tạp**: mỗi bước phụ thuộc kết quả trước theo thứ tự.
- **Nghĩa vụ đúng-một-lần**: gửi email, thu tiền, chuyển tiền, ghi audit; cần transaction hoặc idempotency.
- **Cần điều khiển executor**: giới hạn worker, ưu tiên, backpressure, quota tài nguyên.
- **Nguồn không chia được**: một cursor tuyến tính trên thiết bị hoặc giao thức.
- **Tác vụ quá nhỏ**: overhead lớn hơn chi phí tính toán.
- **Nhà cung cấp kết quả yêu cầu thứ tự chặt**: `forEachOrdered` có thể làm mất lợi ích song song.

Một số giải pháp thay thế:

| Nhu cầu | Công cụ cân nhắc |
| --- | --- |
| Biến đổi dữ liệu nhỏ, rẻ | Stream tuần tự hoặc vòng lặp |
| CPU nặng, nhiều phần độc lập | Parallel Stream hoặc executor chia tác vụ rõ |
| Nhiều I/O có giới hạn song song | Executor được kiểm soát, `CompletableFuture`, virtual threads tùy môi trường |
| Pipeline bất đồng bộ cần backpressure | Mô hình reactive/queue phù hợp |
| Trạng thái bền vững và giao dịch | Application service + repository/transaction/outbox |
| Xử lý batch theo chunk với checkpoint | Job runner có chunking và quản lý retry riêng |

`CompletableFuture` hay virtual threads cũng **không tự làm một callback có side effect thành thuần**. Chúng giải quyết vấn đề tổ chức thực thi, trong khi quyết định nghiệp vụ và tính nhất quán vẫn phải được thiết kế riêng.

## 26. Kiểm thử Parallel Stream: kiểm tra kết quả và bất biến

Với phép biến đổi thuần, kiểm thử nên tập trung **đầu ra** và **các tính chất không phụ thuộc lịch chạy**, không phải tên thread hoặc thứ tự log.

~~~java
import java.util.List;
import java.util.stream.IntStream;

List<Integer> input = IntStream.range(0, 1000)
        .boxed()
        .toList();

long sequential = input.stream()
        .filter(n -> n % 3 == 0)
        .mapToLong(n -> (long) n * n)
        .sum();

long parallel = input.parallelStream()
        .filter(n -> n % 3 == 0)
        .mapToLong(n -> (long) n * n)
        .sum();

assert sequential == parallel;
~~~

Với dữ liệu không tràn và phép cộng `long` phù hợp, hai pipeline có cùng ngữ nghĩa. Nếu dùng `double`, kiểm thử số thực cần xét sai số và quy tắc gộp khác nhau.

### Kiểm thử custom Spliterator

Với `RangeSpliterator` ở mục 10, cần kiểm tra:

1. Dải rỗng `[5,5)` trả `false` ngay và kích thước bằng `0`.
2. Dải một phần tử `[5,6)` không chia tiếp được và chỉ xuất hiện `5`.
3. Dải nhiều phần tử sau `trySplit` có **tổng kích thước đúng**.
4. Duyệt `prefix` rồi `remainder` cho **đủ dãy gốc đúng thứ tự**.
5. Split lặp nhiều lần không làm mất hoặc lặp số.
6. `estimateSize` giảm chính xác sau `tryAdvance`.
7. StreamSupport chạy sequential và parallel cho cùng giá trị sau reduction hợp lệ.
8. Những cờ công bố có thể được chứng minh từ cách cài đặt.

Ví dụ kiểm tra kích thước:

~~~java
import java.util.Spliterator;

Spliterator.OfInt rest =
        new RangeSplitDemo.RangeSpliterator(0, 16);

Spliterator.OfInt prefix = rest.trySplit();

assert prefix != null;
assert prefix.estimateSize() + rest.estimateSize() == 16;
assert prefix.hasCharacteristics(Spliterator.SIZED);
assert rest.hasCharacteristics(Spliterator.SUBSIZED);
~~~

Trong kiểm thử sản phẩm, có thể dùng JUnit; Java `assert` cần bật bằng `-ea`. Với Spliterator, nên có cả unit test của `trySplit` và test tích hợp qua `StreamSupport`.

## 27. Những sai lầm thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
| --- | --- |
| “Gọi `parallel()` là tạo một thread cho từng phần tử.” | Runtime phân công các chunk công việc; số worker và lịch chạy không cố định |
| “Spliterator thực thi song song.” | Spliterator cung cấp **duyệt và chia nguồn**; runtime lập lịch |
| “`trySplit` lúc nào cũng chia đúng đôi.” | Chiến lược và tỉ lệ chia tùy nguồn |
| “`SIZED` có nghĩa nguồn bất biến.” | Nó nói kích thước theo hợp đồng; không tự bảo đảm deep immutability |
| “`CONCURRENT` làm mọi lambda thread-safe.” | Chỉ mô tả đặc tính nguồn, không bảo vệ callback hoặc output |
| “`ORDERED` nghĩa callback phải chạy theo thứ tự.” | Encounter order khác thời gian thực thi; `forEach` có thể đảo thứ tự |
| “`forEachOrdered` làm toàn pipeline tuần tự.” | Nó áp thứ tự cho hành động kết thúc, có thể tốn phối hợp |
| “`findAny` luôn chọn phần tử đầu tiên.” | Không; dùng `findFirst` nếu cần thứ tự nguồn |
| “`limit(10)` bảo đảm chỉ 10 callback chạy.” | Song song/short-circuit có thể xử lý thêm phần tử hoặc stage |
| “Parallel stream làm `ArrayList.add` chung an toàn.” | Không; shared mutable state có thể gây race |
| “AtomicInteger khiến mọi tính toán xác định.” | Atomicity không bảo đảm giá trị gắn với phần tử theo lịch chạy |
| “`reduce` có thể dùng một danh sách mutable làm identity chung.” | Sai hợp đồng; dùng `collect` |
| “Combiner được phép bỏ các kết quả cục bộ.” | Nó phải gộp đúng ngữ nghĩa |
| “Tăng cờ `CONCURRENT` cho Collector là tối ưu vô hại.” | Sai characteristic có thể gây race và kết quả lỗi |
| “Phép trừ hoặc chia là phép reduce song song bình thường.” | Chúng không thỏa luật đơn vị/kết hợp cần thiết |
| “Cộng `double` chắc chắn giống bit-for-bit giữa hai thứ tự gộp.” | Floating-point làm tròn nên có thể khác |
| “`parallelStream` luôn nhanh hơn `stream`.” | Overhead và đặc tính nguồn có thể làm chậm hơn |
| “Đọc `Files.lines` bằng parallel tự động giải phóng tệp.” | Cần `try-with-resources`, quản lý nguồn I/O |
| “Một lần benchmark đủ để chọn kiến trúc.” | Cần warm-up, nhiều lượt và tải thực tế |

## 28. Quy trình quyết định dùng Parallel Stream

Khi đứng trước một pipeline cần tối ưu, nên trả lời theo thứ tự:

1. **Đã có phép tính tuần tự đúng chưa?** Định nghĩa kết quả mong muốn, thứ tự cần giữ, các trường hợp biên và miền số.
2. **Callback có thuần, stateless và không tương tác nguồn đang bị sửa không?** Nếu không, cần refactor trước.
3. **Nguồn Spliterator có thể chia và mô tả kích thước tốt không?** Kiểm tra nguồn thực, đừng suy từ tên kiểu.
4. **Khối lượng tính toán đủ lớn chưa?** Nếu mỗi phần tử chỉ vài phép toán rẻ, song song có thể không đáng.
5. **Reduction có đơn vị và phép gộp hợp lệ không?** Kiểm tra associativity, đặc biệt với phép biến đổi phức tạp.
6. **Có yêu cầu encounter order không?** `findFirst`, `limit`, `distinct`, `sorted` có thể tăng chi phí.
7. **Có I/O hoặc blocking không?** Nếu có, cần giới hạn concurrency và quản lý tài nguyên rõ, có thể chọn công cụ khác.
8. **Collector có đúng characteristics không?** Không gắn `CONCURRENT` chỉ vì muốn nhanh.
9. **Đã đo tốc độ trên workload và cấu hình thực chưa?** So sánh với tuần tự và vòng lặp tối ưu.
10. **Đã kiểm tra tác động ở cấp hệ thống chưa?** Số request đồng thời, CPU, pool contention và tail latency đều quan trọng.

Parallel Stream là một cách **diễn đạt sự song song có giới hạn**, không phải thay thế cho phân tích thuật toán và đo hiệu năng.

## 29. Bài tập vận dụng

**Bài 1 — concurrency và parallelism.** Giải thích hai khái niệm bằng tình huống một CPU luân phiên xử lý hai tác vụ và hai CPU cùng xử lý hai phần. `parallelStream()` yêu cầu điều gì ở runtime?

**Bài 2 — nguồn và terminal.** Cho `List.of(1,2,3,4)`. Viết hai pipeline tính tổng bình phương bằng `stream()` và `parallelStream()`; vì sao không dùng lại một đối tượng Stream sau `sum()`?

**Bài 3 — hợp đồng Spliterator.** Nêu vai trò của `tryAdvance`, `trySplit`, `estimateSize` và `characteristics`. Vì sao `trySplit()` không tự tạo một thread?

**Bài 4 — phân hoạch khoảng.** Một `RangeSpliterator(0,16)` gọi `trySplit()` và chia đều. Đoạn nào là prefix, đoạn nào là remainder? Những bất biến nào phải đúng sau split?

**Bài 5 — cờ đặc tính.** Giải thích khác nhau giữa `SIZED` và `SUBSIZED`, `ORDERED` và `SORTED`, `IMMUTABLE` và `CONCURRENT`. Vì sao không nên khai báo cờ chỉ để “tối ưu”?

**Bài 6 — triển khai trySplit.** Viết `trySplit` cho Spliterator duyệt dải nguyên `[start,end)`. Cần cập nhật biến nào để tránh xử lý cùng phần tử hai lần?

**Bài 7 — thứ tự kết quả.** Dự đoán kết quả `List.of(1,2,3).parallelStream().map(n->n*2).toList()`. Có được dự đoán thứ tự `System.out.println` bên trong `map` không?

**Bài 8 — forEach và forEachOrdered.** Khi nào `forEachOrdered` cần thiết? Vì sao nó có thể làm giảm tốc độ so với `forEach`?

**Bài 9 — findAny và findFirst.** Với dải `1..100`, lọc số chia hết cho 7. `findFirst` phải trả giá trị nào với nguồn có encounter order? `findAny` có thể trả gì khi song song?

**Bài 10 — tính kết hợp.** Chứng minh `reduce(0, Integer::sum)` hợp với phép cộng trên ví dụ nhỏ; đưa phản ví dụ cho `reduce(0, (a,b)->a-b)`.

**Bài 11 — shared mutable state.** Vì sao dùng `ArrayList.add` trên cùng danh sách từ `parallelStream().forEach` không an toàn? Viết lại bằng `map(...).toList()`.

**Bài 12 — collector và combiner.** Mô tả vai trò của supplier, accumulator, combiner và finisher. Vì sao không được gắn `CONCURRENT` cho collector dùng `ArrayList` mutable chung khi accumulator không an toàn?

**Bài 13 — floating point.** Dùng ba số `1e16`, `-1e16`, `1.0` để chứng minh việc nhóm phép cộng có thể đổi kết quả. Hệ quả khi kiểm thử `DoubleStream.sum()` song song là gì?

**Bài 14 — Spliterator tùy biến.** Với `RangeSpliterator`, viết kiểm thử tổng kích thước sau split và kiểm thử dải không mất/trùng phần tử. Tại sao chỉ kiểm tra tổng chưa đủ?

**Bài 15 — nguồn I/O.** Có nên mặc định gọi `Files.lines(path).parallel().filter(...).count()` để tăng tốc đọc file không? Cần quản lý tài nguyên nào và đo những gì?

**Bài 16 — lựa chọn kiến trúc.** Một hệ thống phải gửi 10.000 email qua API có rate limit, timeout và retry. Có nên dùng `parallelStream().forEach(sendEmail)` như lời giải chính? Hãy đề xuất cơ chế phù hợp hơn.

**Bài 17 — tối ưu thứ tự.** So sánh `sorted().limit(2)` với `limit(2).sorted()` trên `[8,3,9,1]`. Vì sao không được hoán đổi để tiết kiệm chi phí nếu nghiệp vụ cần hai số nhỏ nhất toàn bộ nguồn?

**Bài 18 — kế hoạch benchmark.** Hãy lập một kế hoạch đo pipeline `LongStream.range(...).map(...).sum()`: gồm baseline tuần tự, warm-up, nhiều lượt, JMH, giám sát CPU/GC và xác minh kết quả. Những chỉ số nào quan trọng ngoài thời gian một request?

### Gợi ý đối chiếu

1. Concurrency có thể xen kẽ; parallelism chạy đồng thời thực sự; Parallel Stream đề nghị chia và thực thi song song.
2. Tạo hai Stream mới từ `List`; Stream là one-shot.
3. `tryAdvance` duyệt, `trySplit` chia công việc, `estimateSize` ước lượng kích thước, `characteristics` cung cấp hợp đồng nguồn; runtime quyết định thread.
4. Ví dụ `[0,8)` và `[8,16)`; không mất, không trùng và giữ thứ tự prefix.
5. `SUBSIZED` bảo đảm các phần sau split cũng `SIZED`; `SORTED` mạnh hơn việc có encounter order; `CONCURRENT` khác `IMMUTABLE`; khai sai có thể đổi kết quả.
6. Tạo prefix `[start,mid)`, cập nhật current thành `[mid,end)`.
7. `[2,4,6]`; thứ tự callback có thể khác.
8. Khi hành động kết thúc cần encounter order; chi phí phối hợp có thể lớn.
9. `findFirst` trả `7`; `findAny` có thể chọn số chia hết cho 7 khác.
10. `0` là đơn vị cộng; trừ không có luật kết hợp/đơn vị hai phía.
11. `ArrayList` không thread-safe; dùng `map` thuần và collector/terminal đúng.
12. Supplier tạo accumulator, accumulator thêm phần tử, combiner gộp, finisher tạo kết quả; `CONCURRENT` là cam kết an toàn không thể bịa.
13. Kết quả `1.0` và `0.0`; cần sai số/chính sách số học rõ.
14. Tổng kích thước đúng chưa đủ nếu một số bị lặp và số khác bị mất; kiểm tra dãy và số lần xuất hiện.
15. Không mặc định nhanh hơn; dùng `try-with-resources`, đo I/O/CPU/bộ nhớ/cách split.
16. Dùng queue/executor với giới hạn concurrency, retry, idempotency và rate limiting.
17. `[1,3]` khác `[3,8]`; hoán đổi đổi nghĩa.
18. Đo đa lượt trên workload thật, kiểm tra tính đúng và tác động throughput/tail latency.

---

**Ghi nhớ:** **Parallel Stream** là cơ chế xử lý một pipeline bằng nhiều phần công việc có thể chạy song song. **`Spliterator`** cung cấp thao tác duyệt, phân chia nguồn và những đặc tính giúp runtime lập kế hoạch; nó không trực tiếp tạo thread, không bảo đảm chia đều và không thay thế sự an toàn của callback. Khi song song hóa, phải giữ **phép biến đổi không có trạng thái chia sẻ**, dùng **reduction/collector đúng luật kết hợp**, hiểu sự khác nhau giữa **encounter order và thứ tự thực thi**, và đánh giá chi phí thực sự của chia/gộp. Chọn parallel stream sau khi đã có kết quả tuần tự đúng và đã đo lường; không dùng nó như công cụ mặc định cho I/O chặn, giao dịch hoặc tác dụng phụ cần đúng-một-lần.
