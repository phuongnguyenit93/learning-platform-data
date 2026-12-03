# Mô hình word-RAM và giới hạn kích thước từ máy

Khi phân tích thời gian và bộ nhớ của một thuật toán, ta cần xác định một phép toán cơ bản tốn bao nhiêu chi phí. Cùng một đoạn mã có thể được đánh giá rất khác nhau tùy theo mô hình tính toán: mô hình có thể xem phép cộng số nguyên là một thao tác đơn vị, hoặc tính chi phí theo số bit phải xử lý. **Mô hình word-RAM** (*word Random Access Machine*) là một mô hình phổ biến để phân tích thuật toán trên máy tính có bộ nhớ truy cập ngẫu nhiên và dữ liệu được xử lý theo từng từ máy.

Trong module `COMPUTER_SCIENCE_ALGORITHM_ANALYSIS`, mô hình chi phí là nền tảng để phân tích thời gian, bộ nhớ, ký pháp tiệm cận, hệ thức truy hồi, chi phí I/O và kết quả đo thực nghiệm. Mô hình word-RAM giúp ta ước lượng số thao tác trên các giá trị có kích thước phù hợp với một từ máy. Tuy nhiên, mọi kết luận đều phụ thuộc vào độ rộng từ và tập phép toán được mô hình cho phép.

## 1. Vì sao cần mô hình tính chi phí?

Đếm số dòng lệnh hoặc số câu lệnh trong chương trình thường không phản ánh đúng lượng công việc. Một câu lệnh có thể thực hiện một phép cộng đơn giản, trong khi câu lệnh khác có thể nhân hai số nguyên rất lớn hoặc duyệt qua hàng triệu phần tử.

Mô hình tính chi phí quy định:

- Máy tính trừu tượng có những thành phần nào, chẳng hạn thanh ghi và bộ nhớ.
- Những phép toán nào được xem là thao tác cơ bản.
- Mỗi thao tác cơ bản có chi phí bao nhiêu.
- Dữ liệu được biểu diễn và truy cập như thế nào.

Sau khi chọn mô hình, ta có thể đếm số thao tác theo kích thước đầu vào rồi dùng ký pháp tiệm cận để mô tả tốc độ tăng trưởng. Một mô hình phù hợp cần đủ đơn giản để phân tích, đồng thời giữ lại những đặc điểm quan trọng đối với loại thuật toán đang xét.

Ví dụ, nếu thuật toán tìm kiếm trên một mảng gồm `n` số nguyên mà mỗi số vừa trong một từ máy, ta có thể đếm số lần đọc phần tử, so sánh và cập nhật chỉ số. Nếu mỗi số có hàng triệu bit, giả định mỗi phép so sánh tốn một thao tác sẽ che khuất phần lớn chi phí thực tế.

## 2. Mô hình word-RAM là gì?

Word-RAM mô tả một máy tính trừu tượng có bộ nhớ gồm các ô, mỗi ô chứa một **từ máy** (*machine word*) rộng `w` bit. Các ô được đánh địa chỉ và có thể được truy cập trực tiếp. Mô hình thường giả định một số thao tác trên một từ máy được thực hiện trong thời gian hằng số.

Các thành phần chính gồm:

- **Từ máy:** Đơn vị dữ liệu có độ rộng `w` bit.
- **Bộ nhớ truy cập ngẫu nhiên:** Một ô nhớ có thể được đọc hoặc ghi bằng địa chỉ của nó với chi phí hằng số trong mô hình.
- **Phép toán trên từ:** Các phép toán số học, so sánh, logic bit hoặc dịch bit được quy định trong biến thể mô hình đang dùng.
- **Thanh ghi và biến:** Mỗi giá trị đang xử lý thường chiếm một hoặc một số hữu hạn từ máy.

Một thuật toán Word-RAM thường được phân tích bằng số thao tác trên từ máy và số từ bộ nhớ sử dụng. Nếu thuật toán thực hiện `T(n)` thao tác cơ bản trên đầu vào kích thước `n`, ta gọi `T(n)` là thời gian chạy theo mô hình word-RAM. Nếu thuật toán dùng `S(n)` ô nhớ, bộ nhớ phụ là `S(n)` từ máy.

