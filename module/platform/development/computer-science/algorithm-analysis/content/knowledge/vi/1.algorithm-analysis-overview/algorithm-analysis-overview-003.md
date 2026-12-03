# Thuật toán, cách cài đặt và chương trình chạy trên máy thực

Khi giải một bài toán bằng máy tính, ta thường nhìn thấy mã nguồn và kết quả đầu ra. Ở giữa hai thứ đó là nhiều lớp cần được phân biệt: bài toán cần giải, thuật toán mô tả cách giải, chương trình hiện thực thuật toán bằng một ngôn ngữ lập trình, và môi trường phần cứng cùng phần mềm thực thi chương trình. Phân biệt được các lớp này giúp ta trả lời ba câu hỏi cốt lõi của phân tích thuật toán: lời giải có đúng không, cần bao nhiêu tài nguyên, và điều gì xảy ra khi kích thước đầu vào tăng lên.

Trong module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, các câu hỏi trên được nghiên cứu qua tính đúng đắn, thời gian và bộ nhớ; ký pháp tiệm cận; phân tích vòng lặp và hệ thức truy hồi; phân tích khấu hao và xác suất; cận dưới và độ khó; thuật toán song song; chi phí vào/ra (I/O); cùng phép đo thực nghiệm. Bài này giới thiệu bức tranh chung để thấy những phương pháp đó liên hệ với một chương trình đang chạy trên máy thật như thế nào.

## 1. Bài toán, thuật toán, cách cài đặt và chương trình

Bốn khái niệm này liên quan chặt chẽ nhưng không đồng nghĩa.

| Khái niệm | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| **Bài toán** | Ta nhận dữ liệu gì và phải tạo ra kết quả nào? | Tìm vị trí của một số trong một dãy số. |
| **Thuật toán** | Những bước hữu hạn nào biến đầu vào thành đầu ra đúng? | Duyệt lần lượt từng phần tử và so sánh với số cần tìm. |
| **Cách cài đặt** | Dùng ngôn ngữ, cấu trúc dữ liệu và các thao tác cụ thể nào để biểu diễn thuật toán? | Viết vòng lặp trong Python và lưu dãy trong một `list`. |
| **Chương trình đang chạy** | Mã đã được dịch hoặc thông dịch và được hệ thống thực thi ra sao? | Tiến trình Python được hệ điều hành lập lịch trên CPU và đọc dữ liệu từ bộ nhớ. |

Bài toán được xác định bởi miền đầu vào, yêu cầu đầu ra và các ràng buộc. Thuật toán là một mô tả có thể thực hiện được, độc lập tương đối với ngôn ngữ lập trình. Một thuật toán có thể có nhiều cách cài đặt; ngược lại, cùng một ngôn ngữ có thể biểu diễn nhiều thuật toán khác nhau cho cùng một bài toán.

Ví dụ, bài toán tìm kiếm có thể được giải bằng tìm kiếm tuyến tính hoặc tìm kiếm nhị phân. Tìm kiếm tuyến tính kiểm tra lần lượt các phần tử và dùng được cả khi dãy chưa được sắp xếp. Tìm kiếm nhị phân loại bỏ một nửa vùng tìm kiếm sau mỗi lần so sánh, nhưng yêu cầu dãy đã được sắp xếp và cấu trúc dữ liệu hỗ trợ truy cập phần tử theo chỉ số hiệu quả. Việc chọn thuật toán vì thế phụ thuộc vào điều kiện của bài toán, không chỉ phụ thuộc vào việc ngôn ngữ nào dễ viết hơn.

## 2. Một thuật toán tốt cần đáp ứng điều gì?

Một thuật toán phải mô tả đủ rõ để mỗi bước có thể được thực hiện, phải kết thúc sau hữu hạn bước và phải tạo ra kết quả thỏa mãn đặc tả đối với mọi đầu vào hợp lệ. Các yêu cầu này thường được xem xét theo những khía cạnh sau:

- **Tính xác định:** tại mỗi bước, hành động tiếp theo được xác định rõ theo trạng thái hiện tại.
- **Tính hữu hạn:** thuật toán kết thúc sau một số hữu hạn bước.
- **Tính đúng đắn:** đầu ra đáp ứng yêu cầu của bài toán với mọi đầu vào thuộc miền đã quy định.
- **Tính khả thi:** các thao tác được mô tả có thể thực hiện bằng tài nguyên và mô hình tính toán đã chọn.
- **Hiệu quả:** lượng thời gian và bộ nhớ cần dùng phù hợp với quy mô dữ liệu và giới hạn của hệ thống.

Đặc tả đầu vào và đầu ra cần nêu rõ các trường hợp biên. Với bài toán tìm kiếm, cần quyết định kết quả khi dãy rỗng, khi giá trị cần tìm xuất hiện nhiều lần, hoặc khi giá trị đó không tồn tại. Nếu những trường hợp này không được quy định, hai cách cài đặt có thể cho kết quả khác nhau dù đều có vẻ hợp lý.

Ta có thể mô tả tìm kiếm tuyến tính bằng giả mã như sau:

```text
LINEAR-SEARCH(A, x)
    for i = 0 to length(A) - 1
        if A[i] == x
            return i
    return NOT_FOUND
```

Để lập luận thuật toán đúng, hãy quan sát ý nghĩa của vòng lặp: trước khi kiểm tra vị trí `i`, mọi vị trí đứng trước `i` đều đã được kiểm tra và không chứa `x`. Nếu tìm thấy `x`, trả về `i` là hợp lệ. Nếu vòng lặp kết thúc, mọi phần tử đều đã được kiểm tra nên trả về `NOT_FOUND` cũng hợp lệ. Vòng lặp tăng `i` sau mỗi lượt và không vượt quá độ dài hữu hạn của dãy, vì vậy thuật toán luôn kết thúc.

Lập luận này minh họa cách dùng **bất biến vòng lặp** để chứng minh tính đúng đắn. Một bất biến là mệnh đề vẫn đúng ở đầu mỗi lượt lặp. Khi chứng minh, ta thường chỉ ra ba điều: bất biến đúng trước lượt đầu tiên; nếu đúng trước một lượt thì vẫn đúng sau lượt đó; và khi vòng lặp kết thúc, bất biến kết hợp với điều kiện dừng đủ để suy ra kết quả cần thiết.

## 3. Từ thuật toán đến mã nguồn

Giả mã giúp tập trung vào logic giải quyết bài toán. Khi chuyển thành mã nguồn, người viết phải quyết định cách biểu diễn dữ liệu, cấu trúc điều khiển, kiểu dữ liệu, thư viện và cách xử lý lỗi. Những quyết định này có thể ảnh hưởng đến cả tính đúng đắn lẫn hiệu năng.

Ví dụ, một cách cài đặt tìm kiếm tuyến tính trong Python là:

```python
def linear_search(values, target):
    for index, value in enumerate(values):
        if value == target:
            return index
    return -1
```

Hàm trên trả về chỉ số xuất hiện đầu tiên của `target`, hoặc `-1` nếu không tìm thấy. Đây là một quy ước đầu ra cần được ghi trong đặc tả. Nếu bài toán yêu cầu trả về tất cả vị trí, đếm số lần xuất hiện hoặc tìm phần tử gần nhất, thuật toán và mã nguồn phải được điều chỉnh tương ứng.

Khi cài đặt, cần kiểm tra xem các thao tác trong mã có giữ nguyên ý nghĩa của thuật toán hay không. Chẳng hạn, phép chia số nguyên và phép chia số thực có thể cho kết quả khác nhau; chỉ số mảng có thể bắt đầu từ 0 hoặc 1 tùy ngôn ngữ; một thao tác sao chép danh sách có thể tạo thêm vùng nhớ; và một lời gọi thư viện có thể thực hiện nhiều công việc hơn tên hàm gợi ý. Vì vậy, phân tích mã nguồn cần dựa trên ngữ nghĩa thực tế của các thao tác.

Hai chương trình cùng giải đúng một bài toán vẫn có thể khác nhau về thời gian và bộ nhớ. Khác biệt có thể đến từ thuật toán, cấu trúc dữ liệu, cách tổ chức vòng lặp, chi phí cấp phát, hoặc thư viện được sử dụng. Ngược lại, hai đoạn mã trông khác nhau có thể được trình biên dịch tối ưu thành các thao tác máy tương tự. Không nên suy luận hiệu năng chỉ từ số dòng mã hoặc độ ngắn của cú pháp.

