# Vai trò của logic, tập hợp, đếm và đồ thị

Một bài toán máy tính thường có nhiều lớp. Ta cần nói rõ điều kiện nào phải đúng, xác định những đối tượng được phép xuất hiện, ước lượng có bao nhiêu khả năng và mô tả những đối tượng phụ thuộc hoặc kết nối với nhau ra sao. Logic, tập hợp, đếm và đồ thị cung cấp bốn nhóm công cụ cho các lớp đó.

Chúng không chỉ phục vụ các bài tập toán riêng biệt. Điều kiện trong chương trình sử dụng logic; kiểu dữ liệu và truy vấn gắn với tập hợp; không gian kiểm thử cần đến phép đếm; lịch thực thi và mạng kết nối thường được mô hình hóa bằng đồ thị. Khi kết hợp các công cụ này, ta có thể chuyển một yêu cầu bằng lời thành mô hình rõ ràng, rồi lập luận về tính đúng đắn và chi phí xử lý.

Trong chương **Bản đồ nền tảng toán**, bài học này giới thiệu vai trò của từng nhóm và cách chúng phối hợp. Mục tiêu là hình thành thói quen mô hình hóa trước khi đi sâu vào các kỹ thuật chứng minh, quy nạp, tổ hợp và phân tích thuật toán.

## 1. Bốn câu hỏi dẫn đường

| Nhóm công cụ | Câu hỏi chính | Một ví dụ trong phần mềm |
|---|---|---|
| Logic | Điều kiện nào đúng? Kết luận có thực sự suy ra từ giả định không? | Người dùng có được thực hiện thao tác này không? |
| Tập hợp | Có những đối tượng nào? Một đối tượng thuộc nhóm nào? | Những tài khoản nào đang hoạt động và đã xác minh? |
| Đếm | Có bao nhiêu lựa chọn, cấu hình hoặc trường hợp? | Cần xét bao nhiêu tổ hợp tính năng? |
| Đồ thị | Những đối tượng nào kết nối hoặc phụ thuộc nhau? | Tác vụ nào phải hoàn tất trước tác vụ nào? |

Bốn câu hỏi có thể xuất hiện trong cùng một yêu cầu: “Cho phép chạy một tác vụ nếu các tác vụ tiên quyết đã hoàn tất, đồng thời tìm số thứ tự thực thi hợp lệ”.

- Tập hợp xác định các tác vụ và các tác vụ đã hoàn tất.
- Logic diễn đạt điều kiện được phép chạy.
- Đồ thị biểu diễn quan hệ tiên quyết.
- Đếm xác định số thứ tự thực thi thỏa các điều kiện.

Không nhất thiết phải chọn duy nhất một nhóm công cụ cho cả bài toán.

## 2. Logic: biến yêu cầu thành điều kiện có thể kiểm tra

Logic giúp biểu diễn phát biểu, kết nối các phát biểu và kiểm tra bước suy luận. Trong lập trình, nó xuất hiện ngay trong những điều kiện quen thuộc:

```text
nếu tài_khoản_hoạt_động và email_đã_xác_minh:
    cho_phép_đăng_nhập
```

Gọi:

- `A`: tài khoản đang hoạt động.
- `V`: email đã xác minh.

Điều kiện trên được viết là:

\[
A\land V.
\]

Ký hiệu `∧` biểu thị “và”: cả hai điều kiện phải đúng.

### 2.1. Các phép nối cơ bản

| Phép nối | Ký hiệu | Ý nghĩa |
|---|---|---|
| Phủ định | `¬P` | `P` không đúng |
| Hội | `P ∧ Q` | Cả `P` và `Q` đúng |
| Tuyển | `P ∨ Q` | Ít nhất một trong hai đúng |
| Kéo theo | `P ⇒ Q` | Nếu `P` đúng thì `Q` phải đúng |
| Tương đương | `P ⇔ Q` | Hai phát biểu có cùng giá trị đúng sai |

Trong logic thông thường, “hoặc” `∨` cho phép cả hai vế cùng đúng. Nếu yêu cầu là “đúng một trong hai”, cần nói rõ đó là điều kiện loại trừ:

\[
(P\lor Q)\land\neg(P\land Q).
\]

Sự khác biệt này có thể quyết định một quy tắc nghiệp vụ được triển khai đúng hay sai.

