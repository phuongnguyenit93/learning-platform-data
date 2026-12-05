# Định cỡ buffer theo tốc độ producer-consumer

## 1. Vì sao phải định cỡ buffer theo tốc độ?

Trong một pipeline streaming, producer tạo dữ liệu và consumer xử lý dữ liệu. Hai phía thường không chạy cùng tốc độ ở mọi thời điểm. Producer có thể nhận một đợt dữ liệu lớn trong vài giây, trong khi consumer đang ghi xuống đĩa, gửi qua mạng, gọi database hoặc chờ một dịch vụ khác. Buffer nằm giữa hai phía để hấp thụ chênh lệch tạm thời đó.

Buffer quá nhỏ khiến producer thường xuyên phải chờ, pipeline dễ dao động và throughput có thể giảm. Buffer quá lớn giữ nhiều dữ liệu trong heap hoặc bộ nhớ native, làm tăng thời gian chờ, tăng độ trễ khi lỗi và có thể đẩy tiến trình vượt giới hạn bộ nhớ container.

Vì vậy, định cỡ buffer không phải là chọn một con số lớn để tránh đầy hàng đợi. Cần trả lời đồng thời bốn câu hỏi:

1. Producer tạo dữ liệu với tốc độ bao nhiêu và burst kéo dài bao lâu?
2. Consumer có thể xử lý bao nhiêu dữ liệu trong điều kiện bình thường và khi bị chậm?
3. Hệ thống chấp nhận dữ liệu phải chờ trong buffer tối đa bao lâu?
4. Ngân sách bộ nhớ cho toàn bộ buffer, dữ liệu đang xử lý và các bản sao là bao nhiêu?

Buffer hữu hạn chỉ hấp thụ được chênh lệch trong một khoảng thời gian. Nếu producer liên tục nhanh hơn consumer, mọi buffer hữu hạn cuối cùng đều đầy. Khi đó hệ thống phải áp dụng backpressure, từ chối, bỏ bớt, giảm tốc producer hoặc chuyển dữ liệu sang một nơi lưu trữ khác có giới hạn.

Bài học này xây dựng cách tính dung lượng theo tốc độ producer-consumer, thời lượng burst, độ trễ cho phép và ngân sách bộ nhớ. Các công thức là mô hình định cỡ ban đầu; quyết định cuối cùng phải được xác nhận bằng số đo tải thực tế.

## 2. Phân biệt tốc độ, dung lượng và thời gian chờ

Trước khi tính toán, cần thống nhất đơn vị. Không trộn số bản ghi mỗi giây với byte mỗi giây hoặc số buffer với số byte.

Ký hiệu dùng trong bài:

| Ký hiệu | Ý nghĩa | Đơn vị thường dùng |
|---|---|---|
| λ | Tốc độ producer đưa phần tử vào | phần tử/giây |
| μ | Tốc độ consumer lấy và xử lý phần tử | phần tử/giây |
| Rp | Tốc độ producer theo byte | byte/giây |
| Rc | Tốc độ consumer theo byte | byte/giây |
| S | Kích thước trung bình một phần tử | byte/phần tử |
| Q | Số phần tử đang chờ trong queue | phần tử |
| B | Dung lượng buffer theo byte | byte |
| Wq | Thời gian một phần tử chờ trong queue | giây |

Với phần tử có kích thước gần như cố định, có thể ước lượng tốc độ byte bằng:

\[
R_p \approx \lambda \times S
\]

Nếu kích thước phần tử thay đổi nhiều, không nên chỉ nhân tốc độ phần tử với kích thước trung bình rồi coi đó là giới hạn bộ nhớ. Cần theo dõi phân phối kích thước, kích thước tối đa được chấp nhận và số phần tử lớn có thể xuất hiện đồng thời.

Một buffer có dung lượng 1.000 phần tử không nhất thiết tương đương 1 MiB. Nếu mỗi phần tử có thể từ vài trăm byte tới vài MiB, queue theo số lượng phần tử không kiểm soát được chính xác lượng bộ nhớ.

Cũng cần phân biệt:

- **Queue capacity**: số phần tử tối đa có thể chờ.
- **Queue depth**: số phần tử hiện đang chờ.
- **In-flight**: dữ liệu đã được lấy khỏi queue nhưng producer hoặc consumer vẫn đang giữ.
- **Buffer pool capacity**: tổng số buffer được cấp phát hoặc tái sử dụng trong pool.
- **Memory budget**: tổng ngân sách bộ nhớ dành cho queue, buffer đang xử lý, metadata và bản sao.

Dung lượng queue không phải toàn bộ bộ nhớ mà pipeline tiêu thụ. Khi định cỡ, phải tính cả dữ liệu đang nằm ngoài queue.

## 3. Hiểu chênh lệch giữa tốc độ producer và consumer

### 3.1. Trường hợp producer và consumer chạy ổn định

Nếu tốc độ trung bình của producer nhỏ hơn tốc độ consumer, consumer có khả năng xử lý dữ liệu nhanh hơn tốc độ dữ liệu mới đến. Queue có thể dao động nhưng thường có cơ hội trở về mức thấp.

Nếu hai tốc độ gần bằng nhau, một burst nhỏ hoặc một khoảng consumer chậm lại có thể làm queue tăng nhanh. Khi đó chỉ nhìn throughput trung bình trong cả ngày sẽ che mất những thời điểm queue gần đầy.

Nếu tốc độ producer lớn hơn tốc độ consumer trong thời gian dài, backlog tăng liên tục:

\[
\Delta Q = (\lambda - \mu) \times T
\]

Công thức trên áp dụng cho khoảng thời gian T mà hai tốc độ gần như không đổi và λ lớn hơn μ. Nếu tốc độ được đo theo byte/giây, thay λ và μ bằng Rp và Rc để tính lượng byte backlog.

Ví dụ: producer tạo 12.000 bản ghi/giây, consumer xử lý 10.000 bản ghi/giây. Chênh lệch là 2.000 bản ghi/giây. Sau 5 giây, queue tăng thêm khoảng 10.000 bản ghi nếu không có backpressure hoặc giới hạn khác.

Không có dung lượng queue hữu hạn nào giải quyết được chênh lệch kéo dài này. Tăng queue chỉ trì hoãn thời điểm đầy và tăng thời gian dữ liệu phải chờ.

### 3.2. Mô hình backlog theo thời gian

Trong mô hình đơn giản, backlog tại thời điểm t có thể được ước lượng bằng:

\[
Q(t) = \max\left(0,\ Q(0) + \int_0^t (\lambda(u)-\mu(u))\,du\right)
\]

