# Chia, lấy dư và chi phí phụ thuộc độ dài toán hạng

Trong một chương trình thông thường, phép chia số nguyên thường được viết như một phép toán đơn lẻ: `q = a / b`. Nhưng nếu `a` và `b` là số nguyên có độ dài tùy ý, chi phí của phép chia phụ thuộc vào số bit của cả hai toán hạng. Chia hai số 32 bit, chia hai số hàng nghìn bit và chia một số rất dài cho một số nhỏ là những công việc khác nhau.

Phép chia và phép lấy dư thường được tính cùng lúc. Với hai số nguyên không âm A và B, B > 0, ta tìm thương Q và số dư R sao cho:

~~~text
A = Q * B + R
0 <= R < B
~~~

Độ dài bit của A quyết định số vị trí thương có thể phải xác định; độ dài bit của B quyết định chi phí so sánh và trừ ở mỗi bước. Vì vậy, chỉ ghi “phép chia là O(1)” có thể đúng trong mô hình word-RAM với số từ máy cố định, nhưng không mô tả đúng chi phí bit của số nguyên lớn.

Bài học thuộc chương **Độ phức tạp bit** của module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. Module phân tích tính đúng đắn, thời gian và bộ nhớ bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời kết hợp cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm để đánh giá giải pháp theo quy mô đầu vào.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Định nghĩa thương và số dư, đồng thời kiểm tra quan hệ giữa chúng.
- Phân biệt độ dài bit của số bị chia và số chia.
- Mô tả thuật toán chia nhị phân dài và đếm số bước xử lý bit.
- Dẫn xuất chi phí theo độ dài hai toán hạng, kể cả khi chúng chênh lệch nhiều.
- Giải thích vì sao chia cho hằng số hoặc lũy thừa hai có thể rẻ hơn chia tổng quát.
- Phân biệt chi phí chia trong word-RAM với chi phí bit của số nguyên độ dài tùy ý.
- Nhận biết ảnh hưởng của số âm, số 0, biểu diễn đầu vào và kích thước đầu ra.

## 1. Thương và số dư

Với A là số nguyên không âm và B là số nguyên dương, phép chia Euclid xác định duy nhất hai số nguyên Q và R thỏa:

~~~text
A = Q * B + R
0 <= R < B
~~~

Q là thương nguyên, còn R là số dư. Phép chia lấy phần nguyên trả về Q; phép lấy dư trả về R. Nhiều bộ xử lý và thư viện tính cả hai giá trị trong cùng một quá trình vì các bước xác định thương cũng tạo ra số dư trung gian.

### Ví dụ

Ta có:

~~~text
53 = 10 * 5 + 3
53 / 5 = 10
53 mod 5 = 3
~~~

Phép kiểm tra nhanh luôn là thay kết quả vào A = Q*B + R và xác nhận 0 <= R < B. Nếu một thuật toán trả về R lớn hơn hoặc bằng B, hoặc quan hệ khôi phục không đúng, kết quả chia sai.

### Vì sao số dư luôn nhỏ hơn số chia?

Nếu R >= B, ta có thể tăng thương thêm một đơn vị và giảm số dư đi B:

~~~text
A = Q*B + R = (Q+1)*B + (R-B)
~~~

Do đó cặp Q,R ban đầu chưa phải cặp duy nhất thỏa điều kiện chuẩn. Ràng buộc 0 <= R < B chọn đúng một thương và một số dư.

## 2. Độ dài bit của toán hạng

Với số nguyên dương X, độ dài bit L(X) là số bit trong biểu diễn nhị phân không có các số 0 đứng đầu. Nếu X có dạng:

~~~text
X = x_(k-1) ... x_1 x_0,  x_(k-1) = 1
~~~

thì L(X) = k và:

~~~text
2^(k-1) <= X < 2^k
~~~

Đặt:

- a = L(A): số bit của số bị chia.
- b = L(B): số bit của số chia.

Ví dụ, A = 53 có biểu diễn `110101` nên a = 6. B = 5 có biểu diễn `101` nên b = 3.

Độ dài bit đo kích thước biểu diễn, không phải giá trị thập phân của số. Một số có hàng trăm chữ số thập phân có thể cần hàng trăm hoặc hàng nghìn bit; thuật toán số học lớn phải xử lý các bit đó.

### Quan hệ giữa a và b

Có ba trường hợp cơ bản:

1. **a < b:** A < B, nên Q = 0 và R = A.
2. **a = b:** thương có thể bằng 0 hoặc 1, tùy A có nhỏ hơn B hay không.
3. **a > b:** thương có thể có tối đa a-b+1 bit.

Trường hợp thứ ba cần nhiều bước chia dài nhất khi khoảng cách a-b lớn. Số bit của thương không vượt quá a-b+1 vì:

~~~text
A < 2^a, B >= 2^(b-1)
A/B < 2^(a-b+1)
~~~

Nếu A >= B, thương có ít nhất một bit; nếu A < B, thương bằng 0 và thuật toán có thể kết thúc sau bước so sánh.

## 3. Thuật toán chia nhị phân dài

Chia nhị phân dài hoạt động tương tự phép chia đặt tính ở hệ thập phân. Ta đọc các bit của A từ trái sang phải, duy trì số dư tạm thời R. Mỗi lần đưa thêm một bit vào R, ta quyết định bit tiếp theo của thương.

