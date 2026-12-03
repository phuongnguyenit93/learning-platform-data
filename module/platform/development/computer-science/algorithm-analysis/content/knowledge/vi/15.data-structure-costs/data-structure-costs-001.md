# Mảng cố định, mảng động và danh sách liên kết theo từng phép toán

Mảng cố định, mảng động và danh sách liên kết đều lưu một dãy phần tử, nhưng cách bố trí dữ liệu quyết định chi phí của từng thao tác. Mảng đặt phần tử liên tiếp trong bộ nhớ nên truy cập theo chỉ số nhanh và duyệt thường tận dụng bộ nhớ đệm tốt. Danh sách liên kết đặt mỗi phần tử trong một nút riêng, nối các nút bằng con trỏ nên dễ chèn hoặc xóa tại một vị trí đã biết, nhưng phải đi qua các nút để tìm phần tử theo chỉ số.

Không có cấu trúc nào luôn nhanh hơn cấu trúc còn lại. Muốn chọn đúng, cần xác định thao tác nào xuất hiện thường xuyên, vị trí có được biết trước hay phải tìm kiếm, kích thước có thay đổi không, và chi phí bộ nhớ phụ có quan trọng không. Bài học này phân tích từng phép toán trong mô hình tiệm cận, sau đó xét thêm chi phí cấp phát, sao chép và bộ nhớ đệm để giải thích hiệu năng thực tế.

Trong module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, việc phân tích chi phí cấu trúc dữ liệu giúp dự đoán thời gian và bộ nhớ khi quy mô đầu vào tăng. Sau bài học, người học có thể:

- Phân biệt mảng cố định, mảng động, danh sách liên kết đơn và danh sách liên kết đôi.
- Phân tích truy cập, cập nhật, tìm kiếm, chèn, xóa và duyệt trên từng cấu trúc.
- Phân biệt chi phí worst-case với chi phí amortized của thao tác thêm phần tử vào mảng động.
- Nhận biết khi nào chèn hoặc xóa trong danh sách liên kết thực sự là \(O(1)\).
- So sánh dung lượng lưu trữ, chi phí con trỏ và tính cục bộ bộ nhớ.
- Chọn cấu trúc dữ liệu theo mẫu thao tác và yêu cầu của ứng dụng.

## 1. Mô hình và giả định khi so sánh

Gọi \(n\) là số phần tử đang lưu. Với mảng, gọi \(C\) là sức chứa (capacity), tức số ô đã cấp phát; luôn có \(n\le C\). Mảng cố định có sức chứa được quyết định trước. Mảng động quản lý một vùng liên tiếp có thể cấp phát vùng mới khi cần tăng sức chứa. Danh sách liên kết thường cấp phát từng nút riêng lẻ và mỗi nút chứa dữ liệu cùng một hoặc nhiều con trỏ.

Các bảng trong bài dùng mô hình RAM đơn giản:

- Đọc hoặc ghi một ô mảng, so sánh hai giá trị có kích thước cố định và cập nhật một con trỏ được tính là \(O(1)\).
- Một phép dịch chuyển phần tử hoặc duyệt qua một nút tốn \(O(1)\).
- Chi phí tìm một vị trí theo chỉ số được tính riêng với chi phí sửa cấu trúc tại vị trí đó.
- Mảng động dùng chiến lược tăng sức chứa theo cấp số nhân, thường là nhân đôi.
- Danh sách liên kết đơn có con trỏ **head**; nếu cần thêm cuối trong \(O(1)\), danh sách còn giữ con trỏ **tail**. Danh sách liên kết đôi có cả **next** và **prev**.

Khi đọc bảng, hãy chú ý điều kiện của thao tác. “Chèn tại nút đã biết” và “chèn tại chỉ số \(i\)” là hai bài toán khác nhau: danh sách liên kết có thể nối nút mới trong \(O(1)\) khi đã có nút đứng trước, nhưng tìm nút ở chỉ số \(i\) vẫn cần \(O(n)\).

## 2. Mảng cố định

Mảng cố định cấp phát trước \(C\) ô liên tiếp. Phần tử thứ \(i\) được lưu tại địa chỉ có thể tính trực tiếp từ địa chỉ đầu mảng và kích thước mỗi phần tử:

\[
\operatorname{addr}(A[i])
=\operatorname{base}+i\cdot\operatorname{sizeof}(A[0]).
\]

