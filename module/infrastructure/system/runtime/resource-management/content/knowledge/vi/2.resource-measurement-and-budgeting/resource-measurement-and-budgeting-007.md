# Áp dụng định luật Little khi ước lượng số tác vụ đang xử lý

## 1. Bài toán cần ước lượng

Khi một ứng dụng nhận request, message hoặc công việc nền, một phần công việc có thể đang chờ trong hàng đợi, một phần đang được thread thực thi và một phần đang chờ tài nguyên bên ngoài như connection cơ sở dữ liệu hoặc socket. Số lượng công việc đồng thời ảnh hưởng trực tiếp đến heap, thread, connection pool, buffer và độ trễ của hệ thống.

Nếu chỉ nhìn số request mỗi giây, ta chưa biết tại một thời điểm có bao nhiêu request còn tồn tại trong hệ thống. Cùng một tốc độ 100 request mỗi giây, hệ thống có thời gian xử lý trung bình 50 ms sẽ cần số công việc đồng thời khác với hệ thống mất 800 ms cho mỗi request.

Định luật Little cung cấp cách liên hệ ba đại lượng có thể đo được:

- Tốc độ công việc đi qua hệ thống.
- Thời gian trung bình một công việc ở trong hệ thống.
- Số công việc trung bình đang tồn tại trong hệ thống.

Định luật này hữu ích khi lập ngân sách tài nguyên runtime vì nó chuyển lưu lượng và độ trễ thành một ước lượng về mức đồng thời. Tuy nhiên, cần xác định đúng ranh giới hệ thống và loại thời gian đang đo. Số công việc đang chờ, số công việc đang thực thi và số công việc đang giữ connection là những đại lượng khác nhau.

## 2. Công thức và ý nghĩa

Định luật Little được viết như sau:

\[
L = \lambda \times W
\]

Trong đó:

- `L` là số công việc trung bình bên trong hệ thống trong một thời điểm bất kỳ. Đại lượng này có đơn vị là công việc.
- `λ` (lambda) là tốc độ công việc đi vào và đi qua hệ thống ổn định, thường đo bằng request/giây, message/giây hoặc tác vụ/giây.
- `W` là thời gian trung bình một công việc ở trong ranh giới hệ thống đang xét, tính bằng giây, mili giây hoặc một đơn vị thời gian nhất quán khác.

Ví dụ, nếu một dịch vụ tiếp nhận và hoàn tất trung bình 80 request mỗi giây, mỗi request ở trong dịch vụ trung bình 0,5 giây, thì số request trung bình đang ở trong dịch vụ là:

\[
L = 80\;\text{request/s} \times 0{,}5\;\text{s}
  = 40\;\text{request}
\]

Như vậy, trung bình có khoảng 40 request đang tồn tại bên trong ranh giới dịch vụ tại một thời điểm. Đây là số trung bình theo thời gian, không có nghĩa mọi thời điểm đều có đúng 40 request.

Có thể biến đổi công thức để tìm đại lượng còn thiếu:

\[
\lambda = \frac{L}{W}
\qquad
W = \frac{L}{\lambda}
\]

Nếu đo được số công việc trung bình và thời gian trung bình, ta có thể suy ra tốc độ xử lý. Nếu biết tốc độ và muốn giới hạn số công việc đồng thời, ta có thể suy ra ngân sách thời gian trung bình tương ứng.

### 2.1. Kiểm tra đơn vị trước khi tính

Đơn vị phải triệt tiêu đúng. Nếu `λ` được đo bằng request/giây thì `W` phải được đổi sang giây. Nếu độ trễ được đo bằng mili giây, cần chia cho 1.000 trước khi nhân với tốc độ request/giây.

Ví dụ:

\[
150\;\text{request/s} \times 200\;\text{ms}
= 150 \times 0{,}2 = 30\;\text{request}
\]

Một lỗi phổ biến là nhân trực tiếp 150 request/giây với 200 mili giây rồi kết luận có 30.000 request đồng thời. Kết quả đó sai vì đơn vị thời gian chưa được quy đổi.

## 3. Phân biệt công việc trong hệ thống, đang chờ và đang phục vụ

Trong vận hành, cụm từ “đang xử lý” có thể chỉ tất cả công việc chưa hoàn tất hoặc chỉ công việc đang chiếm worker. Cần nói rõ đại lượng nào được tính.

