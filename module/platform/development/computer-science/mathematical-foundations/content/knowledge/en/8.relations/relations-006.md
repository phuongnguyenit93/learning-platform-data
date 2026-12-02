# Tính bắc cầu và cách kiểm tra

Nếu một tác vụ phải hoàn thành trước tác vụ thứ hai, và tác vụ thứ hai phải hoàn thành trước tác vụ thứ ba, ta thường muốn suy ra quan hệ trước–sau giữa tác vụ đầu và tác vụ cuối. Nhưng không phải mọi quan hệ đều cho phép suy luận kiểu này. Hai người có một người quen chung chưa chắc quen nhau.

Bài học thuộc chương **Quan hệ**, trong nền tảng toán học cho khoa học máy tính. Mục tiêu là định nghĩa chính xác tính bắc cầu, chứng minh hoặc bác bỏ nó và kiểm tra trên các quan hệ hữu hạn. Ta sẽ nối cách nhìn bằng lượng từ, tập cặp, đường đi và ma trận để làm rõ điều kiện đang được kiểm tra.

## 1. Định nghĩa tính bắc cầu

Cho một quan hệ trên tập \(A\):

\[
R\subseteq A\times A.
\]

Quan hệ \(R\) có **tính bắc cầu** khi:

\[
\boxed{
\forall a,b,c\in A,\quad
(aRb\land bRc)\to aRc.
}
\]

Viết bằng tập cặp:

\[
(a,b)\in R\land(b,c)\in R
\quad\Longrightarrow\quad
(a,c)\in R.
\]

Ý nghĩa: mỗi đường gồm hai bước liên tiếp trong quan hệ phải có liên hệ trực tiếp từ đầu đến cuối.

```text
a --R--> b --R--> c

Tính bắc cầu yêu cầu: a --R--> c
```

Cả hai cạnh tiền đề phải nối qua **cùng một đối tượng \(b\)**. Có hai cặp bất kỳ trong quan hệ chưa đủ tạo nghĩa vụ bắc cầu.

### 1.1. Đây là yêu cầu cho mọi bộ ba

Không chỉ kiểm tra một bộ ba thuận tiện. Nếu có bất kỳ \((a,b,c)\) nào làm hai tiền đề đúng và kết luận sai, quan hệ không bắc cầu.

Định nghĩa cũng không yêu cầu phải có đường hai bước. Khi không có bộ ba thỏa hai tiền đề, điều kiện kéo theo đúng do không có trường hợp vi phạm.

## 2. Một ví dụ hữu hạn và một phản ví dụ

Cho \(A=\{1,2,3\}\).

### 2.1. Quan hệ bắc cầu

\[
R=\{(1,2),(2,3),(1,3)\}.
\]

Đường hai bước duy nhất là \(1\to2\to3\), và cặp đầu–cuối \((1,3)\) đã có trong \(R\). Không có đường hai bước khác vì không cạnh nào đi ra từ \(3\) hoặc đi vào \(1\).

Vậy \(R\) bắc cầu.

### 2.2. Quan hệ không bắc cầu

\[
S=\{(1,2),(2,3)\}.
\]

Ta có:

\[
(1,2)\in S,
\qquad
(2,3)\in S,
\]

nhưng:

\[
(1,3)\notin S.
\]

Bộ ba \((1,2,3)\) là một **nhân chứng vi phạm tính bắc cầu**.

Khi báo một quan hệ không bắc cầu, nên nêu đủ ba điều này. Chỉ nói “thiếu cặp \((1,3)\)” chưa đủ nếu chưa có hai cạnh tiền đề đòi hỏi cặp đó.

## 3. Không được yêu cầu ba đối tượng phân biệt

Định nghĩa lượng hóa mọi \(a,b,c\in A\), nên các đối tượng có thể trùng nhau.

Xét:

\[
A=\{1,2\},
\qquad
R=\{(1,2),(2,1)\}.
\]

