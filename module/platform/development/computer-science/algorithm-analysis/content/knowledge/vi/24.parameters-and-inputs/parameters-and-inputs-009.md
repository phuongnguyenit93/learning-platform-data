# Thuật toán mũ chính xác và việc giảm cơ số hàm mũ

Thuật toán mũ chính xác giải bài toán và trả về đáp án tối ưu hoặc đúng tuyệt đối, nhưng thời gian chạy có thể tăng theo hàm mũ của kích thước đầu vào. Khi hai thuật toán đều có dạng `O(c^n)`, cơ số `c` quyết định tốc độ tăng trưởng chính: giảm cơ số từ 2 xuống 1,8 có thể tạo khác biệt rất lớn khi `n` tăng.

Phân tích thuật toán mũ không chỉ đếm số nhánh đệ quy. Ta cần xác định đại lượng đo kích thước bài toán, viết truy hồi cho các nhánh, giải cơ số tăng trưởng và kiểm tra các bước rút gọn có thực sự làm giảm lượng công việc. Một cơ số nhỏ hơn thường đạt được nhờ khai thác cấu trúc bài toán, xử lý trường hợp đặc biệt, chọn quy tắc phân nhánh tốt hoặc thay đổi cách biểu diễn trạng thái.

Trong module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, việc đánh giá thuật toán theo quy mô đầu vào cần tính cả cơ số hàm mũ, thừa số đa thức, bộ nhớ và giả định về tham số. Bài này trình bày ký hiệu `O*(c^n)`, phương pháp phân tích cây phân nhánh, branching number, Measure & Conquer và các kỹ thuật phổ biến để giảm cơ số trong thuật toán chính xác.

## 1. Thuật toán mũ chính xác là gì?

Thuật toán chính xác (exact algorithm) phải trả lời đúng bài toán theo đặc tả, chẳng hạn tìm nghiệm khả thi nếu tồn tại, hoặc tìm nghiệm tối ưu. Thuật toán có thể dùng tìm kiếm vét cạn, phân nhánh, quy hoạch động, meet-in-the-middle hoặc các kỹ thuật đại số.

Thuật toán mũ có thời gian tăng theo `c^n` với `c>1`. Ví dụ:

- Liệt kê mọi tập con của `n` phần tử có `2^n` trường hợp.
- Liệt kê mọi hoán vị có `n!` trường hợp.
- Quy hoạch động trên tập con thường có `O(2^n poly(n))` trạng thái và công việc.

Thuật toán mũ chính xác vẫn có thể hữu ích khi `n` vừa phải, khi cần lời giải tối ưu, hoặc khi các kỹ thuật cấu trúc làm cơ số đủ nhỏ. Mục tiêu không phải xóa bỏ tính mũ trong mọi trường hợp, mà là giảm lượng công việc thực tế và cải thiện cận tiệm cận trong mô hình đang xét.

## 2. Cơ số hàm mũ và ký hiệu O*

Ta thường viết thời gian của thuật toán chính xác dưới dạng:

`T(n) = O(c^n poly(n))`.

Ký hiệu `O*(c^n)` lược bỏ các thừa số đa thức theo `n`, nghĩa là:

`T(n) = O*(c^n)` tương ứng với `T(n) = O(c^n n^d)` cho một hằng số `d` nào đó.

Ký hiệu này giúp tập trung so sánh cơ số. Nếu hai thuật toán có thời gian `O*(1.9^n)` và `O*(2^n)`, thuật toán thứ nhất có tốc độ tăng hàm mũ nhỏ hơn. Tuy nhiên, với kích thước đầu vào nhỏ, thừa số đa thức và hằng số ẩn vẫn có thể khiến thời gian thực tế khác dự đoán.

Ví dụ, tỷ số giữa hai phần tăng trưởng `2^n` và `1.8^n` là `(2/1.8)^n`. Tỷ số này tăng theo `n`, nên lợi thế của cơ số 1,8 ngày càng rõ khi đầu vào lớn.

## 3. Truy hồi từ cây phân nhánh

Nhiều thuật toán mũ chính xác giải một bài toán bằng cách chia thành các trường hợp nhỏ hơn. Nếu ở mỗi bước thuật toán tạo ra `r` bài toán con, kích thước giảm lần lượt `d_1, d_2, ..., d_r`, ta có dạng truy hồi:

`T(n) ≤ T(n-d_1) + T(n-d_2) + ... + T(n-d_r) + poly(n)`.

Phần `poly(n)` biểu diễn công việc tại nút hiện tại, chẳng hạn chọn biến, cập nhật trạng thái hoặc kiểm tra điều kiện. Để tìm cơ số tăng trưởng, ta thử một nghiệm dạng `T(n) ≈ β^n` và so sánh các số hạng:

`β^n ≈ β^(n-d_1) + ... + β^(n-d_r)`.

