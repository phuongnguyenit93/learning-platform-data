# Nút thắt tài nguyên và sự khác nhau giữa bão hòa với sử dụng cao

Một máy tính có thể sử dụng CPU ở mức 90%, RAM gần đầy hoặc liên kết mạng truyền dữ liệu gần tốc độ tối đa mà vẫn phục vụ công việc đúng thời hạn. Ngược lại, một hệ thống có CPU chỉ bận 30% vẫn có thể phản hồi rất chậm vì các luồng đang chờ ổ đĩa, mạng hoặc một khóa dùng chung. Vì vậy, **mức sử dụng cao không tự động đồng nghĩa với bão hòa**, và một con số utilization đơn lẻ không đủ để xác định nút thắt hiệu năng.

Để đánh giá đúng, cần xem tài nguyên đang bận bao nhiêu, có yêu cầu nào phải chờ hay bị từ chối không, độ trễ và thông lượng thay đổi ra sao, đồng thời đối chiếu với mục tiêu dịch vụ. Một tài nguyên bão hòa là tài nguyên mà nhu cầu hiện tại đã chạm hoặc vượt khả năng phục vụ trong điều kiện quan sát, khiến hàng đợi, thời gian chờ, lỗi hoặc việc từ chối yêu cầu tăng lên.

Trong nền tảng hệ thống máy tính, nút thắt có thể nằm ở năng lực xử lý, bộ nhớ, lưu trữ, kết nối hoặc cơ chế đồng bộ. Các tài nguyên phối hợp với nhau nên nút thắt có thể di chuyển sau khi tối ưu một thành phần. Bài này trình bày cách phân biệt mức sử dụng cao với bão hòa, cách nhận diện tranh chấp và cách đo để tìm giới hạn thực sự của một hệ thống.

## 1. Tài nguyên, tải và hiệu năng

### Tài nguyên hệ thống

Tài nguyên là năng lực hữu hạn mà chương trình sử dụng để hoàn thành công việc. Những nhóm thường gặp gồm:

| Tài nguyên | Năng lực được cung cấp | Ví dụ giới hạn |
|---|---|---|
| CPU | Thời gian thực thi trên các lõi xử lý. | Số lõi, tốc độ thực thi, giới hạn nhiệt/điện năng. |
| Bộ nhớ | Dung lượng và băng thông để giữ/truy cập dữ liệu đang hoạt động. | RAM khả dụng, băng thông RAM, độ trễ và áp lực cấp phát. |
| Lưu trữ | Khả năng đọc/ghi dữ liệu bền vững. | IOPS, throughput, độ trễ thiết bị, hàng đợi I/O. |
| Mạng | Khả năng truyền dữ liệu giữa các điểm. | Tốc độ liên kết, hàng đợi, mất gói, độ trễ đường truyền. |
| Khóa đồng bộ | Quyền truy cập tuần tự vào trạng thái dùng chung. | Thời gian giữ khóa, số luồng chờ, chính sách cấp khóa. |
| Bộ tăng tốc/thiết bị | Năng lực tính toán hoặc xử lý chuyên dụng. | Số đơn vị thực thi, bộ nhớ thiết bị, hàng đợi lệnh. |

Một tài nguyên có thể là phần cứng vật lý, tài nguyên logic hoặc một điểm phục vụ trong phần mềm. Ví dụ, CPU vật lý cung cấp thời gian chạy cho nhiều luồng; một hàng đợi công việc trong ứng dụng cũng là tài nguyên có năng lực phục vụ hữu hạn.

### Tải công việc

**Tải công việc** (*workload*) mô tả lượng và đặc tính công việc mà hệ thống phải xử lý. Cần phân biệt:

- **Tốc độ đến (arrival rate):** số yêu cầu hoặc lượng dữ liệu đến trong một đơn vị thời gian.
- **Tốc độ phục vụ (service rate):** số yêu cầu hoặc lượng dữ liệu mà tài nguyên có thể xử lý trong một đơn vị thời gian.
- **Mức đồng thời (concurrency):** số yêu cầu, luồng hoặc tác vụ đang hoạt động cùng lúc.
- **Mẫu truy cập:** tuần tự hay ngẫu nhiên, đọc hay ghi, nhỏ hay lớn, đều đặn hay theo đợt.
- **Thời gian phục vụ:** thời gian tài nguyên cần để xử lý một yêu cầu khi không tính thời gian chờ bên ngoài.

Hai ứng dụng có cùng số yêu cầu mỗi giây vẫn có thể tạo ra tải rất khác nhau. Một yêu cầu có thể cần vài phép tính CPU; yêu cầu khác có thể đọc nhiều khối nhỏ từ ổ đĩa hoặc gọi nhiều dịch vụ qua mạng.

### Các chỉ số hiệu năng cơ bản

| Chỉ số | Ý nghĩa | Câu hỏi trả lời |
|---|---|---|
| Utilization | Tỷ lệ thời gian hoặc năng lực tài nguyên đang được sử dụng. | Tài nguyên bận ở mức nào? |
| Saturation | Mức nhu cầu vượt khả năng phục vụ, thể hiện qua hàng đợi, chờ hoặc từ chối. | Có công việc phải đợi vì tài nguyên không phục vụ kịp không? |
| Throughput | Số công việc hoặc lượng dữ liệu hoàn thành trong một đơn vị thời gian. | Hệ thống hoàn thành được bao nhiêu? |
| Latency | Thời gian một yêu cầu hoàn thành hoặc nhận phản hồi. | Một yêu cầu phải đợi bao lâu? |
| Error rate | Tỷ lệ yêu cầu thất bại, bị loại bỏ hoặc không đáp ứng. | Có công việc nào không hoàn thành đúng cách không? |
| Availability | Tỷ lệ thời gian dịch vụ sẵn sàng đáp ứng. | Người dùng có truy cập được dịch vụ không? |

