# Các tham số N, M, B trong mô hình bộ nhớ ngoài

Khi dữ liệu lớn hơn bộ nhớ chính, thời gian chạy không còn phụ thuộc chủ yếu vào số phép toán CPU. Một thuật toán có thể thực hiện ít phép tính nhưng chậm vì liên tục đọc các vị trí rời rạc trên đĩa hoặc phải truyền dữ liệu qua nhiều tầng bộ nhớ. Để phân tích tình huống này, mô hình bộ nhớ ngoài dùng ba tham số: `N` là số phần tử dữ liệu, `M` là dung lượng bộ nhớ trong và `B` là số phần tử trong một khối truyền.

Mô hình tính chi phí bằng số lần truyền khối dữ liệu giữa bộ nhớ ngoài và bộ nhớ trong, thường gọi là **I/O complexity**. Một lượt quét tuần tự `N` phần tử chỉ cần `Θ(1+N/B)` lần I/O vì mỗi lần truyền mang về cả một khối. Ngược lại, truy cập ngẫu nhiên có thể cần một I/O cho mỗi phần tử. Vì vậy, hai thuật toán có cùng số phép toán trong RAM model vẫn có thể khác nhau rất lớn về I/O.

Bài học này định nghĩa `N`, `M`, `B`, phân tích quét tuần tự, tìm kiếm, sắp xếp ngoài, cây B, và tính cục bộ bộ nhớ. Các ví dụ cho thấy cách tổ chức dữ liệu theo khối có thể giảm số lần truyền mà không nhất thiết giảm số phép toán CPU.

## 1. Vì sao cần mô hình bộ nhớ ngoài?

RAM model thường xem truy cập một ô nhớ và thực hiện một phép toán cơ bản có chi phí hằng số. Mô hình này phù hợp khi dữ liệu nằm trong bộ nhớ chính và chi phí truy cập tương đối đồng đều.

Trong hệ thống thực tế, dữ liệu có thể nằm ở:

- RAM chính.
- Cache CPU nhiều cấp.
- SSD hoặc ổ đĩa cứng.
- Bộ lưu trữ từ xa hoặc dịch vụ dữ liệu qua mạng.

Chi phí truy cập giữa các tầng có thể chênh lệch nhiều bậc. Đọc tuần tự một khối thường hiệu quả hơn thực hiện nhiều lần đọc rời rạc, vì một lần I/O có thể truyền hàng trăm hoặc hàng nghìn phần tử.

Mô hình bộ nhớ ngoài tách riêng chi phí truyền dữ liệu khỏi chi phí tính toán. Nó giúp trả lời câu hỏi: thuật toán phải di chuyển bao nhiêu dữ liệu giữa nơi lưu trữ lớn và bộ nhớ làm việc có giới hạn?

## 2. Ba tham số N, M và B

Mô hình cơ bản dùng:

- `N`: tổng số phần tử của dữ liệu cần xử lý.
- `M`: số phần tử có thể chứa đồng thời trong bộ nhớ trong.
- `B`: số phần tử được truyền trong một khối I/O.

Thông thường giả sử:

\[
N\ge M\ge B\ge1.
\]

Một lần I/O chuyển một khối gồm tối đa `B` phần tử giữa bộ nhớ ngoài và bộ nhớ trong. Do đó, bộ nhớ trong chứa được khoảng:

\[
\frac MB
\]

khối dữ liệu cùng lúc.

Nếu kích thước mỗi phần tử là `w` byte, có thể đo `N`, `M`, `B` theo số phần tử với cùng kích thước `w`; hoặc đo theo byte, miễn là dùng nhất quán. Nếu bản ghi có kích thước biến đổi, cần xác định đơn vị dữ liệu và cách đóng gói khối trước khi áp dụng công thức.

## 3. I/O là gì trong mô hình?

Một thao tác I/O cơ bản chuyển một khối dữ liệu giữa bộ nhớ ngoài và bộ nhớ trong. Khi thuật toán cần một phần tử chưa có trong RAM, hệ thống phải nạp khối chứa phần tử đó. Khi ghi dữ liệu đã thay đổi ra bộ nhớ ngoài, hệ thống có thể ghi cả khối.

