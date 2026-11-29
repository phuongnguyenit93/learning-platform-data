# Quy tắc bao gồm hoặc loại trừ điểm biên của khoảng

Trong pipeline **DATA_PROCESSING**, các thao tác lọc, phân loại, join và tổng hợp thường phải trả lời câu hỏi tưởng như đơn giản: một giá trị nằm **trong** hay **ngoài** một khoảng? Đó có thể là đơn hàng phát sinh trong ngày, giá trị tiền nằm trong bậc chiết khấu, một phép đo thuộc cửa sổ 5 phút, hay phiên bản giá còn hiệu lực vào thời điểm giao dịch.

Nếu không định nghĩa rõ **điểm biên có được tính vào khoảng hay không**, cùng một bản ghi có thể bị đếm ở **hai nhóm**, bị bỏ khỏi **cả hai nhóm**, ghép nhầm với hai bản ghi tham chiếu hoặc bị đánh dấu “đến muộn” không nhất quán. Lỗi thường xảy ra đúng tại các giá trị bằng điểm bắt đầu hoặc kết thúc, nên ít xuất hiện khi kiểm thử với dữ liệu ngẫu nhiên.

Bài thuộc chương **Số và thời gian** này thiết lập một hợp đồng nhất quán cho khoảng số và khoảng thời gian, cách triển khai bằng **Java Collections và Stream API**, đối chiếu với SQL, và cách áp dụng cho batch, streaming, cửa sổ event time, join phân tán, giới hạn tài nguyên, xử lý lỗi và kiểm chứng kết quả.

## 1. Bốn kiểu khoảng cơ bản

Cho hai biên `a` và `b`, giả sử `a < b`:

| Ký hiệu | Tên | Điều kiện giá trị `x` được nhận | Có tính `a`? | Có tính `b`? |
|---|---|---|---|---|
| `[a,b]` | Khoảng đóng | `a <= x && x <= b` | Có | Có |
| `[a,b)` | Đóng trái, mở phải | `a <= x && x < b` | Có | Không |
| `(a,b]` | Mở trái, đóng phải | `a < x && x <= b` | Không | Có |
| `(a,b)` | Khoảng mở | `a < x && x < b` | Không | Không |

Ví dụ `a=10`, `b=20`:

| Giá trị thử | `[10,20]` | `[10,20)` | `(10,20]` | `(10,20)` |
|---:|---|---|---|---|
| 9 | Không | Không | Không | Không |
| **10** | Có | **Có** | Không | Không |
| 15 | Có | Có | Có | Có |
| **20** | **Có** | Không | **Có** | Không |
| 21 | Không | Không | Không | Không |

Một phép so sánh sai dấu `<`/`<=` có thể đổi kết quả cho toàn bộ những bản ghi nằm đúng tại biên. Với số tiền, ngày/giờ và các chỉ số cửa sổ, “bằng biên” không phải trường hợp đặc biệt hiếm: giá được làm tròn thường đúng các mức bậc, còn sự kiện và lịch batch thường rơi đúng giờ tròn.

### “Biên” là một phần của hợp đồng nghiệp vụ

Không tồn tại quy tắc rằng mọi khoảng đều phải là `[a,b)`. Cần chọn theo ý nghĩa dữ liệu:

- Mức điểm “từ **80 trở lên** và **không quá 100**” là `[80,100]`.
- Dải xếp loại “từ 0 tới **dưới 50**” là `[0,50)`.
- “Phát sinh trong ngày 29/11 theo giờ Việt Nam” thường mô hình thành `[đầu ngày 29/11, đầu ngày 30/11)`.
- Một phiên bản giá có hiệu lực từ `validFrom` cho tới trước `validTo` thường là `[validFrom,validTo)`.
- “Lớn hơn mức cảnh báo 100” là `(100,+∞)`, không phải `[100,+∞)`.

Tất cả các hệ thống đọc hoặc tính cùng dữ liệu phải dùng **cùng quy ước**, kể cả khi một tầng biểu diễn bằng Java `Instant`, tầng khác bằng SQL `TIMESTAMP` hoặc một engine streaming.

## 2. Vì sao khoảng nửa mở `[start,end)` thường phù hợp cho phân vùng?

Với các khoảng **liền kề**:

~~~text
[0, 10)  [10, 20)  [20, 30)
   |        |         |
   0------10---------20---------30
~~~

Giá trị đúng bằng `10` chỉ thuộc **khoảng thứ hai**; giá trị đúng bằng `20` chỉ thuộc **khoảng thứ ba**. Không trùng lặp và không tạo khe hở ở ranh giới.

So sánh ba lựa chọn:

| Phân hoạch | Tại ranh giới 10 | Vấn đề |
|---|---|---|
| `[0,10]` và `[10,20]` | Thuộc **hai** khoảng | Đếm/ghi trùng |
| `[0,10)` và `(10,20]` | Không thuộc khoảng nào | Bỏ sót |
| `[0,10)` và `[10,20)` | Chỉ thuộc khoảng thứ hai | Phân vùng liền kề không chồng lấn |

Đặc điểm hữu ích của khoảng nửa mở:

1. Có thể nối hai khoảng kề nhau: `[a,b) ∪ [b,c) = [a,c)` khi `a<=b<=c`.
2. Không cần phát minh “thời điểm cuối ngày” phụ thuộc độ chính xác của đồng hồ.
3. Với chỉ số số nguyên, kích thước đoạn `[start,end)` là `end-start` khi phép trừ không bị tràn và mỗi số nguyên biểu diễn một phần tử.
4. Phù hợp với quy ước range trong nhiều API Java: `String.substring(begin,end)`, `List.subList(from,to)` và `IntStream.range(start,end)`.
5. Giúp chia một snapshot thành nhiều lô batch hoặc nhiều cửa sổ không giao nhau.

**Chọn nửa mở là một quy ước thiết kế có lợi**, không phải giấy phép thay thế mọi điều kiện nghiệp vụ. Nếu hợp đồng yêu cầu biên phải đóng, phải thể hiện rõ và xử lý khả năng trùng tại các dải kề nhau.

## 3. Các trường hợp đặc biệt: hai biên bằng nhau, khoảng đảo và vô hạn

Quy tắc trên thường được trình bày với `start < end`. Khi thực tế có biên bằng nhau, cần nêu rõ:

| Kiểu khoảng | Khi `start == end == 10` |
|---|---|
| `[10,10]` | Chứa đúng **một giá trị**: 10 |
| `[10,10)` | **Rỗng** |
| `(10,10]` | **Rỗng** |
| `(10,10)` | **Rỗng** |

Khi `start > end`, ví dụ `[20,10)`, đây thường là **đầu vào không hợp lệ**. Không nên tự hoán đổi hai biên nếu việc đảo chiều có thể báo lỗi dữ liệu, lỗi timezone, lỗi phiên bản hoặc lỗi tính toán.

Cần phân biệt:

- **Khoảng rỗng hợp lệ:** một đoạn `[t,t)` có độ dài bằng 0 và không chứa thời điểm nào.
- **Khoảng không hợp lệ:** `start > end` hoặc kiểu dữ liệu/đơn vị không nhất quán.
- **Khoảng một điểm:** `[t,t]`, chỉ có ý nghĩa khi cả hai đầu đều đóng.
- **Khoảng mở không giới hạn:** `(-∞,b)`, `[a,+∞)`. Dấu vô hạn là ký hiệu toán học; trong Java không có `Instant` “vô hạn” đúng nghĩa cho mọi phép cộng/trừ. Nên dùng kiểu `Optional` hoặc một biên tùy chọn có hợp đồng rõ ràng.

**Không nên chuyển một khoảng đóng thành nửa mở bằng cách cộng bừa “đơn vị nhỏ nhất”.** Ví dụ `[a,b]` thành `[a,b+1]` chỉ có thể tương đương trong miền **số nguyên rời rạc** với bước 1, nếu `b+1` còn biểu diễn được. Với `BigDecimal` hoặc `Instant` có độ chính xác phụ thuộc storage, không có một epsilon phổ quát.

### Những biên cực trị

Nếu `end=Long.MAX_VALUE`, tính `end+1` sẽ tràn kiểu `long`. Nếu một DB lưu microsecond nhưng ứng dụng lưu nanosecond, “cộng một microsecond” có thể làm rơi bản ghi có thời điểm chính xác nanosecond. Giải pháp là **giữ trực tiếp toán tử `<` hoặc `<=` theo hợp đồng**, không lách bằng cách sửa biên tùy tiện.

## 4. Khoảng số: kiểu nguyên, BigDecimal và số thực dấu phẩy động

### Số nguyên và chỉ số

Với phạm vi chỉ số từ 0 đến trước 5:

~~~java
import java.util.stream.IntStream;

int count = (int) IntStream.range(0, 5).count(); // 5
int sum = IntStream.range(0, 5).sum();           // 0+1+2+3+4 = 10

// rangeClosed bao gồm điểm 5:
int countClosed = (int) IntStream.rangeClosed(0, 5).count(); // 6
~~~

`IntStream.range(start,end)` có biên phải mở; `IntStream.rangeClosed(start,end)` có biên phải đóng. Khác biệt này có thể gây lỗi khi đếm bản ghi hoặc chọn trang dữ liệu.

Không nên suy ra từ độ dài mảng rằng mọi giá trị thời gian hoặc tiền tệ đều có bước rời rạc là 1. Với vòng lặp chỉ số, `for (int i=start; i<end; i++)` thường đồng nhất với API `subList(start,end)`, nhưng phải kiểm tra `0<=start<=end<=size`.

### Số thập phân và `BigDecimal`

Với tiền, tỷ lệ hoặc ngưỡng thập phân cần độ chính xác được kiểm soát, ưu tiên `BigDecimal`:

~~~java
import java.math.BigDecimal;

BigDecimal threshold = new BigDecimal("100.00");
BigDecimal actual = new BigDecimal("100.0");

System.out.println(actual.compareTo(threshold) == 0); // true
System.out.println(actual.equals(threshold));         // false
~~~

`BigDecimal.compareTo` so sánh **giá trị số học**, còn `equals` xem cả `scale`. Khi xác định giá trị có nằm trên biên hay không, `compareTo` thường thể hiện đúng ý nghĩa khoảng số hơn `equals`:

~~~java
boolean atLeast100 = actual.compareTo(threshold) >= 0;
boolean under100   = actual.compareTo(threshold) < 0;
~~~

Nhưng cần để ý khử trùng lặp và nhóm khóa: `HashSet<BigDecimal>` sử dụng `equals/hashCode`, vì vậy `100.0` và `100.00` có thể là hai khóa khác nhau. Nếu nghiệp vụ cần coi chúng như nhau, phải chuẩn hóa số theo chính sách hoặc chọn cấu trúc/tính tương đương thích hợp; không trộn quy tắc so sánh khoảng với quy tắc nhận diện khóa một cách ngẫu nhiên.

Tránh tạo giá trị tiền từ `new BigDecimal(0.1)` khi cần chính xác thập phân; dùng chuỗi thập phân hoặc một pipeline chuyển đổi được định nghĩa rõ. Một khi đã parse sai hoặc làm tròn dữ liệu nguồn trước khi so sánh, biên có thể bị quyết định sai ngay cả khi toán tử `<` được viết đúng.

### `double`, NaN và vô hạn

IEEE 754 có những giá trị đặc biệt. Nếu dữ liệu là `Double.NaN`, cả phép so sánh `x >= start` và `x < end` đều trả `false`. `+Infinity`/`-Infinity` có thể tạo kết quả bất ngờ nếu luật nghiệp vụ không cho phép dữ liệu vô hạn.

~~~java
double measurement = Double.NaN;
double start = 0.0;
double end = 100.0;

boolean inRange = Double.isFinite(measurement)
        && measurement >= start
        && measurement < end; // false
~~~

Trong phép lọc dữ liệu đo, cần chính sách riêng cho `NaN`, vô hạn, dữ liệu thiếu và độ chính xác máy đo. **Không mặc định thêm epsilon** kiểu `x <= end + 1e-9` vì epsilon phụ thuộc đơn vị và độ lớn; hai khoảng liền kề có thể bắt đầu chồng lấn, đặc biệt khi giá trị scale rất khác nhau.

## 5. Java 17: mô hình một khoảng số có hợp đồng rõ ràng

Ví dụ độc lập sau có thể đặt trong file `DecimalIntervalsDemo.java` và chạy bằng Java 17. Nó cho phép khoảng nửa mở `[start,end)`, trong đó `start=end` là khoảng rỗng hợp lệ, còn `start>end` bị từ chối.

~~~java
import java.math.BigDecimal;
import java.util.List;
import java.util.Objects;
import java.util.Optional;

public final class DecimalIntervalsDemo {

    record DecimalRange(BigDecimal start, BigDecimal end) {
        DecimalRange {
            Objects.requireNonNull(start, "start");
            Objects.requireNonNull(end, "end");
            if (start.compareTo(end) > 0) {
                throw new IllegalArgumentException(
                        "start must be <= end");
            }
        }

        boolean isEmpty() {
            return start.compareTo(end) == 0;
        }

        boolean contains(BigDecimal value) {
            Objects.requireNonNull(value, "value");
            return start.compareTo(value) <= 0
                    && value.compareTo(end) < 0;
        }

        boolean overlaps(DecimalRange other) {
            Objects.requireNonNull(other, "other");
            if (isEmpty() || other.isEmpty()) {
                return false;
            }
            return start.compareTo(other.end) < 0
                    && other.start.compareTo(end) < 0;
        }

        Optional<DecimalRange> intersection(DecimalRange other) {
            if (!overlaps(other)) {
                return Optional.empty();
            }
            BigDecimal left = start.max(other.start);
            BigDecimal right = end.min(other.end);
            return Optional.of(new DecimalRange(left, right));
        }
    }

