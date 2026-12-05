# Bộ giải tối ưu ngoại tuyến làm mốc đối chiếu

Thuật toán trực tuyến phải đưa ra quyết định khi dữ liệu đến từng phần. Tại thời điểm quyết định, nó chỉ biết phần đầu của chuỗi yêu cầu; phần tương lai chưa xuất hiện. Một quyết định có thể không đảo ngược được, chẳng hạn đã mua một thiết bị, đã từ chối một yêu cầu hoặc đã đẩy một trang khỏi bộ nhớ đệm.

Để đánh giá chất lượng của quyết định trực tuyến, ta thường so sánh nó với một bộ giải tối ưu ngoại tuyến. Bộ giải ngoại tuyến được biết toàn bộ chuỗi đầu vào ngay từ đầu, nên có thể chọn phương án tốt nhất cho chuỗi đó. Giá trị tối ưu ngoại tuyến được ký hiệu là \(\mathrm{OPT}(\sigma)\), trong đó \(\sigma\) là chuỗi yêu cầu.

Điểm quan trọng là hai bộ giải phải được đánh giá trên cùng một chuỗi đầu vào, cùng quy tắc hợp lệ, cùng giới hạn tài nguyên và cùng hàm mục tiêu. Bộ giải ngoại tuyến được biết tương lai, nhưng không được dùng thêm tài nguyên hoặc vi phạm quy tắc mà thuật toán trực tuyến phải tuân theo. Khác biệt về thông tin tương lai chính là điều mà phân tích cạnh tranh muốn đo lường.

Bài học này xây dựng \(\mathrm{OPT}\) như một mốc đối chiếu, định nghĩa tỷ lệ cạnh tranh, giải bài toán thuê hay mua và thay trang bộ nhớ đệm, rồi chỉ ra cách dùng cận dưới hoặc bộ giải gần tối ưu khi không thể tính chính xác \(\mathrm{OPT}\).

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt thuật toán trực tuyến và bộ giải ngoại tuyến.
- Định nghĩa nghiệm tối ưu ngoại tuyến \(\mathrm{OPT}(\sigma)\).
- Xác định các điều kiện để phép so sánh với OPT công bằng.
- Phát biểu tỷ lệ cạnh tranh cho bài toán tối thiểu hóa và tối đa hóa.
- Giải thích vai trò của hằng số cộng trong định nghĩa cạnh tranh.
- Phân tích bài toán thuê hay mua bằng OPT.
- Giải thích chiến lược thay trang tối ưu khi biết trước chuỗi yêu cầu.
- Dùng OPT để xây dựng cận dưới cho thuật toán trực tuyến.
- Phân biệt OPT ngoại tuyến với chính sách tối ưu theo phân phối xác suất.
- Xử lý trường hợp không thể tính chính xác OPT.
- Nhận biết giới hạn của kết luận cạnh tranh và của phép đo thực nghiệm.

## 2. Thuật toán trực tuyến và ngoại tuyến

### 2.1. Chuỗi yêu cầu

Một bài toán trực tuyến nhận các yêu cầu theo thứ tự:

\[
\sigma=(r_1,r_2,\ldots,r_n).
\]

Tại thời điểm xử lý \(r_t\), thuật toán trực tuyến chỉ được sử dụng:

- Các yêu cầu \(r_1,\ldots,r_t\) đã xuất hiện.
- Trạng thái hiện tại do các quyết định trước tạo ra.
- Thông tin cố định được công bố trước, chẳng hạn dung lượng bộ nhớ đệm hoặc giá mua.

Nó không được dựa vào \(r_{t+1},\ldots,r_n\) nếu các yêu cầu đó chưa đến.

Một quyết định trực tuyến thường phải được thực hiện ngay. Nếu hệ thống đã từ chối một công việc, đã gửi gói tin hoặc đã loại một trang khỏi cache, nó có thể không sửa được quyết định khi biết thêm thông tin.

### 2.2. Bộ giải ngoại tuyến

Bộ giải ngoại tuyến nhận toàn bộ chuỗi \(\sigma\) trước khi quyết định. Nó có thể chọn một kế hoạch dựa trên cả quá khứ và tương lai của chuỗi.

Ký hiệu:

\[
\mathrm{OPT}(\sigma)
\]

là giá trị mục tiêu của phương án ngoại tuyến tốt nhất cho chuỗi \(\sigma\).

Với bài toán tối thiểu hóa chi phí:

\[
\mathrm{OPT}(\sigma)
=
\min_{S\in\mathcal{F}(\sigma)}
\operatorname{Cost}(S),
\]

trong đó \(\mathcal{F}(\sigma)\) là tập các phương án hợp lệ cho chuỗi yêu cầu đó.

Với bài toán tối đa hóa lợi ích:

\[
\mathrm{OPT}(\sigma)
=
\max_{S\in\mathcal{F}(\sigma)}
\operatorname{Value}(S).
\]

Bộ giải ngoại tuyến không nhất thiết phải thực thi trước trong hệ thống. Nó có thể chỉ là một đối tượng toán học dùng để đánh giá thuật toán trực tuyến.

### 2.3. Ví dụ quyết định có biết trước tương lai

Giả sử một hệ thống có một chỗ trống trong cache. Hai trang A và B có thể được yêu cầu trong tương lai.

