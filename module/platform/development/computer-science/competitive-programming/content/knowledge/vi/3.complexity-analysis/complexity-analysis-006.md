# Tính chi phí theo tổng kích thước của nhiều bộ kiểm thử

Một lời giải xử lý tốt một bộ dữ liệu chưa chắc xử lý được toàn bộ tệp đầu vào. Khi đề có nhiều bộ kiểm thử, hệ thống chấm thường chạy chương trình một lần để xử lý lần lượt tất cả các bộ nằm trong đầu vào đó. Thời gian được dùng cho mọi bộ, việc đọc dữ liệu, khởi tạo và in kết quả đều góp vào chi phí của lần chạy.

Để phân tích đúng, hãy viết tổng chi phí theo kích thước thực của từng bộ trước, rồi dùng các ràng buộc chung để chặn tổng ấy. Không nên mặc định lấy số bộ nhân với kích thước lớn nhất nếu đề còn cho một cận tổng chặt hơn. Cũng không được coi cận tổng là giấy phép để bỏ qua một bộ riêng lẻ rất lớn.

Bài học này giúp bạn chuyển các dòng như “tổng `n` qua mọi test không vượt quá `200000`” thành cận thời gian và bộ nhớ có thể đối chiếu với giới hạn của bài.

## 1. Phân biệt test trong đầu vào với dữ liệu ẩn của hệ thống chấm

Từ “test” có thể được dùng ở hai tầng:

- **Bộ dữ liệu trong đầu vào:** chương trình đọc số `t`, rồi giải `t` trường hợp trong cùng một lần chạy.
- **Tệp hoặc ca chấm của hệ thống:** hệ thống có thể chạy chương trình nhiều lần trên nhiều đầu vào ẩn.

Trong phân tích thuật toán, bạn phải đáp ứng giới hạn áp dụng cho một lần chạy theo cách hệ thống quy định. Nếu đề nói “tổng `n` của mọi test trong tệp không vượt quá `N`”, bạn có thể dùng cận đó cho lần chạy ấy. Không tự mở rộng nó thành cận cho tất cả tệp chấm của cả bài.

Tương tự, không tự nhân chi phí với số tệp ẩn mà bạn không biết. Hãy phân tích chương trình trên một đầu vào hợp lệ theo đặc tả, sau đó đọc cách áp dụng giới hạn thời gian nếu kỳ thi có quy tắc riêng.

Một ví dụ định dạng đầu vào nhiều bộ:

```text
3
4
1 2 3 4
2
7 8
5
9 1 9 1 9
```

Nếu mỗi bộ gồm một số `n` và `n` phần tử, ba kích thước lần lượt là `4`, `2`, `5`. Tổng số phần tử là `11`, không phải `3 × 5 = 15`. Tích `t × max(n)` là một cận trên, nhưng không mô tả chính xác lượng dữ liệu thực có.

## 2. Thiết lập ký hiệu trước khi tính

Gọi:

- `t`: số bộ dữ liệu trong một đầu vào.
- `n[i]`: kích thước bộ thứ `i`.
- `S = n[1] + n[2] + ... + n[t]`: tổng kích thước thực.
- `B`: cận trên kích thước một bộ, nếu đề cho `n[i] ≤ B`.
- `N`: cận tổng, nếu đề cho `S ≤ N`.

Nếu xử lý bộ thứ `i` mất `f(n[i])` thời gian, phần xử lý chính có tổng:

```text
T_main = f(n[1]) + f(n[2]) + ... + f(n[t])
```

Tổng chương trình còn có thể gồm:

```text
T_total = chi phí đọc dữ liệu
        + chi phí khởi tạo chung
        + tổng chi phí khởi tạo từng bộ
        + T_main
        + chi phí xuất kết quả
```

Không nhất thiết phải giữ mọi thành phần trong kết luận cuối nếu chúng bị một thành phần lớn hơn bao phủ. Nhưng phải liệt kê đủ trước khi rút gọn, đặc biệt khi chương trình xóa một mảng lớn sau mỗi bộ hoặc in một lượng kết quả rất lớn.

## 3. Khi chỉ có cận riêng từng bộ

Giả sử đề chỉ cho:

```text
t ≤ T
n[i] ≤ B
```

Không có cận tổng nào khác. Khi đó, toàn bộ `t` bộ đều có thể đạt kích thước `B` nếu các điều kiện còn lại cho phép.