### 2.1. Những thao tác thường được tính là đơn vị

Tùy biến thể, tập thao tác cơ bản có thể gồm:

| Nhóm thao tác | Ví dụ | Cách tính thường gặp |
|---|---|---|
| Số học | Cộng, trừ, nhân, chia, chia lấy dư | Một thao tác nếu toán hạng và kết quả nằm trong một từ, khi phép toán thuộc tập được hỗ trợ |
| So sánh | `=`, `<`, `≤`, `>` | Một thao tác trên các từ |
| Logic bit | AND, OR, XOR, NOT | Một thao tác trên các từ |
| Dịch bit | Dịch trái hoặc phải | Một thao tác trong các biến thể cho phép |
| Truy cập bộ nhớ | Đọc hoặc ghi một ô theo địa chỉ | Một thao tác ngẫu nhiên |
| Điều khiển | Rẽ nhánh, gán, tăng chỉ số | Thường được tính là hằng số |

Không có một danh sách duy nhất áp dụng cho mọi định nghĩa word-RAM. Một số biến thể cho phép nhân hoặc chia trong tập thao tác đơn vị; biến thể khác giới hạn tập phép toán. Vì vậy, khi trích dẫn hoặc sử dụng kết quả phân tích, cần nêu rõ mô hình đã giả định những thao tác nào.

### 2.2. Truy cập ngẫu nhiên không có nghĩa là mọi truy cập đều giống nhau trên máy thật

Trong mô hình, đọc ô nhớ theo địa chỉ được tính là `O(1)`, dù địa chỉ đó ở gần hay xa ô vừa truy cập. Máy tính thực tế có nhiều tầng bộ nhớ: thanh ghi, cache, RAM và thiết bị lưu trữ. Truy cập cache có thể nhanh hơn truy cập RAM; truy cập dữ liệu trên đĩa hoặc qua mạng có chi phí khác hẳn.

Word-RAM trừu tượng hóa những khác biệt này để tập trung vào số thao tác. Khi thuật toán chịu ảnh hưởng lớn bởi cache miss, truyền dữ liệu hoặc truy cập đĩa, cần dùng thêm mô hình cache hoặc mô hình I/O để phân tích phù hợp hơn.

## 3. Độ rộng từ máy `w` bit

Một từ máy có `w` bit nên có `2^w` mẫu bit khác nhau. Nếu diễn giải theo số nguyên không dấu, một từ có thể biểu diễn các giá trị:

\[
0,1,\ldots,2^w-1.
\]

Nếu dùng biểu diễn số nguyên có dấu theo bù hai, miền giá trị thông thường là:

\[
-2^{w-1},\ldots,2^{w-1}-1.
\]

Độ rộng `w` quyết định những giá trị nào có thể được lưu trong một từ, chỉ số nào có thể dùng làm địa chỉ và phép toán nào có thể thực hiện trực tiếp trên một từ.

### 3.1. Giới hạn biểu diễn số nguyên

Để lưu một số nguyên không âm không vượt quá `U` trong một từ không dấu, cần:

\[
2^w-1\ge U
\quad\Longleftrightarrow\quad
w\ge \lceil\log_2(U+1)\rceil.
\]

Ví dụ, để biểu diễn mọi số nguyên từ `0` đến `1.000.000`, cần ít nhất `20` bit vì `2^19 < 1.000.001 ≤ 2^20`.

Với số nguyên có dấu, phải tính cả bit dấu và miền biểu diễn cụ thể. Nếu cần biểu diễn mọi số trong đoạn `[-M, M]` bằng bù hai, một điều kiện đủ là:

\[
w\ge 1+\lceil\log_2(M+1)\rceil.
\]

Nếu một giá trị cần nhiều hơn `w` bit, nó phải được lưu bằng nhiều từ máy hoặc một cấu trúc dữ liệu khác. Khi đó, thao tác trên giá trị ấy có thể cần nhiều thao tác từ máy.

