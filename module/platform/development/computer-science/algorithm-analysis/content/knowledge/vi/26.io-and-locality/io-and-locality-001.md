# Truyền dữ liệu vào–ra (I/O) giữa các tầng bộ nhớ

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Mô tả các tầng bộ nhớ từ thanh ghi, cache, RAM đến lưu trữ ngoài và mạng.
- Giải thích vì sao CPU không truy cập mọi tầng với cùng độ trễ và băng thông.
- Phân biệt độ trễ, thông lượng, dung lượng và kích thước block truyền.
- Mô hình hóa chi phí I/O bằng số lần truyền block và tổng số byte.
- Dùng mô hình bộ nhớ ngoài với \(M\) phần tử RAM và block \(B\) phần tử để phân tích thuật toán.
- Giải thích tính cục bộ theo thời gian và không gian.
- Nhận diện khác biệt giữa truy cập tuần tự, truy cập ngẫu nhiên và truy cập có stride.
- Áp dụng buffering, batching, prefetching và bố trí dữ liệu để giảm I/O.
- Phân tích ví dụ quét mảng, nhân ma trận theo block, external merge sort và B-tree.
- Đo riêng thời gian CPU, số cache miss, page fault, số lần đọc/ghi và dung lượng dữ liệu truyền.

## 1. Vì sao phải phân tích I/O?

Một thuật toán có thể thực hiện ít phép tính nhưng vẫn chạy chậm nếu liên tục chờ dữ liệu. CPU chỉ xử lý được dữ liệu đã nằm trong thanh ghi hoặc đã được đưa đến các tầng bộ nhớ gần nó. Khi dữ liệu cần thiết ở RAM, SSD, đĩa cứng hoặc máy chủ từ xa, hệ thống phải truyền dữ liệu qua các tầng trung gian.

Ví dụ, hai chương trình đều cộng một tỷ số nguyên:

- Chương trình thứ nhất đọc tuần tự một mảng liên tục.
- Chương trình thứ hai đi theo các con trỏ rải rác khắp vùng nhớ.

Số phép cộng có thể gần như nhau, nhưng chương trình thứ hai thường gây nhiều cache miss và chờ bộ nhớ hơn.

Vì vậy, phân tích thuật toán trên dữ liệu lớn cần xem xét ít nhất hai nhóm chi phí:

1. **Chi phí tính toán:** số phép toán mà CPU thực hiện.
2. **Chi phí truyền dữ liệu (I/O):** số lần và lượng dữ liệu phải chuyển giữa các tầng lưu trữ.

Với dữ liệu lớn hơn RAM, số lần đọc và ghi block có thể chi phối thời gian chạy. Đây là lý do các thuật toán sắp xếp ngoài, chỉ mục cơ sở dữ liệu và xử lý luồng dữ liệu được thiết kế quanh chi phí I/O.

## 2. Phân cấp bộ nhớ

Máy tính thường có nhiều tầng bộ nhớ với dung lượng, độ trễ và băng thông khác nhau.

Một mô hình khái quát:

~~~text
        CPU
         |
   Thanh ghi (registers)
         |
      L1 cache
         |
      L2 cache
         |
      L3 cache
         |
   RAM (main memory)
         |
   SSD / HDD / storage
         |
      Mạng / hệ thống từ xa
~~~

Đặc điểm tổng quát:

- Tầng càng gần CPU thường có độ trễ thấp hơn và băng thông cao hơn.
- Tầng càng xa thường có dung lượng lớn hơn nhưng truy cập chậm hơn.
- Dữ liệu được chuyển theo đơn vị như cache line, trang bộ nhớ, block đĩa hoặc gói mạng.
- Phần mềm và phần cứng cố gắng giữ dữ liệu thường dùng ở tầng gần CPU.

Đây là mô hình khái niệm. Một hệ thống cụ thể có thể có thêm nhiều tầng cache, bộ nhớ không đồng nhất, bộ nhớ GPU hoặc các tầng lưu trữ phân tán.

## 3. Độ trễ, băng thông và dung lượng

Ba đại lượng cần phân biệt:

- **Độ trễ (latency):** thời gian từ lúc yêu cầu dữ liệu đến khi dữ liệu bắt đầu sẵn sàng.
- **Băng thông (bandwidth):** lượng dữ liệu có thể truyền trong một đơn vị thời gian.
- **Dung lượng (capacity):** lượng dữ liệu một tầng có thể lưu giữ.

