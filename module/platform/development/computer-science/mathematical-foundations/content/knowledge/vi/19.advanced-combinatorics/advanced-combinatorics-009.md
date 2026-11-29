# Phép đếm theo quỹ đạo và vai trò của đối xứng

Một cấu hình có thể được mô tả bằng nhiều cách nếu ta thay đổi vị trí đánh số, xoay vật thể hoặc đổi tên các đối tượng. Khi đề bài coi những mô tả đó là cùng một kết quả, đếm trực tiếp các cấu hình có nhãn sẽ tạo ra đếm lặp.

**Đếm theo quỹ đạo** giải quyết vấn đề bằng cách gom các cấu hình liên hệ với nhau qua những phép đối xứng được phép. Công cụ này giúp mô hình hóa chính xác các vòng hạt, cách tô màu, trạng thái bàn cờ và đồ thị khi tên đỉnh không mang ý nghĩa riêng.

## 1. Trước hết phải xác định “giống nhau” nghĩa là gì

Xét bốn vị trí trên một vòng, mỗi vị trí được tô màu 0 hoặc 1. Nếu các vị trí được đánh số cố định từ 1 đến 4, có

\[
2^4=16
\]

cấu hình có nhãn.

Nếu được xoay vòng mà không tạo cấu hình mới, các chuỗi

```text
0001, 0010, 0100, 1000
```

được coi là cùng một kiểu. Chúng chỉ khác vị trí bắt đầu đọc hoặc hướng đặt vòng sau một phép quay.

Tuy nhiên, có những cấu hình có ít mô tả khác nhau hơn:

```text
0000  -> chỉ có 0000 sau mọi phép quay
0101  -> chỉ có 0101 và 1010
```

Vì số mô tả của mỗi kiểu không bằng nhau, phép tính \(16/4=4\) không cho đúng số kiểu.

Ba mô hình sau cũng cần được phân biệt:

- Vị trí có nhãn cố định: chỉ hai chuỗi giống hệt nhau mới được coi là một.
- Cho phép quay: các cấu hình liên hệ qua phép quay được coi là một.
- Cho phép quay và lật: thêm các phép phản xạ vào quan hệ tương đương.

Đề bài phải chỉ ra các biến đổi nào được phép. Một phép đối xứng hình học nhìn thấy trên hình chưa chắc được phép trong mô hình đếm.

## 2. Tập cấu hình và tác động của nhóm đối xứng

Gọi \(X\) là tập hữu hạn các cấu hình trước khi loại trùng. Gọi \(G\) là tập hữu hạn các phép biến đổi được phép, với phép toán là hợp thành.

Để dùng mô hình nhóm, các phép biến đổi phải thỏa mãn:

- Có phép đồng nhất \(e\), giữ nguyên mọi cấu hình.
- Hợp thành hai phép được phép vẫn là một phép được phép.
- Mỗi phép có phép đảo ngược trong \(G\).
- Phép hợp thành có tính kết hợp.

Mỗi \(g\in G\) biến một cấu hình \(x\in X\) thành cấu hình \(g\cdot x\in X\). Cách biến đổi này là một **tác động nhóm** khi

\[
e\cdot x=x,
\qquad
(gh)\cdot x=g\cdot(h\cdot x).
\]

Tính chất thứ hai yêu cầu cách tác động phù hợp với phép hợp thành. Theo cách viết này, \(gh\) nghĩa là thực hiện \(h\) trước, rồi \(g\).

### Ví dụ: nhóm quay của bốn vị trí

Gọi \(r\) là phép quay một bước, tức góc \(90^\circ\). Các phép quay là

\[
G=\{e,r,r^2,r^3\},\qquad r^4=e.
\]

Nhóm này có 4 phần tử. Nó tác động lên các chuỗi màu bằng cách dịch vòng vị trí các ký tự.

Tác động phải giữ cấu hình trong \(X\). Nếu \(X\) chỉ gồm cấu hình có đúng hai vị trí màu 1, các phép quay vẫn hợp lệ vì chúng giữ nguyên số vị trí mỗi màu. Nếu \(X\) yêu cầu riêng vị trí số 1 phải có màu 1, một phép quay có thể đưa cấu hình ra ngoài \(X\); khi đó không thể dùng nguyên nhóm quay trên tập ràng buộc ấy.

