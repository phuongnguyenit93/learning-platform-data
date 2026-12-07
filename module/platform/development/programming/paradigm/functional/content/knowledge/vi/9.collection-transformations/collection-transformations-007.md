# Tìm phần tử và kiểm tra tồn tại, tất cả hoặc không có

Khi xử lý một tập hợp, không phải lúc nào ta cũng muốn tạo một danh sách mới hoặc tính tổng tất cả phần tử. Nhiều yêu cầu nghiệp vụ chỉ cần trả lời **một trong bốn câu hỏi**:

1. **Phần tử đầu tiên phù hợp là gì?** Ví dụ: bài học đầu tiên chưa được duyệt.
2. **Có ít nhất một phần tử thỏa điều kiện không?** Ví dụ: có bài nào bị chặn phát hành?
3. **Tất cả phần tử có thỏa điều kiện không?** Ví dụ: mọi bài học đều đã qua review?
4. **Không có phần tử nào thỏa điều kiện phải tránh không?** Ví dụ: không có bài nào bị đánh dấu vi phạm?

Trong Java, các thao tác tương ứng thường là `findFirst`, `findAny`, `anyMatch`, `allMatch`, `noneMatch` trên `Stream<T>`. Những thao tác này rất hữu ích khi xây **hàm thuần**, vì chúng nhận dữ liệu và các predicate có kiểu rồi trả về `Optional<T>` hoặc `boolean`, không cần duy trì một biến `found` dùng chung.

Bài thuộc chương **Biến đổi tập hợp** của module **FUNCTIONAL_PROGRAMMING**, hướng đến việc hiểu mô hình hàm bậc cao, tính bất biến, hợp thành, tác dụng phụ và lazy evaluation. Nội dung dùng **Java 17** để minh họa, đồng thời giữ sự phân biệt giữa **ngữ nghĩa logic**, **hợp đồng Java Stream** và **chi phí thực thi**.

~~~text
List<Lesson> lessons
       |
       +--> filter(predicate).findFirst()
       |       -> Optional<Lesson>
       |
       +--> anyMatch(predicate)
       |       -> boolean: có ít nhất một?
       |
       +--> allMatch(predicate)
       |       -> boolean: tất cả?
       |
       +--> noneMatch(predicate)
               -> boolean: không có ai?
~~~

**Mục tiêu học tập**

- Chọn đúng giữa `filter(...).findFirst()`, `findAny()` và các phép `*Match`.
- Hiểu kết quả trên **collection rỗng** và lý do `allMatch`/`noneMatch` trả `true` khi không có phần tử.
- Giải thích **short-circuit terminal operation**, pipeline lazy, và cách tạo stream mới cho truy vấn khác.
- Phân biệt **encounter order**, `findFirst` và `findAny`, kể cả khi `parallelStream()` và nguồn unordered.
- Kết hợp predicate bằng `Predicate.and`, `or`, `negate`, các luật logic và phép phủ định.
- Xử lý hợp lý việc **không tìm thấy** bằng `Optional`, tránh gọi `get()` vô điều kiện.
- So sánh `Stream` với `List.contains`, `Set.contains`, `Map.containsKey`, vòng lặp và index.
- Hiểu sự khác biệt giữa **hợp lệ về kiểu**, **hợp lệ với miền**, **đúng thứ tự nghiệp vụ** và **đúng trong điều kiện đồng thời**.
- Xây chương trình Java 17 độc lập xử lý một **snapshot khóa học bất biến**, kèm JUnit và bài tập có lời giải.

**Quy ước:** Ví dụ bắt đầu từ collection **không chứa phần tử null**, trừ mục nêu rõ trường hợp null; predicate được xem là **thuần, không can thiệp nguồn**, trừ ví dụ minh họa tác dụng phụ. Các luật logic được áp dụng cho những predicate có thể đánh giá bình thường trên miền đầu vào được cam kết.

## 1. Trước tiên: một câu hỏi cần giá trị hay chỉ cần đúng/sai?

Giả sử có các bài học:

~~~java
record Lesson(String id, boolean reviewed, boolean blocked) {}

List<Lesson> lessons = List.of(
    new Lesson("L01", true, false),
    new Lesson("L02", false, false),
    new Lesson("L03", true, true)
);
~~~

Hai yêu cầu khác nhau:

~~~text
Hỏi A: "Có bài chưa được duyệt không?"
  -> true hoặc false

Hỏi B: "Bài đầu tiên chưa được duyệt là bài nào?"
  -> Optional<Lesson>
~~~

Trong Java:

~~~java
boolean hasUnreviewed = lessons.stream()
    .anyMatch(lesson -> !lesson.reviewed());

Optional<Lesson> firstUnreviewed = lessons.stream()
    .filter(lesson -> !lesson.reviewed())
    .findFirst();
~~~

`hasUnreviewed` trả `true`, còn `firstUnreviewed` chứa bài `L02`. Nếu chỉ cần boolean, **đừng tìm cả object rồi kiểm `isPresent()` chỉ để trả lời câu tồn tại**, trừ khi nhu cầu thực sự cần cả phần tử.

### 1.1. Bảng chọn thao tác nhanh

| Mục tiêu | Cách diễn đạt | Kiểu trả | Ghi chú |
| --- | --- | --- | --- |
| Tìm phần tử đầu tiên phù hợp | `filter(p).findFirst()` | `Optional<T>` | Tôn trọng encounter order nếu có |
| Tìm một phần tử bất kỳ phù hợp | `filter(p).findAny()` | `Optional<T>` | Không cam kết phần tử nào |
| Có ít nhất một phần tử phù hợp | `anyMatch(p)` | `boolean` | Dừng sớm khi có witness |
| Mọi phần tử đều phù hợp | `allMatch(p)` | `boolean` | Dừng sớm khi có counterexample |
| Không phần tử nào phù hợp | `noneMatch(p)` | `boolean` | Dừng sớm khi có witness |
| Kiểm một giá trị có trong list | `list.contains(value)` | `boolean` | So equality, không cần predicate |
| Kiểm key tồn tại trong map | `map.containsKey(key)` | `boolean` | Không scan entry stream nếu không cần |

Tất cả các thao tác Stream trong bảng đều là **terminal operations**: chúng **kích hoạt** việc xử lý pipeline và trả kết quả. Trong Java 17, chúng không tạo ra `Stream` mới để xử lý tiếp.

## 2. `filter(predicate).findFirst()`: tìm một phần tử có ý nghĩa

`filter` chỉ giữ các phần tử thỏa `Predicate<T>`; `findFirst` lấy **phần tử đầu tiên theo encounter order**, khi thứ tự ấy được nguồn/pipeline xác định.

~~~java
List<String> names = List.of(
    "An", "Bình", "Chi", "Dung"
);

Optional<String> firstLong = names.stream()
    .filter(name -> name.length() >= 4)
    .findFirst();

System.out.println(firstLong);
// Optional[Bình] (theo độ dài ký tự UTF-16)
~~~

Ở đây `List` có thứ tự được xác định từ trái sang phải. Nếu câu hỏi là “phần tử đầu tiên”, việc chọn `List.stream()` có ý nghĩa.

### 2.1. Giá trị tìm thấy khác trạng thái không tìm thấy

~~~java
Optional<String> notFound = names.stream()
    .filter(name -> name.startsWith("Z"))
    .findFirst();

System.out.println(notFound); // Optional.empty
~~~

Không nên chọn `null` hoặc chuỗi `""` để đại diện cho “không tìm thấy”, vì `""` có thể là **giá trị dữ liệu thực** trong miền khác. `Optional<T>` biểu diễn rõ hai trạng thái **có giá trị** hoặc **vắng giá trị**.

### 2.2. `findFirst()` không có predicate riêng

Không có phương thức `findFirst(predicate)` trên `Stream` Java 17:

~~~java
// KHÔNG BIÊN DỊCH:
// names.stream().findFirst(name -> name.startsWith("B"));
~~~

Mẫu đúng:

~~~java
names.stream()
    .filter(name -> name.startsWith("B"))
    .findFirst();
~~~

Viết `filter` trước là **hợp thành điều kiện** với thao tác tìm: lần lượt xem các ứng viên, chỉ chọn giá trị thỏa điều kiện.

### 2.3. Sau `findFirst` không còn stream

~~~java
Optional<String> candidate = names.stream()
    .filter(s -> !s.isBlank())
    .findFirst();

String result = candidate
    .map(String::toUpperCase)
    .orElse("NONE");
~~~

`map` thứ hai là **`Optional.map`**, không phải `Stream.map`. Ta đang biến đổi **một kết quả có thể vắng mặt**, không phải tiếp tục duyệt toàn collection.

## 3. `findAny()`: chọn một phần tử mà không cam kết vị trí

`Stream.findAny()` trả về `Optional<T>` cho **một** phần tử của stream khi có phần tử, hoặc `Optional.empty()` khi không có. Nó được đặc tả là **không xác định phần tử cụ thể** (*explicitly nondeterministic*) để cho phép nhiều lựa chọn tối ưu, nhất là trong xử lý song song.

~~~java
List<Integer> numbers = List.of(10, 20, 30, 40);

Optional<Integer> any = numbers.parallelStream()
    .filter(n -> n >= 20)
    .findAny();

System.out.println(any);
// Có thể là 20, 30 hoặc 40.
~~~

**Không khẳng định** `findAny()` sẽ luôn trả 20 trên stream tuần tự, hoặc luôn trả 30 trên stream song song, dù một lần chạy thực tế cho kết quả ổn định.

### 3.1. Khi nào chọn `findFirst`, khi nào `findAny`?

- Nếu cần “**bài đầu tiên trong giáo trình** chưa duyệt”, chọn `findFirst` trên nguồn đã xác định thứ tự.
- Nếu chỉ cần “**một** bài bất kỳ để kiểm tra”, có thể chọn `findAny`.
- Nếu cần kết quả **ổn định cho test/API**, không dùng `findAny` để suy ra thứ tự; dùng `findFirst` với nguồn có encounter order, hoặc sắp xếp/đặt khóa ưu tiên trước.
- Nếu chỉ cần biết “**có bài hay không**”, ưu tiên `anyMatch`, không cần trả object.

### 3.2. `findFirst` không tự tạo ra một thứ tự mới

~~~java
Set<String> keys = Set.of("A", "B", "C");

Optional<String> first = keys.stream().findFirst();
~~~

Thứ tự iteration/encounter của các `Set` khác nhau có thể không được xác định; với `Set.of`, **không có cam kết chọn A**. Muốn “nhỏ nhất theo thứ tự từ điển”, viết:

~~~java
Optional<String> alphabeticallyFirst =
    keys.stream().min(String::compareTo);
~~~

hoặc `.sorted().findFirst()` khi cần chính xác semantics tương ứng. Đây là **định nghĩa tiêu chí chọn**, không phụ thuộc thứ tự tình cờ của `Set`.

### 3.3. `findAny` trong parallel stream

Với pipeline có thứ tự, `findFirst` phải tôn trọng encounter order khi có; điều đó có thể làm giảm cơ hội tối ưu song song. `findAny` được quyền trả kết quả sớm hơn trong một số tình huống, nhưng **không bảo đảm nhanh hơn**. Số phần tử đã được đánh giá có thể nhiều hơn mong đợi do chia việc giữa các task.

## 4. `anyMatch`: tồn tại ít nhất một phần tử thỏa điều kiện

Với collection \(X\) và predicate \(p\):

\[
\operatorname{anyMatch}(X,p)
\iff \exists x\in X:\ p(x).
\]

Trong Java:

~~~java
List<Integer> values = List.of(3, 5, 8, 11);

boolean hasEven = values.stream()
    .anyMatch(n -> n % 2 == 0);

System.out.println(hasEven); // true
~~~

Vì 8 là một phần tử chẵn, câu tồn tại là đúng; không cần biết phần tử sau 8 có thỏa hay không.

### 4.1. Short-circuit: dừng khi có bằng chứng tồn tại

~~~text
anyMatch(n -> n % 2 == 0)

3 -> false
5 -> false
8 -> true  => có thể dừng
11 -> không cần kiểm trong lượt duyệt tuần tự này
~~~

Một khi gặp một phần tử thỏa `p`, kết quả `true` đã được quyết định. Theo API, `anyMatch` là **short-circuiting terminal operation**; trong triển khai song song, các task có thể đã đánh giá nhiều phần tử khác trước khi tín hiệu dừng lan tới chúng.

### 4.2. Kiểm tồn tại khác lấy phần tử

~~~java
boolean exists = values.stream().anyMatch(n -> n > 7);

Optional<Integer> witness = values.stream()
    .filter(n -> n > 7)
    .findFirst();
~~~

Hai câu hỏi cùng điều kiện nhưng khác **kiểu kết quả**. Đừng viết `findFirst().get()` khi chỉ muốn boolean.

### 4.3. `anyMatch` trên collection rỗng

~~~java
boolean found = List.<Integer>of().stream()
    .anyMatch(n -> n > 0);

System.out.println(found); // false
~~~

Không có phần tử nào làm bằng chứng, nên mệnh đề “tồn tại một phần tử thỏa” là **sai**.

## 5. `allMatch`: mọi phần tử phải thỏa điều kiện

Trong logic:

\[
\operatorname{allMatch}(X,p)
\iff \forall x\in X:\ p(x).
\]

~~~java
List<Integer> quantities = List.of(1, 2, 5);

boolean allPositive = quantities.stream()
    .allMatch(n -> n > 0);

System.out.println(allPositive); // true
~~~

Nếu thêm 0:

~~~java
List<Integer> changed = List.of(1, 2, 0, 5);

boolean allPositive = changed.stream()
    .allMatch(n -> n > 0);

System.out.println(allPositive); // false
~~~

### 5.1. Short-circuit: một phản ví dụ đủ để bác bỏ “tất cả”

~~~text
allMatch(n -> n > 0)

1 -> true
2 -> true
0 -> false => có thể dừng
5 -> không cần kiểm trong lượt tuần tự
~~~

`allMatch` **không** cần đọc phần tử còn lại sau khi phát hiện một phần tử không thỏa predicate.

### 5.2. Tập rỗng: tại sao `allMatch` trả true?

~~~java
boolean allPositive = List.<Integer>of().stream()
    .allMatch(n -> n > 0);

System.out.println(allPositive); // true
~~~

Đây là **chân lý rỗng** (*vacuous truth*): phát biểu “mọi phần tử trong tập đều dương” không có phản ví dụ khi tập không có phần tử.

Điều này **không có nghĩa** một lớp học không có bài nào đã được phê duyệt để phát hành. Nếu nghiệp vụ yêu cầu “có ít nhất một bài” **và** “mọi bài được review”, phải viết cả hai điều kiện.

~~~java
boolean ready = !lessons.isEmpty()
    && lessons.stream().allMatch(Lesson::reviewed);
~~~

Nếu bỏ `!lessons.isEmpty()`, một danh sách rỗng có thể qua điều kiện `allMatch` mà trái yêu cầu nghiệp vụ.

## 6. `noneMatch`: không phần tử nào được thỏa điều kiện cấm

\[
\operatorname{noneMatch}(X,p)
\iff \neg\exists x\in X:\ p(x).
\]

~~~java
List<Integer> values = List.of(1, 3, 5);

boolean noneEven = values.stream()
    .noneMatch(n -> n % 2 == 0);

System.out.println(noneEven); // true
~~~

Khi thêm `4`, `noneMatch` trả `false`, vì đã tìm thấy một phần tử làm **phản ví dụ** cho “không có”.

### 6.1. Short-circuit và tập rỗng

- `noneMatch(p)` có thể dừng khi **gặp một phần tử thỏa p**.
- Trên collection rỗng, `noneMatch(p)` trả **true**.
- Predicate **không được gọi** cho phần tử nào nếu nguồn rỗng.

~~~java
System.out.println(
    List.<String>of().stream()
        .noneMatch(s -> s.isBlank())
); // true
~~~

### 6.2. Chú ý đặt tên điều kiện

