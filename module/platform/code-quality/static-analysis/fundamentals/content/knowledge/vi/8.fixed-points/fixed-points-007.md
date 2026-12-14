# Mở rộng (widening) để hỗ trợ hội tụ trên miền có chuỗi tăng vô hạn

Trong **phân tích tĩnh**, nhiều bài toán về luồng điều khiển, luồng dữ liệu và diễn giải trừu tượng được giải bằng cách truyền thông tin qua đồ thị luồng điều khiển (CFG) cho đến khi kết quả **ổn định**. Điểm ổn định này liên quan tới **điểm cố định** (*fixed point*). Nhưng nếu miền trừu tượng có những chuỗi phần tử tăng không có điểm kết thúc sau hữu hạn bước, việc lặp bằng phép hợp (*join*) có thể không dừng. **Mở rộng** (*widening*) là một kỹ thuật cố ý làm giảm độ chính xác của một số trạng thái để thúc đẩy hội tụ.

Bài học thuộc chương **Điểm cố định** của module `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS`. Nội dung đặt widening trong bối cảnh các công cụ phân tích mã nguồn/bytecode Java: công cụ phải tính trạng thái của biến qua nhánh, vòng lặp và lời gọi, rồi áp dụng các quy tắc như kiểm tra giá trị số, nullness hay luồng dữ liệu bảo mật. Hiểu widening giúp giải thích vì sao một cảnh báo có thể xuất hiện do trạng thái bị nới rộng, cách phân biệt false positive với lỗi thực và cách đánh giá độ sâu phân tích khi tích hợp công cụ vào IDE, build, CI.

**Mục tiêu học tập:** sau bài, bạn có thể giải thích vì sao chuỗi tăng vô hạn gây khó cho thuật toán tìm điểm cố định; phát biểu yêu cầu cơ bản của widening; tính widening trên miền khoảng; phân biệt điểm cố định và **điểm sau cố định** (*post-fixpoint*); nêu cách trì hoãn widening, dùng ngưỡng (*thresholds*) và thu hẹp (*narrowing*); đồng thời phân tích ảnh hưởng của lựa chọn này đến cảnh báo Java.

## 1. Vì sao bài toán luồng dữ liệu cần điểm cố định?

Một chương trình có vòng lặp đưa luồng điều khiển từ cuối thân vòng về một điểm đã từng phân tích. Khi thông tin ở đầu vòng thay đổi, công cụ phải đánh giá lại thân vòng, rồi truyền kết quả trở lại. Không thể bảo đảm trạng thái cuối cùng chỉ bằng một lượt duyệt từ đầu đến cuối mã nguồn.

Xét vòng lặp mang tính khái niệm trên **số nguyên toán học không giới hạn**, không phải Java `int`:

```text
i := 0
while i < n:
    i := i + 1
```

Ở đây `n` là số nguyên không âm chưa biết. Tại đầu vòng lặp, các khả năng của `i` gồm 0, 1, 2, ... tùy đầu vào `n`. Một bộ phân tích dùng **miền khoảng** (*interval domain*) có thể xấp xỉ các giá trị đó thành `[0,+∞]`.

Cho một trạng thái trừu tượng `X` tại đầu vòng, đặt:

- `I = [0,0]`: trạng thái từ điểm vào, sau phép gán `i := 0`.
- `T(X)`: trạng thái chảy **qua điều kiện vào thân vòng** và phép tăng `i := i + 1`, rồi quay lại đầu vòng.
- `F(X) = I ⊔ T(X)`: tổng hợp luồng vào ban đầu và luồng quay lại.

Một bất biến ở đầu vòng cần chứa mọi trạng thái mà `F` sinh ra. Ta thường khởi đầu tại `⊥` (chưa có trạng thái khả thi), rồi lặp:

\[
X_0=\bot,\qquad X_{k+1}=F(X_k)
\]

Ở cách diễn giải *may-analysis*, thứ tự `a \sqsubseteq b` nghĩa là `a` đại diện **không nhiều khả năng hơn** `b`. Nếu `F` đơn điệu, dãy lặp từ đáy là dãy tăng:

\[
X_0\sqsubseteq X_1\sqsubseteq X_2\sqsubseteq\cdots
\]

Với mô hình đơn giản trên, các trạng thái có thể diễn tiến:

```text
X0 = ⊥
X1 = [0,0]
X2 = [0,1]
X3 = [0,2]
X4 = [0,3]
...
```

Mỗi bước cung cấp thêm một giá trị đầu vòng có thể đạt tới. Khi `n` không có cận trên chung cho mọi lần chạy, **không có số bước hữu hạn** nào trong cách tính trên đủ để đi hết dãy `[0,0] ⊑ [0,1] ⊑ [0,2] ⊑ ...`.

