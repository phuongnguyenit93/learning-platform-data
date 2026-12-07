# Hợp thành điều kiện kiểm tra và tiêu chí sắp xếp

Trong một ứng dụng thực tế, tìm kiếm thường không chỉ là **“điểm đạt ít nhất 80”** hoặc **“sắp theo tên”**. Người dùng có thể yêu cầu đồng thời: ứng viên **đang sẵn sàng**, **đủ kinh nghiệm**, **có các kỹ năng bắt buộc**, **thuộc nhóm điểm tốt**; sau khi lọc, danh sách phải ưu tiên **điểm cao**, nếu bằng điểm thì xét **kinh nghiệm**, nếu vẫn bằng thì xét **tên** và cuối cùng dùng **mã định danh** để kết quả không mơ hồ.

Viết tất cả điều kiện trong một vòng lặp khổng lồ dễ dẫn đến mã khó thử, thứ tự sắp xếp sai, hiệu ứng ẩn và việc thêm tiêu chí mới phá những tiêu chí đã có. Phong cách lập trình hàm cung cấp cách tiếp cận khác: coi **điều kiện kiểm tra** là những hàm `T → boolean`, coi **bộ so sánh** là một quan hệ thứ tự trên `T`, rồi **hợp thành** các phép biến đổi nhỏ, xác định, không sửa dữ liệu đầu vào.

Bài thuộc chương **Thực hành** của module **FUNCTIONAL_PROGRAMMING**. Bạn sẽ vận dụng hàm thuần, dữ liệu bất biến, hàm bậc cao, hợp thành và lazy evaluation trong Java; đồng thời phân biệt cách dùng thực tế của `Predicate`, `Comparator`, `Stream` với những khái niệm trừu tượng như Functor/Monad. Bài tập tập trung vào **một quy trình lọc–xếp hạng có thể chạy, kiểm chứng và mở rộng**, chứ không chỉ thuộc lòng danh sách phương thức.

> **Mục tiêu cuối:** Từ một tập dữ liệu bất biến và một bộ tiêu chí có kiểu rõ ràng, tạo ra một danh sách kết quả mới có thứ tự ổn định, không phụ thuộc trạng thái ngoài và có thể kiểm thử từng thành phần độc lập.

## 1. Kết quả học tập

Sau bài này, bạn sẽ có thể:

1. Mô hình hóa quy tắc lọc bằng `Predicate<T>` và phân biệt giá trị boolean với tác dụng phụ của callback.
2. Ghép điều kiện bằng `and`, `or` và `negate`, chỉ rõ dấu ngoặc khi có nhóm ưu tiên.
3. Xây các **predicate factory** nhận tham số đã kiểm tra, không dùng biến toàn cục hoặc getter mutable bất ngờ.
4. Thiết kế truy vấn có các điều kiện tùy chọn mà không tạo một chuỗi `if` lồng nhau khó đọc.
5. Kết hợp bộ so sánh bằng `Comparator.comparing`, `comparingInt`, `thenComparing` và `reversed`.
6. Giải thích sự khác nhau giữa **thứ tự tăng**, **giảm**, **tiêu chí phụ** và **quy tắc phá hòa** (*tie-breaker*).
7. Phát hiện comparator sai vì dùng phép trừ, đọc trạng thái biến đổi hoặc không tuân tính bắc cầu.
8. Dùng `Stream.filter` và `sorted` để tạo kết quả mới, giữ nguồn bất biến và không giấu I/O trong pipeline.
9. Viết chương trình Java 17+ hoàn chỉnh với mô hình `Candidate`, `SearchCriteria`, `Predicate` và `Comparator`.
10. Xây JUnit 5 test cho lọc AND/OR/NOT, các trường hợp hòa và tính nhất quán của comparator.
11. Đánh giá trade-off về null, chuẩn hóa chuỗi, locale, chi phí sắp xếp, short-circuit và phân trang.
12. Phân biệt **thứ tự kết quả có nghĩa nghiệp vụ** với **thứ tự ngẫu nhiên do collection hoặc database trả về**.

## 2. Bối cảnh bài thực hành

Ta phát triển một chức năng **lọc và xếp hạng ứng viên** cho một màn hình tìm kiếm nội bộ. Mỗi ứng viên có các thuộc tính:

| Thuộc tính | Kiểu | Ý nghĩa |
| --- | --- | --- |
| `id` | `long` | Mã duy nhất, dương |
| `name` | `String` | Tên hiển thị |
| `score` | `int` | Điểm đánh giá từ 0 đến 100 |
| `yearsExperience` | `int` | Số năm kinh nghiệm không âm |
| `available` | `boolean` | Có sẵn sàng nhận việc hay không |
| `skills` | `Set<String>` | Tập kỹ năng đã chuẩn hóa |

Người tìm kiếm có thể nhập:

- Điểm tối thiểu: `minScore`.
- Kinh nghiệm tối thiểu: `minYears`.
- Có phải đang sẵn sàng: `availableOnly`.
- Các kỹ năng **phải có tất cả**: `requiredSkills`.
- Một trong hai nhóm điều kiện tên/kỹ năng tùy chọn; bài sẽ mở rộng riêng để luyện `or`.

Sau khi lọc, kết quả được sắp theo:

1. Điểm **giảm dần**.
2. Kinh nghiệm **giảm dần** nếu bằng điểm.
3. Tên **tăng dần** theo một chính sách so sánh có định nghĩa.
4. ID **tăng dần** nếu các tiêu chí trước vẫn hòa.

Đây là ví dụ minh họa để luyện hợp thành logic, **không phải khuyến nghị sử dụng một điểm số duy nhất để quyết định tuyển dụng**. Trong hệ thống thật, tiêu chí phải được đánh giá về tính phù hợp nghiệp vụ, quyền riêng tư và công bằng.

## 3. Mô hình chức năng: Predicate và Comparator

Về mặt ý tưởng, một điều kiện là hàm:

\[
p:T\rightarrow Boolean.
\]

Một bộ so sánh hai đối tượng là hàm:

\[
compare:T\times T\rightarrow \{- ,0,+\},
\]

trong đó dấu âm, 0 và dấu dương lần lượt biểu thị **đứng trước**, **bằng nhau theo tiêu chí so sánh** và **đứng sau**. Java chỉ cam kết giá trị âm/0/dương, **không cam kết** kết quả là chính xác `-1`, `0` hoặc `1`.

Từ các hàm nhỏ, ta xây:

\[
selected(x)=p_1(x)\land p_2(x)\land\dots\land p_n(x)
\]

và một thứ tự từ điển nhiều cấp:

\[
order=(score\downarrow,\ experience\downarrow,\ name\uparrow,\ id\uparrow).
\]

Các mũi tên biểu thị chiều sắp xếp, **không phải tên hàm trong Java**.

```mermaid
flowchart LR
  A["List<Candidate> nguồn"] --> B["filter: Predicate tổng hợp"]
  B --> C["sorted: Comparator nhiều cấp"]
  C --> D["List<Candidate> kết quả mới"]
  E["SearchCriteria bất biến"] --> F["Predicate factory"]
  F --> B
  G["Chính sách thứ tự"] --> H["Comparator factory"]
  H --> C
```

Khi mỗi thành phần là hàm thuần trên dữ liệu ổn định, pipeline dễ suy luận và kiểm thử. Nhưng `Stream` và functional interface **không tự biến callback có side effect thành thuần**.

## 4. `Predicate<T>`: tạo điều kiện độc lập

`Predicate<T>` có phương thức `boolean test(T value)`.

```java
import java.util.function.Predicate;

Predicate<Integer> isPositive = n -> n > 0;
Predicate<Integer> isEven = n -> n % 2 == 0;

System.out.println(isPositive.test(3)); // true
System.out.println(isEven.test(3));     // false
```

Với `Candidate`, ta có thể viết các điều kiện đơn lẻ:

```java
Predicate<Candidate> highScore =
    c -> c.score() >= 80;

Predicate<Candidate> experienced =
    c -> c.yearsExperience() >= 3;

Predicate<Candidate> available =
    Candidate::available;
```

Đoạn này giả định `Candidate` là record được định nghĩa trong chương trình hoàn chỉnh ở phần sau. Mỗi predicate chỉ nhận `Candidate` và trả boolean; **không gọi database, ghi log hoặc sửa candidate**.

### Tại sao tách thành hàm nhỏ?

Thay vì viết tất cả trong một biểu thức:

```java
c -> c.score() >= 80
    && c.yearsExperience() >= 3
    && c.available()
```

ta có thể đặt tên từng quy tắc:

```java
Predicate<Candidate> eligible =
    highScore.and(experienced).and(available);
```

Cách tách này đặc biệt hữu ích khi quy tắc có ý nghĩa rõ, được dùng lại nhiều nơi hoặc cần test từng điều kiện.

## 5. `and`: phải thỏa tất cả điều kiện

Với hai predicate `p` và `q`:

\[
(p\land q)(x)=p(x)\land q(x).
\]

Trong Java:

```java
Predicate<Integer> positive = n -> n > 0;
Predicate<Integer> even = n -> n % 2 == 0;

Predicate<Integer> positiveEven =
    positive.and(even);

System.out.println(positiveEven.test(4));  // true
System.out.println(positiveEven.test(3));  // false
System.out.println(positiveEven.test(-2)); // false
```

### Luật đồng nhất cho AND

Nếu `alwaysTrue` luôn trả `true`:

\[
p\land true \equiv p.
\]

