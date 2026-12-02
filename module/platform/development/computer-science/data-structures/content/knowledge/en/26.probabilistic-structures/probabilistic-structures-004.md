# Chọn số bit, số hàm băm và dung lượng dự kiến

Một Bloom filter có thể trả lời nhanh câu hỏi “phần tử này có thể đã xuất hiện chưa?” mà không cần lưu toàn bộ phần tử. Cấu trúc này dùng một mảng bit và một số hàm băm: khi thêm phần tử, ta bật một nhóm bit; khi kiểm tra, ta xem tất cả bit tương ứng đã bật chưa. Bloom filter tiết kiệm bộ nhớ, nhưng có thể báo **dương tính giả**: một phần tử chưa từng được thêm vẫn có thể có tất cả bit cần kiểm tra đã được bật bởi các phần tử khác.

Khi thiết kế Bloom filter, ba tham số gắn chặt với nhau:

- `n`: số phần tử phân biệt dự kiến sẽ được thêm vào.
- `m`: số bit trong bộ lọc.
- `k`: số lần băm (số vị trí bit được kiểm tra cho mỗi phần tử).

Ngoài ra, ta chọn tỷ lệ dương tính giả mục tiêu `p`. Từ `n` và `p`, có thể tính số bit cần cấp phát và số hàm băm gần tối ưu. Nếu dự kiến dung lượng sai, tỷ lệ dương tính giả thực tế có thể tăng mạnh khi bộ lọc bị nạp quá mức.

Bài thuộc chương **Cấu trúc xác suất** của học phần **COMPUTER_SCIENCE_DATA_STRUCTURES**. Học phần xây dựng nền tảng cấu trúc dữ liệu qua mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị; đồng thời học bất biến, thao tác và độ phức tạp thời gian/bộ nhớ để lựa chọn cấu trúc phù hợp. Bài này tập trung vào **chọn số bit, số hàm băm và dung lượng dự kiến** khi thiết kế Bloom filter, cùng các giả định, công thức và cách theo dõi mức sử dụng.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích cách Bloom filter biểu diễn membership bằng mảng bit.
2. Phân biệt false positive và false negative.
3. Xác định ý nghĩa của số phần tử dự kiến `n`, số bit `m`, số hàm băm `k` và tỷ lệ dương tính giả `p`.
4. Sử dụng công thức ước lượng tỷ lệ dương tính giả.
5. Tính số bit tối thiểu gần tối ưu từ `n` và `p`.
6. Chọn số hàm băm nguyên gần tối ưu và tính lại tỷ lệ dự kiến sau khi làm tròn.
7. Tính dung lượng phần tử dự kiến từ bộ nhớ và tỷ lệ dương tính giả mục tiêu.
8. Ước lượng ảnh hưởng của việc vượt quá dung lượng đã thiết kế.
9. Dùng double hashing để tạo nhiều vị trí bit với ít lần tính hash.
10. Chọn tham số theo workload, chi phí bộ nhớ và số truy vấn.
11. Nhận diện giới hạn khi xóa phần tử hoặc thay đổi dung lượng.
12. So sánh Bloom filter chuẩn với counting và scalable Bloom filter.

## 2. Bloom filter hoạt động như thế nào?

Bloom filter chuẩn gồm:

- Một mảng `m` bit, ban đầu tất cả bằng `0`.
- `k` hàm băm hoặc `k` vị trí băm cho mỗi phần tử.
- Một quy tắc ánh xạ kết quả băm vào chỉ số từ `0` đến `m-1`.

Để thêm phần tử `x`:

1. Tính `k` vị trí bit của `x`.
2. Bật tất cả các bit đó thành `1`.

Để kiểm tra `x`:

- Nếu có ít nhất một bit tương ứng bằng `0`, chắc chắn `x` chưa được thêm.
- Nếu tất cả bit tương ứng đều bằng `1`, `x` có thể đã được thêm.

Vì nhiều phần tử có thể bật trùng các bit, trạng thái tất cả bit đều bằng `1` không chứng minh phần tử đã xuất hiện. Đó là nguồn gốc của false positive.

## 3. False positive và false negative

Với Bloom filter chuẩn chỉ hỗ trợ thêm:

| Kết quả kiểm tra | Diễn giải |
|---|---|
| Trả về “chắc chắn không có” | Không có false negative nếu việc thêm và kiểm tra dùng cùng quy tắc băm |
| Trả về “có thể có” | Có thể là phần tử đã thêm hoặc false positive |

**False positive rate (FPR)** là xác suất một phần tử chưa từng được thêm vẫn vượt qua phép kiểm tra. Đây là xác suất có điều kiện trên truy vấn phần tử vắng mặt, theo mô hình băm và trạng thái bộ lọc.

