# Số luồng, vượt mức tài nguyên (oversubscription) và chi phí tranh chấp

Trong module `COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS`, người học tìm hiểu cách CPU, bộ nhớ, tiến trình, luồng và hệ điều hành phối hợp để thực thi chương trình. Bài này thuộc chương **Luồng và lập lịch**, tập trung vào một câu hỏi thực tế: nên tạo bao nhiêu luồng để tận dụng bộ xử lý mà không khiến chi phí lập lịch và tranh chấp tài nguyên làm hệ thống chậm đi?

Số luồng lớn có thể giúp chương trình tiếp tục làm việc trong lúc một số tác vụ chờ I/O. Tuy nhiên, nếu có quá nhiều luồng cùng sẵn sàng chạy trên một số lượng bộ xử lý hữu hạn, hệ điều hành phải chia thời gian CPU giữa chúng. Nếu các luồng còn tranh chấp khóa, bộ nhớ hoặc thiết bị I/O, phần thời gian dành cho công việc hữu ích có thể giảm đáng kể.

## 1. Số luồng và khả năng xử lý song song

Một **luồng (thread)** là đơn vị thực thi được hệ điều hành lập lịch. Các luồng trong cùng tiến trình thường chia sẻ không gian địa chỉ và nhiều tài nguyên của tiến trình, nhưng mỗi luồng có trạng thái thực thi riêng, chẳng hạn bộ đếm chương trình, thanh ghi và ngăn xếp.

Máy tính có thể có nhiều lõi vật lý. Với công nghệ đa luồng phần cứng như SMT, một lõi vật lý có thể cung cấp nhiều **CPU logic** cho hệ điều hành. Gọi `P` là số CPU logic mà chương trình thực sự được phép sử dụng. Giá trị này có thể thấp hơn số CPU logic của máy nếu chương trình chạy trong container, máy ảo hoặc bị giới hạn bởi CPU affinity hay quota.

Cần phân biệt ba khái niệm:

- **Đồng thời (concurrency):** nhiều tác vụ cùng có tiến triển trong một khoảng thời gian; hệ điều hành có thể luân phiên cho chúng chạy.
- **Song song (parallelism):** nhiều tác vụ thực sự chạy cùng một thời điểm trên các CPU logic khác nhau.
- **Số luồng (thread count):** tổng số luồng được tạo. Con số này không cho biết có bao nhiêu luồng đang cần CPU tại cùng một thời điểm.

Vì vậy, cần quan sát trạng thái của luồng thay vì chỉ đếm tổng số luồng:

| Trạng thái | Ý nghĩa đối với CPU |
|---|---|
| Đang chạy (running) | Đang sử dụng một CPU logic |
| Sẵn sàng (runnable/ready) | Có thể chạy ngay nhưng đang chờ được cấp CPU |
| Bị chặn (blocked/waiting) | Đang chờ I/O, khóa, sự kiện hoặc tài nguyên khác; hiện chưa cần CPU để tiếp tục |

Gọi `R` là tổng số luồng đang chạy hoặc sẵn sàng chạy (runnable) tại một thời điểm. Khi `R` lớn hơn `P`, ít nhất `R - P` luồng không thể chạy đồng thời và phải chờ được cấp CPU. Đây là tình huống **vượt mức tài nguyên (oversubscription)** theo góc nhìn CPU. Một chương trình có 100 luồng tổng cộng chưa chắc bị oversubscription nếu phần lớn đang chờ I/O; ngược lại, 16 luồng CPU-bound cùng runnable trên 4 CPU logic đã tạo ra oversubscription dù tổng số luồng không lớn.

## 2. Điều gì xảy ra khi có quá nhiều luồng runnable?

Mỗi CPU logic chỉ thực thi được một luồng tại một thời điểm. Khi nhiều luồng cùng runnable, bộ lập lịch (scheduler) chọn luồng được chạy, cho luồng đó sử dụng CPU trong một khoảng thời gian, rồi có thể chuyển sang luồng khác. Việc chuyển đổi này giúp các tác vụ cùng tiến triển, nhưng cũng tạo ra chi phí.

### 2.1. Chi phí chuyển ngữ cảnh

Khi chuyển CPU từ luồng này sang luồng khác, hệ điều hành phải lưu trạng thái thực thi của luồng hiện tại và khôi phục trạng thái của luồng tiếp theo. Quá trình đó được gọi là **chuyển ngữ cảnh (context switch)**. Nó cần thời gian xử lý và cập nhật trạng thái lập lịch, dù bản thân nó không hoàn thành thêm công việc của ứng dụng.

