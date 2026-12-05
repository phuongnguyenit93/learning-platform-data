# Giới hạn của việc mã hóa đối tượng bằng chuỗi hữu hạn

Trong chương **Lực lượng và vô hạn**, bài học này phân tích giới hạn toán học của việc biểu diễn đối tượng bằng chuỗi hữu hạn ký hiệu. Một máy tính lưu trữ chương trình, dữ liệu và mô tả bằng những chuỗi có độ dài hữu hạn trên một bảng chữ cái hữu hạn. Điều đó tạo ra một giới hạn quan trọng: chỉ có đếm được nhiều chuỗi hữu hạn, trong khi có những tập đối tượng không đếm được, chẳng hạn tập số thực. Vì vậy, không thể gán một mã hữu hạn chính xác và phân biệt được cho mọi đối tượng thuộc một tập không đếm được.

Bài học thuộc mô-đun `COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS`. Mô-đun xây nền tảng toán học cho khoa học máy tính qua logic, tập hợp, quan hệ, hàm, chứng minh, quy nạp và toán rời rạc; đồng thời rèn khả năng lập luận về tính đúng đắn, phân tích tăng trưởng thuật toán và mô hình hóa vấn đề bằng ký hiệu, cấu trúc toán học. Kết quả về lực lượng giúp hiểu giới hạn của biểu diễn dữ liệu, chương trình hữu hạn, số có thể tính được, độ chính xác hữu hạn và sự khác nhau giữa mô tả một đối tượng với xấp xỉ đối tượng đó.

Sau bài học, người học có thể:

- Mô hình hóa một bộ mã hóa bằng hàm từ tập đối tượng sang tập chuỗi hữu hạn.
- Chứng minh tập tất cả chuỗi hữu hạn trên bảng chữ cái hữu hạn là đếm được.
- Phân biệt tập hữu hạn, tập đếm được và tập không đếm được.
- Giải thích vì sao không thể mã hóa đơn ánh mọi số thực bằng chuỗi hữu hạn trên một bảng chữ cái hữu hạn.
- Dùng lập luận đường chéo Cantor để chứng minh một số tập chuỗi vô hạn hoặc tập số thực là không đếm được.
- Phân biệt mô tả hữu hạn, chương trình sinh đối tượng, biểu diễn chính xác và biểu diễn xấp xỉ.
- Hiểu vì sao chỉ có đếm được nhiều chương trình hữu hạn và số thực tính được, dù tập số thực là không đếm được.
- Nhận diện những giới hạn này khi thiết kế định dạng dữ liệu, thuật toán và hệ thống số.

## 1. Đối tượng, mã và phép giải mã

Giả sử `X` là tập các đối tượng cần biểu diễn, còn `Σ` là một bảng chữ cái hữu hạn, chẳng hạn:

\[
\Sigma=\{0,1\}
\]

hoặc tập các ký tự ASCII được chọn. Ký hiệu `Σ*` là tập tất cả chuỗi hữu hạn trên `Σ`, bao gồm chuỗi rỗng `ε`.

Một bộ mã hóa chính xác có thể được mô hình hóa bằng hàm:

\[
enc:X\to\Sigma^*.
\]

Nếu cần khôi phục chính xác đối tượng từ mã, hai đối tượng khác nhau phải có mã khác nhau:

\[
enc(x)=enc(y)\Rightarrow x=y.
\]

Đó là điều kiện **đơn ánh**. Nếu `enc` không đơn ánh, có hai đối tượng khác nhau cùng mã; chỉ nhìn vào mã sẽ không thể xác định duy nhất đối tượng ban đầu.

Ta cũng có thể mô hình hóa bộ giải mã bằng hàm:

\[
dec:\Sigma^*\rightharpoonup X,
\]

trong đó ký hiệu mũi tên một phần cho biết không phải chuỗi nào cũng cần là mã hợp lệ. Với mọi đối tượng được mã hóa, cần có:

\[
dec(enc(x))=x.
\]

Điều kiện này cũng buộc `enc` phải đơn ánh: nếu `enc(x)=enc(y)`, áp dụng `dec` hai vế sẽ cho `x=y`.

Nếu một chuỗi chỉ mô tả gần đúng đối tượng, hoặc nhiều đối tượng được xem là cùng một kết quả, ta đang xét một phép biểu diễn mất thông tin hoặc một quan hệ tương đương trên đối tượng. Khi đó không thể mặc nhiên coi mã là phép mã hóa chính xác từng đối tượng.

