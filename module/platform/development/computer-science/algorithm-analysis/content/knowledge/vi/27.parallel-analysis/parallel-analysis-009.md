# Chi phí tạo tác vụ, đồng bộ và truyền dữ liệu

Một thuật toán song song có thể có nhiều tác vụ độc lập nhưng vẫn chạy chậm nếu chi phí quản lý các tác vụ lớn hơn phần tính toán hữu ích. Mỗi tác vụ có thể cần được tạo, đưa vào hàng đợi, lấy ra, chuyển dữ liệu và đồng bộ với tác vụ khác. Khi các tác vụ quá nhỏ, chi phí này lặp lại rất nhiều lần. Khi tác vụ quá lớn, số đơn vị công việc sẵn sàng có thể không đủ để sử dụng hết bộ xử lý hoặc cân bằng tải.

Phân tích song song vì thế cần xét đồng thời ba nhóm chi phí: tạo và lập lịch tác vụ, đồng bộ để bảo vệ quan hệ phụ thuộc, và truyền dữ liệu giữa các tác vụ hoặc bộ xử lý. Có thể mô hình hóa một lần truyền bằng độ trễ cố định cộng chi phí theo kích thước dữ liệu; chi phí đồng bộ phụ thuộc cơ chế và số luồng tham gia; chi phí tác vụ phụ thuộc số lượng và kích thước tác vụ. Những chi phí này làm tăng work, span hoặc cả hai trong đồ thị tác vụ.

Bài học thuộc chương **Phân tích song song** của học phần phân tích tính đúng đắn, thời gian và bộ nhớ của thuật toán. Học phần kết hợp ký pháp tiệm cận, phân tích vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời xét cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm. Sau bài học, người học có thể:

- Mô hình hóa chi phí tạo, lập lịch và hoàn tất một tác vụ.
- Chọn độ hạt tác vụ phù hợp và giải thích đánh đổi giữa overhead với cân bằng tải.
- Phân tích chi phí barrier, lock, atomic và các cơ chế đồng bộ khác.
- Dùng mô hình độ trễ và băng thông để ước lượng chi phí truyền dữ liệu.
- Nhận diện giao tiếp trên đường găng và ảnh hưởng của bố trí dữ liệu.
- Tích hợp overhead vào work, span, speedup và hiệu suất.
- Thiết kế thí nghiệm để đo riêng thời gian tính toán, lập lịch, đồng bộ và giao tiếp.

## 1. Thời gian lý tưởng và thời gian thực tế

Trong mô hình work-span lý tưởng, một DAG có tổng work \(W\), span \(S\), chạy trên \(P\) bộ xử lý có cận:

\[
T_P=O\left(\frac WP+S\right)
\]

Mô hình này thường giả định các tác vụ sẵn sàng có thể được phân phối mà không tốn chi phí đáng kể, dữ liệu cần thiết sẵn có và các quan hệ phụ thuộc được thực hiện đúng.

Trong chương trình thực tế, thời gian còn có thể gồm:

- Tạo tác vụ và đưa tác vụ vào hàng đợi.
- Lấy tác vụ, chuyển ngữ cảnh và hoàn tất tác vụ.
- Đồng bộ tại barrier, lock, semaphore hoặc atomic.
- Truyền dữ liệu qua cache, bộ nhớ NUMA, bus hoặc mạng.
- Chờ I/O và cấp phát bộ nhớ.

Một cách phân rã để lập kế hoạch đo là:

\[
T_{\mathrm{actual}}
=T_{\mathrm{compute}}
+T_{\mathrm{schedule}}
+T_{\mathrm{sync}}
+T_{\mathrm{communication}}
+T_{\mathrm{other}}
\]

Đây là cách phân loại chi phí, không phải lúc nào cũng là phép cộng thời gian tường chính xác. CPU có thể tính toán trong khi thiết bị truyền dữ liệu; một số chi phí có thể chồng lấp. Khi đo, cần phân biệt thời gian tiêu tốn tài nguyên với thời gian chờ nằm trên đường găng.

## 2. Chi phí tạo và lập lịch tác vụ

Một runtime song song thường thực hiện các bước sau cho mỗi tác vụ:

1. Tạo mô tả tác vụ và lưu tham số.
2. Ghi tác vụ vào hàng đợi hoặc cấu trúc lập lịch.
3. Chọn bộ xử lý hoặc luồng sẽ chạy tác vụ.
4. Lấy tác vụ khỏi hàng đợi.
5. Chuyển sang thực thi hàm công việc.
6. Ghi nhận trạng thái hoàn tất và mở khóa các tác vụ hậu nhiệm.

Gọi \(\tau\) là chi phí quản lý trung bình cho một tác vụ, gồm các phần được tính trong mô hình. Nếu tạo \(Q\) tác vụ và mọi tác vụ chịu overhead tương tự, tổng work quản lý có thể được ước lượng:

\[
\boxed{W_{\mathrm{schedule}}\approx Q\tau}
\]

Nếu các thao tác quản lý chạy song song, không phải toàn bộ \(Q\tau\) nhất thiết nằm trên thời gian tường. Tuy nhiên, nó vẫn tiêu thụ năng lực CPU và có thể gây tranh chấp hàng đợi. Trên đường găng, các thao tác tạo hoặc kích hoạt tác vụ nối tiếp cũng làm span tăng.