Vì không phải duyệt từ phần tử đầu tiên, truy cập theo chỉ số có thời gian \(O(1)\). Nếu kích thước phần tử cố định, phép tính địa chỉ không phụ thuộc vào \(i\).

### Các thao tác thường gặp

- **Truy cập hoặc cập nhật A[i]:** \(O(1)\), nếu chỉ số hợp lệ.
- **Tìm một giá trị trong mảng chưa sắp xếp:** \(O(n)\) trong trường hợp xấu nhất, vì có thể phải kiểm tra mọi phần tử.
- **Tìm kiếm nhị phân trong mảng đã sắp xếp:** \(O(\log n)\), nhờ truy cập trực tiếp phần tử giữa.
- **Duyệt toàn bộ:** \(\Theta(n)\).
- **Chèn ở đầu hoặc giữa:** \(O(n)\), vì phải dịch các phần tử để tạo ô trống.
- **Xóa ở đầu hoặc giữa:** \(O(n)\), vì phải dịch các phần tử phía sau để lấp khoảng trống.
- **Thêm cuối:** \(O(1)\) nếu còn ô trống và chỉ tăng biến đếm kích thước; nếu đã đầy thì cấu trúc không thể tự mở rộng. Muốn chứa thêm phần tử phải dùng vùng lưu trữ khác và sao chép dữ liệu, hoặc báo hết sức chứa.
- **Xóa cuối:** \(O(1)\) nếu chỉ giảm kích thước logic và không cần xóa dữ liệu theo yêu cầu của kiểu dữ liệu.

Ví dụ chèn một phần tử vào vị trí \(i\) trong mảng có \(n\) phần tử:

    for j = n down to i + 1:
        A[j] = A[j - 1]
    A[i] = value
    n = n + 1

Vòng lặp có thể dịch gần \(n\) phần tử, nên thời gian là \(O(n)\). Nếu \(i=n\), không phải dịch phần tử nào và thêm cuối chỉ tốn \(O(1)\), miễn là mảng còn chỗ.

### Ưu điểm và giới hạn

Mảng cố định có bố cục đơn giản, không tốn bộ nhớ cho con trỏ ở từng phần tử và có tính cục bộ không gian tốt. Kích thước cấp phát trước giúp dự đoán dung lượng và tránh chi phí tăng sức chứa trong lúc chạy.

Đổi lại, sức chứa không linh hoạt. Nếu cấp phát quá lớn, nhiều ô có thể không được dùng; nếu cấp phát quá nhỏ, ứng dụng không thể chứa thêm phần tử mà không tạo vùng lưu trữ mới. Chèn hoặc xóa ở đầu và giữa cũng tốn chi phí dịch chuyển.

## 3. Mảng động

Mảng động giữ các phần tử liên tiếp như mảng cố định, nhưng tách **kích thước logic** \(n\) khỏi **sức chứa** \(C\). Khi \(n<C\), thêm phần tử vào cuối chỉ cần ghi vào ô kế tiếp và tăng \(n\). Khi \(n=C\), cấu trúc cấp phát một vùng lớn hơn, sao chép các phần tử cũ sang vùng mới, rồi giải phóng vùng cũ.

Một chiến lược phổ biến là nhân đôi sức chứa:

\[
C_{\text{new}}=\max(1,2C).
\]

Tỷ lệ tăng có thể khác 2, nhưng cần lớn hơn 1 và được chọn cố định để có bảo đảm amortized tương tự.

### Chi phí theo thao tác

- **Truy cập hoặc cập nhật theo chỉ số:** \(O(1)\).
- **Tìm kiếm tuyến tính:** \(O(n)\) trong trường hợp xấu nhất nếu dữ liệu chưa sắp xếp.
- **Tìm kiếm nhị phân:** \(O(\log n)\) nếu dữ liệu đã sắp xếp và cấu trúc hỗ trợ truy cập ngẫu nhiên.
- **Duyệt:** \(\Theta(n)\).
- **Chèn hoặc xóa ở đầu/giữa:** \(O(n)\), do dịch chuyển phần tử.
- **Thêm cuối:** \(O(1)\) amortized; một lần thêm riêng lẻ có thể là \(O(n)\) khi phải cấp phát và sao chép.
- **Xóa cuối:** thường \(O(1)\) nếu chỉ giảm kích thước logic; một số triển khai thu nhỏ vùng nhớ theo ngưỡng, khi đó một lần xóa có thể phát sinh sao chép.