    public static void main(String[] args) {
        DecimalRange low = new DecimalRange(
                new BigDecimal("0"), new BigDecimal("100"));
        DecimalRange high = new DecimalRange(
                new BigDecimal("100"), new BigDecimal("500"));
        DecimalRange empty = new DecimalRange(
                new BigDecimal("10"), new BigDecimal("10"));

        for (String text : List.of("0", "99.99", "100.00", "500")) {
            BigDecimal value = new BigDecimal(text);
            System.out.printf(
                    "%s -> low=%s, high=%s%n",
                    text, low.contains(value), high.contains(value));
        }

        System.out.println(low.overlaps(high)); // false
        System.out.println(low.contains(new BigDecimal("100"))); // false
        System.out.println(high.contains(new BigDecimal("100"))); // true
        System.out.println(empty.isEmpty()); // true
        System.out.println(empty.overlaps(low)); // false
    }
}
~~~

Kết quả dự kiến:

~~~text
0 -> low=true, high=false
99.99 -> low=true, high=false
100.00 -> low=false, high=true
500 -> low=false, high=false
false
false
true
true
false
~~~

Để có dải `[500,+∞)`, nên thiết kế thêm kiểu khoảng có biên phải tùy chọn hoặc dùng predicate `value >= 500`. Không dùng `Double.POSITIVE_INFINITY` làm biên của `BigDecimal` vì `BigDecimal` không hỗ trợ vô hạn.

### Định nghĩa giao nhau có điểm biên

Hai khoảng `[0,100)` và `[100,500)` **chạm nhau** ở 100 nhưng **không giao nhau**, bởi không có giá trị nào nằm trong cả hai. Điều kiện giao của hai khoảng nửa mở **không rỗng**:

~~~text
a.start < b.end AND b.start < a.end
~~~

Công thức cần có điều kiện rằng **cả hai khoảng đều không rỗng**. Nếu một khoảng có `start=end`, một phép kiểm tra chỉ dựa vào hai bất đẳng thức có thể báo giao nhau không đúng trong một số cách sắp biên. Vì vậy `overlaps` trong mã kiểm tra `isEmpty()` trước.

Giao của hai khoảng có giao nhau là:

~~~text
[max(a.start, b.start), min(a.end, b.end))
~~~

Ví dụ `[10,25)∩[20,30)=[20,25)`. Nếu chỉ “chạm” ở 25 như `[10,25)` và `[25,30)` thì giao rỗng.

## 6. Thời gian: Instant, LocalDate và ý nghĩa của “hết ngày”

Một lỗi phổ biến là diễn đạt “các sự kiện trong ngày 29/11/2026” thành:

~~~text
occurredAt >= 2026-11-29 00:00:00
AND occurredAt <= 2026-11-29 23:59:59
~~~

Điều kiện trên **bỏ sót** sự kiện ở `23:59:59.500` hoặc những phần nhỏ hơn giây. Sửa thành `23:59:59.999` vẫn có thể bỏ sót dữ liệu có độ chính xác microsecond/nanosecond, hoặc gặp khác biệt giữa Java và DB.

Hợp đồng có thể mô tả ngày nghiệp vụ bằng khoảng nửa mở:

~~~text
[startOfDay(2026-11-29, zone),
 startOfDay(2026-11-30, zone))
~~~

Tức mọi sự kiện không trước đầu ngày 29 và **trước** đầu ngày 30 đều thuộc ngày 29, bất kể độ chính xác timestamp.

### Phân biệt ba kiểu thời gian

| Kiểu Java | Biểu diễn | Khi phù hợp |
|---|---|---|
| `Instant` | Một thời điểm tuyệt đối trên trục thời gian UTC | Log sự kiện, điều kiện temporal join, so sánh phạm vi |
| `LocalDate` | Ngày trên lịch, không có giờ và timezone | Nhãn ngày báo cáo, ngày nghiệp vụ |
| `ZonedDateTime` | Ngày giờ cùng timezone/zone rules | Xác định đầu ngày địa phương, lịch, DST |
| `LocalDateTime` | Ngày giờ địa phương không mang offset/zone | Giá trị lịch trước khi gắn vùng thời gian; không tự xem là instant |
| `Duration` | Khoảng thời gian chính xác trên trục instant | “5 phút sau sự kiện” |
| `Period` | Khoảng theo ngày/tháng/năm của lịch | “Tháng tiếp theo”, “ngày tiếp theo” theo lịch |

Giá trị `2026-11-29T00:00` của `LocalDateTime` **không** xác định duy nhất một instant nếu chưa biết timezone. Khi các worker chạy ở các múi giờ khác nhau, không được dùng timezone mặc định của JVM để quyết định biên ngày nghiệp vụ.

### Ngày địa phương có thể không dài đúng 24 giờ

Khi một vùng thời gian áp dụng DST, một ngày có thể dài 23 hoặc 25 giờ. Vì vậy khoảng ngày phải tạo bằng **đầu ngày hôm nay** và **đầu ngày mai theo timezone đó**, không mặc định `start.plus(Duration.ofHours(24))`.

Đối với múi giờ `Asia/Ho_Chi_Minh` hiện hành không có DST, hai cách có thể trùng cho các ngày thông thường; nhưng kiến trúc áp dụng cho nhiều nước vẫn nên theo quy tắc lịch địa phương.

## 7. Java 17: kiểm tra khoảng thời gian và ngày nghiệp vụ

Ví dụ độc lập, đặt trong file `TimeBoundaryDemo.java`. Nó phân biệt một khoảng thời điểm `[start,end)` với một ngày lịch trong timezone cụ thể:

~~~java
import java.time.Duration;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import java.util.Objects;

public final class TimeBoundaryDemo {

    record TimeRange(Instant start, Instant end) {
        TimeRange {
            Objects.requireNonNull(start, "start");
            Objects.requireNonNull(end, "end");
            if (start.isAfter(end)) {
                throw new IllegalArgumentException("start after end");
            }
        }

        boolean isEmpty() {
            return start.equals(end);
        }

        boolean contains(Instant point) {
            Objects.requireNonNull(point, "point");
            return !point.isBefore(start) && point.isBefore(end);
        }

        boolean overlaps(TimeRange other) {
            if (isEmpty() || other.isEmpty()) {
                return false;
            }
            return start.isBefore(other.end)
                    && other.start.isBefore(end);
        }
    }

    static TimeRange calendarDay(LocalDate date, ZoneId zone) {
        Objects.requireNonNull(date, "date");
        Objects.requireNonNull(zone, "zone");

        Instant start = date.atStartOfDay(zone).toInstant();
        Instant end = date.plusDays(1).atStartOfDay(zone).toInstant();

        return new TimeRange(start, end);
    }

