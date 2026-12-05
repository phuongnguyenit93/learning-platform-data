# Hàm đơn điệu và quan hệ với thứ tự

Hàm số không chỉ biến đổi giá trị đầu vào thành giá trị đầu ra. Một hàm còn có thể giữ nguyên thứ tự, đảo chiều thứ tự hoặc không tuân theo một chiều biến thiên cố định. Những hành vi này được nghiên cứu bằng khái niệm **đơn điệu**.

Nếu đầu vào tăng mà đầu ra không giảm, hàm có tính đơn điệu tăng. Nếu đầu vào tăng mà đầu ra không tăng, hàm có tính đơn điệu giảm. Khi bất đẳng thức luôn nghiêm ngặt, ta có đơn điệu tăng nghiêm ngặt hoặc giảm nghiêm ngặt. Các khái niệm này giúp mô tả cấu trúc của hàm, chứng minh tính đơn ánh, phân tích nghiệm và thiết kế thuật toán tìm kiếm.

Trong khoa học máy tính, quan hệ thứ tự xuất hiện khi sắp xếp dữ liệu, tìm kiếm nhị phân, xử lý chỉ số, so sánh phiên bản và phân tích luồng dữ liệu. Hàm bảo toàn thứ tự giúp suy luận rằng đầu vào được sắp xếp sẽ tạo ra đầu ra có thứ tự; hàm đảo thứ tự giúp hiểu các phép biến đổi làm thay đổi chiều so sánh.

Bài học thuộc module **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS**, xây nền tảng toán học cho khoa học máy tính qua logic, tập hợp, quan hệ, hàm, chứng minh, quy nạp và toán rời rạc. Sau bài học, người học có thể:

- Định nghĩa hàm đơn điệu tăng, giảm và các dạng nghiêm ngặt.
- Diễn giải tính đơn điệu như việc bảo toàn hoặc đảo chiều quan hệ thứ tự.
- Kiểm tra tính đơn điệu bằng định nghĩa, bảng giá trị, đồ thị và đạo hàm.
- Suy ra tính đơn ánh và chiều đơn điệu của hàm ngược, hàm hợp.
- Nhận biết vai trò của miền xác định và thứ tự trên miền, đối miền.
- Ứng dụng tính đơn điệu vào tìm kiếm nhị phân, sắp xếp, xử lý tập hợp và phân tích chương trình.

## 1. Thứ tự trên tập hợp

Để nói một hàm tăng hay giảm, trước hết cần biết cách so sánh các phần tử đầu vào và đầu ra. Cách so sánh đó được mô tả bằng **quan hệ thứ tự**.

### 1.1. Thứ tự toàn phần và thứ tự bộ phận

Một quan hệ \(\preceq\) trên tập \(A\) là thứ tự bộ phận nếu có ba tính chất:

- **Phản xạ:** \(a\preceq a\) với mọi \(a\in A\).
- **Phản đối xứng:** nếu \(a\preceq b\) và \(b\preceq a\), thì \(a=b\).
- **Bắc cầu:** nếu \(a\preceq b\) và \(b\preceq c\), thì \(a\preceq c\).

Nếu ngoài ba tính chất trên, mọi cặp \(a,b\in A\) đều so sánh được, nghĩa là \(a\preceq b\) hoặc \(b\preceq a\), thì đó là **thứ tự toàn phần**.

Ví dụ:

- Quan hệ \(\leq\) trên số thực là thứ tự toàn phần.
- Quan hệ bao hàm \(\subseteq\) trên tập lũy thừa \(\mathcal{P}(U)\) là thứ tự bộ phận. Hai tập \(A\) và \(B\) có thể không so sánh được nếu \(A\not\subseteq B\) và \(B\not\subseteq A\).

Khi làm việc với số thực, ta thường dùng ký hiệu \(\leq\). Với các tập hoặc cấu trúc trừu tượng, có thể dùng \(\preceq\) để nhấn mạnh thứ tự không nhất thiết là thứ tự số thông thường.

### 1.2. Hàm giữa hai tập có thứ tự

Giả sử \(X\) và \(Y\) là hai tập có thứ tự, với quan hệ thứ tự lần lượt là \(\preceq_X\) và \(\preceq_Y\). Một hàm:

\[
f:X\to Y
\]

nhận phần tử từ \(X\) và trả về phần tử của \(Y\).

Ta nói hàm **bảo toàn thứ tự** nếu:

\[
x_1\preceq_X x_2
\Rightarrow
f(x_1)\preceq_Y f(x_2).
\]

Ta nói hàm **đảo thứ tự** nếu:

\[
x_1\preceq_X x_2
\Rightarrow
f(x_1)\succeq_Y f(x_2),
\]

trong đó \(y_1\succeq_Y y_2\) có nghĩa \(y_2\preceq_Y y_1\).

Với hàm số thực \(f:D\to\mathbb{R}\), đây chính là cơ sở của các khái niệm đơn điệu tăng và đơn điệu giảm.

## 2. Định nghĩa hàm đơn điệu

