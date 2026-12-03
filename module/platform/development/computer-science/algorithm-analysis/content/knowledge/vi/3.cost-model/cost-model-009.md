# Chi phí gọi hàm thư viện phụ thuộc dữ liệu và cách cài đặt

Một lời gọi hàm thư viện thường trông rất ngắn trong mã nguồn, nhưng phần công việc bên trong có thể lớn và thay đổi theo dữ liệu đầu vào. `len(items)` có thể chỉ đọc một trường lưu sẵn; `item in items` có thể duyệt hàng nghìn phần tử; `items.sort()` có thể so sánh và di chuyển rất nhiều giá trị. Vì vậy, không thể suy ra chi phí của một thao tác chỉ từ số ký tự trong lời gọi hàm hoặc từ việc nó nằm trong thư viện chuẩn.

Khi phân tích thuật toán, cần tách chi phí gọi hàm khỏi chi phí thực hiện chức năng mà hàm cung cấp. Chi phí còn phụ thuộc vào số lượng và kích thước dữ liệu, trạng thái ban đầu, cấu trúc dữ liệu, hàm so sánh hoặc callback, cấp phát bộ nhớ, runtime và cách thư viện được cài đặt. Một lời gọi có thể có chi phí gần hằng số trong một trường hợp, nhưng tăng tuyến tính hoặc lớn hơn trong trường hợp khác.

Trong mô-đun `COMPUTER_SCIENCE_ALGORITHM_ANALYSIS`, người học đánh giá tính đúng đắn, thời gian và bộ nhớ bằng ký pháp tiệm cận, phân tích vòng lặp, hệ thức truy hồi, khấu hao và xác suất. Việc hiểu chi phí của hàm thư viện giúp áp dụng các mô hình đó vào chương trình thực tế, đồng thời kết nối phân tích lý thuyết với cài đặt, I/O và đo thực nghiệm.

## 1. Một lời gọi hàm gồm những phần chi phí nào?

Có thể mô tả khái quát chi phí của một lời gọi hàm như sau:

\[
T_{call}(x) = C_{dispatch} + T_{implementation}(x) + T_{extra}(x)
\]

Trong đó:

- `C_dispatch` là chi phí điều khiển lời gọi, truyền tham số, tạo khung gọi hàm hoặc tra cứu phương thức. Trong một mô hình đơn giản, phần này thường được xem là hằng số.
- `T_implementation(x)` là chi phí thuật toán mà hàm thực hiện trên đầu vào `x`, chẳng hạn duyệt, so sánh, sắp xếp, băm hoặc sao chép dữ liệu.
- `T_extra(x)` bao gồm các công việc phụ có thể phát sinh như cấp phát và giải phóng bộ nhớ, gọi callback, chuyển đổi kiểu, đồng bộ, đọc ghi dữ liệu hoặc xử lý ngoại lệ.

Đây là cách phân rã để suy nghĩ về chi phí, không phải công thức cố định cho mọi runtime. Một trình biên dịch có thể inline hàm và loại bỏ một phần chi phí gọi; một hàm thư viện có thể chuyển công việc sang mã native; một lời gọi I/O có thể phải chờ thiết bị hoặc mạng. Điều quan trọng là xác định phần nào chi phối bài toán đang phân tích.

Nếu gọi một hàm có chi phí `T(n)` bên trong vòng lặp `n` lần, tổng chi phí không còn là chi phí của một lần gọi. Với số lần gọi cố định là `n`, tổng chi phí có dạng `n × T(n)` nếu mỗi lần xử lý dữ liệu kích thước tương đương. Nếu kích thước dữ liệu thay đổi theo lần gọi, cần cộng chi phí từng lần thay vì nhân máy móc với một giá trị duy nhất.

## 2. Tên hàm giống nhau nhưng hợp đồng chi phí có thể khác

Tên gọi của API không cho biết đầy đủ độ phức tạp. Cần đọc tài liệu của ngôn ngữ và thư viện để tìm hiểu:

- Độ phức tạp thời gian được bảo đảm, trung bình hay chỉ là đặc điểm của một triển khai.
- Độ phức tạp bộ nhớ phụ và việc hàm có tạo bản sao hay không.
- Hàm có thay đổi dữ liệu đầu vào hay tạo kết quả mới.
- Kết quả có phụ thuộc vào trạng thái dữ liệu, phân phối khóa hoặc thứ tự đầu vào không.
- Hàm có gọi mã do người dùng cung cấp, thực hiện I/O hoặc có thể chờ tài nguyên bên ngoài không.

