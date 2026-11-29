# Nhóm, nghịch đảo và các ví dụ

Nhiều phép biến đổi có thể ghép liên tiếp và có thể hoàn tác: dịch một vị trí sang phải rồi sang trái, quay một hình rồi quay ngược lại, hoặc hoán vị các phần tử rồi áp dụng hoán vị ngược. Những thao tác này có cùng một cấu trúc toán học, dù đối tượng được biến đổi rất khác nhau.

**Nhóm** mô tả một phép toán kết hợp được, có thao tác không làm thay đổi gì và có nghịch đảo cho mọi phần tử. Khái niệm này giúp ta chứng minh các quy tắc khử, giải phương trình đại số và hiểu chính xác thứ tự cần dùng khi hoàn tác một chuỗi thao tác.

Trong khoa học máy tính, nhóm xuất hiện trong phép hoán vị, thao tác bit, biến đổi trạng thái khả nghịch và kỹ thuật dùng kết quả tích lũy để trả lời truy vấn trên một đoạn.

## 1. Bắt đầu từ một tập và một phép toán

Cho tập không rỗng \(G\) và phép toán hai ngôi:

\[
*:G\times G\longrightarrow G.
\]

Ký hiệu \(a*b\) là kết quả kết hợp hai phần tử. Việc đầu ra thuộc lại \(G\) được gọi là **tính đóng**.

Chẳng hạn:

- Phép cộng số nguyên đóng trên \(\mathbb Z\).
- Phép nhân số hữu tỉ khác \(0\) đóng trên \(\mathbb Q\setminus\{0\}\).
- Hợp thành hai hoán vị của cùng một tập cho một hoán vị của chính tập đó.

Không thể xác định một cấu trúc nhóm chỉ bằng tên tập. Cần chỉ rõ cả phép toán. Ví dụ, \(\mathbb Z\) là nhóm với phép cộng, nhưng không là nhóm với phép nhân.

## 2. Bốn điều kiện của nhóm

Cặp \((G,*)\) là một **nhóm** nếu thỏa các điều kiện sau.

### 2.1. Tính đóng

Với mọi \(a,b\in G\):

\[
a*b\in G.
\]

Nếu phép toán đã được khai báo là hàm \(G\times G\to G\), tính đóng được bao hàm ngay trong cách khai báo đó; khi kiểm tra một ví dụ cụ thể vẫn phải xác minh.

### 2.2. Tính kết hợp

Với mọi \(a,b,c\in G\):

\[
(a*b)*c=a*(b*c).
\]

Nhờ vậy có thể viết \(a*b*c\) mà không cần chỉ rõ cách đặt ngoặc. Tính kết hợp giữ nguyên thứ tự các phần tử, chỉ cho phép đổi cách nhóm chúng.

### 2.3. Phần tử đơn vị

Tồn tại \(e\in G\) sao cho với mọi \(a\in G\):

\[
e*a=a*e=a.
\]

Ta gọi \(e\) là **phần tử đơn vị** hay phần tử trung hòa. Nó phụ thuộc vào phép toán: cộng dùng \(0\), nhân dùng \(1\), hợp thành hàm dùng hàm đồng nhất.

### 2.4. Phần tử nghịch đảo

Với mọi \(a\in G\), tồn tại \(b\in G\) sao cho:

\[
a*b=b*a=e.
\]

Phần tử \(b\) là **nghịch đảo** của \(a\), ký hiệu \(a^{-1}\) khi dùng cách viết nhân.

Điều kiện quan trọng là nghịch đảo phải nằm trong chính \(G\), và phải là nghịch đảo hai phía.

### 2.5. Nhóm không bắt buộc giao hoán

Nếu ngoài các điều kiện trên còn có:

\[
a*b=b*a\quad\text{với mọi }a,b\in G,
\]

thì nhóm được gọi là **nhóm giao hoán** hoặc **nhóm Abel**.

