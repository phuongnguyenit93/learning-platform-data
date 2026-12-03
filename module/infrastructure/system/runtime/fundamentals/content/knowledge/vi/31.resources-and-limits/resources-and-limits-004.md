# Giới hạn từ tiến trình, người dùng, container hoặc môi trường máy chủ

Một chương trình không sử dụng tài nguyên vô hạn. Mỗi lần mở tệp, tạo thread, cấp phát bộ nhớ, gửi dữ liệu qua mạng hoặc thực hiện công việc CPU đều tiêu thụ một phần tài nguyên có giới hạn. Hệ điều hành và nền tảng triển khai có thể áp dụng giới hạn ở nhiều phạm vi: một tiến trình, một người dùng, một nhóm tiến trình, container, service hoặc toàn bộ máy chủ.

Các giới hạn này giúp chia sẻ tài nguyên công bằng, ngăn một workload làm cạn hệ thống và giữ khả năng dự đoán khi tải tăng. Nhưng chúng cũng tạo ra những failure mode khác nhau: tiến trình có thể không mở thêm được tệp, container bị throttling CPU, allocation thất bại, process bị hệ thống kết thúc hoặc I/O bị chậm do quota. Muốn chẩn đoán đúng, cần biết giới hạn được áp dụng ở tầng nào, đo lường theo đơn vị nào và hệ thống phản ứng ra sao khi chạm ngưỡng.

Bài học thuộc chương **Tài nguyên và giới hạn** của **RUNTIME_FUNDAMENTALS**. Runtime ở đây là runtime của chương trình và phần mềm nói chung, không gắn riêng với một ngôn ngữ lập trình. Các nguyên tắc áp dụng cho process, user account, container, virtual machine, service và host; cơ chế cụ thể phụ thuộc hệ điều hành và nền tảng triển khai.

## 1. Tài nguyên và giới hạn là gì?

Tài nguyên là năng lực hoặc đối tượng hữu hạn mà chương trình cần để hoạt động:

- CPU time và khả năng chạy trên các core.
- RAM, virtual memory, heap và native memory.
- Số process, thread và task.
- File descriptor, socket và handle.
- Dung lượng lưu trữ, inode và I/O bandwidth.
- Network bandwidth, connection và packet rate.
- Shared memory, pinned memory và thiết bị.
- Kernel object, queue, semaphore và các tài nguyên hệ điều hành khác.

**Resource limit** là ngưỡng hoặc chính sách hạn chế lượng tài nguyên mà một phạm vi được phép sử dụng. Giới hạn có thể là số tuyệt đối, tỷ lệ tương đối, quota theo thời gian hoặc mức tiêu thụ đồng thời.

Ví dụ:

- Một process chỉ được mở tối đa một số file descriptor.
- Một user có giới hạn tổng số process.
- Một container được cấp một lượng RAM tối đa.
- Một service chỉ được dùng một phần CPU theo quota.
- Một host dành trước một lượng tài nguyên cho hệ thống và workload quan trọng.

Giới hạn có thể được áp dụng khi cấp phát, khi sử dụng, khi lập lịch hoặc khi hệ thống chịu áp lực. Không phải giới hạn nào cũng làm thao tác thất bại ngay khi chạm ngưỡng.

## 2. Phân biệt accounting, limit và enforcement

Ba khái niệm thường đi cùng nhau nhưng có ý nghĩa khác nhau:

| Khái niệm | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Accounting | Đang sử dụng bao nhiêu? | Process đang giữ 120 MB RAM |
| Limit/quota | Được phép sử dụng tối đa bao nhiêu? | Container có memory limit 512 MB |
| Enforcement | Hệ thống làm gì khi chạm ngưỡng? | Từ chối allocation, throttle hoặc terminate |

Một nền tảng có thể thu thập accounting nhưng không đặt limit. Ngược lại, limit có thể được cưỡng chế ở kernel dù ứng dụng không có API để đọc đầy đủ số liệu.

### 2.1. Accounting không nhất thiết là số đo tức thời tuyệt đối

Một số metric được cập nhật gần thời gian thực, một số được tổng hợp theo khoảng thời gian, một số chỉ phản ánh phần tài nguyên thuộc phạm vi accounting cụ thể. Ví dụ memory usage có thể tính cache hoặc shared page theo quy tắc khác nhau giữa process, container và host.

Khi so sánh số liệu, phải biết metric đang đo RSS, virtual size, working set, heap, page cache hay tổng memory charge.