Giả sử bit tiếp theo của A là x. Cập nhật số dư tạm thời:

~~~text
R_temp = 2*R + x
~~~

Nếu R_temp >= B, ghi bit thương là 1 và trừ B; nếu không, ghi bit thương là 0:

~~~text
if R_temp >= B:
    quotient_bit = 1
    R = R_temp - B
else:
    quotient_bit = 0
    R = R_temp
~~~

Sau khi xử lý hết các bit của A, các bit đã ghi tạo thành Q và R là số dư cuối cùng. Ở mỗi bước, bất biến quan trọng là phần đầu đã xử lý của A bằng phần thương đã tạo nhân với B cộng với R hiện tại; đồng thời 0 <= R < B.

### Vì sao bất biến được giữ?

Giả sử sau một tiền tố đầu vào ta có P = Q_prefix*B + R, với 0 <= R < B. Đưa bit x tiếp theo vào tương đương thay P bằng P_next = 2P+x. Khi đó:

~~~text
P_next = (2*Q_prefix)*B + (2*R+x)
~~~

Ta đặt R_temp = 2R+x. Vì R < B nên R_temp < 2B. Do đó chỉ cần trừ B tối đa một lần. Nếu R_temp >= B, bit thương mới là 1 và số dư mới là R_temp-B; nếu không, bit thương mới là 0 và số dư giữ nguyên. Trong cả hai trường hợp, số dư mới nằm trong [0,B).

## 4. Ví dụ từng bước: 53 chia 5

Ta chia `110101₂` cho `101₂`. Số bị chia có a = 6 bit, số chia có b = 3 bit.

| Bit đưa vào | Số dư tạm thời trước quyết định | So với `101₂` | Bit thương | Số dư sau bước |
| --- | --- | --- | --- | --- |
| 1 | `1₂` | Nhỏ hơn | 0 | `1₂` |
| 1 | `11₂` | Nhỏ hơn | 0 | `11₂` |
| 0 | `110₂` | Lớn hơn hoặc bằng | 1 | `1₂` sau khi trừ `101₂` |
| 1 | `11₂` | Nhỏ hơn | 0 | `11₂` |
| 0 | `110₂` | Lớn hơn hoặc bằng | 1 | `1₂` sau khi trừ `101₂` |
| 1 | `11₂` | Nhỏ hơn | 0 | `11₂` |

Các bit thương là `001010₂`; bỏ các số 0 đứng đầu ta được `1010₂` = 10. Số dư là `11₂` = 3. Kiểm tra:

~~~text
53 = 10 * 5 + 3
0 <= 3 < 5
~~~

Ví dụ minh họa rằng mỗi bit của số bị chia được xử lý một lần, nhưng mỗi lần còn cần so sánh và có thể trừ một số có đến b bit. Số bước lặp và chi phí mỗi bước là hai yếu tố riêng biệt.

Bảng minh họa cách quét cả a bit nên có thể tạo một số bit 0 đứng đầu trong thương. Giả mã ở phần sau gộp b-1 bit đầu thành số dư ban đầu và bỏ các quyết định thương chắc chắn bằng 0; vì vậy số vòng thực sự cần xét là a-b+1.

## 5. Đếm chi phí bit của phép chia dài

Ta phân tích trường hợp A >= B > 0, với a >= b >= 1.

### 5.1. Số vòng xử lý

Thương có tối đa a-b+1 bit. Thuật toán chia dài cần quyết định tối đa một bit thương cho mỗi vị trí tương ứng. Vì vậy số vòng xử lý là:

~~~text
iterations <= a - b + 1
~~~

Khi a = b, chỉ cần kiểm tra xem A có nhỏ hơn B hay không và có thể trừ B tối đa một lần. Khi a lớn hơn b nhiều, số bit thương và số vòng xử lý tăng lên.

### 5.2. Chi phí trong một vòng

Trước vòng lặp, việc tạo số dư ban đầu từ b-1 bit đầu cần O(b) thao tác bit. Ở mỗi vòng, số dư tạm thời có nhiều nhất b+1 bit vì số dư trước đó nhỏ hơn B, rồi ta dịch trái một bit và thêm bit mới. So sánh R_temp với B cần O(b) phép toán bit. Nếu R_temp >= B, phép trừ cũng cần O(b) phép toán bit bằng thuật toán trừ nhị phân thông thường.

Việc dịch trái và thêm một bit có thể được thực hiện bằng thao tác trên biểu diễn bit; nếu phải sao chép hoặc dịch toàn bộ vùng lưu số dư, chi phí vẫn không vượt O(b) trong một vòng. Do đó chi phí mỗi vòng là O(b).

### 5.3. Tổng chi phí

Nhân số vòng với chi phí mỗi vòng:

~~~text
T_div(a,b) = O((a - b + 1) * b), khi a >= b >= 1
~~~

Đầu ra có tối đa a-b+1 bit cho thương và b bit cho số dư. Ghi đầu ra tốn O(a) bit thao tác, đã được bao hàm trong cận trên khi a >= b >= 1. Vì a-b+1 <= a, ta cũng có cận đơn giản:

~~~text
T_div(a,b) = O(a*b), khi a >= b >= 1
~~~

