# Xây dựng truy hồi từ cấu trúc của đối tượng tổ hợp

Một hệ thức truy hồi đếm đối tượng lớn bằng số lượng các đối tượng nhỏ hơn. Để lập được truy hồi đúng, cần chỉ ra đối tượng lớn được tháo thành những phần nào, các trường hợp có trùng nhau không và từ những phần nhỏ có khôi phục được duy nhất đối tượng ban đầu không.

Trong khoa học máy tính, bước này nối mô hình toán học với thuật toán đệ quy và quy hoạch động. Chọn đúng trạng thái giúp mô tả đầy đủ các ràng buộc; chứng minh phép tháo và dựng giúp bảo đảm thuật toán không đếm thiếu hoặc đếm lặp.

## 1. Hệ thức truy hồi cần những thành phần nào?

Gọi \(\mathcal A_n\) là tập các đối tượng kích thước \(n\), và

\[
a_n=\lvert\mathcal A_n\rvert.
\]

Một mô tả truy hồi hoàn chỉnh cần có:

- **Ý nghĩa trạng thái:** \(a_n\) đếm chính xác loại đối tượng nào.
- **Điều kiện đầu:** các kích thước nhỏ nhất được đếm trực tiếp.
- **Quy tắc chuyển:** cách biểu diễn \(a_n\) qua các trạng thái đã biết.
- **Miền áp dụng:** từ kích thước nào công thức bắt đầu đúng.
- **Thứ tự giảm:** vì sao quá trình quy về bài toán nhỏ hơn sẽ đến được điều kiện đầu.

Ví dụ, nói “dãy thỏa \(a_n=a_{n-1}+a_{n-2}\)” chưa xác định một bài toán đếm. Dãy với \(a_0=1,a_1=1\) và dãy với \(a_0=1,a_1=2\) khác nhau dù có cùng dạng truy hồi.

Các trường hợp bất khả thi cũng là một phần của định nghĩa. Nếu một trạng thái yêu cầu chọn nhiều phần tử hơn số hiện có, giá trị hợp lý là 0. Ngược lại, đối tượng rỗng thường có đúng một cách tạo và cần giá trị 1.

## 2. Hai phép toán đếm đằng sau truy hồi

### 2.1. Chia thành các trường hợp rời nhau tạo phép cộng

Nếu mọi đối tượng trong \(\mathcal A_n\) thuộc đúng một trong các lớp \(\mathcal C_1,\ldots,\mathcal C_t\), thì

\[
a_n=\sum_{i=1}^{t}\lvert\mathcal C_i\rvert.
\]

Hai yêu cầu phải được chứng minh:

1. Các lớp bao phủ mọi đối tượng hợp lệ.
2. Không có đối tượng nằm trong hai lớp khác nhau.

Những tiêu chí thường cho phép chia lớp tốt là ký tự cuối, phần tử đặc biệt, khối chứa phần tử nhỏ nhất, loại viên gạch đầu tiên hoặc vị trí đóng của một cấu trúc mở đầu.

### 2.2. Ghép các lựa chọn độc lập tạo phép nhân

Nếu một đối tượng thuộc một lớp được xác định duy nhất bởi một cặp \((u,v)\), trong đó \(u\in\mathcal B\), \(v\in\mathcal C\), và mọi cặp đều hợp lệ, thì lớp đó có

\[
\lvert\mathcal B\rvert\lvert\mathcal C\rvert
\]

phần tử.

Nếu lựa chọn thứ hai phụ thuộc vào lựa chọn thứ nhất, không được tự động nhân hai tổng số. Khi đó cần bổ sung trạng thái hoặc cộng riêng theo những trường hợp làm cho sự phụ thuộc trở nên rõ ràng.

Một hệ số như \(k\), \(n\) hay \(\binom nr\) cũng phải xuất phát từ một lựa chọn cụ thể. Chẳng hạn, chọn một vị trí được đánh dấu trong \(n\) vị trí giải thích hệ số \(n\); nó không được thêm vào chỉ để khớp vài giá trị đã tính.

