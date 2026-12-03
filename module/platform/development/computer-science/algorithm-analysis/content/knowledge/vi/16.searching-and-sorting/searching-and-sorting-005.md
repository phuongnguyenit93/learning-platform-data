# Sắp xếp chọn và số phép so sánh không phụ thuộc nhiều vào thứ tự

Sắp xếp chọn (Selection Sort) là thuật toán sắp xếp tại chỗ. Ở mỗi lượt, thuật toán tìm phần tử nhỏ nhất trong đoạn chưa sắp xếp rồi đưa phần tử đó về đầu đoạn. Sau mỗi lượt, một vị trí được cố định đúng thứ tự.

Đặc điểm quan trọng của Selection Sort chuẩn là số phép so sánh khóa chỉ phụ thuộc vào kích thước mảng. Dù đầu vào đã tăng dần, giảm dần hay lộn xộn, với n phần tử thuật toán vẫn thực hiện chính xác:

**C(n) = (n - 1) + (n - 2) + ... + 2 + 1 = n(n - 1) / 2**

Kết quả của phép so sánh có thể làm thay đổi phần tử được chọn và vị trí hoán đổi, nhưng không làm thay đổi số phần tử mà vòng trong phải kiểm tra.

Trong module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, Selection Sort là ví dụ hữu ích để phân biệt số phép so sánh với số lần hoán đổi, số lần ghi và tính thích nghi. Bài học này trình bày thuật toán, chứng minh công thức đếm, phân tích thời gian và bộ nhớ, cùng các giới hạn khi áp dụng.

## 1. Ý tưởng và cấu trúc thuật toán

Giả sử cần sắp xếp mảng tăng dần. Ta chia mảng thành hai vùng:

- **Prefix đã sắp xếp:** các phần tử đầu mảng đã ở đúng vị trí cuối cùng.
- **Suffix chưa sắp xếp:** các phần tử còn lại cần được xử lý.

Ban đầu prefix rỗng và toàn bộ mảng là suffix.

Ở lượt i:

1. Đặt min_index = i, xem phần tử tại i là nhỏ nhất tạm thời.
2. Duyệt các vị trí từ i + 1 đến n - 1.
3. Nếu gặp phần tử nhỏ hơn ứng viên hiện tại, cập nhật min_index.
4. Sau khi quét hết suffix, đổi phần tử nhỏ nhất tìm được với phần tử tại i, nếu hai vị trí khác nhau.

Sau lượt i, A[i] là phần tử nhỏ nhất trong suffix cũ. Nó có thể được cố định và không cần xem xét lại.

### Minh họa

Với mảng [29, 10, 14, 37, 13]:

| Lượt | Suffix trước lượt | Phần tử nhỏ nhất | Mảng sau lượt |
|---:|---|---:|---|
| 0 | [29, 10, 14, 37, 13] | 10 | [10, 29, 14, 37, 13] |
| 1 | [29, 14, 37, 13] | 13 | [10, 13, 14, 37, 29] |
| 2 | [14, 37, 29] | 14 | [10, 13, 14, 37, 29] |
| 3 | [37, 29] | 29 | [10, 13, 14, 29, 37] |

Sau bốn lượt, bốn phần tử đầu đã ở đúng vị trí; phần tử cuối tự động đúng vị trí.

## 2. Mã giả

~~~python
def selection_sort(values):
    n = len(values)

    for i in range(n - 1):
        min_index = i

        for j in range(i + 1, n):
            if values[j] < values[min_index]:
                min_index = j

        if min_index != i:
            values[i], values[min_index] = values[min_index], values[i]

    return values
~~~

Vòng ngoài chọn vị trí sẽ được cố định. Vòng trong tìm phần tử nhỏ nhất của suffix. Biến min_index lưu vị trí của ứng viên nhỏ nhất.

Nếu muốn sắp xếp giảm dần, chỉ cần tìm phần tử lớn nhất thay vì nhỏ nhất. Số lượt và số phép so sánh vẫn giữ nguyên.

## 3. Đếm số phép so sánh khóa

Ở lượt đầu, thuật toán tìm phần tử nhỏ nhất trong n phần tử. Nó giữ một ứng viên ban đầu và so sánh với n - 1 phần tử còn lại, nên có n - 1 phép so sánh khóa.

Sau lượt đầu, suffix còn n - 1 phần tử. Lượt tiếp theo cần n - 2 phép so sánh. Quá trình tiếp tục cho đến suffix có hai phần tử, cần một phép so sánh.

| Lượt i, bắt đầu từ 0 | Số phần tử trong suffix | Số phép so sánh khóa |
|---:|---:|---:|
| 0 | n | n - 1 |
| 1 | n - 1 | n - 2 |
| 2 | n - 2 | n - 3 |
| ... | ... | ... |
| n - 2 | 2 | 1 |

