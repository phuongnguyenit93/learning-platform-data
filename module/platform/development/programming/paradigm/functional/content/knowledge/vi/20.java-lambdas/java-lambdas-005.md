# Đối tượng được nắm giữ vẫn có thể thay đổi dù tham chiếu không được gán lại

## 1. Tình huống mở đầu: lambda không đổi “biến” nhưng vẫn thấy dữ liệu đổi

Trong Java, một biểu thức lambda có thể sử dụng biến cục bộ ở phạm vi bên ngoài nếu biến đó là **`final` hoặc effectively final**. Người học đôi khi diễn giải nhầm thành: “Dữ liệu mà lambda dùng sẽ không thể thay đổi”.

Xét ví dụ Java 17:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Supplier;

public class CaptureDemo {
    public static void main(String[] args) {
        final List<String> names = new ArrayList<>();
        names.add("An");

        Supplier<Integer> count = () -> names.size();

        System.out.println(count.get()); // 1

        names.add("Binh");

        System.out.println(count.get()); // 2
    }
}
```

Biến cục bộ `names` được khai báo `final`, nên không được **gán lại tham chiếu** sang một danh sách khác. Nhưng đối tượng `ArrayList` mà nó trỏ tới vẫn có thể thay đổi bằng `add`, `remove` hoặc `set`. Lambda `count` nhìn thấy **cùng danh sách**, và khi được gọi lần thứ hai thì kích thước đã khác.

Đây không phải lỗi trình biên dịch, cũng không mâu thuẫn với quy tắc capture của Java. Quy tắc đó bảo vệ **ràng buộc của biến cục bộ**, không tự bảo vệ **toàn bộ trạng thái của đối tượng trong heap**.

Bài học thuộc chương **Lambda trong Java** của module **FUNCTIONAL_PROGRAMMING**. Ta sẽ dùng chính khác biệt này để hiểu capture, hiệu ứng, bất biến dữ liệu, tư duy hàm thuần, xử lý Stream, đồng thời phân tích hệ quả khi callback chạy muộn hoặc chạy đa luồng.

### Kết quả cần đạt

Sau bài này, bạn có thể:

1. Phân biệt **tham chiếu không được gán lại** và **đối tượng không được sửa**.
2. Giải thích điều kiện `final` / `effectively final` khi lambda dùng biến cục bộ.
3. Dự đoán lambda sẽ thấy **giá trị đã chụp lại** hay **trạng thái mới của đối tượng**.
4. Nhận diện tác dụng phụ do sửa đối tượng bị nắm giữ, các rủi ro aliasing và race condition.
5. Sử dụng snapshot, kiểu bất biến và các phép toán của Stream để giữ logic dễ suy luận.
6. Chọn đúng ranh giới giữa **giao diện thuần** và **trạng thái có chủ đích**.

## 2. Hai câu hỏi khác nhau: tham chiếu nào và đối tượng nào?

Với một biến kiểu tham chiếu trong Java, ta cần phân biệt:

- **Biến tham chiếu** (*reference variable*): giữ một tham chiếu để truy cập đối tượng.
- **Đối tượng** (*object*): có thể chứa các trường và cấu trúc dữ liệu riêng, có thể sửa hoặc không tùy thiết kế.

```text
Biến names                     Đối tượng ở heap
┌────────────────┐             ┌──────────────────────────┐
│ final reference│ ──────────> │ ArrayList                 │
│ names          │             │ ["An"]                    │
└────────────────┘             └──────────────────────────┘
           │                                  │
           │ không được trỏ chỗ khác         │ add("Binh") vẫn hợp lệ
           ▼                                  ▼
     không gán lại                       ["An", "Binh"]
```

Hai phép toán có ý nghĩa khác nhau:

```java
final List<String> names = new ArrayList<>();

names.add("An");                    // Hợp lệ: sửa trạng thái danh sách.
// names = new ArrayList<>();      // Lỗi biên dịch: gán lại biến final.
```

Nếu đối tượng là kiểu **bất biến** (*immutable*), ví dụ `String`, các thao tác như `concat` trả giá trị mới thay vì sửa chuỗi cũ. Nhưng `final` tự nó không làm mọi loại đối tượng trở thành bất biến:

```java
final String text = "a";
String extended = text.concat("b"); // text vẫn là "a".

final StringBuilder builder = new StringBuilder("a");
builder.append("b");                 // builder bây giờ chứa "ab".
```

**Điểm cốt lõi:** `final` trên một biến tham chiếu nói rằng **biến không được gán lại**; tính bất biến của đối tượng phải được bảo đảm bằng **kiểu, API, quyền sở hữu hoặc thiết kế runtime**.

## 3. Quy tắc Java: biến cục bộ được capture phải effectively final

### 3.1. `final` và `effectively final`

Một biến cục bộ được gọi là **effectively final** nếu nó không được khai báo `final` nhưng được sử dụng theo cách đáp ứng các điều kiện gán của biến `final`: sau khi đã có giá trị thích hợp, biến không bị gán lại hoặc thay đổi bằng `++`/`--`.

```java
import java.util.function.IntSupplier;

public class FinalCapture {
    public static void main(String[] args) {
        int base = 10;              // Không ghi từ khóa final.
        IntSupplier sum = () -> base + 5;

        System.out.println(sum.getAsInt()); // 15

        // base = 20;  // Nếu thêm dòng này, base không còn
                       // effectively final; lambda không biên dịch.
    }
}
```

Ở thời điểm compile, Java kiểm tra việc biến được capture có được gán lại trong phạm vi liên quan hay không; điều này **không phụ thuộc vào việc dòng gán lại có chạy trước hoặc sau khi gọi lambda**.

```java
int multiplier = 2;
java.util.function.IntUnaryOperator f = n -> n * multiplier;

// multiplier++; // Không hợp lệ nếu lambda còn capture multiplier.
```

Một biến cục bộ **không cần viết từ khóa `final`** nếu thực tế không bị gán lại. Trong mã đọc được, viết `final` khi nó tăng độ rõ về ý định; đừng xem `final` là một yêu cầu cú pháp bắt buộc cho tất cả lambda.

### 3.2. Tại sao Java đặt giới hạn này?

Biến cục bộ của phương thức thuộc phạm vi thực thi phương thức, còn lambda có thể **được giữ và thực thi sau khi phương thức tạo ra nó đã kết thúc**.

```java
import java.util.function.IntSupplier;

static IntSupplier createSupplier(int input) {
    int local = input * 2;
    return () -> local + 1;
}

// Supplier có thể được gọi sau khi createSupplier đã return.
```

Java cho phép lambda giữ **giá trị mà nó cần từ biến cục bộ**, thay vì cho lambda ghi lại biến stack cục bộ như một ô có thể thay đổi. Với biến kiểu nguyên thủy, đó là giá trị nguyên thủy; với biến kiểu tham chiếu, đó là **giá trị tham chiếu tới một đối tượng**.

Hạn chế effectively final giúp loại bỏ sự nhập nhằng về việc “lambda có sửa lại biến cục bộ của phương thức ban đầu không”, đồng thời tránh một số vấn đề về vòng đời và cách chia sẻ biến. Tuy vậy, nó **không giải quyết** các vấn đề về trạng thái mutable bên trong đối tượng được tham chiếu.

### 3.3. Gán một lần rồi capture

Một biến không có bộ khởi tạo vẫn có thể được gán đúng một lần theo các nhánh hợp lệ, rồi được capture:

```java
import java.util.function.Supplier;

static Supplier<String> selectName(boolean premium) {
    String selected;

    if (premium) {
        selected = "premium";
    } else {
        selected = "standard";
    }

    return () -> selected;
}
```

Đây là ví dụ về biến được **gán trước khi sử dụng** và effectively final. Không được gán lại `selected` sau đó, nếu muốn capture bằng lambda.

## 4. Đối tượng bị capture có thể thay đổi sau khi lambda được tạo

Giả sử:

```java
import java.util.function.IntSupplier;

final class MutableBox {
    int value;

    MutableBox(int value) {
        this.value = value;
    }
}