### Vì sao thêm cuối là O(1) amortized?

Giả sử mảng bắt đầu với sức chứa 1 và tăng gấp đôi mỗi khi đầy. Một lần thêm bình thường chỉ ghi một phần tử, chi phí \(O(1)\). Khi đầy, lần thêm đó còn phải sao chép tất cả phần tử hiện có.

Nếu thêm \(n\) phần tử, các lần sao chép xảy ra khi sức chứa lần lượt là:

\[
1,\ 2,\ 4,\ 8,\ \ldots,\ 2^k
\]

với \(2^k<n\). Tổng số phần tử phải sao chép bị chặn bởi:

\[
1+2+4+\cdots+2^k<2^{k+1}<2n.
\]

Ngoài số lần ghi phần tử mới, tổng công việc sao chép trong \(n\) lần thêm là \(O(n)\). Vì vậy chi phí trung bình trên mỗi thao tác trong cả chuỗi là:

\[
\frac{O(n)}{n}=O(1).
\]

Đây là phân tích amortized: nó bảo đảm tổng chi phí của một chuỗi thao tác, không khẳng định mọi lần thêm riêng lẻ đều hằng số. Một lần thêm làm đầy mảng vẫn có thể tốn \(\Theta(n)\).

Có thể diễn giải bằng kế toán: mỗi lần thêm trả một khoản phí cố định lớn hơn chi phí ghi một phần tử; phần dư được dành để trả cho việc sao chép khi mảng tăng sức chứa. Các thao tác rẻ tích lũy tín dụng để bù cho thao tác đắt xảy ra không thường xuyên.

### Thu nhỏ sức chứa và tránh dao động

Nếu mảng tăng gấp đôi khi đầy nhưng lại giảm một nửa ngay khi số phần tử vừa giảm xuống còn một nửa sức chứa, chuỗi thêm/xóa quanh ngưỡng có thể liên tục cấp phát và sao chép. Điều này gây ra nhiều lần thao tác \(O(n)\).

Một chiến lược thông dụng là chỉ thu nhỏ khi mảng còn không quá một phần tư sức chứa, sau đó giảm sức chứa còn một nửa:

\[
n\le C/4
\quad\Longrightarrow\quad
C_{\text{new}}=C/2.
\]

Khoảng cách giữa ngưỡng tăng và ngưỡng giảm giúp tránh cấp phát qua lại liên tục. Cài đặt thực tế cũng thường đặt sức chứa tối thiểu để không thu nhỏ về 0 hoặc gây chi phí quản lý không cần thiết.

## 4. Danh sách liên kết đơn

Danh sách liên kết đơn gồm các nút. Mỗi nút lưu dữ liệu và con trỏ đến nút kế tiếp:

    head
     |
     v
    [data | next] -> [data | next] -> [data | null]

Danh sách không cần vùng nhớ liên tiếp. Để đến nút thứ \(i\), phải bắt đầu từ **head** và lần theo con trỏ **next** qua các nút trước đó.

### Chi phí theo thao tác

- **Truy cập phần tử đầu:** \(O(1)\).
- **Truy cập theo chỉ số \(i\):** \(O(n)\) trong trường hợp xấu nhất.
- **Cập nhật phần tử tại nút đã có con trỏ:** \(O(1)\).
- **Tìm giá trị:** \(O(n)\) trong trường hợp xấu nhất.
- **Duyệt toàn bộ:** \(\Theta(n)\).
- **Chèn đầu:** \(O(1)\), vì chỉ tạo nút mới và đổi **head**.
- **Xóa đầu:** \(O(1)\), vì chuyển **head** sang nút kế tiếp.
- **Chèn sau một nút đã biết:** \(O(1)\), vì cập nhật một số con trỏ.
- **Chèn trước một nút đã biết:** danh sách đơn cần biết nút đứng trước; nếu chỉ có con trỏ đến nút đích thì thường phải duyệt từ đầu để tìm nút trước, tốn \(O(n)\).
- **Xóa một nút:** cần nút đứng trước để nối nó với nút kế tiếp; tìm nút đứng trước thường tốn \(O(n)\).
- **Thêm cuối:** \(O(n)\) nếu chỉ có **head**; \(O(1)\) nếu giữ thêm con trỏ **tail**.
- **Xóa cuối:** \(O(n)\), vì phải tìm nút đứng ngay trước nút cuối.

