# Phân biệt thứ tự nguồn với thứ tự kết quả

Khi xây dựng pipeline xử lý dữ liệu, bản ghi **đến trước** chưa chắc là bản ghi **cần xuất hiện trước** trong kết quả. File có thứ tự dòng, danh sách Java có thứ tự phần tử, một partition của message broker có thứ tự offset, còn báo cáo nghiệp vụ có thể yêu cầu sắp xếp theo thời điểm xảy ra sự kiện, tổng doanh thu hoặc mức ưu tiên. Nếu không phân biệt những khái niệm ấy, pipeline dễ chọn sai bản ghi đầu tiên, tính sai top-k, đưa sự kiện vào cửa sổ sai hoặc xuất báo cáo không ổn định giữa hai lần chạy.

Bài học nằm trong chương **Sắp xếp và lựa chọn** của module **DATA_PROCESSING**. Các nguyên tắc về thứ tự được dùng xuyên suốt pipeline chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp; đồng thời liên quan đến Java Collections và Stream API, batch, streaming, xử lý phân tán, trạng thái, cửa sổ thời gian, điều tiết tải, lỗi và kiểm chứng kết quả.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích sự khác biệt giữa **thứ tự nguồn**, **thứ tự gặp khi duyệt (encounter order)** và **thứ tự kết quả**.
2. Xác định khi nào nguồn có thứ tự đáng tin cậy, khi nào không có bảo đảm về thứ tự.
3. Viết tiêu chí sắp xếp bằng `Comparator`, `List.sort()`, `Stream.sorted()` và `ORDER BY` có quy tắc xử lý giá trị bằng nhau.
4. Phân biệt sắp xếp toàn bộ với lựa chọn phần tử đầu tiên, cuối cùng hoặc top-k.
5. Nhận diện tác động của `groupBy`, `join`, xử lý song song, nhiều partition và cửa sổ thời gian lên thứ tự.
6. Đặt bất biến và phép kiểm chứng để bảo đảm kết quả chính xác, có thể tái lập.

## 2. Một ví dụ: thứ tự đọc khác thứ tự cần xuất

Giả sử file bán hàng chứa ba sự kiện theo đúng thứ tự các dòng:

| Vị trí trong file | `eventId` | `eventTime` (UTC) | `amountCents` |
|---:|---|---|---:|
| 1 | E-03 | 10:02:00 | 500 |
| 2 | E-02 | 10:00:00 | 700 |
| 3 | E-01 | 10:00:00 | 300 |

File được ghi theo thời điểm hệ thống nhận bản ghi, hoặc từ một nguồn đã ghép nhiều kênh. Báo cáo yêu cầu sắp xếp **tăng dần theo `eventTime`**, rồi **tăng dần theo `eventId`** khi thời điểm bằng nhau.

```text
Thứ tự dòng nguồn: E-03, E-02, E-01
          |
          |  Sắp xếp theo (eventTime ASC, eventId ASC)
          v
Thứ tự kết quả:   E-01, E-02, E-03
```

Điều cần nhớ: câu hỏi “bản ghi nào **đến trước**?” khác câu hỏi “bản ghi nào **xảy ra sớm hơn**?” và cũng khác câu hỏi “bản ghi nào **đứng đầu bảng xếp hạng**?”. Mỗi câu hỏi đòi hỏi một khóa và phạm vi so sánh cụ thể.

### Ba khái niệm cần tách biệt

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| **Thứ tự nguồn** | Trình tự dữ liệu có thể quan sát hoặc được nguồn cam kết khi đọc | Thứ tự dòng trong một file, offset trong **một** Kafka partition |
| **Encounter order** | Thứ tự phần tử của nguồn mà một phép duyệt Java Stream có thể bảo toàn, nếu nguồn là *ordered* | Thứ tự `List.stream()`; `HashSet.stream()` không có thứ tự gặp được bảo đảm |
| **Thứ tự kết quả** | Trình tự mà đầu ra **phải tuân thủ theo hợp đồng nghiệp vụ** | Doanh thu giảm dần; thời gian tăng dần, hòa điểm thì theo ID |

Thứ tự nguồn không tự động trở thành thứ tự kết quả. Ngay cả khi hai thứ tự tình cờ giống nhau trên dữ liệu mẫu, hợp đồng đầu ra vẫn cần nói rõ có yêu cầu sắp xếp hay không.

## 3. Nguồn dữ liệu có thể bảo đảm thứ tự đến đâu?

