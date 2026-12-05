# Mô hình tính chi phí

## Mô hình word-RAM và giới hạn kích thước từ máy

Khi phân tích thuật toán, ta cần một mô hình để xác định thao tác nào được tính là một đơn vị công việc, thao tác nào phải tốn nhiều bước và dữ liệu có thể biểu diễn đến đâu. Mô hình word-RAM (Random Access Machine với từ máy) là một mô hình phổ biến để phân tích thuật toán trên máy tính hiện đại. Mô hình này xem bộ nhớ là một tập các ô có thể truy cập trực tiếp, mỗi ô chứa một từ gồm một số bit cố định theo tham số của mô hình.

Mô hình word-RAM giúp giải thích vì sao nhiều phép toán trên số nguyên máy, phép truy cập mảng và thao tác bit được xem là thời gian hằng số. Tuy nhiên, giả định đó chỉ đúng khi dữ liệu và kết quả của phép toán vừa trong một từ máy, đồng thời phép toán thuộc tập lệnh nguyên thủy mà mô hình cho phép. Khi số nguyên lớn hơn một từ, địa chỉ vượt quá phạm vi biểu diễn hoặc phép tính có thể tràn, ta phải tính thêm chi phí hoặc điều chỉnh mô hình.

Bài học thuộc chương **Mô hình tính chi phí** của module COMPUTER_SCIENCE_ALGORITHM_ANALYSIS. Module nghiên cứu tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng ký pháp tiệm cận, phân tích vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời xem xét cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm. Mô hình word-RAM là một nền tảng để hiểu chi phí của thao tác trên dữ liệu số và giới hạn vật lý của biểu diễn.

Sau bài học, người học có thể:

- Giải thích từ máy và mô hình word-RAM.
- Nêu những thao tác thường được tính là một bước trong một biến thể word-RAM cụ thể.
- Liên hệ độ dài từ máy với kích thước đầu vào và không gian địa chỉ.
- Xác định khi nào số nguyên, chỉ số hoặc kết quả phép tính không còn vừa trong một từ.
- Phân biệt chi phí theo thao tác từ máy với chi phí theo bit.
- Phân tích ví dụ số nguyên nhiều từ, mảng, bộ bit và phép tính có nguy cơ tràn.
- Chọn giả định mô hình phù hợp và ghi rõ giới hạn của kết luận độ phức tạp.

## 1. Từ máy là gì?

Máy tính xử lý dữ liệu ở dạng bit. Một **từ máy** (machine word) là một nhóm bit có độ dài w mà kiến trúc hoặc mô hình trừu tượng xem là đơn vị dữ liệu cơ bản cho nhiều thao tác của bộ xử lý.

Nếu một từ có w bit, nó có thể biểu diễn \(2^w\) mẫu bit khác nhau. Với số nguyên không dấu, miền giá trị thường là:

\[
0 \le x \le 2^w-1
\]

Với số nguyên có dấu theo biểu diễn bù hai, miền giá trị là:

\[
-2^{w-1} \le x \le 2^{w-1}-1
\]

Ví dụ, nếu w = 8:

- Số nguyên không dấu biểu diễn được từ 0 đến 255.
- Số nguyên có dấu bù hai biểu diễn được từ -128 đến 127.

Một từ máy không nhất thiết tương ứng với một kiểu dữ liệu duy nhất trong mọi ngôn ngữ. Một kiến trúc có thể có thanh ghi nguyên 64 bit, nhưng kiểu số nguyên trong ngôn ngữ có thể có kích thước khác tùy nền tảng. Con trỏ, địa chỉ bộ nhớ và số nguyên cũng có thể có độ rộng khác nhau. Vì vậy, khi phân tích, cần nói rõ đang dùng từ máy của mô hình trừu tượng hay một kiểu dữ liệu cụ thể của máy thực.

Độ dài từ máy w được đo bằng bit. Khi w tăng, một từ có thể chứa số lớn hơn và mã hóa được nhiều trạng thái hơn. Tuy nhiên, thao tác trên một từ rộng hơn có thể có chi phí vật lý khác trên các kiến trúc khác nhau. Word-RAM trừu tượng hóa chi phí đó bằng quy ước đơn vị của mô hình.

## 2. Mô hình word-RAM

Word-RAM là mô hình máy truy cập ngẫu nhiên trong đó:

1. Bộ nhớ gồm các ô có thể truy cập theo địa chỉ.
2. Mỗi ô chứa một từ w bit.
3. Địa chỉ của một ô có thể được biểu diễn trong một từ.
4. Các phép toán nguyên thủy được mô hình quy định trên một hoặc một số từ có chi phí đơn vị.
5. Truy cập một ô nhớ theo địa chỉ được tính là một thao tác có chi phí hằng số.