Ví dụ chèn sau nút **p** đã biết:

    new.next = p.next
    p.next = new

Chỉ có hai cập nhật con trỏ, nên thao tác nối nút là \(O(1)\). Nhưng nếu yêu cầu là “chèn tại chỉ số 500” mà chưa có con trỏ tới nút tương ứng, trước tiên phải duyệt để tìm vị trí. Tổng thời gian khi đó là \(O(n)\).

Một điểm dễ nhầm là có con trỏ tới nút không phải lúc nào cũng đủ để xóa nút trong danh sách đơn. Muốn bỏ nút **x**, ta thường cần cập nhật **prev.next = x.next**; nếu không biết **prev**, phải tìm từ đầu. Một mẹo sao chép dữ liệu từ nút kế tiếp chỉ dùng được trong một số điều kiện, không áp dụng cho nút cuối và có thể làm thay đổi danh tính của nút mà mã khác đang tham chiếu.

## 5. Danh sách liên kết đôi

Danh sách liên kết đôi lưu cả con trỏ trước và sau trong mỗi nút:

    null <- [prev | data | next] <-> [prev | data | next] <-> [prev | data | next] -> null
              ^ head                                             ^ tail

Với **head** và **tail**, danh sách có thể đi theo cả hai chiều. Nếu đã có con trỏ tới một nút, có thể nối hoặc gỡ nút đó bằng cách cập nhật các liên kết lân cận.

### Chi phí theo thao tác

- **Truy cập đầu/cuối:** \(O(1)\) nếu giữ **head** và **tail**.
- **Truy cập theo chỉ số:** \(O(n)\) trong trường hợp xấu nhất; có thể đi từ đầu hoặc cuối, nhưng vẫn tuyến tính theo khoảng cách lớn nhất.
- **Tìm kiếm:** \(O(n)\) trong trường hợp xấu nhất.
- **Duyệt xuôi hoặc ngược:** \(\Theta(n)\).
- **Chèn trước hoặc sau nút đã biết:** \(O(1)\).
- **Xóa nút đã biết:** \(O(1)\), vì nút có cả **prev** và **next**.
- **Chèn hoặc xóa theo chỉ số:** \(O(n)\) để tìm vị trí, cộng \(O(1)\) để sửa liên kết.
- **Thêm cuối:** \(O(1)\) nếu có **tail**.
- **Xóa cuối:** \(O(1)\) nếu có **tail**, vì có thể chuyển **tail** về nút trước.

Danh sách đôi đổi thêm bộ nhớ cho con trỏ **prev** để có khả năng đi lùi và xóa nút đã biết nhanh hơn. Việc cập nhật liên kết cần xử lý riêng trường hợp danh sách rỗng, chỉ có một nút, hoặc nút cần chèn/xóa đang ở đầu hay cuối.

## 6. Bảng so sánh độ phức tạp

Bảng sau giả sử mảng động đã được cấp phát đủ chỗ trừ khi thao tác thêm cuối làm đầy mảng; danh sách đơn/đôi có **head**, và các thao tác đầu/cuối được nêu rõ điều kiện có **tail**. \(O(1)\) amortized là chi phí trung bình bảo đảm trên một chuỗi thao tác.