Không nên dùng các chỉ số này thay thế cho nhau. Utilization cao có thể đi kèm throughput cao và latency ổn định. Saturation thường làm latency hoặc hàng đợi tăng, nhưng biểu hiện cụ thể phụ thuộc loại tài nguyên và cách hệ thống xử lý quá tải.

## 2. Utilization, saturation và contention

Ba khái niệm này liên quan nhưng mô tả ba khía cạnh khác nhau.

### Utilization: tài nguyên đang bận bao nhiêu?

**Utilization** là tỷ lệ thời gian tài nguyên bận hoặc tỷ lệ năng lực đã được sử dụng trong một khoảng đo. Với CPU, utilization thường biểu thị phần thời gian CPU thực hiện công việc thay vì ở trạng thái idle. Với thiết bị lưu trữ, có thể đo tỷ lệ thời gian thiết bị đang xử lý I/O. Với liên kết mạng, có thể đo tỷ lệ dung lượng đã dùng so với tốc độ liên kết.

Ví dụ, CPU utilization 80% trong một phút có nghĩa là CPU đã bận khoảng 80% khoảng thời gian đo theo cách tính của công cụ. Chỉ số này không cho biết trực tiếp:

- Các luồng có phải chờ CPU lâu hay không.
- Công việc có hoàn thành đúng thời hạn hay không.
- Một lõi có bão hòa trong khi các lõi khác còn rảnh hay không.
- CPU đang thực hiện công việc hữu ích hay lặp lại do tranh chấp, retry hoặc xử lý không cần thiết.

### Saturation: có nhu cầu phải chờ hoặc bị từ chối không?

**Saturation** mô tả tình trạng tài nguyên không thể phục vụ ngay tất cả nhu cầu hiện tại. Một phần công việc phải xếp hàng, chờ, bị điều tiết hoặc bị từ chối. Bằng chứng thường gặp là:

- Hàng đợi tăng hoặc tồn tại liên tục.
- Thời gian chờ tài nguyên tăng.
- Độ trễ yêu cầu tăng khi tải tăng.
- Yêu cầu bị timeout, drop, reject hoặc allocation failure.
- Throughput không tăng thêm dù tải đầu vào tiếp tục tăng.

Saturation không nhất thiết đồng nghĩa với một chỉ số utilization luôn bằng 100%. Ví dụ, một luồng đơn có thể bão hòa một lõi CPU trong khi mức sử dụng tổng của máy nhiều lõi còn thấp. Một ứng dụng có thể bão hòa khóa dùng chung dù CPU tổng thể còn nhiều thời gian rảnh.

### Contention: nhiều tác vụ tranh cùng tài nguyên

**Contention** là tình trạng nhiều tác vụ cùng muốn sử dụng một tài nguyên hoặc trạng thái dùng chung tại cùng thời điểm. Tranh chấp có thể dẫn đến saturation, nhưng không phải lúc nào cũng gây bão hòa toàn hệ thống.

Ví dụ, nhiều luồng tranh chấp một mutex. Chỉ một luồng được vào vùng tới hạn, các luồng còn lại chờ. Nếu vùng tới hạn ngắn và số luồng ít, mức tranh chấp có thể không đáng kể. Nếu số luồng tăng hoặc khóa được giữ lâu, thời gian chờ có thể trở thành nút thắt dù CPU utilization thấp.

### Bảng phân biệt

| Tình huống | Utilization | Saturation | Contention |
|---|---|---|---|
| CPU chạy một tác vụ tính toán nặng, không có hàng đợi bổ sung | Cao | Có thể thấp nếu tác vụ vẫn đáp ứng mục tiêu | Có thể thấp |
| CPU có nhiều luồng runnable hơn số lõi và run queue kéo dài | Cao hoặc gần cao | Cao | Có |
| RAM được dùng nhiều cho page cache, hệ thống vẫn ít reclaim và không swap | Cao theo chỉ số used memory | Thấp | Không nhất thiết |
| Nhiều luồng chờ cùng một mutex | CPU tổng có thể thấp | Khóa có thể bão hòa | Cao |
| Liên kết mạng truyền nhiều dữ liệu, latency và loss vẫn ổn định | Cao | Chưa chắc | Có chia sẻ; chỉ là tranh chấp đáng kể nếu nhu cầu đồng thời tạo chờ hoặc hàng đợi |
| Thiết bị lưu trữ bận liên tục, queue depth và I/O latency tăng | Cao | Cao | Nhiều yêu cầu I/O tranh chấp thiết bị |

## 3. Mô hình hàng đợi giải thích bão hòa

Khi yêu cầu đến nhanh hơn khả năng phục vụ, yêu cầu chưa xử lý tích lũy trong hàng đợi. Hàng đợi là một dấu hiệu quan trọng của saturation.

Giả sử một tài nguyên phục vụ trung bình \(\mu\) yêu cầu mỗi giây và nhận \(\lambda\) yêu cầu mỗi giây:

- Nếu \(\lambda\) thấp hơn đáng kể \(\mu\), tài nguyên thường có thể phục vụ yêu cầu mà không phải chờ lâu.
- Khi \(\lambda\) tiến gần \(\mu\), thời gian chờ có thể tăng nhanh do biến động của thời điểm đến và thời gian phục vụ.
- Nếu \(\lambda\) lớn hơn \(\mu\) kéo dài, hàng đợi tăng cho đến khi tải giảm, hệ thống điều tiết hoặc bộ đệm đầy.