Đây là mô hình dòng dữ liệu liên tục. Hệ thống thực tế xử lý từng phần tử rời rạc, có thể có nhiều consumer, retry, batching, giới hạn queue và thời gian xử lý biến động. Dù vậy, công thức giúp hiểu điều gì làm queue tăng: lượng dữ liệu đến nhiều hơn lượng dữ liệu được xử lý.

Với dữ liệu theo byte, dùng tốc độ byte đến và byte được xử lý:

\[
B_{\text{backlog}}(t) =
\max\left(0,\ B(0) + \int_0^t (R_p(u)-R_c(u))\,du\right)
\]

Khi định cỡ cho burst, hãy tính phần backlog lớn nhất trong khoảng burst và cả thời gian queue cần để trở về mức bình thường.

### 3.3. Burst khác với tải cao kéo dài

Burst là giai đoạn ngắn mà tốc độ đến cao hơn tốc độ xử lý, sau đó hệ thống có thời gian tiêu thụ phần backlog đã tạo ra.

Ví dụ:

- Producer tăng lên 15.000 bản ghi/giây trong 4 giây.
- Consumer xử lý ổn định 11.000 bản ghi/giây.
- Sau burst, producer giảm xuống 8.000 bản ghi/giây.

Trong 4 giây burst, queue tăng khoảng:

\[
(15.000 - 11.000) \times 4 = 16.000
\]

Sau burst, consumer nhanh hơn producer 3.000 bản ghi/giây. Nếu không có burst mới, cần khoảng:

\[
16.000 / 3.000 \approx 5,33\ \text{giây}
\]

để tiêu thụ phần backlog tăng thêm.

Nếu burst tiếp theo tới trước khi queue kịp giảm, backlog có thể cộng dồn qua nhiều chu kỳ. Do đó, phải đo cả khoảng cách giữa các burst và thời gian drain, không chỉ thời lượng của một burst đơn lẻ.

## 4. Công thức định cỡ theo thời lượng burst

### 4.1. Buffer cần để hấp thụ một burst

Giả sử producer chạy ở tốc độ λp trong thời gian T, còn consumer duy trì tốc độ μc. Dung lượng bổ sung cần để hấp thụ burst là:

\[
Q_{\text{burst}} =
\max(0,\lambda_p-\mu_c)\times T
\]

Nếu queue đã có Q0 phần tử trước burst, dung lượng cần thiết ít nhất là:

\[
Q_{\text{capacity}} \ge Q_0 + Q_{\text{burst}}
\]

Đây là mức tối thiểu theo mô hình. Trong production cần thêm phần dự phòng cho dao động tốc độ, kích thước phần tử, thời gian scheduling và sai số đo.

Ví dụ:

- Tốc độ producer trong burst: 20.000 bản ghi/giây.
- Tốc độ consumer có thể duy trì trong burst: 14.000 bản ghi/giây.
- Burst kéo dài: 3 giây.
- Queue đã có sẵn: 2.000 bản ghi.

Backlog mới tăng khoảng 18.000 bản ghi. Queue cần chứa ít nhất 20.000 bản ghi trong tình huống này, chưa tính headroom.

Nếu chọn headroom minh họa 25%, dung lượng tính được là 25.000 bản ghi. Mức 25% không phải hằng số bắt buộc; phải chọn dựa trên độ biến động và ngân sách bộ nhớ thực tế.

### 4.2. Khi consumer có thể dừng hoàn toàn

Một số sự cố làm consumer tạm thời không xử lý được dữ liệu: dịch vụ downstream mất kết nối, đĩa chậm, database bị giới hạn tải hoặc consumer phải khởi động lại.

Nếu consumer dừng trong T giây, μ bằng 0 trong khoảng đó. Dung lượng bổ sung theo byte xấp xỉ:

\[
B_{\text{stall}} = R_p \times T
\]

Ví dụ, producer đưa vào 24 MiB/giây và consumer có thể dừng 2 giây. Buffer phải hấp thụ khoảng 48 MiB dữ liệu mới, chưa tính queue tồn tại trước khi dừng và phần overhead.

Cần thận trọng khi thiết kế để hấp thụ một lần consumer dừng dài. Nếu downstream bị lỗi kéo dài hàng phút, cố giữ mọi dữ liệu trong heap có thể khiến chính ứng dụng hết bộ nhớ. Khi yêu cầu nghiệp vụ là không mất dữ liệu, cân nhắc durable queue hoặc log lưu trữ có giới hạn thay vì biến heap thành hàng đợi vô hạn.

### 4.3. Dùng tốc độ byte khi kích thước phần tử biến động

Với streaming payload, kích thước phần tử có thể khác nhau đáng kể. Hãy tính backlog bằng byte:

\[
B_{\text{burst}} =
\max(0,R_p-R_c)\times T
\]

Ví dụ:

- Producer nhận 60 MiB/giây trong burst.
- Consumer xử lý 42 MiB/giây.
- Burst kéo dài 2,5 giây.

Backlog mới tăng khoảng:

\[
(60-42)\times 2,5 = 45\ \text{MiB}
\]

Nếu queue đã chứa 20 MiB, đỉnh backlog ước lượng là 65 MiB. Với headroom 20% để minh họa, ngân sách queue có thể cần khoảng 78 MiB. Cần tính lại bằng tốc độ byte và kích thước payload thực tế nếu có nén, giải nén hoặc nhiều bản sao.

## 5. Định cỡ theo giới hạn độ trễ

Buffer không chỉ giữ dữ liệu; nó còn quyết định dữ liệu phải chờ bao lâu trước khi được xử lý.

### 5.1. Thời gian chờ xấp xỉ từ queue depth

Với queue FIFO và consumer xử lý đều ở tốc độ μ phần tử/giây, nếu có Q phần tử đang chờ thì thời gian để xử lý hết phần backlog đó xấp xỉ:

\[
W_q \approx \frac{Q}{\mu}
\]

Nếu consumer xử lý 5.000 phần tử/giây và queue có 10.000 phần tử, riêng thời gian drain queue xấp xỉ 2 giây, chưa tính thời gian xử lý phần tử đang in-flight và biến động service time.

Từ giới hạn thời gian chờ Wmax, có thể suy ra một giới hạn queue gần đúng:

\[
Q_{\text{latency}} \le \mu_{\min}\times W_{\max}
\]

Dùng tốc độ consumer thận trọng trong giai đoạn cần bảo vệ, không dùng peak throughput lý tưởng. Công thức giả định FIFO, một luồng xử lý tương đương và tốc độ service tương đối ổn định. Với nhiều consumer hoặc xử lý song song, cần đo thực tế vì thứ tự hoàn thành và thời gian xử lý từng phần tử có thể khác nhau.

### 5.2. Little's Law để kiểm tra queue đang vận hành

Định luật Little mô tả quan hệ giữa số lượng trung bình, throughput và thời gian trung bình trong một hệ thống ổn định:

\[
L = \lambda \times W
\]

Trong đó L là số phần tử trung bình trong hệ thống, λ là throughput thực tế và W là thời gian trung bình một phần tử ở trong hệ thống. Khi áp dụng cho riêng queue, dùng throughput rời queue và thời gian chờ trong queue tương ứng.

Ví dụ, consumer xử lý 4.000 bản ghi/giây và thời gian chờ trung bình trong queue là 0,25 giây. Queue depth trung bình theo Little's Law xấp xỉ 1.000 bản ghi.

Little's Law giúp kiểm tra tính nhất quán giữa metric queue depth, throughput và latency. Nó mô tả giá trị trung bình trong hệ thống ổn định; không dùng trực tiếp để suy ra dung lượng đỉnh cần cho burst hoặc tình huống downstream ngừng hoạt động.

### 5.3. Không tăng queue để che giấu latency

Nếu queue thường xuyên đầy và thời gian chờ tăng vượt SLO, tăng capacity có thể làm metric đầy queue giảm tạm thời nhưng khiến dữ liệu chờ lâu hơn và tiêu thụ thêm bộ nhớ.

Hãy xác định mục tiêu chính:

- Nếu cần hấp thụ burst ngắn, tính dung lượng theo tốc độ chênh lệch và thời lượng burst.
- Nếu cần giới hạn độ trễ, đặt giới hạn queue theo thời gian chờ cho phép.
- Nếu cần bảo vệ heap, đặt giới hạn byte và số buffer đang tồn tại.
- Nếu downstream không đủ năng lực trong thời gian dài, giải quyết throughput hoặc áp dụng chính sách overload.

Một queue đầy nhanh đôi khi là tín hiệu tốt: nó cho biết hệ thống đang chịu tải vượt khả năng xử lý. Tín hiệu đó chỉ hữu ích nếu ứng dụng phản ứng bằng backpressure hoặc từ chối có kiểm soát.

## 6. Tính ngân sách bộ nhớ thực tế

### 6.1. Từ số phần tử sang byte

Nếu mỗi phần tử có kích thước cố định S và queue chứa tối đa Q phần tử:

\[
M_{\text{payload}} \approx Q \times S
\]

Ví dụ, queue có 4.096 chunk, mỗi chunk 64 KiB:

\[
4.096 \times 64\ \text{KiB} = 256\ \text{MiB}
\]

Đây chỉ là payload. Bộ nhớ thực tế còn gồm object wrapper, tham chiếu, node hoặc mảng nội bộ của queue, metadata, buffer đang được producer/consumer giữ và các bản sao trung gian.

Nếu dùng queue chứa object thay vì mảng byte trực tiếp, mỗi entry có thể giữ một object graph lớn hơn kích thước payload. Dùng heap profiler để xác nhận retained size thay vì chỉ cộng kích thước byte của nội dung.

### 6.2. Tổng bộ nhớ của một pipeline

Một mô hình ngân sách đơn giản:

\[
M_{\text{total}} =
M_{\text{queued}} +
M_{\text{producer}} +
M_{\text{consumer}} +
M_{\text{pool}} +
M_{\text{copies}} +
M_{\text{overhead}}
\]

Trong đó:

- Mqueued: dữ liệu đang chờ trong queue.
- Mproducer: buffer producer đang điền hoặc chuẩn bị gửi.
- Mconsumer: buffer consumer đã lấy ra và đang xử lý.
- Mpool: buffer được pool giữ sẵn để tái sử dụng.
- Mcopies: dữ liệu tạm trong quá trình mã hóa, nén, giải nén, chuyển đổi hoặc ghi.
- Moverhead: object, metadata, index, queue entry và cấu trúc quản lý.

Một buffer đã được lấy khỏi queue nhưng chưa xử lý xong vẫn chiếm bộ nhớ. Một buffer được trả về pool có thể vẫn chiếm bộ nhớ vì pool giữ nó để tái sử dụng. Do đó, queue depth bằng 0 không có nghĩa pipeline không còn tiêu thụ bộ nhớ.

### 6.3. Nhiều pipeline hoặc partition

Nếu mỗi partition có queue riêng, tổng bộ nhớ tăng theo số partition:

\[
M_{\text{queues}} \approx
N_{\text{partitions}} \times Q_{\text{per-partition}} \times S
\]

Ví dụ, 12 partition, mỗi partition có queue 32 MiB sẽ dành khoảng 384 MiB chỉ cho payload queue. Chưa tính buffer pool, in-flight và bản sao.

Cần kiểm tra cả giới hạn toàn tiến trình và giới hạn từng pipeline. Một partition nóng có thể dùng hết capacity của riêng nó trong khi partition khác còn trống. Một giới hạn toàn cục giúp bảo vệ heap nhưng có thể khiến các pipeline tranh chấp; giới hạn riêng giúp cô lập nhưng tổng dung lượng phải được tính cộng dồn.

### 6.4. Heap buffer và direct buffer

Buffer trên heap được quản lý cùng vòng đời object Java. Direct buffer lưu payload ngoài heap Java và có thể giảm một số bước sao chép khi làm I/O, tùy API và driver. Direct buffer vẫn tiêu thụ bộ nhớ tiến trình và container.

Khi dùng direct buffer, theo dõi thêm:

- Tổng dung lượng direct buffer và số buffer được tạo.
- Giới hạn bộ nhớ direct của JVM.
- RSS và memory usage của container.
- Tốc độ cấp phát và thu hồi direct buffer.
- Buffer pool có giữ lại vùng nhớ lâu hơn dự kiến hay không.

Không được coi direct memory là bộ nhớ miễn phí vì không xuất hiện đầy đủ trong heap histogram. Một ứng dụng có heap còn thấp vẫn có thể vượt giới hạn memory container do direct memory, native allocation, thread stack và các thành phần ngoài heap khác.

## 7. Chọn kích thước chunk và số lượng buffer

### 7.1. Chunk lớn và chunk nhỏ có trade-off khác nhau

Chunk lớn có thể giảm số lần gọi API, số object, số lần chuyển giao và overhead trên mỗi byte. Tuy nhiên, mỗi chunk giữ nhiều bộ nhớ hơn, có thể làm tăng độ trễ trước khi chunk đủ dữ liệu để gửi và gây lãng phí khi payload thường ngắn.

Chunk nhỏ giúp dữ liệu được chuyển đi sớm hơn và giới hạn lượng dữ liệu giữ trên mỗi phần tử. Đổi lại, số lần gọi, số entry queue và overhead scheduling có thể tăng.

Không có một kích thước chunk tối ưu cho mọi workload. Hãy thử vài mức phù hợp với kích thước payload và I/O thực tế, sau đó đo throughput, latency, allocation, CPU và bộ nhớ.

