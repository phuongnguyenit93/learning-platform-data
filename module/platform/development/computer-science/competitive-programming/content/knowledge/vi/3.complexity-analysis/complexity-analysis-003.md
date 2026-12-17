# Tính độ phức tạp vòng lặp, đệ quy và cấu trúc dữ liệu

Phân tích độ phức tạp là đếm lượng công việc theo kích thước đầu vào và xác định cách lượng công việc đó tăng khi dữ liệu lớn lên. Trong lập trình thi đấu, kết quả phân tích giúp bạn loại bỏ những hướng không phù hợp với giới hạn thời gian, ước lượng bộ nhớ và tìm đúng phần cần cải thiện khi chương trình bị chậm.

Không thể chỉ đếm số vòng `for` hoặc số dòng mã. Hai vòng lặp lồng nhau có thể chạy tuyến tính nếu các chỉ số không quay lại; một dòng gọi thư viện có thể sắp xếp hàng trăm nghìn phần tử; một hàm đệ quy ngắn có thể tạo số lời gọi tăng theo hàm mũ. Muốn tính đúng, bạn cần hiểu số lần thực hiện và chi phí thật của từng thao tác.

## 1. Xác định tham số và mô hình đếm

### 1.1. Kích thước đầu vào có thể gồm nhiều biến

Không phải bài nào cũng chỉ có `n`:

- Dãy có `n` phần tử và `q` truy vấn.
- Đồ thị có `n` đỉnh và `m` cạnh.
- Có `k` chuỗi với tổng độ dài `L`.
- Quy hoạch động có `n` bước và miền trạng thái theo mục tiêu `W`.

Nếu thời gian là `O(n + q log n)`, đừng viết thành `O(n log n)` khi chưa có quan hệ giữa `q` và `n`. Giữ các tham số độc lập giúp đánh giá đúng nhiều bộ ràng buộc khác nhau.

### 1.2. Một phép toán cơ bản là gì?

Trong nhiều bài cơ bản, ta xem các thao tác trên số nguyên có độ rộng cố định, truy cập mảng hợp lệ, gán và so sánh như các thao tác chi phí hằng số. Mô hình này giúp tập trung vào số lần thực hiện.

Nhưng cần điều chỉnh khi thao tác xử lý dữ liệu có kích thước thay đổi:

- So sánh hai chuỗi có thể phải đọc nhiều ký tự.
- Sao chép một mảng dài `k` cần `O(k)` công việc.
- Phép toán trên số nguyên rất lớn không luôn có chi phí hằng số.
- Tạo chuỗi mới bằng cách nối có thể phải sao chép nội dung cũ.

Vì vậy, hãy viết “mỗi bước `O(1)`” như một giả định đã kiểm tra, không phải điều đúng cho mọi dòng mã.

### 1.3. Big-O và cận chặt

`O(f(n))` biểu thị một cận trên tiệm cận. Nếu thời gian tăng tuyến tính thì nói `O(n²)` vẫn là một cận trên đúng, nhưng thường quá lỏng để chọn thuật toán. Khi có đủ căn cứ rằng chi phí tăng cùng bậc với `f(n)`, có thể dùng `Θ(f(n))` để diễn tả cận chặt.

Trong bài học, những phân tích đếm vòng lặp đơn giản sẽ nêu cận chặt khi thuận tiện. Khi nói “thuật toán `O(n log n)`”, vẫn cần làm rõ đang nói về trường hợp xấu nhất, trung bình hay chi phí khấu hao nếu sự khác biệt có ý nghĩa.

Độ phức tạp không quy đổi trực tiếp thành số giây. Hằng số, ngôn ngữ, trình biên dịch, kiểu thao tác và môi trường chạy vẫn ảnh hưởng kết quả thực tế.

## 2. Các đoạn chạy nối tiếp: cộng chi phí

```cpp
for (int i = 0; i < n; ++i) {
    process_a(i);  // O(1)
}

for (int j = 0; j < m; ++j) {
    process_b(j);  // O(1)
}
```

Tổng công việc là `Θ(n + m)`, vì các vòng chạy lần lượt. Không nhân `n` với `m` khi vòng thứ hai không nằm trong vòng thứ nhất.

Nếu cả hai vòng đều dài `n`, tổng là `2n` bước theo mô hình đơn giản, nên thuộc `Θ(n)`. Khi lấy bậc tăng trưởng, hệ số hằng bị lược bỏ.