### 2.1. Tác vụ quá nhỏ

Nếu một tác vụ chỉ thực hiện một phép cộng hoặc vài phép toán, thời gian tính toán có thể nhỏ hơn chi phí tạo và lập lịch. Khi đó bộ xử lý dành phần lớn thời gian để quản lý công việc.

Ví dụ, một tác vụ thực hiện công việc hữu ích trong \(g=1\) micro giây, còn overhead tạo và lập lịch là \(\tau=4\) micro giây. Tổng thời gian riêng cho một tác vụ là 5 micro giây, trong đó chỉ 1 micro giây là tính toán.

Tỷ lệ thời gian overhead:

\[
\frac{\tau}{g+\tau}
=\frac45=80\%
\]

Tạo nhiều tác vụ nhỏ như vậy có thể khiến chương trình song song chậm hơn phiên bản tuần tự.

### 2.2. Tác vụ quá lớn

Gộp nhiều công việc vào một tác vụ giúp giảm số lần quản lý. Tuy nhiên, nếu chỉ còn vài tác vụ lớn trong khi có nhiều bộ xử lý, một số bộ xử lý sẽ không có việc để làm.

Ví dụ, nếu chương trình có 8 tác vụ độc lập và 32 bộ xử lý, nhiều nhất 8 bộ xử lý có thể chạy tác vụ trong cùng thời điểm. Nếu một tác vụ kéo dài hơn nhiều tác vụ khác, thời gian hoàn tất còn bị chi phối bởi tác vụ dài nhất.

Độ hạt tác vụ phải cân bằng overhead, mức song song sẵn có và khả năng phân phối tải.

## 3. Độ hạt tác vụ và tỷ lệ overhead

Gọi:

- \(g\): thời gian tính toán hữu ích trung bình trong một tác vụ.
- \(\tau\): overhead tạo, lập lịch và hoàn tất tác vụ.

Tỷ lệ overhead trong tổng thời gian của một tác vụ là:

\[
\boxed{\rho=\frac{\tau}{g+\tau}}
\]

Tỷ lệ thời gian dành cho công việc hữu ích là:

\[
\boxed{\eta=\frac{g}{g+\tau}=1-\rho}
\]

Nếu muốn overhead không vượt quá một tỷ lệ \(\epsilon\), cần:

\[
\frac{\tau}{g+\tau}\leq\epsilon
\]

Suy ra:

\[
\boxed{g\geq\frac{1-\epsilon}{\epsilon}\tau}
\]

Ví dụ, để overhead không vượt 10%, cần:

\[
g\geq9\tau
\]

Đây là quy tắc ước lượng ban đầu. Trong runtime thực tế, \(\tau\) có thể thay đổi theo số luồng, tải hàng đợi, kích thước tham số và việc tác vụ được tạo tại chỗ hay chuyển sang luồng khác.

## 4. Chia lô để khấu hao chi phí quản lý

Giả sử có \(N\) đơn vị công việc nhỏ, mỗi đơn vị tốn \(c\) thời gian tính toán. Nếu tạo một tác vụ cho từng đơn vị, overhead quản lý xấp xỉ:

\[
N\tau
\]

Thay vào đó, gộp \(b\) đơn vị vào một lô (batch). Số tác vụ còn khoảng:

\[
Q=\left\lceil\frac Nb\right\rceil
\]

Overhead quản lý xấp xỉ:

\[
W_{\mathrm{schedule}}
=\left\lceil\frac Nb\right\rceil\tau
\]

Thời gian hữu ích mỗi lô xấp xỉ \(bc\). Overhead trên mỗi đơn vị công việc giảm từ \(\tau\) xuống gần:

\[
\frac{\tau}{b}
\]

Gom lô là một dạng khấu hao: một lần tạo và lập lịch phục vụ nhiều đơn vị công việc.

### 4.1. Đánh đổi khi tăng kích thước lô

Khi \(b\) tăng:

- Số tác vụ và overhead quản lý giảm.
- Mỗi tác vụ kéo dài hơn.
- Số tác vụ sẵn sàng có thể giảm dưới số bộ xử lý.
- Chênh lệch thời gian giữa các lô có thể làm tăng mất cân bằng tải.
- Việc dừng sớm hoặc hủy một phần công việc có thể lãng phí nhiều tính toán hơn.

Vì vậy, không nên chọn lô lớn nhất có thể. Cần đủ tác vụ để bộ lập lịch có lựa chọn, đồng thời mỗi tác vụ phải đủ lớn để overhead không chi phối.

## 5. Ví dụ chọn độ hạt cho vòng lặp song song

Giả sử cần xử lý \(N=1\,000\,000\) phần tử. Mỗi phần tử cần \(c=0,05\) micro giây tính toán. Overhead tạo và lập lịch một tác vụ là \(\tau=5\) micro giây.

### 5.1. Một tác vụ cho mỗi phần tử

Số tác vụ:

\[
Q=1\,000\,000
\]

Tổng work quản lý ước lượng:

\[
Q\tau=5\,000\,000\text{ micro giây}
\]

Tổng công việc hữu ích:

\[
Nc=50\,000\text{ micro giây}
\]

Overhead quản lý lớn gấp 100 lần phần tính toán hữu ích.

### 5.2. Mỗi tác vụ xử lý 1.000 phần tử

Số tác vụ:

\[
Q=1\,000
\]

Mỗi tác vụ có thời gian tính toán hữu ích:

\[
g=1\,000\cdot0,05=50\text{ micro giây}
\]

Overhead trên một tác vụ là 5 micro giây, nên tỷ lệ overhead:

\[
\rho=\frac5{50+5}\approx9,1\%
\]

Tổng overhead quản lý ước lượng là 5.000 micro giây. So với trường hợp một tác vụ cho mỗi phần tử, chi phí quản lý giảm khoảng 1.000 lần.

Nếu chỉ có 4 bộ xử lý, 1.000 tác vụ vẫn đủ để runtime phân phối và cân bằng tải. Ví dụ này cho thấy chia lô có thể giảm overhead đáng kể mà vẫn giữ nhiều tác vụ sẵn sàng.

## 6. Đồng bộ là gì?

Đồng bộ (synchronization) điều phối thứ tự truy cập dữ liệu và thời điểm các tác vụ được phép tiếp tục. Đồng bộ cần thiết khi:

- Một tác vụ phải chờ kết quả của tác vụ khác.
- Nhiều tác vụ cập nhật cùng trạng thái.
- Một nhóm tác vụ phải hoàn tất trước khi bắt đầu giai đoạn tiếp theo.
- Chương trình cần bảo đảm dữ liệu đã ghi được nhìn thấy bởi tác vụ khác.

Đồng bộ có thể bảo vệ tính đúng đắn, nhưng cũng tạo thời gian chờ. Nếu một điểm đồng bộ nằm trên đường găng, chi phí của nó trực tiếp làm tăng span.

## 7. Barrier

Barrier là điểm mà một nhóm luồng phải cùng đến trước khi bất kỳ luồng nào trong nhóm được phép tiếp tục.

~~~text
parallel:
    compute_local_result()

barrier()

parallel:
    combine_results()
~~~

Mỗi luồng tính kết quả cục bộ. Sau barrier, chương trình mới bắt đầu kết hợp các kết quả.

### 7.1. Chi phí barrier

Thời gian một barrier phụ thuộc:

- Số luồng tham gia.
- Cách runtime triển khai barrier.
- Mức chênh lệch thời gian hoàn tất giữa các luồng.
- Tranh chấp cache line và chi phí đánh thức luồng.
- Số bộ xử lý hoặc nút NUMA tham gia.

Nếu luồng nhanh đến barrier sớm, nó phải chờ luồng chậm nhất. Do đó thời gian chờ không chỉ là chi phí thao tác barrier mà còn gồm phần mất cân bằng tải trước barrier.

Một mô hình minh họa có thể viết:

\[
T_{\mathrm{barrier}}
=T_{\mathrm{arrive}}+T_{\mathrm{release}}
\]

Trong đó \(T_{\mathrm{arrive}}\) phản ánh thời gian chờ các luồng còn lại đến, còn \(T_{\mathrm{release}}\) là chi phí giải phóng nhóm. Đây là phân rã khái niệm; không có một công thức hằng số duy nhất cho mọi triển khai.

### 7.2. Barrier lặp lại

Nếu một vòng lặp có \(R\) giai đoạn và mỗi giai đoạn kết thúc bằng barrier, tổng chi phí đồng bộ có thể gần:

\[
R\cdot T_{\mathrm{barrier}}
\]

nếu các barrier không chồng lấp và có chi phí tương tự. Một barrier nhỏ lặp hàng triệu lần có thể trở thành nút thắt.

Có thể giảm chi phí bằng cách:

- Tăng lượng công việc giữa hai barrier.
- Dùng nhóm tác vụ độc lập và chỉ đồng bộ khi cần kết quả.
- Thay barrier toàn cục bằng đồng bộ cục bộ nếu quan hệ phụ thuộc cho phép.
- Dùng pipeline để chồng lấp các giai đoạn độc lập.

## 8. Lock và vùng tới hạn

Lock (khóa) cho phép một luồng tại một thời điểm đi vào vùng tới hạn (critical section). Nó thường được dùng để bảo vệ cấu trúc dữ liệu hoặc trạng thái dùng chung.

~~~text
lock(mutex)
    shared_counter = shared_counter + 1
unlock(mutex)
~~~

Nếu nhiều luồng liên tục tranh cùng một lock, các luồng phải xếp hàng. Phần cập nhật bên trong lock trở thành đoạn tuần tự.

### 8.1. Chi phí tranh chấp

Chi phí lock gồm:

- Lấy và nhả khóa.
- Chờ khi khóa đang được giữ.
- Chuyển trạng thái luồng hoặc spin.
- Đồng bộ cache và bảo đảm thứ tự bộ nhớ.

Nếu vùng tới hạn mất \(c_s\) thời gian và mọi luồng đều phải đi qua cùng một lock, tổng lượng công việc được bảo vệ không thể thực hiện đồng thời. Tăng số luồng có thể làm thời gian chờ tăng mà không tăng thông lượng.