Tài liệu API thường mô tả hành vi và điều kiện sử dụng; không phải tài liệu nào cũng cam kết một mức Big-O cho mọi phiên bản. Nếu độ phức tạp là yếu tố quan trọng của thiết kế, hãy kiểm tra tài liệu đúng ngôn ngữ, phiên bản và triển khai đang dùng. Không nên biến một quan sát trên máy hiện tại thành bảo đảm chung cho mọi môi trường.

Một ví dụ đơn giản là `len(items)` trong Python. Với các kiểu dựng sẵn như `list`, `tuple` và `dict`, độ dài được lưu trong cấu trúc dữ liệu nên thao tác có chi phí `O(1)`. Nhưng với một đối tượng tự định nghĩa, `len(obj)` có thể gọi phương thức `obj.__len__()` do lập trình viên viết. Phương thức đó có thể chỉ trả về một trường, hoặc có thể tự duyệt dữ liệu. Vì vậy, cùng cú pháp `len(...)` chưa chắc đồng nghĩa với cùng chi phí.

## 3. Chi phí phụ thuộc số lượng phần tử và cách truy cập

### Kiểm tra phần tử trong danh sách

Với danh sách không sắp xếp, biểu thức `x in values` thường kiểm tra lần lượt các phần tử cho đến khi tìm thấy `x` hoặc hết danh sách. Nếu danh sách có `n` phần tử, số lần so sánh có thể từ một đến `n`.

```python
values = [12, 7, 25, 9, 18]
found = 25 in values
```

Trong mô hình mỗi phép so sánh có chi phí hằng số, trường hợp xấu nhất có chi phí `Θ(n)`. Tuy nhiên, nếu phép so sánh cũng phụ thuộc kích thước giá trị, cần tính cả chi phí đó. Ví dụ, so sánh hai chuỗi có thể phải kiểm tra nhiều ký tự trước khi xác định chúng khác nhau hoặc bằng nhau. Nếu mỗi phép so sánh có thể tốn đến `O(L)` với độ dài chuỗi tối đa `L`, một cận đơn giản cho tìm kiếm tuyến tính là `O(nL)`.

### Tra cứu trong bảng băm

Nếu dữ liệu được lưu trong một bảng băm như `dict` hoặc `set`, tra cứu thường có chi phí trung bình `O(1)` khi hàm băm phân bố tốt và chi phí băm, so sánh khóa được xem là hằng số. Đây là kết quả kỳ vọng theo giả định của mô hình, không phải bảo đảm rằng mọi truy vấn đều thực hiện đúng một thao tác.

Va chạm băm có thể khiến cấu trúc phải kiểm tra nhiều khóa. Trong trường hợp xấu, số bước có thể tăng theo số phần tử. Chi phí thực tế còn phụ thuộc vào việc tính hàm băm và so sánh khóa. Với khóa là chuỗi dài, việc tính hash hoặc so sánh có thể phụ thuộc độ dài chuỗi; một số runtime có thể lưu lại hash đã tính để tái sử dụng. Chi tiết này thuộc về triển khai cụ thể.

| Thao tác | Mô hình chi phí thường dùng | Yếu tố cần kiểm tra |
|---|---|---|
| `x in list` | `O(n)` | Vị trí phần tử, số phần tử, chi phí so sánh |
| `x in set` | Trung bình `O(1)`, trường hợp xấu có thể `O(n)` | Phân bố hash, va chạm, chi phí hash và equality |
| `key in dict` | Trung bình `O(1)`, trường hợp xấu có thể `O(n)` | Đặc điểm khóa và triển khai bảng băm |
| `len(list)` | `O(1)` với kiểu dựng sẵn | Có phải kiểu dựng sẵn hay đối tượng tùy biến |

Ví dụ cho thấy lựa chọn cấu trúc dữ liệu có thể làm thay đổi chi phí của cùng một thao tác logic. Nếu thực hiện rất nhiều phép kiểm tra thành viên, chuyển dữ liệu sang `set` có thể giảm chi phí truy vấn trung bình, nhưng việc xây dựng tập hợp ban đầu cũng tốn thời gian và bộ nhớ. Cần tính cả chi phí chuẩn bị khi so sánh tổng thể.

## 4. Chi phí có thể phụ thuộc trạng thái trước đó

Một lời gọi hàm không phải lúc nào cũng có chi phí giống nhau trên cùng một kích thước dữ liệu. Trạng thái của cấu trúc dữ liệu trước khi gọi có thể làm thay đổi lượng công việc.

