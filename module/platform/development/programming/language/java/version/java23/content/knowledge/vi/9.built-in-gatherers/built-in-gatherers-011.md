# Luồng rỗng, nhóm cuối và thao tác kết thúc sớm

Khi dùng `Stream.gather()`, kết quả không chỉ phụ thuộc vào phần tử đầu vào mà còn phụ thuộc vào cách Gatherer giữ trạng thái và thời điểm nó phát kết quả. Ba tình huống cần kiểm tra kỹ là nguồn không có phần tử, nguồn kết thúc khi nhóm cuối chưa đủ kích thước, và pipeline dừng trước khi đọc hết nguồn.

Các tình huống này xuất hiện thường xuyên khi chia dữ liệu thành batch, tính tổng lũy kế, tìm phần tử đầu tiên thỏa điều kiện hoặc xử lý nguồn vô hạn. Nếu không hiểu hành vi kết thúc của Gatherer, chương trình có thể bỏ sót nhóm cuối, chờ mãi một kết quả chưa được phát ra hoặc giả định sai số phần tử đã được tiêu thụ.

Trong Java 23, Stream Gatherers còn ở trạng thái Preview lần thứ hai theo JEP 473. Từ Java 24, JEP 485 chuẩn hóa `Stream.gather()`, `Gatherer` và các triển khai trong `Gatherers`. Các quy tắc và ví dụ dưới đây dùng API ổn định có trong JDK hiện đại.

## 1. Điều gì xảy ra khi nguồn Stream rỗng?

Một Gatherer có thể phát kết quả ngay khi nhận phần tử, giữ phần tử để chờ thêm dữ liệu, hoặc chỉ phát kết quả trong `finisher()` khi upstream kết thúc. Vì vậy, nguồn rỗng không có nghĩa mọi Gatherer đều trả về cùng một kết quả.

| Gatherer | Kết quả khi nguồn rỗng | Lý do |
| --- | --- | --- |
| `windowFixed(size)` | Stream rỗng | Không có phần tử để tạo cửa sổ |
| `windowSliding(size)` | Stream rỗng | Không có phần tử để tạo cửa sổ |
| `scan(initial, scanner)` | Stream rỗng | Không có phần tử đầu vào để tạo giá trị prefix |
| `fold(initial, folder)` | Một phần tử là giá trị ban đầu | Finisher phát trạng thái tích lũy cuối cùng |
| `mapConcurrent(max, mapper)` | Stream rỗng | Mapper không được gọi vì không có phần tử đầu vào |

Ví dụ:

```java
import java.util.List;
import java.util.stream.Gatherers;
import java.util.stream.Stream;

List<List<Integer>> fixed = Stream.<Integer>empty()
        .gather(Gatherers.windowFixed(3))
        .toList();

List<Integer> scanned = Stream.<Integer>empty()
        .gather(Gatherers.scan(() -> 0, Integer::sum))
        .toList();

List<Integer> folded = Stream.<Integer>empty()
        .gather(Gatherers.fold(() -> 0, Integer::sum))
        .toList();

System.out.println(fixed);   // []
System.out.println(scanned); // []
System.out.println(folded);  // [0]
```

Điểm dễ nhầm nhất là `scan()` và `fold()`. Cả hai đều nhận một giá trị khởi tạo, nhưng `scan()` phát giá trị mới sau mỗi phần tử đầu vào. Nó không phát giá trị khởi tạo riêng. `fold()` giữ giá trị tích lũy và chỉ phát một kết quả cuối trong giai đoạn hoàn tất, do đó nguồn rỗng vẫn cho ra giá trị ban đầu.

Nếu dùng `findFirst()` thay vì `toList()`, sự khác biệt vẫn còn:

```java
var scanResult = Stream.<Integer>empty()
        .gather(Gatherers.scan(() -> 0, Integer::sum))
        .findFirst();

var foldResult = Stream.<Integer>empty()
        .gather(Gatherers.fold(() -> 0, Integer::sum))
        .findFirst();

System.out.println(scanResult); // Optional.empty
System.out.println(foldResult); // Optional[0]
```

