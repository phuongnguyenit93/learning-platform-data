# Đồ thị đầy đủ, đồ thị chính quy và các họ đồ thị cơ bản

Một số họ đồ thị xuất hiện lặp lại vì chúng có cấu trúc dễ mô tả: mọi đỉnh nối với nhau, mọi đỉnh có cùng số hàng xóm, các đỉnh nằm trên một đường hoặc một vòng, hay mỗi cạnh nối hai phía khác nhau. Nhận diện những họ này giúp suy ra nhanh số cạnh, bậc đỉnh và một số tính chất mà không cần kiểm tra từng trường hợp riêng lẻ.

Trong chương **Lý thuyết đồ thị**, bài này xây dựng các họ cơ bản bằng định nghĩa và công thức có chứng minh. Trọng tâm là phân biệt “đầy đủ” với “chính quy”, hiểu các họ có thể chồng lấn, và dùng đúng giả thiết khi mô hình hóa mạng hoặc không gian trạng thái.

## 1. Quy ước chung

Các đồ thị trong bài là hữu hạn, đơn, vô hướng:

\[
G=(V,E),\qquad |V|=n,\quad |E|=m.
\]

Không có khuyên và không có cạnh song song. Bậc của đỉnh v là số đỉnh kề với nó, ký hiệu \(\deg(v)\).

Với n đỉnh:

\[
0\le\deg(v)\le n-1.
\]

Định lý bắt tay:

\[
\boxed{\sum_{v\in V}\deg(v)=2m.}
\]

Mỗi cạnh đóng góp 1 vào bậc của mỗi đầu mút, nên được tính đúng hai lần trong tổng.

Trọng số không tham gia định nghĩa bậc thông thường. Một cạnh mang trọng số lớn vẫn chỉ đóng góp 1 vào bậc ở mỗi đầu, giống một cạnh có trọng số nhỏ.

## 2. Đồ thị đầy đủ

### 2.1. Định nghĩa

Đồ thị đầy đủ trên n đỉnh, ký hiệu \(K_n\), có cạnh giữa **mọi cặp đỉnh khác nhau**:

\[
E(K_n)=\binom V2.
\]

Với \(n\ge1\), mỗi đỉnh nối với toàn bộ \(n-1\) đỉnh còn lại:

\[
\boxed{\deg(v)=n-1.}
\]

Số cạnh là:

\[
\boxed{|E(K_n)|=\binom n2=\frac{n(n-1)}2.}
\]

Ta chọn hai đầu mút của cạnh mà không xét thứ tự. Công thức cũng suy ra từ định lý bắt tay:

\[
2m=n(n-1).
\]

### 2.2. Ví dụ K4

```mermaid
graph LR
    A --- B
    A --- C
    A --- D
    B --- C
    B --- D
    C --- D
```

\(K_4\) có 4 đỉnh, mỗi đỉnh bậc 3, tổng cộng 6 cạnh.

Một hình vẽ có các đoạn thẳng giao nhau không nhất thiết có thêm đỉnh tại giao điểm. Chỉ những điểm được chỉ định là đỉnh mới thuộc V.

### 2.3. Điều kiện nhận biết

Đối với đồ thị đơn vô hướng n đỉnh, các điều kiện sau tương đương:

1. G là đồ thị đầy đủ.
2. Mọi đỉnh có bậc \(n-1\).
3. G có đúng \(\binom n2\) cạnh.

Điều kiện thứ ba đủ vì \(\binom n2\) là số cạnh tối đa có thể có trong mô hình này. Nếu đã đạt tối đa, không còn cặp đỉnh nào bị thiếu cạnh.

## 3. Đồ thị chính quy

### 3.1. Định nghĩa

Đồ thị G là **r-chính quy** nếu mọi đỉnh đều có cùng bậc r:

\[
\boxed{\deg(v)=r\quad\text{với mọi }v\in V.}
\]

Với đồ thị không rỗng về đỉnh:

\[
0\le r\le n-1.
\]

