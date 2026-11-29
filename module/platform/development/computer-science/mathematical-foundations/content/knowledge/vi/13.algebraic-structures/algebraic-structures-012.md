# Ứng dụng cấu trúc đại số trong mã hóa và tính toán

Một chuỗi bit có thể là dữ liệu, một từ mã có phần dư thừa để sửa lỗi, một phần tử trường hữu hạn hoặc cách biểu diễn một phép biến đổi. Cùng kiểu lưu trữ không làm những đối tượng này có cùng phép toán. Muốn tính đúng, ta phải biết đang cộng, nhân hay lấy nghịch đảo trong cấu trúc nào.

Cấu trúc đại số cung cấp những quy luật đủ mạnh để thiết kế thuật toán: monoid cho phép gom nhóm phép tính; nhóm cho phép hoàn tác; vành hỗ trợ tính toán bằng cộng và nhân; trường cho phép chia cho mọi phần tử khác \(0\). Trong mã hóa dữ liệu, các ánh xạ tuyến tính và đa thức còn giúp mô tả chính xác khả năng phát hiện hoặc sửa lỗi.

Bài học đi qua các ví dụ cụ thể để thấy tiên đề đại số chuyển thành công thức, thuật toán và điều kiện đúng đắn như thế nào.

## 1. Mỗi cấu trúc cho phép làm điều gì?

| Cấu trúc | Quy luật hoặc khả năng chính | Ý nghĩa tính toán |
|---|---|---|
| Monoid | Phép toán kết hợp, có đơn vị | Tính lặp, ghép các kết quả, lũy thừa nhanh |
| Nhóm | Mỗi phần tử có nghịch đảo | Hoàn tác và khử một phép biến đổi |
| Vành | Cộng tạo nhóm Abel, nhân kết hợp, có phân phối | Biến đổi biểu thức và tính đa thức |
| Trường | Mọi phần tử khác \(0\) có nghịch đảo nhân | Giải phương trình tuyến tính bằng phép chia hợp lệ |
| Đồng cấu | Ánh xạ tương thích với phép toán | Chuyển biểu diễn hoặc rút gọn tính toán có chứng minh |

Không cần mọi bài toán đều dùng cấu trúc mạnh nhất. Lũy thừa với số mũ không âm chỉ cần monoid; không cần mọi phần tử đều có nghịch đảo. Ngược lại, một thuật toán tùy ý chia cho hệ số khác \(0\) cần điều kiện mạnh hơn chỉ có vành.

## 2. Trường hai phần tử và phép toán trên bit

Xét tập:

\[
\mathbb F_2=\{0,1\}.
\]

Phép cộng và nhân là phép cộng, nhân số nguyên rồi lấy số dư mô-đun \(2\):

| \(+\) | 0 | 1 |
|---|---:|---:|
| 0 | 0 | 1 |
| 1 | 1 | 0 |

| \(\cdot\) | 0 | 1 |
|---|---:|---:|
| 0 | 0 | 0 |
| 1 | 0 | 1 |

Trên bit, cộng tương ứng với XOR và nhân tương ứng với AND. Phần tử khác \(0\) duy nhất là \(1\), có nghịch đảo là chính nó, nên đây là trường.

Đặc biệt:

\[
1+1=0,
\qquad -a=a\quad(a\in\mathbb F_2).
\]

Vì thế cộng và trừ trong \(\mathbb F_2\) trùng nhau.

### 2.1. Vector bit

Một dãy \(n\) bit được xem là vector trong \(\mathbb F_2^n\). Phép cộng vector là XOR từng tọa độ:

\[
(1,0,1)+(0,1,1)=(1,1,0).
\]

Mọi vector là số đối của chính nó. Phép nhân ma trận–vector thực hiện bằng nhân và cộng trong \(\mathbb F_2\), không dùng phép cộng số nguyên thông thường cho kết quả cuối.

Tập vector bit với XOR là một nhóm Abel. Điều đó không tự làm nó thành một trường: muốn có phép nhân trường trên toàn bộ vector cần định nghĩa thêm một phép nhân thích hợp.

