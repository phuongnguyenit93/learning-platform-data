# Phân biệt CPU time, wall-clock time và các kiểu profile

## 1. Mục tiêu học tập

Một request mất 2 giây không có nghĩa nó dùng CPU trong 2 giây. Một profile có tổng 30 giây CPU không nhất thiết đến từ một khoảng quan sát dài 30 giây. Một nhánh chiếm 60% flame graph cũng chưa cho biết nó chiếm 60% latency của người dùng.

Để dùng Continuous Profiler trong Datadog, bạn cần xác định ba điều trước khi nhìn hotspot: **đang đo tài nguyên gì, trong phạm vi nào và bằng đơn vị nào**. Nếu ba điều này không rõ, một biểu đồ chính xác vẫn có thể dẫn tới cách tối ưu sai.

Sau bài này, bạn có thể:

- Phân biệt elapsed time, CPU time và thời gian chờ trong một luồng xử lý.
- Đọc thời gian ở cấp request, thread, process và nhiều instance mà không cộng sai các khoảng chồng lấn.
- Giải thích khác biệt giữa CPU profile, wall-time profile, allocation profile và dữ liệu về locks hoặc bộ nhớ.
- Đọc đúng trọng số, mẫu số và phạm vi của flame graph.
- Chọn tín hiệu bổ sung khi profile không đủ để giải thích latency.
- Thiết kế bài kiểm chứng nhỏ để xác nhận loại profile đang dùng thực sự phản ánh điều gì.

Các tên kiểu profile trong bài mô tả nhóm ngữ nghĩa. Khả năng có sẵn, cơ chế thu thập và đơn vị cụ thể phụ thuộc runtime, phiên bản profiler/tracer và cấu hình Datadog đang sử dụng. Không mặc định mọi ứng dụng đều có đủ mọi loại profile.

## 2. Ba câu hỏi về thời gian

Hãy bắt đầu từ một thao tác đọc dữ liệu rồi tạo phản hồi:

```text
0 ms       request đến, task được gửi vào pool
0–100 ms   task chờ được chạy
100–140 ms task xử lý trên CPU
140–340 ms task chờ I/O
340–350 ms task xử lý kết quả và hoàn tất
```

Trong mô hình đơn giản này:

```text
Thời gian từ request đến hoàn tất: 350 ms
Thời gian từ task bắt đầu đến hoàn tất: 250 ms
CPU time của phần task minh họa: 50 ms
Thời gian trước khi task bắt đầu: 100 ms
Thời gian chờ I/O trong task: 200 ms
```

Đây là mô hình minh họa với các đoạn không chồng lấn. Trong chương trình thật có thể có nhiều thread, các nhánh song song, xử lý runtime hoặc công việc ngoài phạm vi được đo.

Ba câu hỏi tương ứng là:

1. Người gọi phải chờ bao lâu để nhận kết quả?
2. Công việc thực sự tiêu thụ bao nhiêu thời gian xử lý trên CPU?
3. Phần thời gian còn lại đang chờ ở đâu và do điều kiện gì?

Không một loại profile đơn lẻ tự trả lời đầy đủ cả ba câu hỏi.

## 3. Wall-clock time trong profiling là elapsed time

Trong ngữ cảnh phân tích hiệu năng, wall-clock time thường chỉ thời gian trôi qua giữa hai mốc. Nó bao gồm cả lúc hoạt động đang chạy, bị tạm dừng, chờ I/O, chờ khóa, chờ được lập lịch hoặc chờ một hoạt động khác, tùy ranh giới bạn đặt.

Cần phân biệt hai cách dùng từ “đồng hồ”:

| Cách dùng | Mục đích |
|---|---|
| Timestamp theo lịch | Định vị sự kiện trong ngày, đối chiếu giữa hệ thống |
| Đồng hồ đơn điệu đo khoảng | Tính duration của một hoạt động trong cùng môi trường đo |

Trong Java, ví dụ sau đo elapsed time của khối code; nó không đo CPU time:

```java
long started = System.nanoTime();
doWork();
long elapsedNanos = System.nanoTime() - started;
```

