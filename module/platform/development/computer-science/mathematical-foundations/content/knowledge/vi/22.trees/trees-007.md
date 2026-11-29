# Cây nhị phân, cây m nhánh và các cận số nút

Giới hạn số con của mỗi nút tạo ra các cận về số nút ở một mức, tổng số nút và số lá. Nhưng cận trên không có nghĩa mọi cây đều đạt được nó: một cây nhị phân có thể rất thấp và rộng, hoặc kéo dài gần như một danh sách liên kết.

Bài học xét cây có gốc hữu hạn, không rỗng. Ta đếm chiều cao bằng **số cạnh** trên đường dài nhất từ gốc đến lá, nên cây chỉ có gốc có chiều cao 0. Giữ rõ quy ước này giúp tránh sai lệch một đơn vị trong các công thức.

## 1. Cây nhị phân và cây m nhánh

Một **cây m nhánh** có mỗi nút nhiều nhất \(m\) con. Trong phần chính, lấy \(m\ge2\). Cây nhị phân là trường hợp \(m=2\).

Trong cây nhị phân có thứ tự, hai vị trí con được phân biệt là **trái** và **phải**. Một nút chỉ có một con có thể chỉ có con trái hoặc chỉ có con phải; đó là hai cấu trúc khác nhau nếu vị trí có ý nghĩa.

Tương tự, có thể xét cây m nhánh có thứ tự với các vị trí con \(1,2,\ldots,m\). Những khái niệm “lấp từ trái sang phải” dưới đây giả định đã có thứ tự vị trí con này.

### Số con khác với bậc vô hướng

Giới hạn \(m\) nói về số con, không phải bậc của mọi nút trong đồ thị vô hướng nền.

- Gốc có bậc bằng số con, nên nhiều nhất \(m\).
- Nút khác gốc còn có một cạnh lên cha, nên bậc có thể đến \(m+1\).

Một cây nhị phân có nút không phải gốc bậc 3 vẫn hoàn toàn hợp lệ: một cha và hai con.

## 2. Phân biệt full, perfect và complete

Các cách dịch tiếng Việt không hoàn toàn thống nhất giữa tài liệu. Trong bài này, dùng điều kiện cấu trúc kèm tên tiếng Anh:

| Loại | Điều kiện |
|---|---|
| Cây m nhánh tổng quát | Mỗi nút có từ 0 đến \(m\) con |
| Đủ nhánh, **full/proper** | Mỗi nút trong có đúng \(m\) con; nút khác là lá |
| Hoàn hảo, **perfect** | Đủ nhánh và mọi lá ở cùng một độ sâu |
| Hoàn chỉnh, **complete** | Mọi mức trước mức cuối đều đầy; mức cuối được lấp từ trái sang phải |

Một cây hoàn hảo là cả full lẫn complete. Các chiều ngược lại không đúng trong trường hợp tổng quát.

### Full không bắt buộc các lá cùng mức

Xét cây nhị phân có A là gốc, B là con trái, C là con phải, và C có hai con D, E:

```mermaid
graph TD
    A((A)) --> B((B))
    A --> C((C))
    C --> D((D))
    C --> E((E))
```

Mọi nút trong đều có hai con, nên cây full. Nhưng B là lá độ sâu 1, D và E là lá độ sâu 2, nên cây không perfect. Nó cũng không complete theo thứ tự trái–phải đã nêu, vì các vị trí mức cuối dưới B còn trống trong khi dưới C đã có nút.

Ngược lại, cây chỉ có gốc và một con trái là complete nhưng không full: gốc có đúng một con.

Những tính chất này cần được kiểm tra từ định nghĩa, không suy ra chỉ từ tên gọi “đầy đủ” trong một tài liệu khác.

## 3. Cận số nút ở từng mức

Gọi \(N_d\) là số nút ở độ sâu \(d\), với gốc ở mức \(d=0\). Vì chỉ có một gốc:

\[
N_0=1.
\]

Mỗi nút mức \(d\) có nhiều nhất \(m\) con, nên

\[
N_{d+1}\le mN_d.
\]

Quy nạp cho:

\[
\boxed{N_d\le m^d}.
\]

Trong cây nhị phân, các mức có nhiều nhất \(1,2,4,8,\ldots\) nút. Trong cây ba nhánh, cận là \(1,3,9,27,\ldots\).

