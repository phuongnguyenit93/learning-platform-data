# Thiết lập bất biến và chứng minh bất biến được duy trì

Một chương trình có thể thay đổi nhiều biến sau mỗi lần lặp, nhưng vẫn phải giữ một số quan hệ đúng để các bước tiếp theo có ý nghĩa. Quan hệ đó được gọi là **bất biến**. Bất biến giúp nối ý tưởng thuật toán với trạng thái thực của chương trình: biến đang lưu điều gì, phần dữ liệu nào đã được xử lý và những khả năng nào vẫn còn cần xét.

Trong lập trình thi đấu, viết được bất biến rõ ràng giúp bạn kiểm tra tính đúng trước khi nộp, chọn các ca thử có mục tiêu và sửa lỗi ở đúng bước cập nhật. Chạy đúng ví dụ mẫu chỉ là một quan sát trên vài đầu vào; chứng minh bất biến nhằm giải thích vì sao thuật toán xử lý đúng mọi đầu vào thỏa các điều kiện của đề.

## 1. Bất biến là một phát biểu có vị trí xác định

Xét thuật toán tính tổng một dãy:

```text
sum = 0
Với i từ 0 đến n − 1:
    sum = sum + a[i]
```

Một bất biến phù hợp là:

> Trước khi xử lý phần tử ở chỉ số `i`, `sum` bằng tổng của đúng `i` phần tử đầu: `a[0]` đến `a[i - 1]`.

Phát biểu này có hai thành phần quan trọng:

- **Nội dung:** `sum` tương ứng với phần nào của dữ liệu.
- **Vị trí:** phát biểu được xét trước khi xử lý phần tử `i`.

Nếu chỉ nói “`sum` là tổng các phần tử”, bạn chưa chỉ rõ những phần tử nào. Nếu chuyển vị trí phát biểu sang sau câu lệnh cộng, công thức phải đổi thành tổng `i + 1` phần tử đầu.

Bất biến không nhất thiết là giá trị không đổi. Trong ví dụ, `sum` thay đổi, nhưng quan hệ giữa `sum`, `i` và phần đầu dãy vẫn đúng qua các vòng lặp.

## 2. Phân biệt tiền điều kiện, bất biến và hậu điều kiện

| Khái niệm | Thời điểm hoặc phạm vi | Ví dụ |
| --- | --- | --- |
| Tiền điều kiện | Điều được yêu cầu đúng trước khi thuật toán bắt đầu | Dãy đã sắp xếp không giảm |
| Bất biến | Quan hệ được duy trì tại các vị trí xác định trong quá trình chạy | Mọi vị trí nhỏ hơn `left` đã bị loại đúng |
| Hậu điều kiện | Điều cần đúng khi thuật toán kết thúc | Vị trí trả về là vị trí đầu tiên có giá trị không nhỏ hơn `x` |

Tiền điều kiện thường lấy từ đề bài hoặc từ bước xử lý trước đó. Bất biến phải được chính thuật toán thiết lập và duy trì. Hậu điều kiện là mục tiêu cuối cùng.

Ví dụ, đề bảo đảm dãy không âm. Điều đó không tự bảo đảm biến tổng cửa sổ của chương trình chính xác. Quan hệ “biến tổng bằng tổng các phần tử trong cửa sổ hiện tại” là trách nhiệm của cài đặt.

Một chứng minh đúng thường có dạng:

```text
Tiền điều kiện
    → khởi tạo được bất biến
    → mỗi bước giữ được bất biến
    → bất biến kết hợp điều kiện dừng cho hậu điều kiện
```

Ngoài ra, cần chứng minh chương trình thực sự dừng để có tính đúng đầy đủ.

## 3. Ba bước chứng minh bất biến

### 3.1. Khởi tạo

Chứng minh phát biểu đúng trước lần lặp đầu tiên.

Với bài tính tổng, ban đầu `i = 0` và `sum = 0`. Tổng của không phần tử được quy ước bằng `0`, nên bất biến đúng.

Nếu bước này không đúng, không thể dùng lập luận duy trì để suy rằng bất biến sẽ trở nên đúng về sau. Duy trì chỉ nói rằng “nếu đang đúng thì sau bước tiếp theo vẫn đúng”.

### 3.2. Duy trì

