# Chuỗi, phản chuỗi và các phần tử không so sánh được

Trong **Computer Science Mathematical Foundations**, quan hệ thứ tự bộ phận giúp mô tả những tình huống mà không phải mọi cặp đối tượng đều có thể so sánh. Hai tác vụ có thể có quan hệ phụ thuộc trước–sau, trong khi hai tác vụ khác không phụ thuộc nhau; hai tập hợp có thể bao hàm nhau, hoặc không tập nào chứa tập còn lại. Các khái niệm **chuỗi** (chain), **phản chuỗi** (antichain) và **phần tử không so sánh được** giúp phân tích cấu trúc đó.

Bài học này xét các tập có quan hệ thứ tự bộ phận, cách nhận biết những phần tử so sánh được và không so sánh được, cách tạo chuỗi và phản chuỗi, cùng các khái niệm chiều cao và chiều rộng của poset hữu hạn. Ta cũng phân biệt chuỗi/phản chuỗi cực đại với chuỗi/phản chuỗi có kích thước lớn nhất, tìm hiểu định lý Dilworth và Mirsky ở mức sử dụng, rồi áp dụng vào phụ thuộc tác vụ và mô hình dữ liệu.

## 1. Nhắc lại quan hệ thứ tự bộ phận

Một **quan hệ thứ tự bộ phận** trên tập \(P\) là quan hệ \(\preceq\) thỏa ba tính chất:

1. **Phản xạ:** với mọi \(x\in P\), \(x\preceq x\).
2. **Phản đối xứng:** nếu \(x\preceq y\) và \(y\preceq x\), thì \(x=y\).
3. **Bắc cầu:** nếu \(x\preceq y\) và \(y\preceq z\), thì \(x\preceq z\).

Cặp \((P,\preceq)\) được gọi là một **tập có thứ tự bộ phận** (partially ordered set, viết tắt là poset).

Từ “bộ phận” có nghĩa là quan hệ không nhất thiết so sánh được mọi cặp phần tử. Điều này khác với thứ tự toàn phần, trong đó mọi cặp \(x,y\) đều thỏa \(x\preceq y\) hoặc \(y\preceq x\).

### Ví dụ: quan hệ bao hàm

Xét tập lũy thừa của \(U=\{1,2,3\}\):

\[
P=\mathcal{P}(U)
\]

với quan hệ thứ tự là quan hệ bao hàm \(\subseteq\). Với hai tập con \(A,B\), ta có \(A\preceq B\) khi \(A\subseteq B\).

Quan hệ này là thứ tự bộ phận:

- Mọi tập con đều là tập con của chính nó.
- Nếu \(A\subseteq B\) và \(B\subseteq A\), thì \(A=B\).
- Nếu \(A\subseteq B\) và \(B\subseteq C\), thì \(A\subseteq C\).

Tuy nhiên, không phải hai tập con nào cũng so sánh được. Chẳng hạn \(\{1\}\) và \(\{2\}\) không bao hàm nhau. Đây là một cặp phần tử không so sánh được.

### Ví dụ: quan hệ chia hết

Xét tập các ước dương của 6:

\[
D=\{1,2,3,6\}.
\]

Định nghĩa \(a\preceq b\) khi \(a\) là ước của \(b\), tức \(b\) chia hết cho \(a\), ký hiệu \(a\mid b\). Quan hệ chia hết là thứ tự bộ phận trên các số nguyên dương:

- \(a\mid a\).
- Nếu \(a\mid b\) và \(b\mid a\), với \(a,b\) dương, thì \(a=b\).
- Nếu \(a\mid b\) và \(b\mid c\), thì \(a\mid c\).

Trong tập \(D\), ta có \(1\preceq 2\preceq 6\) và \(1\preceq 3\preceq 6\), nhưng 2 và 3 không so sánh được vì \(2\nmid3\) và \(3\nmid2\).

## 2. So sánh được và không so sánh được

Với hai phần tử \(x,y\in P\):

- \(x\) và \(y\) **so sánh được** nếu \(x\preceq y\) hoặc \(y\preceq x\).
- \(x\) và \(y\) **không so sánh được** nếu cả hai điều kiện đều sai.

