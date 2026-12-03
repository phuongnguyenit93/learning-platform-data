# Tăng tốc, hiệu suất và chi phí phụ do song song hóa

Song song hóa cho phép chia công việc thành nhiều phần để nhiều bộ xử lý hoặc worker thực hiện đồng thời. Tuy nhiên, dùng thêm bộ xử lý không bảo đảm chương trình nhanh lên theo đúng số lượng bộ xử lý. Một phần công việc có thể vẫn phải chạy tuần tự; các worker có thể chờ dữ liệu, tranh chấp bộ nhớ, đồng bộ với nhau hoặc thực hiện thêm công việc để phối hợp.

Để đánh giá một thuật toán song song, cần phân biệt **tăng tốc** (speedup), **hiệu suất sử dụng tài nguyên** (efficiency), **khả năng mở rộng** (scalability) và **chi phí phụ** (overhead). Những đại lượng này trả lời các câu hỏi khác nhau: chương trình nhanh hơn bao nhiêu, mỗi bộ xử lý đóng góp hiệu quả đến mức nào, hiệu năng thay đổi ra sao khi tăng tài nguyên hoặc kích thước bài toán, và bao nhiêu thời gian bị tiêu tốn cho việc phối hợp.

## 1. Mô hình cơ bản để đo tăng tốc

Gọi:

- \(T_1\): thời gian chạy trên một bộ xử lý hoặc một worker theo baseline tuần tự đã chọn.
- \(T_P\): thời gian chạy trên \(P\) bộ xử lý hoặc worker.
- \(P\): số bộ xử lý được cấp cho chương trình.

**Speedup** được định nghĩa:

\[
S(P)=\frac{T_1}{T_P}
\]

Nếu \(T_1=12\) giây và \(T_4=3\) giây thì:

\[
S(4)=\frac{12}{3}=4
\]

Đây là tăng tốc tuyến tính: dùng bốn bộ xử lý và thời gian giảm còn một phần tư.

Nếu \(T_4=4\) giây thì:

\[
S(4)=\frac{12}{4}=3
\]

Chương trình vẫn nhanh hơn ba lần, nhưng chưa đạt tăng tốc tuyến tính.

### Chọn baseline tuần tự

Baseline phải được mô tả rõ. Có thể dùng:

- Phiên bản tuần tự của chính thuật toán song song.
- Phiên bản tuần tự tốt nhất đã biết cho cùng bài toán.
- Một triển khai chuẩn đang được sử dụng trong hệ thống.

Nếu phiên bản tuần tự được viết kém hiệu quả, speedup có thể trông rất cao dù chương trình song song không tốt. Khi so sánh thuật toán, nên báo cáo cả thời gian baseline và cách chọn baseline; không chỉ đưa ra tỷ số.

## 2. Hiệu suất song song

Hiệu suất (parallel efficiency) đo mức sử dụng hữu ích trung bình của \(P\) bộ xử lý:

\[
E(P)=\frac{S(P)}{P}
=\frac{T_1}{P T_P}
\]

Với ví dụ \(T_1=12\) giây, \(T_4=4\) giây:

\[
E(4)=\frac{3}{4}=0{,}75=75\%
\]

Hiệu suất 75% cho biết mức tăng tốc đạt ba phần tư mức tuyến tính lý tưởng theo định nghĩa này. Phần còn lại phản ánh ảnh hưởng tổng hợp của tuần tự hóa, mất cân bằng tải và chi phí phụ.

Trong hệ thống thực tế, \(E(P)\) có thể lớn hơn 1 nếu baseline một worker và cách chạy nhiều worker khác nhau đáng kể về cache, băng thông, thuật toán hoặc tài nguyên phần cứng. Khi đó cần điều tra nguyên nhân thay vì diễn giải efficiency lớn hơn 100% như hiệu quả sử dụng bộ xử lý thông thường.

## 3. Tăng tốc tuyến tính, dưới tuyến tính và siêu tuyến tính

Ba trường hợp thường gặp:

- **Tuyến tính:** \(S(P)\approx P\). Thời gian giảm gần tỷ lệ nghịch với số bộ xử lý.
- **Dưới tuyến tính:** \(S(P)<P\). Đây là trường hợp phổ biến do tuần tự hóa và chi phí phối hợp.
- **Siêu tuyến tính:** \(S(P)>P\). Có thể xảy ra khi chia dữ liệu giúp tăng khả năng nằm trong cache, giảm áp lực bộ nhớ hoặc thay đổi cách thuật toán làm việc.

