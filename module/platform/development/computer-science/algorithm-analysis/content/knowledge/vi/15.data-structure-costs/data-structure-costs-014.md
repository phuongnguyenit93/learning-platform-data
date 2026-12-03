# Không coi thao tác thư viện là hằng số chỉ vì có một lời gọi

Một lời gọi hàm trong mã nguồn có thể che giấu rất nhiều công việc. Lệnh `list.insert(0, x)` nhìn chỉ có một dòng, nhưng với mảng động, thư viện có thể phải dịch chuyển gần như toàn bộ phần tử. Lệnh `map.get(key)` cũng chỉ là một lời gọi, nhưng chi phí phụ thuộc hàm băm, phép so sánh khóa, số va chạm và cách tổ chức bảng.

Khi phân tích thuật toán, không được suy ra độ phức tạp từ số dòng mã hoặc số lần gọi API. Cần xem hợp đồng của thao tác, cấu trúc dữ liệu bên dưới, kích thước dữ liệu bị xử lý và chi phí của các hàm mà ta truyền vào thư viện. Một API có thể có cận trường hợp xấu nhất, cận kỳ vọng hoặc cận khấu hao khác nhau; phải ghi rõ đang dùng loại bảo đảm nào.

Bài học này trình bày cách đọc chi phí ẩn trong thao tác thư viện, cách phân tích các API phổ biến và cách kết hợp chi phí của thư viện với chi phí thuật toán do ta viết. Mục tiêu là biến một lời gọi tưởng như nguyên tử thành mô hình chi phí có thể kiểm chứng.

## 1. Một lời gọi API không đồng nghĩa với một phép toán

Trong mô hình RAM đơn giản, một phép gán biến hoặc một phép cộng trên số nguyên có độ rộng cố định thường được tính `O(1)`. Nhưng một lời gọi hàm có thể:

- Duyệt một tập hợp gồm `n` phần tử.
- Tìm kiếm hoặc so sánh nhiều khóa.
- Cấp phát một vùng nhớ mới và sao chép dữ liệu cũ.
- Gọi một hàm so sánh, hàm băm hoặc callback nhiều lần.
- Đọc hoặc ghi một lượng dữ liệu phụ thuộc kích thước đầu vào.
- Chờ khóa đồng bộ, truy cập đĩa hoặc gửi yêu cầu qua mạng.

Vì vậy, cần phân biệt **một lần gọi về mặt cú pháp** với **lượng công việc mà lần gọi đó thực hiện**.

Ví dụ:

```text
x = array[i]           // thường O(1) với mảng truy cập ngẫu nhiên
array.insert(0, x)     // O(n) với mảng động do dịch chuyển phần tử
set.contains(x)        // kỳ vọng O(1) với bảng băm phù hợp
list.contains(x)       // O(n) với danh sách tuần tự
sort(items)            // thường O(n log n) phép so sánh
```

Tên phương thức không đủ để xác định chi phí. Cần biết loại cấu trúc dữ liệu, hợp đồng của API và giả định về dữ liệu.

## 2. Mô hình hóa chi phí của một thao tác thư viện

Một cách phân rã hữu ích là:

\[
T_{call}=T_{dispatch}+T_{core}+T_{callback}+T_{memory}+T_{I/O}.
\]

Trong đó:

- `T_dispatch`: chi phí gọi hàm, phân giải phương thức hoặc kiểm tra tham số.
- `T_core`: công việc chính của thao tác trên cấu trúc dữ liệu.
- `T_callback`: chi phí hàm băm, so sánh, predicate, comparator hoặc callback do người dùng cung cấp.
- `T_memory`: cấp phát, sao chép, mở rộng dung lượng hoặc thu hồi bộ nhớ.
- `T_I/O`: đọc, ghi, truy cập tệp, cơ sở dữ liệu hoặc mạng nếu thao tác có thực hiện I/O.

Đây là cách phân loại để tránh bỏ sót thành phần; không phải lúc nào các khoản cũng tách rời hoàn toàn. Khi nhiều thành phần chạy tuần tự, tổng thời gian là tổng chi phí; khi chúng chồng lấp hoặc chạy song song, cần mô hình phù hợp hơn.