Đẳng thức ở tất cả mức từ 0 đến \(h\) xảy ra trong cây perfect chiều cao \(h\). Chỉ biết cây full chưa bảo đảm mọi mức đều đạt cận, vì có thể có lá xuất hiện sớm.

## 4. Cận tổng số nút theo chiều cao

Giả sử cây có chiều cao \(h\ge0\) và tổng số nút là \(n\). Các mức chạy từ 0 đến \(h\), nên

\[
n=\sum_{d=0}^{h}N_d
\le\sum_{d=0}^{h}m^d.
\]

Với \(m\ge2\), tổng cấp số nhân cho:

\[
\boxed{n\le\frac{m^{h+1}-1}{m-1}}.
\]

Một đường từ gốc đến lá ở độ sâu \(h\) chứa \(h+1\) nút khác nhau, nên đồng thời:

\[
\boxed{h+1\le n\le\frac{m^{h+1}-1}{m-1}}.
\]

Cận dưới đạt được bởi một chuỗi: mỗi nút trong chỉ có một con. Cận trên đạt được bởi cây perfect.

### Trường hợp nhị phân

\[
\boxed{h+1\le n\le2^{h+1}-1}.
\]

Ví dụ, chiều cao 3 cho số nút từ 4 đến tối đa 15. Không được kết luận mọi cây nhị phân chiều cao 3 đều có 15 nút.

| Chiều cao \(h\) | Tối đa nút, \(m=2\) | Tối đa nút, \(m=3\) |
|---:|---:|---:|
| 0 | 1 | 1 |
| 1 | 3 | 4 |
| 2 | 7 | 13 |
| 3 | 15 | 40 |

Nếu tài liệu đếm chiều cao bằng số mức \(H=h+1\), công thức tương ứng là \(n\le(m^H-1)/(m-1)\). Hai công thức dùng quy ước khác nhau nhưng cùng mô tả một cận.

## 5. Suy cận chiều cao từ số nút

Từ

\[
n\le\frac{m^{h+1}-1}{m-1},
\]

ta có

\[
(m-1)n+1\le m^{h+1}.
\]

Do đó:

\[
\boxed{
h\ge\left\lceil\log_m\bigl((m-1)n+1\bigr)\right\rceil-1
}.
\]

Kết hợp cận từ một đường đi:

\[
\boxed{
\left\lceil\log_m\bigl((m-1)n+1\bigr)\right\rceil-1
\le h\le n-1
}.
\]

Với cây nhị phân:

\[
h\ge\lceil\log_2(n+1)\rceil-1.
\]

Ví dụ, 8 nút không thể nằm trong cây nhị phân chiều cao 2 vì chiều cao đó chứa tối đa 7 nút. Chiều cao tối thiểu là 3. Nhưng cây 8 nút cũng có thể là một chuỗi chiều cao 7.

Đây là khác biệt quan trọng đối với thuật toán: chỉ điều kiện “nhị phân” không cho bảo đảm chiều cao \(O(\log n)\). Một thao tác đi từ gốc xuống có thể mất thời gian tuyến tính theo số nút trong trường hợp cây lệch.

## 6. Cận số lá theo chiều cao

Gọi \(L\) là số lá. Với cây m nhánh chiều cao \(h\):

\[
\boxed{L\le m^h}.
\]

Không thể chỉ chứng minh bằng cách nói “mọi lá nằm ở mức cuối”, vì điều đó sai với cây tổng quát. Các lá có thể ở những độ sâu khác nhau.

Một chứng minh là kéo dài mỗi lá nông bằng một chuỗi đến độ sâu \(h\). Cách mở rộng này không vượt giới hạn \(m\) con, và mỗi lá ban đầu xác định một nút riêng ở mức \(h\) của cây mở rộng. Mức ấy có nhiều nhất \(m^h\) nút, nên số lá ban đầu không vượt \(m^h\).

Cây perfect đạt đẳng thức. Trong cây nhị phân chiều cao 3, có nhiều nhất 8 lá.

Suy ra một cận chiều cao khác:

\[
\boxed{h\ge\lceil\log_m L\rceil}.
\]

Đây chỉ là cận dưới. Một cây chuỗi có duy nhất một lá nhưng có thể có chiều cao tùy lớn.

## 7. Nút trong, lá và phép đếm cạnh

Gọi \(I\) là số nút trong, \(L\) là số lá. Ta có

\[
n=I+L.
\]

