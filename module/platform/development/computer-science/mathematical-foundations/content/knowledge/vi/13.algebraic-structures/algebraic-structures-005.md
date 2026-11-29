# Nhóm con, nhóm sinh bởi một phần tử và cấp của phần tử

Một nhóm mô tả các thao tác có thể kết hợp và đảo ngược. Trong nhiều bài toán, ta chỉ sử dụng một phần các thao tác đó, hoặc chỉ lặp đi lặp lại một thao tác cố định. Khi nào phần đang dùng vẫn là một nhóm? Sau bao nhiêu lần lặp, thao tác trở về trạng thái không thay đổi gì?

Nhóm con, nhóm cyclic và cấp của phần tử trả lời những câu hỏi này. Chúng giúp phân tích các bước dịch vòng, chu kỳ hoán vị và tập trạng thái có thể đạt được bằng một phép biến đổi lặp.

## 1. Ký hiệu và kiến thức nền

Cho một nhóm \((G,\cdot)\), với phần tử đơn vị \(e\). Ta viết tích \(ab\) thay cho \(a\cdot b\), và \(a^{-1}\) là nghịch đảo của \(a\).

Nhóm có phép toán đóng, kết hợp, có đơn vị và mọi phần tử có nghịch đảo. Không giả sử nhóm giao hoán nếu chưa nêu rõ.

Lũy thừa của một phần tử được định nghĩa:

\[
g^0=e,\qquad g^n=\underbrace{g\cdots g}_{n\text{ lần}}\quad(n>0),
\]

\[
g^{-n}=(g^{-1})^n\quad(n>0).
\]

Với mọi \(m,n\in\mathbb Z\):

\[
g^mg^n=g^{m+n},\qquad(g^m)^{-1}=g^{-m},
\qquad(g^m)^n=g^{mn}.
\]

Các quy tắc này đúng với các lũy thừa của **cùng một phần tử**, kể cả khi toàn bộ nhóm không giao hoán. Chúng không cho phép tùy ý đổi thứ tự những phần tử khác nhau.

Trong nhóm viết theo phép cộng, đổi ký hiệu tương ứng:

| Ký hiệu nhân | Ký hiệu cộng |
|---|---|
| \(e\) | \(0_G\) |
| \(g^{-1}\) | \(-g\) |
| \(g^n\) | \(ng\) |
| \(g^n=e\) | \(ng=0_G\) |

## 2. Nhóm con là gì?

Một tập con không rỗng \(H\subseteq G\) là **nhóm con** của \(G\) nếu với chính phép toán thừa hưởng từ \(G\), tập \(H\) tạo thành một nhóm. Ký hiệu:

\[
H\le G.
\]

Điều này yêu cầu:

- Kết hợp hai phần tử của \(H\) vẫn ở trong \(H\).
- \(H\) chứa đơn vị của \(G\).
- Nghịch đảo của mỗi phần tử của \(H\) vẫn thuộc \(H\).

Tính kết hợp đã đúng trong \(G\), nên tự đúng khi giới hạn trên \(H\). Không cần chứng minh lại một phép toán mới.

Một nhóm con dùng **cùng phép toán**, không phải một phép toán được thay riêng cho tập con. Chỉ việc một tập có thể mang một cấu trúc nhóm nào đó chưa đủ để kết luận nó là nhóm con của nhóm đang xét.

Hai nhóm con luôn có là:

\[
\{e\}\le G,\qquad G\le G.
\]

## 3. Tiêu chuẩn kiểm tra nhóm con

### 3.1. Tiêu chuẩn đóng và nghịch đảo

Một tập \(H\subseteq G\) là nhóm con khi và chỉ khi:

\[
H\ne\varnothing,
\]

\[
\forall a,b\in H,\quad ab\in H,
\]

\[
\forall a\in H,\quad a^{-1}\in H.
\]

Không phải thêm một điều kiện riêng về đơn vị: chọn \(a\in H\), rồi \(aa^{-1}=e\in H\).

### 3.2. Tiêu chuẩn một phép kiểm tra

Một dạng thường tiện hơn:

\[
\boxed{H\le G
\iff H\ne\varnothing\text{ và }\forall a,b\in H,\ ab^{-1}\in H.}
\]

