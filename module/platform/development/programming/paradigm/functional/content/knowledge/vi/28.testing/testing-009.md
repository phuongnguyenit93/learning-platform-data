# Điều khiển thời gian, số ngẫu nhiên và I/O ở ranh giới tác dụng phụ

Một bài kiểm thử tốt không nên phụ thuộc vào việc **đồng hồ đang chỉ mấy giờ**, **máy ngẫu nhiên chọn số nào** hoặc **dịch vụ bên ngoài có phản hồi đúng lúc hay không**. Nếu cùng đầu vào mà bài kiểm thử lúc xanh, lúc đỏ vì những yếu tố ấy, lỗi có thể nằm ở cách chương trình quản lý **tác dụng phụ** (*side effects*) chứ không nằm ở quy tắc nghiệp vụ. Đây là lý do tư duy **lập trình hàm** có ích ngay cả khi ứng dụng được viết bằng Java hoặc theo kiến trúc hướng đối tượng.

Ta không thể loại bỏ hoàn toàn thời gian, randomness hay I/O khỏi hệ thống thực: ứng dụng vẫn phải đọc đồng hồ, sinh mã ngẫu nhiên, gọi API và lưu dữ liệu. Nhưng ta có thể **đẩy những thao tác ấy ra một ranh giới rõ ràng**, chuyển kết quả của chúng thành **tham số tường minh**, rồi thực hiện phần quyết định chính bằng **hàm thuần khiết**. Khi đó, kiểm thử kiểm soát được dữ liệu đầu vào, không cần phụ thuộc vào môi trường đang chạy.

Bài học thuộc chương **Kiểm thử** của module **FUNCTIONAL_PROGRAMMING**. Trọng tâm là cách điều khiển **thời gian, số ngẫu nhiên và I/O ở ranh giới tác dụng phụ**, cách ghép chúng với *functional core / imperative shell*, và cách kiểm thử các hợp đồng quan trọng: **đúng kết quả, đúng số lần gọi, đúng thứ tự tác dụng phụ, đúng lỗi và đúng trách nhiệm của từng lớp**.

Các ví dụ chính dùng **Java 8**; những API có từ Java 17 sẽ được ghi rõ. Ta sẽ xây một ví dụ hoàn chỉnh để có thể thấy thiết kế này chạy như thế nào, sau đó phân tích các tình huống biên, song song, retry và lỗi thường gặp.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **hàm thuần khiết** và **hàm có tác dụng phụ**, chỉ ra vì sao `Instant.now()`, `Random.nextInt()` và đọc mạng làm kiểm thử khó lặp lại nếu bị gọi ẩn trong logic nghiệp vụ.
2. Áp dụng mô hình **functional core / imperative shell**: đọc thời gian/random/I/O ở ranh giới, tính toán bằng hàm nhận giá trị.
3. Tiêm `Clock` vào Java code; sử dụng `Clock.fixed`, `Clock.offset` và `Instant.now(clock)` để kiểm thử mốc thời gian.
4. Kiểm soát nguồn ngẫu nhiên qua **seed**, **giao diện sinh số**, **fake theo kịch bản**, hoặc **trạng thái PRNG truyền tường minh**.
5. Thiết kế các **port** cho repository, HTTP gateway, notification hoặc file I/O để kiểm thử bằng fake/stub thay vì truy cập tài nguyên thật.
6. Phân biệt **tái lập được kết quả ngẫu nhiên** với **ngẫu nhiên bảo mật**; tránh dùng seed cố định trong mã production tạo token/OTP.
7. Viết test cho ngày biên, múi giờ, số lần gọi và thứ tự gọi, lỗi I/O, retry/idempotency và trạng thái mutable.
8. Nhận biết giới hạn: dependency injection giúp kiểm soát tác dụng phụ nhưng **không tự động bảo đảm pure function, thread safety hay exactly-once delivery**.

## 1. Điều gì làm một kiểm thử không ổn định?

Giả sử tính năng gửi lời chào cho người dùng vừa đăng ký:

```java
// PHẢN VÍ DỤ: ví dụ minh họa cấu trúc phụ thuộc ẩn.
void sendWelcome(User user) {
    if (java.time.LocalDate.now()
            .equals(user.registrationDate())) {
        int variant = new java.util.Random().nextInt(2);
        String text = variant == 0 ? "Chào bạn!" : "Rất vui gặp bạn!";
        remoteGateway.send(user.id(), text);
    }
}
```

Trong đoạn này `User` và `remoteGateway` là các kiểu/dịch vụ minh họa. Có **ba phụ thuộc ngoài**:

- `LocalDate.now()` đọc đồng hồ hệ thống và múi giờ mặc định.
- `new Random().nextInt(2)` sinh một lựa chọn không được người gọi kiểm soát.
- `remoteGateway.send(...)` làm I/O và có thể gặp lỗi mạng hoặc gây tác dụng phụ bên ngoài.

Nếu muốn kiểm thử “đăng ký đúng hôm nay, chọn mẫu B, gửi đúng một thông điệp”, ta phải kiểm soát **đồng hồ**, **giá trị rút thăm** và **kênh gửi**. Chỉ đặt đầu vào `User` cố định là chưa đủ.

### 1.1. Phân biệt ba nguồn thiếu xác định

| Nguồn | Phụ thuộc ẩn thường thấy | Biểu hiện khi test | Cách đưa vào ranh giới |
|---|---|---|---|
| Thời gian | `Instant.now()`, `LocalDate.now()`, scheduler | Qua nửa đêm; khác timezone; deadline đổi | `Clock` hoặc giá trị `Instant` |
| Random | `Math.random()`, `new Random()`, `ThreadLocalRandom` | A/B test lệch; kết quả khó dự đoán | `RandomSource`, seed, giá trị mẫu |
| I/O | Database, file, HTTP, email | Timeout, dữ liệu test bẩn, gửi thật | Port/interface và fake/stub |

Vấn đề không phải những API trên “xấu”. Vấn đề là **gọi chúng sâu trong lõi quyết định** khiến đầu vào thật của hàm lớn hơn nhiều so với chữ ký phương thức.

### 1.2. Tính xác định và khả năng lặp lại

Với hàm thuần khiết `f`, nếu đầu vào và hợp đồng toán học giữ nguyên:

\[
f(x)=y
\]

thì gọi lại `f(x)` không làm đổi môi trường và cho cùng `y`. Ngược lại:

```java
static boolean isLate(java.time.Instant deadline) {
    return java.time.Instant.now().isAfter(deadline);
}
```

có thể trả `false` rồi sau đó trả `true` với **cùng `deadline`**. Thời điểm thực tại là một đầu vào **không xuất hiện trong chữ ký**.

Thử đổi thành:

```java
static boolean isLate(
        java.time.Instant deadline,
        java.time.Instant now
) {
    return now.isAfter(deadline);
}
```

Giờ kết quả phụ thuộc tường minh vào hai `Instant`; có thể kiểm thử mọi giá trị biên mà không cần chờ đồng hồ thật chạy.

## 2. Functional core / imperative shell: tách đọc thế giới khỏi quyết định

Một thiết kế hữu ích:

```text
                   IMPERATIVE SHELL
       +-----------------------------------+
       | Đọc request, database, Clock, RNG |
       +-----------------+-----------------+
                         |
                   Giá trị ổn định
                         |
                         v
                 FUNCTIONAL CORE
       +-----------------------------------+
       | Kiểm tra điều kiện và lập quyết định|
       | Input values -> Output decision   |
       | Không tự đọc I/O, clock, RNG       |
       +-----------------+-----------------+
                         |
                Decision / Command
                         |
                         v
                   IMPERATIVE SHELL
       +-----------------------------------+
       | Ghi dữ liệu, gửi HTTP, email       |
       | Retry, log, idempotency, transaction|
       +-----------------------------------+
```

Trong mô hình này:

1. Shell có quyền **đọc trạng thái ngoài** tại thời điểm xác định.
2. Core nhận một **snapshot giá trị** đủ để quyết định.
3. Core trả một **giá trị quyết định** (*decision*) thay vì tự thực thi I/O.
4. Shell xem quyết định và **thực hiện tác dụng phụ** theo chính sách riêng.

Điều này giúp trả lời hai câu hỏi độc lập: “Quyết định của nghiệp vụ có đúng không?” và “Tác dụng phụ có được thực thi đúng cách không?”.

### 2.1. Biến tác dụng phụ thành dữ liệu đầu vào

Trước:

```java
static long minutesUntil(java.time.Instant deadline) {
    return java.time.Duration.between(
            java.time.Instant.now(), deadline
    ).toMinutes();
}
```

Sau:

```java
static long minutesUntil(
        java.time.Instant now,
        java.time.Instant deadline
) {
    return java.time.Duration.between(now, deadline)
            .toMinutes();
}
```

Giờ phần tính phụ thuộc đúng những tham số đã khai báo. **Không có tác dụng phụ** chỉ vì phương thức dùng `Duration` hoặc `Instant`; khác biệt nằm ở chỗ **đọc `now` ở đâu**.

### 2.2. Không phải mọi lớp đều cần thuần khiết

Một lớp `OrderService` quản lý transaction có thể chủ động không thuần khiết. Mục tiêu không phải ép nó thành một hàm khổng lồ `(World) → World`, mà là **giữ lõi tính toán nhỏ, dễ hiểu** và quản lý I/O tại các điểm rõ ràng.

Tư duy này hoạt động tốt với OOP: service, repository và gateway có thể là **đối tượng**, còn logic kiểm tra hợp lệ, tính giá và sinh command có thể là **hàm thuần khiết**.