Ký hiệu thường dùng cho quan hệ không so sánh được là:

\[
x\parallel y.
\]

Do tính phản xạ, mỗi phần tử luôn so sánh được với chính nó. Khi nói hai phần tử khác nhau không so sánh được, ta đang xét \(x\ne y\), \(x\npreceq y\) và \(y\npreceq x\).

Không so sánh được không có nghĩa là hai phần tử không liên quan theo mọi nghĩa. Nó chỉ nói rằng quan hệ thứ tự đang xét không xác định phần tử nào đứng trước hoặc nhỏ hơn phần tử nào.

### Ví dụ trong quan hệ bao hàm

Với \(P=\mathcal{P}(\{1,2,3\})\):

\[
\{1\}\parallel\{2\},
\]

vì không tập nào là tập con của tập còn lại.

Trong khi đó:

\[
\{1\}\subseteq\{1,2\},
\]

nên hai phần tử này so sánh được.

Một cặp có thể không so sánh được theo quan hệ bao hàm nhưng lại có thể so sánh theo một quan hệ khác, chẳng hạn theo thứ tự từ điển được định nghĩa riêng. Khả năng so sánh luôn phụ thuộc vào quan hệ thứ tự đang dùng.

## 3. Chuỗi (chain)

Một tập con \(C\subseteq P\) được gọi là **chuỗi** nếu mọi cặp phần tử trong \(C\) đều so sánh được. Nói cách khác, thứ tự bộ phận trên \(P\) khi giới hạn vào \(C\) trở thành thứ tự toàn phần.

Với mọi \(x,y\in C\), ta có:

\[
x\preceq y\quad\text{hoặc}\quad y\preceq x.
\]

Nếu các phần tử phân biệt của chuỗi được sắp theo thứ tự, ta có thể viết:

\[
c_1\prec c_2\prec\cdots\prec c_k,
\]

trong đó \(\prec\) là thứ tự nghiêm ngặt tương ứng với \(\preceq\).

### Ví dụ chuỗi trong tập lũy thừa

Với \(U=\{1,2,3\}\), xét:

\[
C=\{\varnothing,\{1\},\{1,2\},\{1,2,3\}\}.
\]

Ta có:

\[
\varnothing\subsetneq\{1\}
\subsetneq\{1,2\}
\subsetneq\{1,2,3\}.
\]

Mọi cặp tập trong \(C\) đều so sánh được bằng quan hệ bao hàm, nên \(C\) là một chuỗi.

Một chuỗi không nhất thiết chứa mọi phần tử của poset. Nó chỉ là một tập con mà các phần tử của nó có thể sắp thành một thứ tự tuyến tính.

### Ví dụ chuỗi trong quan hệ chia hết

Với \(D=\{1,2,3,6\}\), tập:

\[
C=\{1,2,6\}
\]

là chuỗi vì \(1\mid2\), \(2\mid6\), và theo tính bắc cầu \(1\mid6\).

Tập \(\{1,3,6\}\) cũng là chuỗi. Nhưng \(\{1,2,3,6\}\) không phải chuỗi vì 2 và 3 không so sánh được.

## 4. Phản chuỗi (antichain)

Một tập con \(A\subseteq P\) được gọi là **phản chuỗi** nếu mọi cặp phần tử phân biệt trong \(A\) đều không so sánh được.

Với mọi \(x,y\in A\) và \(x\ne y\):

\[
x\parallel y.
\]

Phản chuỗi thể hiện một nhóm phần tử không có quan hệ trước–sau hoặc bao hàm theo thứ tự đang xét.

### Ví dụ phản chuỗi trong tập lũy thừa

Với \(U=\{1,2,3\}\), tập:

\[
A=\{\{1\},\{2\},\{3\}\}
\]

là phản chuỗi theo quan hệ bao hàm. Không tập đơn nào trong ba tập trên là tập con của tập đơn còn lại.

Tập:

\[
B=\{\{1,2\},\{1,3\},\{2,3\}\}
\]