Ví dụ, `p=0.01` nghĩa là một truy vấn cho phần tử không có trong tập có xác suất khoảng `1%` nhận kết quả “có thể có”. Nó không có nghĩa 1% mọi truy vấn đều sai; tỷ lệ lỗi quan sát trên toàn workload còn phụ thuộc tỷ lệ truy vấn thực sự vắng mặt.

Bloom filter chuẩn không tạo false negative nếu:

- Không xóa bit khi loại một phần tử.
- Không thay đổi hàm băm hoặc tham số giữa lúc thêm và kiểm tra.
- Dữ liệu bit không bị hỏng.

## 4. Bốn tham số cần phân biệt

| Ký hiệu | Ý nghĩa | Đơn vị |
|---|---|---|
| `n` | Số phần tử phân biệt đã thêm hoặc dự kiến thêm | Phần tử |
| `m` | Số bit trong mảng bit | Bit |
| `k` | Số vị trí băm cho mỗi phần tử | Hàm/vị trí |
| `p` | Tỷ lệ dương tính giả mục tiêu hoặc ước lượng | Xác suất, từ 0 đến 1 |

Một tham số thường dùng để so sánh hiệu quả bộ nhớ là **số bit trên mỗi phần tử**:

\[
b=\frac{m}{n}.
\]

`b` càng lớn thì mỗi phần tử được cấp nhiều bit hơn và FPR có thể thấp hơn, nhưng bộ nhớ tăng. `k` điều khiển số bit được bật/kiểm tra cho mỗi phần tử; tăng `k` không phải lúc nào cũng tốt vì quá nhiều lần băm sẽ làm mảng bit nhanh bão hòa.

## 5. Giả định của mô hình phân tích

Các công thức thiết kế Bloom filter thường giả định:

1. Mỗi hàm băm phân phối đều trên `m` vị trí.
2. Các kết quả băm đủ độc lập hoặc gần độc lập.
3. Các phần tử được băm nhất quán khi thêm và kiểm tra.
4. Bộ lọc được phân tích sau khi đã thêm khoảng `n` phần tử phân biệt.
5. Bloom filter chuẩn chỉ bật bit, không xóa bit.

Đây là mô hình xác suất, không phải cam kết tuyệt đối cho mọi bộ dữ liệu và mọi hàm băm. Hàm băm chất lượng kém, khóa có cấu trúc đặc biệt hoặc cách mã hóa không nhất quán có thể làm FPR thực tế khác dự đoán.

## 6. Xác suất một bit vẫn bằng 0

Mỗi lần băm chọn một trong `m` bit. Với giả định chọn đều và độc lập, xác suất một lần băm không chọn một bit cụ thể là:

\[
1-\frac{1}{m}.
\]

Sau `kn` lần băm khi thêm `n` phần tử, xác suất bit đó chưa từng được chọn là:

\[
\left(1-\frac{1}{m}\right)^{kn}.
\]

Với `m` đủ lớn, dùng xấp xỉ:

\[
\left(1-\frac{1}{m}\right)^{kn}
\approx e^{-kn/m}.
\]

Do đó tỷ lệ bit đã bật kỳ vọng xấp xỉ:

\[
\boxed{q=1-e^{-kn/m}.}
\]

`q` còn gọi là occupancy hoặc tỷ lệ bit đang bật. Khi số phần tử thêm tăng, `q` tăng; càng nhiều bit đã bật thì một truy vấn vắng mặt càng dễ tình cờ gặp toàn bit `1`.

## 7. Công thức ước lượng false positive rate

Một phần tử chưa có trong bộ lọc được băm tới `k` vị trí. Theo mô hình đơn giản, xác suất mỗi vị trí đã là bit `1` xấp xỉ `q`. Xác suất tất cả `k` vị trí đều bằng `1` là:

\[
\boxed{p\approx\left(1-e^{-kn/m}\right)^k.}
\]

Đây là công thức cơ bản để đánh giá một bộ tham số `m,k` sau khi đã thêm `n` phần tử.

Có thể đọc công thức theo hai bước:

1. `e^{-kn/m}` ước lượng phần bit còn bằng 0.
2. `1-e^{-kn/m}` ước lượng phần bit đã bật; lũy thừa `k` là xác suất tất cả vị trí kiểm tra đều bật.

FPR không giảm mãi khi tăng `k`. Với `m,n` cố định, ban đầu tăng `k` giúp mỗi phần tử đánh dấu đủ vị trí hơn; sau một điểm tối ưu, nó bật quá nhiều bit và làm các truy vấn vắng mặt dễ vượt qua.

## 8. Chọn số hàm băm tối ưu khi m và n đã biết

Với `m` và `n` cố định, ta muốn chọn `k` để tối thiểu hóa:

\[
p(k)=\left(1-e^{-kn/m}\right)^k.
\]

Xem `k` như biến thực dương và tối ưu biểu thức, nghiệm cho:

\[
\boxed{k_{\mathrm{opt}}=\frac{m}{n}\ln 2.}
\]

Vì số hàm băm phải là số nguyên dương, trong triển khai ta chọn số nguyên gần giá trị này, thường là:

\[
k=\max\left(1,\operatorname{round}
\left(\frac{m}{n}\ln2\right)\right).
\]

Sau khi làm tròn, nên thay `k` nguyên trở lại công thức FPR để ước lượng kết quả thực tế. Không nên mặc định FPR vẫn chính xác bằng mục tiêu chỉ vì `k` đã được làm tròn.

## 9. Trạng thái tối ưu: khoảng một nửa số bit được bật

Thay `k_{\mathrm{opt}}` vào biểu thức occupancy:

\[
q=1-e^{-k_{\mathrm{opt}}n/m}
=1-e^{-\ln2}
=\frac12.
\]

Vì vậy, tại điểm tối ưu liên tục, khoảng một nửa số bit được bật và một nửa còn tắt.

FPR tại điểm này:

\[
p_{\mathrm{opt}}\approx\left(\frac12\right)^{k_{\mathrm{opt}}}.
\]

Thay công thức của `k_{\mathrm{opt}}` vào, ta cũng có:

\[
\boxed{
p_{\mathrm{opt}}\approx(0.6185)^{m/n}.
}
\]

Nếu đã chọn FPR mục tiêu và đang ở cấu hình tối ưu liên tục, số hash tương ứng có thể viết:

\[
k_{\mathrm{opt}}\approx-\frac{\ln p}{\ln2}.
\]

Đây là một cách trực quan để nhớ mối quan hệ: chọn số hàm băm để occupancy ở vùng gần 50%, thay vì cố bật càng nhiều bit càng tốt.

## 10. Tính số bit cần thiết từ n và p

Nếu biết số phần tử phân biệt dự kiến `n` và FPR mục tiêu `p`, số bit tối ưu gần đúng là:

\[
\boxed{
m=-\frac{n\ln p}{(\ln2)^2}
}
\]

Trong thực tế, `m` phải là số nguyên và thường được làm tròn lên:

\[
m_{\mathrm{bits}}=
\left\lceil-\frac{n\ln p}{(\ln2)^2}\right\rceil.
\]

Sau đó tính số hàm băm:

\[
\boxed{
k_{\mathrm{opt}}=\frac{m_{\mathrm{bits}}}{n}\ln2.
}
\]

Hai công thức này cho phép thiết kế từ yêu cầu chất lượng:

- `n` cho biết bộ lọc cần chứa bao nhiêu phần tử phân biệt.
- `p` cho biết xác suất dương tính giả mong muốn.
- `m` cho biết ngân sách bit.
- `k` cho biết số vị trí cần băm mỗi lần.

## 11. Số bit trên mỗi phần tử

Chia công thức số bit cho `n`:

\[
\boxed{
b=\frac{m}{n}=-\frac{\ln p}{(\ln2)^2}.
}
\]

Vì vậy, trong mô hình lý tưởng, số bit trên mỗi phần tử phụ thuộc vào FPR mục tiêu, không phụ thuộc trực tiếp vào tổng số phần tử. Muốn giảm FPR, cần tăng ngân sách bit trên mỗi phần tử.

| FPR mục tiêu | Bit trên mỗi phần tử, xấp xỉ | Số hash tối ưu, xấp xỉ |
|---:|---:|---:|
| 10% (0.1) | 4.79 | 3.32 |
| 1% (0.01) | 9.59 | 6.64 |
| 0.1% (0.001) | 14.38 | 9.97 |
| 0.01% (0.0001) | 19.17 | 13.29 |

FPR giảm 10 lần không chỉ cần thêm một ít bit; nó cần thêm khoảng `\ln(10)/(\ln2)^2`, tức khoảng 4.79 bit trên mỗi phần tử.

## 12. Ví dụ thiết kế: một triệu phần tử, FPR 1%

Giả sử hệ thống cần kiểm tra khoảng `n=1{,}000{,}000` phần tử phân biệt và muốn FPR mục tiêu `p=0.01`.

Tính số bit:

\[
m=-\frac{1{,}000{,}000\ln(0.01)}{(\ln2)^2}
\approx9{,}585{,}058\text{ bit}.
\]

Đổi sang byte:

\[
\left\lceil\frac{9{,}585{,}058}{8}\right\rceil
=1{,}198{,}133\text{ byte}.
\]

Tức khoảng 1.14 MiB (chưa tính metadata và overhead của runtime).

Số hash tối ưu:

\[
k_{\mathrm{opt}}=
\frac{9{,}585{,}058}{1{,}000{,}000}\ln2
\approx6.64.
\]

Chọn `k=7`. Do `k` đã được làm tròn, FPR ước lượng cần được tính lại bằng:

\[
p\approx\left(1-e^{-7\cdot1{,}000{,}000/9{,}585{,}058}\right)^7,
\]

cho kết quả xấp xỉ 1%. Đây là kích thước mảng bit, không phải tổng bộ nhớ của cả tiến trình.

## 13. Nếu ngân sách bộ nhớ đã cố định thì sao?

Đôi khi hệ thống biết trước có thể cấp phát `B` byte. Khi đó:

\[
m=8B
\]

bit, nếu toàn bộ `B` byte dành cho bit array.

Với số phần tử dự kiến `n`:

1. Tính `k_{\mathrm{opt}}=(m/n)\ln2`.
2. Làm tròn thành số nguyên dương.
3. Tính FPR dự kiến từ công thức tổng quát.
4. Nếu FPR cao hơn yêu cầu, giảm dung lượng phần tử hoặc tăng bộ nhớ.

Nếu muốn chọn `n` tối đa cho `m,k` cố định và FPR không vượt `p` theo mô hình xấp xỉ:

\[
\boxed{
n\le-\frac{m}{k}
\ln\left(1-p^{1/k}\right).
}
\]

Đây là phép đảo công thức FPR theo `n`. Nó hữu ích khi bộ nhớ là giới hạn cứng và cần biết bộ lọc có thể chứa tối đa bao nhiêu phần tử với số hash đã chọn.

## 14. Dung lượng dự kiến phải là số phần tử phân biệt

`n` trong công thức là số phần tử phân biệt thực sự được thêm vào, không nhất thiết là số lần gọi hàm insert.

Ví dụ, nếu cùng một khóa được thêm 100 lần, Bloom filter chuẩn vẫn chỉ bật lại các bit đã bật. Việc thêm lặp không làm tăng số bit khác nhau được bật như thêm 100 khóa mới.

Khi dự báo dung lượng, hãy ước lượng:

- Số khóa phân biệt trong toàn bộ thời gian sống của filter.
- Đỉnh số khóa có thể tồn tại đồng thời nếu filter được reset theo chu kỳ.
- Khả năng dữ liệu trùng, chuẩn hóa và canonicalization.
- Tốc độ tăng dữ liệu trong tương lai.

Nếu không chắc, hãy thiết kế theo số lượng phân biệt ở thời điểm đỉnh cộng biên an toàn. Dùng số lần sự kiện hoặc số request thô có thể làm dự báo sai đáng kể.

## 15. Điều gì xảy ra khi thêm quá số phần tử dự kiến?

Giả sử bộ lọc được thiết kế cho `n` phần tử nhưng thực tế có `n'` lớn hơn. Với `m,k` không đổi:

\[
p(n')\approx\left(1-e^{-kn'/m}\right)^k.
\]

Khi `n'` tăng, occupancy tăng và FPR tăng nhanh. Bộ lọc không tự mở rộng và không tự báo rằng mục tiêu FPR đã bị vượt qua.

Ví dụ, bộ lọc được thiết kế cho một triệu phần tử với khoảng 9.59 triệu bit và 7 hash. Nếu số phần tử tăng lên 1.5 triệu mà vẫn giữ nguyên mảng bit, FPR ước lượng có thể tăng lên khoảng vài phần trăm, xấp xỉ 5.8%, thay vì 1%.

Do đó, dung lượng dự kiến là một quyết định vận hành. Cần theo dõi số phần tử đã thêm hoặc tỷ lệ bit bật để phát hiện sớm việc nạp quá mức.

## 16. Dùng occupancy để ước lượng số phần tử đã thêm

Nếu đo được tỷ lệ bit đang bật `q`, từ:

\[
q\approx1-e^{-kn/m}
\]

có thể suy ra:

\[
\boxed{
\hat n\approx-\frac{m}{k}\ln(1-q).
}
\]

Đây là ước lượng số phần tử phân biệt đã thêm dựa trên occupancy. Khi `q` tiến gần 1, nhiều trạng thái khác nhau đều tạo ra mảng gần như toàn bit 1; ước lượng trở nên rất nhạy với sai số đo và bộ lọc gần bão hòa.

Có thể dùng `\hat n` hoặc `q` làm tín hiệu vận hành:

- Cảnh báo khi gần chạm dung lượng thiết kế.
- Tạo filter mới trước khi FPR vượt ngưỡng.
- Quyết định chuyển sang scalable Bloom filter.

Đây là ước lượng theo mô hình, không phải bộ đếm chính xác. Bloom filter chuẩn không lưu đủ thông tin để khôi phục chính xác tập phần tử đã thêm.

