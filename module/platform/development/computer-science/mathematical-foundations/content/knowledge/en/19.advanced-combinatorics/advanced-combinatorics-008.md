# Số Catalan và các cấu trúc được đếm

Các chuỗi ngoặc đúng, nhiều dạng cây nhị phân, đường đi không vượt qua một biên và cách chia đa giác thành tam giác trông như những bài toán khác nhau. Chúng cùng dẫn đến một quy tắc: tách một cấu trúc không rỗng thành hai cấu trúc nhỏ hơn, rồi cộng theo mọi cách chia kích thước.

Dãy số xuất hiện từ quy tắc đó là **dãy Catalan**. Trong chương **Tổ hợp nâng cao**, bài này xây dựng dãy từ một mô hình cụ thể, chứng minh truy hồi và công thức đóng, rồi giải thích chính xác những cấu trúc mà dãy đếm được. Các mô hình cũng giúp lập luận về thuật toán phân tích cú pháp, cây tìm kiếm và sinh cấu hình.

## 1. Định nghĩa và những giá trị đầu tiên

Số Catalan thứ \(n\), với \(n\) nguyên không âm, được ký hiệu là \(C_n\). Định nghĩa truy hồi:

\[
\boxed{C_0=1,}
\]

\[
\boxed{C_n=\sum_{i=0}^{n-1}C_iC_{n-1-i}\quad(n\ge1).}
\]

Các giá trị đầu:

| \(n\) | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| \(C_n\) | 1 | 1 | 2 | 5 | 14 | 42 | 132 | 429 | 1430 | 4862 | 16796 |

Ví dụ:

\[
C_1=C_0C_0=1,
\]

\[
C_2=C_0C_1+C_1C_0=2,
\]

\[
C_3=C_0C_2+C_1C_1+C_2C_0=2+1+2=5.
\]

Giá trị \(C_0=1\) thường đại diện cho một cấu trúc rỗng. Nó bảo đảm việc ghép với một thành phần rỗng vẫn có đúng một lựa chọn, thay vì làm mất trường hợp đó.

## 2. Mô hình nền tảng: chuỗi ngoặc đúng

### 2.1. Điều kiện hợp lệ

Xét các chuỗi có \(n\) dấu ngoặc mở `(` và \(n\) dấu ngoặc đóng `)`.

Một chuỗi ngoặc đúng phải thỏa cả hai điều kiện:

1. Tổng số ngoặc mở bằng tổng số ngoặc đóng.
2. Trong mọi tiền tố, số ngoặc mở không nhỏ hơn số ngoặc đóng.

Đặt độ cân bằng của một tiền tố bằng:

\[
\text{số ngoặc mở}-\text{số ngoặc đóng}.
\]

Chuỗi hợp lệ có độ cân bằng không âm ở mọi tiền tố và kết thúc ở 0.

Ví dụ, `())(` có tổng số ngoặc mở bằng số ngoặc đóng nhưng không hợp lệ: sau ba ký tự, độ cân bằng là \(-1\). Một dấu ngoặc đóng đã xuất hiện khi không còn ngoặc mở chưa ghép.

### 2.2. Ví dụ với ba cặp ngoặc

Có đúng 5 chuỗi:

```text
((()))
(()())
(())()
()(())
()()()
```

Do đó số chuỗi ngoặc đúng với ba cặp ngoặc bằng \(C_3=5\).

Với 0 cặp ngoặc, chuỗi rỗng là chuỗi hợp lệ duy nhất. Đây là cách hiểu tự nhiên của \(C_0=1\).

## 3. Từ phép ghép ngoặc đến truy hồi Catalan

Mọi chuỗi ngoặc đúng không rỗng bắt đầu bằng `(`. Dấu ngoặc mở đầu tiên có một dấu ngoặc đóng ghép với nó, xác định duy nhất cách viết:

```text
( A ) B
```

Trong đó:

- `A` là một chuỗi ngoặc đúng nằm bên trong cặp đầu tiên.
- `B` là một chuỗi ngoặc đúng nằm sau cặp đó.