Ngoài chi phí trực tiếp, chuyển luồng có thể làm giảm hiệu quả của hệ thống phân cấp bộ nhớ:

- Dữ liệu và lệnh mà luồng trước vừa sử dụng có thể không còn nằm trong cache khi luồng khác chạy.
- Khi chuyển sang tiến trình có không gian địa chỉ khác, TLB có thể bị ảnh hưởng; việc chuyển sang luồng khác cũng có thể làm thay đổi dữ liệu hiện diện trong cache. Mức ảnh hưởng phụ thuộc kiến trúc CPU và các cơ chế như ASID/PCID.
- Nếu luồng được chuyển sang một lõi khác, dữ liệu trong cache của lõi trước có thể phải được truyền hoặc nạp lại. Trên hệ thống NUMA, việc chạy xa vùng nhớ gắn với CPU cũng có thể làm tăng độ trễ truy cập.

Không phải mọi context switch đều có chi phí giống nhau. Chuyển giữa các luồng cùng tiến trình có thể ít tốn kém hơn một số trường hợp chuyển giữa các tiến trình, nhưng vẫn có chi phí lập lịch và tác động đến cache.

### 2.2. Chi phí duy trì luồng

Mỗi luồng cần tài nguyên để lưu trạng thái và hỗ trợ thực thi. Tùy hệ điều hành và runtime, các tài nguyên này có thể gồm:

- Ngăn xếp (stack), thường được dành trước một vùng không gian địa chỉ và có thể chỉ sử dụng một phần bộ nhớ vật lý.
- Cấu trúc dữ liệu quản lý luồng trong kernel hoặc runtime.
- Thông tin lưu trữ cục bộ của luồng (thread-local storage), trạng thái lập lịch và các đối tượng đồng bộ liên quan.
- Bộ nhớ và công việc khởi tạo, kết thúc, đăng ký hoặc hủy đăng ký luồng.

Tạo hàng nghìn luồng có thể làm tăng mức dùng bộ nhớ, số đối tượng cần quản lý và thời gian dọn dẹp. Vì vậy, mô hình tạo một luồng mới cho mỗi yêu cầu thường khó mở rộng khi số yêu cầu tăng nhanh.

### 2.3. CPU bị chia nhỏ cho nhiều tác vụ

Với tác vụ CPU-bound, luồng runnable chủ yếu cần CPU để tính toán. Nếu số luồng loại này vượt xa `P`, chúng phải luân phiên sử dụng CPU. Tăng số luồng có thể tăng mức độ chờ trong hàng runnable và tần suất chuyển ngữ cảnh, trong khi năng lực tính toán vật lý không tăng theo.

Ví dụ, máy có 8 CPU logic và ứng dụng có 32 luồng CPU-bound luôn runnable. Tại một thời điểm, tối đa 8 luồng có thể chạy trên 8 CPU logic đó; các luồng còn lại chờ đến lượt. Nếu công việc nhỏ hoặc luồng chuyển đổi thường xuyên, phần chi phí điều phối có thể chiếm tỷ lệ đáng kể so với thời gian tính toán.

## 3. Chi phí tranh chấp tài nguyên

Oversubscription và tranh chấp tài nguyên thường xuất hiện cùng nhau, nhưng chúng là hai vấn đề khác nhau. Oversubscription mô tả số luồng cần CPU so với năng lực CPU. **Tranh chấp (contention)** xảy ra khi nhiều luồng cùng muốn sử dụng một tài nguyên có giới hạn, chẳng hạn khóa, vùng dữ liệu dùng chung, băng thông bộ nhớ hoặc thiết bị I/O.

### 3.1. Tranh chấp khóa

Giả sử nhiều luồng cùng cập nhật một bộ đếm dùng chung. Để tránh cập nhật đồng thời làm mất dữ liệu, chương trình bảo vệ thao tác bằng mutex. Khi một luồng giữ mutex, các luồng khác muốn vào vùng tới hạn phải chờ.

Nếu vùng tới hạn ngắn và ít cạnh tranh, mutex có thể có chi phí chấp nhận được. Nhưng khi nhiều luồng liên tục yêu cầu cùng một khóa:

1. Một luồng giữ khóa và thực hiện thao tác.
2. Các luồng còn lại phải chờ khóa được giải phóng; một số có thể bị đưa vào trạng thái ngủ.
3. Khi khóa được giải phóng, các luồng chờ cạnh tranh để giành quyền tiếp tục.
4. Công việc có thể bị tuần tự hóa quanh khóa, khiến việc thêm luồng không làm tăng thông lượng.