Đồ thị đầy đủ \(K_n\) là \((n-1)\)-chính quy. Tuy nhiên, đồ thị chính quy không nhất thiết đầy đủ: một vòng 5 đỉnh có mỗi đỉnh bậc 2 nhưng còn nhiều cặp đỉnh không kề nhau.

“Chính quy” chỉ nói mọi bậc bằng nhau, không nói mọi cặp đỉnh đều có cạnh.

### 3.2. Số cạnh của đồ thị chính quy

Theo định lý bắt tay:

\[
2m=nr.
\]

Do đó:

\[
\boxed{m=\frac{nr}{2}.}
\]

Hệ quả cần thiết:

\[
\boxed{nr\text{ phải chẵn}.}
\]

Ví dụ:

- Không có đồ thị đơn 3-chính quy trên 5 đỉnh vì \(5\cdot3=15\) lẻ.
- Một đồ thị 3-chính quy trên 8 đỉnh phải có \(8\cdot3/2=12\) cạnh.

Nếu r lẻ, n bắt buộc chẵn. Nếu r chẵn, điều kiện chẵn lẻ không buộc n phải chẵn.

### 3.3. Số cạnh phù hợp chưa chứng minh chính quy

Từ \(m=nr/2\), ta chỉ suy ra bậc trung bình bằng r, không suy ra từng bậc đều bằng r.

Ví dụ, một tam giác A–B–C thêm cạnh C–D có 4 đỉnh và 4 cạnh. Bậc các đỉnh là:

\[
2,2,3,1.
\]

Bậc trung bình bằng 2, nhưng đồ thị không 2-chính quy.

Khi kiểm tra tính chính quy, phải so sánh bậc của mọi đỉnh, không chỉ kiểm tra tổng số cạnh.

### 3.4. Những bậc đặc biệt

- 0-chính quy: đồ thị không có cạnh.
- 1-chính quy: các đỉnh được ghép thành những cặp rời nhau.
- 2-chính quy: mỗi thành phần liên thông là một chu trình.
- \((n-1)\)-chính quy: chính là \(K_n\).

Với trường hợp 2-chính quy hữu hạn, bắt đầu đi từ một đỉnh và tiếp tục theo cạnh chưa dùng để đi tiếp sẽ gặp lại một đỉnh, tạo chu trình. Mỗi đỉnh trên chu trình đã có đủ hai cạnh kề, nên không thể có thêm đỉnh bên ngoài nối vào cùng thành phần. Vì vậy, thành phần đó chính là một chu trình.

Một đồ thị 2-chính quy liên thông là một chu trình, nhưng đồ thị 2-chính quy nói chung có thể là hợp rời của nhiều chu trình.

## 4. Khi nào tồn tại một đồ thị r-chính quy?

Với \(n\ge1\) và r nguyên, điều kiện:

\[
0\le r\le n-1,
\qquad nr\text{ chẵn}
\]

không chỉ cần mà còn đủ để tồn tại một đồ thị đơn r-chính quy. Có thể thấy điều này bằng cách đặt các đỉnh quanh một vòng tròn và đánh số modulo n.

### 4.1. Khi r chẵn

Nối mỗi đỉnh i với các đỉnh cách nó:

\[
1,2,\ldots,r/2
\]

bước theo cả hai chiều quanh vòng.

Mỗi đỉnh nhận đúng r hàng xóm. Điều kiện \(r\le n-1\) bảo đảm không tự nối và không đếm một hàng xóm hai lần.

Với \(r=0\), không thêm cạnh nào.

### 4.2. Khi r lẻ

Điều kiện nr chẵn buộc n chẵn. Trước hết nối mỗi đỉnh với các đỉnh cách nó từ 1 đến \((r-1)/2\) bước theo hai chiều. Sau đó thêm cạnh nối mỗi đỉnh với đỉnh đối diện, cách \(n/2\) bước.

Các cạnh vòng đóng góp \(r-1\) hàng xóm và cạnh đối diện đóng góp thêm 1, cho tổng bậc r.

