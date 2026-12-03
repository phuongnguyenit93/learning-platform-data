# Chi phí thao tác khi đã biết vị trí khác với phải tìm vị trí

Khi đánh giá một thao tác trên cấu trúc dữ liệu, cần tách hai phần: **tìm đến vị trí cần thao tác** và **thực hiện thay đổi tại vị trí đó**. Hai phần này có thể có chi phí rất khác nhau. Chẳng hạn, chèn một nút vào danh sách liên kết khi đã có tham chiếu đến nút đứng trước thường chỉ cần vài phép cập nhật con trỏ, nhưng nếu chỉ biết chỉ số thứ \(i\), chương trình phải đi qua các nút từ đầu danh sách để tìm đúng vị trí.

Sự khác biệt này giải thích vì sao không thể nói chung rằng “chèn vào danh sách liên kết là \(O(1)\)” hoặc “xóa khỏi mảng là \(O(n)\)” mà không nêu rõ vị trí đã được cung cấp như thế nào. Chi phí còn phụ thuộc vào cách biểu diễn, thao tác cụ thể, vị trí đầu/cuối/giữa và các giả định của mô hình tính toán.

Trong module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, việc phân rã chi phí giúp so sánh đúng các cấu trúc dữ liệu và lựa chọn cách biểu diễn phù hợp với workload. Bài học này tập trung vào chi phí khi đã biết vị trí so với chi phí phải tìm vị trí, qua các ví dụ mảng, danh sách liên kết, cây tìm kiếm và bảng băm.

## 1. Tách chi phí tìm kiếm khỏi chi phí cập nhật

Giả sử một thao tác cần thay đổi phần tử ở vị trí \(p\). Tổng thời gian có thể được mô tả:

\[
T_{\mathrm{operation}}
=
T_{\mathrm{locate}}+T_{\mathrm{modify}}
\]

Trong đó:

- \(T_{\mathrm{locate}}\): thời gian tìm hoặc đi đến vị trí cần thao tác.
- \(T_{\mathrm{modify}}\): thời gian thực hiện thao tác sau khi đã có vị trí.

Nếu vị trí được cung cấp trực tiếp dưới dạng chỉ số, con trỏ hoặc iterator hợp lệ, phần tìm vị trí có thể không cần thực hiện. Nếu chỉ biết giá trị khóa hoặc số thứ tự của phần tử, cấu trúc dữ liệu có thể phải tìm kiếm hoặc duyệt qua nhiều phần tử.

Cần phân biệt ba cách cung cấp vị trí:

1. **Chỉ số:** ví dụ phần tử thứ \(i\) trong mảng hoặc danh sách.
2. **Tham chiếu/iterator/handle:** ví dụ con trỏ đến nút đã có trong danh sách liên kết.
3. **Khóa:** ví dụ giá trị cần tìm trong cây tìm kiếm hoặc bảng băm.

Các dạng này không tương đương. Một chỉ số truy cập mảng trực tiếp được trong thời gian hằng số, nhưng chỉ số thứ \(i\) của danh sách liên kết thường phải được tìm bằng cách đi qua \(i\) nút. Một khóa trong cây hoặc bảng băm lại cần quy trình tìm theo cấu trúc riêng.

### Ví dụ trực quan

Giả sử cần chèn một phần tử vào giữa một dãy có một triệu phần tử:

- Nếu dãy là mảng, biết chính xác chỉ số chèn vẫn có thể phải dịch chuyển gần nửa triệu phần tử.
- Nếu dãy là danh sách liên kết và đã có tham chiếu đến nút đứng trước vị trí chèn, chỉ cần thay đổi một số liên kết.
- Nếu chỉ biết “chèn ở vị trí thứ 500.000” trong danh sách liên kết, trước tiên phải đi qua khoảng nửa triệu nút.

Do đó, “đã biết vị trí” loại bỏ chi phí tìm kiếm, nhưng không loại bỏ chi phí dịch chuyển hoặc duy trì cấu trúc.

## 2. Truy cập và tìm kiếm là hai thao tác khác nhau

Truy cập (access) là lấy phần tử từ một vị trí đã được xác định. Tìm kiếm (search) là xác định vị trí của phần tử dựa trên khóa hoặc giá trị.

Ví dụ với mảng:

- Truy cập phần tử tại chỉ số \(i\): \(O(1)\).
- Tìm một giá trị trong mảng chưa sắp xếp: \(O(n)\) trong trường hợp xấu nhất.
- Tìm một giá trị trong mảng đã sắp xếp bằng tìm kiếm nhị phân: \(O(\log n)\).

