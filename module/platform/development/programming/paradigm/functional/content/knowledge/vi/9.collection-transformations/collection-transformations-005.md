# Kết hợp hai dãy theo vị trí bằng zip và chính sách khi lệch độ dài

Khi có hai dãy dữ liệu liên quan, một nhu cầu phổ biến là lấy phần tử **cùng vị trí** để tạo ra những cặp: tên và điểm, mã sản phẩm và số lượng, tọa độ x và y, hay nhãn và giá trị cảm biến. Phép biến đổi này thường được gọi là **zip**. Khác với `map` xử lý từng phần tử của một dãy, zip phối hợp **hai dãy cùng lúc**, thông thường theo chỉ số hoặc thứ tự duyệt.

Điểm khó không nằm ở việc viết một vòng `for`. Vấn đề thực sự là **hai dãy không dài bằng nhau thì ứng dụng định làm gì?** Nếu zip dừng ở dãy ngắn hơn, dữ liệu dư biến mất. Nếu bắt buộc độ dài bằng nhau, một dãy không khớp là lỗi đầu vào. Nếu giữ tất cả vị trí, những chỗ không có đối tác phải được biểu diễn rõ bằng một kiểu giá trị thiếu. Mỗi chính sách phù hợp một bài toán và có những hệ quả khác nhau về tính đúng đắn, hiệu năng và cách kiểm thử.

Bài thuộc chương **Biến đổi tập hợp** trong module **FUNCTIONAL_PROGRAMMING**. Theo tư duy lập trình hàm, ta sẽ mô tả zip như một phép biến đổi từ dữ liệu đầu vào sang dữ liệu đầu ra, chọn quy tắc cho trường hợp thiếu dữ liệu một cách **tường minh**, giữ phép kết hợp thuần khi có thể, sử dụng dữ liệu bất biến và suy luận về thứ tự, tác dụng phụ, lazy evaluation cũng như cách các quy tắc zip tham gia vào hàm bậc cao và hợp thành.

**Sau bài học, bạn có thể:**

- Giải thích chính xác zip theo vị trí, phân biệt với cartesian product, map, join theo khóa và merge của dãy đã sắp.
- Viết và đọc các hàm zip trên Java 17 bằng `List`, `Iterator` và `IntStream`.
- Chọn có chủ đích ba chính sách lệch độ dài: **shortest/truncate**, **strict/exact** và **pad/longest**.
- Mô hình hóa trường hợp thiếu bằng `Optional` hoặc sum type thay vì trộn lẫn với giá trị `null` hợp lệ.
- Phân tích bất biến về chỉ số, tính toàn vẹn dữ liệu, các luật biến đổi và các thuộc tính kiểm thử.
- Nhận diện rủi ro từ việc lọc một phía, dãy không ổn định thứ tự, nguồn mutable, hiệu ứng và xử lý đồng thời.
- Biết khi nào cần join theo ID, khi nào nên từ chối dữ liệu không khớp và khi nào zip chỉ là thao tác hiển thị.

> **Thông điệp trọng tâm:** Zip trả lời câu hỏi “**phần tử thứ i ở dãy A ghép với phần tử thứ i ở dãy B như thế nào?**”. Nó **không** trả lời “hai bản ghi này có cùng danh tính hay không?”. Khi độ dài lệch, chính sách phải là một phần của **hợp đồng nghiệp vụ**, không nên là hệ quả ngẫu nhiên của vòng lặp.

## 1. Định nghĩa zip theo vị trí

Cho hai dãy hữu hạn:

\[
A=[a_0,a_1,\ldots,a_{m-1}],
\qquad
B=[b_0,b_1,\ldots,b_{n-1}].
\]

Với chính sách **cắt theo dãy ngắn hơn**, zip cho:

\[
\operatorname{zip}_{shortest}(A,B)
=[(a_i,b_i)\mid 0\le i<\min(m,n)].
\]

Ví dụ:

~~~text
A = ["An", "Bình", "Chi"]
B = [  8.5,   9.0,   7.5]

zip(A,B)
  = [("An",8.5), ("Bình",9.0), ("Chi",7.5)]
~~~

Với hai dãy cùng độ dài, tất cả phần tử đều được ghép đúng một lần. Với dãy khác độ dài:

~~~text
A = ["An", "Bình", "Chi", "Dũng"]
B = [  8.5,   9.0]

zipShortest(A,B)
  = [("An",8.5), ("Bình",9.0)]

"Chi" và "Dũng" không xuất hiện trong đầu ra.
~~~

Chính sách này tự nó không sai. Nó là hợp đồng của nhiều hàm zip trong các thư viện FP. Nhưng nếu `B` là dãy tiền thanh toán, cắt hai mục cuối có thể là lỗi nghiêm trọng do mất dữ liệu âm thầm.

### Điều zip bảo đảm và điều không bảo đảm

- Giữ **thứ tự tương đối** của các cặp theo vị trí.
- Ghép phần tử cùng chỉ số **trong hai dãy đầu vào đang xét**.
- Không tráo vị trí để tìm giá trị “giống nhau” hoặc “gần nhau”.
- Không kiểm tra quan hệ nghiệp vụ giữa `a_i` và `b_i`.
- Không tự xác định lỗi hoặc cách xử lý phần tử dư; đó là lựa chọn API.

## 2. Một cặp là một giá trị dữ liệu

Java không có kiểu tuple hai phần tử tổng quát như một số ngôn ngữ FP, nhưng Java 17 có `record`:

~~~java
record Pair<A, B>(A first, B second) {}
~~~

Ví dụ:

~~~java
Pair<String, Integer> result =
        new Pair<>("An", 8);

System.out.println(result.first());  // An
System.out.println(result.second()); // 8
System.out.println(result); 
// Pair[first=An, second=8]
~~~

`record` giúp cặp có accessors, `equals`, `hashCode` và `toString` theo giá trị của các field. Nếu `A` hoặc `B` là kiểu mutable, record chỉ giữ tham chiếu, **không tự sao chép sâu**.

Trong code domain, đôi khi một record **có tên nghiệp vụ** rõ hơn `Pair`:

~~~java
record StudentScore(String studentId, int score) {}
~~~

Có thể zip ra `Pair<String,Integer>` ở tầng biến đổi, rồi chuyển sang `StudentScore` sau khi kiểm tra tính hợp lệ. Trường hợp kết quả có ý nghĩa miền ổn định, dùng `StudentScore` trực tiếp sẽ dễ đọc hơn ở nhiều nơi.

## 3. Zip khác map, flatMap, cartesian product và join

Các phép biến đổi cùng làm việc trên collection nhưng có ý nghĩa khác:

| Phép | Input | Ý nghĩa | Kích thước thường gặp |
| --- | --- | --- | --- |
| `map(f,A)` | Một dãy | Biến đổi từng phần tử | Bằng `|A|` |
| `filter(p,A)` | Một dãy | Giữ phần tử thỏa điều kiện | Không lớn hơn `|A|` |
| `zipShortest(A,B)` | Hai dãy | Ghép phần tử cùng vị trí | `min(|A|,|B|)` |
| `zipStrict(A,B)` | Hai dãy | Ghép vị trí, đòi hai dãy dài bằng nhau | `|A|` hoặc lỗi |
| `zipLongest(A,B)` | Hai dãy | Ghép mọi vị trí, ghi rõ chỗ thiếu | `max(|A|,|B|)` |
| Cartesian product | Hai dãy | Mọi cặp có thể | `|A| × |B|` |
| Join theo khóa | Hai nguồn bản ghi | Ghép theo ID/khóa | Phụ thuộc khóa, tính trùng và kiểu join |

Ví dụ:

~~~text
A = [1,2]
B = ["x","y","z"]

Zip shortest:
  [(1,"x"), (2,"y")]

Cartesian product:
  [(1,"x"), (1,"y"), (1,"z"),
   (2,"x"), (2,"y"), (2,"z")]

Join theo khóa:
  không thể xác định nếu không có key/rule ghép.
~~~

**Một sai lầm hay gặp:** Tưởng `zip` tự tìm các bản ghi có cùng `customerId`. Nó không làm điều đó. Nếu hai nguồn bị sắp khác nhau, zip sẽ **ghép nhầm người**, dù hai nguồn có cùng số phần tử.

## 4. Chính sách lệch độ dài là quyết định của miền

Hãy ghi rõ lựa chọn trước khi viết code:

| Chính sách | Ý nghĩa | Khi nên dùng | Rủi ro |
| --- | --- | --- | --- |
| **Shortest / truncate** | Dừng ở bên hết trước | UI minh họa, xử lý prefix có chủ đích, hai luồng song song mà chỉ cần phần chung | Dữ liệu dư mất âm thầm |
| **Strict / exact** | Từ chối nếu số phần tử khác nhau | Giá trị tiền tương ứng, input mô hình toán, dữ liệu cần toàn vẹn từng dòng | Cần xử lý lỗi và quy trình sửa dữ liệu |
| **Pad / longest** | Giữ đủ vị trí tới bên dài hơn | So sánh, diff, nhập liệu có phần tử thiếu, thống kê chất lượng dữ liệu | Phải phân biệt “thiếu” với giá trị hợp lệ |
| **Pad với mặc định** | Thay chỗ thiếu bằng giá trị quy định | Bài toán có đơn vị trung lập được định nghĩa rõ | Dễ che lỗi nếu dùng 0, rỗng hoặc chuỗi giả |
| **Join theo khóa** | Không dựa trên vị trí | Nguồn dữ liệu độc lập có ID chung | Cần xử lý ID trùng, không có đối tác, thứ tự |

Chẳng hạn hai cột `productIds` và `quantities` để tạo lệnh mua: nếu lệch độ dài, việc âm thầm bỏ sản phẩm có thể không chấp nhận được; **strict** thường phù hợp hơn. Ngược lại, một công cụ so sánh hai bản log theo từng dòng có thể muốn **pad** để hiển thị các dòng chỉ tồn tại ở một bên.

Không có “chính sách zip đúng cho mọi hoàn cảnh”. API nên đặt tên hoặc tham số lựa chọn rõ, thay vì che lựa chọn này phía sau tên `zip` không mô tả.

## 5. Zip shortest bằng vòng lặp Java 17

Một implementation tường minh:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

record Pair<A, B>(A first, B second) {}

static <A, B> List<Pair<A, B>> zipShortest(
        List<? extends A> left,
        List<? extends B> right
) {
    Objects.requireNonNull(left, "left");
    Objects.requireNonNull(right, "right");

    int count = Math.min(left.size(), right.size());
    List<Pair<A, B>> pairs = new ArrayList<>(count);

    for (int i = 0; i < count; i++) {
        pairs.add(new Pair<>(
                left.get(i),
                right.get(i)
        ));
    }

    return List.copyOf(pairs);
}
~~~

Ví dụ:

~~~java
List<String> names = List.of("An", "Bình", "Chi");
List<Integer> scores = List.of(8, 9);

System.out.println(zipShortest(names, scores));
// [Pair[first=An, second=8],
//  Pair[first=Bình, second=9]]
~~~

Hàm trả List **không sửa cấu trúc được** qua API `List.copyOf`. Tuy nhiên, `Pair` và List chỉ chứa tham chiếu tới phần tử `A/B`; nếu phần tử là object mutable, caller vẫn có thể sửa object qua alias khác.

Một điểm cần cân nhắc: `left.get(i)` và `right.get(i)` thường có chi phí O(1) trên `ArrayList`, nhưng có thể O(i) trên một số List kiểu linked-list. Lặp bằng index trên cấu trúc không có random access có thể trở thành O(n²). Ở phần sau ta sẽ dùng `Iterator` để xử lý tuyến tính theo số phần tử duyệt.

## 6. Bất biến của vòng zip shortest

Đặt `k = min(left.size(),right.size())`. Bất biến ở **đầu vòng lặp thứ i**:

\[
0\le i\le k
\]

và:

\[
pairs=[(left[0],right[0]),\ldots,
       (left[i-1],right[i-1])].
\]

Ba bước chứng minh:

1. **Khởi tạo:** `i=0`, `pairs=[]`, đúng với prefix rỗng.
2. **Duy trì:** Khi `i<k`, thêm đúng `(left[i],right[i])`. Danh sách kết quả bây giờ khớp prefix độ dài `i+1`.
3. **Kết thúc:** Khi `i=k`, kết quả chứa đúng k cặp cùng vị trí; không có phần tử nào ở index lớn hơn `k-1` được xem xét.

Độ đo dừng là `k-i`, giảm một sau mỗi bước. Đây là lập luận đúng **khi nguồn không đổi thứ tự, nội dung và kích thước trong lúc duyệt**. Nếu hai collection mutable bị thread khác sửa đồng thời, bất biến viết theo dãy đầu vào ban đầu không còn được bảo đảm.

**Đặc tả hậu điều kiện:**

\[
|\operatorname{zipShortest}(A,B)|=\min(|A|,|B|)
\]

và:

\[
\forall i<\min(|A|,|B|),\
\operatorname{zipShortest}(A,B)[i]=(A[i],B[i]).
\]

Đây là hai property quan trọng để xây test.

## 7. Zip strict: từ chối thay vì làm mất dữ liệu

Bản strict buộc đầu vào có **số phần tử bằng nhau**. Nếu không, nó báo lỗi trước khi tạo danh sách cặp:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

static <A, B> List<Pair<A, B>> zipStrict(
        List<? extends A> left,
        List<? extends B> right
) {
    Objects.requireNonNull(left, "left");
    Objects.requireNonNull(right, "right");

    if (left.size() != right.size()) {
        throw new IllegalArgumentException(
                "Độ dài không khớp: left="
                        + left.size()
                        + ", right=" + right.size()
        );
    }

    List<Pair<A, B>> result =
            new ArrayList<>(left.size());

    for (int i = 0; i < left.size(); i++) {
        result.add(new Pair<>(left.get(i), right.get(i)));
    }

    return List.copyOf(result);
}
~~~

~~~java
List<String> products = List.of("A", "B", "C");
List<Integer> quantities = List.of(2, 3);

try {
    zipStrict(products, quantities);
    throw new AssertionError(
            "Phải từ chối độ dài không bằng nhau");
} catch (IllegalArgumentException expected) {
    System.out.println(expected.getMessage());
}
~~~

`zipStrict` tránh “thành công một phần” không báo lỗi. Nhưng **hai dãy cùng độ dài vẫn có thể lệch vị trí**; strict chỉ kiểm tra độ dài, không chứng minh tính tương ứng về danh tính.

### Hợp đồng lỗi ở đâu?

Có hai cách phổ biến:

- Dùng exception khi độ dài không khớp là **vi phạm tiền điều kiện** hoặc lỗi lập trình.
- Trả `Result<List<Pair<A,B>>,LengthMismatch>` khi dữ liệu từ người dùng/file/nguồn ngoài có thể lệch độ dài như một **thất bại dự kiến**.

Không nên bắt mọi exception rồi “fallback” sang shortest, vì hành vi ấy âm thầm biến lỗi toàn vẹn thành mất dữ liệu.

## 8. Zip longest: giữ mọi vị trí và biểu diễn phần thiếu

Dạng *longest* trả `max(m,n)` cặp; chỗ không có phần tử được đánh dấu:

~~~text
A = ["An", "Bình", "Chi"]
B = [8, 9]

zipLongest(A,B):

  (Present("An"),   Present(8))
  (Present("Bình"), Present(9))
  (Present("Chi"),  Missing)
~~~

Trong Java, nếu **các phần tử thật không được null**, `Optional<T>` có thể biểu diễn có/mất:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Optional;

static <A, B>
List<Pair<Optional<A>, Optional<B>>> zipLongest(
        List<? extends A> left,
        List<? extends B> right
) {
    int count = Math.max(left.size(), right.size());

    List<Pair<Optional<A>, Optional<B>>> result =
            new ArrayList<>(count);

    for (int i = 0; i < count; i++) {
        Optional<A> a = i < left.size()
                ? Optional.of(left.get(i))
                : Optional.empty();

        Optional<B> b = i < right.size()
                ? Optional.of(right.get(i))
                : Optional.empty();

        result.add(new Pair<>(a, b));
    }

    return List.copyOf(result);
}
~~~

Lưu ý: helper trên cần `left`, `right` không null và các **phần tử hiện hữu** không null; `Optional.of` sẽ từ chối null nếu có. Phần thực hành hoàn chỉnh sẽ có kiểm tra/snapshot nhất quán hơn.

### Vì sao không chỉ pad bằng null?

Nếu cả “không có phần tử tại vị trí i” và “có phần tử tại i, nhưng giá trị là null” đều được viết thành `null`, ta mất thông tin quan trọng. `Optional.empty()` thể hiện chỗ thiếu chỉ khi hợp đồng quy định dữ liệu thật không null. Nếu null là **giá trị hợp lệ của phần tử**, cần một kiểu như `Present<T>` / `Missing` tách bạch hai trường hợp, thay vì dùng `Optional.ofNullable` làm chúng trở nên giống nhau.

## 9. So sánh kết quả ba chính sách trên cùng input

Xét:

~~~text
left  = [L0, L1, L2]
right = [R0]

shortest:
  [(L0,R0)]

strict:
  ERROR: length 3 != 1

longest:
  [(Some(L0),Some(R0)),
   (Some(L1),None),
   (Some(L2),None)]
~~~

Một bảng kiểm nhanh:

| Input | Shortest | Strict | Longest |
| --- | --- | --- | --- |
| `[]` và `[]` | `[]` | `[]` | `[]` |
| `[A]` và `[1]` | `[(A,1)]` | `[(A,1)]` | `[(Some(A),Some(1))]` |
| `[A,B]` và `[1]` | `[(A,1)]` | Lỗi | Thêm `(Some(B),None)` |
| `[]` và `[1,2]` | `[]` | Lỗi | Hai cặp `(None,Some(...))` |
| `[A]` và `[]` | `[]` | Lỗi | `(Some(A),None)` |
| `[A,B]` và `[1,2,3]` | Hai cặp | Lỗi | Ba cặp, vế trái thiếu tại index 2 |

Khi cả hai dãy rỗng, cả ba chính sách cho một dãy rỗng, không có lý do tự ném lỗi chỉ vì không có dữ liệu — trừ khi bài toán nghiệp vụ yêu cầu **danh sách phải không rỗng**, đó là một validation riêng.

## 10. Pad bằng giá trị mặc định: chỉ dùng khi có ý nghĩa miền

Một lựa chọn khác là gán giá trị mặc định cho chỗ thiếu:

~~~text
sales    = [10, 20, 30]
returns  = [ 1,  2]
defaults = 0 for missing returns

combined = [(10,1), (20,2), (30,0)]
~~~

Cách này có thể hợp lý nếu nguồn returns **định nghĩa rõ** “không có bản ghi tại vị trí ấy nghĩa là 0 lần hoàn trả”. Nhưng nếu thiếu vì hệ thống chưa nhập dữ liệu, dùng 0 sẽ biến “chưa biết” thành “đã biết bằng không”.

Một API chung có thể nhận hai giá trị pad:

~~~java
static <A, B> List<Pair<A, B>> zipWithDefaults(
        List<? extends A> left,
        List<? extends B> right,
        A leftDefault,
        B rightDefault
) {
    int count = Math.max(left.size(), right.size());

    List<Pair<A, B>> result =
            new java.util.ArrayList<>(count);

    for (int i = 0; i < count; i++) {
        A a = i < left.size()
                ? left.get(i)
                : leftDefault;
        B b = i < right.size()
                ? right.get(i)
                : rightDefault;
        result.add(new Pair<>(a, b));
    }

    return List.copyOf(result);
}
~~~

**Thận trọng:** API này trộn giá trị thực và giá trị điền nên **không còn phân biệt được** cái nào do nguồn cung cấp. Với dữ liệu có ý nghĩa pháp lý/tài chính, nên giữ `Optional` hoặc sum type trong pipeline, chỉ chuyển thành default tại điểm nơi quy tắc nghiệp vụ đã xác nhận.

## 11. Zip có hàm kết hợp: zipWith

Nếu mục tiêu không phải lưu một `Pair` mà là tạo kết quả mới từ hai phần tử cùng vị trí, ta có thể nhận thêm một hàm bậc cao `BiFunction`:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.function.BiFunction;

static <A, B, R> List<R> zipWithShortest(
        List<? extends A> left,
        List<? extends B> right,
        BiFunction<? super A, ? super B, ? extends R> combine
) {
    Objects.requireNonNull(left, "left");
    Objects.requireNonNull(right, "right");
    Objects.requireNonNull(combine, "combine");

    int count = Math.min(left.size(), right.size());
    List<R> result = new ArrayList<>(count);

    for (int i = 0; i < count; i++) {
        R value = combine.apply(left.get(i), right.get(i));
        result.add(Objects.requireNonNull(value));
    }

    return List.copyOf(result);
}
~~~

Ví dụ cộng hai dãy theo vị trí:

~~~java
List<Integer> a = List.of(1, 2, 3);
List<Integer> b = List.of(10, 20, 30);

List<Integer> totals =
        zipWithShortest(a, b, Integer::sum);

System.out.println(totals); // [11, 22, 33]
~~~

Ví dụ đổi sang một kiểu có nghĩa:

~~~java
record Score(String studentId, int value) {}

List<Score> scores = zipWithShortest(
        List.of("S-01", "S-02"),
        List.of(8, 9),
        Score::new
);
~~~

Ở đây **hàm kết hợp được truyền như dữ liệu**, đúng tinh thần hàm bậc cao: thuật toán duyệt vị trí không cần biết ý nghĩa của từng cặp.

**Hợp đồng về null:** phiên bản trên từ chối kết quả `null` bằng `Objects.requireNonNull` rồi dùng `List.copyOf`. Nếu domain cho phép kết quả null, hãy chọn một kiểu biểu diễn rõ hơn (ví dụ `Optional<R>`, một sum type, hoặc một List mutable với hợp đồng riêng), thay vì ngầm cho phép rồi khiến một bước downstream thất bại.

### Tác dụng phụ của combine

Nếu `combine` là hàm thuần, cùng hai dãy ổn định cho cùng kết quả. Nếu `combine` ghi log, tăng counter, gửi request hoặc sửa `left/right`, hành vi còn phụ thuộc **thứ tự gọi, trạng thái và lỗi**. Không nên gọi `zipWith` là pure chỉ vì nó nhận `BiFunction`.

## 12. Zip bằng Iterator: phù hợp List không có random access

`List.get(i)` không phải lúc nào cũng O(1). Dùng `Iterator` tránh việc truy cập lại từng vị trí trên `LinkedList`:

~~~java
import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;
import java.util.Objects;

static <A, B> List<Pair<A, B>> zipWithIterators(
        List<? extends A> left,
        List<? extends B> right
) {
    Objects.requireNonNull(left);
    Objects.requireNonNull(right);

    Iterator<? extends A> a = left.iterator();
    Iterator<? extends B> b = right.iterator();
    List<Pair<A, B>> result = new ArrayList<>();

    while (a.hasNext() && b.hasNext()) {
        result.add(new Pair<>(a.next(), b.next()));
    }

    return List.copyOf(result);
}
~~~

Ưu điểm:

- Chỉ đọc phần tử cần thiết theo thứ tự iterator.
- Không yêu cầu random access.
- Có thể dùng logic tương tự cho một `Iterable<A>` không biết kích thước từ trước.
- Giữ semantics **shortest** một cách tự nhiên: kết thúc khi **một trong hai iterator hết**.

Giả sử mỗi lần `next()` tốn O(1) và `hasNext()` cũng rẻ, phần zip hết `k=min(m,n)` phần tử tốn O(k) thời gian, cộng O(k) bộ nhớ kết quả. Với `LinkedList` hoặc nguồn duyệt tuyến tính, đây là cách thường dễ suy luận chi phí hơn vòng lặp `get(i)`.

**Điểm đánh đổi:** Iterator không tạo snapshot. Nếu một collection mutable bị sửa trong quá trình duyệt, hành vi có thể không ổn định hoặc ném `ConcurrentModificationException`; một số iterator yếu nhất quán còn có semantics khác. Không dựa vào fail-fast exception làm cơ chế đồng bộ.

### Nếu cần strict với Iterator không biết kích thước?