## 3. Quỹ đạo là một lớp các mô tả tương đương

**Quỹ đạo** của \(x\in X\) là tập

\[
\operatorname{Orb}(x)=\{g\cdot x:g\in G\}.
\]

Nó gồm mọi cấu hình có thể nhận được từ \(x\) bằng một phép đối xứng được phép.

Định nghĩa

\[
x\sim y\iff \text{có }g\in G\text{ sao cho }y=g\cdot x.
\]

Đây là một quan hệ tương đương:

- Phản xạ: dùng phép đồng nhất.
- Đối xứng: nếu \(y=g\cdot x\), dùng \(g^{-1}\) để đưa \(y\) về \(x\).
- Bắc cầu: hợp thành các phép đưa \(x\) đến \(y\) và \(y\) đến \(z\).

Do đó, các quỹ đạo phân hoạch \(X\). Hai quỹ đạo hoặc bằng nhau, hoặc không có phần tử chung.

Tập các quỹ đạo được ký hiệu \(X/G\). Đại lượng cần tìm trong bài toán loại trùng theo đối xứng là

\[
\boxed{\lvert X/G\rvert},
\]

không phải \(\lvert X\rvert\).

### Sáu quỹ đạo của bốn vị trí nhị phân dưới phép quay

| Đại diện | Các cấu hình trong quỹ đạo | Kích thước quỹ đạo |
|---|---|---:|
| `0000` | `0000` | 1 |
| `1111` | `1111` | 1 |
| `0001` | `0001`, `0010`, `0100`, `1000` | 4 |
| `0111` | `0111`, `1011`, `1101`, `1110` | 4 |
| `0011` | `0011`, `0110`, `1100`, `1001` | 4 |
| `0101` | `0101`, `1010` | 2 |

Các kích thước cộng lại thành \(1+1+4+4+4+2=16\), bao phủ toàn bộ tập cấu hình. Số quỹ đạo là 6.

## 4. Nhóm ổn định và kích thước quỹ đạo

**Nhóm ổn định** của cấu hình \(x\) là

\[
G_x=\{g\in G:g\cdot x=x\}.
\]

Nó gồm những phép đối xứng không làm thay đổi cấu hình cụ thể đó. Phép đồng nhất luôn thuộc \(G_x\), nên nhóm ổn định không bao giờ rỗng.

Định lý quỹ đạo–ổn định cho tác động hữu hạn:

\[
\boxed{\lvert\operatorname{Orb}(x)\rvert=\frac{\lvert G\rvert}{\lvert G_x\rvert}}.
\]

### Ý nghĩa của phép chia

Có \(\lvert G\rvert\) phép đối xứng để tác động lên \(x\), nhưng các phép khác nhau có thể tạo cùng một cấu hình kết quả.

Nếu \(h\cdot x=y\), thì các phép đưa \(x\) đến \(y\) chính là các phép dạng \(hs\), với \(s\in G_x\). Thật vậy, ổn định \(x\) trước rồi áp dụng \(h\) vẫn cho \(y\); ngược lại, nếu \(g\cdot x=y\), thì \(h^{-1}g\) ổn định \(x\).

Vì vậy, mỗi phần tử trong quỹ đạo được tạo bởi đúng \(\lvert G_x\rvert\) phép. Chia số phép biến đổi cho số lần lặp của mỗi kết quả cho kích thước quỹ đạo.

Trong ví dụ bốn vị trí:

| Cấu hình | Các phép quay giữ nguyên | Kích thước nhóm ổn định | Kích thước quỹ đạo |
|---|---|---:|---:|
| `0000` | \(e,r,r^2,r^3\) | 4 | \(4/4=1\) |
| `0101` | \(e,r^2\) | 2 | \(4/2=2\) |
| `0001` | \(e\) | 1 | \(4/1=4\) |

Cấu hình có nhiều đối xứng riêng thường có ít mô tả khác nhau hơn. Đây là nguyên nhân khiến chia đều toàn bộ cấu hình cho số phép đối xứng có thể sai.

## 5. Khi nào được chia cho số phép đối xứng?

Nếu không có phép khác đồng nhất nào giữ nguyên bất kỳ cấu hình nào, ta nói tác động là **tự do**. Khi đó, với mọi \(x\in X\):