Cách dựng này chứng minh sự tồn tại. Nó không nói đồ thị r-chính quy là duy nhất hoặc mọi đồ thị r-chính quy đều có cùng hình dạng.

## 5. Đồ thị không có cạnh

Đồ thị không có cạnh trên n đỉnh có:

\[
E=\varnothing,
\qquad m=0.
\]

Với \(n\ge1\), mọi đỉnh đều bậc 0, nên đây là đồ thị 0-chính quy. Có thể ký hiệu nó là \(\overline{K_n}\), tức đồ thị bù của đồ thị đầy đủ.

Một đồ thị không có cạnh vẫn có thể có nhiều đỉnh. Nó khác đồ thị không có đỉnh.

Họ này là trường hợp biên quan trọng khi kiểm tra công thức, vì nó đạt bậc nhỏ nhất và số cạnh nhỏ nhất trên tập đỉnh cố định.

## 6. Đường Pn

Bài này dùng \(P_n\) để chỉ đồ thị đường có **n đỉnh**. Với \(n\ge1\):

\[
V=\{v_1,v_2,\ldots,v_n\},
\]

\[
E=\{v_iv_{i+1}:1\le i<n\}.
\]

Ví dụ \(P_5\):

```mermaid
graph LR
    A --- B --- C --- D --- E
```

Các tính chất:

\[
|V(P_n)|=n,
\qquad
|E(P_n)|=n-1.
\]

Với \(n\ge2\):

- Hai đỉnh đầu mút có bậc 1.
- Các đỉnh ở giữa, nếu có, có bậc 2.

Do đó:

- \(P_1\) là một đỉnh bậc 0.
- \(P_2=K_2\), là 1-chính quy.
- \(P_n\) với \(n\ge3\) không chính quy.

Một số tài liệu đặt chỉ số của P theo số cạnh. Vì vậy, cần kiểm tra quy ước trước khi dùng công thức n hay n−1.

## 7. Chu trình Cn

Với \(n\ge3\), đồ thị chu trình \(C_n\) gồm một đường qua n đỉnh rồi nối đỉnh cuối về đỉnh đầu:

\[
E=\{v_iv_{i+1}:1\le i<n\}\cup\{v_nv_1\}.
\]

Ví dụ \(C_5\):

```mermaid
graph LR
    A --- B
    B --- C
    C --- D
    D --- E
    E --- A
```

Các tính chất:

\[
|V(C_n)|=n,
\qquad
|E(C_n)|=n,
\]

và mọi đỉnh có bậc 2. Vậy \(C_n\) là 2-chính quy và liên thông.

Chỉ với n = 3, chu trình mới đồng thời là đồ thị đầy đủ:

\[
C_3=K_3.
\]

Với \(n\ge4\), mỗi đỉnh chỉ kề hai hàng xóm trên vòng, không kề mọi đỉnh khác.

## 8. Đồ thị hai phía đầy đủ

### 8.1. Định nghĩa

Đồ thị hai phía có tập đỉnh chia thành hai phía rời nhau L và R, sao cho mỗi cạnh nối một đỉnh ở L với một đỉnh ở R. Không có cạnh bên trong cùng một phía.

Đồ thị hai phía đầy đủ \(K_{p,q}\), với \(p,q\ge1\), có:

\[
|L|=p,\qquad |R|=q,
\]

và có **mọi cạnh nối chéo** giữa hai phía.

Ví dụ \(K_{2,3}\):

```mermaid
graph LR
    A --- X
    A --- Y
    A --- Z
    B --- X
    B --- Y
    B --- Z
```

Không có cạnh A–B và không có cạnh giữa X, Y, Z.

### 8.2. Số đỉnh, cạnh và bậc

\[
\boxed{|V(K_{p,q})|=p+q,}
\]

\[
\boxed{|E(K_{p,q})|=pq.}
\]

Mỗi đỉnh bên L có bậc q; mỗi đỉnh bên R có bậc p. Vì hai phía đều không rỗng:

\[
\boxed{K_{p,q}\text{ chính quy}\Longleftrightarrow p=q.}
\]