Điểm quan trọng: tập hợp tất cả khả năng đã được xấp xỉ gọn bằng `[0,+∞]`, nhưng phép tăng cận trên **từng đơn vị** có thể không bao giờ chạm ký hiệu `+∞` nếu chỉ dùng join thông thường.

## 2. Miền khoảng có chuỗi tăng vô hạn

Miền khoảng trừu tượng có dạng:

\[
D=\{\bot\}\cup\{[l,u]\mid l\le u,\ l,u\in\mathbb{Z}\cup\{-\infty,+\infty\}\}
\]

Các khoảng hợp lệ phải có thứ tự cận thích hợp; `⊥` đại diện tập rỗng. Với thứ tự theo bao hàm tập giá trị cụ thể:

\[
[l_1,u_1]\sqsubseteq[l_2,u_2]
\iff l_2\le l_1\ \land\ u_1\le u_2
\]

Một phần tử lớn hơn bao trùm **nhiều giá trị có thể xảy ra hơn**, tức thường **ít chính xác hơn**. Phép join hai khoảng là khoảng nhỏ nhất bao cả hai:

\[
[l_1,u_1]\sqcup[l_2,u_2]
=
[\min(l_1,l_2),\max(u_1,u_2)]
\]

Ví dụ `[0,3] ⊔ [0,4] = [0,4]`. Từ đó có chuỗi:

\[
[0,0]\sqsubset[0,1]\sqsubset[0,2]\sqsubset\cdots
\]

Đây là **chuỗi tăng vô hạn** (*infinite ascending chain*). Nó khác với “một giá trị nguyên tăng vô hạn khi chương trình chạy”: ngay cả khi mỗi lần chạy thực tế kết thúc, phân tích **tập hợp mọi đầu vào** vẫn có thể tạo chuỗi xấp xỉ dài vô hạn.

Ở các miền có **chiều cao hữu hạn** (*finite height*), ví dụ miền nullness bốn giá trị, phép lặp đơn điệu trên CFG hữu hạn sẽ ổn định sau hữu hạn lần tăng trạng thái. Với miền khoảng có cận vô hạn, không thể dựa vào điều kiện đó. Widening giải quyết vấn đề hội tụ bằng cách chủ động chọn một trạng thái bao quát hơn.

### Có cần widening với Java `int` hữu hạn không?

Java `int` có số lượng giá trị hữu hạn, nên một mô hình chính xác chỉ gồm các giá trị `int` cũng không thể có chuỗi tăng **thực sự vô hạn**. Tuy nhiên, số trạng thái hoặc độ cao của miền có thể quá lớn cho thời gian build/CI. Hơn nữa, nhiều miền interval sử dụng cận trên **số nguyên toán học mở rộng** và phải mô hình hóa overflow riêng. Do đó widening vẫn hữu ích để đạt hội tụ nhanh, ngay cả khi miền giá trị runtime là hữu hạn.

**Điều kiện bắt buộc về soundness:** Java `int` cộng có thể tràn và quay sang số âm. Nếu analyzer dùng khoảng toán học và giả định phép cộng **không tràn** khi thực tế có thể tràn, kết quả có thể thiếu trạng thái thực. Widening không sửa được một transfer function vốn đã mô hình hóa sai phép toán Java.

## 3. Widening là gì và cần đáp ứng điều gì?

Ký hiệu widening bằng `▽`:

\[
x\nabla y
\]

Đọc là “mở rộng trạng thái `x` dựa trên thông tin mới `y`”. Khác với join, widening có thể **nhảy qua** nhiều phần tử trung gian để tới một trạng thái đủ rộng giúp thuật toán dừng.

Với thứ tự *may* đang dùng, một widening điển hình cần thỏa:

1. **Bao quát đầu vào:** `x \sqsubseteq x \nabla y` và `y \sqsubseteq x \nabla y`. Kết quả không được loại bỏ khả năng đã biết từ `x` hoặc `y`.
2. **Bảo đảm ổn định cho cách lặp widening thích hợp:** với một dãy thông tin đầu vào tăng, chuỗi được cập nhật bằng widening phải ổn định sau hữu hạn bước.

Widening không nhất thiết bằng cận trên nhỏ nhất. Thực tế:

\[
x\sqcup y\ \sqsubseteq\ x\nabla y
\]

khi cả hai toán tử và thứ tự thỏa điều kiện nêu trên. Kết quả widening có thể **thô hơn join** đáng kể.

Một sơ đồ lặp thường thấy ở **đầu vòng lặp** là:

```text
current := abstract_initial_state
repeat:
    candidate := current JOIN transfer_through_loop(current)
    next := current WIDEN candidate
until next == current
```