Một thiết bị có thể có băng thông lớn nhưng vẫn có độ trễ cho một yêu cầu đơn lẻ tương đối cao. Khi truyền một khối dữ liệu lớn, băng thông trở nên quan trọng; khi thực hiện nhiều yêu cầu nhỏ nối tiếp, độ trễ có thể chi phối.

Gọi:

- \(V\) là tổng số byte cần truyền.
- \(\beta\) là băng thông hiệu dụng, tính bằng byte/giây.
- \(L\) là độ trễ khởi động của một yêu cầu I/O.

Một mô hình đơn giản cho một luồng truyền lớn là:

\[
T\approx L+\frac{V}{\beta}.
\]

Nếu có \(Q\) yêu cầu nhỏ phải thực hiện tuần tự và mỗi yêu cầu chịu độ trễ riêng, mô hình gần đúng có thể là:

\[
T\approx QL+\frac{V}{\beta}.
\]

Đây là các mô hình ước lượng, không phải công thức chính xác cho mọi thiết bị. Cache, hàng đợi, DMA, gom yêu cầu, đọc trước và xử lý song song có thể làm thay đổi thời gian quan sát được.

## 4. Đơn vị truyền dữ liệu: cache line, page và block

Các tầng bộ nhớ không nhất thiết truyền từng byte theo yêu cầu của chương trình. Chúng thường chuyển một đơn vị dữ liệu có kích thước cố định hoặc gần cố định.

Ví dụ:

- Cache thường nạp dữ liệu theo cache line.
- Hệ điều hành quản lý bộ nhớ ảo theo page.
- SSD và HDD xử lý dữ liệu theo sector, page nội bộ hoặc block.
- Hệ thống lưu trữ và mạng có đơn vị truyền riêng.

Các đơn vị này không nhất thiết có cùng kích thước hoặc cùng ranh giới. Một lần đọc page có thể kéo theo nhiều cache line; một block của mô hình thuật toán là đơn vị trừu tượng được chọn để phân tích, không mặc định đồng nhất với sector vật lý hay cache line.

Giả sử một block chứa \(B\) phần tử. Nếu cần đọc \(N\) phần tử liên tiếp, số block tối thiểu xấp xỉ:

\[
Q=\left\lceil\frac NB\right\rceil.
\]

Nếu thuật toán chỉ đọc một phần tử trong mỗi block khác nhau, nó có thể cần gần \(N\) lần truyền, dù tổng số byte hữu ích chỉ là \(N\) lần kích thước một phần tử.

Điều này giải thích vì sao truy cập tuần tự thường hiệu quả hơn truy cập ngẫu nhiên.

## 5. Mô hình bộ nhớ ngoài

Mô hình bộ nhớ ngoài (external-memory model), còn gọi là I/O model, được dùng để phân tích thuật toán xử lý dữ liệu lớn hơn bộ nhớ trong.

Mô hình có hai tham số:

- \(M\): dung lượng bộ nhớ trong, đo bằng số phần tử hoặc đơn vị dữ liệu có thể giữ cùng lúc.
- \(B\): số phần tử được truyền trong một block giữa bộ nhớ trong và bộ nhớ ngoài.

Các giả định cơ bản:

1. RAM chứa tối đa \(M\) phần tử.
2. Một lần I/O đọc hoặc ghi một block gồm \(B\) phần tử.
3. Phép tính trên dữ liệu đã nằm trong RAM được tính riêng hoặc xem là miễn phí trong mô hình I/O cơ bản.
4. Mục tiêu là giảm số lần truyền block.

Thông thường giả sử \(M\geq B\); các thuật toán trộn nhiều luồng cần dành chỗ cho ít nhất một buffer đầu vào và một buffer đầu ra, nên thường dùng điều kiện mạnh hơn như \(M\geq2B\).

Ký hiệu:

\[
Q(N;M,B)
\]

là số lần I/O cần thiết để xử lý đầu vào có \(N\) phần tử.

Mô hình này không nói CPU thật sự miễn phí. Nó cô lập chi phí truyền dữ liệu để làm rõ nút thắt khi dữ liệu lớn hơn RAM.

## 6. Quét tuần tự có chi phí \(\Theta(N/B)\)

Giả sử cần đọc toàn bộ \(N\) phần tử được lưu liên tiếp. Mỗi lần truyền mang về \(B\) phần tử, nên số lần đọc block là:

\[
Q_{\text{scan}}(N)=
\left\lceil\frac NB\right\rceil.
\]

Do đó:

\[
\boxed{
Q_{\text{scan}}(N)=\Theta(N/B)
}
\]

khi \(N\) đủ lớn so với \(B\).

