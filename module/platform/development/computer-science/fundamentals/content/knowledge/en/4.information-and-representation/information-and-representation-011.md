# Lượng thông tin, entropy và quan hệ với mức độ bất định

Một thông báo “máy chủ vẫn hoạt động bình thường” có thể rất dễ đoán, còn thông báo “máy chủ vừa ngừng hoạt động” có thể hiếm gặp. Về mặt câu chữ, hai thông báo không nhất thiết dài ngắn khác nhau. Nhưng nếu xét **mức bất ngờ của kết quả**, chúng không mang cùng một lượng thông tin.

Đó là ý tưởng cốt lõi của **lý thuyết thông tin**: khi một sự kiện ít có khả năng xảy ra hơn theo mô hình xác suất, việc biết sự kiện đó đã xảy ra đem lại nhiều *thông tin theo nghĩa Shannon* hơn. Khi ta chưa biết kết quả của một nguồn có nhiều khả năng khác nhau, **entropy** đo mức bất định *trung bình* về kết quả ấy.

Trong chương *Thông tin và biểu diễn* của nền tảng khoa học máy tính, những khái niệm này kết nối xác suất, logic, biểu diễn bit, mã hóa dữ liệu, thuật toán nén, phân tích cơ sở dữ liệu và cả dự đoán trạng thái trong hệ thống mạng. Chúng giúp trả lời các câu hỏi như: “Một kết quả khó đoán đến đâu?”, “Nguồn dữ liệu này có thể nén tới mức nào?” và “Biết thêm một thuộc tính giúp giảm bao nhiêu bất định?”.

## 1. Bắt đầu từ các kết quả có thể xảy ra

Giả sử một phép đo hoặc thí nghiệm có tập kết quả:

\[
\Omega=\{x_1,x_2,\ldots,x_n\}.
\]

Một **biến ngẫu nhiên rời rạc** `X` nhận một trong những giá trị đó với xác suất:

\[
p_i=P(X=x_i),\qquad p_i\ge 0,\qquad\sum_{i=1}^{n}p_i=1.
\]

Ví dụ, biến `X` là kết quả tung đồng xu:

| Kết quả | Ký hiệu | Xác suất trong mô hình công bằng |
| --- | --- | ---: |
| Ngửa | `N` | 0,5 |
| Sấp | `S` | 0,5 |

Trước khi quan sát, có hai khả năng như nhau. Sau khi nhìn thấy kết quả, bất định về **lần tung đó** biến mất. Nhưng nếu đồng xu bị lệch với `P(N)=0,9` và `P(S)=0,1`, ta đã có lý do để dự đoán “ngửa” ngay trước khi tung. Kết quả cụ thể chưa biết, nhưng **mức bất định trung bình thấp hơn**.

Ta cần phân biệt hai đối tượng:

1. **Sự kiện cụ thể:** ví dụ lần tung vừa rồi ra sấp. Lượng tin của sự kiện phụ thuộc vào xác suất của chính sự kiện đó.
2. **Nguồn sinh ra sự kiện:** ví dụ một đồng xu được tung nhiều lần. Entropy là mức bất định trung bình theo phân bố các kết quả có thể xảy ra.

Xác suất không phải thuộc tính “tự biết” của máy tính. Chúng đến từ mô hình vật lý, quy tắc nghiệp vụ, kiến thức ban đầu hoặc dữ liệu quan sát. Nếu mô hình xác suất sai, các lượng thông tin tính từ mô hình đó cũng không phản ánh đúng nguồn đang nghiên cứu.

## 2. Lượng thông tin tự thân của một sự kiện

Với kết quả `x` có xác suất `p(x)>0`, **lượng tin tự thân (self-information)**, còn gọi là **surprisal**, được định nghĩa:

\[
I(x)=-\log_2 p(x)=\log_2\frac{1}{p(x)}.
\]

Khi dùng logarit cơ số 2, đơn vị là **bit thông tin**.

| Xác suất sự kiện `p(x)` | Lượng tin `I(x)` | Diễn giải |
| ---: | ---: | --- |
| 1 | 0 bit | Kết quả chắc chắn, không có bất ngờ theo mô hình. |
| 1/2 | 1 bit | Một trong hai kết quả ngang khả năng. |
| 1/4 | 2 bit | Sự kiện có xác suất một phần tư. |
| 1/8 | 3 bit | Sự kiện có xác suất một phần tám. |
| 1/16 | 4 bit | Sự kiện có xác suất một phần mười sáu. |

Quy luật dễ nhớ: **Nếu xác suất giảm một nửa, lượng tin tăng thêm một bit**.

### Ví dụ: đồng xu bị lệch

Với `P(N)=0,9` và `P(S)=0,1`:

\[
\begin{aligned}
I(N)&=-\log_2(0{,}9)\approx0{,}152\text{ bit},\\
I(S)&=-\log_2(0{,}1)\approx3{,}322\text{ bit}.
\end{aligned}
\]

Kết quả **sấp** hiếm hơn nên gây bất ngờ lớn hơn. Con số 3,322 bit **không có nghĩa** một lần tung tạo ra hơn ba bit vật lý trong một ô lưu trữ; nó đo độ bất ngờ của sự kiện theo phân bố đã giả định.

### Vì sao chọn logarit?

Nếu hai sự kiện `A` và `B` **độc lập**, thì:

\[
P(A\cap B)=P(A)P(B).
\]

Do đó:

\[
\begin{aligned}
I(A\cap B)
&=-\log_2[P(A)P(B)]\\
&=I(A)+I(B).
\end{aligned}
\]

Nhờ tính chất này, lượng tin của hai sự kiện độc lập có thể **cộng lại**. Đây là đặc điểm quan trọng khi phân tích chuỗi ký hiệu, thông điệp và các khối dữ liệu.

**Trường hợp biên:** `p=1` cho lượng tin bằng 0. Nếu mô hình đặt `p=0` cho một kết quả nhưng kết quả ấy lại xuất hiện, mô hình đã bị bác bỏ hoặc chưa bao phủ sự kiện; biểu thức `-\log_2 0` không có giá trị hữu hạn. Không nên dùng công thức với `p=0` như một phép tính thông thường.

## 3. Entropy: bất định trung bình trước khi biết kết quả

Một sự kiện hiếm có thể rất bất ngờ, nhưng entropy của cả nguồn phải xét **mọi khả năng cùng xác suất của chúng**. **Entropy Shannon** của biến rời rạc `X` được định nghĩa:

\[
\boxed{H(X)=-\sum_{i=1}^{n}p_i\log_2 p_i
=\sum_{i=1}^{n}p_i I(x_i)}
\]

Theo quy ước toán học, hạng tử `0\log_2 0` được xem là 0 thông qua giới hạn `\lim_{p\to0^+}p\log_2p=0`.

Vì vậy, entropy là **kỳ vọng (giá trị trung bình theo xác suất)** của lượng tin tự thân:

\[
H(X)=\mathbb{E}[I(X)].
\]

Điều này giải thích sự khác biệt:

- **`I(x)`**: ta đã biết kết quả `x`; nó bất ngờ đến mức nào?
- **`H(X)`**: trước khi biết kết quả, trung bình ta còn bất định đến mức nào?

Nếu đơn vị của `I` là bit, entropy có đơn vị **bit trên một kết quả/ký hiệu của nguồn**. Khi tính entropy của một khối nhiều ký hiệu, đơn vị có thể ghi là bit trên cả khối. Cần nêu rõ **đang tính trên đơn vị nào**.

### 3.1. Đồng xu công bằng

\[
\begin{aligned}
H(X)
&=-0{,}5\log_2 0{,}5-0{,}5\log_2 0{,}5\\
&=0{,}5+0{,}5=1\text{ bit/lần tung}.
\end{aligned}
\]

### 3.2. Đồng xu lệch

Với xác suất ngửa 0,9 và sấp 0,1:

\[
\begin{aligned}
H(X)
&=-0{,}9\log_2 0{,}9-0{,}1\log_2 0{,}1\\
&\approx0{,}9(0{,}152)+0{,}1(3{,}322)\\
&\approx0{,}469\text{ bit/lần tung}.
\end{aligned}
\]

Mặc dù **lần ra sấp** mang khoảng 3,322 bit lượng tin, kết quả sấp chỉ xuất hiện với xác suất 0,1. Tính trung bình qua mọi lần tung, entropy chỉ khoảng **0,469 bit/lần**.

### 3.3. Xúc xắc sáu mặt công bằng

Mỗi mặt có xác suất `1/6`, nên:

\[
H(X)=-6\left(\frac16\log_2\frac16\right)
=\log_2 6\approx2{,}585\text{ bit/lần gieo}.
\]

Đây là lượng bất định trung bình của **một kết quả xúc xắc công bằng**, không phải khẳng định mỗi lần gieo được lưu thành chính xác 2,585 bit trong máy tính. Một cách mã hóa với độ dài cố định có thể dùng 3 bit/mặt; thiết kế mã cho nhiều kết quả liên tiếp có thể tiến gần giới hạn entropy trung bình trong những điều kiện thích hợp.

## 4. Entropy liên hệ thế nào với mức độ bất định?

Với một biến có `n` kết quả phân biệt có thể xảy ra và được xét theo cùng một mô hình, entropy thỏa:

\[
0\le H(X)\le\log_2 n.
\]

- **Entropy bằng 0** khi có đúng một kết quả có xác suất 1: kết quả đã được xác định chắc chắn.
- **Entropy cực đại** `\log_2 n` khi `n` kết quả **đồng xác suất**: không có kết quả nào được ưu tiên.
- **Entropy ở giữa** khi có nhiều khả năng nhưng một số kết quả dễ xảy ra hơn những kết quả khác.

Giả sử chỉ có hai kết quả, xác suất kết quả thứ nhất là `p` và của kết quả còn lại là `1-p`. Hàm:

\[
h_2(p)=-p\log_2p-(1-p)\log_2(1-p)
\]

được gọi là **entropy nhị phân**.

| `p` | `1-p` | `h_2(p)` (bit) | Nhận xét |
| ---: | ---: | ---: | --- |
| 1 | 0 | 0 | Hoàn toàn chắc chắn. |
| 0,99 | 0,01 | ≈ 0,081 | Hầu như đoán được. |
| 0,9 | 0,1 | ≈ 0,469 | Có thiên lệch rõ. |
| 0,75 | 0,25 | ≈ 0,811 | Còn bất định đáng kể. |
| 0,5 | 0,5 | 1 | Bất định trung bình lớn nhất với hai kết quả. |

