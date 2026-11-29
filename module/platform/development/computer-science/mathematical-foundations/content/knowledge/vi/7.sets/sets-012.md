# Mô hình hóa dữ liệu và không gian trạng thái bằng tập hợp

Tập hợp giúp mô tả đối tượng nào được phép xuất hiện, bản ghi nào đang có và cấu hình nào thỏa yêu cầu của một hệ thống. Khi bổ sung các quy tắc chuyển trạng thái, ta có một mô hình để kiểm tra thao tác có hợp lệ hay không và tính chất nào được giữ sau mọi bước.

Ví dụ, trong một hệ thống mượn sách, tập dữ liệu phải phân biệt các bản sách vật lý. Một người có thể mượn nhiều bản, nhưng mỗi bản chỉ được gắn với nhiều nhất một người mượn tại một thời điểm. Câu nghiệp vụ đó có thể được chuyển thành một điều kiện chính xác trên tập các cặp người dùng–bản sách.

Bài học thuộc chương **Tập hợp**, kết nối ký hiệu toán học với mô hình dữ liệu, bất biến và tính đúng đắn của thao tác trong khoa học máy tính.

## 1. Bắt đầu từ đối tượng và ý nghĩa của sự bằng nhau

Trước khi chọn ký hiệu, cần xác định đối tượng mà mô hình quan tâm.

Trong một thư viện:

- Đầu sách là một tác phẩm hoặc một ấn bản được mô tả chung.
- Bản sách là một đơn vị vật lý cụ thể có thể được mượn.
- Người dùng là một tài khoản được nhận diện ổn định.

Nếu hai bản vật lý của cùng đầu sách được xem là cùng một phần tử, tập hợp sẽ làm mất thông tin rằng có hai bản để cho mượn. Nếu hai người có cùng tên hiển thị được xem là một phần tử, các lượt mượn của họ có thể bị ghép nhầm.

Vì vậy, mô hình nên ghi rõ tiêu chí nhận diện, chẳng hạn mã người dùng và mã bản sách. Ký hiệu \(u_1\ne u_2\) có nghĩa hai người dùng khác nhau theo tiêu chí đó, không nhất thiết có tên khác nhau.

### Tập hợp giữ thông tin gì?

Tập hợp giữ việc một đối tượng có xuất hiện hay không. Nó không giữ thứ tự hoặc số lần xuất hiện lặp lại.

Nếu cần số lượng từng loại sản phẩm, có thể dùng một hàm gán số lượng hoặc một đa tập. Nếu cần thứ tự sự kiện, phải giữ chỉ số thời gian hoặc cấu trúc dãy. Việc chọn tập hợp phải phù hợp với thông tin cần biểu diễn.

## 2. Miền dữ liệu và tích Descartes

Cho hai tập \(A,B\). Tích Descartes là:

\[
A\times B=\{(a,b):a\in A\land b\in B\}.
\]

Mỗi phần tử là một cặp có thứ tự. Vai trò của hai vị trí được định nghĩa trước.

Nếu \(U\) là tập người dùng và \(C\) là tập bản sách, một cặp:

\[
(u,c)\in U\times C
\]

có thể biểu diễn việc người dùng \(u\) đang mượn bản sách \(c\).

Một tập các lượt mượn hiện tại là:

\[
L\subseteq U\times C.
\]

Tập con của tích Descartes cũng được gọi là một quan hệ giữa hai miền.

### Bản ghi nhiều thuộc tính

Một bản ghi đơn hàng có thể được biểu diễn bằng một bộ:

\[
(id,customer,status,amount)
\in ID\times Customer\times Status\times Amount.
\]

Ví dụ:

\[
Status=\{\texttt{NEW},\texttt{PAID},\texttt{CANCELLED}\}.
\]

Tích Descartes mô tả những tổ hợp có thể biểu diễn từ các miền. Nó chưa tự bảo đảm mọi tổ hợp đều đúng nghiệp vụ. Một ràng buộc có thể tiếp tục giới hạn những bản ghi hoặc tập bản ghi được chấp nhận.

## 3. Tập bản ghi không tự bảo đảm tính duy nhất của khóa