### 7.2. Tính số buffer từ ngân sách

Nếu mỗi buffer có dung lượng cố định C byte và phần ngân sách dành cho pool là Mpool, số buffer tối đa theo lý thuyết:

\[
N_{\text{buffers}} =
\left\lfloor\frac{M_{\text{pool}}}{C}\right\rfloor
\]

Ví dụ, ngân sách pool là 48 MiB và mỗi buffer 64 KiB:

\[
48\ \text{MiB} / 64\ \text{KiB} = 768\ \text{buffers}
\]

Không nên dùng toàn bộ 768 buffer làm queue capacity. Cần dành một phần cho buffer producer đang ghi, consumer đang đọc, I/O đang chờ và phần dự phòng. Queue capacity thực tế phải thấp hơn tổng số buffer mà pool quản lý.

### 7.3. Buffer cố định và payload có kích thước biến động

Với chunk có giới hạn tối đa cố định, queue theo số lượng phần tử dễ tính toán: capacity nhân với kích thước tối đa của chunk.

Với payload biến động, queue giới hạn số phần tử có thể vẫn vượt ngân sách byte. Có thể áp dụng một trong các cách:

- Chia payload thành chunk có kích thước tối đa thống nhất.
- Dùng byte budget: mỗi phần tử phải đặt trước số byte tương ứng trước khi được đưa vào queue và trả ngân sách sau khi xử lý.
- Tách nhóm payload nhỏ và lớn với capacity riêng.
- Từ chối payload vượt kích thước tối đa.
- Dùng durable storage cho payload lớn cần giữ lâu.

Không chỉ dùng kích thước trung bình để bảo vệ giới hạn cứng. Nếu một payload lớn có thể chiếm 20 MiB, hãy kiểm tra số payload lớn có thể tồn tại đồng thời và cách giới hạn chúng.

### 7.4. Tính cả dữ liệu được nhân bản

Một số pipeline giữ cùng dữ liệu ở nhiều dạng:

1. Payload đầu vào.
2. Buffer sau giải mã hoặc giải nén.
3. Buffer đã chuẩn hóa.
4. Buffer đầu ra sau mã hóa hoặc nén.
5. ByteBuffer view hoặc slice vẫn tham chiếu tới vùng nhớ gốc.

Một view có thể không sao chép payload nhưng vẫn giữ vùng nhớ gốc sống lâu. Ngược lại, thao tác copy tạo thêm một vùng nhớ riêng. Khi định cỡ, hãy phân biệt số tham chiếu với số vùng nhớ thực sự được cấp phát.

Với buffer reference-counted như ByteBuf của Netty, một reference còn sống có thể giữ toàn bộ vùng nhớ được quản lý. Chỉ trả buffer về pool hoặc giải phóng khi mọi nơi sử dụng đã hoàn tất. Nếu consumer giữ buffer lâu hơn thời gian xử lý dự kiến, số buffer khả dụng giảm và pool có thể cạn dù queue depth thấp.

## 8. Backpressure khi buffer gần đầy

### 8.1. Buffer hữu hạn cần một chính sách khi đầy

Khi queue đạt capacity, producer phải có hành vi xác định. Các lựa chọn thường gặp:

| Chính sách | Hành vi | Phù hợp khi |
|---|---|---|
| Block producer | Producer chờ tới khi consumer giải phóng chỗ | Producer có thể chờ an toàn |
| Async backpressure | Producer chỉ phát tiếp khi consumer yêu cầu hoặc có demand | Pipeline bất đồng bộ/reactive |
| Reject | Từ chối phần tử mới và trả lỗi | Request có thể retry hoặc caller xử lý overload |
| Drop | Bỏ phần tử theo chính sách | Dữ liệu có thể mất, ví dụ telemetry lấy mẫu |
| Shed load | Giảm hoặc từ chối một phần tải đầu vào | Cần bảo vệ dịch vụ khỏi quá tải |
| Spill to disk | Chuyển dữ liệu sang vùng lưu trữ bền vững có giới hạn | Cần giữ dữ liệu lâu hơn khả năng heap |

Chính sách phải phù hợp với ngữ nghĩa dữ liệu. Không được âm thầm drop lệnh thanh toán hoặc bản ghi nghiệp vụ nếu hệ thống yêu cầu không mất dữ liệu. Ngược lại, cố giữ mọi mẫu telemetry có thể làm pipeline logging ảnh hưởng tới ứng dụng chính.

### 8.2. Blocking có thể gây nghẽn nếu đặt sai chỗ

Một queue blocking giúp producer tự chậm lại khi consumer không theo kịp. Tuy nhiên, không nên chặn event loop, UI thread, thread phục vụ callback mạng hoặc một thread đang giữ lock mà consumer cần.

Nếu producer bị block trong cùng executor với consumer và mọi worker đều bị producer chiếm giữ, consumer có thể không còn thread để chạy và queue không bao giờ được giải phóng. Đây là một dạng starvation/deadlock do thiết kế executor.

Với event-driven hoặc reactive pipeline, ưu tiên tín hiệu demand/asynchronous backpressure thay vì gọi phương thức blocking trên event loop. Với virtual thread, blocking có thể thuận tiện hơn nhưng vẫn phải giới hạn số tác vụ, số kết nối và bộ nhớ giữ trong lúc chờ.

### 8.3. High watermark và low watermark

Có thể dùng hai ngưỡng để điều khiển tải:

- Khi occupancy vượt high watermark, yêu cầu producer giảm tốc hoặc tạm ngừng.
- Khi occupancy xuống dưới low watermark, cho phép producer tiếp tục.

Ví dụ minh họa: high watermark 80%, low watermark 50%. Hai ngưỡng khác nhau tạo hysteresis, tránh trạng thái bật/tắt liên tục khi queue dao động quanh một ngưỡng.

Không chọn ngưỡng chỉ dựa trên phần trăm. Cần tính số byte còn lại, thời gian phản ứng của producer và tốc độ tăng queue. Nếu queue tăng 10 MiB mỗi giây và producer mất 3 giây mới giảm tốc, khi đạt high watermark phải còn đủ 30 MiB headroom cùng phần dự phòng.

### 8.4. Backpressure phải truyền tới nguồn tạo dữ liệu

Nếu producer chỉ là một thread đọc file, nó có thể dừng đọc khi queue đầy. Nếu producer nhận sự kiện từ broker, cần dùng cơ chế pause/resume, giới hạn prefetch hoặc điều chỉnh số message chưa acknowledge. Nếu producer là thiết bị không thể dừng, phải có chính sách drop, sampling hoặc lưu trữ ngoài tiến trình.

Chặn một tầng trung gian mà không giảm tốc nguồn đầu vào chỉ làm dữ liệu tích tụ ở tầng trước đó. Hãy theo dõi toàn bộ chuỗi queue, không chỉ queue cuối cùng.