```java
Predicate<Integer> alwaysTrue = n -> true;

Predicate<Integer> sameMeaning =
    positive.and(alwaysTrue);
```

Đây là cơ sở để xây bộ lọc động: khi không có một điều kiện tùy chọn, ta có thể bắt đầu với `candidate -> true` rồi ghép thêm điều kiện đang có.

### Tính kết hợp theo giá trị

Với predicate thuần và không ném exception:

\[
(p\land q)\land r\equiv p\land(q\land r).
\]

Tính kết hợp ở đây nói đến **giá trị boolean**, không cho phép tùy tiện di chuyển tác dụng phụ. Khi predicate ghi log hoặc có thể ném lỗi, cách đánh giá và thứ tự gọi còn phải được xét riêng.

## 6. `or`: chỉ cần một nhánh thỏa

Với `or`:

\[
(p\lor q)(x)=p(x)\lor q(x).
\]

```java
Predicate<Integer> lessThanTen = n -> n < 10;
Predicate<Integer> divisibleByFive = n -> n % 5 == 0;

Predicate<Integer> matchEither =
    lessThanTen.or(divisibleByFive);

System.out.println(matchEither.test(7));  // true
System.out.println(matchEither.test(15)); // true
System.out.println(matchEither.test(13)); // false
```

Ví dụ nghiệp vụ: chấp nhận ứng viên nếu đạt nhóm điểm rất cao **hoặc** đã có số năm kinh nghiệm đặc biệt:

```java
Predicate<Candidate> excellent = c -> c.score() >= 95;
Predicate<Candidate> veryExperienced =
    c -> c.yearsExperience() >= 8;

Predicate<Candidate> specialTrack =
    excellent.or(veryExperienced);
```

Đây chỉ là **một nhánh quy tắc giả định**. Nếu màn hình yêu cầu “đang sẵn sàng **và** (điểm cao **hoặc** kinh nghiệm nhiều)”, ta phải ghép rõ:

```java
Predicate<Candidate> eligible =
    Candidate::available;

Predicate<Candidate> finalRule =
    eligible.and(excellent.or(veryExperienced));
```

Đừng vô tình viết `eligible.and(excellent).or(veryExperienced)`, vì biểu thức này cho phép ứng viên rất nhiều kinh nghiệm vượt qua ngay cả khi `available=false`.

## 7. `negate`: phủ định một điều kiện

`Predicate.negate()` trả một predicate có giá trị logic đối ngược:

```java
Predicate<String> blank = String::isBlank;
Predicate<String> notBlank = blank.negate();

System.out.println(notBlank.test("Java")); // true
System.out.println(notBlank.test("   "));  // false
```

Ví dụ kiểm tra kỹ năng không có trong danh sách hạn chế:

```java
Predicate<Candidate> inactive =
    c -> !c.available();

Predicate<Candidate> active =
    inactive.negate();
```

### Luật De Morgan

Với các predicate boolean thuần:

\[
\neg(p\land q)\equiv(\neg p)\lor(\neg q)
\]

và:

\[
\neg(p\lor q)\equiv(\neg p)\land(\neg q).
\]

```java
Predicate<Integer> p = n -> n > 0;
Predicate<Integer> q = n -> n % 2 == 0;

Predicate<Integer> left =
    p.and(q).negate();

Predicate<Integer> right =
    p.negate().or(q.negate());
```

Hai predicate cho cùng giá trị boolean trên cùng số nguyên. Đây là ví dụ hay để kiểm thử dựa trên thuộc tính.

### Không nhầm negation với xử lý dữ liệu thiếu

Nếu `Candidate` hoặc `skills` là null, `negate` không tự chuyển dữ liệu sai thành một giá trị hợp lệ. Hãy xây bất biến miền và chính sách null **trước** khi hợp thành điều kiện.

## 8. Quy tắc dấu ngoặc: biểu diễn đúng ý định nghiệp vụ

Xét ba điều kiện:

- `a`: đang sẵn sàng.
- `b`: điểm ít nhất 90.
- `c`: có ít nhất 8 năm kinh nghiệm.

Hai quy tắc sau **khác nhau**:

\[
a\land(b\lor c)
\]

và:

\[
(a\land b)\lor c.
\]

| available | score≥90 | years≥8 | `a AND (b OR c)` | `(a AND b) OR c` |
| --- | --- | --- | --- | --- |
| false | false | true | false | true |
| true | false | true | true | true |
| true | true | false | true | true |
| false | true | false | false | false |

Trường hợp đầu tiên chỉ ra sự khác biệt: quy tắc thứ hai cho ứng viên không sẵn sàng vượt qua nếu có nhiều kinh nghiệm.

Trong mã, dùng dấu ngoặc như một **công cụ ghi lại quyết định nghiệp vụ**, không chỉ để compiler phân tích:

```java
Predicate<Candidate> available =
    Candidate::available;

Predicate<Candidate> highScore =
    c -> c.score() >= 90;

Predicate<Candidate> senior =
    c -> c.yearsExperience() >= 8;

Predicate<Candidate> correct =
    available.and(highScore.or(senior));
```

**Mẹo thực hành:** viết câu nghiệp vụ bằng lời rồi chuyển thành công thức logic trước khi viết chuỗi `and/or`.

## 9. Short-circuit: điều kiện phía sau có thể không chạy

Java định nghĩa `Predicate.and` và `Predicate.or` đánh giá **ngắn mạch**:

- Với `p.and(q)`: nếu `p` trả `false`, `q` không cần chạy.
- Với `p.or(q)`: nếu `p` trả `true`, `q` không cần chạy.

```java
import java.util.function.Predicate;

Predicate<Integer> nonZero = n -> n != 0;
Predicate<Integer> reciprocalPositive =
    n -> 10 / n > 0;

Predicate<Integer> safe =
    nonZero.and(reciprocalPositive);

System.out.println(safe.test(0)); // false; không chia cho 0.
```

Tuy nhiên, việc gọi predicate có exception hoặc side effect có thể khiến **đổi thứ tự điều kiện thay đổi hành vi quan sát được**, ngay cả khi công thức boolean tương đương trên miền hợp lệ.

### Không dùng side effect để “theo dõi” quá trình lọc

```java
import java.util.concurrent.atomic.AtomicInteger;

AtomicInteger calls = new AtomicInteger();

Predicate<Integer> counted = n -> {
    calls.incrementAndGet();
    return n > 0;
};
```

Nếu `counted` nằm ở nhánh sau một `and` hoặc `or`, số lần gọi phụ thuộc những nhánh trước. Nó không còn là predicate thuần và không phải công cụ audit/đếm bắt buộc đáng tin.

**Quy tắc:** đặt predicate rẻ và loại nhiều trường hợp lên trước **khi được phép theo nghiệp vụ**; tách I/O và logging khỏi predicate, không dựa vào việc mọi điều kiện đều được gọi.

## 10. Predicate factory: tham số hóa điều kiện bằng đầu vào

Thay vì tạo từng predicate cố định, hãy viết hàm nhận **tham số chính sách**:

```java
import java.util.function.Predicate;

static Predicate<Candidate> minScore(int min) {
    if (min < 0 || min > 100) {
        throw new IllegalArgumentException("Invalid minScore");
    }
    return candidate -> candidate.score() >= min;
}

static Predicate<Candidate> minExperience(int years) {
    if (years < 0) {
        throw new IllegalArgumentException("Negative years");
    }
    return candidate ->
        candidate.yearsExperience() >= years;
}
```

Mỗi lời gọi tạo ra hành vi với **giá trị tiêu chí đã được xác định**. Capture một primitive như `int min` không tự làm callback không thuần; dữ liệu capture là một phần cấu hình của phép biến đổi.

### Điều kiện kỹ năng: tất cả hay bất kỳ?

Giả sử `Candidate.skills` là một `Set<String>` bất biến và đã được chuẩn hóa về chữ thường:

```java
import java.util.Set;
import java.util.function.Predicate;

static Predicate<Candidate> hasAllSkills(
        Set<String> required) {
    Set<String> stable = Set.copyOf(required);

    return candidate ->
        candidate.skills().containsAll(stable);
}
```

Quy tắc `containsAll` nghĩa là **có đủ mọi kỹ năng bắt buộc**.

Nếu yêu cầu “có **ít nhất một** kỹ năng trong danh sách”, dùng:

```java
static Predicate<Candidate> hasAnySkill(
        Set<String> requested) {
    Set<String> stable = Set.copyOf(requested);

    return candidate -> stable.stream()
        .anyMatch(candidate.skills()::contains);
}
```

Với tập `requested` rỗng:

- `containsAll(empty)` trả `true`: không có kỹ năng nào bắt buộc.
- `anyMatch` trên Stream rỗng trả `false`: không có kỹ năng nào được đề nghị.

Đây là hai hợp đồng khác nhau. Không đổi chúng chỉ vì một kết quả “trông giống lọc kỹ năng”.

## 11. Bảo vệ hàm factory khỏi tham chiếu mutable

Một factory kiểu này có vấn đề:

```java
import java.util.List;
import java.util.function.Predicate;

static Predicate<String> matchesAnyPrefix(
        List<String> prefixes) {
    return text -> prefixes.stream().anyMatch(text::startsWith);
}
```

`prefixes` có thể bị caller thay đổi sau khi tạo predicate. Cùng `text`, kết quả có thể đổi dù người dùng tưởng đã tạo một quy tắc cố định.

Cách tạo snapshot:

```java
static Predicate<String> matchesAnyPrefix(
        List<String> prefixes) {
    List<String> stable = List.copyOf(prefixes);

    return text -> stable.stream().anyMatch(text::startsWith);
}
```

