# Hàm, miền xác định, miền giá trị và phép hợp thành

Khi lập trình, ta thường gặp những phép biến đổi như **đọc chuỗi → kiểm tra dữ liệu → chuyển thành số → tính toán → trả kết quả**. Trong toán học, cách mô tả nền tảng của một phép biến đổi có đầu vào và đầu ra là **hàm số**. Hiểu hàm giúp trả lời những câu hỏi thiết yếu: đầu vào nào hợp lệ, đầu ra nào có thể xuất hiện, khi nào có thể ghép hai phép biến đổi, và vì sao cùng một công thức có thể đúng trên miền này nhưng không dùng được trên miền khác.

Bài thuộc chương **Toán học cốt lõi** của **COMPUTER_SCIENCE_FUNDAMENTALS**, một chương trình xây dựng nền tảng khoa học máy tính qua tư duy tính toán, biểu diễn thông tin, logic, thuật toán, cấu trúc dữ liệu và độ phức tạp. Các ví dụ nối kiến thức toán học với hàm trong chương trình, xử lý dữ liệu, API, cơ sở dữ liệu, hệ điều hành và mạng.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích định nghĩa hàm và phân biệt **miền xác định**, **tập đích** và **miền giá trị thực tế**.
2. Xác định miền xác định của các biểu thức chứa phân thức, căn bậc hai, logarit và phép biến đổi ghép.
3. Tìm hoặc mô tả miền giá trị của hàm trên miền đầu vào đã cho; nêu được vai trò của việc **giới hạn miền xác định**.
4. Kiểm tra một quan hệ có phải hàm hay không bằng quy tắc “mỗi đầu vào cho đúng một đầu ra”.
5. Tính **hợp thành hàm**, xác định thứ tự áp dụng và miền xác định của hàm hợp thành.
6. Nhận diện hàm một-một, hàm phủ, hàm song ánh và điều kiện để xây dựng hàm ngược.
7. Áp dụng tư duy về hàm vào đặc tả dữ liệu, kiểu dữ liệu, tính hợp lệ, phép biến đổi và kiểm thử chương trình.

## 2. Hàm là gì?

### 2.1. Định nghĩa chính xác

Một **hàm** \(f:A\rightarrow B\) là quy tắc gán cho **mỗi phần tử** \(x\in A\) **đúng một** phần tử \(f(x)\in B\).

Trong ký hiệu này:

- \(A\): **miền xác định (domain)**, gồm mọi đầu vào mà hàm được khai báo.
- \(B\): **tập đích (codomain)**, tập được khai báo để chứa đầu ra.
- \(f(x)\): **giá trị của hàm tại x**, tức kết quả tương ứng với đầu vào x.
- \(f(A)=\{f(x)\mid x\in A\}\): **miền giá trị / tập ảnh (range, image)**, những giá trị đầu ra hàm thực sự đạt được.

Hai yêu cầu then chốt:

1. Với **mọi x thuộc A**, phải xác định được một kết quả \(f(x)\).
2. Với **một x cố định**, không thể có hai kết quả khác nhau nếu vẫn gọi là cùng một hàm theo đúng định nghĩa.

**Nhiều đầu vào được phép cho cùng một đầu ra.** Hàm không bắt buộc phải là quan hệ một-một.

Ví dụ: \(f(x)=x^2\) trên các số thực. Ta có \(f(2)=4\) và \(f(-2)=4\). Điều này hoàn toàn hợp lệ vì mỗi **đầu vào riêng** vẫn chỉ nhận một kết quả.

### 2.2. Hàm có thể không phải công thức đại số

Một hàm cũng có thể được mô tả bằng bảng, quy tắc rẽ nhánh, biểu đồ ánh xạ hoặc thuật toán.

Ví dụ, một ứng dụng phân nhóm yêu cầu học tập dựa trên mức ưu tiên:

| Đầu vào: mức ưu tiên | Đầu ra: hàng đợi |
| --- | --- |
| Khẩn cấp | Hàng đợi A |
| Cao | Hàng đợi A |
| Bình thường | Hàng đợi B |
| Thấp | Hàng đợi C |

Nếu bốn mức ưu tiên là toàn bộ miền xác định và quy tắc không đổi, đây là một hàm từ tập mức ưu tiên sang tập hàng đợi. Hai đầu vào khác nhau cùng dẫn tới hàng đợi A vẫn hợp lệ.

Ngược lại, một bảng ghi cùng mã yêu cầu **R17** đồng thời được gán hai trạng thái đầu ra khác nhau, mà không chỉ rõ thời điểm hoặc phiên bản, **không mô tả một hàm đơn trị** từ mã yêu cầu sang trạng thái. Muốn mô hình hóa đúng, có thể bổ sung thời điểm: \(f(\text{mã},\text{thời điểm})=\text{trạng thái}\).

### 2.3. Sơ đồ ánh xạ

~~~mermaid
flowchart LR
    subgraph A["Miền xác định A"]
      x1["-2"]
      x2["0"]
      x3["2"]
    end
    subgraph B["Tập đích B"]
      y0["0"]
      y1["1"]
      y4["4"]
      y9["9"]
    end
    x1 --> y4
    x2 --> y0
    x3 --> y4
~~~

Sơ đồ minh họa \(f(x)=x^2\) trên \(A=\{-2,0,2\}\), với tập đích được chọn là \(B=\{0,1,4,9\}\). **Miền giá trị thực tế** chỉ là \(\{0,4\}\), vì hàm không cho ra 1 hoặc 9 trên ba đầu vào đó.

Sự khác biệt giữa **tập đích** và **miền giá trị** rất quan trọng khi xét hàm phủ và hàm ngược.

## 3. Miền xác định, tập đích và miền giá trị

### 3.1. Phân biệt ba tập hợp

Xét:

\[
f:\mathbb{R}\rightarrow\mathbb{R},\qquad f(x)=x^2.
\]

- **Miền xác định:** \(D_f=\mathbb{R}\).
- **Tập đích:** \(B=\mathbb{R}\) vì ta đã khai báo như vậy.
- **Miền giá trị:** \(f(D_f)=[0,+\infty)\) vì bình phương số thực không âm và mọi giá trị không âm đều đạt được.

Ta có quan hệ bao hàm:

\[
f(D_f)\subseteq B.
\]

Trong ví dụ, bao hàm là **chặt**: một số thực âm thuộc tập đích \(\mathbb R\) nhưng không thuộc miền giá trị.

Nếu định nghĩa lại:

\[
g:\mathbb{R}\rightarrow[0,+\infty),\qquad g(x)=x^2,
\]

thì **quy tắc và miền xác định vẫn giống f**, nhưng **tập đích khác**. Với định nghĩa này, \(g(\mathbb{R})=[0,+\infty)\) bằng tập đích, do đó g là **hàm phủ**. Đây là lý do phải nêu cả tập đầu vào và tập đích khi thảo luận các tính chất của một ánh xạ.

> **Quy ước dùng trong bài:** “Miền giá trị” là **tập các giá trị thực sự đạt được** (*range/image*). Một số tài liệu dùng từ “miền giá trị” theo nghĩa tập đích; để tránh nhầm, bài này gọi rõ **tập đích** (*codomain*) khi nói về tập B được khai báo.

### 3.2. Không đồng nhất ký hiệu với ngữ cảnh dữ liệu

Hàm \(f(x)=x^2\) tự nó **chưa xác định hoàn toàn** miền và tập đích nếu chưa chỉ rõ x thuộc tập nào.