Khi cần chọn trang để loại:

- Thuật toán trực tuyến chỉ biết các yêu cầu đã xảy ra.
- Bộ giải ngoại tuyến biết trang nào sẽ được yêu cầu sớm nhất trong phần còn lại.
- Bộ giải ngoại tuyến có thể giữ trang sắp được dùng và loại trang có lần dùng tiếp theo xa nhất.

Chính thông tin tương lai làm cho quyết định ngoại tuyến có lợi thế.

## 3. OPT phải dùng cùng mô hình

Một phép so sánh chỉ có ý nghĩa khi thuật toán trực tuyến và OPT giải cùng một bài toán.

### 3.1. Cùng chuỗi đầu vào

Hai bộ giải phải nhận cùng chuỗi \(\sigma\), cùng thứ tự yêu cầu và cùng quy mô dữ liệu.

Không được cho thuật toán trực tuyến xử lý một chuỗi khó nhưng so sánh với OPT trên một chuỗi dễ hơn.

### 3.2. Cùng quy tắc hợp lệ

Nếu một yêu cầu phải được xử lý trước hạn chót, cả hai phương án đều phải tôn trọng hạn chót đó.

Nếu một công việc không thể bị chia nhỏ, OPT cũng không được chia nhỏ công việc chỉ để đạt chi phí thấp hơn.

Nếu một yêu cầu không thể bị từ chối, OPT cũng phải xử lý nó.

### 3.3. Cùng giới hạn tài nguyên

Ví dụ, nếu cache có dung lượng k trang, OPT cũng chỉ được giữ tối đa k trang.

Nếu thuật toán trực tuyến có P bộ xử lý, không nên so sánh với một OPT có vô hạn bộ xử lý trừ khi mục tiêu nghiên cứu chủ ý dùng một mô hình thư giãn và nêu rõ điều đó.

Một benchmark có nhiều tài nguyên hơn có thể hữu ích để đo khoảng cách tới giới hạn lý tưởng, nhưng đó là một phép so sánh khác.

### 3.4. Cùng hàm mục tiêu

Nếu thuật toán trực tuyến được đánh giá theo tổng chi phí, OPT cũng phải tối thiểu hóa tổng chi phí tương ứng.

Nếu mục tiêu là số yêu cầu hoàn thành, không thể dùng một OPT tối thiểu hóa thời gian chờ rồi gọi kết quả đó là cùng một benchmark.

### 3.5. Chỉ khác thông tin tương lai

Trong mô hình chuẩn, lợi thế của OPT là biết toàn bộ chuỗi yêu cầu trước khi quyết định. Nó vẫn phải tuân thủ các quy tắc vận hành của bài toán.

Có thể tóm tắt phép so sánh như sau:

| Thành phần | Thuật toán trực tuyến | OPT ngoại tuyến |
|---|---|---|
| Chuỗi yêu cầu | Cùng \(\sigma\) | Cùng \(\sigma\) |
| Thứ tự xử lý | Theo thứ tự yêu cầu | Theo thứ tự yêu cầu nếu bài toán yêu cầu |
| Thông tin tương lai | Không biết | Biết toàn bộ |
| Giới hạn tài nguyên | Theo mô hình | Cùng giới hạn |
| Quy tắc hợp lệ | Phải tuân thủ | Phải tuân thủ |
| Mục tiêu | Tối thiểu hoặc tối đa | Cùng mục tiêu |

## 4. Tỷ lệ cạnh tranh

### 4.1. Bài toán tối thiểu hóa

Giả sử thuật toán trực tuyến A có chi phí:

\[
A(\sigma).
\]

Một thuật toán A được gọi là c-competitive nếu tồn tại hằng số \(\beta\ge0\), độc lập với chuỗi \(\sigma\), sao cho với mọi chuỗi hợp lệ:

\[
\boxed{
A(\sigma)\le c\cdot\mathrm{OPT}(\sigma)+\beta.
}
\]

Ở đây:

- \(c\) là hệ số cạnh tranh.
- \(\beta\) là hằng số cộng.
- \(\mathrm{OPT}(\sigma)\) là chi phí tối ưu ngoại tuyến.

Nếu \(\beta=0\), ta có dạng tỷ lệ thuần:

\[
A(\sigma)\le c\cdot\mathrm{OPT}(\sigma).
\]

Tỷ lệ cạnh tranh càng nhỏ thì thuật toán trực tuyến càng gần OPT theo nghĩa xấu nhất.

### 4.2. Tỷ số trên từng chuỗi

Khi \(\mathrm{OPT}(\sigma)>0\), có thể xét:

\[
R_A(\sigma)=
\frac{A(\sigma)}{\mathrm{OPT}(\sigma)}.
\]

Tỷ lệ cạnh tranh thuần trong trường hợp không có hằng số cộng là:

\[
\boxed{
c_A=\sup_{\sigma:\mathrm{OPT}(\sigma)>0}
\frac{A(\sigma)}{\mathrm{OPT}(\sigma)}.
}
\]

Lấy supremum trên mọi chuỗi hợp lệ có nghĩa là ta xét chuỗi gây bất lợi nhất cho thuật toán.

Một thuật toán có tỷ số 1 trên một số chuỗi chưa chắc là tối ưu trực tuyến. Ta phải xét tất cả chuỗi trong miền đầu vào.