Ví dụ, \(K_{3,3}\) là 3-chính quy với 6 đỉnh, 9 cạnh. Nó không phải \(K_6\), vì không có cạnh trong cùng một phía.

“Đầy đủ” trong “hai phía đầy đủ” chỉ áp dụng cho những cặp nối chéo được mô hình hai phía cho phép. Nó không có nghĩa mọi cặp đỉnh trong toàn đồ thị đều kề nhau.

### 8.3. Chu trình trong đồ thị hai phía

Đi qua mỗi cạnh sẽ đổi phía. Muốn quay về phía xuất phát, số cạnh của chu trình phải chẵn. Vì vậy, đồ thị hai phía không có chu trình lẻ.

Hệ quả:

- \(C_n\) hai phía khi và chỉ khi n chẵn.
- \(K_n\) với \(n\ge3\) không hai phía vì chứa tam giác.
- Một đường \(P_n\) luôn có thể chia hai phía bằng cách tô màu luân phiên dọc đường.

## 9. Đồ thị sao

Đồ thị sao trên n đỉnh, với \(n\ge2\), là:

\[
K_{1,n-1}.
\]

Nó gồm một tâm nối với \(n-1\) lá; giữa các lá không có cạnh.

```mermaid
graph LR
    O --- A
    O --- B
    O --- C
    O --- D
```

Với n đỉnh:

\[
m=n-1.
\]

Bậc của tâm là \(n-1\), bậc mỗi lá là 1.

- Khi \(n=2\), sao chính là \(K_2\), nên chính quy.
- Khi \(n\ge3\), sao không chính quy vì tâm có bậc khác lá.

Sao có một đỉnh bậc cao nhưng không đầy đủ: các lá vẫn không kề nhau. Có một đỉnh nối với mọi đỉnh khác chưa đủ để toàn đồ thị là \(K_n\).

## 10. Đồ thị bánh xe

Quy ước trong bài: \(W_n\), với \(n\ge4\), có **tổng cộng n đỉnh**. Nó gồm:

- Một chu trình vành \(C_{n-1}\).
- Một đỉnh tâm mới nối với mọi đỉnh trên vành.

Có \(n-1\) cạnh trên vành và \(n-1\) cạnh từ tâm:

\[
\boxed{|E(W_n)|=2(n-1).}
\]

Bậc đỉnh tâm là \(n-1\). Mỗi đỉnh vành có bậc 3: hai hàng xóm trên vòng và một cạnh tới tâm.

Do đó:

- \(W_4=K_4\), là 3-chính quy.
- Với \(n>4\), bánh xe không chính quy vì tâm có bậc lớn hơn 3.

Một số tài liệu dùng chỉ số bánh xe theo số đỉnh trên vành. Khi đối chiếu công thức, phải kiểm tra n có tính đỉnh tâm hay không.

## 11. Siêu lập phương Qd

### 11.1. Định nghĩa bằng chuỗi bit

Với \(d\ge0\), siêu lập phương \(Q_d\) có tập đỉnh là mọi chuỗi bit độ dài d. Hai đỉnh kề nhau khi chúng khác nhau ở đúng một vị trí bit.

Số đỉnh:

\[
\boxed{|V(Q_d)|=2^d.}
\]

Mỗi đỉnh có d cách chọn một bit để lật, tạo đúng d hàng xóm:

\[
\boxed{Q_d\text{ là d-chính quy}.}
\]

Với \(d\ge1\), định lý bắt tay cho:

\[
\boxed{|E(Q_d)|=d2^{d-1}.}
\]

\(Q_0\) có một đỉnh là chuỗi bit rỗng và không có cạnh.

Các trường hợp nhỏ:

- \(Q_1=K_2\).
- \(Q_2\) là một chu trình 4 đỉnh.
- \(Q_3\) là khung của hình lập phương, có 8 đỉnh và 12 cạnh.

### 11.2. Tính hai phía

