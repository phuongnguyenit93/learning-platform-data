# Chứng minh trực tiếp từ định nghĩa tiệm cận

Khi nói một hàm thời gian là O(n²), ta đang khẳng định rằng từ một kích thước đầu vào đủ lớn trở đi, hàm đó không tăng nhanh hơn một hằng số nhân với n². Đây là một mệnh đề toán học có lượng từ và điều kiện cụ thể. Để chứng minh, ta phải tìm được hằng số và ngưỡng sao cho bất đẳng thức đúng với mọi kích thước nằm sau ngưỡng ấy.

Trong module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, ký hiệu tiệm cận được dùng để so sánh tốc độ tăng của thời gian, bộ nhớ và các tài nguyên theo quy mô đầu vào. Bài học này tập trung vào cách chứng minh trực tiếp từ định nghĩa: chọn hằng số, chọn ngưỡng, biến đổi bất đẳng thức và giải thích vì sao kết quả đúng với mọi đầu vào đủ lớn. Kỹ năng này giúp ta phân loại chính xác một cận, kiểm tra các tuyên bố độ phức tạp và tránh dựa vào trực giác hoặc một vài giá trị thử nghiệm.

Sau bài học, bạn có thể:

- Phát biểu định nghĩa O lớn, Ω lớn và Θ lớn bằng lượng từ và bất đẳng thức.
- Xây dựng chứng minh trực tiếp bằng cách chọn hằng số và ngưỡng phù hợp.
- Chứng minh các hàm đa thức được chặn bởi số hạng bậc cao nhất.
- Chứng minh cận cho tổng vòng lặp và các biểu thức chứa logarit.
- Bác bỏ một cận sai bằng phản chứng hoặc bằng cách chọn đầu vào đủ lớn.
- Phân biệt chứng minh tiệm cận với kiểm thử trên một số kích thước hữu hạn.

## 1. Ý nghĩa của chứng minh tiệm cận

Ký hiệu tiệm cận mô tả quan hệ tăng trưởng khi kích thước đầu vào tiến đến vô hạn. Ta không cần hai hàm có giá trị bằng nhau, cũng không yêu cầu quan hệ cận phải đúng với mọi kích thước nhỏ. Ta chỉ quan tâm đến việc quan hệ đó đúng từ một ngưỡng hữu hạn trở đi.

Ví dụ, xét:

    f(n) = 3n² + 5n + 2

Khi n lớn, thành phần n² chi phối tốc độ tăng. Ta dự đoán f(n) có cùng bậc với n². Nhưng để chứng minh Θ(n²), cần xác nhận có hai hằng số dương c₁, c₂ và một ngưỡng n₀ sao cho:

    c₁n² ≤ 3n² + 5n + 2 ≤ c₂n²

với mọi n ≥ n₀.

Chứng minh trực tiếp là quá trình tìm những hằng số đó và chỉ ra các bất đẳng thức hợp lệ. Đây là nền tảng để phân tích thuật toán một cách có thể kiểm tra và tái lập.

### 1.1. Vì sao không cần đúng ở mọi n?

Một số biểu thức có hành vi khác thường ở các kích thước nhỏ. Chẳng hạn log₂(n) chỉ được xác định với n dương, và log₂(1) bằng 0. Nếu so sánh n với log₂(n), bất đẳng thức có thể cần một ngưỡng lớn hơn 1 mới đúng theo hướng mong muốn.

Định nghĩa tiệm cận cho phép bỏ qua một số hữu hạn trường hợp đầu. Tuy nhiên, không được bỏ qua chúng một cách tùy tiện khi viết thuật toán hoặc xác định miền đầu vào. Định nghĩa chỉ nói rằng cận phải đúng với mọi n từ n₀ trở đi; hành vi ở những kích thước nhỏ vẫn cần được xử lý đúng trong chương trình.

### 1.2. Điều kiện về hàm

Trong phân tích độ phức tạp, f(n) thường là hàm không âm biểu diễn số phép toán, thời gian hoặc bộ nhớ. Khi phát biểu định nghĩa, ta giả sử f và g không âm từ một ngưỡng nào đó trở đi.