Cây không rỗng có \(n-1\) cạnh. Mỗi cạnh được đếm đúng một lần khi tính là liên kết từ cha đến con, nên

\[
n-1=\sum_{v\in V}\text{số con của }v.
\]

Chỉ nút trong đóng góp và mỗi nút có nhiều nhất \(m\) con:

\[
n-1\le mI.
\]

Do đó:

\[
\boxed{L\le(m-1)I+1}.
\]

Nếu muốn viết chỉ theo \(n\):

\[
I\ge\left\lceil\frac{n-1}{m}\right\rceil,
\qquad
L\le n-\left\lceil\frac{n-1}{m}\right\rceil.
\]

### Cây full đạt đẳng thức

Nếu mọi nút trong có đúng \(m\) con:

\[
n-1=mI.
\]

Vì vậy:

\[
\boxed{n=mI+1},
\qquad
\boxed{L=(m-1)I+1}.
\]

Ngược lại, trong một cây có nhiều nhất \(m\) con mỗi nút, nếu tổng số con bằng \(mI\), mọi nút trong phải có đúng \(m\) con. Không có nút nào thiếu nhánh để làm tổng nhỏ đi.

Một điều kiện cần của cây full là

\[
n\equiv1\pmod m.
\]

Ví dụ, cây full ba nhánh có 4 nút trong thì có \(n=3\cdot4+1=13\) nút và \(L=2\cdot4+1=9\) lá. Một cây full ba nhánh không thể có tổng 14 nút.

## 8. Công thức đặc biệt của cây nhị phân

Gọi \(n_0,n_1,n_2\) lần lượt là số nút có 0, 1, 2 con. Khi đó:

\[
n=n_0+n_1+n_2,
\]

\[
n-1=n_1+2n_2.
\]

Lấy hai đẳng thức trừ nhau:

\[
\boxed{n_0=n_2+1}.
\]

Công thức này đúng cho mọi cây nhị phân không rỗng, kể cả có nút một con. Số nút một con không xuất hiện trong kết quả.

Nếu cây full nhị phân thì \(n_1=0\), nên:

\[
\boxed{L=I+1},
\qquad
\boxed{n=2I+1=2L-1}.
\]

Vì thế, tổng số nút của cây full nhị phân luôn lẻ. Tuy nhiên, có số nút lẻ chưa đủ để kết luận cây full.

Ví dụ, chuỗi 5 nút có một lá và bốn nút một con. Nó có tổng lẻ nhưng không full. Công thức tổng quát \(n_0=n_2+1\) vẫn đúng: \(1=0+1\).

## 9. Cây perfect và complete cho các cận chặt hơn

### 9.1. Cây perfect chiều cao h

Mọi mức đều đầy:

\[
\boxed{n=\frac{m^{h+1}-1}{m-1}},
\qquad
\boxed{L=m^h},
\]

\[
\boxed{I=\frac{m^h-1}{m-1}}.
\]

Với \(h=0\), ta có một nút, một lá và không có nút trong; các công thức vẫn đúng.

### 9.2. Cây complete chiều cao h

Các mức từ 0 đến \(h-1\) đầy, còn mức cuối có ít nhất một nút. Vì vậy:

\[
\boxed{
\frac{m^h-1}{m-1}+1
\le n\le
\frac{m^{h+1}-1}{m-1}
}.
\]

Cận này cũng đúng khi \(h=0\), lúc đó cả hai vế đều là 1.

Với cây complete nhị phân:

\[
2^h\le n\le2^{h+1}-1,
\]

nên

\[
\boxed{h=\lfloor\log_2n\rfloor}.
\]

Tính complete vì thế cho một bảo đảm về chiều cao. Một cây bất kỳ có cùng chiều cao tối thiểu chưa chắc complete, vì các vị trí mức cuối có thể không được lấp từ trái sang phải.

### 9.3. Full vẫn có thể cao tuyến tính

Trong cây full m nhánh chiều cao \(h\), một đường dài nhất chứa \(h\) nút trong, nên \(I\ge h\). Từ \(n=mI+1\):

\[
\boxed{n\ge mh+1},
\qquad h\le I=\frac{n-1}{m}.
\]

Cận dưới \(mh+1\) đạt được bằng cách cho mỗi nút trên một chuỗi trong có một con tiếp tục chuỗi và \(m-1\) con bên là lá; nút trong cuối có \(m\) lá.