Giả mã chỉ minh họa cơ chế: ở phân tích CFG thực tế, `candidate` còn tổng hợp những cạnh tiền nhiệm khác và trạng thái tại nhiều basic block. Bộ phân tích thường dùng **worklist** và chỉ áp widening tại một số điểm chọn lọc, chẳng hạn loop headers.

**Widening không phải “đoán kết quả để thoát vòng”.** Nó là một toán tử trên **miền trừu tượng**, được thiết kế để vừa bao quát những khả năng cần giữ, vừa ổn định được theo thuật toán đã chọn. Nếu làm quá hẹp dẫn đến mất một trạng thái runtime hợp lệ, phân tích có thể không sound.

## 4. Widening tiêu chuẩn trên miền khoảng

Một widening interval cổ điển, ký hiệu `[l_1,u_1] ▽ [l_2,u_2]`, giữ một cận khi thông tin mới **không vượt cận cũ**, và nhảy tới vô hạn khi cận bị nới ra:

\[
[l_1,u_1]\nabla[l_2,u_2]
=
[L,U]
\]

Trong đó:

\[
L=
\begin{cases}
l_1 & \text{nếu }l_2\ge l_1\\
-\infty & \text{nếu }l_2<l_1
\end{cases}
\qquad
U=
\begin{cases}
u_1 & \text{nếu }u_2\le u_1\\
+\infty & \text{nếu }u_2>u_1
\end{cases}
\]

Giả sử `x` trước đó có khoảng `[0,0]`, kết quả tính mới là `[0,1]`:

\[
[0,0]\nabla[0,1]=[0,+\infty]
\]

Giải thích: cận dưới không giảm nên giữ `0`; cận trên tăng từ `0` lên `1` nên nhảy lên `+∞`. Một lần mở rộng đã bao phủ tất cả các cận trên có thể xuất hiện trong chuỗi `[0,1]`, `[0,2]`, `[0,3]`, ...

### Bảng tính ví dụ

| Trạng thái cũ | Trạng thái mới | Kết quả widening | Lý do |
| --- | --- | --- | --- |
| `[0,0]` | `[0,1]` | `[0,+∞]` | Cận trên tăng |
| `[2,8]` | `[1,8]` | `[-∞,8]` | Cận dưới giảm |
| `[2,8]` | `[2,10]` | `[2,+∞]` | Cận trên tăng |
| `[-5,5]` | `[-3,4]` | `[-5,5]` | Khoảng mới nằm trong khoảng cũ |
| `[0,+∞]` | `[0,100]` | `[0,+∞]` | Thông tin mới không khiến widening thu hẹp |

Bảng dùng widening chuẩn và giả định cả hai toán hạng là khoảng hợp lệ. Với `⊥`, triển khai cần quy tắc riêng, thường chọn `⊥ ▽ x = x` để tránh nới rộng không cần thiết ngay khi bắt đầu.

### Vì sao kết quả rộng hơn là chủ đích?

Giá trị `[0,+∞]` bao phủ cả 0, 1, ..., nên không đánh mất các trạng thái của chuỗi trên trong mô hình số nguyên toán học. Nhưng nếu chương trình thật chỉ tạo `[0,100]`, widen có thể chứa cả 1.000.000 dù giá trị ấy **không bao giờ xuất hiện**. Đó là chi phí về độ chính xác, thường được chấp nhận để giải bài toán hội tụ.

Một số bộ phân tích không dùng đúng công thức widening interval trên: có thể dùng miền số khác, ngưỡng, chính sách mở rộng từng biến hoặc chiến lược riêng. Không nên suy ra quy tắc thực thi của một engine chỉ từ tên “widening”.

## 5. Điểm sau cố định: kết quả hội tụ có ý nghĩa gì?

Khi giải phương trình `X = F(X)` bằng lặp và widening, kết quả cuối `X_w` có thể không phải **điểm cố định chính xác** hay **điểm cố định nhỏ nhất** của `F`. Điều cần bảo đảm trong hướng phân tích đang xét là một **điểm sau cố định**:

\[
F(X_w)\sqsubseteq X_w
\]

Tức là: nếu lấy trạng thái đã tính, cho đi qua một vòng phân tích nữa, mọi khả năng mới vẫn **nằm trong** trạng thái hiện có. Khi trạng thái đầu vào được bao phủ và transfer function sound, `X_w` có thể dùng làm một **bất biến trừu tượng** cho các điểm CFG liên quan.

Phân biệt ba phát biểu:

- **Điểm cố định:** `F(X)=X`.
- **Điểm sau cố định theo thứ tự đang dùng:** `F(X)\sqsubseteq X`; `X` có thể chứa cả những khả năng dư thừa.
- **Điểm cố định nhỏ nhất:** nghiệm nhỏ nhất theo `⊑` trong số các nghiệm cố định, lý tưởng cho phân tích may khi bảo toàn mô hình đã chọn; có thể tốn thời gian hoặc khó đạt trực tiếp.