Cận O(ab) thuận tiện khi cần một biểu thức dễ nhớ. Cận O((a-b+1)b) thể hiện rõ hơn ảnh hưởng của chênh lệch độ dài: nếu a-b nhỏ, cận có thể gần tuyến tính theo b; nếu a-b = Theta(a) và b = Theta(a), cận có thể là O(a^2). Vì vậy, chỉ biết a và b cùng cỡ vẫn chưa đủ để kết luận chi phí sát nhất.

### 5.4. Khi số chia dài hơn số bị chia

Nếu a < b thì A < B, nên Q = 0 và R = A. Sau khi biết độ dài hai toán hạng, thuật toán không cần chạy các vòng trừ. Nếu mô hình tính cả việc đọc dữ liệu đầu vào và ghi kết quả, chi phí đọc/ghi có thể là O(a+b); nếu độ dài đã có sẵn dưới dạng metadata và đầu ra có thể dùng lại biểu diễn A, phần tính toán số học chỉ cần so sánh độ dài.

Vì vậy, công thức O((a-b+1)b) chỉ áp dụng cho nhánh A >= B, không được thay a-b bằng số âm rồi dùng công thức đó cho mọi đầu vào.

### Bảng tổng hợp các trường hợp

| Điều kiện độ dài | Kết quả | Chi phí chia dài điển hình |
| --- | --- | --- |
| a < b | Q = 0, R = A | So sánh độ dài; O(a+b) nếu tính đọc/ghi đầu vào và đầu ra |
| a = b | Q thuộc {0,1} | O(b) để so sánh và có thể trừ |
| a > b | Q có tối đa a-b+1 bit | O((a-b+1)b) |

## 6. Chia cho số nhỏ và chia cho lũy thừa hai

Không phải mọi phép chia đều cần cùng chi phí. Cấu trúc của số chia có thể cho phép thuật toán đơn giản hơn.

### 6.1. Chia cho một số có độ dài cố định

Giả sử B là một hằng số dương nhỏ, không thay đổi khi a tăng. Có thể xử lý A từ bit cao xuống thấp, giữ số dư tạm thời r và tạo từng chữ số thương. Ở mỗi vị trí, ta tính:

~~~text
t = 2*r + bit
quotient_bit = floor(t / B)
r = t mod B
~~~

Vì B cố định, r luôn nhỏ hơn B và các phép toán trên r có kích thước hằng số. Ta xử lý a bit của A, nên phép chia cho một hằng số có chi phí O(a) bit operations. Nếu B là số nguyên nhỏ nhưng được cung cấp như một phần đầu vào, cần tính thêm chi phí đọc biểu diễn B; khi B có b bit biến thiên, không còn được xem b là hằng.

### 6.2. Chia cho 2^k

Với số nguyên không âm A, chia cho 2^k tương đương dịch phải k bit:

~~~text
Q = floor(A / 2^k) = A >> k
R = A mod 2^k = k bit thấp của A
~~~

Ví dụ:

~~~text
A = 11010110₂
k = 3
Q = 11010₂
R = 110₂
~~~

Ta có 214 = 26*8 + 6. Phép chia không cần các bước so sánh và trừ tổng quát. Tuy nhiên, nếu biểu diễn thương hoặc số dư thành một chuỗi bit mới, việc tạo đầu ra vẫn tốn thời gian tỷ lệ với số bit đầu ra. Với biểu diễn hỗ trợ view hoặc slice, một số thao tác có thể chỉ thay đổi vị trí bắt đầu/kết thúc và rẻ hơn; không nên mặc định chi phí tạo bản sao bằng 0.

### 6.3. Chia cho số có dạng đặc biệt

Một số chia có cấu trúc thuận lợi khác, chẳng hạn số nhỏ, số là lũy thừa hai hoặc số có dạng cho phép dùng phép nhân với nghịch đảo đã tiền xử lý. Nhưng chi phí tiền xử lý, độ chính xác và số bit trung gian cần được tính. Một tối ưu cho hằng số cố định không tự động áp dụng cho số chia thay đổi ở mỗi lời gọi.

## 7. Phép lấy dư có cùng chi phí với phép chia không?

Trong thuật toán chia dài, mỗi bước tạo một bit thương và cập nhật số dư. Khi hoàn tất, ta có cả Q và R. Do đó, nếu triển khai trả về đồng thời thương và số dư, chi phí tiệm cận vẫn là chi phí của phép chia.

Nếu chỉ cần R = A mod B, thuật toán vẫn thường phải xác định các lần trừ B để cập nhật số dư. Với chia dài cổ điển, việc bỏ ghi các bit thương không làm mất các bước quyết định trừ, nên cận trên vẫn là O((a-b+1)b) khi A >= B.

Nếu chỉ cần Q, thuật toán cũng phải thực hiện các so sánh và trừ để quyết định các bit thương. Phép chia và phép lấy dư tổng quát vì vậy có cùng bậc chi phí trong mô hình này.

### Trường hợp lấy dư theo lũy thừa hai

Nếu B = 2^k, phần dư chỉ là k bit thấp của A. Có thể lấy bằng mặt nạ bit:

~~~text
R = A AND (2^k - 1)
~~~

Đây là thao tác rất rẻ trên số từ máy cố định. Với số nguyên lớn, chi phí vẫn phụ thuộc số bit phải đọc hoặc sao chép để tạo kết quả; nếu chỉ tạo một view trên biểu diễn, chi phí có thể khác.

