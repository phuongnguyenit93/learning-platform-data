# Áp dụng tính tuyến tính của kỳ vọng

Một quá trình ngẫu nhiên có thể tạo ra quá nhiều kết quả để liệt kê, nhưng đại lượng cần hỏi thường là tổng của nhiều đóng góp nhỏ. Tính tuyến tính của kỳ vọng cho phép lấy kỳ vọng từng đóng góp rồi cộng lại, kể cả khi chúng phụ thuộc nhau.

Kỹ thuật này đặc biệt hữu ích khi cần số cặp thỏa điều kiện, số vị trí thành công, tổng chi phí hoặc số loại đã xuất hiện. Thay vì tìm toàn bộ phân phối của đáp án, ta chọn một cách tách để xác suất của mỗi phần dễ tính.

Bài học giải thích biến chỉ báo, phân biệt chỗ nào cần độc lập và chỗ nào không, rồi xây lời giải C++17 cho số nghịch thế kỳ vọng của một dãy có các phần tử được chọn từ những đoạn số nguyên. Bài toán minh họa trả kỳ vọng dưới dạng modulo; cách biểu diễn này được giải thích riêng với kỳ vọng thực.

## 1. Kỳ vọng là trung bình có trọng số xác suất

Trên một không gian kết quả hữu hạn, biến ngẫu nhiên X gán một giá trị số cho mỗi kết quả. Nếu X nhận các giá trị x với xác suất tương ứng P(X=x), thì:

\[
\mathbb E[X]=\sum_x x\,\Pr(X=x).
\]

Các giá trị có xác suất lớn đóng góp nhiều hơn vào trung bình. Không lấy trung bình đều các giá trị khác nhau nếu chúng không đồng khả năng.

Ví dụ tung hai đồng xu công bằng độc lập, gọi X là số mặt ngửa. Bốn dãy kết quả đồng khả năng là:

```text
SS => X=0
SN => X=1
NS => X=1
NN => X=2
```

Do đó E[X]=0*(1/4)+1*(1/2)+2*(1/4)=1. Giá trị X=1 xuất hiện ở hai kết quả cơ sở, nên xác suất của nó là1/2, không phải1/3 chỉ vì X có ba giá trị0,1,2.

### Kỳ vọng không phải một kết quả chắc chắn xảy ra

Một xúc xắc công bằng có các mặt1 tới6 cho kỳ vọng3.5, dù không có mặt3.5. Kỳ vọng có thể không nguyên và không cần thuộc tập giá trị mà biến ngẫu nhiên nhận.

Nó cũng không tự là giá trị có xác suất cao nhất hoặc một bảo đảm cho từng lần chạy. Nếu điểm số có kỳ vọng10, chưa thể kết luận mọi kết quả đều ít nhất10 hoặc xác suất đạt10 bằng1.

Trong bài thuật toán, mục tiêu thường là tính đúng con số trung bình này từ mô hình, không phải thực hiện một lần mô phỏng rồi lấy điểm số của lần đó làm đáp án.

### Kích thước không gian mẫu có thể rất lớn

Một dãy n phần tử độc lập, mỗi phần tử có d giá trị, có d^n kết quả cơ sở. Ngay n vừa phải đã khiến việc liệt kê mọi dãy không phù hợp.

Nếu chỉ hỏi một tổng như số cặp nghịch thế, tìm toàn bộ xác suất cho từng giá trị của tổng có thể làm nhiều công việc không cần thiết. Tính tuyến tính giúp tính trực tiếp kỳ vọng mà không xây phân phối đó.

## 2. Tính tuyến tính và điều kiện thật sự cần dùng

Với các biến ngẫu nhiên X1,...,Xt có kỳ vọng xác định và các hằng số c1,...,ct,b:

\[
\mathbb E\left[b+\sum_{j=1}^{t}c_jX_j\right]
=b+\sum_{j=1}^{t}c_j\mathbb E[X_j].
\]

Trong các mô hình hữu hạn của bài này, những biến được xét đều hữu hạn nên không có vấn đề về sự tồn tại kỳ vọng.

**Không cần X1,...,Xt độc lập để dùng công thức.** Những biến có thể dùng chung một phần tử ngẫu nhiên hoặc thậm chí quyết định lẫn nhau.

### Chứng minh bằng đổi thứ tự tổng hữu hạn

Gọi omega là một kết quả cơ sở, có xác suất p(omega). Theo định nghĩa:

\[
\mathbb E\left[\sum_jc_jX_j\right]
=\sum_{\omega}\left(\sum_jc_jX_j(\omega)\right)p(\omega).
\]

Đổi thứ tự hai tổng hữu hạn:

\[
=\sum_jc_j\left(\sum_{\omega}X_j(\omega)p(\omega)\right)
=\sum_jc_j\mathbb E[X_j].
\]

Không có bước nào nhân các xác suất của những biến, nên không có giả thiết độc lập. Hằng số b có kỳ vọng bằng chính b vì tổng xác suất bằng1.

### Ví dụ phụ thuộc hoàn toàn

Một đồng xu công bằng quyết định X bằng1 nếu ngửa, bằng0 nếu sấp. Đặt Y=1-X. Hai biến không độc lập: biết X là biết Y, và chúng không thể cùng bằng1.

Tuy vậy X+Y luôn bằng1, còn E[X]=E[Y]=1/2. Công thức tuyến tính cho:

\[
\mathbb E[X+Y]=1/2+1/2=1,
\]

đúng với giá trị cố định của tổng.

Không được dùng độc lập như một bước kiểm tra bắt buộc trước mọi phép cộng kỳ vọng. Điều cần chứng minh ở đây là đại lượng cần hỏi thực sự bằng tổng những biến đã chọn trên **mỗi kết quả**, không chỉ có vẻ gần bằng sau khi lấy trung bình.

## 3. Biến chỉ báo: đếm một sự kiện bằng 0 hoặc 1

Với sự kiện E, định nghĩa biến chỉ báo:

\[
I_E=
\begin{cases}
1,&E\text{ xảy ra},\\
0,&E\text{ không xảy ra}.
\end{cases}
\]

Từ định nghĩa kỳ vọng:

\[
\mathbb E[I_E]=1\cdot\Pr(E)+0\cdot\Pr(\neg E)=\Pr(E).
\]

Nếu X là số đối tượng thỏa điều kiện trong một tập ứng viên, có thể đặt một chỉ báo cho mỗi ứng viên:

\[
X=\sum_j I_j
\quad\Longrightarrow\quad
\mathbb E[X]=\sum_j\Pr(I_j=1).
\]

Đây là cách chuyển một bài tính kỳ vọng thành nhiều bài tính xác suất nhỏ.

### Cách chọn chỉ báo

| Đại lượng cần hỏi | Một chỉ báo phù hợp |
|---|---|
| Số vị trí nhận màu đỏ | I_i=1 khi vị trí i đỏ |
| Số cặp nghịch thế | I_(i,j)=1 khi i<j và A_i>A_j |
| Số loại đã xuất hiện | I_c=1 khi loại c xuất hiện ít nhất một lần |
| Số cạnh bị hai màu khác nhau | I_e=1 khi hai đầu cạnh e khác màu |
| Tổng trọng số các đối tượng được chọn | W=Σ w_i I_i với w_i là trọng số cố định |

Không có một cách tách duy nhất. Chọn đơn vị mà xác suất dễ tính, rồi kiểm tra tổng đóng góp có khớp đúng yêu cầu.

Ví dụ một loại xuất hiện năm lần chỉ nên góp1 vào số loại đã thấy. Dùng chỉ báo theo từng lần rút sẽ đếm số lần xuất hiện, không phải số loại phân biệt. Sai đơn vị tách làm sai bài toán trước cả bước tính xác suất.

### Trọng số phải được hiểu đúng

Nếu mỗi đối tượng i có trọng số cố định w_i, thì:

\[
\mathbb E\left[\sum_iw_iI_i\right]=\sum_iw_i\Pr(I_i=1).
\]

Nếu trọng số W_i cũng ngẫu nhiên, tuyến tính chỉ cho tổng E[W_i I_i]. Muốn tách thành E[W_i]*P(I_i=1) cần thêm một lập luận, chẳng hạn tính độc lập phù hợp. Không chuyển một biến ngẫu nhiên ra ngoài kỳ vọng như một hằng số.

