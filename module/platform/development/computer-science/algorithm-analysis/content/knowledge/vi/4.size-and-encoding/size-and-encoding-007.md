# Mã nhị phân, mã một ngôi và ảnh hưởng đến phân loại đa thức

Khi phân tích một thuật toán, ta thường nói thời gian chạy là O(n), O(n log n) hoặc O(2^n). Những ký hiệu này chỉ có ý nghĩa đầy đủ khi ta xác định n đo điều gì. Với dữ liệu số, có một khác biệt rất lớn giữa giá trị của số và số ký tự hoặc số bit dùng để biểu diễn số đó. Số nguyên N có thể được viết bằng khoảng log₂(N) bit ở hệ nhị phân, nhưng cần N ký hiệu trong cách mã hóa một ngôi. Vì vậy, một thuật toán chạy tuyến tính theo giá trị N có thể là đa thức theo độ dài mã một ngôi, nhưng là hàm mũ theo độ dài mã nhị phân.

Trong module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, ta đánh giá thuật toán theo quy mô đầu vào bằng ký pháp tiệm cận, phân tích vòng lặp, hệ thức truy hồi, xác suất, cận dưới và đo thực nghiệm. Muốn phân loại thời gian là đa thức một cách chính xác, trước hết phải hiểu cách đầu vào được mã hóa và đo kích thước theo độ dài biểu diễn. Bài học này tập trung vào mã nhị phân, mã một ngôi, mô hình chi phí theo bit và thuật toán giả đa thức.

Sau bài học, bạn có thể:

- Mô tả cách biểu diễn một số nguyên bằng mã nhị phân và mã một ngôi.
- Tính hoặc ước lượng độ dài biểu diễn của dữ liệu số.
- Giải thích vì sao thời gian đa thức phải được đo theo độ dài đầu vào đã mã hóa.
- Phân biệt thuật toán đa thức với thuật toán giả đa thức.
- Phân tích ví dụ mà cùng một thuật toán có phân loại khác nhau dưới mã nhị phân và mã một ngôi.
- Nhận biết tác động của độ dài số lớn đến chi phí phép toán và kích thước đầu ra.

## 1. Kích thước đầu vào là độ dài biểu diễn

Trong phân tích độ phức tạp, ký hiệu n thường đại diện cho kích thước đầu vào. Với một mảng, n có thể là số phần tử. Với đồ thị, kích thước có thể được mô tả bằng số đỉnh V, số cạnh E và độ dài biểu diễn các nhãn. Nhưng với một số nguyên N, ta cần phân biệt:

- **Giá trị số:** độ lớn toán học của N.
- **Độ dài biểu diễn:** số ký hiệu cần dùng để mã hóa N theo một quy ước nhất định.

Hai đại lượng này không tăng cùng tốc độ. Một số có giá trị rất lớn vẫn có thể được biểu diễn bằng một chuỗi bit tương đối ngắn.

### 1.1. Vì sao phân biệt hai đại lượng?

Xét N = 1.000.000.000. Giá trị này là một tỷ, nhưng biểu diễn nhị phân chỉ cần khoảng 30 bit. Nếu thuật toán thực hiện một lượt cho mỗi đơn vị từ 1 đến N, nó thực hiện khoảng một tỷ lượt, dù đầu vào chỉ dài khoảng 30 bit khi ghi N dưới dạng nhị phân.

Khi nghiên cứu độ phức tạp tính toán, ta thường đo thời gian theo độ dài của chuỗi đầu vào. Gọi L là độ dài biểu diễn. Một thuật toán có thời gian đa thức nếu tồn tại hằng số c, k sao cho thời gian không vượt quá cL^k với L đủ lớn, theo mô hình tính toán đang xét.

Nếu thay L bằng giá trị số N mà không nêu quy ước mã hóa, ta có thể phân loại sai thuật toán. Một thuật toán O(N) là tuyến tính theo giá trị N, nhưng có thể không phải thời gian đa thức theo số bit của N.