Mảng có truy cập theo chỉ số nhanh không có nghĩa mọi thao tác tìm kiếm trên mảng đều nhanh. Ngược lại, danh sách liên kết có thể chèn sau một nút đã biết nhanh, nhưng truy cập theo chỉ số chậm.

### Bảng phân biệt

| Thao tác | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Truy cập | Phần tử ở vị trí đã biết là gì? | Đọc A[i] |
| Tìm kiếm | Phần tử có khóa x nằm ở đâu? | Tìm nút có giá trị x |
| Chèn | Đưa phần tử mới vào vị trí nào? | Chèn trước nút p |
| Xóa | Loại bỏ phần tử nào? | Xóa nút p |
| Cập nhật | Thay đổi giá trị của phần tử nào? | Gán giá trị mới cho A[i] |

Khi đọc bảng độ phức tạp, hãy kiểm tra cột “điều kiện” hoặc phần mô tả thao tác. Một kết quả \(O(1)\) có thể chỉ đúng sau khi vị trí hoặc tham chiếu đã được cung cấp.

## 3. Mảng: truy cập trực tiếp nhưng chèn/xóa có thể phải dịch chuyển

Mảng lưu các phần tử trong vùng nhớ liên tiếp. Địa chỉ của phần tử tại chỉ số \(i\) có thể được tính từ địa chỉ đầu và kích thước phần tử:

\[
\mathrm{address}(A[i])=\mathrm{base}+i\cdot \mathrm{size}
\]

Trong mô hình RAM, phép tính địa chỉ và truy cập một ô được xem là \(O(1)\).

### Truy cập khi đã biết chỉ số

Đọc hoặc ghi phần tử tại chỉ số \(i\):

\[
T_{\mathrm{access}}(n)=\Theta(1)
\]

Kích thước mảng \(n\) không làm số phép tính địa chỉ tăng lên.

### Tìm vị trí theo giá trị

Nếu mảng chưa sắp xếp, phải kiểm tra từng phần tử cho đến khi tìm thấy giá trị hoặc hết mảng:

\[
T_{\mathrm{search}}(n)=O(n)
\]

Nếu mảng đã sắp xếp và có thể dùng tìm kiếm nhị phân:

\[
T_{\mathrm{search}}(n)=O(\log n)
\]

### Chèn tại chỉ số đã biết

Khi chèn phần tử vào chỉ số \(i\), các phần tử từ \(i\) đến cuối mảng phải dịch sang phải một vị trí nếu cần giữ thứ tự:

\[
\text{Số phần tử dịch chuyển}=n-i
\]

Do đó:

\[
T_{\mathrm{insert}}(n,i)=\Theta(n-i+1)
\]

Nếu chèn ở cuối một mảng có đủ dung lượng, không cần dịch chuyển phần tử nào và thao tác có thể là \(O(1)\). Nếu mảng động đã đầy, việc cấp phát vùng lớn hơn và sao chép các phần tử có thể tốn \(O(n)\) ở lần mở rộng đó.

### Xóa tại chỉ số đã biết

Khi xóa phần tử ở chỉ số \(i\), các phần tử phía sau phải dịch sang trái để lấp khoảng trống:

\[
T_{\mathrm{delete}}(n,i)=\Theta(n-i)
\]

Xóa phần tử cuối mảng có thể là \(O(1)\) nếu chỉ giảm kích thước logic. Xóa ở đầu mảng thường phải dịch chuyển gần như toàn bộ phần tử còn lại.

### Ví dụ mã

~~~python
def insert_at(values, index, item):
    values.insert(index, item)

def delete_at(values, index):
    del values[index]
~~~

Các lệnh trên trông ngắn, nhưng chi phí không chỉ là số dòng mã. Với mảng động dạng liên tiếp, chèn hoặc xóa ở giữa có thể phải dịch chuyển một đoạn phần tử.

## 4. Mảng động và chi phí khấu hao của thao tác cuối

Mảng động giữ một vùng nhớ có sức chứa lớn hơn hoặc bằng số phần tử hiện tại. Khi vùng nhớ đầy, cấu trúc thường cấp phát vùng mới lớn hơn và sao chép dữ liệu.

