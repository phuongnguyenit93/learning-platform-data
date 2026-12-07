# Nắm giữ giá trị, nắm giữ tham chiếu và tác động của dữ liệu khả biến

Hãy tưởng tượng một ứng dụng bán hàng có hàm tạo bộ lọc theo ngưỡng giá. Ta tạo bộ lọc lúc ngưỡng là 100, sau đó ngưỡng trong giao diện đổi thành 200. Khi bộ lọc chạy, nó phải dùng **100** hay **200**? Nếu bộ lọc giữ một số nguyên bất biến, kết quả thường ổn định; nếu nó giữ tham chiếu tới một đối tượng cấu hình có thể sửa, câu trả lời có thể thay đổi theo thời điểm.

Đây là vấn đề **nắm giữ giá trị và nắm giữ tham chiếu** (*capturing values and references*) trong **hàm bậc cao** (*higher-order functions*), đặc biệt là các **closure**, lambda, method reference và callback. Hàm bậc cao có thể nhận một hàm làm đối số hoặc trả về một hàm. Hàm được truyền/trả có thể **sử dụng biến trong phạm vi từ vựng nơi nó được tạo**. Những biến hoặc đối tượng đó có thể tồn tại lâu hơn một lần thực thi của hàm tạo ra callback.

Nếu không phân biệt rõ **giá trị tại thời điểm tạo**, **tham chiếu tới dữ liệu đang thay đổi**, **biến cục bộ**, **field của đối tượng**, và **thời điểm callback được gọi**, chúng ta dễ viết ra logic tưởng như thuần khiết nhưng lại phụ thuộc vào state bên ngoài. Lỗi có thể xuất hiện trong Stream lười, sự kiện UI, cache, xử lý bất đồng bộ và code song song.

Bài thuộc chương **Hàm bậc cao** của module **FUNCTIONAL_PROGRAMMING**. Trong mô hình tư duy lập trình hàm, tính thuần khiết (*purity*), dữ liệu bất biến và khả năng thay thế một biểu thức bằng giá trị của nó (*referential transparency*) giúp ta hợp thành và suy luận về hàm. Chủ đề ở đây không phải “tránh mọi lambda”, mà là biết **callback đang nắm giữ gì, đối tượng nào còn có quyền thay đổi dữ liệu ấy, và ràng buộc đó ảnh hưởng kết quả ra sao**.

Các ví dụ chính dùng **Java 17**. Một số phần đối chiếu **JavaScript/TypeScript** để làm nổi bật rằng cơ chế nắm giữ biến phụ thuộc ngôn ngữ. Code khai báo class cùng `main` được thiết kế chạy độc lập; các snippet ngắn chỉ minh họa khi đã có các biến/hàm tương ứng trong ngữ cảnh.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **hàm bậc cao**, lambda, closure và phạm vi từ vựng (*lexical scope*).
2. Giải thích **captured primitive value** và **captured reference value** trong Java khác nhau ở điểm nào.
3. Hiểu vì sao Java yêu cầu biến cục bộ/parameter được lambda nắm giữ phải là **`final` hoặc `effectively final`**.
4. Phân biệt **gán lại biến tham chiếu** với **sửa trạng thái của đối tượng được tham chiếu**.
5. Phân biệt nắm giữ **biến cục bộ** với truy cập **instance field**, `this` và static field.
6. Hiểu thời điểm đánh giá **bound method reference**, lambda truy cập field động và closure lấy snapshot.
7. Giải thích tại sao callback có cùng chữ ký `Function<T,R>` vẫn có thể **không thuần khiết**.
8. Phân tích tác động của dữ liệu mutable trong `Predicate`, `Supplier`, `Comparator`, `Stream` và các hàm tạo callback.
9. Nhận diện các rủi ro khi callback chạy **muộn, nhiều lần, không chạy hoặc chạy đồng thời**.
10. Dùng **immutable snapshot**, value object, tham số tường minh và **ownership** để làm rõ hợp đồng dữ liệu.
11. Hiểu các vấn đề **data race, visibility, atomicity và safe publication** với callback bất đồng bộ.
12. So sánh chính xác semantics của **Java closure** với **JavaScript `let`/`const`/`var`**.
13. Thiết kế ví dụ nghiệp vụ theo **functional core / imperative shell**, viết unit test có thể tái hiện.
14. Đánh giá khi nào cố ý dùng **live state** là hợp lý và cách công bố điều đó trong API.

## 1. Hàm bậc cao, lambda và closure liên hệ với nhau thế nào?

**Hàm bậc cao** là hàm có thể **nhận hàm làm tham số**, **trả về hàm**, hoặc cả hai.

```java
import java.util.function.Function;

static int applyTwice(
    int input,
    Function<Integer, Integer> transform
) {
    return transform.apply(transform.apply(input));
}

int answer = applyTwice(3, x -> x + 1);
System.out.println(answer); // 5
```

Ở đây:

- `applyTwice` là hàm bậc cao vì nhận đối số có hành vi gọi được.
- `x -> x + 1` là một lambda biểu diễn một phép biến đổi.
- Lambda **không cần nắm giữ** biến bên ngoài: mọi dữ kiện cần thiết đều đến từ `x` và hằng số trong biểu thức.

Khi lambda dùng một giá trị từ **phạm vi bên ngoài**, nó có tính chất của **closure**:

```java
import java.util.function.IntUnaryOperator;

static IntUnaryOperator addBy(int amount) {
    return x -> Math.addExact(x, amount);
}

IntUnaryOperator addFive = addBy(5);
System.out.println(addFive.applyAsInt(10)); // 15
```

Hàm `addBy` đã trả về trước khi `addFive` được gọi, nhưng `addFive` vẫn có dữ kiện `amount = 5`. Trong Java, giá trị biến cục bộ `amount` được callback nắm giữ để dùng về sau.

### 1.1. Phạm vi từ vựng không phải phạm vi thời gian

`amount` được khai báo ở **hàm tạo callback**. Lambda có thể được gọi ở thời điểm khác và từ một hàm khác. Một cách vẽ:

```text
addBy(5) được gọi
      |
      v
  amount = 5
      |
      v
  tạo callback x -> x + amount
      |
  addBy đã trả về
      |
      v
  gọi callback(10) về sau
      |
      v
  vẫn có dữ kiện amount = 5
      |
      v
     15
```

`Closure` không phải một “ảnh chụp tự động mọi thứ xung quanh”. Nó chỉ sử dụng các biến/giá trị mà biểu thức cần, và **cách nắm giữ dữ liệu cụ thể phụ thuộc ngôn ngữ**.

### 1.2. Bản thân closure không có nghĩa dữ liệu bất biến

Hai callback đều có kiểu `IntUnaryOperator`:

```java
IntUnaryOperator pure =
    x -> x + 5;

IntUnaryOperator withExternalState =
    x -> x + settings.currentBonus();
```

Đoạn thứ hai là snippet: `settings` là đối tượng trong ứng dụng. Nó có thể thay đổi `currentBonus()` theo thời gian. Kiểu `IntUnaryOperator` không tự chứng minh tính thuần khiết; cần kiểm tra **state mà callback thực sự đọc**, không chỉ chữ ký.

### 1.3. Ba thời điểm cần phân biệt

| Thời điểm | Điều gì xảy ra? | Câu hỏi kiểm tra |
| --- | --- | --- |
| **Tạo closure** | Biểu thức lambda/method reference được tạo | Dữ kiện nào được nắm giữ lúc này? |
| **Thay đổi môi trường** | Caller hoặc thread khác thay state | Ai còn alias có quyền sửa? |
| **Gọi callback** | Hàm được thực thi | Callback dùng snapshot cũ hay đọc trạng thái hiện tại? |

Không phân biệt ba thời điểm này là nguyên nhân chính của các lỗi “cùng một callback nhưng kết quả thay đổi”.

## 2. Biến cục bộ trong Java: giữ giá trị khi lambda được tạo

Trong Java, một lambda tham chiếu tới **biến cục bộ** hoặc **tham số** của phạm vi bao ngoài chỉ hợp lệ khi biến ấy là **`final` hoặc `effectively final`**.

*Effectively final* nghĩa là biến **không bị gán lại sau lần gán/khởi tạo hợp lệ**, ngay cả khi không viết từ khóa `final`.

### 2.1. Nắm giữ một giá trị nguyên thủy

```java
import java.util.function.IntUnaryOperator;

public class PrimitiveCaptureDemo {
    static IntUnaryOperator addOffset(int offset) {
        // offset là tham số được dùng nhưng không bị gán lại.
        return x -> x + offset;
    }

    public static void main(String[] args) {
        IntUnaryOperator plusTen = addOffset(10);
        IntUnaryOperator plusTwenty = addOffset(20);

        System.out.println(plusTen.applyAsInt(3));    // 13
        System.out.println(plusTwenty.applyAsInt(3)); // 23
    }
}
```

Mỗi lần `addOffset` tạo callback với một **giá trị tham số** tương ứng. Việc tạo một closure sau đó với tham số khác không thay đổi callback đã tạo trước.

Ở cấp semantic, hãy hiểu: `offset` kiểu `int` không phải một ô mutable có thể bị callback khác đổi sau khi hàm tạo trả về. Lambda nắm giữ **giá trị cần để thực thi**. Không cần giả định Java bắt buộc tạo một object closure riêng theo một layout bộ nhớ cụ thể: JIT và runtime có quyền tối ưu implementation nếu vẫn giữ semantics.

### 2.2. `final` tường minh và effectively final

```java
import java.util.function.IntPredicate;

final int thresholdA = 10;
IntPredicate aboveA = x -> x > thresholdA;

int thresholdB = 20; // effectively final.
IntPredicate aboveB = x -> x > thresholdB;

System.out.println(aboveA.test(15)); // true
System.out.println(aboveB.test(15)); // false
```

Ở đây cả hai biến đều đủ điều kiện nắm giữ. Từ khóa `final` có thể làm ý định rõ hơn, nhưng **không phải điều kiện duy nhất**: điều kiện của compiler là tính effectively final hoặc final theo đúng luật.

### 2.3. Gán lại biến cục bộ làm capture không hợp lệ

```java
// Mẫu không biên dịch:
//
// int threshold = 10;
// IntPredicate above = x -> x > threshold;
// threshold = 20;
//
// Lỗi: local variable referenced from a lambda
// expression must be final or effectively final.
```

Compiler không cho callback nắm giữ biến cục bộ `threshold` trong ví dụ vì nó **bị gán lại** sau đó.

Điều này không có nghĩa compiler sẽ tự tạo snapshot nếu ta cần thay đổi ngưỡng. Chúng ta phải **thiết kế tường minh**:

```java
int editableThreshold = 10;
final int capturedThreshold = editableThreshold;

IntPredicate snapshotPredicate =
    x -> x > capturedThreshold;

editableThreshold = 20;
System.out.println(snapshotPredicate.test(15)); // true
```

`capturedThreshold` giữ giá trị 10. Sau khi `editableThreshold` đổi thành 20, callback vẫn dùng **10** vì nó không đọc biến editable nữa.

### 2.4. Điều kiện effectively final không đòi gán ngay ở khai báo

```java
import java.util.function.Supplier;

int selected;
if (usePrimary) {
    selected = 10;
} else {
    selected = 20;
}

Supplier<Integer> read = () -> selected;
```

Đây là snippet: `usePrimary` là một boolean đã có. Java có thể xem `selected` effectively final khi **mỗi đường đi gán đúng một lần trước khi dùng**, không có gán lại về sau. Cần phân biệt với code có thể gán lần thứ hai sau khi biến đã khởi tạo; code đó không đủ điều kiện capture.

## 3. Với đối tượng, Java nắm giữ **giá trị tham chiếu**, không deep-copy dữ liệu

Đây là điểm tinh tế nhất:

> Khi lambda Java dùng một biến cục bộ kiểu tham chiếu, nó giữ **giá trị tham chiếu** tới object. Nó không tự tạo bản sao trạng thái object đó.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Supplier;

public class ReferenceCaptureDemo {
    public static void main(String[] args) {
        List<String> names =
            new ArrayList<>(List.of("An"));

        Supplier<Integer> count = () -> names.size();

        System.out.println(count.get()); // 1
        names.add("Bình");
        System.out.println(count.get()); // 2
    }
}
```

`names` không bị **gán lại**, nên effectively final. Nhưng `ArrayList` mà nó trỏ tới **được phép thay đổi**. Callback giữ cùng tham chiếu tới list và mỗi lần gọi lại đọc `size()` ở trạng thái hiện thời.

```text
  local names ─────────┐
                       │
                       ▼
                ArrayList ["An"]
                       ▲
                       │
  Supplier count ──────┘

  names.add("Bình")
        |
        v
  ArrayList ["An", "Bình"]
        |
  count.get() == 2
```

### 3.1. Phân biệt ba hành động

| Hành động | Được phép với local bị lambda capture? | Ảnh hưởng đến callback |
| --- | --- | --- |
| `names = otherList` | **Không**, vì mất effectively final | Java từ chối ở compile-time |
| `names.add("B")` | **Có**, vì không gán lại biến `names` | Callback dùng cùng object đã thay đổi |
| `names.get(0)` | **Có** | Callback chỉ đọc dữ liệu hiện thời |

Điều kiện effectively final **không** đồng nghĩa object bất biến, cũng không tự đảm bảo thread safety.

### 3.2. Một closure có thể ghi vào object chung

```java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Consumer;

List<String> history = new ArrayList<>();
Consumer<String> append = value -> history.add(value);

append.accept("A");
append.accept("B");

