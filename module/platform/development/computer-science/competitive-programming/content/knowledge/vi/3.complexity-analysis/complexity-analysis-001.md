# Phân tích thời gian và bộ nhớ theo kích thước đầu vào

Một thuật toán cần được đánh giá ở hai mặt: có tính đúng kết quả hay không, và có hoàn thành trong giới hạn tài nguyên của đề hay không. Phân tích độ phức tạp giúp dự đoán tài nguyên thay đổi thế nào khi đầu vào lớn lên, trước khi bạn dành thời gian cài đặt hoặc chờ một lần nộp bị quá thời gian.

Bài này trình bày cách xác định kích thước đầu vào, đếm công việc theo cấu trúc chương trình và ước lượng bộ nhớ đang được sử dụng đồng thời. Các kết luận đó là cơ sở chọn thuật toán, thiết kế ca kiểm thử lớn và điều tra phản hồi từ hệ thống chấm.

## 1. Kích thước đầu vào là gì?

Kích thước đầu vào không phải lúc nào cũng chỉ là một biến `n`. Hãy chọn những tham số thực sự làm quy mô dữ liệu hoặc số thao tác tăng lên.

| Loại bài | Tham số thường dùng |
|---|---|
| Duyệt một dãy | `n`: số phần tử |
| Xử lý truy vấn trên dãy | `n`: số phần tử, `q`: số truy vấn |
| Duyệt đồ thị | `n`: số đỉnh, `m`: số cạnh |
| Xử lý ma trận | `r`: số hàng, `c`: số cột |
| So khớp hai chuỗi | Độ dài của từng chuỗi |
| Nhiều bộ kiểm thử | Kích thước từng bộ và tổng kích thước nếu đề có giới hạn |

Ví dụ, duyệt tất cả ô của ma trận `r × c` có chi phí theo số ô là `r × c`. Gọi đó là `O(r)` chỉ đúng khi `c` được xem là một hằng số không thay đổi trong mô hình đang xét.

Độ lớn giá trị cũng có thể ảnh hưởng. Với một thuật toán chia một số nguyên dương `x` cho 2 cho tới khi bằng 0, số lần lặp phụ thuộc `log₂x`, không phụ thuộc số phần tử của một mảng.

Trong nhiều bài thi dùng kiểu số có kích thước cố định, phép cộng, so sánh và truy cập một ô mảng được coi là thao tác thời gian hằng số. Nếu làm việc với số nguyên nhiều chữ số, chuỗi hoặc đối tượng lớn, cần tính thêm chi phí xử lý chúng; phép cộng hai số tùy ý dài không tự là `O(1)` theo số chữ số.

## 2. Độ phức tạp thời gian mô tả quy mô công việc

Gọi `T(n)` là số bước theo một mô hình tính toán đã chọn. Ta thường không cần đếm chính xác từng câu lệnh máy; cần biết phần nào chi phối khi đầu vào tăng.

Ví dụ một chương trình cần khoảng `3n + 20` thao tác có mức tăng tuyến tính. Một chương trình cần `n² + 5n` thao tác có mức tăng bậc hai.

### 2.1. Ý nghĩa của ký hiệu O lớn

Nói `T(n) = O(f(n))` nghĩa là, từ một kích thước đủ lớn trở đi, `T(n)` bị chặn trên bởi một hằng số nhân với `f(n)`.

Ký hiệu này bỏ qua hệ số hằng và các số hạng bậc thấp để làm rõ tốc độ tăng. Chẳng hạn:

```text
3n + 20       → O(n)
n² + 5n + 7   → O(n²)
n log n + n   → O(n log n), với n đủ lớn
```

Một hàm tuyến tính cũng có thể bị chặn trên bởi `O(n²)`, nhưng đó là mô tả kém chặt. Trong thực hành, nên đưa ra chặn trên phù hợp và đủ sát để đánh giá thuật toán.