Do đó:

**C(n) = Σ(k = 1 đến n - 1) k = n(n - 1) / 2**

Với n = 0 hoặc n = 1, không có phép so sánh khóa.

### Vì sao thứ tự đầu vào không ảnh hưởng?

Hai vòng lặp được điều khiển bởi chỉ số và kích thước suffix. Vòng trong luôn duyệt đến cuối suffix, kể cả khi ứng viên nhỏ nhất hiện tại đã đúng vị trí. Kết quả so sánh chỉ thay đổi min_index, không làm vòng lặp bỏ qua phần tử nào.

Ví dụ với n = 5, mọi thứ tự đầu vào đều có 4 + 3 + 2 + 1 = 10 phép so sánh khóa.

| Đầu vào | Số phép so sánh khóa |
|---|---:|
| [1, 2, 3, 4, 5] | 10 |
| [5, 4, 3, 2, 1] | 10 |
| [3, 1, 5, 2, 4] | 10 |
| [2, 2, 1, 3, 1] | 10 |

Mảng có thứ tự khác nhau nhưng mỗi lượt có cùng số phần tử cần quét.

## 4. Truy hồi và bậc tiệm cận

Số phép so sánh có thể được mô tả bằng truy hồi:

**C(n) = C(n - 1) + (n - 1), với C(1) = 0**

Khai triển truy hồi cho tổng:

**C(n) = n(n - 1) / 2 = (n² - n) / 2**

Số hạng bậc hai chi phối khi n lớn, vì vậy **C(n) = Θ(n²)**.

Đây là số đếm chính xác cho phép so sánh khóa trong phiên bản chuẩn. Nếu đếm thêm phép kiểm tra điều kiện vòng lặp, tăng chỉ số, gán biến hoặc kiểm tra có cần swap, con số chính xác sẽ khác, nhưng bậc thời gian vẫn là Θ(n²).

Cần ghi rõ đang đếm phép so sánh khóa hay mọi phép toán nguyên thủy. Công thức n(n - 1) / 2 không phải số lượng mọi lệnh CPU mà là số lần so sánh giữa các giá trị phần tử.

## 5. Best, average và worst case

Với Selection Sort chuẩn, số phép so sánh khóa trong ba trường hợp bằng nhau:

**C_best(n) = C_average(n) = C_worst(n) = n(n - 1) / 2**

| Thứ tự đầu vào | Số phép so sánh khóa | Thời gian |
|---|---:|---:|
| Đã tăng dần | n(n - 1) / 2 | Θ(n²) |
| Giảm dần | n(n - 1) / 2 | Θ(n²) |
| Ngẫu nhiên hoặc bất kỳ | n(n - 1) / 2 | Θ(n²) |

Selection Sort không có bước kiểm tra để dừng sớm khi nhận ra dữ liệu đã có thứ tự. Mỗi lượt vẫn phải quét toàn bộ suffix để xác nhận phần tử nhỏ nhất.

Điều này khác với các thuật toán thích nghi như Insertion Sort, vốn có thể tận dụng đầu vào đã gần sắp xếp để giảm số phép so sánh và dịch chuyển.

## 6. Số phép hoán đổi và số lần ghi

Số phép so sánh cố định, nhưng số lần hoán đổi thực sự có thể phụ thuộc vào thứ tự đầu vào.

Trong mã giả ở trên, chỉ swap khi min_index khác i:

~~~python
if min_index != i:
    values[i], values[min_index] = values[min_index], values[i]
~~~

- Nếu mảng đã tăng dần, phần tử nhỏ nhất ở mỗi suffix đã nằm ở đầu suffix. Không cần hoán đổi thực sự.
- Với đầu vào khác, nhiều lượt có thể cần hoán đổi.
- Có tối đa n - 1 lượt, nên số lần hoán đổi thực sự không vượt quá n - 1.

Nếu cài đặt luôn gọi swap ở mọi lượt, sẽ có đúng n - 1 lời gọi swap, kể cả khi hai vị trí giống nhau. Số phép ghi phụ thuộc cách triển khai thao tác swap và kiểu dữ liệu.

Selection Sort đôi khi hữu ích khi việc ghi hoặc di chuyển dữ liệu đắt, vì số lần hoán đổi bị chặn tuyến tính. Tuy nhiên, lợi thế này phải được cân nhắc cùng số phép so sánh bậc hai. Một swap của bản ghi lớn cũng có thể tốn nhiều chi phí hơn swap hai tham chiếu.

## 7. Bộ nhớ và tính tại chỗ