## 4. Lấy mẫu không hoàn lại: chỉ báo phụ thuộc vẫn cộng được

Chọn đều một tập con k phần tử từ n đối tượng phân biệt, với0<=k<=n và n>0. Gọi I_i cho biết đối tượng i được chọn.

Vì phép chọn đối xứng giữa các đối tượng, mỗi đối tượng có cùng xác suất. Mặt khác tổng I_i luôn bằng k. Có thể suy xác suất bằng k/n; hoặc với1<=k<=n, tính trực tiếp:

\[
\Pr(I_i=1)=\frac{C(n-1,k-1)}{C(n,k)}=\frac kn.
\]

Khi k=0, xác suất bằng0 theo định nghĩa, không cần dùng tổ hợp có chỉ số k-1 âm.

### Tổng trọng số của nhóm được chọn

Gọi w_i là điểm số cố định của đối tượng i. Tổng W của nhóm có kỳ vọng:

\[
\mathbb E[W]=\frac kn\sum_{i=1}^{n}w_i.
\]

Không cần liệt kê C(n,k) nhóm. Chỉ cần tổng các trọng số cùng xác suất biên k/n.

Ví dụ có5 người mang điểm1,2,3,4,5, chọn đều2 người. Tổng điểm cả5 người là15, nên tổng điểm nhóm kỳ vọng là(2/5)*15=6.

Các chỉ báo không độc lập. Nếu k=1 và một người đã được chọn, mọi người khác chắc chắn không được chọn. Sự phụ thuộc không ngăn cộng các kỳ vọng.

Nếu cơ chế chọn ưu tiên một số người, xác suất biên không còn bằng k/n chỉ từ việc mỗi nhóm có k người. Công thức tổng Σ w_i P(i được chọn) vẫn đúng, nhưng cần xác suất theo cơ chế thật.

### Số phần tử thuộc một loại

Nếu có r trong n đối tượng mang màu đỏ, số phần tử đỏ của nhóm là tổng r chỉ báo. Kỳ vọng bằng kr/n dù không cần tìm xác suất của từng số lượng đỏ có thể xảy ra.

Ví dụ trong10 thẻ có4 thẻ đỏ, chọn3 thẻ không hoàn lại. Kỳ vọng số thẻ đỏ là3*4/10=1.2. Không có nhóm nào chứa1.2 thẻ; đó là giá trị trung bình có trọng số.

Với n=0, chỉ k=0 hợp lệ và tổng trọng số của nhóm rỗng là0. Xử lý riêng thay vì tính k/n=0/0.

## 5. Những xác suất biên khác thường tính được nhanh

### Số loại đã xuất hiện sau t lần chọn

Có n>=1 loại, mỗi lần chọn độc lập và đều một loại, thực hiện t>=0 lần. Gọi I_c=1 khi loại c đã xuất hiện.

Một loại vắng mặt khi cả t lần đều tránh nó, nên:

\[
\Pr(I_c=1)=1-\left(1-\frac1n\right)^t.
\]

Vì vậy số loại phân biệt D có kỳ vọng:

\[
\mathbb E[D]=n\left(1-\left(1-\frac1n\right)^t\right).
\]

Ở đây tính độc lập của **các lần chọn** được dùng để tính xác suất vắng mặt bằng lũy thừa. Các chỉ báo của các loại khác nhau không cần độc lập để cộng kỳ vọng.

Nếu t=0, chưa có loại nào được thấy và kết quả bằng0. Nếu n=1,t=0, biểu thức xác suất vắng mặt dùng lũy thừa rỗng0⁰=1 theo quy ước tích rỗng; có thể tách nhánh này để giữ diễn giải rõ ràng. Với n=1,t>0, kỳ vọng bằng1.

Ví dụ n=3,t=2 cho3*(1-(2/3)²)=5/3. Đây không phải tổng số lần chọn2, vì một loại được chọn hai lần chỉ tính một loại phân biệt.

### Số vị trí lập kỷ lục trong một hoán vị ngẫu nhiên

Lấy một hoán vị đều của n phần tử có thứ tự giá trị khác nhau. Vị trí i, đánh từ1, là kỷ lục lớn mới nếu phần tử tại đó lớn hơn mọi phần tử đứng trước.

Trong i vị trí đầu, giá trị lớn nhất có xác suất bằng nhau để nằm ở mỗi vị trí. Do đó xác suất vị trí i lập kỷ lục là1/i.

Số kỷ lục K có kỳ vọng:

\[
\mathbb E[K]=\sum_{i=1}^{n}\frac1i.
\]

Không cần tìm phân phối của K hoặc chứng minh quan hệ độc lập giữa các chỉ báo. Nếu có phần tử trùng, câu “giá trị lớn nhất nằm duy nhất ở một vị trí” không còn đúng; cần định nghĩa rõ kỷ lục nghiêm ngặt hay cho phép bằng trước khi tính lại xác suất.

Các ví dụ này cho thấy hai phần riêng của lời giải: tuyến tính cho quyền cộng, còn tính đối xứng, độc lập hoặc phép đếm tổ hợp dùng để tính từng xác suất.
## 6. Nghịch thế kỳ vọng: tách theo cặp chỉ số

Một nghịch thế của dãy A1,...,An là một cặp chỉ số i<j thỏa A_i>A_j. Dấu lớn hơn là nghiêm ngặt; hai giá trị bằng nhau không tạo nghịch thế.

Đặt:

\[
I_{i,j}=[A_i>A_j],\qquad i<j,
\]

trong đó dấu ngoặc vuông bằng1 khi mệnh đề đúng, bằng0 nếu sai. Trên mỗi dãy cụ thể, số nghịch thế X bằng tổng các chỉ báo đó. Vì vậy:

\[
\mathbb E[X]=\sum_{1\le i<j\le n}\Pr(A_i>A_j).
\]

Không cần biết xác suất tổng X bằng0,1,2,... Một bài có không gian mẫu rất lớn có thể chỉ còn O(n²) xác suất cặp.

### Hoán vị đều của các giá trị khác nhau

Nếu A là một hoán vị đều của n giá trị khác nhau, với mỗi i<j, hai khả năng A_i>A_j và A_i<A_j đối xứng và không có hòa. Xác suất mỗi hướng là1/2.

Có n(n-1)/2 cặp chỉ số, nên:

\[
\mathbb E[X]=\frac{n(n-1)}4.
\]

Không cần các cặp nghịch thế độc lập. Chúng dùng chung vị trí, và thứ tự của ba giá trị còn bị các quan hệ bắc cầu ràng buộc.

Giả thiết không có giá trị bằng nhau là quan trọng. Với hai phần tử đều cố định bằng7, xác suất nghịch thế là0, không phải1/2.

### Các phần tử độc lập nhưng các chỉ báo vẫn phụ thuộc

Xét A1,A2,A3 độc lập, mỗi phần tử đều trên{1,2}. Sự kiện I_(1,2)=1 buộc A1=2,A2=1. Sự kiện I_(2,3)=1 lại buộc A2=2,A3=1. Chúng không thể cùng xảy ra, dù xác suất riêng mỗi sự kiện bằng1/4.

Vậy hai chỉ báo đó không độc lập. Tuy nhiên cả ba cặp đều có xác suất nghịch thế1/4, nên E[X]=3/4 vẫn được tính bằng phép cộng.

Phân biệt hai loại độc lập:

- Độc lập của các A_i có thể được dùng để tính xác suất một cặp giá trị.
- Độc lập của các I_(i,j) không phải điều kiện để cộng các kỳ vọng.

Một lập luận nói “A_i độc lập nên mọi cặp nghịch thế độc lập” là sai và không cần thiết cho lời giải này.

## 7. Xác suất nghịch thế giữa hai đoạn số nguyên

Giả sử X chọn đều trong đoạn đóng [L1,R1], Y chọn đều trong [L2,R2], và hai lựa chọn độc lập. Độ dài:

\[
d_1=R_1-L_1+1,\qquad d_2=R_2-L_2+1.
\]