## 3. Quy trình tìm truy hồi từ cấu trúc

### Bước 1. Định nghĩa một đối tượng và kích thước của nó

Với chuỗi, kích thước có thể là độ dài. Với ngoặc cân bằng, nên dùng số cặp ngoặc. Với phân hoạch tập hợp, có thể cần cả số phần tử lẫn số khối.

Cần nói rõ thứ tự có quan trọng không và những thành phần nào phân biệt được. Cùng tổng kích thước nhưng đối tượng có thứ tự và không có thứ tự thường dẫn đến truy hồi khác nhau.

### Bước 2. Chọn một đặc điểm để phân loại

Hãy ưu tiên đặc điểm được xác định duy nhất từ đối tượng. “Ký tự cuối là 0 hay 1” là một phân loại rõ ràng. “Chọn một điểm bất kỳ để cắt” thường tạo nhiều cách phân rã của cùng một đối tượng.

### Bước 3. Tháo một thành phần và ghi lại phần còn lại

Xác định phần còn lại thuộc lớp nào, có kích thước bao nhiêu và có cần lưu thông tin biên hay không. Nếu chỉ lưu kích thước làm mất thông tin ảnh hưởng đến cách nối tiếp, trạng thái chưa đủ.

### Bước 4. Viết phép dựng ngược

Từ một đối tượng nhỏ và thông tin lựa chọn đã lưu, hãy khôi phục đối tượng lớn. Cần kiểm tra:

- Kết quả luôn hợp lệ.
- Mọi đối tượng lớn đều được dựng ra.
- Mỗi đối tượng lớn chỉ ứng với một dữ liệu dựng trong trường hợp đang xét.

Đây chính là yêu cầu song ánh giữa đối tượng lớn trong từng lớp và dữ liệu của bài toán nhỏ.

### Bước 5. Đặt điều kiện đầu và kiểm tra tính giảm

Mỗi nhánh phải đi đến trạng thái đơn giản hơn theo một thước đo rõ ràng. Với nhiều tham số, không nhất thiết mọi tham số cùng giảm, nhưng phải có thứ tự tính không tạo vòng phụ thuộc chưa giải quyết.

### Bước 6. Đối chiếu trường hợp nhỏ

Liệt kê vài đối tượng nhỏ để kiểm tra. Nếu kết quả lệch, cần xem lại mô hình hoặc tính duy nhất của phân rã. Một dãy khớp nhiều giá trị đầu vẫn chưa là chứng minh cho truy hồi.

## 4. Ví dụ thứ nhất: chuỗi nhị phân không có hai số 1 liên tiếp

Gọi \(f_n\) là số chuỗi nhị phân độ dài \(n\) không chứa `11`.

Điều kiện đầu:

\[
f_0=1,\qquad f_1=2.
\]

Độ dài 0 có một chuỗi rỗng. Độ dài 1 có hai chuỗi `0`, `1`.

Với \(n\ge2\), chia theo ký tự cuối.

**Kết thúc bằng `0`:** bỏ ký tự `0` cuối được một chuỗi hợp lệ độ dài \(n-1\). Ngược lại, thêm `0` vào cuối bất kỳ chuỗi hợp lệ nào cũng hợp lệ. Có \(f_{n-1}\) chuỗi.

**Kết thúc bằng `1`:** ký tự trước nó bắt buộc là `0`, nên chuỗi kết thúc bằng `01`. Bỏ hai ký tự cuối được chuỗi hợp lệ độ dài \(n-2\). Ngược lại, thêm `01` vào một chuỗi hợp lệ không tạo `11` ở chỗ nối. Có \(f_{n-2}\) chuỗi.

Hai trường hợp rời nhau, nên

\[
\boxed{f_n=f_{n-1}+f_{n-2}},\qquad n\ge2.
\]