## 2. Tập chuỗi hữu hạn là đếm được

Một tập được gọi là **đếm được** nếu nó hữu hạn hoặc có thể liệt kê thành một dãy hữu hạn hay vô hạn đếm được. Một tập vô hạn đếm được có thể đặt các phần tử tương ứng một-một với các số tự nhiên `0,1,2,...`.

Giả sử bảng chữ cái `Σ` có `k` ký hiệu, với `1≤k<∞`. Xét các chuỗi theo độ dài:

\[
\Sigma^*=\bigcup_{n=0}^{\infty}\Sigma^n.
\]

Ở đây `Σ⁰={ε}` chỉ có một chuỗi rỗng. Với mỗi độ dài `n`, số chuỗi là:

\[
|\Sigma^n|=k^n.
\]

Vì `k` hữu hạn, mỗi tập `Σⁿ` là hữu hạn. Tập `Σ*` là hợp đếm được của các tập hữu hạn, nên `Σ*` là đếm được.

Có thể hình dung cách liệt kê như sau:

1. Liệt kê chuỗi rỗng `ε`.
2. Liệt kê tất cả chuỗi có độ dài 1.
3. Liệt kê tất cả chuỗi có độ dài 2.
4. Tiếp tục với độ dài 3, 4 và tăng dần.

Trong mỗi độ dài, chọn một thứ tự cố định, chẳng hạn thứ tự từ điển. Mỗi chuỗi hữu hạn sẽ xuất hiện ở một nhóm độ dài cụ thể và ở một vị trí hữu hạn trong nhóm đó. Vì vậy, ta có thể đánh số tất cả chuỗi bằng các số tự nhiên.

### Ví dụ với bảng chữ cái nhị phân

Với `Σ={0,1}`, các chuỗi đầu tiên theo độ dài là:

| Độ dài | Các chuỗi |
|---:|---|
| 0 | `ε` |
| 1 | `0`, `1` |
| 2 | `00`, `01`, `10`, `11` |
| 3 | `000`, `001`, `010`, `011`, `100`, `101`, `110`, `111` |

Ở độ dài `n`, có `2ⁿ` chuỗi. Tổng số chuỗi là:

\[
1+2+2^2+2^3+\cdots
\]

Tổng này không hữu hạn, nhưng các chuỗi vẫn liệt kê được theo độ dài. Do đó `{0,1}*` là vô hạn đếm được, không phải không đếm được.

Kết quả không chỉ đúng với bảng chữ cái nhị phân. Mọi bảng chữ cái hữu hạn, không rỗng đều tạo ra một tập chuỗi hữu hạn đếm được. Thậm chí nếu bảng chữ cái là vô hạn đếm được, `Σ*` vẫn đếm được: với mỗi độ dài hữu hạn `n`, tích Descartes `Σⁿ` đếm được và hợp đếm được của các tập đếm được vẫn đếm được.

## 3. Độ dài mã bị chặn và số lượng mã có thể có

Tập tất cả chuỗi hữu hạn là vô hạn đếm được vì không giới hạn độ dài. Nếu đặt một giới hạn độ dài tối đa `L`, số mã có thể có trở thành hữu hạn.

Với bảng chữ cái có `k` ký hiệu, số chuỗi có độ dài đúng `L` là:

\[
k^L.
\]

Số chuỗi có độ dài không vượt quá `L` là:

\[
\sum_{i=0}^{L}k^i=
\begin{cases}
\dfrac{k^{L+1}-1}{k-1},&k>1,\\
L+1,&k=1.
\end{cases}
\]

Với mã nhị phân có độ dài đúng 8 bit, chỉ có `2⁸=256` mã. Nếu cho phép độ dài từ 0 đến 8 bit, có:

\[
1+2+4+\cdots+256=511
\]

mã khác nhau.

Theo nguyên lý Dirichlet (nguyên lý chuồng bồ câu), nếu cần mã hóa đơn ánh `N` đối tượng khác nhau bằng các chuỗi nhị phân có độ dài đúng `L`, điều kiện cần là:

\[
N\le2^L.
\]

Do đó:

\[
L\ge\lceil\log_2N\rceil.
\]