Với mô hình một máy phục vụ đơn giản, tỷ lệ tải là:

\[
\rho = \frac{\lambda}{\mu}
\]

Trong mô hình hàng đợi ổn định, \(\rho\) phải nhỏ hơn 1. Khi \(\rho\) tiến gần 1, phần năng lực dự phòng giảm và thời gian chờ thường nhạy hơn với các đợt tải tăng.

Đây là mô hình khái niệm. Hệ thống thực có nhiều lõi, nhiều hàng đợi, phân phối thời gian phục vụ khác nhau và chính sách lập lịch phức tạp. Không thể dùng một ngưỡng \(\rho\) duy nhất cho mọi CPU, ổ đĩa hoặc dịch vụ.

### Định luật Little

Định luật Little liên hệ số lượng công việc trung bình trong hệ thống, tốc độ hoàn thành và thời gian lưu lại:

\[
L = \lambda W
\]

Trong đó:

- \(L\) là số yêu cầu trung bình đang ở trong hệ thống, bao gồm cả đang được phục vụ và đang chờ.
- \(\lambda\) là tốc độ yêu cầu hoàn thành trong trạng thái ổn định.
- \(W\) là thời gian trung bình một yêu cầu ở trong hệ thống.

Ví dụ, một dịch vụ hoàn thành trung bình 100 yêu cầu mỗi giây và mỗi yêu cầu ở trong hệ thống trung bình 0,2 giây:

\[
L = 100 \times 0,2 = 20\ \text{yêu cầu}
\]

Trung bình có khoảng 20 yêu cầu đang được xử lý hoặc chờ. Nếu throughput giữ nguyên nhưng thời gian phản hồi tăng, số yêu cầu tồn tại đồng thời trong hệ thống cũng tăng.

### Vì sao hàng đợi dài làm phản hồi xấu đi?

Một yêu cầu phải chờ các yêu cầu trước nó được phục vụ. Khi hàng đợi tăng, thời gian chờ thường tăng ngay cả khi thời gian xử lý riêng của từng yêu cầu không đổi. Bộ đệm lớn có thể giữ được nhiều yêu cầu hơn nhưng không làm tài nguyên phục vụ nhanh hơn.

Nếu tải vượt năng lực kéo dài, tăng kích thước hàng đợi có thể biến lỗi drop thành độ trễ rất lớn. Vì vậy, cần kết hợp giới hạn hàng đợi, timeout, backpressure, admission control hoặc giảm tải thay vì chỉ tăng bộ đệm.

## 4. Nút thắt tài nguyên là gì?

**Nút thắt** (*bottleneck*) là tài nguyên hoặc thành phần đang giới hạn tốc độ hoàn thành của một công việc hoặc toàn dịch vụ trong điều kiện tải cụ thể. Nút thắt không phải lúc nào cũng là thành phần có utilization cao nhất; nó là thành phần mà nếu năng lực hoặc cách sử dụng được cải thiện, hiệu năng tổng thể có khả năng được cải thiện đáng kể.

Một yêu cầu ứng dụng có thể đi qua nhiều giai đoạn:

~~~mermaid
flowchart LR
    A["Nhận yêu cầu"] --> B["CPU xử lý"]
    B --> C["Đọc/ghi bộ nhớ"]
    C --> D["I/O lưu trữ"]
    D --> E["Trao đổi mạng"]
    E --> F["Trả kết quả"]
    B -.-> G["Hàng đợi CPU"]
    D -.-> H["Hàng đợi I/O"]
    E -.-> I["Hàng đợi mạng"]
~~~

Nếu một giai đoạn chậm hơn hoặc phục vụ ít yêu cầu hơn các giai đoạn còn lại, nó có thể giới hạn throughput hoặc làm tăng latency. Tuy nhiên, một ứng dụng thường có nhiều đường thực thi; không phải yêu cầu nào cũng dùng mọi tài nguyên theo cùng thứ tự.

### Nút thắt cục bộ và nút thắt toàn hệ thống

- **Nút thắt cục bộ:** một lõi CPU, một ổ đĩa, một cổng mạng, một shard cơ sở dữ liệu hoặc một mutex bị quá tải.
- **Nút thắt toàn hệ thống:** giới hạn ảnh hưởng phần lớn yêu cầu, ví dụ thiếu dung lượng CPU tổng, hệ thống lưu trữ chung bão hòa hoặc dịch vụ phụ thuộc bên ngoài phản hồi chậm.

Một máy 16 lõi có thể chỉ bão hòa một lõi do một luồng đơn không thể song song hóa. Mức CPU tổng là 6,25% nếu chỉ một trong 16 lõi chạy hết công suất và cách đo tính theo toàn bộ lõi. Nếu chỉ nhìn CPU tổng, nút thắt này dễ bị bỏ qua.

### Nút thắt có thể thay đổi

Giả sử ứng dụng ban đầu bị giới hạn bởi ổ đĩa HDD. Sau khi chuyển sang SSD, thời gian chờ I/O giảm và CPU trở thành giới hạn. Khi tối ưu CPU, cơ sở dữ liệu hoặc mạng có thể trở thành giới hạn tiếp theo. Vì vậy, tối ưu hiệu năng là một chu trình đo, thay đổi, đo lại.

## 5. Khung USE: Utilization, Saturation, Errors

Khung USE là cách kiểm tra tài nguyên theo ba câu hỏi:

1. **Utilization:** tài nguyên bận bao nhiêu?
2. **Saturation:** có công việc phải chờ vì tài nguyên không phục vụ kịp không?
3. **Errors:** có lỗi hoặc yêu cầu thất bại liên quan đến tài nguyên không?