cũng là phản chuỗi. Ba tập đều có hai phần tử và không tập nào bao hàm tập nào.

Ngược lại, tập \(\{\{1\},\{1,2\}\}\) không phải phản chuỗi vì \(\{1\}\subseteq\{1,2\}\).

### Ví dụ phản chuỗi trong quan hệ chia hết

Trong \(D=\{1,2,3,6\}\), tập:

\[
A=\{2,3\}
\]

là phản chuỗi vì \(2\nmid3\) và \(3\nmid2\).

Một phản chuỗi có thể có một phần tử. Tập đơn luôn là phản chuỗi vì không tồn tại cặp phần tử phân biệt nào cần kiểm tra.

## 5. Hình biểu diễn Hasse: nhìn chuỗi và phản chuỗi

**Biểu đồ Hasse** (Hasse diagram) biểu diễn một poset bằng các đỉnh và cạnh bao phủ. Nếu \(x\prec y\) và không có phần tử \(z\) nằm giữa theo thứ tự, ta vẽ cạnh từ \(x\) lên \(y\). Ta thường bỏ vòng tự nối và các cạnh có thể suy ra từ tính bắc cầu để hình gọn hơn.

Với các ước dương của 6 theo quan hệ chia hết, biểu đồ Hasse là:

```mermaid
flowchart BT
    one["1"] --> two["2"]
    one --> three["3"]
    two --> six["6"]
    three --> six
```

Trong hình:

- \(\{1,2,6\}\) là một chuỗi.
- \(\{1,3,6\}\) cũng là một chuỗi.
- \(\{2,3\}\) là một phản chuỗi.
- Đỉnh 2 và 3 không có đường đi lên từ đỉnh này đến đỉnh kia, nên chúng không so sánh được.

Trong biểu đồ Hasse, nếu có một đường đi hướng lên từ \(x\) đến \(y\), thì \(x\preceq y\). Nếu không có đường đi theo hướng nào giữa hai đỉnh phân biệt, chúng không so sánh được. Cần nhớ rằng một chuỗi có thể bỏ qua các đỉnh trung gian; các phần tử trong chuỗi chỉ cần so sánh được, không bắt buộc phải nối trực tiếp bằng cạnh Hasse.

## 6. Chuỗi cực đại và chuỗi lớn nhất

Hai khái niệm này dễ bị nhầm:

- Một **chuỗi cực đại** (maximal chain) là chuỗi không thể thêm phần tử nào khác của \(P\) mà vẫn giữ tính chất chuỗi.
- Một **chuỗi lớn nhất** (maximum chain) là chuỗi có số phần tử lớn nhất trong tất cả các chuỗi của poset.

Mọi chuỗi lớn nhất đều là chuỗi cực đại, nhưng một chuỗi cực đại không nhất thiết là chuỗi lớn nhất.

### Ví dụ

Xét poset \(P=\{a,b,c\}\), trong đó \(a\prec b\), còn \(c\) không so sánh được với \(a\) và \(b\).

- Chuỗi \(\{a,b\}\) là chuỗi lớn nhất vì có 2 phần tử.
- Chuỗi \(\{c\}\) là chuỗi cực đại: không thể thêm \(a\) hoặc \(b\) vì chúng không so sánh được với \(c\).
- Nhưng \(\{c\}\) không phải chuỗi lớn nhất vì có kích thước 1, nhỏ hơn chuỗi \(\{a,b\}\).

Vì vậy, “cực đại” mô tả việc không thể mở rộng thêm theo quan hệ bao hàm, còn “lớn nhất” mô tả kích thước tối ưu trên toàn bộ poset.

## 7. Phản chuỗi cực đại và phản chuỗi lớn nhất

Tương tự, ta phân biệt:

- **Phản chuỗi cực đại** (maximal antichain): không thể thêm phần tử nào của \(P\) mà vẫn giữ tính chất phản chuỗi.
- **Phản chuỗi lớn nhất** (maximum antichain): phản chuỗi có số phần tử lớn nhất trong poset.

Một phản chuỗi lớn nhất luôn cực đại, nhưng phản chuỗi cực đại có thể nhỏ hơn phản chuỗi lớn nhất.

