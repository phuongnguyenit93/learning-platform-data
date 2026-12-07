# Tác dụng phụ khi thay đổi dữ liệu, ghi I/O hoặc ném ngoại lệ

Một hàm có thể trông như phép biến đổi `đầu vào → đầu ra` nhưng thực tế lại **thay đổi dữ liệu bên ngoài**, **ghi tệp hoặc gọi mạng**, **in log**, **đọc thời gian hiện tại**, hoặc **ném ngoại lệ làm gián đoạn luồng điều khiển**. Những hành vi này ảnh hưởng tới khả năng dự đoán, hợp thành và kiểm thử của chương trình. Trong lập trình hàm, chúng ta không giả vờ rằng hệ thống không có tác dụng phụ; điều cốt lõi là **nhận diện, mô hình hóa và đặt tác dụng phụ vào ranh giới rõ ràng**.

Hãy xét ba hàm Java cùng trả về số tiền sau thuế. Hàm thứ nhất nhận dữ liệu và trả kết quả; hàm thứ hai vừa tính vừa ghi một biến toàn cục; hàm thứ ba đọc tỷ lệ thuế từ dịch vụ mạng. Chúng có thể cùng cho con số đúng trong một lần chạy, nhưng khả năng kiểm thử và suy luận của chúng khác nhau rất lớn.

Bài thuộc chương **Tính thuần khiết** của module **FUNCTIONAL_PROGRAMMING**. Nó kết nối pure function, dữ liệu bất biến, hàm bậc cao, hợp thành, lazy evaluation và mô hình hóa lỗi với những đánh đổi khi ứng dụng phong cách hàm trong Java.

> **Môi trường minh họa:** Java 17 trở lên, để dùng `record` và `sealed interface` trong một số ví dụ. `Function`, `Optional` và Stream có từ Java 8. Những đoạn khai báo trùng tên được xem là các ví dụ **độc lập** trừ khi bài nêu rõ cách kết hợp. Mã đánh dấu «phản mẫu» nhằm phát hiện vấn đề, không phải hướng dẫn áp dụng.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích tác dụng phụ dưới góc nhìn **hành vi quan sát được** và **tính trong suốt tham chiếu** (*referential transparency*).
2. Phân loại side effect do **mutation**, **I/O**, **đọc trạng thái biến thiên**, **đồng thời** và **exception**.
3. Phân biệt **mutation cục bộ được bao kín** với thay đổi dữ liệu của người gọi hoặc state dùng chung.
4. Phát hiện lỗi **aliasing**, bất biến nông của record/collection và việc công bố tham chiếu mutable.
5. Thiết kế các hàm thuần nhận dependency như **clock, cấu hình, random seed, tỷ lệ thuế** qua tham số thay vì đọc trạng thái ẩn.
6. Giải thích vì sao gọi I/O, ghi log hoặc gửi sự kiện trong `map`/`peek` là rủi ro, nhất là với lazy Stream và xử lý song song.
7. Phân tích exception như **đường điều khiển bất thường** và phân biệt lỗi lập trình, validation, thất bại nghiệp vụ và lỗi hạ tầng.
8. Chọn giữa **exception**, **Optional** và **Result/Either** theo hợp đồng, không tự động biến mọi lỗi thành `empty`.
9. Tách **functional core** thuần khỏi **imperative shell** có I/O và quản lý vòng đời tài nguyên.
10. Viết kiểm thử bảo vệ đầu ra, bất biến input, chính sách lỗi và số lần thực hiện hiệu ứng.

## 2. Hàm thuần không chỉ là hàm không in ra màn hình

Trong cách học thực dụng, một hàm được coi là **thuần** khi:

- Kết quả chỉ phụ thuộc vào **đầu vào được xác định trong hợp đồng**, không phụ thuộc trạng thái ẩn đang thay đổi.
- Không có **tác dụng phụ quan sát được** lên thế giới bên ngoài phép tính.
- Với đầu vào và điều kiện giống nhau, có thể suy luận hoặc thay thế lời gọi bằng **kết quả tương đương** mà không làm đổi hành vi có ý nghĩa của chương trình.

~~~java
static long addTax(long amountCents, long taxCents) {
    return Math.addExact(amountCents, taxCents);
}

long finalAmount = addTax(10_000L, 1_000L); // 11000
~~~

Với hai giá trị hợp lệ mà phép cộng không tràn, hàm chỉ tính trên tham số và không thay đổi state bên ngoài.

Đối chiếu:

~~~java
static long totalTaxLogged;

static long addTaxWithState(long amountCents, long taxCents) {
    totalTaxLogged += taxCents;
    return amountCents + taxCents;
}
~~~

Lời gọi thứ hai **ghi biến toàn cục**. Hai lời gọi cùng tham số có thể trả cùng số tiền, nhưng việc gọi **một lần hoặc hai lần** làm thay đổi `totalTaxLogged` khác nhau.

### Kết quả trả về không phải toàn bộ hành vi

Trong phân tích side effect, **hành vi quan sát được** có thể bao gồm:

| Điều có thể quan sát | Ví dụ |
|---|---|
| Giá trị trả về | `11_000L` |
| Thay đổi state bên ngoài | Tăng bộ đếm tổng thuế |
| Dữ liệu bị sửa qua alias | Thay phần tử trong list người gọi truyền vào |
| Ghi/đọc I/O | Ghi file, gọi HTTP, in console |
| Luồng điều khiển bất thường | Ném exception được tầng trên bắt |
| Thời điểm và thứ tự hiệu ứng | Gửi email trước hay sau khi ghi DB |

Một hàm trả đúng giá trị nhưng gửi hai email thay vì một **không tương đương** với phiên bản không gửi email.

## 3. Tính trong suốt tham chiếu và phép thay thế

**Referential transparency** là khả năng thay một biểu thức bằng giá trị/kết quả tương đương của nó mà không đổi hành vi quan sát được trong ngữ cảnh đang xét.

Với:

~~~java
static int square(int n) {
    return n * n;
}

int sum = square(4) + square(4);
~~~

Có thể suy luận:

\[
\operatorname{square}(4)+\operatorname{square}(4)=16+16=32.
\]

Không cần biết lời gọi được đặt ở đâu hoặc chạy lúc nào, với ngữ nghĩa số nguyên của Java.

Nhưng với:

~~~java
static int nextId = 0;

static int nextId() {
    return ++nextId;
}

int sum = nextId() + nextId();
~~~

Hai lời gọi **không tương đương** với việc lấy một kết quả rồi nhân đôi. Nếu bắt đầu từ `0`, giá trị được trả là `1` và `2`, tổng `3`; dùng một kết quả `1` hai lần chỉ cho `2`. State đã thay đổi giữa các lời gọi.

### Thay thế biểu thức cần tính cả hiệu ứng

Một lời gọi có thể **trả đúng cùng số** nhưng vẫn không thể tự do bỏ qua, nhân đôi hoặc đổi thứ tự khi nó ghi log hoặc gọi I/O. Do đó, đừng định nghĩa tính thuần chỉ bằng «hai lần gọi có cùng giá trị trả về».

**Ghi nhớ:** mục tiêu của phong cách hàm là làm cho các phép biến đổi quan trọng có thể suy luận bằng **dữ liệu đầu vào và kết quả**, còn các hiệu ứng thực tế được đặt ở biên có hợp đồng riêng.

## 4. Phân loại side effect trước khi sửa mã

| Loại hành vi | Ví dụ Java | Điều cần làm rõ |
|---|---|---|
| **Mutation external state** | `sharedCounter++`, `cache.put(...)` | Ai sở hữu state, ai quan sát, đồng bộ thế nào? |
| **Mutation input** | `list.sort(...)`, `map.put(...)` | Người gọi có kỳ vọng input bất biến không? |
| **I/O ghi** | `Files.writeString`, HTTP POST | Thất bại, retry, idempotency, ownership |
| **I/O đọc** | `Files.readString`, HTTP GET | Kết quả phụ thuộc thế giới bên ngoài |
| **Đọc trạng thái biến thiên** | `LocalDate.now()`, mutable config | Dependency ẩn khiến output thay đổi |
| **Randomness** | `new Random().nextInt()` | Seed/trạng thái generator ở đâu? |
| **Exception** | `throw new ...` | Đường điều khiển và chính sách lỗi là gì? |
| **Concurrency** | Ghi shared map từ nhiều luồng | Race, thứ tự kết quả, visibility |
| **Logging/metrics** | `System.out.println`, tăng counter | Hiệu ứng kỹ thuật hay nghiệp vụ? |

Không phải mọi loại có cùng mức rủi ro. Đọc một cấu hình **bất biến được truyền vào hàm** khác đọc một biến toàn cục thay đổi ở bất kỳ thời điểm nào. Cũng không phải mọi exception đều do I/O: lỗi parse hay phép chia không hợp lệ có thể xuất hiện trong code hoàn toàn không đọc tài nguyên ngoài.

## 5. Mutation tham số: tác dụng phụ dễ bị che

~~~java
import java.util.List;

static int sumAndSort(List<Integer> numbers) {
    numbers.sort(Integer::compareTo);
    return numbers.stream().mapToInt(Integer::intValue).sum();
}
~~~

Hàm trên trả đúng tổng, nhưng **sửa chính list** được truyền vào:

~~~java
import java.util.ArrayList;

List<Integer> input = new ArrayList<>(List.of(4, 1, 3));
int result = sumAndSort(input);

System.out.println(result); // 8
System.out.println(input);  // [1, 3, 4] — input đã bị sửa.
~~~

Đây là tác dụng phụ dù hàm không có biến `static`. Người gọi khác đang giữ cùng list cũng nhìn thấy thứ tự mới.

### Tách biến đổi không cần thiết

Nếu chỉ cần tổng, việc sắp xếp **không phải một bước cần thiết**:

~~~java
static long sum(List<Integer> numbers) {
    return numbers.stream()
        .mapToLong(Integer::longValue)
        .sum();
}
~~~

Hàm `sum` không sửa list. Tuy nhiên, nó chỉ cho kết quả ổn định khi **nguồn và các phần tử không bị thay đổi đồng thời trong lúc đọc**; một tham số kiểu `List` không tự tạo ra snapshot.

Nếu cần kết quả đã sắp, hãy tạo dữ liệu mới:

~~~java
static List<Integer> sortedCopy(List<Integer> input) {
    return input.stream()
        .sorted()
        .toList(); // Java 16+, list kết quả không sửa được.
}
~~~

**Nguyên tắc:** trả một giá trị mới và giữ nguyên dữ liệu đầu vào khi đó là hợp đồng của hàm.

## 6. Aliasing: hai biến, một đối tượng

~~~java
import java.util.ArrayList;
import java.util.List;

List<String> first = new ArrayList<>(List.of("A", "B"));
List<String> second = first;

second.add("C");

System.out.println(first); // [A, B, C]
~~~

`first` và `second` là hai **tham chiếu** trỏ cùng object. Một hàm nhận `second` và thay đổi nó đã làm thay đổi thứ mà mã giữ `first` có thể quan sát.

**Bẫy thường gặp:** không ghi tham số mới vào field và cũng không trả ra object cũ **không đủ** để chứng minh purity. Chỉ cần một phương thức như `input.add(...)` hoặc `input.get(0).setName(...)` là có thể tạo hiệu ứng thông qua alias.

### Đọc hiểu hợp đồng ownership

Trước khi thiết kế hàm, cần biết:

- Đối tượng được truyền vào có thể mutable không?
- Có code nào khác cùng giữ reference đó không?
- Hàm được phép sửa chính đối tượng đó không?
- Kết quả trả ra có chứa reference tới state mutable nội bộ không?
- Có concurrent reader hoặc writer không?

Đưa những câu hỏi này thành quy ước rõ ràng giúp tránh «mutation vô tình».

## 7. Mutation cục bộ không nhất thiết là side effect quan sát được

Lập trình hàm **không bắt buộc loại bỏ mọi biến mutable bên trong implementation**. Nếu một builder chỉ do một lần gọi sở hữu, không thoát ra ngoài và không làm thay đổi đầu vào, mutation cục bộ có thể là chi tiết triển khai không quan sát được:

~~~java
import java.util.ArrayList;
import java.util.List;

static List<String> normalizeNames(List<String> source) {
    List<String> builder = new ArrayList<>(source.size());

    for (String raw : source) {
        builder.add(raw.trim());
    }

    return List.copyOf(builder);
}
~~~

Giả sử:

1. `source` không thay đổi trong lúc gọi.
2. Các phần tử `String` không null.
3. Không có reference bên ngoài tới `builder`.
4. Kết quả `List.copyOf` không làm lộ builder mutable.

Thì từ góc nhìn người gọi, lời gọi là **phép biến đổi input → output**. Mặc dù `builder.add(...)` làm thay đổi trạng thái **của object cục bộ**, không có tác dụng phụ nào được công bố ra ngoài.

### Bao kín mutation khác «che dấu» mutation

Nếu hàm trả thẳng `builder` và người gọi sửa nó sau đó, kết quả không bất biến:

~~~java
static List<Integer> mutableResult() {
    List<Integer> result = new ArrayList<>();
    result.add(1);
    return result; // Caller có thể sửa.
}
~~~

Việc này **không tự chứng minh hàm đang có side effect** khi được gọi; nó chỉ cho thấy kết quả **mutable**, từ đó cần xem việc chia sẻ và hợp đồng các lần sử dụng sau. Đừng đánh đồng «hàm tạo object mutable mới» với «hàm sửa state bên ngoài».

## 8. Record và bất biến nông không làm mọi thứ thuần

~~~java
import java.util.ArrayList;
import java.util.List;

record UserProfile(String id, List<String> roles) {}

List<String> roles = new ArrayList<>(List.of("reader"));
UserProfile user = new UserProfile("U-1", roles);

roles.add("admin");
System.out.println(user.roles()); // [reader, admin]
~~~

Field `roles` của record không thể bị gán lại bằng setter, nhưng list được tham chiếu vẫn mutable. Một hàm đọc `user.roles()` có thể cho kết quả khác theo thời gian nếu list bị sửa từ nơi khác.

Sao chép phòng vệ:

~~~java
import java.util.Objects;

record SafeUserProfile(String id, List<String> roles) {
    SafeUserProfile {
        Objects.requireNonNull(id, "id");
        roles = List.copyOf(
            Objects.requireNonNull(roles, "roles")
        );
    }
}
~~~

Vì phần tử là `String` bất biến, `SafeUserProfile` có các giá trị thành phần ổn định theo đường truy cập thông thường.

**Không được suy rộng:** nếu list chứa `StringBuilder` hoặc object mutable khác, `List.copyOf` chỉ tạo **snapshot cấu trúc nông**; người dùng vẫn có thể thay đổi **trạng thái bên trong phần tử**.

## 9. Mảng, bản sao và lỗi rò mutable state

~~~java
import java.util.Arrays;

final class BytePacket {
    private final byte[] payload;

    BytePacket(byte[] source) {
        this.payload = Arrays.copyOf(source, source.length);
    }

    byte[] copyPayload() {
        return Arrays.copyOf(payload, payload.length);
    }
}
~~~

Hai lượt sao chép có lý do:

- **Sao chép khi nhận:** caller sửa `source` sau constructor không làm đổi packet.
- **Sao chép khi xuất:** caller sửa mảng được trả về không làm đổi packet.

Nếu constructor giữ thẳng reference tới `source` hoặc getter trả thẳng `payload`, API không bảo vệ được tính ổn định của object.

Tất nhiên, copying có chi phí bộ nhớ và CPU. Với dữ liệu rất lớn, có thể dùng một abstraction immutable hoặc ownership/freeze protocol thích hợp, nhưng cần bảo đảm quyền sửa thực sự đã bị thu hồi trước khi chia sẻ.

## 10. Đọc state ẩn: không ghi vẫn có thể không thuần

~~~java
static int discountPercent = 10;

static long discounted(long cents) {
    return cents - cents * discountPercent / 100;
}
~~~

Hàm `discounted` không sửa state, nhưng đọc `discountPercent` — một **dependency ẩn** có thể thay đổi giữa các lần gọi. Với cùng `cents`, kết quả có thể khác nhau.

Tách dependency:

~~~java
static long discounted(long cents, int percent) {
    if (cents < 0 || percent < 0 || percent > 100) {
        throw new IllegalArgumentException("invalid input");
    }
    long discount = Math.multiplyExact(cents, percent) / 100;
    return cents - discount;
}
~~~

Phiên bản mới nhận `percent` làm tham số. Nó **dễ suy luận hơn** khi input không tràn và hợp đồng validation rõ.

**Lưu ý:** phép nhân số nguyên có thể tràn; `Math.multiplyExact` chủ động báo lỗi. Hàm chưa phải một **total function** trên mọi cặp `long,int` nếu chỉ tính giá trị bình thường. Vấn đề exception sẽ được phân tích riêng.

## 11. Đồng hồ là một dependency thay đổi

~~~java
import java.time.LocalDate;

static boolean isPromotionDay() {
    return LocalDate.now().getDayOfMonth() == 1;
}
~~~

Hai lời gọi không có tham số có thể cho hai kết quả khác nhau khi ngày chuyển sang ngày mới. Hàm phụ thuộc thời gian và múi giờ hệ thống, **không thể suy luận chỉ từ `()`**.

Một lõi thuần:

~~~java
import java.time.LocalDate;

static boolean isPromotionDay(LocalDate date) {
    return date.getDayOfMonth() == 1;
}
~~~

Tầng điều phối:

~~~java
import java.time.Clock;
import java.time.LocalDate;

static boolean promotionToday(Clock clock) {
    LocalDate today = LocalDate.now(clock);
    return isPromotionDay(today);
}
~~~

`Clock` giúp test có thể **điều khiển thời gian** (ví dụ `Clock.fixed`), nhưng lời gọi `LocalDate.now(clock)` vẫn là một phép **đọc trạng thái môi trường** theo hợp đồng của clock: nếu clock là clock hệ thống, nó thay đổi theo thời gian. Hàm thuần ở đây chính là `isPromotionDay(LocalDate)`.

## 12. Randomness: đưa trạng thái tạo số vào mô hình

~~~java
static int randomTicket() {
    return new java.util.Random().nextInt(1_000);
}
~~~

Đoạn trên không xác định chỉ theo tham số rỗng; mỗi lần gọi tạo generator với seed không do caller chỉ định.

Với một **seed tường minh**, ta có thể tạo một bước chuyển trạng thái tất định:

~~~java
record RandomStep(int value, long nextSeed) {}

static RandomStep nextTicket(long seed) {
    long next = seed * 6_364_136_223_846_793_005L
        + 1_442_695_040_888_963_407L;
    int ticket = (int) ((next >>> 33) % 1_000);
    return new RandomStep(ticket, next);
}
~~~

Đây là **mô hình thuật toán pseudo-random minh họa**, **không phải RNG an toàn mật mã** và không nên dùng cho token, mật khẩu hay mục đích bảo mật.

~~~java
RandomStep first = nextTicket(123L);
RandomStep second = nextTicket(first.nextSeed());

// Cùng seed luôn tạo cùng value và nextSeed.
assert nextTicket(123L).equals(first);
~~~

Hàm này chỉ biến đổi `seed → (value,nextSeed)`, không đụng global RNG. Đây là ý tưởng **truyền state qua giá trị** của lập trình hàm. Khi cần số ngẫu nhiên an toàn cho bảo mật, sử dụng API phù hợp như `SecureRandom` tại biên thay vì tự thiết kế thuật toán.

