# Thu hẹp (narrowing) và khôi phục độ chính xác khi phù hợp

Trong chương **Điểm cố định** của mô-đun **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**, chúng ta đã gặp vấn đề nền tảng của phân tích tĩnh: vòng lặp trong chương trình có thể chạy số lần không biết trước, nhưng bộ phân tích phải kết thúc và đưa ra một kết quả hữu ích. **Widening** (*mở rộng tăng tốc*) giúp tìm nhanh một xấp xỉ an toàn; đổi lại, xấp xỉ ấy đôi khi bao gồm nhiều trạng thái không thể xảy ra. **Narrowing** (*thu hẹp*) là một bước tinh chỉnh sau widening nhằm lấy lại một phần thông tin bị mất.

Bài này giải thích **khi nào narrowing có ích, nó hoạt động thế nào, làm sao vẫn bảo toàn tính đúng đắn của phân tích và tại sao không phải lúc nào cũng khôi phục được độ chính xác**. Những khái niệm này hỗ trợ mục tiêu rộng hơn của mô-đun: hiểu phân tích tĩnh mã nguồn và bytecode, luồng điều khiển/luồng dữ liệu, diễn giải trừu tượng, các quy tắc phát hiện lỗi và nguy cơ bảo mật, cách đọc *false positive*, cũng như tích hợp công cụ phân tích Java vào IDE, build và CI.

## 1. Học xong bài này cần hiểu điều gì?

Bạn nên có khả năng:

1. Phân biệt **điểm cố định chính xác**, **hậu điểm cố định** (*post-fixpoint*) và **xấp xỉ sau widening**.
2. Giải thích vì sao widening có thể biến một khoảng hữu hạn thành khoảng chứa `+∞`, dù vòng lặp thực sự bị chặn.
3. Tính một ví dụ narrowing trên miền **interval** để phục hồi cận trên bị mất.
4. Nêu điều kiện để một bước thu hẹp vẫn **sound** (bảo phủ mọi trạng thái thực theo mô hình).
5. Nhận ra những tình huống narrowing **không giúp được**, đặc biệt khi miền trừu tượng không biểu diễn được thông tin cần chứng minh.
6. Đọc cảnh báo Java phát sinh từ một xấp xỉ quá rộng và chọn cách cải thiện phù hợp trước khi sử dụng suppression.

**Ý chính:** narrowing **không chạy lại chương trình theo chiều ngược** và cũng **không “đoán” kết quả chính xác**. Nó khai thác lại hệ phương trình luồng dữ liệu sau khi widening đã tạo ra một bất biến an toàn để cải thiện bất biến đó.

## 2. Điểm cố định xuất hiện từ đâu?

Phân tích dữ liệu trên một đồ thị luồng điều khiển (*Control Flow Graph*, **CFG**) gán trạng thái trừu tượng cho các nút/cạnh. Trong một vòng lặp, trạng thái tại **đầu vòng** phụ thuộc cả trạng thái từ **trước lần lặp đầu tiên** và trạng thái sau **những lần quay lại**.

Ví dụ:

~~~java
static int loop() {
    int x = 0;
    while (x < 100) {
        x++;
    }
    return x;
}
~~~

Ta cần tìm các giá trị của `x` có thể tới đầu vòng. Với một miền trừu tượng là **khoảng số nguyên** (*interval*), ký hiệu `[a,b]` biểu diễn tất cả giá trị từ `a` đến `b`. Ở ví dụ này, nếu tính đủ chính xác, tại đầu vòng có thể gặp `x = 0,1,2,...,100`, tức khoảng `[0,100]`. Tại lệnh `return x`, giá trị là `100`.

Sơ đồ luồng điều khiển:

~~~mermaid
flowchart TD
    S["Entry: x = 0"] --> H{"Header: x < 100?"}
    H -->|Đúng| B["Body: x++"]
    B -->|Back edge| H
    H -->|Sai| X["Exit: return x"]
~~~

Tại nút `Header`, gọi `H` là khoảng trừu tượng cho `x`. Hàm truyền tổng hợp một vòng là:

\[
F(H) =
[0,0]\;\sqcup\;
\left(\left(H\;\sqcap\;[-\infty,99]\right)+1\right)
\]

Trong đó:

- `[0,0]` là giá trị `x` từ đầu phương thức trước lần lặp đầu tiên.
- `⊓ [-∞,99]` lọc nhánh mà điều kiện `x < 100` đúng.
- `+1` mô hình hóa `x++` trên thân vòng.
- `⊔` (join) gộp dòng đi vào đầu vòng với kết quả từ cạnh quay lại.

Phương trình biểu thị **tập giá trị có thể xuất hiện ở đầu vòng** theo cách trừu tượng. Bài toán cần giải là tìm trạng thái `H` sao cho những khả năng được tạo ra bởi `F(H)` đều đã được `H` bao phủ.

### 2.1. Điểm cố định và hậu điểm cố định

Với quan hệ `⊑` hiểu là **“được bao phủ bởi, chính xác hơn hoặc bằng”**, ta phân biệt:

- **Điểm cố định** (*fixpoint*): `F(H) = H`.
- **Hậu điểm cố định** theo quy ước dùng ở đây (*post-fixpoint*): `F(H) ⊑ H`. Tức áp dụng thêm một vòng không tạo ra khả năng nằm ngoài `H`.
- **Điểm cố định nhỏ nhất** (*least fixpoint*): trong các nghiệm điểm cố định theo thứ tự đang xét, chọn nghiệm nhỏ nhất; đây thường là ngữ nghĩa trừu tượng mong muốn nếu được tính với đủ độ chính xác.