**Ví dụ:** giả sử khoảng thật sự cần ở đầu một vòng là `[0,100]`, nhưng widening cho `X_w=[0,+∞]`. Nếu `F([0,+∞])=[0,100]`, thì `F(X_w)\sqsubseteq X_w`, nên `X_w` là điểm sau cố định, **không phải** điểm cố định vì hai vế khác nhau.

Kết quả như vậy vẫn có thể **an toàn về bao phủ**; nó chỉ chưa đủ chính xác để suy luận mọi thuộc tính. Khi báo cáo một cảnh báo do `[0,+∞]`, đừng viết rằng chương trình “chắc chắn đạt vô hạn”; điều đó nhầm một giá trị trừu tượng với hành vi runtime.

## 6. Ví dụ Java: vòng lặp có giới hạn nhưng widening vẫn nới quá rộng

Xét phương thức Java độc lập sau:

```java
static int boundedCount(int limit) {
    if (limit < 0 || limit > 100) {
        throw new IllegalArgumentException("limit must be 0..100");
    }

    int i = 0;
    while (i < limit) {
        i++;
    }
    return i;
}
```

Với mọi lần gọi **trả về bình thường**, `limit` nằm trong `[0,100]`, `i` bắt đầu từ 0, được tăng cho đến khi bằng `limit`. Không có overflow `int`: `i` không vượt 100. Ở đầu vòng lặp, một invariant khoảng chính xác theo từng biến là:

\[
i\in[0,100]
\]

Nếu analyzer không tự nhận ra giới hạn này ngay, nó có thể tính trạng thái đầu vòng qua nhiều lần join. Bỏ qua thông tin về `limit` trong những lượt đầu để minh họa:

| Lượt lan truyền | Khoảng đầu vòng nếu chỉ dùng join | Widening sớm từ khoảng trước |
| --- | --- | --- |
| Bắt đầu | `[0,0]` | `[0,0]` |
| Sau đường quay lại đầu tiên | `[0,1]` | `[0,+∞]` |
| Sau lượt tiếp theo | `[0,2]` | `[0,+∞]` |
| Tiếp tục | `[0,3]`, ... | Vẫn `[0,+∞]` |

Vì điều kiện `i < limit` và `limit ≤ 100`, **bộ lọc nhánh** đủ chính xác có thể thu được thông tin đầu thân vòng `i ∈ [0,99]` và sau `i++` là `i ∈ [1,100]`. Nhưng nếu analyzer áp widening sớm tại đầu vòng, nó vẫn có thể giữ `[0,+∞]` sau khi trạng thái ổn định.

Ta có thể thấy cái giá: widening nhanh chóng giúp thuật toán dừng nhưng giữ một cận trên quá lớn, khiến việc kiểm tra những điều kiện dựa vào `i ≤ 100` cần thêm xử lý.

### Đường đi cụ thể và đường đi trừu tượng

Trong Java, `i` không thực sự bằng `+∞`. Ký hiệu `+∞` là **cận của một miền toán học**, bao phủ các giá trị rất lớn và thể hiện việc không theo dõi được một cận hữu hạn. Nếu phân tích ra kết quả đó, nguyên nhân có thể là **widening làm mất thông tin**, không phải chương trình có vòng lặp vô hạn.

Từ trường hợp này, các cách cải thiện đáng cân nhắc là **trì hoãn widening**, **widening có ngưỡng**, hoặc **narrowing sau hội tụ**.

## 7. Ba kỹ thuật giảm mất độ chính xác

### 7.1. Trì hoãn widening (*delayed widening*)

Thay vì áp dụng `▽` ngay lần đầu cận tăng, analyzer cho phép một số lần join bình thường:

```text
for each selected loop header:
    if number_of_updates < delay_budget:
        next = old JOIN candidate
    else:
        next = old WIDEN candidate
```

Giả sử cho phép ba lượt tăng trước khi mở rộng, có thể quan sát `[0,0]` → `[0,1]` → `[0,2]` → `[0,3]` rồi mới nhảy lên `[0,+∞]`. Trì hoãn đôi khi đủ để gặp một điều kiện chặn và giữ cận hữu hạn; cũng có thể **không cải thiện gì** nếu cần rất nhiều lượt.

Đây là một lựa chọn chi phí/độ chính xác, không phải bảo đảm rằng cứ tăng số lần trì hoãn sẽ tìm được bất biến tối ưu.

### 7.2. Widening có ngưỡng (*widening with thresholds*)

Thay vì nhảy ngay tới vô hạn khi cận tăng, có thể dùng một tập ngưỡng hữu hạn đã chọn, ví dụ:

```text
T = { -∞, 0, 1, 10, 100, +∞ }
```

Khi cận trên tăng, widening chọn **ngưỡng gần nhất không nhỏ hơn cận trên mới**; khi cận dưới giảm, chọn ngưỡng gần nhất không lớn hơn cận dưới mới. Nếu giữ các ngưỡng theo thứ tự và tập ngưỡng hữu hạn, thao tác có thể đạt hội tụ qua số bước hữu hạn.

Ví dụ xét dãy candidate tăng:

```text
old = [0,0],   candidate = [0,1]  -> [0,1]
old = [0,1],   candidate = [0,2]  -> [0,10]
old = [0,10],  candidate = [0,11] -> [0,100]
```

Nếu thân vòng thực sự bị chặn ở 100, khoảng `[0,100]` có thể ổn định mà không nhảy lên `[0,+∞]`. Tuy nhiên, khi candidate vượt ngưỡng 100, cận trên sẽ nhảy lên `+∞`.

Nguồn ngưỡng có thể là hằng số trong điều kiện, giới hạn mảng hoặc giá trị do cấu hình analyzer cung cấp. Trong thực hành, chọn ngưỡng không hợp lý có thể **tăng số bước hội tụ**, ít cải thiện độ chính xác hoặc khiến kết quả thay đổi theo biểu thức trong mã.

Một thiết kế widening theo ngưỡng vẫn phải đáp ứng **bao phủ đầu vào** và **hội tụ**; tập ngưỡng vô hạn hoặc quy tắc nhảy thiếu kiểm soát có thể làm mất tính chất mong muốn.

### 7.3. Narrowing: thu hẹp sau khi đã ổn định

Sau khi widening cho một điểm sau cố định rộng, ta có thể dùng **narrowing** để kiểm tra những ràng buộc đã biết và thu hẹp xấp xỉ mà vẫn giữ tính an toàn. Ví dụ với `boundedCount`:

\[
X_w=[0,+\infty]
\]

Nếu transfer function của toàn bộ đầu vòng, kết hợp điều kiện `0 \le limit\le 100` và `i<limit`, cho:

\[
F(X_w)=[0,100]
\]

thì một lượt thu hẹp phù hợp có thể thu được `[0,100]`. Sau đó phải kiểm tra kết quả vẫn bao phủ mọi trạng thái đạt được và các nghĩa vụ của phân tích. Không thể tùy tiện lấy một khoảng nhỏ vì “trông hợp lý”; bước narrowing phải là phép toán của miền/thuật toán bảo toàn tính đúng đắn tương ứng.

**Narrowing không phải phép đảo của widening.** Thông tin đã bị mất có thể không được phục hồi nếu miền không biểu diễn được tương quan cần thiết hoặc transfer function thiếu mô hình. Một analyzer cũng có thể giới hạn số lượt narrowing để bảo vệ thời gian chạy.

### So sánh

| Kỹ thuật | Khi sử dụng | Lợi ích chính | Rủi ro/chi phí |
| --- | --- | --- | --- |
| **Widening sớm** | Khi loop header bắt đầu tăng | Hội tụ nhanh | Dễ nhảy tới cận rất rộng |
| **Delayed widening** | Cho phép vài lượt join trước | Giữ thêm thông tin ban đầu | Tốn thêm lượt; vẫn có thể rơi vào `⊤` |
| **Widening thresholds** | Có tập mốc hữu hạn hữu ích | Có thể giữ giới hạn nghiệp vụ/điều kiện vòng | Cần chọn mốc; ảnh hưởng kết quả và thời gian |
| **Narrowing** | Sau khi đã đạt điểm sau cố định | Có thể khôi phục ràng buộc và giảm cảnh báo | Cần phép thu hẹp phù hợp; không luôn lấy lại thông tin |

## 8. Widening đặt ở đâu trong CFG?

Không nhất thiết áp widening cho mọi phép join. Trên một CFG không có chu trình, thông tin có thể truyền theo thứ tự topo với số lượt hữu hạn. Khó khăn hội tụ thường xuất hiện tại **vòng lặp** hoặc cấu trúc gọi đệ quy.

Một công cụ thường chọn **điểm widening** như **loop header**, hoặc một tập nút cắt mọi chu trình (*cutpoints*). Với nhiều vòng lồng nhau, lựa chọn thứ tự phân tích các vòng và vị trí widening có thể ảnh hưởng tốc độ và độ chính xác.

```mermaid
flowchart TD
    A[Entry: khởi tạo trạng thái] --> B{Loop header}
    B -->|Điều kiện đúng| C[Transfer qua thân vòng]
    C --> D[Join trạng thái quay lại]
    D --> E[Widening tại header]
    E --> B
    B -->|Điều kiện sai| F[Phân tích đường thoát]
    F --> G[Kiểm tra cảnh báo / kết luận]
```