Với một hệ thống có hàng đợi và giai đoạn thực thi, thời gian ở trong hệ thống có thể tách thành:

\[
W = W_q + S
\]

Trong đó `Wq` là thời gian chờ trước khi được phục vụ và `S` là thời gian phục vụ. Áp dụng định luật Little cho từng phần:

\[
L_q = \lambda \times W_q
\]

\[
L_s = \lambda \times S
\]

Với cùng một luồng công việc ổn định:

\[
L = L_q + L_s
\]

`Lq` là số công việc trung bình đang chờ; `Ls` là số công việc trung bình đang được phục vụ. Nếu một công việc có thể chờ I/O bên trong worker hoặc giữ tài nguyên qua nhiều giai đoạn, phải định nghĩa ranh giới phục vụ theo cách đo thực tế của hệ thống.

**Ví dụ:** Một API nhận 120 request/giây. Thời gian trung bình từ lúc request được nhận đến lúc hoàn tất là 250 ms, trong đó thời gian chờ trong queue là 50 ms và thời gian phục vụ là 200 ms.

Đổi sang giây và tính:

\[
L = 120 \times 0{,}25 = 30\;\text{request}
\]

\[
L_q = 120 \times 0{,}05 = 6\;\text{request}
\]

\[
L_s = 120 \times 0{,}20 = 24\;\text{request}
\]

Trung bình có 30 request trong hệ thống: khoảng 6 request chờ và 24 request đang được phục vụ. Nếu dùng `L = 30` làm số worker cần tạo, ta đã tính cả request đang chờ vào số worker bận và có thể cấp phát thừa. Khi ước lượng worker đang bận, cần dùng thời gian worker thực sự bị chiếm dụng.

| Đại lượng | Công thức | Ý nghĩa vận hành |
|---|---|---|
| Tổng công việc trong hệ thống | `L = λ × W` | Công việc đang chờ cộng công việc đang được phục vụ |
| Công việc đang chờ | `Lq = λ × Wq` | Backlog trung bình trong hàng đợi |
| Công việc đang được phục vụ | `Ls = λ × S` | Số vị trí phục vụ trung bình đang bận, nếu `S` đo đúng thời gian chiếm dụng vị trí đó |

## 4. Đo đầu vào để áp dụng định luật Little

Muốn phép tính có ý nghĩa, ba đại lượng phải mô tả cùng một luồng công việc và cùng ranh giới hệ thống.

### 4.1. Đo tốc độ công việc `λ`

Tốc độ công việc thường được đo bằng số công việc đi vào một ranh giới trong một đơn vị thời gian. Trong một hệ thống ổn định, tốc độ đến trung bình và tốc độ hoàn tất trung bình sẽ xấp xỉ nhau trong khoảng đo đủ dài.

Ví dụ, trong 5 phút có 36.000 request được chấp nhận:

\[
\lambda = \frac{36.000}{300} = 120\;\text{request/s}
\]

Hãy phân biệt các loại tốc độ:

- **Tốc độ đến:** số request hoặc message được gửi tới hệ thống.
- **Tốc độ được chấp nhận:** số công việc được hệ thống nhận vào để xử lý sau khi áp dụng admission control.
- **Throughput hoàn tất:** số công việc hoàn tất trong một đơn vị thời gian.
- **Tốc độ retry:** số lần thử bổ sung do lỗi hoặc timeout.

Nếu hệ thống từ chối hoặc loại bỏ một phần request, không thể lấy tốc độ đến bên ngoài rồi ghép với latency chỉ đo trên các request đã được chấp nhận mà không giải thích khác biệt. Để tính số công việc bên trong một queue hoặc dịch vụ, hãy dùng tốc độ đi vào ranh giới đó. Với hệ thống ổn định, throughput hoàn tất tương ứng là một cách kiểm tra chéo.

Retry và fan-out cũng cần được tính đúng. Một request nghiệp vụ có thể tạo ba lời gọi downstream; ở ranh giới của dịch vụ downstream, luồng công việc là các lời gọi đó chứ không còn là một request ban đầu. Nếu retry tạo thêm lần thực thi, mỗi lần thử tiêu thụ tài nguyên và phải được tính vào tốc độ công việc của thành phần nhận retry.

### 4.2. Đo thời gian trung bình `W`

