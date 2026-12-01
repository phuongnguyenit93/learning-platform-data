# CPU shares hoặc weight và tác dụng khi có tranh chấp tài nguyên

Trong chương **Giới hạn tài nguyên và đọc hành vi của cgroups**, module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** giúp người học hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups; đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Khi nhiều container cùng chạy trên một host, chúng có thể cạnh tranh thời gian CPU. Linux cgroups cung cấp trọng số CPU để scheduler phân phối năng lực xử lý tương đối giữa các nhóm tác vụ đang tranh chấp.

Trong Docker, tùy chọn CPU shares biểu diễn mức ưu tiên tương đối của container khi CPU bận. Trên cgroup v1, giá trị này được biểu diễn qua cpu.shares; trên cgroup v2, kernel dùng cpu.weight. Trọng số cao hơn giúp cgroup nhận phần CPU lớn hơn so với các cgroup anh em có tác vụ runnable trong cùng hierarchy. Trọng số không phải phần trăm CPU cố định, không đặt trần CPU và không bảo đảm một lượng CPU tuyệt đối.

## 1. Vì sao cần CPU shares hoặc weight?

CPU là tài nguyên có thể được nhiều tiến trình chia sẻ theo thời gian. Khi một container có nhiều việc cần xử lý hơn năng lực CPU hiện có, các tác vụ của nó phải chờ scheduler cấp thời gian chạy. Nếu nhiều container cùng có tác vụ runnable, scheduler cần phân phối CPU công bằng theo chính sách đã cấu hình.

Ví dụ một host chạy ba nhóm workload:

- API phục vụ request có yêu cầu độ trễ thấp.
- Worker xử lý job nền có thể chậm hơn.
- Batch job chạy định kỳ và có thể dùng CPU khi hệ thống còn rảnh.

Nếu tất cả nhóm có trọng số như nhau, chúng có mức ưu tiên tương đối ngang nhau trong điều kiện cùng tranh chấp. Người vận hành có thể đặt trọng số cao hơn cho API và thấp hơn cho batch để API nhận phần thời gian CPU lớn hơn khi host quá tải.

CPU shares/weight phù hợp với việc thể hiện mức ưu tiên tương đối giữa các workload. Nó hữu ích khi muốn giữ khả năng tận dụng CPU nhàn rỗi, đồng thời điều chỉnh cách chia CPU khi nhiều nhóm cùng cần chạy.

## 2. Scheduler phân phối CPU theo trọng số như thế nào?

Linux sử dụng scheduler công bằng để phân phối thời gian CPU giữa các tác vụ runnable. Với cgroup CPU controller, kernel xem mỗi cgroup như một nhóm có trọng số trong cây phân cấp. Khi các nhóm anh em cùng có tác vụ runnable và cạnh tranh trên cùng tài nguyên CPU, trọng số ảnh hưởng tới tỷ lệ thời gian chạy tương đối mà mỗi nhóm nhận được.

Giả sử hai cgroup cùng cấp có trọng số 1024 và 512, cả hai đều liên tục có tác vụ runnable và đang tranh chấp cùng một CPU. Trong điều kiện đơn giản, nhóm có trọng số 1024 có thể nhận xấp xỉ gấp đôi thời gian CPU so với nhóm 512:

| Cgroup | Trọng số tương đối | Tỷ lệ minh họa khi cả hai đều bận |
| --- | ---: | ---: |
| A | 1024 | Khoảng 2/3 |
| B | 512 | Khoảng 1/3 |

Đây là tỷ lệ minh họa trong điều kiện cạnh tranh đơn giản, không phải cam kết phần trăm CPU. Kết quả thực tế còn phụ thuộc số CPU, tác vụ runnable, cgroup cha, cpuset, quota, các workload khác và thời điểm đo.