| Chi phí một bộ | Cận tổng thông thường |
| --- | --- |
| `O(n[i])` | `O(tB)` |
| `O(n[i] log n[i])` | `O(tB log B)` với `B ≥ 2` |
| `O(n[i]²)` | `O(tB²)` |
| `O(2^n[i])` | `O(t × 2^B)` |

Ví dụ, có tối đa `100` bộ và mỗi bộ có tối đa `2000` phần tử. Một thuật toán bậc hai có thể phải xử lý lượng công việc cỡ:

```text
100 × 2000² = 400000000
```

Đây là số đơn vị theo mô hình `n²`, chưa phải số giây hoặc số phép máy chính xác. Cần xem cấu trúc vòng lặp, thao tác trong mỗi bước, ngôn ngữ và môi trường chạy.

Nếu bạn chỉ đánh giá `2000²` cho một bộ rồi kết luận chương trình đủ nhanh, bạn đã bỏ qua việc số bộ cũng có thể lớn.

## 4. Khi có cận tổng: thuật toán tuyến tính

Nếu mỗi bộ mất `O(n[i])`, tổng phần xử lý là:

```text
Σ O(n[i]) = O(S)
```

Với `S ≤ N`, ta có `O(N)` cho phần đó.

Tuy nhiên, mỗi bộ thường có ít nhất chi phí đọc tiêu đề, đặt vài biến và in một đáp án. Cận đầy đủ có thể là:

```text
O(t + S)
```

Nếu mọi `n[i] ≥ 1`, thì `t ≤ S`, nên có thể rút thành `O(S)`. Nếu bộ rỗng được phép và `n[i]` có thể bằng `0`, không được dùng quan hệ đó mà chưa kiểm tra. Một triệu bộ rỗng vẫn cần đọc một triệu tiêu đề dù tổng số phần tử bằng `0`.

### Ví dụ

Giả sử:

```text
t ≤ 10000
1 ≤ n[i] ≤ 200000
Σ n[i] ≤ 200000
```

Một thuật toán quét từng phần tử số lần hằng số có tổng `O(200000)` theo cận dữ liệu. Không cần lấy `10000 × 200000`, vì đầu vào đạt đồng thời cả hai mức lớn nhất theo cách đó sẽ vi phạm cận tổng.

Cận tổng không làm `t` biến mất một cách tùy ý. Nó cho phép rút gọn vì trong ví dụ này, mỗi bộ có ít nhất một phần tử.

## 5. Thuật toán `n log n` trên nhiều bộ

Giả sử mỗi bộ sắp xếp một dãy, rồi quét tuyến tính. Thời gian một bộ có thể viết là:

```text
O(n[i] log n[i] + n[i])
```

Để tránh vướng trường hợp `n[i] = 1`, có thể dùng biểu thức gọn:

```text
O(n[i] log(n[i] + 1))
```

Vì `n[i] ≤ S`, ta có:

```text
Σ n[i] log(n[i] + 1)
≤ Σ n[i] log(S + 1)
= S log(S + 1)
```

Do đó, với `S ≤ N`, tổng là `O(N log(N + 1))`. Khi `N ≥ 2`, thường được viết là `O(N log N)`.

Nếu còn có cận mỗi bộ `n[i] ≤ B`, có thể dùng:

```text
Σ n[i] log(n[i] + 1) ≤ S log(B + 1)
```

Cận `O(S log(B + 1))` thể hiện rõ hơn việc không bộ nào quá lớn.

### Ví dụ so sánh

Với tổng một trăm nghìn phần tử:

- Một bộ có một trăm nghìn phần tử phải sắp xếp một dãy lớn.
- Một nghìn bộ, mỗi bộ một trăm phần tử, sắp xếp nhiều dãy nhỏ.

Cả hai đều được chặn bởi `O(S log S)`, nhưng lượng công việc thực có thể khác nhau. Cận tổng là công cụ bảo đảm, không nhất thiết là một dự đoán sát về thời gian của mọi phân bố dữ liệu.

Không cần nối tất cả dãy thành một dãy chung rồi sắp xếp nếu mỗi bộ là một bài độc lập. Làm vậy còn có thể trộn dữ liệu giữa các đáp án và thay đổi bài toán.

## 6. Thuật toán bậc hai: cận tổng có ích nhưng chưa đủ để kết luận nhanh

Với chi phí `O(n[i]²)`, tổng là:

```text
O(Σ n[i]²)
```

Từ `Σ n[i] = S`, ta có:

```text
Σ n[i]² ≤ S²
```

Vì mọi kích thước không âm, bình phương tổng gồm tổng bình phương cộng các tích chéo không âm. Do đó, nếu chỉ biết `S ≤ N`, cận an toàn là `O(N²)`.

Đặc biệt, cận tổng `N = 200000` **không** tự làm một thuật toán bậc hai trở nên phù hợp. Một bộ duy nhất với `n = 200000` vẫn hợp lệ nếu không có cận riêng nhỏ hơn.

### 6.1. Kết hợp cận tổng với cận mỗi bộ

Nếu mỗi `n[i] ≤ B`, thì:

```text
n[i]² ≤ B × n[i]
Σ n[i]² ≤ B × S
```

Với `S ≤ N`, tổng được chặn bởi `O(BN)`. Cận này có thể tốt hơn nhiều so với `O(N²)` khi `B` nhỏ.

Ví dụ:

```text
Mỗi n[i] ≤ 500
Σ n[i] ≤ 200000
```

Khi đó:

```text
Σ n[i]² ≤ 500 × 200000 = 100000000
```

Nếu thuật toán duyệt đúng mọi cặp `j < k`, số lượt phần thân là:

```text
Σ n[i](n[i] − 1)/2
≤ (500 − 1) × 200000 / 2
= 49900000
```

Cận thứ hai dùng đúng miền chỉ số nên sát hơn việc chỉ viết `n²`. Dù vậy, gần năm mươi triệu lượt vẫn cần được đánh giá theo thao tác bên trong; không có một số giây chung cho mọi chương trình.

### 6.2. Phân bố nào làm tổng bình phương lớn?

Với tổng cố định và không có cận riêng, dồn phần tử vào một bộ lớn có xu hướng làm tổng bình phương lớn hơn chia đều thành nhiều bộ nhỏ:

```text
(a + b)² = a² + b² + 2ab ≥ a² + b²
```

Nếu có cận `B`, để làm tổng bình phương lớn, dữ liệu có thể dồn nhiều bộ sát `B` nhất có thể, rồi dùng một bộ cho phần còn lại. Đây là lý do nên tạo các test lớn sát cận riêng khi kiểm tra hiệu năng, thay vì chỉ tạo thật nhiều test rất nhỏ.

Nguyên tắc này áp dụng cho chi phí lồi như bình phương; không được chuyển nguyên xi sang mọi hàm chi phí khác.

## 7. Tổng chi phí hàm mũ: đừng thay tổng kích thước vào một cách máy móc

Nếu mỗi bộ liệt kê mọi tập con, chi phí có thể là:

```text
Σ O(2^n[i])
```

Với `n[i] ≤ B`, cận trực tiếp là `O(t × 2^B)`. Nếu còn `n[i] ≥ 1` và tổng `S` nhỏ, cận tổng giới hạn số bộ lớn có thể xuất hiện; nhưng cần phân tích rõ thay vì kết luận “tổng nhỏ nên vét cạn được”.

Ví dụ:

```text
n[i] ≤ 20
Σ n[i] ≤ 200
```

Có thể có mười bộ kích thước `20`. Riêng số tập con được liệt kê theo cách đầy đủ là:

```text
10 × 2^20 = 10485760
```

Nếu cách cài quét cả `n[i]` bit để tính tổng của mỗi tập con, chi phí còn có thêm hệ số theo `n[i]`. Hai chương trình cùng mang tên “duyệt tập con” có thể cần `O(2^n)` hoặc `O(n2^n)` tùy cách tạo và cập nhật trạng thái.

Không được dùng `2^(Σ n[i])` như thể các lựa chọn của các bộ độc lập phải ghép thành một lựa chọn chung. Các bộ được giải lần lượt nên chi phí cộng, không nhân. `2^S` có thể là một cận trên rất lỏng trong một số điều kiện, nhưng không mô tả công việc chương trình thực hiện.

Ngược lại, không được chỉ phân tích bộ nhỏ nhất hoặc lấy chi phí của một bộ điển hình. Test ẩn có thể dồn dữ liệu vào những bộ gần cận khó nhất.

## 8. Nhiều tham số: viết đúng loại tổng được đề khống chế

### 8.1. Đồ thị: tổng đỉnh và tổng cạnh