Mỗi cặp giá trị (x,y) trong tích hai đoạn có xác suất1/(d1*d2). Nếu W là số cặp thỏa x>y, thì:

\[
\Pr(X>Y)=\frac W{d_1d_2}.
\]

Không duyệt từng cặp giá trị nếu các đoạn có hàng tỷ phần tử. Có thể tính W bằng công thức cấp số cộng.

### Cố định giá trị x rồi đếm các y nhỏ hơn

Với một x trong [L1,R1], số y thuộc [L2,R2] thỏa y<x là:

\[
f(x)=
\begin{cases}
0,&x\le L_2,\\
x-L_2,&L_2<x\le R_2,\\
d_2,&x>R_2.
\end{cases}
\]

Tại x=L2, không có y nhỏ hơn. Tại x=R2, vẫn phải loại y=R2 nên chỉ có d2-1 giá trị. Chỉ từ x=R2+1 trở đi mới nhận toàn bộ d2 lựa chọn.

Ba miền này giữ đúng dấu lớn hơn nghiêm ngặt. Thay x-L2 bằng x-L2+1 trong miền giữa sẽ đếm thêm các cặp bằng nhau.

### Miền giữa là một cấp số cộng

Lấy:

\[
u=\max(L_1,L_2+1),\qquad v=\min(R_1,R_2).
\]

Nếu u<=v, những x từ u tới v đóng góp:

\[
(u-L_2)+(u+1-L_2)+\cdots+(v-L_2).
\]

Có c=v-u+1 số hạng, nên tổng là:

\[
\frac{((u-L_2)+(v-L_2))c}{2}.
\]

Nếu u>v, miền giữa rỗng và đóng góp0. Không tạo một số lượng âm rồi dùng công thức như thể đoạn vẫn hợp lệ.

### Miền nhận toàn bộ đoạn Y

Đặt h=max(L1,R2+1). Nếu h<=R1, có R1-h+1 giá trị x lớn hơn mọi y. Chúng góp:

\[
(R_1-h+1)d_2.
\]

Cộng miền giữa và miền này cho W. Những x<=L2 góp0 nên không cần lưu riêng. Mỗi miền chỉ dùng một số phép toán, vì vậy đếm W mất O(1).

### Ví dụ [2,5] và [1,3]

Với x=2,3,4,5, số y nhỏ hơn lần lượt là1,2,3,3. Tổng W=9, số cặp có thể là4*3=12, nên xác suất bằng3/4.

Theo công thức, miền giữa là [2,3], góp1+2=3. Miền cuối là [4,5], góp2*3=6. Tổng vẫn9.

Nếu hai đoạn là cùng [1,2], chỉ cặp giá trị(2,1) tạo nghịch thế, nên xác suất1/4. Không dùng1/2 vì còn xác suất hòa1/2.

Nếu R1<=L2, mọi X<=Y nên xác suất0. Nếu L1>R2, mọi X>Y nên xác suất1. Công thức chia miền cũng tự cho đúng hai trường hợp đó mà không cần thêm nhiều nhánh đặc biệt.

## 8. Biểu diễn một kỳ vọng hữu tỉ theo modulo

Một số bài yêu cầu in kỳ vọng theo modulo p nguyên tố. Nếu kỳ vọng viết được thành a/b với b không chia hết p, biểu diễn nó bằng:

\[
a\,b^{-1}\pmod p.
\]

Đây là một mã đại số của số hữu tỉ trong miền có mẫu khả nghịch, không phải xấp xỉ số thực. Không chia hai phần dư bằng toán tử `/` và không dùng số dư để so xác suất lớn–nhỏ.

Ví dụ với p=1000000007:

\[
\frac34\longmapsto750000006.
\]

Số750000006 không có nghĩa một xác suất lớn hơn1 hoặc số nghịch thế lớn hơn giới hạn. Nó là đại diện chuẩn của3 nhân nghịch đảo4 trong modulo đã chọn.

### Mẫu số trong bài nghịch thế

Chọn các đầu mút0<=L_i<=R_i<=10^9. Khi đó:

\[
1\le d_i\le1000000001<1000000007.
\]

Mỗi d_i không bằng0 theo modulo p, nên có nghịch đảo. Dùng Fermat:

\[
inv_i=d_i^{p-2}\bmod p.
\]

Đóng góp kỳ vọng của cặp i,j được tính bằng:

\[
(W_{i,j}\bmod p)\,inv_i\,inv_j\bmod p.
\]

Giảm sau từng phép nhân hai phần dư. Không tạo tích ba thừa số gần p rồi chỉ lấy modulo ở cuối.

Vì mọi mẫu d_i đều khả nghịch, các tích d_i*d_j cũng khả nghịch theo p; tổng các phân số có một mẫu chung không chứa p. Do đó biểu diễn modulo của toàn kỳ vọng được xác định trong miền bài.

Nếu thay cận đoạn làm d_i có thể chia hết p, không tiếp tục dùng powmod(0,p-2) như một nghịch đảo. Cần xem lại cách biểu diễn của đề hoặc một phương pháp giữ thông tin khác. Sự tồn tại của kỳ vọng hữu tỉ không tự bảo đảm mọi cách viết nó đều có mẫu khả nghịch theo một modulo bất kỳ.

## 9. Bài toán hoàn chỉnh

Cho n đoạn số nguyên đóng [L_i,R_i]. Với mỗi i, chọn A_i đều từ các số nguyên trong đoạn đó. Các lựa chọn A_i độc lập với nhau.

Gọi X là số cặp i<j thỏa A_i>A_j. Hãy in E[X] theo modulo1000000007 dưới dạng hữu tỉ được giải thích ở trên. Các cặp có giá trị bằng nhau không được tính là nghịch thế.

Ràng buộc:

\[
1\le n\le3000,
\qquad0\le L_i\le R_i\le10^9.
\]

Ngân sách bộ nhớ minh họa là64 MiB. Các đoạn có thể giao nhau, trùng nhau hoặc chỉ gồm một giá trị. Không thực hiện một lần chọn ngẫu nhiên để tạo dãy đầu ra; cần tính kỳ vọng của toàn bộ quá trình.

### Dữ liệu vào và ra

Dòng đầu chứa n. N dòng tiếp theo chứa L_i R_i theo thứ tự vị trí trong dãy. In một dòng là đại diện trong[0,1000000007) của kỳ vọng.

Ví dụ vào:

```text
3
1 2
1 2
1 2
```

Ví dụ ra:

```text
750000006
```

Mỗi cặp có đúng một cặp giá trị thuận lợi trong bốn lựa chọn đồng khả năng, nên E[X]=3/4. Các chỉ báo cặp không cần độc lập.

Ví dụ vào khác:

```text
3
1 2
2 3
1 1
```

Ví dụ ra:

```text
500000005
```

Cặp(1,2) không thể nghịch thế. Cặp(1,3) nghịch thế với xác suất1/2, cặp(2,3) luôn nghịch thế. Kỳ vọng là3/2.

Nếu n=1, không có cặp i<j nên đáp án0. Nếu mọi đoạn là cùng một giá trị cố định, không có nghịch thế vì điều kiện nghiêm ngặt.

## 10. Cài đặt C++17 đầy đủ