Trong phân tích tiệm cận, nếu một thao tác đi qua `n` phần tử và mỗi lần xử lý phần tử có chi phí `C`, thời gian có dạng `O(nC)`. Nếu `C=O(1)`, kết quả là `O(n)`. Nếu callback xử lý một chuỗi dài `k`, chi phí có thể là `O(nk)` hoặc phụ thuộc tổng độ dài dữ liệu.

## 3. Đọc đúng loại bảo đảm: worst-case, expected và amortized

Tài liệu thư viện có thể ghi một thao tác là `O(1)`, nhưng ký hiệu đó có thể đang nói về những loại bảo đảm khác nhau.

### Trường hợp xấu nhất (worst-case)

Đây là chi phí lớn nhất của một thao tác trên mọi trạng thái hoặc đầu vào hợp lệ có kích thước đã cho:

\[
T_{worst}(n)=\max_{x\in I_n}T(x).
\]

Ví dụ, tìm kiếm trong danh sách tuần tự có thể phải kiểm tra toàn bộ `n` phần tử, nên worst-case là `O(n)`.

### Kỳ vọng (expected)

Chi phí kỳ vọng được tính theo một mô hình ngẫu nhiên, chẳng hạn hàm băm phân phối khóa hoặc lựa chọn ngẫu nhiên của thuật toán:

\[
T_{expected}(n)=\mathbb E[T(n)].
\]

Kết quả phải nêu giả định về phân phối hoặc nguồn ngẫu nhiên. Expected `O(1)` không có nghĩa mọi lần gọi đều tốn hằng số.

### Khấu hao (amortized)

Phân tích khấu hao xét tổng chi phí của một chuỗi thao tác, rồi chia cho số thao tác. Một thao tác riêng lẻ có thể tốn `O(n)`, nhưng tổng `m` thao tác có thể là `O(m)` hoặc `O(m log n)`.

\[
T_{amortized}(m)=\frac{\text{tổng chi phí của }m\text{ thao tác}}{m}.
\]

Khấu hao không cần giả định xác suất. Nó là bảo đảm trên chuỗi thao tác theo quy tắc của cấu trúc dữ liệu.

| Loại bảo đảm | Câu hỏi được trả lời | Có cần xác suất? |
| --- | --- | --- |
| Worst-case | Một lần gọi tệ nhất có thể tốn bao nhiêu? | Không |
| Expected | Chi phí trung bình theo phân phối đã nêu là bao nhiêu? | Có |
| Amortized | Tổng chi phí của một chuỗi thao tác được chặn thế nào? | Không nhất thiết |

Không nên đổi một bảo đảm amortized thành worst-case hoặc expected. Đây là ba phát biểu khác nhau.

## 4. Mảng động: append khác insert ở đầu

Mảng động lưu các phần tử liên tiếp trong bộ nhớ và có thể tăng dung lượng khi cần.

### Truy cập theo chỉ số

Với mảng có địa chỉ cơ sở `base`, kích thước phần tử cố định `w` và chỉ số hợp lệ `i`, địa chỉ phần tử được tính trực tiếp:

\[
address(A[i])=base+i\cdot w.
\]

Do đó, truy cập hoặc cập nhật một phần tử theo chỉ số thường là `O(1)`.

### Thêm vào cuối (append)

Nếu mảng còn chỗ, append ghi phần tử vào ô kế tiếp, thường `O(1)`. Khi hết dung lượng, thư viện có thể cấp phát vùng lớn hơn và sao chép `n` phần tử cũ, khiến lần gọi đó tốn `O(n)`.

Nếu dung lượng tăng theo cấp số nhân, chẳng hạn nhân đôi, tổng số phần tử được sao chép qua `m` lần append là:

\[
1+2+4+\cdots+2^k=O(m).
\]

Vì vậy, `m` lần append tốn tổng `O(m)` và chi phí khấu hao mỗi lần là `O(1)`. Một lần append riêng lẻ vẫn có thể tốn `O(n)` khi mở rộng.

### Chèn ở đầu hoặc giữa

Với mảng động, chèn tại vị trí `p` phải dịch các phần tử từ `p` trở đi sang phải để tạo ô trống. Số phần tử dịch chuyển tối đa là `n-p`, nên:

\[
T_{insert}(n,p)=O(n-p+1)=O(n).
\]