Giả sử bất biến đúng ở đầu một lượt và điều kiện vòng lặp còn thỏa. Chứng minh sau khi thực hiện thân vòng lặp và cập nhật biến điều khiển, bất biến đúng ở đầu lượt tiếp theo.

Với bài tính tổng:

```text
Trước bước: sum = a[0] + ... + a[i − 1]
Sau cộng:   sum = a[0] + ... + a[i]
Sau tăng i: sum lại là tổng đúng i phần tử đầu theo chỉ số i mới
```

Điểm cần chứng minh là quan hệ được giữ qua **toàn bộ bước cập nhật**, không chỉ qua một câu lệnh thuận tiện trong thân vòng lặp.

### 3.3. Kết thúc và suy ra đáp án

Khi vòng lặp kết thúc, trong ví dụ ta có `i = n`. Thay vào bất biến, `sum` là tổng đúng `n` phần tử đầu, tức tổng toàn dãy.

Bất biến cần đủ mạnh để kết hợp với điều kiện dừng tạo ra yêu cầu cuối. Phát biểu “`sum` luôn là một số nguyên” có thể đúng nhưng quá yếu, vì không cho biết nó có bằng đáp án hay không.

## 4. Chứng minh dừng là một phần riêng

Bất biến không tự chứng minh chương trình sẽ dừng. Một vòng lặp không thay đổi trạng thái có thể giữ một bất biến mãi mãi.

Một cách chứng minh dừng thường gặp là chọn một **đại lượng tiến triển**:

- Có giá trị nguyên không âm trong khi vòng lặp hoạt động.
- Giảm nghiêm ngặt sau mỗi lượt.

Với vòng quét `i = 0..n - 1`, có thể dùng `n - i`. Với tìm kiếm trên đoạn nửa mở `[left, right)`, có thể dùng độ dài `right - left`.

Không thể có vô hạn lần giảm nghiêm ngặt của một số nguyên không âm. Từ đó suy ra vòng lặp dừng.

Một thuật toán đúng khi dừng được gọi là có tính đúng bộ phận theo cách nói thường dùng trong lý thuyết. Để khẳng định đúng đầy đủ, cần thêm việc nó dừng trên mọi đầu vào thuộc phạm vi đã xét.

Trong bài thi, cũng cần phân tích số bước dừng có phù hợp giới hạn thời gian không. “Chắc chắn dừng” và “dừng đủ nhanh” là hai yêu cầu khác nhau.

## 5. Cách tìm một bất biến hữu ích

Thường có thể bắt đầu từ câu hỏi: “Nếu dừng ngay tại đây, tôi đã biết chắc điều gì về phần việc đã làm?”

Một số mẫu phát biểu:

- **Phần đầu đã xử lý:** biến đáp án đúng cho `i` phần tử đầu.
- **Tập ứng viên:** đáp án thật vẫn nằm trong miền chưa bị loại.
- **Ý nghĩa cấu trúc:** mỗi phần tử trong hàng đợi hoặc ngăn xếp đại diện cho một trạng thái xác định.
- **Quan hệ giá trị:** tổng, tần suất hoặc số lượng đang lưu khớp với tập đối tượng hiện tại.
- **Tính khả thi:** cấu trúc đã dựng luôn thỏa một phần điều kiện của đáp án.
- **Tính tối ưu một phần:** trạng thái lưu giá trị tốt nhất trong một tập lựa chọn đã xử lý.

Một bất biến tốt cần ba đặc điểm:

1. Đúng lúc khởi tạo.
2. Có thể chứng minh qua từng nhánh cập nhật.
3. Đủ mạnh để suy ra đáp án khi kết thúc.

Nếu khó chứng minh duy trì, có thể thuật toán sai, bất biến sai hoặc vị trí đặt bất biến chưa phù hợp. Đừng mặc định chỉ cần viết lời giải thích dài hơn. Hãy thử một dữ liệu nhỏ và xem câu lệnh nào làm phát biểu không còn đúng.

## 6. Ví dụ 1: tìm phần tử lớn nhất

### 6.1. Đặc tả và thuật toán

Cho dãy số nguyên không rỗng, cần tìm giá trị lớn nhất. Giả sử `n ≥ 1`.

