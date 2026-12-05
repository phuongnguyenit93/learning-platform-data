# Tìm kiếm và sắp xếp

## Counting sort theo số phần tử và miền giá trị

Counting sort (sắp xếp đếm) là thuật toán sắp xếp các khóa nguyên bằng cách đếm số lần xuất hiện của từng giá trị trong một miền khóa đã xác định. Thay vì so sánh từng cặp phần tử, thuật toán dùng giá trị khóa để truy cập trực tiếp vào một mảng đếm. Sau khi biết tần suất của mỗi giá trị, ta có thể dựng dãy đã sắp xếp hoặc tính vị trí cuối cùng của từng nhóm khóa.

Chi phí của counting sort phụ thuộc đồng thời vào hai đại lượng: số phần tử n và kích thước miền giá trị k. Nếu khóa nằm trong đoạn nguyên từ a đến b, thì:

\[
k=b-a+1
\]

Thời gian chuẩn của thuật toán là \(O(n+k)\). Vì vậy, counting sort có thể chạy tuyến tính theo n khi k không lớn hơn một bội số tuyến tính của n. Nếu miền giá trị rất rộng so với số phần tử, việc khởi tạo và quét mảng đếm có thể tốn kém hơn cả những thuật toán dựa trên so sánh.

Bài học thuộc chương **Tìm kiếm và sắp xếp** của module COMPUTER_SCIENCE_ALGORITHM_ANALYSIS. Module nghiên cứu tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời xem xét cận dưới, độ khó tính toán, thuật toán song song, chi phí I/O và đo thực nghiệm. Với counting sort, ta cần phân tích rõ giả định về miền khóa, kích thước dữ liệu, chi phí khởi tạo mảng đếm và yêu cầu ổn định khi sắp xếp bản ghi.

Sau bài học, người học có thể:

- Mô tả nguyên lý counting sort và xác định miền giá trị của khóa.
- Tính k từ cận dưới a và cận trên b của miền khóa.
- Cài đặt counting sort bằng mảng tần suất để sắp xếp các giá trị nguyên.
- Cài đặt counting sort ổn định để sắp xếp bản ghi theo khóa.
- Giải thích vai trò của tổng tích lũy và thứ tự duyệt ngược đầu vào.
- Chứng minh tính đúng đắn và tính ổn định của biến thể chuẩn.
- Phân tích thời gian \(O(n+k)\) và bộ nhớ theo n, k.
- Đánh giá các trường hợp k nhỏ, k cùng bậc với n và k lớn hơn rất nhiều so với n.
- Xử lý khóa âm bằng phép dịch chỉ số và tránh lỗi tràn số.
- So sánh counting sort với sắp xếp dựa trên so sánh, radix sort và cách nén miền khóa.
- Quyết định khi nào counting sort phù hợp với dữ liệu và giới hạn bộ nhớ.

## 1. Bài toán và nguyên lý đếm

Giả sử đầu vào là dãy n số nguyên:

\[
A=(A_1,A_2,\ldots,A_n)
\]

Mỗi phần tử nằm trong miền giá trị nguyên liên tiếp:

\[
a\le A_i\le b
\]

Ta muốn tạo ra một dãy B có cùng các phần tử với A nhưng theo thứ tự không giảm:

\[
B_1\le B_2\le\cdots\le B_n
\]

Counting sort sử dụng mảng đếm C. Với mỗi giá trị x trong miền [a,b], C lưu số lần x xuất hiện trong A.

Để ánh xạ giá trị x sang chỉ số mảng bắt đầu từ 0, dùng:

\[
index(x)=x-a
\]

Do đó, mảng C có k ô, trong đó:

\[
k=b-a+1
\]

và:

\[
C[x-a]=|\{i:A_i=x\}|
\]

Sau khi đếm xong, ta duyệt các giá trị từ a đến b theo thứ tự tăng dần và ghi lại giá trị x đúng C[x-a] lần. Dãy được tạo ra là dãy đầu vào đã sắp xếp.

### 1.1. Ví dụ ngắn

Cho:

\[
A=[4,2,2,8,3,3,1]
\]

Miền giá trị nhỏ nhất và lớn nhất lần lượt là a = 1 và b = 8. Vì vậy:

\[
k=8-1+1=8
\]

Mảng đếm có tám vị trí tương ứng với các giá trị 1, 2, ..., 8:

| Giá trị x | Chỉ số x - a | Số lần xuất hiện |
|---:|---:|---:|
| 1 | 0 | 1 |
| 2 | 1 | 2 |
| 3 | 2 | 2 |
| 4 | 3 | 1 |
| 5 | 4 | 0 |
| 6 | 5 | 0 |
| 7 | 6 | 0 |
| 8 | 7 | 1 |

Duyệt các giá trị theo thứ tự tăng dần, ta thu được:

\[
B=[1,2,2,3,3,4,8]
\]

Không cần so sánh 4 với 2 hay 8 với 3. Mỗi phần tử chỉ đóng góp một lần tăng vào ô đếm tương ứng.

### 1.2. Vì sao cần biết miền giá trị?

Counting sort cần một vị trí đếm cho mỗi giá trị có thể xuất hiện. Nếu các giá trị thuộc đoạn nhỏ như [0, 100], mảng đếm chỉ có 101 ô. Nếu các giá trị thuộc đoạn [0, 10^9], mảng có thể cần hơn một tỷ ô dù đầu vào chỉ có vài nghìn phần tử.

Số phần tử n không tự quyết định tính khả thi của counting sort. Phải xem cả độ rộng miền khóa k.

### 1.3. Counting sort là sắp xếp không dựa trên so sánh

Thuật toán không quyết định thứ tự bằng cách so sánh từng cặp khóa. Nó sử dụng khóa làm chỉ số trong mảng đếm, rồi dựng kết quả từ tần suất hoặc vị trí tích lũy.

Điều này cho phép counting sort vượt qua cận dưới \(\Omega(n\log n)\) dành cho các thuật toán sắp xếp dựa hoàn toàn trên so sánh trong mô hình quyết định chuẩn. Không có mâu thuẫn: counting sort khai thác giả định bổ sung rằng khóa là số nguyên trong một miền đủ nhỏ để có thể đánh chỉ số trực tiếp.

## 2. Hai đại lượng n và k

Phân tích counting sort cần tách biệt:

- n: số phần tử đầu vào.
- a: giá trị khóa nhỏ nhất được phép.
- b: giá trị khóa lớn nhất được phép.
- k: số giá trị nguyên trong miền [a,b], tức \(b-a+1\).

Nếu miền khóa đã biết trước, a và b có thể là hằng số cấu hình. Nếu miền chưa biết, ta có thể quét đầu vào để tìm min và max.

### 2.1. Tổng thời gian có hai phần

Thuật toán chuẩn thực hiện hai nhóm công việc:

1. Xử lý n phần tử đầu vào để đếm tần suất.
2. Khởi tạo hoặc duyệt k vị trí trong miền khóa để tạo kết quả.

Do đó:

\[
T(n,k)=O(n+k)
\]

Nếu dùng biến thể ổn định, thuật toán còn tính tổng tích lũy trên k ô và duyệt n phần tử để đặt vào mảng kết quả. Số lượt xử lý vẫn có bậc \(O(n+k)\).

### 2.2. Các chế độ tương quan giữa n và k