| Cách định nghĩa | Miền xác định | Tập đích | Miền giá trị |
| --- | --- | --- | --- |
| \(f:\mathbb R\to\mathbb R,\ f(x)=x^2\) | \(\mathbb R\) | \(\mathbb R\) | \([0,+\infty)\) |
| \(f:[-2,3]\to\mathbb R,\ f(x)=x^2\) | \([-2,3]\) | \(\mathbb R\) | \([0,9]\) |
| \(f:\{-2,0,2\}\to\mathbb N_0,\ f(x)=x^2\) | \(\{-2,0,2\}\) | \(\mathbb N_0\) | \(\{0,4\}\) |

Ở đây \(\mathbb N_0=\{0,1,2,\ldots\}\). Cùng một công thức có thể tạo các tập giá trị khác nhau vì đầu vào được phép khác nhau.

## 4. Tìm miền xác định từ một công thức

Khi bài toán chưa khai báo miền xác định, ta thường tìm **miền xác định tự nhiên lớn nhất trên số thực**: tập mọi số thực khiến các phép toán trong công thức có nghĩa thực.

Không nên tìm miền bằng cách chỉ thử một vài giá trị. Hãy xác định **tất cả ràng buộc**, sau đó lấy giao các tập thỏa mãn.

### 4.1. Những điều kiện thường gặp

| Thành phần biểu thức | Điều kiện trên số thực | Ví dụ |
| --- | --- | --- |
| Đa thức | Không có hạn chế bổ sung | \(x^2-3x+1\): mọi \(x\in\mathbb R\) |
| Mẫu số | Khác 0 | \(1/(x-4)\): \(x\ne4\) |
| Căn bậc hai | Biểu thức dưới căn \(\ge0\) | \(\sqrt{x+2}\): \(x\ge-2\) |
| Căn bậc chẵn | Biểu thức dưới căn \(\ge0\) | \(\sqrt[4]{3-x}\): \(x\le3\) |
| Căn bậc lẻ | Có nghĩa với mọi số thực trong căn | \(\sqrt[3]{x-8}\): mọi x thực |
| Logarit \(\log_a u\) | \(u>0\), cơ số \(a>0,\ a\ne1\) | \(\ln(x-5)\): \(x>5\) |
| Phân thức ở trong căn hoặc logarit | Phải thỏa đồng thời điều kiện của phân thức và phép ngoài | \(\sqrt{(x-1)/(x+2)}\): mẫu khác 0 và phân thức không âm |

Các điều kiện trên xét **hàm thực**. Chẳng hạn \(\sqrt{-1}\) không có giá trị thực, nhưng có giá trị trong tập số phức. Miền xác định luôn gắn với **không gian giá trị đã chọn**.

### 4.2. Ví dụ 1: hàm phân thức

\[
f(x)=\frac{2x+1}{x-3}.
\]

Mẫu số khác 0 khi \(x\ne3\). Vì vậy:

\[
D_f=\mathbb R\setminus\{3\}.
\]

Không có lý do loại bỏ \(x=-1/2\): tại đó tử bằng 0 nhưng **phép chia cho mẫu khác 0 vẫn hợp lệ**.

### 4.3. Ví dụ 2: căn bậc hai và logarit

\[
g(x)=\sqrt{5-2x}.
\]

Điều kiện:

\[
5-2x\ge0\quad\Longleftrightarrow\quad x\le\frac52.
\]

Vậy \(D_g=(-\infty,5/2]\).

Xét:

\[
h(x)=\ln(x-1)+\sqrt{6-x}.
\]

Cần đồng thời:

\[
x-1>0,\qquad 6-x\ge0.
\]

Lấy giao hai điều kiện được:

\[
D_h=(1,6].
\]

Dấu **ngoặc tròn ở 1** vì logarit không nhận 0; dấu **ngoặc vuông ở 6** vì căn bậc hai của 0 được phép.

### 4.4. Ví dụ 3: biểu thức hữu tỉ dưới căn

\[
k(x)=\sqrt{\frac{x-1}{x+2}}.
\]

Bước 1: \(x\ne-2\).

Bước 2: cần:

\[
\frac{x-1}{x+2}\ge0.
\]

Các điểm cần xét dấu là \(x=-2\) và \(x=1\):

| Khoảng | Dấu tử \(x-1\) | Dấu mẫu \(x+2\) | Dấu phân thức | Hợp lệ? |
| --- | --- | --- | --- | --- |
| \(x<-2\) | Âm | Âm | Dương | Có |
| \(-2<x<1\) | Âm | Dương | Âm | Không |
| \(x=1\) | 0 | Dương | 0 | Có |
| \(x>1\) | Dương | Dương | Dương | Có |

Vậy:

\[
D_k=(-\infty,-2)\cup[1,+\infty).
\]

**Không được** rút điều kiện thành \(x-1\ge0\) một cách máy móc, vì thương có thể không âm khi cả tử và mẫu cùng âm.

### 4.5. Quy trình thực hành

1. Ghi rõ đang xét số thực, số nguyên, số phức hay một tập dữ liệu cụ thể.
2. Tìm mọi phép có ràng buộc: mẫu số, căn bậc chẵn, logarit, hàm đã ghép.
3. Viết các bất đẳng thức hoặc điều kiện loại trừ.
4. Giải từng điều kiện và lấy **giao** của chúng.
5. Kiểm tra các **điểm biên** có được lấy hay không.
6. Nếu bài toán cung cấp miền ban đầu A, lấy thêm giao với A thay vì tự mở rộng miền.

## 5. Tìm miền giá trị của một hàm

Miền giá trị trả lời: **Hàm có thể cho ra những giá trị nào khi x chạy trên miền xác định?**

Có nhiều cách tìm:

- Dựa vào đặc tính phép toán: bình phương không âm, căn bậc hai không âm.
- Dùng biến đổi \(y=f(x)\), giải x theo y, rồi xét khi nào tồn tại x hợp lệ.
- Dùng tính đơn điệu, cực trị hoặc liên tục trên một khoảng thích hợp.
- Với miền hữu hạn, liệt kê ảnh của từng phần tử.
- Với bài toán tính toán thực tế, kiểm chứng bằng số liệu có thể **gợi ý** miền giá trị nhưng không thay thế chứng minh cho miền vô hạn.

### 5.1. Ví dụ: bình phương và giá trị tuyệt đối

\[
f(x)=(x-2)^2,\qquad D_f=\mathbb R.
\]

Vì bình phương không âm và \(f(2)=0\), đồng thời với mọi \(y\ge0\) ta chọn \(x=2+\sqrt y\) để có \(f(x)=y\), nên:

\[
f(D_f)=[0,+\infty).
\]

Tương tự \(g(x)=|x-2|\) trên \(\mathbb R\) cũng có miền giá trị \([0,+\infty)\). Hai hàm có **cùng miền giá trị** nhưng **khác quy tắc**: cùng miền giá trị không có nghĩa là cùng hàm.

### 5.2. Ví dụ: ảnh bị thu hẹp khi giới hạn miền

Cho \(f(x)=x^2\) nhưng miền chỉ là \(D_f=[-2,1]\).

- Giá trị nhỏ nhất là 0, đạt khi \(x=0\).
- Giá trị lớn nhất là 4, đạt khi \(x=-2\).
- Vì hàm liên tục trên đoạn và nhận mọi giá trị trung gian, miền giá trị là:

\[
f([-2,1])=[0,4].
\]

Nếu miền là tập rời rạc \(A=\{-2,0,1\}\), thì miền giá trị chỉ là \(\{0,1,4\}\), **không phải cả đoạn** \([0,4]\).

### 5.3. Ví dụ: hàm nghịch đảo

