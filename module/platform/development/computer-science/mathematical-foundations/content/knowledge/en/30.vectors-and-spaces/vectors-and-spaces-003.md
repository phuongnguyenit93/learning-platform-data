# Không gian vectơ và các tiên đề

Một vectơ có thể được biểu diễn bằng một cặp tọa độ, nhưng các phép cộng và nhân với một số còn xuất hiện ở nhiều đối tượng khác: ma trận, đa thức, hàm số hoặc tín hiệu. Những đối tượng đó có chung cấu trúc đại số nào để ta có thể biến đổi chúng theo cùng một hệ quy tắc?

**Không gian vectơ** trả lời bằng một tập các tiên đề. Thay vì định nghĩa vectơ chỉ bằng hình mũi tên hay mảng số, ta xác định một tập đối tượng, phép cộng, phép nhân vô hướng và những quy tắc chúng phải thỏa. Cách nhìn này giúp chuyển các chứng minh và thuật toán tuyến tính giữa nhiều loại dữ liệu.

## 1. Một cấu trúc gồm tập hợp và các phép toán

Để định nghĩa không gian vectơ, cần có:

1. Một trường vô hướng \(\mathbb F\), thường là \(\mathbb R\) hoặc \(\mathbb C\).
2. Một tập không rỗng V, các phần tử được gọi là vectơ.
3. Phép cộng hai vectơ:

\[
+:V\times V\longrightarrow V.
\]

4. Phép nhân một vô hướng với một vectơ:

\[
\cdot:\mathbb F\times V\longrightarrow V.
\]

Tập V cùng những phép toán này là không gian vectơ trên \(\mathbb F\) nếu thỏa các tiên đề ở phần sau.

Một trường là một hệ vô hướng có phép cộng, trừ, nhân và phép chia cho mọi phần tử khác 0, với các quy tắc đại số tương thích. Trong bài, ta chủ yếu dùng trường số thực. Ký hiệu \(a,b\) thường chỉ vô hướng, còn \(u,v,w\) chỉ vectơ.

### 1.1. Không chỉ cần biết tập V

Cùng một tập có thể được trang bị những phép toán khác nhau. Vì vậy, phát biểu “V là không gian vectơ” cần được hiểu kèm trường vô hướng và phép toán đang xét.

Ví dụ, với \(\mathbb R^2\), các phép toán thông thường là:

\[
(x_1,x_2)+(y_1,y_2)=(x_1+y_1,x_2+y_2),
\]

\[
a(x_1,x_2)=(ax_1,ax_2).
\]

Chúng khác với việc nối hai cặp thành một bộ bốn số. Một hàm trong chương trình có tên “add” không tự là phép cộng vectơ nếu cách tính không thỏa các tiên đề.

## 2. Tính đóng của các phép toán

Hai ánh xạ trong định nghĩa có đầu ra thuộc V, nên đã bao hàm tính đóng:

\[
u,v\in V\Longrightarrow u+v\in V,
\]

\[
a\in\mathbb F,\ v\in V\Longrightarrow av\in V.
\]

Khi kiểm tra một tập con của \(\mathbb R^n\), tính đóng thường là điểm cần kiểm tra trước. Dù phép cộng được định nghĩa trên cả \(\mathbb R^n\), kết quả cộng hai phần tử của tập con vẫn có thể đi ra ngoài tập con đó.

Ví dụ, hai vectơ có mọi tọa độ không âm cộng lại vẫn không âm, nhưng nhân với \(-1\) thường tạo tọa độ âm. Tập này đóng với phép cộng nhưng chưa đóng với mọi vô hướng thực.

Một số tài liệu liệt kê tính đóng thành hai tiên đề riêng; tài liệu khác đặt nó ngay trong kiểu của hai phép toán như bài này. Hai cách trình bày không thay đổi nội dung toán học.

## 3. Các tiên đề của phép cộng vectơ

Với mọi \(u,v,w\in V\), cần có bốn tính chất sau.

### 3.1. Kết hợp

\[
\boxed{(u+v)+w=u+(v+w).}
\]

Nhờ đó, tổng nhiều vectơ không phụ thuộc cách đặt dấu ngoặc. Có thể viết \(u+v+w\) mà không gây nhập nhằng về nhóm phép cộng.