Ví dụ, cây full ba nhánh với 4 nút trong luôn có 13 nút và 9 lá. Nó có thể perfect chiều cao 2, nhưng cũng có thể tạo dạng chuỗi trong chiều cao 4. Các số đếm \(n,I,L\) không tự xác định hình dạng hoặc chiều cao.

## 10. Vị trí con rỗng trong biểu diễn có thứ tự

Nếu mỗi nút nhị phân có hai ô tham chiếu trái, phải, cây \(n\) nút có tổng cộng \(2n\) ô. Có đúng \(n-1\) ô trỏ đến một nút con thật, tương ứng với các cạnh của cây.

Vì vậy, số ô rỗng là

\[
\boxed{2n-(n-1)=n+1}.
\]

Với cây m nhánh lưu đủ \(m\) vị trí con tại mỗi nút, công thức tương ứng là

\[
\boxed{mn-(n-1)=(m-1)n+1}.
\]

Đây là số **vị trí con rỗng**, không phải số lá của cây ban đầu. Một lá nhị phân có hai vị trí rỗng; nút một con có một vị trí rỗng.

Ví dụ, chuỗi nhị phân 3 nút chỉ có một lá, nhưng có \(3+1=4\) ô con rỗng. Những phép đếm này phục vụ các cách biểu diễn khác nhau.

## 11. Tính cận bằng số nguyên lớn trong Java

Có thể tính số nút tối đa bằng cách cộng lần lượt dung lượng các mức. Cách này tránh dùng số thực cho lũy thừa hoặc logarit và không cần chia cho \(m-1\), nên cũng xử lý được trường hợp \(m=1\).

```java
import java.math.BigInteger;

public class TreeBounds {
    public static BigInteger maxNodes(int branching, int height) {
        if (branching < 1 || height < 0) {
            throw new IllegalArgumentException("Require branching >= 1 and height >= 0");
        }

        BigInteger m = BigInteger.valueOf(branching);
        BigInteger atLevel = BigInteger.ONE;
        BigInteger total = BigInteger.ONE; // Gốc ở độ sâu 0.
        for (int level = 0; level < height; level++) {
            atLevel = atLevel.multiply(m);
            total = total.add(atLevel);
        }
        return total;
    }

    public static BigInteger maxLeaves(int branching, int height) {
        if (branching < 1 || height < 0) {
            throw new IllegalArgumentException("Require branching >= 1 and height >= 0");
        }
        return BigInteger.valueOf(branching).pow(height);
    }

    public static void main(String[] args) {
        System.out.println(maxNodes(2, 3));  // 15
        System.out.println(maxLeaves(2, 3)); // 8
        System.out.println(maxNodes(3, 2));  // 13
        System.out.println(maxLeaves(3, 2)); // 9
        System.out.println(maxNodes(1, 4));  // 5
    }
}
```

Hàm `maxNodes` dùng \(O(h)\) phép nhân và cộng số nguyên lớn. Chi phí theo bit phụ thuộc độ dài các số, không chỉ số vòng lặp. `BigInteger` lưu cận chính xác khi kết quả vượt các kiểu số nguyên cố định.

Với \(m=1\), mọi cây không rỗng có nhiều nhất một con mỗi nút là một chuỗi: \(n=h+1\), \(L=1\). Không dùng công thức chia cho \(m-1\) hoặc logarit cơ số \(m\) trong trường hợp này.

## 12. Ý nghĩa đối với cấu trúc dữ liệu và phân tích thuật toán

Một thao tác chỉ đi theo một nhánh từ gốc đến lá thường có số bước phụ thuộc vào chiều cao \(h\). Những cận vừa chứng minh giúp diễn giải mức chi phí đó:

- Với cây có chiều cao được giữ ở mức \(O(\log n)\), đường đi từ gốc có độ dài logarithmic.
- Với cây lệch thành chuỗi, \(h=n-1\), đường đi có thể dài tuyến tính.
- Với thuật toán thăm mọi nút, tổng số nút \(n\) mới là đại lượng trực tiếp; cây thấp không làm mất nhu cầu thăm đủ \(n\) nút.

Điều kiện cây nhị phân chỉ giới hạn số con. Nó không tự đặt thứ tự khóa như cây tìm kiếm nhị phân, và cũng không tự bảo đảm cân bằng. Đó là những ràng buộc bổ sung cần được định nghĩa và duy trì riêng.