## 13. Hàm thuần và hàm bậc cao

Java cho phép nhận một hàm như tham số:

~~~java
import java.util.List;
import java.util.function.Function;

static <A, B> List<B> mapped(
    List<A> values,
    Function<? super A, ? extends B> mapper
) {
    return values.stream().map(mapper).toList();
}
~~~

`mapped` có thể cho kết quả thuần khi:

- `values` ổn định và không bị sửa bên ngoài trong lúc xử lý.
- `mapper` thực sự thuần với đầu vào.
- Output không rò mutable state làm thay đổi nghĩa về sau.

Nhưng **kiểu `Function<A,B>` không kiểm tra tính thuần**:

~~~java
import java.util.concurrent.atomic.AtomicInteger;

AtomicInteger visits = new AtomicInteger();

List<Integer> output = mapped(
    List.of(1, 2, 3),
    n -> {
        visits.incrementAndGet();
        return n * 2;
    }
);
~~~

Callback có side effect, nên việc gọi hàm bậc cao có thể làm thay đổi `visits`. Không được suy rằng code dùng lambda hay `map` tự động có nghĩa «functional» theo tiêu chí không có tác dụng phụ.

## 14. Ghi console là I/O, dù chỉ là một dòng

~~~java
static int squareAndPrint(int n) {
    int answer = n * n;
    System.out.println("square=" + answer);
    return answer;
}
~~~

Nếu `squareAndPrint(4)` được gọi hai lần thay vì một, console có thêm dòng. Việc thay biểu thức bằng số `16` làm mất hiệu ứng in.

Thiết kế tách phần thuần:

~~~java
static int square(int n) {
    return n * n;
}

static void printResult(int result) {
    System.out.println("square=" + result);
}

int value = square(4);
printResult(value);
~~~

**Không phải cấm `println`.** Một CLI phải in kết quả mới hữu ích. Điều nên tránh là buộc một hàm tính toán thuần phải mang theo hành vi in như một phần không thể tách.

## 15. Ghi tệp và gọi mạng là tác dụng phụ có hợp đồng thất bại

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

static void exportAmount(Path target, long amountCents)
    throws IOException {
    Files.writeString(target, Long.toString(amountCents));
}
~~~

Kết quả của lời gọi có thể bao gồm:

- Nội dung file thay đổi.
- File chưa tồn tại được tạo mới.
- Lỗi quyền truy cập, đầy đĩa hoặc lỗi I/O.
- Một tác vụ khác quan sát nội dung ở thời điểm khác.

Đây là một chức năng cần thiết ở **biên hệ thống**, nhưng không phải một pure function.

### Tách chuẩn bị nội dung khỏi ghi

~~~java
static String serializeAmount(long cents) {
    return Long.toString(cents);
}

static void writeText(Path target, String content)
    throws IOException {
    Files.writeString(target, content);
}

String content = serializeAmount(12_500L);
writeText(Path.of("amount.txt"), content);
~~~

`serializeAmount` dễ kiểm bằng giá trị; `writeText` cần kiểm thử integration trên hệ thống file được kiểm soát. Ngoại lệ `IOException` ở ranh giới cho biết **ghi file có thể thất bại**, không nên bị che thành một giá trị mặc định «thành công».

## 16. Đọc I/O cũng phá tính thuần nếu dữ liệu không được truyền vào

~~~java
static String readConfig(Path path) throws IOException {
    return Files.readString(path);
}
~~~

Cùng `path` nhưng nội dung file có thể thay đổi; lỗi quyền truy cập cũng có thể xảy ra. Vì thế, `readConfig` không chỉ là phép toán trên giá trị `Path`.

Để tách phân tích cấu hình:

~~~java
record AppConfig(String mode, int retryLimit) {}

static AppConfig parseConfig(String content) {
    String[] parts = content.split(",", -1);
    if (parts.length != 2) {
        throw new IllegalArgumentException("expected mode,retryLimit");
    }
    return new AppConfig(
        parts[0].trim(),
        Integer.parseInt(parts[1].trim())
    );
}
~~~

Tầng biên **đọc chuỗi**; lõi xử lý **giải nghĩa chuỗi**, có thể kiểm thử bằng chuỗi đầu vào được sinh. Tuy nhiên, `parseConfig` vẫn có thể ném exception trên dữ liệu không hợp lệ; cần xác định hợp đồng validation rõ nếu muốn biến nó thành hàm **toàn phần** trên mọi chuỗi.

## 17. Logging và metrics vẫn là hiệu ứng

~~~java
static long priceAfterDiscount(long cents, int percent) {
    System.out.println("calculate discount");
    return cents - cents * percent / 100;
}
~~~

Dòng log:

- Có thể xảy ra nhiều lần.
- Có thể ảnh hưởng thứ tự khi gọi đồng thời.
- Có thể thất bại hoặc gây chi phí I/O.
- Có thể bị lược bỏ nếu nằm trong một callback Stream không phải terminal cần thiết.

Về mặt vận hành, log và metrics thường rất cần thiết. Nhưng nếu test hoặc nghiệp vụ **phụ thuộc chính xác vào số lượt log**, cần tách một chức năng điều phối quản lý những lượt hiệu ứng ấy.

### Tách dữ liệu chẩn đoán ra khỏi hiệu ứng ghi

~~~java
record PriceResult(long finalCents, String traceCode) {}

static PriceResult calculate(long cents, long discount) {
    return new PriceResult(
        Math.subtractExact(cents, discount),
        "DISCOUNT_APPLIED"
    );
}
~~~

Hàm tính toán trả một **dữ liệu diễn giải**; lớp bên ngoài quyết định **khi nào** ghi log, chọn mức log nào và cách xử lý khi kênh log không sẵn sàng. Với nhiều bước phức tạp, có thể trả cả một danh sách sự kiện mô tả cần xử lý, nhưng phải tránh lẫn lộn **lệnh dự kiến** với **hiệu ứng thực sự đã xảy ra**.

## 18. Lazy Stream có thể bỏ qua callback có side effect

~~~java
import java.util.List;

List<Integer> numbers = List.of(1, 2, 3);

long count = numbers.stream()
    .map(n -> {
        System.out.println("visited " + n);
        return n * 2;
    })
    .count();

System.out.println(count); // 3
~~~

Với nguồn kích thước đã biết, Stream implementation có thể suy ra số phần tử và **không gọi `map` lần nào**, vì đầu ra của `map` không ảnh hưởng `count`.

Điều này không vi phạm hợp đồng Stream; nó cho thấy callback của phép biến đổi **không phải nơi bảo đảm một hiệu ứng nghiệp vụ bắt buộc**.

### peek không phải cơ chế gửi thông báo

~~~java
// KHÔNG NÊN:
// orders.stream()
//     .peek(emailService::send)
//     .count();
~~~

Nếu nhiệm vụ là gửi email cho từng đơn, cần một bước điều phối rõ với:

- Tập đơn hợp lệ được xác định trước.
- Chính sách thử lại, idempotency và thất bại.
- Số lượt gửi được ghi nhận ở biên, không đoán theo pipeline.

`peek` có thể hữu ích để gỡ lỗi, nhưng **không cam kết được gọi đủ số lần** trong mọi pipeline.

## 19. Stream song song nhân rủi ro state chia sẻ

~~~java
import java.util.ArrayList;
import java.util.List;

List<Integer> output = new ArrayList<>();

List.of(1, 2, 3, 4).parallelStream()
    .map(n -> n * n)
    .forEach(output::add); // SAI: chia sẻ ArrayList mutable.
~~~

Đoạn trên có thể race khi nhiều luồng cùng gọi `ArrayList.add`. Ngay cả khi thay bằng một collection có thao tác thread-safe, **thứ tự thêm** vẫn có thể phụ thuộc lịch chạy.

Đơn giản hơn:

~~~java
List<Integer> squares = List.of(1, 2, 3, 4)
    .parallelStream()
    .map(n -> n * n)
    .toList();

System.out.println(squares); // [1, 4, 9, 16]
~~~

Nguồn `List` có encounter order; `toList` giữ thứ tự giá trị đầu ra tương ứng. Nhưng **thứ tự thực thi callback** không được bảo đảm giống thứ tự danh sách. Pure mapper giúp tránh phụ thuộc vào lịch ấy.

**Phân biệt:** hàm thuần thuận lợi cho song song hóa, nhưng không tự bảo đảm pipeline chạy nhanh hơn. Còn chi phí chia tác vụ, đồng bộ, allocation, sắp xếp và độ lớn đầu vào.

## 20. Tác dụng phụ ngoài hệ thống không thể «rollback» bằng return

~~~java
// Phản mẫu: quyết định và hiệu ứng bị gắn chặt.
static void completeOrder(Order order) {
    paymentGateway.charge(order);
    emailGateway.sendConfirmation(order);
}
~~~

Đây là mã minh họa với `Order`/`paymentGateway`/`emailGateway` giả định tồn tại. Nếu thu tiền thành công nhưng gửi email thất bại:

- Hàm có thể ném exception.
- Điều đó **không đồng nghĩa** khoản tiền đã được hoàn tác.
- Gọi lại toàn bộ hàm có thể **thu tiền lần thứ hai**.

Với hiệu ứng bên ngoài, cần hợp đồng:

1. **At-most-once, at-least-once, hoặc cơ chế idempotency** nào được sử dụng?
2. Có transaction thực sự bao phủ các bước không, hay cần outbox/saga/compensation?
3. Nếu xảy ra lỗi giữa chừng, state nào đã được commit?
4. Thông báo lỗi gửi cho người gọi có phản ánh đúng trạng thái thực tế không?

**Hàm thuần giúp tách phần ra quyết định**, nhưng không biến mạng, database hay thanh toán thành hoạt động không có rủi ro.