## 9. Ví dụ Java với bounded queue

Ví dụ sau dùng queue chứa các chunk ByteBuffer có dung lượng cố định. Queue capacity giới hạn số chunk đang chờ; producer phải chờ nếu queue đầy. Producer chuyển quyền sở hữu chunk cho consumer sau khi đưa vào queue và không sửa nội dung nữa.

    final int chunkSize = 64 * 1024;
    final int queueCapacity = 256;

    BlockingQueue<ByteBuffer> queue =
        new ArrayBlockingQueue<>(queueCapacity);

    void produce(InputStream input) throws Exception {
        while (true) {
            ByteBuffer chunk = acquireChunk(chunkSize);

            int count = readInto(input, chunk);
            if (count < 0) {
                recycleChunk(chunk);
                break;
            }

            chunk.flip();

            // put sẽ chờ khi queue đầy.
            // Sau khi put thành công, consumer sở hữu chunk.
            queue.put(chunk);
        }
    }

    void consume(OutputStream output) throws Exception {
        while (true) {
            ByteBuffer chunk = queue.take();

            try {
                writeChunk(output, chunk);
            } finally {
                // Chỉ recycle sau khi consumer đã xử lý xong.
                recycleChunk(chunk);
            }
        }
    }

Các hàm acquireChunk, readInto, writeChunk và recycleChunk là phần tích hợp với nguồn dữ liệu và buffer pool của ứng dụng; ví dụ tập trung vào giới hạn queue và chuyển quyền sở hữu. Mã production cần bổ sung cơ chế báo kết thúc, truyền exception giữa producer và consumer, hủy pipeline, đóng InputStream/OutputStream và giải phóng chunk nếu put bị interrupt hoặc thất bại.

Với chunk 64 KiB và queue capacity 256, payload tối đa đang chờ trong queue là:

\[
64\ \text{KiB} \times 256 = 16\ \text{MiB}
\]

Tuy nhiên, producer có thể đang giữ một chunk khác để ghi và consumer có thể đang giữ một chunk đã lấy ra. Nếu buffer pool cấp đúng một chunk cho mỗi queue entry cộng với các vùng làm việc, số buffer được cấp phát cần lớn hơn 256. Hãy đưa các buffer ngoài queue vào ngân sách.

Không gọi recycleChunk trước khi consumer hoàn tất ghi. Nếu chunk được tái sử dụng trong khi OutputStream hoặc tác vụ bất đồng bộ vẫn đọc dữ liệu, nội dung có thể bị ghi sai hoặc bị thay đổi giữa chừng.

### 9.1. Khi put bị interrupt

Nếu producer bị interrupt trong lúc chờ queue có chỗ, put có thể ném InterruptedException. Producer vẫn sở hữu chunk vì chuyển giao chưa hoàn tất; phải recycle hoặc giải phóng chunk trong nhánh lỗi.

Ví dụ về cấu trúc xử lý:

    ByteBuffer chunk = acquireChunk(chunkSize);
    boolean transferred = false;

    try {
        fillChunk(chunk);
        chunk.flip();
        queue.put(chunk);
        transferred = true;
    } finally {
        if (!transferred) {
            recycleChunk(chunk);
        }
    }

Sau khi put thành công, consumer chịu trách nhiệm recycle. Không để cả producer và consumer cùng giải phóng một chunk. Nếu dùng reference counting, mỗi lần retain phải có một release tương ứng và không được truy cập buffer sau khi đã release.

### 9.2. Queue theo byte thay vì theo số phần tử

Nếu chunk không có kích thước cố định, hãy giới hạn tổng byte. Một thiết kế có thể dùng semaphore hoặc bộ cấp phát ngân sách:

1. Producer xác định số byte sẽ đưa vào queue.
2. Producer đặt trước đúng lượng byte từ byte budget.
3. Nếu không đủ ngân sách, producer chờ, reject hoặc drop theo chính sách.
4. Sau khi consumer xử lý và giải phóng payload, byte budget được trả lại.
5. Khi thao tác bị hủy hoặc enqueue thất bại, producer phải trả lại phần ngân sách đã đặt trước.

Byte budget phải tính cả payload còn nằm trong queue và payload đã dequeue nhưng vẫn đang được xử lý nếu mục tiêu là giới hạn tổng bộ nhớ. Nếu chỉ trả permit khi dequeue, consumer có thể giữ nhiều buffer ngoài queue và tổng bộ nhớ vẫn vượt giới hạn.

## 10. Ví dụ tính toán từ dữ liệu đo

Một dịch vụ nhận sự kiện theo batch. Số liệu thử tải cho thấy:

- Producer bình thường: 7.000 sự kiện/giây.
- Producer trong burst: 18.000 sự kiện/giây.
- Burst thường kéo dài tối đa 2,5 giây.
- Consumer có thể xử lý tối thiểu 12.000 sự kiện/giây trong giai đoạn burst.
- Queue hiện có khoảng 1.500 sự kiện trước khi burst bắt đầu.
- Kích thước payload p95 là 2 KiB; kích thước tối đa được chấp nhận là 8 KiB.
- SLO thời gian chờ trong queue là 1 giây.

### 10.1. Tính backlog do burst

Chênh lệch tốc độ là 6.000 sự kiện/giây. Trong 2,5 giây:

\[
Q_{\text{burst}} = 6.000 \times 2,5 = 15.000
\]

Cộng queue ban đầu:

\[
Q_{\text{peak}} \approx 1.500 + 15.000 = 16.500
\]

Nếu chọn headroom 20% theo kết quả kiểm thử, capacity dự kiến:

\[
16.500 \times 1,2 = 19.800
\]

Có thể làm tròn lên 20.000 phần tử nếu ngân sách bộ nhớ cho phép.

### 10.2. Kiểm tra giới hạn độ trễ

Với tốc độ consumer thận trọng 12.000 sự kiện/giây và SLO queue wait 1 giây:

\[
Q_{\text{latency}} \le 12.000 \times 1 = 12.000
\]

Capacity 20.000 có thể hấp thụ burst nhưng cho phép backlog lớn hơn giới hạn độ trễ mong muốn. Điều đó cho thấy hai mục tiêu đang xung đột: hấp thụ toàn bộ burst và giữ thời gian chờ dưới một giây không thể đồng thời được bảo đảm bằng queue này nếu producer không giảm tốc.

Có thể chọn một trong các cách:

- Dùng backpressure để giảm tốc producer trước khi queue vượt 12.000.
- Chấp nhận từ chối hoặc drop một phần dữ liệu nếu nghiệp vụ cho phép.
- Tăng throughput consumer.
- Tách workload thành nhiều consumer độc lập nếu xử lý song song an toàn.
- Chấp nhận SLO latency lớn hơn nếu nghiệp vụ cho phép.