`W` là thời gian từ lúc công việc đi vào đến lúc rời khỏi đúng ranh giới đang đo. Với một request HTTP, có thể đo từ lúc server chấp nhận request đến lúc response hoàn tất. Với message queue, có thể đo từ lúc message được enqueue đến lúc được ack hoặc chuyển sang trạng thái hoàn tất, tùy câu hỏi cần trả lời.

Không được trộn thời gian ở các ranh giới khác nhau. Ví dụ, nếu `λ` là số request được nhận tại gateway thì `W` cũng phải là thời gian từ gateway nhận đến khi request rời gateway. Nếu muốn tính số request trong một service nội bộ, hãy đo tốc độ và thời gian của riêng service đó.

Dùng thời gian trung bình số học trên cùng tập công việc. Percentile như p95 và p99 hữu ích để đánh giá trải nghiệm đuôi, nhưng không thay trực tiếp cho `W` trong định luật Little. Không lấy p99 nhân với throughput rồi gọi kết quả là số công việc trung bình.

Với request có thời gian xử lý rất khác nhau, nên phân nhóm theo loại công việc hoặc tuyến xử lý. Một endpoint đọc cache nhanh và một endpoint xuất báo cáo lâu có thể có thời gian lưu lại rất khác nhau; gộp chúng thành một trung bình duy nhất có thể che khuất nhóm chiếm nhiều tài nguyên.

### 4.3. Đo thời gian theo tài nguyên

Thời gian một request ở trong hệ thống không nhất thiết bằng thời gian nó giữ từng loại tài nguyên. Một request có thể tồn tại 400 ms nhưng chỉ mượn database connection trong 30 ms.

Để ước lượng mức đồng thời của một tài nguyên, dùng tốc độ đi vào phạm vi sử dụng tài nguyên đó nhân với thời gian trung bình tài nguyên bị giữ:

\[
L_{resource} = \lambda_{resource} \times H_{resource}
\]

Trong đó `Hresource` là thời gian trung bình một lượt sử dụng giữ tài nguyên. Đây là cách áp dụng định luật Little cho ranh giới tài nguyên.

Ví dụ, một API xử lý 60 request/giây; mỗi request mượn một connection database trong trung bình 40 ms:

\[
L_{connection} = 60 \times 0{,}04 = 2{,}4
\]

Mức sử dụng trung bình tương ứng khoảng 2,4 connection đang được mượn. Đây là mức trung bình, không phải cấu hình pool khuyến nghị cuối cùng. Khi chọn kích thước pool, vẫn phải tính đến tải đỉnh, phân bố thời gian giữ connection, transaction, truy vấn đồng thời, thời gian chờ cho phép và giới hạn của database.

Tương tự, để tính số buffer đang được giữ, dùng tốc độ cấp phát/lấy buffer nhân với thời gian giữ buffer. Để tính số socket đang mở, dùng tốc độ tạo kết nối nhân với thời gian sống trung bình của kết nối trong ranh giới đó. Với mỗi tài nguyên, phải đo đúng thời gian chiếm dụng của chính tài nguyên ấy.

## 5. Ví dụ lập ngân sách tài nguyên runtime

Giả sử một dịch vụ xử lý 100 tác vụ mỗi giây. Mỗi tác vụ có thời gian tồn tại trung bình 400 ms, gồm 100 ms chờ và 300 ms thực thi. Trong thời gian thực thi, tác vụ giữ một buffer trong 120 ms và mượn database connection trong 40 ms. Giả sử mỗi tác vụ tạo đúng một lượt sử dụng từng tài nguyên đó.

Các ước lượng trung bình:

| Đại lượng | Phép tính | Kết quả trung bình |
|---|---:|---:|
| Tác vụ trong toàn hệ thống | `100 × 0,4` | 40 tác vụ |
| Tác vụ đang chờ | `100 × 0,1` | 10 tác vụ |
| Tác vụ đang thực thi | `100 × 0,3` | 30 tác vụ |
| Buffer đang được giữ | `100 × 0,12` | 12 buffer |
| Database connection đang được mượn | `100 × 0,04` | 4 connection |

Nếu mỗi tác vụ đang tồn tại giữ trung bình 24 KiB dữ liệu riêng, lượng dữ liệu gắn với tác vụ đang tồn tại có thể ước lượng sơ bộ:

\[
40 \times 24\;\text{KiB} = 960\;\text{KiB}
\]