Một biến thể word-RAM thường xem các thao tác sau là O(1), nếu toán hạng và kết quả vừa trong số từ được quy định:

- Đọc hoặc ghi một từ nhớ.
- Cộng, trừ và so sánh số nguyên máy.
- Các phép logic và bit như AND, OR, XOR, NOT.
- Dịch bit sang trái hoặc phải trong giới hạn hợp lệ.
- Một số biến thể còn tính phép nhân, chia, chia lấy dư hoặc các phép toán khác là O(1).

Tập thao tác nguyên thủy không hoàn toàn giống nhau trong mọi tài liệu. Có mô hình cho phép phép nhân trong thời gian hằng số, có mô hình hạn chế phép toán này hoặc đặt điều kiện khác. Vì thế, một phân tích cần nêu rõ tập lệnh được giả định.

### 2.1. Truy cập ngẫu nhiên có nghĩa gì?

Trong word-RAM, truy cập ngẫu nhiên nghĩa là chương trình có thể chọn một địa chỉ và đọc hoặc ghi ô tương ứng với chi phí hằng số, không cần duyệt qua các ô nằm trước địa chỉ đó.

Ví dụ, nếu A là mảng gồm n từ:

    x = A[i]

thì phép lấy A[i] được xem là O(1), miễn là địa chỉ được tính hợp lệ và thao tác đọc một từ thuộc mô hình.

Điều này khác với việc tìm phần tử thứ i trong một danh sách liên kết đơn. Để đến nút thứ i, chương trình thường phải đi qua i liên kết, nên chi phí là O(i) trong trường hợp đó. Cùng một yêu cầu truy cập theo vị trí nhưng cấu trúc dữ liệu và mô hình truy cập làm thay đổi chi phí.

### 2.2. Chi phí đơn vị có điều kiện

Giả sử phép cộng hai số nguyên được xem là một thao tác O(1). Điều đó có nghĩa hai toán hạng và kết quả được biểu diễn trong số từ mà mô hình cho phép. Nếu mỗi số có hàng triệu bit, phép cộng không còn là một phép cộng từ đơn lẻ.

Tương tự, phép so sánh hai khóa 64 bit có thể là một thao tác máy đơn. So sánh hai số nguyên có độ dài hàng nghìn bit phải xem xét nhiều từ hoặc nhiều bit.

Do đó, câu “phép cộng là O(1)” luôn ngầm chứa giả định về kích thước toán hạng và tập thao tác của mô hình.

## 3. Chọn độ dài từ theo kích thước đầu vào

Trong phân tích tiệm cận, w thường không được xem là một hằng số độc lập với kích thước đầu vào. Một giả định phổ biến là:

\[
w = \Theta(\log n)
\]

trong đó n là kích thước đầu vào theo một quy ước cụ thể, chẳng hạn số phần tử hoặc số ô dữ liệu cần địa chỉ hóa.

Lý do quan trọng là một từ phải đủ bit để biểu diễn địa chỉ của các ô nhớ. Nếu cần phân biệt n địa chỉ, cần ít nhất:

\[
w \ge \lceil \log_2 n \rceil
\]

bit, bỏ qua một số khác biệt nhỏ về việc đánh địa chỉ từ 0 hay từ 1 và về đơn vị địa chỉ. Khi n tăng theo cấp số nhân, số bit cần cho một địa chỉ chỉ tăng tuyến tính theo log n.

Ví dụ:

| Số vị trí cần đánh địa chỉ | Số bit tối thiểu để mã hóa địa chỉ |
|---:|---:|
| 16 | 4 |
| 256 | 8 |
| 1.024 | 10 |
| 1.048.576 | 20 |
| Khoảng một tỷ | 30 |

Bảng này minh họa số bit cần để mã hóa số lượng vị trí. Hệ thống thực tế có thể dành một số mẫu địa chỉ cho mục đích đặc biệt hoặc giới hạn không gian địa chỉ khả dụng.

### 3.1. Vì sao thường dùng w = Theta(log n)?

Nếu w quá nhỏ so với log n, một từ không thể chứa địa chỉ cho toàn bộ vùng nhớ có n ô. Nếu w lớn hơn nhiều so với log n, mô hình vẫn có thể hợp lệ nhưng một từ có thể chứa lượng thông tin lớn hơn mức cần thiết để địa chỉ hóa đầu vào.

Giả định w = Theta(log n) tạo ra một mô hình cân bằng thường dùng trong lý thuyết thuật toán:

- Một từ đủ chứa địa chỉ của một vị trí trong đầu vào có kích thước đa thức theo n.
- Các số có giá trị đa thức theo n có thể vừa trong một từ nếu số bit của chúng là O(log n).
- Một số thao tác trên một từ được tính là O(1).
- Dữ liệu có số bit lớn hơn O(log n) phải được biểu diễn bằng nhiều từ hoặc được phân tích bằng mô hình chi tiết hơn.