Đây là cận tối ưu nếu thuật toán phải kiểm tra mọi phần tử: chỉ riêng việc đưa toàn bộ dữ liệu vào bộ nhớ đã cần ít nhất \(\Omega(N/B)\) lần đọc block.

Pseudocode quét tuần tự:

~~~text
sumArray(A):
    total = 0

    for i from 0 to length(A) - 1:
        total = total + A[i]

    return total
~~~

Nếu mảng được lưu liên tục và truy cập theo thứ tự, phần cứng có thể tận dụng cache line và cơ chế đọc trước. Chi phí I/O gần với số block cần thiết, không phải một yêu cầu riêng cho từng phần tử.

## 7. Truy cập ngẫu nhiên có thể tốn gần \(\Theta(N)\) I/O

Giả sử mỗi lần truy cập một phần tử nằm trong một block khác nhau, và block đó chưa có trong cache hoặc RAM.

Khi ấy, \(N\) lần truy cập có thể gây gần \(N\) lần đọc block:

\[
Q_{\text{random}}(N)=\Theta(N).
\]

So với quét tuần tự:

\[
\frac{Q_{\text{random}}}{Q_{\text{scan}}}
\approx B.
\]

Nếu một block chứa nhiều phần tử, sự khác biệt có thể rất lớn.

Ví dụ, thuật toán duyệt danh sách liên kết mà mỗi nút nằm ở một vùng nhớ khác nhau có thể tạo nhiều lần nạp cache line. Một mảng liên tục thường tận dụng được nhiều phần tử trên mỗi lần nạp.

Không phải mọi truy cập ngẫu nhiên đều gây một I/O mới: cache hit, locality, bộ đệm và kích thước working set có thể giảm số lần truyền. Cận \(\Theta(N)\) mô tả trường hợp các truy cập thực sự nằm trên các block khác nhau và không được tái sử dụng.

## 8. Tính cục bộ theo thời gian và không gian

Hai nguyên lý cục bộ giúp hệ thống dự đoán dữ liệu sắp được dùng.

### 8.1. Cục bộ theo thời gian

Nếu một dữ liệu vừa được truy cập, khả năng nó được truy cập lại trong tương lai gần thường cao.

Ví dụ:

- Một biến đếm được cập nhật trong mỗi vòng lặp.
- Một nút gốc của cây tìm kiếm được đọc trong nhiều truy vấn.
- Một bảng tra cứu nhỏ được dùng lặp đi lặp lại.

Giữ dữ liệu đó trong cache có thể tránh nạp lại từ tầng chậm hơn.

### 8.2. Cục bộ theo không gian

Nếu một địa chỉ vừa được truy cập, các địa chỉ lân cận thường cũng sắp được truy cập.

Ví dụ:

- Duyệt các phần tử liên tiếp trong mảng.
- Đọc từng bản ghi trong một trang.
- Xử lý các ô gần nhau trong một khối ma trận.

Cache line hoặc page nạp cả vùng lân cận để tận dụng nguyên lý này.

Một thuật toán có locality tốt thường giảm cache miss và page fault, dù số phép toán vẫn giữ nguyên.

## 9. Working set và cache miss

Working set là tập dữ liệu mà một đoạn thực thi đang cần sử dụng thường xuyên.

Nếu working set vừa trong cache hoặc RAM:

- Dữ liệu có thể được tái sử dụng mà không cần đọc lại từ tầng xa.
- Cache miss và page fault có thể thấp.
- Thời gian chạy thường ổn định hơn.

Nếu working set lớn hơn dung lượng tầng nhớ:

- Dữ liệu cũ có thể bị đẩy ra trước khi được dùng lại.
- Thuật toán có thể liên tục nạp và loại bỏ block.
- Hiện tượng thrashing có thể xuất hiện khi truy cập vượt quá khả năng giữ dữ liệu.

Vì vậy, số byte của toàn bộ dữ liệu chưa đủ để dự đoán hiệu năng. Cần xem tập dữ liệu được truy cập đồng thời và thứ tự truy cập.

## 10. Ví dụ: mảng liên tục và danh sách liên kết

Giả sử cần duyệt \(N\) số nguyên.

**Mảng liên tục**

- Các phần tử nằm cạnh nhau.
- Một cache line có thể chứa nhiều phần tử.
- CPU có thể đọc trước các line tiếp theo.
- Truy cập theo chỉ số có chi phí tính địa chỉ đơn giản.

**Danh sách liên kết**

- Mỗi nút chứa dữ liệu và con trỏ tới nút tiếp theo.
- Các nút có thể nằm ở những vị trí xa nhau.
- Địa chỉ nút kế tiếp chỉ biết sau khi đọc nút hiện tại.
- Khó gom nhiều yêu cầu đọc độc lập và khó tận dụng đọc trước.