Nhóm nói chung chỉ cho phép đổi ngoặc, chưa cho phép đổi thứ tự. Sự khác biệt này đặc biệt quan trọng khi các phần tử là phép biến đổi hoặc hoán vị.

## 3. Các ví dụ cơ bản

| Tập và phép toán | Đơn vị | Nghịch đảo của phần tử | Giao hoán? |
|---|---|---|---|
| \((\mathbb Z,+)\) | \(0\) | \(-a\) | Có |
| \((\mathbb Q\setminus\{0\},\cdot)\) | \(1\) | \(1/a\) | Có |
| Các lớp số dư mô-đun \(m>0\), với cộng | \([0]_m\) | \([-a]_m\) | Có |
| Các chuỗi bit cùng độ dài, với XOR | Chuỗi toàn bit \(0\) | Chính chuỗi đó | Có |
| Các hoán vị của một tập, với hợp thành | Hoán vị đồng nhất | Hoán vị ngược | Không nhất thiết |

### 3.1. Số nguyên với phép cộng

Với \(a,b,c\in\mathbb Z\), tổng vẫn nguyên và phép cộng kết hợp. Số \(0\) thỏa \(a+0=0+a=a\). Mỗi \(a\) có số đối \(-a\) và:

\[
a+(-a)=(-a)+a=0.
\]

Vì vậy \((\mathbb Z,+)\) là nhóm Abel.

Nghịch đảo ở ví dụ này là **số đối**, không phải nghịch đảo phân số. Ký hiệu đại số phải đi cùng phép toán đang xét.

### 3.2. Số hữu tỉ khác \(0\) với phép nhân

Nếu \(a\) là số hữu tỉ khác \(0\), thì \(1/a\) cũng hữu tỉ khác \(0\), và:

\[
a\cdot\frac1a=1.
\]

Phép nhân đóng, kết hợp và giao hoán; \(1\) là đơn vị. Do đó đây là nhóm Abel.

Phải loại \(0\): không có số hữu tỉ \(b\) nào thỏa \(0\cdot b=1\).

### 3.3. XOR trên các chuỗi bit

Cố định độ dài \(w\). Tập tất cả chuỗi bit dài \(w\), với phép XOR theo từng bit, tạo thành nhóm Abel.

Đơn vị là chuỗi toàn \(0\), vì \(x\oplus0=x\). Mỗi phần tử là nghịch đảo của chính nó:

\[
x\oplus x=0.
\]

Ví dụ:

```text
1011 XOR 0110 = 1101
1101 XOR 0110 = 1011
```

Thực hiện XOR với cùng một chuỗi hai lần khôi phục chuỗi ban đầu. Đây là một kết quả từ nghịch đảo trong nhóm, không cần biểu diễn chuỗi dưới dạng số dương hay âm.

## 4. Những cấu trúc gần giống nhưng chưa phải nhóm

### 4.1. Số nguyên không âm với phép cộng

Trên \(\mathbb N_0=\{0,1,2,\ldots\}\), phép cộng đóng, kết hợp và có đơn vị \(0\). Nhưng \(3\) không có nghịch đảo cộng nằm trong \(\mathbb N_0\), vì cần \(-3\).

Cấu trúc có tính kết hợp và đơn vị như vậy là một **monoid**. Nhóm bổ sung yêu cầu mọi phần tử có nghịch đảo.

### 4.2. Số nguyên với phép nhân

Số \(2\) không có nghịch đảo nhân là số nguyên: \(1/2\notin\mathbb Z\). Vì vậy \((\mathbb Z,\cdot)\) không là nhóm.

Chỉ kiểm tra có đơn vị \(1\) và phép toán kết hợp chưa đủ.

### 4.3. Chuỗi ký tự với phép nối

Phép nối chuỗi kết hợp và có đơn vị là chuỗi rỗng. Nhưng một chuỗi không rỗng không thể nối thêm một chuỗi khác để thành chuỗi rỗng. Do đó cấu trúc này là monoid, không là nhóm.