### 3.2. Giao hoán

\[
\boxed{u+v=v+u.}
\]

Đổi thứ tự hai vectơ không làm thay đổi tổng.

### 3.3. Tồn tại vectơ không

Có một phần tử \(0_V\in V\) sao cho:

\[
\boxed{v+0_V=v\qquad\text{với mọi }v\in V.}
\]

Nhờ giao hoán, cũng có \(0_V+v=v\). Vectơ không được xác định bởi vai trò phần tử trung hòa của phép cộng, không chỉ bởi cách nó được ghi trên giấy.

Trong \(\mathbb R^n\), nó là bộ có mọi tọa độ bằng 0. Trong không gian hàm, nó là hàm luôn bằng 0.

### 3.4. Tồn tại vectơ đối

Với mỗi \(v\in V\), có một phần tử \(-v\in V\) sao cho:

\[
\boxed{v+(-v)=0_V.}
\]

Phép trừ được định nghĩa từ phép cộng và vectơ đối:

\[
u-v=u+(-v).
\]

Bốn tính chất cộng nói rằng V là một nhóm giao hoán đối với phép cộng. Không cần biết lý thuyết nhóm trước để dùng định nghĩa; thuật ngữ này chỉ gom lại chính bốn yêu cầu vừa nêu.

## 4. Các tiên đề của phép nhân vô hướng

Với mọi \(a,b\in\mathbb F\), \(u,v\in V\), cần có bốn tính chất tương thích.

### 4.1. Nhân vô hướng liên tiếp

\[
\boxed{a(bv)=(ab)v.}
\]

Vế phải dùng phép nhân ab trong trường. Vế trái dùng hai lần phép nhân vô hướng với vectơ. Tiên đề nói hai cách thực hiện phải cho cùng kết quả.

### 4.2. Vô hướng 1 tác động như phép đồng nhất

\[
\boxed{1_{\mathbb F}v=v.}
\]

Nhân một vectơ với đơn vị của trường không làm đổi vectơ đó.

### 4.3. Phân phối trên tổng vectơ

\[
\boxed{a(u+v)=au+av.}
\]

Có thể cộng vectơ trước rồi nhân vô hướng, hoặc nhân từng vectơ rồi cộng.

### 4.4. Phân phối trên tổng vô hướng

\[
\boxed{(a+b)v=av+bv.}
\]

Vế trái cộng trong trường trước, vế phải cộng hai vectơ sau khi nhân. Hai phép cộng khác loại được nối bằng tiên đề này.

Tính đóng cùng tám tính chất ở hai phần trên tạo định nghĩa đầy đủ. Các quy tắc quen thuộc như \(0_{\mathbb F}v=0_V\) là hệ quả, không cần thêm làm tiên đề riêng.

## 5. Phân biệt kiểu của các ký hiệu

Một số ký hiệu giống nhau được dùng cho nhiều phép toán:

| Biểu thức | Loại của đầu vào | Loại của kết quả |
|---|---|---|
| \(u+v\) | Hai vectơ | Vectơ |
| \(a+b\) | Hai vô hướng | Vô hướng |
| \(av\) | Vô hướng và vectơ | Vectơ |
| \(ab\) | Hai vô hướng | Vô hướng |

Không có một phép nhân hai vectơ uv trong định nghĩa không gian vectơ. Tích vô hướng, tích có hướng hoặc tích ma trận là những cấu trúc bổ sung khi được định nghĩa riêng.

Tương tự, \(0_{\mathbb F}\) là số không trong trường, còn \(0_V\) là vectơ không. Khi ngữ cảnh rõ, người ta thường cùng viết là 0, nhưng trong chứng minh nên nhận ra chúng có vai trò khác nhau.

Không gian vectơ cũng chưa yêu cầu có độ dài, góc, khoảng cách hay tọa độ được chọn sẵn. Những khái niệm hình học đó cần thêm cấu trúc hoặc một lựa chọn biểu diễn.

## 6. Các hệ quả cơ bản từ tiên đề

### 6.1. Vectơ không là duy nhất

Giả sử e và f đều là phần tử trung hòa của phép cộng. Ta có:

\[
e=e+f=f.
\]

Vì vậy không có hai vectơ không khác nhau trong cùng cấu trúc.