Cả hai cấu trúc đều có thể duyệt \(N\) nút với \(O(N)\) phép toán. Nhưng số cache line hoặc page được nạp có thể khác đáng kể.

Đây là ví dụ điển hình cho thấy độ phức tạp RAM và chi phí I/O mô tả hai khía cạnh khác nhau.

## 11. Buffering và batching

Buffering gom nhiều thao tác nhỏ thành một thao tác lớn hơn.

Thay vì ghi từng bản ghi một cách riêng lẻ, chương trình có thể:

1. Tích lũy bản ghi vào buffer trong RAM.
2. Khi buffer đầy hoặc đến thời điểm flush, ghi cả block.
3. Tiếp tục dùng buffer cho dữ liệu tiếp theo.

Nếu mỗi bản ghi nhỏ hơn nhiều so với block truyền, buffering giảm số lần gọi I/O và tận dụng băng thông tốt hơn.

Batching áp dụng cùng ý tưởng cho nhiều yêu cầu: gom chúng thành một nhóm để giảm chi phí khởi động, chuyển ngữ cảnh và quản lý yêu cầu.

Cần phân biệt:

- **Buffer:** vùng nhớ tạm giữ dữ liệu trước hoặc sau I/O.
- **Batch:** nhóm nhiều thao tác được gửi hoặc xử lý cùng lúc.
- **Flush:** đẩy dữ liệu đang đệm xuống tầng tiếp theo.
- **Durability:** bảo đảm dữ liệu đã được ghi bền vững theo hợp đồng của hệ thống lưu trữ.

Ghi dữ liệu vào buffer của tiến trình chưa chắc đồng nghĩa dữ liệu đã nằm bền vững trên thiết bị.

## 12. Prefetching và đọc trước

Prefetching chủ động nạp dữ liệu trước khi chương trình cần đến.

Nếu chương trình đọc tuần tự, hệ thống có thể dự đoán block kế tiếp và bắt đầu truyền trong khi CPU xử lý block hiện tại.

Ví dụ:

~~~text
for each block in input:
    process(block)
    request_prefetch(next_block)
~~~

Mục tiêu là chồng lấp thời gian truyền dữ liệu với thời gian tính toán.

Prefetching hữu ích khi:

- Mẫu truy cập có thể dự đoán.
- Dữ liệu kế tiếp chưa nằm trong cache.
- Có đủ công việc để thực hiện trong lúc chờ.
- Nạp trước không đẩy dữ liệu quan trọng khác ra khỏi cache.

Prefetch sai có thể lãng phí băng thông và dung lượng cache. Với truy cập ngẫu nhiên khó dự đoán, hiệu quả có thể thấp.

## 13. Căn chỉnh và kích thước block

Một truy cập có thể cắt qua ranh giới block. Khi đó, dữ liệu cần đọc có thể nằm trong hai block thay vì một.

Giả sử mỗi phần tử chiếm \(s\) byte, một block chứa \(B\) byte. Nếu dữ liệu bắt đầu tại vị trí không căn chỉnh và trải qua ranh giới, số block cần đọc có thể tăng thêm một.

Căn chỉnh dữ liệu theo cache line hoặc page có thể:

- Giảm số block phải chạm tới.
- Tránh một số lần đọc bổ sung.
- Hỗ trợ vectorization và truy cập tuần tự.

Tuy nhiên, padding để căn chỉnh cũng tiêu tốn bộ nhớ. Thiết kế cần cân bằng giữa số lần truyền và dung lượng.

## 14. Bố trí dữ liệu: Array of Structures và Structure of Arrays

Giả sử mỗi bản ghi có ba trường: tọa độ \(x,y,z\).

**Array of Structures (AoS)** lưu theo từng bản ghi:

~~~text
[x1, y1, z1] [x2, y2, z2] [x3, y3, z3] ...
~~~

**Structure of Arrays (SoA)** lưu theo từng trường:

~~~text
x: [x1, x2, x3, ...]
y: [y1, y2, y3, ...]
z: [z1, z2, z3, ...]
~~~

Nếu thuật toán luôn xử lý cả ba trường của mỗi bản ghi, AoS có thể phù hợp vì dữ liệu cần thiết nằm gần nhau.

Nếu thuật toán chỉ xử lý trường \(x\) của hàng triệu bản ghi, SoA có thể giảm lượng dữ liệu phải nạp vì không cần đọc \(y,z\).

Không có bố trí tối ưu cho mọi truy vấn. Cần chọn dựa trên mẫu truy cập thường xuyên và chi phí truyền thực tế.