```text
best = a[0]
i = 1
Trong khi i < n:
    best = max(best, a[i])
    i = i + 1
```

### 6.2. Bất biến

Tại đầu mỗi lần kiểm tra điều kiện vòng lặp:

```text
1 ≤ i ≤ n
best = giá trị lớn nhất của a[0], ..., a[i − 1]
```

Phát biểu gồm cả phạm vi chỉ số và ý nghĩa biến đáp án. Phần phạm vi giúp kiểm tra tính hợp lệ của truy cập khi `i < n`.

### 6.3. Khởi tạo

Ban đầu `i = 1` và `best = a[0]`. Dãy chỉ gồm phần tử đầu có giá trị lớn nhất là chính phần tử đó. Điều kiện `n ≥ 1` bảo đảm truy cập `a[0]` hợp lệ.

### 6.4. Duy trì

Giả sử bất biến đúng và `i < n`. Giá trị lớn nhất của `i + 1` phần tử đầu bằng giá trị lớn hơn giữa:

- Giá trị lớn nhất của `i` phần tử đầu, đang là `best`.
- Phần tử mới `a[i]`.

Do đó, sau câu lệnh `best = max(best, a[i])`, biến `best` đã đúng cho `i + 1` phần tử. Tăng `i` thêm `1` khôi phục đúng dạng phát biểu của bất biến.

### 6.5. Kết thúc

Vòng lặp dừng với `i = n`. Theo bất biến, `best` là lớn nhất trong toàn dãy. Đại lượng `n - i` giảm một sau mỗi lượt, nên chương trình dừng.

Thời gian `O(n)`, bộ nhớ phụ `O(1)` nếu đã có dãy đầu vào. Nếu đọc lần lượt và chỉ giữ giá trị lớn nhất, không cần lưu cả dãy.

### 6.6. Phát hiện lỗi khởi tạo bằng bất biến

Nếu khởi tạo `best = 0`, phát biểu trên không đúng cho dãy chỉ có số âm. Với `[-7, -3, -9]`, chương trình có thể trả `0`, dù `0` không phải phần tử lớn nhất của dãy.

Vấn đề không phải số `0` luôn sai trong mọi thuật toán. Nó sai với ý nghĩa trạng thái đang chọn và miền đầu vào cho phép số âm. Nếu đề bảo đảm mọi phần tử không âm, một cách khởi tạo khác có thể vẫn đúng, nhưng chứng minh phải dựa vào đúng bảo đảm đó.

## 7. Ví dụ 2: tìm biên bằng tìm kiếm nhị phân

### 7.1. Đặc tả

Cho dãy `a` đã sắp xếp không giảm và một giá trị `x`. Tìm vị trí đầu tiên có giá trị không nhỏ hơn `x`. Nếu mọi phần tử đều nhỏ hơn `x`, trả về `n`.

Đầu vào có thể có phần tử trùng nhau. Không giả định `x` xuất hiện. Cho phép `n = 0` trong ví dụ này.

Ta dùng hai biên `left = 0`, `right = n` và đoạn nửa mở `[left, right)`.

```cpp
int lower_bound_index(const std::vector<int>& a, int x) {
    int n = static_cast<int>(a.size());
    int left = 0;
    int right = n;

    while (left < right) {
        int mid = left + (right - left) / 2;
        if (a[mid] < x) {
            left = mid + 1;
        } else {
            right = mid;
        }
    }

    return left;
}
```

Đoạn mã cần header `vector`; giả sử kích thước dãy vừa kiểu `int` như ràng buộc bài đã chọn. Công thức tính `mid` tránh cộng trực tiếp hai biên, nhưng vẫn cần các hiệu và kiểu số nằm trong phạm vi hợp lệ.

### 7.2. Bất biến dạng phân vùng

Tại đầu mỗi lượt:

1. `0 ≤ left ≤ right ≤ n`.
2. Mọi vị trí `j < left` đều có `a[j] < x`.
3. Mọi vị trí `j ≥ right` trong dãy đều có `a[j] ≥ x`.

Những vị trí trong `[left, right)` là phần chưa được phân loại hoàn toàn. Bất biến không khẳng định đáp án nhất thiết là một phần tử nằm trong đoạn nửa mở này: đáp án có thể chính là biên `right`, kể cả `n`.

