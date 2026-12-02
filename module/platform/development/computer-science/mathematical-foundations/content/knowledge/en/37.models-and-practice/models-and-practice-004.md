# Chứng minh tính chất bằng quy nạp và bất biến

Kiểm thử cho biết một chương trình hoạt động ra sao trên các đầu vào đã chạy. Chứng minh nhằm trả lời một câu hỏi rộng hơn: vì sao tính chất đúng với **mọi đầu vào thỏa điều kiện đã nêu**? Hai công cụ nền tảng để làm việc này là quy nạp toán học và bất biến.

Quy nạp xử lý một họ đối tượng được xây theo từng bước: số tự nhiên, độ dài dãy, độ sâu cây hoặc số bước thực hiện. Bất biến mô tả tính chất được giữ qua các chuyển trạng thái. Hai ý tưởng liên hệ chặt chẽ: chứng minh một bất biến vòng lặp thực chất là quy nạp theo số lần lặp.

Trong chương **Mô hình và thực hành**, mục tiêu không chỉ là viết một công thức đúng, mà còn nối công thức với miền dữ liệu, điều kiện trước, trạng thái chương trình và kết quả cần bảo đảm.

## 1. Phát biểu tính chất trước khi chọn cách chứng minh

Một khẳng định toán học cần có miền và lượng từ rõ ràng. Ví dụ:

\[
\forall n\in\mathbb N_0:\quad
\sum_{i=1}^{n}(2i-1)=n^2,
\]

trong đó \(\mathbb N_0=\{0,1,2,\ldots\}\), và tổng rỗng bằng 0.

Ở đây có ba thành phần:

- Biến tham số: `n`.
- Miền xét: số nguyên không âm.
- Mệnh đề `P(n)`: tổng `n` số lẻ dương đầu tiên bằng `n²`.

Với thuật toán, một phát biểu tương tự là:

> Với mọi mảng số nguyên đã sắp xếp không giảm và mọi giá trị đích, thuật toán trả về vị trí đầu tiên có giá trị không nhỏ hơn đích; nếu không có vị trí đó, trả về độ dài mảng.

Phát biểu này khác với “thuật toán tìm một phần tử bằng đích”. Chọn sai đích chứng minh có thể tạo một lập luận chặt chẽ cho một đặc tả khác điều người dùng cần.

## 2. Quy nạp toán học thông thường

Để chứng minh:

\[
\forall n\ge n_0:\;P(n),
\]

ta thực hiện hai nghĩa vụ:

1. **Cơ sở:** chứng minh \(P(n_0)\).
2. **Bước quy nạp:** với một `k` bất kỳ thỏa \(k\ge n_0\), giả sử \(P(k)\) đúng và từ đó chứng minh \(P(k+1)\).

Giả thiết \(P(k)\) được gọi là giả thiết quy nạp. Ta không giả sử luôn kết luận \(P(k+1)\). Cơ sở tạo điểm bắt đầu; bước chuyển tạo chuỗi suy luận đến mọi số tự nhiên trong miền.

### Ví dụ: tổng các số lẻ đầu tiên

Đặt:

\[
P(n):\quad\sum_{i=1}^{n}(2i-1)=n^2.
\]

**Cơ sở `n = 0`:** tổng rỗng bằng 0, đúng bằng \(0^2\).

**Bước quy nạp:** giả sử với `k ≥ 0`:

\[
\sum_{i=1}^{k}(2i-1)=k^2.
\]

Khi đó:

\[
\begin{aligned}
\sum_{i=1}^{k+1}(2i-1)
&=\sum_{i=1}^{k}(2i-1)+(2(k+1)-1)\\
&=k^2+2k+1\\
&=(k+1)^2.
\end{aligned}
\]

Dòng thứ hai là nơi sử dụng giả thiết quy nạp. Nhờ cơ sở và bước chuyển, công thức đúng với mọi số nguyên không âm `n`.

### Tại sao không chỉ kiểm tra nhiều ví dụ?

Tính đúng cho `n = 0, 1, ..., 1000` chỉ xác nhận 1001 trường hợp. Một mệnh đề sai có thể bắt đầu sai sau ngưỡng đó. Quy nạp không dựa vào số lượng ví dụ, mà dựa vào một phép chuyển áp dụng cho `k` bất kỳ trong miền.

## 3. Quy nạp mạnh và quy nạp theo cấu trúc

### 3.1. Quy nạp mạnh

Trong quy nạp mạnh, để chứng minh \(P(k+1)\), ta được giả sử toàn bộ:

