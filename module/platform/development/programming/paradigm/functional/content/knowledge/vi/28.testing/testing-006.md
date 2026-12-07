# Kiểm tra tính bất biến và phát hiện thay đổi dữ liệu nguồn

Một phép tính doanh thu nhận danh sách dòng đơn hàng, tính tổng rồi trả báo cáo. Kết quả số học có thể đúng nhưng chương trình vẫn mắc lỗi nghiêm trọng nếu trong quá trình tính toán nó **sắp xếp trực tiếp danh sách nguồn**, **sửa số lượng trên một dòng hàng**, hoặc **trả ra một List dùng chung** để caller có thể làm thay đổi báo cáo sau khi phương thức kết thúc.

~~~java
import java.util.ArrayList;
import java.util.List;

List<Integer> source = new ArrayList<>(List.of(3, 1, 2));

// Dù chỉ định "trả các phần tử theo thứ tự", cách này SỬA nguồn:
source.sort(Integer::compareTo);

System.out.println(source); // [1, 2, 3]
~~~

Nếu các thành phần khác còn giữ tham chiếu `source`, việc sort có thể thay đổi hành vi của chúng. Một bài kiểm thử chỉ xác nhận **danh sách kết quả được sắp đúng** sẽ không phát hiện được tác dụng phụ này.

Ngược lại:

~~~java
List<Integer> sorted = source.stream()
    .sorted()
    .toList();
~~~

Phép tính tạo một kết quả mới, không sắp xếp `source` tại chỗ. Tuy nhiên, việc `toList()` trả list không cho sửa **chưa bảo đảm từng object trong list là bất biến**. Do đó kiểm thử phải xét nhiều lớp: nguồn, phần tử nguồn, kết quả, aliasing và vòng đời sau khi gọi.

Bài học thuộc chương **Kiểm thử** của module **FUNCTIONAL_PROGRAMMING**: nắm tư duy lập trình hàm qua **pure function, dữ liệu bất biến, hàm bậc cao, hợp thành, đệ quy, lazy evaluation, tác dụng phụ và đánh đổi trong thiết kế**. Chủ đề trực tiếp ở đây là xây **bằng chứng kiểm thử** rằng một phép biến đổi quan sát được như hàm thuần, ngay cả khi mã triển khai dùng cấu trúc mutable cục bộ.

Sau bài học, bạn có thể:

- Phân biệt **không sửa nguồn**, **không cho sửa kết quả**, **bất biến nông/sâu**, **snapshot độc lập** và **hành vi có tính thuần**.
- Tìm đường chia sẻ tham chiếu mutable trong object graph bằng sơ đồ và bài kiểm thử phản ví dụ.
- Viết kiểm thử Java 17/JUnit Jupiter xác minh đầu vào giữ nguyên **trước, trong phạm vi hợp đồng, và sau phép biến đổi**, kể cả nhánh thất bại.
- Kiểm tra constructor/accessor có **defensive copy**, các bản sao nested collection và mutable element.
- Kết hợp **assertion ví dụ**, **property-based testing**, **metamorphic testing** và **mutation testing** để phát hiện lỗi mà kiểm thử chỉ xem output bỏ sót.
- Thiết kế bộ kiểm thử cho Stream pipeline, collector, parallel stream và concurrent access mà không nhầm một lần chạy thành chứng minh không có race.
- Xây một ví dụ Java 17 hoàn chỉnh: đầu vào là dòng hàng mutable có thể bị sửa, đầu ra là báo cáo bất biến và tách khỏi dữ liệu nguồn.

Các đoạn Java dùng Java 17; những bài kiểm thử minh họa dùng JUnit Jupiter 5 và cần dependency JUnit Jupiter trong dự án. Các snippet ngắn được giải thích trong ngữ cảnh, còn case study ở phần sau có chương trình độc lập.

## 1. Bất biến là hợp đồng về hành vi quan sát

Trong lập trình hàm, một **pure function** về lý tưởng có hai đặc tính:

1. **Tính xác định theo đầu vào:** cùng các giá trị đầu vào thì trả cùng giá trị đầu ra (referential transparency trong phạm vi mô hình).
2. **Không có tác dụng phụ quan sát được:** không sửa dữ liệu bên ngoài, không ghi database, không phụ thuộc đồng hồ/random/biến toàn cục không được truyền vào.

Một method Java có thể dùng `ArrayList` nội bộ để tính toán nhưng vẫn có hành vi thuần nếu không để mutation đó thoát ra ngoài:

~~~java
import java.util.ArrayList;
import java.util.List;

static List<String> normalize(List<String> source) {
    ArrayList<String> local = new ArrayList<>();
    for (String value : source) {
        local.add(value.strip().toLowerCase(java.util.Locale.ROOT));
    }
    return List.copyOf(local);
}
~~~

`local` là mutable nhưng được tạo mới trong phương thức; caller không giữ tham chiếu tới nó. Output là list không cho sửa cấu trúc chứa các `String` bất biến. Với một `source` có nội dung ổn định trong thời gian gọi và không có `null`, method này không sửa nguồn.

**Không đánh đồng tính thuần với việc chỉ sử dụng Stream/lambda.** Một `Stream.map` ghi vào shared list cũng có side effect. Ngược lại, mutation **cục bộ, không quan sát được** có thể là tối ưu triển khai hợp lệ.

### 1.1. Kiểm thử không thể chứng minh tất cả trạng thái của chương trình

Một bài kiểm thử pass chứng minh **trong các trường hợp và môi trường đã chạy**, kết quả phù hợp oracle của test. Nó không tự chứng minh tính bất biến cho **mọi** input, mọi alias và mọi lịch chạy song song.

Cần phối hợp:

- Thiết kế kiểu giúp **trạng thái không hợp lệ khó biểu diễn**.
- Sao chép bảo vệ ở ranh giới sở hữu.
- Kiểm thử ví dụ và dữ liệu biên.
- Property-based/metamorphic tests.
- Review, công cụ phân tích, mutation testing và kiểm thử đồng thời khi cần.

## 2. Phân biệt sáu khái niệm thường bị lẫn

| Khái niệm | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Không sửa input** | Phương thức có thay đổi dữ liệu caller đưa vào không? | Không gọi `source.sort`, `removeIf` trên list nguồn |
| **Output unmodifiable** | Caller có thể gọi `add`/`put` để sửa cấu trúc kết quả không? | `List.copyOf`, `Stream.toList` |
| **Snapshot độc lập** | Mutation nguồn **sau khi trả về** có đổi kết quả đã tính không? | Copy cấu trúc và phần tử cần thiết |
| **Deep immutability** | Có đường nào sửa được object con của kết quả không? | Chỉ giữ `String`, `record` chứa giá trị bất biến, hoặc deep copy |
| **Thread-safety** | Nhiều luồng đọc/sửa có đúng hợp đồng không? | Input immutable và publication an toàn; không chia sẻ mutation không đồng bộ |
| **Determinism/purity** | Cùng đầu vào có cho cùng kết quả, không có hiệu ứng ngoài không? | Không đọc clock, random hoặc cache mutable ẩn |

Hai tình huống cụ thể:

~~~text
Case A:
  caller có List mutable
      |
      +-- method dùng stream().sorted().toList()
      |
      +-- source không đổi
      +-- result List không sửa được

Case B:
  caller có List<MutableItem>
      |
      +-- method dùng stream().toList()
      |
      +-- source không đổi
      +-- result List không cho add
      +-- nhưng cả hai List chứa cùng MutableItem reference
~~~

Trong Case B, người gọi có thể `item.setPrice(...)` qua tham chiếu ban đầu, và khi đọc `result.get(0).price()` sẽ thấy giá mới. **Không sửa cấu trúc list không đồng nghĩa bản chụp dữ liệu độc lập.**

### 2.1. Hãy xác định đơn vị cần bất biến

Một hệ thống có thể chỉ yêu cầu **vị trí phần tử** trong list không đổi, nhưng cho phép thuộc tính bên trong thay đổi. Hệ thống khác yêu cầu cả **cấu trúc lẫn trạng thái phần tử** giữ nguyên tại thời điểm chốt hóa đơn. Bài kiểm thử phải xuất phát từ **hợp đồng cụ thể**; không nên mặc định mọi object trong thế giới Java là deep-immutable.

## 3. Object graph và aliasing: nguyên nhân phổ biến của mutation “không thấy”

**Aliasing** là việc hai hoặc nhiều biến/đường truy cập cùng trỏ tới **một object mutable**.

~~~java
import java.util.ArrayList;
import java.util.List;

List<String> original = new ArrayList<>(List.of("Java"));
List<String> alias = original;

alias.add("FP");
System.out.println(original); // [Java, FP]
~~~

Hai biến `original`, `alias` không phải hai bản sao. Chúng cùng trỏ một List:

~~~text
original --------\
                  --> ArrayList@A [Java, FP]
alias -----------/
~~~

Ngay cả khi tạo **bản sao list ngoài**, phần tử mutable ở trong vẫn có thể bị chia sẻ:

~~~java
final class MutablePoint {
    int x;
    MutablePoint(int x) { this.x = x; }
}

MutablePoint point = new MutablePoint(1);
List<MutablePoint> source = new ArrayList<>(List.of(point));
List<MutablePoint> copy = new ArrayList<>(source);

point.x = 9;
System.out.println(copy.get(0).x); // 9
~~~

~~~text
source List@A --[0]--\
                      --> MutablePoint@P {x=9}
copy   List@B --[0]--/
~~~

`new ArrayList<>(source)`, `List.copyOf(source)` và `stream().toList()` đều có thể giữ **cùng tham chiếu phần tử**. Đó là một **shallow copy** của cấu trúc list, không phải sao chép mọi object ở dưới.

### 3.1. Vì sao so reference không đủ?

~~~java
System.out.println(source == copy);        // false
System.out.println(source.get(0) == copy.get(0)); // true
~~~

Hai list là hai object khác nhau, nhưng **chứa cùng `MutablePoint`**. Một test chỉ có `assertNotSame(source, copy)` có thể pass dù yêu cầu snapshot độc lập bị vi phạm.

### 3.2. Kiểm tra theo đường truy cập, không chỉ theo tên lớp

Nếu `Report` chứa `Map<String,List<OrderLine>>`, phải xét:

~~~text
Report -> Map mutable?
            -> List mutable?
                -> OrderLine mutable?
                    -> tags List mutable?
                        -> Tag object mutable?
~~~

Mỗi cạnh trong object graph có thể dẫn tới một **alias**. Không thể kết luận deep immutability chỉ vì lớp ngoài cùng là `record` hoặc trường được khai báo `final`.

## 4. Thiết kế một hợp đồng kiểm thử bốn chiều

Đối với hàm `R transform(Source source)`, có thể viết các mục tiêu:

~~~text
T0: chụp trạng thái nguồn trước khi gọi
T1: gọi transform(source) -> result
T2: so nguồn hiện tại với T0
T3: cố sửa result -> phải bị từ chối theo hợp đồng
T4: cố sửa source sau khi transform -> result phải giữ snapshot cũ
T5: gọi lại với dữ liệu tương đương -> giá trị result tương đương
~~~