### Ví dụ

Xét poset \(Q=\{a,b,t\}\), trong đó \(a\) và \(b\) không so sánh được, còn \(a\prec t\) và \(b\prec t\).

- \(\{a,b\}\) là phản chuỗi có 2 phần tử và là phản chuỗi lớn nhất.
- \(\{t\}\) là phản chuỗi cực đại vì \(t\) so sánh được với cả \(a\) và \(b\), nên không thể thêm phần tử nào.
- \(\{t\}\) không phải phản chuỗi lớn nhất vì chỉ có một phần tử.

Khi đề bài hỏi “một phản chuỗi cực đại”, không được tự hiểu là “phản chuỗi có nhiều phần tử nhất”.

## 8. Chiều cao và chiều rộng của poset hữu hạn

Với một poset hữu hạn \(P\):

- **Chiều cao** (height), ký hiệu \(h(P)\), là số phần tử trong một chuỗi lớn nhất.
- **Chiều rộng** (width), ký hiệu \(w(P)\), là số phần tử trong một phản chuỗi lớn nhất.

Trong bài học này, ta đo độ dài chuỗi bằng **số phần tử**, không phải số cạnh. Một số tài liệu dùng quy ước khác, nên khi đọc kết quả cần kiểm tra định nghĩa.

Với poset các ước của 6 theo quan hệ chia hết:

\[
D=\{1,2,3,6\},
\]

chuỗi lớn nhất có thể là \(\{1,2,6\}\), gồm 3 phần tử, nên:

\[
h(D)=3.
\]

Phản chuỗi lớn nhất là \(\{2,3\}\), gồm 2 phần tử, nên:

\[
w(D)=2.
\]

Chiều cao cho biết chuỗi phụ thuộc dài nhất; chiều rộng cho biết số phần tử lớn nhất có thể cùng nằm trong một phản chuỗi.

### Cận đơn giản cho kích thước poset

Nếu \(P\) hữu hạn, mọi phần tử của một chuỗi lớn nhất và một phản chuỗi lớn nhất đều thuộc \(P\). Do đó:

\[
h(P)\leq |P|,\qquad w(P)\leq |P|.
\]

Ngoài ra, một chuỗi có nhiều nhất một phần tử thuộc một phản chuỗi, vì mọi hai phần tử trong chuỗi đều so sánh được, còn mọi hai phần tử phân biệt trong phản chuỗi phải không so sánh được. Từ đó:

\[
|C\cap A|\leq1
\]

với mọi chuỗi \(C\) và phản chuỗi \(A\).

## 9. Phân hoạch thành chuỗi và định lý Dilworth

Một **phân hoạch thành chuỗi** của poset \(P\) là cách chia toàn bộ phần tử của \(P\) thành các chuỗi đôi một rời nhau. Mỗi phần tử phải xuất hiện trong đúng một chuỗi.

**Định lý Dilworth** phát biểu: với mọi poset hữu hạn, số chuỗi ít nhất cần có để phân hoạch \(P\) bằng chiều rộng của \(P\).

Nếu \(w(P)\) là chiều rộng, thì:

\[
\text{số chuỗi tối thiểu trong một phân hoạch}=w(P).
\]

Ý nghĩa trực quan: nếu có một phản chuỗi gồm \(w\) phần tử, không một chuỗi nào có thể chứa hai phần tử trong phản chuỗi đó. Vì vậy cần ít nhất \(w\) chuỗi để bao phủ toàn bộ poset. Định lý Dilworth khẳng định có thể phân hoạch thành đúng số chuỗi đó.

### Ví dụ với các ước của 6

Với \(D=\{1,2,3,6\}\), chiều rộng là 2 vì phản chuỗi lớn nhất \(\{2,3\}\) có hai phần tử.

Ta có phân hoạch thành hai chuỗi:

\[
C_1=\{1,2,6\},\qquad C_2=\{3\}.
\]

Hai chuỗi rời nhau và hợp của chúng là \(D\). Không thể chỉ dùng một chuỗi vì 2 và 3 không so sánh được. Do đó số chuỗi tối thiểu là 2, đúng bằng chiều rộng.