## 3. Mã hóa dữ liệu bằng cách thêm ràng buộc đại số

Giả sử dữ liệu có \(k\) bit. Bộ mã hóa ánh xạ:

\[
E:\mathbb F_2^k\to\mathbb F_2^n,
\qquad n>k.
\]

Các vector \(E(d)\) hợp lệ tạo thành tập từ mã \(C\). Do chỉ một phần các vector dài \(n\) là từ mã hợp lệ, ta có thể kiểm tra xem dữ liệu nhận được có vi phạm ràng buộc không.

Nếu \(E\) tuyến tính:

\[
E(d+d')=E(d)+E(d'),
\]

thì tập từ mã đóng dưới phép cộng vector. Nó là một không gian con của \(\mathbb F_2^n\), đồng thời là một nhóm con theo XOR.

Việc tăng từ \(k\) lên \(n\) bit tạo **phần dư thừa**, không phải nén dữ liệu. Phần dư thừa giúp phân biệt một số dạng sai khác giữa từ mã hợp lệ và dữ liệu nhận được.

### 3.1. Một bit chẵn lẻ

Với dữ liệu \(d_1,\ldots,d_k\), đặt:

\[
p=d_1+\cdots+d_k\quad\text{trong }\mathbb F_2.
\]

Gửi thêm \(p\). Tổng toàn bộ \(k+1\) bit bằng \(0\). Nếu đúng một bit bị lật, tổng mới bằng \(1\), nên phát hiện được lỗi.

Nhưng phép kiểm tra này không cho biết bit nào sai. Nếu hai bit bị lật, hai thay đổi cộng lại thành \(0\), nên lỗi có thể không được phát hiện.

Muốn định vị một lỗi, cần nhiều phương trình kiểm tra độc lập hơn.

## 4. Ví dụ mã Hamming \((7,4)\)

Mã này biến bốn bit dữ liệu thành bảy bit. Đánh số vị trí từ \(1\) đến \(7\):

\[
c=(p_1,p_2,d_1,p_4,d_2,d_3,d_4).
\]

Các bit kiểm tra nằm ở vị trí \(1,2,4\). Chọn:

\[
p_1=d_1+d_2+d_4,
\]

\[
p_2=d_1+d_3+d_4,
\]

\[
p_4=d_2+d_3+d_4,
\]

trong đó mọi phép cộng đều là XOR.

Với dữ liệu \((d_1,d_2,d_3,d_4)=(1,0,1,1)\):

\[
p_1=0,\qquad p_2=1,\qquad p_4=0,
\]

nên từ mã là:

\[
c=(0,1,1,0,0,1,1).
\]

### 4.1. Ma trận kiểm tra

Định nghĩa:

\[
H=
\begin{pmatrix}
1&0&1&0&1&0&1\\
0&1&1&0&0&1&1\\
0&0&0&1&1&1&1
\end{pmatrix}.
\]

Xem từ mã là vector cột. Các công thức bit kiểm tra bảo đảm:

\[
Hc=0.
\]

Ba hàng tương ứng với ba nhóm vị trí có bit thấp nhất, bit thứ hai hoặc bit thứ ba bằng \(1\) trong biểu diễn nhị phân của chỉ số vị trí.

Ví dụ cột thứ \(6\) là \((0,1,1)^{\mathsf T}\), biểu diễn \(6=0+2\cdot1+4\cdot1\).

### 4.2. Syndrome định vị một lỗi

Giả sử vector nhận được là:

\[
r=c+e,
\]

trong đó \(e\) đánh dấu các vị trí bị lật. Tính **syndrome**:

\[
s=Hr=H(c+e)=Hc+He=He.
\]

Nếu chỉ vị trí \(j\) sai, \(e\) có đúng một bit \(1\), nên \(He\) chính là cột thứ \(j\) của \(H\). Các cột khác nhau và khác \(0\), vì vậy syndrome xác định đúng vị trí lỗi đơn.

Với các thành phần syndrome \((s_1,s_2,s_4)\), vị trí lỗi là:

\[
j=s_1+2s_2+4s_4.
\]

### 4.3. Theo dõi ví dụ có một bit sai