Không tự động chọn 20.000 chỉ vì công thức burst cho ra con số đó. Công thức giúp thấy nhu cầu bộ nhớ, còn SLO quyết định lượng backlog mà hệ thống nên cho phép tồn tại.

### 10.3. Kiểm tra ngân sách byte

Nếu 20.000 phần tử đều có payload tối đa 8 KiB:

\[
20.000 \times 8\ \text{KiB} \approx 156,25\ \text{MiB}
\]

Nếu dùng p95 2 KiB để ước lượng tải thông thường:

\[
20.000 \times 2\ \text{KiB} \approx 39,1\ \text{MiB}
\]

Không thể dùng con số p95 để bảo đảm giới hạn cứng. Cần có giới hạn payload tối đa hoặc byte budget để kiểm soát trường hợp phần lớn phần tử đều lớn. Cộng thêm buffer producer/consumer, object overhead, queue metadata và bản sao, bộ nhớ thực tế sẽ cao hơn payload.

### 10.4. Kiểm tra khả năng drain

Sau burst, producer trở về 7.000 sự kiện/giây trong khi consumer xử lý 12.000. Tốc độ drain backlog là 5.000 sự kiện/giây. Với 15.000 sự kiện tăng thêm, thời gian drain xấp xỉ 3 giây.

Nếu burst tiếp theo xảy ra sau 2 giây, queue vẫn còn khoảng 5.000 sự kiện backlog từ burst trước. Vì thế, phải xem chu kỳ burst và thời gian phục hồi cùng nhau. Một hệ thống có thể vượt qua từng burst riêng lẻ nhưng vẫn đầy sau nhiều burst liên tiếp.

## 11. Buffering trong streaming và I/O

### 11.1. Không buffer toàn bộ nội dung nếu không cần

Một lỗi thường gặp là đọc toàn bộ file hoặc response vào một mảng byte rồi mới gửi đi. Cách này làm bộ nhớ tỷ lệ với kích thước toàn bộ nội dung và khiến consumer chỉ bắt đầu xử lý sau khi producer hoàn tất.

Streaming theo chunk cho phép producer và consumer làm việc đồng thời. Bộ nhớ chủ yếu tỷ lệ với số chunk đang chờ và đang xử lý, thay vì tổng kích thước file hoặc response.

Chọn chunk đủ lớn để tránh overhead quá nhiều nhưng đủ nhỏ để giới hạn latency và memory. Với payload lớn, giới hạn tổng byte in-flight quan trọng hơn việc chọn một chunk đơn lẻ thật lớn.

### 11.2. Flush theo kích thước và thời gian

Nếu producer chỉ gửi chunk khi đủ 1 MiB, dữ liệu có thể phải chờ lâu khi tốc độ đến thấp. Nếu gửi mỗi 1 KiB, overhead gọi I/O và framing có thể tăng.

Một chiến lược thường dùng là flush khi đạt một trong hai điều kiện:

- Chunk đạt ngưỡng kích thước.
- Thời gian chờ kể từ lần gửi trước vượt một ngưỡng tối đa.

Cần đo cả throughput và thời gian từ lúc phần tử được tạo tới lúc được gửi. Tối ưu throughput bằng cách gom batch quá lớn có thể làm tăng latency.

### 11.3. Nén và giải nén

Nếu producer nén dữ liệu trước khi enqueue, queue có thể chứa payload nhỏ hơn nhưng consumer phải giải nén và có thể tạo buffer lớn hơn nhiều. Nếu consumer giải nén toàn bộ nội dung trước khi xử lý, kích thước dữ liệu sau giải nén mới là phần cần đưa vào memory budget.

Theo dõi riêng byte trước nén, byte sau nén và byte in-flight. Đặt giới hạn kích thước sau giải nén để tránh một payload nén nhỏ tạo ra vùng nhớ rất lớn.

### 11.4. ByteBuffer view và vùng nhớ gốc

ByteBuffer.slice() hoặc duplicate() tạo view với trạng thái position/limit riêng nhưng thường cùng tham chiếu tới vùng nhớ nền. Một view nhỏ có thể giữ toàn bộ buffer lớn còn sống.

Nếu một chunk nhỏ được giữ lâu sau khi lấy từ buffer lớn, vùng nhớ gốc có thể không được giải phóng. Khi chia sẻ view giữa nhiều tác vụ, phải tính vòng đời của vùng nhớ gốc, không chỉ số byte mà view đang hiển thị.

Nếu cần tách vòng đời, có thể copy phần dữ liệu nhỏ sang buffer riêng có kích thước phù hợp. Việc copy làm tăng allocation và băng thông bộ nhớ, nên chỉ thực hiện khi lợi ích về vòng đời hoặc giới hạn bộ nhớ lớn hơn chi phí.

## 12. Quyền sở hữu và vòng đời buffer

Định cỡ đúng vẫn chưa đủ nếu buffer được giữ quá lâu hoặc giải phóng sai thời điểm.

Với buffer thông thường, xác định rõ:

- Ai cấp phát hoặc mượn buffer.
- Ai được phép ghi dữ liệu.
- Thời điểm chuyển quyền sở hữu cho consumer.
- Consumer hoàn tất lúc nào.
- Ai trả buffer về pool hoặc giải phóng nó khi xử lý thất bại.

Với buffer reference-counted, mỗi tham chiếu bổ sung phải có vòng đời rõ ràng. Nếu một tác vụ bất đồng bộ giữ buffer sau khi hàm gọi trả về, tác vụ đó phải giữ quyền sở hữu hợp lệ tới khi hoàn tất. Không release buffer ngay sau khi submit callback nếu callback vẫn cần đọc nó.

Các lỗi thường gặp:

- Double release: giải phóng cùng một quyền sở hữu nhiều lần.
- Use after release: tiếp tục đọc hoặc ghi sau khi buffer đã được trả về pool.
- Leak: một nhánh exception hoặc cancellation không release.
- Retain không cân bằng: tăng reference count nhưng không release tương ứng.
- Giữ buffer ngoài queue quá lâu: queue trông rỗng nhưng pool đã cạn.

Theo dõi số buffer đang được mượn, số buffer có thể tái sử dụng, thời gian giữ buffer và số lần release lỗi. Không chỉ quan sát queue depth.

## 13. Metrics để điều chỉnh capacity

Một pipeline tốt nên theo dõi cả tốc độ, backlog, thời gian chờ và bộ nhớ.

