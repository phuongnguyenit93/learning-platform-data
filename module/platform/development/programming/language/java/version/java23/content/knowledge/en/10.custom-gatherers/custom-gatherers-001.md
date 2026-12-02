# Mô hình đầu vào, trạng thái và đầu ra của Gatherer

`Gatherer<T, A, R>` là giao diện trong `java.util.stream` dùng để định nghĩa một phép toán trung gian tùy biến cho Stream API. Một Gatherer nhận các phần tử kiểu `T`, có thể duy trì trạng thái nội bộ kiểu `A`, rồi phát ra các phần tử kiểu `R` cho bước tiếp theo của pipeline. Ta áp dụng nó bằng `Stream.gather(gatherer)`.

Điểm quan trọng là Gatherer mô tả **một bước biến đổi trong pipeline**. Kết quả của nó vẫn là một `Stream<R>`, vì vậy ta có thể tiếp tục gọi `filter`, `map`, `gather` hoặc một terminal operation như `toList`, `count`, `findFirst`. Vì `gather` là phép toán trung gian, dữ liệu chỉ được xử lý khi terminal operation bắt đầu tiêu thụ pipeline. Một Gatherer có thể phát ra không phần tử, một phần tử hoặc nhiều phần tử cho mỗi đầu vào; nó cũng có thể giữ dữ liệu tạm thời và chỉ phát phần còn lại khi nguồn kết thúc.

## Phiên bản API cần sử dụng

Stream Gatherers từng trải qua hai giai đoạn preview: JEP 461 trong JDK 22 và JEP 473 trong JDK 23. JEP 485 đưa tính năng này thành API ổn định từ **JDK 24**. Vì vậy, mã nguồn trong bài dùng API chính thức có từ JDK 24 và tiếp tục hiện diện trong JDK 25, JDK 26; không cần `--enable-preview` khi biên dịch hoặc chạy trên các JDK này.

Các ví dụ dưới đây dùng `Gatherer`, `Gatherer.Integrator`, `Gatherer.Downstream`, `Stream.gather` và `Gatherers` theo Javadoc Java SE 26. Những hướng dẫn yêu cầu bật preview cho Gatherer chỉ phản ánh các bản JDK 22/23 trước khi API được hoàn thiện.

## 1. Ba tham số kiểu `T`, `A` và `R`

Khai báo tổng quát của API là:

```java
public interface Gatherer<T, A, R>
```

| Tham số | Vai trò | Câu hỏi cần trả lời khi thiết kế |
| --- | --- | --- |
| `T` | Kiểu của từng phần tử đi vào Gatherer từ upstream | Mỗi lần tích hợp, ta nhận dữ liệu kiểu gì? |
| `A` | Kiểu trạng thái trung gian mà Gatherer quản lý | Cần nhớ dữ liệu nào giữa các lần nhận đầu vào? |
| `R` | Kiểu của từng phần tử Gatherer phát xuống downstream | Bước tiếp theo sẽ nhận dữ liệu kiểu gì? |

Ví dụ, khi gom các số nguyên thành từng nhóm, ta có thể chọn:

- `T = Integer`: mỗi đầu vào là một số nguyên.
- `A = ArrayList<Integer>`: trạng thái giữ nhóm số đang được tích lũy.
- `R = List<Integer>`: mỗi đầu ra là một nhóm số.

`A` là chi tiết triển khai của Gatherer. Người gọi thường không cần biết chính xác kiểu trạng thái, nên kiểu trả về của một hàm tạo Gatherer thường viết `Gatherer<T, ?, R>`. Dấu `?` cho biết trạng thái được ẩn khỏi mã sử dụng.

Không nên nhầm `A` với `R`: trạng thái là dữ liệu nội bộ dùng để xử lý các đầu vào kế tiếp; đầu ra là dữ liệu được gửi cho bước tiếp theo của pipeline. Hai kiểu này có thể giống nhau, nhưng không bắt buộc.

## 2. Luồng xử lý tổng thể