\[
P(n_0),P(n_0+1),\ldots,P(k).
\]

Cách này phù hợp khi một đối tượng được phân rã thành các đối tượng nhỏ hơn không nhất thiết có kích thước đúng bằng `k`.

**Ví dụ:** mọi số nguyên `n ≥ 2` viết được thành tích các số nguyên tố, cho phép tích chỉ có một thừa số.

- Cơ sở `n = 2`: số 2 là nguyên tố.
- Giả sử mọi số từ 2 đến `k` đều có tính chất, xét `k + 1`.
- Nếu `k + 1` nguyên tố, kết luận đúng ngay.
- Nếu không, có \(k+1=ab\) với \(2\le a,b<k+1\).
- Theo giả thiết quy nạp mạnh, cả `a`, `b` đều là tích các số nguyên tố. Ghép hai tích cho phân tích của `k + 1`.

Lập luận này chứng minh **sự tồn tại** phân tích, chưa chứng minh tính duy nhất. Nêu đúng phạm vi kết luận là một phần của chứng minh.

### 3.2. Quy nạp theo cấu trúc

Với kiểu dữ liệu được định nghĩa đệ quy, đối tượng không nhất thiết lớn lên theo một dãy tuyến tính. Ta chứng minh theo các cách tạo đối tượng.

Xét cây nhị phân hữu hạn mà mỗi nút trong có đúng hai con. Gọi `L` là số lá, `I` là số nút trong. Ta muốn chứng minh:

\[
L=I+1.
\]

- **Cấu trúc cơ sở:** một cây chỉ có một lá. Khi đó `L = 1`, `I = 0`.
- **Bước cấu trúc:** ghép hai cây con dưới một gốc mới. Giả sử \(L_1=I_1+1\), \(L_2=I_2+1\). Ta có:

\[
L=L_1+L_2=I_1+I_2+2,
\qquad I=I_1+I_2+1,
\]

nên `L = I + 1`.

Điều kiện “mỗi nút trong có đúng hai con” là thiết yếu. Một cây chỉ có gốc và một con không thỏa đẳng thức đó.

Trong khoa học máy tính, cách chứng minh này xuất hiện khi làm việc với cây cú pháp, biểu thức, danh sách đệ quy và các thuật toán duyệt cây.

## 4. Bất biến là tính chất của trạng thái tại điểm xác định

Một chương trình có trạng thái gồm giá trị biến, nội dung bộ nhớ và vị trí điều khiển. Bất biến là một tính chất được duy trì qua những chuyển trạng thái đang xét.

Với vòng lặp, thường chọn điểm quan sát là **đầu mỗi lần kiểm tra điều kiện lặp**. Một mệnh đề có thể đúng tại điểm đó nhưng tạm thời không đúng sau từng câu lệnh riêng lẻ trong thân vòng lặp. Vì vậy, phải chỉ rõ nơi bất biến được yêu cầu đúng.

Ví dụ, trạng thái có hai biến `i`, `s`. Bất biến có thể là:

\[
0\le i\le n,
\qquad
s=\sum_{j=1}^{i}(2j-1)=i^2.
\]

Nó không chỉ nói `s` có một giá trị hợp lý, mà liên hệ tiến độ `i` với kết quả trung gian `s`.

Một bất biến hữu ích thường gồm:

- Miền và giới hạn của chỉ số.
- Ý nghĩa của dữ liệu đã xử lý.
- Ý nghĩa của phần chưa xử lý.
- Quan hệ giữa dữ liệu ban đầu và trạng thái hiện tại.

## 5. Ba nghĩa vụ cho đúng từng phần, thêm một nghĩa vụ để dừng

Với vòng lặp:

```text
initialize
while guard:
    body
```

và bất biến `Inv`, cần chứng minh:

### Khởi tạo

Điều kiện trước và phần khởi tạo kéo theo `Inv` trước lần kiểm tra đầu tiên.

### Duy trì

Nếu `Inv` và `guard` đúng trước một lần lặp, sau khi thực hiện `body`, `Inv` vẫn đúng.

### Kết thúc và suy ra hậu điều kiện

Khi vòng lặp thoát, `Inv` vẫn đúng và `guard` sai. Cần chứng minh:

\[
Inv\land\neg guard\Rightarrow Post.
\]

Ba bước này cho **tính đúng từng phần**: nếu chương trình kết thúc, kết quả thỏa hậu điều kiện. Chúng chưa tự bảo đảm chương trình kết thúc.

