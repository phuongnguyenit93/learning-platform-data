# Kiểm thử tải đỉnh và kiểm chứng kết quả sau nâng cấp

> Cập nhật ngày 29-11-2026 theo tài liệu Oracle JDK 27. HotSpot JDK 27 vẫn chọn G1 làm collector mặc định. Muốn kiểm thử Generational ZGC phải chọn rõ `-XX:+UseZGC`. Từ JDK 24, ZGC chỉ còn chế độ phân thế hệ; không dùng cờ cũ `-XX:+ZGenerational`.

Nâng cấp JDK hoặc chuyển collector chỉ được xem là thành công khi ứng dụng đáp ứng yêu cầu nghiệp vụ dưới tải thực tế, vẫn còn đủ tài nguyên và có thể phục hồi an toàn sau tải đột biến. Một lần chạy thành công ở tải trung bình chưa chứng minh hệ thống chịu được giờ cao điểm, traffic spike hoặc một đợt cấp phát object lớn.

Với Generational ZGC, cần đánh giá đồng thời pause time, latency của ứng dụng, throughput, CPU, allocation rate và headroom của heap. ZGC thực hiện phần lớn công việc thu gom đồng thời, nhưng vẫn tiêu thụ CPU và cần đủ khoảng trống heap để ứng dụng tiếp tục cấp phát trong khi GC đang chạy. Pause thấp không tự động đồng nghĩa với throughput cao hoặc p99 latency tốt.

## 1. Xác định mục tiêu và đường cơ sở trước nâng cấp

Trước khi chạy stress test, hãy ghi rõ SLO và điều kiện vận hành hiện tại. Các con số cần có tối thiểu gồm:

- Throughput mục tiêu: request/second, message/second hoặc số giao dịch hoàn tất mỗi giây.
- Latency mục tiêu: p50, p95, p99 và giới hạn tối đa cho các luồng quan trọng.
- Tỷ lệ lỗi: HTTP 5xx, timeout, retry, message thất bại và lỗi nghiệp vụ.
- Ngân sách CPU: mức CPU trung bình và đỉnh, giới hạn CPU của container, mức throttling chấp nhận được.
- Ngân sách bộ nhớ: `-Xmx`, giới hạn RAM/container, RSS tối đa và phần bộ nhớ dành cho native memory, thread stack, metaspace cùng các thành phần khác của JVM.
- Mục tiêu GC: pause time, tổng thời gian dừng ứng dụng và các dấu hiệu thiếu headroom hoặc allocation stall.

Không nên đặt một ngưỡng chung cho mọi hệ thống. Ví dụ, p99 100 ms có thể chấp nhận được với tác vụ batch nhưng không đạt yêu cầu với API tương tác. Hãy dùng SLO của dịch vụ làm tiêu chí chính và ghi lại ngưỡng rollback trước khi thử nghiệm.

### Tách ảnh hưởng của JDK và collector

Nếu vừa nâng cấp JDK vừa chuyển từ G1 sang ZGC, một phép so sánh trước/sau duy nhất không cho biết thay đổi nào tạo ra khác biệt. Có thể chia thử nghiệm thành ba cấu hình:

| Lần chạy | JDK | Collector | Mục đích |
| --- | --- | --- | --- |
| A — Baseline | JDK đang chạy production | Collector hiện tại | Ghi nhận hành vi và SLO trước nâng cấp |
| B — Upgrade | JDK 27 | G1 | Đo ảnh hưởng của việc nâng JDK trong khi giữ collector quen thuộc |
| C — ZGC candidate | JDK 27 | Generational ZGC (`-XX:+UseZGC`) | Đo thêm ảnh hưởng của việc chuyển collector |

Giữ nguyên phiên bản ứng dụng, dữ liệu kiểm thử, cấu hình workload, CPU/memory limit và các tham số JVM có liên quan. Nếu phải thay đổi heap size, hãy ghi lại thành một biến thử nghiệm riêng; không thay đồng thời heap, collector, CPU limit và cấu hình ứng dụng rồi kết luận nguyên nhân từ kết quả tổng hợp.

## 2. Chuẩn bị workload giống production

