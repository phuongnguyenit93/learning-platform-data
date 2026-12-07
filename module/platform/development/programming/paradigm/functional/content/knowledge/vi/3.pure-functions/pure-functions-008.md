# Tác dụng phụ khi đọc dữ liệu thay đổi và tính không ổn định của môi trường

Một phương thức không ghi tệp, không gọi API cập nhật và không thay đổi biến nào **vẫn có thể không thuần khiết**. Chỉ cần nó đọc thời gian hiện tại, cấu hình đang được tải lại, số dư trong database, biến toàn cục bị sửa ở luồng khác hoặc một đối tượng mutable bên ngoài, **cùng đối số tường minh có thể cho kết quả khác nhau**. Đây là dạng phụ thuộc môi trường dễ bị bỏ sót: thao tác chỉ **đọc** nhưng kết quả quan sát được lại phụ thuộc một thế giới có thể thay đổi.

Trong **Functional Programming**, cách suy luận về một hàm không chỉ dựa trên việc nó “có ghi dữ liệu hay không”, mà còn dựa trên việc **tất cả thông tin quyết định kết quả có hiện diện trong đầu vào hay không**. Khi một phép tính nhận những **giá trị bất biến** và không bí mật đọc trạng thái ngoài, ta có thể dự đoán kết quả, kiểm thử độc lập, cache hợp lệ và hợp thành an toàn hơn.

Bài học thuộc chương **Tính thuần khiết** của module **FUNCTIONAL_PROGRAMMING**. Trọng tâm là **tác dụng phụ khi đọc dữ liệu thay đổi và tính không ổn định của môi trường**: giải thích điểm khác biệt giữa *read-only* và *pure*, nhận diện các đầu vào ẩn, thiết kế snapshot bất biến tại ranh giới I/O, hiểu tác động của concurrency, lazy evaluation, caching và kiểm thử. Ta cũng thấy sự liên hệ với dữ liệu bất biến, hàm bậc cao và việc giữ các tác dụng phụ ở *imperative shell* thay vì để chúng lan khắp logic nghiệp vụ.

Ví dụ dùng **Java 8 trở lên**, trừ nơi ghi rõ. Một chương trình chạy độc lập được trình bày ở phần 8; những đoạn có chú thích “phản ví dụ” dùng để phân tích sai lầm, không phải kiến nghị triển khai.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao **đọc một trạng thái có thể đổi** cũng làm một phép tính mất tính thuần khiết, dù phép đọc không sửa trạng thái đó.
2. Phân biệt **không có write**, **deterministic trong một hoàn cảnh**, **pure function** và **referential transparency**.
3. Nhận diện đầu vào ẩn: thời gian, random, cấu hình, biến static, locale, timezone, file, database, mạng và bộ nhớ chia sẻ.
4. Đưa dữ liệu môi trường thành **tham số rõ ràng**, **value object bất biến** hoặc **snapshot nhất quán** được tạo ở ranh giới.
5. Hiểu khác biệt giữa **atomic/volatile visibility** với **tính nhất quán của nhiều trường/nguồn dữ liệu**.
6. Nhận biết lỗi **time-of-check/time-of-use (TOCTOU)**, stale data, đọc lặp không nhất quán và thay đổi ngữ nghĩa khi đánh giá lazy.
7. Biết khi nào memoization/cache là hợp lệ, và vì sao cache một hàm có đầu vào ẩn dễ trả kết quả cũ.
8. Viết kiểm thử xác định cho logic nghiệp vụ bằng `Clock.fixed`, dữ liệu giả lập và một snapshot được kiểm soát.
9. Cân bằng nhu cầu **dữ liệu mới nhất** với nhu cầu **một phép tính nhất quán trên một phiên bản**.

## 1. Tác dụng phụ không chỉ là “ghi” dữ liệu

Khi nói “tác dụng phụ”, người học thường nghĩ đến:

- Ghi file hoặc database.
- Gửi HTTP request.
- Gửi email, ghi log.
- Sửa biến toàn cục hoặc thay đổi đối tượng truyền vào.

Các thao tác đó dễ nhận ra vì chúng **tạo thay đổi có thể quan sát** ở bên ngoài. Nhưng để một biểu thức được suy luận như **hàm thuần khiết**, ta còn cần bảo đảm phép tính **không phụ thuộc vào các thay đổi ngoài danh sách đối số**.

Ví dụ:

```java
static boolean expired(java.time.Instant deadline) {
    return !java.time.Instant.now().isBefore(deadline);
}
```

Phương thức `expired` không ghi gì. Nhưng với cùng `deadline`, trước thời hạn nó trả `false`; tới đúng thời hạn nó trả `true`. Vì thế không thể xem nó như một ánh xạ ổn định:

\[
f:\mathrm{Deadline}\rightarrow\mathrm{Boolean}.
\]

Về bản chất nó còn cần biết **thời gian hiện tại**:

\[
f:\bigl(\mathrm{Deadline},\mathrm{Now}\bigr)
\rightarrow\mathrm{Boolean}.
\]

Phiên bản thuần khiết hơn:

```java
static boolean expired(
        java.time.Instant deadline,
        java.time.Instant now
) {
    return !now.isBefore(deadline);
}
```

Cùng `deadline` và `now` sẽ cho cùng giá trị; đồng hồ thật không còn là đầu vào ẩn của **hàm tính toán**. Việc đọc đồng hồ vẫn phải diễn ra, nhưng có thể đặt tại ranh giới:

```java
java.time.Instant now = clock.instant();
boolean shouldExpire = expired(deadline, now);
```

Trong đó `clock` là nguồn thời gian do tầng điều phối cung cấp.

### 1.1. Phân biệt “hiệu ứng đọc” với “tác dụng phụ ghi”

Một phép đọc cấu hình có thể không **gây** ra thay đổi bên ngoài, nhưng vẫn **quan sát môi trường thay đổi**. Trong lập trình hàm, đây thường được xem là một **phụ thuộc hiệu ứng** (*effectful dependency*) vì giá trị trả về không xác định hoàn toàn từ đầu vào được ghi trên chữ ký.

Vì vậy câu “hàm này không có side effect vì chỉ SELECT database” **chưa đủ** để kết luận nó là pure. Một SELECT có thể phản ánh bản ghi mới, isolation level, quyền truy cập, timeout hoặc lỗi kết nối.

### 1.2. Chỉ tiêu chí “có cùng output trong các lần test” cũng chưa đủ

Một hàm đọc một biến global **tình cờ chưa bao giờ đổi trong bộ test** có thể cho cùng kết quả ở mọi lần gọi. Điều đó không làm biến global trở thành **đối số tường minh**. Phép chứng minh purity đòi xem **các đường phụ thuộc**, không chỉ các lần chạy đã quan sát.

## 2. Pure function, deterministic và referential transparency

Để suy luận chính xác, nên phân biệt ba khái niệm gần nhau:

**Deterministic:** với một trạng thái đầu vào đủ xác định và mô hình thực thi cố định, cùng đầu vào cho cùng kết quả.

**Pure function:** đầu ra của phép tính được xác định bởi **các đối số của nó**, và phép tính không tạo ra những tác dụng phụ có thể quan sát từ bên ngoài.

**Referential transparency:** một biểu thức có thể được **thay thế bằng giá trị của chính nó** mà không làm thay đổi hành vi có thể quan sát của chương trình trong ngữ cảnh phù hợp.

Trong phạm vi bài này, pure function và referential transparency là hai cách diễn đạt quan hệ gần gũi: việc thay lời gọi bằng kết quả chỉ hợp lệ khi giá trị không phụ thuộc trạng thái ẩn và lời gọi không gây hiệu ứng quan sát được.

### 2.1. Ví dụ về thay thế biểu thức

```java
static int square(int x) {
    return x * x;
}
```

Trong miền số `int` của Java, `square(3)` luôn trả `9` và không thay đổi trạng thái ngoài. Có thể thay:

```java
int a = square(3) + square(3);
```

bằng:

```java
int a = 9 + 9;
```

mà không đổi hành vi. Trái lại:

```java
static int next() {
    return sharedCounter.incrementAndGet();
}
```

Phương thức này không thể thay hai lời gọi bằng cùng một giá trị. `sharedCounter` là biến ngoài được giả định trong ví dụ; mỗi lời gọi vừa **trả giá trị khác**, vừa **sửa trạng thái**.

### 2.2. Đọc trạng thái mutable: vấn đề kín đáo hơn

```java
static volatile int currentRate = 10;

static int discountPercent() {
    return currentRate; // Chỉ đọc.
}
```

Gọi `discountPercent()` hôm nay trả `10`; sau khi bộ phận quản trị cập nhật `currentRate`, nó có thể trả `15`. **Không có write bên trong hàm** nhưng cũng không thể thay mọi lời gọi bằng giá trị `10`.

**Kết luận:** “Không sửa dữ liệu” là một điều kiện hữu ích, nhưng **không đủ** để gọi một phép tính là thuần khiết.

### 2.3. Kiểu `final` và purity khác nhau

`final` trong Java ngăn **gán lại biến/trường được khai báo** theo quy tắc của ngôn ngữ. Nó **không tự làm đối tượng được tham chiếu trở thành bất biến**:

```java
final java.util.List<Integer> numbers =
        new java.util.ArrayList<>();

numbers.add(1); // Hợp lệ; đối tượng List vẫn mutable.
```

Một hàm nhận `final List<Integer>` nhưng đọc nội dung bị sửa ở bên ngoài vẫn có thể cho kết quả khác với cùng **tham chiếu** đầu vào.

## 3. Bản đồ những đầu vào ẩn thường gặp

Một số phụ thuộc có thể nằm sâu trong thư viện hoặc helper mà người gọi không nhìn thấy:

| Nguồn môi trường | Ví dụ | Vì sao kết quả có thể thay đổi? | Cách kiểm soát |
|---|---|---|---|
| Đồng hồ lịch | `Instant.now()`, `LocalDate.now()` | Thời điểm gọi khác nhau | Truyền `Instant`, tiêm `Clock` ở shell |
| Ngẫu nhiên | `Math.random()`, `Random.nextInt()` | Trạng thái RNG thay đổi | Truyền mẫu/seed/state hoặc random port |
| Biến static mutable | `currentTaxRate`, feature flag | Luồng khác/administration cập nhật | Snapshot và tham số tường minh |
| Đối tượng mutable | `Map`, `List`, object có setter | Nội dung đổi dù tham chiếu không đổi | Value object bất biến, defensive copy |
| Cấu hình chạy | System property, config service | Reload/deploy/runtime override | Đọc một lần ở boundary, tạo `ConfigSnapshot` |
| Múi giờ và locale mặc định | `ZoneId.systemDefault()`, `Locale.getDefault()` | Môi trường JVM/máy thay đổi | Truyền `ZoneId`/`Locale` rõ ràng |
| File và thư mục | `Files.readString`/đọc dòng | File thay đổi, bị xóa, quyền đổi | I/O port, snapshot/nội dung đã đọc |
| Database | SELECT, repository query | Transaction khác cập nhật bản ghi | Read model có phiên bản/transaction phù hợp |
| API ngoài | HTTP GET, DNS, remote feature flag | Dữ liệu, độ trễ và lỗi mạng | Port và kết quả đọc tại ranh giới |
| Thread-local/session | User context, request locale | Thay theo thread/request | Đưa thông tin cần thiết vào request value |
| Collection concurrent | Map/queue thay đổi khi đọc | Iterator/quan sát không nhất thiết snapshot | Giao thức nhất quán/phiên bản |

Không có nghĩa mọi API trong bảng đều “bị cấm” khi viết phần mềm. Chúng là **những điểm cần đặt đúng chỗ** trong kiến trúc, kiểm thử và xử lý lỗi.

### 3.1. Đọc cùng một tên biến không đồng nghĩa đọc cùng một giá trị

```text
Thời điểm t1: liveConfig.rate = 10
                 |
                 +-- calculation A đọc 10

Thời điểm t2: admin reload config, rate = 15
                 |
                 +-- calculation A đọc lại 15
```

