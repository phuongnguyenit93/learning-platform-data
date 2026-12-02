# Họ tập hợp, hợp chỉ số và giao chỉ số

Một bài toán thường cần xét nhiều tập cùng lúc: tập người dùng hoạt động theo từng ngày, tập quyền của từng vai trò hoặc tập đầu vào được chấp nhận bởi từng điều kiện. Thay vì đặt tên rời rạc cho mỗi tập, ta dùng một tập chỉ số để tổ chức chúng thành một họ.

Hợp của họ thu thập các phần tử xuất hiện trong ít nhất một tập. Giao của họ giữ những phần tử xuất hiện trong mọi tập. Hai cách chọn này tương ứng với lượng từ tồn tại và lượng từ phổ quát, nên việc đọc đúng chỉ số cũng là việc đọc đúng cấu trúc logic.

Bài học thuộc chương **Tập hợp**, phát triển cách biểu diễn tập có hệ thống để phục vụ quan hệ, hàm, cấu trúc dữ liệu và các điều kiện trong khoa học máy tính.

## 1. Họ tập hợp được đánh chỉ số

Cho \(I\) là một tập chỉ số. Với mỗi \(i\in I\), có một tập \(A_i\). Ta viết họ tập hợp:

\[
(A_i)_{i\in I}.
\]

Chỉ số \(i\) dùng để xác định tập nào đang được xét. Nó không nhất thiết là một số nguyên.

Ví dụ:

- \(I=\{1,2,3\}\): ba tập \(A_1,A_2,A_3\).
- \(I=\mathbb N\): một họ có các tập \(A_0,A_1,A_2,\ldots\).
- \(I\) là tập ngày trong một tháng: \(A_d\) là tập người dùng hoạt động ngày \(d\).
- \(I\) là tập vai trò: \(A_r\) là tập quyền được cấp cho vai trò \(r\).

Trong bài này, cố định một tập nền \(U\) và giả sử:

\[
\forall i\in I,\ A_i\subseteq U.
\]

Có thể xem họ là một hàm gán cho mỗi chỉ số một tập con của \(U\):

\[
i\longmapsto A_i.
\]

Nếu dùng ký hiệu \(\mathcal P(U)\) cho tập mọi tập con của \(U\), đây là một hàm từ \(I\) đến \(\mathcal P(U)\).

### 1.1. Chỉ số khác nhau có thể trỏ đến cùng một tập

Không bắt buộc \(A_i\ne A_j\) khi \(i\ne j\). Hai ngày khác nhau có thể có đúng cùng nhóm người dùng hoạt động.

Họ được đánh chỉ số vẫn giữ hai vị trí chỉ số đó. Trong khi đó, tập:

\[
\{A_i:i\in I\}
\]

chỉ giữ các giá trị tập khác nhau. Việc lặp lại một tập không làm thay đổi hợp hoặc giao, nhưng có thể quan trọng nếu bài toán còn đếm chỉ số hoặc theo dõi nguồn dữ liệu.

### 1.2. Phân biệt chỉ số và phần tử

Trong câu \(x\in A_i\), \(i\) chọn một tập, còn \(x\) là đối tượng được kiểm tra thuộc tập đó. Không được tự suy \(i\in A_i\), hoặc cho rằng \(x\) phải thuộc \(I\), trừ khi định nghĩa cụ thể bảo đảm điều ấy.

## 2. Hợp chỉ số

Hợp của họ \((A_i)_{i\in I}\), ký hiệu:

\[
\bigcup_{i\in I}A_i,
\]

được định nghĩa bởi:

\[
\boxed{\bigcup_{i\in I}A_i
=\{x\in U:\exists i\in I,\ x\in A_i\}.}
\]

Một phần tử thuộc hợp nếu tìm được **ít nhất một chỉ số** mà tập ở chỉ số đó chứa phần tử.

Với \(I=\{1,2,3\}\):

\[
\bigcup_{i=1}^{3}A_i=A_1\cup A_2\cup A_3.
\]

Ví dụ:

\[
A_1=\{1,2\},\quad A_2=\{2,3\},\quad A_3=\{3,4\},
\]

thì:

\[
\bigcup_{i=1}^{3}A_i=\{1,2,3,4\}.
\]