Một bài kiểm thử có giá trị cần tạo ra loại công việc và mẫu cấp phát gần với production. Chỉ tăng số request đơn giản có thể không tái hiện đúng áp lực heap nếu production có payload lớn, cache nóng, object graph phức tạp hoặc nhiều tác vụ nền.

Hãy chuẩn bị:

- **Hỗn hợp request:** tỷ lệ đọc/ghi, truy vấn lớn/nhỏ, API thường dùng và các endpoint nặng.
- **Dữ liệu đại diện:** kích thước payload, cardinality, cache hit/miss, số bản ghi và tỷ lệ object sống lâu.
- **Mức đồng thời:** số client, worker, thread và connection gần với giới hạn production.
- **Tác vụ nền:** batch, scheduler, message consumer, cache refresh hoặc job chạy định kỳ.
- **Mẫu cấp phát:** object ngắn hạn, buffer lớn, chuỗi, collection và dữ liệu giữ lại trong cache.
- **Phụ thuộc bên ngoài:** database, broker, filesystem và dịch vụ gọi qua mạng có latency tương đương môi trường thật.

Nếu database hoặc service phụ thuộc trở thành nút thắt trước khi JVM chịu tải, kết quả không phản ánh đúng khả năng của collector. Cần quan sát cả các hệ thống phụ thuộc và dùng môi trường đủ năng lực để bài test thực sự tạo áp lực lên ứng dụng Java.

## 3. Kịch bản kiểm thử tải đỉnh và stress test

Không nên nhảy thẳng từ tải thấp lên tải tối đa. Hãy tăng tải theo từng nấc để xác định điểm mà latency, throughput, CPU hoặc heap bắt đầu suy giảm.

| Giai đoạn | Cách chạy | Mục đích |
| --- | --- | --- |
| Khởi động và warm-up | Tải thấp trong khoảng 10–15 phút hoặc đến khi JIT, cache và kết nối ổn định | Tránh so sánh một JVM chưa warm-up với một JVM đã ổn định |
| Ramp-up | Tăng tải từng nấc, ví dụ 25%, 50%, 75%, 100% tải đỉnh dự kiến | Xác định xu hướng tài nguyên và điểm bắt đầu suy giảm |
| Peak steady-state | Giữ tải ở mức peak dự kiến trong 30–60 phút hoặc lâu hơn tùy chu kỳ GC | Kiểm tra khả năng duy trì SLO, heap headroom và throughput |
| Stress | Tăng vượt peak dự kiến theo các nấc có kiểm soát, ví dụ 120–150% | Tìm giới hạn an toàn và quan sát cách hệ thống suy giảm |
| Spike | Tăng nhanh lên một mức đột biến đã xác định trong vài phút, sau đó hạ tải | Kiểm tra allocation spike, CPU burst và khả năng phục hồi |
| Soak | Giữ tải đại diện trong nhiều giờ, chẳng hạn 2–8 giờ | Phát hiện xu hướng heap tăng, cache phình, rò rỉ hoặc suy giảm theo thời gian |
| Recovery | Trở về tải bình thường và tiếp tục quan sát | Xác nhận queue, latency, heap và CPU trở lại trạng thái ổn định |

Các mức tải và thời lượng trên là mẫu lập kế hoạch, không phải yêu cầu của JDK. Điều chỉnh theo thời gian sống của workload, chu kỳ batch, thời gian GC và đặc điểm của dịch vụ. Với hệ thống có batch hàng giờ hoặc cache warm-up lâu, soak test phải dài hơn để bao phủ chu kỳ đó.

Trong stress test, mục tiêu là tìm giới hạn và hành vi khi quá tải, không phải ép JVM chạy đến khi host hết RAM. Dùng giới hạn tải, ngưỡng dừng và giám sát ngoài JVM để tránh làm ảnh hưởng các dịch vụ khác trong môi trường kiểm thử.

## 4. Đo pause time và ảnh hưởng đến latency

ZGC hướng đến pause rất ngắn; tài liệu JDK 27 mô tả các pha dừng ứng dụng của ZGC ở mức dưới một millisecond. Đây là đặc tính thiết kế, không phải cam kết rằng mọi lần pause hoặc mọi request đều có latency dưới một millisecond.