public class CaptureObject {
    public static void main(String[] args) {
        final MutableBox box = new MutableBox(10);
        IntSupplier readValue = () -> box.value;

        System.out.println(readValue.getAsInt()); // 10

        box.value = 20;

        System.out.println(readValue.getAsInt()); // 20
    }
}
```

Hãy giải thích đúng cơ chế:

1. Lambda tham chiếu tới `box`, một biến cục bộ `final`.
2. Giá trị được capture là **tham chiếu tới MutableBox**, không phải bản sao sâu của đối tượng.
3. Trường `box.value` được đọc **khi lambda thực thi**.
4. Phép `box.value = 20` sửa trạng thái của cùng đối tượng.
5. Vì vậy hai lần gọi lambda quan sát hai giá trị khác nhau.

Không có phép gán lại `box`. Quy tắc effectively final vẫn được giữ nguyên.

### 4.1. Nếu muốn capture một giá trị cố định?

Lấy snapshot của dữ liệu cần dùng trước khi tạo lambda:

```java
final MutableBox box = new MutableBox(10);

final int frozenValue = box.value;

IntSupplier liveReader = () -> box.value;
IntSupplier snapshotReader = () -> frozenValue;

box.value = 20;

System.out.println(liveReader.getAsInt());     // 20
System.out.println(snapshotReader.getAsInt()); // 10
```

Hai supplier dùng **hai loại dữ liệu khác nhau**:

| Lambda | Nắm giữ gì? | Giá trị sau khi `box.value` đổi |
| --- | --- | --- |
| `() -> box.value` | Tham chiếu tới đối tượng mutable | Đọc trạng thái hiện tại tại thời điểm gọi |
| `() -> frozenValue` | Giá trị `int` đã được sao chép | Vẫn là 10 |

Đây là điểm đặc biệt quan trọng với callback chạy muộn, chạy bất đồng bộ hoặc được lưu vào một hệ thống sự kiện.

## 5. Lambda có phải “capture tham chiếu” hay “capture đối tượng”?

Diễn đạt chính xác ở cấp ngữ nghĩa Java là: **biến cục bộ kiểu tham chiếu được capture thông qua giá trị tham chiếu của nó**. Nói cách khác, Java **không tự clone đối tượng**.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Supplier;

List<String> source = new ArrayList<>(List.of("A"));

Supplier<List<String>> getSameList = () -> source;
Supplier<Integer> getSize = () -> source.size();

source.add("B");

System.out.println(getSize.get());     // 2
System.out.println(getSameList.get()); // [A, B]
```

`getSameList` trả chính danh sách bị capture. Bên nhận còn có thể thay đổi danh sách đó:

```java
getSameList.get().add("C");
System.out.println(source); // [A, B, C]
```

Đây là một **rò rỉ tham chiếu mutable qua giao diện**. Nếu mục tiêu là một hàm thuần trả dữ liệu không thay đổi, nên tránh trả trực tiếp đối tượng mutable mà code khác đang sở hữu.

### 5.1. Tham chiếu không được gán lại khác snapshot của dữ liệu

Với danh sách:

```java
final List<String> source =
    new ArrayList<>(List.of("A", "B"));

final List<String> snapshot = List.copyOf(source);

Supplier<List<String>> live = () -> source;
Supplier<List<String>> fixed = () -> snapshot;

source.add("C");

System.out.println(live.get());  // [A, B, C]
System.out.println(fixed.get()); // [A, B]
```

`List.copyOf` tạo một danh sách **không cho sửa cấu trúc** từ các phần tử hiện có, và không thay đổi theo việc thêm/xóa phần tử ở danh sách `source` sau đó. Ví dụ giả định các phần tử không null; `List.copyOf` không cho phép phần tử null.

Tuy nhiên, snapshot này là **shallow**: nếu các phần tử bên trong là object mutable, object đó vẫn có thể bị sửa từ nơi khác. Ta sẽ phân tích kỹ ở phần sau.

## 6. `final` trên trường (field) cũng không đóng băng đối tượng

Quy tắc effectively final dành cho **biến cục bộ/parameter được nắm giữ** không có nghĩa field của đối tượng không thể thay đổi. Một field `final` trỏ tới danh sách mutable vẫn cho phép chỉnh sửa danh sách:

```java
import java.util.ArrayList;
import java.util.List;

final class EventBuffer {
    private final List<String> events = new ArrayList<>();

    void append(String event) {
        events.add(event);
    }

    int size() {
        return events.size();
    }
}

EventBuffer buffer = new EventBuffer();
buffer.append("created");
buffer.append("paid");

System.out.println(buffer.size()); // 2
```

Field `events` không được gán sang List khác sau khởi tạo; **các phần tử trong List vẫn thay đổi**.

Điều này tác động trực tiếp tới lambda:

```java
import java.util.function.IntSupplier;

final class EventCounter {
    private final List<String> events = new ArrayList<>();

    IntSupplier createCounter() {
        return () -> events.size();
    }

    void append(String event) {
        events.add(event);
    }
}
```

Supplier trả bởi `createCounter` sẽ thấy kích thước thay đổi khi `append` thêm phần tử. Trong lambda instance, `events` được truy cập qua đối tượng `this`, không phải một snapshot kích thước tại thời điểm tạo lambda.

### 6.1. Lambda và `this` trong Java

Trong Java, `this` bên trong một lambda instance tham chiếu tới **đối tượng bao quanh trong ngữ cảnh lexical**, không phải một đối tượng “lambda instance” có `this` riêng như khi dùng một anonymous inner class.

```java
import java.util.function.Supplier;

final class Dashboard {
    private int refreshCount = 0;

    Supplier<Integer> readRefreshCount() {
        return () -> this.refreshCount;
    }

    void refresh() {
        refreshCount++;
    }
}
```

Gọi `refresh` sau khi tạo supplier có thể làm kết quả `get` thay đổi. Đó là trạng thái của object `Dashboard`, và lambda có thể giữ tham chiếu tới `this` đủ lâu để trạng thái này tiếp tục được quan sát.

Điểm cần phân biệt: **field không phải biến cục bộ**. Điều kiện effectively final không áp đặt lên việc đọc/ghi field theo cùng cách nó áp đặt lên biến cục bộ bị capture.

## 7. Local variable, field và static field: ba cơ chế cần phân biệt

| Nguồn dữ liệu lambda sử dụng | Có yêu cầu effectively final? | Khi dữ liệu thay đổi sẽ ra sao? |
| --- | --- | --- |
| Biến cục bộ kiểu `int` | Có | Không được gán lại biến sau khi capture; lambda dùng giá trị cố định |
| Biến cục bộ kiểu tham chiếu `Box` | Có đối với **biến tham chiếu** | Field của Box vẫn có thể thay đổi |
| Instance field `this.counter` | Không theo quy tắc capture local | Lambda có thể đọc giá trị field mới khi chạy |
| Static field `AppConfig.current` | Không theo quy tắc capture local | Lambda đọc trạng thái static hiện tại khi chạy |
| Giá trị immutable được snapshot vào local | Có | Không chịu ảnh hưởng khi nguồn gốc đổi sau đó |

Ví dụ field mutable:

```java
import java.util.function.IntSupplier;

final class Scorer {
    private int bonus = 5;

    IntSupplier scoreFromField(int base) {
        // base effectively final; bonus là instance field.
        return () -> base + bonus;
    }

    void setBonus(int nextBonus) {
        bonus = nextBonus;
    }
}
```

Sử dụng tuần tự:

```java
Scorer scorer = new Scorer();
IntSupplier score = scorer.scoreFromField(100);

System.out.println(score.getAsInt()); // 105
scorer.setBonus(20);
System.out.println(score.getAsInt()); // 120
```

Nếu mong muốn “điểm ở thời điểm tạo nhiệm vụ”, cần snapshot `bonus` như một biến cục bộ:

```java
IntSupplier scoreFromSnapshot(int base) {
    final int fixedBonus = bonus;
    return () -> base + fixedBonus;
}
```

Lựa chọn **live field** hay **snapshot** là quyết định nghiệp vụ, không phải một chi tiết cú pháp vô thưởng vô phạt.

## 8. Những cách “lách effectively final” và tại sao phải cẩn thận

Đôi khi người học gặp lỗi compile khi muốn tăng biến đếm trong lambda:

```java
int count = 0;

// Không biên dịch vì count bị sửa trong lambda:
// Runnable increase = () -> count++;
```

Một cách lách thường gặp là dùng mảng một phần tử:

```java
final int[] count = {0};

Runnable increase = () -> count[0]++;

increase.run();
increase.run();

System.out.println(count[0]); // 2
```

Chương trình biên dịch vì `count` là tham chiếu final tới mảng, còn `count[0]` là một phần tử mutable. Nhưng việc biên dịch **không biến callback thành hàm thuần**.

Với mảng:

- Mọi callback giữ `count` cùng chia sẻ một ô số.
- Kết quả phụ thuộc số lần và thứ tự callback chạy.
- Trong đa luồng, `count[0]++` **không atomic** và có thể xảy ra mất cập nhật.
- Người đọc phải hiểu một biến tạm có trạng thái, thay vì phép tính được biểu diễn bằng giá trị trả về.

Nếu chỉ muốn đếm phần tử, ưu tiên phép toán diễn đạt đúng ý định:

```java
import java.util.List;

List<String> values = List.of("a", "bbb", "cc");

long longNames = values.stream()
    .filter(value -> value.length() >= 2)
    .count();

System.out.println(longNames); // 2
```

Nếu phải tích lũy một cấu trúc kết quả, xem xét `collect`, `reduce` hoặc vòng lặp rõ ràng. **Không nên tạo “hộp mutable” chỉ để vượt qua giới hạn ngôn ngữ** khi đã có phép toán Stream phù hợp.

## 9. `AtomicInteger`: sửa an toàn hơn không có nghĩa thuần

`AtomicInteger` là một công cụ cho trạng thái số có thao tác atomic trong môi trường đa luồng:

```java
import java.util.concurrent.atomic.AtomicInteger;

AtomicInteger counter = new AtomicInteger(0);

Runnable increment = counter::incrementAndGet;

increment.run();
increment.run();

System.out.println(counter.get()); // 2
```

`counter` là một tham chiếu effectively final nếu được dùng trong lambda, nhưng nội dung bên trong `AtomicInteger` vẫn thay đổi. Nó phù hợp khi cần **bộ đếm chia sẻ có chủ đích**.

Điều quan trọng:

- `AtomicInteger.incrementAndGet` bảo đảm cập nhật nguyên tử đối với biến đếm đó.
- `AtomicInteger` **không làm callback trở thành thuần**.
- Nó không tự bảo đảm tính đúng đắn của nhiều thao tác nghiệp vụ phụ thuộc nhau.
- Nó không thay thế transaction hoặc khóa khi cần cập nhật nhất quán nhiều trường.

Ví dụ cần tránh khi mục tiêu chỉ là tính số phần tử thỏa điều kiện:

```java
AtomicInteger count = new AtomicInteger();

values.stream()
    .filter(value -> value.length() >= 2)
    .forEach(value -> count.incrementAndGet());

int result = count.get();
```

Ở ví dụ tuần tự đơn giản, kết quả có thể đúng. Nhưng số lượng phần tử thỏa điều kiện đã được biểu diễn rõ và trực tiếp bằng `stream.filter(...).count()`. Cách dùng side effect vào `forEach` làm mã khó lý giải hơn, đặc biệt nếu sau này đổi sang stream song song.

### 9.1. Callback của các phép cập nhật atomic nên thuần

Một số phép cập nhật atomic như `updateAndGet` có thể **gọi lại hàm tính giá trị mới** nếu phép so sánh và đổi (*compare-and-set*) thất bại do cạnh tranh.

```java
AtomicInteger balance = new AtomicInteger(10);

balance.updateAndGet(current -> current + 1);
```

Hàm `current -> current + 1` không có tác dụng phụ nên có thể được gọi lại an toàn. Nếu bên trong callback gửi email hoặc ghi log như một hành động nghiệp vụ, việc gọi lại có thể khiến hiệu ứng xảy ra nhiều lần. Vì thế, ngay cả khi đang dùng primitive hỗ trợ đồng thời, **hàm tính giá trị mới vẫn nên là hàm không có tác dụng phụ**.

## 10. Trong Stream, lambda có thể chạy muộn hơn thời điểm được tạo

Một stream pipeline thường đánh giá **lười** các thao tác trung gian như `map` và `filter`: việc tạo pipeline không nhất thiết thực thi ngay các callback. Chúng được thực thi khi có **terminal operation** như `toList`, `collect`, `reduce` hoặc `count`, và có thể không chạy trên mọi phần tử tùy cách tối ưu và short-circuit.

```java
import java.util.List;
import java.util.stream.Stream;

final MutableBox factor = new MutableBox(2);

Stream<Integer> pipeline = List.of(1, 2, 3)
    .stream()
    .map(n -> n * factor.value);

factor.value = 3;

List<Integer> result = pipeline.toList();

System.out.println(result); // [3, 6, 9]
```

Ở thời điểm tạo `pipeline`, lambda giữ tham chiếu tới `factor`. Trường `factor.value` chỉ được đọc khi các phép `map` thực sự chạy, tức là khi terminal operation kích hoạt pipeline. Vì lúc đó giá trị đã là `3`, kết quả nhân với `3`.

Nếu muốn phép tính luôn dùng hệ số ban đầu, capture giá trị nguyên thủy:

```java
final MutableBox factor = new MutableBox(2);
final int snapshotFactor = factor.value;

Stream<Integer> pipeline = List.of(1, 2, 3)
    .stream()
    .map(n -> n * snapshotFactor);

factor.value = 3;

System.out.println(pipeline.toList()); // [2, 4, 6]
```

### 10.1. Stream không được dùng lại sau terminal operation

Một `Stream` không phải danh sách bất biến có thể duyệt đi duyệt lại. Sau khi thực hiện một terminal operation, không nên tiếp tục dùng lại stream đó:

```java
Stream<Integer> numbers = List.of(1, 2, 3).stream();

long count = numbers.count();

// Không được dùng lại một stream đã tiêu thụ:
// List<Integer> again = numbers.toList();
```

Muốn chạy lại phép tính, tạo stream mới hoặc lưu dữ liệu nguồn và cấu trúc tính toán phù hợp.

### 10.2. Trạng thái của nguồn cũng cần ổn định

Nếu nguồn là một danh sách mutable và bị sửa giữa lúc tạo pipeline và khi terminal operation chạy, chương trình có thể quan sát trạng thái thay đổi hoặc gặp vấn đề tùy loại nguồn và thời điểm sửa. Một số collection/spliterator có đặc tính riêng; không nên mặc định mọi stream là snapshot.

Để tính toán có thể tái lập, hãy tạo một **snapshot dữ liệu** ở ranh giới hợp lý, hoặc bảo đảm không có bên khác sửa nguồn trong thời gian xử lý.

## 11. Rủi ro trong Stream: non-interference và stateless behavior

API Stream của Java yêu cầu người dùng đặc biệt quan tâm tới callback **không can thiệp nguồn** (*non-interfering*) và, trong đa số trường hợp, **không phụ thuộc trạng thái thay đổi giữa các phần tử** (*stateless*).

Ví dụ phản diện:

```java
import java.util.ArrayList;
import java.util.List;

List<String> source = new ArrayList<>(List.of("a", "b", "c"));

source.stream()
    .forEach(item -> source.add(item.toUpperCase()));
```

Đoạn mã sửa chính nguồn đang được duyệt. Với `ArrayList`, nó có thể dẫn tới `ConcurrentModificationException` hoặc hành vi không phù hợp với giả định xử lý của pipeline. Ngay cả khi một cấu trúc collection khác không ném lỗi, không thể suy ra callback can thiệp nguồn là an toàn và có thứ tự mong muốn.

Cách tốt hơn là **tạo danh sách mới**:

```java
List<String> source = List.of("a", "b", "c");

List<String> uppercased = source.stream()
    .map(String::toUpperCase)
    .toList();

// source: [a, b, c]
// uppercased: [A, B, C]
```

Trong Java 16+ và Java 17, `Stream.toList()` trả danh sách không cho sửa cấu trúc. Tuy nhiên, nếu phần tử là object mutable, các phần tử đó vẫn có thể bị thay đổi qua tham chiếu khác; nó không tự tạo deep copy.

### 11.1. Đừng dựa vào side effect trong `peek` để xây kết quả

`peek` thường có ích để quan sát/debug, nhưng callback của các thao tác Stream có thể không được thực thi trong mọi cách tối ưu, nhất là khi kết quả terminal operation không cần tính nội dung.

