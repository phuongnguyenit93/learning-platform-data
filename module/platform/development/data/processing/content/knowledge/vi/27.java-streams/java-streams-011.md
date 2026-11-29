# Phân biệt thứ tự nguồn, forEach và forEachOrdered

Trong **DATA_PROCESSING**, một pipeline có thể đọc log sự kiện, chuẩn hóa, lọc, biến đổi, join, gom nhóm và tổng hợp bằng Java Collections và Stream API. Khi chuyển `stream()` thành `parallelStream()` để tận dụng CPU, người học thường gặp hiện tượng: cùng một danh sách đầu vào nhưng `forEach` in các phần tử theo thứ tự khác, trong khi `forEachOrdered` lại in đúng thứ tự ban đầu. Vấn đề không chỉ là chuyện hiển thị. Nếu action của `forEach` ghi vào file, cập nhật trạng thái theo phiên bản, gửi API hoặc đánh dấu checkpoint, nhầm lẫn về thứ tự có thể làm dữ liệu sai.

Bài thuộc chương **Java Stream**, tập trung vào **thứ tự gặp phần tử của nguồn** (*encounter order*), hợp đồng của `forEach` và `forEachOrdered`, ảnh hưởng của intermediate operations và parallelism, cùng giới hạn của các bảo đảm thứ tự khi triển khai batch, micro-batch, streaming và xử lý phân tán. Các ví dụ dùng **Java 17**, không mặc định Stream API tự cung cấp broker offset, event-time watermark, transaction hay exactly-once processing.

**Nguyên tắc:** `forEachOrdered` tôn trọng **encounter order của pipeline nếu pipeline có thứ tự xác định**. Nó **không tự sắp xếp dữ liệu nguồn không có thứ tự**, **không bảo đảm mọi stage chạy tuần tự**, và **không biến side effect ngoài hệ thống thành một transaction**. Khi nghiệp vụ cần thứ tự khác (như `entityVersion` hay `eventTime`), phải định nghĩa và bảo vệ thứ tự đó ngay trong mô hình dữ liệu/processing contract.

## 1. Ba loại “thứ tự” dễ bị trộn lẫn

| Khái niệm | Ý nghĩa | Ví dụ | Có phải một loại thứ tự khác không? |
|---|---|---|---|
| **Encounter order** | Thứ tự phần tử được nguồn/pipeline xác định về mặt logic | List `[A,B,C]` | Có, là thuộc tính của stream |
| **Execution/completion order** | Thứ tự thực tế các lambda/task chạy hoặc hoàn tất | Thread 3 xử lý C trước thread 1 xử lý A | Không nhất thiết bằng encounter order |
| **Business/event order** | Thứ tự nghiệp vụ yêu cầu để kết quả đúng | Account version 10 → 11 → 12 | Do hợp đồng ứng dụng quyết định |
| **Source-log order** | Thứ tự bản ghi trong phạm vi partition/log | Topic P2 offset 15 → 16 | Không suy thứ tự toàn cục giữa partitions |
| **Event-time order** | Thứ tự theo timestamp sự kiện | 10:03 trước 10:04 | Timestamp có thể đến trễ, bị trùng, lệch đồng hồ |
| **Publication/commit order** | Thứ tự kết quả đã ghi bền vững hoặc công bố | Result rev2 sau rev1 | Không tự suy từ thứ tự gọi callback |

Ví dụ một List chứa `[E12,E10,E11]` theo thứ tự đã nhận, trong khi ba event thuộc cùng tài khoản có `entityVersion=12,10,11`. Với List này, encounter order là **E12 → E10 → E11**, nhưng thứ tự nghiệp vụ cần khôi phục là **E10 → E11 → E12**. Gọi `forEachOrdered` trực tiếp trên List vẫn xử lý **sai thứ tự nghiệp vụ**.

**Câu hỏi đầu tiên:** hệ thống có cần giữ thứ tự **nguồn**, thứ tự **theo key/phiên bản**, hay chỉ cần đầu ra tổng hợp **không phụ thuộc thứ tự**?

## 2. Encounter order là thuộc tính của source và pipeline

Java Stream có thể có hoặc không có *encounter order*. Với một ordered stream, thứ tự này do nguồn và các stage xác định. Nó không phải thuộc tính “ngẫu nhiên” của một phép `forEach`.

Ví dụ:

~~~java
List<String> ids = List.of("E1", "E2", "E3");
Stream<String> ordered = ids.stream();
~~~

`List` có thứ tự phần tử nên stream trên được xem là **ordered** theo `E1,E2,E3`.

Ngược lại:

~~~java
Set<String> ids = new HashSet<>(
        List.of("E1", "E2", "E3"));
Stream<String> source = ids.stream();
~~~

`HashSet` **không cam kết thứ tự duyệt cố định theo ngữ nghĩa API**. Việc một JVM tình cờ in `E2,E3,E1` qua nhiều lần không biến thứ tự đó thành hợp đồng. `forEachOrdered` không thể phát minh ra “thứ tự chèn ban đầu” vốn không được nguồn định nghĩa.

### Bảng nguồn và đặc tính thường gặp

| Nguồn | Encounter order dự kiến | Lưu ý |
|---|---|---|
| `List.stream()` | Theo index/list order | Có, nếu không chủ động bỏ order |
| `ArrayList.parallelStream()` | Theo list order | Việc thực thi song song không nhất thiết làm mất encounter order |
| `Arrays.stream(array)` | Theo index array | Có |
| `Stream.of(a,b,c)` | Theo thứ tự đối số | Có |
| `IntStream.range(a,b)` | Theo thứ tự giá trị tăng dần | Có |
| `LinkedHashSet.stream()` | Theo thứ tự duyệt được hợp đồng collection bảo đảm | Thường theo insertion order |
| `TreeSet.stream()` | Theo thứ tự comparator | Comparator phải hợp lệ |
| `HashSet.stream()` | Không có encounter order được bảo đảm | Không dùng để xuất bảng theo thứ tự nghiệp vụ |
| `HashMap.keySet().stream()` | Không có thứ tự được bảo đảm | `LinkedHashMap` hoặc sort nếu cần |
| `Stream.generate(supplier)` | Unordered theo hợp đồng API | Đặc biệt lưu ý khi nguồn stateful |
| Nguồn custom `Spliterator` | Theo đặc tính và contract nguồn | Phải kiểm tra `ORDERED` và cách split/traverse |

Không được suy mọi tập hợp kiểu `Set` đều unordered: `LinkedHashSet` và `TreeSet` có thứ tự được định nghĩa. Tương tự, chuyển sang parallel **không tự xóa** thứ tự logic của một List, nhưng có thể khiến **thứ tự gọi action** không còn giống thứ tự logic.

## 3. `forEach` là terminal operation, không cam kết thứ tự của parallel pipeline

~~~java
List<Integer> data = List.of(1, 2, 3, 4, 5, 6);

data.parallelStream().forEach(System.out::println);
~~~

Một lần chạy có thể thấy:

~~~text
4
6
5
2
1
3
~~~

**Đây chỉ là một cách sắp xếp có thể quan sát**, không phải output bắt buộc. Kết quả có thể khác qua lần chạy, số core, scheduler và kích thước dữ liệu; đôi khi có thể tình cờ đúng `1,2,3,4,5,6`.

Theo hợp đồng Stream API, `forEach` trên parallel pipeline **không bảo đảm** tôn trọng encounter order. Library có thể thực hiện action cho phần tử khác nhau ở các thread hoặc thời điểm khác nhau. Nếu action dùng một state chung, lập trình viên phải tự đảm bảo đồng bộ khi cần.

### Với sequential stream thì sao?

~~~java
List<Integer> data = List.of(1, 2, 3);
data.stream().forEach(System.out::println);
~~~

Với nguồn `List` ordered và pipeline tuần tự đơn giản này, cách duyệt thường quan sát là `1,2,3`. Nhưng nếu **thứ tự side effect là hợp đồng thiết kế quan trọng**, hãy thể hiện rõ bằng `forEachOrdered` hoặc, tốt hơn, thiết kế **materialize output theo thứ tự xác định rồi commit có kiểm soát**. Đừng dựa vào hành vi tình cờ khi về sau ai đó thay `stream()` thành `parallelStream()` hay gọi `unordered()`.

### Thread-safe không đồng nghĩa đúng thứ tự

~~~java
List<Integer> visited =
        Collections.synchronizedList(new ArrayList<>());

data.parallelStream().forEach(visited::add);
~~~

`synchronizedList` bảo vệ cấu trúc dữ liệu trước truy cập đồng thời nhưng **không bảo đảm các phần tử được thêm theo encounter order**. Thread 2 có thể append phần tử 4 trước thread 1 append phần tử 1; danh sách không bị hỏng nhưng thứ tự có thể khác.

