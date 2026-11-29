# Finisher xử lý dữ liệu còn lại khi kết thúc

Trong một custom Gatherer, `integrator` xử lý từng phần tử đầu vào và có thể lưu dữ liệu vào trạng thái `A` thay vì phát ngay xuống bước tiếp theo. Khi nguồn upstream kết thúc, Gatherer cần một cơ hội để xử lý phần dữ liệu còn nằm trong trạng thái đó. Đây là nhiệm vụ của **finisher**.

Finisher thường được dùng để phát nhóm cuối chưa đủ kích thước, xuất kết quả tổng hợp sau khi đã đọc hết dữ liệu, hoặc hoàn tất một cấu trúc đang được buffer. Nếu không có dữ liệu cần xử lý ở cuối, Gatherer có thể dùng finisher mặc định.

## 1. Trạng thái API và phạm vi áp dụng

Stream Gatherers xuất hiện dưới dạng preview trong JDK 22 (JEP 461) và JDK 23 (JEP 473). JEP 485 đưa API này thành tính năng ổn định từ **JDK 24**. Các ví dụ trong bài dùng `Gatherer`, `Gatherer.Downstream` và `Stream.gather` theo API ổn định hiện hành, vì vậy không cần bật `--enable-preview` trên JDK 24 trở lên.

Không nhầm trạng thái preview của Gatherer trong JDK 22/23 với trạng thái hiện tại. Finisher là một phần chính thức của Gatherer API từ JDK 24 và tiếp tục có trong JDK 25, JDK 26, JDK 27.

## 2. Finisher nằm ở đâu trong vòng đời Gatherer?

Một Gatherer có thể được mô tả bằng bốn thành phần:

| Thành phần | Vai trò |
| --- | --- |
| `initializer()` | Tạo trạng thái ban đầu `A` |
| `integrator()` | Nhận từng phần tử `T`, cập nhật trạng thái và có thể phát `R` |
| `combiner()` | Ghép hai trạng thái `A` khi Gatherer hỗ trợ xử lý song song |
| `finisher()` | Xử lý trạng thái cuối và phát thêm `R` khi upstream kết thúc |

Với Gatherer tuần tự, có thể hình dung vòng đời như sau:

```mermaid
flowchart TD
    A[initializer tạo state A] --> B[integrator nhận từng T]
    B --> C{Còn phần tử upstream?}
    C -->|Có| B
    C -->|Không| D[finisher nhận state cuối]
    D --> E[Downstream.push các R còn lại]
    E --> F[Pipeline tiếp tục]
```

Finisher có kiểu hàm:

```java
BiConsumer<A, Gatherer.Downstream<? super R>>
```

Hàm nhận hai đối số:

- `state`: trạng thái cuối cùng kiểu `A` đã được integrator tích lũy.
- `downstream`: bước kế tiếp trong pipeline, nơi finisher có thể gửi các phần tử đầu ra kiểu `R`.

Finisher không nhận phần tử `T` cuối cùng và cũng không trả về một giá trị. Nó nhận trạng thái đã tích lũy, thực hiện hành động cuối và gửi không, một hoặc nhiều phần tử `R` qua `downstream.push(...)`. Những phần tử này tiếp tục đi qua các bước phía sau của Stream pipeline.

## 3. Khi nào finisher được gọi?

`Stream.gather(...)` là phép toán trung gian và có tính lazy. Chỉ tạo pipeline chưa làm Gatherer xử lý dữ liệu, vì vậy cũng chưa gọi finisher. Khi terminal operation bắt đầu tiêu thụ pipeline, Gatherer mới xử lý đầu vào. Finisher chạy khi phần xử lý upstream của Gatherer kết thúc.

Một cách mô tả tuần tự tương đương trong Javadoc là:

```java
Gatherer.Downstream<? super R> downstream = ...;
A state = gatherer.initializer().get();
for (T element : data) {
    gatherer.integrator().integrate(state, element, downstream);
}
gatherer.finisher().accept(state, downstream);
```