```java
List<String> words = List.of("a", "b", "c");

long size = words.stream()
    .peek(System.out::println)
    .count();
```

Không nên giả định ví dụ trên luôn in ba dòng: nếu kích thước nguồn được biết và các phép trung gian không ảnh hưởng số phần tử, `count` có thể tận dụng kích thước mà không duyệt từng phần tử. Do đó **không dùng `peek` như nơi bắt buộc phải thực hiện hiệu ứng nghiệp vụ**.

### 11.2. Một phép `map` có side effect không còn chỉ là biến đổi giá trị

```java
final List<String> audit = new ArrayList<>();

List<String> values = List.of("a", "b").stream()
    .map(item -> {
        audit.add("processed:" + item);
        return item.toUpperCase();
    })
    .toList();
```

Trong xử lý tuần tự thông thường, `audit` sẽ nhận thông tin. Nhưng callback đã sửa một List từ bên ngoài pipeline. Nếu đổi sang parallel stream, hoặc thêm terminal operation khác có cách tối ưu, thứ tự/tần suất/thời điểm chạy có thể khác. Hãy tách dữ liệu tạo ra khỏi I/O/audit:

```java
record ProcessedItem(String value, String auditText) {}

List<ProcessedItem> processed = List.of("a", "b").stream()
    .map(item -> new ProcessedItem(
        item.toUpperCase(),
        "processed:" + item
    ))
    .toList();

// Lớp điều phối có thể xuất auditText ra ngoài sau,
// theo hợp đồng thứ tự và thất bại đã xác định.
```

Cách này tạo **dữ liệu mô tả công việc**, không thực hiện audit side effect trong callback. Việc thực sự ghi audit vào hệ thống vẫn phải ở ranh giới hiệu ứng, nơi có chính sách ghi/lỗi/đồng bộ thích hợp.

## 12. Song song hóa làm rủi ro tăng lên: `final` không bảo đảm thread-safe

Một trong những lỗi suy luận phổ biến nhất là: “Biến bị capture là `final`, vậy lambda an toàn khi chạy đa luồng”. Điều đó **không đúng**.

```java
import java.util.stream.IntStream;

final int[] counter = {0};

IntStream.range(0, 100_000)
    .parallel()
    .forEach(i -> counter[0]++);

System.out.println(counter[0]);
// Không được bảo đảm là 100000.
```

`counter` là tham chiếu `final` tới mảng một phần tử. Nhưng `counter[0]++` gồm đọc, cộng và ghi; nhiều luồng có thể xen kẽ và làm mất cập nhật.

**`final` chỉ ngăn gán lại biến tham chiếu**, không làm `counter[0]++` thành atomic, không tự đồng bộ các luồng và không tự tạo một giao thức nhất quán cho đối tượng.

### 12.1. Data race là gì?

Một **data race** có thể xảy ra khi nhiều luồng truy cập cùng một biến có thể thay đổi, có ít nhất một thao tác ghi, và các truy cập không có quan hệ đồng bộ thích hợp (*happens-before*).

Hệ quả có thể gồm:

- Mất cập nhật khi tăng biến đếm.
- Đọc giá trị cũ hoặc quan sát thứ tự không như mong đợi.
- Vi phạm bất biến của một đối tượng có nhiều trường.
- Hành vi khó tái hiện, phụ thuộc lịch chạy.

Đây là vấn đề của **Java Memory Model**, không phải lỗi cú pháp lambda.

### 12.2. Cách tốt hơn cho phép đếm

Với bài toán chỉ cần đếm:

```java
long count = IntStream.range(0, 100_000)
    .parallel()
    .count();

System.out.println(count); // 100000
```

Không cần mảng mutable chia sẻ. Nếu bài toán là tổng:

```java
long total = IntStream.rangeClosed(1, 100)
    .parallel()
    .mapToLong(n -> n)
    .sum();

System.out.println(total); // 5050
```

Các terminal operation như `count` và `sum` đã được thiết kế cho phép gộp kết quả theo ngữ nghĩa của Stream, không yêu cầu người dùng tạo counter chia sẻ.

### 12.3. `volatile` không làm phép tăng thành atomic

Một field `volatile int count` giúp các truy cập có đặc tính visibility và ordering theo Java Memory Model, nhưng `count++` vẫn là chuỗi **đọc → tăng → ghi** chứ không là một thao tác nguyên tử.

Khi cần cập nhật một biến đếm chia sẻ có chủ đích, có thể dùng `AtomicInteger`, `LongAdder` hoặc đồng bộ phù hợp. Nhưng nếu phép tính chỉ cần tổng cuối từ các phần tử đầu vào, ưu tiên thiết kế **không chia sẻ trạng thái** và dùng `reduce`/`collect`.

## 13. `Collectors`: gom kết quả mà không tự chia sẻ accumulator

Java Stream cung cấp các `Collector` cho các phép gom phổ biến:

```java
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

record Purchase(String category, int quantity) {}

List<Purchase> purchases = List.of(
    new Purchase("book", 2),
    new Purchase("pen", 3),
    new Purchase("book", 1)
);

Map<String, Integer> quantityByCategory =
    purchases.stream().collect(
        Collectors.groupingBy(
            Purchase::category,
            Collectors.summingInt(Purchase::quantity)
        )
    );

System.out.println(quantityByCategory);
// {book=3, pen=3}, thứ tự hiển thị Map không được bảo đảm ở đây.
```

Thay vì sửa một `HashMap` bên ngoài trong callback `forEach`, ta mô tả phép gộp bằng một Collector có **supplier, accumulator và combiner** theo hợp đồng Stream.

### 13.1. Collector cũng có thể dùng đột biến, nhưng được đóng gói

Bản thân việc gom dữ liệu có thể cần cập nhật các cấu trúc trung gian. Điều quan trọng là:

- Accumulator được quản lý theo quy tắc của Collector.
- Combiner biết cách gộp các kết quả từng phần.
- Kết quả có hợp đồng rõ, không phụ thuộc vào race trên một biến dùng chung.
- Khi chạy song song, Collector/nguồn phù hợp mới cho phép đạt ngữ nghĩa mong đợi.

Điều này minh họa một ý tưởng của Functional Programming: **có thể có đột biến cục bộ ở triển khai, trong khi giao diện diễn tả phép gộp giá trị rõ ràng**.

Tuy nhiên, không có nghĩa mọi Collector trả cấu trúc bất biến. Ví dụ `Collectors.toList()` không bảo đảm loại List cụ thể hoặc tính bất biến; cần kiểm tra API và chọn `Stream.toList()`/`Collectors.toUnmodifiableList()` hoặc tạo snapshot nếu hợp đồng yêu cầu.

### 13.2. Associativity và thứ tự khi chạy song song

Một phép gộp dùng song song thường cần phép kết hợp **associative** (kết hợp theo cách đặt ngoặc), cùng phần tử đơn vị phù hợp. Nhưng nếu phép gộp **không giao hoán**, thứ tự phần tử vẫn có thể là một phần của kết quả.

Ví dụ ghép chuỗi là phép toán kết hợp nhưng không giao hoán. Khi thiết kế một Collector tùy chỉnh, phải xác định liệu có cần giữ encounter order và những ràng buộc nào của Stream/Collector phải được tuân theo.

Không nên dùng một accumulator bên ngoài rồi hy vọng thứ tự chạy parallel stream tương ứng thứ tự đầu vào.

## 14. Aliasing: hai lambda có thể giữ cùng một đối tượng

Không chỉ một lambda, nhiều callback có thể capture **cùng một tham chiếu**:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Supplier;

final List<String> messages = new ArrayList<>();

Runnable writer = () -> messages.add("hello");
Supplier<Integer> reader = () -> messages.size();

writer.run();
System.out.println(reader.get()); // 1

writer.run();
System.out.println(reader.get()); // 2
```

`messages` là một đối tượng mutable chia sẻ. Một callback ghi, callback khác đọc. Trong ví dụ tuần tự, hành vi dễ dự đoán; trong bất đồng bộ hoặc đa luồng, nó cần đồng bộ và có thể tạo race.

### 14.1. Capture không sao chép đối tượng

Dạng sơ đồ:

```text
Lambda A ── captured reference ──┐
                                 ▼
                             ┌─────────┐
                             │  List   │
                             └─────────┘
                                 ▲