`doWork()` có thể chờ network, ngủ, chờ khóa hoặc chạy tính toán. Tất cả đều làm thời gian trôi qua tăng. Giá trị từ đồng hồ đơn điệu này phục vụ tính khoảng trong JVM; không dùng giá trị thô của nó làm timestamp chung để ghép với một máy khác.

Khi đối chiếu traces, metrics và profiles giữa nhiều máy, cần hiểu timestamp, múi giờ hiển thị và cửa sổ thu thập. Một khoảng bị lệch hoặc một cửa sổ rộng hơn có thể khiến bạn gán công việc ngoài sự cố vào phần đang phân tích.

## 4. CPU time là thời gian được thực thi trên CPU

CPU time phản ánh thời gian thực thi trên CPU của phạm vi được đo, chẳng hạn một thread hoặc một process. Tùy nguồn số đo và cơ chế profiler, việc phân loại user time, system time hoặc native work có thể khác nhau.

Về khái niệm:

```text
elapsed time của một thread
    gồm thời gian chạy trên CPU
    và thời gian không chạy trong khoảng quan sát
```

Phần “không chạy” có nhiều nguyên nhân. Thread có thể đang ngủ, chờ khóa, chờ I/O, chờ kết quả khác, hoặc có thể sẵn sàng chạy nhưng chưa được scheduler cấp CPU. Vì vậy, CPU thấp không tự chứng minh rằng ứng dụng không thiếu tài nguyên.

Nếu container bị giới hạn hoặc throttling CPU, tác vụ có thể chậm dù mức CPU nhìn ở host không cao. Cần đọc số đo theo đúng quota, process và host. Một phần trăm CPU chỉ có ý nghĩa khi biết mẫu số của nó.

CPU profile giúp điều tra đường gọi tiêu thụ CPU. Nó không tự mô tả đầy đủ mọi khoảng không chạy trên CPU, và cũng không tự quy CPU của một process cho từng request nếu thiếu cơ chế liên kết phù hợp.

## 5. Đơn vị tổng hợp thay đổi cách đọc con số

Giả sử một process dùng tổng cộng 180 CPU-seconds trong cửa sổ 60 giây:

```text
180 CPU-seconds / 60 elapsed-seconds = trung bình 3 core đang bận
```

Nếu công cụ lấy một core làm 100%, giá trị tương ứng có thể là 300%. Nếu chuẩn hóa theo bốn core khả dụng thì cùng lượng xử lý tương ứng 75%. Hai biểu đồ có thể mô tả cùng hiện tượng bằng mẫu số khác nhau.

Điều này không có nghĩa mỗi request mất 3 giây hoặc process chạy nhanh gấp ba lần. Nó chỉ mô tả mức sử dụng CPU tổng hợp trong khoảng quan sát.

| Phạm vi | Điều cần xác định |
|---|---|
| Thread | CPU của đúng thread nào, có công việc khác xen vào không |
| Process | Có gồm GC, scheduler và tác vụ nền không |
| Container | Quota và cách chuẩn hóa tài nguyên là gì |
| Host | Số core và workload khác đang chạy |
| Service | Có cộng nhiều process hoặc instance không |
| Request | Cách quy thuộc CPU cho request được thực hiện ra sao |

Nếu một dashboard cộng CPU của mười instance còn profile chỉ lấy một process, hai tổng số không nên được so sánh trực tiếp. Chọn cùng phạm vi trước khi tìm lý do chúng khác nhau.

## 6. Concurrency làm tổng thời gian lớn hơn thời gian người dùng chờ

Một request tạo hai tác vụ chạy song song:

```text
Thời gian trôi qua: 0--------------------------------500 ms
Nhánh A:           [-----------400 ms CPU-----------]
Nhánh B:           [-----------400 ms CPU-----------]
Tổng hợp:                                          [50 ms]
```

Hai nhánh có thể tiêu thụ tổng khoảng 800 ms CPU, trong khi request chỉ chờ khoảng 450–500 ms trong ví dụ. Phải có đủ khả năng thực thi song song và các giả định khác phù hợp; con số minh họa không bảo đảm cho mọi máy hoặc mọi tải.

