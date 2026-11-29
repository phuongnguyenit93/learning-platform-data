# Chứng minh tương đương theo hai chiều

Phát biểu “$P$ đúng khi và chỉ khi $Q$ đúng” yêu cầu nhiều hơn một kéo theo thông thường. Ta phải bảo đảm rằng $P$ dẫn đến $Q$, đồng thời $Q$ cũng dẫn đến $P$.

Ví dụ, muốn chứng minh “một số nguyên chẵn khi và chỉ khi bình phương của nó chẵn”, chỉ chứng minh số chẵn có bình phương chẵn là chưa đủ. Còn phải loại trừ khả năng một số không chẵn lại có bình phương chẵn.

Trong khoa học máy tính, cấu trúc hai chiều xuất hiện khi chứng minh một truy vấn chọn đúng các bản ghi cần tìm, một thuật toán nhận diện chính xác một tính chất hoặc hai cách biểu diễn mô tả cùng một tập đối tượng.

## 1. Ý nghĩa của mệnh đề tương đương

Mệnh đề tương đương được ký hiệu:

$$
P\leftrightarrow Q,
$$

đọc là “$P$ khi và chỉ khi $Q$”. Theo định nghĩa:

$$
P\leftrightarrow Q
\equiv
(P\rightarrow Q)\land(Q\rightarrow P).
$$

Bảng chân lý:

| $P$ | $Q$ | $P\rightarrow Q$ | $Q\rightarrow P$ | $P\leftrightarrow Q$ |
|:---:|:---:|:---:|:---:|:---:|
| Đúng | Đúng | Đúng | Đúng | Đúng |
| Đúng | Sai | Sai | Đúng | Sai |
| Sai | Đúng | Đúng | Sai | Sai |
| Sai | Sai | Đúng | Đúng | Đúng |

Tương đương nghĩa là hai vế có cùng giá trị chân lý. Nó không khẳng định cả hai đều đúng: khi cả hai cùng sai, mệnh đề tương đương vẫn đúng.

Để bác bỏ $P\leftrightarrow Q$, chỉ cần tìm một trường hợp mà một vế đúng và vế kia sai.

## 2. Điều kiện cần và điều kiện đủ

Với:

$$
P\rightarrow Q,
$$

ta nói:

- $P$ là điều kiện **đủ** để có $Q$.
- $Q$ là điều kiện **cần** để có $P$.

Khi có cả hai chiều, $Q$ là điều kiện cần và đủ cho $P$, và $P$ cũng là điều kiện cần và đủ cho $Q$.

Ví dụ, với $n\in\mathbb Z$:

$$
4\mid n\rightarrow 2\mid n.
$$

Chia hết cho 4 là điều kiện đủ để chia hết cho 2. Chia hết cho 2 là điều kiện cần để chia hết cho 4.

Nhưng đây chưa phải điều kiện cần và đủ: $n=2$ chia hết cho 2 mà không chia hết cho 4. Vì thế:

$$
4\mid n\leftrightarrow 2\mid n
$$

không đúng với mọi số nguyên $n$.

Có thể đọc các cách diễn đạt như sau:

| Cách nói | Công thức |
|---|---|
| Nếu $P$ thì $Q$ | $P\rightarrow Q$ |
| $P$ chỉ khi $Q$ | $P\rightarrow Q$ |
| $P$ nếu $Q$ | $Q\rightarrow P$ |
| $P$ khi và chỉ khi $Q$ | $P\leftrightarrow Q$ |

Khi đề bài dùng “cần và đủ”, “tương đương”, “chính xác khi” hoặc “khi và chỉ khi”, hãy chủ động tách hai nghĩa vụ chứng minh.

## 3. Cấu trúc một chứng minh theo hai chiều

Cần chứng minh:

$$
\forall x\in D\;(P(x)\leftrightarrow Q(x)).
$$

Giữ cùng miền $D$ và các giả thiết chung, thực hiện:

### Chiều thứ nhất: P kéo theo Q

Lấy $x\in D$ tùy ý. Giả sử $P(x)$ đúng. Dùng định nghĩa, giả thiết và những kết quả đã biết để suy ra $Q(x)$.

### Chiều thứ hai: Q kéo theo P