    public static void main(String[] args) {
        ZoneId vietnam = ZoneId.of("Asia/Ho_Chi_Minh");
        LocalDate date = LocalDate.of(2026, 11, 29);
        TimeRange day = calendarDay(date, vietnam);

        System.out.println(day.start());
        // 2026-11-28T17:00:00Z
        System.out.println(day.end());
        // 2026-11-29T17:00:00Z

        System.out.println(day.contains(day.start())); // true
        System.out.println(day.contains(day.end()));   // false
        System.out.println(
                day.contains(day.end().minusNanos(1))); // true

        TimeRange nextDay =
                calendarDay(date.plusDays(1), vietnam);
        System.out.println(day.overlaps(nextDay)); // false
        System.out.println(day.end().equals(nextDay.start())); // true

        ZoneId newYork = ZoneId.of("America/New_York");
        TimeRange dstStart = calendarDay(
                LocalDate.of(2026, 3, 8), newYork);
        TimeRange dstEnd = calendarDay(
                LocalDate.of(2026, 11, 1), newYork);

        System.out.println(Duration.between(
                dstStart.start(), dstStart.end()).toHours()); // 23
        System.out.println(Duration.between(
                dstEnd.start(), dstEnd.end()).toHours());     // 25
    }
}
~~~

Thời điểm đầu ngày ở Việt Nam ngày 29/11/2026 tương ứng `17:00Z` ngày 28/11; cuối ngày ở `17:00Z` ngày 29/11. Sự kiện đúng bằng thời điểm đầu ngày sau **không thuộc** ngày trước, tránh trùng báo cáo khi ghép nhiều ngày.

Ví dụ ngày 8/3 và 1/11 năm 2026 ở New York minh họa thời gian DST theo bộ quy tắc múi giờ thông dụng. Khi kiểm thử hệ thống cần dùng đúng phiên bản dữ liệu timezone được triển khai; quy định luật DST có thể thay đổi theo chính sách địa phương.

### Không suy ra độ dài khoảng bằng “số mốc nhãn”

Khoảng thời gian `[10:00,11:00)` có thời lượng **1 giờ**, dù có vô số mốc nhỏ hơn giây trong cách biểu diễn liên tục. “Số phút trong khoảng” phải định nghĩa theo cách chia phút, ví dụ các cửa sổ 1 phút là 60 cửa sổ. Số lượng bản ghi sự kiện trong khoảng phụ thuộc dữ liệu, không thể suy ra từ `Duration.between`.

## 8. Cửa sổ thời gian trong streaming: biên là quy tắc phân nhóm

Một hệ thống tổng hợp sự kiện theo cửa sổ **tumbling 5 phút** thường dùng các khoảng:

~~~text
[10:00,10:05)
[10:05,10:10)
[10:10,10:15)
~~~

Dữ liệu:

| Event ID | Event time | Cửa sổ |
|---|---|---|
| E1 | 10:00:00.000 | `[10:00,10:05)` |
| E2 | 10:04:59.999 | `[10:00,10:05)` |
| **E3** | **10:05:00.000** | **`[10:05,10:10)`** |
| E4 | 10:09:59.999 | `[10:05,10:10)` |
| **E5** | **10:10:00.000** | **`[10:10,10:15)`** |

Nếu một worker dùng `<= end` còn worker khác dùng `< end`, E3 có thể được đếm hai lần hoặc bỏ sót tùy cách routing. Cần thống nhất biên ngay ở **window assigner**, không sửa ở bước tính tổng cuối.

### Tính cửa sổ theo epoch

Với thời lượng cố định `sizeMillis > 0` và các cửa sổ neo theo epoch UTC:

~~~text
windowStart = floorDiv(eventEpochMillis, sizeMillis) * sizeMillis
windowEnd   = windowStart + sizeMillis
window      = [windowStart, windowEnd)
~~~

Trong Java:

~~~java
long sizeMillis = Duration.ofMinutes(5).toMillis();
long epochMillis = eventTime.toEpochMilli();

long startMillis = Math.floorDiv(epochMillis, sizeMillis)
        * sizeMillis;
long endMillis = Math.addExact(startMillis, sizeMillis);

Instant windowStart = Instant.ofEpochMilli(startMillis);
Instant windowEnd = Instant.ofEpochMilli(endMillis);
~~~

Đây là **đoạn mã minh họa** giả định `eventTime` đã tồn tại và thuộc miền có thể chuyển sang epoch millisecond. Cần kiểm soát miền biểu diễn và phép toán tràn khi xử lý timestamp cực trị.

Dùng `Math.floorDiv` thay cho phép chia nguyên `/` khi có timestamp **trước epoch**: phép chia nguyên Java cắt về 0, có thể phân loại sai cửa sổ âm. Ví dụ `-1 / 300000 == 0` trong phép chia nguyên, nhưng sự kiện ở thời điểm `-1 ms` phải thuộc cửa sổ `[-300000,0)`.

Nếu window theo **ngày/tháng lịch** thay vì thời lượng cố định, phải sử dụng `ZoneId`, `LocalDate`/`ZonedDateTime` và lịch nghiệp vụ; không dùng công thức epoch/86.400.000 ms để mô hình mọi ngày có DST.

### Sliding và session window

- **Sliding window**: một sự kiện có thể thuộc **nhiều cửa sổ** theo chủ đích. Ví dụ cửa sổ 10 phút trượt mỗi 5 phút có chồng lấn. Không được dùng bất biến “mỗi sự kiện vào đúng một cửa sổ” cho sliding windows.
- **Session window**: các phiên được hình thành theo khoảng gián đoạn hoạt động (*inactivity gap*), có thể **gộp** khi sự kiện đến muộn xuất hiện ở giữa. Quy tắc biên và điều kiện gộp phải theo framework/hợp đồng, không suy ra từ tumbling.
- **Tumbling window**: nếu các cửa sổ liên tiếp không chồng lấn và bao phủ miền timestamp được quan tâm, mỗi event time hợp lệ được gán đúng **một** cửa sổ.

Một dấu bằng sai ở biên có thể làm tổng một cửa sổ tăng và cửa sổ khác giảm, nhưng **tổng toàn ngày vẫn không đổi**, khiến kiểm thử chỉ đối soát tổng toàn ngày không phát hiện lỗi.

## 9. Biên cửa sổ khác với watermark và “đến muộn”

Cần phân biệt ba khái niệm:

1. **Membership**: event time `t` có thuộc cửa sổ `[start,end)` không?
2. **Watermark**: engine đánh giá tiến độ event time tới đâu, theo chính sách và dữ liệu nguồn.
3. **Allowed lateness/retention**: event đến sau khi cửa sổ đã có kết quả thì được sửa/công bố đến khi nào?

Ví dụ, E3 có event time đúng `10:05:00` và được nhận lúc `10:08`. Nó **vẫn thuộc** cửa sổ `[10:05,10:10)` vì membership dựa trên event time, không dựa vào processing time. Nếu E3 đến muộn so với tiến độ watermark/cửa sổ đã chốt, hệ thống có thể cập nhật, gửi side output hoặc loại theo chính sách, nhưng không được tự chuyển E3 sang cửa sổ khác chỉ vì đến trễ.

### Không nhầm “end exclusive” với “khi nào phát kết quả”

Với cửa sổ `[10:00,10:05)`, event time đúng `10:05` **không thuộc cửa sổ**. Điều đó không có nghĩa một engine luôn phát kết quả đúng khi đồng hồ tường chạm 10:05. Trigger và điều kiện hoàn tất phụ thuộc watermark, trạng thái nguồn, allowed lateness và cơ chế của framework.

