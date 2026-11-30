# Theo dõi CPU, memory, disk I/O, network và filesystem

## 1. Mục tiêu học tập

Một dịch vụ chậm có thể do CPU thiếu, container bị giới hạn, bộ nhớ chịu áp lực, thiết bị lưu trữ có độ trễ cao hoặc kết nối mạng gặp vấn đề. Nhưng “CPU cao”, “RAM đầy” hay “disk gần hết” mới là triệu chứng ở một phạm vi, chưa phải kết luận nguyên nhân.

Theo dõi hạ tầng trong Datadog cần nối số đo với thực thể đúng, đơn vị đúng và tác động lên workload. Host còn nhiều CPU không có nghĩa một container còn quota. Filesystem còn nhiều bytes không có nghĩa còn inode. Network throughput thấp không chứng minh kết nối downstream nhanh.

Sau bài này, bạn có thể:

- Chọn đúng phạm vi host, process, container, filesystem, device và interface.
- Phân biệt CPU utilization với dấu hiệu saturation hoặc throttling.
- Đọc memory available, cache, RSS, giới hạn container và OOM theo ngữ cảnh.
- Tách hiệu năng disk I/O khỏi dung lượng và trạng thái filesystem.
- Đọc throughput, errors, drops và kết nối network mà không đếm trùng.
- Thiết kế dashboard, cảnh báo và một vòng điều tra kết nối metrics với APM/logs.

Ví dụ khái niệm chủ yếu theo Linux và container. Windows, runtime, cgroup version cùng storage/network stack có thể cung cấp số đo khác. Tên metric cụ thể cần được xác nhận theo integration, Agent và dữ liệu thực tế đang thu.

## 2. Bắt đầu từ đúng thực thể

```mermaid
flowchart TD
    A[Service và request] --> B[Process hoặc container]
    B --> C[Host hoặc node]
    C --> D[CPU và memory]
    C --> E[Block device và storage backend]
    C --> F[Network interface và đường kết nối]
    B --> G[Filesystem mount hoặc volume]
    G --> E
```

Một service có thể chạy trên nhiều host; một host có nhiều container. Một filesystem có thể nằm trên logical volume hoặc storage từ xa. Một interface có thể là vật lý, virtual hoặc loopback.

Trước khi đọc biểu đồ, ghi:

```text
Tài nguyên đang xem:
Host/node/container/process nào:
Service/env/version liên quan:
Metric lấy từ integration hoặc nguồn nào:
Đơn vị và kiểu metric:
Giới hạn hoặc mẫu số:
Khoảng thời gian và cách tổng hợp:
```

Nếu CPU metric là toàn node nhưng latency chỉ thuộc một container có limit nhỏ, hai số liệu không có cùng mẫu số. Nếu disk metric là block device nhưng lỗi ghi ở một volume từ xa, cần xác định quan hệ storage trước.

## 3. Mức dùng, nghẽn và lỗi

Có thể đọc mỗi tài nguyên theo ba nhóm:

| Nhóm | Ý nghĩa | Ví dụ |
|---|---|---|
| Mức dùng | Bao nhiêu tài nguyên đang được sử dụng? | CPU time, bytes memory, I/O bytes/giây |
| Nghẽn hoặc áp lực | Công việc có phải chờ tài nguyên không? | Queue, throttling, memory pressure, I/O latency |
| Lỗi và tác động | Công việc có thất bại hoặc chậm đi không? | OOM, write error, packet drops, timeout, P95 latency |

Một tài nguyên được dùng cao có thể đang hoạt động hiệu quả mà chưa gây nghẽn. Ngược lại, mức dùng trung bình thấp có thể che một core, một container hoặc một thời điểm ngắn bị giới hạn.

Không chọn một ngưỡng chung cho cả năm nhóm tài nguyên. Cảnh báo cần theo năng lực, workload, thời gian phản ứng và mức ảnh hưởng có thể chấp nhận.

## 4. Nguồn số đo trong Datadog

Datadog Agent có các checks hệ thống; container integrations bổ sung góc nhìn theo container/runtime. Một số metric chỉ có trên hệ điều hành hoặc cấu hình nhất định.

Ví dụ tên metric từ System check:

| Metric | Ý nghĩa cần đọc |
|---|---|
| `system.cpu.user` | Tỷ lệ thời gian CPU ở user space |
| `system.cpu.system` | Tỷ lệ thời gian CPU ở kernel |
| `system.cpu.idle` | Tỷ lệ thời gian CPU idle |
| `system.mem.pct_usable` | Phần RAM usable trên tổng, dạng fraction |
| `system.io.await` | Thời gian I/O trung bình gồm chờ và phục vụ, với nền tảng hỗ trợ |

Kiểm tra đơn vị và điều kiện của metric tại [System Check](https://docs.datadoghq.com/integrations/system/). Một metric đã là tỷ lệ hoặc tốc độ không nên bị áp dụng thêm phép rate một cách máy móc.

Nếu dùng host metrics qua OpenTelemetry hoặc nguồn cloud, tên, đơn vị và kỳ thu có thể khác. Không coi hai metric cùng chứa chữ CPU hay memory là hoán đổi được trước khi đối chiếu semantics.

## 5. CPU: đang chạy gì và có phải chờ không?

CPU metrics theo trạng thái giúp phân biệt công việc ứng dụng, kernel và các trạng thái khác. Nhưng phải hiểu cách chuẩn hóa theo core, host hoặc quota.

Câu hỏi điều tra:

- CPU tăng vì traffic tăng hay vì mỗi request tốn thêm xử lý?
- User time hay system time tăng?
- Một core bận trong khi các core khác rảnh không?
- Có run queue, scheduler delay hoặc throttling phù hợp với triệu chứng không?
- Có job nền cạnh tranh cùng tài nguyên không?
- VM có dấu hiệu chờ tài nguyên hypervisor theo số đo được hỗ trợ không?

`100 - idle` không luôn đồng nghĩa phần CPU thực sự chạy code ứng dụng; các trạng thái như iowait có ngữ nghĩa riêng. Cũng không cộng mọi trạng thái từ mọi nguồn rồi mặc định tổng phải đúng 100%, vì cách phân loại và khả năng chồng lấn phụ thuộc hệ điều hành.

Trên Linux, load average không phải phần trăm CPU. Nó liên quan tới các tác vụ runnable cùng một số trạng thái chờ theo định nghĩa hệ thống. Load cao cần được đọc cùng core count, task state và I/O, không tự kết luận chỉ cần thêm CPU.

## 6. CPU container và quota

Một host 16 core có thể chạy container chỉ được giới hạn tương đương 2 core. Nếu container dùng 1,2 core:

```text
So với host 16 core: 1,2 / 16 = 7,5%
So với limit 2 core: 1,2 / 2 = 60%
```

Cùng lượng CPU nhưng hai tỷ lệ khác nhau. Nếu ứng dụng bị limit, biểu đồ host thấp không loại trừ vấn đề của container.

Trong dữ liệu container Datadog, ví dụ `container.cpu.usage` và `container.cpu.limit` có thể được biểu diễn bằng nanocore; cần đưa về cùng đơn vị trước khi chia. Các metric throttling có đơn vị và semantics riêng. [Container data collected](https://docs.datadoghq.com/containers/docker/data_collected/).

Về quy đổi đơn vị:

```text
1 core = 1.000.000.000 nanocore
```

Trong Kubernetes, CPU request và CPU limit có vai trò khác nhau. Request được dùng trong quyết định bố trí/phân bổ theo cơ chế nền tảng, không tự là trần sử dụng. Limit và cơ chế quota có thể làm workload bị hạn chế.

Đọc throttled time/periods theo nguồn và dạng dữ liệu. Không chia tùy tiện để gọi là “phần trăm request bị chậm”; request và thời gian throttling không có quan hệ một đối một.

## 7. Kết nối CPU với ứng dụng

Nếu CPU cùng latency tăng, dùng APM để xác định endpoint hoặc công đoạn. Continuous Profiler có thể giúp tìm stack tiêu thụ CPU khi cấu hình/runtime hỗ trợ.

Ví dụ giả thuyết:

```text
Sau deploy, throughput tương đương nhưng CPU/request tăng.
APM cho thấy phần xử lý trong ứng dụng dài hơn.
CPU profile có đường parse dữ liệu nổi bật.
```

Đây là chuỗi bằng chứng đáng kiểm tra, chưa phải chứng minh mọi latency tăng do parse. Cần so request mix, payload, cache và background work.

Nếu CPU thấp nhưng latency cao, chuyển sang queue, I/O, locks, pool và giới hạn cục bộ. Một thread chờ network có thể gần như không tiêu thụ CPU nhưng vẫn làm người dùng chờ.

Không tăng worker chỉ vì muốn dùng hết core. Với công việc I/O, thêm worker có thể làm downstream quá tải; với công việc CPU, thêm thread vượt năng lực có thể tăng scheduling và contention.

## 8. Memory: free thấp khác với thiếu RAM

Hệ điều hành có thể dùng RAM cho cache và thu hồi một phần khi cần. Vì vậy, chỉ nhìn free memory thấp thường chưa đủ kết luận thiếu bộ nhớ.

Trên Linux, `MemAvailable` là ước lượng bộ nhớ có thể dùng cho ứng dụng mới mà không cần swap theo mô hình hệ thống. Nó khác `MemFree`, chỉ biểu diễn phần đang rảnh. Xem [Linux proc_meminfo](https://www.kernel.org/pub/linux/docs/man-pages/book/man-pages-6.16.pdf) khi cần đối chiếu định nghĩa nền tảng.

Các góc nhìn cần có:

| Góc nhìn | Câu hỏi |
|---|---|
| Available/usable | Còn bao nhiêu headroom theo định nghĩa hệ thống? |
| Anonymous/process memory | Ứng dụng đang giữ bao nhiêu dữ liệu? |
| File cache/buffers | Phần nào liên quan cache và có khả năng thu hồi? |
| Swap/page activity | Có áp lực và hoạt động chuyển trang đáng chú ý không? |
| Reclaim/pressure nếu có | Tác vụ có bị trì hoãn vì bộ nhớ không? |
| OOM/restart | Hệ thống có kết thúc process hoặc container không? |

Không cộng các metric memory nếu chúng có quan hệ bao hàm. RSS, working set, cache và usage có thể có cách tính khác; tên tương tự giữa runtime không bảo đảm cùng công thức.

## 9. Memory container và giới hạn

Một container có thể chạm giới hạn bộ nhớ khi host vẫn còn RAM. Cần xem usage theo cơ chế cgroup/runtime, limit, sự kiện OOM và vòng đời container.

Với ứng dụng JVM, heap không đại diện toàn bộ memory process. Còn có thread stacks, metaspace, code cache, direct/native buffers và các vùng khác. Tăng heap đến sát container limit có thể làm thiếu headroom cho phần ngoài heap.

Cần phân biệt:

```text
Giới hạn bộ nhớ container.
Bộ nhớ đang được tính vào phạm vi đó.
Heap runtime và live objects.
RSS/process memory.
File cache hoặc shared pages theo semantics nguồn.
```

Working set không tự là “bộ nhớ tối thiểu tuyệt đối không thể thu hồi”. OOM cũng không tự chứng minh memory leak; một workload lớn hoặc limit không phù hợp có thể gây OOM mà không có retention bất thường.

Ngược lại, nếu live memory tăng qua nhiều chu kỳ xử lý tương đương, cần điều tra cache, vòng đời object và công cụ memory phù hợp. Không gọi allocation cao là leak nếu chưa có bằng chứng đối tượng bị giữ lâu bất thường.

## 10. Đọc restart và counter reset

Một container restart có thể làm memory usage giảm mạnh. Nếu chỉ nhìn biểu đồ sau restart, bạn có thể tưởng tối ưu đã thành công trong khi process vừa bị OOM.

Đối chiếu:

- Lifecycle/restart count và lý do kết thúc nếu nguồn cung cấp.
- Logs ứng dụng, runtime và nền tảng.
- Usage/limit ngay trước thời điểm biến mất.
- Traffic và tác vụ đã bị ảnh hưởng.
- Định danh instance cũ/mới.

Counter CPU, bytes I/O hoặc network có thể reset khi process, container hoặc interface thay đổi. Query rate cần xử lý reset theo đúng kiểu dữ liệu và integration; không coi một bước nhảy xuống là throughput âm thật.

Metric được hiển thị dưới dạng gauge cũng có thể mang giá trị tích lũy từ nguồn. Đọc metadata và hướng dẫn sử dụng, không chỉ đoán từ tên có chữ total.

## 11. Disk I/O khác dung lượng filesystem

Hai câu hỏi hoàn toàn khác nhau:

```text
I/O performance: đọc/ghi có đang chậm hoặc bị giới hạn không?
Filesystem capacity: còn chỗ, inode và quyền ghi để lưu dữ liệu không?
```

Một volume còn 80% dung lượng trống vẫn có thể có I/O latency cao. Một filesystem gần hết chỗ có thể ghi nhanh trong phần còn lại nhưng sắp thất bại vì không đủ capacity.

Block device, partition, logical volume, RAID, filesystem và network volume không có quan hệ một đối một trong mọi hệ thống. Xác định mapping từ đường dẫn ứng dụng tới mount/volume và storage backend trước khi chọn biểu đồ.

Trong container, writable layer, bind mount, persistent volume và tmpfs có semantics khác. Một volume đặt trên tmpfs còn liên quan bộ nhớ. Một lớp overlay có thể dùng chung backing storage với nhiều container, nên cộng dung lượng theo từng container có thể gây đếm trùng.

## 12. Các chiều của disk I/O

| Số đo | Nó giúp hỏi | Giới hạn diễn giải |
|---|---|---|
| Read/write throughput | Bao nhiêu bytes được chuyển trong một giây? | Cao không tự nghĩa nghẽn; thấp không tự nghĩa khỏe |
| Read/write IOPS | Bao nhiêu yêu cầu I/O mỗi giây? | Không đồng nghĩa số request nghiệp vụ |
| I/O latency/await | Mỗi yêu cầu mất bao lâu theo phạm vi đo? | Trung bình có thể che tail; cần biết gồm queue hay không |
| Queue/in-flight | Bao nhiêu công việc chờ hoặc đang xử lý? | Phải đọc cùng concurrency và năng lực device |
| Busy/utilization | Device có hoạt động trong bao nhiêu thời gian theo định nghĩa nguồn? | Không tự là phần trăm bandwidth hoặc công suất còn lại |
| Errors/timeouts | Storage có lỗi hoặc không đáp ứng đúng hạn không? | Cần đối chiếu lớp ứng dụng và backend |

Một yêu cầu lớn tuần tự và nhiều yêu cầu nhỏ ngẫu nhiên tạo áp lực khác nhau. Hai workload cùng 100 MiB/giây có thể khác rất nhiều IOPS và latency.

Với storage cloud, giới hạn IOPS, throughput hoặc credit có thể cần dữ liệu provider riêng. Host I/O metrics không tự mô tả đầy đủ giới hạn backend.

Đừng đọc device utilization gần 100% như một kết luận phổ quát rằng mọi thiết bị đã hết khả năng. Thiết bị có concurrency và queue khác nhau; cần latency, backlog và cấu hình năng lực để đánh giá.

## 13. Cache, fsync và ranh giới phép đo

Một lệnh ghi của ứng dụng có thể hoàn tất ở cache trước khi dữ liệu được đẩy xuống thiết bị, tùy API và yêu cầu durability. Một thao tác cần đồng bộ bền vững có thể chờ lâu hơn. Vì vậy, bytes ứng dụng ghi, bytes device ghi và thời gian request không nhất thiết trùng nhau từng cửa sổ.

Các câu hỏi cần kiểm tra:

```text
Ứng dụng đo ở API nào?
Có yêu cầu flush/fsync hoặc transaction commit không?
Dữ liệu đi qua cache, compression hoặc batching nào?
Storage là local hay remote?
Có retry hoặc write amplification không?
```

Một database span chậm có thể chứa chờ storage, locks hoặc công việc server khác. Host của ứng dụng có I/O thấp không loại trừ database server bị chậm ở storage của nó.

Không tự cộng I/O của cả logical device và physical device backing cùng công việc rồi gọi là tổng bytes nghiệp vụ. Chọn lớp đo phục vụ câu hỏi và ghi rõ phạm vi.

## 14. Filesystem: bytes, inodes và trạng thái ghi

Theo dõi tối thiểu dung lượng còn lại, tốc độ tăng và inode nếu filesystem dùng khái niệm đó. Hết inode có thể làm không tạo được file mới dù còn nhiều bytes.

Ví dụ metric của Disk integration gồm `system.disk.free`, `system.disk.in_use`, `system.fs.inodes.free` và `system.fs.inodes.in_use`. `in_use` được mô tả ở dạng fraction; không nhầm 0,9 với 0,9%. Các metric và service check còn phụ thuộc cấu hình/platform. [Disk integration](https://docs.datadoghq.com/integrations/disk/).

Ngoài capacity, kiểm tra:

- Filesystem có chuyển read-only không?
- Mount hoặc volume cần thiết có còn tồn tại không?
- Quota của user/project/container có nhỏ hơn dung lượng toàn filesystem không?
- Process có quyền ghi và còn file descriptors không?
- Logs, cache, temporary files hoặc spool nào đang tăng?

Không mặc định filesystem có nhiều free bytes là ứng dụng chắc chắn ghi được. Permission, quota, read-only state và lỗi backend là các điều kiện riêng.

## 15. Dự báo headroom thay vì chỉ một phần trăm

Một volume 500 GiB đang dùng 95% còn khoảng 25 GiB theo phép tính đơn giản. Có nguy cấp hay không còn phụ thuộc tốc độ tăng và thời gian phản ứng.

Giả sử headroom có thể dùng là 120 GiB và tăng đều 2 GiB/giờ:

```text
Thời gian tới khi hết headroom ≈ 120 / 2 = 60 giờ
```

Đây là dự báo tuyến tính theo giả định. Burst, retention jobs, reserved space, quota và tăng trưởng workload có thể làm kết quả khác.

Dùng cả ngưỡng tuyệt đối, phần trăm và xu hướng khi phù hợp. Với inode cũng có thể cần tốc độ tăng số file. Một host nhiều dung lượng có thể cần cảnh báo khác một volume nhỏ chứa dữ liệu quan trọng.

Đừng xóa dữ liệu tự động chỉ vì metric vượt ngưỡng nếu chưa có chính sách. Đặc biệt, xóa file đang được process mở có thể chưa giải phóng dung lượng cho tới khi handle được đóng; cần kiểm tra trạng thái hệ thống và cách ứng dụng quản lý file.

## 16. Network: throughput không phải latency

Network metrics có thể gồm bytes/packets gửi nhận, errors, drops và trạng thái kết nối theo nguồn. Chúng không tự cho biết toàn bộ thời gian DNS, connect, TLS hoặc xử lý phía server.

Ví dụ `system.net.bytes_sent` và `system.net.bytes_rcvd` của Network check biểu diễn bytes theo giây trên device. Không áp dụng thêm rate chỉ vì tên có chữ bytes; kiểm tra metadata nguồn. [Network integration](https://docs.datadoghq.com/integrations/network/).

Nếu cần đổi bytes/giây sang bits/giây:

```text
bits/giây = bytes/giây × 8
```

Giữ đơn vị thập phân và nhị phân rõ ràng khi so bandwidth. Một biểu đồ MiB/giây và một limit Gbit/giây cần quy đổi nhất quán.

Throughput thấp vẫn có thể đi cùng DNS lỗi, mất gói, retransmission hoặc downstream chậm. Throughput cao có thể chỉ phản ánh một batch hợp lệ. Đọc cùng latency, errors và quota nền tảng nếu có.

## 17. Interface, virtual network và đếm trùng

Một packet có thể đi qua nhiều interface trong một host/container topology. Cộng host NIC, bridge, veth và container interface có thể đếm cùng lưu lượng ở nhiều lớp.

Trước khi tính tổng:

```text
Interface nào là ranh giới cần đo?
Có loopback hoặc tunnel không?
Metric theo host hay namespace/container?
Có interface cũ/mới do restart không?
Có bonding hoặc nhiều đường mạng không?
```

So sánh với capacity cũng phải đúng lớp. Một virtual interface không nhất thiết có line rate hữu hạn có ý nghĩa giống NIC vật lý. Cloud instance còn có giới hạn bandwidth hoặc packets/giây riêng.

Drops, errors và TCP retransmissions là các tín hiệu khác nhau. Một counter drop ở một lớp không tự chứng minh packet loss end-to-end của mọi request. Cần xem vị trí, nguyên nhân và tương quan với kết nối liên quan.

Số connection cao cũng chưa đủ kết luận leak. Đọc trạng thái, churn, workload và giới hạn như conntrack hoặc file descriptors khi phù hợp.

## 18. Thiết kế dashboard theo câu hỏi

Một dashboard điều tra nên cho phép chọn service/env, host/node, workload/container và time range, trong phạm vi tags thực sự có.

Có thể bố trí:

| Khu vực | Nội dung |
|---|---|
| Tác động | Request rate, errors, P95/P99 latency hoặc kết quả nghiệp vụ |
| CPU | Host states, container usage/limit, throttling/queue phù hợp |
| Memory | Usable, process/container usage/limit, GC, OOM/restarts |
| Storage I/O | Read/write throughput, IOPS, latency, queue/errors |
| Filesystem | Free bytes, fraction used, inodes, mount/volume |
| Network | Throughput theo interface, errors/drops, kết nối và dữ liệu app |
| Thay đổi | Deploy, scale, restart và tác vụ định kỳ có bằng chứng |

Một số truy vấn metric để bắt đầu kiểm tra host trong Metrics Explorer:

```text
avg:system.cpu.user{*} by {host}
min:system.mem.pct_usable{*} by {host}
max:system.disk.in_use{*} by {host,device}
```

Xác nhận tags như `device` có trên metric đang dùng, rồi thay scope `*` bằng phạm vi phù hợp. Đây là điểm bắt đầu đọc dữ liệu, không phải cấu hình cảnh báo hoàn chỉnh.

Đừng gán tag service cho mọi host metric nếu host chạy nhiều service rồi coi tài nguyên đó thuộc riêng một ứng dụng. Host tags và service identity có phạm vi khác nhau.

## 19. Tránh trung bình che vấn đề cục bộ

Giả sử một host CPU 100%, chín host khác 10%. Trung bình đơn giản là 19%. Dashboard chỉ có fleet average có thể che host đang bận.

Tương tự, trung bình filesystem usage của nhiều mount có thể che volume nhỏ quan trọng đã đầy. Tổng memory của fleet còn headroom cũng không giúp container bị memory limit riêng.

Dùng group-by đúng thực thể cùng top/bottom, max/min hoặc phân bố theo câu hỏi. Không dùng max cho mọi metric theo thói quen; nó cũng có thể chỉ phản ánh spike ngắn hoặc dữ liệu nhiễu.

Khi tính tỷ lệ tổng hợp, phân biệt:

```text
Trung bình của các tỷ lệ.
Tỷ lệ của tổng usage trên tổng capacity.
Tỷ lệ của một tài nguyên riêng.
```

Chúng có thể cho kết quả khác khi capacity không bằng nhau. Ghi rõ mục tiêu trước khi chọn phép tổng hợp.

## 20. Cảnh báo có ý nghĩa vận hành

Cảnh báo nên gắn với tình huống có hành động, chẳng hạn:

- CPU pressure/throttling kéo dài cùng ảnh hưởng hoặc giảm headroom đáng kể.
- Memory headroom thấp, áp lực tăng hoặc OOM/restarts có liên quan.
- I/O latency/backlog vượt baseline và workload bị chậm.
- Filesystem/inode gần ngưỡng cần phản ứng, hoặc tốc độ tăng làm thời gian còn lại quá ngắn.
- Network errors/drops hoặc giới hạn nền tảng trùng với ảnh hưởng kết nối.

Ngưỡng và duration phải theo hệ thống. Một cửa sổ vài phút có thể giảm nhiễu cho tài nguyên ổn định nhưng bỏ lỡ burst ngắn gây lỗi; cần đọc độ phân giải thu thập và mục tiêu phát hiện.

Thiết kế no-data theo vòng đời tài nguyên. Container cũ biến mất do rollout khác host quan trọng mất Agent. Không đổi missing data thành zero mặc định vì zero có thể bị đọc là tài nguyên khỏe.

Tách cảnh báo triệu chứng và cảnh báo khả năng sắp cạn khi có ích. Cảnh báo cần nêu đúng host/container/device/mount cùng thông tin điều tra, tránh chỉ báo “disk cao” cho cả fleet.

## 21. Vòng điều tra kết nối các tín hiệu

Một quy trình thực hành:

1. Xác định tác động và khoảng thời gian bằng APM hoặc metrics ứng dụng.
2. Chọn service/env/version cùng instance liên quan.
3. Đi tới host/container đúng metadata, kiểm tra CPU, memory, I/O, network và filesystem.
4. Tìm thay đổi cùng thời điểm: deploy, scale, restart, job, tăng dữ liệu hoặc downstream.
5. Nêu một giả thuyết cụ thể và chọn bằng chứng phân biệt nó với giả thuyết khác.
6. Thực hiện thay đổi có phạm vi phù hợp, rồi đánh giá lại workload và kết quả.

Ví dụ API latency tăng, host CPU thấp nhưng container throttling tăng: kiểm tra quota và CPU demand của container. Ví dụ write errors tăng, disk I/O không bận nhưng inode gần hết: kiểm tra số file và chính sách giữ file. Ví dụ network bytes thấp nhưng HTTP client timeout: xem DNS/connect/TLS/downstream thay vì chỉ tăng bandwidth.

Tương quan thời gian chưa đủ chứng minh nguyên nhân. Nếu nhiều tài nguyên đổi cùng lúc, xác định thứ tự, đường phụ thuộc và phép kiểm chứng có thể bác bỏ giả thuyết.

## 22. Bài thực hành có giới hạn

Dùng môi trường lab, dữ liệu giả và tài nguyên tách biệt. Không lấp đầy filesystem dùng chung, cố tạo OOM hoặc gây nghẽn network để thử bài này.

Chuẩn bị các kịch bản nhỏ:

| Kịch bản | Điều muốn quan sát |
|---|---|
| Tính toán có giới hạn | CPU theo host/container và latency |
| Cấp phát nhỏ, có kiểm soát | Memory/GC khác với kết luận leak |
| Đọc/ghi một tập file lab có giới hạn | Throughput, IOPS và ranh giới cache |
| Tạo số file nhỏ hữu hạn | Bytes và inode là hai chiều khác nhau |
| Gửi payload giả có kích thước biết trước | Bytes/giây, đơn vị và interface được chọn |
| Restart lab đã có kế hoạch | Lifecycle, counter reset và dữ liệu cũ/mới |

Với mỗi case, ghi:

```text
Host/container/process và nguồn metric:
Giới hạn tài nguyên:
Workload và thời gian:
Metric/unit/query/grouping:
Kết quả ứng dụng:
Thay đổi tài nguyên quan sát được:
Điều chưa thể suy ra:
Tài nguyên/file lab đã được dọn theo phạm vi:
```

Nếu metric không có do OS/runtime/configuration, ghi giới hạn thay vì tự thay một metric khác có tên gần giống mà chưa hiểu semantics.

## 23. Câu hỏi tự kiểm tra

1. Host CPU thấp có loại trừ container thiếu CPU quota không?
2. CPU request và limit trong môi trường container có cùng vai trò không?
3. Vì sao load average không phải phần trăm CPU?
4. RAM free thấp khác với memory pressure thế nào?
5. Heap JVM có bằng toàn bộ memory process/container không?
6. Vì sao một restart làm memory giảm chưa chứng minh ứng dụng đã được sửa?
7. I/O throughput khác filesystem capacity ở đâu?
8. Còn bytes nhưng hết inode có thể gây lỗi gì?
9. Device utilization cao có tự chứng minh mọi storage đã hết năng lực không?
10. Tại sao không cộng tùy ý bytes của NIC, bridge và container interface?
11. Một network metric đã là bytes/giây có cần rate thêm chỉ vì tên có bytes không?
12. Fleet average có thể che những tài nguyên cục bộ nào?

Hãy đọc mỗi số đo cùng thực thể, đơn vị, giới hạn và tác động lên workload. Khi nối đúng CPU, memory, disk I/O, network và filesystem với traces cùng logs, bạn có thể chuyển từ một biểu đồ bất thường tới giả thuyết vận hành có thể kiểm chứng.