Từ mã ban đầu là \((0,1,1,0,0,1,1)\). Nếu vị trí \(6\) bị lật, nhận được:

\[
r=(0,1,1,0,0,0,1).
\]

Ta có:

\[
s_1=r_1+r_3+r_5+r_7=0,
\]

\[
s_2=r_2+r_3+r_6+r_7=1,
\]

\[
s_4=r_4+r_5+r_6+r_7=1.
\]

Do đó \(j=0+2+4=6\). Lật lại bit thứ \(6\) khôi phục từ mã, rồi đọc dữ liệu ở các vị trí \(3,5,6,7\).

### 4.4. Điều kiện sửa lỗi phải được giữ rõ

Thuật toán trên bảo đảm sửa đúng khi có **nhiều nhất một bit lỗi** trong từ nhận.

Nếu có hai vị trí khác nhau bị lật, syndrome là tổng hai cột, vẫn khác \(0\), nhưng có thể trùng một cột thứ ba. Một bộ giải mã luôn xem syndrome như vị trí của một lỗi đơn sẽ lật thêm bit thứ ba và sửa nhầm.

Vì thế, việc thấy syndrome khác \(0\) chứng minh có vi phạm kiểm tra; tự động lật theo syndrome chỉ có bảo đảm sửa đúng dưới giả thiết số lỗi đã nêu. Việc kiểm tra lại syndrome bằng \(0\) sau khi sửa cũng chưa loại được trường hợp sửa nhầm nhiều lỗi.

## 5. Minh họa Hamming \((7,4)\) bằng Java

```java
import java.util.Arrays;

public class Hamming74 {
    static void validateBits(int[] bits, int expectedLength) {
        if (bits.length != expectedLength) {
            throw new IllegalArgumentException("Wrong length");
        }
        for (int bit : bits) {
            if (bit != 0 && bit != 1) {
                throw new IllegalArgumentException("Bits must be 0 or 1");
            }
        }
    }

    static int[] encode(int[] data) {
        validateBits(data, 4);
        int d1 = data[0];
        int d2 = data[1];
        int d3 = data[2];
        int d4 = data[3];
        int p1 = d1 ^ d2 ^ d4;
        int p2 = d1 ^ d3 ^ d4;
        int p4 = d2 ^ d3 ^ d4;
        return new int[]{p1, p2, d1, p4, d2, d3, d4};
    }

    static int syndromePosition(int[] received) {
        validateBits(received, 7);
        int s1 = received[0] ^ received[2]
            ^ received[4] ^ received[6];
        int s2 = received[1] ^ received[2]
            ^ received[5] ^ received[6];
        int s4 = received[3] ^ received[4]
            ^ received[5] ^ received[6];
        return s1 + 2 * s2 + 4 * s4;
    }

    static int[] correctAssumingAtMostOneError(int[] received) {
        int position = syndromePosition(received);
        int[] corrected = received.clone();
        if (position != 0) {
            corrected[position - 1] ^= 1;
        }
        return corrected;
    }

    static int[] decodeAssumingAtMostOneError(int[] received) {
        int[] corrected = correctAssumingAtMostOneError(received);
        return new int[]{
            corrected[2], corrected[4], corrected[5], corrected[6]
        };
    }

    public static void main(String[] args) {
        int[] encoded = encode(new int[]{1, 0, 1, 1});
        int[] received = encoded.clone();
        received[5] ^= 1; // vị trí toán học 6, chỉ số Java 5

        System.out.println(Arrays.toString(encoded));
        // [0, 1, 1, 0, 0, 1, 1]
        System.out.println(syndromePosition(received));
        // 6
        System.out.println(Arrays.toString(
            decodeAssumingAtMostOneError(received)
        ));
        // [1, 0, 1, 1]
    }
}
```

Đoạn mã giả định các mảng khác `null`. Tên hàm giải mã nêu rõ giả thiết lỗi đơn; hàm không tự chứng minh số bit lỗi thực tế. Các chỉ số Java bắt đầu từ \(0\), còn công thức Hamming dùng vị trí từ \(1\), nên cần giữ phép chuyển `position - 1` nhất quán.