- Thêm ở cuối khi còn dung lượng: \(O(1)\).
- Thêm ở cuối đúng lúc phải mở rộng: \(O(n)\).
- Thêm ở cuối qua một chuỗi nhiều thao tác: thường \(O(1)\) khấu hao cho mỗi lần thêm nếu dung lượng tăng theo cấp số nhân.
- Chèn vào giữa: vẫn cần dịch chuyển \(O(n)\) phần tử trong trường hợp xấu nhất.

Ví dụ, nếu dung lượng tăng gấp đôi mỗi lần đầy, tổng số phần tử phải sao chép sau \(n\) lần thêm có thể được chặn bởi:

\[
1+2+4+\cdots+2^k < 2^{k+1}=O(n)
\]

Vì vậy, tổng chi phí của \(n\) lần thêm ở cuối là \(O(n)\), tương ứng \(O(1)\) khấu hao mỗi lần.

Phân tích khấu hao không làm cho một lần mở rộng riêng lẻ trở thành \(O(1)\). Nó cho biết chi phí trung bình trên một chuỗi thao tác được phân tích theo toàn bộ chuỗi.

## 5. Danh sách liên kết: cập nhật liên kết nhanh khi đã có nút phù hợp

Danh sách liên kết lưu các nút riêng biệt. Mỗi nút chứa dữ liệu và một hoặc nhiều liên kết đến nút khác.

~~~text
Sơ đồ danh sách liên kết đơn:

[head] -> [A | next] -> [B | next] -> [C | next] -> null

Sơ đồ chèn nút X sau B:

Trước: A -> B -> C
Sau:   A -> B -> X -> C
~~~

Trong danh sách liên kết đơn, mỗi nút thường có con trỏ đến nút kế tiếp. Danh sách liên kết đôi có thêm con trỏ đến nút trước.

### Chèn sau một nút đã biết trong danh sách liên kết đơn

Nếu đã có con trỏ đến nút \(p\), có thể chèn nút mới \(x\) sau \(p\) bằng hai cập nhật:

1. Gán liên kết kế tiếp của \(x\) bằng liên kết kế tiếp hiện tại của \(p\).
2. Gán liên kết kế tiếp của \(p\) trỏ đến \(x\).

Chi phí cập nhật liên kết là:

\[
T_{\mathrm{insert\ after\ known\ node}}=\Theta(1)
\]

Chi phí cấp phát nút mới cũng thường được mô hình hóa là \(O(1)\), nếu bỏ qua chi phí của allocator.

### Tìm nút theo chỉ số

Nếu chỉ biết cần thao tác tại chỉ số \(i>0\), phải bắt đầu từ head và đi qua các nút trước đó:

\[
T_{\mathrm{locate}}(i)=\Theta(i)
\]

Sau khi tìm được nút đứng trước vị trí chèn, thao tác nối nút vẫn là \(O(1)\). Tổng chi phí chèn theo chỉ số là:

\[
T_{\mathrm{insert\ by\ index}}(n,i)
=
\Theta(i)+\Theta(1)
=
\Theta(i)
\]

Trong trường hợp xấu nhất, \(i\) có thể tỷ lệ với \(n\), nên thời gian là \(O(n)\).

Nếu chèn ở đầu danh sách (chỉ số 0), chỉ cần cập nhật head nên thao tác là \(O(1)\).

### Xóa trong danh sách liên kết đơn

Muốn xóa nút \(x\) trong danh sách liên kết đơn, thao tác thông thường cần nút đứng trước \(x\), ký hiệu **prev**:

\[
prev.next=x.next
\]

Nếu đã có **prev**, cập nhật liên kết là \(O(1)\). Nếu chỉ có con trỏ đến \(x\), danh sách liên kết đơn không có liên kết ngược để tìm **prev** trực tiếp. Ta thường phải duyệt từ đầu danh sách để tìm nút trước nó, có chi phí \(O(n)\) trong trường hợp xấu nhất.

Một thủ thuật sao chép dữ liệu từ nút kế tiếp vào nút hiện tại chỉ dùng được trong một số tình huống và không tương đương với xóa nút bất kỳ: nó không xử lý được nút cuối, có thể làm thay đổi định danh nút và không phù hợp khi có tham chiếu bên ngoài. Vì vậy, khi phân tích xóa nút đơn, cần nói rõ có sẵn con trỏ đến nút trước hay không.

### Danh sách liên kết đôi

