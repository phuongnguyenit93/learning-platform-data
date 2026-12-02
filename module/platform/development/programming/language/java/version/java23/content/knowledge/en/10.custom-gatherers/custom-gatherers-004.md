# `Downstream.push`, tín hiệu từ chối và dừng sớm

Khi viết một `Gatherer` tùy biến, `Downstream.push(...)` gửi kết quả tới bước tiếp theo trong Stream pipeline và trả về một tín hiệu quan trọng: bước tiếp theo còn nhận thêm phần tử hay không. Integrator phải chuyển tín hiệu này thành quyết định có tiếp tục đọc phần tử đầu vào hay dừng.

Stream Gatherers là API ổn định từ Java 24 theo JEP 485. Java 22 (JEP 461) và Java 23 (JEP 473) chỉ là hai giai đoạn preview trước khi API được hoàn thiện. Trên JDK 24 trở lên, dùng `Stream.gather(...)`, `Gatherer` và `Gatherer.Downstream` như API Java chuẩn, không bật `--enable-preview`.

## 1. Hai tín hiệu boolean có ý nghĩa khác nhau

Một integrator có dạng tổng quát:

```java
boolean integrate(
    A state,
    T element,
    Gatherer.Downstream<? super R> downstream
)
```

Nó có thể xử lý phần tử đầu vào, cập nhật state và gửi không, một hoặc nhiều kết quả qua `downstream.push(...)`. Có hai giá trị boolean cần phân biệt:

| Tín hiệu | Ai trả về? | Ý nghĩa |
| --- | --- | --- |
| `downstream.push(result)` | Downstream | `true` nếu bước tiếp theo còn có thể nhận thêm kết quả; `false` nếu không còn nhận thêm. |
| Kết quả của `integrate(...)` | Integrator | `true` nếu Gatherer muốn xử lý phần tử đầu vào tiếp theo; `false` nếu Gatherer muốn dừng nhận đầu vào. |

Hai tín hiệu liên quan nhưng không đồng nhất. Downstream có thể từ chối kết quả, khiến Gatherer phải dừng đọc đầu vào. Ngoài ra, chính Gatherer cũng có thể quyết định dừng vì đã gặp điều kiện nghiệp vụ, ngay cả khi downstream vẫn sẵn sàng nhận thêm kết quả.

## 2. Hợp đồng của `Downstream.push(...)`

`push(element)` cố gắng chuyển phần tử tới bước tiếp theo trong pipeline:

- Trả về `true` khi downstream còn nhận thêm phần tử.
- Trả về `false` khi downstream không nhận thêm phần tử nào nữa.
- Sau khi một lần gọi trả về `false`, các lần gọi tiếp theo trên cùng downstream cũng sẽ trả về `false`.

Một số bước phía sau có thể dừng sớm, chẳng hạn `limit(...)` đã nhận đủ phần tử hoặc terminal operation như `findFirst()` đã có kết quả. Khi đó downstream từ chối phần tử tiếp theo và Gatherer cần truyền tín hiệu dừng ngược về phía nguồn.

Với phép biến đổi một đầu vào thành một đầu ra, cách viết đúng thường là trả thẳng kết quả của `push`:

```java
Gatherer<Integer, ?, Integer> duplicateValue() {
    return Gatherer.of(
        (Void unused, Integer element,
         Gatherer.Downstream<? super Integer> downstream) ->
            downstream.push(element * 2)
    );
}
```

Nếu `push` trả về `false`, integrator cũng trả về `false`. Stream implementation sẽ không chuyển thêm phần tử nguồn tới integrator đó.

## 3. Ví dụ: phát phần tử cuối cùng rồi dừng theo điều kiện riêng

Giả sử muốn phát các số từ đầu stream cho đến hết phần tử đầu tiên lớn hơn hoặc bằng một ngưỡng. Phần tử chạm ngưỡng vẫn được phát ra; sau đó Gatherer dừng.

```java
import java.util.List;
import java.util.stream.Gatherer;
import java.util.stream.Stream;

static Gatherer<Integer, ?, Integer> throughInclusive(int stopAt) {
    return Gatherer.of(
        (Void unused, Integer element,
         Gatherer.Downstream<? super Integer> downstream) -> {

            // Trước hết gửi phần tử hiện tại xuống downstream.
            boolean downstreamAcceptsMore = downstream.push(element);

            // Dừng nếu downstream từ chối hoặc Gatherer đã chạm ngưỡng.
            return downstreamAcceptsMore && element < stopAt;
        }
    );
}

List<Integer> result = Stream.of(1, 2, 3, 4, 5, 6)
    .gather(throughInclusive(4))
    .toList();

System.out.println(result); // [1, 2, 3, 4]
```

Ở phần tử `4`, `push(4)` vẫn trả về `true` vì downstream còn nhận kết quả. Tuy nhiên, điều kiện `element < stopAt` là `false`, nên integrator trả về `false` và không đọc `5`, `6` nữa. Đây là quyết định dừng của chính Gatherer.