Với hai nguồn không biết `size()`, có thể duyệt song song tới khi một bên hết, rồi **xác nhận bên kia cũng hết**. Nếu không, báo lỗi. Nhưng đến lúc phát hiện mismatch, một phần nguồn có thể đã bị tiêu thụ và không thể “trả lại” dữ liệu. Với nguồn có side effects, việc kiểm tra strict cũng có thể gây hiệu ứng.

Do đó, khi đòi **all-or-nothing và không được tiêu thụ nguồn trước khi validate**, nên có dữ liệu đã được buffer/snapshot hoặc một giao thức nguồn có transaction/peek/rollback, thay vì tưởng mọi Iterator có thể duyệt thử miễn phí.

## 13. Zip List với IntStream.range

Java 17 không có sẵn phương thức `Stream.zip` trong `java.util.stream.Stream`. Với hai List hỗ trợ truy cập ngẫu nhiên, ta có thể dùng `IntStream.range` để tạo chỉ số:

~~~java
import java.util.List;
import java.util.stream.IntStream;

static <A, B> List<Pair<A, B>> zipViaRange(
        List<? extends A> left,
        List<? extends B> right
) {
    int bound = Math.min(left.size(), right.size());

    return IntStream.range(0, bound)
            .mapToObj(i -> new Pair<>(
                    left.get(i), right.get(i)))
            .toList();
}
~~~

Ưu điểm là làm lộ trực tiếp định nghĩa theo index:

\[
i=0,1,\ldots,\min(m,n)-1.
\]

`toList()` của Stream API Java 16+ trả List **unmodifiable**, nhưng không bảo đảm deep immutability của phần tử. `IntStream.range` chỉ tạo các index khi pipeline được tiêu thụ; toàn bộ phép biến đổi hoàn tất khi terminal operation `toList()` chạy.

**Cảnh báo hiệu năng:** Với `LinkedList`, `get(i)` có thể quét qua nhiều node, khiến cách này tệ hơn iterator. Nếu đầu vào có `ArrayList`/List random access thì thường hợp lý; không chọn chỉ vì cú pháp Stream trông “functional”.

**Cảnh báo nguồn mutable:** Lambda trên các index đọc nội dung lúc pipeline được duyệt. Nếu List bị sửa đồng thời, kết quả không có snapshot atomicity. Chỉ số `bound` được lấy trước, nhưng kích thước và giá trị trong List có thể đổi về sau.

## 14. Java Stream là nguồn dùng một lần: không giả định zip tự có

Với `Stream<T>` thuần túy, Java 17 **không cung cấp trực tiếp `stream1.zip(stream2)`**. Việc tự tạo một `Stream<Pair<A,B>>` từ hai iterator nghe đơn giản, nhưng phải xử lý nhiều điều:

- **Consumption:** một Stream chỉ được tiêu thụ tối đa một pipeline/terminal operation.
- **Laziness:** `hasNext`/`next` được gọi khi nào, có thể có side effect không?
- **Length policy:** shortest tự dừng; strict có thể phát hiện mismatch **muộn**, sau khi đã tiêu thụ dữ liệu.
- **Resource ownership:** hai Stream có cần `close()` không? Ai đóng và lúc nào?
- **Parallelism:** hai Spliterator có thể split độc lập, khiến vị trí tương ứng không còn được ghép đúng nếu xử lý tùy tiện.
- **Ordering:** hai nguồn có thực sự có encounter order hay không?
- **Short-circuit:** nếu downstream chỉ lấy 10 cặp, không nên buộc đọc trước toàn bộ hai nguồn khi hợp đồng không yêu cầu.

Một cách minh họa an toàn khi xử lý **hai nguồn hữu hạn có kích thước nhỏ** là materialize thành List **một lần**, rồi zip hai List đó:

~~~java
import java.util.List;
import java.util.stream.Stream;

Stream<String> namesStream =
        Stream.of("An", "Bình", "Chi");

Stream<Integer> gradesStream =
        Stream.of(8, 9, 10);

List<String> names = namesStream.toList();
List<Integer> grades = gradesStream.toList();

List<Pair<String, Integer>> result =
        zipStrict(names, grades);
~~~

Đây là **eager materialization**, không phải zip lười. Nó tốn bộ nhớ cho cả hai dãy, và `toList()` không tự đóng nguồn I/O như `Files.lines` nếu không có giao thức đóng phù hợp.

Với file/DB/network stream, cần xử lý tài nguyên tại biên bằng `try-with-resources`, rồi xác định rõ có nên giữ tất cả dữ liệu trong bộ nhớ hay phải dùng một zip-lazy có triển khai và lifecycle được kiểm chứng.

## 15. Lazy zip trên Iterable: cần nêu rõ chính sách nguồn

Một phiên bản lazy cơ bản có thể trả `Iterable<Pair<A,B>>`, trong đó iterator được tạo khi bắt đầu duyệt:

~~~java
import java.util.Iterator;
import java.util.NoSuchElementException;
import java.util.Objects;

static <A, B> Iterable<Pair<A, B>> lazyZipShortest(
        Iterable<? extends A> left,
        Iterable<? extends B> right
) {
    Objects.requireNonNull(left);
    Objects.requireNonNull(right);

    return () -> new Iterator<Pair<A, B>>() {
        final Iterator<? extends A> a = left.iterator();
        final Iterator<? extends B> b = right.iterator();

        @Override
        public boolean hasNext() {
            return a.hasNext() && b.hasNext();
        }

        @Override
        public Pair<A, B> next() {
            if (!hasNext()) {
                throw new NoSuchElementException();
            }
            return new Pair<>(a.next(), b.next());
        }
    };
}
~~~

Ví dụ:

~~~java
Iterable<Pair<String, Integer>> zipped =
        lazyZipShortest(
                List.of("A", "B", "C"),
                List.of(1, 2)
        );

for (Pair<String, Integer> pair : zipped) {
    System.out.println(pair);
}
// (A,1) và (B,2) theo cách hiển thị của record.
~~~

**Các giới hạn phải hiểu:**

- Hàm `lazyZipShortest` không tạo snapshot, nên dữ liệu mutable thay đổi **trước khi duyệt** có thể ảnh hưởng kết quả.
- Mỗi lần gọi `iterator()` tạo hai iterator mới. Với một `Iterable` thực sự tái duyệt được thì hợp lý; với nguồn one-shot, có thể không hợp lệ.
- `hasNext` được gọi trên hai bên theo thứ tự `left` rồi `right`; với iterator có side effects, việc hỏi trạng thái cũng có thể ảnh hưởng hành vi.
- Iterator ở đây **không sở hữu hợp đồng close resource**. Nó thích hợp để minh họa trên List và nguồn không yêu cầu close, không phải thư viện stream-I/O production.
- Nếu nguồn có `Iterator.next()` ném exception ở bên thứ hai sau khi bên thứ nhất đã tiêu thụ một phần tử, không có rollback; zip lazy không tự bảo đảm tính nguyên tử của một cặp đọc.
- Không đồng nghĩa với `Spliterator` song song đúng nghĩa; phép zip theo vị trí cần chiến lược phân chia tương thích nếu muốn parallel.

Khi cần production-grade lazy zip, nên dùng một thư viện có **hợp đồng iteration/stream/resource rõ ràng** hoặc xây abstraction được kiểm thử cho chính loại nguồn đó.

## 16. Strict result thay vì exception: mô hình hóa LengthMismatch

Khi độ dài lệch là trường hợp nghiệp vụ dự kiến, một ADT mô tả đúng **thành công hoặc không khớp**:

~~~java
sealed interface StrictZipResult<A, B>
        permits ZipMatched, ZipLengthMismatch {}

record ZipMatched<A, B>(
        List<Pair<A, B>> pairs
) implements StrictZipResult<A, B> {
    ZipMatched {
        pairs = List.copyOf(pairs);
    }
}

record ZipLengthMismatch<A, B>(
        int leftSize,
        int rightSize
) implements StrictZipResult<A, B> {
    ZipLengthMismatch {
        if (leftSize < 0 || rightSize < 0
                || leftSize == rightSize) {
            throw new IllegalArgumentException(
                    "Không phải độ dài lệch hợp lệ");
        }
    }
}
~~~

Một hàm trả kết quả có kiểu:

~~~java
static <A, B> StrictZipResult<A, B> zipStrictResult(
        List<? extends A> left,
        List<? extends B> right
) {
    if (left.size() != right.size()) {
        return new ZipLengthMismatch<>(
                left.size(), right.size()
        );
    }
    return new ZipMatched<>(zipStrict(left, right));
}
~~~

Bây giờ caller **phải xem nhánh kết quả** khi muốn lấy danh sách cặp:

~~~java
StrictZipResult<String, Integer> outcome =
        zipStrictResult(
                List.of("A", "B"),
                List.of(10)
        );

if (outcome instanceof ZipMatched<?, ?> success) {
    System.out.println(success.pairs());
} else if (outcome instanceof ZipLengthMismatch<?, ?> mismatch) {
    System.out.println(
            "Lệch: " + mismatch.leftSize()
                    + " / " + mismatch.rightSize());
}
~~~

Trong một API thực tế, nên chọn kiểu Result/Validation thống nhất với hệ thống thay vì định nghĩa lại ADT ở từng utility. Ví dụ trên tập trung vào **hình dạng lỗi**: độ dài bên trái/phải là dữ kiện, không phải chỉ một `message` bất biến khó phân tích.

### Nguyên tắc thiết kế kết quả

- **Thành công** chứa đúng danh sách đã zip, không chứa một lỗi giả.
- **Thất bại** có thông tin thực tế về hai độ dài.
- Caller không phải dùng `null` để biểu diễn cả hai nhánh.
- Nếu nguồn có thể bị sửa đồng thời, `size()` ở nhiều thời điểm có thể khác nhau; hàm này vẫn cần snapshot/giao thức đồng bộ để đưa ra kết luận nhất quán.

## 17. Zip theo vị trí đòi thứ tự có ý nghĩa

Hai List có độ dài bằng nhau **chưa chắc** ghép đúng logic nghiệp vụ:

~~~text
orders:
  [Order(id=A), Order(id=B), Order(id=C)]

payments:
  [Payment(orderId=B), Payment(orderId=C), Payment(orderId=A)]
~~~

`zipStrict` sẽ tạo:

~~~text
A <-> B
B <-> C
C <-> A
~~~

Tất cả đều đúng **về chỉ số**, nhưng sai **về danh tính đơn hàng**.

Để zip hợp lệ theo vị trí, thường cần các tiền điều kiện:

1. Hai dãy được sinh từ cùng một trục index hoặc một quá trình tạo có bảo đảm tương ứng.
2. Thứ tự encounter order của cả hai dãy được xác định và ổn định.
3. Không có thao tác lọc/chèn/xóa **một phía** làm dịch vị trí.
4. Nếu nguồn có version, cả hai cùng thuộc snapshot/revision phù hợp.
5. Nếu có khóa ID, quan hệ đúng của vị trí được xác nhận hoặc dùng join theo khóa thay thế.

**Zip không tự sắp xếp hay kiểm tra ID.** Nếu hai nguồn độc lập có khóa chung, phải join theo khóa bằng `Map`/database join hoặc căn chỉnh dữ liệu trước khi zip.

## 18. Lọc một bên trước zip sẽ làm lệch cặp

Giả sử:

~~~text
names  = ["An", "Bình", "Chi"]
scores = [8, 5, 9]
~~~

Nếu muốn bỏ những học sinh có điểm dưới 6, việc chỉ lọc điểm trước zip là sai:

~~~java
List<Integer> passingScores = List.of(8, 5, 9)
        .stream()
        .filter(score -> score >= 6)
        .toList();

// [8,9] — nếu zip với names gốc,
// "Bình" sẽ bị ghép với điểm 9 của "Chi".
~~~

Đúng là zip **trước**, rồi lọc trên **cặp**:

~~~java
List<Pair<String, Integer>> passing =
        zipStrict(
                List.of("An", "Bình", "Chi"),
                List.of(8, 5, 9)
        ).stream()
        .filter(pair -> pair.second() >= 6)
        .toList();

// [Pair[first=An, second=8],
//  Pair[first=Chi, second=9]]
~~~