Tăng tốc siêu tuyến tính không vi phạm định nghĩa. Nó thường cho thấy baseline một bộ xử lý chịu một bất lợi tài nguyên mà cấu hình nhiều bộ xử lý tránh được, hoặc hai cấu hình không thực hiện lượng công việc hoàn toàn tương đương. Cần kiểm tra lại tính đúng đắn, lượng công việc, cache, NUMA, băng thông và cách đo.

## 4. Chi phí phụ do song song hóa

Gọi \(T_s\) là thời gian của baseline tuần tự và \(T_P\) là thời gian song song. Một cách mô tả tổng chi phí phụ:

\[
T_o(P)=P T_P-T_s
\]

Đại lượng này quy đổi thời gian chạy song song thành tổng thời gian bộ xử lý tiêu thụ rồi trừ phần công việc tuần tự tương ứng. Nó bao gồm các nguồn chi phí như:

- Tạo và kết thúc worker.
- Chia nhỏ công việc và lập lịch.
- Trao đổi dữ liệu hoặc thông điệp.
- Đồng bộ, khóa và barrier.
- Chờ dữ liệu hoặc chờ worker khác.
- Sao chép dữ liệu và chuyển đổi định dạng.
- Tranh chấp cache, bộ nhớ và băng thông.

Đây là một mô hình tổng hợp. Nó không tách riêng từng nguồn overhead; muốn biết điểm nghẽn cần đo thêm bộ đếm phần cứng, thời gian chờ, số thông điệp hoặc thời gian đồng bộ.

Nếu \(P T_P\) lớn hơn nhiều so với \(T_s\), chương trình có thể dùng nhiều tài nguyên nhưng không chuyển phần tài nguyên đó thành tiến độ hữu ích. Trong một số hệ thống, mục tiêu không chỉ là giảm latency mà còn là tối ưu thông lượng hoặc chi phí trên mỗi yêu cầu; khi đó cần chọn chỉ tiêu phù hợp.

Nếu phép đo cho \(T_o(P)<0\), điều đó không có nghĩa chi phí điều phối thực sự âm. Nó thường cho thấy cấu hình song song có lợi thế khác baseline, chẳng hạn working set vừa cache hơn, băng thông tổng lớn hơn hoặc thuật toán thực hiện lượng công việc khác. Khi đó cần xem lại baseline và cách tách chi phí trước khi diễn giải \(T_o\) như overhead thuần.

## 5. Định luật Amdahl: giới hạn khi kích thước bài toán cố định

Định luật Amdahl mô tả giới hạn tăng tốc khi một phần công việc không thể song song hóa. Gọi \(f\) là tỷ lệ thời gian tuần tự trong chương trình tuần tự; phần còn lại \(1-f\) có thể chia đều hoàn hảo cho \(P\) bộ xử lý.

Trong mô hình lý tưởng không có overhead bổ sung:

\[
T_P=T_1\left(f+\frac{1-f}{P}\right)
\]

Do đó:

\[
\boxed{
S(P)=\frac{1}{f+\frac{1-f}{P}}
}
\]

Khi \(P\) tăng rất lớn:

\[
\lim_{P\to\infty}S(P)=\frac1f
\]

Phần tuần tự tạo ra giới hạn trên. Nếu 10% thời gian không thể song song hóa, tăng số bộ xử lý vô hạn cũng không thể vượt speedup 10 lần trong mô hình này.

### Ví dụ

Giả sử \(f=0{,}1\), dùng \(P=8\):

\[
S(8)=\frac1{0{,}1+0{,}9/8}
=\frac1{0{,}2125}
\approx4{,}71
\]

Tám bộ xử lý chỉ cho tăng tốc khoảng 4,71 lần, hiệu suất:

\[
E(8)=\frac{4{,}71}{8}\approx58{,}9\%
\]

Kết quả này chưa tính chi phí tạo worker, truyền thông hay đồng bộ, nên hệ thống thực có thể chậm hơn dự đoán Amdahl.

### Dùng Amdahl để quyết định tối ưu

Nếu phần tuần tự lớn, việc thêm worker có thể đem lại lợi ích rất nhỏ. Khi đó nên tìm cách:

- Giảm công việc tuần tự.
- Thay đổi thuật toán để tăng phần song song.
- Chồng lấp tính toán với I/O khi phụ thuộc cho phép.
- Giảm đồng bộ hoặc điểm nghẽn dùng chung.

