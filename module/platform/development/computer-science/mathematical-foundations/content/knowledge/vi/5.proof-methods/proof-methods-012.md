# Phân biệt kiểm tra nhiều ví dụ với chứng minh tổng quát

Một công thức cho kết quả đúng ở hàng nghìn giá trị có thể vẫn sai ở giá trị tiếp theo. Một hàm vượt qua nhiều ca kiểm thử vẫn có thể lỗi ở mảng rỗng, số âm hoặc giới hạn kiểu dữ liệu.

Điều này không làm ví dụ và kiểm thử mất giá trị. Chúng giúp hình thành phỏng đoán, phát hiện phản ví dụ và kiểm tra cài đặt. Nhưng để kết luận một tính chất đúng cho **mọi trường hợp được phép**, ta cần biết lập luận hoặc quy trình kiểm tra đã bao phủ toàn bộ phạm vi ấy như thế nào.

Bài học phân biệt ba loại kết luận:

- Đúng tại một số trường hợp đã xét.
- Đúng trên toàn bộ một miền hữu hạn đã được kiểm tra đầy đủ.
- Đúng tổng quát nhờ lập luận áp dụng cho một đối tượng tùy ý trong miền.

## 1. Phát biểu tổng quát chứa một lượng từ phổ quát

Giả sử muốn chứng minh:

$$
\forall x\in D\;P(x).
$$

Nếu chỉ kiểm tra các giá trị $a_1,\ldots,a_k\in D$, ta mới có:

$$
P(a_1)\land\cdots\land P(a_k).
$$

Kết quả này không tự nói gì về phần tử chưa xét trong:

$$
D\setminus\{a_1,\ldots,a_k\}.
$$

Ví dụ, kiểm tra:

$$
0^2\ge0,\quad 1^2\ge0,\quad (-2)^2\ge0
$$

cho thấy ba giá trị đó thỏa tính chất. Để chứng minh $x^2\ge0$ với mọi số thực $x$, ta dùng cấu trúc của số thực:

- Nếu $x\ge0$, tích $x\cdot x$ không âm.
- Nếu $x<0$, ta có $-x>0$ và $x^2=(-x)^2>0$.

Hai trường hợp bao phủ mọi số thực, nên lập luận không phụ thuộc vào việc đã thử bao nhiêu giá trị cụ thể.

## 2. Ví dụ đúng và phản ví dụ có sức mạnh khác nhau

### 2.1. Một ví dụ đúng có thể chứng minh tồn tại

Muốn chứng minh:

$$
\exists x\in D\;P(x),
$$

chỉ cần một nhân chứng $a\in D$ cùng bằng chứng $P(a)$.

Chẳng hạn, $x=3$ đủ để chứng minh phương trình $x^2=9$ có một nghiệm thực.

### 2.2. Một phản ví dụ đủ bác bỏ phát biểu phổ quát

Phủ định của:

$$
\forall x\in D\;P(x)
$$

là:

$$
\exists x\in D\;\neg P(x).
$$

Vì vậy, một phản ví dụ hợp lệ đủ để bác bỏ phát biểu “mọi”.

Chẳng hạn, câu “mọi số nguyên dương đều là số nguyên tố” bị bác bỏ bởi 4. Không cần đếm thêm có bao nhiêu số khác thỏa hay không thỏa.

### 2.3. Phản ví dụ phải nằm trong miền và thỏa giả thiết

Với mệnh đề:

$$
\forall x\in D\;(A(x)\rightarrow B(x)),
$$

phản ví dụ phải có:

$$
x\in D,\qquad A(x)\text{ đúng},\qquad B(x)\text{ sai}.
$$

Nếu $A(x)$ sai, giá trị đó không bác bỏ kéo theo.

Ví dụ, muốn bác bỏ “mọi số nguyên dương chẵn lớn hơn 2 đều là hợp số”, không thể dùng 2 vì nó không thỏa giả thiết lớn hơn 2. Thực tế, phát biểu này đúng: một số chẵn $n>2$ có ước 2 khác 1 và khác chính nó.