System.out.println(history); // [A, B]
```

Callback này có side effect: nó **sửa state mà caller giữ alias**. Điều đó có thể là chủ đích trong một bộ xử lý tuần tự, nhưng không được gọi nó là pure function chỉ vì viết dưới dạng lambda.

### 3.3. Vì sao nắm giữ reference không phải nắm giữ “biến tham chiếu có thể đổi”?

Trong Java:

```java
// Biên dịch hợp lệ: đây là bound method reference,
// không phải lambda dùng local original trong body:
//
// List<String> original = new ArrayList<>();
// Supplier<Integer> count = original::size;
// original = new ArrayList<>();
```

Khi `original` là biến cục bộ được dùng trong một lambda thông thường, gán lại sẽ vi phạm effectively final. Đối với bound method reference `original::size`, biểu thức nhận phía trước `::` được đánh giá khi tạo method reference; **việc gán lại local phía sau có thể có semantics khác với lambda**. Sự khác biệt này sẽ được phân tích chính xác ở mục 7; đừng suy cùng một quy tắc capture từ hai cú pháp khác nhau.

### 3.4. Hai list khác nhau vẫn có thể giữ chung phần tử mutable

```java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Supplier;

final class MutableScore {
    int points;
    MutableScore(int points) {
        this.points = points;
    }
}

MutableScore score = new MutableScore(10);
List<MutableScore> first = new ArrayList<>(List.of(score));
List<MutableScore> second = new ArrayList<>(first);

Supplier<Integer> readFirst =
    () -> first.get(0).points;

second.get(0).points = 99;
System.out.println(readFirst.get()); // 99
```

`first` và `second` là **hai object List khác nhau**, nhưng cùng tham chiếu tới `score`. Shallow copy chỉ sao chép reference phần tử. Lambda đọc `first` vẫn quan sát mutation xảy ra qua `second`.

## 4. Capture snapshot so với capture live reference

Hai callback có thể cùng kiểu, cùng tham số, nhưng giữ **những mối quan hệ với dữ liệu khác nhau**.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Supplier;

public class SnapshotVsLiveDemo {
    public static void main(String[] args) {
        List<String> editable =
            new ArrayList<>(List.of("A"));

        Supplier<Integer> live = editable::size;

        List<String> frozen = List.copyOf(editable);
        Supplier<Integer> snapshot = frozen::size;

        editable.add("B");

        System.out.println(live.get());     // 2
        System.out.println(snapshot.get()); // 1
    }
}
```

`live` giữ reference tới list mutable hiện tại; `snapshot` giữ reference tới một **snapshot cấu trúc** độc lập theo contract `List.copyOf`.

### 4.1. Snapshot tham số primitive

```java
import java.util.function.IntPredicate;

int activeMin = 18;
final int minAtCreation = activeMin;
IntPredicate eligible = age -> age >= minAtCreation;

activeMin = 21;
System.out.println(eligible.test(19)); // true
```

Đây là “giữ ngưỡng khi callback được tạo” theo **giá trị**.

### 4.2. Snapshot của field tại thời điểm tạo callback

```java
import java.util.function.IntPredicate;

final class Limits {
    private int minAge = 18;

    IntPredicate captureNow() {
        int snapshot = minAge;
        return age -> age >= snapshot;
    }

    IntPredicate readCurrent() {
        return age -> age >= minAge;
    }

    void changeMinAge(int value) {
        minAge = value;
    }
}

Limits limits = new Limits();
IntPredicate oldRule = limits.captureNow();
IntPredicate liveRule = limits.readCurrent();

limits.changeMinAge(21);
System.out.println(oldRule.test(19));  // true
System.out.println(liveRule.test(19)); // false
```

`captureNow` chụp **giá trị `minAge`** vào biến local. `readCurrent` truy cập **field thông qua instance** lúc callback chạy. Cả hai code hợp lệ, nhưng **hợp đồng thời gian khác nhau**.

### 4.3. Bảng lựa chọn

| Nhu cầu | Cách thiết kế | Tính chất |
| --- | --- | --- |
| Quy tắc cố định cho cả phiên xử lý | Capture primitive/value object immutable | Các lần gọi dùng cùng dữ kiện |
| Luôn áp dụng cấu hình hiện tại | Callback đọc live config ở thời điểm thực thi | Output phụ thuộc thời gian/state ngoài |
| Lưu dữ liệu để replay/test | Capture immutable snapshot có version | Kết quả dễ tái hiện |
| Trạng thái cần thay đổi có chủ đích | Đưa state qua tham số hoặc một state holder có ownership | Tránh phụ thuộc ẩn |
| Chia sẻ dữ liệu trong nhiều thread | Immutable snapshot + safe publication | Giảm race do writer sửa object chung |

**Không phải live state luôn sai.** Một nút UI “hiển thị số thông báo mới nhất” có thể cố ý đọc dữ liệu hiện tại. Sai lầm là **không công bố** callback đang dùng snapshot hay live state và sau đó suy luận nó là pure.

## 5. Hàm bậc cao che giấu hay làm rõ phụ thuộc?

Xét helper dùng một predicate:

```java
import java.util.List;
import java.util.function.Predicate;

static <T> List<T> select(
    List<T> input,
    Predicate<? super T> predicate
) {
    return input.stream()
        .filter(predicate)
        .toList();
}
```

Signature cho biết `select` **nhận hành vi kiểm tra**. Nhưng nó không nói predicate có nắm giữ một list mutable, clock, database hoặc bộ đếm.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Predicate;

List<String> blocked =
    new ArrayList<>(List.of("X"));
Predicate<String> allowed =
    sku -> !blocked.contains(sku);

List<String> input = List.of("X", "Y");
System.out.println(select(input, allowed)); // [Y]

blocked.clear();
System.out.println(select(input, allowed)); // [X, Y]
```

Input list và callback reference không đổi; **trạng thái bị callback đọc** đã thay đổi qua alias `blocked`. Muốn chức năng theo kiểu pure/đáng tái hiện, ta cần biến dữ kiện phụ thuộc thành **giá trị tường minh**.

### 5.1. Factory nắm giữ snapshot

```java
import java.util.List;
import java.util.Set;
import java.util.function.Predicate;

static Predicate<String> allowExcept(Set<String> blocked) {
    Set<String> fixed = Set.copyOf(blocked);
    return sku -> !fixed.contains(sku);
}
```

`Set.copyOf` cho snapshot cấu trúc của tập khóa `String`, miễn nguồn ổn định khi copy và các phần tử tuân thủ hợp đồng của Set. Nó cũng loại các duplicate theo ngữ nghĩa tập hợp, vì thế chỉ phù hợp khi **membership**, không phải bội số/thứ tự, là dữ kiện cần giữ.

### 5.2. Hoặc truyền context thành tham số

```java
import java.util.Set;

static boolean isAllowed(String sku, Set<String> blocked) {
    return !blocked.contains(sku);
}
```

`isAllowed` không cần capture gì. Khi caller đưa một snapshot bất biến, kết quả xác định theo hai giá trị input. Cách này thường dễ test và dễ đánh giá sự phụ thuộc hơn một predicate đọc static global state.

### 5.3. Lựa chọn không chỉ là cú pháp

Cả hai thiết kế có thể đúng:

```java
Predicate<String> rule = allowExcept(blockedSnapshot);
boolean a = rule.test("X");
boolean b = isAllowed("X", blockedSnapshot);
```

Factory hữu ích khi phải đưa một callback tới API yêu cầu `Predicate`, trong khi truyền context tường minh hữu ích khi ta kiểm soát toàn bộ API. **Quan trọng là không để mutable alias bị giấu như một phụ thuộc không được công bố**.

## 6. Biến cục bộ khác field của đối tượng và `this`

Quy tắc effectively final chỉ áp dụng cho **local variables và parameters bị capture**, không có nghĩa Java cấm lambda đọc một **instance field** đang thay đổi.

```java
import java.util.function.IntPredicate;

public class FieldCaptureDemo {
    private int threshold = 10;

    IntPredicate currentRule() {
        return value -> value > threshold;
    }

    void setThreshold(int threshold) {
        this.threshold = threshold;
    }

    public static void main(String[] args) {
        FieldCaptureDemo config = new FieldCaptureDemo();
        IntPredicate predicate = config.currentRule();

        System.out.println(predicate.test(15)); // true
        config.setThreshold(20);
        System.out.println(predicate.test(15)); // false
    }
}
```

`currentRule` không capture biến local `threshold`, mà body của lambda truy cập **field qua instance bao quanh**, về ý tưởng tương đương `this.threshold`. Vì `config` vẫn tồn tại và field được sửa, callback đọc giá trị mới.

### 6.1. Nắm giữ `this` có thể kéo dài vòng đời của cả object

```java
import java.util.function.Supplier;

final class Dashboard {
    private String title = "Orders";

    Supplier<String> titleReader() {
        return () -> this.title;
    }

    void rename(String next) {
        this.title = next;
    }
}
```

Callback `titleReader()` sử dụng `this`, nên khi một nơi giữ callback, về mặt quan hệ tham chiếu nó còn giữ đường truy cập tới `Dashboard`. Trong ứng dụng có listener/callback được lưu dài hạn, điều này có thể gây **vòng đời dài hơn mong đợi** (ví dụ một UI component không được giải phóng vì event bus còn giữ listener). Java GC có thể thu hồi chu trình không còn reachable, nhưng nếu event bus sống lâu vẫn reachable tới callback và dashboard thì đối tượng vẫn có thể được giữ.

Nếu chỉ cần tiêu đề tại lúc đăng ký, capture `String` snapshot:

```java
Supplier<String> fixedTitleReader() {
    String titleAtRegistration = title;
    return () -> titleAtRegistration;
}
```

### 6.2. `this` trong lambda và anonymous class không giống nhau

```java
public class ThisScopeDemo {
    private final String id = "outer";

    Runnable lambda() {
        return () -> System.out.println(this.id);
    }

    Runnable anonymous() {
        return new Runnable() {
            private final String id = "inner";

            @Override
            public void run() {
                System.out.println(this.id);
            }
        };
    }

    public static void main(String[] args) {
        ThisScopeDemo demo = new ThisScopeDemo();
        demo.lambda().run();    // outer
        demo.anonymous().run(); // inner
    }
}
```

Trong lambda, `this` giữ nghĩa của **instance bao ngoài** ở phạm vi từ vựng. Trong anonymous class, `this` chỉ **instance của anonymous class**. Sự khác nhau quan trọng khi callback dùng instance state, logger hoặc method.

### 6.3. Static field là phụ thuộc toàn cục, không phải snapshot cục bộ

```java
import java.util.function.Supplier;

final class GlobalFlag {
    static boolean enabled = false;

    static Supplier<Boolean> liveReader() {
        return () -> enabled;
    }
}
```

Lambda đọc static field hiện thời. Với nhiều thread, nếu state thay đổi cần được quan sát, còn phải thiết kế **visibility/atomicity** phù hợp; không suy rằng giá trị static mutable sẽ tự được thấy nhất quán giữa thread.

### 6.4. Getter có thể trả giá trị tạm hoặc giữ alias mutable

```java
// Hai kiểu phụ thuộc có ý nghĩa khác nhau:
//
// return () -> settings.getLimit();       // đọc live field/state
// int fixed = settings.getLimit();
// return () -> fixed;                     // snapshot số nguyên
```

Mặc dù cả hai cùng trả một `Supplier<Integer>`, cách thứ nhất có thể cho kết quả khác giữa những lời gọi; cách thứ hai giữ giá trị đã đọc khi tạo callback. Với getter có I/O hoặc exception, **thời điểm xảy ra lỗi** cũng đổi nếu chuyển từ đọc lúc thực thi sang snapshot lúc khởi tạo.

## 7. Method reference: **bound receiver** được chọn khi tạo, field có thể được đọc muộn

Java method reference có một số dạng:

| Dạng | Ví dụ | Receiver được chọn khi nào? |
| --- | --- | --- |
| `expression::instanceMethod` | `list::size` | Biểu thức `list` được đánh giá **khi tạo** method reference |
| `Type::instanceMethod` (unbound) | `String::length` | Receiver đến từ **đối số khi gọi** |
| `Type::staticMethod` | `Integer::parseInt` | Không có receiver instance |
| `Type::new` | `ArrayList::new` | Gọi constructor lúc callback được kích hoạt |

Điểm dễ nhầm: việc Java **không cho gán lại local bị lambda capture** không có nghĩa mọi cú pháp chứa một tên local đều là capture biến cục bộ.

### 7.1. Bound method reference có thể được tạo rồi local gán lại

```java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Supplier;

public class BoundReferenceDemo {
    public static void main(String[] args) {
        List<String> chosen =
            new ArrayList<>(List.of("A"));

        Supplier<Integer> originalSize = chosen::size;

        // Hợp lệ: method reference đã lấy receiver object
        // khi biểu thức chosen::size được đánh giá.
        chosen = new ArrayList<>(List.of("X", "Y", "Z"));

        System.out.println(originalSize.get()); // 1
        System.out.println(chosen.size());       // 3
    }
}
```

`originalSize` giữ receiver **list cũ**, không tự chuyển sang list mới chỉ vì tên local `chosen` được gán lại.

### 7.2. Lambda capture local gán lại như vậy là không hợp lệ

```java
// Không biên dịch:
//
// List<String> chosen = new ArrayList<>(List.of("A"));
// Supplier<Integer> originalSize = () -> chosen.size();
// chosen = new ArrayList<>(List.of("X", "Y", "Z"));
```

Ở đây lambda body tham chiếu tới biến cục bộ `chosen` và biến bị gán lại, nên vi phạm effectively final.

### 7.3. Bound reference trên field và lambda đọc field

```java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Supplier;

public class ReceiverTimingDemo {
    private List<String> current =
        new ArrayList<>(List.of("A"));

    Supplier<Integer> fixedReceiver() {
        return current::size;
    }

    Supplier<Integer> currentField() {
        return () -> current.size();
    }

    void replace(List<String> next) {
        current = new ArrayList<>(next);
    }

    public static void main(String[] args) {
        ReceiverTimingDemo state = new ReceiverTimingDemo();

        Supplier<Integer> fixed = state.fixedReceiver();
        Supplier<Integer> live = state.currentField();

        state.replace(List.of("X", "Y", "Z"));

        System.out.println(fixed.get()); // 1
        System.out.println(live.get());  // 3
    }
}
```

`fixedReceiver` đánh giá `current` lúc tạo reference và giữ **object list cũ**. `currentField` đọc field `current` mỗi khi gọi, nên theo **object list mới**.

Nếu ta **sửa list cũ** qua một alias khác, `fixed` vẫn thấy thay đổi của list cũ; “fixed receiver” không đồng nghĩa “fixed content”.

### 7.4. Null receiver: thời điểm ném ngoại lệ khác nhau

```java
import java.util.List;
import java.util.function.Supplier;