Một số framework biểu diễn thời điểm tối đa trong cửa sổ ở độ chính xác mili giây là `end - 1 ms`; một engine khác có thể dùng trực tiếp biên `end` hoặc tick/time precision khác để kích hoạt. **Không tự sao chép công thức trigger từ engine này sang engine khác**; hợp đồng membership `[start,end)` và điều kiện timer của framework cần được kiểm tra độc lập.

### State TTL và dữ liệu muộn

Nếu một cửa sổ còn có thể nhận sự kiện đến muộn, phải giữ đủ state để sửa kết quả. Đặt TTL đúng bằng thời lượng cửa sổ 5 phút không đương nhiên đủ, vì độ trễ mạng/broker, out-of-order và thời gian phục hồi có thể dài hơn.

Cần thiết kế:

- Khi nào một kết quả là **provisional**?
- Khi nào là **final**?
- Bản ghi sau mốc cuối có vào side output hoặc đối soát không?
- Sink nhận sửa đổi bằng **upsert/retraction** hay chỉ append?
- Có giữ ID/version để retry không đếm trùng?
- Khi một partition idle, watermark tổng có thể bị giữ lại ra sao?

Watermark là một đánh giá tiến độ có điều kiện, không chứng minh tuyệt đối rằng không còn dữ liệu phát sinh trước thời điểm đó.

## 10. SQL: `BETWEEN` gồm cả hai đầu, lọc thời gian nên cẩn thận

Trong SQL, `BETWEEN a AND b` theo ngữ nghĩa chuẩn là **bao gồm cả hai biên** (tương đương `x >= a AND x <= b` với giá trị không null):

~~~sql
-- Hai biên đều đóng:
SELECT *
FROM orders
WHERE amount BETWEEN 100 AND 500;

-- Biên phải mở:
SELECT *
FROM orders
WHERE amount >= 100
  AND amount < 500;
~~~

Hai truy vấn khác nhau ở giá trị đúng **500**. Nếu có hai bậc `[0,100]` và `[100,500]`, đơn hàng `amount=100` sẽ thuộc cả hai. Với phân hoạch bậc, nên dùng khoảng nửa mở hoặc một chính sách ưu tiên rõ ràng.

### SQL cho ngày nghiệp vụ

Giả sử cột `occurred_at` lưu thời điểm đã chuẩn hóa (UTC hoặc kiểu timestamp có ngữ nghĩa rõ). Để lấy sự kiện trong ngày 29/11/2026 theo giờ Việt Nam, hai biên instant là `2026-11-28T17:00:00Z` và `2026-11-29T17:00:00Z`:

~~~sql
SELECT *
FROM events
WHERE occurred_at >= :day_start_in_utc
  AND occurred_at <  :next_day_start_in_utc;
~~~

Các tham số phải được binding bằng đúng **kiểu timestamp** của DB/driver và đúng instant; không gửi chuỗi có timezone mơ hồ. Quy tắc áp dụng được cho ngày 23/25 giờ khi tính biên từ `LocalDate.atStartOfDay(zone)`.

**Tránh:**

~~~sql
-- Dễ sót phần giây nhỏ hơn khi dữ liệu có độ chính xác cao:
WHERE occurred_at BETWEEN '2026-11-29 00:00:00'
                      AND '2026-11-29 23:59:59'
~~~

Ngoài rủi ro biên phải, ví dụ trên còn thiếu timezone nên có thể chọn sai ngày khi DB/session dùng vùng giờ khác.

### Điều kiện null và tối ưu truy vấn

`WHERE x >= a AND x < b` không chọn những hàng có `x IS NULL`, vì so sánh với NULL không tạo TRUE trong SQL. Nếu dữ liệu thiếu cần được kiểm toán, phải đếm/định tuyến riêng, không mặc định cho rằng chúng ở ngoài khoảng nghiệp vụ.

Đặt phép biến đổi lên cột, ví dụ `DATE(occurred_at) = ...`, có thể làm DB khó tận dụng một số index so với **range predicate trên cột gốc**; hiệu quả thực tế phụ thuộc engine và index chức năng. Với dữ liệu lớn, nên ưu tiên cách viết có thể tận dụng index phù hợp và đo bằng execution plan.

## 11. Ghép theo khoảng: điều kiện biên quyết định cardinality

Khoảng thời gian xuất hiện trong **temporal join**, chẳng hạn chọn giá sản phẩm có hiệu lực khi đơn hàng phát sinh. Bảng lịch sử:

| SKU | validFrom | validTo | unitPrice |
|---|---|---|---:|
| PEN | 10:00 | 11:00 | 100 |
| PEN | 11:00 | 12:00 | 120 |

Với các khoảng `[validFrom,validTo)`:

- Đơn lúc `10:59:59.999` dùng giá 100.
- Đơn lúc **11:00:00** dùng giá **120**.
- Không có đơn nào đúng 11:00 bị join vào **cả hai** phiên bản giá.

~~~sql
SELECT o.order_id, p.unit_price
FROM orders AS o
JOIN price_versions AS p
  ON p.sku = o.sku
 AND p.valid_from <= o.occurred_at
 AND o.occurred_at < p.valid_to;
~~~

Nếu phiên bản giá cuối có `valid_to IS NULL` theo nghĩa “không giới hạn”, phải thể hiện nhánh đó trong điều kiện. Nếu hai phiên bản có khoảng chồng lấn, một đơn có thể ghép nhiều giá; cần ngăn overlap bằng ràng buộc dữ liệu hoặc xử lý xung đột có kiểm toán.

### Kiểm tra hai khoảng giao nhau

Với hai khoảng **nửa mở không rỗng** `A=[aStart,aEnd)` và `B=[bStart,bEnd)`:

~~~text
A overlaps B
    iff aStart < bEnd AND bStart < aEnd
~~~

Ví dụ:

| A | B | Giao nhau? |
|---|---|---|
| `[10,20)` | `[15,25)` | Có: `[15,20)` |
| `[10,20)` | `[20,30)` | **Không**, chỉ chạm nhau |
| `[10,20)` | `[5,10)` | Không |
| `[10,20)` | `[10,20)` | Có |
| `[10,10)` | `[5,15)` | Không — A rỗng |

Nếu hai đầu **đều đóng**, hai khoảng `[10,20]` và `[20,30]` có giao tại điểm 20. Vì vậy điều kiện overlap cũng phải đổi theo quy tắc biên; không áp dụng máy móc công thức nửa mở.

Với temporal join dữ liệu đến không theo thứ tự, việc có điều kiện khoảng đúng chưa đủ: hệ thống còn phải chờ bản ghi đối tác đến muộn và giữ state đủ lâu. Chính sách watermark/TTL và checkpoint không thể suy ra chỉ từ `<` hoặc `<=`.

## 12. Batch: cutoff và phân trang phải thống nhất quy tắc biên

Giả sử pipeline chạy hai đợt trong ngày:

~~~text
Batch 1: [00:00,12:00)
Batch 2: [12:00,24:00)
~~~