| Trục kiểm thử | Câu hỏi | Test oracle |
| --- | --- | --- |
| **Input preservation** | `transform` có sửa nguồn? | Snapshot trước/sau bằng nhau về nội dung |
| **Output immutability** | Có thể thay đổi result trực tiếp? | Hành vi sửa bị từ chối hoặc không có API mutation |
| **Alias isolation** | Nguồn sửa **sau khi gọi** có tác động result? | Result vẫn bằng snapshot giá trị đã lưu |
| **Repeatability** | Cùng dữ liệu có cho cùng kết quả? | So theo value equality/định dạng canonical |

Không phải hàm nào cũng phải bảo đảm T4: một **live view** được thiết kế có chủ đích có thể cập nhật theo nguồn. Khi ấy phải ghi rõ là view, không gọi nó là **immutable snapshot**.

### 4.1. Tránh test tự làm thay đổi chính fixture trước khi đo

~~~java
// Không đáng tin nếu "before" vẫn là một alias:
List<String> before = source;
transform(source);
assertEquals(before, source); // Luôn dễ pass vì hai biến cùng list!
~~~

Muốn kiểm tra chính xác, `before` phải là **ảnh chụp độc lập của trạng thái cần bảo vệ**, không phải reference thứ hai tới cùng object.

## 5. Unmodifiable collection khác defensive copy

Java cung cấp nhiều cách trả collection không cho sửa. Chúng không hoàn toàn tương đương.

~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

List<String> backing = new ArrayList<>(List.of("A"));

List<String> view = Collections.unmodifiableList(backing);
List<String> snapshot = List.copyOf(backing);

backing.add("B");

System.out.println(view);     // [A, B]
System.out.println(snapshot); // [A]
~~~

`Collections.unmodifiableList` tạo **view không cho sửa qua view đó**; backing list vẫn có thể thay đổi qua biến khác. `List.copyOf` tạo **một danh sách không cho sửa cấu trúc**, độc lập với thay đổi sau này của backing mutable list.

**Lưu ý:** `List.copyOf` có thể trả lại instance sẵn có khi đủ điều kiện; không được khẳng định nó luôn tạo reference mới. Hợp đồng quan trọng là **độc lập khỏi backing mutable** và không cho sửa cấu trúc, không phải identity.

### 5.1. Bảng phân biệt

| Biểu thức | Cho sửa qua reference trả về? | Thay đổi backing sau đó có thể hiện trên output? | Deep copy phần tử? |
| --- | --- | --- | --- |
| `new ArrayList<>(source)` | Có | Không ở cấu trúc list | Không |
| `Collections.unmodifiableList(source)` | Không | **Có** | Không |
| `List.copyOf(source)` | Không | Không ở cấu trúc list | Không |
| `source.stream().toList()` | Không | Không ở cấu trúc list | Không |
| `source.stream().collect(toList())` | Không được hứa mutability cụ thể | Không ở cấu trúc list | Không |

Không nên suy từ implementation hiện tại của `Collectors.toList()` rằng nó **luôn trả `ArrayList` mutable**; Java API không cam kết điều đó.

### 5.2. `null` là một phần hợp đồng sao chép

`List.copyOf` từ chối phần tử `null`. `Stream.toList()` cho phép null theo hợp đồng, nhưng vẫn không cho sửa cấu trúc. Vì vậy, một thay đổi từ `stream().toList()` sang `List.copyOf` có thể làm **đổi hành vi với input nullable**. Viết test cho chính sách nullability thay vì đoán.

## 6. `record` và `final`: giảm mutation, chưa đủ cho bất biến sâu

Java `record` sinh constructor, accessor và value equality cho các component, nhưng không tự làm bất biến object được tham chiếu.

~~~java
import java.util.ArrayList;
import java.util.List;

record Basket(List<String> tags) {}

List<String> mutableTags = new ArrayList<>(List.of("java"));
Basket basket = new Basket(mutableTags);

mutableTags.add("fp");
System.out.println(basket.tags()); // [java, fp]
~~~

`Basket.tags` là **field final** theo hình thức của record, nhưng nó tham chiếu đến một List mutable.

### 6.1. Defensive copy ở constructor

~~~java
import java.util.List;
import java.util.Objects;

record SafeBasket(List<String> tags) {
    SafeBasket {
        Objects.requireNonNull(tags, "tags");
        tags = List.copyOf(tags);
    }
}
~~~

Với compact constructor, gán lại biến tham số `tags` có nghĩa component field sẽ nhận **bản sao** sau khi constructor chạy. Điều này bảo vệ cấu trúc List:

~~~java
List<String> external = new ArrayList<>(List.of("java"));
SafeBasket safe = new SafeBasket(external);

external.add("fp");
System.out.println(safe.tags()); // [java]
// safe.tags().add("kotlin"); // UnsupportedOperationException
~~~

### 6.2. Nếu component chứa object mutable?

~~~java
record Box(List<MutablePoint> points) {
    Box {
        points = List.copyOf(points);
    }
}
~~~

Ở đây `List` không sửa cấu trúc được, nhưng `MutablePoint.x` vẫn có thể bị đổi qua alias. Muốn **deep snapshot**, hãy chuyển mỗi `MutablePoint` sang `record Point(int x)` hoặc một kiểu giá trị bất biến, rồi mới tạo `List.copyOf`.

### 6.3. `final` không khóa trạng thái object con

~~~java
final class Holder {
    final List<String> values;

    Holder(List<String> values) {
        this.values = values;
    }
}
~~~

`final` chỉ ngăn **gán lại field** sau constructor, không ngăn `values.add(...)`. Kiểm thử phải xem cả đường sửa **thông qua reference**.

## 7. Kiểm thử bất biến cho mảng, Date và các kiểu mutable khác

Mảng Java là mutable, kể cả khi field là `private final`:

~~~java
import java.util.Arrays;
import java.util.Objects;

final class KeyBytes {
    private final byte[] bytes;

    KeyBytes(byte[] bytes) {
        Objects.requireNonNull(bytes, "bytes");
        this.bytes = bytes.clone();
    }

    byte[] bytes() {
        return bytes.clone();
    }

    @Override
    public boolean equals(Object other) {
        return other instanceof KeyBytes that
            && Arrays.equals(bytes, that.bytes);
    }

    @Override
    public int hashCode() {
        return Arrays.hashCode(bytes);
    }
}
~~~

Ta copy **lúc nhận** và **lúc trả**. Nếu chỉ copy ở constructor nhưng getter trả `bytes` trực tiếp, caller vẫn có thể sửa trạng thái bên trong sau khi tạo.

### 7.1. Bài kiểm thử hai chiều

~~~java
byte[] raw = {1, 2, 3};
KeyBytes key = new KeyBytes(raw);

raw[0] = 99;
System.out.println(key.bytes()[0]); // 1

byte[] exposed = key.bytes();
exposed[1] = 88;
System.out.println(key.bytes()[1]); // 2
~~~

Đây là hai thuộc tính **khác nhau**: không giữ alias đầu vào, và không để lộ alias khi trả.

### 7.2. `Date` so với `Instant`

`java.util.Date` là mutable:

~~~java
import java.util.Date;

Date date = new Date(0);
Date alias = date;
alias.setTime(12_345L);
System.out.println(date.getTime()); // 12345
~~~

Với snapshot thời gian, `java.time.Instant` có tính bất biến và diễn đạt **mốc thời gian** tốt hơn; nếu bắt buộc tương thích API nhận/trả `Date`, có thể dùng `new Date(date.getTime())` ở cả hai phía và kiểm thử biến đổi thời gian sau khi gọi.

### 7.3. ByteBuffer, builders và view

`ByteBuffer` có vị trí/giới hạn mutable và có thể chia sẻ backing storage qua `slice`/`duplicate`/read-only view. `Collections.unmodifiableList` cũng là view. Vì vậy, chỉ dùng tên “readOnly” không chứng minh snapshot dữ liệu byte độc lập; hãy kiểm tra cả **nội dung backing** và **các đường alias**.

## 8. Bất biến sâu: xác định điểm dừng của bản sao

Ví dụ đầu vào có cấu trúc:

~~~text
List<Order>
  -> Order
     -> String id
     -> List<Tag>
        -> Tag { mutable String name }
~~~

Một snapshot có thể cần:

~~~text
List<OrderView>
  -> OrderView record
     -> String id
     -> List<String> tagNames
~~~

Tại đây, mỗi `Tag.name` được **đọc thành String bất biến** trong quá trình chuyển đổi; list tên được `List.copyOf`, và danh sách `OrderView` ngoài cũng được `List.copyOf` hoặc `Stream.toList()`. Nếu không giữ `Tag` mutable trong kết quả, đường alias tới tag nguồn bị cắt.

### 8.1. Quy tắc copy “đủ sâu” theo invariant

Không nhất thiết deep-copy toàn bộ object graph bất kể loại nào:

- `String`, `BigInteger`, `LocalDate`, `Instant`, record chỉ chứa component immutable thường có thể chia sẻ an toàn.
- `List`, `Map`, array, builder và object có setter cần copy hoặc đổi sang immutable representation.
- Quan hệ lồng nhau cần xem **tất cả reference** mà output giữ.
- Nếu object có graph vòng (cyclic graph), deep-copy không còn đơn giản; có thể cần identity map trong quá trình copy, hoặc tạo DTO dạng cây với quy tắc cắt vòng.
- Nếu dữ liệu quá lớn, snapshot sâu có chi phí CPU/bộ nhớ; có thể cân nhắc **ownership transfer**, cấu trúc persistent data structure hoặc versioned snapshot với hợp đồng rõ.

### 8.2. Cẩn thận với Map có List value

~~~java
Map<String, List<String>> groups = new java.util.HashMap<>();
groups.put("A", new ArrayList<>(List.of("java")));

Map<String, List<String>> outerOnly = Map.copyOf(groups);
groups.get("A").add("fp");

System.out.println(outerOnly.get("A")); // [java, fp]
~~~

`Map.copyOf` không deep-copy list value. Một cách tạo snapshot của cấu trúc hai tầng:

~~~java
Map<String, List<String>> deepStructure =
    groups.entrySet().stream()
        .collect(java.util.stream.Collectors.toUnmodifiableMap(
            Map.Entry::getKey,
            entry -> List.copyOf(entry.getValue())
        ));
~~~

Với String immutable, hai tầng collection được bảo vệ cấu trúc. Nếu value là `List<MutablePoint>`, còn phải chuyển từng point thành kiểu bất biến.

## 9. Chụp trạng thái nguồn trước phép biến đổi: chọn đúng test oracle

Để phát hiện mutation, test phải lưu **giá trị cần bảo vệ** trước khi gọi hàm, chứ không chỉ sao chép tham chiếu.

~~~java
import java.util.ArrayList;
import java.util.List;

List<Integer> source = new ArrayList<>(List.of(3, 1, 2));
List<Integer> before = List.copyOf(source);

List<Integer> actual = source.stream().sorted().toList();

org.junit.jupiter.api.Assertions.assertEquals(
    List.of(3, 1, 2), source
);
org.junit.jupiter.api.Assertions.assertEquals(
    before, source
);
org.junit.jupiter.api.Assertions.assertEquals(
    List.of(1, 2, 3), actual
);
~~~

Với `Integer` immutable, `List.copyOf(source)` đủ để giữ trạng thái cần kiểm: **thứ tự và giá trị**. Với một `List<MutableOrder>`, nó chỉ copy list ngoài; muốn biết `MutableOrder.quantity` có đổi hay không phải **chụp giá trị quantity** ở một DTO/record khác.