## 21. Ném ngoại lệ là một kiểu hiệu ứng điều khiển

~~~java
static int divide(int numerator, int denominator) {
    return numerator / denominator;
}
~~~

Với `denominator == 0`, phép chia nguyên Java ném `ArithmeticException`. Đường thực thi **không trả một `int` bình thường**, mà chuyển quyền điều khiển tới nơi xử lý ngoại lệ gần nhất.

Điều này khác mutation và I/O:

- **Mutation:** thay đổi state có thể quan sát.
- **I/O:** tương tác với thế giới bên ngoài.
- **Exception:** thay đổi đường điều khiển thông thường, chuyển một kết quả sang kênh thất bại.

~~~java
try {
    int answer = divide(10, 0);
    System.out.println("answer=" + answer); // Không chạy.
} catch (ArithmeticException problem) {
    System.out.println("Không thể chia cho 0");
}
~~~

Nếu một hàm được đặc tả là `int -> int` nhưng có thể ném ngoại lệ, kiểu trả về `int` **không liệt kê toàn bộ khả năng quan sát**. Vì vậy, nhiều phong cách lập trình hàm ưa chuộng **hàm toàn phần** (*total functions*) hoặc kiểu kết quả có nhánh lỗi công khai.

### Exception có phải «side effect» giống I/O?

Không nên đánh đồng mọi khía cạnh. `divide(10,0)` có thể **ném ngoại lệ một cách tất định**, không đọc đồng hồ và không sửa state. Một số cách định nghĩa tính thuần cho phép xem exception tất định là **kết quả lỗi có thể quan sát** trong ngữ nghĩa biểu thức; những định nghĩa nghiêm ngặt khác coi ném ngoại lệ là **hiệu ứng điều khiển** nằm ngoài giá trị trả về.

Trong bài này, để thiết kế API dễ hợp thành, ta **phân biệt rõ**:

1. **Không có tác dụng phụ lên state/I/O**.
2. **Hành vi lỗi có tất định và có được đặc tả không**.
3. **Hàm có toàn phần trên miền đã công bố không**.

Một hàm không có I/O vẫn có thể **partial**, tức là không trả giá trị bình thường trên một số đầu vào. Việc nhận biết sự khác biệt này chính xác hơn lời khẳng định «cứ có `throw` là giống như ghi file».

## 22. Tính thuần, tính toàn phần và miền xác định

Một hàm toàn phần \(f:A\to B\) có kết quả thuộc \(B\) cho **mọi** đầu vào hợp lệ trong \(A\). Một hàm partial có thể không trả kết quả bình thường với một số đầu vào.

Ví dụ về phép chia trên miền số nguyên:

\[
\operatorname{divide}: \mathbb{Z}\times
(\mathbb{Z}\setminus\{0\}) \rightarrow \mathbb{Z}
\]

Nếu **miền hợp đồng** đã yêu cầu mẫu số khác 0, việc chia cho 0 là vi phạm tiền điều kiện. Nếu muốn chấp nhận **mọi** cặp `int` mà không ném, ta cần kiểu kết quả biểu diễn thất bại:

~~~java
import java.util.OptionalInt;

static OptionalInt safeDivide(int numerator, int denominator) {
    if (denominator == 0) {
        return OptionalInt.empty();
    }
    if (numerator == Integer.MIN_VALUE && denominator == -1) {
        // Trong Java, phép chia int trường hợp này có kết quả
        // Integer.MIN_VALUE do tràn. Bài toán tự chọn từ chối.
        return OptionalInt.empty();
    }
    return OptionalInt.of(numerator / denominator);
}
~~~

Ví dụ trên chủ động chọn hợp đồng **«chỉ chấp nhận thương biểu diễn được theo số học toán học không tràn»**. Java tự thân có ngữ nghĩa số nguyên cụ thể khi gặp trường hợp `Integer.MIN_VALUE / -1`; việc từ chối hay chấp nhận cần quyết định từ yêu cầu, không tự suy «Java luôn ném lỗi».

Nếu người gọi chỉ cần biết **có thương hay không**, `OptionalInt` có thể đủ. Nhưng nếu cần phân biệt **chia cho 0** với **tràn miền kết quả**, một kiểu lỗi có nhãn rõ có ích hơn.

## 23. Một ngoại lệ tất định vẫn có chi phí hợp thành

Giả sử một hàm parse số nguyên:

~~~java
static int parsePort(String input) {
    int port = Integer.parseInt(input);
    if (port < 1 || port > 65535) {
        throw new IllegalArgumentException("invalid port");
    }
    return port;
}
~~~

Với cùng `input`, hàm có thể trả cùng port hoặc ném một lỗi cùng loại. Nhưng nếu chuỗi xử lý nhiều bước:

~~~java
int port = parsePort(requestPort);
String target = "http://localhost:" + port;
startServer(target);
~~~

Đây là mã **minh họa luồng điều phối**, với `requestPort` và `startServer` giả định do phần ứng dụng cung cấp, không phải một chương trình Java độc lập. Chỉ một lỗi parse khiến các bước sau **không chạy**. Java xử lý điều đó qua call stack, không qua kiểu giá trị bình thường của `parsePort`.

Các câu hỏi thiết kế:

- Đầu vào sai là **lỗi người dùng dự kiến** hay **vi phạm tiền điều kiện lập trình**?
- Có cần hiển thị **tất cả lỗi validation** trong một form không?
- Có cần giữ **lý do thất bại** để người gọi quyết định retry không?
- Có cần ghép nhiều bước mà không dùng `try/catch` ở mọi tầng không?

Ngoại lệ không nhất thiết là xấu. Vấn đề là **cơ chế lỗi phải khớp ngữ nghĩa miền và hợp đồng giữa các lớp**.

## 24. Checked và unchecked exception trong Java

Java phân biệt:

- **Checked exception** như `IOException`: method thường phải khai báo `throws` hoặc bắt lỗi.
- **Unchecked exception** như `IllegalArgumentException`, `NumberFormatException`: compiler không buộc khai báo.
- Các loại `Error` nghiêm trọng và những trường hợp cấp JVM khác, thường không được dùng như kênh phản hồi nghiệp vụ.

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

static String load(Path path) throws IOException {
    return Files.readString(path);
}
~~~

Một khó khăn khi dùng lambda: `java.util.function.Function<T,R>` có method `apply` **không khai báo checked exception**.

~~~java
import java.util.List;

// KHÔNG BIÊN DỊCH như viết vì Files.readString ném IOException:
// List<String> contents = paths.stream()
//     .map(Files::readString)
//     .toList();
~~~

Các lựa chọn hợp lý:

1. Thực hiện I/O ở tầng điều phối với vòng lặp và xử lý lỗi theo policy.
2. Định nghĩa **functional interface có `throws IOException`** nếu abstraction cần truyền lỗi checked.
3. Chuyển một lỗi có dự kiến thành **giá trị `Result`** nếu đó là giao thức của pipeline.
4. Dùng ngoại lệ runtime chuyên biệt **khi hợp đồng API đã chọn rõ**, không bọc/tắt tiếng tùy tiện.

Không nên làm:

~~~java
// Phản mẫu:
// paths.stream().map(path -> {
//     try { return Files.readString(path); }
//     catch (IOException e) { return ""; }
// }).toList();
~~~

Trả chuỗi rỗng khi không đọc được file **trộn lỗi đọc** với một file thực sự có nội dung rỗng.

## 25. Thực hành: ngoại lệ, Optional và Result khác nhau

| Hợp đồng | Mô hình khả dĩ | Khi nào phù hợp? |
|---|---|---|
| Giá trị chắc chắn hiện diện trên input hợp lệ | `T` | Hàm tính toán tổng quát theo precondition |
| Giá trị có thể **vắng mặt bình thường** | `Optional<T>` | Tìm một phần tử trong collection |
| Thao tác thất bại có **lý do cần biết** | `Result<T,E>` / `Either<E,T>` | Validation, từ chối nghiệp vụ |
| Thành công nhưng không thấy, hoặc lỗi truy cập | `Result<Optional<T>,E>` | Repository lookup có lỗi hạ tầng |
| Lỗi lập trình hoặc thất bại bất thường được tầng trên xử lý | Exception có hợp đồng | API Java thường dùng ngoại lệ |

Ví dụ tìm một giá trị không tồn tại là việc bình thường:

~~~java
import java.util.List;
import java.util.Optional;

static Optional<String> findFirstWithPrefix(
    List<String> source,
    String prefix
) {
    return source.stream()
        .filter(value -> value.startsWith(prefix))
        .findFirst();
}
~~~

Nhưng đặt hàng trên tài khoản bị khóa không chỉ là «không tìm thấy một kết quả»: người gọi có thể cần **mã lỗi `ACCOUNT_BLOCKED`** để xử lý đúng.

**Mục tiêu:** đừng để một `Optional.empty()` thay thế cho hàng chục nguyên nhân thất bại không tương đương.

## 26. Result như một giá trị biểu diễn thành công hoặc lỗi

Java chuẩn không có một `Result<T,E>` tổng quát sẵn trong `java.util`; ta có thể định nghĩa tối giản qua Java 17 `sealed interface` và `record`.

~~~java
import java.util.Objects;
import java.util.function.Function;

sealed interface Result<T, E> permits Ok, Err {
    <R> R fold(
        Function<? super T, ? extends R> onSuccess,
        Function<? super E, ? extends R> onError
    );

    default <U> Result<U, E> map(
        Function<? super T, ? extends U> transform
    ) {
        return fold(
            value -> new Ok<U, E>(transform.apply(value)),
            error -> new Err<U, E>(error)
        );
    }

    default <U> Result<U, E> flatMap(
        Function<? super T, ? extends Result<U, E>> next
    ) {
        return fold(
            next::apply,
            error -> new Err<U, E>(error)
        );
    }
}