Sự kiện đúng 12:00 nằm **chỉ trong Batch 2**. Khi nối hai đợt, phạm vi là `[00:00,24:00)`, không có lỗ trống hoặc chồng lấn.

Nếu Batch 1 dùng `<=12:00` còn Batch 2 dùng `>=12:00`, cùng sự kiện có thể bị ghi hai lần. Nếu Batch 2 lại dùng `>12:00`, sự kiện ở đúng mốc sẽ bị bỏ qua.

### Cutoff dùng event time hay ingestion time?

Cần chọn rõ:

- **Cutoff theo event time:** lấy sự kiện xảy ra trong `[start,end)`, dù có thể đến sau `end`. Muốn batch hoàn chỉnh phải có chính sách chờ/đối soát dữ liệu đến muộn.
- **Cutoff theo ingestion time:** lấy sự kiện hệ thống nhận trong `[start,end)`. Cách này không đồng nghĩa báo cáo đầy đủ các sự kiện phát sinh trong kỳ.
- **Snapshot/cursor theo source position:** nếu cần tái hiện chính xác lần đọc, có thể phải lưu offset/sequence number hoặc snapshot ID ngoài điều kiện thời gian.

Nếu sử dụng timestamp làm cursor phân trang theo keyset, **chỉ riêng timestamp không đủ** khi có nhiều bản ghi cùng thời điểm:

~~~text
(occurredAt, eventId) > (lastOccurredAt, lastEventId)
~~~

Điều kiện trên biểu diễn thứ tự từ điển cho cặp khóa trong một cơ sở dữ liệu hỗ trợ so sánh tuple. Với API không hỗ trợ, dùng điều kiện tương đương `occurredAt > lastTime OR (occurredAt = lastTime AND eventId > lastId)`. Đây là ví dụ **cursor tiến qua từng bản ghi**, khác với phân hoạch thời gian `[start,end)`; không được dùng `occurredAt > lastTime` vì sẽ bỏ sót bản ghi cùng timestamp.

### Nhận diện đã hoàn tất

Batch chỉ có thể ghi kết quả cuối khi **toàn phạm vi snapshot được đọc và đầu ra đã commit**. Một lần đọc không có bản ghi không tự chứng minh rằng mọi dữ liệu event time trong khoảng đã đến nguồn; cần hợp đồng nguồn và mốc đóng snapshot.

## 13. Phân tán: biên là một phần của partitioning contract

Một tập đầu vào có thể được chia theo khoảng:

~~~text
Worker A: keys in [0, 100)
Worker B: keys in [100, 200)
Worker C: keys in [200, 300)
~~~

Khi mọi worker cùng dùng quy tắc nửa mở, giá trị `100` chỉ vào B; `200` chỉ vào C. Với **range partitioning**, phải lưu đúng schema của khoảng và version của ranh giới phân hoạch.

Các lỗi phân tán thường gặp:

| Lỗi | Hậu quả |
|---|---|
| Một worker dùng `<=end`, worker kế dùng `>=start` | Trùng dữ liệu tại biên |
| Một worker dùng `<start` thay `<=start` | Mất dữ liệu đúng biên |
| Mỗi worker dùng timezone mặc định khác nhau | Biên ngày/cửa sổ lệch nhau |
| Worker A lưu microsecond, B lưu millisecond | Làm tròn timestamp có thể chuyển event sang khoảng khác |
| Kích thước cửa sổ hoặc epoch anchor khác nhau | Cùng event có `windowId` khác |
| Dùng phép chia nguyên cắt về 0 cho timestamp âm | Sai window của sự kiện trước epoch |
| Đổi partition bounds khi retry mà không version | Có thể đọc lại hoặc bỏ sót phạm vi |
| Duplicate sau crash được “chữa” bằng điều kiện biên | Chỉ che một phần lỗi; vẫn cần idempotency và checkpoint |

### Ranh giới, phân vùng và số lượng đầu ra

Đối với **tumbling windows/partitions không chồng lấn** trên miền được bao phủ:

~~~text
sum(records_in_each_partition) = total_valid_records
~~~

Bất biến này chỉ đúng nếu mọi bản ghi hợp lệ được gán **đúng một** partition và không có duplicate/replay ngoài chính sách. Với **sliding window**, một sự kiện có thể thuộc nhiều cửa sổ theo chủ đích, nên tổng số bản ghi trên từng cửa sổ có thể lớn hơn số sự kiện duy nhất.

### Không chỉ cần đúng tổng toàn cục

Một lỗi biên có thể làm chuyển 1 sự kiện từ cửa sổ trước sang cửa sổ sau: tổng doanh thu toàn ngày vẫn đúng nhưng **báo cáo theo phút sai**. Do đó, kiểm thử phải so **window ID, event ID, count và aggregate theo từng khoảng**, không chỉ so tổng chung.

## 14. Lọc và tổng hợp: bậc số phải không chồng lấn ngoài ý muốn

Giả sử tính số lượng đơn theo giá trị:

| Mức | Khoảng đề xuất |
|---|---|
| Nhỏ | `[0,100)` |
| Trung bình | `[100,500)` |
| Lớn | `[500,+∞)` |

Một đơn `amount=100` chỉ thuộc mức trung bình; `amount=500` chỉ thuộc mức lớn.

Với Java Stream API:

~~~java
import java.math.BigDecimal;
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

record Sale(String id, BigDecimal amount) {}

static String tier(BigDecimal value) {
    if (value == null) {
        return "UNKNOWN";
    }
    if (value.signum() < 0) {
        return "INVALID";
    }
    if (value.compareTo(new BigDecimal("100")) < 0) {
        return "SMALL";
    }
    if (value.compareTo(new BigDecimal("500")) < 0) {
        return "MEDIUM";
    }
    return "LARGE";
}
~~~

Đây là **đoạn phương thức minh họa để đặt trong lớp Java**, không phải một tệp chạy độc lập. Sau khi normalize/validate đầu vào, có thể tính:

~~~java
Map<String, Long> counts = sales.stream()
        .collect(Collectors.groupingBy(
                sale -> tier(sale.amount()),
                Collectors.counting()));
~~~

Nếu ngành nghiệp vụ không cho phép amount null hoặc âm, các trường hợp `UNKNOWN/INVALID` cần được đưa sang nhánh quarantine hoặc dừng xử lý; tên nhóm chỉ dùng để minh họa việc **không làm mất dấu dữ liệu sai**.

### Kiểm thử bậc với tập giá trị nhỏ

~~~text
Input: [0, 99.99, 100.00, 499.99, 500.00]
SMALL:   2
MEDIUM:  2
LARGE:   1
~~~

Khi đổi ngưỡng trong tương lai, cần version hóa chính sách. Nếu batch A dùng `100` còn batch B dùng `120`, một bản ghi ở giá 110 có thể bị phân loại khác, dù cả hai đều dùng khoảng nửa mở đúng cú pháp.

## 15. Dữ liệu thiếu, null và điều kiện không xác định

Một giá trị `null` **không nằm trong khoảng nào** theo phép so sánh Java thông thường — vì không thể so sánh nếu không có giá trị. Nhưng không nên coi tất cả null là `false` rồi âm thầm loại:

| Dữ liệu | Tình trạng | Hành vi phù hợp tùy hợp đồng |
|---|---|---|
| `amount=100` | Biên hợp lệ | Đưa vào đúng một bậc |
| `amount=null` | Giá trị chưa xác định | Quarantine/UNKNOWN, không ép 0 |
| Thiếu khóa `amount` trong JSON | Có thể sai schema | Validation theo schema version |
| `amount="abc"` | Sai kiểu | Reject/quarantine |
| `amount=-10` | Có số nhưng ngoài dải cho phép | Validation lỗi nghiệp vụ hoặc nhóm riêng |
| `occurredAt=null` | Thiếu thời điểm nghiệp vụ | Không tự gắn vào cửa sổ hiện tại |
| Timestamp chưa gắn timezone | Thời điểm mơ hồ | Parse theo hợp đồng; không tự dùng giờ máy |
| Khoảng `start > end` | Điều kiện không hợp lệ | Dừng/quarantine thay vì tự đảo biên |

Trong SQL, phép so sánh với `NULL` cho kết quả UNKNOWN; bộ lọc `WHERE` chỉ giữ các hàng thỏa TRUE. Nếu cần quan sát số lượng dữ liệu sai, lưu các counter `records_seen`, `records_valid`, `records_outside_range`, `records_missing_value` và `records_rejected`.

Không dùng default `0` cho null amount hoặc default `Instant.now()` cho timestamp thiếu trừ khi hợp đồng nghiệp vụ cho phép rõ ràng. Một giá trị “bù” được tạo ra có thể đúng cú pháp khoảng nhưng **sai thực tế**.

## 16. Điều kiện biên và sai số phép tính

Không phải lúc nào giá trị nguồn cũng được tính chính xác bằng số nguyên/decimal. Ví dụ một hệ thống đo thời gian hoặc khoảng cách bằng số thực dấu phẩy động.

### So sánh phép tính với ngưỡng

~~~java
double calculated = 0.1 + 0.2;
System.out.println(calculated == 0.3); // false
~~~

Lý do là biểu diễn nhị phân của các số thập phân không phải luôn chính xác. Nếu ngưỡng là 0.3 và quy tắc yêu cầu bao gồm điểm biên, phép so sánh trên dữ liệu `double` cần **chính sách độ chính xác**: dùng `BigDecimal` phù hợp, lượng tử hóa về đơn vị đo được công bố hoặc thiết kế tolerance với ý nghĩa nghiệp vụ cụ thể.

**Không** thể tự thêm một epsilon cố định cho mọi khoảng. Ví dụ nếu dải A kết thúc ở 100 với tolerance +0.01 còn dải B bắt đầu ở 100 với tolerance -0.01, vùng chồng lấn có thể khiến cùng dữ liệu thuộc hai dải.

### Làm tròn phải xảy ra theo một thứ tự được định nghĩa

Giả sử `amount=99.995`, bậc trung bình bắt đầu ở 100:

- Nếu **so sánh số gốc**, amount thuộc bậc nhỏ.
- Nếu **làm tròn đến 2 chữ số thập phân theo HALF_UP** trước khi so sánh, amount thành 100.00 và thuộc bậc trung bình.

Hai kết quả đều có thể nhất quán với **hai hợp đồng khác nhau**. Pipeline phải định nghĩa số liệu được lượng tử hóa ở đâu, dùng quy tắc rounding nào và bảo toàn giá trị gốc để kiểm toán khi cần. Đừng làm tròn một lần ở Java và một lần khác ở SQL với hai quy tắc không khớp.

## 17. Hiệu năng, state và điều tiết tải khi chia theo khoảng

Các điều kiện biên sai làm ảnh hưởng tính đúng; cách **áp dụng** điều kiện cũng ảnh hưởng tài nguyên.

| Tình huống | Rủi ro | Cách thiết kế |
|---|---|---|
| Lọc dữ liệu lớn theo ngày | Đọc quá nhiều nếu biến đổi cột trong query | Biên đã tính sẵn, range predicate, index/partition pruning |
| Nhiều cửa sổ streaming mở đồng thời | State tăng khi lateness lớn | TTL và watermark phù hợp, đo state |
| Cửa sổ không đều lưu lượng | Hot partition, worker quá tải | Phân hoạch/aggregation có kiểm soát |
| Dữ liệu bị replay ở biên batch | Tăng double count | Dùng snapshot/cursor idempotent |
| Giá trị sai/null dồn vào một “khoảng UNKNOWN” | Tăng tải nhánh lỗi hoặc hot key | Quarantine có hạn mức, metrics và backpressure |
| Ranh giới phân hoạch thay đổi | Một phần dữ liệu được xử lý lại hoặc mất | Version partition scheme và checkpoint rõ ràng |
| Điều kiện khoảng được áp dụng quá muộn | Join/shuffle nhân dữ liệu không cần thiết | Lọc sớm khi giữ nguyên ngữ nghĩa nghiệp vụ |

Với batch có thể áp dụng filter ở nguồn để giảm dữ liệu; với streaming liên tục cần quan sát **watermark lag, queue depth, state bytes, output commit latency**. Không “tối ưu” bằng cách rút ngắn window/TTL hoặc đổi `<=` thành `<` nếu điều đó làm sai hợp đồng.

## 18. Bộ kiểm thử bắt buộc cho điểm biên

Thử **trước biên, đúng biên và sau biên** là cách kiểm chứng cơ bản. Với dải `[100,500)`:

| Giá trị thử | Kết quả |
|---:|---|
| 99.99 | Không thuộc |
| **100.00** | **Thuộc** |
| 100.01 | Thuộc |
| 499.99 | Thuộc |
| **500.00** | **Không thuộc** |
| 500.01 | Không thuộc |
| null | Không so sánh; xử lý nhánh thiếu dữ liệu |

### Ma trận kiểm thử số và thời gian