Đây là lý do phát biểu theo hai vùng đã biết thường rõ hơn câu “đáp án luôn nằm trong đoạn”, vốn dễ mơ hồ về việc có tính hai đầu hay không.

### 7.3. Khởi tạo

Với `left = 0`, không có vị trí hợp lệ nào nhỏ hơn `left`. Với `right = n`, cũng không có vị trí trong dãy nào lớn hơn hoặc bằng `right`. Hai điều kiện về vùng đã biết đúng vì các vùng ấy rỗng.

Điều kiện biên `0 ≤ left ≤ right ≤ n` cũng đúng, kể cả khi `n = 0`.

### 7.4. Duy trì ở nhánh `a[mid] < x`

Vì dãy không giảm, mọi vị trí không lớn hơn `mid` đều có giá trị không lớn hơn `a[mid]`, do đó đều nhỏ hơn `x`.

Khi đặt `left = mid + 1`, ta mở rộng vùng chắc chắn nhỏ hơn `x` đến hết `mid`. Vùng từ `right` trở đi không thay đổi nên vẫn thỏa điều kiện còn lại.

Do `left ≤ mid < right` trong một lượt đang chạy, biên mới vẫn không vượt `right`.

### 7.5. Duy trì ở nhánh `a[mid] ≥ x`

Vì dãy không giảm, mọi vị trí từ `mid` trở đi đều có giá trị không nhỏ hơn `a[mid]`, nên không nhỏ hơn `x`.

Khi đặt `right = mid`, vùng chắc chắn không nhỏ hơn `x` được mở rộng sang trái. Vùng trước `left` không đổi. Quan hệ các biên vẫn được giữ.

Lưu ý phải kiểm tra cả nhánh có dấu bằng. Nếu đề cần vị trí đầu tiên, khi gặp `a[mid] == x` không thể kết luận `mid` đã là đáp án, vì có thể còn một giá trị bằng `x` ở bên trái.

### 7.6. Dừng và suy ra kết quả

Đặt `length = right - left`. Khi vòng lặp còn chạy, `length > 0` và `left ≤ mid < right`.

- Nhánh thứ nhất làm `left` tăng ít nhất một.
- Nhánh thứ hai làm `right` giảm ít nhất một.

Vì vậy, độ dài là số nguyên không âm giảm nghiêm ngặt và vòng lặp dừng. Mỗi lượt còn thu hẹp miền theo tỉ lệ, nên số lượt là `O(log(n + 1))`.

Khi kết thúc, `left = right = p`. Theo bất biến:

```text
Mọi vị trí trước p đều nhỏ hơn x.
Mọi vị trí từ p trở đi đều không nhỏ hơn x.
```

Do đó, `p` là đúng vị trí cần tìm, hoặc là `n` nếu không có phần tử phù hợp. Bộ nhớ phụ của cách lặp là `O(1)`.

### 7.7. Những lỗi được bất biến làm rõ

Nếu viết `left = mid` ở nhánh thứ nhất, với đoạn chỉ còn một phần tử ta có thể có `mid = left`, khiến độ dài không giảm và vòng lặp không dừng.

Nếu viết `right = mid - 1` nhưng vẫn giữ nguyên bất biến và quy ước nửa mở, bạn có thể loại mất vị trí `mid` đang là ứng viên đầu tiên phù hợp. Một quy ước đoạn đóng có thể dùng công thức khác, nhưng không được trộn các công thức của hai quy ước mà không xây lại chứng minh.

## 8. Ví dụ 3: bất biến cửa sổ và bất biến đáp án

### 8.1. Bài toán

Cho dãy `n` số nguyên không âm và giới hạn `S ≥ 0`. Tìm độ dài lớn nhất của đoạn con liên tiếp có tổng không vượt quá `S`. Nếu không có đoạn không rỗng hợp lệ, trả `0`.

Giả sử `n ≤ 200000`, `a[i] ≤ 10^9`, và dùng kiểu số đủ cho tổng dãy. Thuật toán mở rộng đầu phải, rồi bỏ các phần tử bên trái khi tổng quá lớn:

```text
left = 0, sum = 0, best = 0
Với right từ 0 đến n − 1:
    sum += a[right]
    Trong khi sum > S:
        sum -= a[left]
        left += 1
    best = max(best, right − left + 1)
```