Định luật Amdahl giúp nhận ra giới hạn cấu trúc trước khi đầu tư thêm tài nguyên.

## 6. Định luật Gustafson: tăng kích thước bài toán cùng tài nguyên

Amdahl xem kích thước bài toán cố định. Trong nhiều ứng dụng, khi có thêm bộ xử lý, ta muốn giải bài toán lớn hơn trong thời gian gần như giữ nguyên.

Gustafson xét tỷ lệ phần tuần tự \(\alpha\) trong thời gian chạy song song ở cấu hình \(P\), với phần còn lại có thể mở rộng theo số bộ xử lý. Tăng tốc theo kích thước mở rộng được mô tả:

\[
\boxed{
S_G(P)=P-\alpha(P-1)
}
\]

Nếu \(\alpha=0{,}05\), \(P=16\):

\[
S_G(16)=16-0{,}05(15)=15{,}25
\]

Mô hình này cho thấy có thể tận dụng nhiều bộ xử lý để xử lý bài toán lớn hơn nếu phần tuần tự chiếm tỷ lệ nhỏ trong cấu hình song song.

Amdahl và Gustafson không mâu thuẫn. Chúng xét hai mục tiêu khác nhau:

| Mô hình | Kích thước bài toán | Câu hỏi |
|---|---|---|
| Amdahl | Cố định | Giảm thời gian đến đâu khi tăng \(P\)? |
| Gustafson | Tăng theo tài nguyên | Có thể xử lý bài toán lớn hơn đến đâu trong thời gian tương đương? |

Khi dùng công thức Gustafson, phải nêu rõ \(\alpha\) là phần tuần tự đo trong thời gian chạy song song của bài toán đã mở rộng. Không nên lấy một tỷ lệ từ thí nghiệm khác rồi áp dụng mà không kiểm tra giả định.

## 7. Work, span và mức độ song song của thuật toán

Một cách phân tích độc lập với số bộ xử lý cụ thể là biểu diễn thuật toán bằng đồ thị công việc có hướng không chu trình (DAG).

- **Work \(W\):** tổng công việc của tất cả nút, tương ứng thời gian tổng nếu thực hiện tuần tự theo cùng mô hình thao tác.
- **Span \(D\):** tổng công việc trên đường phụ thuộc dài nhất; còn gọi là critical path.
- **Parallelism:** tỷ số \(W/D\), biểu thị mức song song tối đa về mặt cấu trúc trong mô hình này.

Với \(P\) bộ xử lý, thời gian chạy không thể nhỏ hơn:

\[
\boxed{
T_P\geq\max\left(\frac WP,D\right)
}
\]

Vì mọi công việc đều phải được thực hiện nên cần ít nhất \(W/P\) thời gian nếu chia đều hoàn hảo. Đồng thời, các thao tác trên đường phụ thuộc dài nhất không thể chạy đồng thời, nên cần ít nhất \(D\).

Trong mô hình lập lịch greedy trên bộ xử lý đồng nhất, định lý Brent cho một cận trên dạng:

\[
T_P\leq\frac WP+D
\]

với các giả định của mô hình DAG và scheduler tương ứng. Cận này cho thấy một lịch tốt có thể tiến gần giới hạn dưới khi \(W/P\) chi phối, nhưng không thể vượt qua critical path \(D\).

### Ví dụ: tổng một mảng

Để tính tổng \(n\) phần tử, cách tuần tự có:

\[
W=\Theta(n),\qquad D=\Theta(n)
\]

Nếu dùng cây giảm tổng (tree reduction), mỗi tầng cộng có thể chạy song song:

\[
W=\Theta(n),\qquad D=\Theta(\log n)
\]

Mức song song của cấu trúc:

\[
\frac WD=\Theta\left(\frac n{\log n}\right)
\]

Khi \(P\) nhỏ hơn đáng kể mức này, có đủ công việc độc lập để sử dụng các worker. Khi \(P\) vượt mức song song hữu ích, tăng thêm worker không làm giảm critical path.

## 8. Tính tối ưu về chi phí

Một thuật toán song song được gọi là cost-optimal trong một mô hình nếu tổng công việc của \(P\) bộ xử lý cùng bậc với thuật toán tuần tự tốt nhất:

\[
P T_P=O(T_1)
\]

Nếu \(P T_P\) tăng cao hơn nhiều so với \(T_1\), thuật toán có thể giảm thời gian bằng cách tiêu tốn tổng lượng tài nguyên lớn hơn đáng kể.

Ví dụ, một thuật toán có:

\[
T_P=\Theta\left(\frac nP+\log n\right)
\]

thì:

\[
P T_P=\Theta(n+P\log n)
\]

Nếu \(P\log n=O(n)\), tổng chi phí vẫn \(O(n)\), cùng bậc với công việc tuần tự tuyến tính. Nếu tăng \(P\) vượt xa miền này, phần chi phí tương ứng có thể phá vỡ tính tối ưu về chi phí.

Cost-optimality là một phát biểu tiệm cận trong mô hình đã chọn. Nó không bảo đảm một cài đặt thực tế nhanh nhất trên mọi máy, vì hằng số, băng thông, cache và thư viện có thể khác nhau.

## 9. Strong scaling và weak scaling

Khả năng mở rộng thường được đo theo hai cách.

### Strong scaling

Giữ nguyên kích thước bài toán \(N\), tăng số bộ xử lý \(P\), rồi đo thời gian:

\[
S_{\mathrm{strong}}(P)=\frac{T(N,1)}{T(N,P)}
\]

Mục tiêu là giải cùng một bài toán nhanh hơn. Strong scaling thường bị giới hạn khi mỗi worker nhận quá ít việc, khiến chi phí truyền thông và đồng bộ chiếm tỷ lệ lớn.

### Weak scaling

Tăng kích thước bài toán theo số bộ xử lý để lượng công việc trên mỗi worker gần như không đổi. Nếu mỗi worker xử lý \(n_0\) phần tử, tổng kích thước có thể là \(N=P n_0\).

Mục tiêu là giữ thời gian chạy gần ổn định khi hệ thống và bài toán cùng lớn lên. Trong weak scaling, nên báo cáo thời gian theo quy mô tổng, hiệu suất và chi phí giao tiếp.

| Tiêu chí | Strong scaling | Weak scaling |
|---|---|---|
| Kích thước tổng | Cố định | Tăng theo \(P\) |
| Số worker | Tăng | Tăng |
| Mục tiêu | Giảm latency | Giữ thời gian khi tải tăng |
| Điểm nghẽn thường gặp | Công việc mỗi worker quá nhỏ | Giao tiếp và tài nguyên dùng chung tăng |

Không thể so sánh trực tiếp speedup strong scaling với thời gian weak scaling mà không nêu kích thước bài toán tương ứng.

## 10. Cân bằng tải

Một thuật toán song song chỉ hiệu quả khi công việc được phân phối tương đối đều. Nếu worker thứ \(i\) nhận công việc \(W_i\), thời gian tính toán tối thiểu bị chi phối bởi worker bận nhất:

\[
T_{\mathrm{compute}}\geq\max_i W_i
\]

Nếu một worker có nhiều việc hơn các worker còn lại, các worker khác có thể kết thúc sớm và chờ.

Các chiến lược cân bằng tải:

- **Static partitioning:** chia trước công việc thành các phần cố định.
- **Dynamic scheduling:** cấp việc khi worker sẵn sàng.
- **Work stealing:** worker rảnh lấy bớt công việc từ hàng đợi của worker khác.
- **Chunking:** chia công việc thành các lô vừa đủ lớn để giảm overhead lập lịch.

Static partitioning đơn giản và ít chi phí điều phối khi kích thước công việc dễ dự đoán. Dynamic scheduling phù hợp khi thời gian mỗi phần khác nhau, nhưng có chi phí quản lý hàng đợi và đồng bộ.

### Ví dụ: xử lý các nhánh cây

Nếu một cây có các nhánh với kích thước rất khác nhau, chia một nhánh cho mỗi worker có thể tạo mất cân bằng nghiêm trọng. Chia theo số nút ước lượng, chia đệ quy hoặc work stealing có thể sử dụng tài nguyên tốt hơn.

## 11. Granularity: kích thước đơn vị công việc

Granularity mô tả kích thước mỗi tác vụ song song:

- **Fine-grained:** nhiều tác vụ nhỏ.
- **Coarse-grained:** ít tác vụ lớn.

Tác vụ quá nhỏ có thể khiến chi phí tạo, đưa vào hàng đợi và đồng bộ lớn hơn thời gian tính toán. Tác vụ quá lớn có thể làm giảm khả năng cân bằng tải và khiến worker nhàn rỗi.

Một mô hình đơn giản cho \(K\) tác vụ, mỗi tác vụ có thời gian tính toán \(t_c\) và overhead lập lịch \(t_s\):

\[
T_{\mathrm{task}}\approx t_c+t_s
\]