List<String> missing = null;

// Supplier<Integer> bound = missing::size;
// Dạng bound có thể ném NullPointerException ngay lúc
// đánh giá biểu thức method reference này.

Supplier<Integer> deferred = () -> missing.size();
// Chỉ ném NullPointerException khi gọi deferred.get().
```

Đây là khác biệt **quan sát được về thời điểm lỗi**, không chỉ về cú pháp. Khi chuyển lambda thành method reference để “code ngắn hơn”, cần xét receiver, giá trị `null` và lúc đánh giá.

### 7.5. Method reference không tạo immutable snapshot

```java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Supplier;

List<String> data = new ArrayList<>(List.of("A"));
Supplier<Integer> count = data::size;

data.add("B");
System.out.println(count.get()); // 2
```

Đây là ví dụ bound receiver **vẫn đọc trạng thái mutable mới** của object cũ. Nhớ tách hai câu hỏi: **receiver nào?** và **receiver ấy còn mutable không?**

## 8. Closure trong vòng lặp: giá trị từng lượt hay một biến dùng chung?

Khi tạo nhiều callback trong một vòng lặp, ta thường muốn mỗi callback giữ **giá trị ứng với lần lặp đó**.

### 8.1. Java: tạo biến local riêng cho từng lượt

```java
import java.util.ArrayList;
import java.util.List;
import java.util.function.IntSupplier;

public class LoopCaptureDemo {
    public static void main(String[] args) {
        List<IntSupplier> callbacks = new ArrayList<>();

        for (int i = 0; i < 3; i++) {
            int indexAtThisIteration = i;
            callbacks.add(() -> indexAtThisIteration);
        }

        System.out.println(callbacks.get(0).getAsInt()); // 0
        System.out.println(callbacks.get(1).getAsInt()); // 1
        System.out.println(callbacks.get(2).getAsInt()); // 2
    }
}
```

Mỗi lần lặp tạo một local `indexAtThisIteration` đủ điều kiện effectively final; mỗi callback nắm giữ giá trị đó. Không cần dùng mảng mutable chỉ để “vượt qua” compiler.

### 8.2. Trực tiếp capture biến `i` của vòng `for` không hợp lệ

```java
// Không biên dịch:
//
// for (int i = 0; i < 3; i++) {
//     callbacks.add(() -> i);
// }
```

Vì `i++` **gán lại** biến `i` qua các lượt, nó không effectively final.

### 8.3. Enhanced `for` có biến từng lượt theo semantics phù hợp

```java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Supplier;

List<Supplier<String>> callbacks = new ArrayList<>();
for (String name : List.of("An", "Bình", "Chi")) {
    callbacks.add(() -> name);
}

System.out.println(callbacks.get(0).get()); // An
System.out.println(callbacks.get(1).get()); // Bình
System.out.println(callbacks.get(2).get()); // Chi
```

Ở enhanced `for`, biến phần tử dùng cho từng lượt có thể được capture nếu không bị gán lại trong body; hành vi này khác với biến chỉ số `i` của basic `for` bị cập nhật qua `i++`.

### 8.4. Không dùng hộp mutable nếu không thật sự cần live state

```java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.IntSupplier;

AtomicInteger current = new AtomicInteger(0);
IntSupplier callback = current::get;

current.set(2);
System.out.println(callback.getAsInt()); // 2
```

`AtomicInteger` nắm giữ trạng thái **có thể đổi**, không tạo giá trị riêng cho từng lượt. Nó phù hợp khi cần một “live counter” có concurrency semantics cụ thể; nhưng nếu cần mỗi callback giữ một index cố định, snapshot local đơn giản, rõ ràng hơn.

## 9. JavaScript/TypeScript: capture **binding** và vòng lặp `var`/`let`

Không nên áp nguyên xi quy tắc Java effectively final cho JavaScript. Trong JavaScript, closure có thể nắm giữ **lexical binding** mà giá trị được gán lại về sau.

### 9.1. `let`: callback thấy giá trị binding mới

```js
let threshold = 10;
const eligible = age => age >= threshold;

console.log(eligible(15)); // true
threshold = 20;
console.log(eligible(15)); // false
```

Lambda JS đọc cùng **binding `threshold`** mỗi lần chạy. Đây là **live binding** ở cấp biến, khác với quy tắc capture local effectively final của Java.

### 9.2. Capture một giá trị snapshot trong JS

```js
let threshold = 10;
const atCreation = threshold;
const eligible = age => age >= atCreation;

threshold = 20;
console.log(eligible(15)); // true
```

`atCreation` giữ number 10. Dùng `const` cho nó ngăn gán lại binding nhưng không liên quan deep immutability của object, vì ở đây dữ liệu là primitive number.

### 9.3. `var` trong vòng lặp: các callback cùng đọc một binding

```js
const callbacks = [];
for (var i = 0; i < 3; i++) {
  callbacks.push(() => i);
}

console.log(callbacks.map(fn => fn())); // [3, 3, 3]
```

`var` trong ví dụ tạo binding dùng chung theo scope function/global, nên khi chạy callbacks sau vòng lặp, `i` đã là 3.

### 9.4. `let` trong vòng lặp tạo binding riêng theo lượt

```js
const callbacks = [];
for (let i = 0; i < 3; i++) {
  callbacks.push(() => i);
}

console.log(callbacks.map(fn => fn())); // [0, 1, 2]
```

`let` của vòng `for` trong JavaScript có **binding riêng theo lượt** theo ngữ nghĩa ngôn ngữ, nên callback giữ kết quả mong đợi. Điều này khác với Java, nơi ta thường tạo biến local effectively final `int index = i` để có cùng ý định.

### 9.5. `const` không làm object bất biến

```js
const config = { threshold: 10 };
const eligible = age => age >= config.threshold;

config.threshold = 20;
console.log(eligible(15)); // false
```

`config` không thể bị gán lại, nhưng object mà nó tham chiếu vẫn sửa được. Tương tự Java `final List`: **ràng buộc về tên/tham chiếu không đồng nghĩa ràng buộc về trạng thái object**.

### 9.6. TypeScript `readonly` chủ yếu là ràng buộc type

```ts
type Rules = { readonly minAge: number };

const editable = { minAge: 18 };
const readonlyView: Rules = editable;
const eligible = (age: number) => age >= readonlyView.minAge;

editable.minAge = 21;
console.log(eligible(19)); // false
```

`readonlyView.minAge = 21` sẽ bị type checker từ chối, nhưng `editable` vẫn là alias mutable tới object runtime. `readonly` trong TypeScript không tự deep-freeze object. Để callback ổn định, phải kiểm soát ownership hoặc snapshot thành một value object.

### 9.7. Không biến khác biệt ngôn ngữ thành định kiến

| Tình huống | Java 17 | JavaScript/TypeScript |
| --- | --- | --- |
| Local primitive capture rồi gán lại local | Lambda **không hợp lệ** nếu mất effectively final | Closure có thể đọc binding `let` mới |
| Capture local reference tới object mutable | Giữ giá trị tham chiếu; object có thể đổi | Giữ binding/object reference; object có thể đổi |
| Biến vòng basic `for` thay đổi qua `i++` | Không capture trực tiếp `i` | `var` thường chung binding; `let` có per-iteration binding |
| `final`/`const`/`readonly` | Không tự đóng băng object | Không tự đóng băng object |
| Muốn snapshot | Tạo final/effectively-final value hoặc immutable copy | Tạo snapshot value/copy hoặc immutable representation |

Để suy luận đúng một closure, cần biết **quy tắc phạm vi/capture của ngôn ngữ** và **hợp đồng mutability của dữ liệu**, không chỉ nhìn ký hiệu `=>` hay `->`.

## 10. Stream lười: thời điểm tạo pipeline khác thời điểm callback đọc state

Java Stream có các **intermediate operations** như `map`, `filter`, `peek` được thực hiện **lười**. Một callback có thể được tạo lúc trạng thái còn là A nhưng chỉ được gọi khi có **terminal operation** vào thời điểm trạng thái đã là B.

### 10.1. Thay đổi cấu hình trước terminal operation

```java
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.stream.Stream;

public class LazyCaptureDemo {
    public static void main(String[] args) {
        AtomicInteger minimum = new AtomicInteger(10);
        List<Integer> input = List.of(5, 15, 25);

        Stream<Integer> pipeline = input.stream()
            .filter(value -> value >= minimum.get());

        minimum.set(20);

        System.out.println(pipeline.toList()); // [25]
    }
}
```

`minimum` là **một object được lambda nắm giữ tham chiếu**. `filter` không chạy ngay khi dòng `pipeline` được tạo; lúc `toList` tiêu thụ, nó gọi `minimum.get()` và đọc giá trị mới là 20.

`AtomicInteger` giúp đọc/ghi giá trị nguyên tử có visibility semantics rõ giữa thread, nhưng **không biến callback thành pure**. Ngay cả trong một thread, output vẫn phụ thuộc lúc cấu hình được sửa.

### 10.2. Lấy snapshot trước khi tạo pipeline

```java
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.stream.Stream;

AtomicInteger minimum = new AtomicInteger(10);
List<Integer> input = List.of(5, 15, 25);

final int fixedMinimum = minimum.get();
Stream<Integer> pipeline = input.stream()
    .filter(value -> value >= fixedMinimum);

minimum.set(20);
System.out.println(pipeline.toList()); // [15, 25]
```

Lần này callback sử dụng **giá trị 10** được đọc lúc tạo pipeline. Điều đó làm kết quả ổn định theo **quy tắc của phiên xử lý**, miễn input cũng ổn định.

### 10.3. Không thay đổi source collection khi Stream đang sử dụng nó

```java
// Phản mẫu:
//
// List<String> source = new ArrayList<>(List.of("A", "B"));
// Stream<String> pipeline = source.stream().map(String::strip);
// source.add("C"); // Can thiệp nguồn trước terminal.
// List<String> result = pipeline.toList();
```

Stream khuyến khích hàm callback **non-interfering** và không sửa nguồn trong quá trình traversal. Việc mutation source sau khi tạo Stream có những chi tiết về late binding và fail-fast tùy nguồn/operation, nhưng **không nên dựa vào output cụ thể như một hợp đồng tối ưu hóa**. Hãy chụp snapshot đầu vào nếu cần nhất quán, hoặc chỉ tạo/tiêu thụ Stream sau khi nguồn đã ổn định.

### 10.4. `count()` có thể bỏ qua callback không cần thiết

```java
import java.util.List;

long n = List.of("A", "B", "C").stream()
    .map(value -> {
        System.out.println("mapped: " + value);
        return value.toLowerCase();
    })
    .count();

System.out.println(n); // 3
```

Với nguồn có kích thước biết trước và `map` không làm đổi số phần tử, `count()` **có thể lấy kích thước mà không duyệt mapper**. Do đó:

- Lambda không được coi là lời hứa **sẽ chạy đúng một lần** cho mọi phần tử.
- Nếu đặt audit/email/database write vào `map`, nó có thể bị bỏ qua.
- Việc nắm giữ tham chiếu mutable còn khiến side effect phụ thuộc thời điểm chạy **nếu callback được gọi**.

**Suy luận theo kết quả được terminal cam kết, không theo số lần gọi callback trung gian.**

### 10.5. Short-circuit làm số lần đọc live state thay đổi

```java
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;

AtomicInteger calls = new AtomicInteger();

boolean any = List.of(1, 2, 3, 4, 5).stream()
    .anyMatch(value -> {
        calls.incrementAndGet();
        return value == 2;
    });

System.out.println(any); // true
```

Với pipeline tuần tự, `anyMatch` chỉ cần xét đến phần tử thỏa đầu tiên. Trong pipeline song song có thể gọi predicate trên những phần tử khác nhau, vì vậy **không nên dùng `calls` làm số liệu nghiệp vụ độc lập với mode thực thi**. `AtomicInteger` chỉ bảo vệ những lần tăng thực sự xảy ra; nó không bảo đảm mọi callback được gọi.

## 11. `Predicate`, `Function`, `Supplier` và `Consumer` có bẫy capture khác nhau

Những giao diện hàm chuẩn của Java giúp chuyển hành vi thành tham số, nhưng **không bảo đảm hành vi thuần khiết**.

| Giao diện | Vai trò | Ví dụ state có thể bị capture | Rủi ro |
| --- | --- | --- | --- |
| `Predicate<T>` | Kiểm tra điều kiện | Ngưỡng, tập mã bị chặn | Kết quả lọc phụ thuộc thời gian |
| `Function<T,R>` | Biến đổi giá trị | Tỷ giá, cấu hình | Mapper trả kết quả khác hoặc gây side effect |
| `Supplier<T>` | Cung cấp giá trị theo lần gọi | Danh sách, clock, cache | Cùng lời gọi không tham số cho kết quả khác |
| `Consumer<T>` | Thực hiện hành động | Accumulator, logger, repository | Mutation/IO, thứ tự và lỗi |
| `Comparator<T>` | So sánh thứ tự | Trọng số/xếp hạng mutable | Quan hệ so sánh đổi trong khi sort |
| `UnaryOperator<T>` | Biến đổi cùng kiểu | Trạng thái đếm, cấu hình | Không còn là phép biến đổi thuần |

### 11.1. `Supplier` có thể là “live reader”

```java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Supplier;

List<String> messages = new ArrayList<>();
Supplier<Integer> unreadCount = messages::size;

messages.add("hello");
System.out.println(unreadCount.get()); // 1

messages.clear();
System.out.println(unreadCount.get()); // 0
```

Đây là hành vi hợp lệ nếu API nói “đọc số hiện tại”. Nhưng nếu đang tính **snapshot báo cáo tháng trước**, callback đọc list sống này là phụ thuộc không mong muốn.

### 11.2. `Function` có thể giữ giá trị cấu hình thay đổi

```java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.IntUnaryOperator;