Khi viết `Θ(f(n))`, ta mô tả một mức tăng được chặn cả trên lẫn dưới bởi các bội hằng số của `f(n)`, khi kích thước đủ lớn. Không cần dùng ký hiệu này trong mọi lời giải, nhưng nên hiểu rằng “có chặn trên bậc hai” và “thực sự tăng theo bậc hai” là hai khẳng định khác nhau.

### 2.2. O lớn không đồng nghĩa trường hợp xấu nhất

Cần nêu mình đang phân tích loại trường hợp nào:

- **Tốt nhất:** đầu vào khiến chương trình thực hiện ít việc nhất với cùng kích thước.
- **Xấu nhất:** đầu vào khiến chương trình thực hiện nhiều việc nhất với cùng kích thước.
- **Trung bình:** chi phí kỳ vọng theo một phân bố đầu vào hoặc giả định được nêu rõ.
- **Khấu hao:** chi phí bình quân trên một chuỗi thao tác, có tính cả những thao tác thỉnh thoảng đắt.

Ví dụ tìm kiếm tuần tự có thể tìm thấy phần tử ngay đầu dãy trong `O(1)` thời gian ở trường hợp tốt nhất, nhưng cần `O(n)` ở trường hợp xấu nhất. Khi kiểm tra một giới hạn thời gian cứng, chỉ dựa vào trường hợp tốt nhất thường không đủ.

Nếu một cấu trúc có chi phí trung bình tốt, phải hiểu giả định của kết luận đó. Không tự coi chi phí trung bình là bảo đảm xấu nhất cho mọi dữ liệu.

## 3. Đếm công việc theo cấu trúc điều khiển

### 3.1. Một vòng lặp tuyến tính

```cpp
for (int i = 0; i < n; ++i) {
    sum += a[i];
}
```

Nếu thân vòng lặp là `O(1)`, có `n` lượt nên thời gian là `O(n)`.

Điều kiện “thân vòng lặp là `O(1)`” cần được kiểm tra. Một lời gọi hàm viết gọn trong một dòng vẫn có thể duyệt cả mảng.

### 3.2. Các phần chạy lần lượt: cộng chi phí

```text
đọc n phần tử             O(n)
sắp xếp                  O(n log n)
in n phần tử             O(n)
```

Tổng là `O(n + n log n + n) = O(n log n)`. Không nhân các độ phức tạp chỉ vì chúng nằm trong cùng một chương trình.

Hệ số vẫn có ý nghĩa khi đo thực tế. Hai lần sắp xếp và một lần sắp xếp đều có thể là `O(n log n)`, nhưng không có nghĩa chúng chạy cùng thời gian.

### 3.3. Hai vòng lặp lồng nhau: đếm tổng số lượt thân trong

```cpp
for (int i = 0; i < n; ++i) {
    for (int j = 0; j < m; ++j) {
        process(i, j);  // giả sử O(1)
    }
}
```

Có `n × m` lượt xử lý, nên thời gian là `O(nm)`. Chỉ được viết `O(n²)` nếu có quan hệ phù hợp, chẳng hạn `m = n`.

Với vòng lặp dạng tam giác:

```cpp
for (int i = 0; i < n; ++i) {
    for (int j = i + 1; j < n; ++j) {
        process(i, j);  // giả sử O(1)
    }
}
```

Tổng số lượt là:

```text
(n - 1) + (n - 2) + ... + 1 = n(n - 1) / 2
```

Dù chỉ xét một nửa các cặp có thứ tự, mức tăng vẫn là bậc hai.

### 3.4. Biến thay đổi theo cấp số nhân

```cpp
for (long long step = 1; step < n; step *= 2) {
    process(step);  // giả sử O(1)
}
```

Các giá trị lần lượt là `1, 2, 4, 8, ...`. Số lần tăng gấp đôi cần để tới `n` có bậc `log n`, nên thời gian là `O(log n)`.