| Nguồn hoặc thao tác | Bảo đảm thứ tự cần hiểu đúng | Điều không nên suy ra |
|---|---|---|
| File văn bản đọc tuần tự | Trình tự các dòng trong **file cụ thể** | Mọi file trong một thư mục đều có thứ tự ghép cố định |
| `ArrayList` hoặc `List` có thứ tự | Duyệt theo thứ tự phần tử hiện tại | Thứ tự đó là thứ tự thời gian nghiệp vụ |
| `HashMap` / `HashSet` | Không cam kết thứ tự duyệt xác định | Kết quả lặp qua nhiều lần JVM hoặc lần ghi dữ liệu sẽ giống hệt |
| `LinkedHashMap` | Thứ tự chèn mặc định (hoặc truy cập nếu cấu hình) | Thứ tự khóa theo độ lớn hoặc tiêu chí nghiệp vụ |
| `TreeMap` | Thứ tự khóa theo comparator | Các phần tử bên trong giá trị của map cũng đã được sắp xếp |
| SQL `SELECT` không `ORDER BY` cuối truy vấn | Không bảo đảm thứ tự kết quả | Thứ tự vật lý trên đĩa, thứ tự index hay lần chạy trước luôn được giữ |
| Message broker có partition, ví dụ Kafka | Thứ tự offset trong **từng partition** | Có thứ tự toàn cục giữa tất cả partition |
| Join/shuffle phân tán | Thứ tự đầu ra phụ thuộc kế hoạch, partition và lịch chạy nếu không sắp xếp tường minh | Giữ được thứ tự đọc ban đầu sau khi trao đổi dữ liệu |

**Lưu ý về nhiều file:** nếu thứ tự đọc giữa các file là một yêu cầu, cần định nghĩa cách sắp file, chẳng hạn theo tên, thời gian ghi hoặc metadata tin cậy, rồi xử lý theo quy tắc đó. Không nên mặc định thứ tự các tệp do API liệt kê là thứ tự mong muốn.

**Lưu ý về cơ sở dữ liệu:** `ORDER BY` được áp dụng ở truy vấn trả kết quả cuối cùng. Một thứ tự tình cờ xuất hiện do index, execution plan hoặc một phép sắp xếp trong subquery không thay thế được hợp đồng `ORDER BY` của kết quả ngoài cùng.

## 4. Định nghĩa “thứ tự kết quả” thành một hợp đồng

Trước khi viết code, hãy xác định:

1. **Đối tượng cần sắp xếp:** toàn bộ sự kiện, danh sách khách hàng, các nhóm sau tổng hợp hay các bản ghi **bên trong từng nhóm**?
2. **Khóa sắp xếp:** `eventTime`, `amountCents`, `priority`, `customerId` hay một bộ khóa?
3. **Chiều:** tăng dần (`ASC`) hay giảm dần (`DESC`) cho **từng trường**?
4. **Xử lý hòa điểm:** nếu hai bản ghi có cùng khóa chính, tiêu chí phụ là gì?
5. **Giá trị thiếu:** `null` được từ chối, đứng đầu hay đứng cuối?
6. **Phạm vi:** toàn bộ batch, một partition, một khách hàng hay một cửa sổ thời gian?
7. **Thời điểm chốt:** cần đầu ra tạm thời hay chỉ công bố khi dữ liệu cho cửa sổ đủ điều kiện kết thúc?

Ví dụ hợp đồng có thể viết:

> Danh sách giao dịch của từng khách hàng được sắp xếp theo `eventTime` tăng dần, sau đó `eventId` tăng dần. `eventTime` và `eventId` không được rỗng. `eventId` là định danh duy nhất trong phạm vi danh sách; khi một ID bị trùng phải xử lý trùng theo quy tắc nghiệp vụ trước khi công bố.

Hợp đồng này rõ hơn “sắp xếp theo thời gian”: nó cho biết cả phạm vi, thứ tự phụ và cách xử lý dữ liệu bất thường.

### Thứ tự toàn phần và khóa hòa điểm

Khi hai bản ghi có cùng `eventTime`, comparator chỉ theo thời gian xem chúng bằng nhau về thứ tự. Nếu cần đầu ra có thể tái lập, thêm khóa phụ ổn định như `eventId` **duy nhất**. Nếu `eventId` không duy nhất, phải có thêm tiêu chí được xác nhận, ví dụ `sourceSystem` và `sourceSequence` hoặc một khóa sự kiện duy nhất do nguồn cung cấp.

**Không nên dùng số dòng nguồn hoặc thời điểm nhận** làm khóa hòa điểm một cách mặc định trong job phân tán: chúng có thể thay đổi khi dữ liệu được chia lại, chạy lại hoặc ghép nguồn khác. Chỉ dùng chúng khi chính thứ tự nguồn là ngữ nghĩa cần giữ và cách cấp số thứ tự bảo đảm ổn định.

### “Sắp xếp ổn định” khác “kết quả ổn định giữa các lần chạy”

Thuật toán **stable sort** giữ thứ tự tương đối của các phần tử có khóa so sánh bằng nhau **trên đầu vào có thứ tự**. Nhưng nếu đầu vào thay đổi thứ tự, kết quả của các phần tử hòa điểm vẫn có thể đổi. Vì vậy, khi cần kết quả tái lập, cần **khóa phụ đủ phân biệt** thay vì chỉ trông đợi vào stable sort.

## 5. Java Collections: sắp xếp theo đúng khóa

Ví dụ Java 17+:

```java
import java.time.Instant;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;

public class SourceAndResultOrder {
    record Event(String eventId, Instant eventTime, long amountCents) {}

    public static void main(String[] args) {
        List<Event> source = List.of(
                new Event("E-03", Instant.parse("2026-11-29T10:02:00Z"), 500),
                new Event("E-02", Instant.parse("2026-11-29T10:00:00Z"), 700),
                new Event("E-01", Instant.parse("2026-11-29T10:00:00Z"), 300)
        );

        Comparator<Event> byEventTimeThenId =
                Comparator.comparing(Event::eventTime)
                        .thenComparing(Event::eventId);

        // Một danh sách mới; giữ nguyên danh sách source.
        List<Event> result = source.stream()
                .sorted(byEventTimeThenId)
                .toList();

        // Sắp xếp ngay trên List có thể thay đổi được.
        List<Event> mutable = new ArrayList<>(source);
        mutable.sort(byEventTimeThenId);

        System.out.println(
                source.stream().map(Event::eventId).toList());
        System.out.println(
                result.stream().map(Event::eventId).toList());
    }
}
```