## 3. Điều khiển thời gian bằng `java.time.Clock`

Java 8 cung cấp `java.time.Clock` để tách **nguồn thời gian** khỏi **logic sử dụng thời gian**. Ví dụ:

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

Clock productionClock = Clock.systemUTC();

Instant actualNow = Instant.now(productionClock);

Clock testClock = Clock.fixed(
        Instant.parse("2026-12-01T09:00:00Z"),
        ZoneOffset.UTC
);

Instant deterministicNow = Instant.now(testClock);
System.out.println(deterministicNow);
// 2026-12-01T09:00:00Z
```

`Clock.fixed` trả đồng hồ có **cùng instant ở mỗi lần đọc**. Ta không cần đợi đến đúng 09:00 hoặc chỉnh đồng hồ hệ điều hành để kiểm thử.

### 3.1. Hai cách tổ chức tốt: truyền `Clock` hoặc truyền `Instant`

**Lựa chọn A — Tiêm Clock vào service:**

```java
final class DeadlineService {
    private final Clock clock;

    DeadlineService(Clock clock) {
        this.clock = java.util.Objects.requireNonNull(clock);
    }

    boolean expired(Instant deadline) {
        Instant now = clock.instant();
        return !now.isBefore(deadline);
    }
}
```

Service này vẫn **đọc thời gian** tại phương thức `expired`, nên không hoàn toàn thuần khiết. Nhưng nguồn thời gian được kiểm soát và giả lập được.

**Lựa chọn B — Pure function nhận Instant:**

```java
static boolean expired(
        Instant deadline,
        Instant now
) {
    return !now.isBefore(deadline);
}
```

Ở đây service/shell gọi `clock.instant()` **một lần**, sau đó truyền giá trị vào nhiều hàm. Cách này có lợi nếu một thao tác nghiệp vụ phải đánh giá nhiều điều kiện **trên cùng một thời điểm logic**.

### 3.2. Chính xác ở thời điểm deadline: chọn `>=` hay `>`?

Hai biểu thức không giống nhau:

```java
now.isAfter(deadline)       // strictly later
!now.isBefore(deadline)     // later or equal
```

Nếu hợp đồng nói “hết hạn **từ đúng deadline trở đi**”, biểu thức thứ hai phù hợp. Nếu hợp đồng nói “chỉ hết hạn **sau deadline**”, biểu thức thứ nhất phù hợp. Việc kiểm thử với `deadline.minusNanos(1)`, `deadline` và `deadline.plusNanos(1)` giúp lộ các lỗi lệch ranh giới.

### 3.3. `Clock.offset` để kiểm thử dịch chuyển thời gian

```java
import java.time.Duration;

Clock base = Clock.fixed(
        Instant.parse("2026-12-01T09:00:00Z"),
        ZoneOffset.UTC
);

Clock tomorrow = Clock.offset(base, Duration.ofDays(1));

System.out.println(base.instant());
// 2026-12-01T09:00:00Z
System.out.println(tomorrow.instant());
// 2026-12-02T09:00:00Z
```

Ở đây `base` đã cố định nên `tomorrow` cũng ổn định. Nếu bọc một đồng hồ chạy thật bằng `Clock.offset`, đồng hồ mới **vẫn chạy**, chỉ bị dịch đi một khoảng — **không tự trở thành fixed clock**.

### 3.4. Phạm vi của `Clock`

`Clock` phục vụ **thời gian lịch/instant**. Khi đo **thời gian trôi qua của một tác vụ**, thường cần bộ đếm thời gian phù hợp với đo khoảng cách như `System.nanoTime()`, chứ không nên mặc định dựa vào đồng hồ lịch có thể điều chỉnh.

Để kiểm thử timeout/retry, có thể đưa **nguồn đo elapsed time** hoặc một bộ lập lịch (*scheduler*) vào ranh giới riêng. Chỉ tiêm `Clock` không tự kiểm soát `Thread.sleep`, task scheduling hay tốc độ thực thi của các thread.

## 4. Thời điểm toàn cục và ngày theo múi giờ là hai khái niệm khác nhau

`Instant` biểu diễn một thời điểm trên trục thời gian. `LocalDate` là ngày theo **lịch địa phương**, muốn suy ra từ `Instant` cần biết **múi giờ**.

```java
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;

Instant moment = Instant.parse("2026-12-01T17:30:00Z");
ZoneId hoChiMinh = ZoneId.of("Asia/Ho_Chi_Minh");

LocalDate utcDate = moment.atZone(ZoneId.of("UTC"))
        .toLocalDate();
LocalDate localDate = moment.atZone(hoChiMinh)
        .toLocalDate();

System.out.println(utcDate);   // 2026-12-01
System.out.println(localDate); // 2026-12-02
```

Nếu ứng dụng gửi ưu đãi “trong ngày sinh nhật” hoặc “ngày đăng ký”, **múi giờ nghiệp vụ** là một đầu vào quan trọng. Một bài test chạy trên máy ở UTC và máy ở Việt Nam có thể khác kết quả nếu logic sử dụng `ZoneId.systemDefault()` một cách ẩn.

### 4.1. Truyền múi giờ như dữ liệu miền nghiệp vụ

```java
static boolean sameLocalDay(
        Instant first,
        Instant second,
        ZoneId zone
) {
    return first.atZone(zone).toLocalDate()
            .equals(second.atZone(zone).toLocalDate());
}
```

Đây là hàm thuần khiết theo `first`, `second`, `zone` với cùng bộ quy tắc múi giờ được dùng. Nếu hệ thống phân tán, việc cập nhật **tzdb/time-zone rules** giữa các môi trường có thể làm thay đổi cách diễn giải một số ngày lịch sử/tương lai; kiểm thử quan trọng cần cố định môi trường hoặc nêu rõ phụ thuộc phiên bản quy tắc múi giờ.

### 4.2. Các ca biên cần test

| Trường hợp | Vì sao quan trọng |
|---|---|
| 23:59:59 → 00:00:00 theo múi giờ nghiệp vụ | Đổi ngày địa phương |
| Cùng `Instant` nhưng hai `ZoneId` | Có thể rơi vào hai ngày khác |
| Chuyển giờ mùa hè (*DST*) | Một ngày lịch không luôn là 24 giờ |
| Leap day 29/02 | Ngày sinh, kỳ hạn năm |
| `Instant` trước/sau deadline một nano giây | Sai khác giữa `>` và `>=` |
| Đầu vào ở tương lai | Bản ghi chưa được tạo tại thời điểm quyết định |

**Lưu ý:** `Duration.ofDays(1)` luôn mô tả **24 giờ**; cộng một **ngày lịch** với `ZonedDateTime.plusDays(1)` có thể dẫn tới một khoảng thời gian thực khác 24 giờ ở vùng có chuyển giờ DST. Hãy chọn phép toán đúng với ý nghĩa nghiệp vụ.

### 4.3. Không dùng `Thread.sleep` để chờ deadline trong unit test

```java
// PHẢN VÍ DỤ: test vừa chậm vừa có thể flaky.
// Thread.sleep(1100);
// assertTrue(service.expired(deadline));
```

Nếu test chỉ muốn kiểm tra **một mốc thời gian**, dùng `Clock.fixed` ở hai instant khác nhau. Nếu muốn kiểm tra **scheduler thực sự kích hoạt task**, đó là bài toán riêng: dùng scheduler có điều khiển, fake scheduler hoặc integration test phù hợp thay vì dựa vào độ chính xác của sleep trong unit test.

## 5. Random là một nguồn dữ liệu ngoài, không phải chỉ là một toán tử

Ví dụ:

```java
static String variant() {
    return Math.random() < 0.5 ? "A" : "B";
}
```

Phương thức trên có thể trả kết quả khác với **cùng số đối số** (không có đối số nào). Nó không phải hàm thuần khiết theo chữ ký hiện tại.

Một thay đổi nhỏ:

```java
static String variantFromDraw(int draw) {
    if (draw < 0 || draw >= 100) {
        throw new IllegalArgumentException("draw ngoài miền");
    }
    return draw < 50 ? "A" : "B";
}
```

Giờ việc chọn A/B là **hàm thuần khiết** trên `draw`. Shell có thể lấy `draw` từ bất kỳ nguồn phù hợp nào, còn test truyền chính xác `0`, `49`, `50`, `99` để kiểm tra ranh giới.

### 5.1. Hai trách nhiệm nên tách

1. **Nguồn ngẫu nhiên:** sinh một giá trị trong miền đã xác định, ví dụ `0..99`.
2. **Quy tắc biến đổi:** dùng giá trị đó để quyết định biến thể hoặc lựa chọn mẫu.

Nhờ tách riêng, ta có thể kiểm thử thuật toán phân loại **không cần random thật**, và kiểm thử adapter ngẫu nhiên riêng để xác nhận nó tuân miền giá trị.

## 6. Ba cách kiểm soát số ngẫu nhiên trong kiểm thử

### 6.1. Seed cố định cho `java.util.Random`

```java
import java.util.Random;

Random first = new Random(12345L);
Random second = new Random(12345L);