Tên *pre-fixpoint/post-fixpoint* có thể được dùng theo quy ước ngược trong một số tài liệu toán học. Trong bài này, tiêu chí quan trọng là **bất đẳng thức viết tường minh `F(H) ⊑ H`**.

Một hậu điểm cố định có thể **rộng hơn** kết quả tối ưu. Chẳng hạn, cả `[0,100]` và `[0,+∞]` đều bao phủ các trạng thái thực tế tại đầu vòng; khoảng thứ hai mất nhiều độ chính xác.

## 3. Vì sao cần widening trước?

Nếu không dùng kỹ thuật tăng tốc, một cách lan truyền interval đơn giản có thể cho chuỗi:

~~~text
H0 = [0,0]
H1 = [0,1]
H2 = [0,2]
H3 = [0,3]
...
H100 = [0,100]
~~~

Đối với vòng lặp lớn hoặc không có giới hạn dễ nhận biết, số lần cập nhật có thể rất cao. Trong một miền như khoảng số nguyên toán học với cận vô hạn, có những chuỗi tăng **không bao giờ ổn định sau hữu hạn lần**. Ngay cả trên `int` Java với hữu hạn giá trị, việc mở rộng cận từng đơn vị có thể quá tốn kém.

**Widening** thường ký hiệu `▽` là toán tử tăng tốc. Một widening interval đơn giản có thể hoạt động như sau:

- Nếu cận dưới của trạng thái mới thấp hơn cận dưới trước đó, nới cận dưới thành `-∞`.
- Nếu cận trên của trạng thái mới cao hơn cận trên trước đó, nới cận trên thành `+∞`.
- Những cận không vượt giới hạn cũ được giữ lại.

Ví dụ:

\[
[0,0]\;\nabla\;[0,1] = [0,+\infty]
\]

Ở đây `[0,1]` là kết quả sau một bước truyền, còn widening cho phép nhảy thẳng tới `[0,+∞]`.

Áp dụng lại `F`:

\[
F([0,+\infty]) =
[0,0] \sqcup (([0,+\infty]\sqcap[-\infty,99])+1)
\]

\[
= [0,0]\sqcup([0,99]+1)
= [0,0]\sqcup[1,100]
= [0,100]
\]

Vì:

\[
[0,100]\;\sqsubseteq\;[0,+\infty]
\]

nên `[0,+∞]` là **hậu điểm cố định**: đủ rộng để bao phủ các kết quả tiếp theo. Tuy nhiên, nó không phải khoảng tốt nhất mà miền interval có thể biểu diễn.

### 3.1. Độ chính xác bị mất gây cảnh báo thế nào?

Giả sử phía sau vòng lặp có kiểm tra:

~~~java
int x = 0;
while (x < 100) {
    x++;
}
if (x > 100) {
    reportAnomaly(); // thực tế không tới được trong ví dụ này
}
~~~

Nếu phân tích bảo thủ sau widening chỉ biết `x ∈ [0,+∞]` ở đầu vòng, lọc nhánh thoát `x >= 100` cho `x ∈ [100,+∞]`. Điều kiện `x > 100` **chưa được loại trừ**; công cụ có thể nghĩ `reportAnomaly()` có thể được gọi, dù thực tế `x == 100` sau vòng lặp này.

Đây là tình huống **mất độ chính xác do widening** có thể gây *false positive* cho quy tắc cảnh báo liên quan đường đi. Để xác định đây thực sự là báo sai, còn phải xét ngữ nghĩa Java, mọi thao tác trong vòng và các đường thoát bất thường.

## 4. Narrowing phục hồi một phần độ chính xác

Khi đã tìm được một hậu điểm cố định an toàn `H_w`, ta có thể **đánh giá lại hàm truyền `F`** rồi dùng **narrowing** (thường ký hiệu `△` hoặc `▽̣` tùy tài liệu) để thu hẹp kết quả.

Với ví dụ:

~~~text
Sau widening:        H_w = [0,+∞]
Đánh giá lại F(H_w):       [0,100]
Sau narrowing:       H_n = [0,100]
~~~

Ở đây việc tái áp dụng điều kiện vòng `x < 100` đã cho thấy **cận trên thực sự được bảo vệ bởi điều kiện**, và narrowing dùng thông tin đó để thay `+∞` bằng `100`.

Một định nghĩa narrowing interval thường dùng để minh họa là:

- Nếu cận đang xét là `-∞`, có thể thay nó bằng cận dưới hữu hạn từ `F(H)`.
- Nếu cận đang xét là `+∞`, có thể thay nó bằng cận trên hữu hạn từ `F(H)`.
- Các cận cũ đã hữu hạn được giữ nguyên.

Với trạng thái đang xét bảo đảm `F(H) ⊑ H`, phép thu hẹp này cho:

\[
[0,+\infty]\;\triangle\;[0,100] = [0,100]
\]

Đánh giá lại:

\[
F([0,100]) = [0,100]
\]

Vậy `[0,100]` là một **điểm cố định** trong miền interval. Sau khi lọc cạnh ra khỏi vòng `x \geq 100`:

\[
[0,100] \sqcap [100,+\infty] = [100,100]
\]

Bộ phân tích giờ có thể suy ra `x == 100` tại lệnh `return x` trong ví dụ.