Nếu luồng giữ khóa bị tạm dừng hoặc mất CPU, các luồng đang chờ cũng có thể phải chờ lâu hơn. Một luồng ưu tiên thấp giữ khóa mà luồng ưu tiên cao cần có thể dẫn đến **đảo ngược ưu tiên (priority inversion)** nếu cơ chế đồng bộ và lập lịch không xử lý phù hợp.

### 3.2. Tranh chấp ngoài khóa

Không phải mọi điểm nghẽn đều do mutex. Nhiều luồng có thể tranh chấp:

- **Băng thông bộ nhớ:** nhiều lõi cùng đọc hoặc ghi dữ liệu lớn, khiến bộ nhớ trở thành điểm nghẽn.
- **Cache line:** các luồng cập nhật những biến khác nhau nhưng nằm trên cùng cache line. Cơ chế nhất quán cache phải liên tục chuyển quyền sở hữu cache line; hiện tượng này có thể gây false sharing.
- **Thiết bị I/O:** quá nhiều yêu cầu đồng thời có thể làm ổ đĩa, mạng hoặc dịch vụ phía sau quá tải.
- **Hàng đợi dùng chung:** nhiều luồng cùng thêm hoặc lấy phần tử từ một cấu trúc dữ liệu có khóa hoặc thao tác nguyên tử đắt đỏ.

Tăng số luồng trong các trường hợp này có thể chỉ làm tăng số bên tranh chấp, hàng đợi và độ trễ.

### 3.3. Phần tuần tự giới hạn mức tăng tốc

Ngay cả khi CPU còn năng lực, một phần công việc phải thực hiện tuần tự cũng giới hạn lợi ích của song song hóa. Nếu tỷ lệ công việc có thể song song là `p`, còn phần tuần tự là `1 - p`, giới hạn tăng tốc lý tưởng theo định luật Amdahl với `N` bộ xử lý là:

\[
S(N) \leq \frac{1}{(1-p) + \frac{p}{N}}
\]

Ví dụ, nếu 90% công việc có thể song song (`p = 0,9`), còn 10% phải tuần tự, tăng số CPU từ 8 lên rất nhiều vẫn không thể loại bỏ phần tuần tự. Tranh chấp khóa có thể làm phần công việc thực tế bị tuần tự hóa lớn hơn dự kiến, và chi phí lập lịch hay đồng bộ còn làm tốc độ thực tế thấp hơn giới hạn lý tưởng.

## 4. Chọn số luồng theo đặc điểm công việc

Không có một số luồng tối ưu áp dụng cho mọi chương trình. Cần xác định tác vụ dành phần lớn thời gian cho CPU, chờ I/O hay chờ tài nguyên dùng chung.

| Loại công việc | Đặc điểm | Cách chọn ban đầu |
|---|---|---|
| CPU-bound | Chủ yếu tính toán, ít chờ | Bắt đầu gần số CPU logic được cấp (`P`); thử thêm hoặc bớt tùy hiệu quả thực tế và đặc điểm SMT |
| I/O-bound | Thường chờ đĩa, mạng hoặc dịch vụ khác | Có thể dùng nhiều luồng hơn `P` để luồng khác làm việc khi một luồng đang chờ; cần giới hạn theo năng lực I/O và dịch vụ đích |
| Hỗn hợp | Có cả tính toán và thời gian chờ | Ước lượng theo tỷ lệ tính toán/chờ, sau đó đo và điều chỉnh |
| Tác vụ rất nhỏ | Thời gian xử lý mỗi tác vụ ngắn | Dùng nhóm worker và gom lô công việc để giảm chi phí tạo luồng, lập lịch và đồng bộ |

### 4.1. Ước lượng cho tác vụ có thời gian chờ

Với một số workload hỗn hợp, có thể dùng công thức kinh nghiệm sau để chọn điểm bắt đầu cho kích thước nhóm luồng:

\[
N \approx P \times \left(1 + \frac{W}{C}\right)
\]

Trong đó:

- `N` là số worker dự kiến.
- `P` là số CPU logic được cấp cho tiến trình.
- `W` là thời gian chờ trung bình của một tác vụ (ví dụ chờ I/O).
- `C` là thời gian CPU trung bình cần cho tác vụ đó.

Ví dụ, một dịch vụ có `P = 8`, mỗi tác vụ cần trung bình `C = 20 ms` CPU và chờ I/O `W = 60 ms`. Ước lượng ban đầu là:

\[
N \approx 8 \times \left(1 + \frac{60}{20}\right) = 32
\]