Một Gatherer được mô tả bởi tối đa bốn hàm: `initializer`, `integrator`, `combiner` và `finisher`. Trong đó, `integrator` là thành phần bắt buộc; các thành phần còn lại có thể dùng triển khai mặc định khi phù hợp.

```mermaid
flowchart TD
    T[Phần tử đầu vào T] --> I[Integrator]
    S[Initializer tạo trạng thái A] --> I
    I -->|cập nhật| S
    I -->|Downstream.push R| D[Downstream nhận R]
    I -->|kết thúc nguồn| F[Finisher]
    F -->|phát phần dữ liệu còn lại| D
    S1[Trạng thái A của phân vùng 1] --> C[Combiner]
    S2[Trạng thái A của phân vùng 2] --> C
    C -->|trạng thái đã ghép| F
```

Với xử lý tuần tự, có thể hình dung trình tự như sau:

1. `initializer()` cung cấp trạng thái ban đầu.
2. Với mỗi phần tử `T`, `integrator()` có thể đọc hoặc cập nhật trạng thái `A`, sau đó gửi các kết quả `R` xuống downstream.
3. Khi upstream hết dữ liệu, `finisher()` có thể phát nốt dữ liệu còn lưu trong trạng thái.

Khi Gatherer hỗ trợ xử lý song song, thư viện có thể chia nguồn thành nhiều phân vùng. Mỗi phân vùng có trạng thái riêng; sau khi tích hợp xong, `combiner()` ghép các trạng thái trung gian trước khi hoàn tất kết quả. Đây là lý do một Gatherer có trạng thái cần thiết kế riêng cách kết hợp nếu muốn hỗ trợ song song.

## 3. Vai trò của từng hàm

### `initializer()` — tạo trạng thái mới

Kiểu hàm là `Supplier<A>`. Hàm này tạo một đối tượng trạng thái cho một lần thực hiện Gatherer hoặc cho một phân vùng khi xử lý song song. Ví dụ, Gatherer gom nhóm có thể tạo một `ArrayList` rỗng để lưu nhóm hiện tại.

Trạng thái thay đổi trong quá trình xử lý phải được đặt trong đối tượng `A`, thay vì đặt trong một biến mutable dùng chung bên ngoài Gatherer. Supplier cần tạo trạng thái mới khi được gọi; không trả về cùng một đối tượng mutable cho nhiều lần khởi tạo. Cách này giữ các lần thực thi và các phân vùng độc lập với nhau.

Với Gatherer không cần nhớ dữ liệu giữa các đầu vào, trạng thái có thể là `Void` và dùng factory method dành cho Gatherer stateless.

### `integrator()` — tích hợp một đầu vào và phát kết quả

Kiểu hàm là `Gatherer.Integrator<A, T, R>`. Mỗi lần được gọi, integrator nhận ba đối số:

- `state`: trạng thái hiện tại kiểu `A`.
- `element`: phần tử đầu vào kiểu `T`.
- `downstream`: điểm nhận các phần tử đầu ra kiểu `R`.

Integrator có thể cập nhật trạng thái và gọi `downstream.push(result)` từ không lần đến nhiều lần. Do đó, một đầu vào có thể tạo ra không đầu ra, một đầu ra hoặc nhiều đầu ra. Ngược lại, Gatherer cũng có thể tích lũy nhiều đầu vào trong `A` rồi mới phát một đầu ra.

Hàm `integrate` trả về `boolean`:

- `true`: Gatherer vẫn muốn nhận các phần tử tiếp theo.
- `false`: Gatherer không muốn tích hợp thêm đầu vào; việc này cho phép Gatherer dừng sớm, chẳng hạn khi đã tìm được kết quả cần thiết.

`downstream.push(value)` cũng trả về `boolean`. Giá trị `false` có nghĩa bước tiếp theo không nhận thêm phần tử. Trong trường hợp đó, integrator thường trả tiếp `false` để dừng đọc đầu vào. Không nên bỏ qua kết quả của `push` rồi tiếp tục xử lý như thể downstream vẫn nhận dữ liệu.

### `combiner()` — ghép hai trạng thái