## 3. Một biểu thức cho nhiều số nguyên tố nhưng không phải luôn luôn

Xét phỏng đoán:

> Với mọi $n\in\mathbb N=\{0,1,2,\ldots\}$, số $n^2+n+41$ là số nguyên tố.

Các giá trị ban đầu có vẻ ủng hộ phỏng đoán:

| $n$ | $n^2+n+41$ | Có nguyên tố không? |
|---:|---:|:---:|
| 0 | 41 | Có |
| 1 | 43 | Có |
| 2 | 47 | Có |
| 3 | 53 | Có |
| 4 | 61 | Có |

Nhưng tại $n=40$:

$$
40^2+40+41=1600+40+41=1681=41^2.
$$

Đây là hợp số. Do đó phỏng đoán phổ quát sai.

Tất cả những giá trị đúng trước đó vẫn là các kết quả đúng riêng lẻ. Sai lầm nằm ở bước suy từ chúng sang khẳng định cho mọi $n$.

Khi một mẫu xuất hiện nhiều lần, có thể gọi nó là một **phỏng đoán**. Để nâng thành định lý, cần một chứng minh bao phủ toàn bộ miền.

## 4. Vì sao một tập mẫu hữu hạn không xác định hành vi tổng quát?

Giả sử chỉ kiểm tra hai hàm tại $n=0,1,2$:

$$
f(n)=n,
$$

$$
g(n)=n+n(n-1)(n-2).
$$

Tại ba đầu vào đã thử, tích $n(n-1)(n-2)$ bằng 0, nên:

$$
f(0)=g(0),\qquad
f(1)=g(1),\qquad
f(2)=g(2).
$$

Nhưng tại $n=3$:

$$
f(3)=3,
\qquad
g(3)=3+3\cdot2\cdot1=9.
$$

Hai hàm trùng nhau trên các mẫu đã kiểm tra mà vẫn khác nhau ở đầu vào khác.

Tổng quát hơn, nếu miền $D$ vô hạn còn tập đầu vào đã kiểm tra $S\subseteq D$ hữu hạn, thì còn phần tử ngoài $S$. Nếu không có ràng buộc bổ sung về dạng hàm hoặc tính chất cần xét, một hàm khác hoàn toàn có thể khớp trên $S$ và đổi hành vi bên ngoài $S$.

Vấn đề không chỉ là số mẫu chưa đủ lớn. Ta còn thiếu một lý do nối những trường hợp đã thấy với mọi trường hợp chưa thấy.

## 5. Chứng minh tổng quát hoạt động như thế nào?

Một chứng minh thường bắt đầu bằng một phần tử **tùy ý** của miền, rồi dùng những tính chất đúng với mọi phần tử như vậy.

### Ví dụ: tích hai số nguyên liên tiếp luôn chẵn

Cần chứng minh:

$$
\forall n\in\mathbb Z\;n(n+1)\text{ chẵn}.
$$

Lấy $n\in\mathbb Z$ tùy ý. Mọi số nguyên hoặc chẵn hoặc lẻ.

**Trường hợp 1:** $n$ chẵn. Khi đó $n=2k$ với $k\in\mathbb Z$, nên:

$$
n(n+1)=2k(n+1),
$$

là số chẵn.

**Trường hợp 2:** $n$ lẻ. Khi đó $n=2k+1$, nên $n+1=2(k+1)$. Do đó:

$$
n(n+1)=2n(k+1),
$$

cũng chẵn.

Hai trường hợp bao phủ mọi số nguyên, kể cả số âm và 0. Vì vậy kết luận đúng cho mọi $n\in\mathbb Z$.

Chứng minh không phải phép thử tại hai giá trị. “Chẵn” và “lẻ” là hai lớp trường hợp, và lập luận trong mỗi lớp áp dụng cho mọi phần tử của lớp đó.

## 6. Từ kiểm thử thuật toán đến lập luận bằng bất biến

Xét bài toán tìm giá trị lớn nhất trong một mảng số nguyên không `null` và không rỗng.