Sơ đồ biểu diễn **luồng tính của analyzer** ở mức khái niệm; khi triển khai, worklist thường cập nhật dữ liệu ở header rồi đẩy successor cần phân tích lại, thay vì chạy lần lượt các khối đúng như một chương trình điều khiển duy nhất.

### Ảnh hưởng của thứ tự worklist

Hai cách xếp lịch có thể truyền các trạng thái trung gian khác nhau tới một điểm widening trước khi hội tụ. Vì widening **không nhất thiết có các tính chất đại số giống join**, kết quả cuối có thể phụ thuộc vào thứ tự xử lý, điểm đặt widening và chính sách trì hoãn. Các công cụ cố gắng chọn lịch ổn định và có thể lặp lại; một thay đổi nhỏ về cấu hình hoặc phiên bản analyzer đôi khi làm thay đổi số cảnh báo mà không phải ứng dụng đổi hành vi.

## 9. Soundness, điểm sau cố định và phản ví dụ: đừng nhầm

Một kết quả widening được xem là hữu ích cho phân tích sound khi:

1. **Miền và phép trừu tượng** biểu diễn đúng loại trạng thái được xét.
2. **Transfer function** bao phủ hành vi của lệnh Java/bytecode, bao gồm overflow, ngoại lệ hoặc side effect liên quan.
3. **Widening** không bỏ mất trạng thái đã được bao phủ bởi đầu vào.
4. **Trạng thái kết thúc** đã đạt điều kiện ổn định cần thiết, thường là điểm sau cố định của hệ phương trình phân tích.
5. **Điểm vào** và các giả định về thư viện, framework được xác định đúng.

Nếu các điều kiện đó giữ, trạng thái trừu tượng rộng hơn vẫn có thể chứng minh một thuộc tính an toàn: ví dụ nếu interval của mẫu số **không chứa 0**, thì phép chia không gặp lỗi chia cho 0 từ mẫu số đó trong các đường được mô hình hóa.

Ngược lại, nếu interval **chứa 0** sau widening, ta chỉ biết **không loại trừ khả năng chia cho 0**. Đây có thể là true positive hoặc false positive. Cảnh báo **không chứng minh** tồn tại đầu vào cụ thể làm mẫu số bằng 0.

Ví dụ:

```java
static int reciprocalBase(int limit) {
    if (limit < 1 || limit > 100) {
        throw new IllegalArgumentException();
    }

    int x = 1;
    while (x < limit) {
        x++;
    }
    return 100 / x;
}
```

Theo ngữ nghĩa Java, trên mọi đường trả về bình thường `x` bắt đầu từ 1 và chỉ tăng cho tới `limit` (≤ 100), nên **không thể là 0**. Nếu analyzer giữ cận dưới 1 qua widening interval chuẩn, nó vẫn có cơ sở loại trừ chia cho 0. Nhưng một miền quá thô, phép hợp sai, mô hình overflow không chính xác hoặc một bước mất thông tin làm `x` thành `⊤` toàn `int` có thể báo nguy cơ không có trong chương trình.

Phân tích thực tế phải xét **phân tích nào đang chạy**: có miền giữ cận dưới nhưng mất cận trên; có miền chỉ biết “unknown”, không phân biệt dấu; có miền kết hợp điều kiện đường đi. Không nên gán mọi false positive cho widening, nhưng widening là một nguyên nhân đáng kiểm tra khi cảnh báo tập trung trong vòng lặp.

### Sự khác nhau giữa widening và kiểm tra runtime

Widening là **kỹ thuật tính điểm sau cố định trên biểu diễn tĩnh**, không thực thi thêm lần chạy Java và không sinh dữ liệu kiểm thử tự động. Fuzzing, unit test hoặc tracing có thể tìm **phản ví dụ cụ thể**, rồi giúp đánh giá cảnh báo do widening; kết quả chạy qua vài test không chứng minh bộ phân tích luôn sai hoặc chương trình đúng trên mọi đầu vào.

## 10. Một số bẫy thường gặp khi giải thích widening