Ví dụ, đọc `n` phần tử, sắp xếp rồi quét một lượt có tổng:

```text
O(n) + O(n log n) + O(n) = O(n log n)
```

Tuy nhiên, khi hai biến độc lập, không được tự bỏ một biến. `O(n + m)` không tự rút thành `O(n)` nếu `m` có thể lớn hơn `n` rất nhiều.

## 3. Vòng lặp lồng nhau: đếm miền chỉ số

### 3.1. Hai miền độc lập

```cpp
for (int i = 0; i < n; ++i) {
    for (int j = 0; j < m; ++j) {
        process(i, j);  // O(1)
    }
}
```

Có `n` lần chạy vòng ngoài, mỗi lần thực hiện `m` bước trong. Tổng là `nm`, nên thời gian `Θ(nm)`. Nếu `m = n`, kết quả là `Θ(n²)`.

Đây là trường hợp có thể nhân số lần chạy. Điều kiện quan trọng là bạn đã biết chi phí vòng trong cho mỗi giá trị của vòng ngoài.

### 3.2. Vòng trong dài dần hoặc ngắn dần

```cpp
for (int i = 0; i < n; ++i) {
    for (int j = 0; j < i; ++j) {
        process(i, j);  // O(1)
    }
}
```

Số lần thực hiện là:

```text
0 + 1 + 2 + ... + (n − 1) = n(n − 1) / 2
```

Vì vậy, thời gian vẫn là `Θ(n²)`. Không phải vòng trong luôn đủ `n` bước, nhưng tổng công việc vẫn bậc hai.

Nếu chỉ duyệt `i < j` thay vì mọi cặp có thứ tự, số cặp giảm gần một nửa nhưng bậc tăng trưởng không đổi. Điều này vẫn có thể giúp thời gian thực tế, nhưng chưa chuyển một lời giải bậc hai thành gần tuyến tính.

### 3.3. Ba chỉ số tăng nghiêm ngặt

Nếu duyệt mọi `0 ≤ i < j < k < n`, số bộ ba là:

```text
n(n − 1)(n − 2) / 6
```

Khi công việc mỗi bộ ba là hằng số, thời gian là `Θ(n³)`. Cách viết nhiều điều kiện giới hạn không tự làm số tổ hợp trở nên nhỏ.

### 3.4. Vòng trong phụ thuộc độ dài dữ liệu con

```text
Với mỗi nhóm g:
    Với mỗi phần tử thuộc nhóm g:
        xử lý O(1)
```

Nếu các nhóm không giao nhau và tổng số phần tử là `n`, tổng chi phí quét là `Θ(n)`, cộng thêm chi phí duyệt danh sách nhóm nếu có nhóm rỗng. Không lấy số nhóm nhân với kích thước nhóm lớn nhất rồi coi đó luôn là cận chặt.

Cùng cách nghĩ này áp dụng cho danh sách kề của đồ thị, các chuỗi có tổng độ dài được khống chế và các đoạn dữ liệu được chia không trùng nhau.

## 4. Vòng lặp tăng theo nhân, giảm theo chia

### 4.1. Tăng gấp đôi

```text
x = 1
Trong khi x < n:
    xử lý O(1)
    x = 2 × x
```

Sau `t` bước, `x = 2^t`. Điều kiện dừng đạt được khi `2^t ≥ n`, nên số bước là `Θ(log n)` với `n` đủ lớn.

Khi cài bằng kiểu số cố định, phép nhân để cập nhật `x` cũng phải tránh tràn số. Phân tích số bước giả định chương trình thực hiện đúng phép cập nhật, không bị tràn rồi chạy sai hoặc không dừng.

### 4.2. Giảm một nửa

```cpp
while (n > 0) {
    process(n);  // O(1)
    n /= 2;
}
```

Số lần chạy là `Θ(log n)` cho `n ≥ 2`. Cách giảm theo tỉ lệ cố định tạo ra số bước logarithm. Cơ số không làm thay đổi bậc tăng trưởng khi chỉ khác nhau bởi hằng số.

### 4.3. Vòng ngoài tuyến tính, vòng trong logarithm

Nếu mỗi trong `n` lượt chạy một vòng giảm một nửa từ `n`, tổng là `Θ(n log n)`.