**Chứng minh chiều đủ:**

1. Chọn \(a\in H\). Khi đó \(aa^{-1}=e\in H\).
2. Với mọi \(b\in H\), từ \(e,b\in H\) suy ra \(eb^{-1}=b^{-1}\in H\).
3. Với \(a,b\in H\), vì \(b^{-1}\in H\), tiêu chuẩn cho \(a(b^{-1})^{-1}=ab\in H\).

Vậy \(H\) đóng theo tích, chứa đơn vị và đóng theo nghịch đảo. Tính kết hợp được thừa hưởng, nên \(H\) là nhóm.

Chiều cần là hệ quả trực tiếp của tính đóng và sự tồn tại nghịch đảo trong nhóm con.

Trong ký hiệu cộng, tiêu chuẩn trở thành:

\[
\boxed{H\le G
\iff H\ne\varnothing\text{ và }\forall a,b\in H,\ a-b\in H.}
\]

Điều kiện không rỗng rất quan trọng. Mệnh đề về mọi cặp trong tập rỗng đúng một cách hiển nhiên, nhưng tập rỗng không chứa phần tử đơn vị nên không phải nhóm.

## 4. Ví dụ và phản ví dụ nhóm con

### 4.1. Các bội của một số nguyên

Với \(d\in\mathbb Z\), đặt:

\[
d\mathbb Z=\{dk\mid k\in\mathbb Z\}.
\]

Đây là nhóm con của \((\mathbb Z,+)\), vì nó chứa 0, và:

\[
du-dv=d(u-v)\in d\mathbb Z.
\]

Ví dụ \(2\mathbb Z\) là nhóm các số nguyên chẵn. Với \(d=0\), ta được nhóm con \(\{0\}\).

### 4.2. Các số không âm

Tập \(\mathbb N_0\) không phải nhóm con của \((\mathbb Z,+)\). Nó chứa 0 và đóng theo cộng, nhưng không chứa \(-1\), là đối của 1.

Tập đóng dưới phép toán chưa chắc là nhóm con nếu thiếu nghịch đảo.

### 4.3. Một tập hữu hạn trong nhóm nhân

Trong nhóm \((\mathbb R\setminus\{0\},\cdot)\):

\[
H=\{1,-1\}
\]

là nhóm con. Đơn vị là 1; cả hai phần tử đều là nghịch đảo của chính nó; tích của chúng vẫn ở trong tập.

### 4.4. Một đoạn số nguyên

Tập \(\{-2,-1,0,1,2\}\) không phải nhóm con của \((\mathbb Z,+)\), vì \(2+2=4\) nằm ngoài tập. Có chứa 0 và các phần tử đối vẫn chưa đủ nếu không đóng theo phép toán.

## 5. Điều đặc biệt khi tập con hữu hạn

Nếu \(H\subseteq G\) **hữu hạn và không rỗng**, chỉ cần \(H\) đóng theo tích để kết luận \(H\) là nhóm con.

Để thấy điều đó, lấy \(h\in H\). Do đóng, các phần tử:

\[
h,h^2,h^3,\ldots
\]

đều thuộc \(H\). Vì \(H\) hữu hạn, có hai lũy thừa bằng nhau:

\[
h^i=h^j,\qquad1\le i<j.
\]

Khử \(h^i\) trong nhóm \(G\), được:

\[
h^{j-i}=e.
\]

Vì \(j-i\ge1\), suy ra \(e\in H\). Đồng thời:

\[
h^{-1}=h^{j-i-1}\in H.
\]

Nếu số mũ ở đây bằng 0, kết quả là \(e\), mà ta vừa chứng minh thuộc \(H\). Như vậy mọi phần tử đều có nghịch đảo trong \(H\).

Không được bỏ giả thiết hữu hạn: \(\mathbb N_0\) trong nhóm cộng số nguyên là một tập không rỗng, đóng theo cộng nhưng không là nhóm con.

## 6. Giao và hợp của các nhóm con

Giao của mọi họ nhóm con của \(G\) vẫn là nhóm con. Với họ không rỗng, mọi nhóm con đều chứa \(e\), nên giao không rỗng. Nếu \(a,b\) thuộc giao thì \(ab^{-1}\) thuộc từng nhóm con, nên thuộc giao.