Nếu downstream từ chối sớm hơn, ví dụ pipeline phía sau có `.limit(2)`, `push` trả về `false`; biểu thức `&&` khiến integrator trả về `false` ngay cả khi ngưỡng riêng chưa đạt.

## 4. Truyền tín hiệu từ `.limit(...)` ngược về nguồn

Ví dụ sau cho thấy Gatherer dừng đọc nguồn ngay khi downstream đã nhận đủ hai phần tử:

```java
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.stream.Stream;

AtomicInteger visited = new AtomicInteger();

List<Integer> firstTwo = Stream.iterate(1, n -> n + 1)
    .peek(ignored -> visited.incrementAndGet())
    .gather(throughInclusive(100))
    .limit(2)
    .toList();

System.out.println(firstTwo);       // [1, 2]
System.out.println(visited.get());  // 2
```

`limit(2)` nhận hai kết quả. Khi Gatherer cố gửi kết quả thứ hai, downstream báo rằng không cần thêm phần tử. Integrator trả về `false`, vì vậy nguồn vô hạn không tiếp tục sinh phần tử thứ ba. `peek` ở đây chỉ dùng để quan sát số phần tử nguồn đã đi qua trong ví dụ; không nên dựa vào side effect của `peek` cho logic nghiệp vụ.

## 5. Lỗi thường gặp: bỏ qua kết quả của `push`

Đoạn mã sau sai về cách phối hợp với downstream:

```java
Gatherer<Integer, ?, Integer> ignoresRejection() {
    return Gatherer.of(
        (Void unused, Integer element,
         Gatherer.Downstream<? super Integer> downstream) -> {
            downstream.push(element); // Bỏ qua false
            return true;               // Vẫn yêu cầu đọc đầu vào tiếp
        }
    );
}
```

Nếu pipeline phía sau đã gọi `.limit(2)`, những lần `push` tiếp theo đều bị từ chối. Nhưng integrator luôn trả về `true`, nên Gatherer vẫn tiếp tục tiêu thụ đầu vào và thực hiện công việc không còn tạo ra kết quả hữu ích. Với nguồn vô hạn, pipeline có thể không kết thúc.

Hãy truyền trực tiếp tín hiệu khi mỗi đầu vào tạo một đầu ra:

```java
return downstream.push(element);
```

Nếu có điều kiện dừng riêng sau khi phát phần tử hiện tại:

```java
boolean accepted = downstream.push(element);
return accepted && !shouldStop(element);
```

Khi một integrator phát nhiều kết quả cho một đầu vào, phải ngừng vòng lặp ngay khi một lần `push` trả về `false`:

```java
for (Integer output : outputs) {
    if (!downstream.push(output)) {
        return false;
    }
}
return true;
```

## 6. Khi không phát kết quả, vẫn có thể tiếp tục

Không phải mỗi đầu vào đều tạo ra đầu ra. Với một Gatherer lọc phần tử, nếu phần tử hiện tại không thỏa điều kiện thì chưa có lý do dừng stream:

```java
static Gatherer<Integer, ?, Integer> positiveOnly() {
    return Gatherer.of(
        (Void unused, Integer element,
         Gatherer.Downstream<? super Integer> downstream) -> {
            if (element <= 0) {
                // Không phát kết quả, nhưng đầu vào tiếp theo vẫn có thể phù hợp.
                return true;
            }

            return downstream.push(element);
        }
    );
}
```

Quy tắc là: nếu không gọi `push`, integrator tự quyết định có muốn xử lý đầu vào kế tiếp hay không. Nếu có gọi `push`, cần xét giá trị trả về của nó và thường phải truyền `false` lên upstream khi downstream từ chối.

## 7. `isRejecting()` dùng để làm gì?

`downstream.isRejecting()` cho biết downstream **được biết là** không còn muốn nhận phần tử. Đây là thông tin best-effort:

- Nếu trả về `true`, downstream đã được biết là đang từ chối; trạng thái này không quay lại `false` trên cùng instance.
- Nếu trả về `false`, điều đó không bảo đảm lần `push` tiếp theo sẽ thành công. Cài đặt mặc định của phương thức trả về `false`, kể cả khi nó không biết downstream có chấp nhận thêm hay không.
- Kết quả của `push` mới là tín hiệu trực tiếp cho lần phát phần tử hiện tại. Luôn xử lý giá trị trả về của `push`.

Trong integrator, cách đơn giản và chính xác là truyền kết quả `push` về upstream. Nếu integrator đã làm đúng điều này, nó sẽ không được gọi lại sau khi downstream từ chối; vì vậy kiểm tra `isRejecting()` ở đầu mỗi lần tích hợp thường không cần thiết.

`isRejecting()` hữu ích hơn trong finisher. Finisher có thể chạy sau khi integrator đã kết thúc, kể cả khi integrator trả về `false`. Nếu downstream đã từ chối trong lúc tích hợp, finisher có thể bỏ qua phép tính tốn kém hoặc không tạo thêm kết quả.

## 8. Ví dụ: finisher kiểm tra downstream trước khi phát tổng kết