Chia các chuỗi bit theo tính chẵn lẻ của số bit 1. Mỗi cạnh lật đúng một bit, nên đổi tính chẵn lẻ.

Vì thế \(Q_d\) là đồ thị hai phía.

### 11.3. Khoảng cách giữa hai đỉnh

Gọi h là số vị trí mà hai chuỗi bit khác nhau. Mỗi cạnh chỉ sửa được một vị trí, nên cần ít nhất h bước. Lật lần lượt đúng các bit khác nhau tạo một đường đi có h bước.

Do đó, khoảng cách không trọng số giữa hai đỉnh bằng khoảng cách Hamming h. Điều này cũng cho thấy siêu lập phương liên thông.

Với \(N=2^d\) đỉnh, bậc mỗi đỉnh là \(d=\log_2N\), còn số cạnh là \(N\log_2N/2\). Đây là ví dụ một họ đồ thị có cấu trúc đỉnh theo chuỗi bit và số hàng xóm tăng chậm hơn số đỉnh.

## 12. Các họ đồ thị có thể chồng lấn

Tên họ không tạo thành những ngăn hoàn toàn tách biệt:

\[
P_2=K_2=Q_1,
\]

\[
C_3=K_3,
\]

\[
C_4\cong K_{2,2}\cong Q_2,
\]

\[
W_4=K_4.
\]

Ký hiệu \(\cong\) nói các đồ thị đẳng cấu: có thể đổi tên đỉnh để quan hệ kề trùng nhau.

Một đồ thị có thể vừa chính quy, vừa hai phía, vừa thuộc một họ cụ thể. Chẳng hạn \(Q_3\) vừa 3-chính quy vừa hai phía.

Ngược lại, biết số đỉnh và bậc chung chưa xác định được duy nhất đồ thị. Chu trình \(C_6\) và hợp rời của hai tam giác đều có 6 đỉnh, 6 cạnh và mọi đỉnh bậc 2. Đồ thị thứ nhất liên thông, đồ thị thứ hai không liên thông.

## 13. Đồ thị bù của đồ thị chính quy

Với đồ thị đơn n đỉnh:

\[
\deg_{\overline G}(v)=n-1-\deg_G(v).
\]

Nếu G r-chính quy thì:

\[
\boxed{\overline G\text{ là }(n-1-r)\text{-chính quy}.}
\]

Ví dụ, bù của \(K_n\) là đồ thị 0-chính quy trên cùng tập đỉnh. Bù của \(C_5\) cũng 2-chính quy vì \(5-1-2=2\); thực tế nó là một chu trình 5 đỉnh sau khi sắp lại thứ tự các đỉnh.

Phép bù bảo toàn tính chính quy theo công thức trên, nhưng không nói đồ thị gốc và đồ thị bù luôn liên thông hoặc luôn đẳng cấu.

## 14. Bảng so sánh nhanh

| Họ | Số đỉnh | Số cạnh | Bậc | Điều kiện chính quy |
|---|---:|---:|---|---|
| \(K_n\) | n | \(n(n-1)/2\) | Mọi đỉnh n−1 | Luôn, với n≥1 |
| Không có cạnh | n | 0 | Mọi đỉnh 0 | Luôn, với n≥1 |
| \(P_n\) | n | n−1 | Hai đầu 1, bên trong 2 nếu n≥2 | Chỉ n=1 hoặc n=2 |
| \(C_n\) | n | n | Mọi đỉnh 2 | Luôn, với n≥3 |
| \(K_{p,q}\) | p+q | pq | Phía trái q, phía phải p | Khi p=q |
| Sao \(K_{1,n-1}\) | n | n−1 | Tâm n−1, lá 1 | Khi n=2 |
| \(W_n\) | n | 2(n−1) | Tâm n−1, vành 3 | Khi n=4 |
| \(Q_d\) | \(2^d\) | \(d2^{d-1}\) nếu d≥1 | Mọi đỉnh d | Luôn |

Với \(P_1\), đỉnh duy nhất có bậc 0. Với \(Q_0\), số cạnh bằng 0. Những trường hợp biên này được đọc riêng thay vì áp dụng mô tả có đầu mút hoặc vành không tồn tại.