Nếu hàm có thể âm vô hạn lần hoặc đổi dấu liên tục, cách phát biểu cận phải được xem xét cẩn thận. Với chi phí thuật toán, giả định không âm thường tự nhiên vì số phép toán và lượng bộ nhớ không âm.

Trong bài học, n thường là số nguyên dương. Các định nghĩa tương tự áp dụng cho biến thực nếu miền và cách tiến tới vô hạn được nêu rõ.

## 2. Định nghĩa O lớn, Ω lớn và Θ lớn

Cho f(n) và g(n) là hai hàm không âm từ một ngưỡng trở đi.

### 2.1. Định nghĩa O lớn

Ta nói:

    f(n) = O(g(n))

nếu tồn tại các hằng số c > 0 và n₀ sao cho:

    0 ≤ f(n) ≤ c·g(n)

với mọi n ≥ n₀.

Ý nghĩa: g(n), sau khi nhân với một hằng số thích hợp, là cận trên tiệm cận của f(n).

Khi chứng minh O lớn, nhiệm vụ là tìm c và n₀. Không cần tìm các hằng số nhỏ nhất. Bất kỳ cặp hằng số hợp lệ nào cũng đủ.

### 2.2. Định nghĩa Ω lớn

Ta nói:

    f(n) = Ω(g(n))

nếu tồn tại các hằng số c > 0 và n₀ sao cho:

    0 ≤ c·g(n) ≤ f(n)

với mọi n ≥ n₀.

Ý nghĩa: f(n) không nhỏ hơn một hằng số nhân với g(n) khi n đủ lớn. Đây là cận dưới tiệm cận.

Khi chứng minh Ω lớn, ta cần chỉ ra rằng f(n) đủ lớn so với g(n), không phải chỉ tìm một ví dụ mà f(n) lớn hơn g(n).

### 2.3. Định nghĩa Θ lớn

Ta nói:

    f(n) = Θ(g(n))

nếu tồn tại các hằng số c₁ > 0, c₂ > 0 và n₀ sao cho:

    0 ≤ c₁·g(n) ≤ f(n) ≤ c₂·g(n)

với mọi n ≥ n₀.

Ý nghĩa: f(n) vừa có cận trên vừa có cận dưới cùng bậc với g(n). Hai hàm có cùng tốc độ tăng trưởng tiệm cận, sai khác tối đa bởi các hệ số hằng số theo hai phía.

Một cách chứng minh Θ thường là chứng minh riêng O và Ω với cùng hàm g. Hai chứng minh có thể dùng các hằng số và ngưỡng khác nhau; ta luôn có thể chọn ngưỡng chung bằng giá trị lớn hơn trong hai ngưỡng.

### 2.4. Bảng tóm tắt

| Ký hiệu | Bất đẳng thức cần chứng minh | Vai trò |
|---|---|---|
| O(g(n)) | f(n) ≤ c·g(n) | Cận trên |
| Ω(g(n)) | f(n) ≥ c·g(n) | Cận dưới |
| Θ(g(n)) | c₁·g(n) ≤ f(n) ≤ c₂·g(n) | Cùng bậc tăng trưởng |

Ở đây c, c₁, c₂ phải là hằng số dương, không phụ thuộc n. Ngưỡng n₀ cũng là một hằng số cố định, không được thay đổi theo từng n.

## 3. Khuôn mẫu chứng minh trực tiếp

Một chứng minh trực tiếp từ định nghĩa thường có bốn phần:

1. Viết lại điều cần chứng minh theo định nghĩa.
2. Chọn một ngưỡng n₀ để các bất đẳng thức phụ trở nên đúng.
3. Chọn hằng số c hoặc c₁, c₂.
4. Biến đổi để chỉ ra bất đẳng thức cần thiết đúng với mọi n ≥ n₀.

Có thể dùng khuôn sau.

**Chứng minh f(n) = O(g(n)):**

- Chọn c > 0 và n₀.
- Xét một n bất kỳ thỏa n ≥ n₀.
- Dùng các tính chất của n để chứng minh f(n) ≤ c·g(n).
- Kết luận theo định nghĩa O lớn.

**Chứng minh f(n) = Ω(g(n)):**

