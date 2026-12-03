# Quét tuần tự và truy cập ngẫu nhiên nhìn từ số lần truyền khối

Trong mô hình RAM, đọc một phần tử theo chỉ số thường được tính là \(O(1)\), dù phần tử nằm cạnh phần tử vừa đọc hay ở một vùng rất xa. Khi dữ liệu được truyền giữa RAM và bộ nhớ ngoài theo từng khối, hai kiểu truy cập này có chi phí rất khác nhau.

Nếu một tệp chứa \(N\) phần tử liên tiếp và mỗi khối chứa \(B\) phần tử, quét tuần tự chỉ cần khoảng \(N/B\) lần truyền khối. Ngược lại, \(q\) lần truy cập ngẫu nhiên vào các khối khác nhau có thể cần gần \(q\) lần truyền. Một lần đọc khối tuần tự có thể mang về nhiều phần tử hữu ích; một lần đọc ngẫu nhiên đôi khi chỉ phục vụ một phần tử.

Bài học này so sánh hai mẫu truy cập bằng số lần truyền khối, phân tích ảnh hưởng của cache và việc tái sử dụng block, xây dựng ví dụ tính số block kỳ vọng, và chỉ ra khi nào nên quét toàn bộ dữ liệu hoặc dùng chỉ mục để truy cập chọn lọc.

## 1. Đơn vị chi phí là lần truyền khối

Trong mô hình I/O ngoài bộ nhớ, dữ liệu di chuyển giữa bộ nhớ trong và bộ nhớ ngoài theo khối. Ta dùng các tham số:

- \(N\): số phần tử của tập dữ liệu.
- \(B\): số phần tử trong một khối truyền.
- \(M\): số phần tử có thể giữ trong bộ nhớ trong.
- \(C=\lfloor M/B\rfloor\): số khối có thể giữ đồng thời trong bộ nhớ trong, theo đơn vị khối.

Một lần I/O đọc hoặc ghi một khối được tính là một lần truyền. Thuật toán có thể xử lý các phần tử đã nằm trong RAM mà không phát sinh thêm I/O, cho đến khi cần nạp khối khác hoặc đẩy dữ liệu ra ngoài.

Cần xác định ranh giới đang đo. Với đĩa và RAM, một block có thể là page của hệ thống tệp hoặc block I/O. Với cache CPU và RAM, đơn vị thường là cache line. Công thức vẫn có cùng ý tưởng, nhưng kích thước khối và chi phí mỗi lần truyền khác nhau.

## 2. Quét tuần tự một tập dữ liệu

Giả sử \(N\) phần tử được lưu liên tiếp. Thuật toán bắt đầu ở phần tử đầu tiên và đọc lần lượt từng phần tử cho đến hết.

Mỗi lần truyền mang về tối đa \(B\) phần tử liên tiếp. Số khối cần đọc là:

\[
Q_{\mathrm{scan}}(N)=\left\lceil\frac NB\right\rceil
\]

Với \(N>0\), số lần I/O có bậc:

\[
\boxed{Q_{\mathrm{scan}}(N)=\Theta\left(1+\frac NB\right)}
\]

Nếu cần ghi kết quả tuần tự có kích thước \(R\) phần tử, chi phí ghi bổ sung là khoảng \(\lceil R/B\rceil\) lần I/O. Vì vậy, một pipeline đọc và ghi đều tuần tự thường có chi phí:

\[
Q=\Theta\left(1+\frac NB+ \frac RB\right)
\]

Quét tuần tự tận dụng được mọi phần tử trong block đã nạp. Nó cũng phù hợp với read-ahead và buffering: hệ thống có thể đọc trước block kế tiếp trong khi chương trình xử lý block hiện tại.

## 3. Truy cập ngẫu nhiên một phần tử

Giả sử thuật toán cần đọc một phần tử ở vị trí được chọn tùy ý. Nếu block chứa phần tử đó chưa nằm trong bộ nhớ trong, phải truyền block tương ứng vào RAM.