### 9.1. Snapshot bằng record chỉ chứa giá trị immutable

~~~java
record Order(String id, int quantity) {}
record OrderState(String id, int quantity) {}

List<Order> orders = List.of(
    new Order("A", 2),
    new Order("B", 3)
);

List<OrderState> before = orders.stream()
    .map(order -> new OrderState(order.id(), order.quantity()))
    .toList();
~~~

Hai `record` trong ví dụ đều chứa `String` và `int` nên không có thành phần mutable. Trong một bài test với class `MutableOrder` có setter, cùng cách tạo `OrderState` giúp chụp giá trị **trước khi method được kiểm thử có cơ hội thay đổi**.

### 9.2. Vì sao so `equals` của object gốc có thể che lỗi?

Nếu `equals` của một entity chỉ dùng `id`, thay đổi `amountCents` có thể không làm `equals` đổi. Ví dụ:

~~~java
final class MutableInvoice {
    final String id;
    long amountCents;

    MutableInvoice(String id, long amountCents) {
        this.id = id;
        this.amountCents = amountCents;
    }

    @Override
    public boolean equals(Object other) {
        return other instanceof MutableInvoice that
            && id.equals(that.id);
    }

    @Override
    public int hashCode() {
        return id.hashCode();
    }
}
~~~

Một test `assertEquals(beforeEntity, afterEntity)` có thể pass dù `amountCents` đã đổi, vì equality bỏ qua trường đó. Hãy so **những thuộc tính mà hợp đồng bất biến bảo vệ**, hoặc tạo một snapshot giá trị bao gồm chúng.

### 9.3. Kiểm tra cả thứ tự nếu thứ tự là hợp đồng

`assertEquals` trên `List` kiểm tra thứ tự. Trên `Set`, equality không kiểm tra iteration order. Trên `Map`, equality không kiểm tra thứ tự duyệt của key.

Nếu nguồn phải giữ thứ tự, đừng chỉ chuyển nó thành `Set` trước khi so:

~~~java
// Có thể che mất lỗi reorder nếu phần tử vẫn giống nhau.
// assertEquals(new HashSet<>(before), new HashSet<>(source));
~~~

Lựa chọn oracle phải phản ánh **đúng thuộc tính**: danh sách có thứ tự, tập không trùng, map key/value, hoặc chuỗi canonical đã sắp xếp.

## 10. JUnit Jupiter: mẫu kiểm thử “không sửa input”

Một method cần được kiểm thử:

~~~java
import java.util.List;

static List<String> normalizedSorted(List<String> source) {
    return source.stream()
        .map(String::strip)
        .sorted()
        .toList();
}
~~~

Test JUnit Jupiter:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;

class NormalizationTest {

    static List<String> normalizedSorted(List<String> source) {
        return source.stream()
            .map(String::strip)
            .sorted()
            .toList();
    }

    @Test
    void transformationDoesNotMutateInputList() {
        List<String> source = new ArrayList<>(
            List.of(" Z ", "A ", "B")
        );
        List<String> before = List.copyOf(source);

        List<String> output = normalizedSorted(source);

        assertEquals(List.of("A", "B", "Z"), output);
        assertEquals(before, source);
        assertEquals(List.of(" Z ", "A ", "B"), source);
    }

    @Test
    void resultDoesNotAllowStructuralChange() {
        List<String> output = normalizedSorted(
            List.of(" B ", " A ")
        );

        assertThrows(
            UnsupportedOperationException.class,
            () -> output.add("C")
        );
    }

    @Test
    void laterMutationOfSourceDoesNotChangeResult() {
        List<String> source = new ArrayList<>(List.of(" B ", " A "));
        List<String> output = normalizedSorted(source);
        List<String> expected = List.of("A", "B");

        source.clear();
        source.add("X");

        assertEquals(expected, output);
    }
}
~~~

Ba bài test kiểm **ba trục riêng**: output đúng cùng input không đổi, output không sửa được, và output độc lập với thay đổi cấu trúc nguồn sau khi trả về.

### 10.1. Chụp trước cả dữ liệu phần tử

Nếu `source` là `List<MutableInvoice>`, `List.copyOf(source)` vẫn chứa **cùng MutableInvoice**. Để phát hiện setter được gọi trong phép tính:

~~~java
record InvoiceState(String id, long amountCents) {}

static List<InvoiceState> snapshot(List<MutableInvoice> invoices) {
    return invoices.stream()
        .map(x -> new InvoiceState(x.id, x.amountCents))
        .toList();
}
~~~

Sau đó:

~~~java
List<InvoiceState> before = snapshot(invoices);
var result = computeReport(invoices);
assertEquals(before, snapshot(invoices));
~~~

Trong snippet, `computeReport` đại diện cho hàm đang được kiểm thử; phương thức ấy cần được triển khai theo bài toán thực. Tất cả giá trị trong `InvoiceState` là immutable nên test không bị alias từ nguồn làm thay đổi expected.

## 11. Thử sửa output: kiểm tra cả tầng ngoài lẫn tầng trong

Nếu output là:

~~~java
Map<String, List<String>> report =
    Map.of("Tech", List.of("java", "fp"));
~~~

có ít nhất hai hành động sửa cấu trúc cần kiểm:

~~~java
import static org.junit.jupiter.api.Assertions.*;

assertThrows(
    UnsupportedOperationException.class,
    () -> report.put("Ops", List.of())
);

assertThrows(
    UnsupportedOperationException.class,
    () -> report.get("Tech").add("sql")
);
~~~

Nhưng nếu output là `Map<String,List<MutablePoint>>`, việc không thể `put` và không thể `add` **vẫn chưa đủ**: caller còn có thể `report.get("Tech").get(0).x = 42`. Kiểm thử cần tấn công mọi đường mutate mà contract cấm.

### 11.1. Test lỗi ở constructor và getter

Với `KeyBytes` ở mục 7, hai phép mutation thử nghiệm là:

~~~java
byte[] original = {1, 2, 3};
KeyBytes key = new KeyBytes(original);

original[0] = 7;
assertEquals(1, key.bytes()[0]);

byte[] returned = key.bytes();
returned[1] = 9;
assertEquals(2, key.bytes()[1]);
~~~

Nếu test chỉ sửa đầu vào ban đầu, một getter trả trực tiếp mảng nội bộ vẫn có thể lọt. Nếu chỉ sửa array getter trả, một constructor không defensive-copy input cũng có thể lọt. Cần kiểm thử **hai chiều sở hữu**.

### 11.2. `assertThrows` chỉ hợp lý khi hợp đồng thực sự không cho sửa

Một API cố ý trả `ArrayList` mutable **không cần** ném exception khi caller `.add`. Khi đó yêu cầu có thể là **đầu vào không bị sửa khi caller sửa output**:

~~~java
List<String> source = new ArrayList<>(List.of("A"));
List<String> result = new ArrayList<>(source);

result.add("B");
assertEquals(List.of("A"), source);
~~~

Nói cách khác, **unmodifiable output** và **không alias input** là hai tính chất độc lập. Test phải dựa trên hợp đồng thực tế, không ép mọi API trả collection immutable.

## 12. Nhánh thất bại: exception không được để lại nguồn đã bị sửa

Một bug khó phát hiện là **mutation xảy ra trước khi phát hiện input sai**:

~~~java
import java.util.List;

static List<Integer> badTransform(List<Integer> values) {
    values.sort(Integer::compareTo); // Đã sửa nguồn.
    if (values.contains(-1)) {
        throw new IllegalArgumentException("Invalid item");
    }
    return List.copyOf(values);
}
~~~

Test chỉ kiểm exception:

~~~java
assertThrows(
    IllegalArgumentException.class,
    () -> badTransform(new ArrayList<>(List.of(3, -1, 2)))
);
~~~

sẽ **pass**, dù source đã bị sort. Test tốt hơn:

~~~java
List<Integer> values = new ArrayList<>(List.of(3, -1, 2));
List<Integer> before = List.copyOf(values);

assertThrows(IllegalArgumentException.class,
    () -> badTransform(values));

assertEquals(before, values); // THẤT BẠI: nguồn đã bị sort.
~~~

### 12.1. Giải pháp: validate, rồi tạo kết quả mới

~~~java
static List<Integer> safeTransform(List<Integer> values) {
    if (values.stream().anyMatch(x -> x == -1)) {
        throw new IllegalArgumentException("Invalid item");
    }
    return values.stream().sorted().toList();
}
~~~

`safeTransform` không sửa `values` dù trả thành công hay ném exception theo đường kiểm tra đã định nghĩa. Nếu có `null`, predicate `x == -1` có thể unbox gây `NullPointerException`; cần thêm chính sách null rõ ràng nếu input có thể nullable.

### 12.2. Không nhầm “không sửa input” với transaction toàn hệ thống

Một method có thể không sửa source Java nhưng **đã ghi database** trước khi ném exception. Các test in-memory không chứng minh rollback transaction. Khi hợp đồng yêu cầu không có side effect sau thất bại, cần test ở **ranh giới I/O** hoặc dùng fake để quan sát call/commit, và tích hợp với transaction thực.

## 13. Chọn oracle theo giá trị thay vì tham chiếu hoặc chuỗi hiển thị

Trong Java:

~~~java
record Price(long cents) {}

Price a = new Price(100);
Price b = new Price(100);

System.out.println(a == b);      // false
System.out.println(a.equals(b)); // true
~~~

Kiểm thử functional result thường nên so **giá trị**, không bắt buộc `assertSame` cho object mới. `assertSame` hữu ích khi **identity là chính hợp đồng** (ví dụ singleton hoặc cache ownership), không phải cách mặc định để kiểm bất biến.

### 13.1. Test oracle nên độc lập implementation

Đừng tạo expected bằng cách gọi lại chính function cần test:

~~~java
// Không có giá trị kiểm chứng độc lập:
// assertEquals(report(input), report(input));
~~~

Nó có thể pass khi function sai nhưng deterministic. Hãy:

- Dùng ví dụ nhỏ với expected tính bằng tay.
- Dùng một reference implementation đơn giản, độc lập về cách viết.
- Dùng property/metamorphic relation mà function phải thỏa.
- Kết hợp test input không đổi và test alias isolation.

### 13.2. Tránh so `toString()` làm oracle chính

`toString()` có thể đổi do format hoặc có thể không in một trường mutable quan trọng. Nếu cần bảo đảm **serialization** output deterministic, có test riêng cho định dạng; còn tính bất biến nên được kiểm theo **trạng thái có nghĩa**.

## 14. Stream pipeline: `map`/`filter` có thể giấu mutation

`Stream.map` là tên phép biến đổi, nhưng **lambda truyền vào không tự trở thành hàm thuần**:

~~~java
import java.util.List;

final class MutableScore {
    final String id;
    int points;

    MutableScore(String id, int points) {
        this.id = id;
        this.points = points;
    }
}

List<MutableScore> scores = List.of(
    new MutableScore("A", 2),
    new MutableScore("B", 4)
);

List<MutableScore> result = scores.stream()
    .map(score -> {
        score.points *= 2; // SỬA object nguồn.
        return score;
    })
    .toList();
~~~

Test chỉ nhìn `result` có điểm 4 và 8 sẽ không bắt được bug, vì `scores` **cũng bị thay đổi**. Hãy chụp `List<ScoreState>` trước:

~~~java
record ScoreState(String id, int points) {}

