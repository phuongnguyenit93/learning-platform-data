# Ước lượng tính khả thi trong giới hạn thời gian thực tế

Biết một thuật toán có độ phức tạp `O(n log n)` hoặc `O(n²)` mới là bước đầu. Để quyết định có nên cài đặt và nộp lời giải, bạn còn phải gắn biểu thức ấy với **kích thước dữ liệu lớn nhất, loại thao tác được thực hiện, số bộ kiểm thử và môi trường chạy**.

Không có một quy tắc cố định như “mỗi giây luôn chạy được một số lượng thao tác nhất định”. Một phép cộng số nguyên, một phép băm chuỗi dài, một lần cấp phát và một thao tác đọc tệp có chi phí khác nhau. Cùng một mã nguồn cũng có thể chạy khác nhau giữa máy cá nhân và hệ thống chấm.

Ước lượng tốt không cần dự đoán chính xác từng mili giây. Nó cần đủ cơ sở để phân biệt hướng rõ ràng quá lớn, hướng có triển vọng và hướng đang sát giới hạn cần đo kỹ hơn. Bài học này hướng dẫn thực hiện việc đó trước và sau khi cài đặt.

## 1. Tính khả thi gồm những câu hỏi nào?

Một lời giải có thể đúng về thuật toán nhưng không hoàn thành trong tài nguyên được cấp. Trước khi nộp, cần trả lời:

1. Tổng công việc lớn nhất có thể xuất hiện là bao nhiêu?
2. Một đơn vị công việc thật sự bao gồm những gì?
3. Thời gian đo có bao phủ đọc dữ liệu, tiền xử lý và xuất kết quả không?
4. Dữ liệu kiểm tra đã kích hoạt trường hợp tốn kém của thuật toán chưa?
5. Máy đo và môi trường chấm có khác biệt nào đáng kể?
6. Bộ nhớ, ngăn xếp hoặc cấp phát có khiến thời gian khác với mô hình dự kiến không?

Đừng chỉ kiểm tra vòng lặp chính rồi bỏ qua các phần còn lại. Chương trình phải hoàn thành toàn bộ luồng xử lý theo cách hệ thống chấm áp dụng giới hạn.

### 1.1. Đọc đúng ý nghĩa của giới hạn

Khi xem đề và hướng dẫn môi trường, xác định:

- Giới hạn được tính cho mỗi lần chạy, mỗi bộ dữ liệu, mỗi nhóm hay theo cơ chế khác?
- Đề có nhiều bộ kiểm thử trong một lần chạy không?
- Có giới hạn tổng số phần tử qua các bộ không?
- Có hệ số hoặc giới hạn riêng theo ngôn ngữ không?
- Ngôn ngữ, trình biên dịch, phiên bản và tùy chọn nào được dùng?
- Giới hạn có nói về thời gian CPU hay thời gian thực trôi qua không?

Không phải hệ thống nào cũng công bố mọi chi tiết. Hãy dùng phần đã được xác định chính thức và giữ rõ phần chưa biết trong kết luận. Không suy cơ chế tính thời gian chỉ từ một lần nộp trước đó.

### 1.2. Phân biệt ba mức kết luận

| Kết luận ban đầu | Cơ sở | Hành động phù hợp |
|---|---|---|
| Quy mô công việc rõ ràng không phù hợp | Biểu thức tạo ra số lượt rất lớn so với giới hạn và loại thao tác | Tìm thuật toán tốt hơn trước khi tối ưu mã |
| Có triển vọng | Quy mô hợp lý, thao tác đơn giản, tài nguyên đủ | Cài đặt, kiểm chứng đúng và đo ở dữ liệu lớn |
| Chưa chắc, gần giới hạn | Chi phí mỗi lượt khó đoán hoặc thời gian đo sát ngưỡng | Đo thêm trường hợp liên quan, xem lại chi phí chính |

Đây là kết luận có điều kiện, không phải ba ngưỡng số học chung cho mọi cuộc thi.

## 2. Đổi ký hiệu thành quy mô công việc

### 2.1. Thay kích thước lớn nhất vào biểu thức

Với `n = 200 000`:

| Dạng biểu thức | Giá trị gần đúng | Cách đọc |
|---|---:|---|
| `n` | 200 nghìn | Một số lần duyệt tuyến tính có thể có triển vọng |
| `n log₂ n` | 3,52 triệu | Quy mô thường gặp của sắp xếp và thao tác logarit |
| `n√n` | 89,4 triệu | Cần xem kỹ thao tác mỗi lượt và giới hạn |
| `n²` | 40 tỷ | Rất khó phù hợp với giới hạn ngắn nếu phải làm việc thực ở mỗi lượt |
| `n(n−1)/2` | 19.999.900.000 | Xét mọi cặp khác nhau vẫn có quy mô bậc hai rất lớn |

Những con số là giá trị của biểu thức, không phải số lệnh máy. Ví dụ `n log₂ n` không có nghĩa một thuật toán sắp xếp thực hiện chính xác bằng ấy phép so sánh ở mọi đầu vào.

Với kích thước khác, đánh giá cũng thay đổi. Nếu `n = 8 000`, số cặp là `31 996 000`. Con số này vẫn cần xem chi phí mỗi cặp, ngôn ngữ và giới hạn; không thể kết luận chỉ bằng nhãn `O(n²)`.

### 2.2. Dùng số đếm cụ thể khi dễ tính

Nếu mỗi truy vấn duyệt đủ `n` phần tử, có `q` truy vấn thì số lượt là `nq`.

Nếu mỗi phần tử có thể được thêm và bỏ khỏi cửa sổ nhiều nhất một lần, tổng số lần dịch con trỏ là `O(n)`, không phải `n²` dù có hai vòng lặp lồng nhau.

Nếu một hàm kiểm tra `O(n)` được gọi khoảng 50 lần, hãy tính quy mô gần `50n` lượt xử lý chứ không chỉ ghi “tuyến tính”. Số lần gọi là hằng số đối với n nhưng vẫn quan trọng khi ước lượng thời gian thực tế.

### 2.3. Đừng bỏ các phần bắt buộc

Viết tổng chi phí theo giai đoạn:

```text
Tổng thời gian = đọc dữ liệu
              + khởi tạo
              + tiền xử lý
              + xử lý chính
              + xuất kết quả.
```

Khi một giai đoạn có thể lặp lại cho từng bộ, phải đặt nó vào đúng phạm vi. Xóa một mảng lớn cho mỗi truy vấn có thể chi phối thời gian dù truy vấn chính chỉ dùng vài phép tính.

Nếu đầu ra có `q` dòng, thời gian xuất ít nhất cũng phụ thuộc quy mô đầu ra. Không mô tả toàn chương trình là `O(1)` chỉ vì mỗi câu trả lời được tính bằng một công thức hằng.

## 3. Một “thao tác” có thể rất khác nhau

### 3.1. So sánh số và so sánh nội dung

So sánh hai số nguyên vừa kiểu máy thường được coi là chi phí hằng trong mô hình phân tích cơ bản. So sánh hai chuỗi có thể cần đọc nhiều ký tự chung ở đầu.

Nếu thuật toán có `O(k log k)` lần so sánh chuỗi dài tối đa `L`, một cận thời gian có thể cần thêm yếu tố `L`. Dữ liệu có tiền tố chung dài thường khác đáng kể với các chuỗi khác nhau ngay ký tự đầu.

Số nguyên lớn cũng có thể tốn chi phí theo số chữ số. Không mang giả thiết “cộng số là O(1)” từ kiểu số nguyên cố định sang mọi dạng biểu diễn số.

### 3.2. Truy cập bộ nhớ và cấu trúc dữ liệu

Một lần duyệt mảng liên tiếp thường có đặc điểm truy cập khác với đi qua các nút được cấp phát rải rác. Hai thuật toán có cùng số thao tác theo mô hình vẫn có thể khác thời gian do:

- Lượng dữ liệu phải đọc và ghi.
- Mức độ liên tiếp trong bộ nhớ.
- Số lần cấp phát và giải phóng.
- Việc sao chép đối tượng hoặc truyền tham số bằng giá trị.
- Kích thước đối tượng và dữ liệu phụ đi kèm.

Không cần dự đoán chi tiết phần cứng để dùng các điểm này. Khi thời gian đo bất ngờ cao, chúng gợi ý nơi cần kiểm tra thay vì đoán một “tốc độ thao tác” chung.

### 3.3. Công việc có thể ẩn trong thư viện

Ví dụ những câu lệnh ngắn nhưng có thể làm nhiều việc:

- Tạo bản sao một mảng hoặc chuỗi.
- Sắp xếp lại một vùng dữ liệu trong mỗi vòng lặp.
- Xóa toàn bộ một cấu trúc có nhiều phần tử.
- Tạo chuỗi mới khi nối hoặc cắt.
- Tìm kiếm trong cấu trúc không có bảo đảm chi phí như bạn đang giả định.

Cần biết cận của thao tác đang dùng là xấu nhất, khấu hao hay kỳ vọng. Một bảo đảm kỳ vọng không tự chuyển thành bảo đảm xấu nhất cho mọi đầu vào.

## 4. Nhiều bộ kiểm thử có thể thay đổi hoàn toàn ước lượng

### 4.1. Có hay không giới hạn tổng?

Giả sử một thuật toán cần `Θ(n²)` cho một bộ dữ liệu.

**Trường hợp A:** có tối đa 100 bộ, mỗi bộ có `n ≤ 2 000`, không có ràng buộc tổng chặt hơn. Quy mô phần bậc hai có thể lên tới:

```text
100 × 2 000² = 400 000 000.
```

**Trường hợp B:** vẫn `n ≤ 2 000`, nhưng tổng `n` qua các bộ không vượt `2 000`. Khi đó:

```text
Σ nᵢ² ≤ (Σ nᵢ)² ≤ 4 000 000.
```

Hai phát biểu có cùng giới hạn mỗi bộ nhưng khác quy mô tổng rất nhiều.

### 4.2. Tính chi phí lặp lại theo từng giai đoạn

Nếu mỗi bộ đều khởi tạo một bảng cố định kích thước `M`, tổng thời gian khởi tạo có thể là `Θ(tM)`, kể cả khi tổng dữ liệu thực chỉ nhỏ.

Nếu dữ liệu của các bộ được xử lý rồi giải phóng, bộ nhớ đạt đỉnh thường không bằng tổng bộ nhớ mọi bộ. Tuy nhiên, nếu lưu tất cả đầu vào hoặc quên giải phóng cấu trúc, thực tế có thể khác.

Khi ước lượng, viết cả:

```text
Tổng thời gian qua các bộ = Σ chi_phí_bộ_i
Bộ nhớ đạt đỉnh = lớn nhất của dữ liệu còn tồn tại đồng thời.
```

Đây là hai phép tổng hợp khác nhau.

## 5. Ví dụ chọn hướng giải: đếm cặp gần nhau

### 5.1. Đề bài dùng để đánh giá

Cho `n` số nguyên `a₁, …, aₙ` và số nguyên `D ≥ 0`. Đếm số cặp chỉ số `(i,j)` thỏa:

```text
1 ≤ i < j ≤ n
|aᵢ − aⱼ| ≤ D.
```

Giới hạn minh họa:

- `1 ≤ n ≤ 200 000`.
- `−10⁹ ≤ aᵢ ≤ 10⁹`.
- `0 ≤ D ≤ 2 × 10⁹`.
- Một bộ dữ liệu, đầu ra là số cặp.
- Ngân sách thời gian giả định: 2 giây; bộ nhớ: 128 MiB.

Các giới hạn thời gian này dùng để thảo luận phương pháp đánh giá; bài học không công bố một phép đo trên hệ thống chấm cụ thể.

### 5.2. Hướng A: xét mọi cặp

Hai vòng lặp duyệt `i < j` thực hiện:

```text
n(n−1)/2 = 19.999.900.000
```

lượt ở kích thước tối đa. Mỗi lượt còn đọc hai phần tử, tính hoặc so sánh hiệu và có thể cập nhật đáp án.

Đây là quy mô quá lớn để chọn làm hướng chính cho ngân sách ngắn của ví dụ. Chỉ thay cách đọc dữ liệu hoặc viết gọn phép so sánh không giải quyết được số lượng gần 20 tỷ cặp cần xét.

Tuy vậy, hướng A rất hữu ích làm lời giải đối chứng cho `n` nhỏ vì phản ánh trực tiếp định nghĩa.

### 5.3. Hướng B: sắp xếp và giữ một cửa sổ hợp lệ

Vì chỉ đếm cặp giá trị theo chỉ số và không yêu cầu chúng liên tiếp trong dãy gốc, có thể sắp xếp các lần xuất hiện mà vẫn giữ số cặp thỏa khoảng cách. Hai phần tử trùng giá trị vẫn được giữ như hai lần xuất hiện, không bị gộp.