Với họ rỗng, quy ước giao tương đối trong \(G\) là \(G\), cũng là nhóm con.

Ngược lại, hợp của hai nhóm con không nhất thiết là nhóm con. Trong \((\mathbb Z,+)\), xét:

\[
2\mathbb Z\cup3\mathbb Z.
\]

Nó chứa 2 và 3 nhưng không chứa \(2+3=5\), nên không đóng.

Đây là một ví dụ về sự khác biệt giữa “lấy toàn bộ các phần tử đã có” và “bổ sung đủ các hệ quả để đóng thành nhóm”. Khái niệm nhóm sinh thực hiện việc bổ sung thứ hai.

## 7. Nhóm con sinh bởi một phần tử

Với \(g\in G\), định nghĩa:

\[
\boxed{\langle g\rangle=\{g^n\mid n\in\mathbb Z\}.}
\]

Đây là **nhóm con sinh bởi \(g\)**.

Nó là nhóm con vì chứa \(g^0=e\), và:

\[
g^m(g^n)^{-1}=g^{m-n}\in\langle g\rangle.
\]

Hơn nữa, đây là nhóm con nhỏ nhất chứa \(g\): nếu \(H\le G\) và \(g\in H\), thì tính đóng và nghịch đảo buộc mọi \(g^n\) thuộc \(H\). Vì vậy:

\[
\langle g\rangle\subseteq H.
\]

Từ “sinh” bao gồm cả phép lặp thuận và nghịch, không chỉ các lũy thừa dương.

Trong nhóm cộng:

\[
\boxed{\langle g\rangle=\{ng\mid n\in\mathbb Z\}.}
\]

Ví dụ trong \((\mathbb Z,+)\):

\[
\langle4\rangle=4\mathbb Z
=\{\ldots,-8,-4,0,4,8,\ldots\}.
\]

## 8. Nhóm cyclic

Một nhóm \(G\) gọi là **cyclic** nếu có \(g\in G\) sao cho:

\[
G=\langle g\rangle.
\]

Phần tử \(g\) được gọi là phần tử sinh của nhóm.

Ví dụ:

- \((\mathbb Z,+)=\langle1\rangle=\langle-1\rangle\) là nhóm cyclic vô hạn.
- \((\mathbb Z_n,+)=\langle1\rangle\) là nhóm cyclic hữu hạn.
- \(\{1,-1\}\) theo phép nhân được sinh bởi \(-1\).

Mọi nhóm cyclic giao hoán. Thật vậy, mọi cặp phần tử có dạng \(g^m,g^n\), và:

\[
g^mg^n=g^{m+n}=g^{n+m}=g^ng^m.
\]

Điều này đúng ngay cả khi \(\langle g\rangle\) nằm trong một nhóm lớn hơn không giao hoán. Một phần tử duy nhất luôn sinh ra nhóm con giao hoán, nhưng cả nhóm lớn chưa chắc giao hoán.

Chiều đảo sai: một nhóm giao hoán chưa chắc cyclic. Chẳng hạn \(\mathbb Z_2\times\mathbb Z_2\) có bốn phần tử, nhưng mọi phần tử khác 0 đều cộng hai lần thành 0, nên không phần tử nào sinh đủ bốn phần tử.

## 9. Cấp của phần tử

**Cấp của phần tử** \(g\in G\), ký hiệu \(\operatorname{ord}(g)\), là số nguyên dương nhỏ nhất \(d\) sao cho:

\[
\boxed{g^d=e}.
\]

Nếu không tồn tại số nguyên dương như vậy, \(g\) có **cấp vô hạn**.

Trong ký hiệu cộng, ta tìm số nguyên dương nhỏ nhất \(d\) thỏa:

\[
dg=0_G.
\]

Một số ví dụ:

- \(\operatorname{ord}(e)=1\).
- Trong nhóm nhân \(\{1,-1\}\), \(-1\) có cấp 2.
- Trong \((\mathbb Z,+)\), mọi số nguyên khác 0 có cấp vô hạn.
- Trong \((\mathbb Z_6,+)\), lớp 2 có cấp 3 vì \(2,4,0\) là ba trạng thái liên tiếp.

