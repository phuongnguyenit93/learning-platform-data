# Tổng có trọng số như i·2ⁱ hoặc i/2ⁱ

Trong phân tích thuật toán, chi phí của mỗi nhóm thao tác thường thay đổi theo chỉ số. Một mức trong cây đệ quy có thể có 2ⁱ nút, mỗi nút cần i phép toán; tổng chi phí của mức đó là i·2ⁱ. Trong một mô hình xác suất, sự kiện ở mức i có thể có xác suất 1/2ⁱ và chi phí nếu xảy ra là i; đóng góp kỳ vọng của mức đó là i/2ⁱ. Hai biểu thức trông gần giống nhau nhưng có hành vi hoàn toàn khác: tổng i·2ⁱ tăng rất nhanh, còn tổng i/2ⁱ tiến đến một hằng số.

Trong module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, ta dùng ký pháp tiệm cận, hệ thức truy hồi, phân tích khấu hao và xác suất để đánh giá thời gian, bộ nhớ và các tài nguyên của thuật toán. Tổng có trọng số là công cụ nối các chi phí ở từng bước, từng mức hoặc từng trường hợp thành tổng chi phí toàn cục. Hiểu cách tính và ước lượng những tổng này giúp ta phân tích cây đệ quy, thuật toán giảm kích thước, thời gian kỳ vọng và các chuỗi thao tác.

Sau bài học này, bạn có thể:

- Nhận diện tổng có trọng số và giải thích ý nghĩa của hệ số i trong mỗi số hạng.
- Tính tổng hữu hạn dạng tổng i·rⁱ và xử lý riêng các trường hợp r = 1, r > 1 và 0 < r < 1.
- Suy ra công thức cụ thể cho tổng i·2ⁱ và i/2ⁱ.
- Phân biệt tổng hữu hạn với chuỗi vô hạn hội tụ.
- Dùng tổng có trọng số để phân tích chi phí theo mức của cây đệ quy và thời gian kỳ vọng.
- Ước lượng bậc tiệm cận bằng số hạng cuối, chuỗi hình học hoặc công thức tổng.
- Tránh nhầm lẫn giữa tổng chi phí, chi phí lớn nhất ở một mức và giá trị kỳ vọng.

## 1. Tổng có trọng số trong phân tích thuật toán

Một tổng có trọng số thường có dạng:

    S = Σ (trọng số của mức i) × (chi phí tại mức i)

Chỉ số i có thể biểu diễn số thứ tự vòng lặp, độ sâu đệ quy, số lần thử, số bước giảm kích thước hoặc một trạng thái xác suất. Trọng số cho biết có bao nhiêu thao tác thuộc mức đó, mức đó xuất hiện với xác suất bao nhiêu hoặc mỗi thao tác đóng góp bao nhiêu chi phí.

Ví dụ, nếu ở mức i có 2ⁱ nút và mỗi nút cần i phép toán, tổng chi phí mức i là:

    C_i = i · 2ⁱ

Nếu có n + 1 mức từ 0 đến n, tổng chi phí là:

    C(n) = Σ(i = 0..n) i · 2ⁱ

Ngược lại, nếu mức i có xác suất xuất hiện 1/2ⁱ và khi xuất hiện chi phí là i, đóng góp vào thời gian kỳ vọng là:

    E_i = i · (1/2ⁱ)

Tổng kỳ vọng qua các mức là:

    E = Σ(i = 1..∞) i / 2ⁱ

Ta sẽ thấy tổng thứ nhất có bậc Θ(n·2ⁿ), trong khi tổng thứ hai bằng 2. Việc số hạng có chứa cùng chỉ số i không có nghĩa hai tổng có cùng xu hướng; hệ số mũ ở tử hay mẫu quyết định sự tăng trưởng.

### 1.1. Xác định đúng ý nghĩa của chỉ số

Trước khi tính tổng, hãy xác định:

