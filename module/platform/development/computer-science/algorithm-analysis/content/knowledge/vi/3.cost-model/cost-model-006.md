# Mô hình chi phí bit khi số nguyên có độ dài thay đổi

Khi phân tích thuật toán, ta thường đếm số phép toán cơ bản và xem mỗi phép toán có chi phí hằng số. Giả định này phù hợp với một số mô hình máy tính, nhưng có thể che khuất chi phí thật khi dữ liệu số có độ dài thay đổi. Cộng hai số nguyên vài bit và cộng hai số nguyên hàng triệu bit đều là một phép cộng ở mức mã nguồn, nhưng khối lượng công việc bên trong rất khác nhau.

**Mô hình chi phí bit** đo tài nguyên theo số bit cần xử lý trong biểu diễn nhị phân của dữ liệu. Mô hình này đặc biệt hữu ích khi thuật toán làm việc với số nguyên độ chính xác tùy ý, số lớn, phân số hoặc dữ liệu mà độ dài biểu diễn tăng trong quá trình tính toán. Thay vì chỉ hỏi thuật toán thực hiện bao nhiêu phép toán số học, ta còn hỏi mỗi phép toán xử lý bao nhiêu bit.

Trong học phần phân tích thuật toán, mô hình này bổ sung cho việc phân tích vòng lặp, hệ thức truy hồi, ký pháp tiệm cận và chi phí I/O. Nó giúp đánh giá giải pháp theo kích thước thực của đầu vào, đồng thời chỉ ra khi nào giả định “mỗi phép toán số học tốn thời gian hằng số” không còn phù hợp.

## 1. Vì sao cần đếm số bit?

Một số nguyên có thể được biểu diễn bằng nhiều bit. Với số nguyên không âm khác 0 là `x`, độ dài biểu diễn nhị phân không có các số 0 thừa ở đầu là:

\[
b(x)=\lfloor\log_2 x\rfloor+1.
\]

Quy ước `b(0) = 1`. Với số nguyên có dấu, ta cần thêm quy ước biểu diễn dấu; trong phân tích tiệm cận, một bit dấu không làm thay đổi bậc tăng trưởng. Với `N ≥ 1`, để biểu diễn một số nguyên không âm bất kỳ trong đoạn từ `0` đến `N`, cần tối đa `⌊log₂ N⌋ + 1` bit; nếu `N = 0`, cần một bit theo quy ước trên.

Điểm cần phân biệt là **giá trị số học** và **độ dài biểu diễn**. Số `1.000.000` có giá trị lớn hơn `7`, nhưng chỉ cần khoảng 20 bit để biểu diễn ở dạng nhị phân. Khi phân tích theo kích thước đầu vào, độ dài bit thường là đại lượng phù hợp hơn bản thân giá trị số.

Ví dụ, một thuật toán thực hiện `N` vòng lặp có thể được mô tả là `O(N)` nếu lấy giá trị `N` làm tham số. Nhưng nếu đầu vào chỉ là biểu diễn nhị phân của `N`, độ dài đầu vào là `b = Θ(log N)`, nên `O(N)` tương đương `O(2^b)` theo độ dài đầu vào. Đây là khác biệt lớn: thuật toán tuyến tính theo giá trị có thể là thuật toán mũ theo số bit.

## 2. Mô hình chi phí bit

Trong mô hình bit, ta xem các thao tác cơ bản trên từng bit là đơn vị tính toán. Tùy bài toán, đơn vị này có thể gồm đọc hoặc ghi một bit, kiểm tra một bit, thực hiện phép logic trên bit, hoặc truyền một bit giữa các vị trí biểu diễn. Phân tích thường đếm tổng số thao tác bit cần thiết theo độ dài đầu vào.

Nếu đầu vào chỉ có một số nguyên `N`, kích thước thường là `b(N)` bit. Nếu đầu vào gồm nhiều số nguyên có độ dài khác nhau `b₁, b₂, ..., bₖ`, kích thước dữ liệu số gần với tổng:

\[
L = \sum_{i=1}^{k} b_i,
\]