## 17. Chi phí thời gian khi tăng số hàm băm

Mỗi lần thêm hoặc kiểm tra một phần tử cần tính và truy cập `k` vị trí bit:

- Thêm: `O(k)` thao tác bit.
- Kiểm tra: tối đa `O(k)` thao tác bit; có thể dừng sớm khi gặp bit 0.
- Bộ nhớ: `O(m)` bit cho bit array.

Tăng `k` có thể giảm FPR trong vùng trước điểm tối ưu, nhưng cũng:

- Tăng CPU cho mỗi insert/query.
- Tăng số lần truy cập bộ nhớ.
- Làm bit array bão hòa nhanh hơn nếu vượt quá `k_{\mathrm{opt}}`.

Vì vậy, không nên chọn `k` quá lớn chỉ để “an toàn”. Hãy cân bằng FPR, latency và throughput của workload.

## 18. Double hashing: tạo k vị trí từ hai hash

Tính `k` hàm băm độc lập riêng biệt có thể tốn CPU. Một cách thực tế là dùng **double hashing**:

\[
\boxed{
h_i(x)=(h_1(x)+i\cdot h_2(x))\bmod m,
\quad i=0,\ldots,k-1.
}
\]

Chỉ cần hai giá trị hash ban đầu, sau đó tạo `k` vị trí bằng phép cộng và modulo.

Để dãy vị trí có chu kỳ đầy đủ trên mảng `m` bit, bước nhảy `h_2(x)` nên nguyên tố cùng nhau với `m`:

\[
\gcd(h_2(x),m)=1.
\]

Nếu `m` là số nguyên tố, mọi bước nhảy khác 0 modulo `m` đều thỏa. Nếu `m` là lũy thừa của 2, chọn bước nhảy lẻ sẽ thỏa. Với `m` tổng quát, có thể điều chỉnh bước nhảy cho tới khi gcd bằng 1.

Double hashing không tạo ra các hàm băm độc lập hoàn toàn; nó là kỹ thuật thực tế có chất lượng tốt dưới các giả định phù hợp. Cần dùng hash nền đủ phân tán và kiểm thử với phân bố khóa thực tế.

## 19. Tính nhất quán của hash

Phần tử được thêm và truy vấn phải tạo đúng cùng một dãy vị trí. Cần thống nhất:

- Cách mã hóa chuỗi thành byte.
- Chuẩn hóa chữ hoa/thường, Unicode hoặc định dạng khóa.
- Kiểu dữ liệu và serialization.
- Seed và phiên bản hàm băm.
- Giá trị `m` và `k` của filter.

Không nên dùng hàm hash tích hợp của Python làm định dạng lưu trữ lâu dài nếu filter phải được đọc lại ở tiến trình khác: hash chuỗi có thể được randomize giữa các lần chạy. Hãy dùng hàm băm ổn định và lưu metadata phiên bản/seed cần thiết.

Nếu đầu vào do người dùng không tin cậy kiểm soát, cân nhắc hash có khóa hoặc cơ chế chống đầu vào đối kháng. Bloom filter là cấu trúc xác suất cho membership, không phải cơ chế bảo mật hay chữ ký xác thực dữ liệu.

## 20. Ví dụ cài đặt Python

Lớp sau nhận số phần tử phân biệt dự kiến và FPR mục tiêu, tự tính `m` và `k`. Ví dụ dùng BLAKE2b để tạo hai hash nền, rồi double hashing để xác định vị trí. API chỉ nhận `bytes` nhằm làm rõ rằng chuẩn hóa và mã hóa khóa phải được quyết định ở tầng gọi.

