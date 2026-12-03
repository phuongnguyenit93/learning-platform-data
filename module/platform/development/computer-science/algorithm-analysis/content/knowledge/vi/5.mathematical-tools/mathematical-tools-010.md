# Đổi thứ tự lấy tổng và đếm cùng một tập theo hai cách

Một tổng hữu hạn có thể được tính bằng cách nhóm các số hạng theo nhiều thứ tự khác nhau. Tương tự, một tập đối tượng có thể được đếm bằng cách phân loại theo hàng, theo cột, theo đầu mút hoặc theo một thuộc tính khác. Khi hai cách nhóm cùng mô tả một tập hữu hạn, chúng phải cho cùng một kết quả. Ý tưởng này được gọi là **đếm kép** (*double counting*) và là một công cụ toán học hữu ích để chứng minh đẳng thức, tìm công thức tổng và phân tích số phép toán của thuật toán.

Trong module `COMPUTER_SCIENCE_ALGORITHM_ANALYSIS`, ta cần xác định số thao tác mà thuật toán thực hiện theo kích thước đầu vào. Đếm kép giúp đếm cùng một tập lần lặp theo hai cách, đặc biệt với vòng lặp lồng nhau, đồ thị, ma trận và các cấu trúc có nhiều cách nhìn. Bài học này trình bày nguyên lý, cách đổi thứ tự tổng hữu hạn và cách áp dụng để suy ra cận thời gian.

## 1. Ý tưởng đếm cùng một tập theo hai cách

Giả sử `S` là một tập hữu hạn. Ta muốn xác định số phần tử `|S|`. Có thể đếm trực tiếp từng phần tử, hoặc chia `S` thành các nhóm rời nhau rồi cộng kích thước từng nhóm.

Nếu `S` được chia thành các tập con `S₁, S₂, ..., Sₖ` sao cho:

- Mỗi phần tử của `S` thuộc ít nhất một nhóm.
- Không phần tử nào thuộc hai nhóm khác nhau.

thì:

\[
|S|=\sum_{i=1}^{k}|S_i|.
\]

Đếm kép xuất hiện khi có hai cách phân hoạch hoặc hai cách phân loại cùng đếm các đối tượng của `S`. Ta viết hai tổng khác nhau, mỗi tổng đếm theo một cách, rồi kết luận chúng bằng nhau vì cùng đếm một tập.

Ví dụ, trong một lớp học có một số sinh viên tham gia các câu lạc bộ, ta có thể đếm số lượt sinh viên tham gia bằng cách cộng số thành viên của từng câu lạc bộ. Cũng có thể đếm bằng cách xét từng sinh viên và cộng số câu lạc bộ mà người đó tham gia. Hai tổng bằng nhau vì mỗi lượt tham gia được tính đúng một lần ở cả hai cách. Nếu câu hỏi là số sinh viên khác nhau, phải xử lý trường hợp một người tham gia nhiều câu lạc bộ; số lượt tham gia và số người không nhất thiết bằng nhau.

## 2. Hàm chỉ thị: biến phép đếm thành tổng

Một cách viết chính xác và tiện dụng là dùng **hàm chỉ thị** (*indicator function*). Với một mệnh đề `P`, định nghĩa:

\[
\mathbf{1}_{P}=\begin{cases}
1 & \text{nếu }P\text{ đúng},\\
0 & \text{nếu }P\text{ sai}.
\end{cases}
\]

Nếu `S` là tập hữu hạn và `P(x)` là thuộc tính cần đếm, số phần tử thỏa mãn thuộc tính đó là:

\[
|\{x\in S:P(x)\}|=\sum_{x\in S}\mathbf{1}_{P(x)}.
\]

Mỗi phần tử đóng góp `1` nếu thỏa mãn điều kiện và đóng góp `0` nếu không. Nhờ vậy, một câu hỏi đếm có thể được viết thành tổng, rồi đổi cách nhóm các số hạng để tìm công thức khác dễ tính hơn.

Với tập các cặp `S` gồm những cặp `(i,j)` thỏa mãn điều kiện `P(i,j)`, ta có:

\[
|S|=\sum_i\sum_j\mathbf{1}_{P(i,j)}.
\]

Ta cũng có thể cố định `j` trước và cộng theo `i`:

\[
|S|=\sum_j\sum_i\mathbf{1}_{P(i,j)}.
\]

Hai biểu thức đếm cùng tập cặp. Sự khác nhau chỉ nằm ở thứ tự nhóm các cặp theo tọa độ thứ nhất hay tọa độ thứ hai.