Khi phân tích pause, cần theo dõi:

- Phân phối pause time: p50, p95, p99 và maximum của các pause.
- Số lần pause và tổng thời gian dừng ứng dụng trong khoảng đo.
- Các pha GC và chu kỳ thu gom kéo dài bất thường.
- Thời điểm pause trùng với p99 latency, timeout hoặc throughput giảm.
- Safepoint ngoài GC và các khoảng dừng khác của JVM.

Không chỉ nhìn giá trị trung bình. Một số ít pause dài có thể ảnh hưởng p99 dù phần lớn pause rất ngắn. Ngược lại, pause GC thấp nhưng p99 request cao có thể do CPU throttling, lock contention, network, database hoặc scheduling của hệ điều hành.

### Bật unified GC logging

JDK 27 sử dụng unified logging. Một cấu hình kiểm thử có thể ghi GC và safepoint vào file có rotation:

```bash
java -XX:+UseZGC \
     -Xms4g -Xmx8g \
     -Xlog:gc*,safepoint:file=logs/gc-zgc.log:time,uptime,level,tags:filecount=5,filesize=20M \
     -jar app.jar
```

Ví dụ chỉ minh họa cách bật collector và log; hãy thay kích thước heap theo live set, allocation rate và giới hạn RAM của môi trường. `gc*` thu thập các tag GC ở mức mặc định, còn `safepoint` giúp đối chiếu các khoảng dừng JVM. Rotation hạn chế việc file log tăng không kiểm soát.

Không dùng các cờ GC logging cũ như `-XX:+PrintGCDetails`, `-XX:+PrintGCDateStamps` hoặc `-Xloggc:` trong cấu hình mới. Dùng `-Xlog` theo cú pháp unified logging của JDK 27.

## 5. Đo throughput, CPU và mức độ tranh chấp tài nguyên

Một collector concurrent cần CPU để thực hiện công việc GC trong lúc ứng dụng tiếp tục chạy. Vì vậy, phải xem throughput cùng CPU, không đánh giá chỉ qua pause time.

Theo dõi ít nhất:

| Chỉ số | Cần quan sát | Dấu hiệu cần điều tra |
| --- | --- | --- |
| Throughput ứng dụng | Request/message/giao dịch hoàn tất mỗi giây | Throughput giảm dù pause thấp |
| CPU process | CPU trung bình, p95 và đỉnh của JVM | CPU tăng mạnh so với baseline |
| CPU host/container | CPU toàn host, quota và throttling | Container bị throttling khiến request chậm dù JVM không bận GC quá mức |
| Latency | p50/p95/p99 và timeout | Tail latency tăng ở peak hoặc spike |
| Error rate | Lỗi, retry, timeout và request bị từ chối | Tải vượt khả năng phục vụ hoặc phụ thuộc bị quá tải |
| GC activity | Thời gian và tần suất chu kỳ GC, pause | GC phải chạy liên tục để theo kịp allocation |

ZGC có thể đánh đổi một phần throughput để duy trì pause thấp. Nếu CPU gần giới hạn trong khi allocation tăng, collector có thể không có đủ thời gian CPU để thu gom kịp tốc độ cấp phát. Kiểm tra CPU throttling của container và mức CPU còn trống trên host trước khi kết luận cần tăng số GC thread.

Không nên điều chỉnh số GC thread thủ công ngay ở lần chạy đầu. ZGC tự điều chỉnh số thread GC theo workload. Chỉ cân nhắc tuning khi đã có số liệu cho thấy công việc GC thiếu CPU hoặc đang lấy quá nhiều CPU từ ứng dụng; mỗi thay đổi phải được đo lại trong cùng kịch bản.

## 6. Đo allocation rate và allocation spike

Allocation rate là lượng bộ nhớ heap mà ứng dụng cấp phát trong một đơn vị thời gian, thường theo MB/s. Đây là chỉ số quan trọng vì ZGC cần đủ thời gian và headroom để thu gom trong khi ứng dụng tiếp tục cấp phát.