Kết luận này giả sử phép nhân không tràn kiểu số và vòng lặp có điều kiện kết thúc đúng theo miền dữ liệu. Khi viết mã thật, phải chọn kiểu và điều kiện phù hợp với giới hạn.

Nếu mỗi lượt còn duyệt `n` phần tử, tổng chi phí trở thành `O(n log n)`, không phải `O(log n)`.

### 3.5. Vòng lặp lồng nhau có thể vẫn tuyến tính

```text
right = 0
với left từ 0 đến n - 1:
    trong khi right < n và điều kiện còn đúng:
        right += 1
```

Nếu `right` không bị đặt lại hoặc lùi lại, nó chỉ tăng tối đa `n` lần trong toàn bộ quá trình. Vòng ngoài chạy `n` lần; tổng số lượt thân `while` không vượt `n`. Nếu kiểm tra điều kiện là `O(1)`, tổng thời gian là `O(n)`.

Không thể chỉ đếm số vòng lặp được thụt vào nhau. Cần xem biến thay đổi ra sao và đếm tổng số lần một thao tác thực sự xảy ra.

Ngược lại, nếu đặt `right = left` ở mỗi lượt rồi cho nó chạy đến cuối dãy, tổng có thể trở lại bậc hai.

## 4. Nhìn vào chi phí ẩn trong câu lệnh

Một câu lệnh ở mã nguồn không nhất thiết tương ứng một thao tác hằng số.

| Thao tác | Điều cần xem xét |
|---|---|
| Sao chép một mảng dài `n` | Thường cần xử lý `n` phần tử, không phải `O(1)` |
| Tìm một giá trị bằng cách duyệt dãy | Xấu nhất có thể xem toàn bộ dãy |
| Sắp xếp bằng thuật toán so sánh | Thường phân tích theo số phép so sánh, thường gặp mức `O(n log n)` với thuật toán phù hợp |
| Nối hoặc so sánh chuỗi | Chi phí có thể phụ thuộc độ dài và cách cài đặt |
| Tạo mảng và điền giá trị ban đầu | Phải tính cả số ô được khởi tạo |
| Gọi hàm đệ quy | Phải tính mọi lời gọi và công việc trong từng lời gọi |

Ví dụ, một hàm C++ nhận `vector<long long> a` theo giá trị có thể sao chép cả vector khi truyền một biến vào. Nhận `const vector<long long>& a` phù hợp khi hàm chỉ cần đọc mà không tạo bản sao.

Với một chuỗi thao tác thêm cuối vào vector động, một lần thêm có thể phải cấp phát và chuyển nhiều phần tử khi tăng dung lượng. Theo mô hình tăng dung lượng phù hợp, chi phí thêm có thể là hằng số khấu hao, dù không phải mỗi lần thêm đều có chi phí hằng số ở trường hợp xấu nhất. Điều cần phân tích là chi phí của toàn bộ chuỗi thao tác đang dùng.

## 5. Phân tích bộ nhớ theo mức sử dụng đồng thời

Độ phức tạp bộ nhớ mô tả lượng lưu trữ cần dùng khi kích thước đầu vào tăng. Cần phân biệt:

- **Bộ nhớ tổng của chương trình theo mô hình đang xét:** gồm dữ liệu đầu vào được lưu và các cấu trúc khác.
- **Bộ nhớ phụ của thuật toán:** phần dùng thêm ngoài dữ liệu đầu vào đã có, theo quy ước được nêu rõ.

Ví dụ, hàm tính tổng của một vector bằng vài biến dùng `O(1)` bộ nhớ phụ. Nhưng chương trình đọc toàn bộ dãy vào vector vẫn dùng `O(n)` bộ nhớ để lưu dãy.

### 5.1. Các cấu trúc cùng tồn tại phải được cộng

Nếu cùng giữ một mảng `a` dài `n`, một bản sao `b` dài `n` và một mảng phụ dài `n`, chi phí là `O(3n) = O(n)`. Ký hiệu không đổi, nhưng số byte thực tế gần gấp ba phần dữ liệu của một mảng.