Lấy $x\in D$ tùy ý. Giả sử $Q(x)$ đúng. Chứng minh $P(x)$.

Hai chiều có thể dùng phương pháp khác nhau. Một chiều có thể chứng minh trực tiếp, chiều còn lại có thể dùng phản đảo, phản chứng hoặc phân chia trường hợp.

### Kết luận

Vì đã có cả $P(x)\rightarrow Q(x)$ và $Q(x)\rightarrow P(x)$ cho mọi $x\in D$, suy ra:

$$
\forall x\in D\;(P(x)\leftrightarrow Q(x)).
$$

Mẫu trình bày ngắn:

> **Chiều thuận:** giả sử $P$. Khi đó …, suy ra $Q$.
>
> **Chiều đảo:** giả sử $Q$. Khi đó …, suy ra $P$.
>
> Vậy $P$ khi và chỉ khi $Q$.

Tên “thuận” và “đảo” phụ thuộc cách đặt hai vế. Cần ghi rõ đang chứng minh chiều nào, thay vì chỉ dựa vào tên gọi.

## 4. Ví dụ: số nguyên chẵn và bình phương chẵn

Cần chứng minh:

$$
\forall n\in\mathbb Z\;
(n\text{ chẵn}\leftrightarrow n^2\text{ chẵn}).
$$

### 4.1. Chiều thuận

Giả sử $n$ chẵn. Theo định nghĩa, tồn tại $k\in\mathbb Z$ sao cho:

$$
n=2k.
$$

Khi đó:

$$
n^2=4k^2=2(2k^2).
$$

Vì $2k^2$ là số nguyên, $n^2$ có dạng hai lần một số nguyên. Vậy $n^2$ chẵn.

Ta đã có:

$$
n\text{ chẵn}\rightarrow n^2\text{ chẵn}.
$$

### 4.2. Chiều đảo

Cần chứng minh:

$$
n^2\text{ chẵn}\rightarrow n\text{ chẵn}.
$$

Ta chứng minh chiều này bằng phản đảo. Nếu $n$ không chẵn, thì trên miền số nguyên, $n$ lẻ. Khi đó tồn tại $k\in\mathbb Z$ sao cho:

$$
n=2k+1.
$$

Suy ra:

$$
n^2=4k^2+4k+1=2(2k^2+2k)+1,
$$

nên $n^2$ lẻ. Vậy:

$$
n\text{ lẻ}\rightarrow n^2\text{ lẻ}.
$$

Theo tương đương phản đảo, nếu $n^2$ chẵn thì $n$ chẵn.

### 4.3. Kết luận

Cả hai chiều đã được chứng minh, nên:

$$
n\text{ chẵn}\leftrightarrow n^2\text{ chẵn}.
$$

Lưu ý hai chiều sử dụng thông tin khởi đầu khác nhau. Không thể lấy giả thiết “$n$ chẵn” của chiều thuận để làm giả thiết cho chiều đảo: đó chính là điều cần chứng minh trong chiều đảo.

## 5. Ví dụ: mô tả đầy đủ nghiệm của một phương trình

Với $x\in\mathbb R$, chứng minh:

$$
x^2=9
\quad\leftrightarrow\quad
(x=3\lor x=-3).
$$

### 5.1. Từ phương trình đến danh sách nghiệm

Giả sử $x^2=9$. Khi đó:

$$
x^2-9=0,
$$

nên:

$$
(x-3)(x+3)=0.
$$

Trên số thực, tích bằng 0 thì ít nhất một thừa số bằng 0. Suy ra:

$$
x-3=0\lor x+3=0,
$$

hay $x=3\lor x=-3$.

Chiều này bảo đảm danh sách không bỏ sót nghiệm: mọi nghiệm đều nằm trong danh sách.

### 5.2. Từ danh sách đến phương trình

Giả sử $x=3\lor x=-3$.

- Nếu $x=3$ thì $x^2=9$.
- Nếu $x=-3$ thì $x^2=(-3)^2=9$.

Vậy trong mọi trường hợp, $x^2=9$.

Chiều này bảo đảm danh sách không chứa nghiệm sai: mọi giá trị được liệt kê đều thật sự là nghiệm.

### 5.3. Một chiều đúng chưa đủ

Mệnh đề:

$$
x=3\rightarrow x^2=9
$$

đúng, nhưng:

$$
x^2=9\rightarrow x=3
$$

sai tại $x=-3$.

Vì vậy “3 là một nghiệm” và “nghiệm duy nhất là 3” là hai kết luận khác nhau. Chứng minh hai chiều buộc ta kiểm tra tính đầy đủ của cách mô tả tập nghiệm.

## 6. Chứng minh bằng chuỗi biến đổi tương đương

Không phải lúc nào cũng cần viết thành hai phần tách biệt. Nếu mỗi bước đều đi được theo cả hai chiều, có thể dùng chuỗi:

$$
P\leftrightarrow R_1
\leftrightarrow R_2
\leftrightarrow\cdots
\leftrightarrow Q.
$$

Tính bắc cầu của tương đương cho $P\leftrightarrow Q$.

Điều kiện quyết định là **mọi bước đều phải thuận nghịch trong miền đang xét**. Một bước chỉ có kéo theo không được tự đổi ký hiệu thành tương đương.

### 6.1. Ví dụ có căn bậc hai

Xét phương trình trên miền:

$$
D=[-2,+\infty),
$$

để $\sqrt{x+2}$ có nghĩa trên số thực. Ta có:

$$
\begin{aligned}
\sqrt{x+2}=x
&\leftrightarrow
\bigl(x\ge 0\land x+2=x^2\bigr)\\
&\leftrightarrow
\bigl(x\ge 0\land (x-2)(x+1)=0\bigr)\\
&\leftrightarrow
\bigl(x\ge 0\land(x=2\lor x=-1)\bigr)\\
&\leftrightarrow x=2.
\end{aligned}
$$

Ở bước đầu:

- Chiều thuận: căn bậc hai không âm nên $x\ge0$; bình phương hai vế cho $x+2=x^2$.
- Chiều đảo: nếu $x\ge0$ và $x+2=x^2$, thì $\sqrt{x+2}=\sqrt{x^2}=|x|=x$.

Điều kiện $x\ge0$ giữ cho phép bình phương có thể đảo ngược trong lập luận này. Nếu bỏ nó, phương trình sau bình phương còn có $x=-1$, nhưng giá trị đó không thỏa phương trình ban đầu.

### 6.2. Những phép biến đổi cần điều kiện

| Phép biến đổi | Điều cần kiểm tra |
|---|---|
| Chia hai vế cho một biểu thức | Biểu thức chia phải khác 0 |
| Bình phương hai vế | Có thể mất thông tin về dấu |
| Lấy căn bậc hai | Miền xác định và căn được chọn |
| Nhân bất đẳng thức với một biểu thức | Dấu của biểu thức quyết định có đổi chiều hay không |
| Rút gọn một phân thức | Mẫu số và thừa số bị khử phải đáp ứng miền xác định |

Nếu một bước chỉ cho $P\rightarrow R$, ta vẫn có thể dùng nó để tìm các ứng viên. Sau đó phải kiểm tra lại ứng viên trong điều kiện ban đầu hoặc chứng minh riêng chiều $R\rightarrow P$ dưới các điều kiện bổ sung.

## 7. Chứng minh hai tập bằng nhau bằng hai chiều bao hàm

Hai tập $X,Y$ bằng nhau khi và chỉ khi:

$$
X\subseteq Y\land Y\subseteq X.
$$

Đây chính là chứng minh hai chiều ở mức phần tử:

$$
\forall x\;(x\in X\leftrightarrow x\in Y).
$$

### 7.1. Ví dụ với hiệu và hợp của tập

Cho $A,B,C$ là các tập con của cùng một tập vũ trụ. Chứng minh:

$$
A\setminus(B\cup C)
=
(A\setminus B)\cap(A\setminus C).
$$

**Chiều thứ nhất:** lấy $x\in A\setminus(B\cup C)$. Khi đó:

$$
x\in A\land x\notin B\cup C.
$$

Từ $x\notin B\cup C$, suy ra $x\notin B$ và $x\notin C$. Vì vậy:

$$
x\in A\setminus B,
\qquad x\in A\setminus C.
$$

Do đó:

$$
x\in(A\setminus B)\cap(A\setminus C).
$$

Suy ra bao hàm từ trái sang phải.