Mỗi nút có cả liên kết **prev** và **next**. Nếu đã có tham chiếu đến nút \(x\), có thể nối nút trước với nút sau và cập nhật các liên kết liên quan trong thời gian \(O(1)\), với điều kiện xử lý đúng trường hợp đầu/cuối danh sách.

Tuy nhiên, nếu chỉ biết chỉ số \(i\), vẫn phải duyệt để tìm nút. Danh sách liên kết đôi có thể bắt đầu từ đầu hoặc cuối tùy vị trí, nên thời gian tìm theo chỉ số là \(O(\min(i,n-i)+1)\) khi có head và tail, vẫn là \(O(n)\) trong trường hợp xấu nhất.

## 6. So sánh chèn và xóa ở mảng với danh sách liên kết

Điểm khác biệt cốt lõi:

- Mảng cần dịch chuyển phần tử để duy trì vùng nhớ liên tiếp và thứ tự.
- Danh sách liên kết cần thay đổi con trỏ để duy trì chuỗi nút.
- Tìm vị trí theo chỉ số trong mảng là \(O(1)\), còn trong danh sách liên kết thường là \(O(n)\).
- Khi đã có tham chiếu phù hợp đến vị trí, danh sách liên kết có thể chèn/xóa nhanh hơn.

| Thao tác | Mảng | Danh sách liên kết đơn |
|---|---:|---:|
| Truy cập theo chỉ số | \(O(1)\) | \(O(n)\) |
| Tìm theo giá trị, không có thứ tự | \(O(n)\) | \(O(n)\) |
| Chèn cuối, có sẵn chỗ và tail | \(O(1)\) | \(O(1)\) nếu có tail |
| Chèn sau vị trí đã biết | \(O(n)\) nếu phải giữ thứ tự trong mảng | \(O(1)\) |
| Chèn theo chỉ số \(i\) | \(O(n-i+1)\) do dịch chuyển và ghi phần tử | \(O(i+1)\) để tìm vị trí và nối nút |
| Xóa vị trí cuối | \(O(1)\) | \(O(n)\) nếu chỉ có head/tail; \(O(1)\) nếu đã có nút trước và cập nhật tail |
| Xóa vị trí đã biết | \(O(n)\) nếu phải dịch chuyển để giữ thứ tự | \(O(1)\) nếu có nút trước |
| Xóa theo chỉ số \(i\) | \(O(n-i)\) | \(O(i+1)\) để tìm nút và nút trước |

Các kết quả trong bảng giả sử thao tác duy trì thứ tự phần tử. Nếu không cần giữ thứ tự, có thể thay phần tử bị xóa bằng phần tử cuối rồi giảm kích thước mảng, làm xóa tại chỉ số đã biết thành \(O(1)\). Đổi lại, thứ tự ban đầu bị thay đổi.

## 7. Ví dụ: cùng một yêu cầu, hai cách cung cấp vị trí

Giả sử danh sách có \(n\) phần tử và cần chèn phần tử mới sau phần tử thứ \(i\).

**Trường hợp A: đã có con trỏ đến nút thứ \(i\).**

- Không cần duyệt danh sách.
- Cấp phát nút mới.
- Cập nhật liên kết của nút mới và nút \(i\).

Chi phí phần cập nhật là \(O(1)\).

**Trường hợp B: chỉ được cung cấp số nguyên \(i\).**

- Bắt đầu từ head.
- Đi qua \(i\) nút để tìm nút thứ \(i\).
- Sau đó thực hiện cập nhật liên kết.

Chi phí tìm vị trí là \(O(i)\), phần cập nhật là \(O(1)\), tổng là \(O(i)\), trường hợp xấu nhất \(O(n)\).

Nếu \(i\) gần \(n/2\), việc tìm vị trí vẫn cần đi qua một số lượng nút tỷ lệ với \(n\). Câu “chèn sau nút trong danh sách liên kết là \(O(1)\)” chỉ mô tả phần cập nhật khi đã có nút đích.

## 8. Cây tìm kiếm: tìm khóa và cập nhật cấu trúc

Với cây tìm kiếm nhị phân cân bằng, chiều cao cây là \(O(\log n)\). Tìm nút theo khóa cần đi theo một đường từ gốc xuống:

\[
T_{\mathrm{search}}(n)=O(\log n)
\]

Khi đã có tham chiếu đến một nút, đọc hoặc cập nhật trường dữ liệu đơn giản của nút thường là \(O(1)\). Nhưng chèn hoặc xóa nút để duy trì tính chất cây có thể cần điều chỉnh cấu trúc và cân bằng lại.