Sự khác biệt:

\[
\operatorname{filter}(p,\operatorname{zip}(A,B))
\]

**không nói chung tương đương** với:

\[
\operatorname{zip}(A,\operatorname{filter}(p,B)).
\]

Lý do là phép lọc trên một phía thay đổi **vị trí của phần tử còn lại**, còn lọc sau zip giữ sự gắn kết của hai giá trị cùng cặp. Với một điều kiện cần dựa vào cả tên và điểm, cách lọc trên Pair còn là lựa chọn tự nhiên hơn.

## 19. Sắp xếp một bên trước zip cũng làm đổi ý nghĩa

Một lỗi tương tự:

~~~java
List<String> names =
        List.of("Chi", "An", "Bình");

List<Integer> scores =
        List.of(9, 8, 7);

List<String> sortedNames = names.stream()
        .sorted()
        .toList();
~~~

`sortedNames` thành `["An","Bình","Chi"]`, nhưng `scores` vẫn ở thứ tự cũ. Zip lại với `scores` sẽ ghép sai người.

Nếu cần sắp xếp theo tên, hãy:

1. Tạo cặp hoặc record domain trước (sau khi xác nhận alignment).
2. Sắp xếp **cả record/cặp như một đơn vị**.

~~~java
List<Pair<String, Integer>> pairs =
        zipStrict(names, scores);

List<Pair<String, Integer>> sortedPairs =
        pairs.stream()
                .sorted(java.util.Comparator.comparing(
                        Pair<String, Integer>::first))
                .toList();
~~~

Bất biến giữ nguyên: sau sort, mỗi điểm **vẫn đi cùng đúng người**. Ta thay đổi **thứ tự các cặp**, không thay quan hệ giữa phần tử của một cặp.

### Nguồn Map không cung cấp thứ tự đáng tin

Nếu tạo hai List bằng cách duyệt **hai `HashMap` độc lập**, không có bảo đảm iteration order của hai Map sẽ tương ứng. Đừng dựa vào việc cùng số entry hay trông có vẻ cùng thứ tự trong test.

Giải pháp: duyệt theo một danh sách khóa đã xác định, hoặc join theo khóa. Nếu thứ tự chính là dữ kiện nghiệp vụ, biểu diễn nó như một List có hợp đồng thay vì phỏng đoán từ HashMap.

## 20. Zip không thay join theo ID

Nếu hai dãy chứa bản ghi có khóa:

~~~java
record Order(String id, long amountCents) {}
record Payment(String orderId, String reference) {}
~~~

Một cách đúng là xây lookup từ khóa thay vì ghép index:

~~~java
import java.util.Map;
import java.util.function.Function;
import java.util.stream.Collectors;

Map<String, Payment> paymentByOrderId =
        payments.stream().collect(
                Collectors.toMap(
                        Payment::orderId,
                        Function.identity()
                )
        );

List<Pair<Order, Payment>> matched =
        orders.stream()
                .filter(order ->
                        paymentByOrderId.containsKey(order.id()))
                .map(order -> new Pair<>(
                        order, paymentByOrderId.get(order.id())))
                .toList();
~~~

Code ví dụ này giả định **mỗi orderId xuất hiện tối đa một lần** trong payments; nếu trùng khóa, `Collectors.toMap` không có merge function sẽ ném exception. Đây là một hợp đồng hữu ích khi duplicate payment không hợp lệ; nhưng production cần chính sách rõ cho bản ghi không có đối tác, trùng ID, xác thực nguồn và trạng thái thanh toán.

**Khác biệt ngữ nghĩa cốt lõi:** Zip trả `Pair(A[i],B[i])`. Join trả cặp khi **khóa/quan hệ** khớp, bất kể vị trí. Cả hai có thể xuất hiện trong pipeline dữ liệu, nhưng không được thay thế cho nhau khi tính toàn vẹn phụ thuộc ID.

## 21. Cần snapshot hai dãy ở thời điểm nào?

Giả sử caller truyền hai `ArrayList` rồi sửa chúng sau khi nhận kết quả:

~~~java
import java.util.ArrayList;
import java.util.List;

List<String> left =
        new ArrayList<>(List.of("A", "B"));
List<Integer> right =
        new ArrayList<>(List.of(1, 2));

List<Pair<String, Integer>> zipped =
        zipShortest(left, right);

left.clear();
right.set(0, 999);

// Nếu zip đã materialize các Pair từ String/Integer bất biến,
// zipped vẫn phản ánh các cặp đã tạo.
System.out.println(zipped);
// [Pair[first=A, second=1], Pair[first=B, second=2]]
~~~

Với input String và Integer, output là các cặp chứa **giá trị bất biến**, nên sửa cấu trúc nguồn về sau không làm cặp đã tạo thay đổi. Nhưng nếu dữ liệu có phần tử mutable:

~~~java
record MutableBox(java.util.List<String> values) {}

List<String> nested =
        new ArrayList<>(List.of("initial"));
MutableBox box = new MutableBox(nested);

List<Pair<MutableBox, Integer>> paired =
        zipShortest(List.of(box), List.of(1));

nested.add("changed");

System.out.println(
        paired.get(0).first().values()
); // [initial, changed]
~~~

Zip **không tự deep-copy phần tử**. Nếu kết quả cần là snapshot bất biến hoàn toàn, hãy chuyển mỗi item thành một **value object** trước hoặc trong phép kết hợp.

### Snapshot trước khi kiểm tra strict

Một implementation strict có thể làm:

~~~text
if (left.size() != right.size()) fail;
then iterate left and right;
~~~

Nếu hai source bị sửa giữa bước kiểm tra `size` và bước duyệt, điều kiện độ dài đã kiểm tra **có thể không còn đúng**. Trong một API ưu tiên snapshot, nên chuyển nguồn sang cấu trúc riêng rồi mới kiểm tra:

~~~java
List<String> leftSnapshot = List.copyOf(left);
List<Integer> rightSnapshot = List.copyOf(right);

if (leftSnapshot.size() != rightSnapshot.size()) {
    // mismatch theo hai bản copy đã lấy
}
~~~

Tuy vậy, hai phép `List.copyOf` được gọi **nối tiếp**, không phải một transaction nguyên tử lấy **cùng thời điểm** của hai nguồn. Nếu cả hai nguồn liên quan một phiên bản dữ liệu nghiệp vụ, phải có cách chụp **cùng revision** ở tầng đọc dữ liệu, hoặc giữ lock/chốt version theo hợp đồng.

## 22. Concurrency: hai List độc lập không tạo thành snapshot nhất quán

Trong hệ thống đa luồng:

~~~text
Thread A: đọc danh sách order revision=7
Thread B: cập nhật order và payment lên revision=8
Thread A: đọc danh sách payment revision=8
Thread A: zip hai danh sách
~~~

Cả hai list có thể cùng độ dài nhưng chứa dữ liệu từ **hai phiên bản khác nhau**. Thậm chí chúng có thể đã được copy thành List unmodifiable; điều đó chỉ giúp dữ liệu **ổn định sau khi copy**, không bảo đảm chúng phản ánh cùng một trạng thái logic.

Một mô hình tốt hơn là publish **một object snapshot** chứa cả hai dãy:

~~~java
import java.util.List;

record PairSourceSnapshot(
        long revision,
        List<String> names,
        List<Integer> scores
) {
    PairSourceSnapshot {
        names = List.copyOf(names);
        scores = List.copyOf(scores);
        if (names.size() != scores.size()) {
            throw new IllegalArgumentException(
                    "Nguồn không cùng độ dài");
        }
    }
}
~~~

Sau khi snapshot được tạo thành công từ dữ liệu đáng tin/đã đồng bộ, caller dùng **một value object** để đọc cả hai phía. Nhưng nếu constructor được gọi với hai List đang đồng thời bị sửa, bản thân constructor vẫn không giải quyết được race; người tạo snapshot phải bảo đảm đầu vào không thay đổi trong lúc sao chép.

Có thể dùng một `AtomicReference<PairSourceSnapshot>` để **thay thế cùng lúc một reference** tới snapshot mới:

~~~java
import java.util.concurrent.atomic.AtomicReference;

AtomicReference<PairSourceSnapshot> current =
        new AtomicReference<>(new PairSourceSnapshot(
                1L,
                List.of("A"),
                List.of(8)
        ));

PairSourceSnapshot observed = current.get();
// Cả hai dãy và revision của cùng một snapshot.
~~~

Đừng publish `names` và `scores` qua hai `AtomicReference` riêng rồi mong mọi reader thấy cùng một revision. Với database, ý tưởng tương ứng có thể là đọc trong một transaction/snapshot isolation hoặc dùng version nhất quán.

## 23. Phần tử có thể null: Optional không đủ cho mọi domain

`Optional.empty()` thường là cách tiện để nói **không có phần tử ở bên trái/phải tại index i**, nhưng `Optional.ofNullable(null)` cũng cho `Optional.empty()`. Nếu null là một **giá trị thật** của dữ liệu, ta mất phân biệt:

~~~text
Trường hợp 1: source không có index i
Trường hợp 2: source có index i, giá trị null

Optional.ofNullable(...) cho cả hai là empty.
~~~

Khi đó cần một **sum type nêu sự tồn tại theo vị trí**:

~~~java
sealed interface Slot<T>
        permits Present, Missing {}

record Present<T>(T value) implements Slot<T> {}

// Missing không mang nội dung.
record Missing<T>() implements Slot<T> {}
~~~

Đặc tả lúc này:

- `new Missing<String>()`: vị trí thật sự không tồn tại ở nguồn.
- `new Present<String>(null)`: vị trí tồn tại và chứa null, **nếu domain cho phép null**.
- `new Present<String>("A")`: vị trí tồn tại và có giá trị A.

Trong một thiết kế khuyến khích dữ liệu miền bất biến và không null, thường đơn giản hơn là **từ chối null từ đầu**, rồi dùng `Optional<T>` cho padding. Chỉ nên cho `Present(null)` nếu **null có nghĩa nghiệp vụ rõ**, không phải vì thiếu quy tắc validate.

### Tại sao không dùng giá trị 0 để biểu diễn thiếu?

Trong số lượng hay tiền, **0 thường là một giá trị hợp lệ**. Nếu 0 vừa biểu diễn “không có bản ghi” vừa là “bản ghi có giá trị 0”, thuật toán không thể phân biệt hai trạng thái sau khi pad. Điều này có thể làm sai báo cáo, thống kê tỉ lệ và kiểm toán.

## 24. Java 17 hoàn chỉnh: ZipPoliciesDemo

Chương trình sau triển khai độc lập ba chính sách:

1. `shortest`: trả các cặp tới khi một bên hết.
2. `strict`: trả **kết quả có kiểu** `Matched` hoặc `LengthMismatch`.
3. `longest`: trả mọi vị trí, dùng `Optional.empty()` cho phần thiếu.

Cả ba tạo **snapshot cấu trúc** của hai nguồn trước khi thao tác; phần tử thực phải **khác null**. Demo dùng String/Integer vốn bất biến để kiểm tra việc caller sửa nguồn sau khi zip, và tránh nhầm snapshot cấu trúc với deep copy object tùy ý.

Lưu thành **`ZipPoliciesDemo.java`**, dùng JDK 17:

~~~java
import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;
import java.util.Objects;
import java.util.Optional;

public final class ZipPoliciesDemo {
    private ZipPoliciesDemo() {}

    record Pair<A, B>(A left, B right) {
        Pair {
            Objects.requireNonNull(left, "left");
            Objects.requireNonNull(right, "right");
        }
    }

    sealed interface StrictResult<A, B>
            permits Matched, LengthMismatch {}

    record Matched<A, B>(List<Pair<A, B>> pairs)
            implements StrictResult<A, B> {
        Matched {
            pairs = List.copyOf(pairs);
        }
    }

    record LengthMismatch<A, B>(
            int leftSize, int rightSize
    ) implements StrictResult<A, B> {
        LengthMismatch {
            if (leftSize < 0 || rightSize < 0
                    || leftSize == rightSize) {
                throw new IllegalArgumentException(
                        "Độ dài mismatch không hợp lệ");
            }
        }
    }