### 4.1. Bảng đối chiếu widening và narrowing

| Thuộc tính | Widening | Narrowing |
|---|---|---|
| Mục tiêu chính | Tăng tốc hội tụ, khống chế vòng cập nhật tăng | Phục hồi một phần độ chính xác sau mở rộng |
| Thời điểm điển hình | Trong pha tìm xấp xỉ ban đầu tại vòng lặp | Sau khi có hậu điểm cố định |
| Hướng thay đổi trạng thái | Thường mở rộng tập khả năng | Thường thu hẹp tập khả năng |
| Hậu quả nếu quá mạnh | Báo thêm các khả năng không xảy ra | Nếu thu hẹp sai có thể bỏ sót lỗi thực |
| Điều kiện cần giữ | Kết quả vẫn bao phủ trạng thái thực và thuật toán hội tụ | Không loại trạng thái thực; quy trình thu hẹp phải kết thúc |
| Kết quả bảo đảm | Xấp xỉ bảo thủ, có thể thô | Xấp xỉ không tệ hơn theo tiêu chí thiết kế; không nhất thiết tối ưu |

**Narrowing không phải phép nghịch đảo của widening.** Một lần widening có thể làm mất tương quan giữa nhiều biến, thông tin thứ tự hoặc thông tin về đường đi; phép thu hẹp không thể tự phục hồi thứ chưa được miền trừu tượng biểu diễn.

## 5. Điều kiện để narrowing vẫn sound

Khái niệm **soundness** trong phân tích tĩnh nói rằng tập trạng thái thực của chương trình được bao phủ bởi kết quả phân tích (trong mô hình và giả định đã xác định). Có thể báo thêm đường giả; nhưng không được loại bỏ một đường gây lỗi thực chỉ vì muốn trạng thái “đẹp” hơn.

Giả sử `X` là một hậu điểm cố định:

\[
F(X) \sqsubseteq X
\]

Trong trường hợp `F` **đơn điệu** trên thứ tự của miền và phản ánh đúng phương trình toàn cục, một bước thu hẹp chọn `Y` sao cho:

\[
F(X) \sqsubseteq Y \sqsubseteq X
\]

sẽ giữ được tính hậu điểm cố định. Lý do:

\[
Y\sqsubseteq X\Longrightarrow F(Y)\sqsubseteq F(X)\sqsubseteq Y
\]

Nghĩa là `F(Y) ⊑ Y`. Miễn `X` ban đầu bảo thủ và các hàm truyền sound, `Y` không loại bỏ trạng thái thực chỉ vì thu hẹp.

Đó là **một điều kiện đủ hữu ích**, không phải đặc tả duy nhất cho mọi narrowing trong mọi miền. Một narrowing thực tế còn cần **bảo đảm chuỗi giảm kết thúc** hoặc giới hạn số vòng thu hẹp. Với các miền phức tạp, công cụ có thể lựa chọn lịch narrowing, điều kiện dừng hoặc phép kết hợp đặc thù.

### 5.1. Ba lỗi thiết kế cần tránh

1. **Thu hẹp bằng trực giác:** nếu `X = [0,+∞]` thì không được tùy tiện chọn `[0,100]` chỉ vì mã có số `100` ở gần. Cần chứng minh từ transfer function và điều kiện luồng chạy rằng các giá trị lớn hơn đã bị loại tại vị trí đang xét.
2. **Thu hẹp trong bối cảnh chưa ổn định:** nếu trạng thái chưa là hậu điểm cố định, việc loại giá trị có thể bỏ sót dữ liệu xuất hiện ở những vòng lặp tiếp theo.
3. **Dùng lại một ràng buộc sau khi nó không còn đúng:** nếu biến bị gán lại, thay đổi qua alias, hoặc lời gọi có tác dụng phụ, một guard cũ có thể không còn chứng minh được cận cho giá trị tại thời điểm mới.

**Không phải cứ nhỏ hơn là đúng hơn về mặt an toàn.** Kết quả phân tích phải là một xấp xỉ hợp lệ của mọi hành vi được mô hình hóa.

## 6. Thuật toán hai pha: widening rồi narrowing

Về mặt ý tưởng, có thể triển khai hai pha trên hệ phương trình luồng dữ liệu:

1. **Pha mở rộng:** dùng transfer function, join và widening tại những điểm chọn trước (thường là đầu các vòng lặp) để thu được các trạng thái hậu điểm cố định.
2. **Pha thu hẹp:** tính lại ảnh hưởng của phương trình và dùng narrowing để thay một số xấp xỉ quá rộng bằng trạng thái hẹp hơn, đồng thời giữ tính bảo thủ và tiêu chí kết thúc.

Sơ đồ khái quát:

~~~mermaid
flowchart TD
    E["Khởi tạo từ Entry"] --> W["Pha widening trên CFG"]
    W --> Q{"Hậu điểm cố định đạt chưa?"}
    Q -->|Chưa| W
    Q -->|Rồi| N["Đánh giá lại phương trình"]
    N --> T["Narrow trạng thái ở điểm đã chọn"]
    T --> S{"Ổn định hoặc đủ ngân sách?"}
    S -->|Chưa| N
    S -->|Rồi| R["Truyền kết quả đến các nút cần cảnh báo"]
~~~