Trong cây tìm kiếm cân bằng như AVL hoặc Red-Black Tree:

- Tìm khóa: \(O(\log n)\).
- Chèn theo khóa: \(O(\log n)\), bao gồm tìm vị trí và cập nhật/cân bằng.
- Xóa theo khóa: \(O(\log n)\), bao gồm tìm nút và duy trì cân bằng.
- Cập nhật giá trị gắn với một nút đã có tham chiếu, nếu không làm thay đổi khóa hoặc cấu trúc: \(O(1)\).

Nếu thay đổi khóa của nút, không thể chỉ sửa trường khóa tại chỗ rồi giả định cây vẫn đúng thứ tự. Thường phải xóa nút theo khóa cũ và chèn lại theo khóa mới, mỗi thao tác \(O(\log n)\).

Với cây nhị phân tìm kiếm không cân bằng, chiều cao có thể lên đến \(n\), nên tìm kiếm, chèn và xóa trong trường hợp xấu nhất có thể là \(O(n)\).

## 9. Bảng băm: tìm theo khóa khác với có sẵn tham chiếu đến phần tử

Bảng băm ánh xạ khóa vào vị trí lưu trữ thông qua hàm băm. Với phân bố khóa và chính sách xử lý va chạm phù hợp, tìm, chèn và xóa theo khóa thường có thời gian kỳ vọng \(O(1)\).

Tuy nhiên:

- \(O(1)\) là kỳ vọng hoặc trung bình dưới các giả định về hàm băm, phân bố dữ liệu và hệ số tải.
- Trường hợp xấu nhất có thể là \(O(n)\), chẳng hạn khi nhiều khóa va chạm vào cùng vùng.
- Khi bảng cần mở rộng, một lần tái băm có thể tốn \(O(n)\), trong khi chi phí chèn thường được phân tích khấu hao.

Nếu chương trình đã có tham chiếu đến một entry hoặc đối tượng được lưu, cập nhật trường dữ liệu của đối tượng đó có thể là \(O(1)\). Nhưng thao tác tìm entry theo khóa vẫn cần tra bảng.

Một handle trực tiếp đến entry cũng có thể mất hiệu lực khi cấu trúc thay đổi hoặc khi bảng tái tổ chức, tùy cách cài đặt. Không nên giả định mọi bảng băm đều cung cấp iterator hoặc con trỏ ổn định qua các lần mở rộng.

## 10. Chi phí thao tác theo vị trí ở đầu, giữa và cuối

Vị trí cụ thể ảnh hưởng đến số phần tử phải di chuyển hoặc số nút phải duyệt.

Với mảng có \(n\) phần tử:

| Vị trí chèn/xóa | Số phần tử cần dịch chuyển xấp xỉ | Chi phí |
|---|---:|---:|
| Đầu | \(n\) | \(O(n)\) |
| Giữa | \(n/2\) | \(O(n)\) |
| Cuối | 0 | \(O(1)\), nếu có chỗ và chỉ cập nhật kích thước |

Với danh sách liên kết đơn:

| Cách xác định vị trí | Chi phí tìm | Chi phí nối/xóa sau khi có đủ tham chiếu |
|---|---:|---:|
| Đã có nút trước vị trí chèn | \(O(1)\) | \(O(1)\) |
| Chỉ biết chỉ số giữa danh sách | \(O(n)\) | \(O(1)\) |
| Chỉ biết giá trị cần tìm | \(O(n)\) | \(O(1)\) nếu đã có nút trước phù hợp |
| Xóa nút đã biết nhưng chưa có nút trước | \(O(n)\) trong trường hợp xấu nhất | \(O(1)\) sau khi tìm được nút trước |

Vì vậy, việc workload thường xuyên thao tác ở đầu, cuối hay vị trí ngẫu nhiên có thể ảnh hưởng đến lựa chọn cấu trúc dữ liệu.

## 11. Phân tích một chuỗi thao tác thay vì chỉ một thao tác

Một chương trình thực tế thường thực hiện nhiều thao tác liên tiếp. Khi đánh giá, hãy cộng chi phí theo workload.

Giả sử cần thực hiện \(q\) lần chèn vào các vị trí ngẫu nhiên trong mảng có kích thước xấp xỉ \(n\). Mỗi lần chèn có thể dịch chuyển \(\Theta(n)\) phần tử:

\[
T(q,n)=\Theta(qn)
\]