record Ok<T, E>(T value) implements Result<T, E> {
    Ok {
        Objects.requireNonNull(value, "value");
    }

    @Override
    public <R> R fold(
        Function<? super T, ? extends R> onSuccess,
        Function<? super E, ? extends R> onError
    ) {
        return onSuccess.apply(value);
    }
}

record Err<T, E>(E error) implements Result<T, E> {
    Err {
        Objects.requireNonNull(error, "error");
    }

    @Override
    public <R> R fold(
        Function<? super T, ? extends R> onSuccess,
        Function<? super E, ? extends R> onError
    ) {
        return onError.apply(error);
    }
}
~~~

Ở đây:

- `Ok(value)` là kết quả thành công.
- `Err(error)` là kết quả thất bại có **payload lỗi**.
- `fold` chuyển hai khả năng thành một kết quả chung **có kiểu rõ**, không cần ép kiểu ở code gọi.
- `map` biến đổi thành công nhưng giữ nguyên lỗi.
- `flatMap` nối nhiều phép tính trả Result mà **không tạo Result lồng nhau**.

Đây là kiểu học thuật tối giản. Trong production, cần xem xét thư viện/định dạng lỗi của dự án, vấn đề null, phân loại lỗi, quan hệ kiểu generic và cách thu thập **nhiều lỗi validation**.

### Biến phép chia thành dữ liệu thuần

~~~java
enum DivideError {
    ZERO_DENOMINATOR,
    OVERFLOW
}

static Result<Integer, DivideError> divideExact(
    int numerator,
    int denominator
) {
    if (denominator == 0) {
        return new Err<>(DivideError.ZERO_DENOMINATOR);
    }
    if (numerator == Integer.MIN_VALUE && denominator == -1) {
        return new Err<>(DivideError.OVERFLOW);
    }
    return new Ok<>(numerator / denominator);
}
~~~

Hàm này **trả một giá trị thuộc `Result` cho mọi cặp `int`** trong mô hình của ta, không ném ngoại lệ cho hai điều kiện lỗi đã biết. Việc phát biểu thuộc tính toán học không tràn giờ được biểu diễn thành một nhánh kết quả rõ ràng.

## 27. Hợp thành nhiều bước có lỗi bằng flatMap

Giả sử phải chia một số rồi nhân đôi thương:

~~~java
static Result<Integer, DivideError> halfThenDouble(int number) {
    return divideExact(number, 2)
        .map(value -> value * 2);
}
~~~

Trong ví dụ này `2` không bằng 0 và `number / 2` không tràn; phép nhân đôi trong Java `int` cũng không tràn với thương khi chia cho 2 theo ngữ nghĩa ở đây. Nhưng với những phép biến đổi khác, cần xem điều kiện số học và kiểu lỗi tương ứng.

Nếu bước tiếp theo **cũng có thể trả Result**, dùng `flatMap`:

~~~java
static Result<Integer, DivideError> chainDivision(
    int numerator,
    int firstDenominator,
    int secondDenominator
) {
    return divideExact(numerator, firstDenominator)
        .flatMap(first ->
            divideExact(first, secondDenominator)
        );
}
~~~

Nếu phép chia đầu tiên thất bại, callback của `flatMap` **không chạy** và lỗi được giữ nguyên. Nếu bước đầu thành công thì thực hiện bước sau. Đây là mô hình **short-circuit theo giá trị lỗi** thay cho luồng exception thoát qua call stack.

**Giới hạn:** một chuỗi Result kiểu này thường **dừng ở lỗi đầu tiên**. Nếu cần hiển thị mọi lỗi của một biểu mẫu cùng lúc, có thể cần `Validation` tích lũy lỗi thay vì chuỗi `flatMap`.

## 28. Ngoại lệ dùng cho invariant và lỗi lập trình

Không nên tuyệt đối hóa «mọi method đều phải trả Result». Khi một kiểu dữ liệu yêu cầu **invariant không thể bị phá**:

~~~java
record PositiveAmount(long cents) {
    PositiveAmount {
        if (cents <= 0) {
            throw new IllegalArgumentException(
                "amount must be positive"
            );
        }
    }
}
~~~

Constructor có thể chủ động **từ chối trạng thái không hợp lệ** bằng ngoại lệ. Nếu API được thiết kế chỉ nhận input hợp lệ từ code nội bộ, đây có thể là quyết định rõ ràng.

Nhưng nếu dữ liệu người dùng **thường xuyên không hợp lệ**, một bước parse/validate trả **lỗi có tên** có thể tốt hơn:

~~~java
enum AmountError { NOT_POSITIVE }

static Result<PositiveAmount, AmountError> parseAmount(long cents) {
    return cents > 0
        ? new Ok<>(new PositiveAmount(cents))
        : new Err<>(AmountError.NOT_POSITIVE);
}
~~~

Nhờ nhánh kiểm tra trước, constructor `PositiveAmount` chỉ được gọi trên dữ liệu hợp lệ. Cả hai cơ chế lỗi có thể tồn tại cùng nhau tại **hai ranh giới khác nhau** mà không mâu thuẫn.

### Lỗi không phải vắng mặt

Một ID không tìm thấy khi tra cứu có thể là `Optional.empty()`. Nhưng một số tiền không hợp lệ trong yêu cầu thanh toán thường nên có thông tin như `NOT_POSITIVE` thay vì chỉ `empty()`.

Quy tắc ở đây là **giữ thông tin mà người gọi cần ra quyết định**, không phải đếm số lượng kiểu học thuật.

## 29. Đừng nuốt exception bằng giá trị mặc định

~~~java
// Phản mẫu khi đọc cấu hình:
// try {
//     return Files.readString(path);
// } catch (Exception any) {
//     return "default,3";
// }
~~~

Nếu file không tồn tại hoặc người dùng không có quyền đọc, **dùng mặc định** có thể có hoặc không có cơ sở. Nhưng `catch(Exception)` quá rộng có thể che cả bug parse, sai path, lỗi permission và sự cố hạ tầng.

Một chính sách chính xác cần:

1. Xác định loại lỗi **được phép fallback** (ví dụ cấu hình optional không tồn tại).
2. Phân biệt lỗi **không được phép bỏ qua** (ví dụ file có nhưng không đọc được do permission).
3. Ghi nhận/giám sát lỗi phù hợp ở tầng có hiệu ứng.
4. Chỉ trả mặc định khi fallback là **một nhánh được đặc tả**, không phải phản ứng tùy tiện trước mọi exception.

Ví dụ dùng `Result<Config,ConfigError>` có thể mô tả ba nhánh `OK`, `NOT_FOUND` và `PERMISSION_DENIED`, nhưng chỉ khi miền nghiệp vụ thực sự cần chúng.

**Cảnh báo bảo mật:** Nuốt lỗi permission rồi dùng cấu hình mặc định có thể vô tình hạ mức bảo vệ của hệ thống. Chính sách fallback cần được xác định theo yêu cầu thật.

## 30. Ranh giới tài nguyên: cấp phát, sử dụng, giải phóng

Đọc dữ liệu từ file, socket hoặc database không phải phép biến đổi thuần. Ngoài giá trị đầu ra, chúng còn có **vòng đời tài nguyên** cần quản lý.

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.stream.Stream;

static long countNonEmptyLines(Path file) throws IOException {
    try (Stream<String> lines = Files.lines(file)) {
        return lines
            .filter(line -> !line.isBlank())
            .count();
    }
}
~~~

`Files.lines` mở một nguồn đọc cần đóng. `try-with-resources` giúp gọi `close` khi thoát khỏi scope, kể cả khi terminal operation xảy ra exception.

**Không được nhầm:** gọi `count()` trên Stream **không** tự thay thế `close()` cho nguồn I/O. Một Stream pipeline lười cũng có thể giữ nguồn mở lâu nếu người dùng tạo pipeline rồi chưa tiêu thụ hoặc quên đóng.

### Tách parser thuần khỏi đọc file

~~~java
static long countNonEmpty(List<String> lines) {
    return lines.stream()
        .filter(line -> !line.isBlank())
        .count();
}
~~~

Đoạn này dùng `java.util.List` (thêm `import java.util.List;` khi đặt trong file riêng). Nếu caller cung cấp `List<String>` bất biến và không chứa null, ta có thể kiểm `countNonEmpty` mà không cần file. Phần I/O vẫn phải được kiểm riêng qua integration test.

## 31. Functional core và imperative shell

Một kiến trúc thực dụng:

~~~mermaid
flowchart TD
    A["HTTP/CLI/File/Database: đầu vào có hiệu ứng"] --> B["Shell: đọc và chuyển đổi"]
    B --> C["Core thuần: quyết định trên giá trị bất biến"]
    C --> D["Decision / Commands / Errors: dữ liệu"]
    D --> E["Shell: thực thi I/O, transaction, logging"]
    E --> F["Kết quả vận hành / phản hồi"]
~~~

**Functional core**:

- Nhận các value objects đã xác định.
- Tính quyết định dựa trên tham số.
- Trả kết quả/lệnh dự kiến hoặc lỗi có nhãn.
- Tránh ghi DB, gọi HTTP, đọc thời gian và state mutable ẩn.

**Imperative shell**:

- Đọc request, database, clock, RNG.
- Quản lý transaction, I/O, resource và exception.
- Cung cấp dữ liệu đầu vào ổn định cho core.
- Thực thi lệnh theo policy idempotency/retry.

Việc tách này không bắt buộc mọi chương trình phải thành hàng chục lớp. Với một công cụ CLI nhỏ, **một hàm xử lý thuần và một hàm main có I/O** đã có thể cải thiện đáng kể độ rõ ràng.

## 32. Case study: ra quyết định gửi thông báo

Giả sử một hệ thống chỉ gửi email thông báo với đơn hàng đã được phê duyệt và có địa chỉ email hợp lệ theo quy tắc đơn giản:

~~~java
import java.util.List;
import java.util.Objects;

record Order(String id, String email, boolean approved) {}

record EmailCommand(String orderId, String address, String subject) {}

static List<EmailCommand> planNotifications(
    List<Order> orders
) {
    Objects.requireNonNull(orders, "orders");

    return orders.stream()
        .filter(Order::approved)
        .filter(order ->
            order.email() != null
                && order.email().contains("@")
        )
        .map(order ->
            new EmailCommand(
                order.id(),
                order.email(),
                "Đơn hàng đã được duyệt"
            )
        )
        .toList();
}
~~~

Hàm này **không gửi email**; nó chỉ tạo **dữ liệu mô tả lệnh**. Bộ lọc `contains("@")` chỉ minh họa một quy tắc đơn giản, **không phải validation email production đầy đủ**.

~~~java
List<Order> orders = List.of(
    new Order("O-1", "a@example.com", true),
    new Order("O-2", "b@example.com", false),
    new Order("O-3", null, true)
);

List<EmailCommand> commands = planNotifications(orders);

System.out.println(commands.size()); // 1
System.out.println(commands.get(0).orderId()); // O-1
~~~

Với list và các record ổn định, quyết định là xác định theo input. Nếu muốn thay chính sách gửi, có thể thay hàm core và kiểm thử **không cần SMTP server**.

### Shell thực hiện hiệu ứng thật

~~~java
interface EmailGateway {
    void send(EmailCommand command) throws Exception;
}

static void dispatchEmails(
    List<EmailCommand> commands,
    EmailGateway gateway
) throws Exception {
    for (EmailCommand command : commands) {
        gateway.send(command);
    }
}
~~~

Đây là một **bản đơn giản về kỹ thuật**, không bao gồm chính sách retry, lỗi một phần hay idempotency. Nó giúp thấy rõ nơi I/O diễn ra. Với hệ thống thật, nên tránh dùng `throws Exception` chung chung trong API công khai, thay bằng loại exception hoặc kiểu kết quả **phù hợp với giao thức gửi**.

## 33. Kiểm thử core và kiểm thử shell phải khác nhau

Với `planNotifications`, ta kiểm **danh sách lệnh dự kiến**:

~~~java
static void verifyNotificationPlan() {
    List<Order> orders = List.of(
        new Order("O-1", "a@example.com", true),
        new Order("O-2", "b@example.com", false)
    );

    List<EmailCommand> commands = planNotifications(orders);

    assert commands.size() == 1;
    assert commands.get(0).orderId().equals("O-1");
    assert commands.get(0).address().equals("a@example.com");
    assert orders.size() == 2; // Core không xóa/sửa input list.
}
~~~

Với `dispatchEmails`, ta có thể dùng **fake gateway** ghi nhận lệnh đã gửi, không gọi dịch vụ thật:

~~~java
import java.util.ArrayList;
import java.util.List;

List<EmailCommand> observed = new ArrayList<>();
List<EmailCommand> commands = planNotifications(
    List.of(new Order("O-1", "a@example.com", true))
);
EmailGateway fake = command -> {
    observed.add(command);
};

dispatchEmails(commands, fake);

assert observed.equals(commands);
~~~

Trong ví dụ này, `observed` là state **nội bộ của bài test**, dùng để xác minh hiệu ứng do shell phát ra. Điều đó không khiến code production cần chia sẻ mutable list như vậy.

Những phép kiểm bổ sung cho shell:

- Gateway báo lỗi ở email thứ hai thì hàm xử lý ra sao?
- Có gửi lại email đầu tiên khi retry không?
- Có chính sách idempotency key theo `orderId` không?
- Khi hủy tác vụ, các email đã gửi được ghi nhận thế nào?

**Kiểm thử hàm thuần** chủ yếu so giá trị; **kiểm thử shell** phải quan sát và kiểm các hiệu ứng theo hợp đồng.

## 34. Exception trong stream và tác dụng phụ đã xảy ra

~~~java
List<Integer> values = List.of(10, 0, 5);

// Phản mẫu nếu dựa vào log như một hành động bắt buộc:
// values.stream()
//     .map(n -> {
//         auditService.record(n);
//         return 100 / n; // Ném ArithmeticException khi n == 0.
//     })
//     .toList();
~~~

Nếu một phần tử ném ngoại lệ, **những hiệu ứng trên phần tử trước đó có thể đã xảy ra**. Stream không tự rollback database, email hay log.

Với Stream song song, các nhánh có thể chạy chồng lấp; thời điểm exception được quan sát **không bảo đảm** tất cả callback khác chưa bắt đầu. Vì thế không được coi exception trong một lambda là giao thức hủy/hoàn tác tất cả hiệu ứng khác.

Một cách an toàn hơn là **biến validation thành dữ liệu trước**, kiểm kết quả, rồi **mới thực hiện hiệu ứng** ở shell theo chính sách:

~~~java
record ValidationError(int index, String reason) {}

static List<ValidationError> validateDivisors(List<Integer> values) {
    List<ValidationError> errors = new java.util.ArrayList<>();
    for (int i = 0; i < values.size(); i++) {
        if (values.get(i) == 0) {
            errors.add(new ValidationError(i, "divisor is zero"));
        }
    }
    return List.copyOf(errors);
}
~~~

Ở đây `errors` là mutation **nội bộ**, không đụng I/O và không sửa `values`. Hàm có thể thuần theo dữ liệu đầu vào nếu list ổn định, không chứa null và contract đã xác định.

**Lưu ý:** kiểm tra trước chỉ giảm một số loại lỗi; các hiệu ứng bên ngoài vẫn có thể thất bại bất kỳ lúc nào, nên shell phải có chính sách xử lý.

## 35. Retries, CAS và callback có thể được thực thi lại

Một lỗi thường gặp là nhét I/O vào callback của cơ chế cập nhật nguyên tử:

~~~java
import java.util.concurrent.atomic.AtomicReference;

AtomicReference<Integer> balance = new AtomicReference<>(100);

balance.updateAndGet(current ->
    current + 10
);
~~~

Callback trên chỉ tính `current + 10`, không có side effect ngoài; nếu CAS thất bại vì cạnh tranh, Java có thể **gọi lại callback** mà không tạo thêm hành động nghiệp vụ bên ngoài.

Nhưng:

~~~java
// KHÔNG NÊN:
// balance.updateAndGet(current -> {
//     paymentGateway.charge(10); // Có thể bị gọi lại khi CAS retry.
//     return current + 10;
// });
~~~

Việc **chạy lại tính toán thuần** thường an toàn; chạy lại **thanh toán** có thể không. Điều này tương tự mọi framework có retry, speculative execution hoặc cơ chế phân hoạch/gộp.

**Nguyên tắc:** callback có thể được gọi lại, bỏ qua hoặc lên lịch không dự đoán trước phải được đánh giá rất kỹ trước khi chứa side effect không idempotent.

## 36. Memoization và cache: ngoại lệ có chủ đích trong triển khai

Một phép tối ưu thường gặp là ghi nhớ kết quả của hàm:

~~~java
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;

final class SquaresCache {
    private final Map<Integer, Integer> cache =
        new ConcurrentHashMap<>();

    int square(int value) {
        return cache.computeIfAbsent(
            value,
            key -> key * key
        );
    }
}
~~~

`square` **mutate cache nội bộ**, nên theo cách nhìn nghiêm ngặt về trạng thái thực thi, implementation có hiệu ứng cache. Tuy nhiên, nếu:

- Hàm tính nội bộ có kết quả xác định.
- Cache không lộ ra ngoài hoặc làm thay đổi ý nghĩa kết quả.
- Không có lỗi/hiệu ứng nghiệp vụ được tạo bởi việc lưu cache.
- Người gọi chỉ quan sát giá trị tính toán, không quan sát timing hoặc bộ nhớ.

thì **giá trị trả về** có thể tương đương một hàm toán học thuần. Đây là ý tưởng **che giấu hiệu ứng triển khai** bên dưới abstraction.

Các rủi ro cần kiểm:

- Cache không giới hạn gây memory retention.
- Hàm được cache phụ thuộc clock/config mutable, khiến dữ liệu cũ không còn đúng.
- `computeIfAbsent` có những ràng buộc về callback, reentrancy và tính toán đồng thời theo API.
- Gắn logging hoặc I/O vào mapping function sẽ làm khó suy luận về số lượt hiệu ứng.

**Không tuyên bố mọi cache đều «thuần».** Cần phân biệt giá trị quan sát ở mức API với state nội bộ, chi phí tài nguyên và cơ chế đồng thời.

## 37. Lập bản đồ side effect trước khi refactor

Khi gặp một hàm lớn đang xử lý đủ thứ, hãy phân loại **mọi hành động quan sát được**, không chỉ tìm các lời gọi `println`:

~~~text
handleOrder(request)
  ├─ đọc thời gian hệ thống             [READ ENVIRONMENT]
  ├─ đọc thông tin khách hàng từ DB      [READ I/O]
  ├─ tính hạn mức và kiểm điều kiện      [PURE CANDIDATE]
  ├─ thay đổi trạng thái đơn trong cache [SHARED MUTATION]
  ├─ ghi kết quả vào DB                  [WRITE I/O]
  ├─ gửi email xác nhận                  [EXTERNAL EFFECT]
  ├─ ghi metrics                         [OBSERVABILITY EFFECT]
  └─ có thể ném timeout                  [FAILURE PATH]
~~~

Một bản kê hiệu ứng nên trả lời:

| Câu hỏi | Ví dụ câu trả lời |
|---|---|
| Hiệu ứng diễn ra **trước hay sau** quyết định? | Ghi DB sau validation |
| Thao tác nào **có thể thất bại**? | Đọc DB, gửi email |
| Có thao tác nào được **thử lại**? | Gửi email theo retry policy |
| Thao tác nào cần **idempotent**? | Tính tiền theo order ID |
| Trạng thái nào bị **chia sẻ**? | Cache giữa request |
| Có dữ liệu nào cần **snapshot**? | Tỷ lệ thuế tại thời điểm ra quyết định |
| Exception có giữ được **nguyên nhân**? | Timeout khác not found |
| Tài nguyên nào cần **đóng**? | File stream, JDBC connection |

Chỉ khi có bản đồ, ta mới dễ tách các phép biến đổi thuần khỏi giao thức tác dụng phụ mà không vô tình làm đổi nghiệp vụ.

## 38. Quy trình chuyển từ hàm có hiệu ứng sang lõi thuần

Xem một hàm đang vừa đọc trạng thái vừa quyết định:

~~~java
// Phản mẫu về dependency ẩn và hiệu ứng:
// static void process() {
//     Order order = database.readOrder();
//     if (LocalDate.now().getDayOfMonth() == 1) {
//         order.setDiscount(10);
//     }
//     database.save(order);
// }
~~~

Một quy trình refactor có thể gồm:

1. **Xác định input logic:** trạng thái đơn hàng, ngày, chính sách khuyến mãi.
2. **Chụp dependency ở shell:** đọc DB và đồng hồ một lần theo hợp đồng.
3. **Biểu diễn input bằng giá trị ổn định:** record hoặc immutable snapshot.
4. **Tách hàm ra quyết định:** nhận giá trị, trả phiên bản mới hoặc lệnh dự kiến.
5. **Xác định kiểu lỗi:** thiếu dữ liệu, validation, nghiệp vụ, hạ tầng.
6. **Thực thi hiệu ứng ở shell:** lưu DB, gửi sự kiện, ghi log sau các bước phù hợp.
7. **Định nghĩa thứ tự và retry:** đặc biệt khi có nhiều hiệu ứng bên ngoài.
8. **Kiểm thử core bằng input giả lập**, test shell bằng fake và integration.

### Một phiên bản lõi đơn giản

~~~java
import java.time.LocalDate;

record OrderState(String id, long cents) {}

record OrderPolicy(int firstDayDiscountPercent) {
    OrderPolicy {
        if (firstDayDiscountPercent < 0
                || firstDayDiscountPercent > 100) {
            throw new IllegalArgumentException("invalid discount");
        }
    }
}

static long discountCents(
    long cents,
    LocalDate date,
    OrderPolicy policy
) {
    if (cents < 0) {
        throw new IllegalArgumentException("negative amount");
    }
    int percent = date.getDayOfMonth() == 1
        ? policy.firstDayDiscountPercent()
        : 0;
    return Math.multiplyExact(cents, percent) / 100;
}

static OrderState applyDiscount(
    OrderState order,
    LocalDate date,
    OrderPolicy policy
) {
    long discount = discountCents(order.cents(), date, policy);
    return new OrderState(
        order.id(),
        Math.subtractExact(order.cents(), discount)
    );
}
~~~

Không có database, clock hay global state trong `applyDiscount`. **Miền số học và validation** vẫn phải được định nghĩa: phép nhân có thể tràn; nếu hệ thống cần xử lý mọi giá trị `long` không ném, có thể dùng `BigInteger`/`BigDecimal` hoặc kiểu `Result`.

Với cùng input hợp lệ và môi trường số học đã xác định, hàm ra quyết định cho cùng một `OrderState`.

## 39. Kiểm thử side effect phải kiểm cả điều không xảy ra

Với các lõi được cho là thuần, kiểm thử không chỉ nhìn giá trị trả về:

~~~java
import java.util.ArrayList;
import java.util.List;

static void verifySortedCopy() {
    List<Integer> original = new ArrayList<>(List.of(3, 1, 2));
    List<Integer> before = new ArrayList<>(original);

    List<Integer> sorted = original.stream()
        .sorted()
        .toList();

    assert sorted.equals(List.of(1, 2, 3));
    assert original.equals(before); // Input không bị sửa.
}
~~~

Với một **shell gửi lệnh**, kiểm cả **lệnh không được gửi**:

~~~java
static void verifyNoEmailForUnapproved() {
    List<Order> source = List.of(
        new Order("O-2", "b@example.com", false)
    );

    List<EmailCommand> planned = planNotifications(source);

    assert planned.isEmpty();
}
~~~

Nếu test chỉ kiểm các trường hợp gửi thành công, một bug gửi email cho **đơn chưa được duyệt** có thể không lộ ra.

### Property-based testing cho lõi thuần

Với `discountCents` trên miền không tràn:

\[
0 \leq discount(cents, date, policy) \leq cents
\]

với `cents >= 0` và `0 <= percent <= 100`.

Generator nên tạo ngày đầu tháng/cuối tháng, `percent=0`, `percent=100`, số tiền bằng 0 và những trường hợp ở giới hạn an toàn trước tràn. Nếu chọn thử **toàn miền `long`**, phải bổ sung hợp đồng về tràn số hoặc đổi kiểu.

Việc kiểm **đầu vào không bị mutate** cũng có thể thành property cho các cấu trúc bất biến hoặc snapshot thích hợp.

## 40. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu đúng |
|---|---|
| «Không có println thì hàm thuần» | Có thể vẫn sửa input, đọc global state, gọi DB |
| «Hàm trả cùng giá trị hai lần là pure» | Có thể gửi email hoặc tăng counter mỗi lần |
| «Mọi mutation đều trái lập trình hàm» | Mutation **cục bộ được bao kín** có thể không quan sát được |
| «Record có nghĩa object bất biến sâu» | List/array/element bên trong vẫn có thể mutable |
| «Không sửa state thì chắc chắn thuần» | Đọc clock, random, file, global config cũng là dependency ẩn |
| «Lambda và Stream đều thuần» | Callback có thể có I/O, mutable alias hoặc throw |
| «map sẽ gọi mỗi callback đúng một lần» | Pipeline lazy/terminal tối ưu có thể bỏ callback |
| «parallelStream tự đồng bộ hóa ArrayList» | Chia sẻ mutable result có thể data race |
| «Exception giống hệt ghi file» | Exception là hiệu ứng điều khiển; có trường hợp lỗi tất định |
| «Ném exception luôn chứng minh không deterministic» | Exception có thể là một kết quả lỗi tất định |
| «Nếu throws thì phải đổi hết thành Result» | Chọn mô hình theo hợp đồng và tầng kiến trúc |
| «Optional.empty nghĩa là mọi loại lỗi» | Optional chỉ biểu diễn không có giá trị |
| «Catch Exception rồi trả mặc định sẽ ổn định» | Có thể che timeout, permission, bug và mất ngữ nghĩa |
| «Result.flatMap gom tất cả lỗi» | Thường dừng ở lỗi đầu tiên; accumulation cần thiết kế khác |
| «Có transaction RAM thì I/O ngoài cũng rollback» | Thanh toán, email và I/O cần cơ chế riêng |
| «Retry callback có side effect là an toàn» | Có thể gửi lặp/ghi lặp khi callback được gọi lại |
| «Cache làm hàm thuần tuyệt đối» | Cache dùng state, có retention và concurrency contract |
| «Pure nghĩa là chạy nhanh hơn» | Pure giúp suy luận và tối ưu, không bảo đảm tốc độ |

## 41. Bài tập vận dụng

**Bài 1 — Nhận diện side effect.** Hàm `f(x)` trả `2*x` và tăng biến `static calls`. Nó có thuần không, dù `f(10)` luôn trả `20`? Giải thích theo phép thay thế.

**Bài 2 — Mutation đầu vào.** Với `List<Integer> input`, hàm gọi `input.sort(...)` rồi trả tổng. Tác dụng phụ là gì? Viết một phiên bản chỉ tính tổng mà không sửa input.

**Bài 3 — Alias.** Cho `first` và `second` cùng trỏ tới một `ArrayList`. Vì sao `second.add("X")` làm thay đổi quan sát từ `first`?

**Bài 4 — Mutation cục bộ.** Một hàm tạo `ArrayList` mới, thêm phần tử, rồi trả `List.copyOf(builder)`. Điều kiện nào để coi lời gọi là phép biến đổi thuần?

**Bài 5 — Bất biến nông.** `record Profile(List<StringBuilder> names)` có giúp code an toàn hoàn toàn trước mutation không? Cần bảo vệ các tầng nào?

**Bài 6 — Hidden dependency.** Hàm `discount(price)` đọc biến toàn cục `discountPercent`. Đổi chữ ký để dễ suy luận và kiểm thử hơn.

**Bài 7 — Clock.** Vì sao `LocalDate.now()` không giống `isPromotionDay(LocalDate date)` về khả năng thay thế biểu thức? Dùng `Clock.fixed` hỗ trợ test ra sao?

**Bài 8 — Randomness.** Với một hàm phát ticket ngẫu nhiên, hãy phân biệt `new Random().nextInt()` và hàm nhận seed, trả `(ticket,nextSeed)`.

**Bài 9 — Console.** Vì sao `squareAndPrint(4)` không thể tự do thay bằng `16` nếu hành vi console thuộc hợp đồng? Tách hai hàm.

**Bài 10 — Read/Write I/O.** Ghi file và đọc file tác động tính thuần theo hai cơ chế nào? Vì sao đọc một đường dẫn không chỉ phụ thuộc chuỗi đường dẫn?

**Bài 11 — Logging.** Có nên ghi audit nghiệp vụ trong `Stream.peek` rồi kết thúc bằng `count()` không? Nêu nguy cơ.

**Bài 12 — Parallel Stream.** Vì sao `parallelStream().forEach(result::add)` với `ArrayList` không an toàn? Thay bằng cách trả một list theo encounter order.

**Bài 13 — Exception.** So `divide(10,2)` và `divide(10,0)`. Vì sao một trong hai không trả `int` bình thường? Điều này có giống side effect I/O không?