### 2.2. Điều kiện cần và điều kiện đủ

Giả sử đặc tả nói:

> Nếu một người được cấp quyền sửa tài liệu thì người đó đã đăng nhập.

Gọi `E` là “được quyền sửa” và `L` là “đã đăng nhập”. Ta có:

\[
E\Rightarrow L.
\]

Đăng nhập là **điều kiện cần** để có quyền sửa theo quy tắc này. Nhưng quy tắc không nói mọi người đã đăng nhập đều có quyền sửa.

Không được tự đảo thành:

\[
L\Rightarrow E.
\]

Để khẳng định đăng nhập là đủ, cần một quy tắc bổ sung. Trong thực tế, quyền sửa có thể còn phụ thuộc vai trò, chủ sở hữu và trạng thái tài liệu.

Ngược lại, nếu đặc tả nói “được quyền sửa khi và chỉ khi đã đăng nhập và là chủ sở hữu”, ta có:

\[
E\Leftrightarrow(L\land O).
\]

Hai chiều của tương đương đều là yêu cầu cần được thực hiện.

### 2.3. Lượng từ giúp nói rõ phạm vi

Một điều kiện có thể áp dụng cho mọi phần tử hoặc chỉ yêu cầu có ít nhất một phần tử thỏa mãn.

- `∀`: với mọi.
- `∃`: tồn tại ít nhất một.

Ví dụ, “mọi tác vụ tiên quyết đã hoàn tất” khác với “có một tác vụ tiên quyết đã hoàn tất”.

Nếu `P(x)` là tập tiên quyết của tác vụ `x` và `S` là tập đã hoàn tất, điều kiện đúng là:

\[
\forall p\in P(x),\quad p\in S.
\]

Thay `∀` bằng `∃` sẽ tạo ra một quy tắc khác: chỉ cần một tiên quyết hoàn tất. Đây là lỗi có thể xảy ra khi nhầm thao tác “tất cả” với “bất kỳ” trong chương trình.

### 2.4. Logic phục vụ chứng minh, không chỉ viết câu lệnh điều kiện

Giả sử một hệ thống phải duy trì tính chất:

> Không tác vụ nào được hoàn tất trước các tiên quyết của nó.

Logic giúp viết tính chất đó thành một mệnh đề rõ ràng. Sau đó, ta có thể chứng minh rằng trạng thái ban đầu thỏa tính chất và mỗi bước cập nhật đều giữ được nó. Đây là nền tảng để học bất biến và quy nạp.

Kiểm thử một số đầu vào có thể phát hiện phản ví dụ. Để kết luận một quy tắc đúng với mọi đầu vào thuộc phạm vi đã định, cần lập luận bao phủ toàn bộ phạm vi đó hoặc một phương pháp kiểm chứng phù hợp.

## 3. Tập hợp: xác định đối tượng, miền và trạng thái

Một tập hợp là một bộ sưu tập các phần tử được xác định bởi quan hệ thuộc. Viết:

\[
u\in U
\]

nghĩa là `u` là phần tử của tập `U`.

Trong mô hình phần mềm, tập hợp giúp xác định:

- Những giá trị nào là đầu vào hợp lệ.
- Những thực thể nào đang thuộc một trạng thái.
- Những tài nguyên nào được một người dùng truy cập.
- Những trường hợp nào nằm trong phạm vi của một phát biểu.

### 3.1. Miền xác định làm cho phát biểu có nghĩa rõ ràng

Câu “mọi tài khoản đều có mã định danh” cần một miền đang được xét. Đó là tài khoản trong cơ sở dữ liệu hiện tại, tài khoản đang hoạt động hay mọi tài khoản từng được tạo?

Nếu `U` là tập tài khoản hiện có, một cách viết là:

\[
\forall u\in U,\quad \operatorname{hasId}(u).
\]

Việc xác định `U` ngăn ta suy rộng kết luận sang những đối tượng chưa nằm trong mô hình.

Tương tự, một hàm:

\[
f:A\to B
\]

phải gán cho mỗi phần tử của `A` đúng một phần tử của `B`. Nếu một đầu vào trong `A` chưa có kết quả hoặc có nhiều kết quả khác nhau mà không có quy tắc chọn, đặc tả “hàm từ `A` đến `B`” đang cần được làm rõ.