Đây là cách nhìn khái niệm. Trong bộ phân tích có nhiều vòng lặp lồng nhau, nhiều nút và liên hệ giữa các biến, việc lan truyền narrowing đúng cách đòi hỏi cập nhật các nút phụ thuộc, không chỉ sửa duy nhất một giá trị ở đầu vòng rồi dừng.

### 6.1. Pseudocode cho một phương trình vòng lặp

~~~text
H = trạng thái đầu vào của header

# Pha widening
repeat:
    candidate = F(H)
    next = widen(H, candidate)
    if next == H:
        break
    H = next

# Pha narrowing
repeat:
    candidate = F(H)
    next = narrow(H, candidate)
    if next == H:
        break
    H = next

# Kiểm tra hậu điều kiện an toàn
assert F(H) <= H
~~~

Trong thực tế, điều kiện biên/khởi tạo, thứ tự lattice và bước cập nhật phải được đặt nhất quán; không phải mọi miền dùng so sánh `<=` như số. Dòng `assert` ở đây diễn tả `F(H) ⊑ H` về mặt toán học, không phải một phép kiểm tra Java chuẩn cho mọi trạng thái trừu tượng.

Khi narrowing có thể tạo chuỗi giảm dài, công cụ có thể dùng một **giới hạn số lần** hoặc narrowing chuyên biệt. Việc kết thúc sớm cần trả về một trạng thái vẫn sound, chứ không âm thầm lấy một kết quả chưa đủ bao phủ.

## 7. Ví dụ Java chạy được: widening và narrowing trên miền interval

Đoạn dưới đây mô phỏng **riêng phương trình đầu vòng** của:

~~~java
int x = 0;
while (x < 100) {
    x++;
}
~~~

Nó dùng hai hằng `Long.MIN_VALUE` và `Long.MAX_VALUE` để tượng trưng cho `-∞` và `+∞` trong **miền số nguyên toán học minh họa**. Chúng **không phải** giá trị vô cực của Java. Phép `+1` chỉ dùng các cận nhỏ trong ví dụ; một bộ phân tích tổng quát cần xử lý số học, overflow và cận miền cẩn thận hơn.

~~~java
import java.util.Objects;

public class NarrowingDemo {
    static final long NEG_INF = Long.MIN_VALUE;
    static final long POS_INF = Long.MAX_VALUE;

    static final class Interval {
        final long low;
        final long high;

        Interval(long low, long high) {
            if (low > high) {
                throw new IllegalArgumentException("Invalid interval");
            }
            this.low = low;
            this.high = high;
        }

        @Override
        public boolean equals(Object obj) {
            if (!(obj instanceof Interval)) {
                return false;
            }
            Interval other = (Interval) obj;
            return low == other.low && high == other.high;
        }

        @Override
        public int hashCode() {
            return Objects.hash(low, high);
        }

        @Override
        public String toString() {
            String left = low == NEG_INF ? "-inf" : Long.toString(low);
            String right = high == POS_INF ? "+inf" : Long.toString(high);
            return "[" + left + ", " + right + "]";
        }
    }

    // null đại diện BOTTOM: khoảng rỗng.
    static Interval intersect(Interval a, Interval b) {
        if (a == null || b == null) {
            return null;
        }
        long lo = Math.max(a.low, b.low);
        long hi = Math.min(a.high, b.high);
        return lo > hi ? null : new Interval(lo, hi);
    }

    static Interval join(Interval a, Interval b) {
        if (a == null) return b;
        if (b == null) return a;
        return new Interval(
            Math.min(a.low, b.low),
            Math.max(a.high, b.high)
        );
    }

    static Interval addOne(Interval a) {
        if (a == null) return null;
        long lo = a.low == NEG_INF ? NEG_INF : a.low + 1;
        long hi = a.high == POS_INF ? POS_INF : a.high + 1;
        return new Interval(lo, hi);
    }

    // F(H) = [0,0] join ((H meet [-inf,99]) + 1)
    static Interval step(Interval head) {
        Interval inBody = intersect(head, new Interval(NEG_INF, 99));
        Interval backEdge = addOne(inBody);
        return join(new Interval(0, 0), backEdge);
    }

    // Widening interval cổ điển: cận đi ra ngoài -> vô cực.
    static Interval widen(Interval oldState, Interval candidate) {
        long lo = candidate.low < oldState.low ? NEG_INF : oldState.low;
        long hi = candidate.high > oldState.high
            ? POS_INF : oldState.high;
        return new Interval(lo, hi);
    }

    // Cần gọi khi candidate nằm trong oldState
    // và oldState đã là hậu điểm cố định.
    static Interval narrow(Interval oldState, Interval candidate) {
        if (candidate.low < oldState.low
                || candidate.high > oldState.high) {
            throw new IllegalStateException("Not a descending update");
        }
        long lo = oldState.low == NEG_INF
            ? candidate.low : oldState.low;
        long hi = oldState.high == POS_INF
            ? candidate.high : oldState.high;
        return new Interval(lo, hi);
    }

    public static void main(String[] args) {
        Interval head = new Interval(0, 0);

        for (int round = 1; round <= 10; round++) {
            Interval next = widen(head, step(head));
            System.out.println("Widen " + round + ": " + next);
            if (next.equals(head)) break;
            head = next;
        }

        for (int round = 1; round <= 10; round++) {
            Interval next = narrow(head, step(head));
            System.out.println("Narrow " + round + ": " + next);
            if (next.equals(head)) break;
            head = next;
        }

        Interval atExit = intersect(head, new Interval(100, POS_INF));
        System.out.println("Exit: " + atExit);
    }
}
~~~