Các terminal operation kiểm tra điều kiện cũng có quy tắc riêng trên nguồn rỗng: `anyMatch()` trả về `false`; `allMatch()` và `noneMatch()` trả về `true`. Predicate không được gọi vì không có phần tử để kiểm tra. Đây là quy tắc logic của Stream, không phải hành vi riêng của Gatherer.

## 2. Nhóm cuối của `windowFixed()`

`Gatherers.windowFixed(size)` chia phần tử thành các nhóm liên tiếp, không chồng lấn. Mỗi cửa sổ hoàn chỉnh được phát ngay khi đủ kích thước. Khi upstream kết thúc bình thường, nếu còn phần tử chưa đủ một cửa sổ, Gatherer phát nhóm cuối với các phần tử còn lại.

Ví dụ với kích thước cửa sổ bằng 3:

```java
List<List<Integer>> batches = Stream.of(1, 2, 3, 4, 5, 6, 7, 8)
        .gather(Gatherers.windowFixed(3))
        .toList();

System.out.println(batches);
```

Kết quả:

```text
[[1, 2, 3], [4, 5, 6], [7, 8]]
```

Nhóm `[7, 8]` vẫn được phát ra dù chỉ có hai phần tử. Đây là hành vi được quy định của `windowFixed()`, không phải lỗi dữ liệu hoặc nhóm bị thiếu.

Một vài trường hợp biên:

| Đầu vào | `windowFixed(3)` |
| --- | --- |
| `[]` | `[]` |
| `[1]` | `[[1]]` |
| `[1, 2]` | `[[1, 2]]` |
| `[1, 2, 3]` | `[[1, 2, 3]]` |
| `[1, 2, 3, 4]` | `[[1, 2, 3], [4]]` |
| `[1, 2, 3, 4, 5, 6, 7]` | `[[1, 2, 3], [4, 5, 6], [7]]` |

Các danh sách cửa sổ do API trả về là `unmodifiable`. Nếu cần sửa nội dung, hãy sao chép cửa sổ sang một danh sách có thể thay đổi:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.stream.Gatherers;
import java.util.stream.Stream;

List<ArrayList<Integer>> editableBatches = Stream.of(1, 2, 3, 4, 5)
        .gather(Gatherers.windowFixed(2))
        .map(ArrayList::new)
        .toList();
```

Không nên chọn `windowSize` quá lớn nếu nguồn nhỏ hoặc kích thước nguồn không rõ. API lưu ý rằng các cửa sổ có thể được cấp phát liền kề và sớm trong quá trình đánh giá, làm tăng bộ nhớ tạm thời.

## 3. Nhóm cuối của `windowSliding()`

`Gatherers.windowSliding(size)` tạo các cửa sổ có phần tử chồng lấn. Sau khi có đủ `size` phần tử, mỗi phần tử tiếp theo tạo ra một cửa sổ mới bằng cách bỏ phần tử cũ nhất và thêm phần tử mới.

```java
List<List<Integer>> windows = Stream.of(1, 2, 3, 4, 5, 6)
        .gather(Gatherers.windowSliding(3))
        .toList();

System.out.println(windows);
```

Kết quả:

```text
[[1, 2, 3], [2, 3, 4], [3, 4, 5], [4, 5, 6]]
```

Khác với `windowFixed()`, khi nguồn có ít nhất một cửa sổ đầy đủ, `windowSliding()` chỉ phát các cửa sổ đủ kích thước. Nó không phát thêm các đuôi ngắn như `[5, 6]` hoặc `[6]` sau cửa sổ cuối cùng.

Nếu toàn bộ nguồn ngắn hơn `windowSize`, API tạo một cửa sổ duy nhất chứa tất cả phần tử hiện có. Ví dụ:

```java
List<List<Integer>> shortInput = Stream.of(10, 20)
        .gather(Gatherers.windowSliding(3))
        .toList();