## 4. Chương trình đi từ mã nguồn đến máy thực thi như thế nào?

Một chương trình thường trải qua nhiều bước trước khi tạo ra kết quả. Quy trình cụ thể phụ thuộc vào ngôn ngữ và môi trường chạy, nhưng có thể khái quát như sau:

```mermaid
flowchart TD
    A[Đặc tả bài toán] --> B[Thiết kế thuật toán]
    B --> C[Viết mã nguồn]
    C --> D{Cơ chế thực thi}
    D --> E[Biên dịch thành mã máy]
    D --> F[Thông dịch hoặc chạy trên máy ảo]
    F --> G[Có thể biên dịch JIT khi chạy]
    E --> H[Hệ điều hành nạp và quản lý tiến trình]
    G --> H
    H --> I[CPU, bộ nhớ và thiết bị thực thi thao tác]
    I --> J[Kết quả và số liệu quan sát]
```

**Biên dịch** chuyển mã nguồn hoặc một dạng biểu diễn trung gian thành mã ở mức thấp hơn trước hoặc trong quá trình chạy. **Thông dịch** thực hiện chương trình thông qua một môi trường chạy đọc và xử lý các lệnh hoặc mã trung gian. Một số hệ thống kết hợp cả hai: mã được thông dịch ban đầu, sau đó các đoạn chạy thường xuyên có thể được biên dịch tức thời (JIT). Vì vậy, không nên mặc định mọi ngôn ngữ chỉ có một cơ chế thực thi duy nhất.

Khi khởi chạy, hệ điều hành tạo và quản lý một **tiến trình** với không gian địa chỉ, tài nguyên và trạng thái thực thi của nó. Bộ lập lịch quyết định khi nào tiến trình được cấp CPU. CPU lấy lệnh, giải mã và thực hiện lệnh; dữ liệu được đọc hoặc ghi qua hệ thống bộ nhớ. Khi chương trình cần tệp, mạng hoặc thiết bị, nó có thể phải chờ hoạt động vào/ra hoàn tất.

Quy trình này cho thấy thời gian quan sát được không chỉ là thời gian thực hiện các phép tính trong thuật toán. Nó còn có thể bao gồm thời gian khởi động môi trường chạy, cấp phát bộ nhớ, đọc dữ liệu, chờ I/O, lập lịch và trao đổi dữ liệu giữa các thành phần. Khi đo hiệu năng, cần xác định rõ đang đo phần nào.

## 5. Phân tích thời gian và bộ nhớ

Phân tích thuật toán tìm cách mô tả lượng tài nguyên cần dùng theo kích thước đầu vào. Ta thường ký hiệu kích thước đầu vào là `n`, thời gian thực hiện là `T(n)` và lượng bộ nhớ sử dụng là `S(n)`. Tùy bài toán, kích thước đầu vào có thể là số phần tử, số đỉnh và cạnh của đồ thị, số ký tự, số bit hoặc một đại lượng khác. Phải chọn thước đo phù hợp với dữ liệu thực tế.

### 5.1. Mô hình chi phí

Để phân tích bằng tay, ta thường dùng một mô hình chi phí đơn giản. Trong mô hình RAM phổ biến, các thao tác cơ bản như phép toán số học trên giá trị có kích thước cố định, phép so sánh và truy cập một ô nhớ được xem là có chi phí hằng số. Mô hình này giúp đếm số thao tác theo `n` mà không phụ thuộc vào một bộ xử lý cụ thể.

Đây là một phép trừu tượng hữu ích, không phải mô tả chính xác mọi phần cứng. Với số nguyên có độ dài tùy ý, phép toán có thể tốn nhiều thời gian hơn khi số bit tăng. Truy cập bộ nhớ cũng không đồng đều: dữ liệu trong cache thường được truy cập nhanh hơn dữ liệu phải lấy từ bộ nhớ chính. Khi phân tích, cần nêu rõ mô hình và các giả định đang dùng.

### 5.2. Đếm thao tác và ký pháp tiệm cận