| Quan hệ giữa n và k | Thời gian | Nhận xét |
|---|---|---|
| \(k=O(1)\) | O(n) | Miền khóa cố định, nhỏ |
| \(k=O(n)\) | O(n) | Counting sort tuyến tính theo số phần tử |
| \(k=\Theta(n)\) | \(\Theta(n)\) với các vòng lặp đầy đủ | Hai phần chi phí cùng bậc |
| \(k\ll n\) | O(n) | Chi phí đọc dữ liệu chi phối |
| \(k\gg n\) | O(k) | Khởi tạo và quét miền khóa chi phối |
| \(k\) rất lớn, vượt giới hạn RAM | Có thể không khả thi | Không thể cấp phát mảng đếm trực tiếp |

Bảng này cho thấy không nên mô tả counting sort chỉ bằng O(n). Cận \(O(n+k)\) thể hiện đúng cả chi phí theo dữ liệu lẫn miền giá trị.

### 2.3. Ví dụ so sánh quy mô

Trường hợp A:

- n = 1.000.000 phần tử.
- Miền khóa [0, 99], nên k = 100.

Thuật toán đọc một triệu phần tử và xử lý 100 ô đếm. Chi phí chính tỷ lệ với n.

Trường hợp B:

- n = 1.000 phần tử.
- Miền khóa [0, 10.000.000], nên k = 10.000.001.

Mặc dù đầu vào chỉ có một nghìn phần tử, mảng đếm vẫn có hơn mười triệu ô. Việc cấp phát và khởi tạo mảng có thể chi phối thời gian và bộ nhớ.

## 3. Counting sort bằng mảng tần suất

Biến thể đơn giản nhất dùng khi đầu vào là các giá trị cần sắp xếp và ta chỉ cần dãy giá trị đầu ra. Nó không cần giữ quan hệ thứ tự ban đầu giữa các phần tử bằng nhau vì các phần tử có cùng giá trị là không phân biệt trong kết quả.

### 3.1. Mã giả

Giả sử a và b đã biết, \(a\le b\):

    counting_sort_values(A, a, b):
        n = length(A)
        k = b - a + 1

        count[0..k-1] = 0

        for x in A:
            count[x - a] = count[x - a] + 1

        output = empty array

        for j = 0 to k - 1:
            repeat count[j] times:
                append (a + j) to output

        return output

Mảng count được khởi tạo bằng 0. Mỗi phần tử x làm tăng ô count[x-a]. Sau đó, duyệt j tăng dần và xuất giá trị a+j theo số lần đã đếm.

### 3.2. Bất biến của vòng đếm

Sau khi xử lý i phần tử đầu tiên của A, với mỗi chỉ số j:

\[
count[j]=
|\{t:1\le t\le i,\ A_t=a+j\}|
\]

Nói cách khác, count[j] luôn bằng số lần giá trị a+j xuất hiện trong phần đầu vào đã xử lý.

- Ban đầu i = 0, mọi ô bằng 0, bất biến đúng.
- Khi đọc phần tử x, chỉ ô x-a tăng thêm một. Tần suất của x trong đoạn đã xử lý tăng đúng một, các tần suất khác không đổi.
- Sau khi xử lý hết n phần tử, count chứa chính xác tần suất của toàn bộ đầu vào.

### 3.3. Bất biến của vòng xuất

Khi bắt đầu xử lý chỉ số j, mọi giá trị nhỏ hơn a+j đã được xuất đủ số lần, theo thứ tự tăng dần. Các ô còn lại chứa đúng tần suất của các giá trị chưa xuất.

Vòng lặp xuất a+j đúng count[j] lần, rồi chuyển sang j+1. Vì j tăng dần, mọi giá trị được xuất theo thứ tự không giảm. Vì mỗi tần suất được xuất đủ số lần, không phần tử nào bị mất hoặc thêm.

### 3.4. Ví dụ đầy đủ

Với A = [4, 2, 2, 8, 3, 3, 1], a = 1, b = 8:

Mảng đếm theo chỉ số từ 0:

| Chỉ số j | Giá trị a+j | count[j] |
|---:|---:|---:|
| 0 | 1 | 1 |
| 1 | 2 | 2 |
| 2 | 3 | 2 |
| 3 | 4 | 1 |
| 4 | 5 | 0 |
| 5 | 6 | 0 |
| 6 | 7 | 0 |
| 7 | 8 | 1 |

Khi xuất:

- Giá trị 1 xuất một lần.
- Giá trị 2 xuất hai lần.
- Giá trị 3 xuất hai lần.
- Giá trị 4 xuất một lần.
- Giá trị 5, 6, 7 không xuất hiện.
- Giá trị 8 xuất một lần.

Kết quả:

\[
[1,2,2,3,3,4,8]
\]

### 3.5. Độ phức tạp

- Khởi tạo mảng count: O(k).
- Đếm n phần tử: O(n).
- Duyệt k giá trị: O(k).
- Ghi n phần tử vào kết quả: O(n).

Tổng thời gian:

\[
T(n,k)=O(n+k)
\]

Mảng đếm cần O(k) ô. Nếu tạo một mảng kết quả riêng, kết quả cần O(n) ô. Vì vậy, tổng bộ nhớ phụ là:

\[
S(n,k)=O(n+k)
\]

Nếu được phép ghi đè lên A sau khi đã đếm xong, ta có thể ghi các giá trị đã sắp xếp trực tiếp vào A. Khi đó bộ nhớ phụ ngoài mảng đếm có thể giảm còn O(k), nhưng cách làm này không giữ được thứ tự tương đối của các bản ghi bằng khóa giống nhau.

## 4. Sắp xếp ổn định các bản ghi

Trong nhiều ứng dụng, phần tử không chỉ là một số nguyên. Nó có thể là bản ghi gồm khóa và dữ liệu đi kèm, ví dụ:

- Điểm số và mã sinh viên.
- Ngày tháng và mã giao dịch.
- Mức ưu tiên và thông tin công việc.
- Mã bưu chính và địa chỉ.

Khi hai bản ghi có cùng khóa, ta có thể cần giữ thứ tự xuất hiện ban đầu của chúng. Tính chất này gọi là **ổn định** (stable).

Một thuật toán sắp xếp ổn định bảo đảm: nếu hai phần tử x và y có khóa bằng nhau và x đứng trước y trong đầu vào, thì x vẫn đứng trước y trong đầu ra.

### 4.1. Ví dụ về tính ổn định

Cho các bản ghi theo thứ tự đầu vào:

| Vị trí đầu vào | Bản ghi | Khóa |
|---:|---|---:|
| 1 | A | 2 |
| 2 | B | 1 |
| 3 | C | 2 |
| 4 | D | 1 |

Một kết quả ổn định phải là:

| Vị trí đầu ra | Bản ghi | Khóa |
|---:|---|---:|
| 1 | B | 1 |
| 2 | D | 1 |
| 3 | A | 2 |
| 4 | C | 2 |

Trong nhóm khóa 1, B vẫn đứng trước D. Trong nhóm khóa 2, A vẫn đứng trước C.

Nếu chỉ đếm tần suất rồi ghi lại giá trị khóa, ta không thể khôi phục dữ liệu bản ghi và thứ tự ban đầu của các bản ghi bằng nhau. Cần một biến thể có mảng kết quả và tổng tích lũy.

## 5. Counting sort ổn định bằng tổng tích lũy

