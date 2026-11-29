# Hiệu đối xứng và các phép biến đổi tập hợp

Khi so sánh hai tập, ta có thể muốn tìm các phần tử xuất hiện ở đúng một trong hai phía. Ví dụ, từ hai tập mã người dùng ở hai thời điểm, cần biết mã nào đã được thêm hoặc bị loại bỏ. Phép toán mô tả toàn bộ những phần tử thay đổi đó là **hiệu đối xứng**.

Hiệu đối xứng liên hệ trực tiếp với phép hoặc loại trừ trong logic và phép XOR trên bit. Các quy tắc như giao hoán, kết hợp và triệt tiêu giúp biến đổi biểu thức tập hợp, giải phương trình tập hợp và mô hình hóa việc đảo trạng thái.

Bài học thuộc chương **Tập hợp**, dùng nền tảng logic để giải thích các phép biến đổi và kết nối chúng với biểu diễn dữ liệu trong khoa học máy tính.

## 1. Những phép toán được dùng trong bài

Cho \(A,B,C\) là các tập con của một tập nền \(U\). Nhắc lại:

\[
A\cup B=\{x\in U:x\in A\lor x\in B\},
\]

\[
A\cap B=\{x\in U:x\in A\land x\in B\},
\]

\[
A\setminus B=\{x\in U:x\in A\land x\notin B\},
\]

\[
A^c=U\setminus A.
\]

Ở đây \(\lor\) là hoặc bao hàm: một phần tử thuộc hợp nếu thuộc ít nhất một tập, kể cả khi thuộc cả hai.

Phần bù luôn gắn với tập nền đang xét. Trong những đẳng thức có \(A^c,B^c\), các phần bù được lấy trong cùng \(U\).

## 2. Định nghĩa hiệu đối xứng

Hiệu đối xứng của \(A\) và \(B\), ký hiệu \(A\triangle B\), là:

\[
\boxed{A\triangle B=(A\setminus B)\cup(B\setminus A).}
\]

Nó gồm các phần tử thuộc \(A\) nhưng không thuộc \(B\), cùng các phần tử thuộc \(B\) nhưng không thuộc \(A\).

Tương đương:

\[
\boxed{A\triangle B=(A\cup B)\setminus(A\cap B).}
\]

Một phần tử được giữ lại khi nó thuộc ít nhất một phía và không thuộc đồng thời cả hai phía.

Một số tài liệu dùng ký hiệu \(\oplus\) cho phép toán này. Trong bài, ký hiệu chính là \(\triangle\).

### Ví dụ

Cho:

\[
A=\{1,2,3,5\},
\qquad
B=\{3,4,5,6\}.
\]

Khi đó:

\[
A\setminus B=\{1,2\},
\qquad
B\setminus A=\{4,6\},
\]

nên:

\[
A\triangle B=\{1,2,4,6\}.
\]

Các phần tử 3 và 5 bị loại vì chúng có mặt trong cả hai tập.

Hiệu một phía \(A\setminus B\) chỉ giữ phần riêng của \(A\). Hiệu đối xứng giữ phần riêng của cả hai phía, nên hai phép toán có ý nghĩa khác nhau.

## 3. Bảng phần tử và phép XOR

Đặt \(p\) là phát biểu \(x\in A\), \(q\) là phát biểu \(x\in B\). Khi đó:

\[
x\in A\triangle B
\quad\Longleftrightarrow\quad
(p\land\neg q)\lor(\neg p\land q).
\]

Đây là phép hoặc loại trừ, hay XOR.

| x thuộc A? | x thuộc B? | x thuộc A Δ B? |
|---|---|---|
| Không | Không | Không |
| Không | Có | Có |
| Có | Không | Có |
| Có | Có | Không |

Bảng cho thấy hai trường hợp được chọn là “khác nhau về trạng thái thuộc”. Vì thế, hiệu đối xứng thường được dùng để biểu diễn sai khác giữa hai tập.

Dấu “hoặc” trong định nghĩa phải được đọc cùng điều kiện loại phần chung. Chỉ dùng \(x\in A\lor x\in B\) sẽ tạo hợp, không tạo hiệu đối xứng.