### 8.2. Giảm tranh chấp

Một số kỹ thuật:

- Giảm kích thước vùng tới hạn.
- Dùng một bộ đếm cục bộ cho mỗi luồng rồi cộng kết quả cuối.
- Chia cấu trúc dữ liệu thành nhiều phân vùng có khóa riêng.
- Dùng hàng đợi hoặc cấu trúc không khóa khi phù hợp.
- Gom nhiều cập nhật thành một lần khóa để khấu hao overhead.

Mọi thay đổi phải bảo toàn tính nguyên tử và thứ tự cần thiết của dữ liệu.

## 9. Atomic operation

Atomic là thao tác đọc-sửa-ghi được thực hiện như một đơn vị không thể bị xen giữa bởi thao tác cạnh tranh trên cùng vị trí.

~~~text
atomic_fetch_add(counter, 1)
~~~

Atomic có thể tránh một lock tường minh, nhưng không có nghĩa là miễn phí hoặc luôn mở rộng tốt. Nhiều luồng cập nhật cùng một biến atomic có thể tranh chấp một cache line hoặc một điểm tuần tự hóa trong bộ điều khiển bộ nhớ.

### 9.1. Một điểm cập nhật dùng chung

Nếu \(P\) luồng cùng tăng một bộ đếm, mỗi lần cập nhật phải được tuần tự hóa ở vị trí bộ đếm đó. Thông lượng có thể bị giới hạn bởi tốc độ xử lý các thao tác nguyên tử trên cùng địa chỉ.

### 9.2. Bộ đếm cục bộ và reduction

Thay vì cập nhật một bộ đếm chung:

1. Mỗi luồng duy trì bộ đếm riêng.
2. Luồng chỉ cập nhật trạng thái cục bộ trong vòng lặp.
3. Cuối giai đoạn, các bộ đếm được cộng bằng reduction.

Nếu có \(P\) luồng và mỗi luồng xử lý \(n/P\) phần tử, số cập nhật dùng chung có thể giảm từ \(n\) xuống khoảng \(P\). Reduction dạng cây có thể có span \(O(\log P)\), với điều kiện phép kết hợp phù hợp.

Với số thực dấu phẩy động, reduction có thể thay đổi thứ tự cộng và tạo sai khác làm tròn so với cách tuần tự. Cần cân nhắc yêu cầu chính xác và tính tái lập.

## 10. False sharing và giao tiếp cache

False sharing xảy ra khi hai luồng cập nhật các biến khác nhau nhưng các biến nằm trên cùng một cache line. Về logic, hai luồng không ghi cùng biến; về phần cứng, cache coherence vẫn phải điều phối quyền sở hữu cache line.

Ví dụ, hai bộ đếm của hai luồng được đặt cạnh nhau trong một mảng. Nếu chúng nằm trên cùng cache line, mỗi lần hai luồng cập nhật có thể làm cache line chuyển qua lại giữa các lõi.

Hậu quả:

- Tăng lưu lượng coherence.
- Làm chậm các lần ghi dù không có phụ thuộc dữ liệu thật.
- Khiến hiệu năng giảm khi tăng số luồng.

Một cách giảm false sharing là căn chỉnh hoặc đệm các biến để bộ đếm của các luồng nằm trên cache line khác nhau. Tuy nhiên, padding làm tăng bộ nhớ và cần đo trên kiến trúc mục tiêu vì kích thước cache line không giống nhau ở mọi hệ thống.

## 11. Mô hình truyền dữ liệu theo độ trễ và băng thông

Khi một tác vụ cần gửi \(s\) byte cho tác vụ khác, một mô hình đơn giản là:

\[
\boxed{T_{\mathrm{msg}}=\alpha+\beta s}
\]

Trong đó:

- \(\alpha\) là độ trễ cố định cho một lần truyền, gồm khởi tạo, đóng gói và chi phí giao thức.
- \(\beta\) là thời gian truyền trên mỗi byte, xấp xỉ nghịch đảo băng thông hiệu dụng.
- \(s\) là kích thước thông điệp.

Nếu băng thông hiệu dụng là \(R\) byte/giây, có thể ước lượng:

\[
\beta\approx\frac1R
\]

Mô hình này thường được dùng trong phân tích truyền thông giữa các tiến trình hoặc nút tính toán. Với giao tiếp trong cùng máy, \(\alpha\) và \(\beta\) đại diện cho chi phí tương ứng của đường truyền bộ nhớ hoặc runtime, không nhất thiết là mạng.

### 11.1. Nhiều thông điệp nhỏ và một thông điệp lớn

Giả sử cần truyền tổng cộng \(S\) byte:

- Gửi một thông điệp: \(T_1=\alpha+\beta S\).
- Gửi \(q\) thông điệp bằng nhau: \(T_q=q\alpha+\beta S\), nếu truyền tuần tự và bỏ qua chồng lấp.

Phần dữ liệu có cùng tổng kích thước, nhưng gửi nhiều thông điệp làm độ trễ cố định xuất hiện nhiều lần.

Do đó, gom nhiều dữ liệu vào một thông điệp có thể giảm overhead. Đổi lại, gom lô có thể làm tăng bộ nhớ đệm, độ trễ trước khi gửi và lượng dữ liệu phải truyền nếu một số kết quả chưa cần dùng.