## 3. Đổi thứ tự tổng hữu hạn

Với hai tập chỉ số hữu hạn `I` và `J`, cùng một mảng giá trị `aᵢⱼ` có thể được cộng theo hàng hoặc theo cột:

\[
\sum_{i\in I}\sum_{j\in J}a_{ij}
=
\sum_{j\in J}\sum_{i\in I}a_{ij}.
\]

Đẳng thức đúng vì cả hai vế đều cộng mọi phần tử `aᵢⱼ` đúng một lần. Với tổng hữu hạn, phép cộng có tính kết hợp và giao hoán nên ta có thể đổi thứ tự nhóm các số hạng.

### 3.1. Ví dụ với ma trận

Cho ma trận `A` có `r` hàng và `c` cột. Tổng tất cả phần tử có thể viết theo tổng từng hàng:

\[
\sum_{i=1}^{r}\left(\sum_{j=1}^{c}a_{ij}\right).
\]

Hoặc viết theo tổng từng cột:

\[
\sum_{j=1}^{c}\left(\sum_{i=1}^{r}a_{ij}\right).
\]

Hai biểu thức bằng nhau vì mỗi ô `(i,j)` được cộng đúng một lần. Nếu `aᵢⱼ` là `1` khi ô đó khác `0` và là `0` khi ô đó bằng `0`, tổng này chính là số phần tử khác `0` của ma trận. Ta có thể đếm số phần tử khác `0` bằng cách cộng số lượng trong từng hàng hoặc từng cột.

### 3.2. Khi miền chỉ số phụ thuộc vào chỉ số bên ngoài

Trong nhiều bài toán, giới hạn của tổng trong phụ thuộc vào biến bên ngoài. Khi đó, đổi thứ tự tổng cần đổi cả miền chỉ số.

Xét tập cặp:

\[
S=\{(i,j):1\le i\le j\le n\}.
\]

Nếu cố định `i`, `j` chạy từ `i` đến `n`, nên:

\[
|S|=\sum_{i=1}^{n}(n-i+1).
\]

Nếu cố định `j`, `i` chạy từ `1` đến `j`, nên:

\[
|S|=\sum_{j=1}^{n}j.
\]

Hai tổng đếm cùng tập cặp `S`, do đó:

\[
\sum_{i=1}^{n}(n-i+1)
=\sum_{j=1}^{n}j
=\frac{n(n+1)}{2}.
\]

Đây là ví dụ quan trọng: khi đổi thứ tự, không thể chỉ đổi vị trí hai dấu tổng mà giữ nguyên giới hạn cũ. Phải mô tả lại chính xác tập chỉ số đang được duyệt.

### 3.3. Công thức tổng quát cho miền chỉ số

Với một tập cặp hữu hạn `S`, đặt:

\[
J_i=\{j:(i,j)\in S\},\qquad
I_j=\{i:(i,j)\in S\}.
\]

Khi đó:

\[
\sum_i\sum_{j\in J_i}a_{ij}
=\sum_j\sum_{i\in I_j}a_{ij}.
\]

Vế trái nhóm các cặp theo giá trị `i`; vế phải nhóm theo `j`. Cách viết này giúp tránh nhầm lẫn khi miền là tam giác, hình thang hoặc một vùng chỉ số bất quy tắc.

## 4. Các ví dụ đếm kép trong toán rời rạc

### 4.1. Đếm các cặp chỉ số với `i < j`

Có bao nhiêu cặp `(i,j)` thỏa mãn `1 ≤ i < j ≤ n`?

**Cách 1: chọn `i` trước.** Với mỗi `i`, có `n-i` lựa chọn cho `j`:

\[
\sum_{i=1}^{n-1}(n-i)=\frac{n(n-1)}{2}.
\]

**Cách 2: chọn `j` trước.** Với mỗi `j`, có `j-1` lựa chọn cho `i`:

\[
\sum_{j=2}^{n}(j-1)=\frac{n(n-1)}{2}.
\]

Hai cách đều cho `n(n-1)/2`, cũng là số cách chọn hai phần tử khác nhau từ `n` phần tử khi không xét thứ tự.

### 4.2. Đếm số tập con theo kích thước

Một tập có `n` phần tử có tổng cộng `2^n` tập con, vì mỗi phần tử có hai lựa chọn: được chọn hoặc không được chọn.

Ta cũng có thể đếm các tập con theo số phần tử của chúng. Có `\binom{n}{k}` tập con kích thước `k`. Cộng theo mọi kích thước từ `0` đến `n`:

\[
\sum_{k=0}^{n}\binom{n}{k}=2^n.
\]

Vế trái đếm các tập con bằng cách nhóm theo kích thước; vế phải đếm bằng cách quyết định độc lập có chọn từng phần tử hay không. Hai vế bằng nhau vì đều đếm tập hợp tất cả các tập con.

### 4.3. Đếm số lần xuất hiện của các quan hệ

Cho hai tập hữu hạn `A` và `B`, cùng một quan hệ `R` giữa phần tử của hai tập. Số cặp có quan hệ có thể đếm theo từng phần tử của `A`:

\[
|R|=\sum_{a\in A}|\{b\in B:(a,b)\in R\}|.
\]

Hoặc đếm theo từng phần tử của `B`:

\[
|R|=\sum_{b\in B}|\{a\in A:(a,b)\in R\}|.
\]

Ví dụ, nếu `A` là danh sách người dùng, `B` là danh sách nhóm và `R` là quan hệ “người dùng thuộc nhóm”, vế thứ nhất cộng số thành viên từng người dùng tham gia; vế thứ hai cộng số người trong từng nhóm. Hai tổng bằng số liên kết người dùng-nhóm.

## 5. Đếm kép trên đồ thị

Đồ thị là một ứng dụng tự nhiên của đếm kép vì mỗi cạnh liên hệ với các đỉnh theo hai đầu mút.

Xét đồ thị vô hướng hữu hạn `G=(V,E)` không có khuyên. Xét tập các **liên thuộc đỉnh-cạnh** (*vertex-edge incidences*):

\[
I=\{(v,e):v\text{ là một đầu mút của }e\}.
\]

Ta đếm `|I|` theo hai cách.

- Cố định đỉnh `v`: số cạnh có đầu mút tại `v` chính là bậc `deg(v)`. Cộng trên mọi đỉnh được `\sum_{v\in V}deg(v)`.
- Cố định cạnh `e`: mỗi cạnh vô hướng có đúng hai đầu mút, nên đóng góp `2`. Cộng trên mọi cạnh được `2|E|`.

Vì hai cách đếm cùng tập liên thuộc:

\[
\boxed{\sum_{v\in V}\deg(v)=2|E|.}
\]

Đây là **định lý bắt tay** (*handshaking lemma*). Nếu đồ thị có khuyên, cần dùng quy ước bậc của khuyên đóng góp `2`; khi đó đẳng thức vẫn đúng nếu bậc được định nghĩa theo quy ước chuẩn này.

### 5.1. Đồ thị hai phía

Với đồ thị hai phía `G=(L\cup R,E)`, mỗi cạnh có đúng một đầu mút ở `L` và một đầu mút ở `R`. Đếm liên thuộc từ phía trái cho:

\[
\sum_{u\in L}\deg(u)=|E|.
\]

Đếm từ phía phải cũng cho:

\[
\sum_{v\in R}\deg(v)=|E|.
\]

Do đó:

\[
\sum_{u\in L}\deg(u)=\sum_{v\in R}\deg(v)=|E|.
\]

Đẳng thức này thường dùng để kiểm tra điều kiện cần trong các bài toán ghép cặp và ghép nối.

## 6. Dùng đếm kép để phân tích thuật toán

Trong phân tích thuật toán, ta thường cần đếm số lần một câu lệnh được thực hiện. Với vòng lặp lồng nhau, số lần lặp chính là số phần tử của tập chỉ số. Đếm kép cho phép chọn cách nhóm thuận tiện nhất để tìm công thức hoặc cận.

### 6.1. Vòng lặp tam giác

Xét mã giả:

```text
for i = 1 to n:
    for j = i to n:
        process(i, j)
```

Mỗi lần gọi `process(i,j)` tương ứng với một cặp trong tập:

\[
S=\{(i,j):1\le i\le j\le n\}.
\]

Đếm theo `i`, tổng số lần gọi là:

\[
\sum_{i=1}^{n}(n-i+1).
\]

Đếm theo `j`, tổng số lần gọi cũng là:

\[
\sum_{j=1}^{n}j=\frac{n(n+1)}{2}.
\]

Nếu mỗi lần `process` tốn `Θ(1)`, tổng thời gian là:

\[
T(n)=\Theta(n^2).
\]

Đếm kép vừa cho công thức chính xác số lần lặp, vừa giúp chứng minh cận tiệm cận. Khi `n` lớn, `n(n+1)/2` có bậc `n²`.

### 6.2. Đổi thứ tự vòng lặp trên hình chữ nhật