## 15. Ví dụ: nhân ma trận theo block

Nhân hai ma trận vuông \(n\times n\) có số phép nhân cộng cơ bản:

\[
\Theta(n^3).
\]

Nếu lưu ma trận theo hàng, thuật toán truy cập tuần tự một hàng nhưng có thể truy cập ma trận còn lại theo cột. Truy cập theo cột có thể gây nhiều cache miss nếu bố trí dữ liệu không phù hợp.

Một cách cải thiện là chia ma trận thành các tile (block) có kích thước \(t\times t\).

~~~text
for each tile C[i, j]:
    load tile C[i, j]

    for each compatible tile A[i, k]:
        for each compatible tile B[k, j]:
            multiply and accumulate

    write tile C[i, j]
~~~

Ta chọn \(t\) sao cho ba tile \(A,B,C\) cùng làm việc có thể nằm trong cache:

\[
3t^2s\leq M_c,
\]

trong đó:

- \(s\) là số byte của một phần tử.
- \(M_c\) là dung lượng cache dành cho working set, tính bằng byte.

Suy ra kích thước tile có thể chọn gần:

\[
t=O\left(\sqrt{M_c/s}\right).
\]

Khi các tile được tái sử dụng nhiều lần trước khi bị đẩy ra, dữ liệu truyền từ RAM vào cache giảm đáng kể so với cách truy cập thiếu locality.

Trong mô hình I/O lý tưởng với \(M\) phần tử lưu được trong bộ nhớ và block \(B\) phần tử, nhân ma trận cổ điển theo block có cận I/O dạng:

\[
O\left(\frac{n^3}{B\sqrt M}+\frac{n^2}{B}\right),
\]

dưới các giả định chuẩn của mô hình I/O, đặc biệt \(M=\Omega(B^2)\), các ma trận được lưu theo block phù hợp và working set của các tile được giữ trong bộ nhớ. Công thức này mô tả chi phí truyền block; số phép toán số học vẫn là \(\Theta(n^3)\).

## 16. External merge sort

Khi dữ liệu cần sắp xếp lớn hơn RAM, không thể nạp toàn bộ mảng vào bộ nhớ trong.

External merge sort giải quyết bằng nhiều lượt:

1. Đọc một đoạn vừa RAM.
2. Sắp xếp đoạn đó trong RAM.
3. Ghi đoạn đã sắp xếp thành một run trên lưu trữ ngoài.
4. Lặp lại cho đến khi hết dữ liệu.
5. Trộn nhiều run đã sắp xếp thành các run lớn hơn.
6. Tiếp tục trộn cho đến khi còn một run.

Nếu RAM chứa \(M\) phần tử, block có \(B\) phần tử và \(M\) đủ lớn để giữ các buffer đầu vào cùng buffer đầu ra (thường giả sử \(M\geq2B\)), một lượt tạo run ban đầu xử lý các đoạn kích thước \(M\). Số run ban đầu xấp xỉ:

\[
R=\left\lceil\frac NM\right\rceil.
\]

Khi trộn, có thể giữ một buffer đầu vào cho mỗi run và một buffer đầu ra. Số run có thể trộn đồng thời thường ở bậc:

\[
\Theta(M/B),
\]

sau khi dành chỗ cho các buffer và cấu trúc điều khiển.

Số lượt trộn xấp xỉ:

\[
\left\lceil\log_{M/B}(N/B)\right\rceil.
\]

Mỗi lượt đọc và ghi toàn bộ dữ liệu, nên cận I/O comparison sort ngoài bộ nhớ có dạng:

\[
\boxed{
\Theta\left(
\frac NB
\left(1+\log_{M/B}\frac NB\right)
\right)
}
\]

trong mô hình external-memory chuẩn và khi \(N\) lớn hơn RAM.

So với việc đọc/ghi từng phần tử riêng lẻ, thuật toán tận dụng mỗi lần truyền để xử lý cả block.

## 17. B-tree và truy cập theo chỉ mục

B-tree là cấu trúc cây tìm kiếm nhiều nhánh, được thiết kế để mỗi nút có thể chiếm một block hoặc một page.

Nếu mỗi nút có thể chứa \(\Theta(B)\) khóa và con trỏ, hệ số phân nhánh lớn giúp cây có chiều cao nhỏ.

Với \(N\) khóa, chiều cao thường ở bậc:

\[
\Theta(\log_B N).
\]

Một thao tác tìm kiếm đi qua một số nút theo đường từ gốc đến lá. Nếu mỗi nút nằm trong một block riêng, số I/O cho tìm kiếm là:

\[
O(\log_B N).
\]

B-tree phù hợp với cơ sở dữ liệu và hệ thống tệp vì một lần đọc page mang về nhiều khóa có thể dùng để định hướng truy vấn.

Nếu dùng cây nhị phân thông thường trên dữ liệu lưu ngoài, một đường tìm kiếm có thể cần \(O(\log_2 N)\) lần đọc block. B-tree giảm số tầng phải truy cập bằng cách tăng số nhánh trong mỗi nút.

## 18. Page fault và bộ nhớ ảo

Hệ điều hành ánh xạ không gian địa chỉ ảo của tiến trình sang các trang bộ nhớ vật lý.

Khi tiến trình truy cập một trang chưa có trong RAM, có thể xảy ra page fault. Hệ điều hành xử lý sự kiện này; nếu trang nằm trong vùng lưu trữ hoán đổi hoặc file được ánh xạ, việc nạp trang có thể cần I/O chậm.

Cần phân biệt:

- Page fault không phải lúc nào cũng là lỗi chương trình.
- Một page fault có thể được xử lý nhanh nếu trang đã có trong RAM nhưng chưa được ánh xạ vào bảng trang.
- Page fault cần đọc dữ liệu từ thiết bị lưu trữ có thể rất tốn thời gian.
- Truy cập vượt working set có thể tạo nhiều page fault liên tiếp.

Một chương trình quét dữ liệu theo thứ tự thường tạo mẫu page access dễ dự đoán. Một chương trình nhảy ngẫu nhiên qua hàng triệu trang có thể gây áp lực lớn lên bộ nhớ ảo.

## 19. Đọc/ghi đồng bộ và bất đồng bộ

Trong I/O đồng bộ, luồng thực thi thường chờ thao tác hoàn thành trước khi tiếp tục dùng kết quả.

Trong I/O bất đồng bộ, chương trình gửi yêu cầu rồi tiếp tục làm công việc khác. Khi dữ liệu sẵn sàng, chương trình nhận thông báo hoặc kiểm tra trạng thái hoàn thành.

Bất đồng bộ hữu ích khi có thể chồng lấp:

- CPU xử lý block đã đọc.
- Thiết bị đọc block kế tiếp.
- Một yêu cầu ghi đang chờ trong khi chương trình chuẩn bị buffer khác.

Tuy nhiên, bất đồng bộ không tự làm giảm tổng số byte phải truyền. Nó chủ yếu cải thiện mức độ chồng lấp và sử dụng thiết bị.

Để có hiệu quả, chương trình cần đủ công việc độc lập, quản lý buffer đúng cách và tránh gửi quá nhiều yêu cầu khiến bộ nhớ hoặc hàng đợi bị quá tải.

## 20. I/O song song và giới hạn thông lượng

Một hệ thống có thể có nhiều thiết bị, nhiều kênh hoặc nhiều yêu cầu I/O đang hoạt động đồng thời.

Nếu các yêu cầu độc lập, thực hiện song song có thể giảm thời gian chờ tổng thể. Tuy nhiên, tốc độ không tăng vô hạn vì còn các giới hạn:

- Băng thông của bus hoặc liên kết.
- Số hàng đợi và khả năng xử lý của thiết bị.
- Băng thông RAM.
- Khả năng của CPU trong việc xử lý dữ liệu.
- Tranh chấp lock và chi phí điều phối.
- Tính phụ thuộc giữa các yêu cầu.

Nếu mọi yêu cầu đều phụ thuộc vào kết quả của yêu cầu trước, tăng số luồng không nhất thiết cải thiện thông lượng.

Cần phân biệt số I/O tổng cộng với thời gian hoàn thành khi I/O chạy song song. Tổng lượng công việc có thể không đổi dù thời gian tường giảm.

## 21. Cận dưới I/O

Nếu thuật toán phải đọc mọi phần tử trong một tập dữ liệu gồm \(N\) phần tử, và mỗi lần I/O chỉ chuyển được \(B\) phần tử, thì số lần đọc tối thiểu là:

\[
\Omega(N/B).
\]

Đây là cận dưới do lượng thông tin đầu vào phải được đưa vào bộ nhớ.

Nếu thuật toán phải xuất \(N\) phần tử, số lần ghi cũng ít nhất:

\[
\Omega(N/B).
\]

Một thuật toán quét tuần tự có cận \(\Theta(N/B)\), nên đạt tối ưu I/O cho tác vụ chỉ cần đọc hoặc ghi toàn bộ dữ liệu một lần.