Chèn ở đầu thường `O(n)`, dù chỉ có một lời gọi API. Xóa ở đầu cũng thường phải dịch chuyển phần tử và có chi phí `O(n)`.

| Thao tác trên mảng động | Chi phí thường gặp |
| --- | --- |
| Đọc/ghi `A[i]` | `O(1)` worst-case |
| Append khi còn chỗ | `O(1)` worst-case cho lần gọi đó |
| Append qua chuỗi thao tác | `O(1)` amortized mỗi lần |
| Append khi phải mở rộng | `O(n)` worst-case cho lần gọi đó |
| Insert ở đầu/giữa | `O(n)` |
| Remove ở đầu/giữa | `O(n)` |
| Duyệt toàn bộ mảng | `O(n)` |

Các chi tiết tăng dung lượng và cận chính xác phụ thuộc thư viện. Nếu hợp đồng không cam kết chiến lược cấp phát, không nên tự khẳng định hệ số tăng hoặc cận khấu hao cụ thể.

## 5. Danh sách liên kết: chèn O(1) chỉ khi đã có vị trí

Với danh sách liên kết đơn, mỗi nút chứa giá trị và tham chiếu đến nút tiếp theo. Nếu đã có con trỏ đến nút cần chèn sau, thao tác đổi một vài liên kết có thể là `O(1)`.

Nhưng nếu API nhận một chỉ số `p`, thư viện phải đi từ đầu danh sách đến vị trí đó. Việc tìm nút mất `O(n)` trong trường hợp xấu nhất; sau đó chèn mới là `O(1)`. Tổng thao tác theo chỉ số vẫn là `O(n)`.

Điều này cho thấy phải tách **chi phí tìm vị trí** khỏi **chi phí thay đổi cấu trúc**. Tài liệu ghi “insert O(1)” có thể chỉ đúng khi đã có iterator hoặc tham chiếu đến vị trí.

Với danh sách liên kết đôi, xóa một nút cũng có thể `O(1)` khi đã có tham chiếu đến nút và cập nhật được cả liên kết trước/sau. Tìm nút theo giá trị vẫn có thể `O(n)`.

## 6. Bảng băm: tra cứu kỳ vọng hằng số nhưng không phải mọi trường hợp

Bảng băm ánh xạ khóa vào vị trí lưu trữ thông qua hàm băm. Với phân phối khóa tốt, hệ số tải được kiểm soát và hàm băm có chi phí hằng số, các thao tác tìm, thêm và xóa thường có chi phí kỳ vọng `O(1)`.

Tuy nhiên, có các chi phí ẩn:

- Tính hàm băm của khóa.
- Xử lý va chạm khi nhiều khóa rơi vào cùng vùng.
- So sánh khóa để xác nhận khớp.
- Mở rộng bảng và phân bố lại các phần tử.
- Cấp phát và quản lý bucket hoặc nút.

Nếu mọi khóa va chạm vào cùng một bucket trong cách triển khai dùng chuỗi, một thao tác tìm kiếm có thể phải kiểm tra `Θ(n)` khóa. Vì vậy, worst-case có thể là `O(n)` dù expected thường là `O(1)` trong mô hình phù hợp.

### Chi phí của khóa cũng quan trọng

Nếu khóa là chuỗi dài `k`, tính hash có thể tốn `O(k)` và phép so sánh hai chuỗi có thể tốn đến `O(k)` trong trường hợp xấu nhất. Khi đó, một tra cứu expected `O(1)` lần truy cập bucket vẫn có thể tốn `O(k)` để băm hoặc so sánh khóa.

Nếu có `c` lần so sánh khóa và mỗi lần so sánh tốn `O(k)`, phần chi phí so sánh là `O(ck)`. Không được xem hàm băm và phép so sánh là `O(1)` khi kích thước khóa không cố định.

## 7. Cây tìm kiếm cân bằng và map có thứ tự

Một map hoặc set có thứ tự thường được triển khai bằng cây tìm kiếm cân bằng. Tìm, chèn và xóa đi theo đường có chiều cao `O(log n)`, nên thường có worst-case `O(log n)` phép so sánh khóa.

Nhưng nếu comparator có chi phí `C_cmp`, thời gian có thể là:

\[
T_{lookup}=O(C_{cmp}\log n).
\]