\[
g(x)=\frac{1}{x-3},\qquad D_g=\mathbb R\setminus\{3\}.
\]

Không có giá trị đầu ra bằng 0 vì tử số 1 không bằng 0. Ngược lại, với mọi \(y\ne0\), giải:

\[
y=\frac1{x-3}
\quad\Longleftrightarrow\quad
x=3+\frac1y.
\]

Giá trị x thu được khác 3 nên hợp lệ. Do đó:

\[
g(D_g)=\mathbb R\setminus\{0\}.
\]

Lập luận gồm **hai chiều**: chứng minh 0 không thể đạt và mọi giá trị khác 0 đều có một đầu vào tạo ra nó.

### 5.4. Miền giá trị không nhất thiết là khoảng

Xét hàm rẽ nhánh:

\[
h(x)=
\begin{cases}
0,&x<0,\\
1,&x\ge0.
\end{cases}
\]

Với \(D_h=\mathbb R\), miền giá trị là \(\{0,1\}\). Không có đầu ra 0,5 dù 0,5 nằm giữa 0 và 1.

Đây là kiểu hàm thường gặp trong các chương trình phân loại: đầu vào có thể liên tục, nhưng kết quả chỉ là một tập nhãn hữu hạn.

## 6. Kiểm tra một quan hệ có phải hàm hay không

Một **quan hệ** từ A sang B là tập các cặp \((x,y)\). Nó là một hàm **trên toàn bộ A** khi mỗi x thuộc A xuất hiện với **đúng một** giá trị y tương ứng.

Xét:

\[
R_1=\{(1,2),(2,4),(3,6)\}.
\]

Nếu miền xác định được chọn là \(A=\{1,2,3\}\), \(R_1\) là hàm.

Xét:

\[
R_2=\{(1,2),(1,5),(2,4)\}.
\]

Đây **không phải hàm** trên miền có chứa 1, vì đầu vào 1 có hai đầu ra khác nhau.

Xét:

\[
R_3=\{(1,2),(2,4)\}.
\]

Nó là hàm trên \(\{1,2\}\). Nhưng nếu khai báo miền là \(\{1,2,3\}\), nó **chưa là hàm toàn phần** vì không có giá trị cho 3.

### 6.1. Phép thử đường thẳng đứng

Với một đồ thị trên mặt phẳng tọa độ, mỗi giá trị x được gán tối đa một y khi **mọi đường thẳng đứng** giao đồ thị tại nhiều nhất một điểm.

- Đồ thị \(y=x^2\) thỏa điều kiện này.
- Đường tròn \(x^2+y^2=1\) **không** biểu diễn y như một hàm đơn trị của x trên \((-1,1)\): cùng \(x=0\) có \(y=1\) và \(y=-1\).

Đường tròn có thể tách thành hai nhánh \(y=\sqrt{1-x^2}\) và \(y=-\sqrt{1-x^2}\), mỗi nhánh là một hàm trên \([-1,1]\). Nhưng phép thử đường thẳng đứng chỉ kiểm tra **tính đơn trị**; muốn là hàm trên A vẫn phải có giá trị với **mọi x thuộc A**.

## 7. Phép hợp thành hàm là gì?

### 7.1. Định nghĩa và thứ tự thực hiện

Giả sử:

\[
f:A\rightarrow B,\qquad g:B\rightarrow C.
\]

**Hợp thành** \(g\circ f:A\rightarrow C\) được định nghĩa:

\[
(g\circ f)(x)=g(f(x)).
\]

Ta **làm f trước, rồi làm g**. Cách đọc “g hợp thành f” đôi khi dễ khiến người mới làm g trước; hãy luôn nhìn biểu thức từ trong ra ngoài: \(g(\underline{f(x)})\).

~~~mermaid
flowchart LR
    A["Đầu vào x thuộc A"] --> F["Áp dụng f"]
    F --> B["Giá trị f(x) thuộc B"]
    B --> G["Áp dụng g"]
    G --> C["Đầu ra g(f(x)) thuộc C"]
~~~

Ví dụ:

\[
f(x)=x+1,\qquad g(x)=x^2.
\]

Khi đó:

\[
(g\circ f)(x)=g(x+1)=(x+1)^2,
\]

trong khi:

\[
(f\circ g)(x)=f(x^2)=x^2+1.
\]

Tại \(x=2\):

\[
(g\circ f)(2)=9,\qquad (f\circ g)(2)=5.
\]

**Phép hợp thành nhìn chung không giao hoán**: \(g\circ f\ne f\circ g\). Thứ tự các bước trong một quy trình xử lý dữ liệu cũng thường quan trọng: “làm tròn rồi nhân” có thể cho kết quả khác “nhân rồi làm tròn”.

### 7.2. Không phải hai hàm nào cũng ghép được theo cùng cách

Nếu f trả về chuỗi còn g chỉ nhận số nguyên, \(g(f(x))\) chưa có nghĩa với toàn bộ đầu ra của f. Trong toán học, điều kiện đủ dễ nhận thấy là **tập giá trị của f nằm trong miền xác định của g**.

Khi cả hai hàm được khai báo toàn phần \(f:A\to B\) và \(g:B\to C\), hợp thành được định nghĩa trên toàn bộ A.

Nếu chỉ dùng công thức có **miền tự nhiên** và có giá trị không hợp lệ, miền của hợp thành phải được tính lại.

## 8. Miền xác định của hàm hợp thành

Với các hàm có miền xác định \(D_f,D_g\), ta có:

\[
D_{g\circ f}=\{x\in D_f\mid f(x)\in D_g\}.
\]

Nói cách khác:

1. x phải là đầu vào hợp lệ của f.
2. Đầu ra f(x) phải là đầu vào hợp lệ của g.

Không được chỉ lấy giao \(D_f\cap D_g\), vì **g nhận f(x)** chứ không nhận trực tiếp x.

### 8.1. Ví dụ trọng tâm: căn bậc hai và phân thức

Cho:

\[
f(x)=\sqrt{x-1},\qquad D_f=[1,+\infty),
\]

và:

\[
g(t)=\frac{1}{t-2},\qquad D_g=\mathbb R\setminus\{2\}.
\]

Tính \(g\circ f\):

\[
(g\circ f)(x)=\frac{1}{\sqrt{x-1}-2}.
\]

Điều kiện:

- \(x-1\ge0\), tức \(x\ge1\).
- \(\sqrt{x-1}\ne2\), tức \(x-1\ne4\), hay \(x\ne5\).

Vậy:

\[
\boxed{D_{g\circ f}=[1,+\infty)\setminus\{5\}.}
\]

Tại \(x=1\), đầu ra bằng \(1/(0-2)=-1/2\), hoàn toàn hợp lệ. Tại \(x=5\), mẫu bằng 0 nên phải loại bỏ.

Bây giờ **đảo thứ tự**:

\[
(f\circ g)(x)=\sqrt{\frac{1}{x-2}-1}.
\]

Cần:

\[
x\ne2,\qquad\frac{1}{x-2}-1\ge0.
\]

Chuyển vế:

\[
\frac{3-x}{x-2}\ge0.
\]

Xét dấu theo các mốc 2 và 3, suy ra:

\[
\boxed{D_{f\circ g}=(2,3].}
\]

Đây là ví dụ quan trọng: **đổi thứ tự không chỉ đổi công thức, mà có thể đổi cả miền xác định**.

### 8.2. Lỗi thường gặp