Nếu cùng workload thực hiện trên danh sách liên kết nhưng mỗi lần đã có sẵn tham chiếu đến nút đứng trước vị trí cần chèn:

\[
T(q)=\Theta(q)
\]

Nếu chỉ có chỉ số và phải tìm nút từ đầu danh sách cho mỗi lần, tổng chi phí có thể lại là:

\[
T(q,n)=O(qn)
\]

Đây là ví dụ cho thấy cấu trúc dữ liệu và giao diện sử dụng cùng quyết định chi phí. Một danh sách liên kết không tự động có lợi nếu chương trình liên tục yêu cầu truy cập theo chỉ số.

### Cẩn thận với việc giữ tham chiếu

Nếu chương trình giữ sẵn tham chiếu đến các nút để tái sử dụng, phần tìm vị trí có thể được loại bỏ. Nhưng nếu các thao tác chèn/xóa làm thay đổi liên kết hoặc vòng đời nút, cần cập nhật và quản lý các tham chiếu đó. Chi phí duy trì chỉ mục phụ hoặc bảng ánh xạ từ khóa đến nút cũng phải được tính.

## 12. Mô hình chi phí tổng quát cho thao tác trên cấu trúc dữ liệu

Một cách phân tích hữu ích là chia thao tác thành các phần:

\[
T=
T_{\mathrm{locate}}+
T_{\mathrm{allocate}}+
T_{\mathrm{update}}+
T_{\mathrm{maintain}}
\]

Trong đó:

- \(T_{\mathrm{locate}}\): tìm phần tử hoặc vị trí.
- \(T_{\mathrm{allocate}}\): cấp phát hoặc thu hồi vùng nhớ, nếu có.
- \(T_{\mathrm{update}}\): thay đổi dữ liệu hoặc liên kết.
- \(T_{\mathrm{maintain}}\): dịch chuyển phần tử, tái băm, cân bằng cây, cập nhật chỉ mục hoặc duy trì bất biến.

Không phải thao tác nào cũng có đủ bốn phần. Ví dụ, cập nhật một giá trị tại chỉ số mảng đã biết thường chỉ cần truy cập và ghi. Chèn vào cây cân bằng có thể gồm tìm khóa, tạo nút và cân bằng lại.

Khi nhiều thành phần cùng có chi phí, tổng thường được rút gọn theo thành phần chi phối. Ví dụ:

\[
O(n)+O(1)+O(1)=O(n)
\]

Nhưng cần giữ cách phân rã trong lời giải để người đọc biết \(O(n)\) đến từ tìm vị trí, dịch chuyển hay duy trì cấu trúc.

## 13. Những yếu tố thực tế có thể làm thay đổi chi phí

Phân tích tiệm cận mô tả tốc độ tăng khi kích thước dữ liệu lớn. Khi triển khai, một số yếu tố khác cũng ảnh hưởng:

- **Cache locality:** mảng liên tiếp thường tận dụng cache tốt hơn danh sách liên kết, dù một thao tác chèn giữa mảng có thể phải dịch nhiều phần tử.
- **Cấp phát nút:** danh sách liên kết thường cần cấp phát riêng cho từng nút; chi phí allocator và metadata có thể đáng kể.
- **Sao chép dữ liệu:** phần tử có kích thước lớn làm thao tác dịch chuyển mảng tốn thêm thời gian thực tế.
- **Tái phân bổ:** mảng động hoặc bảng băm có thể cần mở rộng và sao chép dữ liệu.
- **Cân bằng cây:** cây tìm kiếm cần duy trì bất biến cấu trúc sau khi chèn/xóa.
- **Độ ổn định của tham chiếu:** một số cấu trúc có thể làm iterator hoặc con trỏ mất hiệu lực sau khi thay đổi.
- **Chi phí so sánh khóa:** nếu khóa dài hoặc phép so sánh phức tạp, một bước so sánh không còn là chi phí hằng số theo kích thước khóa.

Khi mô hình hóa, cần nói rõ đơn vị kích thước đầu vào và giả định phép toán nguyên thủy có chi phí \(O(1)\) hay không.

## 14. Ví dụ lựa chọn cấu trúc theo workload

Giả sử một ứng dụng quản lý \(n\) bản ghi và có các thao tác:

- Đọc bản ghi theo số thứ tự.
- Chèn/xóa bản ghi ở giữa danh sách.
- Tìm bản ghi theo mã.
- Cập nhật nội dung khi đã có tham chiếu đến bản ghi.