| \(n\) | 0 | 1 | 2 | 3 | 4 | 5 |
|---:|---:|---:|---:|---:|---:|---:|
| \(f_n\) | 1 | 2 | 3 | 5 | 8 | 13 |

Với \(n=3\), các chuỗi là

```text
000, 001, 010, 100, 101
```

### Một truy hồi sai có vẻ hợp lý

Không thể viết \(f_n=2f_{n-1}\) chỉ vì có hai ký tự để thêm. Không phải chuỗi nào cũng có hai cách nối tiếp: chuỗi kết thúc bằng `1` không được thêm `1`.

Truy hồi đúng đã xử lý sự phụ thuộc bằng cách loại cả hậu tố `01`, nhờ đó phần còn lại không cần giữ điều kiện biên bổ sung.

## 5. Khi kích thước chưa đủ: bổ sung trạng thái biên

Xét chuỗi nhị phân không chứa mẫu `101`. Biết độ dài của tiền tố chưa đủ để xác định ký tự nào được thêm vào. Ngay cả ký tự cuối cũng chưa đủ: `00` và `10` cùng kết thúc bằng `0`, nhưng thêm `1` chỉ hợp lệ với `00`.

Ta lưu hậu tố dài nhất của chuỗi hiện tại trùng với một tiền tố của mẫu cấm `101`:

- Trạng thái \(A\): hậu tố khớp chỉ là chuỗi rỗng.
- Trạng thái \(B\): hậu tố khớp là `1`.
- Trạng thái \(C\): hậu tố khớp là `10`.

Mọi chuỗi trong các trạng thái đều chưa chứa mẫu cấm. Việc thêm ký tự tạo bảng chuyển:

| Trạng thái hiện tại | Thêm `0` | Thêm `1` |
|---|---|---|
| \(A\) | \(A\) | \(B\) |
| \(B\) | \(C\) | \(B\) |
| \(C\) | \(A\) | Bị cấm |

Gọi \(A_n,B_n,C_n\) là số chuỗi hợp lệ độ dài \(n\) ở từng trạng thái. Chuỗi rỗng ở trạng thái \(A\), nên

\[
(A_0,B_0,C_0)=(1,0,0).
\]

Đọc các cạnh đi vào từng trạng thái:

\[
\boxed{
\begin{aligned}
A_{n+1}&=A_n+C_n,\\
B_{n+1}&=A_n+B_n,\\
C_{n+1}&=B_n.
\end{aligned}
}
\]

Tổng số chuỗi là \(A_n+B_n+C_n\).

| Độ dài \(n\) | \(A_n\) | \(B_n\) | \(C_n\) | Tổng |
|---:|---:|---:|---:|---:|
| 0 | 1 | 0 | 0 | 1 |
| 1 | 1 | 1 | 0 | 2 |
| 2 | 1 | 2 | 1 | 4 |
| 3 | 2 | 3 | 2 | 7 |
| 4 | 4 | 5 | 3 | 12 |

Ở độ dài 3, chỉ một trong 8 chuỗi nhị phân bị loại, là `101`, nên tổng 7 phù hợp với kiểm tra trực tiếp.

Ví dụ này cho thấy cách tìm trạng thái: giữ đúng thông tin của quá khứ ảnh hưởng đến việc mở rộng tương lai. Khi thông tin đó hữu hạn, có thể mô hình hóa bằng một hệ truy hồi trên các trạng thái của ôtômat hữu hạn.

## 6. Nhiều tham số: chọn tập con có kích thước cố định

Gọi \(P(n,k)\) là số tập con có \(k\) phần tử của \(\{1,2,\ldots,n\}\). Chỉ tham số \(n\) không đủ vì số lượng còn phụ thuộc vào \(k\).

Chia theo việc phần tử \(n\) có được chọn hay không:

- Có chọn \(n\): cần chọn thêm \(k-1\) phần tử từ \(n-1\) phần tử trước đó.
- Không chọn \(n\): chọn đủ \(k\) phần tử từ \(n-1\) phần tử trước đó.

Vì vậy:

\[
\boxed{P(n,k)=P(n-1,k-1)+P(n-1,k)},\qquad n\ge1.
\]

Điều kiện đầu và trường hợp bất khả thi:

\[
P(0,0)=1,
\qquad
P(n,k)=0\quad\text{khi }k<0\text{ hoặc }k>n.
\]

Từ đó suy ra \(P(n,0)=P(n,n)=1\). Đây chính là truy hồi Pascal của \(\binom nk\).

Điểm quan trọng là tham số cần thiết phải xuất hiện trong trạng thái. Một bài toán đếm nhóm, số ký tự đã dùng hoặc chi phí hiện tại thường cần thêm tham số tương tự.

## 7. Truy hồi tích chập từ cấu trúc lồng nhau: ngoặc cân bằng

Gọi \(c_n\) là số chuỗi ngoặc cân bằng có \(n\) cặp ngoặc. Một chuỗi cân bằng có tổng số ngoặc mở bằng ngoặc đóng, và trong mọi tiền tố, số ngoặc mở không ít hơn số ngoặc đóng.

Điều kiện đầu:

\[
c_0=1.
\]

Với một chuỗi không rỗng, xét dấu `(` đầu tiên và dấu `)` khớp với nó. Ta có cách tách duy nhất:

```text
( U ) V
```

Trong đó \(U\) và \(V\) đều là chuỗi ngoặc cân bằng. Nếu \(U\) có \(i\) cặp, thì \(V\) có \(n-1-i\) cặp.

Với \(i\) cố định:

- Có \(c_i\) cách chọn \(U\).
- Có \(c_{n-1-i}\) cách chọn \(V\).
- Mọi cặp \((U,V)\) đều ghép thành chuỗi hợp lệ.

Số cách là tích \(c_i c_{n-1-i}\). Giá trị \(i\) chạy từ 0 đến \(n-1\), nên

\[
\boxed{c_n=\sum_{i=0}^{n-1}c_i c_{n-1-i}},\qquad n\ge1.
\]

Đây là truy hồi của các số Catalan. Những giá trị đầu tiên là

\[
1,1,2,5,14,42,\ldots
\]

Với \(n=3\), năm chuỗi là:

```text
((()))
(()())
(())()
()(())
()()()
```

### Vì sao phải dùng dấu đóng khớp với dấu mở đầu?

Một chuỗi có thể được cắt thành hai chuỗi cân bằng ở nhiều vị trí. Nếu cho phép cắt tùy ý, cùng một chuỗi có thể xuất hiện qua nhiều phép phân rã.

Cặp ngoặc khớp với dấu mở đầu được xác định duy nhất: đó là vị trí đầu tiên mà số ngoặc mở và đóng của tiền tố trở lại bằng nhau. Điều này bảo đảm phân rã không đếm lặp.

### Tại sao đối tượng rỗng có giá trị 1?

Nếu đặt \(c_0=0\), công thức cho \(c_1=c_0c_0=0\), sai vì có chuỗi `()`. Chuỗi rỗng đóng vai trò một lựa chọn hợp lệ cho phần bên trong hoặc phần theo sau, nên phải được đếm là một.

Cùng truy hồi còn đếm cây nhị phân đầy đủ có thứ tự trái–phải với \(n\) nút trong: bỏ gốc để được cây con trái và phải. Với \(n=0\), đối tượng cơ sở là một lá. Nếu bỏ phân biệt trái–phải, mô hình đối tượng đã thay đổi và không dùng nguyên truy hồi này.

## 8. Thứ tự có quan trọng không? Ví dụ ghép tổng và đổi tiền

Cho các phần có kích thước 1 và 2, cần tổng kích thước bằng \(n\).

Nếu đối tượng là **dãy có thứ tự** các phần, xét phần đầu là 1 hay 2 cho

\[
a_n=a_{n-1}+a_{n-2},
\qquad a_0=1,
\qquad a_n=0\text{ khi }n<0.
\]

Với tổng 3, có ba dãy:

```text
1 + 1 + 1
1 + 2
2 + 1
```

Nếu đối tượng chỉ là **số lượng đồng tiền mỗi loại**, hai dòng cuối là cùng một cách. Lúc này không thể lấy “đồng tiền cuối” làm tiêu chí duy nhất vì kết quả không chứa thứ tự đồng tiền.

### Trạng thái theo các loại tiền được phép dùng

Cho các mệnh giá nguyên dương phân biệt \(d_1,\ldots,d_j\), mỗi loại có số lượng không giới hạn. Gọi \(W(n,j)\) là số cách tạo tổng \(n\) bằng \(j\) loại đầu tiên, không xét thứ tự đồng tiền.

Chia theo số đồng loại \(d_j\):

- Không dùng đồng loại \(d_j\): có \(W(n,j-1)\) cách.
- Dùng ít nhất một đồng loại \(d_j\): bỏ một đồng đó, còn tổng \(n-d_j\), vẫn được dùng đủ \(j\) loại, có \(W(n-d_j,j)\) cách.

Vì các đồng cùng loại không phân biệt, thao tác bỏ một đồng loại \(d_j\) không cần chọn một danh tính đồng tiền. Ta có

\[
\boxed{W(n,j)=W(n,j-1)+W(n-d_j,j)},\qquad n>0,\quad j\ge1.
\]

Quy ước:

\[
W(0,j)=1,\qquad
W(n,0)=0\text{ khi }n>0,\qquad
W(n,j)=0\text{ khi }n<0.
\]

Một nhánh giảm số loại tiền, nhánh kia giảm tổng vì \(d_j>0\). Tổng \(n+j\) giảm ở các trạng thái không âm được gọi tiếp, nên đây là một quan hệ phụ thuộc có thể tính hữu hạn.

Với mệnh giá 1 và 2, \(W(3,2)=2\), tương ứng với ba đồng 1 hoặc một đồng 1 và một đồng 2.

## 9. Chứng minh truy hồi đúng bằng quy nạp

Sau khi có phép phân rã, có thể tổ chức chứng minh thành quy nạp mạnh theo kích thước.

1. **Cơ sở:** số đếm ở những kích thước nhỏ nhất khớp định nghĩa.
2. **Giả thiết:** các số đếm đã đúng cho mọi trạng thái nhỏ hơn cần sử dụng.
3. **Bước quy nạp:** mọi đối tượng ở trạng thái hiện tại rơi vào đúng một trường hợp; dữ liệu của mỗi trường hợp tương ứng song ánh với những đối tượng nhỏ hơn đã đếm đúng.
4. **Kết luận:** quy tắc cộng và nhân cho chính xác số đối tượng hiện tại.

Với nhiều tham số, thay “kích thước nhỏ hơn” bằng một thứ tự giảm phù hợp. Chẳng hạn, truy hồi đổi tiền giảm \(n+j\), còn truy hồi Pascal giảm \(n\).

Phần chứng minh không chỉ xác nhận một công thức số học. Nó còn giải thích dữ liệu nào phải lưu trong trạng thái và vì sao thứ tự tính của thuật toán là hợp lệ.

## 10. Từ truy hồi đến thuật toán Java

Hai ví dụ sau cho thấy cùng một nguyên tắc chuyển thành hai kiểu tính khác nhau: truy hồi có số hạng cố định và truy hồi cộng theo mọi điểm tách.