    // Chỉ dùng khi hai List đã là snapshot không null.
    private static <A, B> List<Pair<A, B>> zipStable(
            List<A> left,
            List<B> right
    ) {
        Iterator<A> a = left.iterator();
        Iterator<B> b = right.iterator();

        List<Pair<A, B>> output = new ArrayList<>();

        while (a.hasNext() && b.hasNext()) {
            output.add(new Pair<>(a.next(), b.next()));
        }
        return List.copyOf(output);
    }

    static <A, B> List<Pair<A, B>> shortest(
            List<? extends A> left,
            List<? extends B> right
    ) {
        Objects.requireNonNull(left, "left");
        Objects.requireNonNull(right, "right");

        List<A> a = List.copyOf(left);
        List<B> b = List.copyOf(right);

        return zipStable(a, b);
    }

    static <A, B> StrictResult<A, B> strict(
            List<? extends A> left,
            List<? extends B> right
    ) {
        Objects.requireNonNull(left, "left");
        Objects.requireNonNull(right, "right");

        List<A> a = List.copyOf(left);
        List<B> b = List.copyOf(right);

        if (a.size() != b.size()) {
            return new LengthMismatch<>(
                    a.size(), b.size()
            );
        }

        return new Matched<>(zipStable(a, b));
    }

    static <A, B>
    List<Pair<Optional<A>, Optional<B>>> longest(
            List<? extends A> left,
            List<? extends B> right
    ) {
        Objects.requireNonNull(left, "left");
        Objects.requireNonNull(right, "right");

        List<A> a = List.copyOf(left);
        List<B> b = List.copyOf(right);

        int count = Math.max(a.size(), b.size());
        List<Pair<Optional<A>, Optional<B>>> output =
                new ArrayList<>(count);

        for (int i = 0; i < count; i++) {
            Optional<A> x = i < a.size()
                    ? Optional.of(a.get(i))
                    : Optional.empty();

            Optional<B> y = i < b.size()
                    ? Optional.of(b.get(i))
                    : Optional.empty();

            output.add(new Pair<>(x, y));
        }
        return List.copyOf(output);
    }

    static void check(boolean ok, String message) {
        if (!ok) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) {
        List<String> sourceNames =
                new ArrayList<>(List.of("An", "Bình", "Chi"));

        List<Integer> sourceScores =
                new ArrayList<>(List.of(8, 9));

        List<Pair<String, Integer>> common =
                shortest(sourceNames, sourceScores);

        check(common.equals(List.of(
                new Pair<>("An", 8),
                new Pair<>("Bình", 9)
        )), "shortest phải lấy đúng hai cặp");

        // Snapshot nguồn: sửa cấu trúc sau zip không đổi output.
        sourceNames.clear();
        sourceScores.set(0, 0);

        check(common.equals(List.of(
                new Pair<>("An", 8),
                new Pair<>("Bình", 9)
        )), "Output bị ảnh hưởng bởi source mutation");

        StrictResult<String, Integer> mismatch = strict(
                List.of("A", "B"),
                List.of(10)
        );

        check(mismatch instanceof LengthMismatch<?, ?>,
                "Strict phải báo sai độ dài");

        if (mismatch instanceof LengthMismatch<?, ?> err) {
            check(err.leftSize() == 2
                    && err.rightSize() == 1,
                    "Mismatched lengths sai");
        }

        StrictResult<String, Integer> matched = strict(
                List.of("A", "B"),
                List.of(1, 2)
        );

        check(matched instanceof Matched<?, ?>,
                "Strict phải thành công nếu cùng độ dài");

        if (matched instanceof Matched<?, ?> ok) {
            check(ok.pairs().equals(List.of(
                    new Pair<>("A", 1),
                    new Pair<>("B", 2)
            )), "Strict ghép sai");
        }

        var padded = longest(
                List.of("A", "B", "C"),
                List.of(1)
        );

        check(padded.size() == 3,
                "Longest phải có 3 vị trí");

        check(padded.equals(List.of(
                new Pair<>(
                        Optional.of("A"), Optional.of(1)),
                new Pair<>(
                        Optional.of("B"), Optional.empty()),
                new Pair<>(
                        Optional.of("C"), Optional.empty())
        )), "Longest phải giữ rõ phần thiếu");

        check(shortest(
                List.<String>of(), List.<Integer>of()
        ).isEmpty(), "Hai dãy rỗng");

        check(longest(
                List.<String>of(), List.of(1, 2)
        ).size() == 2, "Longest có một phía rỗng");

        System.out.println(
                "PASS: shortest, strict, longest and snapshots");
    }
}
~~~

### Ý nghĩa của từng kết quả

| Phép | Kết quả | Đảm bảo |
| --- | --- | --- |
| `shortest(names,scores)` | `List<Pair<String,Integer>>` | Các cặp phần chung, phần dư bỏ đi theo hợp đồng |
| `strict(names,scores)` | `StrictResult<String,Integer>` | Hoặc đã ghép đủ, hoặc mismatch có số lượng |
| `longest(names,scores)` | `List<Pair<Optional<String>,Optional<Integer>>>` | Không mất vị trí; thiếu được đánh dấu |
| `List.copyOf(left/right)` | Hai snapshot cấu trúc | Không bị thay đổi cấu trúc nguồn sau khi copy hoàn tất |
| `Pair` | Dữ liệu hai phía có type | Pair có non-null fields và equality theo giá trị |

**Điều demo không đảm bảo:** snapshot nguyên tử trên **hai** collection đang bị sửa đồng thời; copy sâu phần tử mutable; căn chỉnh theo ID; thread safety của một object ngoài; việc nguồn null có ý nghĩa; số lượng ghép có đúng nghiệp vụ hay không.

### Một giới hạn của thiết kế kiểu

`StrictResult<A,B>` giúp phân biệt **nhánh match và mismatch**, nhưng bản thân nó không bảo đảm dữ liệu hai phía cùng ID hay cùng revision. Các constructor/factory mới cũng cần validation đầy đủ nếu dùng cho domain quan trọng. Kiểu chỉ bảo vệ **cấu trúc được diễn đạt trong type**, không thay thế các tiền điều kiện khác.

## 25. Thứ tự duyệt và tính xác định của kết quả

Nếu hai dãy có **thứ tự cố định** và hàm kết hợp thuần, zip là phép biến đổi xác định:

\[
\operatorname{zip}(A,B)
=\operatorname{zip}(A,B)
\]

trên cùng hai đầu vào được quan sát như giá trị.

Trong thực tế, một List được xây từ query database **không có `ORDER BY`** có thể không bảo đảm thứ tự theo ý định. Một `Set` hay `HashMap` không có hợp đồng thứ tự được thiết kế cho index alignment. Hai lần load cùng dữ liệu logic có thể tạo ra dãy có thứ tự khác nhau, rồi zip trả cặp khác.

Để có tính xác định:

- Xác định trục căn chỉnh chung ngay từ nguồn, ví dụ cùng một danh sách `orderIds`.
- Với SQL, có `ORDER BY` rõ ràng khi thứ tự có nghĩa; tốt hơn nữa có join theo khóa nếu đó mới là quan hệ thực.
- Dùng snapshot đồng nhất phiên bản nếu hai phía phải cùng thời điểm.
- Không dựa vào thứ tự do implementation vô tình cung cấp.
- Tách **quy tắc ghép** ra khỏi **cách dữ liệu được tải** để kiểm thử hai phần riêng.

Ngay cả khi số cặp đúng bằng số hàng mong đợi, vẫn cần xác nhận **mỗi cặp có đúng ý nghĩa**. Tính đúng của chỉ số không tự bảo đảm tính đúng của định danh.

## 26. Zip với chỉ số: giải quyết bài toán khác zip hai dãy

Đôi khi cần gắn mỗi phần tử với **chỉ số của chính nó** (*zip with index*):

~~~java
import java.util.List;
import java.util.stream.IntStream;

record Indexed<T>(int index, T value) {}

static <T> List<Indexed<T>> withIndex(
        List<T> values
) {
    return IntStream.range(0, values.size())
            .mapToObj(i -> new Indexed<>(
                    i, values.get(i)
            ))
            .toList();
}
~~~

~~~java
List<Indexed<String>> rows =
        withIndex(List.of("A", "B", "C"));

// [Indexed[index=0, value=A],
//  Indexed[index=1, value=B],
//  Indexed[index=2, value=C]]
~~~

Ở đây ta không cần hai source độc lập. Dãy thứ hai là trục index được sinh từ chính `values`, vì vậy **số lượng và vị trí luôn đi cùng trục dữ liệu này** miễn nguồn không đổi lúc duyệt.

Nếu làm bài toán đánh số trang, STT hiển thị hay gắn vị trí hàng, dùng `withIndex` thường rõ hơn tự dựng `IntStream.range` ở mọi call site. Nhưng nó không tạo một **business ID ổn định**: chèn/xóa phần tử sẽ thay index; không dùng index như khóa định danh lâu dài khi dữ liệu có thể reorder.

## 27. Zip và cấu trúc bất biến: bảo vệ ở ranh giới nào?

Một pipeline có thể theo mô hình:

~~~text
Nguồn có thể thay đổi
      |
      | validate + snapshot
      v
List<A> / List<B> ổn định
      |
      | zip theo chính sách rõ ràng
      v
List<Pair<A,B>> hoặc Result
      |
      | map/filter trên cả cặp
      v
Domain records bất biến
      |
      | tính toán thuần
      v
Kết quả
~~~

Không nhất thiết mỗi bước phải copy cả List. Nếu mỗi đầu vào đã là một value collection bất biến và các phần tử cũng bất biến, các hàm thuần có thể chia sẻ tham chiếu an toàn; việc copy liên tục có thể lãng phí CPU/bộ nhớ.

**Nhưng đừng đánh đồng:**

- `Collections.unmodifiableList(source)` có thể là **view sống** trên source mutable.
- `List.copyOf(source)` cho một List unmodifiable tách cấu trúc khỏi source mutable sau khi copy hoàn tất; phần tử vẫn có thể mutable.
- `record Pair<A,B>` có accessor và equality theo field, nhưng không đóng băng field mutable.
- Zip trên hai snapshot độc lập không bảo đảm chúng cùng business revision.
- Một API trả List unmodifiable không hứa **đọc file, transaction hay kiểm tra quyền** là thuần.

Chỉ copy những tầng mutable cần bảo vệ theo **hợp đồng sở hữu**; với dữ liệu rất lớn, cân nhắc biểu diễn streaming nhưng phải quản lý resource/ordering và semantics của độ dài.

## 28. Complexity và chi phí không chỉ phụ thuộc số cặp

Ký hiệu \(m=|A|\), \(n=|B|\), \(k=\min(m,n)\), \(M=\max(m,n)\).

| Cách làm | Thời gian cơ bản | Bộ nhớ đầu ra | Ghi chú |
| --- | --- | --- | --- |
| Zip shortest bằng index, random-access List | O(k) | O(k) | Không bao gồm chi phí snapshot nguồn |
| Zip shortest bằng Iterator tuyến tính | O(k) | O(k) | Phụ thuộc chi phí `hasNext/next` |
| Zip shortest sau `List.copyOf` cả hai | O(m+n+k) | O(m+n+k) | Bản copy có thể được tái dùng khi source đã phù hợp |
| Zip strict sau snapshot + duyệt | O(m+n) | O(m+n) khi thành công | Có thể phát hiện mismatch sau copy |
| Zip longest sau snapshot | O(m+n+M) | O(m+n+M) | Có tối đa M cặp |
| Zip lazy Iterable | O(k) để tiêu thụ k cặp | O(1) ngoài kết quả downstream | Không bao gồm dữ liệu mà source giữ |
| Index-loop trên LinkedList | Có thể O(k²) | O(k) | Truy cập `get(i)` tốn chi phí |
| Join theo Map khóa | Thường O(m+n) trung bình | O(m+n) | Cần chính sách duplicate/missing; hash-case khác |

Không nên diễn giải những biểu thức Big-O như số byte cấp phát chính xác. Trên JVM, `List.copyOf` có thể tái sử dụng một List đã unmodifiable phù hợp, allocation của lambda/Pair có thể được JIT tối ưu, và hiệu năng còn phụ thuộc kiểu phần tử, cache locality, GC, iterator và nguồn I/O. **Đo workload thật** trước khi tối ưu sâu.