Thay vì để count[j] chỉ là số lần xuất hiện của khóa j, ta biến mảng này thành số phần tử có khóa không lớn hơn giá trị tương ứng.

Ban đầu:

\[
count[j]=|\{i:A_i=a+j\}|
\]

Sau khi tính tổng tích lũy tăng dần:

\[
count[j]=\sum_{t=0}^{j}freq[t]
\]

Khi đó count[j] cho biết số phần tử có khóa không vượt quá a+j. Nếu dùng chỉ số mảng bắt đầu từ 0, đây cũng là vị trí kết thúc theo quy ước một-based của nhóm khóa đó.

Với mảng kết quả đánh chỉ số từ 0, vị trí tiếp theo của khóa a+j là:

\[
pos=count[j]-1
\]

Sau khi đặt một bản ghi vào vị trí pos, giảm count[j] đi một.

### 5.1. Mã giả đầy đủ

    counting_sort_stable(A, a, b):
        n = length(A)
        k = b - a + 1

        count[0..k-1] = 0

        for record in A:
            j = key(record) - a
            count[j] = count[j] + 1

        for j = 1 to k - 1:
            count[j] = count[j] + count[j - 1]

        output[0..n-1]

        for i = n - 1 down to 0:
            record = A[i]
            j = key(record) - a
            pos = count[j] - 1
            output[pos] = record
            count[j] = count[j] - 1

        return output

Ở đây key(record) trả về khóa nguyên của bản ghi. Dữ liệu còn lại của bản ghi được sao chép nguyên vẹn sang output.

### 5.2. Vì sao tổng tích lũy xác định được vị trí?

Sau bước tích lũy, count[j] bằng tổng số phần tử có khóa nhỏ hơn hoặc bằng a+j.

Do đó, các vị trí đầu ra được chia thành các đoạn liên tiếp theo khóa:

- Nhóm khóa nhỏ nhất chiếm những vị trí đầu.
- Nhóm khóa tiếp theo chiếm đoạn ngay sau đó.
- Nhóm khóa lớn hơn chiếm các đoạn phía sau.

Ví dụ, nếu tần suất của các khóa 1, 2, 3 lần lượt là 2, 3, 1 thì mảng tần suất là:

\[
[2,3,1]
\]

Mảng tổng tích lũy là:

\[
[2,5,6]
\]

Diễn giải:

- Hai phần tử khóa 1 chiếm vị trí 0 và 1.
- Ba phần tử khóa 2 chiếm vị trí 2, 3 và 4.
- Một phần tử khóa 3 chiếm vị trí 5.

Giá trị count[j] là vị trí kết thúc của nhóm theo quy ước chỉ số một-based, nên pos = count[j] - 1 là ô cuối còn trống của nhóm đó.

### 5.3. Vì sao phải duyệt đầu vào từ phải sang trái?

Giả sử hai bản ghi x và y có cùng khóa, và x xuất hiện trước y trong A.

Khi duyệt từ phải sang trái:

1. y được xử lý trước và đặt vào vị trí lớn hơn trong đoạn dành cho khóa đó.
2. x được xử lý sau và đặt vào vị trí còn lại nằm bên trái y.

Vì thế, thứ tự x trước y được giữ nguyên trong output.

Nếu duyệt từ trái sang phải với cùng quy tắc giảm count[j], bản ghi xuất hiện sau có thể được đặt ở vị trí nhỏ hơn bản ghi xuất hiện trước, làm đảo thứ tự trong nhóm khóa bằng nhau.

### 5.4. Ví dụ tính tổng tích lũy và vị trí

Đầu vào có khóa:

\[
A=[2_A,1_B,2_C,1_D]
\]

Ký hiệu A, B, C, D là dữ liệu đi kèm; khóa được ghi ở số phía trước.

Miền khóa [1,2], nên tần suất:

| Khóa | Tần suất |
|---:|---:|
| 1 | 2 |
| 2 | 2 |

Sau tích lũy:

| Khóa | count tích lũy |
|---:|---:|
| 1 | 2 |
| 2 | 4 |

Duyệt từ phải sang trái:

- D có khóa 1 (chỉ số j = 0): pos = 2 - 1 = 1; đặt D vào output[1], rồi count[0] = 1.
- C có khóa 2 (chỉ số j = 1): pos = 4 - 1 = 3; đặt C vào output[3], rồi count[1] = 3.
- B có khóa 1 (chỉ số j = 0): pos = 1 - 1 = 0; đặt B vào output[0], rồi count[0] = 0.
- A có khóa 2 (chỉ số j = 1): pos = 3 - 1 = 2; đặt A vào output[2], rồi count[1] = 2.

Kết quả:

\[
[B,D,A,C]
\]

Thứ tự trong mỗi nhóm khóa được giữ nguyên: B trước D và A trước C.

## 6. Chứng minh tính đúng đắn của counting sort

Ta chứng minh hai phần: mảng đếm biểu diễn đúng tần suất, và thao tác dựng kết quả tạo đúng thứ tự.

### 6.1. Tính đúng của mảng tần suất

Sau khi đọc i phần tử đầu vào, bất biến là:

\[
count[x-a]=|\{t:1\le t\le i,\ A_t=x\}|
\]

với mọi x thuộc [a,b].

**Cơ sở:** Khi i = 0, mọi ô đếm bằng 0. Không có phần tử nào đã được đọc, nên mọi tần suất đều bằng 0.

**Bước quy nạp:** Giả sử bất biến đúng sau i phần tử. Khi đọc phần tử tiếp theo có giá trị x, thuật toán chỉ tăng count[x-a] thêm một. Tần suất của x tăng một và các giá trị khác không đổi. Vì vậy bất biến tiếp tục đúng sau i+1 phần tử.

Sau khi xử lý hết n phần tử, count lưu chính xác tần suất của toàn bộ A.

### 6.2. Tính đúng của kết quả trong biến thể tần suất

Vòng xuất duyệt j từ 0 đến k-1. Với mỗi j, thuật toán ghi giá trị a+j đúng count[j] lần.

Theo phần chứng minh trên, count[j] bằng số lần giá trị a+j xuất hiện trong A. Vì vậy, mỗi giá trị được ghi đúng số lần, không mất và không thêm phần tử.

Các giá trị được xuất theo thứ tự j tăng dần, tương ứng giá trị a+j tăng dần. Do đó, kết quả không giảm và là một hoán vị của đầu vào. Đây chính là dãy A đã sắp xếp.

### 6.3. Tính đúng của tổng tích lũy

Sau bước tính tổng tích lũy, bất biến là:

\[
count[j]=\sum_{t=0}^{j}freq[t]
\]

Tức count[j] là số bản ghi có khóa không lớn hơn a+j.

Vì các khóa được xét theo thứ tự tăng dần, nhóm khóa a+j phải chiếm một đoạn liên tiếp có độ dài freq[j], nằm ngay sau tất cả nhóm khóa nhỏ hơn. Vị trí kết thúc của đoạn được xác định bởi count[j].

Các đoạn của các khóa khác nhau không chồng lấn và phủ toàn bộ n vị trí, vì count[k-1] = n.

### 6.4. Tính đúng của bước đặt bản ghi

Khi xử lý bản ghi có khóa a+j, thuật toán đặt bản ghi tại count[j]-1 rồi giảm count[j].