Một người chỉ xét các bộ ba phân biệt có thể nghĩ không có gì cần kiểm tra. Nhưng:

\[
1R2\land2R1
\]

đòi \(1R1\), trong khi \((1,1)\notin R\). Vậy \(R\) không bắc cầu.

Tương tự, đường \(2\to1\to2\) đòi \((2,2)\).

### 3.1. Tính bắc cầu không mặc nhiên yêu cầu mọi vòng tự nối

Quan hệ ở mục 2.1 bắc cầu nhưng không chứa cặp \((1,1)\), \((2,2)\), \((3,3)\).

Một cặp tự nối chỉ bị đòi bởi tính bắc cầu khi có hai cạnh tiền đề phù hợp, chẳng hạn chu trình hai bước. Yêu cầu mọi \((a,a)\) phải có mặt thuộc tính phản xạ, là một tính chất riêng.

## 4. Ví dụ chứng minh trên miền vô hạn

### 4.1. Quan hệ không lớn hơn

Trên \(\mathbb R\), định nghĩa \(aRb\iff a\le b\).

Lấy \(a,b,c\in\mathbb R\) tùy ý. Nếu \(a\le b\) và \(b\le c\), tính chất thứ tự của số thực cho \(a\le c\). Do đó quan hệ bắc cầu.

Quan hệ nhỏ hơn \(<\) cũng bắc cầu: \(a<b\) và \(b<c\) kéo theo \(a<c\). Điều đó không làm nó phản xạ, vì \(a<a\) luôn sai.

### 4.2. Quan hệ chia hết trên số nguyên dương

Định nghĩa \(aRb\) khi \(a\mid b\). Nếu \(a\mid b\), có \(k\in\mathbb Z\) sao cho \(b=ak\). Nếu \(b\mid c\), có \(\ell\in\mathbb Z\) sao cho \(c=b\ell\).

Suy ra:

\[
c=b\ell=(ak)\ell=a(k\ell).
\]

Vì \(k\ell\in\mathbb Z\), ta có \(a\mid c\). Vậy quan hệ chia hết bắc cầu.

Chứng minh dùng các phần tử tùy ý và định nghĩa chia hết. Không cần thử mọi bộ ba số, điều không thể hoàn thành bằng một phép liệt kê hữu hạn trên miền vô hạn.

## 5. Những quan hệ trông gần nhau nhưng không bắc cầu

### 5.1. Khoảng cách không quá một đơn vị

Trên \(\mathbb Z\), đặt:

\[
aRb\iff |a-b|\le1.
\]

Ta có \(0R1\) và \(1R2\), nhưng \(0R2\) sai vì \(|0-2|=2>1\). Quan hệ không bắc cầu.

Việc mỗi bước chỉ thay đổi ít không bảo đảm đầu và cuối vẫn đủ gần.

### 5.2. Có kỹ năng chung

Giả sử:

- An chỉ có kỹ năng Java.
- Bình có Java và Python.
- Chi chỉ có Python.

Nếu \(xRy\) nghĩa là hai người có ít nhất một kỹ năng chung, thì An liên hệ với Bình, Bình liên hệ với Chi, nhưng An không liên hệ với Chi.

Hai liên hệ tiền đề có thể dựa trên hai kỹ năng khác nhau. Chúng không tạo được một kỹ năng chung cho hai đầu.

### 5.3. Khác nhau

Trên tập có ít nhất hai phần tử, quan hệ \(aRb\iff a\ne b\) không bắc cầu. Chọn \(a\ne b\):

\[
aRb\land bRa
\]

nhưng \(aRa\) sai. Phản ví dụ dùng đối tượng đầu và cuối trùng nhau.

## 6. Tiêu chuẩn bằng phép hợp thành: R² nằm trong R

Với quy ước đi quan hệ bên phải trước, đặt:

\[
R^2=R\circ R.
\]