## 4. `forEachOrdered` bảo đảm gì?

~~~java
List<Integer> data = List.of(1, 2, 3, 4, 5, 6);

data.parallelStream().forEachOrdered(System.out::println);
~~~

Với nguồn List có encounter order và pipeline không phá bỏ thứ tự, output các action theo thứ tự:

~~~text
1
2
3
4
5
6
~~~

Đây là **thứ tự thực hiện action cho các phần tử** theo encounter order. Java API còn quy định: *thực hiện action cho một phần tử happens-before việc thực hiện action cho phần tử tiếp theo* trong `forEachOrdered`. Từ đó:

- Các action terminal có quan hệ **happens-before** giữa những phần tử liên tiếp, giúp duy trì hiệu ứng quan sát theo thứ tự ở ranh giới đó.
- Library **có thể chọn thread bất kỳ** để thực thi action; `forEachOrdered` không có nghĩa “mọi callback phải chạy trên main thread”.
- Các thao tác upstream như `map`/`filter` vẫn có thể thực thi song song, hoàn thành không theo thứ tự encounter; chỉ **terminal action** có cam kết thứ tự tương ứng.
- Nếu nguồn/pipeline **không có encounter order**, không có một thứ tự logic ban đầu để `forEachOrdered` phải giữ. Nó không tự sort hay ổn định HashSet.
- Cam kết Java về action không thay thế **transaction, durability hoặc thứ tự commit ở một dịch vụ bên ngoài**.

### Ví dụ giới hạn thường bị hiểu sai

~~~java
data.parallelStream()
        .map(n -> {
            System.out.println("map " + n);
            return n * 10;
        })
        .forEachOrdered(n ->
                System.out.println("output " + n));
~~~

Các dòng `map 40`, `map 10` v.v. **có thể xen kẽ theo scheduling**; riêng chuỗi `output` của terminal sẽ theo encounter order của các giá trị sau `map`: `10,20,30,40,50,60`. Không dùng log trong `map` để kết luận `forEachOrdered` không giữ thứ tự.

## 5. So sánh trực tiếp ba trường hợp cơ bản

| Pipeline | Thứ tự action được bảo đảm? | Ghi chú |
|---|---|---|
| `list.stream().forEach(action)` | Thông thường quan sát theo List trong pipeline tuần tự; không chọn làm hợp đồng parallel | `forEach` không diễn đạt rõ một ràng buộc ordering khi pipeline thay đổi |
| `list.parallelStream().forEach(action)` | **Không** bảo đảm theo List | Phụ thuộc lịch thực thi |
| `list.parallelStream().forEachOrdered(action)` | **Có** theo encounter order của List | Có chi phí phối hợp/sắp thứ tự |
| `list.stream().forEachOrdered(action)` | **Có** theo encounter order của List | Rõ ý định giữ thứ tự |
| `hashSet.parallelStream().forEachOrdered(action)` | **Không có thứ tự business/list nào được bảo đảm** | `HashSet` không có encounter order định nghĩa |
| `list.parallelStream().unordered().forEachOrdered(action)` | **Không còn cam kết thứ tự List** | `unordered()` bỏ ràng buộc encounter order |
| `list.parallelStream().sorted().forEachOrdered(action)` | **Có** theo thứ tự do `sorted()` thiết lập | Cần kiểm tra comparator, tie-breaker |

Một lần chạy `unordered().forEachOrdered` vẫn **có thể** vô tình cho ra thứ tự giống List; đó là quan sát chứ không phải bảo đảm. Không viết test đòi kết quả “bắt buộc phải đảo ngược” khi dùng `forEach`: Java không hứa đảo thứ tự, chỉ **không hứa giữ** nó.

## 6. `forEachOrdered` không phải `sorted`

Ví dụ List chứa event theo thứ tự nhận:

~~~java
List<Integer> versions = List.of(12, 10, 11);

versions.parallelStream()
        .forEachOrdered(System.out::println);
~~~

Output:

~~~text
12
10
11
~~~

`forEachOrdered` làm **đúng hợp đồng encounter order** nhưng sai nếu nghiệp vụ yêu cầu cập nhật entity version 10 → 11 → 12.

Nếu dữ liệu độc lập và được phép sắp xếp lại:

~~~java
versions.parallelStream()
        .sorted()
        .forEachOrdered(System.out::println);
~~~

Output:

~~~text
10
11
12
~~~

**Chú ý:** `sorted()` thay đổi thứ tự logic bằng comparator, còn `forEachOrdered()` chọn **cách thực hiện terminal action theo thứ tự logic hiện có**. Hai operation giải quyết hai vấn đề khác nhau.

### Comparator cần giải quyết phần tử đồng hạng

Một ví dụ sắp theo timestamp nhưng có hai event cùng timestamp:

~~~text
E2: 10:03:00
E1: 10:03:00
~~~

Chỉ `sorted(comparing(Event::eventTime))` không xác định thứ tự business của E1 và E2 khi timestamp trùng. Với unordered source, `sorted` không cam kết stability của các phần tử có key bằng nhau. Ngay với ordered source, stable sort giữ encounter order của những phần tử bằng comparator, nhưng **thứ tự nguồn có thể không phải thứ tự nghiệp vụ**.

Nếu mục tiêu là deterministic display, dùng tie-breaker có hợp đồng rõ:

~~~java
Comparator<Event> displayOrder =
        Comparator.comparing(Event::eventTime)
                  .thenComparing(Event::eventId);
~~~

Nếu eventId không duy nhất trong phạm vi đang sort, còn cần một tie-breaker ổn định hơn như tenant/source position hoặc quy tắc conflict. **Không dùng một timestamp để tự suy ra causal order** của state update.

## 7. `unordered()` thay đổi cam kết, không bảo đảm hoán vị vật lý

~~~java
List<Integer> data = List.of(1, 2, 3, 4, 5);

data.parallelStream()
        .unordered()
        .forEachOrdered(System.out::println);
~~~

`unordered()` thông báo pipeline **không cần bảo toàn encounter order**. Điều đó có thể cho phép engine tối ưu một số thao tác song song. Nó **không** đồng nghĩa xáo trộn danh sách ngẫu nhiên hoặc bắt buộc đảo thứ tự.

Phân biệt:

- `unordered()` là **nới lỏng ràng buộc thứ tự** của stream.
- `sorted()` là thao tác **sắp xếp dữ liệu** theo natural order/comparator.
- `forEachOrdered()` là **terminal operation giữ encounter order nếu tồn tại**.
- `forEach()` là **terminal operation không cung cấp bảo đảm thứ tự tương ứng cho parallel stream**.

### Khi nào có thể bỏ order?

Một phép `sum` trên các đơn hàng độc lập có thể không cần thứ tự phần tử về mặt **toán học**, nếu dùng số học và phép kết hợp đúng. Nhưng cùng pipeline có thể có side effects hoặc toán học không kết hợp chính xác (ví dụ cộng `double` sai số theo thứ tự). Vì vậy phải xác định **kết quả mục tiêu** trước khi gọi `unordered()`.

Không bỏ order đối với delta state, sequence numbers hoặc rule “first event wins” khi thứ tự nguồn thực sự quyết định kết quả.

## 8. Intermediate operations có thể giữ, tạo hoặc thay đổi thứ tự

| Operation | Tác động tới encounter order | Điểm cần nhớ |
|---|---|---|
| `map` | Thường giữ thứ tự logic của từng phần tử đầu ra | Lambda có thể chạy không theo thứ tự khi parallel |
| `filter` | Giữ thứ tự tương đối của các phần tử còn lại nếu stream ordered | Không tạo thứ tự mới |
| `flatMap` | Duy trì ngữ nghĩa encounter order khi có order thích hợp | Fanout và stream con phải quản lý tài nguyên |
| `sorted` | Tạo thứ tự sắp xếp theo comparator | Stable cho ordered stream, unordered không hứa tie stability |
| `distinct` | Với ordered stream, chọn first occurrence ổn định | Với unordered, có thể chọn đại diện bất kỳ nếu bằng nhau |
| `limit/skip` | Với ordered stream, tác động theo prefix/position | Parallel ordered có thể phải phối hợp tốn kém |
| `takeWhile/dropWhile` | Với ordered stream, dựa trên tiền tố thỏa điều kiện | Không phải filter mọi phần tử |
| `unordered` | Bỏ yêu cầu encounter order | Không có ý nghĩa shuffle |
| `peek` | Không thay logic order nhưng side effects không được bảo đảm để làm nghiệp vụ | Có thể bị bỏ khi pipeline tối ưu |
| `parallel/sequential` | Thay đổi chế độ thực thi, không tự định nghĩa ordering mới | Không dùng làm phép sort |