Trong triển khai thực tế, thư viện có thể chia dữ liệu thành các phân vùng nếu Gatherer có combiner. Khi đó, các phân vùng được tích hợp riêng, trạng thái được ghép bằng combiner và finisher nhận trạng thái đã ghép. Finisher không chạy một lần cho từng phần tử; nó thực hiện hành động cuối trên trạng thái được chuyển cho nó.

Một số trường hợp cần lưu ý:

- **Nguồn rỗng:** logic finisher phải chịu được trạng thái rỗng và không phát dữ liệu nếu không có gì để hoàn tất.
- **Buffer chưa đầy:** finisher có thể phát phần tử hoặc nhóm còn lại.
- **Nguồn có số phần tử chia hết cho kích thước nhóm:** buffer đã được integrator xả hết; finisher không cần phát thêm gì.
- **Nguồn vô hạn:** finisher không được gọi chỉ vì pipeline đã được tạo. Nó chỉ có cơ hội chạy khi quá trình upstream kết thúc, chẳng hạn Gatherer chủ động dừng nhận đầu vào.
- **Downstream short-circuit:** bước sau có thể không muốn nhận thêm dữ liệu. Finisher phải kiểm tra kết quả `push` khi còn dự định phát nhiều phần tử.

Finisher mặc định (`Gatherer.defaultFinisher()`) không làm gì và biểu thị Gatherer không có hành động cuối. Theo hợp đồng API, thư viện có thể bỏ qua lời gọi finisher mặc định. Nếu cần flush buffer hoặc phát kết quả cuối, hãy cung cấp finisher riêng.

## 4. Ví dụ: phát nhóm cuối còn thiếu phần tử

Giả sử ta cần gom đầu vào thành các nhóm có kích thước 3. Với 8 phần tử, kết quả mong muốn là ba nhóm đủ phần tử và một nhóm cuối chỉ có 2 phần tử:

```text
Input:  [10, 20, 30, 40, 50, 60, 70, 80]
Output: [[10, 20, 30], [40, 50, 60], [70, 80]]
```

Integrator phát nhóm ngay khi buffer đủ 3 phần tử. Hai phần tử cuối chưa đủ kích thước nên vẫn ở trong trạng thái. Finisher chịu trách nhiệm phát nốt nhóm đó:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.stream.Gatherer;
import java.util.stream.Stream;

public class BatchFinisherDemo {

    static <T> Gatherer<T, ?, List<T>> batchesOf(int batchSize) {
        if (batchSize < 1) {
            throw new IllegalArgumentException("batchSize must be positive");
        }

        return Gatherer.ofSequential(
            ArrayList<T>::new,
            (buffer, element, downstream) -> {
                buffer.add(element);

                if (buffer.size() < batchSize) {
                    return true;
                }

                List<T> completeBatch = new ArrayList<>(buffer);
                buffer.clear();
                return downstream.push(completeBatch);
            },
            (buffer, downstream) -> {
                if (!buffer.isEmpty()) {
                    List<T> remainingBatch = new ArrayList<>(buffer);
                    buffer.clear();
                    downstream.push(remainingBatch);
                }
            }
        );
    }