### Dừng bằng biến giảm

Để chứng minh dừng, có thể tìm một đại lượng `V`:

1. Nhận giá trị trong số nguyên không âm tại đầu mỗi lần lặp.
2. Giảm nghiêm ngặt sau mỗi lần thực hiện thân vòng lặp.

Không có dãy số nguyên không âm giảm nghiêm ngặt vô hạn, nên số lần lặp phải hữu hạn. Bất biến kết hợp với chứng minh dừng cho **tính đúng toàn phần**.

Không đủ để `V` là số thực dương và giảm. Chẳng hạn, vòng lặp trên số thực lý tưởng:

```text
x = 1
while x > 0:
    x = x / 2
```

có `x` giảm và bị chặn dưới bởi 0 nhưng không bao giờ đạt 0. Điều cần dùng là một thứ tự không cho phép chuỗi giảm vô hạn, thường gọi là thứ tự tốt theo hướng giảm.

## 6. Từ chứng minh quy nạp đến một vòng lặp

Xét thuật toán tính tổng `n` số lẻ đầu tiên với số nguyên toán học:

```text
require n >= 0
i = 0
s = 0
while i < n:
    s = s + 2*i + 1
    i = i + 1
return s
```

Chọn bất biến tại đầu vòng lặp:

\[
Inv:\quad 0\le i\le n\;\land\;s=i^2.
\]

**Khởi tạo:** `i = 0`, `s = 0`, nên bất biến đúng.

**Duy trì:** gọi `i`, `s` là giá trị cũ. Vì `s = i²`, sau câu lệnh cộng:

\[
s_{\mathrm{new}}=i^2+2i+1=(i+1)^2.
\]

Sau tăng chỉ số, \(i_{\mathrm{new}}=i+1\). Do điều kiện `i < n`, ta có \(i+1\le n\), nên cả hai phần bất biến được giữ.

**Thoát:** điều kiện `i < n` sai cho `i ≥ n`. Kết hợp bất biến `i ≤ n` suy ra `i = n`, từ đó `s = n²`.

**Dừng:** chọn \(V=n-i\). Nó nguyên không âm và giảm đúng 1 mỗi vòng.

Cấu trúc này giống hệt quy nạp: khởi tạo tương ứng với cơ sở; duy trì tương ứng với bước quy nạp; số lần lặp là chỉ số quy nạp.

Nếu cài đặt bằng kiểu số nguyên có kích thước cố định, phải bổ sung điều kiện không tràn số hoặc dùng số nguyên độ dài tùy ý. Chứng minh trên số nguyên toán học không tự động chứng minh phép cộng và nhân trên kiểu máy có cùng ngữ nghĩa.

## 7. Ví dụ đầy đủ: tìm vị trí đầu tiên không nhỏ hơn đích

Cho mảng `a` có độ dài `n`, đã sắp xếp không giảm:

\[
\forall i,j:\quad0\le i<j<n\Rightarrow a[i]\le a[j].
\]

Với đích `target`, cần trả về chỉ số:

\[
p=\min\bigl(\{i:0\le i<n,\;a[i]\ge target\}\cup\{n\}\bigr).
\]

Quy ước thêm `{n}` giúp đặc tả luôn có giá trị, kể cả mảng rỗng hoặc mọi phần tử đều nhỏ hơn đích. Đây thường được gọi là thao tác `lower_bound`.

### 7.1. Cài đặt Java

```java
public static int lowerBound(int[] a, int target) {
    int low = 0;
    int high = a.length;

    while (low < high) {
        int mid = low + (high - low) / 2;
        if (a[mid] < target) {
            low = mid + 1;
        } else {
            high = mid;
        }
    }
    return low;
}
```

Điều kiện trước: `a` khác `null`, mảng sắp xếp không giảm và không bị thay đổi trong lúc thuật toán chạy. Hàm không tự kiểm tra tính sắp xếp, vì việc đó cần đọc toàn mảng và thay đổi chi phí của thao tác.

### 7.2. Chọn bất biến theo ba vùng

Tại đầu mỗi lần kiểm tra điều kiện:

\[
\begin{aligned}
&0\le low\le high\le n,\\
&\forall i\in[0,low):\quad a[i]<target,\\
&\forall i\in[high,n):\quad a[i]\ge target.
\end{aligned}
\]

Các khoảng chỉ chứa chỉ số nguyên. Ta có ba vùng:

```text
[0, low)          [low, high)             [high, n)
đã biết < target  còn cần phân loại       đã biết >= target
```

Bất biến mạnh hơn câu “đáp án ở đâu đó trong khoảng đang xét”: nó chỉ rõ vì sao những phần đã loại không còn cần tìm và vẫn biểu diễn được trường hợp đáp án bằng `n`.

### 7.3. Khởi tạo

Ban đầu `low = 0`, `high = n`, nên giới hạn chỉ số đúng. Hai vùng đã phân loại đều rỗng:

\[
[0,0)=\varnothing,
\qquad[n,n)=\varnothing.
\]

Mọi mệnh đề “với mọi phần tử trong tập rỗng” đều đúng. Do đó, bất biến đúng ngay cả khi `n = 0`.

### 7.4. Truy cập mảng an toàn

Khi thân vòng lặp chạy, `low < high`. Với:

\[
mid=low+\left\lfloor\frac{high-low}{2}\right\rfloor,
\]

ta có:

\[
0\le low\le mid<high\le n.
\]

Vì vậy, `mid` là chỉ số hợp lệ. Công thức trung điểm tránh cộng trực tiếp `low + high`, vốn có thể tràn kiểu `int`; trong các giới hạn bất biến, `high - low` và kết quả trung điểm đều nằm trong phạm vi hợp lệ.

### 7.5. Duy trì ở nhánh nhỏ hơn đích

Nếu `a[mid] < target`, do mảng đã sắp xếp:

\[
\forall i\in[low,mid]:\quad a[i]\le a[mid]<target.
\]

Kết hợp vùng cũ `[0, low)`, mọi phần tử trong `[0, mid + 1)` đều nhỏ hơn đích. Gán `low = mid + 1` mở rộng đúng vùng đã phân loại. Vùng `[high, n)` không đổi; giới hạn `low ≤ high` được giữ vì `mid < high`.

### 7.6. Duy trì ở nhánh còn lại

Nếu `a[mid] >= target`, do tính sắp xếp:

\[
\forall i\in[mid,high):\quad a[i]\ge a[mid]\ge target.
\]

Gán `high = mid` mở rộng vùng biết chắc không nhỏ hơn đích thành `[mid, n)`. Vùng `[0, low)` không đổi và mọi giới hạn tiếp tục đúng.

### 7.7. Suy ra hậu điều kiện khi thoát

Vòng lặp thoát khi `low >= high`. Kết hợp bất biến `low ≤ high`:

\[
low=high=p.
\]

Khi đó:

\[
\forall i<p:\quad a[i]<target,
\qquad
\forall i\ge p,\;i<n:\quad a[i]\ge target.
\]

Nếu `p < n`, `a[p]` là phần tử đầu tiên không nhỏ hơn đích. Nếu `p = n`, mọi phần tử đều nhỏ hơn đích. Đó chính là đặc tả cần chứng minh.

### 7.8. Dừng và số lần lặp

Chọn biến giảm:

\[
V=high-low.
\]

Nó nguyên không âm. Khi thân vòng lặp chạy, `V > 0`:

- Nhánh `low = mid + 1` làm biên trái tăng nghiêm ngặt.
- Nhánh `high = mid` làm biên phải giảm nghiêm ngặt.

Do đó, `V` giảm nghiêm ngặt ở cả hai nhánh, chứng minh dừng. Hơn nữa, khoảng chưa phân loại thu hẹp còn không quá khoảng một nửa sau mỗi bước, nên số phép so sánh là \(O(\log(n+1))\), với bộ nhớ phụ \(O(1)\).

Lập luận “giảm nghiêm ngặt” đủ để chứng minh dừng, nhưng chưa tự cho độ phức tạp logarit. Kết luận logarit cần thêm mức giảm theo tỷ lệ của khoảng tìm kiếm.

### 7.9. Kiểm tra những trường hợp dễ hiểu sai

| Mảng | Đích | Kết quả | Ý nghĩa |
| --- | --- | --- | --- |
| `[]` | `5` | `0` | Bằng độ dài mảng |
| `[2, 4, 4, 9]` | `4` | `1` | Vị trí đầu tiên bằng đích |
| `[2, 4, 4, 9]` | `5` | `3` | Phần tử đầu tiên lớn hơn đích |
| `[2, 4, 4, 9]` | `10` | `4` | Không có phần tử đủ lớn |
| `[2, 4, 4, 9]` | `1` | `0` | Đáp án ở đầu mảng |