Nếu xử lý đồ thị thứ `i` bằng danh sách kề trong `O(n[i] + m[i])`, tổng là:

```text
O(t + Σ n[i] + Σ m[i])
```

Nếu đề chỉ chặn tổng số đỉnh, bạn vẫn cần xem số cạnh có được chặn riêng hay suy ra được một cận phù hợp từ loại đồ thị không.

Với đồ thị đơn vô hướng, số cạnh một bộ không vượt `n[i](n[i] - 1)/2`. Với đồ thị cho phép cạnh song song, không thể dùng cận đó mà không có điều kiện bổ sung.

Nếu đề đã cho `Σ n[i] ≤ N` và `Σ m[i] ≤ M`, cận tuyến tính gọn là `O(t + N + M)`. Bộ nhớ khi xử lý lần lượt lại phụ thuộc bộ lớn nhất, không nhất thiết phải lưu đủ mọi cạnh của mọi bộ cùng lúc.

### 8.2. Dãy và truy vấn

Giả sử một bộ cần sắp xếp `n[i]` phần tử rồi trả lời `q[i]` truy vấn bằng tìm kiếm nhị phân. Cận phù hợp là:

```text
Σ O(n[i] log(n[i] + 1) + q[i] log(n[i] + 1))
```

Nếu tổng `n[i] ≤ N` và tổng `q[i] ≤ Q`, một cận an toàn là:

```text
O((N + Q) log(N + 1) + t)
```

Không được thay `Q` bằng `N` nếu đề không liên hệ chúng. Một dãy ngắn có thể đi cùng rất nhiều truy vấn.

### 8.3. Ma trận: tổng số hàng không phải tổng số ô

Nếu bộ thứ `i` là một ma trận `r[i] × c[i]`, chỉ riêng đọc đủ các ô đã cần:

```text
Ω(Σ r[i]c[i])
```

Cận `Σ r[i] ≤ R` không tự cho số ô là `O(R)` khi số cột có thể lớn. Cần đọc xem đề giới hạn tổng số ô, tổng kích thước từng chiều hay tích theo cách nào.

Nếu có cả `Σ r[i] ≤ R` và `Σ c[i] ≤ C`, ta có cận:

```text
Σ r[i]c[i] ≤ (Σ r[i])(Σ c[i]) ≤ RC
```

Đó là cận trên hợp lệ, nhưng có thể còn lỏng. Nếu đề trực tiếp cho `Σ r[i]c[i] ≤ A`, dùng `A` thường phản ánh dữ liệu chính xác hơn.

### 8.4. Quy hoạch động theo mục tiêu

Một lời giải `O(n[i]W[i])` có tổng:

```text
O(Σ n[i]W[i])
```

Nếu chỉ biết tổng `n[i] ≤ N` và mỗi `W[i] ≤ B`, có thể chặn bởi `O(NB)`. Nếu chỉ biết tổng `W[i] ≤ W_total` và mỗi `n[i] ≤ K`, có thể chặn bởi `O(KW_total)`.

Nếu đề cho trực tiếp `Σ n[i]W[i] ≤ P`, cận `O(P)` cho phần chuyển trạng thái thường hữu ích hơn việc nhân các cận riêng lớn nhất.

Hãy dùng đúng tổng được khống chế. “Tổng `n` nhỏ” và “tổng `nW` nhỏ” là hai thông tin khác nhau.

## 9. Khởi tạo và đặt lại dữ liệu có thể quyết định thời gian

Giả sử thuật toán chính dùng một mảng tần suất theo miền giá trị `[0, U)`. Mỗi bộ chỉ có vài phần tử, nhưng mã đặt lại toàn bộ `U` ô:

```text
Lặp qua t bộ:
    xóa U bộ đếm
    đọc và xử lý n[i] phần tử
```

Thời gian là:

```text
O(tU + S)
```

Không phải `O(S)`. Cận tổng kích thước đầu vào không làm chi phí xóa biến mất.

Ví dụ, có `10000` bộ, tổng `200000` phần tử và miền một triệu giá trị. Nếu mỗi bộ đều xóa đủ một triệu ô, chương trình thực hiện đến mười tỉ lượt đặt lại dù phần dữ liệu thực chỉ có hai trăm nghìn phần tử.

### 9.1. Chỉ đặt lại các vị trí đã dùng

