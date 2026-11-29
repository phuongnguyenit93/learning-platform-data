# Phân biệt chân lý trong một mô hình với tính đúng phổ quát

Một câu như “mọi sinh viên đều đã qua môn” có thể đúng với dữ liệu của lớp A nhưng sai với dữ liệu của lớp B. Ngược lại, câu “nếu mọi sinh viên đều đã qua môn và An là sinh viên thì An đã qua môn” có cấu trúc lập luận bảo đảm kết luận trong mọi cách diễn giải phù hợp.

Logic vị từ phân biệt rõ hai mức độ đó:

- **Đúng trong một mô hình:** đúng đối với một miền đối tượng và một cách diễn giải cụ thể.
- **Đúng phổ quát về mặt logic:** đúng trong mọi mô hình của ngôn ngữ đang xét.

Phân biệt này giúp tránh nhầm lẫn giữa một lần kiểm thử thành công, một thuộc tính đúng trên dữ liệu hiện tại và một kết luận đã được bảo đảm bởi các giả thiết. Đây cũng là nền tảng để đọc đặc tả, tìm phản ví dụ và lập luận về tính đúng đắn của chương trình.

## 1. Công thức không tự mang một cách diễn giải duy nhất

Xét công thức:

$$
\varphi=\forall x\,(Student(x)\rightarrow Passed(x)).
$$

Ta thường đọc là “mọi sinh viên đều đã qua môn”. Nhưng bản thân chuỗi ký hiệu chưa cho biết:

- $x$ chạy trên những đối tượng nào;
- ai được coi là sinh viên;
- ai được coi là đã qua môn.

Để quyết định công thức đúng hay sai, cần cung cấp một **mô hình**, còn gọi là một cấu trúc diễn giải.

Một mô hình $\mathcal M$ của ngôn ngữ logic vị từ gồm:

| Thành phần | Vai trò |
|---|---|
| Miền $D$ | Tập đối tượng mà biến có thể nhận giá trị |
| Diễn giải hằng | Mỗi ký hiệu hằng được gán một phần tử của $D$ |
| Diễn giải vị từ một ngôi | Một tập con của $D$ |
| Diễn giải vị từ $n$ ngôi | Một quan hệ trên $D^n$ |
| Diễn giải hàm $n$ ngôi | Một hàm toàn phần từ $D^n$ đến $D$ |

Trong bài, ta dùng logic bậc nhất cổ điển với miền **không rỗng**. Nếu ngôn ngữ có dấu bằng, $=$ được hiểu là quan hệ đồng nhất thực sự giữa các phần tử của miền.

Ví dụ, với vị từ hai ngôi $Knows(x,y)$, diễn giải của nó là một tập các cặp có thứ tự. Công thức $Knows(a,b)$ đúng khi cặp đối tượng mà $a,b$ chỉ đến thuộc quan hệ đó. Quan hệ này không tự động đối xứng hay phản xạ chỉ vì ta đặt tên là “biết”. Những tính chất như vậy phải có trong mô hình hoặc được nêu thành giả thiết.

Tương tự, hai hằng có tên khác nhau không mặc nhiên chỉ hai đối tượng khác nhau. Nếu cần $a$ và $b$ phân biệt, ta phải biết mô hình gán chúng khác nhau hoặc có giả thiết $a\ne b$.

## 2. Cùng một công thức, hai mô hình khác nhau

### 2.1. Mô hình thứ nhất

Cho:

$$
D=\{An,Bình,Chi\},
$$

$$
Student^{\mathcal M_1}=\{An,Bình\},
$$

$$
Passed^{\mathcal M_1}=\{An,Bình,Chi\}.
$$

Ký hiệu $Student^{\mathcal M_1}$ là tập được mô hình $\mathcal M_1$ dùng để diễn giải vị từ $Student$.

Kiểm tra từng đối tượng:

| Đối tượng | $Student(x)$ | $Passed(x)$ | $Student(x)\rightarrow Passed(x)$ |
|---|:---:|:---:|:---:|
| An | Đúng | Đúng | Đúng |
| Bình | Đúng | Đúng | Đúng |
| Chi | Sai | Đúng | Đúng |

Mọi phần tử của miền đều làm thân công thức đúng. Vì vậy:

$$
\mathcal M_1\models\varphi.
$$

Ta đọc là “$\varphi$ đúng trong $\mathcal M_1$” hoặc “$\mathcal M_1$ là một mô hình của $\varphi$”.

### 2.2. Mô hình thứ hai

Giữ nguyên miền và tập sinh viên, nhưng thay tập đã qua môn:

$$
Student^{\mathcal M_2}=\{An,Bình\},
\qquad
Passed^{\mathcal M_2}=\{An\}.
$$

Bình là sinh viên nhưng chưa qua môn. Do đó, khi $x=Bình$:

$$
Student(x)\rightarrow Passed(x)
$$

sai. Chỉ một trường hợp như vậy cũng đủ làm lượng từ phổ quát sai:

$$
\mathcal M_2\not\models\varphi.
$$

Công thức $\varphi$ đúng trong một mô hình và sai trong mô hình khác. Vì thế nó không phải một chân lý logic đúng trong mọi mô hình.

### 2.3. Trường hợp không có sinh viên

Nếu:

$$
Student^{\mathcal M_3}=\varnothing,
$$

thì $\forall x(Student(x)\rightarrow Passed(x))$ đúng, bất kể tập $Passed^{\mathcal M_3}$ là gì. Không có phần tử nào làm tiền đề $Student(x)$ đúng và kết luận sai.

Điều đó không có nghĩa là đã có người qua môn. Công thức không khẳng định tồn tại sinh viên. Nếu cần cả sự tồn tại, phải viết thêm:

$$
\exists x\,Student(x).
$$

Một phát biểu đúng trong mô hình có thể đúng vì điều kiện áp dụng của nó chưa xuất hiện. Khi mô hình hóa yêu cầu phần mềm, đây là lý do phải kiểm tra cả điều kiện tồn tại và điều kiện phổ quát.

## 3. Công thức đóng và phép gán cho biến tự do

### 3.1. Mệnh đề đóng

Công thức $\varphi$ ở trên không có biến tự do: biến $x$ nằm trong phạm vi của $\forall x$. Một công thức không có biến tự do được gọi là **câu** hoặc **công thức đóng**.

Đối với một công thức đóng, mô hình đã đủ để xác định giá trị chân lý:

$$
\mathcal M\models\varphi
\quad\text{hoặc}\quad
\mathcal M\not\models\varphi.
$$

### 3.2. Công thức có biến tự do

Xét:

$$
\psi(x)=Student(x)\land Passed(x).
$$

Trong $\mathcal M_1$, công thức đúng khi $x=An$, nhưng sai khi $x=Chi$ vì Chi không là sinh viên theo diễn giải đã chọn.

Ta cần một **phép gán biến** $s$, gán mỗi biến một phần tử của miền. Viết:

$$
\mathcal M,s\models\psi(x).
$$

Nếu $s(x)=An$ thì phát biểu này đúng. Nếu $s(x)=Chi$ thì sai.

Mô hình và phép gán có vai trò khác nhau:

- Mô hình xác định miền và ý nghĩa của các ký hiệu như $Student$, $Passed$, hằng và hàm.
- Phép gán xác định giá trị hiện tại của các biến.

Đổi giá trị của $x$ không làm thay đổi tập sinh viên trong mô hình.

### 3.3. Lượng từ thay đổi phép gán như thế nào?

Ký hiệu $s[x\mapsto d]$ là phép gán giống $s$ ở mọi biến, ngoại trừ $x$ được gán giá trị $d$.

Ngữ nghĩa của lượng từ là:

$$
\mathcal M,s\models\forall x\,\theta
\quad\Longleftrightarrow\quad
\text{với mọi }d\in D,
\ \mathcal M,s[x\mapsto d]\models\theta,
$$