Đây là cận dưới cho mã có độ dài cố định. Với mã có độ dài thay đổi nhưng không vượt quá `L`, số mã khả dụng lớn hơn vì có nhiều độ dài; khi đó phải dùng tổng `1+2+...+2^L` để tính số khả năng. Dù chọn cách nào, nếu tập đối tượng hữu hạn lớn hơn số mã có thể có thì chắc chắn có ít nhất hai đối tượng phải dùng chung một mã.

## 4. Hệ quả: chỉ đếm được nhiều đối tượng có mã hữu hạn

Vì `Σ*` là đếm được, nếu tồn tại một phép mã hóa đơn ánh:

\[
enc:X\hookrightarrow\Sigma^*,
\]

thì `X` phải là tập hữu hạn hoặc vô hạn đếm được. Không thể có phép đơn ánh từ một tập không đếm được vào một tập đếm được.

Ta có thể phát biểu theo chiều giải mã: nếu một bộ giải mã cố định nhận chuỗi hữu hạn và mỗi chuỗi hợp lệ chỉ xác định một đối tượng, thì tập đối tượng mà bộ giải mã có thể tạo ra là ảnh của một tập con của `Σ*`. Ảnh của tập đếm được vẫn đếm được. Vì vậy, một bộ giải mã cố định không thể tạo ra mọi phần tử của một tập không đếm được.

Kết luận này không phụ thuộc vào việc mã có dài hay phức tạp đến đâu. Cho phép mã dài tùy ý nhưng vẫn yêu cầu mỗi mã là một chuỗi hữu hạn chỉ tạo ra thêm nhiều mã trong một tập đếm được. Không có cách chọn độ dài hữu hạn nào biến tập chuỗi hữu hạn thành không đếm được.

## 5. Tập số thực không đếm được

Tập số thực `ℝ` là không đếm được. Ta chứng minh một tập con của nó, khoảng `(0,1)`, đã không đếm được bằng lập luận đường chéo Cantor.

Giả sử ngược lại rằng mọi số thực trong `(0,1)` có thể liệt kê thành một dãy:

\[
x_1,x_2,x_3,\ldots
\]

Viết mỗi số ở dạng khai triển thập phân không kết thúc bằng vô hạn chữ số 9. Có thể biểu diễn:

\[
x_i=0.d_{i1}d_{i2}d_{i3}\ldots
\]

trong đó `dᵢⱼ` là chữ số thập phân ở vị trí `j` của số thứ `i`.

Xây dựng số mới:

\[
y=0.c_1c_2c_3\ldots
\]

với:

\[
c_i=
\begin{cases}
1,&d_{ii}\ne1,\\
2,&d_{ii}=1.
\end{cases}
\]

Mỗi chữ số `cᵢ` chỉ là 1 hoặc 2, nên `y` là một số thực trong `(0,1)` và khai triển của nó không có vấn đề kết thúc bằng vô hạn chữ số 9.

Với mọi `i`, chữ số thứ `i` của `y` khác chữ số thứ `i` của `xᵢ`. Vì vậy `y≠xᵢ` với mọi `i`. Số `y` thuộc `(0,1)` nhưng không xuất hiện trong danh sách, mâu thuẫn với giả thiết danh sách chứa mọi số trong khoảng.

Do đó `(0,1)` và vì thế `ℝ` là không đếm được.

## 6. Không thể mã hóa chính xác mọi số thực bằng chuỗi hữu hạn

Giả sử có một bộ mã hóa đơn ánh từ tập số thực vào chuỗi hữu hạn nhị phân:

\[
enc:\mathbb R\to\{0,1\}^*.
\]

Vì `{0,1}*` là đếm được, tính đơn ánh sẽ buộc `ℝ` đếm được. Nhưng ta đã chứng minh `ℝ` không đếm được. Đây là mâu thuẫn.

Vậy:

\[
\boxed{\text{Không tồn tại mã hóa đơn ánh }
\mathbb R\to\{0,1\}^*.}
\]

Nói bằng lời, không thể gán cho mỗi số thực một chuỗi bit hữu hạn sao cho mọi số thực có mã riêng và từ mã có thể khôi phục chính xác số đó.