## 8. Chia số nguyên có dấu

Với số âm, cần xác định quy ước của phép chia và lấy dư trước khi phân tích. Một quy ước toán học phổ biến là chia Euclid, trong đó:

~~~text
A = Q*B + R
0 <= R < |B|
~~~

Một số ngôn ngữ lập trình lại định nghĩa phép chia số nguyên bằng cách làm tròn thương về 0; khi đó số dư có thể mang dấu của số bị chia. Một số ngôn ngữ khác dùng phép chia làm tròn xuống và quy ước số dư theo dấu của số chia. Vì vậy, kết quả của `%` hoặc toán tử tương đương có thể khác nhau khi có toán hạng âm.

### Ví dụ về khác biệt quy ước

Với A = -17 và B = 5:

- Chia làm tròn về 0: Q = -3, R = -2 vì -17 = (-3)*5 + (-2).
- Chia Euclid: Q = -4, R = 3 vì -17 = (-4)*5 + 3.

Cả hai cặp đều khôi phục đúng A = Q*B+R, nhưng chỉ cặp thứ hai thỏa 0 <= R < |B|.

### Chi phí theo bit

Có thể lấy trị tuyệt đối, thực hiện phép chia không dấu rồi điều chỉnh dấu của Q và R theo quy ước. Việc lấy trị tuyệt đối và điều chỉnh dấu cần thời gian tuyến tính theo độ dài biểu diễn. Vì vậy, với phép chia tổng quát trên số nguyên có dấu, bước xử lý dấu không làm thay đổi bậc chi phí bit của phép chia không dấu; tuy nhiên, phải xác định rõ quy ước để kết quả đúng.

Trường hợp đặc biệt là số nguyên nhỏ nhất trong biểu diễn bù hai có thể không có trị tuyệt đối biểu diễn được trong cùng độ rộng có dấu. Cài đặt số nguyên độ rộng cố định phải xử lý tràn hoặc mở rộng kiểu dữ liệu trước khi lấy trị tuyệt đối.

## 9. Thuật toán chia dài dạng giả mã

Đoạn giả mã sau xử lý hai số nguyên không âm dưới dạng chuỗi bit, không chứa số 0 đứng đầu (ngoại trừ số 0). Trước hết xử lý trường hợp A < B. Khi A >= B, ta đưa trước b-1 bit đầu vào số dư ban đầu; tiền tố này chắc chắn nhỏ hơn B. Mỗi vòng còn lại tạo đúng một bit thương. `compare` và `subtract` là các thao tác trên chuỗi bit.

~~~text
function divide_binary(A_bits, B_bits):
    require B_bits != 0
    a = length(A_bits)
    b = length(B_bits)
    if a < b or (a == b and A_bits < B_bits):
        return (0, A_bits)

    Q_bits = empty
    R_bits = integer_value(first b-1 bits of A_bits)

    for bit in A_bits starting at position b:
        R_bits = (R_bits << 1) + bit
        if R_bits >= B_bits:
            R_bits = R_bits - B_bits
            append 1 to Q_bits
        else:
            append 0 to Q_bits

    remove leading zeros from Q_bits
    return (Q_bits, R_bits)
~~~

Giả mã ưu tiên thể hiện ý tưởng. Một cài đặt hiệu quả cần chọn cách lưu chuỗi bit, tránh cấp phát và sao chép không cần thiết ở mỗi vòng. Dù dùng mảng bit, mảng byte hay các từ máy, phân tích phải quy đổi thao tác trên biểu diễn về số phép toán bit.

### Chứng minh tính đúng đắn

Ta chứng minh bằng quy nạp theo số bit đã xử lý của A.

**Cơ sở:** sau khi đưa b-1 bit đầu vào số dư ban đầu, tiền tố P0 có giá trị nhỏ hơn 2^(b-1). Vì B có b bit nên B >= 2^(b-1), do đó P0 < B. Đặt Q_prefix = 0 và R = P0; ta có P0 = Q_prefix*B+R và 0 <= R < B.

**Bước quy nạp:** giả sử tiền tố P đã xử lý thỏa P = Q_prefix*B+R và 0 <= R < B. Gọi x là bit kế tiếp. Tiền tố mới P_next = 2P+x. Thay biểu thức của P:

~~~text
P_next = (2*Q_prefix)*B + (2*R+x)
~~~

Vì 0 <= R < B và x thuộc {0,1}, ta có 0 <= 2R+x < 2B. Do đó R_temp = 2R+x chỉ có thể nhỏ hơn B hoặc nằm trong [B,2B). Nếu nhỏ hơn B, bit thương mới là 0 và giữ nguyên R_temp. Nếu không, bit thương mới là 1 và trừ B đúng một lần. Số dư mới luôn thuộc [0,B), nên bất biến được giữ.

Sau khi xử lý hết a-b+1 bit còn lại, tiền tố P chính là A. Bất biến trở thành A = Q*B+R với 0 <= R < B. Theo tính duy nhất của phép chia Euclid, Q và R là thương và số dư đúng.

## 10. Các thuật toán chia nhanh hơn