và:

$$
\mathcal M,s\models\exists x\,\theta
\quad\Longleftrightarrow\quad
\text{có }d\in D\text{ sao cho }
\mathcal M,s[x\mapsto d]\models\theta.
$$

Với công thức đóng, kết quả không phụ thuộc phép gán ban đầu, nên thường bỏ $s$ khỏi ký hiệu.

Trong bài này, ta dùng $\mathcal M\models\theta$ trực tiếp cho công thức đóng. Với công thức có biến tự do, ta nêu rõ phép gán hoặc đóng công thức bằng lượng từ để tránh nhập nhằng.

## 4. Tính đúng phổ quát về mặt logic

Một công thức đóng $\theta$ là **đúng phổ quát**, hay **hằng đúng về mặt logic**, nếu:

$$
\models\theta,
$$

nghĩa là:

$$
\text{với mọi mô hình }\mathcal M
\text{ của cùng ngôn ngữ, }
\mathcal M\models\theta.
$$

Với công thức có biến tự do, tính đúng phổ quát yêu cầu công thức đúng trong mọi mô hình và dưới mọi phép gán biến.

### 4.1. Ví dụ về một chân lý logic

Xét:

$$
\theta=
\left[
\forall x\,(P(x)\rightarrow Q(x))
\land\forall x\,P(x)
\right]
\rightarrow
\forall x\,Q(x).
$$

Để thấy $\models\theta$, lấy một mô hình tùy ý:

- Nếu tiền đề của kéo theo sai, toàn bộ kéo theo đúng.
- Nếu tiền đề đúng, mọi phần tử thỏa $P$, và mọi phần tử thỏa $P$ đều thỏa $Q$.
- Vì vậy mọi phần tử thỏa $Q$, tức kết luận đúng.

Lập luận không dựa vào miền gồm người, số, máy chủ hay bản ghi dữ liệu. Nó chỉ dựa vào ngữ nghĩa của lượng từ và phép kéo theo.

### 4.2. Đúng với mọi phần tử chưa chắc đúng trong mọi mô hình

Đây là hai phát biểu ở hai cấp độ khác nhau:

$$
\mathcal M\models\forall x\,P(x)
$$

nói rằng mọi phần tử của **miền trong một mô hình cố định** đều thuộc diễn giải của $P$.

Trong khi đó:

$$
\models\forall x\,P(x)
$$

đòi hỏi điều trên đúng với mọi mô hình, kể cả mô hình diễn giải $P$ là tập rỗng. Với miền không rỗng, mô hình có $P^{\mathcal M}=\varnothing$ làm công thức sai. Vì vậy $\forall xP(x)$ không phải chân lý logic.

Lượng từ $\forall x$ chạy trên các phần tử của miền. Nó không phải lượng từ chạy trên mọi cách diễn giải của vị từ.

## 5. Phản mô hình bác bỏ tính đúng phổ quát

Muốn bác bỏ khẳng định $\models\theta$, chỉ cần chỉ ra **một phản mô hình**:

$$
\mathcal M\not\models\theta.
$$

Phản mô hình phải mô tả đủ miền và cách diễn giải các ký hiệu có liên quan. Chỉ nói “công thức có thể sai” chưa phải một phản ví dụ hoàn chỉnh.

### 5.1. Ví dụ: đổi thứ tự lượng từ

Xét công thức:

$$
\eta=
\left(\forall x\exists y\,R(x,y)\right)
\rightarrow
\left(\exists y\forall x\,R(x,y)\right).
$$

Công thức có vẻ hợp lý nếu chỉ đọc lướt: mỗi đối tượng liên hệ với một đối tượng nào đó, nên có một đối tượng liên hệ với tất cả. Nhưng đối tượng được chọn ở vế trái có thể phụ thuộc vào $x$.

Xây dựng mô hình:

$$
D=\{0,1\},
\qquad
R^{\mathcal M}=\{(0,0),(1,1)\}.
$$