Nếu cgroup B không có tác vụ runnable, nó không cần giữ phần CPU đã được tính theo tỷ lệ. Cgroup A có thể dùng phần CPU đang rảnh. Đây là điểm quan trọng: CPU shares/weight chỉ ảnh hưởng cách phân phối khi có tranh chấp; nó không giới hạn container ở một phần CPU cố định.

~~~mermaid
flowchart TD
    A[CPU capacity trên host] --> B{Có nhiều cgroup runnable cùng tranh chấp?}
    B -->|Không| C[Workload đang chạy có thể dùng CPU rảnh]
    B -->|Có| D[Scheduler xét trọng số giữa các nhóm]
    D --> E[Nhóm weight cao nhận tỷ lệ thời gian lớn hơn]
    D --> F[Nhóm weight thấp nhận tỷ lệ thời gian nhỏ hơn]
    E --> G[Phân phối theo tải và hierarchy]
    F --> G
~~~

## 3. CPU shares không phải CPU limit

Cần phân biệt ba cơ chế điều khiển CPU chính:

| Cơ chế | Docker option thường dùng | Cgroup interface | Tác dụng |
| --- | --- | --- | --- |
| Trọng số tương đối | --cpu-shares | cpu.shares (v1), cpu.weight (v2) | Chia CPU tương đối khi có tranh chấp |
| Giới hạn thời gian CPU | --cpus hoặc --cpu-quota/--cpu-period | cpu.cfs_quota_us và cpu.cfs_period_us (v1), cpu.max (v2) | Đặt trần thời gian CPU trong một chu kỳ |
| Giới hạn CPU được phép chạy | --cpuset-cpus | cpuset.cpus | Giới hạn tập CPU mà tác vụ được phép chạy |

Ví dụ:

- Một container có trọng số 512 vẫn có thể dùng gần toàn bộ CPU rảnh nếu không có workload khác tranh chấp.
- Một container có quota tương đương 0,5 CPU sẽ bị giới hạn mức tiêu thụ trung bình theo quota, kể cả khi host còn CPU rảnh.
- Một container bị giới hạn vào CPU 2 và 3 chỉ được scheduler đặt tác vụ lên hai CPU đó, bất kể trọng số của nó là bao nhiêu.

Shares/weight trả lời câu hỏi “khi nhiều nhóm cùng cần CPU thì chia tương đối ra sao?”. Quota trả lời “một nhóm tối đa được tiêu thụ bao nhiêu thời gian CPU trong chu kỳ?”. Cpuset trả lời “nhóm được phép chạy trên những CPU nào?”.

## 4. CPU shares trong Docker

Docker cung cấp tùy chọn --cpu-shares cho lệnh tạo container. Giá trị mặc định thường là 1024. Giá trị cao hơn biểu thị trọng số tương đối cao hơn so với các container cạnh tranh cùng cấp.

Ví dụ tạo hai container:

~~~bash
docker run -d --name api \
  --cpu-shares 1024 \
  example/api:1.0

docker run -d --name batch \
  --cpu-shares 512 \
  example/batch:1.0
~~~

Nếu hai container có tác vụ CPU-bound liên tục và cùng tranh chấp CPU trong cùng phạm vi scheduler, API được ưu tiên tương đối cao hơn batch. Khi API nhàn rỗi, batch vẫn có thể dùng CPU rảnh thay vì bị giữ ở mức một phần ba tổng công suất.

Có thể thay đổi trọng số của container đang chạy:

~~~bash
docker update --cpu-shares 2048 batch
~~~

Thay đổi này ảnh hưởng tới cách scheduler phân phối CPU khi có tranh chấp. Nó không lập tức tăng số CPU, không bảo đảm một tỷ lệ cố định và không thay thế quota.

### Ví dụ với Compose

Compose hỗ trợ trường cpu_shares ở cấp service:

~~~yaml
services:
  api:
    image: example/api:1.0
    cpu_shares: 1024

  batch:
    image: example/batch:1.0
    cpu_shares: 512
~~~