### 6.2. Vectơ đối là duy nhất và có luật khử

Nếu \(u+v=u+w\), cộng \(-u\) vào hai vế rồi dùng kết hợp cho:

\[
v=w.
\]

Đó là luật khử của phép cộng. Nếu v và w đều là đối của u, ta có \(u+v=0_V=u+w\), nên v bằng w.

Luật khử cho phép “chuyển vế” một cách có cơ sở, thay vì coi đó là một thao tác ký hiệu tùy ý.

### 6.3. Vô hướng 0 nhân vectơ cho vectơ không

Dùng phân phối theo vô hướng:

\[
0_{\mathbb F}v=(0_{\mathbb F}+0_{\mathbb F})v
=0_{\mathbb F}v+0_{\mathbb F}v.
\]

Khử một bản sao của \(0_{\mathbb F}v\) cho:

\[
\boxed{0_{\mathbb F}v=0_V.}
\]

### 6.4. Nhân vectơ không với mọi vô hướng vẫn là vectơ không

Vì \(0_V+0_V=0_V\):

\[
a0_V=a(0_V+0_V)=a0_V+a0_V.
\]

Khử cho:

\[
\boxed{a0_V=0_V.}
\]

### 6.5. Nhân với -1 tạo vectơ đối

Ta có:

\[
v+(-1_{\mathbb F})v
=(1_{\mathbb F}-1_{\mathbb F})v
=0_{\mathbb F}v=0_V.
\]

Do vectơ đối duy nhất:

\[
\boxed{(-1_{\mathbb F})v=-v.}
\]

### 6.6. Khi nào av bằng vectơ không?

Nếu a khác 0, trường có \(a^{-1}\), nên từ \(av=0_V\):

\[
v=(a^{-1}a)v=a^{-1}(av)=a^{-1}0_V=0_V.
\]

Do đó:

\[
\boxed{av=0_V\iff a=0_{\mathbb F}\text{ hoặc }v=0_V.}
\]

Kết quả này dùng khả năng nghịch đảo mọi vô hướng khác 0 trong trường, không chỉ dùng phép cộng vectơ.

## 7. Ví dụ chuẩn: không gian các bộ tọa độ

Tập:

\[
\mathbb R^n=\{(x_1,\ldots,x_n):x_i\in\mathbb R\}
\]

với cộng và nhân theo từng tọa độ là không gian vectơ trên \(\mathbb R\).

Tính đóng đến từ việc cộng hoặc nhân các số thực vẫn cho số thực. Vectơ không là \((0,\ldots,0)\), còn đối của v là bộ các tọa độ đổi dấu.

Các tiên đề còn lại được kiểm tra theo từng tọa độ. Chẳng hạn:

\[
\begin{aligned}
a(u+v)
&=a(u_1+v_1,\ldots,u_n+v_n)\\
&=(au_1+av_1,\ldots,au_n+av_n)\\
&=au+av.
\end{aligned}
\]

Sự kết hợp của phép cộng cũng theo từng tọa độ nhờ tính kết hợp của số thực. Những tiên đề khác được xác minh bằng cùng cách dùng quy tắc của trường ở từng thành phần.

Ví dụ, nếu:

\[
u=(1,2),\qquad v=(3,-1),
\]

thì:

\[
2u-3v=(2,4)-(9,-3)=(-7,7).
\]

Số lượng tọa độ phải khớp. Một cặp hai số và một bộ ba số không cùng thuộc một \(\mathbb R^n\) cố định để cộng theo định nghĩa này.

## 8. Ma trận, đa thức và hàm cũng có thể là vectơ

### 8.1. Ma trận có kích thước cố định

Tập tất cả ma trận \(r\times c\) trên \(\mathbb F\) là một không gian vectơ với cộng và nhân vô hướng theo từng phần tử.

Vectơ không lúc này là ma trận không. Phần tử đối của A là ma trận -A. Không yêu cầu hai ma trận phải nhân được với nhau bằng phép nhân ma trận để chúng là vectơ trong không gian này.

Kích thước cố định là điều quan trọng: hợp tất cả ma trận mọi kích thước không có phép cộng thông thường xác định cho mọi cặp.

### 8.2. Đa thức