- i bắt đầu từ 0 hay 1.
- Mức cuối là n hay n - 1.
- Số hạng i = 0 có đóng góp bằng 0 hay có một chi phí khởi tạo riêng.
- Mỗi số hạng biểu diễn số thao tác, chi phí của một nhóm, xác suất hay tích của xác suất với chi phí.
- Tổng là hữu hạn theo kích thước đầu vào hay vô hạn trong mô hình lý thuyết.

Sai khác ở cận tổng có thể làm công thức chính xác thay đổi. Với phân tích tiệm cận, việc thêm hoặc bỏ một số hạng biên thường không đổi bậc nếu các số hạng còn lại cùng quy mô; tuy nhiên, không nên bỏ qua cận tổng khi cần công thức cụ thể hoặc khi số hạng đầu/cuối có ý nghĩa riêng.

### 1.2. Tổng hình học làm nền tảng

Các tổng có trọng số thường được suy ra từ tổng hình học:

    G_n(r) = 1 + r + r² + ... + rⁿ

Với r khác 1:

    G_n(r) = (1 - r⁽ⁿ⁺¹⁾) / (1 - r)

Nếu r = 1 thì:

    G_n(1) = n + 1

Ba trường hợp cần nhớ:

- Nếu r > 1, các số hạng tăng theo cấp số nhân và tổng có cùng bậc với số hạng cuối.
- Nếu r = 1, mọi số hạng bằng nhau nên tổng là n + 1.
- Nếu 0 < r < 1, các số hạng giảm theo cấp số nhân và tổng hữu hạn bị chặn bởi tổng vô hạn rút gọn.

Tổng có trọng số i·rⁱ xuất hiện khi mỗi số hạng hình học được nhân thêm với chỉ số i. Ta có thể suy ra công thức từ G_n(r).

## 2. Suy ra công thức tổng i·rⁱ

Đặt:

    W_n(r) = Σ(i = 0..n) i · rⁱ

Một cách suy ra là lấy đạo hàm của tổng hình học hữu hạn rồi nhân với r. Vì:

    G_n(r) = Σ(i = 0..n) rⁱ

nên:

    G'_n(r) = Σ(i = 1..n) i · r⁽ⁱ⁻¹⁾

Nhân hai vế với r:

    r · G'_n(r) = Σ(i = 0..n) i · rⁱ = W_n(r)

Số hạng i = 0 bằng 0 nên việc bắt đầu tổng từ 0 không làm thay đổi kết quả.

Với r khác 1, dùng công thức tổng hình học:

    G_n(r) = (1 - r⁽ⁿ⁺¹⁾) / (1 - r)

Lấy đạo hàm và rút gọn, ta được:

    W_n(r) = [r - (n + 1)r⁽ⁿ⁺¹⁾ + n r⁽ⁿ⁺²⁾] / (1 - r)²

Công thức này dùng cho tổng từ i = 0 đến n. Nó cũng là tổng từ i = 1 đến n vì số hạng i = 0 bằng 0.

### 2.1. Trường hợp r = 1

Không thể thay r = 1 trực tiếp vào công thức trên vì mẫu số bằng 0. Ta tính riêng:

    W_n(1) = Σ(i = 0..n) i
           = 0 + 1 + 2 + ... + n
           = n(n + 1) / 2

Do đó:

    W_n(1) = Θ(n²)

Đây là tổng các chỉ số liên tiếp, thường xuất hiện khi vòng lặp thứ i thực hiện i thao tác.

### 2.2. Trường hợp r = 2: tổng i·2ⁱ

Thay r = 2 vào công thức tổng quát:

    W_n(2) = [2 - (n + 1)2⁽ⁿ⁺¹⁾ + n2⁽ⁿ⁺²⁾] / (1 - 2)²

Vì mẫu số bằng 1 và n2⁽ⁿ⁺²⁾ = 2n2⁽ⁿ⁺¹⁾, ta rút gọn:

    W_n(2) = 2 + (n - 1)2⁽ⁿ⁺¹⁾

Vậy:

    Σ(i = 1..n) i·2ⁱ = 2 + (n - 1)2⁽ⁿ⁺¹⁾

Kiểm tra với vài giá trị nhỏ:

| n | Tổng trực tiếp | Công thức |
|---:|---:|---:|
| 1 | 2 | 2 |
| 2 | 2 + 8 = 10 | 10 |
| 3 | 2 + 8 + 24 = 34 | 34 |
| 4 | 2 + 8 + 24 + 64 = 98 | 98 |

### 2.3. Bậc tiệm cận của tổng i·2ⁱ

Từ công thức:

    W_n(2) = 2 + (n - 1)2⁽ⁿ⁺¹⁾

Với n đủ lớn, số hạng chi phối là (n - 1)2⁽ⁿ⁺¹⁾. Vì n - 1 có cùng bậc với n và 2⁽ⁿ⁺¹⁾ = 2·2ⁿ, ta có:

    W_n(2) = Θ(n·2ⁿ)

Có thể hiểu kết quả mà không cần công thức chính xác:

- **Cận dưới:** tổng chứa số hạng cuối n·2ⁿ, nên W_n(2) ≥ n·2ⁿ.
- **Cận trên:** với mọi i ≤ n, i ≤ n. Do đó:

      W_n(2) ≤ n Σ(i = 0..n) 2ⁱ
              < n · 2⁽ⁿ⁺¹⁾

Hai cận chỉ khác nhau bởi một hằng số, nên tổng là Θ(n·2ⁿ).

Điều này minh họa một nguyên tắc: khi các số hạng tăng theo cấp số nhân, tổng thường có cùng bậc với số hạng cuối. Hệ số i làm tổng lớn hơn tổng hình học đơn thuần một thừa số cỡ n.

## 3. Tổng i/2ⁱ và chuỗi hình học có trọng số

Xét tổng hữu hạn:

    H_n = Σ(i = 1..n) i / 2ⁱ

Đây là trường hợp r = 1/2 của công thức W_n(r). Thay r = 1/2:

    W_n(1/2)
      = [1/2 - (n + 1)/2⁽ⁿ⁺¹⁾ + n/2⁽ⁿ⁺²⁾] / (1/2)²

Rút gọn:

    H_n = 2 - (n + 2)/2ⁿ

Vì vậy:

    Σ(i = 1..n) i/2ⁱ = 2 - (n + 2)/2ⁿ

Kiểm tra với n nhỏ:

| n | Tổng trực tiếp | Công thức |
|---:|---:|---:|
| 1 | 1/2 | 1/2 |
| 2 | 1/2 + 2/4 = 1 | 1 |
| 3 | 1 + 3/8 = 1,375 | 1,375 |
| 4 | 1,375 + 4/16 = 1,625 | 1,625 |

### 3.1. Tổng vô hạn bằng 2

Vì 0 < 1/2 < 1, các số hạng của chuỗi giảm theo cấp số nhân. Ta có:

    H_n = 2 - (n + 2)/2ⁿ

Khi n tiến đến vô hạn, (n + 2)/2ⁿ tiến về 0. Do đó:

    Σ(i = 1..∞) i/2ⁱ = 2

Chuỗi này hội tụ: tổng các số hạng dù có vô hạn phần tử vẫn tiến đến một giá trị hữu hạn.

Có thể suy ra kết quả bằng cách dùng tổng hình học vô hạn. Với 0 < r < 1:

    1 + r + r² + ... = 1/(1 - r)

Lấy đạo hàm theo r rồi nhân với r:

    r + 2r² + 3r³ + ... = r/(1 - r)²

Thay r = 1/2:

    (1/2) / (1/2)² = 2

### 3.2. Phần đuôi còn lại

Từ công thức tổng hữu hạn và tổng vô hạn:

    H_n = 2 - (n + 2)/2ⁿ

nên phần đuôi từ n + 1 trở đi là:

    Σ(i = n+1..∞) i/2ⁱ = (n + 2)/2ⁿ

Phần đuôi giảm nhanh về 0. Đây là thông tin hữu ích khi muốn biết sai số nếu chỉ giữ lại n số hạng đầu của một chuỗi kỳ vọng hoặc một mô hình chi phí.