### 1.2. Độ dài của một đầu vào gồm nhiều thành phần

Đầu vào thường không chỉ là một số. Ví dụ, một bài toán có n số nguyên a₁, a₂, ..., aₙ. Độ dài đầu vào phải tính cả:

- Số lượng phần tử.
- Độ dài biểu diễn của từng số.
- Dấu phân cách hoặc cấu trúc dùng để xác định ranh giới các trường.
- Các thông tin phụ như số phần tử, kích thước ma trận hoặc nhãn đỉnh.

Nếu các số được mã hóa nhị phân, độ dài tổng quát có dạng gần với tổng độ dài bit của các số cộng chi phí mô tả cấu trúc. Không thể chỉ lấy n làm kích thước nếu mỗi phần tử có thể chứa một số nguyên với số bit rất lớn.

Với dữ liệu có kích thước cố định cho mỗi phần tử, n thường là đại diện phù hợp. Với số nguyên có độ dài thay đổi, cần tính cả số bit của từng giá trị.

## 2. Mã nhị phân

Mã nhị phân biểu diễn số nguyên không âm bằng các chữ số 0 và 1. Mỗi vị trí tương ứng với một lũy thừa của 2.

Ví dụ:

    13 = 1101₂
       = 1*2^3 + 1*2^2 + 0*2^1 + 1*2^0

Số 13 cần 4 bit. Số 8 cần 4 bit nếu viết theo dạng chuẩn là 1000₂.

Với số nguyên dương N, độ dài nhị phân không có số 0 thừa ở đầu là:

    L₂(N) = floor(log₂ N) + 1

Vì vậy:

    2^(L-1) <= N < 2^L

với L là số bit của N.

Điều này cho thấy số có L bit có thể có giá trị lớn đến gần 2^L. Giá trị số tăng theo hàm mũ của độ dài biểu diễn.

### 2.1. Ví dụ độ dài nhị phân

| Giá trị N | Biểu diễn nhị phân | Số bit |
|---:|---|---:|
| 1 | 1 | 1 |
| 2 | 10 | 2 |
| 7 | 111 | 3 |
| 8 | 1000 | 4 |
| 13 | 1101 | 4 |
| 31 | 11111 | 5 |
| 32 | 100000 | 6 |
| 1.000 | 1111101000 | 10 |

Mỗi khi số bit tăng thêm 1, miền giá trị có thể biểu diễn gần như tăng gấp đôi. Do đó, không thể xem số bit và giá trị số là hai cách viết tương đương.

### 2.2. Số 0 và số nguyên có dấu

Số 0 thường được biểu diễn bằng một bit 0. Với số nguyên âm, có nhiều quy ước như dấu và độ lớn, bù hai hoặc mã hóa có dấu khác. Độ dài biểu diễn khi đó còn bao gồm thông tin dấu hoặc một quy ước xác định dấu.

Trong phân tích tiệm cận, những khác biệt nhỏ như thêm một bit dấu thường không làm thay đổi bậc độ dài. Tuy nhiên, cần biết quy ước cụ thể khi tính giới hạn biểu diễn, tràn số hoặc chi phí thao tác ở mức bit.

## 3. Mã một ngôi

Mã một ngôi (*unary encoding*) biểu diễn số nguyên không âm N bằng N ký hiệu giống nhau, thường là N ký tự 1. Có thể thêm một ký hiệu kết thúc để phân biệt ranh giới giữa các số.

Ví dụ:

| Giá trị N | Mã một ngôi minh họa | Độ dài phần dữ liệu |
|---:|---|---:|
| 0 | chuỗi rỗng hoặc ký hiệu riêng | 0 hoặc 1 |
| 1 | 1 | 1 |
| 2 | 11 | 2 |
| 3 | 111 | 3 |
| 5 | 11111 | 5 |
| 8 | 11111111 | 8 |
| 13 | 1111111111111 | 13 |