**Bài 14 — Total function.** Viết chữ ký `safeDivide` chấp nhận mọi cặp `int` và trả kết quả lỗi rõ khi mẫu số bằng 0; bổ sung chính sách với `Integer.MIN_VALUE / -1`.

**Bài 15 — Checked exception.** Vì sao `paths.stream().map(Files::readString)` không biên dịch với `Function<Path,String>` chuẩn? Nêu hai hướng xử lý.

**Bài 16 — Optional hay Result.** Phân loại ba sự kiện: không có ảnh đại diện; tài khoản bị khóa; database timeout. Khi nào dùng `Optional`, khi nào cần lỗi có tên?

**Bài 17 — Result.flatMap.** Nếu một phép chia trả `Err(ZERO_DENOMINATOR)`, hàm tiếp theo trong `flatMap` có chạy không? Điều gì xảy ra với lỗi?

**Bài 18 — Tài nguyên.** Vì sao `Files.lines(path).count()` không đủ để chứng minh file được đóng đúng? Viết khung quản lý vòng đời thích hợp.

**Bài 19 — Functional core.** Trong quy trình gửi email sau khi duyệt đơn, phần nào nên là hàm thuần, phần nào là shell? Nêu cách test mà không gửi email thật.

**Bài 20 — Partial failure.** Thu tiền thành công nhưng gửi email thất bại. Vì sao ném exception từ hàm không tự hoàn tác thu tiền? Nêu cơ chế bổ sung.

**Bài 21 — CAS retry.** Tại sao đặt `gateway.charge()` trong `AtomicReference.updateAndGet(...)` nguy hiểm khi nhiều luồng cập nhật?

**Bài 22 — Cache.** Vì sao cache kết quả của hàm thuần có thể giữ nguyên giá trị quan sát, nhưng vẫn cần xem xét bộ nhớ, side effect của mapping function và concurrency?

**Bài 23 — Validation.** Một form có ba trường sai và phải hiển thị cả ba lỗi. Vì sao chuỗi `Result.flatMap` thông thường không đủ để thu tất cả thông báo?

**Bài 24 — Tổng hợp.** Với hàm xử lý đơn hàng vừa đọc DB, tính giảm giá, gửi HTTP và ghi log, hãy viết bảng phân loại từng bước và một kế hoạch refactor.

### Gợi ý đáp án

1. Không thuần theo hợp đồng quan sát toàn bộ: số lần gọi thay đổi `calls`. Thay hai lời gọi bằng hằng số `20` sẽ làm mất các lần tăng.
2. Sửa thứ tự list người gọi là tác dụng phụ. Dùng `input.stream().mapToLong(Integer::longValue).sum()` để tính mà không mutate nguồn, với input ổn định.
3. Hai biến chỉ là alias tới cùng object; `add` sửa nội dung mà cả hai tham chiếu có thể đọc.
4. Builder phải mới và không rò ra ngoài; input ổn định và callback thuần; output bảo vệ state cần thiết, không có I/O hoặc global state biến thiên.
5. Không. Field record final nhưng list/`StringBuilder` mutable. Cần snapshot list và mỗi phần tử thành `String` hoặc value object bất biến.
6. `discount(price, discountPercent)` với validation rõ, hoặc nhận một `DiscountPolicy` bất biến.
7. `now()` đọc đồng hồ/múi giờ, phụ thuộc môi trường; hàm nhận `LocalDate` quyết định từ input. `Clock.fixed` giúp kiểm soát clock ở shell/test, không biến đọc clock hệ thống thành core thuần.
8. Generator không có seed tường minh phụ thuộc state nội bộ/thời điểm; hàm nhận seed và trả seed mới làm chuyển trạng thái hiện ra trong kiểu trả về, có thể replay.
9. Thay bằng `16` bỏ dòng console. Tách `square(4)` tính toán và `printResult(16)` ở biên.
10. Ghi thay đổi môi trường; đọc phụ thuộc trạng thái môi trường và có thể lỗi. Một `Path` cố định không bảo đảm nội dung file bất biến.
11. Không. `peek` có thể bị bỏ qua hoặc không được gọi đúng số lượt do lazy/short-circuit/optimizations; audit phải là bước có hợp đồng riêng.
12. Nhiều luồng cùng `add` lên `ArrayList` gây race. Dùng `parallelStream().map(f).toList()` với callback thuần.
13. Chia 0 ném `ArithmeticException`, chuyển luồng điều khiển thay vì trả `int`. Đây là hiệu ứng lỗi/điều khiển, không tự là I/O hoặc sửa state.
14. `Result<Integer,DivideError> divideExact(int a,int b)` với nhánh `ZERO_DENOMINATOR` và có thể `OVERFLOW` cho `MIN_VALUE/-1` theo hợp đồng mong muốn.
15. `Function.apply` không khai báo checked `IOException`. Có thể xử lý I/O trong shell hoặc dùng functional interface với `throws`/Result có kiểu lỗi.
16. Thiếu avatar có thể là `Optional.empty()`. Bị khóa cần lỗi nghiệp vụ có tên; timeout cần exception hoặc Result lỗi hạ tầng để người gọi biết.
17. Không gọi bước tiếp. `flatMap` giữ nguyên `Err(ZERO_DENOMINATOR)` theo kiểu Result đã định nghĩa.
18. Terminal operation không thay close cho nguồn I/O. Dùng `try (Stream<String> lines = Files.lines(path)) { ... }`.
19. Core trả `List<EmailCommand>` theo trạng thái đơn bất biến. Shell gọi gateway thật, quản lý retry/lỗi. Test core bằng giá trị và shell bằng fake ghi lệnh.
20. Exception không undo side effect đã commit. Cần transaction nếu chung biên cho phép, hoặc outbox/saga/compensation và idempotency khi nhiều hệ thống.
21. Callback CAS có thể thực thi lại khi tranh chấp; thanh toán có thể bị gửi nhiều lần dù chỉ một cập nhật RAM thành công.
22. Cache không làm đổi kết quả toán học khi khóa/giá trị ổn định, nhưng tiêu thụ bộ nhớ và có concurrency/eviction, retry/reentrancy, callback purity cần kiểm.
23. `flatMap` thông thường dừng ở lỗi đầu, không tự gộp ba lỗi độc lập; dùng `Validation` hoặc thuật toán tích lũy lỗi.
24. Đọc DB/HTTP/log là hiệu ứng, giảm giá có thể là core thuần khi dependency đã được đưa vào tham số. Tách bước đọc, tính lệnh và thực thi; xác định chính sách lỗi, thứ tự và test tương ứng.

## 42. Checklist đánh giá tác dụng phụ trong một hàm Java

1. **Đầu vào:** Hàm có thay đổi parameter hoặc object reachable từ parameter không?
2. **Alias:** Có code bên ngoài nào cùng giữ mutable reference không?
3. **Local state:** Mutation chỉ nằm trong builder cục bộ hay bị rò ra ngoài?
4. **Output:** Có trả object mutable bên trong đang được dùng lại ở lần gọi sau không?
5. **Bất biến:** Record, list, array và nested elements đã được bảo vệ đúng tầng chưa?
6. **Dependency:** Có đọc biến `static` mutable, cấu hình biến thiên hoặc trạng thái môi trường không?
7. **Clock/random:** Có thể đưa thời gian/seed vào tham số thuần không?
8. **I/O:** Có đọc/ghi file, HTTP, database, console hoặc log không?
9. **Biên hiệu ứng:** Có thể tách dữ liệu/decision thuần khỏi bước thực thi hiệu ứng không?
10. **Lazy/Stream:** Callback có side effect bị giả định sẽ chạy một số lần nhất định không?
11. **Parallel:** Có shared state, data race hoặc thứ tự effect không được bảo đảm không?
12. **Exception:** Đã phân biệt lỗi tất định, violation of precondition, business error và hạ tầng chưa?
13. **Totality:** Hàm cần toàn phần trên miền nào, và kiểu kết quả có mô tả thất bại không?
14. **Optional/Result:** Có đang mất thông tin do biến mọi lỗi thành `Optional.empty()` hoặc mặc định không?
15. **Checked exception:** Có cố nhét I/O checked vào `Function` mà không thiết kế kênh lỗi không?
16. **Resource:** File/Stream/Connection có owner và `close` rõ không?
17. **Retry:** Callback có được gọi lại và lặp hiệu ứng không? Có idempotency khi cần?
18. **Transaction:** Nếu một hiệu ứng thất bại giữa chừng, những thay đổi trước được xử lý thế nào?
19. **Kiểm thử:** Đã kiểm cả dữ liệu trả về, input không mutate và hiệu ứng có/không diễn ra chưa?
20. **Thiết kế:** Phần nào cần thật sự có hiệu ứng; phần nào chỉ cần tính toán và trả dữ liệu?

**Tổng kết:** Trong Java, tác dụng phụ không chỉ là «ghi ra màn hình». Nó còn xuất hiện qua mutation dữ liệu của người gọi, alias tới state dùng chung, I/O, logging, dependency ẩn như clock/random và đường điều khiển ngoại lệ. **Hàm thuần** khiến phép tính dễ thay thế, hợp thành, kiểm thử và có cơ hội chạy song song an toàn hơn; nhưng **lõi thuần không loại bỏ nhu cầu có I/O, quản lý tài nguyên và lỗi thực tế**. Hãy **giữ mutation cục bộ được bao kín**, đưa dependency vào dữ liệu đầu vào, biểu diễn lý do thất bại khi người gọi cần biết, và đặt các hiệu ứng không thể tránh khỏi vào **imperative shell có hợp đồng rõ**. Khi đó phong cách hàm không phủ nhận thế giới có tác dụng phụ — nó giúp kiểm soát thế giới ấy một cách có thể suy luận.