Theo định nghĩa hợp thành:

\[
(a,c)\in R^2
\iff
\exists b\in A,\quad aRb\land bRc.
\]

Vì vậy:

\[
\boxed{R\text{ bắc cầu}\iff R^2\subseteq R.}
\]

**Chiều thuận:** nếu \((a,c)\in R^2\), có nhân chứng \(b\) tạo hai bước; tính bắc cầu cho \((a,c)\in R\).

**Chiều ngược:** nếu \(aRb\) và \(bRc\), thì \((a,c)\in R^2\); bao hàm \(R^2\subseteq R\) cho \(aRc\).

### 6.1. Không được thay bao hàm bằng đẳng thức

Tính bắc cầu chỉ cần:

\[
R^2\subseteq R,
\]

không yêu cầu \(R^2=R\).

Ví dụ, trên \(A=\{1,2\}\), quan hệ \(R=\{(1,2)\}\) không có đường hai bước, nên:

\[
R^2=\varnothing\subseteq R.
\]

Quan hệ bắc cầu nhưng \(R^2\ne R\).

Nếu \(R\) vừa phản xạ vừa bắc cầu, khi đó có thêm \(R\subseteq R^2\): với \(aRc\), dùng \(aRa\) làm bước đầu rồi \(aRc\) làm bước sau. Khi ấy mới suy ra \(R^2=R\).

## 7. Kiểm tra trực tiếp trên quan hệ hữu hạn

Với tập \(A\) hữu hạn và tập cặp \(R\), có thể duyệt mọi bộ ba:

```text
function check_transitive(A, R):
    for each a in A:
        for each b in A:
            if (a, b) is in R:
                for each c in A:
                    if (b, c) is in R and (a, c) is not in R:
                        return false, (a, b, c)

    return true, no_witness
```

Thuật toán không loại các trường hợp \(a=b\), \(b=c\) hoặc \(a=c\).

### 7.1. Vì sao kết quả Sai đáng tin cậy?

Chỉ trả Sai khi đã có:

\[
(a,b)\in R,
\quad(b,c)\in R,
\quad(a,c)\notin R.
\]

Bộ ba trả kèm chính là nhân chứng làm định nghĩa bắc cầu thất bại.

### 7.2. Vì sao kết quả Đúng đủ kết luận?

Nếu thuật toán đi hết, mọi bộ ba trong \(A^3\) đã được xem xét. Không bộ ba nào có hai tiền đề đúng và kết luận sai. Do đó, điều kiện phổ dụng của tính bắc cầu đúng.

Đây là kiểm tra đầy đủ vì miền hữu hạn đã được duyệt hết. Chỉ kiểm tra một số bộ ba mẫu không có bảo đảm tương tự.

### 7.3. Số trường hợp phải xét

Nếu \(|A|=n\), có \(n^3\) bộ ba. Với phép kiểm tra thành viên có chi phí hằng số, cách duyệt này có thời gian chặn trên \(O(n^3)\); có thể dừng sớm khi gặp vi phạm.

Một cách khác là duyệt các cặp cạnh có thể nối nhau và kiểm tra cạnh đầu–cuối. Dù chọn cách tổ chức nào, điều kiện toán học vẫn là \(R^2\subseteq R\).

## 8. Kiểm tra bằng ma trận Boolean

Đánh số các phần tử \(A=\{a_1,\ldots,a_n\}\). Ma trận quan hệ \(M\) được định nghĩa:

\[
M[i,j]=1\iff(a_i,a_j)\in R.
\]

Ma trận Boolean của đường hai bước có ô:

\[
M^{[2]}[i,k]
=\bigvee_{j=1}^{n}(M[i,j]\land M[j,k]).
\]

Ký hiệu \(M^{[2]}\) ở đây nhấn mạnh dùng phép nhân Boolean: “và” để nối cạnh, “hoặc” để chọn một trung gian.