```cpp
#include <algorithm>
#include <iostream>
#include <vector>
using namespace std;

constexpr long long MOD = 1000000007LL;

struct Interval {
    long long left;
    long long right;
};

long long powerModulo(long long base, long long exponent) {
    base %= MOD;
    long long result = 1;
    while (exponent > 0) {
        if (exponent & 1LL) {
            result = result * base % MOD;
        }
        base = base * base % MOD;
        exponent /= 2;
    }
    return result;
}

// Dem cac cap (x,y), x thuoc a, y thuoc b, x > y.
// Hop dong: 0 <= left <= right <= 10^9.
long long countGreaterPairs(const Interval& a, const Interval& b) {
    long long ways = 0;
    long long left = max(a.left, b.left + 1);
    long long right = min(a.right, b.right);

    if (left <= right) {
        long long count = right - left + 1;
        long long endpointSum = (left - b.left) + (right - b.left);
        // Chia mot thua so chan truoc khi nhan.
        if (count % 2 == 0) {
            count /= 2;
        } else {
            endpointSum /= 2;
        }
        ways += count * endpointSum;
    }

    long long fullStart = max(a.left, b.right + 1);
    if (fullStart <= a.right) {
        long long count = a.right - fullStart + 1;
        long long lengthB = b.right - b.left + 1;
        ways += count * lengthB;
    }
    return ways;
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n;
    if (!(cin >> n)) {
        return 0;
    }
    vector<Interval> intervals(n);
    vector<long long> inverseLength(n);
    for (int i = 0; i < n; ++i) {
        cin >> intervals[i].left >> intervals[i].right;
        long long length = intervals[i].right - intervals[i].left + 1;
        inverseLength[i] = powerModulo(length, MOD - 2);
    }

    long long answer = 0;
    for (int i = 0; i < n; ++i) {
        for (int j = i + 1; j < n; ++j) {
            long long ways = countGreaterPairs(intervals[i], intervals[j]);
            long long contribution = ways % MOD;
            contribution = contribution * inverseLength[i] % MOD;
            contribution = contribution * inverseLength[j] % MOD;
            answer += contribution;
            if (answer >= MOD) {
                answer -= MOD;
            }
        }
    }

    cout << answer << '\n';
    return 0;
}
```

### Vì sao phép chia2 trong hàm đếm là chính xác?

Tổng miền giữa là cấp số cộng, với số lượng c và tổng số hạng đầu–cuối s. Tích c*s luôn chẵn. Nếu c chẵn, chia c cho2. Nếu c lẻ, hai đầu của cấp số có cùng tính chẵn lẻ, nên s chẵn và chia s cho2.

Đây là phép chia nguyên chính xác trước khi nhân để lấy số cặp. Nó không phải phép chia trên các phần dư modulo. Chỉ sau khi có ways đúng, chương trình mới giảm nó theo MOD để tính đóng góp kỳ vọng.

### Vì sao long long đủ cho các trung gian?

Mỗi đoạn chứa nhiều nhất1000000001 số. Ways không vượt tích hai độ dài:

\[
W\le1000000001^2=1000000002000000001,
\]

vẫn nhỏ hơn giới hạn signed64 bit. Hai phần trong cách đếm là những tập cặp rời nhau, không âm, nên từng phần và tổng cũng không vượt cận đó.

Tổng hai số hạng đầu–cuối trước chia không vượt2*10^9, còn số lượng phần tử không vượt10^9+1. Sau chia chính xác, tích là đúng một phần của ways. Các biểu thức b.left+1,b.right+1 cũng vừa kiểu theo cận đầu mút.

Khi làm modulo, mỗi lần nhân chỉ có hai phần dư nhỏ hơn MOD; tích nhỏ hơn(MOD-1)² và vừa long long. Answer và contribution đều chuẩn hóa, nên tổng nhỏ hơn2*MOD và chỉ cần trừ MOD một lần.

Không cộng các ways của mọi cặp vào một biến long long rồi mới lấy modulo: tổng số lựa chọn thuận lợi qua nhiều cặp có thể vượt kiểu và còn có các mẫu số khác nhau. Mã chuyển từng cặp sang đóng góp xác suất trước khi cộng.

## 11. Chứng minh lời giải và tổng chi phí

Hàm countGreaterPairs đếm các y<x cho từng nhóm x: miền đầu có0 lựa chọn, miền giữa có x-L_j lựa chọn, miền cuối có toàn bộ độ dài đoạn j. Ba miền phủ đủ đoạn i và không giao nhau, nên ways chính xác.

Do A_i,A_j độc lập và đều, mỗi cặp giá trị có xác suất1/(d_i*d_j). Đóng góp được tính là đúng biểu diễn modulo của P(A_i>A_j).

Số nghịch thế trên mỗi kết quả đúng bằng tổng chỉ báo của mọi cặp i<j. Tính tuyến tính vì thế cho kỳ vọng bằng tổng những xác suất đã tính. Các phép cộng modulo bảo toàn biểu diễn của tổng hữu tỉ trong miền có mẫu khả nghịch.

Mỗi cặp được duyệt đúng một lần và mất O(1) để đếm ways. Tiền xử lý n nghịch đảo bằng lũy thừa nhanh mất O(n log MOD). Tổng thời gian:

\[
O(n^2+n\log MOD),
\]

bộ nhớ O(n) cho các đoạn và nghịch đảo độ dài. Với n=3000, có4498500 cặp cần xử lý, không phụ thuộc độ rộng các đoạn hay tích số lượng dãy có thể tạo.

Cách tối ưu đến từ hai việc: tuyến tính tránh dựng phân phối của tổng, còn công thức cấp số cộng tránh liệt kê các giá trị của từng cặp. Nếu chỉ có công thức kỳ vọng nhưng vẫn duyệt hàng tỷ lựa chọn trong một đoạn, lời giải chưa đáp ứng ràng buộc.
## 12. Đếm các cặp kề bằng nhau trong một hoán vị màu

Có n vật phân biệt, mỗi vật mang một màu. Màu c có f_c vật và tổng các f_c bằng n. Hoán vị đều tất cả các vật rồi xét số cặp vị trí kề nhau có cùng màu.

Với n>=2, đặt I_i=1 khi vị trí i và i+1 có cùng màu. Có n-1 cặp kề và:

\[
\mathbb E[X]=\sum_{i=1}^{n-1}\Pr(I_i=1).
\]

Hai vị trí bất kỳ nhận một cặp vật phân biệt có thứ tự, lấy không hoàn lại. Xác suất cùng mang màu c là:

\[
\frac{f_c}{n}\frac{f_c-1}{n-1}.
\]

Các khả năng cùng màu c khác nhau không giao nhau. Vì thế:

\[
\Pr(I_i=1)=\frac{\sum_cf_c(f_c-1)}{n(n-1)}.
\]

Mọi cặp kề có cùng xác suất, nên:

\[
\mathbb E[X]=\frac{\sum_cf_c(f_c-1)}n.
\]

Với ba vật màu A, hai vật màu B, n=5, kỳ vọng là(3*2+2*1)/5=8/5. Không cần liệt kê mọi hoán vị hoặc tìm phân phối số cặp kề.

### Vì sao không dùng bình phương tần suất?

Hai vị trí nhận hai vật khác nhau. Sau khi đã lấy một vật màu c, còn f_c-1 vật màu đó trong n-1 vật, không phải f_c trong n vật.

Biểu thức Σ(f_c/n)² phù hợp một cơ chế lấy có hoàn lại độc lập, không phù hợp hoán vị không hoàn lại. Tuyến tính vẫn đúng trong cả hai cơ chế, nhưng xác suất của từng chỉ báo phải theo mô hình thật.

Các cặp kề còn dùng chung vị trí: I_i và I_(i+1) cùng liên quan màu ở vị trí i+1. Không cần chứng minh chúng độc lập để cộng.

Với n=1, không có cặp kề nên kết quả0. Công thức cuối cũng có tử0 và mẫu1, nhưng quá trình suy xác suất hai vị trí với mẫu n(n-1) không áp dụng; tách ca này trước khi dùng lập luận. Với n=0, nếu bài nhận dãy rỗng thì cũng trả0, không tính công thức chia n.

## 13. Tổng chi phí và số sự kiện: chọn đúng đơn vị cộng

Nếu một đối tượng i có chi phí cố định w_i và chỉ phải trả chi phí khi sự kiện E_i xảy ra, tổng chi phí là Σ w_i I_(E_i). Do đó:

\[
\mathbb E[\text{chi phí}]=\sum_iw_i\Pr(E_i).
\]

Các sự kiện có thể cùng xảy ra. Nếu mô hình tính phí riêng cho từng đối tượng, việc một kết quả đóng góp vào nhiều hạng là đúng, không phải lỗi đếm trùng.

### Ví dụ cạnh bị hai màu khác nhau

Một đồ thị có trọng số cạnh cố định. Mỗi đỉnh được tô đỏ độc lập với xác suất p và xanh với xác suất1-p. Một cạnh được tính khi hai đầu khác màu.

Với một cạnh không phải khuyên, xác suất là p(1-p)+(1-p)p=2p(1-p). Tổng trọng số cạnh được tính có kỳ vọng:

\[
2p(1-p)\sum_e w_e.
\]

Hai cạnh chung đỉnh có thể tạo các sự kiện phụ thuộc nhau. Ta chỉ dùng độc lập của **hai màu đỉnh** để tính xác suất của từng cạnh, không dùng độc lập giữa các cạnh.

Nếu thay cơ chế bằng chọn đúng k trong n đỉnh để tô đỏ, hai màu đỉnh không còn độc lập. Với n>=2, xác suất hai đầu khác nhau khi đó là:

\[
\frac kn\frac{n-k}{n-1}
+\frac{n-k}n\frac k{n-1}
=\frac{2k(n-k)}{n(n-1)}.
\]

Vẫn cộng kỳ vọng theo cạnh, nhưng không được lấy p=k/n rồi tự dùng2p(1-p) của cơ chế độc lập. Ví dụ n=2,k=1, một cạnh giữa hai đỉnh chắc chắn khác màu, trong khi công thức độc lập với p=1/2 chỉ cho1/2.

### Kỳ vọng số sự kiện khác xác suất có ít nhất một

Hai đồng xu công bằng độc lập có E[số mặt ngửa]=1. Nhưng xác suất có ít nhất một mặt ngửa bằng3/4, không phải1.

Nguyên nhân: nếu cả hai đều ngửa, tổng hai chỉ báo đóng góp2; chỉ báo của hợp sự kiện chỉ đóng góp1. Muốn xác suất ít nhất một, có thể tính phần bù không có lần nào, hoặc dùng một phương pháp khác cho hợp sự kiện.

Công thức:

\[
\mathbb E\left[\sum_iI_{E_i}\right]=\sum_i\Pr(E_i)
\]

không đồng nghĩa:

\[
\Pr\left(\bigcup_iE_i\right)=\sum_i\Pr(E_i).
\]

Tổng xác suất cho xác suất hợp chỉ đúng trực tiếp khi các sự kiện đôi một không giao nhau. Tính độc lập không thay cho tính không giao nhau ở đây.

Nếu tổng kỳ vọng một biến đếm lớn hơn1, điều đó hoàn toàn có thể đúng. Nếu đang gọi đại lượng đó là một xác suất, cần kiểm tra có vô tình tính số sự kiện thay vì chỉ báo có sự kiện hay không.

## 14. Những phép biến đổi không phải tính tuyến tính

### Tích của hai biến ngẫu nhiên

Nói chung E[XY] không bằng E[X]E[Y]. Với X là chỉ báo một đồng xu ngửa và Y=1-X, tích XY luôn bằng0, nhưng E[X]E[Y]=1/4.

Độc lập của X,Y là một điều kiện đủ để tách kỳ vọng tích khi các kỳ vọng phù hợp tồn tại. Không phải vì phép cộng không cần độc lập mà phép nhân cũng không cần một lập luận riêng.

Trong bài nghịch thế, không tách E[I_(1,2) I_(2,3)] thành tích hai kỳ vọng. Hai sự kiện đó có thể không bao giờ cùng xảy ra trên dãy giá trị nhị phân, dù mỗi kỳ vọng dương.

Nếu mục tiêu là bình phương của số nghịch thế hoặc phương sai, các tích giữa chỉ báo bắt đầu xuất hiện. Lời giải chỉ cộng xác suất cặp cho E[X] chưa giải quyết được những đại lượng đó.

### Bình phương, trị tuyệt đối và lấy lớn nhất

Với X nhận0 hoặc1 đồng xác suất, E[X²]=1/2, còn(E[X])²=1/4. Thay giá trị ngẫu nhiên bằng trung bình trước một phép bình phương đã đổi đáp án.

Với hai biến X,Y cùng phân phối như vậy, độc lập, E[max(X,Y)]=3/4 nhưng max(E[X],E[Y])=1/2. Một bài tối ưu kết quả sau khi đã thấy các lựa chọn khác bài chọn phương án theo giá trị trung bình.

Tính tuyến tính chỉ áp dụng trực tiếp cho tổng và hệ số hằng. Những hàm như bình phương, trị tuyệt đối, min,max hoặc một điều kiện ngưỡng cần được phân tích theo cách khác.

### Tỉ số của hai đại lượng ngẫu nhiên

Nói chung:

\[
\mathbb E[X/Y]\ne\mathbb E[X]/\mathbb E[Y],
\]

ngay cả khi Y luôn khác0. Lấy X=1 cố định, Y nhận1 hoặc2 đồng xác suất:

\[
\mathbb E[1/Y]=\frac12\left(1+\frac12\right)=\frac34,
\]

nhưng1/E[Y]=1/(3/2)=2/3.

Nếu đề hỏi trung bình của điểm trung bình trên một nhóm có kích thước ngẫu nhiên, không tự lấy kỳ vọng tổng điểm chia kỳ vọng số người. Cần xét đúng tỉ số trên từng kết quả, hoặc điều kiện theo kích thước rồi tổng hợp.

Ngược lại, nếu mẫu số là một hằng số d khác0, E[X/d]=E[X]/d là tuyến tính với hệ số1/d. Phải xác định mẫu số là hằng hay biến trước khi dùng quy tắc.

### Số hạng được cộng có thể phụ thuộc vào quá trình

Tuyến tính với một số hạng cố định t không tự cho công thức E[N*X]=E[N]E[X] khi N cũng ngẫu nhiên. Chẳng hạn N nhận1 hoặc2 đồng xác suất, X=N, thì E[NX]=E[N²]=5/2, còn E[N]E[X]=9/4.

Với một quá trình có nhiều nhất U bước, có thể viết tổng chi phí dưới dạng U hạng, dùng chỉ báo bước i có xảy ra để mỗi hạng bằng0 khi quá trình đã dừng. Nhưng khi tính E[chi phí_i*I_bước_i], vẫn phải giữ đúng quan hệ phụ thuộc của hai đại lượng.

Không ghép “số bước kỳ vọng” với “chi phí một bước kỳ vọng” thành tích mà chưa có định lý hoặc một mô hình cụ thể bảo đảm điều đó. Chọn cách tách tổng đúng trên từng kết quả là bước quan trọng hơn việc nhận ra một dấu cộng trong biểu thức.

## 15. Khi xác suất biên chưa có công thức đơn giản

Tuyến tính có thể giảm độ khó nhưng không tự tính mọi xác suất. Sau khi đặt chỉ báo, vẫn có thể cần:

- Đếm tổ hợp để biết một phần tử hoặc một cặp được chọn bao nhiêu lần.
- Quy hoạch động để biết xác suất đạt một trạng thái.
- Tính phần bù để biết một loại có xuất hiện không.
- Điều kiện hóa theo một lựa chọn hoặc trạng thái dễ xử lý.
- Một lượt quét, cấu trúc dữ liệu hoặc công thức số học để cộng nhiều xác suất nhanh hơn.

Ví dụ nếu hai phần tử không được chọn độc lập từ các đoạn, số cặp thuận lợi chia cho tích độ dài có thể sai. Tuyến tính cho E[nghịch thế]=ΣP(A_i>A_j) vẫn đúng; chỉ phần tính xác suất cặp phải đổi theo phân phối chung.

### Điều kiện hóa rồi cộng

Nếu một biến hữu hạn Y chia không gian mẫu thành các trường hợp, có thể tính:

\[
\mathbb E[X]=\sum_y\Pr(Y=y)\,\mathbb E[X\mid Y=y].
\]

Đây là trung bình có trọng số trên các trường hợp của Y. Bên trong mỗi trường hợp, lại có thể dùng tính tuyến tính nếu X tách thành tổng.

Không lấy trung bình đều các kỳ vọng có điều kiện khi xác suất các trường hợp khác nhau. Cũng không coi một biến vẫn ngẫu nhiên trong điều kiện đó là hằng số chỉ vì đã cố định một biến khác.

Trong nhiều bài quá trình, xét bước đầu dẫn tới các phương trình kỳ vọng theo trạng thái. Nếu có một trạng thái tự quay lại, có thể xuất hiện E ở cả hai vế và cần giải phương trình, đồng thời xác nhận quá trình có kỳ vọng hữu hạn. Đó là phần mô hình bổ sung; không được ép mọi bài quá trình về một tổng chỉ báo có xác suất đoán sẵn.