Không phải bài toán nào cũng có w = Theta(log n). Nếu đầu vào chứa các số rất lớn, độ dài biểu diễn của giá trị có thể là một tham số độc lập. Khi đó nên dùng thêm b để chỉ số bit của một toán hạng và biểu diễn độ phức tạp theo n, b hoặc w tùy bài toán.

### 3.2. Một từ có thể chứa những gì?

Với w = Theta(log n), một từ có thể chứa một số nguyên có giá trị cỡ đa thức theo n. Chẳng hạn, nếu n là số phần tử và mỗi phần tử có giá trị không vượt quá \(n^c\), với c là hằng số, số bit cần để biểu diễn giá trị là:

\[
\lceil \log_2(n^c+1) \rceil = O(\log n)
\]

Vì vậy, giá trị đó có thể vừa trong một từ khi w được chọn đủ lớn theo hằng số c.

Ngược lại, một số nguyên có b bit với b lớn hơn nhiều so với w không thể nằm gọn trong một từ. Ta cần nhiều từ để lưu số đó và phải tính chi phí xử lý chúng.

## 4. Không gian địa chỉ và giới hạn truy cập bộ nhớ

Một từ w bit có \(2^w\) mẫu bit. Nếu mỗi mẫu có thể dùng làm địa chỉ cho một ô, mô hình có thể đánh địa chỉ tối đa \(2^w\) ô. Đây là giới hạn lý thuyết của không gian địa chỉ trong mô hình đơn giản.

Nếu dữ liệu gồm n phần tử và mỗi phần tử chiếm c từ, tổng số ô nhớ cần dùng là c n. Để địa chỉ hóa vùng này, độ dài từ phải thỏa mãn xấp xỉ:

\[
2^w \ge c n
\]

hay:

\[
w \ge \lceil \log_2(cn) \rceil
\]

Vì c là hằng số, điều kiện này vẫn có bậc \(\Theta(\log n)\).

Cần phân biệt **khả năng biểu diễn địa chỉ** với **khả năng cấp phát bộ nhớ thực tế**. Một hệ thống có không gian địa chỉ lý thuyết lớn không có nghĩa máy đang có đủ RAM để cấp phát tất cả các ô đó. Word-RAM thường không mô hình hóa trực tiếp dung lượng RAM vật lý, hệ điều hành, phân mảnh bộ nhớ hay giới hạn tiến trình.

### 4.1. Chỉ số mảng và địa chỉ

Với mảng A gồm n phần tử, chỉ số hợp lệ thường là:

\[
0,1,\ldots,n-1
\]

Chỉ số i cần đủ bit để biểu diễn các giá trị trong phạm vi này. Nếu w đủ lớn, i có thể nằm trong một từ.

Địa chỉ byte của phần tử A[i] có thể được tính theo dạng:

\[
address(A[i]) = base(A) + i \times size
\]

trong đó size là số byte của một phần tử. Trong word-RAM, phép tính địa chỉ này thường được trừu tượng hóa thành thao tác có chi phí hằng số, nếu địa chỉ và các phép toán trung gian vừa trong phạm vi mô hình.

Nếu i hoặc tích i * size vượt quá miền biểu diễn của kiểu địa chỉ, phép tính có thể tràn và tạo địa chỉ sai. Đó là lỗi tính đúng đắn và an toàn bộ nhớ, không đơn thuần là một khác biệt nhỏ về thời gian chạy.

### 4.2. Cận không gian địa chỉ không phải cận dữ liệu

Một từ có thể đủ rộng để biểu diễn địa chỉ của n phần tử, nhưng không nhất thiết đủ rộng để biểu diễn tổng của tất cả giá trị trong mảng.

Ví dụ, mảng có n phần tử, mỗi phần tử là số nguyên không dấu không vượt quá U. Tổng lớn nhất là nU. Để lưu tổng này trong một từ không dấu, cần:

\[
w \ge \lceil \log_2(nU+1) \rceil
\]

Điều kiện địa chỉ hóa có thể chỉ yêu cầu w >= ceil(log2 n), trong khi điều kiện lưu tổng có thể cần nhiều bit hơn nếu U lớn.

Khi phân tích một thuật toán, hãy xét riêng số bit cần cho địa chỉ, chỉ số, từng phần tử, bộ đếm và kết quả trung gian.

## 5. Giới hạn biểu diễn và tràn số

Một từ có độ dài hữu hạn nên chỉ biểu diễn được một miền giá trị hữu hạn. Khi phép tính tạo ra kết quả nằm ngoài miền đó, hành vi phụ thuộc vào kiểu số và ngôn ngữ.