| Cách nghĩ sai | Vì sao sai? | Cách làm đúng |
| --- | --- | --- |
| “Cả f và g đều là hàm thực nên ghép được với mọi số thực” | Có thể gặp căn âm hoặc mẫu 0 ở bước giữa | Kiểm tra đầu vào của từng bước |
| “Lấy \(D_f\cap D_g\)” | g nhận giá trị \(f(x)\), không nhận x | Dùng \(x\in D_f\) và \(f(x)\in D_g\) |
| “Tính \(g\circ f\) tức làm g trước” | Sai thứ tự theo ký hiệu | Áp dụng hàm ở trong trước |
| “Nếu công thức đại số rút gọn thì miền cũng tự mở rộng” | Phép biến đổi có thể làm mất điều kiện ban đầu | Giữ điều kiện của từng phép trong biểu thức gốc |

### 8.3. Rút gọn không tự xóa điều kiện miền

Xét:

\[
h(x)=\frac{x^2-1}{x-1}.
\]

Từ công thức gốc, \(x\ne1\). Trên miền đó:

\[
h(x)=x+1.
\]

Nhưng \(h(1)\) **vẫn không được xác định** theo định nghĩa ban đầu. Hàm \(k(x)=x+1\) trên toàn bộ \(\mathbb R\) là **một hàm khác**, dù \(h(x)=k(x)\) với mọi \(x\ne1\).

Trong lập trình, một phép tối ưu bỏ bước kiểm tra có thể biến một đầu vào từng bị từ chối thành đầu vào hợp lệ ngoài ý muốn. **Tương đương biểu thức trên miền đang xét** phải đi cùng quy tắc về miền.

## 9. Phép hợp thành có những tính chất gì?

### 9.1. Tính kết hợp

Khi các miền và tập đích tương thích:

\[
h\circ(g\circ f)=(h\circ g)\circ f.
\]

Vì hai vế đều đưa x qua ba bước:

\[
h(g(f(x))).
\]

Điều này cho phép nhóm các bước theo cấu trúc thuận tiện khi thiết kế chương trình. **Thứ tự thực hiện f → g → h vẫn giữ nguyên**; tính kết hợp không cho phép đảo bước.

### 9.2. Hàm đồng nhất

Hàm đồng nhất trên tập A là:

\[
\operatorname{id}_A:A\to A,\qquad \operatorname{id}_A(x)=x.
\]

Nếu \(f:A\to B\), ta có:

\[
f\circ\operatorname{id}_A=f,\qquad
\operatorname{id}_B\circ f=f.
\]

Trong một pipeline dữ liệu, bước đồng nhất tương tự một phép biến đổi giữ nguyên giá trị. Tuy nhiên, trong chương trình thực, “trả lại đối tượng nguyên vẹn” và “tạo bản sao bằng giá trị” có thể khác nhau về **định danh đối tượng và khả năng thay đổi trạng thái**.

### 9.3. Không giao hoán

Thông thường:

\[
g\circ f\ne f\circ g.
\]

Các phép biến đổi có thể giao hoán trong **những trường hợp riêng**, nhưng phải chứng minh chứ không được mặc định.

Ví dụ \(f(x)=x+2,\ g(x)=x+5\) trên \(\mathbb R\): cả hai thứ tự đều cho \(x+7\). Nhưng với \(f(x)=2x,\ g(x)=x+5\), hai thứ tự lần lượt cho \(2x+5\) và \(2x+10\).

## 10. Hàm đơn ánh, toàn ánh, song ánh và hàm ngược

Bốn khái niệm này giúp hiểu khi nào một phép biến đổi có thể **khôi phục lại đầu vào** và khi nào đầu ra bao phủ toàn bộ tập đích.

### 10.1. Đơn ánh (injective)

Hàm \(f:A\to B\) **đơn ánh** khi hai đầu vào khác nhau luôn cho hai đầu ra khác nhau. Phát biểu tương đương:

\[
f(x_1)=f(x_2)\Longrightarrow x_1=x_2.
\]

Ví dụ \(f(x)=2x+1\) trên \(\mathbb R\) đơn ánh. Nếu \(2x_1+1=2x_2+1\), ta suy ra \(x_1=x_2\).

Hàm \(f(x)=x^2\) trên \(\mathbb R\) **không đơn ánh**, vì \(-2\) và 2 đều cho 4.

### 10.2. Toàn ánh / phủ (surjective)

Hàm \(f:A\to B\) **toàn ánh** khi **mọi** \(y\in B\) đều có ít nhất một \(x\in A\) sao cho \(f(x)=y\):

\[
f(A)=B.
\]

Ví dụ \(f:\mathbb R\to\mathbb R,\ f(x)=x^2\) **không toàn ánh**, vì các số âm trong B không có tiền ảnh.

Nhưng \(g:\mathbb R\to[0,+\infty),\ g(x)=x^2\) **toàn ánh**. Tính chất này phụ thuộc **tập đích được khai báo**, không chỉ công thức.

### 10.3. Song ánh (bijective)

Một hàm **song ánh** khi vừa **đơn ánh** vừa **toàn ánh**: mọi phần tử của tập đích có **đúng một** tiền ảnh.

Ví dụ:

\[
f:\mathbb R\to\mathbb R,\qquad f(x)=3x-2
\]

là song ánh. Với bất kỳ y thực, chọn \(x=(y+2)/3\) sẽ cho \(f(x)=y\); đầu vào này cũng là duy nhất.

### 10.4. Hàm ngược (inverse function)

Một hàm \(f:A\to B\) có hàm ngược **toàn phần** \(f^{-1}:B\to A\) khi f là song ánh. Hai công thức:

\[
f^{-1}(f(x))=x,\quad x\in A,
\]

\[
f(f^{-1}(y))=y,\quad y\in B.
\]

Với \(f(x)=3x-2\), hàm ngược là:

\[
f^{-1}(y)=\frac{y+2}{3}.
\]

Với \(f(x)=x^2\) trên toàn bộ \(\mathbb R\), **không có hàm ngược đơn trị** trên miền giá trị vì \(y=4\) có hai tiền ảnh \(-2\) và 2. Nếu **giới hạn miền** của f thành \([0,+\infty)\) và chọn tập đích \([0,+\infty)\), hàm trở thành song ánh, có ngược:

\[
f^{-1}(y)=\sqrt{y}.
\]

**Chú ý:** \(f^{-1}\) là ký hiệu **hàm ngược**, không phải \(1/f(x)\). Với hàm \(f(x)=3x-2\), hai biểu thức \((f^{-1})(x)\) và \(1/f(x)\) hoàn toàn khác nhau.

### 10.5. Liên hệ tới lưu trữ và bảo mật

Một phép **làm tròn, cắt bớt chữ số hoặc băm** thường là nhiều-đến-một, nên không thể khôi phục chính xác đầu vào chỉ từ đầu ra. Nhưng không được suy luận rằng mọi hàm không đơn ánh đều “bảo mật”: tính không đảo ngược về mặt thực tế của hàm băm mật mã đòi hỏi **thiết kế và giả định bảo mật chuyên biệt**, khác với nhận xét toán học rằng có nhiều đầu vào chung một đầu ra.

## 11. Hàm từng đoạn và các quy tắc rẽ nhánh

Nhiều hệ thống thực tế có quy tắc **tùy điều kiện**. Hàm từng đoạn là cách biểu diễn toán học của phép rẽ nhánh.

Ví dụ, tính phí theo số lượt truy cập n là số nguyên không âm:

\[
c(n)=
\begin{cases}
0, & 0\le n\le100,\\
2(n-100), & n>100.
\end{cases}
\]

Ở đây:

- Miền xác định: \(\mathbb N_0\).
- Đầu ra là số tiền theo đơn vị quy ước trong bài toán.
- Miền giá trị thực tế: \(\{0,2,4,6,\ldots\}\).