Không nhầm cấp phần tử với **cấp của nhóm** \(|G|\), là số phần tử của nhóm khi nhóm hữu hạn. Một nhóm có thể chứa nhiều phần tử với các cấp khác nhau.

Một nhóm vô hạn vẫn có thể chứa phần tử cấp hữu hạn. Ví dụ trong \(\mathbb Z\times\mathbb Z_2\), phần tử \((0,1)\) có cấp 2 dù cả nhóm vô hạn.

## 10. Cấp chính là kích thước của nhóm con sinh

Nếu \(g\) có cấp hữu hạn \(d\), thì:

\[
\boxed{\langle g\rangle=\{e,g,g^2,\ldots,g^{d-1}\}},
\]

và các phần tử trong danh sách đôi một khác nhau. Do đó:

\[
\boxed{|\langle g\rangle|=d}.
\]

### 10.1. Vì sao không có phần tử mới sau đó?

Với mọi \(n\in\mathbb Z\), chia có dư:

\[
n=qd+r,\qquad0\le r<d.
\]

Khi đó:

\[
g^n=(g^d)^qg^r=g^r.
\]

Lập luận áp dụng cả số mũ âm, vì phép lũy thừa trong nhóm đã được định nghĩa cho mọi số nguyên.

### 10.2. Vì sao các phần tử đầu khác nhau?

Nếu \(g^i=g^j\) với \(0\le i<j<d\), khử được \(g^{j-i}=e\), trong đó \(0<j-i<d\). Điều này trái với tính nhỏ nhất của \(d\).

Suy ra hai quy tắc quan trọng:

\[
\boxed{g^k=e\iff d\mid k},
\]

\[
\boxed{g^m=g^n\iff d\mid(m-n)}.
\]

Nếu \(g\) có cấp vô hạn, các lũy thừa \(g^n\) đôi một khác nhau: một đẳng thức giữa hai số mũ khác nhau sẽ tạo ra một lũy thừa dương bằng \(e\), mâu thuẫn.

## 11. Công thức cấp của một lũy thừa

Nếu \(g\) có cấp hữu hạn \(d\), thì với mọi \(k\in\mathbb Z\):

\[
\boxed{\operatorname{ord}(g^k)=\frac{d}{\gcd(d,k)}}.
\]

Ở đây \(\gcd(d,k)\) lấy không âm; \(\gcd(d,0)=d\), nên công thức cho cấp của \(g^0=e\) bằng 1.

**Chứng minh:** Gọi \(\delta=\gcd(d,k)\), viết:

\[
d=\delta d',\qquad k=\delta k',\qquad\gcd(d',k')=1.
\]

Ta cần số nguyên dương nhỏ nhất \(t\) sao cho:

\[
(g^k)^t=e
\iff g^{kt}=e
\iff d\mid kt.
\]

Điều này tương đương \(d'\mid k't\), rồi tương đương \(d'\mid t\) vì \(d',k'\) nguyên tố cùng nhau. Giá trị dương nhỏ nhất là \(d'=d/\delta\).

Một hệ quả:

\[
\operatorname{ord}(g^{-1})=\operatorname{ord}(g).
\]

Nếu \(g\) cấp vô hạn và \(k\ne0\), thì \(g^k\) cũng cấp vô hạn; nếu nó có cấp hữu hạn, ta sẽ có một lũy thừa khác 0 của \(g\) bằng \(e\).

## 12. Khi nào một lũy thừa vẫn sinh cả nhóm cyclic?

Giả sử \(G=\langle g\rangle\) và \(|G|=d\). Khi đó:

\[
\boxed{\langle g^k\rangle=G\iff\gcd(d,k)=1}.
\]

Thật vậy, nhóm con \(\langle g^k\rangle\) có \(d/\gcd(d,k)\) phần tử. Nó bằng \(G\) khi và chỉ khi kích thước bằng \(d\).

Vì vậy một nhóm cyclic hữu hạn có đúng \(\varphi(d)\) phần tử sinh, trong đó \(\varphi\) là hàm Euler đếm các lớp nguyên tố cùng nhau với \(d\).

### Ví dụ trong nhóm cộng modulo 12

Với lớp \(k\in\mathbb Z_{12}\):