`List.copyOf` chụp cấu trúc; vì `String` bất biến, tập prefix có thể xem là ổn định theo giá trị. Nếu phần tử là bean mutable, phải sao chép/ánh xạ sâu các trường cần thiết trước khi capture.

### Chi phí của bất biến

Copy một danh sách lớn có chi phí và có thể tạo thêm allocation. Với một bộ tiêu chí nhỏ được dùng lại nhiều lần, chi phí này thường dễ kiểm soát; nếu dữ liệu rất lớn, cần xem xét ownership và đo workload. Nhưng không được giữ alias mutable chỉ để tiết kiệm một bản copy rồi làm kết quả phụ thuộc state ngoài.

## 12. Điều kiện tùy chọn: ghép từ predicate luôn đúng

Một màn hình tìm kiếm có nhiều tiêu chí không được người dùng điền. Có thể bắt đầu từ `candidate -> true` rồi ghép theo thông tin hiện có:

```java
import java.util.function.Predicate;

static Predicate<Candidate> buildFilter(
        Integer minimumScore,
        Integer minimumExperience,
        Boolean availableOnly) {

    Predicate<Candidate> combined = c -> true;

    if (minimumScore != null) {
        combined = combined.and(minScore(minimumScore));
    }
    if (minimumExperience != null) {
        combined = combined.and(
            minExperience(minimumExperience)
        );
    }
    if (Boolean.TRUE.equals(availableOnly)) {
        combined = combined.and(Candidate::available);
    }

    return combined;
}
```

Đoạn này minh họa **điều kiện tùy chọn ở biên**. Trong thiết kế miền lớn hơn, nên chuyển các tham số rời rạc thành record `SearchCriteria` được validate, tránh lẫn lộn null, rỗng và giá trị mặc định.

Lưu ý các câu `combined = ...` thay đổi **biến cục bộ giữ predicate**, chứ không sửa các candidate. Sau khi `buildFilter` trả về, predicate chỉ đọc dữ liệu bất biến đã capture và có thể dùng như một phép biến đổi thuần trên ứng viên ổn định.

## 13. `Comparator<T>`: xác định thứ tự một cách có nghĩa

`Comparator<T>` trả:

- Số âm nếu đối tượng bên trái **đứng trước** đối tượng bên phải.
- `0` nếu hai đối tượng **bằng nhau theo thứ tự so sánh**.
- Số dương nếu bên trái **đứng sau** bên phải.

Ví dụ sắp số tăng dần:

```java
import java.util.Comparator;

Comparator<Integer> ascending =
    Integer::compare;

System.out.println(ascending.compare(2, 5) < 0); // true
System.out.println(ascending.compare(5, 2) > 0); // true
System.out.println(ascending.compare(2, 2));     // 0
```

Với ứng viên, so sánh điểm tăng dần:

```java
Comparator<Candidate> byScoreAsc =
    Comparator.comparingInt(Candidate::score);
```

Dùng `comparingInt` khi khóa là primitive `int` để tránh một số boxing so với bộ so sánh generic `Comparator.comparing(Candidate::score)`.

### `Comparator` không phải phép lọc

`Predicate` quyết định **giữ hay bỏ** một phần tử. `Comparator` quyết định **thứ tự tương đối** giữa hai phần tử đã được giữ. Đừng dùng comparator để loại dữ liệu không hợp lệ; hãy validate và filter trước.

## 14. `reversed()`: đảo chiều một Comparator

Để ưu tiên điểm cao trước:

```java
import java.util.Comparator;

Comparator<Candidate> byScoreDesc =
    Comparator.comparingInt(Candidate::score)
        .reversed();
```

Lưu ý: `reversed()` đảo **toàn bộ comparator hiện tại** mà nó được gọi trên đó.

### Bẫy rất phổ biến

```java
Comparator<Candidate> wrong =
    Comparator.comparingInt(Candidate::score)
        .reversed()
        .thenComparingInt(Candidate::yearsExperience)
        .reversed();
```

Dòng `reversed()` cuối đảo **cả chuỗi** đã hợp thành. Nó không chỉ đảo tiêu chí `yearsExperience`.

Điều mà người viết có thể mong muốn là điểm giảm dần **và** kinh nghiệm giảm dần. Hãy đảo riêng từng comparator phụ:

```java
Comparator<Candidate> byScoreThenYears =
    Comparator.comparingInt(Candidate::score)
        .reversed()
        .thenComparing(
            Comparator.comparingInt(Candidate::yearsExperience)
                .reversed()
        );
```

**Mẹo:** đọc `.reversed()` như “đảo comparator đang có” chứ không đọc như “đảo đúng field vừa viết ở một nơi nào đó”.

## 15. `thenComparing`: thứ tự ưu tiên nhiều cấp

Nếu hai ứng viên bằng điểm, dùng kinh nghiệm để phân định. Nếu vẫn bằng, dùng tên.

```java
import java.util.Comparator;

Comparator<Candidate> order =
    Comparator.comparingInt(Candidate::score)
        .reversed()
        .thenComparing(
            Comparator.comparingInt(Candidate::yearsExperience)
                .reversed()
        )
        .thenComparing(
            Candidate::name,
            String.CASE_INSENSITIVE_ORDER
        );
```

`thenComparing` chỉ xét tiêu chí tiếp theo **khi tiêu chí trước trả 0**.

Điều này là một thứ tự từ điển (*lexicographic ordering*) trên các khóa, không phải một phép cộng trọng số. Ta không cộng điểm và kinh nghiệm thành một số chung trừ khi yêu cầu nghiệp vụ **thực sự** định nghĩa một công thức chấm điểm tổng hợp.

### Vì sao không cộng khóa thành “điểm ưu tiên”?

```java
// Không nên tự thay thế chuỗi tiêu chí bởi công thức ngẫu nhiên:
// int priority = candidate.score() * 100
//              + candidate.yearsExperience();
```

Nếu kinh nghiệm có phạm vi lớn hoặc trọng số không được định nghĩa, công thức trên có thể khiến người nhiều kinh nghiệm nhưng điểm thấp vượt qua quy tắc ưu tiên điểm. Nó còn có thể tràn số. `thenComparing` thể hiện chính xác **ưu tiên cấp một rồi mới đến cấp hai**.

## 16. Phá hòa cuối cùng để kết quả dễ dự đoán

Nếu hai ứng viên bằng điểm, bằng kinh nghiệm và tên giống nhau về so sánh không phân biệt hoa/thường, comparator ở phần trước trả `0`.

Điều đó **không có nghĩa hai ứng viên là cùng một thực thể**. Với kết quả hiển thị hoặc phân trang, nên có quy tắc phá hòa cuối cùng dựa trên khóa duy nhất:

```java
Comparator<Candidate> stableOrder =
    Comparator.comparingInt(Candidate::score)
        .reversed()
        .thenComparing(
            Comparator.comparingInt(Candidate::yearsExperience)
                .reversed()
        )
        .thenComparing(
            Candidate::name,
            String.CASE_INSENSITIVE_ORDER
        )
        .thenComparingLong(Candidate::id);
```

`id` được giả định dương và duy nhất theo miền. Như vậy, hai candidate khác ID có thể được phân thứ tự ngay cả khi các khóa khác trùng nhau.

### `Comparator.compare(a,b)==0` và `a.equals(b)`

Hai phép kiểm tra không bắt buộc có cùng ý nghĩa:

- `compare==0`: bằng nhau **theo những tiêu chí comparator sử dụng**.
- `equals`: bằng nhau **theo định nghĩa equality của kiểu**.

Một comparator không nhất quán với `equals` có thể vẫn hợp lệ trong nhiều ngữ cảnh, nhưng khi dùng với `TreeSet`/`TreeMap`, hai object so sánh bằng `0` có thể được coi như một khóa duy nhất. Nếu cần bảo toàn mọi ứng viên, quy tắc phá hòa theo ID rất quan trọng.

## 17. Các luật Comparator cần kiểm tra

Một comparator đúng phải nhất quán theo **quan hệ thứ tự**, đặc biệt khi dùng với `sorted` hoặc cấu trúc dữ liệu có sắp xếp.

### Đối xứng dấu (*sign symmetry*)

Với mọi `a,b` hợp lệ:

\[
sgn(compare(a,b))=-sgn(compare(b,a)).
\]

Không cần kết quả số học chính xác là `-1` hoặc `1`; chỉ cần **dấu** đối nghịch.

### Tính bắc cầu (*transitivity*)

Nếu `a` đứng trước `b`, và `b` đứng trước `c`, thì `a` phải đứng trước `c`. Tương tự với quan hệ sau.

### Tính nhất quán khi bằng nhau theo thứ tự

Nếu `compare(a,b)==0` thì dấu so sánh `a` với một `z` khác phải phù hợp với dấu so sánh `b` với `z`, theo hợp đồng Comparator.

### Phản xạ

`compare(a,a)==0` với một phần tử hợp lệ.

### Không phụ thuộc trạng thái ngoài

Nếu comparator đọc clock, cache mutable hoặc biến đếm thay đổi kết quả, quan hệ thứ tự có thể không nhất quán **ngay trong một lần gọi `sorted`**.

Một comparator tốt thường được tạo từ **khóa bất biến, phép so sánh chuẩn và hàm lấy khóa thuần**. Không viết comparator làm thay đổi candidate hoặc số liệu dùng cho lần compare sau.

## 18. Không dùng phép trừ để viết Comparator số

Cách viết sau có vẻ ngắn:

```java
Comparator<Integer> unsafe = (a, b) -> a - b;
```

Nhưng phép trừ `int` có thể **tràn số**, làm dấu kết quả sai:

```java
int a = Integer.MAX_VALUE;
int b = -1;

int difference = a - b;

System.out.println(difference); // -2147483648
// a lớn hơn b, nhưng difference âm.
```

Dùng:

```java
Comparator<Integer> correct = Integer::compare;

// Hoặc khi so sánh đối tượng theo trường int:
Comparator<Candidate> byScore =
    Comparator.comparingInt(Candidate::score);
```

Với `long`, dùng `Long.compare` hoặc `comparingLong`. Với `double`, dùng `Double.compare` và hiểu quy ước của nó đối với `NaN`, số vô cực và `-0.0` nếu miền nghiệp vụ cho phép.

### Không kết luận “giá trị hiện tại nhỏ nên phép trừ luôn an toàn”

Điểm `0..100` trong ví dụ không tràn nếu trừ nhau, nhưng một comparator có thể được tái sử dụng cho timestamp, giá tiền hoặc ID lớn. API so sánh chuyên biệt thể hiện **ý nghĩa thứ tự** và tránh giả định về miền ngoài ý muốn.

## 19. Null và dữ liệu thiếu phải có chính sách rõ

Nếu tên hoặc điểm có thể vắng mặt, cần quyết định **dữ liệu thiếu bị từ chối, bị lọc hay được xếp trước/sau**.

```java
import java.util.Comparator;

Comparator<String> namesWithNullLast =
    Comparator.nullsLast(String.CASE_INSENSITIVE_ORDER);

System.out.println(
    namesWithNullLast.compare(null, "An") > 0
); // true
```

`Comparator.nullsFirst` và `nullsLast` là công cụ sắp xếp, không phải phương pháp **xác thực dữ liệu**. Nếu tên bắt buộc, constructor `Candidate` nên từ chối null ngay.

### Null và predicate

```java
import java.util.Objects;
import java.util.function.Predicate;

Predicate<String> hasText =
    Objects::nonNull;

Predicate<String> notBlank =
    hasText.and(s -> !s.isBlank());
```

Nhờ short-circuit, `notBlank.test(null)` trả `false` và không gọi `isBlank`. Nhưng nếu null là lỗi dữ liệu đầu vào, việc âm thầm loại nó có thể che một vấn đề; cần xác định chính sách ở **ranh giới dữ liệu**.

### Dữ liệu không rõ khác dữ liệu thấp điểm

Không nên biến mọi giá trị thiếu thành `0` nếu `0` là giá trị thật có ý nghĩa. Với dữ liệu thiếu, có thể dùng kiểu lựa chọn/Result, hoặc một phân loại riêng, thay vì trộn vắng mặt với giá trị hợp lệ.

## 20. Chuẩn hóa chuỗi và locale: đừng để phụ thuộc mặc định

Bộ lọc kỹ năng thường cần xử lý `"JAVA"`, `" Java "` và `"java"` như cùng một nhãn.

```java
import java.util.Locale;

static String normalizeSkill(String raw) {
    if (raw == null || raw.isBlank()) {
        throw new IllegalArgumentException("Blank skill");
    }
    return raw.strip().toLowerCase(Locale.ROOT);
}
```

`Locale.ROOT` giúp quy tắc chuẩn hóa kỹ năng có tính xác định theo lựa chọn locale rõ ràng. Tuy vậy, lowercase **không tự xóa dấu tiếng Việt** và không tự giải quyết mọi vấn đề Unicode/case folding theo ngôn ngữ.

### Tên người không nhất thiết nên chuẩn hóa giống mã kỹ năng

`String.CASE_INSENSITIVE_ORDER` hữu ích để minh họa thứ tự không phân biệt chữ hoa/thường, nhưng **không phải bộ so sánh tự nhiên cho mọi ngôn ngữ**. Khi phải sắp tên theo quy tắc tiếng Việt hoặc locale cụ thể, có thể dùng `Collator` với cấu hình rõ và quản lý instance phù hợp.

```java
import java.text.Collator;
import java.util.Locale;

Collator vietnamese = Collator.getInstance(
    Locale.forLanguageTag("vi-VN")
);

int comparison = vietnamese.compare("An", "Ánh");
```

`Collator` có cấu hình và trạng thái; không mặc định dùng chung một instance mutable giữa nhiều thread mà không xem hợp đồng thread safety. Kết quả so sánh có thể phụ thuộc quy tắc locale/phiên bản dữ liệu Unicode của môi trường. Nếu dùng cho pagination ổn định, cần quy định chính sách nhất quán và một tie-breaker cuối như ID.

### Chính sách của lab

Để ví dụ độc lập và dễ tái hiện, bài lab sử dụng `String.CASE_INSENSITIVE_ORDER` rồi `id` tăng dần. Trong sản phẩm thật, thay bộ so sánh tên bằng một chính sách locale có kiểm thử riêng nếu yêu cầu.

## 21. Sắp xếp không nhất thiết phải sửa nguồn

Cách sắp xếp tại chỗ:

```java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;

List<Integer> numbers =
    new ArrayList<>(List.of(3, 1, 2));

numbers.sort(Comparator.naturalOrder());

System.out.println(numbers); // [1, 2, 3]
```

`List.sort` thay đổi chính List. Nếu List còn được chia sẻ, caller khác có thể thấy thứ tự thay đổi.

Cách tạo kết quả mới:

```java
List<Integer> original = List.of(3, 1, 2);

List<Integer> sorted = original.stream()
    .sorted()
    .toList(); // Java 16+.

System.out.println(original); // [3, 1, 2]
System.out.println(sorted);   // [1, 2, 3]
```

`Stream.sorted` tạo các phần tử theo thứ tự, còn `toList` tạo List kết quả không hỗ trợ sửa cấu trúc. Tuy nhiên, nếu các phần tử là **object mutable**, việc giữ lại chính các tham chiếu đó không tự chuyển chúng thành bất biến.

### Sắp xếp ổn định (*stable sort*)

Với một Stream có encounter order, `Stream.sorted` được quy định là stable: các phần tử mà comparator trả `0` giữ tương quan thứ tự ban đầu. Nhưng nếu nguồn **không có encounter order** hoặc query lấy từ database không cam kết thứ tự, không được dựa vào điều đó để có phân trang tái lập.

**Tie-breaker theo ID** giúp đặt một thứ tự quyết định cho những bản ghi có khóa khác bằng nhau, miễn ID là duy nhất và dữ liệu ổn định. Nó khác với bản thân tính stable của thuật toán sắp xếp.

## 22. Ghép lọc và sắp xếp trong Stream

Một pipeline tiêu chuẩn:

```java
List<Candidate> selected = source.stream()
    .filter(filter)
    .sorted(order)
    .toList();
```

Trong đó:

- `source` là tập giá trị đầu vào được giữ ổn định.
- `filter` là predicate tổng hợp.
- `order` là comparator nhiều cấp.
- `toList()` là terminal operation kích hoạt pipeline và tạo kết quả.

### Vì sao thường lọc trước, sắp sau?

Giả sử có \(n\) phần tử và \(k\) phần tử vượt qua filter, với \(k \le n\). Việc sắp chỉ \(k\) phần tử thường tiết kiệm hơn sắp cả \(n\) phần tử rồi lọc.

Về chi phí điển hình, phép sort so sánh có thể cần \(O(k\log k)\) thao tác so sánh, nhưng thời gian thực tế còn phụ thuộc dữ liệu và comparator. Không coi các Big-O này là cam kết hiệu năng cụ thể cho mọi JVM.

### Khi nào thứ tự pipeline không thể tùy tiện đổi?

```java
source.stream()
    .filter(filter)
    .sorted(order)
    .limit(10)
    .toList();
```

Lấy **10 phần tử đứng đầu sau khi xếp hạng** khác với:

```java
source.stream()
    .limit(10)
    .filter(filter)
    .sorted(order)
    .toList();
```

Cách thứ hai chỉ xét 10 phần tử đầu **của nguồn**, có thể bỏ sót các ứng viên tốt hơn ở phía sau. Đây là khác biệt **nghiệp vụ**, không chỉ hiệu năng.

## 23. Chương trình Java 17+ hoàn chỉnh

Bây giờ ghép mọi ý tưởng vào một chương trình độc lập. Tạo một file tên `CandidateSearchLab.java`, dùng Java 17+.