Chia hai vế cho `β^n`, ta thu được phương trình:

`β^(-d_1) + β^(-d_2) + ... + β^(-d_r) = 1`.

Nghiệm dương `β>1` của phương trình này được gọi là branching number (cơ số phân nhánh). Nó cho một cận tăng trưởng hàm mũ của cây đệ quy, dưới các giả định truy hồi tương ứng.

## 4. Hai ví dụ tính branching number

### Trường hợp 1: nhánh giảm 1 và 2

Xét truy hồi:

`T(n) ≤ T(n-1) + T(n-2) + poly(n)`.

Phương trình cơ số:

`β^(-1) + β^(-2) = 1`.

Nhân hai vế với `β^2`:

`β^2 = β + 1`.

Nghiệm dương là số vàng:

`β = (1 + sqrt(5))/2 ≈ 1.618`.

Do đó thời gian có dạng `O*(1.618^n)`.

### Trường hợp 2: hai nhánh đều giảm 2

Xét:

`T(n) ≤ 2T(n-2) + poly(n)`.

Phương trình cơ số:

`2β^(-2) = 1`.

Suy ra `β^2=2`, nên:

`β = sqrt(2) ≈ 1.414`.

Thuật toán có cận `O*(1.414^n)`. Dù có hai nhánh, mỗi nhánh giảm kích thước nhanh hơn, nên cơ số nhỏ hơn ví dụ trước.

Hai ví dụ cho thấy không thể chỉ đếm số nhánh. Cần xét cả số nhánh và lượng giảm kích thước ở mỗi nhánh.

## 5. Ví dụ thuật toán: Vertex Cover bằng phân nhánh

Trong bài toán Vertex Cover, ta cần chọn một tập đỉnh sao cho mỗi cạnh có ít nhất một đầu mút được chọn. Xét một cạnh chưa được phủ `(u,v)`. Mọi vertex cover hợp lệ phải chọn `u` hoặc `v`, nên thuật toán có thể phân nhánh:

```text
VERTEX-COVER(G, k):
    if k < 0:
        return NO
    if E(G) is empty:
        return YES
    choose an edge (u, v)
    return VERTEX-COVER(G - u, k - 1)
        or VERTEX-COVER(G - v, k - 1)
```

Mỗi nhánh chọn một đầu mút và giảm ngân sách `k` đi 1. Truy hồi đơn giản là:

`T(k) ≤ 2T(k-1) + poly(n)`.

Phương trình cơ số là `2β^(-1)=1`, cho `β=2`, tức `O*(2^k)`.


## 6. Measure & Conquer: đo kích thước bằng một hàm có trọng số

Trong nhiều bài toán, số lượng phần tử còn lại không phản ánh chính xác độ khó của trạng thái. Hai trạng thái có cùng `n` đỉnh có thể khác nhau đáng kể nếu một trạng thái có nhiều đỉnh bậc thấp hoặc nhiều cấu trúc có thể rút gọn.

Measure & Conquer thay kích thước thô `n` bằng một hàm đo `μ(I)` của trạng thái `I`. Hàm này có thể gán trọng số khác nhau cho các loại phần tử hoặc cấu hình.

Ví dụ, với đồ thị, có thể dùng:

`μ(G) = Σ_v w(deg(v))`.

Trong đó `w(d)` là trọng số gán cho đỉnh bậc `d`. Một phép phân nhánh không còn được đánh giá bằng số đỉnh bị xóa, mà bằng lượng giảm thế năng `Δ_i = μ(I) - μ(I_i)` ở từng nhánh.

Truy hồi trở thành:

`T(μ) ≤ T(μ-Δ_1) + ... + T(μ-Δ_r) + poly(n)`.

Branching number khi đó là nghiệm `β` của:

`β^(-Δ_1) + ... + β^(-Δ_r) = 1`.

Chọn hàm đo tốt có thể cho thấy mỗi nhánh giảm nhiều hơn so với phân tích bằng số phần tử thô, từ đó hạ cơ số. Hàm đo phải không âm, giảm đủ sau các bước đệ quy và phản ánh đúng kích thước trạng thái còn lại.

## 7. Các cách giảm cơ số hàm mũ

### Rút gọn trước khi phân nhánh

Áp dụng các quy tắc xử lý bắt buộc trước khi tạo nhánh: loại bỏ phần tử không còn liên quan, chọn quyết định bị ép buộc, gộp các trạng thái tương đương hoặc phát hiện trường hợp không thể có nghiệm. Mỗi quy tắc rút gọn có thể làm giảm số biến hoặc tham số trước khi cây tìm kiếm được mở rộng.

### Chọn biến hoặc cấu trúc phân nhánh tốt