~~~java
boolean noneBlocked = lessons.stream()
    .noneMatch(Lesson::blocked);
~~~

Đọc tự nhiên: “**không có** bài nào `blocked`”. Nếu predicate đã mang phủ định như `notBlocked`, ghép thêm `noneMatch` dễ dẫn đến **phủ định kép**:

~~~java
// Điều này nghĩa là: không bài nào không bị blocked
// => MỌI bài đều blocked (trong miền hữu hạn).
boolean allBlocked = lessons.stream()
    .noneMatch(lesson -> !lesson.blocked());
~~~

Chọn tên `hasBlocked`, `noneBlocked`, `allReviewed`, `anyUnreviewed` rõ ràng để tránh nhầm logic.

## 7. Bảng chân trị cho tập rỗng và không rỗng

Các phép `*Match` là cách hiện thực hóa các lượng từ logic trên những phần tử có thể duyệt.

| Tập dữ liệu | `anyMatch(p)` | `allMatch(p)` | `noneMatch(p)` |
| --- | --- | --- | --- |
| `[]` | `false` | `true` | `true` |
| `[p=true]` | `true` | `true` | `false` |
| `[p=false]` | `false` | `false` | `true` |
| `[true,true]` | `true` | `true` | `false` |
| `[true,false]` | `true` | `false` | `false` |
| `[false,false]` | `false` | `false` | `true` |

Các giá trị `true/false` trong cột đầu của những hàng không rỗng đại diện cho **kết quả của predicate với từng phần tử**, không phải giá trị nguyên thủy của phần tử.

### 7.1. Bốn kết quả cần nhớ

~~~text
Nguồn rỗng:
  findFirst()    -> Optional.empty()
  findAny()      -> Optional.empty()
  anyMatch(p)    -> false
  allMatch(p)    -> true
  noneMatch(p)   -> true
~~~

`allMatch` và `noneMatch` trên tập rỗng **cùng đúng** vì không có phản ví dụ cho “tất cả thỏa” và không có bằng chứng cho “có một phần tử thỏa”.

### 7.2. Khi miền nghiệp vụ không chấp nhận rỗng

~~~java
static boolean validSubmission(List<Lesson> lessons) {
    return !lessons.isEmpty()
        && lessons.stream().allMatch(Lesson::reviewed)
        && lessons.stream().noneMatch(Lesson::blocked);
}
~~~

`!isEmpty()` là **điều kiện nghiệp vụ độc lập**, không phải sửa lỗi của `allMatch`.

### 7.3. `allMatch` không trả “đã thực sự kiểm ít nhất một phần tử”

Nếu muốn báo cáo vừa “không có phần tử” vừa “tất cả đều hợp lệ”, đừng gộp thành một boolean duy nhất. Dùng record:

~~~java
record ValidationSummary(
    boolean hasElements,
    boolean allValid
) {}
~~~

Đặt hai trường riêng giúp UI trả thông báo đúng như “Danh sách trống” và “Có phần tử sai”.

## 8. Luật logic giữa `anyMatch`, `allMatch` và `noneMatch`

Giả sử predicate \(p\) là một hàm được xác định trên mọi phần tử, không có side effect ảnh hưởng tới quá trình duyệt. Với một tập hữu hạn:

\[
\operatorname{noneMatch}(p)=\neg\operatorname{anyMatch}(p).
\]

\[
\operatorname{allMatch}(p)=
\neg\operatorname{anyMatch}(\neg p).
\]

\[
\operatorname{anyMatch}(p)=
\neg\operatorname{allMatch}(\neg p).
\]

\[
\operatorname{noneMatch}(p)=
\operatorname{allMatch}(\neg p).
\]

Trong Java:

~~~java
List<Integer> values = List.of(1, 3, 5);
Predicate<Integer> isEven = n -> n % 2 == 0;

boolean a = values.stream().noneMatch(isEven);
boolean b = !values.stream().anyMatch(isEven);
boolean c = values.stream().allMatch(isEven.negate());

System.out.println(a == b && b == c); // true
~~~

### 8.1. Luật còn đúng trên tập rỗng

~~~text
noneMatch(p) = true
!anyMatch(p) = !false = true
allMatch(not p) = true
~~~

Đây là một lý do sự lựa chọn `allMatch(empty)=true` **phù hợp các luật logic**.

### 8.2. Cần phân biệt tương đương kết quả với tương đương tác dụng phụ

Nếu `p` ghi log, sửa biến hoặc đọc clock, hai pipeline có thể đưa ra cùng boolean trong một lần chạy nhưng **không cùng số lần và thứ tự gọi callback**, nhất là khi chạy song song. Những luật trên dùng để **suy luận về giá trị**, không phải bảo đảm trace I/O.

### 8.3. Luật logic không yêu cầu so hai stream object

Mỗi lần gọi `values.stream()` tạo một pipeline mới trên nguồn collection. Không thể dùng một đối tượng `Stream` đã chạy terminal operation rồi kiểm phép còn lại trên **chính stream ấy**; đây là quy tắc vòng đời của Stream, không phải giới hạn toán học của lượng từ.

## 9. `Predicate<T>` và hợp thành điều kiện

Một `Predicate<T>` là hàm có dạng:

\[
p:T\to boolean.
\]

Trong Java:

~~~java
import java.util.function.Predicate;

Predicate<Lesson> reviewed = Lesson::reviewed;
Predicate<Lesson> notBlocked = lesson -> !lesson.blocked();
Predicate<Lesson> publishable = reviewed.and(notBlocked);

boolean allPublishable = lessons.stream()
    .allMatch(publishable);
~~~

`Predicate.and`, `.or` và `.negate` kết hợp logic trên **cùng một đầu vào**, không phải nối output boolean vào một hàm cần `Lesson`.

### 9.1. `and`: đồng thời thỏa hai điều kiện

~~~java
Predicate<Integer> positive = n -> n > 0;
Predicate<Integer> even = n -> n % 2 == 0;
Predicate<Integer> positiveEven = positive.and(even);

boolean hasPositiveEven = List.of(-2, 3, 8).stream()
    .anyMatch(positiveEven);

System.out.println(hasPositiveEven); // true
~~~

`positive.and(even)` có **short-circuit bên trong predicate**: nếu `positive.test(n)` là false, không cần gọi `even.test(n)`.

### 9.2. `or`: một trong hai điều kiện đúng

~~~java
Predicate<Integer> negative = n -> n < 0;
Predicate<Integer> tooLarge = n -> n > 100;
Predicate<Integer> needsAttention = negative.or(tooLarge);

boolean found = List.of(1, 50, 150).stream()
    .anyMatch(needsAttention);

System.out.println(found); // true
~~~

### 9.3. `negate`: phủ định một predicate

~~~java
Predicate<Lesson> blocked = Lesson::blocked;
Predicate<Lesson> allowed = blocked.negate();

boolean noBlockedA = lessons.stream().noneMatch(blocked);
boolean noBlockedB = lessons.stream().allMatch(allowed);
~~~

Hai kết quả tương đương về logic trên nguồn ổn định và predicate thuần.

### 9.4. Không nhầm `Predicate.and` với `Function.andThen`

`Function<A,B>.andThen(Function<B,C>)` truyền **output B** vào một function tiếp theo. `Predicate<T>.and(Predicate<? super T>)` đánh giá **hai điều kiện trên cùng T**, dừng sớm theo boolean. Dù cùng tinh thần hợp thành hàm bậc cao, **kiểu dữ liệu và semantics khác nhau**.

## 10. Từ `filter().count() > 0` sang `anyMatch`

Một lỗi thiết kế phổ biến là duyệt hết collection để trả lời câu tồn tại:

~~~java
boolean hasBlocked = lessons.stream()
    .filter(Lesson::blocked)
    .count() > 0;
~~~

Viết trực tiếp hơn:

~~~java
boolean hasBlocked = lessons.stream()
    .anyMatch(Lesson::blocked);
~~~

Về ngữ nghĩa, cả hai đều trả lời “có ít nhất một bài blocked?” trên nguồn ổn định và predicate thuần. Nhưng `anyMatch` cho phép **dừng ngay khi đã có bằng chứng**; `count()` có mục tiêu tính **số lượng** và thường phải xét toàn bộ tập ứng viên, dù Stream có các tối ưu tùy nguồn/pipeline.

### 10.1. `count() == size` cũng không phải mẫu ưu tiên cho “tất cả”

~~~java
boolean allReviewed = lessons.stream()
    .filter(Lesson::reviewed)
    .count() == lessons.size();
~~~

Nên viết:

~~~java
boolean allReviewed = lessons.stream()
    .allMatch(Lesson::reviewed);
~~~

Với `List` ổn định, hai biểu thức có thể cùng boolean; `allMatch` diễn tả **ý định** và dừng sớm nếu có một bài chưa review.

### 10.2. Khi `count()` là thao tác đúng

Nếu sản phẩm cần “**có bao nhiêu** bài chưa review”, `count()` là lựa chọn tự nhiên:

~~~java
long unreviewedCount = lessons.stream()
    .filter(lesson -> !lesson.reviewed())
    .count();
~~~

Đừng thay nó bằng `anyMatch`: một boolean không thể cho biết số lượng.

### 10.3. `filter().findFirst().isPresent()` hợp lệ nhưng có thể thừa

~~~java
boolean existsA = lessons.stream()
    .filter(Lesson::blocked)
    .findFirst()
    .isPresent();

boolean existsB = lessons.stream()
    .anyMatch(Lesson::blocked);
~~~

Nếu chỉ cần tồn tại, `existsB` rõ ý định hơn. Nếu bước tiếp theo cần **chính bài blocked đầu tiên** để hiển thị lỗi, giữ `findFirst` rồi xử lý `Optional<Lesson>`.

## 11. Tìm phần tử và xử lý vắng mặt bằng `Optional`

`Stream.findFirst` và `findAny` trả `Optional<T>` vì stream có thể không có phần tử. `Optional` giúp API buộc caller **xem xét trường hợp không tìm thấy**, thay vì giả định có một object.

~~~java
Optional<Lesson> candidate = lessons.stream()
    .filter(lesson -> !lesson.reviewed())
    .findFirst();

candidate.ifPresent(lesson ->
    System.out.println(lesson.id())
);
~~~

Đoạn này minh họa cách tiêu thụ kết quả, nhưng `System.out.println` là **tác dụng phụ ở shell/UI**, không nên đưa vào một pure query function cần tái sử dụng.

### 11.1. Biến đổi kết quả có mặt bằng `map`

~~~java
Optional<String> firstId = lessons.stream()
    .filter(lesson -> !lesson.reviewed())
    .findFirst()
    .map(Lesson::id);
~~~

Nếu không tìm thấy, `firstId` là `Optional.empty()`. Nếu tìm thấy, nó chứa id của bài tương ứng.

### 11.2. `orElse`, `orElseGet`, `orElseThrow`

~~~java
String firstUnreviewedId = firstId.orElse("NONE");

String idForDisplay = firstId.orElseGet(
    () -> "No pending lesson"
);
~~~

`orElse` **đánh giá đối số ngay khi gọi**. `orElseGet` nhận `Supplier` và chỉ gọi khi Optional rỗng. Với fallback tốn chi phí hoặc có side effect:

~~~java
String id = firstId.orElseGet(
    () -> expensiveFallback()
);
~~~

tránh chạy fallback khi đã tìm thấy. Trong ví dụ này `expensiveFallback()` là hàm minh họa đã được định nghĩa ở một nơi khác; **đừng tự đưa I/O vào pure core** chỉ để tính fallback.

Nếu “không tìm thấy” là lỗi bất thường theo hợp đồng:

~~~java
Lesson required = lessons.stream()
    .filter(l -> l.id().equals("L01"))
    .findFirst()
    .orElseThrow(() ->
        new IllegalStateException("L01 missing")
    );
~~~

Cần phân biệt **missing là tình huống nghiệp vụ dự kiến** (`Optional`, `Result`) với **vi phạm invariant nội bộ** có thể ném exception.

### 11.3. Đừng gọi `.get()` không kiểm tra

~~~java
// Rủi ro NoSuchElementException khi không tìm thấy:
// Lesson lesson = lessons.stream()
//     .filter(Lesson::blocked)
//     .findFirst().get();
~~~

`Optional.get()` không làm phần tử xuất hiện; nó ném `NoSuchElementException` nếu empty. Chỉ dùng khi đã có bằng chứng tồn tại thực sự và chứng minh được **cùng Optional**, không kiểm một stream rồi đọc một stream khác có thể thay đổi.

### 11.4. `Optional` không tự chứa lý do thất bại

`Optional.empty()` cho biết **không có giá trị**, nhưng không giải thích “bài không tồn tại”, “bài không được phép xem” hoặc “database timeout”. Nếu cần phân biệt lỗi, thiết kế API dùng **kiểu kết quả có nhánh lỗi** hoặc `Result<T>` rõ ràng, không biến mọi lỗi thành empty.

## 12. Null, Optional và phần tử null trong nguồn

Stream có thể xuất phát từ collection chứa `null` (ví dụ một `ArrayList`), nhưng **`findFirst`/`findAny` không thể trả một Optional chứa null**. Nếu phần tử được chọn là null, terminal operation có thể ném `NullPointerException`.

~~~java
List<String> nullable = new ArrayList<>();
nullable.add(null);
nullable.add("A");

// Có thể ném NullPointerException:
// nullable.stream().findFirst();
~~~

### 12.1. Cách tốt nhất: bảo vệ dữ liệu tại boundary

~~~java
List<String> stable = List.copyOf(
    List.of("A", "B", "C")
);
~~~

`List.copyOf` **không cho phần tử null**, nên tạo snapshot kiểu này giúp nhiều truy vấn dễ suy luận. Nó không deep-copy những phần tử mutable bên trong; khi dữ liệu là object mutable, vẫn cần defensive copy/value object.

### 12.2. Nếu nguồn ngoài có null và muốn bỏ qua

~~~java
Optional<String> firstNonNull = nullable.stream()
    .filter(Objects::nonNull)
    .findFirst();
~~~

Lúc này `Objects::nonNull` loại các giá trị null trước terminal. Nhưng **đừng lặng lẽ bỏ qua null nếu null thể hiện dữ liệu hỏng**; có thể phải trả validation error thay vì “không tìm thấy”.

### 12.3. Predicate cũng có thể ném exception vì null

~~~java
// Ném NPE nếu gặp phần tử null:
// nullable.stream().anyMatch(String::isBlank);
~~~

Nếu null được phép theo miền:

~~~java
boolean hasBlankOrMissing = nullable.stream()
    .anyMatch(s -> s == null || s.isBlank());
~~~

Điều này đúng với policy “null là missing”; nếu policy khác, cần biểu diễn rõ. **Khớp kiểu `String` không tự bảo đảm non-null ở runtime Java.**

## 13. Lazy evaluation và short-circuit khác nhau thế nào?

`Stream.filter`/`map` là **intermediate operations**: thiết lập pipeline nhưng chưa bắt đầu traversal. `findFirst`, `findAny`, `anyMatch`, `allMatch`, `noneMatch` là **terminal operations**: thúc đẩy việc đánh giá để trả kết quả.

~~~java
Stream<Integer> candidates = List.of(1, 2, 3, 4).stream()
    .filter(n -> n % 2 == 0);
// Đến đây filter callback chưa nhất thiết chạy.

boolean found = candidates.anyMatch(n -> n >= 2);
// Terminal operation khiến pipeline thực thi.
~~~

### 13.1. Short-circuit không có nghĩa “chỉ luôn gọi predicate một lần”

Đối với stream tuần tự có thứ tự, `anyMatch` thường dừng khi gặp kết quả đúng đầu tiên, `allMatch` dừng ở phản ví dụ đầu tiên. Nhưng:

- Không có cam kết **mỗi callback được gọi đúng một lần** trong mọi mô hình thực thi.
- Với stream song song, các task có thể đã xử lý thêm phần tử trước khi dừng.
- Một số nguồn/spliterator và terminal operation có tối ưu riêng.
- Không được dùng số lượt `predicate.test` để tính phí, ghi audit hoặc cập nhật DB.