### Thêm phần tử vào danh sách động

Trong nhiều ngôn ngữ, danh sách động được cài đặt bằng một vùng nhớ liên tục có sức chứa lớn hơn hoặc bằng số phần tử hiện tại. Khi còn chỗ, thao tác thêm phần tử có thể chỉ ghi phần tử vào vị trí kế tiếp. Khi vùng nhớ đầy, thư viện có thể cấp phát vùng lớn hơn và sao chép các phần tử cũ sang đó.

Vì vậy, một lần `append` có thể tốn `O(1)` khi còn dung lượng, nhưng lần làm tăng dung lượng có thể tốn `O(n)`. Dù vậy, nếu chiến lược tăng dung lượng phù hợp, chi phí khấu hao của mỗi lần thêm trên một chuỗi dài thao tác thường là `O(1)`. Đây là ví dụ điển hình cho phân tích khấu hao: chi phí trung bình trên chuỗi thao tác được giới hạn, dù một vài thao tác riêng lẻ đắt hơn.

```python
items = []
for value in incoming_values:
    items.append(value)
```

Không nên kết luận rằng mọi lần `append` đều có thời gian cố định. Kết luận chính xác hơn là chi phí khấu hao của chuỗi thao tác thêm phần tử là hằng số trong mô hình mảng động có chiến lược tăng dung lượng phù hợp. Chi tiết hệ số tăng và cách cấp phát tùy triển khai.

### Sắp xếp phụ thuộc thứ tự ban đầu

Sắp xếp thường được mô tả bằng cận `O(n log n)` cho các thuật toán so sánh hiệu quả trong trường hợp xấu nhất. Tuy nhiên, một số triển khai tận dụng các đoạn dữ liệu đã có thứ tự. Khi đầu vào đã gần được sắp xếp, số phép so sánh và di chuyển thực tế có thể thấp hơn đáng kể so với đầu vào xáo trộn.

Trong Python, `list.sort()` và `sorted()` sử dụng thuật toán sắp xếp ổn định có tính thích nghi với các đoạn đã có thứ tự trong triển khai CPython. Đây là đặc điểm triển khai cần kiểm tra theo phiên bản, không nên mặc định cho mọi ngôn ngữ hoặc mọi thư viện có hàm tên `sort`.

Chi phí sắp xếp còn phụ thuộc vào hàm khóa hoặc phép so sánh. Khi dùng `key=...`, việc tính khóa có thể cần được thực hiện cho từng phần tử; nếu hàm khóa xử lý dữ liệu lớn hoặc gọi dịch vụ bên ngoài, phần chi phí này có thể đáng kể. Một mô hình tổng quát có thể viết:

\[
T_{sort}(n) = T_{key}(n) + T_{order}(n) + T_{move}(n)
\]

Trong đó `T_key` là chi phí tạo khóa, `T_order` là chi phí so sánh hoặc xác định thứ tự, và `T_move` là chi phí di chuyển phần tử. Biểu thức giúp tách các nguồn chi phí; bậc chính xác phụ thuộc thuật toán và cách cài đặt.

## 5. Kích thước nội dung quan trọng hơn số lượng đối tượng

Đếm số phần tử chưa đủ nếu mỗi phần tử có kích thước rất khác nhau. Một thao tác sao chép danh sách có `n` phần tử thường cần `O(n)` thao tác tham chiếu, nhưng nếu sao chép sâu các đối tượng bên trong, lượng công việc còn phụ thuộc tổng số đối tượng có thể truy cập trong đồ thị tham chiếu.

Tương tự, nối chuỗi cần xem xét tổng độ dài nội dung. Giả sử có `k` mảnh chuỗi với tổng số ký tự đầu ra là `S`. Hàm nối được thiết kế để ghép nhiều mảnh như `join` thường có chi phí tỷ lệ với số mảnh và tổng kích thước kết quả, tức xấp xỉ `O(k + S)` trong mô hình thao tác ký tự và cấp phát đầu ra.

```python
parts = ["algorithm", "analysis", "cost"]
text = " ".join(parts)
```

Ngược lại, việc nối lặp một chuỗi bất biến có thể phải tạo chuỗi mới và sao chép nội dung đã có ở mỗi bước:

```python
result = ""
for part in parts:
    result += part
```