Con số này chỉ phản ánh phần dữ liệu riêng trung bình của các tác vụ đang tồn tại. Ngân sách heap thực tế còn phải cộng object dùng chung, overhead của object, queue node, cache, dữ liệu tạm, cấu trúc framework và phần dự phòng cho biến động tải. Nếu payload có kích thước phân bố lệch, cần đo lượng byte thực tế thay vì chỉ nhân với một giá trị đại diện.

Ví dụ cho thấy không nên dùng một số đồng thời duy nhất để cấu hình mọi loại tài nguyên. Hệ thống có 40 tác vụ trong toàn hệ thống, khoảng 30 tác vụ đang thực thi, 12 buffer đang được giữ và 4 database connection đang được mượn theo các giả định trên. Mỗi tài nguyên có thời gian chiếm dụng và giới hạn riêng.

## 6. Từ số công việc đồng thời đến số worker

Định luật Little cho biết số vị trí phục vụ trung bình đang bận khi biết tốc độ công việc và thời gian phục vụ. Nó không tự động xác định số worker cần cấu hình, vì worker còn phụ thuộc vào mục tiêu sử dụng, loại công việc, thời gian chờ, khả năng chạy song song và giới hạn của dependency.

Với `c` worker tương đương, mỗi worker chỉ phục vụ một công việc tại một thời điểm và thời gian chiếm dụng worker trung bình là `S`, năng lực phục vụ lý thuyết gần đúng là:

\[
\mu_{capacity} \approx \frac{c}{S}
\]

Nếu tốc độ đến là `λ`, mức sử dụng trung bình xấp xỉ:

\[
\rho \approx \frac{\lambda S}{c}
\]

Để giữ mức sử dụng mục tiêu `ρtarget`, có thể dùng phép ước lượng ban đầu:

\[
c \geq \frac{\lambda S}{\rho_{target}}
\]

Ví dụ, hệ thống nhận 100 tác vụ/giây, mỗi tác vụ chiếm worker trung bình 80 ms và mục tiêu sử dụng worker là 70%:

\[
c \geq \frac{100 \times 0{,}08}{0{,}70}
  = 11{,}43
\]

Do số worker là số nguyên, có thể bắt đầu thử nghiệm với ít nhất 12 worker, sau đó kiểm thử tải và điều chỉnh theo latency, queue depth, CPU, thời gian chờ và khả năng của dependency. Đây chỉ là ước lượng năng lực trung bình. Nó chưa mô hình hóa burst, độ biến thiên thời gian xử lý, phân phối request, tác vụ bị block hoặc hiệu ứng khi nhiều worker tranh chấp CPU.

Với công việc CPU-bound, thời gian chiếm dụng CPU và số core khả dụng là yếu tố quan trọng. Với công việc I/O-bound, thread có thể tồn tại trong thời gian chờ mạng nhưng không tiêu thụ CPU liên tục. Với mô hình bất đồng bộ, số request in-flight có thể lớn hơn số thread đang chạy. Do đó, phải xác định worker đang được tính là thread, slot xử lý, coroutine hay một đơn vị thực thi khác.

Không nên đặt `ρtarget` sát 100% chỉ vì công thức cho phép. Khi hệ thống tiến gần bão hòa, một biến động nhỏ về tốc độ đến hoặc thời gian phục vụ có thể làm queue và latency tăng mạnh. Mức dự phòng cần được xác định qua tải thực tế và yêu cầu dịch vụ.

## 7. Kiểm tra điều kiện áp dụng và giới hạn

Định luật Little áp dụng cho một luồng công việc ổn định trong một ranh giới xác định, với các giá trị trung bình dài hạn hữu hạn. Trong thực tế, điều đó có nghĩa cần kiểm tra các điều kiện sau:

1. **Ranh giới rõ ràng:** xác định điểm công việc đi vào và điểm nó rời khỏi hệ thống.
2. **Cùng một loại công việc:** tốc độ và thời gian đo phải thuộc cùng population, bao gồm cùng chính sách retry, loại trừ và admission control.
3. **Hệ thống đủ ổn định trong cửa sổ đo:** queue không tăng liên tục và tốc độ đến không vượt khả năng xử lý trong thời gian dài.
4. **Dùng trung bình phù hợp:** tốc độ và thời gian phải được lấy trên cửa sổ đủ dài để giảm ảnh hưởng của dao động ngắn hạn.
5. **Đơn vị nhất quán:** đổi mili giây, giây, phút về cùng đơn vị trước khi tính.