Chiều ngược lại cũng xảy ra: một request chờ 2 giây nhưng chỉ tiêu thụ 20 ms CPU nếu phần lớn thời gian là I/O hoặc chờ tài nguyên.

Với wall-time profile tổng hợp theo thread, tổng trọng số thời gian cũng có thể vượt chiều dài cửa sổ. Nếu tám thread đều thuộc phạm vi quan sát trong 60 giây và cơ chế đo tính đủ thời gian của chúng, tổng khái niệm có thể là 480 thread-seconds. Đó không phải 480 giây latency của một request.

Khi đọc dữ liệu cụ thể, cần kiểm tra profiler tính trọng số thế nào và có bao gồm mọi trạng thái thread hay không. Không tự giả định mọi wall-time profile đều cộng thời gian của mọi thread theo cùng một quy tắc.

## 7. CPU profile thực sự cho biết gì?

CPU profile thường quy hoạt động CPU hoặc trọng số lấy mẫu tương ứng về stack. Nó giúp trả lời:

- Code path nào đóng góp nhiều vào CPU trong phạm vi được chọn?
- Một thay đổi đã làm công việc CPU chuyển từ nhánh nào sang nhánh nào?
- CPU nằm trong code ứng dụng, thư viện, runtime hay native work có thể quan sát được?

Những công việc thường đáng điều tra gồm serialize/deserialize, parse, mã hóa, nén, tính toán, copy dữ liệu và GC. Một tên phương thức xuất hiện lớn chưa đủ để kết luận nó được triển khai kém; có thể nó đang xử lý nhiều công việc hợp lệ.

Đơn vị hiển thị có thể là thời gian ước tính, số mẫu hoặc trọng số khác. Chỉ quy đổi từ số mẫu sang thời gian khi cơ chế thu thập và công cụ định nghĩa phép quy đổi đó. Không mặc định một mẫu luôn tương ứng một khoảng cố định trong mọi profile.

Nếu một hàm không xuất hiện, có thể nó chưa được lấy mẫu, nằm ngoài bộ lọc, quá ngắn trong cửa sổ, không có symbol rõ hoặc thuộc phần không được thu thập. “Không có mẫu” yếu hơn nhiều so với “không chạy”.

## 8. Wall-time profile có ích ở đâu?

Một wall-time hoặc elapsed-time profile, nếu được hỗ trợ, có thể cung cấp góc nhìn về stack gắn với thời gian trôi qua, bao gồm một số trạng thái không chạy trên CPU theo thiết kế của profiler. Nó thường có ích khi latency cao nhưng CPU profile chưa giải thích được.

Ví dụ các stack có thể liên quan đến:

- Chờ I/O hoặc kết quả của client.
- Chờ khóa hoặc điều kiện đồng bộ.
- Chờ future, worker hoặc một giai đoạn điều phối.
- Công việc dài nhưng chỉ chạy CPU một phần nhỏ thời gian.

Tuy nhiên, kiểu profile này không tự xác định nguyên nhân cuối cùng của việc chờ. Một stack đang đợi connection cho biết điểm chờ trong ứng dụng; để hiểu vì sao pool hết connection, cần thêm metrics pool, transaction hoặc dependency.

Cũng không nên hiểu frame chờ rộng là frame đó “lãng phí CPU”. Nó có thể đang tiêu thụ rất ít CPU nhưng giữ một thread hoặc tài nguyên trong thời gian dài. Tối ưu cần nhắm đúng tài nguyên và mục tiêu.

Hãy đọc định nghĩa của loại profile đang có: tập thread nào được tính, các trạng thái được phân loại ra sao, stack được lấy tại mốc nào và trọng số có ý nghĩa gì. Cùng từ “wall” không bảo đảm hai công cụ khác nhau có hoàn toàn cùng ngữ nghĩa.

## 9. Queue wait không tự xuất hiện như stack của task

Một task nằm trong hàng đợi chưa được worker thực thi thì chưa có call stack thực thi của chính phần thân task trên worker đó. Vì vậy, có wall-time profile không đồng nghĩa bạn tự nhìn thấy đầy đủ thời gian từ enqueue đến start của từng task.