| Nhận định sai | Diễn giải đúng |
| --- | --- |
| “Widening phải tìm **điểm cố định nhỏ nhất**.” | Mục tiêu thường là **điểm sau cố định bao phủ đúng**, có thể rộng hơn nghiệm nhỏ nhất. |
| “Widening và join là một.” | Join lấy cận trên nhỏ nhất; widening có thể nhảy tới phần tử rộng hơn để hội tụ. |
| “Có `+∞` nghĩa là chương trình có thể tạo số vô hạn.” | `+∞` là cận trừu tượng; có thể xuất hiện chỉ vì mất thông tin. |
| “Widening xong có thể tùy ý lấy khoảng nhỏ lại.” | Thu hẹp cần phép toán/thuật toán có cơ sở bảo toàn soundness. |
| “Không có chuỗi tăng vô hạn thì widening vô ích.” | Miền hữu hạn có thể quá lớn; widening cũng giúp rút ngắn chi phí hội tụ. |
| “Widening luôn gây false positive.” | Tùy miền, điều kiện, vị trí đặt và phép chuyển; nhiều thuộc tính vẫn được chứng minh. |
| “Mọi công cụ SAST đều widening như interval mẫu.” | Công cụ có miền, thuật toán và chính sách hội tụ khác nhau; có công cụ chỉ chạy quy tắc cú pháp. |
| “Bỏ widening giúp chính xác và luôn sẽ dừng.” | Với miền có chuỗi tăng vô hạn, phép lặp thuần túy có thể không kết thúc. |
| “Thấy cảnh báo gần vòng lặp thì cứ suppress.” | Phải xét đường đi, mô hình, giới hạn và ảnh hưởng an toàn trước khi quyết định. |

Một bẫy khác là **thứ tự lattices**. Trong bài này, `x\sqsubseteq y` nghĩa là tập khả năng của `x` nằm trong tập của `y`. Những phân tích dạng *must* hoặc dùng thứ tự bao hàm ngược có thể viết các phương trình khác. Trước khi áp công thức widening, cần xác định **thứ tự, join, bottom, transfer và ý nghĩa của phần tử**.

## 11. Từ phân tích số học đến nullness và taint trong Java

Không phải miền nào cũng cần widening. Một miền nullness nhỏ như `{BOTTOM, NULL, NON_NULL, MAYBE_NULL}` có chiều cao hữu hạn. Tương tự, miền taint hữu hạn kiểu “trusted/tainted/unknown” có thể hội tụ bằng join sau hữu hạn lần cập nhật mỗi điểm CFG.

Tuy nhiên, một analyzer có thể dùng **miền tích** gồm khoảng số, nullness, taint và heap abstract state. Thành phần interval có thể gây nhu cầu widening cho toàn bộ tính toán, còn các thành phần khác cần được **bảo toàn tính sound** khi mở rộng. Ví dụ, nếu tham chiếu có nhãn `NON_NULL` ổn định nhưng số lần lặp được widen thành `[0,+∞]`, không có lý do tự động đánh mất thông tin non-null nếu toán tử tích được thiết kế đúng.

Trong phân tích bảo mật liên thủ tục, vòng lặp, đệ quy và cấu trúc heap có thể khiến không gian trạng thái tăng mạnh. Một số công cụ giới hạn độ sâu/độ nhạy đường đi hoặc dùng tóm tắt thay vì widening interval. Tất cả là cách **xấp xỉ để hoàn tất phân tích**, nhưng không phải tất cả đều là widening theo nghĩa toán học.

Để hiểu một cảnh báo bảo mật, phải hỏi riêng: “Dữ liệu không tin cậy có thực sự đi từ **source** đến **sink** không?”, “Lỗi có phụ thuộc vào điều kiện số học bị mất do widening không?”, “Có sanitizer/validator phù hợp với sink không?”. Độ rộng khoảng do widening không thay thế việc xác minh các hợp đồng API và đường đi thực tế.

## 12. Đọc cảnh báo và cấu hình trong IDE, build, CI

Khi triage một cảnh báo xuất hiện ở sau vòng lặp Java, quy trình thực tế có thể đi theo thứ tự:

1. **Xác định lỗi được cảnh báo:** null dereference, chia cho 0, vượt chỉ số, tràn số, taint tới sink...
2. **Lần ngược đường đi:** biến được khởi tạo đâu, được gán ở đâu, qua vòng nào, nhánh nào kiểm soát cận?
3. **Đọc giá trị trừu tượng:** “unknown”, `⊤`, `[0,+∞]`, `[-∞,+∞]` có nghĩa gì trong miền của công cụ?
4. **Xem độ chính xác của điều kiện:** analyzer có lọc `i < limit`, ghi nhận `limit ≤ 100` và xử lý Java overflow đúng không?
5. **Xác định giả định/giới hạn:** phiên bản Java, rule, library summaries, entrypoint, alias, heap, cấu hình framework.
6. **Kiểm chứng:** bổ sung unit test biên hoặc test có thể tái hiện, đọc mô hình/rule nếu công cụ cho phép, xác định có false positive không.
7. **Hành động có căn cứ:** sửa code, làm rõ invariant hoặc contract, điều chỉnh cấu hình công cụ nếu phù hợp, hoặc suppress cục bộ có giải thích.