Nếu tốc độ đến liên tục lớn hơn năng lực hoàn tất, backlog sẽ tăng theo thời gian. Hệ thống không ở trạng thái ổn định và không có một giá trị `L` hữu hạn đại diện cho queue đang tăng mãi. Khi đó, phép nhân throughput quan sát được với latency của các công việc đã hoàn tất có thể mô tả phần công việc được phục vụ, nhưng không phản ánh đầy đủ backlog đang tích lũy.

Tải có tính burst cũng cần được xem xét riêng. Một hệ thống có trung bình 100 request/giây có thể nhận 1.000 request trong một giây rồi gần như không có request ở giây kế tiếp. Định luật Little mô tả quan hệ trung bình, không cho biết queue cần chịu được burst lớn nhất hoặc buffer cần chứa bao nhiêu request trong một đợt tăng tải.

Các percentile p95/p99, histogram và time series vẫn cần thiết để đánh giá đuôi độ trễ, burst và sự không đồng nhất. Little's Law không thay thế mô hình hàng đợi, kiểm thử tải hoặc giới hạn an toàn.

## 8. Quy trình áp dụng trong vận hành

Có thể áp dụng quy trình sau khi lập ngân sách cho một endpoint, worker pool hoặc dependency:

1. Chọn ranh giới cần đo: toàn request, queue, giai đoạn thực thi, connection pool hoặc một loại buffer.
2. Chọn đơn vị công việc: request, message, batch, lần gọi downstream hay lượt mượn tài nguyên.
3. Đo tốc độ công việc được nhận và hoàn tất trong một cửa sổ tải đại diện; ghi nhận số bị từ chối, lỗi và retry.
4. Đo thời gian trung bình từ lúc vào đến lúc ra khỏi ranh giới đó. Nếu cần, tách thời gian chờ và thời gian phục vụ.
5. Tính `L = λ × W`; kiểm tra đơn vị và so sánh kết quả với số in-flight, queue depth hoặc active resource đang quan sát.
6. Lặp lại phép tính riêng cho thread, connection, buffer hoặc tài nguyên khác bằng thời gian chiếm dụng tương ứng.
7. Đối chiếu với heap, CPU, thread, connection pool, file/socket, queue wait và latency p50/p95/p99.
8. Kiểm thử tải bình thường, tải đỉnh, burst, dependency chậm và tình huống retry; điều chỉnh giới hạn và chính sách từ chối/backpressure.

Nếu kết quả tính toán khác xa số liệu đo trực tiếp, hãy kiểm tra ranh giới, đơn vị, thời gian lấy mẫu, request bị loại bỏ, retry, công việc chạy qua nhiều giai đoạn hoặc số liệu latency chưa tính đủ thời gian chờ. Không nên điều chỉnh pool chỉ để làm cho hai con số khớp nhau khi chưa hiểu nguyên nhân.

## 9. Ví dụ sử dụng với các thành phần runtime

### 9.1. Thread pool

Để ước lượng số thread bận, đo tốc độ công việc đi vào executor và thời gian trung bình một task thực sự chiếm worker. Nếu task chờ I/O trong khi vẫn giữ thread, khoảng chờ đó cũng là thời gian chiếm worker. Nếu task nhường thread trong lúc chờ bất đồng bộ, chỉ tính phần thời gian thread thực sự bị chiếm.

Theo dõi số active thread, queue depth, queue wait, task duration, rejection và CPU. Một queue tăng cùng active thread chạm giới hạn cho thấy năng lực thực thi không theo kịp tốc độ đến. Một queue tăng nhưng CPU thấp có thể chỉ ra worker đang chờ I/O hoặc dependency.

### 9.2. Connection pool

Tốc độ cần dùng là tốc độ các thao tác thực sự mượn connection, không nhất thiết là tốc độ HTTP request. Thời gian cần dùng là thời gian từ lúc lấy connection đến lúc trả connection. Nếu một request chỉ truy cập database ở một nhánh điều kiện, hoặc một request có nhiều truy vấn, phải đo số lượt mượn thực tế.