### 6.1. Một cài đặt vượt qua nhiều ví dụ nhưng sai

```java
static int max(int[] values) {
    int best = 0;
    for (int value : values) {
        if (value > best) {
            best = value;
        }
    }
    return best;
}
```

Hàm cho kết quả đúng với nhiều mảng có số dương:

```text
[1, 2, 3]       -> 3
[5, 1]          -> 5
[0, 8, 4]       -> 8
```

Nhưng với:

```text
[-7, -3]        -> 0
```

kết quả sai. Giá trị lớn nhất phải là $-3$, và 0 còn không xuất hiện trong mảng.

Những kiểm thử thuận lợi đã không bao phủ loại dữ liệu mà cách khởi tạo `best = 0` xử lý sai.

### 6.2. Một cách khởi tạo đáp ứng đặc tả

```java
static int max(int[] values) {
    int best = values[0];
    for (int i = 1; i < values.length; i++) {
        if (values[i] > best) {
            best = values[i];
        }
    }
    return best;
}
```

Giả thiết không rỗng bảo đảm `values[0]` tồn tại. Giả sử nội dung mảng không thay đổi trong lượt thực thi.

Để chứng minh tổng quát, dùng bất biến:

> Sau khi đã xử lý $k$ phần tử đầu tiên, với $1\le k\le n$, `best` là một giá trị xuất hiện trong đoạn đó và lớn hơn hoặc bằng mọi phần tử của đoạn đó.

### 6.3. Khởi tạo

Với $k=1$, `best = values[0]`. Nó xuất hiện trong đoạn một phần tử và bằng phần tử duy nhất của đoạn. Bất biến đúng.

### 6.4. Duy trì

Giả sử bất biến đúng sau $k$ phần tử. Khi xét phần tử tiếp theo:

- Nếu phần tử mới lớn hơn `best`, gán nó cho `best`. Giá trị mới xuất hiện trong đoạn đã mở rộng và lớn hơn mọi phần tử cũ.
- Nếu phần tử mới không lớn hơn `best`, giữ nguyên. Giá trị đang giữ vẫn lớn hơn hoặc bằng mọi phần tử, kể cả phần tử mới.

Bất biến được duy trì.

### 6.5. Kết thúc

Vòng lặp xử lý hết $n$ phần tử hữu hạn. Khi $k=n$, bất biến nói `best` xuất hiện trong cả mảng và lớn hơn hoặc bằng mọi phần tử. Đây chính là đặc tả giá trị lớn nhất.

Lập luận áp dụng cho mọi mảng đáp ứng giả thiết, không phụ thuộc độ dài cụ thể hay dấu của các phần tử. Các kiểm thử vẫn hữu ích để kiểm tra cài đặt có đúng với lập luận đã viết hay không.

## 7. Khi kiểm tra hữu hạn có thể đủ để xác lập kết luận

Không phải mọi chứng minh đều cần tránh liệt kê trường hợp. Nếu miền thực sự hữu hạn và đã kiểm tra hết, việc liệt kê có thể là một chứng minh hợp lệ cho miền đó.

### 7.1. Kiểm tra vét cạn một miền hữu hạn

Giả sử hàm nhận hai số nguyên $a,b$ thuộc:

$$
D=\{0,1,\ldots,15\}.
$$

Có đúng:

$$
|D\times D|=16\cdot16=256
$$

cặp đầu vào.

Nếu một hàm thuần xác định được kiểm tra trên đủ cả 256 cặp, và mỗi kết quả được đối chiếu đúng với đặc tả, ta đã kiểm tra mọi đầu vào trong miền này.

Kết luận vẫn phụ thuộc các điều kiện rõ ràng:

- Bộ sinh thật sự liệt kê mọi cặp trong miền.
- Tiêu chuẩn đối chiếu phản ánh đúng đặc tả.
- Cùng đầu vào trong mô hình đã chọn có cùng hành vi.
- Không còn yếu tố đầu vào nào bị bỏ qua, chẳng hạn trạng thái ẩn hoặc dữ liệu ngoài.