Khi đó:

- Với $x=0$, chọn $y=0$; với $x=1$, chọn $y=1$. Vì vậy $\forall x\exists yR(x,y)$ đúng.
- Nếu chọn $y=0$, thì $R(1,0)$ sai.
- Nếu chọn $y=1$, thì $R(0,1)$ sai.
- Không có $y$ nào dùng chung cho mọi $x$, nên $\exists y\forall xR(x,y)$ sai.

Tiền đề đúng và kết luận sai, nên $\eta$ sai trong mô hình này. Do đó:

$$
\not\models\eta.
$$

### 5.2. Quy trình tìm phản mô hình

Với một công thức kéo theo $A\rightarrow B$, hãy tìm mô hình làm $A$ đúng và $B$ sai.

Với một lượng từ phổ quát $\forall x\,A(x)$, hãy tìm một đối tượng làm $A$ sai.

Với một lượng từ tồn tại $\exists x\,A(x)$, để nó sai phải bảo đảm mọi đối tượng trong miền đều không thỏa $A$.

Mô hình một phần tử thường dễ thử đầu tiên, nhưng có thể che khuất sự khác biệt giữa các đối tượng. Phản mô hình đổi thứ tự lượng từ ở trên cần ít nhất hai phần tử vì trong miền một phần tử, một nhân chứng riêng cũng chính là nhân chứng chung.

## 6. Khả thỏa, không thỏa được và đúng phổ quát

Ba khái niệm liên quan nhưng không đồng nghĩa:

| Khái niệm | Điều kiện | Ví dụ trong logic cổ điển |
|---|---|---|
| Khả thỏa | Đúng trong ít nhất một mô hình | $\forall x\,P(x)$ |
| Đúng phổ quát | Đúng trong mọi mô hình | $\forall x\,(P(x)\lor\neg P(x))$ |
| Không thỏa được | Sai trong mọi mô hình | $\exists x\,(P(x)\land\neg P(x))$ |

Một công thức đúng phổ quát cũng khả thỏa, nhưng một công thức khả thỏa chưa chắc đúng phổ quát.

Công thức $\forall xP(x)$ minh họa trường hợp **khả thỏa nhưng không đúng phổ quát**:

- Có mô hình với $P^{\mathcal M}=D$, làm nó đúng.
- Có mô hình với $P^{\mathcal N}=\varnothing$, làm nó sai, vì miền không rỗng.

### 6.1. Quan hệ với phép phủ định

Một công thức đóng $\theta$ đúng phổ quát khi và chỉ khi phủ định của nó không thỏa được:

$$
\models\theta
\quad\Longleftrightarrow\quad
\neg\theta\text{ không thỏa được}.
$$

Lý do: mô hình làm $\neg\theta$ đúng chính là phản mô hình làm $\theta$ sai.

Tương tự:

$$
\theta\text{ không thỏa được}
\quad\Longleftrightarrow\quad
\models\neg\theta.
$$

Đây là cơ sở của cách chứng minh bằng phản chứng: giả sử phủ định của kết luận và cho thấy không thể có mô hình nào thỏa giả sử đó cùng các giả thiết đang dùng.

## 7. Đúng dưới giả thiết: hệ quả logic

Trong khoa học máy tính, ta hiếm khi yêu cầu một thuộc tính nghiệp vụ đúng trong mọi mô hình không có ràng buộc. Thường ta có tập giả thiết $T$ và muốn biết kết luận nào được chúng bảo đảm.

Ký hiệu:

$$
T\models\theta
$$

có nghĩa: **mọi mô hình thỏa tất cả các công thức trong $T$ đều thỏa $\theta$**.

Đây là hệ quả logic từ $T$.

### 7.1. Ví dụ về chuỗi điều kiện

Cho tập giả thiết:

$$
T=\left\{
\forall x\,(Student(x)\rightarrow Enrolled(x)),
\quad
\forall x\,(Enrolled(x)\rightarrow Allowed(x))
\right\}.
$$