- Chọn c > 0 và n₀.
- Xét một n bất kỳ thỏa n ≥ n₀.
- Chứng minh f(n) ≥ c·g(n).
- Kết luận theo định nghĩa Ω lớn.

**Chứng minh f(n) = Θ(g(n)):**

- Chứng minh cận trên f(n) ≤ c₂·g(n).
- Chứng minh cận dưới f(n) ≥ c₁·g(n).
- Chọn ngưỡng chung đủ lớn và kết luận theo định nghĩa Θ lớn.

Điểm quan trọng là câu “với mọi n ≥ n₀”. Chỉ chứng minh cho một n cụ thể hoặc một số giá trị thử không đáp ứng lượng từ này.

## 4. Ví dụ 1: Chứng minh 3n² + 5n + 2 = O(n²)

Ta cần tìm c > 0 và n₀ sao cho:

    3n² + 5n + 2 ≤ c·n²

với mọi n ≥ n₀.

Với n ≥ 1, ta có:

    n ≤ n²
    1 ≤ n²

Do đó:

    3n² + 5n + 2
      ≤ 3n² + 5n² + 2n²
      = 10n²

Chọn c = 10 và n₀ = 1. Hai hằng số này thỏa định nghĩa, vì bất đẳng thức đúng với mọi số nguyên n ≥ 1.

Vậy:

    3n² + 5n + 2 = O(n²)

Ta không cần tìm c nhỏ nhất. Chọn c = 11 hoặc c = 100 cũng hợp lệ, miễn bất đẳng thức đúng từ một ngưỡng cố định trở đi.

### 4.1. Viết chứng minh đầy đủ

Một cách trình bày ngắn gọn:

Với mọi n ≥ 1, n ≤ n² và 1 ≤ n². Suy ra:

    3n² + 5n + 2 ≤ 10n²

Chọn c = 10 và n₀ = 1. Theo định nghĩa O lớn, ta có:

    3n² + 5n + 2 = O(n²)

Chứng minh này trực tiếp nêu hằng số, ngưỡng và lý do bất đẳng thức đúng.

## 5. Ví dụ 2: Chứng minh 3n² + 5n + 2 = Ω(n²)

Theo định nghĩa Ω lớn, ta cần tìm c > 0 và n₀ sao cho:

    3n² + 5n + 2 ≥ c·n²

Với n ≥ 1, các số hạng 5n và 2 đều không âm. Vì vậy:

    3n² + 5n + 2 ≥ 3n²

Chọn c = 3 và n₀ = 1.

Do đó:

    3n² + 5n + 2 = Ω(n²)

Kết hợp với chứng minh O ở trên, ta có:

    3n² + 5n + 2 = Θ(n²)

Đây là cách thường dùng để chứng minh một đa thức có cùng bậc với số hạng bậc cao nhất khi hệ số của số hạng đó dương và các số hạng còn lại không làm mất cận dưới.

## 6. Chứng minh một đa thức có bậc bằng số mũ lớn nhất

Xét đa thức:

    p(n) = a_kn^k + a_(k-1)n^(k-1) + ... + a_1n + a_0

Giả sử k là số nguyên không âm, a_k > 0 và các hệ số đều không âm. Ta muốn chứng minh:

    p(n) = Θ(n^k)

### 6.1. Cận dưới

Vì các số hạng đều không âm:

    p(n) ≥ a_kn^k

Chọn c₁ = a_k. Bất đẳng thức đúng với mọi n ≥ 1.

### 6.2. Cận trên

Với n ≥ 1 và mọi j ≤ k:

    n^j ≤ n^k

Do đó:

    p(n)
      ≤ (a_k + a_(k-1) + ... + a_0)n^k

Đặt:

    c₂ = a_k + a_(k-1) + ... + a_0

Vì a_k > 0 và các hệ số không âm, c₂ là hằng số dương.

### 6.3. Kết luận

Chọn c₁ = a_k, c₂ bằng tổng các hệ số và n₀ = 1. Khi đó:

    c₁n^k ≤ p(n) ≤ c₂n^k

với mọi n ≥ 1. Vậy:

    p(n) = Θ(n^k)