### 8.2. Có nhiều quan hệ cần được giữ

Sau khi vòng lặp thu hẹp cửa sổ kết thúc và trước khi cập nhật `best`, các quan hệ quan trọng là:

1. `0 ≤ left ≤ right + 1`.
2. `sum` bằng tổng các phần tử trong cửa sổ `[left, right]`; nếu cửa sổ rỗng thì tổng bằng `0`.
3. `sum ≤ S`.
4. Mọi đoạn kết thúc ở `right` và bắt đầu trước `left` đều có tổng lớn hơn `S`.

Từ 2 và 3, cửa sổ hiện tại hợp lệ. Từ 4, không có đoạn hợp lệ dài hơn kết thúc tại `right`. Vì vậy, độ dài cửa sổ là lớn nhất cho đầu phải này.

Sau khi cập nhật `best`, ta giữ thêm bất biến về đáp án:

> `best` bằng độ dài lớn nhất của mọi đoạn hợp lệ có đầu phải không vượt quá `right`.

Chỉ chứng minh cửa sổ hợp lệ là chưa đủ để chứng minh tối ưu. Một thuật toán luôn giữ cửa sổ rỗng cũng hợp lệ nhưng không tìm được đoạn dài nhất. Điều kiện 4 và bất biến của `best` là những phần còn thiếu.

### 8.3. Vì sao những đầu trái đã bỏ vẫn không thể dùng lại?

Khi một đầu trái `l` bị bỏ, đoạn từ `l` đến đầu phải lúc đó có tổng vượt `S`. Các phần tử thêm vào bên phải sau này đều không âm, nên tổng của đoạn bắt đầu tại `l` không thể giảm xuống để trở nên hợp lệ.

Vì vậy, các đầu trái bị loại ở lượt trước vẫn bị loại đúng ở lượt sau. Đây là bước duy trì quan trọng dựa vào tiền điều kiện không âm.

Trong lượt hiện tại, mỗi lần vòng `while` bỏ một đầu trái, điều kiện `sum > S` chứng minh đoạn ứng với đầu trái đó đang không hợp lệ. Sau khi bỏ xong, mọi đầu trái nhỏ hơn `left` đều đã có lý do loại trừ.

### 8.4. Cập nhật tổng phải giữ đúng ý nghĩa cửa sổ

Trước khi tăng `left`, cần loại giá trị ở vị trí trái cũ khỏi tổng. Nếu đổi thứ tự một cách không tương đương:

```text
left += 1
sum -= a[left]
```

thì chương trình đang trừ phần tử khác. Biến `sum` không còn là tổng của cửa sổ, dù bản thân lập luận hai con trỏ vẫn đúng trên giấy.

Đây là cách bất biến giúp nối chứng minh với thứ tự câu lệnh cụ thể.

### 8.5. Kết thúc và tài nguyên

Sau khi xử lý `right = n - 1`, bất biến của `best` bao phủ mọi đoạn có đầu phải trong dãy, nên cho đáp án toàn cục.

Mỗi đầu phải tăng tối đa `n` lần. Đầu trái cũng chỉ tăng, tối đa `n` lần trong toàn bộ quá trình. Vòng `while` dừng chậm nhất khi cửa sổ rỗng, vì khi đó tổng là `0 ≤ S`. Tổng thời gian là `O(n)` nếu cập nhật tổng có chi phí hằng số.

Nếu lưu dãy, bộ nhớ là `O(n)` cho dữ liệu và `O(1)` cho các biến điều khiển. Tổng lớn nhất theo các cận nêu trên không vượt `2 × 10^14`, nên cần kiểu đủ rộng, chẳng hạn số nguyên có dấu 64 bit. Chứng minh toán học về tổng không ngăn cài đặt bằng kiểu quá nhỏ bị sai.

### 8.6. Phản ví dụ khi mất tiền điều kiện

Nếu cho phép số âm, với `a = [4, -1]` và `S = 3`, đoạn cả dãy có tổng `3`. Thuật toán đã bỏ phần tử `4` khi mới xét nó, nên không thể quay lại để tạo đoạn dài `2`.