## 4. Chứng minh hai cách viết của định nghĩa tương đương

Ta dùng các phép biến đổi tập hợp, với phần bù trong \(U\):

\[
\begin{aligned}
(A\cup B)\setminus(A\cap B)
&=(A\cup B)\cap(A\cap B)^c\\
&=(A\cup B)\cap(A^c\cup B^c)\\
&=(A\cap A^c)\cup(A\cap B^c)\\
&\quad\cup(B\cap A^c)\cup(B\cap B^c)\\
&=(A\cap B^c)\cup(B\cap A^c)\\
&=(A\setminus B)\cup(B\setminus A).
\end{aligned}
\]

Các bước lần lượt dùng:

- Hiệu tập hợp viết thành giao với phần bù.
- Định luật De Morgan.
- Phân phối giao qua hợp.
- Hai phần giao với phần bù bằng tập rỗng.

Có thể chứng minh bằng phần tử thay vì biến đổi biểu thức: lấy \(x\) tùy ý và kiểm tra hai phía tương đương với việc \(x\) thuộc đúng một trong hai tập. Hai cách đều cần bảo đảm các tập kết quả có cùng phần tử.

## 5. Một số luật biến đổi nền tảng

Các phép biến đổi hiệu đối xứng thường dùng lại những luật của hợp, giao và phần bù.

| Luật | Đẳng thức |
|---|---|
| Giao hoán | \(A\cup B=B\cup A\), \(A\cap B=B\cap A\) |
| Kết hợp | \((A\cup B)\cup C=A\cup(B\cup C)\), tương tự với giao |
| Phân phối | \(A\cap(B\cup C)=(A\cap B)\cup(A\cap C)\) |
| Phân phối đối ngẫu | \(A\cup(B\cap C)=(A\cup B)\cap(A\cup C)\) |
| Hấp thụ | \(A\cup(A\cap B)=A\), \(A\cap(A\cup B)=A\) |
| Phần tử đơn vị | \(A\cup\varnothing=A\), \(A\cap U=A\) |
| Phần bù | \(A\cup A^c=U\), \(A\cap A^c=\varnothing\) |
| De Morgan | \((A\cup B)^c=A^c\cap B^c\), \((A\cap B)^c=A^c\cup B^c\) |

Một số dạng hiệu thường gặp là:

\[
A\setminus(B\cup C)
=(A\setminus B)\cap(A\setminus C),
\]

\[
A\setminus(B\cap C)
=(A\setminus B)\cup(A\setminus C).
\]

Ví dụ, để một phần tử thuộc \(A\) nhưng không thuộc \(B\cup C\), nó phải thuộc \(A\), không thuộc \(B\) và không thuộc \(C\). Điều này giải thích phép giao ở công thức thứ nhất.

Khi không chắc một luật, hãy chuyển sang điều kiện phần tử và dùng logic. Không nên suy đoán chỉ từ hình thức giống các phép toán số học.

## 6. Các luật chính của hiệu đối xứng

### 6.1. Giao hoán và kết hợp

\[
A\triangle B=B\triangle A,
\]

\[
(A\triangle B)\triangle C=A\triangle(B\triangle C).
\]

Giao hoán dễ thấy vì định nghĩa đối xử như nhau với hai phía. Kết hợp có thể được hiểu qua số lần xuất hiện: một phần tử thuộc kết quả khi nó thuộc một số lẻ trong ba tập. Cả hai cách đặt ngoặc đều cho cùng điều kiện đó.

Do tính kết hợp, có thể viết \(A\triangle B\triangle C\) mà không cần chỉ rõ ngoặc.

### 6.2. Tập rỗng và tự triệt tiêu

\[
A\triangle\varnothing=A,
\qquad
A\triangle A=\varnothing.
\]

Một phần tử thuộc \(A\) và tập rỗng ở đúng một phía, nên được giữ. Một phần tử khi so \(A\) với chính nó không thể khác trạng thái giữa hai phía, nên không phần tử nào được giữ.

