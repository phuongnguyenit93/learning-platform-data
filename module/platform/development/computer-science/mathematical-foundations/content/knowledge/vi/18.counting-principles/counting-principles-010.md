# Phương pháp sao và vạch cho các nghiệm nguyên không âm

## 1. Bài toán cần giải

Trong nhiều bài toán khoa học máy tính, ta cần đếm số cách phân phối một lượng tài nguyên nguyên vào các nhóm. Chẳng hạn, có bao nhiêu cách chia $n$ viên kẹo giống hệt nhau cho $k$ người, nếu mỗi người có thể nhận từ 0 viên trở lên? Một cách mô hình hóa là tìm số bộ số nguyên không âm

\[
x_1+x_2+\cdots+x_k=n,\qquad x_i\ge 0.
\]

Ở đây, $x_i$ biểu thị số phần tử được phân cho nhóm thứ $i$. Các nhóm được phân biệt (người thứ nhất khác người thứ hai), còn những phần tử được phân phối là giống nhau. **Phương pháp sao và vạch** (*stars and bars*) biến bài toán đếm nghiệm này thành bài toán chọn vị trí của các dấu phân cách.

Với $n\ge 0$ và $k\ge 1$, số nghiệm nguyên không âm của phương trình trên là

\[
\boxed{\binom{n+k-1}{k-1}}.
\]

## 2. Biểu diễn nghiệm bằng sao và vạch

Ta dùng:

- $n$ dấu sao `*`, mỗi dấu đại diện cho một đơn vị được phân phối.
- $k-1$ dấu vạch `|`, dùng để chia dãy sao thành $k$ đoạn theo thứ tự.

Số dấu sao nằm trước vạch thứ nhất là $x_1$; số sao giữa vạch thứ nhất và vạch thứ hai là $x_2$; tiếp tục như vậy, số sao sau vạch cuối cùng là $x_k$.

Ví dụ, với $k=4$, dãy

```text
**||*****|***
```

biểu diễn nghiệm

\[
(x_1,x_2,x_3,x_4)=(2,0,5,3),
\]

vì có 2 sao ở đoạn đầu, 0 sao ở đoạn thứ hai, 5 sao ở đoạn thứ ba và 3 sao ở đoạn cuối. Hai vạch đứng cạnh nhau biểu diễn một nhóm nhận 0 phần tử. Vạch ở đầu hoặc cuối dãy cũng hợp lệ, tương ứng với nhóm đầu hoặc nhóm cuối nhận 0 phần tử.

Mỗi nghiệm $(x_1,\ldots,x_k)$ xác định duy nhất một dãy gồm sao và vạch theo quy tắc trên. Ngược lại, mỗi dãy có đúng $n$ sao và $k-1$ vạch xác định duy nhất một nghiệm: chỉ cần đếm số sao trong từng đoạn. Vì hai phép chuyển đổi là nghịch đảo của nhau, đây là một tương ứng một-một giữa các nghiệm và các cách sắp xếp sao, vạch.

## 3. Suy ra công thức

Một dãy biểu diễn nghiệm có tổng cộng

\[
n+(k-1)=n+k-1
\]

vị trí. Để tạo dãy, ta chỉ cần chọn $k-1$ vị trí đặt vạch; các vị trí còn lại tự động là sao. Do đó số dãy là

\[
\binom{n+k-1}{k-1}.
\]

Ta cũng có thể chọn vị trí cho $n$ dấu sao, nên công thức tương đương là

\[
\binom{n+k-1}{n}.
\]

Hai cách viết bằng nhau vì $\binom{m}{r}=\binom{m}{m-r}$. Việc chọn vị trí vạch thường thuận tiện khi số nhóm $k$ nhỏ; chọn vị trí sao có thể thuận tiện khi $n$ nhỏ.

## 4. Ví dụ cơ bản

### Ví dụ 1: Chia kẹo giống nhau

Có 7 viên kẹo giống hệt nhau và 3 người. Mỗi người có thể nhận bất kỳ số kẹo nguyên không âm nào. Gọi $x_i$ là số kẹo người thứ $i$ nhận được. Ta cần đếm nghiệm của

\[
x_1+x_2+x_3=7,\qquad x_1,x_2,x_3\ge 0.
\]

Có 7 sao và 2 vạch, tức 9 vị trí. Chọn 2 vị trí đặt vạch:

\[
\binom{7+3-1}{3-1}=\binom{9}{2}=36.
\]

Vậy có 36 cách phân phối.

### Ví dụ 2: Phân phối tài nguyên có mức tối thiểu