Con số 32 chỉ là điểm bắt đầu để thử nghiệm. Công thức giả định thời gian chờ có thể chồng lấp giữa các tác vụ và không làm quá tải tài nguyên khác. Nếu tất cả tác vụ cùng truy cập một cơ sở dữ liệu có giới hạn kết nối, tăng worker lên 32 có thể khiến cơ sở dữ liệu quá tải. Nếu dùng I/O bất đồng bộ, một số lượng nhỏ luồng có thể quản lý nhiều thao tác I/O đang chờ mà không cần một luồng cho mỗi thao tác.

Với workload CPU-bound, `W` gần bằng 0 nên công thức đưa ra giá trị gần `P`. Đây là lý do nhóm worker cho tính toán thường bắt đầu quanh số CPU logic được cấp, sau đó được điều chỉnh theo benchmark.

### 4.2. Ví dụ so sánh

Xét máy có 8 CPU logic và hai ứng dụng:

- **Ứng dụng nén dữ liệu:** 32 tác vụ nén đều sẵn sàng tính toán. Tại một thời điểm chỉ tối đa 8 tác vụ chạy trên 8 CPU logic; 24 tác vụ còn lại chờ CPU. Tạo thêm luồng không làm máy có thêm năng lực tính toán và có thể tăng chi phí chuyển ngữ cảnh.
- **Dịch vụ lấy ảnh từ kho lưu trữ:** có 32 yêu cầu, nhưng mỗi yêu cầu thường chờ đọc dữ liệu. Trong lúc một số worker chờ I/O, các worker khác có thể sử dụng CPU để xử lý ảnh. Nhiều worker hơn 8 có thể tăng mức chồng lấp giữa chờ và tính toán, miễn là kho lưu trữ và mạng chịu được tải.

Hai ứng dụng có cùng số luồng nhưng hành vi rất khác nhau. Số luồng cần thiết phụ thuộc vào số luồng runnable, thời gian chờ và tài nguyên đang bị tranh chấp.

## 5. Cách hạn chế oversubscription và contention

### 5.1. Dùng thread pool có giới hạn

Thay vì tạo luồng mới cho từng tác vụ, ứng dụng có thể tạo một **thread pool** gồm số worker hữu hạn. Các tác vụ được đưa vào hàng đợi và worker lấy tác vụ để xử lý. Pool giúp tái sử dụng luồng, kiểm soát số luồng hoạt động và giảm chi phí khởi tạo liên tục.

Hàng đợi cũng cần giới hạn. Nếu tốc độ nhận tác vụ luôn cao hơn tốc độ xử lý, hàng đợi không giới hạn sẽ tiếp tục tăng, tiêu thụ bộ nhớ và làm độ trễ ngày càng lớn. Cơ chế **backpressure** có thể làm chậm bên gửi, từ chối yêu cầu hoặc giới hạn số tác vụ đang chờ để hệ thống không nhận nhiều việc hơn khả năng xử lý.

### 5.2. Tách nhóm tác vụ theo đặc điểm

Một pool duy nhất có thể không phù hợp khi chương trình có nhiều loại tác vụ. Ví dụ, tác vụ CPU-bound chiếm hết worker có thể khiến tác vụ I/O-bound quan trọng phải chờ. Có thể dùng pool riêng với giới hạn riêng cho tính toán, I/O hoặc tác vụ nền. Giới hạn cần tính đến tài nguyên dùng chung để các pool cộng lại không tạo ra quá nhiều luồng hoặc yêu cầu đồng thời.

### 5.3. Giảm thời gian tranh chấp

- Giữ vùng tới hạn ngắn; không thực hiện I/O hoặc thao tác chậm khi đang giữ khóa.
- Giảm dữ liệu dùng chung bằng cách chia nhỏ trạng thái (sharding), dùng dữ liệu bất biến hoặc gom kết quả cục bộ rồi hợp nhất.
- Chọn cấu trúc dữ liệu đồng bộ phù hợp; tránh một khóa toàn cục nếu có thể phân vùng công việc.
- Hạn chế cập nhật thường xuyên các biến nằm sát nhau trong bộ nhớ nếu chúng gây false sharing.
- Gom các thao tác nhỏ thành lô khi chi phí đồng bộ hoặc gửi yêu cầu lớn so với phần việc thực tế.

### 5.4. Cân nhắc I/O bất đồng bộ