### 13.2. Đừng đặt side effect quan trọng trong `peek`/predicate

~~~java
// Phản ví dụ về thiết kế:
boolean hasBlocked = lessons.stream()
    .peek(lesson -> audit(lesson))
    .anyMatch(Lesson::blocked);
~~~

Giả sử `audit(...)` là hành động phải ghi nhận **mọi** bài học. `anyMatch` có thể dừng sớm sau một bài blocked; phần còn lại **không được audit**. Đó không phải bug của `anyMatch`, mà là **dùng sai công cụ**.

Muốn audit tất cả, dùng một quy trình effectful có lifecycle/transaction rõ; muốn query thuần, giữ predicate không side effect.

### 13.3. Stream không phải cache kết quả tự động

~~~java
Stream<Lesson> stream = lessons.stream();
boolean a = stream.anyMatch(Lesson::blocked);

// Không hợp lệ: stream đã có terminal operation.
// boolean b = stream.allMatch(Lesson::reviewed);
~~~

Tạo **stream mới từ snapshot ổn định**:

~~~java
boolean anyBlocked = lessons.stream().anyMatch(Lesson::blocked);
boolean allReviewed = lessons.stream().allMatch(Lesson::reviewed);
~~~

Nếu phải chạy nhiều query trên một stream nguồn **chỉ tiêu thụ một lần** (ví dụ dữ liệu I/O), cần thiết kế một phép tổng hợp một lượt, hoặc materialize an toàn theo budget. Không thể giả định có thể mở lại stream đọc socket/file đã đóng.

## 14. Short-circuit và stream vô hạn

Java cho phép stream được sinh theo cách có thể không kết thúc:

~~~java
boolean containsTen = Stream.iterate(0, n -> n + 1)
    .anyMatch(n -> n == 10);

System.out.println(containsTen); // true
~~~

Trên stream tuần tự bắt đầu từ 0 và tăng từng bước, **phần tử 10 xuất hiện sau hữu hạn bước**, nên `anyMatch` có thể hoàn thành.

### 14.1. Ba câu hỏi có thể không bao giờ trả lời được

~~~java
// Không nên thực thi các dòng sau:
// Stream.iterate(0, n -> n + 1).anyMatch(n -> n < 0);
// Stream.iterate(0, n -> n + 1).allMatch(n -> n >= 0);
// Stream.iterate(0, n -> n + 1).noneMatch(n -> n < 0);
~~~

Nếu stream thật sự không có phần tử kết thúc và không xuất hiện bằng chứng/ phản ví dụ cần thiết, terminal operation không thể trả kết quả sau hữu hạn bước.

**Lưu ý số học Java:** `Stream.iterate` với `int` có thể **overflow** sau đủ nhiều bước. Để lý giải stream vô hạn một cách chặt chẽ, hãy xét một sequence sinh số kiểu `BigInteger`, hoặc một stream không đổi:

~~~java
// Luôn có giá trị 1, không có phần tử 0:
Stream.generate(() -> 1);
~~~

Đối với stream generate vô hạn này, `anyMatch(n -> n == 0)` không thể hoàn tất nếu không có ngắt từ bên ngoài; `allMatch(n -> n == 1)` cũng không thể chứng minh xong bằng cách đọc một prefix hữu hạn.

### 14.2. Dùng `limit` để có phạm vi hữu hạn

~~~java
boolean hasNegative = Stream.iterate(0, n -> n + 1)
    .limit(100)
    .anyMatch(n -> n < 0);

System.out.println(hasNegative); // false
~~~

Ta chỉ kiểm 100 phần tử đầu. **`false` ở đây không chứng minh toàn bộ dãy vô hạn không có số âm**; nó chứng minh không có trong **prefix được định nghĩa**.

### 14.3. `findFirst` trên stream vô hạn

~~~java
Optional<Integer> firstEven = Stream.iterate(1, n -> n + 1)
    .filter(n -> n % 2 == 0)
    .findFirst();
// Optional[2]
~~~

Nếu predicate không bao giờ thỏa, `.findFirst()` trên nguồn vô hạn cũng có thể **không kết thúc**. Đây là rủi ro thuộc **termination**, không liên quan trực tiếp việc đầu ra là `Optional`.

## 15. Thứ tự duyệt (`encounter order`) và kết quả có thể tái lập

Nguồn khác nhau có hợp đồng thứ tự khác nhau:

| Nguồn | Encounter order đáng tin cậy? | Gợi ý |
| --- | --- | --- |
| `ArrayList`, `List.of` | Có, theo index | `findFirst` có nghĩa rõ |
| `LinkedHashSet` | Có, theo thứ tự chèn | Đổi thứ tự chèn sẽ đổi first |
| `TreeSet` | Có, theo comparator | `findFirst` thường tương ứng phần tử nhỏ nhất |
| `HashSet` | Không cam kết thứ tự | Không dựa vào phần tử “đầu tiên” |
| `Map.entrySet().stream()` | Phụ thuộc loại Map | `HashMap` không cam kết, `LinkedHashMap` có thứ tự |
| `Stream.generate` | Không xác định encounter order có ý nghĩa như List | Dùng khi không cần first theo index |

### 15.1. `findFirst` trong parallel stream có ordered source

~~~java
List<Integer> numbers = List.of(100, 200, 300, 400);

Optional<Integer> first = numbers.parallelStream()
    .filter(n -> n >= 200)
    .findFirst();

System.out.println(first); // Optional[200]
~~~

Stream từ List có encounter order; `findFirst` phải trả phần tử phù hợp **đầu tiên theo thứ tự đó**, ngay cả khi các phần tử được xử lý song song.

### 15.2. `findAny` không có ràng buộc ấy

~~~java
Optional<Integer> any = numbers.parallelStream()
    .filter(n -> n >= 200)
    .findAny();

// Có thể nhận 200, 300 hoặc 400.
~~~

Không viết unit test yêu cầu `findAny()==200`. Hãy test kết quả **thuộc tập phần tử thỏa predicate**.

### 15.3. `.unordered()` thay đổi quyền chọn

~~~java
Optional<Integer> any = numbers.parallelStream()
    .unordered()
    .filter(n -> n >= 200)
    .findAny();
~~~

`unordered()` cho phép bỏ ràng buộc encounter order ở những thao tác tiếp theo, có thể tạo cơ hội tối ưu. Nhưng nếu yêu cầu là “bài đầu tiên theo thứ tự chương trình”, **không** đặt `.unordered()` rồi dựa vào `findFirst` để giữ nguyên ý nghĩa.

### 15.4. Khi cần ưu tiên rõ ràng, hãy nêu comparator

~~~java
record Candidate(String id, int priority) {}

Optional<Candidate> best = List.of(
    new Candidate("A", 2),
    new Candidate("B", 1),
    new Candidate("C", 1)
).stream().min(
    Comparator.comparingInt(Candidate::priority)
        .thenComparing(Candidate::id)
);

System.out.println(best); // Optional[Candidate[id=B, priority=1]]
~~~

Tìm **min theo comparator** khác tìm **đầu tiên theo encounter order**. Nếu ưu tiên có ý nghĩa nghiệp vụ, mã hóa tiêu chí ấy thay vì hy vọng thứ tự nguồn tình cờ đúng.

## 16. `Collection.contains`, `Set.contains` và `Map.containsKey`

Không phải truy vấn “có tồn tại không” đều cần stream. Với phép kiểm **một giá trị bằng nhau**, collection đã có API trực tiếp.

~~~java
List<String> ids = List.of("L01", "L02", "L03");
boolean hasL02 = ids.contains("L02"); // true
~~~

### 16.1. Nếu gọi lặp lại nhiều lần

~~~java
Set<String> idIndex = Set.copyOf(ids);
boolean hasL02 = idIndex.contains("L02");
~~~

Với `HashSet` và những tập có cấu trúc hash phù hợp, membership lookup thường có **chi phí kỳ vọng gần O(1)**, so với `List.contains` hoặc `stream().anyMatch(id::equals)` thường O(n) theo chiều dài list. Đây là **đánh đổi xây index trước** và tốn bộ nhớ, không phải bảo đảm mọi Set có O(1).

### 16.2. `Map.containsKey` không phải `containsValue`

~~~java
Map<String, Integer> minutes = Map.of(
    "L01", 15,
    "L02", 20
);

boolean hasId = minutes.containsKey("L02"); // true
boolean hasTwenty = minutes.containsValue(20); // true
~~~

`containsKey` kiểm **key**; `containsValue` kiểm **value**. Với map hash phổ biến, tìm key có thể được tối ưu bằng hash, còn tìm value thường phải xét nhiều entry.

### 16.3. Equality và predicate là hai loại câu hỏi khác nhau

~~~java
// Tìm ID đúng bằng "L02":
ids.contains("L02");

// Tìm ID bắt đầu bằng "L":
ids.stream().anyMatch(id -> id.startsWith("L"));
~~~

`contains` thường dùng `equals`; `anyMatch` có thể mô tả **điều kiện tùy ý**. Đừng đổi thành `contains` nếu câu hỏi không phải equality.

### 16.4. Khóa mutable gây lỗi membership

Nếu key trong `HashSet`/`HashMap` có `hashCode/equals` thay đổi sau khi thêm, lookup có thể không tìm thấy. Trong phong cách FP, dùng **value object bất biến** cho key giúp tránh lỗi này. Tuy nhiên, một `record` chứa `List`/array mutable không tự bảo đảm hash ổn định sâu; cần kiểm ownership và defensive copying.

## 17. Truy vấn lồng nhau: tồn tại trong một collection con

Một khóa học chứa nhiều chương; mỗi chương lại chứa nhiều bài. Câu hỏi “có bài nào bị chặn trong bất kỳ chương nào?” tương đương:

\[
\exists\ \text{chapter}\;:\;
\exists\ \text{lesson thuộc chapter}\;:\;\text{blocked}(lesson).
\]

Với mô hình:

~~~java
record Chapter(String id, List<Lesson> lessons) {}

List<Chapter> chapters = List.of(
    new Chapter("C1", lessons)
);
~~~

Không cần `flatMap` nếu chỉ trả boolean:

~~~java
boolean hasBlockedAnywhere = chapters.stream()
    .anyMatch(chapter -> chapter.lessons().stream()
        .anyMatch(Lesson::blocked));
~~~

**Cả hai tầng có thể dừng sớm**: khi tìm thấy một bài blocked trong một chương, chương ấy thỏa predicate của tầng ngoài, nên không cần kiểm mọi chương khác.

### 17.1. “Mọi chương đều có ít nhất một bài” khác “mọi bài đều hợp lệ”

~~~java
boolean everyChapterHasLessons = chapters.stream()
    .allMatch(c -> !c.lessons().isEmpty());

boolean everyLessonReviewed = chapters.stream()
    .allMatch(c -> c.lessons().stream()
        .allMatch(Lesson::reviewed));
~~~

Nếu `chapters=[]`, cả hai `allMatch` đều trả `true`. Nếu một chương có danh sách bài rỗng, `everyLessonReviewed` **vẫn** có thể trả `true` vì inner `allMatch` rỗng là true; trong khi `everyChapterHasLessons` là false. Đây là **hai điều kiện miền khác nhau**.

### 17.2. “Không chương nào chứa bài bị chặn”

~~~java
boolean noBlockedAnywhere = chapters.stream()
    .noneMatch(c -> c.lessons().stream()
        .anyMatch(Lesson::blocked));
~~~

Nếu muốn code dễ đọc hơn, tạo predicate có tên:

~~~java
Predicate<Chapter> containsBlocked = chapter ->
    chapter.lessons().stream().anyMatch(Lesson::blocked);

boolean noBlocked = chapters.stream().noneMatch(containsBlocked);
~~~

### 17.3. Khi `flatMap` phù hợp hơn

Nếu cần **lấy bài bị chặn đầu tiên theo thứ tự tất cả chương và bài**, có thể flatten:

~~~java
Optional<Lesson> firstBlocked = chapters.stream()
    .flatMap(chapter -> chapter.lessons().stream())
    .filter(Lesson::blocked)
    .findFirst();
~~~

`flatMap` tạo một stream phẳng các bài, theo encounter order nếu nguồn và pipeline có thứ tự phù hợp; `findFirst` lấy bài đầu tiên đáp ứng điều kiện. Đây là **yêu cầu khác** so với chỉ trả boolean có tồn tại.

### 17.4. Tránh tạo stream chỉ để trả lời một membership đơn giản

Nếu `Chapter` đã có `Set<String> lessonIds`, câu hỏi “chương có bài ID L05 không?” có thể dùng `.contains("L05")` thay vì quét mọi `Lesson`. **Chọn thuật toán từ bài toán**, không mặc định “mọi thứ đều cần stream”.

## 18. Hiệu ứng và tính đồng thời: predicate phải không can thiệp nguồn

Java Stream kỳ vọng callback trong nhiều pipeline phù hợp nên **non-interfering** và, trong phần lớn trường hợp, **stateless**. Một predicate kiểu:

~~~java
AtomicInteger counter = new AtomicInteger();
boolean found = lessons.parallelStream()
    .anyMatch(lesson -> {
        counter.incrementAndGet();
        return lesson.blocked();
    });
~~~

có thể cho một boolean đúng, nhưng **giá trị `counter` không phải số bài học**: short-circuit và song song khiến một số bài không được đánh giá. Không dùng `counter` làm nguồn tính phí, thống kê audit hoặc khẳng định “đã kiểm tất cả”.

### 18.1. Mutation nguồn trong lúc duyệt

~~~java
List<Integer> mutable = new ArrayList<>(List.of(1, 2, 3));

// Không làm:
// mutable.stream().anyMatch(n -> {
//     mutable.add(n);
//     return n == 3;
// });
~~~

Sửa nguồn ngay trong stream traversal có thể gây `ConcurrentModificationException`, bỏ qua phần tử, hoặc hành vi không được bảo đảm; vấn đề không được giải quyết bằng cách đổi sang `.parallelStream()`.

### 18.2. Một collection thread-safe không làm callback thuần

`ConcurrentHashMap` có iterator và semantics concurrency riêng; nếu predicate vẫn đọc/ghi global counter hay database, query không tự trở thành **referentially transparent**. Hãy tách:

~~~text
Imperative shell:
    nhận/đọc snapshot dữ liệu
               |
               v
Functional core:
    anyMatch / allMatch / noneMatch / findFirst
               |
               v
Imperative shell:
    ghi log và quyết định hành động
~~~

### 18.3. Snapshot ổn định khác live view

~~~java
List<Lesson> snapshot = List.copyOf(mutableLessons);
~~~

Đây là bản sao cấu trúc **không sửa được qua `List` trả về**, nhưng không phải một snapshot **nguyên tử** nếu `mutableLessons` đang bị thread khác sửa mà không đồng bộ. Trong production, cần chụp dữ liệu từ một nguồn nhất quán bằng lock, transaction, hoặc immutable value được publish an toàn.

Nếu từng `Lesson` chứa object mutable, `List.copyOf` cũng **không deep-copy phần tử**. Case study ở phần sau dùng `record` với field bất biến và defensive copy để bảo vệ giá trị.

## 19. Hiệu năng và độ phức tạp của phép tìm

Giả sử collection có \(n\) phần tử, predicate kiểm mỗi phần tử mất chi phí \(C_p\), và nguồn hữu hạn.