List<ScoreState> before = scores.stream()
    .map(x -> new ScoreState(x.id, x.points))
    .toList();
~~~

**Quan trọng:** `before` phải được tạo **trước khi** thực thi pipeline có mutation. Trong ví dụ đặt đoạn kiểm thử sau đoạn mutation chỉ để minh họa kiểu snapshot; khi viết test thật, thay thứ tự thực thi cho đúng.

### 14.1. Biến đổi đúng: tạo value object mới

~~~java
record DoubledScore(String id, int points) {}

List<DoubledScore> correct = scores.stream()
    .map(s -> new DoubledScore(
        s.id, Math.multiplyExact(s.points, 2)
    ))
    .toList();
~~~

Đối tượng nguồn không bị sửa khi tính `DoubledScore`. Với test phải dựng fixture mới thay vì tái sử dụng `scores` đã bị mutate ở ví dụ anti-pattern.

### 14.2. `peek` và lazy evaluation

~~~java
long count = scores.stream()
    .peek(s -> s.points++)
    .count();
~~~

Không nên coi `peek` là nơi bảo đảm mutation xảy ra trên mọi phần tử. Một số terminal operation như `count()` trên nguồn có kích thước đã biết có thể tối ưu và **không cần chạy các intermediate callback**. Ngoài ra, short-circuiting như `findFirst`, `anyMatch`, `limit` có thể không xử lý mọi phần tử.

Muốn kiểm một pure pipeline, nên assert **giá trị trả về và nguồn**, không assert số lần `peek` được gọi như phần cốt lõi của hợp đồng.

## 15. Parallel stream: kiểm thử data race và sự ổn định của nguồn

Một anti-pattern:

~~~java
import java.util.ArrayList;
import java.util.List;

List<Integer> source = java.util.stream.IntStream
    .range(0, 100_000)
    .boxed()
    .toList();
List<Integer> shared = new ArrayList<>();

source.parallelStream().forEach(shared::add); // Không an toàn.
~~~

`ArrayList` không có hợp đồng `add` đồng thời. Lỗi có thể gây thiếu phần tử, sai thứ tự, trạng thái không nhất quán hoặc exception. Một lần chạy mà `shared.size() == source.size()` **không chứng minh race không tồn tại**.

### 15.1. Thiết kế tốt hơn

~~~java
List<Integer> result = source.parallelStream()
    .map(n -> n * 2)
    .toList();
~~~

Mỗi callback tính từ input riêng; framework giữ result order cho nguồn List ordered và terminal `toList`. Source không bị sửa.

### 15.2. Immutable result không làm input đồng thời trở nên an toàn

Giả sử luồng A thực hiện:

~~~java
List<String> snapshot = mutableSource.parallelStream()
    .map(String::strip)
    .toList();
~~~

và luồng B đang **thêm/xóa phần tử trong `mutableSource`**. Việc result cuối cùng là unmodifiable List **không bảo đảm** traversal đã đọc một ảnh chụp nhất quán. Stream callback phải non-interfering, và nguồn cần ổn định hoặc có cơ chế snapshot/concurrent semantics phù hợp.

### 15.3. Không kiểm tra thứ tự thực thi worker

Với ordered stream, `parallelStream().map(f).toList()` có thể trả **đúng thứ tự input** dù `f` thực thi ngoài thứ tự. Test nên kiểm:

~~~java
List<Integer> expected = List.of(2, 4, 6, 8);
List<Integer> actual = List.of(1, 2, 3, 4)
    .parallelStream()
    .map(n -> n * 2)
    .toList();

assertEquals(expected, actual);
~~~

Đừng yêu cầu `f` luôn chạy trên worker nào hay được gọi theo thứ tự 1→2→3→4. Cũng không thể dùng `forEachOrdered` ở cuối để bảo vệ mutation ở **các bước trung gian**.

## 16. Kiểm thử tương đương tuần tự và song song

Với một pure transformation có **đầu vào bất biến, phép gom đúng luật và kết quả theo cùng hợp đồng**, xử lý tuần tự và song song nên có giá trị tương đương.

~~~java
import java.util.List;
import java.util.stream.Collectors;

List<Integer> source = List.of(9, 3, 2, 7);

List<Integer> sequential = source.stream()
    .map(n -> n * n)
    .sorted()
    .toList();

List<Integer> parallel = source.parallelStream()
    .map(n -> n * n)
    .sorted()
    .toList();

org.junit.jupiter.api.Assertions.assertEquals(
    sequential, parallel
);
~~~

Tuy nhiên, test này **không đủ** để kiểm source có bị sửa. Nếu cả hai pipeline cùng mutate source theo một cách giống nhau, equality output vẫn có thể pass. Phải thêm **snapshot đầu vào trước/sau** và **kiểm alias isolation**.

### 16.1. Phép toán không kết hợp và số thực

Một reduction như `reduce(0, (a,b) -> a-b)` không thỏa luật kết hợp cho parallel. Phép cộng `double` cũng không kết hợp chính xác do làm tròn, nên đòi **bitwise identical** ở mọi lịch gộp có thể sai với hợp đồng số học.

Nếu yêu cầu số học chính xác cho tiền, chọn `long` kèm kiểm soát overflow hoặc `BigInteger`, `BigDecimal` với quy tắc scale/rounding rõ. Một property test phải chọn **quan hệ đúng với miền số**, không áp đặt thuộc tính sai.

### 16.2. Stress test là công cụ phát hiện, không phải chứng minh

Thử nhiều lần với input lớn giúp tăng khả năng thấy race, nhưng không thể đảm bảo bắt được mọi lịch chạy. Phối hợp review quyền sở hữu trạng thái, kiểu bất biến, luật Collector và công cụ kiểm concurrency chuyên biệt khi cần.

## 17. Mutation testing: kiểm tra test có thực sự bắt được thay đổi nguồn

**Mutation testing** là kỹ thuật tạo những thay đổi nhỏ có chủ ý trong mã production (gọi là *mutants*) rồi chạy test. Một test suite tốt sẽ **phát hiện và làm fail** các mutant làm sai hợp đồng.

Với chủ đề bất biến, ví dụ các mutant đáng kiểm:

| Mã đúng | Mutant sai | Test cần làm fail |
| --- | --- | --- |
| `source.stream().sorted().toList()` | `source.sort(...); return source;` | Snapshot input không đổi |
| `List.copyOf(input)` trong constructor | `this.items = input` | Mutation nguồn sau construction không đổi object |
| `bytes.clone()` trong getter | `return bytes` | Sửa array lấy ra không đổi internal state |
| `map(x -> new View(x.value()))` | `map(x -> { x.setValue(...); return x; })` | Snapshot nội dung element không đổi |
| `List.copyOf(labels)` trong nested output | Trả labels mutable trực tiếp | Sửa nested collection bị từ chối, snapshot không đổi |
| `Math.addExact(...)` | Dùng phép cộng có thể overflow âm thầm | Boundary/overflow test |
| Kiểm tra input rồi mới xử lý | Sửa input rồi mới validate | Exception-path test + source unchanged |

Một mutant **sống sót** (test pass) không tự chứng minh test suite kém: có thể là mutant tương đương về hành vi hoặc không thuộc hợp đồng đang kiểm. Nhưng nếu mutant rõ ràng làm **nguồn bị sửa** mà toàn bộ test pass, đó là dấu hiệu bộ kiểm thử thiếu assertion quan trọng.

### 17.1. Phân biệt mutation testing với mutation của fixture

Hai hoạt động có mục đích khác:

- **Mutation testing:** công cụ/chuyên gia thay đổi **mã implementation** để kiểm sức mạnh của test.
- **Mutating fixture:** test chủ động thay đổi **dữ liệu nguồn hoặc output** sau một thao tác để kiểm quyền sở hữu và aliasing.

Với Java, một công cụ mutation testing như PIT có thể hỗ trợ nhiều loại mutant, nhưng không nên mặc định nó sẽ tự tạo chính xác mọi mutant “bỏ defensive copy”. Có thể cần **test thủ công hoặc kiểm tra mã** cho các trường hợp alias cụ thể.

## 18. Property-based testing: kiểm nhiều input hơn một ví dụ cố định

**Property-based testing (PBT)** không chỉ cung cấp input ví dụ; nó tạo ra nhiều dữ liệu theo quy tắc và kiểm những **thuộc tính phải đúng cho mọi giá trị hợp lệ**.

Với hàm:

~~~java
static List<Integer> sortedCopy(List<Integer> input) {
    return input.stream().sorted().toList();
}
~~~

có thể xác định những property:

1. **Input preservation:** `input` giữ nguyên thứ tự và giá trị sau khi gọi.
2. **Permutation:** output chứa cùng đa tập (*multiset*) giá trị với input, không làm mất hoặc nhân đôi phần tử.
3. **Sortedness:** mọi cặp phần tử kề nhau trong output có thứ tự không giảm.
4. **Idempotence theo nội dung:** `sortedCopy(sortedCopy(input))` bằng `sortedCopy(input)`.
5. **Alias isolation ở mức collection:** nếu input mutable được thêm/xóa sau khi gọi, output giữ nguyên.

### 18.1. Viết property bằng công thức

Với `f = sortedCopy`:

\[
\operatorname{sort}(f(xs)) = f(xs)
\]

\[
\operatorname{multiset}(f(xs)) = \operatorname{multiset}(xs)
\]

\[
\operatorname{state}(xs)_{\text{after } f}
= \operatorname{state}(xs)_{\text{before } f}
\]

Cần nhấn mạnh **multiset**, không chỉ `Set`: nếu input là `[2,2,1]`, output hợp lệ phải là `[1,2,2]`, không phải `[1,2]`.

### 18.2. Mẫu pseudo-test sinh dữ liệu

~~~text
property("sortedCopy không sửa nguồn"):
    for each generatedList in many random lists of non-null integers:
        source = mutable copy of generatedList
        before = immutable value snapshot of source

        result = sortedCopy(source)

        assert source == before
        assert result is sorted
        assert frequencyMap(result) == frequencyMap(before)

        mutate source (add / remove / reorder)
        assert result still equals savedResult
~~~

Trong Java, có thể dùng thư viện property-based như **jqwik** hoặc QuickTheories; cần kiểm tra API/dependency theo phiên bản dự án. Đây là **thuật toán kiểm thử**, không phải đoạn mã JUnit đã có khả năng tự sinh dữ liệu nếu chỉ copy nguyên vào test.

### 18.3. Shrinking giúp tìm phản ví dụ tối giản

Giả sử test phát hiện lỗi chỉ khi list có phần tử trùng và một object mutable. Framework PBT có thể thử **thu nhỏ** input để đưa về ví dụ dễ hiểu, chẳng hạn:

~~~text
Ban đầu: 1.000 phần tử với nhiều ID
Thu nhỏ:  2 phần tử có cùng ID, một mutable key
Phản ví dụ: [MutableKey("A"), MutableKey("A")]
~~~

Phản ví dụ đơn giản giúp thấy lỗi ở **equality/hash/aliasing** nhanh hơn việc đọc log từ hàng nghìn phần tử.

### 18.4. Không sinh input ngoài miền rồi kết luận API sai

Nếu hợp đồng `sortedCopy` cấm `null`, generator cần tạo dữ liệu **non-null**, hoặc có property riêng rằng input có null bị báo lỗi. Nếu tất cả phần tử phải có `quantity > 0`, test phải chọn miền hợp lệ và thêm test validation cho quantity không hợp lệ.