Ví dụ:

~~~java
List<Integer> source = List.of(5, 2, 6, 4, 1, 3);

List<Integer> a = source.stream()
        .filter(n -> n % 2 == 0)
        .toList(); // [2, 6, 4]

List<Integer> b = source.stream()
        .filter(n -> n % 2 == 0)
        .sorted()
        .toList(); // [2, 4, 6]
~~~

`filter` giữ encounter order của các phần tử còn lại; `sorted` **chủ động thay thứ tự**. Một `toList` trên stream có thứ tự tạo danh sách theo thứ tự logic phù hợp, không giống với `forEach` song song ghi vào shared list.

## 9. Không nhầm thứ tự phần tử trong kết quả với thứ tự thread đã chạy

Một pipeline song song:

~~~java
List<Integer> result = List.of(1, 2, 3, 4).parallelStream()
        .map(n -> n * 10)
        .toList();
~~~

Với ordered source và intermediate `map` không bỏ order, kết quả List giữ encounter order:

~~~text
[10, 20, 30, 40]
~~~

Điều này **không** đòi `map(1)` phải thực thi xong trước `map(2)`. Runtime có thể dùng nhiều task xử lý phần tử khác nhau, rồi ghép output theo order.

Cùng nguồn nhưng:

~~~java
List<Integer> output =
        Collections.synchronizedList(new ArrayList<>());

List.of(1, 2, 3, 4).parallelStream()
        .map(n -> n * 10)
        .forEach(output::add);
~~~

`output` có thể có cùng bốn giá trị nhưng **thứ tự không được bảo đảm**. Nếu muốn List theo order, ưu tiên `toList()` hoặc `collect(...)` có contract tương ứng, thay vì chia sẻ mutable list trong `forEach`.

**Điểm quan trọng:** tính đúng của phép xử lý phụ thuộc vào **đầu ra và invariant nghiệp vụ**, không phụ thuộc việc một log `Thread.currentThread()` trông tuần tự hay song song.


## 10. Chọn terminal operation dựa trên hợp đồng đầu ra

Không phải bài toán nào cũng cần `forEachOrdered`. Hãy bắt đầu bằng câu hỏi **đầu ra cần gì**, thay vì mặc định dùng `forEach` để xây dựng một collection:

| Mục tiêu | Cách phù hợp | Vì sao? |
|---|---|---|
| Tạo List theo thứ tự nguồn | `stream.map(...).toList()` | Terminal tạo List theo encounter order nếu stream có thứ tự |
| Sắp xếp kết quả theo khóa rõ ràng | `sorted(comparator).toList()` | Thứ tự do business comparator quyết định |
| In log theo encounter order | `forEachOrdered(logger)` nếu cần | Cam kết action theo order nhưng log không phải audit nghiệp vụ |
| Ghi tác vụ độc lập không cần order | `forEach` nếu side effect được thiết kế an toàn | Không cần trả phí ordering nhưng vẫn cần idempotency/transaction |
| Tổng hợp sum/count không cần ghi mỗi phần tử | `collect`/`reduce` thích hợp | Không dùng side effect mutable bên ngoài |
| Group theo vùng | `Collectors.groupingBy` | Map kết quả **không tự có order key** |
| Xuất CSV theo vùng | Group, sắp khóa, serialize và commit | Bảo đảm deterministic file order |
| Áp state delta theo version | Partition/group by key, sort/validate sequence | `forEachOrdered` chỉ giữ thứ tự pipeline đang có |
| Replay khi lỗi sink | Tạo source stream mới từ snapshot/offset hợp lệ | Stream cũ đã tiêu thụ, không có rollback tự động |
| Quản lý event-time windows | Engine/state/window + checkpoint | Stream API không sinh watermark/transaction |

**Thứ tự kết quả** và **thứ tự hiệu ứng ngoài** không phải một khái niệm. Một phép `collect` có thể tạo List theo encounter order trong khi việc map từng phần tử được thực hiện song song, không tạo được bất kỳ cam kết thứ tự nào cho HTTP requests do lambda tự gửi.

## 11. Java 17: ví dụ độc lập đối chiếu `forEach`, `forEachOrdered` và `toList`

Ví dụ hoàn chỉnh sau minh họa điều gì **được bảo đảm** và điều gì **chỉ là quan sát không ổn định**. Tải trọng dữ liệu vừa đủ để chạy trong một JVM; không dựa vào việc parallel runtime chắc chắn sử dụng nhiều threads.

Lưu thành `EncounterOrderDemo.java`:

~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.Comparator;
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import java.util.TreeSet;
import java.util.stream.Collectors;

public final class EncounterOrderDemo {

    public static void main(String[] args) {
        List<Integer> source = List.of(5, 2, 6, 4, 1, 3);

        List<Integer> sequential = new ArrayList<>();
        source.stream().forEachOrdered(sequential::add);
        System.out.println("SEQUENTIAL_ORDERED=" + sequential);

        List<Integer> ordered = new ArrayList<>();
        source.parallelStream().forEachOrdered(ordered::add);
        System.out.println("PARALLEL_ORDERED=" + ordered);

        List<Integer> fromToList = source.parallelStream()
                .map(n -> n * 10)
                .toList();
        System.out.println("PARALLEL_TO_LIST=" + fromToList);

        List<Integer> sorted = source.parallelStream()
                .sorted(Comparator.naturalOrder())
                .toList();
        System.out.println("SORTED=" + sorted);

        // Thread-safe collector nhận các forEach actions có thể
        // hoàn tất không theo encounter order.
        List<Integer> visited =
                Collections.synchronizedList(new ArrayList<>());
        source.parallelStream().forEach(visited::add);

        boolean sameMembers =
                visited.size() == source.size()
                && new TreeSet<>(visited)
                           .equals(new TreeSet<>(source));
        System.out.println("FOREACH_SAME_MEMBERS=" + sameMembers);

        // HashSet không hứa encounter order:
        // kiểm tra thành viên, KHÔNG assert thứ tự List.
        Set<Integer> hashSet = new HashSet<>(source);
        List<Integer> setActions = new ArrayList<>();
        hashSet.stream().forEachOrdered(setActions::add);
        System.out.println("UNORDERED_SOURCE_MEMBERS_MATCH="
                + new HashSet<>(setActions).equals(hashSet));

        // Grouping trả Map; muốn serialize theo key,
        // cần sort entry keys riêng.
        String counts = source.stream()
                .collect(Collectors.groupingBy(
                        n -> n % 2 == 0 ? "EVEN" : "ODD",
                        Collectors.counting()))
                .entrySet().stream()
                .sorted(java.util.Map.Entry.comparingByKey())
                .map(e -> e.getKey() + ":" + e.getValue())
                .collect(Collectors.joining(","));
        System.out.println("GROUP_COUNTS=" + counts);
    }
}
~~~

Output mang tính hợp đồng, không in thứ tự không được bảo đảm:

~~~text
SEQUENTIAL_ORDERED=[5, 2, 6, 4, 1, 3]
PARALLEL_ORDERED=[5, 2, 6, 4, 1, 3]
PARALLEL_TO_LIST=[50, 20, 60, 40, 10, 30]
SORTED=[1, 2, 3, 4, 5, 6]
FOREACH_SAME_MEMBERS=true
UNORDERED_SOURCE_MEMBERS_MATCH=true
GROUP_COUNTS=EVEN:3,ODD:3
~~~

**Đọc kết quả đúng cách:**

1. `SEQUENTIAL_ORDERED` và `PARALLEL_ORDERED` dùng `forEachOrdered`; cả hai giữ encounter order của nguồn `List`.
2. `PARALLEL_TO_LIST` giữ thứ tự phần tử logic của stream, dù những lambda có thể chạy trên các worker khác nhau.
3. `SORTED` khác thứ tự List ban đầu vì comparator chủ động sắp xếp.
4. `FOREACH_SAME_MEMBERS=true` chỉ xác minh **đủ phần tử, không khẳng định thứ tự**. `visited` có thể xuất hiện theo nhiều thứ tự, đôi khi trùng nguồn.
5. `synchronizedList` làm thao tác ghi thread-safe trong ví dụ, **không** tự tạo thứ tự cho `forEach`.
6. `UNORDERED_SOURCE_MEMBERS_MATCH` xác minh membership từ HashSet; không đưa thứ tự không có hợp đồng vào output kỳ vọng.
7. `GROUP_COUNTS` sắp entry theo key trước khi nối chuỗi; không giả định `groupingBy` trả `TreeMap`.
8. Mọi terminal tiêu thụ **một stream mới** lấy từ `source`; không dùng lại cùng đối tượng `Stream`.