Một truy cập ngẫu nhiên lạnh (cold access) có thể gây một lần I/O. Nếu \(q\) truy cập nhắm đến \(q\) block khác nhau và không block nào còn trong cache, số lần truyền là:

\[
Q_{\mathrm{random}}(q)=q
\]

Trong trường hợp \(q\) truy cập đều rơi vào cùng một block đã được nạp và block đó còn trong cache, chỉ lần đầu cần I/O. Vì thế, số truy cập phần tử không tự quyết định số lần truyền; điều quan trọng là số block khác nhau được chạm tới và số lần block bị đẩy khỏi cache rồi phải nạp lại.

Trong phân tích worst-case đơn giản, nếu mỗi lần truy cập có thể nhắm đến block chưa có trong RAM, ta có cận trên \(O(q)\) lần I/O.

## 4. So sánh quét tuần tự và truy cập ngẫu nhiên

Giả sử cần đọc \(q\) phần tử từ tập dữ liệu gồm \(N\) phần tử, với mỗi block chứa \(B\) phần tử.

| Mẫu truy cập | Điều kiện đơn giản | Số lần truyền khối |
|---|---|---:|
| Quét toàn bộ tuần tự | Đọc đủ \(N\) phần tử liên tiếp | \(\lceil N/B\rceil\) |
| Đọc \(q\) phần tử ở các block khác nhau | Mỗi truy cập là một block lạnh | \(q\) |
| Đọc \(q\) phần tử cùng một block | Block được giữ trong cache sau lần đầu | \(1\) |
| Đọc \(q\) phần tử ngẫu nhiên có lặp | Phụ thuộc block trùng nhau và khả năng giữ cache | Từ số block phân biệt đến gần \(q\) |

Quét tuần tự có thể đọc nhiều dữ liệu hơn về mặt logic nhưng cần ít lần truyền hơn nếu các truy cập ngẫu nhiên phân tán trên nhiều block.

Đây là điểm cốt lõi: một thuật toán đọc ít phần tử chưa chắc thực hiện ít I/O hơn thuật toán quét toàn bộ.

## 5. Ví dụ định lượng: một triệu truy vấn ngẫu nhiên

Giả sử tập dữ liệu có \(N=10^9\) bản ghi và mỗi block chứa \(B=10^4\) bản ghi. Tổng số block của dữ liệu là:

\[
D=\frac NB=10^5
\]

Một lượt quét tuần tự cần:

\[
Q_{\mathrm{scan}}=10^5
\]

lần truyền khối.

Nếu chương trình thực hiện \(q=10^6\) truy cập ngẫu nhiên và mỗi truy cập gây một block miss, nó có thể cần đến:

\[
Q_{\mathrm{random}}=10^6
\]

lần truyền, tức gấp 10 lần số lần truyền của một lượt quét.

Tuy nhiên, kết quả này giả định các truy cập liên tục gây miss. Nếu nhiều truy vấn cùng chạm một block và block được giữ trong cache, số lần truyền thực tế có thể thấp hơn đáng kể. Do đó, khi báo cáo cần nêu rõ có tính cache hit và tái sử dụng block hay không.

## 6. Số block phân biệt khi chọn địa chỉ ngẫu nhiên

Giả sử dữ liệu được chia thành \(D=\lceil N/B\rceil\) block. Mỗi truy vấn chọn độc lập và đều một block trong \(D\) block, có hoàn lại.

Một block cố định không được chọn trong một truy vấn với xác suất \(1-1/D\). Sau \(q\) truy vấn độc lập, xác suất block đó chưa từng được chọn là:

\[
\left(1-\frac1D\right)^q
\]

Do đó, xác suất block đó được chọn ít nhất một lần là:

\[
1-\left(1-\frac1D\right)^q
\]

Dùng biến chỉ thị cho từng block và cộng kỳ vọng, số block phân biệt kỳ vọng là:

\[
\boxed{
\mathbb E[U]
=D\left(1-\left(1-\frac1D\right)^q\right)
}
\]