### 3.2. Các phép toán tập hợp mô tả nhóm đối tượng

Cho:

- `A`: tập tài khoản đang hoạt động.
- `V`: tập tài khoản đã xác minh.
- `B`: tập tài khoản bị chặn.

Ta có:

| Biểu thức | Nhóm được mô tả |
|---|---|
| `A ∩ V` | Vừa hoạt động vừa đã xác minh |
| `A ∪ V` | Hoạt động hoặc đã xác minh, kể cả thỏa cả hai |
| `A ∖ B` | Hoạt động và không bị chặn |
| `U ∖ B` | Không bị chặn trong phạm vi tập tài khoản `U` |

Một quy tắc chọn tài khoản hợp lệ có thể viết:

\[
\operatorname{Eligible}=(A\cap V)\setminus B.
\]

Cùng quy tắc đó, khi nhìn vào từng phần tử, trở thành biểu thức logic:

\[
u\in\operatorname{Eligible}
\Leftrightarrow
(u\in A)\land(u\in V)\land\neg(u\in B).
\]

Đây là cầu nối trực tiếp giữa logic và tập hợp: tập hợp mô tả cả nhóm, còn vị từ mô tả điều kiện để một phần tử thuộc nhóm.

### 3.3. Tập hợp không phải danh sách

Một tập hợp không phân biệt thứ tự và không chứa cùng một phần tử nhiều lần. Vì vậy:

\[
\{a,b\}=\{b,a\}=\{a,a,b\}.
\]

Một danh sách có thứ tự có thể phân biệt `[a,b]` với `[b,a]`, và có thể chứa phần tử lặp.

Sự khác biệt quan trọng khi thiết kế mô hình:

- Quyền truy cập thường có thể được xem là một tập quyền.
- Lịch chạy tác vụ cần xét thứ tự.
- Lịch sử sự kiện cần giữ cả thứ tự lẫn những lần lặp.
- Giỏ hàng thường cần thêm số lượng của mỗi loại sản phẩm.

Nếu chọn sai cấu trúc toán học, ta có thể làm mất thông tin trước khi bắt đầu viết thuật toán.

### 3.4. Tích Descartes và quan hệ

Tích Descartes của hai tập `A` và `B` là:

\[
A\times B=\{(a,b)\mid a\in A,\ b\in B\}.
\]

Một quan hệ từ `A` đến `B` là một tập con của `A × B`.

Ví dụ, nếu `U` là tập người dùng và `D` là tập tài liệu, quan hệ:

\[
R\subseteq U\times D
\]

có thể mô tả quyền sửa. Cặp `(u,d) ∈ R` nghĩa là người dùng `u` có quyền sửa tài liệu `d`.

Từ đây, ta có thể dùng logic để phát biểu chính sách, dùng đếm để đo số quyền được cấp và dùng đồ thị để quan sát cấu trúc cấp quyền.

## 4. Đếm: đo quy mô của không gian khả năng

Đếm giúp trả lời “có bao nhiêu?”, nhưng giá trị của nó không dừng ở một con số. Nó cho biết có thể duyệt toàn bộ trường hợp hay không, cần bao nhiêu dữ liệu thử và một thiết kế có tạo ra không gian tìm kiếm quá lớn hay không.

Với một tập hữu hạn `A`, ký hiệu `|A|` là số phần tử của tập đó.

### 4.1. Quy tắc cộng: tách thành các trường hợp không chồng nhau

Nếu một cấu hình phải chọn **một** trong hai nhóm lựa chọn không giao nhau, với lần lượt `m` và `n` lựa chọn, tổng số cách là `m+n`.

Ví dụ, một tác vụ chỉ chạy ở một trong hai loại môi trường:

- Ba cấu hình phát triển.
- Hai cấu hình sản xuất khác biệt với các cấu hình phát triển.

Có `3+2=5` cách chọn môi trường.

Nếu hai nhóm có phần tử chung, cộng trực tiếp sẽ đếm lặp. Với hai tập hữu hạn:

\[
|A\cup B|=|A|+|B|-|A\cap B|.
\]

Ví dụ, có `12` người biết Java, `9` người biết Python và `5` người biết cả hai. Số người biết ít nhất một ngôn ngữ là:

\[
12+9-5=16.
\]