Selection Sort chỉ cần một số biến phụ như i, j và min_index. Nó không tạo mảng phụ tỷ lệ với số phần tử.

- Thời gian: Θ(n²).
- Bộ nhớ phụ: O(1).
- Số phép so sánh khóa: n(n - 1) / 2.
- Số lần swap thực sự: tối đa n - 1.

Thuật toán là in-place: dữ liệu được sắp xếp trực tiếp trong mảng đầu vào. Bộ nhớ phụ O(1) không có nghĩa dữ liệu đầu vào không chiếm bộ nhớ; mảng vẫn cần O(n) ô lưu trữ.

## 8. Chứng minh tính đúng đắn bằng bất biến

Bất biến của vòng ngoài:

> Trước khi bắt đầu lượt i, prefix A[0..i-1] chứa i phần tử nhỏ nhất của mảng và đã được sắp xếp tăng dần.

**Khởi tạo:** trước lượt đầu tiên, i = 0, prefix rỗng. Nó đã được sắp xếp và chứa 0 phần tử nhỏ nhất, nên bất biến đúng.

**Duy trì:** giả sử bất biến đúng trước lượt i. Vòng trong tìm phần tử nhỏ nhất của suffix A[i..n-1]. Sau khi đưa phần tử đó về A[i], prefix tăng thêm một phần tử nhỏ nhất của phần còn lại. Prefix mới vẫn có thứ tự và chứa i + 1 phần tử nhỏ nhất.

**Kết thúc:** sau n - 1 lượt, prefix chứa n - 1 phần tử nhỏ nhất theo thứ tự. Phần tử cuối còn lại phải lớn hơn hoặc bằng chúng. Toàn bộ mảng vì vậy đã được sắp xếp.

## 9. Tính ổn định

Thuật toán ổn định giữ nguyên thứ tự tương đối của các phần tử có khóa bằng nhau.

Selection Sort chuẩn không ổn định. Xét các bản ghi:

[(2, A), (2, B), (1, C)]

Ở lượt đầu, thuật toán chọn (1, C) và hoán đổi với phần tử đầu:

[(1, C), (2, B), (2, A)]

Hai bản ghi có khóa 2 đã đổi thứ tự tương đối.

Có thể tạo biến thể ổn định bằng cách lấy phần tử nhỏ nhất ra rồi dịch các phần tử nằm giữa sang phải thay vì hoán đổi trực tiếp. Tuy nhiên, một lượt có thể cần O(n) lần dịch chuyển và tổng số lần di chuyển có thể là O(n²). Tính ổn định vì vậy có thể làm thay đổi chi phí ghi.

## 10. Không thể dừng chỉ vì một lượt không swap

Một lượt không cần hoán đổi không chứng minh suffix đã được sắp xếp.

Ví dụ: [1, 3, 2, 4].

Ở lượt đầu, phần tử nhỏ nhất là 1 và đã ở đầu mảng nên không có swap. Nhưng suffix còn lại [3, 2, 4] vẫn chưa có thứ tự.

Vì vậy, không thể thêm quy tắc “nếu lượt này không swap thì dừng” vào Selection Sort chuẩn. Muốn dừng sớm phải có một phép kiểm tra khác chứng minh phần còn lại đã được sắp xếp; phép kiểm tra đó cũng có chi phí và tạo thành một biến thể riêng.

## 11. Phần tử trùng lặp

Phần tử trùng khóa không làm thay đổi số phép so sánh. Mỗi lượt vẫn duyệt hết suffix.

Ví dụ: [4, 2, 2, 1, 4].

Dùng < hay <= có thể làm thay đổi vị trí ứng viên được chọn khi có nhiều phần tử nhỏ nhất bằng nhau. Điều này có thể ảnh hưởng đến hoán đổi và thứ tự tương đối của các phần tử trùng khóa, nhưng không ảnh hưởng đến số lần vòng trong chạy.

## 12. So sánh với các thuật toán sắp xếp khác

| Thuật toán | Best case | Average case | Worst case | Bộ nhớ phụ điển hình |
|---|---:|---:|---:|---:|
| Selection Sort | Θ(n²) | Θ(n²) | Θ(n²) | O(1) |
| Insertion Sort | Θ(n) | Θ(n²) | Θ(n²) | O(1) |
| Bubble Sort có dừng sớm | Θ(n) | Θ(n²) | Θ(n²) | O(1) |
| Merge Sort | Θ(n log n) | Θ(n log n) | Θ(n log n) | O(n) với mảng thông thường |
| Heap Sort | Θ(n log n) | Θ(n log n) | Θ(n log n) | O(1) tại chỗ |

Bảng trên mô tả bậc thời gian và bộ nhớ điển hình. Nó không bao gồm mọi khác biệt về hằng số, cache locality, chi phí ghi hoặc cách cài đặt.

