# Vòng lặp tam giác và các cận phụ thuộc chỉ số ngoài

Trong vòng lặp lồng nhau, số lần chạy của vòng trong có thể phụ thuộc vào giá trị hiện tại của biến vòng ngoài. Khi cận trong tăng hoặc giảm theo chỉ số ngoài, số lần thực hiện ở mỗi lượt không bằng nhau. Cấu trúc này thường được gọi là **vòng lặp tam giác** vì các cặp chỉ số được duyệt tạo thành một nửa ma trận vuông.

Ví dụ, vòng ngoài chạy n lần, nhưng vòng trong ở lượt thứ i chỉ chạy i lần. Tổng số lần thực hiện thân trong là:

    0 + 1 + 2 + ... + (n - 1) = n(n - 1) / 2

Do đó thời gian là Θ(n²). Để phân tích đúng, ta phải đếm số lần lặp của vòng trong tại từng giá trị của biến ngoài, viết tổng tương ứng rồi rút gọn theo n. Cách làm này áp dụng cho cận tuyến tính, cận bình phương, bước nhảy theo cấp số nhân, tổng điều hòa và vòng lặp dừng theo dữ liệu.

## 1. Cận vòng lặp trong phụ thuộc chỉ số ngoài

Xét cấu trúc:

    for i = 0; i < n; i++:
        for j = L(i); j < U(i); j++:
            process(i, j)

Vòng ngoài nhận các giá trị i = 0, 1, ..., n - 1. Với mỗi i, vòng trong bắt đầu ở L(i), kết thúc trước U(i). Nếu hai cận là số nguyên và U(i) > L(i), số lần lặp là:

    C_i = U(i) - L(i)

Nếu cận trên không lớn hơn cận dưới, vòng trong không chạy. Vì vậy:

    C_i = max(0, U(i) - L(i))

Tổng số lần gọi process là:

    C(n) = sum từ i=0 đến n-1 của max(0, U(i) - L(i))

Nếu mỗi lượt thân có chi phí O(1), thời gian tổng quát là O(n + C(n)), vì mỗi lượt vòng ngoài còn có chi phí điều khiển riêng. Khi C(n) = Ω(n), có thể rút gọn thành O(C(n)).

Nếu chi phí thân phụ thuộc cả hai chỉ số, gọi c(i,j) là chi phí ở cặp (i,j). Khi đó cần tính tổng chi phí của mọi cặp được duyệt, cộng thêm O(n) cho vòng ngoài. Đếm số lượt chỉ đủ khi chi phí mỗi lượt là hằng số hoặc đã có một cận thích hợp.

## 2. Vòng lặp tam giác tăng

Xét:

    for i = 0; i < n; i++:
        for j = 0; j < i; j++:
            process(i, j)

Ở lượt ngoài có chỉ số i, vòng trong chạy i lần. Số lượt theo từng dòng là:

    0, 1, 2, ..., n - 1

Tổng số lần gọi process:

    C(n) = 0 + 1 + ... + (n - 1)
         = n(n - 1) / 2

Do đó C(n) = Θ(n²).

Vòng ngoài chạy n lần, nhưng vòng trong không chạy đủ n lần ở mỗi lượt. Phép nhân n × n cho một cận trên O(n²), còn tổng cho số phép xử lý chính xác hơn.

### 2.1. Liệt kê các cặp chỉ số

Cấu trúc này sinh các cặp:

    (1,0), (2,0), (2,1), (3,0), (3,1), (3,2), ...

Mỗi cặp thỏa 0 ≤ j < i < n. Đây là cách liệt kê mọi cặp chỉ số phân biệt theo thứ tự tăng, không lặp lại cặp đảo ngược.

Số cặp bằng số cách chọn hai chỉ số từ n chỉ số:

    C(n, 2) = n(n - 1) / 2

Góc nhìn tổ hợp hữu ích khi vòng lặp liệt kê cặp, bộ ba hoặc tập con có kích thước cố định.

## 3. Vòng lặp tam giác giảm

Xét:

    for i = 0; i < n; i++:
        for j = i; j < n; j++:
            process(i, j)