**Chiều thứ hai:** lấy $x\in(A\setminus B)\cap(A\setminus C)$. Khi đó $x\in A$, $x\notin B$ và $x\notin C$. Vậy $x\notin B\cup C$, nên:

$$
x\in A\setminus(B\cup C).
$$

Suy ra bao hàm từ phải sang trái. Hai tập bằng nhau.

### 7.2. Cũng có thể viết thành chuỗi tương đương

Với $x$ tùy ý:

$$
\begin{aligned}
x\in A\setminus(B\cup C)
&\leftrightarrow
x\in A\land\neg(x\in B\lor x\in C)\\
&\leftrightarrow
x\in A\land x\notin B\land x\notin C\\
&\leftrightarrow
x\in(A\setminus B)\cap(A\setminus C).
\end{aligned}
$$

Chuỗi này và chứng minh hai bao hàm có cùng mục tiêu. Cách viết theo phần tử cũng cho thấy đẳng thức vẫn đúng khi một hoặc nhiều tập rỗng.

## 8. Ứng dụng: thuật toán tìm kiếm phải vừa đúng vừa đủ

Giả sử `values` là một mảng số nguyên không `null`, và nội dung không thay đổi trong lượt thực thi. Cần cài đặt hàm trả `true` chính xác khi mảng chứa `target`.

Đặc tả:

$$
contains(values,target)=true
\quad\leftrightarrow\quad
\exists i\in\{0,\ldots,n-1\}\;(values[i]=target),
$$

trong đó $n$ là độ dài mảng.

Một cài đặt Java:

```java
static boolean contains(int[] values, int target) {
    for (int value : values) {
        if (value == target) {
            return true;
        }
    }
    return false;
}
```

### 8.1. Chiều trả true kéo theo tồn tại phần tử

Giả sử hàm trả `true`. Lệnh trả `true` chỉ được thực hiện sau khi một phần tử duyệt được thỏa `value == target`.

Phần tử đó ở một chỉ số hợp lệ của mảng, nên tồn tại $i$ sao cho:

$$
values[i]=target.
$$

Chiều này bảo đảm hàm không báo có khi không có phần tử phù hợp. Có thể gọi đây là tính đúng của các kết quả chấp nhận.

### 8.2. Chiều tồn tại phần tử kéo theo trả true

Giả sử tồn tại chỉ số $j$ hợp lệ sao cho $values[j]=target$.

Khi duyệt mảng, có hai khả năng:

- Hàm gặp một phần tử bằng `target` trước $j$ và đã trả `true`.
- Nếu chưa trả về trước đó, vòng lặp sẽ đến phần tử ở $j$, điều kiện so sánh đúng và hàm trả `true`.

Vậy nếu phần tử cần tìm tồn tại, hàm trả `true`. Chiều này bảo đảm hàm không bỏ sót trường hợp có phần tử phù hợp.

### 8.3. Vì sao cần cả hai chiều?

Một hàm luôn trả `false` không bao giờ báo có sai, nhưng bỏ sót mọi trường hợp thật sự có phần tử. Nó đáp ứng chiều “trả true thì tồn tại” một cách hiển nhiên, vì không bao giờ trả `true`.

Một hàm luôn trả `true` không bỏ sót trường hợp có phần tử, nhưng báo có cả khi phần tử vắng mặt. Nó đáp ứng chiều “tồn tại thì trả true” mà vẫn không đúng đặc tả.

Chỉ có hai chiều kết hợp mới mô tả chính xác tập trường hợp được chấp nhận.

### 8.4. Trường hợp mảng rỗng và sự kết thúc

Khi $n=0$, không có chỉ số hợp lệ, nên lượng từ tồn tại sai. Vòng lặp không chạy và hàm trả `false`, phù hợp với tương đương.

Mảng có số phần tử hữu hạn, mỗi lượt duyệt tiến đến phần tử kế tiếp và không có bước lặp vô hạn trong thân. Do đó hàm kết thúc trên mọi đầu vào đáp ứng giả thiết.

Chứng minh hai chiều xác lập ý nghĩa của kết quả. Phân tích thời gian là một công việc bổ sung: hai thuật toán có thể đáp ứng cùng đặc tả nhưng có chi phí thực thi khác nhau.