Nếu dãy đầu vào rất lớn nhưng kết quả chỉ cần hiển thị 20 cặp đầu, việc copy toàn bộ hai List vào snapshot có thể lãng phí; một zip-lazy có hợp đồng resource rõ sẽ phù hợp hơn. Nếu yêu cầu **strict all-or-nothing** trên nguồn không biết kích thước, phải chấp nhận chi phí buffer/validate hoặc giới hạn nguồn; hai mục tiêu có thể mâu thuẫn.

## 29. Zip và fold/reduce: kết hợp hai phép biến đổi

Sau khi zip, ta thường muốn **tổng hợp** thay vì lưu Pair:

~~~java
import java.util.List;

List<Integer> quantities = List.of(2, 1, 3);
List<Long> unitPrices = List.of(10_000L, 5_000L, 8_000L);

List<Pair<Integer, Long>> lines =
        zipStrict(quantities, unitPrices);

long total = 0L;

for (Pair<Integer, Long> line : lines) {
    long amount = Math.multiplyExact(
            (long) line.first(),
            line.second()
    );
    total = Math.addExact(total, amount);
}

System.out.println(total); // 49_000
~~~

Bài toán trên **phải có chính sách strict** nếu mỗi số lượng phải tương ứng đúng một đơn giá. Nếu bỏ một đơn giá rồi dùng shortest, tổng sẽ thiếu dòng mà không báo lỗi.

### Có thể zipWith rồi reduce?

~~~java
List<Long> amounts = zipWithShortest(
        quantities,
        unitPrices,
        (qty, price) -> Math.multiplyExact(
                (long) qty, price)
);

long total = amounts.stream()
        .reduce(0L, Math::addExact);
~~~

Code minh họa `zipWithShortest` theo **shortest**, vì vậy chỉ tương đương với tổng strict nếu ta đã **biết hai List cùng độ dài**. Đây là ví dụ cần xem **hợp đồng chính sách** như phần của phép tính, không chỉ xem công thức nhân/cộng.

Trong ứng dụng tiền tệ, kiểu `long` và `Math.*Exact` chỉ là mô hình đơn giản. Cần xác định currency, scale, overflow, rule làm tròn và ràng buộc domain riêng.

## 30. Các luật cơ bản của zip shortest

Những luật dưới đây áp dụng khi `A` và `B` là **hai dãy hữu hạn, ổn định**, phần tử được so sánh theo giá trị. Đặt:

\[
k=\min(|A|,|B|).
\]

### Luật kích thước

\[
|\operatorname{zipShortest}(A,B)|=k.
\]

### Luật chiếu lại về hai phía

Định nghĩa `firsts` là lấy thành phần đầu của mỗi cặp; `seconds` lấy thành phần thứ hai:

\[
\operatorname{firsts}(\operatorname{zipShortest}(A,B))
=\operatorname{take}(k,A),
\]

\[
\operatorname{seconds}(\operatorname{zipShortest}(A,B))
=\operatorname{take}(k,B).
\]

Đây là cách thấy chính xác **điều gì được bảo toàn**: hai prefix có cùng độ dài k, còn phần tử dư của một phía **không thể khôi phục từ kết quả shortest**.

~~~java
List<Pair<String, Integer>> pairs =
        zipShortest(
                List.of("A", "B", "C"),
                List.of(1, 2)
        );

List<String> firsts = pairs.stream()
        .map(Pair::first)
        .toList();

List<Integer> seconds = pairs.stream()
        .map(Pair::second)
        .toList();

System.out.println(firsts);  // [A, B]
System.out.println(seconds); // [1, 2]
~~~

### Luật với take

Với `r >= 0`:

\[
\operatorname{take}(r,\operatorname{zipShortest}(A,B))
=
\operatorname{zipShortest}(
   \operatorname{take}(r,A),\operatorname{take}(r,B)).
\]

Điều này hợp lý vì lấy tối đa r cặp từ zip tương đương chỉ xét tối đa r phần tử đầu mỗi dãy. Cần bảo đảm `take` có nghĩa “lấy tối đa r”, không phải “ném lỗi khi dãy ngắn hơn r”.

### Luật rỗng

\[
\operatorname{zipShortest}([],B)=[],
\]

\[
\operatorname{zipShortest}(A,[])=[].
\]

Luật này **không áp dụng nguyên xi cho longest**; với longest, một phía rỗng vẫn tạo ra các vị trí từ phía còn lại dưới dạng `Missing`.

## 31. Luật hợp thành map và zip, cùng một phản ví dụ về reverse

Giả sử `f:A->A'` và `g:B->B'` là các hàm **thuần**, không thay đổi thứ tự hoặc số phần tử.

Ta có:

\[
\operatorname{zipShortest}(
    \operatorname{map}(f,A),
    \operatorname{map}(g,B)
)
=
\operatorname{map}(
    (a,b)\mapsto(f(a),g(b)),
    \operatorname{zipShortest}(A,B)
).
\]

Ví dụ:

~~~java
List<Integer> numbers = List.of(1, 2, 3);
List<String> letters = List.of("a", "b");

List<Pair<Integer, String>> leftSide =
        zipShortest(
                numbers.stream()
                        .map(x -> x * 10)
                        .toList(),
                letters.stream()
                        .map(String::toUpperCase)
                        .toList()
        );

List<Pair<Integer, String>> rightSide =
        zipShortest(numbers, letters)
                .stream()
                .map(p -> new Pair<>(
                        p.first() * 10,
                        p.second().toUpperCase()
                ))
                .toList();

// Cùng [(10,"A"), (20,"B")] theo equality của Pair.
System.out.println(leftSide.equals(rightSide)); // true
~~~

Đây là một **luật biến đổi pipeline** hữu ích: với các hàm thuần, map từng phía trước zip hoặc map cả cặp sau zip cho cùng giá trị. Tuy nhiên, thứ tự thực thi của callback và số phần tử thừa được map có thể khác, nên **nếu f/g có side effects hoặc rất tốn kém**, hai cách không nhất thiết tương đương về hiệu ứng/chi phí.

### Reverse không luôn hoán đổi với shortest zip

Với hai dãy **cùng độ dài**, đảo thứ tự cả hai trước khi zip tương ứng đảo thứ tự các cặp sau zip:

\[
\operatorname{reverse}(\operatorname{zip}(A,B))
=
\operatorname{zip}(\operatorname{reverse}(A),\operatorname{reverse}(B)),
\quad |A|=|B|.
\]

Nhưng khi độ dài khác nhau, shortest **cắt prefix**, còn reverse biến suffix thành prefix. Ví dụ:

~~~text
A = [1,2,3]
B = ["x"]

reverse(zipShortest(A,B))
 = [(1,"x")]

zipShortest(reverse(A),reverse(B))
 = [(3,"x")]
~~~

Do đó **không được áp luật reverse một cách vô điều kiện** cho shortest zip. Đây là một cách dùng phản ví dụ nhỏ để tránh suy luận đại số sai.

## 32. Associativity theo cấu trúc cho nhiều dãy

Khi cần ghép ba dãy, có hai cách lồng:

~~~text
zipShortest(zipShortest(A,B), C)
  -> Pair<Pair<A,B>,C>

zipShortest(A,zipShortest(B,C))
  -> Pair<A,Pair<B,C>>
~~~

Hai kết quả **khác kiểu hình dạng**. Nhưng dưới phép chuyển:

~~~text
((a,b),c) <-> (a,(b,c))
~~~

chúng chứa cùng bộ ba theo vị trí **khi dùng shortest zip**, với độ dài:

\[
\min(|A|,|B|,|C|).
\]

Ví dụ:

~~~text
A = [1,2,3]
B = ["x","y"]
C = [true,false,true]

left nested:
  [((1,"x"),true), ((2,"y"),false)]

right nested:
  [(1,("x",true)), (2,("y",false))]
~~~

Đây là **associativity up to reassociation/isomorphism**, không phải hai List có cùng kiểu Java nên có thể dùng `equals` trực tiếp.

### Khi strict hoặc pad được dùng thì sao?

- Với **strict**, mỗi phép ghép hai phía có thể ném/trả lỗi; để zip ba dãy một cách nhất quán, tốt hơn kiểm tra **cả ba độ dài** rồi mới ghép, tránh báo lỗi phụ thuộc thứ tự nhóm ghép.
- Với **longest**, các vị trí thiếu cần được bảo toàn ở mỗi phía; nếu lồng `Optional` nhiều tầng, kiểu kết quả trở nên khó đọc. Một record `Triple<Optional<A>,Optional<B>,Optional<C>>` có thể rõ hơn.
- Nếu cố định vị trí bằng ID, hãy cân nhắc join theo khóa cho ba nguồn thay vì zip ba List độc lập.

**Bài học:** Phép biến đổi có thể có luật đại số hữu ích, nhưng cần xét cả **kiểu kết quả, chính sách độ dài và dữ liệu thiếu**.

## 33. Property-based testing: sinh nhiều độ dài lệch

Để kiểm thử shortest, strict và longest, các generator nên tạo cả:

- Hai dãy rỗng.
- Hai dãy cùng độ dài.
- Bên trái dài hơn.
- Bên phải dài hơn.
- Hai dãy chỉ có một phần tử.
- Dãy chứa phần tử trùng.
- Phần tử hợp lệ nhưng giá trị biên như 0, số âm.

Ví dụ dùng jqwik 1.x với JUnit Platform (phải cấu hình dependency phù hợp dự án), giả định class test nằm **cùng package** với `ZipPoliciesDemo`:

~~~java
import net.jqwik.api.Arbitraries;
import net.jqwik.api.Arbitrary;
import net.jqwik.api.ForAll;
import net.jqwik.api.Property;
import net.jqwik.api.Provide;

import java.util.List;

class ZipPolicyProperties {
    @Provide
    Arbitrary<List<Integer>> smallInts() {
        return Arbitraries.integers()
                .between(-100, 100)
                .list()
                .ofMinSize(0)
                .ofMaxSize(50);
    }

    @Property(tries = 300)
    void shortestReturnsExactlyCommonPrefix(
            @ForAll("smallInts") List<Integer> left,
            @ForAll("smallInts") List<Integer> right
    ) {
        var pairs = ZipPoliciesDemo.shortest(left, right);
        int k = Math.min(left.size(), right.size());

        if (pairs.size() != k) {
            throw new AssertionError("Sai số cặp");
        }

        for (int i = 0; i < k; i++) {
            if (!pairs.get(i).left().equals(left.get(i))
                    || !pairs.get(i).right()
                            .equals(right.get(i))) {
                throw new AssertionError(
                        "Ghép sai index=" + i);
            }
        }
    }

    @Property(tries = 300)
    void strictMatchesOnlyEqualLengths(
            @ForAll("smallInts") List<Integer> left,
            @ForAll("smallInts") List<Integer> right
    ) {
        var result = ZipPoliciesDemo.strict(left, right);

        if (left.size() == right.size()) {
            if (!(result instanceof ZipPoliciesDemo.Matched<?, ?>)) {
                throw new AssertionError(
                        "Cùng độ dài mà strict không match");
            }
        } else {
            if (!(result instanceof ZipPoliciesDemo.LengthMismatch<?, ?>)) {
                throw new AssertionError(
                        "Lệch độ dài mà strict không báo lỗi");
            }
        }
    }

    @Property(tries = 300)
    void longestNeverDropsExistingPositions(
            @ForAll("smallInts") List<Integer> left,
            @ForAll("smallInts") List<Integer> right
    ) {
        var pairs = ZipPoliciesDemo.longest(left, right);

        int m = left.size();
        int n = right.size();
        if (pairs.size() != Math.max(m, n)) {
            throw new AssertionError(
                    "Longest làm mất vị trí");
        }

        for (int i = 0; i < pairs.size(); i++) {
            var pair = pairs.get(i);

            if (pair.left().isPresent() != (i < m)
                    || pair.right().isPresent() != (i < n)) {
                throw new AssertionError(
                        "Presence sai index=" + i);
            }

            if (i < m && !pair.left().orElseThrow()
                    .equals(left.get(i))) {
                throw new AssertionError(
                        "Giá trị left sai index=" + i);
            }

            if (i < n && !pair.right().orElseThrow()
                    .equals(right.get(i))) {
                throw new AssertionError(
                        "Giá trị right sai index=" + i);
            }
        }
    }
}
~~~