Ta có:

$$
T\models\forall x\,(Student(x)\rightarrow Allowed(x)).
$$

Trong bất kỳ mô hình nào thỏa $T$, một đối tượng là sinh viên thì được ghi danh, và đã ghi danh thì được phép truy cập. Do đó sinh viên được phép truy cập.

Kết luận này không phải chân lý logic nếu đứng một mình. Có thể xây dựng mô hình có một sinh viên không được phép truy cập; nhưng mô hình như vậy không thỏa toàn bộ $T$.

Vì vậy phải phân biệt:

$$
\models\theta
\qquad\text{và}\qquad
T\models\theta.
$$

Trường hợp thứ nhất không cần giả thiết riêng. Trường hợp thứ hai chỉ xét các mô hình đáp ứng giả thiết.

### 7.2. Đảo chiều không được bảo đảm

Từ $T$ trên, không thể kết luận:

$$
\forall x\,(Allowed(x)\rightarrow Student(x)).
$$

Phản mô hình cho suy luận này:

$$
D=\{a\},
\quad Student^{\mathcal M}=\varnothing,
\quad Enrolled^{\mathcal M}=\varnothing,
\quad Allowed^{\mathcal M}=\{a\}.
$$

Hai giả thiết trong $T$ đều đúng, nhưng $a$ được phép truy cập mà không phải sinh viên. Như vậy:

$$
T\not\models\forall x\,(Allowed(x)\rightarrow Student(x)).
$$

Muốn bác bỏ một hệ quả logic, phản mô hình phải **thỏa các giả thiết** đồng thời **làm kết luận sai**. Một mô hình làm cả giả thiết lẫn kết luận sai không đủ để bác bỏ quan hệ hệ quả.

### 7.3. Hai phép chuyển đổi hữu ích

Nếu $T$ hữu hạn, chẳng hạn $T=\{\alpha_1,\ldots,\alpha_n\}$, thì:

$$
T\models\theta
\quad\Longleftrightarrow\quad
\models
\left((\alpha_1\land\cdots\land\alpha_n)\rightarrow\theta\right).
$$

Với một tập công thức đóng $T$ bất kỳ:

$$
T\models\theta
\quad\Longleftrightarrow\quad
T\cup\{\neg\theta\}\text{ không có mô hình}.
$$

Nếu bản thân $T$ đã không có mô hình, thì theo định nghĩa ngữ nghĩa, $T\models\theta$ với mọi $\theta$: không tồn tại mô hình nào thỏa giả thiết để làm phản ví dụ. Vì vậy khi dùng hệ quả logic để đánh giá đặc tả, tính khả thỏa của tập giả thiết là một vấn đề cần xác định riêng.

## 8. Đúng trong mô hình số học chuẩn không đồng nghĩa chân lý logic

Xét câu quen thuộc:

$$
\forall x\;(x+0=x).
$$

Câu này đúng trong mô hình số nguyên chuẩn, nơi:

- miền là $\mathbb Z$;
- $0$ được diễn giải là số không;
- $+$ được diễn giải là phép cộng số nguyên.

Nhưng nếu xem $0$ là một ký hiệu hằng và $+$ là một ký hiệu hàm hai ngôi chưa có tiên đề, công thức không đúng trong mọi cấu trúc.

Một phản mô hình:

$$
D=\{a,b\},\qquad a\ne b,
$$

$$
0^{\mathcal M}=a,
$$

và hàm $+^{\mathcal M}$ luôn trả về $b$, với mọi cặp đầu vào.

Khi $x=a$:

$$
a+^{\mathcal M}0^{\mathcal M}=b\ne a.
$$

Vì vậy $\forall x(x+0=x)$ sai trong cấu trúc này.

Không có mâu thuẫn: cấu trúc đó không được yêu cầu là số học chuẩn. Muốn loại trừ những cách diễn giải như vậy, ta phải xác định mô hình dự định hoặc thêm các tiên đề cần thiết.