Khác với hợp và giao, hiệu đối xứng không có luật \(A\triangle A=A\) nói chung. Hai lần xuất hiện của cùng một tập triệt tiêu nhau.

### 6.3. Triệt tiêu một tập xuất hiện hai lần

Từ giao hoán, kết hợp và tự triệt tiêu:

\[
\begin{aligned}
(A\triangle B)\triangle B
&=A\triangle(B\triangle B)\\
&=A\triangle\varnothing\\
&=A.
\end{aligned}
\]

Tổng quát, có thể đổi thứ tự và ghép các lần xuất hiện giống nhau thành cặp để loại bỏ.

Ví dụ:

\[
A\triangle B\triangle C\triangle A\triangle C=B.
\]

### 6.4. Quan hệ với phần bù

Với \(A\subseteq U\):

\[
A\triangle U=A^c,
\qquad
A\triangle A^c=U.
\]

Ngoài ra:

\[
A^c\triangle B^c=A\triangle B.
\]

Nếu đảo cả hai trạng thái thuộc, việc hai trạng thái có khác nhau hay không vẫn giữ nguyên.

Nếu chỉ đảo một phía:

\[
A\triangle B^c=(A\triangle B)^c.
\]

Các công thức này yêu cầu những phần bù được lấy trong cùng tập nền.

## 7. Nhiều tập: Một số lẻ lần xuất hiện

Với một dãy hữu hạn các tập \(A_1,\ldots,A_k\), một phần tử \(x\) thuộc:

\[
A_1\triangle A_2\triangle\cdots\triangle A_k
\]

khi và chỉ khi số tập trong dãy chứa \(x\) là số lẻ.

Đối với ba tập:

| Số tập trong A, B, C chứa x | x thuộc A Δ B Δ C? |
|---|---|
| 0 | Không |
| 1 | Có |
| 2 | Không |
| 3 | Có |

Vì vậy, “thuộc hiệu đối xứng của ba tập” không có nghĩa chỉ thuộc đúng một tập. Một phần tử thuộc cả ba tập cũng được giữ lại.

Ví dụ, với:

\[
A=\{1,2\},\quad B=\{2,3\},\quad C=\{2,4\},
\]

ta có:

\[
A\triangle B=\{1,3\},
\]

rồi:

\[
(A\triangle B)\triangle C=\{1,2,3,4\}.
\]

Phần tử 2 xuất hiện trong cả ba tập nên được giữ trong kết quả cuối.

Mỗi lần lấy hiệu đối xứng với một tập sẽ đảo trạng thái của các phần tử thuộc tập ấy. Sau số chẵn lần đảo, trạng thái trở về ban đầu; sau số lẻ lần, trạng thái bị đảo.

## 8. Giao phân phối qua hiệu đối xứng

Ta có:

\[
\boxed{C\cap(A\triangle B)
=(C\cap A)\triangle(C\cap B).}
\]

Có thể chứng minh bằng phần tử, chia theo việc \(x\in C\):

- Nếu \(x\notin C\), nó không thuộc phía trái. Nó cũng không thuộc cả \(C\cap A\) lẫn \(C\cap B\), nên không thuộc phía phải.
- Nếu \(x\in C\), phía trái chọn \(x\) khi nó thuộc đúng một trong \(A,B\). Hai tập giao ở phía phải cũng giữ chính trạng thái đó.

Vậy hai phía có cùng phần tử.

Một cách hiểu thực tế: lọc phần sai khác bằng điều kiện \(C\) cho cùng kết quả với việc lọc riêng hai tập rồi tìm sai khác.

Tương tự:

\[
(A\triangle B)\setminus C
=(A\setminus C)\triangle(B\setminus C).
\]

### Không thay giao bằng hợp một cách máy móc

Công thức:

\[
C\cup(A\triangle B)
=(C\cup A)\triangle(C\cup B)
\]

không đúng nói chung.

Chọn \(C=\{1\}\), \(A=B=\varnothing\). Phía trái bằng \(\{1\}\), còn phía phải là \(\{1\}\triangle\{1\}=\varnothing\).

Công thức đúng có liên quan là:

\[
(A\cup C)\triangle(B\cup C)
=(A\triangle B)\setminus C.
\]

Những phần tử thuộc \(C\) xuất hiện ở cả hai phía của hiệu đối xứng nên đều bị loại. Ngoài \(C\), trạng thái sai khác giữa \(A,B\) được giữ nguyên.

## 9. Biến đổi một biểu thức có nhiều phép toán

Xét:

\[
E=\bigl((A\triangle B)\triangle(A\triangle C)\bigr)\cap D.
\]

Dùng giao hoán và kết hợp để ghép hai lần xuất hiện của \(A\):

\[
\begin{aligned}
E
&=(A\triangle A\triangle B\triangle C)\cap D\\
&=(B\triangle C)\cap D\\
&=(B\cap D)\triangle(C\cap D).
\end{aligned}
\]

Mỗi bước có căn cứ riêng:

1. Đổi thứ tự và đặt ngoặc trong chuỗi hiệu đối xứng.
2. Triệt tiêu \(A\triangle A\).
3. Phân phối giao qua hiệu đối xứng.

Không cần liệt kê phần tử của các tập để thực hiện những biến đổi này. Chúng đúng với mọi tập đáp ứng cùng phạm vi ký hiệu.

Nếu xuất hiện phép hiệu một phía, phải giữ đúng thứ tự. Nói chung:

\[
A\setminus B\ne B\setminus A.
\]

Quy tắc giao hoán của \(\triangle\) không thể được áp dụng cho ký hiệu \(\setminus\).

## 10. Giải phương trình tập hợp bằng triệt tiêu

Giả sử biết \(A,B\) và cần tìm tập \(X\) sao cho:

\[
A\triangle X=B.
\]

Lấy hiệu đối xứng với \(A\) ở hai phía:

\[
\begin{aligned}
A\triangle(A\triangle X)&=A\triangle B,\\
X&=A\triangle B.
\end{aligned}
\]

Để hoàn tất lời giải, thay lại:

\[
A\triangle(A\triangle B)=B.
\]

Vậy nghiệm tồn tại và là duy nhất.

Ví dụ, nếu \(A=\{1,2\}\), \(B=\{2,3\}\), thì:

\[
X=A\triangle B=\{1,3\}.
\]

Đảo trạng thái của phần tử 1 và 3 biến \(A\) thành \(B\): loại 1, thêm 3, giữ 2.

Hệ quả quan trọng là:

\[
A\triangle B=\varnothing
\quad\Longleftrightarrow\quad A=B.
\]

Hai tập bằng nhau chính xác khi không có phần tử nào khác trạng thái thuộc giữa hai tập.

## 11. Số phần tử khi các tập hữu hạn

Với \(A,B\) hữu hạn, hai phần \(A\setminus B\) và \(B\setminus A\) rời nhau, nên:

\[
|A\triangle B|=|A\setminus B|+|B\setminus A|.
\]

Vì:

\[
|A\setminus B|=|A|-|A\cap B|,
\]

và tương tự cho \(B\), ta có:

\[
\boxed{|A\triangle B|=|A|+|B|-2|A\cap B|.}
\]

Cũng có thể viết:

\[
|A\triangle B|=|A\cup B|-|A\cap B|.
\]

Trong ví dụ \(A=\{1,2,3,5\}\), \(B=\{3,4,5,6\}\):

\[
|A\triangle B|=4+4-2\cdot2=4.
\]

Các phép trừ số lượng ở đây được nêu cho tập hữu hạn. Không được tự chuyển thành phép tính “vô hạn trừ vô hạn” khi làm việc với tập vô hạn.

Trên một tập nền hữu hạn có các phần tử được gán vị trí bit cố định, \(|A\triangle B|\) chính là số vị trí khác nhau giữa hai biểu diễn bit. Điều này nối phép toán tập hợp với việc đo sai khác giữa các cấu hình nhị phân.

## 12. Ví dụ đối soát hai trạng thái dữ liệu

Giả sử tập mã đang có là:

\[
Old=\{u_1,u_2,u_3\},
\]

và tập mã cần có là:

\[
New=\{u_2,u_3,u_4\}.
\]