Kiểu hàm là `BinaryOperator<A>`. Khi xử lý song song, mỗi phân vùng có thể tạo ra một trạng thái riêng. Combiner nhận hai trạng thái đã được tích lũy và trả về một trạng thái hợp nhất.

Combiner phải giữ đúng ý nghĩa của phép biến đổi khi dữ liệu được chia thành các phân vùng. Việc ghép cần tương thích với cách integrator cập nhật trạng thái, cho kết quả nhất quán khi các trạng thái được ghép theo những cách phân nhóm khác nhau và phải xử lý đúng thứ tự gặp dữ liệu nếu kết quả phụ thuộc thứ tự. Một combiner viết được về mặt cú pháp chưa chắc đã tạo ra kết quả đúng khi chạy song song.

Nếu không có cách ghép trạng thái đáng tin cậy, hãy dùng Gatherer tuần tự. Factory method `Gatherer.ofSequential(...)` thể hiện rõ lựa chọn này. Combiner mặc định của Gatherer cũng đánh dấu rằng phép xử lý chỉ được đánh giá tuần tự; gọi `parallel()` trên Stream không tự tạo ra khả năng song song cho Gatherer đó.

### `finisher()` — xử lý phần trạng thái cuối

Kiểu hàm là `BiConsumer<A, Gatherer.Downstream<? super R>>`. Finisher được gọi khi Gatherer đã xử lý xong đầu vào và có thể phát thêm kết quả dựa trên trạng thái cuối cùng.

Finisher đặc biệt hữu ích với Gatherer có buffering. Ví dụ, nếu cần gom 2 phần tử mỗi nhóm và nguồn có 5 phần tử, integrator có thể phát hai nhóm đủ phần tử; finisher phát nốt nhóm cuối chỉ có một phần tử. Nếu không có dữ liệu cần hoàn tất, có thể dùng finisher mặc định.

## 4. Ví dụ: tạo Gatherer gom phần tử thành từng nhóm

Ví dụ sau tạo `fixedBatches(batchSize)`. Gatherer nhận từng phần tử `T`, lưu chúng trong một `ArrayList<T>`, phát một `List<T>` khi nhóm đủ kích thước và phát nhóm cuối còn thiếu phần tử trong finisher.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.stream.Gatherer;
import java.util.stream.Stream;

public class BatchDemo {