### 4.3. Vì sao cần hằng số cộng?

Có trường hợp OPT rất nhỏ hoặc bằng 0, khiến tỷ số trở nên không xác định hoặc quá nhạy với một chi phí khởi tạo cố định.

Ví dụ, thuật toán trực tuyến phải trả một chi phí khởi động 5 đơn vị, còn OPT trên một chuỗi rỗng có chi phí 0. Không tồn tại c hữu hạn để thỏa:

\[
5\le c\cdot0.
\]

Nhưng có thể dùng:

\[
A(\sigma)\le c\cdot\mathrm{OPT}(\sigma)+5.
\]

Hằng số cộng cho phép bỏ qua một khoản chi phí cố định không tăng theo độ dài chuỗi.

Không được chọn \(\beta\) phụ thuộc vào \(\sigma\), vì như vậy bất đẳng thức có thể trở nên vô nghĩa.

### 4.4. Bài toán tối đa hóa

Với bài toán tối đa hóa lợi ích, A thường được gọi là c-competitive nếu:

\[
A(\sigma)\ge
\frac{\mathrm{OPT}(\sigma)}{c}
-\beta.
\]

Khi \(\beta=0\), điều này tương đương:

\[
\frac{\mathrm{OPT}(\sigma)}{A(\sigma)}
\le c
\]

khi \(A(\sigma)>0\).

Cần nêu rõ quy ước vì một số tài liệu định nghĩa tỷ số cho bài toán tối đa hóa theo cách đảo chiều.

## 5. Phân tích xấu nhất và đối thủ

### 5.1. Đối thủ chọn chuỗi

Trong phân tích cạnh tranh xác định, thuật toán trực tuyến được đánh giá trên mọi chuỗi hợp lệ. Có thể tưởng tượng một đối thủ biết thuật toán sẽ làm gì và chọn chuỗi gây bất lợi nhất.

Đối thủ không nhất thiết phải thay đổi yêu cầu sau mỗi bước. Trong phân tích xác định, ta chỉ cần chứng minh tồn tại một chuỗi cố định khiến tỷ số chi phí lớn.

### 5.2. Vì sao biết OPT vẫn không giúp A?

Khi phân tích, người chứng minh có thể biết toàn bộ chuỗi và tính OPT. Nhưng thuật toán trực tuyến A không được nhận thông tin đó tại thời điểm ra quyết định.

Phải tách rõ:

- Người phân tích được xem chuỗi hoàn chỉnh để đánh giá.
- Bộ giải ngoại tuyến được xem chuỗi hoàn chỉnh để chọn phương án.
- Thuật toán trực tuyến chỉ thấy tiền tố đã đến.

Nếu vô tình cho A biết tương lai trong quá trình chạy, ta đã thay đổi mô hình bài toán.

### 5.3. Cạnh tranh không phải trung bình theo phân phối

Tỷ lệ cạnh tranh chuẩn thường xét chuỗi xấu nhất, không lấy trung bình theo một phân phối đầu vào.

Một thuật toán có thể chạy rất tốt trên dữ liệu phổ biến nhưng có tỷ lệ cạnh tranh xấu trên một chuỗi hiếm. Ngược lại, một thuật toán có bảo đảm cạnh tranh tốt có thể không phải lựa chọn nhanh nhất trên workload thực tế.

Phân tích cạnh tranh và đánh giá xác suất trả lời hai câu hỏi khác nhau.

## 6. Ví dụ 1: Bài toán thuê hay mua

Bài toán thuê hay mua (ski rental) là ví dụ kinh điển cho lợi thế biết trước tương lai.

### 6.1. Mô hình

Một người cần sử dụng thiết bị trong T ngày, nhưng không biết trước T.

Có hai lựa chọn:

- Thuê với giá r mỗi ngày.
- Mua với giá cố định B và sau đó không phải trả tiền thuê.

Giả sử B và r là số dương. Người dùng phải đáp ứng nhu cầu trong tất cả các ngày.

Thuật toán trực tuyến không biết T. Bộ giải ngoại tuyến biết trước tổng số ngày cần sử dụng.

### 6.2. OPT ngoại tuyến

Nếu biết trước T:

- Nếu thuê toàn bộ rT nhỏ hơn B, OPT thuê trong T ngày.
- Nếu mua có giá không lớn hơn tiền thuê, OPT mua ngay từ đầu.

Do đó:

\[
\boxed{
\mathrm{OPT}(T)=\min(rT,B).
}
\]

Đây là benchmark cho mọi chiến lược trực tuyến trong mô hình này.

### 6.3. Chiến lược trực tuyến đơn giản

Một chiến lược là:

1. Thuê trong khoảng \(B/r\) ngày.
2. Nếu vẫn cần dùng thiết bị sau khoảng đó, mua thiết bị.
3. Không thuê tiếp sau khi đã mua.

Giả sử \(B/r\) là số nguyên để công thức dễ trình bày. Gọi \(m=B/r\).

Nếu T không vượt m:

\[
A(T)=rT.
\]

Nếu T lớn hơn m:

\[
A(T)=rm+B=2B.
\]

### 6.4. Chứng minh tỷ lệ cạnh tranh

Xét hai trường hợp.

**Trường hợp 1: \(T\le m\).**