Trường này biểu diễn trọng số CPU tương đối. Cấu hình Compose cần được triển khai trên nền tảng/runtime hỗ trợ CPU controller tương ứng. Trên Docker Desktop, giới hạn và cách phân phối CPU còn chịu ảnh hưởng bởi VM chạy Docker Engine.

## 5. Cgroup v1: cpu.shares

Trong cgroup v1, CPU controller cung cấp file cpu.shares cho mỗi cgroup. Giá trị mặc định thường là 1024; phạm vi kernel chấp nhận thường từ 2 tới 262144. Giá trị này là trọng số tương đối trong nhóm anh em, không phải số millicore hay phần trăm CPU.

Ví dụ minh họa trên host dùng cgroup v1:

~~~bash
cat /sys/fs/cgroup/cpu/docker/<container-cgroup-id>/cpu.shares
~~~

Đường dẫn thực tế phụ thuộc cách mount cgroup, driver cgroup, systemd và cấu hình Docker. Không nên giả định mọi host đều có thư mục docker với cùng cấu trúc.

Các file liên quan khác trong CPU controller v1 có thể gồm:

| File | Ý nghĩa |
| --- | --- |
| cpu.shares | Trọng số tương đối giữa các cgroup anh em |
| cpu.cfs_quota_us | Tổng thời gian CPU tối đa trong một chu kỳ |
| cpu.cfs_period_us | Độ dài chu kỳ quota |
| cpu.stat | Thống kê sử dụng và throttling CPU |
| cpuacct.usage | Tổng thời gian CPU đã sử dụng trong CPU accounting controller |

Một số hệ thống gộp hoặc mount controller theo cách khác; tên và vị trí có thể thay đổi theo cấu hình.

## 6. Cgroup v2: cpu.weight

Cgroup v2 hợp nhất các controller trong một hierarchy thống nhất. CPU controller dùng file cpu.weight để biểu diễn trọng số tương đối. Giá trị hợp lệ thường từ 1 tới 10000, với mặc định 100.

Ví dụ khi đang ở đúng cgroup của container:

~~~bash
cat /sys/fs/cgroup/cpu.weight
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/cpu.stat
~~~

Trong cgroup namespace riêng, đường dẫn mount bên trong container có thể trình bày cgroup hiện tại như root của namespace. Trên host, đường dẫn cgroup của container phụ thuộc cgroup driver và systemd slice. Hãy xác định mount và path thực tế trước khi đọc file.

### cpu.weight khác cpu.shares

Hai interface có cùng mục tiêu điều chỉnh phân phối CPU tương đối, nhưng thang giá trị khác nhau:

| Phiên bản | Interface | Khoảng giá trị thường gặp | Mặc định |
| --- | --- | ---: | ---: |
| cgroup v1 | cpu.shares | 2–262144 | 1024 |
| cgroup v2 | cpu.weight | 1–10000 | 100 |

Runtime/container engine chuyển cấu hình CPU shares sang interface phù hợp với cgroup version. Không so sánh trực tiếp con số cpu.shares và cpu.weight như thể chúng cùng đơn vị. Ví dụ 1024 shares không có nghĩa tương đương 1024 weight trong cgroup v2.

Khi đọc kết quả, hãy xác định host đang dùng cgroup v1 hay v2 và xem Docker/runtime đã áp dụng giá trị nào. Trên nhiều Linux distribution hiện đại, cgroup v2 là mặc định, nhưng môi trường cũ hoặc cấu hình đặc biệt có thể vẫn dùng v1 hoặc hybrid mode.

## 7. Trọng số có tính phân cấp

Cgroup là cây phân cấp. Trọng số của một cgroup được xét tương quan với các cgroup anh em dưới cùng parent. Nếu parent cgroup bị giới hạn bởi quota hoặc bị cạnh tranh với các nhóm khác, các cgroup con không thể vượt qua giới hạn của parent.

Ví dụ:

~~~text
root
├── system.slice
└── docker.slice
    ├── api
    ├── worker
    └── batch