Ở lượt ngoài có chỉ số i, vòng trong nhận i, i+1, ..., n-1, nên có n-i lần lặp.

Tổng số lần gọi process:

    C(n) = n + (n - 1) + ... + 1
         = n(n + 1) / 2

Vì vậy C(n) = Θ(n²).

Vòng lặp sinh các cặp 0 ≤ i ≤ j < n, bao gồm đường chéo i = j. Nếu chỉ muốn cặp có hai chỉ số khác nhau, bắt đầu vòng trong từ i+1:

    C(n) = (n - 1) + (n - 2) + ... + 1
         = n(n - 1) / 2

Hai cách có cùng bậc tiệm cận nhưng xử lý các tập cặp khác nhau.

## 4. Cận mở, cận đóng và lỗi lệch một đơn vị

Điều kiện < và <= làm số lượt lệch một đơn vị ở mỗi lượt ngoài. Khi có n lượt ngoài, tổng sai khác có thể là O(n). Sai khác này thường không đổi bậc tiệm cận, nhưng ảnh hưởng đến chỉ số và tính đúng đắn.

| Vòng lặp trong | Số lượt tại i | Tổng khi i từ 0 đến n-1 |
|---|---:|---:|
| j = 0; j < i | i | n(n-1)/2 |
| j = 0; j <= i | i+1 | n(n+1)/2 |
| j = i; j < n | n-i | n(n+1)/2 |
| j = i+1; j < n | n-i-1 | n(n-1)/2 |
| j = 0; j < n-i | n-i | n(n+1)/2 |

Ví dụ, khi vòng trong có điều kiện j <= i, nó chạy i+1 lần. Tổng là:

    1 + 2 + ... + n = n(n + 1) / 2

Cần xác định rõ điểm bắt đầu, điều kiện dừng và bước tăng trước khi viết tổng.

## 5. Vòng lặp tam giác có ba cấp

Xét:

    for i = 1; i <= n; i++:
        for j = 1; j <= i; j++:
            for k = 1; k <= j; k++:
                process(i, j, k)

Với một giá trị i, vòng j chạy từ 1 đến i. Ở mỗi giá trị j, vòng k chạy j lần. Số lần thực hiện thân trong cùng một lượt i là:

    1 + 2 + ... + i = i(i + 1) / 2

Tổng số lần thực hiện:

    C(n) = sum từ i=1 đến n của i(i+1)/2
         = n(n + 1)(n + 2) / 6

Do đó C(n) = Θ(n³). Đây cũng là số bộ ba chỉ số 1 ≤ k ≤ j ≤ i ≤ n. Có ba vòng lặp không tự động có nghĩa là O(n³); phải tính cận của từng vòng.

## 6. Cận trong là hàm của chỉ số ngoài

### 6.1. Cận tuyến tính

    for i = 1; i <= n; i++:
        for j = 1; j <= 3*i; j++:
            process(i, j)

Ở lượt i, vòng trong chạy 3i lần. Tổng:

    C(n) = 3(1 + 2 + ... + n)
         = 3n(n + 1) / 2
         = Θ(n²)

Hệ số 3 không ảnh hưởng bậc tiệm cận.

### 6.2. Cận bình phương

    for i = 1; i <= n; i++:
        for j = 1; j <= i*i; j++:
            process(i, j)

Số lượt tại i là i². Tổng:

    C(n) = 1² + 2² + ... + n²
         = n(n + 1)(2n + 1) / 6
         = Θ(n³)

Vòng ngoài chỉ chạy n lần, nhưng cận trong tăng theo bình phương của i, nên tổng thời gian có bậc ba.

### 6.3. Cận căn bậc hai

    for i = 1; i <= n; i++:
        for j = 1; j*j <= i; j++:
            process(i, j)

Vòng trong chạy floor(sqrt(i)) lần. Tổng:

    C(n) = sum từ i=1 đến n của floor(sqrt(i))
         = Θ(n^(3/2))

Tổng của các cận phụ thuộc chỉ số có thể tạo ra số mũ phân số.

## 7. Vòng lặp trong tăng theo cấp số nhân

Nếu biến trong được nhân hoặc chia theo một hệ số cố định, số lượt thường là logarithmic thay vì tuyến tính.