Công thức này đo số block khác nhau được chạm tới, không tự động là số lần I/O trong mọi hệ thống cache. Nếu cache đủ giữ tất cả block đã chạm tới trong giai đoạn đo, mỗi block phân biệt chỉ cần đọc một lần. Nếu cache nhỏ và block bị đẩy ra trước khi được truy cập lại, một block có thể gây nhiều lần đọc.

Khi \(q\ll D\), số block phân biệt kỳ vọng gần \(q\). Khi \(q\) lớn hơn nhiều so với \(D\), số block phân biệt tiến gần \(D\), dù tổng số yêu cầu vẫn tiếp tục tăng.

## 7. Cache và số lần đọc lại block

Cache giữ các block đã được nạp để những lần truy cập sau có thể dùng lại. Hiệu quả phụ thuộc:

- Dung lượng cache \(C\) tính theo block.
- Số block trong working set.
- Phân bố xác suất truy cập từng block.
- Thứ tự truy cập.
- Chính sách thay thế như LRU hoặc FIFO.
- Block có được sử dụng lại trước khi bị thay thế hay không.

Nếu working set chỉ gồm \(D\) block và \(D\leq C\), sau khi nạp đủ block, các lần truy cập tiếp theo có thể được phục vụ từ cache nếu không có dữ liệu khác đẩy chúng ra.

Nếu truy cập độc lập, đều trên \(D\) block và cache LRU giữ \(C<D\) block, trong trạng thái ổn định xác suất một truy cập kế tiếp là cache hit xấp xỉ \(C/D\). Tỷ lệ miss tương ứng xấp xỉ:

\[
1-\frac CD
\]

Với \(q\) truy cập trong vùng ổn định, số miss kỳ vọng có thể ước lượng gần:

\[
q\left(1-\frac CD\right)
\]

Đây là mô hình cho luồng truy cập đều, độc lập và cache LRU; không nên áp dụng nguyên xi cho phân bố lệch, cache nhiều cấp hoặc workload có giai đoạn.

## 8. Locality làm giảm chi phí truy cập

Hai loại locality giải thích vì sao một block có thể phục vụ nhiều thao tác.

**Spatial locality**: sau khi truy cập một địa chỉ, chương trình có xu hướng truy cập các địa chỉ gần nó. Quét mảng tuần tự có spatial locality cao vì nhiều phần tử liền kề nằm trong cùng block.

**Temporal locality**: chương trình có xu hướng truy cập lại dữ liệu vừa dùng. Một vòng lặp xử lý nhiều lần cùng một bảng tra nhỏ có thể giữ bảng đó trong cache.

Truy cập ngẫu nhiên thường có spatial locality thấp. Nhưng nó vẫn có thể có temporal locality nếu tập block nóng nhỏ hoặc một số block được truy cập lặp nhiều lần.

Vì vậy, “ngẫu nhiên” không đồng nghĩa “không có cache hit”. Cần quan sát phân bố block và khoảng cách giữa các lần tái sử dụng.

## 9. Độ trễ và băng thông là hai yếu tố khác nhau

Số lần truyền khối là một thước đo quan trọng, nhưng thời gian chạy còn phụ thuộc độ trễ và băng thông.

- **Độ trễ (latency):** thời gian từ khi phát sinh yêu cầu đến khi dữ liệu sẵn sàng.
- **Băng thông (bandwidth):** lượng byte có thể truyền trong một đơn vị thời gian.
- **IOPS:** số thao tác I/O có thể hoàn thành trong một giây, thường quan trọng với truy cập ngẫu nhiên nhỏ.

Một mô hình gần đúng cho các yêu cầu được xử lý tuần tự là:

\[
T\approx QL+\frac{V}{\beta}
\]

Trong đó \(Q\) là số lần truyền, \(L\) là độ trễ trung bình mỗi lần, \(V\) là tổng byte truyền và \(\beta\) là băng thông hiệu dụng. Đây là mô hình đơn giản; nó không mô tả đầy đủ việc đọc trước, hàng đợi I/O, truyền song song hoặc chồng lấp tính toán với I/O.