Với N dương, độ dài mã một ngôi là:

    L₁(N) = N

Nếu dùng thêm ký hiệu kết thúc, độ dài là N + 1. Thành phần cộng thêm hằng số không làm thay đổi bậc tiệm cận.

### 3.1. So sánh trực tiếp

Với số nguyên dương N:

    L₂(N) = floor(log₂ N) + 1
    L₁(N) = N

Ví dụ, số 1.000.000.000 cần khoảng 30 bit trong mã nhị phân nhưng cần một tỷ ký hiệu 1 trong mã một ngôi. Mã một ngôi dễ mô tả và có thể thuận tiện trong một số chứng minh lý thuyết, nhưng rất tốn chỗ cho số lớn.

Mã một ngôi làm cho độ dài biểu diễn tỷ lệ trực tiếp với giá trị số. Mã nhị phân nén giá trị theo logarit. Chính khác biệt này có thể thay đổi việc một thuật toán được xem là đa thức hay hàm mũ theo độ dài đầu vào.

## 4. Thời gian đa thức được đo theo độ dài mã hóa

Một thuật toán được gọi là có thời gian đa thức nếu thời gian chạy được chặn bởi một đa thức theo độ dài chuỗi đầu vào. Nếu đầu vào có L bit hoặc ký hiệu, ta xem xét cận dạng:

    T(L) = O(L^k)

với k là hằng số không phụ thuộc đầu vào.

Cách đo này là nền tảng khi định nghĩa các lớp độ phức tạp như P và NP. Một thuật toán không thể được gọi là đa thức chỉ vì thời gian chạy là đa thức theo giá trị số của một tham số, nếu tham số đó có thể lớn theo hàm mũ so với độ dài biểu diễn.

### 4.1. Một vòng lặp chạy đến N

Xét thuật toán:

    i = 1
    while i <= N:
        do_constant_work()
        i = i + 1

Vòng lặp thực hiện N lượt. Thời gian là O(N), giả sử mỗi lượt có chi phí hằng số theo mô hình đang xét.

**Nếu N được mã hóa một ngôi:** độ dài đầu vào L xấp xỉ N. Thời gian O(N) trở thành O(L), tức đa thức theo độ dài đầu vào.

**Nếu N được mã hóa nhị phân:** độ dài đầu vào L xấp xỉ log₂(N). Ta có N < 2^L, và N có thể gần 2^L. Thời gian O(N) có thể là O(2^L), tức hàm mũ theo độ dài đầu vào.

Cùng một vòng lặp, cùng giá trị N, nhưng cách mã hóa làm thay đổi độ dài đầu vào và do đó thay đổi phân loại thời gian theo L.

### 4.2. Bảng so sánh

| Đặc điểm | Mã nhị phân | Mã một ngôi |
|---|---|---|
| Độ dài biểu diễn N | Θ(log N) | Θ(N) |
| Giá trị lớn nhất với L ký hiệu | Cỡ 2^L | Cỡ L |
| Lưu số lớn | Tiết kiệm | Tốn nhiều ký hiệu |
| Thuật toán O(N) theo giá trị | Có thể là hàm mũ theo L | Là đa thức theo L |
| Chuyển sang dạng còn lại | Nhị phân sang một ngôi có thể cần thời gian theo N | Một ngôi sang nhị phân có thể làm trong thời gian đa thức theo độ dài mã một ngôi |

Chuyển một số từ một ngôi sang nhị phân có thể đếm số ký hiệu rồi viết kết quả nhị phân. Số bước xử lý tỷ lệ với độ dài mã một ngôi, cộng chi phí xử lý số đếm. Ngược lại, chuyển từ nhị phân sang một ngôi phải xuất ra N ký hiệu; nếu N có L bit thì đầu ra có thể dài theo 2^L. Chỉ riêng việc ghi đầu ra đã có thể cần thời gian hàm mũ theo L.