Vì các bit kiểm tra là tổ hợp tuyến tính của dữ liệu, bộ mã hóa bảo toàn XOR. Nó là một đồng cấu nhóm từ bốn bit dữ liệu vào bảy bit, đồng thời đơn ánh vì các bit dữ liệu xuất hiện nguyên vẹn ở các vị trí quy định. Do đó nó là đẳng cấu từ nhóm dữ liệu lên chính nhóm con các từ mã hợp lệ, không phải lên toàn bộ \(\mathbb F_2^7\).

## 6. Mã kiểm tra dựa trên đa thức

Một chuỗi bit có thể biểu diễn đa thức hệ số trong \(\mathbb F_2\). Ví dụ:

\[
1101\longleftrightarrow x^3+x^2+1.
\]

Cộng và trừ đa thức đều dùng XOR các hệ số. Nhân đa thức rồi rút gọn theo một đa thức cố định tạo một kiểu tính khác với nhân số nguyên rồi lấy dư theo một số nguyên.

### 6.1. Thêm phần dư đa thức

Chọn đa thức sinh \(g(x)\) có bậc \(r\). Với đa thức dữ liệu \(m(x)\):

1. Nhân \(m(x)\) với \(x^r\), tương ứng thêm \(r\) bit \(0\).
2. Chia có dư cho \(g(x)\), thu số dư đa thức \(s(x)\), với \(\deg s<r\) nếu \(s\ne0\).
3. Gửi đa thức từ mã:

\[
c(x)=x^r m(x)+s(x).
\]

Vì phép trừ và cộng trùng nhau trong \(\mathbb F_2\), ta có:

\[
c(x)\equiv0\pmod{g(x)}.
\]

Bên nhận chia lại cho \(g(x)\). Số dư khác \(0\) cho biết dữ liệu nhận không còn thỏa ràng buộc.

### 6.2. Ví dụ nhỏ

Chọn:

\[
g(x)=x^3+x+1,
\qquad m(x)=x^3+x^2+1.
\]

Dữ liệu là `1101`, bậc \(g\) bằng \(3\), nên bắt đầu từ:

\[
x^3m(x)=x^6+x^5+x^3.
\]

Chia đa thức này cho \(g(x)\) trong \(\mathbb F_2[x]\) cho số dư \(1\), biểu diễn bằng ba bit `001`. Từ mã là:

```text
1101 001
```

Đa thức tương ứng \(x^6+x^5+x^3+1\) chia hết cho \(g(x)\).

### 6.3. Sai khác nào không bị phát hiện?

Nếu truyền \(c(x)\) nhưng nhận \(c(x)+e(x)\), phần dư kiểm tra bằng phần dư của \(e(x)\), vì \(c(x)\) đã chia hết cho \(g(x)\).

Lỗi không bị phát hiện khi và chỉ khi:

\[
g(x)\mid e(x).
\]

Vì vậy khả năng phát hiện lỗi phụ thuộc lựa chọn đa thức sinh và lớp lỗi đang xét. Một phần dư bằng \(0\) không chứng minh dữ liệu nhận bằng dữ liệu đã gửi. Đây là ý tưởng đại số nền tảng của các mã kiểm tra theo phần dư đa thức, trong đó có CRC.

## 7. Biến đổi có thể giải ngược và vai trò của nhóm

Một kiểu mã hóa thay thế đơn giản ánh xạ các ký hiệu vào số dư mô-đun \(m\), rồi dùng:

\[
E(x)=ax+b\pmod m.
\]

Muốn giải ngược, cần nghịch đảo của \(a\):

\[
D(y)=a^{-1}(y-b)\pmod m.
\]

Điều kiện là:

\[
\gcd(a,m)=1.
\]

Khi đó \(D(E(x))\equiv x\pmod m\). Các phép nhân khả nghịch thuộc nhóm các đơn vị mô-đun \(m\), còn bước cộng \(b\) được hoàn tác bằng cộng \(-b\).

### 7.1. Ví dụ với bảng chữ cái 26 ký hiệu