Lambda B ── captured reference ──┘

Một lambda sửa List → lambda kia có thể thấy thay đổi.
```

Khi đọc mã, hãy tìm **ai còn giữ tham chiếu**:

- Code tạo lambda.
- Lambda khác.
- Đối tượng đăng ký callback.
- Một thread/task được gửi tới executor.
- Đối tượng được trả về từ phương thức.
- Một singleton hoặc field static.

Không thể chứng minh dữ liệu không thay đổi chỉ vì biến được dùng trong lambda là `final`.

## 15. Snapshot nông, snapshot sâu và quyền sở hữu

### 15.1. `Collections.unmodifiableList` chỉ là view

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

List<String> original = new ArrayList<>(List.of("A"));
List<String> view = Collections.unmodifiableList(original);

original.add("B");

System.out.println(view); // [A, B]

// view.add("C"); // Ném UnsupportedOperationException.
```

`view` ngăn sửa **thông qua chính view**, nhưng vẫn phản ánh thay đổi của danh sách gốc.

### 15.2. `List.copyOf` tạo snapshot cấu trúc

```java
List<String> original = new ArrayList<>(List.of("A"));
List<String> snapshot = List.copyOf(original);

original.add("B");

System.out.println(snapshot); // [A]
```

`snapshot` không bị ảnh hưởng bởi việc thêm `"B"` vào danh sách nguồn, vì dữ liệu thành viên của nó đã được chụp lại. Nhưng phần tử object mutable vẫn chia sẻ tham chiếu.

### 15.3. `record` có thể chỉ bất biến ở mức trường

```java
import java.util.ArrayList;
import java.util.List;

record Profile(String name, List<String> roles) {}

List<String> mutableRoles = new ArrayList<>(List.of("reader"));
Profile profile = new Profile("Lan", mutableRoles);

mutableRoles.add("admin");

System.out.println(profile.roles()); // [reader, admin]
```

`Profile` là record, các component field của record là final, nhưng bản thân `List` vẫn mutable. Để bảo vệ snapshot, có thể chuẩn hóa ở constructor:

```java
record SafeProfile(String name, List<String> roles) {
    SafeProfile {
        roles = List.copyOf(roles);
    }
}
```

Cách viết compact constructor của record cho phép thay giá trị parameter sẽ được gán vào field của record. Khi đó `roles` là danh sách không cho sửa cấu trúc và không chia sẻ các lần thêm/xóa với danh sách gốc.

Nếu một phần tử của `roles` là object mutable, cần giải pháp **sao chép/đóng gói sâu hơn**. Với `String` là immutable, ví dụ trên đã phù hợp cho danh sách role thông thường.

### 15.4. Chụp snapshot vào lambda

```java
List<String> mutableSource =
    new ArrayList<>(List.of("A", "B"));

final List<String> capturedSnapshot =
    List.copyOf(mutableSource);

Supplier<Integer> count = () -> capturedSnapshot.size();

mutableSource.add("C");

System.out.println(count.get()); // 2
```

Nếu yêu cầu “số lượng ở thời điểm lên lịch tác vụ”, snapshot là đúng. Nếu yêu cầu “số lượng mới nhất ở thời điểm xử lý”, snapshot có thể sai về nghiệp vụ. **Bất biến là công cụ để bảo đảm hợp đồng, không phải mục tiêu độc lập khỏi nhu cầu.**

## 16. Trường hợp nghiệp vụ: chính sách thay đổi sau khi tạo callback

Một hệ thống tính điểm có chính sách cộng thưởng. Nếu callback được tạo bây giờ nhưng chạy sau, cần biết nó dùng **chính sách hiện tại** hay **chính sách tại thời điểm đặt lịch**.

### 16.1. Phiên bản đọc trạng thái live

```java
import java.util.function.IntUnaryOperator;

final class MutablePolicy {
    int bonus;

    MutablePolicy(int bonus) {
        this.bonus = bonus;
    }
}

final MutablePolicy policy = new MutablePolicy(5);

IntUnaryOperator score = base -> base + policy.bonus;

System.out.println(score.applyAsInt(100)); // 105

policy.bonus = 20;

System.out.println(score.applyAsInt(100)); // 120
```

Hàm `score` cho **kết quả khác nhau với cùng `base`**, vì còn phụ thuộc `policy.bonus` mutable. Nó không phải một pure function chỉ từ `int` sang `int`.

### 16.2. Phiên bản snapshot chính sách

```java
final MutablePolicy policy = new MutablePolicy(5);

final int bonusAtScheduling = policy.bonus;

IntUnaryOperator score =
    base -> Math.addExact(base, bonusAtScheduling);

policy.bonus = 20;

System.out.println(score.applyAsInt(100)); // 105
```

Hàm này dùng một giá trị cố định. `Math.addExact` có thể ném `ArithmeticException` nếu tràn số nguyên; trong phạm vi đầu vào hợp lệ không tràn, phép tính xác định. Ta đã tách phụ thuộc mutable khỏi callback.

### 16.3. Phiên bản mô hình hóa chính sách thành dữ liệu

```java
record ScoringPolicy(int bonus) {}

static int calculateScore(
    int base,
    ScoringPolicy policy
) {
    return Math.addExact(base, policy.bonus());
}
```

Người gọi quyết định truyền phiên bản chính sách nào:

```java
ScoringPolicy oldPolicy = new ScoringPolicy(5);
ScoringPolicy newPolicy = new ScoringPolicy(20);

calculateScore(100, oldPolicy); // 105
calculateScore(100, newPolicy); // 120
```

Cách này làm phụ thuộc tường minh trong chữ ký và phù hợp với hướng **functional core, imperative shell**: lớp điều phối chọn phiên bản chính sách; lõi tính toán chỉ biến đổi giá trị.

### 16.4. Chọn live hay snapshot theo yêu cầu thực tế

| Nhu cầu | Mô hình phù hợp |
| --- | --- |
| Tính theo chính sách tại lúc giao dịch được tạo | Snapshot chính sách, lưu phiên bản |
| Luôn phản ánh cấu hình mới nhất | Đọc trạng thái live qua ranh giới có đồng bộ |
| Kiểm toán kết quả đã tính | Hàm thuần với dữ liệu đầu vào + phiên bản chính sách |
| Tác vụ gửi đi xử lý sau nhiều giờ | Truyền payload bất biến và idempotency key nếu cần |
| Phụ thuộc cấu hình toàn cục nhưng muốn test dễ | Dependency injection hoặc snapshot tham số |

Thứ cần bảo toàn là **định nghĩa nghiệp vụ về thời điểm có hiệu lực**, không chỉ câu hỏi “có dùng `final` không?”.

## 17. Khi callback thoát phạm vi gọi: vòng đời và bộ nhớ

Một lambda có thể được lưu vào field, collection, event listener hoặc hàng đợi tác vụ. Khi ấy, các đối tượng được nó nắm giữ có thể sống lâu hơn dự kiến.

```java
import java.util.ArrayList;
import java.util.List;

final class JobQueue {
    private final List<Runnable> jobs = new ArrayList<>();

    void add(Runnable job) {
        jobs.add(job);
    }
}

JobQueue queue = new JobQueue();

List<byte[]> largeData = new ArrayList<>();
largeData.add(new byte[1_000_000]);

queue.add(() -> System.out.println(largeData.size()));
```

Khi hàng đợi vẫn giữ lambda, lambda có thể giữ tham chiếu tới `largeData` và ngăn đối tượng đó được garbage collector thu hồi, dù phương thức tạo lambda đã kết thúc. Phần giữ sống cụ thể phụ thuộc việc tham chiếu nào thật sự được lambda dùng và cách JVM triển khai, nhưng **vòng đời dữ liệu bị capture là một yếu tố cần rà soát**.

Không nên capture cả một đối tượng lớn hoặc `this` của service dài đời chỉ để dùng một vài giá trị. Có thể trích một snapshot nhỏ với những trường cần thiết:

```java
final int initialSize = largeData.size();

queue.add(() -> System.out.println(initialSize));
```

Phiên bản này chỉ cần capture một `int`, đồng thời cũng thay đổi ngữ nghĩa từ “số lượng hiện tại” thành “số lượng tại thời điểm lên lịch”. Chỉ dùng nếu đúng hợp đồng nghiệp vụ.