Xét hai vòng lặp:

```text
for i = 1 to r:
    for j = 1 to c:
        process(i, j)
```

Tập lần gọi là tất cả cặp `(i,j)` với `1≤i≤r` và `1≤j≤c`. Có `r c` cặp. Ta cũng có thể mô tả cùng tập bằng cách cho `j` chạy ngoài và `i` chạy trong:

```text
for j = 1 to c:
    for i = 1 to r:
        process(i, j)
```

Hai phiên bản thực hiện đúng `r c` lần gọi nếu phần thân không thay đổi. Tuy nhiên, trên máy thật thứ tự truy cập có thể ảnh hưởng tính cục bộ bộ nhớ. Với ma trận lưu theo hàng, duyệt `j` bên trong thường truy cập các phần tử liên tiếp; đổi thứ tự vòng lặp có thể làm mẫu truy cập kém tuần tự. Số lần lặp bằng nhau không bảo đảm thời gian đồng hồ bằng nhau.

### 6.3. Đếm số lần một phần tử được xử lý

Giả sử một thuật toán duyệt các cặp chỉ số `(i,j)` với `i<j`, rồi cập nhật hai phần tử `A[i]` và `A[j]`. Mỗi cặp tạo ra hai lượt chạm vào phần tử. Tổng số lượt chạm là:

\[
2\binom{n}{2}=n(n-1).
\]

Ta có thể đếm theo cặp, hoặc cố định một phần tử `k` và đếm số cặp chứa `k`. Mỗi phần tử xuất hiện trong `n-1` cặp, nên tổng lượt chạm là:

\[
\sum_{k=1}^{n}(n-1)=n(n-1).
\]

Hai cách kiểm tra chéo cùng một lượng công việc. Nếu mỗi cặp còn thực hiện một số thao tác khác, ta có thể cộng riêng từng loại thao tác để lập hàm chi phí.

## 7. Đổi thứ tự tổng để tìm cận tổng quát

Một tổng lồng nhau đôi khi khó đánh giá theo cách viết ban đầu. Đổi thứ tự có thể làm số hạng trong trở nên đơn giản hoặc cho phép dùng một cận đồng đều.

Ví dụ, xét:

\[
S(n)=\sum_{i=1}^{n}\sum_{j=1}^{i}1.
\]

Tổng trong bằng `i`, do đó:

\[
S(n)=\sum_{i=1}^{n}i=\frac{n(n+1)}{2}=\Theta(n^2).
\]

Ta cũng có thể đổi thứ tự bằng cách đếm các cặp `1≤j≤i≤n` theo `j` trước. Với mỗi `j`, `i` chạy từ `j` đến `n`, có `n-j+1` lựa chọn:

\[
S(n)=\sum_{j=1}^{n}(n-j+1).
\]

Hai cách viết cho cùng kết quả. Cách thứ hai có thể thuận tiện nếu bài toán cần xét số lần mỗi `j` xuất hiện, thay vì số lần mỗi `i` xuất hiện.

### 7.1. Khi mỗi đối tượng có chi phí khác nhau

Nếu mỗi cặp `(i,j)` có chi phí `cᵢⱼ`, tổng chi phí là:

\[
C=\sum_i\sum_{j\in J_i}c_{ij}
=\sum_j\sum_{i\in I_j}c_{ij}.
\]

Đếm số cặp chưa đủ nếu chi phí mỗi cặp không giống nhau. Tuy vậy, đổi thứ tự tổng vẫn hợp lệ vì ta đang cộng cùng tập các chi phí. Để tìm cận, có thể dùng:

\[
C\le |S|\cdot c_{max}
\]

nếu mọi chi phí đều không âm và `c_max` là cận trên của chi phí mỗi đối tượng. Nếu chi phí phụ thuộc vào `i` hoặc `j`, hãy giữ trọng số đó trong tổng hoặc nhóm các đối tượng có chi phí tương đương.

## 8. Các điều kiện cần chú ý khi đổi thứ tự

Đổi thứ tự tổng hữu hạn thường đơn giản, nhưng cần kiểm tra một số điểm để tránh sai lầm.