Các nhóm được xác định như sau:

\[
Added=New\setminus Old=\{u_4\},
\]

\[
Removed=Old\setminus New=\{u_1\},
\]

\[
Changed=Old\triangle New=\{u_1,u_4\}.
\]

Hiệu đối xứng cho biết phần tử nào đổi trạng thái có mặt. Nó không tự gắn nhãn thêm hay xóa cho từng phần tử. Muốn giữ hướng thay đổi, dùng hai hiệu một phía.

Nếu còn giữ \(Old\) và biết \(Changed\), có thể khôi phục:

\[
New=Old\triangle Changed.
\]

Điều này dùng đúng tính triệt tiêu đã chứng minh.

### Mô hình đảo trạng thái

Nếu \(A\) là tập đang được chọn và \(T\) là tập phần tử cần đảo trạng thái, trạng thái mới là:

\[
A'=A\triangle T.
\]

Áp dụng cùng một phép đảo lần nữa:

\[
A''=(A\triangle T)\triangle T=A.
\]

Do đó hai lần đảo không giữ nguyên kết quả của lần đảo đầu. Khi mô hình hóa một danh sách thao tác lặp, cần tính số lần xuất hiện theo chẵn lẻ; chỉ chuyển danh sách thành một tập rồi bỏ mọi phần tử lặp có thể làm mất thông tin về số lần đảo.

## 13. Biểu diễn bằng bit và ví dụ Java

Với một tập nền hữu hạn được đánh số vị trí, dùng bit 1 để chỉ thuộc tập và bit 0 để chỉ không thuộc. Khi đó:

| Phép toán tập hợp | Phép toán bit tương ứng |
|---|---|
| Hợp | OR |
| Giao | AND |
| Hiệu đối xứng | XOR |

Phần bù cần được giới hạn trong những vị trí bit thuộc tập nền; không được vô tình coi các bit ngoài miền là phần tử của kết quả.

Với `Set`, có thể cài đặt trực tiếp ý tưởng đảo trạng thái:

```java
import java.util.HashSet;
import java.util.Set;

static <T> Set<T> symmetricDifference(Set<T> a, Set<T> b) {
    Set<T> result = new HashSet<>(a);
    for (T value : b) {
        if (!result.add(value)) {
            result.remove(value);
        }
    }
    return result;
}
```

Giả sử hai đầu vào khác `null`, không bị thay đổi đồng thời và quy tắc xác định phần tử bằng nhau nhất quán với các tập dùng trong phép tính.

Ban đầu `result` chứa \(A\). Với mỗi phần tử của \(B\):

- Nếu chưa có, `add` thêm nó vào.
- Nếu đã có, `add` trả `false`, nên ta loại nó khỏi kết quả.

Mỗi phần tử của tập \(B\) được xét một lần, nên kết quả giữ những phần tử thuộc đúng một phía. Bản sao ban đầu giúp phép tính không phải thay đổi tập đầu vào \(A\).

Lập luận dựa vào việc \(B\) là một tập có các phần tử phân biệt theo cùng quy tắc bằng nhau. Nếu thay đầu vào này bằng một danh sách có phần tử lặp, đoạn lặp sẽ đảo nhiều lần và kết quả thể hiện chẵn lẻ số lần xuất hiện, cần một đặc tả khác cho trường hợp đó.

## 14. Những lỗi thường gặp

### 14.1. Nhầm hiệu đối xứng với hợp

Phần chung bị loại khỏi hiệu đối xứng nhưng được giữ trong hợp. Luôn kiểm tra trường hợp \(x\) thuộc cả hai tập.

### 14.2. Nhầm với hiệu một phía

\(A\setminus B\) không giữ những phần tử chỉ thuộc \(B\), còn \(A\triangle B\) có giữ chúng. Hiệu đối xứng giao hoán, hiệu một phía nói chung không giao hoán.

### 14.3. Cho rằng nhiều tập nghĩa là đúng một lần xuất hiện

Với ba tập trở lên, phép toán lặp chọn số lần xuất hiện lẻ. Một phần tử thuộc ba tập được giữ, thuộc bốn tập bị loại.