### 17.1. Đăng ký/hủy đăng ký listener

Nếu một API yêu cầu dùng **đúng cùng đối tượng listener** để hủy đăng ký, việc tạo lambda mới ở mỗi lần gọi có thể không hủy được listener cũ:

```java
Runnable listener = () -> System.out.println("changed");

// service.addListener(listener);
// ...
// service.removeListener(listener); // Dùng cùng tham chiếu listener.
```

Không giả định hai lambda viết cùng biểu thức luôn có cùng danh tính object. Việc capture thêm object mutable cũng có thể giữ tài nguyên sống lâu hơn tới lúc listener được hủy.

## 18. Method reference có tránh được trạng thái mutable không?

**Không.** Method reference như `list::size` hoặc `counter::incrementAndGet` chỉ là một cách cung cấp functional interface.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.function.IntSupplier;

List<String> list = new ArrayList<>();
IntSupplier size = list::size;

System.out.println(size.getAsInt()); // 0

list.add("A");

System.out.println(size.getAsInt()); // 1
```

`list::size` là một **bound method reference**: biểu thức receiver được đánh giá khi tạo method reference và lời gọi sau đó sử dụng receiver tương ứng. Nó không chụp lại kết quả của `size()` tại thời điểm tạo.

Tương tự:

```java
AtomicInteger counter = new AtomicInteger(0);
Runnable increment = counter::incrementAndGet;

increment.run();
```

Method reference vẫn sửa trạng thái trong `counter`. Vì vậy nên chọn method reference khi nó **làm rõ lời gọi**, không phải để “làm thuần” một hoạt động stateful.

### 18.1. Không nhầm capture receiver với capture giá trị trả về

```java
List<String> names = new ArrayList<>();
names.add("A");

IntSupplier live = names::size;
final int fixed = names.size();
IntSupplier snapshot = () -> fixed;

names.add("B");

live.getAsInt();     // 2
snapshot.getAsInt(); // 1
```

Mã trông gần giống nhau nhưng có ý nghĩa dữ liệu khác nhau.

## 19. Lambda theo vòng lặp: capture giá trị chỉ số đúng cách

Biến điều khiển của vòng lặp `for` cổ điển thường **không effectively final** vì liên tục tăng:

```java
import java.util.ArrayList;
import java.util.List;

List<Runnable> jobs = new ArrayList<>();

for (int i = 0; i < 3; i++) {
    // Không biên dịch nếu capture i vì i thay đổi:
    // jobs.add(() -> System.out.println(i));

    final int index = i;

    jobs.add(() -> System.out.println(index));
}

jobs.forEach(Runnable::run); // 0, 1, 2
```

Mỗi vòng lặp tạo một biến `index` mới có giá trị cố định; các lambda nắm giữ giá trị tương ứng.

### 19.1. Biến trong enhanced-for

Với enhanced-for, biến vòng lặp có thể được capture khi đáp ứng effectively final trong từng lần lặp:

```java
List<String> names = List.of("An", "Binh");
List<Runnable> jobs = new ArrayList<>();

for (String name : names) {
    jobs.add(() -> System.out.println(name));
}

jobs.forEach(Runnable::run); // An, Binh
```

Khác biệt quan trọng vẫn là: nếu `name` là **tham chiếu tới object mutable**, object có thể bị sửa sau khi lambda được tạo. Mỗi vòng có một ràng buộc tên phù hợp không có nghĩa các object đầu vào bất biến.

## 20. Thay đổi đối tượng bị capture có thể làm hỏng quy luật hàm thuần

Các luật đại số trong FP như Functor identity/composition hoặc khả năng thay thế biểu thức thường được suy luận với **hàm thuần**.

Xét phép nhân với một hệ số mutable:

```java
final MutableBox factor = new MutableBox(2);

java.util.function.IntUnaryOperator multiply =
    n -> n * factor.value;
```

Nếu `factor.value` đổi giữa hai lần gọi, `multiply(3)` có thể trả `6` rồi `9`. Hàm không còn là phép `int → int` chỉ phụ thuộc `n`.

### 20.1. Hai lần `map` với trạng thái chia sẻ

```java
final MutableBox box = new MutableBox(1);

java.util.function.UnaryOperator<Integer> f = n -> {
    box.value++;
    return n + box.value;
};
```

Nếu dùng `f` trong Stream hoặc pipeline, kết quả phụ thuộc vào **số lần gọi** và **thứ tự các phần tử**. Việc gộp hai lần `map`, đổi sang parallel stream hoặc dùng một terminal operation khác có thể thay đổi khi trạng thái bị sửa.

Không nên áp dụng máy móc định luật:

```text
map(g, map(f, xs)) = map(x -> g(f(x)), xs)
```

khi `f`/`g` mang trạng thái chia sẻ có thể thay đổi. Với các hàm thuần và cách so sánh giá trị thích hợp, luật là nền tảng để refactor; với tác dụng phụ, **ngữ nghĩa quan sát được** có thể khác nhau.

### 20.2. Cách chuyển sang hàm thuần

Thay vì để hàm đọc hệ số mutable bên ngoài:

```java
static int multiply(int n, int factor) {
    return Math.multiplyExact(n, factor);
}
```

Tại ranh giới, chọn factor cần dùng:

```java
final int factorSnapshot = factor.value;

List<Integer> result = List.of(1, 2, 3)
    .stream()
    .map(n -> multiply(n, factorSnapshot))
    .toList();
```

Với dữ liệu đầu vào được kiểm soát và không tràn số, cùng phần tử và cùng factor cho cùng kết quả. Những phép thay đổi pipeline giờ dễ suy luận hơn.

## 21. Khi nào stateful lambda là lựa chọn đúng?

Không phải mọi state đều xấu. Một số callback được thiết kế để tạo **hiệu ứng có chủ đích**:

- `Consumer<Event>` gửi sự kiện tới một logger.
- `Runnable` cập nhật UI trên luồng giao diện.
- `Consumer<Message>` ghi vào một bộ đệm có cơ chế đồng bộ.
- `Supplier<Instant>` lấy thời gian hiện tại từ một clock.
- `Runnable` tăng bộ đếm theo dõi vận hành.

Trong những trường hợp đó, hãy **đặt tên và hợp đồng trung thực**:

```java
import java.util.function.Consumer;

Consumer<String> logEvent =
    event -> System.out.println("event=" + event);

logEvent.accept("started");
```

`logEvent` có tác dụng phụ I/O. Nó có thể hoàn toàn phù hợp trong lớp điều phối, nhưng không nên được quảng bá là hàm thuần chỉ vì viết dưới dạng lambda.

### 21.1. Functional core, imperative shell

Một cách phân chia:

```text
Đầu vào từ người dùng hoặc API
             │
             ▼
Imperative shell
  - đọc thời gian / DB / mạng
  - lấy snapshot dữ liệu
  - kiểm tra quyền và trạng thái
             │
             ▼
Functional core
  - các hàm nhận giá trị
  - dữ liệu bất biến
  - map / filter / reduce thuần
  - trả kế hoạch hoặc kết quả
             │
             ▼
Imperative shell
  - thực thi I/O
  - ghi log
  - quản lý transaction
  - retry, timeout, cancellation
```

Lambda có thể xuất hiện ở cả hai tầng. **Cú pháp lambda không xác định hàm thuần hay có hiệu ứng**; điều đó phụ thuộc vào dữ liệu được đọc, trạng thái được ghi và hợp đồng của callback.

## 22. Biến đổi trạng thái thành dữ liệu tường minh

Khi một phép tính thật sự có trạng thái, có thể mô hình hóa state được truyền qua tham số thay vì giữ một object mutable bên ngoài lambda.

```java
record CounterState(int count) {}

static CounterState increment(
    CounterState state,
    int delta
) {
    return new CounterState(
        Math.addExact(state.count(), delta)
    );
}
```

Sử dụng:

```java
CounterState start = new CounterState(0);
CounterState first = increment(start, 1);
CounterState second = increment(first, 2);