Giả sử dữ liệu hiện tại được mô hình hóa bằng một tập bản ghi \(R\). Vì là tập, một bản ghi giống hệt không được giữ hai lần. Tuy nhiên, hai bản ghi có cùng mã mà khác thuộc tính vẫn là hai phần tử khác nhau.

Ví dụ:

```text
(17, An, NEW)
(17, An, PAID)
```

là hai bộ khác nhau, nên một tập có thể chứa cả hai. Nếu \(R\) được dùng cho trạng thái hiện tại và mã 17 chỉ được có một trạng thái, cần một ràng buộc khóa riêng.

Với bản ghi \((id,customer,status)\), có thể viết:

\[
\begin{aligned}
\forall id,c_1,c_2,s_1,s_2,\quad
&\bigl((id,c_1,s_1)\in R\land(id,c_2,s_2)\in R\bigr)\\
&\rightarrow(c_1=c_2\land s_1=s_2),
\end{aligned}
\]

với mỗi biến chạy trên miền thuộc tính tương ứng.

Nếu mục tiêu là lịch sử thay đổi, nhiều phiên bản cùng mã có thể có ý nghĩa. Khi đó cần thêm thông tin như phiên bản hoặc thời điểm và xác định lại khóa phù hợp. Trạng thái hiện tại và lịch sử là hai đối tượng mô hình khác nhau.

## 4. Trạng thái là một cấu hình dữ liệu

Một trạng thái có thể là một giá trị, một tập hoặc một bộ gồm nhiều thành phần.

Ví dụ:

\[
s=(ActiveUsers,Loans,Reservations).
\]

Mỗi thành phần có miền riêng:

\[
ActiveUsers\subseteq U,
\qquad Loans\subseteq U\times C.
\]

Không gian trạng thái là tập các cấu hình được xét. Nếu một thành phần là một tập con tùy ý của \(X\), miền của thành phần đó là tập lũy thừa:

\[
\mathcal P(X)=\{Y:Y\subseteq X\}.
\]

Chẳng hạn, nếu trạng thái chỉ gồm tập lượt mượn \(L\), không gian biểu diễn ban đầu có thể là:

\[
\mathcal S=\mathcal P(U\times C).
\]

Một trạng thái cụ thể là một phần tử \(L\in\mathcal S\). Một lượt mượn cụ thể lại là một phần tử \((u,c)\in L\). Phân biệt các mức này giúp tránh lẫn một bản ghi với toàn bộ cấu hình hệ thống.

## 5. Ràng buộc chọn ra những trạng thái hợp lệ

Cho điều kiện \(I(s)\) mô tả những ràng buộc cần thỏa. Tập trạng thái hợp lệ là:

\[
\mathcal V=\{s\in\mathcal S:I(s)\}.
\]

Các ràng buộc có thể gồm:

- Miền giá trị: trạng thái đơn hàng phải thuộc tập nhãn đã quy định.
- Tham chiếu: người dùng trong một lượt mượn phải thuộc \(U\).
- Tính duy nhất: một bản sách chỉ có nhiều nhất một người đang mượn.
- Giới hạn số lượng: một người được giữ nhiều nhất một số lượng bản nhất định.
- Quan hệ giữa các thành phần: tập bản có sẵn phải nhất quán với tập lượt mượn.

Một số điều đã được bảo đảm bằng cách chọn miền. Chẳng hạn, \(L\subseteq U\times C\) bảo đảm các cặp trong \(L\) dùng người dùng và bản sách thuộc đúng miền. Các điều khác cần một mệnh đề riêng.

Không nên xem mọi phần tử của không gian biểu diễn là trạng thái nghiệp vụ hợp lệ chỉ vì chương trình có thể lưu được nó.

## 6. Mô hình cụ thể: Các lượt mượn hiện tại

Cố định:

\[
U=\{An,Bình\},
\qquad
C=\{c_1,c_2\},
\]

trong đó \(c_1,c_2\) là hai bản sách khác nhau. Giả sử mọi người trong \(U\) được phép mượn mọi bản trong \(C\), và không có giới hạn số bản theo từng người trong mô hình này.