Các property trên kiểm tra **cấu trúc và vị trí**, không chứng minh hai danh sách cùng business ID. Chúng cũng chưa kiểm tra alias mutable sâu hoặc race trong quá trình snapshot; cần những test khác nếu domain có yêu cầu đó.

### Vì sao cần test cùng độ dài nhưng khác thứ tự?

Một API strict có thể **pass** mọi test về số lượng nhưng vẫn ghép sai ID. Một test integration theo miền phải tạo hai dãy có cùng độ dài nhưng đổi thứ tự, rồi xác minh tầng căn chỉnh **phát hiện lỗi hoặc join theo khóa**, thay vì cho zip thẳng.

## 34. Shrinking và phản ví dụ tối giản cho zip

Với một lỗi chính sách shortest, phản ví dụ nhỏ nhất thường là:

~~~text
left  = [A]
right = []

expected shortest = []
expected strict   = mismatch
expected longest  = [(Some(A),None)]
~~~

Với lỗi off-by-one trong vòng lặp, một cặp đơn phần tử có thể đủ:

~~~text
left  = [A]
right = [1]

expected = [(A,1)]
~~~

Với lỗi **lọc một phía trước zip**:

~~~text
names  = [An, Bình]
scores = [5, 9]

filter score >= 6
  -> [9]

zip(names, filteredScores)
  -> [(An,9)]  // sai tương ứng
~~~

Khi shrink, cần giữ **điều kiện gây lỗi**. Nếu một property đang kiểm tra zip của hai List cùng độ dài, shrinker không nên đưa một bên về rỗng trong khi bên kia còn phần tử rồi coi đó là phản ví dụ cho tiền điều kiện. Tương tự, nếu kiểm thử thứ tự theo key, cần giữ các bản ghi có key để lỗi đảo thứ tự vẫn quan sát được.

### Một regression test quan trọng

~~~java
List<Pair<String, Integer>> wrong =
        zipShortest(
                List.of("An", "Bình"),
                List.of(9)
        );

// Test này không chứng minh score 9 thuộc An;
// nó chỉ chứng minh thuật toán zip đã làm đúng
// chính sách ghép theo vị trí.
~~~

Để chứng minh điểm số thuộc đúng người, cần **test của tầng bảo đảm alignment theo ID**, không chỉ test utility `zipShortest`. Tách hai tầng test tránh kỳ vọng utility tổng quát giải quyết một quan hệ mà nó không được cung cấp.

## 35. Xử lý sai lệch trong dữ liệu production

Khi hai nguồn đáng lẽ phải tương ứng nhưng không khớp, **quyết định lỗi** thường quan trọng hơn bản thân thuật toán zip.

Một số lựa chọn vận hành:

- **Từ chối có thông tin:** báo số lượng mỗi bên, batch ID, revision và nguồn; không lộ dữ liệu nhạy cảm qua log.
- **Quarantine:** lưu gói dữ liệu sai để kiểm tra, không đưa kết quả thiếu vào tính toán tài chính.
- **Retry đọc snapshot:** nếu lỗi do bất đồng bộ tạm thời, đọc lại từ nguồn theo version/transaction có giới hạn retry và idempotency.
- **Join lại theo key:** nếu hai phía chỉ có thứ tự khác, dùng key đáng tin để căn chỉnh; xử lý duplicate và missing key rõ ràng.
- **Pad kèm provenance:** ở công cụ diff/đối soát, giữ dấu phần tử đến từ bên nào để người dùng sửa.
- **Chấp nhận prefix:** chỉ khi nghiệp vụ thật sự cho phép chỉ xử lý phần chung, và có metric/nhật ký cho phần dư.

Không nên thực hiện:

~~~text
try strictZip(...)
catch LengthMismatch:
    return shortestZip(...)
~~~

nếu đó không phải **hợp đồng được phê duyệt**. Fallback im lặng biến một lỗi toàn vẹn thành kết quả thiếu, khiến bug tồn tại lâu hơn và khó tái hiện.

### Idempotency và việc ghép lại dữ liệu

Nếu zip là một bước trong pipeline ghi database, cần xác định:

- Ghép xong nhưng chưa commit có thể retry toàn bộ batch không?
- Dữ liệu nguồn/phiên bản có thay đổi giữa hai lần retry không?
- Một cặp có ID hoặc idempotency key ổn định không?
- Chỉ một phần kết quả đã commit thì khôi phục thế nào?
- Strict fail có đảm bảo **chưa thực hiện side effect** trước khi phát hiện mismatch không?

Các câu hỏi này thuộc tầng **imperative shell/transaction**, không tự được giải quyết bởi `List<Pair<A,B>>`. Một functional core thuần có thể nhận hai snapshot, áp dụng chính sách rõ rồi trả **plan hoặc lỗi**; shell quyết định ghi gì và khi nào.

## 36. Những hiểu lầm thường gặp

| Hiểu sai | Cách hiểu đúng |
| --- | --- |
| “Zip ghép hai bản ghi cùng ID.” | Zip mặc định ghép theo vị trí, không biết ID. |
| “Hai List cùng size nghĩa cặp đúng.” | Size chỉ là điều kiện độ dài, không bảo đảm alignment. |
| “Zip và cartesian product giống nhau.” | Zip tạo cặp cùng index; tích Descartes tạo mọi cặp. |
| “ZipShortest không mất dữ liệu.” | Nó có thể bỏ phần dư của dãy dài hơn. |
| “Strict là luôn an toàn.” | Nó không kiểm tra nội dung, thứ tự hay revision. |
| “Longest luôn tốt nhất.” | Nó buộc downstream xử lý thiếu và có thể tăng dữ liệu/chi phí. |
| “Pad bằng 0 giống Optional.empty().” | 0 có thể là giá trị hợp lệ, còn empty là thiếu. |
| “Optional.ofNullable phân biệt null thực và thiếu.” | Cả hai có thể trở thành empty; cần sum type nếu null là dữ liệu hợp lệ. |
| “Pair record bất biến sâu.” | Field có thể tham chiếu object mutable. |
| “List.copyOf snapshot hai nguồn atomically.” | Hai lần copy độc lập không bảo đảm cùng một revision. |
| “Unmodifiable list nghĩa nguồn gốc không còn thay đổi.” | View có thể vẫn sống; phần tử mutable vẫn có thể đổi. |
| “Index loop luôn O(n).” | `get(i)` trên LinkedList có thể đắt. |
| “Java 17 có Stream.zip chuẩn.” | `Stream.zip` không nằm trong Java 17 Stream API chuẩn. |
| “Iterator strict có thể rollback.” | Iterator có thể đã tiêu thụ phần nguồn; cần giao thức riêng. |
| “Lazy zip tự quản lý close tài nguyên.” | Iterable/Iterator không tự có lifecycle I/O. |
| “Parallel stream tự zip vị trí đúng.” | Split/order hai nguồn cần thiết kế chuyên biệt. |
| “Lọc một bên rồi zip vẫn giữ quan hệ.” | Lọc làm dịch chỉ số; nên zip rồi lọc cặp. |
| “Sắp một bên rồi zip không sao.” | Sắp một bên phá alignment cũ. |
| “HashMap có cùng số key thì duyệt cùng thứ tự.” | Không có bảo đảm căn chỉnh; dùng key/join. |
| “ZipWith luôn thuần.” | Hàm combine có thể có side effects. |
| “Reverse và shortest zip luôn hoán đổi.” | Lệch độ dài làm prefix/suffix khác nhau. |
| “Test số cặp đủ chứng minh đúng.” | Cần test giá trị từng cặp và quan hệ nghiệp vụ. |
| “Fallback strict sang shortest luôn hợp lý.” | Có thể âm thầm làm mất dữ liệu quan trọng. |
| “Mọi vấn đề zip nên giải bằng generic phức tạp.” | Đôi khi một model domain/lookup theo key rõ ràng hơn. |

## 37. Checklist thiết kế một phép zip đáng tin cậy

Trước khi dùng zip trong một pipeline, hãy kiểm tra:

1. **Hai dãy có cùng trục vị trí không?** Chỉ số `i` có ý nghĩa tương ứng giữa chúng?
2. **Có khóa ID chung không?** Nếu có, join theo khóa có phải giải pháp đúng hơn?
3. **Thứ tự encounter order có được bảo đảm không?** Không suy từ HashMap/Set hoặc SQL thiếu `ORDER BY`.
4. **Có thể lọc/sắp một phía trước zip không?** Nếu có, alignment có thể bị phá.
5. **Chính sách độ dài nào được yêu cầu?** Shortest, strict, longest hay default theo domain?
6. **Nếu mismatch, làm gì với dữ liệu dư?** Bỏ, báo lỗi, giữ lại, retry hay quarantine?
7. **Có được phép mất dữ liệu âm thầm không?** Với tài chính/thanh toán thường phải trả lời “không”.
8. **Có null thật trong dữ liệu không?** Dùng Optional chỉ khi null thật đã được cấm hoặc xử lý riêng.
9. **Default có hợp đồng không?** Đừng biến “missing” thành 0 nếu 0 là một giá trị hợp lệ.
10. **Nguồn mutable hay immutable?** Có cần chụp snapshot cấu trúc trước khi zip?
11. **Phần tử có mutable không?** `List.copyOf` không deep-copy object bên trong.
12. **Hai nguồn có cùng revision không?** Copy nối tiếp không phải atomic snapshot.
13. **Có side effects khi duyệt hoặc combine không?** Cần xác định thứ tự, lỗi và rollback.
14. **Có nguồn một lần hoặc resource I/O không?** Iterator/Stream có thể không được tái duyệt/không tự đóng.
15. **Cần lazy hay eager?** Eager dễ kiểm tra strict; lazy tiết kiệm bộ nhớ nhưng lỗi có thể xuất hiện muộn.
16. **Loại List nào?** Index-loop trên LinkedList có thể O(n²); iterator thường phù hợp hơn.
17. **Có chạy song song không?** Không zip hai parallel streams tùy tiện rồi giả định index alignment.
18. **Có biết độ dài trước không?** Strict trên nguồn không biết size có thể phải tiêu thụ/buffer.
19. **Có kiểm thử hai bên rỗng và một bên rỗng chưa?**
20. **Có kiểm thử lệch chiều trái dài/phải dài chưa?**
21. **Có kiểm thử trùng giá trị, null và dữ liệu biên chưa?**
22. **Có kiểm thử giá trị từng cặp thay vì chỉ size chưa?**
23. **Có phân biệt unit test zip với integration test alignment theo domain chưa?**
24. **Có lỗi có kiểu/metadata thích hợp khi strict fail không?**
25. **Có metric hoặc log an toàn cho phần dư/mismatch không?**
26. **Có dùng value record thay Pair khi quan hệ nghiệp vụ cần tên rõ không?**
27. **Các bước map/filter/fold sau zip có còn giữ hợp đồng độ dài và alignment không?**
28. **Chi phí memory/GC của snapshot và materialization có phù hợp workload không?**
29. **Đã nêu contract của null, lỗi và mutation rõ ở API chưa?**
30. **Có thể mô tả ngắn gọn lý do chọn chính sách này không?** Nếu chưa, cần xem lại yêu cầu.

## 38. Bài tập vận dụng

Mỗi bài nên trả lời ba câu: **chính sách độ dài nào**, **kiểu output nào** và **trường hợp biên nào cần test**. Khi có dữ liệu nghiệp vụ, hãy nói rõ zip theo vị trí có thật sự hợp lệ hay cần join theo khóa.

**Bài 1 — zip cơ bản.** Cho `A=[1,2,3]`, `B=["x","y","z"]`. Viết kết quả zip shortest và nêu số cặp.

**Bài 2 — bên trái dài hơn.** Với `A=[1,2,3]`, `B=["x"]`, viết kết quả shortest, strict và longest. Giá trị nào bị mất ở shortest?

**Bài 3 — bên phải dài hơn.** Với `A=["a"]`, `B=[10,20]`, tính kết quả theo ba chính sách.