## 3. Các phạm vi áp dụng giới hạn

Giới hạn thường được tổ chức theo nhiều tầng:

| Phạm vi | Đối tượng bị giới hạn | Ví dụ |
| --- | --- | --- |
| Operation | Một lần gọi hoặc một request | Timeout, maximum payload size |
| Process | Một tiến trình | File descriptor, address space, CPU affinity |
| User/account | Các process thuộc một danh tính | Tổng process, open files hoặc quota lưu trữ |
| Process group/job | Một nhóm process | Job object, process group hoặc resource group |
| Container/service | Một workload được gom nhóm | CPU quota, memory limit, PID limit |
| Virtual machine | Guest workload | vCPU, RAM, virtual disk và I/O policy |
| Host | Toàn bộ máy | RAM vật lý, CPU, disk và network capacity |
| Cluster | Nhiều host hoặc tenant | Quota tổng, capacity pool và scheduling policy |

Một process trong container vẫn có thể bị giới hạn bởi process-level limit, user-level limit, container quota và host capacity cùng lúc. Giới hạn hiệu lực thường là ràng buộc chặt nhất trong các tầng áp dụng cho tài nguyên đó.

### 3.1. Các giới hạn có thể chồng lấn

Ví dụ một service chạy trong container:

- User của process có giới hạn số file mở.
- Process có giới hạn riêng về file descriptor.
- Container có memory limit.
- Host có memory pressure và CPU contention.
- Cluster có quota tổng cho tenant.

Nâng giới hạn container không giúp process mở thêm file nếu process-level limit vẫn thấp. Tăng process limit cũng không giúp nếu user-level quota đã hết.

## 4. Giới hạn theo tiến trình

Process limit giới hạn tài nguyên mà một tiến trình có thể tiêu thụ. Những loại thường gặp:

- Số file descriptor hoặc handle.
- Kích thước address space hoặc memory commit.
- Số process con hoặc thread theo chính sách hệ thống.
- CPU time hoặc thời gian chạy.
- Kích thước file mà process có thể tạo.
- Core dump size.
- Locked/pinned memory.
- Một số loại kernel resource khác.

### 4.1. File descriptor và handle

Mỗi socket, file hoặc pipe được mở có thể tiêu thụ một descriptor/handle. Nếu process không đóng tài nguyên sau khi dùng, số lượng tăng dần và cuối cùng thao tác open/accept/socket có thể thất bại.

Triệu chứng thường gặp:

- Không mở được file mới.
- Server không accept được connection mới.
- Log không ghi được vì không còn descriptor.
- Tạo pipe hoặc socketpair thất bại.

Đây có thể là giới hạn process, giới hạn user hoặc giới hạn kernel; cần kiểm tra đúng tầng.

### 4.2. Address space và memory limit của process

Một process có thể bị giới hạn vùng địa chỉ ảo, commit hoặc memory usage theo nền tảng. Allocation thất bại có thể xảy ra trước khi RAM vật lý thực sự cạn.

Virtual address space, committed memory và resident memory là các khái niệm khác nhau. Một process có virtual size lớn không có nghĩa toàn bộ vùng đó đang chiếm RAM vật lý.

### 4.3. CPU time và affinity

Một số giới hạn theo process có thể kiểm soát CPU time hoặc CPU affinity. Affinity ràng buộc process/thread chạy trên tập CPU nhất định; nó không giống quota. Process có thể được phép chạy trên một core nhưng vẫn bị giới hạn thời gian CPU bởi chính sách khác.

## 5. Giới hạn theo người dùng hoặc account

User-level limit áp dụng cho các process hoặc tài nguyên thuộc cùng một user/account. Nó hữu ích để ngăn một tài khoản tạo quá nhiều process, mở quá nhiều file hoặc tiêu thụ quá nhiều tài nguyên dùng chung.

Các ví dụ có thể gồm:

- Tổng số process/task.
- Tổng số file descriptor hoặc open file.
- Kích thước file.
- Tổng memory hoặc locked memory.
- CPU time.
- Storage quota theo user hoặc project.

### 5.1. Vì sao một process còn quota nhưng thao tác vẫn thất bại?

Giả sử mỗi process được phép mở 1.000 file, nhưng user có quota tổng 2.000 file. Nếu ba process của cùng user đã mở tổng cộng 2.000 file, process thứ ba có thể không mở thêm được dù riêng nó mới mở 500.

Giới hạn tổng theo user và giới hạn riêng theo process bảo vệ hai phạm vi khác nhau.