Ví dụ, với n = 10:

    H_10 = 2 - 12/1024
         = 2 - 0,01171875
         = 1,98828125

Chỉ 10 số hạng đầu đã cho tổng khá gần 2.

### 3.3. Vì sao tổng i/2ⁱ bị chặn?

Số hạng i/2ⁱ giảm theo cấp số nhân sau một vài bước. Có thể so sánh:

    i/2ⁱ ≤ 2/2⁽ⁱ/2⁾

với i đủ lớn, hoặc dùng trực tiếp công thức tổng hữu hạn. Cách đơn giản nhất là nhận thấy:

    H_n = 2 - (n + 2)/2ⁿ < 2

và H_n không âm. Vì vậy, mọi tổng riêng đều bị chặn trên bởi 2 và tăng dần khi thêm số hạng dương. Tổng vô hạn hội tụ.

Không phải cứ số hạng tiến về 0 thì chuỗi sẽ hội tụ. Ví dụ, chuỗi điều hòa 1 + 1/2 + 1/3 + ... có số hạng tiến về 0 nhưng tổng vẫn phân kỳ. Ở đây, yếu tố quyết định là tốc độ giảm theo cấp số nhân đủ nhanh.

## 4. So sánh ba dạng tổng có trọng số

Ba trường hợp thường gặp:

| Tổng | Công thức hoặc bậc | Hành vi |
|---|---|---|
| Σ(i = 1..n) i | n(n + 1)/2 = Θ(n²) | Tăng đa thức |
| Σ(i = 1..n) i·2ⁱ | 2 + (n - 1)2⁽ⁿ⁺¹⁾ = Θ(n·2ⁿ) | Tăng theo hàm mũ, có thêm hệ số n |
| Σ(i = 1..n) i/2ⁱ | 2 - (n + 2)/2ⁿ = Θ(1) | Tăng đến giới hạn 2 |

Hệ số i làm tăng trọng số theo chỉ số, còn cơ số quyết định xu hướng của các số hạng:

- Với cơ số lớn hơn 1, số hạng tăng theo hàm mũ và số hạng cuối chi phối tổng.
- Với cơ số bằng 1, tổng trở thành tổng các chỉ số và có bậc bậc hai.
- Với cơ số nằm giữa 0 và 1, số hạng giảm đủ nhanh để tổng vô hạn hội tụ.

### 4.1. Tổng i·rⁱ với r > 1

Với r là hằng số lớn hơn 1:

    Σ(i = 1..n) i·rⁱ = Θ(n·rⁿ)

Lý do:

- Số hạng cuối là n·rⁿ, tạo cận dưới.
- Mỗi chỉ số i không vượt quá n, nên tổng không vượt quá n lần tổng hình học.
- Tổng hình học từ 0 đến n có bậc Θ(rⁿ) khi r cố định lớn hơn 1.

Vì vậy, tổng có bậc Θ(n·rⁿ).

### 4.2. Tổng i·rⁱ với 0 < r < 1

Với r cố định trong khoảng 0 đến 1:

    Σ(i = 1..∞) i·rⁱ = r/(1-r)²

Tổng hữu hạn bị chặn trên bởi hằng số đó. Khi n tăng, tổng hữu hạn tiến đến giới hạn dương, nên:

    Σ(i = 1..n) i·rⁱ = Θ(1)

Đây là kết luận tiệm cận theo n. Nó không có nghĩa mọi số hạng đều là hằng số; từng số hạng tiến về 0 nhưng tổng tích lũy tiến đến một hằng số.

### 4.3. Nếu trọng số là i² hoặc một đa thức khác

Trong một số bài toán, chi phí mỗi mức là i² thay vì i. Khi đó ta gặp:

    Σ(i = 1..n) i²·rⁱ

Nếu r > 1 cố định, số hạng cuối vẫn chi phối và tổng có bậc Θ(n²·rⁿ). Nếu 0 < r < 1, chuỗi vô hạn vẫn hội tụ vì hệ số đa thức tăng chậm hơn tốc độ giảm theo cấp số nhân.