    static <T> Gatherer<T, ?, List<T>> fixedBatches(int batchSize) {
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

                List<T> batch = List.copyOf(buffer);
                buffer.clear();
                return downstream.push(batch);
            },
            (buffer, downstream) -> {
                if (!buffer.isEmpty()) {
                    downstream.push(List.copyOf(buffer));
                    buffer.clear();
                }
            }
        );
    }

    public static void main(String[] args) {
        List<List<Integer>> result = Stream.of(10, 20, 30, 40, 50)
            .gather(fixedBatches(2))
            .toList();

        System.out.println(result);
    }
}
```

Kết quả:

```text
[[10, 20], [30, 40], [50]]
```

Trong ví dụ này, ba tham số kiểu được xác định như sau:

| Tham số | Kiểu thực tế | Vai trò trong ví dụ |
| --- | --- | --- |
| `T` | `Integer` | Mỗi số được đọc từ Stream |
| `A` | `ArrayList<Integer>` | Nhóm đang được tích lũy |
| `R` | `List<Integer>` | Nhóm được phát xuống downstream |

`ArrayList<T>::new` là initializer, nên mỗi trạng thái bắt đầu bằng một danh sách rỗng. Integrator thêm đầu vào vào danh sách. Khi danh sách đạt `batchSize`, nó tạo bản sao không thể sửa đổi bằng `List.copyOf`, xóa buffer để bắt đầu nhóm tiếp theo và đẩy bản sao xuống downstream. Nếu downstream không muốn nhận thêm dữ liệu, kết quả `false` từ `push` được trả về ngay cho Stream pipeline.

Finisher kiểm tra buffer khi nguồn kết thúc. Nếu buffer còn phần tử, nó phát nhóm cuối. Đây là bước cần thiết để không làm mất phần tử cuối khi tổng số đầu vào không chia hết cho kích thước nhóm.

Ví dụ dùng `ofSequential` vì việc chia nhóm theo thứ tự gặp phần tử có ranh giới giữa các phân vùng cần được xử lý cẩn thận. Nếu chỉ ghép hai buffer cục bộ một cách đơn giản, nhóm có thể không còn khớp với kết quả tuần tự. Vì vậy, ví dụ không tuyên bố hỗ trợ song song.

## 5. Chọn factory method phù hợp

`Gatherer` cung cấp các factory method để diễn đạt rõ mô hình xử lý:

| Factory method | Khi nên dùng | Đặc điểm |
| --- | --- | --- |
| `Gatherer.of(integrator)` | Phép biến đổi không cần trạng thái và không cần finisher | Gatherer stateless; có thể chạy song song |
| `Gatherer.of(integrator, finisher)` | Phép biến đổi không cần trạng thái nhưng cần hành động cuối | Gatherer stateless; có thể chạy song song |
| `Gatherer.ofSequential(initializer, integrator)` | Có trạng thái nhưng chỉ xử lý tuần tự | Không yêu cầu combiner |
| `Gatherer.ofSequential(initializer, integrator, finisher)` | Có trạng thái, xử lý tuần tự và cần phát dữ liệu cuối | Phù hợp với buffering như ví dụ gom nhóm |
| `Gatherer.of(initializer, integrator, combiner, finisher)` | Có trạng thái và đã xác định được cách ghép các trạng thái phân vùng | Có thể xử lý song song |

Nếu muốn viết một phép biến đổi stateless tương tự `map`, có thể tạo Gatherer như sau:

```java
import java.util.function.Function;
import java.util.stream.Gatherer;