Nếu sau đó mở rộng miền lên mọi số nguyên, kết quả vét cạn cũ không tự bao phủ miền mới.

### 7.2. Chia thành một số hữu hạn lớp trường hợp

Chứng minh $n(n+1)$ chẵn chia mọi số nguyên thành hai lớp chẵn và lẻ. Đây không phải kiểm tra hai số đại diện rồi suy rộng. Mỗi lớp được xử lý bằng một biểu diễn tổng quát.

Tương tự, khi chia theo số dư modulo 3, phải chứng minh cho các dạng $3k$, $3k+1$, $3k+2$ với $k$ tùy ý, chứ không chỉ thử ba số 0, 1, 2.

### 7.3. Một định lý cấu trúc có thể làm vài điểm kiểm tra trở nên đủ

Giả sử biết trước hai hàm đều có dạng bậc nhất:

$$
f(x)=ax+b,
\qquad
g(x)=cx+d.
$$

Nếu $f(0)=g(0)$ thì $b=d$.

Nếu thêm $f(1)=g(1)$ thì:

$$
a+b=c+d,
$$

nên $a=c$. Do đó $f(x)=g(x)$ với mọi $x$.

Ở đây, hai điểm kiểm tra là đủ **nhờ giả thiết cả hai hàm đều có dạng bậc nhất và lập luận về hệ số**. Nếu bỏ giả thiết về dạng hàm, kết luận không còn được bảo đảm.

Cần chỉ ra lý do cấu trúc khiến các trường hợp đã xét đại diện được cho toàn bộ miền.

## 8. Kiểm thử ngẫu nhiên và độ tin cậy

Kiểm thử ngẫu nhiên có thể tìm phản ví dụ mà người viết không nghĩ tới. Nhưng không tìm được lỗi trong một số lượt thử không đồng nghĩa đã chứng minh không có lỗi.

Giả sử dưới một phân phối lấy mẫu cụ thể:

- xác suất lấy trúng đầu vào làm tính chất sai là $\varepsilon$;
- mỗi lượt lấy mẫu độc lập với các lượt khác.

Xác suất không gặp đầu vào sai sau $m$ lượt là:

$$
(1-\varepsilon)^m.
$$

Công thức này cho biết các lỗi xuất hiện thường xuyên dưới phân phối đó có khả năng bị phát hiện cao hơn khi tăng số lượt thử. Nó không cho phép kết luận xác suất lỗi bằng 0 chỉ vì chưa quan sát thấy lỗi.

Một lỗi hiếm hoặc nằm ngoài vùng mà bộ sinh thường chọn có thể tồn tại lâu mà chưa được phát hiện. Kết quả còn phụ thuộc chất lượng bộ sinh và tiêu chuẩn đối chiếu.

Do đó nên mô tả đúng mức bằng chứng:

> Đã chạy các ca kiểm thử được nêu và chưa tìm thấy phản ví dụ.

Nếu muốn khẳng định cho mọi đầu vào, cần bổ sung kiểm tra vét cạn hợp lệ hoặc một lập luận tổng quát.

## 9. Chứng minh phải dùng đúng mô hình tính toán

Ngay cả khi có một lập luận tổng quát, kết luận chỉ áp dụng cho miền và phép toán đã được mô hình hóa.

Trên số nguyên toán học:

$$
\forall n\in\mathbb Z\;(n+1>n)
$$

đúng vì $1>0$ và phép cộng bảo toàn thứ tự.

Nhưng với phép cộng kiểu `int` 32 bit của Java, giá trị lớn nhất là:

$$
2^{31}-1.
$$

Khi cộng 1 vào giá trị đó, kết quả là $-2^{31}$ do quy tắc tràn số nguyên của kiểu này. Vì vậy biểu thức Java:

```java
n + 1 > n
```

không luôn đúng với mọi giá trị `int`.

Thử $n=0,1,2,100$ không phát hiện vấn đề ở biên. Một chứng minh trên số nguyên không bị chặn cũng chưa tự là chứng minh cho phép toán kiểu máy.