\[
G_x=\{e\},
\qquad
\lvert\operatorname{Orb}(x)\rvert=\lvert G\rvert.
\]

Tất cả quỹ đạo đều có cùng kích thước \(\lvert G\rvert\), nên

\[
\boxed{\lvert X/G\rvert=\frac{\lvert X\rvert}{\lvert G\rvert}}.
\]

**Ví dụ:** đặt bốn màu phân biệt A, B, C, D vào bốn vị trí của hình vuông, mỗi màu dùng đúng một lần. Có \(4!=24\) cách khi vị trí có nhãn.

Không có phép quay khác đồng nhất nào giữ nguyên cách đặt vì mọi màu đều khác nhau. Dưới các phép quay, số kiểu là

\[
24/4=6.
\]

Nếu cho phép cả quay và phản xạ, nhóm đối xứng hình vuông có 8 phép. Với bốn màu đều khác nhau, tác động này cũng tự do, nên có \(24/8=3\) kiểu.

Trước khi dùng phép chia, cần chứng minh tính đồng đều của kích thước quỹ đạo. “Có bốn phép quay” tự nó chưa phải là lý do đủ để chia cho 4.

## 6. Đếm quỹ đạo bằng các cấu hình bất động

Khi kích thước quỹ đạo khác nhau, có thể chuyển sang đếm các cấu hình được giữ nguyên bởi từng phép đối xứng.

Với \(g\in G\), đặt

\[
\operatorname{Fix}(g)=\{x\in X:g\cdot x=x\}.
\]

**Bổ đề Burnside** phát biểu:

\[
\boxed{
\lvert X/G\rvert
=\frac1{\lvert G\rvert}\sum_{g\in G}\lvert\operatorname{Fix}(g)\rvert
}.
\]

Nghĩa là số quỹ đạo bằng trung bình số cấu hình bất động trên tất cả phép đối xứng.

Không được nhầm hai khái niệm:

- \(G_x\): cố định cấu hình \(x\), rồi tìm các phép giữ nguyên nó.
- \(\operatorname{Fix}(g)\): cố định phép \(g\), rồi tìm các cấu hình được nó giữ nguyên.

### Chứng minh bằng đếm đôi

Xét tập các cặp

\[
P=\{(g,x)\in G\times X:g\cdot x=x\}.
\]

Đếm theo phép \(g\):

\[
\lvert P\rvert=\sum_{g\in G}\lvert\operatorname{Fix}(g)\rvert.
\]

Đếm theo cấu hình \(x\):

\[
\lvert P\rvert=\sum_{x\in X}\lvert G_x\rvert.
\]

Trong một quỹ đạo \(O\), định lý quỹ đạo–ổn định cho \(\lvert G_x\rvert=\lvert G\rvert/\lvert O\rvert\) với mọi \(x\in O\). Vì có \(\lvert O\rvert\) phần tử, tổng đóng góp của quỹ đạo đó bằng \(\lvert G\rvert\).

Mỗi quỹ đạo đóng góp đúng như nhau vào \(P\), nên

\[
\lvert P\rvert=\lvert X/G\rvert\lvert G\rvert.
\]

So sánh hai cách đếm và chia cho \(\lvert G\rvert\) thu được công thức.

## 7. Ví dụ Burnside: bốn vị trí với hai màu

Quay lại tập gồm 16 chuỗi nhị phân độ dài 4, chỉ cho phép quay.

| Phép quay | Điều kiện để cấu hình bất động | Số cấu hình |
|---|---|---:|
| \(e\) | Không có điều kiện thêm | \(2^4=16\) |
| \(r\), quay \(90^\circ\) | Cả bốn vị trí cùng màu | 2 |
| \(r^2\), quay \(180^\circ\) | Hai cặp đối diện cùng màu | \(2^2=4\) |
| \(r^3\), quay \(270^\circ\) | Cả bốn vị trí cùng màu | 2 |

Do đó:

\[
\lvert X/G\rvert=\frac{16+2+4+2}{4}=6.
\]

Kết quả khớp với việc liệt kê sáu quỹ đạo. Các cấu hình có tính đối xứng không bị xử lý bằng một phép chia thiếu căn cứ; đóng góp của chúng đã được tính qua các tập bất động.

Không chia từng hạng rồi làm tròn. Phải cộng các số nguyên chính xác trước và thực hiện phép chia ở cuối.