    public static void main(String[] args) {
        List<List<Integer>> batches = Stream.of(10, 20, 30, 40, 50, 60, 70, 80)
            .gather(batchesOf(3))
            .toList();

        System.out.println(batches);
    }
}
```

Kết quả:

```text
[[10, 20, 30], [40, 50, 60], [70, 80]]
```

Trong ví dụ này:

1. `ArrayList<T>::new` là initializer, tạo buffer mới cho trạng thái `A`.
2. Integrator thêm mỗi `element` vào buffer.
3. Khi buffer đạt `batchSize`, integrator tạo một bản sao, xóa buffer và gửi bản sao xuống downstream.
4. Khi upstream kết thúc, finisher kiểm tra buffer. Nếu còn phần tử, nó tạo bản sao và phát nhóm cuối.
5. Nếu buffer rỗng, finisher không phát gì. Điều này xảy ra khi nguồn rỗng hoặc số phần tử là bội số của kích thước nhóm.

Ví dụ dùng `Gatherer.ofSequential(...)` vì các nhóm được xác định theo thứ tự gặp phần tử trên toàn bộ nguồn. Không có combiner nên Gatherer được đánh giá tuần tự, kể cả khi Stream upstream được đánh dấu `parallel()`.

## 5. Finisher có thể phát nhiều phần tử

Finisher không bị giới hạn ở một lần `push`. Một số Gatherer buffer toàn bộ đầu vào rồi chỉ tạo kết quả khi đã biết toàn bộ dữ liệu, ví dụ sắp xếp hoặc loại bỏ trùng lặp trên toàn nguồn. Khi đó, finisher có thể duyệt trạng thái và phát lần lượt nhiều kết quả:

```java
import java.util.ArrayList;
import java.util.stream.Gatherer;