Tập \(\mathbb R[t]\) gồm mọi đa thức hệ số thực là một không gian vectơ. Cộng đa thức và nhân mọi hệ số với một số thực giữ được tính đa thức.

Với một số nguyên \(d\ge0\), tập đa thức bậc không vượt d cũng là không gian vectơ, trong đó có đa thức không. Có thể viết:

\[
p(t)=a_0+a_1t+\cdots+a_dt^d.
\]

Không được thay “không vượt d” bằng “đúng bằng d” mà giữ nguyên kết luận: tập bậc đúng d không chứa đa thức không, và hai đa thức bậc d có thể triệt tiêu hệ số đầu khi cộng.

### 8.3. Không gian hàm

Với một tập miền xác định S cố định, tập các hàm \(f:S\to\mathbb R\) là không gian vectơ theo phép toán tại từng điểm:

\[
(f+g)(s)=f(s)+g(s),
\qquad (af)(s)=af(s).
\]

Vectơ không là hàm \(z(s)=0\) với mọi \(s\in S\). Hai hàm bằng nhau khi chúng có cùng giá trị tại mọi điểm của S.

Những quy tắc trường được áp dụng ở từng s, tương tự cách áp dụng ở từng tọa độ. Một vectơ vì vậy không bắt buộc được lưu bằng một mảng hữu hạn; hàm là một loại đối tượng khác vẫn có cùng cấu trúc đại số.

## 9. Trường vô hướng phải được chỉ rõ

Một tập có thể là không gian vectơ trên trường này nhưng không phải trên trường khác với những phép toán đang dùng.

### 9.1. Số phức

\(\mathbb C\) có thể được xem là không gian vectơ trên \(\mathbb R\) bằng phép cộng số phức và nhân với số thực. Nó cũng là không gian vectơ trên \(\mathbb C\) nếu cho phép vô hướng phức.

Hai cách nhìn có các loại hệ số được phép khác nhau. Khi nghiên cứu tổ hợp tuyến tính, cơ sở hoặc số chiều ở những bài tiếp theo, lựa chọn trường sẽ ảnh hưởng kết quả.

### 9.2. Bộ bit trên trường hai phần tử

Trường \(\mathbb F_2=\{0,1\}\) dùng cộng và nhân theo modulo 2. Khi đó:

\[
1+1=0.
\]

Tập \(\mathbb F_2^n\) là một không gian vectơ. Cộng theo từng tọa độ chính là XOR:

\[
(1,0,1)+(1,1,0)=(0,1,1).
\]

Nhân vô hướng chỉ có hai khả năng: 0 cho vectơ không, 1 giữ vectơ. Mỗi vectơ là đối của chính nó vì \(v+v=0_V\).

Tập các bộ bit không phải không gian vectơ trên \(\mathbb R\) với phép nhân tọa độ thông thường: nhân với \(1/2\) có thể tạo tọa độ không còn là bit.

Điều này cho thấy “dữ liệu là số” chưa đủ xác định cấu trúc. Loại vô hướng và phép toán quyết định những tiên đề nào được thỏa mãn.

## 10. Những tập không phải không gian vectơ với phép toán thông thường

| Tập con của \(\mathbb R^2\) | Điểm không thỏa |
|---|---|
| \(\{(x,y):x,y\ge0\}\) | Không đóng với vô hướng âm |
| \(\{(x,y):x+y=1\}\) | Không chứa vectơ không |
| \(\{(x,y):x^2+y^2=1\}\) | Không chứa vectơ không, không đóng với nhân vô hướng |
| \(\mathbb Z^2\), xét vô hướng thực | Nhân với \(1/2\) có thể ra ngoài tập |
| Hợp hai trục tọa độ | Không đóng với phép cộng |

Ví dụ cho hàng cuối:

\[
u=(1,0),\qquad v=(0,1)
\]

đều nằm trên một trong hai trục. Nhưng:

\[
u+v=(1,1)
\]

không nằm trên trục nào.

Một tập có hình dạng “đường thẳng” chưa chắc là không gian vectơ con theo phép toán thông thường. Đường \(y=2x\) đi qua gốc phù hợp; đường \(y=2x+1\) không chứa gốc nên không phù hợp.

Một phản ví dụ hợp lệ đủ để bác bỏ một tiên đề có lượng từ “với mọi”. Ngược lại, thử vài cặp thuận lợi không chứng minh tiên đề đúng cho toàn bộ tập vô hạn.