### 4.4. Một phép ghi đè trạng thái

Phép biến đổi “đặt biến thành \(0\)” làm nhiều trạng thái khác nhau cùng thành một trạng thái. Từ kết quả không biết giá trị cũ, nên không có hàm ngược trên toàn bộ không gian trạng thái.

Không phải thao tác nào trong chương trình cũng trở thành phần tử nhóm. Ý tưởng “hoàn tác” đòi hỏi thông tin đủ để khôi phục trạng thái, hoặc phải mở rộng mô hình để lưu thông tin đã mất.

## 5. Đơn vị và nghịch đảo là duy nhất

### 5.1. Đơn vị duy nhất

Giả sử \(e,f\) cùng là đơn vị. Vì \(e\) là đơn vị:

\[
e*f=f.
\]

Vì \(f\) là đơn vị:

\[
e*f=e.
\]

Suy ra \(e=f\).

### 5.2. Nghịch đảo của mỗi phần tử là duy nhất

Giả sử \(b,c\) cùng là nghịch đảo của \(a\). Khi đó:

\[
b=b*e=b*(a*c)=(b*a)*c=e*c=c.
\]

Chứng minh dùng tính kết hợp, đơn vị và hai điều kiện nghịch đảo, không dùng giao hoán.

Tính duy nhất cho phép dùng ký hiệu \(a^{-1}\) như một phần tử xác định. Đồng thời:

\[
e^{-1}=e,
\qquad(a^{-1})^{-1}=a.
\]

## 6. Các luật khử và giải phương trình

### 6.1. Khử bên trái

Nếu:

\[
a*b=a*c,
\]

nhân \(a^{-1}\) bên trái hai vế:

\[
a^{-1}*(a*b)=a^{-1}*(a*c).
\]

Đổi ngoặc cho:

\[
(a^{-1}*a)*b=(a^{-1}*a)*c,
\]

nên \(b=c\).

Tương tự, từ \(b*a=c*a\), nhân nghịch đảo bên phải cho \(b=c\).

### 6.2. Giải phương trình theo đúng phía

Phương trình:

\[
a*x=b
\]

có nghiệm duy nhất:

\[
x=a^{-1}*b.
\]

Phương trình:

\[
x*a=b
\]

có nghiệm duy nhất:

\[
x=b*a^{-1}.
\]

Hai công thức không được tùy ý đổi chỗ trong nhóm không giao hoán.

Với phương trình:

\[
a*x*b=c,
\]

nhân bên trái với \(a^{-1}\), bên phải với \(b^{-1}\), thu được:

\[
x=a^{-1}*c*b^{-1}.
\]

Đây là một cách suy luận đáng tin cậy hơn việc viết chung chung “chuyển vế” mà không giữ thứ tự.

## 7. Nghịch đảo của một tích: phải đảo thứ tự

Trong mọi nhóm:

\[
\boxed{(a*b)^{-1}=b^{-1}*a^{-1}.}
\]

Thật vậy:

\[
(a*b)*(b^{-1}*a^{-1})
=a*(b*b^{-1})*a^{-1}
=a*e*a^{-1}=e.
\]

Theo chiều còn lại:

\[
(b^{-1}*a^{-1})*(a*b)
=b^{-1}*(a^{-1}*a)*b=e.
\]

Vậy biểu thức là nghịch đảo hai phía; tính duy nhất cho công thức.

Với nhiều phần tử:

\[
(a_1*a_2*\cdots*a_k)^{-1}
=a_k^{-1}*\cdots*a_2^{-1}*a_1^{-1}.
\]

Điều này tương ứng với việc tháo các thao tác theo thứ tự ngược. Nếu đã thực hiện một thao tác rồi một thao tác tiếp theo, cần hoàn tác thao tác sau trước khi hoàn tác thao tác đầu.

Trong nhóm giao hoán, việc đảo thứ tự có thể không làm đổi kết quả. Nhưng công thức đảo thứ tự mới là công thức đúng cho nhóm tổng quát.