Quan hệ bắc cầu khi và chỉ khi:

\[
\forall i,k,\quad M^{[2]}[i,k]\le M[i,k],
\]

với thứ tự \(0<1\). Mọi ô có đường hai bước phải đã là ô \(1\) trong ma trận quan hệ.

### Ví dụ

Với \(R=\{(1,2),(2,3),(1,3)\}\):

\[
M=
\begin{pmatrix}
0&1&1\\
0&0&1\\
0&0&0
\end{pmatrix},
\qquad
M^{[2]}=
\begin{pmatrix}
0&0&1\\
0&0&0\\
0&0&0
\end{pmatrix}.
\]

Ô \((1,3)\) của ma trận hai bước bằng \(1\), và ô tương ứng trong \(M\) đã bằng \(1\). Không có vi phạm.

Nếu bỏ cặp \((1,3)\) khỏi \(R\), ô này trong \(M\) trở thành \(0\), trong khi đường \(1\to2\to3\) vẫn tồn tại. Điều kiện bắc cầu thất bại.

Nếu dùng phép nhân ma trận số nguyên thông thường trên ma trận \(0,1\), ô kết quả đếm số trung gian nối được. Chỉ cần ô đó dương để biết có đường hai bước; giá trị đếm không phải trực tiếp giá trị Boolean của quan hệ.

## 9. Cách nhìn bằng đường đi dài hơn

Nếu \(R\) bắc cầu và có một đường gồm \(k\ge1\) cạnh:

\[
a_0Ra_1,
\quad a_1Ra_2,
\quad\ldots,
\quad a_{k-1}Ra_k,
\]

thì:

\[
a_0Ra_k.
\]

Có thể chứng minh theo độ dài đường:

- \(k=1\): cạnh đầu–cuối đã có trong giả thiết.
- Nếu kết quả đúng với \(k\) cạnh, đường \(k+1\) cạnh cho \(a_0Ra_k\) theo giả thiết quy nạp và \(a_kRa_{k+1}\) ở cạnh cuối. Tính bắc cầu cho \(a_0Ra_{k+1}\).

Vì vậy, kiểm tra điều kiện hai bước là đủ để bảo đảm có cạnh rút gọn cho mọi đường hữu hạn có độ dài dương.

### 9.1. Cạnh trực tiếp khác khả năng đi đến

Trong đồ thị có các cạnh \(1\to2\), \(2\to3\), quan hệ “có cạnh trực tiếp” không bắc cầu nếu thiếu \(1\to3\).

Quan hệ “có đường đi độ dài ít nhất một” lại bắc cầu: ghép hai đường hữu hạn tạo một đường hữu hạn. Hai quan hệ mô tả hai loại thông tin khác nhau.

Không nên kết luận quan hệ cạnh đã bắc cầu chỉ vì có thể đi qua nhiều cạnh để tới đích. Tính bắc cầu yêu cầu cặp đầu–cuối nằm trong chính quan hệ đang xét.

## 10. Kiểm tra tính chất khác với tạo bao đóng

Kiểm tra bắc cầu trả lời:

> Quan hệ hiện tại đã có mọi cặp đầu–cuối bắt buộc chưa?

Tạo **bao đóng bắc cầu** trả lời:

> Cần bổ sung những cặp nào để có một quan hệ bắc cầu chứa quan hệ ban đầu và không thêm quá mức cần thiết?

Một cách mô tả bao đóng là quan hệ chứa các cặp nối được bằng một đường độ dài ít nhất một.

Ví dụ, từ:

\[
1\to2,\qquad2\to3,\qquad3\to4,
\]

cần thêm:

\[
1\to3,\qquad2\to4,\qquad1\to4.
\]

Chỉ thêm một cặp vi phạm đầu tiên chưa chắc đã sửa xong toàn bộ quan hệ. Những cặp mới có thể tạo thêm đường hai bước cần xem xét.

