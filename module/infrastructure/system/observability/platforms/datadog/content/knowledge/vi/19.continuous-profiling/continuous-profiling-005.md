# Điều tra cấp phát bộ nhớ, contention và phương thức tốn tài nguyên

Một phương thức xuất hiện nổi bật trong profile chưa tự là đoạn code phải sửa. Nó có thể được gọi rất nhiều vì traffic lớn, cấp phát đối tượng tạm thời hợp lệ, chờ một dependency hoặc đứng ở tầng cha của những phương thức mới thực sự dùng CPU. Điều tra bằng Continuous Profiling cần bắt đầu từ triệu chứng và loại tài nguyên, sau đó đi theo stack tới nguyên nhân có thể kiểm chứng.

Bài học này trình bày cách dùng Datadog để điều tra allocation, contention và phương thức tốn tài nguyên. Các ví dụ chủ yếu dùng Java, đồng thời giữ nguyên tắc rằng tên profile, cách thu mẫu và phạm vi hỗ trợ khác nhau giữa các runtime. Con số và stack trong bài là minh họa phân tích, không phải dữ liệu đã đo trên hệ thống thật.

## 1. Chuyển triệu chứng thành hướng điều tra

Không bắt đầu bằng việc chọn frame rộng nhất của một profile bất kỳ. Trước hết xác định vấn đề người vận hành đang thấy:

| Triệu chứng | Hướng dữ liệu nên xem trước |
| --- | --- |
| CPU tăng, throughput không tăng tương ứng | CPU profile và CPU/request |
| GC tăng, heap có nhiều chu kỳ thu gom | Allocation count, allocated memory và runtime metrics |
| Mức bộ nhớ còn sống tăng dài hạn | Live heap khi có hỗ trợ, xu hướng heap và retained objects |
| Latency tăng trong khi CPU không cao | Wall time/timeline, trạng thái thread, waits và dependency |
| Nhiều request chờ ở một tài nguyên dùng chung | Contention, lock owner, pool và queue |
| Một phiên bản mới dùng tài nguyên hơn | So sánh profile trong workload tương đương |

Một sự cố có thể có nhiều hướng cùng lúc. Ví dụ tạo quá nhiều đối tượng tạm thời gây GC, làm thread giữ lock lâu hơn và tăng thời gian chờ. Cần phân biệt tác nhân đầu với những hiệu ứng khuếch đại.

Viết giả thuyết ban đầu có thể bị bác bỏ, chẳng hạn: “Phiên bản mới cấp phát thêm bộ đệm khi tạo response, làm tăng allocation/request và GC.” Giả thuyết này rõ hơn “Java bị chậm”.

## 2. Chốt phạm vi và chất lượng profile

Trước khi đọc stack, ghi:

```text
Service và môi trường
Application version
Khoảng thời gian
Host/container/process hoặc runtime identity
Profile type và đơn vị
JDK/runtime, SDK và profiler engine
Workload trong khoảng đo
Các thay đổi triển khai gần đó
```

Kiểm tra profile có thực sự từ process bị ảnh hưởng và có giao với cửa sổ sự cố không. Một profile tổng hợp cả service có thể che một instance khác biệt hoặc gộp nhiều endpoint có workload rất khác.