Nếu cấp phát một bảng `n × n`, số ô là `n²`, nên bộ nhớ là `O(n²)`, dù mã cấp phát chỉ có một câu lệnh.

### 5.2. Bộ nhớ không nhất thiết cộng qua mọi giai đoạn

Giả sử giai đoạn đầu dùng một mảng tạm `O(n)`, giải phóng nó, rồi giai đoạn sau dùng một mảng tạm `O(m)`. Nếu hai mảng thực sự không cùng tồn tại, phần tạm ở mức đỉnh là `O(max(n, m))`.

Nếu vẫn giữ mảng đầu khi tạo mảng sau, phải tính cả hai. Với độ phức tạp nhiều biến, `n + m` và `max(n, m)` cùng bậc trong trường hợp không âm, nhưng cách dữ liệu cùng tồn tại vẫn ảnh hưởng số byte ở đỉnh.

Đừng suy rằng gọi một thao tác “xóa” luôn trả bộ nhớ ngay cho môi trường chạy. Hành vi giữ dung lượng phụ thuộc cấu trúc và thao tác. Khi bộ nhớ sát giới hạn, cần kiểm tra cả khả năng giải phóng hoặc tái sử dụng thực tế.

### 5.3. Ngăn xếp đệ quy cũng dùng bộ nhớ

Một hàm có vài biến cục bộ nhưng gọi đệ quy sâu `n` mức có thể dùng `O(n)` bộ nhớ ngăn xếp. Cần phân biệt:

- Tổng số lời gọi qua toàn bộ thời gian chạy, ảnh hưởng thời gian.
- Số lời gọi đang hoạt động đồng thời, ảnh hưởng độ sâu ngăn xếp.

Ví dụ, một phép duyệt cây có thể có `n` lời gọi tổng cộng. Nếu cây là một đường dài, độ sâu có thể tới `n`; nếu cấu trúc cân bằng phù hợp, độ sâu có thể nhỏ hơn nhiều. Ngoài tổng giới hạn bộ nhớ, môi trường chạy còn có thể có hạn mức ngăn xếp riêng.

## 6. Từ ký hiệu đến ước lượng thực tế

Bảng dưới so sánh quy mô vài hàm thường gặp; cột `n log₂n` được làm tròn để dễ đọc.

| `n` | `n` | `n log₂n` | `n²` |
|---:|---:|---:|---:|
| 1 000 | 1 000 | Khoảng 10 000 | 1 000 000 |
| 100 000 | 100 000 | Khoảng 1 660 000 | 10 000 000 000 |
| 200 000 | 200 000 | Khoảng 3 520 000 | 40 000 000 000 |

Đây chưa phải số phép toán máy chính xác và chưa chuyển trực tiếp thành số giây. Một phép so sánh chuỗi dài có thể đắt hơn nhiều phép cộng số nguyên; truy cập bộ nhớ, cấp phát và vào/ra cũng có chi phí.

Vì vậy, không nên dùng một quy tắc cố định kiểu “một giây luôn xử lý được một số phép toán nhất định” cho mọi bài. Hãy kết hợp mức tăng, giới hạn của đề, đặc điểm thao tác và đo đạc trên dữ liệu đại diện.

### Ước lượng số byte

Nếu một phần tử chiếm `b` byte, mảng có `n` phần tử cần xấp xỉ `n × b` byte cho phần dữ liệu thuần, chưa gồm chi phí quản lý và bộ nhớ khác.

Ví dụ, trong môi trường mà `long long` chiếm 8 byte:

```text
200 000 phần tử → 1 600 000 byte cho phần dữ liệu
2 000 × 2 000 phần tử → 32 000 000 byte cho phần dữ liệu
```