Một property không chính xác về miền có thể tạo **false alarm** hoặc khiến đội ngũ sửa sản phẩm theo giả định sai.

## 19. Metamorphic testing: kiểm quan hệ khi thay đổi input có kiểm soát

Khi khó tính expected output tuyệt đối cho một tập lớn, **metamorphic testing** kiểm **quan hệ giữa các lần gọi**.

Ví dụ: `totalQuantity(lines)` tính tổng số lượng không âm bằng `BigInteger`, không đọc trạng thái ngoài:

~~~text
totalQuantity(permutation(lines)) == totalQuantity(lines)
totalQuantity(lines ++ moreLines)
  == totalQuantity(lines) + totalQuantity(moreLines)
totalQuantity([]) == 0
~~~

Những tính chất này đúng vì phép cộng số nguyên chính xác kết hợp và giao hoán. Nhưng với hàm tạo **danh sách theo encounter order**, đảo input **được phép đổi output**. Không được áp dụng permutation invariance một cách máy móc cho mọi hàm.

### 19.1. Kiểm lại sau khi đổi input rồi phục hồi

~~~text
original = source snapshot
result1 = transform(source)

mutate source in a permitted way
result2 = transform(source)

restore source to values equivalent to original
result3 = transform(source)

assert result1 == result3
assert result2 may differ as specified
assert result1 was not retroactively changed
~~~

Quan hệ `result1 == result3` là **repeatability**; điều kiện `result1` không đổi sau mutation là **snapshot isolation**. Đây là hai thuộc tính khác nhau cần test riêng.

### 19.2. Chia input rồi hợp nhất

Với một phép tổng hợp hỗ trợ parallel:

~~~text
aggregate(A ++ B) == combine(aggregate(A), aggregate(B))
~~~

Property này kiểm các luật tương tự **monoid**: identity và associativity. Nếu `combine` dùng mutable container nhưng làm rò alias hoặc bỏ phần tử, phép so khi phân chia input thành nhiều nhánh có thể phát hiện.

**Cẩn thận số thực:** phép cộng `double` không kết hợp chính xác, nên equality tuyệt đối giữa các chiến lược chia/gộp có thể không hợp lệ. Chọn số học chính xác hoặc một chuẩn sai số có ý nghĩa khi kiểm số thực.

## 20. Thiết kế fixture có khả năng làm lộ aliasing

Một fixture chỉ dùng `String` và `Integer` không đủ để phát hiện mọi lỗi deep immutability. Hãy cố tình tạo dữ liệu với **nhiều đường sở hữu**:

~~~text
Caller A --> outer List ------\
                              --> MutableLine@X
Caller B --> direct reference /
                              \
                               --> nested mutable tags
~~~

Những ca nên có:

| Ca | Mục tiêu |
| --- | --- |
| Input list mutable nhưng element immutable | Phát hiện `sort`, `removeIf`, `clear` trên source |
| Input list chứa mutable element | Phát hiện setter trên phần tử nguồn |
| Nhiều phần tử trỏ cùng mutable object | Phát hiện alias giữa các phần tử |
| Mutable nested list/map/array | Phát hiện copy nông |
| Source bị đổi sau khi build result | Phát hiện live view hoặc giữ alias |
| Input rỗng, một phần tử, phần tử trùng | Phát hiện nhánh biên |
| Invalid input gây exception | Phát hiện mutation trước validation |
| Nguồn có encounter order khác thứ tự sort | Phát hiện sort nguồn thay vì sort bản sao |
| Parallel source lớn | Tăng khả năng phát hiện shared mutation |
| Object có equality chỉ theo ID | Phát hiện test oracle bỏ sót field |

### 20.1. Fixture phải được tạo mới cho mỗi test

Nếu một test đổi `source.get(0).setQuantity(100)`, test sau không nên dùng lại cùng static mutable fixture. Điều đó tạo **phụ thuộc thứ tự chạy test** và khiến fail không ổn định.

Giải pháp:

- Factory `newFixture()` tạo instance mới.
- Chụp expected trước mutation.
- Không để source mutable trong static singleton.
- Mỗi test có dữ liệu độc lập, rollback/reset có kiểm chứng khi dùng database.

### 20.2. Không làm expected đổi theo actual

Ví dụ sai:

~~~java
List<MutablePoint> expected = actual;
actual.get(0).x = 99;
assertEquals(expected, actual); // So cùng object graph.
~~~

Thay bằng **immutable value snapshot**:

~~~java
List<Integer> expectedXs = actual.stream()
    .map(p -> p.x)
    .toList();
~~~

Sau khi mutate object, tạo `actualXs` mới và so với `expectedXs`. Với `Integer` immutable, list expected giữ giá trị gốc. Đối với dữ liệu phức tạp, tạo record snapshot chứa các trường cần bảo vệ.

## 21. Case study Java 17: chốt báo cáo từ nguồn mutable

### 21.1. Bài toán và hợp đồng

Một hệ thống nhận danh sách dòng giỏ hàng từ lớp nhập liệu legacy. Dòng hàng có **setter số lượng**, **SKU có thể đổi** và **list nhãn có thể sửa**. Tầng báo cáo phải xây một ảnh chụp tách khỏi nguồn.

**Đầu vào:**

~~~text
List<DraftLine>
  lineId: String
  sku: String (có thể dư whitespace/case khác nhau)
  quantity: int > 0
  tags: List<String> mutable
~~~

**Đầu ra:**

~~~text
Report
  lines: List<LineView> không cho sửa
      LineView:
        lineId: String
        sku: normalized String
        quantity: int
        tags: List<String> normalized, distinct, sorted, không cho sửa
  totalUnits: long
~~~

**Các bất biến được kiểm:**

1. Trong lúc build, không gọi setter hoặc sửa bất kỳ list/tag nguồn.
2. Output không giữ `DraftLine` hoặc mutable tags từ nguồn.
3. Đổi `DraftLine` hay list nguồn **sau khi build** không đổi Report.
4. Report không cho sửa List ngoài hoặc List tags.
5. Thứ tự output theo `(normalizedSku, lineId)`; không sort list input tại chỗ.
6. `lineId` phải duy nhất trong một report; tổng dùng `Math.addExact` để không âm thầm overflow.
7. Input không hợp lệ gây exception **mà không sửa nguồn**.

### 21.2. Chương trình độc lập, không cần thư viện ngoài

~~~java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Objects;
import java.util.Set;

public final class ImmutableOrderReport {

    // Legacy mutable data: được dùng có chủ ý trong ví dụ.
    static final class DraftLine {
        private final String lineId;
        private String sku;
        private int quantity;
        private final List<String> tags;

        DraftLine(
            String lineId, String sku, int quantity, List<String> tags
        ) {
            this.lineId = Objects.requireNonNull(lineId, "lineId");
            this.sku = Objects.requireNonNull(sku, "sku");
            if (lineId.isBlank() || quantity <= 0) {
                throw new IllegalArgumentException("Invalid draft");
            }
            this.quantity = quantity;
            this.tags = new ArrayList<>(
                Objects.requireNonNull(tags, "tags")
            );
        }

        String lineId() { return lineId; }
        String sku() { return sku; }
        int quantity() { return quantity; }

        // API legacy cố ý cho sửa để mô phỏng dữ liệu nguồn.
        List<String> tags() { return tags; }

        void setSku(String sku) {
            this.sku = Objects.requireNonNull(sku, "sku");
        }

        void setQuantity(int quantity) {
            if (quantity <= 0) {
                throw new IllegalArgumentException("quantity <= 0");
            }
            this.quantity = quantity;
        }
    }

    // Value object: cấu trúc bên trong cũng được bảo vệ.
    record LineView(
        String lineId, String sku, int quantity, List<String> tags
    ) {
        LineView {
            Objects.requireNonNull(lineId, "lineId");
            Objects.requireNonNull(sku, "sku");
            Objects.requireNonNull(tags, "tags");
            if (lineId.isBlank() || sku.isBlank() || quantity <= 0) {
                throw new IllegalArgumentException("Invalid view");
            }
            tags = List.copyOf(tags);
        }
    }

    record Report(List<LineView> lines, long totalUnits) {
        Report {
            Objects.requireNonNull(lines, "lines");
            if (totalUnits < 0) {
                throw new IllegalArgumentException("totalUnits < 0");
            }
            lines = List.copyOf(lines);
        }
    }

    static String normalizeSku(String sku) {
        String value = Objects.requireNonNull(sku, "sku")
            .strip()
            .toUpperCase(Locale.ROOT);
        if (value.isEmpty()) {
            throw new IllegalArgumentException("Blank sku");
        }
        return value;
    }

    static List<String> normalizeTags(List<String> tags) {
        Objects.requireNonNull(tags, "tags");
        return tags.stream()
            .map(tag -> Objects.requireNonNull(tag, "tag")
                .strip()
                .toLowerCase(Locale.ROOT))
            .filter(tag -> !tag.isEmpty())
            .distinct()
            .sorted()
            .toList();
    }

    static Report build(List<DraftLine> input) {
        Objects.requireNonNull(input, "input");

        // Validate duplicate IDs mà không làm thay đổi input.
        Set<String> seen = new HashSet<>();
        for (DraftLine draft : input) {
            Objects.requireNonNull(draft, "draft");
            if (!seen.add(draft.lineId())) {
                throw new IllegalArgumentException(
                    "Duplicate lineId: " + draft.lineId()
                );
            }
        }

        // Mỗi dòng nguồn được CHUYỂN thành một record mới.
        List<LineView> lines = input.stream()
            .map(draft -> new LineView(
                draft.lineId(),
                normalizeSku(draft.sku()),
                draft.quantity(),
                normalizeTags(draft.tags())
            ))
            .sorted(
                Comparator.comparing(LineView::sku)
                    .thenComparing(LineView::lineId)
            )
            .toList();

        long totalUnits = lines.stream()
            .mapToLong(LineView::quantity)
            .reduce(0L, Math::addExact);

        return new Report(lines, totalUnits);
    }

    public static void main(String[] args) {
        DraftLine first = new DraftLine(
            "L02", " java ", 2, List.of(" NEW ", "sale", "new")
        );
        DraftLine second = new DraftLine(
            "L01", "FP", 3, List.of("tutorial")
        );

        List<DraftLine> source = new ArrayList<>(
            List.of(first, second)
        );
        Report report = build(source);

        System.out.println(report);
        // Report[lines=[
        //   LineView[lineId=L01, sku=FP,
        //            quantity=3, tags=[tutorial]],
        //   LineView[lineId=L02, sku=JAVA,
        //            quantity=2, tags=[new, sale]]
        // ], totalUnits=5]

        // Nguồn vẫn ở thứ tự L02, L01.
        System.out.println(source.get(0).lineId()); // L02

        // Sửa nguồn SAU khi đã chốt báo cáo.
        first.setQuantity(99);
        first.setSku("CHANGED");
        first.tags().add("urgent");
        source.clear();

        System.out.println(report.totalUnits()); // 5
        System.out.println(report.lines().get(1).sku()); // JAVA
        System.out.println(report.lines().get(1).tags()); // [new, sale]
    }
}
~~~

Trong ví dụ, `DraftLine` là class mutable **cố ý để lộ** các đường sửa của hệ thống cũ. `LineView` và `Report` là các record chứa `String`, primitive và list đã sao chép cấu trúc. Chuỗi `String` là immutable nên không có mutable element ẩn trong report.