### 5.2. User quota không phải lúc nào cũng là một con số duy nhất

Hệ thống có thể tách quota theo tài nguyên, project, group, filesystem hoặc policy. Một user có thể còn dung lượng disk nhưng hết inode; còn số process nhưng hết file descriptor; còn RAM theo quota nhưng không tạo được thread vì giới hạn PID/task.

## 6. Giới hạn trong container

Container thường dùng cơ chế của kernel để gom process và áp dụng accounting/limit cho một nhóm workload. Container không nhất thiết có kernel riêng; process bên trong thường dùng kernel của host.

Các giới hạn thường được cấu hình:

- CPU quota hoặc CPU weight.
- Memory limit và swap policy.
- PID/task limit.
- I/O bandwidth hoặc IOPS.
- CPU/memory set hoặc NUMA placement.
- Network policy hoặc giới hạn ở tầng runtime/orchestrator.
- Giới hạn số handle hoặc resource khác tùy nền tảng.

### 6.1. CPU quota và CPU weight

CPU quota thường giới hạn lượng thời gian CPU được dùng trong một chu kỳ. Khi quota hết, workload có thể bị throttling cho tới chu kỳ tiếp theo.

CPU weight/share thường quyết định tỷ lệ tương đối khi nhiều workload tranh chấp CPU. Nó không nhất thiết là mức CPU tuyệt đối được bảo đảm trong mọi tình huống.

Ví dụ:

- Workload A có quota tương đương một core: không thể tiêu thụ nhiều hơn mức quota trong khoảng tính.
- Workload B có weight cao hơn C: khi cùng tranh chấp CPU, B có thể được chia tỷ lệ lớn hơn.

### 6.2. Memory limit

Memory limit giới hạn lượng memory được tính charge vào container theo semantics nền tảng. Khi chạm ngưỡng, hệ thống có thể:

- Từ chối một số allocation.
- Kích hoạt reclaim.
- Thu hồi cache.
- Gây memory pressure và tăng latency.
- Kết thúc process theo cơ chế OOM.

Hành vi cụ thể phụ thuộc kernel, cgroup version, swap policy và cấu hình container.

### 6.3. PID limit

PID limit giới hạn số task/process mà nhóm container có thể tạo. Trên một số hệ thống, thread cũng được tính vào task count. Khi chạm ngưỡng, tạo process hoặc thread mới có thể thất bại dù CPU và RAM vẫn còn.

### 6.4. I/O limit

Storage I/O có thể bị giới hạn theo throughput hoặc số operation mỗi giây. Workload có thể vẫn chạy CPU bình thường nhưng latency tăng khi đọc/ghi disk.

## 7. Giới hạn ở môi trường máy chủ và host

Host có tài nguyên vật lý hữu hạn và phải phục vụ kernel, daemon, container, VM và workload khác.

Các giới hạn hoặc chính sách host-level có thể gồm:

- CPU capacity và scheduler policy.
- RAM vật lý và memory reclaim.
- Tổng số process/thread.
- Kernel table và file handle.
- Disk capacity, inode và I/O bandwidth.
- Network interface bandwidth/queue.
- Device resource.
- Reservation dành cho system service.

### 7.1. Host pressure có thể ảnh hưởng workload chưa chạm quota

Một container có thể còn xa memory limit nhưng host đang thiếu RAM. Kernel có thể reclaim page cache, swap hoặc gây áp lực lên mọi workload. Tương tự, container chưa chạm CPU quota vẫn có thể chờ lâu vì host CPU contention.

Quota là giới hạn tối đa được phép dùng; nó không bảo đảm tài nguyên đó luôn sẵn sàng.

### 7.2. Host reserve

Nền tảng thường cần giữ một phần capacity cho kernel, system daemon, agent giám sát, logging và tác vụ quản trị. Nếu phân bổ hết CPU/RAM cho workload, host có thể không còn đủ tài nguyên để vận hành hoặc phục hồi.

Capacity planning cần tính cả overhead nền tảng, không chỉ tổng limit của ứng dụng.

## 8. Hard limit, soft limit và quota

Tên gọi và semantics khác nhau theo hệ điều hành, nhưng có thể phân biệt khái niệm:

- **Hard limit:** ngưỡng tối đa không thể vượt theo policy hiện tại hoặc chỉ có thể tăng bởi quyền quản trị.
- **Soft limit:** ngưỡng vận hành hoặc cảnh báo; có thể có thời gian grace hoặc quy tắc nâng giới hạn.
- **Quota:** lượng tài nguyên được phân bổ cho một phạm vi trong một khoảng hoặc theo tổng mức sử dụng.
- **Reservation:** capacity được giữ trước theo hợp đồng.
- **Weight/share:** tỷ lệ tương đối khi có tranh chấp.

Không phải hệ thống nào cũng dùng cả soft và hard limit. Một số quota là giới hạn cứng; một số chỉ là target hoặc weight.

### 8.1. Soft limit không đồng nghĩa luôn được vượt

Một soft limit có thể chỉ tạo cảnh báo, có thể cho vượt trong grace period hoặc có thể được cưỡng chế theo cách riêng. Phải đọc semantics của nền tảng.

### 8.2. Quota theo thời gian

CPU quota thường được tính trong chu kỳ. Một workload có thể dùng nhanh hết phần CPU được cấp ở đầu chu kỳ rồi bị throttling trong phần còn lại. Average usage có thể trông thấp nhưng latency của request vẫn tăng do throttling theo chu kỳ.

## 9. Giới hạn theo tài nguyên: CPU

CPU có thể bị giới hạn theo nhiều cách:

- Số CPU/core hoặc vCPU được nhìn thấy.
- CPU affinity hoặc cpuset.
- CPU quota theo thời gian.
- Weight/share giữa workload.
- Priority của thread/process.
- Scheduler class hoặc policy.

Các cơ chế này không thay thế nhau. Affinity chọn nơi có thể chạy; quota giới hạn lượng CPU; weight quyết định phân chia tương đối; priority ảnh hưởng thứ tự hoặc mức ưu tiên theo scheduler.

### 9.1. CPU throttling và latency

Khi workload chạm quota, nó có thể bị tạm ngừng chạy dù vẫn còn task runnable. Điều này gây:

- Queue tăng.
- Event loop lag.
- Timer callback chạy trễ.
- Request vượt deadline.
- Throughput giảm theo burst pattern.

Tăng quota có thể cải thiện latency nếu throttling là bottleneck, nhưng cũng có thể làm workload cạnh tranh mạnh hơn với các service khác.

## 10. Giới hạn theo tài nguyên: memory

Memory limit có thể áp dụng cho process, container, VM hoặc host. Cần phân biệt:

- Virtual address space.
- Committed memory.
- Resident set/working set.
- Heap do runtime quản lý.
- Native allocation.
- Page cache và shared memory.
- Pinned/locked memory.

### 10.1. Vì sao các số memory khác nhau?

Heap usage chỉ phản ánh vùng do allocator/runtime theo dõi. Process RSS còn có thể bao gồm stack, native library, memory mapping và shared pages theo cách accounting của OS. Container memory charge có thể tính thêm page cache. Host usage lại gồm kernel và nhiều workload.

Không nên cộng các metric ở các tầng khác nhau nếu chúng có thể đếm trùng shared page.

### 10.2. OOM và memory reclaim

Khi memory pressure tăng, hệ thống có thể thu hồi cache, swap, từ chối allocation hoặc chọn process để kết thúc. OOM killer hoặc cơ chế tương đương có thể chọn process theo policy; process bị kết thúc không nhất thiết là process đã tạo ra toàn bộ áp lực.

Ứng dụng cần xử lý allocation failure và shutdown bất thường; supervisor cần nhận diện restart loop thay vì khởi động lại vô hạn.

## 11. Giới hạn process, thread và PID

Process/thread/task tiêu thụ kernel resource, stack, scheduler metadata và memory. Số lượng quá lớn có thể làm hệ thống chậm hoặc không tạo thêm được task.

Các giới hạn có thể gồm:

- Tổng process của user.
- Tổng task trong container.
- Số thread trong process.
- Số process con.
- Số job đang chạy.
- Số connection hoặc worker đồng thời ở tầng ứng dụng.

### 11.1. Thread limit có thể bị chạm trước memory limit

Mỗi thread có thể cần stack reservation và kernel bookkeeping. Một process có thể hết khả năng tạo thread do giới hạn PID/task hoặc virtual memory dù RAM vật lý chưa cạn.

### 11.2. Tạo quá nhiều task làm tăng chi phí

Thêm worker không luôn tăng throughput. Quá nhiều thread có thể làm tăng context switching, stack memory, lock contention và scheduler overhead. Nên giới hạn concurrency theo capacity của downstream và CPU.

## 12. Giới hạn file descriptor, handle và connection