Hãy quan sát:

- Allocation rate trung bình trong steady-state.
- Allocation rate p95/p99 hoặc các khoảng burst ngắn.
- Thời điểm allocation spike so với chu kỳ GC và heap occupancy.
- Các class hoặc call path tạo nhiều object.
- Tỷ lệ object ngắn hạn so với dữ liệu sống lâu và được giữ lại.
- Các buffer hoặc object lớn được cấp phát đồng thời.

JFR có thể hỗ trợ tìm call path và loại object tạo nhiều allocation. Allocation event theo mẫu không phải lúc nào cũng là phép đếm chính xác từng byte được cấp phát; hãy hiểu cấu hình event và sampling trước khi dùng nó làm số đo tuyệt đối. Có thể kết hợp JFR với telemetry của ứng dụng, profiling trong môi trường kiểm thử và số liệu heap/GC.

JDK 27 cung cấp hai template JFR phổ biến:

- `default.jfc`: thu thập dữ liệu hữu ích với overhead thấp, phù hợp ghi liên tục; template mặc định không bao gồm heap statistics hoặc allocation profiling.
- `profile.jfc`: thu thập nhiều chi tiết hơn, bao gồm dữ liệu phục vụ phân tích allocation; có thể tạo overhead lớn hơn và nên dùng trong khoảng thời gian ngắn hoặc một lượt chẩn đoán riêng.

Có thể bắt đầu một recording profile có thời hạn bằng `jcmd`:

```bash
jcmd <pid> JFR.start name=PeakLoad settings=profile duration=30m filename=peak-load.jfr
```

Thay `<pid>` bằng PID của JVM kiểm thử. Vì profile recording có thể ảnh hưởng hiệu năng, hãy dùng cùng cấu hình recording khi so sánh hai candidate hoặc tách lượt profiling khỏi lượt benchmark chính.

## 7. Đo heap occupancy và headroom

ZGC là collector concurrent. Heap cần đủ chỗ cho live set và phần allocation phát sinh trong khi GC đang thu gom. Nếu heap quá sát giới hạn tối đa, ứng dụng có thể phải chờ GC reclaim bộ nhớ; lúc đó pause time thấp không còn đủ để kết luận hệ thống khỏe.

Theo dõi các đại lượng sau:

- `-Xmx`: giới hạn heap tối đa của JVM.
- Heap used/committed theo thời gian, đặc biệt tại peak và sau mỗi chu kỳ GC.
- Live set ước lượng sau khi GC đã có cơ hội thu gom.
- Heap headroom còn lại khi allocation rate ở mức cao.
- RSS và tổng memory của container/process, không chỉ Java heap.
- Native memory, direct buffer, thread stack và metaspace nếu tổng RAM tiến gần giới hạn container.

### Headroom không phải một con số free heap tức thời

Có thể xem `Xmx - live set` như một ước lượng ban đầu về khoảng trống có thể dùng, nhưng đó không phải công thức bảo đảm an toàn. Trong khi GC chạy, ứng dụng vẫn cấp phát object mới. Headroom cần đủ để hấp thụ allocation trong khoảng thời gian GC cần để reclaim bộ nhớ, cộng thêm phần dự phòng cho burst và biến động live set.

Để lập giả thuyết sizing ban đầu, có thể ước lượng phần headroom cho allocation đang diễn ra bằng `allocation rate ở tải đỉnh × thời gian cần để GC reclaim`, rồi cộng biên dự phòng cho spike và sai số đo. Đây chỉ là mô hình ước lượng: allocation rate thay đổi theo thời gian, object có thể được reclaim ở nhiều thời điểm và GC chạy đồng thời; không dùng phép nhân này như một công thức bảo đảm `-Xmx`.

Do đó, không kết luận headroom đủ chỉ vì một snapshot cho thấy heap còn trống. Hãy xem chuỗi thời gian của heap occupancy, allocation rate và thời gian chu kỳ GC trong cùng một cửa sổ đo. Kiểm tra tình huống xấu nhất trong spike test và soak test, không chỉ mức trung bình.