AtomicInteger multiplier = new AtomicInteger(2);
IntUnaryOperator scale = x -> x * multiplier.get();

System.out.println(scale.applyAsInt(10)); // 20
multiplier.set(3);
System.out.println(scale.applyAsInt(10)); // 30
```

Từ góc độ kiểu, `scale` là một hàm một ngôi; từ góc độ hành vi, **cùng đối số 10 không cho cùng kết quả qua thời gian**. Nếu cần tính thuần, dùng immutable multiplier đưa vào factory hoặc input tường minh.

### 11.3. `Consumer` là nơi dễ xuất hiện shared mutation nhất

```java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Consumer;

List<String> output = new ArrayList<>();
Consumer<String> add = output::add;

add.accept("A");
add.accept("B");
```

Đây là **mutable accumulator**. Trong một bước tuần tự có owner rõ, nó có thể hợp lý; trong parallel pipeline, việc nhiều callback gọi `ArrayList.add` đồng thời là một rủi ro data race.

### 11.4. `Comparator` phải nhất quán trong phép sắp xếp

```java
import java.util.Comparator;
import java.util.Map;

Map<String, Integer> priorities = Map.of(
    "A", 1,
    "B", 2
);

Comparator<String> byPriority =
    Comparator.comparingInt(priorities::get);
```

Với `Map.of` chứa dữ liệu bất biến, comparator có thứ tự ổn định cho các khóa đã biết. Nếu thay bằng `HashMap` mutable đang bị sửa khi sort, comparator có thể đọc các giá trị khác nhau giữa các lần so sánh. Điều này có thể phá yêu cầu **tính nhất quán của comparator** và làm sort cho kết quả khó đoán hoặc lỗi tùy input/thuật toán.

Không nên “chữa” bằng cách bắt exception trong comparator rồi trả 0: hành vi “hai phần tử bằng nhau” có thể không đúng nghiệp vụ. Hãy tạo snapshot của trọng số hoặc cố định nguồn cho toàn bộ lần sắp xếp.

### 11.5. `andThen`/`compose` không loại bỏ side effects

```java
import java.util.function.Function;

Function<Integer, Integer> doubleIt = x -> x * 2;
Function<Integer, Integer> plusThree = x -> x + 3;

Function<Integer, Integer> pipeline =
    doubleIt.andThen(plusThree);

System.out.println(pipeline.apply(5)); // 13
```

Với hai hàm thuần, kết quả dễ suy luận: \(5\mapsto 10\mapsto 13\). Nếu một giai đoạn đọc mutable reference hoặc ghi log/DB, composition vẫn được phép về mặt kiểu nhưng **không tự tạo tính thuần**.

```java
// Phản mẫu khi coi composition là tự do đổi thứ tự:
// f.andThen(g) không luôn tương đương g.andThen(f).
// Nếu f/g có side effect, đổi thứ tự còn đổi lịch hiệu ứng.
```

## 12. Nắm giữ mutable state trong callback có thể làm mất tính thay thế biểu thức

Xét hai hàm:

```java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.IntUnaryOperator;

IntUnaryOperator fixed = x -> x + 1;

AtomicInteger bonus = new AtomicInteger(1);
IntUnaryOperator dynamic = x -> x + bonus.get();
```

Với `fixed`, nếu chỉ xét phép tính số nguyên trong miền không tràn theo yêu cầu, cùng input luôn cho cùng output. Với `dynamic`, kết quả còn phụ thuộc `bonus` lúc chạy.

### 12.1. Memoization chỉ an toàn khi key đủ biểu diễn dữ liệu ảnh hưởng kết quả

```java
// Sai nếu bonus có thể thay đổi:
// Map<Integer, Integer> cache = new HashMap<>();
// int run(int x) {
//     return cache.computeIfAbsent(x, dynamic::applyAsInt);
// }
```

Kết quả được cache theo `x` nhưng phép tính còn phụ thuộc `bonus`. Khi bonus thay đổi, cache có thể trả kết quả cũ mà không có dấu hiệu. Không phải cache “lỗi”; **key chưa mô tả đủ ngữ nghĩa**.

### 12.2. Cache theo phiên bản dữ liệu

```java
import java.util.Objects;
import java.util.function.IntUnaryOperator;

record PricingRule(long version, int bonus) {
    PricingRule {
        if (version < 0) {
            throw new IllegalArgumentException("Negative version");
        }
    }
}

static IntUnaryOperator forRule(PricingRule rule) {
    Objects.requireNonNull(rule, "rule");
    return x -> Math.addExact(x, rule.bonus());
}
```

Khi `PricingRule` là record bất biến, callback được tạo cho một **rule version cụ thể**. Một cache có thể dùng cặp `(version,input)` khi mỗi version thực sự xác định đủ dữ kiện cho kết quả. Nếu có thêm currency, catalog hay time window ảnh hưởng phép tính, các yếu tố đó cũng phải được đưa vào key/policy.

### 12.3. Không nhầm capture reference với reference identity làm cache key

Hai value object khác reference nhưng chứa cùng dữ kiện có thể cho cùng kết quả; một object mutable giữ nguyên reference nhưng đổi dữ kiện có thể cho kết quả khác. **Identity của reference không tự làm khóa cache đúng ngữ nghĩa**. Hãy dựa vào bất biến giá trị và phiên bản khi cần.

## 13. Capture trong xử lý bất đồng bộ: một callback có thể chạy sau nhiều bước nghiệp vụ

Khi gọi `CompletableFuture.supplyAsync`, callback được cung cấp như một đối tượng hành vi; **công việc có thể chạy sau đó trên worker khác**. Vì vậy phải quyết định cần dùng **dữ liệu tại thời điểm lên lịch** hay **dữ liệu mới nhất lúc chạy**.

### 13.1. Snapshot dữ kiện trước khi lên lịch

```java
import java.util.List;
import java.util.concurrent.CompletableFuture;

public class AsyncSnapshotDemo {
    record Request(String id, List<String> tags) {
        Request {
            tags = List.copyOf(tags);
        }
    }

    static CompletableFuture<Integer> countTags(Request request) {
        // Capture một giá trị đã được đóng băng trong record.
        Request fixed = request;
        return CompletableFuture.supplyAsync(
            () -> fixed.tags().size()
        );
    }

    public static void main(String[] args) {
        Request request = new Request(
            "R-1",
            List.of("A", "B")
        );
        System.out.println(countTags(request).join()); // 2
    }
}
```

Ví dụ dùng `List<String>` với `String` bất biến. `Request` có compact constructor copy list, nên trong phạm vi này callback không phụ thuộc một `ArrayList` mutable mà caller vẫn sửa được. **Tên `fixed` không làm một object mutable thành immutable**; an toàn ở đây đến từ **thiết kế `Request`**.

### 13.2. Tránh nắm giữ một mutable buffer mà caller còn quyền sửa

```java
// Phản mẫu với việc không có ranh giới ownership:
//
// List<String> mutable = new ArrayList<>();
// CompletableFuture<Integer> task =
//     CompletableFuture.supplyAsync(mutable::size);
// mutable.add("A");
//
// Kết quả phụ thuộc lúc task chạy và có thể
// có vấn đề visibility khi thiếu đồng bộ thích hợp.
```

Không có hợp đồng nào ở `supplyAsync` đảm bảo callback phải đọc list **trước** hoặc **sau** `mutable.add` của thread gọi; hành vi phụ thuộc scheduling và publication/synchronization. Với `ArrayList`, đọc/ghi đồng thời không được bảo đảm an toàn.

### 13.3. Callback có thể chạy nhiều lần khi retry

```java
// Sơ đồ retry ở tầng ứng dụng:
// for (int attempt = 0; attempt < maxAttempts; attempt++) {
//     try {
//         return callback.get();
//     } catch (TransientFailure e) {
//         // Thử lại.
//     }
// }
```

Nếu callback capture mutable counter hoặc gửi email, retry có thể làm số lần tăng/gửi **khác một lần**. Muốn retry an toàn, tách **phép quyết định thuần khiết** và **hiệu ứng có idempotency key**, hoặc định nghĩa rõ at-least-once/exactly-once ở ranh giới phù hợp.

### 13.4. Callback có thể không chạy vì hủy hoặc lỗi trước đó

Trong một pipeline async, một stage có thể bị hủy, thất bại ở upstream hoặc không được lên lịch theo cách ta mong. Không đặt một hành động bắt buộc (ví dụ release resource ngoài scope, audit) vào callback chỉ vì “nó nằm ở cuối chain” nếu hợp đồng framework không bảo đảm chạy trong mọi đường.

Với tài nguyên Java, `try-with-resources` hoặc cơ chế lifecycle chuyên biệt là nơi rõ ràng hơn để đảm bảo cleanup; với audit giao dịch, dùng cơ chế có độ bền tương ứng.

## 14. Capture và concurrency: reference cố định không ngăn data race

Một local reference effectively final không giúp đối tượng mutable trở nên thread-safe.

```java
import java.util.ArrayList;
import java.util.List;

List<Integer> values = new ArrayList<>();

List.of(1, 2, 3, 4).parallelStream()
    .forEach(x -> values.add(x));
```

Trong code này, `values` vẫn effectively final, nên lambda được biên dịch. Nhưng nhiều callback có thể cùng gọi `ArrayList.add` trên **cùng object**. `ArrayList` không cung cấp bảo đảm thread safety cho nhiều writer không đồng bộ: có thể mất dữ liệu, trạng thái sai hoặc lỗi.

### 14.1. Data race, visibility và atomicity là ba vấn đề liên quan nhưng khác nhau

- **Data race:** nhiều thread truy cập cùng dữ liệu shared mutable mà không có quan hệ đồng bộ thích hợp, trong đó ít nhất có một thao tác ghi.
- **Visibility:** khi một thread ghi, thread khác có thấy giá trị mới trong giới hạn memory model không?
- **Atomicity:** một thao tác nhiều bước có được quan sát như một đơn vị không thể chen ngang không?

`final` của reference không tự giải quyết các vấn đề này. `AtomicInteger` có atomic read/write/update cho **giá trị nó quản lý**, nhưng không bảo đảm một bộ trạng thái gồm nhiều field có tính nhất quán nguyên tử.

### 14.2. Thay side-effect accumulation bằng Collector có hợp đồng

```java
import java.util.List;

List<Integer> squares = List.of(1, 2, 3, 4)
    .parallelStream()
    .map(x -> x * x)
    .toList();

System.out.println(squares); // [1, 4, 9, 16]
```

Với nguồn List có encounter order, `toList` giữ thứ tự giá trị như đã cam kết. Framework quản lý việc thu kết quả; không cần tạo shared `ArrayList` rồi sửa qua `forEach`.

### 14.3. Cả “đọc live state” cũng có thể tạo snapshot không nhất quán

```java
// Phản mẫu nếu hai field phải thuộc cùng một version:
//
// int min = config.minAge();
// int max = config.maxAge();
// return age -> age >= min && age <= max;
```

Nếu `config` bị writer thay đổi giữa hai lần đọc, `min` và `max` có thể đến từ **hai phiên bản khác nhau**. Biến local sau đó đều effectively final, nhưng **snapshot đầu vào đã không nhất quán**.

Giải pháp là lưu các giá trị liên quan vào **một immutable value object**, publish an toàn theo một reference/transaction có hợp đồng, và đọc đúng một snapshot.

### 14.4. Publish một phiên bản bất biến bằng `AtomicReference`

```java
import java.util.Objects;
import java.util.concurrent.atomic.AtomicReference;
import java.util.function.IntPredicate;

record AgeRange(int min, int max) {
    AgeRange {
        if (min < 0 || max < min) {
            throw new IllegalArgumentException("Invalid range");
        }
    }
}

final class LiveAgeRules {
    private final AtomicReference<AgeRange> current =
        new AtomicReference<>(new AgeRange(18, 65));

    void replace(AgeRange next) {
        current.set(Objects.requireNonNull(next, "next"));
    }

    IntPredicate snapshotRule() {
        AgeRange range = current.get();
        return age ->
            age >= range.min() && age <= range.max();
    }

    IntPredicate liveRule() {
        return age -> {
            AgeRange range = current.get();
            return age >= range.min() && age <= range.max();
        };
    }
}
```

Cả hai callback đều đọc **một `AgeRange` hoàn chỉnh** cho mỗi lần đánh giá predicate. `snapshotRule` đóng băng phiên bản tại lúc tạo callback; `liveRule` lấy phiên bản tại lúc gọi. `AtomicReference` cung cấp visibility và atomic reference update, không tự biến nhiều lệnh commit khác thành transaction.

**Điểm tinh tế:** `liveRule` dùng một lần `current.get()` **trong mỗi lời gọi**. Nếu một stream xử lý 100 bản ghi, các bản ghi khác nhau có thể được kiểm tra theo **các phiên bản khác nhau** nếu rule thay đổi trong lúc stream chạy. Nếu cả batch cần **một phiên bản**, lấy `snapshotRule()` trước khi bắt đầu.

### 14.5. Safe publication của closure cũng cần được xem xét

Nếu tạo một callback chứa reference đến state rồi chuyển nó cho thread khác **qua cơ chế không đồng bộ**, cần một đường **safe publication** để đảm bảo thread nhận thấy các dữ liệu khởi tạo đúng. Các công cụ như `ExecutorService.submit`, `CompletableFuture` và `AtomicReference` có các quan hệ memory consistency theo hợp đồng; việc tự phát tán reference qua một field mutable bình thường không có đồng bộ có thể dẫn đến vấn đề visibility.

Ngay cả sau khi publish đúng, nếu object được capture **vẫn bị writer sửa không đồng bộ**, cần tiếp tục kiểm soát mutation bằng immutable snapshot, synchronization hoặc atomic state. **Publication an toàn ≠ object bất biến về sau.**

### 14.6. `updateAndGet` và callback có thể bị gọi lại

```java
import java.util.concurrent.atomic.AtomicReference;

AtomicReference<AgeRange> current =
    new AtomicReference<>(new AgeRange(18, 65));