Quét tuần tự thường tạo ít yêu cầu lớn, dễ tận dụng băng thông và read-ahead. Truy cập ngẫu nhiên thường tạo nhiều yêu cầu nhỏ, nhạy với độ trễ và giới hạn IOPS. SSD giảm đáng kể hình phạt tìm vị trí so với HDD, nhưng truy cập ngẫu nhiên vẫn có thể kém hiệu quả hơn đọc tuần tự.

## 10. Vì sao một lượt quét đôi khi nhanh hơn nhiều lần đọc chọn lọc?

Giả sử cần lấy một số bản ghi từ bảng lớn. Nếu dùng chỉ mục, mỗi truy vấn có thể cần đi qua các trang của cây chỉ mục rồi đọc trang chứa bản ghi. Với truy vấn phân tán, các trang dữ liệu có thể nằm ở nhiều vị trí.

Nếu cần rất nhiều bản ghi, tổng số page được đọc qua chỉ mục có thể gần bằng hoặc vượt số page của toàn bảng. Khi đó, đọc tuần tự toàn bảng có thể rẻ hơn vì:

- Số lần truyền khối có thể dự đoán được.
- Read-ahead có thể hoạt động tốt.
- Mỗi block mang về nhiều bản ghi hữu ích.
- Tránh nhiều lần truy cập ngẫu nhiên vào các page khác nhau.

Vì vậy, database optimizer thường so sánh chi phí index lookup với full table scan dựa trên selectivity, kích thước bảng, số page và khả năng cache.

## 11. Mô hình gần đúng cho truy vấn qua chỉ mục

Giả sử bảng có \(N\) bản ghi, mỗi page chứa \(B\) bản ghi, và chỉ mục B-tree có chiều cao khoảng \(\log_B N\).

Một truy vấn điểm lạnh có thể cần đọc các page trên đường từ gốc đến lá, rồi đọc page dữ liệu. Cận thô:

\[
Q_{\mathrm{point}}\approx O(\log_B N+1)
\]

Nếu có \(q\) truy vấn độc lập vào các vị trí phân tán và không tái sử dụng page, một ước lượng thô là:

\[
Q_{\mathrm{index}}\approx O(q(\log_B N+1))
\]

Trong thực tế, các page ở tầng trên của B-tree thường được giữ trong cache, và nhiều truy vấn có thể dùng chung page dữ liệu. Vì vậy số I/O thực tế có thể thấp hơn ước lượng nhân đơn giản.

Một lượt quét tuần tự có chi phí:

\[
Q_{\mathrm{scan}}=\Theta(N/B)
\]

Do đó, chỉ mục thường hấp dẫn khi số kết quả nhỏ và truy cập có locality; quét tuần tự có thể cạnh tranh hoặc tốt hơn khi cần phần lớn bảng.

## 12. Điểm cân bằng giữa index lookup và full scan

Để có trực giác, bỏ qua cache và giả sử mỗi kết quả qua chỉ mục cần khoảng một page dữ liệu cùng chi phí đường đi chỉ mục. Khi đó:

\[
q(\log_B N+1)\lesssim\frac NB
\]

là điều kiện thô để truy vấn qua chỉ mục cần ít block hơn một lượt quét.

Suy ra một ngưỡng gần đúng:

\[
q\lesssim\frac{N}{B(\log_B N+1)}
\]

Đây không phải ngưỡng cố định cho mọi cơ sở dữ liệu. Nó bỏ qua cache, phân bố bản ghi, kích thước page thực, chi phí CPU, độ chọn lọc và các page trùng lặp. Mục đích của bất đẳng thức là chỉ ra vì sao số truy vấn và số block dữ liệu cùng quan trọng.

## 13. Gom truy cập ngẫu nhiên theo block

Nếu ứng dụng biết trước một batch các vị trí cần đọc, có thể nhóm các yêu cầu theo block trước khi truy cập dữ liệu.