Entropy nhị phân đối xứng: `h_2(p)=h_2(1-p)`. Nói cách khác, nguồn 90% thành công/10% thất bại và nguồn 10% thành công/90% thất bại có **cùng entropy** nếu ta chỉ quan tâm tần suất hai loại kết quả. Nhưng về vận hành, hai hệ thống có thể khác nhau cực lớn! Entropy **không** tự đánh giá chất lượng hoặc mức độ mong muốn của kết quả.

### Thêm kết quả không nhất thiết làm entropy lớn hơn

Nguồn A có hai kết quả đồng xác suất: entropy 1 bit. Nguồn B có bốn kết quả nhưng xác suất `(0{,}97;0{,}01;0{,}01;0{,}01)`: phần lớn thời gian có thể đoán gần chắc kết quả thứ nhất, nên entropy của B thấp hơn 1 bit. **Số lượng kết quả có thể xảy ra chưa đủ**; phải biết phân bố xác suất.

Trong phạm vi các nguồn có cùng số kết quả, phân bố càng đều thì entropy càng lớn. Tuy vậy, không nên biến nhận xét đó thành “entropy càng lớn thì dữ liệu càng có giá trị”: **bất định thống kê** và **giá trị sử dụng** là hai khái niệm khác nhau.

## 5. Ví dụ bốn thông điệp: cùng số ký hiệu, lượng tin khác nhau

Một dịch vụ gửi một trong bốn mã trạng thái:

| Trạng thái | Ký hiệu | Xác suất | Lượng tin của sự kiện |
| --- | --- | ---: | ---: |
| Hoạt động bình thường | `A` | 1/2 | 1 bit |
| Có tải cao | `B` | 1/4 | 2 bit |
| Lỗi mạng tạm thời | `C` | 1/8 | 3 bit |
| Lỗi bộ nhớ | `D` | 1/8 | 3 bit |

Entropy:

\[
\begin{aligned}
H(X)
&=\frac12(1)+\frac14(2)+\frac18(3)+\frac18(3)\\
&=0{,}5+0{,}5+0{,}375+0{,}375\\
&=\boxed{1{,}75\text{ bit/thông điệp}}.
\end{aligned}
\]

Nếu bốn trạng thái đồng xác suất, entropy sẽ là `\log_2 4=2` bit. Trong ví dụ này, trạng thái A có xác suất lớn hơn và có thể được biểu diễn ngắn hơn khi mã hóa nhiều thông điệp, nếu định dạng cho phép.

Một cách mã hóa prefix (không có mã nào là tiền tố của mã khác) là:

| Ký hiệu | Mã bit | Độ dài |
| --- | --- | ---: |
| A | `0` | 1 bit |
| B | `10` | 2 bit |
| C | `110` | 3 bit |
| D | `111` | 3 bit |

Độ dài mã trung bình:

\[
\begin{aligned}
L&=\frac12(1)+\frac14(2)+\frac18(3)+\frac18(3)\\
&=1{,}75\text{ bit/ký hiệu}.
\end{aligned}
\]

Trong phân bố đặc biệt này, một mã prefix như trên đạt đúng giá trị entropy. Đó là **ví dụ rất thuận lợi** vì các xác suất đều là lũy thừa âm của 2. Với những phân bố khác, độ dài trung bình của một mã prefix cho từng ký hiệu thường **không bằng chính xác entropy**; mã hóa theo khối hoặc mã hóa số học có thể tiến gần giới hạn hơn.

```mermaid
flowchart TD
    R["Bắt đầu đọc mã"] -->|0| A["A"]
    R -->|1| B0["Đọc bit thứ hai"]
    B0 -->|0| B["B"]
    B0 -->|1| C0["Đọc bit thứ ba"]
    C0 -->|0| C["C"]
    C0 -->|1| D["D"]
```

Với một chuỗi ký hiệu, bộ giải mã chỉ cần đọc cho tới khi chạm một mã hoàn chỉnh, rồi bắt đầu ký hiệu kế tiếp. Tính chất prefix giúp tránh nhầm lẫn điểm kết thúc của các mã.

## 6. Entropy và giới hạn nén dữ liệu

Trong **mã hóa nguồn không mất mát**, mục tiêu là biến dữ liệu thành biểu diễn ngắn hơn mà vẫn khôi phục chính xác các ký hiệu gốc. Entropy cung cấp một **giới hạn lý thuyết cho độ dài mã trung bình** khi đã có mô hình xác suất thích hợp.

Ở dạng quen thuộc cho một nguồn ký hiệu rời rạc được mã hóa bằng mã nhị phân giải mã duy nhất, độ dài trung bình `L` của mã prefix cho một ký hiệu thường thỏa:

\[
H(X)\le L < H(X)+1
\]

khi chọn mã phù hợp (với các giả định tiêu chuẩn về mã nguồn và các xác suất đã biết). Cận trên không có nghĩa mọi cách mã hóa đều thỏa; đó là một bảo đảm tồn tại cho những cách xây dựng mã thích hợp.

Nếu các ký hiệu xuất hiện **độc lập và cùng phân bố** (i.i.d.), entropy của khối `m` ký hiệu là:

\[
H(X_1,\ldots,X_m)=mH(X).
\]