Kết quả:

```text
[E-03, E-02, E-01]
[E-01, E-02, E-03]
```

Trong ví dụ, `source` là danh sách không cho phép sửa; `stream().sorted(...).toList()` tạo danh sách kết quả mới. `List.sort()` thay đổi chính danh sách nhận thao tác, nên ví dụ tạo `ArrayList` riêng. Chọn cách nào tùy hợp đồng hàm: muốn bảo toàn thứ tự đầu vào để đối soát thì đừng sắp xếp in-place trên đối tượng được chia sẻ.

### Comparator nhiều cấp

Giả sử cần xếp sự kiện theo **số tiền giảm dần**, hòa điểm theo **ID tăng dần**:

```java
Comparator<SourceAndResultOrder.Event> byAmountDescThenId =
        Comparator.comparingLong(
                SourceAndResultOrder.Event::amountCents
        ).reversed()
        .thenComparing(SourceAndResultOrder.Event::eventId);
```

`reversed()` đặt ngay sau khóa tiền để **chỉ đảo chiều tiêu chí chính**. Nếu gọi `reversed()` ở cuối một comparator nhiều cấp, toàn bộ quan hệ so sánh có thể bị đảo, kể cả thứ tự ID.

Với số nguyên, dùng `Integer.compare(a, b)` hoặc `Long.compare(a, b)`, không lấy hiệu `a - b` làm giá trị so sánh: phép trừ có thể tràn số và làm comparator sai. Comparator phải tuân thủ tính bắc cầu và quy tắc nhất quán cần thiết để sắp xếp đúng.

### Null, locale và kiểu dữ liệu

- Nếu timestamp là bắt buộc, nên **xác thực và từ chối giá trị thiếu** trước khi sắp xếp. Nếu được phép thiếu, dùng `Comparator.nullsFirst(...)` hoặc `Comparator.nullsLast(...)` theo hợp đồng.
- Đừng sắp xếp chuỗi số: `"10"` so với `"2"` theo từ điển không tương đương so sánh số. Parse về kiểu số trước.
- Với ngày giờ, dùng `Instant` hoặc kiểu thời gian phù hợp, xác định cách diễn giải múi giờ; đừng dựa vào chuỗi ngày không chuẩn.
- Với chuỗi ngôn ngữ tự nhiên, thứ tự theo Unicode/`String.compareTo` có thể khác thứ tự ngôn ngữ mà người dùng mong muốn; cân nhắc `Collator` với locale cố định nếu hợp đồng yêu cầu. Khi dùng comparator theo locale, cần thêm khóa phụ nếu hai chuỗi được coi là tương đương.

## 6. Java Stream API: encounter order và các phép biến đổi

Java Stream không phải lúc nào cũng có encounter order. `ArrayList.stream()` có thứ tự duyệt theo danh sách; `HashSet.stream()` không bảo đảm. Với stream có thứ tự:

| Phép toán | Tác động cần biết |
|---|---|
| `map(f)` | Chuyển từng phần tử; bảo toàn encounter order của nguồn có thứ tự |
| `filter(p)` | Loại phần tử không đạt; giữ thứ tự tương đối của phần tử còn lại ở nguồn có thứ tự |
| `sorted(c)` | Tạo thứ tự được xác định bởi comparator; là thao tác có trạng thái |
| `limit(k)` | Chọn **k phần tử đầu theo encounter order hiện có**, không mặc định là top-k |
| `skip(k)` | Bỏ k phần tử đầu theo encounter order hiện có |
| `findFirst()` | Tìm phần tử đầu tiên theo encounter order nếu stream có thứ tự |
| `findAny()` | Có thể trả về bất kỳ phần tử phù hợp; thuận tiện hơn ở một số tình huống song song |
| `forEach(action)` | Không bảo đảm thứ tự thực thi khi stream xử lý song song |
| `forEachOrdered(action)` | Bảo đảm thứ tự gặp của stream có thứ tự, có thể giảm lợi ích song song |
| `unordered()` | Gỡ ràng buộc encounter order cho phần xử lý sau; không sắp xếp dữ liệu |

Xét hai đoạn Java:

```java
// Sai nếu yêu cầu là 2 sự kiện sớm nhất theo eventTime:
var firstTwoInSource = source.stream().limit(2).toList();

// Đúng theo hợp đồng thời gian + eventId:
var earliestTwo = source.stream()
        .sorted(byEventTimeThenId)
        .limit(2)
        .toList();
```

Đoạn thứ nhất lấy `E-03` và `E-02` vì chúng đứng đầu **nguồn**. Đoạn thứ hai lấy `E-01` và `E-02` vì chúng đứng đầu **thứ tự kết quả được định nghĩa**.