Trước mỗi lần đặt, count[j]-1 là vị trí lớn nhất còn trống trong đoạn dành cho khóa a+j. Do đó không có hai bản ghi cùng khóa bị ghi đè và không có bản ghi nằm ngoài đoạn của khóa đó.

Sau khi xử lý hết đầu vào, mọi bản ghi đã được đặt đúng một lần vào một vị trí trong output. Các đoạn khóa được sắp theo thứ tự tăng dần, nên output được sắp xếp.

### 6.5. Tính ổn định

Xét hai bản ghi x và y có cùng khóa, với x đứng trước y trong A.

Thuật toán duyệt A từ phải sang trái nên y được đặt trước. Mỗi lần đặt lấy vị trí trống lớn nhất còn lại trong đoạn khóa. Vì y được đặt trước, nó nhận vị trí lớn hơn; x được đặt sau nên nhận vị trí nhỏ hơn.

Vì vậy x vẫn đứng trước y trong output. Lập luận đúng với mọi cặp bản ghi có cùng khóa, nên thuật toán ổn định.

## 7. Xử lý khóa âm và dịch chỉ số

Counting sort không yêu cầu khóa phải không âm. Điều kiện cần là khóa thuộc một đoạn nguyên liên tiếp đủ nhỏ.

Nếu miền khóa là [a,b], chỉ số mảng được tính bằng:

\[
j=x-a
\]

Ví dụ:

\[
A=[-3,2,-1,2,0,-3]
\]

Ta có a = -3, b = 2 và:

\[
k=2-(-3)+1=6
\]

Ánh xạ:

| Giá trị x | Chỉ số x-a |
|---:|---:|
| -3 | 0 |
| -2 | 1 |
| -1 | 2 |
| 0 | 3 |
| 1 | 4 |
| 2 | 5 |

Mảng đếm tương ứng:

| Giá trị | Tần suất |
|---:|---:|
| -3 | 2 |
| -2 | 0 |
| -1 | 1 |
| 0 | 1 |
| 1 | 0 |
| 2 | 2 |

Kết quả:

\[
[-3,-3,-1,0,2,2]
\]

Phép dịch chỉ số giữ nguyên thứ tự: nếu x < y thì x-a < y-a. Vì vậy duyệt chỉ số tăng dần vẫn xuất khóa theo thứ tự tăng dần.

### 7.1. Tránh lỗi tràn số khi tính k

Nếu a và b là số nguyên có giới hạn biểu diễn, phép tính b-a+1 có thể tràn ngay cả khi a và b đều hợp lệ.

Ví dụ, nếu a gần giá trị nhỏ nhất của kiểu số nguyên và b gần giá trị lớn nhất, hiệu b-a có thể vượt miền biểu diễn của cùng kiểu.

Cần:

- Tính hiệu bằng kiểu số nguyên rộng hơn nếu có thể.
- Kiểm tra b ≥ a trước khi tính.
- Kiểm tra k có thể chuyển thành kích thước mảng hợp lệ.
- Kiểm tra x-a không tràn trước khi chuyển thành chỉ số.
- Từ chối miền quá lớn trước khi cấp phát.

Không nên để phép tràn biến một miền lớn thành số âm hoặc một chỉ số sai.

## 8. Khi miền giá trị chưa biết trước

Trong thực tế, đôi khi chỉ có dãy A mà chưa biết cận a và b. Ta có thể quét đầu vào để tìm giá trị nhỏ nhất và lớn nhất.

    find_range(A):
        if length(A) == 0:
            return empty_range

        a = A[0]
        b = A[0]

        for x in A:
            if x < a:
                a = x
            if x > b:
                b = x

        return (a, b)

Sau đó, tạo mảng đếm có k = b-a+1 ô và chạy counting sort.

### 8.1. Chi phí tìm miền

Quét tìm min và max cần O(n) thời gian và O(1) bộ nhớ phụ.

Thuật toán sau đó vẫn cần O(n+k) thời gian. Tổng cộng:

\[
O(n)+O(n+k)=O(n+k)
\]

Vì vậy, việc tìm miền từ dữ liệu không làm thay đổi bậc thời gian tổng thể.

### 8.2. Xử lý đầu vào rỗng

Nếu n = 0, không có min và max. Không nên truy cập A[0] hoặc cố tính k.

Có thể trả về dãy rỗng ngay lập tức. Đây là trường hợp biên cần được xử lý trước khi tạo mảng đếm.

### 8.3. Miền đã biết và miền quan sát được

Cần phân biệt:

- **Miền cho phép:** các khóa hợp lệ theo đặc tả, ví dụ điểm thi từ 0 đến 100.
- **Miền quan sát:** giá trị nhỏ nhất và lớn nhất thực sự xuất hiện trong dữ liệu hiện tại.

Dùng miền cho phép có thể giúp hệ thống dùng chung một cấu trúc ổn định giữa nhiều lô dữ liệu. Dùng miền quan sát có thể giảm k nếu lô dữ liệu chỉ sử dụng một phần nhỏ miền cho phép.

Tuy nhiên, tìm miền quan sát cần quét đầu vào trước, và nếu dữ liệu thay đổi thường xuyên thì miền của mỗi lô cũng có thể thay đổi.

## 9. Phân tích thời gian theo các vòng lặp

Counting sort chuẩn có thể được tách thành các vòng lặp:

| Giai đoạn | Số lần xử lý | Chi phí |
|---|---:|---:|
| Khởi tạo count | k | O(k) |
| Đếm tần suất | n | O(n) |
| Tính tổng tích lũy (biến thể ổn định) | k-1 | O(k) |
| Đặt bản ghi vào output (biến thể ổn định) | n | O(n) |
| Duyệt miền và ghi giá trị (biến thể tần suất) | k+n | O(k+n) |

Với biến thể ổn định:

\[
T(n,k)=O(k)+O(n)+O(k)+O(n)=O(n+k)
\]

Với biến thể tần suất:

\[
T(n,k)=O(k)+O(n)+O(k+n)=O(n+k)
\]

Các vòng lặp chạy tuần tự nên thời gian tổng là tổng số lượt xử lý, không phải tích số vòng lặp.

### 9.1. Cận chặt khi xử lý đầy đủ miền

Nếu thuật toán khởi tạo toàn bộ k ô và quét toàn bộ miền, nó thực hiện ít nhất một lượng công việc tỷ lệ với k, ngoài việc đọc n phần tử. Với cách cài đặt này, thời gian là:

\[
\Theta(n+k)
\]

trong mô hình mỗi lần khởi tạo, truy cập và cập nhật ô đếm có chi phí O(1).

Ký hiệu O(n+k) vẫn là cận trên tổng quát; Θ(n+k) mô tả sát hơn khi các vòng lặp đầy đủ thực sự được thực hiện.

### 9.2. Chi phí thao tác số nguyên

Phân tích O(n+k) thường dùng mô hình RAM từ, giả định khóa, chỉ số và bộ đếm vừa trong một từ máy và phép cộng, so sánh, truy cập mảng tốn O(1).

Nếu khóa là số nguyên rất lớn với hàng trăm hoặc hàng nghìn bit, cần tính thêm chi phí số học nhiều độ chính xác. Tương tự, nếu k không thể biểu diễn hoặc cấp phát trong hệ thống, cận tiệm cận không đảm bảo thuật toán có thể chạy được.

## 10. Phân tích bộ nhớ