Với nhiều kết nối mạng hoặc thao tác I/O có thời gian chờ dài, mô hình bất đồng bộ (asynchronous I/O) cho phép một số ít luồng điều phối nhiều thao tác đang chờ. Khi một thao tác hoàn tất, chương trình tiếp tục xử lý sự kiện tương ứng. Cách này giảm nhu cầu duy trì một luồng bị chặn cho mỗi kết nối, nhưng đòi hỏi quản lý trạng thái và luồng điều khiển bất đồng bộ rõ ràng.

## 6. Đo lường trước khi điều chỉnh

Không nên quyết định số luồng chỉ dựa trên số lõi CPU hoặc một công thức. Hãy thử nghiệm với tải gần thực tế và quan sát cả thông lượng lẫn độ trễ.

Các chỉ số hữu ích gồm:

| Chỉ số | Điều cần tìm hiểu |
|---|---|
| Throughput (thông lượng) | Số tác vụ hoặc yêu cầu hoàn thành trong một đơn vị thời gian có tăng khi thêm worker không? |
| Latency p50, p95, p99 | Độ trễ điển hình và độ trễ ở nhóm yêu cầu chậm có tăng do hàng đợi hoặc tranh chấp không? |
| CPU utilization | CPU có bận thực hiện công việc hữu ích hay chủ yếu bận điều phối và chờ? CPU thấp có thể cho thấy workload đang chờ I/O hoặc khóa. |
| Run queue / số luồng runnable | Có nhiều luồng sẵn sàng chạy hơn số CPU logic trong thời gian dài không? |
| Context switches | Tần suất chuyển ngữ cảnh có tăng mạnh khi tăng số worker không? Cần diễn giải cùng throughput và latency. |
| Lock wait time | Luồng dành bao nhiêu thời gian chờ khóa và khóa nào là điểm nóng? |
| Memory và stack | Số luồng có làm tăng đáng kể bộ nhớ dành riêng hoặc bộ nhớ thực dùng không? |
| I/O và dịch vụ phụ thuộc | Thiết bị, mạng, cơ sở dữ liệu hoặc dịch vụ đích có bị bão hòa không? |

Một quy trình thử nghiệm đơn giản:

1. Đo mốc ban đầu với tải đại diện và số worker hiện tại.
2. Thử một số cấu hình quanh `P`, chẳng hạn `P/2`, `P`, `2P` và `4P` (làm tròn phù hợp, đồng thời đặt giới hạn an toàn cho workload).
3. Giữ nguyên dữ liệu, thời gian chạy và mức tải giữa các lần thử; chờ hệ thống ổn định trước khi lấy số liệu.
4. So sánh throughput, p95/p99 latency, run queue, context switches, thời gian chờ khóa và mức dùng bộ nhớ.
5. Chọn cấu hình đáp ứng mục tiêu độ trễ và thông lượng, đồng thời còn dư địa khi tải tăng.

Nếu tăng worker mà throughput gần như không đổi nhưng p95/p99 latency và số lần chuyển ngữ cảnh tăng, hệ thống có thể đang chịu oversubscription hoặc một điểm nghẽn khác. Nếu CPU còn thấp nhưng luồng chờ khóa nhiều, cần xử lý contention. Nếu thời gian chờ I/O tăng và thiết bị đã bão hòa, tăng số worker thường chỉ làm hàng đợi dài hơn.

## 7. Những điểm cần ghi nhớ

- Tổng số luồng và số luồng runnable là hai đại lượng khác nhau. Oversubscription CPU xảy ra khi có nhiều luồng cần CPU hơn số CPU logic được cấp.
- Với công việc CPU-bound, số worker ban đầu thường gần `P`. Với công việc có nhiều thời gian chờ I/O, có thể cần nhiều worker hơn, nhưng phải xét giới hạn của thiết bị và dịch vụ phụ thuộc.
- Mỗi luồng có chi phí duy trì; chuyển ngữ cảnh, ảnh hưởng cache, đồng bộ và tranh chấp có thể làm hiệu năng giảm khi thêm luồng.
- Thread pool có giới hạn, hàng đợi có backpressure, giảm dữ liệu dùng chung và I/O bất đồng bộ là các cách kiểm soát tải.
- Số luồng phù hợp phải được xác định bằng đo lường trên workload thực tế, với cả throughput và latency.

Khi phân tích hiệu năng một chương trình đa luồng, hãy lần lượt hỏi: có bao nhiêu CPU logic thực sự được cấp, bao nhiêu luồng đang runnable, các luồng dành thời gian cho tính toán hay chờ đợi, và chúng có đang tranh chấp cùng một tài nguyên hay không. Những câu hỏi đó giúp xác định liệu vấn đề nằm ở số luồng, lập lịch, đồng bộ hay năng lực của tài nguyên phía sau.