Nếu đa thức có hệ số âm, lập luận cận dưới bằng cách giữ lại số hạng đầu không còn tự động đúng. Ta có thể cần chọn n₀ đủ lớn để số hạng bậc cao nhất chi phối tổng các số hạng còn lại.

## 7. Ví dụ 3: Xử lý hệ số âm

Xét:

    f(n) = 5n³ - 4n² + 7n - 9

Ta muốn chứng minh f(n) = Θ(n³).

### 7.1. Cận trên

Với n ≥ 1:

    f(n) ≤ 5n³ + 7n

Vì n ≤ n³:

    f(n) ≤ 12n³

Vậy có thể chọn c₂ = 12 và n₀ ≥ 1 cho cận trên.

### 7.2. Cận dưới

Ta cần xử lý hai số hạng âm. Với n ≥ 4:

    4n² ≤ n³

Vì vậy:

    5n³ - 4n² + 7n - 9
      ≥ 5n³ - 4n² - 9
      ≥ 4n³ - 9

Với n ≥ 2, ta có n³ ≥ 8 nên 9 ≤ 2n³. Suy ra:

    4n³ - 9 ≥ 2n³

Chọn c₁ = 2 và n₀ = 4. Khi đó:

    2n³ ≤ f(n) ≤ 12n³

với mọi n ≥ 4.

Vậy:

    5n³ - 4n² + 7n - 9 = Θ(n³)

Ví dụ này cho thấy n₀ có thể lớn hơn 1 khi cần làm cho số hạng bậc cao nhất chi phối các số hạng còn lại.

## 8. Chứng minh các cận với logarit

Các hàm logarit thường xuất hiện trong tìm kiếm nhị phân, cây cân bằng và thuật toán chia để trị. Khi chứng minh trực tiếp, cần thống nhất cơ số và miền xác định.

Với hai cơ số a, b > 1:

    log_a(n) = log_b(n) / log_b(a)

Hệ số 1/log_b(a) là hằng số dương. Vì vậy, logarit với các cơ số cố định lớn hơn 1 có cùng bậc tiệm cận.

### 8.1. Chứng minh log₂(n) = O(n)

Với n ≥ 1, ta có:

    2^n ≥ n

Lấy log₂ hai vế:

    n ≥ log₂(n)

Chọn c = 1 và n₀ = 1. Do đó:

    log₂(n) = O(n)

Ở đây ta dùng bất đẳng thức quen thuộc 2^n ≥ n với n nguyên dương.

### 8.2. Chứng minh n = O(n log₂(n))

Với n ≥ 2:

    log₂(n) ≥ 1

Nhân hai vế với n không âm:

    n ≤ n log₂(n)

Chọn c = 1 và n₀ = 2. Do đó:

    n = O(n log₂(n))

### 8.3. Chứng minh n log₂(n) = O(n²)

Với n ≥ 1, ta có log₂(n) ≤ n. Nhân với n:

    n log₂(n) ≤ n²

Chọn c = 1 và n₀ = 1. Vậy:

    n log₂(n) = O(n²)

### 8.4. Chứng minh n log₂(n) không phải O(n)

Giả sử ngược lại rằng tồn tại c > 0 và n₀ sao cho:

    n log₂(n) ≤ c n

với mọi n ≥ n₀.

Vì n dương, chia hai vế cho n:

    log₂(n) ≤ c

Nhưng log₂(n) tăng không bị chặn. Chọn một số nguyên n lớn hơn cả n₀ và 2^c. Khi đó log₂(n) > c, mâu thuẫn.

Vậy:

    n log₂(n) không thuộc O(n)

Cách chứng minh phản chứng này hữu ích khi cần bác bỏ một cận trên được đề xuất.

## 9. Chứng minh cận cho tổng vòng lặp

Phân tích vòng lặp thường tạo ra tổng số thao tác. Ta có thể dùng các bất đẳng thức đơn giản để chứng minh cận trực tiếp.

### 9.1. Vòng lặp lồng nhau có tổng tuyến tính bên trong

Xét:

    count = 0
    for i = 1 to n:
        for j = 1 to i:
            count = count + 1

Số lần thực hiện thân trong là:

    T(n) = Σ(i = 1..n) i
         = n(n + 1)/2