File descriptor/handle là tài nguyên hữu hạn. Một server có thể giữ descriptor cho:

- File cấu hình và log.
- Socket client.
- Listening socket.
- Pipe và event handle.
- File tạm và database connection.

Nếu không đóng hoặc tái sử dụng đúng, leak descriptor có thể làm service ngừng nhận connection mới.

### 12.1. Giới hạn connection ở nhiều tầng

Số connection đồng thời có thể bị giới hạn bởi:

- Process descriptor limit.
- Kernel socket memory và network table.
- User/account limit.
- Container PID/memory/FD policy.
- Load balancer hoặc proxy.
- Application connection pool.
- Downstream service quota.

Nâng giới hạn ở một tầng không đảm bảo toàn tuyến có thể nhận thêm connection.

### 12.2. Connection pool cũng cần quota

Nếu mỗi worker có pool riêng, tổng số connection có thể bằng số worker nhân kích thước pool. Cần tính tổng trên toàn process, container và deployment để tránh vượt quota của database hoặc proxy.

## 13. Giới hạn storage và filesystem

Storage có nhiều loại giới hạn:

- Dung lượng byte.
- Số inode hoặc số file.
- Quota theo user/project.
- Dung lượng volume/container.
- IOPS và throughput.
- File size limit.
- Số file đang mở.
- Dung lượng log và file tạm.

Một filesystem có thể còn byte capacity nhưng hết inode; khi đó tạo file mới thất bại dù còn nhiều GB trống.

### 13.1. Log có thể làm cạn storage

Log tăng không giới hạn có thể lấp đầy filesystem, làm ứng dụng không ghi được dữ liệu hoặc database không thể tạo journal. Cần rotation, retention, quota và cảnh báo.

### 13.2. I/O quota ảnh hưởng latency

Một workload bị giới hạn IOPS có thể có queue I/O dài và latency tăng. CPU usage thấp trong khi request chậm có thể là dấu hiệu I/O throttling.

## 14. Giới hạn network

Network resource có thể bị giới hạn theo:

- Bandwidth/throughput.
- Packet rate.
- Số connection.
- Socket buffer.
- Queue length.
- Connection tracking table.
- Rate limit theo user, container hoặc service.
- API request quota ở tầng ứng dụng.

Network quota có thể được áp dụng ở NIC, virtual switch, host firewall, container policy, proxy hoặc API gateway.

### 14.1. Rate limit khác concurrency limit

Rate limit giới hạn số request trong một khoảng thời gian. Concurrency limit giới hạn số request đang xử lý cùng lúc.

Một service có thể chấp nhận 100 request/giây nhưng chỉ xử lý tối đa 20 request đồng thời. Cần cả hai loại giới hạn nếu mục tiêu là bảo vệ throughput và tài nguyên.

## 15. Giới hạn phân cấp và hiệu lực thực tế

Một workload có thể nằm trong cây tài nguyên phân cấp:

```text
Host
  -> Tenant group
      -> Container group
          -> Process
              -> Thread / operation
```

Mỗi tầng có thể đặt quota riêng. Tầng con không thể dùng vượt giới hạn cha ngay cả khi quota riêng của nó còn.

Ví dụ:

- Host capacity dành cho tenant là 8 CPU.
- Container A được quota 6 CPU.
- Process bên trong A có policy tối đa 4 CPU.
- Một worker pool có concurrency 16.

Workload thực tế chịu đồng thời các giới hạn này. Tăng process policy lên 6 CPU không giúp vượt quota container 6 CPU hoặc tenant 8 CPU; nhiều workload trong container còn phải chia phần quota chung.

### 15.1. Giới hạn cha có thể làm con bị throttling

Container con có thể còn quota riêng nhưng group cha đã hết quota. Tương tự, user còn quota riêng nhưng host cạn capacity. Khi chẩn đoán, phải đọc cả ancestor limit và usage.

## 16. Enforcement: hệ thống làm gì khi chạm giới hạn?

Không có một phản ứng chung cho mọi tài nguyên:

| Hành vi | Mô tả | Ví dụ |
| --- | --- | --- |
| Reject/fail | Từ chối thao tác mới | Không mở được file, allocation thất bại |
| Throttle | Giảm tốc độ sử dụng | CPU hoặc I/O bị giới hạn |
| Queue/delay | Đưa yêu cầu vào hàng chờ | Request đợi slot concurrency |
| Reclaim | Thu hồi tài nguyên có thể lấy lại | Page cache hoặc memory reclaim |
| Evict | Loại bỏ dữ liệu/tài nguyên theo policy | Cache entry bị loại |
| Kill/terminate | Kết thúc process hoặc workload | OOM hoặc vượt policy |
| Degrade | Tắt bớt chức năng | Giảm chất lượng hoặc từ chối tính năng phụ |
| Alert/escalate | Cảnh báo hoặc yêu cầu operator | Quota gần chạm ngưỡng |