Vì \(rm=B\), ta có:

\[
rT\le B.
\]

OPT thuê toàn bộ:

\[
\mathrm{OPT}(T)=rT.
\]

Thuật toán trực tuyến cũng thuê toàn bộ:

\[
A(T)=rT=\mathrm{OPT}(T).
\]

Tỷ số bằng 1.

**Trường hợp 2: \(T>m\).**

Thuật toán trực tuyến đã thuê m ngày rồi mua:

\[
A(T)=rm+B=B+B=2B.
\]

OPT biết trước T nên mua ngay:

\[
\mathrm{OPT}(T)=B.
\]

Vì vậy:

\[
\frac{A(T)}{\mathrm{OPT}(T)}
=
\frac{2B}{B}=2.
\]

Kết hợp hai trường hợp:

\[
\boxed{A(T)\le2\cdot\mathrm{OPT}(T).}
\]

Chiến lược này là 2-competitive trong mô hình đã nêu.

### 6.5. Ví dụ số

Giả sử:

- Giá thuê mỗi ngày \(r=10\).
- Giá mua \(B=100\).
- Ngưỡng thuê \(m=B/r=10\) ngày.

Nếu chỉ cần dùng 4 ngày:

\[
A=4\cdot10=40,\qquad OPT=40.
\]

Nếu cần dùng 30 ngày:

\[
A=10\cdot10+100=200,
\qquad OPT=100.
\]

Tỷ số trong trường hợp thứ hai bằng 2.

### 6.6. Vì sao chiến lược không thể biết chính xác thời điểm tốt nhất?

Nếu mua sớm hơn, thuật toán có thể mất tiền khi nhu cầu kết thúc ngay sau đó. Nếu mua muộn hơn, nó có thể trả quá nhiều tiền thuê khi nhu cầu kéo dài.

Tại thời điểm ra quyết định, hai chuỗi có cùng tiền tố có thể tiếp tục theo hai cách khác nhau:

- Một chuỗi kết thúc ngay, nên thuê là tốt.
- Một chuỗi kéo dài rất lâu, nên mua sớm là tốt.

Thuật toán trực tuyến phải chọn cùng một quyết định cho hai chuỗi có cùng tiền tố. Đây là nguồn gốc của sự đánh đổi.

### 6.7. Nếu B/r không nguyên

Có thể dùng ngưỡng theo tổng tiền thuê đã trả. Thuật toán thuê cho đến khi tiền thuê tích lũy đạt hoặc vượt B, sau đó mua nếu vẫn còn nhu cầu.

Phân tích chính xác phụ thuộc quy ước thời điểm mua và thời điểm tính tiền thuê trong ngày. Cần định nghĩa quy ước trước khi viết bất đẳng thức; kết luận 2-competitive vẫn đạt được với cách đặt ngưỡng thích hợp.

## 7. Ví dụ 2: OPT trong bài toán thay trang cache

### 7.1. Mô hình paging

Giả sử cache có sức chứa k trang. Hệ thống nhận chuỗi yêu cầu trang:

\[
\sigma=(p_1,p_2,\ldots,p_n).
\]

Khi một trang được yêu cầu:

- Nếu trang đã có trong cache, đó là cache hit.
- Nếu trang chưa có, đó là cache miss.
- Nếu cache đầy, hệ thống phải chọn một trang để loại trước khi nạp trang mới.

Mục tiêu là tối thiểu hóa số cache miss.

### 7.2. Thuật toán trực tuyến

Một thuật toán như LRU (Least Recently Used) loại trang đã lâu nhất chưa được truy cập.

LRU chỉ dựa vào lịch sử truy cập. Nó không biết trang nào sẽ được yêu cầu trong tương lai.

### 7.3. Bộ giải ngoại tuyến tối ưu

Trong mô hình paging chuẩn, thuật toán ngoại tuyến tối ưu thường được gọi là MIN hoặc Belady.

Khi cần loại một trang, MIN loại trang có lần sử dụng tiếp theo xa nhất trong tương lai. Nếu trang đó không bao giờ được yêu cầu lại, nó có thể được xem là có thời điểm sử dụng tiếp theo ở vô cực.

Quy tắc này dùng thông tin tương lai để tránh loại một trang sắp được truy cập.

### 7.4. Ví dụ

Giả sử cache có sức chứa 2 trang, ban đầu rỗng, và chuỗi yêu cầu:

\[
A,\ B,\ C,\ A,\ B,\ D,\ A,\ B.
\]

Ta theo dõi riêng hai chiến lược. Trong cột cache, thứ tự không biểu thị thứ tự ưu tiên; ghi chú sau bảng giải thích quyết định thay trang.

| Yêu cầu | LRU: cache sau yêu cầu | MIN: cache sau yêu cầu |
|---|---|---|
| A | A (miss) | A (miss) |
| B | A, B (miss) | A, B (miss) |
| C | B, C (miss) | A, C (miss) |
| A | C, A (miss) | A, C (hit) |
| B | A, B (miss) | A, B (miss) |
| D | B, D (miss) | A, D (miss) |
| A | D, A (miss) | A, D (hit) |
| B | A, B (miss) | A, B (miss) |