## 10. Phân hoạch thành phản chuỗi và định lý Mirsky

Tương tự, một **phân hoạch thành phản chuỗi** chia toàn bộ phần tử của poset thành các phản chuỗi đôi một rời nhau.

**Định lý Mirsky** phát biểu: với mọi poset hữu hạn, số phản chuỗi ít nhất cần có để phân hoạch \(P\) bằng chiều cao của \(P\).

Nếu \(h(P)\) là chiều cao, thì:

\[
\text{số phản chuỗi tối thiểu trong một phân hoạch}=h(P).
\]

Lý do về mặt cấu trúc là một chuỗi có \(h(P)\) phần tử lớn nhất không thể có hai phần tử cùng nằm trong một phản chuỗi. Vì vậy cần ít nhất \(h(P)\) phản chuỗi. Định lý bảo đảm tồn tại một phân hoạch đạt đúng cận đó.

Với các ước của 6, chiều cao là 3. Ta có thể phân hoạch thành:

\[
A_1=\{1\},\qquad A_2=\{2,3\},\qquad A_3=\{6\}.
\]

Mỗi nhóm là phản chuỗi và ba nhóm phủ toàn bộ \(D\). Do đó cần đúng 3 phản chuỗi, bằng chiều cao của poset.

## 11. Phản chuỗi trong tập lũy thừa và định lý Sperner

Một ví dụ quan trọng là poset tập lũy thừa của tập \(n\) phần tử, với quan hệ bao hàm. Các tập con có cùng số phần tử tạo thành một phản chuỗi: nếu \(A\) và \(B\) khác nhau nhưng \(|A|=|B|\), thì không thể \(A\subseteq B\) hoặc \(B\subseteq A\).

Tập tất cả các tập con có đúng \(k\) phần tử có kích thước:

\[
\binom{n}{k}.
\]

**Định lý Sperner** cho biết phản chuỗi lớn nhất trong poset tập lũy thừa có \(n\) phần tử có kích thước:

\[
\max_{0\leq k\leq n}\binom{n}{k}
=\binom{n}{\lfloor n/2\rfloor}.
\]

Nói cách khác, tầng gồm các tập con có kích thước gần \(n/2\) tạo ra một phản chuỗi lớn nhất.

### Ví dụ với tập ba phần tử

Với \(U=\{1,2,3\}\), các tập con có đúng một phần tử là:

\[
A_1=\{\{1\},\{2\},\{3\}\}.
\]

Đây là phản chuỗi có 3 phần tử. Các tập con có đúng hai phần tử cũng tạo phản chuỗi:

\[
A_2=\{\{1,2\},\{1,3\},\{2,3\}\}.
\]

Định lý Sperner cho biết kích thước phản chuỗi lớn nhất là:

\[
\binom{3}{\lfloor3/2\rfloor}
=\binom{3}{1}=3.
\]

Ví dụ này minh họa cách đếm các tập con kết hợp với quan hệ bao hàm để tìm phản chuỗi lớn nhất.

## 12. Ứng dụng trong khoa học máy tính

Chuỗi và phản chuỗi giúp phân tích những cấu trúc có thứ tự bộ phận, đặc biệt là quan hệ phụ thuộc và tính song song.

### Lập lịch tác vụ có phụ thuộc

Giả sử một dự án có các tác vụ và quan hệ \(a\preceq b\) nghĩa là tác vụ \(a\) phải hoàn thành trước hoặc không muộn hơn tác vụ \(b\). Các tác vụ nằm trên cùng một chuỗi tạo thành một chuỗi phụ thuộc có thứ tự. Các tác vụ trong một phản chuỗi không phụ thuộc nhau theo quan hệ đang xét.

Ví dụ, nếu:

\[
Build\prec Test\prec Deploy
\]

thì ba tác vụ tạo thành chuỗi. Nếu hai tác vụ GenerateDocs và RunStaticAnalysis không có quan hệ phụ thuộc theo cả hai hướng, chúng có thể thuộc cùng một phản chuỗi.