static <T, R> Gatherer<T, ?, R> mapWithGatherer(
        Function<? super T, ? extends R> mapper) {
    return Gatherer.of(
        (unused, element, downstream) ->
            downstream.push(mapper.apply(element))
    );
}
```

Trong thực tế, nếu chỉ cần ánh xạ một-một đơn giản, `Stream.map` thường dễ đọc hơn. Gatherer hữu ích khi cần hành vi trung gian phức tạp hơn như buffering, phát nhiều kết quả, phụ thuộc vào các phần tử trước đó hoặc dừng sớm.

Các Gatherer cũng có thể ghép nối bằng `andThen`. Đầu ra `R` của Gatherer thứ nhất trở thành đầu vào cho Gatherer tiếp theo; nhờ đó có thể đóng gói nhiều bước biến đổi thành một Gatherer có thể tái sử dụng.

## 6. Những điểm cần chú ý khi xử lý song song

Một Gatherer chỉ có thể được xử lý song song khi có combiner phù hợp. Khi Stream chạy song song, thư viện có thể tạo nhiều trạng thái `A`, mỗi trạng thái phục vụ một phân vùng. Sau khi tích hợp xong các phân vùng, combiner ghép các trạng thái để tạo kết quả chung.

Khi thiết kế Gatherer hỗ trợ song song, cần kiểm tra các điểm sau:

1. **Trạng thái phải độc lập:** initializer tạo trạng thái riêng cho mỗi lần khởi tạo; không dùng chung một danh sách hoặc bộ đếm mutable giữa các phân vùng.
2. **Combiner phải đúng về ngữ nghĩa:** ghép hai trạng thái phải giữ kết quả tương đương với cách xử lý tuần tự. Nếu kết quả phụ thuộc encounter order, combiner phải bảo toàn ý nghĩa thứ tự đó.
3. **Finisher phải xử lý trạng thái đã ghép:** dữ liệu còn lại sau khi kết hợp các phân vùng vẫn cần được phát đúng một lần.
4. **Không lưu giữ `state` hoặc `downstream` ngoài thời gian gọi:** triển khai Gatherer không được giữ hoặc chia sẻ các tham chiếu này sang luồng khác sau khi lời gọi tích hợp, kết hợp hoặc hoàn tất kết thúc.
5. **Đo hiệu năng thực tế:** chia phân vùng và ghép trạng thái có chi phí. Một Gatherer có combiner không đồng nghĩa mọi nguồn dữ liệu đều chạy nhanh hơn khi dùng `parallel()`.

Nếu phép biến đổi phụ thuộc chặt vào thứ tự và không có combiner đúng, hãy chọn `ofSequential`. Đây là lựa chọn hợp lệ và dễ kiểm soát hơn so với việc cố ghép các trạng thái không tương thích.

## 7. Đầu ra của Gatherer có thể có nhiều hình dạng

Sự khác biệt giữa Gatherer và một phép ánh xạ đơn giản nằm ở cách đầu vào được chuyển thành đầu ra:

| Kiểu biến đổi | Hành vi | Ví dụ thường gặp |
| --- | --- | --- |
| Một-một | Mỗi `T` tạo một `R` | Chuẩn hóa từng bản ghi |
| Một-không hoặc một-nhiều | Một `T` có thể bị loại bỏ hoặc tạo nhiều `R` | Tách một sự kiện thành nhiều thông điệp |
| Nhiều-một | Nhiều `T` được tích lũy thành một `R` | Gom phần tử thành nhóm hoặc tổng hợp theo cửa sổ |
| Nhiều-nhiều | Gatherer vừa tích lũy vừa phát nhiều kết quả | Xử lý chuỗi sự kiện có trạng thái |

Integrator quyết định khi nào phát kết quả; `A` giúp giữ thông tin giữa các lần tích hợp; finisher xử lý phần dữ liệu chỉ có thể xác định khi upstream kết thúc. Vì thế, `R` không nhất thiết phải có cùng số lượng phần tử với `T`.

## 8. Ưu tiên Gatherer dựng sẵn khi đã đáp ứng yêu cầu

JDK cung cấp `java.util.stream.Gatherers` với các phép toán trung gian phổ biến. Các phương thức có trong API hiện hành gồm:

| Phương thức | Công dụng |
| --- | --- |
| `Gatherers.windowFixed(size)` | Gom các phần tử theo nhóm cố định; nhóm cuối có thể ít phần tử hơn |
| `Gatherers.windowSliding(size)` | Tạo các cửa sổ trượt, mỗi cửa sổ kế tiếp giữ lại phần tử cũ và thêm phần tử mới |
| `Gatherers.scan(initial, scanner)` | Phát các giá trị tích lũy theo từng bước (prefix scan) |
| `Gatherers.fold(initial, folder)` | Tích lũy theo thứ tự và tạo tối đa một kết quả sau khi xử lý nguồn |
| `Gatherers.mapConcurrent(maxConcurrency, mapper)` | Ánh xạ phần tử với mức đồng thời được giới hạn, sử dụng virtual thread |

Ví dụ dùng Gatherer dựng sẵn để tạo các nhóm ba phần tử:

```java
import java.util.stream.Gatherers;
import java.util.stream.Stream;

var windows = Stream.of(1, 2, 3, 4, 5, 6, 7, 8)
    .gather(Gatherers.windowFixed(3))
    .toList();