Với số nguyên không dấu w bit, phép cộng trong một số mô hình có thể được hiểu theo modulo \(2^w\):

\[
x+y \pmod {2^w}
\]

Ví dụ, với w = 8, phép cộng 250 + 10 theo modulo 256 cho kết quả 4. Đây là phép cuộn vòng của số không dấu trong mô hình tương ứng.

Với số nguyên có dấu, không nên mặc định mọi ngôn ngữ đều xử lý tràn giống nhau. Một số ngôn ngữ quy định hành vi tràn có dấu, một số có thể coi đó là hành vi không xác định hoặc phát sinh ngoại lệ trong những chế độ nhất định. Phân tích cần tuân theo ngữ nghĩa của ngôn ngữ đang xét.

### 5.1. Tràn trong bộ đếm vòng lặp

Xét:

    for (i = 0; i <= limit; i++) {
        process(i);
    }

Nếu limit bằng giá trị lớn nhất của kiểu số nguyên có dấu, phép tăng i ở lượt cuối có thể gây tràn. Khi đó giả định rằng i sẽ trở thành một số lớn hơn limit có thể không đúng theo ngữ nghĩa máy.

Một cách thiết kế an toàn là dùng kiểu đủ rộng, kiểm tra điều kiện trước phép tăng hoặc thay đổi cách biểu diễn cận để tránh phép toán vượt miền. Cách phù hợp phụ thuộc vào ngôn ngữ và yêu cầu hiệu năng.

### 5.2. Tràn trong phép nhân kích thước

Xét cấp phát mảng có n phần tử, mỗi phần tử chiếm size byte:

    bytes = n * size
    allocate(bytes)

Nếu phép nhân n * size tràn kiểu số nguyên, chương trình có thể yêu cầu cấp phát vùng nhỏ hơn cần thiết. Sau đó, thao tác ghi mảng có nguy cơ vượt biên.

Để đặc tả thao tác cấp phát, cần yêu cầu tích nằm trong miền biểu diễn và trong giới hạn bộ nhớ được hệ thống cho phép. Nếu n và size là số nguyên không âm, điều kiện kiểm tra có thể viết trước phép nhân dưới dạng:

\[
n \le \left\lfloor \frac{MAX}{size} \right\rfloor
\]

với size > 0 và MAX là giá trị lớn nhất của kiểu dùng để lưu số byte.

Đây là ví dụ cho thấy mô hình word-RAM hỗ trợ phân tích thao tác, nhưng việc cài đặt thực tế còn cần xét giới hạn kiểu số và lỗi cấp phát.

## 6. Dữ liệu lớn hơn một từ

Khi một giá trị có b bit và b > w, ta có thể chia nó thành nhiều phần, mỗi phần chứa tối đa w bit. Những phần này thường được gọi là limb hoặc chữ số theo cơ số \(2^w\).

Số từ cần để lưu giá trị là:

\[
k = \left\lceil \frac{b}{w} \right\rceil
\]

Ví dụ, một số nguyên 256 bit được lưu trên máy có từ 64 bit cần:

\[
k = \left\lceil \frac{256}{64} \right\rceil = 4
\]

từ máy.

### 6.1. Cộng hai số nhiều từ

Giả sử hai số không dấu có k từ, lưu theo thứ tự từ thấp đến cao. Phép cộng bắt đầu từ từ thấp nhất, cộng hai từ cùng vị trí và bit nhớ từ bước trước, sau đó truyền bit nhớ sang từ tiếp theo.

Pseudocode:

    carry = 0
    for j = 0 to k - 1:
        sum = a[j] + b[j] + carry
        result[j] = low_word(sum)
        carry = high_carry(sum)

Mỗi lượt xử lý một số từ và thực hiện số thao tác hằng số trong mô hình. Có k lượt nên phép cộng nhiều từ có chi phí:

\[
T(k)=\Theta(k)
=\Theta\left(\left\lceil \frac{b}{w}\right\rceil\right)
\]

Kết quả có thể cần thêm một từ nếu có bit nhớ cuối cùng. Vì vậy, bộ nhớ lưu kết quả cũng tỷ lệ với số từ.

### 6.2. So sánh hai số nhiều từ

Để so sánh hai số không dấu cùng độ dài, có thể duyệt từ có trọng số cao nhất về thấp nhất. Vị trí khác nhau đầu tiên quyết định số nào lớn hơn.

Trong trường hợp xấu nhất, mọi từ đều bằng nhau hoặc chỉ khác ở từ cuối cùng được xét, nên chi phí là:

\[
T(k)=O(k)
\]

Nếu hai số khác ngay ở từ cao nhất, thuật toán có thể dừng sớm. Tuy nhiên, phân tích trường hợp xấu nhất vẫn là O(k).

### 6.3. Nhân số nhiều từ