Cho \(D\subseteq\mathbb{R}\) và hàm \(f:D\to\mathbb{R}\). Các định nghĩa sau so sánh mọi cặp \(x_1,x_2\in D\) thỏa \(x_1<x_2\).

### 2.1. Đơn điệu tăng và tăng nghiêm ngặt

Hàm \(f\) **đơn điệu tăng** (không giảm, nondecreasing) nếu:

\[
\boxed{
x_1<x_2\Rightarrow f(x_1)\leq f(x_2)
}
\]

Hàm \(f\) **đơn điệu tăng nghiêm ngặt** (strictly increasing) nếu:

\[
\boxed{
x_1<x_2\Rightarrow f(x_1)<f(x_2)
}
\]

Với hàm tăng, đầu vào lớn hơn không làm đầu ra nhỏ đi; hai đầu ra có thể bằng nhau. Với hàm tăng nghiêm ngặt, đầu vào lớn hơn luôn tạo đầu ra lớn hơn.

Ví dụ:

- \(f(x)=2x+1\) tăng nghiêm ngặt trên \(\mathbb{R}\).
- \(g(x)=x^2\) tăng trên \([0,+\infty)\).
- \(h(x)=5\) vừa không giảm vừa không tăng trên mọi miền, nhưng không tăng nghiêm ngặt cũng không giảm nghiêm ngặt nếu miền có ít nhất hai phần tử.

### 2.2. Đơn điệu giảm và giảm nghiêm ngặt

Hàm \(f\) **đơn điệu giảm** (không tăng, nonincreasing) nếu:

\[
\boxed{
x_1<x_2\Rightarrow f(x_1)\geq f(x_2)
}
\]

Hàm \(f\) **đơn điệu giảm nghiêm ngặt** (strictly decreasing) nếu:

\[
\boxed{
x_1<x_2\Rightarrow f(x_1)>f(x_2)
}
\]

Ví dụ:

- \(f(x)=-3x+2\) giảm nghiêm ngặt trên \(\mathbb{R}\).
- \(g(x)=-x^2\) giảm trên \([0,+\infty)\).
- Hàm hằng \(h(x)=5\) không tăng và không giảm theo nghĩa không nghiêm ngặt.

### 2.3. Bảng phân biệt

| Loại hàm | Điều kiện khi \(x_1<x_2\) | Ý nghĩa |
|---|---|---|
| Không giảm | \(f(x_1)\leq f(x_2)\) | Đầu ra không giảm |
| Tăng nghiêm ngặt | \(f(x_1)<f(x_2)\) | Đầu ra luôn tăng |
| Không tăng | \(f(x_1)\geq f(x_2)\) | Đầu ra không tăng |
| Giảm nghiêm ngặt | \(f(x_1)>f(x_2)\) | Đầu ra luôn giảm |

Trong một số tài liệu, từ “tăng” và “giảm” được dùng không thống nhất: có tài liệu dùng “tăng” cho trường hợp nghiêm ngặt, có tài liệu dùng cho trường hợp không giảm. Vì vậy, khi đọc định lý hoặc đề bài, hãy kiểm tra dấu bất đẳng thức được sử dụng thay vì chỉ dựa vào tên gọi.

## 3. Miền xác định quyết định tính đơn điệu

Tính đơn điệu là tính chất của hàm **trên một miền xác định cụ thể**. Cùng một công thức có thể đơn điệu trên miền này nhưng không đơn điệu trên miền khác.

### 3.1. Ví dụ hàm bình phương

Xét:

\[
f(x)=x^2.
\]

Trên \(\mathbb{R}\), hàm không đơn điệu theo cả hai chiều. Cụ thể, để bác bỏ tính không giảm, xét:

\[
-2<-1
\]

nhưng:

\[
f(-2)=4>1=f(-1),
\]

nên hàm không thể không giảm. Để bác bỏ tính không tăng, xét:

\[
0<2
\]

nhưng:

\[
f(0)=0<4=f(2),
\]

nên hàm không thể không tăng. Vì vậy \(x^2\) không đơn điệu trên toàn bộ \(\mathbb{R}\).

Trên miền \((-\infty,0]\), hàm \(x^2\) giảm nghiêm ngặt. Nếu \(x_1<x_2\leq0\), thì \(-x_1>-x_2\geq0\), nên:

\[
x_1^2=(-x_1)^2>(-x_2)^2=x_2^2.
\]

Trên miền \([0,+\infty)\), hàm tăng nghiêm ngặt. Nếu \(0\leq x_1<x_2\), thì:

\[
x_2^2-x_1^2=(x_2-x_1)(x_2+x_1)>0.
\]

Vậy cùng công thức \(x^2\) giảm nghiêm ngặt ở nửa trục âm và tăng nghiêm ngặt ở nửa trục không âm.

### 3.2. Ví dụ hàm phân thức

Xét:

\[
f(x)=\frac{1}{x},\qquad D=\mathbb{R}\setminus\{0\}.
\]

Hàm giảm nghiêm ngặt trên từng khoảng \((-\infty,0)\) và \((0,+\infty)\), nhưng không đơn điệu trên toàn miền \(D\) theo một chiều duy nhất. Chẳng hạn:

\[
-1<1,\qquad f(-1)=-1<1=f(1),
\]

cho thấy không thể là hàm giảm trên toàn miền; còn:

\[
1<2,\qquad f(1)=1>\frac12=f(2),
\]

cho thấy không thể là hàm tăng trên toàn miền.

Khi miền bị chia thành nhiều khoảng bởi điểm hàm không xác định, cần kiểm tra riêng từng khoảng và cả quan hệ giữa các thành phần của miền nếu muốn kết luận trên toàn miền.

### 3.3. Hàm hằng

Nếu \(f(x)=c\) với mọi \(x\in D\), thì với mọi \(x_1<x_2\):

\[
f(x_1)=c=f(x_2).
\]

Do đó, hàm hằng vừa không giảm vừa không tăng. Nếu \(D\) có ít nhất hai phần tử, hàm hằng không tăng nghiêm ngặt cũng không giảm nghiêm ngặt.

Đây là ví dụ quan trọng để phân biệt bất đẳng thức không nghiêm ngặt với bất đẳng thức nghiêm ngặt.

## 4. Cách kiểm tra tính đơn điệu bằng định nghĩa

Định nghĩa là công cụ tổng quát nhất. Để chứng minh hàm tăng trên \(D\), ta cần lấy hai phần tử tùy ý \(x_1,x_2\in D\) với \(x_1<x_2\), rồi chứng minh \(f(x_1)\leq f(x_2)\).

### 4.1. Chứng minh hàm tăng

Xét:

\[
f(x)=3x-4,\qquad D=\mathbb{R}.
\]

Lấy \(x_1,x_2\in\mathbb{R}\) tùy ý và giả sử \(x_1<x_2\). Khi đó:

\[
\begin{aligned}
f(x_2)-f(x_1)
&=(3x_2-4)-(3x_1-4)\\
&=3(x_2-x_1)\\
&>0.
\end{aligned}
\]

Suy ra \(f(x_1)<f(x_2)\). Vậy \(f\) tăng nghiêm ngặt trên \(\mathbb{R}\).

### 4.2. Chứng minh hàm giảm

Xét:

\[
g(x)=7-2x,\qquad D=\mathbb{R}.
\]

Với \(x_1<x_2\):

\[
\begin{aligned}
g(x_2)-g(x_1)
&=(7-2x_2)-(7-2x_1)\\
&=-2(x_2-x_1)\\
&<0.
\end{aligned}
\]

Do đó \(g(x_2)<g(x_1)\), nên \(g\) giảm nghiêm ngặt trên \(\mathbb{R}\).

### 4.3. Chứng minh bằng biến đổi đại số

Với hàm đa thức hoặc phân thức, có thể xét hiệu:

\[
f(x_2)-f(x_1).
\]

Nếu biểu thức này luôn không âm khi \(x_1<x_2\), hàm không giảm. Nếu luôn dương, hàm tăng nghiêm ngặt. Tương tự, dấu không dương hoặc âm cho tính không tăng hoặc giảm nghiêm ngặt.

Một cách khác là so sánh trực tiếp \(f(x_1)\) và \(f(x_2)\), nhưng việc đưa về hiệu thường giúp nhìn rõ nhân tử \(x_2-x_1\).

## 5. Kiểm tra bằng đạo hàm

Đối với hàm số thực khả vi trên một khoảng, đạo hàm cung cấp tiêu chuẩn thuận tiện để xác định tính đơn điệu.

Giả sử \(f\) khả vi trên khoảng \(I\). Khi đó:

- Nếu \(f'(x)\geq0\) tại mọi điểm trong khoảng, \(f\) không giảm trên \(I\).
- Nếu \(f'(x)\leq0\) tại mọi điểm trong khoảng, \(f\) không tăng trên \(I\).
- Nếu \(f'(x)>0\) tại mọi điểm trong khoảng, \(f\) tăng nghiêm ngặt trên \(I\).
- Nếu \(f'(x)<0\) tại mọi điểm trong khoảng, \(f\) giảm nghiêm ngặt trên \(I\).

Các kết luận này dựa trên định lý giá trị trung bình: với \(a<b\) trong khoảng, tồn tại \(c\in(a,b)\) sao cho:

\[
f(b)-f(a)=f'(c)(b-a).
\]

Vì \(b-a>0\), dấu của hiệu \(f(b)-f(a)\) được quyết định bởi dấu của đạo hàm tại \(c\).

### 5.1. Ví dụ dùng đạo hàm

Xét:

\[
f(x)=x^3-3x.
\]

Ta có:

\[
f'(x)=3x^2-3=3(x-1)(x+1).
\]

Xét dấu đạo hàm:

- \(f'(x)>0\) khi \(x<-1\) hoặc \(x>1\).
- \(f'(x)<0\) khi \(-1<x<1\).
- \(f'(x)=0\) tại \(x=-1\) và \(x=1\).

Do đó:

- \(f\) tăng trên \((-\infty,-1]\).
- \(f\) giảm trên \([-1,1]\).
- \(f\) tăng trên \([1,+\infty)\).

Các điểm mà đạo hàm bằng 0 là những điểm cần xem xét khi chia khoảng đơn điệu; bản thân việc đạo hàm bằng 0 tại một điểm không đủ kết luận hàm đổi chiều tại điểm đó.

### 5.2. Đạo hàm bằng 0 tại một điểm không loại trừ tính tăng nghiêm ngặt

Xét:

\[
f(x)=x^3.
\]

Ta có:

\[
f'(x)=3x^2\geq0
\]

và \(f'(0)=0\). Dù đạo hàm bằng 0 tại \(x=0\), hàm vẫn tăng nghiêm ngặt trên \(\mathbb{R}\). Thật vậy, nếu \(x_1<x_2\), thì:

\[
x_2^3-x_1^3
=(x_2-x_1)(x_2^2+x_1x_2+x_1^2)>0.
\]

Vì thế, điều kiện \(f'(x)>0\) ở mọi điểm là điều kiện đủ đơn giản để chứng minh tăng nghiêm ngặt, nhưng không phải điều kiện cần.

### 5.3. Giới hạn của tiêu chuẩn đạo hàm

- Phải xét đúng khoảng mà hàm khả vi.
- Nếu miền có điểm gián đoạn hoặc bị chia thành nhiều khoảng, không được suy ra tính đơn điệu toàn miền chỉ từ dấu đạo hàm ở một thành phần.
- Đạo hàm đổi dấu thường cho thấy hàm đổi chiều, nhưng cần xét khoảng và điểm biên cụ thể.
- Nếu hàm không khả vi, vẫn có thể chứng minh đơn điệu bằng định nghĩa hoặc biến đổi đại số.

Ví dụ \(f(x)=|x|\) không khả vi tại 0 nhưng vẫn giảm trên \((-\infty,0]\) và tăng trên \([0,+\infty)\).

## 6. Tính chất suy ra từ tính đơn điệu

Tính đơn điệu tạo ra nhiều kết quả hữu ích về nghiệm, tính đơn ánh và hành vi của hàm.

### 6.1. Hàm tăng nghiêm ngặt hoặc giảm nghiêm ngặt là đơn ánh

Một hàm \(f:D\to Y\) là **đơn ánh** nếu:

\[
f(x_1)=f(x_2)\Rightarrow x_1=x_2.
\]

Nếu \(f\) tăng nghiêm ngặt trên một miền có thứ tự toàn phần, thì với \(x_1<x_2\), ta có \(f(x_1)<f(x_2)\). Vì vậy hai đầu vào khác nhau không thể có cùng đầu ra. Hàm giảm nghiêm ngặt cũng có lập luận tương tự.

Do đó:

\[
\boxed{
f\text{ đơn điệu nghiêm ngặt}
\Rightarrow f\text{ đơn ánh}
}
\]

Ngược lại, hàm đơn ánh chưa chắc đơn điệu. Ví dụ, hàm trên tập có thứ tự \(D=\{1,2,3\}\) được cho bởi:

\[
f(1)=2,\quad f(2)=1,\quad f(3)=3
\]

là đơn ánh nhưng không tăng cũng không giảm.

Hàm không giảm cũng chưa chắc đơn ánh: hàm hằng là ví dụ đơn giản, vì nhiều đầu vào có thể cho cùng đầu ra.

### 6.2. Nghiệm của phương trình với hàm đơn điệu nghiêm ngặt

Nếu \(f\) tăng nghiêm ngặt hoặc giảm nghiêm ngặt trên \(D\), phương trình:

\[
f(x)=c
\]

có nhiều nhất một nghiệm trong \(D\).

Thật vậy, nếu có hai nghiệm \(x_1\ne x_2\), giả sử \(x_1<x_2\). Tính đơn điệu nghiêm ngặt buộc \(f(x_1)\ne f(x_2)\), mâu thuẫn với việc cả hai cùng bằng \(c\).

Kết quả này không khẳng định phương trình luôn có nghiệm. Nó chỉ nói rằng nếu có nghiệm thì nghiệm đó là duy nhất.

### 6.3. Tính đơn điệu không đảm bảo tính liên tục

Một hàm đơn điệu có thể không liên tục. Xét hàm:

\[
f(x)=
\begin{cases}
0 & x<0,\\
1 & x\geq0.
\end{cases}
\]

Hàm không giảm trên \(\mathbb{R}\), nhưng bị gián đoạn tại \(x=0\). Vì vậy, không được suy ra tính liên tục chỉ từ tính đơn điệu.

## 7. Hàm hợp và hàm ngược

Tính đơn điệu của các hàm thành phần có thể giúp xác định tính đơn điệu của hàm hợp và hàm ngược.

### 7.1. Tính đơn điệu của hàm hợp

Cho hai hàm \(f\) và \(g\) sao cho hàm hợp \(g\circ f\) được xác định.

| Hàm \(f\) | Hàm \(g\) | Hàm hợp \(g\circ f\) |
|---|---|---|
| Không giảm | Không giảm | Không giảm |
| Không giảm | Không tăng | Không tăng |
| Không tăng | Không giảm | Không tăng |
| Không tăng | Không tăng | Không giảm |

Nếu cả hai hàm thành phần đều đơn điệu nghiêm ngặt theo chiều tương ứng, kết quả của hàm hợp cũng nghiêm ngặt theo chiều trong bảng.

Ví dụ:

- \(f(x)=2x+1\) tăng nghiêm ngặt.
- \(g(y)=-y+4\) giảm nghiêm ngặt.

Khi đó:

\[
(g\circ f)(x)=-(2x+1)+4=3-2x
\]

là hàm giảm nghiêm ngặt.

Một hàm tăng kết hợp với một hàm giảm sẽ đảo chiều thứ tự; hai lần đảo chiều sẽ khôi phục chiều tăng.

### 7.2. Hàm ngược của hàm đơn điệu nghiêm ngặt

Nếu \(f\) đơn điệu nghiêm ngặt trên \(D\), thì \(f\) đơn ánh và có hàm ngược trên tập giá trị \(f(D)\).

- Nếu \(f\) tăng nghiêm ngặt, \(f^{-1}\) cũng tăng nghiêm ngặt.
- Nếu \(f\) giảm nghiêm ngặt, \(f^{-1}\) cũng giảm nghiêm ngặt.

Ví dụ, \(f(x)=2x+3\) tăng nghiêm ngặt trên \(\mathbb{R}\). Hàm ngược là:

\[
f^{-1}(y)=\frac{y-3}{2},
\]

cũng tăng nghiêm ngặt.

Với \(g(x)=-2x+1\), hàm ngược:

\[
g^{-1}(y)=\frac{1-y}{2}
\]

giảm nghiêm ngặt, cùng chiều đơn điệu với \(g\).

Lưu ý, hàm ngược có miền xác định là ảnh \(f(D)\). Nếu hàm ban đầu không đơn ánh, hàm ngược không tồn tại như một hàm trên toàn bộ ảnh theo nghĩa thông thường.

## 8. Phép toán và biến đổi bảo toàn thứ tự

Một số phép biến đổi đại số giữ nguyên hoặc đảo chiều bất đẳng thức. Đây là cách nhìn khác về tính đơn điệu.

### 8.1. Nhân với hằng số

Với \(a<b\):

- Nếu \(c>0\), thì \(ac<bc\): phép nhân với số dương bảo toàn chiều.
- Nếu \(c<0\), thì \(ac>bc\): phép nhân với số âm đảo chiều.
- Nếu \(c=0\), hai kết quả bằng nhau.

Điều này tương ứng với hàm \(f(x)=cx\): tăng nghiêm ngặt khi \(c>0\), giảm nghiêm ngặt khi \(c<0\), và hằng khi \(c=0\).

### 8.2. Cộng cùng một số

Nếu \(a<b\), thì với mọi \(c\):

\[
a+c<b+c.
\]

Hàm \(f(x)=x+c\) tăng nghiêm ngặt trên \(\mathbb{R}\), nên phép cộng cùng một số bảo toàn thứ tự.

### 8.3. Bình phương

Không thể bình phương hai vế của một bất đẳng thức tùy ý mà không xét dấu. Hàm \(f(x)=x^2\) không đơn điệu trên toàn \(\mathbb{R}\), nhưng tăng trên \([0,+\infty)\).

Vì vậy, nếu \(0\leq a<b\), ta có \(a^2<b^2\). Nếu cho phép số âm, quan hệ ban đầu có thể không được bảo toàn. Chẳng hạn \(-3<-2\), nhưng \(9>4\).

### 8.4. Hàm logarit và hàm mũ

Với cơ số \(a>1\), hàm \(a^x\) và \(\log_a x\) đều tăng nghiêm ngặt trên miền xác định tương ứng. Do đó:

\[
x_1<x_2\Rightarrow a^{x_1}<a^{x_2}
\]

và:

\[
0<y_1<y_2\Rightarrow \log_a y_1<\log_a y_2.
\]

Với \(0<a<1\), hàm \(a^x\) và \(\log_a x\) giảm nghiêm ngặt. Khi dùng logarit để biến đổi bất đẳng thức, phải xác định cơ số và miền xác định trước khi giữ hoặc đảo chiều bất đẳng thức.

## 9. Tính đơn điệu của hàm trên tập có thứ tự bộ phận

Khái niệm đơn điệu không chỉ dành cho hàm số thực. Nó còn áp dụng cho hàm giữa các tập có thứ tự bộ phận.

Cho \(X,Y\) là các tập có thứ tự. Hàm \(f:X\to Y\) là **đơn điệu theo thứ tự** (order-preserving) nếu:

\[
x\preceq_X y\Rightarrow f(x)\preceq_Y f(y).
\]

Trong trường hợp này, không nhất thiết mọi cặp phần tử trong \(X\) đều so sánh được. Ta chỉ yêu cầu hàm bảo toàn những quan hệ thứ tự đã có.

### 9.1. Ví dụ trên tập lũy thừa

Cho tập nền \(U\), xét tập lũy thừa \(\mathcal{P}(U)\) với thứ tự bao hàm \(\subseteq\).

Với một tập cố định \(C\subseteq U\), định nghĩa:

\[
f(A)=A\cup C.
\]

Nếu \(A\subseteq B\), thì:

\[
A\cup C\subseteq B\cup C.
\]

Vì vậy \(f\) bảo toàn thứ tự bao hàm.

Ngược lại, hàm phần bù:

\[
g(A)=U\setminus A
\]

đảo thứ tự bao hàm. Nếu \(A\subseteq B\), thì:

\[
U\setminus B\subseteq U\setminus A.
\]

Ví dụ, với \(U=\{1,2,3\}\), \(A=\{1\}\), \(B=\{1,2\}\), ta có \(A\subseteq B\), nhưng:

\[
g(A)=\{2,3\},\qquad g(B)=\{3\},
\]

và \(g(B)\subseteq g(A)\).

### 9.2. Ứng dụng trong phân tích luồng dữ liệu

Trong phân tích tĩnh chương trình, trạng thái trừu tượng có thể được sắp thứ tự theo lượng thông tin hoặc tập thuộc tính đã biết. Hàm chuyển trạng thái thường cần bảo toàn thứ tự để việc truyền thông tin không mâu thuẫn với quan hệ giữa các trạng thái.

Một hàm đơn điệu trên một lattice hữu hạn có thể hỗ trợ quá trình lặp tìm điểm bất động. Nếu bắt đầu từ phần tử nhỏ nhất \(\bot\) và lặp:

\[
x_{n+1}=F(x_n),
\]

với \(F\) đơn điệu và \(\bot\preceq F(\bot)\), dãy trạng thái không giảm. Trên lattice hữu hạn có chiều cao hữu hạn, quá trình tăng này phải dừng sau hữu hạn bước khi đạt điểm bất động.

Đây là ý tưởng nền tảng trong nhiều phương pháp phân tích luồng dữ liệu, lan truyền ràng buộc và tính toán trên lattice. Điều kiện đơn điệu cùng cấu trúc hữu hạn giúp kiểm soát quá trình lặp.

## 10. Ứng dụng trong thuật toán

### 10.1. Tìm kiếm nhị phân và vị từ đơn điệu

Một vị từ Boolean \(P(i)\) trên các chỉ số đã sắp thứ tự là đơn điệu nếu một khi giá trị chuyển từ sai sang đúng thì không quay lại sai. Dạng thường gặp:

\[
F,F,\ldots,F,T,T,\ldots,T.
\]

Ta cần tìm chỉ số đầu tiên mà \(P(i)=T\). Vì vùng đúng tạo thành một hậu tố liên tiếp, có thể dùng tìm kiếm nhị phân thay vì kiểm tra từng chỉ số.

Ví dụ, cho mảng tăng dần:

\[
A=[2,4,7,9,12,15].
\]

Xét vị từ:

\[
P(i): A[i]\geq9.
\]

Theo chỉ số từ 0, giá trị của vị từ là:

\[
F,F,F,T,T,T.
\]

Tìm kiếm nhị phân có thể tìm vị trí đầu tiên thỏa \(P\) trong \(O(\log n)\) lần kiểm tra, với điều kiện vị từ đơn điệu trên miền chỉ số.

Một ví dụ khác là tìm giá trị nhỏ nhất của tham số \(k\) để một điều kiện tài nguyên được thỏa mãn. Nếu khi tăng \(k\), điều kiện một khi đã đúng thì luôn đúng về sau, ta có thể tìm biên chuyển bằng tìm kiếm nhị phân trên đáp án.

### 10.2. Sắp xếp và phép biến đổi khóa

Nếu một hàm \(f\) tăng trên miền khóa, áp dụng \(f\) cho từng khóa trong dãy đã sắp xếp sẽ giữ thứ tự không giảm:

\[
x_1\leq x_2\leq\cdots\leq x_n
\]

suy ra:

\[
f(x_1)\leq f(x_2)\leq\cdots\leq f(x_n).
\]

Nếu \(f\) giảm, thứ tự sẽ đảo chiều. Tính chất này hữu ích khi biến đổi khóa để sắp xếp, xếp hạng hoặc so sánh dữ liệu.

Ví dụ, đổi điểm số \(x\) thành \(100-x\) sẽ đảo thứ tự: điểm cao hơn tạo ra giá trị biến đổi thấp hơn. Vì vậy, sắp xếp tăng theo giá trị mới tương ứng với sắp xếp giảm theo điểm ban đầu.

### 10.3. Phân tích độ phức tạp

Khi so sánh hàm tăng trưởng, ta thường xét miền \(n\) là số nguyên không âm hoặc số nguyên dương. Các hàm như \(n\), \(n\log n\), \(n^2\) và \(2^n\) có hành vi tăng trên miền thích hợp.

Tính đơn điệu giúp so sánh giá trị tại các kích thước đầu vào khác nhau và thiết lập cận. Chẳng hạn, với \(n\geq2\), ta có \(\log_2 n\geq1\), nên:

\[
n\leq n\log_2 n.
\]

Tuy nhiên, thứ tự giữa hai hàm có thể phụ thuộc miền. Khi chứng minh một cận tiệm cận, cần nêu ngưỡng \(n_0\) từ đó bất đẳng thức đúng, thay vì mặc định nó đúng với mọi giá trị nhỏ.

### 10.4. Chỉ mục và truy vấn dữ liệu

Cơ sở dữ liệu thường lưu chỉ mục theo khóa có thứ tự. Nếu khóa được biến đổi bởi một hàm tăng, thứ tự tương đối của bản ghi được giữ lại; nếu dùng hàm giảm, thứ tự bị đảo.

Một hàm không đơn điệu có thể làm các giá trị đầu ra mất thứ tự so với đầu vào. Khi đó, không thể dựa vào thứ tự của dữ liệu gốc để kết luận thứ tự sau biến đổi nếu chưa kiểm tra thêm.

## 11. Quy trình kiểm tra tính đơn điệu

Khi gặp bài toán yêu cầu xác định hàm đơn điệu, có thể làm theo trình tự:

1. **Xác định miền xác định:** hàm được xét trên toàn bộ miền hay chỉ một khoảng?
2. **Xác định thứ tự:** miền và đối miền dùng quan hệ \(\leq\), \(\subseteq\) hay một thứ tự khác?
3. **Đọc đúng định nghĩa:** phân biệt dấu \(\leq\), \(<\), \(\geq\) và \(>\).
4. **Chọn phương pháp:** dùng định nghĩa, xét hiệu, đạo hàm hoặc lập luận bảo toàn thứ tự.
5. **Chia miền nếu cần:** tìm các điểm gián đoạn, điểm đạo hàm bằng 0 hoặc điểm đạo hàm không xác định.
6. **Kiểm tra kết luận trên đúng miền:** kết quả trên từng khoảng không tự động trở thành kết luận trên hợp của các khoảng.
7. **Nêu hệ quả phù hợp:** nếu hàm đơn điệu nghiêm ngặt, có thể suy ra đơn ánh và phương trình \(f(x)=c\) có nhiều nhất một nghiệm.

Khi dùng đạo hàm, hãy lập bảng dấu thay vì chỉ tính đạo hàm rồi kết luận. Khi dùng định nghĩa, hãy lấy hai đầu vào tùy ý theo đúng thứ tự và chứng minh bất đẳng thức đầu ra.

## 12. Những nhầm lẫn thường gặp

**Nhầm không giảm với tăng nghiêm ngặt.** Hàm hằng không giảm nhưng không tăng nghiêm ngặt. Hãy kiểm tra dấu bất đẳng thức trong định nghĩa.

**Bỏ qua miền xác định.** Hàm \(x^2\) không đơn điệu trên \(\mathbb{R}\), nhưng tăng trên \([0,+\infty)\) và giảm trên \((-\infty,0]\).

**Cho rằng hàm đơn điệu phải liên tục.** Hàm bậc thang không giảm vẫn có thể gián đoạn.

**Cho rằng đạo hàm bằng 0 tại một điểm thì hàm mất tính tăng nghiêm ngặt.** Hàm \(x^3\) tăng nghiêm ngặt dù đạo hàm bằng 0 tại 0.

**Cho rằng đơn ánh đồng nghĩa đơn điệu.** Đơn ánh chỉ yêu cầu đầu ra khác nhau với đầu vào khác nhau; thứ tự đầu ra vẫn có thể thay đổi không theo một chiều.

**Bình phương bất đẳng thức mà không xét dấu.** Hàm bình phương không tăng trên toàn bộ số thực, nên cần điều kiện hai vế không âm trước khi dùng tính bảo toàn thứ tự.

**Áp dụng tìm kiếm nhị phân khi vị từ không đơn điệu.** Nếu các giá trị đúng và sai xen kẽ, không thể loại bỏ một nửa miền tìm kiếm dựa trên một lần kiểm tra như thuật toán nhị phân thông thường.

**Suy rộng kết quả từ một khoảng sang toàn miền.** Nếu hàm tăng trên từng khoảng tách rời, vẫn cần kiểm tra quan hệ giữa các khoảng trước khi kết luận tăng trên toàn miền.

## 13. Bài tập tự kiểm tra

**Bài 1 — Phân loại.** Với mỗi hàm, xác định tính đơn điệu trên miền được nêu:

- \(f(x)=4x-7\), \(D=\mathbb{R}\).
- \(g(x)=-x+5\), \(D=\mathbb{R}\).
- \(h(x)=x^2\), \(D=[0,+\infty)\).
- \(k(x)=x^2\), \(D=\mathbb{R}\).
- \(m(x)=3\), \(D=\mathbb{R}\).

**Bài 2 — Chứng minh bằng định nghĩa.** Chứng minh \(f(x)=5-4x\) giảm nghiêm ngặt trên \(\mathbb{R}\).

**Bài 3 — Miền xác định.** Giải thích vì sao \(f(x)=x^2\) tăng nghiêm ngặt trên \([0,+\infty)\) nhưng không tăng trên toàn \(\mathbb{R}\).

**Bài 4 — Đạo hàm.** Tìm các khoảng đơn điệu của:

\[
f(x)=x^3-3x.
\]

**Bài 5 — Đơn ánh.** Chứng minh rằng hàm tăng nghiêm ngặt trên một miền có thứ tự toàn phần là đơn ánh. Tính đơn ánh có kéo theo tăng nghiêm ngặt không?

**Bài 6 — Hàm hợp.** Cho \(f(x)=2x+1\), \(g(x)=4-x\). Xác định tính đơn điệu của \(g\circ f\).

**Bài 7 — Hàm ngược.** Cho \(f(x)=3x-6\) trên \(\mathbb{R}\). Tìm hàm ngược và xác định chiều đơn điệu của nó.

**Bài 8 — Thứ tự bộ phận.** Trên \(\mathcal{P}(U)\), với \(C\subseteq U\) cố định, chứng minh \(f(A)=A\cup C\) bảo toàn thứ tự bao hàm.

**Bài 9 — Tìm kiếm nhị phân.** Một mảng tăng dần chứa các số nguyên. Với vị từ \(P(i): A[i]\geq t\), giải thích vì sao các giá trị của \(P\) theo chỉ số có dạng một dãy sai rồi đến đúng.

**Bài 10 — Phát hiện sai giả thiết.** Một thuật toán tìm kiếm nhị phân được áp dụng cho mảng chưa sắp xếp. Vì sao tính đơn điệu của vị từ so sánh có thể không còn đúng và việc loại bỏ một nửa miền tìm kiếm có thể làm mất nghiệm?

**Đáp án gợi ý:**

1. \(f\) tăng nghiêm ngặt; \(g\) giảm nghiêm ngặt; \(h\) tăng nghiêm ngặt trên miền không âm; \(k\) không đơn điệu trên toàn \(\mathbb{R}\); \(m\) vừa không giảm vừa không tăng nhưng không nghiêm ngặt.
2. Với \(x_1<x_2\), \(f(x_2)-f(x_1)=-4(x_2-x_1)<0\). Vậy \(f(x_2)<f(x_1)\).
3. Trên miền không âm, \(x_2^2-x_1^2=(x_2-x_1)(x_2+x_1)>0\) khi \(0\leq x_1<x_2\). Trên toàn \(\mathbb{R}\), chọn \(-2<-1\) nhưng \(f(-2)=4>1=f(-1)\), nên hàm không tăng.
4. \(f'(x)=3(x-1)(x+1)\). Hàm tăng trên \((-\infty,-1]\), giảm trên \([-1,1]\), tăng trên \([1,+\infty)\).
5. Nếu \(x_1\ne x_2\), giả sử \(x_1<x_2\), tính tăng nghiêm ngặt cho \(f(x_1)<f(x_2)\), nên không thể có đầu ra bằng nhau. Đơn ánh không kéo theo đơn điệu; hoán vị \(f(1)=2,f(2)=1,f(3)=3\) trên \(\{1,2,3\}\) là ví dụ.
6. \((g\circ f)(x)=4-(2x+1)=3-2x\), nên giảm nghiêm ngặt.
7. \(f^{-1}(y)=(y+6)/3\), tăng nghiêm ngặt, cùng chiều với \(f\).
8. Nếu \(A\subseteq B\), mọi phần tử thuộc \(A\cup C\) đều thuộc \(B\cup C\), nên \(A\cup C\subseteq B\cup C\).
9. Vì \(A\) tăng dần, khi một phần tử tại chỉ số \(i\) đã lớn hơn hoặc bằng \(t\), mọi phần tử ở chỉ số lớn hơn cũng lớn hơn hoặc bằng \(t\). Do đó vị từ có dạng một tiền tố sai và một hậu tố đúng.
10. Trên mảng chưa sắp xếp, một phần tử lớn hơn hoặc bằng \(t\) không bảo đảm các phần tử sau nó cũng thỏa điều kiện. Vị từ có thể đổi qua lại giữa đúng và sai, nên quyết định loại bỏ một nửa có thể loại mất phần tử cần tìm.

## 14. Kết luận học tập

Hàm đơn điệu được xác định bởi cách hàm tương tác với quan hệ thứ tự trên miền và đối miền. Hàm không giảm bảo toàn thứ tự theo nghĩa yếu; hàm tăng nghiêm ngặt bảo toàn thứ tự với bất đẳng thức nghiêm ngặt; hàm không tăng và giảm nghiêm ngặt đảo chiều thứ tự ở hai mức tương ứng.

Miền xác định là một phần không thể tách rời của kết luận đơn điệu. Một công thức có thể tăng trên khoảng này, giảm trên khoảng khác hoặc không đơn điệu trên toàn miền. Định nghĩa, biến đổi đại số và đạo hàm là những công cụ để kiểm tra tính chất đó; tính đơn điệu nghiêm ngặt còn dẫn đến tính đơn ánh, tính duy nhất của nghiệm và quy tắc cho hàm ngược.

Trong khoa học máy tính, quan hệ đơn điệu giúp xác định khi nào có thể dùng tìm kiếm nhị phân, bảo toàn thứ tự khi biến đổi khóa và bảo đảm quá trình lặp trên cấu trúc thứ tự tiến triển nhất quán. Khi áp dụng, hãy nêu rõ miền, quan hệ thứ tự và chiều bất đẳng thức trước khi suy luận.