Quy trình:

1. Tính block chứa mỗi vị trí cần đọc.
2. Nhóm các vị trí có cùng block.
3. Sắp xếp hoặc gom nhóm theo số block.
4. Đọc từng block một lần.
5. Trích các phần tử cần thiết trong RAM.
6. Nếu phải trả kết quả theo thứ tự yêu cầu ban đầu, giữ chỉ số gốc để khôi phục thứ tự.

Ví dụ, 10.000 truy vấn có thể chỉ chạm 500 block. Nếu xử lý từng truy vấn riêng lẻ và cache không giữ được block, chương trình có thể đọc cùng một block nhiều lần. Nếu gom theo block, có thể đọc khoảng 500 block rồi phục vụ tất cả truy vấn tương ứng trong RAM.

Gom truy cập làm tăng công việc chuẩn bị như sắp xếp hoặc lập nhóm. Nó có lợi khi chi phí tổ chức batch nhỏ hơn số lần I/O tiết kiệm được.

## 14. Ví dụ: quét tuần tự so với lấy mẫu ngẫu nhiên

Giả sử một tệp có \(D=100.000\) block. Ứng dụng cần lấy \(q=1.000\) bản ghi.

**Trường hợp A — Các bản ghi nằm rải rác, mỗi bản ghi ở một block khác nhau:**

\[
Q_A=1.000
\]

lần đọc block lạnh.

**Trường hợp B — Các bản ghi tập trung trong 10 block:**

Nếu 10 block được nạp và giữ trong cache:

\[
Q_B=10
\]

lần đọc.

**Trường hợp C — Quét toàn bộ tệp:**

\[
Q_C=100.000
\]

lần đọc block tuần tự.

Trong trường hợp A, truy cập chọn lọc rõ ràng ít block hơn quét toàn bộ. Trong trường hợp B, locality càng làm giảm chi phí. Nhưng nếu số truy vấn tăng lên hàng chục nghìn và phân tán gần khắp tệp, quét tuần tự có thể trở thành lựa chọn tốt hơn nhờ đọc tuần tự và tận dụng băng thông.

Không có kết luận “scan luôn tốt hơn random” hoặc “random luôn tốt hơn scan”; phải tính số block, tái sử dụng, độ trễ và số kết quả cần lấy.

## 15. Ví dụ: BFS và thứ tự lưu dữ liệu

Trong BFS, thuật toán lấy một đỉnh khỏi hàng đợi rồi duyệt danh sách kề của nó. Nếu danh sách kề của mỗi đỉnh nằm ở một vùng nhớ riêng, việc di chuyển giữa các đỉnh có thể tạo nhiều truy cập rời rạc.

Với biểu diễn CSR, các láng giềng được lưu thành các đoạn liên tiếp trong một mảng. Khi BFS xử lý một đỉnh, nó quét đoạn tương ứng. Cách lưu này làm các truy cập trong từng danh sách kề tuần tự hơn.

Tuy nhiên, thứ tự đỉnh được đưa vào hàng đợi có thể vẫn làm trạng thái visited và metadata bị truy cập ngẫu nhiên. Đổi biểu diễn cải thiện một phần locality, nhưng không loại bỏ mọi truy cập ngẫu nhiên của thuật toán.

Khi đo I/O hoặc cache miss cho BFS, cần phân biệt số đỉnh/cạnh được duyệt với số block thực sự được nạp.

## 16. Truy cập ngẫu nhiên trên SSD, HDD và RAM

Cùng một mẫu truy cập ngẫu nhiên có thể có chi phí khác nhau ở các thiết bị:

- **HDD:** truy cập ngẫu nhiên thường chịu chi phí định vị cơ học, nên có thể chậm hơn quét tuần tự rất nhiều.
- **SSD/NVMe:** không có đầu đọc cơ học, nhưng độ trễ mỗi yêu cầu, IOPS, kích thước giao dịch và hàng đợi vẫn ảnh hưởng.
- **RAM:** truy cập theo địa chỉ có độ trễ thấp hơn thiết bị lưu trữ, nhưng cache miss và TLB miss vẫn có chi phí đáng kể.
- **Lưu trữ từ xa:** độ trễ mạng và số round-trip có thể chi phối; gom nhiều yêu cầu vào batch thường hữu ích.