Từ “cân bằng” cũng có nhiều định nghĩa theo từng cấu trúc dữ liệu. Không nên đồng nhất nó với full, perfect hoặc complete chỉ dựa vào cách gọi.

## 13. Những lỗi thường gặp

| Lỗi | Điều kiện hoặc công thức đúng |
|---|---|
| Mọi nút của cây nhị phân có bậc vô hướng tối đa 2 | Nút không phải gốc có thể có bậc 3 |
| Số nút ở mức d luôn bằng \(m^d\) | Chỉ có cận trên; đẳng thức cần mức đó được lấp đầy |
| Cây cao h luôn có số nút cực đại | Có thể chỉ là chuỗi \(h+1\) nút |
| Mọi lá đều ở mức cuối | Chỉ là điều kiện của những dạng cây đặc biệt như perfect |
| Full đồng nghĩa với perfect hoặc complete | Full chỉ yêu cầu mỗi nút trong đủ \(m\) con |
| Cây nhị phân luôn có \(L=I+1\) | Công thức này cần full; tổng quát là \(n_0=n_2+1\) |
| Số nút lẻ chứng minh cây full nhị phân | Đây chỉ là điều kiện cần |
| Số lá bằng số ô con rỗng | Hai phép đếm khác nhau |
| Dùng công thức chiều cao theo số mức cho chiều cao theo cạnh | Đổi \(H=h+1\) trước khi áp dụng |
| Chỉ biết nhị phân rồi kết luận thời gian tìm kiếm logarithmic | Cần thêm bảo đảm về chiều cao và ý nghĩa thao tác |

## 14. Bài tập tự luyện có lời giải

### Bài 1. Cận theo chiều cao

Một cây nhị phân có chiều cao 4, đo bằng cạnh. Nó có ít nhất và nhiều nhất bao nhiêu nút?

**Lời giải:** cận dưới là \(h+1=5\), cận trên là \(2^{h+1}-1=31\). Nếu thêm điều kiện full, cận dưới tăng thành \(2h+1=9\).

### Bài 2. Tối thiểu chiều cao

Một cây ba nhánh có 14 nút có thể có chiều cao 2 không?

**Lời giải:** không. Chiều cao 2 chứa tối đa \(1+3+9=13\) nút. Vì vậy, chiều cao ít nhất là 3.

### Bài 3. Đếm trong cây full

Cây full nhị phân có 8 nút trong. Tìm số lá và tổng số nút.

**Lời giải:** \(L=I+1=9\), \(n=2I+1=17\). Chưa có đủ thông tin để kết luận cây perfect.

### Bài 4. Có nút một con

Một cây nhị phân có 6 nút hai con và 4 nút một con. Có bao nhiêu lá và tổng cộng bao nhiêu nút?

**Lời giải:** \(n_0=n_2+1=7\), nên tổng là \(7+4+6=17\). Đếm cạnh cho \(4+2\cdot6=16=n-1\), khớp nhau.

### Bài 5. Full ba nhánh

Một cây full ba nhánh có 7 lá. Tìm số nút trong và tổng số nút.

**Lời giải:** \(7=(3-1)I+1\), nên \(I=3\). Tổng là \(n=3\cdot3+1=10\).

### Bài 6. Complete nhị phân

Cây complete nhị phân có 10 nút. Chiều cao bằng bao nhiêu? Cây có bắt buộc full không?

**Lời giải:** \(2^3\le10<2^4\), nên chiều cao bằng 3. Nó không full: một cây full nhị phân phải có tổng số nút lẻ, trong khi 10 là số chẵn.

### Bài 7. Ô tham chiếu rỗng

Một cây nhị phân không rỗng có 10 nút, lưu hai ô con tại mỗi nút. Có bao nhiêu ô rỗng?

**Lời giải:** tổng 20 ô, có 9 ô trỏ đến nút con thật theo 9 cạnh. Còn \(20-9=11=n+1\) ô rỗng. Không thể suy số lá chỉ từ kết quả này nếu chưa biết cấu trúc số con.

Các cận số nút đến từ hai phép đếm cơ bản: số con có thể sinh ra ở mỗi mức và tổng số liên kết cha–con bằng \(n-1\). Kết hợp chúng với định nghĩa full, perfect, complete và quy ước chiều cao cho phép đánh giá cấu trúc cây và chi phí thuật toán bằng lập luận chính xác.