Nếu \(t_c\ll t_s\), việc tạo quá nhiều tác vụ nhỏ thường không hiệu quả. Cần chọn chunk sao cho phần công việc hữu ích đủ lớn để bù chi phí điều phối, nhưng vẫn có đủ số chunk để phân phối cho worker.

## 12. Giao tiếp và đồng bộ

Trong hệ thống shared-memory, worker có thể trao đổi qua bộ nhớ chung. Trong hệ thống distributed-memory, dữ liệu thường phải được gửi qua mạng hoặc interconnect.

Các chi phí thường gặp:

- Copy hoặc serialize dữ liệu.
- Gửi và nhận thông điệp.
- Barrier hoặc rendezvous.
- Khóa và atomic operation.
- Cache coherence và false sharing.
- Tranh chấp băng thông bộ nhớ.

Một mô hình truyền thông đơn giản cho thông điệp có \(m\) byte:

\[
T_{\mathrm{msg}}=\alpha+\beta m
\]

Trong đó \(\alpha\) là độ trễ khởi tạo thông điệp, còn \(\beta\) là thời gian truyền mỗi byte theo mô hình. Với nhiều thông điệp nhỏ, thành phần \(\alpha\) có thể chi phối; gom dữ liệu thành thông điệp lớn hơn có thể giảm chi phí khởi tạo nhưng làm tăng độ trễ chờ gom nhóm và bộ nhớ đệm.

Đồng bộ thường tạo điểm chờ toàn cục. Nếu một worker đến barrier sớm, nó phải chờ worker chậm nhất của pha hiện tại.

## 13. Shared memory, distributed memory và GPU

### Shared-memory multiprocessor

Các worker chia sẻ không gian địa chỉ. Việc trao đổi dữ liệu thuận tiện, nhưng cần xử lý race condition, khóa, cache coherence và false sharing.

### Distributed-memory cluster

Mỗi nút có bộ nhớ riêng. Worker giao tiếp qua message passing hoặc thư viện truyền thông. Phân tích phải tính số thông điệp, lượng byte, topology mạng, latency và băng thông.

### GPU

GPU có nhiều đơn vị thực thi và thông lượng cao cho công việc song song dữ liệu. Tuy nhiên, hiệu năng phụ thuộc:

- Kích thước batch.
- Số thread/block và mức occupancy.
- Truy cập bộ nhớ hợp nhất (coalesced access).
- Phân nhánh không đồng nhất trong warp.
- Chi phí chuyển dữ liệu CPU–GPU.
- Kernel launch và đồng bộ.

Một kernel rất nhanh vẫn có thể không làm toàn ứng dụng nhanh hơn nếu thời gian chuyển dữ liệu hoặc khởi tạo chiếm phần lớn.

## 14. Định luật Little và thông lượng hệ thống

Trong hệ thống xử lý yêu cầu liên tục, cần phân biệt latency và throughput:

- **Latency:** thời gian một yêu cầu đi từ lúc nhận đến lúc hoàn tất.
- **Throughput:** số yêu cầu hoàn tất trong một đơn vị thời gian.

Định luật Little cho hệ thống ổn định:

\[
L=\lambda W
\]

Trong đó \(L\) là số yêu cầu trung bình đang ở trong hệ thống, \(\lambda\) là tốc độ đến trung bình và \(W\) là thời gian lưu lại trung bình. Quan hệ này không trực tiếp là công thức speedup, nhưng giúp hiểu rằng tăng mức đồng thời có thể tăng throughput trong một miền tải đồng thời làm số yêu cầu chờ và latency tăng.

Khi đánh giá server song song, nên đo cả throughput và phân phối latency, đặc biệt p95/p99 nếu phần đuôi quan trọng với người dùng.

## 15. Mô hình thời gian tổng quát

Một mô hình khái quát có thể tách:

\[
T_P=T_{\mathrm{compute}}+
T_{\mathrm{communication}}+
T_{\mathrm{synchronization}}+
T_{\mathrm{imbalance}}+
T_{\mathrm{startup}}
\]

Đây là cách phân loại để phân tích, không phải các thành phần luôn độc lập hoặc cộng tuyến tính trong mọi hệ thống. Một số công việc có thể chồng lấp truyền thông với tính toán; cache miss có thể ảnh hưởng đồng thời đến compute và communication.

Khi đo, cần quyết định ranh giới thời gian:

- Chỉ đo kernel hoặc vùng tính toán?
- Có tính tạo worker và khởi tạo runtime?
- Có tính đọc dữ liệu, copy và truyền mạng?
- Có tính kết quả sau đồng bộ cuối cùng?