~~~

Nếu docker.slice chỉ nhận được một phần CPU do cạnh tranh ở cấp cao hơn, trọng số của api, worker và batch phân phối phần CPU mà docker.slice nhận được. Trọng số của api so với batch không đảm bảo api nhận một tỷ lệ cố định trên toàn bộ máy.

Điều này cũng có nghĩa việc thay đổi weight của một container có thể không tạo ra tác động mong đợi nếu cgroup cha đang bị giới hạn hoặc các container không thực sự cạnh tranh cùng tập CPU.

## 8. Khi nào CPU shares/weight có tác dụng?

Trọng số có ý nghĩa rõ nhất khi:

- Có ít nhất hai cgroup cùng cấp có tác vụ runnable.
- Các cgroup cạnh tranh trên cùng CPU capacity.
- Không có quota hoặc cpuset khác làm thay đổi phạm vi tài nguyên theo cách chi phối hơn.
- Tải đủ cao để CPU thường xuyên bận.
- Scheduler và CPU controller hỗ trợ group scheduling tương ứng.

Trọng số ít có ý nghĩa khi CPU còn rảnh, chỉ một container có việc cần chạy, workload chủ yếu chờ I/O hoặc các container bị giới hạn trên những CPU không giao nhau.

Ví dụ một API nhận request thưa thớt và một batch worker chạy liên tục. Khi API không có request, worker có thể sử dụng CPU rảnh. Khi API nhận tải và cả hai cùng cần CPU, trọng số cao hơn giúp API nhận tỷ lệ CPU lớn hơn trong phạm vi cạnh tranh.

Không nên dùng CPU shares như một cam kết SLA về latency. Độ trễ còn phụ thuộc số request, lock, I/O, memory pressure, network, garbage collection, thread pool và các workload khác trên host.

## 9. Phân biệt trọng số, quota và cpuset qua ví dụ

Giả sử host có 4 CPU logic và hai container cùng có thể chạy trên cả bốn CPU.

**Trường hợp A — chỉ dùng shares:**

~~~bash
docker run -d --name foreground \
  --cpu-shares 2048 \
  example/workload:1.0

docker run -d --name background \
  --cpu-shares 512 \
  example/workload:1.0
~~~

Khi cả hai bận, foreground được ưu tiên tương đối cao hơn. Nếu background không có việc, foreground có thể dùng thêm CPU rảnh. Không có trần CPU được đặt bởi shares.

**Trường hợp B — đặt quota:**

~~~bash
docker run -d --name limited \
  --cpus 0.5 \
  example/workload:1.0
~~~

Container bị giới hạn mức tiêu thụ trung bình tương đương nửa CPU theo quota/period do runtime cấu hình. Nếu workload cố sử dụng nhiều hơn, nó có thể bị throttling trong chu kỳ. Đây là giới hạn cứng tương đối, không phải trọng số.

**Trường hợp C — giới hạn tập CPU:**

~~~bash
docker run -d --name pinned \
  --cpuset-cpus 2,3 \
  example/workload:1.0
~~~

Tác vụ của container chỉ được chạy trên CPU logic 2 và 3. Shares vẫn có thể quyết định cách chia thời gian với cgroup khác cũng chạy trên hai CPU đó.

Có thể kết hợp các cơ chế nếu cần: cpuset chọn CPU, quota đặt trần, shares điều chỉnh ưu tiên khi tranh chấp. Cần kiểm tra tổng thể vì nhiều giới hạn cùng lúc có thể làm workload bị bóp nghẹt hơn dự kiến.

## 10. Đọc cấu hình CPU từ Docker

Xem cấu hình CPU của container:

~~~bash
docker inspect api --format '{{.HostConfig.CpuShares}}'
docker inspect api --format '{{.HostConfig.NanoCpus}}'
docker inspect api --format '{{.HostConfig.CpuQuota}} {{.HostConfig.CpuPeriod}}'
docker inspect api --format '{{.HostConfig.CpusetCpus}}'
~~~

