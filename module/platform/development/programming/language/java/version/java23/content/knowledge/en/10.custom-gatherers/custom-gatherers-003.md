# Integrator xử lý phần tử và đẩy kết quả xuống dưới

Trong Stream API, **Integrator** là thành phần nhận từng phần tử từ luồng đầu vào của một Gatherer, xử lý phần tử đó và có thể gửi kết quả sang bước tiếp theo. Một lần gọi Integrator có thể không phát kết quả nào, phát một kết quả hoặc phát nhiều kết quả. Nó cũng quyết định Gatherer có tiếp tục nhận phần tử đầu vào hay dừng sớm.

Gatherer API được chuẩn hóa từ Java 24 theo JEP 485. Java 22 và Java 23 từng có các phiên bản preview của API này, nhưng mã mới nên dùng API ổn định từ Java 24 trở lên. Bài viết tập trung vào hợp đồng hiện hành của Integrator, Downstream và cách chúng phối hợp với state, combiner, finisher.

## 1. Vị trí của Integrator trong Stream pipeline

Một Gatherer là một intermediate operation: nó nhận phần tử từ upstream, thực hiện biến đổi rồi chuyển kết quả tới downstream. Upstream là phần pipeline đứng trước Gatherer; downstream là phần pipeline đứng sau Gatherer.

    Source
      |
      v
    Upstream operations
      |
      v
    Gatherer
      |
      +-- Integrator nhận một phần tử T
      |       |
      |       +-- đọc/cập nhật state A
      |       |
      |       +-- Downstream.push(R) không lần nào, một lần hoặc nhiều lần
      |       |
      |       +-- trả boolean để tiếp tục hoặc dừng nhận input
      |
      v
    Downstream operations
      |
      v
    Terminal operation

Gatherer được mô tả bằng ba kiểu tổng quát:

    Gatherer<T, A, R>

| Kiểu | Vai trò |
|---|---|
| T | Kiểu phần tử mà Integrator nhận từ upstream |
| A | Kiểu state nội bộ, có thể mutable; có thể không dùng state |
| R | Kiểu phần tử mà Gatherer gửi tới downstream |

Chữ ký cốt lõi của Integrator:

    boolean integrate(
            A state,
            T element,
            Gatherer.Downstream<? super R> downstream
    );

Integrator là functional interface nên có thể được viết bằng lambda hoặc method reference. Ba tham số đại diện cho state hiện tại, phần tử đầu vào đang xử lý và cổng gửi kết quả sang bước tiếp theo.

## 2. Ba tham số của integrate

### State

Tham số **state** là vùng trạng thái riêng mà Gatherer dùng để nhớ thông tin giữa các lần xử lý phần tử. Ví dụ:

- Bộ đếm số phần tử đã nhận.
- HashSet lưu các khóa đã xuất hiện để loại bỏ phần tử trùng.
- Danh sách tạm để gom phần tử thành từng nhóm.
- Giá trị tích lũy cho phép tính running total.

Nếu Gatherer không cần state, kiểu A thường là **Void**. Nếu cần state mutable, state được tạo bởi initializer và được truyền lại cho các lần gọi Integrator tiếp theo trong cùng nhánh xử lý.

Không nên lưu state vào biến static hoặc biến mutable dùng chung bên ngoài Gatherer. Việc sở hữu state bên trong Gatherer giúp các lần thực thi độc lập và hỗ trợ mô hình phân vùng khi chạy song song.

### Element

Tham số **element** là một phần tử T mà upstream vừa chuyển đến. Integrator có thể:

- Kiểm tra element rồi bỏ qua.
- Biến đổi element thành một giá trị R.
- Cập nhật state dựa trên element.
- Dùng element cùng state để quyết định có phát kết quả hay không.
- Tạo nhiều kết quả R từ một element T.

Integrator không bắt buộc phải phát ra chính phần tử đầu vào. T và R có thể là hai kiểu khác nhau, ví dụ nhận một dòng CSV kiểu String rồi phát các đối tượng Record.

### Downstream

Tham số **downstream** là cổng gửi kết quả tới bước tiếp theo trong pipeline. Phương thức quan trọng nhất là:

    boolean push(R element)

Trong chữ ký Integrator, Downstream có kiểu **Downstream<? super R>**, vì vậy nó chấp nhận giá trị kết quả R. Có thể gọi push nhiều lần trong một lần integrate để phát nhiều kết quả.