### 21.3. Luồng chuyển đổi cắt alias ở đâu?

~~~text
Nguồn:
  ArrayList<DraftLine>@A
    --> DraftLine@D1 --tags--> ArrayList<String>@T1
    --> DraftLine@D2 --tags--> ArrayList<String>@T2
          |
          | đọc các giá trị và chuẩn hóa
          v
Kết quả:
  Report record@R
    --> unmodifiable List<LineView>@L
         --> LineView(id,sku,quantity)
             --> unmodifiable List<String> tag snapshot
~~~

`LineView` **không giữ tham chiếu tới `DraftLine`**. `normalizeTags()` tạo một list String mới từ giá trị đã được đọc, rồi `LineView` bảo vệ tags bằng `List.copyOf`. `Report` cũng bảo vệ list lines.

### 21.4. Vì sao local mutable `HashSet` không phá hợp đồng?

`seen` được tạo mới trong mỗi lời gọi `build` và chỉ dùng để validate tính duy nhất của ID. Caller không có tham chiếu tới nó, và phương thức không sửa bất kỳ `DraftLine` hay `input`. Đây là **mutable state cục bộ được kiểm soát** để hiện thực hành vi thuần, không giống việc cập nhật một Set dùng chung từ bên ngoài.

### 21.5. Đặc điểm hợp đồng còn phải ghi rõ

- `build` giả định input **không bị luồng khác sửa trong thời gian thực thi**. Nếu có concurrent writes, cần snapshot/locking ở tầng sở hữu hoặc cung cấp cấu trúc dữ liệu bất biến ngay từ đầu.
- `Locale.ROOT` là chính sách chuẩn hóa SKU/tag minh họa; có thể khác quy tắc của từng miền.
- `Math.addExact` phát hiện overflow của tổng `long`; với số lượng không âm, tổng trong phạm vi `long` sẽ cho kết quả phù hợp. Nếu miền có tổng vượt `long` hợp lệ, đổi sang `BigInteger`.
- Nếu lineId có thể trùng và cần hợp nhất, phải định nghĩa phép merge; không được mặc nhiên chọn một bản ghi.
- Nếu việc tạo report cần có tính **atomic với transaction dữ liệu**, chỉ một method pure đọc mutable object chưa đủ; phải đặt nó trong một giao thức snapshot/transaction phù hợp.

## 22. JUnit: bộ kiểm thử toàn diện cho case study

Tạo lớp test **cùng package** với `ImmutableOrderReport` và khai báo dependency `org.junit.jupiter:junit-jupiter` theo cấu hình dự án.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;

class ImmutableOrderReportTest {

    record DraftState(
        String lineId, String sku, int quantity, List<String> tags
    ) {
        DraftState {
            tags = List.copyOf(tags);
        }
    }

    static List<ImmutableOrderReport.DraftLine> fixtures() {
        return new ArrayList<>(List.of(
            new ImmutableOrderReport.DraftLine(
                "L02", " java ", 2, List.of(" NEW ", "sale", "new")
            ),
            new ImmutableOrderReport.DraftLine(
                "L01", "FP", 3, List.of("tutorial")
            )
        ));
    }

    // Snapshot giá trị thay vì alias với các DraftLine mutable.
    static List<DraftState> snapshot(
        List<ImmutableOrderReport.DraftLine> source
    ) {
        return source.stream()
            .map(x -> new DraftState(
                x.lineId(), x.sku(), x.quantity(), x.tags()
            ))
            .toList();
    }

    @Test
    void preservesAllInputStateOnSuccess() {
        var source = fixtures();
        List<DraftState> before = snapshot(source);

        var report = ImmutableOrderReport.build(source);

        assertEquals(before, snapshot(source));
        assertEquals(List.of("L02", "L01"),
            source.stream()
                .map(ImmutableOrderReport.DraftLine::lineId)
                .toList());
        assertEquals(5L, report.totalUnits());
    }

    @Test
    void outputHasExpectedNormalizedSortedValues() {
        var report = ImmutableOrderReport.build(fixtures());

        assertEquals(List.of("L01", "L02"),
            report.lines().stream()
                .map(ImmutableOrderReport.LineView::lineId)
                .toList());
        assertEquals("JAVA", report.lines().get(1).sku());
        assertEquals(List.of("new", "sale"),
            report.lines().get(1).tags());
    }

    @Test
    void rejectsMutationAtEveryCollectionLayer() {
        var report = ImmutableOrderReport.build(fixtures());

        assertThrows(UnsupportedOperationException.class,
            () -> report.lines().clear());
        assertThrows(UnsupportedOperationException.class,
            () -> report.lines().get(1).tags().add("urgent"));
    }

    @Test
    void sourceMutationAfterBuildCannotChangeSnapshot() {
        var source = fixtures();
        var first = source.get(0);
        var report = ImmutableOrderReport.build(source);
        var savedLines = report.lines();

        first.setQuantity(200);
        first.setSku("OTHER");
        first.tags().add("urgent");
        source.clear();

        assertEquals(savedLines, report.lines());
        assertEquals(5L, report.totalUnits());
        assertEquals("JAVA", report.lines().get(1).sku());
        assertEquals(List.of("new", "sale"),
            report.lines().get(1).tags());
    }

    @Test
    void invalidInputDoesNotMutateSource() {
        var source = fixtures();
        // Legacy setter cho phép chuỗi trắng; build phải reject.
        source.get(0).setSku("  ");
        List<DraftState> before = snapshot(source);

        assertThrows(IllegalArgumentException.class,
            () -> ImmutableOrderReport.build(source));
        assertEquals(before, snapshot(source));
    }

    @Test
    void duplicateIdsAreRejectedWithoutMutation() {
        var source = fixtures();
        source.add(new ImmutableOrderReport.DraftLine(
            "L02", "OTHER", 1, List.of("x")
        ));
        List<DraftState> before = snapshot(source);

        assertThrows(IllegalArgumentException.class,
            () -> ImmutableOrderReport.build(source));
        assertEquals(before, snapshot(source));
    }

    @Test
    void resultDoesNotDependOnInputIterationOrder() {
        var source = fixtures();
        var reversed = new ArrayList<>(source);
        java.util.Collections.reverse(reversed);

        assertEquals(
            ImmutableOrderReport.build(source),
            ImmutableOrderReport.build(reversed)
        );
    }

    @Test
    void emptySourceProducesEmptyReport() {
        var report = ImmutableOrderReport.build(List.of());

        assertEquals(List.of(), report.lines());
        assertEquals(0L, report.totalUnits());
    }

    @Test
    void repeatedCallsYieldEquivalentValues() {
        var source = fixtures();

        assertEquals(
            ImmutableOrderReport.build(source),
            ImmutableOrderReport.build(source)
        );
    }
}
~~~

### 22.1. Một sai sót tinh vi trong test `savedLines`

Ở `sourceMutationAfterBuildCannotChangeSnapshot`, `savedLines = report.lines()` là một **reference tới chính list kết quả**, nên assertion `assertEquals(savedLines, report.lines())` **không đủ** để chứng minh độc lập; cả hai vẫn có thể cùng thay đổi nếu output chứa alias mutable.

Test **có giá trị** ở các assertion tiếp theo: số lượng, SKU và tags được so với **literal bất biến** được tính trước. Muốn mạnh hơn, có thể chụp:

~~~java
List<ImmutableOrderReport.LineView> savedValue =
    List.copyOf(report.lines());
~~~

Nhưng vì `LineView` đã được thiết kế bất biến, việc copy list ngoài là đủ trong trường hợp cụ thể này. Nếu `LineView` chứa object con mutable, cần snapshot giá trị riêng, như `DraftState`.

### 22.2. Vì sao permutation test hợp lệ ở case study này?

Case study validate `lineId` duy nhất rồi sort theo `(sku, lineId)`, vì thế đổi thứ tự duyệt input **không đổi thứ tự report**. Nếu bài toán lại yêu cầu giữ encounter order, property này **không hợp lệ** và cần được bỏ.

### 22.3. Thử nhiều mutation khác nhau

Ngoài ví dụ:

~~~text
setQuantity
setSku
tags.add
source.clear
~~~

có thể thử `tags.remove`, `tags.set`, `Collections.reverse(source)`, thay thế một element trong source list, tạo tag trùng, ký tự whitespace và empty input. Mỗi hành động phải **được phép trên nguồn mutable** và không khiến report đã chốt đổi nội dung.

### 22.4. Bộ test này chưa kiểm tra điều gì?

- Không thực thi hoặc phân tích **mọi** lịch truy cập đồng thời.
- Không kiểm tính nhất quán transaction khi đọc database.
- Không benchmark hiệu năng copy/sort với dữ liệu lớn.
- Không tự phát hiện mọi bug về Unicode/normalization.
- Không chứng minh mọi object graph phức tạp đều deep immutable.

Những câu hỏi đó cần **kiểm thử chuyên biệt** và thêm hợp đồng nguồn dữ liệu tương ứng. Đặt giới hạn phạm vi giúp kết quả kiểm thử trung thực hơn.

## 23. Lỗi test thường gặp: expected và actual cùng bị thay đổi

Một bài test tưởng hợp lý:

~~~java
List<String> source = new ArrayList<>(List.of("B", "A"));
List<String> expected = source;

source.sort(String::compareTo);

org.junit.jupiter.api.Assertions.assertEquals(expected, source);
~~~

**Test này pass** dù nguồn bị sort, bởi `expected` và `source` trỏ cùng object.

Sửa:

~~~java
List<String> source = new ArrayList<>(List.of("B", "A"));
List<String> expected = List.copyOf(source);

source.sort(String::compareTo);

// assertEquals(expected, source) sẽ FAIL, đúng mục đích phát hiện mutation.
~~~

Tình huống nested:

~~~java
MutablePoint point = new MutablePoint(1);
List<MutablePoint> source = new ArrayList<>(List.of(point));
List<MutablePoint> expected = List.copyOf(source);

point.x = 9;

// Cả hai list vẫn chứa cùng object point!
// So equals có thể vẫn PASS dù source object đã thay đổi.
~~~

Ở tình huống này, expected phải là **giá trị nguyên thủy hoặc immutable DTO**:

~~~java
List<Integer> expectedX =
    source.stream().map(p -> p.x).toList();
// Chụp trước khi mutate point.
~~~

### 23.1. Test giữ tham chiếu đầu ra cũng có thể tự che lỗi

~~~java
List<MutablePoint> report = makeReport(source);
List<MutablePoint> expected = report;

source.get(0).x = 99;
assertEquals(expected, report); // Vẫn có thể pass.
~~~

Ở đây `makeReport` là phương thức ứng dụng đang được kiểm thử. Chụp **giá trị các trường** của report vào `List<PointValue>` trước khi sửa nguồn; sau đó lấy snapshot giá trị lần nữa để so.

### 23.2. Test cho immutable view cần mutation sau khi tạo

Một test chỉ có:

~~~java
assertThrows(UnsupportedOperationException.class,
    () -> result.add(item));
~~~

có thể pass ngay cả khi `result = Collections.unmodifiableList(source)` là **live view**. Nếu hợp đồng yêu cầu **snapshot độc lập**, phải thử thay đổi **backing source** sau khi tạo và xác nhận result giữ nguyên.

### 23.3. Không so mọi object bằng `==`