Các trường này giúp phân biệt cấu hình shares, quota/period và cpuset được yêu cầu. Giá trị bằng 0 hoặc rỗng thường thể hiện không đặt riêng thuộc tính đó và runtime dùng mặc định phù hợp.

Xem mức sử dụng CPU:

~~~bash
docker stats api batch
~~~

docker stats hiển thị mức sử dụng theo thời gian, không hiển thị trực tiếp tỷ lệ weight được scheduler áp dụng. Một container đang dùng ít CPU có thể đơn giản là không có việc, đang chờ I/O hoặc không có thread runnable; không thể kết luận shares của nó đang thấp chỉ từ phần trăm CPU.

## 11. Đọc cgroup CPU trực tiếp

Trước tiên xác định cgroup version trên host:

~~~bash
stat -fc %T /sys/fs/cgroup
~~~

Kết quả thường là cgroup2fs khi hệ thống dùng cgroup v2. Với cgroup v1, các controller thường được mount riêng hoặc theo tổ hợp.

Trên cgroup v2, kiểm tra các file:

~~~bash
cat /sys/fs/cgroup/cpu.weight
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/cpu.stat
~~~

Nếu đang ở root cgroup của host, các file trên phản ánh root group chứ không phải container cụ thể. Cần tìm cgroup path của container từ /proc/<pid>/cgroup hoặc docker inspect, rồi đọc file tương ứng trong hierarchy trên host.

Ví dụ xem cgroup path của tiến trình container:

~~~bash
docker inspect -f '{{.State.Pid}}' api
cat /proc/<container-pid>/cgroup
~~~

Với cgroup v2, file /proc/<pid>/cgroup thường có entry unified dạng 0::/path. Với cgroup v1, nó có các entry cho từng controller. Đường dẫn chính xác tùy driver và hệ thống init.

### Các trường thống kê hữu ích

Trong cgroup v2, cpu.stat có thể chứa:

| Trường | Ý nghĩa |
| --- | --- |
| usage_usec | Tổng thời gian CPU đã dùng, tính bằng microsecond |
| user_usec | Thời gian chạy ở user mode |
| system_usec | Thời gian chạy ở kernel mode |
| nr_periods | Số chu kỳ quota đã đi qua khi bandwidth control được áp dụng |
| nr_throttled | Số chu kỳ có throttling |
| throttled_usec | Thời gian bị throttling tích lũy nếu kernel cung cấp |

Trên cgroup v1, cpu.stat có các trường tương tự nhưng đơn vị/tên có thể khác, ví dụ throttled_time tính bằng nanosecond. Không so sánh số liệu giữa các host nếu chưa chuẩn hóa đơn vị và khoảng thời gian đo.

## 12. Thực hành quan sát khi có tranh chấp CPU

Một phép thử hữu ích cần tạo hai workload CPU-bound chạy đồng thời trong cùng phạm vi CPU. Nếu hai container chạy trên các CPU khác nhau và host còn nhiều năng lực, sự khác biệt shares có thể khó quan sát.

Quy trình lab:

1. Chọn một CPU logic đang online và cho phép container sử dụng.
2. Tạo hai container có cùng cpuset để chúng thực sự tranh chấp trên cùng CPU.
3. Dùng image thử nghiệm có sẵn công cụ stress-ng hoặc workload CPU-bound tương đương.
4. Chạy hai workload đồng thời với shares khác nhau, ví dụ 1024 và 512.
5. Quan sát CPU usage trong một khoảng thời gian đủ dài bằng docker stats và cpu.stat.
6. Đổi shares của hai container, lặp lại và so sánh.
7. Dừng một workload rồi quan sát container còn lại có thể dùng CPU rảnh hay không.

Ví dụ minh họa, thay CPU_ID bằng CPU logic hợp lệ trên host và IMAGE_WITH_STRESS_NG bằng image lab đã chuẩn bị có stress-ng:

~~~bash
docker run -d --name high-weight \
  --cpuset-cpus CPU_ID \
  --cpu-shares 1024 \
  IMAGE_WITH_STRESS_NG \
  stress-ng --cpu 1 --timeout 90s

docker run -d --name low-weight \
  --cpuset-cpus CPU_ID \
  --cpu-shares 512 \
  IMAGE_WITH_STRESS_NG \
  stress-ng --cpu 1 --timeout 90s
~~~

Cả hai lệnh phải chạy đồng thời. Nếu một container kết thúc trước, khoảng thời gian còn lại không còn phản ánh tranh chấp giữa hai nhóm. Thực hiện lab trên môi trường thử nghiệm, không tạo tải stress trên host production.

Có thể xem log và trạng thái:

~~~bash
docker stats high-weight low-weight
docker inspect high-weight --format '{{.HostConfig.CpuShares}}'
docker inspect low-weight --format '{{.HostConfig.CpuShares}}'
~~~

Nếu host dùng cgroup v2, kiểm tra cpu.weight trong cgroup tương ứng; nếu dùng v1, kiểm tra cpu.shares. Không kỳ vọng số CPU hiển thị trong docker stats luôn đúng tỷ lệ 2:1 vì công cụ hiển thị mức sử dụng theo khoảng lấy mẫu và còn có overhead, scheduling, quota, hierarchy và các workload khác.

Dọn lab:

~~~bash
docker rm -f high-weight low-weight
~~~

## 13. Vì sao kết quả thực tế có thể khác tỷ lệ lý thuyết?

Một số yếu tố làm kết quả không khớp tỷ lệ đơn giản:

- **CPU không thực sự bận:** khi còn CPU rảnh, nhóm có trọng số thấp vẫn có thể chạy nhiều.
- **Cgroup hierarchy:** weight của parent và các sibling ở cấp cao hơn ảnh hưởng phần CPU nhóm con nhận được.
- **Cpuset:** các nhóm chạy trên tập CPU khác nhau có thể không cạnh tranh trực tiếp.
- **Quota:** một nhóm chạm quota có thể bị throttling dù trọng số cao.
- **Số lượng thread runnable:** workload không tạo đủ runnable thread sẽ không dùng hết phần CPU có thể nhận.
- **I/O wait và lock contention:** tiến trình không runnable không được scheduler cấp CPU.
- **Host workload:** tiến trình host và service hệ thống cũng cạnh tranh CPU.
- **Virtualization:** trong VM, hypervisor còn phân phối CPU vật lý giữa các máy ảo.
- **Lấy mẫu:** docker stats và các dashboard đo theo khoảng thời gian, nên số liệu ngắn hạn dao động.

Vì vậy, đánh giá CPU shares cần đo trong điều kiện tải đại diện và đọc cả cấu hình lẫn thống kê cgroup. Không suy luận từ một ảnh chụp CPU percentage duy nhất.

## 14. Tác động với API, worker và batch job

Một cách áp dụng phổ biến là gán trọng số tương đối theo mức độ quan trọng:

| Workload | Ví dụ trọng số | Lý do |
| --- | ---: | --- |
| API phục vụ request | 2048 | Ưu tiên CPU khi có tranh chấp |
| Worker xử lý nền | 1024 | Mức cơ sở |
| Batch/offline job | 512 | Có thể chậm hơn khi hệ thống bận |

Các con số chỉ là ví dụ. Không có quy tắc rằng API luôn phải dùng 2048 hay batch phải dùng 512. Cần benchmark và quan sát latency, throughput, CPU throttling, queue depth và thời gian hoàn thành job.

Shares cũng không thay thế thiết kế capacity. Nếu tổng workload liên tục đòi hỏi nhiều CPU hơn host cung cấp, trọng số chỉ quyết định cách phân phối thiếu hụt. Nó không tạo thêm CPU capacity. Cần scale out, giảm tải, tối ưu ứng dụng hoặc tăng tài nguyên host khi cần.