// start.count()  = 0
// first.count()  = 1
// second.count() = 3
```

Mỗi bước trả một giá trị state mới. Với kiểu này, kết quả phụ thuộc state và delta được truyền vào, không dựa vào lịch sử của một biến đếm ẩn.

Ở cấp độ khái niệm, **State Monad** mô tả một phép tính theo dạng:

```text
State<S, A> ≈ S → (A, S)
```

Nó biểu diễn việc truyền state như một phần của giá trị tính toán. Java có thể triển khai các ý tưởng tương tự qua record, functional interface và hàm chuyển trạng thái, nhưng **không cần xây State Monad tổng quát chỉ để tăng một số**. Dùng abstraction tương xứng với nhu cầu hiện tại.

### 22.1. Đột biến cục bộ có đóng gói cũng có thể hợp lý

Nếu chỉ cần tổng cuối của một danh sách lớn, một vòng lặp cập nhật biến cục bộ và trả số có thể là giao diện thuần dễ đọc:

```java
static long sumPositive(
    List<Integer> input
) {
    long total = 0;

    for (int value : input) {
        if (value > 0) total += value;
    }

    return total;
}
```

Với miền số phù hợp và đầu vào ổn định, `total` không thoát ra ngoài. **Biến mutable cục bộ** khác hẳn **đối tượng mutable được capture để dùng qua nhiều lời gọi callback**. Cần phân biệt quyền sở hữu và thời gian sống của state, không cấm đoán máy móc mọi câu lệnh gán.

Nếu tổng có thể vượt phạm vi `long`, cần dùng `Math.addExact`, `BigInteger` hoặc hợp đồng số lớn tương ứng.

## 23. Cân nhắc hiệu năng, bộ nhớ và thiết kế

Một số kỹ thuật có thể giảm chi phí, nhưng mỗi kỹ thuật đi kèm điều kiện:

| Cách làm | Lợi ích | Điều phải bảo vệ |
| --- | --- | --- |
| Capture tham chiếu mutable | Ít copy, luôn thấy trạng thái mới | Đồng bộ, vòng đời, phụ thuộc thời điểm |
| Capture giá trị primitive snapshot | Kết quả ổn định, ít rủi ro aliasing | Snapshot có thể cũ so với yêu cầu live |
| `List.copyOf` | Snapshot cấu trúc của List | Phần tử mutable vẫn có thể đổi |
| Record chỉ gồm kiểu bất biến | API rõ, dễ test | Tránh chứa các tham chiếu mutable |
| `AtomicInteger` | Cập nhật counter atomic | Vẫn có state/hiệu ứng; không atomic nhiều biến |
| Stream collector | Gộp kết quả không tự quản lý state chia sẻ | Hợp đồng Collector, thứ tự và tính kết hợp |
| Vòng lặp cục bộ | Dễ kiểm soát chi phí và dừng sớm | Không sửa input, không rò accumulator |
| Parallel Stream | Có thể tận dụng CPU trên tác vụ phù hợp | Không can thiệp nguồn, không state chia sẻ, phép gộp hợp lệ |

Khi lập trình hàm trong Java, không nên cố ép mọi thuật toán vào một chuỗi `map`/`flatMap`. Điều quan trọng là **giá trị đầu vào–đầu ra rõ ràng, tác dụng phụ tường minh, và không có trạng thái chia sẻ ngoài dự kiến**.

Nếu lo hiệu năng copy, hãy đo bằng benchmark thực tế thay vì bỏ snapshot trước khi chứng minh snapshot là nút thắt. Nếu dùng Java Microbenchmark Harness (JMH), cần thiết kế benchmark đúng phương pháp; những phép so sánh dùng thời gian wall-clock ngắn và dữ liệu quá nhỏ dễ bị JIT/GC làm nhiễu.

## 24. Checklist khi review lambda capture trong Java

Trước một lambda có tham chiếu tới dữ liệu bên ngoài, hãy hỏi:

| Câu hỏi | Điều cần xác minh |
| --- | --- |
| Nó capture **biến cục bộ** hay đọc **field**? | Local cần effectively final; field có thể đổi |
| Giá trị capture là primitive hay reference? | Reference không phải bản sao object |
| Đối tượng có mutable không? | `final` không làm bất biến object |
| Ai khác còn giữ cùng tham chiếu? | Có alias và đường sửa trạng thái không? |
| Lambda chạy ngay hay sau? | Stream, callback, executor, listener có thể trì hoãn |
| Lambda có thể chạy đa luồng không? | Data race, visibility, atomicity, ordering |
| Callback có sửa nguồn Stream không? | Non-interference và stateless behavior |
| Cần dữ liệu ở thời điểm nào? | Live read hay snapshot theo hợp đồng nghiệp vụ |
| Kết quả có lộ object mutable không? | Snapshot sâu/nông, collection view |
| Có thể dùng phép gộp chuẩn thay side effect? | `count`, `sum`, `collect`, `groupingBy` |
| Lambda giữ object sống quá lâu không? | Lifetime của listener/task và tài nguyên |
| Có test với thay đổi dữ liệu sau khi tạo lambda không? | Phát hiện giả định capture sai |

Một đoạn code vượt qua compile-time check effectively final mới chỉ qua **một lớp kiểm tra của ngôn ngữ**. Tính thuần và tính đúng đắn trong đa luồng cần phân tích tiếp.

## 25. Kiểm thử các tình huống dễ hiểu sai

### 25.1. Đọc live hay snapshot

```java
MutableBox box = new MutableBox(1);
final int snapshot = box.value;

IntSupplier live = () -> box.value;
IntSupplier fixed = () -> snapshot;

box.value = 9;

// Kỳ vọng:
// live.getAsInt() == 9
// fixed.getAsInt() == 1
```

Kiểm thử này phân biệt **bắt tham chiếu tới box** với **chụp giá trị int**.

### 25.2. Kiểm thử danh sách không bị sửa

```java
List<String> input =
    new ArrayList<>(List.of("a", "b"));

List<String> result = input.stream()
    .map(String::toUpperCase)
    .toList();

// Kỳ vọng:
// input.equals(List.of("a", "b"))
// result.equals(List.of("A", "B"))
```

Nếu có phần tử là object mutable, kiểm thử cần thêm trường hợp aliasing và snapshot sâu.

### 25.3. Kiểm thử không chia sẻ accumulator giữa các lần gọi

Một hàm tổng hợp dùng `Map` cục bộ nên được gọi nhiều lần với cùng snapshot input và trả nội dung tương đương, không tăng dần số đếm qua các lần gọi. Nếu `Map` là field static ngoài ý muốn, kết quả test gọi lặp có thể bộc lộ sai lệch.

### 25.4. Kiểm thử đa luồng không chỉ là chạy một lần

Một bài test `parallel().forEach(i -> counter[0]++)` có thể **tình cờ** cho kết quả mong đợi trong một lần chạy. Kết quả đúng một lần không chứng minh không có data race.

Ưu tiên thiết kế loại bỏ state chia sẻ; khi thực sự cần đồng thời, dựa vào các primitive có bảo đảm đúng và kiểm thử các bất biến dưới tải. Kiểm thử stress chỉ hỗ trợ tìm lỗi, không tự thay thế chứng minh thread-safety.

### 25.5. Kiểm thử thời điểm thực thi trong Stream

Tạo pipeline dùng một `MutableBox`, sửa `box.value` rồi gọi terminal operation. Sau đó viết phiên bản snapshot primitive. Hai phép thử nên cho kết quả khác nhau như phần 10; đó là bằng chứng trực tiếp rằng capture tham chiếu không đồng nghĩa capture trạng thái của object.

## 26. Bài tập thực hành

### Bài 1 — Dự đoán và giải thích kết quả

```java
final StringBuilder text = new StringBuilder("A");

Supplier<String> reader = () -> text.toString();

System.out.println(reader.get());
text.append("B");
System.out.println(reader.get());
```

Hãy dự đoán hai dòng in và giải thích vì sao `final` không ngăn `append`.

**Định hướng:** `"A"` rồi `"AB"`. Biến tham chiếu không đổi, đối tượng `StringBuilder` đã thay đổi.

### Bài 2 — Tìm lỗi compile liên quan effectively final

```java
int factor = 2;
IntUnaryOperator multiply = n -> n * factor;
factor = 3;
```

Vì sao mã không biên dịch? Viết hai cách đáp ứng hai yêu cầu khác nhau:

1. Luôn dùng hệ số `2`.
2. Có thể đổi hệ số giữa các lần gọi callback.

**Gợi ý:** Với yêu cầu 1, capture primitive snapshot. Với yêu cầu 2, truyền factor như tham số khi tính hoặc mô hình hóa một cấu hình mutable có hợp đồng rõ; không nhầm nó với hàm thuần chỉ nhận `n`.

### Bài 3 — Đối tượng final nhưng nội dung thay đổi

```java
final List<String> labels =
    new ArrayList<>(List.of("A"));