for (int i = 0; i < 10; i++) {
    if (first.nextInt(100) != second.nextInt(100)) {
        throw new AssertionError("Chuỗi không khớp");
    }
}
```

Hai `Random` có cùng seed và **cùng thứ tự lời gọi** tạo một chuỗi tái lập được theo hợp đồng thuật toán của lớp `Random`. Cách này hữu ích để tái tạo dữ liệu giả, nhưng có ba giới hạn:

- Kiểm thử trở nên phụ thuộc **thứ tự và số lần lấy mẫu**. Nếu implementation gọi random thêm một lần, nhiều expected value có thể thay đổi.
- Trong chương trình song song, **thứ tự tiêu thụ chung một RNG** có thể phụ thuộc lịch chạy, nên seed giống nhau **chưa đủ** bảo đảm kết quả song song giống nhau.
- `Random` **không phù hợp để tạo token/OTP/secret cần độ khó đoán bảo mật**.

### 6.2. Tiêm một giao diện nguồn random

```java
@FunctionalInterface
interface RandomSource {
    int nextInt(int upperExclusive);
}

RandomSource production = new Random()::nextInt;
RandomSource testAlwaysZero = bound -> 0;
```

Chữ ký này công bố rằng kết quả nằm trong:

\[
0 \leq \mathrm{result} < \mathrm{upperExclusive},
\]

với `upperExclusive > 0`. Java `Random.nextInt(bound)` ném `IllegalArgumentException` nếu bound không dương.

Hàm giả `bound -> 0` chỉ đúng nếu test không gọi nó với bound ≤ 0. Một fake tốt nên **xác minh bound** để phát hiện cả lỗi của code gọi:

```java
RandomSource fixedZero = bound -> {
    if (bound <= 0) {
        throw new IllegalArgumentException("bound phải dương");
    }
    return 0;
};
```

### 6.3. Fake theo kịch bản (*scripted fake*)

```java
final class ScriptedRandom implements RandomSource {
    private final int[] draws;
    private int cursor;

    ScriptedRandom(int... draws) {
        this.draws = draws.clone();
    }

    @Override
    public int nextInt(int upperExclusive) {
        if (upperExclusive <= 0) {
            throw new IllegalArgumentException("bound phải dương");
        }
        if (cursor == draws.length) {
            throw new AssertionError("Random bị gọi dư");
        }
        int value = draws[cursor++];
        if (value < 0 || value >= upperExclusive) {
            throw new AssertionError("Mẫu nằm ngoài miền");
        }
        return value;
    }

    int calls() {
        return cursor;
    }
}
```

Một test có thể định rõ **các giá trị được trả theo từng lần gọi** và kiểm tra chương trình không lấy mẫu thêm một cách không cần thiết. Đây là cách phù hợp khi ta quan tâm **hành vi tại ranh giới**, không muốn test buộc chặt vào chi tiết thuật toán PRNG.

**Lưu ý:** fake có biến `cursor` mutable và không thread-safe; dùng nó trong unit test tuần tự có kiểm soát. Nếu kiểm thử song song, cần thiết kế fake theo **khóa công việc** hoặc nguồn riêng cho mỗi tác vụ, không chia sẻ một con trỏ mutable tùy tiện.

## 7. Random với trạng thái tường minh: góc nhìn Functional Programming

Thay vì gọi một đối tượng RNG có trạng thái ẩn, ta có thể biểu diễn bộ sinh số như một phép chuyển trạng thái:

\[
\operatorname{next} : State \rightarrow (Value, State').
\]

Điều này diễn đạt một mô hình rất quan trọng: **random không phải phép màu**; một PRNG tất định tạo ra giá trị mới và trạng thái kế tiếp từ trạng thái cũ.

Ví dụ khái niệm:

```java
final class RngState {
    final long seed;
    RngState(long seed) { this.seed = seed; }
}

final class Draw {
    final int value;
    final RngState next;

    Draw(int value, RngState next) {
        this.value = value;
        this.next = next;
    }
}

static Draw nextDemo(RngState state) {
    // Bộ sinh đơn giản chỉ phục vụ minh họa trạng thái.
    long nextSeed = state.seed * 6364136223846793005L
            + 1442695040888963407L;
    int sample = (int) ((nextSeed >>> 1) % 100L);
    return new Draw(sample, new RngState(nextSeed));
}
```

Với cùng `state.seed`, `nextDemo` cho cùng `(value,nextState)` và **không sửa đối tượng đầu vào**. Đây là một **hàm thuần khiết** theo mô hình số học `long` Java.

### 7.1. Dùng trạng thái kế tiếp

```java
RngState initial = new RngState(1234L);

Draw first = nextDemo(initial);
Draw second = nextDemo(first.next);

System.out.println(first.value);  // Tất định với initial.
System.out.println(second.value); // Tất định với first.next.
```

Ta không gọi lại `nextDemo(initial)` để lấy “lần tiếp theo”, vì gọi cùng state sẽ cho **cùng một lần rút**. Trạng thái mới phải được **truyền tiếp**. Điều này gần với mô hình **State** trong lập trình hàm.

### 7.2. Không dùng bộ sinh minh họa cho bảo mật hoặc thống kê nghiêm túc

Công thức trên là minh họa về **truyền trạng thái**; nó **không phải** một bộ sinh đã được đánh giá về chất lượng thống kê, phân phối đều hoặc an toàn mật mã. Việc lấy modulo có thể có **độ lệch phân phối**. Với yêu cầu thật, dùng một RNG phù hợp và kiểm thử hợp đồng của nó, thay vì tự chế một PRNG vì có thể viết dưới dạng hàm thuần khiết.

### 7.3. Random và xử lý song song

Nếu hai worker cùng đọc một trạng thái `RngState` rồi cùng gọi `nextDemo(state)`, chúng sẽ nhận **cùng kết quả**. Muốn chia công việc đúng, phải có quy tắc cấp **trạng thái độc lập hoặc seed theo khóa phần tử**. Với `SplittableRandom` (Java 8) hoặc các họ `RandomGenerator` (Java 17+), cần tuân hợp đồng chia/sử dụng của từng API.

**Seed giống nhau không tự đảm bảo kết quả song song tái lập** nếu thứ tự tiêu thụ RNG phụ thuộc lịch chạy.

## 8. Bảo mật: `Random` và `SecureRandom` không thay thế nhau

Nếu randomness dùng để **chia nhóm A/B**, **mô phỏng**, **sinh dữ liệu kiểm thử**, một PRNG được seed hoặc injected phù hợp có thể đủ.

Nếu randomness dùng để sinh **mã phiên, token reset mật khẩu, OTP, nonce bảo mật, khóa mật mã**, phải xem xét nguồn có **độ khó đoán phù hợp**:

```java
import java.security.SecureRandom;

SecureRandom secure = new SecureRandom();
byte[] token = new byte[32];
secure.nextBytes(token);
```

Không thay bằng:

```java
// PHẢN VÍ DỤ cho token bảo mật:
byte[] token = new byte[32];
new java.util.Random(123L).nextBytes(token);
```

### 8.1. Kiểm thử logic bảo mật thế nào?

Đối với một bộ tạo token, unit test nên **kiểm tra độ dài, encoding, miền giá trị, lỗi và việc sử dụng nguồn bytes đã tiêm**, thay vì dùng seed cố định trong production rồi so sánh token cố định.

Ví dụ có thể thiết kế một `SecureByteSource` riêng nhận `byte[]` đích hoặc trả một bản sao byte array, và fake nó bằng chuỗi bytes đã định trước trong **bộ kiểm thử**. Khi chạy thật, adapter dùng `SecureRandom` cấu hình đúng. Tuyệt đối không đưa seed/test token vào đường chạy production như bí mật cố định.

### 8.2. Phân biệt kiểm thử hợp đồng và kiểm định thống kê

Kiểm thử “hàm đã lấy mẫu đúng hai lần” **không chứng minh** RNG có phân phối tốt. Kiểm thử “không trùng trong 100 mẫu” **không chứng minh** token không đoán được. Chất lượng mật mã và phân phối cần xem xét **thuật toán, thư viện và threat model**, không suy ra từ một vài assertion đơn giản.

## 9. I/O như một cổng phụ thuộc (*port*) ở ranh giới

Trong ứng dụng thật, I/O gồm:

- Truy vấn database hoặc file.
- Gọi HTTP/gRPC.
- Gửi email, thông báo hoặc sự kiện.
- Ghi log, metric, queue.
- Đọc biến môi trường, cấu hình, secrets.

Để test phần điều phối, ta có thể mô tả I/O bằng các **interface có hợp đồng nghiệp vụ**, rồi truyền implementation qua constructor:

```java
import java.util.Optional;

interface CustomerRepository {
    Optional<Customer> findById(String id);
}