Có thể lưu danh sách các giá trị có bộ đếm chuyển từ `0` sang khác `0` trong bộ hiện tại, rồi chỉ xóa chúng sau khi xong. Tổng số vị trí được thêm vào danh sách không vượt tổng số phần tử đã đọc.

Ví dụ C++17 sau đếm số giá trị phân biệt của từng bộ. Giả sử:

```text
t ≥ 1
Mỗi n ≥ 0
0 ≤ x < 1000000
```

```cpp
#include <iostream>
#include <vector>

int main() {
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);

    constexpr int U = 1000000;
    std::vector<int> frequency(U, 0);

    int tests;
    std::cin >> tests;

    while (tests--) {
        int n;
        std::cin >> n;

        std::vector<int> touched;
        for (int i = 0; i < n; ++i) {
            int x;
            std::cin >> x;
            if (frequency[x] == 0) {
                touched.push_back(x);
            }
            ++frequency[x];
        }

        std::cout << touched.size() << '\n';

        for (int x : touched) {
            frequency[x] = 0;
        }
    }

    return 0;
}
```

Mảng lớn được khởi tạo một lần trong `O(U)`. Đọc dữ liệu và đặt lại các vị trí đã dùng có tổng `O(S)`, cộng `O(t)` để quản lý các bộ. Chi phí thêm cuối `vector` được tính theo khấu hao. Do đó, thời gian là `O(U + S + t)` trong mô hình truy cập số nguyên thông thường.

Bộ nhớ gồm mảng `U` bộ đếm và danh sách các giá trị phân biệt của bộ đang xử lý. Không cần lưu toàn bộ dãy đầu vào.

### 9.2. Các cách khác và điều kiện sử dụng

Có thể dùng mảng đánh dấu theo số hiệu bộ để tránh xóa toàn bộ; khi đó cần quản lý số hiệu, giá trị chưa được khởi tạo cho bộ mới và khả năng vượt phạm vi của biến số hiệu trong phạm vi chương trình.

Cũng có thể dùng bảng băm hoặc nén tọa độ khi miền giá trị lớn. Nhưng cấu trúc mới có chi phí cấp phát, tính khóa và giới hạn trường hợp xấu riêng. Không có một cách thay thế luôn tốt nhất.

Điểm cần giữ là mọi bước đặt lại dữ liệu phải xuất hiện trong phân tích. Nếu thay cách đặt lại, cũng phải kiểm tra không có dữ liệu cũ làm ảnh hưởng bộ tiếp theo.

## 10. Tiền xử lý chung và tiền xử lý theo từng bộ

Một bảng dùng được cho mọi bộ nên được cân nhắc xây một lần nếu thể lệ và dữ liệu cho phép.

Ví dụ, nếu mọi truy vấn cần biết một tính chất số học của các số không vượt `U`, có thể có cấu trúc:

```text
Xây bảng một lần: P(U)
Xử lý mọi bộ: tổng Q(n[i])
Tổng: P(U) + Σ Q(n[i])
```

Nếu xây lại bảng trong từng bộ, chi phí thành:

```text
t × P(U) + Σ Q(n[i])
```

Sự khác biệt có thể rất lớn.

Tuy nhiên, không phải dữ liệu nào cũng được dùng lại. Một bảng phụ thuộc đồ thị của bộ hiện tại không thể giữ nguyên cho bộ sau có đồ thị khác. Một bảng giai thừa theo một modulo cụ thể cũng cần được xem lại nếu modulo thay đổi giữa các bộ.

Nếu muốn chỉ tiền xử lý đến giá trị lớn nhất thực sự cần, phải biết giá trị đó trước khi xây bảng hoặc mở rộng bảng theo cách đúng. Đọc và lưu toàn bộ đầu vào để tìm cực đại có thể làm tăng bộ nhớ; đây là một lựa chọn thiết kế cần được tính, không phải bước miễn phí.

## 11. Bộ nhớ khi xử lý nhiều bộ: thường lấy cực đại, nhưng phải xem dữ liệu còn sống

Nếu mỗi bộ được xử lý xong và giải phóng dữ liệu trước khi đọc bộ tiếp theo, bộ nhớ của các bộ không cộng dồn theo thời gian.

Giả sử một bộ kích thước `n[i]` cần `O(n[i])` bộ nhớ, và có vùng tiền xử lý chung `O(U)`. Cận bộ nhớ đỉnh thường là:

```text
O(U + max n[i])
```