Với tìm kiếm tuyến tính, trong trường hợp xấu nhất thuật toán phải kiểm tra `n` phần tử. Số phép so sánh tăng tỷ lệ với `n`, nên thời gian trong trường hợp xấu nhất là `Θ(n)`. Nếu phần tử cần tìm nằm ngay đầu dãy, thuật toán chỉ cần một phép so sánh, tức `Θ(1)` trong trường hợp tốt nhất.

Ba ký pháp thường dùng để mô tả tốc độ tăng trưởng là:

| Ký pháp | Ý nghĩa trực quan | Cách dùng thường gặp |
|---|---|---|
| `O(g(n))` | Cận trên tiệm cận | Mô tả một mức tăng trưởng không vượt quá bậc `g(n)` khi `n` đủ lớn. |
| `Ω(g(n))` | Cận dưới tiệm cận | Mô tả một mức tăng trưởng ít nhất ở bậc `g(n)` khi `n` đủ lớn. |
| `Θ(g(n))` | Cận chặt tiệm cận | Khi cận trên và cận dưới cùng bậc tăng trưởng `g(n)`. |

Khi viết `T(n) = O(n)`, ta đang mô tả tốc độ tăng trưởng theo một cận trên tiệm cận, không khẳng định chương trình luôn mất đúng `c × n` giây. Hằng số nhân, các số hạng bậc thấp và thời gian cố định có thể bị bỏ qua trong ký pháp tiệm cận. Vì thế, `O(n)` không đủ để kết luận chương trình nào chạy nhanh hơn trên mọi kích thước đầu vào.

### 5.3. Trường hợp tốt, xấu và trung bình

Chi phí của thuật toán có thể phụ thuộc vào nội dung đầu vào chứ không chỉ phụ thuộc vào kích thước. Với tìm kiếm tuyến tính:

- **Trường hợp tốt nhất:** giá trị nằm ở phần tử đầu tiên; chỉ cần một phép so sánh.
- **Trường hợp xấu nhất:** giá trị ở cuối dãy hoặc không tồn tại; cần tối đa `n` phép so sánh.
- **Trường hợp trung bình:** phụ thuộc vào phân phối đầu vào. Nếu chắc chắn giá trị tồn tại và mọi vị trí đều có xác suất như nhau, số phép so sánh kỳ vọng là `(n + 1) / 2`. Nếu giá trị có thể không tồn tại, cần đưa xác suất của trường hợp đó vào mô hình.

Do đó, khi nói về độ phức tạp, hãy chỉ rõ đang xét trường hợp nào và giả định xác suất nào được sử dụng. Phân tích xác suất giúp mô tả hiệu năng kỳ vọng khi đầu vào có tính ngẫu nhiên hoặc khi thuật toán tự đưa ra lựa chọn ngẫu nhiên.

### 5.4. Bộ nhớ

Độ phức tạp bộ nhớ mô tả lượng bộ nhớ cần thiết theo kích thước đầu vào. Cần phân biệt:

- **Bộ nhớ đầu vào:** vùng lưu trữ dữ liệu mà thuật toán nhận được.
- **Bộ nhớ phụ trợ:** bộ nhớ bổ sung mà thuật toán cần để xử lý, chẳng hạn biến tạm, ngăn xếp lời gọi hoặc mảng phụ.
- **Tổng bộ nhớ sử dụng:** có thể bao gồm dữ liệu đầu vào, bộ nhớ phụ trợ, đối tượng do thư viện tạo và phần chi phí của môi trường chạy.

Tìm kiếm tuyến tính trên một mảng có thể dùng `O(1)` bộ nhớ phụ trợ vì chỉ cần một số biến chỉ số và biến kết quả. Một thuật toán tạo thêm mảng có kích thước tỷ lệ với `n` có thể cần `O(n)` bộ nhớ phụ trợ. Khi so sánh, phải dùng cùng một quy ước tính bộ nhớ để tránh kết luận sai lệch.

## 6. Vì sao kết quả phân tích có thể khác phép đo trên máy thật?

Phân tích tiệm cận cho biết xu hướng tăng trưởng khi đầu vào lớn. Thời gian đo trên máy thật còn phụ thuộc vào nhiều yếu tố:

| Yếu tố | Ảnh hưởng có thể có |
|---|---|
| CPU và tập lệnh | Một số phép toán được hỗ trợ trực tiếp; tốc độ và khả năng xử lý song song khác nhau giữa các bộ xử lý. |
| Cache và tính cục bộ dữ liệu | Truy cập dữ liệu liền kề có thể hiệu quả hơn việc nhảy qua nhiều vùng nhớ. |
| Trình biên dịch và môi trường chạy | Tối ưu hóa, thông dịch, JIT và quản lý bộ nhớ làm thay đổi chi phí thực thi. |
| Hệ điều hành và tải hệ thống | Tiến trình có thể phải chờ lập lịch, tranh chấp CPU hoặc chịu áp lực bộ nhớ. |
| Thiết bị và I/O | Đọc tệp, truy cập mạng và ghi dữ liệu có thể tốn nhiều thời gian hơn phép tính trong CPU. |
| Đặc điểm đầu vào | Phân phối dữ liệu, mức độ lặp lại và khả năng dự đoán nhánh có thể làm thay đổi thời gian thực tế. |

Ví dụ, hai thuật toán đều có độ phức tạp `O(n)` nhưng một thuật toán duyệt mảng liên tục, còn thuật toán kia thường xuyên truy cập các vị trí rời rạc. Thuật toán đầu có thể tận dụng cache tốt hơn. Tương tự, một thuật toán có độ phức tạp `O(n log n)` có thể chạy nhanh hơn thuật toán `O(n²)` khi `n` còn nhỏ, do hằng số chi phí và chi phí khởi tạo khác nhau.

Điều này không làm mất giá trị của phân tích tiệm cận. Phân tích cung cấp cách dự đoán khả năng mở rộng khi quy mô tăng; phép đo cho biết hành vi của một cách cài đặt trong một môi trường cụ thể. Hai phương pháp trả lời các câu hỏi khác nhau và nên được dùng bổ sung cho nhau.

## 7. Đo thực nghiệm có kiểm soát

Để đo một chương trình có ý nghĩa, trước hết cần xác định đại lượng muốn quan sát: thời gian chạy, bộ nhớ đỉnh, thông lượng, độ trễ hay chi phí I/O. Sau đó thiết kế dữ liệu thử nghiệm và quy trình đo phù hợp.

Một quy trình cơ bản gồm:

1. **Xác định câu hỏi:** ví dụ, thời gian tìm kiếm tăng thế nào khi số phần tử tăng gấp đôi?
2. **Chọn đầu vào đại diện:** gồm nhiều kích thước và các trường hợp như dữ liệu ngẫu nhiên, đã sắp xếp, dữ liệu trùng lặp hoặc không tìm thấy kết quả.
3. **Kiểm tra tính đúng đắn:** xác nhận các cách cài đặt trả về kết quả tương đương trước khi so sánh tốc độ.
4. **Kiểm soát môi trường:** ghi lại phần cứng, hệ điều hành, phiên bản ngôn ngữ, trình biên dịch và các thiết lập quan trọng; hạn chế tác vụ nền gây nhiễu.
5. **Đo nhiều lần:** thực hiện khởi động làm nóng khi môi trường chạy có cơ chế tối ưu trong lúc chạy, lặp lại phép đo và báo cáo thống kê phù hợp như trung vị hoặc phân vị.
6. **Tách các thành phần chi phí:** nếu muốn đo thuật toán, tránh gộp thời gian tạo dữ liệu, đọc tệp hoặc in kết quả vào phép đo mà không nêu rõ.
7. **Trình bày kết quả cùng giới hạn:** nêu kích thước, loại đầu vào, đơn vị đo và điều kiện thử nghiệm để người khác có thể diễn giải hoặc tái lập.

Một lần chạy đơn lẻ không đủ để đại diện cho hiệu năng. Thời gian có thể dao động do lập lịch, cache, thu gom rác, hoạt động nền hoặc tải mạng. Cũng không nên dùng một bộ dữ liệu rất nhỏ để kết luận về khả năng mở rộng. Khi cần hiểu nguyên nhân chậm, hãy dùng công cụ profiling để xác định phần chương trình tiêu tốn thời gian hoặc bộ nhớ nhiều nhất.

## 8. Ví dụ lựa chọn thuật toán theo điều kiện bài toán

Giả sử cần kiểm tra xem một giá trị `x` có xuất hiện trong dãy `A` hay không.