| Ca thử | Dữ liệu | Kỳ vọng |
|---|---|---|
| Khoảng đóng | `[10,20]` với x=10 và x=20 | Cả hai đều thuộc |
| Nửa mở | `[10,20)` với x=10 và x=20 | Chỉ x=10 thuộc |
| Khoảng mở trái | `(10,20]` với x=10 và x=20 | Chỉ x=20 thuộc |
| Biên bằng nhau | `[10,10)` | Rỗng |
| Khoảng một điểm | `[10,10]` | Chứa đúng 10 |
| Biên đảo | `start=20,end=10` | Bị từ chối hoặc trạng thái lỗi rõ |
| Giá trị cực đại | `Long.MAX_VALUE` | Không tràn bởi `end+1` |
| BigDecimal scale | `100.0` và `100.00` | Cùng vị trí trên biên theo `compareTo` |
| NaN/vô hạn | `Double.NaN`, `Infinity` | Theo chính sách validation |
| DST | Ngày chuyển giờ địa phương | Biên hai ngày liên tiếp liên tục, không mặc định 24h |
| End-of-day | Sự kiện `23:59:59.999999` | Thuộc ngày, không bị bỏ vì độ chính xác |
| Đúng đầu ngày kế tiếp | `nextDayStart` | Không thuộc ngày trước |
| Window boundary | Event time đúng `10:05` | Thuộc cửa sổ bắt đầu 10:05 |
| Trước epoch | Timestamp epoch `-1ms` | Thuộc cửa sổ âm qua `floorDiv` |
| Hai khoảng chạm | `[0,10)` và `[10,20)` | Không overlap |
| Hai khoảng giao | `[0,10)` và `[9,20)` | Giao `[9,10)` |
| Khoảng rỗng giao khoảng khác | `[10,10)` và `[5,15)` | Không overlap |
| Phân hoạch 3 worker | Ranh giới 100 và 200 | Mỗi bản ghi đúng một worker |
| Sliding window | Một sự kiện trong hai cửa sổ hợp lệ | Được tính ở cả hai **theo chủ đích** |
| SQL BETWEEN | x=500 với `BETWEEN 100 AND 500` | Có — khác `x<500` |
| Timestamp trùng ở pagination | Nhiều ID cùng timestamp | Không bỏ sót nhờ khóa phụ cursor |
| Dữ liệu đến muộn | Event time trước watermark | Membership đúng, late handling theo policy |
| Sink lỗi khi batch cuối | Đúng mốc cuối kỳ | Retry không double count/mất dữ liệu |

### Kiểm tra tính bao phủ không chồng lấn

Với các cửa sổ nửa mở liền nhau `[a,b)`, `[b,c)`, `[c,d)`, trên miền `[a,d)`:

~~~text
Mỗi giá trị hợp lệ được phân vào đúng 1 cửa sổ.
Số bản ghi toàn miền = tổng số bản ghi trong các cửa sổ.
~~~

Điều kiện trên cần giả định không có duplicate/replay và không có event bị reject/late-drop. Nếu có nhánh lỗi, cộng những nhánh đó vào đối soát; nếu sliding windows, thay bất biến bằng đúng quy tắc membership của từng cửa sổ.

Một bộ property-based test có thể sinh nhiều biên với `a<=b<=c`, rồi xác nhận khoảng `[a,b)` không overlap `[b,c)` và hợp của chúng bằng `[a,c)`. Với timestamp, thử thêm dữ liệu ở mức nanosecond hoặc độ chính xác nhỏ nhất của nguồn/DB.

## 19. Các lỗi triển khai thường gặp

1. **Nhầm `<` với `<=` tại ranh giới.** Tạo trùng hoặc mất bản ghi.
2. **Dùng `BETWEEN` cho khoảng nửa mở.** SQL `BETWEEN` bao gồm cả hai biên.
3. **Lấy “cuối ngày” là 23:59:59.** Bỏ sót phần nhỏ hơn giây.
4. **Cộng “epsilon thời gian” tùy ý vào biên phải.** Không bền khi DB dùng độ chính xác khác.
5. **Chuyển `[a,b]` thành `[a,b+1)` ở giới hạn kiểu số.** Có thể overflow.
6. **Không định nghĩa trường hợp `start=end`.** Dễ tạo cửa sổ 0 độ dài được đếm nhầm.
7. **Không kiểm tra `start>end`.** Khoảng đảo có thể do dữ liệu lỗi.
8. **Lấy UTC midnight làm đầu ngày địa phương.** Phân sai ngày nghiệp vụ.
9. **Cộng 24 giờ để lấy “đầu ngày mai” trong vùng có DST.** Sai ở ngày chuyển giờ.
10. **Dùng phép chia nguyên `/` cho epoch âm.** Gán sai cửa sổ trước năm 1970.
11. **So sánh `BigDecimal.equals` như so sánh giá trị số học.** Khác scale có thể cho kết quả sai ý nghĩa.
12. **Không xử lý NaN, null và dữ liệu sai kiểu.** Bản ghi biến mất không rõ lý do.
13. **Tự chuyển event đến muộn sang cửa sổ processing-time.** Làm sai event-time aggregate.
14. **Hiểu end exclusive là trigger phát window.** Trigger phụ thuộc watermark/framework.
15. **Join hai phiên bản hiệu lực với biên đóng cả hai.** Giao dịch đúng điểm đổi giá có thể nhân đôi.
16. **Phân trang chỉ theo timestamp `> lastTime`.** Bỏ sót nhiều hàng có cùng timestamp.
17. **Đổi quy tắc biên giữa worker và batch chạy lại.** Mất tính tái lập.
18. **Chỉ kiểm tra tổng chung mà bỏ kiểm tra từng cửa sổ.** Lỗi chuyển dữ liệu giữa các khoảng có thể bị che giấu.

## 20. Checklist thiết kế khoảng số và thời gian

- [ ] Đã xác định kiểu khoảng `[a,b]`, `[a,b)`, `(a,b]` hoặc `(a,b)` **theo hợp đồng nghiệp vụ**.
- [ ] Đã xác định quy tắc cho biên bằng nhau, khoảng đảo, khoảng rỗng và biên không giới hạn.
- [ ] Với số, đã chọn kiểu dữ liệu, độ chính xác, scale/rounding, overflow và chính sách NaN/vô hạn.
- [ ] Với thời gian, đã phân biệt `Instant`, ngày lịch, timezone, event time, ingestion time và processing time.
- [ ] Khoảng ngày dùng `[startOfDay,startOfNextDay)` trong zone nghiệp vụ, không tính “23:59:59”.
- [ ] Window assigner, temporal join, batch cutoff, pagination và query SQL đều dùng đúng toán tử biên.
- [ ] Đã kiểm tra sự kiện đúng start, đúng end, ngay trước/sau end và trường hợp nhiều sự kiện cùng timestamp.
- [ ] Có quy tắc cho null/missing/sai kiểu, không âm thầm ép null thành 0 hoặc giờ hiện tại.
- [ ] Với batch, có phạm vi snapshot, cutoff, tiến độ nguồn và ghi sink idempotent.
- [ ] Với streaming, membership theo event time độc lập trigger, watermark, lateness, TTL và retraction/upsert.
- [ ] Với phân tán, partition bounds và timezone/precision nhất quán, có policy version khi thay đổi.
- [ ] Đã kiểm chứng không trùng/không mất ở ranh giới, cộng đối soát các nhánh lỗi, late event và replay.
- [ ] Có metric cho lỗi tại biên, bản ghi thiếu timestamp, window lag, state size và commit failure.

**Ghi nhớ:** Điểm biên là một phần của **hợp đồng dữ liệu**, không chỉ là ký tự `<` hoặc `<=` trong mã. Khoảng nửa mở `[start,end)` là lựa chọn hữu ích cho phân vùng và cửa sổ không chồng lấn, nhưng chỉ đúng khi thống nhất trên toàn pipeline. Trong DATA_PROCESSING, cần kết hợp quy tắc biên với kiểu số, độ chính xác thời gian, timezone, trạng thái nguồn, watermark, checkpoint và kiểm thử đúng biên để kết quả batch, streaming và phân tán **không mất, không đếm trùng và có thể tái lập**.