Để chứng minh \(x\) thuộc hợp, thường chỉ cần đưa ra một chỉ số phù hợp. Để chứng minh \(x\) không thuộc hợp, phải chứng minh nó không thuộc bất kỳ tập nào trong họ.

## 3. Giao chỉ số

Giao của họ, ký hiệu:

\[
\bigcap_{i\in I}A_i,
\]

được định nghĩa tương đối với \(U\) bởi:

\[
\boxed{\bigcap_{i\in I}A_i
=\{x\in U:\forall i\in I,\ x\in A_i\}.}
\]

Một phần tử thuộc giao khi nó thuộc **mọi tập** mang chỉ số trong \(I\).

Với \(I=\{1,2,3\}\):

\[
\bigcap_{i=1}^{3}A_i=A_1\cap A_2\cap A_3.
\]

Trong ví dụ trên, không có phần tử nào thuộc cả ba tập, nên giao rỗng.

Nếu thay \(A_3\) bằng \(\{2,4\}\), giao của ba tập là \(\{2\}\).

Để chứng minh \(x\) thuộc giao, cần lấy một chỉ số \(i\in I\) tùy ý và chứng minh \(x\in A_i\). Để chứng minh \(x\) không thuộc giao, chỉ cần tìm một chỉ số mà \(x\) không thuộc tập tương ứng.

## 4. Quy tắc đọc bằng lượng từ

| Phát biểu tập hợp | Nội dung logic |
|---|---|
| \(x\in\bigcup_{i\in I}A_i\) | Có ít nhất một \(i\in I\) sao cho \(x\in A_i\) |
| \(x\in\bigcap_{i\in I}A_i\) | Với mọi \(i\in I\), \(x\in A_i\) |
| \(x\notin\bigcup_{i\in I}A_i\) | Với mọi \(i\in I\), \(x\notin A_i\) |
| \(x\notin\bigcap_{i\in I}A_i\) | Có ít nhất một \(i\in I\) sao cho \(x\notin A_i\) |

Các hàng phủ định giả sử \(x\in U\), là miền đang dùng cho những tập kết quả.

Tên chỉ số chỉ là tên biến ràng buộc. Hai cách viết:

\[
\bigcup_{i\in I}A_i
\qquad\text{và}\qquad
\bigcup_{j\in I}A_j
\]

có cùng ý nghĩa nếu việc đổi tên không làm thay đổi phần tham số khác của bài.

Một tập chỉ số có thể không có thứ tự, nên “hợp chỉ số” không mặc nhiên nói đến thao tác hợp theo một thứ tự thực thi cụ thể.

## 5. Ví dụ hữu hạn: Hoạt động theo ngày

Cho \(D\) là ba ngày đang xét và \(A_d\) là tập người dùng hoạt động trong ngày \(d\):

\[
A_{d_1}=\{An,Bình\},
\]

\[
A_{d_2}=\{Bình,Chi\},
\]

\[
A_{d_3}=\{Bình,Dũng\}.
\]

Khi đó:

\[
\bigcup_{d\in D}A_d=\{An,Bình,Chi,Dũng\}
\]

là tập người dùng hoạt động ít nhất một ngày.

Còn:

\[
\bigcap_{d\in D}A_d=\{Bình\}
\]

là tập người dùng hoạt động trong cả ba ngày.

Hai kết quả trả lời hai câu hỏi khác nhau. Một người xuất hiện nhiều lần trong các tập vẫn chỉ là một phần tử của hợp hoặc giao. Nếu cần số ngày hoạt động của từng người, phải giữ thêm thông tin về chỉ số mà người đó xuất hiện.

## 6. Ví dụ vô hạn: Các đoạn đầu của số tự nhiên

Quy ước \(\mathbb N=\{0,1,2,\ldots\}\), và đặt:

\[
A_i=\{0,1,\ldots,i\},\qquad i\in\mathbb N.
\]

Đây là họ tăng dần:

\[
A_0\subseteq A_1\subseteq A_2\subseteq\cdots.
\]

Ta có:

\[
\bigcup_{i\in\mathbb N}A_i=\mathbb N.
\]