Trạng thái là \(L\subseteq U\times C\). Ràng buộc chính:

\[
I(L):\quad
\forall u,v\in U,\forall c\in C,
\bigl((u,c)\in L\land(v,c)\in L\bigr)\rightarrow u=v.
\]

Nó nói rằng nếu cùng một bản \(c\) xuất hiện trong hai lượt mượn hiện tại, người mượn phải là cùng một người.

Ví dụ:

\[
L_1=\{(An,c_1),(Bình,c_2)\}
\]

hợp lệ.

Tập:

\[
L_2=\{(An,c_1),(Bình,c_1)\}
\]

không hợp lệ vì bản \(c_1\) có hai người mượn khác nhau.

Còn:

\[
L_3=\{(An,c_1),(An,c_2)\}
\]

hợp lệ theo những quy ước đã nêu: một người được phép mượn cả hai bản. Nếu nghiệp vụ có thêm hạn mức, phải bổ sung ràng buộc và điều kiện thao tác tương ứng.

## 7. Dữ liệu suy ra từ một trạng thái

Từ \(L\), có thể định nghĩa tập bản đang được mượn:

\[
Borrowed(L)=\{c\in C:\exists u\in U,(u,c)\in L\}.
\]

Tập bản có sẵn là:

\[
Available(L)=C\setminus Borrowed(L).
\]

Tập bản một người \(u\) đang giữ là:

\[
Held(L,u)=\{c\in C:(u,c)\in L\}.
\]

Những tập này được suy từ trạng thái \(L\). Nếu trong một mô hình khác ta lưu cả \(L\) và tập bản có sẵn \(A\) như hai thành phần độc lập, cần thêm điều kiện nhất quán:

\[
A=C\setminus Borrowed(L).
\]

Điều đó tạo thêm nghĩa vụ cho mỗi thao tác cập nhật. Mô hình cần chỉ rõ thông tin nào là dữ liệu gốc và thông tin nào được định nghĩa từ dữ liệu đã có.

## 8. Chuyển trạng thái bằng tiền điều kiện và hậu trạng thái

Một thao tác nhận trạng thái hiện tại và tạo trạng thái mới. Có thể mô hình hóa các bước được phép bằng một quan hệ:

\[
T\subseteq\mathcal S\times\mathcal S.
\]