```java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Objects;
import java.util.Set;
import java.util.function.Predicate;

public class CandidateSearchLab {

    // Chuẩn hóa dữ liệu kỹ năng ở ranh giới.
    static Set<String> normalizeSkills(Set<String> raw) {
        Objects.requireNonNull(raw, "skills");

        Set<String> normalized = new HashSet<>();
        for (String skill : raw) {
            if (skill == null || skill.isBlank()) {
                throw new IllegalArgumentException("Blank skill");
            }
            normalized.add(
                skill.strip().toLowerCase(Locale.ROOT)
            );
        }
        return Set.copyOf(normalized);
    }

    record Candidate(
            long id,
            String name,
            int score,
            int yearsExperience,
            boolean available,
            Set<String> skills) {

        Candidate {
            if (id <= 0 || score < 0 || score > 100
                    || yearsExperience < 0) {
                throw new IllegalArgumentException(
                    "Invalid numeric field"
                );
            }

            name = Objects.requireNonNull(name, "name").strip();
            if (name.isEmpty()) {
                throw new IllegalArgumentException("Blank name");
            }

            skills = normalizeSkills(skills);
        }
    }

    record SearchCriteria(
            int minScore,
            int minYears,
            boolean availableOnly,
            Set<String> requiredSkills,
            String nameContains) {

        SearchCriteria {
            if (minScore < 0 || minScore > 100 || minYears < 0) {
                throw new IllegalArgumentException(
                    "Invalid search threshold"
                );
            }

            requiredSkills = normalizeSkills(requiredSkills);

            nameContains = Objects
                .requireNonNull(nameContains, "nameContains")
                .strip()
                .toLowerCase(Locale.ROOT);
        }
    }

    static Predicate<Candidate> buildFilter(
            SearchCriteria criteria) {
        Objects.requireNonNull(criteria, "criteria");

        Predicate<Candidate> result =
            c -> c.score() >= criteria.minScore();

        result = result.and(
            c -> c.yearsExperience() >= criteria.minYears()
        );

        if (criteria.availableOnly()) {
            result = result.and(Candidate::available);
        }

        if (!criteria.requiredSkills().isEmpty()) {
            Set<String> required = criteria.requiredSkills();
            result = result.and(
                c -> c.skills().containsAll(required)
            );
        }

        if (!criteria.nameContains().isEmpty()) {
            String keyword = criteria.nameContains();
            result = result.and(
                c -> c.name()
                    .toLowerCase(Locale.ROOT)
                    .contains(keyword)
            );
        }

        return result;
    }

    static Comparator<Candidate> rankingOrder() {
        return Comparator.comparingInt(Candidate::score)
            .reversed()
            .thenComparing(
                Comparator.comparingInt(
                    Candidate::yearsExperience
                ).reversed()
            )
            .thenComparing(
                Candidate::name,
                String.CASE_INSENSITIVE_ORDER
            )
            .thenComparingLong(Candidate::id);
    }

    static List<Candidate> search(
            List<Candidate> source,
            SearchCriteria criteria) {
        Objects.requireNonNull(source, "source");

        Predicate<Candidate> predicate =
            buildFilter(criteria);

        Comparator<Candidate> comparator =
            rankingOrder();

        return source.stream()
            .filter(predicate)
            .sorted(comparator)
            .toList();
    }

    static List<Candidate> sampleData() {
        return List.of(
            new Candidate(
                1, "An", 92, 4, true,
                Set.of("Java", "SQL")
            ),
            new Candidate(
                2, "Binh", 92, 7, true,
                Set.of("JAVA", "SQL", "AWS")
            ),
            new Candidate(
                3, "Chi", 85, 5, true,
                Set.of("Java", "SQL")
            ),
            new Candidate(
                4, "Dung", 96, 8, false,
                Set.of("Java", "SQL")
            ),
            new Candidate(
                5, "Ha", 95, 3, true,
                Set.of("Java", "SQL")
            ),
            new Candidate(
                6, "Hoa", 92, 7, true,
                Set.of("Java", "SQL")
            ),
            new Candidate(
                7, "Khanh", 98, 6, true,
                Set.of("JAVA", "SQL")
            ),
            new Candidate(
                8, "binh", 92, 7, true,
                Set.of("Java", "SQL")
            ),
            new Candidate(
                9, "Lam", 99, 9, true,
                Set.of("Python", "SQL")
            )
        );
    }

    public static void main(String[] args) {
        List<Candidate> source = sampleData();

        SearchCriteria query = new SearchCriteria(
            90, 4, true,
            Set.of("JaVa", "Sql"),
            ""
        );

        List<Candidate> found = search(source, query);

        for (Candidate c : found) {
            System.out.printf(
                "%d | %s | %d | %d%n",
                c.id(),
                c.name(),
                c.score(),
                c.yearsExperience()
            );
        }

        System.out.println("Source size = " + source.size());
        System.out.println("Found size = " + found.size());
    }
}
```

### Các đặc điểm quan trọng

1. `Candidate` bất biến theo giá trị: các trường primitive/String và `Set<String>` đã chuẩn hóa/snapshot.
2. `SearchCriteria` là **giá trị truy vấn**, không phải bean chứa setter có thể đổi trong lúc tìm kiếm.
3. `buildFilter` hợp thành các điều kiện bằng `and`; điều kiện không được yêu cầu không chen vào phép lọc.
4. `rankingOrder` áp dụng bốn cấp ưu tiên và phá hòa theo ID.
5. `search` không sửa List nguồn hoặc Candidate; nó trả một List mới qua `Stream.toList`.
6. Các lambda chỉ đọc những value đã xác định; không gọi DB, clock, random hoặc logger trong `filter`/`sorted`.
7. Chương trình không dùng `parallelStream` vì không cần tạo overhead và không muốn gợi ý rằng song song là mặc định tốt hơn.

Các constructor compact của record trong ví dụ gán lại tham số `name`/`skills`/`requiredSkills` để lưu giá trị chuẩn hóa vào component. Đây là cú pháp hợp lệ của Java record, không phải việc sửa các record đã được tạo.

## 24. Tính tay kết quả kỳ vọng

Với truy vấn:

```text
minScore       = 90
minYears       = 4
availableOnly  = true
requiredSkills = {java, sql}
nameContains   = ""   (không áp bộ lọc tên)
```

Sau lọc:

| ID | Tên | Điểm | Năm | Qua lọc? | Lý do |
| --- | --- | ---: | ---: | --- | --- |
| 1 | An | 92 | 4 | Có | Đạt mọi điều kiện |
| 2 | Binh | 92 | 7 | Có | Đạt mọi điều kiện |
| 3 | Chi | 85 | 5 | Không | Điểm dưới 90 |
| 4 | Dung | 96 | 8 | Không | Không sẵn sàng |
| 5 | Ha | 95 | 3 | Không | Kinh nghiệm dưới 4 |
| 6 | Hoa | 92 | 7 | Có | Đạt mọi điều kiện |
| 7 | Khanh | 98 | 6 | Có | Đạt mọi điều kiện |
| 8 | binh | 92 | 7 | Có | Đạt mọi điều kiện |
| 9 | Lam | 99 | 9 | Không | Thiếu kỹ năng java |

Sau sắp xếp theo điểm giảm, kinh nghiệm giảm, tên tăng không phân biệt hoa thường và ID tăng:

```text
7 | Khanh | 98 | 6
2 | Binh | 92 | 7
8 | binh | 92 | 7
6 | Hoa | 92 | 7
1 | An | 92 | 4

Source size = 9
Found size = 5
```

Giải thích:

- `Khanh` có điểm 98 nên đứng đầu dù kinh nghiệm 6 năm.
- Nhóm điểm 92 được so theo kinh nghiệm; `An` chỉ 4 năm nên đứng sau ba người 7 năm.
- Trong nhóm 92 điểm, 7 năm, `Binh` và `binh` bằng nhau theo comparator không phân biệt hoa/thường; ID 2 đứng trước ID 8.
- `Hoa` đứng sau nhóm Binh theo tên.
- `Lam` có điểm 99 và kinh nghiệm 9 năm nhưng thiếu `java`, nên **không** nằm trong kết quả. Việc lọc xảy ra trước xếp hạng.

### Các thí nghiệm nên làm

- Đổi `minYears` thành `3`: `Ha` sẽ lọt qua và đứng sau `Khanh` theo điểm.
- Đổi `availableOnly` thành `false`: `Dung` có thể lọt qua và đứng giữa `Khanh` (98) với nhóm 92.
- Đổi `nameContains` thành `"BI"`: chỉ còn các tên chứa “bi” theo lower-case mặc định ROOT, nếu các điều kiện khác giữ nguyên.
- Đổi `requiredSkills` thành `Set.of("Python")`: dự đoán danh sách rỗng hay không dựa vào toàn bộ tiêu chí.

## 25. Bài kiểm thử JUnit 5 cho pipeline

JUnit 5 là thư viện kiểm thử **bên ngoài Java SE**. Ví dụ dưới đây giả định `CandidateSearchLab` và file test cùng package; khi tích hợp dự án, có thể đặt source/test đúng cấu trúc và điều chỉnh visibility.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.Comparator;
import java.util.List;
import java.util.Set;

import org.junit.jupiter.api.Test;

class CandidateSearchLabTest {

    @Test
    void filtersAndSortsByAllCriteria() {
        var query = new CandidateSearchLab.SearchCriteria(
            90, 4, true,
            Set.of("JAVA", "sql"),
            ""
        );

        List<Long> actualIds = CandidateSearchLab.search(
                CandidateSearchLab.sampleData(),
                query
            ).stream()
            .map(CandidateSearchLab.Candidate::id)
            .toList();

        assertEquals(
            List.of(7L, 2L, 8L, 6L, 1L),
            actualIds
        );
    }

    @Test
    void queryDoesNotMutateSource() {
        List<CandidateSearchLab.Candidate> original =
            CandidateSearchLab.sampleData();

        List<CandidateSearchLab.Candidate> before =
            List.copyOf(original);

        var query = new CandidateSearchLab.SearchCriteria(
            0, 0, false, Set.of(), ""
        );

        List<CandidateSearchLab.Candidate> selected =
            CandidateSearchLab.search(original, query);

        assertEquals(before, original);
        assertEquals(9, selected.size());
        assertThrows(
            UnsupportedOperationException.class,
            () -> selected.clear()
        );
    }

    @Test
    void allSkillsAreRequired() {
        var query = new CandidateSearchLab.SearchCriteria(
            0, 0, false,
            Set.of("java", "python"),
            ""
        );

        assertTrue(
            CandidateSearchLab.search(
                CandidateSearchLab.sampleData(),
                query
            ).isEmpty()
        );
    }