Bước “đã loại thì mãi không hợp lệ” không còn đúng vì thêm `-1` có thể làm tổng giảm. Phản ví dụ chỉ ra chính xác chỗ chứng minh duy trì mất căn cứ. Nó là biến thể ngoài phạm vi bài không âm, không phải dữ liệu hợp lệ để bác bỏ lời giải trong phạm vi gốc.

## 9. Vòng lặp lồng nhau cần chọn đúng mức bất biến

Khi có vòng ngoài và vòng trong, thường cần hai bất biến khác nhau:

- Vòng ngoài mô tả tiến độ chung và trạng thái đã xử lý.
- Vòng trong mô tả công việc cục bộ để đưa trạng thái về dạng cần thiết.

Trong ví dụ cửa sổ:

- Vòng ngoài cần biết đáp án tốt nhất sau các đầu phải đã xét.
- Vòng trong cần biết tổng khớp cửa sổ và những đầu trái nào đã bị loại.
- Điều kiện `sum ≤ S` chỉ được thiết lập sau vòng trong, không nhất thiết đúng ngay sau lúc thêm phần tử mới.

Nếu đặt một phát biểu tại vị trí nó chưa được bảo đảm, chứng minh sẽ có vẻ mâu thuẫn dù thuật toán có thể đúng. Hãy ghi rõ “đầu vòng ngoài”, “đầu vòng trong” hoặc “sau khi thu hẹp xong”, thay vì dùng một câu “luôn luôn” cho mọi dòng mã.

Đối với một thuật toán có nhiều giai đoạn, trạng thái tạm thời giữa hai câu lệnh có thể chưa ở dạng chuẩn cuối giai đoạn. Điều cần chứng minh là mỗi bước hoàn chỉnh khôi phục được quan hệ mà giai đoạn tiếp theo cần.

## 10. Các bất biến đúng nhưng chưa đủ mạnh

Một số phát biểu nghe hợp lý nhưng không đủ để suy ra đáp án:

| Phát biểu yếu | Phần còn thiếu |
| --- | --- |
| `best` là một giá trị trong dãy | Chưa chứng minh không có giá trị nào lớn hơn |
| Cửa sổ hiện tại có tổng không vượt giới hạn | Chưa chứng minh đã xét khả năng dài nhất |
| Những phần tử đã lấy ra có thứ tự tăng | Chưa chứng minh không bỏ sót phần tử cần lấy trước |
| Đáp án vẫn đâu đó gần hai biên | Không xác định rõ miền còn lại và ý nghĩa hai biên |
| Biến đếm không âm | Chưa liên hệ với đối tượng cần đếm |

Cách làm mạnh hơn thường là thêm một mệnh đề bao phủ hoặc loại trừ:

- “Mọi phần tử đã xử lý đều không lớn hơn `best`.”
- “Mọi đầu trái nhỏ hơn `left` đã bị loại đúng.”
- “Mọi vị trí trước `left` không thể là vị trí cần tìm.”

Với bài tối ưu, thường cần cả hai phía: giá trị đang giữ đạt được bởi một phương án hợp lệ, và không có phương án thuộc phần đã xét tốt hơn nó.

## 11. Bất biến không thay thế kiểm tra cài đặt và tài nguyên

Một chứng minh thường bắt đầu trên mô hình số học và cấu trúc lý tưởng. Khi chuyển thành chương trình, cần kiểm tra thêm:

- Kiểu số có đủ cho cả kết quả và biểu thức trung gian không?
- Các chỉ số có nằm trong miền hợp lệ khi thực sự truy cập không?
- Thứ tự cập nhật có giữ đúng quan hệ đã chứng minh không?
- Giá trị rỗng, không tồn tại hoặc chưa tới được được biểu diễn thế nào?
- Mỗi test mới có khởi tạo lại các biến liên quan không?
- Chi phí vòng lặp và bộ nhớ có đáp ứng giới hạn không?

Ví dụ, bất biến tổng đúng trong toán học không cứu được phép cộng bị tràn trong kiểu số đang dùng. Bất biến của tìm kiếm nhị phân cũng dựa vào việc dãy thực sự có thứ tự theo quan hệ so sánh phù hợp.

Kiểm thử và chứng minh hỗ trợ nhau. Chứng minh giúp chọn ca biên có ý nghĩa; ca lỗi giúp phát hiện tiền đề thiếu, mệnh đề quá mạnh hoặc câu lệnh không khớp lập luận.