### Một phép thử không nên viết

~~~java
List<Integer> output =
        Collections.synchronizedList(new ArrayList<>());

source.parallelStream().forEach(output::add);

// SAI: không có bảo đảm output phải KHÁC source.
assert !output.equals(source);
~~~

Phần mềm song song có thể hoàn thành đúng thứ tự chỉ do lịch chạy; test trên **thiếu bảo đảm** phải kiểm tra invariant được hứa như membership/count, không đòi một kết quả vô trật tự cụ thể.

## 12. `forEachOrdered` chỉ sắp thứ tự terminal action, không phải toàn bộ xử lý upstream

Một pipeline có thể chuẩn hóa dữ liệu ở nhiều worker rồi chỉ tuần tự hóa phần in/ghi cuối:

~~~java
List<Integer> xs = List.of(1, 2, 3, 4);

xs.parallelStream()
        .map(n -> {
            // Có thể chạy song song, không theo encounter order.
            return n * n;
        })
        .forEachOrdered(System.out::println);
~~~

Output terminal theo thứ tự `[1,4,9,16]`. Nhưng nếu `map` có side effect:

~~~java
xs.parallelStream()
        .map(n -> {
            auditService.recordExternalEffect(n); // không an toàn
            return n * n;
        })
        .forEachOrdered(sink::print);
~~~

`forEachOrdered` **không** xếp thứ tự hay transaction hóa những lời gọi `auditService` ở upstream. Các side effects của `map` có thể thực hiện sớm, xen kẽ hoặc trên các threads khác nhau. Java Stream API không hứa một transaction xuyên external DB/API.

### `happens-before` không phải `durable-before`

Quan hệ happens-before là một quy tắc Java Memory Model cho **thứ tự và khả năng nhìn thấy hiệu ứng trong bộ nhớ**, không phải xác nhận:

- ghi đã fsync ra ổ đĩa;
- transaction DB đã commit;
- API remote đã nhận;
- consumer broker offset đã checkpoint;
- tất cả reader bên ngoài đã thấy version mới.

Nếu `forEachOrdered` gọi API theo encounter order nhưng network request được gửi async, **thứ tự request hoàn tất ở phía server có thể khác**. Nếu cần commit theo phiên bản, phải có protocol phía sink (conditional version/idempotency/transaction hoặc chờ receipt) thay vì chỉ tin thứ tự bắt đầu action.

## 13. `forEachOrdered` có thể làm giảm mức song song hữu ích

Giả sử pipeline gồm:

~~~text
List ordered input
     |
     +--> map/parse/normalize (CPU-bound, chia nhiều tasks)
     |
     +--> forEachOrdered(write output)
                          |
                          +--> action phải tôn trọng order
~~~

Các stage upstream có thể được chạy song song, nhưng boundary `forEachOrdered` phải giữ encounter order. Runtime có thể phải **đợi/buffer những kết quả phía sau** nếu phần tử đầu xử lý chậm.

Ví dụ:

~~~text
E1 xử lý mất 2 giây
E2 xử lý mất 10 ms
E3 xử lý mất 10 ms

forEachOrdered:
   E2/E3 có thể xử lý xong trước
   nhưng action E2/E3 không được vượt action E1.
~~~

Đây là hiện tượng **head-of-line blocking**: một phần tử phía trước chậm có thể giữ thứ tự terminal, làm tăng latency và nhu cầu buffer. Không mặc định `forEachOrdered` sẽ tăng tốc chỉ vì gọi trên `parallelStream`.

### Khi nào chi phí là cần thiết?

- Xuất báo cáo theo một thứ tự đã cam kết với consumer.
- Cập nhật trạng thái theo các phiên bản tuần tự **sau khi đã phân loại key và sort chính xác**.
- Tạo output deterministic phục vụ kiểm thử/đối soát, nếu cần action per record.
- Những tác vụ mà thứ tự thực sự thuộc hợp đồng.

### Khi nào không cần?

- Đếm tổng theo vùng, sum/count, xây tập distinct theo phép toán thích hợp.
- Tạo `List` từ ordered source bằng terminal `toList`, vốn có hợp đồng encounter order.
- Một batch có thể gom kết quả rồi **sort chỉ lúc publish**.
- Những side effects đã có idempotent ordering/revision protocol độc lập với source order.

Đo throughput/latency bằng dữ liệu đại diện; không suy performance chỉ từ chữ `parallel` hay `ordered`.

## 14. Thứ tự của `collect`, `groupingBy` và các cấu trúc kết quả

Một lỗi thực tế: pipeline xử lý dữ liệu theo thứ tự đúng, nhưng xuất Map theo thứ tự không được bảo đảm.

~~~java
Map<String, Long> counts = events.stream()
        .collect(Collectors.groupingBy(
                Event::region, Collectors.counting()));

counts.forEach((region, count) ->
        System.out.println(region + "=" + count));
~~~

`Map.forEach` **không phải** `Stream.forEachOrdered`. Nó duyệt theo thứ tự do Map implementation cung cấp, vốn có thể không xác định nếu dùng `HashMap`. `Collectors.groupingBy` thông thường không cam kết trả loại Map có thứ tự hoặc thread safety.

Nếu cần output theo mã vùng:

~~~java
Map<String, Long> counts = events.stream()
        .collect(Collectors.groupingBy(
                Event::region,
                TreeMap::new,
                Collectors.counting()));

counts.forEach((region, count) ->
        System.out.println(region + "=" + count));
~~~

`TreeMap` duyệt theo thứ tự comparator của key. Có thể dùng `entrySet().stream().sorted(...)` để đặt thứ tự riêng mà không phụ thuộc container gốc.

### `groupingByConcurrent` và thứ tự

`Collectors.groupingByConcurrent` là collector concurrent và unordered theo đặc tính được cung cấp; các value lists hoặc order trong nhóm không nên bị coi là giữ encounter order khi thu thập song song. Nếu nghiệp vụ cần thứ tự event bên trong mỗi group, phải **sắp xếp hoặc bảo toàn phiên bản theo group** bằng một bước có hợp đồng riêng.

### `toList` khác `forEach` xây List thủ công

Với ordered source:

~~~java
List<String> orderedIds = events.parallelStream()
        .map(Event::eventId)
        .toList();
~~~

List này theo encounter order. Không thay thế bằng:

~~~java
List<String> out =
        Collections.synchronizedList(new ArrayList<>());

events.parallelStream().map(Event::eventId)
        .forEach(out::add);
~~~

Dữ liệu có thể đầy đủ mà thứ tự `out` không như mong muốn. Với output muốn sửa được, tạo `new ArrayList<>(orderedIds)` hoặc collector appropriate; không dùng shared mutable list để “tối ưu” một cách nguy hiểm.

## 15. Thứ tự theo entity key quan trọng hơn thứ tự global list

Trong pipeline xử lý state:

~~~text
T1/A version=2, delta=+50
T1/B version=1, delta=+10
T1/A version=1, delta=+100
T1/A version=3, delta=-20
~~~

Encounter order List là `A2,B1,A1,A3`. Gọi `forEachOrdered` giữ nguyên encounter order nhưng **A2 đi trước A1**, gây lỗi nếu state A cần phiên bản liên tục 1→2→3.

Một workflow đúng hơn:

1. Xác định key đầy đủ `(tenantId,accountId)`; không trộn nhiều tenant có cùng accountId.
2. Phân loại/partition record theo key, giữ nguồn snapshot và event identity.
3. Với mỗi key, dùng `entityVersion`/source commit order đáng tin làm chuẩn.
4. Kiểm tra duplicate/conflict/gaps, không tự bỏ `version=2` khi thiếu `version=1`.
5. Apply delta theo thứ tự **trong từng key** rồi commit state có revision.
6. Có thể xử lý **các key độc lập song song** mà không cần giữ một global order giả tạo.

### Không cần global ordering của các key không phụ thuộc nhau

A và B có thể xử lý đồng thời nếu business rule không có invariant nối chéo hai tài khoản. Dùng một global `forEachOrdered` có thể tạo head-of-line blocking không cần thiết. Ngược lại, nếu business rule có chuyển tiền từ A sang B cần transaction hai account, chỉ serial hóa một List riêng lẻ không đủ — phải có protocol consistency xuyên key.

## 16. Java 17: xử lý delta theo key và version thay vì dựa vào `forEachOrdered` toàn cục

Chương trình dưới đây lấy dữ liệu đầu vào **cố tình không đúng version order**, nhóm theo key và sort/validate version **trong mỗi group**, sau đó tính số dư. Nó dùng Java Stream/Collections để minh họa: encounter order của List **khác** business order.

Lưu thành `KeyedVersionOrderDemo.java`:

~~~java
import java.math.BigDecimal;
import java.util.Comparator;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.stream.Collectors;

public final class KeyedVersionOrderDemo {

    record Delta(
            String tenantId, String accountId,
            long version, BigDecimal amount) {
        String accountKey() {
            return tenantId + "/" + accountId;
        }
    }

    static BigDecimal applyInVersionOrder(List<Delta> events) {
        List<Delta> ordered = events.stream()
                .sorted(Comparator.comparingLong(Delta::version))
                .toList();

        long expectedVersion = 1;
        BigDecimal balance = BigDecimal.ZERO;

        for (Delta event : ordered) {
            if (event.version() != expectedVersion) {
                throw new IllegalStateException(
                        "Duplicate, gap or invalid version: "
                        + event.accountKey() + "/v" + event.version());
            }
            balance = balance.add(event.amount());
            expectedVersion++;
        }
        return balance;
    }

    public static void main(String[] args) {
        List<Delta> input = List.of(
                new Delta("T1", "A", 2, new BigDecimal("50.00")),
                new Delta("T1", "B", 1, new BigDecimal("10.00")),
                new Delta("T1", "A", 1, new BigDecimal("100.00")),
                new Delta("T1", "A", 3, new BigDecimal("-20.00")));

        Map<String, List<Delta>> byAccount = input.parallelStream()
                .collect(Collectors.groupingBy(Delta::accountKey));

        Map<String, BigDecimal> balances = new TreeMap<>();
        byAccount.forEach((key, events) ->
                balances.put(key, applyInVersionOrder(events)));

        System.out.println("ACCOUNT_BALANCES=" + balances);

        List<String> inputOrder = input.stream()
                .map(d -> d.accountKey() + "/v" + d.version())
                .toList();
        System.out.println("INPUT_ORDER=" + inputOrder);
    }
}
~~~

Kết quả:

~~~text
ACCOUNT_BALANCES={T1/A=130.00, T1/B=10.00}
INPUT_ORDER=[T1/A/v2, T1/B/v1, T1/A/v1, T1/A/v3]
~~~

**Phân tích:**

- Input List có encounter order rõ nhưng **không phải** thứ tự state A cần.
- `groupingBy` tạo nhóm theo `tenantId/accountId`; không coi Map hoặc từng value List là “đã sắp version”.
- `sorted(comparingLong(version))` chủ động áp thứ tự **theo từng account**.
- Kiểm tra `expectedVersion` phát hiện trùng version/gap; không âm thầm dùng `last wins`.
- `TreeMap` dùng để in key theo thứ tự deterministic, không phải để quyết định causal order của delta.
- Demo dùng một JVM, tính toán sau khi gom đủ input hữu hạn. Streaming thực cần state owner, nguồn version/gap, late events, retention và checkpoint.
- `accountKey()` nối bằng ký tự `/` chỉ là cách minh họa key đơn giản; nếu tenant/account có thể chứa dấu `/`, production cần encoding composite key không nhập nhằng.
- Không lấy kết quả `forEachOrdered` làm bằng chứng đã áp dụng state/sink đúng ở hệ phân tán; còn cần transaction, idempotent event ID và conditional state revision.

## 17. Ordered/unordered affects `distinct`, `limit`, `skip` và `findFirst`

Một vài thao tác tưởng độc lập với thứ tự nhưng thực ra có nghĩa khác:

### `distinct` và bản ghi trùng

~~~java
List<String> xs = List.of("A", "B", "A", "C");

System.out.println(xs.stream()
        .distinct().toList());  // [A, B, C]
~~~

Với ordered stream, `distinct` giữ **đại diện gặp đầu** theo `equals`. Với unordered stream, một đại diện khác có thể được chọn trong những object được xem là bằng nhau nhưng payload khác các field không tham gia equality; đừng dùng điều đó làm cách chọn “sự kiện mới nhất”.

### `limit/skip` trong parallel

~~~java
List<Integer> first3 = xsIndex.stream()
        .limit(3).toList();
~~~

Nếu `xsIndex` là List ordered, `limit(3)` lấy **ba phần tử đầu theo encounter order**. Với unordered stream, không có ý nghĩa “ba bản ghi đầu của nguồn” giống List. Trên parallel ordered streams, `limit`/`skip` có thể chịu chi phí phối hợp.

### `findFirst` và `findAny`

- `findFirst` trả phần tử đầu theo encounter order **nếu có**; trên unordered source không có “đầu” được định nghĩa để dựa vào.
- `findAny` cho phép chọn một phần tử phù hợp bất kỳ, hữu ích khi không cần first và muốn giảm ràng buộc song song.
- `findFirst` không tự lấy record có `eventTime` nhỏ nhất nếu source chưa sort theo event time.
- Cả hai là terminal operations: stream đã tiêu thụ, không chạy terminal thứ hai trên cùng object.

### `takeWhile` khi nguồn đã sắp mốc thời gian

~~~java
List<Integer> times = List.of(1, 2, 5, 3, 4);

System.out.println(times.stream()
        .takeWhile(t -> t < 4).toList()); // [1, 2]

System.out.println(times.stream()
        .filter(t -> t < 4).toList());    // [1, 2, 3]
~~~

`takeWhile` lấy một **tiền tố** theo encounter order; không phải filter toàn bộ. Trong event stream có dữ liệu đến muộn, không được cắt theo `takeWhile` nếu nguồn chưa có order phù hợp.

## 18. Thứ tự và phép tổng hợp: không phải lúc nào cũng cần action tuần tự

Nhiều aggregate được định nghĩa theo **multiset** dữ liệu, không phụ thuộc encounter order nếu phép gộp đúng:

~~~java
BigDecimal total = facts.parallelStream()
        .map(Fact::amount)
        .reduce(BigDecimal.ZERO, BigDecimal::add);
~~~

Với các giá trị `BigDecimal` cùng đơn vị và scale policy phù hợp, phép cộng có tính kết hợp như mong đợi (với dữ liệu/precision thích hợp), giúp xử lý partial reductions.

Ngược lại:

~~~java
double result = doubles.parallelStream()
        .reduce(0.0, Double::sum);
~~~

Floating-point addition **không kết hợp chính xác** do làm tròn: thay thứ tự cộng có thể làm kết quả khác ở bit cuối. `forEachOrdered` không sửa được tính không kết hợp của reduction: nó chỉ là **một terminal khác**, không áp đặt thứ tự tính bên trong `reduce`.

### `Collector` song song cần combiner có nghĩa đúng

Nếu dùng `Collector.of` cho count/sum/grouping, supplier tạo accumulator riêng, combiner gộp partials. Không dùng một mutable global accumulator trong `forEach` và giả kết quả được bảo đảm chỉ vì collection ban đầu có thứ tự.

Ví dụ tính average:

~~~text
Partition A: sum=100, count=1
Partition B: sum=300, count=3

Global average = (100+300)/(1+3) = 100
Không phải average(100/1,300/3)=100 trong mọi ví dụ:
  nếu B sum=150, count=3:
    global=(100+150)/4=62.5
    unweighted average(100,50)=75 -> SAI
~~~

Cần giữ `sum + count`, không trung bình của các average khi partition có kích thước khác nhau. Thứ tự output không thay thế quy tắc toán học của phép merge.


## 19. `Spliterator.ORDERED` và những điều một source custom phải bảo đảm

Nhiều stream lấy dữ liệu từ `Spliterator`. Đặc tính `ORDERED` cho biết spliterator có **encounter order được định nghĩa**, không có nghĩa dữ liệu đã sort theo giá trị hay record được processing tuần tự.

Ví dụ kiểm tra đặc tính trực tiếp của nguồn Collection:

~~~java
import java.util.List;
import java.util.Spliterator;

Spliterator<String> source =
        List.of("E1", "E2", "E3").spliterator();

boolean ordered = source.hasCharacteristics(
        Spliterator.ORDERED);

System.out.println(ordered); // true
~~~

Chú ý:

- `ORDERED` khác `SORTED`: một List có thứ tự vị trí nhưng không nhất thiết sắp theo comparator.
- `SIZED`/`SUBSIZED` liên quan khả năng xác định/split kích thước, không tạo thứ tự business.
- `DISTINCT` về tính duy nhất theo equality, không tự tạo dedup scope nghiệp vụ theo `tenantId/eventId`.
- `IMMUTABLE`/`CONCURRENT` phản ánh đặc tính phù hợp với nguồn/spliterator, không thay thế checkpoint hay database transaction.
- Custom spliterator báo `ORDERED` nhưng implement `trySplit/tryAdvance` không bảo toàn encounter order có thể làm kết quả sai. **Đặc tính khai báo phải đúng với hành vi nguồn**.

### Lưu ý khi lấy spliterator từ một Stream