current.updateAndGet(old ->
    new AgeRange(old.min() + 1, old.max())
);
```

Updater nên là phép biến đổi **không hiệu ứng bắt buộc**: khi có CAS contention, nó có thể được đánh giá lại. Không gửi email, ghi thanh toán hoặc tăng external counter trong updater rồi giả định tác vụ xảy ra đúng một lần.

## 15. Thiết kế API callback: làm rõ dữ liệu, thời điểm và số lần gọi

Một API nhận `Function` hoặc `Supplier` không nên chỉ mô tả kiểu đầu vào–đầu ra. Nếu callback có thể mang state, cần nói rõ **khi nào và bao nhiêu lần** nó có thể được thực thi.

### 15.1. Ba thiết kế có hợp đồng khác nhau

```java
import java.util.function.Supplier;
import java.util.function.Function;

// A: Truyền giá trị cần thiết vào phép tính.
static int calculate(int amount, int bonus) {
    return Math.addExact(amount, bonus);
}

// B: Tạo callback cố định cho một bonus.
static Function<Integer, Integer> fixedBonus(int bonus) {
    return x -> Math.addExact(x, bonus);
}

// C: Đọc bonus từ nhà cung cấp mỗi lần gọi.
static Function<Integer, Integer> liveBonus(
    Supplier<Integer> bonus
) {
    return x -> Math.addExact(x, bonus.get());
}
```

**A** có phụ thuộc thể hiện trực tiếp trong tham số. **B** đóng gói phụ thuộc cố định trong closure. **C** là một chính sách **live**: cùng `x` có thể ra kết quả khác nếu supplier trả số khác giữa các lần gọi.

Không nên xem C là một bản refactor tương đương của B khi domain đòi quy tắc bất biến theo một phiên xử lý.

### 15.2. Callback có thể được gọi 0, 1 hoặc nhiều lần

```java
import java.util.function.Supplier;

static <T> T tryTwice(Supplier<T> action) {
    try {
        return action.get();
    } catch (IllegalStateException firstFailure) {
        return action.get();
    }
}
```

Hàm này **có thể gọi supplier một hoặc hai lần**, và chỉ retry `IllegalStateException`. Đó là một ví dụ cố ý đơn giản, **không phải retry policy production**. Nếu supplier có side effect, kết quả có thể phụ thuộc việc lần đầu thất bại sau khi hiệu ứng đã thực hiện hay chưa.

Nếu một thư viện nhận callback và nói “sẽ thử lại khi tranh chấp”, callback nên **thuần hoặc idempotent theo chính sách phù hợp**.

### 15.3. Cần định nghĩa thời điểm lấy cấu hình

Ba lựa chọn nghiệp vụ:

- **Snapshot khi đăng ký:** callback được tạo với policy version cố định, dùng trong toàn bộ vòng đời.
- **Snapshot theo request:** mỗi request chọn policy version tại đầu request, mọi item trong request dùng cùng policy.
- **Live theo từng phần tử:** mỗi lần callback gọi lại lấy cấu hình hiện tại, có thể khiến một batch dùng nhiều version.

Không có lựa chọn nào đúng cho mọi hệ thống. Ví dụ, **giá báo cho khách** thường cần cùng version để giải thích; **cảnh báo theo ngưỡng vận hành hiện tại** có thể chủ ý đọc live state. Sự khác biệt cần được ghi vào hợp đồng.

### 15.4. Một callback capture mutable object có thể làm đổi cả policy lỗi

```java
// Sơ đồ: supplier có thể tự gọi I/O và ném lỗi:
// Function<String, Integer> f =
//     input -> input.length() + remoteSettings.currentBoost();
```

Nếu chuyển phép đọc `currentBoost()` từ lúc thực thi sang lúc tạo closure để tối ưu, **ngoại lệ có thể xuất hiện sớm hơn**, số lần I/O cũng đổi. Đây không chỉ là thay đổi performance; cần xác định **khi nào được phép thất bại**.

### 15.5. Một HOF không thể cưỡng chế purity chỉ bằng `Function<T,R>`

```java
import java.util.function.Function;

static <A, B, C> Function<A, C> chain(
    Function<? super A, ? extends B> first,
    Function<? super B, ? extends C> second
) {
    return value -> second.apply(first.apply(value));
}
```

Helper này định nghĩa **thứ tự gọi**; nhưng nếu `first` hoặc `second` có side effect, helper không tự khiến chúng thuần. Trong API thật, có thể dùng tài liệu, code review, type wrapper theo domain, immutable input hoặc contract test để diễn đạt và thực thi mong đợi.

## 16. Case study Java 17: chính sách giảm giá theo phiên báo giá

### 16.1. Bài toán nghiệp vụ

Một cửa hàng có chính sách giảm giá theo **basis points**:

- `1000` basis points = **10%**.
- `2000` basis points = **20%**.
- Mỗi dòng hàng có `sku`, giá gốc cents và số lượng.
- Một báo giá phải áp dụng **cùng chính sách** cho mọi dòng, ngay cả khi admin thay đổi cấu hình trong lúc hệ thống hoạt động.
- Báo giá phải giữ **version**, dữ liệu đầu ra bất biến và tổng tiền chính xác theo quy tắc đã công bố.
- Giảm giá cents được tính **theo từng dòng**, làm tròn xuống phần cents lẻ bằng phép chia nguyên cho `10000`.
- Mọi phép nhân/cộng số học trên `long` được kiểm tra tràn bằng `Math.multiplyExact`/`Math.addExact`; input dẫn đến overflow phải thất bại, không trả kết quả sai.
- Không ghi database, đọc clock hoặc gửi notification bên trong hàm tính báo giá.

**Bẫy cần tránh:** tạo một `Function<Line,PricedLine>` đóng trên `AtomicReference` đang thay đổi và gọi `current.get()` cho **mỗi dòng**. Khi rule cập nhật giữa hai lần callback, báo giá có thể có những dòng áp dụng **hai version khác nhau**.

### 16.2. Sơ đồ tốt: chụp policy một lần

```text
               PolicyStore
              current: v=7
                    |
           atomic get() một lần
                    |
                    v
        PricingPolicy(version=7)
                    |
            tạo lineCalculator
                    |
           input snapshot lines
                    |
             map / calculate
                    |
                    v
          Quote(policyVersion=7)
          immutable priced lines
                    |
        PolicyStore có thể lên v=8
        nhưng Quote v=7 không đổi
```

### 16.3. Chương trình độc lập có thể chạy trên Java 17

Tạo file `PricingCaptureDemo.java`:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.concurrent.atomic.AtomicReference;
import java.util.function.Function;

public final class PricingCaptureDemo {
    private PricingCaptureDemo() {}

    record Policy(long version, int discountBps) {
        Policy {
            if (version < 0 ||
                discountBps < 0 || discountBps > 10_000) {
                throw new IllegalArgumentException("Invalid policy");
            }
        }
    }

    record Line(String sku, long unitCents, int quantity) {
        Line {
            Objects.requireNonNull(sku, "sku");
            if (sku.isBlank() || unitCents < 0 || quantity <= 0) {
                throw new IllegalArgumentException("Invalid line");
            }
        }

        long amountCents() {
            return Math.multiplyExact(
                unitCents, (long) quantity
            );
        }
    }

    record PricedLine(
        String sku,
        long originalCents,
        long discountCents,
        long payableCents
    ) {
        PricedLine {
            Objects.requireNonNull(sku, "sku");
            if (sku.isBlank() ||
                originalCents < 0 ||
                discountCents < 0 ||
                payableCents < 0 ||
                Math.addExact(discountCents, payableCents)
                    != originalCents) {
                throw new IllegalArgumentException(
                    "Invalid priced line"
                );
            }
        }
    }

    record Quote(
        long policyVersion,
        List<PricedLine> lines,
        long totalPayableCents
    ) {
        Quote {
            if (policyVersion < 0) {
                throw new IllegalArgumentException(
                    "Invalid policy version"
                );
            }
            lines = List.copyOf(lines);

            long actual = 0L;
            for (PricedLine line : lines) {
                actual = Math.addExact(
                    actual, line.payableCents()
                );
            }
            if (actual != totalPayableCents) {
                throw new IllegalArgumentException(
                    "Total does not match priced lines"
                );
            }
        }
    }

    static final class PolicyStore {
        private final AtomicReference<Policy> current =
            new AtomicReference<>(new Policy(7L, 1_000));

        Policy snapshot() {
            return current.get();
        }

        void replace(Policy next) {
            current.set(Objects.requireNonNull(next, "next"));
        }
    }

    // Higher-order function: trả lại Function
    // đã capture đúng Policy value object.
    static Function<Line, PricedLine> calculatorFor(
        Policy policy
    ) {
        Objects.requireNonNull(policy, "policy");

        // Capture giá trị primitive cụ thể.
        final int discountBps = policy.discountBps();

        return line -> {
            long original = line.amountCents();
            long scaled = Math.multiplyExact(
                original, (long) discountBps
            );
            long discount = scaled / 10_000L;
            long payable = Math.subtractExact(
                original, discount
            );

            return new PricedLine(
                line.sku(), original, discount, payable
            );
        };
    }

    static Quote quote(
        PolicyStore store,
        List<Line> source
    ) {
        Objects.requireNonNull(store, "store");
        List<Line> input = List.copyOf(source);

        // Điểm quyết định version của một báo giá.
        Policy policyAtStart = store.snapshot();
        Function<Line, PricedLine> calculator =
            calculatorFor(policyAtStart);

        List<PricedLine> priced = input.stream()
            .map(calculator)
            .toList();

        long total = 0L;
        for (PricedLine line : priced) {
            total = Math.addExact(
                total, line.payableCents()
            );
        }
        return new Quote(
            policyAtStart.version(), priced, total
        );
    }

    public static void main(String[] args) {
        PolicyStore store = new PolicyStore();
        List<Line> basket = new ArrayList<>();
        basket.add(new Line("BOOK", 1_000L, 2));
        basket.add(new Line("PEN", 250L, 2));

        // Version 7: giảm 10% mỗi dòng.
        Quote first = quote(store, basket);
        System.out.println(first.policyVersion());    // 7
        System.out.println(first.totalPayableCents()); // 2250

        // Cấu hình live thay đổi sang version 8.
        store.replace(new Policy(8L, 2_000));

        // Caller còn sửa giỏ, nhưng Quote cũ phải ổn định.
        basket.add(new Line("ERASER", 100L, 1));
        Quote second = quote(store, basket);

        System.out.println(second.policyVersion());    // 8
        System.out.println(second.totalPayableCents()); // 2080
        System.out.println(first.totalPayableCents());  // 2250
        System.out.println(first.lines().size());       // 2

        try {
            first.lines().clear();
            throw new AssertionError("Quote should be immutable");
        } catch (UnsupportedOperationException expected) {
            // Output List unmodifiable.
        }

        System.out.println("PASS");
    }
}
```

### 16.4. Giải thích từng ranh giới capture

1. `PolicyStore` giữ **policy live** bên trong `AtomicReference`: các request mới có thể đọc version mới.
2. `quote` gọi `store.snapshot()` **một lần** để lấy `Policy` cho riêng báo giá.
3. `Policy` là record gồm primitive fields, không có object con mutable; giá trị phiên đã chọn không thể bị sửa qua alias khác.
4. `calculatorFor` tạo một `Function` capture **`discountBps` primitive**. Từng dòng sử dụng cùng tỷ lệ.
5. `List.copyOf(source)` giữ cấu trúc và thứ tự các dòng tại lúc copy, miễn nguồn ổn định trong quá trình copy; `Line` cũng là record chỉ chứa giá trị immutable.
6. `stream().map(calculator).toList()` tạo kết quả dựa trên cùng callback; không có đọc cấu hình live trong mapper.
7. `Quote` kiểm tra tổng và đóng băng danh sách. Quote cũ không đổi khi `basket` hoặc `PolicyStore` đổi sau khi lời gọi hoàn thành.

### 16.5. Tại sao công thức tính tiền vẫn có giới hạn?

`Math.multiplyExact(original, discountBps)` có thể ném `ArithmeticException` **ở phép nhân trung gian**, ngay cả khi phép giảm giá toán học cuối cùng có thể biểu diễn trong `long`. Đây là **chính sách overflow có chủ đích trong ví dụ**: không tính tiếp nếu phép nhân trung gian vượt miền. Trong nghiệp vụ tiền tệ quy mô lớn, có thể dùng `BigInteger`/`BigDecimal` và chính sách scale/rounding rõ hơn.

Với `discountBps=1000`, giá trị cents của `BOOK` là `2000`, giảm `200`, còn `1800`; `PEN` là `500`, giảm `50`, còn `450`; tổng là `2250`. Với version 8 giảm 20%, ba dòng gồm eraser `100` cents cho tổng gốc `2600` và giá phải trả `2080`.

### 16.6. Sai lầm nếu capture `store` và đọc policy cho từng item

```java
// Phản mẫu:
//
// Function<Line, PricedLine> liveCalculator = line ->
//     calculatorFor(store.snapshot()).apply(line);
//
// List<PricedLine> priced = input.stream()
//     .map(liveCalculator)
//     .toList();
```

Khi admin thay đổi policy giữa các lần mapper chạy, **dòng trước và dòng sau** có thể bị tính theo các policy khác nhau. Câu “mọi dòng đều áp dụng chính sách hiện hành” **không đủ** để định nghĩa một báo giá nguyên khối; cần quy định **hiện hành ở thời điểm nào**.

### 16.7. Giới hạn của ví dụ

- Bài mô phỏng **pure pricing core và policy snapshot trong JVM**, chưa ghi database hay phát event.
- `List.copyOf(source)` không tự giải quyết việc thread khác sửa `source` đồng thời; caller phải giữ source ổn định hoặc áp dụng ownership/synchronization.
- `AtomicReference` cung cấp snapshot của một reference tại một thời điểm, **không** kết hợp nhiều hệ thống bên ngoài vào transaction.
- `version` chỉ là một field được cung cấp; hệ thống thật phải bảo đảm mọi thay đổi có ý nghĩa đều cập nhật version theo quy tắc.
- Quy tắc **giảm theo từng dòng, chia nguyên** khác với giảm tổng cuối cùng rồi làm tròn; không được đổi thứ tự phép tính chỉ để tối ưu hiệu năng.
- Giá và số lượng được giới hạn bởi constructor, nhưng tổng và nhân có thể overflow; code báo lỗi theo chính sách exact arithmetic.