Nếu cùng một request đọc config nhiều lần, nó có thể trộn **hai phiên bản** trong một quyết định. Đó là vấn đề **tính nhất quán theo thời điểm**, không chỉ là vấn đề đơn lẻ “hàm không pure”.

## 4. “Read-only” với tham chiếu mutable không giống immutable input

Giả sử một hàm tính số mặt hàng:

```java
static int countItems(java.util.List<String> items) {
    return items.size();
}
```

Phương thức không sửa danh sách. Nhưng:

```java
java.util.List<String> cart =
        new java.util.ArrayList<>();

cart.add("book");
System.out.println(countItems(cart)); // 1

cart.add("pen");
System.out.println(countItems(cart)); // 2
```

Tham số `cart` là **cùng một object reference** trong hai lời gọi, nhưng giá trị được tham chiếu đã thay đổi. Nếu quy ước chương trình coi đầu vào là **giá trị nội dung của danh sách tại lúc gọi** thì hàm tính toán có thể được hiểu là thuần theo **snapshot giá trị** đó; tuy nhiên **API đang nhận một tham chiếu mutable**, nên không thể suy ra snapshot ổn định hoặc an toàn trong môi trường concurrent.

### 4.1. Bất biến của reference, bất biến nông và bất biến sâu

- **Reference final:** không gán lại biến, nhưng đối tượng bên trong có thể đổi.
- **Unmodifiable view:** không sửa được qua view đó, nhưng nguồn đứng sau vẫn có thể thay đổi.
- **Shallow copy:** sao chép cấu trúc container, không sao chép sâu các phần tử mutable.
- **Immutable value object:** dữ liệu quan trọng không thể thay đổi sau khi tạo; các thành phần tham chiếu cũng cần hợp đồng bất biến thích hợp.
- **Deep snapshot:** chụp cả trạng thái cần thiết của các đối tượng con ở mức sâu phù hợp.

Ví dụ:

```java
java.util.List<String> source =
        new java.util.ArrayList<>();
source.add("A");

java.util.List<String> view =
        java.util.Collections.unmodifiableList(source);

java.util.List<String> copy =
        java.util.Collections.unmodifiableList(
                new java.util.ArrayList<>(source)
        );

source.add("B");

System.out.println(view.size()); // 2: view thấy nguồn đổi.
System.out.println(copy.size()); // 1: cấu trúc đã được copy.
```

`String` ở đây bất biến, vì vậy bản sao cấu trúc đủ cho ví dụ. Với `List<MutableOrder>`, việc copy danh sách **vẫn dùng chung các `MutableOrder`**; phải copy trường cần thiết hoặc đưa vào một `OrderSnapshot` bất biến.

### 4.2. Sao chép giữa lúc có ghi đồng thời cũng cần hợp đồng

`new ArrayList<>(source)` **không tự tạo snapshot nguyên tử** nếu luồng khác sửa `source` đồng thời mà không có đồng bộ phù hợp. Ta cần snapshot/lock, phiên bản dữ liệu hoặc nguồn đã bất biến **trước khi copy**. Việc tạo thêm container không chữa được race đã xảy ra trong giai đoạn thu thập input.

### 4.3. Bất biến giúp suy luận chứ không chỉ giúp tránh setter

Khi một `PricingRules` là value object bất biến, các phần khác của hệ thống có thể chia sẻ nó mà không sợ ai đó thay đổi quy tắc **ở giữa phép tính**. Một request khác có thể dùng **phiên bản cấu hình mới** mà không ảnh hưởng request đã giữ snapshot cũ.

## 5. Đọc cấu hình thay đổi: ví dụ rò rỉ đầu vào ẩn

Giả sử phí dịch vụ phụ thuộc tỷ lệ và ngưỡng miễn phí, cả hai có thể được cập nhật khi ứng dụng chạy.

```java
// Phản ví dụ: mỗi getter đọc trạng thái global có thể đổi.
static int basisPoints = 500;
static long freeThresholdCents = 100_000L;

static long feeCents(long subtotalCents) {
    if (subtotalCents >= freeThresholdCents) {
        return 0L;
    }
    return Math.multiplyExact(
            subtotalCents, (long) basisPoints
    ) / 10_000L;
}
```

Với cùng subtotal, kết quả có thể khác sau khi tỷ lệ hoặc ngưỡng được cập nhật. Tệ hơn, nếu hai trường được cập nhật không đồng thời, một lần tính có thể nhìn thấy **ngưỡng mới nhưng tỷ lệ cũ**.

### 5.1. Tách input config khỏi thuật toán

```java
final class FeeRules {
    final int basisPoints;
    final long freeThresholdCents;

    FeeRules(int bps, long threshold) {
        if (bps < 0 || bps > 10_000 || threshold < 0) {
            throw new IllegalArgumentException("Invalid fee rules");
        }
        this.basisPoints = bps;
        this.freeThresholdCents = threshold;
    }
}

static long feeCents(long subtotal, FeeRules rules) {
    if (subtotal < 0) {
        throw new IllegalArgumentException("Invalid subtotal");
    }
    if (subtotal >= rules.freeThresholdCents) {
        return 0L;
    }
    return Math.multiplyExact(
            subtotal, (long) rules.basisPoints
    ) / 10_000L;
}
```

Nếu `rules` được tạo một lần và **không thể sửa**, thì `feeCents` có đầu vào đủ rõ để tính phí; nó không đọc các biến global như trước.

### 5.2. Ai chịu trách nhiệm lấy `FeeRules`?

Tầng điều phối (*imperative shell*) có thể:

```java
FeeRules snapshot = configProvider.currentRules();
long fee = feeCents(subtotal, snapshot);
```

Trong đó `configProvider` là nguồn cấu hình môi trường giả định. **Lời gọi `currentRules()` vẫn là phép đọc phụ thuộc môi trường**; ta chỉ **đưa nó ra ngoài lõi tính toán**.

### 5.3. Cấu hình dùng chung và cấu hình theo request

Với một hệ thống có nhiều tenant, cùng thời điểm có thể cần:

- Mỗi request sử dụng **cấu hình được chọn cho tenant tương ứng**.
- Toàn bộ phép tính trong request sử dụng **một phiên bản**.
- Request mới được phép thấy phiên bản mới hơn.

Chụp giá trị một lần ở ranh giới giúp thiết kế một **đơn vị nhất quán**. Nó không thay thế kiểm tra quyền truy cập hoặc bảo đảm mọi giao dịch đồng thời đều chọn đúng phiên bản nếu quy trình đọc nguồn chưa được định nghĩa.

## 6. Functional core và imperative shell

Một cách tổ chức giúp ranh giới tác dụng phụ rõ ràng:

```text
             INPUT TỪ MÔI TRƯỜNG
         (clock, config, DB, request)
                       |
                       v
                IMPERATIVE SHELL
          đọc/đồng bộ/chụp snapshot
                       |
           +-----------+-----------+
           | Giá trị bất biến       |
           | now, rules, order      |
           +-----------+-----------+
                       |
                       v
                 FUNCTIONAL CORE
            calculate(order, rules, now)
                       |
                       v
               Quote / Decision
                       |
                       v
                IMPERATIVE SHELL
          lưu kết quả, gửi thông báo
```

**Functional core** nhận dữ liệu đã được xác định, trả giá trị không phụ thuộc đồng hồ, biến global hoặc dịch vụ I/O ẩn. **Imperative shell** quyết định **khi nào đọc**, **đọc bản ghi nào**, **quản lý lỗi I/O thế nào**, và **khi nào công bố kết quả**.

### 6.1. Có thể tiêm Clock thay vì truyền Instant không?

Có:

```java
final class ExpirationService {
    private final java.time.Clock clock;

    ExpirationService(java.time.Clock clock) {
        this.clock = java.util.Objects.requireNonNull(clock);
    }

    boolean expired(java.time.Instant deadline) {
        return !clock.instant().isBefore(deadline);
    }
}
```

Service trên **dễ kiểm thử** vì dùng `Clock.fixed`, nhưng vẫn đọc nguồn thời gian trong method; bản thân `expired(deadline)` **chưa phải pure function** theo `deadline` đơn lẻ.

Nếu muốn lõi thuần khiết, nên truyền trực tiếp `Instant now` vào hàm quyết định. **Dependency injection kiểm soát hiệu ứng**, không tự biến hiệu ứng thành một giá trị thuần khiết.

### 6.2. Không đọc đồng hồ nhiều lần trong cùng một quyết định

```java
// Phản ví dụ: hai phép kiểm tra đọc clock ở hai thời điểm.
boolean eligible = !clock.instant().isAfter(offerEndsAt);
boolean active = !clock.instant().isBefore(offerStartsAt);
```

Nếu request kéo dài qua ranh giới thời gian, hai biểu thức có thể dùng **hai thời điểm khác nhau**. Khi nghiệp vụ yêu cầu một thời điểm logic, chụp một lần:

```java
java.time.Instant now = clock.instant();

boolean eligible = !now.isAfter(offerEndsAt);
boolean active = !now.isBefore(offerStartsAt);
```

Chính sách của ứng dụng quyết định sử dụng **một mốc cho request** hay **mốc mới cho từng giai đoạn**. Quan trọng là có **quyết định tường minh** thay vì ngẫu nhiên phụ thuộc tốc độ thực thi.

## 7. Tính mới nhất và tính nhất quán là hai mục tiêu khác nhau

Giả sử đang tính đơn hàng thì cấu hình vừa được cập nhật.

```text
t0  Request bắt đầu, rules phiên bản 12
t1  Đọc tỷ lệ từ phiên bản 12
t2  Quản trị cập nhật rules phiên bản 13
t3  Đọc ngưỡng miễn phí từ phiên bản 13
t4  Tính ra kết quả trộn hai phiên bản
```

Đọc lại ở `t3` có thể cho dữ liệu **mới hơn**, nhưng không nhất thiết là dữ liệu **nhất quán hơn** cho phép tính.

### 7.1. Chính sách snapshot theo request

```text
t0  Request đọc RulesSnapshot(version=12)
t1  Tính điều kiện A với snapshot 12
t2  Quản trị công bố snapshot 13
t3  Tính điều kiện B với snapshot 12
t4  Hoàn tất quyết định cho request này
t5  Request mới đọc snapshot 13
```

Trong ví dụ, phép tính ở request đầu tiên **ổn định theo snapshot 12**, trong khi request sau có thể nhìn thấy bản cập nhật. Đây là một sự lựa chọn thiết kế.

### 7.2. Snapshot không phải lúc nào cũng phù hợp

Không nên chụp trạng thái một lần rồi dùng mãi nếu nghiệp vụ đòi kiểm tra **quyền truy cập hoặc tình trạng mới nhất ngay trước khi commit**. Ví dụ:

- Giỏ hàng đọc giá lúc xem có thể khác giá xác nhận khi thanh toán.
- Kiểm tra giới hạn chuyển tiền phải được thực thi với cơ chế transaction/atomic update, không chỉ dựa vào snapshot cũ.
- Kiểm tra quyền truy cập từ đầu request có thể cần **revalidate** trước thao tác nhạy cảm nếu chính sách cho phép thu hồi tức thời.

Một lõi tính toán thuần khiết **không thay thế** cơ chế nhất quán của database hoặc giao thức cập nhật cạnh tranh.

## 8. Chương trình Java 8 độc lập: snapshot và tính giá thuần khiết

Ví dụ sau kết hợp:

1. `PricingRules` bất biến, có **version**.
2. `Order` bất biến, có subtotal không âm.
3. `price(order, rules, now)` là **hàm tính toán thuần khiết theo đối số**.
4. `LivePricingConfig` công bố snapshot hiện tại bằng `AtomicReference`.
5. `CheckoutService` đọc **rules và time một lần** ở ranh giới, rồi gọi pure core.
6. Kiểm thử thay đổi cấu hình giữa các lần gọi mà không cần dùng mạng, sleep hoặc thread thật.

Đặt toàn bộ mã vào **`PureReadBoundaryDemo.java`**, dùng **Java 8 trở lên**:

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.Objects;
import java.util.concurrent.atomic.AtomicReference;