Tại yêu cầu C, MIN biết A sẽ được dùng ngay sau đó, còn B được dùng muộn hơn, nên loại B. Khi B được yêu cầu, MIN loại C vì C không còn xuất hiện trong phần còn lại. Khi D được yêu cầu, MIN giữ A vì A được yêu cầu trước B, nên loại B.

LRU không biết tương lai. Nó lần lượt loại A, B, C, A, B và D theo thứ tự ít được dùng gần đây nhất, nên cả 8 yêu cầu đều là miss. MIN có 6 miss và 2 hit. Ví dụ này cho thấy thông tin tương lai có thể làm giảm số lần nạp trang trên cùng chuỗi.


### 7.5. Tỷ lệ cạnh tranh

Với paging chuẩn có cache dung lượng k, LRU có bảo đảm k-competitive so với OPT trong mô hình cạnh tranh xác định:

\[
\operatorname{Miss}_{LRU}(\sigma)
\le
k\cdot
\operatorname{Miss}_{OPT}(\sigma)
\]

theo quy ước chuẩn và cùng trạng thái ban đầu thích hợp.

Kết quả này cho thấy một thuật toán trực tuyến có thể có nhiều cache miss hơn OPT, nhưng tỷ lệ xấu nhất vẫn được chặn bởi k.

Không nên áp dụng công thức này nếu thay đổi mô hình, chẳng hạn có chi phí trang khác nhau, cache nhiều cấp, prefetch hoặc khả năng tải nhiều trang cùng lúc mà không điều chỉnh chứng minh.

## 8. OPT là mốc đối chiếu, không phải lúc nào cũng là thuật toán triển khai

### 8.1. OPT có thể tốn kém

Một số bài toán có thể tính nghiệm tối ưu ngoại tuyến trong thời gian đa thức. Một số bài toán khác có thể NP-hard hoặc cần thời gian tăng theo hàm mũ.

Dù vậy, OPT vẫn có thể được định nghĩa toán học. Ta có thể dùng nó làm chuẩn lý thuyết mà không cần triển khai một bộ giải tối ưu hiệu quả cho mọi kích thước đầu vào.

### 8.2. Bộ giải chính xác cho đầu vào nhỏ

Trong thực nghiệm, có thể tính OPT chính xác trên các chuỗi ngắn hoặc dữ liệu nhỏ bằng:

- Quy hoạch động.
- Tìm kiếm trạng thái.
- Quy hoạch nguyên.
- Duyệt toàn bộ phương án hợp lệ.
- Bộ giải tối ưu chuyên dụng.

Khi kích thước tăng, chi phí tính OPT có thể trở nên quá lớn. Khi đó cần dùng cận dưới, thuật toán gần tối ưu hoặc benchmark khác.

### 8.3. OPT không nhất thiết là một thuật toán trực tuyến khả thi

OPT biết toàn bộ tương lai. Nếu triển khai nó trực tiếp trong hệ thống, cần lưu hoặc nhận trước chuỗi yêu cầu, điều này có thể không khả thi.

Do đó, vai trò của OPT chủ yếu là đánh giá chất lượng, phân tích cận và hiểu mức thiệt hại do thiếu thông tin.

## 9. Dùng OPT để chứng minh cận dưới

Một cách phổ biến để chứng minh thuật toán trực tuyến không thể có tỷ lệ cạnh tranh tốt hơn một ngưỡng nào đó là xây dựng chuỗi yêu cầu gây bất lợi.

### 9.1. Lập luận đối thủ

Quy trình cơ bản:

1. Xét một thuật toán trực tuyến A bất kỳ.
2. Xây dựng chuỗi yêu cầu sao cho các quyết định của A gây chi phí lớn.
3. Tính hoặc chặn trên chi phí của OPT trên chính chuỗi đó.
4. Lấy tỷ số giữa chi phí A và OPT.
5. Chứng minh tỷ số có thể đạt hoặc tiến gần một giá trị c.

Nếu với mọi thuật toán trực tuyến đều tồn tại chuỗi làm tỷ số ít nhất c, thì không thuật toán nào có thể bảo đảm tỷ lệ nhỏ hơn c trong mô hình đó.

### 9.2. Phân biệt cận dưới của thuật toán và cận dưới của bài toán

- Cận dưới của một thuật toán cụ thể mô tả trường hợp xấu nhất của chính thuật toán đó.
- Cận dưới cạnh tranh của bài toán áp dụng cho mọi thuật toán trực tuyến trong một lớp mô hình.

Để chứng minh cận dưới của bài toán, không đủ chỉ đưa ra một thuật toán hoạt động kém. Cần lập luận rằng mọi thuật toán trực tuyến đều có thể bị đặt vào tình huống bất lợi.

### 9.3. Cùng chuỗi là điều bắt buộc

Khi tính tỷ số:

\[
\frac{A(\sigma)}{OPT(\sigma)},
\]

cả tử số và mẫu số phải ứng với cùng \(\sigma\). Nếu dùng hai chuỗi khác nhau, tỷ số không còn thể hiện lợi thế do biết trước tương lai.

## 10. Khi không thể tính OPT chính xác

Có nhiều cách để tiếp tục đánh giá thuật toán.

### 10.1. Dùng cận dưới của OPT

Giả sử tìm được một cận dưới \(L(\sigma)\) sao cho:

\[
L(\sigma)\le OPT(\sigma).
\]

Nếu chứng minh được:

\[
A(\sigma)\le cL(\sigma)+\beta,
\]

thì:

\[
A(\sigma)\le cOPT(\sigma)+\beta.
\]

Vì \(L\le OPT\), đây là một cách hợp lệ để suy ra bảo đảm cạnh tranh, miễn là cận L được chứng minh cho mọi chuỗi.

### 10.2. Dùng nghiệm gần tối ưu

Giả sử một bộ giải ngoại tuyến trả về giá trị \(\widetilde{OPT}\) với bảo đảm:

\[
OPT(\sigma)\le\widetilde{OPT}(\sigma)
\le\alpha OPT(\sigma)
\]

cho \(\alpha\ge1\).

Nếu thuật toán trực tuyến thỏa:

\[
A(\sigma)\le c\widetilde{OPT}(\sigma),
\]

thì:

\[
A(\sigma)\le c\alpha OPT(\sigma).
\]

Bảo đảm so với OPT bị nhân thêm hệ số \(\alpha\). Phải báo cáo rõ độ chính xác của benchmark gần tối ưu.

### 10.3. Dùng benchmark thực nghiệm

Nếu không có cận toán học, có thể dùng bộ giải tốt nhất hiện có trên các bộ dữ liệu nhỏ hoặc trung bình. Tuy nhiên, khi đó kết quả chỉ là so sánh thực nghiệm, không phải chứng minh cạnh tranh.

Nên báo cáo:

- Tập dữ liệu và cách tạo chuỗi.
- Kích thước đầu vào.
- Phiên bản bộ giải và tham số.
- Thời gian chạy của benchmark.
- Khoảng cách giữa nghiệm benchmark và cận dưới đã biết, nếu có.
- Các trường hợp không giải được tối ưu trong giới hạn thời gian.

## 11. OPT và chính sách tối ưu theo phân phối

Không nên nhầm hai đối tượng sau.

### 11.1. OPT biết chuỗi cụ thể

\(\mathrm{OPT}(\sigma)\) biết toàn bộ chuỗi cụ thể và chọn phương án tốt nhất cho chuỗi đó.

Nó là benchmark theo từng chuỗi.

### 11.2. Chính sách tối ưu theo phân phối

Nếu biết phân phối xác suất D của chuỗi đầu vào, ta có thể chọn một chính sách tối ưu hóa chi phí kỳ vọng:

\[
\min_A \mathbb{E}_{\sigma\sim D}[A(\sigma)].
\]

Chính sách này không nhất thiết biết trước chuỗi cụ thể. Nó chỉ biết phân phối hoặc mô hình xác suất.

Giá trị kỳ vọng của chính sách tối ưu theo D khác với kỳ vọng của OPT ngoại tuyến:

\[
\min_A\mathbb{E}[A(\sigma)]
\quad\text{và}\quad
\mathbb{E}[\mathrm{OPT}(\sigma)]
\]

là hai đại lượng khác nhau.

Vì OPT được phép chọn phương án sau khi biết chuỗi, nó có thể đạt chi phí thấp hơn chính sách phải quyết định trước khi biết chuỗi.

## 12. Thuật toán ngẫu nhiên và OPT

Một thuật toán trực tuyến có thể dùng ngẫu nhiên để giảm khả năng bị đối thủ khai thác.

Gọi \(A(\sigma,\omega)\) là chi phí của thuật toán A khi dùng chuỗi \(\sigma\) và biến ngẫu nhiên \(\omega\).

Một bảo đảm cạnh tranh ngẫu nhiên thường có dạng:

\[
\mathbb{E}_{\omega}[A(\sigma,\omega)]
\le
c\cdot OPT(\sigma)+\beta.
\]

Trong cách viết này, chuỗi \(\sigma\) được cố định và kỳ vọng lấy trên các quyết định ngẫu nhiên của A.

Cần nêu mô hình đối thủ:

- Đối thủ oblivious chọn chuỗi trước khi biết kết quả ngẫu nhiên của A.
- Đối thủ adaptive có thể quan sát một phần hành vi hoặc trạng thái của A rồi chọn yêu cầu tiếp theo, tùy mô hình cụ thể.

Bảo đảm đối với đối thủ oblivious không tự động áp dụng cho đối thủ adaptive.

OPT trong công thức vẫn là nghiệm ngoại tuyến trên cùng chuỗi \(\sigma\), theo cùng quy tắc và giới hạn tài nguyên.

## 13. Giới hạn của benchmark ngoại tuyến

### 13.1. Khoảng cách do thiếu thông tin

Tỷ lệ cạnh tranh đo khoảng cách giữa quyết định trực tuyến và nghiệm biết trước tương lai. Nó không nhất thiết đo chất lượng tuyệt đối của thuật toán theo thời gian CPU hoặc bộ nhớ.

Một thuật toán có tỷ lệ cạnh tranh tốt vẫn có thể rất chậm nếu mỗi quyết định tốn nhiều tính toán.

### 13.2. OPT có thể quá mạnh so với thực tế

OPT có lợi thế biết toàn bộ chuỗi. Điều đó phù hợp khi ta muốn đo cái giá của việc không biết tương lai.

Nhưng trong một số ứng dụng, thông tin dự báo một phần có sẵn. Khi đó có thể cần benchmark có dự báo, benchmark theo phân phối hoặc mô hình với thông tin bổ sung thay vì chỉ dùng OPT hoàn toàn biết trước.