Sau khi sắp xếp tăng dần thành `b`, với mỗi đầu phải `right`, dịch đầu trái cho đến khi:

```text
b[right] − b[left] ≤ D.
```

Khi đó mọi chỉ số từ `left` đến `right−1` tạo cặp hợp lệ với `right`, nên cộng `right−left` vào đáp án.

- Sắp xếp: `O(n log n)`.
- Hai con trỏ: `O(n)` vì mỗi con trỏ chỉ tăng.
- Lưu dãy: `O(n)`.

Số tăng con trỏ không vượt khoảng `2n`. Thành phần chính về tốc độ tăng là sắp xếp, không phải tích của hai con trỏ.

Một khung cài đặt C++ cho phần sau sắp xếp là:

```cpp
// b đã được sắp xếp; mỗi phần tử dùng long long.
long long answer = 0;
int left = 0;

for (int right = 0; right < n; ++right) {
    while (b[right] - b[left] > D) {
        ++left;
    }
    answer += right - left;
}
```

`D` cũng cần được biểu diễn bằng kiểu phù hợp với phép so sánh. Với `D ≥ 0`, khi `left == right`, hiệu bằng 0 nên vòng trong dừng và không vượt khỏi `right`.

Đoạn mã này minh họa số thao tác; chương trình nộp hoàn chỉnh còn cần đọc dữ liệu, sắp xếp và xuất đúng một đáp án.

### 5.4. Kiểm tra bộ nhớ và kiểu số

Nếu mỗi phần tử lưu bằng 8 byte, riêng dãy `200 000` phần tử chiếm khoảng 1,6 MB theo hệ thập phân. Phải tính thêm bộ nhớ của quá trình chạy và phần phụ của phương pháp sắp xếp khi đối chiếu tổng giới hạn.

Đáp án tối đa là `19 999 900 000`, vượt miền số nguyên có dấu 32 bit. Trong C++ trên môi trường thi thông dụng, dùng `long long` cho đáp án và giá trị giúp biểu diễn an toàn giới hạn đã nêu.

Bộ nhớ dùng được không đồng nghĩa với thời gian chắc chắn đạt. Tuy nhiên, đánh giá cả hai giúp tránh chọn một phương án “nhanh trên giấy” nhưng cần cấu trúc quá lớn.

### 5.5. Kết luận đúng mức trước khi đo

Hướng B có triển vọng rõ hơn hướng A nhờ giảm mạnh quy mô công việc. Chưa thể kết luận chạy dưới 2 giây chỉ từ `O(n log n)`.

Sau khi chứng minh tính đúng đắn và cài đặt, bước tiếp theo là chạy ở `n` tối đa trên các dạng dữ liệu liên quan, kiểm tra thời gian toàn chương trình trong cấu hình phù hợp và lưu ý khác biệt với hệ thống chấm.

## 6. Đo thời gian sao cho kết quả có ý nghĩa

### 6.1. Xác định phạm vi đo

Có ít nhất hai loại phép đo:

- **Đo toàn chương trình:** bao gồm các phần thực sự nằm trong luồng chạy được đo, có thể gồm đọc và xuất dữ liệu tùy cách thực hiện phép đo.
- **Đo một giai đoạn:** chỉ sắp xếp, chỉ xử lý truy vấn hoặc chỉ một hàm để xác định nơi tốn thời gian.

Đo một hàm rất nhanh không chứng minh toàn bộ chương trình cũng nhanh. Ngược lại, đo cả việc sinh dữ liệu kiểm thử và khởi động công cụ ngoài rồi gán toàn bộ thời gian cho thuật toán có thể gây hiểu nhầm.

Ghi rõ phạm vi trong kết quả, ví dụ “thời gian xử lý sau khi đã đọc dãy” hoặc “thời gian chạy chương trình với đầu vào từ tệp”.

### 6.2. Chọn đồng hồ đúng mục tiêu

Trong C++, có thể đo thời gian trôi qua của một đoạn bằng đồng hồ đơn điệu:

```cpp
#include <chrono>
#include <iostream>

// Các dòng này đặt quanh phần cần đo trong chương trình cục bộ.
auto begin = std::chrono::steady_clock::now();

// ... phần cần đo ...

auto end = std::chrono::steady_clock::now();
std::chrono::duration<double> elapsed = end - begin;
std::cerr << elapsed.count() << '\n';
```