| Phép toán | Mảng cố định | Mảng động | Danh sách đơn | Danh sách đôi |
|---|---:|---:|---:|---:|
| Truy cập theo chỉ số | \(O(1)\) | \(O(1)\) | \(O(n)\) | \(O(n)\) |
| Cập nhật theo chỉ số | \(O(1)\) | \(O(1)\) | \(O(n)\) để tìm nút | \(O(n)\) để tìm nút |
| Tìm kiếm chưa sắp xếp | \(O(n)\) | \(O(n)\) | \(O(n)\) | \(O(n)\) |
| Tìm kiếm nhị phân khi đã sắp xếp | \(O(\log n)\) | \(O(\log n)\) | \(O(n)\) | \(O(n)\) |
| Duyệt toàn bộ | \(\Theta(n)\) | \(\Theta(n)\) | \(\Theta(n)\) | \(\Theta(n)\) |
| Chèn đầu | \(O(n)\) | \(O(n)\) | \(O(1)\) | \(O(1)\) |
| Chèn giữa, đã biết chỉ số | \(O(n)\) | \(O(n)\) | \(O(n)\) tìm vị trí | \(O(n)\) tìm vị trí |
| Chèn sau nút đã biết | \(O(n)\) nếu phải dịch | \(O(n)\) nếu phải dịch | \(O(1)\) | \(O(1)\) |
| Xóa đầu | \(O(n)\) | \(O(n)\) | \(O(1)\) | \(O(1)\) |
| Xóa giữa, đã biết chỉ số | \(O(n)\) | \(O(n)\) | \(O(n)\) tìm nút trước | \(O(n)\) tìm nút |
| Xóa nút đã biết | Không áp dụng như nút | Không áp dụng như nút | \(O(n)\) nếu phải tìm nút trước | \(O(1)\) |
| Thêm cuối | \(O(1)\) khi còn chỗ | \(O(1)\) amortized, \(O(n)\) worst-case | \(O(1)\) nếu có **tail**, nếu không \(O(n)\) | \(O(1)\) nếu có **tail** |
| Xóa cuối | \(O(1)\) theo kích thước logic | Thường \(O(1)\), có thể \(O(n)\) nếu thu nhỏ | \(O(n)\) | \(O(1)\) nếu có **tail** |

Bảng không gộp chi phí tìm vị trí với chi phí sửa cấu trúc. Ví dụ, danh sách đôi xóa một nút đã biết trong \(O(1)\), nhưng xóa phần tử ở chỉ số \(i\) vẫn là \(O(n)\) vì cần tìm nút đó trước.

Với mảng, “chèn sau nút đã biết” không phải thao tác chuẩn; nếu biết chỉ số của phần tử, vẫn phải dịch các phần tử phía sau. Với danh sách, “đã biết nút” nghĩa là chương trình đang có con trỏ hợp lệ tới nút đó, không phải chỉ biết giá trị dữ liệu cần tìm.

## 7. So sánh bộ nhớ

Mảng cố định cấp phát \(C\) ô. Mảng động cũng cấp phát một vùng liên tiếp có \(C\) ô, trong đó chỉ \(n\) ô đầu được xem là phần tử hợp lệ. Vì vậy dung lượng vùng dữ liệu là \(O(C)\), với \(n\le C\). Khi mảng động tăng theo hệ số cố định, \(C\) thường cùng bậc với \(n\), dù có thể còn một phần dung lượng chưa dùng.

Danh sách liên kết cấp phát một nút cho mỗi phần tử. Nếu dữ liệu chiếm \(d\) byte và con trỏ chiếm \(p\) byte, danh sách đơn cần xấp xỉ \(n(d+p)\) byte, chưa tính metadata của bộ cấp phát và căn chỉnh. Danh sách đôi cần xấp xỉ \(n(d+2p)\) byte. Chi phí con trỏ và metadata có thể đáng kể khi mỗi phần tử chỉ là một số nguyên nhỏ.

| Cấu trúc | Vùng dữ liệu | Chi phí phụ chính |
|---|---|---|
| Mảng cố định | \(C\) ô liên tiếp | Có thể dư sức chứa nếu \(n<C\) |
| Mảng động | \(C\) ô liên tiếp | Dung lượng dự phòng và chi phí sao chép khi resize |
| Danh sách đơn | Một nút cho mỗi phần tử | Một con trỏ **next** mỗi nút, metadata cấp phát |
| Danh sách đôi | Một nút cho mỗi phần tử | Hai con trỏ **prev/next** mỗi nút, metadata cấp phát |

Mảng động có thể giữ nhiều ô chưa dùng để tránh phải tăng sức chứa quá thường xuyên. Đây là sự đánh đổi giữa bộ nhớ dự phòng và số lần cấp phát/sao chép. Danh sách liên kết thường không cần vùng dự phòng cho các phần tử chưa được thêm, nhưng mỗi nút mang chi phí liên kết và cấp phát riêng.

## 8. Tính cục bộ bộ nhớ và hiệu năng thực tế

Phân tích \(O(n)\) cho biết tốc độ tăng theo quy mô, nhưng không mô tả đầy đủ thời gian chạy trên máy thật. Mảng có các phần tử liền nhau nên khi đọc một phần tử, bộ nhớ đệm CPU thường tải cả một khối các phần tử lân cận. Vòng lặp duyệt mảng vì thế thường có locality tốt, dễ tận dụng prefetch và giảm số lần truy cập bộ nhớ chính.