Khi mã hóa các khối đủ dài hoặc dùng những phương pháp mã hóa nguồn thích hợp, số bit trung bình **trên mỗi ký hiệu** có thể tiến gần `H(X)`. Nhưng tệp thực tế vẫn cần mang cấu trúc, header, mô hình xác suất, ranh giới khối và đôi khi thông tin kiểm tra lỗi.

### Vì sao chuỗi lặp thường nén tốt?

Giả sử một file gồm rất nhiều ký tự `A` liên tiếp. Dù mỗi ký tự được lưu theo một định dạng cố định có kích thước nhất định, dữ liệu có **tính dự đoán cao**: sau khi thấy một đoạn lớn, người đọc dễ đoán ký tự tiếp theo. Bộ nén có thể biểu diễn các đoạn lặp bằng cấu trúc ngắn hơn.

Ngược lại, nếu một chuỗi bit được sinh **độc lập và công bằng**, mỗi bit tiếp theo có entropy 1 bit; về trung bình không thể biểu diễn mọi chuỗi có cùng phân bố ấy bằng ít hơn 1 bit/bit trong một hệ mã không mất mát, giải mã duy nhất.

Điều này không có nghĩa “file nào trông ngẫu nhiên cũng không nén được” hay “file nào nén nhỏ là vô nghĩa”. Khả năng nén phụ thuộc vào **mô hình xác suất, cấu trúc lặp, bối cảnh và thuật toán nén**. Một nguồn tưởng chừng phức tạp ở mức từng byte có thể có các quan hệ dài hạn mà một mô hình tốt khai thác được.

### Mã hóa không đồng nghĩa nén

Lưu một mã trạng thái trong byte 8 bit là quyết định **định dạng lưu trữ**. Entropy 1,75 bit/ký hiệu không có nghĩa trường dữ liệu đã lưu chỉ chiếm 1,75 bit trong từng bản ghi. Nén nhiều bản ghi còn có chi phí thông tin phụ, ràng buộc truy cập ngẫu nhiên, khả năng cập nhật và độ trễ giải mã.

Trong cơ sở dữ liệu, một cột trạng thái chỉ có bốn giá trị có thể dùng mã từ điển, mã độ dài chạy (run-length encoding) hoặc cơ chế nén theo cột nếu phân bố và thứ tự dữ liệu phù hợp. Entropy giúp **giải thích giới hạn thống kê**, còn việc chọn định dạng phụ thuộc yêu cầu truy vấn và cập nhật.

## 7. Khi các kết quả liên quan nhau: entropy có điều kiện

Cho hai biến ngẫu nhiên rời rạc `X` và `Y`. Nếu trước khi dự đoán `X` ta biết giá trị của `Y`, mức bất định có thể thay đổi.

**Entropy có điều kiện**:

\[
H(X\mid Y)=\sum_y P(Y=y)\,H(X\mid Y=y).
\]

Đó là mức bất định trung bình còn lại về `X` khi biết `Y`. Công thức dựa trên phân bố xác suất có điều kiện `P(X=x\mid Y=y)`.

Với các biến rời rạc có entropy hữu hạn:

\[
0\le H(X\mid Y)\le H(X).
\]

**Lưu ý về chữ “trung bình”:** khi biết một giá trị cụ thể `Y=y`, bất định `H(X\mid Y=y)` có thể cao hơn `H(X)`. Bất đẳng thức trên đúng cho **trung bình theo mọi giá trị `y`**, không nói rằng mọi lần quan sát riêng lẻ đều làm bất định giảm.

### Hai ví dụ đối lập

**Trường hợp 1 — độc lập.** `X` và `Y` là kết quả của hai đồng xu công bằng tung độc lập:

\[
H(X)=1,\quad H(Y)=1,\quad H(X\mid Y)=1.
\]

Biết đồng xu thứ hai ngửa hay sấp không giúp dự đoán đồng xu thứ nhất.

**Trường hợp 2 — phụ thuộc hoàn toàn.** `Y=X`, nghĩa là hai biến luôn cùng giá trị:

\[
H(X)=1,\quad H(Y)=1,\quad H(X\mid Y)=0.
\]

Biết `Y` sẽ xác định ngay `X`. Cùng là hai biến nhị phân nhưng lượng thông tin **bổ sung** từ biến thứ hai khác nhau hoàn toàn trong hai trường hợp.

## 8. Entropy kết hợp và thông tin tương hỗ

**Entropy kết hợp** `H(X,Y)` đo mức bất định của **cặp kết quả** `(X,Y)`:

\[
H(X,Y)=-\sum_x\sum_y P(x,y)\log_2 P(x,y).
\]

Một quy tắc quan trọng là **quy tắc dây chuyền (chain rule)**:

\[
\boxed{H(X,Y)=H(Y)+H(X\mid Y)}
\]

và tương tự:

\[
H(X,Y)=H(X)+H(Y\mid X).
\]

Trong ví dụ hai đồng xu độc lập, `H(X,Y)=2` bit. Khi `Y=X`, `H(X,Y)=1` bit vì cặp chỉ có hai khả năng (ngửa–ngửa và sấp–sấp) với xác suất 1/2 mỗi khả năng.

### Thông tin tương hỗ: biết Y giúp hiểu X bao nhiêu?

**Thông tin tương hỗ (mutual information)** được định nghĩa:

\[
\boxed{I(X;Y)=H(X)-H(X\mid Y)}
\]

cũng có thể viết:

\[
I(X;Y)=H(X)+H(Y)-H(X,Y).
\]

Đây là lượng giảm **trung bình** của bất định về `X` khi biết `Y`.

- Nếu `X` và `Y` độc lập thì `I(X;Y)=0`.
- Nếu `Y` xác định hoàn toàn `X` thì `I(X;Y)=H(X)`.
- Với biến rời rạc, `0\le I(X;Y)\le\min\{H(X),H(Y)\}`.

| Trường hợp | `H(X)` | `H(X\mid Y)` | `I(X;Y)` |
| --- | ---: | ---: | ---: |
| Hai kết quả đồng xu độc lập, công bằng | 1 | 1 | 0 |
| `Y=X` với `X` công bằng | 1 | 0 | 1 |

Thông tin tương hỗ là đại lượng **đối xứng**: `I(X;Y)=I(Y;X)`. Tuy nhiên, việc hai biến có thông tin tương hỗ không chứng minh biến này **gây ra** biến kia: chúng có thể cùng phụ thuộc vào một nguyên nhân khác.

### Sơ đồ tư duy

```mermaid
flowchart TD
    A["Phân bố P(X)"] --> B["Lượng tin của sự kiện I(x)"]
    A --> C["Entropy H(X): mức bất định trung bình"]
    D["Có thêm biến Y"] --> E["Entropy có điều kiện H(X|Y)"]
    C --> F["I(X;Y) = H(X) - H(X|Y)"]
    E --> F
    C --> G["Giới hạn mã hóa nguồn không mất mát"]
```

## 9. Thông tin có điều kiện trong cây quyết định và phân tích dữ liệu

Một thuật toán phân loại có thể chọn đặc trưng bằng cách đo xem việc biết đặc trưng ấy giúp giảm entropy của nhãn cần dự đoán bao nhiêu.

Giả sử nhãn `Y` có hai loại kết quả đồng xác suất. Khi chưa biết đặc trưng nào:

\[
H(Y)=1\text{ bit}.
\]

Nếu một thuộc tính `A` xác định chính xác nhãn, ta có `H(Y\mid A)=0`. **Information gain**:

\[
IG(Y;A)=H(Y)-H(Y\mid A)=1\text{ bit}.
\]

Nếu `A` hoàn toàn độc lập với nhãn, thì `IG(Y;A)=0`. Thông tin tương hỗ và information gain ở đây là **cùng ý tưởng**: lượng giảm bất định trung bình về nhãn khi biết thuộc tính.

Đối với một tập dữ liệu thực, ta thường **ước lượng** các xác suất từ số lượng quan sát rồi tính entropy trước/sau khi chia nhóm. Một thuộc tính cho phép chia nhóm quá nhỏ đôi khi trông rất hữu ích chỉ vì trùng hợp trên mẫu huấn luyện; cần đánh giá trên dữ liệu mới và xét nguy cơ overfitting.

Một bài toán vận hành thực tế: khi xem log, ta có thể hỏi “Biết loại lỗi HTTP giúp dự đoán trạng thái tác vụ bị thất bại tới mức nào?”. Entropy có điều kiện và thông tin tương hỗ có thể giúp định lượng quan hệ thống kê. Chúng không tự trả lời nguyên nhân sự cố; vẫn cần dấu thời gian, truy vết, thay đổi triển khai và những bằng chứng khác.

## 10. Phân bố theo từng ký hiệu và cấu trúc theo thời gian

Một lỗi thường gặp là tính entropy của **mỗi ký hiệu riêng lẻ** rồi coi đó là giới hạn nén chính xác cho toàn bộ chuỗi. Nếu các ký hiệu có tương quan, cách tính ấy bỏ qua thông tin có sẵn từ các ký hiệu trước.

Xét hai nguồn bit:

- **Nguồn A:** mỗi bit là 0 hoặc 1 với xác suất 1/2, các bit độc lập.
- **Nguồn B:** bit đầu tiên là 0 hoặc 1 với xác suất 1/2, mọi bit về sau **lặp lại bit đầu tiên**.

Ở một vị trí cố định, cả hai nguồn đều có:

\[
P(X_t=0)=P(X_t=1)=\frac12,\qquad H(X_t)=1\text{ bit}.
\]

Nhưng với một khối `m` bit:

\[
\begin{aligned}
H(X_1,\ldots,X_m)&=m &&\text{(nguồn A)},\\
H(X_1,\ldots,X_m)&=1 &&\text{(nguồn B)}.
\end{aligned}
\]

Ở nguồn B, sau khi biết bit đầu tiên, toàn bộ các bit còn lại **có thể dự đoán chính xác**. Một biểu diễn cho khối có thể lưu bit đầu cùng số lượng lần lặp, với chi phí mô tả số lượng/định dạng; khi `m` đủ lớn, số bit trung bình trên mỗi bit nguồn có thể rất thấp.

Đối với nguồn đủ điều kiện để giới hạn tồn tại, ta có thể xét **tốc độ entropy (entropy rate)**:

\[
\bar H=\lim_{m\to\infty}\frac{H(X_1,\ldots,X_m)}{m}.
\]