Điều này vẫn đúng nếu dùng bảng chữ cái hữu hạn khác, như các chữ số thập phân, ký tự Unicode hoặc một bộ ký hiệu hữu hạn. Thay đổi bảng chữ cái hữu hạn chỉ thay đổi cách biểu diễn, không thay đổi lực lượng của tập tất cả chuỗi hữu hạn.

### Vì sao biểu diễn thập phân hữu hạn không đủ?

Các số thập phân hữu hạn như `0.5`, `2.75` có thể viết bằng chuỗi hữu hạn. Một số hữu tỉ bất kỳ cũng có thể được biểu diễn bằng một cặp số nguyên hữu hạn, chẳng hạn `p/q` với `q≠0`.

Nhưng nhiều số thực có khai triển thập phân vô hạn không tuần hoàn, như `√2` và `π`. Khai triển đầy đủ của chúng cần vô hạn chữ số. Một chuỗi hữu hạn không thể chứa toàn bộ khai triển đó theo cách viết trực tiếp từng chữ số.

Điều này không có nghĩa `√2` hay `π` không thể có mô tả hữu hạn. Ta có thể mô tả `√2` là nghiệm dương duy nhất của phương trình `x²=2`, hoặc mô tả `π` bằng một định nghĩa toán học hay chương trình tính xấp xỉ. Đây là mô tả sinh ra hoặc xác định đối tượng, không phải khai triển thập phân hữu hạn liệt kê mọi chữ số của nó.

## 7. Mô tả hữu hạn không đồng nghĩa mọi đối tượng đều mô tả được

Một đối tượng có cấu trúc vô hạn vẫn có thể được xác định bằng một mô tả hữu hạn. Ví dụ:

- `√2` được xác định bằng phương trình `x²=2` cùng điều kiện `x>0`.
- Dãy `1,1,1,...` được mô tả bằng quy tắc “mọi phần tử đều bằng 1”.
- Tập số chẵn được mô tả bằng `{2n | n∈ℤ}`.
- Một chương trình có thể sinh vô hạn phần tử theo một quy tắc hữu hạn.

Những ví dụ này không mâu thuẫn với giới hạn lực lượng. Tập tất cả mô tả hữu hạn vẫn chỉ đếm được. Chúng chỉ cho thấy một số đối tượng vô hạn thuộc tập đối tượng có thể được mô tả hữu hạn.

Đối với một bộ giải mã cố định, mỗi chuỗi hữu hạn hợp lệ phải xác định một đối tượng hoặc một kết quả theo quy tắc đã định. Vì chỉ có đếm được nhiều chuỗi, chỉ có đếm được nhiều đối tượng có thể được mô tả theo cách đó. Trong một tập không đếm được, chắc chắn có những đối tượng không có mô tả hữu hạn theo ngôn ngữ mã hóa đang xét.

## 8. Chương trình hữu hạn và số có thể tính được

Một chương trình máy tính thông thường là một chuỗi hữu hạn ký hiệu trong một ngôn ngữ lập trình. Với một bảng chữ cái hữu hạn hoặc đếm được, tập tất cả chương trình hữu hạn là đếm được.

Mỗi chương trình có thể tính một hàm, sinh một dãy hoặc xác định một số thực theo một quy ước tính toán cụ thể. Do chỉ có đếm được nhiều chương trình, chỉ có đếm được nhiều đối tượng được xác định bởi các chương trình như vậy.

Một **số thực tính được** thường được hiểu là số thực mà tồn tại thuật toán hữu hạn có thể tạo ra xấp xỉ hữu tỉ với sai số nhỏ tùy ý, khi được cung cấp độ chính xác yêu cầu. Vì mỗi thuật toán là một chuỗi hữu hạn, tập số thực tính được là đếm được.

Trong khi đó, tập số thực là không đếm được. Vì một tập đếm được không thể chứa toàn bộ tập không đếm được, tồn tại vô hạn không đếm được các số thực không tính được theo mô hình tính toán này.

Điều đó không cho biết một số thực cụ thể bất kỳ có tính được hay không. Nó là kết quả về lực lượng: số lượng số thực không tính được lớn hơn rất nhiều so với số lượng số thực có thể được xác định bằng chương trình hữu hạn.

## 9. Tập hữu tỉ, đại số và các đối tượng có mô tả hữu hạn

Không phải mọi tập số quan trọng đều không đếm được. Một số tập vô hạn có thể mã hóa bằng chuỗi hữu hạn vì chúng đếm được.