| Nhóm | Metric | Cách sử dụng |
|---|---|---|
| Producer | Items/s, bytes/s, burst duration | Xác định tốc độ đến và thời lượng chênh lệch |
| Consumer | Items/s, bytes/s, service time | Xác định năng lực xử lý thực tế |
| Queue | Depth, capacity, occupancy ratio | Phát hiện queue tăng và thời điểm gần đầy |
| Queue latency | Age của phần tử cũ nhất, wait time p50/p95/p99 | Kiểm tra SLO thời gian chờ |
| Backpressure | Thời gian producer bị block, số lần pause/resume | Xem producer có bị điều tiết quá thường xuyên |
| Overload | Reject, drop, timeout, spill count | Đo cách hệ thống xử lý khi đầy |
| Memory | Heap, direct memory, pool allocated/in-use | So sánh dung lượng thực với ngân sách |
| Ownership | Buffer mượn, trả, release lỗi, thời gian giữ | Tìm buffer bị giữ lâu hoặc leak |
| Recovery | Queue drain time sau burst | Xem hệ thống có phục hồi trước burst tiếp theo |

Nên đo queue depth cả theo số phần tử và byte nếu kích thước phần tử thay đổi. Occupancy ratio giúp cảnh báo sớm, còn queue age cho biết dữ liệu đã chờ lâu đến mức nào.

Một queue có depth 90% nhưng phần tử nhỏ có thể khác đáng kể với queue 50% chứa payload lớn. Tương tự, queue depth thấp không bảo đảm bộ nhớ thấp nếu nhiều buffer đang nằm trong consumer hoặc buffer pool.

### 13.1. Cảnh báo theo xu hướng

Cảnh báo chỉ khi queue đạt 100% thường quá muộn. Có thể cảnh báo khi:

- Occupancy vượt ngưỡng cao trong một khoảng thời gian.
- Queue age tiến gần giới hạn latency.
- Tốc độ producer cao hơn consumer liên tục.
- Producer bị block hoặc reject tăng đột ngột.
- Pool không còn buffer khả dụng.
- Queue không giảm sau khi burst kết thúc.

Ngưỡng nên dựa trên tốc độ tăng backlog và thời gian cần để producer phản ứng. Nếu queue còn 20 MiB trống nhưng backlog tăng 10 MiB/giây, chỉ còn khoảng 2 giây trước khi đầy.

## 14. Quy trình định cỡ trong thực tế

Có thể thực hiện theo trình tự sau:

1. **Xác định đơn vị dữ liệu**: phần tử, record, message, byte hay chunk.
2. **Đo producer**: tốc độ trung bình, peak, phân phối burst và kích thước payload.
3. **Đo consumer**: throughput tối thiểu có thể duy trì, service time và hành vi khi downstream chậm.
4. **Xác định kịch bản**: burst ngắn, consumer stall, nhiều burst liên tiếp, retry hoặc tải đồng thời nhiều partition.
5. **Tính backlog**: tích phân chênh lệch tốc độ đến và xử lý trong từng kịch bản.
6. **Đặt giới hạn latency**: suy ra queue depth tối đa phù hợp với thời gian chờ cho phép.
7. **Đặt memory budget**: cộng queued, producer-held, consumer-held, pool, copies và overhead.
8. **Chọn chunk size**: cân bằng overhead, latency và số object.
9. **Chọn queue capacity**: không vượt giới hạn nhỏ nhất trong các ràng buộc backlog, latency và memory.
10. **Chọn chính sách khi đầy**: block, async backpressure, reject, drop hoặc spill.
11. **Kiểm thử tải**: chạy burst và downstream slowdown với payload đại diện, quan sát peak memory và thời gian drain.
12. **Điều chỉnh theo số đo**: thay đổi một yếu tố mỗi lần và xác nhận không vi phạm SLO.

Một cách nhìn hữu ích là so sánh dung lượng cần để hấp thụ burst với các giới hạn cứng:

\[
Q_{\text{burst}} \le Q_{\text{chosen}} \le
\min(Q_{\text{memory}},Q_{\text{latency}})
\]

Qburst là backlog cần chứa để hấp thụ trọn burst mà không điều tiết producer. Qmemory là giới hạn do ngân sách byte quy đổi sang số phần tử; Qlatency là giới hạn do thời gian chờ. Nếu Qburst lớn hơn giới hạn nhỏ nhất trong Qmemory và Qlatency, không tồn tại capacity nào vừa hấp thụ trọn burst vừa đáp ứng cả hai ràng buộc. Khi đó phải điều tiết producer, tăng năng lực consumer, thay đổi SLO hoặc dùng chính sách overload; không được âm thầm vượt memory budget.

## 15. Kiểm thử tải và tình huống lỗi

### 15.1. Thử burst có kiểm soát

Tạo tải với tốc độ producer tăng theo các mức, giữ mỗi mức trong một khoảng thời gian xác định rồi giảm về mức bình thường. Ghi lại queue depth, byte backlog, latency và memory.

Kiểm tra:

- Queue có đạt đỉnh gần dự báo không?
- Sau burst, queue có drain về mức nền không?
- Có burst tiếp theo trước khi queue drain xong không?
- Producer có bị block đúng thời điểm không?
- Latency có vượt SLO dù queue chưa đầy không?

### 15.2. Làm chậm hoặc dừng consumer

Giảm tốc consumer hoặc tạm dừng consumer trong thời gian ngắn để mô phỏng downstream chậm. Không chỉ thử một kịch bản lý tưởng; hãy thử nhiều thời lượng stall và xác nhận queue không vượt giới hạn.

Nếu consumer không phục hồi, hệ thống phải chuyển sang reject, drop hoặc durable spill theo chính sách. Không để hàng đợi tiếp tục tăng vô hạn.

### 15.3. Hủy và lỗi giữa chừng

Hủy producer khi đang chờ queue, hủy consumer khi đang giữ buffer và ném exception giữa quá trình xử lý. Xác nhận:

- Buffer chưa chuyển quyền sở hữu được producer giải phóng.
- Buffer đã chuyển cho consumer được consumer giải phóng.
- Không có buffer bị release hai lần.
- Không có buffer bị giữ mãi sau exception.
- Byte budget được trả lại trong mọi nhánh.
- Pipeline có thể dừng mà không để thread hoặc tác vụ chờ vô hạn.

### 15.4. Kiểm tra giới hạn container

Chạy thử nghiệm với giới hạn heap và memory container tương tự môi trường triển khai. Theo dõi heap, direct memory, RSS và OOM event. Nếu dùng direct buffer hoặc thư viện native, chỉ nhìn heap used là chưa đủ.

Thử nghiệm cần kéo dài đủ để thấy allocation và retained memory sau nhiều chu kỳ burst, không chỉ một đợt ngắn. Kiểm tra cả trạng thái sau khi tải kết thúc để phát hiện pool giữ quá nhiều buffer hoặc dữ liệu chưa được giải phóng.