## 8. Ví dụ hữu hạn: cộng các lớp số dư

Với \(m>0\), xét:

\[
\mathbb Z/m\mathbb Z
=\{[0]_m,[1]_m,\ldots,[m-1]_m\}.
\]

Định nghĩa:

\[
[a]_m+[b]_m=[a+b]_m.
\]

Phép toán không phụ thuộc cách chọn đại diện, vì thay \(a,b\) bởi các số đồng dư chỉ làm tổng thay đổi một bội của \(m\).

Ta có:

- Tính đóng và kết hợp kế thừa từ phép cộng số nguyên.
- Đơn vị là \([0]_m\).
- Nghịch đảo của \([a]_m\) là \([-a]_m\).
- Phép cộng giao hoán.

Vì vậy đây là nhóm Abel có \(m\) phần tử.

### 8.1. Bảng cộng mô-đun \(3\)

Bảng dưới dùng các đại diện \(0,1,2\):

| \(+\) | 0 | 1 | 2 |
|---|---:|---:|---:|
| 0 | 0 | 1 | 2 |
| 1 | 1 | 2 | 0 |
| 2 | 2 | 0 | 1 |

Đơn vị là \(0\). Nghịch đảo của \(1\) là \(2\), vì \(1+2\equiv0\pmod3\). Nghịch đảo của \(2\) là \(1\).

Bảng nhóm hữu hạn có mỗi phần tử xuất hiện đúng một lần trong từng hàng và từng cột, do các luật khử và khả năng giải phương trình. Tuy nhiên, chỉ quan sát tính chất hàng–cột chưa thay thế việc kiểm tra tính kết hợp của một phép toán được đưa ra tùy ý.

## 9. Phép nhân mô-đun: chọn đúng tập phần tử

Toàn bộ các lớp mô-đun \(m\geq2\) không tạo nhóm với phép nhân, vì \([0]_m\) không có nghịch đảo nhân.

Chỉ bỏ lớp \([0]_m\) cũng chưa luôn đủ. Ví dụ mô-đun \(6\):

\[
[2]_6\cdot[3]_6=[0]_6,
\]

nên tập các lớp khác \(0\) thậm chí không đóng với phép nhân.

Tập phù hợp là:

\[
U(m)=\{[a]_m\mid\gcd(a,m)=1\},
\qquad m\geq2.
\]

Các lớp này có nghịch đảo nhân theo Bézout. Tích của hai lớp nguyên tố cùng nhau với \(m\) cũng nguyên tố cùng nhau với \(m\), nên tập đóng. Phép nhân kết hợp, có đơn vị \([1]_m\) và giao hoán. Vì vậy \(U(m)\) là nhóm Abel với phép nhân.

Ví dụ:

\[
U(8)=\{[1]_8,[3]_8,[5]_8,[7]_8\}.
\]

Mỗi phần tử là nghịch đảo của chính nó, vì bình phương của mỗi đại diện trên đều đồng dư \(1\) mô-đun \(8\).

Nếu \(p\) nguyên tố, mọi lớp khác \([0]_p\) đều nguyên tố cùng nhau với \(p\). Vì thế chúng tạo nhóm nhân có \(p-1\) phần tử.

Ví dụ mô-đun \(7\), các cặp nghịch đảo là:

\[
1\leftrightarrow1,\quad
2\leftrightarrow4,\quad
3\leftrightarrow5,\quad
6\leftrightarrow6.
\]

Cần phân biệt nhóm cộng và nhóm nhân trên các lớp số dư: chúng có đơn vị, nghịch đảo và có thể cả tập phần tử khác nhau.

## 10. Hoán vị: ví dụ nhóm không giao hoán

Một **hoán vị** của tập \(S\) là một song ánh \(S\to S\). Tập tất cả hoán vị của \(S\), với phép hợp thành, tạo thành một nhóm.

Ta dùng quy ước:

\[
(f\circ g)(x)=f(g(x)),
\]