## 11. Phép thử không gian con giúp giảm số điều kiện cần kiểm tra

Giả sử W là tập con của một không gian vectơ V, và dùng các phép toán **kế thừa** từ V. W là không gian vectơ con nếu:

1. \(0_V\in W\).
2. Với mọi \(u,v\in W\), có \(u+v\in W\).
3. Với mọi \(a\in\mathbb F,v\in W\), có \(av\in W\).

Không cần chứng minh lại kết hợp, giao hoán và các quy tắc phân phối: chúng đã đúng trong V nên vẫn đúng cho các phần tử thuộc W. Vectơ đối cũng thuộc W vì \(-v=(-1)v\).

Có một dạng kiểm tra gọn tương đương: W không rỗng và:

\[
\boxed{au+bv\in W}
\]

với mọi \(u,v\in W\), \(a,b\in\mathbb F\). Chọn các hệ số thích hợp cho vectơ không, tổng và tích vô hướng.

Phép thử này chỉ áp dụng khi W nằm trong một không gian vectơ đã biết và dùng đúng phép toán kế thừa. Nó không thay thế việc kiểm tra đầy đủ khi ta tự định nghĩa những phép toán mới.

### 11.1. Ví dụ đường qua gốc

Cho:

\[
W=\{(x,y)\in\mathbb R^2:y=2x\}.
\]

Vectơ không thuộc W. Nếu \(u=(x,2x)\), \(v=(z,2z)\), thì:

\[
au+bv=(ax+bz,2(ax+bz))\in W.
\]

Do đó W là không gian con.

### 11.2. Nghiệm của hệ phương trình thuần nhất

Với ma trận A có n cột, tập:

\[
W=\{x\in\mathbb R^n:Ax=0\}
\]

là không gian con. Thật vậy, \(A0=0\), và nếu \(Au=Av=0\):

\[
A(au+bv)=aAu+bAv=0.
\]

Các phép phân phối của phép nhân ma trận ở đây có thể kiểm tra theo các tổng phần tử. Đây là một ứng dụng quan trọng: tập nghiệm thuần nhất có cấu trúc ổn định với các tổ hợp tuyến tính.

Nếu thay vế phải bằng một vectơ b khác 0, tập nghiệm của \(Ax=b\) không chứa vectơ không nên không là không gian con. Khi có nghiệm, tập ấy có thể được mô tả bằng một nghiệm riêng cộng với không gian nghiệm thuần nhất, nhưng đó là một cấu trúc tịnh tiến cần phân biệt.

## 12. Phép toán mới có thể làm đổi cách hiểu vectơ không

Để thấy vai trò của phép toán, xét tập số thực dương:

\[
V=(0,\infty).
\]

Định nghĩa phép cộng mới và nhân vô hướng thực bằng:

\[
x\oplus y=xy,
\qquad a\odot x=x^a.
\]

Theo những phép toán này, V là một không gian vectơ trên \(\mathbb R\). Vectơ không của nó là số 1 vì:

\[
x\oplus1=x.
\]

Đối của x theo phép cộng mới là \(1/x\), vì \(x\oplus(1/x)=1\).

Có thể kiểm tra các tiên đề trực tiếp bằng quy tắc lũy thừa. Một cách nhìn gọn là dùng hàm một-một:

\[
\phi(x)=\ln x
\]

đưa V lên \(\mathbb R\). Nó biến hai phép toán mới thành các phép toán thông thường:

\[
\phi(x\oplus y)=\ln(xy)=\ln x+\ln y,
\]

\[
\phi(a\odot x)=\ln(x^a)=a\ln x.
\]

Vì các kết quả lũy thừa dương vẫn thuộc V và hàm log có hàm ngược mũ, các tiên đề được chuyển tương ứng từ không gian \(\mathbb R\).

Ví dụ này không nói số dương là không gian vectơ với phép cộng và nhân vô hướng thông thường. Nó nói một tập cùng các phép toán được chỉ định mới tạo thành cấu trúc cần xét. Cách gọi vectơ không phải được đọc từ phép cộng, không phải từ hình dạng ký hiệu.

## 13. Kiểm tra bằng chứng minh thay vì chỉ bằng mẫu thử