Chi phí thường được ký hiệu `Q(N;M,B)` hoặc chỉ `Q` khi các tham số đã rõ. Nó đếm số lần truyền khối, không đếm số phép cộng, so sánh hay phép gán CPU.

Một phân tích đầy đủ có thể báo cáo hai đại lượng:

\[
T_{CPU}(N)\quad\text{và}\quad Q(N;M,B).
\]

Tùy môi trường, một thuật toán có thể bị giới hạn bởi CPU hoặc bởi I/O. Nếu dữ liệu nằm trên SSD và thuật toán đọc tuần tự, thông lượng truyền dữ liệu có thể chi phối; nếu dữ liệu nằm trong cache, chi phí truy cập cache và tính cục bộ có thể quan trọng hơn.

## 4. Quét tuần tự: cận Θ(1+N/B)

Giả sử dữ liệu gồm `N` phần tử liên tiếp trên bộ nhớ ngoài và thuật toán đọc chúng theo thứ tự. Mỗi I/O mang về `B` phần tử, nên số khối cần đọc là:

\[
\left\lceil\frac NB\right\rceil.
\]

Vì vậy, số I/O là:

\[
\boxed{Q_{scan}(N;B)=\Theta\left(1+\frac NB\right).}
\]

Số `1` xử lý trường hợp dữ liệu nhỏ hơn một khối và cách viết tiệm cận gọn hơn khi `N` lớn. Nếu cần đọc và ghi lại toàn bộ dữ liệu, số I/O vẫn cùng bậc `Θ(1+N/B)`, chỉ khác hằng số.

### Ví dụ

Giả sử:

\[
N=10^9\text{ phần tử},\qquad B=10^4\text{ phần tử/khối}.
\]

Một lượt quét cần khoảng:

\[
\frac{10^9}{10^4}=10^5\text{ I/O}.
\]

Nếu đọc từng phần tử bằng một truy cập riêng lẻ, số lần truy cập có thể lên đến `10^9`. Tận dụng khối giảm số lần truyền theo hệ số gần `B` trong mô hình lý tưởng.

## 5. Truy cập ngẫu nhiên và truy cập tuần tự

Hai thuật toán cùng đọc `N` phần tử nhưng cách truy cập khác nhau có thể có số I/O khác nhau.

**Tuần tự:** phần tử kế tiếp thường nằm trong khối đã nạp hoặc khối kế tiếp. Chi phí đọc toàn bộ dữ liệu là `Θ(1+N/B)`.

**Ngẫu nhiên:** mỗi lần truy cập có thể rơi vào một khối khác nhau. Nếu mỗi truy cập gây nạp một khối mới và không có tái sử dụng trong cache, `N` lần truy cập có thể cần `Θ(N)` I/O.

| Cách truy cập | Số phần tử xử lý | I/O điển hình |
| --- | ---: | ---: |
| Quét tuần tự | `N` | `Θ(1+N/B)` |
| Truy cập ngẫu nhiên, mỗi lần vào khối khác | `N` | `Θ(N)` |
| Đọc lại dữ liệu đã nằm trong RAM | `N` | Có thể `0` I/O bổ sung |

Đây là lý do tính cục bộ không gian (spatial locality) và tính cục bộ thời gian (temporal locality) có ảnh hưởng lớn đến hiệu năng.

## 6. Mối quan hệ giữa M và B

Tỷ số `M/B` cho biết bộ nhớ trong có thể giữ đồng thời bao nhiêu khối. Đại lượng này quyết định khả năng đệm nhiều luồng dữ liệu cùng lúc.

Ví dụ, khi trộn nhiều dãy đã sắp xếp, ta cần một bộ đệm đầu vào cho mỗi dãy và một bộ đệm đầu ra. Nếu có `k` dãy, bộ nhớ cần khoảng `(k+1)B` phần tử. Vì tổng dung lượng là `M`, ta có thể chọn:

\[
k=\Theta(M/B)
\]

ở mức hằng số phù hợp để vẫn còn chỗ cho dữ liệu điều khiển và các vùng làm việc.

Khi `M/B` tăng, một lượt trộn có thể xử lý nhiều dãy hơn, làm giảm số lượt quét qua toàn bộ dữ liệu. Đây là cơ chế chính giúp external merge sort giảm số I/O.