Với immutable value object, hai object mới có thể bằng giá trị nhưng không cùng identity. `assertEquals` là cách phù hợp khi kiểu triển khai đúng `equals`; với entity equality chỉ dựa trên ID, phải chụp các field được bảo vệ vào DTO riêng.

## 24. Kiểm thử ở ranh giới API, persistence và cache

Hàm biến đổi thuần thường là một phần của hệ thống có I/O. Tại ranh giới, dữ liệu có thể bị sửa sau khi đã trả về:

~~~text
Repository đọc entity mutable (ORM)
          |
          v
     Domain mapper
          |
          v
  Immutable response DTO
          |
          v
     JSON serializer
~~~

Một số lỗi:

- DTO giữ **tham chiếu tới collection lazy** của entity, rồi ORM/session thay đổi dữ liệu.
- Cache giữ một List mutable và trả **chính list đó** cho nhiều caller.
- Service sửa entity do caller truyền vào thay vì tạo command/domain value mới.
- Serializer gọi getter trả mutable array; một thành phần khác sửa array trong lúc serialize.
- Biến đổi có side effect rồi bị lỗi, khiến state lưu trữ đã thay đổi dù method không trả kết quả.

### 24.1. Kiểm thử snapshot không phụ thuộc entity sau khi mapper trả

~~~text
given:
  entity có tags = ["A"]
when:
  dto = mapper.toView(entity)
  entity.tags.add("B")
then:
  dto.tags vẫn là ["A"]
~~~

Trong unit test, dùng fake entity có mutable `List` để phát hiện alias. Trong integration test, xác nhận behavior của ORM thật, đặc biệt collection proxy/lazy loading và versioning.

### 24.2. Kiểm thử cache có ownership rõ

~~~java
// Sơ đồ API giả định:
List<String> fromCache = cache.getTags("U1");
fromCache.add("MUTATION");
~~~

Nếu cache công bố trả **snapshot không sửa được**, mutation phải bị từ chối hoặc không tác động dữ liệu cache. Nếu cache công bố trả mutable copy, mutation có thể thành công nhưng lần gọi `cache.getTags("U1")` sau **không được bị ô nhiễm**. Hai hợp đồng khác nhau và cần test riêng.

### 24.3. Unit test không thay thế integration test

Một mapper thuần có thể pass mọi test nhưng framework vẫn deserialize JSON theo null policy bất ngờ hoặc ORM truy cập entity trong transaction khác. Hãy giữ kiểm thử ở hai tầng:

- **Unit:** chứng minh logic biến đổi/copy trong phạm vi object graph in-memory.
- **Integration:** kiểm hợp đồng serialize/deserialize, persistence, transaction, cache và alias qua adapter.

Tương tự, `Optional.empty()` là sự vắng mặt, không thay thế việc kiểm thử lỗi hạ tầng.

## 25. Đánh đổi hiệu năng: copy toàn bộ hay xác định quyền sở hữu?

Defensive copy có chi phí:

| Kỹ thuật | Lợi ích | Đánh đổi |
| --- | --- | --- |
| `List.copyOf` | Dễ tạo cấu trúc list không cho sửa | Phải duyệt/copy khi cần; không deep-copy |
| `stream().map(toValue).toList()` | Cắt alias tới mutable element bằng DTO mới | Cấp phát DTO và list; có thể tốn CPU |
| Deep copy object graph | Snapshot tách biệt mạnh | Chi phí cao, phải xử lý vòng/quan hệ |
| Persistent data structures | Chia sẻ cấu trúc không mutable theo giá trị | Có thêm abstraction/dependency, chi phí đặc thù |
| Ownership transfer | Tránh copy khi nguồn không còn ai được sửa | Cần giao thức quyền sở hữu chặt, Java không tự chứng minh |
| View có quản lý phiên bản | Giảm copy ở một số bài toán | Không còn snapshot thuần nếu phiên bản bị đổi mà không khóa |

### 25.1. Đừng tối ưu bằng cách phá hợp đồng

Nếu báo cáo là một **bản chốt hóa đơn**, việc giữ reference tới giá tiền mutable sau khi report được tạo có thể tạo sai lệch nghiêm trọng. Chi phí copy thường đáng trả để có dữ liệu lịch sử đúng.

Với tập dữ liệu rất lớn, một chiến lược snapshot theo batch, persisted immutable events hoặc copy-on-write có thể hợp lý hơn deep-copy toàn bộ một lúc. Tuy nhiên, trước khi tối ưu cần chứng minh **ai được quyền sửa dữ liệu**, **khi nào snapshot có hiệu lực** và **ai có thể quan sát thay đổi**.

### 25.2. Bất biến không tự giải quyết vấn đề dữ liệu nguồn thay đổi trong lúc copy

Nếu một luồng khác cập nhật `DraftLine.quantity` **trong khi** `build` đọc `sku`, `quantity`, `tags`, kết quả có thể phản ánh **các thời điểm khác nhau**. Việc output cuối là record/list không sửa được chỉ làm **đóng băng một tổ hợp có thể không nhất quán**.

Nếu yêu cầu là snapshot đồng thời nhất quán, phải dùng một cơ chế như:

- Đọc trong transaction có isolation phù hợp.
- Lock hoặc version-check/retry theo thiết kế.
- Nhận input immutable và đã được publish an toàn.
- Copy dưới một cơ chế đồng bộ có chủ sở hữu rõ.

Không có một `List.copyOf` duy nhất tự cung cấp **atomic snapshot** của mọi object mutable bên trong.

## 26. Những ngộ nhận cần loại bỏ

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| “Chỉ cần output đúng là pure function.” | Output đúng không chứng minh **nguồn không bị sửa** hoặc không có side effect. |
| “`final` field bảo đảm immutable.” | Nó ngăn gán lại field, không ngăn sửa object tham chiếu. |
| “`record` tự deep-copy các component.” | Record giữ reference trừ khi constructor tự bảo vệ. |
| “`assertNotSame(source, result)` chứng minh deep copy.” | Hai collection có thể giữ **cùng mutable elements**. |
| “`List.copyOf` luôn tạo object mới.” | API có thể dùng lại instance đủ điều kiện; identity không phải hợp đồng. |
| “`List.copyOf` deep-copy từng element.” | Nó chỉ bảo vệ cấu trúc list. |
| “`Collections.unmodifiableList` là snapshot.” | Nó là view: backing thay đổi có thể làm view đổi theo. |
| “Getter trả `byte[]` final thì an toàn.” | Mảng vẫn mutable; cần clone/copy khi trả. |
| “So hai list bằng `equals` là đủ.” | Nếu element mutable/equality chỉ theo ID, test có thể bỏ sót field đổi. |
| “Sao chép `before = source` đủ để kiểm nguồn.” | Đó là alias tới cùng object. |
| “Test `assertThrows` chứng minh không có side effect khi lỗi.” | Hàm có thể đã sửa nguồn trước khi ném exception. |
| “Không cho `add` vào output nghĩa là nó không đổi theo source.” | Unmodifiable live view vẫn có thể đổi qua backing. |
| “Mọi mutation nội bộ đều trái FP.” | Mutation được **cô lập** có thể dùng để triển khai hành vi thuần. |
| “`Stream.map` không bao giờ sửa input.” | Lambda có thể gọi setter trên object nguồn. |
| “`peek` luôn được gọi đúng một lần cho mọi phần tử.” | Lazy evaluation/optimization/short-circuit có thể bỏ qua callback. |
| “Một lần parallel test pass chứng minh không có race.” | Lịch chạy khác có thể bộc lộ race; phải xét hợp đồng thread-safety. |
| “`synchronizedList` làm output có thứ tự nguồn.” | Đồng bộ mỗi `add` không cam kết encounter order. |
| “Mutation testing chỉ cần PIT tự động.” | Mutant alias/defensive-copy có thể cần test thủ công hoặc kiểm tra bổ sung. |
| “Kiểm soát bản sao nghĩa là có transaction.” | Snapshot dữ liệu Java và commit/rollback I/O là hai hợp đồng khác. |
| “Bất biến output đồng nghĩa snapshot đồng thời nhất quán.” | Cần cơ chế đọc có tính atomic/consistent khi nguồn đổi trong lúc copy. |
| “Kiểm thử càng nhiều dòng càng tốt.” | Quan trọng là oracle độc lập, phản ví dụ mạnh và tính ổn định của fixture. |

## 27. Bài tập thực hành có lời giải

### Bài 1 — Phát hiện mutation dù output đúng

~~~java
static List<Integer> sort(List<Integer> xs) {
    xs.sort(Integer::compareTo);
    return xs;
}
~~~

**Câu hỏi:** đầu ra từ `[3,1,2]` là `[1,2,3]`. Vì sao method vẫn sai nếu contract là pure transformation?

**Lời giải:** Nó sửa list input tại chỗ. Hãy dùng `xs.stream().sorted().toList()` hoặc tạo bản sao trước khi sort. Test phải chụp `[3,1,2]` trước, gọi hàm, rồi so lại input.

### Bài 2 — Phân biệt unmodifiable view và snapshot

~~~java
List<String> backing = new ArrayList<>(List.of("A"));
List<String> view = Collections.unmodifiableList(backing);
backing.add("B");
~~~

**Lời giải:** `view` vẫn nhìn thấy `[A,B]`. Muốn snapshot của cấu trúc list, tạo `List.copyOf(backing)` tại **thời điểm chốt**, rồi sửa backing sau đó để kiểm snapshot không đổi.

### Bài 3 — Record chứa List

~~~java
record Profile(List<String> tags) {}
~~~

**Câu hỏi:** `Profile` có bất biến sâu không?

**Lời giải:** Không mặc nhiên. Caller có thể truyền một List mutable và sửa nó sau construction; `record` không deep-copy. Dùng compact constructor `tags = List.copyOf(tags)` để bảo vệ cấu trúc; nếu phần tử mutable thì cần sao chép/chuyển kiểu phần tử.

### Bài 4 — Hai đường copy của mảng

Một class có `private final byte[] bytes`. Nó clone array ở constructor nhưng getter trả trực tiếp `bytes`. Lỗi gì?

**Lời giải:** Caller có thể sửa mảng lấy từ getter và thay đổi trạng thái nội bộ. Getter cũng phải trả `bytes.clone()` (hoặc immutable representation khác). Kiểm thử cả nguồn sau construction và array trả về từ getter.

### Bài 5 — Cách viết expected sai

~~~java
List<String> expected = source;
method(source);
assertEquals(expected, source);
~~~

**Lời giải:** `expected` là alias cùng source, nên mutation có thể không bị phát hiện. Chụp `List.copyOf(source)` trước khi gọi nếu phần tử immutable, hoặc tạo DTO snapshot cho phần tử mutable.

### Bài 6 — Equality chỉ theo ID

`Customer.equals` chỉ so `customerId`, nhưng test cần đảm bảo `creditLimit` không đổi. `assertEquals(customerBefore, customerAfter)` có đủ không?

**Lời giải:** Không. Hai object có cùng ID vẫn bằng nhau dù limit khác. So `creditLimit` trực tiếp với giá trị đã chụp hoặc dùng immutable `CustomerState(id,creditLimit,...)`.

### Bài 7 — Bất biến nông và sâu

~~~java
List<MutablePoint> source = List.of(point);
List<MutablePoint> out = source.stream().toList();
point.x = 999;
~~~