Có thể điều chỉnh phạm vi, chẳng hạn chỉ yêu cầu tính chất khi `n < Integer.MAX_VALUE`, rồi lập luận trên đúng miền đó.

Tương tự, cần xác định rõ:

- Có cho phép mảng rỗng hay giá trị thiếu không?
- Dữ liệu có thay đổi trong lúc thuật toán đang chạy không?
- Phép so sánh và phép toán có đúng các tính chất đã dùng không?
- Các trạng thái có thể xuất hiện đã được mô tả đầy đủ chưa?

Đây là việc xác định đề bài chính xác trước khi kết luận tổng quát.

## 10. Ví dụ và kiểm thử hỗ trợ chứng minh như thế nào?

Một quy trình hiệu quả có thể kết hợp cả hai:

### 10.1. Khám phá mẫu

Tính một số trường hợp nhỏ để hiểu đối tượng. Ghi nhận mẫu như một phỏng đoán, không tự coi nó là định lý.

### 10.2. Chủ động tìm phản ví dụ

Thử các trường hợp có ý nghĩa với cấu trúc của phát biểu:

- 0, số âm, số dương.
- Dữ liệu rỗng, một phần tử, nhiều phần tử.
- Giá trị ngay dưới, đúng và ngay trên ngưỡng.
- Phần tử trùng nhau.
- Toàn bộ dữ liệu nằm trong một loại dễ bị bỏ sót, như mảng toàn số âm.

### 10.3. Xác định giả thiết còn thiếu

Nếu phát biểu sai, xem cần sửa kết luận hay thêm một điều kiện hợp lý. Ví dụ, “$x^2\ge x$ với mọi số thực” sai tại $x=\tfrac12$; còn trên số nguyên, phát biểu đúng.

Việc sửa giả thiết phải theo ý nghĩa của bài toán, không chỉ để né phản ví dụ đã tìm thấy.

### 10.4. Viết lập luận bao phủ miền

Chọn chứng minh trực tiếp, phản đảo, phản chứng, chia trường hợp, bất biến hoặc phương pháp phù hợp khác. Giải thích vì sao các trường hợp đã xét bao phủ toàn bộ phạm vi.

### 10.5. Dùng phản ví dụ làm ca hồi quy

Trong công việc lập trình, phản ví dụ đã tìm thấy là một ca kiểm thử có giá trị: nó ngăn lỗi cụ thể quay lại sau khi sửa mã.

Chứng minh hỗ trợ hiểu vì sao cách sửa đúng tổng quát. Kiểm thử hỗ trợ kiểm tra phiên bản cài đặt có tiếp tục đáp ứng những tình huống quan trọng hay không.

## 11. Những cách kết luận dễ gây nhầm lẫn

| Kết luận | Vấn đề | Cách phát biểu chính xác hơn |
|---|---|---|
| “Đúng với 1.000 số nên đúng với mọi số” | Chưa bao phủ đầu vào ngoài mẫu | Đã xác nhận 1.000 trường hợp; cần chứng minh tổng quát |
| “Không tìm thấy phản ví dụ nên định lý đúng” | Có thể chưa tìm đúng vùng chứa phản ví dụ | Chưa tìm thấy phản ví dụ trong phạm vi tìm kiếm đã nêu |
| “Đã thử hết” | Không rõ hết miền nào và có trạng thái ẩn không | Ghi rõ miền đầu vào và cách liệt kê đầy đủ |
| “Mỗi lớp đã thử một đại diện” | Đại diện có thể không bảo toàn tính chất của cả lớp | Chứng minh tính chất cho một phần tử tùy ý của lớp |
| “Các kiểm thử đều qua nên mã hoàn toàn đúng” | Bộ kiểm thử có thể thiếu ca hoặc có tiêu chuẩn sai | Mã vượt qua bộ kiểm thử; mức bảo đảm phụ thuộc độ bao phủ và đặc tả |
| “Lập luận số học đúng nên chương trình kiểu số nào cũng đúng” | Phép toán thực thi có thể khác mô hình | Kiểm tra miền giá trị và quy tắc phép toán của chương trình |