nghĩa là thực hiện \(g\) trước rồi \(f\).

Vì sao là nhóm?

- Hợp thành hai song ánh vẫn là song ánh.
- Hợp thành hàm có tính kết hợp.
- Hàm đồng nhất \(\operatorname{id}(x)=x\) là đơn vị.
- Mỗi song ánh có hàm ngược, cũng là một song ánh.

Với tập có \(n\) phần tử, nhóm này thường ký hiệu \(S_n\), có \(n!\) phần tử.

### 10.1. Thứ tự thao tác làm thay đổi kết quả

Trên \(\{1,2,3\}\), cho:

- \(a\) đổi chỗ \(1,2\), giữ \(3\).
- \(b\) đổi chỗ \(2,3\), giữ \(1\).

Tại phần tử \(1\):

\[
(a\circ b)(1)=a(1)=2,
\]

nhưng:

\[
(b\circ a)(1)=b(2)=3.
\]

Do đó \(a\circ b\ne b\circ a\). Nhóm \(S_3\) không giao hoán.

Mỗi phép đổi chỗ trên là nghịch đảo của chính nó. Nhưng nghịch đảo của hợp thành vẫn cần đảo thứ tự:

\[
(a\circ b)^{-1}=b\circ a.
\]

### 10.2. Cài đặt hoán vị bằng Java

Dùng mảng `p`, trong đó `p[i]` là ảnh của `i`. Các phần tử được đánh số từ `0` đến `n - 1`.

```java
import java.util.Arrays;

public class PermutationGroup {
    static void validate(int[] p) {
        boolean[] seen = new boolean[p.length];
        for (int image : p) {
            if (image < 0 || image >= p.length || seen[image]) {
                throw new IllegalArgumentException("Not a permutation");
            }
            seen[image] = true;
        }
    }

    static int[] compose(int[] f, int[] g) {
        validate(f);
        validate(g);
        if (f.length != g.length) {
            throw new IllegalArgumentException("Different underlying sets");
        }
        int[] result = new int[f.length];
        for (int i = 0; i < result.length; i++) {
            result[i] = f[g[i]]; // g trước, f sau
        }
        return result;
    }

    static int[] inverse(int[] p) {
        validate(p);
        int[] result = new int[p.length];
        for (int i = 0; i < p.length; i++) {
            result[p[i]] = i;
        }
        return result;
    }

    public static void main(String[] args) {
        int[] a = {1, 0, 2};
        int[] b = {0, 2, 1};

        int[] product = compose(a, b);
        System.out.println(Arrays.toString(product));
        // [1, 2, 0]
        System.out.println(Arrays.toString(compose(b, a)));
        // [2, 0, 1]
        System.out.println(Arrays.toString(inverse(product)));
        // [2, 0, 1]
        System.out.println(Arrays.toString(
            compose(product, inverse(product))
        ));
        // [0, 1, 2]: hoán vị đồng nhất
    }
}
```

Đoạn mã giả định các mảng khác `null`. Kiểm tra mỗi ảnh nằm trong miền và không lặp bảo đảm mảng biểu diễn một song ánh trên tập hữu hạn. Các hàm tạo mảng mới, giữ nguyên mảng đầu vào.

Mỗi phép hợp thành hoặc tìm nghịch đảo tốn \(O(n)\) thời gian và \(O(n)\) bộ nhớ kết quả, tính cả các bước xác minh trong đoạn mã.

## 11. Lũy thừa trong nhóm

Với cách viết nhân, định nghĩa:

\[
a^0=e,
\qquad a^n=\underbrace{a*a*\cdots*a}_{n\text{ lần}}
\quad(n>0),
\]

và:

\[
a^{-n}=(a^{-1})^n\quad(n>0).
\]

Tính kết hợp làm biểu thức lặp xác định rõ. Với mọi số nguyên \(r,s\):

\[
a^r*a^s=a^{r+s},
\qquad(a^r)^s=a^{rs}.
\]