```java
import java.math.BigInteger;

public class CombinatorialRecurrences {
    public static BigInteger binaryWithout11(int length) {
        if (length < 0) {
            throw new IllegalArgumentException("length must be nonnegative");
        }
        if (length == 0) {
            return BigInteger.ONE;
        }

        BigInteger previous = BigInteger.ONE;       // f(0)
        BigInteger current = BigInteger.valueOf(2); // f(1)
        for (int built = 1; built < length; built++) {
            BigInteger next = previous.add(current);
            previous = current;
            current = next;
        }
        return current;
    }

    public static BigInteger balancedParentheses(int pairs) {
        if (pairs < 0) {
            throw new IllegalArgumentException("pairs must be nonnegative");
        }

        BigInteger[] count = new BigInteger[Math.addExact(pairs, 1)];
        count[0] = BigInteger.ONE;
        for (int size = 1; size <= pairs; size++) {
            BigInteger total = BigInteger.ZERO;
            for (int inside = 0; inside < size; inside++) {
                int after = size - 1 - inside;
                total = total.add(count[inside].multiply(count[after]));
            }
            count[size] = total;
        }
        return count[pairs];
    }

    public static void main(String[] args) {
        System.out.println(binaryWithout11(0));       // 1
        System.out.println(binaryWithout11(5));       // 13
        System.out.println(balancedParentheses(0));   // 1
        System.out.println(balancedParentheses(3));   // 5
        System.out.println(balancedParentheses(5));   // 42
    }
}
```

### Vì sao dùng quy hoạch động?

Gọi đệ quy trực tiếp thường tính lại cùng một trạng thái nhiều lần. Với \(f_n=f_{n-1}+f_{n-2}\), cả hai nhánh tiếp tục gọi những giá trị chồng lấn như \(f_{n-2}\), \(f_{n-3}\).

Ghi nhớ kết quả hoặc tính từ nhỏ đến lớn giúp mỗi trạng thái được giải một lần. Tuy nhiên, số trạng thái không phải toàn bộ thời gian chạy; còn cần đếm số lựa chọn chuyển ở mỗi trạng thái.

| Bài toán | Số trạng thái cần tính | Công việc chuyển trạng thái |
|---|---:|---|
| Chuỗi không chứa `11` | \(O(n)\) | Một phép cộng mỗi trạng thái |
| Hệ ba trạng thái tránh `101` | \(O(n)\) | Số phép cộng hằng số mỗi độ dài |
| Ngoặc cân bằng \(n\) cặp | \(O(n)\) | \(O(n)\) điểm tách ở một trạng thái lớn |
| Đổi tiền với tổng tối đa \(N\), \(k\) loại | \(O(Nk)\) | Số hạng truy hồi hằng số mỗi trạng thái |

Thuật toán ngoặc cân bằng dùng tổng cộng \(O(n^2)\) phép nhân và cộng số nguyên lớn. Thuật toán chuỗi không chứa `11` dùng \(O(n)\) phép cộng và chỉ giữ hai số đếm gần nhất.

Các kết luận trên đếm số phép toán số nguyên lớn. Chi phí theo bit và bộ nhớ của từng số vẫn tăng theo độ dài kết quả. `BigInteger` giúp lưu chính xác, không làm cho phép cộng và nhân trở thành những thao tác có chi phí hằng số với mọi đầu vào.

## 11. Các lỗi thường gặp khi xây dựng truy hồi

| Lỗi | Dấu hiệu hoặc cách xử lý |
|---|---|
| Chỉ đoán từ vài số đầu | Cần một phân rã có phép dựng ngược |
| Các trường hợp không bao phủ hết | Có đối tượng hợp lệ không thuộc nhánh nào |
| Các trường hợp chồng lấn | Một đối tượng được dựng bằng nhiều nhánh |
| Bỏ thành phần nhưng quên thông tin biên | Các phần còn lại có cùng kích thước nhưng số cách nối khác nhau |
| Nhân các lựa chọn còn phụ thuộc nhau | Một số cặp được nhân vào thực tế không ghép được |
| Đếm cấu trúc không thứ tự như một dãy | Đổi thứ tự thành phần tạo bản sao của cùng kết quả |
| Đặt đối tượng rỗng bằng 0 | Làm mất các cách ghép có một phần rỗng |
| Quên miền áp dụng | Công thức dùng chỉ số âm mà chưa có quy ước |
| Không có thước đo giảm | Có vòng phụ thuộc không dẫn đến điều kiện đầu |
| Đếm số trạng thái rồi kết luận thời gian | Bỏ qua số nhánh chuyển và chi phí số nguyên lớn |