Không tự tạo hoặc thay thế Downstream. Đây là đối tượng do Stream API cung cấp để kết nối với operation tiếp theo.

## 3. Một lần integrate có thể phát 0, 1 hoặc nhiều kết quả

Integrator quyết định số lượng kết quả bằng số lần gọi **downstream.push(...)**.

| Hành vi | Cách triển khai | Kết quả |
|---|---|---|
| Không phát kết quả | Không gọi push | Phần tử đầu vào bị lọc hoặc được giữ lại trong state |
| Phát một kết quả | Gọi push một lần | Một input tạo một output |
| Phát nhiều kết quả | Gọi push nhiều lần | Một input được mở rộng thành nhiều output |

Các đoạn mã sau là những phần khai báo có thể đặt trong cùng một lớp Java. Chúng dùng các import:

    import java.util.HashSet;
    import java.util.List;
    import java.util.Locale;
    import java.util.Objects;
    import java.util.Set;
    import java.util.function.Function;
    import java.util.stream.Gatherer;
    import java.util.stream.Stream;

### Không phát kết quả: lọc phần tử

Ví dụ sau chỉ chuyển số chẵn xuống downstream:

    Gatherer<Integer, Void, Integer> evenNumbers =
            Gatherer.of((Void state,
                         Integer element,
                         Gatherer.Downstream<? super Integer> downstream) -> {
                if (element % 2 != 0) {
                    return true;
                }
                return downstream.push(element);
            });

    List<Integer> result = Stream.of(1, 2, 3, 4, 5, 6)
            .gather(evenNumbers)
            .toList();

Kết quả là **[2, 4, 6]**. Với số lẻ, Integrator không gọi push nhưng trả về true vì vẫn muốn nhận phần tử tiếp theo. Với số chẵn, nó chuyển giá trị xuống downstream và trả về đúng trạng thái mà push báo lại.

Đây chỉ là ví dụ để hiểu Integrator. Trong mã ứng dụng, nếu chỉ cần lọc theo Predicate thì **Stream.filter(...)** đơn giản và dễ đọc hơn.

### Phát một kết quả: biến đổi phần tử

Ví dụ chuyển mỗi chuỗi sang chữ hoa:

    Gatherer<String, Void, String> uppercase =
            Gatherer.of((Void state,
                         String element,
                         Gatherer.Downstream<? super String> downstream) ->
                    downstream.push(element.toUpperCase(Locale.ROOT)));

    List<String> names = Stream.of("java", "stream", "gatherer")
            .gather(uppercase)
            .toList();

Kết quả là **[JAVA, STREAM, GATHERER]**. Mỗi phần tử String đầu vào tạo đúng một phần tử String đầu ra. Nếu chỉ cần ánh xạ một-một, **Stream.map(...)** vẫn là lựa chọn phù hợp hơn.

### Phát nhiều kết quả: tách một dòng thành nhiều token

Ví dụ sau nhận từng dòng chứa các từ phân cách bằng dấu phẩy. Integrator tách dòng, bỏ token rỗng và gửi từng token xuống downstream:

    static Gatherer<String, Void, String> splitTokens() {
        return Gatherer.of((Void state,
                            String line,
                            Gatherer.Downstream<? super String> downstream) -> {
            for (String part : line.split(",")) {
                String token = part.strip();
                if (!token.isEmpty() && !downstream.push(token)) {
                    return false;
                }
            }
            return true;
        });
    }

    List<String> tokens = Stream.of(
                    "java, streams",
                    "gatherers,,integrator")
            .gather(splitTokens())
            .toList();

Kết quả là **[java, streams, gatherers, integrator]**. Một input có thể phát nhiều output; input chỉ chứa token rỗng có thể không phát output nào.

Khi downstream không nhận thêm phần tử, push trả về false. Integrator dừng vòng lặp và trả về false để upstream cũng ngừng gửi phần tử mới. Đây là điểm quan trọng khi một phép biến đổi có thể phát nhiều kết quả.

## 4. Hai boolean khác nhau: push và integrate

Cả **Downstream.push(...)** và **Integrator.integrate(...)** đều trả về boolean, nhưng chúng điều khiển hai hướng khác nhau.