So sánh hai cấu hình phải dùng cùng định nghĩa vùng đo.

## 16. Ví dụ: cộng mảng bằng tree reduction

Giả sử cần tính tổng \(n\) số thực.

### Cách tuần tự

    sum = 0
    for i = 0 .. n-1:
        sum += A[i]

Work và span đều \(\Theta(n)\). Bộ nhớ phụ \(O(1)\).

### Cách song song

Chia mảng thành \(P\) đoạn, mỗi worker tính tổng cục bộ, sau đó kết hợp các tổng bằng cây giảm:

    parallel for worker = 0 .. P-1:
        local[worker] = sum(assigned_chunk(worker))

    result = tree_reduce(local)

Nếu chia đều:

\[
T_P=O\left(\frac nP+\log P\right)
\]

trong mô hình lý tưởng với phép cộng có chi phí cố định và không tính chi phí truyền thông đáng kể.

Work:

\[
W=\Theta(n)
\]

Span với \(P\) worker theo cách chia đoạn và cây giảm:

\[
D=\Theta\left(\frac nP+\log P\right)
\]

Trong một DAG độc lập với số worker, nếu chia đến từng phần tử và dùng cây giảm, span cấu trúc có thể là \(\Theta(\log n)\); biểu thức \(n/P+\log P\) ở đây mô tả lịch thực thi cụ thể với \(P\) đoạn.

### Những điều cần chú ý

- Nếu \(n\) nhỏ, thời gian tạo worker có thể lớn hơn thời gian cộng.
- Nếu mảng nằm ngoài RAM, băng thông đọc có thể là điểm nghẽn.
- Nếu worker cập nhật các ô gần nhau trong cùng cache line, false sharing có thể xảy ra.
- Phép cộng dấu phẩy động không kết hợp chính xác, nên cây giảm có thể cho kết quả khác thứ tự cộng tuần tự.
- Muốn kết quả tái lập, cần kiểm soát thứ tự giảm và chế độ làm tròn.

## 17. Đo tăng tốc và hiệu suất trong thực nghiệm

Một benchmark song song cần:

1. Chọn baseline tuần tự hợp lý và ghi rõ cấu hình.
2. Dùng cùng dữ liệu và cùng yêu cầu kết quả ở mọi mức \(P\).
3. Chạy nhiều kích thước \(N\) và nhiều số worker \(P\).
4. Tách warm-up, khởi tạo, tiền xử lý và thời gian tính toán nếu cần.
5. Đồng bộ đúng để đo đến khi toàn bộ công việc hoàn tất.
6. Lặp lại và báo cáo median, mean, độ phân tán hoặc khoảng tin cậy.
7. Đo CPU time, wall-clock time, throughput, latency và bộ nhớ.
8. Ghi lại CPU, số socket, NUMA, RAM, GPU, interconnect, compiler, runtime và cấu hình affinity.
9. Kiểm tra correctness sau mỗi cấu hình.
10. Báo cáo cả \(S(P)\) và \(E(P)\), không chỉ thời gian tuyệt đối.

### Bảng kết quả minh họa

Giả sử baseline tuần tự là 16 giây:

| Số worker \(P\) | \(T_P\) (giây) | Speedup \(S(P)\) | Efficiency \(E(P)\) |
|---:|---:|---:|---:|
| 1 | 16 | 1,00 | 100% |
| 2 | 8,8 | 1,82 | 90,9% |
| 4 | 4,8 | 3,33 | 83,3% |
| 8 | 3,0 | 5,33 | 66,7% |
| 16 | 2,4 | 6,67 | 41,7% |

Đây là số liệu giả định để minh họa phép tính, không phải kết quả benchmark của một hệ thống thật. Bảng cho thấy thời gian tiếp tục giảm khi tăng worker, nhưng lợi ích biên và efficiency giảm.

## 18. Đọc đồ thị scaling

Khi vẽ kết quả:

- Đồ thị \(T_P\) theo \(P\) cho biết thời gian giảm ra sao.
- Đồ thị \(S(P)\) cùng đường tham chiếu \(S=P\) cho thấy mức gần tuyến tính.
- Đồ thị \(E(P)\) cho thấy mức sử dụng tài nguyên tương đối.
- Đồ thị throughput theo offered load cho biết điểm bão hòa.
- Đồ thị p95/p99 latency giúp phát hiện hàng đợi và tranh chấp ở tải cao.