## 12. Dùng bất biến để tự tạo test và khoanh vùng lỗi

Với mỗi phần của bất biến, hãy tìm dữ liệu làm cho phần đó dễ bị vi phạm:

| Thành phần cần giữ | Ca thử phù hợp |
| --- | --- |
| Khởi tạo theo phần tử đầu | Dãy một phần tử, dãy toàn âm nếu được phép |
| Hai biên không giao sai | Dãy rỗng, một phần tử, đáp án ở đầu hoặc ở cuối |
| Xử lý dấu bằng | Nhiều giá trị trùng, giá trị đúng tại ngưỡng |
| Tổng khớp cửa sổ | Cửa sổ thu hẹp nhiều lần, cửa sổ trở thành rỗng |
| Đáp án bao phủ mọi phần đã xử lý | Đáp án tốt nhất nằm đầu, giữa hoặc cuối |
| Giá trị số học chính xác | Dữ liệu gần cận khiến tổng hoặc tích lớn |

Khi chương trình sai trên một ca nhỏ, có thể lập bảng trạng thái:

```text
Bước | Chỉ số | Các biến chính | Mệnh đề bất biến đúng hay sai?
```

Tìm thời điểm đầu tiên phát biểu bị sai thường hữu ích hơn chỉ nhìn đáp án cuối. Nếu phát biểu đã sai trước vòng lặp đầu tiên, xem khởi tạo. Nếu chỉ sai sau một nhánh, xem lý do và thứ tự cập nhật của nhánh đó. Nếu mọi bất biến đúng nhưng đáp án vẫn sai, kiểm tra xem bất biến có đủ mạnh và có thực sự kéo theo hậu điều kiện không.

Có thể thêm kiểm tra cục bộ cho các quan hệ dễ xác nhận trên dữ liệu nhỏ. Nếu việc kiểm tra lại tổng cửa sổ cần quét cả đoạn, nó sẽ làm chương trình tìm lỗi chậm hơn; không nên dùng thời gian của bản đó để đánh giá hiệu năng của bản chạy thi.

## 13. Một mẫu chứng minh ngắn để dùng khi giải bài

Bạn có thể viết theo khung sau:

```text
Tiền điều kiện:
    Những bảo đảm đầu vào và quy ước biểu diễn cần dùng.

Vị trí xét bất biến:
    Đầu lượt, cuối lượt hoặc sau một giai đoạn cụ thể.

Bất biến:
    Ý nghĩa các biến, phạm vi chỉ số và phần ứng viên còn lại.

Khởi tạo:
    Vì sao phát biểu đúng ở trạng thái ban đầu.

Duy trì:
    Xét từng nhánh cập nhật; chứng minh trạng thái mới khớp phát biểu.

Dừng:
    Đại lượng nguyên không âm nào tiến về điều kiện kết thúc.

Kết luận:
    Kết hợp bất biến với điều kiện dừng để suy ra yêu cầu đề.

Tài nguyên và cài đặt:
    Số bước, bộ nhớ, kiểu số và điều kiện truy cập quan trọng.
```

Không phải bài nào cũng cần một trang chứng minh. Với vòng quét đơn giản, vài câu rõ ràng đã đủ. Với thuật toán loại ứng viên, nhiều trạng thái hoặc có giả định đặc biệt, phần duy trì cần chi tiết hơn ở đúng bước dễ sai.

Tránh lặp lại mã bằng lời mà không nêu lý do. Câu “sau đó tăng `left`” chỉ kể hành động; câu “mọi đoạn bắt đầu ở vị trí vừa bỏ đều đã quá lớn và không thể giảm tổng khi kéo dài về sau” mới giải thích tính an toàn của hành động.

## 14. Bài tập tự kiểm tra

### Đề bài

**Bài 1 — Chọn vị trí.** Trong vòng tính tổng, phát biểu `sum` bằng tổng `a[0]` đến `a[i]` đúng trước hay sau câu lệnh cộng `a[i]`? Hãy viết bất biến tại đầu lượt mà không mơ hồ khi `i = 0`.