ngoài các bit dùng để phân tách trường, dấu hoặc lưu metadata của định dạng. Với một mảng gồm `n` số nguyên, không thể mặc định mỗi phần tử có cùng số bit nếu đặc tả không bảo đảm điều đó.

Mô hình bit quan tâm đến chi phí xử lý toàn bộ biểu diễn. Ví dụ, đọc một số nguyên từ luồng đầu vào cần tiếp nhận các bit của nó; ghi một kết quả lớn cũng cần xuất đủ các bit của kết quả. Vì vậy, độ dài đầu vào và đầu ra có thể tạo ra cận dưới cho chi phí I/O của thuật toán.

## 3. Chi phí của các phép toán số học

Giả sử hai toán hạng có độ dài không quá `b` bit và được lưu bằng biểu diễn nhị phân thông thường. Chi phí phụ thuộc vào thuật toán thực hiện phép toán.

| Phép toán | Chi phí bit điển hình | Lý do |
| --- | --- | --- |
| So sánh hai số | `O(b)` | Trong trường hợp tổng quát cần xem xét các bit để xác định số nào lớn hơn hoặc hai số có bằng nhau không. |
| Cộng, trừ | `O(b)` | Cần xử lý lần lượt các vị trí bit và lan truyền bit nhớ hoặc bit mượn. |
| Tăng một đơn vị | `O(b)` trong trường hợp xấu nhất | Bit nhớ có thể lan qua nhiều bit, chẳng hạn khi cộng `1` vào một chuỗi toàn bit `1`. |
| Phép logic AND, OR, XOR | `O(b)` | Thực hiện phép toán trên từng cặp bit tương ứng. |
| Nhân kiểu phổ thông | `O(b²)` | Nhân từng bit của một toán hạng với toán hạng kia rồi cộng các tích riêng. |
| Chia dài kiểu phổ thông | `O(b²)` | Có thể cần thực hiện một số bước tỷ lệ với `b`, mỗi bước so sánh, dịch và trừ các chuỗi dài tỷ lệ với `b`. |

Đây là các cận điển hình cho những thuật toán số học phổ thông. Có thuật toán nhân nhanh hơn phép nhân kiểu phổ thông; vì thế, khi cần mô tả tổng quát, ta có thể ký hiệu `M(b)` là chi phí nhân hai số có độ dài khoảng `b` bit. Chi phí chia cũng có thể được biểu diễn theo chi phí nhân, tùy thuật toán và mô hình được chọn. Khi nêu kết quả, cần nói rõ đang giả định thuật toán số học nào.

Một số trường hợp đặc biệt có chi phí khác. Dịch trái hoặc phải theo một số vị trí cố định có thể được thực hiện bằng cách thay đổi cách tham chiếu đến vùng bit; nếu phải tạo ra một chuỗi kết quả mới, việc sao chép vẫn cần thời gian tỷ lệ với độ dài kết quả. Tương tự, nhân với một hằng số nhỏ có thể rẻ hơn nhân hai số lớn tùy cách cài đặt.

## 4. Ví dụ: cộng hai số nguyên lớn

Giả sử `a` và `b` là hai số nguyên không âm, mỗi số có không quá `k` bit. Cộng nhị phân có thể thực hiện từ bit thấp lên bit cao, giữ bit nhớ sau mỗi vị trí:

```text
addBinary(a, b):
    carry = 0
    result = empty bit sequence
    for each bit position from least significant to most significant:
        read the corresponding bit of each operand (use 0 if absent)
        s = bitA + bitB + carry
        append (s mod 2) to result
        carry = floor(s / 2)
    if carry != 0:
        append carry to result
    reverse result to most-significant-bit-first order
    return result
```

Mỗi vị trí bit cần một số thao tác hằng số. Có tối đa `k` vị trí cần xử lý và có thể phát sinh thêm một bit nhớ ở cuối. Do đó, thời gian là `O(k)` và vùng nhớ chứa kết quả cần `O(k)` bit. Trong trường hợp xấu nhất, bit nhớ có thể lan qua toàn bộ độ dài toán hạng, nên cận tuyến tính là phù hợp.

Ví dụ số học nhỏ:

```text
  0111   (7)
+ 0001   (1)
------
  1000   (8)
```

Ở đây, phép cộng phải xử lý chuỗi bit và lan truyền bit nhớ qua các vị trí. Nếu chỉ đếm đây là một phép cộng, ta sẽ bỏ qua phần công việc tăng theo độ dài biểu diễn.

## 5. Ví dụ: tính tổng từ 1 đến N

Xét bài toán nhận một số nguyên không âm `N` ở dạng nhị phân và trả về:

\[
S = 1+2+\cdots+N = \frac{N(N+1)}{2}.
\]

Gọi `b` là số bit của `N`. Ta so sánh hai cách tính.

### Cách 1: cộng lần lượt

```text
sumByLoop(N):
    total = 0
    i = 1
    while i <= N:
        total = total + i
        i = i + 1
    return total
```

Vòng lặp thực hiện `N` lượt. Trong suốt quá trình, `i` cần không quá `b` bit và `total` có giá trị không vượt quá `N(N+1)/2`, nên cần không quá khoảng `2b` bit. Mỗi phép so sánh, cộng hoặc tăng biến có chi phí tối đa `O(b)` bit. Vì vậy, cận trên thời gian theo mô hình bit là:

\[
O(Nb).
\]

Vì `N` có thể lớn đến gần `2^b`, số lượt lặp có thể tăng theo hàm mũ của độ dài đầu vào. Mặc dù thuật toán chỉ dùng một số lượng hằng biến, mỗi biến số nguyên có độ dài thay đổi; bộ nhớ phụ theo số bit là `O(b)`.

### Cách 2: dùng công thức

```text
sumByFormula(N):
    product = N * (N + 1)
    return product / 2
```

Phép cộng `N + 1` cần `O(b)` bit. Tích `N(N+1)` có không quá khoảng `2b` bit. Với phép nhân kiểu phổ thông, phép nhân cần `O(b²)` thao tác bit; chia cho `2` có thể thực hiện bằng cách dịch phải một bit trong biểu diễn nhị phân, với chi phí `O(b)` nếu tạo kết quả mới. Tổng chi phí vẫn là:

\[
O(b^2).
\]

Hai cách đều thực hiện cùng một bài toán, nhưng chi phí theo độ dài biểu diễn khác nhau rất nhiều. Cách dùng công thức tận dụng cấu trúc toán học để tránh thực hiện số lượt lặp tỷ lệ với giá trị `N`.

| Tiêu chí | Cộng lần lượt | Dùng công thức |
| --- | --- | --- |
| Số lượt lặp | `N` | Không có vòng lặp theo `N` |
| Cận thời gian bit | `O(Nb)` | `O(b²)` với phép nhân phổ thông |
| Bộ nhớ phụ | `O(b)` bit | `O(b)` bit cho các số trung gian và kết quả |
| Điểm cần chú ý | Chi phí mỗi phép cộng tăng theo độ dài số | Cần tính chi phí phép nhân số lớn |

Ví dụ này cho thấy không thể chỉ so sánh số phép toán số học ở mức trừu tượng. Cần xem xét cả số lượng phép toán lẫn độ dài của các toán hạng trong từng bước.

## 6. Mô hình bit và mô hình RAM từ máy

Trong mô hình RAM từ máy (word RAM), máy xử lý các từ có độ rộng cố định `w` bit. Các phép toán trên một từ, chẳng hạn cộng, so sánh hoặc phép logic, thường được giả định có chi phí `O(1)`. Mô hình này hữu ích khi dữ liệu nằm trong giới hạn từ máy và thuật toán thao tác trên các từ đó.

Mô hình bit phù hợp hơn khi một số nguyên có thể chiếm nhiều từ. Một số nguyên `b` bit cần khoảng `⌈b/w⌉` từ để lưu; phép cộng hoặc nhân số lớn phải phối hợp thao tác trên nhiều từ. Khi `b` tăng, chi phí không còn là hằng số theo độ dài số.