Phép nhân phổ thông của hai số gồm k từ có thể nhân từng cặp từ rồi cộng các tích vào vị trí kết quả thích hợp. Có khoảng k bình phương cặp từ, vì vậy thuật toán nhân kiểu phổ thông có chi phí:

\[
T(k)=O(k^2)
\]

Có các thuật toán nhân nhanh hơn cho số rất lớn, nhưng chúng cần mô hình và phân tích riêng. Điểm cốt lõi là phép nhân hai số một từ có thể là O(1) trong word-RAM, trong khi phép nhân hai số nhiều từ không mặc nhiên là O(1).

## 7. Chi phí theo từ và chi phí theo bit

Một thuật toán có thể được phân tích bằng số thao tác word-RAM hoặc bằng số thao tác trên bit. Hai thước đo này trả lời các câu hỏi khác nhau.

- **Chi phí theo từ:** đếm số thao tác trên các từ w bit theo tập lệnh nguyên thủy của word-RAM.
- **Chi phí theo bit:** đếm công việc ở mức bit, thường quan trọng khi độ dài số nguyên là một phần đáng kể của đầu vào.

Nếu một thuật toán xử lý n số nguyên, mỗi số vừa trong một từ, quét mảng một lần cần O(n) lần đọc từ theo word-RAM. Nếu mỗi số có b bit và cần xử lý toàn bộ biểu diễn, kích thước đầu vào theo bit xấp xỉ nb bit. Chi phí theo bit phải phản ánh công việc trên những bit đó.

Không có một hệ số chuyển đổi duy nhất áp dụng cho mọi thuật toán. Một phép AND giữa hai từ có thể xử lý w bit cùng lúc bằng một lệnh máy; trong khi cộng hai số b bit có thể phải truyền bit nhớ qua nhiều vị trí. Vì vậy, cần xem loại thao tác và cách triển khai để chuyển từ số thao tác từ sang số thao tác bit.

### 7.1. Khi nào hai mô hình cho cùng bậc?

Nếu w là hằng số cố định trong môi trường triển khai, một phép toán trên từ xử lý tối đa một số bit cố định. Khi đó, số thao tác từ và số thao tác bit thường chỉ khác nhau bởi một hệ số hằng số đối với những thao tác phù hợp.

Trong phân tích tiệm cận word-RAM, w thường tăng theo log n. Khi đó, một thao tác từ có thể xử lý \(\Theta(\log n)\) bit. Tính toán ở mức từ có thể khai thác song song ở cấp bit, nên không thể đơn giản thay mỗi thao tác từ bằng đúng một thao tác bit.

Nếu cần phân tích độ phức tạp của số nguyên lớn, hãy giữ b hoặc k như một tham số. Ví dụ, phép cộng hai số b bit bằng biểu diễn nhiều từ có chi phí O(ceil(b/w)) thao tác từ và O(b) công việc bit theo cách cộng tuần tự thông thường.

### 7.2. Độ dài đầu vào phải được đo đúng

Một số nguyên có giá trị rất lớn không nhất thiết có đầu vào ngắn. Nếu số nguyên được nhập dưới dạng nhị phân với b bit, chỉ riêng việc đọc biểu diễn đã cần \(\Omega(b)\) thao tác bit trong mô hình đọc từng bit.

Nếu phân tích chỉ theo số lượng phần tử n mà bỏ qua độ dài b của từng phần tử, kết luận có thể không phản ánh kích thước thực của đầu vào. Với dữ liệu số lớn, nên phân biệt:

- n: số lượng phần tử.
- b: số bit của mỗi giá trị hoặc độ dài bit tối đa.
- w: số bit trong một từ máy.
- k = ceil(b/w): số từ cần cho một giá trị.

## 8. Ví dụ phân tích theo word-RAM

### 8.1. Quét một mảng số nguyên máy

    sum = 0
    for i = 0 to n - 1:
        sum = sum + A[i]

Giả sử mỗi phần tử vừa trong một từ, tổng cũng không tràn và phép đọc, cộng, tăng chỉ số đều thuộc tập thao tác hằng số của word-RAM.

Vòng lặp chạy n lượt. Mỗi lượt có một số thao tác hằng số, nên:

\[
T(n)=\Theta(n)
\]

Nếu cần bộ nhớ phụ ngoài mảng đầu vào, biến sum và i mỗi biến chiếm một số từ cố định. Do đó, bộ nhớ phụ là O(1) từ.

Nếu tổng có thể cần b bit lớn hơn w, bộ tích lũy phải dùng nhiều từ. Khi đó chi phí cộng mỗi lượt có thể là O(ceil(b/w)) từ trong trường hợp tổng có độ dài b bit, và tổng chi phí cần được tính lại theo độ dài của tổng trung gian.

### 8.2. Bộ bit biểu diễn n cờ