Nếu còn muốn tính phản xạ, phải bổ sung các cặp \((a,a)\) cho mọi \(a\in A\). Bao đóng bắc cầu theo đường độ dài dương không tự chứa vòng tự nối cho một đỉnh không nằm trên chu trình.

## 11. Các trường hợp biên và tính chất độc lập

### 11.1. Quan hệ rỗng luôn bắc cầu

Không có hai cạnh tiền đề, nên không có bộ ba vi phạm:

\[
\varnothing^2=\varnothing\subseteq\varnothing.
\]

Điều này đúng trên mọi tập \(A\), kể cả \(A=\varnothing\).

### 11.2. Quan hệ chỉ có các cặp tự nối bắc cầu

Với \(R\subseteq\{(a,a)\mid a\in A\}\), hai cạnh nối nhau nếu có chỉ đi qua cùng một phần tử. Cạnh đầu–cuối đã có. Tuy nhiên, \(R\) không nhất thiết phản xạ trên toàn \(A\) nếu thiếu vòng tại một phần tử.

### 11.3. Quan hệ đầy đủ bắc cầu

Với \(R=A\times A\), mọi cặp đầu–cuối đều có mặt, nên mọi nghĩa vụ bắc cầu được đáp ứng.

### 11.4. Thêm cạnh có thể làm mất tính bắc cầu

Từ quan hệ rỗng bắc cầu trên \(\{1,2,3\}\), thêm hai cặp \((1,2),(2,3)\) nhưng chưa thêm \((1,3)\) sẽ tạo một quan hệ không bắc cầu.

Ngược lại, thêm \((1,3)\) vào quan hệ hai cặp đó lại làm nó bắc cầu. Vì vậy, không thể suy tính bắc cầu chỉ từ việc một quan hệ lớn hơn hay nhỏ hơn quan hệ khác.

### 11.5. Bắc cầu khác phản xạ và đối xứng

Một quan hệ có thể bắc cầu mà không phản xạ, như \(<\). Một quan hệ có thể phản xạ và đối xứng mà không bắc cầu, như \(|a-b|\le1\) trên số nguyên.

Muốn kết luận quan hệ tương đương, cần kiểm tra đầy đủ phản xạ, đối xứng và bắc cầu. Một hoặc hai tính chất không tự bảo đảm tính chất còn lại.

## 12. Quy trình kiểm tra một quan hệ cụ thể

1. Xác định tập \(A\) và toàn bộ định nghĩa của \(R\).
2. Viết đúng điều kiện \((aRb\land bRc)\to aRc\).
3. Nếu muốn chứng minh, lấy bộ ba tùy ý và dùng các giả thiết để suy ra cặp đầu–cuối.
4. Nếu muốn bác bỏ, tìm hai cạnh nối nhau nhưng thiếu cạnh đầu–cuối.
5. Với quan hệ hữu hạn, duyệt đủ các bộ ba hoặc tính \(R^2\) rồi kiểm tra bao hàm.
6. Bao gồm các bộ ba có đối tượng lặp và các trường hợp rỗng.
7. Nếu phát hiện vi phạm, báo bộ ba cụ thể để có thể kiểm chứng.

Với miền vô hạn, kiểm tra một phần hữu hạn có thể tìm được phản ví dụ nhưng không đủ tự chứng minh tính bắc cầu trên toàn miền. Khi không có phản ví dụ, vẫn cần một lập luận tổng quát hoặc một cách kiểm tra đầy đủ được chứng minh phù hợp.

## 13. Bài tập có lời giải

### Bài 1: Tìm nhân chứng vi phạm

Trên \(A=\{a,b,c\}\), cho \(R=\{(a,b),(b,c)\}\). Vì sao \(R\) không bắc cầu?

**Lời giải:** \((a,b)\) và \((b,c)\) có mặt, nhưng \((a,c)\) không có. Bộ ba \((a,b,c)\) làm hai tiền đề đúng và kết luận sai.