Với khóa chuỗi dài `k`, comparator có thể tốn `O(k)`, dẫn đến cận `O(k log n)` trong trường hợp xấu nhất. Nếu comparator thực hiện I/O hoặc truy vấn bên ngoài, chi phí còn có thể lớn hơn nhiều.

Một lợi ích của cây có thứ tự là hỗ trợ truy vấn theo khoảng, phần tử nhỏ nhất/lớn nhất hoặc thứ hạng tùy cấu trúc. Đổi lại, mỗi thao tác thường cần `O(log n)` bước thay vì expected `O(1)` của bảng băm.

## 8. contains, indexOf và binarySearch không có cùng chi phí

Các API có tên gần nhau có thể dùng thuật toán khác nhau:

- `contains(x)` trên mảng hoặc danh sách tuần tự thường duyệt đến khi tìm thấy hoặc hết phần tử: worst-case `O(n)`.
- `indexOf(x)` cũng thường duyệt tuần tự và có chi phí so sánh cho từng phần tử.
- `contains(x)` trên hash set thường expected `O(1)` nếu giả định băm phù hợp.
- `contains(x)` trên cây set có thứ tự thường `O(log n)` phép so sánh.
- `binarySearch` dùng `O(log n)` phép so sánh trên dãy đã sắp xếp và có truy cập chỉ số `O(1)`.

Với danh sách liên kết, tìm kiếm nhị phân có thể giảm số phép so sánh xuống `O(log n)` nhưng việc đi đến phần tử giữa không phải `O(1)`. Nếu mỗi bước phải đi qua nhiều nút, tổng số bước điều hướng có thể là `O(n)`. Vì vậy, lợi ích `O(log n)` của binary search phụ thuộc khả năng truy cập ngẫu nhiên của cấu trúc.

## 9. sort: một lời gọi nhưng nhiều phép so sánh và di chuyển

Thao tác `sort(items)` có thể thực hiện hàng nghìn hoặc hàng triệu phép so sánh, đổi chỗ và sao chép. Với các thuật toán sắp xếp so sánh phổ biến, thời gian worst-case thường là `O(n log n)`, nhưng phải xem hợp đồng của thư viện cụ thể.

Nếu comparator có chi phí `C_cmp`, thời gian so sánh có thể là:

\[
O(n\log n\cdot C_{cmp}).
\]

Nếu so sánh hai chuỗi có độ dài tối đa `k`, một cận thô là `O(n log n · k)`. Nếu comparator gọi truy vấn mạng hoặc cơ sở dữ liệu, chi phí đó có thể chi phối toàn bộ quá trình sắp xếp.

Ngoài so sánh, cần xem:

- Thuật toán có sắp xếp tại chỗ hay tạo vùng đệm?
- Bộ nhớ phụ trợ là `O(1)`, `O(log n)` hay `O(n)`?
- Có bảo đảm ổn định (stable) không?
- Có tận dụng dãy con đã có thứ tự để chạy nhanh hơn không?
- Cận `O(n log n)` là worst-case, average-case hay chỉ là cận thường gặp?

Không nên suy ra bộ nhớ hoặc tính ổn định từ tên `sort`. Hai thư viện cùng cung cấp API sắp xếp có thể dùng thuật toán và bảo đảm khác nhau.

## 10. Chuỗi bất biến: nối chuỗi lặp có thể thành O(n²)

Trong nhiều ngôn ngữ, chuỗi là bất biến (immutable). Mỗi phép nối tạo ra một chuỗi mới và sao chép nội dung cũ cùng phần mới.

Xét:

```text
s = ""
for each piece in pieces:
    s = s + piece
```

Giả sử có `n` mảnh, mỗi mảnh dài `k` ký tự. Lần nối thứ `i` có thể sao chép khoảng `ik` ký tự. Tổng lượng dữ liệu được sao chép là:

\[
k(1+2+\cdots+n)=\Theta(kn^2).
\]

Trong khi tổng độ dài đầu ra chỉ là `kn`. Cách viết ngắn gọn bằng một phép nối trong vòng lặp có thể tạo chi phí bậc hai.

Một bộ dựng chuỗi (string builder) hoặc thao tác join thường có thể gom các mảnh và tạo đầu ra trong thời gian tỷ lệ với tổng độ dài:

\[
T_{join}=O\left(\sum_i |piece_i|+n\right).
\]