Giả sử cần lưu n giá trị Boolean. Cách đơn giản dùng một từ hoặc một byte cho mỗi cờ sẽ cần O(n) đơn vị lưu trữ. Nếu đóng gói w cờ vào một từ, số từ cần là:

\[
\left\lceil \frac{n}{w} \right\rceil
\]

Một phép AND, OR hoặc XOR trên một từ có thể cập nhật tối đa w cờ cùng lúc trong word-RAM. Ví dụ, để đảo trạng thái một nhóm cờ, ta XOR từ dữ liệu với một mặt nạ bit.

Nếu cần duyệt toàn bộ n cờ bằng cách xử lý từng bit riêng lẻ, số thao tác vẫn có thể là O(n). Nếu thuật toán xử lý cả từ bằng thao tác bit, số thao tác từ có thể giảm còn O(ceil(n/w)) cho một lượt xử lý theo khối, tùy yêu cầu kết quả và tập thao tác có sẵn.

Đây là một dạng song song hóa ở cấp bit: một lệnh từ tác động lên nhiều bit độc lập. Lợi ích này chỉ xuất hiện khi cách mã hóa và phép toán cho phép xử lý theo khối.

### 8.3. Kiểm tra số có vừa trong một từ

Một số không dấu x vừa trong w bit khi:

\[
0 \le x < 2^w
\]

Nếu x được lưu bằng nhiều từ, kiểm tra nó có vừa một từ hay không có thể thực hiện bằng cách kiểm tra mọi từ cao hơn từ thấp nhất có bằng 0 không. Với k từ, chi phí trường hợp xấu nhất là O(k).

### 8.4. Tính tổng các giá trị lớn

Có n số nguyên không âm, mỗi số tối đa U. Tổng tối đa là nU. Nếu chỉ dùng một từ không dấu, cần bảo đảm:

\[
nU \le 2^w-1
\]

Nếu điều kiện này không đúng, có thể xảy ra tràn. Có ba hướng xử lý:

1. Chọn kiểu số hoặc w đủ lớn để chứa tổng.
2. Dùng biểu diễn nhiều từ cho biến tích lũy.
3. Nếu bài toán chỉ cần một kết quả modulo M, đặc tả rõ phép tính modulo M và chứng minh thuật toán phù hợp với yêu cầu đó.

Không nên âm thầm bỏ qua tràn số vì kết quả sau tràn có thể khác hẳn kết quả toán học.

## 9. Ảnh hưởng của word-RAM đến ký pháp độ phức tạp

Khi viết O(n), cần nói rõ n đo cái gì và một bước tính là gì. Trong word-RAM, O(n) thường có nghĩa là O(n) thao tác trên từ, với các giả định về w và tập lệnh đã nêu.

Nếu thuật toán xử lý n phần tử, mỗi phần tử chiếm một từ, một lượt quét mảng thường là O(n) thao tác từ. Nếu mỗi phần tử là số nguyên b bit và b lớn hơn w, một lượt quét có thể vẫn đọc O(n ceil(b/w)) từ, chưa tính chi phí xử lý nội dung mỗi số.

Có thể giữ cả n và w trong biểu thức:

\[
T(n,w)
\]

hoặc giữ n và b:

\[
T(n,b,w)
\]

Sau đó mới thay w = Theta(log n), nếu giả định đó phù hợp với bài toán. Cách này tránh che khuất chi phí phụ thuộc độ dài từ.

### 9.1. Ví dụ về cùng một thao tác nhưng khác mô hình

| Công việc | Word-RAM, toán hạng vừa một từ | Biểu diễn nhiều từ |
|---|---|---|
| Đọc một số nguyên | O(1) từ | O(ceil(b/w)) từ để đọc toàn bộ số |
| Cộng hai số | O(1) từ nếu kết quả vừa một từ | O(ceil(b/w)) từ với phép cộng tuần tự |
| So sánh hai số | O(1) từ | O(ceil(b/w)) từ trong trường hợp xấu nhất |
| Đọc A[i] | O(1) nếu địa chỉ hợp lệ và vừa từ | Có thể cần nhiều lần đọc nếu phần tử chiếm nhiều từ |
| AND hai từ | O(1) thao tác từ | Phải xét cách xử lý toàn bộ chuỗi từ |

Bảng này giả định biểu diễn nhiều từ theo các khối w bit và thao tác tuần tự thông thường. Các thuật toán chuyên biệt hoặc phần cứng hỗ trợ vector có thể thay đổi chi phí.

### 9.2. Ghi rõ mô hình trong lời giải

Một phân tích có thể ghi:

“Ta dùng word-RAM với từ w = Theta(log n) bit. Phép đọc/ghi từ, cộng, so sánh và các phép toán bit trên một từ có chi phí O(1). Mỗi phần tử đầu vào và các chỉ số đều vừa trong một từ.”