Phần giao được trừ một lần vì trước đó đã được cộng hai lần.

### 4.2. Quy tắc nhân: lựa chọn theo từng bước

Nếu bước đầu có `m` cách và với mỗi cách đó, bước sau đều có `n` cách hợp lệ, số cặp lựa chọn là `mn`.

Ví dụ, một cấu hình có:

- Ba hệ điều hành.
- Hai chế độ lưu trữ.
- Bốn mức ghi log.

Nếu mọi kết hợp đều hợp lệ thì có:

\[
3\cdot2\cdot4=24
\]

cấu hình.

Giả định “mọi kết hợp đều hợp lệ” là phần của mô hình. Nếu một chế độ lưu trữ không chạy trên một hệ điều hành, phải loại các tổ hợp không hợp lệ hoặc tách thành những trường hợp phù hợp.

Quy tắc nhân không đòi hỏi độc lập xác suất. Ở đây, ta đang đếm lựa chọn; điều cần kiểm tra là số cách tiếp tục ở từng bước.

### 4.3. Tập con, lựa chọn có thứ tự và lựa chọn không thứ tự

Với `n` tính năng bật/tắt độc lập và không có ràng buộc, mỗi tính năng có hai trạng thái nên có:

\[
2^n
\]

cấu hình.

Với `n` đối tượng phân biệt, số thứ tự sắp xếp toàn bộ đối tượng là:

\[
n!=n(n-1)\cdots2\cdot1.
\]

Nếu chọn `k` đối tượng khác nhau từ `n` đối tượng và không xét thứ tự, số cách là:

\[
\binom{n}{k}=\frac{n!}{k!(n-k)!}.
\]

Ví dụ, chọn hai người trong nhóm bốn người có `6` cách. Chọn một trưởng nhóm và một thư ký khác người trong cùng nhóm có `4·3=12` cách vì hai vai trò phân biệt.

Trước khi áp dụng công thức, hãy xác định: có phân biệt thứ tự không, có được lặp không, số lượng chọn có cố định không và có ràng buộc giữa các lựa chọn không?

### 4.4. Đếm giúp đánh giá cách giải vét cạn

Với `20` tính năng bật/tắt độc lập, số cấu hình là:

\[
2^{20}=1\,048\,576.
\]

Với `40` tính năng, số cấu hình là:

\[
2^{40}=1\,099\,511\,627\,776.
\]

Chỉ tăng gấp đôi số tính năng đã làm số cấu hình tăng hơn một triệu lần. Phép đếm này giúp nhận ra vì sao duyệt mọi cấu hình có thể nhanh chóng trở nên tốn kém.

Tuy nhiên, số cấu hình chưa tự nó là thời gian chạy. Muốn ước lượng chi phí, còn phải xét chi phí tạo, kiểm tra và xử lý mỗi cấu hình. Muốn kết luận về độ phức tạp của một thuật toán cụ thể, phải phân tích cách thuật toán sử dụng không gian đó.

## 5. Đồ thị: đưa quan hệ thành cấu trúc có thể khai thác

Một đồ thị gồm các đỉnh và các cạnh. Ta thường viết:

\[
G=(V,E).
\]

- `V` là tập đỉnh, biểu diễn các đối tượng.
- `E` là tập cạnh, biểu diễn quan hệ giữa các đối tượng.

Trong đồ thị có hướng, cạnh `(u,v)` có hướng từ `u` đến `v`. Trong một đồ thị vô hướng đơn, cạnh nối hai đỉnh khác nhau và không phân biệt hướng.

Mỗi bài toán cần nói rõ loại cạnh đang dùng. “A phụ thuộc B” và “A kết nối hai chiều với B” là hai quan hệ khác nhau.

### 5.1. Những câu hỏi đồ thị thường trả lời

| Câu hỏi | Ví dụ |
|---|---|
| Có thể đi từ đỉnh này đến đỉnh kia không? | Máy chủ này có đường kết nối đến cơ sở dữ liệu không? |
| Có chu trình không? | Các tác vụ có phụ thuộc vòng tròn không? |
| Có bao nhiêu nhóm kết nối? | Mạng bị chia thành những thành phần nào? |
| Đường đi tốt nhất theo tiêu chí đã chọn là gì? | Tuyến truyền nào có tổng chi phí thấp nhất? |
| Có thứ tự thực hiện thỏa mọi phụ thuộc không? | Cần biên dịch các thành phần theo thứ tự nào? |