Trong hai ví dụ trên, `\bar H_A=1` bit/ký hiệu và `\bar H_B=0` bit/ký hiệu. Đây là sự khác biệt giữa **entropy biên** tại một thời điểm và **mức bất định còn lại trên mỗi ký hiệu của cả chuỗi**.

Điều đó giải thích vì sao thuật toán nén thường khai thác **ngữ cảnh, chuỗi lặp, tính kế tiếp và cấu trúc dữ liệu**, chứ không chỉ đếm tần suất của từng byte.

## 11. Tự tính entropy bằng Python

Đoạn mã dưới đây tính entropy cho một phân bố xác suất rời rạc. Nó bỏ qua những kết quả có xác suất bằng 0 theo quy ước `0\log 0=0` và kiểm tra tổng xác suất.

```python
from math import isfinite, log2


def shannon_entropy(probabilities: list[float]) -> float:
    if not probabilities:
        raise ValueError("Phải có ít nhất một xác suất")
    if any((not isfinite(p)) or p < 0 for p in probabilities):
        raise ValueError("Xác suất phải hữu hạn và không âm")
    if abs(sum(probabilities) - 1.0) > 1e-9:
        raise ValueError("Tổng xác suất phải bằng 1")

    return -sum(p * log2(p) for p in probabilities if p > 0)


print(round(shannon_entropy([0.5, 0.5]), 3))       # 1.000
print(round(shannon_entropy([0.9, 0.1]), 3))       # 0.469
print(round(shannon_entropy([1 / 6] * 6), 3))      # 2.585
print(round(shannon_entropy([0.5, 0.25, 0.125, 0.125]), 3))  # 1.750
```

Hàm sử dụng số thực dấu phẩy động và dung sai kiểm tra tổng xác suất; đây là **mã minh họa nguyên lý**, không phải bộ thư viện số học chính xác cho mọi mô hình xác suất.

### Ước lượng entropy từ dữ liệu quan sát

Nếu có `N` kết quả và loại `x_i` xuất hiện `n_i` lần, ước lượng tần suất thực nghiệm là:

\[
\hat p_i=\frac{n_i}{N},\qquad
\hat H(X)=-\sum_i\hat p_i\log_2\hat p_i.
\]

Ví dụ, 100 lần quan sát trạng thái dịch vụ gồm 50 lần A, 25 lần B, 13 lần C và 12 lần D sẽ cho ước lượng gần với phân bố minh họa `(1/2,1/4,1/8,1/8)`. Các lần quan sát ít hơn hoặc phân bố không ổn định có thể cho kết quả khác đáng kể.

Điểm quan trọng khi dùng số liệu thật:

1. **Mẫu phải phù hợp với nguồn:** nếu chỉ thu log vào giờ cao điểm thì xác suất tính được có thể không phản ánh cả ngày.
2. **Đủ kích thước mẫu:** sự kiện hiếm có thể không xuất hiện trong mẫu nhỏ; chưa thấy không có nghĩa xác suất thật bằng 0.
3. **Xem xét biến thiên theo thời gian:** xác suất của lỗi mạng có thể thay đổi theo cấu hình, tải và phiên bản phần mềm.
4. **Xác định đơn vị quan sát:** một bản ghi, một yêu cầu, một phiên hay một người dùng có thể mang phân bố rất khác nhau.
5. **Không bỏ qua phụ thuộc:** entropy của mã sự kiện riêng lẻ khác entropy của cả chuỗi nếu sự kiện xảy ra theo cụm hoặc phụ thuộc trạng thái trước.

Ước lượng thay tần suất trực tiếp vào công thức còn có thể bị **thiên lệch trên mẫu hữu hạn**, nhất là khi có nhiều kết quả hiếm. Với bài toán nghiêm túc, nên xét khoảng bất định, phương pháp làm trơn hoặc bộ ước lượng chuyên dụng phù hợp với giả định dữ liệu.

## 12. Shannon entropy, số bit và tính an toàn thông tin

“Entropy” được dùng trong nhiều ngữ cảnh, dễ tạo nhầm lẫn.

### 12.1. Entropy không phải độ dài byte của một thông điệp

Một ký tự được lưu bằng 8 bit trong một định dạng cụ thể có thể mang ít hơn 8 bit entropy nếu có thể đoán tốt từ ngữ cảnh. Ngược lại, một kết quả có surprisal 10 bit vẫn có thể được lưu trong một trường dữ liệu ngắn nếu hệ thống đã quy ước ký hiệu kết quả đó; **surprisal** không phải chiều dài của riêng mã cố định chứa nó.

Độ dài mã thực tế còn tùy yêu cầu giải mã duy nhất, lượng dữ liệu, chi phí header và việc các kết quả khác cũng phải có mã.

### 12.2. Entropy không đo độ đúng hoặc ý nghĩa của thông điệp

Một câu sai hoàn toàn có thể hiếm gặp và có lượng tin tự thân cao theo một phân bố ngôn ngữ. Một thông báo cảnh báo quan trọng có thể lặp đi lặp lại và dễ dự đoán, nhưng vẫn cực kỳ có ích cho vận hành. Lý thuyết Shannon chủ yếu định lượng **bất định thống kê của nguồn ký hiệu**, không đánh giá tính đúng sai, độ tin cậy của người nói hay giá trị thực tế của nội dung.

### 12.3. Entropy Shannon khác các thước đo dùng trong bảo mật