Từ phát biểu đó, người đọc biết vì sao một vòng lặp quét n phần tử có chi phí O(n), và biết kết luận không trực tiếp áp dụng cho các số nguyên có độ dài tùy ý.

Nếu phép nhân hoặc chia được dùng như một thao tác O(1), cần nêu rõ chúng thuộc tập lệnh giả định. Nếu không, hãy phân tích theo thuật toán thực hiện phép toán đó.

## 10. Word-RAM và máy tính thực tế

Word-RAM là mô hình lý thuyết, không phải bản sao đầy đủ của một bộ xử lý cụ thể. Mô hình đơn giản hóa nhiều yếu tố để làm nổi bật cấu trúc thuật toán.

Một số yếu tố thường không được mô hình hóa chi tiết:

- Bộ nhớ đệm nhiều cấp và xác suất trúng cache.
- Độ trễ truy cập RAM, băng thông bộ nhớ và tính cục bộ.
- Hệ thống phân trang, bộ nhớ ảo và lỗi trang.
- Chi phí I/O với ổ đĩa hoặc mạng.
- Khác biệt về thông lượng giữa phép cộng, phép nhân và phép chia trên phần cứng.
- Thực thi song song, pipeline và dự đoán nhánh.

Vì vậy, hai thuật toán có cùng độ phức tạp word-RAM có thể có thời gian thực tế khác nhau đáng kể. Ví dụ, một thuật toán truy cập mảng tuần tự có thể tận dụng cache tốt hơn thuật toán nhảy ngẫu nhiên giữa nhiều vị trí, dù cả hai thực hiện cùng số thao tác truy cập theo mô hình trừu tượng.

Khi mục tiêu là chứng minh bậc tăng trưởng, word-RAM là công cụ hữu ích. Khi mục tiêu là dự đoán thời gian chạy thực tế, cần bổ sung mô hình bộ nhớ, phép đo thực nghiệm và đặc điểm phần cứng.

### 10.1. Từ mô hình đến đo thực nghiệm

Để kiểm tra một thuật toán trên máy thật, có thể:

1. Xác định kiểu dữ liệu và độ rộng từ được dùng.
2. Kiểm tra giới hạn biểu diễn của chỉ số, bộ đếm và kết quả trung gian.
3. Tăng kích thước đầu vào theo nhiều mức.
4. Đo thời gian với dữ liệu đại diện cho miền đầu vào hợp lệ.
5. Theo dõi bộ nhớ, cache miss hoặc I/O nếu các yếu tố đó quan trọng.
6. So sánh xu hướng thực nghiệm với dự đoán từ mô hình.

Nếu số đo khác dự đoán, hãy kiểm tra xem chi phí nào chưa được mô hình tính đến, chẳng hạn truy cập bộ nhớ không liên tục, cấp phát nhiều lần hoặc số nguyên vượt một từ.

## 11. Chọn mô hình phù hợp với bài toán

Không có một mô hình chi phí duy nhất phù hợp với mọi thuật toán. Lựa chọn mô hình phụ thuộc vào kiểu dữ liệu, kích thước đầu vào và câu hỏi cần trả lời.

| Tình huống | Mô hình hoặc tham số nên chú ý |
|---|---|
| Mảng số nguyên máy, chỉ số vừa trong một từ | Word-RAM |
| Số nguyên có độ dài bit tùy ý | Mô hình bit hoặc số từ k |
| Chuỗi bit, mặt nạ và thao tác theo khối | Word-RAM có phép toán bit |
| Dữ liệu lớn hơn RAM, đọc theo khối | Mô hình I/O ngoài |
| Truy cập bộ nhớ phụ thuộc cache | Mô hình cache hoặc đo thực nghiệm |
| Nhiều bộ xử lý cùng làm việc | Mô hình song song với thời gian và tổng công việc |

Khi chọn word-RAM, cần ghi rõ:

- w được xem là hằng số hay là hàm của n.
- Mỗi từ lưu được những loại dữ liệu nào.
- Tập thao tác nguyên thủy được tính O(1).
- Phép tính có thể tràn hay không và ngữ nghĩa tràn là gì.
- Đầu vào có thể chứa số lớn hơn một từ hay không.
- Bộ nhớ được đo bằng số từ hay số bit.

Các giả định này giúp kết luận độ phức tạp có thể kiểm tra và tái sử dụng.

## 12. Những lỗi thường gặp