Thật vậy, mỗi \(A_i\) chỉ chứa số tự nhiên, nên hợp là tập con của \(\mathbb N\). Ngược lại, với \(n\in\mathbb N\), chọn chỉ số \(i=n\), khi đó \(n\in A_i\). Vậy mọi số tự nhiên đều thuộc hợp.

Đồng thời:

\[
\bigcap_{i\in\mathbb N}A_i=\{0\}.
\]

Số 0 thuộc mọi \(A_i\). Nếu \(x\) thuộc giao, nó phải thuộc \(A_0=\{0\}\), nên \(x=0\). Hai chiều hoàn tất đẳng thức.

Dù mỗi \(A_i\) hữu hạn, hợp của cả họ có thể vô hạn. Không được suy tính hữu hạn của hợp chỉ từ tính hữu hạn của từng tập nếu số chỉ số là vô hạn.

## 7. Ví dụ vô hạn: Mỗi tập không rỗng nhưng giao rỗng

Đặt:

\[
B_i=\{n\in\mathbb N:n\ge i\},\qquad i\in\mathbb N.
\]

Mỗi \(B_i\) không rỗng, vì \(i\in B_i\). Chúng còn giảm dần:

\[
B_0\supseteq B_1\supseteq B_2\supseteq\cdots.
\]

Tuy nhiên:

\[
\bigcap_{i\in\mathbb N}B_i=\varnothing.
\]

Nếu một số tự nhiên \(n\) thuộc giao, nó phải thuộc \(B_{n+1}\). Điều đó đòi \(n\ge n+1\), không thể xảy ra. Vậy không có phần tử chung.

Trong khi đó:

\[
\bigcup_{i\in\mathbb N}B_i=\mathbb N,
\]

vì \(B_0=\mathbb N\).

Phát biểu “mỗi tập không rỗng” có dạng:

\[
\forall i\in\mathbb N,\exists n\in\mathbb N,\ n\in B_i.
\]

Phát biểu “giao không rỗng” có dạng:

\[
\exists n\in\mathbb N,\forall i\in\mathbb N,\ n\in B_i.
\]

Nhân chứng trong câu thứ nhất có thể thay đổi theo chỉ số. Câu thứ hai đòi một nhân chứng chung cho mọi chỉ số. Không được đổi thứ tự hai lượng từ này.

## 8. Khi tập chỉ số rỗng

Theo các định nghĩa tương đối với tập nền \(U\):

\[
\boxed{\bigcup_{i\in\varnothing}A_i=\varnothing,}
\]

\[
\boxed{\bigcap_{i\in\varnothing}A_i=U.}
\]

Với hợp, không có chỉ số nào để làm nhân chứng cho lượng từ tồn tại, nên không phần tử nào được chọn.

Với giao, điều kiện “với mọi chỉ số trong tập rỗng” đúng với mọi \(x\in U\), vì không có một tập thành viên nào để loại \(x\). Do đó toàn bộ \(U\) được giữ.

Giao của họ rỗng ở đây được hiểu theo tập nền đã cố định. Nếu một ngữ cảnh không cố định tập nền, cần xem rõ quy ước sử dụng, thay vì nói giao rỗng là một “tập tất cả đối tượng” tuyệt đối.

### Họ rỗng khác họ chứa một tập rỗng

Nếu \(I=\{1\}\) và \(A_1=\varnothing\), thì:

\[
\bigcup_{i\in I}A_i=\varnothing,
\qquad
\bigcap_{i\in I}A_i=\varnothing.
\]

Họ này có một tập thành viên, và tập ấy không chứa phần tử nào. Nó khác với việc không có tập thành viên nào để kiểm tra.

Tổng quát, nếu một tập trong họ là rỗng thì giao của họ rỗng. Nếu một tập trong họ bằng \(U\), hợp của họ bằng \(U\).

## 9. Các quan hệ bao hàm cơ bản

Với mỗi \(j\in I\):

\[
A_j\subseteq\bigcup_{i\in I}A_i,
\]

\[
\bigcap_{i\in I}A_i\subseteq A_j.
\]

Một phần tử của \(A_j\) có ngay nhân chứng \(j\) để thuộc hợp. Một phần tử của giao phải thuộc riêng tập \(A_j\).

Hai tính chất bao quát hơn là:

\[
\left(\forall i\in I,\ A_i\subseteq C\right)
\Longrightarrow
\bigcup_{i\in I}A_i\subseteq C,
\]

\[
\left(\forall i\in I,\ C\subseteq A_i\right)
\Longrightarrow
C\subseteq\bigcap_{i\in I}A_i,
\]

với \(C\subseteq U\).

Hợp là tập nhỏ nhất chứa mọi tập của họ. Giao là tập lớn nhất nằm trong mọi tập của họ, theo quan hệ bao hàm.

### Thêm chỉ số làm thay đổi kết quả theo hướng nào?

Nếu \(I\subseteq J\) và cùng dùng họ được xác định trên \(J\), thì:

\[
\bigcup_{i\in I}A_i\subseteq\bigcup_{j\in J}A_j,
\]

\[
\bigcap_{j\in J}A_j\subseteq\bigcap_{i\in I}A_i.
\]

Hợp có thêm nguồn cung cấp phần tử nên có thể lớn hơn. Giao có thêm điều kiện phải thỏa nên có thể nhỏ hơn. Các bao hàm không bắt buộc nghiêm ngặt, vì tập được thêm vào có thể không làm thay đổi kết quả.

## 10. Luật De Morgan cho họ tập hợp

Với các phần bù trong cùng \(U\):

\[
\boxed{\left(\bigcup_{i\in I}A_i\right)^c
=\bigcap_{i\in I}A_i^c,}
\]

\[
\boxed{\left(\bigcap_{i\in I}A_i\right)^c
=\bigcup_{i\in I}A_i^c.}
\]

Ví dụ, với \(x\in U\):

\[
\begin{aligned}
x\in\left(\bigcup_{i\in I}A_i\right)^c
&\Longleftrightarrow
\neg\exists i\in I,\ x\in A_i\\
&\Longleftrightarrow
\forall i\in I,\ x\notin A_i\\
&\Longleftrightarrow
x\in\bigcap_{i\in I}A_i^c.
\end{aligned}
\]

Công thức thứ hai dùng quy tắc phủ định lượng từ phổ quát tương tự.

Hai luật vẫn nhất quán khi \(I\) rỗng: phần bù của hợp rỗng là \(U\), đúng bằng giao rỗng theo quy ước; phần bù của giao rỗng là \(\varnothing\), đúng bằng hợp rỗng.

## 11. Phân phối với một tập cố định

Với \(C\subseteq U\):

\[
C\cap\left(\bigcup_{i\in I}A_i\right)
=\bigcup_{i\in I}(C\cap A_i),
\]

\[
C\cup\left(\bigcap_{i\in I}A_i\right)
=\bigcap_{i\in I}(C\cup A_i).
\]

Công thức thứ nhất nói rằng lọc hợp của nhiều nguồn bằng điều kiện \(C\) tương đương với lọc từng nguồn rồi lấy hợp.

Chẳng hạn, \(x\) thuộc vế trái khi \(x\in C\) và có một \(i\) sao cho \(x\in A_i\). Điều đó tương đương có một \(i\) sao cho \(x\in C\cap A_i\), chính là điều kiện vế phải.

Các công thức đã nêu đúng cả khi tập chỉ số rỗng theo quy ước của bài. Với những công thức khác được đoán bằng cách thay phép hợp và giao tùy ý, cần kiểm tra lại điều kiện phần tử và trường hợp chỉ số rỗng.

## 12. Giao rỗng không đồng nghĩa rời nhau từng đôi

Một họ rời nhau từng đôi thỏa:

\[
i\ne j\Longrightarrow A_i\cap A_j=\varnothing.
\]

Điều kiện giao của toàn họ bằng rỗng yếu hơn đối với một họ có ít nhất ba tập.

Ví dụ:

\[
A_1=\{1,2\},\quad A_2=\{2,3\},\quad A_3=\{1,3\}.
\]

Không có phần tử nào thuộc cả ba tập, nên:

\[
A_1\cap A_2\cap A_3=\varnothing.
\]

Nhưng từng cặp đều giao nhau: các giao lần lượt chứa 2, 1 và 3. Vì vậy họ không rời nhau từng đôi.