Không nên chuyển trực tiếp một tỷ lệ đo trên HDD sang SSD hoặc RAM. Cần giữ nguyên workload và đo trên tầng nhớ mục tiêu.

## 17. Đọc trước, ghi theo lô và pipeline

Quét tuần tự cho phép hệ thống dự đoán block tiếp theo. Read-ahead có thể nạp trước dữ liệu, trong khi CPU xử lý block hiện tại. Với ghi tuần tự, buffering gom dữ liệu rồi ghi theo lô.

Một pipeline có thể chồng lấp ba giai đoạn:

1. Đọc block kế tiếp.
2. Xử lý block hiện tại.
3. Ghi kết quả của block trước đó.

Nếu các giai đoạn có thể chạy đồng thời, thời gian tổng thể có thể tiến gần thời gian của giai đoạn chậm nhất trên mỗi block, thay vì tổng cả ba độ trễ cho từng block. Cần đủ buffer để các giai đoạn không phải chờ nhau quá thường xuyên.

Truy cập ngẫu nhiên khó dự đoán trước hơn, nhưng nếu ứng dụng biết batch yêu cầu, có thể sắp xếp theo block và dùng nhiều yêu cầu I/O đang chờ để tận dụng queue depth.

## 18. Cách đo số lần truyền khối trong thực nghiệm

Để kiểm tra giả thuyết về scan và random access, nên:

1. Chọn \(N\), kích thước block \(B\) và dung lượng cache hoặc RAM \(M\).
2. Tạo workload quét tuần tự và workload truy cập ngẫu nhiên.
3. Giữ số phần tử logic được đọc bằng nhau khi cần so sánh công bằng.
4. Tạo nhiều mức locality: không lặp block, lặp trong một vùng nhỏ và phân bố đều toàn bộ dữ liệu.
5. Đo số page read, block I/O, cache miss hoặc hardware counter phù hợp với tầng nhớ.
6. Tách cold-cache và warm-cache.
7. Đo cả wall-clock, throughput và latency.
8. Lặp nhiều seed và lưu cách sinh địa chỉ.
9. Ghi rõ thiết bị, hệ điều hành, page size, block size và cache policy.
10. Không suy ra số I/O vật lý chỉ từ số lần truy cập logic của chương trình.

Một lần chạy cache nóng có thể chỉ đo RAM; một lần chạy cold-cache có thể phản ánh tầng lưu trữ. Cần nêu rõ đại lượng được đo và ranh giới bộ nhớ.

## 19. Những lỗi thường gặp

**Đếm một phần tử thành một I/O.** Một lần truyền thường mang cả block; cần dùng đúng kích thước \(B\).

**Cho rằng \(q\) truy cập ngẫu nhiên luôn cần đúng \(q\) I/O.** Nhiều truy cập có thể cùng block hoặc được cache phục vụ.

**Dùng số block phân biệt làm số I/O trong mọi trường hợp.** Nếu cache nhỏ và block bị đẩy ra rồi truy cập lại, một block có thể gây nhiều lần đọc.

**So sánh scan và random chỉ bằng số phần tử được đọc.** Phải tính số block, độ trễ, băng thông và khả năng pipeline.

**Bỏ qua phân bố truy cập.** Truy cập đều, truy cập lệch và truy cập theo cụm có hit rate khác nhau.

**Bỏ qua kích thước working set.** Một tập block vừa cache có thể được tái sử dụng với ít I/O; tập lớn hơn cache có thể gây miss liên tục.

**Coi index lookup luôn nhanh hơn full scan.** Khi cần phần lớn dữ liệu, nhiều lần truy cập page có thể đắt hơn quét tuần tự.