1. **Coi mọi số nguyên đều vừa trong một từ.** Số nguyên có độ dài tùy ý cần nhiều từ, và phép toán có thể tốn nhiều bước.
2. **Nói mọi phép toán số học đều O(1).** Chỉ các thao tác được mô hình quy định và có toán hạng phù hợp mới được tính như vậy.
3. **Quên độ dài từ khi n tăng.** Trong phân tích word-RAM, w thường được liên hệ với log n để đủ biểu diễn địa chỉ.
4. **Nhầm không gian địa chỉ với dung lượng RAM thực tế.** Có thể biểu diễn địa chỉ mà không có đủ bộ nhớ vật lý để cấp phát.
5. **Bỏ qua tràn số.** Phép cộng hoặc nhân có thể tạo kết quả sai hay hành vi khác với số học nguyên không giới hạn.
6. **Đếm bộ nhớ theo phần tử nhưng không xét số từ mỗi phần tử.** Một phần tử b bit có thể cần ceil(b/w) từ.
7. **Đồng nhất word-RAM với thời gian chạy thực tế.** Cache, I/O, phân trang và phần cứng có thể ảnh hưởng lớn đến hiệu năng.
8. **Không ghi rõ mô hình.** Kết luận O(n) sẽ khó diễn giải nếu không biết n là số phần tử hay số bit, và một bước là thao tác gì.

## 13. Bài tập tự kiểm tra

### Bài 1: Tính số từ cần lưu một số

Một số nguyên có 192 bit được lưu trên mô hình có từ 64 bit. Cần bao nhiêu từ?

**Đáp án:**

\[
k = \left\lceil \frac{192}{64} \right\rceil = 3
\]

Cần 3 từ.

### Bài 2: Độ dài từ để đánh địa chỉ

Một cấu trúc cần đánh địa chỉ 1.024 ô nhớ. Bỏ qua địa chỉ dành riêng, cần ít nhất bao nhiêu bit để mã hóa một địa chỉ?

**Đáp án:**

\[
w \ge \lceil \log_2 1024 \rceil = 10
\]

Cần ít nhất 10 bit.

### Bài 3: Kiểm tra khả năng chứa tổng

Có 100 số nguyên không dấu, mỗi số không vượt quá 1.000. Cần bao nhiêu bit không dấu để chứa tổng lớn nhất?

**Đáp án:**

Tổng lớn nhất là:

\[
100 \times 1000 = 100.000
\]

Số bit tối thiểu:

\[
w = \lceil \log_2(100.000+1) \rceil = 17
\]

Vì \(2^{16}=65.536\) chưa đủ và \(2^{17}=131.072\) đủ lớn, cần 17 bit.

### Bài 4: Chi phí cộng số nhiều từ

Hai số không dấu đều có b bit, biểu diễn bằng các từ w bit. Phép cộng tuần tự cần bao nhiêu thao tác từ theo trường hợp xấu nhất?

**Đáp án:**

Mỗi lượt cộng xử lý một cặp từ và bit nhớ. Có:

\[
k = \lceil b/w \rceil
\]

từ, nên chi phí là O(ceil(b/w)) thao tác từ.

### Bài 5: Phân biệt giả định mô hình

Một lời giải nói rằng thuật toán thực hiện n phép nhân và vì vậy chạy O(n). Điều kiện nào cần được làm rõ?

**Đáp án:**

Cần nói rõ phép nhân thuộc tập thao tác nguyên thủy có chi phí O(1) của word-RAM và hai toán hạng cùng kết quả vừa trong số từ cho phép. Nếu các toán hạng là số nhiều từ, phải tính chi phí nhân theo độ dài biểu diễn.

## 14. Quy trình phân tích một thuật toán bằng word-RAM

Khi bắt đầu phân tích, hãy thực hiện lần lượt:

1. Xác định tham số kích thước đầu vào: số phần tử n, số bit b hoặc các tham số miền giá trị khác.
2. Chọn độ dài từ w và giải thích quan hệ giữa w với n hoặc b.
3. Xác định phần tử, chỉ số, địa chỉ và kết quả trung gian có vừa một từ không.
4. Liệt kê tập thao tác được tính là O(1) trong mô hình.
5. Kiểm tra khả năng tràn số và tính hợp lệ của địa chỉ.
6. Đếm số thao tác từ, số từ lưu trữ và chi phí của giá trị nhiều từ.
7. Nếu cần, chuyển sang phân tích bit, I/O, cache hoặc đo thực nghiệm.
8. Ghi rõ giới hạn của kết luận và những giả định phụ thuộc kiến trúc.

Mô hình word-RAM cung cấp một cách nhất quán để phân tích thuật toán thao tác trên dữ liệu có kích thước phù hợp với từ máy. Giới hạn độ dài từ nhắc ta rằng phép toán hằng số luôn có phạm vi áp dụng. Khi dữ liệu vượt phạm vi đó, cần tính chi phí theo số từ hoặc số bit, đồng thời kiểm tra tính đúng đắn của phép biểu diễn và các kết quả trung gian.