Gatherer dưới đây phát tổng lũy kế sau mỗi đầu vào, sau đó phát tổng cuối cùng trong finisher:

```java
import java.util.stream.Gatherer;
import java.util.stream.Stream;

static Gatherer<Integer, long[], Long> runningValuesAndFinalSum() {
    return Gatherer.ofSequential(
        () -> new long[1],
        Gatherer.Integrator.of(
            (long[] sum, Integer element,
             Gatherer.Downstream<? super Long> downstream) -> {
                sum[0] += element;
                return downstream.push(sum[0]);
            }
        ),
        (long[] sum, Gatherer.Downstream<? super Long> downstream) -> {
            // Tránh phát tổng cuối và làm thêm việc khi downstream đã dừng.
            if (!downstream.isRejecting()) {
                downstream.push(sum[0]);
            }
        }
    );
}

System.out.println(
    Stream.of(1, 2, 3)
        .gather(runningValuesAndFinalSum())
        .toList()
); // [1, 3, 6, 6]

System.out.println(
    Stream.of(1, 2, 3, 4)
        .gather(runningValuesAndFinalSum())
        .limit(2)
        .toList()
); // [1, 3]
```

Ở pipeline thứ hai, lần `push` thứ hai bị downstream từ chối vì `limit(2)` đã đủ phần tử. Integrator trả về `false`; sau đó finisher vẫn được gọi. `isRejecting()` cho biết downstream đã từ chối nên finisher bỏ qua việc phát tổng cuối cùng.

Nếu finisher phát nhiều phần tử, hãy kiểm tra kết quả của từng lần `push` và dừng vòng lặp khi nhận `false`. `isRejecting()` có thể giúp bỏ qua bước chuẩn bị tốn kém trước vòng lặp, nhưng không thay thế việc kiểm tra từng lần `push`.

## 9. Chọn đúng loại Integrator

`Gatherer.Integrator.of(...)` dùng cho integrator có thể trả về `false` để dừng sớm. `Gatherer.Integrator.ofGreedy(...)` đánh dấu một integrator sẽ tiêu thụ toàn bộ đầu vào; loại greedy chỉ có thể truyền tiếp tín hiệu rằng downstream không muốn thêm kết quả.

Vì vậy:

- Dùng `Integrator.of(...)` nếu Gatherer có điều kiện dừng riêng, như ví dụ dừng khi gặp ngưỡng.
- Dùng `Integrator.ofGreedy(...)` nếu integrator chắc chắn không tự dừng sớm và chỉ cần truyền tín hiệu từ downstream.
- Không đánh dấu greedy cho một integrator có thể trả về `false` theo điều kiện nghiệp vụ.

## 10. Checklist khi viết Gatherer

- [ ] Mỗi lần gọi `downstream.push(...)` đều được xử lý kết quả trả về.
- [ ] Khi `push` trả về `false`, integrator trả về `false` và không cố phát thêm kết quả.
- [ ] Khi Gatherer đạt điều kiện dừng riêng, integrator trả về `false` dù lần `push` gần nhất có thể trả về `true`.
- [ ] Khi không phát kết quả cho đầu vào hiện tại, chỉ trả về `true` nếu vẫn cần xem đầu vào tiếp theo.
- [ ] Finisher kiểm tra `isRejecting()` trước công việc tốn kém có thể không còn cần thiết.
- [ ] Vòng lặp phát nhiều kết quả trong finisher dừng khi `push` trả về `false`.
- [ ] Chỉ dùng `Integrator.ofGreedy(...)` khi integrator không có điều kiện dừng riêng.
- [ ] Chỉ thêm combiner khi có thể kết hợp state đúng ngữ nghĩa; nếu không, dùng gatherer tuần tự.

## Trạng thái và tài liệu tham khảo

Stream Gatherers được hoàn thiện trong Java 24 theo JEP 485. Trên JDK 24 trở lên, ví dụ trong bài không cần cờ preview. JEP 461 (Java 22) và JEP 473 (Java 23) chỉ có ý nghĩa khi đọc hoặc duy trì mã preview cũ.

- [JEP 485 – Stream Gatherers](https://openjdk.org/jeps/485): phiên bản chính thức từ Java 24.
- [Oracle JDK 24 Release Notes – Stream Gatherers](https://www.oracle.com/java/technologies/javase/24-relnote-issues.html): xác nhận Stream Gatherers được đưa vào thư viện Java 24.
- [Java SE 27 API – Gatherer.Downstream](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherer.Downstream.html): hợp đồng của `push` và `isRejecting`.
- [Java SE 27 API – Gatherer.Integrator](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherer.Integrator.html): ý nghĩa giá trị boolean của integrator và `ofGreedy`.
- [Java SE 27 API – Gatherer](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherer.html): vòng đời initializer, integrator, combiner, finisher và quy tắc short-circuit.
- [Dev.java – The Gatherer API](https://dev.java/learn/api/streams/gatherers/): cách truyền tín hiệu từ downstream, xử lý từ chối và dùng `isRejecting()` trong finisher.