Bộ nhớ của counting sort gồm mảng đếm, mảng kết quả và dữ liệu phụ.

### 10.1. Biến thể chỉ đếm tần suất

Nếu tạo một mảng output riêng:

- count có k ô.
- output có n phần tử.

Bộ nhớ phụ:

\[
O(n+k)
\]

Nếu ghi đè lên A sau khi đã đếm, không cần mảng output riêng. Bộ nhớ phụ có thể là O(k), ngoài vài biến điều khiển.

### 10.2. Biến thể ổn định

Biến thể ổn định phải giữ bản ghi đầu ra ở đúng vị trí cuối cùng mà không ghi đè lên dữ liệu đầu vào chưa xử lý. Vì vậy, nó dùng:

- Mảng count có k bộ đếm.
- Mảng output có n vị trí.

Bộ nhớ phụ:

\[
S(n,k)=O(n+k)
\]

Nếu bản ghi lớn, output có thể lưu tham chiếu hoặc chỉ số đến bản ghi gốc thay vì sao chép toàn bộ cấu trúc, tùy yêu cầu của ứng dụng. Khi đó vẫn cần O(n) vị trí tham chiếu hoặc chỉ số.

### 10.3. Ước lượng bộ nhớ bằng byte

Giả sử mỗi bộ đếm dùng 8 byte và mỗi vị trí output dùng 8 byte tham chiếu. Bộ nhớ thô gần đúng là:

\[
M\approx 8k+8n\text{ byte}
\]

Đây chỉ là ước lượng cho hai mảng, chưa tính metadata của runtime, căn chỉnh bộ nhớ, allocator, payload và vùng nhớ tạm.

Ví dụ, nếu k = 100.000.000, riêng mảng bộ đếm 64-bit cần khoảng 800 MB theo đơn vị thập phân. Nếu n cũng lớn, mảng output có thể làm tổng bộ nhớ vượt giới hạn.

### 10.4. Bộ đếm cần đủ sức chứa n

Mỗi ô count có thể lưu số lần một giá trị xuất hiện, tối đa bằng n. Vì vậy, kiểu dữ liệu bộ đếm phải biểu diễn được n.

Nếu dùng kiểu 8-bit trong khi một khóa có thể xuất hiện hàng nghìn lần, bộ đếm có thể tràn và cho kết quả sai. Hãy chọn kiểu số nguyên dựa trên giới hạn n, không chỉ dựa trên giá trị khóa.

## 11. Counting sort và cận dưới của sắp xếp dựa trên so sánh

Trong mô hình sắp xếp dựa hoàn toàn trên so sánh, một thuật toán phải phân biệt đủ thứ tự giữa các hoán vị đầu vào. Cây quyết định có ít nhất n! lá trong trường hợp các khóa phân biệt. Vì vậy, chiều cao cây có cận:

\[
\Omega(\log(n!))=\Omega(n\log n)
\]

Đây là cận dưới cho mô hình so sánh chuẩn.

Counting sort không dựa trên so sánh để quyết định thứ tự. Nó sử dụng trực tiếp giá trị khóa để chọn ô đếm. Vì vậy, thời gian O(n+k) không vi phạm cận dưới trên.

### 11.1. Giả định bổ sung của counting sort

Counting sort phù hợp khi:

- Khóa là số nguyên hoặc có thể ánh xạ chính xác sang chỉ số nguyên.
- Miền khóa liên tiếp có kích thước k đủ nhỏ.
- Có thể cấp phát mảng đếm cho k giá trị.
- Truy cập một ô theo chỉ số có chi phí hằng số trong mô hình đang dùng.

Nếu khóa là chuỗi tùy ý, đối tượng phức tạp hoặc số thực liên tục, không thể tự động áp dụng counting sort bằng cách dùng chính khóa làm chỉ số.

### 11.2. Không phải mọi thuật toán tuyến tính đều có cùng giả định

Một thuật toán có thời gian tuyến tính có thể khai thác cấu trúc đầu vào khác nhau. Khi so sánh, cần ghi rõ:

- Mô hình tính toán.
- Kiểu khóa.
- Miền giá trị.
- Kích thước miền.
- Bộ nhớ bổ sung.
- Yêu cầu ổn định.

Chỉ so sánh ký hiệu O mà bỏ qua giả định đầu vào sẽ dẫn đến kết luận không chính xác.

## 12. Khi k lớn hơn rất nhiều so với n

Counting sort có thể tốn k thời gian và bộ nhớ ngay cả khi chỉ có rất ít giá trị thực sự xuất hiện.

Ví dụ:

\[
A=[-10^9, 10^9, 10^9]
\]

Miền quan sát có độ rộng:

\[
k=2\cdot10^9+1
\]

Trong khi n = 3. Mảng đếm trực tiếp không phù hợp.

### 12.1. Miền thưa

Miền thưa xảy ra khi phần lớn giá trị trong [a,b] không xuất hiện. Mảng đếm đặc vẫn dành một ô cho mỗi giá trị, kể cả ô có tần suất 0.

Một bảng băm chỉ lưu các giá trị thực sự xuất hiện có thể giảm bộ nhớ xuống theo số giá trị phân biệt u. Nhưng nếu cần xuất khóa theo thứ tự tăng dần, ta vẫn phải sắp xếp u khóa phân biệt hoặc dùng cấu trúc có thứ tự.

Một cách tiếp cận có thể là:

1. Dùng bảng băm đếm tần suất của từng khóa xuất hiện.
2. Lấy danh sách u khóa phân biệt.
3. Sắp xếp u khóa theo thứ tự.
4. Xuất từng khóa theo số lần đếm.

Nếu bước sắp xếp khóa phân biệt dùng thuật toán dựa trên so sánh, thời gian tổng có thể là O(n + u log u), với giả định tra cứu bảng băm kỳ vọng O(1). Đây không còn là counting sort tuyến tính O(n+k), nhưng phù hợp hơn khi k cực lớn và u nhỏ.

### 12.2. Nén tọa độ

Nếu chỉ cần giữ thứ tự tương đối của các giá trị xuất hiện, có thể nén tọa độ:

- Sắp xếp các giá trị phân biệt.
- Gán hạng 0, 1, ..., u-1 cho chúng.
- Ánh xạ mỗi phần tử về hạng.
- Đếm theo miền hạng nhỏ.

Sau khi nén, miền có u giá trị, với u ≤ n. Tuy nhiên, bước tìm thứ tự các giá trị phân biệt thường cần O(n log n) nếu dùng sắp xếp so sánh. Nén tọa độ không làm mất chi phí xác định thứ tự ban đầu.

Nếu dữ liệu đã được cung cấp trong một bảng ánh xạ có thứ tự hoặc miền nhỏ hơn đã biết, chi phí nén có thể khác; phải tính theo nguồn dữ liệu cụ thể.

### 12.3. Không nên cấp phát trước khi kiểm tra k

Trước khi tạo mảng count:

1. Kiểm tra a và b hợp lệ.
2. Tính k bằng kiểu số đủ rộng.
3. So sánh k với giới hạn bộ nhớ.
4. Ước lượng số byte cần thiết.
5. Chọn thuật toán khác nếu miền không thể cấp phát an toàn.

Kiểm tra này ngăn lỗi cấp phát khổng lồ, tràn số hoặc lỗi chỉ số.

## 13. So sánh counting sort với các thuật toán khác