## 7. Sắp xếp ngoài: vì sao phải chia thành các run?

Giả sử `N>M`, nên toàn bộ dữ liệu không thể nằm trong RAM cùng lúc. External merge sort xử lý theo hai giai đoạn.

### Tạo run ban đầu

1. Đọc tối đa `M` phần tử vào bộ nhớ.
2. Sắp xếp đoạn đó bằng thuật toán trong RAM.
3. Ghi đoạn đã sắp xếp ra bộ nhớ ngoài thành một run.
4. Lặp lại cho đến hết dữ liệu.

Số run ban đầu xấp xỉ:

\[
R_0=\left\lceil\frac NM\right\rceil.
\]

Đọc toàn bộ dữ liệu và ghi các run cần khoảng:

\[
2\left\lceil\frac NB\right\rceil
\]

I/O, bỏ qua các hạng làm tròn và chi phí metadata.

### Trộn nhiều run

Với bộ nhớ `M` và khối `B`, ta có thể trộn `k=Θ(M/B)` run trong một lượt bằng cách giữ một khối đệm cho mỗi run và một khối đầu ra. Sau một lượt trộn, số run giảm xấp xỉ theo hệ số `k`.

Số lượt trộn cần thiết có thể viết:

\[
\max\left\{1,\left\lceil\log_{M/B}\frac NM\right\rceil\right\}
\]

khi `N` lớn hơn `M` và fan-in lớn hơn `1`. Khi phân tích tiệm cận, số lượt này được chặn bởi `O(1+log_{M/B}(N/M))`.

Mỗi lượt đọc và ghi toàn bộ dữ liệu, tốn `Θ(N/B)` I/O. Tổng chi phí:

\[
Q_{sort}(N;M,B)
=\Theta\left(\frac NB\left(1+
\log_{M/B}\frac NM\right)\right).
\]

Với cách viết gọn thường dùng cho `N` lớn:

\[
\boxed{Q_{sort}(N;M,B)
=\Theta\left(\frac NB\log_{M/B}\frac NB\right).}
\]

Các công thức giả sử `M` đủ chứa ít nhất một vài bộ đệm khối, thường nêu `M≥2B`; chi tiết hằng số phụ thuộc cách tổ chức merge và quy ước bộ nhớ.

## 8. Vì sao log có cơ số M/B?

Trong RAM, merge sort chia bài toán thành hai nửa, nên số tầng đệ quy liên quan đến `log₂ N`. Trong external merge sort, một lượt có thể trộn nhiều run cùng lúc.

Nếu mỗi lượt giảm số run đi hệ số khoảng `M/B`, số lượt cần thiết là logarit theo cơ số đó:

\[
\log_{M/B}(R_0).
\]

Khi `M/B` lớn, mỗi lượt trộn được nhiều run và số lượt giảm. Khi `M/B` gần `2`, số lượt tăng gần logarit cơ số `2`.

Ví dụ, nếu có `R₀=1024` run:

- Fan-in `2` cần khoảng `10` lượt.
- Fan-in `16` cần khoảng `3` lượt.
- Fan-in `32` cần khoảng `2` lượt.

Đây là lợi ích của việc dùng bộ nhớ trong làm bộ đệm cho nhiều luồng dữ liệu.

## 9. Cận dưới I/O cho sắp xếp bằng so sánh

Trong mô hình bộ nhớ ngoài cho sắp xếp bằng so sánh, khi `N>M` và `M≥2B`, cận dưới worst-case tiêu biểu là:

\[
\boxed{\Omega\left(\frac NB\log_{M/B}\frac NB\right)}
\]

I/O, theo các giả định chuẩn của mô hình external-memory comparison sorting.

Ý tưởng là một lần I/O chỉ đưa vào bộ nhớ một khối `B` phần tử, trong khi bộ nhớ trong chỉ giữ được `M` phần tử. Thuật toán phải tổ chức đủ nhiều lần trao đổi để phân biệt các thứ tự có thể có của `N` khóa. Khả năng xử lý nhiều run trong một lượt được phản ánh qua hệ số fan-in `M/B`.