Khi đếm hoặc phân chia dữ liệu, phải xác định bài yêu cầu không có phần tử chung cho toàn bộ họ hay không có phần tử nào xuất hiện ở hai tập khác nhau. Hai điều đó có ý nghĩa khác nhau.

## 13. Hai lớp chỉ số và thứ tự lượng từ

Giả sử có họ \(A_{i,j}\subseteq U\), với \(i\in I,j\in J\).

Hai lớp hợp có thể đổi thứ tự:

\[
\bigcup_{i\in I}\bigcup_{j\in J}A_{i,j}
=
\bigcup_{j\in J}\bigcup_{i\in I}A_{i,j},
\]

vì điều kiện phần tử là \(\exists i\exists j\), có thể đổi thứ tự hai lượng từ tồn tại. Tương tự, hai lớp giao tương ứng với \(\forall i\forall j\) cũng đổi thứ tự được.

Nhưng với hợp và giao lẫn nhau, nói chung chỉ có:

\[
\bigcup_{i\in I}\bigcap_{j\in J}A_{i,j}
\subseteq
\bigcap_{j\in J}\bigcup_{i\in I}A_{i,j}.
\]

Vế trái đòi có một chỉ số \(i\) dùng được cho mọi \(j\). Vế phải cho phép chọn \(i\) khác nhau theo từng \(j\).

Ví dụ, chọn \(U=\{x\}\), \(I=J=\{1,2\}\), và:

\[
A_{1,1}=A_{2,2}=\{x\},
\qquad A_{1,2}=A_{2,1}=\varnothing.
\]

Giao trên mỗi hàng là rỗng, nên vế trái rỗng. Hợp trên mỗi cột là \(\{x\}\), nên vế phải bằng \(\{x\}\). Hai vế không bằng nhau.

Đây là cách các phép tập hợp thể hiện chính sự khác biệt giữa \(\exists i\forall j\) và \(\forall j\exists i\).

## 14. Tính hợp và giao của một họ hữu hạn trong chương trình

Với danh sách hữu hạn các tập con của \(U\), có thể dùng:

```text
unionResult = tập rỗng
intersectionResult = bản sao của U

với mỗi tập A trong họ:
    unionResult = unionResult hợp A
    intersectionResult = intersectionResult giao A
```

Sau khi xử lý \(k\) tập đầu tiên, bất biến là:

\[
unionResult=\bigcup_{j<k}A_j,
\qquad
intersectionResult=\bigcap_{j<k}A_j,
\]

trong đó các tập được đánh số từ 0 và giao được lấy trong \(U\).

Khởi tạo tương ứng với họ rỗng. Mỗi cập nhật thêm đúng một tập vào hợp hoặc giao. Khi đã xử lý hết họ hữu hạn, kết quả đáp ứng định nghĩa.

Nếu không có sẵn tập nền hữu hạn để biểu diễn, một cách tính giao của họ hữu hạn không rỗng là bắt đầu từ bản sao của tập đầu tiên, rồi giao với các tập còn lại. Tuy nhiên, cách đó cần xử lý riêng đầu vào là họ rỗng và xác định kết quả theo đặc tả.

Một họ vô hạn có thể được định nghĩa toán học bằng điều kiện phần tử mà không cần một vòng lặp thực sự duyệt xong mọi chỉ số. Muốn tính toán một biểu diễn hữu hạn của kết quả, cần tận dụng cấu trúc của họ hoặc một cách đặc tả thích hợp.

## 15. Những lỗi thường gặp

### Nhầm tồn tại với mọi

Một phần tử thuộc hợp chỉ cần có một nguồn chứa nó. Thuộc giao đòi mọi nguồn chứa nó. Không thể dùng một chỉ số thuận tiện để chứng minh thuộc giao.

### Quên tập chỉ số nào đang được xét

Cùng các ký hiệu \(A_i\), việc thay \(I\) bằng một tập chỉ số lớn hơn có thể đổi kết quả. Phải ghi phạm vi chỉ số rõ ràng, nhất là điểm bắt đầu 0 hay 1.

### Nhầm họ rỗng với một tập thành viên rỗng

Một họ không có tập nào và một họ chứa tập rỗng có cùng hợp rỗng, nhưng giao khác nhau theo tập nền. Kiểm tra riêng hai trường hợp này trong đặc tả chương trình.