interface NotificationGateway {
    void send(Notification command);
}
```

`Customer` và `Notification` là hai value object của miền ứng dụng, sẽ được định nghĩa trong ví dụ hoàn chỉnh. Interface không làm I/O tự biến mất; nó làm **điểm phụ thuộc trở nên nhìn thấy và thay thế được trong kiểm thử**.

### 9.1. Port không nên chỉ là `Function<Object,Object>`

Một port chung như:

```java
// Phản ví dụ thiết kế:
// Object execute(String name, Object[] parameters);
```

có thể làm mất hợp đồng về kiểu, ngoại lệ và ý nghĩa thao tác. `CustomerRepository.findById` hoặc `NotificationGateway.send` có tên và kiểu **dễ hiểu hơn**. Đây cũng là cầu nối giữa **OOP dependency injection** và **FP truyền hàm/giá trị**.

### 9.2. Stub, fake, mock khác nhau ở đâu?

| Test double | Mục đích chính | Ví dụ |
|---|---|---|
| Stub | Trả dữ liệu được sắp trước | Repository luôn trả một Customer |
| Fake | Cài đặt đơn giản có hành vi thực tế gần đúng | In-memory repository |
| Spy | Ghi nhận lời gọi để kiểm tra | Gateway lưu các Notification đã nhận |
| Mock | Khẳng định tương tác được kỳ vọng | Kiểm tra `send` đúng một lần và đúng payload |

Một đối tượng test có thể đồng thời là fake và spy. Tên không quan trọng bằng việc **test kiểm tra đúng hợp đồng** và không tái triển khai logic nghiệp vụ một cách sai khác với production.

### 9.3. Chọn nơi dùng integration test

Unit test với fake giúp kiểm tra logic nhanh, cô lập và tái lập. Nhưng fake **không thay thế hoàn toàn** việc kiểm tra giao thức database/HTTP thật. Một bộ kiểm thử tốt có thể gồm:

- **Unit test** cho pure core: không I/O.
- **Service test** với fake ports: xác minh cách điều phối.
- **Adapter/contract test**: kiểm tra ánh xạ dữ liệu, status code, query, transaction, lỗi.
- **Integration test** có môi trường cô lập: xác minh hệ thống thực tương tác đúng.

Mỗi lớp kiểm thử trả lời **một câu hỏi khác nhau**; không nên dùng test mạng thật để thay tất cả unit test.

## 10. Quyết định thuần khiết và lệnh tác dụng phụ

Để tách core khỏi shell, ta có thể cho core trả một **command value** mô tả điều hệ thống *nên làm*, thay vì tự gọi I/O.

Ví dụ:

```text
Input: Customer, now, randomDraw
              |
              v
      buildWelcome(...)
              |
              v
Notification(recipientId, idempotencyKey, body)
              |
              v
       Gateway.send(...)
```

Nhờ đó có hai lớp test:

1. **Quyết định:** body, key, điều kiện đủ, ngày địa phương; không cần gateway.
2. **Thực thi:** shell đã gửi đúng command hay chưa; gateway có lỗi thì xử lý theo hợp đồng gì.

### 10.1. Chọn cách trả kết quả khi không cần gửi

`Optional<Notification>` phù hợp nếu **không đủ điều kiện gửi** là trạng thái bình thường:

```java
Optional<Notification> planned = planWelcome(
        customer, now, draw
);
```

Nhưng nếu caller cần biết cụ thể “không có khách hàng”, “hết thời hạn”, “thiếu quyền” hoặc “lỗi dữ liệu”, `Optional.empty()` chưa đủ. Có thể dùng kiểu `Result<Notification, Reason>` hoặc một kiểu kết quả miền dữ liệu rõ ràng hơn.

### 10.2. Idempotency key là dữ liệu, không phải bảo đảm kỹ thuật tự động

Ta có thể tính:

```text
welcome:<customer-id>:<local-date>
```

từ ID và ngày theo múi giờ của khách hàng. Hai lần tạo command cho cùng khách hàng/ngày có **cùng khóa**. Tuy nhiên, tính khóa giống nhau **không tự ngăn gửi trùng**: database, queue hoặc gateway phải **thực sự thực thi quy tắc idempotency** dưới một giao thức phù hợp.

## 11. Chương trình Java 8 hoàn chỉnh: Clock + Random + Repository + Gateway

Ví dụ sau có thể lưu **nguyên vẹn** vào một tệp tên `EffectBoundaryDemo.java` rồi chạy với **Java 8 trở lên**. Chương trình có:

- `Clock` được tiêm ở shell; test dùng `Clock.fixed`.
- `RandomSource` là port ngẫu nhiên; test dùng `ScriptedRandom`.
- `CustomerRepository` là port đọc I/O; test dùng `InMemoryCustomers`.
- `NotificationGateway` là port gửi I/O; test dùng `RecordingGateway`.
- `eligible` và `buildWelcome` là **pure functions** trên dữ liệu bất biến.
- `deliverWelcome` là **imperative shell** đọc dữ liệu/clock/random rồi gửi command.

```java
import java.time.Clock;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Objects;
import java.util.Optional;
import java.util.Random;

public final class EffectBoundaryDemo {
    private EffectBoundaryDemo() {}

    static final class Customer {
        final String id;
        final Instant joinedAt;
        final ZoneId zone;

        Customer(String id, Instant joinedAt, ZoneId zone) {
            this.id = Objects.requireNonNull(id, "id");
            this.joinedAt = Objects.requireNonNull(
                    joinedAt, "joinedAt");
            this.zone = Objects.requireNonNull(zone, "zone");
        }
    }

    static final class Notification {
        final String recipientId;
        final String idempotencyKey;
        final String body;

        Notification(
                String recipientId,
                String idempotencyKey,
                String body
        ) {
            this.recipientId = Objects.requireNonNull(
                    recipientId, "recipientId");
            this.idempotencyKey = Objects.requireNonNull(
                    idempotencyKey, "idempotencyKey");
            this.body = Objects.requireNonNull(body, "body");
        }
    }

    interface CustomerRepository {
        Optional<Customer> findById(String id);
    }

    interface NotificationGateway {
        void send(Notification notification);
    }

    @FunctionalInterface
    interface RandomSource {
        int nextInt(int upperExclusive);
    }

    static final class JavaRandomSource implements RandomSource {
        private final Random random;

        JavaRandomSource(Random random) {
            this.random = Objects.requireNonNull(
                    random, "random");
        }

        @Override
        public int nextInt(int bound) {
            return random.nextInt(bound);
        }
    }

    static final class ScriptedRandom implements RandomSource {
        private final int[] values;
        private int cursor;

        ScriptedRandom(int... values) {
            this.values = values.clone();
        }

        @Override
        public int nextInt(int bound) {
            if (bound <= 0) {
                throw new IllegalArgumentException("Invalid bound");
            }
            if (cursor == values.length) {
                throw new AssertionError("Too many random calls");
            }
            int value = values[cursor++];
            if (value < 0 || value >= bound) {
                throw new AssertionError("Scripted value out of range");
            }
            return value;
        }

        int callCount() { return cursor; }
    }

    static final class InMemoryCustomers
            implements CustomerRepository {
        private final Customer onlyCustomer;
        private int calls;

        InMemoryCustomers(Customer onlyCustomer) {
            this.onlyCustomer = onlyCustomer;
        }

        @Override
        public Optional<Customer> findById(String id) {
            calls++;
            if (onlyCustomer != null
                    && onlyCustomer.id.equals(id)) {
                return Optional.of(onlyCustomer);
            }
            return Optional.empty();
        }

        int callCount() { return calls; }
    }

    static final class RecordingGateway
            implements NotificationGateway {
        private final List<Notification> sent =
                new ArrayList<>();

        @Override
        public void send(Notification notification) {
            sent.add(notification);
        }

        List<Notification> sent() {
            return new ArrayList<>(sent);
        }
    }

    // Pure function: cùng customer và now cho cùng boolean.
    static boolean eligible(Customer customer, Instant now) {
        Objects.requireNonNull(customer, "customer");
        Objects.requireNonNull(now, "now");

        if (now.isBefore(customer.joinedAt)) {
            return false;
        }
        LocalDate joinedDay =
                customer.joinedAt.atZone(customer.zone)
                        .toLocalDate();
        LocalDate today = now.atZone(customer.zone)
                .toLocalDate();
        return joinedDay.equals(today);
    }

    // Pure function: randomness đã là tham số dữ liệu.
    static Notification buildWelcome(
            Customer customer, Instant now, int variant
    ) {
        Objects.requireNonNull(customer, "customer");
        Objects.requireNonNull(now, "now");
        if (!eligible(customer, now)) {
            throw new IllegalArgumentException("Not eligible");
        }
        if (variant < 0 || variant >= 2) {
            throw new IllegalArgumentException("Invalid variant");
        }

        LocalDate localDay = now.atZone(customer.zone)
                .toLocalDate();
        String key = "welcome:" + customer.id + ":"
                + localDay;
        String body = variant == 0
                ? "Chào mừng bạn đến với chúng tôi!"
                : "Rất vui khi bạn tham gia hôm nay!";

        return new Notification(customer.id, key, body);
    }

    // Imperative shell: quyết định thứ tự các tác dụng phụ.
    static Optional<Notification> deliverWelcome(
            String id,
            CustomerRepository repository,
            Clock clock,
            RandomSource random,
            NotificationGateway gateway
    ) {
        Objects.requireNonNull(id, "id");
        Objects.requireNonNull(repository, "repository");
        Objects.requireNonNull(clock, "clock");
        Objects.requireNonNull(random, "random");
        Objects.requireNonNull(gateway, "gateway");

        Optional<Customer> found = repository.findById(id);
        if (!found.isPresent()) {
            return Optional.empty();
        }

        Instant now = clock.instant(); // Đọc thời gian một lần.
        Customer customer = found.get();
        if (!eligible(customer, now)) {
            return Optional.empty();
        }

        int variant = random.nextInt(2); // Lấy một mẫu khi đủ điều kiện.
        Notification command = buildWelcome(
                customer, now, variant);

        gateway.send(command);
        return Optional.of(command);
    }