| Thuật toán | Thời gian thường gặp | Bộ nhớ phụ | Đặc điểm |
|---|---:|---:|---|
| Counting sort | O(n+k) | O(k) hoặc O(n+k) | Không dựa trên so sánh; phù hợp miền nguyên nhỏ |
| Merge sort | O(n log n) | Thường O(n) | Ổn định trong cách cài đặt chuẩn; không phụ thuộc miền khóa |
| Heap sort | O(n log n) | O(1) với cài đặt tại chỗ | Không ổn định; cận thời gian xác định |
| Quick sort | Trung bình O(n log n), xấu nhất O(n²) với biến thể cơ bản | Ngăn xếp tùy cài đặt | Thường nhanh trong thực tế; không ổn định mặc định |
| Radix sort | Phụ thuộc số chữ số và cơ số | Thường có bộ đệm | Sắp xếp theo từng chữ số; có thể dùng counting sort làm bước con |

Counting sort không thay thế mọi thuật toán sắp xếp. Lựa chọn phụ thuộc vào kích thước miền, số phần tử, bộ nhớ, kiểu khóa và yêu cầu ổn định.

### 13.1. Counting sort so với merge sort

Nếu k = O(n), counting sort có thời gian O(n), thấp hơn bậc O(n log n) của merge sort trong mô hình tương ứng. Nhưng counting sort cần mảng đếm theo miền giá trị.

Merge sort hoạt động với các khóa có phép so sánh thứ tự và không cần miền khóa liên tiếp nhỏ. Nếu k rất lớn hoặc khóa không phải số nguyên, merge sort có thể phù hợp hơn.

### 13.2. Counting sort so với radix sort

Radix sort sắp xếp khóa theo từng chữ số hoặc nhóm bit. Mỗi lượt có thể dùng counting sort trên miền chữ số nhỏ.

Nếu khóa có d chữ số và mỗi chữ số có cơ số r, một phân tích thường gặp là O(d(n+r)) cho biến thể LSD với bước counting ổn định. Khi r nhỏ và d bị chặn, thời gian có thể gần tuyến tính theo n.

Radix sort hữu ích khi toàn bộ miền khóa lớn nhưng có biểu diễn chữ số phù hợp. Counting sort trực tiếp cần miền tổng thể nhỏ; radix sort chia miền đó thành nhiều lượt nhỏ hơn.

### 13.3. Counting sort và dữ liệu có thứ tự sẵn

Nếu đầu vào đã gần được sắp xếp, một số thuật toán so sánh thích nghi có thể tận dụng cấu trúc đó. Counting sort vẫn phải đếm n phần tử và thường khởi tạo k ô, nên không tự động có lợi từ việc đầu vào đã gần có thứ tự.

## 14. Ổn định và ứng dụng sắp xếp nhiều tiêu chí

Tính ổn định cho phép sắp xếp nhiều tiêu chí bằng cách thực hiện các lượt sắp xếp ổn định theo thứ tự từ tiêu chí phụ đến tiêu chí chính.

Ví dụ, muốn sắp xếp sinh viên theo:

1. Khoa tăng dần.
2. Điểm giảm dần trong từng khoa.

Có thể:

- Sắp xếp ổn định theo điểm giảm dần.
- Sau đó sắp xếp ổn định theo khoa tăng dần.

Lượt thứ hai giữ nguyên thứ tự điểm bên trong các sinh viên cùng khoa, vì vậy kết quả cuối cùng có thứ tự đúng theo hai tiêu chí.

Counting sort ổn định có thể là một bước trong quy trình này nếu khóa của mỗi lượt thuộc miền nguyên nhỏ.

### 14.1. Điều kiện để ghép nhiều lượt

Mỗi lượt phải ổn định để bảo toàn thứ tự đã tạo bởi các tiêu chí trước đó. Nếu một lượt không ổn định, nó có thể đảo thứ tự giữa các phần tử bằng khóa của lượt hiện tại, làm mất kết quả của tiêu chí phụ.

### 14.2. Khóa phụ có miền nhỏ

Ví dụ, điểm thi từ 0 đến 100 có k = 101. Có thể dùng counting sort ổn định để sắp xếp theo điểm, giữ nguyên thứ tự ban đầu của các bản ghi có cùng điểm.

Nếu muốn sắp xếp theo điểm rồi theo lớp, thực hiện lượt ổn định theo điểm trước, sau đó theo lớp nếu lớp cũng có miền mã nguyên nhỏ. Thứ tự các lượt cần tuân theo nguyên tắc: sắp xếp tiêu chí ít ưu tiên trước, tiêu chí ưu tiên nhất sau.

## 15. Những giả định triển khai cần kiểm tra

### 15.1. Khóa phải nằm trong miền đã chọn

Nếu một phần tử x nhỏ hơn a hoặc lớn hơn b, chỉ số x-a nằm ngoài mảng. Cài đặt phải kiểm tra dữ liệu hoặc bảo đảm miền được tính đúng.

Không được bỏ qua phần tử ngoài miền, vì như vậy kết quả sẽ thiếu dữ liệu và không còn là hoán vị của đầu vào.

### 15.2. Miền phải liên tiếp theo đơn vị đếm

Counting sort cơ bản dành một ô cho mọi số nguyên từ a đến b. Nếu các khóa hợp lệ chỉ là những mã rời rạc như {10, 1000, 1000000}, miền liên tiếp có k gần một triệu dù chỉ có ba giá trị hợp lệ.

Trong trường hợp đó, có thể ánh xạ các mã hợp lệ về hạng nếu đã biết thứ tự của chúng, hoặc chọn cấu trúc thưa.

### 15.3. Không nhầm miền giá trị với số giá trị phân biệt

Gọi u là số khóa phân biệt thực sự xuất hiện. Ta luôn có:

\[
u\le\min(n,k)
\]

Nhưng mảng đếm đặc vẫn dùng k ô, không phải u ô. Sự khác biệt này là nguyên nhân khiến counting sort có thể lãng phí khi miền rất thưa.

### 15.4. Bản ghi và khóa phải tách biệt

Trong biến thể ổn định, count được lập theo khóa, nhưng output phải lưu toàn bộ bản ghi. Nếu chỉ ghi lại khóa, dữ liệu đi kèm sẽ bị mất.

Hãy dùng hàm key(record) để xác định khóa, rồi sao chép nguyên bản ghi vào output ở vị trí đã tính.

### 15.5. Xử lý khóa bằng số thực

Counting sort cơ bản không phù hợp trực tiếp với số thực tùy ý vì không có miền chỉ số nguyên hữu hạn đủ nhỏ.

Nếu giá trị có độ chính xác cố định, có thể nhân với hệ số để quy đổi thành số nguyên. Tuy nhiên, phải xem xét:

- Sai số làm tròn.
- Tràn số khi nhân.
- Kích thước miền sau quy đổi.
- Hai giá trị khác nhau có bị ánh xạ thành cùng khóa hay không.

Nếu không có phép quy đổi chính xác phù hợp, nên chọn thuật toán sắp xếp hỗ trợ thứ tự trên số thực.

## 16. Các trường hợp biên và lỗi thường gặp