Chi phí chính xác phụ thuộc API và cách nó quản lý buffer. Nếu tổng độ dài đầu ra là `L`, mọi cách tạo đầy đủ chuỗi kết quả đều cần ít nhất `Ω(L)` thời gian để ghi các ký tự đầu ra.

## 11. Sao chép, chuyển đổi và serialize dữ liệu

Các thao tác có tên như `copy`, `clone`, `toArray`, `toList`, `map`, `filter` hoặc `serialize` thường phải duyệt dữ liệu.

Ví dụ:

- Sao chép mảng `n` phần tử thường là `Θ(n)` thời gian và `Θ(n)` bộ nhớ mới.
- Chuyển danh sách thành mảng thường cần `Θ(n)` thời gian và `Θ(n)` bộ nhớ.
- `filter` phải kiểm tra mọi phần tử, thường `Θ(n)` lần gọi predicate, cộng chi phí predicate và lưu kết quả.
- `map` tạo kết quả cho từng phần tử, thường `Θ(n)` lần gọi callback và bộ nhớ đầu ra `Θ(n)` nếu eager.
- Serialize cấu trúc có tổng kích thước biểu diễn `L` thường cần `Ω(L)` thời gian và ít nhất `Ω(L)` dung lượng đầu ra.

Nếu API trả về iterator hoặc stream lười (lazy), lời gọi tạo iterator có thể `O(1)`, nhưng việc tiêu thụ toàn bộ iterator mới thực hiện công việc `O(n)` hoặc hơn. Cần phân tích cả nơi tạo và nơi duyệt dữ liệu.

## 12. Heap và hàng đợi ưu tiên

Một hàng đợi ưu tiên thường được triển khai bằng heap nhị phân:

| Thao tác | Chi phí thường gặp |
| --- | --- |
| Xem phần tử ưu tiên nhất (peek) | `O(1)` |
| Thêm phần tử (push) | `O(log n)` |
| Lấy phần tử ưu tiên nhất (pop) | `O(log n)` |
| Xây heap từ `n` phần tử (heapify) | `O(n)` |

Một lời gọi `push` có thể đi lên qua `O(log n)` mức để khôi phục tính chất heap. Một lời gọi `pop` thường thay gốc bằng phần tử cuối rồi đi xuống cây, cũng `O(log n)`.

Nếu ta thêm `n` phần tử bằng cách gọi `push` lặp lại, tổng chi phí là `O(n log n)`. Nếu API cung cấp thao tác xây heap từ toàn bộ mảng, heapify bottom-up có thể tốn `O(n)`. Số lần gọi ít hơn không phải yếu tố quyết định; thuật toán bên trong API mới quyết định chi phí.

## 13. I/O, cơ sở dữ liệu và API từ xa

Một lời gọi thư viện có thể ẩn chi phí I/O lớn hơn nhiều so với phép toán CPU.

### Đọc và ghi tệp

Nếu đọc `B` byte, riêng việc chuyển dữ liệu có cận dưới `Ω(B)` thời gian theo mô hình tuần tự, chưa kể độ trễ mở tệp, hệ điều hành, thiết bị lưu trữ và xử lý nội dung. Đọc một khối lớn và đọc từng byte có thể có cùng bậc dữ liệu nhưng số lần gọi hệ thống và hiệu năng thực tế khác nhau.

### Truy vấn cơ sở dữ liệu

Một lệnh `SELECT` ngắn có thể:

- Quét toàn bộ bảng `n` dòng nếu không có chỉ mục phù hợp.
- Dùng chỉ mục để tìm vùng dữ liệu liên quan.
- Sắp xếp kết quả hoặc thực hiện phép nối (join).
- Đọc nhiều trang đĩa và truyền nhiều dòng qua mạng.

Chi phí phụ thuộc kế hoạch truy vấn, chỉ mục, số dòng phù hợp, kích thước bản ghi, bộ nhớ cache và số byte trả về. Không thể coi một truy vấn SQL là `O(1)` chỉ vì nó là một câu lệnh.

### API mạng

Một yêu cầu HTTP có thể chỉ là một lần gọi trong mã nguồn nhưng thời gian phụ thuộc độ trễ mạng, kích thước request/response, số lần retry, xử lý phía máy chủ và tải hệ thống. Trong phân tích thuật toán, nên tách số yêu cầu, tổng byte truyền và chi phí xử lý; nếu cần mô hình thời gian thực, thêm độ trễ cố định hoặc phân phối độ trễ phù hợp.