Khung này hữu ích vì nó tránh kết luận chỉ dựa trên utilization. Ví dụ, với một thiết bị mạng, cần xem mức sử dụng liên kết, hàng đợi và packet drop/error. Với ổ đĩa, cần xem thời gian bận, queue depth, latency và lỗi I/O.

| Tài nguyên | Utilization | Saturation | Errors |
|---|---|---|---|
| CPU | Thời gian bận theo lõi và toàn máy. | Run queue, runnable delay, throttling. | Machine check, lỗi phần cứng, sự kiện nhiệt/điện năng nếu có. |
| RAM | Dung lượng resident/available, working set. | Memory pressure, reclaim, swap, allocation wait/failure. | OOM kill, lỗi ECC hoặc lỗi bộ nhớ được ghi nhận. |
| Lưu trữ | Device busy time, throughput, IOPS. | Queue depth, I/O latency, thời gian chờ. | I/O error, timeout, reset, bad block. |
| Mạng | Link utilization, throughput theo cổng. | Queueing delay, buffer pressure, congestion. | Packet drop, CRC/error, retransmission, link flap. |
| Khóa | Thời gian giữ khóa và số lần lấy khóa. | Wait time, waiter count, contention. | Deadlock, timeout, invariant violation nếu được phát hiện. |

Không phải mọi tài nguyên đều có một chỉ số saturation trực tiếp. Cần chọn chỉ số gần nhất với việc chờ hoặc bị từ chối trong cơ chế của tài nguyên đó.

## 6. Phân biệt mức sử dụng cao và bão hòa ở CPU

### CPU utilization cao nhưng chưa chắc bão hòa

Một chương trình mã hóa video có thể dùng CPU 95% liên tục. Nếu throughput đạt mục tiêu, thời gian hoàn thành nằm trong giới hạn và không có yêu cầu tương tác nào bị trễ, mức sử dụng cao có thể là dấu hiệu khai thác tài nguyên tốt.

CPU utilization không phản ánh trực tiếp số luồng đang chờ. Cần xem thêm:

- Utilization theo từng lõi hoặc CPU logic.
- Run queue hoặc số luồng runnable.
- Thời gian chờ được cấp CPU.
- CPU throttling do quota, nhiệt độ hoặc giới hạn điện năng.
- Context switch, migration và thời gian CPU của ứng dụng.
- Throughput và latency của công việc thực tế.

### Dấu hiệu CPU saturation

CPU có khả năng bão hòa khi nhiều luồng runnable liên tục cạnh tranh thời gian chạy, run queue kéo dài và thời gian chờ CPU tăng. Dấu hiệu khác là throughput không tăng đáng kể dù tăng số luồng hoặc lượng yêu cầu đầu vào, trong khi latency tăng.

Ví dụ, máy có 4 CPU logic. Một dịch vụ nhận 1.000 yêu cầu mỗi giây và cần trung bình 5 ms CPU cho mỗi yêu cầu. Nhu cầu CPU xấp xỉ:

\[
1.000 \times 0,005 = 5\ \text{CPU-second/second}
\]

Máy chỉ cung cấp tối đa khoảng 4 CPU-second mỗi giây nếu cả bốn CPU logic có thể chạy liên tục. Nhu cầu 5 vượt năng lực 4; hàng đợi CPU hoặc hàng đợi dịch vụ sẽ tăng nếu không giảm tải hay tăng năng lực.

Phép tính giả định mỗi yêu cầu cần 5 ms CPU và không xét thời gian I/O, song song hóa hoặc overhead. Nó cho thấy cách ước lượng nhu cầu xử lý, không phải dự báo chính xác latency.

### Một lõi bão hòa nhưng CPU tổng thấp

Một tác vụ đơn luồng có thể bị giới hạn ở một lõi. Nếu tác vụ không thể chia nhỏ, thêm lõi không giúp nó chạy nhanh hơn. Cần xem utilization theo lõi và cấu trúc luồng, không chỉ số trung bình toàn máy.

## 7. Phân biệt mức sử dụng cao và áp lực bộ nhớ

RAM thường gây hiểu nhầm vì hệ điều hành chủ động dùng bộ nhớ trống làm cache. Chỉ số used memory cao không đồng nghĩa ứng dụng thiếu RAM.

### Bộ nhớ đang dùng và bộ nhớ có thể thu hồi

RAM có thể chứa:

- Trang đang được tiến trình sử dụng.
- Cache tệp và cache dữ liệu có thể thu hồi khi cần.
- Buffer của hệ thống.
- Shared memory và bộ nhớ dùng chung.
- Kernel memory và các cấu trúc hệ thống.

Một máy có 90% RAM đã dùng vẫn có thể hoạt động tốt nếu phần lớn là cache có thể thu hồi, working set của tiến trình vẫn nằm trong RAM và hệ thống không phải swap liên tục.

### Dấu hiệu memory pressure

Áp lực bộ nhớ xuất hiện khi hệ thống khó đáp ứng nhu cầu cấp phát hoặc giữ working set. Cần quan sát:

- Available memory và mức cache có thể thu hồi.
- Working set của các tiến trình.
- Minor/major page fault và xu hướng tăng theo thời gian.
- Memory reclaim, compression hoặc swap-in/swap-out.
- Thời gian chờ cấp phát, allocation failure hoặc OOM kill.
- Page fault có gây đọc lưu trữ chậm hay không.