Biên dịch và chạy bằng **JDK 11+**:

~~~bash
javac NarrowingDemo.java
java NarrowingDemo
~~~

Kết quả dự kiến:

~~~text
Widen 1: [0, +inf]
Widen 2: [0, +inf]
Narrow 1: [0, 100]
Narrow 2: [0, 100]
Exit: [100, 100]
~~~

**Cách đọc:** pha widening đạt trạng thái `[0,+∞]` sau một lần mở rộng; pha narrowing tính lại phương trình với điều kiện `x<100`, thu được `[0,100]` và ổn định. Lọc nhánh thoát `x>=100` cho `[100,100]`.

Chương trình này là **mô hình didactic**, chưa phải bộ phân tích Java tổng quát: nó không đọc source/bytecode, không tự dựng CFG, không có alias hay ngoại lệ, và chủ động giả định số học toán học có cận vô cực. Trong production, phân tích `int` phải đúng ngữ nghĩa overflow 32 bit; code cần xác định điểm widening, điều kiện biên và xử lý trạng thái rỗng trên CFG thực.

## 8. Khi nào narrowing có ích?

Narrowing hữu ích nhất khi:

- **Widening sinh cận vô hạn** dù **guard** hoặc quan hệ khác trong thân vòng có thể áp lại để thu cận hữu hạn.
- **Quy tắc kiểm tra nhạy với cận**: phát hiện index out of bounds, điều kiện không thể xảy ra, so sánh thừa hoặc đường tới sink bảo mật.
- **Miền trừu tượng có đủ sức diễn đạt** thông tin cần lấy lại: ví dụ interval có thể giữ cận trên `100`.
- **Phân tích đã có hậu điểm cố định sound**, có transfer function đơn điệu và chiến lược thu hẹp giữ tính bao phủ.
- **Lợi ích độ chính xác tương xứng chi phí** tính toán thêm, đặc biệt ở điểm vòng lặp ảnh hưởng đến nhiều cảnh báo.

### 8.1. Ví dụ đọc cảnh báo sau vòng lặp

~~~java
static void inspect() {
    int attempts = 0;
    while (attempts < 3) {
        attempts++;
    }
    if (attempts > 3) {
        logImpossiblePath();
    }
}
~~~

Phân tích interval có widening thô có thể cho `attempts ∈ [0,+∞]` ở đầu vòng, rồi `[3,+∞]` khi thoát; nó chưa chứng minh điều kiện `attempts > 3` sai. Sau narrowing, nếu thu được `[0,3]` tại đầu vòng, nhánh thoát cho `[3,3]` và loại bỏ `logImpossiblePath()`.

Ví dụ này **không chứng minh mọi vòng lặp có điều kiện so sánh đều được khôi phục chính xác**. Nếu thân vòng có cập nhật phức tạp, một phép gán bất thường hoặc lời gọi thay đổi giá trị qua alias, việc suy ra cận như trên có thể thất bại.

## 9. Khi nào narrowing không giúp hoặc không nên dùng?

### 9.1. Miền trừu tượng mất tương quan giữa nhiều biến

~~~java
int x;
int y;
if (flag) {
    x = 0;
    y = 1;
} else {
    x = 1;
    y = 0;
}
if (x == y) {
    unexpected();
}
~~~

Miền interval **độc lập** có thể mô tả `x∈[0,1]`, `y∈[0,1]`, nên tưởng `x==y` khả thi. Thực tế chỉ có các cặp `(0,1)` và `(1,0)`, vì vậy nhánh `unexpected()` không thể chạy.

Ở đây không có cận vô hạn do widening để narrowing sửa. Thông tin bị mất là **quan hệ giữa `x` và `y`**, cần miền quan hệ (*relational domain*), tập trạng thái rời rạc hoặc phân tích nhạy theo đường đi. Chạy narrowing interval nhiều lần không tự khôi phục được tương quan ấy.

### 9.2. Thiếu mô hình phương thức/thư viện

~~~java
int limit = externalService.getLimit();
while (counter < limit) {
    counter++;
}
use(counter);
~~~

Nếu không có hợp đồng hoặc thông tin đủ tin cậy về `getLimit()`, công cụ có thể không xác định được cận của `limit`. Narrowing không thể suy ra cận hữu hạn từ một API chưa có mô hình. Cần bổ sung summary, annotation, phân giải kiểu/ký hiệu và giả định rõ ràng.

### 9.3. Điều kiện vòng lặp không giới hạn biến cần theo dõi

~~~java
int x = 0;
while (service.hasMore()) {
    x++;
}
record(x);
~~~

Nếu `hasMore()` có thể luôn trả về true trong mô hình, không có lý do để thu cận trên hữu hạn của `x` trong miền số nguyên toán học. Một kết quả như `[0,+∞]` có thể là xấp xỉ hợp lý. Khi xét Java `int`, còn phải mô hình hóa tràn số; không thể khẳng định x tăng vô hạn theo nghĩa số học toán học.

### 9.4. Phân tích chưa ổn định hoặc narrowing quá mức

Một chiến lược narrowing không thích hợp có thể gây dao động, đắt đỏ hoặc **không kết thúc**. Một phép thu hẹp tự ý loại khả năng có thể gây *false negative* nghiêm trọng, đặc biệt trong bảo mật. Công cụ có thể chủ động **không dùng narrowing**, chỉ dùng một vài vòng narrowing, hoặc dùng widening có ngưỡng (*widening with thresholds*) nếu lợi ích tốt hơn chi phí.