## 14. Callback và comparator có thể chi phối chi phí

Nhiều API nhận một hàm do người dùng cung cấp:

```text
items.sort(compare)
items.filter(predicate)
items.map(transform)
tree.search(key, comparator)
```

Nếu API gọi callback `r` lần và mỗi lần tốn `C`, tổng chi phí callback là:

\[
T_{callback}=O(rC).
\]

Ví dụ, `filter` thường gọi predicate một lần cho mỗi phần tử, nên nếu predicate quét một mảng khác dài `n`, tổng có thể là `O(n²)` dù bản thân `filter` chỉ có một lời gọi.

Tương tự, comparator trong sort có thể được gọi `O(n log n)` lần. Nếu comparator thực hiện truy cập thuộc tính tốn `O(k)`, tổng thời gian có thể là `O(kn log n)`.

Khi đọc mã dùng API callback, hãy đếm số lần callback có thể được gọi và phân tích chi phí của chính callback đó.

## 15. API lười và API eager

Hai API có thể trả về cùng một kiểu kết quả nhưng khác thời điểm thực hiện công việc.

- **Eager:** tính ngay và trả về kết quả đã được tạo. Lời gọi thường thực hiện toàn bộ vòng duyệt hoặc cấp phát.
- **Lazy:** tạo một iterator, generator hoặc pipeline mô tả công việc. Lời gọi ban đầu có thể rất rẻ; công việc diễn ra khi tiêu thụ phần tử.

Ví dụ:

```text
result = items.map(transform)       // có thể eager
stream = items.lazyMap(transform)   // có thể lazy

for x in stream:
    consume(x)                      // kích hoạt transform ở đây
```

Nếu chỉ đo thời gian tạo `stream`, ta chưa đo thời gian biến đổi tất cả phần tử. Cần đặt ranh giới đo đúng với lượng công việc thực sự được yêu cầu.

Lazy không có nghĩa là miễn phí. Nếu tiêu thụ toàn bộ `n` phần tử, tổng số lần biến đổi vẫn là `n`; lợi ích có thể đến từ tránh tạo mảng trung gian, dừng sớm hoặc ghép nhiều bước thành một lượt duyệt.

## 16. Chuỗi thao tác thư viện và tổng chi phí

Khi thuật toán gọi nhiều API, hãy cộng chi phí của từng thao tác theo số lần gọi.

Giả sử:

```text
for x in items:                  // n phần tử
    if lookup.contains(x):       // expected O(1)
        output.append(transform(x))
```

Nếu `contains` có expected `O(1)`, `transform` có chi phí `C_t`, và append có amortized `O(1)`, thì với `n` phần tử:

\[
T(n)=O(n(1+C_t))
\]

theo mô hình kỳ vọng/khấu hao phù hợp. Nếu `transform` quét toàn bộ `items`, `C_t=O(n)` và tổng thời gian trở thành `O(n²)`. Một thao tác có vẻ đơn giản bên trong vòng lặp có thể chi phối toàn bộ thuật toán.

Khi cộng các cận khác loại, cần giữ đúng loại bảo đảm. Chẳng hạn, nếu bảng băm chỉ có cận expected còn append có cận amortized, kết luận phải nêu rõ mô hình kết hợp và các giả định tương ứng, không được gọi chung là worst-case `O(n)`.

## 17. Cách kiểm tra độ phức tạp của API

Khi sử dụng một phương thức thư viện, hãy tìm các thông tin sau trong tài liệu chính thức hoặc mã nguồn của đúng phiên bản:

1. Cấu trúc dữ liệu mà API sử dụng.
2. Cận thời gian cho từng thao tác và loại bảo đảm: worst-case, expected hay amortized.
3. Điều kiện về kích thước, thứ tự hoặc phân phối dữ liệu.
4. Chi phí của comparator, hash function, predicate hoặc callback.
5. Có cấp phát, sao chép hoặc tạo kết quả mới không?
6. Có thực hiện I/O hoặc gọi dịch vụ bên ngoài không?
7. API là eager hay lazy; công việc diễn ra ở lời gọi hay lúc tiêu thụ kết quả?
8. Bảo đảm có thay đổi theo phiên bản hoặc kiểu cấu trúc cụ thể không?