## 5. Vì sao thuật toán giả đa thức xuất hiện?

Một thuật toán **giả đa thức** (*pseudo-polynomial*) có thời gian đa thức theo giá trị số của các tham số và theo số lượng phần tử, nhưng không nhất thiết đa thức theo tổng độ dài bit của đầu vào.

Thuật toán giả đa thức thường xuất hiện trong các bài toán tối ưu tổ hợp có trọng số hoặc dung lượng nguyên. Nó có thể rất hữu ích khi các giá trị số nhỏ, nhưng không bảo đảm thời gian đa thức khi các giá trị được mã hóa nhị phân và có thể rất lớn.

### 5.1. Ví dụ: bài toán tổng tập con

Cho n số nguyên dương w₁, w₂, ..., wₙ và một mục tiêu T. Hỏi có tồn tại một tập con có tổng đúng bằng T hay không?

Một quy hoạch động kinh điển dùng trạng thái theo tổng đạt được từ 0 đến T. Có thể xây dựng bảng với n bước và T + 1 trạng thái mỗi bước, cho thời gian O(nT) và bộ nhớ O(T) nếu tối ưu theo chiều.

Đây là thời gian đa thức theo n và giá trị T. Nhưng nếu T được mã hóa nhị phân, độ dài biểu diễn của T chỉ là khoảng log₂(T). Vì vậy, O(nT) không phải đa thức theo độ dài bit của T trong trường hợp tổng quát.

Nếu T được mã hóa một ngôi, độ dài biểu diễn của T là Θ(T). Khi đó, O(nT) là đa thức theo kích thước đầu vào, giả sử cách mã hóa các trọng số và các phần còn lại cũng được tính đầy đủ.

Vì vậy, quy hoạch động O(nT) được gọi là giả đa thức đối với phiên bản mã nhị phân. Nó vẫn có thể chạy tốt khi T vừa phải, nhưng không tạo ra bảo đảm đa thức theo số bit cho mọi đầu vào.

### 5.2. Ví dụ: bài toán ba lô

Trong bài toán ba lô 0/1, mỗi vật có trọng lượng và giá trị, ta chọn một số vật sao cho tổng trọng lượng không vượt quá sức chứa W và tổng giá trị được tối đa hóa.

Một thuật toán quy hoạch động phổ biến có thời gian O(nW), với n là số vật và W là sức chứa nguyên. Đây là thời gian giả đa thức nếu W được mã hóa nhị phân. W có thể rất lớn dù chỉ cần ít bit để biểu diễn.

Nếu W nhỏ, quy hoạch động theo sức chứa có thể là lựa chọn hiệu quả. Nếu W rất lớn nhưng có ít bit, cần xem xét thuật toán khác, chẳng hạn quy hoạch động theo tổng giá trị khi phù hợp, xấp xỉ, tham số hóa hoặc phương pháp tìm kiếm có cắt tỉa.

### 5.3. Đa thức theo giá trị không đồng nghĩa đa thức theo đầu vào

Giả sử một thuật toán có thời gian O(nW). Để kết luận nó là đa thức theo đầu vào, cần so sánh W với độ dài mã hóa của W.

- Nếu W được mã hóa một ngôi, W tỷ lệ với số ký hiệu biểu diễn W.
- Nếu W được mã hóa nhị phân, độ dài chỉ tỷ lệ với log W.
- Nếu W không bị chặn bởi một đa thức theo độ dài mã, thuật toán có thể mất thời gian hàm mũ theo số bit.

Do đó, khi thấy một cận như O(nT), O(nW) hoặc O(nC), hãy hỏi tham số T, W, C là giá trị số hay độ dài biểu diễn. Đây là bước cần thiết để phân biệt thời gian đa thức và giả đa thức.

## 6. Mô hình bit và mô hình chi phí đơn vị