External merge sort đạt cùng bậc I/O, nên là tối ưu tiệm cận trong mô hình so sánh:

\[
Q_{sort}(N;M,B)
=\Theta\left(\frac NB\log_{M/B}\frac NB\right).
\]

Kết luận này là về số lần truyền khối. Nó không nói thời gian CPU của mọi bước sắp xếp là bằng nhau, cũng không tự động áp dụng cho thuật toán khai thác miền khóa nhỏ như counting sort.

## 10. Tìm kiếm trên bộ nhớ ngoài

Giả sử có `N` khóa đã sắp xếp trên đĩa.

### Binary search trên mảng lưu tuần tự

Binary search giảm khoảng tìm kiếm một nửa sau mỗi phép so sánh, nên cần `O(log N)` phép so sánh trong RAM model. Nhưng mỗi bước nhảy đến một vị trí khác xa có thể cần nạp một khối mới. Do đó, số I/O có thể là:

\[
Q_{binary}=O(\log N).
\]

Mỗi I/O chỉ dùng một phần nhỏ của khối được nạp nếu thuật toán tiếp tục nhảy xa.

### B-tree

B-tree tổ chức khóa thành các nút có kích thước gần một khối. Mỗi nút chứa nhiều khóa và con trỏ, nên một lần đọc nút mang về đủ thông tin để chọn một trong nhiều nhánh.

Nếu mỗi nút có fan-out `Θ(B)` (giả sử khóa và con trỏ có kích thước hằng số theo đơn vị phần tử), chiều cao cây là:

\[
\Theta(\log_B N).
\]

Mỗi mức cần khoảng một I/O để đọc nút tiếp theo, nên tìm kiếm có chi phí:

\[
\boxed{Q_{B-tree}=O(\log_B N).}
\]

B-tree giảm số lần I/O bằng cách tận dụng mỗi khối để phân biệt nhiều khoảng khóa cùng lúc. Đây là lý do cấu trúc này phù hợp với chỉ mục cơ sở dữ liệu và hệ thống lưu trữ ngoài.

## 11. Ví dụ so sánh binary search và B-tree

Giả sử `N=10^9` khóa và một khối chứa `B=10^3` khóa.

Binary search cần khoảng:

\[
\log_2(10^9)\approx30
\]

lần truy cập mức phần tử; trong trường hợp mỗi bước gây I/O, có thể cần xấp xỉ `30` I/O.

B-tree với fan-out gần `1000` có chiều cao lý tưởng khoảng:

\[
\log_{1000}(10^9)=3.
\]

Vì vậy, một tìm kiếm có thể chỉ cần vài I/O mức nút. Số thực tế phụ thuộc kích thước khóa, con trỏ, mức lấp đầy nút, bộ đệm cache và cấu trúc cây.

## 12. Tính cục bộ không gian và thời gian

Hai khái niệm giúp giải thích vì sao truy cập theo khối hiệu quả:

- **Tính cục bộ không gian:** nếu một phần tử được truy cập, các phần tử gần nó có khả năng được truy cập sớm. Đọc cả khối giúp tận dụng điều này.
- **Tính cục bộ thời gian:** nếu một phần tử vừa được truy cập, nó có khả năng được truy cập lại trong thời gian gần. Giữ khối trong cache tránh phải nạp lại.

Quét mảng theo thứ tự thường có tính cục bộ không gian tốt. Duyệt danh sách liên kết có thể có tính cục bộ kém nếu các nút nằm rải rác trên heap. Một bảng băm có thể cần ít phép tính nhưng gây truy cập ngẫu nhiên nhiều khối nếu dữ liệu vượt RAM.

Tính cục bộ là đặc tính của mẫu truy cập, không chỉ của cấu trúc dữ liệu. Cùng một mảng, quét theo hàng và quét theo cột có thể tạo số cache miss hoặc I/O khác nhau.

## 13. Ví dụ ma trận: duyệt theo hàng và theo cột

Giả sử ma trận `N×N` được lưu theo thứ tự hàng (row-major), và mỗi khối chứa `B` phần tử liên tiếp.

**Duyệt theo hàng:** các phần tử liên tiếp trong bộ nhớ được truy cập liên tiếp. Một lượt qua ma trận cần:

\[
\Theta\left(1+\frac{N^2}{B}\right)
\]

I/O trong mô hình quét tuần tự.

**Duyệt theo cột:** hai phần tử liên tiếp theo cột cách nhau `N` phần tử trong bộ nhớ. Nếu `N` lớn hơn nhiều `B` và bộ nhớ không giữ được khoảng một khối cho mỗi hàng (`M/B<N`), các khối có thể bị đẩy ra trước khi cột kế tiếp dùng lại chúng; số I/O có thể tiến gần `Θ(N²)`.

Khác biệt này không xuất phát từ số phần tử được xử lý: cả hai đều thăm `N²` phần tử. Nó xuất phát từ số khối phải nạp.

## 14. Blocked transpose: gom công việc theo tile

Để chuyển vị ma trận lưu theo hàng, cách đơn giản có thể đọc theo hàng nhưng ghi theo cột ở ma trận đích. Việc ghi rải rác khiến các khối đích bị nạp và đẩy ra liên tục.

Blocked transpose chia ma trận thành các tile `b×b`:

1. Chọn tile đủ nhỏ để vùng tile nguồn và tile đích cùng nằm trong RAM.
2. Đọc tile nguồn theo các khối liên tiếp.
3. Chuyển vị tile trong RAM.
4. Ghi tile đích theo các khối liên tiếp.
5. Lặp lại cho các tile khác.

Với ma trận vuông, giả sử điều kiện tall-cache `M=Ω(B²)` và đủ RAM cho một tile nguồn cùng tile đích, có thể chọn kích thước tile sao cho:

\[
2b^2\le M,
\]

do đó `b=Θ(√M)` ở mức tiệm cận.

Thuật toán đọc và ghi mỗi phần tử số lần hằng số, nên số I/O là:

\[
\boxed{Q_{transpose}=\Theta\left(1+\frac{N^2}{B}\right).}
\]

Đây là cận cùng bậc với lượng dữ liệu phải đọc và ghi. Tile giúp tổ chức truy cập cục bộ để tránh chi phí ngẫu nhiên của cách làm từng phần tử.

## 15. Blocking trong phép nhân ma trận

Với ma trận vuông `N×N`, phép nhân cổ điển thực hiện `Θ(N³)` phép toán. Nếu đọc và ghi từng phần tử theo cách không có blocking, dữ liệu có thể được nạp lại nhiều lần.

Blocking chia ma trận thành các khối con. Mỗi lượt làm việc với các tile của `A`, `B` và `C` sao cho working set phù hợp bộ nhớ trong.

Trong mô hình I/O chuẩn, với điều kiện tall-cache `M=Ω(B²)` và thuật toán nhân ma trận cổ điển được tổ chức theo block, số I/O có cận điển hình:

\[
Q_{matmul}
=O\left(\frac{N^3}{B\sqrt M}+\frac{N^2}{B}\right).
\]

Hạng `N²/B` biểu diễn việc đọc đầu vào và ghi đầu ra ít nhất theo kích thước ma trận. Hạng `N³/(B√M)` phản ánh lượng dữ liệu phải truyền khi tính `N³` phép nhân-cộng với working set giới hạn bởi `M`.

Kết quả này minh họa cách `M` và `B` cùng quyết định hiệu quả. Chỉ đếm `N³` phép toán CPU sẽ không cho thấy lợi ích của việc chọn tile phù hợp.

## 16. Bộ nhớ đệm và mô hình cache

Trong external-memory model, thuật toán hoặc người thiết kế thường biết `M` và `B` để chọn kích thước khối. Trong cache-oblivious model, thuật toán không hard-code các tham số đó; nó được thiết kế để có tính cục bộ tốt trên nhiều kích thước cache và block.

Một thuật toán cache-oblivious có thể dùng chia để trị để tạo các bài toán con ngày càng nhỏ. Khi một bài toán con vừa cache, các thao tác tiếp theo tận dụng dữ liệu đã nạp. Phân tích thường đánh giá số cache miss theo `M` và `B`, dù mã nguồn không nhận hai tham số này.