### 9.5. Tăng độ chính xác không làm mọi cảnh báo biến mất

Ngay cả sau narrowing, trạng thái `MAYBE_NULL` hay `MAYBE_TAINTED` vẫn có thể là kết quả chính xác nhất trong miền. Nếu thật sự tồn tại một đường gây lỗi, **cảnh báo phải được giữ lại**. Mục tiêu của narrowing là **cải thiện bằng chứng**, không phải giảm số cảnh báo bằng mọi giá.

## 10. Narrowing, widening with thresholds và các chiến lược khác

Một số bộ phân tích không muốn widening nhảy quá xa tới `+∞`. Chúng sử dụng **ngưỡng** gắn với các hằng số hoặc cận liên quan trong mã:

~~~java
while (x < 100) {
    x++;
}
~~~

Thay vì widening từ `[0,0]` lên `[0,+∞]` ngay khi thấy cận tăng, có thể chọn một cận ngưỡng phù hợp rồi giữ thông tin gần `100` hơn. Đây là **widening with thresholds**, không phải narrowing: nó **thay đổi pha mở rộng ban đầu**.

So sánh:

| Chiến lược | Cách thực hiện | Lợi ích | Hạn chế |
|---|---|---|---|
| **Widening cổ điển** | Nới cận vượt trước thành vô cực | Hội tụ nhanh | Dễ mất cận hữu ích |
| **Widening với ngưỡng** | Nới tới các mốc được chọn trước khi tới vô cực | Giữ cận gần điều kiện chương trình | Cần chọn ngưỡng; không phải lúc nào đủ |
| **Widening rồi narrowing** | Đạt hậu điểm cố định trước, sau đó thu hẹp | Có thể lấy lại cận do transfer/guard xác nhận | Thêm vòng tính; không khôi phục mọi thông tin |
| **Phân tích miền quan hệ** | Giữ ràng buộc giữa nhiều biến | Giảm mất tương quan | Thường tốn bộ nhớ/thời gian hơn |
| **Path sensitivity / trace partitioning** | Tách các nhóm đường theo điều kiện | Tránh gộp những đường không tương thích | Số trạng thái có thể tăng mạnh |

Các chiến lược có thể kết hợp, nhưng cần ngân sách chạy và quy tắc dừng rõ ràng. Trong các dự án Java lớn, lựa chọn thường là sự cân bằng giữa **độ chính xác, thời gian chạy, bộ nhớ và khả năng giải thích cảnh báo**.

## 11. Phân tích nhiều vòng lặp và điểm cố định trên CFG thực

Trong chương trình thực, các vòng lặp có thể lồng nhau, có `break`, `continue`, `return`, `throw`, cạnh ngoại lệ hoặc nhiều phương thức gọi nhau. Vì thế, hệ phương trình cần giải không chỉ có một biến `H`.

Một bộ phân tích thường:

1. Xây CFG từ AST/IR hoặc bytecode JVM, xác định các điểm đầu vòng và các cạnh quay lại.
2. Gắn trạng thái trừu tượng cho mỗi nút, có thể là ánh xạ từ biến/field sang interval, nullness, tài nguyên hoặc taint.
3. Lan truyền qua hàm chuyển, gộp trạng thái ở các điểm hợp nhất và dùng widening tại những nút được chọn.
4. Sau khi có xấp xỉ ổn định, lặp lại các nút phụ thuộc để narrowing; với vòng lặp lồng nhau, cần lịch xử lý đúng quan hệ giữa các vùng mạnh liên thông (*SCC*).
5. Gắn kết quả tại vị trí cảnh báo với điều kiện nhánh và đường dữ liệu; nếu tính bảo thủ chưa đủ, báo “không xác định” thay vì khẳng định an toàn.

**Một ví dụ tự chứa không đại diện đầy đủ cho solver production.** Narrowing phải diễn ra trên toàn bộ những trạng thái phụ thuộc có liên quan, nhất là khi thu hẹp trạng thái ở đầu vòng làm thay đổi trạng thái của các câu lệnh sau vòng.

### 11.1. Mã nguồn và bytecode có gì khác?

- **Phân tích mã nguồn Java** có AST, các biểu thức điều kiện như `x<100` và vị trí lỗi rõ theo dòng/cột. Nếu dùng kiểu/ký hiệu, bộ phân tích còn cần classpath và môi trường biên dịch tương thích.
- **Phân tích bytecode** đọc chỉ thị JVM, nhánh nhảy, phép toán trên operand stack và local variables. Một vòng lặp `while` có thể trở thành các lệnh nhảy và so sánh; công cụ dựng CFG/IR rồi áp dụng cùng ý tưởng fixed point, widening và narrowing.
- Các chi tiết như `int` overflow, ngoại lệ hoặc các lời gọi thư viện phải được biểu diễn đúng **ngữ nghĩa đầu vào**. Không thể lấy các phép toán interval trên số nguyên toán học làm bằng chứng sound cho mọi phép toán Java nếu bỏ qua tràn số.

## 12. Narrowing liên quan gì đến nguy cơ bảo mật?

Trong phân tích bảo mật Java, một bộ phân tích taint có thể theo dõi đường đi từ **source** (dữ liệu không tin cậy) qua các phép truyền giá trị tới **sink** (API nhạy cảm). Widening có thể hợp nhất nhiều trạng thái để kết thúc nhanh trong các vòng lặp, dẫn tới kết luận “dữ liệu **có thể** bị taint” ở nhiều chỗ.