```mermaid
flowchart LR
    A[Submit task] --> B[Chờ trong queue]
    B --> C[Worker bắt đầu]
    C --> D[Code và dependency]
    D --> E[Task hoàn tất]
```

Để điều tra queue wait, có thể cần:

- Timestamp hoặc duration từ lúc submit đến lúc bắt đầu.
- Kích thước queue, số worker active và task bị từ chối.
- Traces hoặc instrumentation có ranh giới lập lịch phù hợp.
- Logs trạng thái tác vụ khi cần điều tra một trường hợp cụ thể.

Profile có thể cho thấy worker đang bận ở đâu hoặc thread gọi đang chờ kết quả gì. Những dữ liệu đó giúp hiểu áp lực, nhưng chưa thay thế phép đo thời gian task bị giữ trong queue.

Đây là ví dụ về việc chọn đúng ranh giới đo. Thời gian phần thân task là 100 ms không mâu thuẫn với việc người dùng chờ 1 giây nếu task đã chờ worker 900 ms.

## 10. Các kiểu profile là các phép đo khác nhau

| Kiểu dữ liệu | Trọng số có thể gặp | Câu hỏi phù hợp | Cần tránh nhầm |
|---|---|---|---|
| CPU | Thời gian CPU, mẫu hoặc trọng số CPU | Code nào tiêu thụ xử lý? | CPU time với request duration |
| Wall/elapsed | Thời gian hoặc trọng số theo stack/thực thi được quan sát | Thời gian trôi qua gắn với đâu? | Tổng thời gian thread với thời gian một request |
| Allocation size | Bytes cấp phát theo dữ liệu lấy mẫu/ước lượng | Code nào tạo nhiều dữ liệu trên heap? | Bytes cấp phát với bytes còn sống |
| Allocation count | Số lượng đối tượng theo cơ chế đo | Code nào tạo nhiều đối tượng? | Nhiều đối tượng với nhiều bytes |
| Live/in-use memory, nếu có | Bytes hoặc đối tượng còn tồn tại trong phạm vi đo | Bộ nhớ đang được giữ ở đâu? | Một ảnh quan sát với bằng chứng leak dài hạn |
| Lock/contention, nếu có | Thời gian chờ, số lần hoặc trọng số sự kiện | Đồng bộ hóa có gây trì hoãn không? | Chờ khóa với CPU hoặc thời gian giữ khóa |

Danh sách này không phải ma trận tính năng Datadog cho mọi runtime. Xác nhận loại profile thực sự nhận được, cơ chế sampling và đơn vị trên giao diện đang dùng.

Không đặt phần trăm CPU cạnh phần trăm allocation rồi cộng chúng thành một “tỷ lệ tổng”. Chúng có tài nguyên, mẫu số và thường cả tập sự kiện khác nhau.

## 11. Allocation size khác allocation count

Hai đoạn code có thể tạo:

```text
A: 1.000.000 đối tượng nhỏ
B: 100 đối tượng rất lớn
```

Nếu đang xem số đối tượng, A có thể nổi bật. Nếu đang xem tổng bytes, B có thể quan trọng hơn, tùy kích thước thực tế. Mỗi góc nhìn giúp trả lời một câu hỏi khác nhau về chi phí cấp phát, quản lý đối tượng và áp lực GC.

Allocation profile có thể dùng sự kiện lấy mẫu và trọng số ước lượng. Không mặc định số hiển thị là phép đếm đầy đủ từng đối tượng. Cần giữ cùng cách thu thập và cùng đơn vị khi so sánh.

Quan trọng hơn, một đối tượng được cấp phát rồi thu gom nhanh không còn góp vào bộ nhớ sống sau đó. Tổng bytes cấp phát trong một phút có thể lớn hơn rất nhiều kích thước heap tại một thời điểm mà vẫn không có rò rỉ bộ nhớ.

Muốn điều tra memory leak, cần bằng chứng về retention bất thường qua thời gian, workload và vòng đời dữ liệu. Allocation profile giúp tìm nơi tạo đối tượng; nó không tự chứng minh ai đang giữ chúng và trong bao lâu.

## 12. Lock wait, lock hold và số lần tranh chấp