public final class PureReadBoundaryDemo {
    private PureReadBoundaryDemo() {}

    static final class Order {
        private final long subtotalCents;

        Order(long subtotalCents) {
            if (subtotalCents < 0L) {
                throw new IllegalArgumentException("subtotal < 0");
            }
            this.subtotalCents = subtotalCents;
        }

        long subtotalCents() {
            return subtotalCents;
        }
    }

    static final class PricingRules {
        private final long version;
        private final int basisPoints;
        private final long minimumSubtotalCents;
        private final long maximumDiscountCents;
        private final Instant expiresAt;

        PricingRules(
                long version,
                int basisPoints,
                long minimumSubtotalCents,
                long maximumDiscountCents,
                Instant expiresAt
        ) {
            if (version < 0L
                    || basisPoints < 0 || basisPoints > 10_000
                    || minimumSubtotalCents < 0L
                    || maximumDiscountCents < 0L) {
                throw new IllegalArgumentException(
                        "Invalid pricing rules"
                );
            }
            this.version = version;
            this.basisPoints = basisPoints;
            this.minimumSubtotalCents = minimumSubtotalCents;
            this.maximumDiscountCents = maximumDiscountCents;
            this.expiresAt = Objects.requireNonNull(
                    expiresAt, "expiresAt"
            );
        }

        long version() { return version; }
        int basisPoints() { return basisPoints; }
        long minimumSubtotalCents() {
            return minimumSubtotalCents;
        }
        long maximumDiscountCents() {
            return maximumDiscountCents;
        }
        Instant expiresAt() { return expiresAt; }
    }

    static final class Quote {
        private final long rulesVersion;
        private final long discountCents;
        private final long amountDueCents;

        Quote(long rulesVersion,
              long discountCents,
              long amountDueCents) {
            this.rulesVersion = rulesVersion;
            this.discountCents = discountCents;
            this.amountDueCents = amountDueCents;
        }

        long rulesVersion() { return rulesVersion; }
        long discountCents() { return discountCents; }
        long amountDueCents() { return amountDueCents; }
    }

    // Pure core: không đọc clock hoặc cấu hình global.
    static Quote price(
            Order order, PricingRules rules, Instant now
    ) {
        Objects.requireNonNull(order, "order");
        Objects.requireNonNull(rules, "rules");
        Objects.requireNonNull(now, "now");

        long subtotal = order.subtotalCents();
        boolean eligible =
                !now.isAfter(rules.expiresAt())
                && subtotal >= rules.minimumSubtotalCents();

        long discount = 0L;
        if (eligible) {
            long raw = Math.multiplyExact(
                    subtotal, (long) rules.basisPoints()
            ) / 10_000L;
            discount = Math.min(
                    raw, rules.maximumDiscountCents()
            );
            discount = Math.min(discount, subtotal);
        }

        long due = Math.subtractExact(subtotal, discount);
        return new Quote(rules.version(), discount, due);
    }

    static final class LivePricingConfig {
        private final AtomicReference<PricingRules> current;

        LivePricingConfig(PricingRules initial) {
            current = new AtomicReference<>(
                    Objects.requireNonNull(initial)
            );
        }

        PricingRules snapshot() {
            return current.get(); // Đọc môi trường tại boundary.
        }

        void publish(PricingRules next) {
            current.set(Objects.requireNonNull(next));
        }
    }

    static final class CheckoutService {
        private final LivePricingConfig config;
        private final Clock clock;

        CheckoutService(
                LivePricingConfig config, Clock clock
        ) {
            this.config = Objects.requireNonNull(config);
            this.clock = Objects.requireNonNull(clock);
        }

        Quote quote(Order order) {
            PricingRules rules = config.snapshot();
            Instant now = clock.instant();
            return price(order, rules, now);
        }
    }

    static void check(boolean condition, String description) {
        if (!condition) {
            throw new AssertionError(description);
        }
    }

    public static void main(String[] args) {
        Instant at = Instant.parse("2026-12-01T09:00:00Z");
        Instant ends = Instant.parse("2026-12-31T23:59:59Z");
        Clock fixed = Clock.fixed(at, ZoneOffset.UTC);

        PricingRules v1 = new PricingRules(
                1L, 1_000, 10_000L, 5_000L, ends
        );
        PricingRules v2 = new PricingRules(
                2L, 2_000, 10_000L, 5_000L, ends
        );
        LivePricingConfig live = new LivePricingConfig(v1);
        CheckoutService service = new CheckoutService(live, fixed);
        Order order = new Order(20_000L);

        Quote first = service.quote(order);
        check(first.rulesVersion() == 1L, "Expected v1");
        check(first.discountCents() == 2_000L, "v1 discount");
        check(first.amountDueCents() == 18_000L, "v1 due");

        // Config được công bố lại giữa hai lần gọi service.
        live.publish(v2);
        Quote second = service.quote(order);
        check(second.rulesVersion() == 2L, "Expected v2");
        check(second.discountCents() == 4_000L, "v2 discount");
        check(second.amountDueCents() == 16_000L, "v2 due");

        // Cùng các GIÁ TRỊ đầu vào => pure core cho cùng kết quả.
        Quote repeatV1 = price(order, v1, at);
        check(repeatV1.discountCents() == first.discountCents(),
                "Pure computation should stay stable");
        check(repeatV1.amountDueCents()
                == first.amountDueCents(), "Stable due");

        // Hết hạn sau đúng thời điểm expiresAt.
        Quote expired = price(
                order, v2, ends.plusNanos(1)
        );
        check(expired.discountCents() == 0L,
                "Offer must expire");

        // Dưới ngưỡng giảm giá.
        Quote small = price(new Order(5_000L), v2, at);
        check(small.amountDueCents() == 5_000L,
                "Below threshold");

        System.out.println("Pure read boundary checks passed");
    }
}
```

### 8.1. Chỗ nào còn có hiệu ứng?

- `LivePricingConfig.snapshot()` đọc một tham chiếu cấu hình **có thể thay đổi**.
- `LivePricingConfig.publish(...)` cập nhật tham chiếu đó.
- `CheckoutService.quote(...)` đọc snapshot và `clock.instant()`, nên **service không phải pure function của `order` đơn lẻ**.
- `price(order,rules,now)` chỉ đọc **các giá trị đầu vào đã được chốt** và trả `Quote` mới; đây là phần **functional core**.

### 8.2. Vì sao `AtomicReference` có ích?

Khi cấu hình là một **đối tượng bất biến hoàn chỉnh**, cập nhật bằng `current.set(next)` và lấy bằng `current.get()` giúp một request thấy **một tham chiếu snapshot** là v1 hoặc v2, thay vì đọc những trường được sửa dở dang trên cùng một đối tượng.

Điều này chỉ giải quyết nhất quán **cho một snapshot được công bố qua tham chiếu ấy**. Nó **không tự tạo snapshot đồng bộ** của database, clock, các cache khác, hoặc nhiều `AtomicReference` không liên hệ với nhau.

### 8.3. Tính toán tiền và giới hạn tràn số

`Math.multiplyExact` báo lỗi khi tích trung gian `subtotal × basisPoints` vượt miền `long`, dù thương sau phép chia có thể vẫn nằm trong miền. Ví dụ là mô hình nhỏ để tập trung vào purity và snapshot, không phải thư viện tiền tệ đầy đủ. Trong hệ thống thật có thể cần `BigInteger`, `BigDecimal` và quy tắc làm tròn/ngưỡng lỗi được thiết kế rõ.

### 8.4. Một snapshot có version giúp giải thích kết quả

`Quote.rulesVersion()` ghi **phiên bản quy tắc đã dùng**. Khi điều tra “vì sao hai đơn hàng giống nhau nhưng được giảm khác”, thông tin ấy giúp phân biệt **sai thuật toán** với **thay đổi chính sách**. Tuy nhiên, version chỉ có ý nghĩa nếu quá trình công bố snapshot bảo đảm thông tin đi cùng phiên bản, và nơi lưu/truy xuất đủ phục vụ audit.

## 9. `volatile`, atomicity và nhất quán không phải cùng một khái niệm

Một nguyên nhân phổ biến của việc đọc dữ liệu thay đổi là **nhiều luồng**. Java có các cơ chế như `volatile`, `synchronized` và `AtomicReference`, nhưng mỗi cơ chế giải quyết **một phần khác nhau** của bài toán.

### 9.1. `volatile` bảo đảm nhìn thấy cập nhật, không tạo nhóm trường nguyên tử

Ví dụ:

```java
final class MutableRules {
    volatile int discountBasisPoints = 1_000;
    volatile long maximumDiscountCents = 5_000L;
}
```

Nếu luồng quản trị cập nhật:

```java
rules.discountBasisPoints = 2_000;
rules.maximumDiscountCents = 10_000L;
```

và luồng tính giá đọc hai trường:

```java
int rate = rules.discountBasisPoints;
long cap = rules.maximumDiscountCents;
```

thì `rate` và `cap` có thể đến từ **hai thời điểm** khác nhau. `volatile` giúp quy tắc visibility/happens-before của **từng truy cập**, nhưng không tự tạo giao dịch nguyên tử cho **cả cặp giá trị**.

### 9.2. Chụp một đối tượng bất biến được công bố nguyên khối

Thay vì sửa nhiều trường trong cùng một object:

```java
final class RulesVersion {
    final long version;
    final int rate;
    final long cap;

    RulesVersion(long version, int rate, long cap) {
        this.version = version;
        this.rate = rate;
        this.cap = cap;
    }
}

java.util.concurrent.atomic.AtomicReference<RulesVersion> current =
        new java.util.concurrent.atomic.AtomicReference<>(
                new RulesVersion(1L, 1_000, 5_000L)
        );

RulesVersion snapshot = current.get();
int rate = snapshot.rate;
long cap = snapshot.cap;
```

Giả sử object được **xây dựng đầy đủ trước khi công bố**, các trường là `final` và không chứa thành phần mutable bị thay đổi sau đó, một lần `get()` tạo ra một **tham chiếu ổn định đến bộ dữ liệu tương ứng với một phiên bản**.

Điểm này không phụ thuộc vào việc luồng khác `current.set(new RulesVersion(...))` sau lần `get()`: nó thay **tham chiếu mới** cho request sau, không sửa snapshot cũ.

### 9.3. Đọc hai lần từ AtomicReference vẫn là hai phiên bản có thể khác nhau

```java
int rate = current.get().rate;

// Một luồng khác có thể công bố snapshot mới.

long cap = current.get().cap;
```

Hai lần `get()` là **hai phép đọc trạng thái sống**. Không được suy ra tính nhất quán của cặp `(rate,cap)`. Nếu muốn một phiên bản, đọc **một lần vào biến** rồi dùng các trường của biến đó.

### 9.4. Atomicity của một giá trị không tạo transaction đa tài nguyên

Giả sử giá nằm ở database, chương trình khuyến mại ở config service, tỷ giá ở cache. Mỗi nguồn có thể cung cấp một giá trị atomic riêng, nhưng tổng hợp ba nguồn **không tự là snapshot nhất quán theo cùng thời điểm**. Nếu cần sự nhất quán xuyên nguồn, phải có hợp đồng:

- Một transaction hoặc read model được công bố nguyên khối.
- Một **version token** chung hoặc cơ chế snapshot tương ứng.
- Chính sách chấp nhận dữ liệu lệch thời gian với giới hạn xác định.
- Cơ chế xác minh lại trước khi commit, nếu nghiệp vụ cần.

**Đưa dữ liệu vào tham số giúp core có thể kiểm thử, nhưng tính hợp lệ của snapshot phải được shell bảo đảm.**

## 10. TOCTOU: kiểm tra trên dữ liệu cũ, hành động trên dữ liệu mới

**Time-of-check/time-of-use (TOCTOU)** là một nhóm lỗi xảy ra khi trạng thái có thể thay đổi **giữa lúc kiểm tra** và **lúc thực hiện hành động**.

Một ví dụ:

```text
T1: Kiểm tra availableBalance >= 100
T2: Request khác rút 80
T3: Request hiện tại vẫn chuyển 100 dựa trên số dư cũ
```

Nếu hai request được xử lý đồng thời, việc kiểm tra bằng một hàm thuần khiết:

```java
static boolean canWithdraw(long available, long requested) {
    return requested >= 0 && available >= requested;
}
```

là **đúng theo hai số đã truyền**, nhưng **không đủ** để bảo đảm hành động rút tiền sau đó hợp lệ trong trạng thái mới.

### 10.1. Hai mục tiêu độc lập

1. **Purity của quyết định:** cùng dữ liệu số dư/yêu cầu → cùng kết quả.
2. **Tính nguyên tử của hành động:** kiểm tra và cập nhật trạng thái được bảo vệ bởi transaction/compare-and-set/lock hoặc cơ chế phù hợp.

Không nên nhầm “logic xác định” với “toàn bộ workflow an toàn trước cạnh tranh”.

### 10.2. Ví dụ cập nhật theo phiên bản

Một repository có thể công bố hợp đồng kiểu:

```java
interface AccountRepository {
    AccountSnapshot read(String id);