## 15. Kiểm tra chính quy trong Java

Giả sử đồ thị được biểu diễn bằng một ma trận kề vuông, đối xứng, không có khuyên và có ít nhất một đỉnh. Bậc của một đỉnh bằng số giá trị `true` trong hàng tương ứng.

```java
public final class RegularGraphCheck {
    // Trả về bậc chung nếu chính quy; trả về -1 nếu không chính quy.
    public static int regularDegree(boolean[][] adjacent) {
        int n = adjacent.length;
        if (n == 0) {
            throw new IllegalArgumentException("Can it nhat mot dinh");
        }

        int expected = degree(adjacent[0]);
        for (int vertex = 1; vertex < n; vertex++) {
            if (degree(adjacent[vertex]) != expected) {
                return -1;
            }
        }
        return expected;
    }

    private static int degree(boolean[] row) {
        int result = 0;
        for (boolean present : row) {
            if (present) {
                result++;
            }
        }
        return result;
    }
}
```

Với ma trận đầu vào hợp lệ, thuật toán duyệt tối đa \(n^2\) ô, nên dùng \(O(n^2)\) thời gian và \(O(1)\) bộ nhớ phụ.

Nếu dùng danh sách kề của đồ thị đơn, bậc là độ dài danh sách kề và có thể so sánh các độ dài. Tuy nhiên, nếu danh sách chứa mục trùng hoặc không lưu nhất quán hai chiều của cạnh vô hướng, độ dài đó chưa chắc phản ánh đúng đồ thị được mô tả.

Kiểm tra chính quy không tự kiểm tra liên thông, hai phía hay đầy đủ. Với n đỉnh, chỉ khi bậc chung bằng n−1 mới kết luận đầy đủ trong mô hình đơn vô hướng.

## 16. Ý nghĩa khi mô hình hóa hệ thống

Một mạng kết nối trực tiếp mọi cặp tương ứng với \(K_n\), nên cần số liên kết cỡ \(n^2\). Một mạng vòng tương ứng với \(C_n\) chỉ có n cạnh, và một mạng sao có n−1 cạnh. Các họ này có cấu trúc kết nối khác nhau dù cùng số đỉnh.

Tính chính quy mô tả số liên kết ở mỗi đỉnh được cân bằng. Nó không tự bảo đảm các đỉnh có cùng dung lượng, cùng tải công việc hoặc cùng vai trò trong toàn bộ mạng.

Một đồ thị hai phía có thể mô tả quan hệ giữa công việc và người thực hiện. Nó chỉ là **hai phía đầy đủ** nếu mọi công việc đều nối với mọi người; nếu có hạn chế đủ điều kiện, một số cạnh sẽ bị thiếu.

Siêu lập phương có thể mô tả trạng thái nhị phân và các bước chuyển lật đúng một bit. Trong mô hình đó, đường đi và khoảng cách Hamming có ý nghĩa trực tiếp từ quy tắc chuyển trạng thái.

## 17. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách sửa |
|---|---|
| Chính quy nghĩa là đầy đủ | Chính quy chỉ yêu cầu mọi bậc bằng nhau |
| Có một đỉnh nối với mọi đỉnh khác thì đồ thị đầy đủ | Phải kiểm tra mọi cặp đỉnh; đồ thị sao là phản ví dụ |
| Có đúng nr/2 cạnh thì chắc r-chính quy | Công thức chỉ xác định bậc trung bình nếu chưa biết mọi bậc |
| Mọi đồ thị chính quy đều liên thông | Hợp rời các chu trình là phản ví dụ ở bậc 2 |
| Hai phía đầy đủ nghĩa là đầy đủ trên mọi đỉnh | Chỉ mọi cặp nối chéo đều có cạnh |
| Dùng chỉ số họ mà không kiểm tra quy ước | P có thể đánh theo số đỉnh hoặc cạnh; W có thể tính hoặc không tính tâm |
| Trọng số bằng nhau mới chính quy | Chính quy xét bậc, không xét giá trị trọng số |
| Đồ thị cùng dãy bậc phải đẳng cấu | C6 và hai tam giác có cùng dãy bậc nhưng khác tính liên thông |