    @Test
    void orGroupStillRequiresAvailability() {
        var dung = new CandidateSearchLab.Candidate(
            4L, "Dung", 96, 8, false, Set.of("java")
        );
        var lam = new CandidateSearchLab.Candidate(
            9L, "Lam", 99, 9, true, Set.of("python")
        );

        java.util.function.Predicate<CandidateSearchLab.Candidate>
            available = CandidateSearchLab.Candidate::available;
        java.util.function.Predicate<CandidateSearchLab.Candidate>
            highScore = c -> c.score() >= 95;
        java.util.function.Predicate<CandidateSearchLab.Candidate>
            senior = c -> c.yearsExperience() >= 8;

        var rule = available.and(highScore.or(senior));

        assertFalse(rule.test(dung));
        assertTrue(rule.test(lam));
        assertTrue(rule.negate().test(dung));
    }

    @Test
    void namesIgnoringCaseUseIdAsTieBreaker() {
        var left = new CandidateSearchLab.Candidate(
            2L, "Binh", 92, 7, true, Set.of("java")
        );
        var right = new CandidateSearchLab.Candidate(
            8L, "binh", 92, 7, true, Set.of("java")
        );

        Comparator<CandidateSearchLab.Candidate> order =
            CandidateSearchLab.rankingOrder();

        assertTrue(order.compare(left, right) < 0);
        assertTrue(order.compare(right, left) > 0);
        assertEquals(0, order.compare(left, left));
    }

    @Test
    void criteriaRejectInvalidThresholds() {
        assertThrows(
            IllegalArgumentException.class,
            () -> new CandidateSearchLab.SearchCriteria(
                101, 0, true, Set.of(), ""
            )
        );
        assertThrows(
            IllegalArgumentException.class,
            () -> new CandidateSearchLab.SearchCriteria(
                50, -1, true, Set.of(), ""
            )
        );
    }
}
```

Những test này kiểm tra **kết quả nghiệp vụ**, **thứ tự phá hòa**, **tính bất biến của nguồn** và **validation**. Chúng chưa phải bằng chứng về mọi hành vi có thể có trong một hệ thống đồng thời/không đồng nhất dữ liệu.

## 26. Property-based testing cho Predicate và Comparator

Bên cạnh các test ví dụ, ta có thể thử những **quan hệ phải đúng với mọi input hợp lệ**.

### Luật cho Predicate

Với các predicate thuần `p`, `q`:

\[
p.and(x\mapsto true)\equiv p
\]

\[
p.or(x\mapsto false)\equiv p
\]

\[
p.negate().negate()\equiv p.
\]

Một bộ test JUnit đơn giản:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.function.Predicate;
import org.junit.jupiter.api.Test;

class PredicateLawTest {
    @Test
    void identityAndDoubleNegation() {
        Predicate<Integer> positive = n -> n > 0;

        for (int n = -100; n <= 100; n++) {
            assertEquals(
                positive.test(n),
                positive.and(x -> true).test(n)
            );
            assertEquals(
                positive.test(n),
                positive.or(x -> false).test(n)
            );
            assertEquals(
                positive.test(n),
                positive.negate().negate().test(n)
            );
        }
    }
}
```

Đây là **bài test luật trên một miền hữu hạn**, không phải chứng minh toán học cho mọi giá trị. Với jqwik hoặc thư viện property-based testing khác, ta có thể sinh cả giá trị biên và shrink các phản ví dụ.

### Luật cho Comparator

Để tránh overflow khi đổi dấu kết quả compare, dùng `Integer.signum` thay vì `-compare(a,b)`:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.Comparator;
import java.util.List;
import org.junit.jupiter.api.Test;

class ComparatorLawTest {
    @Test
    void signSymmetryAndReflexivity() {
        List<CandidateSearchLab.Candidate> cases =
            CandidateSearchLab.sampleData();

        Comparator<CandidateSearchLab.Candidate> order =
            CandidateSearchLab.rankingOrder();

        for (var a : cases) {
            assertEquals(0, order.compare(a, a));

            for (var b : cases) {
                assertEquals(
                    Integer.signum(order.compare(a, b)),
                    -Integer.signum(order.compare(b, a))
                );
            }
        }
    }

    @Test
    void orderIsTransitiveForSample() {
        var cases = CandidateSearchLab.sampleData();
        var order = CandidateSearchLab.rankingOrder();

        for (var a : cases) {
            for (var b : cases) {
                for (var c : cases) {
                    if (order.compare(a, b) <= 0
                            && order.compare(b, c) <= 0) {
                        assertTrue(
                            order.compare(a, c) <= 0
                        );
                    }
                }
            }
        }
    }
}
```

Test bắc cầu dùng toàn bộ bộ ba trên tập dữ liệu nhỏ; với tập lớn, nên dùng generator và hạn chế kích thước để test không tăng theo \(O(n^3)\) ngoài dự kiến.

## 27. Thiết kế sắp xếp động mà không nhận Comparator tùy ý từ client

Một giao diện tìm kiếm thường cho chọn:

- Điểm cao nhất trước.
- Kinh nghiệm nhiều nhất trước.
- Tên A–Z.

Không nên nhận trực tiếp **mã biểu thức** hoặc tên field bất kỳ của client để thực thi. Thay vào đó, định nghĩa một enum với những chế độ được phép:

```java
enum SortMode {
    SCORE_DESC,
    EXPERIENCE_DESC,
    NAME_ASC
}
```

Hàm factory:

```java
static Comparator<Candidate> sortFor(SortMode mode) {
    return switch (mode) {
        case SCORE_DESC ->
            Comparator.comparingInt(Candidate::score)
                .reversed()
                .thenComparingLong(Candidate::id);

        case EXPERIENCE_DESC ->
            Comparator.comparingInt(
                    Candidate::yearsExperience
                )
                .reversed()
                .thenComparingLong(Candidate::id);

        case NAME_ASC ->
            Comparator.comparing(
                    Candidate::name,
                    String.CASE_INSENSITIVE_ORDER
                )
                .thenComparingLong(Candidate::id);
    };
}
```

Những đoạn này giả định `Candidate` là kiểu được định nghĩa trong class/context chứa factory. Nếu dùng trong `CandidateSearchLab`, có thể đặt enum và phương thức `sortFor` làm thành viên static/nested của class ấy.

**Điểm mạnh:** tiêu chí xếp hạng trở thành một tập lựa chọn có kiểu; có thể thêm test cho mỗi chế độ. Tránh xây comparator bằng reflection hoặc truy cập field tùy ý từ yêu cầu HTTP không được validate.

### Đổi chính sách thứ tự có nghĩa là đổi hợp đồng

Nếu API có phân trang, thay đổi từ `SCORE_DESC` sang `NAME_ASC` làm vị trí các bản ghi thay đổi. Token phân trang, cursor hoặc cache kết quả cần gắn với **chính sách sort/filter** để tránh trả trùng hoặc bỏ sót bản ghi.

## 28. Không trộn thứ tự mặc định với thứ tự có hợp đồng

Một số nguồn dữ liệu **không có thứ tự được cam kết**:

- `HashSet` hoặc `HashMap.values()` không cung cấp encounter order nghiệp vụ.
- SQL không có `ORDER BY` không cam kết thứ tự bản ghi.
- Một API paginated có thể thay đổi thứ tự nếu dữ liệu cập nhật giữa các lượt gọi.
- `parallelStream().findAny()` có thể chọn phần tử bất kỳ.

Nếu màn hình cần thứ tự ổn định, hãy khai báo **Comparator hoàn chỉnh** và xác định lúc nào dữ liệu snapshot được lấy. Trong database, nên có `ORDER BY` với tie-breaker duy nhất tại nơi truy vấn dữ liệu; nếu chỉ sắp ở Java **sau khi database đã lấy một trang không thứ tự**, trang đó đã có thể bỏ sót các bản ghi đáng lẽ xếp hạng cao hơn.

### Sorting ổn định không giải quyết dữ liệu thay đổi

Ngay cả thứ tự `score desc, id asc` là xác định trên một tập đầu vào cố định, kết quả có thể đổi khi điểm hoặc trạng thái ứng viên được cập nhật. Pagination chính xác ở hệ thống biến động có thể cần snapshot/version hoặc cursor theo hợp đồng dữ liệu.

## 29. Tối ưu điều kiện và sort theo dữ liệu thực

Giả sử tập nguồn có \(n\) phần tử, filter giữ \(k\) phần tử. Với điều kiện thuần có chi phí nhỏ, thứ tự `filter → sorted` thường hợp lý vì giảm lượng dữ liệu cần sort.

Tuy nhiên, có các đánh đổi:

1. **Chi phí predicate:** kiểm tra `skills.containsAll` có chi phí khác so sánh một `int`.
2. **Chi phí comparator:** comparator tính toán khóa tốn kém sẽ bị gọi nhiều lần trong quá trình sort.
3. **Materialization:** `Stream.toList` lưu các phần tử kết quả.
4. **Bộ nhớ:** `sorted` cần tổ chức dữ liệu để xếp thứ tự, có thể dùng bộ đệm lớn.
5. **Concurrency:** callback có shared state hoặc getter ngoài có thể phá tính nhất quán.
6. **SQL pushdown:** nếu nguồn rất lớn, lọc/sắp trên DB có thể tốt hơn tải toàn bộ ứng viên về Java.
7. **Top-K:** khi chỉ cần vài kết quả đầu, thuật toán heap hoặc query có `LIMIT` thích hợp có thể tránh sort toàn bộ.

Không tối ưu bằng cách bỏ tie-breaker hoặc biến comparator thành phép so sánh không nhất quán; phải giữ đúng hợp đồng rồi mới đo.

### Khóa sắp xếp đắt nên được tính bao nhiêu lần?

```java
// Có thể đắt nếu normalizeName gọi trong mỗi compare:
Comparator<Candidate> expensive =
    Comparator.comparing(
        c -> normalizeName(c.name())
    );