`steady_clock` dùng cho đo khoảng thời gian không bị ảnh hưởng bởi việc chỉnh đồng hồ lịch. Giá trị này không tự đồng nhất với cách tính thời gian của mọi hệ thống chấm.

Dòng đo chỉ phục vụ cục bộ. Không để công việc đo hoặc xuất gỡ lỗi làm thay đổi phép đo chính một cách không chủ ý; bỏ hoặc tắt chúng khi chuẩn bị mã nộp theo yêu cầu đầu ra.

### 6.3. Dùng cấu hình thực tế và ghi đủ bối cảnh

Một kết quả đo nên đi kèm:

```text
Phiên bản mã:
Ngôn ngữ và công cụ biên dịch/chạy:
Cấu hình biên dịch:
Kích thước, dạng dữ liệu và cách tái tạo:
Phạm vi đo:
Kết quả và số lần chạy:
Các khác biệt đã biết với môi trường chấm:
```

Không lấy thời gian của bản gỡ lỗi hoặc có kiểm tra bổ sung làm dự đoán trực tiếp cho bản chạy được biên dịch khác, và cũng không dùng các tùy chọn không có trong môi trường chấm để tự khẳng định sẽ đạt.

Nếu phép đo ngắn tới mức chi phí khởi động hoặc nhiễu chiếm phần lớn, cần tăng khối lượng đo có kiểm soát. Khi lặp một hàm, phải bảo đảm trạng thái được thiết lập đúng và công việc không bị công cụ biên dịch loại bỏ vì không có kết quả sử dụng.

### 6.4. Lặp vừa đủ để nhận ra biến động

Một lần chạy có thể bị ảnh hưởng bởi tác vụ nền hoặc điều kiện hệ thống. Với một kết luận sát giới hạn, chạy lại một số lần có lý do và xem cả mức điển hình lẫn biến động.

Không chỉ chọn lần nhanh nhất rồi bỏ các lần chậm. Cũng không cần chạy hàng trăm lần khi kết quả đã ổn định và còn cách xa ngưỡng; hãy dành thời gian cho những trường hợp chưa được kiểm tra.

Không có một tỷ lệ “dự phòng” bảo đảm chung cho mọi hệ thống. Nếu thời gian cục bộ gần giới hạn, kết luận phải giữ phần bất định thay vì gọi là chắc chắn đạt.

## 7. Dữ liệu nào nên dùng để đo?

### 7.1. Kích thước tối đa chưa đủ

Hai dữ liệu cùng `n` có thể kích hoạt số thao tác khác nhau. Cần chọn dạng phù hợp với thuật toán:

| Dạng thuật toán hoặc thao tác | Dữ liệu cần cân nhắc |
|---|---|
| Vét cạn có cắt nhánh | Trường hợp ít cắt được, không chỉ ca tìm lời giải sớm |
| So sánh chuỗi | Chuỗi dài có tiền tố chung |
| Cấu trúc giữ nhiều trạng thái | Trường hợp số trạng thái sống đạt lớn nhất |
| Xử lý truy vấn có dừng sớm | Truy vấn buộc duyệt gần hết |
| Sắp xếp | Nhiều thứ tự và mức độ lặp khác nhau, không tự giả định một dạng là xấu nhất |
| Đệ quy trên đồ thị hoặc cây | Hình dạng có thể tạo độ sâu lớn |

Dữ liệu đối kháng phải nằm trong ràng buộc. Không dùng đầu vào không hợp lệ để kết luận một lời giải đúng miền là không khả thi.

### 7.2. Với bài đếm cặp

Có thể dùng `n` tối đa với các nhóm:

- Giá trị đã tăng dần.
- Giá trị giảm dần.
- Nhiều giá trị trùng.
- Dữ liệu tạo bằng quy trình giả ngẫu nhiên có lưu hạt giống.
- `D = 0` và giá trị `D` rất lớn trong miền cho phép.

Những nhóm này giúp kiểm tra các đường xử lý và cách di chuyển cửa sổ. Chúng không phải khẳng định nhóm nào luôn là trường hợp chậm nhất của mọi cách sắp xếp.

Với dãy toàn cùng một giá trị và `D = 0`, đáp án biết trước là `n(n−1)/2`. Ca này đồng thời kiểm tra kiểu số của biến đếm.