Nguyên tắc tổng quát: nhân một số hạng hình học với một đa thức theo i làm thay đổi hệ số đa thức, nhưng cơ số mũ vẫn quyết định xu hướng hội tụ hay tăng trưởng.

## 5. Ứng dụng 1: Tổng chi phí theo mức của cây đệ quy

Một cây đệ quy có thể có nhiều nút ở các mức khác nhau. Tổng chi phí không chỉ phụ thuộc độ sâu mà còn phụ thuộc số nút và chi phí xử lý mỗi nút.

Giả sử ở mức i:

- Có 2ⁱ nút.
- Mỗi nút cần i phép toán để xử lý.
- Cây có các mức từ 1 đến n.

Chi phí mức i:

    C_i = i·2ⁱ

Tổng chi phí:

    C(n) = Σ(i = 1..n) i·2ⁱ
         = Θ(n·2ⁿ)

Nếu chỉ đếm số nút, ta có tổng 2 + 4 + ... + 2ⁿ = Θ(2ⁿ). Vì mỗi nút ở mức i còn tốn i thao tác, tổng chi phí lớn hơn một thừa số n.

### 5.1. Khi mỗi mức chỉ tốn i thao tác tổng cộng

Giả sử mức i có tổng chi phí i, không phải mỗi nút có chi phí i. Khi đó:

    C(n) = Σ(i = 1..n) i
         = n(n + 1)/2
         = Θ(n²)

Hai cách mô tả dễ bị nhầm:

- Có 2ⁱ nút, mỗi nút tốn i: tổng mức là i·2ⁱ.
- Toàn bộ mức i tốn i: tổng mức là i.

Phải xác định chi phí là trên mỗi nút hay trên toàn bộ mức trước khi lập tổng.

### 5.2. Khi chi phí mỗi mức giảm theo độ sâu

Giả sử tổng chi phí ở mức i là i/2ⁱ. Tổng qua n mức:

    C(n) = Σ(i = 1..n) i/2ⁱ < 2

Do đó C(n) = O(1) trong mô hình trừu tượng này. Nếu còn một chi phí khởi tạo hoặc kết thúc cố định, tổng vẫn là Θ(1).

Kết quả này thường xuất hiện trong phân tích một chuỗi các mức mà xác suất hoặc tỷ lệ công việc giảm theo cấp số nhân.

## 6. Ứng dụng 2: Thời gian kỳ vọng

Trong phân tích xác suất, nếu sự kiện i xảy ra với xác suất p_i và chi phí khi sự kiện đó xảy ra là c_i, đóng góp vào kỳ vọng là:

    p_i · c_i

Tổng thời gian kỳ vọng:

    E[C] = Σ p_i · c_i

Tổng có trọng số là cách tính kỳ vọng rời rạc. Các xác suất phải không âm và tổng xác suất trên toàn bộ các trường hợp phải bằng 1.

### 6.1. Ví dụ phân phối hình học

Giả sử một quá trình thử độc lập với xác suất thành công 1/2 ở mỗi lần. Gọi X là số lần thử cho đến lần thành công đầu tiên. Khi đó:

    P(X = i) = (1/2)ⁱ, với i = 1, 2, 3, ...

Ta kiểm tra tổng xác suất:

    Σ(i = 1..∞) (1/2)ⁱ = 1

Kỳ vọng số lần thử:

    E[X] = Σ(i = 1..∞) i · P(X = i)
         = Σ(i = 1..∞) i/2ⁱ
         = 2

Vì vậy, dù quá trình có thể cần số lần thử lớn trong một số lần chạy riêng lẻ, số lần thử trung bình là 2.

### 6.2. Kỳ vọng của chi phí thay đổi theo số lần thử

Giả sử chi phí khi dừng ở lần thử thứ i là i đơn vị. Với phân phối trên:

    E[C] = Σ(i = 1..∞) i · (1/2)ⁱ = 2

Nếu chi phí là i², ta cần tổng:

    Σ(i = 1..∞) i²/2ⁱ