// [[1, 2, 3], [4, 5, 6], [7, 8]]
```

Chỉ nên viết custom Gatherer khi phép toán dựng sẵn chưa đáp ứng đúng hành vi cần có. Tái sử dụng `Gatherers` giúp giảm mã trạng thái, giảm rủi ro khi xử lý ranh giới cửa sổ và tận dụng triển khai đã có của JDK.

## 9. Phân biệt Gatherer với Collector

Hai API đều có thể sử dụng trạng thái trung gian, nhưng nằm ở hai vị trí khác nhau trong Stream pipeline:

| Tiêu chí | `Gatherer<T, A, R>` | `Collector<T, A, R>` |
| --- | --- | --- |
| Vị trí | Phép toán trung gian | Phép toán kết thúc |
| Cách gọi | `stream.gather(gatherer)` | `stream.collect(collector)` |
| Kết quả trực tiếp | Một `Stream<R>` để nối tiếp pipeline | Một kết quả cuối kiểu `R` |
| Phát kết quả | Có thể phát dần, không phát hoặc phát nhiều lần | Tích lũy để tạo kết quả terminal |
| Dừng sớm | Integrator có thể trả `false` | Không phải mô hình điều khiển đầu vào của Collector |

Hãy dùng Collector khi mục tiêu là thu thập toàn bộ pipeline thành một kết quả cuối, chẳng hạn `List`, `Map` hoặc một giá trị tổng hợp. Hãy dùng Gatherer khi cần thêm một bước biến đổi trung gian có trạng thái và muốn tiếp tục xử lý luồng đầu ra.

## 10. Lỗi thiết kế thường gặp

- **Dùng `R` làm nơi lưu trạng thái:** `R` là kiểu phần tử được phát xuống downstream; dữ liệu cần nhớ giữa các đầu vào thuộc về `A`.
- **Trả lại cùng một trạng thái mutable từ initializer:** các lần thực thi hoặc các phân vùng có thể làm thay đổi lẫn nhau. Hãy tạo đối tượng trạng thái mới.
- **Quên phát dữ liệu còn lại trong finisher:** buffer chưa đủ kích thước sẽ bị mất khi nguồn kết thúc.
- **Không kiểm tra kết quả `downstream.push`:** downstream có thể từ chối dữ liệu tiếp theo; integrator cần truyền tín hiệu dừng phù hợp.
- **Giả định `parallel()` tự làm Gatherer song song:** Gatherer có combiner mặc định chỉ được đánh giá tuần tự. Cần cung cấp combiner đúng nếu muốn xử lý song song có trạng thái.
- **Ghép trạng thái mà bỏ qua thứ tự:** một phép kết hợp có thể chạy được nhưng vẫn tạo kết quả sai khi kết quả phụ thuộc encounter order.
- **Giữ tham chiếu `Downstream` hoặc trạng thái để dùng về sau:** các tham chiếu được truyền vào các hàm Gatherer chỉ nên được sử dụng trong thời gian gọi tương ứng.

## 11. Quy trình thiết kế một custom Gatherer

Trước khi viết mã, hãy trả lời lần lượt các câu hỏi sau:

1. Đầu vào của phép toán có kiểu `T` nào và đầu ra mong muốn có kiểu `R` nào?
2. Phép toán có cần nhớ dữ liệu giữa các lần nhận phần tử không? Nếu có, mô hình trạng thái `A` tối thiểu là gì?
3. Mỗi đầu vào phát ra bao nhiêu kết quả? Có cần buffer hoặc phát dữ liệu cuối trong finisher không?
4. Có điều kiện dừng sớm không? Khi downstream từ chối kết quả, integrator sẽ trả về `false` như thế nào?
5. Phép toán có thể xử lý song song đúng không? Nếu có, hãy định nghĩa combiner và kiểm tra kết quả với dữ liệu được chia thành nhiều phân vùng. Nếu không, dùng `ofSequential`.
6. JDK đã có Gatherer dựng sẵn đáp ứng yêu cầu chưa?

Mô hình `T → A → R` giúp xác định rõ dữ liệu đi vào, dữ liệu được giữ lại và dữ liệu được phát ra. Khi kết hợp đúng initializer, integrator, combiner và finisher, Gatherer trở thành một bước trung gian có thể tái sử dụng, ghép nối và kiểm soát hành vi xử lý trong Stream pipeline.

## Tài liệu tham khảo

- [Gatherer — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Gatherer.html)
- [Gatherer.Integrator — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Gatherer.Integrator.html)
- [Gatherer.Downstream — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Gatherer.Downstream.html)
- [Stream.gather — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Stream.html#gather(java.util.stream.Gatherer))
- [Gatherers — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Gatherers.html)
- [JEP 485: Stream Gatherers](https://openjdk.org/jeps/485)
- [Stream Gatherers — Java SE 23 Documentation (preview)](https://docs.oracle.com/en/java/javase/23/core/stream-gatherers.html)