Đối với bài toán phức tạp hơn như sắp xếp, nối bảng hoặc nhân ma trận, cận dưới I/O phụ thuộc cấu trúc bài toán và mô hình bộ nhớ. Không thể dùng cận quét tuần tự cho mọi thuật toán.

## 22. Phân biệt số I/O và số byte

Số lần I/O và tổng số byte truyền là hai đại lượng liên quan nhưng không đồng nhất.

Ví dụ:

- Một yêu cầu đọc 1 MB.
- Một nghìn yêu cầu, mỗi yêu cầu đọc 1 KB.

Tổng dữ liệu đều là 1 MB, nhưng trường hợp thứ hai có thể chịu nhiều lần khởi động yêu cầu hơn.

Ta nên ghi nhận:

\[
Q=\text{số lần truyền block hoặc số yêu cầu I/O}
\]

và:

\[
V=\text{tổng số byte truyền}.
\]

Nếu mỗi lần truyền đúng \(B\) byte và không có phần thừa, \(V\) xấp xỉ \(QB\). Nhưng trong thực tế, căn chỉnh, block cuối không đầy, đọc trước và ghi bù có thể làm tổng byte vật lý khác số byte hữu ích của ứng dụng.

## 23. Đo lường chi phí I/O

Khi đo thuật toán, không nên chỉ ghi thời gian chạy tổng. Nên thu thập thêm:

- Tổng byte đọc và ghi.
- Số yêu cầu đọc/ghi.
- Số cache miss hoặc cache-line miss nếu công cụ hỗ trợ.
- Số page fault.
- Thời gian chờ I/O.
- Throughput theo MB/s hoặc GB/s.
- Độ trễ trung bình và phân vị cao như p95, p99.
- Tỷ lệ cache hit.
- Số lần đọc lại cùng một block.
- Bộ nhớ đỉnh và kích thước working set.

Cần tách thời gian CPU khỏi thời gian chờ thiết bị nếu môi trường đo cho phép.

Để thí nghiệm có ý nghĩa:

1. Dùng cùng dữ liệu và cùng điều kiện hệ thống khi so sánh.
2. Xác định dữ liệu đã nằm trong cache hay chưa.
3. Phân biệt cold-cache và warm-cache.
4. Lặp lại nhiều lần và báo cáo phân bố, không chỉ một lần chạy.
5. Giữ nguyên kích thước block và cấu hình bộ đệm.
6. Ghi rõ thiết bị lưu trữ, hệ điều hành và định dạng dữ liệu.
7. Đo cả số byte hữu ích lẫn lượng dữ liệu vật lý được truyền nếu có thể.

Một phép đo trên dữ liệu đã nằm trong page cache có thể không phản ánh chi phí đọc từ SSD hoặc HDD.

## 24. Quy trình thiết kế thuật toán có locality tốt

Khi một thuật toán bị giới hạn bởi I/O, có thể làm theo quy trình:

1. Xác định dữ liệu nằm ở tầng nào và tầng nào là nút thắt.
2. Ước lượng kích thước block \(B\), dung lượng bộ nhớ \(M\) và tổng dữ liệu \(N\).
3. Xác định mẫu truy cập: tuần tự, theo stride hay ngẫu nhiên.
4. Kiểm tra working set có vừa cache hoặc RAM không.
5. Tìm các lần đọc lặp lại cùng dữ liệu.
6. Sắp xếp lại thứ tự xử lý để tăng locality theo thời gian và không gian.
7. Cân nhắc lưu dữ liệu liên tục hoặc đổi AoS/SoA.
8. Gom các lần đọc/ghi nhỏ bằng buffering và batching.
9. Dùng prefetch khi mẫu truy cập dự đoán được.
10. Chia bài toán thành block hoặc tile vừa bộ nhớ.
11. Với dữ liệu lớn hơn RAM, cân nhắc external-memory algorithm.
12. Đo số lần I/O, số byte, cache miss và page fault.
13. Kiểm tra việc tối ưu I/O có làm tăng bộ nhớ hoặc thay đổi tính đúng đắn không.

Không phải lúc nào cũng cần thay thuật toán. Đôi khi chỉ đổi cách bố trí dữ liệu hoặc thứ tự vòng lặp đã giảm đáng kể lượng dữ liệu phải truyền.

## 25. Những lỗi thường gặp