Không chỉ số lượt lặp mới phụ thuộc cách mã hóa. Chi phí của từng phép toán cũng có thể thay đổi theo số bit của toán hạng.

### 6.1. Mô hình chi phí đơn vị

Trong mô hình chi phí đơn vị (*unit-cost model*), một số phép toán cơ bản như cộng, so sánh hoặc nhân được giả định có chi phí O(1), bất kể số toán hạng lớn đến đâu.

Mô hình này tiện cho việc phân tích thuật toán trên số nguyên có kích thước máy cố định hoặc khi muốn tập trung vào cấu trúc điều khiển. Tuy nhiên, nếu số nguyên có thể có số bit tùy ý, giả định mọi phép toán đều O(1) có thể đánh giá thấp chi phí thực.

Ví dụ, cộng hai số nguyên có hàng triệu bit không tốn thời gian tương đương cộng hai số nguyên 32 bit trong một máy tính thông thường.

### 6.2. Mô hình chi phí theo bit

Trong mô hình bit (*bit-cost model*), ta tính chi phí theo độ dài biểu diễn của toán hạng và kết quả.

Một số ước lượng cơ bản cho hai số có tối đa L bit:

- Cộng hoặc trừ theo thuật toán phổ thông cần O(L) thao tác bit.
- So sánh cần tối đa O(L) thao tác trong trường hợp phải xem nhiều bit.
- Nhân theo thuật toán phổ thông cần O(L²) thao tác bit.
- Chia số nguyên có thể thực hiện bằng thuật toán đa thức theo L; các thuật toán nhanh hơn có thể cải thiện cận nhưng không cần giả định chi phí hằng số.

Các cận này cho thấy phép toán số học vẫn có thể hiệu quả theo độ dài bit, nhưng không phải tất cả đều có chi phí hằng số.

### 6.3. Ví dụ về tổng nhiều số lớn

Giả sử cần cộng n số nguyên, mỗi số có tối đa L bit. Nếu dùng thuật toán cộng thông thường, mỗi phép cộng hai số có chi phí O(L) hoặc theo độ dài kết quả. Cộng lần lượt n số cho chi phí cỡ O(nL) trong mô hình đơn giản, với điều kiện độ dài kết quả không vượt quá một bậc lớn hơn đáng kể.

Nếu phân tích theo mô hình chi phí đơn vị, ta có thể chỉ đếm n - 1 phép cộng và kết luận O(n). Hai kết quả không mâu thuẫn; chúng dùng hai mô hình chi phí khác nhau. Khi đầu vào là số nguyên lớn tùy ý, mô hình bit thường phản ánh rõ hơn chi phí biểu diễn và thao tác dữ liệu.

## 7. Mã hóa có thể thay đổi lớp độ phức tạp như thế nào?

Các lớp độ phức tạp được định nghĩa trên chuỗi đầu vào. Với bài toán quyết định, thuật toán phải đọc một chuỗi mã hóa và trả lời Có hoặc Không. Do đó, cách mã hóa đối tượng toán học là một phần của định nghĩa bài toán tính toán.

### 7.1. Hai phiên bản của một bài toán

Có thể định nghĩa hai phiên bản:

- **Phiên bản nhị phân:** các số nguyên được viết bằng mã nhị phân chuẩn.
- **Phiên bản một ngôi:** các số nguyên được viết bằng mã một ngôi.

Hai phiên bản có thể mô tả cùng một câu hỏi toán học, nhưng độ dài đầu vào khác nhau. Một thuật toán chạy đa thức theo độ dài một ngôi chưa chắc chạy đa thức theo độ dài nhị phân.

Với cùng giá trị N, mã nhị phân ngắn hơn mã một ngôi rất nhiều. Một thuật toán thực hiện N bước có thể được xem là tuyến tính theo độ dài một ngôi nhưng hàm mũ theo độ dài nhị phân.

### 7.2. Khi nào thay đổi cách mã hóa không làm đổi phân loại?