Tổng này cũng hội tụ vì hệ số 1/2ⁱ giảm theo cấp số nhân nhanh hơn đa thức i² tăng. Kết quả cụ thể là 6. Không nhất thiết phải nhớ mọi công thức; điều quan trọng là nhận ra tổng kỳ vọng hữu hạn và biết cách suy ra hoặc chặn nó.

### 6.3. Không được tự ý bỏ xác suất

Một tổng như Σ i/2ⁱ chỉ là kỳ vọng nếu 1/2ⁱ thực sự là xác suất của trường hợp i và phân phối đã được chuẩn hóa. Nếu các trọng số không cộng thành 1, tổng đó có thể là tổng chi phí có trọng số, nhưng chưa chắc là kỳ vọng.

Khi phân tích thuật toán ngẫu nhiên, cần nêu rõ mô hình ngẫu nhiên: đầu vào được lấy theo phân phối nào, thuật toán có dùng lựa chọn ngẫu nhiên nào và xác suất của từng trường hợp được tính ra sao.

## 7. Ứng dụng 3: Chi phí khi kích thước giảm theo cấp số nhân

Một thuật toán có thể xử lý một bài toán kích thước n, rồi tiếp tục xử lý phần còn lại có kích thước giảm một nửa:

    n, n/2, n/4, n/8, ...

Nếu chi phí tại mức i tỷ lệ với kích thước còn lại, tổng chi phí có dạng:

    n + n/2 + n/4 + ... < 2n

Do đó tổng là O(n).

Nếu chi phí tại mức i tỷ lệ với i nhân với phần kích thước giảm, ta có thể gặp một tổng dạng:

    Σ(i = 1..k) i · n/2ⁱ

Vì tổng vô hạn Σ i/2ⁱ bằng 2, ta có:

    Σ(i = 1..k) i · n/2ⁱ ≤ 2n

Vậy tổng chi phí là O(n).

Đây là một ví dụ khác của tổng có trọng số: số hạng i thể hiện chi phí tăng theo số mức, còn n/2ⁱ thể hiện lượng dữ liệu còn lại giảm theo cấp số nhân.

Cần phân biệt biểu thức này với Σ i/2ⁱ. Ở đây có thêm hệ số n, nên tổng có bậc Θ(n), không phải Θ(1).

## 8. Kỹ thuật ước lượng tổng mà không cần công thức chính xác

Trong phân tích tiệm cận, ta thường chỉ cần bậc tăng trưởng. Có một số kỹ thuật hữu ích.

### 8.1. Chặn bằng số hạng cuối

Nếu các số hạng dương tăng theo cấp số nhân, tổng thường không lớn hơn một hằng số nhân với số hạng cuối.

Ví dụ:

    S_n = Σ(i = 1..n) i·2ⁱ

Ta có:

    n·2ⁿ ≤ S_n ≤ n(2⁽ⁿ⁺¹⁾ - 1)

Suy ra:

    S_n = Θ(n·2ⁿ)

Kỹ thuật này nhanh hơn việc triển khai công thức chính xác khi chỉ cần bậc tiệm cận.

### 8.2. So sánh với tổng hình học

Với 0 < r < 1:

    Σ(i = 1..n) i·rⁱ ≤ Σ(i = 1..∞) i·rⁱ
                       = r/(1-r)²

Vế phải là hằng số khi r cố định. Do đó tổng hữu hạn là O(1). Nếu r dương cố định và có ít nhất số hạng đầu dương, tổng cũng có cận dưới dương, nên là Θ(1).

### 8.3. Chia miền tổng thành các đoạn

Đôi khi số hạng không tăng hoặc giảm đều trên toàn miền. Ta có thể chia tổng thành các đoạn:

    S = Σ(i = 1..m) a_i + Σ(i = m+1..n) a_i

Rồi dùng cận phù hợp cho mỗi đoạn. Cách này hữu ích với các tổng có số hạng đạt cực đại ở giữa, hoặc khi chi phí thay đổi theo hai chế độ.

### 8.4. So sánh tỷ số hai số hạng liên tiếp