Một số nhận xét:

| Workload chủ yếu | Cấu trúc phù hợp có thể cân nhắc | Lý do |
|---|---|---|
| Đọc theo chỉ số thường xuyên | Mảng hoặc mảng động | Truy cập \(O(1)\) |
| Chèn/xóa nhiều lần tại các vị trí đã có iterator ổn định | Danh sách liên kết | Nối/xóa nút có thể \(O(1)\) khi đủ tham chiếu |
| Tìm theo khóa có thứ tự và cần duyệt theo thứ tự | Cây tìm kiếm cân bằng | Tìm, chèn, xóa \(O(\log n)\), duyệt có thứ tự |
| Tìm theo khóa, không cần thứ tự | Bảng băm | Tra cứu kỳ vọng \(O(1)\) |
| Thêm/xóa chủ yếu ở cuối | Mảng động hoặc cấu trúc hàng đợi phù hợp | Thêm cuối khấu hao \(O(1)\) |

Không có cấu trúc dữ liệu tốt nhất cho mọi thao tác. Cần dựa vào tần suất thao tác, cách chương trình có được vị trí, yêu cầu duy trì thứ tự, bộ nhớ và đặc tính của dữ liệu.

## 15. Quy trình phân tích chi phí khi đã biết vị trí hay phải tìm

Với mỗi thao tác, hãy trả lời:

1. **Thao tác cần làm gì?** Truy cập, tìm kiếm, chèn, xóa hay cập nhật?
2. **Vị trí được cung cấp dưới dạng nào?** Chỉ số, khóa, con trỏ, iterator hay handle?
3. **Có phải tìm vị trí không?** Nếu có, tìm bằng cách duyệt tuyến tính, tìm kiếm nhị phân, đi theo cây hay tra bảng băm?
4. **Sau khi có vị trí, cấu trúc phải thay đổi gì?** Dịch phần tử, đổi con trỏ, cập nhật liên kết, tái băm hay cân bằng lại?
5. **Có cấp phát hoặc thu hồi bộ nhớ không?** Chi phí này được tính theo từng thao tác hay khấu hao trên chuỗi thao tác?
6. **Có cần giữ thứ tự không?** Nếu không, có thể dùng cách xóa hoặc chèn khác ít tốn chi phí hơn.
7. **Đang xét trường hợp nào?** Đầu, giữa, cuối; tốt nhất, trung bình, xấu nhất hay khấu hao?
8. **Kết luận theo workload ra sao?** Cộng chi phí của các thao tác theo số lần thực hiện.

Một báo cáo rõ ràng có thể viết:

> Chèn sau một nút đã biết trong danh sách liên kết đơn cần thời gian \(O(1)\) để cập nhật liên kết. Nếu chỉ có chỉ số \(i\), phải duyệt từ đầu để tìm nút đứng trước, tốn \(O(i)\); tổng thời gian là \(O(i)\), và \(O(n)\) trong trường hợp xấu nhất. Với mảng, biết chỉ số giúp xác định vị trí trong \(O(1)\), nhưng chèn vẫn có thể cần dịch chuyển \(O(n-i)\) phần tử để giữ thứ tự.

## 16. Những nhầm lẫn thường gặp

- **Nói chèn danh sách liên kết luôn là \(O(1)\):** chỉ đúng cho phần nối liên kết khi đã có tham chiếu phù hợp.
- **Cho rằng biết chỉ số là biết nút trong danh sách liên kết:** danh sách liên kết không hỗ trợ truy cập chỉ số trực tiếp.
- **Nghĩ mảng chèn ở vị trí đã biết luôn là \(O(1)\):** biết vị trí không loại bỏ việc dịch chuyển phần tử.
- **Đồng nhất truy cập với tìm kiếm:** đọc theo chỉ số và tìm theo giá trị là hai thao tác khác nhau.
- **Bỏ qua nút đứng trước khi xóa danh sách liên kết đơn:** có con trỏ đến nút cần xóa chưa chắc đã đủ để cập nhật liên kết trước nó.
- **Quên trường hợp đầu/cuối:** chèn hoặc xóa ở đầu, cuối có thể cần cập nhật head/tail và xử lý trường hợp danh sách rỗng.
- **Dùng độ phức tạp kỳ vọng như bảo đảm xấu nhất:** bảng băm thường \(O(1)\) kỳ vọng nhưng có thể \(O(n)\) xấu nhất.
- **Quên chi phí mở rộng mảng hoặc tái băm:** một thao tác riêng lẻ có thể tốn \(O(n)\), dù chi phí khấu hao là \(O(1)\).
- **Chỉ nhìn một thao tác:** workload gồm nhiều thao tác có thể cho kết luận khác khi cộng tổng chi phí.
- **Bỏ qua thứ tự dữ liệu:** xóa bằng cách thay phần tử cuối có thể \(O(1)\), nhưng làm thay đổi thứ tự.