### 9.1. Số tự nhiên, số nguyên và số hữu tỉ

Các tập `ℕ` và `ℤ` là đếm được. Tập số hữu tỉ `ℚ` cũng đếm được vì mỗi số hữu tỉ có thể biểu diễn bằng một cặp số nguyên `(p,q)` với `q≠0`, sau đó có thể liệt kê các cặp theo thứ tự phù hợp.

Có nhiều cặp biểu diễn cùng một số hữu tỉ, chẳng hạn `1/2=2/4`. Ta có thể chọn dạng tối giản với mẫu dương để có biểu diễn chuẩn duy nhất. Dù không chuẩn hóa, tập các cặp số nguyên vẫn đếm được nên tập các giá trị hữu tỉ là đếm được.

### 9.2. Số đại số

Một số thực được gọi là **đại số** nếu nó là nghiệm của một đa thức khác không có hệ số nguyên. Có đếm được nhiều đa thức với hệ số nguyên hữu hạn, vì mỗi đa thức được mô tả bằng một dãy hữu hạn số nguyên. Mỗi đa thức khác không chỉ có hữu hạn nghiệm phức. Hợp đếm được của các tập nghiệm hữu hạn là đếm được.

Do đó tập số đại số là đếm được. Các số như `√2` là số đại số và có mô tả hữu hạn bằng đa thức `x²-2=0` cùng điều kiện chọn nghiệm phù hợp.

### 9.3. Số siêu việt

Số thực không đại số được gọi là số siêu việt. Vì số đại số đếm được còn `ℝ` không đếm được, tập số siêu việt là không đếm được. Điều này cho thấy phần lớn số thực theo nghĩa lực lượng là siêu việt, dù nhiều hằng số quen thuộc có mô tả ngắn.

## 10. Chuỗi vô hạn khác với chuỗi hữu hạn

Một điểm quan trọng là:

- Tập tất cả chuỗi **hữu hạn** trên bảng chữ cái hữu hạn là đếm được.
- Tập tất cả chuỗi **vô hạn** trên bảng chữ cái có ít nhất hai ký hiệu là không đếm được.

Với bảng chữ cái nhị phân, tập chuỗi vô hạn là:

\[
\{0,1\}^{\mathbb N}.
\]

Mỗi phần tử là một dãy vô hạn `b₀b₁b₂...`. Ta chứng minh tập này không đếm được bằng đường chéo Cantor.

Giả sử các chuỗi vô hạn được liệt kê:

\[
s_0,s_1,s_2,\ldots
\]

trong đó `sᵢ` có ký hiệu thứ `j` là `sᵢ(j)`. Xây dựng chuỗi `t` bằng:

\[
t(i)=1-s_i(i).
\]

Chuỗi `t` khác `sᵢ` tại vị trí `i` với mọi `i`. Vì thế `t` không nằm trong danh sách, mâu thuẫn. Vậy tập chuỗi nhị phân vô hạn không đếm được.

Một số thực có thể được liên hệ với một chuỗi chữ số vô hạn. Nhưng nếu muốn lưu tất cả chữ số chính xác, ta cần một đối tượng vô hạn hoặc một quy tắc hữu hạn xác định các chữ số. Chỉ lưu một số lượng chữ số hữu hạn là lưu một xấp xỉ, không phải toàn bộ chuỗi vô hạn.

## 11. Mô tả, sinh, lưu trữ và xấp xỉ

Khi nói một đối tượng “được mã hóa”, cần xác định chính xác mục tiêu:

| Mục tiêu | Ý nghĩa | Ví dụ |
|---|---|---|
| Lưu trực tiếp | Ghi toàn bộ biểu diễn trong chuỗi hữu hạn | Số nguyên `12345` |
| Mô tả bằng quy tắc | Chuỗi hữu hạn chỉ định một quy tắc xác định đối tượng | “Nghiệm dương của `x²=2`” |
| Sinh theo yêu cầu | Chương trình hữu hạn tạo từng phần của đối tượng khi cần | Chương trình sinh các số nguyên tố |
| Xấp xỉ | Lưu một giá trị gần đúng với sai số hoặc độ chính xác quy định | `π ≈ 3.14159` |
| Tham chiếu bên ngoài | Chuỗi là khóa để truy xuất dữ liệu ở nơi khác | URI, ID trong cơ sở dữ liệu |