### 3.2. Giới hạn đánh địa chỉ bộ nhớ

Nếu địa chỉ bộ nhớ được biểu diễn bằng một từ `w` bit, có tối đa `2^w` địa chỉ khác nhau trong mô hình. Để đánh địa chỉ `n` ô nhớ, cần:

\[
n\le 2^w
\quad\Longleftrightarrow\quad
w\ge \lceil\log_2 n\rceil.
\]

Đây là một lý do quan trọng khiến các phân tích word-RAM thường giả định:

\[
w=\Omega(\log n),
\]

trong đó `n` là kích thước đầu vào được đo theo số từ hoặc số phần tử cần đánh địa chỉ. Một giả định phổ biến hơn trong phân tích thuật toán là `w = Θ(log n)`: từ máy đủ rộng để chứa địa chỉ và các giá trị có kích thước đa thức theo `n`, nhưng không tăng nhanh hơn mức cần thiết.

Giả định này giúp mô hình hóa máy có thể lưu trữ và truy cập toàn bộ đầu vào. Nếu `w` nhỏ hơn `log₂ n`, một địa chỉ đơn từ không đủ để phân biệt tất cả `n` ô nhớ; khi đó cần thay đổi cách biểu diễn địa chỉ hoặc mô hình.

### 3.3. Từ máy lý thuyết và từ máy phần cứng

Trong máy tính phổ thông, độ rộng từ thường gắn với kiến trúc và kiểu dữ liệu nền tảng, ví dụ `32` hoặc `64` bit. Trong phân tích tiệm cận, `w` có thể được xem là một tham số thay đổi theo kích thước bài toán.

Hai cách nhìn này phục vụ hai mục tiêu khác nhau:

| Khía cạnh | Word-RAM lý thuyết | Phần cứng thực tế |
|---|---|---|
| Độ rộng từ | Thường là tham số `w`, hay giả định `Θ(log n)` | Thường cố định theo kiến trúc |
| Dung lượng địa chỉ | Mô hình hóa bằng `2^w` địa chỉ | Phụ thuộc không gian địa chỉ và hệ điều hành |
| Chi phí thao tác | Theo quy tắc trừu tượng, thường là đơn vị | Phụ thuộc lệnh, vi kiến trúc và dữ liệu |
| Bộ nhớ | Thường đo bằng số từ | Có giới hạn dung lượng, cache và băng thông |

Không nên suy ra rằng máy 64 bit có thể cấp phát hoặc truy cập mọi địa chỉ trong không gian lý thuyết `2^64` byte. Phần cứng, hệ điều hành, cấu hình tiến trình và dung lượng bộ nhớ vật lý đều đặt ra những giới hạn riêng.

## 4. Vì sao giả định kích thước từ ảnh hưởng đến kết quả phân tích?

Khi `w = Θ(log n)`, một từ máy có thể chứa chỉ số của một phần tử trong đầu vào kích thước `n`, cũng như các số nguyên có giá trị đa thức theo `n` nếu hằng số trong giới hạn phù hợp. Do đó, nhiều thao tác trên chỉ số và khóa có thể được tính là hằng số.

Tuy nhiên, nếu dữ liệu có độ dài `b` bit lớn hơn `w`, không thể mặc nhiên tính mọi phép toán trên dữ liệu đó là `O(1)`. Số từ cần để biểu diễn một giá trị `b` bit xấp xỉ:

\[
k=\left\lceil\frac{b}{w}\right\rceil.
\]

Khi `b` lớn hơn `w`, phép đọc, so sánh hoặc số học có thể phải xử lý nhiều từ. Mô hình word-RAM vì vậy cần được dùng cùng với giả định rõ ràng về độ dài các giá trị.

### 4.1. Độ phức tạp theo số từ và theo số bit

Hai cách đo phổ biến là:

- **Độ phức tạp theo từ:** Đếm số thao tác trên các từ máy và số từ bộ nhớ.
- **Độ phức tạp theo bit:** Đếm số thao tác bit hoặc số bit bộ nhớ cần thiết.

Nếu thuật toán dùng `S(n)` từ và mỗi từ rộng `w` bit, lượng dữ liệu bộ nhớ tương ứng là:

\[
S_{bit}(n)=S(n)\cdot w\quad\text{bit}.
\]

Đây là lượng bit của các từ đã cấp phát; cấu trúc thực tế có thể còn cần bit phụ cho căn chỉnh, metadata hoặc quản lý bộ nhớ.

Nếu `w = Θ(log n)`, một thuật toán dùng `O(n)` từ có thể tương ứng với `O(n log n)` bit. Vì thế, phát biểu “bộ nhớ `O(n)`” cần nêu đơn vị đang dùng: số từ hay số bit.

### 4.2. Ví dụ phép cộng số nguyên lớn

Giả sử hai số nguyên có `b` bit và được lưu thành `k = ⌈b/w⌉` từ. Phép cộng phải đi qua các từ để cộng từng phần và truyền bit nhớ (*carry*). Trong cách cộng thông thường, số thao tác từ máy là `O(k)`, tương ứng với `O(⌈b/w⌉)`.

Nếu `b ≤ w`, cả hai số vừa trong một từ và phép cộng có thể được tính là một thao tác trong mô hình word-RAM chuẩn có hỗ trợ phép cộng. Nếu `b` tăng theo kích thước đầu vào, chi phí không còn là hằng số theo `b`.

Tương tự, phép nhân hai số `b` bit không thể mặc nhiên tính là một thao tác đơn vị khi chúng chiếm nhiều từ. Với phép nhân kiểu phổ thông trên `k` từ, số phép toán từ có thể là `O(k^2)`. Các thuật toán nhân nhanh có thể cải thiện cận này, nhưng vẫn phải tính theo độ dài dữ liệu và mô hình phép toán đã chọn.

## 5. Tràn số và ngữ nghĩa phép toán

Một từ chỉ chứa được hữu hạn bit. Khi kết quả phép toán vượt miền biểu diễn, hệ thống có thể xử lý theo những quy tắc khác nhau tùy ngôn ngữ, kiểu dữ liệu và kiến trúc:

- Số học không dấu có thể được định nghĩa theo modulo `2^w` trong nhiều môi trường.
- Một số ngôn ngữ hoặc kiểu số có dấu có thể quy định hành vi tràn khác nhau; không nên giả định mọi nền tảng đều tự động quay vòng.
- Một số thư viện dùng số nguyên độ dài tùy ý, tự động mở rộng sang nhiều từ.
- Một số môi trường có thể báo lỗi hoặc yêu cầu lập trình viên kiểm tra trước phép tính.

Ví dụ, nếu một bộ đếm không dấu `w` bit được tính theo modulo `2^w`, sau giá trị `2^w - 1`, phép tăng thêm một cho kết quả `0`. Điều đó có thể làm sai điều kiện dừng hoặc chỉ số mảng nếu thuật toán không dự liệu.

Khi chứng minh tính đúng đắn, cần bảo đảm mọi phép tính nằm trong miền biểu diễn đã giả định, hoặc mô tả chính xác hành vi tràn và chứng minh thuật toán vẫn đúng dưới hành vi đó. Khi phân tích chi phí, nếu dùng số nguyên nhiều từ, cần tính cả số thao tác phụ thuộc vào số từ.

## 6. Ví dụ phân tích theo mô hình word-RAM

### 6.1. Tính tổng một mảng số nguyên một từ

Cho mảng `A` có `n` phần tử, mỗi phần tử vừa trong một từ máy. Giả sử tổng cũng nằm trong miền biểu diễn của một từ.

```text
ARRAY-SUM(A, n):
    total = 0
    for i = 0 to n - 1:
        total = total + A[i]
    return total
```