Trong mô hình tổng quát không có tối ưu đặc biệt, nếu nối `k` mảnh có độ dài tương đương, tổng số ký tự bị sao chép có thể tăng theo `1 + 2 + ... + k`, tức `Θ(k²)` khi kích thước mỗi mảnh cố định. Một số runtime có thể tối ưu một số trường hợp nối chuỗi, nhưng không nên dựa vào tối ưu phụ thuộc triển khai như một bảo đảm thuật toán. Khi ghép nhiều mảnh, tích lũy vào danh sách rồi dùng `join` thường thể hiện rõ hơn mục tiêu chi phí tuyến tính theo tổng kích thước kết quả.

## 6. Hàm thư viện có thể gọi thêm mã khác

Một hàm thư viện có thể nhận callback, hàm khóa, comparator, predicate hoặc đối tượng tùy biến. Khi đó, chi phí không chỉ đến từ thuật toán nội bộ của thư viện mà còn từ mã do chương trình cung cấp.

Ví dụ, lọc một danh sách thường cần kiểm tra điều kiện cho từng phần tử:

```python
selected = [x for x in values if predicate(x)]
```

Nếu `predicate` có chi phí `C_p`, việc kiểm tra `n` phần tử có chi phí xấp xỉ `O(n × C_p)` cộng chi phí tạo kết quả. Nếu `predicate` thực hiện tìm kiếm tuyến tính trên một danh sách khác có `m` phần tử, tổng chi phí có thể lên tới `O(nm)`. Nếu thay danh sách tra cứu bằng tập hợp phù hợp, chi phí kỳ vọng có thể giảm xuống gần `O(n)` sau khi tính chi phí xây dựng tập hợp.

Khi dùng API nhận callback, cần hỏi:

- Callback được gọi bao nhiêu lần trong trường hợp tốt, trung bình và xấu nhất?
- Mỗi lần gọi xử lý bao nhiêu dữ liệu?
- Callback có cấp phát bộ nhớ, thực hiện I/O hoặc gọi tiếp một hàm tốn kém không?
- Thư viện có lưu kết quả callback để tái sử dụng hay gọi lại nhiều lần?

Không nên giả định callback luôn là một thao tác hằng số. Nếu hàm so sánh gọi truy vấn cơ sở dữ liệu hoặc xử lý chuỗi dài, chi phí đó có thể chi phối toàn bộ thuật toán sắp xếp hoặc lọc.

## 7. Bộ nhớ và I/O cũng là một phần của chi phí hàm

Hàm thư viện có thể tạo cấu trúc tạm, sao chép dữ liệu hoặc giữ tham chiếu đến đầu vào. Chẳng hạn, một hàm trả về danh sách mới có thể cần bộ nhớ tỷ lệ với số phần tử đầu ra. Một thao tác tại chỗ có thể giảm bộ nhớ phụ nhưng làm thay đổi dữ liệu ban đầu. Cần phân biệt:

- **Bộ nhớ đầu ra:** không gian cần để giữ kết quả mà bài toán yêu cầu.
- **Bộ nhớ phụ:** không gian tạm mà thuật toán sử dụng ngoài đầu vào và đầu ra.
- **Bộ nhớ được giữ lại:** dữ liệu hoặc cache tồn tại sau khi lời gọi kết thúc.

Nếu hàm thư viện đọc tệp, truy vấn mạng hoặc truy cập cơ sở dữ liệu, thời gian chờ I/O có thể lớn hơn nhiều so với chi phí gọi hàm. Khi đó, số byte, số lần đọc ghi, số yêu cầu mạng, độ trễ và khả năng đệm dữ liệu là những đại lượng đáng quan tâm. Một API bất đồng bộ cũng có thể trả về nhanh vì chỉ lên lịch công việc; điều đó không có nghĩa toàn bộ công việc đã hoàn tất.

## 8. Cách lập mô hình cho một lời gọi thư viện

Khi cần phân tích một lời gọi cụ thể, hãy thực hiện các bước sau:

1. **Xác định API và môi trường.** Ghi tên thư viện, ngôn ngữ, phiên bản và triển khai nếu chúng ảnh hưởng đến bảo đảm chi phí.
2. **Xác định kích thước dữ liệu.** Có thể cần số phần tử `n`, tổng số byte `S`, độ dài khóa `L`, số truy vấn `q` hoặc số đối tượng được duyệt.
3. **Tách phần điều khiển khỏi phần xử lý.** Ước lượng chi phí dispatch của lời gọi và phân tích thuật toán thực sự bên trong.
4. **Xem trạng thái đầu vào.** Kiểm tra dữ liệu đã sắp xếp chưa, cấu trúc có đủ dung lượng không, bảng băm có va chạm không, cache có sẵn không.
5. **Tính chi phí mã phụ.** Cộng chi phí của callback, hàm khóa, comparator, cấp phát, sao chép và I/O.
6. **Chọn trường hợp phân tích.** Nêu rõ đang xét trường hợp xấu nhất, kỳ vọng hay chi phí khấu hao trên một chuỗi thao tác.
7. **Kiểm tra tài liệu và đo thực nghiệm.** Đối chiếu mô hình với cam kết của API và đo trên dữ liệu đại diện khi hiệu năng thực tế quan trọng.