Một cạnh có thể mang trọng số như thời gian, khoảng cách hoặc chi phí. Khi đó, phải định nghĩa ý nghĩa và đơn vị của trọng số trước khi tối ưu.

### 5.2. Chiều cạnh phải nhất quán

Nếu chọn quy ước:

> `u → v` nghĩa là `u` phải hoàn tất trước `v`,

thì cạnh đi từ tiên quyết đến tác vụ phụ thuộc.

Với quy ước này, một thứ tự thực thi hợp lệ phải đặt `u` trước `v` cho mọi cạnh `u → v`. Đó là ý tưởng của **thứ tự tô pô**.

Một đồ thị có hướng hữu hạn có thứ tự tô pô khi và chỉ khi nó không có chu trình có hướng. Ví dụ:

```text
A → B → C
↑       ↓
└───────┘
```

mô tả `A → B → C → A`. Nếu mọi cạnh đều là tiên quyết bắt buộc và chưa tác vụ nào hoàn tất, ba tác vụ này không thể được sắp thành một thứ tự thực hiện đầy đủ thỏa mọi cạnh.

Chu trình chỉ mang ý nghĩa “lỗi phụ thuộc” trong mô hình có yêu cầu như vậy. Chu trình trong mạng giao thông, mạng truyền thông hoặc máy trạng thái có thể hoàn toàn hợp lệ và hữu ích.

### 5.3. Kết nối trực tiếp khác kết nối qua nhiều bước

Nếu có `A → C` và `C → D`, không nhất thiết có cạnh trực tiếp `A → D` trong dữ liệu. Tuy vậy, có đường đi từ `A` đến `D`.

Trong mô hình tiên quyết, điều đó diễn đạt phụ thuộc gián tiếp: muốn hoàn tất `D`, cần hoàn tất `C`, mà `C` lại cần `A`.

Sự khác biệt giữa cạnh trực tiếp và khả năng đi tới qua nhiều cạnh xuất hiện trong truy vấn quan hệ, phân tích phụ thuộc và kiểm tra quyền kế thừa.

## 6. Ví dụ xuyên suốt: hệ thống thực hiện bốn tác vụ

Giả sử hệ thống có bốn tác vụ phân biệt:

\[
V=\{A,B,C,D\}.
\]

Các quy tắc là:

- `A` và `B` không có tiên quyết.
- `C` chỉ được bắt đầu sau khi cả `A` và `B` hoàn tất.
- `D` chỉ được bắt đầu sau khi `C` hoàn tất.
- Mỗi tác vụ được thực hiện một lần; ta đang xét thứ tự chạy tuần tự.

Đồ thị tiên quyết:

```text
A ──┐
    ├──→ C ───→ D
B ──┘
```

Tập cạnh là:

\[
E=\{(A,C),(B,C),(C,D)\}.
\]

### 6.1. Tập hợp mô tả trạng thái

Gọi `S ⊆ V` là tập tác vụ đã hoàn tất.

Ví dụ:

- `S=∅`: chưa có tác vụ hoàn tất.
- `S={A}`: chỉ `A` đã hoàn tất.
- `S={A,B,C}`: ba tác vụ đầu đã hoàn tất.

Chỉ dùng một tập `S` là đủ cho câu hỏi “đã hoàn tất những tác vụ nào”. Nếu cần biết chúng đã hoàn tất theo thứ tự nào, phải lưu thêm dãy sự kiện; tập hợp không giữ thứ tự.

### 6.2. Logic xác định một bước hợp lệ

Gọi tập tiên quyết trực tiếp của `x` là:

\[
P(x)=\{p\in V\mid(p,x)\in E\}.
\]

Điều kiện cho phép bắt đầu tác vụ `x` ở trạng thái `S` là:

\[
\operatorname{CanStart}(x,S)
\Leftrightarrow
(x\in V)\land(x\notin S)\land
\bigl(\forall p\in P(x),\ p\in S\bigr).
\]

Điều kiện có ba phần: tác vụ tồn tại, chưa hoàn tất và tất cả tiên quyết đã hoàn tất.