Không phải mọi thay đổi mã hóa đều làm thay đổi lớp độ phức tạp. Nếu hai cách mã hóa có thể chuyển đổi qua lại bằng thuật toán chạy trong thời gian đa thức theo độ dài đầu vào, và độ dài mã của mỗi bên cũng bị chặn bởi đa thức theo độ dài bên kia, thì chúng được xem là tương đương về mặt đa thức đối với nhiều mục đích phân loại.

Ví dụ, một số cách mã hóa đồ thị đơn giản có thể khác nhau về độ dài nhưng chuyển đổi qua lại trong thời gian đa thức theo kích thước đầu vào. Khi đó, việc chọn một cách biểu diễn hợp lý không làm thay đổi câu hỏi một bài toán có thuật toán đa thức hay không.

Mã nhị phân và mã một ngôi của một số nguyên không có quan hệ đa thức hai chiều theo giá trị không bị chặn:

- Từ một ngôi sang nhị phân: độ dài giảm mạnh, và có thể thực hiện trong thời gian đa thức theo độ dài mã một ngôi.
- Từ nhị phân sang một ngôi: đầu ra có thể dài theo giá trị N, tức theo hàm mũ của số bit đầu vào.

Vì chiều chuyển đổi thứ hai có thể cần thời gian hàm mũ, hai cách mã hóa này không tương đương đa thức trong trường hợp tổng quát.

### 7.3. Hệ quả khi nói về P và NP

P và NP được định nghĩa dựa trên độ dài đầu vào. Khi một số nguyên có thể được biểu diễn bằng mã nhị phân hoặc một ngôi, cần nêu rõ phiên bản bài toán đang xét.

Một thuật toán giả đa thức không tự động chứng minh bài toán thuộc P trong phiên bản nhị phân. Ngược lại, nếu một bài toán có thuật toán đa thức theo độ dài mã nhị phân, thì việc cung cấp số đó dưới dạng một ngôi thường không làm khó hơn về mặt tiệm cận: ta có thể chuyển đầu vào một ngôi sang nhị phân trong thời gian đa thức theo độ dài một ngôi rồi chạy thuật toán nhị phân.

Sự khác biệt này thường quan trọng khi nghiên cứu các bài toán NP-khó yếu (*weakly NP-hard*) và các thuật toán quy hoạch động giả đa thức. Không nên suy rộng rằng mọi bài toán NP-khó đều trở thành dễ khi mã hóa một ngôi; tác động phụ thuộc cấu trúc cụ thể của bài toán và tham số được mã hóa.

## 8. Kích thước đầu ra cũng là một giới hạn

Một thuật toán không thể xuất ra một chuỗi dài hơn số thao tác mà nó thực hiện, nếu mô hình tính toán tính chi phí ghi từng ký hiệu. Vì vậy, độ dài đầu ra là một cận dưới tự nhiên cho thời gian chạy.

Xét bài toán: nhận số nguyên N ở dạng nhị phân và in ra N ký hiệu 1 theo mã một ngôi.

Đầu vào có L bit, với N có thể gần 2^L. Đầu ra có N ký hiệu. Chỉ riêng việc ghi N ký hiệu đã cần Ω(N) thời gian, có thể là hàm mũ theo L.

Điều này không phải do thuật toán kém tối ưu. Bất kỳ thuật toán nào phải tạo ra đầy đủ đầu ra theo yêu cầu đều cần ít nhất thời gian tỷ lệ với độ dài đầu ra. Nếu muốn một thuật toán chạy nhanh theo số bit đầu vào, đặc tả có thể yêu cầu trả về dạng nén hoặc một biểu diễn ngắn khác thay vì chuỗi một ngôi khổng lồ.

Khi phân tích bài toán, hãy kiểm tra cả ba đại lượng:

- Độ dài đầu vào.
- Chi phí tính toán để tạo kết quả.
- Độ dài đầu ra cần ghi.