Các công thức này chỉ liên quan đến các lũy thừa của **cùng một phần tử**, nên không cần nhóm giao hoán.

Ngược lại, không được mặc định:

\[
(a*b)^n=a^n*b^n.
\]

Ngay với \(n=2\), vế trái là \(a*b*a*b\), còn vế phải là \(a*a*b*b\); muốn đổi vị trí các phần tử ở giữa phải có điều kiện giao hoán thích hợp.

Với nhóm cộng, thay ký hiệu lũy thừa bằng bội nguyên: \(na=a+\cdots+a\), \(0a=0\), và bội âm dùng số đối. Hai cách viết biểu diễn cùng ý tưởng lặp một phép toán nhóm.

## 12. Ứng dụng: tích lũy và truy vấn trên một đoạn

Cho dãy \(g_1,\ldots,g_n\) trong một nhóm. Định nghĩa kết quả tiền tố:

\[
P_0=e,
\qquad P_k=g_1*g_2*\cdots*g_k.
\]

Muốn lấy tích theo đúng thứ tự trên đoạn từ \(l\) đến \(r\), đặt:

\[
S=g_l*g_{l+1}*\cdots*g_r.
\]

Ta có:

\[
P_r=P_{l-1}*S.
\]

Nhân nghịch đảo bên trái cho:

\[
\boxed{S=P_{l-1}^{-1}*P_r.}
\]

Công thức đúng cả khi nhóm không giao hoán, vì đã giữ đúng phía của nghịch đảo.

Với phép cộng số nguyên, công thức trở thành tổng đoạn quen thuộc:

\[
S=P_r-P_{l-1}.
\]

Với XOR, mỗi phần tử tự nghịch đảo, nên XOR đoạn là:

\[
S=P_{l-1}\oplus P_r.
\]

Tính kết hợp cho phép xây tiền tố; nghịch đảo cho phép loại tiền tố không cần dùng. Một monoid không có nghịch đảo nói chung không hỗ trợ chính phép loại bỏ này.

Chi phí truy vấn còn phụ thuộc chi phí phép toán và nghịch đảo trên phần tử đang dùng. Chẳng hạn một phép hợp thành hoán vị mảng dài \(k\) không có chi phí hằng số theo \(k\).

## 13. Chú ý khi chuyển tiên đề toán học thành chương trình

Một tập giá trị máy tính và phép toán cài đặt phải thực sự thỏa các luật được dùng. Không thể suy ra điều đó chỉ vì phép toán có tên quen thuộc.

Ví dụ, phép cộng số thực trong toán học có tính kết hợp, nhưng cộng dấu phẩy động có thể không. Với các giá trị `double`:

```text
a = 1e16
b = -1e16
c = 1

(a + b) + c  cho 1
 a + (b + c) cho 0
```

Sự khác biệt xuất hiện do làm tròn. Vì thế không thể áp dụng mọi lập luận của nhóm cộng số thực cho phép cộng dấu phẩy động thực tế mà bỏ qua cách biểu diễn.

Với một cấu trúc hữu hạn được cho bằng bảng phép toán, có thể kiểm tra trực tiếp tính đóng, đơn vị, nghịch đảo và tính kết hợp trên mọi bộ ba. Nếu có \(n\) phần tử và mỗi tra bảng mất \(O(1)\), kiểm tra kết hợp theo cách trực tiếp tốn \(O(n^3)\). Thử một số bộ ba chỉ cung cấp ví dụ, chưa chứng minh tiên đề cho toàn bộ bảng.