Ba đại lượng sau dễ bị gộp nhầm:

- **Wait duration:** một bên phải chờ để có quyền đi tiếp bao lâu.
- **Hold duration:** bên đang nắm giữ tài nguyên giữ nó bao lâu.
- **Contention count:** bao nhiêu lần xảy ra tranh chấp theo cơ chế ghi nhận.

Một khóa có thể ít lần tranh chấp nhưng mỗi lần chờ rất dài. Khóa khác có nhiều lần chờ rất ngắn. Tùy mục tiêu latency hoặc throughput, ưu tiên xử lý có thể khác nhau.

Dữ liệu contention có thể quy về stack của waiter, owner hoặc loại sự kiện khác theo công cụ. Đừng đọc stack của thread đang chờ như chắc chắn đó là code giữ khóa gây chậm. Cần biết dữ liệu đang quy thuộc cho bên nào.

Không phải mọi loại đồng bộ hoặc chờ đều được ghi trong một lock profile. I/O, queue, connection pool, coordination native hoặc thư viện khác có thể cần dữ liệu riêng. Vắng sự kiện contention không loại trừ toàn bộ thời gian chờ.

Trước khi thay đổi cơ chế đồng bộ, xác nhận tài nguyên được bảo vệ, tính đúng đắn và tác động dưới concurrency. Giảm thời gian khóa bằng cách bỏ điều kiện bảo vệ bắt buộc có thể làm dữ liệu sai dù biểu đồ nhìn đẹp hơn.

## 13. Đọc flame graph theo tài nguyên đang chọn

Một flame graph tổng hợp thường thể hiện chiều rộng theo phần trọng số của stack trong tập dữ liệu được chọn. Các tầng thể hiện quan hệ trong call stack, không phải mức độ nghiêm trọng. Vị trí ngang thường không phải thứ tự thời gian của request.

Cùng một frame có thể rộng trong allocation profile nhưng nhỏ trong CPU profile. Điều đó phù hợp nếu nó tạo nhiều bytes mà bản thân không chiếm nhiều CPU so với các công việc khác. Ngược lại, thuật toán tính toán có thể tốn CPU nhưng cấp phát rất ít.

| Điều cần đọc | Câu hỏi kiểm tra |
|---|---|
| Loại profile | CPU, wall, bytes, đối tượng hay contention? |
| Đơn vị | Thời gian, mẫu hoặc trọng số nào? |
| Phạm vi | Process, thread, service, version và thời gian nào? |
| Frame cha/con | Inclusive hay self weight? |
| Bộ lọc | Mẫu số đã thay đổi như thế nào sau khi lọc? |
| Call path | Cùng method được gọi từ đường nào? |

Inclusive weight của frame cha thường bao gồm phần con theo cách tổng hợp của công cụ. Đừng cộng lại cha và con như hai khoản độc lập. Frame framework rộng có thể chỉ vì nó là tổ tiên của phần lớn xử lý.

Một phương thức xuất hiện trên nhiều call path cần được đọc cả theo tổng hợp và theo từng caller. Tên method giống nhau chưa đủ để hiểu loại công việc và dữ liệu đầu vào.

## 14. Phần trăm luôn có mẫu số

Giả sử một nhánh có trọng số CPU như sau, trong hai cửa sổ đã được chọn:

| Cửa sổ | Tổng trọng số CPU | Trọng số nhánh X | Tỷ lệ X |
|---|---:|---:|---:|
| A | 100 đơn vị | 40 đơn vị | 40% |
| B | 200 đơn vị | 50 đơn vị | 25% |

Phần trăm X giảm nhưng trọng số tuyệt đối X tăng. Không thể nói X đã dùng ít tài nguyên hơn chỉ từ chiều rộng tương đối.

Chiều ngược lại cũng có thể xảy ra: sau tối ưu một nhánh khác, X giữ nguyên chi phí nhưng chiếm tỷ lệ lớn hơn trong tổng. Đây là thay đổi mẫu số, không tự chứng minh X bị hồi quy.