1. **Tính k sai.** Miền [a,b] có \(b-a+1\) giá trị, không phải b-a.
2. **Quên dịch chỉ số khi a khác 0.** Phải dùng x-a.
3. **Không xử lý khóa âm.** Khóa âm vẫn hợp lệ nếu miền được dịch về chỉ số không âm.
4. **Cấp phát mảng trước khi kiểm tra k.** Miền rất lớn có thể làm chương trình hết bộ nhớ.
5. **Dùng kiểu bộ đếm quá nhỏ.** Một khóa có thể xuất hiện tới n lần.
6. **Không kiểm tra khóa nằm trong [a,b].** Chỉ số ngoài miền có thể gây lỗi hoặc ghi nhầm bộ nhớ.
7. **Nhầm tần suất với tổng tích lũy.** Hai mảng có ý nghĩa khác nhau và được dùng ở các giai đoạn khác nhau.
8. **Quên tính tổng tích lũy trong biến thể ổn định.** Vị trí đầu ra khi đó không được xác định đúng.
9. **Duyệt đầu vào từ trái sang phải khi dùng vị trí giảm dần.** Cách này có thể làm mất tính ổn định.
10. **Chỉ sao chép khóa mà quên payload.** Kết quả phải giữ toàn bộ bản ghi.
11. **Khẳng định counting sort luôn O(n).** Cận đúng là O(n+k).
12. **Bỏ qua chi phí khởi tạo count.** Ngay cả khi không có giá trị nào ở phần lớn miền, mảng đặc vẫn cần khởi tạo k ô.
13. **Dùng counting sort cho miền thưa cực lớn.** Chi phí có thể phụ thuộc k thay vì n.
14. **Cho rằng counting sort ổn định trong mọi biến thể.** Bản thân cách đếm tần suất và ghi lại giá trị không thể hiện tính ổn định của bản ghi; cần quy trình đặt vị trí ổn định.
15. **Tính hiệu b-a bằng kiểu số có thể tràn.** Cần dùng kiểu rộng và kiểm tra trước khi cấp phát.
16. **Không phân biệt miền cho phép và miền quan sát.** Chọn miền quá rộng làm tăng bộ nhớ không cần thiết.
17. **Bỏ qua chi phí chuyển đổi dữ liệu.** Giải mã, chuẩn hóa hoặc nén tọa độ có thể chi phối tổng thời gian.
18. **So sánh với cận dưới sắp xếp so sánh mà quên giả định.** Counting sort dùng thông tin trực tiếp từ miền khóa, không thuộc mô hình chỉ so sánh.

## 17. Đo thực nghiệm và chọn thuật toán

Cận O(n+k) cho biết xu hướng, nhưng hiệu năng thực tế còn phụ thuộc kích thước bộ đếm, cách cấp phát, cache, bố cục bản ghi và khả năng truy cập bộ nhớ.

Khi benchmark, nên thay đổi n và k độc lập để xác định phần nào chi phối.

### 17.1. Các nhóm dữ liệu nên thử

- n nhỏ, k nhỏ.
- n lớn, k cố định.
- n và k cùng tăng.
- n lớn nhưng k rất nhỏ.
- n nhỏ và k rất lớn.
- Miền khóa dày, phần lớn giá trị xuất hiện.
- Miền khóa thưa, chỉ vài giá trị xuất hiện.
- Dữ liệu có nhiều khóa trùng.
- Bản ghi lớn có payload.
- Khóa âm hoặc miền nằm xa 0.

### 17.2. Các đại lượng cần đo

- Thời gian tìm min/max nếu miền chưa biết.
- Thời gian khởi tạo mảng đếm.
- Thời gian đếm tần suất.
- Thời gian tính tổng tích lũy.
- Thời gian dựng kết quả.
- Bộ nhớ đỉnh.
- Tỷ lệ thời gian cấp phát so với xử lý dữ liệu.
- Thời gian với biến thể ổn định và không ổn định.

Tách các giai đoạn giúp biết chi phí k xuất hiện ở khâu khởi tạo, tích lũy hay duyệt miền.

### 17.3. Cách diễn giải

Nếu tăng n gấp đôi trong khi k giữ nguyên, thời gian thường tăng gần tuyến tính theo n.

Nếu tăng k gấp đôi trong khi n giữ nguyên, thời gian của cài đặt quét toàn bộ miền có thể tăng gần tuyến tính theo k.

Nếu k rất lớn, phần khởi tạo count có thể chi phối dù số phần tử ít. Đây là dấu hiệu nên cân nhắc cấu trúc thưa hoặc thuật toán khác.

Không nên dùng một ngưỡng k/n cố định cho mọi ứng dụng. Ngưỡng thực tế phụ thuộc bộ nhớ, kiểu dữ liệu, runtime, cache và yêu cầu thời gian.

## 18. Ví dụ chọn giải pháp theo n và k

### 18.1. Điểm thi từ 0 đến 100

Có n = 200.000 bản ghi, khóa là điểm nguyên từ 0 đến 100. Khi đó k = 101.

Counting sort có thời gian O(200.000 + 101), và mảng đếm rất nhỏ. Nếu cần giữ thứ tự bản ghi cùng điểm, dùng biến thể ổn định.

### 18.2. Số lượng mặt hàng theo mã từ 1 đến 50.000

Nếu n = 1.000.000 và mã nằm trong [1, 50.000], k = 50.000. Mảng đếm có kích thước vừa phải so với n. Counting sort có thể phù hợp, nhất là khi chỉ cần sắp xếp mã hoặc nhóm bản ghi theo mã.

### 18.3. Dữ liệu có miền rộng

Nếu n = 500 nhưng khóa nằm trong đoạn [−10^12, 10^12], k xấp xỉ hai nghìn tỷ. Mảng đếm đặc không thực tế.

Có thể dùng merge sort hoặc một thuật toán so sánh khác; nếu chỉ có ít giá trị phân biệt, có thể đếm bằng bảng băm rồi sắp xếp các khóa phân biệt.

### 18.4. Miền nhỏ nhưng bản ghi lớn

Nếu bản ghi có kích thước lớn, biến thể ổn định cần output chứa n bản ghi hoặc n tham chiếu. Có thể lưu chỉ số của bản ghi vào output rồi tạo thứ tự tham chiếu, tránh sao chép payload lớn trong giai đoạn sắp xếp.

Tuy nhiên, khi đọc kết quả theo tham chiếu, ứng dụng cần giữ dữ liệu gốc còn sống và tính chi phí truy cập gián tiếp.

## 19. Bài tập tự kiểm tra

### Bài 1: Tính kích thước miền

Khóa là các số nguyên trong đoạn [−5, 12]. Mảng đếm cần bao nhiêu ô?

**Đáp án:**

\[
k=12-(-5)+1=18
\]

Cần 18 ô, tương ứng các giá trị từ −5 đến 12.

### Bài 2: Ánh xạ chỉ số

Với a = −5, khóa x = 3 được ánh xạ vào chỉ số nào?

**Đáp án:**

\[
index(3)=3-(-5)=8
\]

Khóa 3 nằm ở ô chỉ số 8 nếu mảng bắt đầu từ 0.

### Bài 3: Tính tần suất

Cho A = [2, 1, 2, 3, 1, 2], miền [1,3]. Viết mảng tần suất.

**Đáp án:**

Giá trị 1 xuất hiện hai lần, 2 xuất hiện ba lần, 3 xuất hiện một lần. Mảng count theo thứ tự [1,2,3] là [2,3,1].

### Bài 4: Kết quả sắp xếp

Với dữ liệu ở Bài 3, kết quả counting sort là gì?