Ứng dụng không nên giả định chạm limit luôn trả một mã lỗi duy nhất. Một số giới hạn làm thao tác thất bại; một số làm latency tăng; một số dẫn đến process bị kết thúc mà không có cơ hội cleanup.

## 17. Capacity planning và headroom

Không nên cấu hình mọi workload ở mức tổng quota đúng bằng capacity vật lý. Hệ thống cần headroom cho:

- Kernel và system daemon.
- Runtime overhead, stack và allocator metadata.
- Burst traffic.
- Background maintenance và compaction.
- Logging, monitoring và security agent.
- Recovery sau lỗi hoặc rolling restart.

### 17.1. Average usage không đủ để lập kế hoạch

Một workload có average CPU thấp nhưng peak cao có thể chạm quota trong burst. Memory có thể tăng theo số request đồng thời; disk có thể đầy do log tăng đột biến.

Capacity planning nên xét:

- Average, peak và percentile.
- Burst duration.
- Growth trend.
- Số instance đồng thời trong deploy/rollout.
- Overhead của runtime và hệ điều hành.
- Tài nguyên dành cho failover và recovery.

### 17.2. Headroom và safety margin

Headroom là phần capacity chưa phân bổ hoặc chưa sử dụng để hấp thụ biến động. Safety margin cần dựa trên workload và mức độ quan trọng, không phải một tỷ lệ cố định áp dụng cho mọi hệ thống.

## 18. Giới hạn ở runtime và ứng dụng

Ngay cả khi OS/container cho phép sử dụng nhiều tài nguyên, ứng dụng vẫn nên đặt giới hạn riêng để bảo vệ cấu trúc nội bộ:

- Maximum request size.
- Maximum queue depth.
- Worker/concurrency limit.
- Connection pool size.
- Cache capacity.
- Maximum batch size.
- Maximum recursion/depth.
- Maximum retry count và deadline.
- Per-tenant quota.

### 18.1. Vì sao cần giới hạn ở ứng dụng?

OS limit thường là tuyến phòng thủ cuối. Nếu queue tăng vô hạn, ứng dụng có thể giữ nhiều object và buffer trước khi container memory limit được chạm. Nếu chỉ dựa vào kernel để kill process, hệ thống có thể mất request đang chạy.

Application-level backpressure và quota giúp từ chối sớm, trả lỗi có kiểm soát hoặc giảm chức năng trước khi toàn process bị ảnh hưởng.

### 18.2. Giới hạn theo tenant

Một tenant có thể tạo nhiều request hoặc job hơn các tenant khác. Per-tenant quota giúp tránh một khách hàng chiếm toàn bộ queue, connection hoặc worker. Quota cần được áp dụng nhất quán qua nhiều instance nếu tổng giới hạn là toàn hệ thống.

## 19. Ví dụ: một API bị giới hạn ở nhiều tầng

Giả sử API chạy trong container trên một host dùng chung:

- Process có giới hạn file descriptor.
- User account có giới hạn tổng process và open files.
- Container có CPU quota, memory limit và PID limit.
- Host có RAM pressure và CPU contention.
- API có giới hạn 200 request đồng thời và connection pool database 40 kết nối.

Khi tải tăng, các triệu chứng có thể khác nhau:

1. Nếu CPU quota cạn, latency tăng theo chu kỳ và CPU throttling tăng.
2. Nếu memory limit chạm, allocation thất bại hoặc container bị OOM kill.
3. Nếu PID limit chạm, worker mới không được tạo.
4. Nếu FD limit chạm, accept hoặc open file thất bại.
5. Nếu pool database đầy, request chờ dù CPU còn.
6. Nếu host thiếu RAM, nhiều container có thể bị ảnh hưởng dù từng container chưa chạm limit riêng.

```mermaid
flowchart TD
    A["API request"] --> B["Application concurrency / queue limit"]
    B --> C["Process FD / memory / task limits"]
    C --> D["User or account quota"]
    D --> E["Container CPU / memory / PID / I/O limits"]
    E --> F["Host CPU / RAM / disk / network capacity"]
    F --> G["Dependency limits"]
    B --> H["Reject / queue / backpressure"]
    C --> I["Operation failure"]
    E --> J["Throttle / reclaim / OOM"]
    F --> K["Host contention / resource pressure"]
    G --> L["Pool wait / rate limit / timeout"]
```