Với n ≥ 1:

    n²/2 ≤ n(n + 1)/2 ≤ n²

Cận dưới vì n + 1 ≥ n. Cận trên vì n + 1 ≤ 2n khi n ≥ 1.

Chọn c₁ = 1/2, c₂ = 1 và n₀ = 1. Do đó:

    T(n) = Θ(n²)

Đây là một chứng minh trực tiếp có đủ hai phía.

### 9.2. Tổng có thêm chi phí hằng số mỗi lượt

Xét số thao tác:

    T(n) = Σ(i = 1..n) (2i + 3)

Ta có:

    T(n) = 2Σ(i = 1..n) i + 3n
         = n(n + 1) + 3n
         = n² + 4n

Với n ≥ 1:

    n² ≤ n² + 4n ≤ 5n²

Vậy T(n) = Θ(n²), với c₁ = 1, c₂ = 5 và n₀ = 1.

### 9.3. Vòng lặp giảm một nửa

Xét:

    i = n
    while i > 1:
        i = i // 2

Sau mỗi lượt, i giảm theo tỷ lệ một nửa. Số lượt là cỡ log₂(n). Để chứng minh cận trên, ta có thể dùng bất đẳng thức: sau k lượt, giá trị không vượt quá n/2^k theo phép chia lấy phần nguyên. Chọn k = ceil(log₂ n), khi đó n/2^k ≤ 1 nên vòng lặp đã dừng.

Vì vậy số lượt là O(log n). Để chứng minh Ω(log n) cho phiên bản này, ta có thể xét trường hợp n là lũy thừa của 2. Khi n = 2^m, mỗi lượt chia đôi đúng một lần và cần m lượt để đạt 1. Vì m = log₂(n), số lượt là Θ(log n) trên các kích thước đó; nếu muốn một cận dưới cho mọi n đủ lớn, dùng số lượt chính xác floor(log₂ n) hoặc ceil(log₂ n) tùy quy tắc cập nhật và điều kiện dừng.

Ví dụ này cho thấy cần kiểm tra chính xác cách làm tròn và điều kiện dừng trước khi nêu công thức số lượt.

## 10. Chọn hằng số và ngưỡng một cách có hệ thống

Không có một cách chọn c và n₀ duy nhất. Mục tiêu là chọn những giá trị dễ chứng minh.

### 10.1. Ưu tiên bất đẳng thức đơn giản

Với n ≥ 1 và 0 ≤ j ≤ k:

    n^j ≤ n^k

Với n ≥ 2:

    log₂(n) ≥ 1

Với n ≥ 1:

    1 ≤ n

Các bất đẳng thức này giúp thay thế số hạng bậc thấp bằng số hạng bậc cao hơn.

### 10.2. Chọn ngưỡng để xử lý số hạng âm

Nếu biểu thức có số hạng âm, hãy tìm n₀ sao cho số hạng bậc cao nhất lớn hơn tổng độ lớn của các số hạng âm.

Ví dụ, với:

    f(n) = n² - 10n

Muốn chứng minh f(n) ≥ (1/2)n², ta cần:

    n² - 10n ≥ (1/2)n²

Tương đương:

    (1/2)n² ≥ 10n

Với n dương, điều này đúng khi n ≥ 20. Chọn c = 1/2 và n₀ = 20.

Do đó:

    n² - 10n = Ω(n²)

### 10.3. Không cần tối ưu hằng số

Nếu một chứng minh cho c = 10 và n₀ = 1, không cần tiếp tục tìm c = 3,5 hoặc ngưỡng nhỏ nhất. Định nghĩa chỉ yêu cầu tồn tại một cặp hằng số hợp lệ.

Tuy nhiên, hằng số quá nhỏ hoặc ngưỡng không được chứng minh sẽ làm lập luận sai. Hãy ưu tiên giá trị dễ kiểm tra và ghi rõ lý do.

### 10.4. Ngưỡng phải độc lập với n

Không được chọn c = n hoặc n₀ = n để làm bất đẳng thức đúng cho từng trường hợp. c và n₀ phải là hằng số cố định, được chọn một lần cho toàn bộ các n đủ lớn.

Ví dụ, nói f(n) ≤ n·g(n) không chứng minh f(n) = O(g(n)), vì hệ số n không phải hằng số.