Để xác nhận một cấu trúc là không gian vectơ, có thể theo trình tự:

1. **Nêu trường và tập:** các phần tử là gì, các vô hướng nào được phép?
2. **Nêu phép toán:** công thức cộng và nhân vô hướng được định nghĩa cho mọi đầu vào cần thiết chưa?
3. **Kiểm tra tính đóng:** đầu ra có còn thuộc tập?
4. **Xác định vectơ không và vectơ đối:** chúng có nằm trong tập và thực hiện đúng vai trò không?
5. **Chứng minh các đồng nhất thức:** dùng phần tử tổng quát, không chỉ vài bộ số.
6. **Nếu là tập con kế thừa:** dùng phép thử không gian con để giảm việc lặp chứng minh.
7. **Nếu muốn bác bỏ:** đưa một phần tử hoặc một cặp đầu vào làm hỏng một yêu cầu.

Mỗi tiên đề là một phát biểu có lượng từ. Chẳng hạn, phân phối trên tổng vectơ phải đúng cho mọi a, u, v. Một lần tính đúng không thay thế chứng minh, nhưng một lần tính sai có thể là phản ví dụ đầy đủ.

Với một tập và trường hữu hạn nhỏ, có thể kiểm tra hết mọi tổ hợp như một cách xác minh hữu hạn. Với \(\mathbb R^n\), kiểm tra ngẫu nhiên bằng chương trình chỉ cung cấp những trường hợp đã thử, không chứng minh mệnh đề cho mọi số thực.

Trong triển khai số dấu phẩy động, các phép toán máy còn có làm tròn; ví dụ tính kết hợp của cộng có thể thất bại do thứ tự làm tròn. Một mảng số dấu phẩy động là cách xấp xỉ tính toán cho mô hình vectơ thực, không đồng nhất hoàn toàn với phép cộng chính xác của số thực trong tiên đề.

## 14. Các tiên đề mở đường cho điều gì?

Từ tính đóng và các quy tắc đại số, mọi tổng hữu hạn:

\[
a_1v_1+\cdots+a_kv_k
\]

đều là vectơ trong V. Đó là một **tổ hợp tuyến tính**. Các khái niệm như tập sinh, độc lập tuyến tính, cơ sở và số chiều đều được xây dựng từ khả năng tạo những tổ hợp này.

Các tiên đề cũng cho phép định nghĩa ánh xạ tuyến tính bằng việc bảo toàn cộng và nhân vô hướng. Khi có cơ sở và tọa độ phù hợp, những ánh xạ đó có thể được biểu diễn bằng ma trận.

Cấu trúc vectơ không tự bảo đảm mọi biến đổi dữ liệu đều tuyến tính. Một thao tác lấy bình phương từng tọa độ thường không bảo toàn cộng; một phép cộng hằng khác 0 thường không gửi vectơ không về vectơ không. Những thao tác đó cần được phân loại riêng dù đầu vào và đầu ra đều là vectơ.

Trong khoa học máy tính, các bộ đặc trưng, tín hiệu và trạng thái có thể được tổ chức trong không gian vectơ để dùng những phương pháp tuyến tính. Việc chọn mô hình này cần kiểm tra ý nghĩa của phép cộng và vô hướng đối với dữ liệu, ngoài khả năng lưu chúng thành một mảng số.

## 15. Các lỗi thường gặp