| Khía cạnh | Mô hình RAM từ máy | Mô hình chi phí bit |
| --- | --- | --- |
| Đơn vị chi phí | Phép toán trên một từ máy | Thao tác trên bit |
| Số nguyên có độ dài cố định trong một từ | Phép toán thường được tính `O(1)` | Chi phí phụ thuộc độ rộng từ; nếu `w` cố định thì là hằng số |
| Số nguyên có độ dài tùy ý | Phải tính số từ và chi phí phối hợp | Tính trực tiếp theo số bit của toán hạng |
| Phù hợp với | Phân tích cấu trúc dữ liệu và thuật toán trên máy từ | Số lớn, số học chính xác tùy ý và thuật toán phụ thuộc độ dài biểu diễn |

Hai mô hình không mâu thuẫn; chúng trả lời câu hỏi trong các giả định khác nhau. Khi dùng RAM từ máy, cần nói rõ giới hạn từ và giả định phép toán nào có chi phí hằng số. Khi dùng mô hình bit, cần tính cả việc xử lý các bit của toán hạng và kết quả.

## 7. Độ dài trung gian và kích thước đầu ra

Một sai sót thường gặp là chỉ xét độ dài đầu vào. Trong quá trình chạy, phép toán có thể tạo ra số nguyên dài hơn nhiều so với các toán hạng ban đầu. Chẳng hạn, tích của hai số có tối đa `b` bit có thể cần gần `2b` bit; bình phương liên tiếp hoặc tính lũy thừa có thể làm độ dài kết quả tăng nhanh.

Xét phép tính `a^e` với số nguyên `a > 1` và số mũ nguyên `e > 0`, cả hai được cho ở dạng nhị phân. Lũy thừa nhị phân có thể dùng `O(log e)` phép nhân thay vì `e` phép nhân tuần tự. Tuy nhiên, nếu kết quả được biểu diễn chính xác, độ dài của `a^e` có thể xấp xỉ `e log₂(a)` bit. Chỉ riêng việc ghi kết quả đã cần thời gian tỷ lệ với số bit đầu ra. Vì vậy, phát biểu “lũy thừa nhị phân chạy trong `O(log e)`” chỉ đếm số phép nhân, chưa phải là cận chi phí bit đầy đủ.

Khi phân tích thuật toán số học, nên theo dõi:

- Độ dài bit của từng toán hạng ở mỗi giai đoạn.
- Độ dài bit tối đa của các giá trị trung gian.
- Số phép toán thực hiện ở mỗi độ dài.
- Độ dài kết quả và chi phí ghi kết quả.
- Bộ nhớ cần để lưu toán hạng, kết quả tạm và các bản sao khi tính toán.

Nếu các toán hạng có độ dài khác nhau, có thể dùng `b₁`, `b₂`, ... hoặc tổng độ dài đầu vào `L` thay vì gom tất cả thành một tham số `b`. Cách ký hiệu này làm rõ giả định và giúp cận chặt hơn.

## 8. Không gian bit và chi phí I/O

Độ phức tạp không gian trong mô hình bit tính lượng bộ nhớ theo số bit cần lưu. Một thuật toán giữ `k` số nguyên, mỗi số dài tối đa `b` bit, cần `O(kb)` bit bộ nhớ cho các giá trị đó. Nếu độ dài các số khác nhau, tổng dung lượng gần với tổng độ dài biểu diễn của chúng.

Chi phí đọc và ghi cũng phụ thuộc vào kích thước biểu diễn. Đọc một đầu vào dài `L` bit cần tiếp nhận ít nhất `L` bit; ghi kết quả dài `R` bit cần xuất ít nhất `R` bit. Trong hệ thống mà lưu trữ hoặc truyền dữ liệu là nút thắt, chi phí I/O có thể chi phối cả thời gian tính toán.

Do đó, cần phân biệt ba đại lượng:

- **Không gian lưu trữ đầu vào:** số bit của dữ liệu được cung cấp.
- **Không gian phụ:** số bit bổ sung mà thuật toán cần trong khi chạy.
- **Không gian đầu ra:** số bit cần thiết để biểu diễn kết quả.

Một số tài liệu gộp hoặc tách không gian đầu ra theo quy ước riêng. Khi so sánh kết quả phân tích, hãy nêu rõ quy ước đang sử dụng.