~~~java
Stream<String> stream = List.of("A", "B").stream();
Spliterator<String> spliterator = stream.spliterator();
~~~

`Stream.spliterator()` là một **terminal operation** trong ngữ nghĩa one-shot của Stream; sau đó không được sử dụng cùng `stream` với `count()` hoặc `toList()` nữa. Nếu chỉ cần xem đặc tính của một List, dùng trực tiếp `list.spliterator()` như ví dụ đầu.

### “Được đánh dấu ordered” chưa đủ cho nghiệp vụ

Một file log có thể có thứ tự dòng xác định nhưng các event bên trong **không** được sắp theo `eventTime`. Một DB query không có `ORDER BY` không cung cấp thứ tự row được đảm bảo chỉ vì driver trả rows theo một chuỗi dễ quan sát. Muốn business order, dùng nguồn hoặc truy vấn có hợp đồng cụ thể, rồi verify key/sequence sau khi đọc.

## 20. Thứ tự nguồn file, đọc lười và vòng đời tài nguyên

Một stream từ `Files.lines` cho phép xử lý các dòng file theo thứ tự logic dòng đọc được. Với file-backed stream, yêu cầu **đóng tài nguyên** là riêng biệt với chuyện `forEachOrdered`.

~~~java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.stream.Stream;

Path input = Path.of("data", "orders.jsonl");

try (Stream<String> lines =
             Files.lines(input, StandardCharsets.UTF_8)) {

    lines.parallel()
            .map(String::trim)
            .filter(line -> !line.isEmpty())
            .forEachOrdered(System.out::println);
}
~~~

Snippet giả định `data/orders.jsonl` tồn tại và đọc được. Nó in những dòng còn lại theo encounter order của file, nhưng:

- Không bảo đảm mọi `map` chạy cùng thread hoặc theo thời gian tuyến tính.
- `Files.lines` có thể có overhead riêng khi chia/split file để chạy parallel.
- In ra stdout có thể là bottleneck khiến parallel không hiệu quả.
- `try-with-resources` đóng stream và file handle, kể cả khi terminal ném exception.
- Phần tử/file dòng lỗi có thể làm terminal thất bại; không dùng lại stream sau đó.
- Nếu file thay đổi trong lúc đọc hoặc giữa hai lần chạy, không thể suy kết quả tái hiện giống nhau; cần immutable file version/snapshot khi nghiệp vụ yêu cầu.

### Không lấy “thứ tự đọc dòng” làm causal order của event

~~~text
File line 1: entity A version=3
File line 2: entity A version=1
File line 3: entity A version=2
~~~

`forEachOrdered` theo đúng thứ tự dòng sẽ thực hiện 3 → 1 → 2. Nếu state đòi 1 → 2 → 3, cần xác định snapshot/range rồi **sort/validate version**, hoặc dựng pipeline keyed-state phù hợp. Nếu dữ liệu quá lớn không thể sort toàn bộ trong RAM, dùng external sort hoặc engine xử lý state/sorted partitions có kiểm chứng.

## 21. Batch processing: sắp xếp ở ranh giới công bố thay vì phụ thuộc action order

Một pipeline batch có thể tận dụng parallelism để chuẩn hóa nhiều fact độc lập, tổng hợp và **chỉ định nghĩa thứ tự xuất cuối cùng**:

~~~text
Immutable input snapshot
    -> validate/dedup
    -> parallel normalize/filter
    -> group by region + aggregate
    -> sort output groups by region
    -> versioned staging
    -> reconcile count/sum/schema
    -> atomic publish
~~~

Ví dụ về thứ tự xuất ổn định:

~~~java
Map<String, BigDecimal> byRegion = facts.parallelStream()
        .filter(Fact::valid)
        .collect(Collectors.groupingBy(
                Fact::region,
                Collectors.reducing(
                        BigDecimal.ZERO,
                        Fact::amount,
                        BigDecimal::add)));

List<String> csvRows = byRegion.entrySet().stream()
        .sorted(Map.Entry.comparingByKey())
        .map(e -> e.getKey() + ","
                + e.getValue().toPlainString())
        .toList();
~~~

Ở đây **không cần `forEachOrdered` cho từng record đầu vào**. Kết quả group theo multiset, còn thứ tự CSV theo `region` được xác định tại bước cuối. Nếu cần byte-identical output, còn phải ghim decimal/currency formatting, charset, newline, field escaping, schema, source/rule/reference versions và cả metadata.

### Không coi `forEachOrdered` là atomic publish

~~~java
csvRows.parallelStream()
        .forEachOrdered(sink::appendLine);
~~~

Thứ tự gọi `appendLine` có thể theo List, nhưng **không có transaction tổng thể**: một lỗi tại dòng cuối có thể để lại file chưa hoàn chỉnh. Hệ batch nên ghi vào staging file/prefix, kiểm tra checksum/count và chỉ **công bố manifest/snapshot** khi mọi phần bắt buộc hoàn tất.

### Lỗi một chunk trong hệ phân tán

Nếu chunk C3 hoàn thành trước C1, coordinator có thể merge các partials theo một toán tử kết hợp mà không cần chờ thứ tự hoàn tất. Nhưng khi công bố version cuối, phải kiểm tra **đủ chunk IDs, không merge hai retry attempts cùng chunk** và output sort theo contract. `forEachOrdered` trong mỗi JVM worker không tạo một order toàn cục xuyên cluster.

## 22. Streaming: thứ tự log theo partition không phải thứ tự toàn cục

Giả sử topic `orders` có hai partitions:

~~~text
P0: offset 10 -> E_A1
    offset 11 -> E_A2

P1: offset 20 -> E_B1
    offset 21 -> E_B2
~~~

Có thứ tự **trong mỗi partition log** theo offset. Không có bảo đảm rằng P0/offset 11 diễn ra trước P1/offset 20 chỉ vì 11 nhỏ hơn 20 hoặc một worker đọc P0 trước.

### Khi đưa hai partitions vào một List

~~~text
Collector/micro-batch thấy:
[E_B1(P1/20), E_A1(P0/10), E_A2(P0/11), E_B2(P1/21)]
~~~

Nếu tạo `list.stream().forEachOrdered(...)`, ta sẽ giữ **encounter order của List đã thu thập**: B1 → A1 → A2 → B2. Nó **không tạo được thứ tự toàn cục được broker bảo đảm**, cũng không tự chứng minh thứ tự event time.

### Thiết kế theo key nếu cần causal order

- Partition/key routing theo `tenantId/entityId` hoặc hợp đồng state ownership tương đương.
- Per-key sequence/version rõ, kiểm tra gaps và duplicates.
- Không để cùng key xử lý đồng thời các delta không có commutative semantics.
- Nếu rescale thay đổi mapping, phải tính migration, fencing/epoch, offset và keyed-state checkpoint.
- Nếu join hai nguồn, co-partition đòi cùng key/serializer/partitioning semantics hoặc cần repartition/broadcast/lookup phù hợp.
- Thứ tự key logic có thể không trùng hoàn toàn với event-time ordering, nhất là khi có sự kiện muộn/backfill.

**Java `parallelStream` chỉ chạy trong JVM**, không tự cấp consumer-group ownership, shuffle hay một total order trên distributed topic.

## 23. Event time, watermark và “first” không thể suy từ `forEachOrdered`

Một event có thể:

~~~text
E1: eventTime=10:03, arrivalOrder=1
E2: eventTime=10:01, arrivalOrder=2
E3: eventTime=10:02, arrivalOrder=3
~~~

`forEachOrdered` trên List theo arrival order phát E1 → E2 → E3. Nếu yêu cầu lập báo cáo theo event time, cần quy tắc **sắp theo eventTime có tie-breaker** và **chính sách completeness/late events**.

Với stream không kết thúc, thường không thể đợi toàn bộ tương lai để sort mọi sự kiện. Engine xử lý event-time cần window, watermark/allowed lateness, state và correction/retraction policy. `sorted()` toàn bộ stream vô hạn có thể không kết thúc; `forEachOrdered()` không tự giải quyết tình trạng thiếu event tương lai.

### Ví dụ ranh giới cửa sổ

~~~text
Tumbling window [10:00,10:05):
  E1 at 10:04:59 -> window cũ
  E2 at 10:05:00 -> window kế tiếp
~~~

Một event đến muộn lúc 11:00 nhưng có `eventTime=10:03` vẫn thuộc window cũ theo hợp đồng, không thuộc window 11:00 chỉ vì lúc đó nó mới được `forEachOrdered` xử lý.

### `findFirst` không phải “sự kiện đến sớm nhất”