Cần phân biệt đơn vị khi đối chiếu hạn mức: `1 MiB = 1 048 576 byte`, còn `1 MB` theo hệ thập phân là `1 000 000 byte`. Hãy đọc cách hệ thống quy định giới hạn, và chừa phần cho cấu trúc phụ thay vì chỉ tính mảng chính.

Các container có thể có dung lượng dự trữ, chi phí con trỏ hoặc đối tượng quản lý. Với ngôn ngữ và cấu trúc khác, kích thước thực tế có thể khác đáng kể so với một mảng số nguyên thuần.

## 7. Ví dụ hoàn chỉnh: tổng đoạn qua nhiều truy vấn

### 7.1. Đề bài

Cho dãy `n` số nguyên và `q` truy vấn. Mỗi truy vấn `l, r` yêu cầu tổng phần tử từ vị trí `l` đến vị trí `r`, tính cả hai đầu. Vị trí được đánh số từ 1.

```text
1 ≤ n, q ≤ 200 000
−10⁹ ≤ a[i] ≤ 10⁹
1 ≤ l ≤ r ≤ n
```

Đầu vào gồm `n q`, dãy `n` số, rồi `q` cặp truy vấn. Đầu ra gồm `q` dòng kết quả theo thứ tự truy vấn.

Ví dụ:

```text
Đầu vào
5 3
2 -1 4 -2 3
1 3
2 5
4 4

Đầu ra
5
4
-2
```

### 7.2. Cách trực tiếp

Lưu dãy. Với mỗi truy vấn, cộng từ `l` đến `r`.

- Đọc và lưu dãy: `O(n)`.
- Truy vấn thứ `j` có độ dài `len_j`: `O(len_j)`.
- Tổng thời gian: `O(n + q + Σlen_j)`, có chặn xấu nhất `O(n + nq)` khi mỗi đoạn dài tới `n`.
- Bộ nhớ: `O(n)` để lưu dãy, nếu đọc và xử lý từng truy vấn mà không giữ tất cả.

Với `n = q = 200 000`, có thể có 200 000 truy vấn cùng hỏi toàn bộ dãy. Khi đó, phần cộng lại có quy mô 40 tỉ lượt thêm. Việc thân vòng lặp rất ngắn không xóa được lượng công việc này.

### 7.3. Tránh cộng lại bằng tổng tiền tố

Đặt:

```text
prefix[0] = 0
prefix[i] = prefix[i - 1] + a[i]
```

Khi đó:

```text
sum(l, r) = prefix[r] - prefix[l - 1]
```

Phần tổng từ vị trí 1 đến `l - 1` xuất hiện trong cả hai vế tiền tố và bị trừ đi, còn lại đúng đoạn cần hỏi.

### 7.4. Cài đặt C++17

```cpp
#include <iostream>
#include <vector>
using namespace std;

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, q;
    cin >> n >> q;

    vector<long long> prefix(n + 1, 0);
    for (int i = 1; i <= n; ++i) {
        long long x;
        cin >> x;
        prefix[i] = prefix[i - 1] + x;
    }

    for (int query = 0; query < q; ++query) {
        int left, right;
        cin >> left >> right;
        cout << prefix[right] - prefix[left - 1] << '\n';
    }

    return 0;
}
```

### 7.5. Phân tích toàn bộ chương trình

| Phần | Thời gian | Bộ nhớ đáng chú ý |
|---|---|---|
| Tạo vector tiền tố | `O(n)` do khởi tạo các ô | `n + 1` phần tử |
| Đọc dãy và tạo tổng tiền tố | `O(n)` | Một biến đầu vào và vector đã có |
| Đọc, tính và in `q` kết quả | `O(q)` theo mô hình số có kích thước cố định | Không lưu toàn bộ truy vấn hoặc đáp án |
| Tổng | `O(n + q)` | `O(n)` |

Mã không tạo một mảng `a` riêng: mỗi phần tử được đọc vào biến `x` rồi dùng ngay. Nếu tạo thêm mảng `a`, độ phức tạp bộ nhớ vẫn là `O(n)` nhưng số byte sẽ tăng.