    static void require(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) {
        ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");
        Instant joined = Instant.parse(
                "2026-12-01T01:00:00Z");
        Instant observed = Instant.parse(
                "2026-12-01T09:00:00Z");

        Customer customer = new Customer("u-7", joined, zone);
        Clock clock = Clock.fixed(observed, ZoneOffset.UTC);

        InMemoryCustomers repository =
                new InMemoryCustomers(customer);
        ScriptedRandom random = new ScriptedRandom(1);
        RecordingGateway gateway = new RecordingGateway();

        Optional<Notification> delivered = deliverWelcome(
                "u-7", repository, clock, random, gateway);

        require(delivered.isPresent(), "Must deliver");
        require(repository.callCount() == 1, "One lookup");
        require(random.callCount() == 1, "One random draw");
        require(gateway.sent().size() == 1, "One send");

        Notification output = delivered.get();
        require(
                output.idempotencyKey.equals(
                        "welcome:u-7:2026-12-01"),
                "Stable idempotency key");
        require(
                output.body.equals(
                        "Rất vui khi bạn tham gia hôm nay!"),
                "Expected variant B");

        // Không tìm thấy: không rút thăm, không gửi.
        ScriptedRandom neverDraw = new ScriptedRandom();
        RecordingGateway neverSend = new RecordingGateway();
        Optional<Notification> missing = deliverWelcome(
                "unknown", repository, clock,
                neverDraw, neverSend);

        require(!missing.isPresent(), "Unknown => empty");
        require(neverDraw.callCount() == 0, "No draw");
        require(neverSend.sent().isEmpty(), "No send");

        // Sang ngày kế tiếp theo múi giờ khách hàng:
        Clock nextDay = Clock.fixed(
                Instant.parse("2026-12-01T17:00:00Z"),
                ZoneOffset.UTC);

        ScriptedRandom onNextDay = new ScriptedRandom();
        RecordingGateway nextDayGateway =
                new RecordingGateway();
        Optional<Notification> tooLate = deliverWelcome(
                "u-7", repository, nextDay,
                onNextDay, nextDayGateway);

        require(!tooLate.isPresent(), "Next local day => empty");
        require(onNextDay.callCount() == 0, "No draw when late");
        require(nextDayGateway.sent().isEmpty(), "No send when late");

        System.out.println("All deterministic checks passed");
    }
}
```

### 11.1. Luồng tác dụng phụ được công bố rõ

`deliverWelcome` thực hiện theo thứ tự:

1. `repository.findById`: **đọc dữ liệu**.
2. Nếu có khách hàng, `clock.instant()`: **đọc thời gian một lần**.
3. `eligible`: **tính thuần khiết**; nếu không đủ điều kiện thì dừng.
4. `random.nextInt(2)`: **lấy đúng một mẫu** chỉ khi cần.
5. `buildWelcome`: **tạo command thuần khiết** từ dữ liệu.
6. `gateway.send`: **gửi I/O**.
7. Trả `Optional.of(command)` **sau khi lời gọi `send` hoàn tất bình thường**.

Chữ ký và trình tự này làm việc kiểm thử đơn giản hơn: những trường hợp không có khách hàng hoặc không đủ điều kiện **không tiêu thụ random** và **không gửi gì**.

### 11.2. Chương trình có bảo đảm gửi đúng một lần vĩnh viễn không?

**Không.** Nó gọi `gateway.send` đúng **một lần trong mỗi lần `deliverWelcome` đi qua nhánh gửi**. Nếu request bị retry hoặc có hai worker nhận cùng khách hàng, phương thức có thể được gọi nhiều lần. Khóa `idempotencyKey` được tạo ổn định, nhưng cần **cơ chế lưu/giao thức thực tế** để chống gửi trùng giữa các request.

### 11.3. Vì sao không cần ngủ hay gọi mạng trong ví dụ?

Với `Clock.fixed`, `ScriptedRandom` và `RecordingGateway`, tất cả đầu ra quan sát được trong test đều xác định. Unit test có thể chạy rất nhanh và lặp lại nhiều lần mà không bị ảnh hưởng bởi đồng hồ, nguồn random production hoặc mạng.

### 11.4. Giới hạn của fake

`InMemoryCustomers` và `RecordingGateway` là **test doubles**, không chứng minh driver database hoặc HTTP adapter thực sự hoạt động. Chúng cũng không phải collection thread-safe nếu bị dùng chung qua nhiều luồng. Khi cần kiểm thử giao thức thật hoặc concurrent access, hãy tạo các bài integration/concurrency test riêng.

## 12. Kiểm thử thời gian theo ranh giới thay vì đợi

Một hàm thuần khiết có thể được kiểm tra bằng **bảng thời điểm**:

```java
import java.time.Instant;

public final class ExpirationBoundaryExample {
    static boolean expired(Instant now, Instant deadline) {
        return !now.isBefore(deadline);
    }

    public static void main(String[] args) {
        Instant deadline = Instant.parse(
                "2026-12-01T09:00:00Z");

        Instant before = deadline.minusNanos(1);
        Instant exact = deadline;
        Instant after = deadline.plusNanos(1);

        if (expired(before, deadline)) {
            throw new AssertionError("Chưa đến deadline");
        }
        if (!expired(exact, deadline)
                || !expired(after, deadline)) {
            throw new AssertionError("Deadline đã đến");
        }
    }
}
```

Toàn bộ đoạn trên là một ví dụ Java độc lập. Điểm chính: kiểm thử **không cần đợi thời gian thật trôi qua**.

### 12.1. Kiểm thử ranh giới theo múi giờ

Ở múi giờ `Asia/Ho_Chi_Minh` (UTC+7 trong ví dụ):

```text
2026-12-01T16:59:59Z -> 2026-12-01 23:59:59
2026-12-01T17:00:00Z -> 2026-12-02 00:00:00
```

Ta có thể dùng hai `Clock.fixed` hoặc truyền trực tiếp hai `Instant` vào `sameLocalDay`/`eligible`, kiểm tra chính xác điểm đổi ngày. Bài test này **không** phụ thuộc timezone của máy CI.

### 12.2. Lặp lại một mốc thời gian trong cùng transaction

Nếu một request gọi `clock.instant()` ở nhiều hàm khác nhau, thời gian có thể **thay đổi giữa những lần đọc**. Với quyết định phải dựa trên một thời điểm logic duy nhất, shell nên chụp:

```java
Instant now = clock.instant();
Decision a = checkPricing(order, now);
Decision b = checkEligibility(order, now);
```

Ở đây `Decision` và các hàm là ví dụ về API nghiệp vụ giả định. Chúng dùng **cùng `now`**, tránh sự bất nhất khi một bước chạy trước nửa đêm còn bước khác chạy sau nửa đêm.

Không có nghĩa lúc nào cũng phải đọc thời gian một lần trong toàn bộ tiến trình. **Đơn vị tính nhất quán** (request, transaction, batch, thao tác kiểm tra) cần được xác định theo nghiệp vụ.

## 13. Kiểm thử random: xác minh luật thay vì ép đúng một chuỗi vô nghĩa

Giả sử nghiệp vụ chọn biến thể:

```java
static String classify(int draw) {
    if (draw < 0 || draw >= 100) {
        throw new IllegalArgumentException("Invalid draw");
    }
    return draw < 70 ? "A" : "B";
}
```

Bộ test nên tập trung vào các **điểm biên**:

| `draw` | Kết quả kỳ vọng |
|---:|---|
| 0 | A |
| 69 | A |
| 70 | B |
| 99 | B |
| -1 | Lỗi miền |
| 100 | Lỗi miền |

Mục tiêu là kiểm tra **quy tắc phân loại**, không phải chứng minh RNG có phân phối 70/30 chỉ bằng vài kết quả cụ thể.

### 13.1. Test cùng seed: đúng mục đích nào?

Seed cố định phù hợp với test cần **tái hiện một quá trình mô phỏng** hoặc một sequence đã biết. Nhưng test của rule `draw < 70` nên nhận **draw trực tiếp** để không phụ thuộc vào việc `Random` hiện tại sinh số gì ở vị trí thứ 17.

Hai lớp kiểm thử hữu ích:

- **Rule test:** truyền giá trị kiểm thử trực tiếp, bao gồm biên.
- **Adapter/PRNG test:** kiểm tra bộ cấp mẫu trả trong miền và có hợp đồng seed/chia nguồn mong muốn.

### 13.2. Kiểm thử phân phối không giống kiểm thử chính xác từng lần

Một bộ kiểm thử kiểm định xác suất có thể cần **nhiều mẫu** và ngưỡng thống kê. Đây là loại test khác với unit test tính logic tất định, có nguy cơ flaky nếu ngưỡng và cỡ mẫu không hợp lý. Không nên bắt một test CI chạy 100 lần rút rồi đòi **chính xác 70 lần A**, vì biến động ngẫu nhiên là một phần bình thường của thống kê.

### 13.3. Random song song theo khóa công việc

Nếu mỗi phần tử có ID ổn định và thuật toán cho phép sinh giá trị theo hàm `seed(masterSeed, id)`, việc lấy mẫu có thể không phụ thuộc thứ tự worker xử lý phần tử. Tuy nhiên:

- Hàm suy seed cần định nghĩa ổn định, tránh collision không mong muốn.
- Dữ liệu có thể chứa cùng ID nhiều lần: cần định nghĩa hành vi cho duplicate.
- Phân phối/độ độc lập của stream con cần phù hợp mục đích thống kê.
- Không dùng seed hoặc hàm hash đơn giản cho bí mật bảo mật.

Đây là một chiến lược **thiết kế tính tái lập**, không phải bảo đảm tự động từ `parallelStream()`.

## 14. Kiểm thử I/O: kết quả, số lần gọi và thứ tự gọi

Với service có I/O, việc kiểm tra kết quả trả về đôi khi chưa đủ:

```java
Optional<Notification> result = service.deliver(customerId);
```

Một test có thể cần xác nhận:

- Repository được gọi **một lần** với đúng ID.
- Không có dữ liệu → không gọi random và không gọi gateway.
- Không đủ điều kiện → không gọi gateway.
- Đủ điều kiện → gateway nhận **đúng một command trong lần gọi** với key/body đúng.
- Gateway ném lỗi → service **không báo đã thành công** khi nó chưa có bằng chứng phù hợp.
- Thứ tự quan trọng được giữ: **đọc dữ liệu → tính quyết định → gửi**.

### 14.1. Fake Gateway có bộ ghi nhận lời gọi

```java
final class RecordingGateway implements NotificationGateway {
    private final List<Notification> sent =
            new java.util.ArrayList<>();