Không chỉ nhìn một đường trung bình. Nếu thời gian dao động mạnh ở \(P\) lớn, cần xem tải nền, nhiệt độ, NUMA, contention, oversubscription và scheduler.

## 19. Những nguyên nhân làm scaling xấu

**Phần tuần tự lớn.** Amdahl giới hạn speedup ngay cả khi thêm nhiều worker.

**Critical path dài.** Span cao làm các worker phải chờ phụ thuộc.

**Mất cân bằng tải.** Một số worker nhận nhiều công việc hơn và quyết định thời gian hoàn tất.

**Granularity quá nhỏ.** Overhead tạo và lập lịch task chiếm tỷ lệ lớn.

**Giao tiếp quá nhiều.** Latency thông điệp và chi phí serialize làm mất lợi ích tính toán.

**Đồng bộ thường xuyên.** Barrier, lock và atomic tạo điểm chờ hoặc tuần tự hóa.

**Tranh chấp bộ nhớ.** Băng thông, cache coherence, false sharing và NUMA ảnh hưởng tốc độ.

**Oversubscription.** Số thread runnable vượt tài nguyên thực, làm tăng context switch và tranh chấp.

**I/O không theo kịp.** Nhiều worker cùng đọc dữ liệu có thể làm thiết bị lưu trữ hoặc mạng bão hòa.

**Chi phí khởi tạo.** Với tác vụ ngắn, tạo pool, cấp phát và chuyển dữ liệu có thể chi phối.

## 20. Cách cải thiện hiệu năng song song

1. Giảm phần tuần tự và rút ngắn critical path.
2. Chia việc thành các chunk đủ lớn nhưng vẫn cân bằng.
3. Giảm số lần đồng bộ và gom các pha cập nhật khi có thể.
4. Hạn chế dữ liệu phải truyền; đưa tính toán đến gần dữ liệu.
5. Dùng cấu trúc dữ liệu cục bộ theo worker để giảm contention.
6. Tránh false sharing bằng cách bố trí dữ liệu và căn chỉnh phù hợp.
7. Chọn số worker theo tài nguyên thực và đặc điểm workload.
8. Dùng dynamic scheduling hoặc work stealing khi chi phí tác vụ không đều.
9. Chồng lấp I/O với tính toán nếu phụ thuộc cho phép.
10. Đo lại sau mỗi thay đổi để xác định cải thiện có thực và không làm sai kết quả.

Không phải mọi tối ưu đều có lợi trên mọi kiến trúc. Ví dụ, tăng kích thước chunk giảm overhead lập lịch nhưng có thể làm mất cân bằng tải. Cần đo trên workload mục tiêu.

## 21. Những lỗi thường gặp

**Đồng nhất speedup với efficiency.** Speedup là tỷ số thời gian; efficiency là speedup chia cho số worker.

**Không ghi baseline.** Một speedup không có định nghĩa \(T_1\) sẽ khó diễn giải.

**Cho rằng \(P\) worker luôn nhanh hơn \(P\) lần.** Phần tuần tự, span và overhead giới hạn mức tăng.

**Dùng Amdahl cho bài toán đã mở rộng mà không nói giả định.** Amdahl giữ kích thước cố định; weak scaling thường cần cách nhìn khác như Gustafson.

**Nhầm work với span.** Work là tổng công việc; span là đường phụ thuộc dài nhất.

**Bỏ qua cân bằng tải.** Thời gian hoàn thành bị chi phối bởi worker chậm nhất.

**Không tính truyền thông và đồng bộ.** Số phép toán ít không bảo đảm thời gian song song nhỏ.

**Đo thời gian gửi lệnh thay vì thời gian hoàn tất.** Tác vụ GPU hoặc bất đồng bộ cần đồng bộ đúng điểm.

**Báo cáo speedup nhưng không kiểm tra correctness.** Thay đổi thứ tự thực thi có thể làm lộ race hoặc sai số số học.

**So sánh strong scaling với weak scaling như cùng một phép đo.** Hai thiết kế giữ các đại lượng đầu vào khác nhau.

**Dùng số liệu minh họa như kết quả thực nghiệm.** Mọi bảng benchmark phải ghi rõ dữ liệu đo hay số liệu giả định.

## 22. Quy trình phân tích tăng tốc và overhead