## 14. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Mọi nhóm đều giao hoán | Nhóm hoán vị \(S_3\) là phản ví dụ |
| Kết hợp cho phép đổi vị trí phần tử | Kết hợp chỉ cho phép đổi ngoặc |
| Nghịch đảo luôn là \(1/a\) | Phụ thuộc phép toán: cộng dùng số đối, XOR dùng chính phần tử, hợp thành dùng hàm ngược |
| Có đơn vị và kết hợp là đủ | Còn cần nghịch đảo của mọi phần tử trong chính tập |
| \((a*b)^{-1}=a^{-1}*b^{-1}\) luôn đúng | Công thức tổng quát phải đảo thứ tự |
| Mọi lớp khác \(0\) đều có nghịch đảo nhân mô-đun | Chỉ các lớp nguyên tố cùng nhau với mô-đun có nghịch đảo |
| Nghịch đảo có thể nằm ngoài tập | Nó phải thuộc cùng tập để cấu trúc là nhóm |
| Bảng có mỗi hàng là hoán vị thì chắc chắn là nhóm | Vẫn phải xác minh các tiên đề, đặc biệt tính kết hợp |
| Tên phép toán trong mã đủ bảo đảm luật đại số | Cần xét ngữ nghĩa cài đặt, như làm tròn và cách biểu diễn |

## 15. Bài tập tự kiểm tra

### Bài 1. Nhận diện nhóm

Tập các số nguyên chẵn với phép cộng có phải nhóm không?

**Đáp án:** Có. Tổng hai số chẵn vẫn chẵn; phép cộng kết hợp; \(0\) chẵn; số đối của một số chẵn vẫn chẵn. Đây là nhóm Abel.

### Bài 2. Phần tử không có nghịch đảo

Vì sao các số nguyên dương với phép nhân không là nhóm?

**Đáp án:** Số \(2\) không có nghịch đảo nhân trong tập số nguyên dương, dù phép nhân đóng, kết hợp và có đơn vị \(1\).

### Bài 3. Nghịch đảo cộng theo mô-đun

Tìm nghịch đảo của \([5]_{12}\) trong nhóm cộng mô-đun \(12\).

**Đáp án:** \([7]_{12}\), vì \(5+7\equiv0\pmod{12}\).

### Bài 4. Nghịch đảo nhân theo mô-đun

Các lớp \([5]_{12}\), \([6]_{12}\) có nghịch đảo nhân không?

**Đáp án:** \([5]_{12}\) có và tự nghịch đảo, vì \(25\equiv1\pmod{12}\). Lớp \([6]_{12}\) không có, vì \(\gcd(6,12)=6\ne1\).

### Bài 5. Giữ đúng thứ tự

Trong một nhóm, giải phương trình \(a*x*b=c\).

**Đáp án:** \(x=a^{-1}*c*b^{-1}\). Nghịch đảo của \(a\) được nhân bên trái, nghịch đảo của \(b\) được nhân bên phải.

### Bài 6. Nghịch đảo của chuỗi thao tác

Viết nghịch đảo của \(a*b*c\).

**Đáp án:** \(c^{-1}*b^{-1}*a^{-1}\).

### Bài 7. Mọi phần tử đều tự nghịch đảo

Giả sử trong một nhóm, mọi phần tử \(x\) đều thỏa \(x^{-1}=x\). Chứng minh nhóm giao hoán.

**Lời giải:** Với mọi \(a,b\), phần tử \(a*b\) cũng tự nghịch đảo. Mặt khác:

\[
a*b=(a*b)^{-1}=b^{-1}*a^{-1}=b*a.
\]

Vì vậy mọi cặp giao hoán.

## 16. Các mốc cần nắm

Một nhóm gồm một tập không rỗng và phép toán đóng, kết hợp, có đơn vị và có nghịch đảo cho mọi phần tử. Các tiên đề bảo đảm đơn vị, nghịch đảo và nghiệm của các phương trình cơ bản đều duy nhất.

Khi làm việc với nhóm tổng quát, cần giữ đúng thứ tự: nghịch đảo của tích phải đảo thứ tự, còn khử thừa số phải nhân nghịch đảo đúng phía. Các ví dụ cộng số nguyên, cộng mô-đun, XOR và hoán vị cho thấy cùng một cấu trúc có thể mô tả nhiều cách tính khác nhau, đồng thời giải thích những công thức quen thuộc trong thuật toán.