### 13.3. Mô hình hóa sai làm kết luận sai

Nếu OPT được phép dùng nhiều bộ nhớ hơn, bỏ qua hạn chót hoặc xử lý một yêu cầu mà A không được phép xử lý, kết quả so sánh không công bằng.

Một tỷ lệ cạnh tranh đẹp trong mô hình sai không chứng minh thuật toán tốt trong hệ thống thật.

### 13.4. Tỷ lệ cạnh tranh bỏ qua chi phí tính OPT

Phân tích cạnh tranh thường chỉ so sánh giá trị mục tiêu của các phương án, không tính thời gian mà nhà phân tích cần để tìm OPT.

Nếu benchmark được dùng trong một hệ thống thực tế, cần báo cáo riêng chi phí tính OPT. Không nên ngầm coi việc tìm nghiệm tối ưu là miễn phí nếu mục tiêu là so sánh thời gian triển khai.

## 14. Quy trình xây dựng benchmark OPT

Khi phân tích một thuật toán trực tuyến, có thể làm theo quy trình sau.

**Bước 1: Định nghĩa chuỗi đầu vào.**

Nêu một yêu cầu là gì, thứ tự đến và độ dài chuỗi được giới hạn ra sao.

**Bước 2: Định nghĩa trạng thái.**

Mô tả cache, tài nguyên, tập công việc đang chờ hoặc trạng thái hệ thống.

**Bước 3: Định nghĩa quyết định trực tuyến.**

Nêu thuật toán được biết thông tin nào tại thời điểm ra quyết định và quyết định nào không thể đảo ngược.

**Bước 4: Định nghĩa tập phương án hợp lệ.**

Xác định chính xác các ràng buộc mà cả A và OPT phải tuân theo.

**Bước 5: Chọn hàm mục tiêu.**

Nêu rõ đang tối thiểu hóa chi phí, số lần lỗi, độ trễ hay tối đa hóa lợi ích.

**Bước 6: Định nghĩa OPT.**

Viết bài toán tối ưu ngoại tuyến trên cùng chuỗi và cùng giới hạn tài nguyên.

**Bước 7: Chọn dạng cạnh tranh.**

Dùng tỷ lệ thuần hoặc thêm hằng số cộng nếu chi phí khởi tạo cố định khiến tỷ số không phù hợp.

**Bước 8: Chứng minh cận.**

Phân tích tỷ số trên mọi chuỗi hoặc xây dựng chuỗi đối thủ để chứng minh cận dưới.

**Bước 9: Kiểm tra trường hợp biên.**

Xử lý chuỗi rỗng, OPT bằng 0, trạng thái ban đầu và quy ước thời điểm tính chi phí.

**Bước 10: Đối chiếu thực nghiệm.**

So sánh với OPT chính xác, cận dưới hoặc bộ giải gần tối ưu và nêu rõ mức bảo đảm của benchmark.

## 15. Những lỗi thường gặp

- **Cho rằng OPT là một thuật toán trực tuyến tốt nhất.** OPT biết toàn bộ tương lai của chuỗi cụ thể.
- **So sánh trên hai chuỗi khác nhau.** Tử số và mẫu số phải dùng cùng \(\sigma\).
- **Cho OPT thêm tài nguyên.** Benchmark chuẩn phải dùng cùng giới hạn tài nguyên.
- **Cho OPT vi phạm ràng buộc.** Biết tương lai không có nghĩa được phép bỏ qua quy tắc hợp lệ.
- **Nhầm OPT với chính sách tối ưu theo phân phối.** Một bên biết chuỗi cụ thể, bên kia tối ưu kỳ vọng trước khi biết chuỗi.
- **Chỉ thử vài chuỗi thuận lợi.** Tỷ lệ cạnh tranh là bảo đảm trên mọi chuỗi hợp lệ.
- **Bỏ qua hằng số cộng.** Chi phí khởi tạo cố định có thể làm tỷ số thuần không xác định khi OPT bằng 0.
- **Dùng nghiệm gần tối ưu như nghiệm chính xác.** Phải nêu hệ số xấp xỉ và điều chỉnh kết luận.
- **Coi kết quả thực nghiệm là chứng minh cạnh tranh.** Benchmark trên một tập dữ liệu không bao phủ mọi chuỗi.
- **Bỏ qua chi phí tính OPT.** Benchmark có thể tốn nhiều thời gian hoặc bộ nhớ.
- **Không nêu mô hình đối thủ cho thuật toán ngẫu nhiên.** Bảo đảm có thể khác giữa đối thủ oblivious và adaptive.
- **Nhầm tỷ lệ cạnh tranh với thời gian chạy.** Tỷ lệ đo chất lượng mục tiêu, không tự mô tả chi phí CPU.

## 16. Bài tập tự kiểm tra

### Bài 1: Định nghĩa OPT

Một thuật toán trực tuyến và một bộ giải ngoại tuyến cùng xử lý chuỗi \(\sigma\). Khác biệt cốt lõi giữa chúng là gì?

**Lời giải.** Thuật toán trực tuyến chỉ biết tiền tố đã đến khi ra quyết định. Bộ giải ngoại tuyến biết toàn bộ chuỗi \(\sigma\) trước khi chọn phương án.