```

Nếu `normalizeName` thuần nhưng đắt, có thể tạo **decorated value** chứa khóa chuẩn hóa tính một lần trước khi sort rồi chuyển lại giá trị miền (mô hình *decorate-sort-undecorate*). Điều này có thể giảm CPU nhưng tăng allocation/bộ nhớ; hãy đo workload thực tế.

Không cache khóa từ một getter mutable mà không có chính sách version/invalidation — dữ liệu sort có thể trở nên stale.

## 30. Tránh side effect trong Predicate và Comparator

Một callback có thể vô tình làm mất tính thuần:

```java
// Không nên khi đây là bộ lọc thuần:
Predicate<Candidate> eligible = c -> {
    metrics.incrementChecked();
    return c.score() >= 80;
};
```

Số lượt predicate được gọi có thể phụ thuộc short-circuit, terminal operation, thứ tự xử lý và việc pipeline dừng sớm.

Tương tự:

```java
// Không nên dùng comparator truy cập service có trạng thái:
Comparator<Candidate> byLiveScore = (a, b) ->
    Integer.compare(
        scoreService.currentScore(a.id()),
        scoreService.currentScore(b.id())
    );
```

Comparator có thể gọi mạng nhiều lần, chậm, ném lỗi hoặc thấy điểm thay đổi giữa các lần so sánh. Các luật thứ tự dễ bị vi phạm.

### Phân tách ranh giới

```text
Application shell / adapter:
  - tải dữ liệu
  - lấy snapshot điểm, kỹ năng và trạng thái
  - chuẩn hóa và kiểm tra hợp lệ

Pure core:
  - buildFilter(criteria)
  - rankingOrder()
  - source.stream().filter(...).sorted(...).toList()

Application shell:
  - ghi log/audit theo hợp đồng
  - phân trang/gửi kết quả
  - cập nhật dữ liệu bằng transaction/version khi cần
```

Nếu tính toán cần truy cập dữ liệu mới nhất tại thời điểm ra quyết định, ta phải thiết kế lại **boundary và transaction**; không giấu truy vấn DB trong comparator để “luôn cập nhật”.

## 31. Refactor từ vòng lặp mệnh lệnh sang các hàm nhỏ

Một đoạn mã ban đầu:

```java
List<Candidate> results = new ArrayList<>();

for (Candidate c : source) {
    if (c.score() >= 90
            && c.yearsExperience() >= 4
            && c.available()
            && c.skills().contains("java")
            && c.skills().contains("sql")) {
        results.add(c);
    }
}

results.sort(
    // Một comparator dài nhiều nhánh if...
);
```

Không có gì sai chỉ vì có vòng `for`. Nhưng khi số tiêu chí tăng, hai chỗ lặp logic — lọc và sắp xếp — dễ trở nên khó bảo trì.

Tách thành:

```java
SearchCriteria criteria = new SearchCriteria(
    90, 4, true,
    Set.of("java", "sql"),
    ""
);

Predicate<Candidate> predicate =
    buildFilter(criteria);

Comparator<Candidate> order =
    rankingOrder();

List<Candidate> result = source.stream()
    .filter(predicate)
    .sorted(order)
    .toList();
```

Lợi ích:

- Có thể test predicate độc lập theo từng tiêu chí.
- Có thể test comparator riêng theo bộ ba và tie-breaker.
- Thay đổi logic lọc không cần động vào thứ tự sắp xếp.
- Dữ liệu đầu vào không bị sửa tại chỗ.
- Đơn giản hóa use case: **lấy dữ liệu, chọn, xếp, trả kết quả**.

Đừng biến phương thức nhỏ thành tầng class vô nghĩa. Khi chỉ có một điều kiện ngắn, một lambda trực tiếp có thể đủ; việc tách factory có ý nghĩa khi logic được tái sử dụng hoặc có nhiều nhánh.

## 32. Checklist hoàn thành bài lab

Trước khi coi chức năng đã xong, hãy đối chiếu:

- [ ] Các record và tiêu chí đã **validate input** chưa?
- [ ] Tập kỹ năng và các collection đã được giữ ổn định sau khi tạo chưa?
- [ ] `requiredSkills` yêu cầu **tất cả** hay **ít nhất một** đã được nói rõ chưa?
- [ ] Nhánh không có tiêu chí có ý nghĩa hợp lý không?
- [ ] Các nhóm `AND/OR/NOT` đã đúng dấu ngoặc nghiệp vụ chưa?
- [ ] Predicate có đọc DB, clock, biến global hoặc sửa candidate không?
- [ ] Comparator có dùng `comparingInt`/`Long.compare` thay vì trừ số có thể tràn không?
- [ ] Mọi lần `reversed` có đảo đúng phạm vi comparator mong muốn không?
- [ ] `thenComparing` có đúng thứ tự ưu tiên cấp 1, 2, 3... không?
- [ ] Có tie-breaker cuối cho những bản ghi cần phân biệt không?
- [ ] Comparator có tuân phản xạ, dấu đối xứng và bắc cầu trên dữ liệu hợp lệ không?
- [ ] Source có giữ nguyên khi dùng `Stream.sorted` không?
- [ ] Đã test trường hợp **trống**, một phần tử, nhiều phần tử hòa điểm chưa?
- [ ] Đã test dữ liệu case-insensitive, kỹ năng trống và truy vấn tên chưa?
- [ ] Có giả định sai về thứ tự `HashMap`/SQL/parallel Stream không?
- [ ] Có dùng `limit`/pagination **sau** khi đã bảo đảm chọn và sắp đúng không?
- [ ] Có đo hiệu năng trên dữ liệu thực khi số lượng ứng viên lớn không?
- [ ] Phần I/O và audit đã nằm ngoài pipeline thuần chưa?

## 33. Bài tập mở rộng theo cấp độ

### Bài 1 — Hai điều kiện AND

Viết predicate giữ những số nguyên **dương và chẵn**. Dự đoán kết quả cho `-2, 0, 3, 4, 6`.

### Bài 2 — OR có dấu ngoặc

Yêu cầu: ứng viên **đang sẵn sàng** và (**điểm ít nhất 95** hoặc **kinh nghiệm ít nhất 8 năm**). Viết chuỗi `and/or` đúng.

### Bài 3 — Phủ định

Viết predicate loại các chuỗi rỗng hoặc toàn khoảng trắng, với giả định dữ liệu đầu vào không null.

### Bài 4 — Tất cả kỹ năng hay bất kỳ kỹ năng

Với `required={"java","sql"}`, candidate chỉ có `{"java"}` có qua `containsAll` không? Có qua `anyMatch` không?

### Bài 5 — Đổi thứ tự tiêu chí

Từ “điểm giảm → kinh nghiệm giảm → tên tăng” đổi thành “kinh nghiệm giảm → điểm giảm → tên tăng”. Viết comparator và giải thích vì sao danh sách có thể đổi.

### Bài 6 — Bẫy `reversed`

Giải thích vì sao:

```java
Comparator.comparingInt(Candidate::score)
    .reversed()
    .thenComparingInt(Candidate::yearsExperience)
    .reversed()