**Đáp án:**

\[
[1,1,2,2,2,3]
\]

Mỗi giá trị được ghi theo số lần xuất hiện và theo thứ tự tăng dần.

### Bài 5: Phân tích thời gian

Một đầu vào có n = 50.000 phần tử, miền có k = 200. Thời gian counting sort có bậc nào?

**Đáp án:**

\[
O(n+k)=O(50.000+200)=O(n)
\]

Vì k nhỏ hơn nhiều so với n, chi phí đọc và đếm phần tử chi phối.

### Bài 6: Miền lớn

Một đầu vào có n = 100 phần tử nhưng k = 10.000.000. Vì sao counting sort có thể không phù hợp?

**Đáp án:**

Thuật toán cần khởi tạo và thường quét mười triệu ô đếm, dù chỉ có 100 phần tử. Chi phí thời gian và bộ nhớ phụ thuộc k, nên miền quá rộng so với n làm cách tiếp cận này lãng phí.

### Bài 7: Tính ổn định

Đầu vào gồm các bản ghi A(2), B(1), C(2). Thứ tự nào giữa A và C phải được giữ trong kết quả ổn định?

**Đáp án:**

A phải đứng trước C vì A xuất hiện trước C trong đầu vào và cả hai có khóa 2.

### Bài 8: Chiều duyệt

Vì sao biến thể counting sort ổn định duyệt đầu vào từ phải sang trái khi đặt bản ghi vào output bằng count[j]-1?

**Đáp án:**

Bản ghi xuất hiện sau được đặt trước vào vị trí lớn hơn. Bản ghi xuất hiện trước được đặt sau vào vị trí nhỏ hơn trong cùng đoạn khóa. Nhờ vậy thứ tự ban đầu của các bản ghi cùng khóa được giữ nguyên.

### Bài 9: Cận dưới

Vì sao counting sort O(n+k) không mâu thuẫn với cận dưới \(\Omega(n\log n)\) của sắp xếp dựa trên so sánh?

**Đáp án:**

Cận dưới áp dụng cho mô hình chỉ dùng so sánh để xác định thứ tự. Counting sort sử dụng giá trị khóa làm chỉ số và giả định miền nguyên có kích thước k đủ nhỏ. Hai thuật toán khai thác các mô hình đầu vào khác nhau.

### Bài 10: Tính bộ nhớ

Một counting sort ổn định có n = 1.000.000 bản ghi và k = 1.000. Mảng output lưu một tham chiếu 8 byte cho mỗi bản ghi, mảng count dùng bộ đếm 8 byte. Ước lượng bộ nhớ thô của hai mảng.

**Đáp án:**

Output cần khoảng 8.000.000 byte; count cần khoảng 8.000 byte. Tổng gần 8.008.000 byte, chưa tính metadata và các chi phí runtime khác.

### Bài 11: Miền âm

Cho A = [−2, 0, −1, 0], miền [−2,0]. Mảng đếm và kết quả là gì?

**Đáp án:**

Các chỉ số lần lượt ánh xạ −2 → 0, −1 → 1, 0 → 2. Tần suất là [1,1,2], kết quả là [−2,−1,0,0].

### Bài 12: Chọn thuật toán

Có n = 2.000.000 khóa nguyên, miền cho phép [0, 999]. Có cần dùng merge sort không?

**Đáp án:**

Không nhất thiết. k = 1.000 rất nhỏ so với n, nên counting sort có thời gian O(n+k), bộ nhớ đếm nhỏ và có thể sắp xếp tuyến tính theo n. Nếu dữ liệu là bản ghi và cần giữ thứ tự các khóa bằng nhau, dùng biến thể ổn định.

## 20. Quy trình phân tích và triển khai counting sort

Khi cân nhắc counting sort, hãy thực hiện theo trình tự:

1. Xác định khóa sắp xếp và đơn vị biểu diễn khóa.
2. Xác định n, số phần tử đầu vào.
3. Xác định miền khóa [a,b] từ đặc tả hoặc quét dữ liệu.
4. Tính \(k=b-a+1\) bằng kiểu số đủ rộng.
5. Kiểm tra k có thể cấp phát và khởi tạo trong giới hạn bộ nhớ hay không.
6. Ước lượng n+k để đánh giá thời gian.
7. Quyết định chỉ cần sắp xếp giá trị hay cần sắp xếp toàn bộ bản ghi.
8. Nếu cần ổn định, dùng tần suất, tổng tích lũy và duyệt đầu vào từ phải sang trái.
9. Chọn kiểu bộ đếm có thể chứa tới n.
10. Kiểm tra mọi khóa nằm trong miền đã chọn.
11. Xử lý đầu vào rỗng và miền có một giá trị.
12. Tránh tràn số khi dịch khóa và tính chỉ số.
13. Nếu k lớn hơn rất nhiều so với n, cân nhắc cấu trúc thưa, nén tọa độ hoặc thuật toán sắp xếp khác.
14. Đo riêng thời gian khởi tạo, đếm, tích lũy và dựng kết quả.
15. Kiểm tra kết quả là hoán vị của đầu vào, không giảm và giữ ổn định nếu đó là yêu cầu.

### 20.1. Các kiểm tra sau khi sắp xếp

Một kết quả hợp lệ cần thỏa:

- Độ dài output bằng n.
- Mọi bản ghi đầu vào xuất hiện đúng một lần trong output.
- Khóa của output không giảm.
- Nếu thuật toán được yêu cầu ổn định, thứ tự tương đối của các bản ghi cùng khóa không thay đổi.

Với dữ liệu nhỏ, có thể đối chiếu với một thuật toán sắp xếp chuẩn hoặc vét cạn để kiểm tra chương trình. Khi kiểm tra tính ổn định, nên gắn thêm chỉ số vị trí ban đầu vào từng bản ghi và xác nhận các chỉ số tăng dần trong mỗi nhóm khóa bằng nhau.

## 21. Kết luận về counting sort theo n và k

Counting sort sắp xếp khóa nguyên bằng cách đếm tần suất trong một miền giá trị liên tiếp. Với n phần tử và miền [a,b] có \(k=b-a+1\) giá trị, thuật toán chuẩn cần O(n+k) thời gian. Mảng đếm dùng O(k) bộ nhớ; biến thể ổn định còn cần mảng output O(n), nên tổng bộ nhớ phụ là O(n+k).

Khi k nhỏ hoặc \(k=O(n)\), counting sort có thể chạy tuyến tính theo số phần tử. Khi k lớn hơn rất nhiều so với n, chi phí khởi tạo và quét miền khóa có thể chi phối, làm thuật toán kém phù hợp dù đầu vào nhỏ. Khóa âm được xử lý bằng chỉ số x-a; miền chưa biết có thể được tìm bằng một lượt quét, nhưng cần kiểm tra tràn số và giới hạn cấp phát.

Biến thể ổn định dùng tổng tích lũy để xác định đoạn vị trí cho từng khóa và duyệt đầu vào từ phải sang trái để giữ thứ tự các bản ghi bằng khóa. Khi lựa chọn counting sort, hãy xem xét đồng thời n, k, bộ nhớ, kiểu khóa, độ ổn định và chi phí chuyển đổi dữ liệu. Đây là cơ sở để quyết định liệu việc đếm trực tiếp có phù hợp hơn một thuật toán sắp xếp dựa trên so sánh hay không.