| Phương pháp | Điều kiện | Chi phí tìm kiếm | Chi phí bổ sung hoặc chuẩn bị |
|---|---|---|---|
| Tìm kiếm tuyến tính | Dãy có thể chưa sắp xếp | `O(n)` trong trường hợp xấu nhất | Không cần cấu trúc phụ đáng kể |
| Tìm kiếm nhị phân | Dãy đã sắp xếp và truy cập theo chỉ số hiệu quả | `O(log n)` | Nếu phải sắp xếp trước, bước chuẩn bị thường tốn `O(n log n)` |
| Tạo tập băm rồi tra cứu | Cần nhiều lần kiểm tra thành viên | Trung bình kỳ vọng `O(1)` cho mỗi lần tra cứu trong mô hình băm phù hợp | Xây dựng tập thường tốn `O(n)` kỳ vọng và dùng thêm `O(n)` bộ nhớ |

Nếu chỉ tìm một lần trên một dãy chưa sắp xếp, duyệt tuyến tính có thể là lựa chọn hợp lý vì không phải trả chi phí sắp xếp hoặc xây dựng cấu trúc phụ. Nếu dãy đã được sắp xếp và có nhiều lần tìm kiếm, tìm kiếm nhị phân có thể phù hợp hơn. Nếu cần tra cứu thành viên rất nhiều lần và chấp nhận bộ nhớ bổ sung, tập băm có thể giảm chi phí kỳ vọng cho mỗi lần tra cứu.

Ví dụ này cho thấy không thể chọn thuật toán chỉ bằng cách nhìn vào một con số độ phức tạp. Cần xem xét số lần truy vấn, trạng thái dữ liệu, chi phí chuẩn bị, bộ nhớ sẵn có và yêu cầu về kết quả. Khi triển khai trên máy thật, cũng cần đo trên dữ liệu đại diện để kiểm tra xem giả định của mô hình có phản ánh môi trường sử dụng hay không.

## 9. Cách tiếp cận khi phân tích một chương trình

Khi gặp một bài toán hoặc đoạn mã mới, có thể đi theo trình tự sau:

1. **Đọc đặc tả:** xác định đầu vào, đầu ra, ràng buộc và các trường hợp biên.
2. **Mô tả ý tưởng thuật toán:** viết các bước hoặc giả mã trước khi tập trung vào cú pháp.
3. **Kiểm tra tính đúng đắn:** lập luận vì sao thuật toán luôn kết thúc và tạo ra kết quả hợp lệ; dùng bất biến, quy nạp hoặc phản chứng khi phù hợp.
4. **Xác định kích thước đầu vào và mô hình chi phí:** chọn đại lượng `n`, xác định thao tác nào được tính và giả định về cấu trúc dữ liệu.
5. **Phân tích thời gian và bộ nhớ:** xét vòng lặp, lời gọi đệ quy, cấu trúc dữ liệu, trường hợp tốt/xấu/trung bình và các phép biến đổi cần thiết.
6. **Đối chiếu với máy thực:** xem xét cache, cấp phát, I/O, môi trường chạy và khả năng song song nếu các yếu tố đó ảnh hưởng đáng kể.
7. **Đo và diễn giải:** kiểm tra tính đúng đắn, thiết kế benchmark có kiểm soát, rồi giải thích kết quả trong đúng phạm vi thử nghiệm.

Các phần tiếp theo của module sẽ phát triển từng công cụ phân tích sâu hơn. Phân tích vòng lặp giúp đếm số lần thực hiện thao tác; hệ thức truy hồi mô tả thuật toán chia để trị và đệ quy; phân tích khấu hao đánh giá chi phí trung bình trên một chuỗi thao tác; xác suất hỗ trợ phân tích hành vi kỳ vọng; cận dưới và độ khó giúp hiểu giới hạn của mọi lời giải; còn thuật toán song song và chi phí I/O mở rộng mô hình khi tài nguyên tính toán không chỉ là một CPU thực hiện tuần tự.

Điểm khởi đầu của mọi phân tích vẫn là hiểu đúng bài toán và thuật toán. Khi đặc tả rõ ràng, lập luận đúng đắn vững chắc và mô hình chi phí được nêu minh bạch, ta có thể giải thích cả xu hướng lý thuyết lẫn kết quả đo được của chương trình trên máy thực.