Nếu `A` có \(i\) cặp ngoặc, cặp ngoài đóng góp 1 cặp, nên `B` có:

\[
n-1-i
\]

cặp.

Với \(i\) cố định:

- Có \(C_i\) cách chọn `A`.
- Có \(C_{n-1-i}\) cách chọn `B`.
- Hai lựa chọn độc lập, nên có \(C_iC_{n-1-i}\) cách ghép.

Cộng theo \(i=0,1,\ldots,n-1\):

\[
C_n=\sum_{i=0}^{n-1}C_iC_{n-1-i}.
\]

### Vì sao không đếm trùng?

Dấu ngoặc đóng ghép với ký tự đầu tiên là vị trí đầu tiên mà độ cân bằng trở lại 0. Vị trí đó duy nhất, nên `A`, `B` và \(i\) đều được xác định duy nhất từ chuỗi.

Ngược lại, với bất kỳ hai chuỗi đúng `A`, `B`, biểu thức `(A)B` luôn đúng. Vì vậy, phép phân rã vừa đầy đủ vừa không trùng lặp.

Đây là mẫu cần kiểm tra khi nhận ra truy hồi Catalan trong một bài toán mới: phải có một phép tách thành hai phần **duy nhất và đảo được**, không chỉ một phép tách có vẻ giống nhau về hình thức.

## 4. Đường đi Dyck và công thức đóng

### 4.1. Chuyển ngoặc thành đường đi

Thay mỗi ký tự:

- `(` bằng bước lên \(U=(1,1)\).
- `)` bằng bước xuống \(D=(1,-1)\).

Một chuỗi ngoặc đúng với \(n\) cặp tương ứng với một đường đi:

- Bắt đầu tại \((0,0)\).
- Có \(n\) bước lên và \(n\) bước xuống.
- Kết thúc tại \((2n,0)\).
- Không có điểm nào dưới trục hoành.

Đây là một **đường đi Dyck** có nửa độ dài \(n\).

Điều kiện không xuống dưới trục chính là điều kiện mọi tiền tố có độ cân bằng không âm. Vì việc đổi ký tự thành bước đi có phép đảo rõ ràng, đây là một song ánh.

### 4.2. Đếm mọi đường đi rồi trừ đường xấu

Nếu bỏ điều kiện không xuống dưới trục, ta chỉ cần chọn vị trí của \(n\) bước lên trong \(2n\) bước:

\[
\binom{2n}{n}.
\]

Để tính số đường hợp lệ, cần đếm những đường **xấu**, tức có lúc đạt độ cao \(-1\).

Với \(n\ge1\), lấy một đường xấu và xét đoạn đầu từ điểm xuất phát đến lần đầu đạt độ cao \(-1\). Đổi mọi bước lên thành bước xuống và ngược lại trong đoạn đó.

Trước khi đổi, đoạn này có nhiều hơn một bước xuống so với bước lên. Sau khi đổi, toàn bộ đường có:

- \(n+1\) bước lên.
- \(n-1\) bước xuống.

Đường mới kết thúc ở độ cao 2, và không có yêu cầu về việc nằm trên hay dưới trục.

Phép đổi có thể đảo ngược: với một đường gồm \(n+1\) bước lên và \(n-1\) bước xuống, xét đoạn đầu đến lần đầu đạt độ cao 1, rồi đổi hướng mọi bước trong đoạn đó. Kết quả là một đường có \(n\) bước lên, \(n\) bước xuống và có tiền tố đạt độ cao \(-1\).

Như vậy, số đường xấu bằng:

\[
\binom{2n}{n+1}.
\]

Đây là lập luận phản xạ: không chỉ trừ một số lượng đoán được, mà dựng một song ánh để đếm chính xác phần bị loại.

### 4.3. Rút gọn công thức

Ta có:

\[
C_n=\binom{2n}{n}-\binom{2n}{n+1}.
\]

Vì:

\[
\binom{2n}{n+1}
=\binom{2n}{n}\frac{n}{n+1},
\]

