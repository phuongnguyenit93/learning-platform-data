# Tìm cực trị theo thứ tự ngẫu nhiên và số lần cập nhật kỷ lục

Một thuật toán quét dãy để tìm giá trị lớn nhất thường chỉ cần so sánh mỗi phần tử với giá trị tốt nhất hiện tại. Số lần giá trị tốt nhất được cập nhật phụ thuộc vào thứ tự các phần tử.

Giả sử n khóa phân biệt xuất hiện theo một hoán vị ngẫu nhiên đều. Phần tử ở vị trí i là kỷ lục mới nếu nó lớn hơn tất cả i-1 phần tử đứng trước. Xác suất này bằng 1/i. Vì vậy số lần cập nhật cực đại kỳ vọng là số điều hòa H_n = 1 + 1/2 + ... + 1/n = Theta(log n).

Bài học dùng biến chỉ báo để chứng minh kết quả, phân biệt số phép so sánh với số lần cập nhật, và làm rõ giả định về thứ tự ngẫu nhiên và khóa phân biệt.

## 1. Mô hình bài toán

Cho một tập gồm n khóa phân biệt. Thuật toán quét chúng theo một hoán vị ngẫu nhiên đều.

Phần tử ở vị trí i là kỷ lục mới nếu nó lớn hơn tất cả phần tử đứng trước. Phần tử đầu tiên luôn là kỷ lục ban đầu. Ta quan tâm đến tổng số kỷ lục, số lần biến lưu cực đại được cập nhật và số phép so sánh cần để tìm cực đại.

## 2. Thuật toán quét

~~~text
best = A[1]
updates = 1
for i = 2 to n:
    if A[i] > best:
        best = A[i]
        updates = updates + 1
~~~

Biến best lưu giá trị lớn nhất đã gặp. Mỗi khi phần tử mới lớn hơn best, thuật toán cập nhật best. Nếu tính cả phần tử đầu tiên, updates là tổng số kỷ lục; số lần cập nhật sau khởi tạo là updates - 1.

Sau khi xử lý vị trí i, best là cực đại của tiền tố đầu tiên đến i. Vì vậy sau lượt cuối thuật toán trả về cực đại toàn dãy.

## 3. Biến chỉ báo cho một kỷ lục mới

Với mỗi vị trí i, đặt X_i = 1 nếu A_i là kỷ lục mới và X_i = 0 nếu không. Vị trí đầu tiên luôn là kỷ lục, nên X_1 = 1.

Tổng số kỷ lục trong dãy là:

~~~text
R = X_1 + X_2 + ... + X_n
~~~

Theo tính tuyến tính của kỳ vọng:

~~~text
E[R] = E[X_1] + E[X_2] + ... + E[X_n]
     = P(X_1 = 1) + P(X_2 = 1) + ... + P(X_n = 1)
~~~

Ta chỉ cần tính xác suất một vị trí bất kỳ là kỷ lục mới. Không cần giả định các biến chỉ báo độc lập để cộng kỳ vọng.

## 4. Xác suất vị trí i là kỷ lục mới

Xét i phần tử đầu tiên. Do thứ tự đầu vào là một hoán vị đều, thứ tự tương đối của i phần tử này cũng đều trong i! thứ tự có thể.

Trong i phần tử, phần tử lớn nhất có xác suất như nhau xuất hiện ở bất kỳ vị trí nào. Có đúng một vị trí chứa phần tử lớn nhất, nên xác suất nó nằm ở vị trí cuối i là:

~~~text
P(X_i = 1) = 1/i
~~~

Phần tử ở vị trí i là kỷ lục mới khi và chỉ khi nó chính là phần tử lớn nhất trong i phần tử đầu. Vì vậy xác suất trên đúng với mọi i từ 1 đến n.

## 5. Kỳ vọng số lần cập nhật kỷ lục

Thay xác suất của từng kỷ lục vào tổng kỳ vọng:

~~~text
E[R] = sum_{i=1}^{n} P(X_i = 1)
     = sum_{i=1}^{n} 1/i
     = H_n
~~~

Trong đó H_n là số điều hòa thứ n:

~~~text
H_n = 1 + 1/2 + 1/3 + ... + 1/n
~~~

Số điều hòa có các cận ln(n+1) <= H_n <= 1 + ln(n). Do đó E[R] = Theta(log n).

Nếu thuật toán khởi tạo best = A[1], phần tử đầu tiên đã được tính là một kỷ lục. Số lần cập nhật sau khởi tạo có kỳ vọng H_n - 1.

## 6. Ví dụ số cụ thể

Với n = 5:

~~~text
H_5 = 1 + 1/2 + 1/3 + 1/4 + 1/5
    = 137/60
    ~= 2.283
~~~

Nếu phần tử đầu tiên được dùng để khởi tạo best, số lần cập nhật thêm kỳ vọng là H_5 - 1 = 77/60, xấp xỉ 1.283.

Xét thứ tự cụ thể:

~~~text
A = [3, 1, 5, 4, 7, 2, 9]
~~~

Các kỷ lục lần lượt là 3, 5, 7 và 9. Có 4 kỷ lục, trong đó có 3 lần cập nhật sau phần tử đầu tiên. Một đầu vào cụ thể có thể có số kỷ lục lớn hoặc nhỏ hơn kỳ vọng; H_n mô tả trung bình trên tất cả hoán vị đều.

## 7. Tìm giá trị nhỏ nhất

Lập luận hoàn toàn tương tự khi tìm cực tiểu. Một phần tử ở vị trí i là kỷ lục thấp mới nếu nó nhỏ hơn mọi phần tử đứng trước.

Với các khóa phân biệt và thứ tự ngẫu nhiên đều, phần tử nhỏ nhất trong i phần tử đầu có xác suất 1/i nằm ở vị trí i. Vì vậy số lần cập nhật cực tiểu cũng có kỳ vọng H_n = Theta(log n).

Kết quả không phụ thuộc vào việc tìm cực đại hay cực tiểu; chỉ cần đổi hướng của phép so sánh.

## 8. Số phép so sánh khác số lần cập nhật

Trong thuật toán quét tìm cực đại:

- Phần tử đầu tiên dùng để khởi tạo best.
- Mỗi phần tử từ vị trí 2 đến n được so sánh đúng một lần với best.
- Tổng số phép so sánh là chính xác n - 1.
- Số lần cập nhật best sau khởi tạo là R - 1, có kỳ vọng H_n - 1.

| Đại lượng | Kết quả |
|---|---:|
| Số phần tử được quét | n |
| Số phép so sánh | Chính xác n - 1 |
| Số kỷ lục, tính cả phần tử đầu | Kỳ vọng H_n |
| Số lần cập nhật sau khởi tạo | Kỳ vọng H_n - 1 |
| Thời gian toàn bộ lượt quét | Theta(n) |

Nếu phép so sánh và cập nhật đều có chi phí hằng số, thời gian tổng vẫn là Theta(n). Số lần cập nhật kỳ vọng Theta(log n) hữu ích khi thao tác ghi hoặc thay đổi trạng thái có chi phí riêng đáng kể.

Ví dụ, nếu mỗi lần cập nhật kỷ lục phải ghi một bản ghi vào bộ nhớ ngoài hoặc phát một thông báo, số lần ghi kỳ vọng có thể quan trọng hơn số phép so sánh nội bộ.

## 9. Trường hợp tốt nhất và xấu nhất

Với cách quét từ trái sang phải và tính phần tử đầu tiên là kỷ lục:

- Ít cập nhật nhất: dãy giảm dần. Chỉ phần tử đầu tiên là kỷ lục, nên R = 1.
- Nhiều cập nhật nhất: dãy tăng dần. Mọi phần tử đều là kỷ lục, nên R = n.

Vì vậy 1 <= R <= n. Kỳ vọng H_n nằm giữa hai cực trị này và tăng chậm theo n.

Nếu chỉ đếm cập nhật sau khi khởi tạo, các cận tương ứng là 0 và n - 1.

## 10. Vai trò của thứ tự ngẫu nhiên

Kết quả H_n phụ thuộc vào giả định thứ tự là một hoán vị đều của các khóa phân biệt.

Có hai cách tạo ra mô hình này:

1. Đầu vào vốn được sinh theo thứ tự ngẫu nhiên đều.
2. Thuật toán nhận một tập khóa cố định rồi xáo trộn đều trước khi quét.

Trong trường hợp thứ hai, chi phí xáo trộn phải được tính riêng. Một phép xáo trộn Fisher-Yates chuẩn dùng O(n) thao tác, sau đó lượt quét cũng dùng O(n) thời gian.

Nếu đầu vào có thứ tự do đối thủ chọn và không được xáo trộn, không thể tự động dùng kết quả kỳ vọng H_n. Dãy tăng dần tạo n kỷ lục, còn dãy giảm dần chỉ tạo một kỷ lục.

## 11. Giả định về phần tử trùng nhau