### 7.3. Tách kiểm tra đúng và kiểm tra lớn

Dữ liệu nhỏ cho phép đối chứng bằng vét cạn. Dữ liệu lớn chủ yếu đánh giá tài nguyên và một số tính chất có đáp án biết trước.

Không chạy lời giải vét cạn ở `n = 200 000` chỉ để kiểm tra hướng nhanh; chính công cụ đối chứng sẽ trở thành phần không khả thi. Hãy dùng ca nhỏ để xác nhận logic, và ca lớn có căn cứ cho đáp án hoặc dùng để đo sau khi tính đúng đã được kiểm tra phù hợp.

## 8. Dùng tỷ lệ tăng để phát hiện mô hình chi phí sai

### 8.1. So sánh khi tăng gấp đôi n

Nếu các yếu tố khác giữ phù hợp, tỷ lệ tăng gợi ý là:

| Mô hình chính | Tỷ lệ `T(2n)/T(n)` theo biểu thức |
|---|---|
| `n` | 2 |
| `n log₂ n` | `2 log₂(2n) / log₂ n`, lớn hơn 2 một chút |
| `n²` | 4 |
| `n³` | 8 |

Đây là tỷ lệ của mô hình, không phải định luật bắt buộc với mọi phép đo. Chi phí cố định, bộ nhớ, dữ liệu và biến động hệ thống có thể làm tỷ lệ quan sát khác đi.

Nếu dự kiến tuyến tính nhưng thời gian tăng gần bốn lần một cách ổn định khi nhân đôi kích thước, hãy tìm vòng lặp lặp lại, bản sao dữ liệu hoặc thao tác ẩn. Chưa nên sửa thuật toán chỉ từ một cặp đo nhiễu.

### 8.2. Ngoại suy có điều kiện

Ví dụ thuần minh họa: giả sử đã đo phần xử lý ở `n = 100 000` là 0,40 giây và có cơ sở cho mô hình `n log₂ n`. Tại `n = 200 000`, dự đoán theo mô hình là:

```text
0,40 × [200000 log₂(200000)] / [100000 log₂(100000)]
≈ 0,85 giây.
```

Con số 0,40 giây là giả định để minh họa phép tính, không phải kết quả benchmark được thực hiện trong bài học. Dự đoán cũng chưa bao gồm phần đọc, xuất hoặc chi phí khác nếu phép đo gốc không bao gồm chúng.

Ngoại suy hữu ích khi cần định hướng, nhưng nếu có thể chạy trực tiếp ở kích thước tối đa thì nên kiểm tra thay vì chỉ dựa vào dự đoán. Đặc biệt, ngoại suy không phản ánh đầy đủ việc cấu trúc dữ liệu vượt một mức bộ nhớ hoặc một đường xử lý mới xuất hiện.

## 9. Đọc Time Limit Exceeded và chọn cách sửa

### 9.1. Xác định lớp nguyên nhân

Time Limit Exceeded có thể liên quan đến:

- Độ phức tạp quá lớn ngay từ thiết kế.
- Một vòng lặp không tiến lên hoặc đệ quy không kết thúc.
- Số lần gọi hàm nhiều hơn dự kiến.
- Sao chép, khởi tạo hoặc cấp phát lớn trong vòng lặp.
- Chi phí nội dung như so sánh chuỗi hoặc xử lý số lớn bị bỏ sót.
- Nhập xuất hoặc xuất gỡ lỗi quá nhiều.
- Dữ liệu khiến bước cắt nhánh hay dừng sớm không còn hiệu quả.

Verdict cho biết chương trình vượt giới hạn trong cơ chế chấm, không chỉ rõ nguyên nhân nào trong danh sách. Cần dùng phân tích và phép đo để thu hẹp.

### 9.2. Sửa thành phần có ảnh hưởng lớn

Nếu đang xét gần 20 tỷ cặp trong ví dụ, ưu tiên thay thuật toán. Giảm vài phép toán trong mỗi cặp không xử lý gốc của vấn đề.

Nếu đã có `O(n log n)` phù hợp nhưng đo sát ngưỡng, kiểm tra các bản sao không cần thiết, bố trí dữ liệu, số lần khởi tạo và nhập xuất. Chỉ thay khi có cơ sở và chạy lại các ca đúng có liên quan; tối ưu không được làm mất điều kiện hợp lệ hay gây tràn số.