System.out.println(shortInput); // [[10, 20]]
```

Quy tắc này có thể tóm tắt như sau:

- Nguồn rỗng: không có cửa sổ.
- Nguồn có ít hơn `windowSize` phần tử: một cửa sổ chứa toàn bộ nguồn.
- Nguồn có ít nhất `windowSize` phần tử: chỉ phát các cửa sổ đầy đủ, trượt từng phần tử theo encounter order.

Nếu nghiệp vụ cần cả cửa sổ cuối chưa đủ kích thước sau khi đã có cửa sổ đầy đủ, hãy chọn `windowFixed()` hoặc viết Gatherer tùy chỉnh phù hợp. Không nên giả định `windowSliding()` tự phát các đuôi ngắn.

## 4. `scan()` và `fold()` khi nguồn kết thúc

Hai Gatherer này đều có trạng thái tích lũy nhưng thời điểm phát kết quả khác nhau.

### `scan()` phát từng giá trị prefix

```java
List<Integer> totals = Stream.of(5, 3, 2, 4)
        .gather(Gatherers.scan(() -> 0, Integer::sum))
        .toList();

System.out.println(totals); // [5, 8, 10, 14]
```

Mỗi phần tử đầu vào tạo một kết quả mới. Khi nguồn kết thúc, `scan()` không cần phát thêm giá trị trong finisher. Nếu upstream kết thúc trước khi có phần tử nào, đầu ra là Stream rỗng.

### `fold()` chỉ phát kết quả cuối

```java
List<Integer> total = Stream.of(5, 3, 2, 4)
        .gather(Gatherers.fold(() -> 0, Integer::sum))
        .toList();

System.out.println(total); // [14]
```

`fold()` phát một phần tử sau khi đã tích lũy toàn bộ đầu vào. Nếu nguồn rỗng, giá trị tích lũy vẫn là giá trị do `initial` cung cấp, nên kết quả là `[0]` trong ví dụ.

Sự khác biệt này ảnh hưởng đến thao tác kết thúc sớm. `scan(...).findFirst()` có thể trả về sau phần tử đầu tiên vì một prefix đã được phát. `fold(...).findFirst()` phải chờ upstream kết thúc để Gatherer tạo kết quả cuối. Nếu upstream là Stream vô hạn, `fold()` không thể hoàn tất theo cách này.

## 5. `limit()` và terminal operation short-circuit

`gather()` là intermediate operation nên nó không tự tiêu thụ dữ liệu khi được khai báo. Các bước downstream có thể yêu cầu ít kết quả hơn toàn bộ nguồn.

Một số thao tác short-circuit thường gặp:

| Thao tác | Loại | Khi nào dừng |
| --- | --- | --- |
| `limit(n)` | Intermediate | Khi đã chuyển đủ `n` phần tử xuống downstream |
| `takeWhile(predicate)` | Intermediate | Khi gặp phần tử đầu tiên không thỏa predicate |
| `findFirst()` | Terminal | Khi tìm được phần tử đầu tiên theo encounter order |
| `findAny()` | Terminal | Khi tìm được một phần tử phù hợp |
| `anyMatch(predicate)` | Terminal | Khi predicate đúng với một phần tử |
| `allMatch(predicate)` | Terminal | Khi gặp phần tử đầu tiên không thỏa predicate |
| `noneMatch(predicate)` | Terminal | Khi gặp phần tử đầu tiên thỏa predicate |

Ví dụ dùng nguồn vô hạn với `windowFixed()`:

```java
List<List<Integer>> firstTwoBatches = Stream.iterate(1, n -> n + 1)
        .gather(Gatherers.windowFixed(3))
        .limit(2)
        .toList();

System.out.println(firstTwoBatches);
```

Kết quả:

```text
[[1, 2, 3], [4, 5, 6]]
```

Pipeline chỉ cần hai cửa sổ, vì vậy không phải đọc hết nguồn vô hạn. Với xử lý tuần tự, Gatherer cần nhận đủ ba phần tử cho mỗi cửa sổ trước khi có thể phát cửa sổ đó.

Với cửa sổ trượt, để nhận hai cửa sổ kích thước 3, Gatherer cần bốn phần tử đầu vào:

```java
List<List<Integer>> firstTwoWindows = Stream.iterate(1, n -> n + 1)
        .gather(Gatherers.windowSliding(3))
        .limit(2)
        .toList();