## 11. Các quy tắc suy ra từ định nghĩa

Nhiều quy tắc thường dùng có thể được chứng minh trực tiếp bằng cách kết hợp các hằng số.

### 11.1. Bỏ hệ số hằng số

Nếu f(n) = O(g(n)) và a > 0 là hằng số, thì:

    a·f(n) = O(g(n))

Vì f(n) ≤ c·g(n), nhân hai vế với a:

    a·f(n) ≤ (a·c)g(n)

Chọn hằng số mới c' = a·c và giữ nguyên n₀.

Tương tự, nhân g(n) với một hằng số dương không làm thay đổi lớp Θ.

### 11.2. Cộng hai cận trên

Nếu:

    f(n) ≤ c₁g(n)
    h(n) ≤ c₂g(n)

với n đủ lớn, thì:

    f(n) + h(n) ≤ (c₁ + c₂)g(n)

Chọn ngưỡng chung bằng giá trị lớn hơn của hai ngưỡng ban đầu. Do đó:

    f(n) + h(n) = O(g(n))

Đây là lý do ta thường giữ số hạng tăng nhanh nhất khi cộng một số hữu hạn hàm không âm.

### 11.3. Quan hệ bắc cầu

Nếu f(n) = O(g(n)) và g(n) = O(h(n)), thì tồn tại c₁, c₂ và các ngưỡng tương ứng sao cho:

    f(n) ≤ c₁g(n)
    g(n) ≤ c₂h(n)

Với n lớn hơn cả hai ngưỡng:

    f(n) ≤ c₁c₂h(n)

Vì c₁c₂ là hằng số dương, suy ra:

    f(n) = O(h(n))

Lập luận tương tự áp dụng cho Ω và Θ khi kết hợp các cận thích hợp.

### 11.4. Tích các cận

Nếu f(n) = O(g(n)) và h(n) = O(k(n)), với các hàm không âm từ một ngưỡng trở đi, thì:

    f(n)h(n) = O(g(n)k(n))

Thật vậy, nhân hai bất đẳng thức cận trên:

    f(n)h(n) ≤ c₁c₂g(n)k(n)

với n đủ lớn. Hằng số mới là c₁c₂.

Các quy tắc này giúp rút ngắn chứng minh, nhưng mỗi quy tắc đều dựa trên giả định về dấu và ngưỡng. Nếu hàm có thể âm, không thể nhân bất đẳng thức mà không kiểm tra hướng bất đẳng thức.

## 12. Phản chứng và cách bác bỏ một cận sai

Để bác bỏ mệnh đề f(n) = O(g(n)), cần chứng minh không tồn tại c > 0 và n₀ thỏa định nghĩa. Một cách thường dùng là giả sử có c và n₀ rồi chọn một n đủ lớn làm bất đẳng thức thất bại.

Ví dụ, chứng minh n² không thuộc O(n):

Giả sử tồn tại c > 0 và n₀ sao cho:

    n² ≤ cn

với mọi n ≥ n₀.

Với n dương, chia cho n:

    n ≤ c

Chọn n là số nguyên lớn hơn cả c và n₀. Khi đó n > c, mâu thuẫn. Vậy n² không thuộc O(n).

Tương tự, để bác bỏ f(n) = Ω(g(n)), ta có thể giả sử tồn tại c > 0 và n₀ sao cho f(n) ≥ c·g(n), rồi tìm một dãy đầu vào đủ lớn mà tỷ số f(n)/g(n) tiến về 0.

### 12.1. Dùng tỷ số như công cụ gợi ý

Xét tỷ số:

    f(n) / g(n)

Nếu tỷ số bị chặn trên bởi một hằng số dương từ một ngưỡng trở đi, đó là dấu hiệu để chứng minh f(n) = O(g(n)). Nếu tỷ số bị chặn dưới bởi một hằng số dương, đó là dấu hiệu cho Ω. Nếu tỷ số tiến đến một hằng số dương hữu hạn, thường có thể suy ra Θ.

Tuy nhiên, tỷ số chỉ là công cụ hỗ trợ. Khi đề bài yêu cầu chứng minh trực tiếp từ định nghĩa, hãy chuyển nhận xét về tỷ số thành bất đẳng thức với hằng số và ngưỡng cụ thể.