Không phải mọi lựa chọn biến đều tạo ra cùng truy hồi. Chọn một biến có thể gây ra nhiều hệ quả trong mỗi nhánh, hoặc chọn cấu trúc có nhiều ràng buộc, thường làm trạng thái giảm nhanh hơn. Cần chứng minh các nhánh bao phủ mọi nghiệm hợp lệ để không bỏ sót lời giải.

### Phân nhánh theo nhiều trường hợp có cấu trúc

Thay vì tạo cùng số nhánh với mức giảm nhỏ, có thể thiết kế quy tắc tạo một số nhánh ít hơn hoặc làm giảm tham số mạnh hơn. Phương trình branching number giúp so sánh các phương án.

### Memoization và gộp trạng thái trùng

Nếu nhiều nhánh dẫn đến cùng một trạng thái con, lưu kết quả đã tính và tái sử dụng có thể giảm số trạng thái cần xử lý. Hiệu quả phụ thuộc số trạng thái phân biệt và chi phí nhận diện trạng thái; không phải mọi cây đệ quy đều có đủ trạng thái trùng để giảm cơ số.

### Meet-in-the-middle

Chia `n` biến thành hai nửa, liệt kê trạng thái của mỗi nửa rồi ghép kết quả. Với bài toán Subset Sum, có thể liệt kê khoảng `2^(n/2)` tổng ở mỗi nửa. Việc ghép có thể dùng sắp xếp và tìm kiếm nhị phân hoặc bảng băm. Thời gian và bộ nhớ thường có dạng `O*(2^(n/2))`, đổi lại cần lưu danh sách lớn.

### Quy hoạch động trên tập con

Thay vì duyệt mọi nhánh như các lịch sử khác nhau, quy hoạch động lưu kết quả theo trạng thái tập con. Nhiều bài toán có thể giải chính xác trong `O*(2^n)` trạng thái, tránh lặp lại công việc. Cách này giảm số lần tính trùng nhưng thường cần bộ nhớ mũ.

## 8. Meet-in-the-middle: ví dụ giảm số mũ

Xét Subset Sum: cho `n` số nguyên và mục tiêu `S`, cần xác định có tập con nào có tổng bằng `S` hay không.

Vét cạn trực tiếp kiểm tra `2^n` tập con, thời gian `O(2^n poly(n))`.

Meet-in-the-middle chia dãy thành hai nửa có kích thước gần `n/2`:

1. Tạo danh sách tổng của mọi tập con ở nửa thứ nhất.
2. Tạo danh sách tổng của mọi tập con ở nửa thứ hai.
3. Với mỗi tổng `x` ở nửa đầu, tìm `S-x` trong danh sách nửa sau đã sắp xếp hoặc băm.

Mỗi danh sách có tối đa `2^(n/2)` phần tử. Nếu sắp xếp danh sách và tìm nhị phân, thời gian có dạng `O*(2^(n/2))` và bộ nhớ cũng là `O*(2^(n/2))`.

Thuật toán vẫn chính xác vì mọi tập con của toàn bộ đầu vào phân rã duy nhất thành một tập con ở nửa đầu và một tập con ở nửa sau. Lợi ích về cơ số đi kèm mức sử dụng bộ nhớ mũ; nếu bộ nhớ là giới hạn chính, cần cân nhắc biến thể tiết kiệm không gian.

## 9. Cơ số, thừa số đa thức và bộ nhớ

Khi so sánh hai thuật toán, không nên chỉ nhìn cơ số. Ví dụ:

| Thuật toán | Thời gian | Bộ nhớ điển hình |
|---|---|---|
| A | `O*(1.8^n)` | `O(poly(n))` |
| B | `O*(1.6^n)` | `O*(1.6^n)` |
| C | `O*(2^n)` | `O*(2^n)` hoặc thấp hơn tùy cách cài đặt |

Thuật toán B có cơ số nhỏ nhất nhưng có thể không dùng được nếu bộ nhớ không đủ. Thuật toán A có thể phù hợp hơn với giới hạn RAM. Ngoài ra, thừa số đa thức, hằng số ẩn, chi phí tiền xử lý và kích thước đầu vào thực tế ảnh hưởng điểm giao hiệu năng.

Ký hiệu `O*` hữu ích cho so sánh tiệm cận, nhưng không thay thế phép đo thực nghiệm khi chọn cài đặt cho một miền `n` cụ thể.

## 10. Phân biệt số mũ theo n và theo tham số

Trong thuật toán tham số hóa, thời gian có thể được viết:

`O*(c^k)`.

Ở đây `k` là tham số của bài toán, chẳng hạn kích thước lời giải cần tìm, còn `n` là tổng kích thước đầu vào. Một thuật toán `O*(2^k)` là thuật toán mũ theo `k`; nếu `k` nhỏ hơn đáng kể `n`, nó có thể hiệu quả ngay cả khi biểu thức vẫn là hàm mũ.