```python
import hashlib
from math import ceil, gcd, exp, log


class BloomFilter:
    def __init__(self, expected_items, target_fpr):
        if (not isinstance(expected_items, int)
                or isinstance(expected_items, bool)
                or expected_items <= 0):
            raise ValueError("expected_items must be positive")
        if not 0 < target_fpr < 1:
            raise ValueError("target_fpr must be between 0 and 1")

        self.capacity = expected_items
        self.target_fpr = target_fpr

        bits = -expected_items * log(target_fpr) / (log(2) ** 2)
        self.num_bits = max(1, ceil(bits))
        optimal_hashes = (self.num_bits / expected_items) * log(2)
        self.num_hashes = max(1, int(optimal_hashes + 0.5))

        self.bits = bytearray((self.num_bits + 7) // 8)

    def _hash_pair(self, item):
        if not isinstance(item, bytes):
            raise TypeError("BloomFilter keys must be bytes")

        digest = hashlib.blake2b(item, digest_size=16).digest()
        h1 = int.from_bytes(digest[:8], "big")
        h2 = int.from_bytes(digest[8:], "big")

        if self.num_bits == 1:
            return 0, 0

        step = h2 % self.num_bits
        if step == 0:
            step = 1
        while gcd(step, self.num_bits) != 1:
            step = (step + 1) % self.num_bits
            if step == 0:
                step = 1

        return h1 % self.num_bits, step

    def _positions(self, item):
        first, step = self._hash_pair(item)
        for i in range(self.num_hashes):
            yield (first + i * step) % self.num_bits

    def add(self, item):
        for position in self._positions(item):
            byte_index = position // 8
            bit_mask = 1 << (position % 8)
            self.bits[byte_index] |= bit_mask

    def might_contain(self, item):
        for position in self._positions(item):
            byte_index = position // 8
            bit_mask = 1 << (position % 8)
            if not (self.bits[byte_index] & bit_mask):
                return False
        return True

    @property
    def memory_bytes(self):
        return len(self.bits)

    def estimated_fpr(self, inserted_distinct_items):
        n = inserted_distinct_items
        return (1 - exp(-self.num_hashes * n / self.num_bits)) ** self.num_hashes
```

Đây là cài đặt minh họa. Nó không lưu danh sách khóa, không hỗ trợ xóa an toàn và không tự tăng dung lượng khi vượt capacity. Để dùng trong hệ thống, cần quản lý version/seed/parameters khi serialize filter và kiểm thử chất lượng hash với dữ liệu thật.

## 21. Sử dụng và đọc tham số

```python
bf = BloomFilter(expected_items=1_000_000, target_fpr=0.01)

bf.add(b"user:1001")
bf.add(b"user:1002")

print(bf.might_contain(b"user:1001"))  # True
print(bf.might_contain(b"user:9999"))  # Có thể True hoặc False

print(bf.num_bits)
print(bf.num_hashes)
print(bf.memory_bytes)
print(bf.estimated_fpr(1_000_000))
```

Nếu `might_contain` trả `False`, phần tử chắc chắn chưa được thêm theo các giả định của Bloom filter chuẩn. Nếu trả `True`, ứng dụng có thể kiểm tra nguồn dữ liệu chính xác hơn trước khi khẳng định phần tử tồn tại.

## 22. Bloom filter trong một pipeline tra cứu

Một cách dùng phổ biến là đặt Bloom filter trước một kho dữ liệu chính xác:

```text
             Truy vấn khóa x
                    |
                    v
             Bloom filter
              /       \
        bit bằng 0   tất cả bit bằng 1
            |               |
            v               v
      Chắc chắn vắng     Tra kho dữ liệu
        mặt; bỏ qua       chính xác
                            |
                     +------+------+
                     |             |
                   Có khóa       Không có
                     |             |
                  Trả kết quả   False positive
```

Bloom filter giúp tránh nhiều lần đọc kho dữ liệu đắt tiền khi phần lớn truy vấn là khóa không tồn tại. False positive chỉ gây thêm một lần tra cứu; nó không được phép làm ứng dụng trả lời sai rằng khóa chắc chắn tồn tại.

Nếu chi phí một lần tra cứu kho chính xác là lớn, giảm FPR có thể tiết kiệm nhiều chi phí I/O. Nếu truy vấn vắng mặt hiếm, bộ nhớ thêm để giảm FPR có thể không đáng.

## 23. Chọn p theo chi phí nghiệp vụ

Không nên chọn FPR chỉ vì một con số tròn đẹp. Hãy xét:

- Số truy vấn phần tử vắng mặt trong một đơn vị thời gian.
- Chi phí trung bình của một lần false positive (ví dụ một lần đọc disk hoặc gọi service).
- Bộ nhớ có thể dành cho filter.
- Độ trễ cho phép.
- Chi phí CPU của `k` lần băm.

Nếu có `Q` truy vấn vắng mặt và FPR xấp xỉ `p`, số false positive kỳ vọng là:

\[
E[FP]\approx Qp.
\]

Ví dụ, `Q=10^7` truy vấn vắng mặt và `p=0.01` cho khoảng `10^5` false positive kỳ vọng. Nếu mỗi lần gây một lần đọc đắt tiền, chi phí có thể đáng kể.

Đây là kỳ vọng, không phải cam kết số false positive chính xác. Các truy vấn và trạng thái bit có thể không độc lập hoàn toàn trong workload thực.

## 24. Bloom filter chuẩn không hỗ trợ xóa phần tử

Khi thêm một phần tử, nhiều khóa có thể cùng bật một bit. Nếu xóa một phần tử rồi tắt các bit tương ứng, ta có thể vô tình tắt bit mà phần tử khác vẫn cần. Khi đó một phần tử đã thêm có thể bị trả về “chắc chắn không có”, tạo false negative.