Không phải mọi thuật toán chia để trị đều cache-oblivious tối ưu. Cần chứng minh mẫu truy cập và cận số lần truyền khối cho thuật toán cụ thể.

## 17. Nhiều tầng bộ nhớ: mỗi tầng có M và B riêng

Máy tính có nhiều tầng cache. Mỗi tầng có dung lượng và kích thước khối khác nhau. Có thể mô hình hóa từng tầng bằng một cặp:

\[
(M_1,B_1),\ (M_2,B_2),\ldots
\]

Một thuật toán có thể tận dụng cache L1 tốt nhưng vẫn gây nhiều lần truy cập RAM; một thuật toán khác có thể giảm truy cập RAM nhưng làm tăng thao tác trong cache nhỏ.

Khi phân tích nhiều tầng, cần xác định cấp nào đang được xem là bộ nhớ trong và cấp nào là bộ nhớ ngoài. Không cộng các số I/O của các tầng khác nhau nếu chưa xác định mô hình và đơn vị chi phí.

## 18. Khi N không lớn hơn M

Nếu:

\[
N\le M,
\]

toàn bộ dữ liệu có thể nằm trong bộ nhớ trong. Khi đó, một thuật toán có thể đọc dữ liệu vào RAM một lần, thực hiện các bước tiếp theo mà không phát sinh thêm I/O cho dữ liệu đó.

Nếu thuật toán cần đọc toàn bộ đầu vào và dữ liệu ban đầu nằm ngoài, việc nạp dữ liệu cần `Θ(1+N/B)` I/O. Sau khi nạp xong, chi phí tính toán có thể được phân tích bằng RAM model.

Nếu `N>M`, thuật toán phải quản lý dữ liệu theo từng phần hoặc dùng cấu trúc ngoài như B-tree, run đã sắp xếp và buffer. Ranh giới `N/M` là một tham số quan trọng khi chọn thuật toán.

## 19. Bảng tổng hợp các cận I/O

Giả sử dữ liệu có `N` phần tử, bộ nhớ trong chứa `M` phần tử và một khối có `B` phần tử:

| Công việc | I/O điển hình | Điều kiện/ghi chú |
| --- | --- | --- |
| Quét tuần tự | `Θ(1+N/B)` | Đọc các khối liên tiếp |
| Đọc và ghi toàn bộ dữ liệu | `Θ(1+N/B)` | Hằng số tăng do có cả đọc và ghi |
| Binary search trên file | `O(log N)` | Mỗi bước có thể nạp một khối khác |
| Tìm kiếm bằng B-tree | `O(log_B N)` | Nút có fan-out `Θ(B)` |
| External comparison sort | `Θ((N/B) log_{M/B}(N/B))` | Với `N>M`, `M≥2B` và giả định mô hình chuẩn |
| Blocked transpose ma trận vuông | `Θ(1+N²/B)` | Giả sử `M=Ω(B²)` và tile nguồn/đích vừa RAM |
| Blocked matrix multiplication | `O(N³/(B√M)+N²/B)` | Giả sử `M=Ω(B²)`; thuật toán nhân cổ điển được blocking |

Các công thức đo số lần truyền khối, không phải tổng thời gian CPU. Khi dữ liệu nhỏ hơn RAM, hoặc khi truy cập được cache tốt, số I/O thực tế có thể thấp hơn cận tổng quát cho trường hợp ngoài bộ nhớ.

## 20. Quy trình phân tích thuật toán I/O

Khi đánh giá một thuật toán trên dữ liệu lớn, hãy thực hiện:

1. Xác định tổng số phần tử `N` và kích thước bản ghi.
2. Xác định dung lượng bộ nhớ làm việc `M` theo cùng đơn vị.
3. Xác định kích thước khối truyền `B`.
4. Kiểm tra `N≤M` hay `N>M`.
5. Mô tả mẫu truy cập: tuần tự, theo khối, ngẫu nhiên hay lặp lại.
6. Đếm số khối phải đọc và ghi, không chỉ số phần tử được truy cập.
7. Kiểm tra có thể giữ nhiều khối trong RAM để buffer hoặc merge không.
8. Nếu sắp xếp, tính số run ban đầu và fan-in `Θ(M/B)`.
9. Nếu tìm kiếm, xem cấu trúc chỉ mục có tăng fan-out theo `B` không.
10. Nếu xử lý ma trận, xem blocking có giúp working set vừa `M` không.
11. Báo cáo riêng số phép toán CPU và số I/O.
12. Kiểm tra tính cục bộ trên các tầng cache thực tế.