Mỗi vòng lặp thực hiện một lần đọc `A[i]`, một phép cộng, một số phép gán hoặc tăng chỉ số và một lần kiểm tra điều kiện. Mỗi thao tác có chi phí hằng số trong mô hình, và vòng lặp chạy `n` lần. Do đó:

\[
T(n)=\Theta(n)\text{ thao tác từ}.
\]

Thuật toán chỉ cần một số cố định biến phụ, nên dùng `Θ(1)` từ bộ nhớ phụ, ngoài `n` từ lưu mảng đầu vào. Nếu tổng có thể vượt quá một từ, giả định về bộ tích lũy không còn đúng; cần dùng nhiều từ hoặc chứng minh giới hạn giá trị đủ nhỏ.

### 6.2. Tìm kiếm nhị phân

Với mảng đã sắp xếp gồm `n` khóa, mỗi khóa vừa trong một từ và các chỉ số cũng vừa trong một từ, tìm kiếm nhị phân thực hiện `O(log n)` vòng lặp. Mỗi vòng có một số cố định phép tính chỉ số, so sánh và truy cập mảng. Theo word-RAM:

\[
T(n)=O(\log n)\text{ thao tác từ}.
\]

Nếu mỗi khóa có `b` bit và cần `k = ⌈b/w⌉` từ, phép so sánh hai khóa có thể tốn `O(k)` thao tác từ. Khi đó, cận thời gian tổng quát trở thành `O(k log n)` nếu các thao tác khác vẫn tốn hằng số. Ví dụ này cho thấy kích thước từ của khóa có thể làm thay đổi kết quả phân tích.

### 6.3. Lưu trữ một dãy số nguyên lớn

Giả sử cần lưu `n` số nguyên, mỗi số có tối đa `b` bit. Mỗi số cần `⌈b/w⌉` từ, do đó lượng bộ nhớ dữ liệu là:

\[
S(n,b)=\Theta\left(n\left\lceil\frac{b}{w}\right\rceil\right)\text{ từ}.
\]

Nếu `b ≤ w`, mỗi số dùng một từ và dãy cần `Θ(n)` từ. Nếu `b` lớn hơn nhiều so với `w`, bộ nhớ tăng theo số từ cần để biểu diễn từng số. Chỉ ghi `O(n)` từ trong trường hợp thứ hai sẽ đánh giá thiếu dung lượng.

## 7. Khi nào word-RAM là mô hình phù hợp?

Word-RAM hữu ích khi thuật toán chủ yếu thao tác trên số nguyên, chỉ số, con trỏ, khóa hoặc bitset có kích thước không vượt quá một số từ máy nhỏ. Nó đặc biệt phù hợp với nhiều cấu trúc dữ liệu và thuật toán trên mảng, cây, đồ thị có nhãn hoặc chỉ số vừa trong từ.

Nên cân nhắc mô hình khác hoặc bổ sung phân tích khi:

| Tình huống | Mô hình hoặc phân tích bổ sung | Lý do |
|---|---|---|
| Số nguyên có hàng nghìn hoặc hàng triệu bit | Mô hình bit hoặc phân tích số học nhiều độ chính xác | Chi phí phụ thuộc vào độ dài bit |
| Dữ liệu lớn hơn RAM | Mô hình I/O hoặc mô hình ngoài bộ nhớ | Số lần truyền khối dữ liệu là chi phí chính |
| Truy cập bộ nhớ có tính cục bộ quan trọng | Mô hình cache hoặc phân tích cache miss | Truy cập tuần tự và ngẫu nhiên có chi phí khác nhau |
| Thuật toán chạy song song | Mô hình work-depth hoặc mô hình song song phù hợp | Cần xét tổng công việc và độ sâu thực thi |
| Cần dự đoán thời gian chạy trên thiết bị cụ thể | Đo thực nghiệm và phân tích phần cứng | Tần số, cache, băng thông và trình biên dịch ảnh hưởng kết quả |

Word-RAM không phải mô hình sai khi bỏ qua cache hoặc I/O; nó trả lời một câu hỏi trừu tượng hơn. Nếu câu hỏi nghiên cứu tập trung vào chi phí mà mô hình bỏ qua, cần bổ sung mô hình tương ứng thay vì diễn giải `O(1)` như thời gian thực tế cố định.