Ngoài mẫu số của tài nguyên, còn có mẫu số của workload. Nếu số request tăng gấp đôi, CPU tổng tăng không nhất thiết là hiệu quả kém đi. Nên xem tài nguyên trên một đơn vị công việc tương đương, cùng latency, lỗi và throughput.

Khi lọc một endpoint hoặc thread, mẫu số có thể đổi từ toàn process sang tập con. Ghi lại bộ lọc trước khi chia sẻ nhận xét “nhánh này chiếm 70%”. Thiếu phạm vi, câu nói đó không đủ để người khác đánh giá.

## 15. Vì sao CPU metric và CPU profile có thể không khớp trực tiếp?

Metrics và profiles có thể dùng cơ chế thu thập, thời điểm, phạm vi và đơn vị khác nhau. Trước khi kết luận dữ liệu sai, kiểm tra:

1. Metric của host, container, process hay toàn service?
2. Profile có bao gồm cùng process và cùng cửa sổ không?
3. Metric là tỷ lệ đã chuẩn hóa theo quota/core hay thời gian CPU tích lũy?
4. Profile đang hiển thị mẫu, thời gian ước tính hay phần trăm sau lọc?
5. Có thread, native frame, runtime work hoặc symbol chưa được biểu diễn đầy đủ không?
6. Có warm-up, restart, dữ liệu đến trễ hoặc khoảng thiếu thu thập không?

Ví dụ CPU process có thể gồm GC và công việc nền. Nếu profile đang lọc một nhóm stack của request, tổng của nó đương nhiên không nên bằng toàn bộ process CPU.

CPU profiler cũng có độ phân giải và giới hạn quan sát. Chênh lệch nhỏ trong cửa sổ ngắn không đủ để suy ra một regression. Cần đủ dữ liệu, điều kiện so sánh hợp lý và hiểu cách công cụ xử lý trọng số.

## 16. APM span duration không phải CPU profile theo request

Một span đo một hoạt động trong khoảng từ bắt đầu đến kết thúc. Duration thường là elapsed time của hoạt động đó theo ranh giới instrumentation. Nó có thể bao gồm chờ I/O, queue, khóa hoặc công việc của các thread khác.

Một parent span và child spans có thể chồng lấn. Hai child span chạy song song không cộng tuyến tính thành duration của parent. “Thời gian còn lại” trên một waterfall cũng cần đọc theo ngữ nghĩa của công cụ, không tự gọi toàn bộ là CPU.

Liên kết APM với profiles, nếu runtime và cấu hình hỗ trợ, giúp thu hẹp khoảng thời gian hoặc hoạt động cần xem. Nhưng mức quy thuộc profile cho request phải theo khả năng thật của integration; không tự coi toàn bộ profile cùng phút là tài nguyên của trace đang mở.

Một cách sử dụng hợp lý là:

```text
APM: phần latency nào và đường xử lý nào cần giải thích?
CPU profile: code nào đang tiêu thụ CPU trong phạm vi phù hợp?
Wall/lock dữ liệu: thời gian không chạy có thể gắn với đâu?
Metrics: tài nguyên và tải có hỗ trợ giả thuyết không?
Logs: sự kiện, timeout, retry hoặc thay đổi nào diễn ra?
```

Nếu chưa có dữ liệu để quy thuộc chính xác, hãy ghi rõ đây là giả thuyết cấp tiến trình hoặc cấp service. Không biến tương quan thời gian thành khẳng định nguyên nhân cho từng request.

## 17. Chọn kiểu profile từ triệu chứng

| Triệu chứng ban đầu | Dữ liệu ưu tiên | Bằng chứng bổ sung |
|---|---|---|
| CPU tăng, throughput tương tự | CPU profile | CPU/quota, version, workload, traces |
| Latency tăng, CPU thấp | Wall/chờ/lock nếu có | Queue, pool, dependency, scheduler |
| GC nhiều và allocation tăng | Allocation size/count | Heap, GC, CPU, workload |
| Bộ nhớ sống tăng kéo dài | Dữ liệu live/retained phù hợp nếu có | GC, cache, vòng đời đối tượng, heap analysis |
| Tail latency tăng khi concurrency cao | Contention/chờ nếu có | Locks, pools, thread state, traces |
| Chỉ một version bất thường | Cùng loại profile giữa version | Phân bố request, cấu hình, tài nguyên |
| Background job ảnh hưởng API | CPU/wall trong đúng process | Lịch job, throughput API, queue và giới hạn |