Trong bảo mật, khả năng đoán được một bí mật thường phụ thuộc vào **xác suất lớn nhất của một lựa chọn**, chứ không chỉ vào entropy trung bình.

Một đại lượng thường dùng là **min-entropy**:

\[
H_{\infty}(X)=-\log_2\left(\max_x P(X=x)\right).
\]

Với biến có hai kết quả xác suất `0,9` và `0,1`:

- Entropy Shannon `H(X)\approx0,469` bit.
- Min-entropy `H_\infty(X)=-\log_2 0,9\approx0,152` bit.

Hai đại lượng trả lời **những câu hỏi khác nhau**. Khi đánh giá bí mật hoặc bộ sinh số ngẫu nhiên cho mục đích an toàn, không nên chỉ nhìn Shannon entropy rồi kết luận “khó đoán” hay “đủ an toàn”. Cần mô hình hóa cách tạo bí mật và năng lực của đối tượng tấn công.

### 12.4. Đừng áp dụng máy móc công thức rời rạc cho tín hiệu liên tục

Trong bài này, các công thức chính áp dụng cho **biến ngẫu nhiên rời rạc**. Với biến liên tục có hàm mật độ xác suất, người ta dùng **differential entropy** với những tính chất khác: giá trị có thể âm và phụ thuộc cách chọn đơn vị/tỷ lệ. Không thể xem nó như “số bit tối thiểu để lưu chính xác một số thực” vì số thực liên tục trong mô hình toán học có vô số giá trị.

Để biểu diễn tín hiệu vật lý trong máy tính, cần xác định cách **lấy mẫu và lượng tử hóa**, độ chính xác mục tiêu và mô hình nhiễu; entropy của các mã lượng tử hóa khi đó thuộc bài toán rời rạc.

## 13. Những nhầm lẫn thường gặp

| Nhầm lẫn | Vì sao chưa đúng? | Cách hiểu đúng |
| --- | --- | --- |
| “Sự kiện hiếm có entropy cao.” | Entropy là đại lượng của **phân bố nguồn**, không phải một sự kiện đơn lẻ. | Sự kiện hiếm có **surprisal** cao; entropy là trung bình surprisal. |
| “Có nhiều giá trị hơn thì entropy chắc chắn cao hơn.” | Phân bố có thể cực kỳ thiên lệch. | Giữ số khả năng và phân bố xác suất trong phép so sánh. |
| “Entropy càng cao thì thông điệp càng quan trọng.” | Entropy không đo giá trị, ý nghĩa hay độ đúng. | Phân biệt bất định thống kê với giá trị nghiệp vụ. |
| “Entropy 1,75 bit nghĩa là lưu mỗi thông điệp bằng 1,75 bit.” | Bộ nhớ và mã vật lý dùng số bit nguyên, có chi phí cấu trúc. | 1,75 là **độ dài trung bình** khả thi trong bối cảnh mã phù hợp. |
| “Biết thêm một biến lúc nào cũng giảm bất định ở từng trường hợp.” | Một giá trị quan sát riêng lẻ có thể làm phân bố điều kiện khó đoán hơn. | `H(X\mid Y)\le H(X)` là phát biểu **trên trung bình**. |
| “Biết phân bố từng byte là đủ để đánh giá nén cả file.” | Các byte có thể phụ thuộc nhau theo thời gian/vị trí. | Phân tích entropy kết hợp, entropy có điều kiện hoặc entropy rate. |
| “Tần suất trong mẫu nhỏ là xác suất thật.” | Dữ liệu có sai số lấy mẫu, lựa chọn mẫu và biến động theo thời gian. | Xem `\hat p` là ước lượng kèm giả định và mức bất định. |
| “Thông tin tương hỗ cao chứng minh quan hệ nhân quả.” | Hai biến có thể cùng phụ thuộc một nguyên nhân khác. | Mutual information đo **quan hệ thống kê**, không chứng minh nhân quả. |

## 14. Bài tập thực hành có lời giải gợi ý

Hãy thử tính trước khi xem gợi ý.

**Bài 1 — Tung đồng xu lệch.** Cho `P(N)=3/4`, `P(S)=1/4`. Tính lượng tin khi ra N, khi ra S và entropy của đồng xu. So sánh entropy với đồng xu công bằng.

**Bài 2 — Bốn trạng thái.** Biến `X` nhận A, B, C, D với xác suất lần lượt `1/2,1/4,1/8,1/8`. Tìm một mã nhị phân prefix có độ dài trung bình bằng entropy và giải thích vì sao mã cố định 2 bit/ký hiệu kém hiệu quả hơn về **độ dài trung bình**.

**Bài 3 — Dự đoán lỗi.** Một dịch vụ thành công trong 80% yêu cầu và thất bại trong 20%. Nếu chỉ quan tâm nhãn thành công/thất bại, entropy bao nhiêu bit/yêu cầu? Thất bại riêng lẻ mang bao nhiêu bit surprisal? Tại sao không được lấy surprisal của thất bại làm entropy nguồn?

**Bài 4 — Có điều kiện.** Hai bit `X` và `Y` công bằng, nhưng luôn bằng nhau. Tính `H(X)`, `H(Y)`, `H(X,Y)`, `H(X\mid Y)` và `I(X;Y)`.