## 9. Quy trình phân tích chi phí bit

Khi một thuật toán xử lý số nguyên độ dài thay đổi, có thể thực hiện phân tích theo các bước:

1. Xác định cách mã hóa đầu vào và độ dài bit của từng trường dữ liệu.
2. Chọn tham số kích thước, chẳng hạn `b` cho một số nguyên hoặc `L` cho toàn bộ đầu vào.
3. Liệt kê phép toán số học và chọn thuật toán thực hiện mỗi phép toán.
4. Theo dõi độ dài của toán hạng và giá trị trung gian trong từng giai đoạn.
5. Nhân chi phí bit của một phép toán với số lần phép toán đó được thực hiện; cộng các khoản chi phí lại.
6. Tính bộ nhớ phụ và kích thước đầu ra; thêm chi phí đọc/ghi nếu phù hợp với mục tiêu phân tích.
7. Rút gọn kết quả bằng ký pháp tiệm cận và ghi rõ các giả định của mô hình.

Có thể hình dung quy trình như sau:

```mermaid
flowchart TD
    A[Xác định biểu diễn và độ dài đầu vào] --> B[Chọn tham số b hoặc L]
    B --> C[Liệt kê phép toán số học]
    C --> D[Ước lượng độ dài toán hạng và kết quả trung gian]
    D --> E[Đếm số lần và chi phí bit mỗi phép toán]
    E --> F[Tính thời gian, bộ nhớ và I/O]
    F --> G[Viết cận tiệm cận cùng giả định]
```

## 10. Những ngộ nhận cần tránh

- **“Một phép cộng luôn tốn `O(1)`.”** Điều này chỉ phù hợp với giả định toán hạng vừa trong một từ máy có độ rộng cố định. Với số nguyên nhiều bit, phép cộng thường cần thời gian tuyến tính theo độ dài toán hạng.
- **“Đầu vào là số `N`, vậy kích thước đầu vào là `N`.”** Nếu `N` được mã hóa nhị phân, độ dài biểu diễn là `Θ(log N)` bit.
- **“Đếm số phép nhân là đủ để phân tích phép lũy thừa.”** Phải xét độ dài các tích trung gian và kết quả đầu ra.
- **“Bộ nhớ một biến số nguyên luôn là hằng số.”** Với số nguyên độ chính xác tùy ý, số bit lưu biến tăng theo giá trị mà nó biểu diễn.
- **“Cận trong mô hình RAM và mô hình bit phải giống nhau.”** Chúng dùng đơn vị chi phí và giả định khác nhau; cần chọn mô hình phù hợp với hệ thống và bài toán.
- **“Có thể bỏ qua I/O vì thuật toán đã có cận tính toán.”** Đọc và ghi số lớn cần xử lý toàn bộ biểu diễn, đôi khi đây là phần chi phí đáng kể.

## 11. Danh sách kiểm tra

Trước khi kết luận về độ phức tạp của một thuật toán làm việc với số nguyên độ dài thay đổi, hãy tự hỏi:

- Kích thước đầu vào được đo bằng giá trị số học hay số bit biểu diễn?
- Các số nguyên có độ dài cố định hay độ dài tùy ý?
- Mỗi phép cộng, so sánh, nhân hoặc chia được thực hiện bằng thuật toán nào?
- Độ dài của toán hạng và giá trị trung gian có tăng trong quá trình chạy không?
- Đã tính chi phí tạo và ghi kết quả chưa?
- Bộ nhớ được tính theo bit hay theo số đối tượng/biến?
- Mô hình RAM từ máy hay mô hình bit phù hợp hơn với câu hỏi đang xét?
- Các giả định về I/O và định dạng dữ liệu đã được nêu rõ chưa?

Mô hình chi phí bit giúp phân tích chính xác hơn những thuật toán mà độ dài số nguyên thay đổi theo đầu vào hoặc theo quá trình tính toán. Khi kết hợp mô hình này với ký pháp tiệm cận, hệ thức truy hồi và phân tích I/O, ta có thể đánh giá cả số lượng phép toán lẫn lượng dữ liệu mà mỗi phép toán phải xử lý.