static <T extends Comparable<? super T>> Gatherer<T, ?, T> sortedSequential() {
    return Gatherer.ofSequential(
        ArrayList<T>::new,
        (buffer, element, downstream) -> {
            buffer.add(element);
            return true;
        },
        (buffer, downstream) -> {
            buffer.sort(null);
            for (T element : buffer) {
                if (!downstream.push(element)) {
                    break;
                }
            }
            buffer.clear();
        }
    );
}
```

Gatherer trên minh họa cách dùng finisher để phát nhiều kết quả sau khi đọc hết nguồn. Giới hạn kiểu yêu cầu các phần tử có thứ tự tự nhiên (`Comparable`); nếu cần quy tắc sắp xếp khác, hãy nhận một `Comparator<? super T>` và dùng comparator đó. Gatherer cũng giữ toàn bộ đầu vào trong bộ nhớ, nên chỉ phù hợp với nguồn hữu hạn có kích thước có thể kiểm soát.

Khi `downstream.push(element)` trả về `false`, downstream không nhận thêm phần tử và các lần gọi `push` tiếp theo cũng trả về `false`. Vì vậy, vòng lặp trong finisher dừng ngay khi downstream từ chối. Finisher không có giá trị boolean để truyền ngược về integrator; ở thời điểm này không còn phần tử upstream nào cần yêu cầu dừng.

## 6. Quan hệ giữa finisher và `Downstream`

`Gatherer.Downstream` là cổng phát kết quả đến bước tiếp theo của pipeline. Hai phương thức cần biết là:

| Phương thức | Ý nghĩa |
| --- | --- |
| `push(R element)` | Gửi một phần tử xuống downstream; trả `true` nếu downstream vẫn nhận thêm, `false` nếu không |
| `isRejecting()` | Kiểm tra best-effort xem downstream đã biết là không muốn nhận thêm phần tử hay chưa |

Finisher nên dùng `push` cho mọi phần tử cuối cần phát. Nếu chỉ phát một phần tử, kết quả `false` cho biết downstream không nhận nó hoặc không nhận thêm phần tử nào nữa; không cần tiếp tục phát. Nếu phát trong vòng lặp, hãy dừng khi `push` trả `false`.

`isRejecting()` là gợi ý tối ưu best-effort, không thay thế việc kiểm tra kết quả `push`. Một lần gọi trả về `false` không bảo đảm downstream sẽ tiếp tục chấp nhận; khi `push` trả `false`, các lần gọi tiếp theo cũng trả `false`.

Không giữ tham chiếu `downstream` để dùng sau khi callback finisher kết thúc. Gatherer cũng không được giữ hoặc chia sẻ tham chiếu trạng thái sang luồng khác ngoài thời gian thực thi callback được truyền trạng thái đó. Đây là giới hạn vòng đời của API, đặc biệt quan trọng khi Gatherer có xử lý song song.

## 7. Finisher trong Gatherer tuần tự và song song

Với Gatherer tuần tự, finisher nhận trạng thái được initializer tạo và integrator cập nhật. `Gatherer.ofSequential(initializer, integrator, finisher)` phù hợp khi trạng thái phụ thuộc encounter order và không có cách ghép trạng thái đúng.

Với Gatherer có combiner, thư viện có thể chia nguồn thành các phân vùng. Mỗi phân vùng có trạng thái riêng, integrator xử lý phần tử của phân vùng đó, sau đó combiner hợp nhất các trạng thái. Finisher được áp dụng trên trạng thái đã ghép để phát phần kết quả cuối. Vì vậy, finisher của Gatherer song song phải hiểu cấu trúc trạng thái sau khi kết hợp; không được giả định chỉ có một buffer cục bộ từ đầu đến cuối.

Ví dụ nhóm phần tử ở trên chọn `ofSequential`, vì ghép hai buffer độc lập đơn giản không bảo đảm ranh giới nhóm giống như khi xử lý toàn nguồn theo encounter order. Muốn hỗ trợ song song, cần thiết kế cả cách chia phân vùng và combiner sao cho trạng thái ghép tạo ra đúng các nhóm theo yêu cầu; chỉ thêm một combiner bất kỳ là chưa đủ.

Một số quy tắc vòng đời quan trọng:

- Mỗi trạng thái được chuyển cho combiner hoặc finisher sẽ không được chuyển lại cho integrator.
- Với xử lý song song, finisher nhận trạng thái sau khi các trạng thái phân vùng đã được ghép.
- Nếu integrator trả `false`, thư viện xử lý như thể không còn phần tử đầu vào để chuyển cho integrator đó.
- Khi một phân vùng trước đó short-circuit, đầu ra và trạng thái ở phần sau của encounter order có thể bị loại bỏ.
- Nếu dùng combiner mặc định, Gatherer chỉ được đánh giá tuần tự; `parallel()` trên Stream không tự làm Gatherer đó chạy song song.

## 8. Khi nào không cần custom finisher?

Không phải Gatherer nào cũng cần hành động cuối. Nếu integrator đã phát toàn bộ kết quả cần thiết và trạng thái không còn dữ liệu phải flush, hãy dùng finisher mặc định hoặc factory method không nhận finisher.

Trước khi viết custom finisher, hãy kiểm tra `java.util.stream.Gatherers` đã có phép toán phù hợp chưa:

| Gatherer dựng sẵn | Công dụng |
| --- | --- |
| `Gatherers.windowFixed(size)` | Gom phần tử thành cửa sổ cố định; cửa sổ cuối có thể ít phần tử hơn |
| `Gatherers.windowSliding(size)` | Tạo các cửa sổ trượt theo encounter order |
| `Gatherers.scan(initial, scanner)` | Phát giá trị tích lũy sau mỗi đầu vào |
| `Gatherers.fold(initial, folder)` | Tạo kết quả tích lũy theo thứ tự sau khi xử lý nguồn |

Nếu yêu cầu chỉ là gom nhóm cố định thông thường, `Gatherers.windowFixed(size)` thường đủ dùng. Custom finisher phù hợp khi cần quy tắc flush riêng, định dạng đầu ra khác, hoặc phải hoàn tất trạng thái theo nghiệp vụ đặc thù.

## 9. Phân biệt `Gatherer.finisher()` với `Collector.finisher()`

Hai API cùng có khái niệm finisher nhưng có hợp đồng khác nhau:

| Tiêu chí | `Gatherer.finisher()` | `Collector.finisher()` |
| --- | --- | --- |
| Vai trò | Hành động cuối của một phép toán trung gian | Chuyển trạng thái tích lũy thành kết quả terminal |
| Kiểu hàm | `BiConsumer<A, Downstream<? super R>>` | `Function<A, R>` |
| Đầu ra | Có thể phát 0, 1 hoặc nhiều phần tử `R` xuống pipeline | Trả về một kết quả cuối `R` |
| Vị trí | Trong `stream.gather(...)`; pipeline vẫn có thể tiếp tục | Trong `stream.collect(...)`; kết thúc pipeline |

Hãy dùng Gatherer finisher khi cần xả phần dữ liệu còn lại xuống bước tiếp theo và tiếp tục biến đổi hoặc tiêu thụ Stream. Dùng Collector khi mục tiêu là tạo một kết quả cuối như `List`, `Map` hoặc một giá trị tổng hợp.

## 10. Những lỗi thường gặp khi viết finisher

- **Chỉ phát nhóm đủ kích thước trong integrator:** nhóm cuối chưa đủ phần tử sẽ bị mất. Cần kiểm tra và flush buffer trong finisher.
- **Giả định finisher nhận phần tử cuối:** finisher chỉ nhận trạng thái và downstream; nó không nhận tham số `T`.
- **Coi finisher là nơi trả về một giá trị:** finisher có kiểu `BiConsumer`, nên phải gửi kết quả qua `downstream.push`.
- **Phát dữ liệu khi trạng thái rỗng:** nguồn rỗng hoặc số phần tử chia hết kích thước nhóm có thể khiến buffer không có gì; cần kiểm tra trước khi phát.
- **Không kiểm tra `push` khi phát nhiều phần tử:** downstream có thể từ chối kết quả; dừng vòng lặp khi `push` trả `false`.
- **Giả định finisher luôn chạy khi tạo pipeline:** Gatherer lazy; finisher chỉ tham gia khi pipeline thực sự xử lý và phần xử lý upstream kết thúc.
- **Dùng một buffer mutable bên ngoài:** initializer nên tạo trạng thái riêng cho từng lần đánh giá hoặc phân vùng.
- **Viết combiner không tương thích với finisher:** trạng thái sau khi ghép phải vẫn có thể được finisher xử lý đúng.
- **Giữ tham chiếu downstream sau callback:** chỉ sử dụng `state` và `downstream` trong thời gian gọi callback tương ứng.

## 11. Quy trình thiết kế finisher

1. Xác định dữ liệu nào có thể còn nằm trong trạng thái khi integrator ngừng nhận đầu vào.
2. Quyết định đầu ra cuối cần phát có kiểu `R` nào và có thể có bao nhiêu phần tử.
3. Xử lý an toàn trạng thái rỗng và trường hợp buffer đã được xả hết.
4. Tạo bản sao đầu ra nếu cần giữ snapshot sau khi xóa hoặc tái sử dụng buffer.
5. Dùng `downstream.push` để phát kết quả và dừng phát khi downstream trả `false`.
6. Nếu hỗ trợ song song, kiểm tra finisher hoạt động đúng trên trạng thái đã được combiner hợp nhất.
7. Nếu không có công việc cuối, dùng finisher mặc định; nếu có phép toán dựng sẵn đáp ứng yêu cầu, ưu tiên tái sử dụng `Gatherers`.

Finisher hoàn tất phần việc mà integrator chưa thể làm khi chỉ nhìn thấy từng phần tử riêng lẻ. Thiết kế tốt cần giữ trạng thái đủ nhỏ, phát dữ liệu cuối đúng một lần, tôn trọng khả năng từ chối của downstream và tương thích với cách Gatherer được đánh giá tuần tự hoặc song song.

## Tài liệu tham khảo

- [Gatherer — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherer.html) — hợp đồng của initializer, integrator, combiner, finisher và vòng đời state.
- [Gatherer.Downstream — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherer.Downstream.html) — `push` và `isRejecting`.
- [Stream.gather — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Stream.html#gather(java.util.stream.Gatherer)) — phép toán trung gian áp dụng Gatherer.
- [Gatherers — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherers.html) — các Gatherer dựng sẵn.
- [JEP 485: Stream Gatherers](https://openjdk.org/jeps/485) — đưa Stream Gatherers thành API ổn định trong JDK 24.
- [The Gatherer API — Dev.java](https://dev.java/learn/api/streams/gatherers/) — ví dụ thực hành về finisher có và không có trạng thái.