| Lỗi | Vấn đề | Cách sửa |
|---|---|---|
| Coi mọi vectơ bắt buộc là mũi tên hoặc mảng | Bỏ qua cấu trúc trừu tượng | Nhận diện phần tử qua tập và phép toán |
| Không nêu trường vô hướng | Tính đóng có thể thay đổi theo trường | Ghi rõ \(\mathbb R\), \(\mathbb C\) hoặc trường khác |
| Chỉ kiểm tra cộng đóng | Vẫn có thể thất bại với vô hướng âm hoặc phân số | Kiểm tra cả hai phép toán |
| Coi mọi tập chứa 0 là không gian con | Còn thiếu tính đóng | Dùng đủ phép thử không gian con |
| Cho rằng vectơ không luôn là số 0 được viết sẵn | Nó phụ thuộc phép cộng của cấu trúc | Xác định phần tử trung hòa theo định nghĩa |
| Dùng tập đa thức bậc đúng d như không gian | Không chứa đa thức không và có thể triệt tiêu bậc | Dùng bậc không vượt d nếu đó là tập cần xét |
| Coi tích hai vectơ là một tiên đề | Định nghĩa chưa có phép nhân hai vectơ | Chỉ dùng phép toán đã được chỉ định |
| Đòi có độ dài hoặc góc để là không gian vectơ | Đây là cấu trúc bổ sung | Tách tiên đề vectơ khỏi chuẩn và tích trong |
| Thử vài trường hợp rồi kết luận với mọi đầu vào | Chưa giải quyết lượng từ toàn thể | Viết chứng minh tổng quát hoặc nêu định lý kế thừa |
| Dùng phép thử không gian con cho phép toán mới | Các tính chất không còn tự kế thừa | Kiểm tra lại tiên đề hoặc chuyển qua một cấu trúc tương đương |

## 16. Bài tập tự kiểm tra

### Bài 1: Một tập con có ràng buộc thuần nhất

Tập \(W=\{(x,y,z)\in\mathbb R^3:x+y-z=0\}\) có là không gian con không?

**Lời giải:** Có. Vectơ không thỏa điều kiện. Nếu u, v thỏa phương trình thì mọi \(au+bv\) cũng thỏa vì biểu thức \(x+y-z\) phân phối theo cộng và nhân vô hướng.

### Bài 2: Một phương trình có hằng số

Thay điều kiện thành \(x+y-z=1\). Tập mới có là không gian con theo phép toán thông thường không?

**Lời giải:** Không. Vectơ không không thuộc tập. Một yêu cầu thất bại đã đủ bác bỏ.

### Bài 3: Kiểm tra trường vô hướng

\(\mathbb Z^2\) có là không gian vectơ trên \(\mathbb R\) theo phép toán tọa độ thông thường không?

**Lời giải:** Không. Vectơ \((1,0)\) thuộc tập nhưng \((1/2)(1,0)=(1/2,0)\) không thuộc tập.

### Bài 4: Vectơ đối trong trường hai phần tử

Trong \(\mathbb F_2^3\), vectơ đối của \((1,1,0)\) là gì?

**Lời giải:** Chính nó, vì cộng theo modulo 2 cho \((1,1,0)+(1,1,0)=(0,0,0)\).

### Bài 5: Đa thức

Tập mọi đa thức thực có bậc không vượt 2 có chứa \(p(t)=0\) không? Tập mọi đa thức có bậc đúng 2 có tạo không gian vectơ không?

**Lời giải:** Tập thứ nhất chứa đa thức không theo cách định nghĩa và là không gian vectơ. Tập bậc đúng 2 không chứa đa thức không; thêm nữa, \(t^2+(-t^2)=0\) đi ra khỏi tập đó, nên không là không gian vectơ.

### Bài 6: Phép toán khác thông thường

Trên số thực dương với \(x\oplus y=xy\), \(a\odot x=x^a\), vectơ không và đối của 4 là gì?

**Lời giải:** Vectơ không là 1. Đối theo phép cộng mới của 4 là \(1/4\), vì \(4\oplus(1/4)=1\). Vô hướng 0 cũng gửi 4 về vectơ không: \(0\odot4=4^0=1\).

## 17. Các điểm cần ghi nhớ

Không gian vectơ gồm một tập không rỗng, một trường vô hướng và hai phép toán thỏa tính đóng cùng những quy tắc cộng, nhân vô hướng tương thích. Vectơ được nhận diện bởi cấu trúc này, không chỉ bởi cách vẽ hay cách lưu.

Các quy tắc như \(0v=0_V\), \((-1)v=-v\) và luật khử được chứng minh từ tiên đề. Với tập con dùng phép toán kế thừa, vectơ không và tính đóng theo tổ hợp tuyến tính tạo một phép thử gọn cho không gian con.

Những ví dụ tọa độ, ma trận, đa thức, hàm và bộ bit cho thấy cùng một hệ tiên đề có thể áp dụng cho nhiều đối tượng. Giữ rõ trường, kiểu dữ liệu và phép toán là cơ sở để xây dựng các khái niệm tuyến tính và chứng minh tính đúng đắn của các phép biến đổi về sau.