Nhưng nếu vòng trong giảm từ một đại lượng khác, cần viết theo đúng đại lượng đó. Ví dụ, mỗi trong `q` truy vấn tìm kiếm nhị phân trên dãy `n` phần tử có chi phí `O(q log n)`, không phải mặc định `O(n log n)`.

### 4.4. Hai vòng không nhất thiết tạo tích các cận lớn nhất

```text
size = n
Trong khi size > 0:
    xử lý size phần tử
    size = floor(size / 2)
```

Tổng công việc là:

```text
n + floor(n/2) + floor(n/4) + ... < 2n
```

Do lần đầu đã có `n` công việc và tổng không vượt một hằng số lần `n`, thời gian là `Θ(n)`. Lấy số tầng `log n` nhân với chi phí tầng lớn nhất `n` cho cận `O(n log n)`, nhưng cận đó lỏng hơn cần thiết.

## 5. Tổng điều hòa và các vòng theo bội số

Xét đoạn giả mã:

```text
Với i từ 1 đến n:
    Với j = i, 2i, 3i, ... không vượt n:
        xử lý O(1)
```

Với một `i`, vòng trong chạy `floor(n/i)` lần. Tổng là:

```text
floor(n/1) + floor(n/2) + ... + floor(n/n)
```

Tổng này có bậc `Θ(n log n)`, liên quan đến tổng điều hòa:

```text
1 + 1/2 + 1/3 + ... + 1/n = Θ(log n)
```

Không thể kết luận bậc hai chỉ vì có hai vòng lồng nhau. Cũng không thể chỉ nhìn `i` lớn rồi coi vòng trong luôn ngắn: các giá trị `i` nhỏ đóng góp đáng kể.

Ví dụ trên là phép duyệt mọi bội số cho mọi `i`. Không nên dùng kết quả này thay cho phân tích bất kỳ thuật toán sàng nào có hình thức gần giống, vì việc bỏ qua một số `i` hoặc chọn điểm bắt đầu khác có thể thay đổi tổng công việc.

## 6. Hai con trỏ: đếm số lần chỉ số thật sự di chuyển

```cpp
int right = 0;
for (int left = 0; left < n; ++left) {
    while (right < n && can_extend(left, right)) {
        ++right;
    }
    use_result(left, right);
}
```

Giả sử `can_extend` và `use_result` có chi phí `O(1)`, và quan hệ của bài cho phép `right` không cần giảm lại. Khi đó:

- `left` tăng đúng `n` lần.
- `right` tăng không quá `n` lần trong toàn bộ chương trình.
- Mỗi lượt ngoài có nhiều nhất một lần kiểm tra thất bại kết thúc vòng trong, ngoài các lần kiểm tra đi cùng bước tăng.

Tổng thời gian là `O(n)`, dù vòng `while` nằm trong vòng `for`.

Nếu viết lại `right = left` ở đầu mỗi lượt ngoài, lập luận trên không còn đúng. Con trỏ có thể đi qua cùng vị trí nhiều lần, và tổng có thể thành `Θ(n²)`.

Cũng phải kiểm tra chi phí `can_extend`. Nếu hàm này quét toàn bộ cửa sổ để tính lại tổng, việc con trỏ di chuyển tuyến tính chưa đủ bảo đảm thời gian tuyến tính. Cần duy trì đại lượng cần kiểm tra bằng cập nhật phù hợp.

## 7. Vòng lặp có `break`, `return` và nhánh điều kiện

Một lệnh `break` có thể làm một số đầu vào chạy nhanh hơn, nhưng phân tích trường hợp xấu phải xem liệu có dữ liệu khiến chương trình không thoát sớm hay không.

Ví dụ, tìm tuyến tính một giá trị trong dãy:

- Giá trị ở đầu: có thể dừng sau một phép kiểm tra, thời gian tốt nhất `Θ(1)`.
- Giá trị ở cuối hoặc không xuất hiện: phải xem đủ `n` phần tử, thời gian xấu nhất `Θ(n)`.

Nếu một chương trình có hai nhánh chỉ chạy một nhánh cho mỗi đầu vào, cận trên toàn bộ có thể lấy theo nhánh tốn nhất cùng chi phí chọn nhánh. Không cộng như thể cả hai đều chạy, trừ khi cấu trúc chương trình thực sự thực hiện cả hai.