không phải `O(U + Σ n[i])`, miễn là chương trình thật sự chỉ giữ dữ liệu của một bộ tại một thời điểm.

Nhưng cận này thay đổi khi:

- Lưu toàn bộ đầu vào trước khi xử lý.
- Giữ mọi kết quả trung gian để xử lý ngoại tuyến.
- Tích lũy đầu ra dài trong một bộ đệm chung.
- Lưu các bản sao để kiểm thử đối chiếu hoặc truy vết.
- Một cấu trúc toàn cục không được xóa mà tiếp tục nhận dữ liệu qua các bộ.

Nếu xử lý đồ thị, bộ nhớ nên tính theo `max(n[i] + m[i])` cho cấu trúc của bộ hiện tại, cộng dữ liệu chung và các vùng tạm. Dùng `max n[i] + max m[i]` là một cận trên an toàn, nhưng hai cực đại có thể nằm ở hai bộ khác nhau nên không luôn sát.

Ngoài ra, một cấu trúc có thể giữ dung lượng đã cấp phát dù số phần tử hiện tại giảm. Hành vi quản lý bộ nhớ phụ thuộc ngôn ngữ và cấu trúc cụ thể. Không nên suy từ việc biến logic đã rỗng rằng hệ điều hành đã nhận lại toàn bộ vùng nhớ ngay lập tức.

## 12. Lượng đầu ra cũng là một kích thước

Nếu mỗi bộ in một số, tổng chi phí xuất có ít nhất phần theo `t`. Nếu bộ thứ `i` yêu cầu in một bảng `n[i] × n[i]`, chỉ riêng tạo và xuất đủ các ô đã cần lượng công việc theo `Σ n[i]²`.

Không thể đạt thời gian tuyến tính theo tổng `n` nếu yêu cầu đầu ra trong trường hợp xấu lớn hơn tuyến tính và chương trình phải in tường minh tất cả phần tử.

Ví dụ, một thuật toán tìm cách xây dựng kết quả trong `O(n)` nhưng phải in `n²` ký tự vẫn có tổng thời gian ít nhất bậc hai theo lượng ký tự đó. Cần ghi cận toàn chương trình, không chỉ phần suy luận tạo đáp án.

Nếu gom mọi đầu ra vào một chuỗi rồi in một lần, có thể giảm chi phí gọi hàm xuất nhưng tăng bộ nhớ theo tổng độ dài đầu ra. Việc nối chuỗi cũng cần được chọn cách cài phù hợp để không vô tình sao chép toàn bộ chuỗi tích lũy nhiều lần.

## 13. Một ví dụ phân tích hoàn chỉnh

Giả sử đề cho nhiều dãy số, mỗi dãy cần được sắp xếp rồi trả lời các truy vấn “có bao nhiêu phần tử nhỏ hơn `x`”. Các ràng buộc:

```text
1 ≤ t ≤ 10000
1 ≤ n[i] ≤ 200000
0 ≤ q[i] ≤ 200000
Σ n[i] ≤ 200000
Σ q[i] ≤ 200000
```

Một lời giải cho mỗi bộ:

1. Đọc `n[i]` phần tử.
2. Sắp xếp dãy.
3. Với mỗi trong `q[i]` truy vấn, tìm vị trí đầu tiên không nhỏ hơn `x` bằng tìm kiếm nhị phân.
4. In vị trí đó như số phần tử nhỏ hơn `x`.

### Thời gian

Đặt `S_n = Σ n[i]`, `S_q = Σ q[i]`, `B = max n[i]`. Ta có:

```text
O(t + S_n + Σ n[i] log(n[i] + 1)
    + Σ q[i] log(n[i] + 1) + S_q)
```

Có thể chặn bằng:

```text
O(t + (S_n + S_q) log(B + 1))
```

Với các cận đã cho, một cách viết gọn theo cận tổng là `O((N + Q) log(N + 1) + t)`, trong đó `N = Q = 200000` là các cận được đặt tên. Không nhân `t` thêm một lần nữa vào biểu thức đã tổng theo mọi bộ.

### Bộ nhớ

Nếu xử lý và in truy vấn từng bộ, lưu dãy của bộ hiện tại và chỉ giữ một truy vấn đang đọc, vùng dữ liệu chính là `O(max n[i])`, cộng bộ nhớ phụ của sắp xếp và bộ đệm vào/ra.