## 18. Bài tập tự luyện có lời giải

### Bài 1. Đồ thị đầy đủ

Tính số cạnh và bậc mỗi đỉnh của \(K_7\).

**Lời giải:**

\[
m=\binom72=21,
\qquad\deg(v)=6.
\]

Tổng bậc \(7\cdot6=42=2m\).

### Bài 2. Chẵn lẻ của đồ thị chính quy

Có tồn tại đồ thị đơn 5-chính quy trên 9 đỉnh không?

**Lời giải:** không. Tổng bậc sẽ là \(9\cdot5=45\), lẻ, trái với định lý bắt tay. Một đồ thị 5-chính quy phải có số đỉnh chẵn.

### Bài 3. Hai phía đầy đủ

Với \(K_{3,5}\), tính số đỉnh, số cạnh và các bậc. Đồ thị có chính quy không?

**Lời giải:** có 8 đỉnh và 15 cạnh. Ba đỉnh phía thứ nhất bậc 5; năm đỉnh phía thứ hai bậc 3. Vì 5 khác 3, đồ thị không chính quy.

### Bài 4. Sao và đầy đủ

Một đồ thị sao có 6 đỉnh. Nó có bao nhiêu cạnh? Có phải \(K_6\) không?

**Lời giải:** sao là \(K_{1,5}\), có 5 cạnh, tâm bậc 5 và năm lá bậc 1. Nó không phải \(K_6\), vì các lá không kề nhau; \(K_6\) có 15 cạnh.

### Bài 5. Siêu lập phương

Tính số đỉnh, số cạnh và bậc của \(Q_4\).

**Lời giải:**

\[
|V|=2^4=16,
\qquad |E|=4\cdot2^3=32.
\]

Mỗi đỉnh bậc 4, tương ứng với bốn vị trí bit có thể lật.

### Bài 6. Cùng bậc, khác đồ thị

Hai đồ thị đều có 6 đỉnh và mỗi đỉnh bậc 2. Có thể kết luận cả hai đều là \(C_6\) không?

**Lời giải:** không. Một đồ thị có thể là \(C_6\), đồ thị kia là hai tam giác rời nhau. Muốn kết luận một đồ thị 2-chính quy là một chu trình duy nhất, cần thêm tính liên thông.

### Bài 7. Bù của chính quy

G là đồ thị 4-chính quy trên 10 đỉnh. Đồ thị bù có bậc chung và số cạnh bằng bao nhiêu?

**Lời giải:** bậc chung của đồ thị bù là:

\[
10-1-4=5.
\]

Số cạnh bù là:

\[
\frac{10\cdot5}{2}=25.
\]

Đồ thị gốc có 20 cạnh, tổng hai số là \(45=\binom{10}{2}\).

## 19. Các ý cần ghi nhớ

- \(K_n\) có mọi cặp đỉnh khác nhau kề nhau, n(n−1)/2 cạnh và bậc n−1.
- Đồ thị r-chính quy có mọi bậc bằng r, nên có nr/2 cạnh và nr phải chẵn.
- Chính quy không tự bảo đảm đầy đủ, liên thông hoặc một cấu trúc duy nhất.
- Đường, chu trình, sao, hai phía đầy đủ, bánh xe và siêu lập phương có công thức riêng gắn với quy ước chỉ số.
- \(K_{p,q}\) có pq cạnh và chính quy khi p=q; “đầy đủ” ở đây chỉ áp dụng giữa hai phía.
- \(Q_d\) có 2^d đỉnh, bậc d và d2^(d−1) cạnh khi d≥1.
- Một đồ thị có thể thuộc nhiều họ; hãy dùng định nghĩa và tính chất để nhận diện, thay vì xem các tên gọi là các loại loại trừ nhau.