1. **Xác định bài toán:** mô tả đầu vào, đầu ra và yêu cầu đúng.
2. **Chọn baseline:** nêu phiên bản tuần tự và lý do chọn.
3. **Chọn mô hình song song:** shared memory, distributed memory, GPU hoặc DAG/work-span.
4. **Định nghĩa \(P\):** số lõi, worker, thread hay GPU processing unit.
5. **Ước lượng work và span:** xác định tổng công việc và critical path.
6. **Phân tích tuần tự hóa:** ước lượng phần \(f\) để áp dụng Amdahl khi phù hợp.
7. **Chọn mục tiêu scaling:** strong hay weak scaling.
8. **Phân tích overhead:** khởi tạo, lập lịch, giao tiếp, đồng bộ, cân bằng tải và I/O.
9. **Đánh giá cost-optimality:** so sánh \(P T_P\) với chi phí tuần tự.
10. **Thiết kế benchmark:** giữ cùng workload, kiểm soát môi trường và đo đúng vùng.
11. **Tính speedup và efficiency:** báo cáo công thức, thời gian gốc và thời gian song song.
12. **Đo đa tiêu chí:** latency, throughput, bộ nhớ, I/O và năng lượng nếu liên quan.
13. **Tìm điểm bão hòa:** xác định nơi tăng \(P\) không còn đem lại lợi ích đáng kể.
14. **Ghi giới hạn:** nêu giả định, kiến trúc, tải và miền kích thước đã kiểm tra.

## 23. Bài tập tự kiểm tra

**Bài 1.** Baseline tuần tự mất 20 giây, phiên bản 5 worker mất 5 giây. Speedup và efficiency là bao nhiêu?

Đáp án:

\[
S(5)=\frac{20}{5}=4,\qquad
E(5)=\frac45=80\%
\]

**Bài 2.** Một chương trình có 25% thời gian tuần tự. Theo Amdahl, speedup tối đa khi số worker tiến tới vô hạn là bao nhiêu?

Đáp án:

\[
S_{\max}=\frac1{0{,}25}=4
\]

**Bài 3.** Một thuật toán có \(W=1200\) đơn vị công việc và \(D=30\). Với \(P=20\), cận dưới work-span cho thời gian là bao nhiêu?

Đáp án:

\[
T_{20}\geq\max(1200/20,30)=60
\]

**Bài 4.** Nếu \(T_1=10\) giây và \(T_8=2\) giây, chi phí phụ theo \(T_o=P T_P-T_1\) là bao nhiêu?

Đáp án:

\[
T_o=8\cdot2-10=6
\]

đơn vị thời gian bộ xử lý theo mô hình chi phí đã chọn.

**Bài 5.** Strong scaling khác weak scaling thế nào?

Đáp án: Strong scaling giữ kích thước bài toán cố định và tăng số worker để giảm thời gian. Weak scaling tăng kích thước bài toán cùng số worker để giữ lượng việc trên mỗi worker gần cố định.

**Bài 6.** Vì sao một thuật toán có nhiều task nhỏ có thể chạy chậm hơn?

Đáp án: Chi phí tạo task, lập lịch, đồng bộ và truyền dữ liệu có thể lớn hơn công việc hữu ích của từng task.

**Bài 7.** Một hệ thống có speedup 12 với 16 worker. Efficiency là bao nhiêu?

Đáp án:

\[
E(16)=\frac{12}{16}=75\%
\]

**Bài 8.** Nếu worker rảnh phải chờ worker chậm nhất tại barrier, vấn đề nào có thể đang xảy ra?

Đáp án: Mất cân bằng tải hoặc một worker bị chậm do I/O, contention hay phần việc tuần tự.

## 24. Kết luận

Tăng tốc đo mức giảm thời gian so với baseline; efficiency đo phần tăng tốc đạt được trên mỗi đơn vị tài nguyên. Amdahl mô tả giới hạn khi giữ nguyên kích thước bài toán, còn Gustafson xem xét khả năng mở rộng kích thước khi tăng tài nguyên. Work và span giải thích giới hạn do tổng công việc và đường phụ thuộc; overhead cho biết tài nguyên bị tiêu tốn cho khởi tạo, lập lịch, giao tiếp và đồng bộ.

Một đánh giá song song đầy đủ cần chỉ rõ baseline, mô hình, số worker, kích thước bài toán, cách scaling và đơn vị chi phí. Cân bằng tải, granularity, bộ nhớ, I/O và kiến trúc phần cứng quyết định hiệu năng thực tế. Chỉ khi kết hợp phân tích lý thuyết với benchmark đúng cách mới có thể xác định số worker hữu ích, điểm bão hòa và giới hạn của giải pháp.