Các nút của danh sách liên kết có thể nằm rải rác ở nhiều vùng nhớ. Để đọc nút kế tiếp, CPU phải chờ lấy con trỏ từ nút hiện tại rồi mới biết địa chỉ tiếp theo. Kiểu truy cập phụ thuộc này làm giảm khả năng prefetch và có thể gây nhiều cache miss. Vì vậy, dù duyệt mảng và danh sách đều là \(\Theta(n)\), mảng thường nhanh hơn đáng kể trong thực tế.

Mảng động đôi khi phải cấp phát vùng mới và sao chép toàn bộ phần tử. Đây là một đợt chi phí lớn nhưng không xảy ra ở mọi lần thêm; phân tích amortized mô tả chi phí trên cả chuỗi. Danh sách liên kết tránh sao chép toàn bộ khi chèn một nút, nhưng mỗi nút cần cấp phát và truy cập qua con trỏ.

Nếu phần tử lớn, chi phí dịch chuyển phần tử trong mảng có thể đáng kể. Một triển khai có thể lưu con trỏ hoặc handle tới đối tượng thay vì sao chép toàn bộ đối tượng. Khi đó cần phân tích riêng chi phí di chuyển con trỏ và chi phí quản lý đối tượng được trỏ tới.

## 9. Độ ổn định của tham chiếu và vị trí

Một khác biệt quan trọng trong thiết kế phần mềm là tham chiếu tới phần tử có còn hợp lệ sau khi cấu trúc thay đổi hay không.

- Khi mảng động resize, vùng nhớ cũ có thể được giải phóng và toàn bộ phần tử được chuyển sang vùng mới. Con trỏ hoặc tham chiếu trực tiếp tới phần tử cũ có thể mất hiệu lực.
- Khi chèn hoặc xóa trong mảng, các phần tử phía sau vị trí thay đổi chỉ số. Một chỉ số vẫn có thể hợp lệ nhưng có thể trỏ tới phần tử khác.
- Khi danh sách liên kết chèn một nút mới, các nút khác thường giữ nguyên địa chỉ. Con trỏ tới chúng vẫn hợp lệ, trừ khi chính nút đó bị xóa hoặc bộ nhớ bị giải phóng.
- Trong danh sách đôi, xóa một nút đã biết nhanh hơn, nhưng mọi con trỏ tới nút bị xóa đều trở thành không hợp lệ.

Nếu ứng dụng lưu tham chiếu lâu dài tới phần tử, cần tính đến quy tắc invalidation của cấu trúc và ngôn ngữ đang dùng. Có thể dùng chỉ số, ID ổn định hoặc handle có kiểm tra thế hệ thay vì giữ con trỏ thô qua các thao tác có thể làm thay đổi vùng nhớ.

## 10. Chọn cấu trúc theo mẫu thao tác

**Chọn mảng cố định** khi số phần tử tối đa đã biết, không cần tăng sức chứa và muốn bố cục đơn giản. Ví dụ, bảng tra có kích thước không đổi hoặc bộ đệm có giới hạn cứng.

**Chọn mảng động** khi cần truy cập ngẫu nhiên, duyệt nhanh và thêm cuối thường xuyên. Đây thường là lựa chọn tốt cho danh sách phần tử tổng quát khi không có yêu cầu chèn/xóa liên tục ở giữa.

**Chọn danh sách liên kết đơn** khi thường xuyên thêm/xóa đầu, hoặc nối sau một nút đã biết, và không cần truy cập theo chỉ số. Danh sách đơn tiết kiệm một con trỏ trên mỗi nút so với danh sách đôi.

**Chọn danh sách liên kết đôi** khi cần đi cả hai chiều, xóa nút đã biết trong \(O(1)\), hoặc thao tác thường xuyên ở cả đầu và cuối. Cấu trúc này tốn thêm bộ nhớ và cần cập nhật nhiều liên kết hơn.

Một số ví dụ:

- Ngăn xếp có thể dùng mảng động với thao tác push/pop ở cuối, hoặc danh sách đơn với push/pop ở đầu.
- Hàng đợi có thể dùng mảng vòng (circular buffer) hoặc danh sách liên kết giữ cả **head** và **tail**.
- Bộ sưu tập cần truy cập **A[i]** thường phù hợp với mảng động.
- Một bộ lập lịch cần xóa nhanh một tác vụ đã có handle và di chuyển hai chiều có thể phù hợp với danh sách đôi.
- Nếu cần tìm theo khóa nhanh, cả ba cấu trúc tuần tự trên có thể không phải lựa chọn phù hợp; bảng băm hoặc cây tìm kiếm có thể thích hợp hơn tùy yêu cầu.

## 11. Ví dụ phân tích một chuỗi thao tác

Giả sử chương trình cần lưu \(n\) phần tử, thực hiện \(n\) lần thêm cuối, sau đó duyệt toàn bộ một lần.

**Với mảng cố định** có sức chứa ít nhất \(n\):

- \(n\) lần thêm cuối: \(\Theta(n)\) tổng thời gian, mỗi lần \(O(1)\).
- Một lần duyệt: \(\Theta(n)\).
- Tổng: \(\Theta(n)\).

**Với mảng động** tăng gấp đôi:

- \(n\) lần thêm cuối: \(\Theta(n)\) tổng thời gian amortized, kể cả các lần sao chép khi resize.
- Một lần duyệt: \(\Theta(n)\).
- Tổng: \(\Theta(n)\).

**Với danh sách đơn có tail:**

- \(n\) lần thêm cuối: \(\Theta(n)\) tổng thời gian, mỗi lần \(O(1)\).
- Một lần duyệt: \(\Theta(n)\).
- Tổng: \(\Theta(n)\).

Cả ba có cùng bậc tiệm cận, nhưng thời gian thực tế có thể khác vì mảng có locality tốt và ít metadata, trong khi danh sách cần cấp phát từng nút và đi theo con trỏ. Nếu chương trình còn truy cập ngẫu nhiên nhiều lần theo chỉ số, mảng động có lợi thế rõ hơn vì mỗi lần truy cập \(O(1)\), còn danh sách phải duyệt \(O(n)\).

Bây giờ xét chuỗi thao tác khác: lặp \(n\) lần, mỗi lần chèn một phần tử vào đầu rồi duyệt toàn bộ danh sách. Chi phí duyệt ở các vòng lần lượt là \(1,2,\ldots,n\), nên tổng thời gian duyệt là:

\[
1+2+\cdots+n=\Theta(n^2).
\]

Danh sách liên kết có chèn đầu \(O(1)\), nhưng lợi thế đó không loại bỏ chi phí duyệt lặp lại. Phân tích cả chuỗi thao tác giúp tránh kết luận dựa trên một thao tác đơn lẻ.

## 12. Những lỗi thường gặp khi đọc bảng độ phức tạp

**Bỏ qua việc tìm vị trí.** Chèn vào danh sách tại nút đã biết là \(O(1)\); tìm nút ở chỉ số \(i\) rồi chèn vẫn là \(O(n)\).

**Nói mọi thao tác của danh sách liên kết đều là \(O(1)\).** Truy cập theo chỉ số và tìm kiếm vẫn cần duyệt nút.

**Nói mọi lần thêm vào mảng động đều là \(O(1)\) worst-case.** Một lần resize có thể sao chép \(\Theta(n)\) phần tử. Bảo đảm đúng là \(O(1)\) amortized với chiến lược tăng sức chứa theo cấp số nhân.

**Quên điều kiện có tail.** Thêm cuối danh sách đơn chỉ \(O(1)\) nếu cấu trúc giữ con trỏ tới nút cuối; nếu chỉ có head, cần duyệt \(O(n)\).

**Nhầm danh sách đơn và danh sách đôi.** Danh sách đơn không thể đi ngược và thường cần nút trước để xóa; danh sách đôi dùng prev để gỡ một nút đã biết trong \(O(1)\).

**Chỉ so sánh Big-O mà bỏ qua bộ nhớ đệm.** Cùng \(\Theta(n)\), mảng thường duyệt nhanh hơn nhờ phần tử liên tiếp; danh sách có thể chịu chi phí cache miss và cấp phát nút.

**Bỏ qua dung lượng dự phòng.** Mảng động có thể cấp phát nhiều ô hơn số phần tử hiện tại. Chi phí đó đổi lấy ít lần resize hơn.