Nếu lưu mọi dãy và truy vấn trước, bộ nhớ dữ liệu có thể thành `O(S_n + S_q)`. Cả hai cách có thể có cùng bậc thời gian nhưng mức dùng bộ nhớ khác nhau.

### Các ca hiệu năng nên thử

- Một bộ có dãy và số truy vấn gần cận lớn nhất.
- Nhiều bộ nhỏ với tổng dữ liệu đạt cận.
- Nhiều bộ có `q = 0`, để kiểm tra chi phí quản lý và xuất đúng định dạng.
- Nhiều giá trị trùng và truy vấn đúng tại một giá trị trong dãy, để kiểm tra biên tìm kiếm.

Đúng về độ phức tạp chưa thay thế tính đúng của đáp án. Đặc biệt, vị trí tìm kiếm phải có đúng ý nghĩa “số phần tử nhỏ hơn”, không nhầm với “nhỏ hơn hoặc bằng”.

## 14. Những cách tính sai thường gặp

| Cách tính sai | Vì sao sai hoặc chưa đủ | Cách sửa |
| --- | --- | --- |
| Mỗi bộ `O(n)`, nên toàn bộ cũng `O(n)` | Chưa xác định `n` là kích thước một bộ hay tổng | Viết `O(t + Σ n[i])` trước |
| Tổng `n` nhỏ nên thuật toán bậc hai được | Một bộ có thể chứa gần hết tổng | Tính `Σ n[i]²`, kết hợp cận riêng nếu có |
| Luôn lấy `t × n_max` | Có thể bỏ phí cận tổng chặt hơn | Dùng cả cận riêng và cận tổng |
| Đã dùng tổng `N` nhưng vẫn nhân thêm `t` | Đếm số bộ hai lần | Xác định rõ tổng đã bao gồm mọi bộ |
| Tổng số đỉnh đủ để chặn đồ thị tuyến tính | Có thể còn rất nhiều cạnh | Tính thêm tổng số cạnh |
| Thuật toán chính tuyến tính nên chương trình tuyến tính | Có thể đặt lại mảng lớn mỗi bộ | Cộng khởi tạo, đặt lại, đọc và xuất |
| Bộ nhớ cộng theo tất cả bộ | Không đúng nếu xử lý và giải phóng lần lượt | Tính mức dữ liệu cùng tồn tại lớn nhất |
| Bộ nhớ chỉ theo bộ lớn nhất trong mọi trường hợp | Có thể lưu toàn bộ dữ liệu hoặc đầu ra | Kiểm tra vòng đời thực của từng cấu trúc |

## 15. Quy trình đọc ràng buộc nhiều bộ

Trước khi cài đặt, hãy ghi lại:

1. Số bộ tối đa và khả năng có bộ rỗng.
2. Cận từng tham số trong một bộ.
3. Những tổng được đề giới hạn và phạm vi áp dụng của chúng.
4. Chi phí một bộ theo đúng các tham số.
5. Tổng chi phí xử lý và các bước ngoài phần xử lý chính.
6. Cận bộ nhớ khi dữ liệu các bộ được giữ hoặc giải phóng.
7. Phân bố đầu vào có khả năng tạo thời gian hoặc bộ nhớ lớn nhất.

Nếu đề không có một cận tổng mà lời giải của bạn đang cần, hãy coi các bộ đều có thể lớn theo cận riêng, trừ khi các điều kiện khác cho phép chứng minh một giới hạn tốt hơn. Không bổ sung cận bằng kinh nghiệm từ bài khác.

Khi chạy thử, dùng dữ liệu đạt tổng lớn và có phân bố phù hợp với chi phí. Với thuật toán bậc hai, một số bộ lớn có thể nặng hơn rất nhiều bộ nhỏ. Với thuật toán có chi phí khởi tạo cố định lớn mỗi bộ, nhiều bộ nhỏ lại có thể là tình huống xấu hơn cần chú ý.

## 16. Bài tập tự kiểm tra

### Đề bài

**Bài 1 — Tổng tuyến tính.** Có `t` bộ, mỗi bộ có `n[i] ≥ 1`, tổng `n[i] ≤ 300000`. Một thuật toán quét mỗi bộ hai lần và in một số. Nêu cận theo `t`, tổng kích thước, rồi rút gọn. Điều gì cần thay đổi nếu cho phép `n[i] = 0`?