Mã Python tương ứng:

~~~python
def phi_truy_cap(n: int) -> int:
    if type(n) is not int or n < 0:
        raise ValueError("n phai la so nguyen khong am")
    if n <= 100:
        return 0
    return 2 * (n - 100)

print(phi_truy_cap(90))   # 0
print(phi_truy_cap(101))  # 2
print(phi_truy_cap(103))  # 6
~~~

Việc kiểm tra kiểu và n ≥ 0 là **triển khai điều kiện miền**. Nếu bỏ kiểm tra, Python vẫn có thể tính giá trị cho đầu vào âm, nhưng giá trị đó không thuộc **đặc tả của hàm phí**.

Với hàm từng đoạn, cần bảo đảm:

1. **Không có khoảng trống:** mọi đầu vào thuộc miền đều rơi vào ít nhất một nhánh.
2. **Không có kết quả xung đột:** nếu các nhánh giao nhau, chúng phải cho cùng kết quả hoặc có thứ tự ưu tiên được đặc tả.
3. **Điểm biên rõ ràng:** n = 100 ở nhánh nào, n = 101 ở nhánh nào.

## 12. Hàm trong chương trình: kiểu dữ liệu và tính hợp lệ

### 12.1. Chữ ký kiểu dữ liệu tương tự ký hiệu hàm

Trong lập trình, một hàm có thể được mô tả là:

~~~text
parse_temperature : String -> Float
to_kelvin        : Float  -> Float
classify          : Float  -> Label
~~~

Ký hiệu gần giống:

\[
f:A\rightarrow B.
\]

Tuy nhiên, **kiểu dữ liệu không luôn là toàn bộ miền hợp lệ**.

Ví dụ:

- Một chuỗi bất kỳ thuộc kiểu String, nhưng không phải chuỗi nào cũng phân tích được thành nhiệt độ.
- Một số kiểu Float có thể chứa NaN hoặc vô cực, trong khi thuật toán chỉ nhận số hữu hạn.
- Một giá trị nhiệt độ C phải được kiểm tra đơn vị và miền vật lý phù hợp với mục tiêu.
- Có thể có ngoại lệ, trả về giá trị lỗi hoặc giao tiếp mạng thất bại.

Vì vậy, với chương trình, ta thường cần phân biệt:

- **Miền kiểu (type domain):** mọi giá trị biểu diễn được bởi kiểu.
- **Miền nghiệp vụ hợp lệ:** tập con thỏa quy tắc đã đặc tả.
- **Kết quả thành công:** kiểu và tập giá trị mà tác vụ thực sự trả về khi chạy thành công.
- **Đường thất bại:** ngoại lệ, kết quả lỗi, timeout hoặc trạng thái chưa xác định.

Một chương trình có thể mô hình hóa hàm **toàn phần** bằng cách cho mọi đầu vào một kết quả thuộc kiểu tổng như *Success(value) hoặc Error(reason)*. Đây là cách rõ ràng để không giấu lỗi trong giá trị mặc định.

### 12.2. Ví dụ Python: bảo vệ miền khi hợp thành

~~~python
import math

def f(x: float) -> float:
    """f(x) = sqrt(x - 1), chi nhan x >= 1."""
    if not math.isfinite(x) or x < 1:
        raise ValueError("x phai huu han va x >= 1")
    return math.sqrt(x - 1)

def g(t: float) -> float:
    """g(t) = 1 / (t - 2), chi nhan t != 2."""
    if not math.isfinite(t) or t == 2:
        raise ValueError("t phai huu han va khac 2")
    return 1 / (t - 2)

def hop_thanh(ham_ngoai, ham_trong):
    return lambda x: ham_ngoai(ham_trong(x))

g_sau_f = hop_thanh(g, f)
f_sau_g = hop_thanh(f, g)

print(g_sau_f(1.0))  # -0.5
print(f_sau_g(3.0))  # 0.0

try:
    print(g_sau_f(5.0))  # f(5) = 2, g(2) khong xac dinh
except ValueError as exc:
    print("Khong thuoc mien hop thanh:", exc)
~~~

Ý nghĩa:

1. Hàm **f** tự kiểm tra điều kiện \(x\ge1\).
2. Hàm **g** tự kiểm tra điều kiện đầu vào khác 2.
3. Hàm **hop_thanh** không tự tạo miền mới; nó áp dụng hàm trong rồi đưa kết quả cho hàm ngoài.
4. Khi \(x=5\), lỗi xuất hiện ở **bước g**, dù đầu vào ban đầu hợp lệ cho f.

Mã minh họa dùng **số dấu phẩy động** (*floating point*) trong máy tính. So sánh chính xác với 2 có thể không phù hợp cho dữ liệu tính gần đúng; khi thiết kế ứng dụng thật cần xác định yêu cầu về **sai số, độ chính xác và vùng số không ổn định** thay vì chỉ sao chép điều kiện toán học.

### 12.3. Hàm toán học và hàm có tác dụng phụ

Hàm toán học có tính chất: với cùng đầu vào, giá trị đầu ra của nó được xác định duy nhất và không phụ thuộc vào việc gọi vào lúc nào.

Nhưng một hàm trong chương trình có thể:

- Đọc giờ hiện tại.
- Lấy số ngẫu nhiên.
- Truy vấn trạng thái cơ sở dữ liệu đang thay đổi.
- Gửi yêu cầu qua mạng.
- Ghi tệp hoặc thay đổi đối tượng.

Ví dụ hàm **lay_so_du(account_id)** có thể trả số khác nhau vào hai thời điểm dù account_id không đổi. Để mô hình hóa bằng hàm toán học, ta có thể bổ sung **trạng thái hoặc thời điểm** vào đầu vào:

\[
\operatorname{balance}(\text{account\_id},\text{state})=\text{amount}.
\]

Tư duy này giúp phân biệt **hàm thuần** và **tác vụ có trạng thái/tác dụng phụ**, đồng thời giúp kiểm thử và lý giải hệ thống chính xác hơn.

## 13. Hợp thành hàm trong pipeline xử lý dữ liệu

Giả sử cảm biến gửi nhiệt độ dưới dạng chuỗi. Hệ thống cần:

1. Chuyển chuỗi thành số.
2. Kiểm tra số hữu hạn và nhiệt độ có ý nghĩa vật lý theo chính sách.
3. Chuyển từ độ C sang Kelvin.
4. Gắn nhãn cho báo cáo.

~~~mermaid
flowchart LR
    I["Chuỗi '25.0'"] --> P["parse: chuỗi thành số C"]
    P --> V["validate: kiểm tra miền hợp lệ"]
    V --> K["to_kelvin: C + 273.15"]
    K --> L["label: phân loại"]
    L --> O["Nhãn báo cáo"]
~~~

Một ví dụ triển khai minh họa:

~~~python
import math

def parse_celsius(text: str) -> float:
    """Chuyen chuoi bieu dien so thanh do C."""
    value = float(text)  # Co the raise ValueError
    if not math.isfinite(value):
        raise ValueError("Nhiet do phai la so huu han")
    return value

def validate_celsius(value: float) -> float:
    """Tu choi gia tri thap hon do khong tuyet doi."""
    if value < -273.15:
        raise ValueError("Thap hon do khong tuyet doi")
    return value

def to_kelvin(value: float) -> float:
    return value + 273.15

def label_kelvin(value: float) -> str:
    if value < 290:
        return "lanh"
    if value <= 310:
        return "on_dinh"
    return "nong"

def process(text: str) -> str:
    celsius = parse_celsius(text)
    checked = validate_celsius(celsius)
    kelvin = to_kelvin(checked)
    return label_kelvin(kelvin)