Một ví dụ về output của stream song song:

```java
source.parallelStream()
        .map(SourceAndResultOrder.Event::eventId)
        .forEach(System.out::println); // Có thể in không theo thứ tự nguồn.

source.parallelStream()
        .map(SourceAndResultOrder.Event::eventId)
        .forEachOrdered(System.out::println); // Giữ encounter order nguồn.
```

`forEachOrdered` giữ thứ tự encounter order nếu có; nó **không tự sắp xếp theo thời gian**. Nếu nguồn vốn không có thứ tự được cam kết, `forEachOrdered` cũng không biến dữ liệu thành một danh sách có ý nghĩa nghiệp vụ.

> Java Stream API là cách xử lý tập phần tử trong chương trình Java. Nó **khác** với một hệ thống xử lý luồng liên tục như consumer đọc message broker và duy trì state, watermark, checkpoint qua nhiều giờ.

## 7. Phân biệt sắp xếp, chọn phần tử và top-k

Không phải mọi yêu cầu “lấy lớn nhất/nhỏ nhất” đều cần sắp xếp tất cả bản ghi.

| Yêu cầu | Cách làm điển hình | Độ phức tạp tham khảo |
|---|---|---|
| Sắp xếp toàn bộ N bản ghi | `sort` hoặc `sorted` | `O(N log N)` thời gian, bộ nhớ tùy thuật toán |
| Tìm phần tử nhỏ/lớn nhất | Duyệt một lần với `min`/`max` | `O(N)` thời gian, bộ nhớ phụ `O(1)` |
| Chọn top-k trong batch | Min-heap hoặc bounded priority queue | `O(N log k)` thời gian, `O(k)` bộ nhớ |
| Lấy k phần tử đầu theo thứ tự nguồn | `limit(k)` trên nguồn có thứ tự | Không cần sắp xếp |
| Chọn phần tử có thứ hạng theo quy tắc nhiều cột | Comparator nhiều cấp hoặc truy vấn `ORDER BY ... LIMIT` | Phụ thuộc thuật toán và hệ lưu trữ |

`min`/`max` dùng comparator nên chỉ xác định chắc một kết quả trong trường hợp có khóa hòa điểm đủ phân biệt. Nếu nhiều phần tử bằng nhau theo comparator và nghiệp vụ cần **một** phần tử cụ thể, thêm khóa phụ. Nếu cần **tất cả** phần tử có cùng giá trị lớn nhất, phải thiết kế theo yêu cầu “with ties”, không mặc định `limit(k)` là đủ.

### Ví dụ top-k có giới hạn bộ nhớ

Ví dụ chọn **k sự kiện mới nhất** theo `eventTime` giảm dần, nếu bằng nhau thì `eventId` tăng dần; `eventId` giả định là duy nhất. Sử dụng heap để không sắp xếp toàn bộ đầu vào:

```java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.PriorityQueue;

public class TopKEvents {
    record Event(String eventId, java.time.Instant eventTime) {}

    static List<Event> latestK(Iterable<Event> events, int k) {
        if (k < 0) {
            throw new IllegalArgumentException("k phải >= 0");
        }
        if (k == 0) {
            return List.of();
        }

        // Bản ghi tốt hơn đứng trước trong danh sách KẾT QUẢ.
        Comparator<Event> bestFirst =
                Comparator.comparing(Event::eventTime)
                        .reversed()
                        .thenComparing(Event::eventId);

        // Đầu heap là bản ghi TỆ NHẤT trong top-k hiện tại.
        PriorityQueue<Event> heap =
                new PriorityQueue<>(bestFirst.reversed());

        for (Event event : events) {
            if (heap.size() < k) {
                heap.add(event);
            } else if (bestFirst.compare(event, heap.peek()) < 0) {
                heap.remove();
                heap.add(event);
            }
        }

        List<Event> result = new ArrayList<>(heap);
        result.sort(bestFirst); // Heap không bảo đảm thứ tự khi duyệt.
        return result;
    }
}
```

Lưu ý: `PriorityQueue` **không** trả iterator theo thứ tự ưu tiên; vì vậy phải sắp xếp tối đa k phần tử còn lại trước khi xuất đầu ra. Độ phức tạp trên khoảng `N` phần tử là `O(N log k + k log k)`, bộ nhớ phụ `O(k)` với `k > 0`. Khi `k >= N`, kết quả có tối đa N bản ghi.

Nếu nguồn là stream sự kiện **không bao giờ kết thúc**, không thể dùng `sorted().limit(k)` để thu top-k toàn bộ luồng một cách hữu hạn: `sorted` cần thấy đủ dữ liệu để biết thứ tự. Lúc đó phải xác định phạm vi hữu hạn như một batch hoặc cửa sổ, hoặc duy trì bảng xếp hạng top-k cập nhật theo thời gian với chính sách chốt.

## 8. GroupBy, join và thứ tự kết quả

Các bước biến đổi thường gặp của DATA_PROCESSING thay đổi ngữ nghĩa và đôi khi cả thứ tự.

### Sau `groupBy`

`groupBy` tạo nhóm theo khóa, nhưng không tự tạo thứ hạng nhóm. Chẳng hạn tổng doanh thu theo danh mục:

```java
Map<String, Long> totalByCategory = orders.stream()
        .collect(java.util.stream.Collectors.groupingBy(
                Order::categoryCode,
                java.util.stream.Collectors.summingLong(Order::amountCents)
        ));
```

Ở đây kiểu map và thao tác gom nhóm **không cam kết thứ tự in ra của các khóa**. Nếu muốn xếp danh mục theo doanh thu giảm dần, phải sắp xếp kết quả **sau khi tổng hợp**:

```java
var ranked = totalByCategory.entrySet().stream()
        .sorted(
                Map.Entry.<String, Long>comparingByValue()
                        .reversed()
                        .thenComparing(Map.Entry::getKey)
        )
        .toList();
```

Chọn khóa phụ `categoryCode` giúp ổn định thứ tự khi hai nhóm có tổng doanh thu bằng nhau. Việc `TreeMap` sắp **khóa danh mục** khác với việc sắp **theo tổng doanh thu**. Bên trong mỗi nhóm, nếu cần trình tự giao dịch theo thời gian, phải sắp riêng danh sách giao dịch của nhóm hoặc duy trì một cấu trúc phù hợp.

### Sau `join`

Join trả lời câu hỏi **bản ghi nào khớp khóa nào**, không mặc định bảo đảm thứ tự đầu ra. Với SQL, hash join, merge join, nested-loop join có thể sản sinh trình tự khác nhau khi kế hoạch chạy thay đổi; không nên dựa vào thứ tự vô tình quan sát được. Nếu join một-nhiều, cùng một bản ghi nguồn có thể xuất hiện nhiều lần trong kết quả; khi sắp xếp phải nêu rõ khóa duy nhất của **dòng kết quả**, chẳng hạn cặp `(leftEventId, rightEventId)`.

### Lọc và chuẩn hóa trước hay sau sắp xếp?

Nếu cần chọn **10 giao dịch hợp lệ sớm nhất**, thông thường phải lọc hợp lệ trước rồi sắp xếp và chọn 10. Làm `limit(10)` trước khi kiểm tra hợp lệ có thể chỉ còn ít hơn 10 giao dịch hợp lệ dù dữ liệu vẫn đủ.

Nếu các trường khóa sắp xếp là chuỗi thô, cần parse và chuẩn hóa theo kiểu dữ liệu chính xác trước khi so sánh. Việc thay đổi khóa do chuẩn hóa, join hoặc tổng hợp có thể thay đổi thứ tự kết quả; sắp xếp cuối ở đúng cấp kết quả là cách thể hiện rõ hợp đồng nhất.

## 9. SQL: thứ tự chỉ được bảo đảm khi có yêu cầu rõ ràng

Để lấy 10 sự kiện sớm nhất sau khi lọc:

```sql
SELECT event_id, event_time, amount_cents
FROM events
WHERE is_valid = TRUE
ORDER BY event_time ASC, event_id ASC
LIMIT 10;
```

Hãy kiểm tra `event_id` là duy nhất và `event_time` không rỗng theo hợp đồng; nếu không, bổ sung tiêu chí hoặc chính sách null. `LIMIT 10` không có `ORDER BY` chỉ lấy một tập 10 dòng mà hệ quản trị chọn theo kế hoạch thực thi; nó không có nghĩa “10 dòng đầu tiên theo thời gian”.

Ví dụ lấy giao dịch mới nhất theo **từng khách hàng**:

```sql
WITH ranked AS (
    SELECT
        customer_id,
        event_id,
        event_time,
        amount_cents,
        ROW_NUMBER() OVER (
            PARTITION BY customer_id
            ORDER BY event_time DESC, event_id ASC
        ) AS row_num
    FROM events
    WHERE is_valid = TRUE
)
SELECT customer_id, event_id, event_time, amount_cents
FROM ranked
WHERE row_num = 1
ORDER BY customer_id ASC;
```

`ROW_NUMBER()` xác định thứ hạng **bên trong từng partition logic** (`customer_id`). `ORDER BY customer_id` cuối truy vấn xác định thứ tự **các dòng được xuất ra**. Đó là hai mục đích khác nhau.

Nếu nghiệp vụ yêu cầu lấy **tất cả giao dịch đồng hạng về thời gian**, `ROW_NUMBER() = 1` chưa đúng: nó chỉ chọn một dòng theo khóa phụ. Có thể dùng `RANK()`/`DENSE_RANK()` theo tiêu chí phù hợp hoặc phép so sánh với max timestamp để giữ các bản ghi hòa điểm.

Trong các hệ SQL khác nhau, cú pháp `LIMIT` có thể được thay bởi `FETCH FIRST` hoặc `TOP`. Quan trọng hơn cú pháp là **hợp đồng về thứ tự và hòa điểm**.

## 10. Batch: thời điểm sắp xếp và chi phí tài nguyên

Trong xử lý batch, tập dữ liệu có ranh giới hữu hạn. Ta có thể:

1. Đọc và giải mã nguồn, xác định rõ thứ tự nguồn có được bảo đảm không.
2. Chuẩn hóa kiểu dữ liệu, kiểm tra timestamp, khóa và dữ liệu lỗi.
3. Lọc hoặc loại trùng theo hợp đồng trước khi xếp hạng nếu yêu cầu áp dụng cho bản ghi hợp lệ.
4. Gom nhóm/join/tổng hợp nếu tiêu chí sắp xếp áp dụng cho kết quả sau những bước đó.
5. Sắp xếp theo comparator đủ khóa và xuất kết quả theo thứ tự được định nghĩa.
6. Đối chiếu số lượng, nội dung đa tập và thứ tự cuối.