Các mục tiêu này không tương đương nhau. Một chương trình sinh các chữ số của `π` không lưu tất cả chữ số của `π`; nó lưu một quy tắc cho phép tính thêm chữ số. Một số thập phân hữu hạn gần `π` là xấp xỉ, không bằng `π` chính xác. Một ID trong cơ sở dữ liệu chỉ xác định đối tượng khi kết hợp với cơ sở dữ liệu và quy tắc tra cứu.

Nếu tham chiếu ngoài được dùng, thông tin đầy đủ để nhận diện đối tượng gồm cả mã lẫn môi trường bên ngoài. Không thể quy toàn bộ thông tin đó cho riêng chuỗi ID.

## 12. Giới hạn của độ chính xác hữu hạn trong máy tính

Máy tính lưu trữ một lượng bit hữu hạn trong mỗi vùng nhớ hữu hạn. Một định dạng số dấu phẩy động có độ dài cố định chỉ biểu diễn được hữu hạn mẫu bit, nên chỉ có hữu hạn giá trị khác nhau trong định dạng đó.

Ví dụ, một định dạng có `b` bit tổng cộng có tối đa `2ᵇ` mẫu bit. Một số mẫu có thể được dành cho giá trị đặc biệt, nhưng tổng số biểu diễn vẫn hữu hạn. Trong khi đó, tập số thực trong bất kỳ khoảng có độ dài dương nào là không đếm được. Do vậy, số thực dấu phẩy động chỉ là một tập con hữu hạn của các giá trị có thể có trong mô hình toán học.

Hệ quả:

- Không thể biểu diễn chính xác mọi số thực bằng một định dạng số có độ dài cố định.
- Các phép tính dấu phẩy động có thể làm tròn, tràn số hoặc mất độ chính xác.
- Tăng số bit làm tăng số giá trị có thể biểu diễn nhưng với mỗi độ dài hữu hạn, số giá trị vẫn hữu hạn.
- Biểu diễn độ chính xác tùy ý có thể tăng độ dài theo yêu cầu, nhưng mỗi kết quả lưu tại một thời điểm vẫn dùng một chuỗi hữu hạn; nó không tạo ra mã hữu hạn chính xác cho mọi số thực.

Đây là giới hạn về lực lượng, không chỉ là hạn chế của một chuẩn phần cứng cụ thể.

## 13. Giới hạn khi mã hóa toàn bộ chương trình và dữ liệu

Vì tập chương trình hữu hạn là đếm được, không thể có một chương trình hữu hạn riêng biệt cho mỗi hàm tùy ý trên một miền không đếm được nếu yêu cầu tất cả hàm đều được mô tả chính xác bằng chương trình.

Tập tất cả hàm từ `ℕ` đến `{0,1}` tương đương với tập tất cả chuỗi nhị phân vô hạn. Tập này không đếm được, trong khi tập chương trình hữu hạn đếm được. Vì vậy, tồn tại các hàm từ số tự nhiên sang bit không được tính bởi bất kỳ chương trình nào trong mô hình đã chọn.

Kết quả này không nói rằng mọi dữ liệu thực tế đều cần một chương trình riêng. Nhiều đối tượng có thể được mô tả bằng cùng một chương trình cùng tham số hữu hạn, hoặc được sinh từ dữ liệu đầu vào. Tuy nhiên, toàn bộ mô tả vẫn thuộc một tập đếm được nếu mọi thành phần mô tả đều là chuỗi hữu hạn trên bảng chữ cái đếm được.

## 14. Những giới hạn của kết luận và các trường hợp cần nêu rõ

Kết luận “không thể mã hóa mọi đối tượng bằng chuỗi hữu hạn” cần được hiểu đúng phạm vi.

**Thứ nhất, đối tượng phải được xác định chính xác.** Nếu nhiều đối tượng được xem là tương đương hoặc chỉ cần xấp xỉ, ta đang mã hóa lớp tương đương hoặc kết quả gần đúng, không phải từng đối tượng ban đầu.

**Thứ hai, bộ giải mã phải cố định.** Nếu chuỗi được diễn giải dựa trên một cơ sở dữ liệu, thiết bị, khóa bí mật hoặc trạng thái bên ngoài, thì ngữ cảnh đó là một phần của cơ chế giải mã. Một mã ngắn có thể tham chiếu đến dữ liệu lớn, nhưng bản thân mã không chứa toàn bộ dữ liệu.