Phản chuỗi biểu diễn các tác vụ không bị ràng buộc thứ tự với nhau. Điều đó tạo khả năng chạy song song, nhưng chưa bảo đảm chúng thực sự chạy đồng thời: tài nguyên, giới hạn số worker, khóa dùng chung hoặc ràng buộc khác vẫn có thể ngăn việc thực thi song song.

Nếu mọi tác vụ có thời lượng bằng nhau và có đủ tài nguyên, chiều cao của poset phụ thuộc là cận dưới cho số lượt thực thi tuần tự cần thiết. Trong mô hình lý tưởng này, có thể lập lịch theo các tầng thứ tự để đạt số lượt bằng chiều cao. Nếu thời lượng khác nhau hoặc tài nguyên hạn chế, chiều cao vẫn là một thông tin cấu trúc hữu ích nhưng chưa đủ để xác định thời gian hoàn thành tối ưu.

### Phiên bản và cấu hình theo quan hệ bao hàm

Xét các tập tính năng được bật của một sản phẩm. Quan hệ thứ tự là bao hàm: cấu hình \(A\preceq B\) khi mọi tính năng bật trong \(A\) cũng được bật trong \(B\).

Hai cấu hình \(\{search\}\) và \(\{export\}\) không so sánh được vì mỗi cấu hình có một tính năng mà cấu hình kia không có. Chúng tạo thành phản chuỗi. Cấu hình \(\{search\}\) và \(\{search,export\}\) so sánh được vì cấu hình đầu là tập con của cấu hình sau.

Cách nhìn này hữu ích khi phân tích tập cấu hình, quyền truy cập, tập tính năng hoặc các tập thuộc tính tích lũy theo phiên bản.

### Phân tích mức độ song song

Chiều rộng cho biết kích thước lớn nhất của một nhóm tác vụ đôi một không phụ thuộc theo quan hệ thứ tự đã mô hình hóa. Nó có thể gợi ý mức độ song song tiềm năng. Để chuyển thành số worker cần thiết hoặc thời gian thực tế, vẫn phải xét thời lượng tác vụ và giới hạn tài nguyên.

## 13. Cách kiểm tra một chuỗi hoặc phản chuỗi

Với poset hữu hạn được cho bằng quan hệ hoặc biểu đồ Hasse, có thể kiểm tra theo quy trình:

1. **Xác định quan hệ thứ tự.** Ghi rõ ký hiệu và ý nghĩa của \(x\preceq y\).
2. **Liệt kê các cặp so sánh được.** Dùng quan hệ trực tiếp và tính bắc cầu để tìm mọi cặp có thứ tự.
3. **Kiểm tra chuỗi.** Với mỗi cặp phần tử phân biệt trong tập ứng viên, phải có một hướng so sánh.
4. **Kiểm tra phản chuỗi.** Với mỗi cặp phần tử phân biệt, cả hai hướng so sánh đều phải không đúng.
5. **Tìm cực đại hoặc lớn nhất.** Muốn kiểm tra cực đại, xem có thể thêm phần tử nào không; muốn kiểm tra lớn nhất, so sánh kích thước với mọi chuỗi hoặc phản chuỗi khác.
6. **Tính chiều cao và chiều rộng.** Tìm kích thước lớn nhất của chuỗi và phản chuỗi tương ứng.

Nếu poset được cho bằng ma trận quan hệ, cần bảo đảm ma trận thể hiện đầy đủ thứ tự bắc cầu hoặc phải tính bao đóng bắc cầu trước khi kết luận hai phần tử không so sánh được. Trong biểu đồ Hasse, một đường đi lên biểu thị khả năng so sánh; không có đường đi giữa hai đỉnh phân biệt theo cả hai hướng biểu thị chúng không so sánh được.