Một số công cụ như Error Prone, PMD, SpotBugs và các engine SAST chuyên sâu có độ sâu phân tích khác nhau. Không thể mặc định một công cụ dùng widening vì nó “phân tích tĩnh”. Với một engine thực sự hỗ trợ abstract interpretation và tinh chỉnh hội tụ, những tham số như **widening delay**, **thresholds**, **số lượt narrowing**, **loop headers** hoặc **ngân sách thời gian** có thể ảnh hưởng số cảnh báo. Cách đặt tên và khả năng tinh chỉnh luôn phụ thuộc công cụ.

Ở IDE, phản hồi nhanh thường quan trọng; trong build/CI, có thể dành ngân sách lớn hơn cho phân tích liên thủ tục và vòng lặp. Khi điều chỉnh, nên theo dõi **thời gian chạy**, **số cảnh báo mới**, **số lỗi xác nhận được**, và **số cảnh báo sai có bằng chứng**. Một cấu hình tạo ít cảnh báo hơn chưa chắc tốt hơn nếu nó che mất lỗi thực.

## 13. Bài tập tự kiểm tra

**Bài 1.** Trong miền interval theo thứ tự bao hàm, vì sao chuỗi `[0,0] ⊑ [0,1] ⊑ [0,2] ⊑ ...` khiến thuật toán chỉ dùng join khó dừng? Hãy nêu kết quả widening chuẩn của `[0,0] ▽ [0,1]`.

**Bài 2.** Tính `[2,8] ▽ [1,10]` theo widening interval tiêu chuẩn; cho biết cận nào bị nới và vì sao.

**Bài 3.** Một bộ phân tích đạt `X_w=[0,+∞]`; sau một lần chuyển toàn cục nhận `F(X_w)=[0,100]`. `X_w` có phải điểm cố định của `F` không? Có phải điểm sau cố định không?

**Bài 4.** Tập ngưỡng `T={-∞,0,1,10,100,+∞}` được dùng khi cận trên tăng. Từ `[0,1]` và candidate `[0,2]`, kết quả widening theo ngưỡng là gì?

**Bài 5.** Vòng lặp Java `while (i < limit) i++;` với `i` khởi tạo 0 và `limit∈[0,100]`. Một analyzer báo `i` “có thể > 100” tại điểm sau vòng, dù lập luận Java cho thấy không thể. Hãy nêu ít nhất hai nguyên nhân phân tích có thể tạo cảnh báo và một cách xác minh.

**Bài 6.** Vì sao không thể chỉ nói “widening áp dụng cho mọi miền”, và vì sao `⊤` trong miền nullness khác với `[−∞,+∞]` trong miền khoảng?

### Gợi ý lời giải

1. Vì miền có chuỗi tăng vô hạn và join chỉ nới một đơn vị tại mỗi lượt, không tới `[0,+∞]` trong hữu hạn bước theo dãy ấy. Widening chuẩn cho `[0,0] ▽ [0,1] = [0,+∞]`.
2. `[-∞,+∞]`, vì cận dưới giảm từ 2 xuống 1 còn cận trên tăng từ 8 lên 10; cả hai phía đều phải nới.
3. Không phải điểm cố định vì `F(X_w)≠X_w`. Là **điểm sau cố định** theo thứ tự bao hàm vì `[0,100] ⊑ [0,+∞]`.
4. `[0,10]`, vì 10 là ngưỡng nhỏ nhất không bé hơn cận trên mới 2.
5. Có thể widening quá sớm làm mất cận trên, hoặc công cụ không giữ ràng buộc `i < limit`/`limit ≤ 100` đủ chính xác; cũng có thể mô hình `int`/đường ngoại lệ chưa phù hợp. Kiểm tra đường báo lỗi, giới hạn miền, input precondition và chạy test biên; nếu công cụ hỗ trợ, đối chiếu kết quả với narrowing hoặc thresholds.
6. Miền hữu hạn như nullness có thể tự hội tụ; một số miền khác cần công cụ hội tụ nhưng không nhất thiết dùng interval widening. `⊤` nullness là “có thể null hoặc non-null”; `[−∞,+∞]` là cận phủ toàn bộ số trong miền khoảng toán học, không phải cùng loại thông tin.

**Ghi nhớ:** Widening giúp thuật toán diễn giải trừu tượng **kết thúc** trên các miền có chuỗi tăng vô hạn bằng cách nới trạng thái nhanh hơn join. Đổi lại, kết quả có thể là **điểm sau cố định** rộng hơn nghiệm nhỏ nhất. Muốn phân tích Java vừa thực tế vừa đáng tin, cần xem miền, điều kiện vòng lặp, ngữ nghĩa `int`/bytecode, vị trí widening và các kỹ thuật cải thiện độ chính xác như delay, thresholds và narrowing; đừng nhầm mất thông tin của analyzer với một hành vi đã xảy ra ở runtime.