Một hệ thống cần phân 12 đơn vị tài nguyên giống nhau cho 5 máy. Mỗi máy phải nhận ít nhất 2 đơn vị. Gọi $x_i\ge 2$ là lượng tài nguyên máy thứ $i$ nhận. Đặt

\[
y_i=x_i-2\ge 0.
\]

Khi đó

\[
y_1+y_2+y_3+y_4+y_5=12-5\cdot2=2.
\]

Số cách phân phối là

\[
\binom{2+5-1}{5-1}=\binom{6}{4}=15.
\]

Phép đổi biến đã loại bỏ mức tối thiểu; phần còn lại được phân phối tự do bằng công thức sao và vạch.

## 5. Các biến thể thường gặp

### 5.1. Nghiệm nguyên dương

Nếu yêu cầu mọi biến phải dương,

\[
x_1+x_2+\cdots+x_k=n,\qquad x_i\ge 1,
\]

ta đặt $y_i=x_i-1\ge 0$. Khi đó

\[
y_1+y_2+\cdots+y_k=n-k.
\]

Nếu $n\ge k$, số nghiệm nguyên dương là

\[
\boxed{\binom{n-1}{k-1}}.
\]

Nếu $n<k$, không thể cấp ít nhất một đơn vị cho mỗi biến, nên số nghiệm bằng 0.

Ví dụ, số nghiệm nguyên dương của $x_1+x_2+x_3+x_4=10$ là

\[
\binom{10-1}{4-1}=\binom{9}{3}=84.
\]

### 5.2. Các biến có cận dưới khác nhau

Xét

\[
x_1+x_2+\cdots+x_k=n,\qquad x_i\ge a_i,
\]

trong đó $a_i$ là các số nguyên không âm. Đặt $y_i=x_i-a_i\ge 0$, ta được

\[
y_1+y_2+\cdots+y_k=n-\sum_{i=1}^{k}a_i.
\]

Đặt $N=n-\sum_i a_i$. Nếu $N\ge 0$, số nghiệm là

\[
\boxed{\binom{N+k-1}{k-1}}.
\]

Nếu $N<0$, số nghiệm bằng 0 vì tổng các mức tối thiểu đã vượt quá $n$.

Ví dụ, với $x_1+x_2+x_3=8$, $x_1\ge2$, $x_2\ge1$, $x_3\ge0$, ta còn $8-2-1=5$ đơn vị tự do. Số nghiệm là

\[
\binom{5+3-1}{3-1}=\binom{7}{2}=21.
\]

### 5.3. Tổng không vượt quá một giới hạn

Xét số nghiệm nguyên không âm của bất đẳng thức

\[
x_1+x_2+\cdots+x_k\le n.
\]

Ta thêm biến phụ $x_{k+1}\ge0$ để biến bất đẳng thức thành phương trình:

\[
x_1+x_2+\cdots+x_k+x_{k+1}=n,
\]

trong đó $x_{k+1}=n-(x_1+\cdots+x_k)$ là phần còn lại. Mỗi nghiệm của bất đẳng thức xác định đúng một giá trị $x_{k+1}$, vì vậy số nghiệm cần tìm là

\[
\boxed{\binom{n+k}{k}}.
\]

### 5.4. Có cả cận dưới và cận trên

Cận dưới có thể xử lý bằng phép đổi biến. Cận trên thường cần thêm nguyên lý bù trừ (bao hàm – loại trừ), vì công thức sao và vạch cơ bản cho phép một biến nhận giá trị lớn tùy ý.

Ví dụ, đếm nghiệm của

\[
x_1+x_2+x_3=7,\qquad 0\le x_i\le3.
\]

Nếu bỏ qua cận trên, có

\[
\binom{7+3-1}{3-1}=\binom{9}{2}=36
\]

nghiệm. Với mỗi biến $x_i$, số nghiệm vi phạm điều kiện $x_i\le3$ là số nghiệm có $x_i\ge4$. Đặt $z_i=x_i-4\ge0$; phương trình còn tổng 3, nên có

\[
\binom{3+3-1}{3-1}=\binom{5}{2}=10
\]

nghiệm vi phạm cho mỗi biến. Có 3 biến nên ta trừ $3\cdot10$. Không thể có hai biến cùng ít nhất 4 vì tổng khi đó ít nhất là 8, lớn hơn 7. Do đó không có giao của hai điều kiện vi phạm cần cộng lại. Kết quả là

\[
36-3\cdot10=6.
\]

Sáu nghiệm này là các hoán vị của $(3,3,1)$ và $(3,2,2)$.

Ở dạng tổng quát, với các cận trên $x_i\le u_i$, ta xét các điều kiện vi phạm $x_i\ge u_i+1$. Với mỗi tập chỉ số $S\subseteq\{1,\ldots,k\}$, đặt $x'_i=x_i-(u_i+1)$ cho $i\in S$. Số nghiệm đồng thời vi phạm các cận trong $S$ là