Gán `A = 0`, `B = 1`, ..., `Z = 25`, chọn \(a=5,b=8\). Vì:

\[
5\cdot21=105\equiv1\pmod{26},
\]

nghịch đảo của \(5\) là \(21\).

Ký hiệu `H`, có chỉ số \(7\), được chuyển thành:

\[
E(7)=5\cdot7+8=43\equiv17\pmod{26},
\]

tương ứng `R`. Giải ngược:

\[
D(17)=21(17-8)=189\equiv7\pmod{26}.
\]

Nếu chọn \(a=2\), ánh xạ không còn đơn ánh: \(E(0)=E(13)\) khi \(b=0\). Hai đầu vào đã bị gộp nên không thể giải mã duy nhất.

Ví dụ affine này minh họa điều kiện khả nghịch. Khả nghịch chỉ bảo đảm có phép giải ngược; nó chưa đánh giá độ khó khôi phục dữ liệu khi không biết tham số. Mã phát hiện lỗi, biểu diễn dữ liệu và phép biến đổi nhằm giữ bí mật là những mục đích khác nhau, cần các thuộc tính khác nhau.

## 8. Lũy thừa nhanh chỉ cần cấu trúc monoid

Cho monoid \((M,*)\), đơn vị \(e\), và cần tính \(a^n\) với \(n\geq0\). Ta có:

\[
a^0=e,
\]

\[
a^{2k}=a^k*a^k,
\qquad a^{2k+1}=a*(a^k*a^k).
\]

Nhờ tính kết hợp, có thể dùng bình phương liên tiếp:

```text
power(a, n):
    result = e
    base = a
    remaining = n

    while remaining > 0:
        if remaining is odd:
            result = result * base
        base = base * base
        remaining = floor(remaining / 2)

    return result
```

Bất biến là:

\[
\texttt{result}*\texttt{base}^{\texttt{remaining}}
=a^{n_{\text{ban đầu}}}.
\]

Khi số mũ bằng \(0\), kết quả đúng là `result`. Sau mỗi vòng, số mũ còn lại giảm khoảng một nửa, nên cần \(O(\log n)\) phép toán monoid với \(n\geq1\).

Thuật toán không đòi hỏi phép toán giao hoán: mọi thừa số được tạo ra đều là lũy thừa của cùng phần tử ban đầu và được ghép theo tính kết hợp. Nó cũng không cần nghịch đảo vì số mũ không âm. Muốn xử lý số mũ âm, phải thêm điều kiện phần tử khả nghịch.

### 8.1. Lũy thừa theo mô-đun

Với phép nhân trong \(\mathbb Z/m\mathbb Z\), có thể giảm số dư sau mỗi lần nhân. Việc tính \(a^n\bmod m\) bằng bình phương liên tiếp không yêu cầu \(m\) nguyên tố và không yêu cầu \(a\) nguyên tố cùng nhau với \(m\) khi \(n\geq0\).

Điều kiện nguyên tố cùng nhau chỉ xuất hiện khi muốn lấy nghịch đảo hoặc dùng một định lý khác có giả thiết đó. Đây là ví dụ cần dùng đúng mức cấu trúc mà thuật toán thực sự yêu cầu.

## 9. Ma trận và truy hồi tuyến tính

Phép nhân ma trận vuông kết hợp, có ma trận đồng nhất, nên tạo một monoid trên các ma trận cùng kích thước. Có thể áp dụng lũy thừa nhanh dù phép nhân ma trận nhìn chung không giao hoán.

Với dãy Fibonacci:

\[
F_0=0,\qquad F_1=1,
\qquad F_{n+2}=F_{n+1}+F_n,
\]

đặt:

\[
A=\begin{pmatrix}1&1\\1&0\end{pmatrix}.
\]

Ta có:

\[
\begin{pmatrix}F_{n+1}\\F_n\end{pmatrix}
=A^n\begin{pmatrix}1\\0\end{pmatrix}.
\]

Có thể chứng minh bằng quy nạp: nhân thêm \(A\) biến cặp \((F_{n+1},F_n)\) thành \((F_{n+1}+F_n,F_{n+1})\), đúng là trạng thái tiếp theo.