`-XX:SoftMaxHeapSize` là giới hạn mềm cho heuristic kích thước heap. ZGC cố gắng không vượt qua mức này, nhưng vẫn có thể tăng heap vượt soft limit đến `-Xmx` nếu cần để tránh ứng dụng bị đình trệ chờ GC. Vì vậy, `SoftMaxHeapSize` không phải hard cap và không thay thế việc cấp đủ `-Xmx`.

Ví dụ:

```bash
java -XX:+UseZGC -Xmx8g -XX:SoftMaxHeapSize=6g -jar app.jar
```

JVM cố gắng giữ heap trong khoảng heuristic 6 GB nhưng vẫn có thể dùng đến 8 GB. Chỉ chọn hai mức này sau khi đo live set, burst allocation và giới hạn RAM của môi trường.

### Kiểm tra heap và cờ runtime

Có thể dùng `jcmd` để lấy snapshot chẩn đoán:

```bash
jcmd <pid> VM.flags
jcmd <pid> GC.heap_info
```

`VM.flags` giúp xác nhận collector và các cờ thực tế mà JVM nhận được; `GC.heap_info` cung cấp thông tin heap tại thời điểm gọi. Đây là snapshot, không thay thế GC log hoặc chuỗi metric liên tục. Không gọi lặp dày đặc các lệnh chẩn đoán có chi phí đáng kể trong lúc benchmark.

## 8. Theo dõi bộ nhớ process và container

`-Xmx` chỉ giới hạn Java heap. Tổng bộ nhớ process còn gồm metaspace, code cache, thread stack, direct buffer, native allocation, GC metadata và thư viện native. Container có thể bị OOM kill dù heap chưa chạm `-Xmx`.

Trong bài test, hãy theo dõi:

- RSS của process Java và memory usage của container.
- Giới hạn memory/cgroup và sự kiện OOM kill.
- Native memory nếu đã bật Native Memory Tracking trong cấu hình kiểm thử.
- Số lượng thread và mức sử dụng stack.
- Bộ nhớ direct/off-heap do ứng dụng hoặc framework quản lý.
- Hành vi commit/uncommit của ZGC nếu footprint dao động đáng kể.

ZGC mặc định có thể uncommit heap không sử dụng để trả bộ nhớ cho hệ điều hành. Tài liệu JDK 27 lưu ý commit/uncommit trong lúc ứng dụng chạy có thể ảnh hưởng latency. Nếu ứng dụng nhạy cảm với latency, có thể thử cố định `-Xms` bằng `-Xmx` và dùng `-XX:+AlwaysPreTouch`, nhưng cách này yêu cầu bộ nhớ được cam kết trước khi ứng dụng khởi động. Hãy kiểm tra tác động tới RSS và giới hạn container trước khi chọn.

## 9. Ma trận kiểm chứng kết quả sau nâng cấp

Ghi kết quả cho từng cấu hình trong cùng một bảng. Không chỉ ghi “pass” hoặc “fail”; cần giữ số đo để Prime hoặc đội vận hành có thể kiểm tra lại.

| Nhóm | Baseline | JDK 27 + G1 | JDK 27 + ZGC | Điều kiện đạt |
| --- | --- | --- | --- | --- |
| Throughput | Đo | Đo | Đo | Đạt tải mục tiêu và không giảm quá ngưỡng cho phép |
| Latency p95/p99 | Đo | Đo | Đo | Nằm trong SLO tại peak và sau spike |
| Error/timeout | Đo | Đo | Đo | Không vượt ngân sách lỗi |
| GC pause | Đo | Đo | Đo | Nằm trong ngân sách pause; không có pause bất thường |
| CPU | Đo | Đo | Đo | Còn headroom; không throttling kéo dài |
| Allocation rate | Đo | Đo | Đo | Không tạo burst vượt khả năng reclaim của heap |
| Heap/live set | Đo | Đo | Đo | Heap ổn định, còn headroom ở tải đỉnh |
| Process/container memory | Đo | Đo | Đo | Không tiến sát giới hạn gây OOM |
| Recovery | Đo | Đo | Đo | Queue, latency, CPU và heap trở lại vùng ổn định |