Với a_i dương, xét:

    a_(i+1) / a_i

Nếu tỷ số lớn hơn một hằng số lớn hơn 1 từ một điểm trở đi, số hạng tăng theo cấp số nhân và tổng bị chi phối bởi các số hạng cuối.

Nếu tỷ số nhỏ hơn một hằng số nhỏ hơn 1 từ một điểm trở đi, đuôi tổng bị chặn bởi chuỗi hình học hội tụ.

Ví dụ với a_i = i/2ⁱ:

    a_(i+1) / a_i = (i + 1)/(2i)

Tỷ số tiến đến 1/2 khi i tăng, nên từ một điểm trở đi nó nhỏ hơn một hằng số nhỏ hơn 1. Vì thế chuỗi hội tụ.

Với a_i = i·2ⁱ:

    a_(i+1) / a_i = 2(i + 1)/i

Tỷ số lớn hơn 2 và tiến đến 2, nên các số hạng tăng theo cấp số nhân. Tổng có cùng bậc với số hạng cuối, có tính đến hệ số i.

## 9. Những lỗi thường gặp

**Nhầm vị trí của cơ số.** i·2ⁱ tăng nhanh, còn i/2ⁱ giảm sau một số hạng đầu. Cần đọc rõ cơ số nằm ở tử hay mẫu.

**Bỏ qua chỉ số bắt đầu.** Tổng từ i = 0 có số hạng đầu bằng 0, còn tổng xác suất từ i = 1 có ý nghĩa khác. Hãy ghi cận tổng rõ ràng.

**Dùng công thức r khác 1 khi r = 1.** Công thức có mẫu (1 - r)² nên không áp dụng trực tiếp cho r = 1. Khi r = 1, tính tổng riêng thành n(n + 1)/2.

**Nhầm tổng hữu hạn với tổng vô hạn.** Σ(i = 1..n) i/2ⁱ nhỏ hơn 2; nó chỉ bằng 2 ở giới hạn khi n tiến đến vô hạn.

**Cho rằng số hạng tiến về 0 thì chuỗi hội tụ.** Điều kiện đó chưa đủ. Cần xét tốc độ giảm hoặc dùng tiêu chuẩn hội tụ thích hợp.

**Nhầm chi phí mỗi nút với chi phí mỗi mức.** Nếu có 2ⁱ nút, mỗi nút tốn i, chi phí mức là i·2ⁱ. Nếu tổng chi phí của cả mức là i, không nhân thêm 2ⁱ.

**Gọi một tổng là kỳ vọng mà không có phân phối xác suất.** Trọng số phải là xác suất hợp lệ và tổng xác suất phải bằng 1.

**Bỏ qua chi phí tạo ra số hạng.** Một mô hình có thể cho mỗi mức một chi phí i, nhưng nếu tính i đòi hỏi xử lý dữ liệu lớn thì cần tính cả chi phí đó.

## 10. Quy trình phân tích tổng có trọng số

Khi gặp tổng trong một bài phân tích thuật toán, hãy làm theo quy trình:

1. **Xác định ý nghĩa số hạng.** Nó là số thao tác, số nút, chi phí mỗi nút, xác suất hay tích xác suất với chi phí?
2. **Xác định chỉ số và cận tổng.** Chỉ số bắt đầu ở đâu, kết thúc ở đâu, có phụ thuộc kích thước đầu vào không?
3. **Đưa về dạng quen thuộc.** Tìm xem tổng có thể viết thành Σ i·rⁱ, Σ rⁱ, Σ i hay một tổng đa thức nhân hình học không.
4. **Tách trường hợp cơ số.** Xem r lớn hơn 1, bằng 1 hay nằm giữa 0 và 1.
5. **Chọn công thức hoặc cận.** Dùng công thức chính xác khi cần; dùng số hạng cuối hoặc tổng hình học khi chỉ cần bậc tiệm cận.
6. **Kiểm tra tính hội tụ nếu tổng vô hạn.** Không suy ra hội tụ chỉ từ việc số hạng tiến về 0.
7. **Đưa kết quả về biến kích thước đầu vào.** Chẳng hạn, nếu n là độ sâu cây đệ quy và số nút cuối là 2ⁿ, hãy biểu diễn tổng theo n.
8. **Diễn giải ý nghĩa.** Nêu kết quả nói gì về thời gian, bộ nhớ hoặc kỳ vọng của thuật toán.