Sắp xếp toàn bộ `N` bản ghi thường tốn `O(N log N)` so sánh và có thể tốn bộ nhớ lớn. Khi dữ liệu vượt RAM, cần external sort hoặc phương pháp phân tán: chia thành các run có thứ tự rồi merge. Nếu chỉ cần top-k, heap giới hạn k phần tử có thể giảm bộ nhớ đáng kể.

**Không thay thế bài toán sắp xếp toàn cục bằng sắp xếp từng file/partition riêng lẻ.** Ghép hai danh sách đã sắp xếp theo cách nối đơn giản vẫn có thể sai; cần merge theo comparator hoặc cơ chế tổng sắp xếp phù hợp.

## 11. Streaming: thứ tự đến, event time và kết quả theo cửa sổ

Với dữ liệu đến liên tục, phải phân biệt:

- **Arrival/ingestion order:** trình tự hệ thống nhận được message.
- **Processing order:** trình tự worker thực tế xử lý message; có thể đổi do thread, retry và backpressure.
- **Event time:** thời điểm sự kiện thực sự xảy ra theo dữ liệu nghiệp vụ.
- **Result order:** thứ tự đã cam kết cho kết quả trong cửa sổ, top-k hoặc bảng báo cáo.

Ví dụ ba message đến theo thứ tự:

```text
Đến thứ 1: event E-03, eventTime 10:02
Đến thứ 2: event E-01, eventTime 10:00
Đến thứ 3: event E-02, eventTime 10:00
```

Nếu mục tiêu là nhật ký theo **thời điểm nhận**, giữ thứ tự đến trong phạm vi được cam kết. Nếu mục tiêu là danh sách theo **thời điểm phát sinh**, phải sắp xếp theo `eventTime` và khóa phụ. Nếu mục tiêu là tổng theo cửa sổ 10:00–10:05, cả ba bản ghi có thể cùng thuộc một cửa sổ dù đến không đúng thứ tự thời gian.

### Watermark và sự kiện đến muộn

Trong stream processing, watermark là một cơ chế biểu thị tiến độ event time của hệ thống. Nó giúp quyết định khi nào một cửa sổ có thể được hoàn tất theo chính sách cho phép trễ. Watermark **không** có nghĩa chắc chắn sẽ không còn sự kiện muộn: quy tắc xử lý late event (bỏ, cập nhật, bù trừ hay đưa vào luồng riêng) phải được định nghĩa.

Với top-k theo cửa sổ, kết quả có thể thay đổi khi event mới hoặc late event đến. Một hệ thống có thể phát **cập nhật tạm thời** rồi phát **kết quả chốt** sau khi đủ điều kiện đóng cửa sổ. Consumer phải phân biệt hai loại kết quả và xử lý cập nhật hoặc thu hồi nếu cần.

```mermaid
flowchart LR
    A[Event đến theo thứ tự nhận] --> B[Parse eventTime và khóa]
    B --> C[Phân cửa sổ theo event time]
    C --> D[Duy trì top-k / aggregate trong cửa sổ]
    D --> E{Đã đủ điều kiện chốt?}
    E -->|Chưa| F[Cập nhật tạm thời nếu cần]
    E -->|Rồi| G[Sắp kết quả theo comparator]
    G --> H[Phát kết quả chốt và checkpoint]
```

Hình minh họa thể hiện quan hệ logic giữa các bước. Checkpoint/commit trong triển khai thực tế phụ thuộc framework và sink; chỉ gọi `sorted()` hoặc đánh dấu cửa sổ hoàn tất không tự bảo đảm exactly-once.

### Giới hạn state và backpressure

Muốn sắp toàn bộ bản ghi của một cửa sổ có thể phải giữ nhiều dữ liệu trong state. Một cửa sổ có khóa nóng hoặc thời gian mở dài dễ làm bộ nhớ tăng mạnh. Nếu chỉ cần top-10 thì cấu trúc giới hạn 10 phần tử theo từng nhóm/cửa sổ thường tiết kiệm hơn việc giữ toàn bộ record. Tuy nhiên, nếu cần hỗ trợ **xóa/retraction/cập nhật** đã phát, một heap 10 phần tử có thể không đủ vì dữ liệu ngoài top-10 có thể cần quay lại khi phần tử đứng đầu bị thu hồi; cần chọn state và thuật toán tương ứng.

Khi downstream chậm, queue tích dữ liệu chưa sắp có thể tăng: cần giới hạn số bản ghi đang xử lý, bộ nhớ và số cửa sổ mở; áp dụng backpressure phù hợp với nguồn.

## 12. Xử lý phân tán: thứ tự cục bộ và thứ tự toàn cục

Giả sử hai worker nhận dữ liệu:

```text
Partition A: (E-01, 10:00), (E-04, 10:03)
Partition B: (E-02, 10:01), (E-03, 10:02)
```