    boolean tryWithdraw(
            String id,
            long expectedVersion,
            long requestedCents
    );
}
```

`AccountSnapshot` là value object giả định chứa `balance` và `version`. Core kiểm tra điều kiện trên snapshot; adapter phải đảm bảo `tryWithdraw` **thực thi nguyên tử** hoặc thất bại nếu phiên bản đã đổi (cùng với kiểm tra ràng buộc số dư khi cần). Sau thất bại, shell có thể đọc lại và quyết định retry theo chính sách.

**Version check** cũng phải được thực thi một cách nguyên tử ở storage; kiểm tra `version` riêng rồi mới UPDATE không tạo được bảo đảm chống TOCTOU.

### 10.3. Kiểm tra tồn tại rồi mở file

```java
// Phản ví dụ về giả định an toàn:
if (java.nio.file.Files.exists(path)) {
    // Giữa hai thao tác, file có thể bị xóa hoặc thay thế.
    byte[] bytes = java.nio.file.Files.readAllBytes(path);
}
```

Kiểm tra `exists` không bảo đảm thao tác đọc kế tiếp thành công hoặc đọc **cùng đối tượng file**. Cần xử lý lỗi khi mở/đọc, và nếu vấn đề là an toàn bảo mật trước symlink/race thì phải chọn API và giao thức file phù hợp, không chỉ thêm một kiểm tra trước.

### 10.4. Không biến “snapshot nhất quán” thành “tin tưởng dữ liệu vĩnh viễn”

Snapshot là một **quan sát tại một mốc logic**, không phải lời hứa dữ liệu sẽ vẫn đúng ở mọi thời điểm trong tương lai. Khi một thao tác nhạy cảm diễn ra sau đó, hãy xác định **có cần kiểm tra lại, transaction hoặc idempotency**.

## 11. Thời gian hiện tại, múi giờ và locale mặc định

Thời gian là một ví dụ dễ thấy vì thay đổi có thể xảy ra **ngay cả khi không có thread nào trong ứng dụng ghi gì**.

### 11.1. `Instant.now()` phụ thuộc đồng hồ

```java
static boolean isDue(java.time.Instant deadline) {
    return !java.time.Instant.now().isBefore(deadline);
}
```

Hàm có một input ẩn: `now`. Phiên bản thuần khiết:

```java
static boolean isDue(
        java.time.Instant deadline,
        java.time.Instant now
) {
    return !now.isBefore(deadline);
}
```

Khi unit test, truyền mốc trước/đúng/sau deadline; không cần `Thread.sleep` hay chờ thời gian hệ thống.

### 11.2. `Clock.fixed` chỉ điều khiển phần đọc Clock tương ứng

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

Clock fixed = Clock.fixed(
        Instant.parse("2026-12-01T09:00:00Z"),
        ZoneOffset.UTC
);

Instant now = fixed.instant();
System.out.println(now);
// 2026-12-01T09:00:00Z
```

Nếu core gọi `Instant.now()` trực tiếp thay vì `clock.instant()`, fixed clock **không có hiệu lực**. Dependency injection chỉ có ích khi **mọi đường đọc thời gian thuộc phạm vi được kiểm soát thực sự dùng dependency ấy**.

### 11.3. Cùng thời điểm có thể là hai ngày địa phương khác nhau

```java
import java.time.Instant;
import java.time.ZoneId;

Instant moment = Instant.parse("2026-12-01T17:30:00Z");

java.time.LocalDate inUtc =
        moment.atZone(ZoneId.of("UTC")).toLocalDate();
java.time.LocalDate inVietnam =
        moment.atZone(ZoneId.of("Asia/Ho_Chi_Minh"))
                .toLocalDate();

System.out.println(inUtc);     // 2026-12-01
System.out.println(inVietnam); // 2026-12-02
```

Một hàm tính “còn trong ngày đăng ký không?” nên nhận **ZoneId của nghiệp vụ**, không tự chọn `ZoneId.systemDefault()`. Một giờ có thể đổi ngày theo vùng; vùng có DST còn có ngày lịch dài/ngắn hơn 24 giờ.

### 11.4. `Locale.getDefault()` cũng là đầu vào ẩn

```java
import java.text.NumberFormat;
import java.util.Locale;

String a = NumberFormat.getNumberInstance(Locale.US)
        .format(1234.5);

String b = NumberFormat.getNumberInstance(Locale.GERMANY)
        .format(1234.5);
```

Hai chuỗi có thể dùng dấu thập phân/nhóm số khác nhau. Nếu code gọi `NumberFormat.getInstance()` theo locale mặc định, kết quả có thể khác giữa môi trường CI và máy người dùng, hoặc khi default locale được đổi tại runtime.

Đưa `Locale` vào input giúp hàm format có hợp đồng rõ. Khi cần kết quả chính xác xuyên các phiên bản runtime, còn phải xem quy tắc format/CLDR và version của thư viện; đầu vào tường minh **không đóng băng mọi bảng dữ liệu của nền tảng**.

## 12. Random: trạng thái ẩn của bộ sinh số

Một PRNG có thể hoàn toàn **tất định theo seed và trạng thái của nó**, nhưng API:

```java
static int pick(java.util.Random random) {
    return random.nextInt(100);
}
```

**không thuần khiết theo tham chiếu `random`**: mỗi lời gọi thay đổi trạng thái nội bộ của cùng instance. Cùng tham chiếu có thể cho kết quả khác.

### 12.1. Đưa mẫu vào pure core

```java
static String chooseVariant(int draw) {
    if (draw < 0 || draw >= 100) {
        throw new IllegalArgumentException("draw ngoài miền");
    }
    return draw < 50 ? "A" : "B";
}
```

Tầng shell lấy `draw` từ `Random` hoặc một nguồn được tiêm, rồi truyền nó vào `chooseVariant`. Core chỉ còn nhận **một giá trị tường minh**.

### 12.2. Tái lập theo seed chưa đủ cho thực thi song song

```java
java.util.Random r1 = new java.util.Random(1234L);
java.util.Random r2 = new java.util.Random(1234L);

for (int i = 0; i < 10; i++) {
    if (r1.nextInt() != r2.nextInt()) {
        throw new AssertionError("Expected same sequence");
    }
}
```

Hai PRNG cùng seed và **cùng chuỗi lời gọi** cho kết quả có thể tái lập theo hợp đồng `Random`. Nhưng nếu nhiều worker dùng chung một RNG, phần tử nào tiêu thụ mẫu thứ mấy có thể phụ thuộc lịch chạy. Muốn **cùng phần tử → cùng mẫu** trong parallel processing, cần một **quy tắc seed/state theo đơn vị công việc** hoặc mô hình sinh số phù hợp, không chỉ đặt seed một lần.

### 12.3. State passing có thể biến mô hình PRNG thành phép tính rõ ràng

Trong FP, một bộ sinh số có thể được mô hình hóa:

\[
\operatorname{next}:
\mathrm{RngState}
\rightarrow(\mathrm{Value},\mathrm{RngState}').
\]

Ta truyền `nextState` từ kết quả một bước sang bước kế tiếp. Cùng trạng thái đầu vào cho cùng cặp output, và không cần sửa object state ngoài. Đây là góc nhìn gần với **State** trong lập trình hàm.

**Không dùng PRNG tự chế cho bảo mật.** Token, OTP, khóa và nonce cần nguồn có độ khó đoán phù hợp như `SecureRandom` và một thiết kế bảo mật chuyên biệt. Seed cố định dùng cho test/simulation không được đưa vào code tạo bí mật production.

## 13. Môi trường tiến trình: system property, biến môi trường và mặc định

Ngay cả khi không có file hay database, một phép tính có thể đọc **trạng thái JVM/OS**:

```java
static String activeRegion() {
    return System.getProperty("app.region", "unknown");
}
```

System property có thể bị thay đổi bằng `System.setProperty` trong cùng JVM. Với cùng số đối số (không có đối số), `activeRegion()` có thể trả kết quả khác. Đối với biến môi trường OS qua `System.getenv`, cách cập nhật/phạm vi quan sát có đặc tính riêng và thường gắn với môi trường khởi chạy; điểm chung là **giá trị không được biểu diễn thành đối số của hàm**.

### 13.1. Đọc lúc khởi động hay đọc theo request?

Hai chính sách đều có thể hợp lý:

**Cấu hình cố định trong vòng đời process:**

```java
String region = System.getProperty("app.region", "unknown");
AppConfig config = new AppConfig(region);
```

**Cấu hình được reload theo request:**

```java
AppConfig config = configProvider.snapshotFor(tenantId);
```

`AppConfig`/`configProvider` là kiểu minh họa. Chọn theo yêu cầu: có cần hot reload? Mọi request có dùng cùng version? Trường nào mang tính bảo mật? Nếu đổi config có thể làm thay đổi hành vi, cần biết **đơn vị nhất quán**.

### 13.2. Charset, locale và timezone phải có chính sách

Khi định dạng hoặc phân tích dữ liệu, các default này có thể tác động:

- Charset mặc định khi mã không khai báo encoding.
- Locale mặc định khi format số, ngày, chữ hoa/thường theo quy tắc ngôn ngữ.
- Timezone mặc định khi chuyển instant thành ngày/giờ địa phương.
- Các system property/feature flag của tiến trình.

Khi dữ liệu phải nhất quán qua môi trường, đưa chúng thành **tham số hoặc cấu hình bất biến**:

```java
byte[] bytes = text.getBytes(
        java.nio.charset.StandardCharsets.UTF_8
);
```

Chọn charset tường minh giúp tránh phụ thuộc `Charset.defaultCharset()`. Không có nghĩa ứng dụng phải tự xây mọi locale/timezone rule; thay vào đó, cần xác định **thư viện/phiên bản** và phạm vi bảo đảm.

## 14. File, database và HTTP GET: không ghi vẫn là effectful

Các phép đọc bên ngoài tiến trình mang thêm các yếu tố:

1. **Giá trị** có thể thay đổi giữa hai lần đọc.
2. **I/O** có thể thất bại, timeout hoặc bị từ chối.
3. **Thứ tự** đọc có thể ảnh hưởng snapshot và kết quả.
4. **Hiệu năng** phụ thuộc mạng/ổ đĩa/cache.

```java
interface ProductRepository {
    java.util.Optional<ProductSnapshot> read(String id);
}
```

Ngay cả phương thức chỉ có từ `read`, cùng `id` cũng có thể trả giá mới hoặc lỗi lần sau. Nó là một **port I/O**, không phải pure function `String → Optional<ProductSnapshot>` trong toàn bộ vòng đời ứng dụng.

### 14.1. Lấy kết quả I/O rồi tính bằng pure core

```java
ProductSnapshot product = repository.read(productId)
        .orElseThrow(() ->
                new IllegalArgumentException("Missing product"));

DiscountRules rules = configProvider.snapshot();
Instant now = clock.instant();

Quote quote = quoteProduct(product, rules, now);
```

Ở đây `ProductSnapshot`, `DiscountRules`, `quoteProduct` là các thành phần giả định. **Lời gọi I/O nằm ở biên**, còn hàm tính chỉ nhận các giá trị đã có.

### 14.2. Isolation level của database quyết định điều gì được nhìn thấy

Ví dụ, cùng transaction có thể đọc một bản ghi hai lần và nhận hai giá trị khác nhau tùy **hệ quản trị, isolation level và cách query**. Không nên mặc định “mọi SELECT trong transaction đều có snapshot giống nhau”.

Nếu việc tổng hợp nhiều bản ghi cần một **ảnh chụp nhất quán**, hãy dùng cơ chế phù hợp của database như transaction isolation/snapshot reads theo hợp đồng cụ thể. Nếu hệ thống phân tán nhiều nguồn, transaction của một database không tự bao trùm tất cả.

### 14.3. HTTP GET cũng không có nghĩa “pure”

GET theo chuẩn HTTP có mục tiêu ngữ nghĩa **safe** đối với hành động mà client yêu cầu, nhưng vẫn có thể đọc dữ liệu mới, đi qua cache, log hoặc bị ảnh hưởng bởi quyền truy cập. “Request GET không dự định cập nhật tài nguyên” khác “hàm đọc GET có cùng output cho mọi lần gọi”.

Để kiểm thử logic, mock/fake HTTP port có thể cấp dữ liệu cố định; còn contract/integration test kiểm tra adapter thật. Không nên dùng fake để tuyên bố service ngoài luôn nhất quán.

### 14.4. Không che lỗi I/O thành “không có giá trị”

```java
// Phản ví dụ: database timeout bị hiểu thành thiếu sản phẩm.
try {
    return repository.read(productId);
} catch (RuntimeException ignored) {
    return java.util.Optional.empty();
}
```

`Optional.empty()` nên biểu diễn **không tìm thấy** nếu đó là hợp đồng. Lỗi kết nối, quyền bị từ chối và lỗi parse cần được biểu diễn đúng, có thể qua ngoại lệ có kiểm soát hoặc `Result<Value,Error>`.

## 15. Lazy evaluation: thời điểm đọc môi trường có thể dời về sau

Một lỗi tinh vi xảy ra khi refactor từ đánh giá **ngay lập tức** sang đánh giá **lười**. Hai biểu thức trông tương đương nhưng đọc trạng thái sống tại **thời điểm khác nhau**.

### 15.1. Closure capture tham chiếu, không phải snapshot sâu

```java
final class MutableCounter {
    int value;
}

MutableCounter counter = new MutableCounter();
counter.value = 10;

java.util.function.IntSupplier supplier =
        () -> counter.value;

counter.value = 20;
System.out.println(supplier.getAsInt()); // 20
```

Biến cục bộ `counter` được capture là effectively final, nhưng **trường `value` vẫn mutable**. Lambda đọc trường tại lúc gọi `getAsInt()`.

Nếu muốn snapshot giá trị ở lúc tạo:

```java
final int capturedValue = counter.value;
java.util.function.IntSupplier stable =
        () -> capturedValue;

counter.value = 30;
System.out.println(stable.getAsInt()); // 20
```

Giá trị `20` được chụp trước khi trường đổi sang `30`. Hai cách có **ngữ nghĩa quan sát khác nhau**; không được đổi chúng tùy tiện.

### 15.2. Stream trung gian lazy và trạng thái bị sửa

```java
java.util.List<Integer> values =
        java.util.Arrays.asList(1, 2, 3);

final int[] threshold = { 1 };

java.util.stream.Stream<Integer> pipeline =
        values.stream().filter(x -> x > threshold[0]);

threshold[0] = 2;

long count = pipeline.count();
System.out.println(count); // 1: chỉ phần tử 3 vượt 2.
```

Trong ví dụ nguồn `Arrays.asList` không bị sửa và `filter` đánh giá điều kiện khi pipeline được tiêu thụ. Nếu ai đó tưởng threshold đã được “đóng băng” ở lúc xây Stream, họ sẽ dự đoán sai.

**Không viết logic phụ thuộc việc thay đổi threshold ngay trong lúc pipeline chạy**: side effect và concurrency có thể khiến hành vi thiếu xác định, vi phạm các giả thiết stateless/non-interfering của Stream.

### 15.3. Materialization là một thời điểm chốt dữ liệu

```java
java.util.List<Integer> snapshot = values.stream()
        .filter(x -> x > threshold[0])
        .collect(java.util.stream.Collectors.toList());
```

Lúc `collect` hoàn thành, danh sách có **những giá trị đã được chọn** theo điều kiện trong quá trình thực thi. Nếu giá trị threshold thay đổi **sau khi collect**, nội dung danh sách **không tự lọc lại**. Một pipeline lazy chưa tiêu thụ thì lại khác.

Vật hóa giúp xác định **mốc tạo kết quả**, nhưng không bảo đảm snapshot nhất quán nếu input hoặc threshold bị sửa **đồng thời trong quá trình collect**.

## 16. Hàm bậc cao và callback: purity không đi theo kiểu dữ liệu

Java có nhiều kiểu như `Function<T,R>`, `Predicate<T>` và `Supplier<T>`. Chúng biểu diễn **hình dạng lời gọi**, không mã hóa việc một hàm có đọc trạng thái ngoài hay không.

```java
java.util.function.Function<Integer, Integer> pure =
        x -> x * 2;

java.util.function.Function<Integer, Integer> readsGlobal =
        x -> x + globalOffset;
```

`globalOffset` ở đây là một biến mutable giả định nằm bên ngoài lambda. Cả hai phù hợp cùng một functional interface; chỉ callback đầu tiên là phép biến đổi được xác định **từ `x`** theo ví dụ.

### 16.1. Hàm bậc cao phải nêu hợp đồng callback

Ví dụ:

```java
static int applyTwice(
        java.util.function.IntUnaryOperator operation,
        int value
) {
    return operation.applyAsInt(
            operation.applyAsInt(value)
    );
}
```

Nếu callback thuần khiết, việc suy luận về `applyTwice` tương đối dễ:

\[
\operatorname{applyTwice}(f,x)=f(f(x)).
\]

Nếu callback đọc thời gian, random hoặc sửa bộ đếm, hai lần gọi có thể **khác nhau** và có tác dụng phụ. Bản thân generic functional interface **không bảo đảm** callback an toàn để cache, song song hóa hoặc gọi lặp.

### 16.2. Supplier đọc config “lúc cần” và value snapshot khác nhau

```java
java.util.function.Supplier<PricingRules> liveRules =
        config::snapshot;

PricingRules fixedRules = config.snapshot();
java.util.function.Supplier<PricingRules> fixed =
        () -> fixedRules;
```

Trong đó `config` là `LivePricingConfig` ở ví dụ phần 8. `liveRules.get()` có thể thấy version mới; `fixed.get()` trả cùng reference bất biến đã chụp. Cả hai có kiểu `Supplier<PricingRules>` nhưng **hợp đồng thời điểm đọc rất khác nhau**.

Khi xây API, nên ghi rõ cần **live view** hay **snapshot cố định**. Không dùng một tên chung như `getRules` rồi để người đọc phải đoán.

### 16.3. Chạy callback nhiều lần không miễn phí về ngữ nghĩa

Một tối ưu như “gọi predicate trước rồi gọi mapper hai lần cho phần tử hợp lệ” chỉ tương đương với pipeline ban đầu nếu **mapper phù hợp về purity và chi phí**. Với mapper gọi remote service, hai lời gọi có thể đọc hai phiên bản khác nhau hoặc gây tải/lỗi gấp đôi.

Nguyên tắc: **đổi số lần hoặc thời điểm đánh giá chỉ an toàn khi hợp đồng cho phép**.

## 17. Xử lý song song làm phụ thuộc trạng thái sống khó dự đoán hơn

Khi nhiều worker đọc cùng cấu hình mutable trong lúc nó được cập nhật, kết quả có thể phụ thuộc **lịch chạy**:

```java
// Phản ví dụ với shared mutable config:
long sum = orders.parallelStream()
        .mapToLong(order ->
                calculateWithLiveRules(order, liveConfig))
        .sum();
```

`orders` là tập đơn hàng; `calculateWithLiveRules` và `liveConfig` là các thành phần ứng dụng giả định. Nếu mỗi callback tự đọc rules hiện tại, các đơn hàng trong cùng batch có thể sử dụng **những phiên bản khác nhau**.

### 17.1. Chụp snapshot một lần cho batch

```java
PricingRules rules = liveConfig.snapshot();
Instant now = clock.instant();

long total = orders.parallelStream()
        .mapToLong(order ->
                price(order, rules, now).amountDueCents())
        .reduce(0L, Math::addExact);
```

Với những `Order` bất biến, một `PricingRules` bất biến và cùng `now`, các callback **không cần đọc trạng thái live**. Chúng có thể được đánh giá độc lập về mặt dữ liệu.

Phép giảm vẫn cần xét:

- `Math.addExact` có thể ném lỗi tràn tùy tổng từng phần; ở miền **số không âm và tổng vừa `long`**, mọi cách nhóm của các phần không âm đều không tràn.
- Source `orders` không bị sửa đồng thời.
- `price` có thể ném lỗi khi một tích vượt miền `long`; ngoại lệ phải được xử lý theo hợp đồng.
- Không có I/O ẩn trong callback.

### 17.2. Cùng một snapshot không tự làm toàn bộ batch “transactional”

Một batch có thể tính bằng version 12 rồi lưu kết quả vào database khi trạng thái ngoài đã thay đổi sang version 13. Nếu nghiệp vụ cần **tính và commit nhất quán**, phải xem xét **điều kiện ghi, version check hoặc transaction**, không chỉ chụp một object config trong bộ nhớ.

### 17.3. Thread-safe collection không đồng nghĩa snapshot bất biến

`ConcurrentHashMap` cho phép nhiều thao tác đồng thời theo hợp đồng riêng, nhưng việc duyệt toàn bộ trong khi ghi có thể thấy một tập giá trị **không phải snapshot tại một thời điểm logic duy nhất**. Nếu muốn tính báo cáo “đúng tại thời điểm T”, cần cơ chế snapshot/version thích hợp, không chỉ thay `HashMap` bằng một collection concurrent.

## 18. Memoization và cache: đọc môi trường ẩn làm khóa cache không đầy đủ

**Memoization** lưu kết quả của một phép tính theo **đầu vào**, rồi trả lại kết quả cũ nếu gặp cùng đầu vào. Với pure function, ý tưởng khá rõ:

\[
f(x)=y
\quad\Rightarrow\quad
\text{lần sau có cùng }x\text{ có thể dùng lại }y.
\]

Nhưng nếu kết quả thực ra phụ thuộc `x` **và** cấu hình đang thay đổi:

\[
f(x,\mathrm{rulesVersion})=y,
\]

thì cache chỉ theo `x` là **khóa thiếu thông tin**.

### 18.1. Phản ví dụ cache chỉ theo product ID

```java
java.util.Map<String, Long> cachedPrices =
        new java.util.HashMap<>();

// Phản ví dụ về ý tưởng:
// cachedPrices.computeIfAbsent(productId,
//         id -> livePricingService.priceNow(id));
```

Lần đầu, sản phẩm `P` có giá theo version 1. Sau khi chính sách thay đổi sang version 2, cache vẫn có thể trả giá version 1 vì **productId không thay đổi**.

Việc cache trả giá cũ có thể là **chính sách hợp lệ** nếu nghiệp vụ cho phép TTL/stale-while-revalidate, nhưng phải được **định nghĩa rõ**. Nó không còn là phép thay thế biểu thức thuần khiết dựa trên đầu vào đầy đủ.

### 18.2. Đưa version vào key

```java
final class PriceKey {
    final String productId;
    final long rulesVersion;

    PriceKey(String productId, long rulesVersion) {
        this.productId = java.util.Objects.requireNonNull(productId);
        this.rulesVersion = rulesVersion;
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof PriceKey)) return false;
        PriceKey key = (PriceKey) other;
        return rulesVersion == key.rulesVersion
                && productId.equals(key.productId);
    }

    @Override
    public int hashCode() {
        return java.util.Objects.hash(productId, rulesVersion);
    }
}
```

Với một cache theo `PriceKey(productId, rulesVersion)`, các phiên bản quy tắc được phân biệt. Nhưng **chưa đủ** nếu giá còn phụ thuộc thời gian, tồn kho, quyền người dùng, khu vực hoặc phiên bản dữ liệu sản phẩm. Khóa cache phải phản ánh **mọi thông tin ảnh hưởng kết quả mà hợp đồng yêu cầu phân biệt**.

### 18.3. TTL không khôi phục purity

TTL có thể giúp hạn chế thời gian lưu kết quả cũ, nhưng bản thân kết quả vẫn phụ thuộc vào **thời điểm cache được tạo và thời điểm hết hạn**. “Giá trị được cập nhật mỗi 60 giây” là một **hợp đồng cache động**, không phải hàm thuần khiết chỉ theo product ID.

### 18.4. Cache dữ liệu đầu vào ở shell, cache phép tính ở core

Một ranh giới rõ hơn:

```text
shell: đọc ProductSnapshot(version=7)
shell: đọc PricingRules(version=12)
shell: đọc Instant now

core: price(productSnapshot, pricingRules, now)

optional cache:
    key = (productVersion, rulesVersion, relevantTimeBucket, ...)
```

Nếu không cần cache, đừng thêm cơ chế invalidation phức tạp chỉ vì muốn gọi code là “functional”. Nếu cần, hãy định nghĩa rõ **freshness, cache key, invalidation và nhất quán phiên bản**.

## 19. Kết quả ngoại lệ và lỗi đọc cũng thuộc hành vi quan sát

Một hàm gọi database không chỉ có **dữ liệu trả về** mà còn có thể:

- Ném ngoại lệ vì timeout.
- Không có quyền đọc.
- Trả về dữ liệu thiếu hoặc sai định dạng.
- Gặp lỗi mạng tạm thời.
- Đọc được bản ghi nhưng version đã cũ.

Ví dụ:

```java
java.util.Optional<ProductSnapshot> result =
        repository.read(productId);
```

`Optional.empty()` có thể biểu diễn **không tìm thấy**. Nó không giải thích được **lỗi kết nối** hay **bản ghi bị khóa**. Khi đưa I/O ra shell, cũng cần giữ **ngữ nghĩa thất bại**, không được âm thầm thay toàn bộ lỗi thành một default.

### 19.1. Kiểu kết quả có nhãn

Một mô hình đơn giản:

```java
enum LookupError {
    NOT_FOUND,
    PERMISSION_DENIED,
    SERVICE_UNAVAILABLE
}

// Đây là chữ ký khái niệm; Result là kiểu miền dữ liệu
// do ứng dụng tự định nghĩa, không thuộc Java 8 chuẩn.
// Result<ProductSnapshot, LookupError> lookup(String productId);
```

Khi shell đã chuyển response I/O thành `Result` chứa **giá trị/lỗi dưới dạng dữ liệu**, core có thể xử lý kết quả ấy bằng hàm thuần khiết:

```text
Result<Price, LookupError>
         |
         v
pure decision:
    Success -> tính báo giá
    NotFound -> trả thông báo phù hợp
    PermissionDenied -> từ chối
    ServiceUnavailable -> quyết định retry/fallback
```

**Lưu ý:** “quyết định retry” có thể là dữ liệu thuần khiết; hành động **đợi, gọi lại API, ghi log** vẫn là tác dụng phụ ở shell.

### 19.2. Hàm thuần khiết có thể ném ngoại lệ không?

Trong một cách định nghĩa thực dụng, một phép tính **không tác dụng phụ** có thể ném **một ngoại lệ xác định từ đầu vào** (ví dụ `IllegalArgumentException` khi subtotal âm). Tuy nhiên, nếu muốn toàn bộ kết quả là **một giá trị tổng quát** để dễ hợp thành, ta có thể dùng `Result` hoặc `Either` thay cho exceptional control flow.

Điều khác biệt quan trọng:

- `parse("abc")` luôn không hợp lệ theo cùng quy tắc parse → lỗi **phụ thuộc input**.
- `repository.read("P")` hôm nay thành công, lúc khác timeout → lỗi phụ thuộc **môi trường**.

Không nên dùng một nhãn chung “hàm có thể lỗi” để bỏ qua sự khác nhau này.

### 19.3. Thất bại có thể xảy ra sau khi tác dụng phụ đã diễn ra

Nếu một HTTP POST bị timeout, phía nhận **có thể đã xử lý request**. Việc tách core thuần khiết không bảo đảm giao dịch I/O có exactly-once. Với những thao tác quan trọng, shell cần giao thức retry, idempotency và reconciliation phù hợp.

## 20. Các mức “tương đương” khi đưa phép đọc ra boundary

Việc chuyển một lời gọi đọc cấu hình từ sâu trong hàm ra đầu request thường giúp code dễ hiểu hơn, nhưng **có thể đổi ngữ nghĩa** nếu trước đó ứng dụng cố ý muốn dữ liệu live theo từng bước.

So sánh:

```java
// A: đọc rules ở mỗi lần tính.
long first = calculate(orderA, config.snapshot());
long second = calculate(orderB, config.snapshot());
```

với:

```java
// B: dùng cùng một snapshot.
PricingRules rules = config.snapshot();
long first = calculate(orderA, rules);
long second = calculate(orderB, rules);
```

`calculate` là một hàm nghiệp vụ thuần khiết giả định. Phiên bản A có thể chọn **hai rules version**, phiên bản B chọn **một**.

### 20.1. Phải định nghĩa đơn vị nhất quán

Tùy yêu cầu, lựa chọn hợp lý có thể là:

- **Một snapshot mỗi phép tính:** mỗi đơn hàng dùng một rules version, nhưng hai đơn trong batch có thể dùng khác nhau.
- **Một snapshot mỗi request:** tất cả quyết định cùng request dùng một version.
- **Một snapshot mỗi batch:** cùng một lô báo cáo dùng chính sách nhất quán.
- **Đọc mới ngay trước commit:** cần revalidate hoặc transaction ở bước thực thi quan trọng.

Đây là **quyết định sản phẩm và hệ thống**, không phải công thức “luôn chỉ đọc một lần” áp dụng cho mọi ngữ cảnh.

### 20.2. Giá trị kết quả khác trạng thái quan sát

Một refactor có thể cho cùng con số nhưng:

- Gọi database ít hơn.
- Ghi log khác thứ tự.
- Đọc config tại thời điểm khác.
- Trả lỗi khác nếu một lần đọc thất bại.

Nếu các thao tác này là một phần **hợp đồng quan sát**, chỉ so sánh giá trị trả về là chưa đủ. Để kiểm thử đúng, phải chọn quan hệ tương đương: **giá trị thuần khiết** hay **toàn bộ tương tác ngoài**.

### 20.3. Test nên cố định cả phiên bản và thời điểm

Ví dụ cho tính tiền:

```text
Given: orderSubtotal = 20,000
And:   rulesVersion = 1, discountRate = 10%
And:   now = 2026-12-01T09:00:00Z
When:  price(order, rules, now)
Then:  discount = 2,000
And:   due = 18,000
```

Nếu một test khác muốn kiểm tra service **đọc version mới**, hãy xây fake config có hành vi rõ rồi test shell riêng. Đừng để một test vừa chứng minh thuật toán vừa phụ thuộc vào cập nhật cấu hình thật.

## 21. Thiết kế kiểm thử xác định cho dữ liệu thay đổi

Một bộ kiểm thử tốt nên có **hai tầng**:

**Tầng 1 — Pure core:**

- Cung cấp một `PricingRules` có version, một `Instant` cố định và một `Order` bất biến.
- Kiểm tra kết quả tính toán và các giá trị biên.
- Kiểm tra cùng input cho cùng output (hoặc cùng loại lỗi xác định).
- Kiểm tra output không làm thay đổi input.

**Tầng 2 — Imperative shell:**

- Fake nguồn config, clock, repository và gateway khi cần.
- Kiểm tra **đọc đúng một snapshot** trong phạm vi nghiệp vụ đã xác định.
- Kiểm tra **version của kết quả** tương ứng version đã chụp.
- Kiểm tra thao tác I/O xảy ra đúng lúc, số lần và chính sách lỗi.
- Kiểm tra có thay đổi source giữa các request thì request sau nhận version mới.

### 21.1. Kiểm thử biên thời gian không dùng sleep

```java
Instant deadline = Instant.parse(
        "2026-12-31T23:59:59Z"
);

Instant before = deadline.minusNanos(1);
Instant exact = deadline;
Instant after = deadline.plusNanos(1);

// Giả sử quy tắc là "hết hạn sau deadline":
boolean isExpiredBefore = before.isAfter(deadline);
boolean isExpiredExact = exact.isAfter(deadline);
boolean isExpiredAfter = after.isAfter(deadline);

if (isExpiredBefore || isExpiredExact || !isExpiredAfter) {
    throw new AssertionError("Deadline boundary error");
}
```

Đây là code minh họa nằm trong một phương thức Java. Không cần `Thread.sleep`: ba trường hợp được biểu diễn bằng các giá trị `Instant`.

### 21.2. Kiểm tra version ổn định với core

Với `PureReadBoundaryDemo` đã có `price`:

```java
Quote beforeUpdate = price(order, v1, at);
live.publish(v2);
Quote afterUpdate = price(order, v1, at);

if (beforeUpdate.discountCents()
        != afterUpdate.discountCents()) {
    throw new AssertionError("Core read live environment");
}
```

Ở đây `order`, `v1`, `v2`, `at`, `live` được tạo như trong ví dụ hoàn chỉnh ở phần 8. Thay đổi `live` không được ảnh hưởng phép tính dùng **v1 được truyền rõ**.

### 21.3. Kiểm thử nguồn giả đổi giá trị giữa hai lần đọc

Một fake có thể trả lần lượt version 1 và 2:

```java
final class SequenceRules {
    private final PricingRules first;
    private final PricingRules second;
    private int reads;

    SequenceRules(PricingRules first, PricingRules second) {
        this.first = first;
        this.second = second;
    }

    PricingRules snapshot() {
        reads++;
        return reads == 1 ? first : second;
    }

    int reads() { return reads; }
}
```

**Test shell** có thể kiểm tra một hành động cần **một snapshot** chỉ gọi `snapshot()` một lần. Đây là test cho **hợp đồng điều phối**, không phải proof rằng adapter database thật luôn trả snapshot nguyên tử.

### 21.4. Property-based testing

Những tính chất có thể kiểm tra với nhiều dữ liệu được sinh:

- Nếu giữ `order/rules/now` không đổi, `price` giữ nguyên **discount, due, version**.
- Với `subtotal` không âm và phép tính không tràn, `0 ≤ discount ≤ subtotal`.
- Với tỷ lệ 0, discount bằng 0.
- Nếu `now` sau `expiresAt`, discount bằng 0.
- Nếu subtotal dưới ngưỡng, discount bằng 0.
- Nếu config được đổi **sau khi** đã chụp snapshot, phép tính trên snapshot cũ không đổi.
- Một lớp có thể nhận snapshot từ nguồn ngoài nhưng **không sửa snapshot** trong quá trình xử lý.

Một vài ca mẫu chưa chứng minh các tính chất trên cho mọi đầu vào; có thể kết hợp **test theo tính chất**, kiểm thử biên và lập luận về miền số.

### 21.5. Kiểm thử race không dựa vào may rủi

Không nên viết:

```java
// Phản ví dụ:
// Thread.sleep(100);
// assertEquals(2, config.currentVersion());
```

rồi cho rằng đã xác minh concurrency. Test có thể sử dụng `CountDownLatch`, `CyclicBarrier` hoặc cơ chế điều phối kiểm thử để tạo **đúng thứ tự sự kiện** cần kiểm tra. Tuy nhiên, những công cụ này không thay thế chứng minh về memory visibility/atomicity hoặc database transaction.

Một cách đơn giản để test atomic snapshot object là **dùng các phiên bản có cặp giá trị liên kết** (ví dụ version 1 → rate 100/cap 1000; version 2 → rate 200/cap 2000), rồi kiểm tra không đọc phải một cặp không thuộc phiên bản nào khi access qua **một tham chiếu snapshot**. Không cần dùng `Thread.sleep` để mong tạo đúng một lần xen kẽ.

## 22. Cân bằng độ mới, bộ nhớ và hiệu năng

Chụp snapshot không miễn phí:

- Nếu snapshot lớn, tạo bản sao sâu nhiều lần có thể tốn bộ nhớ và CPU.
- Nếu cấu hình thay đổi liên tục, cache quá lâu có thể trả dữ liệu không đủ mới.
- Nếu request kéo dài, snapshot đầu request có thể cũ ở bước cuối.
- Nếu cần một giao dịch liên quan nhiều nguồn, việc chụp thủ công có thể không đủ mức nhất quán.

### 22.1. Một cách phân loại thực tế

| Dữ liệu | Chính sách thường cân nhắc | Vì sao |
|---|---|---|
| Bảng thuế/giảm giá cho một báo giá | Snapshot có version theo lần báo giá | Dễ giải thích, kiểm toán |
| Giá tồn kho khi xác nhận mua | Kiểm tra lại/transaction tại commit | Tránh sử dụng thông tin cũ quá mức |
| Quyền truy cập nhạy cảm | Revalidate tại bước thực thi quan trọng | Chống TOCTOU và thu hồi quyền |
| Giờ hệ thống cho một quyết định | Một `Instant` cho đơn vị quyết định | Tránh tự mâu thuẫn qua deadline |
| A/B test cho user | Gán theo khóa user hoặc lưu assignment | Không đổi nhóm do RNG mỗi request |
| Analytics batch | Chụp dữ liệu/phiên bản theo batch | So sánh báo cáo tái lập |
| Monitoring trạng thái live | Cho phép cập nhật theo thời gian rõ ràng | Mục tiêu là quan sát live, không phải snapshot |

Đây là gợi ý thiết kế, không phải bảo đảm có thể dùng chung cho mọi lĩnh vực. Các hệ thống tài chính, bảo mật hoặc phân tán có ràng buộc riêng cần mô hình giao dịch/nhất quán cụ thể.

### 22.2. Snapshot immutable có thể chia sẻ thay vì copy mọi lần

Trong ví dụ phần 8, `AtomicReference<PricingRules>` trỏ tới **object bất biến**. Nhiều request có thể giữ cùng tham chiếu version 1 **mà không copy lại các trường**, miễn chúng không thể bị sửa sau khi công bố. Đây là lợi ích của immutable data và **structural sharing** trong các mô hình dữ liệu phù hợp.

Không nên suy ra rằng mọi bất biến đều có chi phí bằng 0; quá trình tạo version mới, giữ các version cũ còn tham chiếu và truy cập bộ nhớ vẫn có chi phí.

### 22.3. Không benchmark purity bằng một lần chạy

Giảm số lần đọc config hoặc tạo ít snapshot hơn có thể cải thiện hiệu năng, nhưng Java còn JIT, GC, contention và chi phí I/O. Nếu hiệu năng là vấn đề thực, đo:

- Số lần đọc source và latency từng lần.
- Allocation rate, retained heap và GC.
- Cache hit/miss và thời gian stale.
- Mức contention của các cơ chế đồng bộ.
- Thời gian end-to-end theo phân vị và độ nhất quán kết quả.

**Purity và độ đúng là hợp đồng thiết kế; hiệu năng phải được đo trên điều kiện đại diện.**

## 23. Những sai lầm và ngộ nhận thường gặp

| Ngộ nhận | Vì sao chưa đúng? | Cách suy luận/thay thế |
|---|---|---|
| “Hàm chỉ đọc dữ liệu nên pure” | Dữ liệu đọc có thể đổi ngoài chữ ký hàm | Kiểm tra nguồn đọc và đưa giá trị vào input |
| “Biến `final` nên object bất biến” | `final` không đóng băng nội dung object mutable | Dùng value object bất biến, defensive copy thích hợp |
| “`volatile` khiến nhiều field nhất quán” | Từng lần đọc được bảo đảm visibility, không tạo transaction cho cả nhóm | Công bố snapshot immutable qua một tham chiếu |
| “`AtomicReference.get()` hai lần vẫn là một version” | Luồng khác có thể cập nhật giữa hai lần | Đọc một lần rồi dùng snapshot đã giữ |
| “`Collections.unmodifiableList` là snapshot” | Nó có thể chỉ là view của nguồn mutable | Copy cấu trúc khi nguồn ổn định; xét bất biến sâu |
| “Cache theo ID là đúng cho mọi giá” | Giá còn phụ thuộc config, thời gian, dữ liệu khác | Đưa version/đầu vào cần thiết vào cache key |
| “Inject `Clock` là hàm đã pure” | Method vẫn có thể đọc clock mutable trong lúc gọi | Đọc Clock ở shell, truyền `Instant` cho core |
| “Seed cố định khiến random parallel tái lập” | Thứ tự worker tiêu thụ các mẫu có thể khác | Định nghĩa state/seed theo đơn vị công việc |
| “Lambda capture biến final là bất biến” | Tham chiếu final có thể trỏ đến object mutable | Capture một giá trị/snapshot bất biến |
| “SELECT/HTTP GET không có tác dụng phụ nên pure” | Trạng thái remote, timeout và lỗi thay đổi | Dùng port I/O, chuyển kết quả đọc thành dữ liệu |
| “Stream lazy dùng đúng config ở lúc tạo pipeline” | Callback có thể đọc config ở lúc terminal tiêu thụ | Snapshot trước, capture giá trị bất biến |
| “Chụp snapshot là giải quyết được TOCTOU” | Trạng thái tại commit có thể đã khác | Revalidate/transaction/compare-and-set theo hợp đồng |
| “Dùng `ConcurrentHashMap` là có snapshot đồng bộ” | Duyệt concurrent không tự là ảnh chụp toàn cục | Giao thức snapshot/version riêng |
| “Test không fail nghĩa là hàm deterministic” | Nguồn ngoài có thể chưa đổi trong các lần test | Phân tích dependency và mô phỏng thay đổi |
| “Trả `Optional.empty()` khi đọc lỗi là an toàn” | Che timeout/thất bại thành không tồn tại | Mô hình lỗi rõ ràng hoặc báo ngoại lệ phù hợp |

### 23.1. Một đoạn code được đánh giá thế nào?

Xét:

```java
static int countActive(
        java.util.List<User> users,
        java.time.Instant now
) {
    int count = 0;
    for (User user : users) {
        if (user.expiresAt().isAfter(now)) {
            count++;
        }
    }
    return count;
}
```

`User` là một kiểu miền dữ liệu giả định. Đoạn này **không tự đọc đồng hồ**, nhưng ta **chưa thể kết luận hoàn toàn pure** nếu:

- `users` là collection bị sửa trong lúc duyệt.
- `user.expiresAt()` đọc một trường mutable hoặc gọi I/O ẩn.
- Đối tượng `User` bên trong có thể được cập nhật đồng thời.

Nếu nguồn là **danh sách snapshot ổn định** chứa các `UserSnapshot` bất biến và `expiresAt()` là getter thuần khiết, hàm này có thể được suy luận như phép tính trên các **giá trị input**.

Đánh giá purity cần đi qua **chuỗi phụ thuộc**, không chỉ nhìn thân phương thức ở một cấp.

### 23.2. Điều kiện “ổn định trong một lần gọi” khác “ổn định giữa các lần gọi”

Một hàm có thể nhìn một bản sao cấu hình cố định trong **mỗi invocation**, nhưng bản sao thay đổi giữa các invocation. Điều này có thể là hành vi mong muốn ở **service**. Để giữ core thuần khiết, ta chuyển phiên bản đó thành **tham số**; khi ấy mỗi lần gọi core được diễn giải theo đầu vào đã chọn.

Nếu sản phẩm thực sự cần giám sát trạng thái live, không nên cố biến nó thành một pure function theo cách bỏ mất yêu cầu cập nhật liên tục. Tách **phần quan sát liên tục** và **phần đánh giá từng snapshot** sẽ rõ ràng hơn.

## 24. Quy trình thiết kế và checklist review

Khi gặp một hàm “chỉ đọc”, có thể review bằng các bước sau:

1. **Liệt kê tất cả phép đọc** mà hàm hoặc các helper của nó thực hiện.
2. **Phân loại nguồn:** tham số bất biến, đối tượng mutable, clock, RNG, cấu hình, file, DB, API hay thread-local.
3. **Xác định đơn vị nhất quán:** một hàm, request, giao dịch, batch hay luồng theo thời gian thực.
4. **Chọn thời điểm quan sát:** đọc một lần tại boundary hay cố ý đọc mới trước mỗi thao tác?
5. **Xây snapshot rõ kiểu:** value object có validation, version và sở hữu dữ liệu; không giữ tham chiếu mutable không được kiểm soát.
6. **Đưa snapshot vào tham số** của hàm tính; không để core gọi service locator hoặc đọc biến global.
7. **Kiểm tra input sâu:** các phần tử trong List/Map có bất biến không? Có alias làm giá trị đổi không?
8. **Kiểm tra atomicity/consistency:** một reference atomic có đủ hay phải dùng transaction giữa nhiều nguồn?
9. **Phân biệt check và use:** quyết định lúc đọc có cần xác minh lại trước khi commit không?
10. **Đưa lỗi thành một hợp đồng:** thiếu dữ liệu, permission, timeout và invalid value không được gộp bừa.
11. **Kiểm tra lazy/callback:** khi nào hàm được gọi, có capture trạng thái sống hoặc gọi mapper nhiều lần không?
12. **Kiểm tra cache:** khóa có bao gồm mọi dữ liệu/version cần thiết không, và stale có được phép không?
13. **Kiểm tra concurrency:** source có thể đổi khi snapshot không? Callback có đọc trạng thái chung trong parallel pipeline không?
14. **Viết test deterministic:** dùng `Clock.fixed`, fake config có version và input bất biến.
15. **Kiểm tra tích hợp:** adapter DB/I/O và chính sách transaction/retry được kiểm thử ngoài pure core.
16. **Đo hiệu năng sau khi đúng:** snapshot/version/cache có chi phí nào và cần điều chỉnh không?

### 24.1. Một câu hỏi hữu ích cho code review

> Nếu gọi lại phương thức này với **cùng những đối số hiện ra trên chữ ký** sau một phút, một luồng khác cập nhật cấu hình hoặc file bị thay thế, kết quả có thể khác không? Nếu có, **đầu vào ẩn** nằm ở đâu và nó được quản lý theo hợp đồng nào?

Câu hỏi này không nhằm loại bỏ mọi phép đọc môi trường; nó giúp xác định **đâu là ranh giới cần công bố phụ thuộc**.

### 24.2. So sánh hai API

```java
// API A: tính toán và tự đọc môi trường.
Quote quote(Order order);

// API B: lõi tính toán nhận dữ liệu tường minh.
Quote price(Order order, PricingRules rules, Instant now);
```

API A vẫn hữu ích như **service ở boundary**, còn API B phù hợp như **pure core**. Thiết kế tốt có thể **có cả hai**, với A gọi B sau khi chụp input đúng cách.

### 24.3. Các bất biến nên ghi thành hợp đồng

- `PricingRules` đã được validate và không bị sửa sau công bố.
- Mỗi báo giá dùng **một rulesVersion**.
- `now` là một `Instant` cho cùng một lần quyết định.
- Tổng tiền không âm và chính sách overflow được xác định.
- Dữ liệu dùng để quyết định được đọc theo một cơ chế snapshot/transaction thích hợp.
- Trước bước I/O nhạy cảm, trạng thái bị cạnh tranh có cơ chế revalidate/atomic commit.
- Lỗi I/O không bị diễn giải thành kết quả nghiệp vụ hợp lệ.

**Một chữ ký thuần khiết làm các phụ thuộc dễ nhìn thấy; hợp đồng snapshot và I/O mới cho toàn hệ thống tính đúng đắn.**

## 25. Bài tập tự kiểm tra

**Câu 1.** Giải thích vì sao phương thức chỉ gọi `LocalDate.now()` mà không ghi bất kỳ biến nào vẫn không phải pure function theo các đối số tường minh.

**Câu 2.** Phân biệt *read-only*, deterministic trong một môi trường cụ thể và referential transparency. Nêu ví dụ về phương thức read-only nhưng không referentially transparent.

**Câu 3.** Một biến `static volatile int rate` được đọc trong `discount(order)`. `volatile` có biến `discount` thành pure function không? Vì sao?

**Câu 4.** Một hàm nhận `final List<Product>`, không sửa List, nhưng những `Product` có setter. Những điều gì phải biết trước khi kết luận hàm thuần khiết?

**Câu 5.** `Collections.unmodifiableList(source)` và `Collections.unmodifiableList(new ArrayList<>(source))` khác nhau thế nào nếu `source` được sửa **sau khi tạo hai list**? Nếu phần tử mutable thì sao?

**Câu 6.** Với một quy tắc giảm giá dựa trên `basisPoints` và `minimumSubtotal`, tại sao đọc hai trường mutable riêng rẽ có thể tạo cấu hình “lai phiên bản”?

**Câu 7.** Hãy viết chữ ký pure function kiểm tra hết hạn với `Instant deadline` và `Instant now`. Nếu “hết hạn từ đúng deadline”, nên dùng toán tử so sánh nào?

**Câu 8.** Hai request cùng gọi `CheckoutService.quote(order)` trước và sau khi `LivePricingConfig.publish(v2)`. Kết quả có thể khác nhau không? Điều đó có mâu thuẫn với purity của `price(order,rules,now)` không?

**Câu 9.** Tại sao dùng một `AtomicReference<PricingRules>` trỏ đến object bất biến tốt hơn sửa riêng hai trường rate/cap trong cùng đối tượng mutable? Nó có giải quyết snapshot của hai database không?

**Câu 10.** Phân biệt tính visibility của `volatile` với tính nguyên tử của một giao dịch kiểm tra và rút tiền.

**Câu 11.** Phát biểu tình huống TOCTOU trong việc “kiểm tra file tồn tại rồi mới mở file”. Cần xử lý điều gì trong thao tác thật?

**Câu 12.** Vì sao chụp số dư thành một `AccountSnapshot` rồi gọi pure function `canWithdraw` chưa đủ để bảo đảm giao dịch rút tiền an toàn khi có hai request đồng thời?

**Câu 13.** Một lambda capture `final Settings settings` rồi đọc `settings.threshold` tại lúc chạy. Nó có giữ snapshot threshold ở lúc tạo lambda không? Viết cách capture giá trị nếu muốn cố định threshold.

**Câu 14.** Vì sao `stream.filter(x -> x > sharedThreshold)` được tạo ở thời điểm A nhưng terminal operation ở thời điểm B có thể dùng threshold khác?

**Câu 15.** Một hàm dùng `Math.random()` chọn biến thể A/B. Hãy tách nó thành pure function và thao tác ở shell.

**Câu 16.** Seed cố định của `Random` có làm kết quả gán biến thể theo từng ID ổn định khi nhiều worker gọi ngẫu nhiên song song không? Nêu cách kiểm soát tốt hơn.

**Câu 17.** Một chương trình đọc `Locale.getDefault()` để format số. Vì sao kết quả trên CI có thể khác trên máy khác? Đề xuất chữ ký nhận input tường minh.

**Câu 18.** `ProductRepository.read(id)` chỉ thực hiện SELECT. Tại sao nó không thể mặc định được cache vô hạn theo `id` như pure function?

**Câu 19.** Khi cache báo giá theo product ID, những đầu vào/version nào khác có thể cần nằm trong key? TTL có biến hàm thành pure function không?

**Câu 20.** Nếu database SELECT bị timeout, trả `Optional.empty()` có thể gây hiểu nhầm gì? Đề xuất cách biểu diễn khác.

**Câu 21.** Hãy mô tả hai tầng kiểm thử cho tính năng báo giá: **pure core** kiểm tra gì và **imperative shell** kiểm tra gì?

**Câu 22.** Một batch đọc config mới ở mỗi callback của `parallelStream`. Nêu hai rủi ro. Cách dùng snapshot bất biến để cải thiện là gì và giới hạn nào vẫn còn?

**Câu 23.** Một yêu cầu thanh toán đọc giá đầu request, sau đó giao dịch được commit khi giá/tồn kho đã đổi. Làm thế nào để giữ đồng thời khả năng test pure core và tính an toàn của hành động ngoài?

**Câu 24.** Vì sao không nên mặc định “đọc một lần ở đầu ứng dụng” hoặc “đọc mỗi lần sử dụng” cho tất cả dữ liệu môi trường? Hãy đưa ra hai ví dụ có yêu cầu khác nhau.

<details>
<summary>Đáp án gợi ý</summary>

1. Vì ngày hiện tại là một **đầu vào ẩn thay đổi theo thời gian**; cùng các đối số được khai báo có thể cho output khác. Đưa `now`/`ZoneId` vào input hoặc inject `Clock` ở boundary.
2. Read-only chỉ nói hàm không sửa trạng thái; deterministic nói cùng **toàn bộ điều kiện** cho cùng kết quả; referential transparency cho phép thay biểu thức bằng giá trị mà không đổi hành vi. `getCurrentRate()` đọc global mutable là read-only nhưng không trong suốt về tham chiếu.
3. Không. `volatile` giúp visibility theo Java Memory Model, nhưng giá trị rate có thể đổi giữa hai lần gọi mà không xuất hiện trong chữ ký.
4. Phải biết List có bị sửa đồng thời, các `Product` có bất biến không, getter có đọc môi trường không và việc snapshot dữ liệu được quản lý thế nào.
5. Unmodifiable view của `source` thấy sự thay đổi trong source; bản sao cấu trúc giữ số phần tử đã copy nếu được tạo khi source ổn định. Cả hai vẫn có thể trỏ tới các phần tử mutable.
6. Luồng cập nhật có thể thay rate trước rồi thay threshold; một luồng đọc chen giữa có thể lấy nửa cấu hình cũ và nửa cấu hình mới. Dùng snapshot bất biến được công bố nguyên khối.
7. `boolean expired(Instant deadline, Instant now) { return !now.isBefore(deadline); }`. Biểu thức đó bao gồm cả thời điểm bằng deadline.
8. Có, vì hai lần gọi service có thể nhận rules snapshot khác nhau. Core vẫn pure theo **(order,rules,now)**: cùng bộ ba đầu vào thì cùng kết quả.
9. Một `get()` nhận một tham chiếu đến một phiên bản gồm nhiều trường final; không trộn field giữa hai version nếu object được công bố đúng. Nó không tạo transaction chung cho nhiều database/nguồn độc lập.
10. Visibility giải quyết nhìn thấy giá trị chia sẻ theo quy tắc memory model; rút tiền cần **kiểm tra và cập nhật nguyên tử** hoặc transaction/compare-and-set để ngăn TOCTOU.
11. File có thể bị xóa, đổi hoặc thay thế sau `exists`. Thao tác mở/đọc phải xử lý lỗi thực và cân nhắc API/giao thức an toàn theo threat model.
12. Request khác có thể rút tiền sau lúc đọc snapshot nhưng trước lúc commit. Phải dùng điều kiện cập nhật nguyên tử, transaction/isolation hoặc version check thực thi tại storage.
13. Không, lambda capture **tham chiếu** tới Settings; trường có thể đổi. `final int threshold = settings.threshold; IntPredicate p = x -> x > threshold;` tạo một giá trị đã chụp.
14. Vì intermediate operation của Stream là **lazy** và predicate thường thực thi ở terminal consumption; nó đọc threshold sống nếu callback tham chiếu trạng thái ngoài.
15. Shell lấy `int draw` từ RNG; pure core dùng `String chooseVariant(int draw)` để quyết định. Test core truyền trực tiếp các giá trị biên.
16. Không. Thứ tự lấy mẫu có thể phụ thuộc lịch chạy. Có thể tạo seed/state theo khóa công việc/ID ổn định hoặc lưu assignment A/B, với hợp đồng xác suất và bảo mật phù hợp.
17. Locale mặc định khác nhau làm quy tắc dấu phân cách khác. Dùng `formatAmount(BigDecimal value, Locale locale)` với thư viện/phiên bản quy tắc định dạng được quản lý.
18. Bản ghi, quyền đọc, database hoặc trạng thái hệ thống có thể thay đổi; phép SELECT còn có lỗi/timeout. Cần hợp đồng freshness, version và cache invalidation, không chỉ ID.
19. Có thể cần version của sản phẩm, rules, vùng/tenant, thời điểm hoặc bucket thời gian, quyền/ngữ cảnh. TTL là chính sách lưu **giá trị có thể cũ**, không loại bỏ đầu vào ẩn.
20. Caller có thể nghĩ sản phẩm không tồn tại thay vì hệ thống mất kết nối. Dùng kiểu lỗi có nhãn (`Result`/`Either`) hoặc ngoại lệ/phân loại lỗi rõ.
21. Pure core: test điều kiện, số tiền, version, deadline và dữ liệu biên bằng input bất biến. Shell: test lấy rules và clock một lần theo hợp đồng, chuyển đúng dữ liệu, kết quả ghi/gửi đúng và lỗi I/O được xử lý rõ.
22. Rủi ro các đơn trong batch dùng version khác nhau và phụ thuộc lịch worker; callback còn có thể gặp race/stateful operation. Chụp `PricingRules` và `Instant` một lần rồi truyền vào callback; vẫn cần luật reduction, nguồn ổn định và transaction khi commit.
23. Tính báo giá bằng pure core trên một snapshot có version; trước thao tác nhạy cảm, shell dùng transaction/revalidate/version check/atomic update. Nếu version thay đổi thì báo lỗi hoặc tính lại theo chính sách.
24. Cấu hình thuế của một báo giá có thể cần snapshot theo request để audit; dữ liệu quyền truy cập cần kiểm tra lại ngay trước hành động nhạy cảm. Tần suất đọc phụ thuộc **hợp đồng nghiệp vụ và độ mới cần thiết**.

</details>

## Ghi nhớ

- **Chỉ đọc không có nghĩa thuần khiết.** Nếu dữ liệu đọc có thể thay đổi mà không xuất hiện trong đầu vào, giá trị trả về còn phụ thuộc **môi trường ẩn**.
- **Pure function và referential transparency** giúp thay lời gọi bằng kết quả mà không đổi hành vi; để đạt được điều đó, cần kiểm soát cả **đầu vào thay đổi** lẫn tác dụng phụ ghi.
- **`final`, `volatile`, atomic reference và unmodifiable view giải quyết những vấn đề khác nhau**; không có cơ chế nào tự thay thế snapshot bất biến sâu hoặc transaction đa nguồn.
- **Đọc môi trường ở ranh giới**, chọn đơn vị nhất quán, rồi truyền `Order`, `PricingRules`, `Instant` và các value object bất biến vào **functional core**.
- **Snapshot có version** giúp phép tính có thể tái lập và giải thích kết quả; nhưng snapshot cũ không tự bảo đảm hành động sau đó tránh **TOCTOU**.
- **Time, random, config, locale, file, database, network** nên được xem là những phụ thuộc hiệu ứng cần công bố, giả lập và quản lý lỗi.
- **Lazy callbacks, parallel streams và cache** có thể làm thời điểm/số lần đọc trạng thái sống khác dự kiến. Khi refactor, phải xét **hành vi quan sát được**, không chỉ so sánh một giá trị.
- **Tách functional core khỏi imperative shell** giúp kiểm thử xác định; các cơ chế consistency, idempotency, transaction và freshness vẫn là trách nhiệm của hệ thống thực.