### Chọn cách cộng phù hợp ràng buộc

N chỉ báo thường cho O(n) xác suất, nhưng chỉ báo theo cặp có O(n²) phần và chỉ báo theo tập con có thể có2^n phần. Tính tuyến tính không tự làm số phần trở thành nhỏ.

Bài nghịch thế có n<=3000 nên duyệt khoảng4.5 triệu cặp là một hướng phù hợp về số lượng thao tác. Nếu n tăng tới200000, công thức tổng theo cặp vẫn đúng nhưng vòng O(n²) không đáp ứng cùng cách đánh giá. Cần khai thác cấu trúc phân phối, thứ tự giá trị hoặc một cách tổng hợp khác.

Phải tách hai câu hỏi: đại lượng đã được biểu diễn đúng chưa, và số lượng phần cần tính có phù hợp giới hạn không. Một công thức kỳ vọng đúng là nền tảng, chưa phải toàn bộ thuật toán nhanh.

## 16. Số thực, phân số chính xác và biểu diễn modulo

Ba dạng đầu ra phục vụ ba hợp đồng khác nhau:

| Dạng | Ý nghĩa | Điểm cần xét |
|---|---|---|
| Số thực | Xấp xỉ giá trị kỳ vọng trên trục số | Sai số, độ chính xác và định dạng theo đề |
| Phân số chính xác | Một số hữu tỉ với tử và mẫu | Tích mẫu, rút gọn và miền kiểu số |
| Giá trị modulo | Mã đại số a*b^(-1) khi mẫu khả nghịch | Điều kiện inverse và phép nhân trung gian |

Với đầu ra số thực, `ways / totalWays` sẽ là chia nguyên nếu cả hai toán hạng nguyên. Cần đưa phép chia sang kiểu số thực trước khi tính. Tổng nhiều số thực còn có sai số tích lũy; chọn kiểu và cách cộng theo quy mô cùng yêu cầu sai số của đề.

Với phân số chính xác, không nhân mọi mẫu số vào một biến máy mà bỏ qua cận. Có thể cần rút gọn, quản lý mẫu chung hoặc dùng số nguyên đủ rộng theo bài. Trong bài hoàn chỉnh, từng xác suất được đổi sang modulo ngay, nên không lưu tử–mẫu của toàn kỳ vọng.

Với đầu ra modulo, không chuyển từ một xấp xỉ số thực sang một số nguyên rồi lấy dư để tạo đại diện hữu tỉ. Phải tính tử,mẫu theo số học đã được định nghĩa và dùng nghịch đảo hợp lệ.

Một bất đẳng thức như0<=E[X]<=n(n-1)/2 áp dụng cho kỳ vọng thực, không áp dụng trực tiếp cho số dư in ra. Số750000006 biểu diễn3/4 trong ví dụ vẫn đúng dù vượt xa số cặp của dãy.

Tương tự, một đại diện bằng0 không chứng minh kỳ vọng thực bằng0. Hai số hữu tỉ khác nhau có thể có cùng biểu diễn modulo. Khi kiểm tra tính đúng theo giá trị thực trên dữ liệu nhỏ, dùng phân số hoặc cách tính đủ chính xác chứ không suy ra mọi tính chất từ số dư.
## 17. Quy trình áp dụng trong một bài lập trình

Có thể dùng trình tự sau để biến ý tưởng kỳ vọng thành lời giải cụ thể:

1. **Mô tả cơ chế ngẫu nhiên.** Các kết quả nào đồng khả năng, có hoàn lại hay không, những lựa chọn nào độc lập?
2. **Đặt tên biến cần hỏi.** Nó đếm số lần, số loại, số cặp hay tổng trọng số? Có tính phần tử bằng nhau hoặc chồng lấn không?
3. **Viết đẳng thức trên từng kết quả.** Chẳng hạn X=Σ I_(i,j), không chỉ nói “có thể dùng tuyến tính”.
4. **Tính kỳ vọng từng phần.** Với chỉ báo là xác suất sự kiện; xác định rõ nơi dùng đối xứng, tổ hợp hoặc độc lập.
5. **Tối ưu tổng các phần.** Đếm số chỉ báo và chi phí mỗi xác suất; tránh liệt kê những giá trị có thể tổng hợp bằng công thức.
6. **Chọn biểu diễn số.** Số thực, phân số chính xác hay modulo theo đúng đề; kiểm tra mẫu số và trung gian.
7. **Đối chiếu độc lập trên ca nhỏ.** Liệt kê các kết quả cơ sở khi còn ít, rồi so với kỳ vọng từ công thức.

Một mô tả đủ rõ cho bài hoàn chỉnh là:

> Số nghịch thế bằng tổng chỉ báo của từng cặp i<j. Mỗi xác suất cặp được tính bằng số lựa chọn x>y chia tích độ dài hai đoạn vì các phần tử độc lập,đều. Đếm lựa chọn thuận lợi bằng hai miền tổng hợp trong O(1),đổi mẫu sang nghịch đảo hợp lệ rồi cộng. Các chỉ báo cặp không cần độc lập; tổng thời gian O(n²+n log MOD).

Đoạn giải thích này nối đúng đối tượng, xác suất, thuật toán và số học. Nó cụ thể hơn việc chỉ ghi “theo linearity of expectation” rồi đưa một công thức chưa rõ mẫu số.

### Học cách nhận ra phần không cần tính

Trong bài nghịch thế, không cần phân phối của tổng X, không cần xác suất hai nghịch thế cùng xảy ra và không cần tạo một dãy ngẫu nhiên mẫu. Những dữ liệu đó có thể hữu ích cho một bài khác,nhưng E[X] không yêu cầu chúng.

Nếu đề đổi sang P(X=0),P(X>=K) hoặc E[X²],không giữ nguyên lời giải cộng xác suất từng cặp rồi coi đã đủ. Mục tiêu mới chứa quan hệ giữa các sự kiện hoặc một hàm khác của tổng.

Chính việc xác định đủ thông tin cho câu hỏi đang giải giúp giảm thời gian và bộ nhớ mà vẫn có chứng minh đúng.

## 18. Những lỗi thường gặp

| Lỗi | Hậu quả hoặc cách sửa |
|---|---|
| Yêu cầu các chỉ báo độc lập trước khi cộng kỳ vọng | Bỏ lỡ những cách tách hợp lệ; tuyến tính không cần giả thiết đó |
| Từ các phần tử độc lập suy mọi cặp sự kiện độc lập | Các chỉ báo có thể dùng chung phần tử và phụ thuộc nhau |
| Cộng xác suất sự kiện rồi gọi đó là xác suất có ít nhất một | Đang tính kỳ vọng số sự kiện, có thể đếm nhiều lần cùng một kết quả |
| Tách E[XY] thành E[X]E[Y] mà không có lập luận | Tính tuyến tính không áp dụng cho tích theo cách này |
| Thay E[X/Y] bằng E[X]/E[Y] với mẫu ngẫu nhiên | Lấy trung bình một tỉ số khác tỉ số hai trung bình |
| Tách theo từng lần rút để đếm số loại khác nhau | Một loại xuất hiện nhiều lần bị tính nhiều lần; cần chỉ báo theo loại |
| Chia đều cho số giá trị khác nhau của X | Các giá trị của X có thể không đồng khả năng |
| Dùng mẫu số tích độ dài khi hai lựa chọn bị ràng buộc | Các cặp giá trị chưa chắc đồng khả năng theo tích hai phân phối |
| Cho mọi cặp thứ tự có xác suất1/2 dù có thể hòa | Phải loại các trường hợp bằng nhau trong điều kiện nghịch thế nghiêm ngặt |
| Đếm y<=x thay vì y<x | Nhận thêm cặp bằng nhau; kiểm tra ranh giới x=L_j và x=R_j |
| Dùng độ dài R-L cho đoạn đóng | Thiếu một giá trị; phải là R-L+1 |
| Duyệt các giá trị trong từng đoạn để tính xác suất | Không phù hợp khi đoạn có hàng tỷ giá trị; cần tổng cấp số cộng |
| Tính inverse trong mọi cặp dù cùng độ dài đã biết | Lặp O(log MOD) không cần thiết; tiền xử lý theo từng vị trí |
| Nhân ba phần dư rồi mới `%` | Có thể vượt kiểu dù từng phần dư nhỏ |
| Dùng `/` của C++ để chia xác suất modulo | Không tạo đúng đại diện hữu tỉ; cần inverse tồn tại |
| Kiểm tra số dư đáp án phải không vượt số cặp | Cận đó thuộc kỳ vọng thực, không thuộc biểu diễn modulo |