## 15. Những ngộ nhận thường gặp

**“CPU shares 512 giới hạn container ở 50% CPU.”** Sai. Shares là trọng số tương đối khi tranh chấp. Container có thể dùng nhiều hơn nếu CPU rảnh.

**“Gấp đôi shares luôn nhận đúng gấp đôi CPU.”** Chỉ là xấp xỉ trong điều kiện các cgroup anh em cùng runnable và cạnh tranh trên cùng CPU capacity. Hierarchy, quota, cpuset và host load có thể làm kết quả khác.

**“Shares là số CPU hoặc millicore.”** Không. Đây là trọng số scheduler, không phải số core được cấp hay lượng CPU tuyệt đối.

**“CPU weight cao hơn luôn làm ứng dụng nhanh hơn.”** Nếu bottleneck là database, disk, network, lock hoặc memory, tăng weight có thể không cải thiện kết quả. Nó chỉ thay đổi phân phối CPU khi có tranh chấp.

**“CPU shares thay thế quota.”** Shares không đặt trần. Muốn giới hạn mức sử dụng tối đa, cấu hình quota hoặc --cpus.

**“cpu.shares và cpu.weight dùng cùng thang số.”** Không. cgroup v1 và v2 có interface và khoảng giá trị khác nhau; runtime có thể chuyển đổi cấu hình.

**“Không thấy tỷ lệ trong docker stats nghĩa là shares không hoạt động.”** docker stats không hiển thị weight trực tiếp. Cần kiểm tra cgroup file và tạo tải cạnh tranh đủ rõ để đo.

## 16. Checklist cấu hình và kiểm chứng CPU weight

| Hạng mục | Điều cần xác nhận |
| --- | --- |
| Mục tiêu | Muốn ưu tiên tương đối hay đặt giới hạn CPU cứng? |
| Cgroup version | Host dùng v1 hay v2? |
| Controller | CPU controller có được bật và cấp cho hierarchy không? |
| Sibling groups | Các container có thực sự cạnh tranh cùng parent/CPU capacity không? |
| Shares/weight | Giá trị đã được Docker/runtime áp dụng chưa? |
| Quota | Có quota nào làm workload bị throttling không? |
| Cpuset | Các workload có cùng tập CPU được phép chạy không? |
| Parent hierarchy | Cgroup cha có weight/quota giới hạn không? |
| Workload | Có đủ tác vụ runnable để tạo tranh chấp CPU không? |
| Metrics | Đã xem cpu.stat, docker stats và latency/throughput chưa? |
| Kiểm thử | Đã thử khi hai workload cùng bận và khi một workload nhàn rỗi chưa? |
| Vận hành | Trọng số có được benchmark và điều chỉnh theo tải thật không? |

## Kết luận

CPU shares hoặc weight điều chỉnh cách scheduler phân phối thời gian CPU tương đối giữa các cgroup có tác vụ runnable cùng tranh chấp. Trọng số cao hơn giúp một nhóm nhận phần CPU lớn hơn so với các nhóm anh em có trọng số thấp hơn trong điều kiện cạnh tranh; khi CPU rảnh, nhóm trọng số thấp vẫn có thể dùng phần năng lực chưa được sử dụng.

Docker biểu diễn cấu hình qua --cpu-shares; cgroup v1 dùng cpu.shares và cgroup v2 dùng cpu.weight với thang giá trị khác nhau. Hãy phân biệt trọng số với quota và cpuset: shares/weight điều chỉnh ưu tiên tương đối, quota đặt trần thời gian CPU và cpuset chọn CPU được phép chạy. Để xác minh, đọc cấu hình Docker, cgroup path và cpu.stat, rồi thử tải cạnh tranh trên cùng tập CPU. Chỉ điều chỉnh trọng số sau khi đã xác định CPU thực sự là bottleneck và đo được tác động lên latency, throughput cũng như thời gian hoàn thành workload.