**Thứ ba, ngôn ngữ mã hóa phải có bảng chữ cái hữu hạn hoặc đếm được.** Đây là điều kiện để tập chuỗi hữu hạn đếm được. Nếu cho phép mỗi “ký hiệu” là một phần tử tùy ý của một tập không đếm được, thì một chuỗi chỉ có một ký hiệu đã có thể mã hóa nhiều khả năng không đếm được. Nhưng đó không còn là mô hình ký hiệu hữu hạn thông thường của máy tính số.

**Thứ tư, chuỗi vô hạn không phải chuỗi hữu hạn.** Một luồng bit vô hạn có thể chứa thông tin không đếm được, nhưng không thể được lưu trọn vẹn trong một đối tượng hữu hạn. Một thuật toán có thể tạo luồng theo thời gian; điều đó chỉ tạo ra luồng cụ thể theo quy tắc của thuật toán, không cho phép chương trình hữu hạn tạo mọi luồng vô hạn.

## 15. Quy trình đánh giá một tuyên bố về mã hóa

Khi gặp tuyên bố rằng một loại đối tượng có thể được mã hóa bằng chuỗi hữu hạn, hãy kiểm tra:

1. **Xác định tập đối tượng:** đối tượng là số nguyên, số hữu tỉ, số thực, chương trình, hàm hay cấu trúc khác?
2. **Xác định bảng chữ cái:** tập ký hiệu dùng để tạo mã là hữu hạn, đếm được hay không đếm được?
3. **Xác định độ dài:** mã có độ dài cố định, bị chặn hay là chuỗi hữu hạn với độ dài tùy ý?
4. **Xác định yêu cầu chính xác:** cần khôi phục đúng đối tượng, mô tả quy tắc, tạo xấp xỉ hay chỉ tham chiếu đến dữ liệu ngoài?
5. **Xác định phép giải mã:** mỗi mã hợp lệ có xác định một đối tượng duy nhất theo một quy tắc cố định không?
6. **So sánh lực lượng:** tập mã có đủ lực lượng để có ánh xạ đơn ánh từ tập đối tượng hay không?
7. **Nêu giới hạn:** nếu không thể mã hóa toàn bộ tập, xác định tập con nào có thể mã hóa, chẳng hạn các đối tượng hữu tỉ, đại số hoặc tính được.

Trước khi kết luận, hãy tự hỏi:

- Tập chuỗi đang xét có đếm được không?
- Tập đối tượng cần mã hóa có đếm được không?
- Mã có khôi phục chính xác đối tượng hay chỉ mô tả hoặc xấp xỉ?
- Có thông tin bên ngoài nào đang được ngầm dùng không?
- Đang xét chuỗi hữu hạn hay chuỗi vô hạn?
- Một ví dụ về đối tượng có mô tả ngắn có bị nhầm thành kết luận rằng mọi đối tượng đều có mô tả ngắn không?

## 16. Ghi nhớ

- Với bảng chữ cái hữu hạn không rỗng, tập tất cả chuỗi hữu hạn `Σ*` là vô hạn đếm được.
- Nếu mã hóa chính xác cần khôi phục từng đối tượng, bộ mã hóa phải đơn ánh.
- Không có ánh xạ đơn ánh từ một tập không đếm được vào tập chuỗi hữu hạn đếm được.
- Tập số thực và tập chuỗi nhị phân vô hạn là không đếm được; vì vậy không thể mã hóa chính xác tất cả chúng bằng chuỗi hữu hạn.
- Chỉ có đếm được nhiều chương trình hữu hạn, số thực tính được và đối tượng có mô tả hữu hạn theo một ngôn ngữ cố định.
- Một đối tượng vô hạn vẫn có thể có mô tả hữu hạn, nhưng không phải mọi đối tượng trong một tập không đếm được đều có mô tả như vậy.
- Mô tả bằng quy tắc, sinh theo yêu cầu, tham chiếu bên ngoài và xấp xỉ là những mục tiêu khác với lưu trữ chính xác toàn bộ đối tượng.
- Độ dài hữu hạn và độ chính xác hữu hạn đặt ra giới hạn về số giá trị có thể biểu diễn trong máy tính.