| Truy vấn | Trường hợp tốt | Trường hợp xấu | Ghi chú |
| --- | --- | --- | --- |
| `anyMatch(p)` | \(O(C_p)\) nếu phần tử đầu thỏa | \(O(n C_p)\) | Dừng khi gặp `true` |
| `allMatch(p)` | \(O(C_p)\) nếu phần tử đầu sai | \(O(n C_p)\) | Dừng khi gặp `false` |
| `noneMatch(p)` | \(O(C_p)\) nếu phần tử đầu thỏa | \(O(n C_p)\) | Dừng khi gặp `true` |
| `filter(p).findFirst()` | \(O(C_p)\) nếu phần tử đầu hợp lệ | \(O(n C_p)\) | Cần phần tử chứ không chỉ boolean |
| `filter(p).findAny()` | Không cam kết thứ tự | \(O(n C_p)\) trong worst case tuần tự | Song song có scheduling overhead |
| `List.contains(x)` | \(O(C_e)\) nếu đầu tiên trùng | \(O(n C_e)\) | \(C_e\) là chi phí equality |
| `HashSet.contains(x)` | Thường kỳ vọng gần \(O(1)\) | Phụ thuộc hash/collisions | Phải tính chi phí dựng index |
| `Map.containsKey(k)` | Thường kỳ vọng gần \(O(1)\) cho hash map | Phụ thuộc implementation | Tìm key, không tìm value |

Nếu predicate chỉ là phép so sánh đơn giản, thường coi \(C_p=O(1)\). Nhưng nếu predicate **quét một collection con** hoặc gọi hàm parse đắt tiền, không được bỏ chi phí ấy khỏi độ phức tạp.

### 19.1. Nhiều truy vấn độc lập có thể duyệt nguồn nhiều lần

~~~java
boolean allReviewed = lessons.stream().allMatch(Lesson::reviewed);
boolean noneBlocked = lessons.stream().noneMatch(Lesson::blocked);
boolean anyLong = lessons.stream().anyMatch(l -> l.minutes() >= 60);
~~~

Trong worst case, ba truy vấn duyệt gần \(3n\) phần tử. Với dữ liệu nhỏ và vài phép kiểm, cách viết này có thể **dễ đọc và đủ nhanh**. Nếu source lớn, từ I/O hoặc tốn chi phí decode, cân nhắc một vòng lặp tổng hợp một lượt.

### 19.2. Một lượt duyệt có phải luôn tốt hơn?

Không nhất thiết. Khi tách thành các `*Match`, từng phép có thể **dừng sớm**. Một vòng lặp tạo báo cáo chi tiết thường phải duyệt nhiều hơn và có thể tạo kết quả trung gian. Tối ưu chỉ có ý nghĩa nếu có **số đo workload thực**.

### 19.3. Đừng dùng parallel stream chỉ vì danh sách lớn

`parallelStream` có chi phí chia task, scheduler, gộp kết quả, contention. Truy vấn rất nhẹ trên list vừa có thể chậm hơn tuần tự. Ngoài ra, `findFirst` phải giữ encounter order trong trường hợp nguồn ordered. Benchmark với JMH, dữ liệu thực và concurrency thực trước khi chọn.

### 19.4. Phân biệt latency và throughput

Một parallel `anyMatch` có thể giảm latency của một truy vấn đắt tiền trong một số môi trường, nhưng nhiều request đồng thời dùng common ForkJoinPool có thể tranh CPU. Tính thuần giúp song song hóa dễ suy luận, **không tự bảo đảm hiệu năng**.

## 20. Tìm lỗi đầu tiên hay thu thập mọi lỗi?

Một validation có thể cần:

~~~text
"Có ít nhất một bài chưa review không?"
  -> anyMatch(!reviewed)

"Bài chưa review đầu tiên là gì?"
  -> filter(!reviewed).findFirst()

"Mọi bài đều được review chưa?"
  -> allMatch(reviewed)

"Liệt kê toàn bộ bài chưa review"
  -> filter(!reviewed).toList()
~~~

`findFirst`/`anyMatch` phù hợp để **dừng ở một bằng chứng**. Nếu UI cần **liệt kê mọi lỗi**, phải duyệt đầy đủ qua `filter(...).toList()` hoặc tích lũy `Issue`, không dùng một short-circuit terminal operation rồi mặc định đã đánh giá tất cả.

### 20.1. Đúng/sai so với chẩn đoán

~~~java
boolean allValid = lessons.stream()
    .allMatch(Lesson::reviewed);

Optional<Lesson> firstInvalid = lessons.stream()
    .filter(l -> !l.reviewed())
    .findFirst();
~~~

Đoạn này có thể kiểm logic trong hai lượt. Nếu màn hình cần cả câu trả lời và vị trí lỗi đầu tiên, có thể chỉ chạy `findFirst` rồi suy:

~~~java
Optional<Lesson> firstInvalid = lessons.stream()
    .filter(l -> !l.reviewed())
    .findFirst();

boolean allValid = firstInvalid.isEmpty();
~~~

**Luật:** với collection hữu hạn, predicate thuần và không có exception, `allMatch(p)` đúng khi không tồn tại phần tử thỏa `!p`. Nhưng nếu còn yêu cầu `!lessons.isEmpty()`, phải kiểm riêng.

### 20.2. Chọn đầu tiên có thể là yêu cầu sản phẩm

Nếu UI hiển thị “lỗi đầu tiên theo thứ tự bài học”, phải dùng nguồn ordered và `findFirst`. Với `findAny` chạy song song, lỗi hiển thị có thể thay đổi giữa các lần cùng input, gây khó kiểm thử và hỗ trợ người dùng.

### 20.3. Tất cả lỗi cần báo không nên dùng side effect trong `allMatch`

~~~java
// Không bảo đảm gọi recordError cho mọi invalid lesson:
// boolean valid = lessons.stream().allMatch(lesson -> {
//     if (!lesson.reviewed()) recordError(lesson);
//     return lesson.reviewed();
// });
~~~

`allMatch` dừng ở lỗi đầu. Dùng phép biến đổi `filter`/`map` thuần để tạo `List<Issue>` rồi giao danh sách ấy cho shell hiển thị/audit.

## 21. Case study: kiểm tra mức sẵn sàng phát hành khóa học

Một hệ thống nội dung có **danh sách bài học** theo thứ tự. Mỗi bài có:

- `id`, `title`, `minutes`.
- `reviewed`: đã qua rà soát nội dung hay chưa.
- `blocked`: có bị chặn phát hành do một lý do độc lập không.
- `topics`: tập các nhãn chuyên đề.

`reviewed` và `blocked` **không phải hai trạng thái loại trừ nhau**: một bài có thể đã review rồi nhưng sau đó bị chặn vì vấn đề pháp lý/chính sách, và cũng có thể chưa review nhưng không bị chặn. Dùng hai boolean ở đây hợp lý vì chúng là **hai thuộc tính độc lập**, không phải mã hóa một vòng đời có nhiều pha.

### 21.1. Quy tắc nghiệp vụ

Một khóa học **sẵn sàng phát hành** trong ví dụ nếu và chỉ nếu:

1. Có **ít nhất một bài học**.
2. **Tất cả** bài đã được review.
3. **Không có** bài nào bị blocked.

~~~text
ready = hasLessons && allReviewed && noneBlocked
~~~

Nếu rỗng, `allReviewed=true` và `noneBlocked=true` về logic, nhưng **`ready=false` vì thiếu bài học**.

### 21.2. Các loại query

| API | Câu hỏi | Kiểu trả |
| --- | --- | --- |
| `findById(course,id)` | Bài có ID này là bài nào? | `Optional<Lesson>` |
| `firstUnreviewed(course)` | Bài đầu tiên chưa review? | `Optional<Lesson>` |
| `findAnyReviewCandidateParallel(course)` | Một bài có thể review bất kỳ? | `Optional<Lesson>` |
| `hasAnyBlocked(course)` | Có bài blocked không? | `boolean` |
| `allReviewed(course)` | Tất cả đã review? | `boolean` |
| `noneBlocked(course)` | Không có bài blocked? | `boolean` |
| `hasTopic(course,topic)` | Có bài gắn topic này? | `boolean` |
| `readyForRelease(course)` | Đủ ba điều kiện phát hành? | `boolean` |
| `analyze(course)` | Snapshot trạng thái và lỗi đầu tiên? | `ReadinessReport` |

### 21.3. Dữ liệu đầu vào phải ổn định

Ví dụ dùng:

~~~text
Course(List<Lesson>)
Lesson(String id, String title, int minutes,
       boolean reviewed, boolean blocked, Set<String> topics)
~~~

Constructor `Course` đóng danh sách bằng `List.copyOf`, kiểm `Lesson` khác null và ID không trùng. `Lesson` là record có các field bất biến cùng `Set.copyOf(topics)`; do đó các query không cần khóa khi đọc một **snapshot được publish an toàn**.

### 21.4. Không nhầm cùng snapshot với cùng stream

Có thể chạy nhiều `course.lessons().stream()` trên **cùng một `Course` bất biến**, mỗi lần tạo stream mới. Không thể chạy lại terminal operation trên chính một `Stream` cũ đã tiêu thụ.

### 21.5. `findAny` không được dùng làm “first candidate”

Để minh họa lựa chọn tùy ý, case study có `findAnyReviewCandidateParallel`; các bài kiểm thử chỉ kiểm kết quả **đúng predicate**, không kiểm ID cụ thể khi có nhiều ứng viên. Mọi nơi cần thông báo ổn định dùng `firstUnreviewed`/`firstProblemId` dựa trên list encounter order.

## 22. Mã Java 17 hoàn chỉnh: `CourseQueryDemo`

Lưu đoạn dưới thành `CourseQueryDemo.java` nếu muốn tự chạy trong dự án Java 17. Chương trình dùng thư viện chuẩn Java, không cần preview feature. Trong phạm vi STEP 4 của bài, code là **ví dụ học tập chưa được chạy biên dịch/kiểm thử tại bước viết nội dung**.

~~~java
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Objects;
import java.util.Optional;
import java.util.Set;

public final class CourseQueryDemo {
    private CourseQueryDemo() {}

    // Các trường chứa String, int, boolean, Set<String> ổn định.
    record Lesson(
        String id,
        String title,
        int minutes,
        boolean reviewed,
        boolean blocked,
        Set<String> topics
    ) {
        Lesson {
            id = Objects.requireNonNull(id, "id").strip();
            title = Objects.requireNonNull(title, "title").strip();
            if (id.isEmpty() || title.isEmpty()
                    || minutes <= 0) {
                throw new IllegalArgumentException(
                    "Invalid lesson fields"
                );
            }
            Objects.requireNonNull(topics, "topics");
            for (String topic : topics) {
                if (topic == null || topic.isBlank()) {
                    throw new IllegalArgumentException(
                        "Invalid topic"
                    );
                }
            }
            topics = Set.copyOf(topics);
        }
    }

    // Course là snapshot theo encounter order.
    record Course(List<Lesson> lessons) {
        Course {
            lessons = List.copyOf(
                Objects.requireNonNull(lessons, "lessons")
            );
            Set<String> ids = new HashSet<>();
            for (Lesson lesson : lessons) {
                if (!ids.add(lesson.id())) {
                    throw new IllegalArgumentException(
                        "Duplicate lesson id: " + lesson.id()
                    );
                }
            }
        }
    }

    // Báo cáo thuần từ một snapshot.
    record ReadinessReport(
        boolean hasLessons,
        boolean anyUnreviewed,
        boolean allReviewed,
        boolean noneBlocked,
        Optional<String> firstProblemId,
        boolean readyForRelease
    ) {
        ReadinessReport {
            Objects.requireNonNull(
                firstProblemId, "firstProblemId"
            );
            boolean expectedReady =
                hasLessons && allReviewed && noneBlocked;
            if (readyForRelease != expectedReady
                    || anyUnreviewed == allReviewed
                    || (!hasLessons
                        && firstProblemId.isPresent())) {
                throw new IllegalArgumentException(
                    "Inconsistent report"
                );
            }
        }
    }

    private static Course requireCourse(Course course) {
        return Objects.requireNonNull(course, "course");
    }

    // Cần giá trị: bài có ID xác định.
    static Optional<Lesson> findById(
            Course course, String id) {
        requireCourse(course);
        String expected = Objects.requireNonNull(
            id, "id"
        ).strip();
        if (expected.isEmpty()) {
            throw new IllegalArgumentException("Blank id");
        }
        return course.lessons().stream()
            .filter(l -> l.id().equals(expected))
            .findFirst();
    }

    // Cần giá trị đầu tiên theo thứ tự chương trình.
    static Optional<Lesson> firstUnreviewed(Course course) {
        requireCourse(course);
        return course.lessons().stream()
            .filter(l -> !l.reviewed())
            .findFirst();
    }

    // Khi ưu tiên thứ tự không quan trọng:
    // Nhiều bài hợp lệ có thể được chọn ở những lần chạy khác.
    static Optional<Lesson> findAnyReviewCandidateParallel(
            Course course) {
        requireCourse(course);
        return course.lessons().parallelStream()
            .filter(l -> !l.reviewed() && !l.blocked())
            .findAny();
    }

    // Câu hỏi tồn tại: chỉ cần boolean.
    static boolean hasAnyBlocked(Course course) {
        requireCourse(course);
        return course.lessons().stream()
            .anyMatch(Lesson::blocked);
    }

    static boolean hasAnyUnreviewed(Course course) {
        requireCourse(course);
        return course.lessons().stream()
            .anyMatch(l -> !l.reviewed());
    }

    // Với danh sách rỗng, allMatch() == true.
    static boolean allReviewed(Course course) {
        requireCourse(course);
        return course.lessons().stream()
            .allMatch(Lesson::reviewed);
    }

    // Với danh sách rỗng, noneMatch() == true.
    static boolean noneBlocked(Course course) {
        requireCourse(course);
        return course.lessons().stream()
            .noneMatch(Lesson::blocked);
    }

    // Membership lồng nhau, topic so chính xác theo String.
    static boolean hasTopic(
            Course course, String topic) {
        requireCourse(course);
        String expected = Objects.requireNonNull(
            topic, "topic"
        );
        if (expected.isBlank()) {
            throw new IllegalArgumentException("Blank topic");
        }
        return course.lessons().stream()
            .anyMatch(l -> l.topics().contains(expected));
    }

    // Predicate lồng nhau: một bài có topic mang prefix.
    static boolean hasTopicPrefix(
            Course course, String prefix) {
        requireCourse(course);
        String expected = Objects.requireNonNull(
            prefix, "prefix"
        );
        if (expected.isEmpty()) {
            throw new IllegalArgumentException("Empty prefix");
        }
        return course.lessons().stream()
            .anyMatch(l -> l.topics().stream()
                .anyMatch(t -> t.startsWith(expected)));
    }

    // Có nonempty requirement, tránh vacuous truth sai nghiệp vụ.
    static boolean readyForRelease(Course course) {
        requireCourse(course);
        return !course.lessons().isEmpty()
            && course.lessons().stream()
                .allMatch(Lesson::reviewed)
            && course.lessons().stream()
                .noneMatch(Lesson::blocked);
    }

    // Mỗi call stream() tạo một pipeline độc lập trên cùng snapshot.
    static ReadinessReport analyze(Course course) {
        requireCourse(course);
        List<Lesson> lessons = course.lessons();
        boolean hasLessons = !lessons.isEmpty();
        boolean anyUnreviewed = lessons.stream()
            .anyMatch(l -> !l.reviewed());
        boolean allReviewed = lessons.stream()
            .allMatch(Lesson::reviewed);
        boolean noneBlocked = lessons.stream()
            .noneMatch(Lesson::blocked);

        Optional<String> firstProblemId = lessons.stream()
            .filter(l -> !l.reviewed() || l.blocked())
            .map(Lesson::id)
            .findFirst();

        return new ReadinessReport(
            hasLessons,
            anyUnreviewed,
            allReviewed,
            noneBlocked,
            firstProblemId,
            hasLessons && allReviewed && noneBlocked
        );
    }

    // Khi bắt buộc cần liệt kê MỌI bài có vấn đề:
    static List<String> allProblemIds(Course course) {
        requireCourse(course);
        return course.lessons().stream()
            .filter(l -> !l.reviewed() || l.blocked())
            .map(Lesson::id)
            .toList();
    }

    static Course sample() {
        return new Course(List.of(
            new Lesson(
                "L01", "Pure functions", 30,
                true, false, Set.of("java", "fp")
            ),
            new Lesson(
                "L02", "Composition", 25,
                false, false, Set.of("functions")
            ),
            new Lesson(
                "L03", "Testing", 15,
                true, true, Set.of("testing")
            )
        ));
    }