**Bài 2 — Khởi tạo.** Đề cho dãy không rỗng, có thể toàn số âm. Một thuật toán tìm giá trị nhỏ nhất khởi tạo `best = 0`. Bất biến “`best` là nhỏ nhất của phần đầu đã xử lý” có đúng ngay từ đầu không? Nêu một cách khởi tạo phù hợp.

**Bài 3 — Dừng.** Trong tìm kiếm nhị phân nửa mở, vì sao nhánh `left = mid` có thể làm chương trình không dừng? Tạo trường hợp chỉ có một vị trí chưa phân loại và chỉ ra độ dài không giảm.

**Bài 4 — Suy ra đáp án.** Với tìm kiếm vị trí đầu tiên không nhỏ hơn `x`, khi `left = right = p`, hai mệnh đề phân vùng cho biết điều gì về mọi chỉ số nhỏ hơn `p` và từ `p` trở đi? Vì sao vẫn đúng nếu `p = n`?

**Bài 5 — Bất biến quá yếu.** Trong bài tìm đoạn dài nhất có tổng không vượt `S`, phát biểu “cửa sổ hiện tại hợp lệ” chưa đủ ở đâu? Cần thêm điều gì để chứng minh độ dài là tốt nhất cho một đầu phải?

**Bài 6 — Tiền đề bị bỏ.** Vì sao dãy `[4, -1]` và `S = 3` làm hỏng lập luận loại đầu trái của thuật toán hai con trỏ không âm? Nó bác bỏ bước duy trì nào?

**Bài 7 — Kết nối với mã.** Một chương trình giữ tổng cửa sổ nhưng tăng `left` trước khi trừ `a[left]`. Hãy mô tả bằng ý nghĩa biến vì sao thứ tự đó có thể sai, thay vì chỉ nói “lệch một chỉ số”.

### Gợi ý tự đối chiếu

1. Phát biểu có `a[i]` đúng sau câu lệnh cộng, nếu trước đó biến tổng đúng. Tại đầu lượt, viết “`sum` bằng tổng của đúng `i` phần tử đầu”, với tổng của phần rỗng bằng `0`.
2. Không bảo đảm đúng. Có thể đặt `best = a[0]`, bắt đầu xử lý từ phần tử thứ hai và dùng tiền điều kiện `n ≥ 1`. Với bài tìm nhỏ nhất, `0` cũng có thể sai trên dãy toàn dương, chẳng hạn `[5, 7]`.
3. Với `left = 0`, `right = 1`, ta có `mid = 0`. Nếu nhánh giữ `left = mid`, trạng thái hai biên không đổi và vòng có thể lặp mãi. Cập nhật phải phù hợp với quy ước và loại được vị trí đã xác định.
4. Trước `p` đều nhỏ hơn `x`, từ `p` trở đi đều không nhỏ hơn `x`. Do đó `p` là vị trí đầu tiên phù hợp. Nếu `p = n`, phần từ `p` trở đi trong dãy rỗng và mọi phần tử thật đều nhỏ hơn `x`, đúng với trường hợp không có vị trí phù hợp.
5. Cửa sổ rỗng cũng hợp lệ nhưng không nhất thiết tối ưu. Cần chứng minh mọi đầu trái nhỏ hơn đầu trái hiện tại đều không hợp lệ cho đầu phải đó, rồi giữ đáp án tốt nhất qua mọi đầu phải đã xét.
6. Đoạn bắt đầu tại phần tử `4` ban đầu vượt giới hạn, nhưng thêm `-1` làm tổng trở lại `3`. Mệnh đề “đầu trái đã bị loại không thể trở thành hợp lệ khi mở rộng bên phải” không còn đúng.
7. Sau khi tăng chỉ số, `a[left]` trỏ đến phần tử trái mới, trong khi phần tử cần bỏ khỏi tổng là phần tử trái cũ. Tổng sau cập nhật không còn khớp với các phần tử mà hai biên đang mô tả.

Khi thiết lập bất biến, hãy xác định rõ trạng thái đang nói đến và điều kiện nào cần đúng tại đó. Chứng minh khởi tạo, duy trì, dừng và kết luận theo đúng các câu lệnh giúp biến một ý tưởng có vẻ hợp lý thành một lời giải có thể kiểm tra được trên toàn bộ miền đầu vào của bài.