## 12. Ví dụ tính chi phí truyền dữ liệu

Giả sử:

- Độ trễ cố định \(\alpha=10\) micro giây.
- Băng thông hiệu dụng \(R=10\) GB/giây.
- Tổng dữ liệu cần truyền \(S=64\) KiB, xấp xỉ 65.536 byte.

Thời gian truyền phần dữ liệu:

\[
\beta S\approx\frac{65\,536}{10^{10}}
=6,55\text{ micro giây}
\]

Một thông điệp:

\[
T_1\approx10+6,55=16,55\text{ micro giây}
\]

Nếu chia thành 64 thông điệp 1 KiB và gửi tuần tự:

\[
T_{64}\approx64\cdot10+6,55
=646,55\text{ micro giây}
\]

Trong mô hình này, gửi một thông điệp lớn tiết kiệm nhiều độ trễ cố định. Nếu hệ thống có thể truyền nhiều thông điệp song song, thời gian tường có thể khác; khi đó cần mô hình băng thông chia sẻ và số kênh truyền.

## 13. Truyền dữ liệu trong DAG

Một cạnh \(u\to v\) biểu diễn phụ thuộc: tác vụ \(v\) cần dữ liệu do \(u\) tạo ra. Nếu hai tác vụ chạy trên cùng bộ xử lý hoặc cùng vùng bộ nhớ, dữ liệu có thể được chia sẻ với chi phí thấp. Nếu chúng chạy trên hai bộ xử lý khác nhau, dữ liệu có thể phải được sao chép hoặc truyền qua mạng.

Gọi \(s(u,v)\) là kích thước dữ liệu trên cạnh. Với mô hình thông điệp:

\[
c(u,v)=\alpha+\beta s(u,v)
\]

Nếu đường đi \(\pi\) có cả thời gian tác vụ và chi phí truyền, độ dài đường đó có thể được mô hình hóa:

\[
L(\pi)=
\sum_{v\in\pi}w(v)
+\sum_{(u,v)\in\pi}c(u,v)
\]

Span có giao tiếp là độ dài đường đi lớn nhất theo trọng số đã bổ sung:

\[
S_{\mathrm{comm}}=\max_\pi L(\pi)
\]

Đây là mô hình đơn giản khi các chi phí truyền trên đường phụ thuộc được tính tuần tự. Nếu nhiều thông điệp có thể chồng lấp hoặc dùng chung liên kết, cần mô hình mạng chi tiết hơn.

## 14. Chi phí truyền dữ liệu và ánh xạ tác vụ

Ánh xạ (mapping) quyết định tác vụ chạy trên bộ xử lý hoặc nút nào. Cùng một DAG có thể có chi phí giao tiếp khác nhau tùy cách ánh xạ.

Ví dụ, nếu A tạo dữ liệu cho B và C:

- Chạy A, B, C trên cùng nút có thể tránh truyền qua mạng nhưng tăng tranh chấp CPU hoặc bộ nhớ.
- Chạy B và C trên hai nút khác nhau có thể cần gửi dữ liệu của A hai lần.
- Sao chép dữ liệu một lần đến nút trung gian có thể giảm số lần truyền xa nếu nhiều tác vụ cùng dùng.

Mục tiêu không phải luôn gom mọi tác vụ vào một nút. Cần cân bằng:

- Chi phí truyền dữ liệu.
- Work trên từng nút.
- Bộ nhớ cục bộ.
- Khả năng chạy đồng thời.
- Tải mạng và mức độ tranh chấp.

Một ánh xạ giảm giao tiếp nhưng tạo một nút quá tải có thể làm thời gian tổng thể tăng.

## 15. Locality và NUMA

Trong hệ thống NUMA (Non-Uniform Memory Access), thời gian truy cập bộ nhớ phụ thuộc vị trí bộ nhớ so với bộ xử lý. Bộ xử lý thường truy cập bộ nhớ cục bộ nhanh hơn bộ nhớ thuộc nút NUMA khác.

Nếu tác vụ chạy trên nút A nhưng dữ liệu được cấp phát trên nút B, mỗi lần truy cập có thể phải đi qua liên kết liên nút. Đây là chi phí truyền dữ liệu dù chương trình không gọi thao tác gửi thông điệp tường minh.

Các nguyên tắc thường dùng:

- Đặt dữ liệu gần bộ xử lý thường xuyên sử dụng nó.
- Phân vùng dữ liệu theo cùng cách phân vùng tác vụ.
- Dùng first-touch policy phù hợp để dữ liệu được cấp phát trên nút thực sự khởi tạo nó.
- Hạn chế nhiều nút ghi cùng cache line.
- Đo riêng truy cập local và remote trên hệ thống mục tiêu.

NUMA locality không loại bỏ phụ thuộc dữ liệu. Nó chỉ giảm chi phí di chuyển dữ liệu khi tác vụ có thể được đặt gần vùng dữ liệu phù hợp.

## 16. Đồng bộ và truyền dữ liệu thường đi cùng nhau

Một tác vụ hậu nhiệm không chỉ cần dữ liệu của tác vụ tiền nhiệm; nó còn cần biết dữ liệu đã sẵn sàng và có thể nhìn thấy.