`findFirst` trên List lấy phần tử đầu của **encounter order**; không phải event có timestamp nhỏ nhất. Muốn “earliest by event time” trong snapshot hữu hạn, dùng comparator với tie-breaker phù hợp, kết hợp validation nguồn; với streaming vô hạn cần policy xử lý lateness thay vì một terminal tùy ý.

## 24. Side effects, thứ tự commit và idempotency

Một điểm dễ sai khi thấy `forEachOrdered` in đúng thứ tự:

~~~java
events.parallelStream()
        .forEachOrdered(event ->
                paymentApi.charge(event.paymentId(), event.amount()));
~~~

Lời gọi `charge` được kích hoạt theo encounter order của pipeline, nhưng:

- Không có transaction chung qua nhiều API calls.
- Một call có thể timeout **sau khi server đã commit**; retry có nguy cơ trừ tiền hai lần.
- API có thể xử lý bất đồng bộ và trả receipt/commit theo thứ tự khác.
- Logic upstream có thể đã tạo ra bản ghi trùng hoặc sai version.
- Không có broker ACK hay durable checkpoint đi kèm Stream terminal.

**Không dùng stream terminal làm cơ chế thực hiện thanh toán/side effects quan trọng mà thiếu idempotency và giao thức nghiệp vụ.** Với xử lý dữ liệu, nên tạo một `Result` có stable key/version, rồi dùng outbox/transaction/conditional write và kiểm chứng receipts.

### Một ví dụ nguy hiểm khác: update counter

~~~java
AtomicInteger counter = new AtomicInteger();

events.parallelStream()
        .forEachOrdered(e -> counter.incrementAndGet());
~~~

Đếm theo action có thể cho số lượng sau terminal trong một ví dụ nhỏ, nhưng business correctness không được đo bằng số callback nếu pipeline có short-circuit, duplicate events hoặc stream nguồn không đúng. Dùng `count` hoặc một collector để tính count trên tập logic đúng, và **đối soát ở sink theo event identity**.

### Checkpoint frontier

Nếu source P0 offset 10,11,12 được xử lý async:

~~~text
10 -> committed
11 -> pending
12 -> committed
~~~

Checkpoint theo kiểu `nextOffset` **không được vượt 11** cho đến khi record 11 có kết quả durable đúng chính sách. Kể cả khi một `forEachOrdered` đã **gọi** sink theo thứ tự 10→11→12, một sink async vẫn có thể chưa commit 11. Cần theo dõi **committed frontier** theo partition, không nhầm action invocation order với commit.

## 25. Hiệu năng: khi nào giữ order thực sự đáng giá?

Một số nguồn khác nhau:

- In `List` nhỏ 10 phần tử: `forEachOrdered` có thể tiện và overhead không đáng kể.
- CPU parse độc lập trên hàng triệu rows: cho upstream chạy song song, nhưng dùng `toList`/collector/output sort nếu business yêu cầu deterministic artifact.
- File/DB sink theo từng record: thường bottleneck nằm ở I/O, transaction và backpressure; `forEachOrdered` có thể vô tình serial hóa writes.
- Global reduce không cần order: `reduce/collect` có thể hợp lý hơn action theo từng record.
- Update state theo key: giữ order **trong key**, cho phép xử lý các key khác nhau đồng thời.
- Ordered parallel `limit/distinct/skip` có thể cần phối hợp phức tạp hơn unordered pipeline, nhưng bỏ order chỉ khi semantics cho phép.

### Đo đúng end-to-end

| Metric | Giúp trả lời |
|---|---|
| `input_records_per_second` | Source cung cấp bao nhiêu phần tử |
| `terminal_actions_per_second` | Terminal thực sự gọi bao nhiêu action |
| `sink_committed_records_per_second` | Có bao nhiêu record bền vững đã được ghi |
| `p95/p99_processing_latency` | Có phần tử đầu nào gây head-of-line blocking |
| `ordered_stage_queue_bytes` | Order boundary cần buffer bao nhiêu dữ liệu |
| `worker_cpu_utilization` | Upstream có dùng CPU hiệu quả |
| `sink_write_latency_seconds` | Ghi output có nghẽn không |
| `backpressure_seconds_total` | Nguồn có bị giảm tốc bởi downstream |
| `reordered_or_version_conflicts_total` | Source/business order có bị vi phạm |
| `missing_offset_frontier_gaps` | Có record đã gọi xử lý nhưng chưa commit |

Không tối ưu chỉ theo số threads hoặc thời gian in `println`. Thử một cấu hình ordered/unordered trên **cùng snapshot và cùng hợp đồng đúng dữ liệu**, so throughput **đã commit**, RAM, latency và tính đầy đủ của kết quả.

## 26. Ma trận kiểm thử thứ tự nguồn và terminal operations

| Ca thử | Thiết lập | Kỳ vọng |
|---|---|---|
| List tuần tự | `List[3,1,2].stream().forEachOrdered` | Action theo `3,1,2` |
| List parallel ordered | `parallelStream().forEachOrdered` | Vẫn `3,1,2` |
| List parallel forEach | `parallelStream().forEach` | Đủ phần tử, **không assert order** |
| Parallel forEach tình cờ đúng | Output bằng List một lần | Test vẫn hợp lệ; không suy bảo đảm |
| HashSet ordered terminal | `HashSet.stream().forEachOrdered` | Không tự có insertion/business order |
| LinkedHashSet | `LinkedHashSet.stream().forEachOrdered` | Theo thứ tự duyệt do collection bảo đảm |
| TreeSet | `TreeSet.stream().forEachOrdered` | Theo comparator của TreeSet |
| Bỏ order | `list.stream().unordered().forEachOrdered` | Không yêu cầu giữ order List |
| Sắp số | `sorted().forEachOrdered` | Theo comparator, không theo List cũ |
| Sort bằng timestamp trùng | Hai event có timestamp bằng nhau | Cần tie-breaker, không suy causal order |
| Filter ordered | `[5,2,6,4]` giữ even | `[2,6,4]` |
| Map parallel rồi toList | `List[1,2,3]` map×10 | `[10,20,30]` |
| Shared synchronized list | `parallelStream().forEach(list::add)` | Không corrupt, nhưng order không bảo đảm |
| GroupingBy map | Nhóm keys VN/SG | Không giả Map key order, sort trước CSV |
| GroupingByConcurrent | Parallel nhóm list | Không dựa vào order elements trong groups |
| `distinct` ordered | `[A,B,A,C]` | Đại diện theo first encounter order |
| `distinct` unordered | Các object equals nhưng khác metadata | Không phụ thuộc bản đại diện cụ thể |
| `limit` ordered | `[1..10].limit(3)` | `[1,2,3]` |
| `limit` unordered | Source không order | Không kỳ vọng prefix cụ thể |
| `findFirst` ordered | `[3,1,2]` | `3` |
| `findAny` parallel | `[3,1,2]` | Một phần tử hợp lệ, không luôn `3` |
| `takeWhile` | `[1,2,5,3,4]` và `n<4` | `[1,2]` |
| `sorted` trên infinite source | `sorted().limit(10)` | Không có bảo đảm sẽ kết thúc |
| Upstream side effects | `parallel.map(log).forEachOrdered(print)` | Print theo encounter order, map log không bảo đảm |
| `forEachOrdered` thread | Mỗi callback ghi thread ID | Không assert là main thread |
| Hành vi happens-before | Action terminal liên tiếp | Không suy external DB transaction |
| Version sequence từ List lệch | Input `v2,v1,v3` | forEachOrdered vẫn v2,v1,v3 |
| Sort per account | A v2,v1,v3 và B v1 | A phải theo v1,v2,v3; B độc lập |
| Duplicate entity version | Hai A/v2 với payload khác | Conflict thay vì last wins |
| Missing entity version | A/v1 và A/v3 | Chặn/apply theo gap policy |
| Cross-partition offsets | P0/11 vs P1/20 | Không so như global order |
| Event-time late | Arrive 11:00, eventTime 10:03 | Cửa sổ 10:00 theo policy |
| CDC temporal join | Ref valid-time sửa hồi tố | Không dựa vào forEachOrdered để quyết định ref |
| File lines | `Files.lines` + try-with-resources | Đọc theo order nguồn nếu có, đóng tài nguyên |
| File source bị thay | Hai lần đọc same path, bytes khác | Tính reproducibility không được hứa |
| Sink crash giữa batch | Một số append đã commit | Không gọi stream action là atomic |
| Async sink completion | 11 pending, 12 done | Checkpoint không vượt frontier 11 |
| Stream reused | Cùng stream gọi hai terminals | Vi phạm one-shot |
| Java EncounterOrderDemo | Rerun nhiều lần | Fixed lines đúng; không assert order of forEach |
| Java KeyedVersionOrderDemo | T1/A v2,v1,v3 | A=130.00, B=10.00 và input order giữ nguyên |
| Source snapshot rỗng | Empty List | Không tạo output giả, terminal hợp lệ |
| Data processing independent sums | Parallel reductions | Đối soát semantic aggregate với reference |
| Financial double reduction | Float summation | Có thể lệch rounding, dùng precision policy |
| Publisher cùng lúc rollback | Output version race | CAS/versioned publish, không phụ thuộc forEachOrdered |