print(process("25.0"))   # on_dinh
print(process("45.0"))   # nong
~~~

Trong quy trình này, mỗi bước có một **hợp đồng đầu vào/đầu ra**. Nếu chuỗi là “unknown”, bước chuyển số không thành công. Nếu giá trị nhỏ hơn −273,15 °C, bước kiểm tra từ chối. Nếu dữ liệu hợp lệ, giá trị tiếp tục đi qua các bước.

Hàm **label_kelvin** làm mất thông tin: nhiều nhiệt độ khác nhau cùng nhận một nhãn. Do đó không thể dựa vào nhãn “on_dinh” để khôi phục chính xác giá trị ban đầu. Đây là một ví dụ về **hợp thành có bước không đơn ánh**.

Các ngưỡng 290 K và 310 K là ví dụ phân loại minh họa, không phải ngưỡng an toàn hay tiêu chuẩn y tế.

## 14. Liên hệ với cấu trúc dữ liệu và cơ sở dữ liệu

### 14.1. Bảng ánh xạ và khóa duy nhất

Một cấu trúc **dictionary/map** có thể lưu ánh xạ từ khóa đến giá trị. Nếu mỗi khóa chỉ có một giá trị hiện hành, tra cứu theo khóa tương tự một hàm:

\[
f(\text{user\_id})=\text{email}.
\]

Trong cơ sở dữ liệu quan hệ, một **khóa chính** xác định duy nhất mỗi bản ghi. Một thuộc tính phụ thuộc hàm vào khóa nếu mỗi giá trị khóa quyết định đúng một giá trị thuộc tính trong một trạng thái dữ liệu thỏa ràng buộc.

Ví dụ:

~~~text
student_id -> student_name
student_id -> enrollment_date
~~~

Ký hiệu trên mô tả **phụ thuộc hàm** khi thiết kế lược đồ, không có nghĩa tên học viên không thể thay đổi theo thời gian. Phụ thuộc được hiểu trong **mỗi trạng thái hợp lệ của bảng**; khi cần lưu lịch sử, mô hình có thể bổ sung thời điểm hoặc phiên bản.

### 14.2. Không phải quan hệ nào cũng đơn trị

Một học viên có thể đăng ký **nhiều** lớp. Quan hệ:

~~~text
student_id -> class_id
~~~

không phải phụ thuộc hàm nói chung, vì một student_id có thể xuất hiện với nhiều class_id. Có thể mô hình hóa:

- Ánh xạ từ student_id sang **tập** class_id, tức một hàm trả về collection.
- Quan hệ nhiều-nhiều được lưu trong bảng nối với khóa thích hợp.
- Hàm tra cứu một đăng ký theo khóa ghép \((student\_id,class\_id)\).

Việc chọn mô hình ảnh hưởng tới dữ liệu, truy vấn và thuật toán. Không được nhầm “mỗi lần gọi API chỉ trả một dòng” với “quan hệ nghiệp vụ vốn là một-một”.

### 14.3. Hợp thành truy vấn

Ví dụ muốn lấy tên lớp của một đăng ký:

\[
\text{registration\_id}
\xrightarrow{f}
\text{class\_id}
\xrightarrow{g}
\text{class\_name}.
\]

Hàm hợp thành \(g\circ f\) chỉ có kết quả khi:

1. Mã đăng ký tồn tại.
2. Bản ghi đăng ký có mã lớp hợp lệ.
3. Mã lớp được tìm thấy trong bảng lớp theo hợp đồng dữ liệu.

Nếu khóa ngoại bị lỗi hoặc bản ghi bị xóa, hợp thành **không thành công** trừ khi thiết kế có kết quả lỗi rõ ràng. Trong cơ sở dữ liệu thực, điều kiện này liên quan đến **ràng buộc toàn vẹn tham chiếu**, giao dịch và cách xử lý thiếu dữ liệu.

## 15. Liên hệ với thuật toán, hệ điều hành và mạng

### 15.1. Hợp thành và độ phức tạp

Xét \(h=g\circ f\). Giả sử để tính f cần \(T_f(n)\) bước với đầu vào kích thước n; kết quả f có kích thước m; tính g cần \(T_g(m)\) bước. Chi phí tổng quát có dạng:

\[
T_h(n)=T_f(n)+T_g(m(n))+\text{chi phí chuyển giao dữ liệu}.
\]

Không thể đơn giản kết luận mọi hợp thành có thời gian O(1). Ví dụ:

- f sắp xếp n bản ghi: thường \(O(n\log n)\).
- g duyệt bản ghi đã sắp xếp: \(O(n)\).
- Hợp thành có chi phí \(O(n\log n)\) nếu không có chi phí khác lớn hơn.

Ngược lại, nếu f lọc từ n phần tử thành m phần tử và g xử lý \(O(m^2)\), tổng chi phí có thể là \(O(n+m^2)\). Cần biết m phụ thuộc n thế nào để biểu diễn theo n.

Về bộ nhớ, nếu f tạo ra m phần tử để g dùng, chi phí có thể thêm \(O(m)\). Một pipeline **lazy/streaming** có thể giảm việc giữ toàn bộ trung gian, nhưng không phải thuật toán nào cũng hỗ trợ xử lý luồng.

### 15.2. Hàm tổng quát và trạng thái lỗi

Một hàm đọc tài nguyên từ đĩa không chỉ “đầu vào là đường dẫn, đầu ra là nội dung”. Nó có thể thất bại vì:

- Tệp không tồn tại.
- Người gọi thiếu quyền.
- Tệp đang bị thay đổi.
- Đĩa hoặc hệ thống tệp lỗi.

Tương tự, một bước gọi API mạng có thể bị timeout, trả dữ liệu sai định dạng hoặc nhận kết quả không rõ đã được xử lý hay chưa. Vì vậy một pipeline thực tế thường phải hợp thành **cả kết quả thành công và đường lỗi**, thay vì giả định mọi phép biến đổi đều xác định trên mọi đầu vào.

Một hợp đồng đơn giản có thể là:

~~~text
read_file : Path -> Result[Bytes, FileError]
decode    : Bytes -> Result[Text, DecodeError]
parse     : Text -> Result[Record, ParseError]
~~~

Muốn hợp thành ba bước này, không thể truyền trực tiếp đối tượng **Result[Bytes, FileError]** vào hàm **decode(Bytes)**. Cần lấy **giá trị thành công** hoặc **truyền tiếp lỗi**. Các kỹ thuật như xử lý ngoại lệ, Option/Maybe, Result/Either và phép kết hợp xử lý lỗi giúp mô hình hóa điều đó.

### 15.3. Hợp thành không đảm bảo an toàn khi đồng thời

Giả sử bước f đọc “số chỗ còn lại” và bước g xác nhận đặt chỗ. Ngay cả khi cả hai bước riêng lẻ được viết đúng, **trạng thái có thể thay đổi ở giữa** do tiến trình khác. Toán học của hợp thành không tự cấp phát khóa hay giao dịch.

Một quy tắc “số chỗ đã nhận không vượt sức chứa” cần được bảo đảm bằng cơ chế cập nhật nguyên tử phù hợp trong cơ sở dữ liệu hoặc hệ thống điều phối, cùng kiểm thử các tình huống tranh chấp. Đây là ví dụ kết nối giữa **quy tắc hàm**, **trạng thái hệ điều hành**, **mạng** và **tính nhất quán dữ liệu**.

## 16. Kiểm thử hàm và hợp thành

Kiểm thử tốt xuất phát từ **miền xác định và miền giá trị**, không chỉ từ vài giá trị “chạy được”.