Một câu hỏi hữu ích để tìm đếm lặp là: “Với một đối tượng hoàn chỉnh cụ thể, có thể suy ngược duy nhất nhánh và các phần nhỏ của nó không?” Nếu câu trả lời là không, cần chọn lại tiêu chí phân loại hoặc đưa thêm thông tin vào mô hình.

## 12. Bài tập tự luyện có lời giải

### Bài 1. Lát một dải bằng hai loại viên

Một dải dài \(n\) được lát bởi viên dài 1 và viên dài 2, không chồng lấn và không có khoảng trống. Hãy lập truy hồi.

**Lời giải:** gọi \(t_n\) là số cách lát. Viên đầu dài 1 hoặc 2, phần còn lại có độ dài \(n-1\) hoặc \(n-2\). Vì viên đầu xác định duy nhất trường hợp, ta có

\[
t_n=t_{n-1}+t_{n-2}\quad(n\ge2),
\qquad t_0=1,\quad t_1=1.
\]

Với \(n=3\), ba cách có độ dài viên lần lượt là \((1,1,1)\), \((1,2)\), \((2,1)\).

### Bài 2. Số chữ số 1 cũng được cố định

Gọi \(F(n,k)\) là số chuỗi nhị phân độ dài \(n\), không có `11`, và có đúng \(k\) chữ số 1. Hãy lập truy hồi cho \(n\ge2\).

**Lời giải:** kết thúc bằng `0` cho \(F(n-1,k)\); kết thúc bằng `01` cho \(F(n-2,k-1)\). Do đó:

\[
F(n,k)=F(n-1,k)+F(n-2,k-1).
\]

Điều kiện đầu: \(F(0,0)=1\), \(F(1,0)=F(1,1)=1\); các giá trị \(k\) ngoài phạm vi khả thi bằng 0. Thêm tham số \(k\) là cần thiết để giữ ràng buộc số lượng chữ số 1.

### Bài 3. Tính một giá trị Catalan

Từ \(c_0=1,c_1=1,c_2=2,c_3=5\), hãy tính \(c_4\) bằng truy hồi cấu trúc.

**Lời giải:**

\[
c_4=c_0c_3+c_1c_2+c_2c_1+c_3c_0
=5+2+2+5=14.
\]

### Bài 4. Phát hiện trạng thái chưa đủ

Khi đếm chuỗi tránh `101`, chỉ lưu ký tự cuối có đủ để quyết định cách nối tiếp không?

**Lời giải:** không. Hai tiền tố `00` và `10` có cùng ký tự cuối là `0`. Thêm `1` vào tiền tố đầu tạo `001`, hợp lệ; thêm vào tiền tố sau tạo `101`, bị cấm. Cần thông tin hậu tố dài hơn có liên quan đến mẫu.

### Bài 5. Đếm theo thứ tự hay theo số lượng?

Với mệnh giá 1 và 2, tổng 3 có 3 dãy đồng tiền có thứ tự nhưng chỉ có 2 tổ hợp đồng tiền. Truy hồi xét “đồng tiền cuối” phù hợp với mô hình nào?

**Lời giải:** phù hợp với dãy có thứ tự. Với tổ hợp, một kết quả chứa một đồng 1 và một đồng 2 không có đồng tiền cuối được xác định sẵn; dùng thứ tự để phân rã sẽ tạo hai mô tả cho cùng kết quả. Trạng thái theo tập loại tiền được phép dùng xử lý được mô hình không xét thứ tự.

Kỹ năng xây dựng truy hồi bắt đầu từ cấu trúc của đối tượng: chọn một đặc điểm duy nhất, tháo thành bài toán nhỏ hơn và chứng minh dựng lại không trùng lặp. Khi phần lập luận đó rõ ràng, điều kiện đầu, trạng thái và thuật toán tính đều có cơ sở để kiểm tra.