Sau mỗi lần chạy, lưu lại:

- JDK vendor, phiên bản/build, OS, CPU, container limit và JVM flags.
- Commit ứng dụng, dataset, workload profile và seed dữ liệu.
- Thời điểm bắt đầu/kết thúc từng giai đoạn test.
- GC log, JFR recording, metric dashboard và lỗi ứng dụng.
- Các thay đổi cấu hình giữa lần chạy và lý do thay đổi.

Chạy lặp lại các lượt kiểm thử quan trọng. Nếu kết quả dao động lớn giữa các lần chạy, cần tìm nguyên nhân như workload không ổn định, cache warm-up, noisy neighbor, CPU throttling hoặc benchmark generator bị quá tải trước khi kết luận collector tốt hơn.

## 10. Tiêu chí dừng thử nghiệm và rollback

Rollback criteria phải được thống nhất trước khi đưa candidate vào canary hoặc production. Ngưỡng cụ thể phụ thuộc SLO và giới hạn của dịch vụ; bảng dưới đây là ví dụ để chuyển thành policy của hệ thống:

| Tín hiệu | Điều kiện dừng/rollback minh họa |
| --- | --- |
| Latency | p99 vượt SLO liên tục trong cửa sổ đánh giá đã định trước hoặc tăng mạnh so với baseline |
| Throughput | Không đạt tải peak bắt buộc dù đã tăng tài nguyên trong ngân sách cho phép |
| Error rate | Timeout, 5xx hoặc lỗi nghiệp vụ vượt error budget |
| CPU | CPU JVM/host hoặc cgroup throttling duy trì ở mức khiến ứng dụng không còn headroom |
| Heap | Occupancy tiến sát `-Xmx`, headroom giảm liên tục hoặc xuất hiện allocation stall |
| Memory | RSS tiến sát giới hạn container, OOM kill hoặc native memory tăng bất thường |
| GC | Chu kỳ GC dày liên tục, không theo kịp allocation hoặc có dấu hiệu ứng dụng phải chờ reclaim |
| Correctness | Sai dữ liệu, mất message, trùng giao dịch hoặc hành vi nghiệp vụ thay đổi |
| Stability | JVM crash, restart loop, deadlock hoặc dependency không tương thích với JDK mới |

Ví dụ, đội vận hành có thể quy định rollback nếu p99 vượt SLO hơn 20% trong 5 phút liên tiếp, error rate vượt ngân sách trong 2 cửa sổ liên tiếp, hoặc container memory vượt 90% giới hạn trong thời gian kéo dài. Đây chỉ là ngưỡng minh họa; phải thay bằng con số phù hợp với SLO, autoscaling policy và đặc điểm traffic của hệ thống.

### Kế hoạch rollback

1. Triển khai candidate theo canary hoặc một nhóm instance giới hạn trước.
2. Giữ sẵn image JDK, artifact ứng dụng và cấu hình JVM của phiên bản đang chạy ổn định.
3. Ghi rõ cách quay lại collector trước đó. Với HotSpot JDK 27, G1 là mặc định; nếu muốn chắc chắn, có thể chọn `-XX:+UseG1GC` và bỏ `-XX:+UseZGC` khỏi lệnh khởi chạy.
4. Chuyển traffic khỏi canary, khởi động lại instance với image/cấu hình cũ và xác minh health check, throughput, error rate.
5. Theo dõi backlog, retry và dữ liệu phát sinh trong lúc rollback để bảo đảm không mất hoặc xử lý lặp giao dịch.
6. Giữ log, JFR và metric của candidate để phân tích nguyên nhân trước khi thử lại.

Không giả định có thể đổi collector đang chạy bằng cách thay cờ JVM. Lựa chọn G1/ZGC là cấu hình lúc khởi động; rollback collector thường cần khởi động lại JVM hoặc thay instance.

## 11. Giới hạn khi diễn giải kết quả

Một bài test tốt vẫn có những giới hạn cần ghi rõ:

- **Pause GC không phải latency ứng dụng:** request còn chịu ảnh hưởng của scheduler, lock, network, database, thread pool và safepoint khác.
- **Một lần chạy không đại diện mọi workload:** allocation pattern, live set, cache state và tỷ lệ request có thể khác production.
- **JFR có overhead:** profile template thu thập nhiều dữ liệu hơn nhưng có thể làm thay đổi kết quả benchmark. So sánh hai candidate với cùng mức instrumentation.
- **Allocation sampling không phải số đo tuyệt đối:** event mẫu giúp tìm allocation hot spot; cần hiểu sampling và kết hợp metric khác khi tính MB/s.
- **Heap used không bằng live set:** object chưa được thu gom hoặc đang chờ xử lý reference có thể làm snapshot gây hiểu nhầm. Xem chuỗi dữ liệu qua nhiều chu kỳ GC.
- **CPU thấp không luôn là tốt:** có thể workload generator, dependency hoặc giới hạn thread đã làm ứng dụng không tạo đủ tải.
- **CPU cao không luôn do GC:** kiểm tra application threads, JIT, kernel, throttling và các process khác trên host.
- **Một môi trường test sạch không mô phỏng đầy đủ production:** cần canary, giám sát thực tế và kế hoạch rollback sau khi kiểm thử tải đạt yêu cầu.
- **Kết quả benchmark không phải cam kết tương lai:** JDK build, CPU, kernel, container runtime và workload mới có thể làm thay đổi hành vi.

Không tuyên bố ZGC “nhanh hơn” chỉ vì pause ngắn hơn. Kết luận cần dựa trên việc candidate có đáp ứng đồng thời SLO latency, throughput, error rate, CPU và memory budget trong các giai đoạn peak, stress, spike, soak và recovery hay không.

## 12. Trạng thái và cấu hình hiện hành của ZGC

ZGC được giới thiệu dưới dạng tùy chọn ở các JDK trước và trở thành generational theo lộ trình sau:

| JDK | JEP | Trạng thái |
| --- | --- | --- |
| 21 | [JEP 439](https://openjdk.org/jeps/439) | Generational ZGC được giới thiệu dưới dạng tùy chọn |
| 23 | [JEP 474](https://openjdk.org/jeps/474) | Generational trở thành chế độ mặc định của ZGC; non-generational bị deprecated |
| 24 | [JEP 490](https://openjdk.org/jeps/490) | Loại bỏ chế độ non-generational và cờ `ZGenerational` |
| 25–27 | — | ZGC tiếp tục chỉ có chế độ generational; phải chọn bằng `-XX:+UseZGC` |

Với HotSpot JDK 27:

- Không chỉ định collector: G1 được chọn mặc định.
- Chọn ZGC: dùng `-XX:+UseZGC`.
- Không thêm `-XX:+ZGenerational` hoặc `-XX:-ZGenerational`; tùy chọn này đã bị loại bỏ từ JDK 24.
- `-Xmx` phải đủ cho live set và headroom tương ứng allocation rate.
- `-XX:SoftMaxHeapSize` là soft limit; `-Xmx` vẫn là giới hạn tối đa.

Hãy xác nhận collector và flags thực tế qua log khởi động hoặc `jcmd <pid> VM.flags`; đừng chỉ suy luận từ file cấu hình hoặc phiên bản JDK.

## Tài liệu tham khảo

- [Oracle JDK 27 — The Z Garbage Collector](https://docs.oracle.com/en/java/javase/27/gctuning/z-garbage-collector.html)
- [Oracle JDK 27 — Available Garbage Collectors](https://docs.oracle.com/en/java/javase/27/gctuning/available-collectors.html)
- [Oracle JDK 27 — The `java` Command: ZGC and Unified Logging Options](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html)
- [Oracle JDK 27 — Diagnostic Tools, JFR and `jcmd`](https://docs.oracle.com/en/java/javase/27/troubleshoot/diagnostic-tools.html)
- [JEP 439 — Generational ZGC (JDK 21)](https://openjdk.org/jeps/439)
- [JEP 474 — ZGC: Generational Mode (JDK 23)](https://openjdk.org/jeps/474)
- [JEP 490 — ZGC: Remove the Non-Generational Mode (JDK 24)](https://openjdk.org/jeps/490)