    @Override
    public void send(Notification notification) {
        sent.add(notification);
    }

    int sendCount() {
        return sent.size();
    }
}
```

Đây là dạng minh họa rút gọn; các kiểu `NotificationGateway` và `Notification` đã được định nghĩa ở ví dụ phần 11. Thay vì thực sự gửi email, fake chỉ **ghi nhận command**. Test kiểm tra output và số lần gọi sau khi service thực thi.

### 14.2. Spy có thể bắt lỗi thứ tự

Nếu hai port cần được gọi theo một thứ tự quan trọng, một spy có thể ghi các sự kiện:

```java
List<String> events = new ArrayList<>();

// Repository fake: events.add("lookup");
// Gateway fake:    events.add("send");
// Kiểm thử kỳ vọng: ["lookup", "send"].
```

Chỉ nên khẳng định thứ tự khi **đó là hợp đồng**. Việc ép test ghi nhận mọi private helper hoặc thứ tự các lời gọi thuần khiết không đáng quan tâm có thể làm test giòn khi refactor.

### 14.3. Phân biệt unit test và integration test ở I/O

Unit test với fake không kiểm tra:

- HTTP status/headers/TLS.
- Format serialization/deserialization thực.
- Transaction và isolation của database.
- Retry của client SDK, kết nối timeout.
- Semantics của message broker và thứ tự delivery.

Những điều ấy thuộc **adapter contract/integration test**. Thiết kế port tốt giúp cô lập core, nhưng vẫn cần kiểm chứng **adapter thật tuân hợp đồng port**.

## 15. Lỗi I/O, timeout, retry và idempotency

Một service gửi thông báo có thể gặp ba loại trạng thái:

1. **Chưa gọi send** vì quyết định không đủ điều kiện.
2. **Đã gọi send và nhận xác nhận thành công** theo giao thức.
3. **Lời gọi send thất bại hoặc timeout**; ứng dụng có thể **không biết chắc** phía nhận đã xử lý request hay chưa.

Đặc biệt với timeout, không thể kết luận **“chưa gửi”** chỉ vì phía gọi không nhận phản hồi. Đây là lý do một lần retry có thể tạo thông báo trùng nếu không có idempotency.

### 15.1. Khóa idempotency được tính ở core

```java
static String welcomeKey(String customerId, LocalDate localDay) {
    return "welcome:" + customerId + ":" + localDay;
}
```

Với cùng customer và ngày:

\[
\operatorname{welcomeKey}(id,day)
=\operatorname{welcomeKey}(id,day).
\]

Đây là **hàm thuần khiết**. Ta có thể test hàng trăm trường hợp mà không cần gọi dịch vụ thật.

### 15.2. Adapter cần thực thi idempotency

Trong hệ thống thật, có thể cần:

- Một bảng outbox với **unique key**.
- Gateway hỗ trợ **idempotency key**.
- Transaction khi ghi trạng thái và enqueue command.
- Chính sách retry với giới hạn và backoff phù hợp.
- Trạng thái phản ánh đã gửi/đang gửi/thất bại để phục hồi sau crash.

Đây là những **lựa chọn thiết kế I/O**; không phải điều mà lambda hoặc `Optional<Notification>` có thể bảo đảm một mình.

### 15.3. Test lỗi và trạng thái không chắc chắn

Một fake có thể được cấu hình:

```java
NotificationGateway failingGateway = notification -> {
    throw new IllegalStateException("Simulated gateway failure");
};
```

Unit test có thể kiểm tra service **truyền lỗi ra ngoài hoặc chuyển nó thành kết quả có nhãn theo hợp đồng**. Nhưng không được diễn giải lỗi giả lập này thành bằng chứng rằng **không có tác dụng phụ nào xảy ra phía nhận** trong môi trường thật.

### 15.4. Không nuốt mọi lỗi thành một giá trị mặc định

```java
// PHẢN VÍ DỤ: che lỗi mạng thành "không có khách hàng".
try {
    return repository.findById(id);
} catch (RuntimeException ex) {
    return Optional.empty();
}
```

`Optional.empty()` nên biểu diễn tình huống **không tìm thấy** nếu đó là hợp đồng. Lỗi I/O, truy cập bị từ chối, dữ liệu sai định dạng hoặc timeout có thể cần một kiểu `Result<T,E>`, một lỗi miền rõ ràng hoặc ngoại lệ được quản lý ở biên.

## 16. Không nên để lịch trình/sleep nằm trong pure core

Một hàm kiểm tra “đến giờ chưa?” nên nhận dữ liệu:

```java
static boolean due(Instant now, Instant scheduledFor) {
    return !now.isBefore(scheduledFor);
}
```

Nhưng **đợi đến giờ đó** là một tác vụ khác, phụ thuộc bộ lập lịch, thread hoặc queue.

### 16.1. Cách kiểm thử có thể điều khiển được

Thay vì:

```java
// PHẢN VÍ DỤ:
// Thread.sleep(500);
// assertEquals(1, delivered.size());
```

ta có thể:

- Dùng `Clock.fixed` để kiểm thử **quyết định đến hạn**.
- Dùng **fake scheduler/virtual clock** với khả năng tự kích hoạt tác vụ khi test “advance” thời gian để kiểm tra luồng lập lịch.
- Tách **worker xử lý một job đã đến hạn** khỏi **thành phần quyết định khi nào job được đưa vào hàng đợi**.
- Dành một số integration test cho bộ lập lịch thật và giới hạn timeout phù hợp.

Không nên tự cho rằng `Clock.fixed` làm mọi thư viện scheduler chạy nhanh hơn hoặc tự kích hoạt tác vụ: scheduler chỉ phản ứng với Clock được tiêm nếu **chính nó** được thiết kế để sử dụng Clock ấy.

### 16.2. Retry/backoff

Nếu thuật toán retry phải dùng thời gian, hãy tách:

```text
pure: nextDelay(attempt, policy) -> Duration
shell: scheduleRetry(command, nextDelay(...))
```

Phần chọn delay dễ test; phần scheduler được kiểm thử qua fake có thể kiểm soát, không cần chờ thời gian thật trong mọi unit test.

### 16.3. Timeout và thời gian đo khoảng trôi

Timeout kiểu “chờ tối đa 200 ms” thường nên được đo bằng nguồn elapsed time thích hợp. Thời gian lịch (*wall clock*) có thể đổi do đồng bộ hóa đồng hồ hoặc cài đặt hệ thống. Nếu cần test timeout chặt chẽ, hãy kiểm soát **thành phần đo thời gian và bộ scheduler** tương ứng với API đang dùng.

## 17. Xử lý đồng thời: inject Clock/Random vẫn chưa đủ

Thay các phụ thuộc toàn cục bằng interface **không tự tạo thread safety**. Ví dụ:

```java
final class IncrementingRandom implements RandomSource {
    private int current;