Để tìm nguyên nhân, cần đối chiếu application metrics, process metrics, container metrics và host metrics trong cùng khoảng thời gian.

## 20. Đo lường và chẩn đoán

Các chỉ số hữu ích:

| Nhóm | Chỉ số |
| --- | --- |
| CPU | Usage, throttled time, quota usage, run queue, CPU wait |
| Memory | Heap, RSS/working set, virtual size, container charge, host available, OOM events |
| Process/task | Process count, thread count, PID limit usage, task creation failures |
| File/handle | Open descriptor count, handle count, limit và open failures |
| Storage | Bytes used, inode usage, IOPS, throughput, queue depth, latency |
| Network | Active connections, bandwidth, packet rate, socket errors, rate-limit events |
| Application | Queue depth, concurrency, rejected requests, pool wait, request size |
| Platform | Container throttling, memory pressure, reclaim, restart/eviction events |

### 20.1. Triệu chứng và nguyên nhân có thể

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Không mở được file hoặc socket mới | Process/user FD limit hoặc kernel table | So sánh FD usage với limit ở từng tầng |
| Không tạo được thread | PID/task limit, address space hoặc memory | Kiểm tra task count, stack reservation và allocation |
| CPU usage thấp nhưng latency cao | CPU throttling, host contention hoặc I/O wait | Đo throttled time, CPU ready và I/O latency |
| Container bị OOM kill | Memory charge vượt limit hoặc host pressure | Kiểm tra cgroup memory events và host memory |
| Disk còn byte nhưng không tạo được file | Inode quota hoặc file count limit | Kiểm tra inode usage và filesystem quota |
| Request chờ lâu dù CPU/RAM còn | Connection pool, concurrency limit hoặc queue đầy | Đo pool wait và queue depth |
| Một tenant làm tenant khác chậm | Thiếu per-tenant quota hoặc shared resource contention | Kiểm tra fairness và usage theo tenant |
| Tăng limit nhưng lỗi vẫn còn | Limit cha hoặc tầng khác vẫn chặt hơn | Kiểm tra ancestor quota và dependency limit |
| Sau deploy service bị OOM | Rolling overlap hoặc warm-up tăng peak usage | Đo peak theo số instance đồng thời |

### 20.2. Quy trình điều tra

1. Xác định đúng tài nguyên đang cạn hoặc bị throttling.
2. Xác định process, user, container, host hay cluster là phạm vi áp dụng.
3. Đo usage, configured limit và enforcement event cùng thời điểm.
4. Kiểm tra giới hạn cha và giới hạn con.
5. Phân biệt capacity shortage với leak hoặc queue không giới hạn.
6. Kiểm tra hành vi khi chạm ngưỡng: reject, throttle, reclaim, kill hay degrade.
7. Đối chiếu metric ứng dụng với OS/container/host.
8. Thay đổi một giới hạn có kiểm soát và quan sát tác động lên workload khác.
9. Đặt cảnh báo trước ngưỡng cạn và giữ headroom cho recovery.

## 21. Các nguyên tắc thiết kế an toàn

- **Biết mọi tầng limit:** process, user, container, host và cluster có thể cùng áp dụng.
- **Đo đúng loại tài nguyên:** heap, RSS, container charge và host usage không đồng nghĩa.
- **Phân biệt quota với reservation:** được phép dùng tối đa không có nghĩa luôn được cấp tài nguyên.
- **Giới hạn ở ứng dụng:** queue, concurrency, payload và connection pool cần có ngưỡng.
- **Áp dụng backpressure:** từ chối hoặc trì hoãn có kiểm soát trước khi tài nguyên cạn.
- **Giữ headroom:** dành capacity cho kernel, runtime, monitoring và recovery.
- **Tính peak và burst:** không lập kế hoạch chỉ từ average usage.
- **Theo dõi enforcement:** biết hệ thống reject, throttle, reclaim hay terminate.
- **Xem ancestor limit:** quota của nhóm cha có thể chặt hơn quota của process/container con.
- **Cô lập tenant:** tránh một workload chiếm hết tài nguyên dùng chung.
- **Kiểm thử giới hạn:** xác minh hành vi khi chạm CPU, memory, FD, PID, disk và network limit.
- **Không tăng limit mù quáng:** tìm bottleneck và xem tác động lên host/workload khác trước khi thay đổi.