## 17. Tự kiểm tra

**Câu 1.** Vì sao cần tách chi phí tìm vị trí khỏi chi phí cập nhật?

Đáp án: vì cấu trúc dữ liệu có thể tìm vị trí rất khác nhau, trong khi thao tác cập nhật sau khi có vị trí có thể rất rẻ. Tách hai phần giúp biết chi phí đến từ đâu.

**Câu 2.** Chèn một phần tử vào giữa mảng tại chỉ số đã biết có nhất thiết là \(O(1)\) không?

Đáp án: không. Để giữ thứ tự, các phần tử phía sau phải dịch sang phải; trường hợp xấu nhất là \(O(n)\).

**Câu 3.** Chèn sau một nút đã biết trong danh sách liên kết đơn có chi phí bao nhiêu?

Đáp án: \(O(1)\) cho thao tác cập nhật liên kết, chưa tính chi phí tìm nút hoặc cấp phát nếu mô hình yêu cầu tính riêng.

**Câu 4.** Nếu chỉ biết chỉ số \(i\) trong danh sách liên kết đơn, chi phí chèn sau vị trí đó là bao nhiêu?

Đáp án: \(O(i)\) để tìm nút, cộng \(O(1)\) để nối nút; trường hợp xấu nhất \(O(n)\).

**Câu 5.** Vì sao xóa một nút đã biết trong danh sách liên kết đơn có thể không phải \(O(1)\)?

Đáp án: thao tác thông thường cần nút đứng trước để cập nhật liên kết. Nếu chỉ có con trỏ đến nút hiện tại, có thể phải duyệt từ đầu để tìm nút trước.

**Câu 6.** Truy cập phần tử mảng theo chỉ số và tìm một giá trị trong mảng chưa sắp xếp khác nhau thế nào?

Đáp án: truy cập theo chỉ số là \(O(1)\); tìm giá trị chưa sắp xếp cần \(O(n)\) trong trường hợp xấu nhất.

**Câu 7.** Thêm phần tử vào cuối mảng động có thể là \(O(n)\) ở một lần cụ thể nhưng vẫn có \(O(1)\) khấu hao mỗi lần. Vì sao?

Đáp án: lần mở rộng phải sao chép các phần tử hiện có, nhưng dung lượng tăng theo cấp số nhân khiến tổng số phần tử sao chép qua \(n\) lần thêm chỉ là \(O(n)\).

**Câu 8.** Tra cứu trong bảng băm có luôn là \(O(1)\) trong trường hợp xấu nhất không?

Đáp án: không. \(O(1)\) thường là thời gian kỳ vọng dưới các giả định phù hợp; trường hợp xấu nhất có thể là \(O(n)\).

## 18. Kết nối chi phí vị trí với mục tiêu phân tích thuật toán

Chi phí thao tác trên cấu trúc dữ liệu không chỉ phụ thuộc vào tên thao tác mà còn phụ thuộc cách xác định phần tử cần thao tác. Một thao tác cập nhật có thể \(O(1)\) khi đã có tham chiếu trực tiếp, nhưng tổng thời gian có thể là \(O(n)\) nếu phải tìm vị trí bằng cách duyệt. Ngược lại, biết vị trí không bảo đảm cập nhật nhanh nếu cấu trúc cần dịch chuyển dữ liệu hoặc duy trì bất biến.

Khi phân tích, hãy mô tả rõ đầu vào của thao tác: chỉ số, khóa hay tham chiếu. Sau đó tách chi phí tìm vị trí, cập nhật và duy trì cấu trúc. Cuối cùng, xét chuỗi thao tác thực tế thay vì chỉ một lời gọi riêng lẻ. Cách làm này giúp so sánh công bằng mảng, danh sách liên kết, cây tìm kiếm và bảng băm, đồng thời giải thích vì sao cùng một yêu cầu có thể có độ phức tạp khác nhau tùy cách chương trình sử dụng cấu trúc dữ liệu.