**Bài 4 — dãy rỗng.** Cho `A=[]`, `B=[]`. Ba chính sách trả gì? Nếu `A=[]`, `B=[1]` thì sao?

**Bài 5 — Pair.** Viết `record Pair<A,B>`. Vì sao record chứa `MutableItem` vẫn chưa bất biến sâu?

**Bài 6 — Iterator.** Viết `zipShortest` bằng hai Iterator và giải thích điều kiện dừng. Vì sao nó thường phù hợp hơn `get(i)` trên LinkedList?

**Bài 7 — zipWith.** Viết `zipWithShortest` nhận `BiFunction<A,B,R>` rồi tính tổng hai dãy số cùng vị trí.

**Bài 8 — strict với Result.** Thiết kế `Matched(List<Pair<A,B>>)` hoặc `LengthMismatch(leftSize,rightSize)`. Vì sao tốt hơn trả `null` khi thất bại?

**Bài 9 — pad với Optional.** Zip `["An","Bình","Chi"]` và `[8,9]` bằng longest. Trong output, cặp thứ ba có ý nghĩa gì?

**Bài 10 — null hợp lệ.** Dãy đầu vào thật sự có thể chứa null làm giá trị hợp lệ. Vì sao `Optional.ofNullable` không đủ để phân biệt null và phần tử không tồn tại? Đề xuất `Slot<T>`.

**Bài 11 — pad bằng 0.** Một nguồn thiếu giá trị doanh thu. Những câu hỏi nghiệp vụ nào cần trả lời trước khi dùng 0 để điền?

**Bài 12 — lọc trước/sau.** Với names `[An,Bình,Chi]`, scores `[8,5,9]` và ngưỡng 6, chứng minh chỉ lọc scores trước zip sẽ làm lệch cặp. Viết pipeline đúng.

**Bài 13 — sort một phía.** Hai dãy đã đồng bộ theo chỉ số. Sau khi chỉ sort names, thông tin gì bị mất? Hãy sort danh sách Pair thay vì sort một phía.

**Bài 14 — thứ tự HashMap.** Có hai HashMap độc lập cùng tập khóa. Tại sao không nên zip hai `map.values()`? Nêu cách ghép an toàn.

**Bài 15 — zip không phải join.** Một List Order và một List Payment có cùng độ dài nhưng payment bị hoán đổi thứ tự. Chọn zipStrict hay join theo `orderId`? Giải thích.

**Bài 16 — độ dài và bất biến.** Chứng minh `size(zipShortest(A,B))=min(size(A),size(B))` bằng bất biến vòng lặp.

**Bài 17 — prefix projection.** Với hai dãy độ dài m,n, chứng minh lấy các thành phần đầu của zip shortest trả `take(min(m,n),A)`.

**Bài 18 — map và zip.** Viết một ví dụ `map(f,A)` và `map(g,B)` có cùng kết quả với việc map các cặp sau zip khi f,g thuần.

**Bài 19 — reverse không hoán đổi.** Tìm phản ví dụ nhỏ cho việc `reverse(zipShortest(A,B))` khác `zipShortest(reverse(A),reverse(B))`.

**Bài 20 — ba dãy.** Zip shortest ba dãy có độ dài 5,3,4. Kết quả có bao nhiêu bộ ba? Tại sao cần đổi hình dạng Pair lồng nhau để so hai cách nhóm?

**Bài 21 — List mutable.** Tạo zip từ một ArrayList rồi sửa source sau khi zip. Những điều gì ổn định, những điều gì vẫn có thể thay đổi nếu phần tử là object mutable?

**Bài 22 — snapshot nhất quán.** Hai List có độ dài bằng nhau nhưng được tải từ hai DB revision khác nhau. Vì sao copy cả hai bằng `List.copyOf` vẫn chưa chứng minh chúng cùng snapshot?

**Bài 23 — Stream.** Java 17 có `Stream.zip` chuẩn không? Khi nào việc dùng `IntStream.range` hợp lý hơn iterator?

**Bài 24 — lazy resource.** Một lazy zip dùng hai Iterator đọc file. Nếu downstream chỉ lấy ba cặp, ai phải đóng file? Vì sao không thể dựa vào GC?

**Bài 25 — property test.** Viết property sinh hai List<Integer> bất kỳ và kiểm tra chiều dài, từng vị trí của shortest; strict thành công khi và chỉ khi hai độ dài bằng nhau.

**Bài 26 — mini-project nhập liệu.** Hệ thống nhận hai cột `productIds`, `quantities`. Thiết kế parser strict có lỗi chứa chỉ số và độ dài; sau khi hợp lệ, chuyển từng cặp thành `OrderLine(ProductId,PositiveQuantity)`. Nêu rủi ro nếu thiếu số lượng.

**Bài 27 — báo cáo diff.** Hai phiên bản danh sách cấu hình có độ dài lệch. Thiết kế output longest giữ chỗ thiếu, nhưng vẫn phân biệt null hợp lệ với missing.

**Bài 28 — tổng tiền.** Cho `quantities=[2,1,3]`, `prices=[10000,5000,8000]`. Tính tổng bằng strict zip rồi fold; nêu cách xử lý overflow.

**Bài 29 — tối ưu hóa.** Một nguồn là LinkedList 1 triệu phần tử và nguồn còn lại là một iterator lớn. So sánh chi phí index-loop, iterator và materialize toàn bộ vào List.

**Bài 30 — hợp đồng cuối cùng.** Viết một đoạn tài liệu API cho `zipStrict` và `zipLongest`: tiền điều kiện, kết quả, biểu diễn dữ liệu thiếu, xử lý null, mutation, concurrency và resource ownership.

### Gợi ý đối chiếu

1. `[(1,"x"),(2,"y"),(3,"z")]`, ba cặp.
2. Shortest chỉ `[(1,"x")]`; strict báo mismatch 3/1; longest thêm hai cặp với right missing. Giá trị 2,3 không xuất hiện ở shortest.
3. Shortest `[("a",10)]`; strict mismatch 1/2; longest thêm cặp `(None,20)`.
4. Hai dãy rỗng cho `[]`; nếu một bên có một phần tử: shortest rỗng, strict báo lỗi, longest có một vị trí một phía missing.
5. Record hỗ trợ equality/accessors; tham chiếu tới mutable item vẫn có thể bị sửa qua alias.
6. `while (a.hasNext() && b.hasNext())`; iterator thường duyệt mỗi phần tử một lần, còn LinkedList.get(i) có thể quét lại nhiều node.
7. `(a,b)->a+b`; output dài bằng phần chung và combine nên thuần nếu muốn luật theo giá trị.
8. Sum type ép caller xét nhánh; null không nêu rõ lý do hay hai độ dài.
9. Cặp thứ ba có tên Chi nhưng **không có điểm tại vị trí ấy**, không được mặc định là điểm 0.
10. `Optional.ofNullable(null)` cho empty; tạo `Present(value)`/`Missing` nếu null hợp lệ.
11. Thiếu có thật sự nghĩa 0 hay là chưa ghi nhận? Có yêu cầu kiểm toán nguồn dữ liệu không?
12. Lọc điểm thành `[8,9]` rồi zip tên gốc sẽ gán 9 cho Bình; đúng là zipStrict trước, filter Pair theo điểm.
13. Quan hệ tên-điểm không còn được giữ; sort nguyên record/cặp.
14. HashMap không có bảo đảm iteration alignment; dùng key chung để lookup/join hoặc sắp cùng trục khóa.
15. Join theo `orderId`; strict chỉ xác nhận size, không xác nhận identity.
16. Sau i vòng, đã tạo đúng i cặp cho prefix i; dừng ở `min(m,n)`.
17. Mỗi cặp thứ i dùng đúng A[i] đến i nhỏ hơn k; chiếu trả prefix A độ dài k.
18. Ví dụ `f(x)=x*10`, `g(s)=s.toUpperCase()`; map-before và map-after bằng nhau theo giá trị khi thuần.
19. `A=[1,2]`, `B=["x"]`: đảo zip cho `[(1,"x")]`, zip hai dãy đảo cho `[(2,"x")]`.
20. Có `min(5,3,4)=3` bộ ba; `Pair<Pair<A,B>,C>` và `Pair<A,Pair<B,C>>` cần reassociation.
21. Cặp đã materialize giữ cấu trúc/giá trị String, Integer; phần tử mutable vẫn có thể đổi nội dung.
22. Hai copy độc lập không buộc cùng revision; cần transaction snapshot hoặc publish một value snapshot nhất quán.
23. Java 17 không có `Stream.zip` chuẩn; IntStream.range hợp với List random-access, Iterator hợp cho nguồn duyệt tuần tự.
24. Chủ sở hữu resource phải đóng bằng giao thức rõ, thường `try-with-resources`; GC không là cơ chế close đáng tin.
25. Sinh cả hai bên lệch và bằng độ dài; test từng index, không chỉ size; strict phân nhánh theo length.
26. Strict báo lỗi không đủ quantity; chỉ tạo OrderLine sau validation ProductId/PositiveQuantity.
27. Slot phân biệt `Present(null)` với `Missing` nếu null là giá trị thực, và giữ nguyên trục index.
28. `2*10000+1*5000+3*8000=49000`; dùng `Math.multiplyExact`/`addExact` hoặc money type thích hợp.
29. Index-loop trên LinkedList có thể O(n²); iterator O(k), materialization O(m+n) bộ nhớ và xử lý nguồn lớn cần giới hạn.
30. Phải nêu rõ semantics, độ dài, null, snapshot sâu/nông, lỗi, side effects và resource lifecycle; không chỉ một dòng “ghép hai dãy”.

## 39. Tổng kết: Zip là phép căn chỉnh theo vị trí có chính sách rõ

~~~text
           DÃY A               DÃY B
       [a0,a1,a2,a3]          [b0,b1]
                \               /
                 \   ZIP BY i  /
                  \           /
                   v         v
                  POSITIONAL PAIRS
                         |
           +-------------+-------------+
           |             |             |
           v             v             v
        SHORTEST       STRICT        LONGEST
        min(m,n)       m == n        max(m,n)
        cắt dư         hoặc lỗi      đánh dấu thiếu
           |             |             |
           v             v             v
        prefix       toàn vẹn      đối soát/diff
        có chủ đích  có kiểm tra    có provenance

    Nếu quan hệ theo ID: JOIN BY KEY, không ZIP.
~~~

Zip là phép biến đổi hữu ích để kết hợp hai dãy **theo cùng một vị trí**, có thể dùng trong các hàm bậc cao, pipeline `map/filter/fold` và thiết kế dữ liệu bất biến. Nhưng nó chỉ đúng theo nghĩa nghiệp vụ khi **trục vị trí** của hai phía thực sự tương ứng.

**Ba chính sách phải được lựa chọn có chủ đích:**

- **Shortest** lấy \(\min(m,n)\) cặp: tiện khi chỉ cần phần chung nhưng có thể làm mất phần tử dư.
- **Strict** yêu cầu \(m=n\): giúp phát hiện lệch số phần tử và thường phù hợp với dữ liệu cần toàn vẹn, dù chưa chứng minh hai phần tử cùng index có cùng ID.
- **Longest** giữ \(\max(m,n)\) vị trí: phù hợp đối soát và hiển thị chỗ thiếu, nhưng cần kiểu biểu diễn `Missing/Present` hoặc `Optional` cùng hợp đồng null rõ ràng.

**Ghi nhớ:** Chọn chính sách **trước khi lập trình**, đặt tên API thể hiện lựa chọn ấy và kiểm thử cả hai phía lệch độ dài. Zip không phải join theo khóa; lọc/sắp riêng một bên có thể phá alignment. `List.copyOf` giúp ổn định cấu trúc sau khi copy nhưng không deep-copy phần tử hay tạo snapshot nguyên tử giữa hai nguồn. Với dữ liệu lớn hoặc I/O, cần xử lý độ phức tạp, laziness, thời điểm thất bại và quyền sở hữu resource. Một phép zip đúng về thuật toán vẫn có thể sai về nghiệp vụ nếu index không còn mang ý nghĩa tương ứng — đó là điều quan trọng nhất phải chứng minh ở ranh giới dữ liệu.