## 22. Những nhầm lẫn thường gặp

**“Container có memory limit thì process bên trong không cần giới hạn gì nữa.”** Không đúng. Process vẫn có thể cần giới hạn heap, queue, buffer và file descriptor riêng.

**“Quota là lượng tài nguyên luôn được bảo đảm.”** Không đúng. Quota thường là mức tối đa được phép dùng; reservation mới có thể giữ capacity theo hợp đồng.

**“CPU weight là phần trăm CPU cố định.”** Không nhất thiết. Weight thường là tỷ lệ tương đối khi có tranh chấp.

**“Container chưa chạm memory limit thì host không thể gây ảnh hưởng.”** Không đúng. Host memory pressure và CPU contention có thể tác động tới container trước khi nó chạm quota riêng.

**“Process còn RAM thì chắc chắn tạo được thread.”** Không đúng. PID/task limit, stack reservation hoặc address space có thể đã chạm ngưỡng.

**“Disk còn dung lượng thì luôn tạo được file.”** Không đúng. Inode hoặc quota file count có thể hết trước dung lượng byte.

**“Tăng limit ở process sẽ giải quyết lỗi mở file.”** Không nếu user, container hoặc kernel limit là tầng đang chặn.

**“OOM kill luôn chọn process dùng nhiều RAM nhất.”** Không thể giả định như vậy. Victim selection phụ thuộc policy và phạm vi OOM.

**“Average usage thấp nghĩa là không cần headroom.”** Không đúng. Burst, rollout và recovery có thể tạo peak cao hơn nhiều.

## 23. Tự kiểm tra

**Câu 1.** Accounting khác enforcement thế nào?

**Trả lời:** Accounting đo lượng tài nguyên đang dùng; enforcement là hành động hệ thống thực hiện khi giới hạn bị chạm, như reject, throttle, reclaim hoặc terminate.

**Câu 2.** Vì sao một process còn file descriptor riêng nhưng vẫn không mở được file mới?

**Trả lời:** User/account, container hoặc kernel-wide limit có thể đã hết trước giới hạn riêng của process.

**Câu 3.** CPU quota khác CPU weight thế nào?

**Trả lời:** Quota giới hạn lượng CPU time được dùng trong chu kỳ; weight quyết định tỷ lệ tương đối khi các workload tranh chấp CPU.

**Câu 4.** Vì sao container chưa chạm memory limit vẫn có thể bị chậm?

**Trả lời:** Host có thể chịu memory pressure, CPU contention hoặc I/O pressure; quota không bảo đảm tài nguyên luôn sẵn sàng.

**Câu 5.** Vì sao disk còn byte nhưng không tạo được file?

**Trả lời:** Filesystem có thể hết inode hoặc quota số lượng file.

**Câu 6.** Queue và worker pool cần giới hạn ở tầng ứng dụng vì sao?

**Trả lời:** OS limit thường là tuyến cuối; queue vô hạn có thể giữ nhiều object/buffer và làm process bị OOM trước khi ứng dụng từ chối tải.

**Câu 7.** Khi tăng một limit, cần kiểm tra điều gì?

**Trả lời:** Xác định đúng tầng đang chặn, kiểm tra ancestor limit, host capacity, dependency và tác động lên workload khác; tăng một limit không tự nâng các giới hạn còn lại.

**Câu 8.** Vì sao cần headroom?

**Trả lời:** Host và runtime cần capacity cho kernel, daemon, monitoring, burst traffic, rollout và recovery. Phân bổ hết tài nguyên cho workload có thể khiến hệ thống không thể tự vận hành hoặc phục hồi.

**Ghi nhớ:** Giới hạn tài nguyên có thể được áp dụng đồng thời ở process, user/account, container, VM, host và cluster. Accounting cho biết đang dùng bao nhiêu; quota/limit xác định mức được phép; enforcement quyết định reject, throttle, reclaim, degrade hay terminate. CPU, memory, PID, file descriptor, storage và network có semantics khác nhau. Hãy kiểm tra cả giới hạn cha/con, đặt thêm queue và concurrency limit ở ứng dụng, đo peak thay vì chỉ average, và giữ headroom cho hệ điều hành cùng quá trình phục hồi. Các nguyên tắc này áp dụng cho runtime của chương trình và phần mềm nói chung, độc lập với ngôn ngữ lập trình.