Ví dụ:

    lim(n→∞) (3n² + 5n + 2)/n² = 3

Giới hạn bằng 3 gợi ý hàm có cùng bậc với n². Chứng minh trực tiếp vẫn có thể dùng c₁ = 3, c₂ = 10 và n₀ = 1 như các ví dụ trước.

## 13. Những lỗi thường gặp khi chứng minh

**Không nêu hằng số.** Viết “các số hạng bậc thấp không đáng kể” chỉ là trực giác. Cần chỉ ra c cụ thể hoặc giải thích cách chọn c.

**Không nêu ngưỡng.** Một bất đẳng thức có thể chỉ đúng khi n đủ lớn. Hãy ghi n₀ và chứng minh mọi n ≥ n₀ đều thỏa.

**Chọn hằng số phụ thuộc n.** c = n không phải hằng số trong định nghĩa. Hệ số phải cố định khi n thay đổi.

**Chứng minh một phía rồi kết luận Θ.** O chỉ cho cận trên, Ω chỉ cho cận dưới. Muốn kết luận Θ cần cả hai.

**Dùng một vài giá trị thử.** Bất đẳng thức đúng tại n = 10, 100 hoặc 1000 không chứng minh nó đúng với mọi n đủ lớn.

**Bỏ qua điều kiện không âm.** Nhân hoặc chia bất đẳng thức với một biểu thức âm có thể đảo chiều. Hãy xác định dấu trước khi biến đổi.

**Nhầm cận chặt với cận trên.** Nếu f(n) = Θ(n²), thì cũng đúng là f(n) = O(n³). O(n³) không sai, nhưng yếu hơn cận chặt Θ(n²).

**Dùng quy tắc giới hạn mà không kiểm tra điều kiện.** Tỷ số có thể không xác định, dao động hoặc có giới hạn vô hạn. Khi đó cần lập luận khác.

## 14. Quy trình viết một chứng minh hoàn chỉnh

Khi được yêu cầu chứng minh một cận tiệm cận, hãy đi theo thứ tự:

1. **Xác định ký hiệu cần chứng minh.** Đó là O, Ω hay Θ?
2. **Viết đúng định nghĩa.** Ghi bất đẳng thức, hằng số dương và ngưỡng.
3. **Xác định miền n.** Thường là số nguyên dương; ghi rõ nếu có điều kiện khác.
4. **Phân tích biểu thức.** Tìm số hạng chi phối hoặc bất đẳng thức đơn giản có thể dùng.
5. **Chọn n₀.** Đặt ngưỡng để các bất đẳng thức phụ đúng, đặc biệt khi có logarit hoặc số hạng âm.
6. **Chọn hằng số.** Chọn giá trị dễ chứng minh, không cần tối ưu.
7. **Chứng minh cho n tùy ý đủ lớn.** Bắt đầu bằng “Với mọi n ≥ n₀...” và biến đổi từng bước.
8. **Kết luận theo định nghĩa.** Nêu rõ hằng số và ngưỡng đã chọn.
9. **Nếu cần Θ, chứng minh cả hai phía.** Không suy ra cận dưới chỉ từ cận trên.

Một chứng minh tốt cho phép người đọc kiểm tra từng bước mà không cần đoán ý người viết.

## 15. Bài tập tự kiểm tra

### Bài 1: Cận trên của đa thức

Chứng minh:

    7n² + 4n + 9 = O(n²)

**Đáp án tham khảo:** Với n ≥ 1, n ≤ n² và 1 ≤ n². Do đó:

    7n² + 4n + 9 ≤ 7n² + 4n² + 9n² = 20n²

Chọn c = 20 và n₀ = 1.

### Bài 2: Cận dưới của đa thức

Chứng minh:

    7n² + 4n + 9 = Ω(n²)

**Đáp án tham khảo:** Với n ≥ 1, các số hạng 4n và 9 không âm, nên:

    7n² + 4n + 9 ≥ 7n²

Chọn c = 7 và n₀ = 1.

### Bài 3: Kết luận Θ