Ví dụ, nếu một vòng lặp gọi `x in values` với `n` phần tử cho mỗi phần tử trong danh sách `items` có `q` phần tử, mô hình tìm kiếm tuyến tính cho trường hợp xấu nhất là `O(qn)`, giả sử phép so sánh có chi phí hằng số. Nếu `values` được chuyển thành một `set`, tổng chi phí gồm chi phí xây dựng tập hợp và `q` lần tra cứu kỳ vọng; với hash và equality có chi phí hằng số, mô hình thường là `O(n + q)` kỳ vọng. Kết luận cần kèm giả định về phân bố hash, loại khóa và việc có thể tái sử dụng tập hợp hay không.

## 9. Đo thực nghiệm để kiểm tra giả định

Đo thời gian của một lời gọi đơn lẻ thường không đủ để phân biệt chi phí điều khiển với chi phí xử lý. Với thao tác rất nhanh, nhiễu đo, bộ nhớ đệm và chi phí khởi động có thể lớn hơn thời gian của chính thao tác. Nên đo một chuỗi thao tác đủ lớn, lặp lại nhiều lần và dùng dữ liệu có kích thước, cấu trúc khác nhau.

Một phép thử hữu ích có thể thay đổi lần lượt:

- Số phần tử và tổng kích thước nội dung.
- Dữ liệu ngẫu nhiên, đã sắp xếp, gần sắp xếp hoặc có nhiều giá trị trùng.
- Khóa có hash phân bố tốt và các trường hợp có nhiều va chạm nếu kiểm soát được.
- Trạng thái bộ nhớ đệm và việc dữ liệu nằm trong RAM hay phải đọc từ thiết bị lưu trữ.
- Phiên bản runtime, thư viện và cấu hình tối ưu hóa.

Ghi nhận cả thời gian và bộ nhớ khi cần. Giữ cùng điều kiện chạy giữa các phương án và tách chi phí chuẩn bị như xây dựng `set`, tạo khóa hoặc đọc tệp khỏi chi phí truy vấn nếu muốn so sánh riêng từng giai đoạn. Khi đánh giá toàn bộ tác vụ, cộng lại các chi phí chuẩn bị và vận hành để tránh chọn phương án nhanh ở một bước nhưng tốn kém hơn tổng thể.

## 10. Những kết luận cần tránh

- “Một lời gọi hàm chỉ tốn `O(1)`” vì bản thân cú pháp gọi hàm có chi phí điều khiển nhỏ. Phần thực hiện bên trong có thể duyệt, sắp xếp, sao chép hoặc chờ I/O.
- “Hàm thư viện luôn nhanh” vì mã thư viện được tối ưu. Thuật toán bên trong vẫn phụ thuộc kích thước và đặc điểm dữ liệu.
- “Tra cứu bảng băm luôn là `O(1)`.” Đây thường là chi phí kỳ vọng dưới các giả định về hash, khóa và triển khai; trường hợp xấu có thể lớn hơn.
- “Mỗi lần thêm phần tử đều có chi phí giống nhau.” Cấp phát lại vùng nhớ có thể làm một thao tác riêng lẻ đắt hơn, dù chi phí khấu hao trên chuỗi thao tác là hằng số.
- “Hai hàm cùng tên có cùng độ phức tạp ở mọi ngôn ngữ.” Hợp đồng API và cách cài đặt có thể khác nhau.
- “Đo nhanh một lần chứng minh được Big-O.” Đo thực nghiệm phản ánh môi trường và dữ liệu đã thử; phân tích cần mô hình và giả định rõ ràng.

Khi đọc hoặc viết mã sử dụng thư viện, hãy xem mỗi lời gọi như một thuật toán cần được phân tích. Xác định dữ liệu mà nó xử lý, số lần nó được gọi, công việc bên trong, chi phí phụ và bảo đảm của triển khai. Nhờ đó, việc dùng API tiện lợi vẫn đi kèm một ước lượng có căn cứ về thời gian và bộ nhớ khi quy mô đầu vào thay đổi.