\[
\binom{n-\sum_{i\in S}(u_i+1)+k-1}{k-1},
\]

nếu phần trên còn không âm; nếu nhỏ hơn 0 thì số nghiệm là 0. Cộng các số này với dấu $(-1)^{|S|}$ trên mọi tập $S$ sẽ loại chính xác các nghiệm vi phạm ít nhất một cận trên. Đây là cách áp dụng bao hàm – loại trừ kết hợp với sao và vạch.

## 6. Khi nào dùng được phương pháp?

Trước khi áp dụng công thức, hãy kiểm tra mô hình của bài toán:

1. **Đơn vị được phân phối là giống nhau.** Hai cách chỉ khác thứ tự của các đơn vị giống nhau không được xem là hai kết quả khác nhau.
2. **Các nhóm được phân biệt.** Nhóm thứ nhất và nhóm thứ hai có vai trò riêng; đổi số lượng giữa hai nhóm thường tạo ra một nghiệm khác.
3. **Biến biểu diễn số lượng nguyên.** Mỗi $x_i$ là số nguyên và thỏa mãn điều kiện không âm, dương hoặc các cận đã cho.
4. **Ràng buộc được đưa về tổng.** Công thức trực tiếp áp dụng cho tổng bằng $n$; bất đẳng thức có thể thêm biến phụ, còn cận trên có thể cần bao hàm – loại trừ.

Phương pháp này không trực tiếp đếm cách phân phối các vật phân biệt. Chẳng hạn, nếu mỗi viên kẹo có nhãn riêng và người nhận được xác định cho từng viên, bài toán còn phải xét lựa chọn người nhận cho từng vật. Khi đó mô hình đếm khác sẽ phù hợp hơn.

Trong phân tích thuật toán, sao và vạch giúp đếm số cấu hình phân bổ tài nguyên, số bộ tham số nguyên hoặc số cách chia tổng ngân sách thành các phần. Việc nhận ra một bài toán có thể biểu diễn bằng nghiệm nguyên không âm thường rút gọn một quá trình liệt kê dài thành một công thức tổ hợp có thể tính trực tiếp.

## 7. Quy trình giải bài toán

Khi gặp một bài toán phân phối, có thể làm theo trình tự sau:

1. Đặt $x_i$ là số đơn vị dành cho nhóm thứ $i$, rồi viết phương trình tổng.
2. Xác định rõ mỗi biến có thể bằng 0 hay phải ít nhất bằng 1; ghi lại mọi cận dưới và cận trên.
3. Trừ các cận dưới bằng phép đổi biến $y_i=x_i-a_i$.
4. Nếu chỉ còn các biến không âm và tổng bằng một hằng số $N$, dùng $\binom{N+k-1}{k-1}$. Nếu tổng không vượt quá $N$, thêm biến phụ và dùng $\binom{N+k}{k}$.
5. Nếu còn cận trên, xác định các trường hợp vi phạm rồi dùng bao hàm – loại trừ khi cần.
6. Kiểm tra điều kiện khả thi trước khi tính: tổng còn lại phải không âm. Cuối cùng, đối chiếu với các trường hợp nhỏ để phát hiện lỗi mô hình hóa.

## 8. Tự kiểm tra

**Bài 1.** Có bao nhiêu nghiệm nguyên không âm của $a+b+c+d=9$?

Áp dụng trực tiếp với $n=9$, $k=4$:

\[
\binom{9+4-1}{4-1}=\binom{12}{3}=220.
\]

**Bài 2.** Có bao nhiêu nghiệm nguyên dương của $p+q+r=11$?

Đổi biến $p'=p-1$, $q'=q-1$, $r'=r-1$. Tổng còn lại là $11-3=8$, nên số nghiệm là

\[
\binom{8+3-1}{3-1}=\binom{10}{2}=45.
\]

**Bài 3.** Có bao nhiêu bộ $(x,y,z)$ nguyên không âm thỏa mãn $x+y+z\le5$?

Thêm biến phụ $w=5-x-y-z\ge0$. Số nghiệm của $x+y+z+w=5$ là

\[
\binom{5+4-1}{4-1}=\binom{8}{3}=56.
\]

Ba ví dụ trên lần lượt kiểm tra khả năng áp dụng công thức cơ bản, đổi biến cho nghiệm dương và thêm biến phụ cho bất đẳng thức. Khi giải bài mới, bước quan trọng nhất vẫn là mô hình hóa đúng ý nghĩa của từng biến và các điều kiện đi kèm.