Điểm phân biệt là:

| Phát biểu | Phạm vi đang xét |
|---|---|
| Công thức đúng trên số nguyên chuẩn | Một cấu trúc số học cụ thể |
| Công thức là hệ quả của các tiên đề đã chọn | Mọi cấu trúc thỏa các tiên đề ấy |
| Công thức đúng phổ quát về mặt logic | Mọi cấu trúc của cùng ngôn ngữ |

Trong đặc tả chương trình, lựa chọn mô hình số học cũng ảnh hưởng kết luận. Số nguyên toán học không bị chặn và kiểu số nguyên có miền giá trị hữu hạn có thể có quy tắc phép toán khác nhau. Một lập luận đúng trong mô hình này cần được đối chiếu với mô hình mà chương trình thật sự sử dụng.

## 9. Kiểm tra mô hình hữu hạn và giới hạn của ví dụ

Nếu một mô hình đã cố định và hữu hạn, ta có thể kiểm tra các lượng từ bằng cách duyệt miền:

```text
checkForAll(D, condition):
    for element in D:
        if condition(element) is false:
            return false
    return true

checkExists(D, condition):
    for element in D:
        if condition(element) is true:
            return true
    return false
```

Đây là cách đánh giá trong **một mô hình**. Các vị từ, hàm và hằng vẫn phải được diễn giải cụ thể.

Nếu muốn kiểm tra tính đúng phổ quát, việc thay các đối tượng trong một miền cố định là chưa đủ: còn phải xét những miền và cách diễn giải khác.

### 9.1. Nhiều ví dụ đúng không thay cho lập luận phổ quát

Kiểm tra một công thức trên mười trạng thái dữ liệu chỉ xác lập kết quả của mười trạng thái đó. Một trạng thái thứ mười một có thể là phản mô hình.

Ngay cả kiểm tra mọi cách diễn giải trên miền có một hoặc hai phần tử cũng chỉ cho kết luận trong giới hạn kích thước ấy. Nếu không có một định lý riêng bảo đảm giới hạn đó là đủ, không thể suy ra tính đúng phổ quát trên mọi miền.

### 9.2. Có công thức đúng trong mọi mô hình hữu hạn nhưng sai trong mô hình vô hạn

Cho $f$ là ký hiệu hàm một ngôi. Xét:

$$
\chi=
\left[
\forall x\forall y\,(f(x)=f(y)\rightarrow x=y)
\right]
\rightarrow
\left[
\forall y\exists x\,f(x)=y
\right].
$$

Tiền đề nói $f$ đơn ánh; kết luận nói $f$ toàn ánh trên chính miền của nó.

Trên một miền hữu hạn $D$, mọi hàm toàn phần $f:D\to D$ đơn ánh đều toàn ánh: nếu $D$ có $n$ phần tử, tính đơn ánh tạo ra $n$ ảnh phân biệt, nên các ảnh đã phủ hết $D$. Nếu $f$ không đơn ánh thì tiền đề sai và kéo theo vẫn đúng. Vì vậy $\chi$ đúng trong mọi mô hình hữu hạn.

Nhưng xét:

$$
D=\mathbb N=\{0,1,2,\ldots\},
\qquad f(n)=n+1.
$$

Hàm này đơn ánh, nhưng không có $x\in\mathbb N$ nào thỏa $f(x)=0$. Nó không toàn ánh. Do đó $\chi$ sai trong mô hình vô hạn này.

Ví dụ cho thấy “đúng trong mọi mô hình hữu hạn” và “đúng trong mọi mô hình” là hai yêu cầu khác nhau. Nếu bài toán chỉ quan tâm trạng thái hữu hạn, phạm vi đó phải được phát biểu rõ ràng.

## 10. Hệ quả ngữ nghĩa và khả năng chứng minh

Ký hiệu $\models$ nói về mô hình và giá trị chân lý. Ký hiệu $\vdash$ thường nói về việc suy ra công thức bằng một hệ quy tắc chứng minh:

$$
T\models\theta
\qquad\text{và}\qquad
T\vdash\theta.
$$

- $T\models\theta$: không có mô hình nào thỏa $T$ mà làm $\theta$ sai.
- $T\vdash\theta$: có một chứng minh hình thức của $\theta$ từ $T$ trong hệ suy diễn đang dùng.

Một hệ suy diễn **đúng đắn** bảo đảm:

$$
T\vdash\theta\quad\Longrightarrow\quad T\models\theta.
$$

Nghĩa là các quy tắc chứng minh không tạo ra một kết luận sai trong mô hình thỏa giả thiết.

Với các hệ suy diễn chuẩn đúng đắn và đầy đủ cho logic bậc nhất cổ điển, chiều ngược lại cũng được bảo đảm về mặt lý thuyết. Tuy nhiên, chưa tìm được chứng minh trong một khoảng thời gian hoặc một phạm vi tìm kiếm không đồng nghĩa đã tìm được phản mô hình.

Khi báo cáo một kết quả, cần phân biệt bằng chứng đã có:

- Đã đánh giá đúng trong một mô hình cụ thể.
- Đã tìm được một mô hình thỏa công thức.
- Đã tìm được phản mô hình cho một khẳng định phổ quát.
- Đã chứng minh kết luận từ các giả thiết bằng một lập luận hợp lệ.

Bốn loại kết quả này trả lời những câu hỏi khác nhau.

## 11. Ứng dụng vào yêu cầu và tính đúng đắn của chương trình

Giả sử hệ thống có yêu cầu:

> Mọi người dùng đang hoạt động đều có email đã xác minh.

Đặt:

$$
I=\forall u\,(Active(u)\rightarrow VerifiedEmail(u)).
$$

### 11.1. Kiểm tra trạng thái hiện tại

Dữ liệu hiện tại xác định một mô hình $\mathcal M_{now}$. Kiểm tra:

$$
\mathcal M_{now}\models I
$$

chỉ cho biết dữ liệu hiện tại đáp ứng yêu cầu.

Nếu mọi người dùng đều chưa hoạt động, công thức vẫn đúng. Điều này không cho biết thao tác kích hoạt tài khoản có duy trì yêu cầu hay không.

### 11.2. Bảo đảm qua các thao tác

Muốn xem $I$ là bất biến của hệ thống, cần lập luận rằng:

1. Mọi trạng thái khởi tạo được phép đều thỏa $I$.
2. Mỗi thao tác được phép biến một trạng thái thỏa $I$ thành trạng thái tiếp theo vẫn thỏa $I$.

Ví dụ, thao tác kích hoạt chỉ được thực hiện khi email đã xác minh; thao tác thu hồi xác minh phải đồng thời điều chỉnh trạng thái hoạt động hoặc bị ngăn theo quy tắc của hệ thống.

Kết luận khi đó áp dụng cho các trạng thái đạt được theo mô hình chuyển trạng thái đã chọn. Nó không khẳng định $I$ là một chân lý logic trên mọi cấu trúc tùy ý: ta vẫn có thể mô tả một cấu trúc có người hoạt động mà email chưa xác minh.

### 11.3. Phát hiện thiếu giả thiết

Nếu một người lập luận “hệ thống luôn thỏa $I$” chỉ vì tất cả ví dụ hiện tại đều thỏa $I$, hãy xét một thao tác mới tạo người dùng hoạt động mà không kiểm tra email.

Trạng thái sau thao tác là một ứng viên phản ví dụ. Nếu thao tác ấy được phép bởi đặc tả hiện có, giả thiết chưa đủ để bảo đảm kết luận. Nếu đặc tả cấm thao tác ấy, nó không phải phản ví dụ hợp lệ đối với hệ thống đã được ràng buộc.

Tư duy mô hình giúp đặt đúng câu hỏi: phản ví dụ có nằm trong phạm vi các trạng thái và thao tác được giả thiết cho phép hay không?