    @Override
    public int nextInt(int bound) {
        if (bound <= 0) throw new IllegalArgumentException();
        return (current++) % bound;
    }
}
```

Nếu hai thread gọi đồng thời, `current++` không có bảo đảm atomicity và thứ tự. Một unit test tuần tự có thể ổn định, nhưng sử dụng chung fake/implementation này trong môi trường song song có thể gây race.

### 17.1. Một seed chung không đồng nghĩa tái lập song song

`java.util.Random` có thể được dùng đồng thời theo hợp đồng thread-safety của lớp, nhưng **ai nhận mẫu số mấy** vẫn phụ thuộc thứ tự gọi. Nếu yêu cầu “cùng ID luôn nhận cùng biến thể” bất kể lịch chạy, nên định nghĩa **một thuật toán chọn theo ID hoặc seed riêng theo phần tử** và kiểm tra tính ổn định của nó.

### 17.2. Kiểm thử concurrent cần một mục tiêu riêng

Test đồng thời có thể kiểm tra:

- Không có race khi nhiều request gọi cùng service.
- Không dùng chung fake không thread-safe một cách vô ý.
- Không gửi trùng khi hai worker nhận cùng idempotency key (cần adapter/transaction).
- Tính nhất quán của snapshot khi dữ liệu nguồn được cập nhật.
- Hành vi hủy/retry khi một tác vụ thất bại.

Đây không phải điều có thể chứng minh chỉ từ việc **inject các interface**. Chúng yêu cầu hợp đồng đồng thời, thao tác nguyên tử và test/hạ tầng phù hợp.

### 17.3. Hàm thuần khiết thường dễ song song hóa hơn

Với `buildWelcome(Customer,Instant,int)`, kết quả không sửa state bên ngoài. Nếu các input ổn định/bất biến, có thể tính nhiều command độc lập song song mà không phải tranh chấp trên một bộ tích lũy toàn cục.

Tuy nhiên, bước **`gateway.send`** vẫn là I/O và có hợp đồng retry/idempotency riêng. Không nên nhầm tính thuần khiết của **khâu lập kế hoạch** với exactly-once của **khâu thực thi**.

## 18. Thiết kế API: truyền giá trị, tiêm interface hay tạo hiệu ứng như dữ liệu?

Cùng một nhu cầu có thể được biểu diễn ở nhiều cấp:

| Nhu cầu | Cách phù hợp | Đánh đổi |
|---|---|---|
| Quyết định một deadline | Truyền `Instant now` | Pure, dễ test; caller chịu trách nhiệm đọc thời gian |
| Service có nhiều thao tác thời gian | Tiêm `Clock` | Kiểm soát được; service vẫn đọc clock |
| Lập lịch retry | Port scheduler + `Duration` | Cần quản lý hàng đợi/lịch chạy |
| Quyết định A/B | Truyền `int draw` | Pure; caller sinh số |
| Nhiều lần rút trong workflow | Tiêm `RandomSource` | Test được bằng scripted fake; quản lý state/calls |
| Mô phỏng thuần khiết | `State → (Value, State')` | Tham số trạng thái tường minh; tăng phức tạp |
| Truy vấn dữ liệu | Repository port | Test bằng fake; vẫn cần adapter/integration test |
| Gửi email/thanh toán | Trả `Command` rồi shell thực thi | Core test dễ; shell cần idempotency/error policy |

Không có một cách duy nhất bắt buộc cho mọi hàm. Thường nên:

1. **Đưa giá trị đã được đọc vào core** khi cần tính toán.
2. **Tiêm port vào shell** nếu shell phải thực hiện tác dụng phụ theo nhiều bước.
3. **Dùng command/result có kiểu rõ** để phân biệt quyết định và thực thi.

### 18.1. Tránh một “context” khổng lồ không kiểu

```java
// Phản ví dụ:
// Result run(Map<String,Object> globalContext);
```

Một túi `Object` tùy ý làm người đọc không biết logic phụ thuộc thời gian, RNG, database hay feature flag nào, đồng thời tăng nguy cơ runtime cast và lỗi cấu hình. Các dependency có tên/kiểu rõ hoặc value object chứa input thường dễ kiểm thử hơn.

### 18.2. Tránh tạo quá nhiều abstraction nếu không có điểm biến thiên

Một hàm thuần khiết chỉ cần `Instant now` không phải lúc nào cũng cần thêm `TimeProviderFactory`, `ClockStrategy` và `ClockResolver`. Mức trừu tượng nên phản ánh **nhu cầu thực**, nhất là ranh giới với I/O, chứ không chỉ để mọi class đều có interface.

## 19. Những lỗi kiểm thử thường gặp

| Sai lầm | Vì sao có vấn đề | Cách tốt hơn |
|---|---|---|
| Gọi `LocalDate.now()` trong pure core | Test phụ thuộc đồng hồ/timezone máy | Truyền `Instant` và `ZoneId` hoặc tiêm `Clock` tại shell |
| Dùng `Thread.sleep` cho mọi test deadline | Chậm, flaky và phụ thuộc scheduler | Fixed/controllable clock |
| Dùng `new Random()` trong logic phân nhánh | Test khó quyết định A/B | Truyền giá trị mẫu hoặc random port |
| Test rule bằng một seed và một sequence dài | Phụ thuộc thứ tự lấy mẫu của implementation | Test trực tiếp các giá trị biên |
| Dùng seed cố định sinh token production | Token có thể đoán được | `SecureRandom` và cơ chế bảo mật phù hợp |
| Fake repository chứa dữ liệu khác hợp đồng thật | Unit test xanh nhưng adapter sai | Contract/integration test bổ sung |
| Fake có state mutable bị chia sẻ giữa thread | Test concurrent có race | Fake theo khóa hoặc thread-safe có hợp đồng |
| Test yêu cầu mọi private helper gọi theo một thứ tự | Giòn khi refactor | Chỉ assert tương tác thuộc hợp đồng |
| Nuốt mọi exception thành `Optional.empty()` | Che lỗi I/O thành “không tìm thấy” | Result/error policy rõ |
| Tính cùng một quyết định bằng nhiều lần `now()` | Có thể lệch qua ranh giới ngày/deadline | Chụp instant một lần trong đơn vị nghiệp vụ |
| Nghĩ gateway lỗi chắc chắn chưa nhận request | Timeout có thể xảy ra sau khi remote xử lý | Idempotency, outbox, reconciliation |
| Nghĩ DI làm code pure và thread-safe | Interface không kiểm tra side effects/aliasing | Kiểm soát implementation và state |
| Test phân phối đòi đúng 70/30 trên 100 mẫu | Flaky do biến động ngẫu nhiên | Test rule tất định và kiểm định thống kê riêng |

### 19.1. Test đúng hành vi, không khóa cứng implementation

Nếu hai phiên bản service đều:

- Chọn đúng variant theo giá trị random được tiêm.
- Không gửi khi không đủ điều kiện.
- Gửi đúng command với key ổn định.

thì việc refactor từ một `if` sang `Optional.map/flatMap` hoặc từ lambda sang class **không nên làm test thất bại** chỉ vì thứ tự gọi các pure helper thay đổi.

Ngược lại, việc gửi thông báo **trước khi** kiểm tra đủ điều kiện là thay đổi hành vi quan trọng và phải được test phát hiện.

## 20. Chiến lược kiểm thử theo nhiều lớp

Một hệ thống có thể chia test thành những tầng có mục tiêu rõ:

| Tầng | Đầu vào kiểm soát | Điều kiểm chứng |
|---|---|---|
| Pure core | `Instant`, `ZoneId`, số draw, value object | Deadline, điều kiện, mẫu thông báo, idempotency key |
| Shell/service | Fake repository/clock/random/gateway | Nhánh điều phối, số lần gọi, không I/O khi bỏ qua |
| Adapter contract | Database/HTTP mock server riêng | Mapping, lỗi, timeout, trạng thái trả về |
| Integration | Môi trường cô lập có dịch vụ thật | Transaction, outbox, retry/idempotency |
| Concurrency | Scheduler/test harness kiểm soát được khi có thể | Race, giao dịch đồng thời, snapshot, thứ tự |
| Security/statistics | Test suites và tiêu chí chuyên ngành | Đặc tính của RNG/nguồn bảo mật, phân phối |

### 20.1. Test nhỏ, chạy nhanh nên chiếm số lượng lớn

Khi core là hàm thuần khiết, có thể viết nhiều test dữ liệu biên mà không cần chuẩn bị hạ tầng. Điều này giúp phát hiện lỗi quy tắc sớm và giảm số integration test phải dùng để chứng minh điều vốn có thể kiểm tra bằng input/output.

### 20.2. Property-based testing

Với `expired(now,deadline)`, có thể phát biểu tính chất:

\[
now < deadline \Rightarrow \neg expired(now,deadline).
\]

\[
now \ge deadline \Rightarrow expired(now,deadline).
\]

Với `buildWelcome` có variant 0/1, có thể kiểm tra:

- `recipientId` luôn bằng ID của input hợp lệ.
- `idempotencyKey` chỉ phụ thuộc ID và ngày địa phương.
- Với cùng input và variant, body không đổi.
- Không sinh command khi điều kiện không đạt (nếu API kế hoạch trả Optional).

Test dựa trên tính chất không chỉ so sánh một vài chuỗi cụ thể mà còn kiểm tra **các bất biến quan trọng của mô hình**.

### 20.3. Metamorphic testing

Khi khó xác định output cụ thể cho mọi input, có thể kiểm tra các quan hệ:

- Dịch `now` đi một giờ **mà vẫn ở cùng ngày địa phương** không đổi idempotency key của thông báo trong mô hình ví dụ.
- Đổi variant 0 thành 1 **không đổi recipient/key**, chỉ thay body.
- Chuyển múi giờ của khách hàng có thể đổi local day; test phải phản ánh **hợp đồng**, không mặc định mọi vùng cho cùng ngày.

Những phép thử ấy có giá trị vì chúng kiểm tra **quan hệ giữa các lần chạy**, giúp phát hiện logic vô tình đọc thời gian/random ẩn.

## 21. Một quy trình refactor từ code khó test

Giả sử có một chức năng đang gọi trực tiếp `System.currentTimeMillis`, `Random` và HTTP:

1. **Liệt kê tác dụng phụ**: đồng hồ, RNG, database, HTTP, log, cấu hình. Phân biệt đọc và ghi.
2. **Chọn đơn vị nhất quán**: mỗi request dùng một `Instant`, hay mỗi bước cần thời điểm mới?
3. **Trích pure core**: tạo hàm nhận các giá trị đầu vào, trả `Decision`/`Command`, không đọc môi trường.
4. **Định nghĩa port có tên nghiệp vụ**: `CustomerRepository`, `NotificationGateway`, `RandomSource`; dùng `Clock` có sẵn.
5. **Tiêm dependencies** qua constructor/tham số vào shell; không tự tạo RNG/gateway sâu trong core.
6. **Tạo fake nhỏ**: fixed clock, scripted draw, in-memory repository, recording gateway.
7. **Thử ca biên trước**: trước/đúng/sau deadline, múi giờ, mẫu ranh giới, nguồn rỗng, dữ liệu thiếu.
8. **Thử hợp đồng tương tác**: không gửi khi bỏ qua, số lần gọi, payload/key, lỗi và thứ tự thực sự quan trọng.
9. **Giữ adapter thật ở ranh giới** và bổ sung integration test cho giao thức bên ngoài.
10. **Xem xét retry/idempotency và thread safety** trước khi chạy đồng thời.
11. **Không tối ưu bằng đoán**: sau khi đúng, kiểm tra chi phí cấp phát, hiệu năng I/O hoặc độ phức tạp của các abstraction mới.

Mục tiêu là có thể mô tả một lần xử lý như:

```text
Given (customer, now, draw)
When  pure business rule is evaluated
Then  expected decision is returned

Given (repository fake, fixed clock, scripted RNG, gateway spy)
When  service runs once
Then  expected effects are requested through the ports
```

Đây là cách làm test **có thể đọc như một hợp đồng**, thay vì một tập thủ thuật để may mắn ép chương trình cho ra kết quả mong muốn.

## 22. Bài tập tự kiểm tra

**Câu 1.** Vì sao một hàm gọi `Instant.now()` bên trong có thể trả kết quả khác khi truyền cùng `deadline`? Viết lại chữ ký cho thuần khiết.

**Câu 2.** Phân biệt `Clock.fixed` và `Clock.offset`. Nếu `Clock.offset` bọc một đồng hồ đang chạy, nó có tự tạo đồng hồ cố định không?

**Câu 3.** Một business rule yêu cầu “hết hạn **từ đúng deadline**”. Nên dùng `now.isAfter(deadline)` hay `!now.isBefore(deadline)`? Nêu ba ca biên nên test.

**Câu 4.** Vì sao `LocalDate.now()` có thể làm test khác nhau giữa máy chạy UTC và máy có múi giờ `Asia/Ho_Chi_Minh`?

**Câu 5.** Viết hàm thuần khiết nhận `Instant` và `ZoneId` rồi trả `LocalDate`. Với instant `2026-12-01T17:30:00Z`, ngày ở Việt Nam là gì?

**Câu 6.** Tại sao không nên dùng `Thread.sleep(1000)` để kiểm thử deadline trong unit test? Cách thay thế là gì?

**Câu 7.** Giải thích vì sao `new Random(42L)` có thể giúp tái hiện một chuỗi tuần tự nhưng không tự bảo đảm mỗi phần tử nhận cùng mẫu khi xử lý song song.

**Câu 8.** Viết interface `RandomSource` với `nextInt(int bound)`. Một scripted fake cần kiểm tra những điều kiện nào?

**Câu 9.** So sánh hai cách xử lý randomness: truyền `int draw` vào pure function và truyền `RandomSource` vào shell.

**Câu 10.** Trong mô hình `State → (Value,State')`, vì sao gọi lại từ cùng `State` sẽ trả cùng giá trị, và muốn mẫu tiếp theo phải làm gì?

**Câu 11.** Một ứng dụng dùng `new Random(123L)` để sinh token reset mật khẩu. Lỗi là gì và nên dùng nguồn nào?

**Câu 12.** Phân biệt unit test với fake repository và integration test dùng adapter database thật. Cái nào kiểm tra transaction/isolation?

**Câu 13.** Core trả một `Notification` có `idempotencyKey` tính từ ID và ngày địa phương. Điều này có bảo đảm không gửi thông báo trùng khi hai request chạy đồng thời không?

**Câu 14.** Trong `deliverWelcome` ở phần 11, vì sao chỉ gọi random sau khi `eligible` trả true? Điều gì cần kiểm tra trong test của người dùng không đủ điều kiện?

**Câu 15.** Một gateway ném timeout sau khi phía nhận đã xử lý thông báo. Có thể suy ra rằng thông báo chưa được gửi không? Vì sao?

**Câu 16.** Vì sao `Optional.empty()` không phù hợp nếu người gọi phải phân biệt “không tìm thấy bản ghi” với “database timeout”?

**Câu 17.** Một fake `RandomSource` tăng biến `current++` và được chia sẻ cho hai thread. Việc dùng interface có giúp nó thread-safe không? Nêu cách cải thiện.

**Câu 18.** Cho luật `draw < 70 ? A : B` trên miền `[0,99]`. Nêu ít nhất sáu giá trị test hữu ích và kết quả tương ứng.

**Câu 19.** Khi nào unit test nên kiểm tra chính xác số lần gọi và thứ tự gọi của port? Khi nào những assertion ấy lại làm test giòn?

**Câu 20.** Hãy thiết kế hai tầng kiểm thử cho một tính năng gửi ưu đãi: tầng pure core kiểm tra điều gì, tầng shell với fake kiểm tra điều gì?

<details>
<summary>Đáp án gợi ý</summary>

1. Vì đồng hồ thực là đầu vào ẩn thay đổi theo thời điểm gọi. Viết `expired(Instant now, Instant deadline)` để kết quả phụ thuộc dữ liệu tường minh.
2. `Clock.fixed` luôn trả cùng instant. `Clock.offset` dịch instant của clock được bọc; nếu clock gốc chạy, clock offset cũng chạy.
3. Dùng `!now.isBefore(deadline)`. Thử `deadline.minusNanos(1)`, đúng `deadline`, `deadline.plusNanos(1)`.
4. Cùng thời điểm UTC có thể rơi vào hai ngày địa phương khác nhau. Dùng `Instant` cùng `ZoneId` nghiệp vụ thay vì timezone mặc định của máy.
5. `instant.atZone(zone).toLocalDate()`. Ở `Asia/Ho_Chi_Minh` là ngày `2026-12-02`.
6. Sleep phụ thuộc scheduler, chậm và có thể flaky. Dùng `Clock.fixed`/giá trị `Instant` hoặc scheduler giả có thể điều khiển.
7. RNG có trạng thái; thứ tự mỗi worker tiêu thụ mẫu có thể phụ thuộc lịch chạy. Cần quy tắc cấp seed/state theo công việc nếu yêu cầu kết quả độc lập thứ tự.
8. `interface RandomSource { int nextInt(int bound); }`. Fake cần từ chối bound không dương, giá trị ngoài `[0,bound)`, và số lần lấy vượt script.
9. Truyền `draw` giúp core thuần khiết, test trực tiếp luật. Tiêm `RandomSource` giúp shell chủ động lấy mẫu tại ranh giới và kiểm tra tương tác.
10. Vì PRNG theo mô hình trạng thái là hàm tất định. Muốn mẫu tiếp theo, gọi với `nextState` được trả về từ lần trước.
11. `Random` với seed biết trước làm token dễ dự đoán; dùng `SecureRandom` hoặc nguồn bảo mật được thiết kế phù hợp.
12. Fake unit test kiểm tra điều phối/logic; transaction/isolation cần kiểm tra qua adapter/integration test với hệ thống hỗ trợ hành vi tương ứng.
13. Không. Key được tạo ổn định nhưng phải có unique constraint/outbox/gateway enforcement hoặc giao thức idempotency để ngăn gửi trùng.
14. Tránh tiêu thụ random không cần thiết và giữ thứ tự side effect rõ. Test phải khẳng định `nextInt` không được gọi, gateway không được gọi.
15. Không. Timeout có thể xảy ra sau khi remote đã thực thi. Cần idempotency, reconciliation và chính sách retry phù hợp.
16. Empty không mang nguyên nhân; cần kiểu lỗi có nhãn, `Result/Either` hoặc ngoại lệ được quản lý để phân biệt.
17. Không. `current++` có race. Dùng fake không chia sẻ, fake theo khóa, hoặc một implementation đồng bộ/atomic có hợp đồng phù hợp.
18. Ví dụ `0 → A`, `1 → A`, `69 → A`, `70 → B`, `99 → B`, `100 → lỗi`, `-1 → lỗi`.
19. Khi tương tác là hợp đồng: “không gửi khi thiếu dữ liệu”, “đọc trước gửi”, “gửi một lần trong invocation”. Không nên khóa cứng thứ tự helper nội bộ không quan sát hoặc tên implementation.
20. Pure core: kiểm tra ngày/múi giờ/biên, variant, body, key theo giá trị đầu vào. Shell: kiểm tra lookup, thời điểm đọc, random chỉ khi cần, gateway nhận đúng command, lỗi được xử lý theo hợp đồng.

</details>

## Ghi nhớ

- **Thời gian, randomness và I/O là các nguồn phụ thuộc ngoài**. Nếu chúng bị đọc ẩn trong logic nghiệp vụ, bài kiểm thử có thể phụ thuộc môi trường và khó tái lập.
- **Functional core / imperative shell** tách **lấy giá trị từ thế giới** khỏi **quyết định dựa trên giá trị** và **thực thi tác dụng phụ**.
- Dùng **`Clock`** tại shell và **`Instant`/`ZoneId`** trong pure core. Kiểm thử bằng `Clock.fixed` và các mốc biên thay vì `Thread.sleep`.
- Với random, tách **nguồn sinh mẫu** khỏi **quy tắc sử dụng mẫu**. Seed hỗ trợ tái lập tuần tự; scripted fake giúp kiểm tra chính xác nhánh và số lần rút.
- **Random kiểm thử không thay thế SecureRandom production** cho bí mật bảo mật, và seed cố định không tự giải quyết tính tái lập trong parallel execution.
- Biểu diễn I/O qua **port** có tên/kiểu rõ; fake/spy giúp kiểm tra điều phối, còn adapter/integration test xác minh giao thức thật.
- **Idempotency key là dữ liệu ổn định**, không tự bảo đảm exactly-once. Retry, timeout, transaction và concurrent calls vẫn cần cơ chế kỹ thuật riêng.
- **Kiểm thử hành vi theo hợp đồng**: đúng giá trị, đúng thời điểm/miền, đúng nhánh, đúng số lần tác dụng phụ quan trọng và đúng chính sách lỗi; tránh ràng buộc test vào chi tiết implementation không liên quan.