## 14. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| Cho rằng mọi cặp phần tử trong poset đều so sánh được | Đó là tính chất của thứ tự toàn phần; poset chỉ yêu cầu thứ tự bộ phận. |
| Nghĩ phần tử không so sánh được là hai phần tử bằng nhau | Với hai phần tử khác nhau, không so sánh được nghĩa là không có quan hệ theo cả hai hướng. |
| Xem chuỗi là một đường đi chỉ gồm các cạnh Hasse | Các phần tử của chuỗi chỉ cần so sánh được; có thể có phần tử trung gian không thuộc chuỗi. |
| Cho rằng phản chuỗi là một chuỗi theo thứ tự ngược | Phản chuỗi yêu cầu mọi cặp phần tử phân biệt đều không so sánh được. |
| Đồng nhất cực đại với lớn nhất | Cực đại nghĩa là không thể mở rộng; lớn nhất nghĩa là có kích thước tối ưu toàn cục. |
| Cho rằng mọi tác vụ trong phản chuỗi chắc chắn chạy đồng thời | Phản chuỗi chỉ thể hiện không có phụ thuộc thứ tự trong mô hình; tài nguyên và ràng buộc khác vẫn có thể hạn chế song song. |
| Đếm chiều cao bằng số cạnh thay vì số phần tử | Trong bài này chiều cao là số phần tử trong chuỗi lớn nhất; luôn nêu rõ quy ước. |
| Dùng định lý Dilworth cho poset vô hạn mà không kiểm tra giả thiết | Các phát biểu trong bài áp dụng cho poset hữu hạn; trường hợp vô hạn cần điều kiện và dạng định lý thích hợp. |

## 15. Tự kiểm tra

**Câu 1.** Trong poset các ước dương của 6 theo quan hệ chia hết, hai phần tử 2 và 3 có so sánh được không?

**Gợi ý:** Không. \(2\nmid3\) và \(3\nmid2\), nên \(2\parallel3\).

**Câu 2.** Với quan hệ bao hàm trên \(\mathcal{P}(\{1,2,3\})\), tập \(\{\{1\},\{2\},\{3\}\}\) là chuỗi hay phản chuỗi?

**Gợi ý:** Là phản chuỗi vì không tập đơn nào là tập con của tập đơn khác.

**Câu 3.** Một chuỗi cực đại có nhất thiết là chuỗi lớn nhất không?

**Gợi ý:** Không. Chuỗi cực đại không thể thêm phần tử; chuỗi lớn nhất có kích thước lớn nhất trên toàn poset.

**Câu 4.** Trong poset các ước của 6, chiều cao và chiều rộng lần lượt là bao nhiêu?

**Gợi ý:** Chuỗi lớn nhất như \(\{1,2,6\}\) có 3 phần tử; phản chuỗi lớn nhất \(\{2,3\}\) có 2 phần tử. Do đó \(h=3\), \(w=2\).

**Câu 5.** Định lý Dilworth liên hệ chiều rộng với đại lượng nào?

**Gợi ý:** Chiều rộng bằng số chuỗi ít nhất cần để phân hoạch một poset hữu hạn.

**Câu 6.** Trong một mô hình phụ thuộc tác vụ, hai tác vụ không so sánh được có chắc chắn chạy đồng thời không?

**Gợi ý:** Không. Chúng không bị ràng buộc thứ tự theo mô hình, nhưng thời lượng, tài nguyên và các ràng buộc ngoài mô hình vẫn có thể ngăn chạy đồng thời.

## 16. Kết nối với các chủ đề tiếp theo

Chuỗi và phản chuỗi cho thấy một thứ tự bộ phận có thể chứa cả những quan hệ phụ thuộc lẫn những cặp phần tử không có thứ tự tương đối. Chiều cao đo chuỗi dài nhất; chiều rộng đo phản chuỗi lớn nhất. Định lý Dilworth và Mirsky liên hệ hai đại lượng này với cách phân hoạch poset thành các nhóm có cấu trúc đơn giản hơn.

Trong khoa học máy tính, các khái niệm này hỗ trợ mô hình hóa phụ thuộc tác vụ, phân tích khả năng song song, tổ chức cấu hình và hiểu cấu trúc bao hàm. Khi giải một bài toán, hãy luôn xác định quan hệ thứ tự trước; sau đó mới kết luận hai phần tử có so sánh được hay không, một tập có phải chuỗi hay phản chuỗi, và kích thước lớn nhất của các cấu trúc đó.