Khi tính thời gian trung bình hoặc kỳ vọng, cần có mô hình phân phối dữ liệu hoặc tính ngẫu nhiên rõ ràng. Không thể vì “thường sẽ thoát sớm” mà kết luận một cận kỳ vọng chính xác cho dữ liệu do hệ thống chấm lựa chọn.

## 8. Phân tích đệ quy bằng phương trình truy hồi

Một hàm đệ quy gồm hai nguồn chi phí: công việc của chính lời gọi hiện tại và tổng công việc của các lời gọi con. Đếm độ sâu không đủ để tính thời gian nếu một lời gọi sinh nhiều nhánh.

### 8.1. Một lời gọi con giảm đi một

```text
solve(n):
    nếu n ≤ 1: dừng
    xử lý O(1)
    solve(n − 1)
```

Phương trình thời gian:

```text
T(n) = T(n − 1) + Θ(1)
```

Có `Θ(n)` lời gọi trên một chuỗi, nên thời gian `Θ(n)`. Nếu mỗi khung lời gọi dùng bộ nhớ hằng số và không có tối ưu loại bỏ đệ quy được bảo đảm, ngăn xếp cần `O(n)` bộ nhớ.

Nếu công việc hiện tại là `Θ(n)` thay vì hằng số, ta có tổng `n + (n - 1) + ... + 1`, nên thời gian thành `Θ(n²)`.

### 8.2. Một lời gọi con giảm một nửa

```text
T(n) = T(floor(n/2)) + Θ(1)
```

Có `Θ(log n)` tầng, mỗi tầng chi phí hằng số, nên tổng thời gian `Θ(log n)` và độ sâu lời gọi `O(log n)`.

Đây là hình thức của tìm kiếm nhị phân đệ quy khi không sao chép cả đoạn con ở mỗi bước. Nếu hàm tạo một mảng con bằng cách sao chép nửa dãy, chi phí ngoài lời gọi không còn là `Θ(1)`.

### 8.3. Hai lời gọi con bằng một nửa, ghép tuyến tính

```text
T(n) = 2T(n/2) + Θ(n)
```

Để thấy bản chất, trước hết xét `n` là lũy thừa của `2`:

| Tầng | Số bài con | Kích thước mỗi bài | Tổng công việc ngoài lời gọi con |
| --- | --- | --- | --- |
| 0 | 1 | `n` | `Θ(n)` |
| 1 | 2 | `n/2` | `Θ(n)` |
| 2 | 4 | `n/4` | `Θ(n)` |
| ... | ... | ... | ... |

Có `Θ(log n)` tầng, mỗi tầng tổng chi phí `Θ(n)`, nên thời gian `Θ(n log n)`. Khi `n` không là lũy thừa của `2`, cách chia làm tròn thường không thay đổi bậc này nếu kích thước hai phần vẫn cân bằng.

Đây là cách phân tích quen thuộc cho chia để trị có bước ghép tuyến tính, chẳng hạn một cách cài sắp xếp trộn.

### 8.4. Hai lời gọi con bằng một nửa, công việc hiện tại hằng số

```text
T(n) = 2T(n/2) + Θ(1)
```

Không thể lấy `log n` tầng rồi kết luận `O(log n)`, vì số lời gọi tăng gấp đôi theo tầng. Tổng số nút trên cây đệ quy là:

```text
1 + 2 + 4 + ... + n = Θ(n)
```

Vì vậy, thời gian là `Θ(n)`, trong khi độ sâu ngăn xếp vẫn chỉ `O(log n)` khi hai nhánh được chạy tuần tự.

### 8.5. Hai lời gọi con đều giảm đi một

```text
T(n) = 2T(n − 1) + Θ(1)
```

Cây lời gọi có `Θ(2^n)` nút, nên thời gian là `Θ(2^n)`. Độ sâu chỉ `O(n)`, cho thấy thời gian hàm mũ và bộ nhớ ngăn xếp tuyến tính có thể cùng xuất hiện.

Không phải mọi đệ quy hai nhánh đều có cùng công thức. Kích thước bài con quyết định mức tăng, không chỉ số lượng lời gọi con trong mã.

## 9. Ghi nhớ kết quả và quy hoạch động thay đổi cách đếm

Xét hàm Fibonacci đệ quy trực tiếp:

```text
fib(n) = fib(n − 1) + fib(n − 2)
```