## 9. Giữ đúng miền và phạm vi lượng từ

### 9.1. Hai chiều phải dùng cùng giả thiết chung

Phát biểu:

$$
x^2=9\leftrightarrow x=3
$$

sai trên $\mathbb R$, nhưng đúng nếu giới hạn miền thành $x\ge0$.

Nếu chiều thuận âm thầm dùng $x\ge0$ trong khi đề bài không có giả thiết đó, chứng minh đã chuyển sang một định lý khác.

Cách viết rõ ràng là:

$$
\forall x\in[0,+\infty)\;
(x^2=9\leftrightarrow x=3).
$$

Miền và điều kiện chung phải được duy trì ở cả hai chiều.

### 9.2. Tương đương từng phần tử khác với tương đương hai phát biểu tổng quát

Hai công thức sau không cùng nghĩa:

$$
\forall x\in D\;(P(x)\leftrightarrow Q(x)),
$$

và:

$$
\left(\forall x\in D\;P(x)\right)
\leftrightarrow
\left(\forall x\in D\;Q(x)\right).
$$

Công thức đầu yêu cầu hai tính chất khớp nhau ở từng đối tượng. Công thức sau chỉ so sánh giá trị chân lý của hai phát biểu “mọi đối tượng đều thỏa”.

Ví dụ, lấy $D=\{1,2\}$, $P$ chỉ đúng tại 1, còn $Q$ chỉ đúng tại 2. Cả $\forall xP(x)$ và $\forall xQ(x)$ đều sai, nên công thức thứ hai đúng. Nhưng $P(1)$ và $Q(1)$ khác giá trị, nên công thức thứ nhất sai.

Khi chứng minh đặc tả cho mọi đầu vào, cần giữ dạng tương đương bên trong lượng từ trên từng đầu vào.

## 10. Những lỗi thường gặp

| Lỗi | Điều còn thiếu hoặc sai | Cách xử lý |
|---|---|---|
| Chỉ chứng minh $P\rightarrow Q$ rồi kết luận tương đương | Chưa có $Q\rightarrow P$ | Viết riêng nghĩa vụ chiều đảo |
| Chứng minh $P\rightarrow Q$ rồi chứng minh $\neg Q\rightarrow\neg P$ | Hai lập luận cùng một chiều về mặt logic | Chứng minh $Q\rightarrow P$ hoặc phản đảo $\neg P\rightarrow\neg Q$ của chiều đó |
| Dùng ký hiệu $\leftrightarrow$ cho một bước bình phương | Có thể sinh thêm nghiệm | Giữ điều kiện dấu hoặc kiểm tra chiều ngược |
| Chiều đảo tiếp tục giả sử $P$ | Đang dùng chính điều cần chứng minh | Bắt đầu chiều đảo chỉ từ $Q$ và giả thiết chung |
| Thử vài giá trị để kết luận tương đương phổ quát | Chưa bao phủ mọi đầu vào | Dùng một đối tượng tùy ý hoặc lập luận tổng quát |
| Chỉ chứng minh hai tập có phần tử chung | Chưa chứng minh hai tập bằng nhau | Chứng minh hai bao hàm |
| Hai chiều dùng miền khác nhau | Không còn là cùng một định lý | Ghi miền từ đầu và giữ nhất quán |
| Quên trường hợp rỗng | Có thể bỏ sót ý nghĩa của lượng từ | Kiểm tra tồn tại và phổ quát ở trường hợp biên |

Một lỗi đặc biệt dễ gặp là chứng minh chiều thuận hai lần dưới hai cách diễn đạt khác nhau. Phản đảo của chiều thuận vẫn chỉ là chiều thuận; nó không thay thế chiều đảo.

## 11. Dùng phản ví dụ để kiểm tra hai chiều trước khi viết

Trước khi soạn chứng minh, có thể hỏi riêng:

1. Có trường hợp $P$ đúng nhưng $Q$ sai không?
2. Có trường hợp $Q$ đúng nhưng $P$ sai không?

Nếu câu thứ nhất có câu trả lời, chiều $P\rightarrow Q$ sai. Nếu câu thứ hai có câu trả lời, chiều $Q\rightarrow P$ sai.

Ví dụ, với dự đoán:

$$
n\text{ chia hết cho }4
\quad\leftrightarrow\quad
n\text{ chẵn},
$$

chiều thứ nhất đúng nhưng câu thứ hai có phản ví dụ $n=2$. Khi đó không nên tiếp tục tìm chứng minh cho phát biểu sai; cần sửa phát biểu, chẳng hạn chỉ giữ chiều kéo theo hoặc bổ sung điều kiện thích hợp.

Kiểm tra bằng ví dụ hỗ trợ phát hiện sai sót. Khi chưa tìm được phản ví dụ, ta vẫn cần chứng minh để xác lập kết quả tổng quát.

## 12. Bài tập tự kiểm tra

### Bài 1: Bình phương bằng không

Chứng minh trên $\mathbb R$:

$$
x^2=0\leftrightarrow x=0.
$$

**Gợi ý đáp án:** chiều từ trái sang phải dùng $x\cdot x=0$, nên $x=0$. Chiều ngược lại thay $x=0$ vào bình phương được 0.

### Bài 2: Chẵn và lẻ liên tiếp

Chứng minh với $n\in\mathbb Z$:

$$
n\text{ chẵn}\leftrightarrow n+1\text{ lẻ}.
$$

**Gợi ý đáp án:** nếu $n=2k$ thì $n+1=2k+1$ lẻ. Nếu $n+1=2k+1$ thì $n=2k$ chẵn. Mỗi chiều dùng biểu diễn của giả thiết đúng ở chiều đó.

### Bài 3: Bao hàm của tập

Chứng minh:

$$
A\subseteq B\leftrightarrow A\cap B=A.
$$

**Gợi ý đáp án:** nếu $A\subseteq B$, một phần tử thuộc $A$ cũng thuộc $B$, nên $A\subseteq A\cap B$; chiều bao hàm ngược luôn đúng. Nếu $A\cap B=A$, lấy $x\in A$, suy ra $x\in A\cap B$, nên $x\in B$. Vậy $A\subseteq B$.

### Bài 4: Phát hiện chiều bị thiếu

Một hàm lọc trả về một danh sách bản ghi. Người viết chứng minh “mọi bản ghi được trả về đều đang hoạt động” rồi kết luận “hàm trả về chính xác mọi bản ghi đang hoạt động”. Còn thiếu điều gì?

**Gợi ý đáp án:** cần chứng minh mọi bản ghi đang hoạt động thuộc phạm vi đầu vào đều được trả về. Nếu kết quả là danh sách, còn phải xác định yêu cầu về số lần xuất hiện và thứ tự; tính chất thành viên đơn thuần chưa tự quy định hai yếu tố đó.

### Bài 5: Biến đổi mất điều kiện

Một người viết:

$$
\sqrt{x+2}=x\leftrightarrow x+2=x^2
$$

trên miền $x\ge-2$. Hãy chỉ ra chiều sai bằng một giá trị cụ thể.

**Gợi ý đáp án:** $x=-1$ thỏa $x+2=x^2$, nhưng $\sqrt{x+2}=1\ne-1$. Chiều từ phương trình đã bình phương về phương trình ban đầu thiếu điều kiện $x\ge0$.

## 13. Quy trình hoàn thiện một chứng minh tương đương

Khi gặp một phát biểu “khi và chỉ khi”, có thể dùng trình tự:

1. Xác định miền, giả thiết chung và hai tính chất $P,Q$.
2. Viết riêng $P\rightarrow Q$ và $Q\rightarrow P$.
3. Kiểm tra mỗi chiều có phản ví dụ rõ ràng nào không.
4. Chọn phương pháp phù hợp cho từng chiều.
5. Giữ nguyên miền và chỉ dùng giả thiết được phép trong mỗi phần.
6. Nếu dùng chuỗi tương đương, kiểm tra khả năng đảo ngược của từng bước.
7. Kết luận cả hai chiều đã được bảo đảm.

Chứng minh tương đương xác lập rằng hai cách mô tả nhận diện cùng những trường hợp. Trong toán học, điều này cho phép thay một điều kiện bằng điều kiện khác đã được chứng minh tương đương. Trong chương trình, nó giúp bảo đảm kết quả vừa không chấp nhận sai vừa không bỏ sót trường hợp đúng theo đặc tả.