Độ lớn tổng có thể tới `2 × 10¹⁴`, nên `long long` được dùng cho các giá trị tiền tố theo giới hạn này. Số chỉ số và số truy vấn vẫn nằm trong miền của kiểu `int` ở môi trường thi thông thường có số nguyên 32 bit.

Với `n = 200 000` và phần tử 8 byte, phần dữ liệu của vector tiền tố cần `1 600 008` byte. Toàn bộ chương trình còn có các chi phí quản lý và bộ đệm thư viện.

Tối ưu này đổi cách tính mà vẫn giữ nguyên yêu cầu. Trong một bài có cập nhật giá trị sau mỗi truy vấn, công thức tiền tố tĩnh chưa đủ để bảo đảm xử lý nhanh; cần phân tích lại loại thao tác và thuật toán.

## 8. Nhiều bộ kiểm thử: thời gian cộng, bộ nhớ xét đỉnh

Gọi `n_i, q_i` là kích thước bộ thứ `i`. Nếu dùng cách tiền tố ở trên cho từng bộ, tổng thời gian là:

```text
O(T + Σn_i + Σq_i)
```

Nếu đề chặn tổng `n_i` và tổng `q_i`, hãy dùng các giới hạn tổng ấy. Không cần giả định mọi bộ đều đạt kích thước tối đa nếu điều đó vi phạm đề.

Nếu xử lý tuần tự và không giữ dữ liệu các bộ cũ, bộ nhớ của các vector có thể được giải phóng hoặc tái sử dụng để mức đỉnh theo quy mô dữ liệu là `O(max n_i)`. Nếu giữ vector của mọi bộ, mức lưu trữ có thể trở thành `O(Σn_i)`.

Kiểm tra cả phần khởi tạo: xóa một mảng theo hằng số `MAXN` ở mỗi bộ tạo thêm `O(T × MAXN)` thời gian, dù phần xử lý dữ liệu chỉ là tuyến tính theo tổng kích thước.

## 9. Dùng phân tích để thiết kế kiểm thử và đọc phản hồi

Sau khi dự đoán chi phí, hãy chọn dữ liệu có khả năng kích hoạt trường hợp xấu.

Với bài truy vấn tổng đoạn:

- `n` và `q` cùng lớn, mọi truy vấn là `[1, n]`, giúp bộc lộ cách cộng lại từng đoạn.
- `l = r`, `l = 1`, `r = n` giúp kiểm tra chỉ số và công thức.
- Nhiều phần tử gần `10⁹` hoặc `−10⁹` giúp kiểm tra kiểu số.
- Nếu có nhiều bộ, một bộ lớn theo sau bởi một bộ nhỏ giúp kiểm tra trạng thái và phạm vi dữ liệu.

Khi nhận quá thời gian, đối chiếu số lần lặp thực tế với phân tích: có một lời gọi tuyến tính nằm trong vòng lặp truy vấn không? Khi vượt bộ nhớ, kiểm tra cấu trúc nào cùng tồn tại ở đỉnh. Khi sai đáp án, tiếp tục kiểm tra tính đúng đắn và kiểu số; độ phức tạp phù hợp không chứng minh đáp án đúng.

Đo thời gian và bộ nhớ giúp kiểm chứng đặc điểm cài đặt, nhưng một vài lần chạy nhỏ không thay thế phân tích. Chương trình bậc hai có thể chạy rất nhanh ở `n = 100` rồi tăng chi phí mạnh khi `n` lớn hơn nhiều.

## 10. Các lỗi phân tích thường gặp