System.out.println(firstTwoWindows);
// [[1, 2, 3], [2, 3, 4]]
```

Điểm cần nhớ: `limit(2)` giới hạn số phần tử đầu ra, không có nghĩa Gatherer chỉ cần đọc hai phần tử đầu vào. Gatherer có thể cần gom hoặc đệm nhiều phần tử trước khi phát kết quả. Với pipeline song song, implementation còn có thể xử lý trước nhiều phần tử hơn do chia nguồn thành các phần; không nên dùng side effect để giả định chính xác số lần nguồn được đọc.

## 6. Short-circuit bên trong một Gatherer tùy chỉnh

Ngoài các thao tác short-circuit ở downstream, một Gatherer có thể tự dừng nhận đầu vào. `Gatherer.Integrator` trả về `boolean`:

- Trả về `true`: tiếp tục nhận phần tử đầu vào tiếp theo.
- Trả về `false`: báo rằng Gatherer không cần nhận thêm phần tử; quá trình xử lý upstream được short-circuit.

Ví dụ Gatherer chỉ phát phần tử đầu tiên đạt ngưỡng rồi dừng:

```java
import java.util.List;
import java.util.stream.Gatherer;
import java.util.stream.Stream;

class Demo {
    static Gatherer<Integer, ?, Integer> firstAtLeast(int threshold) {
        return Gatherer.of((Void state, Integer value,
                            Gatherer.Downstream<? super Integer> downstream) -> {
            if (value >= threshold) {
                downstream.push(value);
                return false; // Không yêu cầu thêm phần tử đầu vào.
            }
            return true;
        });
    }