Nhiều trạng thái như `fib(n - 2)` được tính lặp lại qua các nhánh. Cách gọi trực tiếp có thời gian tăng theo hàm mũ; `O(2^n)` là một cận trên thường dùng, dù không phải cận chặt nhất.

Nếu ghi nhớ kết quả theo `n`, chỉ có `n + 1` trạng thái từ `0` đến `n`. Mỗi trạng thái thực hiện số chuyển tiếp hằng số, nên dưới mô hình phép toán hằng số, thời gian trở thành `O(n)`. Bộ nhớ bảng là `O(n)`, và cách đệ quy vẫn có thể cần ngăn xếp `O(n)`.

Cách lặp từ dưới lên chỉ giữ vài giá trị gần nhất có thể giảm bộ nhớ phụ xuống `O(1)`. Nhưng nếu tính Fibonacci chính xác với số rất lớn, chi phí phép cộng và dung lượng mỗi số tăng theo độ dài biểu diễn; cần điều chỉnh phân tích. Kết luận `O(n)` thao tác không đồng nghĩa `O(n)` thời gian bit cho mọi cách lưu số.

Với quy hoạch động tổng quát, hãy tính:

```text
Thời gian ≈ tổng chi phí chuyển tiếp trên mọi trạng thái thực sự xử lý
```

Nếu có `nW` trạng thái và mỗi trạng thái thử `k` lựa chọn, một cận thường là `O(nWk)`, chưa kể khởi tạo và chi phí thao tác bên trong. “Có ghi nhớ” không tự làm mọi lời giải thành tuyến tính theo `n`.

## 10. Chi phí của cấu trúc dữ liệu phải được đưa vào vòng lặp

Các cận dưới đây giả sử thao tác so sánh, băm hoặc truy cập thành phần có chi phí hằng số, trừ khi có ghi chú khác. Cần kiểm tra cấu trúc cụ thể của ngôn ngữ đang dùng.

| Cấu trúc hoặc thao tác | Chi phí thường dùng trong phân tích |
| --- | --- |
| Truy cập mảng theo chỉ số | `O(1)` |
| Tìm tuyến tính trong mảng chưa có thứ tự | `O(n)` trường hợp xấu |
| Tìm kiếm nhị phân trên mảng có thứ tự | `O(log n)` phép so sánh |
| Thêm cuối mảng động | `O(1)` khấu hao; một lần mở rộng có thể `O(n)` |
| Chèn hoặc xóa ở giữa mảng động | `O(n)` do có thể phải dịch chuyển phần tử |
| Đẩy hoặc lấy ở đầu/cuối hàng đợi phù hợp | Thường `O(1)` hoặc có bảo đảm phù hợp cấu trúc |
| Thêm và lấy phần tử ưu tiên bằng heap nhị phân | `O(log n)` trường hợp xấu |
| Xem phần tử ở đỉnh heap | `O(1)` |
| Xây heap trực tiếp từ một mảng | `O(n)` với thuật toán xây heap từ dưới lên |
| Tìm, thêm, xóa trong cây tìm kiếm cân bằng | `O(log n)` |
| Tìm, thêm, xóa trong bảng băm | Có thể kỳ vọng hoặc trung bình `O(1)` theo giả định; trường hợp xấu có thể `O(n)` |

Tên gọi chung không đủ để kết luận chi phí. Một danh sách liên kết và một mảng động đều có thể được gọi là “list”, nhưng truy cập vị trí bất kỳ và xóa đầu có thể rất khác nhau.

### 10.1. Khấu hao khác trường hợp xấu của một thao tác

Khi mảng động tăng dung lượng theo một hệ số lớn hơn `1`, một số lần thêm cuối phải cấp phát vùng mới và chép các phần tử cũ. Một lần như vậy có thể tốn tuyến tính.

Nhưng trên chuỗi `n` lần thêm, tổng số phần tử được chép theo các lần tăng dung lượng có dạng cấp số nhân và chỉ cỡ `O(n)`. Vì vậy, tổng chi phí thêm là `O(n)`, hay `O(1)` khấu hao mỗi lần.

Đây là phân tích trên một chuỗi thao tác, không phải kết luận rằng mỗi lần riêng lẻ luôn chạy trong thời gian hằng số. Khấu hao cũng không cần một mô hình dữ liệu ngẫu nhiên như phân tích kỳ vọng.