Cả hai partition đã sắp theo event time, nhưng nếu nối A rồi B, thứ tự toàn cục là 10:00, 10:03, 10:01, 10:02, **không còn tăng dần**. Cần bước merge có so sánh hoặc một thiết kế phân vùng theo khoảng khóa bảo đảm ranh giới toàn cục.

Trong hệ phân tán:

- **Local sort:** chỉ bảo đảm thứ tự trong một partition/task.
- **Global sort:** phải định nghĩa cách phân phối dữ liệu và trộn kết quả cuối để thỏa comparator trên toàn bộ tập.
- **Hash partition theo khóa:** giữ bản ghi cùng khóa ở cùng nơi, hữu ích cho `groupBy`/join, nhưng không tự tạo thứ tự tăng dần theo khóa hoặc timestamp giữa partition.
- **Range partition:** có thể hỗ trợ sắp xếp toàn cục khi ranh giới khoảng, khóa và merge được thiết kế đúng; cần chú ý khóa nóng, phân phối lệch và chi phí shuffle.
- **Retry/task scheduling:** có thể làm thay đổi thứ tự hoàn thành task, nên không thể dùng thứ tự hoàn thành làm thứ tự kết quả nếu nghiệp vụ không định nghĩa như vậy.

Nếu kết quả cuối là một **tập nhóm theo khóa**, có thể mỗi worker phát các nhóm rồi sắp xếp danh sách tổng hợp nhỏ ở cuối. Không nhất thiết sắp toàn bộ bản ghi thô nếu yêu cầu chỉ xếp các nhóm theo tổng tiền.

## 13. Kiểm chứng thứ tự và tính đúng đắn

### Kiểm chứng sắp xếp

Đối với **sort thuần**, các bất biến quan trọng:

1. Số bản ghi đầu ra bằng số bản ghi đầu vào.
2. Tập bản ghi kèm số lần xuất hiện (**đa tập/multiset**) không thay đổi; chỉ thứ tự thay đổi.
3. Với mỗi cặp kề nhau trong kết quả, `comparator.compare(previous, current) <= 0`.
4. Khi cần tái lập, các khóa hòa điểm được xử lý bằng quy tắc phụ nhất quán và nguồn dữ liệu tương ứng không đổi.

Ví dụ kiểm tra thứ tự trong Java:

```java
static <T> boolean isSorted(
        List<T> items,
        Comparator<? super T> comparator
) {
    for (int i = 1; i < items.size(); i++) {
        if (comparator.compare(items.get(i - 1), items.get(i)) > 0) {
            return false;
        }
    }
    return true;
}
```

Hàm trên **chỉ kiểm tra thứ tự**, không chứng minh không mất hoặc nhân đôi bản ghi. Cần kiểm tra đa tập hoặc đối chiếu ID và số lượng riêng.

### Kiểm chứng top-k

Đối với top-k có khóa hòa điểm đủ phân biệt:

```text
expected = fullSort(input, comparator).take(k)
actual   = heapTopK(input, k, comparator)
expected == actual
```

Đây là phép đối chiếu hữu ích trên các tập nhỏ trong kiểm thử, kể cả trường hợp `k = 0`, `k = 1`, `k >= N`, thời gian bằng nhau và ID sát nhau. Với top-k theo mỗi nhóm hoặc cửa sổ, so sánh trên **cùng nhóm/cửa sổ**, không trên toàn bộ tập gộp.

### Bộ ca kiểm thử đề xuất

| Tình huống | Điều cần kiểm tra |
|---|---|
| Nguồn đã đúng thứ tự | Sort không làm sai thứ tự kết quả |
| Nguồn đảo ngược | Kết quả vẫn theo comparator nghiệp vụ |
| Nhiều bản ghi cùng timestamp | Khóa phụ quyết định rõ thứ tự |
| ID trùng hoặc thiếu | Chính sách dedup/từ chối hoặc tiêu chí phụ hợp lệ |
| Số tiền âm, rất lớn, gần giới hạn kiểu | Comparator số chính xác, không tràn số |
| Timestamp sai định dạng hoặc thiếu múi giờ | Xác thực đầu vào trước sort |
| `HashMap`/`HashSet` làm nguồn | Không dựa vào thứ tự duyệt tình cờ |
| `parallelStream` với `forEach` | Không giả định thứ tự in |
| `groupBy` rồi xếp hạng nhóm | Sắp theo metric sau tổng hợp, có khóa hòa điểm |
| Hai partition đều sorted | Merge mới tạo thứ tự toàn cục |
| Late event làm thay đổi top-k | Cập nhật/chốt kết quả theo chính sách cửa sổ |
| Retry hoặc replay cùng dữ liệu | Comparator và phiên bản quy tắc cho kết quả tái lập |

### Những chỉ số nên quan sát

Khi pipeline chạy thực tế, đo số bản ghi/byte trước và sau sort, số khóa bằng nhau, số bản ghi lỗi timestamp, dung lượng bộ đệm, thời gian sắp xếp, thời gian shuffle/merge, số phần tử top-k, mức lệch partition và độ trễ công bố kết quả cửa sổ. Khi chạy streaming, theo dõi thêm watermark, số late event, state size, checkpoint duration và backlog.

## 14. Những sai lầm thường gặp