### Phân biệt mô hình sai với cài đặt sai

Nếu công thức dùng xác suất1/2 cho các cặp có khả năng bằng nhau, đó là lỗi mô hình; sửa một dấu `%` không giúp được. Nếu công thức xác suất đúng nhưng miền giữa dùng sai dấu bằng, đó là lỗi đếm cặp trong cài đặt.

Nếu mọi tử số cặp đúng nhưng đầu ra modulo sai, kiểm tra độ dài đoạn,nghịch đảo,mẫu số và thứ tự giảm các phép nhân. Tách các lớp đối chiếu giúp tránh sửa nhiều phần cùng lúc mà không biết nguyên nhân.

Một ví dụ nhỏ như hai đoạn cùng là[2,2] có đáp án0 có thể phát hiện lỗi dấu rõ hơn một bộ lớn không biết kỳ vọng cụ thể. Các ca cấu trúc nhỏ nên được giữ ngay cả sau khi đã thử số lớn.

## 19. Tự tạo ca kiểm thử và đối chiếu

Các gợi ý dưới đây phục vụ quá trình luyện tập. Chúng chưa phải thông báo mã đã được biên dịch,đã chạy hay đã nhận Accepted từ hệ thống chấm.

### Kiểm tra hàm đếm tử số độc lập

Với hai đoạn nhỏ,duyệt mọi x ở đoạn thứ nhất và mọi y ở đoạn thứ hai,tăng một biến khi x>y. So số nguyên W trực tiếp với countGreaterPairs trước khi thêm phần chia xác suất hoặc modulo.

| Đoạn X | Đoạn Y | W đúng | Điều được kiểm tra |
|---|---|---:|---|
| [2,2] | [2,2] | 0 | Hòa không tính |
| [3,3] | [1,1] | 1 | Mọi lựa chọn đều thuận lợi |
| [1,1] | [3,3] | 0 | Không có lựa chọn thuận lợi |
| [1,3] | [3,5] | 0 | Hai đoạn chạm tại một đầu nhưng không có x>y |
| [1,2] | [1,2] | 1 | Chỉ cặp(2,1) |
| [0,2] | [0,2] | 3 | Nhiều cặp hòa và có giá trị0 |
| [2,2] | [0,2] | 2 | Loại đúng y=2 |
| [0,2] | [2,2] | 0 | Đoạn thứ hai là một điểm |
| [2,5] | [1,3] | 9 | Miền giữa và miền nhận toàn bộ cùng đóng góp |

Các ca còn nên có miền giữa rỗng,miền cuối rỗng,cấp số cộng có số lượng chẵn và lẻ. Đó là những nhánh mà một ví dụ tổng quát duy nhất chưa chắc bao phủ.

Với hai đoạn cùng[0,10^9], tử số thuận lợi đúng bằng:

\[
\frac{1000000001\cdot1000000000}{2}
=500000000500000000.
\]

Giá trị này kiểm tra cận kiểu số và tổng cấp số cộng,nhưng không nên tạo đáp án tham chiếu bằng một phép nhân sai kiểu trước khi chia.

### Phân hoạch mọi cặp thành nhỏ hơn,bằng nhau,lớn hơn

Với các đoạn A,B,gọi W(A,B) là số cặp x thuộc A,y thuộc B có x>y. Số cặp bằng nhau là số nguyên nằm trong phần giao hai đoạn:

\[
E_{=}=
\max\bigl(0,\min(R_A,R_B)-\max(L_A,L_B)+1\bigr).
\]

Mỗi cặp giá trị rơi đúng một trong ba quan hệ, nên:

\[
W(A,B)+W(B,A)+E_{=}=d_Ad_B.
\]

Đẳng thức này kiểm tra đồng thời dấu nghiêm ngặt và phần hòa. Nếu thay cả hai hàm bằng đếm>=,những cặp hòa bị tính thừa và quan hệ thất bại.

Đồng thời cần0<=W(A,B)<=d_A*d_B. Các cận chỉ là điều kiện cần; một hàm sai vẫn có thể trả một số trong khoảng nên phải đi cùng các giá trị trực tiếp ở miền nhỏ.

Trong miền đầu mút của bài,tích hai độ dài vừa long long. Khi dùng đẳng thức cho một miền lớn hơn,chính công cụ kiểm tra cũng cần kiểu trung gian thích hợp.

### Liệt kê toàn bộ dãy trên dữ liệu rất nhỏ

Chọn n nhỏ và độ dài từng đoạn nhỏ sao cho tích D=prod d_i còn đủ ít để liệt kê. Vì các phần tử độc lập và đều,mỗi dãy trong tích Descartes có cùng xác suất1/D.

Với mỗi dãy,có thể đếm nghịch thế trực tiếp bằng hai vòng i<j. Cộng các số nghịch thế thành T. Kỳ vọng tham chiếu là phân số T/D.

Cách này không dùng công thức xác suất từng cặp hoặc cấp số cộng cần kiểm tra. Nó tạo một đối chiếu độc lập cho toàn bộ ý tưởng cộng kỳ vọng.

Ví dụ ba đoạn cùng[1,2] có tám dãy:

| Dãy | Số nghịch thế |
|---|---:|
| 1,1,1 | 0 |
| 1,1,2 | 0 |
| 1,2,1 | 1 |
| 1,2,2 | 0 |
| 2,1,1 | 2 |
| 2,1,2 | 1 |
| 2,2,1 | 2 |
| 2,2,2 | 0 |

Tổng số nghịch thế qua tám kết quả là6,nên E[X]=6/8=3/4. Kỳ vọng từ ba xác suất1/4 phải bằng đúng phân số đó.

Khi so với đầu ra modulo,chuyển T/D sang dạng modulo bằng một cách số học đúng. Nếu giữ D nhỏ hơn MOD và dương,nghịch đảo D tồn tại. Không tính T/D bằng chia nguyên rồi mới đổi sang modulo.

Với phân phối không đều,trung bình đều các dãy không còn là oracle đúng;phải gắn trọng số xác suất theo mô hình. Bài chính dùng độc lập và đều nên phép liệt kê trên phù hợp.

### Các ca kiểm tra toàn chương trình

- N=1 với đoạn bất kỳ:không có cặp,đáp án0.
- Mọi đoạn là cùng một điểm:mọi cặp hòa,đáp án0.
- Các đoạn là các điểm tăng không giảm:không có nghịch thế.
- Các đoạn là các điểm giảm nghiêm ngặt:có đúng n(n-1)/2 nghịch thế cố định.
- Các điểm cố định tạo dãy3,1,2:đáp án2.
- Hai đoạn cùng[0,2]:xác suất nghịch thế1/3,đại diện modulo là333333336.
- Ba đoạn cùng[1,2]:kỳ vọng3/4,đại diện750000006.
- Ba đoạn[1,2],[2,3],[1,1]:kỳ vọng3/2,đại diện500000005.

Các đoạn một điểm giúp đối chiếu với một bài đếm nghịch thế xác định thông thường. Các đoạn có độ dài lớn hơn1 kiểm tra phần xác suất,mẫu số và quy tắc bỏ hòa.

### Nhiều đoạn giống nhau có công thức tham chiếu

Nếu mọi đoạn đều là cùng một đoạn có d>=1 số nguyên,các lựa chọn vẫn độc lập. Có d(d-1)/2 cặp giá trị x>y trong d² cặp, nên:

\[
\Pr(A_i>A_j)=\frac{d-1}{2d},
\qquad
\mathbb E[X]=C(n,2)\frac{d-1}{2d}.
\]