### 10.2. Một vòng lặp và thao tác logarithm

```text
Với mỗi trong n giá trị:
    chèn vào cây cân bằng
```

Tổng là:

```text
O(log 1) + O(log 2) + ... + O(log n) = O(n log n)
```

Tương tự, `q` thao tác thêm hoặc lấy khỏi một heap có kích thước không vượt `N` cho cận `O(q log N)`.

Nếu một lần xử lý còn duyệt toàn bộ cấu trúc sau khi chèn, không được chỉ tính chi phí chèn. Việc duyệt có thể làm tổng thành bậc hai.

### 10.3. Tìm vị trí nhanh nhưng chèn vẫn chậm

Trên mảng đã sắp xếp, có thể tìm vị trí chèn bằng tìm kiếm nhị phân trong `O(log n)` phép so sánh. Nhưng chèn vào giữa mảng có thể cần dịch `O(n)` phần tử.

Do đó, lặp thao tác “tìm vị trí rồi chèn” `n` lần không tự có thời gian `O(n log n)`; trường hợp xấu có thể là `O(n²)`.

### 10.4. Thao tác trên chuỗi làm thay đổi hệ số theo độ dài

Sắp xếp `n` chuỗi dùng `O(n log n)` phép so sánh theo cận thuật toán so sánh phù hợp. Nếu mỗi phép so sánh có thể đọc đến `L` ký tự, một cận trên cho thời gian là `O(nL log n)`.

Không nên nói mọi phép so sánh chuỗi đều tốn đúng `L`: nhiều cặp khác nhau sớm sẽ kết thúc nhanh. Tuy nhiên, để đánh giá trường hợp xấu, các tiền tố dài giống nhau cần được tính đến.

Tương tự, băm một chuỗi mới thường phải đọc chuỗi. Giả định bảng băm tra cứu hằng số không tự làm việc xử lý khóa chuỗi dài thành hằng số.

## 11. Ví dụ đồ thị: cộng theo tổng độ dài danh sách kề

```text
Với mỗi đỉnh u:
    Với mỗi v trong danh sách kề của u:
        xử lý cạnh O(1)
```

Nếu đồ thị có hướng được lưu mỗi cạnh một lần trong danh sách đi ra, tổng độ dài các danh sách là `m`. Nếu đồ thị vô hướng lưu mỗi cạnh ở cả hai đầu, tổng là `2m`.

Cộng thêm việc duyệt `n` đỉnh, thời gian là `O(n + m)` trong cả hai cách lưu. Hai vòng lồng nhau không khiến nó thành `O(nm)`.

Cách duyệt BFS hoặc DFS trên toàn bộ đồ thị bằng danh sách kề có thể đạt `O(n + m)` nếu mỗi đỉnh được quản lý để không xử lý lặp không cần thiết và mỗi mục kề được xem số lần hằng số. Nếu dùng ma trận kề và quét đủ `n` vị trí để tìm hàng xóm của mỗi đỉnh, chi phí có thể thành `O(n²)`.

Cùng một ý tưởng duyệt nhưng biểu diễn dữ liệu khác nhau có thể dẫn tới độ phức tạp khác nhau. Hãy phân tích mã và cấu trúc thực tế, không chỉ tên thuật toán.

## 12. Phân tích bộ nhớ: tính lượng tồn tại cùng lúc

Thời gian cộng công việc qua mọi bước. Bộ nhớ quan tâm mức sử dụng lớn nhất tại một thời điểm.

### 12.1. Mảng và bảng trạng thái

- Một mảng `n` phần tử kiểu cố định: `O(n)`.
- Một bảng `n × m`: `O(nm)`.
- Bảng DP chỉ giữ hai hàng, mỗi hàng `m` ô: `O(m)` cho phần bảng, nếu không cần lưu thêm lịch sử.

Để so với giới hạn cụ thể, nhân số ô với kích thước mỗi ô và tính các cấu trúc phụ. Một mảng một triệu số nguyên 64 bit cần khoảng 8 triệu byte cho phần dữ liệu, nhưng đối tượng bao quanh, dung lượng dự trữ hoặc cách lưu số của ngôn ngữ có thể làm tổng khác đi.

### 12.2. Ngăn xếp đệ quy