    static Course readySample() {
        return new Course(List.of(
            new Lesson(
                "A", "Functions", 20,
                true, false, Set.of("fp")
            ),
            new Lesson(
                "B", "Immutability", 20,
                true, false, Set.of("java")
            )
        ));
    }

    public static void main(String[] args) {
        Course course = sample();

        System.out.println(
            firstUnreviewed(course).map(Lesson::id)
        ); // Optional[L02]

        System.out.println(hasAnyBlocked(course)); // true
        System.out.println(allReviewed(course));    // false
        System.out.println(noneBlocked(course));    // false
        System.out.println(readyForRelease(course)); // false
        System.out.println(hasTopic(course, "fp"));  // true

        System.out.println(analyze(course));
        // ReadinessReport[hasLessons=true, ...,
        // firstProblemId=Optional[L02], readyForRelease=false]

        Course empty = new Course(List.of());
        System.out.println(allReviewed(empty));    // true
        System.out.println(noneBlocked(empty));    // true
        System.out.println(readyForRelease(empty)); // false

        System.out.println(
            readyForRelease(readySample())
        ); // true
    }
}
~~~

### 22.1. Vì sao cần giữ `Course` bất biến?

Nếu nhiều lời gọi `analyze(course)` cùng quan sát một snapshot không đổi, `firstProblemId` và các boolean được tính từ cùng dữ liệu. Constructor:

~~~java
lessons = List.copyOf(lessons);
~~~

không cho caller sửa thêm/xóa bài trong list của `Course`. Mỗi `Lesson` giữ `String`/primitive và `Set<String>` không cho sửa cấu trúc, tránh mutable alias của nội dung mô tả trong ví dụ.

**Giới hạn:** `List.copyOf` không tự tạo snapshot nguyên tử nếu có thread sửa collection đầu vào cùng lúc. Lớp nhận dữ liệu phải bảo đảm nguồn ổn định khi tạo `Course`.

### 22.2. Vì sao không dùng một `Stream` cho mọi thuộc tính?

Trong `analyze`:

~~~java
lessons.stream().anyMatch(...);
lessons.stream().allMatch(...);
lessons.stream().noneMatch(...);
~~~

Mỗi lần gọi `.stream()` tạo pipeline mới; các terminal operation **đều tiêu thụ pipeline của chính chúng**. Vì nguồn là immutable list trong một `Course`, các kết quả thuộc cùng snapshot. Với input lớn hoặc nguồn một-lượt, có thể thiết kế một phép duyệt một lần; bài ưu tiên rõ semantics trước.

### 22.3. `findAnyReviewCandidateParallel` cố ý không cam kết ID nào

Chỉ cần **một** bài vừa chưa review vừa không blocked. Nếu có nhiều bài thỏa, kết quả tùy runtime. Phương thức có tên `findAny...`, không giả làm `firstUnreviewed`. Test chỉ nên xác nhận bài trả về **thuộc snapshot** và **thỏa predicate**.

### 22.4. Báo cáo sẵn sàng tách chân lý rỗng khỏi chính sách

~~~text
Course rỗng:
  hasLessons     = false
  anyUnreviewed  = false
  allReviewed    = true
  noneBlocked    = true
  firstProblemId = Optional.empty
  readyForRelease= false
~~~

Đó không phải mâu thuẫn. Các phép lượng từ vẫn đúng toán học; điều kiện **có ít nhất một bài** là một quy tắc bổ sung.

### 22.5. Kiểm trùng ID tránh mơ hồ cho `findById`

Trong ví dụ, constructor `Course` cấm `id` trùng, nên `findById` không phải chọn giữa hai bài cùng ID. Nếu miền cho phép nhiều phiên bản bài cùng ID, khóa phải gồm thêm `version`, hoặc API trả nhiều kết quả, thay vì dùng `findFirst` để che mơ hồ dữ liệu.

### 22.6. Tập topics được so chính xác

`hasTopic(course,"fp")` không giống `hasTopic(course,"FP")`. Nếu nghiệp vụ cần tra cứu không phân biệt hoa/thường, **chuẩn hóa ở boundary** (ví dụ `toLowerCase(Locale.ROOT)`) và dùng cùng quy tắc khi tạo/tìm topic, không sửa một phía rồi để kết quả khó giải thích.

## 23. JUnit Jupiter: kiểm lượng từ, Optional, thứ tự và snapshot

Một bộ test hữu ích phải tách **logic lượng từ** khỏi **chính sách khóa học**, đồng thời không giả định `findAny` luôn chọn một ID cụ thể.

Đặt class dưới vào `CourseQueryDemoTest.java` trong **cùng package** với `CourseQueryDemo`, khai báo **JUnit Jupiter 5** trong dự án. Đây là mã kiểm thử minh họa trong nội dung bài, **chưa có kết quả chạy thực tế ở STEP 4**.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Optional;
import java.util.Set;
import java.util.SplittableRandom;
import java.util.function.Predicate;
import org.junit.jupiter.api.Test;

class CourseQueryDemoTest {

    private static CourseQueryDemo.Lesson lesson(
            String id, boolean reviewed, boolean blocked) {
        return new CourseQueryDemo.Lesson(
            id, "Title " + id, 10,
            reviewed, blocked, Set.of("fp")
        );
    }

    private static CourseQueryDemo.Course course(
            CourseQueryDemo.Lesson... lessons) {
        return new CourseQueryDemo.Course(
            List.of(lessons)
        );
    }

    @Test
    void sampleHasExpectedFirstUnreviewedAndBlocked() {
        var data = CourseQueryDemo.sample();

        assertEquals(
            Optional.of("L02"),
            CourseQueryDemo.firstUnreviewed(data)
                .map(CourseQueryDemo.Lesson::id)
        );
        assertTrue(CourseQueryDemo.hasAnyBlocked(data));
        assertTrue(CourseQueryDemo.hasAnyUnreviewed(data));
        assertFalse(CourseQueryDemo.allReviewed(data));
        assertFalse(CourseQueryDemo.noneBlocked(data));
        assertFalse(CourseQueryDemo.readyForRelease(data));
    }

    @Test
    void readyCourseRequiresAllThreeConditions() {
        var data = CourseQueryDemo.readySample();

        assertTrue(CourseQueryDemo.allReviewed(data));
        assertTrue(CourseQueryDemo.noneBlocked(data));
        assertFalse(CourseQueryDemo.hasAnyUnreviewed(data));
        assertFalse(CourseQueryDemo.hasAnyBlocked(data));
        assertTrue(CourseQueryDemo.readyForRelease(data));
        assertEquals(List.of(), CourseQueryDemo.allProblemIds(data));
    }

    @Test
    void emptyCourseShowsVacuousTruth() {
        var empty = course();

        assertFalse(CourseQueryDemo.hasAnyBlocked(empty));
        assertFalse(CourseQueryDemo.hasAnyUnreviewed(empty));
        assertTrue(CourseQueryDemo.allReviewed(empty));
        assertTrue(CourseQueryDemo.noneBlocked(empty));
        assertFalse(CourseQueryDemo.readyForRelease(empty));
        assertEquals(Optional.empty(),
            CourseQueryDemo.firstUnreviewed(empty));
        assertEquals(Optional.empty(),
            CourseQueryDemo.findById(empty, "MISSING"));
    }

    @Test
    void singleReviewedUnblockedLessonIsReady() {
        var data = course(lesson("A", true, false));
        assertTrue(CourseQueryDemo.readyForRelease(data));
    }

    @Test
    void singleUnreviewedLessonIsNotReady() {
        var data = course(lesson("A", false, false));
        assertFalse(CourseQueryDemo.readyForRelease(data));
        assertEquals(Optional.of("A"),
            CourseQueryDemo.firstUnreviewed(data)
                .map(CourseQueryDemo.Lesson::id));
    }

    @Test
    void reviewedButBlockedLessonIsNotReady() {
        var data = course(lesson("A", true, true));

        assertTrue(CourseQueryDemo.allReviewed(data));
        assertFalse(CourseQueryDemo.noneBlocked(data));
        assertFalse(CourseQueryDemo.readyForRelease(data));
    }

    @Test
    void findFirstRespectsListEncounterOrder() {
        var data = course(
            lesson("A", false, false),
            lesson("B", false, false),
            lesson("C", true, false)
        );

        assertEquals(
            Optional.of("A"),
            CourseQueryDemo.firstUnreviewed(data)
                .map(CourseQueryDemo.Lesson::id)
        );
    }

    @Test
    void findByIdUsesActualIdNotObjectIdentity() {
        var data = course(
            lesson("A", true, false),
            lesson("B", false, false)
        );

        assertEquals(
            Optional.of("B"),
            CourseQueryDemo.findById(data, " B ")
                .map(CourseQueryDemo.Lesson::id)
        );
        assertTrue(
            CourseQueryDemo.findById(data, "C").isEmpty()
        );
    }

    @Test
    void findAnyParallelOnlyPromisesMatchingCandidate() {
        List<CourseQueryDemo.Lesson> source =
            new ArrayList<>();
        for (int i = 0; i < 100; i++) {
            source.add(lesson(
                "L" + i,
                i % 5 == 0,
                i % 7 == 0
            ));
        }
        var data = new CourseQueryDemo.Course(source);

        for (int i = 0; i < 20; i++) {
            var chosen = CourseQueryDemo
                .findAnyReviewCandidateParallel(data);
            assertTrue(chosen.isPresent());
            assertTrue(data.lessons().contains(chosen.orElseThrow()));
            assertFalse(chosen.orElseThrow().reviewed());
            assertFalse(chosen.orElseThrow().blocked());
        }
        // Không assert ID "L1" hay "L2" cố định.
    }

    @Test
    void topicQueriesUseExactMembershipAndPrefix() {
        var data = CourseQueryDemo.sample();

        assertTrue(CourseQueryDemo.hasTopic(data, "fp"));
        assertFalse(CourseQueryDemo.hasTopic(data, "FP"));
        assertTrue(CourseQueryDemo.hasTopicPrefix(data, "test"));
        assertFalse(CourseQueryDemo.hasTopicPrefix(data, "math"));
    }

    @Test
    void resultReportIsConsistentWithStandaloneQueries() {
        var data = CourseQueryDemo.sample();
        var report = CourseQueryDemo.analyze(data);

        assertTrue(report.hasLessons());
        assertEquals(
            CourseQueryDemo.hasAnyUnreviewed(data),
            report.anyUnreviewed()
        );
        assertEquals(
            CourseQueryDemo.allReviewed(data),
            report.allReviewed()
        );
        assertEquals(
            CourseQueryDemo.noneBlocked(data),
            report.noneBlocked()
        );
        assertEquals(Optional.of("L02"),
            report.firstProblemId());
        assertEquals(
            CourseQueryDemo.readyForRelease(data),
            report.readyForRelease()
        );
    }

    @Test
    void emptyReportKeepsEmptySeparateFromAllTrue() {
        var report = CourseQueryDemo.analyze(course());

        assertFalse(report.hasLessons());
        assertFalse(report.anyUnreviewed());
        assertTrue(report.allReviewed());
        assertTrue(report.noneBlocked());
        assertTrue(report.firstProblemId().isEmpty());
        assertFalse(report.readyForRelease());
    }

    @Test
    void allProblemsDoNotStopAtFirstViolation() {
        var data = CourseQueryDemo.sample();

        assertEquals(
            List.of("L02", "L03"),
            CourseQueryDemo.allProblemIds(data)
        );
        assertEquals(
            Optional.of("L02"),
            CourseQueryDemo.analyze(data).firstProblemId()
        );
    }

    @Test
    void inputListMutationCannotChangeCourseSnapshot() {
        List<CourseQueryDemo.Lesson> source =
            new ArrayList<>();
        source.add(lesson("A", true, false));
        var data = new CourseQueryDemo.Course(source);

        source.clear();

        assertEquals(1, data.lessons().size());
        assertTrue(CourseQueryDemo.readyForRelease(data));
        assertThrows(UnsupportedOperationException.class,
            () -> data.lessons().clear());
    }

    @Test
    void topicSetIsDefensivelyCopied() {
        Set<String> topics = new HashSet<>(
            Set.of("fp")
        );
        var item = new CourseQueryDemo.Lesson(
            "A", "Topic lesson", 12,
            true, false, topics
        );
        topics.clear();

        assertTrue(item.topics().contains("fp"));
        assertThrows(UnsupportedOperationException.class,
            () -> item.topics().add("new"));
    }

    @Test
    void duplicateIdsAreRejectedRatherThanSilentlySelected() {
        assertThrows(IllegalArgumentException.class,
            () -> course(
                lesson("A", true, false),
                lesson("A", false, false)
            ));
    }

    @Test
    void invalidLessonFieldsAreRejected() {
        assertThrows(IllegalArgumentException.class,
            () -> new CourseQueryDemo.Lesson(
                "  ", "T", 10, true, false, Set.of()
            ));
        assertThrows(IllegalArgumentException.class,
            () -> new CourseQueryDemo.Lesson(
                "A", "T", 0, true, false, Set.of()
            ));
        assertThrows(NullPointerException.class,
            () -> new CourseQueryDemo.Lesson(
                "A", "T", 10, true, false, null
            ));
        assertThrows(IllegalArgumentException.class,
            () -> new CourseQueryDemo.Lesson(
                "A", "T", 10, true, false, Set.of(" ")
            ));
    }

    @Test
    void blankQueryCriteriaAreRejected() {
        var data = CourseQueryDemo.sample();

        assertThrows(IllegalArgumentException.class,
            () -> CourseQueryDemo.findById(data, "  "));
        assertThrows(IllegalArgumentException.class,
            () -> CourseQueryDemo.hasTopic(data, "  "));
        assertThrows(IllegalArgumentException.class,
            () -> CourseQueryDemo.hasTopicPrefix(data, ""));
    }

    @Test
    void reportConstructorRejectsContradictoryFlags() {
        assertThrows(IllegalArgumentException.class,
            () -> new CourseQueryDemo.ReadinessReport(
                false, false, true, true,
                Optional.empty(), true
            ));
    }

    @Test
    void allAndAnyAreLogicalComplementsForPurePredicate() {
        var data = CourseQueryDemo.sample();
        Predicate<CourseQueryDemo.Lesson> reviewed =
            CourseQueryDemo.Lesson::reviewed;

        boolean all = data.lessons().stream()
            .allMatch(reviewed);
        boolean existsNot = data.lessons().stream()
            .anyMatch(reviewed.negate());

        assertEquals(all, !existsNot);
        assertEquals(
            CourseQueryDemo.noneBlocked(data),
            !CourseQueryDemo.hasAnyBlocked(data)
        );
    }

    @Test
    void exhaustiveFiveElementMasksRespectQuantifierLaws() {
        for (int mask = 0; mask < (1 << 5); mask++) {
            List<CourseQueryDemo.Lesson> values =
                new ArrayList<>();
            for (int i = 0; i < 5; i++) {
                boolean reviewed = (mask & (1 << i)) != 0;
                values.add(lesson(
                    "L" + i, reviewed, false
                ));
            }

            var data = new CourseQueryDemo.Course(values);
            boolean existsUnreviewed =
                CourseQueryDemo.hasAnyUnreviewed(data);
            boolean allReviewed =
                CourseQueryDemo.allReviewed(data);

            assertEquals(!existsUnreviewed, allReviewed);
            assertEquals(
                allReviewed,
                CourseQueryDemo.firstUnreviewed(data).isEmpty()
            );
            assertEquals(
                allReviewed,
                CourseQueryDemo.readyForRelease(data)
            );
        }
    }