- **Chỉ đếm phép toán CPU.** Thuật toán có ít phép tính vẫn có thể chậm vì chờ I/O.
- **Đồng nhất latency với bandwidth.** Một yêu cầu nhỏ nhạy với độ trễ; một luồng lớn thường nhạy với băng thông.
- **Giả định mỗi phần tử là một lần I/O.** Một block có thể mang nhiều phần tử.
- **Giả định truy cập tuần tự và ngẫu nhiên có cùng chi phí.** Chúng có thể tạo số block transfer rất khác nhau.
- **Bỏ qua cache và page cache.** Dữ liệu đã nằm trong tầng gần có thể không cần đọc từ thiết bị.
- **Cho rằng buffering làm giảm số byte hữu ích.** Buffering chủ yếu gom yêu cầu và cải thiện hiệu suất truyền.
- **Coi prefetching luôn có lợi.** Nạp sai dữ liệu có thể lãng phí băng thông và đẩy dữ liệu hữu ích ra khỏi cache.
- **Chỉ báo cáo tổng thời gian.** Cần đo cả byte, số yêu cầu, cache miss và thời gian chờ.
- **Nhầm số I/O với số byte.** Một yêu cầu lớn và nhiều yêu cầu nhỏ có chi phí khác nhau.
- **Dùng mô hình RAM để kết luận hiệu năng dữ liệu ngoài bộ nhớ.** Cần mô hình I/O khi dữ liệu vượt dung lượng RAM.
- **Coi I/O song song luôn tăng tốc tuyến tính.** Băng thông, thiết bị và phụ thuộc dữ liệu giới hạn mức song song.
- **Bỏ qua chi phí ghi bền vững.** Ghi vào buffer chưa chắc đã hoàn tất ghi xuống thiết bị.

## 26. Tự kiểm tra

### Câu 1

Nếu mỗi block chứa \(B\) phần tử, đọc tuần tự \(N\) phần tử cần bao nhiêu lần I/O?

**Đáp án:**

\[
\left\lceil\frac NB\right\rceil
\]

và có bậc \(\Theta(N/B)\).

### Câu 2

Vì sao truy cập ngẫu nhiên có thể tốn gần \(N\) lần I/O trong khi quét tuần tự chỉ cần khoảng \(N/B\)?

**Đáp án:** Quét tuần tự tận dụng mỗi block cho nhiều phần tử lân cận. Truy cập ngẫu nhiên có thể chạm một block mới ở mỗi lần truy cập, nên không tận dụng được dữ liệu lân cận.

### Câu 3

Hai loại locality cơ bản là gì?

**Đáp án:** Cục bộ theo thời gian là khả năng dữ liệu vừa dùng sẽ được dùng lại sớm; cục bộ theo không gian là khả năng dữ liệu ở địa chỉ gần vùng vừa truy cập sẽ sớm được dùng.

### Câu 4

Trong external-memory model, \(M\) và \(B\) biểu thị điều gì?

**Đáp án:** \(M\) là dung lượng bộ nhớ trong tính theo phần tử; \(B\) là số phần tử truyền trong một block giữa bộ nhớ trong và bộ nhớ ngoài.

### Câu 5

Vì sao external merge sort trộn nhiều run cùng lúc?

**Đáp án:** Mỗi lần đọc một block từ mỗi run và ghi một block đầu ra giúp tận dụng RAM để xử lý nhiều phần tử cho mỗi lần I/O, giảm số lượt đọc/ghi toàn bộ dữ liệu.

### Câu 6

Buffering và asynchronous I/O khác nhau như thế nào?

**Đáp án:** Buffering gom dữ liệu hoặc thao tác nhỏ thành khối lớn; asynchronous I/O cho phép chương trình tiếp tục làm việc trong khi yêu cầu I/O đang chờ. Hai kỹ thuật có thể kết hợp nhưng giải quyết hai khía cạnh khác nhau.

## Kết luận

Chi phí I/O phát sinh khi dữ liệu di chuyển giữa các tầng bộ nhớ có độ trễ, băng thông và dung lượng khác nhau. Trong mô hình bộ nhớ ngoài, nếu mỗi block chứa \(B\) phần tử thì quét tuần tự \(N\) phần tử cần \(\Theta(N/B)\) lần truyền, trong khi truy cập ngẫu nhiên có thể cần gần \(\Theta(N)\). Tính cục bộ theo thời gian và không gian, bố trí dữ liệu liên tục, buffering, batching, prefetching và xử lý theo block giúp tận dụng dữ liệu đã nạp. Các thuật toán như nhân ma trận theo tile, external merge sort và B-tree được thiết kế để giảm số lần truyền block. Khi đánh giá hiệu năng, cần đo cả số phép tính, số lần I/O, tổng byte, độ trễ, băng thông, cache miss và page fault; chỉ nhìn vào số phép toán CPU sẽ bỏ sót một phần quan trọng của chi phí thuật toán.