1. **Mặc định thứ tự file là thứ tự thời gian nghiệp vụ.** File có thể ghi theo thời điểm nhận hoặc được ghép từ nhiều nguồn.
2. **Tin rằng SQL luôn giữ thứ tự index.** Chỉ `ORDER BY` của kết quả mới thể hiện hợp đồng sắp xếp.
3. **Gọi `limit(k)` trước `sorted()` khi cần top-k.** Kết quả chỉ xét k bản ghi đầu nguồn, bỏ qua phần còn lại.
4. **Không có khóa hòa điểm.** Nhiều bản ghi bằng khóa chính khiến đầu ra có thể đổi sau phân vùng, replay hoặc chạy song song.
5. **Dùng comparator dạng `a - b`.** Dễ tràn số và vi phạm quan hệ thứ tự.
6. **Cho rằng `groupBy` tự sắp các nhóm.** Grouping và ranking là hai phép khác nhau.
7. **Cho rằng `join` giữ thứ tự phía trái.** Kế hoạch thực thi và dữ liệu nhiều-nhiều có thể đổi thứ tự và số dòng.
8. **Dùng `forEachOrdered` để “sắp xếp theo thời gian”.** Nó chỉ tuân thủ encounter order có sẵn.
9. **Sắp từng partition rồi nối lại.** Chưa bảo đảm thứ tự toàn cục nếu không merge đúng.
10. **Sort toàn bộ luồng vô hạn.** Không có điểm kết thúc để xác định thứ hạng toàn cục; cần cửa sổ hoặc bài toán lựa chọn có giới hạn.
11. **Lẫn lộn event time với processing time.** Khi có trễ hoặc retry, thứ tự nhận không phản ánh thời điểm phát sinh.
12. **Chỉ kiểm tra thứ tự mà bỏ đối soát số lượng.** Một danh sách có thể sắp đúng nhưng thiếu hoặc nhân đôi bản ghi.

## 15. Bài tập vận dụng

**Bài 1 — Phân biệt ba thứ tự.** Một file có ba ID `C, A, B` và timestamp lần lượt `10:03, 10:01, 10:02`. Hãy nêu thứ tự nguồn, encounter order của `List.stream()` tạo từ file, và thứ tự kết quả khi sắp tăng dần theo timestamp.

**Bài 2 — Chọn top-k đúng.** Dữ liệu có năm đơn hàng với số tiền `10, 80, 20, 60, 40` (theo thứ tự nguồn). Hãy so sánh `limit(2)` với `sorted(comparingAmountDescending).limit(2)`. Tại sao chỉ lấy hai phần tử đầu không thể tìm hai đơn hàng giá trị lớn nhất?

**Bài 3 — Hòa điểm.** Hai giao dịch có cùng `eventTime`. Nếu một job dùng `eventId` làm khóa phụ và job kia không dùng, kết quả có thể khác nhau thế nào khi chạy song song? Thế nào là khóa phụ đủ phân biệt?

**Bài 4 — SQL theo nhóm.** Viết truy vấn chọn giao dịch mới nhất mỗi khách hàng và sắp kết quả xuất ra theo `customer_id`; giải thích vai trò khác nhau của `ORDER BY` trong `ROW_NUMBER()` và `ORDER BY` cuối truy vấn.

**Bài 5 — Batch phân tán.** Hai partition mỗi bên đã sắp tăng dần theo timestamp. Nêu ví dụ cho thấy nối hai partition cho kết quả sai, rồi đề xuất bước hợp nhất có so sánh.

**Bài 6 — Streaming.** Sự kiện `E-2` có event time 10:01 đến sau `E-3` có event time 10:03. Báo cáo muốn top-1 sự kiện mới nhất trong cửa sổ 10:00–10:05. Giải thích vì sao vị trí đến không quyết định kết quả, khi nào có thể phát bản tạm thời và cách xử lý late event.

**Bài 7 — Đối soát.** Một phép sort có 10.000 đầu vào, 9.999 đầu ra nhưng mọi cặp kề nhau trong đầu ra đều đúng comparator. Pipeline đã đạt yêu cầu chưa? Hãy nêu các bất biến cần kiểm thêm.

### Gợi ý ngắn cho bài 2

`limit(2)` trả các giá trị **10 và 80** theo nguồn. Sắp giảm dần rồi lấy hai phần tử đầu trả **80 và 60**; đó mới là hai đơn hàng có giá trị lớn nhất theo tập đã cho.

## 16. Ghi nhớ

**Thứ tự nguồn** mô tả cách dữ liệu được quan sát hoặc nhận từ nguồn; **encounter order** là tính chất thứ tự của quá trình duyệt nếu nguồn có bảo đảm; **thứ tự kết quả** là quy tắc do nghiệp vụ yêu cầu. Chúng chỉ trùng nhau khi có cơ sở và hợp đồng rõ ràng. Trong DATA_PROCESSING, hãy xác định khóa, chiều, hòa điểm, phạm vi và thời điểm chốt của phép sắp xếp trước khi chọn `sort`, `min`/`max`, top-k hay `limit`. Sau `filter`, `groupBy`, join, window hoặc shuffle phân tán, cần kiểm tra lại thứ tự tại đúng đầu ra; đồng thời xác minh số lượng, nội dung và tính tái lập của kết quả.