Vì vậy, Bloom filter chuẩn chỉ hỗ trợ thêm và kiểm tra; không xóa từng phần tử an toàn.

Nếu cần xóa:

- **Counting Bloom filter** thay bit bằng bộ đếm nhỏ tại mỗi vị trí; thêm thì tăng, xóa thì giảm.
- Bộ đếm có thể tràn nếu quá nhỏ.
- Counting filter dùng nhiều bộ nhớ hơn bit array chuẩn.
- Xóa chỉ an toàn nếu quản lý đúng multiplicity và không giảm bộ đếm dưới 0.

Một lựa chọn khác là xây filter mới từ tập dữ liệu hiện tại theo chu kỳ, thay vì xóa trực tiếp.

## 25. Scalable Bloom filter khi chưa biết trước dung lượng

Nếu số phần tử tăng không thể dự báo, một Bloom filter cố định có thể vượt capacity. **Scalable Bloom filter** dùng nhiều lớp filter:

1. Bắt đầu với một filter có dung lượng ban đầu.
2. Khi filter hiện tại gần đầy, tạo filter mới lớn hơn.
3. Khi kiểm tra, hỏi lần lượt các filter; chỉ trả “chắc chắn không có” nếu tất cả đều trả âm tính.
4. Chia ngân sách FPR cho các lớp để tổng FPR vẫn nằm trong giới hạn.

Nếu lớp thứ `i` có FPR `p_i`, xác suất false positive tổng không vượt tổng các xác suất lớp theo union bound:

\[
P(FP_{\mathrm{total}})\le\sum_i p_i.
\]

Vì vậy có thể chọn dãy `p_i` sao cho:

\[
\sum_i p_i\le p_{\mathrm{total,target}}.
\]

Scalable filter đổi việc phải dự đoán chính xác một capacity duy nhất lấy thêm metadata và nhiều lần kiểm tra qua các lớp. Chi phí query tăng theo số lớp.

## 26. Những sai lầm khi chọn m, k và n

| Sai lầm | Hậu quả | Cách đúng |
|---|---|---|
| Dùng số lần insert thay cho số khóa phân biệt | Dự báo capacity sai | Ước lượng unique items |
| Chọn m mà không xác định p mục tiêu | Không biết mức false positive chấp nhận được | Chọn yêu cầu FPR theo chi phí nghiệp vụ |
| Tăng k càng nhiều càng tốt | Bit array bão hòa nhanh và CPU tăng | Dùng k gần tối ưu, sau đó tính lại FPR |
| Quên làm tròn k thành số nguyên | Cấu hình không triển khai được | Chọn k nguyên dương gần tối ưu |
| Không tính lại FPR sau làm tròn | Đánh giá sai chất lượng thực tế | Thay m,k,n đã chọn vào công thức |
| Dùng m tính theo bit nhưng cấp phát byte như thể m là byte | Cấp phát sai kích thước | Đổi bytes thành 8B bits và làm tròn byte |
| Không dự phòng tăng trưởng | FPR tăng khi vượt capacity | Thiết kế theo peak + margin hoặc dùng scalable filter |
| Tin Bloom filter có thể xóa bằng cách tắt bit | Tạo false negative | Dùng counting filter hoặc rebuild |
| Dùng hash không ổn định giữa tiến trình | Add và query tạo vị trí khác nhau | Dùng hash ổn định và lưu metadata |
| Bỏ qua chuẩn hóa dữ liệu | Cùng khóa logic có thể tạo byte khác nhau | Canonicalize trước khi hash |
| Coi FPR là tỷ lệ lỗi của mọi truy vấn | Dự báo sai số lần tra cứu bổ sung | Nhân p với số truy vấn vắng mặt |
| Coi FPR là bảo đảm cứng | Không phản ánh giả định ngẫu nhiên | Xem đây là ước lượng và đo thực tế |

## 27. Bài tập vận dụng

**Bài 1 — Tham số.** Trong Bloom filter, `m` và `k` lần lượt biểu diễn điều gì?

**Gợi ý:** `m` là số bit; `k` là số vị trí băm trên mỗi phần tử.

**Bài 2 — False positive.** Nếu một phần tử chưa thêm có tất cả bit kiểm tra bằng 1, filter có thể kết luận chắc chắn phần tử tồn tại không?

**Gợi ý:** Không; chỉ trả “có thể có”.

**Bài 3 — Occupancy.** Với `n` phần tử và `k` hash, công thức xấp xỉ tỷ lệ bit bật là gì?

**Gợi ý:** `q=1-e^{-kn/m}`.

**Bài 4 — FPR.** Viết công thức xấp xỉ FPR theo `m,n,k`.

**Gợi ý:** `p=(1-e^{-kn/m})^k`.