## 12. Bài tập tự kiểm tra

### Bài 1: Đúng trong mô hình nào?

Cho:

$$
D=\{a,b\},\quad P^{\mathcal M}=\{a\},\quad Q^{\mathcal M}=\{a,b\}.
$$

Đánh giá:

1. $\forall x(P(x)\rightarrow Q(x))$.
2. $\forall x(Q(x)\rightarrow P(x))$.
3. $\exists x(Q(x)\land\neg P(x))$.

**Đáp án:** lần lượt là đúng, sai, đúng. Phần tử $b$ vừa bác bỏ công thức thứ hai vừa làm nhân chứng cho công thức thứ ba.

### Bài 2: Một mô hình đủ để kết luận điều gì?

Bạn tìm được mô hình làm $\forall xP(x)$ đúng. Có thể kết luận công thức đúng phổ quát không?

**Đáp án:** không. Bạn mới xác lập tính khả thỏa. Một mô hình miền không rỗng với $P$ rỗng làm công thức sai.

### Bài 3: Tồn tại từ lượng từ phổ quát

Trong quy ước miền không rỗng của bài, công thức sau có đúng phổ quát không?

$$
\left(\forall x\,P(x)\right)\rightarrow\exists x\,P(x).
$$

**Đáp án:** có. Nếu tiền đề đúng, chọn một phần tử bất kỳ của miền không rỗng; phần tử đó thỏa $P$. Nếu cho phép miền rỗng, tiền đề có thể đúng trong khi kết luận sai. Vì vậy quy ước về miền là một phần của ngữ nghĩa, không phải chi tiết có thể bỏ qua.

### Bài 4: Bác bỏ một hệ quả

Cho:

$$
T=\{\forall x(P(x)\rightarrow Q(x))\}.
$$

Có phải $T\models\forall x(Q(x)\rightarrow P(x))$ không?

**Đáp án:** không. Chọn miền $\{a\}$, $P$ rỗng và $Q=\{a\}$. Mô hình này thỏa $T$ nhưng làm kết luận sai.

### Bài 5: Phân biệt miền của lượng từ với miền của mô hình

Câu “$\forall xP(x)$ đúng vì đã thử mọi phần tử của $D$” chứng minh mức độ nào?

**Đáp án:** nếu thật sự đã kiểm tra mọi phần tử trong một mô hình cố định, ta có $\mathcal M\models\forall xP(x)$. Điều đó chưa chứng minh $\models\forall xP(x)$, vì chưa xét mọi mô hình và mọi diễn giải của $P$.

## 13. Cách phát biểu kết luận chính xác

Khi gặp một kết luận logic, hãy xác định rõ phạm vi:

1. **Ngôn ngữ:** có những hằng, hàm và vị từ nào?
2. **Mô hình:** miền và diễn giải của từng ký hiệu là gì?
3. **Biến tự do:** đã có phép gán hay đã được đóng bằng lượng từ?
4. **Giả thiết:** chỉ xét một mô hình, mọi mô hình của $T$, hay mọi mô hình của ngôn ngữ?
5. **Bằng chứng:** có mô hình thỏa, phản mô hình hay chứng minh tổng quát?

Các cách viết tương ứng là:

| Cần nói | Ký hiệu |
|---|---|
| Công thức đúng trong mô hình cụ thể | $\mathcal M\models\theta$ |
| Công thức đúng dưới phép gán cụ thể | $\mathcal M,s\models\theta$ |
| Công thức là hệ quả của tập giả thiết | $T\models\theta$ |
| Công thức đúng phổ quát về mặt logic | $\models\theta$ |

Một mô hình thỏa công thức chứng minh rằng công thức có thể đúng. Một phản mô hình chứng minh rằng nó không đúng trong mọi mô hình. Để bảo đảm kết luận cho mọi trường hợp được phép, cần lập luận trên toàn bộ lớp mô hình mà giả thiết xác định.