1. **Cùng miền chỉ số:** Viết tập các cặp hoặc bộ chỉ số mà tổng đang duyệt. Khi đổi thứ tự, mô tả lại miền này chính xác.
2. **Không bỏ sót hoặc đếm lặp:** Mỗi đối tượng phải xuất hiện đúng số lần được yêu cầu. Nếu dùng phân hoạch, các nhóm phải phủ hết tập và rời nhau.
3. **Giữ nguyên trọng số:** Nếu tổng có số hạng `aᵢⱼ`, phải cộng đúng số hạng đó sau khi đổi thứ tự.
4. **Phân biệt tổng hữu hạn và vô hạn:** Với tổng hữu hạn, đổi thứ tự các số hạng là hợp lệ. Với tổng vô hạn, cần điều kiện hội tụ hoặc các điều kiện phù hợp như số hạng không âm; không được tự động áp dụng quy tắc tổng hữu hạn.
5. **Phân biệt đếm thao tác với thứ tự thực thi:** Hai vòng lặp có cùng tập cặp có thể có số lần lặp như nhau nhưng thời gian thực khác do cache, đồng bộ hoặc phụ thuộc dữ liệu.
6. **Kiểm tra quy ước đối tượng:** Trong đồ thị vô hướng, mỗi cạnh có hai đầu mút; trong đồ thị có hướng, cần phân biệt bậc vào và bậc ra. Trong ma trận, một ô có thể bằng `0` hoặc khác `0`; phải định nghĩa chính xác thuộc tính đang đếm.

## 9. Quy trình áp dụng đếm kép

Khi gặp một bài toán cần đếm hoặc một tổng lồng nhau, hãy thực hiện:

1. Xác định chính xác đối tượng cần đếm, chẳng hạn cặp chỉ số, liên thuộc đỉnh-cạnh hoặc ô khác `0`.
2. Viết tập đối tượng dưới dạng điều kiện toán học.
3. Chọn cách phân nhóm thứ nhất và đếm số đối tượng trong mỗi nhóm.
4. Chọn cách phân nhóm thứ hai, thường cố định một tọa độ hoặc một thuộc tính khác.
5. Viết hai tổng và xác nhận mỗi đối tượng được tính đúng một lần ở cả hai vế.
6. Rút gọn tổng để thu được công thức chính xác hoặc cận tiệm cận.
7. Nếu dùng kết quả để phân tích thuật toán, nhân số đối tượng với chi phí xử lý tương ứng và nêu rõ mô hình chi phí.

Đối với một vòng lặp lồng nhau, bước quan trọng nhất là viết tập các bộ chỉ số. Khi tập đó đã rõ, việc đổi thứ tự tổng trở thành việc chọn cách đếm thuận tiện hơn.

## 10. Những lỗi thường gặp

- **Đổi vị trí hai dấu tổng nhưng không đổi giới hạn:** Điều này có thể tạo ra một miền chỉ số khác với miền ban đầu.
- **Đếm hai loại đối tượng khác nhau:** Ví dụ, nhầm số lượt tham gia với số người khác nhau khi một người có thể tham gia nhiều nhóm.
- **Bỏ qua đối tượng trùng lặp:** Các nhóm không rời nhau có thể làm một đối tượng bị đếm nhiều lần.
- **Không kiểm tra trường hợp biên:** Chỉ số bắt đầu từ `0` hay `1`, miền rỗng và `n=0` có thể làm công thức sai.
- **Quên trọng số:** Nếu mỗi đối tượng có chi phí khác nhau, chỉ đếm số đối tượng không đủ để tính tổng công việc.
- **Áp dụng tự động cho tổng vô hạn:** Đổi thứ tự tổng vô hạn có thể làm thay đổi kết quả nếu không thỏa điều kiện hội tụ.
- **Suy ra thời gian thực bằng nhau từ số lần lặp bằng nhau:** Thứ tự truy cập bộ nhớ và các chi phí hệ thống có thể khác.

## 11. Kết luận

Đếm kép là cách chứng minh hai biểu thức bằng nhau bằng cách chỉ ra chúng cùng đếm một tập đối tượng hữu hạn theo hai cách phân nhóm. Hàm chỉ thị chuyển điều kiện cần đếm thành tổng; đổi thứ tự tổng giúp nhóm theo tọa độ hoặc thuộc tính thuận tiện hơn. Với miền chỉ số phụ thuộc nhau, phải mô tả lại miền khi đổi thứ tự để không bỏ sót hay đếm lặp.

Trong phân tích thuật toán, kỹ thuật này giúp đếm số lần lặp, số lần truy cập và số thao tác trên đồ thị, ma trận hoặc các cặp chỉ số. Sau khi đếm được số đối tượng, ta kết hợp với chi phí xử lý mỗi đối tượng để suy ra hàm thời gian. Hãy luôn xác định tập đang đếm, quy ước tính và mô hình chi phí trước khi rút ra kết luận tiệm cận.