**Đo cache nóng rồi kết luận về thiết bị lưu trữ.** Cần phân biệt page cache, RAM và I/O vật lý.

**Bỏ qua chi phí gom batch.** Sắp xếp hoặc nhóm yêu cầu có chi phí CPU và bộ nhớ; cần tính trong end-to-end workload.

**Đánh đồng số lần truyền với thời gian.** I/O có thể song song hoặc chồng lấp; latency, bandwidth và queue depth ảnh hưởng thời gian.

## 20. Quy trình chọn giữa scan và random access

1. **Đếm dữ liệu:** xác định \(N\), \(B\), tổng số block \(D=\lceil N/B\rceil\).
2. **Đếm yêu cầu:** xác định số truy cập \(q\) và số kết quả thực sự cần.
3. **Xác định phân bố:** truy cập đều, theo cụm, lệch hay tập trung vào một số block nóng.
4. **Ước lượng cache:** xác định working set có vừa \(C=\lfloor M/B\rfloor\) block không.
5. **Tính số block:** dùng \(\lceil N/B\rceil\) cho scan; với random, tính block lạnh, block phân biệt và khả năng đọc lại.
6. **Tính latency và bandwidth:** phân biệt nhiều yêu cầu nhỏ với một luồng truyền tuần tự.
7. **Đánh giá index:** ước lượng số page chỉ mục và page dữ liệu phải đọc.
8. **Cân nhắc batch:** nhóm yêu cầu theo block nếu có thể và nếu chi phí nhóm hợp lý.
9. **Đo trên tầng nhớ mục tiêu:** tách cache nóng/lạnh và ghi rõ thiết bị.
10. **Chọn phương án theo workload:** không dùng một kết luận cho mọi phân bố dữ liệu.

## 21. Bài tập tự luyện

1. Một tệp có \(N=12.000.000\) phần tử, mỗi block chứa \(B=4.000\) phần tử. Tính số lần truyền khối khi quét toàn bộ.
2. Có \(q=50.000\) truy cập lạnh, mỗi truy cập nhắm một block khác nhau. Số I/O là bao nhiêu? Nêu giả định.
3. Một dữ liệu có \(D=10.000\) block. Tính số block phân biệt kỳ vọng khi chọn độc lập \(q=100\) block có hoàn lại bằng công thức coupon collector tổng quát.
4. Vì sao công thức số block phân biệt không luôn bằng số I/O vật lý?
5. Cache có \(C=200\) block và workload truy cập đều \(D=1.000\) block. Ước lượng tỷ lệ miss ổn định dưới mô hình LRU độc lập, đều.
6. Một ứng dụng lấy 2% bản ghi qua chỉ mục. Những yếu tố nào quyết định chỉ mục có ít I/O hơn full scan?
7. Khi nào quét tuần tự có thể nhanh hơn truy cập ngẫu nhiên dù đọc nhiều bản ghi hơn?
8. Một batch có 20.000 truy vấn nhưng chỉ chạm 300 page. Hãy đề xuất cách gom truy cập và nêu chi phí phụ.
9. Phân biệt latency, bandwidth và IOPS. Đại lượng nào thường quan trọng hơn với quét tuần tự và truy cập ngẫu nhiên?
10. Thiết kế benchmark so sánh scan và random access trên RAM, SSD và HDD. Nêu các biến cần giữ cố định và các chỉ số cần đo.

Quét tuần tự thường cần \(\Theta(1+N/B)\) lần truyền khối vì mỗi block mang về nhiều phần tử liên tiếp. Truy cập ngẫu nhiên có thể cần một lần truyền cho mỗi block lạnh, nhưng số I/O thực tế phụ thuộc số block phân biệt, cache capacity, phân bố truy cập và việc tái sử dụng. Khi chọn giữa full scan và truy cập qua chỉ mục, cần so sánh số page, độ trễ, băng thông, khả năng đọc trước và chi phí gom batch. Một kết luận tốt luôn nêu rõ \(N\), \(B\), \(M\), workload và tầng bộ nhớ đang được đo.