```

không có nghĩa “điểm giảm, kinh nghiệm giảm”.

### Bài 7 — Phép trừ gây overflow

Chứng minh `(a,b) -> a-b` không là comparator an toàn trên toàn bộ `int` bằng một cặp số cụ thể.

### Bài 8 — Tie-breaker

Hai ứng viên tên giống nhau không phân biệt hoa/thường, điểm và kinh nghiệm bằng nhau nhưng ID khác nhau. Vì sao nên có `thenComparingLong(Candidate::id)`?

### Bài 9 — Null

Nếu `Candidate.name` có thể null, hãy chọn một trong hai chính sách: **reject** ở constructor hoặc **sắp null cuối**; giải thích tại sao không nên để lỗi xuất hiện tình cờ trong comparator.

### Bài 10 — So sánh tên tiếng Việt

Khi cần thứ tự theo quy tắc tiếng Việt, vì sao `String.CASE_INSENSITIVE_ORDER` có thể chưa đủ? Nêu cách thiết kế rõ locale và tie-breaker.

### Bài 11 — Lọc rồi giới hạn

Giải thích vì sao `source.stream().limit(10).filter(p).sorted(c)` không tương đương `source.stream().filter(p).sorted(c).limit(10)`.

### Bài 12 — Pure predicate

Một predicate trong `filter` gọi database để kiểm tra tồn kho. Nó có phải thuần không? Làm sao refactor?

### Bài 13 — Quy tắc so sánh

Viết một test kiểm tra `sign(compare(a,b)) = -sign(compare(b,a))` trên nhiều cặp đối tượng.

### Bài 14 — Kết quả khi đổi minYears

Với dữ liệu trong `CandidateSearchLab`, đổi `minYears` từ 4 xuống 3, giữ các tiêu chí khác. ID nào mới xuất hiện và nằm đâu?

### Bài 15 — Dynamic sort

Thêm `SortMode.NAME_DESC` vào enum và bảo đảm ID vẫn là tie-breaker **tăng dần**, không bị đảo theo tên.

### Bài 16 — Property-based testing

Định nghĩa một property: lọc với điều kiện `c -> true` giữ nguyên **tập phần tử**, dù thứ tự có thể thay đổi nếu còn áp comparator. Vì sao so sánh List trực tiếp có thể không đúng khi có sort?

### Bài 17 — Dữ liệu mutable

Một predicate factory capture một `ArrayList<String>` từ caller. Caller thêm phần tử vào list sau khi tạo predicate. Rủi ro là gì?

### Bài 18 — Thiết kế truy vấn lớn

Nếu có một triệu bản ghi trên database nhưng màn hình chỉ cần top 20, bạn có nên tải mọi record về Java rồi sort không? Cần điều kiện gì để đẩy lọc/xếp xuống database?

## 34. Gợi ý lời giải và hướng kiểm tra

**Bài 1.** `Predicate<Integer> p = n -> n > 0; p = p.and(n -> n % 2 == 0);`. Các giá trị qua là `4` và `6`.

**Bài 2.** `Predicate<Candidate> p = Candidate::available; Predicate<Candidate> q = c -> c.score()>=95; Predicate<Candidate> r = c -> c.yearsExperience()>=8; Predicate<Candidate> rule = p.and(q.or(r));`. Dấu ngoặc giúp “sẵn sàng” luôn bắt buộc.

**Bài 3.** `Predicate<String> blank = String::isBlank; Predicate<String> useful = blank.negate();`. Nếu input có thể null, cần bổ sung `Objects::nonNull` hoặc validation.

**Bài 4.** `containsAll({"java","sql"})` là `false` với candidate chỉ có `java`. Kiểm tra “ít nhất một” bằng `anyMatch` là `true`. Hai tiêu chí không được dùng thay nhau.

**Bài 5.** Bắt đầu bằng `Comparator.comparingInt(Candidate::yearsExperience).reversed()`, sau đó `thenComparing(Comparator.comparingInt(Candidate::score).reversed())` và `thenComparing(Candidate::name, String.CASE_INSENSITIVE_ORDER)`; thêm ID. Kinh nghiệm trở thành khóa ưu tiên đầu nên kết quả có thể khác.

**Bài 6.** `reversed()` cuối áp dụng cho cả comparator đã ghép. Muốn hai tiêu chí đều giảm, đảo comparator của kinh nghiệm **trong tham số** `thenComparing(...)`.

**Bài 7.** `Integer.MAX_VALUE - (-1)` tràn thành số âm, dù `MAX_VALUE` lớn hơn `-1`. Dùng `Integer.compare`.

**Bài 8.** ID duy nhất quyết định vị trí khi các trường khác hòa. Nó giúp kết quả có thứ tự có thể tái lập và tránh `TreeSet` coi hai candidate khác ID là cùng khóa khi comparator trả 0.

**Bài 9.** Nếu tên là bắt buộc, nên reject null tại ranh giới. Nếu null hợp lệ, dùng `Comparator.nullsLast` trên **khóa tên** và test. Không để NPE tình cờ quyết định chính sách.

**Bài 10.** Dùng `Collator` được cấu hình cho `vi-VN` (có thể tùy chỉnh strength), kiểm tra chính sách theo dữ liệu thực và nối ID làm tie-breaker. Cần quản lý instance của Collator theo môi trường concurrency và đảm bảo cấu hình nhất quán.

**Bài 11.** Giới hạn trước có thể loại các ứng viên tốt nằm sau 10 bản ghi nguồn; lọc/sort trước mới chọn đúng top 10 theo điều kiện và thứ tự đã định nghĩa.

**Bài 12.** Predicate đọc DB phụ thuộc state ngoài và có I/O. Hãy tải snapshot ở adapter/repository theo phạm vi nhất quán rồi đưa dữ liệu bất biến cho predicate; khi ghi phải xác thực lại điều kiện cần thiết.

**Bài 13.** Duyệt các cặp `a,b`, so `Integer.signum(order.compare(a,b))` với `-Integer.signum(order.compare(b,a))`; thêm test phản xạ/bắc cầu.

**Bài 14.** `Ha` (ID 5) xuất hiện vì điểm 95, kinh nghiệm 3 và có `java,sql`, đang sẵn sàng. Nó đứng **sau Khanh (98)** và **trước nhóm điểm 92**.

**Bài 15.** Tạo `Comparator.comparing(Candidate::name, String.CASE_INSENSITIVE_ORDER).reversed().thenComparingLong(Candidate::id)`. Đảo chỉ comparator tên trước khi nối ID.

**Bài 16.** Sau filter `true`, tập các phần tử không đổi; khi có `sorted`, List kết quả có thể đổi thứ tự. Nếu cần chứng minh giữ đủ phần tử, so kích thước và multiset/đếm phần tử (không chỉ Set nếu có bản sao), hoặc so với danh sách nguồn đã sort cùng comparator.

**Bài 17.** Factory giữ alias mutable, vì vậy cùng candidate có thể cho kết quả khác sau khi caller thay list. Snapshot list và các phần tử mutable cần thiết trước khi capture, hoặc dùng ownership bất biến.

**Bài 18.** Thường không nên tải toàn bộ chỉ để top 20. Có thể đẩy filter, `ORDER BY`, tie-breaker và `LIMIT` xuống DB khi quy tắc tương đương, dữ liệu đã được validate, có index/chiến lược truy vấn phù hợp và chính sách nhất quán/transaction cần thiết. Nếu một điều kiện chỉ có thể tính ở Java, phải hiểu chi phí và cách phân trang đúng.

## 35. Thử thách tự đánh giá cuối bài

Hãy tự giải quyết trường hợp dưới đây **trước khi đọc gợi ý**.

**Bài toán:** một danh sách sản phẩm có `id`, `title`, `priceCents`, `rating` và `inStock`. Người dùng yêu cầu:

- Chỉ giữ sản phẩm còn hàng.
- Giá từ `100_000` đến `500_000` cent (bao gồm hai đầu).
- Rating ít nhất 4.
- Nếu `title` chứa “java” **hoặc** rating ít nhất 5 thì giữ (điều kiện cuối nằm bên trong AND chung).
- Sắp rating giảm, giá tăng, tên tăng không phân biệt hoa/thường, ID tăng.

**Yêu cầu triển khai:** định nghĩa model bất biến và validation, tạo bốn predicate nhỏ, ghép đúng `and/or`, tạo comparator bằng `thenComparing`, không sửa nguồn và viết ít nhất ba test về cận giá, OR và tie-breaker.

### Gợi ý giải quyết

```java
Predicate<Product> stocked = Product::inStock;
Predicate<Product> priceRange =
    p -> p.priceCents() >= 100_000L
        && p.priceCents() <= 500_000L;
Predicate<Product> rated = p -> p.rating() >= 4;
Predicate<Product> special =
    p -> p.title().toLowerCase(Locale.ROOT).contains("java")
        || p.rating() >= 5;

Predicate<Product> filter = stocked
    .and(priceRange)
    .and(rated)
    .and(special);

Comparator<Product> order =
    Comparator.comparingInt(Product::rating)
        .reversed()
        .thenComparingLong(Product::priceCents)
        .thenComparing(
            Product::title,
            String.CASE_INSENSITIVE_ORDER
        )
        .thenComparingLong(Product::id);
```

`Product` trong khối này là **kiểu người học tự định nghĩa**; đoạn code minh họa logic cần ghép vào class có imports và record phù hợp. Nếu hệ thống cho rating thập phân, hãy xác định kiểu và chính sách so sánh thích hợp; đừng tùy tiện chuyển `double` thành `int`.

Các test cần kiểm tra trường hợp có rating 5 nhưng **không còn hàng** vẫn bị loại, vì điều kiện `inStock` là bắt buộc. Đây là lỗi dấu ngoặc rất thường gặp khi viết `A AND B AND C OR D` mà không ghi rõ nhóm.

## 36. Tổng kết

**Hợp thành điều kiện kiểm tra và tiêu chí sắp xếp** là một bài thực hành cốt lõi của lập trình hàm trong Java. Với `Predicate<T>`, ta xây từng quy tắc độc lập rồi ghép `and`, `or`, `negate`. Với `Comparator<T>`, ta tạo thứ tự nhiều cấp qua `comparingInt`, `reversed` và `thenComparing`. Với `Stream`, ta áp dụng `filter` và `sorted` rồi thu được một danh sách mới, hạn chế việc sửa dữ liệu đầu vào.

Ba nguyên tắc đáng nhớ nhất:

1. **Đúng logic:** nhóm AND/OR theo yêu cầu; short-circuit là hành vi đánh giá, không phải nơi gắn side effect bắt buộc.
2. **Đúng thứ tự:** đảo đúng comparator thành phần, dùng tie-breaker để phân định kết quả, tuân luật so sánh và tránh overflow.
3. **Đúng ranh giới:** model và tiêu chí có giá trị ổn định; callback không I/O hay sửa state; snapshot/transaction ở biên; kiểm thử cả giá trị lẫn quy tắc xếp hạng.

Khi hệ thống phát triển, một bộ lọc có thể mở rộng thành những điều kiện tùy chọn, một comparator có thể thay bằng chính sách sort theo kiểu liệt kê, và pipeline có thể được đẩy xuống database để tối ưu. Dù triển khai bằng vòng lặp hay Stream, **mục tiêu của phong cách hàm vẫn là các phép biến đổi có hợp đồng rõ ràng, hợp thành được và dễ kiểm chứng**.