    @Test
    void seededRandomSnapshotsRespectReadinessPolicy() {
        var random = new SplittableRandom(20261207);
        for (int run = 0; run < 200; run++) {
            int size = random.nextInt(0, 25);
            List<CourseQueryDemo.Lesson> source =
                new ArrayList<>();
            for (int i = 0; i < size; i++) {
                source.add(lesson(
                    "R" + i,
                    random.nextBoolean(),
                    random.nextBoolean()
                ));
            }
            var data = new CourseQueryDemo.Course(source);
            var report = CourseQueryDemo.analyze(data);

            boolean expectedReady = !source.isEmpty();
            boolean expectedAnyUnreviewed = false;
            boolean expectedAnyBlocked = false;
            String firstProblem = null;

            for (var item : source) {
                if (!item.reviewed()) {
                    expectedAnyUnreviewed = true;
                    expectedReady = false;
                }
                if (item.blocked()) {
                    expectedAnyBlocked = true;
                    expectedReady = false;
                }
                if (firstProblem == null
                        && (!item.reviewed() || item.blocked())) {
                    firstProblem = item.id();
                }
            }

            assertEquals(expectedReady,
                report.readyForRelease());
            assertEquals(expectedAnyUnreviewed,
                report.anyUnreviewed());
            assertEquals(!expectedAnyBlocked,
                report.noneBlocked());
            assertEquals(Optional.ofNullable(firstProblem),
                report.firstProblemId());
        }
    }
}
~~~

### 23.1. Vì sao không `assertEquals("L01", findAny(...))`?

Với nhiều bài thỏa predicate, `findAny` có thể trả một bài khác do scheduling và cách chia task. Test chỉ được kiểm **tính chất**: phần tử thuộc danh sách và đáp ứng `!reviewed && !blocked`. Nếu API phải ổn định theo thứ tự, code cần dùng `findFirst` trên nguồn có encounter order.

### 23.2. Vì sao test trên collection rỗng quan trọng?

Trong một test rỗng, ta cần thấy đồng thời:

~~~text
allReviewed(empty) -> true
noneBlocked(empty) -> true
readyForRelease(empty) -> false
~~~

Nếu chỉ test khóa học có dữ liệu, rất dễ bỏ sót **vacuous truth** và phát hành nhầm một khóa học chưa có bài nào.

### 23.3. Property theo bit mask

Với 5 bài, có \(2^5=32\) tổ hợp trạng thái `reviewed`. Test duyệt hết các tổ hợp nhỏ và kiểm:

~~~text
allReviewed == !hasAnyUnreviewed
allReviewed == firstUnreviewed.isEmpty()
~~~

với điều kiện danh sách luôn **có 5 bài** và `blocked=false`. Đây là ví dụ **kiểm luật lượng từ trên một miền hữu hạn** và giúp phát hiện lỗi đổi `anyMatch` thành `allMatch`.

### 23.4. Property có reference model độc lập

Test ngẫu nhiên dùng một vòng lặp thường để tính `expectedReady`, `expectedAnyUnreviewed`, `expectedAnyBlocked` và `firstProblem`; không lấy expected từ chính `CourseQueryDemo.analyze`. Vì vậy test không chỉ đối chiếu hai wrapper của cùng một lỗi implementation.

### 23.5. Không biến số lượt callback thành hợp đồng test

Một test có thể dùng `AtomicInteger` để minh họa một lượt duyệt tuần tự dừng sớm, nhưng **không nên** xây logic sản phẩm hay test song song dựa vào số lần predicate được gọi. Trong bài này, các test ưu tiên **giá trị boolean/Optional**, không ưu tiên trace callback.

## 24. Các phép biến đổi tương đương và những chỗ không thể tùy tiện hoán đổi

Một pipeline là một biểu thức có **ngữ nghĩa rõ**, không phải danh sách thao tác muốn đổi thứ tự thế nào cũng được. Có một số phép thay thế an toàn với predicate thuần, nguồn ổn định, nhưng cũng có những cách đổi tạo kết quả khác.

### 24.1. Tồn tại bằng boolean và tồn tại bằng Optional

Với stream **hữu hạn, không có null được chọn** và predicate thuần:

~~~java
boolean existsA = lessons.stream()
    .anyMatch(Lesson::blocked);

boolean existsB = lessons.stream()
    .filter(Lesson::blocked)
    .findAny()
    .isPresent();
~~~

Hai biểu thức tương đương về **giá trị boolean**. Tuy nhiên, `anyMatch` nói đúng ý định và không đòi tạo đối tượng chứa phần tử. `findAny` phù hợp hơn nếu cần cả một phần tử kết quả.

### 24.2. Tìm đầu tiên không giống tối thiểu

~~~java
List<Integer> values = List.of(50, 20, 30);

Optional<Integer> first = values.stream().findFirst();
Optional<Integer> smallest = values.stream().min(Integer::compareTo);
~~~

`first` chứa 50, `smallest` chứa 20. Sắp xếp không phải phép tối ưu vô hại: `.sorted().findFirst()` và `.findFirst()` có thể khác kết quả.

### 24.3. `findFirst` trước/sau `filter` khác nhau

~~~java
List<Integer> values = List.of(3, 4, 6);

Optional<Integer> firstEven = values.stream()
    .filter(n -> n % 2 == 0)
    .findFirst(); // 4

Optional<Integer> unfilteredFirst = values.stream()
    .findFirst(); // 3
~~~

Nếu lấy phần tử đầu tiên **trước** khi lọc, ta có thể bỏ qua phần tử 4 dù nó là phần tử phù hợp đầu tiên.

### 24.4. `limit` đặt trước `filter` thay đổi miền kiểm

~~~java
List<Integer> values = List.of(1, 3, 4, 6);

boolean a = values.stream()
    .limit(2)
    .anyMatch(n -> n % 2 == 0); // false

boolean b = values.stream()
    .filter(n -> n % 2 == 0)
    .limit(2)
    .anyMatch(n -> n == 4); // true
~~~

`limit(2)` trước lọc chỉ xét `[1,3]`. `filter` trước limit có thể lấy hai số chẵn `[4,6]`. **Vị trí thao tác trung gian quyết định tập giá trị mà lượng từ áp dụng.**

### 24.5. Không đánh đồng `distinct` với `anyMatch`

Nếu chỉ cần “có phần tử thỏa p”, việc thêm `.distinct()` thường **không thay kết quả boolean về mặt logic** với nguồn hữu hạn, predicate thuần theo giá trị và equality phù hợp, nhưng có thể thêm chi phí/bộ nhớ và thay thời điểm đánh giá. Nếu predicate dựa vào object identity hoặc quan hệ ngoài equality, cần xét lại. Không thêm `distinct` theo quán tính.

### 24.6. “Tất cả” trên danh sách đã lọc là câu hỏi về miền con

~~~java
boolean everyReviewedLessonIsUnblocked = lessons.stream()
    .filter(Lesson::reviewed)
    .allMatch(l -> !l.blocked());
~~~

Đây là mệnh đề “**mọi bài đã review đều không blocked**”, **không** phải “mọi bài đều đã review và không blocked”. Một danh sách toàn bài chưa review vẫn làm biểu thức trên trả `true` theo chân lý rỗng **sau khi lọc**.

Muốn kiểm tất cả bài đủ điều kiện, dùng:

~~~java
boolean everyLessonReady = lessons.stream()
    .allMatch(l -> l.reviewed() && !l.blocked());
~~~

và thêm `!lessons.isEmpty()` nếu nghiệp vụ yêu cầu có ít nhất một bài.

## 25. Một kết quả logic không thay thế kiểm lỗi đầu vào

Với:

~~~java
boolean allPositive = quantities.stream()
    .allMatch(n -> n > 0);
~~~

ta cần biết `quantities` có thể chứa `null` không. Nếu `n=null`, auto-unboxing khi so với `0` có thể ném `NullPointerException`.

### 25.1. Quy tắc lỗi phải được chọn rõ

~~~text
Input:
  [1, null, 5]

Policy A:
  null là dữ liệu sai
  => Result/validation error

Policy B:
  null biểu diễn thiếu giá trị
  => allMatch(n -> n != null && n > 0) = false

Policy C:
  bỏ qua missing
  => filter(Objects::nonNull).allMatch(n -> n > 0) = true
~~~

Ba policy có **ngữ nghĩa khác nhau** dù cùng dùng Stream. Không dùng `filter(Objects::nonNull)` để che dữ liệu không hợp lệ nếu miền đòi phản hồi lỗi.

### 25.2. Predicate ném exception khác predicate trả false

~~~java
boolean allNumeric = List.of("12", "bad").stream()
    .allMatch(text -> Integer.parseInt(text) > 0);
~~~

Khi gặp `"bad"`, `Integer.parseInt` ném `NumberFormatException`. `allMatch` **không tự bắt exception rồi trả false**. Nếu giá trị ngoài miền là chuyện thường, cần validate/parse an toàn trước và dùng kiểu `Result` hoặc predicate không ném trong miền hợp lệ.

### 25.3. Short-circuit có thể che lỗi ở phần chưa được đánh giá

~~~java
boolean found = List.of("10", "bad").stream()
    .anyMatch(text -> text.equals("10")
        || Integer.parseInt(text) > 0);
~~~

Với stream tuần tự có thứ tự trên ví dụ, kết quả có thể được quyết định ở `"10"` mà không parse `"bad"`. Vì vậy **một `anyMatch` thành công không chứng minh toàn bộ dữ liệu đã được validate**.

Nếu cần xác minh **mọi giá trị đều hợp lệ**, dùng một validation pass đầy đủ theo chính sách riêng; đừng dùng một phép **tồn tại** để ngầm bảo đảm dữ liệu của toàn tập hợp.

### 25.4. Lỗi I/O không phải “không tìm thấy”

Một truy vấn đọc database hoặc file có thể lỗi mạng/đĩa. Đừng biến mọi exception thành `Optional.empty()` hoặc boolean false mà không phân biệt “không có kết quả” với “không thể thực hiện truy vấn”. Trong API nghiệp vụ, một kiểu `Result<Optional<T>,QueryError>` hoặc exception có hợp đồng rõ có thể phù hợp hơn.

## 26. Stream gắn với tài nguyên: dừng sớm vẫn phải đóng nguồn

Các stream từ collection trong bộ nhớ không thường gắn với tài nguyên phải đóng. Nhưng `Files.lines` mở nguồn đọc file:

~~~java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.stream.Stream;

static boolean fileContainsError(Path path)
        throws IOException {
    try (Stream<String> lines = Files.lines(
            path, StandardCharsets.UTF_8)) {
        return lines.anyMatch(
            line -> line.contains("ERROR")
        );
    }
}
~~~

`anyMatch` có thể dừng ngay khi gặp dòng `"ERROR"`; **điều đó không thay nghĩa vụ đóng stream/nguồn file**. `try-with-resources` gọi `close()` khi thoát block, kể cả khi không có phần tử phù hợp hoặc exception xảy ra.

### 26.1. `Files.lines` có thể báo lỗi trong lúc tiêu thụ

Việc mở file có thể ném `IOException`; khi đang duyệt, lỗi đọc I/O có thể được bao trong `UncheckedIOException` theo hợp đồng API. Không coi `false` từ `anyMatch` là bằng chứng file được đọc hoàn toàn nếu đã có lỗi giữa chừng.

### 26.2. Một lần đọc không đồng nghĩa snapshot nhất quán

File bị process khác sửa trong lúc đang stream có thể có hành vi phụ thuộc filesystem/IO API. Với yêu cầu cần snapshot, cần giao thức tạo bản dữ liệu ổn định, transaction hoặc phiên bản file thích hợp; **stream không tự cung cấp isolation**.

### 26.3. Đóng nguồn là tác dụng phụ có quản lý

Trong kiến trúc functional core/imperative shell, việc mở/đóng file thuộc **shell**, còn predicate kiểm nội dung có thể là một hàm thuần. Điều đó giữ phần quyết định dễ test, đồng thời bảo đảm lifecycle của I/O.

## 27. Trường hợp nhiều tiêu chí cần một lượt duyệt

Nếu việc xử lý một danh sách rất lớn cần đồng thời biết “có bài chưa review?”, “có bài blocked?”, và “bài đầu tiên có vấn đề là gì?”, nhiều stream riêng có thể duyệt nguồn nhiều lần.

Một vòng lặp có **biến mutable cục bộ** có thể tạo báo cáo tương đương mà không sửa input:

~~~java
static CourseQueryDemo.ReadinessReport analyzeOnePass(
        CourseQueryDemo.Course course) {
    Objects.requireNonNull(course, "course");
    List<CourseQueryDemo.Lesson> items =
        course.lessons();

    boolean hasLessons = !items.isEmpty();
    boolean anyUnreviewed = false;
    boolean anyBlocked = false;
    String firstProblemId = null;

    for (CourseQueryDemo.Lesson item : items) {
        if (!item.reviewed()) {
            anyUnreviewed = true;
        }
        if (item.blocked()) {
            anyBlocked = true;
        }
        if (firstProblemId == null
                && (!item.reviewed() || item.blocked())) {
            firstProblemId = item.id();
        }
    }

    boolean allReviewed = !anyUnreviewed;
    boolean noneBlocked = !anyBlocked;

    return new CourseQueryDemo.ReadinessReport(
        hasLessons,
        anyUnreviewed,
        allReviewed,
        noneBlocked,
        Optional.ofNullable(firstProblemId),
        hasLessons && allReviewed && noneBlocked
    );
}
~~~

### 27.1. Vì sao vòng lặp không nhất thiết trái tư duy FP?

Biến `anyUnreviewed`, `anyBlocked` và `firstProblemId` được tạo **trong phạm vi lời gọi**, không sửa `course` hoặc global state. Output `ReadinessReport` là giá trị bất biến. Với cùng snapshot, hàm trả cùng kết quả theo value equality: nó có thể là **hàm thuần theo hành vi quan sát được** dù implementation dùng mutation cục bộ.

### 27.2. Vì sao vẫn không mặc định tối ưu hơn?

Vòng lặp trên luôn duyệt toàn bộ list ngay cả khi **tất cả điều kiện đã được quyết định**, trong khi mỗi `*Match` riêng có thể dừng sớm. Cách tốt nhất phụ thuộc số lượng dữ liệu, cost của predicate, số query, khả năng cache và nhu cầu xuất mọi diagnostic. Hãy **đo**, không suy bằng số dòng.

### 27.3. Cần giữ cùng semantics

Vòng lặp ở trên lấy `firstProblemId` theo **encounter order của list**, giống `filter(...).findFirst()`. Nếu đổi sang `HashSet`, kết quả “đầu tiên” có thể mất ý nghĩa. Nếu đổi sang parallel collector, phải định nghĩa cách giữ thứ tự và cách kết hợp partial result.

## 28. Những ngộ nhận thường gặp