Đối với `A` hoặc `B`, tập tiên quyết rỗng. Phát biểu “mọi phần tử của tập rỗng đã hoàn tất” là đúng vì không có tiên quyết nào vi phạm. Nhờ vậy, cùng một công thức xử lý được cả tác vụ khởi đầu.

Mã giả:

```text
canStart(x, completed):
    nếu x không thuộc tập tác vụ:
        trả về false
    nếu x thuộc completed:
        trả về false
    với mỗi p thuộc prerequisites(x):
        nếu p không thuộc completed:
            trả về false
    trả về true
```

Công thức toán làm rõ ý nghĩa; mã giả chuyển nó thành quy trình kiểm tra.

### 6.3. Logic và tập hợp diễn đạt một bất biến

Một trạng thái hoàn tất hợp lệ phải thỏa:

\[
\forall x\in S,\quad P(x)\subseteq S.
\]

Nghĩa là mọi tác vụ đã hoàn tất đều có đầy đủ tiên quyết trong tập đã hoàn tất.

Nếu trạng thái ban đầu là `S=∅`, tính chất đúng. Nếu chỉ thêm `x` sau khi kiểm tra `CanStart(x,S)`, thì:

- Những tác vụ cũ vẫn giữ nguyên các tiên quyết đã có.
- Tác vụ mới có tất cả tiên quyết trong `S`.
- Trạng thái mới `S ∪ {x}` tiếp tục thỏa tính chất.

Đây là một lập luận bảo toàn bất biến. Khi học quy nạp, ta có thể trình bày nó thành chứng minh cho mọi số bước thực hiện.

### 6.4. Đếm các trạng thái và thứ tự hợp lệ

Bốn tác vụ tạo ra `2⁴=16` tập con có thể viết ra. Nhưng không phải tập con nào cũng là trạng thái hoàn tất hợp lệ.

Ví dụ, `{C}` không hợp lệ vì thiếu `A` và `B`. Tập `{A,B,D}` không hợp lệ vì thiếu `C`.

Các tập hoàn tất hợp lệ là:

\[
\varnothing,\quad
\{A\},\quad
\{B\},\quad
\{A,B\},\quad
\{A,B,C\},\quad
\{A,B,C,D\}.
\]

Có **6 trạng thái hoàn tất hợp lệ** theo mô hình này.

Nếu bỏ các ràng buộc, số thứ tự thực hiện bốn tác vụ là `4!=24`. Sau khi áp dụng tiên quyết, chỉ còn:

```text
A, B, C, D
B, A, C, D
```

Có **2 thứ tự thực hiện hợp lệ**.

Hai con số `6` và `2` trả lời hai câu hỏi khác nhau. Một bên đếm tập trạng thái, một bên đếm dãy thực hiện đầy đủ. Dùng công thức đúng nhưng đếm sai loại đối tượng vẫn cho câu trả lời sai.

### 6.5. Từ kết quả đến lựa chọn thuật toán

Với bốn tác vụ, có thể liệt kê mọi thứ tự rồi lọc. Với nhiều tác vụ, `n!` tăng rất nhanh.

Nếu chỉ cần tìm **một** thứ tự hợp lệ, có thể dùng cấu trúc đồ thị để xây dựng thứ tự tô pô, thay vì liệt kê mọi hoán vị. Nếu cần đếm **tất cả** thứ tự hợp lệ, đó là một yêu cầu khác và thường khó hơn nhiều.

Việc phân biệt “tìm một”, “liệt kê tất cả” và “đếm tất cả” là bước quan trọng trước khi chọn thuật toán.

## 7. Cách bốn công cụ hỗ trợ lập luận về phần mềm

### 7.1. Đặc tả quyền truy cập

Tập hợp xác định người dùng, tài liệu và các vai trò. Quan hệ ghi nhận quyền. Logic kết hợp điều kiện như “đã đăng nhập”, “là chủ sở hữu” và “tài liệu chưa khóa”.

Đếm giúp đo số cấu hình quyền hoặc số trường hợp kiểm thử. Đồ thị có thể biểu diễn quyền kế thừa giữa các vai trò để phát hiện đường cấp quyền ngoài dự kiến.

### 7.2. Thiết kế bộ kiểm thử

Tập hợp xác định miền đầu vào. Logic chia miền thành các điều kiện cần kiểm tra. Đếm ước lượng số tổ hợp đầu vào. Đồ thị mô tả các chuyển trạng thái hoặc luồng thực hiện.