Chia dài là phương pháp dễ hiểu và có cận O((a-b+1)b) khi số bị chia có a bit, số chia có b bit và a >= b. Nếu a=b=n, thương chỉ có thể là 0 hoặc 1 nên chỉ cần so sánh và có thể trừ một lần, với chi phí O(n). Nếu a=Theta(n) và b=Theta(n) nhưng a-b=Theta(n), số bit thương cũng có bậc n và cận chia dài trở thành O(n^2). Khi n rất lớn và thương có nhiều bit, các thư viện số nguyên lớn có thể dùng thuật toán nhanh hơn.

### 10.1. Chia dựa trên phép nhân nhanh

Một hướng tiếp cận là xấp xỉ nghịch đảo 1/B, sau đó nhân với A để ước lượng thương. Ta có thể hiệu chỉnh thương ước lượng bằng phép nhân và so sánh để thu được thương chính xác, rồi tính R = A-QB.

Nếu M(n) là chi phí nhân hai số n bit, các thuật toán chia nhanh có thể đạt chi phí cùng bậc O(M(n)) trong những mô hình và điều kiện kỹ thuật phù hợp, chẳng hạn khi số bị chia có cỡ đến 2n bit, số chia có n bit và thương có thể có cỡ n bit. Ví dụ, khi dùng phép nhân cổ điển M(n)=O(n^2), lợi ích tiệm cận không khác bậc so với chia dài trong miền này. Khi dùng phép nhân nhanh, phép chia cũng có thể được cải thiện. Với hai toán hạng đều đúng n bit, cận O(n) từ trường hợp a=b vẫn là cận phù hợp hơn.

Đây là mô tả cấp cao: thuật toán nghịch đảo cần quản lý độ chính xác, sai số làm tròn và bước hiệu chỉnh. Không thể chỉ lấy một giá trị gần đúng của 1/B rồi bỏ qua kiểm tra, vì thương sai một đơn vị sẽ làm số dư không còn thỏa 0 <= R < B.

### 10.2. Chia theo khối và chia đệ quy

Các thuật toán thực tế có thể chia toán hạng thành khối hoặc nửa độ dài, ước lượng thương từng phần rồi ghép kết quả. Cách làm này tận dụng phép nhân và phép trừ trên khối lớn. Phân tích chi phí phải tính cả việc tạo khối, dịch vị trí, nhân trung gian và hiệu chỉnh.

### 10.3. Vì sao thư viện có thể đổi thuật toán theo kích thước?

Với số nhỏ, chi phí thiết lập thuật toán nhanh có thể lớn hơn lợi ích. Một thư viện số nguyên lớn thường có thể dùng chia dài cho toán hạng ngắn và chuyển sang thuật toán chia khác khi số bit vượt ngưỡng. Ngưỡng phụ thuộc kiến trúc, cách lưu trữ, tối ưu của trình biên dịch và phiên bản thư viện.

Do đó, một đường cong thời gian thực nghiệm có thể có nhiều vùng: vùng số từ máy, vùng chia dài nhiều từ, và vùng thuật toán chia nhanh. Không nên giả định một công thức duy nhất mô tả chính xác mọi kích thước.

## 11. Mô hình bit và mô hình word-RAM

Hai mô hình có thể gán chi phí khác nhau cho cùng một toán tử.

### Word-RAM

Trong word-RAM, một từ máy có w bit và các phép toán nguyên thủy trên một từ thường được tính O(1), miễn là giá trị và địa chỉ nằm trong phạm vi mô hình cho phép. Nếu A và B đều nằm trong một từ, phép chia máy có thể được xem là một thao tác hằng số trong mô hình trừu tượng này.

Nếu A hoặc B cần nhiều từ, phép chia một số nguyên lớn phải thực hiện nhiều thao tác trên các từ. Khi đó số từ của mỗi toán hạng trở thành tham số và chi phí tăng theo kích thước.

### Mô hình bit

Mô hình bit đếm thao tác trên bit hoặc chi phí xử lý biểu diễn bit. Với số bị chia a bit và số chia b bit, chia dài có cận O((a-b+1)b) khi a >= b >= 1. Cận này cho biết rõ vì sao không thể coi phép chia số nguyên độ dài tùy ý là O(1).

### Không trộn hai kết luận

Hai phát biểu sau đều có thể đúng:

- “Chia hai số nguyên 64 bit bằng lệnh chia của CPU có chi phí O(1)” trong mô hình word-RAM với độ rộng từ cố định.
- “Chia số bị chia tối đa 2n bit cho số chia n bit bằng chia dài có cận O(n^2)” trong mô hình bit, khi thương có thể dài cỡ n bit.

Phát biểu thứ nhất xem một từ máy là đơn vị nguyên thủy. Phát biểu thứ hai tính công việc bên trong biểu diễn nhiều bit. Khi báo cáo độ phức tạp, hãy ghi rõ mô hình và độ rộng toán hạng.

## 12. Đọc các cận theo độ dài toán hạng

Công thức O((a-b+1)b) giúp so sánh các tình huống mà một biến n duy nhất không thể hiện được.

| Độ dài số bị chia a | Độ dài số chia b | Số bit thương tối đa | Cận chia dài |
| --- | --- | --- | --- |
| 1.000 | 1 | 1.000 | O(1.000) |
| 1.000 | 10 | 991 | O(9.910) |
| 1.000 | 500 | 501 | O(250.500) |
| 1.000 | 999 | 2 | O(1.998) |
| 1.000 | 1.000 | 1 | O(1.000) |