| Ngộ nhận | Hiểu đúng |
| --- | --- |
| “`findFirst()` trả trực tiếp T.” | Trả `Optional<T>`. |
| “`findFirst(predicate)` có sẵn trong Stream Java.” | Viết `filter(predicate).findFirst()`. |
| “`findAny()` luôn trả phần tử đầu.” | Không bảo đảm chọn phần tử nào, kể cả sequential. |
| “`findFirst()` trên HashSet luôn có phần tử đầu ổn định.” | HashSet không cam kết encounter order. |
| “`findFirst()` và `min()` tương đương.” | Encounter-first khác comparator-min. |
| “`anyMatch()` tìm ra object để dùng tiếp.” | Trả boolean; muốn object dùng `findFirst/findAny`. |
| “`allMatch` trên tập rỗng trả false.” | Trả true do vacuous truth. |
| “`noneMatch` trên tập rỗng trả false.” | Trả true. |
| “`anyMatch` trên tập rỗng trả true.” | Trả false. |
| “Khóa học rỗng có `allReviewed=true` tức sẵn sàng.” | Cần nonempty requirement độc lập. |
| “`noneMatch(!blocked)` nghĩa là không bài bị blocked.” | Phủ định kép: thật ra mọi bài đều blocked trên miền hữu hạn. |
| “`allMatch(reviewed)` bằng `anyMatch(reviewed)`.” | Tất cả khác tồn tại. |
| “`filter(p).count()>0` luôn tốt hơn `anyMatch(p)`.” | `anyMatch` diễn đạt mục đích và có short-circuit. |
| “`count()` chỉ cần một match sẽ dừng.” | `count()` nhằm đếm tất cả, không bảo đảm dừng ở một match. |
| “`findAny` nhanh hơn `findFirst` trong mọi trường hợp.” | Không có bảo đảm tốc độ; phụ thuộc workload. |
| “Parallel stream chỉ chạy predicate đến khi vừa đủ.” | Task có thể xử lý nhiều phần tử hơn trước khi dừng. |
| “Callback trong `anyMatch` luôn được gọi một lần cho mỗi phần tử.” | Short-circuit có thể bỏ phần tử; song song không bảo đảm số lượt. |
| “Side effect trong `peek` sẽ audit đủ mọi phần tử.” | Short-circuit/lazy có thể bỏ qua. |
| “`Stream` có thể dùng lại sau terminal operation.” | Stream một lượt; tạo pipeline mới. |
| “`Optional.empty()` giống database timeout.” | Missing và query failure là hai outcome khác nhau. |
| “`Optional.get()` tự xử lý vắng mặt.” | Nó ném `NoSuchElementException` khi empty. |
| “`orElse(expensive())` chỉ chạy fallback nếu empty.” | `orElse` đánh giá đối số ngay; dùng `orElseGet`. |
| “`findFirst` có thể trả Optional chứa null.” | Optional không chứa null; gặp null có thể ném NPE. |
| “`filter(Objects::nonNull)` luôn đúng.” | Bỏ qua null có thể che dữ liệu hỏng. |
| “`List.copyOf` deep-copy mọi object.” | Nó không tự deep-copy phần tử mutable. |
| “Một List bất biến là snapshot nguyên tử từ nguồn đang mutate.” | Cần lock/transaction/publish đúng cách. |
| “`Set.contains` luôn O(1).” | Phụ thuộc cấu trúc/hashing/collisions. |
| “`Map.containsValue` nhanh như `containsKey`.” | Tìm value thường phải scan entry. |
| “Cứ dùng parallelStream là nhanh hơn.” | Overhead, contention và order có thể làm chậm. |
| “Stream lazy không thể chạy vô hạn.” | Terminal operation có thể không kết thúc nếu không có witness/bound. |
| “`anyMatch` thành công chứng minh mọi phần tử hợp lệ.” | Nó chỉ chứng minh **ít nhất một** phần tử thỏa. |
| “`Files.lines().anyMatch()` tự động đóng file.” | Phải dùng try-with-resources. |
| “FP không được dùng vòng lặp để tính boolean.” | Mutation cục bộ không rò có thể giữ API thuần. |

### 28.1. Một quy trình review truy vấn

Hãy yêu cầu người viết code trả lời:

> **Đầu ra cần boolean hay phần tử? Tập rỗng có ý nghĩa gì? Nguồn có thứ tự không? Predicate có thể ném lỗi hoặc gây side effect không? Có cần duyệt hết để audit/thu thập lỗi không?**

Chỉ cần trả lời rõ năm câu hỏi ấy, phần lớn lỗi `findAny`/`findFirst` và `anyMatch`/`allMatch`/`noneMatch` sẽ bộc lộ trước khi chạy production.

## 29. Bài tập thực hành có lời giải

Các bài tập dưới đây dùng Java 17. Với đoạn code ngắn, giả sử đã import `java.util.*`, `java.util.stream.*` và `java.util.function.*` phù hợp. Những ví dụ ghi **KHÔNG BIÊN DỊCH** hoặc **KHÔNG NÊN CHẠY** chỉ dùng để phân tích, không chèn nguyên vào chương trình chạy.

### Bài 1 — Tồn tại một số chẵn

Cho `List.of(1,3,4,7)`. Viết câu hỏi “có số chẵn nào không?” mà không tạo list mới.

**Lời giải:**

~~~java
boolean found = List.of(1, 3, 4, 7).stream()
    .anyMatch(n -> n % 2 == 0);
// true
~~~

`anyMatch` chỉ cần một phần tử thỏa. Nó có thể dừng tại 4 trong lượt duyệt tuần tự.

### Bài 2 — Mọi số đều dương

Cho `[1,2,0,4]`, `allMatch(n -> n > 0)` trả gì?

**Lời giải:** `false` vì `0` là phản ví dụ cho “mọi số dương”.

### Bài 3 — Không có số âm

Cho `[-1,3,4]`, `noneMatch(n -> n < 0)` trả gì?

**Lời giải:** `false` vì tồn tại `-1` thỏa predicate `n<0`.

### Bài 4 — Chân lý rỗng I

`List.<Integer>of().stream().allMatch(n -> n > 100)` trả gì?

**Lời giải:** `true` vì trên tập rỗng không có phản ví dụ. Điều đó **không chứng minh** có một số lớn hơn 100.

### Bài 5 — Chân lý rỗng II

`List.<Integer>of().stream().noneMatch(n -> n > 100)` trả gì?

**Lời giải:** `true` vì không có phần tử nào thỏa `n>100`.

### Bài 6 — Chân lý rỗng III

`List.<Integer>of().stream().anyMatch(n -> n > 100)` trả gì?

**Lời giải:** `false` vì không có phần tử làm bằng chứng tồn tại.

### Bài 7 — Khóa học rỗng có sẵn sàng phát hành?

Một khóa học rỗng cho `allReviewed=true`, `noneBlocked=true`. Có được phát hành nếu policy yêu cầu ít nhất một bài không?

**Lời giải:** Không. Phải viết:

~~~java
boolean ready = !lessons.isEmpty()
    && lessons.stream().allMatch(Lesson::reviewed)
    && lessons.stream().noneMatch(Lesson::blocked);
~~~

`allMatch(empty)` đúng về logic, còn **nonempty** là yêu cầu nghiệp vụ riêng.

### Bài 8 — Cần phần tử hay boolean?

Người dùng chỉ hỏi “có bài bị chặn không?”. Nên dùng `.filter(blocked).findFirst()` hay `.anyMatch(blocked)`?

**Lời giải:** `anyMatch(Lesson::blocked)` rõ hơn, vì đầu ra chỉ cần boolean. Dùng `findFirst` nếu còn cần chính bài đầu tiên để hiển thị.

### Bài 9 — Tìm bài đầu tiên chưa review

Danh sách ordered có `L01` đã review, `L02` chưa review, `L03` chưa review. Viết query.

**Lời giải:**

~~~java
Optional<Lesson> first = lessons.stream()
    .filter(l -> !l.reviewed())
    .findFirst();
// chứa L02 theo encounter order.
~~~

### Bài 10 — `findAny` có thể trả L03?

Nếu `L02` và `L03` đều chưa review, gọi:

~~~java
lessons.parallelStream()
    .filter(l -> !l.reviewed())
    .findAny();
~~~

**Lời giải:** Có. `findAny` không cam kết trả phần tử đầu, nên test không được giả định luôn nhận `L02`.

### Bài 11 — `findFirst` trên Set

`Set.of("B","A","C").stream().findFirst()` có bắt buộc là `"B"`?

**Lời giải:** Không. `Set.of` không cam kết encounter order giống list. Nếu cần `"A"` theo từ điển, dùng `.min(String::compareTo)` hoặc `.sorted().findFirst()`.

### Bài 12 — `findFirst` và `min`

`List.of(50,20,30)` cho hai kết quả gì?

~~~java
values.stream().findFirst();
values.stream().min(Integer::compareTo);
~~~

**Lời giải:** `Optional[50]` và `Optional[20]`. First theo vị trí khác minimum theo comparator.

### Bài 13 — `findFirst` cần lọc trước

`List.of(3,4,6).stream().filter(n -> n%2==0).findFirst()` trả gì?

**Lời giải:** `Optional[4]`. Không thể gọi `findFirst(predicate)` trực tiếp trong Stream Java 17.

### Bài 14 — `limit` trước và sau `filter`

Cho `[1,3,4,6]`:

~~~java
boolean a = values.stream()
    .limit(2).anyMatch(n -> n % 2 == 0);
boolean b = values.stream()
    .filter(n -> n % 2 == 0)
    .limit(2).anyMatch(n -> n == 4);
~~~

**Lời giải:** `a=false`, `b=true`. `limit(2)` trước lọc lấy `[1,3]`; sau lọc lấy `[4,6]`.

### Bài 15 — Phép phủ định của tồn tại

Viết `noneMatch(p)` dưới dạng phủ định của `anyMatch(p)`.

**Lời giải:**

~~~java
boolean none = !values.stream().anyMatch(p);
~~~

Với dữ liệu hữu hạn, predicate thuần và cùng snapshot, hai biểu thức tương đương boolean. Trên tập rỗng, cả hai đều true.

### Bài 16 — Phép phủ định của tất cả

`allMatch(p)` bằng biểu thức dùng `anyMatch` nào?

**Lời giải:**

~~~java
boolean all = !values.stream().anyMatch(p.negate());
~~~

Tương đương logic De Morgan: không tồn tại một phần tử **không thỏa** p.

### Bài 17 — Tìm lỗi đầu tiên hay mọi lỗi?

Một form có ba trường sai. Vì sao `.filter(invalid).findFirst()` không đủ để hiển thị cả ba lỗi?

**Lời giải:** `findFirst` chỉ trả **một** phần tử phù hợp và có thể dừng sớm. Dùng `.filter(invalid).toList()` hoặc một validation tích lũy có kiểu nếu cần toàn bộ lỗi.

### Bài 18 — `filter().count()>0`

Viết lại:

~~~java
boolean hasError = rows.stream()
    .filter(Row::invalid)
    .count() > 0;
~~~

**Lời giải:**

~~~java
boolean hasError = rows.stream()
    .anyMatch(Row::invalid);
~~~

Hai cách cùng trả lời tồn tại trên snapshot ổn định, nhưng `anyMatch` có short-circuit và rõ mục tiêu.

### Bài 19 — `allMatch` khác `anyMatch`

Cho kết quả predicate `[true,false]`, ba phép `anyMatch`, `allMatch`, `noneMatch` trả gì?

**Lời giải:** `true`, `false`, `false` theo thứ tự. Có một phần tử thỏa nhưng không phải tất cả và không phải không có phần tử nào thỏa.

### Bài 20 — `noneMatch` với predicate phủ định

`noneMatch(l -> !l.blocked())` có nghĩa là không bài nào blocked không?

**Lời giải:** Không. Nó nghĩa là **không có bài nào không bị blocked**; tương đương `allMatch(Lesson::blocked)` trên cùng miền hữu hạn, kể cả tập rỗng.

### Bài 21 — `Predicate.and`

Một bài đủ để được xét review khi `!reviewed && !blocked`. Viết predicate có tên.

**Lời giải:**

~~~java
Predicate<Lesson> unreviewed = l -> !l.reviewed();
Predicate<Lesson> notBlocked = l -> !l.blocked();
Predicate<Lesson> candidate =
    unreviewed.and(notBlocked);
~~~

`Predicate.and` đánh giá hai điều kiện trên **cùng một `Lesson`**, dùng short-circuit AND.

### Bài 22 — `Optional.empty`

Nếu `findFirst` không tìm thấy, có nên gọi `.get()` không?

**Lời giải:** Không. `.get()` ném `NoSuchElementException` khi empty. Dùng `.map`, `.ifPresent`, `.orElse`, `.orElseGet` hoặc `.orElseThrow` khi hợp đồng thật sự yêu cầu giá trị.

### Bài 23 — `orElse` và `orElseGet`

`optional.orElse(expensiveFallback())` có gọi `expensiveFallback()` khi Optional có giá trị không?

**Lời giải:** Có, vì Java đánh giá đối số của `orElse` trước lời gọi. Dùng `optional.orElseGet(() -> expensiveFallback())` nếu muốn tính fallback **chỉ khi empty**.

### Bài 24 — Null trong stream

`List` có phần tử đầu tiên là null; `.stream().findFirst()` có trả `Optional.ofNullable(null)` không?

**Lời giải:** Không. Khi `findFirst` chọn null, nó có thể ném `NullPointerException`. Nếu policy cho phép bỏ qua null, dùng `.filter(Objects::nonNull).findFirst()`; nếu null là dữ liệu sai, trả validation error.

### Bài 25 — Stream chỉ dùng một lần

~~~java
Stream<Integer> s = List.of(1,2,3).stream();
boolean a = s.anyMatch(n -> n > 1);
boolean b = s.allMatch(n -> n > 0);
~~~

**Lời giải:** Không hợp lệ về lifecycle Stream: terminal operation đầu đã tiêu thụ `s`; Java có thể ném `IllegalStateException` khi dùng lại. Tạo **stream mới từ List** cho phép thử thứ hai.

### Bài 26 — Truy vấn lồng nhau

Viết “có ít nhất một chương chứa một bài blocked?” với `List<Chapter>` và `Chapter.lessons()`.

**Lời giải:**

~~~java
boolean found = chapters.stream()
    .anyMatch(c -> c.lessons().stream()
        .anyMatch(Lesson::blocked));
~~~

Cả tầng ngoài và tầng trong đều biểu diễn **tồn tại**.

### Bài 27 — Mọi chương có bài học

Nếu một `Chapter` rỗng, `chapters.stream().allMatch(c -> c.lessons().stream().allMatch(Lesson::reviewed))` có thể vẫn trả true không?

**Lời giải:** Có. `allMatch` bên trong trên list rỗng trả true. Nếu cần mỗi chương có ít nhất một bài, thêm điều kiện `!c.lessons().isEmpty()` vào predicate của tầng ngoài.

### Bài 28 — `Set.contains` hay Stream?

Muốn kiểm ID `"L09"` có nằm trong `Set<String> ids` không. Chọn API nào?

**Lời giải:** `ids.contains("L09")` trực tiếp. Một lookup trên hash set thường có chi phí kỳ vọng gần \(O(1)\) với hashing tốt; stream scan thường \(O(n)\). Phải xét chi phí xây set/index nếu chỉ dùng một lần.

### Bài 29 — `Map.containsKey` khác `containsValue`

`Map.of("A",10,"B",20).containsKey("A")` và `.containsValue(20)` trả gì?

**Lời giải:** Cả hai `true`, nhưng kiểm **hai miền khác nhau**: key và value. Trong `HashMap`, lookup theo key thường có index hash, theo value thường phải kiểm nhiều entry.

### Bài 30 — `HashSet` có chắc thứ tự first không?

Nếu dữ liệu nguồn là `HashSet<Lesson>`, API “bài đầu tiên theo khóa học” có đáng tin khi gọi `findFirst` không?

**Lời giải:** Không. `HashSet` không cam kết encounter order theo thứ tự khóa học. Cần giữ `List` ordered hoặc đặt comparator/khóa thứ tự rõ.

### Bài 31 — Dữ liệu song song có thể đổi giữa hai truy vấn

Một mutable list bị thread khác thêm phần tử giữa hai lần `.stream()`. `allMatch` và `noneMatch` có chắc thuộc cùng snapshot không?

**Lời giải:** Không. Cần immutable snapshot được tạo từ nguồn nhất quán bằng lock/transaction/cơ chế publish phù hợp. Một `List.copyOf` trên nguồn đang mutate đồng thời không tự bảo đảm atomic snapshot.

### Bài 32 — Side effect trong predicate

Vì sao không đặt `audit(lesson)` trong `anyMatch` khi phải audit **mọi** bài?

**Lời giải:** `anyMatch` có thể dừng tại phần tử đầu thỏa; nhiều bài không được đánh giá, đặc biệt trong parallel stream càng không thể dựa vào số lần callback. Audit phải ở một quá trình effectful có hợp đồng riêng.

### Bài 33 — Stream vô hạn

`Stream.generate(() -> 1).allMatch(n -> n == 1)` có kết thúc không nếu không giới hạn?

**Lời giải:** Không có phản ví dụ trong stream vô hạn toàn số 1, nên thuật toán không thể chứng minh toàn bộ đều thỏa sau hữu hạn bước; terminal operation này **không tự hoàn tất**. Cần `.limit(n)` hoặc một điều kiện dừng thích hợp nếu chỉ yêu cầu kiểm prefix.