Nếu mỗi lời gọi giữ lượng dữ liệu hằng số, bộ nhớ ngăn xếp tỉ lệ với độ sâu lớn nhất, không phải tổng số lời gọi từ đầu đến cuối.

Một cây đệ quy có `O(n)` nút nhưng sâu `O(log n)` có thể chỉ cần `O(log n)` ngăn xếp khi hai nhánh chạy tuần tự. Ngược lại, DFS đệ quy trên một cây dạng đường đi có thể sâu `O(n)`.

### 12.3. Mỗi khung lời gọi giữ một mảng

Nếu một đệ quy giảm một nửa giữ mảng riêng dài bằng kích thước bài con trong suốt lúc gọi con, lượng dữ liệu trên một đường đang hoạt động có thể là:

```text
n + n/2 + n/4 + ... = O(n)
```

Không được lấy độ sâu `log n` nhân với kích thước lớn nhất `n` rồi coi `O(n log n)` là bộ nhớ chặt trong tình huống này. Cũng không được chỉ đếm một mảng nhỏ nhất và bỏ qua mảng của các lời gọi cha vẫn còn sống.

Nếu chương trình lưu toàn bộ cây bài con, giữ nhiều bản sao hoặc chạy các nhánh đồng thời, cần phân tích lại theo những vùng nhớ thực sự tồn tại cùng lúc.

### 12.4. Bộ nhớ phụ và tổng bộ nhớ

Nên nói rõ đang tính gì. Một thuật toán dùng vài biến ngoài dãy có bộ nhớ phụ `O(1)`, nhưng nếu chương trình vẫn lưu đầu vào gồm `n` phần tử, tổng bộ nhớ không phải `O(1)`.

Tương tự, thuật toán trả về một danh sách dài `n` có thể có bộ nhớ phụ nhỏ nếu không tính đầu ra, nhưng chương trình vẫn cần vùng lưu đầu ra đó.

## 13. Nhiều test: viết tổng trước khi rút gọn

Nếu test thứ `i` có kích thước `n[i]`, tổng thời gian là tổng chi phí của từng test, cộng chi phí khởi tạo hoặc đặt lại dữ liệu.

Ví dụ:

```text
Thuật toán tuyến tính: tổng O(n[i])
Thuật toán sắp xếp: tổng O(n[i] log n[i])
Thuật toán bậc hai: tổng O(n[i]^2)
```

Nếu tổng `n[i] ≤ N`, có thể chặn tổng `n[i] log n[i]` bởi `O(N log N)`. Với tổng bình phương, cận `O(N²)` là an toàn nhưng có thể khá lỏng nếu từng test đều nhỏ.

Nếu đồng thời mỗi `n[i] ≤ B`, ta có:

```text
n[i]^2 ≤ B × n[i]
Tổng n[i]^2 ≤ B × N
```

Đây có thể là cận hữu ích hơn để đánh giá một lời giải bậc hai theo từng test.

Đừng quên việc đặt lại một mảng miền lớn. Nếu mỗi test chỉ dùng ít phần tử nhưng chương trình xóa đủ `U` ô, tổng có thêm `O(tU)` cho `t` test, dù phần tính chính có vẻ chỉ theo tổng dữ liệu thực đọc.

## 14. Quy trình tự phân tích một đoạn mã

Bạn có thể làm theo sáu bước:

1. Xác định các tham số độc lập và phạm vi dữ liệu.
2. Ghi chi phí của thao tác thư viện, phép sao chép và xử lý chuỗi.
3. Với vòng lặp, đếm tổng số lần chỉ số thay đổi hoặc viết tổng theo từng lượt.
4. Với đệ quy, viết số lời gọi con, kích thước con và công việc tại nút hiện tại.
5. Tính bộ nhớ lớn nhất cùng tồn tại, gồm ngăn xếp và cấu trúc phụ.
6. Đối chiếu cận với giới hạn cụ thể, rồi đo trên dữ liệu xấu khi cần.

Khi chương trình bị TLE, hãy dùng phân tích để chọn điểm đo. Một phép tìm kiếm tuyến tính bị giấu trong mỗi truy vấn có thể đáng chú ý hơn vài phép gán trong vòng chính. Khi bị MLE, một bản sao bảng lớn có thể quan trọng hơn việc đổi kiểu của vài biến.

## 15. Bài tập tự kiểm tra

### Đề bài