| Phương thức | true có nghĩa | false có nghĩa |
|---|---|---|
| downstream.push(result) | Downstream vẫn có thể nhận thêm kết quả | Downstream từ chối kết quả tiếp theo |
| integrate(state, element, downstream) | Gatherer muốn tiếp tục nhận input | Gatherer dừng nhận input từ upstream |

Có thể hình dung luồng thông tin như sau:

    Upstream -- element --> Integrator
                                |
                                | downstream.push(result)
                                v
                            Downstream
                                |
                                | push trả false nếu không nhận thêm
                                v
    Upstream <-- integrate trả false để dừng nhận input

Nếu Integrator phát một kết quả cho mỗi input, cách triển khai thông thường là trả trực tiếp kết quả của push:

    return downstream.push(mappedValue);

Nếu Integrator bỏ qua input mà vẫn muốn tiếp tục, nó trả true:

    if (shouldSkip(element)) {
        return true;
    }

    return downstream.push(convert(element));

Nếu một input tạo nhiều output, phải kiểm tra kết quả của từng lần push:

    for (R output : outputs) {
        if (!downstream.push(output)) {
            return false;
        }
    }
    return true;

Không nên bỏ qua boolean của push rồi luôn trả true. Khi downstream đã từ chối kết quả, tiếp tục tạo và gửi thêm output chỉ làm tốn tài nguyên; đồng thời Integrator không truyền tín hiệu dừng ngược về upstream.

Khi Integrator đã trả false, nó đã tuyên bố không nhận thêm input. Không được thiết kế logic để lần gọi sau lại trả true. Theo hợp đồng Gatherer, sau khi Integrator trả false, operation được xem như không còn phần tử nào để chuyển đến Integrator đó.

## 5. Downstream.push và isRejecting

Downstream cung cấp hai cách quan sát khả năng nhận kết quả:

    boolean push(R element)
    boolean isRejecting()

**push(element)** vừa gửi kết quả vừa cho biết downstream có thể nhận thêm kết quả hay không. Nếu push trả false, các lần push tiếp theo trên cùng Downstream cũng sẽ trả false.

**isRejecting()** kiểm tra downstream đã được biết là không muốn nhận thêm phần tử hay chưa. Đây là phép kiểm tra best-effort. Nếu trả true thì trạng thái rejecting sẽ không quay lại false trên cùng instance; nếu trả false thì chưa thể kết luận chắc chắn rằng downstream sẽ luôn nhận kết quả tiếp theo.

Trong Integrator đang được gọi, thông thường downstream chưa chuyển sang trạng thái rejecting. Khi Integrator đẩy kết quả, nó nên dùng boolean của push để truyền tín hiệu dừng. Trong finisher, kiểm tra isRejecting có thể hữu ích trước khi thực hiện phép tính tốn kém hoặc phát một loạt kết quả cuối cùng.

Không giữ tham chiếu Downstream để dùng sau khi phương thức integrate hoặc finisher kết thúc. Cũng không gửi Downstream sang thread khác. API yêu cầu Gatherer chỉ sử dụng state và Downstream trong thời gian gọi phương thức tương ứng; Downstream không phải một sink dùng chung thread-safe.

## 6. Integrator có state: loại bỏ phần tử trùng theo khóa

Ví dụ sau chỉ giữ phần tử đầu tiên có một khóa nhất định. State là Set chứa các khóa đã gặp:

    static <T, K> Gatherer<T, Set<K>, T> distinctBy(
            Function<? super T, ? extends K> keyExtractor) {
        Objects.requireNonNull(keyExtractor);

        return Gatherer.ofSequential(
                HashSet::new,
                (Set<K> seen,
                 T element,
                 Gatherer.Downstream<? super T> downstream) -> {
                    K key = keyExtractor.apply(element);
                    if (!seen.add(key)) {
                        return true;
                    }
                    return downstream.push(element);
                });
    }

    List<String> unique = Stream.of(
                    "Java", "STREAMS", "java", "Gatherer")
            .gather(distinctBy(value -> value.toLowerCase(Locale.ROOT)))
            .toList();

Kết quả là **[Java, STREAMS, Gatherer]**. Set lưu khóa đã xuất hiện; nếu khóa trùng, Integrator bỏ qua phần tử và trả true để tiếp tục. Nếu khóa mới, phần tử được gửi xuống downstream và kết quả push quyết định có tiếp tục nhận input hay không.