nên:

\[
\boxed{C_n=\frac{1}{n+1}\binom{2n}{n}.}
\]

Công thức cũng đúng với \(n=0\), cho \(C_0=1\).

Ví dụ:

\[
C_4=\frac15\binom84=\frac{70}{5}=14.
\]

Việc \(\binom{2n}{n}\) luôn chia hết cho \(n+1\) trong biểu thức này được giải thích bởi ý nghĩa tổ hợp của \(C_n\). Không nên diễn giải phép chia đó thành “mỗi chuỗi hợp lệ có \(n+1\) biểu diễn” nếu chưa có một mô hình và chứng minh riêng cho cách diễn giải ấy.

## 5. Cây nhị phân có thứ tự

### 5.1. Cây nhị phân đầy đủ với n nút trong

Xét cây nhị phân có gốc thỏa mãn:

- Mỗi nút trong có đúng hai con.
- Con trái và con phải được phân biệt.
- Không gắn nhãn riêng cho các nút.

Một cây như vậy gọi là cây nhị phân đầy đủ có thứ tự. Nếu có \(n\) nút trong thì có \(n+1\) lá.

Gọi số dạng cây là \(T_n\). Với \(n=0\), cây chỉ gồm một lá, nên \(T_0=1\).

Với \(n\ge1\), gốc là một nút trong. Nếu cây con trái có \(i\) nút trong thì cây con phải có \(n-1-i\) nút trong. Vì trái và phải phân biệt:

\[
T_n=\sum_{i=0}^{n-1}T_iT_{n-1-i}.
\]

Cùng truy hồi và điều kiện đầu với Catalan, nên:

\[
T_n=C_n.
\]

Ở mô hình này, tham số \(n\) đếm **nút trong**, không phải tổng số nút. Tổng số nút là \(2n+1\).

### 5.2. Cây nhị phân với n nút, cho phép thiếu con

Có một mô hình khác cũng được Catalan đếm: cây nhị phân có gốc với đúng \(n\) nút, mỗi nút có vị trí con trái và con phải, một trong hai vị trí có thể rỗng.

Trường hợp \(n=0\) là cây rỗng. Với \(n\ge1\), bỏ gốc đi còn hai cây con có tổng \(n-1\) nút, nên lại nhận cùng truy hồi.

Hai mô hình đều cho \(C_n\), nhưng ý nghĩa của \(n\) khác nhau:

| Mô hình | \(n\) đếm gì? | Trường hợp \(n=0\) |
|---|---|---|
| Cây đầy đủ có thứ tự | Nút trong | Một lá |
| Cây nhị phân cho phép thiếu con | Tổng số nút | Cây rỗng |

Nếu không phân biệt con trái và con phải, cách đếm thay đổi. Hai cây đối xứng qua gốc có thể bị đồng nhất, và không thể giữ nguyên truy hồi tích trên mà không kiểm tra lại.

### 5.3. Dạng cây tìm kiếm nhị phân

Với \(n\) khóa phân biệt có thứ tự đã cố định, số dạng cây tìm kiếm nhị phân là \(C_n\).

Chọn khóa thứ \(i+1\) theo thứ tự tăng làm gốc. Khi đó:

- \(i\) khóa nhỏ hơn buộc phải ở cây con trái.
- \(n-1-i\) khóa lớn hơn buộc phải ở cây con phải.

Số cách là \(C_iC_{n-1-i}\), rồi cộng theo gốc.

Mỗi dạng cây nhị phân xác định duy nhất cách gắn các khóa để thỏa điều kiện tìm kiếm, thông qua thứ tự duyệt giữa. Đây không phải số thứ tự chèn khóa: nhiều thứ tự chèn khác nhau có thể tạo cùng một cây.

## 6. Những cấu trúc khác được Catalan đếm

### 6.1. Đặt ngoặc đầy đủ cho n + 1 toán hạng

Cho \(n+1\) toán hạng có thứ tự cố định và một phép toán hai ngôi. Số cách đặt ngoặc để xác định hoàn toàn thứ tự thực hiện là:

\[
C_n.
\]

Ví dụ, bốn toán hạng \(a,b,c,d\) có 5 cách:

```text
(((a · b) · c) · d)
((a · (b · c)) · d)
((a · b) · (c · d))
(a · ((b · c) · d))
(a · (b · (c · d)))
```

Mỗi phép toán là một nút trong của cây nhị phân đầy đủ; mỗi toán hạng là một lá. Thứ tự toán hạng không thay đổi.

Nếu phép toán có tính kết hợp, các cách đặt ngoặc có thể cho cùng giá trị, nhưng vẫn là những cấu trúc đánh giá khác nhau. Ta đang đếm cấu trúc cú pháp, không phải số giá trị kết quả phân biệt.

### 6.2. Chia đa giác lồi thành các tam giác

Với \(n\ge1\), số cách dùng các đường chéo không cắt nhau để chia một đa giác lồi có \(n+2\) đỉnh thành tam giác là:

\[
C_n.
\]

Các đỉnh ở vị trí cố định; không đồng nhất hai cách chia chỉ vì quay hoặc phản xạ đa giác.

Chọn một cạnh biên làm cạnh gốc. Mỗi cách chia có đúng một tam giác kề cạnh đó. Đỉnh thứ ba của tam giác chia phần còn lại thành hai vùng có thể tiếp tục chia độc lập, dẫn đến truy hồi Catalan. Khi một vùng suy biến thành một cạnh và không còn tam giác nào cần tạo, ta quy ước nó đóng góp một cách, tương ứng với \(C_0=1\).

Ví dụ:

- Tam giác: \(C_1=1\) cách.
- Tứ giác lồi: \(C_2=2\) cách, theo hai đường chéo.
- Ngũ giác lồi: \(C_3=5\) cách.

Công thức không áp dụng nguyên trạng cho một đa giác không lồi, vì một số đường chéo hoặc tam giác có thể nằm ngoài đa giác.

### 6.3. Ghép cặp không giao nhau trên đường tròn

Đặt \(2n\) điểm phân biệt theo thứ tự cố định trên một đường tròn. Ghép chúng thành \(n\) cặp, vẽ dây nối mỗi cặp, và yêu cầu không có hai dây cắt nhau trong lòng đường tròn.

Số cách là:

\[
C_n.
\]

Xét điểm 1. Nếu nó ghép với điểm \(2i+2\), phía trong một cung có \(2i\) điểm, phía còn lại có \(2(n-1-i)\) điểm. Để không cắt dây đã chọn, hai phía phải được ghép độc lập, cho \(C_iC_{n-1-i}\) cách.

Với 4 điểm, có 3 cách ghép cặp nếu không xét giao nhau, nhưng chỉ có 2 cách không giao nhau. Cặp dây \((1,3)\) và \((2,4)\) bị loại vì chúng cắt nhau.

### 6.4. Các lịch thao tác đẩy–lấy hợp lệ của ngăn xếp

Xét một lịch gồm \(n\) thao tác `push` và \(n\) thao tác `pop`, bắt đầu và kết thúc với ngăn xếp rỗng, không được `pop` khi ngăn xếp rỗng.

Đổi `push` thành `(` và `pop` thành `)`. Số phần tử trong ngăn xếp sau một tiền tố chính là độ cân bằng của chuỗi ngoặc.

Do đó có \(C_n\) lịch loại thao tác hợp lệ. Ở đây ta đếm thứ tự `push`–`pop`, chưa gắn thêm sự lựa chọn giá trị dữ liệu cho từng lần `push`.

## 7. Cách nhận ra một bài toán Catalan

Các dấu hiệu thường gặp:

- Có một điều kiện tiền tố không được vượt qua biên.
- Cấu trúc có cặp mở–đóng hoặc một phần tử gốc.
- Cấu trúc không rỗng phân rã thành hai phần có thứ tự.
- Một đơn vị được dùng cho gốc hoặc cặp ngoài, còn \(n-1\) đơn vị chia cho hai phần.
- Có một cấu trúc kích thước 0 đóng vai trò đơn vị ghép.