| Lỗi | Cách sửa |
|---|---|
| Đếm số dòng mã thay cho số lần thực hiện | Xem mỗi dòng chạy bao nhiêu lần và thao tác bên trong có chi phí gì |
| Thấy hai vòng lặp lồng nhau là kết luận bậc hai | Đếm tổng lượt theo diễn biến của các chỉ số |
| Bỏ qua số truy vấn hoặc số cạnh | Giữ các tham số độc lập tới khi có quan hệ rõ ràng từ đề |
| Chỉ phân tích phần thuật toán chính | Tính cả đọc/ghi, cấp phát, khởi tạo, sao chép và dọn trạng thái |
| Gọi bộ nhớ phụ `O(1)` rồi kết luận chương trình chỉ dùng `O(1)` | Tính cả dữ liệu đầu vào được lưu; nêu rõ quy ước |
| Bỏ qua ngăn xếp đệ quy | Tính độ sâu lời gọi và dữ liệu đang tồn tại ở mỗi mức |
| Coi cùng ký hiệu O là cùng tốc độ | Xem thêm hệ số, kiểu thao tác, ngôn ngữ và đo thực tế khi cần |
| Dùng ca dễ để kết luận trường hợp xấu nhất | Tạo dữ liệu hợp lệ khiến công việc đạt quy mô lớn nhất |

## 11. Tự kiểm tra

1. Một chương trình duyệt `n` phần tử rồi duyệt `m` phần tử, mỗi lượt là hằng số. Thời gian là `O(n + m)` hay `O(nm)`?
2. Một vòng ngoài chạy `n` lần, mỗi lần sao chép vector dài `n`. Phần sao chép có tổng chi phí gì?
3. Hai con trỏ chỉ tăng và mỗi con trỏ tăng tối đa `n` lần. Vì sao phần di chuyển có thể là tuyến tính dù có `while` bên trong `for`?
4. Hàm nhận một mảng có sẵn, tính tổng bằng vài biến. Bộ nhớ phụ của hàm là gì? Nếu chương trình còn phải lưu mảng, bộ nhớ tổng theo `n` là gì?
5. Một thuật toán có tổng cộng `n` lời gọi đệ quy. Có đủ thông tin để kết luận độ sâu ngăn xếp là `n` không?
6. Cách tiền tố dùng `O(n + q)` thời gian có đồng nghĩa chắc chắn đúng và chắc chắn được chấp nhận không?

### Gợi ý đối chiếu

1. `O(n + m)` vì hai phần chạy lần lượt.
2. `O(n²)` vì có `n` lần sao chép, mỗi lần xử lý `n` phần tử.
3. Các lần chạy thân `while` cộng lại bị chặn bởi số lần con trỏ có thể tăng, không phải mỗi lượt ngoài đều tạo lại `n` bước.
4. Hàm dùng `O(1)` bộ nhớ phụ; chương trình lưu mảng dùng `O(n)` bộ nhớ cho phần dữ liệu đó.
5. Chưa đủ. Cần biết số lời gọi đang hoạt động đồng thời, tức cấu trúc và độ sâu đệ quy.
6. Không. Cần chứng minh đúng, cài đặt đúng, dùng kiểu số phù hợp, tuân thủ vào/ra và đáp ứng giới hạn thực tế của đề.

## 12. Phiếu phân tích một lời giải

Trước khi nộp bài, thử hoàn thành:

```text
Các tham số kích thước đầu vào:
Loại trường hợp đang phân tích:
Chi phí của từng phần chạy lần lượt:
Tổng số lượt của các vòng lặp quan trọng:
Các thao tác có chi phí ẩn:
Tổng thời gian, gồm nhiều bộ nếu có:
Các cấu trúc dữ liệu cùng tồn tại:
Bộ nhớ phụ và bộ nhớ tổng theo quy ước đã nêu:
Độ sâu đệ quy nếu có:
Ước lượng quy mô ở giới hạn lớn nhất:
Ca kiểm thử để kiểm chứng dự đoán:
```

Bản phân tích cần đủ cụ thể để giải thích vì sao lời giải có thể xử lý giới hạn đã cho và phần nào đáng kiểm tra khi kết quả chấm không như dự kiến.