Đầu ra có thể là nguyên nhân khiến một yêu cầu không thể được đáp ứng trong thời gian đa thức theo độ dài đầu vào, ngay cả khi phép tính cốt lõi rất đơn giản.

## 9. Các ví dụ tổng hợp

### 9.1. So sánh N với một ngưỡng cố định

Bài toán nhận N và hỏi N có lớn hơn 1000 không. Dù N rất lớn, chỉ cần đọc và so sánh các bit theo độ dài biểu diễn. Thuật toán có thời gian đa thức theo số bit. Việc N được mã hóa nhị phân hay một ngôi không tạo ra khó khăn về bản chất.

### 9.2. In tất cả số từ 1 đến N

Thuật toán có N lượt. Với mã một ngôi, L = Θ(N), nên thời gian O(N) là tuyến tính theo L. Với mã nhị phân, L = Θ(log N), nên thời gian có thể là O(2^L). Nếu mỗi số được in bằng nhị phân, tổng độ dài đầu ra cũng phải được tính; nhưng số lượng N kết quả vẫn khiến đầu ra tăng rất nhanh.

### 9.3. Tính tổng từ 1 đến N

Cách lặp:

    total = 0
    for i = 1 to N:
        total = total + i

thực hiện N lượt. Nếu N được mã hóa nhị phân, số lượt là hàm mũ theo số bit của N.

Ta có thể dùng công thức:

    total = N * (N + 1) / 2

Công thức chỉ cần một số phép toán số học lớn, nhưng chi phí phải được đánh giá theo độ dài bit của các toán hạng và kết quả. Với phép nhân số nguyên lớn, không thể mặc định toàn bộ phép tính là O(1). Dù vậy, các phép toán số học chuẩn có thể thực hiện trong thời gian đa thức theo số bit, nên cách dùng công thức có thể hiệu quả hơn rất nhiều so với vòng lặp N lượt.

Ví dụ này cho thấy thay đổi thuật toán có thể làm thay đổi độ phức tạp theo độ dài biểu diễn, chứ không chỉ thay đổi hằng số.

### 9.4. Quy hoạch động theo tổng mục tiêu

Với bài toán tổng tập con, quy hoạch động O(nT) có thể phù hợp khi T nhỏ. Nếu T được biểu diễn bằng một chuỗi nhị phân ngắn nhưng giá trị rất lớn, bảng có T + 1 trạng thái có thể không khả thi. Đây là ví dụ điển hình của thuật toán giả đa thức.

## 10. Quy trình phân tích một bài toán có số nguyên

Khi gặp một thuật toán dùng tham số số nguyên N, W, T hoặc C, hãy thực hiện các bước sau:

1. **Xác định cách mã hóa.** Số được biểu diễn bằng nhị phân, một ngôi, thập phân hay một định dạng khác?
2. **Tính độ dài biểu diễn.** Gọi L là số bit hoặc ký hiệu cần thiết; viết quan hệ giữa L và giá trị số.
3. **Xác định biến kích thước đầy đủ.** Nếu đầu vào có nhiều số, tính tổng độ dài các số và chi phí mô tả cấu trúc.
4. **Đọc lại cận thời gian.** Cận đang phụ thuộc vào số phần tử, giá trị số hay số bit?
5. **Thay giá trị bằng hàm của độ dài mã.** Ví dụ, nếu N có L bit thì N có thể đạt cỡ 2^L.
6. **Phân loại.** Nếu cận là đa thức theo L, thuật toán là đa thức trong mô hình đã chọn. Nếu cận là đa thức theo giá trị nhưng có thể hàm mũ theo L, thuật toán có thể là giả đa thức.
7. **Tính chi phí số học.** Với số nguyên lớn, ước lượng chi phí cộng, nhân, chia và so sánh theo số bit.
8. **Kiểm tra đầu ra.** Nếu kết quả có thể dài theo giá trị số, tính cả cận dưới do việc ghi đầu ra.