Selection Sort có thể phù hợp với mảng nhỏ, cần thuật toán đơn giản, bộ nhớ phụ hằng số hoặc muốn giới hạn số lần hoán đổi. Với dữ liệu lớn, số phép so sánh Θ(n²) thường khiến nó kém phù hợp hơn các thuật toán O(n log n).

## 13. Quy trình phân tích Selection Sort

Khi phân tích thuật toán:

1. Xác định phần dữ liệu chưa xử lý ở mỗi lượt.
2. Đếm số lượt ngoài: n - 1.
3. Đếm số phép so sánh của lượt i: n - i - 1.
4. Cộng các lượt để có n(n - 1) / 2.
5. Phân biệt số phép so sánh với số swap và số lần ghi.
6. Tính bộ nhớ phụ và xác định thuật toán có tại chỗ hay không.
7. Xác định best, average, worst case dựa trên cấu trúc vòng lặp.
8. Dùng bất biến để chứng minh tính đúng đắn.
9. Kiểm tra yêu cầu ổn định và đặc điểm workload trước khi lựa chọn.

## 14. Những nhầm lẫn thường gặp

- **Cho rằng đầu vào đã sắp xếp làm Selection Sort chạy tuyến tính:** số phép so sánh vẫn là n(n - 1) / 2.
- **Nhầm số phép so sánh với số swap:** số swap thay đổi theo đầu vào.
- **Cho rằng mọi lượt đều cần một swap thực sự:** phần tử nhỏ nhất có thể đã ở đúng vị trí.
- **Dừng sau một lượt không swap:** suffix vẫn có thể chưa được sắp xếp.
- **Đếm n phép so sánh ở mọi lượt:** suffix ngắn dần, nên số so sánh lần lượt là n - 1, n - 2, ..., 1.
- **Cho rằng Selection Sort ổn định:** hoán đổi trực tiếp có thể đổi thứ tự các phần tử bằng khóa.
- **Bỏ qua chi phí ghi:** ít swap có thể hữu ích trong một số mô hình lưu trữ.
- **Không nêu quy ước đếm:** công thức chính xác chỉ đếm phép so sánh khóa.

## 15. Tự kiểm tra

**Câu 1.** Selection Sort thực hiện bao nhiêu lượt ngoài với mảng có n phần tử?

Đáp án: n - 1 lượt.

**Câu 2.** Ở lượt i, đánh số từ 0, vòng trong thực hiện bao nhiêu phép so sánh khóa?

Đáp án: n - i - 1.

**Câu 3.** Số phép so sánh khóa chính xác là bao nhiêu?

Đáp án: n(n - 1) / 2.

**Câu 4.** Vì sao mảng tăng dần và giảm dần có cùng số phép so sánh?

Đáp án: số phần tử trong suffix của mỗi lượt chỉ phụ thuộc vào kích thước mảng và chỉ số lượt, không phụ thuộc kết quả so sánh.

**Câu 5.** Số lần hoán đổi thực sự có cố định không?

Đáp án: không. Nó phụ thuộc vào vị trí phần tử nhỏ nhất trong từng suffix và không vượt quá n - 1.

**Câu 6.** Selection Sort chuẩn có thích nghi với dữ liệu gần sắp xếp không?

Đáp án: không theo số phép so sánh; vẫn là Θ(n²).

**Câu 7.** Vì sao Selection Sort chuẩn không ổn định?

Đáp án: hoán đổi phần tử nhỏ nhất với đầu suffix có thể làm hai phần tử bằng khóa đổi thứ tự tương đối.

**Câu 8.** Nếu một lượt không cần swap, có thể kết luận mảng đã sắp xếp không?

Đáp án: không; suffix còn lại có thể vẫn chưa có thứ tự.

## 16. Kết nối với phân tích thuật toán

Selection Sort cho thấy thứ tự đầu vào không phải lúc nào cũng làm thay đổi số phép so sánh. Vì mỗi lượt phải tìm cực trị trên toàn bộ suffix còn lại, tổng số phép so sánh khóa luôn là n(n - 1) / 2, bất kể mảng ban đầu có thứ tự như thế nào.

Tuy nhiên, số phép so sánh không phải chi phí duy nhất. Số lần hoán đổi, số lần ghi, tính ổn định, bộ nhớ phụ và khả năng tận dụng dữ liệu có thứ tự đều ảnh hưởng đến lựa chọn thuật toán. Khi phân tích, hãy xác định chính xác đại lượng đang đếm, chứng minh số lần lặp từ cấu trúc vòng lặp và đánh giá riêng các chi phí phụ thuộc dữ liệu.