Nếu muốn kiểm tra sự tồn tại đúng bằng đích, sau khi lấy `p` cần kiểm tra:

```java
boolean found = p < a.length && a[p] == target;
```

Thứ tự điều kiện tránh truy cập `a[n]`. Những ví dụ này hỗ trợ kiểm thử cài đặt, còn chứng minh bất biến giải thích toàn bộ miền đầu vào hợp lệ.

## 8. Bất biến bảo toàn một quan hệ: lũy thừa nhanh

Xét tính \(a^n\) với `n ≥ 0`, dùng số nguyên toán học và quy ước \(a^0=1\):

```text
result = 1
base = a
exp = n
while exp > 0:
    if exp is odd:
        result = result * base
    base = base * base
    exp = floor(exp / 2)
return result
```

Bất biến tự nhiên không phải `result = a^n` ở mọi bước. Kết quả chưa được tính xong. Ta chọn:

\[
result\cdot base^{exp}=a^n,
\qquad exp\in\mathbb N_0.
\]

**Khởi tạo:** \(1\cdot a^n=a^n\).

**Duy trì:** viết số mũ cũ dưới dạng \(exp=2q+r\), với \(r\in\{0,1\}\). Sau một vòng:

\[
result'=result\cdot base^r,
\quad base'=base^2,
\quad exp'=q.
\]

Do đó:

\[
result'\cdot(base')^{exp'}
=result\cdot base^r\cdot(base^2)^q
=result\cdot base^{2q+r}=a^n.
\]

**Thoát:** `exp = 0`, nên `result = a^n`.

**Dừng:** với số nguyên `exp > 0`, \(\lfloor exp/2\rfloor<exp\).

Thuật toán cần \(O(\log(n+1))\) phép nhân. Với số nguyên độ dài tùy ý, thời gian thực còn phụ thuộc kích thước các số được nhân; không được tự coi số phép nhân là số thao tác bit.

Ví dụ này thể hiện một mẫu hữu ích: bất biến có thể nói rằng “phần kết quả đã tích lũy kết hợp với phần việc còn lại luôn bằng đích ban đầu”.

## 9. Cách tìm một bất biến thay vì đoán mò

### Bắt đầu từ hậu điều kiện

Hỏi: khi vòng lặp kết thúc, điều gì cần đúng? Với tổng tiền tố, đó có thể là `s` bằng tổng toàn bộ mảng. Trong khi chưa xong, thay “toàn bộ” bằng “phần đã xử lý”.

### Gắn kết quả trung gian với biến tiến độ

Một tính chất như `s >= 0` có thể đúng nhưng quá yếu để suy ra tổng cần tính. Quan hệ như:

\[
s=\sum_{j=0}^{i-1}a[j]
\]

mô tả chính xác ý nghĩa của `s` theo chỉ số `i`.

### Thêm điều kiện miền để phép suy luận hợp lệ

Chỉ có công thức tổng chưa đủ nếu chưa biết `0 ≤ i ≤ n`. Các điều kiện giới hạn không phải phần trang trí: chúng hỗ trợ an toàn chỉ số, định nghĩa của biểu thức và suy ra `i = n` khi thoát.

### Chọn điểm quan sát nhất quán

Nếu thân vòng lặp cập nhật `s` rồi mới cập nhật `i`, công thức tiền tố có thể không đúng ở giữa hai câu lệnh theo cùng cách viết. Chứng minh nên đặt bất biến ở đầu vòng lặp và phân tích toàn bộ phép chuyển, hoặc viết các khẳng định trung gian riêng.

### Kiểm tra đủ cả ba nghĩa vụ

Một ứng viên bất biến có thể:

- Không đúng sau khởi tạo vì chọn sai tổng rỗng hoặc chỉ số đầu.
- Không được duy trì ở một nhánh.
- Đúng và được duy trì nhưng quá yếu để suy ra hậu điều kiện.

Nếu gặp trường hợp cuối, cần làm mạnh bất biến bằng quan hệ bổ sung, thay vì bỏ qua bước suy ra kết quả.

## 10. Những lỗi chứng minh thường gặp