Tuy vậy, thấy hai phần nhỏ hơn chưa đủ. Cần kiểm tra:

1. Phép phân rã có xác định duy nhất không?
2. Mọi cặp cấu trúc con hợp lệ có ghép thành cấu trúc hợp lệ không?
3. Hai phần có thực sự được chọn độc lập không?
4. Tham số kích thước có đúng là \(i\) và \(n-1-i\) không?
5. Các cấu trúc có được đồng nhất thêm bởi quay, phản xạ hoặc đổi nhãn không?

Nếu có ràng buộc chéo giữa hai phần, phép nhân \(C_iC_{n-1-i}\) có thể không đúng. Nếu trái và phải không được phân biệt, phép hoán đổi hai phần có thể gây đếm trùng.

## 8. Tính số Catalan trong chương trình

### 8.1. Quy hoạch động từ định nghĩa

```text
C[0] = 1

for size = 1..n:
    C[size] = 0
    for left = 0..size-1:
        right = size - 1 - left
        C[size] += C[left] * C[right]

return C[n]
```

Thuật toán dùng \(O(n^2)\) phép toán số học và \(O(n)\) ô nhớ. Nó phản ánh trực tiếp việc thử mọi kích thước của thành phần bên trái.

Các số tăng nhanh, nên nếu cần kết quả nguyên chính xác, phải chọn kiểu số đủ rộng hoặc dùng số nguyên lớn. Chẳng hạn:

\[
C_{20}=6\,564\,120\,420,
\]

đã vượt miền số nguyên có dấu 32 bit.

### 8.2. Tính nhân dần bằng công thức tỉ số

Từ công thức đóng:

\[
\boxed{C_{n+1}=C_n\frac{2(2n+1)}{n+2}\quad(n\ge0).}
\]

Ví dụ:

\[
C_4=C_3\frac{2(2\cdot3+1)}{3+2}
=5\cdot\frac{14}{5}=14.
\]

Phải nhân trước rồi chia bằng số học chính xác. Phân số riêng \(2(2n+1)/(n+2)\) không phải lúc nào cũng là số nguyên, dù kết quả sau khi nhân với \(C_n\) luôn nguyên.

### 8.3. Java với BigInteger

```java
import java.math.BigInteger;

public final class Catalan {
    public static BigInteger count(int n) {
        if (n < 0) {
            throw new IllegalArgumentException("n phai khong am");
        }

        BigInteger result = BigInteger.ONE; // C_0
        for (int i = 0; i < n; i++) {
            BigInteger numerator = BigInteger.valueOf(4L * i + 2);
            BigInteger denominator = BigInteger.valueOf((long) i + 2);
            result = result.multiply(numerator).divide(denominator);
        }
        return result;
    }
}
```

Sau \(i\) bước cập nhật, giá trị đang lưu là \(C_i\). Mỗi phép chia được thực hiện sau phép nhân và chia hết theo công thức tỉ số.

Các trường hợp minh họa:

```java
Catalan.count(0); // 1
Catalan.count(3); // 5
Catalan.count(5); // 42
```

Thuật toán dùng \(O(n)\) bước nhân–chia số nguyên lớn. Đây là số bước số học, không phải độ phức tạp bit đầy đủ: số chữ số của kết quả và các số trung gian tăng theo \(n\).

Nếu chỉ cần kết quả theo một môđun, công thức truy hồi dùng cộng–nhân modulo thuận tiện. Không được thay phép chia số nguyên trong công thức tỉ số bằng phép chia tùy ý trên phần dư; cần kiểm tra điều kiện tồn tại nghịch đảo modulo hoặc dùng phương pháp khác.

## 9. Sinh chuỗi ngoặc đúng

Đếm số cấu trúc và liệt kê mọi cấu trúc là hai nhiệm vụ khác nhau. Có thể tính một số \(C_n\) mà không tạo ra toàn bộ \(C_n\) chuỗi.