### Bài 2: Kiểm tra benchmark công bằng

Một cache trực tuyến có dung lượng 4 trang, nhưng OPT được cấp 8 trang. Có thể dùng tỷ số đó làm tỷ lệ cạnh tranh chuẩn không?

**Lời giải.** Không. Hai phương án không có cùng giới hạn tài nguyên. Có thể nghiên cứu mô hình resource augmentation riêng, nhưng phải nêu rõ OPT được cấp thêm tài nguyên và không gọi đó là phép so sánh chuẩn cùng mô hình.

### Bài 3: Tỷ lệ cạnh tranh

Một thuật toán có chi phí \(A(\sigma)=36\), còn OPT có chi phí 24 trên cùng chuỗi. Tỷ số chi phí là bao nhiêu?

**Lời giải.**

\[
\frac{A(\sigma)}{OPT(\sigma)}
=
\frac{36}{24}=1.5.
\]

### Bài 4: Hằng số cộng

Vì sao định nghĩa cạnh tranh có thể cần \(\beta\) trong:

\[
A(\sigma)\le cOPT(\sigma)+\beta?
\]

**Lời giải.** Hằng số cộng xử lý chi phí khởi tạo cố định hoặc trường hợp OPT bằng 0. Nó phải độc lập với chuỗi đầu vào.

### Bài 5: Ski rental

Giá thuê là 8 đơn vị mỗi ngày, giá mua là 80. Ngưỡng thuê trước khi mua là bao nhiêu ngày?

**Lời giải.**

\[
m=B/r=80/8=10\text{ ngày}.
\]

### Bài 6: Ski rental dài hạn

Với \(r=8\), \(B=80\), nếu cần thiết bị trong 25 ngày, chi phí của chiến lược thuê 10 ngày rồi mua và của OPT là bao nhiêu?

**Lời giải.**

\[
A=10\cdot8+80=160,
\qquad
OPT=80.
\]

Tỷ số là 2.

### Bài 7: Paging

Trong mô hình paging chuẩn, MIN chọn trang để loại theo quy tắc nào?

**Lời giải.** MIN loại trang có lần sử dụng tiếp theo xa nhất trong tương lai; trang không được dùng lại có thể được xem là có lần dùng tiếp theo ở vô cực.

### Bài 8: Cận dưới của OPT

Một cận dưới L thỏa \(L(\sigma)\le OPT(\sigma)\). Nếu chứng minh \(A(\sigma)\le 3L(\sigma)\), ta suy ra điều gì?

**Lời giải.**

\[
A(\sigma)\le3L(\sigma)\le3OPT(\sigma).
\]

Vì vậy A là 3-competitive trong mô hình đó.

### Bài 9: OPT và kỳ vọng

\(\mathbb{E}[OPT(\sigma)]\) có nhất thiết bằng chi phí kỳ vọng của chính sách trực tuyến tối ưu theo phân phối không?

**Lời giải.** Không. OPT biết trước từng chuỗi cụ thể, còn chính sách trực tuyến phải quyết định khi chưa biết tương lai. Hai phép tối ưu diễn ra ở hai thời điểm thông tin khác nhau.

### Bài 10: Benchmark gần tối ưu

Một bộ giải ngoại tuyến trả \(\widetilde{OPT}\) thỏa \(OPT\le\widetilde{OPT}\le1.2OPT\). Nếu A có \(A\le2\widetilde{OPT}\), cận so với OPT là bao nhiêu?

**Lời giải.**

\[
A\le2\widetilde{OPT}
\le2.4OPT.
\]

Do đó A có bảo đảm không quá 2,4 lần OPT theo các giả định đã nêu.

## 17. Kết luận

Bộ giải tối ưu ngoại tuyến là mốc đối chiếu tự nhiên cho thuật toán trực tuyến vì nó biết toàn bộ chuỗi yêu cầu trước khi quyết định. Giá trị \(\mathrm{OPT}(\sigma)\) phải được tính trên cùng chuỗi, cùng giới hạn tài nguyên, cùng quy tắc hợp lệ và cùng hàm mục tiêu với thuật toán đang đánh giá.

Trong bài toán tối thiểu hóa, một bảo đảm cạnh tranh thường có dạng:

\[
A(\sigma)\le cOPT(\sigma)+\beta.
\]

Hệ số c đo khoảng cách theo tỷ lệ trong trường hợp xấu nhất; hằng số cộng \(\beta\) xử lý các chi phí cố định và trường hợp biên. Bài toán thuê hay mua cho thấy một chiến lược trực tuyến đơn giản có thể đạt tỷ lệ 2, trong khi thuật toán MIN của paging dùng thông tin tương lai để tối thiểu hóa số lần cache miss.

OPT có thể chỉ là chuẩn toán học và không nhất thiết tính được hiệu quả. Khi không thể tìm nghiệm chính xác, ta có thể dùng cận dưới đã chứng minh hoặc bộ giải gần tối ưu với hệ số sai số được nêu rõ. Cuối cùng, cần phân biệt tỷ lệ cạnh tranh với hiệu năng thực nghiệm: một thuật toán có bảo đảm tốt vẫn cần được đo về thời gian, bộ nhớ và chi phí vận hành trên workload thật.