Nếu thời gian tăng không kết thúc ở một ca nhỏ, hãy truy vết tiến triển của vòng lặp trước khi benchmark lớn hơn. Đo một chương trình bị kẹt không giúp đánh giá hằng số của thuật toán.

### 9.3. Tránh tối ưu không có mục tiêu

Các thay đổi như đổi mọi kiểu số sang kiểu nhỏ hơn, thay container hoặc viết mã khó đọc có thể làm phát sinh lỗi mà không giải quyết phần tốn thời gian.

Mỗi thay đổi nên gắn với một nhận định cụ thể:

```text
Vấn đề quan sát được:
Phần chi phí nghi ngờ:
Thay đổi dự kiến:
Kết quả đúng cần giữ:
Phép đo để xác nhận tác dụng:
```

Sau khi kiểm tra cho thấy lời giải đủ tài nguyên và các điều kiện đúng đã được giữ, không cần liên tục chỉnh những phần chưa có dấu hiệu vấn đề.

## 10. Bài tập tự đối chiếu

1. Có `n = 100 000` phần tử và `q = 100 000` truy vấn; mỗi truy vấn duyệt đủ dãy. Có bao nhiêu lượt xét phần tử? Đâu là việc nên xem lại đầu tiên nếu ngân sách thời gian ngắn?
2. Vì sao hai chương trình cùng `O(n log n)` vẫn có thể có thời gian khác đáng kể?
3. Một phép đo chỉ bao gồm vòng lặp xử lý sau khi đã đọc đầu vào. Có thể dùng trực tiếp nó để khẳng định toàn chương trình dưới giới hạn không?
4. Với `t = 50`, mỗi bộ `n ≤ 1 000`, nhưng tổng n không vượt 1 000, một thuật toán bậc hai có bị buộc làm `50 × 1 000²` lượt không?
5. Với bài đếm cặp, vì sao dãy toàn bằng nhau và `D = 0` là một ca lớn có ích ngoài mục đích đo thời gian?
6. Nếu mô hình là `n²`, khi tăng gấp đôi n, tỷ lệ biểu thức tăng bao nhiêu? Vì sao tỷ lệ thời gian đo có thể không đúng tuyệt đối bằng con số đó?
7. Một chương trình nhanh trên dữ liệu giả ngẫu nhiên nhưng chậm trên ca có tiền tố chuỗi chung rất dài gợi ý chi phí nào đã bị bỏ qua?
8. Vì sao không nên đưa ra kết luận “chắc chắn đạt” chỉ vì thời gian cục bộ thấp hơn giới hạn một khoảng rất nhỏ?

### Gợi ý đối chiếu

1. Có `10¹⁰` lượt. Nên xem lại cách xử lý truy vấn và khả năng tiền xử lý hay chọn thuật toán tốt hơn, thay vì chỉ tối ưu vài lệnh trong mỗi lượt.
2. Thao tác mỗi bước, cấu trúc dữ liệu, cấp phát, sao chép, nhập xuất, ngôn ngữ và môi trường có thể khác nhau; ký hiệu chỉ mô tả tốc độ tăng.
3. Không. Cần tính hoặc đo các phần chưa nằm trong phạm vi và đối chiếu cách giới hạn được áp dụng.
4. Không. Tổng bình phương không vượt bình phương tổng, nên phần bậc hai không vượt `10⁶` theo biểu thức; vẫn phải tính chi phí phụ cho từng bộ.
5. Đáp án biết trước là `n(n−1)/2`, giúp kiểm tra đếm trùng và kiểu số; tại n tối đa đáp án vượt số nguyên có dấu 32 bit.
6. Biểu thức tăng bốn lần. Thời gian thực còn có chi phí cố định, dữ liệu, bộ nhớ và biến động môi trường.
7. Chi phí so sánh nội dung chuỗi, nhất là số ký tự phải đọc trước khi phân biệt.
8. Máy và cơ chế đo có thể khác hệ thống chấm, dữ liệu chưa chắc kích hoạt trường hợp tốn kém nhất, và thời gian có biến động.

Một đánh giá có cơ sở nên kết hợp ba loại bằng chứng: quy mô công việc từ ràng buộc, hiểu biết về thao tác thực hiện và phép đo có bối cảnh. Dùng chúng để quyết định cần đổi thuật toán, cải thiện cài đặt hay đã đủ điều kiện tiếp tục nộp lời giải.