Vì vậy tính \(F_n\) có thể chuyển thành tính \(A^n\), cần \(O(\log n)\) phép nhân ma trận \(2\times2\). Đây là số phép toán ma trận; nếu cần số Fibonacci chính xác rất lớn, chi phí nhân số nguyên tăng theo độ dài bit của kết quả.

Nếu chỉ cần \(F_n\bmod m\), thực hiện các phép cộng, nhân ma trận trong vành số dư. Không cần phép chia nên không phải giả sử mô-đun nguyên tố.

## 10. Cùng lưu bằng byte không có nghĩa cùng trường

Một byte có \(256\) mẫu bit. Có thể dùng nó để biểu diễn:

- Một số nguyên từ \(0\) đến \(255\).
- Một vector tám bit với phép cộng XOR.
- Một lớp trong vành \(\mathbb Z/256\mathbb Z\).
- Một phần tử của một trường hữu hạn có \(256\) phần tử, nếu đã định nghĩa phép cộng và nhân tương ứng.

Các phép toán không giống nhau. Trong vành số nguyên mô-đun \(256\):

\[
[2]\cdot[128]=[0],
\]

nên đây không là trường.

Để xây trường từ các chuỗi bit, một cách dùng đa thức hệ số trong \(\mathbb F_2\), rồi lấy phần dư theo một đa thức bất khả quy thích hợp. Phép nhân lúc đó là nhân đa thức và rút gọn, không phải nhân số nguyên rồi lấy `% 256`.

Các mã dựa trên trường hữu hạn phải dùng đúng phép toán của trường đã chọn. Tính đúng của thuật toán không được quyết định chỉ bởi việc mọi giá trị đều vừa trong một byte.

## 11. Chuyển biểu diễn cần đồng cấu

Những ví dụ trên có cùng một khuôn lập luận:

1. Xác định tập giá trị và phép toán toán học.
2. Xác định cách biểu diễn chúng trong máy.
3. Chứng minh hàm biểu diễn tương thích với các phép toán cần dùng.
4. Kiểm tra các giới hạn của thuật toán từ đúng cấu trúc đó.

Ví dụ, ánh xạ đa thức bit sang mảng hệ số gửi phép cộng đa thức thành XOR hệ số. Bộ mã hóa tuyến tính gửi XOR dữ liệu thành XOR từ mã. Phép giảm mô-đun gửi cộng, nhân số nguyên thành cộng, nhân lớp số dư.

Không phải mọi ánh xạ đều bảo toàn mọi phép toán. Hàm cộng các bit để đếm số bit \(1\) không bảo toàn XOR thành cộng số nguyên: XOR một vector với chính nó cho vector không, nhưng cộng hai số lượng bit \(1\) thường khác \(0\).

Một công thức bảo toàn cụ thể thường là cầu nối quan trọng nhất giữa chứng minh toán học và cài đặt.

## 12. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Mọi phép toán trên bit đều là tính trong cùng một trường | Cần nêu rõ cộng, nhân và cách rút gọn |
| XOR một mình tạo đủ cấu trúc trường | XOR cho một nhóm cộng; phép nhân trường cần định nghĩa riêng |
| Mã Hamming \((7,4)\) tự sửa đúng mọi mẫu lỗi | Bảo đảm sửa ở đây yêu cầu nhiều nhất một bit lỗi |
| Syndrome bằng \(0\) chứng minh dữ liệu đúng nguyên bản | Một mẫu lỗi nhiều bit có thể là từ mã hợp lệ khác |
| Phần dư đa thức giống `%` trên giá trị nguyên của chuỗi bit | Hai phép chia sử dụng các phép toán khác nhau |
| Khả nghịch đồng nghĩa bảo mật | Khả nghịch chỉ bảo đảm có phép giải ngược |
| Lũy thừa nhanh luôn cần nhóm hoặc trường | Với số mũ không âm, monoid là đủ |
| Nhân ma trận không giao hoán nên không dùng bình phương liên tiếp | Thuật toán cần kết hợp, không cần giao hoán toàn bộ |
| Một byte với `% 256` tự tạo trường \(256\) phần tử | Vành đó có ước của \(0\), nên không là trường |
| \(O(\log n)\) phép nhân luôn là \(O(\log n)\) thời gian bit | Chi phí mỗi phép nhân còn phụ thuộc biểu diễn và độ dài toán hạng |