Narrowing đôi khi giúp loại bỏ **đường điều khiển bất khả thi** hoặc thu hẹp điều kiện số học ảnh hưởng đến sink. Ví dụ:

~~~java
static void process(String userInput) {
    int i = 0;
    while (i < 3) {
        i++;
    }
    if (i > 3) {
        sendToSensitiveApi(userInput); // đường không khả thi trong ví dụ
    }
}
~~~

Nếu phân tích interval sau widening cho rằng `i` có thể lớn hơn `3`, công cụ có thể chưa loại được đường vào `sendToSensitiveApi`. Sau narrowing đủ chính xác, điều kiện `i>3` bị bác bỏ.

Tuy nhiên:

- Narrowing **không tự chứng minh** `userInput` đã được làm sạch.
- Muốn cảnh báo nguy cơ thật, cần phân giải ký hiệu của `sendToSensitiveApi`, mô hình hóa source/sink và phép truyền dữ liệu.
- Nếu sink vẫn khả thi trên một nhánh khác, thu hẹp một cận của `i` không làm nguy cơ biến mất.
- Nếu mất thông tin do reflection, alias, đa luồng hoặc thư viện chưa có mô hình, narrowing không tự sửa được thiếu sót đó.

**Không nên dùng narrowing như một biện pháp “ẩn” cảnh báo bảo mật.** Nó chỉ đáng tin khi loại bỏ được các đường giả bằng một chứng minh hoặc xấp xỉ an toàn.

## 13. Đọc cảnh báo do widening quá thô

Một cảnh báo minh họa:

~~~text
LoopCheck.java:18
POSSIBLY_REACHABLE_BRANCH:
The condition x > 100 may be true.
Abstract state at loop exit: x in [100, +inf]
~~~

Để đánh giá, cần hỏi:

1. **Đường vào và điều kiện vòng lặp có đầy đủ không?** Kiểm tra các cạnh `break`, `continue`, `return`, ngoại lệ và thứ tự cập nhật.
2. **Cận vô hạn xuất phát từ đâu?** `[100,+∞]` có thể đến từ widening ở đầu vòng; nó không nhất thiết phản ánh giá trị thực.
3. **Có thông tin nào trong transfer hoặc guard giúp thu cận?** Nếu thân chỉ `x++` dưới điều kiện `x<100`, narrowing có thể phục hồi cận; nếu có lời gọi thay đổi giá trị không biết trước, chưa chắc.
4. **Công cụ có thực hiện narrowing hoặc widening với ngưỡng không?** Khả năng tùy phiên bản, rule và cấu hình. Không được suy đoán một công cụ cụ thể luôn dùng kỹ thuật này.
5. **Kết quả sau tinh chỉnh có còn bảo thủ không?** Tính đúng đắn quan trọng hơn việc xóa cảnh báo. Nếu không đủ bằng chứng, giữ cảnh báo có điều kiện và ghi rõ độ chắc chắn.

Một *false positive* thường bắt nguồn từ xấp xỉ quá rộng, đường đi không khả thi hoặc mô hình thư viện thiếu chính xác. Còn *false negative* có thể xuất hiện khi bộ phân tích sai ngữ nghĩa, bỏ qua cạnh CFG hoặc thu hẹp thiếu cơ sở.

### 13.1. Tích hợp vào IDE, build và CI

- **IDE:** ưu tiên kết quả nhanh và giải thích được. Nếu phân tích tại thời điểm gõ mã chưa có đủ classpath/kiểu, hiển thị độ không chắc chắn thay vì coi mọi nhánh là đã được chứng minh.
- **Build:** chạy bộ phân tích với đúng JDK, bytecode và dependencies. Cấu hình miền trừu tượng, timeout, widening/narrowing nếu công cụ cho phép; xem chi phí trên codebase thực.
- **CI:** áp dụng ruleset tái lập, ưu tiên lỗi mới và vấn đề nghiêm trọng, lưu đường chứng cứ/cận trừu tượng khi có. Nếu bật narrowing làm giảm cảnh báo, cần kiểm tra đó là kết quả chính xác hơn chứ không phải cấu hình loại bỏ dữ kiện.
- **Review:** tái dựng nguyên nhân cận vô hạn, xem điều kiện thoát vòng lặp, đánh giá liệu kết quả tinh chỉnh có bao phủ mọi đường. Với cảnh báo không chắc chắn, dùng review/kiểm thử bổ sung và suppression có lý do, phạm vi hẹp nếu cần.

Các công cụ Java như PMD, Error Prone, SpotBugs hoặc những bộ phân tích bảo mật chuyên dụng có năng lực phân tích khác nhau theo rule và phiên bản; **không thể mặc định mọi công cụ cung cấp narrowing có thể cấu hình**. Tài liệu công cụ và bằng chứng từ kết quả chạy cụ thể là nguồn xác minh thực tế.

## 14. Bài tập tự kiểm tra

### Bài 1. Xác định mất độ chính xác

~~~java
int x = 0;
while (x < 5) {
    x++;
}
return x;
~~~

Giả sử widening tại đầu vòng cho `[0,+∞]`. Tính `F([0,+∞])` với guard `x<5` và phép tăng `x++`. Narrowing có thể phục hồi khoảng nào tại đầu vòng? Kết quả ở nhánh thoát là gì?