## 17. Test capture theo **thời điểm**, không chỉ một lần gọi callback

Một test tốt phải phân biệt các trường hợp:

- **Cùng callback và input, state không đổi:** kết quả phù hợp.
- **Cùng callback và input, state live đổi:** hành vi có thể đổi nếu contract live.
- **Callback snapshot và input cũ:** kết quả phải giữ nguyên dù state bên ngoài đổi.
- **Callback được gọi muộn/ở thread khác:** ownership/visibility vẫn đúng.
- **Callback không chạy hoặc chạy lại:** hiệu ứng bắt buộc không dựa vào số lần thực thi ngầm.

### 17.1. Test local capture và mutable object

```java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Supplier;

public class CaptureContractTest {
    public static void main(String[] args) {
        int threshold = 10;
        java.util.function.IntPredicate fixed =
            x -> x > threshold;

        List<String> mutable =
            new ArrayList<>(List.of("A"));
        Supplier<Integer> live = mutable::size;

        List<String> snapshot = List.copyOf(mutable);
        Supplier<Integer> frozen = snapshot::size;

        if (!fixed.test(12) ||
            live.get() != 1 ||
            frozen.get() != 1) {
            throw new AssertionError("Initial state wrong");
        }

        mutable.add("B");
        if (live.get() != 2 || frozen.get() != 1) {
            throw new AssertionError("Capture contract wrong");
        }

        System.out.println("PASS");
    }
}
```

### 17.2. Kiểm tra pricing policy version

Đặt test sau **cùng package** với `PricingCaptureDemo`:

```java
import java.util.List;

public class PricingVersionTest {
    public static void main(String[] args) {
        var store = new PricingCaptureDemo.PolicyStore();
        var line = new PricingCaptureDemo.Line("A", 1_000L, 1);

        var first = PricingCaptureDemo.quote(
            store, List.of(line)
        );
        store.replace(new PricingCaptureDemo.Policy(8L, 2_000));
        var second = PricingCaptureDemo.quote(
            store, List.of(line)
        );

        if (first.policyVersion() != 7L ||
            first.totalPayableCents() != 900L ||
            second.policyVersion() != 8L ||
            second.totalPayableCents() != 800L) {
            throw new AssertionError("Policy leaked between quotes");
        }
        System.out.println("PASS");
    }
}
```

Test này so **hai version trên cùng input**; nó không dựa vào thời điểm worker thread chạy hoặc log. Một test bổ sung có thể dùng một source mutable rồi thêm dòng **sau lời gọi** để kiểm tra report trước vẫn giữ nguyên.

### 17.3. Test hành vi ở biên lỗi

```java
// Ý tưởng contract:
// - Policy(-1, 1000) phải bị từ chối.
// - Policy(1, 10001) phải bị từ chối.
// - Line("A", -1, 1) phải bị từ chối.
// - Line("A", Long.MAX_VALUE, 2).amountCents()
//   phải ném ArithmeticException.
// - Quote với tổng không khớp phải bị từ chối.
```

Các test này bảo vệ **semantics của dữ liệu**, không chỉ thời điểm capture. Nếu một “tối ưu” đổi phép toán tiền tệ exact thành phép nhân tràn âm, kết quả đã phá contract dù chạy nhanh hơn.

### 17.4. Test async có điều phối, không dùng `Thread.sleep` để “chờ may mắn”

Khi cần xác minh callback dùng **snapshot tại lúc lên lịch**, có thể sử dụng `CountDownLatch`/executor do test kiểm soát để bảo đảm thứ tự sự kiện, thay vì tạo thread rồi sleep vài mili-giây và hy vọng nó chạy đúng thời điểm. Test phải được thiết kế sao cho:

1. Tạo snapshot policy A.
2. Tạo callback nắm giữ A.
3. Cập nhật state live sang B.
4. Cho callback chạy.
5. Assert nó dùng A nếu hợp đồng snapshot, hoặc B nếu hợp đồng live và read xảy ra sau cập nhật.

Điều này cũng làm rõ test đang kiểm chứng **thời điểm chọn dữ liệu**, không chỉ một kết quả tình cờ dưới một lịch chạy cụ thể.

### 17.5. Property-based test cho factory thuần

Với các `Policy` hợp lệ và các `Line` không overflow, có thể sinh dữ liệu ngẫu nhiên với seed cố định và kiểm tra:

- `discountCents + payableCents == originalCents`.
- `0 <= discountCents <= originalCents`.
- Mọi dòng của cùng một quote dùng cùng `policyVersion` theo snapshot cấp quote.
- Một quote không đổi khi policy store được cập nhật sau khi tạo.
- Đầu vào được giữ nguyên, output không cho sửa qua `Quote.lines()`.

Các test ngẫu nhiên không phải bằng chứng cho mọi trạng thái; chúng **bổ sung** cho các bất biến của value object và lập luận về thời điểm capture.

## 18. Các ngộ nhận dễ dẫn đến bug khi dùng closure

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| “Lambda tự snapshot mọi biến xung quanh.” | Chỉ dữ kiện được dùng cần được nắm giữ; semantics theo ngôn ngữ và kiểu dữ liệu. |
| “Java capture object nghĩa là copy object.” | Nó giữ **giá trị tham chiếu**, không deep-copy object. |
| “`final` tức là object không thay đổi.” | `final` chỉ cố định biến/field reference theo luật; object mutable vẫn sửa được. |
| “Effectively final cấm mọi mutation.” | Nó cấm gán lại local/parameter bị capture, không cấm `list.add`. |
| “Cùng callback reference và cùng argument thì chắc chắn cùng output.” | Không nếu callback đọc mutable state hoặc I/O. |
| “Closure dùng callback sau khi hàm tạo trả về sẽ mất biến local.” | Closure giữ dữ kiện cần để thực thi sau khi scope tạo đã kết thúc. |
| “Capture local và đọc instance field luôn như nhau.” | Local cần effectively final; field có thể đổi và được đọc khi callback chạy. |
| “`this` trong lambda là object lambda mới.” | Trong Java lambda, `this` là instance bao ngoài; anonymous class khác. |
| “`list::size` giống hệt `() -> list.size()` trong mọi trường hợp.” | Bound reference chọn receiver khi tạo; lambda đọc biến local/field theo semantics riêng. |
| “Gán lại local sau `list::size` luôn bị cấm.” | Bound method reference đánh giá receiver khi tạo; local có thể được gán lại. |
| “Method reference giữ snapshot nội dung list.” | Nó giữ receiver; nội dung receiver vẫn có thể mutable. |
| “Chuyển lambda thành method reference luôn giữ nguyên lúc ném lỗi.” | Null bound receiver có thể ném lỗi lúc tạo thay vì lúc gọi. |
| “Capture `i` của basic `for` ở Java giống `let` trong JS.” | Java `i++` mất effectively final; JS `let` có binding từng lượt. |
| “JS `var` trong vòng lặp tạo value riêng cho mỗi callback.” | Trong mẫu cổ điển, các callback cùng đọc một binding và nhận giá trị cuối. |
| “JS `const` làm object immutable.” | `const` cấm gán lại binding, không cấm sửa property object. |
| “TypeScript `readonly` tự freeze object runtime.” | Chủ yếu là ràng buộc type, có thể có alias mutable khác. |
| “`AtomicInteger` làm lambda thuần khiết.” | Nó tạo atomic state access; kết quả vẫn có thể đổi giữa lần gọi. |
| “`List.copyOf` deep-copy mọi element.” | Snapshot cấu trúc, vẫn chia sẻ reference tới element mutable. |
| “Stream bắt đầu chạy lúc gọi `map` hoặc `filter`.” | Các intermediate operations lười; terminal mới tiêu thụ khi cần. |
| “Callback trong `map` chắc chắn chạy cho mọi item.” | `count` có thể bỏ traversal/mapper nếu không cần để tính size. |
| “`parallelStream` cho nhiều worker cùng thêm vào `ArrayList` là an toàn.” | Shared `ArrayList` không hỗ trợ nhiều writer không đồng bộ. |
| “Atomic state một field bảo đảm mọi field nhất quán.” | Cần một snapshot chung/transaction nếu nhiều field là một đơn vị. |
| “Nếu closure capture một object thì không cần safe publication.” | Chuyển qua thread vẫn cần cơ chế memory visibility đúng hợp đồng. |
| “Snapshot tại đầu request tự làm commit database nguyên tử.” | Snapshot phục vụ quyết định; commit cần kiểm tra version/transaction. |
| “Một callback trong retry luôn chỉ chạy một lần.” | Retry/CAS có thể gọi lại; side effects cần policy idempotency. |
| “Hàm bậc cao tự động là pure function.” | Nó chỉ có hình thức nhận/trả hàm; callback có thể phụ thuộc state. |
| “Capture live config luôn sai.” | Có thể đúng với UI/monitoring chủ ý; phải ghi hợp đồng và đồng bộ. |
| “Capture snapshot luôn tốt nhất.” | Có thể gây stale policy nếu nghiệp vụ muốn live; chọn đúng thời điểm dữ liệu. |
| “Cache theo argument đủ cho mọi lambda.” | Cần tính cả captured data, version hoặc invalidation policy. |
| “Log mọi lần callback chạy là số nghiệp vụ chính xác.” | Callback có thể bỏ qua/short-circuit/chạy song song; dùng kết quả hoặc boundary metric. |
| “Lambda không có field trực tiếp thì không giữ object.” | Nó có thể giữ receiver/closure qua tham chiếu, làm kéo dài object lifetime. |
| “Callback đã được đăng ký thì chắc chắn sẽ chạy.” | Hủy, lỗi upstream, lifecycle hoặc chính sách library có thể ngăn gọi. |

## 19. Thiết kế dữ liệu để tránh hidden mutable capture

Tùy yêu cầu, ta có thể chọn một trong các chiến lược:

### 19.1. Truyền dữ liệu vào tham số thuần

```java
static int payable(int original, int fixedDiscount) {
    return Math.subtractExact(original, fixedDiscount);
}
```

Mọi dữ kiện ảnh hưởng kết quả nằm trong input. Đây là cách đơn giản để test và cache theo key đầy đủ.

### 19.2. Tạo closure từ immutable policy

```java
import java.util.function.IntUnaryOperator;

record Discount(int cents) {
    Discount {
        if (cents < 0) {
            throw new IllegalArgumentException("Negative discount");
        }
    }
}

static IntUnaryOperator withDiscount(Discount value) {
    return original ->
        Math.subtractExact(original, value.cents());
}
```

Closure có dependency cố định theo value object. Nếu cần kiểm tra không cho tổng tiền âm, thêm validation domain; không nên ngầm coi ví dụ phép trừ là toàn bộ logic thanh toán.

### 19.3. Copy input mutable tại boundary

```java
import java.util.List;
import java.util.Set;
import java.util.function.Predicate;

static Predicate<String> allowed(Set<String> blocked) {
    Set<String> snapshot = Set.copyOf(blocked);
    return sku -> !snapshot.contains(sku);
}
```

`Set.copyOf` giúp tách **cấu trúc** của tập mã. Với `String` immutable, đây là snapshot giá trị phù hợp. Nếu source có object con mutable, vẫn phải cân nhắc deep conversion. `Set.copyOf` từ chối `null`, nên policy nullability cũng cần được công bố.

### 19.4. Đóng gói state mutable vào owner rõ ràng

Không phải lúc nào ta cũng cần snapshot. Ví dụ một counter realtime:

```java
import java.util.concurrent.atomic.AtomicLong;
import java.util.function.LongSupplier;

final class EventCounter {
    private final AtomicLong total = new AtomicLong();

    void eventArrived() {
        total.incrementAndGet();
    }

    LongSupplier liveCount() {
        return total::get;
    }
}
```

Ở đây public API **cố ý** trả live reader; concurrency được xử lý cho chính biến đếm bằng `AtomicLong`. Callback không thuần, nhưng hợp đồng **liveCount** có ý nghĩa, state được giữ trong owner, không để caller trực tiếp sửa `total`.

### 19.5. Dùng snapshot immutable cho nhiều giá trị liên quan

```java
record FeatureRules(long version, boolean enabled, int limit) {
    FeatureRules {
        if (version < 0 || limit < 0) {
            throw new IllegalArgumentException("Invalid rules");
        }
    }
}
```

Thay vì để callback đọc lần lượt `enabled` và `limit` từ hai field mutable có thể thay đổi độc lập, lấy một `FeatureRules` đã được publish atomically ở đầu operation. Điều này bảo đảm các component mà callback đọc thuộc **cùng snapshot**, nếu publisher đã duy trì invariant.

### 19.6. Không giữ resource handle ngoài lifetime cho phép

```java
// Phản mẫu:
//
// Supplier<String> readLine;
// try (BufferedReader reader = Files.newBufferedReader(path)) {
//     readLine = () -> reader.readLine(); // còn vấn đề checked IOException
// }
// readLine.get(); // reader đã đóng trước khi callback được gọi.
```

Ngoài việc `readLine()` ném checked `IOException` không khớp trực tiếp `Supplier.get()`, callback còn giữ reference tới **tài nguyên đã đóng**. Điều này cho thấy capture không phải sở hữu resource lifecycle.

Nếu muốn trả dữ liệu sau khi đóng file, đọc rồi trả một **value snapshot**. Nếu cần streaming lười, API phải làm rõ ai sở hữu và đóng tài nguyên, xử lý exception và hủy.

### 19.7. Quyền sở hữu và vòng đời callback

Một callback đăng ký vào event bus có thể sống lâu hơn màn hình tạo nó. Nếu callback capture `this`, cả màn hình hoặc một object graph lớn có thể tiếp tục reachable. Hãy cân nhắc:

- Có API `unsubscribe`/`close` không?
- Ai chịu trách nhiệm hủy listener?
- Callback chỉ cần vài immutable values hay đang giữ cả service/view model?
- Event bus có giữ callback mạnh hay yếu theo hợp đồng?
- Khi không còn cần callback, có giải phóng registry và resource không?

Đây là một đánh đổi giữa **tiện lợi của closure** và **quản lý vòng đời tài nguyên**, không phải lý do để cấm callback.

## 20. Sơ đồ suy luận trước khi truyền một callback qua API

```text
        Một HOF nhận callback
                 |
                 v
        Callback đọc dữ liệu gì?
             /          \
       tham số         bên ngoài
          |               |
          v               v
   Có cùng semantics?  Dữ liệu nào bị capture?
          |           /            \
          |         giá trị        reference
          |           |               |
          |       immutable?        mutable?
          |           |               |
          |         Có/Không      Ai còn alias?
          |                            |
          |                   Có cần snapshot không?
          |                            |
          +------------+---------------+
                       |
                       v
            Callback gọi khi nào?
             /       |         \
          bây giờ   về sau   song song
             \       |         /
              v      v        v
         lỗi/visibility/identity
                       |
                       v
             Có side effect không?
                /           \
              Không          Có
                |            |
         kiểm tra value   định nghĩa số lần,
          và laws        thứ tự, retry/lỗi
                \            /
                 v          v
             Kiểm thử hợp đồng
```

### 20.1. Câu hỏi trước khi code review

1. Hàm tạo callback có đọc một **field hiện tại** rồi lưu vào local hay callback sẽ **đọc field mỗi lần chạy**?
2. Với local reference, object phía sau còn mutable không? Ai còn alias?
3. Callback có thể được gọi sau khi source/config thay đổi không?
4. Nếu mỗi item cần cùng version, đã capture **một snapshot ở cấp batch/request** chưa?
5. Nếu callback chạy song song, state captured có an toàn cho đồng thời không?
6. Nếu callback được retry hoặc short-circuit, business side effect có bị sai không?
7. Nếu cache callback result, captured state/version có nằm trong key/invalidation policy không?
8. Nếu callback được lưu dài hạn, nó có giữ receiver/service/resource không cần thiết không?
9. Một test có thể chứng minh kết quả lúc **trước và sau mutation ngoài** không?
10. Nếu dùng method reference, receiver được đánh giá lúc nào và `null` gây lỗi lúc nào?

### 20.2. Quy tắc chọn snapshot hay live

| Mục tiêu | Chọn | Lý do |
| --- | --- | --- |
| Báo giá cố định một phiên | Immutable policy snapshot | Mọi dòng theo cùng version |
| Gửi email theo template đã duyệt | Template snapshot/version | Giải thích và tái hiện nội dung |
| Đồng hồ hiện tại ở màn hình | Live source theo lần gọi | Thời gian luôn thay đổi là yêu cầu |
| Số người đang online | Live metric có concurrency contract | Giá trị mới nhất có ý nghĩa |
| Replay một event lịch sử | Immutable event payload + metadata | Tránh đọc lại state hiện tại |
| Phân quyền cho mỗi request | Snapshot hay live tùy yêu cầu bảo mật | Phải chọn thời điểm hiệu lực rõ |
| Sắp xếp một batch theo trọng số | Snapshot comparator weights | Đảm bảo quan hệ thứ tự nhất quán |
| Tính toán song song trên dữ liệu | Immutable input, pure mapper | Dễ chia việc và kiểm chứng |
| Đăng ký long-lived listener | Capture tối thiểu + lifecycle cleanup | Tránh giữ cả object graph |

### 20.3. Snapshot không thay thế transaction

Giả sử một callback quyết định “đơn hàng được chấp nhận” dựa trên stock snapshot version 7. Sau khi tính xong, stock có thể thành version 8. Muốn thực hiện reservation, storage phải **kiểm tra version/điều kiện tại lúc commit** hoặc trả conflict. Snapshot giúp quyết định thuần, nhưng không cho phép bỏ qua consistency/atomicity khi cập nhật state ngoài.

## 21. Bài tập thực hành có lời giải

### Bài 1 — xác định hàm bậc cao

```java
static int compute(
    int input,
    java.util.function.IntUnaryOperator operation
) {
    return operation.applyAsInt(input);
}
```

**Hỏi:** đây có phải hàm bậc cao không? Vì sao?

**Đáp án:** Có. `compute` nhận một giá trị biểu diễn hàm (`IntUnaryOperator`) và gọi nó. Sự hiện diện của `IntUnaryOperator` không bảo đảm `operation` thuần khiết; callback có thể đọc hoặc sửa state ngoài.

### Bài 2 — capture một local primitive

```java
int bonus = 5;
java.util.function.IntUnaryOperator f = x -> x + bonus;
System.out.println(f.applyAsInt(10));
```

**Đáp án:** In `15`. `bonus` là local effectively final và callback nắm giữ giá trị 5.

### Bài 3 — gán lại local sau khi capture

```java
int bonus = 5;
java.util.function.IntUnaryOperator f = x -> x + bonus;
bonus = 7;
```

**Hỏi:** code có biên dịch không?

**Đáp án:** Không. `bonus` bị gán lại nên không effectively final. Nếu muốn một callback cố định ở 5, tạo `final int capturedBonus = bonus` rồi capture `capturedBonus`; sau đó có thể thay đổi `bonus`.

### Bài 4 — capture tham chiếu tới mutable list

```java
List<String> data = new ArrayList<>(List.of("A"));
Supplier<Integer> count = data::size;
data.add("B");
System.out.println(count.get());
```

**Đáp án:** In `2`. `count` giữ receiver list; list được sửa qua alias `data`. Đây không phải snapshot kích thước.

### Bài 5 — `final` có ngăn object mutation không?

```java
final List<String> data = new ArrayList<>();
data.add("A");
```

**Đáp án:** `data.add("A")` hợp lệ. `final` cấm gán lại biến `data`, không ngăn sửa `ArrayList`. Khi dùng trong callback song song, `final` cũng không tạo thread safety.

### Bài 6 — phân biệt snapshot và live

```java
List<String> source = new ArrayList<>(List.of("A"));
Supplier<Integer> live = source::size;
List<String> saved = List.copyOf(source);
Supplier<Integer> fixed = saved::size;
source.add("B");
```

**Hỏi:** `live.get()` và `fixed.get()`?

**Đáp án:** `2` và `1`. `saved` tách cấu trúc collection khỏi mutation của source. Điều này an toàn cho kích thước; `List.copyOf` không deep-copy phần tử mutable.

### Bài 7 — field động và local snapshot

Một instance có `int threshold = 10`. Callback A là `x -> x > threshold`; callback B được tạo sau `int captured = threshold` rồi `x -> x > captured`. Sau đó field tăng lên 20. Với `x=15`, A và B trả gì?

**Đáp án:** A trả false vì đọc field mới 20; B trả true vì giữ 10. Nếu đổi field từ thread khác, còn cần cơ chế visibility/synchronization phù hợp. Đây là khác biệt thời điểm chọn giá trị, không phải khác chữ ký callback.

### Bài 8 — `this` trong lambda

```java
final class Counter {
    int value = 7;

    Runnable reader() {
        return () -> System.out.println(this.value);
    }
}
```

**Hỏi:** `this` trỏ tới đâu?

**Đáp án:** Instance `Counter` bao ngoài. Khi lưu lambda lâu dài, closure có thể kéo dài vòng đời của instance ấy. Trong anonymous class, `this` có thể trỏ đến instance anonymous class thay vì `Counter`.

### Bài 9 — bound method reference và gán lại local

```java
List<String> chosen = new ArrayList<>(List.of("A"));
Supplier<Integer> length = chosen::size;
chosen = new ArrayList<>(List.of("X", "Y"));
System.out.println(length.get());
```

**Hỏi:** code có biên dịch không, và in gì?

**Đáp án:** Có. Bound method reference chọn receiver list cũ khi được tạo. Gán lại local `chosen` không thay receiver đã nắm giữ; `length.get()` in `1`. Đổi `chosen::size` sang `() -> chosen.size()` trong cùng code sẽ làm lambda local capture không hợp lệ do gán lại.

### Bài 10 — bound receiver không có nghĩa nội dung đứng yên

```java
List<String> a = new ArrayList<>(List.of("A"));
Supplier<Integer> size = a::size;
a.add("B");
```

**Đáp án:** `size.get()` là 2. Receiver vẫn là object list cũ nhưng object ấy đã đổi trạng thái. Để giữ kết quả 1, capture `int n = a.size()` hoặc snapshot collection.

### Bài 11 — method reference và thời điểm NPE

```java
List<String> absent = null;
// Supplier<Integer> bound = absent::size;
Supplier<Integer> delayed = () -> absent.size();
```

**Hỏi:** khác nhau về lỗi `null` như thế nào?

**Đáp án:** Biểu thức bound `absent::size` có thể ném `NullPointerException` **ngay khi method reference được tạo**, vì receiver expression được đánh giá tại đó. Lambda `() -> absent.size()` được tạo bình thường, và lỗi xuất hiện khi gọi `delayed.get()`. Đây là thay đổi semantics về thời điểm lỗi khi refactor.

### Bài 12 — basic `for` của Java

```java
// Không biên dịch:
// for (int i = 0; i < 3; i++) {
//     callbacks.add(() -> i);
// }
```

**Đáp án:** `i` được tăng qua `i++` nên không effectively final. Dùng `int snapshot = i` trong body rồi `callbacks.add(() -> snapshot)` để mỗi callback giữ index của lượt ấy.

### Bài 13 — enhanced `for` của Java

```java
List<Supplier<String>> callbacks = new ArrayList<>();
for (String name : List.of("A", "B", "C")) {
    callbacks.add(() -> name);
}
```

**Đáp án:** Các callback cho lần lượt `"A"`, `"B"`, `"C"` nếu gọi theo thứ tự lưu. Biến phần tử theo từng lượt có thể capture hợp lệ vì không bị gán lại trong body.

### Bài 14 — JavaScript `var` trong vòng lặp

```js
const functions = [];
for (var i = 0; i < 3; i++) {
  functions.push(() => i);
}
console.log(functions.map(f => f()));
```

**Đáp án:** `[3, 3, 3]`. Các callback đọc cùng binding `i` của `var` sau khi vòng lặp kết thúc.

### Bài 15 — JavaScript `let` trong vòng lặp

```js
const functions = [];
for (let i = 0; i < 3; i++) {
  functions.push(() => i);
}
console.log(functions.map(f => f()));
```

**Đáp án:** `[0, 1, 2]`. `let` trong basic `for` có binding riêng theo lượt. Không áp quy tắc này máy móc cho biến local Java bị cập nhật `i++`.

### Bài 16 — JavaScript `const` và object alias

```js
const policy = { rate: 10 };
const fee = price => price * policy.rate / 100;
policy.rate = 20;
console.log(fee(100));
```

**Đáp án:** `20`. `const` chỉ ngăn gán lại binding `policy`, không ngăn sửa property. Nếu cần snapshot, capture number `const fixedRate = policy.rate` rồi xây `fee` từ `fixedRate`.

### Bài 17 — TypeScript `readonly`

```ts
type Rules = { readonly min: number };
const mutable = { min: 10 };
const rules: Rules = mutable;
const matches = (x: number) => x >= rules.min;
mutable.min = 20;
```

**Đáp án:** `matches(15)` là false. `readonly` được kiểm tra qua `rules` ở compile time, nhưng `mutable` vẫn sửa cùng object runtime. Type annotation không tạo deep immutable snapshot.

### Bài 18 — Stream lười và cấu hình live

```java
AtomicInteger minimum = new AtomicInteger(10);
Stream<Integer> s = List.of(5, 15, 25).stream()
    .filter(x -> x >= minimum.get());
minimum.set(20);
List<Integer> result = s.toList();
```

**Đáp án:** `result` là `[25]` trong chương trình đơn luồng này vì predicate được đánh giá khi terminal tiêu thụ Stream, sau khi minimum được đặt thành 20. Nếu muốn `[15,25]`, lấy `int fixed = minimum.get()` trước lúc cập nhật rồi capture `fixed`.

### Bài 19 — `count()` và side effects trong `map`

```java
long n = List.of("A", "B", "C").stream()
    .map(x -> {
        sendAudit(x);
        return x;
    })
    .count();
```

**Hỏi:** có bảo đảm audit được gửi ba lần không?

**Đáp án:** Không. `count()` có thể suy kích thước nguồn mà không gọi mapper, vì `map` không đổi số phần tử. `sendAudit` ở đây là hàm giả định của ứng dụng. Audit bắt buộc phải có đường điều phối hiệu ứng riêng với contract về số lần, lỗi và idempotency.

### Bài 20 — `Predicate` dựa vào mutable set

```java
Set<String> blocked = new HashSet<>(Set.of("A"));
Predicate<String> allowed = id -> !blocked.contains(id);
blocked.clear();
```

**Đáp án:** `allowed.test("A")` trả true sau `clear()`. Callback capture reference tới Set có thể thay đổi. Nếu muốn rule cố định, dùng `Set.copyOf(blocked)` ở thời điểm tạo rule rồi capture snapshot ấy.

### Bài 21 — nested alias dù danh sách đã copy

```java
record Label(String name) {}
// Đối chiếu với một class MutableLabel có field name sửa được:
// List<MutableLabel> copy = List.copyOf(source);
// source.get(0).name = "changed";
```

**Hỏi:** tại sao `List.copyOf` chưa đủ?

**Đáp án:** Vì nó chỉ bảo vệ cấu trúc List và không deep-copy phần tử mutable. Nếu nguồn chứa `MutableLabel`, một alias khác có thể thay đổi cùng object bên trong. Dùng record `Label` hoặc copy/convert phần tử thành immutable value.

### Bài 22 — parallel Stream và `ArrayList` captured

```java
List<Integer> shared = new ArrayList<>();
List.of(1, 2, 3, 4).parallelStream()
    .forEach(shared::add);
```