**Page fault** không phải lúc nào cũng là lỗi nghiêm trọng. Một trang hợp lệ chưa có trong RAM có thể được nạp bình thường. Major page fault cần đọc dữ liệu từ lưu trữ có thể làm tăng latency đáng kể. Nếu hệ thống liên tục chuyển trang ra/vào vì working set vượt RAM, nó có thể rơi vào thrashing.

### Ví dụ

Máy chủ có 64 GB RAM, công cụ báo 58 GB đang dùng. Trong đó, 20 GB là page cache có thể thu hồi; các tiến trình có working set ổn định, swap gần như không hoạt động và thời gian phản hồi bình thường. Đây là mức sử dụng cao nhưng chưa có bằng chứng bão hòa bộ nhớ.

Nếu tải tăng làm working set tiến trình vượt RAM, reclaim tăng, swap I/O tăng và latency ứng dụng tăng, khi đó có bằng chứng memory pressure và có thể là saturation.

## 8. Phân biệt mức sử dụng cao và bão hòa ở lưu trữ

Thiết bị lưu trữ có thể bận trong phần lớn thời gian nhưng vẫn phục vụ tải đúng mục tiêu. Cần xem đồng thời utilization, IOPS, throughput, queue depth và latency.

### Device utilization không kể toàn bộ câu chuyện

Một thiết bị báo 100% busy time có nghĩa thiết bị luôn có ít nhất một yêu cầu đang được xử lý trong khoảng đo. Điều đó không tự nói thiết bị đã đạt throughput tối đa hoặc mọi yêu cầu phải chờ lâu. Thiết bị có thể xử lý nhiều yêu cầu song song.

Ngược lại, một ổ đĩa có throughput không cao vẫn có thể bão hòa nếu tải gồm nhiều thao tác ngẫu nhiên nhỏ, độ trễ mỗi I/O lớn hoặc thiết bị có giới hạn IOPS thấp.

### Chỉ số cần xem

- **IOPS:** số thao tác đọc/ghi mỗi giây.
- **Throughput:** lượng byte đọc/ghi mỗi giây.
- **Latency:** thời gian hoàn thành mỗi yêu cầu I/O, nên xem cả p95/p99.
- **Queue depth:** số yêu cầu đang chờ hoặc đang được thiết bị xử lý.
- **Busy time:** tỷ lệ thời gian thiết bị bận.
- **Error/timeout:** lỗi, timeout hoặc reset thiết bị.

### Ví dụ

Một SSD có thể đạt 300.000 IOPS với thao tác nhỏ trong điều kiện thử nghiệm cụ thể. Ứng dụng tạo 50.000 IOPS và có latency thấp, hàng đợi ngắn; mức sử dụng đáng kể nhưng chưa bão hòa. Khi ứng dụng tạo 400.000 IOPS cùng kiểu tải, queue depth và latency tăng, throughput hoàn thành không tăng tương ứng. Đây là dấu hiệu tải vượt năng lực trong cấu hình và kiểu truy cập đó.

Con số IOPS tối đa của nhà sản xuất phụ thuộc kích thước khối, tỷ lệ đọc/ghi, queue depth, độ đầy, cache, nhiệt độ và điều kiện thử nghiệm. Không nên so sánh một phép đo thực tế với thông số quảng cáo mà bỏ qua các điều kiện này.

## 9. Phân biệt mức sử dụng cao và bão hòa ở mạng

Một liên kết mạng truyền dữ liệu gần tốc độ danh nghĩa chưa chắc đang gây vấn đề. Nếu lưu lượng ổn định, hàng đợi không kéo dài, packet loss thấp và latency đáp ứng mục tiêu, mức sử dụng cao có thể là bình thường.

### Khi nào liên kết mạng bão hòa?

Các dấu hiệu thường gặp:

- Throughput tiến gần giới hạn thực tế của liên kết trong thời gian dài.
- Hàng đợi cổng ra tăng hoặc buffer thường xuyên đầy.
- Queueing delay tăng và RTT cao hơn khi tải tăng.
- Packet drop, retransmission hoặc ECN marking tăng.
- Ứng dụng có timeout hoặc tail latency xấu đi.

Tốc độ liên kết danh nghĩa không bằng goodput của ứng dụng. Header giao thức, framing, ACK, retransmission, mã hóa và các giới hạn khác làm giảm dữ liệu hữu ích truyền được.

### Nút thắt không nhất thiết ở liên kết nhìn thấy đầu tiên

Một đường truyền đầu-cuối có nhiều chặng. Một máy khách có thể kết nối vào Ethernet 10 Gbit/s nhưng đường WAN, router, firewall, VPN hoặc máy chủ đích chỉ phục vụ ở tốc độ thấp hơn. Nút thắt là chặng hoặc thiết bị giới hạn toàn đường đi.

Latency cao cũng không nhất thiết do bandwidth thấp. Khoảng cách địa lý, số hop, thời gian xử lý, hàng đợi và định tuyến có thể làm RTT cao ngay cả khi liên kết còn dung lượng.

## 10. Tranh chấp khóa và tài nguyên phần mềm

Một hệ thống có thể bão hòa ở điểm đồng bộ dù CPU, RAM và mạng đều chưa sử dụng hết.

### Mutex contention

Khi nhiều luồng cùng lấy một mutex, chỉ một luồng được vào vùng tới hạn. Những luồng khác chờ khóa. Nếu vùng tới hạn dài hoặc luồng giữ khóa bị block, thời gian chờ tăng.

Chỉ số nên đo:

- Số lần lấy khóa thành công và số lần phải chờ.
- Tổng thời gian chờ và phân vị thời gian chờ.
- Thời gian giữ khóa.
- Số waiter đồng thời.
- Tần suất deadlock hoặc timeout.
- Throughput và latency của thao tác được bảo vệ.