Profile types và tính năng phụ thuộc runtime, phiên bản và engine. Đặc biệt, không áp ý nghĩa của Go Mutex/Block profile hoặc Python Lock Wait Time cho Java chỉ vì đều nói tới chờ tài nguyên. Kiểm tra loại dữ liệu đang có trong môi trường. [Tài liệu Profile Types](https://docs.datadoghq.com/profiler/profile_types/).

Nếu thiếu loại profile cần điều tra, phân biệt rõ “không có bằng chứng về contention” với “nguồn thu hiện tại chưa quan sát loại contention đó”. Không có dữ liệu không đồng nghĩa thời gian chờ bằng 0.

## 3. Đọc đúng self, inclusive và kiểu hiển thị

Hai số thường cần phân biệt:

| Góc nhìn | Ý nghĩa |
| --- | --- |
| Inclusive/total của frame | Tài nguyên của đường gọi gồm công việc bên dưới theo phép tổng hợp đang xem |
| Self của phương thức | Phần quy về chính phương thức, không tính phần quy cho callee theo cách hiển thị đó |

Ví dụ CPU profile minh họa:

```text
OrderController.list                 40% inclusive
└─ OrderRenderer.render              36% inclusive
   ├─ PayloadFormatter.format        25% inclusive
   └─ JsonWriter.write               11% inclusive
```

Không cộng 40 + 36 + 25 + 11 rồi xem đó là tổng CPU. Các frame cha con có phần bao nhau. Nếu controller self rất thấp, sửa controller chỉ vì inclusive cao có thể không tác động vào công việc tốn CPU.

Flame graph gộp các stack tương tự; nó không phải một timeline từ trái sang phải. Độ rộng còn phụ thuộc profile type đang chọn, chẳng hạn CPU hoặc allocated memory. Datadog cũng có top list theo self và các cách xem timeline/call graph để hỗ trợ những câu hỏi khác nhau. [Tài liệu Profile Visualizations](https://docs.datadoghq.com/profiler/profile_visualizations/).

Với sampling, số liệu là bằng chứng thống kê theo cơ chế thu, không phải bản ghi đầy đủ mọi lần gọi hàm. Một hàm ngắn không thấy trong profile có thể do ít mẫu; một stack rộng cần được đọc cùng tổng lượng và workload.

## 4. Phân biệt allocation count với allocated bytes

Hai câu hỏi không tương đương:

- Code tạo bao nhiêu đối tượng?
- Code tạo tổng cộng bao nhiêu bytes trên heap?

Ví dụ một đường gọi tạo rất nhiều đối tượng nhỏ, đường khác tạo ít mảng lớn. Chọn profile theo câu hỏi:

| Quan sát | Khả năng cần kiểm tra |
| --- | --- |
| Allocation count cao, bytes không quá lớn | Boxing, wrapper, iterator hoặc cấu trúc nhỏ được tạo lặp |
| Bytes cao, count vừa phải | Mảng/buffer/chuỗi lớn hoặc sao chép payload |
| Cả count và bytes cao | Workload tăng, vòng lặp hoặc pipeline tạo nhiều đối tượng |
| Allocation thấp nhưng memory process cao | Đối tượng giữ lâu hoặc nguồn bộ nhớ khác phạm vi profile |

Allocation profiles bao gồm cả những đối tượng có thể đã được thu hồi sau đó. Tổng bytes allocated trong một phút có thể lớn hơn heap max nhiều lần vì heap được sử dụng lại qua các lần GC.

Ví dụ:

```text
Heap max của JVM:       2 GiB
Allocated trong phút: 12 GiB theo nguồn profile
```

Hai con số không mâu thuẫn. Không kết luận JVM đã đồng thời giữ 12 GiB đối tượng chỉ từ allocation trong một cửa sổ.

## 5. Đi từ lớp đối tượng tới đường gọi nghiệp vụ

Khi thấy byte arrays, strings hoặc một lớp collection nổi bật, hỏi ai đã yêu cầu tạo chúng. Một lớp thư viện xuất hiện nhiều có thể là nơi thực hiện allocation, còn quyết định tạo dữ liệu nằm ở caller của ứng dụng.

Quy trình:

1. Chọn đúng allocated memory hoặc allocation count.
2. Lọc service/version/process và cửa sổ liên quan.
3. Tìm stack đóng góp lớn theo giá trị tuyệt đối.
4. Đi ngược stack tới lớp ứng dụng.
5. Kiểm tra vì sao đường gọi chạy nhiều và tạo dữ liệu lớn.
6. Đối chiếu với endpoint hoặc tác vụ trong APM khi có liên kết phù hợp.

Stack minh họa:

```text
OrderEndpoint.handle
└─ OrderRenderer.render
   └─ PayloadFormatter.formatLine
      ├─ Tạo chuỗi trung gian
      └─ Sao chép bộ đệm
```

Câu hỏi cần mở code để xác nhận là: formatter có bị gọi lặp không, có tạo lại cấu hình không, có chuyển qua nhiều biểu diễn trung gian không và kích thước đầu vào ra sao. Profile không tự chứng minh một lệnh cấp phát cụ thể là dư thừa.

Không sửa trực tiếp thư viện chỉ vì frame ở đó rộng. Một thay đổi ở caller như tránh dựng dữ liệu không dùng hoặc giảm số lần chuyển đổi có thể giải quyết đúng nguyên nhân hơn.

## 6. Chuẩn hóa allocation theo workload

Tổng allocation tăng có thể chỉ vì request tăng. Khi có nguồn request count cùng phạm vi:

```text
Allocated bytes/request = allocated bytes trong cửa sổ
                          / request count tương ứng

Objects/request = số đối tượng được ước lượng theo nguồn thu
                  / request count tương ứng
```

Kiểm tra nguồn profile có cung cấp giá trị đã được scale/weight hay chỉ sample count trước khi suy ra số đối tượng. Không tự nhân mỗi sample bằng một hằng số chưa được xác nhận.

Ví dụ các tổng trong hai cửa sổ 60 giây có cùng loại workload:

| Chỉ số | Trước | Sau |
| --- | --- | --- |
| Request | 6.000 | 6.000 |
| Allocated memory theo profile | 12 GiB | 6 GiB |
| Allocation/request | 2,048 MiB | 1,024 MiB |

Mức giảm allocation/request là 50%. Nếu cửa sổ sau chỉ có 3.000 request thì 6 GiB vẫn tương đương 2,048 MiB/request, chưa cho thấy cải thiện trên một request.

Cũng cần giữ cơ cấu endpoint và kích thước dữ liệu tương đương. Với service vừa có request ngắn vừa có batch lớn, chỉ chia tổng theo mọi request có thể tạo ra tỷ lệ khó diễn giải. Tách nhóm workload hoặc dùng đơn vị công việc phù hợp hơn.

## 7. Allocation cao không tự là memory leak

Tách hai hướng:

| Hiện tượng | Câu hỏi điều tra |
| --- | --- |
| Nhiều đối tượng tạm thời | Có thể giảm công việc tạo/sao chép để giảm CPU hoặc GC không? |
| Đối tượng sống lâu tăng ngoài ý định | Cái gì đang giữ tham chiếu và vì sao không được giải phóng? |

Live heap profiling, khi được hỗ trợ, theo dõi đối tượng được chọn mẫu còn sống qua GC và giúp tìm dấu hiệu giữ bộ nhớ. Nó không tương đương một heap dump đầy đủ của mọi đối tượng. [Tài liệu Java profiler về allocation và live heap](https://docs.datadoghq.com/profiler/profiler_troubleshooting/java/).

Để đặt giả thuyết leak, đối chiếu:

- Mức heap sau những đợt thu gom phù hợp có tiếp tục tăng không.
- Traffic, cache warmup, queue backlog và dữ liệu nghiệp vụ có tăng hợp lệ không.
- Một nhóm lớp/stack có số lượng hoặc lượng bộ nhớ sống tăng lặp qua nhiều cửa sổ không.
- Restart có chỉ làm mất triệu chứng tạm thời không.

Allocation stack cho biết đường tạo đối tượng, chưa chắc là nơi đang giữ tham chiếu. Một cache, listener registry hoặc task queue có thể giữ đối tượng được tạo ở chỗ khác. Khi cần xác nhận, dùng khả năng phân tích retained objects/đường tham chiếu hoặc heap diagnostics theo công cụ và quyền của môi trường.

Không tạo heap dump theo lịch trên mọi instance chỉ vì allocation tăng. Chọn thời điểm và phạm vi theo giả thuyết, vì dump có thể tốn tài nguyên và chứa dữ liệu ứng dụng.

## 8. Phân biệt CPU-bound với chờ tài nguyên

CPU profile trả lời nơi dùng CPU được quan sát, còn wall time/timeline và các sự kiện chờ hỗ trợ câu hỏi về latency. Một phương thức dùng ít CPU nhưng có thời gian chờ dài vẫn có thể là nút nghẽn request.

Ví dụ:

```text
Request duration: 800 ms
CPU quy về công việc request: nhỏ
Nhiều stack tại bước xin connection hoặc chờ tài nguyên
```

Đây là hướng điều tra chờ, không phải bằng chứng cần tối ưu phép tính. Đối chiếu pool/queue, thread state và dependency.

Ngược lại, nếu CPU cao, các stack tính toán chiếm phần lớn profile và throughput bão hòa, hãy kiểm tra thuật toán, công việc lặp và giới hạn CPU trước khi tăng thread pool.

Tổng CPU time của nhiều thread có thể lớn hơn elapsed time của cửa sổ. Ví dụ hai thread đều chạy CPU trong 30 giây có tổng 60 CPU-seconds trong 30 giây elapsed. Không dùng tổng đó làm latency của một request.

## 9. Contention là tranh chấp, không đồng nghĩa mọi dạng chờ

Một số dạng chờ thường gặp:

| Dạng | Ví dụ | Bằng chứng nên lấy |
| --- | --- | --- |
| Monitor/lock contention | Nhiều worker tranh một khóa dùng chung | Stack chờ, lock owner, vùng giữ khóa |
| Pool saturation | Hết connection hoặc worker | Active/limit, pending, acquire time, timeout |
| Dependency I/O | Chờ database hoặc HTTP ngoài | Trace dependency, network và server-side evidence |
| Queue/backpressure | Tác vụ chờ đến lượt | Queue length, queue time, throughput |
| Chờ bình thường | Worker đợi công việc mới | Pool idle, workload và trạng thái thread |

Trong Java, một thread `WAITING` không tự là lỗi. `BLOCKED` có nghĩa cụ thể về chờ monitor; không nên dùng nó làm nhãn cho mọi I/O wait. Đọc stack và vai trò của thread.

Ở profiler Java, dùng wall time/timeline và các sự kiện hoặc insights được môi trường hỗ trợ để khoanh vùng contention. Không yêu cầu phải có một menu mang tên “Mutex” chỉ vì ví dụ của runtime khác dùng tên đó.

Một dấu hiệu đáng chú ý là nhiều request cùng dừng ở một điểm trong khi chủ sở hữu tài nguyên tiếp tục làm việc lâu. Muốn sửa đúng, cần tìm cả nơi chờ lẫn nơi giữ tài nguyên.

## 10. Điều tra người chờ và người giữ lock

Stack của thread chờ có thể chỉ tới dòng vào `synchronized` hoặc một thao tác khóa. Nhưng nguyên nhân làm chờ lâu thường nằm bên trong critical section hoặc ở thread đang giữ khóa.

Lần theo:

1. Những thread nào đang chờ cùng tài nguyên?
2. Ai đang giữ lock hoặc tài nguyên đó tại thời điểm quan sát?
3. Bên trong vùng giữ khóa đang tính toán, gọi I/O, log hay chờ tài nguyên khác?
4. Vùng khóa có bảo vệ nhiều công việc hơn mức cần thiết không?
5. Có chu trình chờ hoặc thứ tự lấy khóa không nhất quán không?

Ví dụ code minh họa cần điều tra:

```java
synchronized (sharedLock) {
    refreshFromRemoteService();
    updateSharedState();
}
```

Nếu remote call chậm, lock có thể bị giữ lâu và các request khác phải chờ. Tuy nhiên, không được đơn giản kéo `refreshFromRemoteService()` ra ngoài rồi coi là đã sửa: thứ tự cập nhật, dữ liệu stale, gọi lặp và tính nguyên tử có thể thay đổi. Cần thiết kế lại theo hợp đồng đồng bộ của ứng dụng và kiểm thử concurrency phù hợp.

Thread dump hoặc công cụ quản lý thread có thể bổ sung lock owner và quan hệ chờ. Trong Java, deadlock là chu trình chờ tài nguyên, không chỉ là nhiều thread bị chặn. Chẳng hạn `ThreadMXBean` có khả năng phát hiện các chu trình nhất định của platform threads, với giới hạn rõ theo API. [Tài liệu ThreadMXBean](https://docs.oracle.com/en/java/javase/21/docs/api/java.management/java/lang/management/ThreadMXBean.html).

## 11. Đọc thời gian chờ theo đúng đơn vị

Một tổng thời gian chờ qua nhiều thread không bằng độ trễ của một request.

Ví dụ 8 thread đều chờ một lock trong 5 giây:

```text
Elapsed của khoảng quan sát:       5 giây
Tổng thread-wait time lý tưởng:   40 thread-seconds
```

Nếu nguồn dữ liệu cộng thời gian theo thread, tổng có thể vượt độ dài cửa sổ. Điều này không có nghĩa một request đã chờ 40 giây.

Khi xem profile chờ, xác nhận:

| Điều cần biết | Vì sao |
| --- | --- |
| Đơn vị là event count, duration hay sample weight | Không thể dùng thay cho nhau |
| Tổng hợp theo thread hay request | Tránh nhầm concurrency với latency |
| Có ngưỡng thu sự kiện không | Những lần chờ ngắn có thể không được ghi |
| Sự kiện được ghi ở lúc bắt đầu hay kết thúc | Một đoạn chờ còn kéo dài có thể chưa được biểu diễn như mong đợi |
| Profile scope là process, endpoint hay span | Công việc nền không tự thuộc request đang điều tra |

Không lấy một quy tắc về lúc ghi event của Go rồi áp cho Java. Đọc định nghĩa nguồn thu, đặc biệt khi ứng dụng đang treo và cần chứng minh deadlock bằng công cụ chuyên biệt.

## 12. Dùng Automated Analysis như đầu mối

Datadog Automated Analysis có thể chỉ ra các mẫu như high lock contention, GC overhead, allocation stall hoặc vấn đề thread theo runtime và nguồn dữ liệu được hỗ trợ. Đây là tập heuristic có ngữ cảnh, không thay bằng chứng xác nhận nguyên nhân. [Tài liệu Automated Analysis](https://docs.datadoghq.com/profiler/automated_analysis/).

Với mỗi insight, ghi:

```text
Insight quan sát được
Phạm vi service/process/time
Stack hoặc timeline liên quan
Tác động ứng dụng cùng thời gian
Giả thuyết có thể giải thích
Dữ liệu cần thêm để xác nhận
```

Không có insight không chứng minh hệ thống khỏe. Quy tắc có thể không áp dụng, thiếu dữ liệu, chưa vượt ngưỡng hoặc vấn đề nằm ngoài mẫu mà công cụ nhận diện.

Với ứng dụng dùng virtual threads, kiểm tra công cụ và phiên bản runtime. Các bộ đếm/platform-thread diagnostics không tự mô tả mọi virtual thread. Không suy “ít platform threads nên không contention” khi ứng dụng vẫn có thể chờ lock, connection hoặc downstream.

## 13. Tìm phương thức đáng sửa bằng tác động và khả năng thay đổi

Không phải hotspot lớn nhất luôn đem lại lợi ích lớn nhất sau sửa. Xếp ưu tiên bằng nhiều câu hỏi:

| Tiêu chí | Câu hỏi |
| --- | --- |
| Đóng góp tuyệt đối | Tốn bao nhiêu CPU/bytes/wait trong phạm vi đo? |
| Tác động người dùng | Nó nằm trên endpoint quan trọng hay công việc nền ít khẩn cấp? |
| Công việc có cần thiết không | Có tạo hoặc xử lý dữ liệu không được dùng không? |
| Khả năng sửa | Nhóm sở hữu caller, cấu hình hay thư viện liên quan không? |
| Rủi ro correctness | Sửa có đổi tiền tệ, thứ tự, cache hay đồng bộ không? |
| Hiệu quả kỳ vọng | Giảm công việc thật hay chỉ chuyển chi phí sang nơi khác? |

Một phương thức cha có 60% inclusive nhưng self thấp có thể cần đi sâu hơn. Một phương thức self 8% với công việc lặp rõ ràng, ảnh hưởng mọi request và dễ giữ correctness có thể là ứng viên tốt hơn.

Các hướng cần xem xét theo bằng chứng:

- Tránh tạo kết quả trung gian không cần dùng.
- Tránh dựng lại cấu hình/bộ phân tích không thay đổi ở đường nóng khi có cách dùng chung an toàn.
- Chọn thuật toán hoặc cấu trúc dữ liệu phù hợp với kích thước đầu vào.
- Giảm phạm vi dữ liệu cần map/serialize.
- Thiết kế lại vùng đồng bộ để giảm giữ tài nguyên nhưng vẫn giữ tính đúng.

Không tự dùng object pooling hoặc `ThreadLocal` cho mọi allocation. Những cách đó có thể tăng thời gian sống đối tượng, giữ bộ nhớ lâu hơn và tạo vấn đề đồng bộ/lifecycle mới. Mục tiêu là giảm công việc ngoài ý định, không chỉ làm một chỉ số allocation trông thấp.

## 14. Một ca minh họa kết hợp allocation và contention

Giả sử sau release, `GET /orders` tăng latency, CPU và GC. Nhóm có các bằng chứng:

| Bằng chứng | Suy luận ban đầu |
| --- | --- |
| Allocated memory tăng trên mỗi request | Có công việc tạo dữ liệu thêm hoặc dữ liệu lớn hơn |
| Stack tập trung ở `OrderRenderer` và `PayloadFormatter` | Cần xem đường tạo response |
| Nhiều worker chờ vùng dùng formatter chung | Có khả năng contention của tài nguyên dùng chung |
| Thread giữ lock làm format và sao chép payload | Vùng giữ khóa chứa công việc đáng kể |
| Heap sau các lần thu gom phù hợp tương đối ổn định | Chưa có bằng chứng rõ về leak dài hạn trong cửa sổ này |

Mở code, giả sử nhóm xác nhận formatter vừa tạo nhiều biểu diễn trung gian vừa đồng bộ cả thao tác tạo payload. Đây là kết quả xác nhận từ code và dữ liệu; chỉ profile rộng ở formatter chưa đủ cho kết luận đó.

Nhóm thiết kế lại để bỏ một bước sao chép không cần thiết và giảm vùng chia sẻ theo hợp đồng concurrency đã kiểm thử. Sau đó so sánh cùng 6.000 request trong mỗi cửa sổ 60 giây:

| Chỉ số minh họa | Trước | Sau |
| --- | --- | --- |
| CPU time của phạm vi đo | 120 CPU-seconds | 90 CPU-seconds |
| CPU/request | 20 ms | 15 ms |
| Allocated memory | 12 GiB | 6 GiB |
| Tổng thời gian chờ theo nguồn quan sát | 18 thread-seconds | 6 thread-seconds |
| HTTP p95 từ nguồn traffic phù hợp | 450 ms | 320 ms |

Có thể báo CPU/request giảm 25%, allocation/request giảm 50% trong ca thử. p95 giảm được xác nhận bằng phân bố request, không tính bằng cách trừ tổng CPU hoặc tổng thread-wait time.

Vẫn phải kiểm tra kết quả response, thứ tự dữ liệu, các lỗi cạnh tranh và memory sống lâu. Một cách tái sử dụng buffer sai có thể làm nhanh hơn nhưng trả nhầm dữ liệu giữa request; performance không thay cho correctness.

## 15. So sánh profile trước và sau đúng cách

Datadog hỗ trợ so sánh profile hoặc tập profile theo thời gian và tag, chẳng hạn version hoặc nhóm canary. Chọn cùng loại phép đo và workload tương đương để diễn giải thay đổi. [Tài liệu Compare Profiles](https://docs.datadoghq.com/profiler/compare_profiles/).

Trước khi kết luận, đối chiếu:

- Thời lượng và mức đầy đủ của cửa sổ thu.
- Request rate, endpoint mix và kích thước dữ liệu.
- Số process, CPU/memory limit và hiện tượng throttling.
- JDK, GC, SDK/profiler engine và cấu hình sampling/events.
- Warmup, JIT, cache state và hoạt động batch.

Giữ cả tỷ trọng lẫn lượng tuyệt đối. Ví dụ phương thức A giảm từ 40% xuống 30% không chắc dùng ít CPU hơn nếu tổng CPU tăng gấp đôi. Ngược lại, tỷ trọng A tăng có thể vì phần khác đã được tối ưu mạnh hơn trong khi CPU của A vẫn giảm.

Nếu framework/library đổi tên stack giữa hai version, một frame biến mất chưa chắc công việc biến mất. Kiểm tra call path tương đương và tổng tài nguyên của thao tác nghiệp vụ.

Màu so sánh chỉ thể hiện chênh lệch theo phép đo và tập profile đang chọn. Nó không tự nói thay đổi là tốt hay xấu đối với người dùng.

## 16. Kiểm chứng bằng traces, metrics và ca chức năng

Sau tối ưu, kiểm tra đồng thời:

| Nhóm | Điều cần đạt |
| --- | --- |
| Correctness | Dữ liệu, thứ tự, tính nguyên tử và xử lý lỗi vẫn đúng |
| Request | Latency, timeout, error và throughput cải thiện hoặc không thoái lui ngoài ý định |
| Tài nguyên | CPU/request, allocation/request hoặc mức chờ thay đổi đúng giả thuyết |
| Memory dài hạn | Không đổi allocation thấp thành giữ đối tượng lâu không kiểm soát |
| Downstream | Không tăng đột biến query/connection hoặc tải dịch vụ khác |
| Observability | Profile/traces còn nhận diện đúng version và phạm vi |

Với thay đổi concurrency, có ca nhiều request chạy đồng thời và ca thất bại/hủy/timeout, không chỉ kiểm thử một thread. Với thay đổi định dạng, kiểm tra dữ liệu biên, charset, timezone hoặc độ chính xác theo hợp đồng thực tế.

Chỉ mở rộng sau khi dữ liệu đủ đại diện cho mục tiêu. Giữ cách khôi phục và tiếp tục quan sát các chu kỳ tải quan trọng. Một benchmark ngắn không đại diện cho cache tăng qua nhiều giờ hoặc một batch cuối ngày.

## 17. Những kết luận dễ sai

| Kết luận vội | Cách kiểm tra lại |
| --- | --- |
| Allocated bytes lớn hơn heap max nên đo sai | Allocation trong cửa sổ gồm cả đối tượng đã thu hồi |
| Allocation cao là memory leak | Xem live/retained memory và đường giữ tham chiếu |
| `byte[]` là lớp cần sửa | Đi ngược stack tới caller tạo payload/buffer |
| Frame inclusive lớn là phương thức tự dùng nhiều CPU | Đọc self và callee |
| CPU thấp nên ứng dụng không có vấn đề | Xem waits, queue và dependency |
| Nhiều WAITING là deadlock | Xem vai trò thread, owner và chu trình chờ |
| Tổng wait 40 giây nghĩa mỗi request chậm 40 giây | Phân biệt tổng theo thread và elapsed/request latency |
| Không có contention event nên không chờ | Kiểm tra support, threshold và cơ chế thu |
| Đổi màu từ đỏ sang xanh là tối ưu thành công | Đối chiếu workload, đơn vị và tác động người dùng |
| Tăng pool hoặc bỏ synchronized sẽ giải quyết mọi contention | Giữ hợp đồng correctness và khả năng tài nguyên |
| Giảm allocation chắc chắn giảm RSS ngay | Lifetime, GC và memory ngoài heap còn ảnh hưởng |
| Không còn hotspot là không còn chi phí | Công việc có thể chuyển sang stack hoặc tài nguyên khác |

## 18. Bài thực hành

Dùng một service thử nghiệm đã có profiling phù hợp, APM và runtime metrics. Chọn một luồng có thể tạo tải có kiểm soát, không chứa dữ liệu nhạy cảm.

Thực hiện:

1. Ghi triệu chứng, phạm vi service/version/process và profile types hỗ trợ.
2. Chọn baseline và cửa sổ có vấn đề với workload có thể so sánh.
3. Đọc CPU, allocation count và allocated memory theo nguồn hiện có.
4. Đi từ frame thư viện tới một caller nghiệp vụ có thể giải thích.
5. Phân biệt đối tượng tạm thời với dấu hiệu giữ bộ nhớ dài hạn.
6. Với nhánh contention, xác định người chờ, tài nguyên và owner hoặc dữ liệu còn thiếu.
7. Đặt một giả thuyết có thể kiểm chứng, chọn một thay đổi có phạm vi nhỏ.
8. Kiểm tra correctness và concurrency tương ứng với thay đổi.
9. So sánh trước/sau bằng lượng tuyệt đối, chỉ số trên mỗi đơn vị công việc và tác động request.
10. Viết kết luận phân biệt quan sát, giả thuyết, phần đã xác nhận và giới hạn còn lại.

Bài thực hành đạt mục tiêu khi có thể dùng profile để giải thích một đường tiêu thụ tài nguyên cụ thể, xác định vì sao nó ảnh hưởng hệ thống và chứng minh thay đổi đã giảm công việc hoặc thời gian chờ mà vẫn giữ đúng hành vi ứng dụng.