Xét:

    for i = 1; i <= n; i++:
        for j = 1; j < i; j *= 2:
            process(i, j)

Với i > 1, các giá trị của j là 1, 2, 4, 8, ... nhỏ hơn i. Số lượt là ceil(log₂(i)). Với i = 1, vòng trong không chạy. Tổng:

    C(n) = sum từ i=2 đến n của ceil(log₂(i))
         = Θ(n log n)

Một biến thể chia đôi:

    for i = 1; i <= n; i++:
        for j = i; j > 0; j /= 2:
            process(i, j)

Vòng trong có floor(log₂(i)) + 1 lần lặp với i ≥ 1. Tổng vẫn là:

    sum từ i=1 đến n của Θ(log i) = Θ(n log n)

Hãy giải bất đẳng thức điều kiện dừng để tìm số lần cập nhật biến, thay vì coi bước nhảy nhân đôi là bước cộng hằng số.

## 8. Tổng điều hòa từ cận phụ thuộc i

Tổng điều hòa là:

    H_n = 1 + 1/2 + ... + 1/n = Θ(log n)

Xét vòng lặp:

    for i = 1; i <= n; i++:
        for j = i; j <= n; j += i:
            process(i, j)

Ở lượt i, biến j nhận i, 2i, 3i, ... không vượt quá n. Số lần lặp là floor(n/i).

Tổng số lần thực hiện:

    C(n) = sum từ i=1 đến n của floor(n/i)

Vì n/i - 1 < floor(n/i) ≤ n/i, tổng có bậc:

    C(n) = Θ(n × H_n) = Θ(n log n)

Cấu trúc này thường xuất hiện khi liệt kê các bội số của từng số i, hoặc khi vòng trong tăng theo bước bằng chỉ số ngoài.

## 9. Khi số lần lặp phụ thuộc dữ liệu

Không phải mọi cận vòng lặp đều cố định theo i. Vòng lặp có thể kết thúc khi tìm thấy phần tử, đạt một điều kiện hoặc gặp dữ liệu đặc biệt.

Ví dụ:

    for i = 0; i < n; i++:
        j = 0
        while j < n and A[j] != key:
            j++
        process(i)

Số lần chạy vòng while phụ thuộc vị trí của key trong mảng. Nếu key ở đầu, vòng lặp dừng sớm; nếu key ở cuối hoặc không tồn tại, nó có thể chạy n lần.

Cần nêu rõ loại bảo đảm:

- **Trường hợp tốt nhất:** dữ liệu làm vòng lặp dừng sớm nhất.
- **Trường hợp xấu nhất:** dữ liệu khiến vòng lặp chạy nhiều nhất.
- **Trường hợp trung bình:** cần phân bố xác suất cụ thể cho dữ liệu hoặc vị trí tìm thấy.

Không được đưa ra số lần lặp trung bình nếu chưa có giả định về phân bố đầu vào.

## 10. Quy trình phân tích vòng lặp tam giác

1. **Liệt kê giá trị biến ngoài.** Xác định chính xác miền của i.
2. **Cố định một giá trị i.** Xem vòng lặp trong như vòng lặp riêng và tính số lượt.
3. **Giải điều kiện dừng.** Tìm số nguyên lớn nhất hoặc nhỏ nhất mà biến trong có thể nhận.
4. **Viết số lượt thành hàm của i.** Dùng C_i, có xét trường hợp vòng trong không chạy.
5. **Cộng theo mọi lượt ngoài.** Viết C(n) = sum C_i.
6. **Tính chi phí thân.** Nếu thân không phải O(1), cộng chi phí của từng lần thực hiện.
7. **Rút gọn tổng.** Dùng tổng số học, tổng bình phương, tổng logarit hoặc tổng điều hòa.
8. **Xác định bậc tiệm cận.** Giữ số hạng tăng nhanh nhất và chứng minh cận phù hợp.
9. **Kiểm tra cận mở/đóng.** Xác nhận điểm bắt đầu, < hay <=, và bước nhảy.
10. **Kiểm tra đầu vào biên.** Xét n=0, n=1, giá trị nhỏ nhất và trường hợp vòng trong rỗng.