Các con số trong bảng là tích của số vòng tối đa và số bit xử lý mỗi vòng, không phải thời gian giây. Chúng giúp thấy rõ hai yếu tố:

- b nhỏ: mỗi vòng rẻ, nhưng có thể có nhiều bit thương.
- b gần a: mỗi vòng xử lý nhiều bit hơn, nhưng số vòng ít.

Với a cố định, biểu thức (a-b+1)b đạt bậc lớn nhất khi b ở khoảng giữa a, nên trường hợp xấu nhất theo b là O(a^2). Tuy nhiên, không phải mọi cặp số a-bit đều cần bậc hai; nếu b=a, chỉ cần tối đa một phép trừ a bit.

### Ví dụ so sánh hai bài toán

**Bài toán A:** chia một số 1.000 bit cho một số 10 bit. Thương có thể dài gần 991 bit. Chia dài xử lý gần 991 vòng, mỗi vòng làm việc trên tối đa khoảng 10 bit.

**Bài toán B:** chia một số 1.000 bit cho một số 1.000 bit. Nếu A >= B, thương bằng 1; nếu A < B, thương bằng 0. Một phép so sánh và có thể một phép trừ là đủ. Hai bài toán đều có số bị chia 1.000 bit, nhưng số chia làm thay đổi số vòng và tổng chi phí.

## 13. Chi phí đọc, chuyển đổi và tạo kết quả

Phân tích phép chia thường giả định hai toán hạng đã có trong một biểu diễn nhị phân thích hợp. Trong ứng dụng thực tế, dữ liệu có thể đến dưới dạng chuỗi thập phân, byte mạng hoặc cấu trúc số nguyên lớn.

### 13.1. Đọc đầu vào

Nếu đầu vào được cung cấp dưới dạng chuỗi bit, việc đọc toàn bộ hai toán hạng có thể cần O(a+b) thời gian. Nếu độ dài đã được lưu trong metadata, phép so sánh độ dài có thể rẻ hơn, nhưng việc nhận dữ liệu từ tệp hoặc mạng vẫn có chi phí riêng.

### 13.2. Chuyển từ thập phân sang nhị phân

Nếu A và B được nhập dưới dạng chuỗi chữ số thập phân, chương trình cần phân tích chuỗi và chuyển đổi sang biểu diễn số nguyên nội bộ. Chi phí chuyển đổi phụ thuộc số chữ số, thuật toán nhân/chia dùng trong quá trình phân tích và cách lưu trữ. Không nên cộng hoặc bỏ chi phí này một cách tùy tiện; hãy ghi rõ benchmark đo từ chuỗi đầu vào hay đo riêng phép chia sau khi đã có toán hạng.

### 13.3. Ghi thương và số dư

Thương có tối đa a-b+1 bit khi A >= B; số dư có tối đa b bit. Nếu cần xuất chúng thành chuỗi nhị phân, riêng việc ghi đầu ra cần thời gian tuyến tính theo tổng số bit đầu ra. Nếu xuất dạng thập phân, bước chuyển đổi cơ số có chi phí khác và phải được tính riêng.

Vì vậy, hai benchmark có thể báo cáo hai đại lượng khác nhau:

- **Thời gian lõi số học:** bắt đầu khi A và B đã ở dạng số nguyên nội bộ, kết thúc khi Q và R đã được tạo.
- **Thời gian toàn tuyến:** gồm đọc, phân tích, chuyển đổi biểu diễn, chia và định dạng đầu ra.

## 14. Ứng dụng của phép chia và lấy dư

### 14.1. Chuyển đổi cơ số

Để chuyển số nguyên không âm A sang cơ số c, ta lặp lại phép chia lấy dư:

~~~text
while A > 0:
    digit = A mod c
    A = A div c
    emit digit
~~~

Các chữ số được tạo từ thấp đến cao nên thường cần đảo thứ tự hoặc lưu vào bộ đệm. Giả sử c >= 2 là hằng số và A ban đầu có a bit. Mỗi phép chia lấy dư có thể xử lý tuyến tính theo số bit hiện tại. Số vòng lặp bằng số chữ số của A trong cơ số c, xấp xỉ a/log_2(c), và mỗi lần chia làm độ dài thương giảm khoảng log_2(c) bit. Với cách chia tuần tự này, tổng chi phí bit là tổng độ dài các toán hạng qua các vòng, có bậc O(a^2/log_2(c)) khi c cố định. Không thể lấy chi phí một phép chia rồi nhân máy móc với số vòng mà không xét kích thước giảm.

### 14.2. Số học modulo

Phép lấy dư xuất hiện trong băm, kiểm tra tính chia hết, đồng dư và mật mã. Một phép toán như:

~~~text
r = (x * y) mod m
~~~

có thể gồm phép nhân tạo ra số trung gian dài hơn, sau đó là phép chia hoặc phép giảm modulo. Nếu x và y mỗi số n bit, tích có thể cần đến 2n bit. Vì thế, chi phí không chỉ phụ thuộc độ dài m mà còn phụ thuộc độ dài số trung gian và thuật toán nhân/chia.

Trong mật mã, toán hạng có thể có hàng nghìn bit và phép modulo được lặp nhiều lần. Một hệ số chi phí nhỏ ở mỗi phép toán có thể ảnh hưởng lớn đến tổng thời gian. Các thuật toán chuyên biệt như Montgomery reduction hoặc Barrett reduction thay đổi cách giảm modulo bằng tiền xử lý hoặc phép nhân; chi phí phải được phân tích theo độ dài số và số lần tái sử dụng mô-đun.