Số lượng ví dụ là thông tin hữu ích về bằng chứng thực nghiệm, nhưng phạm vi bảo đảm cần được giải thích bằng một lý do toán học hoặc một quá trình kiểm tra đầy đủ.

## 12. Bài tập tự kiểm tra

### Bài 1: Một phản ví dụ sau nhiều giá trị thuận lợi

Xét phỏng đoán “$n^2+n+17$ là số nguyên tố với mọi $n\in\mathbb N$”. Hãy thử $n=16$ và kết luận.

**Gợi ý đáp án:**

$$
16^2+16+17=289=17^2.
$$

Vậy phỏng đoán phổ quát sai. Không cần xác định có bao nhiêu giá trị khác cho số nguyên tố để bác bỏ nó.

### Bài 2: Sửa miền rồi chứng minh

Phát biểu “$x^2\ge x$ với mọi $x\in\mathbb R$” sai tại $x=\tfrac12$. Hãy chứng minh phát biểu đúng khi thay miền bằng $\mathbb Z$.

**Gợi ý đáp án:** viết $x^2-x=x(x-1)$. Nếu $x\le0$, cả $x$ và $x-1$ không dương nên tích không âm. Nếu $x\ge1$, cả hai không âm nên tích không âm. Mọi số nguyên thuộc một trong hai trường hợp đó.

### Bài 3: Chỉ kiểm tra đầu và cuối mảng

Một người cho rằng mảng đã tăng không giảm nếu phần tử đầu không lớn hơn phần tử cuối. Hãy tìm phản ví dụ.

**Gợi ý đáp án:** `[1, 3, 2]` có $1\le2$ nhưng không tăng không giảm vì $3>2$. Điều kiện trên chỉ kiểm tra một quan hệ, chưa kiểm tra các vị trí bên trong.

### Bài 4: Vét cạn còn thiếu một giá trị

Miền đầu vào là $\{0,1,\ldots,9\}$. Một chương trình kiểm tra $P(x)$ tại $x=0,1,\ldots,8$, tất cả đều đúng. Có đủ để kết luận $\forall x\in D\,P(x)$ không?

**Gợi ý đáp án:** chưa. Còn thiếu $x=9$. Nếu không có lập luận riêng cho giá trị này, miền chưa được bao phủ. Nếu kiểm tra đầy đủ cả 10 giá trị bằng một tiêu chuẩn đúng, việc liệt kê có thể chứng minh kết luận trên miền đã cho.

### Bài 5: Hai điểm có đủ không?

Hai hàm bằng nhau tại 0 và 1. Có thể kết luận chúng bằng nhau ở mọi số thực không?

**Gợi ý đáp án:** không nếu chưa biết dạng hàm. Ví dụ $f(x)=0$ và $g(x)=x(x-1)$ bằng nhau tại 0, 1 nhưng khác nhau tại 2. Nếu biết trước cả hai hàm có dạng bậc nhất, có thể dùng lập luận hệ số để chứng minh hai điểm đó là đủ.

## 13. Cách đánh giá mức bảo đảm của một kết quả

Trước khi phát biểu “luôn đúng”, hãy xác định:

1. Miền đầu vào và các giả thiết là gì?
2. Ta có một số ví dụ đúng, một phép kiểm tra vét cạn hay một chứng minh tổng quát?
3. Nếu chia trường hợp, các trường hợp đã bao phủ toàn bộ miền chưa?
4. Nếu dựa vào chương trình kiểm tra, bộ sinh và tiêu chuẩn đối chiếu có phản ánh đúng đặc tả không?
5. Nếu có chứng minh, mô hình phép toán và trạng thái có khớp với hệ thống đang xét không?

Ví dụ giúp khám phá và phản ví dụ giúp bác bỏ. Chứng minh tổng quát giải thích vì sao không còn trường hợp hợp lệ nào nằm ngoài lập luận. Khi báo cáo đúng phạm vi của từng loại bằng chứng, ta có thể dùng cả toán học và kiểm thử để xây dựng sự hiểu biết chính xác về dữ liệu và chương trình.