## 11. Bài tập tự kiểm tra

### Bài 1: Tính tổng có trọng số tăng

Tính tổng:

    S_n = Σ(i = 1..n) i·2ⁱ

và nêu bậc tiệm cận.

**Đáp án tham khảo:**

    S_n = 2 + (n - 1)2⁽ⁿ⁺¹⁾
        = Θ(n·2ⁿ)

### Bài 2: Tính tổng có trọng số giảm

Tính tổng hữu hạn:

    H_n = Σ(i = 1..n) i/2ⁱ

và tìm giới hạn khi n tiến đến vô hạn.

**Đáp án tham khảo:**

    H_n = 2 - (n + 2)/2ⁿ

Vì (n + 2)/2ⁿ tiến về 0 nên giới hạn bằng 2.

### Bài 3: Phân tích cây đệ quy

Ở mức i của một cây, có 2ⁱ nút và mỗi nút thực hiện i phép toán. Cây có mức từ 1 đến n. Hãy viết tổng chi phí và cho biết bậc tiệm cận.

**Đáp án tham khảo:**

    C(n) = Σ(i = 1..n) i·2ⁱ
         = Θ(n·2ⁿ)

### Bài 4: Tính thời gian kỳ vọng

Một quá trình có xác suất dừng ở lần thử thứ i là 1/2ⁱ. Nếu chi phí khi dừng là i, hãy tính chi phí kỳ vọng.

**Đáp án tham khảo:**

    E[C] = Σ(i = 1..∞) i/2ⁱ = 2

Tổng xác suất Σ(i = 1..∞) 1/2ⁱ bằng 1, nên đây là phân phối hợp lệ.

### Bài 5: Phân biệt hai cách tính chi phí mức

Một mức có 2ⁱ nút. Trường hợp A, mỗi nút tốn i thao tác. Trường hợp B, tổng chi phí toàn mức là i thao tác. Hãy viết hai tổng qua n mức.

**Đáp án tham khảo:**

- Trường hợp A: Σ(i = 1..n) i·2ⁱ = Θ(n·2ⁿ).
- Trường hợp B: Σ(i = 1..n) i = Θ(n²).

### Bài 6: Nhận diện chuỗi hội tụ

Giải thích vì sao tổng Σ(i = 1..∞) i/2ⁱ hội tụ nhưng tổng Σ(i = 1..∞) i·2ⁱ không hội tụ về một giá trị hữu hạn.

**Đáp án tham khảo:** Trong tổng thứ nhất, mẫu số tăng theo cấp số nhân và số hạng giảm đủ nhanh; công thức tổng vô hạn cho giá trị 2. Trong tổng thứ hai, số hạng tăng theo cấp số nhân, nên các số hạng không tiến về 0 và tổng phân kỳ.

## 12. Ghi nhớ

Tổng có trọng số kết hợp chỉ số với số lượng, chi phí hoặc xác suất của từng mức. Với tổng i·2ⁱ, các số hạng tăng theo cấp số nhân và tổng hữu hạn có bậc Θ(n·2ⁿ). Với tổng i/2ⁱ, các số hạng giảm đủ nhanh để chuỗi vô hạn hội tụ, và tổng bằng 2.

Khi phân tích thuật toán, hãy xác định ý nghĩa của từng số hạng trước khi áp dụng công thức. Nếu tổng mô tả cây đệ quy, phân biệt chi phí trên mỗi nút với chi phí của toàn mức. Nếu tổng mô tả thời gian kỳ vọng, xác minh trọng số là xác suất hợp lệ. Cuối cùng, chọn công thức chính xác hoặc cận tiệm cận phù hợp với câu hỏi cần trả lời.