### 14.4. Dùng tính lũy đẳng của hợp cho hiệu đối xứng

\(A\cup A=A\), nhưng \(A\triangle A=\varnothing\). Khi rút gọn phải kiểm tra đang dùng phép toán nào.

### 14.5. Phân phối tùy tiện

Giao phân phối qua hiệu đối xứng theo công thức đã nêu. Hợp không có công thức giống hệt. Một phản ví dụ với tập một phần tử thường đủ để phát hiện một luật đoán sai.

### 14.6. Quên tập nền của phần bù

Các công thức với \(A^c\) chỉ được dùng nhất quán khi biết phần bù lấy trong đâu. Nếu tập nền thay đổi giữa hai vế, trạng thái phần tử có thể thay đổi theo.

## 15. Bài tập có lời giải

### Bài 1: Tính trực tiếp

Cho \(A=\{1,2,4\}\), \(B=\{2,3,4\}\). Tìm \(A\triangle B\).

**Lời giải:** Phần riêng của \(A\) là \(\{1\}\), phần riêng của \(B\) là \(\{3\}\). Vậy \(A\triangle B=\{1,3\}\).

### Bài 2: Triệt tiêu

Rút gọn:

\[
A\triangle B\triangle C\triangle B\triangle A.
\]

**Lời giải:** Dùng giao hoán và kết hợp để ghép các cặp giống nhau. Hai lần \(A\) và hai lần \(B\) triệt tiêu, kết quả là \(C\).

### Bài 3: Ba lần xuất hiện

Nếu \(x\in A\cap B\cap C\), liệu \(x\) có thuộc \(A\triangle B\triangle C\) không?

**Lời giải:** Có. Trước hết \(x\notin A\triangle B\), nhưng \(x\in C\), nên nó thuộc hiệu đối xứng của hai tập đó. Đây là ba lần xuất hiện, một số lẻ.

### Bài 4: Giải phương trình

Tìm \(X\) biết:

\[
X\triangle A\triangle B=C.
\]

**Lời giải:** Lấy hiệu đối xứng với \(A\triangle B\) ở hai phía và triệt tiêu, ta có:

\[
X=A\triangle B\triangle C.
\]

Thay lại cho \(C\), nên đây là nghiệm; phép triệt tiêu cũng cho tính duy nhất.

### Bài 5: Đếm phần tử

Cho \(|A|=12\), \(|B|=9\), \(|A\cap B|=4\). Tính \(|A\triangle B|\).

**Lời giải:**

\[
|A\triangle B|=12+9-2\cdot4=13.
\]

Phần chung đã được tính trong cả \(|A|\) và \(|B|\), rồi phải loại khỏi kết quả, nên cần trừ hai lần.

### Bài 6: Lọc phần thay đổi

Vì sao các phần tử thuộc \(C\) và có trạng thái khác nhau giữa \(A,B\) tạo thành tập \((A\cap C)\triangle(B\cap C)\)?

**Lời giải:** Tập cần tìm là \((A\triangle B)\cap C\). Dùng luật giao phân phối qua hiệu đối xứng, ta có đúng biểu thức đã cho. Việc lọc trước hay sau đều giữ cùng điều kiện phần tử.

## 16. Cách biến đổi một biểu thức tập hợp có kiểm soát

Trước hết, xác định tập nền nếu có phần bù. Với hiệu một phía, có thể đổi thành giao với phần bù. Với hiệu đối xứng, có thể chọn giữa hai hướng: khai triển thành hợp các phần riêng để dùng luật logic, hoặc giữ ký hiệu \(\triangle\) để tận dụng giao hoán, kết hợp và triệt tiêu.

Sau mỗi bước, cần biết luật nào đã được dùng. Khi nghi ngờ, lấy một phần tử tùy ý, chuyển biểu thức thành điều kiện đúng/sai và kiểm tra trường hợp phần tử thuộc cả hai phía. Cách làm đó giữ cho các phép biến đổi gắn với ý nghĩa phần tử và làm rõ thông tin sai khác mà hiệu đối xứng biểu diễn.