Dùng hai bài trên để chứng minh:

    7n² + 4n + 9 = Θ(n²)

**Đáp án tham khảo:** Cận dưới dùng c₁ = 7; cận trên dùng c₂ = 20; chọn n₀ = 1. Cả hai bất đẳng thức cùng đúng với mọi n ≥ 1.

### Bài 4: Bác bỏ cận trên

Chứng minh n³ không thuộc O(n²).

**Đáp án tham khảo:** Giả sử n³ ≤ cn² với mọi n ≥ n₀. Chia cho n² dương, ta được n ≤ c. Chọn n nguyên lớn hơn c và n₀ thì mâu thuẫn.

### Bài 5: Chứng minh quan hệ với logarit

Chứng minh n = O(n log₂ n) trên miền n ≥ 2.

**Đáp án tham khảo:** Với n ≥ 2, log₂ n ≥ 1. Nhân với n dương, ta được n ≤ n log₂ n. Chọn c = 1 và n₀ = 2.

### Bài 6: Tổng số lượt của vòng lặp

Một thuật toán có T(n) = 4n² + 6n + 1 phép toán. Chứng minh T(n) = Θ(n²).

**Đáp án tham khảo:** Với n ≥ 1, n ≤ n² và 1 ≤ n²:

    T(n) ≤ 4n² + 6n² + n² = 11n²

Mặt khác T(n) ≥ 4n². Chọn c₁ = 4, c₂ = 11 và n₀ = 1.

### Bài 7: Chọn ngưỡng cho hệ số âm

Tìm c và n₀ để chứng minh:

    n² - 12n + 5 = Ω(n²)

**Đáp án tham khảo:** Với n ≥ 24, 12n ≤ n²/2. Do đó:

    n² - 12n + 5 ≥ n²/2

Có thể chọn c = 1/2 và n₀ = 24.

## 16. Kết nối với phân tích thuật toán

Khi phân tích một thuật toán, ta thường đếm số thao tác để có một hàm T(n), rồi chứng minh hàm đó thuộc một lớp tiệm cận. Việc đếm thao tác và việc chứng minh cận là hai công việc riêng:

- Mô hình thuật toán cho biết T(n) được tạo thành từ những thao tác nào.
- Phân tích toán học biến số thao tác thành tổng hoặc biểu thức.
- Chứng minh trực tiếp xác nhận biểu thức bị chặn bởi một hàm tiệm cận với các hằng số phù hợp.

Ví dụ, nếu một thuật toán có hai vòng lặp lồng nhau và số lượt tổng cộng là n(n + 1)/2, ta không chỉ nói “có hai vòng nên là O(n²)”. Ta có thể viết công thức, rồi chứng minh:

    n²/2 ≤ n(n + 1)/2 ≤ n²

với mọi n ≥ 1. Từ đó kết luận Θ(n²).

Cũng cần nhớ rằng cận tiệm cận không phải thời gian thực tế theo giây. Hai thuật toán có cùng Θ(n log n) vẫn có thể khác nhau về hằng số, truy cập bộ nhớ, I/O và chi phí giao tiếp. Chứng minh tiệm cận xác định xu hướng tăng trưởng; đo thực nghiệm và mô hình tài nguyên bổ sung thông tin để lựa chọn giải pháp trong môi trường cụ thể.

## 17. Ghi nhớ

Chứng minh trực tiếp từ định nghĩa tiệm cận là tìm hằng số và ngưỡng để thiết lập bất đẳng thức cho mọi kích thước đủ lớn. O lớn cần cận trên, Ω lớn cần cận dưới, còn Θ lớn cần cả hai. Hằng số và ngưỡng phải cố định, không phụ thuộc vào n.

Khi làm bài, hãy bắt đầu bằng định nghĩa, chọn ngưỡng để xử lý các số hạng bậc thấp hoặc hệ số âm, rồi dùng các bất đẳng thức đơn giản để chặn biểu thức. Nếu cần bác bỏ một cận, có thể giả sử tồn tại hằng số rồi chọn n đủ lớn để tạo mâu thuẫn. Cuối cùng, liên hệ hàm đã chứng minh với số phép toán thực sự của thuật toán để kết luận độ phức tạp có căn cứ.