Để sinh chuỗi ngoặc đúng, dùng hai bộ đếm:

- `open`: số ngoặc mở đã dùng.
- `close`: số ngoặc đóng đã dùng.

Quy tắc mở rộng tiền tố:

```text
generate(open, close, prefix):
    if open == n and close == n:
        emit(prefix)
        return

    if open < n:
        generate(open + 1, close, prefix + "(")

    if close < open:
        generate(open, close + 1, prefix + ")")
```

Điều kiện `close < open` ngăn việc tạo một tiền tố có nhiều ngoặc đóng hơn ngoặc mở. Điều kiện `open < n` giới hạn đúng số cặp cần sinh.

Mỗi chuỗi hợp lệ có một đường đi duy nhất trong cây tìm kiếm theo các ký tự của nó, nên không bị tạo lặp. Mọi tiền tố của một chuỗi hợp lệ đều thỏa các điều kiện mở rộng, nên không bị bỏ sót.

Có \(C_n\) kết quả, mỗi chuỗi dài \(2n\). Nếu xuất đầy đủ từng ký tự, riêng kích thước đầu ra đã là \(\Theta(nC_n)\) với \(n\ge1\). Một thuật toán đếm nhanh không làm mất chi phí bắt buộc này của việc liệt kê.

Với \(n=0\), hàm sinh phát ra chuỗi rỗng đúng một lần.

## 10. Hàm sinh và tốc độ tăng trưởng

### 10.1. Phương trình hàm sinh

Đặt chuỗi lũy thừa hình thức:

\[
C(x)=\sum_{n\ge0}C_nx^n.
\]

Từ truy hồi Catalan:

\[
C(x)=1+xC(x)^2.
\]

Số 1 đại diện cho cấu trúc rỗng. Nhân tử \(x\) đại diện cho gốc hoặc cặp ngoài. Tích \(C(x)^2\) mô tả hai cấu trúc con có thứ tự, trong đó tích các hệ số tự động cộng theo mọi cách chia kích thước.

Giải phương trình bậc hai và chọn nhánh có hệ số hằng bằng 1:

\[
C(x)=\frac{1-\sqrt{1-4x}}{2x}.
\]

Biểu thức được hiểu theo khai triển chuỗi tại 0; hệ số hằng vẫn là 1 dù dạng phân thức có \(x\) ở mẫu. Nó cung cấp một cách khác để liên hệ truy hồi với công thức đóng.

### 10.2. Ước lượng tiệm cận

Từ công thức đóng và xấp xỉ Stirling cho giai thừa:

\[
\boxed{C_n\sim\frac{4^n}{\sqrt{\pi}\,n^{3/2}}.}
\]

Ký hiệu \(a_n\sim b_n\) có nghĩa \(a_n/b_n\to1\) khi \(n\to\infty\).

Số Catalan vẫn tăng theo cấp số mũ, dù nhỏ hơn hệ số trung tâm \(\binom{2n}{n}\) một thừa số \(n+1\). Điều này giải thích vì sao việc sinh mọi cây hoặc mọi cách đặt ngoặc nhanh chóng trở nên tốn kém khi tăng kích thước đầu vào.

## 11. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách sửa |
|---|---|
| Chỉ kiểm tra tổng ngoặc mở bằng tổng ngoặc đóng | Phải kiểm tra mọi tiền tố có độ cân bằng không âm |
| Dùng \(\binom{2n}{n}\) làm số chuỗi ngoặc đúng | Công thức đó đếm cả những chuỗi vi phạm tiền tố |
| Đặt \(C_0=0\) vì “không có gì để chọn” | Có một cấu trúc rỗng; nó là trường hợp cơ sở cần thiết |
| Nhầm n toán hạng với n cặp ngoặc | \(n+1\) toán hạng có \(C_n\) cách đặt ngoặc đầy đủ |
| Dùng \(C_n\) cho mọi loại cây nhị phân | Phải xác định thứ tự trái–phải, nhãn và tham số kích thước |
| Dùng \(C_n\) cho đa giác có n đỉnh | Đa giác lồi có \(m\ge3\) đỉnh có \(C_{m-2}\) cách chia tam giác |
| Chia thêm cho số phép quay hoặc phản xạ | Phải xem đề có đồng nhất theo đối xứng không và kiểm tra số lần lặp |
| Tính phân số tỉ số bằng phép chia nguyên trước | Nhân với \(C_n\) trước, rồi chia bằng biểu diễn chính xác |
| Suy từ đếm nhanh ra liệt kê nhanh | Liệt kê còn phải trả chi phí của toàn bộ đầu ra |