### 14.3. Chia để tách trường dữ liệu

Một số định dạng mã hóa nhiều trường trong một số nguyên. Phép chia và lấy dư theo cơ số hoặc kích thước trường có thể tách phần cao và phần thấp. Nếu cơ số là lũy thừa hai, dịch bit và mặt nạ thường phù hợp; nếu không, cần phép chia/lấy dư tổng quát hoặc phép toán đã tối ưu cho hằng số.

## 15. Đo thực nghiệm chi phí chia

Đo phép chia số nguyên lớn cần kiểm soát cả độ dài số bị chia và số chia. Chỉ tăng độ dài A trong khi giữ B ở một kích thước duy nhất sẽ không thể hiện toàn bộ đặc tính của thuật toán.

### 15.1. Thiết kế dữ liệu

Có thể chọn các nhóm:

- a cố định, thay đổi b từ 1 đến a.
- b cố định, tăng a.
- a và b cùng tăng nhưng a-b giữ cố định.
- a và b cùng tăng với a-b = Theta(a).
- A < B, A = B, A chỉ lớn hơn B một ít và A/B có thương dài.
- Số chia là hằng số, lũy thừa hai, số lẻ tổng quát hoặc số có mẫu bit đặc biệt.

Dữ liệu nên bao gồm cả trường hợp chia hết và không chia hết. Nếu thuật toán có nhánh phụ thuộc giá trị bit, hãy tạo nhiều mẫu với cùng độ dài để tránh benchmark chỉ đo một đường đi.

### 15.2. Đại lượng cần ghi

- Thời gian phép chia sau khi toán hạng đã được tạo.
- Thời gian đọc và chuyển đổi đầu vào nếu đó là phần của workload.
- Độ dài bit a và b, độ dài thương và số dư.
- Bộ nhớ đỉnh và số lần cấp phát cho số nguyên lớn.
- Phiên bản thư viện, kiến trúc, độ rộng từ máy và cách biên dịch.
- Số lần lặp, phân bố thời gian và cách khởi tạo dữ liệu.

Không nên dùng các toán hạng giống hệt nhau trong mọi lần đo nếu trình biên dịch hoặc thư viện có thể tái sử dụng kết quả hay tối ưu hóa đặc biệt. Cũng cần tránh đo thời gian định dạng chuỗi trong khi muốn biết riêng chi phí lõi số học.

### 15.3. Diễn giải kết quả

Nếu thời gian tăng gần tuyến tính theo a khi b cố định, điều đó phù hợp với dự đoán O(ab) khi b là hằng. Nếu b tăng cùng a và a-b cũng tăng tuyến tính, thời gian chia dài có thể tăng gần bậc hai. Nếu hai toán hạng cùng độ dài và A >= B, số vòng rất ít; thời gian chủ yếu đến từ so sánh và trừ số lớn.

Benchmark kiểm tra hành vi của một cài đặt trên dữ liệu đã chọn. Nó không chứng minh cận worst-case cho mọi thuật toán. Cận lý thuyết phải dựa trên mô hình và lập luận về số bước, còn thực nghiệm giúp hiểu hằng số và ngưỡng chuyển thuật toán.

## 16. Trường hợp biên và lỗi cài đặt

- **B = 0:** phép chia không xác định. Chương trình phải kiểm tra trước khi thực hiện.
- **A = 0 và B > 0:** Q = 0 và R = 0; thuật toán có thể trả kết quả ngay.
- **B = 1:** Q = A và R = 0. Không cần thuật toán chia tổng quát.
- **A < B:** Q = 0 và R = A.
- **A = B:** Q = 1 và R = 0.
- **Chia hết:** R = 0; đây là một trường hợp dữ liệu, không làm thay đổi cận worst-case chung.
- **Tràn số:** trong kiểu số nguyên độ rộng cố định, thương hoặc phép trung gian có thể vượt miền biểu diễn. Cần quy định phát hiện tràn, mở rộng độ rộng hoặc báo lỗi.
- **Số nguyên nhỏ nhất có dấu:** trị tuyệt đối có thể không biểu diễn được trong cùng kiểu có dấu; phải xử lý riêng trước khi chia không dấu.
- **Quy ước số dư âm:** phải tuân theo định nghĩa của ngôn ngữ hoặc chuẩn giao tiếp đang dùng; không tự giả định mọi toán tử `%` đều là phép dư Euclid.

### Kiểm tra kết quả bằng bất biến

Sau khi nhận Q và R, có thể kiểm tra:

~~~text
A == Q*B + R
0 <= R < B       # với phép chia Euclid và B > 0
~~~

Phép kiểm tra này có chi phí số học riêng nếu được thực hiện trên số nguyên lớn. Trong bài kiểm thử, nó hữu ích để xác minh kết quả; trong thuật toán sản xuất, không nhất thiết phải chạy lại phép nhân và so sánh sau mỗi phép chia.

## 17. Những lỗi thường gặp khi phân tích