\[
\operatorname{ord}(k)=\frac{12}{\gcd(12,k)}.
\]

| Phần tử | Cấp | Nhóm con sinh |
|---:|---:|---|
| 0 | 1 | \(\{0\}\) |
| 4 | 3 | \(\{0,4,8\}\) |
| 6 | 2 | \(\{0,6\}\) |
| 8 | 3 | \(\{0,8,4\}\) |
| 5 | 12 | Toàn bộ \(\mathbb Z_{12}\) |

Các phần tử sinh toàn bộ nhóm là:

\[
1,5,7,11.
\]

Chúng chính là các lớp nguyên tố cùng nhau với 12. Nhóm con sinh bởi 4 và bởi 8 trùng nhau, dù thứ tự duyệt qua các phần tử có thể khác nhau.

## 13. Nhóm con của nhóm cộng số nguyên

Mọi nhóm con của \((\mathbb Z,+)\) đều có dạng:

\[
\boxed{d\mathbb Z\quad\text{với một }d\ge0.}
\]

Nếu nhóm con \(H=\{0\}\), chọn \(d=0\). Nếu \(H\ne\{0\}\), do có phần tử đối, \(H\) chứa ít nhất một số nguyên dương. Chọn \(d\) là số dương nhỏ nhất của \(H\).

Với mọi \(h\in H\), chia:

\[
h=qd+r,\qquad0\le r<d.
\]

Vì \(h,qd\in H\), suy ra:

\[
r=h-qd\in H.
\]

Tính nhỏ nhất của \(d\) buộc \(r=0\), nên \(d\mid h\). Vậy \(H\subseteq d\mathbb Z\). Chiều ngược đúng vì \(d\in H\), nên mọi bội nguyên của \(d\) thuộc \(H\).

Chứng minh này kết hợp ba công cụ: tiêu chuẩn nhóm con, nguyên lý số nguyên dương nhỏ nhất và phép chia có dư. Nó cũng cho thấy mọi nhóm con của nhóm cyclic vô hạn \((\mathbb Z,+)\) vẫn cyclic.

## 14. Cấp phần tử trong nhóm hữu hạn và định lý Lagrange

Nếu \(G\) hữu hạn, mọi phần tử đều có cấp hữu hạn. Dãy các lũy thừa phải lặp, từ đó có một lũy thừa dương bằng \(e\).

Một kết quả mạnh hơn là:

\[
\boxed{\operatorname{ord}(g)\mid|G|}.
\]

Đây là hệ quả của định lý Lagrange: cấp của một nhóm con hữu hạn chia hết cấp của nhóm chứa nó.

Ý tưởng chứng minh Lagrange là chia \(G\) thành các lớp kề trái:

\[
aH=\{ah\mid h\in H\}.
\]

Các lớp này hoặc trùng nhau hoặc rời nhau, và mỗi lớp có cùng số phần tử với \(H\), do ánh xạ \(h\mapsto ah\) là song ánh. Vì chúng phân hoạch \(G\), số phần tử của \(G\) là một bội của \(|H|\). Áp dụng cho \(H=\langle g\rangle\) được công thức trên.

Hệ quả:

\[
g^{|G|}=e
\]

với mọi \(g\in G\) hữu hạn.

Không được đảo kết luận thành “mọi ước của \(|G|\) đều là cấp của một phần tử”. Ví dụ \(\mathbb Z_2\times\mathbb Z_2\) có cấp nhóm 4 nhưng không có phần tử cấp 4.

Nếu nhóm hữu hạn có cấp nguyên tố \(p\), thì mọi phần tử khác \(e\) có cấp \(p\), nên sinh toàn bộ nhóm. Đó là một trường hợp mà cấp nhóm đủ quyết định tính cyclic.

## 15. Ví dụ hoán vị: cấp bằng BCNN các độ dài chu trình

Mọi hoán vị của một tập hữu hạn phân tích thành các chu trình rời nhau. Một chu trình độ dài \(r\) trở về đồng nhất sau đúng các số lần lặp là bội của \(r\).

Nếu các chu trình có độ dài \(r_1,\ldots,r_k\), toàn bộ hoán vị trở về đồng nhất khi và chỉ khi số lần lặp chia hết cho mọi \(r_i\). Vì vậy:

\[
\boxed{\operatorname{ord}(\sigma)=\operatorname{lcm}(r_1,\ldots,r_k)}.
\]

Ví dụ:

\[
\sigma=(1\ 2\ 3)(4\ 5).
\]

Một chu trình cần bội của 3 lần lặp, chu trình kia cần bội của 2. Cấp của \(\sigma\) là 6.

Theo công thức cấp lũy thừa:

\[
\operatorname{ord}(\sigma^2)=6/\gcd(6,2)=3,
\]

\[
\operatorname{ord}(\sigma^3)=6/\gcd(6,3)=2.
\]

Các điểm cố định là chu trình độ dài 1 và không làm thay đổi BCNN.

### Ví dụ Java tính cấp của hoán vị

Biểu diễn hoán vị bằng mảng `permutation`, trong đó `permutation[i]` là ảnh của vị trí `i`:

```java
import java.math.BigInteger;

static BigInteger permutationOrder(int[] permutation) {
    int n = permutation.length;
    boolean[] usedAsImage = new boolean[n];
    for (int image : permutation) {
        if (image < 0 || image >= n || usedAsImage[image]) {
            throw new IllegalArgumentException("not a permutation");
        }
        usedAsImage[image] = true;
    }

    boolean[] visited = new boolean[n];
    BigInteger order = BigInteger.ONE;

    for (int start = 0; start < n; start++) {
        if (visited[start]) {
            continue;
        }

        int current = start;
        int length = 0;
        do {
            visited[current] = true;
            length++;
            current = permutation[current];
        } while (current != start);

        BigInteger cycleLength = BigInteger.valueOf(length);
        order = order.divide(order.gcd(cycleLength)).multiply(cycleLength);
    }
    return order;
}
```

Phương thức được đặt trong một lớp Java và giả sử mảng khác `null`. Kiểm tra đầu vào bảo đảm mỗi vị trí xuất hiện đúng một lần làm ảnh; nếu chỉ là một hàm tùy ý, cấu trúc có thể có đuôi đi vào chu trình và lập luận trên không còn phù hợp.

Mỗi vị trí được duyệt một lần trong phần tách chu trình, nên có \(O(n)\) thao tác duyệt và \(O(n)\) bộ nhớ đánh dấu. Chi phí tính các BCNN còn phụ thuộc độ dài các số nguyên lớn. Dùng `BigInteger` vì cấp hoán vị có thể vượt miền giá trị của kiểu số nguyên cố định.

## 16. Ứng dụng: bước dịch vòng có đi qua mọi vị trí không?

Xét \(n>0\) vị trí đánh số modulo \(n\). Mỗi bước cộng một số cố định \(k\):

\[
x\longmapsto x+k\pmod n.
\]

Sau \(t\) bước, độ dịch là \(tk\). Trở lại vị trí ban đầu khi:

\[
tk\equiv0\pmod n.
\]

Số bước dương nhỏ nhất là cấp của lớp \(k\) trong nhóm cộng \(\mathbb Z_n\):

\[
\boxed{\frac{n}{\gcd(n,k)}}.
\]

Do đó:

- Nếu \(\gcd(n,k)=1\), một vòng đi qua đủ \(n\) vị trí.
- Nếu ƯCLN lớn hơn 1, chỉ đi qua một phần các vị trí trước khi quay lại.

Ví dụ \(n=12,k=8\), bắt đầu từ 0:

\[
0\to8\to4\to0.
\]

Chỉ có 3 vị trí được thăm. Với \(k=5\), ƯCLN bằng 1, nên chu kỳ có 12 vị trí.

Đây là điều kiện toán học cần xét trong một quy tắc dò vị trí dùng bước nhảy cố định theo modulo. Chọn một bước khác 0 chưa đủ bảo đảm đi qua toàn bộ miền nếu kích thước miền là hợp số.

## 17. Cách tổ chức một lời giải

Khi cần nhận diện nhóm con hoặc phân tích một phần tử lặp, có thể đi theo trình tự:

1. Nêu nhóm lớn, phép toán và đơn vị.
2. Với nhóm con, kiểm tra không rỗng và tiêu chuẩn \(ab^{-1}\), hoặc \(a-b\) trong ký hiệu cộng.
3. Với một phần tử \(g\), viết rõ \(\langle g\rangle\) bao gồm mọi số mũ nguyên.
4. Nếu có \(g^d=e\), kiểm tra đó có phải số mũ dương nhỏ nhất không.
5. Dùng công thức cấp lũy thừa hoặc công thức modulo nếu đã đủ giả thiết.
6. Phân biệt “quay về đơn vị” với “sinh toàn bộ nhóm”: điều thứ hai còn yêu cầu nhóm con sinh bằng cả nhóm.

Trong một nhóm hữu hạn, có thể nhân lặp đến khi gặp đơn vị để tìm cấp, vì đã biết quá trình phải kết thúc. Trong nhóm vô hạn, không gặp đơn vị sau một số bước hữu hạn không chứng minh cấp vô hạn; cần lập luận toán học hoặc thông tin cấu trúc khác.

## 18. Bài tập tự luyện có hướng dẫn

### Bài 1: Tiêu chuẩn nhóm con

Tập \(5\mathbb Z\) có là nhóm con của \((\mathbb Z,+)\) không?

**Hướng dẫn:** Có. Nó chứa 0 và hiệu của hai bội của 5 vẫn là bội của 5.

### Bài 2: Hợp hai nhóm con

Vì sao \(4\mathbb Z\cup6\mathbb Z\) không là nhóm con của \((\mathbb Z,+)\)?

**Hướng dẫn:** Nó chứa 4 và 6 nhưng không chứa 10, vì 10 không chia hết cho 4 hoặc 6.

### Bài 3: Tìm nhóm con sinh và cấp

Trong \(\mathbb Z_{15}\) theo cộng, tìm \(\langle6\rangle\) và cấp của 6.

**Hướng dẫn:** \(15/\gcd(15,6)=5\). Các phần tử lần lượt là \(0,6,12,3,9\), rồi quay về 0.

### Bài 4: Phần tử sinh toàn bộ nhóm

Các lớp nào sinh nhóm cộng \(\mathbb Z_{10}\)?

**Hướng dẫn:** Các lớp nguyên tố cùng nhau với 10: \(1,3,7,9\). Có \(\varphi(10)=4\) phần tử sinh.

### Bài 5: Cấp của lũy thừa

Nếu \(g\) có cấp 18, tính cấp của \(g^6\), \(g^5\), \(g^{-1}\).

**Hướng dẫn:** Các cấp lần lượt là \(18/6=3\), \(18/1=18\), và 18.

### Bài 6: Cấp một hoán vị

Cho \(\sigma=(1\ 2\ 3\ 4)(5\ 6\ 7)\). Tính cấp của \(\sigma\) và \(\sigma^3\).

**Hướng dẫn:** Cấp của \(\sigma\) là \(\operatorname{lcm}(4,3)=12\). Cấp của \(\sigma^3\) là \(12/\gcd(12,3)=4\).

### Bài 7: Bước dịch vòng

Có 18 vị trí và bước dịch 12. Một chu kỳ từ một vị trí bất kỳ có bao nhiêu vị trí? Nếu muốn đi qua đủ 18 vị trí, bước 5 có phù hợp không?

**Hướng dẫn:** Bước 12 có chu kỳ \(18/\gcd(18,12)=3\). Bước 5 phù hợp vì \(\gcd(18,5)=1\), nên chu kỳ dài 18.

### Bài 8: Phân biệt cấp nhóm và cấp phần tử

Một nhóm có 8 phần tử. Có chắc tồn tại một phần tử cấp 8 không?

**Hướng dẫn:** Không. Trong \(\mathbb Z_2\times\mathbb Z_2\times\mathbb Z_2\), mọi phần tử khác đơn vị có cấp 2, dù nhóm có 8 phần tử.

Các khái niệm trong bài nối tập con với hành vi lặp: nhóm con xác định một miền vẫn ổn định dưới kết hợp và đảo ngược; nhóm sinh mô tả mọi thao tác đạt được từ một phần tử; cấp đo chu kỳ quay lại đơn vị. Từ đó, nhiều câu hỏi về chu kỳ và khả năng đi tới có thể được chuyển thành bài toán ƯCLN, BCNN và chia hết.