### Bài 2: Bộ ba có lặp

Trên \(A=\{a,b\}\), cho \(R=\{(a,b),(b,a)\}\). Chỉ xét ba đối tượng phân biệt có đủ không?

**Lời giải:** không. Bộ ba \((a,b,a)\) đòi \((a,a)\), nhưng cặp ấy thiếu. Quan hệ không bắc cầu dù miền chỉ có hai phần tử.

### Bài 3: Quan hệ không có đường hai bước

Trên \(A=\{1,2,3\}\), cho \(R=\{(1,2)\}\). Quan hệ có bắc cầu không?

**Lời giải:** có. Không có cạnh bắt đầu từ \(2\), nên không có hai cạnh nối nhau. Ta có \(R^2=\varnothing\subseteq R\).

### Bài 4: Có cần R² = R không?

Một người cho rằng \(R^2\ne R\) đủ kết luận \(R\) không bắc cầu. Hãy bác bỏ.

**Lời giải:** quan hệ ở bài 3 có \(R^2=\varnothing\ne R\) nhưng vẫn bắc cầu. Tiêu chuẩn đúng là \(R^2\subseteq R\).

### Bài 5: Một phần tử cô lập

Trên \(A=\{1,2,3\}\), cho \(R=\{(1,1),(1,2),(2,2)\}\). Quan hệ có bắc cầu không? Có phản xạ trên \(A\) không?

**Lời giải:** có bắc cầu: các đường nối trong \(\{1,2\}\) đều có cạnh đầu–cuối, còn \(3\) không tạo đường nào. Không phản xạ trên toàn \(A\) vì thiếu \((3,3)\).

### Bài 6: Khoảng cách giới hạn

Trên \(\mathbb Z\), đặt \(aRb\iff |a-b|\le2\). Tìm một phản ví dụ cho tính bắc cầu.

**Lời giải:** \(0R2\) và \(2R4\), nhưng \(0R4\) sai vì \(4>2\). Bộ ba \((0,2,4)\) là nhân chứng.

### Bài 7: Thêm một cặp đã đủ chưa?

Từ các cạnh \(1\to2\), \(2\to3\), \(3\to4\), thêm \(1\to3\) đã bảo đảm bắc cầu chưa?

**Lời giải:** chưa. Đường \(2\to3\to4\) vẫn đòi \(2\to4\), và đường \(1\to3\to4\) đòi \(1\to4\). Phải kiểm tra toàn bộ quan hệ sau khi thêm.

### Bài 8: Chi phí kiểm tra

Nếu quan hệ được lưu bằng ma trận Boolean trên tập \(n\) phần tử, tại sao cách duyệt mọi bộ ba có chặn thời gian \(O(n^3)\)?

**Lời giải:** có \(n^3\) bộ ba chỉ số và mỗi lần kiểm tra đọc một số cố định các ô ma trận. Dừng sớm có thể giúp một đầu vào cụ thể, nhưng chặn trên của cách duyệt vẫn là bậc ba.

## 14. Điều cần giữ khi kiểm tra bắc cầu

Tính bắc cầu yêu cầu mọi đường hai bước trong quan hệ có cặp đầu–cuối ngay trong chính quan hệ đó. Tiêu chuẩn tương đương là \(R^2\subseteq R\), và một phản ví dụ phải chỉ rõ hai cặp có mặt cùng một cặp bắt buộc bị thiếu.

Hãy xét cả đối tượng trùng nhau và các trường hợp không có đường nối. Với quan hệ hữu hạn, kiểm tra đầy đủ có thể trả một nhân chứng vi phạm; với miền vô hạn, chứng minh tổng quát cần đi từ bộ ba tùy ý và định nghĩa của quan hệ. Cách phân biệt này giúp tránh nhầm sự gần nhau, có liên hệ gián tiếp và tính bắc cầu thực sự.