Ví dụ dùng **Gatherer.ofSequential(...)** vì Set được cập nhật theo encounter order và không có combiner để hợp nhất các state của nhiều partition. Operation Gatherer này xử lý tuần tự; các operation khác trước và sau nó trong một parallel stream vẫn có thể được thực thi song song theo cách Stream API điều phối.

## 7. Integrator phối hợp với các thành phần Gatherer khác

Integrator không hoạt động độc lập. Một Gatherer có thể được tạo từ bốn hàm:

| Thành phần | Vai trò |
|---|---|
| Initializer | Tạo state A ban đầu |
| Integrator | Nhận từng element T, cập nhật state và phát kết quả R |
| Combiner | Hợp nhất hai state khi Gatherer được thực thi song song |
| Finisher | Phát kết quả còn lại sau khi upstream kết thúc |

Với Gatherer stateless, có thể dùng factory **Gatherer.of(integrator)**. Với state và không cần hỗ trợ song song, dùng **Gatherer.ofSequential(initializer, integrator)**. Với state có thể hợp nhất đúng cách, dùng overload **Gatherer.of(initializer, integrator, combiner, finisher)**.

Finisher cũng nhận Downstream để phát kết quả. Ví dụ, Integrator có thể chỉ thêm phần tử vào buffer; khi upstream kết thúc, finisher mới duyệt buffer và gọi push. Trong finisher, cần kiểm tra boolean của push hoặc trạng thái isRejecting để dừng việc phát kết quả khi downstream không nhận thêm.

### Quy tắc khi chạy song song

Nếu Gatherer có combiner hợp lệ, Stream API có thể chia input thành các partition. Mỗi partition có state riêng; Integrator xử lý các phần tử của partition đó, sau đó combiner hợp nhất state. Điều này không có nghĩa Integrator được phép chia sẻ một state mutable giữa các thread.

Nếu không có cách hợp nhất state đúng ngữ nghĩa, hãy dùng Gatherer tuần tự. Không giả định rằng một Integrator đang xử lý một partition sẽ nhìn thấy state của partition khác. Cũng không dùng biến static mutable hoặc Downstream chung để trao đổi kết quả giữa các thread.

Integrator nhận input theo cách mà implementation của Gatherer điều phối. Với stream có encounter order, hãy bảo toàn thứ tự nếu thuật toán yêu cầu. Các Gatherer có logic phụ thuộc thứ tự thường cần thiết kế tuần tự hoặc combiner đặc thù; không thêm combiner chỉ để bật parallel nếu không thể chứng minh tính đúng đắn.

## 8. Greedy Integrator

API còn có **Gatherer.Integrator.Greedy**, một subtype của Integrator. Greedy Integrator cam kết không tự quyết định dừng sớm. Nó chỉ truyền trạng thái downstream không còn nhận kết quả bằng giá trị trả về; nếu không phát kết quả thì trả true.

Ví dụ một Greedy Integrator ánh xạ một-một:

    Gatherer.Integrator.Greedy<Void, String, String> uppercaseIntegrator =
            Gatherer.Integrator.ofGreedy(
                    (Void state,
                     String element,
                     Gatherer.Downstream<? super String> downstream) ->
                            downstream.push(element.toUpperCase(Locale.ROOT)));

    Gatherer<String, Void, String> uppercaseGatherer =
            Gatherer.of(uppercaseIntegrator);

Đánh dấu Integrator là Greedy là một cam kết về hành vi, không phải cách bật tối ưu tùy ý. Không dùng ofGreedy nếu logic có thể trả false vì một điều kiện riêng, chẳng hạn đã đạt giới hạn kết quả, gặp dấu kết thúc hoặc phát hiện dữ liệu không hợp lệ cần dừng toàn bộ upstream. Khi không chắc chắn, dùng Integrator thông thường.

## 9. Các lỗi thường gặp khi viết Integrator