**Bài 1 — Vòng tam giác.** Tính số lần xử lý của vòng `i` từ `0` đến `n - 1`, bên trong `j` từ `i + 1` đến `n - 1`, mỗi lần làm việc hằng số. Với `n = 1000`, có bao nhiêu cặp?

**Bài 2 — Tăng theo nhân.** Một biến bắt đầu bằng `1`, mỗi bước nhân `3` cho đến khi không nhỏ hơn `n`. Thời gian có đổi bậc so với nhân `2` không? Cần lưu ý gì khi cài bằng kiểu số cố định?

**Bài 3 — Đếm tổng.** Một vòng ngoài có `i = 1..n`, vòng trong đi qua `i, 2i, 3i, ... ≤ n`. Viết tổng số lượt và nêu bậc tăng trưởng.

**Bài 4 — Hai con trỏ.** Vì sao hai vòng lồng nhau trong mục 6 có thể tuyến tính? Nếu `can_extend` phải tính lại tổng một cửa sổ dài tối đa `n`, kết luận đó còn được bảo đảm không?

**Bài 5 — Đệ quy.** So sánh thời gian và độ sâu của hai công thức: `T(n) = 2T(n/2) + Θ(1)` và `T(n) = 2T(n - 1) + Θ(1)`. Giả sử dữ liệu giữ trong mỗi khung lời gọi có kích thước hằng số.

**Bài 6 — Cấu trúc dữ liệu.** Bạn thực hiện `n` lần: tìm vị trí trong mảng có thứ tự bằng tìm kiếm nhị phân rồi chèn phần tử vào mảng đó. Vì sao chưa thể kết luận `O(n log n)`?

**Bài 7 — Nhiều test.** Có tổng `n[i] ≤ 200000`, và mỗi test có `n[i] ≤ 500`. Một lời giải làm `Θ(n[i]²)` công việc cho test `i` có tổng bình phương được chặn trên bởi bao nhiêu theo hai cận này?

**Bài 8 — Bộ nhớ.** Một hàm đệ quy chia đôi chỉ gọi một nhánh và giữ mảng kích thước bài con ở từng khung cha cho tới khi con trả về. Vì sao bộ nhớ dữ liệu trên đường gọi là `O(n)` thay vì cần thiết phải là `O(n log n)`?

### Gợi ý tự đối chiếu

1. Có `n(n - 1)/2` lượt, thuộc `Θ(n²)`. Với `n = 1000`, có `499500` cặp.
2. Vẫn là `Θ(log n)` vì đổi cơ số chỉ tạo hệ số hằng. Cần tránh tràn ở phép nhân cập nhật để chương trình thật sự tuân theo mô hình phân tích.
3. Tổng là `Σ floor(n/i)` với `i = 1..n`, có bậc `Θ(n log n)`.
4. Vì mỗi con trỏ chỉ tăng tối đa `n` lần trong toàn bộ quá trình. Nếu mỗi phép kiểm tra có thể quét `O(n)` phần tử, tổng có thể lên `O(n²)`; cần phân tích chi phí kiểm tra, không chỉ số bước dịch.
5. Công thức thứ nhất có thời gian `Θ(n)`, sâu `O(log n)`. Công thức thứ hai có thời gian `Θ(2^n)`, sâu `O(n)`. Bộ nhớ ngăn xếp tương ứng với độ sâu trong giả định đã cho.
6. Tìm vị trí là logarithm nhưng chèn có thể phải dịch tuyến tính. Tổng trường hợp xấu có thể là `Θ(n²)`.
7. `Σ n[i]² ≤ 500 × Σ n[i] ≤ 100000000`. Đây là cận cho số đơn vị theo mô hình bình phương, chưa phải bảo đảm chạy được trong một số giây cụ thể.
8. Các kích thước cùng tồn tại giảm theo cấp số nhân: `n + n/2 + n/4 + ... < 2n`. Phải tính tổng các vùng nhớ thực có, thay vì nhân độ sâu với kích thước khung lớn nhất.

Một phân tích tốt luôn chỉ ra công việc được đếm ở đâu. Khi bạn viết được tổng số lượt, cây lời gọi hoặc số thao tác trên cấu trúc dữ liệu, kết luận về thời gian và bộ nhớ trở thành điều có thể kiểm tra, thay vì một nhãn độ phức tạp được đoán từ hình thức mã nguồn.