**Đáp án:** Có nguy cơ data race/lost updates vì `ArrayList` không được thiết kế cho nhiều writer không đồng bộ. `shared` effectively final hay method reference bound **không khắc phục** thread safety. Nếu mục tiêu là danh sách kết quả, dùng `map(...).toList()`/Collector phù hợp.

### Bài 23 — tính nhất quán của cặp field

Một callback đọc lần lượt `config.minAge()` và `config.maxAge()` từ object mutable trong khi writer cập nhật. Hai số có luôn thuộc cùng version không?

**Đáp án:** Không. Hai lần đọc có thể xen giữa các lần cập nhật. Capture chúng vào hai local effectively final cũng không sửa được việc nguồn đã không nhất quán. Hãy publish một value object như `AgeRange(min,max)` qua một reference nguyên tử/transaction và lấy snapshot **một lần**.

### Bài 24 — dùng `AtomicInteger` có làm callback thuần không?

```java
AtomicInteger value = new AtomicInteger(1);
IntSupplier f = value::get;
value.set(2);
```

**Đáp án:** `f.getAsInt()` đọc 2. `AtomicInteger` bảo đảm các thao tác atomic nhất định và visibility, nhưng callback vẫn phụ thuộc state live. **Thread-safe** không đồng nghĩa **pure** hay **cùng input cho cùng output**.

### Bài 25 — cache theo input thiếu version

Một chương trình lưu `calculate(amount)` vào cache chỉ theo `amount`, nhưng phép tính đọc `discountPercent` mutable. Điều gì xảy ra khi giảm giá thay đổi?

**Đáp án:** Cache có thể trả kết quả cho version cũ vì **đầu vào thực sự gồm amount và policy**, không chỉ amount. Cần snapshot/version policy trong key, invalidation chính xác hoặc API nhận policy rõ ràng.

### Bài 26 — callback CAS và retry

`AtomicReference.updateAndGet` dùng lambda để tạo state mới. Có được gửi email trong lambda và tin rằng email gửi đúng một lần?

**Đáp án:** Không. Hàm updater có thể được đánh giá lại nếu CAS không thành công do tranh chấp. Dùng pure transition cho state, chuyển email/audit sang đường hiệu ứng có idempotency và policy riêng.

### Bài 27 — memory leak qua captured `this`

Một UI screen đăng ký listener vào singleton event bus. Listener là lambda dùng `this.render()`. Vì sao screen có thể không được GC sau khi đóng?

**Đáp án:** Event bus vẫn giữ reference tới callback, callback giữ đường truy cập tới `this` của screen, nên screen có thể còn reachable. Giải pháp: `unsubscribe` đúng lifecycle, capture chỉ dữ kiện cần thiết hoặc đổi thiết kế subscription. Không dựa vào một từ khóa `final` để giải quyết vấn đề.

### Bài 28 — chọn chính sách thời điểm cho một báo giá

Một giỏ hàng 100 dòng được định giá trong lúc admin có thể đổi khuyến mãi từ 10% sang 20%. Nên capture policy khi nào nếu mỗi báo giá phải nhất quán?

**Đáp án:** Lấy **một immutable policy snapshot** ở đầu một lần tạo báo giá rồi tạo calculator cho snapshot ấy; mọi dòng dùng cùng policy/version. Không đọc `store.current()` cho mỗi item. Khi commit giá/tồn kho, vẫn cần quy tắc hiệu lực, transaction hoặc version check theo domain.

### Bài 29 — phân biệt hai cách tạo callback từ một state holder

```java
Supplier<Integer> first = holder.currentList()::size;
Supplier<Integer> second =
    () -> holder.currentList().size();
```

**Hỏi:** khác gì khi `holder` thay list đang giữ?

**Đáp án:** `first` đánh giá `holder.currentList()` **khi tạo bound reference**, giữ receiver list đó. `second` gọi `holder.currentList()` **mỗi lần chạy**, nên có thể theo list mới. Cả hai vẫn có thể thấy mutation của list mà từng callback thực sự đọc. `holder` là đối tượng giả định có getter phù hợp.

### Bài 30 — viết contract test cho capture

Thiết kế một test cho `Function<Line,PricedLine>` cần dùng policy version cố định và nhận input từ một source có thể bị sửa.

**Đáp án gợi ý:**

1. Tạo `Policy(version=7, discountBps=1000)` và factory cho callback.
2. Tính một dòng `1000` cents theo version 7, nhận payable `900`.
3. Tạo một policy mới version 8 (giảm 20%), không sửa object version 7.
4. Gọi lại callback cũ với cùng dòng, vẫn phải nhận `900`.
5. Tạo callback mới cho version 8, payable phải là `800`.
6. Nếu input là collection, sửa nguồn sau khi quote hoàn tất rồi assert quote cũ giữ dữ liệu.
7. Kiểm tra null/overflow, input không bị sửa, output không cho sửa và version được lưu.

Test này diễn đạt **hợp đồng thời điểm capture** bằng giá trị, không dùng `Thread.sleep` hoặc số dòng log làm nguồn sự thật.

## 22. Checklist khi thiết kế và đánh giá một closure/callback

### 22.1. Ngữ nghĩa phạm vi và capture

1. **Callback được tạo ở scope nào?** Những biến nào đến từ phạm vi bao ngoài?
2. **Biến cục bộ Java có final/effectively final không?** Có bị gán lại sau khi được capture không?
3. **Dữ liệu được capture là primitive value hay object reference?** Không nhầm capture reference với deep-copy.
4. **Callback dùng instance field hay local snapshot?** Field có thể được đọc lại ở lúc callback chạy.
5. **Có capture `this` không?** Callback dài hạn có thể giữ instance và object graph lớn.
6. **Dùng bound method reference hay lambda?** Receiver method reference được chọn khi tạo, còn lambda có thể đọc field khi gọi.
7. **Receiver có thể null không?** Refactor `obj::method` và `() -> obj.method()` có thể đổi thời điểm NPE.
8. **Callback trong vòng lặp giữ giá trị từng lượt chưa?** Java basic `for`, enhanced `for` và JS `var`/`let` khác nhau.
9. **Có áp quy tắc capture sai ngôn ngữ không?** Java effectively final khác live binding của JS `let`.

### 22.2. Mutability và ownership

10. **Object được capture còn mutable không?** `final`/`const` không tự freeze object.
11. **Ai còn giữ alias có quyền sửa object ấy?** Caller, cache, listener, repository, thread khác?
12. **Có nested mutable data không?** `List.copyOf` không deep-copy phần tử.
13. **Có cần một snapshot cấu trúc hay sâu?** Chọn đúng abstraction, không copy mù quáng.
14. **Có thể thay mutable object bằng value object bất biến không?** Record chứa primitive/immutable components thường dễ suy luận.
15. **Một mutable accumulator có được giữ cục bộ rồi đóng băng không?** Không phát tán builder ra ngoài.
16. **Một snapshot có cần giữ thứ tự hay phần tử trùng không?** `Set.copyOf`/`Map.copyOf` có semantics khác List.
17. **Ownership được mô tả chưa?** Callback có được giữ reference sau khi lời gọi trả về không?
18. **Có resource handle được capture không?** Đảm bảo stream/connection/file chưa bị đóng trước khi callback dùng.

### 22.3. Thời điểm, số lần gọi và purity

19. **Callback chạy ngay, chạy muộn hay chỉ khi terminal tiêu thụ?** Stream intermediate operations lười.
20. **API có thể không gọi callback không?** Short-circuit, hủy, lỗi hoặc tối ưu bỏ callback.
21. **API có thể gọi callback nhiều lần không?** Retry, CAS updater, collector/comparator có thể tái đánh giá theo hợp đồng.
22. **Callback có side effect bắt buộc không?** Đừng đặt audit/email/payment ở nơi số lần gọi không được cam kết.
23. **Callback đọc live state hay dùng snapshot?** Công bố rõ ngữ nghĩa theo thời điểm.
24. **Một batch cần cùng version không?** Chụp policy một lần cho cả batch, không đọc mỗi item nếu phải nhất quán.
25. **Cùng input có thể cho cùng output không?** Xét clock, random, I/O và mutable references bị capture.
26. **Có phụ thuộc ẩn ảnh hưởng memoization không?** Key cần đủ input/version hoặc invalidation policy.
27. **Nếu thay callback bằng method reference, lỗi/receiver có đổi không?** Không coi mọi refactor cú pháp là tương đương hành vi.

### 22.4. Concurrency và khả năng quan sát

28. **Callback có thể chạy trên nhiều worker không?** Tránh shared `ArrayList`/`HashMap` không đồng bộ.
29. **Bộ trạng thái được capture có safe-publication chưa?** Không dựa vào field mutable không có đồng bộ.
30. **Có data race trên object captured không?** Reference effectively final không tự sửa race.
31. **Có cần đọc nhiều field trong cùng một version không?** Dùng immutable snapshot object thay vì các lần đọc độc lập.
32. **Có cần atomic commit sau quyết định trên snapshot không?** Tránh TOCTOU/lost update.
33. **`AtomicInteger`/`AtomicReference` có bị gọi nhầm là purity không?** Chúng cung cấp concurrency semantics, không làm state bất biến.
34. **CAS updater có side effect không?** Có thể được đánh giá lại khi tranh chấp.
35. **Có log từng phần tử trong Stream để suy số bản ghi không?** Callback có thể bị bỏ, không được dùng làm business metric.

### 22.5. Test, API và vận hành

36. **Có test callback trước và sau khi mutable state đổi không?** Phân biệt snapshot và live.
37. **Có test method reference bound khi field/local trỏ object khác không?** Xác định receiver được chọn lúc nào.
38. **Có test nested alias và getter trả mutable reference không?** Tránh regression ở ranh giới data.
39. **Có test value/output và exception theo contract không?** Không chỉ kiểm tra callback được gọi.
40. **Có test concurrency bằng synchronization có kiểm soát không?** Không dựa vào một lần chạy/`Thread.sleep` may mắn.
41. **Một listener dài hạn có cleanup không?** `unsubscribe`/`close` khi owner kết thúc vòng đời.
42. **API có ghi rõ snapshot hay live, thread safety và retry không?** Đừng để caller đoán.
43. **Có cân bằng chi phí copy và live-state complexity không?** Benchmark chỉ so các phương án cùng contract.
44. **Có giữ mã nguồn đủ rõ cho người khác suy luận không?** HOF hữu ích khi phụ thuộc dữ liệu được diễn đạt tường minh.
45. **Nếu domain đổi cấu hình, khi nào phiên mới có hiệu lực?** Thời điểm tạo callback, đầu request, mỗi item hay lúc commit phải được xác định.

## 23. Tóm tắt tư duy và kết luận

### 23.1. Bốn câu cần nhớ

**Một:** Java lambda có thể nắm giữ **giá trị biến cục bộ final/effectively final**; với local kiểu tham chiếu, giá trị đó là **reference tới object**, không phải bản sao object.

**Hai:** một reference không đổi **không** ngăn object bên dưới thay đổi qua alias khác. `final List`, record chứa List mutable, `const` và TypeScript `readonly` đều có những giới hạn riêng.

**Ba:** khi callback sử dụng **field của instance hoặc một state holder mutable**, nó có thể đọc **giá trị hiện thời tại lúc gọi**, không phải giá trị lúc callback được tạo. Bound method reference chọn receiver lúc tạo, nhưng không đóng băng trạng thái receiver.

**Bốn:** callback có thể được gọi **muộn, lặp lại, không được gọi hoặc chạy song song**. Vì vậy side effect, memoization và tính nhất quán dữ liệu phải được thiết kế theo **hợp đồng về thời điểm, số lần thực hiện và ownership**.

### 23.2. Sơ đồ cuối bài

```text
       Callback factory
             |
      dữ liệu cần dùng
          /      \
         /        \
  immutable value   mutable object reference
        |                  |
        v                  v
  capture snapshot    còn alias/writer?
        |               /       \
        |              Không      Có
        |               |          |
        |         ổn định theo   đọc live hoặc
        |         hợp đồng       snapshot/ownership
        |                          |
        +------------+-------------+
                     |
            Callback được gọi
             /      |       \
          ngay     về sau   song song
                     |
              kết quả / lỗi /
            side effects được
            kiểm chứng rõ ràng
```

### 23.3. Một mẫu quyết định dùng trong công việc

Giả sử có lời gọi:

```java
List<Result> results = inputs.stream()
    .map(callback)
    .toList();
```

Đừng chỉ hỏi “`callback` có đúng kiểu `Function<Input,Result>` không?”. Hãy hỏi:

- `callback` có nắm giữ **giá trị bất biến** hay **tham chiếu mutable**?
- Nếu một nơi khác đổi policy ngay trước hoặc trong terminal, kết quả có được phép đổi không?
- Nếu một ngày đổi `stream()` thành `parallelStream()`, callback có còn non-interfering và thread-safe không?
- Nếu logging được đưa vào callback, số dòng log có phải là một phần hợp đồng không?
- Nếu cần replay kết quả, có lưu được **version/snapshot đầu vào** không?

Khi trả lời rõ những câu hỏi ấy, hàm bậc cao không còn là “ma thuật giấu biến” mà trở thành **một công cụ biểu diễn sự phụ thuộc và hợp thành**.

**Kết luận:** tư duy lập trình hàm không yêu cầu cấm callback hay cấm mọi state mutable. Nó yêu cầu ta biết **điều gì là giá trị**, **điều gì là tham chiếu tới trạng thái có thể đổi**, và **sự thay đổi ấy có quan sát được ở đâu**. Hãy chọn capture snapshot khi cần kết quả ổn định, chọn live reader khi nghiệp vụ thực sự muốn dữ liệu hiện tại, dùng immutable value objects hoặc ownership để kiểm soát alias, và giữ hiệu ứng bắt buộc ở ranh giới có lỗi/retry/transaction rõ. Nhờ đó, lambda và hàm bậc cao vừa ngắn gọn vừa có thể suy luận, kiểm thử, tái sử dụng và mở rộng an toàn.