Ví dụ trong mô hình message passing:

1. Tác vụ A tạo dữ liệu.
2. A gửi thông điệp cho B.
3. B nhận thông điệp.
4. B mới bắt đầu tính toán dựa trên dữ liệu.

Thời gian B chờ gồm độ trễ truyền và thời điểm A hoàn tất. Nếu A gửi thông điệp trước khi dữ liệu được ghi đầy đủ hoặc B đọc trước khi nhận xong, kết quả có thể sai.

Trong bộ nhớ chia sẻ, quan hệ đồng bộ như mutex, condition variable hoặc release/acquire atomic bảo đảm thứ tự và khả năng nhìn thấy dữ liệu. Chỉ ghi một biến cờ mà không có cơ chế đồng bộ phù hợp có thể gây lỗi visibility hoặc data race.

## 17. Chi phí đồng bộ theo số luồng

Một số cơ chế có xu hướng tăng overhead khi số luồng tăng:

- Barrier phải ghi nhận trạng thái của nhiều luồng.
- Lock có thể có nhiều luồng tranh cùng một vị trí.
- Atomic trên cùng cache line có thể tuần tự hóa cập nhật.
- Reduction phải kết hợp kết quả của các nhóm.

Không có một công thức chung cho mọi cơ chế. Có thể dùng các mô hình đơn giản để ước lượng:

| Cơ chế | Thành phần chi phí thường gặp | Nút thắt có thể xuất hiện |
|---|---|---|
| Barrier | Ghi nhận đến, giải phóng nhóm, chờ luồng chậm | Luồng đến muộn, chi phí tăng theo nhóm |
| Lock | Lấy/nhả khóa, chờ, chuyển quyền sở hữu | Vùng tới hạn tuần tự |
| Atomic | Thao tác nguyên tử, coherence | Nhiều cập nhật cùng địa chỉ |
| Reduction | Kết hợp kết quả từng tầng | Số tầng và truyền kết quả |
| Message passing | Độ trễ, băng thông, đồng bộ gửi/nhận | Thông điệp nhỏ hoặc liên kết quá tải |

Khi đo, cần tách chi phí cố định, chi phí theo số luồng và chi phí do mất cân bằng tải.

## 18. Tích hợp overhead vào work-span

Giả sử thuật toán tạo \(Q\) tác vụ, mỗi tác vụ có overhead trung bình \(\tau\). Work quản lý ước lượng là:

\[
W_{\mathrm{sched}}\approx Q\tau
\]

Nếu tổng chi phí truyền dữ liệu là \(W_{\mathrm{comm}}\) và tổng chi phí đồng bộ được tính vào các thao tác quản lý, work hiệu dụng có thể mô hình hóa:

\[
W'=W+W_{\mathrm{sched}}+W_{\mathrm{comm}}+W_{\mathrm{sync}}
\]

Để ước lượng span, chỉ cộng các overhead nằm trên đường phụ thuộc dài nhất. Gọi \(H_{\mathrm{crit}}\) là phần overhead quản lý, đồng bộ và truyền dữ liệu nằm trên đường găng:

\[
S'=S+H_{\mathrm{crit}}
\]

Trong mô hình lý tưởng sau khi đã đưa các overhead này thành trọng số tác vụ hoặc cạnh:

\[
T_P\geq\max\left(\frac{W'}P,S'\right)
\]

Với lịch tham lam phù hợp, cận trên work-span có dạng:

\[
T_P=O\left(\frac{W'}P+S'\right)
\]

Đây là mô hình hóa để phân tích. Nếu các chi phí truyền tranh chấp cùng một liên kết, overhead có thể không cộng độc lập; cần thêm ràng buộc băng thông hoặc mô hình mạng.

## 19. Liên hệ với định luật Amdahl

Gọi \(f\) là phần thời gian tuần tự không thể song song hóa và \(1-f\) là phần có thể chia đều hoàn hảo. Cận speedup lý tưởng:

\[
S_P\leq
\frac{1}{f+\frac{1-f}{P}}
\]

Trong triển khai thật, có thể viết mô hình mở rộng:

\[
T_P\approx
T_1\left(f+\frac{1-f}{P}\right)
+T_{\mathrm{overhead}}(P)
\]

Trong đó overhead có thể gồm tạo tác vụ, đồng bộ và truyền dữ liệu. \(T_{\mathrm{overhead}}(P)\) thường phụ thuộc số bộ xử lý, số tác vụ, kích thước thông điệp và tranh chấp.

Nếu overhead tăng nhanh hơn phần thời gian được tiết kiệm nhờ song song hóa, thêm bộ xử lý có thể làm chương trình chậm hơn.

## 20. Ví dụ: reduction với bộ đếm dùng chung

Giả sử \(P\) luồng đếm số phần tử thỏa điều kiện trong mảng \(A\) có \(N\) phần tử.

### 20.1. Một bộ đếm atomic chung

~~~text
parallel for i = 0 to N - 1:
    if predicate(A[i]):
        atomic_fetch_add(count, 1)
~~~

Ưu điểm là cách viết đơn giản. Nhược điểm là các cập nhật cùng một địa chỉ có thể tranh chấp và bị tuần tự hóa.

### 20.2. Bộ đếm cục bộ và reduction

~~~text
parallel for each worker p:
    local[p] = 0
    for i in assigned_range(p):
        if predicate(A[i]):
            local[p] = local[p] + 1

count = parallel_reduce_sum(local)
~~~

Mỗi luồng cập nhật bộ đếm cục bộ. Sau khi hoàn tất, các bộ đếm được kết hợp bằng reduction.

Nếu có \(P\) luồng:

- Số cập nhật cục bộ tổng cộng vẫn tỷ lệ với \(N\).
- Số giá trị cần kết hợp chỉ là \(P\).
- Reduction cây có work \(O(P)\) và span \(O(\log P)\).
- Có thể cần barrier giữa pha đếm và pha reduction.

Phương án này thường giảm tranh chấp trên một vị trí dùng chung. Tuy nhiên, nếu predicate rất rẻ và \(N\) nhỏ, chi phí tạo luồng hoặc reduction có thể lớn hơn phần tiết kiệm.

## 21. Ví dụ: chọn giữa truyền nhiều thông điệp và gom lô

Giả sử một nút cần gửi 10.000 kết quả nhỏ, mỗi kết quả 16 byte, cho nút khác.

Tổng dữ liệu:

\[
S=10\,000\cdot16=160\,000\text{ byte}
\]

Nếu gửi từng kết quả, chi phí mô hình:

\[
T_{\mathrm{many}}
=10\,000\alpha+\beta S
\]

Nếu gom 100 kết quả vào một thông điệp, số thông điệp là 100:

\[
T_{\mathrm{batch}}
=100\alpha+\beta S
\]

Phần truyền dữ liệu gần như không đổi, nhưng số lần trả độ trễ cố định giảm 100 lần.

Nếu ứng dụng cần kết quả ngay sau mỗi phép tính, gom đủ 100 kết quả mới gửi có thể tăng độ trễ phản hồi. Nếu kết quả có thể chờ đến cuối lô, batching thường tận dụng băng thông tốt hơn.

## 22. Đo overhead trong thực nghiệm

Để đánh giá một chương trình song song, nên ghi các đại lượng:

- Số tác vụ được tạo và hoàn tất.
- Thời gian tính toán hữu ích trên mỗi tác vụ.
- Thời gian tạo, đưa vào hàng đợi và lấy tác vụ.
- Số lần barrier, lock, atomic và thời gian chờ.
- Số thông điệp, kích thước trung bình và tổng byte truyền.
- Tỷ lệ cache hit/miss hoặc truy cập remote NUMA nếu công cụ hỗ trợ.
- Work, span ước lượng, speedup và efficiency.
- Mức mất cân bằng giữa các luồng hoặc nút.

### 22.1. Đo từng thành phần

Có thể dùng bộ đếm hoặc trace của runtime để tách:

1. Thời gian thực thi hàm công việc.
2. Thời gian chờ hàng đợi và lập lịch.
3. Thời gian chờ lock hoặc barrier.
4. Thời gian truyền và chờ thông điệp.
5. Thời gian cấp phát và giải phóng bộ nhớ.

Không nên chỉ đo thời gian tường rồi gán toàn bộ phần chênh lệch so với phiên bản tuần tự cho overhead. Phiên bản tuần tự có thể có locality khác, thuật toán khác hoặc ít công việc hơn.

### 22.2. Thí nghiệm thay đổi độ hạt

Giữ tổng work cố định, thay đổi kích thước lô \(b\):

\[
b\in\{1,8,32,128,512,2048,\ldots\}
\]

Với mỗi giá trị, đo:

- Số tác vụ \(Q\).
- Overhead lập lịch.
- Thời gian hoàn tất.
- Mức sử dụng bộ xử lý.
- Độ lệch thời gian giữa các tác vụ.

Đồ thị thường cho thấy vùng tác vụ quá nhỏ có overhead cao, còn vùng tác vụ quá lớn có mất cân bằng tải. Điểm tốt nằm ở sự cân bằng của hai yếu tố.

## 23. Quy trình phân tích chi phí song song

Khi đánh giá một thuật toán song song, hãy làm theo trình tự:

1. Xác định work hữu ích và span của DAG.
2. Đếm số tác vụ và ước lượng thời gian hữu ích mỗi tác vụ.
3. Đo hoặc ước lượng overhead tạo và lập lịch \(\tau\).
4. Xác định kích thước lô và số tác vụ sẵn sàng so với \(P\).
5. Liệt kê barrier, lock, atomic và reduction.
6. Xác định tác vụ nào phải chờ đồng bộ và phần chờ nằm trên đường găng.
7. Liệt kê các cạnh truyền dữ liệu và kích thước thông điệp.
8. Dùng \(T_{\mathrm{msg}}=\alpha+\beta s\) để ước lượng giao tiếp khi phù hợp.
9. Xem xét cache, false sharing, NUMA và bố trí dữ liệu.
10. Đưa overhead vào work và span hiệu dụng.
11. Đo speedup, efficiency và mức mất cân bằng tải.
12. Thử thay đổi độ hạt, batching và cách ánh xạ tác vụ.

Một phân tích tốt giải thích được vì sao tăng số bộ xử lý có cải thiện hay không, thay vì chỉ báo cáo số luồng đã sử dụng.

## 24. Những lỗi thường gặp

- **Tạo một tác vụ cho mỗi thao tác nhỏ.** Overhead có thể vượt công việc hữu ích.
- **Gộp mọi công việc thành vài tác vụ lớn.** Số tác vụ sẵn sàng có thể không đủ để sử dụng bộ xử lý.
- **Chỉ tính work hữu ích.** Tạo tác vụ, hàng đợi và hoàn tất cũng tiêu thụ tài nguyên.
- **Coi barrier chỉ là một lời gọi hàm.** Luồng đến sớm phải chờ luồng chậm nhất.
- **Dùng lock cho cập nhật rất thường xuyên.** Tranh chấp có thể tuần tự hóa toàn bộ vùng cập nhật.
- **Cho rằng atomic luôn mở rộng tốt hơn lock.** Nhiều cập nhật trên cùng địa chỉ vẫn có thể tranh chấp cache line.
- **Nhầm false sharing với data race.** Hai luồng có thể ghi biến khác nhau nhưng vẫn tranh chấp cache line.
- **Gửi nhiều thông điệp nhỏ mà không tính latency.** Thành phần \(\alpha\) bị trả nhiều lần.
- **Gom dữ liệu quá nhiều.** Batching giảm overhead nhưng có thể tăng độ trễ phản hồi và bộ nhớ đệm.
- **Chỉ cộng tổng byte truyền.** Số thông điệp và độ trễ cố định cũng quan trọng.
- **Bỏ qua NUMA và vị trí dữ liệu.** Truy cập remote có thể làm chi phí bộ nhớ tăng đáng kể.
- **Coi overhead luôn nằm ngoài đường găng.** Đồng bộ hoặc truyền dữ liệu trên cạnh phụ thuộc có thể trực tiếp làm span tăng.
- **Suy ra nguyên nhân từ speedup đơn lẻ.** Cần đo lập lịch, đồng bộ, giao tiếp và mất cân bằng riêng.

## 25. Bài tập tự luyện

**Bài 1.** Một tác vụ có thời gian hữu ích \(g=36\) micro giây và overhead lập lịch \(\tau=4\) micro giây. Tỷ lệ overhead là bao nhiêu? Nếu muốn overhead không vượt 5% với cùng \(\tau\), cần thời gian hữu ích tối thiểu bao nhiêu?

**Gợi ý đáp án:**

\[
\rho=\frac4{36+4}=10\%
\]

Điều kiện:

\[
g\geq\frac{1-0,05}{0,05}\cdot4=76
\]

Vậy cần ít nhất 76 micro giây công việc hữu ích cho mỗi tác vụ.

**Bài 2.** Có 20.000 đơn vị công việc. Nếu mỗi tác vụ xử lý 200 đơn vị, cần bao nhiêu tác vụ? Nếu overhead mỗi tác vụ là 3 micro giây, tổng work quản lý ước lượng là bao nhiêu?

**Gợi ý đáp án:**

\[
Q=20\,000/200=100
\]

\[
W_{\mathrm{schedule}}=100\cdot3=300
\]

micro giây công việc quản lý.

**Bài 3.** Một thông điệp có độ trễ cố định \(\alpha=8\) micro giây và dữ liệu 32 KiB được truyền với băng thông hiệu dụng 8 GB/giây. Ước lượng thời gian theo mô hình \(\alpha+\beta s\).

**Gợi ý đáp án:** \(s=32\,768\) byte, nên thời gian truyền dữ liệu xấp xỉ \(32\,768/(8\cdot10^9)=4,10\) micro giây. Tổng khoảng \(8+4,10=12,10\) micro giây.

**Bài 4.** Vì sao dùng một biến atomic chung để đếm kết quả trong vòng lặp lớn có thể kém hơn bộ đếm cục bộ và reduction?

**Gợi ý đáp án:** Atomic chung khiến nhiều luồng tranh chấp cùng địa chỉ và cache line, làm cập nhật bị tuần tự hóa. Bộ đếm cục bộ cho phép cập nhật độc lập; cuối cùng chỉ cần kết hợp \(P\) giá trị bằng reduction. Cần tính thêm chi phí reduction và đồng bộ, đặc biệt khi \(N\) nhỏ.

## Kết luận

Chi phí tạo tác vụ, đồng bộ và truyền dữ liệu có thể làm giảm mạnh lợi ích của song song hóa. Tác vụ quá nhỏ trả overhead lập lịch quá nhiều lần; tác vụ quá lớn làm giảm số việc sẵn sàng và gây mất cân bằng tải. Barrier, lock và atomic bảo đảm thứ tự hoặc tính nguyên tử nhưng có thể tạo điểm chờ và tranh chấp. Truyền dữ liệu chịu cả độ trễ cố định \(\alpha\) lẫn chi phí theo kích thước \(\beta s\), vì vậy gom lô có thể tiết kiệm nhiều lần trả latency. Khi phân tích, cần đưa các overhead nằm trên đường phụ thuộc vào span, các chi phí tiêu thụ tài nguyên vào work, rồi đo riêng từng thành phần trên hệ thống mục tiêu.