## 13. Bài tập tự kiểm tra

### Bài 1. Phép cộng trong \(\mathbb F_2\)

Tính \((1,1,0,1)+(1,0,1,1)\).

**Đáp án:** \((0,1,1,0)\), vì cộng theo từng bit là XOR.

### Bài 2. Tạo từ mã

Dùng cách bố trí Hamming trong bài, mã hóa dữ liệu \((1,1,0,1)\).

**Lời giải:**

\[
p_1=1+1+1=1,
\quad p_2=1+0+1=0,
\quad p_4=1+0+1=0.
\]

Từ mã là \((1,0,1,0,1,0,1)\).

### Bài 3. Đọc syndrome

Syndrome có \((s_1,s_2,s_4)=(1,0,1)\). Dưới giả thiết nhiều nhất một lỗi, cần sửa vị trí nào?

**Đáp án:** Vị trí \(1+2\cdot0+4\cdot1=5\).

### Bài 4. Hai lỗi và sửa nhầm

Nếu các vị trí \(1,2\) trong một từ mã Hamming bị lật, syndrome sẽ chỉ vị trí nào? Bộ sửa lỗi đơn có phục hồi đúng không?

**Đáp án:** Hai cột \(1,2\) cộng lại thành cột \(3\), nên syndrome chỉ vị trí \(3\). Lật thêm vị trí \(3\) không khôi phục từ mã ban đầu. Ví dụ cho thấy phải giữ giả thiết số lỗi.

### Bài 5. Kiểm tra đa thức

Một từ mã \(c(x)\) chia hết cho \(g(x)\). Nếu lỗi \(e(x)\) cũng chia hết cho \(g(x)\), phép kiểm tra phần dư có phát hiện được không?

**Đáp án:** Không. Cả \(c(x)\) và \(e(x)\) đều chia hết cho \(g(x)\), nên tổng nhận được vẫn có số dư \(0\).

### Bài 6. Điều kiện giải ngược

Ánh xạ \(E(x)=3x+1\pmod{10}\) có giải ngược duy nhất không? Nếu có, viết công thức.

**Đáp án:** Có, vì \(\gcd(3,10)=1\). Nghịch đảo của \(3\) là \(7\), nên \(D(y)=7(y-1)\pmod{10}\).

### Bài 7. Cấu trúc tối thiểu

Muốn tính \(a^{1000}\) bằng bình phương liên tiếp, có bắt buộc \(a\) có nghịch đảo không?

**Đáp án:** Không. Số mũ không âm, nên chỉ cần phép toán kết hợp có đơn vị trên miền đang xét.

### Bài 8. Ma trận theo mô-đun

Có thể tính Fibonacci mô-đun \(12\) bằng lũy thừa ma trận không, dù \(12\) không nguyên tố?

**Đáp án:** Có. Thuật toán chỉ dùng cộng và nhân trong vành mô-đun \(12\), không chia cho phần tử khác \(0\).

## 14. Các mốc cần nắm

Cấu trúc đại số xác định chính xác các thao tác được phép dùng và các chứng minh đi kèm. Mã tuyến tính dùng phép cộng trong trường hữu hạn để tạo ràng buộc và syndrome; mã phần dư đa thức dùng phép chia trong vành đa thức để kiểm tra lỗi. Nhóm mô tả điều kiện giải ngược, còn monoid đã đủ cho lũy thừa nhanh và tính lặp bằng ma trận.

Khi cài đặt, cần nối mô hình với biểu diễn bằng một tính chất bảo toàn phép toán rõ ràng. Đồng thời phải giữ các giả thiết của ứng dụng: số lỗi được phép, tập phần tử khả nghịch, phép toán trên bit và chi phí thực của mỗi thao tác. Đó là cách đưa các định nghĩa trừu tượng thành công cụ thiết kế và kiểm chứng thuật toán.