## 11. Bảng nhận diện nhanh

Giả sử i chạy từ 1 đến n, thân vòng lặp có chi phí hằng số:

| Số lần lặp trong tại i | Tổng công việc | Bậc |
|---|---|---|
| i | sum i | Θ(n²) |
| i+1 | sum(i+1) | Θ(n²) |
| n-i+1 | sum(n-i+1) | Θ(n²) |
| 3i | 3 sum i | Θ(n²) |
| i² | sum i² | Θ(n³) |
| sqrt(i) | sum sqrt(i) | Θ(n^(3/2)) |
| log(i) | sum log(i) | Θ(n log n) |
| n/i | n sum(1/i) | Θ(n log n) |

Bảng chỉ là gợi ý nhận dạng. Khi vòng lặp có phép chia nguyên, điều kiện dừng phức tạp hoặc chi phí thân thay đổi, cần quay lại đếm chính xác trước khi dùng bậc tiệm cận.

## 12. Những lỗi thường gặp

**Nhân số lượt tối đa của vòng ngoài và vòng trong.** Điều này có thể cho một cận trên đúng nhưng lỏng. Với vòng lặp tam giác, viết tổng theo i cho kết quả chính xác hơn.

**Quên rằng vòng trong bắt đầu tại i.** Với cận j=i và j<n, số lượt là n-i, không phải n.

**Nhầm < với <=.** Vòng j=0; j<i có i lượt; vòng j=0; j<=i có i+1 lượt.

**Coi vòng lặp có bước nhân là tuyến tính.** Khi biến tăng theo cấp số nhân, số lượt thường là logarithmic.

**Bỏ qua phần dư khi bước nhảy không chia hết cận.** Số lượt cần hàm sàn hoặc hàm trần tùy điều kiện dừng.

**Cho rằng có ba vòng lặp thì luôn là O(n³).** Nếu một vòng chỉ chạy logarit hoặc cận phụ thuộc theo cách khác, phải tính tổng lồng nhau.

**Dùng trung bình mà không có phân bố.** Khi số lượt phụ thuộc dữ liệu, cần phân biệt tốt nhất, xấu nhất và trung bình.

**Không tính chi phí thân vòng lặp.** Nếu thân gọi một hàm O(n), tổng số lượt không phải toàn bộ thời gian.

## 13. Bài tập tự luyện

1. Tính chính xác số lần gọi process trong hai vòng lặp i=0,...,n-1 và j=0,...,i-1. Cho biết bậc tiệm cận.
2. Thay điều kiện vòng trong thành j<=i. Tổng số lần thực hiện thay đổi bao nhiêu?
3. Một vòng ngoài chạy i=1,...,n, vòng trong chạy j=i,...,n. Hãy viết tổng và tính số lần lặp chính xác.
4. Xét ba vòng lặp i=1,...,n, j=1,...,i, k=1,...,j. Hãy tính tổng số lần thực hiện thân trong.
5. Vòng ngoài chạy i=1,...,n, vòng trong chạy j=1,2,4,... khi j<i. Hãy tính tổng số lần lặp theo bậc tiệm cận.
6. Với mỗi i, vòng trong xét j=i,2i,3i,... không vượt quá n. Hãy giải thích vì sao tổng thời gian là Θ(n log n).
7. Một vòng lặp trong chạy floor(sqrt(i)) lần ở lượt ngoài thứ i. Hãy xác định bậc của tổng.
8. Một vòng while dừng khi tìm thấy khóa trong mảng. Nêu trường hợp tốt nhất, xấu nhất và thông tin cần có để tính trường hợp trung bình.

Vòng lặp tam giác được phân tích bằng cách đếm số lượt của vòng trong tại từng giá trị biến ngoài rồi cộng các lượt đó. Cận phụ thuộc tuyến tính thường tạo tổng bậc hai; cận bình phương có thể tạo bậc ba; cận logarithmic hoặc tổng điều hòa thường tạo n log n. Khi viết đúng miền chỉ số, điều kiện dừng, bước nhảy và chi phí thân, ta có thể xác định tổng công việc thay vì dựa vào số lượng vòng lặp một cách máy móc.