### Cho rằng mỗi tập không rỗng thì giao không rỗng

Mỗi tập có thể có một nhân chứng riêng mà không có nhân chứng chung. Họ \(B_i=\{n\in\mathbb N:n\ge i\}\) là phản ví dụ ngay cả khi các tập lồng nhau giảm dần.

### Cho rằng giao cả họ rỗng thì các tập rời nhau từng đôi

Một phần tử có thể nằm ở hai tập nhưng không nằm ở tập thứ ba. Cần kiểm tra giao của từng cặp khi tính rời nhau từng đôi là điều được yêu cầu.

## 16. Bài tập có lời giải

### Bài 1: Họ hữu hạn

Cho \(A_i=\{i,i+1\}\), với \(i\in\{0,1,2\}\). Tính hợp và giao.

**Lời giải:** Ba tập là \(\{0,1\},\{1,2\},\{2,3\}\). Hợp bằng \(\{0,1,2,3\}\). Giao bằng \(\varnothing\), vì không có phần tử thuộc cả ba.

### Bài 2: Chỉ số rỗng

Cho \(U=\{a,b,c\}\) và \(I=\varnothing\). Tính hợp và giao của họ được đánh chỉ số bởi \(I\), theo quy ước của bài.

**Lời giải:** Hợp bằng \(\varnothing\), giao bằng \(U=\{a,b,c\}\).

### Bài 3: Mở rộng tập chỉ số

Nếu thêm một tập vào họ, hợp có thể nhỏ đi hoặc giao có thể lớn lên không?

**Lời giải:** Không theo quan hệ bao hàm. Hợp mới chứa hợp cũ; giao mới nằm trong giao cũ. Chúng có thể giữ nguyên nếu tập thêm vào không làm thay đổi điều kiện phần tử.

### Bài 4: Phủ định việc xuất hiện

Viết bằng hợp và giao tập người dùng không xuất hiện ở bất kỳ ngày nào trong \(D\), với \(A_d\) là tập xuất hiện ngày \(d\).

**Lời giải:** Trong tập nền người dùng \(U\), kết quả là:

\[
\left(\bigcup_{d\in D}A_d\right)^c
=\bigcap_{d\in D}A_d^c.
\]

Không xuất hiện ở ngày nào nghĩa là với mọi ngày, người đó đều không thuộc tập của ngày ấy.

### Bài 5: Giao không rỗng

Nếu có một \(x\in U\) sao cho \(x\in A_i\) với mọi \(i\in I\), có thể kết luận gì?

**Lời giải:** \(x\in\bigcap_{i\in I}A_i\), nên giao không rỗng. Điều này mạnh hơn việc chỉ biết với mỗi \(i\) có thể chọn một phần tử riêng thuộc \(A_i\).

### Bài 6: Kiểm tra một phép đổi thứ tự

Vì sao không thể luôn đổi \(\bigcup_i\bigcap_j A_{i,j}\) thành \(\bigcap_j\bigcup_i A_{i,j}\)?

**Lời giải:** Phép đổi này biến “có một \(i\) dùng chung cho mọi \(j\)” thành “với mỗi \(j\), có thể tìm một \(i\)”. Cách chọn \(i\) có thể thay đổi theo \(j\), nên vế sau có thể chứa thêm phần tử. Ví dụ đường chéo hai tập \(\{x\}\) và hai tập rỗng trong bài cho hai vế khác nhau.

## 17. Cách đọc một phép hợp hoặc giao chỉ số

Trước hết, xác định tập nền, tập chỉ số và cách mỗi chỉ số chọn một tập. Sau đó chuyển điều kiện phần tử sang lượng từ: hợp dùng “tồn tại”, giao dùng “mọi”. Nếu có phủ định, đổi lượng từ theo đúng quy tắc. Nếu có nhiều lớp chỉ số, giữ rõ thứ tự và phạm vi của từng lượng từ.

Cách đọc này giúp xử lý thống nhất họ hữu hạn, họ vô hạn và trường hợp chỉ số rỗng. Nó cũng làm rõ một phép tổng hợp dữ liệu đang chọn phần tử từ bất kỳ nguồn nào hay đang yêu cầu phần tử phải thỏa điều kiện ở tất cả các nguồn.