## 8. Cách chọn và công bố giả định của mô hình

Khi phân tích một thuật toán bằng word-RAM, hãy nêu rõ các giả định sau:

1. **Kích thước đầu vào:** `n` đo số phần tử, số từ, số đỉnh, số cạnh hay đại lượng nào khác?
2. **Độ rộng từ:** `w` là bao nhiêu hoặc tăng theo `n` như thế nào? Có giả định `w = Θ(log n)` không?
3. **Biểu diễn dữ liệu:** Mỗi khóa, chỉ số và bộ tích lũy chiếm một từ hay nhiều từ?
4. **Tập thao tác đơn vị:** Phép cộng, nhân, chia, so sánh, dịch bit và truy cập bộ nhớ nào được tính là `O(1)`?
5. **Ngữ nghĩa số học:** Phép toán là chính xác trong miền biểu diễn, theo modulo hay dùng số nguyên nhiều độ chính xác?
6. **Đơn vị bộ nhớ:** Kết quả đo bằng từ hay bit? Có tính bộ nhớ đầu vào hay chỉ bộ nhớ phụ?
7. **Chi phí bị trừu tượng hóa:** Cache miss, truyền khối I/O, đồng bộ hoặc giao tiếp mạng có cần phân tích riêng không?

Một mô tả ngắn nhưng rõ có thể là: “Ta dùng word-RAM với từ `w = Θ(log n)` bit; phép cộng, so sánh và truy cập một ô nhớ có chi phí đơn vị; mọi khóa và chỉ số đều vừa trong một từ; không xét chi phí cache và I/O.” Khi giả định này không đúng với dữ liệu thực tế, cần điều chỉnh mô hình hoặc bổ sung phân tích.

## 9. Những nhầm lẫn thường gặp

- **Coi mọi số nguyên đều vừa trong một từ:** Chỉ đúng khi giới hạn giá trị và độ rộng `w` bảo đảm điều đó.
- **Coi mọi phép nhân luôn có chi phí hằng số:** Điều này phụ thuộc vào tập phép toán của mô hình và độ dài toán hạng.
- **Nhầm số từ với số bit:** `S` từ rộng `w` bit chứa `S·w` bit dữ liệu.
- **Cho rằng địa chỉ có thể lớn tùy ý:** Địa chỉ một từ `w` bit chỉ phân biệt tối đa `2^w` vị trí.
- **Bỏ qua tràn số:** Kết quả vượt miền biểu diễn có thể làm thay đổi hành vi thuật toán.
- **Đồng nhất word-RAM với tốc độ máy thật:** Mô hình không tự động phản ánh cache, RAM, ổ đĩa, hệ điều hành hoặc vi kiến trúc.
- **Không nêu biến thể word-RAM:** Kết quả có thể thay đổi nếu tập phép toán đơn vị khác nhau.

## 10. Kết luận

Word-RAM xem bộ nhớ như một dãy ô có thể truy cập trực tiếp, mỗi ô chứa một từ `w` bit, và tính một số thao tác trên từ là chi phí đơn vị. Độ rộng từ giới hạn miền giá trị có thể biểu diễn và số vị trí có thể đánh địa chỉ. Vì vậy, giả định về `w`, cách lưu dữ liệu và tập phép toán cơ bản ảnh hưởng trực tiếp đến phân tích thời gian và bộ nhớ.

Khi dữ liệu vừa trong một từ, nhiều phép toán có thể được xem là hằng số trong mô hình. Khi giá trị lớn hơn `w` bit, cần tính số từ cần thiết và chi phí xử lý nhiều từ; với dữ liệu ngoài RAM hoặc chịu ảnh hưởng của cache, cần bổ sung mô hình I/O hoặc cache. Một phân tích tốt luôn công bố rõ các giả định đó để người đọc biết kết luận áp dụng trong phạm vi nào.