**Bài 2 — Sắp xếp.** Có tổng `n[i] ≤ 200000` và mỗi `n[i] ≤ 1000`. Nếu mỗi bộ được sắp xếp độc lập, vì sao có thể chặn phần sắp xếp bởi `O(200000 log 1001)` thay vì nhân số bộ với `200000 log 200000`?

**Bài 3 — Bình phương.** Có mỗi `n[i] ≤ 400`, tổng `n[i] ≤ 120000`. Hãy chặn tổng `Σ n[i]²`. Nếu chương trình chỉ duyệt cặp chỉ số khác nhau không thứ tự, cận số lượt theo `Σ n[i](n[i] - 1)/2` là bao nhiêu?

**Bài 4 — Thiếu cận riêng.** Đề chỉ bảo đảm tổng `n[i] ≤ 200000`, không có cận riêng nhỏ hơn. Có thể khẳng định `O(n[i]²)` mỗi bộ chỉ cần khoảng vài triệu thao tác không? Nêu một phân bố phản bác.

**Bài 5 — Khởi tạo.** Mỗi bộ có một phần tử, có `5000` bộ. Chương trình xóa mảng `1000000` ô trước mỗi bộ rồi làm việc hằng số. Phần xóa có bao nhiêu lượt đặt lại? Có thể gọi toàn chương trình là tuyến tính theo tổng số phần tử với một hằng số độc lập với miền giá trị không?

**Bài 6 — Hai tham số.** Thuật toán một bộ mất `O(n[i]W[i])`. Biết tổng `n[i] ≤ 100000` và mọi `W[i] ≤ 200`. Chặn tổng phần này. Nếu chỉ biết tổng `n[i]`, còn `W[i]` không được giới hạn, kết luận cũ có còn căn cứ không?

**Bài 7 — Bộ nhớ.** Có một trăm bộ, mỗi bộ có mười nghìn phần tử. Nếu đọc, xử lý rồi bỏ từng bộ, có cần giữ một triệu phần tử cùng lúc không? Nếu đầu ra của mỗi bộ gồm một trăm nghìn số và bạn giữ toàn bộ đầu ra đến cuối, phần bộ nhớ nào cần tính thêm?

### Gợi ý tự đối chiếu

1. Cận là `O(t + S)` với `S = Σ n[i]`. Vì `n[i] ≥ 1`, có `t ≤ S`, nên rút thành `O(S)`, do đó `O(300000)` theo cận dữ liệu. Nếu có bộ rỗng, giữ riêng `O(t + S)` trừ khi có quan hệ khác chặn `t` theo `S`.
2. Mỗi `log(n[i] + 1) ≤ log 1001`, nên tổng `n[i] log(n[i] + 1) ≤ 200000 log 1001`. Tổng kích thước đã bao gồm mọi bộ; không nhân thêm số bộ vào tổng đó.
3. `Σ n[i]² ≤ 400 × 120000 = 48000000`. Số lượt cặp được chặn bởi `399 × 120000 / 2 = 23940000`.
4. Không. Một bộ duy nhất có `n = 200000` vẫn thỏa cận tổng, và bình phương là `40000000000` đơn vị theo mô hình này.
5. Có `5000 × 1000000 = 5000000000` lượt đặt lại. Cận đầy đủ có thành phần `O(tU)`, không chỉ `O(S)` khi xem `U` là một tham số cần phân tích.
6. Tổng `Σ n[i]W[i] ≤ 200 × 100000 = 20000000`. Nếu không có cận `W[i]` hoặc một tổng thích hợp khác, không có căn cứ cho hệ số `200`.
7. Không cần giữ toàn bộ đầu vào nếu thật sự xử lý lần lượt; dữ liệu chính chỉ theo bộ hiện tại. Nhưng giữ đầu ra tạo thêm vùng nhớ theo tổng mười triệu số, cùng chi phí biểu diễn và dấu phân cách nếu lưu dưới dạng văn bản.

Phân tích nhiều bộ dữ liệu nên bắt đầu bằng một tổng cụ thể. Sau đó, dùng đúng các ràng buộc để rút gọn và kiểm tra cả phần việc ngoài thuật toán chính. Cách làm này giúp bạn tránh cả hai thái cực: đánh giá quá nặng vì nhân các cận không thể cùng đạt, và đánh giá quá nhẹ vì bỏ qua những bộ, vùng nhớ hoặc bước khởi tạo thực sự tồn tại.