### Bài 2. Hậu điểm cố định hay điểm cố định?

Cho `F([0,+∞]) = [0,10]` trong thứ tự interval theo bao hàm.

**Hỏi:** `[0,+∞]` là điểm cố định hay hậu điểm cố định? Từ đó có thể kết luận rằng `[0,10]` chắc chắn là nghiệm điểm cố định không?

### Bài 3. Soundness của một lần thu hẹp

Giả sử `F` đơn điệu và `F(X) ⊑ X`. Một phép narrowing trả về `Y` thỏa `F(X) ⊑ Y ⊑ X`.

**Hỏi:** Vì sao `Y` vẫn là hậu điểm cố định? Điều gì sai nếu chọn `Y` nhỏ hơn `F(X)` mà không có bằng chứng?

### Bài 4. Narrowing có sửa được tương quan không?

~~~java
int a, b;
if (flag) {
    a = 2;
    b = 3;
} else {
    a = 3;
    b = 2;
}
if (a == b) {
    error();
}
~~~

**Hỏi:** Sau khi hợp nhất, miền interval độc lập biết gì về `a`, `b`? Narrowing interval tự loại được nhánh `a==b` không? Nên chọn cơ chế khác nào?

### Bài 5. Cân nhắc chiến lược

Một bộ phân tích trên dự án Java lớn gặp nhiều false positive về chỉ số mảng sau vòng lặp; widening đưa các khoảng `[0,n]` thành `[0,+∞]`. Có nhiều vòng lặp lồng nhau và nguồn thời gian CI hạn chế.

**Hỏi:** Nêu hai cách cải thiện, đánh đổi của chúng và điều phải kiểm tra trước khi kết luận cảnh báo đã biến mất an toàn.

### Bài 6. Giải thích cảnh báo bảo mật

Một cảnh báo taint xuất hiện chỉ trên nhánh `if (count > 100)` sau vòng lặp `count = 0; while (count < 100) count++;`.

**Hỏi:** Bước narrowing interval có thể giúp gì? Những yếu tố nào ngoài interval vẫn cần xét trước khi phân loại cảnh báo là false positive?

### Gợi ý đáp án

1. Lọc `[0,+∞]` với `x<5` được `[0,4]`; tăng một được `[1,5]`; join `[0,0]` cho `[0,5]`. Narrowing có thể cho `[0,5]` ở đầu vòng; nhánh thoát `x>=5` cho `[5,5]`.
2. `[0,+∞]` là **hậu điểm cố định** vì `F(X) ⊑ X`, chưa phải điểm cố định do `F(X) ≠ X`. Không thể từ một phép tính đơn lẻ suy ra `F([0,10])=[0,10]`; cần tính/kiểm chứng lại.
3. Vì `Y ⊑ X` nên đơn điệu cho `F(Y) ⊑ F(X) ⊑ Y`; vậy `Y` là hậu điểm cố định. Nếu `Y` không bao phủ `F(X)`, những trạng thái phát sinh trong một bước truyền có thể bị loại, làm mất soundness.
4. Miền interval có thể cho `a,b∈[2,3]`, vẫn cho phép ảo `a=b`. Narrowing interval không tự giữ tương quan. Dùng phân tích nhạy theo đường đi, miền quan hệ hoặc tập cặp giá trị có thể hữu ích.
5. Có thể dùng **widening với ngưỡng** hoặc **narrowing có giới hạn số lượt** tại các điểm vòng lặp quan trọng. Cả hai tăng độ chính xác có điều kiện nhưng có chi phí hoặc yêu cầu chính sách chọn cận. Kiểm tra CFG, overflow, alias, ngoại lệ và hậu điểm cố định sound trước khi gỡ cảnh báo.
6. Narrowing có thể phục hồi `count==100` sau vòng và chứng minh `count>100` sai. Còn phải kiểm tra các đường bất thường, giá trị bị sửa qua những lệnh khác, kiểu/ký hiệu API sink, nguồn taint, mô hình thư viện và tính khả thi của đường báo.

## 15. Những điều cần nhớ

- **Widening** ưu tiên hội tụ và có thể tạo xấp xỉ rộng như `[0,+∞]`.
- **Narrowing** được áp dụng sau khi có xấp xỉ hậu điểm cố định sound, nhằm giảm mất độ chính xác mà vẫn bao phủ mọi trạng thái thật theo mô hình.
- Trong ví dụ `x=0; while (x<100) x++;`, widening có thể cho `[0,+∞]` ở đầu vòng; narrowing dùng lại guard để thu được `[0,100]`, rồi xác định `x==100` ở nhánh thoát.
- Narrowing **khác join, meet và widening**, không phải phép nghịch đảo, và có thể không cải thiện kết quả nếu miền không chứa thông tin cần thiết.
- Độ chính xác còn phụ thuộc **kiểu/ký hiệu, CFG, hàm chuyển, alias, ngoại lệ, ngữ nghĩa overflow và mô hình thư viện**.
- Khi đánh giá false positive, cần giải thích **cận quá rộng đến từ đâu** và **bằng chứng nào cho phép thu hẹp**, thay vì loại bỏ cảnh báo theo trực giác.

Câu hỏi quan trọng nhất khi thấy một cảnh báo do phân tích vòng lặp là: **“Bất biến sau widening đã đủ an toàn chưa, và liệu một bước narrowing có thể dùng lại điều kiện/transfer để thu hẹp nó mà không bỏ sót trạng thái thật?”**