| Lỗi | Vì sao lập luận thiếu | Cách sửa |
| --- | --- | --- |
| Bỏ cơ sở quy nạp | Chuỗi chuyển chưa có điểm bắt đầu | Nêu rõ giá trị đầu miền và chứng minh tại đó |
| Chỉ chứng minh `P(k) ⇒ P(k + 2)` với một cơ sở | Có thể chỉ bao phủ một lớp chẵn hoặc lẻ | Cung cấp đủ cơ sở hoặc đổi bước chuyển |
| Dùng luôn `P(k + 1)` trong bước quy nạp | Giả sử chính điều cần chứng minh | Chỉ dùng các giả thiết nhỏ hơn được phép |
| Gọi điều kiện lặp là bất biến | Điều kiện lặp thường sai khi thoát | Chọn tính chất vẫn đúng tại thời điểm thoát |
| Kiểm tra một nhánh duy trì | Nhánh khác vẫn có thể phá tính chất | Phân tích toàn bộ các nhánh có thể chạy |
| Chứng minh bất biến rồi kết luận dừng | Tính đúng từng phần chưa bảo đảm kết thúc | Tìm biến giảm trong miền thích hợp |
| Dùng công thức trên số nguyên cho kiểu máy mà không xét tràn | Ngữ nghĩa phép toán đã thay đổi | Bổ sung cận hoặc dùng kiểu biểu diễn phù hợp |
| Xem ví dụ chạy đúng là chứng minh tổng quát | Chỉ bao phủ đầu vào hữu hạn đã thử | Dùng ví dụ để tìm lỗi, dùng suy luận để bao phủ miền |

Một lỗi ở ví dụ tìm kiếm nhị phân là thay `low = mid + 1` bằng `low = mid`. Khi khoảng có một phần tử, có thể `mid = low`, khiến khoảng không giảm. Bất biến phân loại vẫn có thể chưa bị phá, nhưng chứng minh biến giảm thất bại. Điều này cho thấy nghĩa vụ dừng giúp tìm lỗi mà việc chỉ xem hậu điều kiện có thể bỏ sót.

## 11. Chứng minh và kiểm thử hỗ trợ nhau

Chứng minh phụ thuộc vào giả thiết: mảng có sắp xếp không, phép toán có tràn không, bộ nhớ có bị luồng khác thay đổi không? Cài đặt cũng phải tương ứng với các bước đã được chứng minh.

Kiểm thử có ích để:

- Phát hiện sai khác giữa mã thực tế và thuật toán trong lập luận.
- Kiểm tra biên như mảng rỗng, một phần tử hoặc nhiều phần tử bằng nhau.
- Tạo phản ví dụ khi một bất biến hoặc bước quy nạp sai.
- So sánh với cách giải đơn giản trên miền nhỏ.

Trong một số ngôn ngữ hoặc công cụ, có thể biểu diễn các khẳng định thành assertion hoặc điều kiện kiểm chứng. Assertion chỉ kiểm tra trạng thái đã đi qua khi chạy; nó không tự tạo chứng minh cho mọi đường thực hiện. Ngược lại, một chứng minh toán học không tự bảo đảm chương trình đã được dịch và triển khai đúng ở mọi tầng.

## 12. Bài tập tự kiểm tra

1. Chứng minh \(\sum_{i=1}^{n}i=n(n+1)/2\) bằng quy nạp từ `n = 0`. Chỉ rõ dòng dùng giả thiết quy nạp.
2. Viết một vòng lặp tính tổng trên và chọn bất biến có cả điều kiện giới hạn chỉ số. Chứng minh riêng tính dừng.
3. Trong `lowerBound`, nếu thay điều kiện `a[mid] < target` bằng `a[mid] <= target`, hãy sửa đặc tả và hai vùng của bất biến. Thuật toán mới trả về vị trí nào?
4. Với mảng `[4, 4, 4]` và đích `4`, theo dõi `low`, `high`, `mid` để xác nhận bất biến ở đầu từng vòng. Vì sao kiểm tra này vẫn chưa thay cho chứng minh?
5. Cho một vòng lặp có bất biến đúng nhưng không dừng. Hãy giải thích nghĩa vụ nào thiếu và vì sao bất biến không đủ.
6. Dùng quy nạp cấu trúc để chứng minh cây nhị phân ở trên có tổng số nút bằng `2L - 1`.
7. Với lũy thừa nhanh, giải thích vì sao điều kiện `exp >= 0` cần thiết cho lập luận dừng và cách xử lý một số mũ âm sẽ đòi hỏi đặc tả khác.

Một chứng minh hoàn chỉnh cần nối được phát biểu ban đầu, giả thiết, bước chuyển và kết luận. Quy nạp cung cấp cách bao phủ mọi kích thước; bất biến cung cấp ý nghĩa cho từng trạng thái; biến giảm giải thích vì sao quá trình thực hiện cuối cùng đi đến kết quả.