Một ứng dụng có thể dùng CPU thấp vì phần lớn luồng đang ngủ chờ mutex. Tăng số luồng trong tình huống này thường làm hàng đợi chờ dài hơn chứ không tăng thông lượng.

### Các điểm tranh chấp khác

- Một hàng đợi công việc có một consumer duy nhất.
- Một shard hoặc partition cơ sở dữ liệu nhận phần lớn yêu cầu.
- Một bộ đếm toàn cục được nhiều lõi cập nhật liên tục.
- Một connection pool có quá ít kết nối.
- Một dịch vụ phụ thuộc có giới hạn concurrency.
- Một vùng nhớ hoặc cache line được nhiều lõi sửa thường xuyên.

Các điểm này có thể được gọi là nút thắt logic hoặc nút thắt phần mềm. Cách giải quyết có thể là chia partition, giảm chia sẻ, gom thao tác, dùng nhiều hàng đợi, giới hạn concurrency hoặc thay đổi thuật toán.

## 11. Nhận diện nút thắt trong một dịch vụ nhiều tầng

Một yêu cầu web có thể đi qua load balancer, máy chủ ứng dụng, cache, cơ sở dữ liệu và dịch vụ bên ngoài. Nếu chỉ đo CPU máy chủ ứng dụng, ta có thể bỏ sót nơi đang chậm.

~~~mermaid
flowchart LR
    U["Người dùng"] --> LB["Load balancer"]
    LB --> APP["Ứng dụng"]
    APP --> CACHE["Cache"]
    APP --> DB["Cơ sở dữ liệu"]
    APP --> EXT["Dịch vụ bên ngoài"]
    DB --> STORE["Lưu trữ"]
    CACHE -.-> Q1["Queue / eviction"]
    DB -.-> Q2["Connection / I/O queue"]
    EXT -.-> Q3["Network / remote wait"]
~~~

### Phân rã thời gian phản hồi

Thời gian phản hồi đầu-cuối có thể gồm:

- Thời gian chờ ở load balancer hoặc hàng đợi đầu vào.
- Thời gian CPU của ứng dụng.
- Thời gian chờ cache hoặc khóa nội bộ.
- Thời gian chờ connection pool.
- Thời gian truy vấn cơ sở dữ liệu và I/O lưu trữ.
- Thời gian mạng và thời gian xử lý ở dịch vụ phụ thuộc.
- Thời gian serialize, nén và gửi phản hồi.

Các giai đoạn có thể chạy song song nên không phải lúc nào cũng cộng đơn giản. Distributed tracing hoặc tracing nội bộ giúp xác định span nào chiếm thời gian và nơi các yêu cầu bị chờ.

### Dấu hiệu theo từng tầng

| Quan sát | Giả thuyết cần kiểm tra |
|---|---|
| CPU ứng dụng thấp, request queue dài | Luồng đang chờ I/O, khóa, connection pool hoặc dịch vụ phụ thuộc. |
| Cache hit rate giảm, truy vấn DB tăng | Cache miss làm tải chuyển xuống cơ sở dữ liệu. |
| DB CPU thấp nhưng query latency cao | Có thể chờ I/O, khóa, connection, mạng hoặc kế hoạch truy vấn. |
| Connection pool luôn đầy, request chờ lấy kết nối | Pool hoặc DB là điểm tranh chấp; cần xem thời gian giữ kết nối. |
| Một instance chậm hơn nhiều instance khác | Phân phối tải lệch, phần cứng khác biệt hoặc lỗi cục bộ. |
| Tail latency tăng nhưng median ổn định | Một nhóm yêu cầu gặp hàng đợi, retry, GC, lock contention hoặc dependency chậm. |

## 12. Phương pháp tìm nút thắt theo từng bước

### Bước 1: Xác định triệu chứng và mục tiêu

Làm rõ vấn đề là throughput thấp, latency cao, timeout, lỗi tăng hay công việc trễ hạn. Xác định phạm vi thời gian và nhóm người dùng bị ảnh hưởng. Đối chiếu với SLO hoặc mục tiêu vận hành nếu có.

Ví dụ: p95 response time tăng từ 150 ms lên 900 ms trong giờ cao điểm, trong khi tỷ lệ lỗi vẫn thấp. Mục tiêu là xác định phần thời gian chờ tăng ở đâu.

### Bước 2: Xác định tải đầu vào

Đo request rate, concurrency, kích thước payload, tỷ lệ đọc/ghi và các tác vụ nền. So sánh với giai đoạn hệ thống hoạt động bình thường. Một hệ thống có thể không thay đổi phần cứng nhưng tải đầu vào tăng gấp đôi hoặc mẫu truy cập thay đổi.

### Bước 3: Đo theo khung USE

Với từng tài nguyên quan trọng, thu thập utilization, saturation và errors. Đo theo phạm vi phù hợp: toàn máy, từng lõi, từng thiết bị, từng cổng mạng, từng tiến trình hoặc từng container.

### Bước 4: Theo dõi latency và throughput

Đo throughput hoàn thành, latency p50/p95/p99 và hàng đợi. Nếu tải đầu vào tăng nhưng throughput không tăng còn latency tăng, hệ thống có thể đang chạm giới hạn phục vụ.

### Bước 5: Xác định vị trí chờ

Dùng profiling, tracing, trạng thái luồng, thống kê I/O và số liệu mạng để biết yêu cầu đang chờ ở đâu. CPU thấp không phải bằng chứng hệ thống rảnh; nó có thể đang đợi một tài nguyên khác.

### Bước 6: Thay đổi một yếu tố và đo lại