## 8. Chu trình của phép biến đổi vị trí

Nếu cấu hình là cách tô \(N\) vị trí bằng \(q\) màu có tên cố định, mỗi phép đối xứng hoán vị các vị trí. Một hoán vị có thể phân rã thành các chu trình.

Để một cấu hình bất động, các vị trí trong cùng một chu trình phải cùng màu. Nếu có \(c(g)\) chu trình, mỗi chu trình được chọn màu độc lập, nên

\[
\boxed{\lvert\operatorname{Fix}(g)\rvert=q^{c(g)}}.
\]

Ví dụ, quay hình vuông \(180^\circ\) tạo hai chu trình vị trí \((1\ 3)\), \((2\ 4)\). Mỗi cặp chọn một màu, có \(q^2\) cấu hình bất động.

Công thức này giả định mọi cách dùng màu đều được phép và phép đối xứng chỉ di chuyển vị trí, không đổi tên màu.

### Vòng có \(N\) vị trí, chỉ cho phép quay

Với phép quay \(t\) bước, số chu trình là \(\gcd(N,t)\). Một vị trí trở lại chỗ ban đầu sau \(N/\gcd(N,t)\) lần thực hiện phép quay, nên \(N\) vị trí chia thành \(\gcd(N,t)\) chu trình.

Vì vậy, với \(N\ge1\), \(q\ge1\), số kiểu tô vòng chỉ xét quay là

\[
\boxed{
\frac1N\sum_{t=0}^{N-1}q^{\gcd(N,t)}
}.
\]

Ta dùng \(\gcd(N,0)=N\), nên hạng ứng với phép đồng nhất là \(q^N\).

Ví dụ, vòng 6 vị trí và 2 màu có số chu trình lần lượt là \(6,1,2,3,2,1\). Số kiểu bằng

\[
\frac{2^6+2^1+2^2+2^3+2^2+2^1}{6}
=\frac{84}{6}=14.
\]

## 9. Vai trò của phản xạ và các ràng buộc bổ sung

### 9.1. Cho phép lật có thể làm giảm số kiểu

Tô bốn đỉnh hình vuông bằng 3 màu, cho phép lặp màu. Nếu chỉ xét quay, tổng số cấu hình bất động là

\[
3^4+3+3^2+3=96,
\]

nên có \(96/4=24\) kiểu.

Nếu cho phép cả phản xạ, có thêm bốn phép:

- Hai phản xạ qua đường nối hai đỉnh đối diện: mỗi phép giữ hai đỉnh và đổi chỗ hai đỉnh còn lại, có 3 chu trình, nên có \(3^3=27\) cấu hình bất động.
- Hai phản xạ qua trung điểm hai cạnh đối diện: mỗi phép có hai cặp vị trí đổi chỗ, tức 2 chu trình, nên có \(3^2=9\) cấu hình bất động.

Nhóm đầy đủ có 8 phép, cho số kiểu

\[
\frac{96+2\cdot27+2\cdot9}{8}=21.
\]

Cùng một tập cấu hình ban đầu, thay quan hệ tương đương từ “chỉ quay” sang “quay hoặc lật” làm đáp án đổi từ 24 thành 21.

### 9.2. Số lượng màu cố định làm thay đổi phép đếm bất động

Xét bốn vị trí nhị phân nhưng yêu cầu đúng hai vị trí màu 1. Tập \(X\) chỉ có \(\binom42=6\) cấu hình.

- Phép đồng nhất giữ cả 6 cấu hình.
- Quay \(90^\circ\) hoặc \(270^\circ\) đòi cả bốn vị trí cùng màu, trái với điều kiện hai vị trí màu 1, nên mỗi phép giữ 0 cấu hình.
- Quay \(180^\circ\) tạo hai cặp đối diện; phải chọn đúng một cặp màu 1, nên giữ 2 cấu hình.

Số quỹ đạo là

\[
\frac{6+0+2+0}{4}=2.
\]

Hai kiểu là hai vị trí màu 1 đứng cạnh nhau hoặc nằm đối diện nhau. Không dùng \(2^{c(g)}\) nguyên dạng khi điều kiện số lượng màu đã hạn chế các lựa chọn độc lập.

## 10. Liên hệ với đổi tên đỉnh của đồ thị