Bảng là điểm bắt đầu. Một triệu chứng có thể có nhiều nguyên nhân, và mỗi loại profile chỉ quan sát một phần. Chẳng hạn CPU tăng vì GC có thể liên quan đến allocation; allocation tăng lại có thể do retry từ một dependency lỗi. Cần nối các bằng chứng theo đường nhân quả có thể kiểm tra.

Không bật hoặc phân tích một loại profile chỉ vì nó có sẵn. Hãy nêu trước câu hỏi mà dữ liệu đó cần trả lời và điều gì sẽ làm bạn thay đổi giả thuyết.

## 18. Ba tình huống với cùng latency 1 giây

### Trường hợp A: tính toán chiếm phần lớn

Một request chủ yếu chạy một thuật toán trên CPU. CPU profile có stack ứng dụng nổi bật; CPU metrics tăng theo tải. Wall duration cũng dài, nhưng phần chờ nhỏ trong giả thuyết này.

Hướng kiểm tra là thuật toán, dữ liệu đầu vào, số lần gọi và công việc lặp. Cần xác nhận thay đổi code vẫn cho kết quả đúng và có tác động đáng kể ở workload thật.

### Trường hợp B: chờ dependency

Request chỉ dùng ít CPU rồi chờ HTTP downstream. CPU profile ít giải thích được 1 giây, trong khi trace của client và dependency cho thấy phần chờ dài.

Hướng kiểm tra là downstream, network, retry và deadline. Tối ưu vòng lặp nhỏ trong ứng dụng có thể không cải thiện latency đáng kể nếu dependency vẫn chiếm gần toàn bộ đường quan trọng.

### Trường hợp C: chờ được thực thi

Request gửi task vào pool. Task chờ lâu rồi thực thi nhanh. Profile của phần thân task có thể hoàn toàn bình thường, còn metrics queue và submit-to-start tăng mạnh.

Hướng kiểm tra là pool, workload cạnh tranh, task quá hạn vẫn chạy và năng lực downstream. Tăng worker không tự bảo đảm tốt hơn nếu tài nguyên thật bị giới hạn ở database hoặc CPU quota.

Cùng con số latency nhưng ba tình huống cần ba hướng điều tra khác nhau. Phân biệt thời gian giúp tránh tối ưu sai tầng.

## 19. Thử nghiệm nhỏ để hiểu dữ liệu đang có

Chuẩn bị môi trường lab với dữ liệu giả, giới hạn tải, duration ngắn và khả năng dọn tài nguyên. Không gây nghẽn hoặc cấp phát không giới hạn trên hệ thống dùng chung.

Thực hiện lần lượt:

| Kịch bản | Mục đích | Điều dự kiến cần kiểm chứng |
|---|---|---|
| Tính toán có giới hạn | Tạo hoạt động CPU | CPU profile và metrics phản ánh công việc |
| Chờ có giới hạn | Tạo elapsed time với ít CPU | Duration tăng, CPU không tăng tương đương |
| Hai nhánh song song | Quan sát tổng và chồng lấn | CPU tổng có thể khác elapsed của request |
| Queue nhỏ có kiểm soát | Phân biệt wait trước start | Task duration khác submit-to-end |
| Nhiều đối tượng nhỏ | Xem allocation count | Count và bytes có thể có thứ hạng khác |
| Ít đối tượng lớn | Xem allocation size | Không suy retained heap chỉ từ bytes |

Đừng coi “dự kiến” là kết quả đã xác nhận. Ghi loại profile thực sự nhận được, độ dài cửa sổ, bộ lọc và đơn vị, rồi đối chiếu với những mốc ứng dụng tự đo.

Nếu không có wall hoặc contention profile trong môi trường đó, hãy ghi giới hạn và dùng metrics/traces phù hợp. Không giả lập tên một loại profile rồi diễn giải CPU profile như thể nó đã đo thời gian chờ.