## 12. Bài tập tự luyện có lời giải

### Bài 1. Nhận diện chuỗi hợp lệ

Chuỗi `(()))(` có phải chuỗi ngoặc đúng không?

**Lời giải:** không. Chuỗi có ba ngoặc mở và ba ngoặc đóng, nhưng sau năm ký tự, độ cân bằng bằng \(-1\). Điều kiện về tổng số lượng đúng, điều kiện tiền tố sai.

### Bài 2. Tính từ truy hồi

Tính \(C_4\) từ \(C_0=1,C_1=1,C_2=2,C_3=5\).

**Lời giải:**

\[
C_4=C_0C_3+C_1C_2+C_2C_1+C_3C_0
=5+2+2+5=14.
\]

### Bài 3. Chọn đúng chỉ số

Một biểu thức có 6 toán hạng theo thứ tự cố định. Có bao nhiêu cách đặt ngoặc đầy đủ cho phép toán hai ngôi?

**Lời giải:** cần 5 phép toán, tương ứng với 5 nút trong của cây đầy đủ. Số cách là:

\[
C_5=42.
\]

### Bài 4. Chia đa giác

Có bao nhiêu cách chia một lục giác lồi có các đỉnh cố định thành tam giác bằng các đường chéo không cắt nhau?

**Lời giải:** lục giác có \(6=4+2\) đỉnh, nên số cách là:

\[
C_4=14.
\]

Không chia thêm cho 6, vì đề đang phân biệt các đỉnh ở vị trí cố định và không đồng nhất các cách chia theo phép quay.

### Bài 5. Phân biệt hai tham số của cây

Một cây nhị phân đầy đủ có thứ tự có 4 nút trong. Nó có bao nhiêu lá, bao nhiêu nút tổng cộng và bao nhiêu dạng?

**Lời giải:** có \(4+1=5\) lá, tổng cộng \(2\cdot4+1=9\) nút, và có:

\[
C_4=14
\]

dạng. Dùng \(C_9\) sẽ sai vì chỉ số của mô hình này đếm nút trong.

### Bài 6. Vì sao chia trước gây sai?

Dùng công thức \(C_{n+1}=C_n\cdot2(2n+1)/(n+2)\) để tính từ \(C_3=5\). Nếu lấy phép chia nguyên \(14/5\) trước, kết quả là gì?

**Lời giải:** \(14/5\) bị làm tròn xuống thành 2, nên chương trình cho \(5\cdot2=10\), sai với \(C_4=14\).

Phải tính \((5\cdot14)/5=14\), đồng thời bảo đảm phép nhân trung gian không tràn số.

## 13. Các ý cần ghi nhớ

- Số Catalan thỏa \(C_0=1\) và \(C_n=\sum_{i=0}^{n-1}C_iC_{n-1-i}\).
- Công thức đóng là \(C_n=\binom{2n}{n}/(n+1)\).
- Chuỗi ngoặc đúng, đường đi Dyck và các mô hình cây có thứ tự cho những cách hiểu khác nhau của cùng dãy.
- Mỗi ứng dụng có một tham số kích thước riêng: cặp ngoặc, nút trong, tổng số nút hoặc số đỉnh trừ 2.
- Nhận ra Catalan cần một phép phân rã đầy đủ, không trùng lặp và có hai thành phần độc lập.
- Số lượng cấu trúc tăng theo cấp số mũ; tính một số đếm và xuất mọi cấu trúc có chi phí khác nhau.