Xét đồ thị đơn vô hướng trên ba đỉnh có nhãn. Có ba cặp đỉnh có thể làm cạnh, mỗi cạnh được chọn hoặc không, nên có \(2^3=8\) đồ thị có nhãn.

Nếu tên đỉnh không quan trọng, các hoán vị của ba đỉnh tác động lên tập đồ thị. Những đồ thị liên hệ bằng đổi tên đỉnh thuộc cùng quỹ đạo, tức cùng một lớp đẳng cấu.

| Dạng đồ thị | Số cạnh | Số đồ thị có nhãn trong quỹ đạo |
|---|---:|---:|
| Ba đỉnh cô lập | 0 | 1 |
| Một cạnh và một đỉnh cô lập | 1 | 3 |
| Một đường đi gồm hai cạnh | 2 | 3 |
| Tam giác | 3 | 1 |

Có 4 lớp, không phải \(8/3!\). Kích thước quỹ đạo khác nhau vì các đồ thị có những đối xứng riêng khác nhau.

Nhóm ổn định của một đồ thị dưới phép đổi tên đỉnh chính là nhóm các **tự đẳng cấu** của nó. Định lý quỹ đạo–ổn định giải thích quan hệ giữa số cách gán nhãn và số đối xứng giữ nguyên cấu trúc.

Mô hình tương tự xuất hiện khi loại các trạng thái tìm kiếm trùng nhau do xoay bàn cờ hoặc đổi tên tài nguyên tương đương. Muốn gộp trạng thái trong một thuật toán, các phép đối xứng còn phải giữ những thông tin liên quan như điều kiện đích, bước chuyển và chi phí.

## 11. Tính số kiểu tô vòng trong Java

Đoạn mã sau dùng công thức các điểm bất động cho vòng chỉ xét phép quay. Đầu vào cho phép mọi vị trí chọn độc lập một trong các màu có tên cố định.

```java
import java.math.BigInteger;

public class RotationOrbits {
    private static int gcd(int a, int b) {
        while (b != 0) {
            int remainder = a % b;
            a = b;
            b = remainder;
        }
        return a;
    }

    public static BigInteger count(int positions, int colors) {
        if (positions < 1 || colors < 1) {
            throw new IllegalArgumentException("Require positions >= 1, colors >= 1");
        }

        BigInteger palette = BigInteger.valueOf(colors);
        BigInteger fixedSum = BigInteger.ZERO;
        for (int shift = 0; shift < positions; shift++) {
            int cycles = gcd(positions, shift);
            fixedSum = fixedSum.add(palette.pow(cycles));
        }

        return fixedSum.divide(BigInteger.valueOf(positions));
    }

    public static void main(String[] args) {
        System.out.println(count(4, 2)); // 6
        System.out.println(count(4, 3)); // 24
        System.out.println(count(6, 2)); // 14
    }
}
```

Phép chia cuối cùng chia hết theo bổ đề Burnside. `BigInteger` lưu các lũy thừa và tổng chính xác, tránh tràn số nguyên cố định.

Thuật toán xét \(N\) phép quay, thực hiện \(N\) lần tính ước chung lớn nhất và \(N\) lần tính lũy thừa số nguyên lớn. Chi phí không chỉ phụ thuộc số phép quay mà còn phụ thuộc số bit của các lũy thừa, đặc biệt hạng \(q^N\).

Để liệt kê và loại trùng trên dữ liệu nhỏ, có thể chọn **đại diện chuẩn**: lấy chuỗi nhỏ nhất theo thứ tự từ điển trong mọi phép quay của chuỗi hiện tại. Hai chuỗi có cùng đại diện chuẩn khi và chỉ khi chúng cùng quỹ đạo dưới phép quay. Nếu mô hình còn cho phép phản xạ, phải đưa cả các ảnh phản xạ vào tập ứng viên chọn đại diện.

## 12. Quy trình giải và các lỗi dễ gặp

Một lời giải đếm theo đối xứng nên làm rõ các bước sau:

1. **Tập cấu hình \(X\):** một phần tử lưu những thông tin nào? Có nhãn vị trí, nhãn màu hay giới hạn số lượng không?
2. **Nhóm đối xứng \(G\):** chỉ quay, có cả phản xạ, hay đổi tên một số đối tượng?
3. **Tính hợp lệ của tác động:** mỗi phép có đưa cấu hình hợp lệ thành cấu hình hợp lệ không?
4. **Quan hệ tương đương:** hai cấu hình được xem là một chính xác khi nào?
5. **Cách đếm:** quỹ đạo có đồng đều để chia trực tiếp, hay cần đếm các tập bất động?
6. **Kiểm tra:** kết quả có nguyên, không vượt số cấu hình ban đầu và khớp trường hợp nhỏ không?

Những lỗi thường gặp:

- Chia cho số phép đối xứng mà chưa xét cấu hình có đối xứng riêng.
- Quên phép đồng nhất khi cộng các số cấu hình bất động.
- Đếm một phép quay hai lần hoặc bỏ sót một phép.
- Nhầm nhóm quay của hình vuông có 4 phép với nhóm quay và phản xạ có 8 phép.
- Tự coi phép đổi tên màu là hợp lệ khi đề bài chỉ cho di chuyển vị trí.
- Dùng số chu trình nhưng bỏ qua điều kiện số lượng hoặc điều kiện kề nhau.
- Chia và làm tròn từng hạng thay vì cộng chính xác rồi chia cuối cùng.
- Gộp trạng thái của thuật toán dù phép đối xứng không giữ các điều kiện còn lại của bài toán.

## 13. Bài tập tự luyện có lời giải

### Bài 1. Kiểm tra kích thước quỹ đạo

Với bốn vị trí nhị phân và nhóm quay, hãy tìm kích thước quỹ đạo của `0110` và `1010`.

**Lời giải:** `0110` thuộc cùng quỹ đạo với `0011`, gồm 4 cấu hình. `1010` thuộc cùng quỹ đạo với `0101`, gồm 2 cấu hình. Các nhóm ổn định tương ứng có kích thước 1 và 2.

### Bài 2. Ba vị trí, hai màu

Tô ba vị trí trên vòng bằng hai màu, chỉ xét phép quay. Có bao nhiêu kiểu?

**Lời giải:** phép đồng nhất giữ \(2^3=8\) cấu hình. Hai phép quay còn lại đều có một chu trình vị trí nên mỗi phép giữ 2 cấu hình. Số kiểu là

\[
\frac{8+2+2}{3}=4.
\]

### Bài 3. Mọi phần tử đều khác nhau

Đặt 5 hạt có màu đôi một khác nhau lên một vòng, mỗi hạt dùng đúng một lần, chỉ coi các phép quay là tương đương. Có bao nhiêu kiểu?

**Lời giải:** có \(5!\) cách đặt trên các vị trí đánh số. Không có phép quay khác đồng nhất giữ nguyên cách đặt, nên mọi quỹ đạo có 5 phần tử. Số kiểu là \(5!/5=24\).

### Bài 4. Một màu xuất hiện đúng một lần

Tô bốn vị trí bằng màu 0 và 1, trong đó đúng một vị trí màu 1, chỉ xét quay. Có bao nhiêu kiểu?

**Lời giải:** bốn cấu hình `0001`, `0010`, `0100`, `1000` tạo thành một quỹ đạo, nên có một kiểu. Trên tập ràng buộc này, tác động quay là tự do và có thể tính \(4/4=1\).

### Bài 5. Nhận diện điều kiện dùng công thức

Với bốn vị trí và hai màu, nếu yêu cầu đúng hai vị trí màu 1, vì sao không thể dùng ngay công thức \(\lvert\operatorname{Fix}(g)\rvert=2^{c(g)}\)?

**Lời giải:** công thức đó cho phép từng chu trình chọn màu độc lập và không kiểm tra tổng số vị trí màu 1. Một chu trình dài 4 buộc cả bốn vị trí cùng màu, nên thực tế không có cấu hình bất động hợp lệ. Phải đếm lại các lựa chọn màu theo độ dài chu trình và điều kiện số lượng.

Đếm theo quỹ đạo bắt đầu từ một quyết định mô hình hóa: những biến đổi nào làm thay đổi cách mô tả nhưng giữ nguyên đối tượng cần phân biệt? Khi quyết định đó rõ ràng, quỹ đạo, nhóm ổn định và các cấu hình bất động cung cấp cơ sở để loại trùng bằng lập luận chính xác.