**Bài 5 — Chuỗi phụ thuộc.** Một chuỗi 100 bit được tạo bằng cách chọn bit đầu công bằng rồi lặp lại bit đó 99 lần. Hỏi mỗi vị trí có entropy bao nhiêu? Entropy của cả chuỗi 100 bit bao nhiêu? Giải thích vì sao nhân entropy một vị trí với 100 cho kết quả sai.

**Bài 6 — Phân tích log.** Bạn có 10.000 bản ghi trạng thái dịch vụ từ một ngày và thấy chỉ 1 lỗi nghiêm trọng. Hãy liệt kê ít nhất ba câu hỏi về cách thu thập dữ liệu trước khi dùng `1/10.000` làm xác suất lỗi dự báo cho ngày mai.

### Gợi ý đối chiếu

**Bài 1.** `I(N)=-\log_2(3/4)\approx0,415` bit; `I(S)=-\log_2(1/4)=2` bit.

\[
H(X)=-\frac34\log_2\frac34-\frac14\log_2\frac14
\approx0{,}811\text{ bit}.
\]

Entropy thấp hơn 1 bit của đồng xu công bằng vì có một kết quả được ưu tiên.

**Bài 2.** Một mã phù hợp: A = `0`, B = `10`, C = `110`, D = `111`; độ dài trung bình `1{,}75` bit/ký hiệu, trong khi mã cố định `00,01,10,11` cần 2 bit/ký hiệu. Cả hai đều cho phép giải mã nếu quy tắc đã được thỏa thuận.

**Bài 3.**

\[
H(X)=-(0{,}8\log_2 0{,}8+0{,}2\log_2 0{,}2)
\approx0{,}722\text{ bit/yêu cầu}.
\]

Surprisal của một lần thất bại `-\log_2(0{,}2)\approx2{,}322` bit; nó chỉ là thông tin của sự kiện thất bại, phải tính cả những yêu cầu thành công với trọng số 0,8 để có entropy trung bình.

**Bài 4.** `H(X)=H(Y)=1`, `H(X,Y)=1`, `H(X\mid Y)=0`, `I(X;Y)=1` bit. Cặp chỉ có hai kết quả `(0,0)` và `(1,1)` đồng xác suất.

**Bài 5.** Tại mỗi vị trí `t`, `H(X_t)=1` bit. Cả chuỗi chỉ có hai khả năng là 100 số 0 hoặc 100 số 1, đồng xác suất, nên `H(X_1,\ldots,X_{100})=1` bit. Công thức nhân 100 chỉ hợp lệ với những ký hiệu độc lập theo giả định tương ứng.

**Bài 6.** Có thể hỏi: log có ghi đủ mọi yêu cầu hay chỉ một phần? Các bản ghi có độc lập hay một sự cố tạo ra nhiều lỗi liên tiếp? Hệ thống, tải, phiên bản và thời điểm ngày mai có giống ngày trước không? “Lỗi nghiêm trọng” được xác định theo quy tắc nào? Có lỗi bị bỏ sót hoặc nhóm nào không được ghi log không? Những câu hỏi đó giúp đánh giá **phân bố và khả năng suy rộng**, thay vì chỉ dùng một tần suất quan sát.

## 15. Danh sách tự kiểm khi sử dụng entropy

Trước khi áp dụng công thức vào một bài toán dữ liệu hoặc thiết kế chương trình, hãy tự hỏi:

1. **Biến ngẫu nhiên là gì?** Một thông điệp, một byte, một lần đo hay một chuỗi sự kiện?
2. **Tập kết quả có xác định không?** Các kết quả có phân biệt và bao phủ mọi khả năng liên quan không?
3. **Xác suất lấy từ đâu?** Từ giả định, mô hình hoặc dữ liệu quan sát? Chúng có hợp lệ và cộng thành 1 không?
4. **Tôi cần surprisal hay entropy?** Tôi đang đánh giá một sự kiện xảy ra hay toàn bộ nguồn trước khi biết kết quả?
5. **Tôi đã nêu đúng đơn vị chưa?** Bit trên một sự kiện, một ký hiệu hay một khối?
6. **Các kết quả có độc lập không?** Nếu có tương quan, đã xét entropy có điều kiện hoặc của cả chuỗi chưa?
7. **Có thêm thông tin ngữ cảnh không?** Biến nào làm giảm bất định, và mức giảm trung bình là bao nhiêu?
8. **Đây là giới hạn lý thuyết hay dung lượng thực tế?** Đã xét định dạng, header, độ dài khối và chi phí nén chưa?
9. **Kết luận có vượt quá phạm vi công thức không?** Entropy không tự chứng minh giá trị, chất lượng dự đoán, nhân quả hoặc mức bảo mật.

Lượng tin tự thân `I(x)` trả lời **“biết sự kiện cụ thể này xảy ra bất ngờ đến đâu?”**. Entropy `H(X)` trả lời **“trước khi quan sát, trung bình ta bất định đến đâu về kết quả?”**. Entropy có điều kiện `H(X\mid Y)` và thông tin tương hỗ `I(X;Y)` cho biết **việc biết thêm dữ liệu giúp giảm bất định trung bình bao nhiêu**. Hiểu rõ ba cấp độ này là nền tảng để phân tích nguồn dữ liệu, chọn cách mã hóa, nén thông tin và xây dựng thuật toán dựa trên bằng chứng thống kê.