    public static void main(String[] args) {
        List<Integer> result = Stream.iterate(1, n -> n + 1)
                .gather(firstAtLeast(5))
                .toList();

        System.out.println(result); // [5]
    }
}
```

Khi gặp `5`, integrator đẩy giá trị xuống downstream rồi trả về `false`. Nguồn vô hạn không cần tiếp tục tạo `6`, `7` và các phần tử sau đó.

Nếu Gatherer chỉ chuyển một phần tử xuống downstream và không có điều kiện dừng riêng, hãy truyền tiếp kết quả của `downstream.push()`:

```java
return downstream.push(value);
```

`push()` trả về `false` khi downstream không nhận thêm phần tử. Trả lại giá trị này giúp Gatherer ngừng nhận đầu vào khi các bước phía sau đã đủ kết quả. `Downstream.isRejecting()` cũng có thể kiểm tra trạng thái từ chối, nhưng đây là thông tin best-effort; không nên dùng nó làm cơ chế đồng bộ hoặc kiểm soát trạng thái nghiệp vụ.

Một integrator được khai báo là `Gatherer.Integrator.Greedy` cam kết tiêu thụ toàn bộ đầu vào và không chủ động short-circuit. Chỉ dùng loại này khi logic thực sự không cần dừng sớm. Nếu cần điều kiện dừng, dùng `Gatherer.Integrator` thông thường.

## 7. Finisher và dữ liệu còn đệm

`finisher()` là nơi Gatherer thực hiện hành động cuối khi upstream kết thúc. Nó thường được dùng để phát phần dữ liệu còn đệm mà integrator chưa phát được thành kết quả hoàn chỉnh.

Ví dụ về một Gatherer tự gom nhóm có thể giữ các phần tử trong state, phát nhóm đầy đủ ngay khi đạt kích thước và phát phần còn lại trong finisher. `windowFixed()` cung cấp sẵn hành vi này nên không cần tự viết lại nếu chỉ cần batch cố định.

Điều quan trọng là phân biệt hai kiểu kết thúc:

- **Upstream kết thúc bình thường:** Gatherer có cơ hội hoàn tất state và phát nhóm cuối theo hợp đồng của nó. Đây là lúc `windowFixed()` phát cửa sổ cuối chưa đủ kích thước.
- **Downstream không cần thêm kết quả:** thao tác như `limit()` hoặc `findFirst()` có thể khiến downstream từ chối phần tử tiếp theo. `Downstream.push()` có thể trả về `false`; Gatherer không nên giả định còn có thể phát thêm dữ liệu đệm.

Vì vậy, không nên dựa vào việc luôn nhận được nhóm cuối chưa đủ kích thước khi pipeline đã dừng sớm. Nếu nghiệp vụ cần bảo đảm xử lý hết và flush dữ liệu cuối, hãy dùng terminal operation tiêu thụ toàn bộ nguồn hoặc thiết kế quy trình hoàn tất riêng.

## 8. Chọn đúng hành vi cho từng trường hợp

| Nhu cầu | Lựa chọn |
| --- | --- |
| Nguồn rỗng không tạo nhóm | `windowFixed()` hoặc `windowSliding()` |
| Nhóm cố định cuối vẫn được giữ dù chưa đủ kích thước | `windowFixed()` |
| Chỉ muốn các cửa sổ trượt đầy đủ khi nguồn đủ dài | `windowSliding()` |
| Nguồn ngắn hơn kích thước cửa sổ vẫn tạo một nhóm chứa toàn bộ nguồn | `windowSliding()` |
| Cần giá trị tích lũy sau từng phần tử | `scan()` |
| Cần một kết quả cuối, kể cả khi nguồn rỗng | `fold()` |
| Cần lấy một số kết quả đầu tiên từ nguồn vô hạn | `limit()` sau Gatherer phù hợp |
| Cần dừng upstream khi gặp điều kiện trong chính Gatherer | Integrator trả về `false` |
| Cần phát phần dữ liệu còn đệm khi nguồn kết thúc bình thường | Cài đặt `finisher()` hoặc dùng Gatherer có sẵn phù hợp |

Trước khi dùng `limit()` hoặc `findFirst()`, hãy hỏi Gatherer cần bao nhiêu đầu vào để tạo một đầu ra. `scan()` có thể phát sau mỗi phần tử; `windowFixed(5)` phải gom năm phần tử cho một cửa sổ đầy đủ; `fold()` chờ đến khi upstream kết thúc. Cùng một thao tác short-circuit ở downstream vì vậy có thể tạo ra lượng công việc upstream khác nhau.

## 9. Trạng thái theo phiên bản Java

| Phiên bản | JEP | Trạng thái |
| --- | --- | --- |
| Java 22 | JEP 461 | Preview lần đầu của Stream Gatherers |
| Java 23 | JEP 473 | Preview lần thứ hai |
| Java 24 | JEP 485 | Chính thức, không cần bật preview |
| Java 25 trở lên | — | Tiếp tục là API ổn định |

Nếu cần thử nghiệm trên JDK 23, phải bật preview khi biên dịch và chạy. Với JDK 24 trở lên, sử dụng API trực tiếp mà không cần `--enable-preview`.

## Tài liệu tham khảo

- [JEP 473: Stream Gatherers (Second Preview)](https://openjdk.org/jeps/473) — trạng thái preview trong Java 23.
- [JEP 485: Stream Gatherers](https://openjdk.org/jeps/485) — tính năng được chuẩn hóa trong Java 24.
- [Gatherers (Java SE 26 API)](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Gatherers.html) — hành vi chính thức của cửa sổ cố định, cửa sổ trượt, `scan`, `fold` và `mapConcurrent`.
- [Gatherer (Java SE 26 API)](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Gatherer.html) — hợp đồng của initializer, integrator, combiner, finisher và short-circuit.
- [Gatherer.Downstream (Java SE 26 API)](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Gatherer.Downstream.html) — ý nghĩa của `push()` và `isRejecting()`.
- [Stream (Java SE 26 API)](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Stream.html) — tính lười, intermediate operation và terminal operation short-circuit.