- **Coi phép chia là O(1) trong mọi mô hình:** chi phí hằng số chỉ phù hợp với toán hạng nằm trong một từ máy có độ rộng cố định và mô hình tính phép chia là nguyên thủy.
- **Chỉ ghi số bit của số bị chia:** số bit b của số chia quyết định chi phí so sánh/trừ mỗi vòng và số vòng thương phải tạo.
- **Dùng O(ab) mà quên điều kiện:** công thức chia dài này được dùng cho a >= b >= 1; nếu a < b, thương bằng 0 và xử lý khác.
- **Nhầm độ dài thương với độ dài số bị chia:** thương có tối đa a-b+1 bit khi A >= B, không phải luôn a bit.
- **Nói mọi phép chia hai số n bit là O(n^2):** nếu cả hai có cùng n bit, thương chỉ có thể là 0 hoặc 1; so sánh và có thể trừ một lần là O(n).
- **Bỏ qua chi phí đầu ra:** tạo chuỗi bit hoặc chuỗi thập phân có thể tốn thêm thời gian tuyến tính hoặc hơn tùy chuyển đổi cơ số.
- **Đánh đồng chia cho hằng số với chia cho số có b bit thay đổi:** cận O(a) của chia cho hằng số không áp dụng khi b tăng theo đầu vào.
- **Giả định phép lấy dư luôn rẻ hơn phép chia:** với chia tổng quát, thường phải thực hiện các bước tương tự để xác định số dư.
- **Bỏ qua số âm và số 0:** quy ước dấu và phép chia cho 0 ảnh hưởng tính đúng đắn.
- **Dùng benchmark một cặp số:** kết quả trên một cặp toán hạng không thể đại diện mọi quan hệ giữa a và b.

## 18. Bài tập tự kiểm tra

### Bài 1: Xác định thương và số dư

Tính thương và số dư của 53 chia 5. Kiểm tra điều kiện của phép chia Euclid.

**Gợi ý trả lời:** Q = 10, R = 3; 53 = 10*5+3 và 0 <= 3 < 5.

### Bài 2: Độ dài toán hạng

Số bị chia có a = 1.200 bit, số chia có b = 200 bit. Chia dài có tối đa bao nhiêu vòng tạo bit thương và cận chi phí là gì?

**Gợi ý trả lời:** tối đa a-b+1 = 1.001 vòng. Mỗi vòng tốn O(b) = O(200) thao tác bit, nên cận là O(1.001*200), hay O((a-b+1)b).

### Bài 3: Hai toán hạng cùng độ dài

Nếu A và B đều có 2.048 bit, vì sao không cần kết luận phép chia dài tốn O(2.048^2)?

**Gợi ý trả lời:** cùng độ dài bit nên A/B < 2. Thương chỉ có thể là 0 hoặc 1. So sánh A với B và có thể trừ một lần, tốn O(2.048) thao tác bit.

### Bài 4: Chia cho hằng số

Vì sao chia một số a bit cho một hằng số dương cố định có thể thực hiện trong O(a) bit operations bằng thuật toán quét bit?

**Gợi ý trả lời:** số dư trung gian luôn nhỏ hơn hằng số B. Mỗi bit đầu vào cập nhật một số có độ dài hằng số và tạo một bit thương, nên có a vòng với chi phí hằng số mỗi vòng.

### Bài 5: Chia cho lũy thừa hai

Tính thương và số dư khi A = 214 và chia cho 8. Viết phép tính bằng dịch bit.

**Gợi ý trả lời:** 8 = 2^3. 214 có dạng 11010110₂; dịch phải 3 bit được 11010₂ = 26, ba bit thấp là 110₂ = 6. Vậy Q = 26, R = 6.

### Bài 6: Phân biệt mô hình

Một CPU có lệnh chia hai số nguyên 64 bit. Có thể kết luận phép chia hai số nguyên 10.000 bit là O(1) không?

**Gợi ý trả lời:** không. Lệnh phần cứng xử lý toán hạng trong một từ 64 bit. Số nguyên 10.000 bit cần nhiều từ và nhiều thao tác. Trong mô hình bit, chi phí phụ thuộc a và b.

## Kết luận

Phép chia và lấy dư phải được phân tích theo độ dài bit của cả số bị chia và số chia. Với A có a bit, B có b bit và A >= B > 0, chia nhị phân dài tạo tối đa a-b+1 bit thương; mỗi vòng so sánh và có thể trừ một số có O(b) bit. Vì vậy, cận chi phí là O((a-b+1)b), thường được chặn đơn giản bởi O(ab). Nếu a < b, thương bằng 0 và số dư là A.

Độ dài hai toán hạng quyết định miền chi phí. Chia cho số nhỏ cố định có thể tuyến tính theo a; chia cho lũy thừa hai dùng dịch bit và lấy các bit thấp; chia tổng quát có thể cần nhiều vòng và nhiều thao tác trên bit. Với các số rất lớn và thương dài, thuật toán chia nhanh có thể tận dụng phép nhân nhanh, nhưng cần quản lý độ chính xác và hiệu chỉnh kết quả.

Khi phân tích một chương trình thực tế, hãy ghi rõ mô hình bit hay word-RAM, độ dài a và b, quy ước số âm, chi phí đọc/chuyển đổi/ghi kết quả và số lần phép chia được gọi. Điều đó giúp dự đoán đúng chi phí trong số học chính xác, chuyển đổi cơ số, xử lý modulo và các ứng dụng dùng số nguyên lớn.