## 16. Những sai lầm khi định cỡ buffer

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| Chỉ dùng tốc độ trung bình | Bỏ qua burst và queue đỉnh | Đo phân phối tốc độ và thời lượng burst |
| Tăng capacity mỗi khi queue đầy | Tăng heap và latency, trì hoãn quá tải | Kiểm tra throughput, latency và memory budget |
| Chỉ giới hạn số phần tử | Payload lớn làm vượt bộ nhớ | Giới hạn byte hoặc chunk size |
| Bỏ qua buffer in-flight | Tổng bộ nhớ cao hơn dự báo | Cộng buffer producer/consumer và pool |
| Dùng direct buffer như bộ nhớ miễn phí | RSS/container có thể vượt giới hạn | Theo dõi direct memory và native memory |
| Block event loop khi queue đầy | Starvation hoặc deadlock | Dùng async backpressure hoặc executor phù hợp |
| Không tính thời gian drain | Burst liên tiếp làm backlog cộng dồn | Đo recovery time và chu kỳ burst |
| Chỉ dùng p95 payload để bảo vệ hard limit | Payload lớn có thể vượt ngân sách | Có max size và byte budget |
| Recycle trước khi consumer xong | Dữ liệu bị ghi sai hoặc race | Chuyển quyền sở hữu rõ ràng |
| Không release khi exception/cancel | Pool cạn hoặc leak | Cleanup trong finally và kiểm thử mọi nhánh |
| Không đo queue age | Queue đầy chậm nhưng dữ liệu đã quá cũ | Theo dõi thời gian chờ p95/p99 và oldest age |

## 17. Tình huống minh họa: pipeline đọc file và gửi qua mạng

Một dịch vụ đọc file lớn từ object storage và gửi dữ liệu tới một dịch vụ phân tích. Producer đọc dữ liệu với tốc độ 80 MiB/giây khi cache nóng. Consumer gửi qua mạng với tốc độ ổn định 55 MiB/giây. Burst đọc nhanh kéo dài tối đa 3 giây.

Chênh lệch trong burst là 25 MiB/giây. Backlog tăng khoảng:

\[
25 \times 3 = 75\ \text{MiB}
\]

Nếu queue đã có 10 MiB trước burst, đỉnh backlog ước lượng là 85 MiB. Nhưng SLO chỉ cho phép dữ liệu chờ tối đa 1,2 giây. Với consumer 55 MiB/giây, giới hạn backlog theo thời gian chờ xấp xỉ:

\[
55 \times 1,2 = 66\ \text{MiB}
\]

Hai giới hạn xung đột: hấp thụ toàn bộ burst cần 85 MiB, trong khi mục tiêu latency chỉ cho phép khoảng 66 MiB. Nhóm phát triển quyết định dùng backpressure khi queue đạt ngưỡng tương ứng 66 MiB. Producer sẽ giảm tốc đọc file trong burst; consumer tiếp tục gửi dữ liệu và queue không tích lũy quá mức cho phép.

Pipeline dùng chunk 256 KiB. Nếu giới hạn queue 66 MiB, số chunk tương đương:

\[
66\ \text{MiB} / 256\ \text{KiB} = 264\ \text{chunks}
\]

Đội ngũ chọn capacity 256 chunk, tương đương 64 MiB payload chờ. Phần buffer còn lại được dành cho chunk producer đang đọc, chunk consumer đang gửi và phần dự phòng. Con số này chỉ là lựa chọn sau khi đã xác định latency và memory budget; nó không phải cấu hình mặc định cho mọi dịch vụ.

Trong thử nghiệm, nhóm đo thêm thời gian producer bị block, oldest queue age, network throughput và RSS. Khi network chậm hơn dự kiến, producer bị điều tiết sớm. Khi consumer phục hồi, queue drain và producer tiếp tục đọc. Nếu network ngừng quá lâu, pipeline áp dụng timeout và dừng operation theo chính sách thay vì tiếp tục giữ dữ liệu vô hạn trong heap.

## 18. Checklist trước khi triển khai

- [ ] Thống nhất đơn vị đo: phần tử/giây, byte/giây, phần tử hoặc byte.
- [ ] Đo tốc độ producer bình thường, peak và thời lượng burst.
- [ ] Đo throughput consumer trong điều kiện downstream bình thường và chậm.
- [ ] Tính backlog theo chênh lệch tốc độ trong từng kịch bản.
- [ ] Tính thời gian drain và khoảng cách giữa các burst.
- [ ] Xác định SLO thời gian chờ trong queue.
- [ ] Giới hạn cả queue depth và tổng byte khi payload biến động.
- [ ] Cộng bộ nhớ producer-held, consumer-held, pool, copies và metadata.
- [ ] Tính tổng capacity của mọi partition/pipeline.
- [ ] Chọn chunk size bằng thử nghiệm throughput, latency và allocation.
- [ ] Xác định chính sách khi queue đầy và cách truyền backpressure về nguồn.
- [ ] Không block event loop hoặc thread cần thiết để consumer tiến triển.
- [ ] Xác định ownership, release và cleanup khi exception/cancellation.
- [ ] Theo dõi queue depth, byte occupancy, oldest age và producer wait.
- [ ] Theo dõi heap, direct memory, RSS và thời gian drain sau burst.
- [ ] Kiểm thử consumer stall, burst liên tiếp và tải vượt capacity.
- [ ] Xác nhận hệ thống phục hồi mà không leak buffer hoặc giữ dữ liệu quá lâu.

## 19. Kết luận

Định cỡ buffer là bài toán cân bằng giữa chênh lệch tốc độ, thời lượng burst, thời gian chờ cho phép và ngân sách bộ nhớ. Buffer hữu hạn có thể hấp thụ một burst ngắn; nó không thể giải quyết tình trạng producer nhanh hơn consumer kéo dài.

Khi thiết kế pipeline:

1. Đo tốc độ producer và consumer bằng cùng đơn vị.
2. Tính backlog từ phần tốc độ đến vượt quá tốc độ xử lý trong thời gian burst.
3. Tính thời gian drain và khả năng burst cộng dồn.
4. Giới hạn queue theo cả latency và byte budget.
5. Cộng dữ liệu đang chờ, đang xử lý, nằm trong pool và các bản sao.
6. Dùng backpressure hoặc chính sách overload rõ ràng khi buffer đầy.
7. Chuyển quyền sở hữu và giải phóng buffer đúng vòng đời.
8. Xác nhận bằng thử tải, metric queue age, memory và thời gian phục hồi.

Một buffer được định cỡ tốt giúp producer và consumer hoạt động độc lập trong những dao động ngắn, đồng thời giữ cho độ trễ và bộ nhớ nằm trong giới hạn mà hệ thống có thể chịu được.