| Lỗi | Hậu quả | Cách sửa |
|---|---|---|
| Luôn trả true sau khi push | Bỏ qua tín hiệu downstream đã từ chối kết quả | Trả boolean từ push hoặc dừng khi push trả false |
| Phát nhiều output nhưng không kiểm tra từng push | Tiếp tục tính toán và gửi dữ liệu không còn được nhận | Kiểm tra push trong vòng lặp và return false ngay khi cần |
| Trả false khi chỉ bỏ qua một phần tử | Dừng toàn bộ Gatherer dù vẫn còn input có ích | Trả true khi bỏ qua input nhưng muốn tiếp tục |
| Dùng Integrator.ofGreedy cho logic có thể tự short-circuit | Vi phạm hợp đồng Greedy và có thể làm sai tối ưu hóa | Dùng Integrator thông thường |
| Lưu Downstream vào field hoặc chuyển sang thread khác | Vi phạm vòng đời và quy tắc thread-safety | Chỉ dùng Downstream trong lời gọi được cung cấp |
| Dùng state mutable dùng chung giữa nhiều stream | Gây rò rỉ trạng thái và race condition | Tạo state qua initializer cho từng lần thực thi |
| Tự viết Gatherer cho thao tác map/filter đơn giản | Mã phức tạp hơn API có sẵn | Dùng Stream.map, filter hoặc flatMap |
| Dùng Gatherer có state nhưng không có combiner trong parallel mode | Không thể hợp nhất state đúng cách | Chọn ofSequential hoặc thiết kế combiner có ngữ nghĩa rõ ràng |

## 10. Khi nào nên tự viết Integrator?

Gatherer phù hợp khi cần một intermediate operation phức tạp mà các operation chuẩn không thể diễn đạt rõ ràng. Ví dụ:

- Một input tạo ra nhiều output và cần dừng ngay khi downstream không nhận thêm.
- Cần giữ state giữa các phần tử, như loại trùng theo khóa hoặc gom nhóm theo quy tắc tùy biến.
- Cần buffer dữ liệu và phát kết quả khi đạt điều kiện hoặc khi upstream kết thúc.
- Cần kết hợp nhiều bước xử lý thành một operation có tên miền nghiệp vụ rõ ràng.

Không nên dùng Gatherer để thay thế map, filter hoặc flatMap chỉ vì có thể làm được. Các API Stream quen thuộc ngắn hơn, dễ tối ưu và dễ hiểu hơn. Chỉ dùng custom Integrator khi state, cardinality đầu ra, short-circuit hoặc logic xử lý theo nhóm thực sự cần thiết.

## 11. Trạng thái API và khả năng tương thích

| Phiên bản | JEP | Trạng thái Gatherer API |
|---|---|---|
| Java 22 | JEP 461 | Preview lần đầu |
| Java 23 | JEP 473 | Preview lần hai |
| Java 24 | JEP 485 | API được chuẩn hóa |
| Java 25 trở lên | API Java SE | Dùng Gatherer, Integrator và Downstream mà không cần bật preview |

Các ví dụ trong bài sử dụng API đã ổn định từ Java 24. Với dự án dùng Java 23, cần nâng cấp JDK hoặc chỉ duy trì preview trong nhánh thử nghiệm có chủ đích; không nên cấu hình preview cũ làm mặc định cho ứng dụng hiện đại.

## 12. Tài liệu tham khảo

1. [Oracle Java SE 27 — Gatherer.Integrator](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherer.Integrator.html) — chữ ký integrate, state, element và kết quả boolean.
2. [Oracle Java SE 27 — Gatherer.Downstream](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherer.Downstream.html) — push, isRejecting và quy tắc từ chối output.
3. [Oracle Java SE 27 — Gatherer.Integrator.Greedy](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherer.Integrator.Greedy.html) — hợp đồng của Greedy Integrator.
4. [Oracle Java SE 27 — Gatherer](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherer.html) — mô hình initializer, integrator, combiner, finisher và quy tắc thực thi.
5. [Oracle Java SE 27 — Stream.gather](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Stream.html) — vị trí của Gatherer trong Stream pipeline.
6. [JEP 485: Stream Gatherers](https://openjdk.org/jeps/485) — API được chuẩn hóa trong Java 24.
7. [JEP 473: Stream Gatherers (Second Preview)](https://openjdk.org/jeps/473) — giai đoạn preview của Java 23.
8. [JEP 461: Stream Gatherers (Preview)](https://openjdk.org/jeps/461) — preview đầu tiên trong Java 22.
9. [Dev.java — The Gatherer API](https://dev.java/learn/api/streams/gatherers/) — hướng dẫn tích hợp phần tử, Downstream, short-circuit và Greedy Integrator.