Chứng minh xác suất 1/i giả định các khóa phân biệt. Khi có các giá trị bằng nhau và chỉ cập nhật nếu phần tử mới lớn hơn nghiêm ngặt best, xác suất tạo kỷ lục phụ thuộc vào số lần xuất hiện của từng giá trị; không còn luôn bằng 1/i.

Có thể khôi phục mô hình thứ tự toàn phần bằng cách gắn thêm chỉ số duy nhất vào mỗi phần tử, chẳng hạn so sánh cặp giá trị và chỉ số. Khi đó mọi phần tử có thứ hạng riêng. Tuy nhiên, kết quả H_n lúc này đếm kỷ lục theo thứ tự toàn phần đã chọn, không nhất thiết bằng số lần giá trị cực đại thay đổi nếu thuật toán chỉ so sánh giá trị.

Cần xác định rõ mục tiêu là kỷ lục theo khóa phân biệt, theo thứ tự phụ có phá hòa, hay chỉ cập nhật khi giá trị thực sự tăng.

## 12. Quy trình phân tích số lần cập nhật kỷ lục

1. Xác định thế nào là một kỷ lục mới.
2. Xác định phần tử đầu tiên có được tính là lần khởi tạo hay không.
3. Nêu rõ mô hình thứ tự ngẫu nhiên và giả định các khóa phân biệt.
4. Với mỗi vị trí i, định nghĩa chỉ báo X_i cho sự kiện tạo kỷ lục.
5. Tính xác suất P(X_i = 1) bằng đối xứng trên i phần tử đầu.
6. Viết tổng số kỷ lục R = sum_i X_i.
7. Dùng tính tuyến tính để tính E[R].
8. Tách số phép so sánh, số lần cập nhật và thời gian tổng.
9. Kiểm tra xem đầu vào có thật sự ngẫu nhiên đều hay thuật toán có bước xáo trộn.

## 13. Những lỗi thường gặp

- Dùng xác suất 1/i mà không nêu thứ tự ngẫu nhiên đều. Nếu đầu vào cố định tùy ý, xác suất này không có cơ sở.
- Quên tính phần tử đầu tiên. Số kỷ lục tính cả khởi tạo có kỳ vọng H_n; số cập nhật sau khởi tạo có kỳ vọng H_n - 1.
- Nhầm số lần cập nhật với số phép so sánh. Lượt quét vẫn so sánh mỗi phần tử sau phần tử đầu tiên đúng một lần.
- Cho rằng các biến chỉ báo phải độc lập để cộng kỳ vọng. Tính tuyến tính của kỳ vọng không cần giả định này.
- Áp dụng công thức cho dữ liệu có khóa trùng mà không xét quy tắc phá hòa. Xác suất kỷ lục có thể thay đổi.
- Bỏ qua chi phí xáo trộn. Nếu thuật toán tự tạo thứ tự ngẫu nhiên, bước xáo trộn cũng thuộc tổng thời gian.
- Kết luận thời gian toàn bộ là O(log n). Chỉ số lần cập nhật kỳ vọng là Theta(log n); thuật toán vẫn phải quét n phần tử và thực hiện n - 1 phép so sánh.

## 14. Câu hỏi tự kiểm tra

1. Một phần tử ở vị trí i là kỷ lục mới khi thỏa điều kiện nào?
2. Vì sao xác suất vị trí i chứa phần tử lớn nhất trong i phần tử đầu là 1/i?
3. Biến chỉ báo X_i được định nghĩa như thế nào?
4. Vì sao kỳ vọng số kỷ lục bằng H_n?
5. Nếu không tính phần tử đầu tiên, số lần cập nhật kỳ vọng là bao nhiêu?
6. Vì sao tìm cực tiểu có cùng kỳ vọng số lần cập nhật?
7. Số phép so sánh trong lượt quét là bao nhiêu?
8. Vì sao số lần cập nhật kỳ vọng là Theta(log n) nhưng thời gian quét vẫn là Theta(n)?
9. Dãy tăng dần và giảm dần tạo ra bao nhiêu kỷ lục?
10. Vì sao công thức 1/i không tự động đúng khi thứ tự đầu vào cố định hoặc có khóa trùng?

Kỹ thuật biến chỉ báo cho phép đếm số lần một phần tử trở thành kỷ lục mà không cần liệt kê các hoán vị. Với thứ tự ngẫu nhiên đều của các khóa phân biệt, xác suất vị trí i là kỷ lục bằng 1/i, nên số lần cập nhật cực trị kỳ vọng là H_n = Theta(log n). Kết quả này mô tả số lần thay đổi giá trị tốt nhất; nó không làm giảm số phần tử phải quét hoặc số phép so sánh của thuật toán.