**Bài 5 — Hash tối ưu.** Khi `m` và `n` đã biết, `k` tối ưu liên tục bằng bao nhiêu?

**Gợi ý:** `k=(m/n)\ln2`.

**Bài 6 — Số bit.** Muốn thiết kế theo `n` và FPR mục tiêu `p`, dùng công thức nào để tính `m`?

**Gợi ý:** `m=-n\ln p/(\ln2)^2`.

**Bài 7 — Bit trên phần tử.** FPR mục tiêu 1% cần khoảng bao nhiêu bit trên mỗi phần tử?

**Gợi ý:** Khoảng 9.59 bit/phần tử.

**Bài 8 — Vượt capacity.** Vì sao thêm nhiều phần tử hơn dự kiến làm FPR tăng?

**Gợi ý:** Occupancy tăng; xác suất tất cả bit kiểm tra đều bằng 1 tăng.

**Bài 9 — Double hashing.** Công thức tạo vị trí thứ i từ hai hash nền là gì?

**Gợi ý:** `h_i(x)=(h_1(x)+i h_2(x)) mod m`.

**Bài 10 — Xóa.** Vì sao không thể tắt trực tiếp các bit của một khóa khi xóa?

**Gợi ý:** Khóa khác có thể đang dùng chung các bit đó.

**Bài 11 — Workload.** Có Q truy vấn vắng mặt và FPR p. Số false positive kỳ vọng là bao nhiêu?

**Gợi ý:** `Qp`.

**Bài 12 — Scalable.** Nếu filter tăng thành nhiều lớp, cần ràng buộc gì cho các FPR thành phần?

**Gợi ý:** Chọn tổng `\sum p_i` không vượt ngân sách FPR toàn bộ.

## 28. Checklist thiết kế Bloom filter

Trước khi cấp phát filter, hãy xác định:

1. **Unique capacity:** số phần tử phân biệt dự kiến ở đỉnh là bao nhiêu?
2. **FPR target:** tỷ lệ dương tính giả nào chấp nhận được theo nghiệp vụ?
3. **Memory budget:** có bao nhiêu byte thực sự dành cho bit array?
4. **Bit count:** `m` đã được tính từ `n,p` hoặc ngân sách byte?
5. **Hash count:** `k` có gần `(m/n)\ln2` và là số nguyên dương?
6. **Rounded FPR:** đã tính lại FPR sau khi làm tròn `m,k`?
7. **Hash quality:** hash có phân phối tốt và nhất quán?
8. **Double hashing:** bước nhảy có phù hợp với modulo `m`?
9. **Encoding:** khóa có được canonicalize và serialize nhất quán?
10. **Growth:** có biên an toàn khi dữ liệu vượt dự kiến?
11. **Monitoring:** có theo dõi occupancy hoặc ước lượng số phần tử?
12. **Deletion:** có cần xóa riêng phần tử hay chỉ thêm/kiểm tra?
13. **Scalability:** có cần scalable filter khi capacity chưa biết?
14. **Workload:** số truy vấn vắng mặt và chi phí false positive là bao nhiêu?
15. **Validation:** đã đo FPR thực nghiệm trên dữ liệu đại diện?
16. **Persistence:** metadata m, k, hash version và seed có được lưu cùng filter?

## 29. Tổng kết

**Thiết kế Bloom filter là bài toán cân bằng giữa số phần tử phân biệt dự kiến, ngân sách bit, số lần băm và tỷ lệ dương tính giả.** Với `n` phần tử, `m` bit và `k` hash, FPR xấp xỉ:

\[
\boxed{p\approx(1-e^{-kn/m})^k.}
\]

Khi `m,n` đã biết, số hash gần tối ưu là `k=(m/n)\ln2`. Khi biết `n` và FPR mục tiêu `p`, số bit gần tối ưu là:

\[
\boxed{m=-\frac{n\ln p}{(\ln2)^2}.}
\]

Hãy làm tròn `m` lên, chọn `k` nguyên gần tối ưu và tính lại FPR theo cấu hình thực tế. Dung lượng `n` phải phản ánh số khóa phân biệt ở đỉnh; nếu vượt capacity, tỷ lệ bit bật và FPR tăng. Double hashing giúp tạo nhiều vị trí từ hai hash nền, còn occupancy giúp ước lượng mức sử dụng để cảnh báo.

Bloom filter chuẩn rất phù hợp khi cần kiểm tra membership tiết kiệm bộ nhớ và chấp nhận false positive, nhưng không hỗ trợ xóa an toàn. Khi cần xóa, cân nhắc counting Bloom filter; khi dung lượng tăng khó dự báo, cân nhắc scalable Bloom filter. **Chọn tham số từ workload và ngân sách thực tế, sau đó đo FPR để xác nhận mô hình.**