Thử một thay đổi có thể kiểm chứng, chẳng hạn giảm thời gian giữ khóa, tối ưu truy vấn, giảm I/O, điều chỉnh concurrency hoặc tăng năng lực của tài nguyên đã xác nhận là nút thắt. So sánh cùng loại tải trước và sau thay đổi.

### Bước 7: Kiểm tra nút thắt mới

Khi giới hạn cũ được gỡ, giới hạn tiếp theo có thể lộ ra. Đo lại toàn đường đi và xác nhận throughput, latency, error rate cũng như mức sử dụng của các tài nguyên khác.

## 13. Ví dụ tổng hợp: máy chủ có CPU cao nhưng chưa chắc CPU là nguyên nhân

Một dịch vụ xử lý ảnh chạy trên máy 8 CPU logic. Trong giờ cao điểm, dashboard cho thấy:

| Chỉ số | Trước cao điểm | Trong cao điểm |
|---|---:|---:|
| CPU utilization trung bình | 55% | 88% |
| RAM used | 68% | 82% |
| Storage busy time | 35% | 92% |
| Storage p95 I/O latency | 4 ms | 70 ms |
| Network link utilization | 40% | 52% |
| Request p95 latency | 180 ms | 1.200 ms |
| Request throughput | 450/s | 470/s |

CPU tăng từ 55% lên 88%, nhưng throughput chỉ tăng nhẹ trong khi request latency tăng mạnh. Storage busy time và I/O latency cùng tăng rõ rệt. Giả thuyết hợp lý là lưu trữ đang trở thành nút thắt; CPU có thể bận thêm do xử lý yêu cầu đang chờ hoặc các tác vụ liên quan, nhưng cần tracing để xác nhận.

Nhóm vận hành kiểm tra sâu hơn và phát hiện mỗi yêu cầu đọc nhiều tệp nhỏ ngẫu nhiên. Khi tăng số yêu cầu đồng thời, queue depth và I/O latency tăng. Sau khi tối ưu việc đọc lặp bằng cache và gom thao tác, I/O latency giảm, request p95 trở lại gần mục tiêu.

Sau tối ưu, CPU có thể trở thành giới hạn mới khi hệ thống xử lý được nhiều yêu cầu hơn. Điều này không có nghĩa tối ưu trước đó sai; nút thắt đã di chuyển. Cần đo lại thay vì tiếp tục tối ưu lưu trữ khi nó không còn là giới hạn.

## 14. Vì sao tăng tài nguyên không phải lúc nào cũng giải quyết được vấn đề?

### Nâng cấp sai tài nguyên

Nếu ứng dụng bị giới hạn bởi một mutex, thêm CPU có thể không cải thiện throughput vì các luồng vẫn phải vào vùng tới hạn tuần tự. Nếu mạng là nút thắt, thêm RAM có thể không làm dữ liệu truyền nhanh hơn. Cần xác định tài nguyên đang giới hạn công việc.

### Tăng concurrency có thể làm hệ thống tệ hơn

Tăng số luồng hoặc số yêu cầu đồng thời có thể tăng mức sử dụng tài nguyên, nhưng cũng có thể làm:

- Hàng đợi dài hơn.
- Context switch nhiều hơn.
- Cache miss hoặc tranh chấp khóa tăng.
- Connection pool và cơ sở dữ liệu quá tải.
- Retry đồng loạt làm tải tăng thêm.
- Tail latency và timeout tăng.

Concurrency nên được giới hạn theo năng lực của các tài nguyên phía sau. Một hệ thống ổn định thường cần backpressure và giới hạn hàng đợi để ngăn tải vượt quá khả năng phục vụ.

### Tăng bộ đệm có thể che giấu quá tải

Bộ đệm lớn hấp thụ burst ngắn nhưng nếu tốc độ đến vượt tốc độ phục vụ lâu dài, hàng đợi vẫn tăng. Người dùng có thể thấy phản hồi rất chậm trước khi hệ thống báo lỗi. Cần xem thời gian chờ và chính sách timeout, không chỉ số lượng yêu cầu được giữ lại.

### Tối ưu cục bộ có thể gây chi phí nơi khác

Nén dữ liệu giảm lưu lượng mạng nhưng tăng CPU. Cache giảm I/O nhưng dùng RAM và cần duy trì tính nhất quán. Tăng batch size giảm số thao tác nhưng có thể tăng latency cho từng yêu cầu. Mọi tối ưu đều có đánh đổi giữa tài nguyên.

## 15. Giám sát và cảnh báo có ý nghĩa

Một dashboard tốt cần cho biết cả mức sử dụng lẫn dấu hiệu chờ và tác động đến người dùng.

### Các chỉ số nên đặt cạnh nhau

| Nhóm | Chỉ số tài nguyên | Chỉ số tác động |
|---|---|---|
| CPU | Utilization theo lõi, run queue, throttling | Throughput, request latency, deadline miss |
| Bộ nhớ | Working set, available, reclaim, swap, page fault | Allocation failure, OOM, latency |
| Lưu trữ | Busy time, IOPS, throughput, queue depth, latency | Query latency, request latency, timeout |
| Mạng | Link utilization, queue, drop, retransmission, RTT | API latency, lỗi kết nối, thời gian truyền |
| Đồng bộ | Lock wait, hold time, waiter count | Throughput, tail latency, timeout |
| Dịch vụ | Queue length, concurrency, pool usage | Request rate, error rate, SLO |

### Cảnh báo dựa trên triệu chứng

Một cảnh báo CPU utilization trên 90% có thể hữu ích như tín hiệu cần quan sát, nhưng không nên tự động kết luận dịch vụ đang lỗi. Cảnh báo tốt hơn có thể kết hợp:

- CPU utilization cao trong một khoảng thời gian đủ dài.
- Run queue hoặc runnable delay tăng.
- Request p95/p99 vượt mục tiêu.
- Throughput không tăng tương ứng với tải đầu vào.

Với lưu trữ, kết hợp I/O latency, queue depth và request latency. Với bộ nhớ, kết hợp memory pressure, swap hoặc reclaim với lỗi cấp phát. Với mạng, kết hợp queue/drop/retransmission với RTT và thời gian phản hồi.

### Trung bình và phân vị

Giá trị trung bình có thể che giấu các yêu cầu rất chậm. Nên theo dõi:

- **p50:** một nửa số yêu cầu hoàn thành trong hoặc trước thời gian này.
- **p95:** 95% số yêu cầu hoàn thành trong hoặc trước thời gian này.
- **p99:** 99% số yêu cầu hoàn thành trong hoặc trước thời gian này.

Nếu p50 ổn định nhưng p99 tăng, có thể chỉ một nhóm yêu cầu gặp nút thắt cục bộ, hàng đợi dài, cache miss hoặc retry. Cần phân nhóm theo endpoint, instance, loại truy vấn và dependency.

## 16. Những nhầm lẫn thường gặp

- **Cho rằng utilization 100% luôn có nghĩa hệ thống lỗi:** tài nguyên có thể được sử dụng hiệu quả nếu throughput và latency vẫn đáp ứng mục tiêu.
- **Cho rằng utilization thấp nghĩa là hệ thống còn dư năng lực:** ứng dụng có thể chờ khóa, I/O, dịch vụ từ xa hoặc bị giới hạn bởi một luồng đơn.
- **Đồng nhất used RAM với memory pressure:** cache có thể thu hồi; cần xem working set, reclaim, swap và lỗi cấp phát.
- **Cho rằng thiết bị lưu trữ busy 100% luôn đạt throughput tối đa:** tải ngẫu nhiên nhỏ có thể tạo IOPS và latency cao dù MB/s thấp.
- **Cho rằng mạng sử dụng gần hết băng thông luôn gây mất gói:** cần xem queueing delay, drop, loss, RTT và mục tiêu dịch vụ.
- **Cho rằng nút thắt luôn là tài nguyên có utilization cao nhất:** một mutex hoặc một lõi có thể giới hạn công việc dù mức sử dụng tổng thấp.
- **Cho rằng tăng số luồng luôn tăng throughput:** concurrency quá cao có thể làm contention, hàng đợi và latency tăng.
- **Cho rằng tăng buffer giải quyết được quá tải kéo dài:** buffer chỉ trì hoãn thời điểm từ chối; nó không tăng service rate.
- **Cho rằng tối ưu một lần sẽ giải quyết hiệu năng lâu dài:** nút thắt có thể di chuyển khi tải và kiến trúc thay đổi.

## 17. Tự kiểm tra mức độ hiểu

Hãy thử giải thích hoặc phân tích các tình huống sau:

1. Phân biệt utilization, saturation và contention bằng một ví dụ CPU.
2. Vì sao CPU utilization 90% có thể chấp nhận được trong một tác vụ batch nhưng không chấp nhận được với dịch vụ tương tác?
3. Một máy 16 lõi chỉ có một lõi chạy 100%. CPU tổng xấp xỉ bao nhiêu phần trăm nếu các lõi có trọng số bằng nhau? Vì sao ứng dụng vẫn có thể bị giới hạn CPU?
4. Vì sao RAM used 95% chưa đủ để kết luận máy đang thiếu bộ nhớ?
5. Một ổ đĩa có busy time cao, queue depth tăng và p99 I/O latency tăng. Những dấu hiệu nào cho thấy bão hòa?
6. Liên kết mạng dùng 95% dung lượng nhưng RTT ổn định và không có drop. Cần thêm thông tin nào trước khi kết luận?
7. Một dịch vụ có CPU thấp nhưng nhiều luồng chờ mutex. Nút thắt nằm ở đâu và cần đo gì?
8. Giải thích định luật Little bằng một ví dụ số.
9. Vì sao tăng concurrency có thể làm throughput giảm?
10. Sau khi nâng cấp SSD, CPU trở thành nút thắt. Điều này nói gì về quá trình tối ưu?

Nếu có thể phân biệt tài nguyên đang bận với tài nguyên đang làm công việc phải chờ, đọc được hàng đợi và latency, đồng thời xác định giới hạn theo từng loại tải, bạn đã có nền tảng để phân tích nút thắt hiệu năng thay vì dựa vào một chỉ số đơn lẻ.

## Kết luận

Utilization cho biết tài nguyên đang được sử dụng ở mức nào; saturation cho biết nhu cầu có vượt khả năng phục vụ và tạo ra chờ, hàng đợi hoặc từ chối hay không; contention cho biết nhiều tác vụ đang tranh cùng tài nguyên. Ba khái niệm bổ sung cho nhau và cần được đọc cùng throughput, latency, error rate và mục tiêu dịch vụ.

Nút thắt là thành phần giới hạn công việc trong điều kiện tải cụ thể. Nó có thể nằm ở một lõi CPU, áp lực bộ nhớ, thiết bị lưu trữ, liên kết mạng, khóa đồng bộ hoặc một dịch vụ phụ thuộc. Dùng khung USE, đo hàng đợi và phân vị latency, xác định vị trí chờ rồi thay đổi từng yếu tố giúp tìm đúng giới hạn. Sau mỗi lần tối ưu cần đo lại vì nút thắt có thể di chuyển sang tài nguyên khác.