**Lời giải:** `out` có cấu trúc không cho sửa nhưng `out.get(0).x` vẫn là 999 nếu cùng `point`. Để có snapshot sâu theo giá trị x, chuyển `point` thành `record PointValue(int x)` trong mapper.

### Bài 8 — Exception vẫn sửa nguồn

Một method gọi `source.sort` trước rồi kiểm có phần tử âm để throw. Làm sao test?

**Lời giải:** Chụp nguồn trước; gọi `assertThrows`; **sau đó** so nguồn với snapshot. Test chỉ kiểm exception sẽ bỏ qua mutation trước lỗi.

### Bài 9 — Kiểm thử output và input cùng lúc

Hãy viết ba assertion cốt lõi cho một hàm `f(List<String>) -> List<String>` có hợp đồng tạo list mới, không sửa input, trả list không cho sửa.

**Lời giải:**

~~~java
List<String> source = new ArrayList<>(List.of(" B ", "A"));
List<String> before = List.copyOf(source);
List<String> result = f(source);

assertEquals(List.of("A", "B"), result); // nếu f strip + sort
assertEquals(before, source);
assertThrows(UnsupportedOperationException.class,
    () -> result.add("C"));
~~~

Các biến và `assert*` ở đây thuộc ngữ cảnh test đã có imports; expected được chọn theo hợp đồng của `f` trong đề.

### Bài 10 — Nested Map

Một `Map<String,List<String>>` được bọc bằng `Map.copyOf(map)`. Vì sao test `assertThrows` cho `map.put` chưa đủ?

**Lời giải:** `List` value có thể vẫn mutable. Kiểm việc sửa `result.get(key).add(...)` và việc sửa backing list sau khi tạo; khi cần immutable snapshot, copy list value trước rồi mới bảo vệ map ngoài.

### Bài 11 — Stream có tác dụng phụ

~~~java
orders.stream().map(order -> {
    order.setQuantity(order.quantity() + 1);
    return order;
}).toList();
~~~

**Lời giải:** Lambda sửa object nguồn. Test bằng snapshot số lượng trước/sau và phát hiện mutation; thay bằng mapper tạo `OrderView` immutable có quantity mới mà không gọi setter.

### Bài 12 — `peek` kiểm audit

Vì sao `.peek(logService::record).count()` không phải cách bảo đảm ghi log cho mỗi phần tử?

**Lời giải:** `peek` là intermediate operation, không được dùng làm hợp đồng side effect bắt buộc; pipeline có thể tối ưu hoặc short-circuit làm callback không chạy như dự đoán. Audit phải ở ranh giới I/O có cam kết thực thi riêng.

### Bài 13 — Property-based test

Đề xuất hai property cho hàm `sortedCopy` nhận danh sách số nguyên khác null.

**Lời giải:** (1) input giữ nguyên sau khi gọi, (2) output đã sort và giữ cùng **tần suất mỗi giá trị** như input. Có thể thêm idempotence, alias isolation và test empty/duplicates.

### Bài 14 — Metamorphic relation nào không hợp lệ?

Một hàm trả danh sách theo đúng encounter order. Có thể khẳng định `f(reverse(input)) == f(input)` không?

**Lời giải:** Không, vì thứ tự đầu vào là một phần hợp đồng. Quan hệ hoán vị chỉ phù hợp cho phép tổng hợp **không phụ thuộc order** hoặc khi hàm có sort canonical sau xử lý.

### Bài 15 — Parallel stream có output đúng

Một test chạy `source.parallelStream().forEach(sharedList::add)` và thấy `sharedList.size()` đúng sau 100 lần. Điều đó chứng minh thread-safe không?

**Lời giải:** Không. `ArrayList` dùng chung có thể bị data race; test không bao phủ mọi lịch chạy. Dùng collector đúng hợp đồng hoặc `toList`, review shared state, thêm stress/concurrency tests như công cụ hỗ trợ.

### Bài 16 — Immutable snapshot khi nguồn đang đổi

Luồng A tạo `List.copyOf(source)`, luồng B sửa element mutable bên trong source cùng lúc. Có được khẳng định kết quả là snapshot đồng thời nhất quán không?

**Lời giải:** Không. `List.copyOf` chỉ bảo vệ cấu trúc list và không deep-copy phần tử. Với concurrent writes, cần lock, versioned snapshot hoặc một cơ chế đọc nhất quán theo hợp đồng.

### Bài 17 — Case study thay đổi sau khi build

Giả sử đã gọi `report = ImmutableOrderReport.build(source)`, sau đó:

~~~java
source.get(0).setSku("NEW");
source.get(0).tags().add("urgent");
source.clear();
~~~

**Lời giải:** `report` phải giữ giá trị lúc build. Unit test nên so `Report` với các literal/immutable snapshot đã chụp trước khi sửa source. Test chỉ so `report.lines()` với một alias của chính nó không đủ mạnh.

### Bài 18 — Case study bị duplicate ID

Tại sao `build` dùng một `HashSet` local để validate ID không vi phạm hợp đồng không sửa input?

**Lời giải:** Set được tạo mới và không lộ ra ngoài; nó chỉ ghi lại ID đã thấy nhằm phát hiện duplicate. Đây là mutation **nội bộ được cô lập**, không tác động nguồn hoặc state global.

### Bài 19 — Boundary test với ORM

Một DTO được tạo từ entity ORM có `tags` là mutable collection. Sau khi mapper trả DTO, entity tags được thêm phần tử. Test nào cần có?

**Lời giải:** Assert DTO tags vẫn là snapshot ban đầu, thử sửa DTO tags và kiểm tra nếu contract yêu cầu unmodifiable. Với ORM thật, thêm integration test để phát hiện lazy proxy, session và transaction khác cách fake hoạt động.

### Bài 20 — Khi nào tránh deep copy toàn bộ?

Một cấu trúc dữ liệu hàng triệu node immutable được nhiều nơi sử dụng. Có luôn cần deep-copy mọi node mỗi khi tạo view không?

**Lời giải:** Không. Nếu node thực sự immutable và được publish/owned đúng hợp đồng, có thể **chia sẻ cấu trúc an toàn**. Deep copy chỉ cần tại ranh giới chứa state mutable hoặc khi muốn ownership riêng. Có thể cân nhắc persistent data structures/structural sharing khi phù hợp.

## 28. Checklist kiểm thử bất biến và nguồn dữ liệu

Khi review một phép biến đổi có vẻ “functional”, hãy tự hỏi:

1. **Nguồn nào là dữ liệu caller sở hữu?** List ngoài, Map, element, nested array, cache, entity ORM?
2. **Hợp đồng có cấm sửa nguồn không?** Chỉ cấm sửa cấu trúc hay cả giá trị object con?
3. **Đã chụp trạng thái trước khi gọi chưa?** Snapshot có thực sự độc lập khỏi alias mutable?
4. **Đã kiểm nguồn sau nhánh thành công chưa?** So thứ tự, số lượng và từng field cần bảo vệ?
5. **Đã kiểm nguồn sau exception chưa?** Validate trước mutation, không ghi một phần rồi ném lỗi?
6. **Output có cần unmodifiable không?** Đã thử sửa collection ngoài?
7. **Có collection lồng không?** Đã thử sửa list/map/array ở từng tầng?
8. **Có mutable element không?** Đã tạo immutable DTO snapshot hoặc deep-copy đúng chỗ?
9. **Constructor có defensive copy không?** Thử sửa input sau constructor?
10. **Accessor có lộ mutable reference không?** Thử sửa mảng/list lấy từ getter?
11. **Có live view được chủ đích không?** Nếu có, test phải phản ánh contract thay vì bắt nó thành snapshot.
12. **Object `final`/`record` có field chứa reference mutable không?**
13. **Oracle có độc lập với actual không?** Tránh `before = source` hoặc `expected = result`.
14. **Equality có so đủ các field hợp đồng không?** Nếu entity equals chỉ theo ID, tạo value snapshot khác.
15. **Thứ tự có ý nghĩa không?** List vs Set vs Map equality có che bug reorder không?
16. **Lớp Stream có callback sửa state ngoài không?** `map`, `filter`, `peek`, `forEach`?
17. **Nguồn có được ổn định trong khi duyệt không?** Nếu concurrent mutation, cần cơ chế snapshot nhất quán?
18. **Parallel reduction có luật đúng không?** Supplier/accumulator/combiner, mutable identity, double rounding?
19. **Có property/metamorphic tests không?** Kiểm input unchanged, permutation khi hợp lệ, idempotence và split-merge?
20. **Có thử mutation testing không?** Mutant bỏ copy hoặc thêm setter có bị test làm fail?
21. **Có input biên không?** Empty, duplicate, null, invalid, overflow, size lớn?
22. **Fixture có độc lập giữa các test không?** Không tái sử dụng static mutable object làm test phụ thuộc thứ tự?
23. **Có I/O hay transaction không?** Unit test nguồn không đổi chưa chứng minh DB/cache không bị thay đổi.
24. **Đã kiểm source thay đổi sau khi output được chốt chưa?** Kết quả phải giữ nguyên nếu là snapshot.
25. **Đã đo chi phí copy chưa?** Không tối ưu bằng cách âm thầm phá quyền sở hữu hoặc ngữ nghĩa.

## 29. Tổng kết: kiểm bất biến bằng cách chủ động tìm đường sửa

Một bài kiểm thử hàm thuần **không nên chỉ hỏi “kết quả có đúng không?”** mà còn phải hỏi **“đầu vào có còn nguyên không?”, “kết quả có bị sửa từ ngoài không?” và “nguồn thay đổi sau này có làm kết quả đã tính đổi theo không?”**.

~~~text
                      Dữ liệu nguồn
                    /       |       \
             outer list   element   nested data
                    \       |       /
                        snapshot
                           |
                           v
                  Pure transformation
                           |
                           v
                   Immutable result
                           |
              +------------+-------------+
              |            |             |
        Input unchanged   No mutable   Result stable
        after call/error  alias leak    after source edit
~~~

Đừng nhầm `final`, `record`, `List.copyOf` hoặc `Stream.toList` với **bất biến sâu tuyệt đối**. Những công cụ này giúp xây hợp đồng an toàn, nhưng mỗi object graph vẫn cần được phân tích theo **đường tham chiếu và quyền sửa**. Dùng **defensive copy**, **kiểu giá trị bất biến**, **value snapshots** và **test tấn công aliasing** tại đúng ranh giới.

Khi viết kiểm thử, hãy lưu expected bằng **giá trị độc lập**, kiểm cả nhánh exception, rồi cố tình sửa input và output để tìm phản ví dụ. Tăng độ bao phủ bằng property-based, metamorphic và mutation testing, đồng thời hiểu giới hạn của các test parallel: một lần chạy pass không chứng minh absence of races.

**Nguyên tắc cốt lõi của FUNCTIONAL_PROGRAMMING:** tách **functional core** tính dữ liệu khỏi **imperative shell** thực hiện I/O; có thể dùng mutation cục bộ để tối ưu, nhưng phải **không làm thay đổi dữ liệu nguồn và không để rò reference mutable vào kết quả** theo hợp đồng. Kiểm thử tốt là bằng chứng có thể lặp lại cho những ranh giới đó, giúp phần mềm **dễ suy luận, an toàn khi hợp thành và ít bị ảnh hưởng bởi tác dụng phụ không mong muốn**.