### Bài 34 — Truy vấn file phải đóng nguồn

`Files.lines(path).anyMatch(line -> line.contains("ERROR"))` dừng sớm. Có phải không cần `close()` nữa?

**Lời giải:** Không. Stream gắn với file vẫn cần đóng nguồn; dùng `try (Stream<String> lines = Files.lines(path)) { ... }` để quản lý resource kể cả khi dừng sớm.

### Bài 35 — Báo cáo khóa học mẫu

`CourseQueryDemo.sample()` chứa:

~~~text
L01: reviewed=true,  blocked=false
L02: reviewed=false, blocked=false
L03: reviewed=true,  blocked=true
~~~

`allReviewed`, `hasAnyBlocked`, `noneBlocked`, `firstUnreviewed`, `readyForRelease` có kết quả gì?

**Lời giải:**

~~~text
allReviewed       = false
hasAnyBlocked     = true
noneBlocked       = false
firstUnreviewed   = Optional[L02]
readyForRelease   = false
~~~

### Bài 36 — Trường hợp đã review nhưng blocked

Một khóa học có một bài `reviewed=true, blocked=true`. Nó có `allReviewed=true` không? Có sẵn sàng không?

**Lời giải:** `allReviewed=true` vì mọi bài đã review; `noneBlocked=false`; do đó `readyForRelease=false`. Hai flag mô tả **hai khía cạnh độc lập**.

### Bài 37 — Một lượt duyệt hay nhiều stream?

Một báo cáo phải tìm `anyBlocked`, `allReviewed` và `firstProblemId` trên một triệu bài. Có cần luôn dùng ba stream không?

**Lời giải:** Không bắt buộc. Có thể dùng **một vòng lặp với accumulator cục bộ** để tính cả ba và giữ first problem theo order. Nhưng phải đo chi phí, vì mỗi query Stream riêng có thể short-circuit rất sớm; một lượt tổng hợp có thể vẫn duyệt mọi phần tử.

### Bài 38 — Tương đương lượng từ theo De Morgan

Với `p` thuần, không ném, nguồn hữu hạn, chứng minh:

~~~text
noneMatch(p) == allMatch(not p)
~~~

**Lời giải:** `noneMatch(p)` nghĩa là **không tồn tại** phần tử thỏa p; tức **mọi** phần tử đều không thỏa p. Trên tập rỗng cả hai vế là true.

### Bài 39 — Kiểm “đầu tiên” trên query có thứ tự ưu tiên

Ứng viên `[A(priority=2),B(priority=1),C(priority=1)]`. Muốn chọn ưu tiên nhỏ nhất, nếu hòa chọn ID nhỏ nhất, nên dùng `findFirst` trực tiếp hay comparator?

**Lời giải:** Dùng `.min(Comparator.comparingInt(Candidate::priority).thenComparing(Candidate::id))`, nhận B. `findFirst` trực tiếp nhận A vì đó là vị trí đầu, không phải ứng viên có ưu tiên tốt nhất.

### Bài 40 — Thiết kế API truy vấn rõ và thuần

Một method hiện tại duyệt danh sách bài, ghi log trong predicate, gọi DB trong `filter`, dùng `findAny` rồi trả null nếu không có bài. Đề xuất thiết kế thay thế.

**Gợi ý lời giải:**

1. Ở **imperative shell**, đọc dữ liệu qua transaction/snapshot và xác định quyền truy cập.
2. Xây `Course` bất biến, validate các `Lesson`/topics ở boundary.
3. Trong **functional core**, dùng `findFirst` nếu cần bài đầu theo thứ tự hoặc `findAny` nếu bất kỳ; trả `Optional<Lesson>`.
4. Dùng `anyMatch`, `allMatch`, `noneMatch` khi cần boolean, kiểm riêng yêu cầu nonempty.
5. Tách logging/audit I/O khỏi callback; không chạy DB từng phần tử nếu có thể tránh.
6. Dùng `Result<Optional<T>,QueryError>` hoặc outcome khác nếu cần phân biệt “không tìm thấy” với lỗi truy vấn.
7. Test tập rỗng, nhiều matches, thứ tự, dữ liệu lỗi/null, concurrency và resource lifecycle.

Thiết kế tốt không phải là viết ít dòng nhất, mà là trả lời **đúng câu hỏi, đúng kiểu, đúng semantics và đúng ranh giới hiệu ứng**.

## 30. Từ vòng lặp mệnh lệnh sang truy vấn khai báo

Khi đọc code cũ, trước khi thay vòng lặp bằng Stream, hãy xác định **biến kết quả đang đại diện điều gì**.

### 30.1. Một biến `found` thường là phép tồn tại

~~~java
boolean found = false;
for (Lesson lesson : lessons) {
    if (lesson.blocked()) {
        found = true;
        break;
    }
}
~~~

Phiên bản khai báo:

~~~java
boolean found = lessons.stream()
    .anyMatch(Lesson::blocked);
~~~

Điểm chính là **ý nghĩa** của biến `found` được thể hiện ngay bằng `anyMatch`. Không phải mọi đoạn code có `for` đều nên thay — chỉ thay khi pipeline mới giữ đúng semantics và làm code rõ hơn.

### 30.2. Một biến `allValid` thường là phép phổ quát

~~~java
boolean allValid = true;
for (Lesson lesson : lessons) {
    if (!lesson.reviewed()) {
        allValid = false;
        break;
    }
}
~~~

Thay bằng:

~~~java
boolean allValid = lessons.stream()
    .allMatch(Lesson::reviewed);
~~~

**Quan sát quan trọng:** `allValid` bắt đầu bằng `true`. Vì vậy khi `lessons` rỗng, nó giữ `true`, khớp `allMatch` trên stream rỗng. Nếu logic cũ khởi tạo `false` và chỉ đổi khi có bài, có thể code cũ đang **gộp cả yêu cầu nonempty**; cần giữ điều kiện ấy tường minh.

### 30.3. Không gặp phần tử vi phạm là `noneMatch`

~~~java
boolean noBlocked = true;
for (Lesson lesson : lessons) {
    if (lesson.blocked()) {
        noBlocked = false;
        break;
    }
}
~~~

Thay bằng:

~~~java
boolean noBlocked = lessons.stream()
    .noneMatch(Lesson::blocked);
~~~

### 30.4. Tìm object đầu tiên là `filter + findFirst`

~~~java
Lesson first = null;
for (Lesson lesson : lessons) {
    if (!lesson.reviewed()) {
        first = lesson;
        break;
    }
}
~~~

Thay bằng:

~~~java
Optional<Lesson> first = lessons.stream()
    .filter(lesson -> !lesson.reviewed())
    .findFirst();
~~~

API mới biểu diễn **vắng mặt** rõ bằng `Optional`; caller không cần dựa vào null. Nhưng nếu nguồn có thể chứa null hợp lệ, trước khi refactor cần thống nhất policy thay vì âm thầm đổi hợp đồng.

### 30.5. Khi vòng lặp còn phải ghi dữ liệu

~~~java
for (Lesson lesson : lessons) {
    database.save(lesson);
    audit(lesson);
}
~~~

Đây là **một thao tác effectful** theo thứ tự và nghĩa vụ transaction, không phải câu hỏi tồn tại. Không đổi thành:

~~~java
// SAI mục đích, có thể dừng sớm:
// lessons.stream().anyMatch(lesson -> {
//     database.save(lesson);
//     audit(lesson);
//     return true;
// });
~~~

`anyMatch` sẽ được phép dừng khi nhận true đầu tiên. Nếu cần ghi tất cả, xây một tác vụ I/O riêng có xử lý lỗi và commit; phần core chỉ tạo **danh sách thay đổi cần ghi** khi phù hợp.

### 30.6. Các luật để kiểm sau refactor

Với nguồn hữu hạn, không thay đổi trong lúc xử lý, không null ngoài hợp đồng và predicate thuần:

~~~text
Loop "found" with break on p
     == stream.anyMatch(p)

Loop "allValid" initially true,
break on !p
     == stream.allMatch(p)

Loop "none" initially true,
break on p
     == stream.noneMatch(p)

Loop "first" with break on p
     == stream.filter(p).findFirst()
        (với input không có null được chọn)
~~~

**Không tự động áp dụng** các đẳng thức này nếu vòng lặp cũ có logging, mutation, error recovery, thứ tự ưu tiên ẩn hoặc yêu cầu đánh giá **mọi** phần tử. Đó là các phần semantics cần được review riêng.

## 31. Checklist review phép tìm và lượng từ trên tập hợp

### 31.1. Chọn API đúng

1. **Đầu ra cần một phần tử hay chỉ một boolean?**
2. **Nếu cần phần tử, có bắt buộc là phần tử đầu tiên theo order không?**
3. **Nếu chỉ cần tồn tại, đã ưu tiên `anyMatch(p)` chưa?**
4. **Nếu cần mọi phần tử thỏa, đã dùng `allMatch(p)` chưa?**
5. **Nếu cần không ai thỏa điều kiện cấm, đã dùng `noneMatch(p)` chưa?**
6. **Nếu cần tất cả phần tử lỗi, có dùng `filter(...).toList()` thay vì short-circuit không?**
7. **Nếu chỉ kiểm membership bằng equality, đã xem `contains`/index chưa?**
8. **Nếu tìm key Map, đã dùng `containsKey` thay vì quét entries chưa?**
9. **Có nhầm `findFirst` với `min` hoặc `max` theo comparator không?**
10. **Có đang dựa vào `findAny` như một kết quả deterministic không?**

### 31.2. Logic và tập rỗng

11. **Đã kiểm `anyMatch(empty)==false` chưa?**
12. **Đã kiểm `allMatch(empty)==true` chưa?**
13. **Đã kiểm `noneMatch(empty)==true` chưa?**
14. **Miền nghiệp vụ có yêu cầu collection nonempty riêng không?**
15. **Có hiểu `allMatch(p)` là `!anyMatch(!p)` trên cùng snapshot không?**
16. **Có tránh phủ định kép gây nhầm `noneMatch(!p)` không?**
17. **Có phân biệt “mọi phần tử đã lọc” với “mọi phần tử nguồn” không?**
18. **Có test tập chỉ một phần tử và tập có cả true/false không?**
19. **Có test sự khác biệt giữa `anyMatch` và `allMatch` khi một phần tử sai không?**
20. **Có tách `hasItems`, `allValid`, `noneBlocked` trong báo cáo không?**

### 31.3. Thứ tự, Stream và dữ liệu

21. **Nguồn có encounter order được xác định không?**
22. **Có test `findFirst` đúng thứ tự từ List không?**
23. **Có tránh assert một ID cụ thể từ `findAny` song song không?**
24. **Có xác định semantics nếu nguồn là Set/Map không ordered không?**
25. **Có tạo stream mới sau mỗi terminal operation không?**
26. **Có nhận biết `filter`, `map` là intermediate/lazy không?**
27. **Có dùng short-circuit để tránh việc không cần thiết nhưng không giả định số lần callback không?**
28. **Nếu nguồn có thể vô hạn, có điều kiện dừng hoặc giới hạn prefix không?**
29. **Nếu dữ liệu bị mutate đồng thời, có snapshot/transaction/lock đúng không?**
30. **Nếu key/index dùng hash, equality có ổn định theo thời gian không?**

### 31.4. Lỗi, side effects và tài nguyên

31. **Predicate có thể gặp null, parse lỗi, overflow hoặc exception khác không?**
32. **Có phân biệt `Optional.empty()` với lỗi I/O không?**
33. **Có tránh `.get()` vô điều kiện trên Optional không?**
34. **Có dùng `orElseGet` nếu fallback tốn chi phí và chỉ được chạy khi empty không?**
35. **Có tránh audit/DB write trong `peek` hay `*Match` khi phải xử lý mọi phần tử không?**
36. **Có giữ callback non-interfering và stateless khi dùng parallel không?**
37. **Có đóng stream gắn file/socket bằng try-with-resources dù short-circuit không?**
38. **Có đo chi phí một lượt vs nhiều lượt và hiệu năng parallel trước khi tối ưu không?**
39. **Có test property/luật trên dữ liệu hữu hạn và các trường hợp rỗng không?**
40. **Có một hợp đồng rõ về giá trị trả, thứ tự, lỗi, snapshot và ranh giới hiệu ứng không?**

Một checklist tốt phải dẫn tới **test, invariant hoặc ví dụ phản chứng**. Chỉ viết “đã dùng Stream” không phải bằng chứng bài toán được giải đúng.

## 32. Tổng kết: hỏi đúng câu, chọn đúng lượng từ

Ta có ba câu hỏi logic và hai cách tìm phần tử:

~~~text
                Collection<T>
                     |
        +------------+-------------+
        |            |             |
    TÌM PHẦN TỬ    TỒN TẠI        TẤT CẢ / KHÔNG CÓ
        |            |             |
   filter(p)     anyMatch(p)      allMatch(p)
        |            |           noneMatch(p)
   findFirst()     boolean          boolean
   findAny()
        |
    Optional<T>
~~~

Về logic:

\[
\begin{aligned}
anyMatch(p) &\equiv \exists x:\ p(x),\\
allMatch(p) &\equiv \forall x:\ p(x),\\
noneMatch(p) &\equiv \neg\exists x:\ p(x).
\end{aligned}
\]

Với nguồn rỗng:

~~~text
anyMatch -> false
allMatch -> true
noneMatch -> true
findFirst/findAny -> Optional.empty()
~~~

**Chân lý rỗng là chủ đích toán học**, không phải bug của Java. Khi nghiệp vụ yêu cầu ít nhất một phần tử, thêm `!collection.isEmpty()` như một điều kiện rõ ràng. Khi cần một phần tử theo thứ tự, dùng `findFirst` trên nguồn có encounter order; khi **bất kỳ** phần tử nào cũng được, `findAny` có thể phù hợp. Nếu chỉ cần boolean, ưu tiên ba phép `*Match` thay vì lấy `Optional` rồi kiểm có mặt.

Các terminal operations **có thể dừng sớm**, phù hợp với truy vấn tồn tại hoặc tìm phản ví dụ, nhưng **không bảo đảm mọi callback chạy**. Vì vậy, giữ **predicate thuần**, không đặt audit/I/O bắt buộc trong Stream, và không dùng số lần gọi predicate làm metric nghiệp vụ. Với dữ liệu ngoài bộ nhớ, cần quan tâm null, exception, stream một lượt và lifecycle của file/network. Với dữ liệu đồng thời, cần một **snapshot nhất quán** thay vì dựa vào sự an toàn tình cờ của việc duyệt collection mutable.

Case study `CourseQueryDemo` cho thấy cách chuyển một loạt yêu cầu thành các hàm có kiểu rõ:

~~~java
Optional<Lesson> first = firstUnreviewed(course);
boolean anyBlocked = hasAnyBlocked(course);
boolean allReviewed = allReviewed(course);
boolean noBlocked = noneBlocked(course);
boolean ready = readyForRelease(course);
~~~

Trong đó, **`ready` chỉ đúng khi vừa có bài, mọi bài đã review, và không có bài bị chặn**. Tất cả câu hỏi được đặt trên một `Course` bất biến, nên việc suy luận về kết quả dễ dàng hơn và test tái lập được.

**Nguyên tắc thực hành của Functional Programming:** hãy diễn đạt ý định bằng **kiểu đầu ra và lượng từ phù hợp** — `Optional<T>` cho phần tử có thể vắng mặt, `boolean` cho câu hỏi tồn tại/tất cả/không có; giữ điều kiện **thuần, dữ liệu ổn định, logic tập rỗng minh bạch, thứ tự được định nghĩa khi cần**, và đưa tác dụng phụ sang ranh giới quản lý riêng. Nhờ vậy việc tìm phần tử trong tập hợp vừa dễ đọc, vừa đúng logic, vừa thuận lợi cho kiểm thử và tối ưu có căn cứ.