D=1 cho0,d=2 cho xác suất cặp1/4. Khi d tăng,xác suất tiến gần1/2 nhưng không bằng1/2 ở một d hữu hạn do còn khả năng hòa.

Không nhầm mô hình này với một hoán vị đều của n giá trị khác nhau. Hoán vị không có hòa và các phần tử không độc lập; nó cho n(n-1)/4. Cả hai dùng tuyến tính nhưng xác suất biên khác nhau.

### Các biến đổi giữ quan hệ so sánh

Cộng cùng một hằng số c vào hai đầu của mọi đoạn giữ các độ dài và mọi quan hệ A_i>A_j. Nếu các đầu mút mới vẫn trong miền bài,toàn kỳ vọng phải giữ nguyên.

Hỏi một trường hợp nhiều lần hoặc thay cách cấp phát dữ liệu không được đổi đáp án. Nếu chương trình được mở rộng để có nhiều bộ test,phải đặt lại answer và dữ liệu nghịch đảo theo bộ hiện tại.

Đảo ngược thứ tự các đoạn không nói chung giữ kỳ vọng. Với mỗi cặp không hòa,một hướng thứ tự tính nghịch thế khi lớn hơn,hướng đảo tính khi nhỏ hơn. Do đó:

\[
\mathbb E[X_{\mathrm{gốc}}]+
\mathbb E[X_{\mathrm{đảo}}]
=C(n,2)-\sum_{i<j}\Pr(A_i=A_j).
\]

Xác suất bằng nhau là kích thước giao hai đoạn chia d_i*d_j theo mô hình đều,độc lập. Với các điểm cố định phân biệt,hai số nghịch thế của dãy và dãy đảo cộng thành C(n,2).

Quan hệ này là kiểm tra thêm,chưa thay cho oracle trực tiếp. Một cặp chương trình sai có thể cùng thỏa một số đẳng thức,đặc biệt nếu dùng lại cùng một công thức lỗi ở cả hai phía.

### Mô phỏng chỉ là bằng chứng gần đúng

Có thể tạo nhiều dãy ngẫu nhiên theo đúng mô hình,đếm số nghịch thế thật rồi lấy trung bình để quan sát nó gần kỳ vọng thực. Sự lệch do ngẫu nhiên không tự chứng minh công thức sai,và việc gần nhau trong một lần thử không chứng minh công thức đúng.

Mô phỏng không phải cách xác nhận chính xác đầu ra modulo. Không lấy các số dư của điểm số rồi trung bình chúng như số thực,hoặc đổi một trung bình mẫu thành một số dư và mong nó gần số dư kỳ vọng. Sự gần trên trục số thực không chuyển thành sự gần của hai đại diện modulo.

Để kiểm tra chính xác trên dữ liệu nhỏ,ưu tiên liệt kê toàn bộ kết quả cùng phân số tham chiếu. Mô phỏng là công cụ quan sát bổ sung khi không thể liệt kê,chứ không thay điều kiện toán học của mô hình.

### Đọc phản hồi từ hệ thống chấm

Nếu bị Wrong Answer,trước hết kiểm tra đang đếm nghịch thế nghiêm ngặt hay có tính bằng nhau. Tách từng cặp sai để đối chiếu ways theo phép đếm trực tiếp trước khi xem phần nghịch đảo.

Nếu sai chỉ ở xác suất không nguyên,kiểm tra chia nguyên thay cho inverse,độ dài đoạn có cộng1 và giả thiết mẫu khả nghịch. Nếu sai khi hai đoạn chạm nhau hoặc là một điểm,kiểm tra các biên L_j+1,R_j,R_j+1 của hàm đếm.

Nếu chỉ sai ở số lớn,kiểm tra kiểu của cấp số cộng,tích ways và các phép nhân phần dư. Không nhận định đó là sai số số thực vì chương trình hoàn chỉnh không dùng số thực.

Nếu bị Time Limit Exceeded,xem có duyệt từng giá trị trong đoạn,tính inverse lại cho mọi cặp hoặc liệt kê toàn bộ dãy hay không. Nếu tăng n ngoài miền đã chọn,vòng O(n²) có thể không còn phù hợp dù từng cặp đã O(1).

Nếu bị Memory Limit Exceeded,kiểm tra có lưu ma trận xác suất n² hoặc toàn bộ kết quả ngẫu nhiên không cần thiết. Bài chỉ cần tích lũy đáp án theo từng cặp và giữ dữ liệu O(n).

Các bước kiểm tra cần đi cùng chứng minh kỳ vọng,tính xác suất và cận kiểu. Một kết quả thực nghiệm trên vài ca không thay cho các bất biến đã dùng để bỏ việc xét toàn bộ không gian mẫu.

## 20. Câu hỏi tự kiểm tra

1. **Tính tuyến tính có yêu cầu các biến độc lập không?** Không;với tổng hữu hạn có kỳ vọng xác định,có thể cộng kỳ vọng dù các biến phụ thuộc.
2. **Kỳ vọng một biến chỉ báo bằng gì?** Xác suất sự kiện mà nó chỉ báo xảy ra.
3. **Điều gì cần chứng minh trước khi lấy kỳ vọng một tổng?** Đại lượng cần hỏi bằng đúng tổng đó trên từng kết quả của quá trình.
4. **Hai sự kiện độc lập có làm xác suất hợp bằng tổng không?** Không;muốn cộng trực tiếp cho xác suất hợp cần tính không giao nhau,hoặc xử lý giao bằng cách khác.
5. **Lấy mẫu không hoàn lại có cấm dùng chỉ báo không?** Không;xác suất biên được tính theo cơ chế không hoàn lại,còn tuyến tính vẫn đúng.
6. **Vì sao mỗi cặp nghịch thế không luôn có xác suất1/2?** Phân phối hai vị trí có thể khác nhau hoặc có khả năng hòa.
7. **Trong bài hoàn chỉnh,độc lập được dùng ở đâu?** Để các cặp giá trị của hai đoạn đồng khả năng theo mẫu số tích độ dài;không dùng để cộng các chỉ báo cặp.
8. **Với x=R_j,có bao nhiêu y trong đoạn j nhỏ hơn x?** R_j-L_j,loại y=R_j vì yêu cầu nghiêm ngặt.
9. **Vì sao không tính E[X/Y] bằng E[X]/E[Y] nói chung?** Chia cho một biến ngẫu nhiên là phép phi tuyến,không thuộc quy tắc tuyến tính.
10. **Trọng số ngẫu nhiên có kéo ra ngoài kỳ vọng như hằng số không?** Không;phải xét E[W_i I_i] và quan hệ của chúng.
11. **Tổng có O(n²) chỉ báo có tự thành O(n) nhờ tuyến tính không?** Không;vẫn cần tính hoặc tổng hợp số lượng phần đó theo ràng buộc.
12. **Tại sao đại diện750000006 có thể biểu diễn kỳ vọng nhỏ hơn1?** Nó là3*4^(-1) modulo1000000007,không phải xấp xỉ thực của3/4.
13. **Có thể dùng inverse của một độ dài bằng0 modulo p không?** Không;phải giữ điều kiện khả nghịch hoặc dùng một biểu diễn thích hợp khác.
14. **Oracle nhỏ cho bài nghịch thế có thể xây thế nào?** Liệt kê mọi dãy đồng khả năng,đếm nghịch thế trực tiếp rồi lấy tổng chia số dãy bằng phân số chính xác.
15. **Mô phỏng gần công thức có chứng minh đáp án modulo đúng không?** Không;nó chỉ là bằng chứng gần đúng trên giá trị thực và tập thử cụ thể.
16. **Cần biết phân phối toàn bộ số nghịch thế để tính E[X] không?** Không;tổng xác suất từng cặp là đủ nhờ tuyến tính.

Khi giải một bài kỳ vọng,hãy chọn đóng góp nhỏ có xác suất dễ tính và giữ đẳng thức tổng đúng trên mỗi kết quả. Từ đó mới dùng tuyến tính,tối ưu cách cộng và chọn biểu diễn số;những bước này giúp tránh phải xử lý toàn bộ không gian mẫu mà vẫn có lời giải đúng dưới giới hạn thời gian,bộ nhớ của đề.