Số trường hợp lớn có thể dẫn tới quyết định chia lớp đầu vào hoặc chọn tập kiểm thử theo mục tiêu cụ thể. Tuy nhiên, một bộ kiểm thử nhỏ hơn chỉ bảo đảm những gì phương pháp chọn và tiêu chí bao phủ thực sự cho phép kết luận.

### 7.3. Phân tích thuật toán

Logic giúp diễn đạt tiền điều kiện, hậu điều kiện và bất biến. Tập hợp xác định tập đầu vào và các phần tử đã xử lý. Đếm đo số thao tác hoặc số đối tượng phát sinh. Đồ thị biểu diễn không gian trạng thái hoặc quan hệ giữa các bài toán con.

Chẳng hạn, một thuật toán duyệt đồ thị cần theo dõi tập đỉnh đã thăm để tránh xử lý lặp. Để phân tích chi phí, cần biết mỗi đỉnh và mỗi cạnh được xét bao nhiêu lần, cùng cách biểu diễn đồ thị. Chỉ nói “đồ thị có nhiều kết nối” chưa đủ để suy ra chi phí.

## 8. Những lỗi mô hình hóa thường gặp

| Lỗi | Hệ quả | Cách kiểm tra |
|---|---|---|
| Đảo chiều mệnh đề kéo theo | Một điều kiện cần bị triển khai thành điều kiện đủ | Tìm tình huống vế sau đúng nhưng vế trước sai |
| Nhầm “mọi” với “tồn tại” | Hệ thống cho qua khi mới thỏa một phần yêu cầu | Viết rõ lượng từ và miền của biến |
| Dùng tập hợp cho dữ liệu cần thứ tự hoặc số lần lặp | Mất lịch sử hoặc số lượng | Xác định hai dãy khác thứ tự có được xem là khác không |
| Cộng kích thước các tập có giao nhau | Đếm lặp | Xác định phần giao trước khi cộng |
| Nhân số lựa chọn dù có ràng buộc cấm | Đếm cả cấu hình không hợp lệ | Kiểm tra số lựa chọn tiếp theo cho từng trường hợp |
| Dùng `2ⁿ` cho mọi tập trạng thái hợp lệ | Bỏ qua phụ thuộc giữa các lựa chọn | Phân biệt toàn bộ tập con với tập con thỏa điều kiện |
| Đảo chiều cạnh phụ thuộc | Lịch được tạo theo thứ tự ngược | Ghi một câu định nghĩa ý nghĩa của `u → v` |
| Đồng nhất chu trình với lỗi trong mọi đồ thị | Đánh giá sai mô hình | Xét ý nghĩa nghiệp vụ của cạnh |
| Lẫn số trạng thái với số đường thực hiện | Trả lời sai câu hỏi đếm | Viết rõ đối tượng được tính là tập, dãy hay đường đi |

Một phản ví dụ nhỏ thường giúp phát hiện lỗi mô hình nhanh hơn việc thử ngay trên bộ dữ liệu lớn.

## 9. Quy trình thực hành từ yêu cầu đến mô hình

**Bước 1 — Xác định đối tượng.** Liệt kê các loại thực thể, miền giá trị và trạng thái cần theo dõi. Quyết định thông tin nào cần giữ thứ tự hoặc số lần lặp.

**Bước 2 — Viết điều kiện.** Dùng phát biểu rõ ràng để phân biệt “và”, “hoặc”, “mọi”, “tồn tại”, điều kiện cần và điều kiện đủ.

**Bước 3 — Xác định quan hệ.** Nếu các đối tượng kết nối hoặc phụ thuộc nhau, mô tả cạnh, hướng cạnh và trọng số nếu có.

**Bước 4 — Nêu câu hỏi đếm hoặc tìm kiếm.** Cần tìm một lời giải, đếm lời giải, liệt kê lời giải hay chứng minh không có lời giải? Các yêu cầu này có thể dẫn đến cách giải khác nhau.

**Bước 5 — Kiểm tra mô hình bằng ví dụ nhỏ.** Dùng trường hợp rỗng, một phần tử, hai điều kiện cùng đúng, phần giao giữa các tập và một chu trình đơn giản.