### Property-based test

Với một **immutable ordered List** chứa các phần tử có ID duy nhất và một hàm map thuần:

~~~text
parallelStream.map(f).toList()
    = sequentialStream.map(f).toList()
    (theo encounter order và semantic equality)

parallelStream.forEachOrdered(action):
    observed IDs = source IDs in encounter order
    nếu action ghi nhận tuần tự, không ném lỗi

parallelStream.forEach(action):
    multiset(observed IDs) = multiset(source IDs)
    nếu action ghi nhận thread-safe, không ném lỗi
    KHÔNG assert observed IDs có thứ tự cụ thể
~~~

Khi có filter, distinct, flatMap, limit, short-circuit hoặc side effects có thể throw, phải điều chỉnh thuộc tính cho đúng pipeline. Không lấy “mỗi action chạy chính xác một lần dưới mọi failure” làm bảo đảm durable sink.

## 27. Những nhầm lẫn và lỗi phổ biến

1. **“Nguồn List ordered thì mọi forEach parallel cũng ordered.”** Sai: `forEach` không bảo đảm.
2. **“forEachOrdered sẽ tự sort HashSet.”** Sai: HashSet không có encounter order theo hợp đồng.
3. **“forEachOrdered tương đương sorted.”** Sai: một cái giữ order, một cái tạo order.
4. **“Parallel stream mặc định xóa encounter order.”** Sai: List parallel stream vẫn có order logic.
5. **“forEachOrdered bắt mọi map/filter chạy tuần tự.”** Sai: upstream có thể chạy song song.
6. **“forEachOrdered callback luôn ở main thread.”** Không được bảo đảm.
7. **“Action theo thứ tự nghĩa là remote DB commit theo thứ tự.”** Không có transaction remote.
8. **“Dùng synchronizedList thì kết quả forEach đúng order.”** Nó bảo đảm an toàn cấu trúc, không sắp thứ tự.
9. **“unordered() luôn shuffle.”** Nó bỏ ràng buộc, không bắt buộc hoán vị.
10. **“sorted chỉ cần timestamp.”** Tie-breaker/causal version có thể cần thiết.
11. **“Thứ tự arrival = thứ tự event time.”** Late events và clock skew phá giả định này.
12. **“Source offset nhỏ hơn trên P0 thì trước P1.”** Offset chỉ có ý nghĩa trong partition.
13. **“Một global forEachOrdered bảo vệ per-key state.”** Nếu input sai version order thì vẫn sai.
14. **“Mọi key phải serial toàn cục.”** Có thể chia theo key độc lập nếu invariants cho phép.
15. **“groupingBy tạo Map có thứ tự chèn.”** Không có cam kết Map order mặc định.
16. **“groupingByConcurrent giữ thứ tự list trong group.”** Không nên dựa vào.
17. **“toList song song cũng vô thứ tự.”** Với ordered stream, terminal giữ encounter order.
18. **“findFirst là record có eventTime nhỏ nhất.”** Nó lấy phần tử đầu theo encounter order nếu có.
19. **“findAny luôn trả phần tử đầu vì test thường vậy.”** Không được bảo đảm.
20. **“distinct trên unordered source chọn bản ghi xuất hiện đầu.”** Không có first ổn định được bảo đảm.
21. **“limit sau unordered là first N nguồn.”** Không có nghĩa prefix List khi đã bỏ order.
22. **“takeWhile giống filter.”** Nó theo tiền tố khi có encounter order.
23. **“Lười nghĩa là không cần RAM.”** `sorted/distinct/groupingBy` có thể giữ nhiều state.
24. **“forEachOrdered luôn nhanh vì vẫn parallel.”** Order boundary có thể thành bottleneck.
25. **“Output order đúng thì checkpoint cũng đúng.”** Checkpoint cần durable commit frontier.
26. **“println trong map cho biết thứ tự terminal.”** Upstream prints có thể xen kẽ.
27. **“forEachOrdered là cách ghi CSV atomically.”** Không có rollback/file transaction.
28. **“Stream API chính là broker streaming.”** Không có offset/watermark/rebalance built-in.
29. **“Source file cùng path chắc chắn cùng dữ liệu.”** Cần immutable version/digest nếu replay.
30. **“Đếm số callbacks là số logical events.”** Duplicate/retry/filter có thể làm sai đối soát.
31. **“Sort global rồi mọi state multi-key đều đúng.”** Cần per-key version, transaction invariants.
32. **“Bỏ order luôn an toàn cho sum tiền.”** Cần kiểm tra numeric precision, associativity và side effects.

## 28. Checklist chọn và kiểm tra thứ tự xử lý

- [ ] Đã xác định **encounter order**, execution/completion order và business/event order khác nhau.
- [ ] Biết nguồn là `List/array` ordered hay `HashSet/HashMap` không có order được bảo đảm.
- [ ] Nếu dùng source custom, đặc tính `Spliterator.ORDERED` phản ánh hành vi thực.
- [ ] Không nhầm `ORDERED` với `SORTED` hoặc với thời gian nghiệp vụ.
- [ ] Khi chạy parallel, không trông chờ `forEach` giữ encounter order.
- [ ] Dùng `forEachOrdered` khi **thứ tự terminal action** theo encounter order là yêu cầu thực.
- [ ] Không suy `forEachOrdered` biến dữ liệu không ordered thành sorted.
- [ ] Với comparator, có tie-breaker và xử lý duplicate/conflict đúng contract.
- [ ] Nếu upstream lambda có side effects, không coi chúng được serialize bởi `forEachOrdered`.
- [ ] Không suy happens-before Java là durable/transactional commit tại sink ngoài.
- [ ] Khi cần List theo nguồn, ưu tiên `toList`/collector thích hợp thay vì shared mutable list.
- [ ] Khi cần Map output theo key, dùng comparator, `TreeMap` hoặc sort entries rõ.
- [ ] Với `groupingByConcurrent`, không phụ thuộc encounter order trong value groups.
- [ ] Đã xem thứ tự stage `filter/map/sorted/distinct/limit/takeWhile` theo business semantics.
- [ ] Chỉ gọi `unordered()` khi output và state logic cho phép bỏ order.
- [ ] Với `findFirst/findAny`, hiểu điều kiện nguồn ordered và hành vi short-circuit.
- [ ] Không dùng `peek/forEach` tạo audit hoặc ACK không có giao thức commit.
- [ ] Thử performance của order boundary với head-of-line blocking và buffer memory.
- [ ] Với delta state, dùng `(tenantId,entityId)` và `entityVersion`/sequence đáng tin.
- [ ] Kiểm tra per-key duplicate, gap, late event và conflict trước khi áp state.
- [ ] Không tạo global order giả giữa các broker partitions độc lập.
- [ ] Với event-time window, có watermark, allowed lateness và correction policy.
- [ ] File-backed Stream được đóng bằng try-with-resources và nguồn replay đủ điều kiện.
- [ ] Batch output theo version có manifest, sort/canonical serialization và atomic publish.
- [ ] Streaming checkpoint tiến theo **sink committed frontier** chứ không theo action invocation.
- [ ] Có idempotent result keys, retries/recovery và transaction phù hợp với side effects.
- [ ] Test ordered guarantees bằng kết quả cố định, test unordered bằng invariant membership thay vì thứ tự cụ thể.
- [ ] Test Java examples cả sequential lẫn parallel, crash/duplicate và dữ liệu rỗng.
- [ ] Không dựa vào việc một lần chạy in đúng thứ tự làm bằng chứng thread scheduling ổn định.

**Ghi nhớ:** Trong Java Stream, **encounter order** do **nguồn và pipeline** quyết định. `forEach` trên parallel stream **không bảo đảm** thứ tự action theo nguồn; `forEachOrdered` **bảo đảm thứ tự terminal action theo encounter order nếu thứ tự đó tồn tại**, nhưng không tự sort dữ liệu, không tuần tự hóa mọi stage phía trước và không thay thế transaction của sink. Trong **DATA_PROCESSING**, cần đặt **thứ tự nghiệp vụ theo key/version/event time**, chọn phép tổng hợp thích hợp, materialize hoặc sort đầu ra theo contract rồi công bố có kiểm chứng; chỉ như vậy thứ tự có ích cho **tính đúng**, không chỉ cho những dòng log đẹp mắt.