```mermaid
flowchart TD
    A[Xác định N, M, B] --> B{N <= M?}
    B -->|Có| C[Nạp dữ liệu và xử lý trong RAM]
    B -->|Không| D[Chọn mẫu truy cập theo khối]
    D --> E{Công việc chính là gì?}
    E -->|Quét| F[Sequential scan: Theta(N/B)]
    E -->|Sắp xếp| G[External merge sort: fan-in M/B]
    E -->|Tìm kiếm| H[B-tree: log_B N]
    E -->|Ma trận| I[Blocking và tile vừa M]
    C --> J[Đếm CPU và I/O riêng]
    F --> J
    G --> J
    H --> J
    I --> J
```

## 21. Những lỗi thường gặp

- **Đếm một phần tử là một I/O:** một I/O truyền cả khối `B` phần tử.
- **Bỏ qua kích thước khối:** quét `N` phần tử tuần tự thường tốn `Θ(N/B)`, không phải `Θ(N)` I/O.
- **Coi truy cập ngẫu nhiên như tuần tự:** mỗi truy cập có thể nạp một khối khác nhau.
- **Nhầm M với N:** `M` là dung lượng làm việc trong RAM; `N` là tổng dữ liệu.
- **Quên fan-in của merge:** số run trộn được mỗi lượt phụ thuộc `M/B`.
- **Dùng công thức sắp xếp ngoài khi dữ liệu vừa RAM:** cần xét riêng miền `N≤M`.
- **So sánh số phép toán CPU với số I/O như cùng đơn vị:** đây là hai đại lượng chi phí khác nhau.
- **Bỏ qua buffer và metadata:** bộ nhớ thực tế phải dành chỗ cho nhiều luồng và vùng làm việc.
- **Cho rằng B-tree chỉ giảm số phép so sánh:** lợi ích chính là mỗi lần I/O đọc được nhiều khóa và chọn nhánh rộng.
- **Duyệt ma trận theo thứ tự không phù hợp:** cùng số phần tử nhưng số khối nạp có thể khác nhiều.
- **Coi cache-oblivious là tự động tối ưu:** vẫn cần chứng minh cận cache miss.
- **Trộn số I/O giữa các tầng bộ nhớ:** phải nêu rõ tầng nào được mô hình hóa và đơn vị nào đang đếm.

## 22. Danh sách kiểm tra

Trước khi kết luận về I/O, hãy tự hỏi:

- `N`, `M`, `B` đang được đo bằng phần tử hay byte?
- Mỗi lần I/O chuyển bao nhiêu phần tử?
- Dữ liệu có vừa bộ nhớ trong không?
- Thuật toán truy cập tuần tự hay ngẫu nhiên?
- Có tận dụng được các phần tử khác trong cùng khối không?
- Bộ nhớ có đủ chỗ cho buffer của các luồng dữ liệu không?
- Với merge, fan-in có được tính từ `M/B` không?
- Với tìm kiếm, một nút chỉ mục chứa được bao nhiêu khóa?
- Với ma trận, kích thước tile có vừa working set không?
- Đã báo cáo riêng CPU time và I/O complexity chưa?
- Kết luận có đúng với tầng bộ nhớ và mô hình đang xét không?

Trong mô hình bộ nhớ ngoài, `N` mô tả lượng dữ liệu, `M` mô tả khả năng giữ dữ liệu trong bộ nhớ trong và `B` mô tả lượng dữ liệu truyền mỗi lần. Quét tuần tự tận dụng khối để đạt `Θ(1+N/B)` I/O; external merge sort dùng `M/B` bộ đệm để trộn nhiều run; B-tree tăng fan-out để giảm số lần truy cập đĩa; blocking giúp ma trận có tính cục bộ tốt hơn. Phân tích đúng phải đếm số khối di chuyển và nêu rõ các giả định về dung lượng, kích thước khối cùng mẫu truy cập.