**Bước 6 — Lập luận trước khi mở rộng.** Xác định tính chất cần giữ, điều kiện để bước tiếp theo hợp lệ và cách đo chi phí. Khi đó, chứng minh, quy nạp và phân tích tăng trưởng có một đối tượng cụ thể để làm việc.

## 10. Bài tập tự kiểm tra

### Bài 1 — Điều kiện cần hay đủ?

Quy tắc nói: “Mọi yêu cầu đã được xử lý thành công đều có mã theo dõi”. Có thể suy ra yêu cầu có mã theo dõi đều đã được xử lý thành công không?

**Gợi ý trả lời:** không. Gọi `S` là thành công, `T` là có mã theo dõi. Quy tắc cho `S ⇒ T`, chưa cho `T ⇒ S`. Một yêu cầu đang chờ hoặc bị lỗi vẫn có thể có mã theo dõi.

### Bài 2 — Đếm có phần giao

Một nhóm có `18` người biết cơ sở dữ liệu, `14` người biết mạng và `6` người biết cả hai. Có bao nhiêu người biết ít nhất một lĩnh vực?

**Gợi ý trả lời:** `18+14−6=26`. Không thể suy ra tổng số thành viên của cả nhóm nếu còn người không biết lĩnh vực nào trong hai lĩnh vực này.

### Bài 3 — Có thứ tự hay không?

Từ năm người, chọn hai người làm cùng một nhiệm vụ hỗ trợ. Sau đó xét bài toán chọn một trưởng nhóm và một thư ký khác người. Hai bài toán có cùng số cách không?

**Gợi ý trả lời:** không. Bài đầu có `C(5,2)=10` cách nếu hai người có vai trò như nhau. Bài sau có `5·4=20` cách vì vai trò phân biệt.

### Bài 4 — Ràng buộc làm thay đổi số cấu hình

Ba tính năng `A, B, C` có trạng thái bật/tắt. Nếu bật `C` thì bắt buộc bật `A`. Có bao nhiêu cấu hình hợp lệ?

**Gợi ý trả lời:** khi `C` tắt, `A` và `B` tùy chọn nên có `4` cấu hình. Khi `C` bật, `A` phải bật và `B` tùy chọn nên có `2` cấu hình. Tổng là `6`, thay vì `2³=8`.

### Bài 5 — Đếm thứ tự hợp lệ

Ba tác vụ `A, B, C` chỉ có một ràng buộc `A → C`. Có bao nhiêu thứ tự thực hiện đầy đủ hợp lệ?

**Gợi ý trả lời:** có ba thứ tự: `A,B,C`; `A,C,B`; `B,A,C`. Không được bỏ `A,C,B`: tác vụ `B` không có yêu cầu phải đứng trước `C`.

### Bài 6 — Phát hiện yêu cầu mâu thuẫn

Một lịch yêu cầu `A` trước `B`, `B` trước `C`, đồng thời `C` trước `A`. Có thể tìm được thứ tự tuần tự thỏa cả ba không?

**Gợi ý trả lời:** không. Đồ thị có chu trình có hướng `A → B → C → A`; không đỉnh nào trong chu trình có thể được đặt trước mọi tiên quyết của nó trong một thứ tự đầy đủ.

## 11. Kết nối với những phần học tiếp theo

Logic cung cấp ngôn ngữ để phát biểu chính xác. Tập hợp xác định các đối tượng mà phát biểu nói đến. Phép đếm đo quy mô của các lựa chọn. Đồ thị giữ lại cấu trúc liên hệ để ta tìm kiếm, sắp xếp và phân tích.

Khi học quan hệ và hàm, bạn sẽ mô tả những liên hệ và phép biến đổi này chặt chẽ hơn. Khi học chứng minh và quy nạp, bạn sẽ có phương pháp xác nhận các tính chất đúng trên toàn bộ miền hoặc qua mọi bước. Khi học tăng trưởng thuật toán, bạn sẽ dùng phép đếm để chuyển từ “có vẻ nhanh” sang một lập luận về số thao tác và cách chi phí tăng theo đầu vào.

Thói quen cần mang theo là gắn mỗi ký hiệu với một câu hỏi cụ thể: phần tử nào đang xét, điều kiện nào phải đúng, khả năng nào đang được đếm và quan hệ nào quyết định cách giải.