Supplier<Integer> length = labels::size;

labels.add("B");
```

`length.get()` trả gì? Thay `labels` bằng `List.copyOf(labels)` vào đúng thời điểm để callback đọc kích thước không thay đổi khi danh sách gốc thêm phần tử.

### Bài 4 — Capture trong vòng lặp

Viết danh sách ba `Runnable` in `0,1,2` từ vòng `for (int i=0; i<3; i++)`. Giải thích vì sao phải dùng `final int index = i` hoặc một giá trị tương đương trong mỗi vòng.

### Bài 5 — Vì sao mảng một phần tử không phải giải pháp song song?

```java
final int[] counter = {0};

IntStream.range(0, 1000).parallel()
    .forEach(i -> counter[0]++);
```

Giải thích vì sao kết quả không được bảo đảm là `1000`. Viết lại bằng phép terminal operation phù hợp với nhu cầu **đếm phần tử**, không dùng mutable shared counter.

### Bài 6 — `Readonly` theo tinh thần Java

So sánh ba cách:

- `Collections.unmodifiableList(source)`.
- `List.copyOf(source)`.
- `new ArrayList<>(source)`.

Với từng cách, hãy thử sửa `source` sau khi tạo danh sách mới và thử gọi `add` trên danh sách được trả. Giải thích sự khác nhau giữa **view**, **snapshot không cho sửa** và **bản sao mutable**.

### Bài 7 — Record không tự deep immutable

Xây `record Profile(String name, List<String> tags)`. Tạo từ một `ArrayList` rồi sửa list gốc. Dự đoán `profile.tags()`. Viết compact constructor dùng `List.copyOf` và giải thích vì sao điều đó vẫn không đủ nếu `tags` chứa các phần tử mutable.

### Bài 8 — Stream chạy lười và tham chiếu mutable

Tạo stream `List.of(1, 2, 3).stream().map(n -> n * factor.value)`. Thay đổi factor sau khi tạo stream nhưng trước `toList`. Sau đó dùng `final int snapshot = factor.value` được đọc **trước thay đổi**. Dự đoán cả hai kết quả.

### Bài 9 — Chọn API theo hợp đồng thời điểm

Một hệ thống gửi hóa đơn sau 24 giờ. Chính sách chiết khấu có thể đổi trong thời gian chờ. Hãy thiết kế hai giao diện:

1. Tính với chính sách **tại thời điểm tạo hóa đơn**.
2. Tính với chính sách **tại thời điểm thực sự xử lý**.

Chỉ rõ cái gì được snapshot, cái gì được đọc live, và cần gì để kiểm toán giá trị đã tính.

### Bài 10 — Tránh rò tham chiếu qua callback

Một event listener capture cả `CustomerRepository` và một cache lớn chỉ để in số lượng customer khi có sự kiện. Đề xuất cách giảm giữ sống object không cần thiết: chụp dữ liệu primitive nếu đúng yêu cầu, giới hạn thời gian listener được đăng ký, hủy đăng ký bằng chính tham chiếu callback, hoặc truyền phụ thuộc nhỏ hơn.

### Bài 11 — Review một `Collector`

Viết phép gom tổng số lượng theo `category` bằng `Collectors.groupingBy` và `Collectors.summingInt`. So sánh với `parallelStream().forEach` cập nhật một `HashMap` dùng chung. Vì sao cách thứ hai có rủi ro race? Trong trường hợp cần thứ tự nhóm ổn định, cần chỉ định thêm những gì?

### Bài 12 — Phân ranh giới functional core

Cho một màn hình cần đọc danh sách đơn hàng từ DB, lọc những đơn hợp lệ và ghi audit. Hãy đề xuất:

- Hàm thuần nhận snapshot đơn hàng và trả kết quả lọc.
- Tầng I/O thực hiện truy vấn và ghi audit.
- Những callback nào có thể viết bằng lambda.
- Tại sao không nên để `filter` tự gửi audit hay sửa danh sách nguồn.

## 27. Câu hỏi tự đánh giá

1. `final` trên biến tham chiếu trong Java bảo đảm điều gì, và **không** bảo đảm điều gì?
2. Thế nào là biến cục bộ `effectively final`?
3. Java capture giá trị tham chiếu hay tự sao chép toàn bộ object?
4. Vì sao `box.value` có thể đổi dù biến `box` không được gán lại?
5. Khác biệt giữa `() -> box.value` và `() -> snapshotValue` là gì?
6. Tại sao field của đối tượng không chịu điều kiện effectively final như biến cục bộ?
7. Lambda tham chiếu `this` trong Java theo cơ chế nào?
8. Vì sao `int[] counter = {0}` có thể dùng trong lambda nhưng vẫn gây race?
9. `AtomicInteger` giải quyết tính chất nào và không giải quyết tính thuần thế nào?
10. `volatile` có khiến `count++` thành atomic không?
11. Vì sao các callback Stream có thể chạy sau khi pipeline được tạo?
12. `peek` có được dùng làm nơi bắt buộc ghi dữ liệu nghiệp vụ không?
13. Thế nào là non-interference khi sử dụng Stream?
14. `List.copyOf` khác `Collections.unmodifiableList` ở điểm gì?
15. Tại sao record có component `List` chưa chắc bất biến sâu?
16. `parallelStream` có tự giữ thứ tự các side effect từ `forEach` không?
17. Khi nào một phép tổng nên dùng `count`/`sum`/`collect` thay vì sửa accumulator ngoài?
18. Tại sao closure được đăng ký lâu ngày có thể giữ object sống lâu?
19. Tại sao cùng một `IntUnaryOperator` có thể cho hai kết quả khác nhau nếu đọc field mutable?
20. Làm sao thiết kế hàm tính điểm thuần khi chính sách thưởng có thể thay đổi?
21. Vì sao hợp thành các callback có side effect cần xem lại các luật Functor/Monad?
22. Trường hợp nào **live state** là đúng, trường hợp nào **snapshot** là đúng?
23. Nếu nhiều alias cùng tham chiếu tới một object, điều gì phải kiểm tra trước khi chạy đa luồng?
24. Vì sao một phép biến đổi có vòng lặp với biến cục bộ mutable vẫn có thể có giao diện thuần?
25. Bạn cần kiểm thử gì để chứng minh một refactor lambda không làm đổi hợp đồng?

## 28. Kết luận: `final` bảo vệ ràng buộc, không bảo vệ toàn bộ trạng thái

Quy tắc cần nhớ:

```text
Biến cục bộ được lambda capture:
    phải là final hoặc effectively final.

Nếu biến giữ reference:
    reference không bị gán lại
    ≠
    object không thể thay đổi.

Lambda đọc object mutable:
    có thể thấy trạng thái mới tại thời điểm chạy.

Đa luồng:
    final reference không tự bảo đảm atomicity,
    visibility hoặc tính nhất quán của object mutable.
```

Khi viết Java lambda trong phong cách Functional Programming, hãy phân biệt **hàm biến đổi giá trị thuần** và **callback có trạng thái/hiệu ứng**. Nếu cần kết quả tái lập, hãy truyền snapshot dữ liệu hoặc các giá trị immutable; nếu cần quan sát trạng thái mới nhất, hãy công bố điều đó trong hợp đồng và bảo đảm đồng bộ phù hợp. Dùng `map`, `reduce` và `collect` để mô tả biến đổi, tránh đưa accumulator chia sẻ vào pipeline trừ khi đó là một giao thức trạng thái được thiết kế có chủ đích.

**Thông điệp cuối cùng:** “Tham chiếu không được gán lại” không đồng nghĩa “đối tượng bất biến”. Nhận ra ranh giới giữa hai điều này giúp bạn tránh lỗi capture, data race, callback phụ thuộc lịch sử và suy luận sai về tính thuần — đồng thời tận dụng được lambda Java để viết phần mềm dễ đọc, dễ kiểm thử và đúng ngữ nghĩa nghiệp vụ.