Không được so sánh trực tiếp `O*(1.8^n)` với `O*(2^k)` nếu chưa nêu quan hệ giữa `k` và `n`. Cần công bố tham số được dùng, cách đo kích thước đầu vào và điều kiện mà thuật toán có lợi.

## 11. Chứng minh cận cơ số có hợp lệ không?

Một truy hồi đẹp chưa đủ để chứng minh cận. Cần kiểm tra:

- Các nhánh có bao phủ mọi trường hợp hoặc mọi nghiệm hợp lệ không?
- Một nghiệm có thể bị đếm nhiều lần không, và việc đó có làm cận trên vẫn hợp lệ không?
- Kích thước hoặc measure có giảm nghiêm ngặt trên mỗi nhánh không?
- Chi phí tại mỗi nút có bị chặn bởi đa thức không?
- Điều kiện cơ sở có được xử lý đúng không?
- Hàm đo có bị âm hoặc tăng sau một phép rút gọn không?

Nếu nhánh chồng lặp, việc đếm lặp thường vẫn cho một cận trên an toàn, nhưng có thể làm cơ số phân tích lớn hơn mức cần thiết. Nếu một nhánh không giảm measure, truy hồi không chứng minh được thuật toán kết thúc theo phân tích đó.

## 12. Những lỗi thường gặp

**So sánh số nhánh mà bỏ qua mức giảm.** Hai nhánh giảm 2 có thể cho cơ số nhỏ hơn hai nhánh chỉ giảm 1.

**Nhầm cơ số với thừa số đa thức.** `O*(c^n)` bỏ qua đa thức; thời gian thực tế vẫn phụ thuộc số mũ đa thức và hằng số.

**Dùng Measure & Conquer mà không chứng minh measure giảm.** Hàm đo phải phản ánh trạng thái và giảm trên mỗi nhánh theo truy hồi đã viết.

**Khẳng định thuật toán nhanh hơn chỉ từ cơ số.** Bộ nhớ, tiền xử lý và hằng số có thể thay đổi lựa chọn thực tế.

**Quên tham số đang được lũy thừa.** `O*(c^k)` và `O*(c^n)` chỉ so sánh được khi biết quan hệ giữa `k` và `n`.

**Dùng meet-in-the-middle mà bỏ chi phí bộ nhớ.** Danh sách trạng thái có thể chiếm bộ nhớ mũ dù thời gian giảm đáng kể.

**Đưa ra truy hồi không bao phủ đủ trường hợp.** Nếu một nhánh hợp lệ bị bỏ qua, thuật toán có thể sai dù cận thời gian rất nhỏ.

## 13. Quy trình phân tích và giảm cơ số

Khi thiết kế thuật toán mũ chính xác, hãy thực hiện:

1. **Xác định kích thước:** chọn `n` hoặc tham số `k` và định nghĩa rõ measure.
2. **Tách chi phí tại nút:** xác định công việc đa thức ngoài các lời gọi đệ quy.
3. **Liệt kê các nhánh:** mô tả trường hợp, số nhánh và lượng giảm kích thước ở mỗi nhánh.
4. **Viết truy hồi:** cộng chi phí của tất cả các bài toán con.
5. **Tính branching number:** giải phương trình tổng các `β^(-d_i)` bằng 1.
6. **Tìm quy tắc rút gọn:** xử lý trường hợp bắt buộc, cấu trúc đặc biệt và trạng thái tương đương trước khi phân nhánh.
7. **Thử measure có trọng số:** nếu kích thước thô không phản ánh độ khó, xây dựng hàm đo và chứng minh nó giảm.
8. **Xem xét kỹ thuật khác:** memoization, meet-in-the-middle hoặc quy hoạch động trên tập con.
9. **Tính bộ nhớ:** đánh giá lượng trạng thái hoặc dữ liệu cần lưu.
10. **Kiểm tra tính chính xác:** chứng minh các nhánh bao phủ mọi nghiệm và điều kiện cơ sở đúng.
11. **So sánh thực nghiệm:** đo thời gian và bộ nhớ ở kích thước đầu vào phù hợp, không suy ra hiệu năng thực tế chỉ từ cơ số.

Thuật toán mũ chính xác có thể được cải thiện đáng kể bằng cách giảm cơ số tăng trưởng. Phân tích cây phân nhánh cho biết cơ số phụ thuộc cả số nhánh lẫn mức giảm của từng nhánh; Measure & Conquer giúp đo trạng thái tinh hơn; meet-in-the-middle và quy hoạch động giảm việc duyệt hoặc tính lại trạng thái. Mọi cải thiện phải giữ tính đầy đủ của các trường hợp và tính đúng đắn của thuật toán, đồng thời công bố rõ cơ số, tham số, thừa số đa thức và bộ nhớ.