## 13. Quy trình phân tích chi phí cấu trúc dữ liệu

Khi được yêu cầu chọn hoặc đánh giá một cấu trúc dữ liệu, hãy đi theo trình tự:

1. **Liệt kê thao tác.** Truy cập chỉ số, tìm kiếm, thêm đầu/cuối, chèn giữa, xóa, duyệt hay nối hai dãy?
2. **Xác định tần suất.** Thao tác nào xảy ra thường xuyên nhất và có bao nhiêu lần trong một phiên xử lý?
3. **Làm rõ thông tin vị trí.** Chỉ biết giá trị, biết chỉ số, hay đã có con trỏ tới nút và nút trước?
4. **Chọn trường hợp phân tích.** Worst-case, average-case hay amortized? Nêu rõ giả định.
5. **Tính tổng cho chuỗi thao tác.** Không chỉ cộng chi phí của một thao tác riêng lẻ nếu số lần lặp phụ thuộc \(n\).
6. **Tính bộ nhớ.** Bao gồm sức chứa chưa dùng, con trỏ, metadata và dữ liệu tạm.
7. **Xem xét hiệu năng máy thật.** Locality, cache miss, cấp phát, sao chép và tính ổn định của tham chiếu.
8. **Đối chiếu với yêu cầu ứng dụng.** Chọn cấu trúc có tổng chi phí phù hợp với mẫu truy cập và ràng buộc bộ nhớ.

## 14. Tự kiểm tra cách hiểu

**Tình huống 1.** Vì sao truy cập A[i] trong mảng là \(O(1)\)? Vì địa chỉ phần tử được tính trực tiếp từ địa chỉ đầu mảng và chỉ số, không cần duyệt qua các phần tử trước.

**Tình huống 2.** Vì sao truy cập phần tử thứ \(i\) trong danh sách liên kết là \(O(n)\)? Vì phải lần theo con trỏ từ đầu danh sách cho đến nút cần tìm.

**Tình huống 3.** Thêm cuối mảng động có luôn \(O(1)\) worst-case không? Không. Khi đầy, mảng phải cấp phát vùng mới và sao chép phần tử, có thể tốn \(\Theta(n)\); chi phí amortized là \(O(1)\).

**Tình huống 4.** Chèn sau một nút đã biết trong danh sách đơn tốn bao nhiêu? \(O(1)\), vì chỉ cần nối nút mới vào sau nút đó.

**Tình huống 5.** Xóa nút đã biết trong danh sách đôi tốn bao nhiêu? \(O(1)\), vì nút có cả liên kết trước và sau. Cần cập nhật các nút lân cận và xử lý trường hợp đầu/cuối.

**Tình huống 6.** Nếu chỉ biết chỉ số của nút cần xóa trong danh sách đôi, thời gian có còn \(O(1)\) không? Không. Phải duyệt để tìm nút, nên tổng thời gian là \(O(n)\).

**Tình huống 7.** Vì sao duyệt mảng thường nhanh hơn duyệt danh sách dù cả hai là \(\Theta(n)\)? Vì mảng có locality tốt, ít cấp phát rời rạc và CPU dễ nạp trước các phần tử kế tiếp.

**Tình huống 8.** Nếu ứng dụng thường xuyên thêm đầu và không cần truy cập theo chỉ số, cấu trúc nào có lợi thế? Danh sách liên kết đơn hoặc đôi có thể thêm đầu \(O(1)\), trong khi mảng phải dịch phần tử \(O(n)\).

## Kết luận

Mảng cố định và mảng động cung cấp truy cập theo chỉ số \(O(1)\), duyệt tuần tự hiệu quả và tìm kiếm nhị phân \(O(\log n)\) khi dữ liệu đã sắp xếp. Mảng động linh hoạt hơn nhờ resize, với thêm cuối \(O(1)\) amortized nhưng có lần thêm \(O(n)\) worst-case. Danh sách liên kết có thể chèn/xóa \(O(1)\) tại vị trí đã biết, nhưng tìm phần tử theo chỉ số vẫn \(O(n)\), đồng thời phải trả chi phí con trỏ và cấp phát nút. Hãy chọn cấu trúc theo toàn bộ mẫu thao tác, điều kiện vị trí đã biết, bộ nhớ và locality thay vì chỉ nhìn một dòng trong bảng Big-O.