Nếu \((s,s')\in T\), có một bước chuyển được phép từ \(s\) sang \(s'\).

Với một thao tác xác định, có thể viết trực tiếp quy tắc tạo \(s'\) dưới một tiền điều kiện. Quan hệ tổng quát còn cho phép nhiều trạng thái kế tiếp khi hệ thống có lựa chọn hoặc có nhiều thao tác có thể thực hiện.

### 8.1. Mượn một bản sách

Thao tác \(Borrow(u,c)\) có tiền điều kiện:

\[
u\in U,
\qquad c\in C,
\qquad c\in Available(L).
\]

Hậu trạng thái:

\[
L'=L\cup\{(u,c)\}.
\]

Điều kiện có sẵn tương đương:

\[
\neg\exists v\in U,\ (v,c)\in L.
\]

### 8.2. Trả một bản sách

Thao tác \(Return(u,c)\) có tiền điều kiện:

\[
(u,c)\in L.
\]

Hậu trạng thái:

\[
L'=L\setminus\{(u,c)\}.
\]

Các quy tắc này mô tả thao tác thành công. Nếu hệ thống phải phản hồi thế nào khi yêu cầu không thỏa tiền điều kiện, hành vi đó cần được đặc tả thêm, chẳng hạn trả lỗi và giữ nguyên trạng thái.

### 8.3. Một diễn tiến cụ thể

| Bước | Yêu cầu | Kết quả theo mô hình |
|---|---|---|
| Ban đầu | Chưa có lượt mượn | \(L=\varnothing\) |
| 1 | An mượn \(c_1\) | \(L=\{(An,c_1)\}\) |
| 2 | Bình mượn \(c_1\) | Không thỏa điều kiện có sẵn |
| 3 | Bình mượn \(c_2\) | \(L=\{(An,c_1),(Bình,c_2)\}\) |
| 4 | An trả \(c_1\) | \(L=\{(Bình,c_2)\}\) |

Bảng phân biệt dữ liệu trạng thái với yêu cầu thao tác và điều kiện cho phép thực hiện yêu cầu đó.

## 9. Chứng minh thao tác bảo toàn ràng buộc

Muốn xem \(I\) là một bất biến, cần chứng minh:

1. Trạng thái ban đầu thỏa \(I\).
2. Mọi thao tác được phép, khi bắt đầu từ trạng thái thỏa \(I\), tạo trạng thái mới cũng thỏa \(I\).

### 9.1. Khởi tạo

Với \(L_0=\varnothing\), không có hai lượt mượn nào vi phạm tính duy nhất. Vì thế \(I(L_0)\) đúng.

### 9.2. Bảo toàn khi mượn

Giả sử \(I(L)\) đúng và \(Borrow(u,c)\) thỏa tiền điều kiện.

Trạng thái mới chỉ thêm cặp \((u,c)\). Các bản khác không nhận lượt mượn mới, nên tính duy nhất của chúng được giữ từ \(I(L)\).

Với bản \(c\), trước thao tác không có cặp \((v,c)\) nào trong \(L\), vì \(c\) có sẵn. Sau thao tác chỉ có cặp mới \((u,c)\). Do đó không xuất hiện hai người khác nhau cùng giữ \(c\).

Cặp mới thuộc \(U\times C\) theo tiền điều kiện, nên trạng thái mới vẫn có đúng miền biểu diễn. Vậy \(I(L')\) được giữ.

### 9.3. Bảo toàn khi trả

Thao tác trả chỉ loại một cặp khỏi \(L\). Việc loại bớt phần tử không thể tạo thêm hai cặp khác người dùng cùng một bản sách. Mọi cặp còn lại vẫn thuộc \(U\times C\), nên \(I(L')\) đúng.

Theo quy nạp trên số bước thao tác, mọi trạng thái đạt được từ \(L_0\) bằng các thao tác hợp lệ đều thỏa ràng buộc.

Đây là cách tập hợp, logic và quy nạp cùng tham gia một lập luận tính đúng đắn.

## 10. Trạng thái biểu diễn được, hợp lệ và đạt được

Có ba lớp cần phân biệt:

\[
Reach(L_0,T)\subseteq\mathcal V\subseteq\mathcal S,
\]

trong đó:

- \(\mathcal S\) là tập mọi cấu hình có thể biểu diễn theo kiểu đã chọn.
- \(\mathcal V\) là các cấu hình thỏa ràng buộc.
- \(Reach(L_0,T)\) là các trạng thái đi đến được từ \(L_0\) sau một số hữu hạn bước chuyển, kể cả 0 bước.

Quan hệ \(Reach\subseteq\mathcal V\) cần chứng minh bằng khởi tạo và bảo toàn như trên. Nó không tự có chỉ vì ta muốn hệ thống hợp lệ.

Một trạng thái thỏa ràng buộc chưa nhất thiết đi đến được từ một trạng thái ban đầu cụ thể dưới những thao tác được phép. Khả năng đạt được còn phụ thuộc vào quy tắc chuyển.

Trong mô hình mượn sách đơn giản này, mọi \(L\in\mathcal V\) đều đạt được từ \(\varnothing\): lần lượt thực hiện các lượt mượn trong \(L\). Vì mỗi bản có nhiều nhất một người mượn, không lượt thêm nào xung đột với các lượt đã thêm trước đó. Do tập dữ liệu trong ví dụ hữu hạn, quá trình xây dựng có hữu hạn bước.

Vậy ở mô hình cụ thể này, tập đạt được bằng tập hợp lệ. Nếu thêm các quy tắc khác, kết luận đó phải được kiểm tra lại.

## 11. Đếm kích thước không gian trạng thái

Giả sử có \(p\) người dùng và \(q\) bản sách, đều hữu hạn.

Tích \(U\times C\) có \(pq\) cặp, nên tập lũy thừa có:

\[
|\mathcal S|=2^{pq}
\]

cấu hình biểu diễn được.

Để đếm trạng thái hợp lệ trong mô hình mỗi bản có nhiều nhất một người mượn, với từng bản ta có:

- Một lựa chọn là chưa được mượn.
- \(p\) lựa chọn là được một trong \(p\) người mượn.

Các lựa chọn giữa những bản sách độc lập theo ràng buộc hiện tại, nên:

\[
|\mathcal V|=(p+1)^q.
\]

Với \(p=2,q=2\):

\[
|\mathcal S|=2^4=16,
\qquad |\mathcal V|=3^2=9.
\]

Bảy cấu hình còn lại vi phạm ràng buộc một bản chỉ có nhiều nhất một người mượn.

Nếu thêm hạn mức tổng số bản mỗi người, các lựa chọn theo từng bản không còn độc lập theo cách trên. Công thức \((p+1)^q\) phải được xem xét lại.

Ngay cả một mô hình ít thành phần cũng có thể tạo không gian trạng thái tăng rất nhanh. Khi kiểm tra hệ thống lớn, cần tận dụng ràng buộc, biểu diễn có cấu trúc hoặc lập luận tổng quát thay vì mặc nhiên liệt kê mọi cấu hình.

## 12. Cấp độ thao tác và sự đồng thời

Quy tắc mượn đã mô tả việc kiểm tra có sẵn và thêm lượt mượn như một bước chuyển hoàn chỉnh.

Nếu triển khai tách thành các bước có thể xen kẽ, cần xem lại mô hình. Chẳng hạn, từ \(L=\varnothing\):

1. Yêu cầu của An kiểm tra \(c_1\) đang có sẵn.
2. Yêu cầu của Bình cũng kiểm tra \(c_1\) đang có sẵn.
3. Cả hai cập nhật dựa trên thông tin đã đọc.

Một trạng thái chứa cả \((An,c_1)\) và \((Bình,c_1)\) sẽ vi phạm ràng buộc. Chứng minh cho bước chuyển nguyên tử không tự bảo đảm một cách triển khai cho phép chuỗi xen kẽ đó.

Cần hoặc mô hình hóa rõ các bước xen kẽ và chứng minh chúng đúng, hoặc bảo đảm thao tác kiểm tra và cập nhật có hành vi phù hợp với bước chuyển đã đặc tả. Mức chi tiết của trạng thái và thao tác phải khớp với tính chất đang muốn chứng minh.

## 13. Bất biến an toàn chưa nói hết hành vi mong muốn

Tính chất “không có hai người cùng mượn một bản” là một tính chất an toàn: các trạng thái xung đột không được xuất hiện.

Nó chưa bảo đảm một yêu cầu chờ mượn sẽ được phục vụ trong tương lai. Điều đó còn phụ thuộc vào việc sách được trả, chính sách chọn yêu cầu và tiến trình thực thi. Cũng vậy, dữ liệu không bị sai chưa tự bảo đảm từng thao tác kết thúc.

Khi đọc yêu cầu, nên tách:

- Điều gì phải đúng trong mọi trạng thái đạt được?
- Chuyển nào được phép trong mỗi tình huống?
- Điều gì phải xảy ra sau hữu hạn thời gian hoặc bước thực hiện?

Tập hợp và quan hệ chuyển cung cấp nền để phát biểu những yêu cầu này; mỗi loại yêu cầu cần nghĩa vụ chứng minh thích hợp.

## 14. Quy trình xây dựng một mô hình tập hợp

1. **Chốt phạm vi.** Hệ thống được xét ở một thời điểm, trong một phiên hay qua nhiều bước?
2. **Chọn đối tượng và định danh.** Điều gì làm hai phần tử bằng nhau?
3. **Định nghĩa miền.** Ghi các tập người dùng, tài nguyên, nhãn trạng thái và giá trị thuộc tính.
4. **Chọn cấu trúc bản ghi.** Dùng bộ có thứ tự, quan hệ hoặc hàm theo vai trò từng trường.
5. **Định nghĩa trạng thái.** Xác định tập hoặc bộ dữ liệu mô tả toàn cấu hình.
6. **Viết ràng buộc.** Chuyển yêu cầu miền, tham chiếu, duy nhất và số lượng thành mệnh đề.
7. **Viết thao tác.** Ghi điều kiện trước và quy tắc trạng thái sau.
8. **Kiểm tra bảo toàn.** Chứng minh khởi tạo và từng thao tác giữ ràng buộc.
9. **Kiểm tra mức trừu tượng.** Xem thứ tự, số lần lặp, lịch sử, thời gian và đồng thời có cần được biểu diễn thêm không.

Một mô hình nhỏ, rõ và đủ cho câu hỏi đang xét thường dễ kiểm tra hơn một mô hình chứa mọi chi tiết mà chưa xác định nghĩa vụ.

## 15. Bài tập có lời giải

### Bài 1: Bản ghi trùng và khóa trùng

Vì sao một tập bản ghi không tự bảo đảm mỗi mã chỉ xuất hiện ở một bản ghi?

**Lời giải:** Hai bản ghi cùng mã nhưng khác thuộc tính là hai bộ khác nhau. Tập chỉ loại sự lặp của toàn bộ phần tử bằng nhau. Cần ràng buộc rằng hai bản ghi cùng mã phải bằng nhau ở các trường còn lại nếu mã là khóa của trạng thái hiện tại.

### Bài 2: Kiểm tra trạng thái mượn

Với \(U=\{An,Bình\}\), \(C=\{c_1,c_2\}\), trạng thái \(\{(An,c_1),(An,c_2)\}\) có hợp lệ theo mô hình chính không?

**Lời giải:** Có. Mỗi bản chỉ có một người mượn. Mô hình chính không giới hạn một người chỉ được giữ một bản.

### Bài 3: Điều kiện trước bị thiếu

Nếu thao tác mượn luôn thêm \((u,c)\) mà không kiểm tra \(c\) có sẵn, ràng buộc nào có thể bị phá?

**Lời giải:** Tính duy nhất người mượn của từng bản. Nếu trước đó \((v,c)\in L\) với \(v\ne u\), trạng thái sau chứa cả hai cặp và vi phạm bất biến.

### Bài 4: Dữ liệu được lưu dư

Nếu lưu cả \(L\) và \(A\), trong đó \(A\) được gọi là tập bản có sẵn, cần ràng buộc gì?

**Lời giải:**

\[
A=C\setminus\{c\in C:\exists u\in U,(u,c)\in L\}.
\]

Mỗi thao tác cập nhật phải giữ quan hệ này. Nếu chỉ thêm lượt mượn mà không cập nhật \(A\), hai thành phần có thể mâu thuẫn.

### Bài 5: Đếm trạng thái

Có 3 người dùng và 2 bản sách, mỗi bản có nhiều nhất một người mượn, không có hạn mức theo người. Có bao nhiêu trạng thái hợp lệ?

**Lời giải:** Mỗi bản có 4 lựa chọn: chưa mượn hoặc được một trong ba người mượn. Hai bản cho \(4^2=16\) trạng thái hợp lệ. Không gian tập con chưa áp dụng ràng buộc có \(2^{3\cdot2}=64\) cấu hình.

### Bài 6: Bằng chứng bất biến

Chỉ kiểm tra trạng thái ban đầu hợp lệ có đủ kết luận mọi trạng thái sau đó hợp lệ không?

**Lời giải:** Chưa. Phải chứng minh từng loại chuyển được phép bảo toàn ràng buộc. Khi có cả cơ sở và bước bảo toàn, quy nạp theo số bước mới cho mọi trạng thái đạt được.

## 16. Dùng mô hình để làm rõ yêu cầu

Giá trị của mô hình tập hợp là biến những câu nghiệp vụ thành đối tượng và điều kiện có thể kiểm tra: phần tử nào được tồn tại, cặp nào được ghi nhận, cấu hình nào hợp lệ và thao tác nào được thực hiện.

Khi dữ liệu, ràng buộc và chuyển trạng thái được viết riêng nhưng nối với nhau rõ ràng, ta có thể tìm phản ví dụ nhỏ, kiểm tra sự nhất quán và chứng minh bất biến. Việc triển khai sau đó cần giữ đúng ý nghĩa phần tử, phạm vi dữ liệu và cấp độ thao tác mà mô hình đã sử dụng.