### 16.1. Bốn nhóm kiểm thử

| Nhóm | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Đầu vào điển hình** | Hàm có cho kết quả đúng trong miền thông thường? | \(f(4)=2\) với \(f(x)=\sqrt{x}\) |
| **Điểm biên** | Có nhận đúng biên được phép? | \(f(0)=0\) hợp lệ |
| **Ngoài miền** | Hàm xử lý đầu vào không hợp lệ thế nào? | \(f(-1)\) bị từ chối trong tập số thực |
| **Hợp thành** | Đầu ra bước trước có hợp lệ cho bước sau? | \(g(f(5))\) không xác định khi \(g(t)=1/(t-2)\), \(f(x)=\sqrt{x-1}\) |

### 16.2. Kiểm thử tính chất

Ngoài kiểm thử vài giá trị cụ thể, có thể kiểm tra **tính chất toán học**:

- Với mọi x trong miền \(f(x)=x^2\) trên số thực, \(f(x)\ge0\).
- Với mọi x thực, \(f(x)=2x+1\) đơn ánh.
- Với x thuộc miền của \(g\circ f\), kết quả hợp thành phải trùng kết quả áp dụng f rồi g.
- Với hàm song ánh, \(f^{-1}(f(x))=x\) trên miền của f.
- Với một hàm phí được đặc tả trên số nguyên không âm, đầu ra không âm.

Đây có thể là các **property-based tests** được tạo đầu vào tự động, nhưng phép kiểm thử hữu hạn **không thay thế chứng minh tổng quát**. Với số thực biểu diễn bằng float, một tính chất đại số đúng trong toán có thể sai số do làm tròn; nên có chính sách sai số phù hợp thay vì dùng so sánh tuyệt đối cho mọi phép tính.

### 16.3. Kiểm thử điểm biên của hàm hợp thành

Với \(g(f(x))=1/(\sqrt{x-1}-2)\):

| x | Trạng thái | Lý do |
| --- | --- | --- |
| 0 | Không hợp lệ | Căn của số âm |
| 1 | Hợp lệ, kết quả \(-1/2\) | Căn bằng 0, mẫu bằng −2 |
| 4 | Hợp lệ | Căn bằng \(\sqrt3\), mẫu khác 0 |
| 5 | Không hợp lệ | Đầu ra f bằng 2, khiến mẫu của g bằng 0 |
| 6 | Hợp lệ | Căn bằng \(\sqrt5\), mẫu khác 0 |

Một hệ thống cần kiểm thử **đúng tại điểm loại trừ** và cả các điểm lân cận khi độ chính xác số ảnh hưởng kết quả.

## 17. Những nhầm lẫn thường gặp

| Nhầm lẫn | Phân biệt đúng |
| --- | --- |
| “Hàm chỉ là một công thức” | Hàm còn có thể là bảng ánh xạ, thuật toán hoặc quy tắc từng đoạn; cần biết miền và tập đích |
| “Tập đích và miền giá trị luôn giống nhau” | Miền giá trị là tập các kết quả đạt được, có thể là tập con thực sự của tập đích |
| “Hai đầu vào cùng một đầu ra nghĩa là không phải hàm” | Đó vẫn có thể là hàm; chỉ không đơn ánh |
| “Một đầu vào có hai đầu ra vẫn là hàm” | Không phải hàm đơn trị nếu thiếu thông tin bổ sung để phân biệt các kết quả |
| “Tìm miền bằng cách thử vài số” | Cần giải tất cả điều kiện từ phép toán và miền đầu vào |
| “Miền giá trị của x² luôn là \([0,\infty)\)” | Phụ thuộc miền xác định; trên \(\{-2,0,1\}\) chỉ là \(\{0,1,4\}\) |
| “\(g\circ f\) là làm g rồi f” | Ký hiệu \(g(f(x))\): f trước, g sau |
| “Miền hợp thành là \(D_f\cap D_g\)” | Phải yêu cầu \(x\in D_f\) và \(f(x)\in D_g\) |
| “Rút gọn công thức thì điểm bị loại tự trở lại” | Miền của biểu thức gốc vẫn cần được giữ |
| “Hàm có ngược nếu giải được phương trình y=f(x)” | Cần nghiệm **duy nhất** và bao phủ đúng tập đích để có ngược toàn phần |
| “Hàm máy tính trả cùng giá trị nếu gọi cùng tham số” | Hàm có trạng thái, đọc thời gian/mạng có thể khác; cần mô hình hóa trạng thái và tác dụng phụ |
| “Kiểu dữ liệu giống miền xác định” | Kiểu thường rộng hơn miền nghiệp vụ hợp lệ; có ngoại lệ, dữ liệu thiếu, NaN |
| “Ghép các bước đúng thì toàn pipeline chắc chắn đúng” | Còn phải xét hợp đồng dữ liệu, tác dụng phụ, xử lý lỗi, đồng thời và môi trường chạy |

## 18. Bài tập tự luyện

### Bài 1 — Phân biệt ba tập

Cho:

\[
f:\{-2,-1,0,1,2\}\to\{0,1,2,3,4,5\},\qquad f(x)=x^2.
\]

Hãy nêu **miền xác định**, **tập đích** và **miền giá trị**. Hàm có đơn ánh không? Có toàn ánh lên tập đích đã khai báo không?

### Bài 2 — Miền xác định của phân thức

Tìm miền xác định của:

\[
f(x)=\frac{x+4}{x^2-9}.
\]

### Bài 3 — Miền xác định với căn và logarit

Tìm miền xác định của:

\[
g(x)=\sqrt{x+2}+\ln(5-x).
\]

### Bài 4 — Miền xác định của căn phân thức

Tìm miền xác định của:

\[
h(x)=\sqrt{\frac{x-2}{x+1}}.
\]

### Bài 5 — Miền giá trị trên đoạn

Cho \(f(x)=(x-1)^2\) với \(x\in[-1,3]\). Tìm miền giá trị. Nếu chỉ cho x thuộc \(\{-1,1,3\}\), miền giá trị thay đổi thế nào?

### Bài 6 — Hợp thành không giao hoán

Cho \(f(x)=3x+1\) và \(g(x)=x^2\), với x thực. Tính:

1. \((g\circ f)(x)\).
2. \((f\circ g)(x)\).
3. Hai hàm hợp thành có giống nhau không? Tìm một x cho hai kết quả khác nhau.

### Bài 7 — Miền của hợp thành

Cho:

\[
f(x)=\sqrt{x+1},\qquad g(t)=\frac1{t-3}.
\]

Tìm công thức và miền xác định của \(g\circ f\).

### Bài 8 — Tính hợp lệ của một ánh xạ

Cho quan hệ \(R=\{(a,1),(b,2),(b,3),(c,1)\}\). R có phải hàm từ \(A=\{a,b,c\}\) sang tập \(\{1,2,3\}\) không? Sửa quan hệ theo một cách để trở thành hàm.

### Bài 9 — Hàm ngược

Xét \(f:\mathbb R\to\mathbb R,\ f(x)=5x-10\).

1. Chứng minh f là song ánh.
2. Tìm hàm ngược.
3. Kiểm tra hai phép hợp thành \(f^{-1}\circ f\) và \(f\circ f^{-1}\).

### Bài 10 — Bài toán pipeline

Một dịch vụ nhận số lượng sản phẩm dưới dạng chuỗi, sau đó đổi sang số nguyên, kiểm tra số lượng \(\ge0\), rồi tính tiền theo đơn giá 15 đơn vị tiền.

Hãy mô tả:

1. Đầu vào và đầu ra của mỗi bước.
2. Điều gì xảy ra nếu chuỗi là “abc”, “-2” hoặc “3.5”?
3. Vì sao không nên thay lỗi phân tích dữ liệu bằng số 0 mà không có quy tắc nghiệp vụ?
4. Nếu đơn giá được lấy từ API đang thay đổi, cần bổ sung đầu vào nào để mô hình hóa kết quả thành một hàm có nghĩa toán học?

### Bài 11 — So sánh độ phức tạp

Một quy trình có f lọc n bản ghi thành m bản ghi trong \(O(n)\), và g sắp xếp m bản ghi trong \(O(m\log m)\). Nêu chi phí tổng theo n và m. Nếu \(m\le n\), suy ra chặn trên theo n.

### Bài 12 — Thiết kế tình huống thực tế

Một ứng dụng ánh xạ **mã học viên → danh sách khóa học**. Mỗi học viên có thể có nhiều khóa học.

1. Đây có thể là một hàm không, nếu **đầu ra là cả danh sách**?
2. Nếu đổi đầu ra thành “một mã khóa học”, liệu quan hệ còn là hàm không?
3. Nếu cùng một mã học viên cho danh sách khác nhau ở hai thời điểm, cần thêm điều gì vào mô hình?

## 19. Gợi ý lời giải

**Bài 1.** Miền xác định \(\{-2,-1,0,1,2\}\). Tập đích \(\{0,1,2,3,4,5\}\). Miền giá trị \(\{0,1,4\}\). Không đơn ánh vì \(f(-1)=f(1)=1\). Không toàn ánh vì 2, 3, 5 trong tập đích không đạt được.

**Bài 2.** Mẫu \(x^2-9=(x-3)(x+3)\ne0\); do đó \(D_f=\mathbb R\setminus\{-3,3\}\).

**Bài 3.** Cần \(x+2\ge0\) và \(5-x>0\), suy ra \(D_g=[-2,5)\).

**Bài 4.** Cần \(x\ne-1\) và \((x-2)/(x+1)\ge0\). Xét dấu tại \(-1,2\), được \(D_h=(-\infty,-1)\cup[2,+\infty)\).

**Bài 5.** Trên \([-1,3]\), hàm đạt cực tiểu 0 tại x=1 và cực đại 4 tại x=-1 hoặc x=3; miền giá trị \([0,4]\). Trên \(\{-1,1,3\}\), miền giá trị chỉ \(\{0,4\}\).

**Bài 6.** \(g(f(x))=(3x+1)^2\); \(f(g(x))=3x^2+1\). Tại x=1, hai kết quả lần lượt bằng 16 và 4, nên không bằng nhau.

**Bài 7.** \((g\circ f)(x)=1/(\sqrt{x+1}-3)\). Cần \(x\ge-1\) và \(\sqrt{x+1}\ne3\), tức \(x\ne8\). Miền \(D_{g\circ f}=[-1,+\infty)\setminus\{8\}\).

**Bài 8.** Không phải hàm vì b được gán cả 2 lẫn 3. Có thể bỏ cặp \((b,3)\), giữ \(\{(a,1),(b,2),(c,1)\}\). Khi đó mỗi đầu vào thuộc A có đúng một đầu ra.

**Bài 9.** Nếu \(5x_1-10=5x_2-10\) thì \(x_1=x_2\): đơn ánh. Với mọi y thực, chọn \(x=(y+10)/5\): toàn ánh. Vậy \(f^{-1}(y)=(y+10)/5\). Hai hợp thành đều cho lại đầu vào tương ứng.

**Bài 10.** Bước 1 chuyển chuỗi hợp lệ thành số nguyên; bước 2 kiểm tra số nguyên không âm; bước 3 nhân 15. Chuỗi “abc” và “3.5” không hợp lệ nếu yêu cầu biểu diễn số nguyên thập phân theo quy tắc đã xác định; “-2” phân tích được nhưng vi phạm miền nghiệp vụ. Thay lỗi thành 0 làm mất phân biệt giữa số lượng bằng 0 thật và dữ liệu lỗi. Nếu giá lấy từ API, cần có giá áp dụng hoặc phiên bản/trạng thái bảng giá tại thời điểm xác định.

**Bài 11.** Chi phí \(O(n+m\log m)\). Vì \(m\le n\), có chặn trên \(O(n\log n)\) khi n đủ lớn. Nếu m nhỏ hơn n nhiều, dạng biểu thức theo n và m phản ánh chi phí tốt hơn.

**Bài 12.** (1) Có: mỗi mã học viên được gán **một danh sách/tập kết quả** tại một trạng thái xác định. (2) Không luôn đúng, vì một học viên có thể tương ứng nhiều mã khóa học nếu không bổ sung quy tắc chọn. (3) Bổ sung thời điểm hoặc trạng thái dữ liệu vào đầu vào, ví dụ \(f(\text{student\_id},\text{snapshot})\).

## 20. Danh sách tự kiểm tra

Trước khi sử dụng hoặc hợp thành hàm, hãy hỏi:

- [ ] **Miền xác định** đã được nêu rõ chưa?
- [ ] **Tập đích** và **miền giá trị thực tế** có đang bị nhầm không?
- [ ] Với **mỗi đầu vào hợp lệ**, hàm có đúng một kết quả theo mô hình không?
- [ ] Các phép chia, căn, logarit và nhánh điều kiện có ràng buộc miền nào?
- [ ] Nếu giới hạn miền, miền giá trị có thay đổi không?
- [ ] Hợp thành có áp dụng **hàm trong trước, hàm ngoài sau** không?
- [ ] Đầu ra của mỗi bước có thuộc miền hợp lệ của bước tiếp theo không?
- [ ] Có giữ các điểm bị loại sau khi rút gọn công thức không?
- [ ] Có thực sự cần hàm ngược và đã kiểm tra **song ánh** chưa?
- [ ] Kiểu dữ liệu và miền nghiệp vụ có được kiểm tra riêng?
- [ ] Tác dụng phụ, dữ liệu thiếu, timeout hoặc trạng thái thay đổi có ảnh hưởng nghĩa của hàm?
- [ ] Độ phức tạp và bộ nhớ của toàn chuỗi có được ước lượng theo kích thước đầu vào và dữ liệu trung gian?

## 21. Tổng kết

**Hàm** là cách mô tả một quy tắc đưa mỗi đầu vào thuộc miền xác định tới đúng một đầu ra. **Miền xác định** cho biết đầu vào hợp lệ; **tập đích** là tập đầu ra được khai báo; **miền giá trị** là những kết quả thực sự có thể đạt. Ba khái niệm này giúp tránh nhầm lẫn khi giải toán, mô tả dữ liệu và viết đặc tả chương trình.

**Phép hợp thành** \(g\circ f\) thực hiện f trước rồi g; điều kiện cốt lõi là **đầu ra của f phải hợp lệ cho g**. Hợp thành có tính kết hợp nhưng nhìn chung không giao hoán, có thể thay đổi miền xác định khi đảo thứ tự và không tự xử lý ngoại lệ hay trạng thái hệ thống.

Trong khoa học máy tính, tư duy về hàm xuất hiện ở mọi cấp độ: từ một biểu thức số học, hàm có kiểu dữ liệu, pipeline xử lý, phép ánh xạ cấu trúc dữ liệu đến truy vấn cơ sở dữ liệu và tương tác mạng. Việc kiểm tra **hợp đồng đầu vào → biến đổi → đầu ra** giúp chương trình đúng hơn, dễ kiểm thử hơn và dễ lý giải hơn khi quy mô hệ thống tăng.