## 20. Giữ phép so sánh có ý nghĩa

Trước và sau một thay đổi, cố gắng giữ:

- Cùng phạm vi service, env, version hoặc nhóm version được so sánh rõ ràng.
- Cùng loại tài nguyên và đơn vị profile.
- Workload tương đương về endpoint, kích thước dữ liệu, concurrency và cache.
- Khoảng quan sát đủ đại diện, tránh chỉ đo warm-up.
- Cùng cách lọc và hiểu rõ việc chuẩn hóa theo request hoặc đơn vị nghiệp vụ.
- Theo dõi latency, lỗi, throughput và tài nguyên phụ để phát hiện đánh đổi.

Nếu workload không thể giữ giống nhau, ghi nhận sự khác biệt và giới hạn kết luận. Một profile production có thể cho hướng điều tra tốt nhưng chưa phải phép thử đối chứng hoàn hảo.

Đánh giá overhead của chính profiling khi triển khai hoặc đổi cấu hình: CPU, bộ nhớ, GC, latency, throughput và lượng telemetry. Mức ảnh hưởng phụ thuộc môi trường, không có một tỷ lệ cố định cho mọi ứng dụng.

Kiểm soát nhãn và dữ liệu thu thập. `service`, `env`, `version` ổn định có ích cho so sánh; các định danh request hoặc user biến thiên liên tục thường không phù hợp làm tag cho mọi metric. Không đưa dữ liệu nhạy cảm vào profile label chỉ để tạo liên kết thuận tiện.

## 21. Mẫu ghi nhận một phát hiện từ profile

```text
Mục tiêu điều tra:
Service / env / version:
Runtime và phiên bản profiler/tracer:
Khoảng thời gian:
Workload và concurrency:

Loại profile:
Đơn vị và ý nghĩa trọng số:
Phạm vi process / thread / instance:
Bộ lọc đang áp dụng:

Phát hiện:
Call path hoặc frame:
Self hay inclusive weight:
Giá trị tuyệt đối và tỷ lệ:
Mẫu số của tỷ lệ:

Đối chiếu:
Elapsed time của hoạt động:
CPU metrics và cách chuẩn hóa:
Queue / I/O / lock / GC liên quan:
Trace hoặc logs hỗ trợ:

Giả thuyết:
Phép kiểm chứng:
Kết quả và điều chưa chứng minh:
```

Mẫu giúp một người khác hiểu chính xác câu nói “code này tốn nhiều thời gian”. Họ cần biết đó là CPU, elapsed, thời gian chờ hay một trọng số khác để đánh giá hướng xử lý.

## 22. Câu hỏi tự kiểm tra

1. Vì sao `System.nanoTime()` bao quanh một thao tác không tự đo CPU time?
2. Một process có thể dùng 180 CPU-seconds trong 60 giây không? Con số đó có ý nghĩa gì?
3. CPU 300% và CPU 75% có thể mô tả cùng lượng xử lý trong điều kiện nào?
4. Hai nhánh song song làm quan hệ giữa tổng CPU và request latency thay đổi thế nào?
5. Vì sao tổng thread-wall time có thể lớn hơn cửa sổ quan sát?
6. Một task đang nằm trong queue đã có stack thực thi phần thân trên worker chưa?
7. Allocation count và allocation bytes trả lời hai câu hỏi nào?
8. Vì sao bytes cấp phát lớn chưa đủ kết luận memory leak?
9. Một lock profile quy dữ liệu cho waiter có thể bị đọc sai ra sao?
10. Tỷ lệ hotspot giảm có bảo đảm chi phí tuyệt đối giảm không?
11. Cần kiểm tra gì trước khi so CPU metric của service với CPU profile của một process?
12. Nếu latency tăng nhưng CPU profile không có hotspot rõ, bước tiếp theo của bạn là gì?

Hãy mô tả mỗi phát hiện bằng tài nguyên, đơn vị, phạm vi và ranh giới thời gian. Khi bốn yếu tố này rõ ràng, bạn có thể chọn đúng kiểu profile, kết nối với APM cùng metrics và kiểm chứng thay đổi code bằng mục tiêu vận hành thực tế.