So sánh số connection active trung bình dự tính với active connection, pending borrower, acquire latency và thời gian giữ connection. Nếu active connection thấp nhưng request vẫn chờ, điểm nghẽn có thể nằm ở thread pool, queue hoặc dependency khác. Nếu connection bị giữ lâu, hãy kiểm tra truy vấn, transaction và việc thực hiện I/O bên ngoài trong lúc đang mượn connection.

### 9.3. Queue và buffer

Với queue, `Lq = λ × Wq` giúp ước lượng số phần tử trung bình đang chờ. Kết hợp số phần tử này với kích thước payload trung bình để ước lượng bộ nhớ queue. Cần đo kích thước thực tế của object graph và metadata của queue; payload lớn nhỏ khác nhau có thể khiến phép nhân với kích thước trung bình đánh giá thiếu phần đuôi.

Với buffer pool, đo tốc độ lấy buffer và thời gian từ lúc lấy đến lúc trả. Nhân hai giá trị cho số buffer đang được giữ trung bình. Giới hạn pool cần xét thêm kích thước mỗi buffer, phân bố thời gian giữ, số tác vụ đồng thời và hành vi khi pool cạn.

## 10. Các sai lầm thường gặp

- **Dùng latency p95 thay cho thời gian trung bình:** kết quả không còn là ước lượng số công việc trung bình theo định luật Little. Hãy dùng mean cho phép tính và percentile cho phân tích đuôi.
- **Dùng tốc độ đến của gateway với latency của database:** hai đại lượng thuộc hai ranh giới khác nhau. Đo tốc độ truy vấn và thời gian giữ connection ở database.
- **Đồng nhất in-flight với worker đang bận:** in-flight bao gồm cả công việc đang chờ. Tách `Lq` và `Ls` trước khi cấu hình worker.
- **Bỏ qua retry:** một request nghiệp vụ có thể tạo nhiều lần thử và tiêu thụ tài nguyên nhiều lần. Đếm lượt thử tại thành phần nhận chúng.
- **Coi giá trị trung bình là giới hạn cực đại:** trung bình không mô tả burst hoặc đuôi phân bố. Dùng tải đỉnh, percentile và headroom khi đặt giới hạn.
- **Tăng pool theo số request đồng thời:** connection, thread và buffer có thời gian chiếm dụng khác nhau. Tính riêng cho từng tài nguyên.
- **Áp dụng công thức khi backlog đang tăng vô hạn:** hệ thống chưa ổn định. Trước tiên phải kiểm soát tải, tăng năng lực hoặc từ chối công việc có chủ đích.
- **Không kiểm tra đơn vị:** nhân request/giây với mili giây mà không đổi đơn vị tạo kết quả sai nhiều bậc độ lớn.

## 11. Checklist trước khi chốt ngân sách

- Ranh giới hệ thống và đơn vị công việc đã được xác định chưa?
- Tốc độ đo là tốc độ đến, tốc độ được chấp nhận hay throughput hoàn tất?
- Các request bị từ chối, lỗi, retry và fan-out đã được tính đúng chưa?
- Thời gian `W` là trung bình trên cùng tập công việc và cùng ranh giới chưa?
- Đã tách thời gian chờ, thời gian phục vụ và thời gian giữ từng tài nguyên chưa?
- Đơn vị tốc độ và thời gian đã thống nhất chưa?
- Queue có ổn định trong cửa sổ đo không, hay backlog đang tăng?
- Kết quả tính toán có được so sánh với metrics thực tế không?
- Giới hạn có xét burst, p95/p99, tải đỉnh, dependency và phần dự phòng không?
- Đã kiểm thử hành vi khi pool hoặc queue đầy, timeout và backpressure chưa?

## 12. Kết luận

Định luật Little `L = λ × W` giúp chuyển tốc độ công việc và thời gian lưu lại thành số công việc trung bình đang tồn tại trong một ranh giới hệ thống. Khi tách thời gian chờ và thời gian phục vụ, ta có thể ước lượng riêng backlog và số vị trí phục vụ đang bận. Khi áp dụng cùng nguyên tắc cho thời gian giữ thread, connection hoặc buffer, ta có được ngân sách đồng thời phù hợp hơn cho từng tài nguyên runtime.

Kết quả là giá trị trung bình trong điều kiện ổn định. Nó cần được đối chiếu với metrics, tải đỉnh, độ trễ đuôi, giới hạn dependency và kiểm thử thực tế trước khi dùng để cấu hình thread pool, connection pool, queue hoặc bộ đệm.