Nếu tài liệu không nêu độ phức tạp, không nên tự suy diễn từ tên hàm. Có thể kiểm tra triển khai của đúng phiên bản hoặc đo thực nghiệm trên nhiều kích thước đầu vào, nhưng benchmark chỉ bổ sung bằng chứng thực tế, không thay thế một chứng minh worst-case.

## 18. Benchmark để phát hiện chi phí bị che giấu

Đo thực nghiệm hữu ích để phát hiện một giả định sai, chẳng hạn `insert(0, x)` tăng thời gian tuyến tính hoặc nối chuỗi lặp tăng gần bậc hai.

Một quy trình đo hợp lý:

1. Tạo dữ liệu có kích thước `n` tăng dần, ví dụ `n`, `2n`, `4n`.
2. Đo riêng thao tác cần kiểm tra, tránh để I/O hoặc khởi tạo không liên quan chi phối.
3. Lặp nhiều lần và báo cáo trung vị hoặc phân phối, không chỉ một lần đo.
4. Kiểm soát warm-up, JIT, cache, bộ gom rác và tải hệ thống nếu môi trường có các yếu tố đó.
5. Đo cả trường hợp thông thường và trường hợp bất lợi như va chạm hash hoặc mở rộng mảng.
6. Kiểm tra thời gian theo kích thước và lượng byte/đối tượng được cấp phát.
7. So sánh xu hướng với dự đoán lý thuyết.

Nếu tăng `n` gấp đôi mà thời gian gần gấp đôi, đó là dấu hiệu của tăng trưởng tuyến tính; nếu gần gấp bốn, có thể là bậc hai. Đây chỉ là dấu hiệu thực nghiệm trên miền đo, không phải chứng minh tiệm cận.

## 19. Ví dụ tổng hợp: một vòng lặp gọi nhiều API

Xét mã giả:

```text
for item in records:
    key = normalize(item.name)
    if not seen.contains(key):
        seen.add(key)
        results.append(format(item))

results.sort(compareByName)
```

Giả sử:

- Có `n` bản ghi.
- `normalize` và `format` mỗi lần xử lý `k` ký tự, chi phí `O(k)`.
- `seen` là hash set; thao tác bucket có expected `O(1)` khi hàm băm và phân phối phù hợp, nhưng băm khóa chuỗi dài `k` vẫn tốn `O(k)` nếu không dùng hash đã lưu.
- `results.append` có chi phí amortized `O(1)`.
- Sort dùng `O(r log r)` phép so sánh với `r≤n` kết quả.
- Comparator so sánh tên có chi phí `O(k)`.

Phần duyệt và xử lý có cận kỳ vọng:

\[
O(nk+nk+nk+n)=O(nk+n),
\]

trong đó ba khoản `nk` lần lượt đến từ chuẩn hóa, băm khóa chuỗi và định dạng; nếu mỗi bản ghi chỉ được định dạng khi duy nhất, cận vẫn không vượt `O(nk)`.

Phần sắp xếp có cận:

\[
O(r\log r\cdot k)\subseteq O(nk\log n).
\]

Vì vậy, tổng cận có thể viết:

\[
T(n,k)=O(nk\log n)
\]

theo giả định expected của hash set và amortized của append. Nếu yêu cầu worst-case cho hash set, cần thay bằng cận worst-case phù hợp của cấu trúc thực tế; với bảng băm có va chạm cực đoan, phần tra cứu/thêm có thể làm tổng tăng đến `O(n²k)`.

Ví dụ này minh họa vì sao cần phân tích từng API, callback và dữ liệu đầu vào trước khi rút gọn tổng chi phí.

## 20. Quy trình phân tích một lời gọi thư viện

Khi gặp một API trong thuật toán, hãy thực hiện:

1. Xác định loại cấu trúc dữ liệu và phiên bản thư viện.
2. Xác định kích thước liên quan: số phần tử, độ dài khóa, tổng byte, dung lượng hoặc số kết quả.
3. Đọc cận của thao tác và loại bảo đảm worst-case, expected hay amortized.
4. Tách công việc tìm kiếm, duyệt, dịch chuyển, so sánh, băm và cấp phát.
5. Phân tích callback hoặc comparator mà mã truyền vào.
6. Kiểm tra thao tác có tạo bản sao, mở rộng buffer hoặc thực hiện I/O không.
7. Xác định công việc eager hay lazy và lúc nào nó thực sự được thực thi.
8. Nhân chi phí một lần gọi với số lần gọi trong vòng lặp hoặc đệ quy.
9. Cộng các thành phần và giữ rõ các giả định xác suất/khấu hao.
10. Đối chiếu bằng benchmark nếu cần, nhưng không xem số đo là chứng minh cận.

```mermaid
flowchart TD
    A[Gặp một lời gọi API] --> B[Xác định cấu trúc dữ liệu và phiên bản]
    B --> C[Tìm hợp đồng độ phức tạp]
    C --> D[Phân biệt worst-case, expected, amortized]
    D --> E[Đếm duyệt, tìm kiếm, dịch chuyển, so sánh]
    E --> F[Tính callback, cấp phát, sao chép và I/O]
    F --> G[Xác định eager hay lazy]
    G --> H[Nhân với số lần gọi trong thuật toán]
    H --> I[Cộng chi phí và nêu giả định]
```

## 21. Những lỗi thường gặp

- **Coi một dòng mã là một phép toán:** lời gọi có thể duyệt hoặc sao chép toàn bộ dữ liệu.
- **Đọc `O(1)` mà bỏ qua loại bảo đảm:** có thể đó là expected hoặc amortized, không phải worst-case.
- **Bỏ qua cấu trúc bên dưới:** `contains` trên list, hash set và tree set có chi phí khác nhau.
- **Quên chi phí tìm vị trí:** chèn vào danh sách có thể `O(1)` sau khi có node nhưng `O(n)` nếu phải tìm node theo chỉ số.
- **Quên resize và copy:** append thường amortized `O(1)`, nhưng một lần mở rộng có thể `O(n)`.
- **Xem hash và comparator là miễn phí:** khóa chuỗi hoặc đối tượng lớn làm chi phí phụ thuộc độ dài.
- **Bỏ qua callback:** `filter`, `map` và `sort` có thể gọi hàm người dùng nhiều lần.
- **Đo API lazy trước khi tiêu thụ:** thời gian tạo iterator không phải thời gian xử lý toàn bộ dữ liệu.
- **Bỏ qua I/O:** truy vấn cơ sở dữ liệu hoặc yêu cầu mạng không phải phép toán hằng số.
- **Dùng benchmark để khẳng định worst-case:** số đo hữu hạn không chứng minh được cận cho mọi đầu vào.
- **Không khóa phiên bản thư viện:** triển khai và bảo đảm hiệu năng có thể thay đổi theo phiên bản hoặc kiểu dữ liệu.

## 22. Danh sách kiểm tra

Trước khi coi một thao tác thư viện là `O(1)`, hãy tự hỏi:

- Phương thức đang thao tác trên cấu trúc dữ liệu nào?
- Có phải duyệt, tìm kiếm, dịch chuyển hoặc sao chép phần tử không?
- Chi phí được công bố là worst-case, expected hay amortized?
- Kích thước khóa hoặc giá trị có cố định không?
- Hash function, comparator hoặc callback tốn bao nhiêu?
- Có cấp phát mới, resize, serialize hoặc tạo bản sao không?
- Có I/O, đồng bộ hoặc giao tiếp mạng không?
- API eager hay lazy; công việc thực sự diễn ra ở thời điểm nào?
- Có bao nhiêu lần gọi API trong toàn bộ thuật toán?
- Kết luận có nêu đúng giả định và phiên bản thư viện không?

Độ phức tạp của một thuật toán được quyết định bởi công việc thực sự diễn ra, không phải số dòng mã. Một lời gọi thư viện có thể tìm kiếm, dịch chuyển, so sánh, cấp phát, sao chép hoặc chờ I/O. Muốn phân tích đúng, hãy xác định cấu trúc dữ liệu và hợp đồng API, đếm số lần gọi, tính cả callback cùng chi phí biểu diễn dữ liệu, rồi phân biệt rõ worst-case, expected và amortized. Khi làm được điều đó, các thao tác thư viện trở thành những thành phần chi phí có thể đưa vào mô hình phân tích một cách minh bạch.