Quy trình này giúp tránh kết luận dựa trên ký hiệu O mà chưa xác định biến n. Nó cũng giúp giải thích tại sao một thuật toán quy hoạch động có thể hiệu quả trên dữ liệu thực tế có giá trị nhỏ nhưng không phải thuật toán đa thức theo kích thước mã nhị phân tổng quát.

## 11. Bài tập tự kiểm tra

### Bài 1: Tính độ dài mã

Số nguyên dương N = 255 được biểu diễn bằng mã nhị phân chuẩn và mã một ngôi. Hãy tính số ký hiệu trong mỗi cách biểu diễn.

**Đáp án tham khảo:** 255 = 11111111₂, cần 8 bit. Mã một ngôi cần 255 ký hiệu 1. Hai độ dài khác nhau theo cấp độ: 8 so với 255.

### Bài 2: Phân loại vòng lặp

Một thuật toán nhận N ở dạng nhị phân và thực hiện N lượt lặp, mỗi lượt có chi phí hằng số. Thuật toán có thời gian đa thức theo độ dài đầu vào không?

**Đáp án tham khảo:** Không có bảo đảm như vậy. Nếu L là số bit của N thì N có thể gần 2^L. Thời gian O(N) có thể là hàm mũ theo L. Nếu N được mã hóa một ngôi thì thời gian O(N) là tuyến tính theo độ dài mã.

### Bài 3: Nhận diện thuật toán giả đa thức

Một thuật toán quy hoạch động có thời gian O(nT), trong đó n là số phần tử và T là tổng mục tiêu được mã hóa nhị phân. Vì sao cận này chưa chứng minh thuật toán chạy đa thức theo đầu vào?

**Đáp án tham khảo:** Độ dài nhị phân của T chỉ là Θ(log T). Giá trị T có thể tăng theo hàm mũ của số bit, nên O(nT) có thể là hàm mũ theo độ dài mã. Đây là cận giả đa thức.

### Bài 4: Mô hình chi phí

Một thuật toán cộng n số nguyên, mỗi số có tối đa L bit. Vì sao kết luận O(n) phép cộng chưa mô tả đầy đủ thời gian trong mô hình bit?

**Đáp án tham khảo:** O(n) chỉ đếm số phép cộng. Mỗi phép cộng số nguyên L bit cần chi phí phụ thuộc L, thường là O(L) với thuật toán cộng phổ thông. Vì vậy tổng chi phí bit có thể ở mức O(nL), tùy độ dài kết quả trung gian.

### Bài 5: Độ dài đầu ra

Một chương trình nhận N ở dạng nhị phân và phải in N ký tự. Nếu N có L bit, tại sao không thể luôn in kết quả trong thời gian đa thức theo L?

**Đáp án tham khảo:** N có thể gần 2^L, và đầu ra chứa N ký tự. Chỉ riêng việc ghi đủ các ký tự đã cần Ω(N) thao tác, tức có thể là hàm mũ theo L.

## 12. Ghi nhớ

Độ phức tạp thời gian được phân loại theo độ dài biểu diễn đầu vào. Với số nguyên N, mã nhị phân cần Θ(log N) bit, còn mã một ngôi cần Θ(N) ký hiệu. Vì vậy, thuật toán chạy đa thức theo giá trị số chưa chắc đa thức theo độ dài mã nhị phân.

Khi gặp cận O(nT), O(nW) hoặc O(nN), hãy xác định các tham số đó là số lượng phần tử, giá trị số hay độ dài mã. Nếu thời gian đa thức theo giá trị nhưng không đa thức theo số bit, đó có thể là thuật toán giả đa thức. Cuối cùng, với số nguyên lớn, hãy tính chi phí phép toán theo bit và tính cả độ dài đầu ra; hai yếu tố này có thể thay đổi đáng kể đánh giá hiệu quả của thuật toán.
